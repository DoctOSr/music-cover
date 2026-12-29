"""QA independent verification for v0.2.4 §11.1 album-cover feature (local candidate, unpublished).

Independent of pipeline's own ``tests/test_covers_v024.py``: builds its own fixtures with PIL + ffmpeg + mutagen
(and uses the REAL ``.ncm`` samples in the repo workspace), then verifies:

  A. Pure extraction / storage safety (``backend.covers``):
     - MP3 ID3v2 APIC (PNG), FLAC PICTURE (JPEG), M4A covr (PNG + JPEG) -> exact embedded bytes + mime;
     - front cover type 3 preferred over a type-0 picture (MP3 + FLAC, two pictures in different formats);
     - WebP magic accepted (hand-built RIFF/WEBP payload, verbatim); GIF/BMP rejected;
     - oversized (> 8 MiB = 8,388,608 bytes) rejected; exactly 8 MiB accepted;
     - forged/garbage bytes with a fake image mime rejected; no-cover wav/mp3/ogg -> None;
     - ``save_cover`` writes ``cover.<ext>`` atomically, removes stale ``cover.*`` siblings, leaves no ``.tmp``;
       no-cover / missing / invalid audio -> None and writes nothing.
  B. Real import pipeline (``import`` task) + ``bridge.project_cover``:
     - mp3 / flac / m4a with covers -> ``source.cover`` = plain filename, file bytes == embedded bytes, project_cover
       data_url decodes to the same bytes with correct mime/size; cover lives in the project root (not original/stems);
     - no-cover files (wav / mp3 / ogg) -> import OK, **no ``cover`` key** in ``source``, project_cover null;
     - bad-magic / oversize / GIF cover -> import OK, no cover, no error;
     - type-3 front-cover MP3 import -> uses the front picture;
     - **real NCM**: decrypted 心安之地.ncm (embedded JPEG, 262,429 B) -> import -> cover.jpg bytes == APIC bytes;
       庐州月.ncm (no cover) -> import OK, no cover;
     - ``get_state`` / ``get_project`` never contain base64 / data URLs;
     - ``project_cover`` is safe for invalid project id, missing field, deleted/missing file, ``../`` / absolute /
       symlink escape, and ignores a cover file when ``source.cover`` is absent;
     - deleting a project removes its cover with the project directory.
  C. Rollback: an import that fails after cover extraction leaves no ``cover.*`` / project dir behind.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

import _helpers as H

H.setup_env()
from PIL import Image, ImageDraw  # noqa: E402
from mutagen import File as MutagenFile  # noqa: E402
from mutagen.flac import FLAC, Picture  # noqa: E402
from mutagen.id3 import APIC, ID3  # noqa: E402
from mutagen.mp4 import MP4, MP4Cover  # noqa: E402

from backend import covers, ncm  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
NCM_COVER_SRC = Path("/Users/music/tool/music-cover/workspace/uploads/u_6c8181ad/许嵩 - 心安之地.ncm")
NCM_NOC0VER_SRC = Path("/Users/music/tool/music-cover/workspace/uploads/u_8977895f/许嵩 - 庐州月.ncm")
JPEG_MAGIC = b"\xff\xd8\xff\xe0"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MAX = covers.MAX_COVER_BYTES


def _run_ff(args: list[str]) -> None:
    p = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr[-300:]}")


def _make_img(path: Path, size: int, bg: tuple[int, int, int], accent: tuple[int, int, int], label: str) -> bytes:
    im = Image.new("RGB", (size, size), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([size // 6, size // 6, size * 5 // 6, size * 5 // 6], fill=accent)
    d.ellipse([size // 3, size // 3, size * 2 // 3, size * 2 // 3], fill=(18, 18, 22))
    d.text((10, 10), label, fill=(255, 255, 255))
    im.save(path)
    return path.read_bytes()


def _webp_bytes() -> bytes:
    """Minimal RIFF/WEBP container with a VP8L chunk (magic-only acceptance check; no libwebp needed)."""
    payload = b"\x2f" + b"\x00" * 15  # arbitrary VP8L-ish payload
    chunk = b"VP8L" + struct.pack("<I", len(payload)) + payload + (b"\x00" if len(payload) % 2 else b"")
    body = b"WEBP" + chunk
    return b"RIFF" + struct.pack("<I", len(body)) + body


class CoverIndependentTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}
        cls.tmp = Path(tempfile.mkdtemp(prefix="qa-v024-cover-", dir=str(H.WORKSPACE)))
        t = cls.tmp
        # ---- cover images (distinct sizes/bytes so front-cover choice is unambiguous)
        cls.png_a = _make_img(t / "cover_a.png", 300, (26, 86, 156), (242, 204, 64), "A")
        cls.jpg_b = _make_img(t / "cover_b.jpg", 320, (156, 40, 72), (120, 226, 124), "B")
        cls.webp = _webp_bytes()
        assert cls.png_a[:8] == PNG_MAGIC and cls.jpg_b[:3] == b"\xff\xd8\xff" and cls.webp[:4] == b"RIFF"
        # ---- base audio (2 s, 44.1k mono wav)
        cls.base_wav = t / "base.wav"
        with wave.open(str(cls.base_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"".join(struct.pack("<h", int(6000 * __import__("math").sin(2 * 3.141592653589793 * 220 * i / 44100))) for i in range(44100 * 2)))
        f = t / "with_cover.mp3"
        _run_ff(["-i", str(cls.base_wav), "-i", str(t / "cover_a.png"), "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-b:a", "128k", "-id3v2_version", "3", "-c:v", "copy", "-disposition:v", "attached_pic", str(f)])
        cls.mp3 = f
        f = t / "with_cover.flac"
        _run_ff(["-i", str(cls.base_wav), "-i", str(t / "cover_b.jpg"), "-map", "0:a", "-map", "1:v", "-c:a", "flac", "-c:v", "copy", "-disposition:v", "attached_pic", str(f)])
        cls.flac = f
        f = t / "with_cover.m4a"
        _run_ff(["-i", str(cls.base_wav), "-i", str(t / "cover_a.png"), "-map", "0:a", "-map", "1:v", "-c:a", "aac", "-b:a", "128k", "-c:v", "copy", "-disposition:v", "attached_pic", str(f)])
        cls.m4a = f
        f = t / "with_cover_jpg.m4a"
        _run_ff(["-i", str(cls.base_wav), "-i", str(t / "cover_b.jpg"), "-map", "0:a", "-map", "1:v", "-c:a", "aac", "-b:a", "128k", "-c:v", "copy", "-disposition:v", "attached_pic", str(f)])
        cls.m4a_jpg = f
        f = t / "no_cover.mp3"
        _run_ff(["-i", str(cls.base_wav), "-c:a", "libmp3lame", "-b:a", "128k", str(f)])
        cls.no_mp3 = f
        f = t / "no_cover.ogg"
        try:
            _run_ff(["-i", str(cls.base_wav), "-c:a", "libopus", "-b:a", "96k", str(f)])
        except RuntimeError:
            _run_ff(["-i", str(cls.base_wav), "-c:a", "vorbis", "-strict", "-2", "-q:a", "3", str(f)])
        cls.no_ogg = f
        # ---- front cover type 3 priority (two pictures: type 0 PNG + type 3 JPEG -> expect JPEG cover_b bytes)
        f = t / "front_priority.mp3"
        shutil.copyfile(cls.mp3, f)
        id3 = ID3(str(f))
        id3.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Front", data=cls.jpg_b))
        id3.save(str(f))
        cls.mp3_front = f
        f = t / "front_priority.flac"
        shutil.copyfile(cls.flac, f)
        fl = FLAC(str(f))
        fl.clear_pictures()
        p0 = Picture(); p0.type = 0; p0.mime = "image/png"; p0.data = cls.png_a
        p3 = Picture(); p3.type = 3; p3.mime = "image/jpeg"; p3.data = cls.jpg_b
        fl.add_picture(p0); fl.add_picture(p3); fl.save(str(f))
        cls.flac_front = f
        # ---- WebP / GIF / BMP / garbage / oversize APIC payloads
        def _tagged(name: str, mime: str, data: bytes) -> Path:
            f = t / name
            shutil.copyfile(cls.no_mp3, f)
            id3 = ID3(str(f))
            if id3.getall("APIC"):
                id3.delall("APIC")
            id3.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))
            id3.save(str(f))
            return f
        cls.mp3_webp = _tagged("cover_webp.mp3", "image/webp", cls.webp)
        cls.mp3_gif = _tagged("cover_gif.mp3", "image/gif", b"GIF89a" + b"\x00" * 64)
        cls.mp3_bmp = _tagged("cover_bmp.mp3", "image/bmp", b"BM" + b"\x00" * 64)
        cls.mp3_garbage = _tagged("cover_garbage.mp3", "image/jpeg", b"NOT-AN-IMAGE-" * 40)
        big = JPEG_MAGIC + b"\x00" * (MAX + 1024 - len(JPEG_MAGIC))  # > 8 MiB
        cls.mp3_oversize = _tagged("cover_oversize.mp3", "image/jpeg", big)
        exact = JPEG_MAGIC + b"\x00" * (MAX - len(JPEG_MAGIC))  # exactly 8 MiB -> allowed
        cls.mp3_exact = _tagged("cover_exact8m.mp3", "image/jpeg", exact)
        # ---- pseudo-audio: ID3 tag with a valid cover but no MPEG audio frames (import must fail & roll back)
        f = t / "fake_audio_with_cover.mp3"
        id3 = ID3()
        id3.add(APIC(encoding=3, mime="image/png", type=3, desc="Cover", data=cls.png_a))
        id3.save(str(f), v2_version=3)
        with open(f, "ab") as fh:
            fh.write(b"\x00" * 4096)
        cls.fake_with_cover = f
        print(f"\n[setup] cover fixtures in {t}: png={len(cls.png_a)}B jpg={len(cls.jpg_b)}B webp={len(cls.webp)}B; mp3/flac/m4a + ncm samples exist={NCM_COVER_SRC.is_file()}/{NCM_NOC0VER_SRC.is_file()}", flush=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)
        super().tearDownClass()

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v024_covers_indep_evidence.json", self.evidence)

    # ------------------------------------------------------------------ helpers
    def _import(self, src: Path, *, name: str | None = None, label: str = "v024:import", timeout: float = 120):
        p = H.copy_into_workspace(src, "uploads", f"v024_{src.name}" if src.suffix.lower() != ".ncm" else f"v024_{label.replace(':', '_')}.ncm")
        params: dict = {"paths": [str(p)]}
        if name:
            params["name"] = name
        job = H.run_task(self.api, "import", params, timeout=timeout, label=f"{label}_{src.stem[:10]}", poll=0.2)
        return job, p

    def _ok_import(self, src: Path, *, name: str | None = None, label: str = "v024:import", timeout: float = 120) -> tuple[str, dict, dict]:
        job, p = self._import(src, name=name, label=label, timeout=timeout)
        self.assertEqual(job.get("status"), "done", f"import failed ({src.name}): {H.job_brief(job)}")
        res = job.get("result") or {}
        pids = res.get("project_ids") or []
        self.assertEqual(len(pids), 1, f"expected 1 project id: {res}")
        pid = pids[0]
        proj = self.api.get_project(pid)
        self.assertIsNotNone(proj, f"project missing: {pid}")
        P = H.WORKSPACE / "projects" / pid
        self.assertTrue(P.is_dir(), f"project dir missing: {P}")
        return pid, proj, job

    def _cover_file(self, pdir: Path, rel: str | None) -> Path | None:
        if not rel:
            return None
        p = pdir / rel
        self.assertTrue(p.is_file(), f"source.cover={rel!r} but file missing: {p}")
        self.assertTrue(p.resolve().parent == pdir.resolve(), f"cover must live directly in project dir: {p}")
        self.assertNotIn("original", p.parts)
        self.assertNotIn("stems", p.parts)
        return p

    def _assert_payload(self, payload: dict, expected: bytes, mime: str, tag: str):
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload.get("mime"), mime, f"{tag}: mime")
        self.assertEqual(payload.get("size"), len(expected), f"{tag}: size")
        url = payload.get("data_url") or ""
        self.assertTrue(url.startswith(f"data:{mime};base64,"), f"{tag}: data_url prefix wrong: {url[:40]!r}")
        raw = base64.b64decode(url.split(",", 1)[1])
        self.assertEqual(raw, expected, f"{tag}: data_url bytes must equal embedded cover bytes")

    # ------------------------------------------------------------------ A. extraction / storage safety
    def test_01_extract_bytes_mime_and_front_priority(self):
        ev = {}
        cases = [
            ("mp3 APIC png", self.mp3, self.png_a, "image/png", "cover.png"),
            ("flac PICTURE jpg", self.flac, self.jpg_b, "image/jpeg", "cover.jpg"),
            ("m4a covr png", self.m4a, self.png_a, "image/png", "cover.png"),
            ("m4a covr jpg", self.m4a_jpg, self.jpg_b, "image/jpeg", "cover.jpg"),
            ("mp3 front type3 > other type0", self.mp3_front, self.jpg_b, "image/jpeg", "cover.jpg"),
            ("flac front type3 > other type0", self.flac_front, self.jpg_b, "image/jpeg", "cover.jpg"),
            ("mp3 WebP magic (verbatim)", self.mp3_webp, self.webp, "image/webp", "cover.webp"),
        ]
        for tag, path, want, mime, fname in cases:
            got = covers.extract_cover(path)
            self.assertIsNotNone(got, f"{tag}: extract_cover returned None")
            data, gmime = got
            self.assertEqual(data, want, f"{tag}: bytes must be verbatim embedded bytes (len {len(data)} vs {len(want)})")
            self.assertEqual(gmime, mime, f"{tag}: mime")
            ev[tag] = {"bytes": len(data), "mime": gmime}
            # save_cover: atomic write, stale sibling removed, no tmp left
            pdir = self.tmp / ("save_" + fname.replace(".", "_"))
            pdir.mkdir(parents=True, exist_ok=True)
            # seed a stale cover of another extension
            (pdir / ("cover.png" if fname != "cover.png" else "cover.jpg")).write_bytes(b"stale")
            rel = covers.save_cover(pdir, path)
            self.assertEqual(rel, fname, f"{tag}: save_cover filename")
            self.assertEqual((pdir / rel).read_bytes(), want, f"{tag}: stored bytes")
            self.assertEqual([p.name for p in pdir.glob("cover.*")], [fname], f"{tag}: stale sibling not removed: {[p.name for p in pdir.iterdir()]}")
            self.assertEqual([p.name for p in pdir.glob(".cover.*")], [], f"{tag}: tmp file left behind")
        for tag, path in (("no-cover wav", self.base_wav), ("no-cover mp3", self.no_mp3), ("no-cover ogg", self.no_ogg),
                          ("gif rejected", self.mp3_gif), ("bmp rejected", self.mp3_bmp), ("garbage-magic rejected", self.mp3_garbage)):
            self.assertIsNone(covers.extract_cover(path), f"{tag}: expected None")
            pdir = self.tmp / ("none_" + tag.replace(" ", "_").replace("-", "_"))
            pdir.mkdir(parents=True, exist_ok=True)
            self.assertIsNone(covers.save_cover(pdir, path), f"{tag}: save_cover should return None")
            self.assertEqual(sorted(p.name for p in pdir.iterdir()), [], f"{tag}: nothing should be written")
        # missing file / directory path -> None, never raises
        self.assertIsNone(covers.extract_cover(self.tmp / "nope.mp3"))
        self.assertIsNone(covers.extract_cover(self.tmp))
        self.evidence["extract"] = ev
        print(f"\n[evidence] extract/save: {len(cases)} cover formats verbatim + front-3 priority (mp3/flac) + webp magic; 6 no-cover/invalid -> None; save_cover atomic/stale-clean/no-tmp", flush=True)

    def test_02_size_limit_boundary(self):
        # > 8 MiB rejected at extraction
        self.assertIsNone(covers.extract_cover(self.mp3_oversize), "oversized cover (>8 MiB) must be ignored")
        # exactly 8 MiB accepted and bytes verbatim
        got = covers.extract_cover(self.mp3_exact)
        self.assertIsNotNone(got, "exactly 8 MiB cover should be accepted (len > MAX rejected, == allowed)")
        data, mime = got
        self.assertEqual(len(data), MAX)
        self.assertEqual(mime, "image/jpeg")
        self.assertTrue(data.startswith(JPEG_MAGIC))
        # helper-level magic detection
        self.assertIsNotNone(covers.detect_image(self.png_a))
        self.assertIsNotNone(covers.detect_image(self.jpg_b))
        self.assertIsNotNone(covers.detect_image(self.webp))
        self.assertIsNone(covers.detect_image(b"GIF89a" + b"\x00" * 20))
        self.assertIsNone(covers.detect_image(b""))
        self.evidence["size_limit"] = {"max": MAX, "oversize_rejected": True, "exact_max_accepted": True}
        print(f"\n[evidence] size limit: > {MAX} rejected; == {MAX} accepted verbatim; magic detection png/jpg/webp ok, gif/none rejected", flush=True)

    # ------------------------------------------------------------------ B. real import + project_cover
    def test_03_import_with_cover_mp3_flac_m4a(self):
        ev = {}
        before = self.api.get_state()
        for tag, src, emb, mime, fname in (
            ("mp3", self.mp3, self.png_a, "image/png", "cover.png"),
            ("flac", self.flac, self.jpg_b, "image/jpeg", "cover.jpg"),
            ("m4a", self.m4a, self.png_a, "image/png", "cover.png"),
            ("mp3-front-type3", self.mp3_front, self.jpg_b, "image/jpeg", "cover.jpg"),
        ):
            pid, proj, job = self._ok_import(src, label=f"v024:{tag}")
            src_obj = proj.get("source") or {}
            self.assertEqual(src_obj.get("cover"), fname, f"{tag}: source.cover={src_obj.get('cover')!r}")
            self.assertNotIn("/", str(src_obj.get("cover")))
            pdir = H.WORKSPACE / "projects" / pid
            cf = self._cover_file(pdir, src_obj.get("cover"))
            self.assertEqual(cf.read_bytes(), emb, f"{tag}: stored cover bytes must equal embedded bytes")
            payload = self.api.project_cover(pid)
            self._assert_payload(payload, emb, mime, tag)
            # cover must not be duplicated into original/ or stems/
            for sub in ("original", "stems"):
                d = pdir / sub
                if d.is_dir():
                    self.assertFalse([p for p in d.rglob("cover.*")], f"{tag}: cover leaked into {sub}/")
            log = "\n".join(job.get("log") or [])
            self.assertIn("封面", log, f"{tag}: import log should mention cover extraction: {log[-200:]}")
            ev[tag] = {"pid": pid, "cover": src_obj.get("cover"), "bytes": len(emb), "mime": mime, "log_has_cover": True}
        # state/project payloads must not embed base64 cover data
        st = self.api.get_state()
        dump = json.dumps(st, ensure_ascii=False)
        self.assertNotIn("data:image", dump, "get_state must not contain cover data URLs")
        for pid3 in st.get("projects", []):
            pj = self.api.get_project(pid3["id"])
            d2 = json.dumps(pj, ensure_ascii=False)
            self.assertNotIn("data:image", d2, f"get_project({pid3['id']}) must not contain cover data URLs")
        self.evidence["import_cover"] = ev
        print(f"\n[evidence] import+project_cover: mp3/flac/m4a/front-type3 -> source.cover + cover.* bytes == embedded, data_url decodes identical, mime/size ok, no original/stems leak, no base64 in state/get_project", flush=True)

    def test_04_import_no_cover_and_invalid_covers(self):
        ev = {}
        for tag, src in (("wav-no-cover", self.base_wav), ("mp3-no-cover", self.no_mp3), ("ogg-no-cover", self.no_ogg),
                         ("gif-cover", self.mp3_gif), ("bmp-cover", self.mp3_bmp), ("garbage-cover", self.mp3_garbage),
                         ("oversize-cover", self.mp3_oversize)):
            pid, proj, job = self._ok_import(src, label=f"v024:{tag}")
            self.assertEqual(job.get("status"), "done", f"{tag}: import must succeed")
            src_obj = proj.get("source") or {}
            self.assertNotIn("cover", src_obj, f"{tag}: no cover key expected in source: {src_obj}")
            pdir = H.WORKSPACE / "projects" / pid
            self.assertEqual([p.name for p in pdir.glob("cover.*")], [], f"{tag}: no cover.* should be written")
            payload = self.api.project_cover(pid)
            self.assertEqual(payload, {"data_url": None, "mime": "", "size": 0}, f"{tag}: project_cover must be null payload")
            ev[tag] = {"pid": pid, "source_keys": sorted(src_obj.keys())}
        self.evidence["import_no_cover"] = ev
        print(f"\n[evidence] no-cover/invalid imports: wav/mp3/ogg + gif/bmp/garbage/oversize -> import OK, no source.cover key, no cover.*, project_cover data_url=null", flush=True)

    def test_05_real_ncm_cover_and_nocover(self):
        if not NCM_COVER_SRC.is_file():
            self.skipTest(f"real NCM samples not present: {NCM_COVER_SRC}")
        # expected embedded cover bytes: decrypt to temp and read the APIC of the decrypted mp3
        dec_dir = self.tmp / "ncm_dec"
        dec = ncm.decrypt(NCM_COVER_SRC, dec_dir)
        dec_path = Path(dec["path"])
        m = MutagenFile(str(dec_path))
        apics = m.tags.getall("APIC") if m.tags else []
        self.assertTrue(apics, "decrypted 心安之地.ncm should carry an embedded cover")
        emb = apics[0].data
        mime = "image/jpeg" if emb[:3] == b"\xff\xd8\xff" else "image/png"
        self.assertEqual(mime, "image/jpeg")
        self.assertEqual(len(emb), 262429, f"expected the known 262,429-byte JPEG APIC, got {len(emb)}")
        pid, proj, job = self._ok_import(NCM_COVER_SRC, name="NCM 带封面验收", label="v024:ncm_cover", timeout=180)
        src_obj = proj.get("source") or {}
        self.assertEqual(src_obj.get("cover"), "cover.jpg", f"ncm cover: source.cover={src_obj.get('cover')!r}")
        pdir = H.WORKSPACE / "projects" / pid
        cf = self._cover_file(pdir, src_obj.get("cover"))
        self.assertEqual(cf.read_bytes(), emb, "NCM cover.jpg must equal the decrypted mp3 APIC bytes")
        self._assert_payload(self.api.project_cover(pid), emb, "image/jpeg", "ncm-cover")
        self.assertEqual(proj.get("name"), "NCM 带封面验收")
        # 庐州月.ncm has no cover
        pid2, proj2, job2 = self._ok_import(NCM_NOC0VER_SRC, name="NCM 无封面验收", label="v024:ncm_nocover", timeout=180)
        src2 = proj2.get("source") or {}
        self.assertNotIn("cover", src2, f"ncm no-cover: unexpected cover key: {src2}")
        self.assertEqual(self.api.project_cover(pid2), {"data_url": None, "mime": "", "size": 0})
        self.evidence["ncm"] = {"cover_pid": pid, "cover_bytes": len(emb), "cover": "cover.jpg", "nocover_pid": pid2}
        print(f"\n[evidence] REAL NCM: 心安之地.ncm -> cover.jpg == decrypted APIC ({len(emb):,}B JPEG); 庐州月.ncm -> no cover, import OK", flush=True)

    def test_06_project_cover_safety_and_delete(self):
        pid, proj, _ = self._ok_import(self.mp3, name="v024 封面安全测试", label="v024:safety")
        pdir = H.WORKSPACE / "projects" / pid
        pjson = pdir / "project.json"
        orig = pjson.read_text("utf-8")
        safe = {"data_url": None, "mime": "", "size": 0}
        # invalid project ids -> null payload, never raises
        for bad in ("p_nope", "", "p_../x", "x" * 120):
            self.assertEqual(self.api.project_cover(bad), safe, f"invalid id {bad!r} should return null payload")
        # outside file to attempt escaping the project dir
        outside = pdir.parent / "outside_cover.jpg"
        outside.write_bytes(self.jpg_b)

        def _set_cover(val):
            data = json.loads(orig)
            if val is None:
                data["source"].pop("cover", None)
            else:
                data["source"]["cover"] = val
            pjson.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")

        try:
            for bad_rel in ("../outside_cover.jpg", str(outside), "sub/cover.jpg", "cover.jpg/../x", "cover.exe"):
                _set_cover(bad_rel)
                self.assertEqual(self.api.project_cover(pid), safe, f"unsafe source.cover={bad_rel!r} must be rejected")
            # missing file (source.cover points to a non-existent filename); keep the real cover.png for later
            real_cover = pdir / "cover.png"
            hidden = pdir / ".hidden_cover_backup.png"
            if real_cover.exists():
                real_cover.rename(hidden)
            _set_cover("cover.png")
            self.assertEqual(self.api.project_cover(pid), safe, "missing cover file -> null payload")
            if hidden.exists():
                hidden.rename(real_cover)
            # field absent even though a valid cover.jpg exists on disk -> null (field is authoritative)
            (pdir / "cover.jpg").write_bytes(self.jpg_b)
            _set_cover(None)
            self.assertEqual(self.api.project_cover(pid), safe, "cover.jpg on disk without source.cover must NOT be served")
            # symlink escape: cover.jpg -> outside file (valid name, valid magic) must be rejected
            (pdir / "cover.jpg").unlink()
            os.symlink(outside, pdir / "cover.jpg")
            _set_cover("cover.jpg")
            self.assertEqual(self.api.project_cover(pid), safe, "symlink escaping project dir must be rejected")
        finally:
            pjson.write_text(orig, "utf-8")
            try:
                (pdir / "cover.jpg").unlink()
            except OSError:
                pass
            outside.unlink(missing_ok=True)
        # restored project works again
        payload = self.api.project_cover(pid)
        self._assert_payload(payload, self.png_a, "image/png", "restored")
        # delete project -> cover removed with the project dir; project_cover null afterwards
        ok = self.api.delete_project(pid)
        self.assertTrue(ok, "delete_project should return True")
        self.assertFalse(pdir.exists(), "project dir (incl. cover) must be removed")
        self.assertEqual(self.api.project_cover(pid), safe, "deleted project -> null payload")
        self.evidence["safety"] = {"path_escape_rejected": True, "absolute_rejected": True, "missing_file_null": True, "no_field_null": True, "symlink_rejected": True, "delete_removes_cover": True}
        print("\n[evidence] project_cover safety: invalid ids / ../ / absolute / missing / no-field / symlink escape -> null; restored ok; delete removes cover; never raised", flush=True)

    def test_07_failed_import_rolls_back_cover(self):
        before = {p["id"] for p in self.api.get_state().get("projects", [])}
        pdirs_before = {p.name for p in (H.WORKSPACE / "projects").iterdir() if p.is_dir()}
        job, _p = self._import(self.fake_with_cover, name="v024 回滚测试", label="v024:rollback")
        self.assertNotEqual(job.get("status"), "done", f"pseudo-audio import should fail: {H.job_brief(job)}")
        after = {p["id"] for p in self.api.get_state().get("projects", [])}
        self.assertEqual(before, after, "failed import must not create a project")
        pdirs_after = {p.name for p in (H.WORKSPACE / "projects").iterdir() if p.is_dir()}
        self.assertEqual(pdirs_before, pdirs_after, f"failed import leaked project dir(s): {pdirs_after - pdirs_before}")
        leaked = [str(p) for p in (H.WORKSPACE / "projects").rglob("cover.*") if p.parent.name not in before]
        self.assertEqual(leaked, [], f"failed import leaked cover file(s): {leaked}")
        self.evidence["rollback"] = {"import_status": job.get("status"), "new_projects": 0, "leaked_covers": 0}
        print(f"\n[evidence] failed import (ID3 cover + garbage audio): status={job.get('status')}, 0 new projects, 0 leaked cover.* / project dirs", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
