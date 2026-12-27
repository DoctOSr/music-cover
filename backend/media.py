"""Audio media helpers for MusicCover Studio.

Public API used by the bridge / tasks:

- ``probe(path) -> dict``: ffprobe metadata (duration / sample_rate / channels / format ...).
- ``to_wav(src, dst, sr=44100, channels=2) -> Path``: normalise any input to PCM16 WAV.
- ``decode_audio(path, sr=44100, channels=2) -> np.ndarray``: float32 PCM ``(n, channels)``.
- ``write_wav_pcm16(dst, samples, sr=44100) -> Path``: write 16-bit PCM WAV.
- ``encode_mp3(src, dst, bitrate="192k") -> Path``: encode any audio to MP3.
- ``get_audio_payload(path) -> {"b64", "peaks", "duration", "format"}``: cached preview for the H5 UI.

Cache design: the preview MP3 + waveform peaks are keyed by ``(CACHE_VERSION, abs_path,
mtime_ns, size, inode)`` so re-separating over the same ``stems/vocals.wav`` path invalidates
the cache automatically.  The cache lives under ``WORKSPACE/cache/audio`` and is pruned
LRU-style (max ~400 entries / 600 MB).

numpy is imported lazily inside functions so that importing this module never blocks the
bridge from starting on a machine without numpy.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import config

# Bump when the cache layout / peaks computation changes.
CACHE_VERSION = "v1"
PEAK_POINTS = 1500
PEAK_SR = 11025
PREVIEW_SR = 44100
PREVIEW_BITRATE = "192k"
EXPORT_MP3_BITRATE = "320k"

_CACHE_MAX_ENTRIES = 400
_CACHE_MAX_BYTES = 600 * 1024 * 1024

_cache_lock = threading.Lock()
_FFFMPEG_TIMEOUT = 600


# --------------------------------------------------------------------------- ffmpeg / ffprobe
def _resolve_ffmpeg() -> str:
    """Locate the ffmpeg binary (settings.ffmpeg may point outside PATH)."""
    s = config.resolved_settings()
    configured = str(s.get("ffmpeg") or "").strip()
    if configured:
        if Path(configured).is_file() or shutil.which(configured):
            return configured
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise RuntimeError(
        "未找到 ffmpeg。请安装 ffmpeg 并加入 PATH，或在「设置」页填写 ffmpeg 可执行文件路径。"
    )


def _resolve_ffprobe() -> str:
    """Locate ffprobe, preferring the sibling of the resolved ffmpeg."""
    try:
        ffmpeg = _resolve_ffmpeg()
        p = Path(ffmpeg)
        name = "ffprobe.exe" if p.name.lower().endswith(".exe") else "ffprobe"
        sibling = p.with_name(name)
        if sibling.is_file():
            return str(sibling)
    except RuntimeError:
        pass
    found = shutil.which("ffprobe")
    if found:
        return found
    raise RuntimeError(
        "未找到 ffprobe。请安装 ffmpeg（通常自带 ffprobe）并加入 PATH，或在「设置」页填写 ffmpeg 路径。"
    )


def _tail(text: str | bytes | None, max_lines: int = 3, max_chars: int = 300) -> str:
    if text is None:
        return ""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    out = " | ".join(lines[-max_lines:])
    return out[:max_chars]


def _to_float(value) -> float | None:
    try:
        f = float(value)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- probe
def probe(path: str | Path) -> dict:
    """Return audio metadata via ffprobe.

    ``{"duration", "sample_rate", "channels", "format", "codec", "bit_rate", "size"}``
    Raises ``RuntimeError`` with a readable Chinese message when the file is missing,
    undecodable or has no audio stream.
    """
    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"音频文件不存在：{p}")
    ffprobe = _resolve_ffprobe()
    cmd = [
        ffprobe,
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(p),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=120)
    except FileNotFoundError as exc:
        raise RuntimeError("未找到 ffprobe，无法读取音频信息。请检查 ffmpeg 安装。") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"读取音频信息超时：{p.name}") from exc
    if proc.returncode != 0:
        detail = _tail(proc.stderr)
        raise RuntimeError(
            f"无法读取音频信息：{p.name}（文件损坏或不是受支持的音频/视频格式）"
            + (f"：{detail}" if detail else "")
        )
    try:
        info = json.loads(proc.stdout.decode("utf-8", "replace") or "{}")
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError(f"无法解析音频信息：{p.name}") from exc

    streams = [s for s in (info.get("streams") or []) if s.get("codec_type") == "audio"]
    if not streams:
        raise RuntimeError(f"文件中不包含音频流：{p.name}（请选择音乐文件，而不是纯图片/视频无音轨文件）")
    st = streams[0]
    fmt = info.get("format") or {}

    duration = _to_float(fmt.get("duration")) or _to_float(st.get("duration")) or 0.0
    if duration <= 0:
        raise RuntimeError(f"音频时长无效（可能为空文件）：{p.name}")
    sample_rate = int(_to_float(st.get("sample_rate")) or 0)
    channels = int(_to_float(st.get("channels")) or 0)

    # Normalise container name: ffprobe reports e.g. "mov,mp4,m4a,3gp,3g2,mj2".
    raw_fmt = str(fmt.get("format_name") or "").split(",")[0].strip().lower()
    suffix = p.suffix.lower().lstrip(".")
    if raw_fmt in ("mov", "mp4", "m4a", "3gp", "3g2", "mj2"):
        fmt_name = suffix if suffix in ("mp4", "m4a", "mov", "3gp") else "m4a"
    elif raw_fmt == "matroska":
        fmt_name = suffix if suffix in ("mkv", "webm") else "mkv"
    elif raw_fmt:
        fmt_name = raw_fmt
    else:
        fmt_name = suffix or "unknown"

    bit_rate = _to_float(fmt.get("bit_rate"))
    try:
        size = p.stat().st_size
    except OSError:
        size = 0
    return {
        "duration": round(float(duration), 3),
        "sample_rate": sample_rate,
        "channels": channels,
        "format": fmt_name,
        "codec": st.get("codec_name") or "",
        "bit_rate": int(bit_rate) if bit_rate else None,
        "size": size,
    }


# --------------------------------------------------------------------------- conversions
def to_wav(src: str | Path, dst: str | Path, sr: int = 44100, channels: int = 2) -> Path:
    """Decode any audio/video input to a PCM16 WAV at ``sr`` / ``channels``."""
    src = Path(src)
    dst = Path(dst)
    if not src.is_file():
        raise RuntimeError(f"音频文件不存在：{src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _resolve_ffmpeg()
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vn", "-map", "0:a:0",
        "-ac", str(int(channels)), "-ar", str(int(sr)),
        "-c:a", "pcm_s16le",
        "-f", "wav", str(dst),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=_FFFMPEG_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"音频转换超时：{src.name}") from exc
    if proc.returncode != 0 or not dst.is_file() or dst.stat().st_size == 0:
        try:
            if dst.exists():
                dst.unlink()
        except OSError:
            pass
        detail = _tail(proc.stderr)
        raise RuntimeError(f"音频转换为 WAV 失败：{src.name}" + (f"（{detail}）" if detail else ""))
    return dst


def decode_audio(path: str | Path, sr: int = 44100, channels: int = 2):
    """Decode an audio file to a float32 numpy array shaped ``(n, channels)`` in [-1, 1]."""
    import numpy as np

    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"音频文件不存在：{p}")
    ffmpeg = _resolve_ffmpeg()
    ch = max(1, int(channels))
    cmd = [
        ffmpeg, "-v", "error",
        "-i", str(p),
        "-vn", "-map", "0:a:0",
        "-ac", str(ch), "-ar", str(int(sr)),
        "-f", "f32le", "-acodec", "pcm_f32le",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=_FFFMPEG_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"音频解码超时：{p.name}") from exc
    if proc.returncode != 0:
        detail = _tail(proc.stderr)
        raise RuntimeError(f"音频解码失败：{p.name}" + (f"（{detail}）" if detail else ""))
    data = np.frombuffer(proc.stdout, dtype="<f4")
    if data.size == 0:
        raise RuntimeError(f"音频为空或无法解码：{p.name}")
    n = data.size // ch
    if n == 0:
        raise RuntimeError(f"音频为空或无法解码：{p.name}")
    return np.ascontiguousarray(data[: n * ch].reshape(n, ch), dtype=np.float32)


def write_wav_pcm16(dst: str | Path, samples, sr: int = 44100) -> Path:
    """Write float samples (``(n,)`` or ``(n, channels)``) as 16-bit PCM WAV."""
    import wave

    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[:, None]
    if arr.ndim != 2 or arr.shape[0] == 0:
        raise RuntimeError("没有可写入的音频数据")
    ch = int(arr.shape[1])
    pcm = np.rint(np.clip(arr, -1.0, 1.0) * 32767.0).astype("<i2")
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + f".part{int(time.time() * 1000) % 100000}")
    try:
        with wave.open(str(tmp), "wb") as wf:
            wf.setnchannels(ch)
            wf.setsampwidth(2)
            wf.setframerate(int(sr))
            wf.writeframes(pcm.tobytes())
        tmp.replace(dst)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
    return dst


def encode_mp3(src: str | Path, dst: str | Path, bitrate: str = PREVIEW_BITRATE) -> Path:
    """Encode any audio input to stereo 44.1 kHz MP3 via ffmpeg (libmp3lame)."""
    src = Path(src)
    dst = Path(dst)
    if not src.is_file():
        raise RuntimeError(f"音频文件不存在：{src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _resolve_ffmpeg()
    tmp = dst.with_name(dst.name + f".part{int(time.time() * 1000) % 100000}")
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vn", "-map", "0:a:0",
        "-ac", "2", "-ar", str(PREVIEW_SR),
        "-c:a", "libmp3lame", "-b:a", str(bitrate),
        "-id3v2_version", "3",
        "-f", "mp3", str(tmp),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=_FFFMPEG_TIMEOUT)
        if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            detail = _tail(proc.stderr)
            raise RuntimeError(
                "MP3 编码失败" + (f"（{detail}）" if detail else "（请确认 ffmpeg 带 libmp3lame 编码器）")
            )
        tmp.replace(dst)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
    return dst


# --------------------------------------------------------------------------- peaks
def compute_peaks(path: str | Path, points: int = PEAK_POINTS, sr: int = PEAK_SR) -> list[float]:
    """Compute a fixed-length waveform peak array (0..1, normalised) by decoding to mono."""
    return _peaks_and_duration(path, points=points, sr=sr)[0]


def _peaks_and_duration(
    path: str | Path, points: int = PEAK_POINTS, sr: int = PEAK_SR
) -> tuple[list[float], float]:
    """Decode once via ffmpeg (mono at ``sr``) and return ``(peaks, duration_seconds)``."""
    import numpy as np

    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"音频文件不存在：{p}")
    ffmpeg = _resolve_ffmpeg()
    cmd = [
        ffmpeg, "-v", "error",
        "-i", str(p),
        "-vn", "-map", "0:a:0",
        "-ac", "1", "-ar", str(int(sr)),
        "-f", "f32le", "-acodec", "pcm_f32le",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=_FFFMPEG_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"音频波形分析超时：{p.name}") from exc
    if proc.returncode != 0:
        detail = _tail(proc.stderr)
        raise RuntimeError(f"音频波形分析失败：{p.name}" + (f"（{detail}）" if detail else ""))
    mono = np.frombuffer(proc.stdout, dtype="<f4")
    peaks = _peaks_from_mono(mono, points)
    duration = round(float(mono.size) / float(sr), 3) if mono.size else 0.0
    return peaks, duration


def _peaks_from_mono(samples, points: int = PEAK_POINTS) -> list[float]:
    """Reduce a mono float array to ``points`` maxima in [0, 1]."""
    import numpy as np

    n = int(samples.size)
    points = max(1, int(points))
    if n == 0:
        return [0.0] * points
    absx = np.abs(samples.astype(np.float32, copy=False))
    if n < points:
        idx = np.linspace(0, n - 1, points)
        reduced = np.interp(idx, np.arange(n, dtype=np.float64), absx)
    else:
        cut = (n // points) * points
        if cut == 0:
            reduced = np.interp(np.linspace(0, n - 1, points), np.arange(n, dtype=np.float64), absx)
        else:
            reduced = absx[:cut].reshape(points, -1).max(axis=1)
            if cut < n:
                # Fold the remainder into the last bucket so nothing is silently dropped.
                rest = float(absx[cut:].max())
                if rest > reduced[-1]:
                    reduced[-1] = rest
    m = float(reduced.max()) if reduced.size else 0.0
    if m > 0:
        reduced = reduced / m
    else:
        reduced = np.zeros(points, dtype=np.float32)
    return [round(float(v), 4) for v in reduced]


# --------------------------------------------------------------------------- cache
def cache_dir() -> Path:
    """Directory for cached preview MP3 + peaks (``WORKSPACE/cache/audio``)."""
    d = config.WORKSPACE / "cache" / "audio"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _source_key(path: Path, points: int = PEAK_POINTS) -> str:
    """Cache key that changes when the file content/mtime/size/inode changes."""
    try:
        st = path.stat()
    except OSError as exc:
        raise RuntimeError(f"音频文件不存在或无法访问：{path}") from exc
    raw = (
        f"{CACHE_VERSION}|{path.resolve()}|{st.st_mtime_ns}|{st.st_size}|"
        f"{getattr(st, 'st_ino', 0)}|{points}"
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def _prune_cache(d: Path, protect: set[str]) -> None:
    """Keep the cache bounded (LRU by mtime, max entries + max bytes)."""
    try:
        files = [f for f in d.iterdir() if f.is_file() and not f.name.endswith(".part") and ".part" not in f.name]
        if not files:
            return
        groups: dict[str, list[Path]] = {}
        for f in files:
            key = f.name.split(".", 1)[0]
            groups.setdefault(key, []).append(f)
        total = 0
        for f in files:
            try:
                total += f.stat().st_size
            except OSError:
                pass
        if len(groups) <= _CACHE_MAX_ENTRIES and total <= _CACHE_MAX_BYTES:
            return
        order = sorted(
            groups.items(),
            key=lambda kv: min((f.stat().st_mtime for f in kv[1]), default=0.0),
        )
        for key, group in order:
            if len(groups) <= _CACHE_MAX_ENTRIES and total <= _CACHE_MAX_BYTES:
                break
            if key in protect:
                continue
            for f in group:
                try:
                    total -= f.stat().st_size
                    f.unlink()
                except OSError:
                    pass
            groups.pop(key, None)
    except OSError:
        pass


def get_audio_payload(path: str | Path) -> dict:
    """Return ``{"b64", "peaks", "duration", "format": "mp3"}`` for the H5 audio player.

    The preview MP3 and its peaks are cached under ``WORKSPACE/cache/audio``; the cache is
    invalidated whenever the source file's mtime/size/inode changes (e.g. after re-separation).
    """
    p = Path(path)
    if not p.is_file():
        raise RuntimeError(f"音频文件不存在：{p}")
    with _cache_lock:
        d = cache_dir()
        key = _source_key(p)
        mp3 = d / f"{key}.mp3"
        peaks_file = d / f"{key}.peaks.json"
        meta = None
        if mp3.is_file() and mp3.stat().st_size > 0:
            try:
                if peaks_file.is_file():
                    meta = json.loads(peaks_file.read_text("utf-8"))
            except (OSError, ValueError):
                meta = None
        # Build whichever artifact is missing / stale.
        need_mp3 = not (mp3.is_file() and mp3.stat().st_size > 0)
        need_peaks = not (
            isinstance(meta, dict)
            and isinstance(meta.get("peaks"), list)
            and len(meta["peaks"]) == PEAK_POINTS
        )
        if need_peaks:
            peaks, dur = _peaks_and_duration(p)
            if dur <= 0:
                try:
                    dur = float(probe(p).get("duration") or 0.0)
                except Exception:  # noqa: BLE001 - duration is best-effort here
                    dur = 0.0
            meta = {"peaks": peaks, "duration": round(dur, 3), "points": PEAK_POINTS}
            tmp = peaks_file.with_name(peaks_file.name + f".part{int(time.time() * 1000) % 100000}")
            tmp.write_text(json.dumps(meta, separators=(",", ":")), "utf-8")
            tmp.replace(peaks_file)
        if need_mp3:
            encode_mp3(p, mp3, PREVIEW_BITRATE)
        b64 = base64.b64encode(mp3.read_bytes()).decode("ascii")
        peaks = meta["peaks"]
        duration = float(meta.get("duration") or 0.0)
        _prune_cache(d, {key})
        return {
            "b64": b64,
            "peaks": peaks,
            "duration": duration,
            "format": "mp3",
        }


def clear_cache() -> None:
    """Remove every cached preview (used by tests / maintenance)."""
    with _cache_lock:
        d = config.WORKSPACE / "cache" / "audio"
        if d.is_dir():
            for f in d.iterdir():
                if f.is_file():
                    try:
                        f.unlink()
                    except OSError:
                        pass
