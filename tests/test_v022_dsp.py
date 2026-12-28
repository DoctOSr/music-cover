"""v0.2.2 mixer DSP tests (CONTRACT_V2 §8.2): per-track brightness_db (high-shelf) + wet (convolution reverb)
in export_mix (files & tracks modes).

Independent verification (does NOT import backend DSP helpers; re-implements the contract recipe):
- default / explicit 0 / null: bit-identical to the legacy output (and to each other), legacy formula reference;
- brightness +12/-12: high-band energy up/down vs 0 dB, low band ~unchanged; matches RBJ high-shelf (S=1, 3200 Hz)
  reference within tolerance; clamp; log lines;
- wet: dry/wet linear mix, deterministic stereo convolution with the contract IR (1.2 s incl. 20 ms predelay,
  xorshift32 seeds 0x4D435631/0x4D435632, env exp(-6.9078*k/N), 5 ms fade-in, one-pole LPF 0.5, per-channel
  sum(y^2)=1); reverb tail energy in the silence region, no duration extension, dry=1-wet; matches reference;
- clamp (out-of-range numeric) + readable Chinese errors (non-numeric / bool / NaN / Inf), files & tracks;
- tracks mode on a real 15 s separated project: default bit-identical, new fields applied, duration/sr/channels
  unchanged, log/result structure; muted tracks skipped; combined gain/pan/master unchanged semantics.
"""
from __future__ import annotations

import json
import math
import re
import time
import unittest
import wave
from pathlib import Path

import numpy as np
import soundfile as sf

import _helpers as H

H.setup_env()
from backend import config, media  # noqa: E402

SR = 44100
CH = 2
FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
LOG_RE = re.compile(r"透亮度\s*[+-]\d+(?:\.\d+)?\s*dB，干湿度\s*\d+%")


# --------------------------------------------------------------------------- reference DSP (from CONTRACT §8.2)
def _ir_channel(seed: int, sr: int = SR, length_s: float = 1.2, predelay_s: float = 0.02) -> np.ndarray:
    L = int(round(length_s * sr))
    pre = int(round(predelay_s * sr))
    N = L - pre
    mask = 0xFFFFFFFF
    x = seed & mask
    u = np.empty(N, dtype=np.float64)
    for k in range(N):
        x ^= (x << 13) & mask
        x ^= x >> 17
        x ^= (x << 5) & mask
        x &= mask
        u[k] = x / 4294967296.0
    noise = 2.0 * u - 1.0
    k = np.arange(N, dtype=np.float64)
    env = np.exp(-6.9078 * k / N)
    fade = np.minimum(1.0, k / (0.005 * sr))
    s = noise * env * fade
    y = np.empty(N, dtype=np.float64)
    prev = 0.0
    for i in range(N):
        prev = prev + 0.5 * (s[i] - prev)
        y[i] = prev
    ir = np.zeros(L, dtype=np.float64)
    ir[pre:] = y
    ir /= math.sqrt(float(np.sum(ir * ir)))
    return ir


def _make_ir(sr: int = SR) -> np.ndarray:
    """(L, 2) stereo IR: col0 = left seed, col1 = right seed."""
    return np.stack([_ir_channel(0x4D435631, sr), _ir_channel(0x4D435632, sr)], axis=1)


def _shelf_coeffs(gain_db: float, fc: float = 3200.0, sr: int = SR, S: float = 1.0):
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / S - 1.0) + 2.0)
    b0 = A * ((A + 1) + (A - 1) * cw + 2 * math.sqrt(A) * alpha)
    b1 = -2 * A * ((A - 1) + (A + 1) * cw)
    b2 = A * ((A + 1) + (A - 1) * cw - 2 * math.sqrt(A) * alpha)
    a0 = (A + 1) - (A - 1) * cw + 2 * math.sqrt(A) * alpha
    a1 = 2 * ((A - 1) - (A + 1) * cw)
    a2 = (A + 1) - (A - 1) * cw - 2 * math.sqrt(A) * alpha
    return b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0


def _highshelf_ref(x: np.ndarray, gain_db: float) -> np.ndarray:
    """RBJ high-shelf, DF2T, per channel (float64)."""
    if abs(gain_db) < 1e-12:
        return np.asarray(x, dtype=np.float64).copy()
    b0, b1, b2, a1, a2 = _shelf_coeffs(gain_db)
    out = np.empty_like(x, dtype=np.float64)
    for c in range(x.shape[1]):
        s1 = s2 = 0.0
        for n in range(x.shape[0]):
            xn = float(x[n, c])
            yn = b0 * xn + s1
            s1 = b1 * xn - a1 * yn + s2
            s2 = b2 * xn - a2 * yn
            out[n, c] = yn
    return out


def _fftconv(x: np.ndarray, ir: np.ndarray, n_out: int) -> np.ndarray:
    """Linear convolution per channel, truncated to n_out (same length as dry)."""
    n = x.shape[0]
    m = ir.shape[0]
    N = 1 << int(math.ceil(math.log2(max(2, n + m - 1))))
    out = np.empty((n_out, x.shape[1]), dtype=np.float64)
    for c in range(x.shape[1]):
        X = np.fft.rfft(x[:, c], N)
        I = np.fft.rfft(ir[:, c], N)
        y = np.fft.irfft(X * I, N)[:n_out]
        out[:, c] = y
    return out


def _pan_gains(pan: float) -> tuple[float, float]:
    pan = max(-1.0, min(1.0, float(pan)))
    theta = (pan + 1.0) * math.pi / 4.0
    root2 = math.sqrt(2.0)
    return min(1.0, root2 * math.cos(theta)), min(1.0, root2 * math.sin(theta))


