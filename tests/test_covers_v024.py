"""v0.2.4 album-cover tests (CONTRACT_V2 §11.1) — extraction, storage, import, project_cover.

Coverage
--------
* Pure-Python extraction (``backend.covers``): MP3 ID3v2.2 ``PIC`` / v2.3 ``APIC`` / v2.4
  ``APIC`` (front cover type 3 priority; UTF-16 / ISO descriptions), FLAC ``PICTURE``,
  M4A/MP4 ``covr`` (incl. 64-bit atoms), plus ffmpeg-generated real fixtures; extracted
  bytes are **verbatim** the embedded image bytes (no transcoding).
* ffmpeg fixtures: mp3 (JPEG APIC) / flac (PNG PICTURE) / m4a (JPEG covr) -> byte-identical;
  no-cover mp3/m4a/wav -> ``None``; optional ffmpeg fallback only when pure parsing fails.
* Safety: magic (JPEG/PNG/WebP), 8 MiB boundary (8,388,608 accepted / +1 rejected),
  corrupt/truncated/forged/GIF/BMP/oversized -> ``None`` without raising; missing/dir -> None.
* Storage: ``save_cover`` -> ``<pdir>/cover.<jpg|png|webp>`` atomically (no tmp/stale files);
  ``cover_payload``/``project_cover_payload`` traversal / absolute / symlink / oversize /
  wrong-extension / old-project (no ``source.cover``) safety; data URL decodes to bytes.
* Import integration: mp3/flac/m4a -> ``source.cover`` + cover file + ``[导入] 已提取专辑封面``
  log; no-cover -> no ``cover`` key at all + import succeeds; covers never in original/stems;
  real NCM samples (心安之地 with JPEG cover / 庐州月 without) -> decrypted mp3 path covered;
  import failure rolls back ``pdir`` (no cover/tmp leftovers).
* Bridge/RPC: ``Api.project_cover`` never raises (null payload on invalid project / bad
  path / corrupt / oversize); RPC whitelist includes ``project_cover`` (backend + electron
  allowlists); ``get_state``/``get_project`` never contain base64/data URLs; deleting the
  project removes the cover.
"""
from __future__ import annotations

import base64
import json
import math
import shutil
import struct
import subprocess
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

import _helpers as H

H.setup_env()
from backend import config, covers, media, ncm, rpc_server, separation, store  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FIX = H.WORKSPACE.parent / "covers_fixtures"
EMPTY = {"data_url": None, "mime": "", "size": 0}
MAX = covers.MAX_COVER_BYTES
EMBED = {"mp3": "cover.jpg", "flac": "cover.png", "m4a": "cover.jpg"}

_FIXTURES: dict | None = None


# --------------------------------------------------------------------------- fixture builders
def _png_bytes(w: int = 320, h: int = 240, color=(205, 90, 40)) -> bytes:
    from PIL import Image

    img = Image.new("RGB", (w, h), color)
    for x in range(0, w, 32):
        for y in range(0, h, 32):
            img.putpixel((x, y), (10, 20, 30))
    buf = BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _jpg_bytes(w: int = 320, h: int = 240, color=(40, 110, 205)) -> bytes:
    from PIL import Image

    img = Image.new("RGB", (w, h), color)
    for x in range(0, w, 40):
        for y in range(0, h, 40):
            img.putpixel((x, y), (255, 255, 255))
    buf = BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _webp_magic_bytes() -> bytes:
    """Minimal RIFF/WEBP payload (only magic + container signature matter to the extractor)."""
    return b"RIFF" + struct.pack("<I", 4 + 8 + 8) + b"WEBP" + b"VP8 " + struct.pack("<I", 8) + b"\x00" * 8


def _syncsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def _apic_payload(pic_type: int, img: bytes, mime: str = "image/jpeg", enc: int = 0, desc: bytes = b"") -> bytes:
    term = b"\x00\x00" if enc in (1, 2) else b"\x00"
    return bytes([enc]) + mime.encode("latin-1") + b"\x00" + bytes([pic_type]) + desc + term + img


def _pic_payload(pic_type: int, img: bytes, fmt: bytes = b"JPG", enc: int = 0, desc: bytes = b"") -> bytes:
    term = b"\x00\x00" if enc in (1, 2) else b"\x00"
    return bytes([enc]) + fmt + bytes([pic_type]) + desc + term + img


def _id3v23(frames: list[tuple[bytes, bytes]]) -> bytes:
    body = b"".join(fid + len(payload).to_bytes(4, "big") + b"\x00\x00" + payload for fid, payload in frames)
    return b"ID3\x03\x00\x00" + _syncsafe(len(body)) + body


def _id3v24(frames: list[tuple[bytes, bytes]]) -> bytes:
    body = b"".join(fid + _syncsafe(len(payload)) + b"\x00\x00" + payload for fid, payload in frames)
    return b"ID3\x04\x00\x00" + _syncsafe(len(body)) + body


