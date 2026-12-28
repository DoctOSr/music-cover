"""v0.2.3 advanced 3-band per-track EQ tests (CONTRACT_V2 §9.3) — QA independent verification.

Contract: export_mix tracks[]/files[] items accept optional
  eq_low_db  : low-shelf  120 Hz  (S=1 / Q=0.7071), clamp [-12, 12], default 0, step 0.5
  eq_mid_db  : peaking   1000 Hz  Q=1.0,             clamp [-12, 12], default 0, step 0.5
  eq_high_db : high-shelf 8000 Hz (S=1 / Q=0.7071), clamp [-12, 12], default 0, step 0.5
DSP order: EQ low -> EQ mid -> EQ high -> brightness (3200 high-shelf) -> gain -> equal-power pan -> dry/wet -> sum -> master.
Defaults (omitted / None / 0) must be bit-identical to the legacy output; non-zero EQ appends a log substring
`EQ 低 ±x.x/中 ±x.x/高 ±x.x dB` (while keeping `透亮度 ±x.x dB，干湿度 n%`); invalid values => readable Chinese error.

Independent reference: RBJ cookbook biquad coefficients + direct-form time-domain application, implemented here
(does NOT import backend DSP helpers), plus the test_v022_dsp independent reference for brightness/pan/wet.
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
LOG_BW_RE = re.compile(r"透亮度\s*[+-]\d+(?:\.\d+)?\s*dB，干湿度\s*\d+%")
LOG_EQ_RE = re.compile(r"EQ\s*低\s*([+-]?\d+(?:\.\d+)?)\s*/\s*中\s*([+-]?\d+(?:\.\d+)?)\s*/\s*高\s*([+-]?\d+(?:\.\d+)?)\s*dB")


# --------------------------------------------------------------------------- independent RBJ reference
def _rbj_peaking(gain_db: float, fc: float, q: float = 1.0, sr: int = SR):
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    alpha = math.sin(w0) / (2.0 * q)
    c = math.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * c
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * c
    a2 = 1.0 - alpha / A
    return [b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0]


def _rbj_shelf(gain_db: float, fc: float, high: bool, s: float = 1.0, sr: int = SR):
    """RBJ low/high shelf (S = shelf slope; S=1 <=> Q=0.7071)."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / sr
    c = math.cos(w0)
    sw = math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / s - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(A) * alpha
    if high:
        b0 = A * ((A + 1.0) + (A - 1.0) * c + sq)
        b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * c)
        b2 = A * ((A + 1.0) + (A - 1.0) * c - sq)
        a0 = (A + 1.0) - (A - 1.0) * c + sq
        a1 = 2.0 * ((A - 1.0) - (A + 1.0) * c)
        a2 = (A + 1.0) - (A - 1.0) * c - sq
    else:
        b0 = A * ((A + 1.0) - (A - 1.0) * c + sq)
        b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * c)
        b2 = A * ((A + 1.0) - (A - 1.0) * c - sq)
        a0 = (A + 1.0) + (A - 1.0) * c + sq
        a1 = -2.0 * ((A - 1.0) + (A + 1.0) * c)
        a2 = (A + 1.0) + (A - 1.0) * c - sq
    return [b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0]


