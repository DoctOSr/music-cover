"""Embedded album-art (cover) extraction for MusicCover Studio (CONTRACT_V2 §11.1, v0.2.4).

Pure-Python readers for artwork embedded in the audio files users import:

- MP3: ID3v2.2 ``PIC`` / ID3v2.3 & v2.4 ``APIC`` frames (front cover, picture type 3,
  preferred; UTF-16 / ISO / UTF-8 descriptions handled);
- FLAC: native ``PICTURE`` metadata block (type 3 preferred);
- M4A/MP4: ``covr`` atom inside ``moov/udta/meta/ilst`` (JPEG / PNG / WebP payloads;
  64-bit atom sizes handled);
- NCM: after ``backend.ncm.decrypt`` writes the decrypted MP3/FLAC, the very same
  extractors apply (NCM itself is never parsed here);
- optional ffmpeg fallback: **only** when pure parsing found nothing and an ffmpeg binary
  is resolvable (``-map 0:v:0 -c:v copy -f image2pipe pipe:1``; failures/timeouts ignored).

Safety / limits
---------------
- Artwork must pass magic validation (JPEG / PNG / WebP) and be <= 8 MiB
  (``MAX_COVER_BYTES = 8 * 1024 * 1024``); unsupported, forged, corrupt or oversized
  artwork is silently ignored (``None``) — cover handling must never fail an import.
- Pure-parsed bytes are preserved **verbatim** (no transcoding / normalisation); the
  ffmpeg fallback copies the original stream as-is (``-c:v copy``) as well.
- Parser sizes are capped (ID3 tag, FLAC metadata block, MP4 ``moov``) so malformed files
  cannot trigger unbounded work.
- Stored cover files live only at ``<project>/cover.<jpg|png|webp>`` (never inside
  ``original/`` or ``stems/``); writes are atomic (tmp file + ``os.replace``); a failed
  extraction leaves no file behind and never reports an error.

Public API (stable; used by ``backend/separation.py`` and ``backend/bridge.py``)
--------------------------------------------------------------------------------
- ``MAX_COVER_BYTES`` / ``MAX_COVER_MIB``
- ``detect_image(data) -> (ext, mime) | None``
- ``extract_cover(path) -> (data, mime) | None``
- ``save_cover(project_dir, audio_path) -> "cover.<ext>" | None``
- ``cover_payload(project_dir, rel) -> {"data_url", "mime", "size"}``
- ``project_cover_payload(project) -> {"data_url", "mime", "size"}``

No third-party dependencies at runtime (stdlib only; ffmpeg is optional and only used
when present).  numpy/Pillow are not required.
"""
from __future__ import annotations

import base64
import os
import re
import subprocess
import threading
from pathlib import Path

MAX_COVER_MIB = 8
MAX_COVER_BYTES = MAX_COVER_MIB * 1024 * 1024  # 8 MiB = 8,388,608 bytes

#: Stored cover filenames accepted by ``project_cover``: ``cover.<jpg|jpeg|png|webp>``.
_COVER_NAME_RE = re.compile(r"^cover\.(jpg|jpeg|png|webp)$", re.IGNORECASE)
_EXT_TO_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}

_EMPTY_PAYLOAD = {"data_url": None, "mime": "", "size": 0}

# Parser caps (defensive limits on malformed inputs).
_MAX_ID3_TAG = 16 * 1024 * 1024
_MAX_FLAC_BLOCK = 16 * 1024 * 1024
_MAX_MP4_MOOV = 64 * 1024 * 1024
_MAX_ATOM_DEPTH = 8
_FFMPEG_TIMEOUT = 20.0

# MP4 container atoms that may (transitively) hold the ``covr`` artwork atom.
_MP4_CONTAINERS = {
    b"moov", b"trak", b"mdia", b"minf", b"stbl", b"udta", b"meta", b"ilst",
    b"edts", b"mvex", b"moof", b"traf", b"dinf",
}


