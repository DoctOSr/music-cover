"""Optional "de-electric" (S/SH sibilant repair) post-filter for RVC output.

What it does
------------
RVC voice conversion can leave a robotic/electronic texture inside long ``s`` /
``sh`` / ``ch`` fricatives.  This module implements the **sibilant transplant**
post-filter: long S-type fricatives are detected in the *original input* audio
(hiss centred above ~6 kHz lasting >= ~80 ms) and, inside those segments only,
the converted output's high band (above a ~1.5 kHz crossover) is replaced with
the speaker's own real input hiss — with linear fades, a mild colour EQ towards
the converted hiss spectrum and frame-by-frame loudness following the converted
voice.  Everything else stays the untouched RVC output, and duration / sample
rate / channel count are preserved.

Attribution & license
---------------------
Adapted from the MIT-licensed ``yurij-maruda/RVC_natural`` project
(https://github.com/yurij-maruda/RVC_natural), file
``infer/lib/sibilant_transplant.py``; the algorithm and its tuned constants are
kept as validated by that project.  The original MIT license text is bundled at
``third_party/RVC_natural-LICENSE`` and the unmodified upstream source at
``third_party/RVC_natural-sibilant_transplant.py``.  Upstream copyright:
Copyright (c) 2023 liujing04; Copyright (c) 2023 源文雨; Copyright (c) 2023 Ftps;
Copyright (c) 2026 Yurij Maruda (RVC_natural fork).

Two roles in one file
---------------------
* **Bridge-safe coordinator** (this module only imports stdlib at module level):
  :func:`apply_de_electric` runs the heavy helper as a subprocess and returns a
  JSON-friendly ``{"ok", "segments", "error", ...}`` dict.  Callers (``rvc``)
  never import librosa/scipy/soundfile.
* **Standalone helper CLI** (executed with the Applio venv Python, which ships
  librosa / scipy / soundfile / numpy)::

      <rvc_python> -u backend/de_electric.py --apply --input SOURCE --output CONVERTED.wav

  It prints a single JSON line (``{"ok": true, "segments": n, ...}``) and
  rewrites ``CONVERTED.wav`` atomically *only* when at least one segment was
  found (``segments == 0`` leaves the file bit-identical).  On any error the
  target file is left untouched and a JSON ``{"ok": false, "error": ...}`` line
  is printed.

Failure policy (CONTRACT_V2 §6.7): de-electric is a best-effort post-process.
When it fails, callers keep the original conversion, log a warning and report
``de_electric=false`` + ``de_electric_error``; the conversion itself never fails
because of this step.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Analysis / processing constants (kept identical to upstream RVC_natural).
MODEL_SR = 48000  # analysis / processing sample rate
N_FFT, HOP = 1024, 128  # transplant STFT (2.7 ms hop)

DEFAULT_TIMEOUT_S = 180.0
_HELPER_REPO_ROOT = Path(__file__).resolve().parent.parent


# ===========================================================================
# Adapted RVC_natural sibilant-transplant algorithm (MIT — see module docstring)
# Heavy imports (librosa / numpy / scipy) are lazy so the bridge can import
# this module without the audio stack; the CLI/helper runs under the Applio venv.
# ===========================================================================
def auto_segments(x, min_dur=0.08, min_centroid=6000):
    """Long S-type fricatives detected from the INPUT signal (mono, 48 kHz float).

    Returns a list of ``(start_sec, end_sec)``.
    """
    import librosa
    import numpy as np

    hop = 240
    P = np.abs(librosa.stft(x, n_fft=2048, hop_length=hop)) ** 2
    f = librosa.fft_frequencies(sr=MODEL_SR, n_fft=2048)
    hi = P[(f >= 3500) & (f < 14000)].sum(0) + 1e-12
    lo = P[(f >= 80) & (f < 1200)].sum(0) + 1e-12
    en = P.sum(0) + 1e-12
    fr = (10 * np.log10(hi / lo) > 3) & (10 * np.log10(en / en.max()) > -50)
    cen = (P * f[:, None]).sum(0) / en
    idx = np.where(fr)[0]
    if len(idx) == 0:
        return []
    segs, s, p = [], idx[0], idx[0]
    for i in idx[1:]:
        if i > p + 4:  # merge gaps up to 4 frames (20 ms)
            segs.append((s, p))
            s = i
        p = i
    segs.append((s, p))
    out = []
    for a, b in segs:
        dur = (b - a) * hop / MODEL_SR
        c = np.median(cen[a : b + 1])
        if dur >= min_dur and c >= min_centroid:
            out.append((a * hop / MODEL_SR, (b + 1) * hop / MODEL_SR))
    return out


def output_bandwidth(Y, f, thr_db=-60.0):
    """Highest frequency where the output's long-term spectrum is within thr_db of its peak."""
    import numpy as np

    P = (np.abs(Y) ** 2).mean(1)
    Pdb = 10 * np.log10(P / P.max() + 1e-15)
    idx = np.where(Pdb > thr_db)[0]
    return float(f[idx.max()]) if len(idx) else float(f[-1])