def _reference_track(x: np.ndarray, *, gain_db: float = 0.0, pan: float = 0.0,
                     brightness_db: float = 0.0, wet: float = 0.0, ir: np.ndarray | None = None) -> np.ndarray:
    """Reference single-track chain: high-shelf -> gain -> equal-power pan -> dry/wet, float64."""
    x64 = np.asarray(x, dtype=np.float64)
    s = _highshelf_ref(x64, brightness_db)
    gain = 10.0 ** (gain_db / 20.0)
    gl, gr = _pan_gains(pan)
    s = s * np.array([gain * gl, gain * gr], dtype=np.float64)
    if wet > 0.0:
        if ir is None:
            ir = _make_ir()
        w = _fftconv(s, ir, s.shape[0])
        s = (1.0 - wet) * s + wet * w
    return s


# --------------------------------------------------------------------------- helpers
def _read_pcm(path: Path) -> tuple[np.ndarray, int, int]:
    """Return (int16 array [n, ch], sr, channels) from a PCM16 WAV."""
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype="<i2").reshape(-1, ch), sr, ch


def _pcm_bytes(path: Path) -> bytes:
    with wave.open(str(path), "rb") as wf:
        return wf.readframes(wf.getnframes())


def _to_float(pcm: np.ndarray) -> np.ndarray:
    return pcm.astype(np.float64) / 32768.0


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2))) if x.size else 0.0


def _db(x: float, ref: float = 1.0) -> float:
    return 20.0 * math.log10(max(x, 1e-12) / max(ref, 1e-12))


def _band_energy(sig: np.ndarray, lo: float, hi: float, sr: int = SR) -> float:
    """Mean power in [lo, hi) Hz of a mono signal via rFFT."""
    x = np.asarray(sig, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = len(x)
    w = np.hanning(n)
    X = np.fft.rfft(x * w)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    m = (f >= lo) & (f < hi)
    return float(np.mean(np.abs(X[m]) ** 2)) if np.any(m) else 0.0


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64).ravel()
    b = np.asarray(b, dtype=np.float64).ravel()
    d = math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b)))
    return float(np.sum(a * b) / d) if d > 0 else 0.0


