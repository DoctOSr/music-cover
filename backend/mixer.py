"""export_mix task: hard-mix project stems with numpy and write WAV / MP3.

Parameters (CONTRACT §4)::

    {"project_id": "p_x",
     "tracks": [{"stem_id": "s_1", "gain_db": 0.0, "pan": 0.0, "muted": false}, ...],
     "format": "wav" | "mp3",
     "master_gain_db": 0.0}

Behaviour:
- Tracks are decoded to stereo 44.1 kHz float32 (any source format / sample rate is fine).
- ``muted`` tracks are skipped entirely (they do not contribute audio nor length).
- ``gain_db`` uses ``10 ** (dB / 20)``; ``pan`` (-1..1) uses an equal-power balance curve
  normalised so ``pan=0`` is unity on both channels, hard left keeps only L (gain 1), hard
  right keeps only R (gain 1).
- ``master_gain_db`` is applied after summing; the hard sum is clipped to [-1, 1] on write
  (a warning is logged when the peak exceeds 0 dBFS).  No auto-normalisation.
- Output goes to ``<project_dir>/exports/mix_<timestamp>.<ext>``; the result is
  ``{"rel": "exports/...", "path": "/abs/...", "duration": seconds}`` where ``rel`` is
  relative to the project directory.
- An all-muted or empty track list raises a readable error.

numpy is imported lazily inside the task so importing this module never blocks the bridge.
"""
from __future__ import annotations

import math
import os
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

from . import media, store

SR = 44100
CHANNELS = 2
GAIN_LIMIT_DB = (-80.0, 24.0)
_EXPORT_LOCK = threading.Lock()

TASK_ID = "export_mix"


# --------------------------------------------------------------------------- helpers
def _as_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _num(value, name: str) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise RuntimeError(f"参数无效：{name} 必须是数字（收到 {value!r}）") from None
    if not math.isfinite(v):
        raise RuntimeError(f"参数无效：{name} 必须是有限数字")
    return v


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _pan_gains(pan: float) -> tuple[float, float]:
    """Equal-power pan balance for stereo tracks.

    ``pan=0`` -> (1, 1); ``pan=-1`` -> (1, 0); ``pan=+1`` -> (0, 1).
    The curve is equal-power normalised to unity at the centre and capped at 1 so no
    channel is boosted above the track's own gain.
    """
    pan = _clamp(float(pan), -1.0, 1.0)
    theta = (pan + 1.0) * math.pi / 4.0
    root2 = math.sqrt(2.0)
    gl = min(1.0, root2 * math.cos(theta))
    gr = min(1.0, root2 * math.sin(theta))
    return gl, gr


def _ensure_alive(pid: str, project_dir: Path) -> None:
    if not store.project_file(pid).is_file() or not project_dir.is_dir():
        raise RuntimeError("项目已被删除，导出已取消。")


def _cleanup_ghost(pid: str, project_dir: Path) -> None:
    """Never leave a half-created project directory behind if the project was deleted."""
    try:
        if project_dir.is_dir() and not store.project_file(pid).is_file():
            shutil.rmtree(project_dir, ignore_errors=True)
    except OSError:
        pass