def transplant(
    x,
    y,
    segs,
    fade_ms=15,
    crossover=1500,
    eq_max_db=6,
    bandwidth_thr_db=-60.0,
    return_info=False,
    match_bandwidth=True,
):
    """x = input (48 kHz mono), y = RVC output (48 kHz mono, same length),
    segs = [(start_s, end_s), ...] from auto_segments(x). Returns processed output
    (or (output, {"bandwidth_hz": ...}) with return_info=True)."""
    import librosa
    import numpy as np
    from scipy.ndimage import gaussian_filter1d, uniform_filter1d

    # free-form settings: only guard against values that would break the maths
    fade_ms = max(float(fade_ms), 0.1)
    crossover = max(float(crossover), 1.0)
    eq_max_db = max(float(eq_max_db), 0.0)
    X = librosa.stft(x, n_fft=N_FFT, hop_length=HOP)
    Y = librosa.stft(y, n_fft=N_FFT, hop_length=HOP)
    f = librosa.fft_frequencies(sr=MODEL_SR, n_fft=N_FFT)
    T = X.shape[1]
    t = np.arange(T) * HOP / MODEL_SR

    # bandwidth of the converted voice (model-dependent, measured fresh every call)
    cutoff = output_bandwidth(Y, f, bandwidth_thr_db)
    if not match_bandwidth:  # previous behaviour: full-band input hiss
        cutoff = float(f[-1]) + 1.0
    below = f < cutoff

    # time mask with linear fades
    fade = fade_ms / 1000
    m = np.zeros(T)
    for s, e in segs:
        r = np.clip(np.minimum((t - (s - fade)) / fade, ((e + fade) - t) / fade), 0, 1)
        m = np.maximum(m, r)

    # mild colour EQ: input hiss spectrum -> RVC output hiss spectrum over the segments
    core = m > 0.99
    if core.sum() > 5 and eq_max_db > 0:
        px = (np.abs(X[:, core]) ** 2).mean(1) + 1e-12
        py = (np.abs(Y[:, core]) ** 2).mean(1) + 1e-12
        g = 10 * np.log10(py / px)
        # bins above the output bandwidth must not influence the EQ: hold the last in-band value
        if below.any() and not below.all():
            g[~below] = g[below][-1]
        g = gaussian_filter1d(g, 8)
        norm = (f > 3000) & (f < min(12000.0, cutoff))
        g -= np.average(g[norm] if norm.any() else g[(f > 3000) & (f < 12000)])
        g = np.clip(g, -eq_max_db, eq_max_db)
        G = 10 ** (g / 20)
    else:
        G = np.ones(len(f))
    Xs = X * G[:, None]

    # low-pass the input hiss to the output's bandwidth (soft ~1 kHz roll-off below the cutoff)
    if match_bandwidth:
        roll = max(500.0, 0.1 * cutoff)
        Xs = Xs * np.clip((cutoff - f) / roll, 0, 1)[:, None]

    # loudness from the converted voice, frame by frame, in the band above the crossover
    # (only up to the output bandwidth)
    band = (f >= crossover) & below
    if band.sum() < 4:
        band = f >= crossover
    lx = np.sqrt((np.abs(Xs[band]) ** 2).sum(0) + 1e-12)
    ly = np.sqrt((np.abs(Y[band]) ** 2).sum(0) + 1e-12)
    gain = uniform_filter1d(np.clip(ly / lx, 0.1, 10), 9)
    Xs *= gain[None, :]

    # soft frequency crossover (~1-2 kHz): below it, keep the RVC output
    xo = np.clip((f - crossover * 0.67) / (crossover * 0.66), 0, 1)[:, None]
    M = m[None, :] * xo
    Z = Y * (1 - M) + Xs * M
    z = librosa.istft(Z, hop_length=HOP, length=len(y))
    pk = np.abs(z).max()
    if pk > 0.99:
        z *= 0.99 / pk
    if return_info:
        return z, {
            "bandwidth_hz": output_bandwidth(Y, f, bandwidth_thr_db),
            "matched": bool(match_bandwidth),
        }
    return z


