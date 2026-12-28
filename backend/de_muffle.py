"""Optional "clear voice" (de-muffle / presence) post-process for RVC output (v0.2.3).

CONTRACT_V2 §9.4 — 「清晰人声（去闷/提亮，实验性）」:

    RVC output (44.1 kHz WAV)
      → de_electric (optional, :mod:`backend.de_electric`)
      → de_muffle  (this module, optional)
      → publish

DSP chain (deterministic, RBJ biquads, applied in this exact order):

    1. highpass    70 Hz,  Q 0.7071        — remove rumble / "high-pass clarity"
    2. peaking     250 Hz, -2.5 dB, Q 1.0  — cut low-mid mud ("去浑浊")
    3. peaking     3500 Hz, +3.0 dB, Q 0.9 — presence / intelligibility ("临场感")
    4. high-shelf  9000 Hz, +2.5 dB, S=1   — air / brightness ("空气感")

The filter design lives **once** in the shared :mod:`backend.dsp_eq` toolkit
(``dsp_eq.DE_MUFFLE_SPECS`` + ``dsp_eq.apply_de_muffle``, also used by the mixer
EQ — task-35); this module owns only the WAV I/O, the atomic in-place rewrite,
the result/log contract and the failure policy.  There is no duplicated RBJ /
FIR implementation here.

It only changes the converted dry vocal's tone — never speed, pitch, duration,
sample rate or channel count.  The file is rewritten in place atomically (temp
file in the same directory + ``os.replace``); on any failure the previous audio
(plain RVC output or the de_electric result) is left untouched and a readable
Chinese error is returned.  When the API flag is not set, callers never invoke
this module at all, so old outputs stay bit-identical.

Implementation notes
--------------------
* Runs directly in the bridge Python process (numpy + stdlib ``wave`` only; no
  subprocess, no scipy/librosa/Applio venv).  16-bit PCM WAV (mono or stereo,
  any sample rate) is read/processed/written; RVC's pipeline output is always
  16-bit PCM 44.1 kHz.
* ``dsp_eq.apply_de_muffle`` returns a new float64 array of the same shape/length
  (no tail, no resampling, no normalisation/clipping); this module clips to
  [-1, 1], quantises back to 16-bit PCM, writes a temp file, verifies
  sr/channels/frames, then replaces the target.
* Silent input → quantised output identical → file not rewritten (``changed=false``).
* **Test-only failure injection**: setting the environment variable
  ``MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1`` makes :func:`apply_de_muffle` fail with a
  controlled readable error *before touching the WAV* (so `rvc`'s fallback path can
  be exercised end-to-end).  It is for automated tests / diagnostics only and must
  never be set in production (default: unset → normal operation).
"""

from __future__ import annotations

import os
import time
import wave
from pathlib import Path

from . import dsp_eq

#: Test-only failure-injection switch (see module docstring; never set in production).
FORCE_FAIL_ENV = "MUSIC_COVER_DE_MUFFLE_FORCE_FAIL"

#: Deterministic description of the chain (single source of truth: dsp_eq.DE_MUFFLE_SPECS).
#: ``type`` mirrors ``dsp_eq.FilterSpec.kind`` verbatim: ``highpass`` / ``peaking`` /
#: ``highshelf`` / ``lowshelf`` (also what the mixer EQ docs and QA reference use).


def _force_fail_enabled() -> bool:
    """True when the test-only failure injection env var is set (see module docstring)."""
    raw = (os.environ.get(FORCE_FAIL_ENV) or "").strip().lower()
    return raw in ("1", "true", "yes", "on")


def muffle_chain() -> list[dict]:
    """Return a JSON-friendly, deterministic description of the de_muffle chain.

    Built from ``dsp_eq.DE_MUFFLE_SPECS`` so the DSP definition and the reported
    ``de_muffle_chain`` can never drift apart.  Order is the processing order.
    """
    out: list[dict] = []
    for spec in dsp_eq.DE_MUFFLE_SPECS:
        item: dict = {
            "type": str(spec.kind),
            "freq_hz": float(spec.freq),
        }
        if spec.kind in ("highshelf", "lowshelf", "peaking"):
            item["gain_db"] = float(spec.gain_db)
        if spec.kind in ("peaking", "highpass", "lowpass") and spec.q is not None:
            item["q"] = float(spec.q)
        if spec.kind in ("highshelf", "lowshelf"):
            item["s"] = float(dsp_eq.SHELF_SLOPE)
        if spec.label:
            item["label"] = spec.label
        out.append(item)
    return out


# --------------------------------------------------------------------------- WAV I/O (16-bit PCM)
def _read_wav_16(path: Path):
    """Read a 16-bit PCM WAV → (float64 array shape (n, ch), sr, raw int16 array, channels)."""
    import numpy as np

    with wave.open(str(path), "rb") as w:
        channels = w.getnchannels()
        width = w.getsampwidth()
        sr = w.getframerate()
        frames = w.getnframes()
        comptype = w.getcomptype()
        if comptype != "NONE":
            raise RuntimeError(f"去闷失败：不支持的 WAV 压缩格式（{comptype}）")
        if width != 2:
            raise RuntimeError(f"去闷失败：仅支持 16-bit PCM WAV（当前 {width * 8}-bit）")
        if channels < 1 or frames < 1:
            raise RuntimeError("去闷失败：转换结果为空音频")
        raw = w.readframes(frames)
    pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, channels).astype(np.int16, copy=True)
    audio = pcm.astype(np.float64) / 32768.0
    return audio, int(sr), pcm, channels


