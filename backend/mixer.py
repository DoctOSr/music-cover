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

v0.2.2 tone controls (CONTRACT_V2 §8.2; full recipe in ``docs/MIXER_DSP.md``)
---------------------------------------------------------------------------
Every ``tracks[]`` / ``files[]`` item may also carry:

- ``brightness_db``: high-shelf gain, clamped to [-12, 12], default 0.  RBJ high-shelf
  (fc=3200 Hz, shelf slope S=1 == Q 0.7071, A=10^(dB/40)), applied per channel before the
  track fader/pan.
- ``wet``: reverb send, clamped to [0, 1], default 0.  Linear dry/wet mix
  ``out = (1-wet)*sig + wet*conv(sig, IR)``; the IR is a deterministic stereo impulse
  response (1.2 s total incl. 20 ms pre-delay, xorshift32 seeds 0x4D435631 / 0x4D435632,
  exp(-6.9078*n/N) envelope, 5 ms fade-in, one-pole low-pass 0.5, unit energy per channel).
  The wet tail is truncated to the **total mix duration** (``total_len`` = longest track),
  never extending the export: a short track's reverb keeps ringing into the remaining
  timeline, matching the Web Audio preview where a short source's ConvolverNode rings
  until transport end.  Equal-length tracks therefore behave as if truncated per-track.

v0.2.3b 10-band graphic EQ (CONTRACT_V2 §9.3)
--------------------------------------------
Every ``tracks[]`` / ``files[]`` item may carry one optional field:

- ``eq_bands_db``: JSON array of exactly **10** numbers (dB) for the fixed centre
  frequencies ``[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz``; each band
  is an RBJ **peaking** filter with **Q = 1.41** (~1 octave).  Each value is clamped to
  [-12, 12]; missing field / ``null`` -> all zeros; numeric strings accepted; bool /
  non-numeric / NaN / Inf / non-array / length != 10 / null element -> readable Chinese
  error.  The legacy 3-band fields ``eq_low_db`` / ``eq_mid_db`` / ``eq_high_db`` are
  **deprecated and completely ignored** (not validated, no effect; when both styles are
  present only ``eq_bands_db`` is used).

The RBJ biquad / OLA-FFT building blocks live in ``backend/dsp_eq.py`` (shared with rvc's
de_muffle chain).

Per-track order: EQ band0..9 -> 透亮度 high-shelf(3200 Hz) -> gain_db -> equal-power pan
-> dry/wet -> sum -> master_gain.  The non-zero EQ stages + 透亮度 are merged into one
cached cascade FIR and applied with a single OLA convolution per channel
(``dsp_eq.apply_cascade``); 0 dB bands are skipped (identity).
A track with all ten ``eq_bands_db`` values 0 (or field missing / null) and
``brightness_db == 0`` and ``wet == 0`` takes the exact legacy code path, so old exports
stay bit-identical.  Logs keep the ``透亮度 ±x.x dB，干湿度 n%`` substring and append
``，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`` (non-zero bands only, ascending frequency)
when any band is non-zero.  Only numpy is used (FFT/OLA convolution; no scipy).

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

from . import config, dsp_eq, media, store

SR = 44100
CHANNELS = 2
GAIN_LIMIT_DB = (-80.0, 24.0)
BRIGHTNESS_LIMIT_DB = (-12.0, 12.0)
EQ_LIMIT_DB = (-12.0, 12.0)
WET_LIMIT = (0.0, 1.0)

# High-shelf / reverb constants locked by CONTRACT_V2 §8.2 (frontend mirrors this recipe).
SHELF_FC = 3200.0
SHELF_Q = 0.7071  # RBJ shelf slope S=1 == Q 0.7071 (alpha = sin(w0)/(2*Q) = sin(w0)/sqrt(2))
SHELF_KERNEL_LEN = 4096  # poles decay < 1e-200 within 2048 samples for all |dB| <= 12
EQ_BANDS = dsp_eq.GRAPHIC_EQ_BANDS  # 10
EQ_LABELS = dsp_eq.GRAPHIC_EQ_LABELS  # ("32Hz", ..., "16kHz")
IR_SECONDS = 1.2
IR_PREDELAY_SECONDS = 0.02
IR_FADE_SECONDS = 0.005
IR_DECAY_NEPERS = 6.9078  # ln(1000): -60 dB at the end of the tail
IR_SEED_LEFT = 0x4D435631
IR_SEED_RIGHT = 0x4D435632

_EXPORT_LOCK = threading.Lock()
_DSP_CACHE_LOCK = threading.Lock()
_IR_CACHE: dict[int, "object"] = {}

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


# --------------------------------------------------------------------------- DSP (§8.2)
def _num_dsp(item: dict, key: str, index: int, default: float) -> float:
    """Parse an optional per-track DSP field.

    Missing key or explicit ``None`` -> ``default``.  Numbers and numeric strings are
    accepted (finite only); ``bool``, non-numeric strings and non-finite floats raise a
    readable Chinese error.  Range clamping happens in the caller.
    """
    if key not in item or item[key] is None:
        return float(default)
    value = item[key]
    if isinstance(value, bool):
        raise RuntimeError(f"参数无效：第 {index} 条音轨 {key} 必须是数字（收到 {value!r}）")
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise RuntimeError(f"参数无效：第 {index} 条音轨 {key} 必须是数字（收到 {value!r}）") from None
    if not math.isfinite(v):
        raise RuntimeError(f"参数无效：第 {index} 条音轨 {key} 必须是有限数字")
    return v


def highshelf_coefficients(
    brightness_db: float, sr: int = SR, fc: float = SHELF_FC
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """RBJ high-shelf biquad (S=1, equivalent to Q=0.7071), normalised a0=1.

    Thin wrapper over ``backend.dsp_eq`` kept for the v0.2.2 API; ``fc=3200 Hz``.
    Returns ``((b0, b1, b2), (1.0, a1, a2))``.  At 0 dB it is the identity.
    """
    return dsp_eq.coefficients(dsp_eq.high_shelf(fc, float(brightness_db)), sr)


def highshelf_kernel(
    brightness_db: float, sr: int = SR, fc: float = SHELF_FC, length: int = SHELF_KERNEL_LEN
):
    """Cached FIR kernel of the RBJ high-shelf (delegates to ``dsp_eq.design_fir``).

    For |dB| <= 12 at 3200 Hz / 44.1 kHz the poles decay below 1e-200 within 2048
    samples, so the 4096-sample kernel is numerically identical to the recursive biquad
    (max error ~1e-15) while allowing FFT/OLA processing.
    """
    return dsp_eq.design_fir(dsp_eq.high_shelf(fc, float(brightness_db)), sr, length=int(length))


def _fft_convolve_truncated(x, ir, n_out: int):
    """OLA FFT convolution (thin wrapper over ``dsp_eq.fft_convolve_truncated``)."""
    return dsp_eq.fft_convolve_truncated(x, ir, n_out)


def _apply_highshelf(x, brightness_db: float, sr: int = SR):
    """Apply the RBJ high-shelf to a 1-D signal (returns float64; 0 dB -> unchanged copy)."""
    import numpy as np

    return dsp_eq.apply_filter(
        np.asarray(x, dtype=np.float64), dsp_eq.high_shelf(SHELF_FC, float(brightness_db)), sr
    )


def _build_reverb_ir(sr: int = SR):
    """Build the deterministic stereo reverb impulse response (CONTRACT_V2 §8.2)."""
    import numpy as np

    sr = int(sr)
    total = int(round(IR_SECONDS * sr))  # 1.2 s total, pre-delay included
    pre = int(round(IR_PREDELAY_SECONDS * sr))  # 20 ms leading zeros
    n = max(1, total - pre)  # noise / envelope length (52038 @ 44.1 kHz)
    k_arr = np.arange(n, dtype=np.float64)
    env = np.exp(-IR_DECAY_NEPERS * k_arr / float(n))  # -60 dB at the end
    fade = np.minimum(1.0, k_arr / (IR_FADE_SECONDS * sr))  # 5 ms linear fade-in (float ratio)
    out = np.zeros((total, CHANNELS), dtype=np.float64)
    for c, seed in enumerate((IR_SEED_LEFT, IR_SEED_RIGHT)):
        state = seed & 0xFFFFFFFF
        noise = np.empty(n, dtype=np.float64)
        for k in range(n):
            # xorshift32 (Marsaglia): x ^= x<<13; x ^= x>>17; x ^= x<<5 (all mod 2^32)
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= state >> 17
            state ^= (state << 5) & 0xFFFFFFFF
            state &= 0xFFFFFFFF
            noise[k] = state / 2147483648.0 - 1.0  # uniform in [-1, 1)
        x = noise * env * fade
        y = np.empty(n, dtype=np.float64)
        prev = 0.0
        for k in range(n):
            prev = prev + 0.5 * (x[k] - prev)  # one-pole low-pass: y += 0.5*(x - y)
            y[k] = prev
        energy = float(np.sqrt(np.sum(y * y)))
        if energy > 0.0:
            y = y / energy  # per-channel unit energy: sum(y^2) == 1
        out[pre:pre + n, c] = y
    return out


def reverb_ir(sr: int = SR):
    """Cached stereo reverb IR, shape ``(L, 2)`` float64 (read-only), unit energy/channel."""
    key = int(sr)
    with _DSP_CACHE_LOCK:
        cached = _IR_CACHE.get(key)
        if cached is not None:
            return cached
        ir = _build_reverb_ir(key)
        ir.setflags(write=False)
        _IR_CACHE[key] = ir
        return ir


def _apply_track_dsp(
    data,
    *,
    eq_bands_db=None,
    brightness_db: float,
    wet: float,
    gain_db: float,
    pan: float,
    n_out: int | None = None,
    sr: int = SR,
):
    """Per-track chain per §9.3/§8.2: 10-band EQ -> high-shelf -> gain -> pan -> dry/wet.

    Order: EQ band0..9 (peaking 32..16k Hz, Q=1.41; non-zero bands only) -> 透亮度
    high-shelf (3200 Hz) -> gain_db -> equal-power pan -> dry/wet.  The non-zero EQ
    stages and the 3200 Hz shelf are merged into one cached cascade FIR and applied with
    a single OLA convolution per channel (``dsp_eq.apply_cascade``); results match the
    sequential chain to ~1e-11.  A brightness-only track (no EQ) is bit-identical to the
    v0.2.2 path (same 4096-sample high-shelf kernel).  All DSP runs in float64 via
    ``backend.dsp_eq``.

    Returns a new float32 array (the input is never modified).  Without reverb (``wet==0``)
    the output has the track's own length ``n``.  With reverb the output length is
    ``max(n, n_out)`` where ``n_out`` is the total mix duration: the dry signal only
    occupies ``[:n]`` while the wet tail rings on (truncated at ``n_out``, never beyond).
    ``wet`` reverb is computed from the post-gain/post-pan signal.
    """
    import numpy as np

    n = int(data.shape[0])
    sig = np.array(data, dtype=np.float64, copy=True)
    chain = list(dsp_eq.graphic_eq_specs(eq_bands_db or [0.0] * EQ_BANDS))
    if brightness_db != 0.0:
        chain.append(dsp_eq.high_shelf(SHELF_FC, float(brightness_db)))
    if chain:
        sig = dsp_eq.apply_cascade(sig, chain, sr)
    gain = 10.0 ** (gain_db / 20.0)
    gl, gr = _pan_gains(pan)
    sig[:, 0] *= gain * gl
    sig[:, 1] *= gain * gr
    if wet > 0.0:
        out_len = max(n, int(n_out) if n_out is not None else n)
        ir = reverb_ir(sr)
        dry = 1.0 - wet
        out = np.zeros((out_len, CHANNELS), dtype=np.float64)
        out[:n] = dry * sig
        for c in range(CHANNELS):
            conv = _fft_convolve_truncated(sig[:, c], ir[:, c], out_len)
            out[:, c] += wet * conv
        sig = out
    return np.ascontiguousarray(sig, dtype=np.float32)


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


def _track_params(item: dict, index: int) -> dict:
    """Parse per-track mixer parameters (gain/pan/mute + v0.2.2 tone + v0.2.3b 10-band EQ)."""
    return {
        "gain_db": _clamp(_num(item.get("gain_db", 0.0), f"第 {index} 条音轨 gain_db"), *GAIN_LIMIT_DB),
        "pan": _clamp(_num(item.get("pan", 0.0), f"第 {index} 条音轨 pan"), -1.0, 1.0),
        "muted": _as_bool(item.get("muted", False)),
        "eq_bands_db": _parse_eq_bands(item, index),
        "brightness_db": _clamp(
            _num_dsp(item, "brightness_db", index, 0.0), *BRIGHTNESS_LIMIT_DB
        ),
        "wet": _clamp(_num_dsp(item, "wet", index, 0.0), *WET_LIMIT),
    }


def _parse_eq_bands(item: dict, index: int) -> list[float]:
    """Parse the optional ``eq_bands_db`` 10-band graphic EQ payload (CONTRACT_V2 §9.3).

    Missing key or explicit ``None`` -> ten zeros.  Otherwise it must be a JSON array of
    exactly 10 entries; each entry is a finite number or numeric string (clamped to
    [-12, 12]).  ``bool``, non-numeric strings, ``None`` / array / object elements,
    ``NaN``/``Inf``, non-arrays and wrong lengths raise a readable Chinese error.
    """
    if "eq_bands_db" not in item or item["eq_bands_db"] is None:
        return [0.0] * EQ_BANDS
    raw = item["eq_bands_db"]
    if not isinstance(raw, (list, tuple)):
        raise RuntimeError(
            f"参数无效：第 {index} 条音轨 eq_bands_db 必须是长度为 10 的数组（收到 {raw!r}）"
        )
    if len(raw) != EQ_BANDS:
        raise RuntimeError(
            f"参数无效：第 {index} 条音轨 eq_bands_db 必须是长度为 10 的数组（收到 {len(raw)} 项）"
        )
    bands: list[float] = []
    for k, value in enumerate(raw, start=1):
        if isinstance(value, bool) or isinstance(value, (list, tuple, dict)):
            raise RuntimeError(
                f"参数无效：第 {index} 条音轨 eq_bands_db 第 {k} 项必须是数字（收到 {value!r}）"
            )
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise RuntimeError(
                f"参数无效：第 {index} 条音轨 eq_bands_db 第 {k} 项必须是数字（收到 {value!r}）"
            ) from None
        if not math.isfinite(v):
            raise RuntimeError(
                f"参数无效：第 {index} 条音轨 eq_bands_db 第 {k} 项必须是有限数字"
            )
        bands.append(_clamp(v, *EQ_LIMIT_DB))
    return bands


def _track_has_eq(spec: dict) -> bool:
    """True when any of the 10 graphic-EQ bands is non-zero (after clamping)."""
    return any(value != 0.0 for value in spec["eq_bands_db"])


def _eq_log_suffix(spec: dict) -> str:
    """Log suffix appended when EQ is active: ``，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB``.

    Only non-zero bands are listed, in ascending frequency order (labels from
    ``dsp_eq.GRAPHIC_EQ_LABELS``); all-zero EQ returns ``""`` (no suffix).
    """
    parts = [
        f"{label} {value:+.1f}"
        for label, value in zip(EQ_LABELS, spec["eq_bands_db"])
        if value != 0.0
    ]
    if not parts:
        return ""
    return "，EQ 10段 " + "/".join(parts) + " dB"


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
        label = str(stem.get("label") or stem.get("rel") or stem.get("id"))
        specs.append(
            {
                "label": label,
                "path": store.stem_path(project, stem),
                "missing": f"音轨文件已丢失：{label}，请重新分离或删除该音轨后再导出。",
                **_track_params(t, i),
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
        specs.append(
            {
                "label": resolved.name or f"音轨 {i}",
                "path": resolved,
                "missing": f"音频文件不存在：{resolved.name}（路径无效或文件已被删除）",
                **_track_params(t, i),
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
        job.log(
            f"[混音] 音轨「{label}」：{data.shape[0] / SR:.2f}s，"
            f"增益 {spec['gain_db']:+.1f} dB，声像 {spec['pan']:+.2f}，"
            f"透亮度 {spec['brightness_db']:+.1f} dB，干湿度 {int(round(spec['wet'] * 100))}%"
            f"{_eq_log_suffix(spec)}"
        )
        job.report(progress=hi)

    if total_len <= 0:
        raise RuntimeError("音轨内容为空，无法导出。")

    # ---------------------------------------------------------------- mix
    job.report(progress=48, stage="混音计算", message="混合音轨…")
    _guard()
    dsp_tracks = [s for s in audible if _track_has_eq(s) or s["brightness_db"] != 0.0 or s["wet"] > 0.0]
    if dsp_tracks:
        job.log(
            "[混音] DSP：EQ 10 段 32Hz–16kHz（RBJ peaking Q=1.41，0 dB 段跳过）"
            "→ 高架 3200 Hz（S=1）→ 增益 → 等功率声像 → 干湿混合"
            "（EQ+高架合并为单次级联 FIR/OLA；IR 1.2s/20ms 预延迟/单位能量；"
            "wet=0 不卷积；全 0 轨走原始路径）"
        )
    mix = np.zeros((total_len, CHANNELS), dtype=np.float32)
    for spec, data in decoded:
        n = int(data.shape[0])
        if n <= 0:
            continue
        if not _track_has_eq(spec) and spec["brightness_db"] == 0.0 and spec["wet"] == 0.0:
            # Legacy path (bit-identical to v0.1/v0.2): no DSP copy, exact same float ops.
            gain = 10.0 ** (spec["gain_db"] / 20.0)
            gl, gr = _pan_gains(spec["pan"])
            mix[:n, 0] += data[:, 0] * np.float32(gain * gl)
            mix[:n, 1] += data[:, 1] * np.float32(gain * gr)
            del data
            continue
        t_dsp = time.time()
        processed = _apply_track_dsp(
            data,
            eq_bands_db=spec["eq_bands_db"],
            brightness_db=spec["brightness_db"],
            wet=spec["wet"],
            gain_db=spec["gain_db"],
            pan=spec["pan"],
            # Reverb tail runs to the end of the whole mix (short tracks ring on).
            n_out=total_len if spec["wet"] > 0.0 else None,
        )
        m = int(processed.shape[0])
        mix[:m, 0] += processed[:, 0]
        mix[:m, 1] += processed[:, 1]
        job.log(f"[混音] DSP 音轨「{spec['label']}」用时 {time.time() - t_dsp:.2f}s")
        del data, processed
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