def apply_sibilant_transplant(
    input_path,
    output_audio,
    output_sr,
    min_dur=0.08,
    min_centroid=6000,
    fade_ms=15,
    crossover=1500,
    eq_max_db=6,
    bandwidth_thr_db=-60.0,
    match_bandwidth=True,
):
    """Run the transplant on a finished conversion.

    ``input_path``: ORIGINAL input file (loaded at full quality, mono, 48 kHz;
    the pipeline's 16 kHz audio has nothing above 8 kHz).
    ``output_audio``: 1-D converted audio (int16, or float).
    ``output_sr``: sample rate of ``output_audio``.

    Returns ``(audio, n_segments, segments, info)``: audio has the same length,
    dtype and sample rate as ``output_audio``; segments are ``(start_s, end_s)``
    on the input timeline; ``info = {"bandwidth_hz", "matched"}``.
    """
    import librosa
    import numpy as np

    out = np.asarray(output_audio)
    if out.ndim != 1:
        raise ValueError("expected mono 1-D output audio, got shape %s" % (out.shape,))
    is_int = np.issubdtype(out.dtype, np.integer)
    scale = float(np.iinfo(out.dtype).max + 1) if is_int else 1.0
    y = out.astype(np.float32) / scale

    x, _ = librosa.load(str(input_path), sr=MODEL_SR, mono=True)
    y48 = librosa.resample(y, orig_sr=output_sr, target_sr=MODEL_SR) if output_sr != MODEL_SR else y
    n = min(len(x), len(y48))
    x, y48 = x[:n], y48[:n]

    segs = auto_segments(x, min_dur, min_centroid)
    if not segs:
        return output_audio, 0, [], {"bandwidth_hz": None, "matched": bool(match_bandwidth)}
    z48, info = transplant(
        x,
        y48,
        segs,
        fade_ms,
        crossover,
        eq_max_db,
        bandwidth_thr_db=bandwidth_thr_db,
        return_info=True,
        match_bandwidth=match_bandwidth,
    )
    print(
        "Sibilant transplant: output bandwidth %.1f kHz, %d segments"
        % (info["bandwidth_hz"] / 1000, len(segs)),
        file=sys.stderr,
        flush=True,
    )

    # Resample only the change (resampling is linear), so audio outside the
    # segments is not put through a 48 kHz round trip.
    delta = z48 - y48
    if output_sr != MODEL_SR:
        delta = librosa.resample(delta, orig_sr=MODEL_SR, target_sr=output_sr)
    if len(delta) < len(y):
        delta = np.pad(delta, (0, len(y) - len(delta)))
    res = np.clip(y + delta[: len(y)], -1.0, 1.0)

    if is_int:
        lim = np.iinfo(out.dtype)
        res = np.clip(res * scale, lim.min, lim.max).astype(out.dtype)
    else:
        res = res.astype(out.dtype)
    return res, len(segs), segs, info