# --------------------------------------------------------------------------- task
def export_mix_task(job, params: dict) -> dict:
    params = params if isinstance(params, dict) else {}
    pid = str(params.get("project_id") or "").strip()
    if not pid:
        raise RuntimeError("缺少 project_id 参数")

    started = time.time()
    job.report(progress=0, stage="准备音轨", message="读取项目与音轨信息…")

    project = store.get_project(pid)
    if not project or not store.project_file(pid).is_file():
        raise RuntimeError(f"项目不存在或已被删除：{pid}")
    project_dir = store.project_dir(pid)

    fmt = str(params.get("format") or "wav").strip().lower()
    if fmt not in ("wav", "mp3"):
        raise RuntimeError(f"不支持的导出格式：{fmt}（仅支持 wav 或 mp3）")

    tracks_raw = params.get("tracks")
    if not isinstance(tracks_raw, (list, tuple)) or len(tracks_raw) == 0:
        raise RuntimeError("没有可导出的音轨，请先在混音台添加至少一条音轨。")

    master_gain_db = _clamp(_num(params.get("master_gain_db", 0.0), "master_gain_db"), *GAIN_LIMIT_DB)

    specs: list[dict] = []
    for i, t in enumerate(tracks_raw):
        if not isinstance(t, dict):
            raise RuntimeError(f"第 {i + 1} 条音轨参数格式错误（应为对象）")
        sid = str(t.get("stem_id") or "").strip()
        if not sid:
            raise RuntimeError(f"第 {i + 1} 条音轨缺少 stem_id")
        stem = store.get_stem(project, sid)
        if not stem:
            raise RuntimeError(f"音轨不存在：{sid}（第 {i + 1} 条）")
        specs.append(
            {
                "stem": stem,
                "gain_db": _clamp(_num(t.get("gain_db", 0.0), f"第 {i + 1} 条音轨 gain_db"), *GAIN_LIMIT_DB),
                "pan": _clamp(_num(t.get("pan", 0.0), f"第 {i + 1} 条音轨 pan"), -1.0, 1.0),
                "muted": _as_bool(t.get("muted", False)),
            }
        )

    audible = [s for s in specs if not s["muted"]]
    muted_count = len(specs) - len(audible)
    if not audible:
        raise RuntimeError("所有音轨均已静音，没有可导出的声音。请取消静音后再导出。")

    job.report(
        progress=5,
        stage="准备音轨",
        message=f"共 {len(specs)} 条音轨，{len(audible)} 条参与混音" + (f"，跳过 {muted_count} 条静音" if muted_count else ""),
    )
    job.log(
        f"[混音] 项目：{project.get('name') or pid}；格式：{fmt}；"
        f"音轨 {len(specs)} 条（静音跳过 {muted_count} 条）；主增益 {master_gain_db:+.1f} dB"
    )

    # ---------------------------------------------------------------- decode
    import numpy as np

    decoded: list[tuple[dict, "np.ndarray"]] = []
    total_len = 0
    n_aud = len(audible)
    for j, spec in enumerate(audible):
        stem = spec["stem"]
        label = str(stem.get("label") or stem.get("rel") or stem.get("id"))
        path = store.stem_path(project, stem)
        _ensure_alive(pid, project_dir)
        if not path.is_file():
            raise RuntimeError(f"音轨文件已丢失：{label}，请重新分离或删除该音轨后再导出。")
        lo = 5.0 + 40.0 * j / n_aud
        hi = 5.0 + 40.0 * (j + 1) / n_aud
        job.report(progress=lo, message=f"解码音轨：{label}")
        data = media.decode_audio(path, sr=SR, channels=CHANNELS)
        decoded.append((spec, data))
        total_len = max(total_len, int(data.shape[0]))
        job.log(f"[混音] 音轨「{label}」：{data.shape[0] / SR:.2f}s，增益 {spec['gain_db']:+.1f} dB，声像 {spec['pan']:+.2f}")
        job.report(progress=hi)

    if total_len <= 0:
        raise RuntimeError("音轨内容为空，无法导出。")

    # ---------------------------------------------------------------- mix
    job.report(progress=48, stage="混音计算", message="混合音轨…")
    _ensure_alive(pid, project_dir)
    mix = np.zeros((total_len, CHANNELS), dtype=np.float32)
    for spec, data in decoded:
        n = int(data.shape[0])
        if n <= 0:
            continue
        gain = 10.0 ** (spec["gain_db"] / 20.0)
        gl, gr = _pan_gains(spec["pan"])
        mix[:n, 0] += data[:, 0] * np.float32(gain * gl)
        mix[:n, 1] += data[:, 1] * np.float32(gain * gr)
        del data
    master = 10.0 ** (master_gain_db / 20.0)
    if abs(master - 1.0) > 1e-9:
        mix *= np.float32(master)
    job.report(progress=70, stage="混音计算", message="混音完成")

    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    clipped = int(np.count_nonzero(np.abs(mix) > 1.0))
    if peak > 1.0 or clipped:
        job.log(
            f"[混音] 警告：混音峰值 {peak:.3f}（{20 * math.log10(peak):+.2f} dBFS）超过 0 dBFS，"
            f"{clipped} 个采样将被削波；建议降低音量或主增益。"
        )
    else:
        job.log(f"[混音] 混音峰值 {peak:.3f}（{20 * math.log10(peak) if peak > 0 else -120.0:+.2f} dBFS）")

    # ---------------------------------------------------------------- encode / write
    job.report(progress=74, stage="导出混音", message="写入导出文件…")
    _ensure_alive(pid, project_dir)
    exports_dir = project_dir / "exports"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    duration = round(total_len / float(SR), 3)

    with _EXPORT_LOCK:
        _ensure_alive(pid, project_dir)
        exports_dir.mkdir(parents=True, exist_ok=True)
        out_path = exports_dir / f"mix_{ts}.{fmt}"
        suffix = 1
        while out_path.exists():
            out_path = exports_dir / f"mix_{ts}_{suffix}.{fmt}"
            suffix += 1
        tmp_wav = exports_dir / f".mix_{ts}_{os.getpid()}_tmp.wav"
        try:
            if fmt == "wav":
                media.write_wav_pcm16(out_path, mix, SR)
            else:
                try:
                    media.write_wav_pcm16(tmp_wav, mix, SR)
                    media.encode_mp3(tmp_wav, out_path, media.EXPORT_MP3_BITRATE)
                finally:
                    try:
                        if tmp_wav.exists():
                            tmp_wav.unlink()
                    except OSError:
                        pass
            if not out_path.is_file() or out_path.stat().st_size == 0:
                raise RuntimeError(f"导出文件写入失败：{out_path.name}")
        except Exception:
            try:
                if out_path.exists():
                    out_path.unlink()
            except OSError:
                pass
            _cleanup_ghost(pid, project_dir)
            raise

    if not store.project_file(pid).is_file():
        # Project was deleted while encoding: discard the output and any ghost directory.
        try:
            out_path.unlink()
        except OSError:
            pass
        _cleanup_ghost(pid, project_dir)
        raise RuntimeError("项目已被删除，导出已取消。")

    elapsed = time.time() - started
    job.report(progress=100, stage="导出混音", message=f"已导出 {out_path.name}（{elapsed:.1f}s）")
    job.log(f"[混音] 导出完成：{out_path}（时长 {duration:.2f}s，用时 {elapsed:.1f}s）")
    return {
        "rel": f"exports/{out_path.name}",
        "path": str(out_path.resolve()),
        "duration": duration,
    }


TASKS = {"export_mix": export_mix_task}