def _id3v22(frames: list[tuple[bytes, bytes]]) -> bytes:
    body = b"".join(fid + len(payload).to_bytes(3, "big") + payload for fid, payload in frames)
    return b"ID3\x02\x00\x00" + _syncsafe(len(body)) + body


def _fake_mp3(tag: bytes) -> bytes:
    # Only the ID3 header matters for cover parsing; a tiny MPEG frame header follows.
    return tag + b"\xff\xfb\x90\x00" + b"\x00" * 512


def _flac_picture(pic_type: int, img: bytes, mime: str = "image/png", desc: bytes = b"") -> bytes:
    return (
        pic_type.to_bytes(4, "big")
        + len(mime).to_bytes(4, "big") + mime.encode("latin-1")
        + len(desc).to_bytes(4, "big") + desc
        + struct.pack(">IIII", 320, 240, 24, 0)
        + len(img).to_bytes(4, "big") + img
    )


def _flac_file(pictures: list[tuple[int, bytes]]) -> bytes:
    blocks: list[bytes] = [(0, b"\x00" * 34)]  # STREAMINFO placeholder (not last)
    for i, (ptype, img) in enumerate(pictures):
        blocks.append((6, _flac_picture(ptype, img)))
    out = b"fLaC"
    for i, (btype, payload) in enumerate(blocks):
        last = 0x80 if i == len(blocks) - 1 else 0
        out += bytes([last | btype]) + len(payload).to_bytes(3, "big") + payload
    return out


def _atom(typ: bytes, payload: bytes, *, size64: bool = False) -> bytes:
    if size64:
        return (1).to_bytes(4, "big") + typ + (16 + len(payload)).to_bytes(8, "big") + payload
    return (8 + len(payload)).to_bytes(4, "big") + typ + payload


def _mp4_file(images: list[tuple[int, bytes]], *, size64: bool = False) -> bytes:
    data_atoms = b"".join(_atom(b"data", dtype.to_bytes(4, "big") + b"\x00\x00\x00\x00" + img) for dtype, img in images)
    ilst = _atom(b"ilst", _atom(b"covr", data_atoms))
    meta = _atom(b"meta", b"\x00\x00\x00\x00" + ilst)
    moov = _atom(b"moov", _atom(b"udta", meta), size64=size64)
    ftyp = _atom(b"ftyp", b"M4A \x00\x00\x00\x00M4A mp42isom")
    return ftyp + moov + _atom(b"mdat", b"\x00" * 128)