class V022DspTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}
        cls.ir = _make_ir()
        up = H.WORKSPACE / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(20261228)
        t = np.arange(int(2.0 * SR)) / SR
        # (1) tonal fixture: L = 500 Hz sine, R = 9 kHz sine -> clean high-shelf band measurement
        lh = np.stack([0.40 * np.sin(2 * np.pi * 500 * t), 0.22 * np.sin(2 * np.pi * 9000 * t)], axis=1).astype(np.float32)
        cls.f_lowhigh = up / "v022_lowhigh.wav"
        sf.write(str(cls.f_lowhigh), lh, SR, subtype="PCM_16")
        # (2) pulse fixture: 0.35 s noise burst + 1.85 s silence -> reverb tail / dry-wet / truncation
        n = int(2.2 * SR)
        burst = int(0.35 * SR)
        pulse = np.zeros((n, 2), dtype=np.float32)
        pulse[:burst, 0] = 0.28 * rng.standard_normal(burst)
        pulse[:burst, 1] = 0.28 * rng.standard_normal(burst) + 0.15 * np.sin(2 * np.pi * 700 * t[:burst])
        cls.f_pulse = up / "v022_pulse.wav"
        sf.write(str(cls.f_pulse), pulse, SR, subtype="PCM_16")
        # (3) broadband noise fixture (stereo, different seeds) -> combined gain/pan/master/reference
        noise = np.stack([0.28 * rng.standard_normal(len(t)), 0.24 * rng.standard_normal(len(t))], axis=1).astype(np.float32)
        cls.f_noise = up / "v022_noise.wav"
        sf.write(str(cls.f_noise), noise, SR, subtype="PCM_16")
        # (4) short low-level clip for multi-track legacy formula (different length -> max length rule)
        t2 = np.arange(int(1.3 * SR)) / SR
        short = np.stack([0.20 * np.sin(2 * np.pi * 330 * t2), 0.18 * np.sin(2 * np.pi * 550 * t2)], axis=1).astype(np.float32)
        cls.f_short = up / "v022_short.wav"
        sf.write(str(cls.f_short), short, SR, subtype="PCM_16")
        # (5) 1.0 s short clip: 0.25 s burst + 0.75 s silence -> wet reverb tail must survive to the MIX duration (2.0 s)
        n1 = int(1.0 * SR)
        b1 = int(0.25 * SR)
        sw = np.zeros((n1, 2), dtype=np.float32)
        sw[:b1, 0] = 0.28 * rng.standard_normal(b1)
        sw[:b1, 1] = 0.28 * rng.standard_normal(b1)
        cls.f_short_wet = up / "v022_short_wet.wav"
        sf.write(str(cls.f_short_wet), sw, SR, subtype="PCM_16")
        # (6) mono 440 Hz sine -> ffmpeg mono->stereo upmix is measured (center -3.01 dB law) for the pan/level test
        tm = np.arange(int(1.5 * SR)) / SR
        cls.f_mono = up / "v022_mono.wav"
        sf.write(str(cls.f_mono), (0.5 * np.sin(2 * np.pi * 440 * tm)).astype(np.float32), SR, subtype="PCM_16")
        cls.exports_dir = H.WORKSPACE / "exports"
        print(f"\n[setup] fixtures: lowhigh/pulse/noise/short in {up}; IR L={len(cls.ir)}", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v022_dsp_evidence.json", self.evidence)

    def _export(self, files=None, tracks=None, *, project_id=None, master_gain_db=0.0, fmt="wav",
                label="v022:export", expect_error=False, log=True):
        params: dict = {"format": fmt, "master_gain_db": master_gain_db}
        if tracks is not None:
            params["project_id"] = project_id
            params["tracks"] = tracks
        else:
            params["files"] = files
        job = H.run_task(self.api, "export_mix", params, timeout=240, label=label, poll=0.2)
        if expect_error:
            return job, None
        self.assertJobDone(job, label=label, log=log)
        res = job["result"]
        for k in ("rel", "path", "duration"):
            self.assertIn(k, res, f"export_mix result missing {k}: {res}")
        p = Path(res["path"])
        self.assertTrue(p.is_file(), f"exported file missing: {p}")
        self.assertGreater(p.stat().st_size, 10_000, "exported file too small")
        return job, p

    def _file(self, path: Path, **kw) -> dict:
        d = {"path": str(path), "gain_db": 0.0, "pan": 0.0, "muted": False}
        d.update(kw)
        return d

    def _export_paths_snapshot(self) -> set[str]:
        return {p.name for p in self.exports_dir.glob("mix_*")} if self.exports_dir.is_dir() else set()

    # ------------------------------------------------------------------ 01
    def test_01_default_and_explicit_zero_bit_identical_legacy_formula(self):
        # (a) single track: omitted vs explicit 0 vs null -> byte-identical; repeated run deterministic
        j0, p0 = self._export([self._file(self.f_noise)], label="v022:default")
        j1, p1 = self._export([self._file(self.f_noise, brightness_db=0, wet=0)], label="v022:explicit_zero")
        j2, p2 = self._export([self._file(self.f_noise, brightness_db=None, wet=None)], label="v022:null_default")
        j3, p3 = self._export([self._file(self.f_noise)], label="v022:default_repeat")
        b0, b1, b2, b3 = _pcm_bytes(p0), _pcm_bytes(p1), _pcm_bytes(p2), _pcm_bytes(p3)
        self.assertEqual(b0, b1, "omitted fields vs explicit 0 must be bit-identical (old behavior preserved)")
        self.assertEqual(b0, b2, "null must behave like omitted/0")
        self.assertEqual(b0, b3, "default export must be deterministic")
        # (b) multi-track legacy formula: gain/pan/muted/master unchanged; reference = old mixing math
        files = [self._file(self.f_noise, gain_db=-4.0, pan=-0.35, muted=False),
                 self._file(self.f_short, gain_db=2.5, pan=0.4, muted=False),
                 self._file(self.f_lowhigh, muted=True)]
        j4, p4 = self._export(files, master_gain_db=-1.5, label="v022:legacy_multi")
        pcm, sr, ch = _read_pcm(p4)
        self.assertEqual((sr, ch), (SR, CH))
        from backend import media as _media
        x0 = _media.decode_audio(self.f_noise, sr=SR, channels=CH).astype(np.float32)
        x1 = _media.decode_audio(self.f_short, sr=SR, channels=CH).astype(np.float32)
        n = max(len(x0), len(x1))
        ref = np.zeros((n, CH), dtype=np.float32)
        for x, gain_db, pan in ((x0, -4.0, -0.35), (x1, 2.5, 0.4)):
            gain = 10.0 ** (gain_db / 20.0)
            gl, gr = _pan_gains(pan)
            ref[: len(x), 0] += x[:, 0] * np.float32(gain * gl)
            ref[: len(x), 1] += x[:, 1] * np.float32(gain * gr)
        ref *= np.float32(10.0 ** (-1.5 / 20.0))
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype("<i2")
        self.assertEqual(len(pcm), len(ref_pcm), f"duration/length changed: {len(pcm)} vs {len(ref_pcm)}")
        maxdiff = int(np.max(np.abs(pcm.astype(np.int32) - ref_pcm.astype(np.int32)))) if len(pcm) else 0
        self.assertLessEqual(maxdiff, 1, f"legacy formula mismatch: maxdiff={maxdiff} LSB (old path must be unchanged)")
        # (c) log format: default tracks still log 透亮度 +0.0 dB，干湿度 0%
        log_txt = "\n".join(j0.get("log") or [])
        self.assertRegex(log_txt, LOG_RE, f"job log must contain 透亮度/干湿度 fields: {log_txt[-400:]}")
        self.assertIn("透亮度 +0.0 dB，干湿度 0%", log_txt)
        self.evidence["default_legacy"] = {
            "single_bit_identical": bool(b0 == b1 == b2 == b3), "multi_track_maxdiff_lsb": maxdiff,
            "multi_duration": j4["result"]["duration"], "multi_len": int(len(pcm)),
            "log_line": [ln for ln in (j4.get("log") or []) if "透亮度" in ln][:3],
            "elapsed": {"default": j0["_elapsed"], "legacy_multi": j4["_elapsed"]},
        }
        print(f"\n[evidence] default bit-identical={b0 == b1 == b2 == b3}; legacy multi maxdiff={maxdiff} LSB; "
              f"log lines={[ln for ln in (j4.get('log') or []) if '透亮度' in ln][:2]}", flush=True)

    # ------------------------------------------------------------------ 02
    def test_02_brightness_shelf_energy_reference_clamp_log(self):
        _, p0 = self._export([self._file(self.f_lowhigh)], label="v022:bright_base")
        _, ppos = self._export([self._file(self.f_lowhigh, brightness_db=12)], label="v022:bright_p12")
        _, pneg = self._export([self._file(self.f_lowhigh, brightness_db=-12)], label="v022:bright_m12")
        base, pos, neg = _read_pcm(p0)[0], _read_pcm(ppos)[0], _read_pcm(pneg)[0]
        self.assertEqual(base.shape, pos.shape, "brightness must not change sample count")
        self.assertEqual(base.shape, neg.shape)
        x = _to_float(base)
        # L channel = 500 Hz (low band), R channel = 9 kHz (high band)
        low_db = _db(_rms(_to_float(pos)[:, 0]), _rms(x[:, 0]))
        low_db_neg = _db(_rms(_to_float(neg)[:, 0]), _rms(x[:, 0]))
        high_db = _db(_rms(_to_float(pos)[:, 1]), _rms(x[:, 1]))
        high_db_neg = _db(_rms(_to_float(neg)[:, 1]), _rms(x[:, 1]))
        self.assertGreater(high_db, 6.0, f"+12 dB shelf must raise 9 kHz energy significantly (got {high_db:+.2f} dB)")
        self.assertLess(high_db_neg, -6.0, f"-12 dB shelf must lower 9 kHz energy significantly (got {high_db_neg:+.2f} dB)")
        self.assertLess(abs(low_db), 1.5, f"500 Hz (below shelf) should stay ~unchanged: {low_db:+.2f} dB")
        self.assertLess(abs(low_db_neg), 1.5, f"500 Hz (below shelf) should stay ~unchanged: {low_db_neg:+.2f} dB")
        # independent RBJ high-shelf reference (DF2T, S=1, 3200 Hz) on the decoded input
        from backend import media as _media
        inp = _media.decode_audio(self.f_lowhigh, sr=SR, channels=CH)
        for name, gain, pcm in (("+12", 12.0, pos), ("-12", -12.0, neg)):
            ref = _reference_track(inp, brightness_db=gain)
            y = _to_float(pcm)
            corr = _corr(y, ref)
            err = _rms(y - ref) / max(_rms(ref), 1e-9)
            self.assertGreater(corr, 0.9995, f"brightness {name} output deviates from RBJ reference: corr={corr:.5f}")
            self.assertLess(err, 0.01, f"brightness {name} reference relative error too high: {err:.4f}")
        # clamp: +99 -> +12 (bit-identical), -99 -> -12
        _, p99 = self._export([self._file(self.f_lowhigh, brightness_db=99)], label="v022:bright_clamp99")
        _, pm99 = self._export([self._file(self.f_lowhigh, brightness_db=-99)], label="v022:bright_clampm99")
        self.assertEqual(_pcm_bytes(p99), _pcm_bytes(ppos), "brightness_db=99 must clamp to +12 (bit-identical)")
        self.assertEqual(_pcm_bytes(pm99), _pcm_bytes(pneg), "brightness_db=-99 must clamp to -12 (bit-identical)")
        # value as numeric string accepted ("6" works), log format with +12.0
        j6, p6 = self._export([self._file(self.f_lowhigh, brightness_db="6")], label="v022:bright_str6")
        self.assertTrue(p6.is_file())
        log_txt = "\n".join(j6.get("log") or [])
        self.assertRegex(log_txt, re.compile(r"透亮度\s*\+6\.0\s*dB，干湿度\s*0%"), f"log wrong: {log_txt[-300:]}")
        self.evidence["brightness"] = {
            "low_band_db": {"p12": round(low_db, 2), "m12": round(low_db_neg, 2)},
            "high_band_db": {"p12": round(high_db, 2), "m12": round(high_db_neg, 2)},
            "clamp_99_eq_12": _pcm_bytes(p99) == _pcm_bytes(ppos), "clamp_m99_eq_m12": _pcm_bytes(pm99) == _pcm_bytes(pneg),
            "elapsed": {"p12": j6["_elapsed"]},
        }
        print(f"\n[evidence] brightness: 9k band +12 -> {high_db:+.2f} dB, -12 -> {high_db_neg:+.2f} dB; 500 Hz: {low_db:+.2f}/{low_db_neg:+.2f} dB; "
              f"clamp99==+12:{_pcm_bytes(p99) == _pcm_bytes(ppos)}", flush=True)

    # ------------------------------------------------------------------ 03
    def test_03_wet_reverb_reference_tail_dry_ratio_clamp(self):
        j0, p0 = self._export([self._file(self.f_pulse)], label="v022:wet_base")
        j5, p5 = self._export([self._file(self.f_pulse, wet=0.5)], label="v022:wet_50")
        j10, p10 = self._export([self._file(self.f_pulse, wet=1.0)], label="v022:wet_100")
        j5b, p5b = self._export([self._file(self.f_pulse, wet=0.5)], label="v022:wet_50_repeat")
        base_pcm, sr, ch = _read_pcm(p0)
        p50, p100 = _read_pcm(p5)[0], _read_pcm(p10)[0]
        b50, b100, b0 = _pcm_bytes(p5), _pcm_bytes(p10), _pcm_bytes(p0)
        self.assertEqual(sr, SR)
        self.assertEqual(ch, CH)
        self.assertEqual(base_pcm.shape, p50.shape, "wet must not change duration/sample count (no reverb tail extension)")
        self.assertEqual(base_pcm.shape, p100.shape)
        self.assertEqual(b50, _pcm_bytes(p5b), "wet export must be deterministic (fixed seeds)")
        x = _to_float(base_pcm)
        y5, y10 = _to_float(p50), _to_float(p100)
        # silence region tail: [0.9s, 2.15s]; baseline is ~0
        a, b = int(0.9 * SR), int(2.15 * SR)
        tail0 = _rms(x[a:b])
        tail5 = _rms(y5[a:b])
        tail10 = _rms(y10[a:b])
        self.assertLess(tail0, 1e-4, f"baseline silence region should be ~silent: {tail0:.2e}")
        self.assertGreater(tail5, 5e-4, f"wet=0.5 must leave measurable reverb tail: {tail5:.2e}")
        self.assertGreater(tail10, 1.5 * tail5, f"wet=1 tail should be about 2x wet=0.5 tail: {tail10:.2e} vs {tail5:.2e}")
        self.assertLess(tail10, 2.8 * tail5, f"wet=1/wet=0.5 tail ratio out of range: {tail10:.2e} vs {tail5:.2e}")
        # independent reference: out = (1-wet)*x + wet*conv(x, IR); wet=1 -> conv only; wet=0.5 -> 0.5*(x+conv)
        # export writes 16-bit PCM and clips to ±1.0 (existing write_wav_pcm16 behavior); the reference must clip the
        # same way. With the fixture peak kept low, wet=1.0 also stays below 0 dBFS, so any residual clip is reported.
        ref500 = np.clip(_reference_track(x, wet=0.5, ir=self.ir), -1.0, 1.0)
        ref100 = np.clip(_reference_track(x, wet=1.0, ir=self.ir), -1.0, 1.0)
        clip_info = {"base_peak": round(float(np.max(np.abs(x))), 4), "wet100_peak": round(float(np.max(np.abs(y10))), 4),
                     "clipped_samples": int(np.count_nonzero(np.abs(y10) > 0.9995))}
        for name, y, ref in (("wet=0.5", y5, ref500), ("wet=1.0", y10, ref100)):
            corr = _corr(y, ref)
            err = _rms(y - ref) / max(_rms(ref), 1e-9)
            self.assertGreater(corr, 0.999, f"{name} deviates from contract IR recipe: corr={corr:.5f}")
            self.assertLess(err, 0.02, f"{name} reference relative error too high: {err:.4f}")
        # dry=1-wet: in the burst region the wet=0.5 output should be ~0.5*dry (+ 0.5*conv); compare burst RMS drop vs base
        burst = slice(int(0.02 * SR), int(0.30 * SR))
        r0, r5 = _rms(x[burst]), _rms(y5[burst])
        self.assertLess(r5, r0, "wet=0.5 should reduce the dry burst energy (dry=0.5)")
        self.assertGreater(r5, 0.25 * r0, f"wet=0.5 burst energy unexpectedly low: {r5:.4f} vs {r0:.4f}")
        # clamp: wet=1.7 -> 1.0; wet=-0.5 -> 0 (identical to baseline)
        _, p17 = self._export([self._file(self.f_pulse, wet=1.7)], label="v022:wet_clamp17")
        _, pn = self._export([self._file(self.f_pulse, wet=-0.5)], label="v022:wet_clamp_neg")
        self.assertEqual(_pcm_bytes(p17), b100, "wet=1.7 must clamp to 1.0 (bit-identical to wet=1)")
        self.assertEqual(_pcm_bytes(pn), b0, "wet=-0.5 must clamp to 0 (identical to baseline)")
        log5 = "\n".join(j5.get("log") or [])
        self.assertRegex(log5, re.compile(r"干湿度\s*50%"), f"log should show wet=50%: {log5[-300:]}")
        self.evidence["wet"] = {
            "tail_rms": {"base": round(tail0, 6), "wet50": round(tail5, 6), "wet100": round(tail10, 6)},
            "burst_rms": {"base": round(r0, 5), "wet50": round(r5, 5)},
            "corr_vs_reference": {"wet50": round(_corr(y5, ref500), 6), "wet100": round(_corr(y10, ref100), 6)},
            "errors_vs_reference": {"wet50": round(_rms(y5 - ref500) / _rms(ref500), 5), "wet100": round(_rms(y10 - ref100) / _rms(ref100), 5)},
            "clip": clip_info,
            "deterministic": bool(b50 == _pcm_bytes(p5b)),
            "clamp_17_eq_100": _pcm_bytes(p17) == b100, "clamp_neg_eq_base": _pcm_bytes(pn) == b0,
            "elapsed": {"wet50": j5["_elapsed"], "wet100": j10["_elapsed"], "wet50_repeat": j5b["_elapsed"]},
            "log_wet_line": [ln for ln in (j5.get("log") or []) if "干湿度" in ln][:2],
        }
        print(f"\n[evidence] wet: tail rms base={tail0:.2e} wet50={tail5:.2e} wet100={tail10:.2e}; "
              f"corr vs IR reference 50%={_corr(y5, ref500):.5f} 100%={_corr(y10, ref100):.5f}; log={[ln for ln in (j5.get('log') or []) if '干湿度' in ln][:1]}", flush=True)

    # ------------------------------------------------------------------ 04
    def test_04_combined_gain_pan_master_muted_and_reference(self):
        files = [
            self._file(self.f_noise, gain_db=-6.0, pan=-0.6, brightness_db=12.0, wet=0.4, muted=False),
            self._file(self.f_lowhigh, gain_db=0.0, pan=0.0, muted=True),  # muted: skipped entirely
        ]
        j, p = self._export(files, master_gain_db=-3.0, label="v022:combined")
        pcm, sr, ch = _read_pcm(p)
        self.assertEqual((sr, ch), (SR, CH))
        _, pbase = self._export([self._file(self.f_noise)], label="v022:combined_base")
        base = _read_pcm(pbase)[0]
        self.assertEqual(pcm.shape, base.shape, "combined DSP must keep duration/sample count")
        y = _to_float(pcm)
        ref = _reference_track(_to_float(base), gain_db=-6.0, pan=-0.6, brightness_db=12.0, wet=0.4, ir=self.ir)
        ref *= 10.0 ** (-3.0 / 20.0)
        corr = _corr(y, ref)
        err = _rms(y - ref) / max(_rms(ref), 1e-9)
        self.assertGreater(corr, 0.999, f"combined chain deviates from contract reference: corr={corr:.5f}")
        self.assertLess(err, 0.02, f"combined chain relative error too high: {err:.4f}")
        # pan -0.6: equal-power -> right channel attenuated vs left; muted track excluded from log
        l_rms, r_rms = _rms(y[:, 0]), _rms(y[:, 1])
        self.assertGreater(l_rms, r_rms * 1.5, f"pan=-0.6 should strongly favor left: L={l_rms:.4f} R={r_rms:.4f}")
        log_txt = "\n".join(j.get("log") or [])
        self.assertRegex(log_txt, LOG_RE)
        self.assertIn("透亮度 +12.0 dB，干湿度 40%", log_txt)
        self.assertNotIn("v022_lowhigh.wav", log_txt, "muted track must be skipped (no per-track log line)")
        self.evidence["combined"] = {
            "corr_vs_reference": round(corr, 6), "rel_err_vs_reference": round(err, 5),
            "l_rms": round(l_rms, 5), "r_rms": round(r_rms, 5), "duration": j["result"]["duration"],
            "log_lines": [ln for ln in (j.get("log") or []) if "透亮度" in ln][:3], "elapsed": j["_elapsed"],
        }
        print(f"\n[evidence] combined: corr={corr:.6f} rel_err={err:.5f} L/R rms={l_rms:.4f}/{r_rms:.4f} log={[ln for ln in (j.get('log') or []) if '透亮度' in ln][:1]}", flush=True)

    # ------------------------------------------------------------------ 05
    def test_05_invalid_values_readable_errors_and_no_output_left(self):
        before = self._export_paths_snapshot()
        cases = [
            ("brightness_non_numeric", [self._file(self.f_noise, brightness_db="abc")], "brightness_db"),
            ("wet_non_numeric", [self._file(self.f_noise, wet="xyz")], "wet"),
            ("wet_bool", [self._file(self.f_noise, wet=True)], "wet"),
            ("brightness_nan", [self._file(self.f_noise, brightness_db=float("nan"))], "brightness_db"),
            ("brightness_inf", [self._file(self.f_noise, brightness_db=float("inf"))], "brightness_db"),
            ("wet_nan", [self._file(self.f_noise, wet=float("nan"))], "wet"),
        ]
        ev = {}
        for name, files, field in cases:
            job = H.run_task(self.api, "export_mix", {"files": files, "format": "wav"}, timeout=120, label=f"v022:err_{name}", poll=0.2)
            job = self.assertJobError(job, log=False)
            err = str(job.get("error") or "")
            self.assertRegex(err, r"参数无效|必须是|无效", f"{name}: error not readable/Chinese: {err!r}")
            self.assertIn(field, err, f"{name}: error should name the field {field}: {err!r}")
            self.assertTrue(any(k in err for k in ("必须是数字", "必须是有限数字")), f"{name}: unexpected error wording: {err!r}")
            ev[name] = err[:140]
        after = self._export_paths_snapshot()
        self.assertEqual(before, after, f"failed exports must not leave output files: {sorted(after - before)}")
        self.evidence["errors_files"] = ev
        print(f"\n[evidence] invalid-value errors: {json.dumps(ev, ensure_ascii=False)}", flush=True)

    # ------------------------------------------------------------------ 07
    def test_07_short_wet_track_tail_extends_to_mix_duration(self):
        """1.0 s short track wet=1 + 2.0 s long track dry -> export 2.0 s; 1.0-2.0 s contains the short track's
        reverb tail (wet tail truncated to the MIX duration, never extending it)."""
        files = [self._file(self.f_short_wet, wet=1.0, gain_db=0.0), self._file(self.f_noise, gain_db=-6.0)]
        j, p = self._export(files, label="v022:short_wet_long_dry")
        pcm, sr, ch = _read_pcm(p)
        self.assertEqual((sr, ch), (SR, CH))
        self.assertEqual(len(pcm), int(2.0 * SR), f"mix duration must remain 2.0 s (max track length), got {len(pcm) / SR:.3f}s")
        self.assertAlmostEqual(float(j["result"]["duration"]), 2.0, delta=0.01)
        y = _to_float(pcm)
        from backend import media as _media
        long_x = _media.decode_audio(self.f_noise, sr=SR, channels=CH).astype(np.float64) * (10.0 ** (-6.0 / 20.0))
        short_x = _media.decode_audio(self.f_short_wet, sr=SR, channels=CH).astype(np.float64)
        ref_short = np.stack([_fftconv(short_x[:, c:c + 1], self.ir[:, c:c + 1], int(2.0 * SR))[:, 0] for c in range(2)], axis=1)
        residual = y - long_x
        a, b = int(1.05 * SR), int(1.95 * SR)
        tail_ref, tail_res = ref_short[a:b], residual[a:b]
        tail_rms = _rms(tail_res)
        self.assertGreater(tail_rms, 2e-4, f"short track's reverb tail missing in 1.0-2.0 s of the mix: rms={tail_rms:.2e}")
        corr = _corr(tail_res, tail_ref)
        err = _rms(tail_res - tail_ref) / max(_rms(tail_ref), 1e-9)
        self.assertGreater(corr, 0.995, f"short-track tail deviates from IR reference: corr={corr:.5f}")
        self.assertLess(err, 0.03, f"short-track tail reference error too high: {err:.4f}")
        self.evidence["short_wet_tail"] = {"mix_duration": j["result"]["duration"], "len": int(len(pcm)),
                                           "tail_rms": round(tail_rms, 6), "corr_vs_ref": round(corr, 6), "rel_err": round(err, 5),
                                           "elapsed": j["_elapsed"]}
        print(f"\n[evidence] short-wet tail: mix={len(pcm) / SR:.2f}s tail_rms={tail_rms:.4f} corr={corr:.5f} rel_err={err:.4f}", flush=True)

    # ------------------------------------------------------------------ 08
    def test_08_pan_and_level_law_export_matches_backend_formula(self):
        """Export-side pan/level law (lead v0.2.2 P1 裁决): stereo center 0 dB (L=R), mono center -3.01 dB (L=R),
        pan=-0.6 -> L=1.0 / R=0.437 (equal-power _pan_gains), gain/master unchanged. Frontend preview was changed to the
        same law (splitter/GainL/GainR, mono x0.7071) and verified by frontend/devmgr OfflineAudioContext probes; here the
        actual exported WAV is measured."""
        from backend import media as _media
        ev = {}
        st_x = _media.decode_audio(self.f_noise, sr=SR, channels=CH).astype(np.float64)
        st_rms = _rms(st_x)
        mono_dec = _media.decode_audio(self.f_mono, sr=SR, channels=CH).astype(np.float64)
        mono_rms = _rms(mono_dec)
        mono_src_rms = _rms(_media.decode_audio(self.f_mono, sr=SR, channels=1).astype(np.float64))
        _, p_st = self._export([self._file(self.f_noise)], label="v022:law_stereo_center")
        y_st = _to_float(_read_pcm(p_st)[0])
        l_db = _db(_rms(y_st[:, 0]), _rms(st_x[:, 0])); r_db = _db(_rms(y_st[:, 1]), _rms(st_x[:, 1]))
        bal_in = _db(_rms(st_x[:, 0]), _rms(st_x[:, 1]))
        bal = _db(_rms(y_st[:, 0]), _rms(y_st[:, 1]))
        # per-channel gain 0 dB and L/R balance preserved (fixture L/R input levels differ by design: record both)
        self.assertLess(abs(l_db), 0.1); self.assertLess(abs(r_db), 0.1); self.assertLess(abs(bal - bal_in), 0.05)
        ev["stereo_center"] = {"L_db": round(l_db, 2), "R_db": round(r_db, 2), "L/R_db": round(bal, 2), "input_L/R_db": round(bal_in, 2)}
        _, p_mc = self._export([self._file(self.f_mono)], label="v022:law_mono_center")
        y_mc = _to_float(_read_pcm(p_mc)[0])
        mc_db = _db(_rms(y_mc), mono_src_rms)
        mbal = _db(_rms(y_mc[:, 0]), _rms(y_mc[:, 1]))
        upmix_db = _db(mono_rms, mono_src_rms)
        ev["mono_center"] = {"vs_mono_source_db": round(mc_db, 2), "upmix_db": round(upmix_db, 2), "L/R_db": round(mbal, 2)}
        self.assertAlmostEqual(mc_db, upmix_db, delta=0.15, msg="mono center must follow the decoded-upmix level")
        self.assertLess(abs(mbal), 0.05, "mono center must be balanced L=R")
        self.assertAlmostEqual(mc_db, -3.01, delta=0.6, msg=f"mono center should be ~-3.01 dB vs mono source (got {mc_db:.2f} dB)")
        gl, gr = _pan_gains(-0.6)
        _, p_pan = self._export([self._file(self.f_noise, pan=-0.6)], label="v022:law_pan_m06")
        y_pan = _to_float(_read_pcm(p_pan)[0])
        pl_db = _db(_rms(y_pan[:, 0]), _rms(st_x[:, 0])); pr_db = _db(_rms(y_pan[:, 1]), _rms(st_x[:, 1]))
        exp_l, exp_r = _db(gl), _db(gr)
        self.assertAlmostEqual(pl_db, exp_l, delta=0.3, msg=f"pan=-0.6 L gain {pl_db:.2f} dB != expected {exp_l:.2f} dB")
        self.assertAlmostEqual(pr_db, exp_r, delta=0.3, msg=f"pan=-0.6 R gain {pr_db:.2f} dB != expected {exp_r:.2f} dB")
        ev["pan_m06"] = {"L_db": round(pl_db, 2), "R_db": round(pr_db, 2), "expected": [round(exp_l, 2), round(exp_r, 2)], "gl_gr": [round(gl, 4), round(gr, 4)]}
        _, p_gm = self._export([self._file(self.f_noise, gain_db=-6.0)], master_gain_db=-3.0, label="v022:law_gain_master")
        y_gm = _to_float(_read_pcm(p_gm)[0])
        gm_db = _db(_rms(y_gm), st_rms)
        self.assertAlmostEqual(gm_db, -9.0, delta=0.25, msg=f"gain -6 + master -3 should be -9.0 dB, got {gm_db:.2f} dB")
        ev["gain_master_db"] = round(gm_db, 2)
        self.evidence["pan_level_law"] = ev
        print(f"\n[evidence] pan/level law: {json.dumps(ev, ensure_ascii=False)}", flush=True)

    # ------------------------------------------------------------------ 06
    def test_06_tracks_mode_real_project_default_identical_and_new_fields(self):
        clips = H.ensure_clips()
        clip = H.copy_into_workspace(clips["short_15"], "uploads", "v022_vocal_15s.mp3")
        imp = H.run_task(self.api, "import", {"paths": [str(clip)]}, timeout=180, label="v022:import")
        assert imp["status"] == "done", H.job_brief(imp)
        pid = imp["result"]["project_ids"][0]
        pdir = config.PROJECTS_DIR / pid
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS}, timeout=600, label="v022:separate_15s", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        proj = next(p for p in self.api.get_state()["projects"] if p["id"] == pid)
        stems = {s["kind"]: s for s in proj["stems"]}
        voc, instr = stems["vocals"], stems["instrumental"]
        base_tracks = [
            {"stem_id": instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
            {"stem_id": voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
        ]
        # (a) default vs explicit 0 vs null -> bit-identical; legacy output kept in project exports
        jd, pd = self._export(tracks=base_tracks, project_id=pid, label="v022:tr_default")
        jz, pz = self._export(tracks=[dict(base_tracks[0], brightness_db=0, wet=0), dict(base_tracks[1], brightness_db=0, wet=0)],
                              project_id=pid, label="v022:tr_zero")
        jn, pn = self._export(tracks=[dict(base_tracks[0], brightness_db=None, wet=None), dict(base_tracks[1], brightness_db=None, wet=None)],
                              project_id=pid, label="v022:tr_null")
        self.assertEqual(_pcm_bytes(pd), _pcm_bytes(pz), "tracks mode: omitted vs explicit 0 must be bit-identical")
        self.assertEqual(_pcm_bytes(pd), _pcm_bytes(pn), "tracks mode: null behaves like 0")
        res_d = jd["result"]
        self.assertTrue(str(res_d["rel"]).startswith("exports/"), f"tracks rel should be project-relative exports/...: {res_d}")
        self.assertEqual(Path(res_d["path"]).resolve(), (pdir / res_d["rel"]).resolve())
        dur0 = float(res_d["duration"])
        info0 = H.ffprobe(pd)
        # (b) new fields on tracks: vocals brightness +12 & wet 0.5; instrumental untouched
        tracks_new = [
            {"stem_id": instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
            {"stem_id": voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False, "brightness_db": 12.0, "wet": 0.5},
        ]
        jn2, pn2 = self._export(tracks=tracks_new, project_id=pid, label="v022:tr_newfields")
        res_n = jn2["result"]
        info1 = H.ffprobe(pn2)
        self.assertEqual(set(res_n.keys()), {"rel", "path", "duration"}, f"export_mix result structure changed: {sorted(res_n.keys())}")
        self.assertEqual(info1.get("sample_rate"), 44100)
        self.assertEqual(info1.get("channels"), info0.get("channels"))
        self.assertAlmostEqual(float(res_n["duration"]), dur0, delta=0.01, msg="tracks mode new fields must not change duration")
        pcm_d, _, _ = _read_pcm(pd)
        pcm_n, _, _ = _read_pcm(pn2)
        self.assertEqual(pcm_d.shape, pcm_n.shape, "tracks mode: sample count changed by brightness/wet")
        y_d, y_n = _to_float(pcm_d), _to_float(pcm_n)
        hf_ratio = _db(_band_energy(y_n, 4000, 12000), _band_energy(y_d, 4000, 12000))
        self.assertGreater(hf_ratio, 1.5, f"tracks mode: +12 dB shelf should raise 4-12 kHz band energy: {hf_ratio:+.2f} dB")
        log_txt = "\n".join(jn2.get("log") or [])
        self.assertRegex(log_txt, LOG_RE)
        self.assertIn("透亮度 +12.0 dB，干湿度 50%", log_txt)
        self.assertIn("透亮度 +0.0 dB，干湿度 0%", log_txt)  # untouched instrumental track still logged
        self.evidence["tracks"] = {
            "project": pid, "default_len": int(len(pcm_d)), "duration": dur0, "sr": info0.get("sample_rate"),
            "default_bit_identical": bool(_pcm_bytes(pd) == _pcm_bytes(pz) == _pcm_bytes(pn)),
            "newfields_hf_band_db": round(hf_ratio, 2), "newfields_duration": res_n["duration"],
            "elapsed": {"default": jd["_elapsed"], "newfields": jn2["_elapsed"], "wet15s": jn2["_elapsed"]},
            "log_lines": [ln for ln in (jn2.get("log") or []) if "透亮度" in ln][:4],
        }
        print(f"\n[evidence] tracks mode: default bit-identical={_pcm_bytes(pd) == _pcm_bytes(pz)}; new fields: HF band {hf_ratio:+.2f} dB, "
              f"duration {dur0}->{res_n['duration']}s, elapsed default={jd['_elapsed']}s new={jn2['_elapsed']}s", flush=True)
        # (c) tracks mode invalid value -> readable Chinese error (names track + field)
        bad_tracks = [dict(base_tracks[0]), dict(base_tracks[1], brightness_db="abc")]
        job_bad = H.run_task(self.api, "export_mix", {"project_id": pid, "tracks": bad_tracks, "format": "wav"}, timeout=120, label="v022:tr_bad")
        job_bad = self.assertJobError(job_bad, log=False)
        err = str(job_bad.get("error") or "")
        self.assertRegex(err, r"参数无效.*brightness_db|brightness_db.*参数无效|参数无效", f"tracks mode invalid error not readable: {err!r}")
        self.assertIn("brightness_db", err)
        self.evidence["tracks_error"] = err[:160]


if __name__ == "__main__":
    unittest.main(verbosity=2)
