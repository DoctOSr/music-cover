"""NetEase Cloud Music ``.ncm`` decryption (via the ``ncmdump`` library).

The library is imported lazily inside :func:`decrypt` so that a missing ncmdump dependency
never crashes the bridge at startup; callers get a readable Chinese error instead.

Typical usage from the import task::

    result = ncm.decrypt(src_ncm, project_dir / "original")
    # result == {"path": ".../original/歌曲名.mp3", "title": "歌曲名",
    #            "artist": "歌手", "album": "专辑", "format": "mp3", "name": "歌曲名",
    #            "warnings": []}
"""
from __future__ import annotations

import re
from pathlib import Path

NCM_MAGIC = b"CTENFDAM"

# Characters that are illegal in macOS / Windows / Linux file names -> full-width equivalents.
_ILLEGAL_CHARS = {
    "\\": "＼",
    "/": "／",
    ":": "：",
    "*": "＊",
    "?": "？",
    '"': "＂",
    "<": "＜",
    ">": "＞",
    "|": "｜",
    "\x00": "",
    "\n": " ",
    "\r": " ",
    "\t": " ",
}
_WS_RE = re.compile(r"\s+")
_MAX_NAME_LEN = 80


def sanitize_filename(name: str, fallback: str = "track") -> str:
    """Make a string safe to use as a file / directory name on every platform."""
    text = str(name or "")
    for bad, good in _ILLEGAL_CHARS.items():
        text = text.replace(bad, good)
    text = _WS_RE.sub(" ", text).strip().rstrip(". ")
    if len(text) > _MAX_NAME_LEN:
        stem, dot, ext = text.rpartition(".")
        if dot and stem and len(ext) <= 8:
            text = stem[: _MAX_NAME_LEN - len(ext) - 1].rstrip(". ") + "." + ext
        else:
            text = text[:_MAX_NAME_LEN].rstrip(". ")
    return text or fallback


def looks_like_ncm(path: str | Path) -> bool:
    """NCM files start with the ``CTENFDAM`` magic header."""
    try:
        with open(path, "rb") as fh:
            return fh.read(8) == NCM_MAGIC
    except OSError:
        return False


def is_available() -> bool:
    """Whether the ``ncmdump`` library can be imported in this runtime."""
    try:
        from ncmdump import dump  # noqa: F401
        return True
    except Exception:  # noqa: BLE001 - any import failure means unavailable
        return False


def _artist_names(meta: dict) -> str:
    names: list[str] = []
    for item in meta.get("artist") or []:
        if isinstance(item, (list, tuple)):
            if item:
                names.append(str(item[0]))
        elif isinstance(item, str) and item:
            names.append(item)
    return "/".join(n for n in names if n)


def _clean_str(value) -> str:
    return str(value or "").strip()


def decrypt(src: str | Path, dest_dir: str | Path, filename: str | None = None) -> dict:
    """Decrypt ``src`` (.ncm) into ``dest_dir`` and return its metadata.

    ``filename`` optionally overrides the output base name (without extension); by default
    the source stem is sanitised and used.  The decrypted file is written *directly* to
    ``dest_dir`` (no temp file left behind).

    Returns ``{"path", "title", "artist", "album", "format", "name", "warnings"}``.
    Raises ``RuntimeError`` with a readable message when ncmdump is missing or the file
    cannot be decrypted.
    """
    src = Path(src).expanduser()
    dest_dir = Path(dest_dir)

    if not src.exists():
        raise RuntimeError(f"NCM 文件不存在：{src}")
    if not src.is_file():
        raise RuntimeError(f"不是有效的文件：{src}")
    if not looks_like_ncm(src):
        raise RuntimeError(f"不是有效的 .ncm 文件（文件头不是 CTENFDAM）：{src.name}")

    try:
        from ncmdump import dump
    except ImportError as exc:  # pragma: no cover - depends on runtime env
        raise RuntimeError(
            "缺少 ncmdump 库，无法解密 .ncm 文件。请重新运行安装脚本（scripts/setup_macos.sh 或 "
            "scripts/setup_windows.ps1）安装依赖后再试。"
        ) from exc

    dest_dir.mkdir(parents=True, exist_ok=True)
    base = sanitize_filename(filename if filename is not None else src.stem, fallback="track")
    state: dict = {"meta": {}, "out": None}
    warnings: list[str] = []

    def _output_path(_path, meta) -> str:
        m = dict(meta or {})
        state["meta"] = m
        fmt = str(m.get("format") or "mp3").strip().lower() or "mp3"
        fmt = re.sub(r"[^a-z0-9]", "", fmt) or "mp3"
        out = dest_dir / f"{base}.{fmt}"
        # A fresh project dir is empty; still guard against collisions.
        index = 1
        while out.exists():
            out = dest_dir / f"{base} ({index}).{fmt}"
            index += 1
        state["out"] = out
        return str(out)

    try:
        result = dump(str(src), _output_path, skip=False)
    except Exception as exc:  # noqa: BLE001 - surface any ncmdump/crypto/mutagen failure
        out = state.get("out")
        # ncmdump writes audio first and then embeds tags; if the audio payload was already
        # written before a tag failure, keep the usable audio and warn instead of failing.
        if isinstance(out, Path) and out.is_file() and out.stat().st_size > 0:
            warnings.append(f"写入音频标签失败（音频已成功解密）：{type(exc).__name__}: {exc}")
        else:
            try:
                if isinstance(out, Path) and out.exists():
                    out.unlink()
            except OSError:
                pass
            raise RuntimeError(
                f"NCM 解密失败：{src.name}（{type(exc).__name__}: {exc}）。"
                "请确认文件完整且为网易云音乐加密格式。"
            ) from exc

    out = None
    if result:
        out = Path(str(result))
    if out is None or not out.is_file() or out.stat().st_size == 0:
        candidate = state.get("out")
        out = Path(candidate) if isinstance(candidate, Path) else None
    if out is None or not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"NCM 解密未生成音频文件：{src.name}")

    meta = state.get("meta") or {}
    title = _clean_str(meta.get("musicName"))
    artist = _artist_names(meta)
    album = _clean_str(meta.get("album"))
    fmt = _clean_str(meta.get("format")).lower() or out.suffix.lower().lstrip(".") or "mp3"
    name = title or src.stem
    return {
        "path": str(out),
        "title": title,
        "artist": artist,
        "album": album,
        "format": fmt,
        "name": name,
        "warnings": warnings,
    }