# ===========================================================================
# Standalone helper (runs under the Applio venv) — in-place atomic repair
# ===========================================================================
def _wav_apply(input_path: str, wav_path: str) -> dict:
    """Helper body: repair ``wav_path`` in place using ``input_path`` as reference.

    Preserves duration, sample rate and channel count (mono in the normal RVC
    pipeline; multi-channel targets get the same mono delta added to each channel).
    Returns a JSON-friendly dict; raises on bad input (target left untouched).
    """
    import numpy as np
    import soundfile as sf

    src = Path(input_path)
    dst = Path(wav_path)
    if not src.is_file():
        raise RuntimeError(f"源音频不存在：{src.name}")
    if not dst.is_file():
        raise RuntimeError(f"转换结果不存在：{dst.name}")
    audio, sr = sf.read(str(dst), dtype="float32", always_2d=True)
    if audio.size == 0 or audio.shape[0] == 0:
        raise RuntimeError("转换结果为空音频")
    channels = int(audio.shape[1])
    y = audio.mean(axis=1).astype(np.float32)
    out, n, segs, info = apply_sibilant_transplant(str(src), y, int(sr))
    changed = bool(n > 0)
    duration = round(float(audio.shape[0]) / float(sr), 3) if sr else 0.0
    if changed:
        delta = np.asarray(out, dtype=np.float32) - y
        if len(delta) < audio.shape[0]:
            delta = np.pad(delta, (0, audio.shape[0] - len(delta)))
        res = np.clip(audio + delta[: audio.shape[0], None], -1.0, 1.0)
        tmp = dst.with_name(f".{dst.name}.de_{os.getpid()}.tmp.wav")
        try:
            sf.write(str(tmp), res, int(sr), subtype="PCM_16")
            os.replace(tmp, dst)
        finally:
            try:
                if tmp.is_file():
                    tmp.unlink()
            except OSError:
                pass
        # verify the rewritten file still decodes with the same duration
        check, check_sr = sf.read(str(dst), dtype="float32", always_2d=True)
        if int(check_sr) != int(sr) or abs(check.shape[0] - audio.shape[0]) > 1:
            raise RuntimeError("修复后的音频时长/采样率异常")
    return {
        "ok": True,
        "segments": int(n),
        "changed": changed,
        "segments_s": [[round(float(a), 3), round(float(b), 3)] for a, b in segs],
        "bandwidth_hz": round(float(info["bandwidth_hz"]), 1) if info.get("bandwidth_hz") else None,
        "sample_rate": int(sr),
        "channels": channels,
        "duration": duration,
    }


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="S/SH de-electric post-filter (adapted from RVC_natural, MIT). "
        "Run with the Applio venv Python; prints one JSON line."
    )
    parser.add_argument("--apply", action="store_true", help="apply the transplant in place to --output")
    parser.add_argument("--input", required=True, help="original input audio (reference hiss source)")
    parser.add_argument("--output", required=True, help="converted 44.1k WAV to repair in place")
    args = parser.parse_args(argv)
    if not args.apply:
        parser.error("only --apply mode is supported")
    try:
        result = _wav_apply(args.input, args.output)
    except Exception as exc:  # noqa: BLE001 - always report JSON so the coordinator can explain
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


# ===========================================================================
# Bridge-safe coordinator
# ===========================================================================
def default_python() -> str:
    """Resolve the Applio (RVC) venv Python that provides librosa/scipy/soundfile.

    ``MUSIC_COVER_DE_ELECTRIC_PYTHON`` is an explicit override (tests / diagnostics):
    it is returned as-is even when it does not exist, so a bad override fails
    readably (``未找到 Applio（RVC）Python 环境`` / exit code) instead of silently
    falling back to a working interpreter.
    """
    env_py = (os.environ.get("MUSIC_COVER_DE_ELECTRIC_PYTHON") or "").strip()
    if env_py:
        return env_py
    try:
        from . import config

        s = config.resolved_settings()
        for key in ("rvc_python", "uvr_python"):
            cand = str(s.get(key) or "")
            if cand and Path(cand).is_file():
                return cand
    except Exception:
        pass
    return ""