# --------------------------------------------------------------------------- magic / selection
def detect_image(data) -> tuple[str, str] | None:
    """Identify JPEG / PNG / WebP by magic bytes -> ``(ext, mime)`` or ``None``."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        return None
    b = bytes(data)
    if len(b) >= 3 and b[:3] == b"\xff\xd8\xff":
        return "jpg", "image/jpeg"
    if len(b) >= 8 and b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", "image/png"
    if len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


def _valid_cover(data: bytes) -> tuple[str, str] | None:
    """Return ``(ext, mime)`` when ``data`` is a supported, non-empty, <= 8 MiB image."""
    if not data or len(data) > MAX_COVER_BYTES:
        return None
    return detect_image(data)


def _select(candidates: list[tuple[int, bytes]]) -> tuple[bytes, str] | None:
    """Pick artwork from ``[(picture_type, data), ...]``: front cover (type 3) first.

    Candidates keep tag/atom order within the same priority.  Invalid, unsupported or
    oversized entries are skipped (so a broken front cover falls back to the next valid
    picture; if none is usable the result is ``None``).
    """
    if not candidates:
        return None
    ordered = sorted(enumerate(candidates), key=lambda it: (0 if it[1][0] == 3 else 1, it[0]))
    for _, (_ptype, data) in ordered:
        info = _valid_cover(data)
        if info is not None:
            return bytes(data), info[1]
    return None


def _split_terminated(buf: bytes, pos: int, encoding: int) -> int:
    """Index just after a null-terminated string in ID3 text (UTF-16 -> double null)."""
    n = len(buf)
    if encoding in (1, 2):
        i = pos
        while i + 1 < n:
            if buf[i] == 0 and buf[i + 1] == 0:
                return i + 2
            i += 2
        idx = buf.find(b"\x00\x00", pos)
        return idx + 2 if idx >= 0 else -1
    idx = buf.find(b"\x00", pos)
    return idx + 1 if idx >= 0 else -1


# --------------------------------------------------------------------------- MP3 / ID3v2
def _syncsafe(b: bytes) -> int:
    return ((b[0] & 0x7F) << 21) | ((b[1] & 0x7F) << 14) | ((b[2] & 0x7F) << 7) | (b[3] & 0x7F)


def _deunsync(data: bytes) -> bytes:
    return data.replace(b"\xff\x00", b"\xff")


def _parse_apic(payload: bytes) -> tuple[int, bytes] | None:
    """ID3v2.3/v2.4 APIC: enc(1) mime\\0 type(1) desc\\0 image."""
    n = len(payload)
    if n < 5:
        return None
    enc = payload[0]
    mime_end = payload.find(b"\x00", 1)
    if mime_end < 0 or mime_end + 2 >= n:
        return None
    pos = mime_end + 1
    pic_type = payload[pos]
    pos += 1
    data_pos = _split_terminated(payload, pos, enc)
    if data_pos < 0 or data_pos >= n:
        return None
    img = payload[data_pos:]
    return (pic_type, img) if img else None


def _parse_pic(payload: bytes) -> tuple[int, bytes] | None:
    """ID3v2.2 PIC: enc(1) format(3) type(1) desc\\0 image."""
    n = len(payload)
    if n < 6:
        return None
    enc = payload[0]
    pic_type = payload[4]
    data_pos = _split_terminated(payload, 5, enc)
    if data_pos < 0 or data_pos >= n:
        return None
    img = payload[data_pos:]
    return (pic_type, img) if img else None


def _id3_pictures(data: bytes) -> list[tuple[int, bytes]]:
    """Parse ID3v2.2/2.3/2.4 frames from a full ID3 tag (header + body)."""
    out: list[tuple[int, bytes]] = []
    if len(data) < 10 or data[:3] != b"ID3":
        return out
    ver = data[3]
    if ver not in (2, 3, 4):
        return out
    flags = data[5]
    tag_size = _syncsafe(data[6:10])
    if tag_size <= 0 or tag_size > _MAX_ID3_TAG:
        return out
    body = data[10:10 + tag_size]
    if flags & 0x80:  # tag-level unsynchronisation
        body = _deunsync(body)
    if flags & 0x40:  # extended header
        if ver == 3 and len(body) >= 4:
            ext = int.from_bytes(body[0:4], "big") + 4
            body = body[ext:] if ext <= len(body) else b""
        elif ver == 4 and len(body) >= 4:
            ext = _syncsafe(body[0:4])
            body = body[ext:] if ext <= len(body) else b""
    if ver == 2:
        while len(body) - 0 >= 6:
            if body[:3] == b"\x00\x00\x00":
                break
            fid = body[:3]
            size = int.from_bytes(body[3:6], "big")
            if size <= 0 or 6 + size > len(body):
                break
            payload = body[6:6 + size]
            if fid == b"PIC":
                pic = _parse_pic(payload)
                if pic:
                    out.append(pic)
            body = body[6 + size:]
    else:
        while len(body) >= 10:
            fid = body[:4]
            if fid == b"\x00\x00\x00\x00":
                break
            size = _syncsafe(body[4:8]) if ver == 4 else int.from_bytes(body[4:8], "big")
            if size <= 0 or 10 + size > len(body):
                break
            payload = body[10:10 + size]
            if fid == b"APIC":
                pic = _parse_apic(payload)
                if pic:
                    out.append(pic)
            body = body[10 + size:]
    return out


def _extract_mp3(path: Path) -> tuple[bytes, str] | None:
    with open(path, "rb") as f:
        head = f.read(10)
        if len(head) < 10 or head[:3] != b"ID3":
            return None
        tag_size = _syncsafe(head[6:10])
        if tag_size <= 0 or tag_size > _MAX_ID3_TAG:
            return None
        tag = head + f.read(tag_size)
    return _select(_id3_pictures(tag))


# --------------------------------------------------------------------------- FLAC
def _parse_flac_picture(b: bytes) -> tuple[int, bytes] | None:
    """FLAC PICTURE block: type(4) mime(4+len) desc(4+len) w/h/depth/colors(16) data(4+len)."""
    n = len(b)
    if n < 32:
        return None
    pic_type = int.from_bytes(b[0:4], "big")
    pos = 4
    mime_len = int.from_bytes(b[pos:pos + 4], "big")
    pos += 4
    if mime_len > 256 or pos + mime_len + 4 > n:
        return None
    pos += mime_len
    desc_len = int.from_bytes(b[pos:pos + 4], "big")
    pos += 4
    if desc_len > 4096 or pos + desc_len + 20 > n:
        return None
    pos += desc_len + 16  # width, height, depth, colors
    data_len = int.from_bytes(b[pos:pos + 4], "big")
    pos += 4
    if data_len <= 0 or pos + data_len > n:
        return None
    return pic_type, b[pos:pos + data_len]


def _extract_flac(path: Path) -> tuple[bytes, str] | None:
    with open(path, "rb") as f:
        if f.read(4) != b"fLaC":
            return None
        pics: list[tuple[int, bytes]] = []
        while True:
            hdr = f.read(4)
            if len(hdr) < 4:
                break
            is_last = bool(hdr[0] & 0x80)
            btype = hdr[0] & 0x7F
            length = int.from_bytes(hdr[1:4], "big")
            if length > _MAX_FLAC_BLOCK:
                break
            payload = f.read(length)
            if len(payload) < length:
                break
            if btype == 6:  # PICTURE
                pic = _parse_flac_picture(payload)
                if pic:
                    pics.append(pic)
            if is_last:
                break
        return _select(pics)


# --------------------------------------------------------------------------- M4A / MP4
def _collect_covr(buf: bytes, start: int, end: int, out: list[tuple[int, bytes]]) -> None:
    """Collect image payloads from ``covr`` -> ``data`` atoms (type indicator + locale + data)."""
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(buf[pos:pos + 4], "big")
        typ = buf[pos + 4:pos + 8]
        hlen = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = int.from_bytes(buf[pos + 8:pos + 16], "big")
            hlen = 16
        elif size == 0:
            size = end - pos
        if size < hlen or pos + size > end:
            break
        if typ == b"data":
            payload = buf[pos + hlen:pos + size]
            # Standard layout: 4-byte type indicator (13 JPEG / 14 PNG) + 4-byte locale + image.
            if len(payload) > 8:
                img = payload[8:]
                if detect_image(img) is not None:
                    out.append((0, img))
                elif detect_image(payload) is not None:  # tolerant of writers without locale field
                    out.append((0, payload))
        pos += size


def _walk_mp4(buf: bytes, start: int, end: int, depth: int, in_ilst: bool, out: list[tuple[int, bytes]]) -> None:
    if depth > _MAX_ATOM_DEPTH:
        return
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(buf[pos:pos + 4], "big")
        typ = buf[pos + 4:pos + 8]
        hlen = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = int.from_bytes(buf[pos + 8:pos + 16], "big")
            hlen = 16
        elif size == 0:
            size = end - pos
        if size < hlen or pos + size > end:
            break
        p0 = pos + hlen
        p1 = pos + size
        if typ == b"covr":
            _collect_covr(buf, p0, p1, out)
        elif typ in _MP4_CONTAINERS:
            skip = 4 if typ == b"meta" else 0  # meta is a FullBox (version+flags)
            _walk_mp4(buf, p0 + skip, p1, depth + 1, typ == b"ilst", out)
        elif in_ilst:
            # children of ilst (e.g. ©nam / covr-like keys) wrap their own data atoms
            _walk_mp4(buf, p0, p1, depth + 1, True, out)
        pos += size


def _extract_mp4(path: Path) -> tuple[bytes, str] | None:
    try:
        file_size = path.stat().st_size
        with open(path, "rb") as f:
            pos = 0
            while pos + 8 <= file_size:
                f.seek(pos)
                hdr = f.read(16)
                if len(hdr) < 8:
                    break
                size = int.from_bytes(hdr[0:4], "big")
                typ = hdr[4:8]
                hlen = 8
                if size == 1:
                    if len(hdr) < 16:
                        break
                    size = int.from_bytes(hdr[8:16], "big")
                    hlen = 16
                elif size == 0:
                    size = file_size - pos
                if size < hlen or pos + size > file_size:
                    break
                if typ == b"moov":
                    if size - hlen > _MAX_MP4_MOOV:
                        break
                    f.seek(pos + hlen)
                    payload = f.read(size - hlen)
                    if len(payload) != size - hlen:
                        break
                    out: list[tuple[int, bytes]] = []
                    _walk_mp4(payload, 0, len(payload), 0, False, out)
                    return _select(out)
                pos += size
    except OSError:
        return None
    return None


# --------------------------------------------------------------------------- dispatch / ffmpeg
def _extract_pure(path: Path) -> tuple[bytes, str] | None:
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return None
    if len(head) < 4:
        return None
    if head[:3] == b"ID3":
        return _extract_mp3(path)
    if head[:4] == b"fLaC":
        return _extract_flac(path)
    if len(head) >= 8 and head[4:8] in (b"ftyp", b"moov", b"mdat", b"free", b"wide", b"skip", b"pnot"):
        return _extract_mp4(path)
    return None


def _extract_with_ffmpeg(path: Path) -> tuple[bytes, str] | None:
    """Optional fallback: copy the first embedded video stream (attached pic) via ffmpeg."""
    try:
        from . import media

        ffmpeg = media._resolve_ffmpeg()
    except Exception:  # noqa: BLE001 - ffmpeg missing/not configured -> no fallback
        return None
    cmd = [
        ffmpeg, "-v", "error", "-nostdin", "-i", str(path),
        "-an", "-map", "0:v:0", "-c:v", "copy", "-f", "image2pipe", "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=_FFMPEG_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    data = proc.stdout or b""
    info = _valid_cover(data)
    if info is None:
        return None
    return bytes(data), info[1]


def extract_cover(path, *, use_ffmpeg: bool = True) -> tuple[bytes, str] | None:
    """Extract embedded album art from ``path`` -> ``(image_bytes, mime)`` or ``None``.

    Tries pure-Python parsing first (MP3 ID3v2 APIC/PIC, FLAC PICTURE, M4A/MP4 covr);
    when that yields nothing and ``use_ffmpeg`` is true, optionally falls back to ffmpeg
    (only if an ffmpeg binary is resolvable).  Returns ``None`` for no cover, unsupported
    image formats, corrupt/forged/oversized artwork, unreadable or missing files — never
    raises.  Returned bytes are the embedded image bytes verbatim.
    """
    try:
        p = Path(path)
        if not p.is_file():
            return None
        try:
            if p.stat().st_size <= 0:
                return None
        except OSError:
            return None
        result = _extract_pure(p)
        if result is None and use_ffmpeg:
            result = _extract_with_ffmpeg(p)
        if result is None:
            return None
        data, mime = result
        info = _valid_cover(data)
        if info is None:
            return None
        return bytes(data), info[1]
    except Exception:  # noqa: BLE001 - cover extraction must never break an import
        return None


# --------------------------------------------------------------------------- storage
def save_cover(project_dir, audio_path) -> str | None:
    """Extract the embedded cover of ``audio_path`` and store it in ``project_dir``.

    Writes atomically to ``<project_dir>/cover.<jpg|png|webp>`` (tmp file + os.replace),
    removes stale ``cover.*`` siblings of another extension, and returns the stored
    filename (e.g. ``"cover.jpg"``).  Returns ``None`` (and writes nothing) when the audio
    has no usable embedded cover or extraction fails; never raises.
    """
    try:
        media_data = extract_cover(audio_path)
        if media_data is None:
            return None
        data, mime = media_data
        info = _valid_cover(data)
        if info is None:
            return None
        ext, _mime = info
        if _EXT_TO_MIME.get(ext) != mime:
            # trust the magic-derived mime (ext is derived from the same helper)
            mime = _EXT_TO_MIME.get(ext, mime)
        pdir = Path(project_dir)
        pdir.mkdir(parents=True, exist_ok=True)
        target = pdir / f"cover.{ext}"
        tmp = pdir / f".cover.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            tmp.write_bytes(data)
            os.replace(tmp, target)
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass
        for other in ("cover.jpg", "cover.jpeg", "cover.png", "cover.webp"):
            if other != target.name:
                try:
                    candidate = pdir / other
                    if candidate.exists() and candidate.is_file():
                        candidate.unlink()
                except OSError:
                    pass
        return target.name
    except Exception:  # noqa: BLE001 - never fail an import because of cover art
        return None


# --------------------------------------------------------------------------- bridge payload
def cover_payload(project_dir, rel) -> dict:
    """Load a stored cover safely and return ``{data_url, mime, size}`` (never raises).

    ``rel`` must be a plain stored filename ``cover.<jpg|jpeg|png|webp>`` directly inside
    ``project_dir`` (no sub-directories, no ``..``, no absolute paths; symlinks escaping
    the project dir are rejected).  The file must be <= 8 MiB and pass magic validation.
    Any failure / missing cover returns ``{"data_url": None, "mime": "", "size": 0}``.
    """
    try:
        if not isinstance(rel, str) or not rel:
            return dict(_EMPTY_PAYLOAD)
        if Path(rel).name != rel or not _COVER_NAME_RE.match(rel):
            return dict(_EMPTY_PAYLOAD)
        pdir = Path(project_dir).resolve()
        resolved = (pdir / rel).resolve()
        if resolved.parent != pdir:
            return dict(_EMPTY_PAYLOAD)
        if not resolved.is_file():
            return dict(_EMPTY_PAYLOAD)
        try:
            size = resolved.stat().st_size
        except OSError:
            return dict(_EMPTY_PAYLOAD)
        if size <= 0 or size > MAX_COVER_BYTES:
            return dict(_EMPTY_PAYLOAD)
        data = resolved.read_bytes()
        if len(data) > MAX_COVER_BYTES:
            return dict(_EMPTY_PAYLOAD)
        info = detect_image(data)
        if info is None:
            return dict(_EMPTY_PAYLOAD)
        ext, mime = info
        expected = _EXT_TO_MIME.get(Path(rel).suffix.lower().lstrip("."))
        if expected is not None and expected != mime:
            # extension and content disagree (e.g. PNG bytes named cover.jpg): reject
            return dict(_EMPTY_PAYLOAD)
        b64 = base64.b64encode(data).decode("ascii")
        return {"data_url": f"data:{mime};base64,{b64}", "mime": mime, "size": len(data)}
    except Exception:  # noqa: BLE001
        return dict(_EMPTY_PAYLOAD)


def project_cover_payload(project: dict) -> dict:
    """Return the cover payload for a project dict (validates ``source.cover`` safely).

    Only the explicit ``project["source"]["cover"]`` field is honoured (relative stored
    filename); projects without it (old projects, imports without embedded art) return
    the empty payload even if a stray ``cover.*`` file exists on disk.
    """
    try:
        if not isinstance(project, dict):
            return dict(_EMPTY_PAYLOAD)
        pid = project.get("id")
        source = project.get("source")
        if not isinstance(pid, str) or not pid or not isinstance(source, dict):
            return dict(_EMPTY_PAYLOAD)
        rel = source.get("cover")
        if not isinstance(rel, str) or not rel:
            return dict(_EMPTY_PAYLOAD)
        from . import store

        return cover_payload(store.project_dir(pid), rel)
    except Exception:  # noqa: BLE001
        return dict(_EMPTY_PAYLOAD)
