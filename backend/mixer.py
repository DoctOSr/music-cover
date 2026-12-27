"""export_mix task: hard-mix audio tracks / workspace files with numpy; write WAV / MP3.

Two input modes (mutually exclusive, CONTRACT_V2 §5) — the two modes differ only in where
the sources come from and where the mix is written; gain / pan / mute / master / clipping
logic is shared:

1. **Project tracks mode** (v0.1, unchanged)::

       {"project_id": "p_x",
        "tracks": [{"stem_id": "s_1", "gain_db": 0.0, "pan": 0.0, "muted": false}, ...],
        "format": "wav" | "mp3",
        "master_gain_db": 0.0}

   Output: ``<project_dir>/exports/mix_<timestamp>.<ext>``.  The result is
   ``{"rel": "exports/...", "path": "/abs/...", "duration": seconds}`` where ``rel`` is
   relative to the project directory.

2. **Files mode** (v0.2 standalone tool mixer)::

       {"files": [{"path": "<audio inside WORKSPACE>", "gain_db": 0.0, "pan": 0.0, "muted": false}, ...],
        "format": "wav" | "mp3",
        "master_gain_db": 0.0}

   Every ``path`` is ``resolve()``-d and must stay inside ``config.WORKSPACE`` (symlinks are
   followed; anything outside is rejected with a readable Chinese error mentioning
   "路径无效").  Output: ``WORKSPACE/exports/mix_<timestamp>.<ext>``; the result is
   ``{"rel": "exports/...", "path": "/abs/...", "duration": seconds}`` where ``rel`` is
   relative to the workspace.  No project is required or written.

Shared behaviour:
- All sources are decoded to stereo 44.1 kHz float32 (any source format / sample rate).
- ``muted`` tracks are skipped entirely (they contribute neither audio nor length).
- ``gain_db`` uses ``10 ** (dB / 20)``; ``pan`` (-1..1) uses an equal-power balance curve
  normalised so ``pan=0`` is unity on both channels, hard left keeps only L (gain 1), hard
  right keeps only R (gain 1).
- ``master_gain_db`` is applied after summing; the hard sum is clipped to [-1, 1] on write
  (a warning is logged when the peak exceeds 0 dBFS).  No auto-normalisation.
- An empty or all-muted track list raises a readable error; providing both ``tracks`` and
  ``files`` raises a readable error.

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

from . import config, media, store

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


def _workspace_root() -> Path:
    return config.WORKSPACE.resolve()


def _workspace_relative(path: Path) -> str:
    """Return ``path`` relative to WORKSPACE (posix separators); raises when outside."""
    root = _workspace_root()
    resolved = path.resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        # Windows paths are case-insensitive; Path.relative_to compares case-sensitively.
        if os.name == "nt":
            rel = os.path.relpath(str(resolved), str(root))
            if rel != ".." and not rel.startswith(".." + os.sep) and not os.path.isabs(rel):
                return rel.replace(os.sep, "/")
        raise RuntimeError(
            f"路径无效：{path} 不在工作区（workspace）内，无法用于混音。"
        ) from None


def _resolve_workspace_file(value, label: str) -> Path:
    """Resolve a user-supplied audio path and enforce that it stays inside WORKSPACE.

    Mirrors ``bridge._workspace_path``: the path is ``resolve()``-d (relative paths resolve
    against the process cwd, symlinks are followed) and must be below
    ``config.WORKSPACE.resolve()``.  Existence is checked later, only for audible tracks.
    """
    raw = str(value or "").strip()
    if not raw:
        raise RuntimeError(f"{label}缺少音频路径（path）")
    try:
        resolved = Path(raw).expanduser().resolve()
    except Exception:  # noqa: BLE001 - invalid path string
        raise RuntimeError(f"路径无效：{raw}") from None
    root = _workspace_root()
    try:
        inside = resolved == root or root in resolved.parents
    except Exception:  # noqa: BLE001
        inside = False
    if not inside:
        raise RuntimeError(
            f"路径无效：{raw} 不在工作区（workspace）内，无法用于混音。请使用工作区内的音频文件。"
        )
    if resolved.is_dir():
        raise RuntimeError(f"路径无效：{raw} 是目录，不是音频文件。")
    return resolved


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


# --------------------------------------------------------------------------- mode / spec parsing
def _detect_mode(params: dict) -> str:
    """Return ``"tracks"`` or ``"files"``; enforce the tracks/files exclusivity."""
    tracks = params.get("tracks")
    files = params.get("files")
    if tracks is not None and not isinstance(tracks, (list, tuple)):
        raise RuntimeError("tracks 参数格式错误（应为列表）")
    if files is not None and not isinstance(files, (list, tuple)):
        raise RuntimeError("files 参数格式错误（应为列表）")
    has_tracks = bool(tracks)
    has_files = bool(files)
    if has_tracks and has_files:
        raise RuntimeError("tracks 与 files 只能二选一，请勿同时提供。")
    if has_files:
        return "files"
    if has_tracks:
        return "tracks"
    if files is not None and tracks is None:
        raise RuntimeError("没有可导出的音轨，请先添加至少一个音频文件（files）。")
    if files is not None and tracks is not None and not tracks and not files:
        raise RuntimeError("没有可导出的音轨，请先添加至少一个音频文件（files）。")
    raise RuntimeError("没有可导出的音轨，请先在混音台添加至少一条音轨。")


def _gain_pan_mute(item: dict, index: int) -> tuple[float, float, bool]:
    gain_db = _clamp(_num(item.get("gain_db", 0.0), f"第 {index} 条音轨 gain_db"), *GAIN_LIMIT_DB)
    pan = _clamp(_num(item.get("pan", 0.0), f"第 {index} 条音轨 pan"), -1.0, 1.0)
    muted = _as_bool(item.get("muted", False))
    return gain_db, pan, muted


def _track_specs(project: dict, tracks) -> list[dict]:
    """Build decode specs for project stems (v0.1 tracks mode)."""
    specs: list[dict] = []
    for i, t in enumerate(tracks, start=1):
        if not isinstance(t, dict):
            raise RuntimeError(f"第 {i} 条音轨参数格式错误（应为对象）")
        sid = str(t.get("stem_id") or "").strip()
        if not sid:
            raise RuntimeError(f"第 {i} 条音轨缺少 stem_id")
        stem = store.get_stem(project, sid)
        if not stem:
            raise RuntimeError(f"音轨不存在：{sid}（第 {i} 条）")
        gain_db, pan, muted = _gain_pan_mute(t, i)
        label = str(stem.get("label") or stem.get("rel") or stem.get("id"))
        specs.append(
            {
                "label": label,
                "path": store.stem_path(project, stem),
                "missing": f"音轨文件已丢失：{label}，请重新分离或删除该音轨后再导出。",
                "gain_db": gain_db,
                "pan": pan,
                "muted": muted,
            }
        )
    return specs


def _file_specs(files) -> list[dict]:
    """Build decode specs for workspace audio files (v0.2 files mode)."""
    specs: list[dict] = []
    for i, t in enumerate(files, start=1):
        if not isinstance(t, dict):
            raise RuntimeError(f"第 {i} 条音轨参数格式错误（应为对象）")
        resolved = _resolve_workspace_file(t.get("path"), f"第 {i} 条音轨")
        gain_db, pan, muted = _gain_pan_mute(t, i)
        specs.append(
            {
                "label": resolved.name or f"音轨 {i}",
                "path": resolved,
                "missing": f"音频文件不存在：{resolved.name}（路径无效或文件已被删除）",
                "gain_db": gain_db,
                "pan": pan,
                "muted": muted,
            }
        )
    return specs


# --------------------------------------------------------------------------- task
def export_mix_task(job, params: dict) -> dict:
    params = params if isinstance(params, dict) else {}
    started = time.time()
    job.report(progress=0, stage="准备音轨", message="读取参数与音轨信息…")

    mode = _detect_mode(params)
    fmt = str(params.get("format") or "wav").strip().lower()
    if fmt not in ("wav", "mp3"):
        raise RuntimeError(f"不支持的导出格式：{fmt}（仅支持 wav 或 mp3）")
    master_gain_db = _clamp(_num(params.get("master_gain_db", 0.0), "master_gain_db"), *GAIN_LIMIT_DB)

    # Mode-specific source resolution.
    project: dict | None = None
    project_dir: Path | None = None
    pid = ""
    if mode == "tracks":
        pid = str(params.get("project_id") or "").strip()
        if not pid:
            raise RuntimeError("缺少 project_id 参数")
        project = store.get_project(pid)
        if not project or not store.project_file(pid).is_file():
            raise RuntimeError(f"项目不存在或已被删除：{pid}")
        project_dir = store.project_dir(pid)
        specs = _track_specs(project, params.get("tracks"))
        exports_dir = project_dir / "exports"
        mode_desc = f"项目：{project.get('name') or pid}"
        result_base = "project"  # rel is relative to the project directory
    else:
        specs = _file_specs(params.get("files"))
        exports_dir = _workspace_root() / "exports"
        mode_desc = "音频文件模式"
        result_base = "workspace"  # rel is relative to the workspace

    def _guard() -> None:
        if mode == "tracks" and project_dir is not None:
            _ensure_alive(pid, project_dir)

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
        f"[混音] {mode_desc}；格式：{fmt}；"
        f"音轨 {len(specs)} 条（静音跳过 {muted_count} 条）；主增益 {master_gain_db:+.1f} dB"
    )

    # ---------------------------------------------------------------- decode
    import numpy as np

    decoded: list[tuple[dict, "np.ndarray"]] = []
    total_len = 0
    n_aud = len(audible)
    for j, spec in enumerate(audible):
        label = spec["label"]
        path = spec["path"]
        _guard()
        if not path.is_file():
            raise RuntimeError(spec["missing"])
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
    _guard()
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
    _guard()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    duration = round(total_len / float(SR), 3)

    with _EXPORT_LOCK:
        _guard()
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
            if project_dir is not None and pid:
                _cleanup_ghost(pid, project_dir)
            raise

    if mode == "tracks" and project_dir is not None and not store.project_file(pid).is_file():
        # Project was deleted while encoding: discard the output and any ghost directory.
        try:
            out_path.unlink()
        except OSError:
            pass
        _cleanup_ghost(pid, project_dir)
        raise RuntimeError("项目已被删除，导出已取消。")

    if result_base == "workspace":
        # ``rel`` is relative to the workspace (e.g. "exports/mix_<ts>.wav").
        try:
            rel = _workspace_relative(out_path)
        except RuntimeError:
            rel = f"exports/{out_path.name}"
    else:
        # ``rel`` is relative to the project directory (v0.1 contract, e.g. "exports/mix_...").
        rel = f"exports/{out_path.name}"

    elapsed = time.time() - started
    job.report(progress=100, stage="导出混音", message=f"已导出 {out_path.name}（{elapsed:.1f}s）")
    job.log(f"[混音] 导出完成：{out_path}（时长 {duration:.2f}s，用时 {elapsed:.1f}s）")
    return {
        "rel": rel,
        "path": str(out_path.resolve()),
        "duration": duration,
    }


TASKS = {"export_mix": export_mix_task}