def _biquad_df1(x: np.ndarray, b: list[float], a: list[float]) -> np.ndarray:
    """Direct-form-I biquad applied along axis 0 to mono [n] or stereo [n, 2] float64."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    n, ch = x.shape
    y = np.empty_like(x)
    b0, b1, b2 = b
    a1, a2 = a[1], a[2]
    for c in range(ch):
        xc = x[:, c]
        yc = y[:, c]
        x1 = x2 = y1 = y2 = 0.0
        for i in range(n):
            xi = float(xc[i])
            yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1 = x1, xi
            y2, y1 = y1, yi
            yc[i] = yi
    return y[:, 0] if ch == 1 and np.asarray(x).ndim == 2 and y.shape[1] == 1 and x.shape[1] == 1 and False else y


def _eq_filter(x: np.ndarray, low_db: float = 0.0, mid_db: float = 0.0, high_db: float = 0.0) -> np.ndarray:
    """Independent EQ chain: low-shelf 120 -> peaking 1000 Q1 -> high-shelf 8000 (float64, stereo)."""
    y = np.asarray(x, dtype=np.float64)
    if low_db:
        y = _biquad_df1(y, *_rbj_shelf(low_db, 120.0, high=False))
    if mid_db:
        y = _biquad_df1(y, *_rbj_peaking(mid_db, 1000.0, q=1.0))
    if high_db:
        y = _biquad_df1(y, *_rbj_shelf(high_db, 8000.0, high=True))
    return y


def _brightness_ref(x: np.ndarray, gain_db: float, fc: float = 3200.0) -> np.ndarray:
    if not gain_db:
        return np.asarray(x, dtype=np.float64)
    return _biquad_df1(x, *_rbj_shelf(gain_db, fc, high=True))


def _pan_gains(pan: float) -> tuple[float, float]:
    pan = max(-1.0, min(1.0, float(pan)))
    theta = (pan + 1.0) * math.pi / 4.0
    root2 = math.sqrt(2.0)
    return min(1.0, root2 * math.cos(theta)), min(1.0, root2 * math.sin(theta))


def _make_ir(sr: int = SR, length_s: float = 1.2, predelay_s: float = 0.02) -> np.ndarray:
    """Contract §8.2 reverb IR (xorshift32 L/R seeds 0x4D435631/0x4D435632), identical to test_v022_dsp."""
    n = int(round(length_s * sr))
    pre = int(round(predelay_s * sr))
    fade = int(round(0.005 * sr))
    out = np.zeros((n, 2), dtype=np.float64)
    for ch, seed in enumerate((0x4D435631, 0x4D435632)):
        state = seed & 0xFFFFFFFF
        buf = np.empty(n, dtype=np.float64)
        for k in range(n):
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= state >> 17
            state ^= (state << 5) & 0xFFFFFFFF
            u = (state & 0xFFFFFFFF) / 4294967296.0
            buf[k] = u * 2.0 - 1.0
        h = np.zeros(n, dtype=np.float64)
        for k in range(n - pre):
            h[k + pre] = buf[k] * math.exp(-6.9078 * k / (n - pre))
        for k in range(fade):
            h[k] *= k / fade
        y = np.empty(n, dtype=np.float64)
        acc = 0.0
        for k in range(n):
            acc += 0.5 * (h[k] - acc)
            y[k] = acc
        e = float(np.sum(y * y))
        if e > 0:
            y /= math.sqrt(e)
        out[:, ch] = y
    return out


def _fftconv(x: np.ndarray, ir: np.ndarray, n_out: int) -> np.ndarray:
    n = x.shape[0]
    m = ir.shape[0]
    N = 1 << int(math.ceil(math.log2(max(2, n + m - 1))))
    out = np.empty((n_out, x.shape[1]), dtype=np.float64)
    for c in range(x.shape[1]):
        y = np.fft.irfft(np.fft.rfft(x[:, c], N) * np.fft.rfft(ir[:, c], N), N)[:n_out]
        out[:, c] = y
    return out


def _reference_track(x: np.ndarray, *, eq_low_db: float = 0.0, eq_mid_db: float = 0.0, eq_high_db: float = 0.0,
                     brightness_db: float = 0.0, gain_db: float = 0.0, pan: float = 0.0, wet: float = 0.0,
                     ir: np.ndarray | None = None) -> np.ndarray:
    """Full per-track reference chain in contract order (float64)."""
    y = _eq_filter(np.asarray(x, dtype=np.float64), eq_low_db, eq_mid_db, eq_high_db)
    y = _brightness_ref(y, brightness_db, 3200.0)
    gain = 10.0 ** (gain_db / 20.0)
    gl, gr = _pan_gains(pan)
    y = y * np.array([gain * gl, gain * gr], dtype=np.float64)
    if wet > 0.0:
        if ir is None:
            ir = _make_ir()
        w = _fftconv(y, ir, y.shape[0])
        y = (1.0 - wet) * y + wet * w
    return y


# --------------------------------------------------------------------------- helpers
def _read_pcm(path: Path) -> tuple[np.ndarray, int, int]:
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
    return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2))) if np.size(x) else 0.0


def _db(x: float, ref: float = 1.0) -> float:
    return 20.0 * math.log10(max(x, 1e-12) / max(ref, 1e-12))


def _band_energy(sig: np.ndarray, lo: float, hi: float, sr: int = SR) -> float:
    x = np.asarray(sig, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = len(x)
    X = np.fft.rfft(x * np.hanning(n))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    m = (f >= lo) & (f < hi)
    return float(np.mean(np.abs(X[m]) ** 2)) if np.any(m) else 0.0


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64).ravel()
    b = np.asarray(b, dtype=np.float64).ravel()
    d = math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b)))
    return float(np.sum(a * b) / d) if d > 0 else 0.0


def _band_db_delta(a: np.ndarray, b: np.ndarray, lo: float, hi: float, sr: int = SR) -> float:
    """Power-band ratio a/b in dB (10*log10 of mean-power ratio; _band_energy returns power)."""
    ea, eb = _band_energy(a, lo, hi, sr), _band_energy(b, lo, hi, sr)
    return 10.0 * math.log10(max(ea, 1e-18) / max(eb, 1e-18))


def _tone(freq: float, seconds: float = 2.0, amp: float = 0.35, sr: int = SR) -> np.ndarray:
    t = np.arange(int(seconds * sr)) / sr
    mono = (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return np.stack([mono, mono], axis=1)


class V023EqTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}
        cls.ir = _make_ir()
        up = H.WORKSPACE / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        # fixtures: 3 steady tones (80 Hz / 1 kHz / 12 kHz) + broadband noise, stereo 2 s
        cls.f_low = up / "v023_tone_80.wav"
        sf.write(str(cls.f_low), _tone(80.0), SR, subtype="PCM_16")
        cls.f_mid = up / "v023_tone_1000.wav"
        sf.write(str(cls.f_mid), _tone(1000.0), SR, subtype="PCM_16")
        cls.f_high = up / "v023_tone_12000.wav"
        sf.write(str(cls.f_high), _tone(12000.0), SR, subtype="PCM_16")
        rng = np.random.default_rng(20261229)
        noise = np.stack([0.26 * rng.standard_normal(int(2.0 * SR)), 0.23 * rng.standard_normal(int(2.0 * SR))], axis=1).astype(np.float32)
        cls.f_noise = up / "v023_noise.wav"
        sf.write(str(cls.f_noise), noise, SR, subtype="PCM_16")
        cls.exports_dir = H.WORKSPACE / "exports"
        print(f"\n[setup] v023 eq fixtures in {up}", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v023_eq_evidence.json", self.evidence)

    def _export(self, files=None, tracks=None, *, project_id=None, master_gain_db=0.0, fmt="wav",
                label="v023:export", expect_error=False, timeout=240):
        params: dict = {"format": fmt, "master_gain_db": master_gain_db}
        if tracks is not None:
            params["project_id"] = project_id
            params["tracks"] = tracks
        else:
            params["files"] = files
        job = H.run_task(self.api, "export_mix", params, timeout=timeout, label=label, poll=0.2)
        if expect_error:
            return job, None
        self.assertJobDone(job, label=label)
        res = job["result"]
        for k in ("rel", "path", "duration"):
            self.assertIn(k, res, f"export_mix result missing {k}: {res}")
        p = Path(res["path"])
        self.assertTrue(p.is_file(), f"exported file missing: {p}")
        return job, p

    def _file(self, path: Path, **kw) -> dict:
        d = {"path": str(path), "gain_db": 0.0, "pan": 0.0, "muted": False}
        d.update(kw)
        return d

    def _snapshot(self) -> set[str]:
        return {p.name for p in self.exports_dir.glob("mix_*")} if self.exports_dir.is_dir() else set()

    # ------------------------------------------------------------------ 01 default / zero / null bit-identical
    def test_01_defaults_bit_identical_to_legacy(self):
        f = self.f_noise
        j0, p0 = self._export([self._file(f)], label="v023:eq_default")
        j1, p1 = self._export([self._file(f, eq_low_db=0, eq_mid_db=0, eq_high_db=0)], label="v023:eq_zero")
        j2, p2 = self._export([self._file(f, eq_low_db=None, eq_mid_db=None, eq_high_db=None)], label="v023:eq_null")
        j3, p3 = self._export([self._file(f)], label="v023:eq_repeat")
        b0, b1, b2, b3 = _pcm_bytes(p0), _pcm_bytes(p1), _pcm_bytes(p2), _pcm_bytes(p3)
        self.assertEqual(b0, b1, "omitted EQ vs explicit 0 EQ must be bit-identical (legacy path preserved)")
        self.assertEqual(b0, b2, "null EQ must behave like omitted/0")
        self.assertEqual(b0, b3, "default export must be deterministic")
        for j in (j0, j1, j2):
            log = "\n".join(j.get("log") or [])
            self.assertNotRegex(log, LOG_EQ_RE, f"all-zero/default EQ must not append an EQ log line: {log[-300:]}")
            self.assertRegex(log, LOG_BW_RE, f"brightness/wet log substring must be preserved: {log[-300:]}")
        self.evidence["defaults"] = {"bit_identical": True, "bytes": len(b0)}
        print(f"\n[evidence] default/zero/null EQ bit-identical ({len(b0)} PCM bytes), no EQ log line", flush=True)

    # ------------------------------------------------------------------ 02 per-band frequency response
    def test_02_band_response_each_band_plus_reference(self):
        ev = {}
        # 3-tone fixture (80 Hz + 1 kHz + 12 kHz) isolates each EQ band while the other two are observed
        t = np.arange(int(2.0 * SR)) / SR
        mix = (0.16 * np.sin(2 * np.pi * 80 * t) + 0.16 * np.sin(2 * np.pi * 1000 * t) + 0.16 * np.sin(2 * np.pi * 12000 * t)).astype(np.float32)
        fmix = H.WORKSPACE / "uploads" / "v023_multitone.wav"
        sf.write(str(fmix), np.stack([mix, mix], axis=1), SR, subtype="PCM_16")
        xin = _to_float(_read_pcm(fmix)[0])
        j0, p0 = self._export([self._file(fmix)], label="v023:eq_mt_flat")
        y0 = _to_float(_read_pcm(p0)[0])
        sl = slice(int(0.35 * SR), None)
        bands = {"low": (60.0, 110.0), "mid": (900.0, 1100.0), "high": (11000.0, 13000.0)}
        cases = [
            ("low", dict(eq_low_db=12), 80.0),
            ("mid", dict(eq_mid_db=12), 1000.0),
            ("high", dict(eq_high_db=12), 12000.0),
        ]
        for name, kw, target_hz in cases:
            j1, p1 = self._export([self._file(fmix, **kw)], label=f"v023:eq_{name}_plus12")
            y1 = _to_float(_read_pcm(p1)[0])
            deltas = {bn: _band_db_delta(y1[sl], y0[sl], lo, hi) for bn, (lo, hi) in bands.items()}
            ref = _reference_track(xin, **{k: float(v) for k, v in kw.items()})
            ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
            corr = _corr(y1, ref_pcm)
            target = deltas[name]
            others = {k: v for k, v in deltas.items() if k != name}
            ev[name] = {"deltas_db": {k: round(v, 3) for k, v in deltas.items()}, "corr": round(corr, 6), "target_hz": target_hz}
            self.assertGreaterEqual(target, 8.0, f"{name} +12 dB should boost its band strongly: {deltas} (target {target_hz:.0f} Hz)")
            self.assertGreater(corr, 0.999, f"{name} EQ output should match independent RBJ reference (corr={corr:.6f})")
            for ob, ov in others.items():
                self.assertLess(abs(ov), 0.8, f"{name} +12 dB must not disturb {ob} band: {ov:+.2f} dB (deltas={deltas})")
            print(f"[evidence] {name} +12: target {target_hz:.0f} Hz delta={target:+.2f} dB, others={ {k: round(v, 2) for k, v in others.items()} }, corr={corr:.6f}", flush=True)
        self.evidence["bands"] = ev

    # ------------------------------------------------------------------ 03 signed bands + combined chain reference
    def test_03_signed_bands_and_combined_chain_reference(self):
        f = self.f_noise
        xin = _to_float(_read_pcm(f)[0])
        # low -6, mid +6, high +9 -> reference chain; also compare target-band direction
        kw = dict(eq_low_db=-6.0, eq_mid_db=6.0, eq_high_db=9.0)
        j0, p0 = self._export([self._file(f)], label="v023:eq_flat")
        j1, p1 = self._export([self._file(f, **kw)], label="v023:eq_signed")
        y1 = _to_float(_read_pcm(p1)[0])
        ref = _reference_track(xin, **kw)
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr = _corr(y1, ref_pcm)
        rel = float(np.linalg.norm(y1 - ref_pcm) / max(1e-12, np.linalg.norm(ref_pcm)))
        self.assertGreater(corr, 0.999, f"signed EQ chain should match RBJ reference: corr={corr:.6f}")
        self.assertLess(rel, 0.02, f"signed EQ chain relative error too large: {rel:.4f}")
        # band directions on a multi-tone mix: 80 Hz / 1 kHz / 12 kHz components with distinct amplitudes
        t = np.arange(int(2.0 * SR)) / SR
        mix = (0.16 * np.sin(2 * np.pi * 80 * t) + 0.16 * np.sin(2 * np.pi * 1000 * t) + 0.16 * np.sin(2 * np.pi * 12000 * t)).astype(np.float32)
        fmix = H.WORKSPACE / "uploads" / "v023_multitone.wav"
        sf.write(str(fmix), np.stack([mix, mix], axis=1), SR, subtype="PCM_16")
        jf, pf = self._export([self._file(fmix)], label="v023:eq_multitone_flat")
        jm, pm = self._export([self._file(fmix, **kw)], label="v023:eq_multitone_signed")
        yf = _to_float(_read_pcm(pf)[0])
        ym = _to_float(_read_pcm(pm)[0])
        sl = slice(int(0.35 * SR), None)
        d_low = _band_db_delta(ym[sl], yf[sl], 60, 110)
        d_mid = _band_db_delta(ym[sl], yf[sl], 900, 1100)
        d_high = _band_db_delta(ym[sl], yf[sl], 11000, 13000)
        self.assertLess(d_low, -3.5, f"80 Hz should drop with low=-6 dB: {d_low:.2f}")
        self.assertGreater(d_mid, 3.5, f"1 kHz should rise with mid=+6 dB: {d_mid:.2f}")
        self.assertGreater(d_high, 5.5, f"12 kHz should rise with high=+9 dB: {d_high:.2f}")
        # duration unchanged
        self.assertEqual(len(y1), len(xin), "EQ must not change sample count / duration")
        self.evidence["signed"] = {"corr": round(corr, 6), "rel_err": round(rel, 5), "d_low": round(d_low, 2), "d_mid": round(d_mid, 2), "d_high": round(d_high, 2)}
        print(f"[evidence] signed chain corr={corr:.6f} rel={rel:.4f}; multitones d_low={d_low:+.2f} d_mid={d_mid:+.2f} d_high={d_high:+.2f} dB", flush=True)

    # ------------------------------------------------------------------ 04 full chain with brightness/wet/gain/pan
    def test_04_combined_with_brightness_wet_gain_pan(self):
        f = self.f_noise
        xin = _to_float(_read_pcm(f)[0])
        kw = dict(eq_low_db=-1.0, eq_mid_db=-2.0, eq_high_db=3.0, brightness_db=1.5, wet=0.12, gain_db=-2.0, pan=-0.4)
        j, p = self._export([self._file(f, **kw)], master_gain_db=-1.0, label="v023:eq_full_chain")
        y = _to_float(_read_pcm(p)[0])
        ref = _reference_track(xin, eq_low_db=-1.0, eq_mid_db=-2.0, eq_high_db=3.0, brightness_db=1.5, wet=0.12, gain_db=-2.0, pan=-0.4, ir=self.ir)
        ref *= 10.0 ** (-1.0 / 20.0)
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr = _corr(y, ref_pcm)
        rel = float(np.linalg.norm(y - ref_pcm) / max(1e-12, np.linalg.norm(ref_pcm)))
        self.assertGreater(corr, 0.999, f"combined chain (EQ+preset+brightness+wet+gain+pan+master) corr={corr:.6f}")
        self.assertLess(rel, 0.025, f"combined chain rel_err too large: {rel:.4f}")
        log = "\n".join(j.get("log") or [])
        m = LOG_EQ_RE.search(log)
        self.assertIsNotNone(m, f"non-zero EQ must log `EQ 低/中/高 […] dB`: {log[-400:]}")
        self.assertAlmostEqual(float(m.group(1)), -1.0, delta=0.06)
        self.assertAlmostEqual(float(m.group(2)), -2.0, delta=0.06)
        self.assertAlmostEqual(float(m.group(3)), 3.0, delta=0.06)
        self.assertRegex(log, r"透亮度\s*\+1\.5\s*dB，干湿度\s*12%", f"brightness/wet log must be preserved: {log[-400:]}")
        self.evidence["combined"] = {"corr": round(corr, 6), "rel_err": round(rel, 5), "eq_log": m.group(0)}
        print(f"[evidence] combined chain corr={corr:.6f} rel={rel:.5f}; eq_log={m.group(0)!r}", flush=True)

    # ------------------------------------------------------------------ 05 clamping + errors
    def test_05_clamp_and_invalid_values(self):
        f = self.f_noise
        j12, p12 = self._export([self._file(f, eq_low_db=12, eq_mid_db=12, eq_high_db=12)], label="v023:eq_clamp_hi")
        j99, p99 = self._export([self._file(f, eq_low_db=99, eq_mid_db=99, eq_high_db=99)], label="v023:eq_clamp_over")
        jm12, pm12 = self._export([self._file(f, eq_low_db=-12, eq_mid_db=-12, eq_high_db=-12)], label="v023:eq_clamp_lo")
        jm99, pm99 = self._export([self._file(f, eq_low_db=-99, eq_mid_db=-99, eq_high_db=-99)], label="v023:eq_clamp_under")
        self.assertEqual(_pcm_bytes(p12), _pcm_bytes(p99), "EQ +99 must clamp to +12 (bit-identical)")
        self.assertEqual(_pcm_bytes(pm12), _pcm_bytes(pm99), "EQ -99 must clamp to -12 (bit-identical)")
        cases = [
            {"eq_low_db": "abc"}, {"eq_mid_db": "xyz"}, {"eq_high_db": True}, {"eq_low_db": float("nan")},
            {"eq_mid_db": float("inf")}, {"eq_high_db": float("-inf")}, {"eq_low_db": [1]},
        ]
        for i, bad in enumerate(cases):
            before = self._snapshot()
            # NaN/Inf must survive JSON serialisation into the bridge call: pass via json round-trip through API params
            params = {"format": "wav", "files": [self._file(f, **bad)]}
            job = H.run_task(self.api, "export_mix", params, timeout=120, label=f"v023:eq_bad_{i}", poll=0.15)
            self.assertEqual(job.get("status"), "error", f"invalid EQ {bad!r} must fail: {H.job_brief(job)}")
            err = str(job.get("error") or "")
            self.assertTrue(any(k in err for k in ("参数无效", "必须是数字", "有限", "无效")), f"error should be readable Chinese: {err!r}")
            after = self._snapshot()
            self.assertEqual(before, after, f"failed export must not leave output files: {after - before}")
        self.evidence["clamp_errors"] = {"clamp_ok": True, "bad_cases": len(cases)}
        print(f"\n[evidence] clamp +12/-12 bit-identical; {len(cases)} invalid EQ cases rejected with Chinese errors and no residue", flush=True)

    # ------------------------------------------------------------------ 06 preset on real 15 s project + tracks vs files same SHA
    def test_06_preset_tracks_vs_files_same_sha(self):
        clips = H.ensure_clips()
        clip = H.copy_into_workspace(clips["short_15"], "uploads", "v023_vocal_15s.mp3")
        imp = H.run_task(self.api, "import", {"paths": [str(clip)]}, timeout=180, label="v023:eq_import")
        self.assertEqual(imp["status"], "done", H.job_brief(imp))
        pid = imp["result"]["project_ids"][0]
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS}, timeout=600, label="v023:eq_separate", poll=0.4)
        self.assertEqual(sep["status"], "done", H.job_brief(sep))
        proj = next(p for p in self.api.get_state()["projects"] if p["id"] == pid)
        stems = {s["kind"]: s for s in proj["stems"]}
        voc, instr = stems["vocals"], stems["instrumental"]
        pdir = config.PROJECTS_DIR / pid
        # preset "清晰去闷": low -1.0 / mid -2.0 / high +3.0 / brightness +1.5 / wet 12%
        preset = dict(eq_low_db=-1.0, eq_mid_db=-2.0, eq_high_db=3.0, brightness_db=1.5, wet=0.12)
        tracks = [{"stem_id": instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
                  {"stem_id": voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False, **preset}]
        jt, pt = self._export(tracks=tracks, project_id=pid, label="v023:eq_preset_tracks")
        # same audio via files mode: instrument WAV + vocal WAV directly from the project dir
        def _wav(stem):
            for k in ("wav", "path", "file"):
                if stem.get(k):
                    return Path(stem[k])
            if stem.get("rel"):
                return pdir / stem["rel"]
            raise AssertionError(f"no wav/path/rel in stem: {stem}")
        vi, vv = _wav(instr), _wav(voc)
        files = [self._file(vi), self._file(vv, **preset)]
        jf, pf = self._export(files=files, label="v023:eq_preset_files")
        self.assertEqual(_pcm_bytes(pt), _pcm_bytes(pf), "tracks-mode and files-mode export of the same audio+params must be bit-identical")
        res = jt["result"]
        info_t, info_f = H.ffprobe(pt), H.ffprobe(pf)
        self.assertEqual((info_t.get("sample_rate"), info_t.get("channels")), (44100, 2))
        self.assertEqual(info_t.get("sample_rate"), info_f.get("sample_rate"))
        self.assertAlmostEqual(float(res["duration"]), float(info_t.get("duration") or 0), delta=0.05)
        self.assertAlmostEqual(float(res["duration"]), 15.0, delta=0.6)
        # default tracks (no EQ) for A/B band comparison
        base_tracks = [{"stem_id": instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
                       {"stem_id": voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}]
        jd, pd = self._export(tracks=base_tracks, project_id=pid, label="v023:eq_preset_base")
        # band A/B on the vocal stem alone (avoids instrumental diluting the low band), via files mode
        jvf, pvf = self._export(files=[self._file(vv)], label="v023:eq_vocal_flat")
        jvp, pvp = self._export(files=[self._file(vv, **preset)], label="v023:eq_vocal_preset")
        yb = _core_mono(pvf)
        yp = _core_mono(pvp)
        sl = slice(int(0.3 * SR), None)
        d_low = _band_db_delta(yp[sl], yb[sl], 60, 110)
        d_mid = _band_db_delta(yp[sl], yb[sl], 900, 1100)
        d_hi = _band_db_delta(yp[sl], yb[sl], 10000, 14000)
        self.assertLess(d_low, -0.35, f"preset low -1.0 dB should reduce 60-110 Hz (vocal-only): {d_low:+.2f}")
        self.assertLess(d_mid, -0.9, f"preset mid -2.0 dB should reduce ~1 kHz: {d_mid:+.2f}")
        self.assertGreater(d_hi, 1.5, f"preset high +3.0 dB + brightness +1.5 dB should lift 10-14 kHz: {d_hi:+.2f}")
        log = "\n".join(jt.get("log") or [])
        m = LOG_EQ_RE.search(log)
        self.assertIsNotNone(m, f"preset export must log EQ line: {log[-400:]}")
        self.assertAlmostEqual(float(m.group(1)), -1.0, delta=0.06)
        self.assertAlmostEqual(float(m.group(2)), -2.0, delta=0.06)
        self.assertAlmostEqual(float(m.group(3)), 3.0, delta=0.06)
        self.assertRegex(log, r"透亮度\s*\+1\.5\s*dB，干湿度\s*12%")
        self.evidence["project_preset"] = {"pid": pid, "duration": res["duration"], "tracks_equals_files": True,
                                           "d_low": round(d_low, 2), "d_mid": round(d_mid, 2), "d_high": round(d_hi, 2)}
        print(f"\n[evidence] preset on 15 s project: tracks==files SHA/PCM identical; d_low={d_low:+.2f} d_mid={d_mid:+.2f} d_high={d_hi:+.2f} dB; log={m.group(0)!r}", flush=True)

    # ------------------------------------------------------------------ 07 performance (3 min stereo)
    def test_07_three_minute_stereo_performance(self):
        rng = np.random.default_rng(20261230)
        n = int(180.0 * SR)
        big = np.empty((n, 2), dtype=np.float32)
        chunk = 44100
        for i in range(0, n, chunk):
            m = min(chunk, n - i)
            big[i:i + m] = 0.18 * rng.standard_normal((m, 2)).astype(np.float32)
        f3 = H.WORKSPACE / "uploads" / "v023_180s_stereo.wav"
        sf.write(str(f3), big, SR, subtype="PCM_16")
        t0 = time.time()
        j, p = self._export([self._file(f3, eq_low_db=-1.0, eq_mid_db=-2.0, eq_high_db=3.0, brightness_db=1.5, wet=0.12)], label="v023:eq_180s", timeout=300)
        elapsed = time.time() - t0
        info = H.ffprobe(p)
        self.assertAlmostEqual(float(info.get("duration") or 0), 180.0, delta=0.4)
        self.assertLess(elapsed, 25.0, f"3-min stereo export with full EQ+brightness+wet too slow: {elapsed:.1f}s")
        self.evidence["perf_180s"] = {"elapsed_s": round(elapsed, 2), "duration": info.get("duration")}
        print(f"\n[evidence] 3-min stereo full chain export: {elapsed:.2f}s (limit 25s), duration={info.get('duration')}", flush=True)


def _core_mono(path: Path) -> np.ndarray:
    pcm, _, ch = _read_pcm(path)
    x = _to_float(pcm)
    return x.mean(axis=1) if ch > 1 else x


if __name__ == "__main__":
    unittest.main(verbosity=2)