def _ensure_fixtures() -> dict:
    """Build ffmpeg-embedded mp3/flac/m4a fixtures + no-cover variants (idempotent)."""
    global _FIXTURES
    if _FIXTURES is not None:
        return _FIXTURES
    FIX.mkdir(parents=True, exist_ok=True)
    ff = media._resolve_ffmpeg()
    png, jpg = _png_bytes(), _jpg_bytes()
    (FIX / "cover.png").write_bytes(png)
    (FIX / "cover.jpg").write_bytes(jpg)
    wav = FIX / "tone.wav"
    subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
                    "-c:a", "pcm_s16le", str(wav)], check=True)

    def run(args: list[str]) -> None:
        proc = subprocess.run([ff, "-y", "-v", "error", *args], capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg fixture failed: {' '.join(args[:6])}: {proc.stderr[-300:]}")

    mp3 = FIX / "song_with_cover.mp3"
    run(["-i", str(wav), "-i", str(FIX / "cover.jpg"), "-map", "0:a", "-map", "1:v",
         "-c:a", "libmp3lame", "-b:a", "128k", "-c:v", "copy", "-id3v2_version", "3",
         "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)", str(mp3)])
    flac = FIX / "song_with_cover.flac"
    run(["-i", str(wav), "-i", str(FIX / "cover.png"), "-map", "0:a", "-map", "1:v",
         "-c:a", "flac", "-c:v", "copy", "-disposition:v", "attached_pic", str(flac)])
    m4a = FIX / "song_with_cover.m4a"
    run(["-i", str(wav), "-i", str(FIX / "cover.jpg"), "-map", "0:a", "-map", "1:v",
         "-c:a", "aac", "-b:a", "128k", "-c:v", "copy", "-disposition:v", "attached_pic", str(m4a)])
    mp3_no = FIX / "song_no_cover.mp3"
    run(["-i", str(wav), "-c:a", "libmp3lame", "-b:a", "128k", str(mp3_no)])
    m4a_no = FIX / "song_no_cover.m4a"
    run(["-i", str(wav), "-c:a", "aac", "-b:a", "128k", str(m4a_no)])
    _FIXTURES = {"png": png, "jpg": jpg, "wav": wav, "mp3": mp3, "flac": flac, "m4a": m4a, "mp3_no": mp3_no, "m4a_no": m4a_no}
    return _FIXTURES


class _FakeJob:
    def __init__(self):
        self.logs: list[str] = []

    def log(self, msg: str, *a, **kw):
        self.logs.append(str(msg))

    def report(self, *a, **kw):
        pass


# =========================================================================== extraction unit tests
class CoversExtractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = _ensure_fixtures()
        cls.tmp = FIX / "crafted"
        cls.tmp.mkdir(parents=True, exist_ok=True)
        cls.png, cls.jpg, cls.webp = cls.fx["png"], cls.fx["jpg"], _webp_magic_bytes()

    def _write(self, name: str, data: bytes) -> Path:
        p = self.tmp / name
        p.write_bytes(data)
        return p

    # ------------------------------------------------------------------ magic + limits
    def test_01_magic_and_size_limits(self):
        self.assertEqual(covers.detect_image(self.jpg), ("jpg", "image/jpeg"))
        self.assertEqual(covers.detect_image(self.png), ("png", "image/png"))
        self.assertEqual(covers.detect_image(self.webp), ("webp", "image/webp"))
        for bad in (b"GIF89a" + b"\x00" * 20, b"BM" + b"\x00" * 20, b"hello world", b"", None, 123, self.jpg[:2]):
            self.assertIsNone(covers.detect_image(bad), f"should reject {bad!r:.20}")
        exact = b"\xff\xd8\xff" + b"\x00" * (MAX - 3)  # 8 MiB exactly
        over = exact + b"\x00"
        self.assertEqual(len(exact), MAX)
        self.assertEqual(covers.MAX_COVER_BYTES, 8 * 1024 * 1024)
        self.assertEqual(covers.MAX_COVER_MIB, 8)
        self.assertIsNotNone(covers._valid_cover(exact), "== 8 MiB must be accepted")
        self.assertIsNone(covers._valid_cover(over), "8 MiB + 1 must be rejected")
        self.assertEqual(covers.detect_image(exact), ("jpg", "image/jpeg"))

    # ------------------------------------------------------------------ MP3 ID3 variants
    def test_02_mp3_id3_variants_and_front_priority(self):
        # (a) v2.3: non-front (type 0) PNG first, front (type 3) JPEG second -> front wins
        tag = _id3v23([
            (b"TIT2", b"\x00" + b"Song title"),
            (b"APIC", _apic_payload(0, self.png, "image/png")),
            (b"APIC", _apic_payload(3, self.jpg, "image/jpeg", desc=b"front")),
        ])
        p = self._write("v23_front.mp3", _fake_mp3(tag))
        got = covers.extract_cover(p, use_ffmpeg=False)
        self.assertEqual(got, (self.jpg, "image/jpeg"), "front cover (type 3) must win over earlier type 0; bytes verbatim")
        # (b) front is GIF (unsupported) -> falls back to the next valid picture
        tag = _id3v23([
            (b"APIC", _apic_payload(3, b"GIF89a" + b"\x00" * 30, "image/gif")),
            (b"APIC", _apic_payload(4, self.png, "image/png")),
        ])
        self.assertEqual(covers.extract_cover(self._write("v23_badfront.mp3", _fake_mp3(tag)), use_ffmpeg=False), (self.png, "image/png"))
        # (c) ID3v2.2 PIC (type 3, "JPG")
        tag = _id3v22([(b"PIC", _pic_payload(3, self.jpg, fmt=b"JPG"))])
        self.assertEqual(covers.extract_cover(self._write("v22_pic.mp3", _fake_mp3(tag)), use_ffmpeg=False), (self.jpg, "image/jpeg"))
        # (d) ID3v2.4 syncsafe frame sizes + UTF-16 description (BOM + 'A' + double null)
        tag = _id3v24([(b"APIC", _apic_payload(3, self.png, "image/png", enc=1, desc=b"\xff\xfeA\x00"))])
        self.assertEqual(covers.extract_cover(self._write("v24_utf16.mp3", _fake_mp3(tag)), use_ffmpeg=False), (self.png, "image/png"))
        # (e) WebP APIC accepted verbatim
        tag = _id3v23([(b"APIC", _apic_payload(3, self.webp, "image/webp"))])
        self.assertEqual(covers.extract_cover(self._write("v23_webp.mp3", _fake_mp3(tag)), use_ffmpeg=False), (self.webp, "image/webp"))
        # (f) only text frames -> None
        tag = _id3v23([(b"TIT2", b"\x00title"), (b"TPE1", b"\x00artist")])
        self.assertIsNone(covers.extract_cover(self._write("v23_nocover.mp3", _fake_mp3(tag)), use_ffmpeg=False))
        # (g) >= 8 MiB front cover is skipped (too big) -> None; exactly 8 MiB accepted
        big_ok = b"\xff\xd8\xff" + b"\x00" * (MAX - 3)
        big_over = big_ok + b"\x00"
        for name, img, expect in (("v23_8mib.mp3", big_ok, MAX), ("v23_over.mp3", big_over, None)):
            tag = _id3v23([(b"APIC", _apic_payload(3, img, "image/jpeg"))])
            got = covers.extract_cover(self._write(name, _fake_mp3(tag)), use_ffmpeg=False)
            self.assertEqual(None if got is None else len(got[0]), expect, f"{name}: size boundary")

    # ------------------------------------------------------------------ FLAC / MP4
    def test_03_flac_picture_and_mp4_covr(self):
        # FLAC: type 0 first, type 3 second -> front type 3 wins
        fl = _flac_file([(0, self.png), (3, self.jpg)])
        pf = self._write("front.flac", fl)
        # pure parser only (fake FLAC has no audio; ffmpeg fallback would fail anyway)
        self.assertEqual(covers.extract_cover(pf), (self.jpg, "image/jpeg"))
        # FLAC with only type 4 picture -> still returned (non-front fallback)
        self.assertEqual(covers.extract_cover(self._write("other.flac", _flac_file([(4, self.png)]))), (self.png, "image/png"))
        # truncated front cover in a multi-picture FLAC -> falls back to the next valid picture
        truncated = fl[:-200]
        self.assertEqual(covers.extract_cover(self._write("trunc_front.flac", truncated), use_ffmpeg=False), (self.png, "image/png"))
        # truncated only picture (front is cut) -> None, no crash
        fl_only = _flac_file([(3, self.jpg)])
        self.assertIsNone(covers.extract_cover(self._write("trunc_only.flac", fl_only[:-200]), use_ffmpeg=False))
        # MP4 covr: JPEG image
        mp4 = _mp4_file([(13, self.jpg)])
        self.assertEqual(covers.extract_cover(self._write("covr_jpg.m4a", mp4)), (self.jpg, "image/jpeg"))
        # MP4 covr: PNG + 64-bit moov atom size
        mp4_64 = _mp4_file([(14, self.png)], size64=True)
        self.assertEqual(covers.extract_cover(self._write("covr_png64.m4a", mp4_64)), (self.png, "image/png"))
        # first valid data atom wins when covr contains several images
        mp4_two = _mp4_file([(14, self.png), (13, self.jpg)])
        self.assertEqual(covers.extract_cover(self._write("covr_two.m4a", mp4_two)), (self.png, "image/png"))
        # forged covr (text payload) -> None
        forged = _atom(b"ftyp", b"M4A \x00\x00\x00\x00M4A mp42isom") + _atom(b"moov", _atom(b"udta", _atom(b"meta", b"\x00\x00\x00\x00" + _atom(b"ilst", _atom(b"covr", _atom(b"data", b"\x00\x00\x00\x0d" + b"\x00" * 4 + b"not an image")))))) + _atom(b"mdat", b"\x00" * 32)
        self.assertIsNone(covers.extract_cover(self._write("covr_forged.m4a", forged), use_ffmpeg=False))
        # GIF inside covr -> rejected
        mp4_gif = _mp4_file([(13, b"GIF89a" + b"\x00" * 40)])
        self.assertIsNone(covers.extract_cover(self._write("covr_gif.m4a", mp4_gif), use_ffmpeg=False))
        # truncated atom -> None, no crash
        self.assertIsNone(covers.extract_cover(self._write("trunc.m4a", mp4[: len(mp4) // 2]), use_ffmpeg=False))

    # ------------------------------------------------------------------ real fixtures + fallback
    def test_04_ffmpeg_fixtures_corrupt_and_fallback(self):
        for name, key, ext, mime in (("mp3", "mp3", "jpg", "image/jpeg"), ("flac", "flac", "png", "image/png"), ("m4a", "m4a", "jpg", "image/jpeg")):
            p = self.fx[key]
            got = covers.extract_cover(p)
            self.assertIsNotNone(got, f"{name}: embedded cover not found")
            self.assertEqual(got[1], mime)
            self.assertEqual(got[0], self.fx[ext], f"{name}: extracted bytes must equal the embedded image verbatim")
            self.assertEqual(covers.extract_cover(p, use_ffmpeg=False), got, f"{name}: pure parse result")
        for key in ("mp3_no", "m4a_no", "wav"):
            self.assertIsNone(covers.extract_cover(self.fx[key]), f"{key}: no embedded cover -> None")
        # corrupt / missing / directory / empty
        raw = self.fx["mp3"].read_bytes()
        self.assertIsNone(covers.extract_cover(self._write("trunc_id3.mp3", raw[: 60])), "truncated ID3 -> None")
        self.assertIsNone(covers.extract_cover(self._write("empty.mp3", b"")))
        self.assertIsNone(covers.extract_cover(self.tmp, use_ffmpeg=False), "directory -> None")
        self.assertIsNone(covers.extract_cover(self.tmp / "nope.mp3"), "missing -> None")
        # optional ffmpeg fallback: force pure parser to miss -> ffmpeg copies the attached stream
        with mock.patch.object(covers, "_extract_pure", return_value=None):
            fb = covers.extract_cover(self.fx["mp3"])
        self.assertEqual(fb, (self.fx["jpg"], "image/jpeg"), "ffmpeg fallback must return the same bytes")
        with mock.patch.object(covers, "_extract_pure", return_value=None):
            self.assertIsNone(covers.extract_cover(self.fx["wav"]), "fallback on a file without artwork -> None")

    # ------------------------------------------------------------------ save_cover + payload safety
    def test_05_save_cover_and_project_cover_payload(self):
        base = self.tmp / "pdir"
        shutil.rmtree(base, ignore_errors=True)
        base.mkdir(parents=True)
        # mp3 -> cover.jpg (verbatim); a stale cover.png sibling is removed; no tmp files remain
        (base / "cover.png").write_bytes(b"stale")
        rel = covers.save_cover(base, self.fx["mp3"])
        self.assertEqual(rel, "cover.jpg")
        self.assertEqual((base / "cover.jpg").read_bytes(), self.fx["jpg"])
        self.assertFalse((base / "cover.png").exists(), "stale cover.png should be removed")
        self.assertEqual(sorted(p.name for p in base.iterdir()), ["cover.jpg"], "no tmp/stray files left")
        # flac -> cover.png, webp -> cover.webp, no-cover -> None & nothing written
        d2 = self.tmp / "pdir2"
        shutil.rmtree(d2, ignore_errors=True)
        self.assertEqual(covers.save_cover(d2, self.fx["flac"]), "cover.png")
        self.assertEqual((d2 / "cover.png").read_bytes(), self.fx["png"])
        tag = _id3v23([(b"APIC", _apic_payload(3, self.webp, "image/webp"))])
        p_webp = self._write("webp_cover.mp3", _fake_mp3(tag))
        d3 = self.tmp / "pdir3"
        shutil.rmtree(d3, ignore_errors=True)
        self.assertEqual(covers.save_cover(d3, p_webp), "cover.webp")
        self.assertEqual((d3 / "cover.webp").read_bytes(), self.webp)
        d4 = self.tmp / "pdir4"
        shutil.rmtree(d4, ignore_errors=True)
        self.assertIsNone(covers.save_cover(d4, self.fx["wav"]))
        self.assertFalse(d4.exists() and any(d4.iterdir()), "no-cover save must not leave files")
        self.assertIsNone(covers.save_cover(d4, self.tmp / "missing.mp3"))

        # ---- cover_payload / project_cover_payload: valid + traversal/symlink/oversize/old project
        proj = {"id": "p_deadbeef", "source": {"cover": "cover.jpg"}}
        pdir = config.PROJECTS_DIR / "p_deadbeef"
        shutil.rmtree(pdir, ignore_errors=True)
        pdir.mkdir(parents=True)
        (pdir / "cover.jpg").write_bytes(self.fx["jpg"])
        payload = covers.project_cover_payload(proj)
        self.assertEqual(payload["mime"], "image/jpeg")
        self.assertEqual(payload["size"], len(self.fx["jpg"]))
        head, b64 = payload["data_url"].split(",", 1)
        self.assertEqual(head, "data:image/jpeg;base64")
        self.assertEqual(base64.b64decode(b64), self.fx["jpg"], "data URL must decode to the stored cover bytes")
        self.assertIsInstance(payload["size"], int)
        # old project (no source.cover) -> null even when cover.jpg exists on disk
        self.assertEqual(covers.project_cover_payload({"id": "p_deadbeef", "source": {}}), EMPTY)
        self.assertEqual(covers.project_cover_payload({"id": "p_deadbeef", "source": {"cover": None}}), EMPTY)
        self.assertEqual(covers.project_cover_payload(None), EMPTY)
        self.assertEqual(covers.project_cover_payload({"id": "p_nope", "source": {"cover": "cover.jpg"}}), EMPTY)
        # traversal / absolute / subdir / wrong name / wrong extension / symlink escape
        (pdir.parent / "outside.jpg").write_bytes(self.fx["jpg"])
        bad_rels = ["../outside.jpg", str(pdir.parent / "outside.jpg"), "sub/cover.jpg", "cover.gif", "evil.jpg", "", None, 3]
        for rel_bad in bad_rels:
            self.assertEqual(covers.cover_payload(pdir, rel_bad), EMPTY, f"unsafe rel must be rejected: {rel_bad!r}")
        (pdir / "cover.jpg").unlink()
        os_link = pdir / "cover.jpg"
        try:
            os_link.symlink_to(pdir.parent / "outside.jpg")
            self.assertEqual(covers.cover_payload(pdir, "cover.jpg"), EMPTY, "symlink escaping project dir must be rejected")
        finally:
            if os_link.is_symlink() or os_link.exists():
                os_link.unlink()
        # wrong extension/content mismatch (PNG bytes in cover.jpg) -> null; corrupt magic -> null
        (pdir / "cover.jpg").write_bytes(self.fx["png"])
        self.assertEqual(covers.cover_payload(pdir, "cover.jpg"), EMPTY, "extension/content mismatch -> null")
        (pdir / "cover.jpg").write_bytes(b"not an image at all")
        self.assertEqual(covers.cover_payload(pdir, "cover.jpg"), EMPTY)
        # oversize (8 MiB + 1) -> null; exactly 8 MiB -> accepted (size == MAX)
        (pdir / "cover.jpg").write_bytes(b"\xff\xd8\xff" + b"\x00" * MAX)
        self.assertEqual(covers.cover_payload(pdir, "cover.jpg"), EMPTY, "8 MiB + 1 cover file must be rejected")
        (pdir / "cover.jpg").write_bytes(b"\xff\xd8\xff" + b"\x00" * (MAX - 3))
        ok = covers.cover_payload(pdir, "cover.jpg")
        self.assertEqual(ok["size"], MAX, "exactly 8 MiB must be accepted")
        self.assertEqual(ok["mime"], "image/jpeg")
        shutil.rmtree(pdir, ignore_errors=True)


# =========================================================================== import / bridge / RPC
class CoversImportTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fx = _ensure_fixtures()
        cls.ups = H.WORKSPACE / "uploads"
        cls.ups.mkdir(parents=True, exist_ok=True)
        cls.up = {}
        for key in ("mp3", "flac", "m4a", "mp3_no", "m4a_no", "wav"):
            dst = cls.ups / f"covers_{cls.fx[key].name}"
            shutil.copy2(cls.fx[key], dst)
            cls.up[key] = dst
        # real NCM samples (read-only source; copied into the isolated QA workspace)
        cls.ncm_xinan = None
        cls.ncm_luzhou = None
        for key, rel in (("ncm_xinan", "u_6c8181ad/许嵩 - 心安之地.ncm"), ("ncm_luzhou", "u_8977895f/许嵩 - 庐州月.ncm")):
            src = REPO / "workspace" / "uploads" / rel
            if src.is_file():
                dst = H.copy_into_workspace(src, "uploads", f"covers_{key}.ncm")
                setattr(cls, key, dst)
        print(f"\n[setup:covers] fixtures={sorted(cls.up)}; ncm_xinan={bool(cls.ncm_xinan)} ncm_luzhou={bool(cls.ncm_luzhou)}", flush=True)

    # ------------------------------------------------------------------ helpers
    def _import(self, path: Path, label: str = "covers:import"):
        job = H.run_task(self.api, "import", {"paths": [str(path)]}, timeout=180, label=label)
        self.assertJobDone(job, label=label, log=False)
        pid = job["result"]["project_ids"][0]
        project = self.api.get_project(pid)
        self.assertIsInstance(project, dict)
        return job, pid, project

    def _pdir(self, pid: str) -> Path:
        return config.PROJECTS_DIR / pid

    def _cover_files(self, pdir: Path) -> list[str]:
        return sorted(p.name for p in pdir.iterdir() if p.is_file() and p.name.startswith("cover."))

    def _assert_null(self, payload):
        self.assertEqual(payload, EMPTY)
        self.assertIsNone(payload["data_url"])
        self.assertEqual(payload["mime"], "")
        self.assertEqual(payload["size"], 0)

    # ------------------------------------------------------------------ import with covers
    def test_01_import_embedded_covers_mp3_flac_m4a(self):
        for key, ext in (("mp3", "jpg"), ("flac", "png"), ("m4a", "jpg")):
            raw = self.fx[ext]
            job, pid, project = self._import(self.up[key], label=f"covers:import_{key}")
            self.assertEqual(project["source"].get("cover"), EMBED[key], f"{key}: source.cover")
            pdir = self._pdir(pid)
            cover_path = pdir / EMBED[key]
            self.assertTrue(cover_path.is_file(), f"{key}: cover file missing at {cover_path}")
            self.assertEqual(cover_path.read_bytes(), raw, f"{key}: stored cover bytes must equal embedded bytes verbatim")
            self.assertEqual(self._cover_files(pdir), [EMBED[key]], f"{key}: exactly one cover.* in project root")
            # never inside original/ or stems/
            self.assertFalse(any(p.name.startswith("cover.") for p in (pdir / "original").rglob("*")), f"{key}: cover leaked into original/")
            self.assertFalse(any(p.name.startswith("cover.") for p in (pdir / "stems").rglob("*")), f"{key}: cover leaked into stems/")
            logs = "\n".join(job.get("log") or [])
            self.assertIn("[导入] 已提取专辑封面", logs, f"{key}: missing cover log")
            payload = self.api.project_cover(pid)
            self.assertEqual(payload["mime"], "image/png" if ext == "png" else "image/jpeg")
            self.assertEqual(payload["size"], len(raw))
            head, b64 = payload["data_url"].split(",", 1)
            self.assertTrue(head.startswith("data:image/") and head.endswith(";base64"))
            self.assertEqual(base64.b64decode(b64), raw, f"{key}: data URL decodes to the embedded bytes")
            # state / get_project carry only the filename, never base64
            state_txt = json.dumps(self.api.get_state(), ensure_ascii=False)
            proj_txt = json.dumps(project, ensure_ascii=False)
            for txt, where in ((state_txt, "get_state"), (proj_txt, "get_project")):
                self.assertNotIn("data:image", txt, f"{where} must not embed cover data URLs")
                self.assertNotIn("base64", txt, f"{where} must not embed base64")
                self.assertNotIn(base64.b64encode(raw[:64]).decode("ascii"), txt, f"{where} must not embed cover bytes")
            st_proj = next(p for p in self.api.get_state().get("projects", []) if p.get("id") == pid)
            self.assertEqual(st_proj["source"].get("cover"), EMBED[key])
            print(f"[evidence] import {key}: cover={EMBED[key]} size={len(raw)} bytes_equal_embedded=True mime={payload['mime']}", flush=True)

    # ------------------------------------------------------------------ no cover / old projects / invalid ids
    def test_02_no_cover_old_project_and_invalid_ids(self):
        for key in ("mp3_no", "m4a_no", "wav"):
            job, pid, project = self._import(self.up[key], label=f"covers:import_{key}")
            self.assertNotIn("cover", project.get("source", {}), f"{key}: no cover -> no 'cover' key at all")
            self.assertEqual(self._cover_files(self._pdir(pid)), [], f"{key}: no cover.* file should be written")
            self.assertNotIn("[导入] 已提取专辑封面", "\n".join(job.get("log") or []))
            self._assert_null(self.api.project_cover(pid))
            self.assertEqual(self.api.get_project(pid)["state"], "imported")
        # old project: no source.cover field; a stray cover.jpg on disk must NOT be served
        _, pid, project = self._import(self.up["wav"], label="covers:old_project")
        pdir = self._pdir(pid)
        (pdir / "cover.jpg").write_bytes(self.fx["jpg"])
        project["source"].pop("cover", None)
        store.save_project(project)
        self._assert_null(self.api.project_cover(pid))
        # invalid project ids / types -> null payload, never an exception
        for bad in ("p_nope", "", "../../etc", "p_zzzzzzzz", None, 123, {"x": 1}, ["p_x"]):
            self._assert_null(self.api.project_cover(bad))
        # malicious source.cover values pointing outside / to wrong types -> null
        (H.WORKSPACE / "outside_cover.jpg").write_bytes(self.fx["jpg"])
        for evil in ("../outside_cover.jpg", str(H.WORKSPACE / "outside_cover.jpg"), "sub/cover.jpg", "cover.gif", "cover.jpg/../x"):
            project["source"]["cover"] = evil
            store.save_project(project)
            self._assert_null(self.api.project_cover(pid))
        project["source"].pop("cover", None)
        store.save_project(project)

    # ------------------------------------------------------------------ corrupt / oversize / symlink cover file
    def test_03_corrupt_oversize_and_symlink_cover_files(self):
        _, pid, project = self._import(self.up["mp3"], label="covers:security")
        pdir = self._pdir(pid)
        cover = pdir / "cover.jpg"
        original = cover.read_bytes()
        try:
            # bad magic
            cover.write_bytes(b"this is not an image")
            self._assert_null(self.api.project_cover(pid))
            # empty file
            cover.write_bytes(b"")
            self._assert_null(self.api.project_cover(pid))
            # PNG bytes under cover.jpg -> ext/content mismatch
            cover.write_bytes(self.fx["png"])
            self._assert_null(self.api.project_cover(pid))
            # oversize (> 8 MiB)
            cover.write_bytes(b"\xff\xd8\xff" + b"\x00" * MAX)  # > 8 MiB -> rejected
            self._assert_null(self.api.project_cover(pid))
            # symlink escaping the project dir
            cover.unlink()
            outside = H.WORKSPACE / "outside_cover.jpg"
            outside.write_bytes(self.fx["jpg"])
            cover.symlink_to(outside)
            self._assert_null(self.api.project_cover(pid))
            cover.unlink()
            # missing file
            self._assert_null(self.api.project_cover(pid))
            # restore -> works again
            cover.write_bytes(original)
            payload = self.api.project_cover(pid)
            self.assertEqual(payload["size"], len(original))
            self.assertEqual(base64.b64decode(payload["data_url"].split(",", 1)[1]), original)
        finally:
            if cover.is_symlink() or cover.exists():
                cover.unlink()
            cover.write_bytes(original)

    # ------------------------------------------------------------------ delete + rollback
    def test_04_delete_project_and_rollback(self):
        _, pid, project = self._import(self.up["mp3"], label="covers:delete")
        pdir = self._pdir(pid)
        self.assertTrue((pdir / "cover.jpg").is_file())
        self.assertTrue(bool(self.api.project_cover(pid)["data_url"]))
        self.assertTrue(self.api.delete_project(pid))
        self.assertFalse(pdir.exists(), "delete_project must remove the project dir incl. cover")
        self._assert_null(self.api.project_cover(pid))

        # _import_one failure after cover extraction -> pdir (incl. cover/tmp) rolled back
        before = {p.name for p in config.PROJECTS_DIR.iterdir() if p.is_dir()}
        job = _FakeJob()
        with mock.patch.object(separation.store, "save_project", side_effect=RuntimeError("boom-save")):
            with self.assertRaises(RuntimeError):
                separation._import_one(job, self.up["mp3"], 0, 50)
        after = {p.name for p in config.PROJECTS_DIR.iterdir() if p.is_dir()}
        self.assertEqual(after, before, "failed import must not leave a project dir behind")
        self.assertFalse((config.PROJECTS_DIR / "p_failed").exists())
        # no stray .cover.*.tmp anywhere in PROJECTS_DIR
        stray = [p for p in config.PROJECTS_DIR.rglob("*") if p.is_file() and p.name.startswith(".cover.")]
        self.assertEqual(stray, [], f"no cover tmp files should remain: {stray}")
        self.assertNotIn("[导入] 已提取专辑封面", "\n".join(job.logs), "cover success must not be logged when import rolls back")

    # ------------------------------------------------------------------ real NCM samples
    def test_05_real_ncm_samples(self):
        if not (self.ncm_xinan and self.ncm_luzhou):
            self.skipTest("real .ncm fixtures not present in workspace/uploads")
        # 心安之地: decrypted mp3 embeds a JPEG APIC (262,429 B) -> extracted verbatim
        job, pid, project = self._import(self.ncm_xinan, label="covers:ncm_xinan")
        self.assertEqual(project["source"].get("cover"), "cover.jpg")
        pdir = self._pdir(pid)
        cover_path = pdir / "cover.jpg"
        self.assertTrue(cover_path.is_file())
        decrypted = sorted((pdir / "original").glob("*.mp3"))
        self.assertTrue(decrypted, f"decrypted mp3 should live in original/: {list((pdir / 'original').iterdir())}")
        pure = covers.extract_cover(decrypted[0], use_ffmpeg=False)
        self.assertIsNotNone(pure, "decrypted NCM mp3 should contain a cover")
        self.assertEqual(cover_path.read_bytes(), pure[0], "stored cover must equal the decrypted mp3's embedded bytes")
        self.assertEqual(len(pure[0]), 262429, "心安之地 embedded JPEG should be 262,429 bytes")
        self.assertEqual(pure[1], "image/jpeg")
        payload = self.api.project_cover(pid)
        self.assertEqual(payload["size"], 262429)
        self.assertEqual(payload["mime"], "image/jpeg")
        self.assertEqual(base64.b64decode(payload["data_url"].split(",", 1)[1]), pure[0])
        self.assertIn("[导入] 已提取专辑封面", "\n".join(job.get("log") or []))
        # 庐州月: decrypted mp3 has no cover -> import succeeds, no cover field/file, null payload
        job2, pid2, project2 = self._import(self.ncm_luzhou, label="covers:ncm_luzhou")
        self.assertNotIn("cover", project2.get("source", {}))
        self.assertEqual(self._cover_files(self._pdir(pid2)), [])
        self.assertNotIn("[导入] 已提取专辑封面", "\n".join(job2.get("log") or []))
        self._assert_null(self.api.project_cover(pid2))
        print(f"[evidence] NCM: 心安之地 cover.jpg={len(pure[0])}B (==decrypted APIC); 庐州月 no cover; both imported OK", flush=True)

    # ------------------------------------------------------------------ RPC + allowlists
    def test_06_rpc_project_cover_and_allowlists(self):
        # static allowlist consistency: backend + electron preload/main must expose project_cover
        self.assertIn("project_cover", rpc_server.ALLOWED_METHODS)
        self.assertIn("'project_cover'", (REPO / "electron" / "preload.js").read_text("utf-8"))
        self.assertIn("'project_cover'", (REPO / "electron" / "main.js").read_text("utf-8"))
        _, pid, _project = self._import(self.up["mp3"], label="covers:rpc")
        raw = self.fx["jpg"]
        # direct Api call
        direct = self.api.project_cover(pid)
        self.assertEqual(direct["size"], len(raw))
        self.assertEqual(base64.b64decode(direct["data_url"].split(",", 1)[1]), raw)
        # over the real stdio JSON-RPC server (same protocol Electron uses)
        client = H.RpcClient(env=H.bridge_env())
        try:
            rpc_payload = client.request("project_cover", pid, timeout=30)
            self.assertEqual(rpc_payload, direct, "RPC project_cover must match Api.project_cover")
            self.assertEqual(rpc_payload["mime"], "image/jpeg")
            self.assertEqual(base64.b64decode(rpc_payload["data_url"].split(",", 1)[1]), raw)
            self._assert_null(client.request("project_cover", "p_nope", timeout=30))
            self._assert_null(client.request("project_cover", "", timeout=30))
            state_over_rpc = client.request("get_state", timeout=30)
            self.assertNotIn("data:image", json.dumps(state_over_rpc, ensure_ascii=False))
            self.assertNotIn("base64", json.dumps(state_over_rpc, ensure_ascii=False))
            proj_rpc = client.request("get_project", pid, timeout=30)
            self.assertEqual(proj_rpc["source"].get("cover"), "cover.jpg")
            self.assertNotIn("data:image", json.dumps(proj_rpc, ensure_ascii=False))
        finally:
            client.close()
        print(f"[evidence] RPC project_cover: ok size={direct['size']} mime={direct['mime']}; invalid ids -> null; state has no base64", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