def _parse_last_json(text: str) -> dict | None:
    """Return the last JSON object printed on stdout (helper prints exactly one line)."""
    for line in reversed((text or "").splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            data = json.loads(line)
        except Exception:
            continue
        if isinstance(data, dict):
            return data
    return None


def apply_de_electric(
    source_path: str | Path,
    target_wav: str | Path,
    *,
    python: str | None = None,
    job=None,
    timeout: float = DEFAULT_TIMEOUT_S,
) -> dict:
    """Repair long S/SH fricatives in ``target_wav`` in place using ``source_path``.

    Runs the standalone helper under the Applio venv (librosa/scipy/soundfile).
    Never raises: returns ``{"ok": True, "segments": n, "changed": bool, "error": None, ...}``
    on success, or ``{"ok": False, "segments": 0, "error": "<中文原因>"}`` on any
    failure — in which case ``target_wav`` is left untouched.  ``segments == 0``
    (no long S/SH detected) also leaves the file bit-identical.
    """
    src = Path(str(source_path))
    dst = Path(str(target_wav))
    if job is not None:
        try:
            job.log(f"去电音：S/SH 修复后处理开始（参考源 {src.name} → {dst.name}）")
        except Exception:
            pass
    if not src.is_file():
        return {"ok": False, "segments": 0, "error": f"去电音失败：源音频不存在（{src.name}）"}
    if not dst.is_file():
        return {"ok": False, "segments": 0, "error": "去电音失败：转换结果文件不存在"}
    py = python or default_python()
    if not py or not Path(py).is_file():
        return {
            "ok": False,
            "segments": 0,
            "error": "去电音失败：未找到 Applio（RVC）Python 环境，无法运行 S/SH 修复",
        }
    try:
        from . import config

        env = config.python_env({"PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"})
    except Exception:
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
    cmd = [
        str(py),
        "-u",
        str(Path(__file__).resolve()),
        "--apply",
        "--input",
        str(src),
        "--output",
        str(dst),
    ]
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=float(timeout),
            env=env,
            cwd=str(_HELPER_REPO_ROOT),
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "segments": 0,
            "error": f"去电音失败：S/SH 修复超时（超过 {int(timeout)} 秒），已保留原转换结果",
        }
    except OSError as exc:
        return {"ok": False, "segments": 0, "error": f"去电音失败：无法启动后处理进程（{exc}）"}
    elapsed = round(time.time() - t0, 2)
    payload = _parse_last_json(proc.stdout or "")
    if proc.returncode == 0 and isinstance(payload, dict) and payload.get("ok"):
        return {
            "ok": True,
            "segments": int(payload.get("segments") or 0),
            "changed": bool(payload.get("changed")),
            "segments_s": payload.get("segments_s") or [],
            "bandwidth_hz": payload.get("bandwidth_hz"),
            "elapsed_s": elapsed,
            "error": None,
        }
    detail = ""
    if isinstance(payload, dict) and payload.get("error"):
        detail = str(payload["error"])
    elif (proc.stderr or "").strip():
        detail = (proc.stderr or "").strip().splitlines()[-1][:300]
    elif (proc.stdout or "").strip():
        detail = (proc.stdout or "").strip().splitlines()[-1][:300]
    if not detail:
        detail = f"后处理进程异常退出（退出码 {proc.returncode}）"
    return {"ok": False, "segments": 0, "error": f"去电音失败：{detail}"}


__all__ = [
    "DEFAULT_TIMEOUT_S",
    "MODEL_SR",
    "apply_de_electric",
    "apply_sibilant_transplant",
    "auto_segments",
    "default_python",
    "output_bandwidth",
    "transplant",
]


if __name__ == "__main__":
    sys.exit(_main())