def _write_wav_16_atomic(path: Path, pcm, sr: int, channels: int) -> None:
    """Write 16-bit PCM WAV to a temp file next to ``path``, verify, then replace atomically."""
    tmp = path.with_name(f".{path.name}.muffle_{os.getpid()}.tmp.wav")
    try:
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(int(channels))
            w.setsampwidth(2)
            w.setframerate(int(sr))
            w.writeframes(pcm.astype("<i2").tobytes())
        # verify the temp file before publishing it over the converted WAV
        with wave.open(str(tmp), "rb") as w:
            if (
                w.getnchannels() != int(channels)
                or w.getsampwidth() != 2
                or w.getframerate() != int(sr)
                or w.getnframes() != int(pcm.shape[0])
            ):
                raise RuntimeError("去闷失败：写回后的音频时长/采样率/声道异常")
        os.replace(tmp, path)
    finally:
        try:
            if tmp.is_file():
                tmp.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- public API
def _process_wav(wav_path: Path) -> dict:
    """Apply the shared de_muffle chain (dsp_eq) to ``wav_path`` in place; returns JSON-ready info."""
    import numpy as np

    if not wav_path.is_file():
        raise RuntimeError(f"去闷失败：转换结果文件不存在（{wav_path.name}）")
    t0 = time.time()
    audio, sr, pcm, channels = _read_wav_16(wav_path)
    before = pcm.astype(np.int16, copy=True)
    peak_before = float(np.max(np.abs(audio))) if audio.size else 0.0
    processed = np.asarray(dsp_eq.apply_de_muffle(audio, sr), dtype=np.float64)
    if processed.shape != audio.shape:
        raise RuntimeError("去闷失败：DSP 输出形状与输入不一致")
    peak_raw = float(np.max(np.abs(processed))) if processed.size else 0.0
    clipped = int(np.sum((processed < -1.0) | (processed > 1.0))) if processed.size else 0
    out = np.clip(np.rint(processed * 32768.0), -32768.0, 32767.0).astype(np.int16).reshape(audio.shape)
    changed = bool(np.any(out != before))
    if changed:
        _write_wav_16_atomic(wav_path, out, sr, channels)
        # re-read to confirm the write preserved shape/sr/channels
        _check, check_sr, check_pcm, check_ch = _read_wav_16(wav_path)
        if check_sr != sr or check_ch != channels or check_pcm.shape != pcm.shape:
            raise RuntimeError("去闷失败：写回后的音频时长/采样率/声道异常")
    duration = round(float(pcm.shape[0]) / float(sr), 3) if sr else 0.0
    peak_after = float(np.max(np.abs(out.astype(np.float64) / 32768.0))) if out.size else 0.0
    return {
        "ok": True,
        "changed": changed,
        "chain": muffle_chain(),
        "sample_rate": int(sr),
        "channels": int(channels),
        "frames": int(pcm.shape[0]),
        "duration": duration,
        "peak_before": round(peak_before, 4),
        "peak_after": round(peak_after, 4),
        "peak_raw": round(peak_raw, 4),
        "clipped_samples": clipped,
        "elapsed_s": round(time.time() - t0, 3),
    }


def apply_de_muffle(wav_path: str | Path, *, job=None) -> dict:
    """Apply the "clear voice" (de-muffle / presence) EQ chain to ``wav_path`` in place.

    Never raises.  Returns ``{"ok": True, "changed": bool, "chain": [...],
    "sample_rate", "channels", "frames", "duration", "peak_before", "peak_after",
    "clipped_samples", "elapsed_s", "error": None}`` on success, or
    ``{"ok": False, "error": "去闷失败：…", "chain": [...], "changed": False}`` on
    any failure — in which case ``wav_path`` is left untouched (no temp files left,
    previous stage kept: plain RVC or de_electric result).

    ``job`` is accepted for symmetry with :func:`backend.de_electric.apply_de_electric`;
    rvc logs the de_muffle outcome itself (``_postprocess_de_muffle``).

    Test-only switch: ``MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1`` forces the controlled
    failure path (returns ``ok=False`` with a readable error, WAV untouched) so that
    callers/tests can verify the fallback without corrupting audio.
    """
    if _force_fail_enabled():
        return {
            "ok": False,
            "error": "去闷失败：测试用失败注入（MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1）",
            "chain": muffle_chain(),
            "changed": False,
        }
    try:
        result = _process_wav(Path(str(wav_path)))
        result["error"] = None
        return result
    except Exception as exc:  # noqa: BLE001 - best-effort post-process, never fail the conversion
        msg = str(exc)
        if not msg.startswith("去闷失败"):
            msg = f"去闷失败：{msg}"
        return {"ok": False, "error": msg, "chain": muffle_chain(), "changed": False}


__all__ = [
    "FORCE_FAIL_ENV",
    "apply_de_muffle",
    "muffle_chain",
]


if __name__ == "__main__":  # tiny self-check: python backend/de_muffle.py <wav> [out.wav]
    import shutil
    import sys

    if len(sys.argv) < 2:
        print("usage: python backend/de_muffle.py <wav> [out.wav]")
        raise SystemExit(2)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
    if dst != src:
        shutil.copyfile(src, dst)
    info = apply_de_muffle(dst)
    print(info)
    raise SystemExit(0 if info.get("ok") else 1)
