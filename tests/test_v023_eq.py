"""v0.2.3b 10-band graphic EQ tests (CONTRACT_V2 §9.3, 2026-12-29) — QA independent verification.

Contract (v0.2.3b; replaces the 3-band eq_low/mid/high design — those fields are DEPRECATED and must be ignored):
  eq_bands_db : optional numeric array of EXACT length 10 for 32/64/125/250/500/1000/2000/4000/8000/16000 Hz;
                every band = RBJ peaking Q=1.41; each item clamp [-12, 12]; default 0; numeric strings accepted;
                omitted / null -> all zeros; non-array / length != 10 / non-number / bool / NaN / Inf -> readable Chinese error.
  DSP order   : band0..9 (peaking) -> brightness high-shelf 3200 Hz -> gain -> equal-power pan -> dry/wet -> sum -> master.
  Defaults    : all-zero / omitted / null -> legacy path bit-identical; zero bands skipped.
  Log         : keep `透亮度 ±x.x dB，干湿度 n%` substring; if any EQ band != 0 append
                `，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB` (only non-zero bands, frequency order);
                no EQ substring when all zero.
  Old fields  : eq_low_db / eq_mid_db / eq_high_db are no longer effective (ignored; payload with only old fields == default).

Independent reference implemented here (does NOT import backend DSP helpers): RBJ peaking/shelf coefficients +
direct-form time-domain biquads, the contract convolution IR and equal-power pan.

Note: this module also exports the shared reference helpers used by test_v023_demuffle.py
(`_rbj_peaking`, `_rbj_shelf`, `_biquad_df1`, `_band_energy`, `_band_db_delta`, `_corr`, `_read_pcm`, `_to_float`, SR).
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
BAND_FREQS = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
BAND_LABELS = ["32Hz", "64Hz", "125Hz", "250Hz", "500Hz", "1kHz", "2kHz", "4kHz", "8kHz", "16kHz"]
PRESET_BANDS = [0.0, 0.0, -1.0, -2.0, -1.5, -0.5, 1.0, 3.0, 2.5, 2.0]
LOG_BW_RE = re.compile(r"透亮度\s*[+-]\d+(?:\.\d+)?\s*dB，干湿度\s*\d+%")
LOG_EQ_RE = re.compile(r"EQ\s*10段\s+([^\n，]+?)\s*dB")
SEG_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?(?:k)?Hz)\s*([+-]\d+(?:\.\d+)?)")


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
    """Direct-form-I biquad along axis 0 for mono [n] or stereo [n, 2] float64 (always returns [n, ch])."""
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
    return y


def _eq_bands_filter(x: np.ndarray, bands: list[float] | None) -> np.ndarray:
    """Independent 10-band graphic EQ: RBJ peaking Q=1.41 per band, in frequency order (float64, stereo)."""
    y = np.asarray(x, dtype=np.float64)
    if y.ndim == 1:
        y = y[:, None]
    if bands is None:
        return y
    for f, g in zip(BAND_FREQS, bands):
        g = float(g)
        if g:
            y = _biquad_df1(y, *_rbj_peaking(g, float(f), q=1.41))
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
    """Contract §8.2 reverb IR (xorshift32 L/R seeds 0x4D435631/0x4D435632)."""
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


def _reference_track(x: np.ndarray, *, bands: list[float] | None = None, brightness_db: float = 0.0,
                     gain_db: float = 0.0, pan: float = 0.0, wet: float = 0.0, ir: np.ndarray | None = None) -> np.ndarray:
    """Full per-track reference chain in contract order (float64)."""
    y = _eq_bands_filter(np.asarray(x, dtype=np.float64), bands)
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


def _band_db_delta(a: np.ndarray, b: np.ndarray, lo: float, hi: float, sr: int = SR) -> float:
    """Power-band ratio a/b in dB (10*log10 of mean-power ratio; _band_energy returns power)."""
    ea, eb = _band_energy(a, lo, hi, sr), _band_energy(b, lo, hi, sr)
    return 10.0 * math.log10(max(ea, 1e-18) / max(eb, 1e-18))


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64).ravel()
    b = np.asarray(b, dtype=np.float64).ravel()
    d = math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b)))
    return float(np.sum(a * b) / d) if d > 0 else 0.0


def _multitone(seconds: float = 2.0, amp: float = 0.075, sr: int = SR) -> np.ndarray:
    t = np.arange(int(seconds * sr)) / sr
    x = np.zeros(len(t), dtype=np.float64)
    for f in BAND_FREQS:
        x += amp * np.sin(2 * np.pi * f * t)
    return np.stack([x, x], axis=1).astype(np.float32)


# measurement band (Hz) around each of the 10 centre frequencies
MEAS_BANDS = [(27.0, 39.0), (55.0, 76.0), (105.0, 148.0), (215.0, 292.0), (435.0, 570.0),
              (850.0, 1170.0), (1750.0, 2300.0), (3450.0, 4650.0), (7000.0, 9100.0), (14000.0, 17400.0)]


def _parse_eq_log(log: str) -> list[tuple[str, float]]:
    """Parse `EQ 10段 <label [+-]x.x/label ...> dB` -> [(label, value), ...] (non-zero bands, frequency order)."""
    m = LOG_EQ_RE.search(log)
    if not m:
        return []
    return [(lab, float(val)) for lab, val in SEG_RE.findall(m.group(1))]


class V023EqTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}
        cls.ir = _make_ir()
        up = H.WORKSPACE / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        # (1) 10-tone fixture (32 Hz .. 16 kHz) -> per-band measurement & reference comparison
        cls.f_multi = up / "v023b_multitone10.wav"
        sf.write(str(cls.f_multi), _multitone(), SR, subtype="PCM_16")
        # (2) broadband noise stereo 2 s -> combined chain / clamp / errors
        rng = np.random.default_rng(20261229)
        noise = np.stack([0.26 * rng.standard_normal(int(2.0 * SR)), 0.23 * rng.standard_normal(int(2.0 * SR))], axis=1).astype(np.float32)
        cls.f_noise = up / "v023b_noise.wav"
        sf.write(str(cls.f_noise), noise, SR, subtype="PCM_16")
        cls.exports_dir = H.WORKSPACE / "exports"
        print(f"\n[setup] v023b 10-band EQ fixtures in {up}", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v023_eq_evidence.json", self.evidence)

    def _export(self, files=None, tracks=None, *, project_id=None, master_gain_db=0.0, fmt="wav",
                label="v023b:export", expect_error=False, timeout=300):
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

    # ------------------------------------------------------------------ 01 default / all-zero / null bit-identical
    def test_01_defaults_bit_identical_to_legacy(self):
        f = self.f_noise
        zeros = [0.0] * 10
        j0, p0 = self._export([self._file(f)], label="v023b:eq_default")
        j1, p1 = self._export([self._file(f, eq_bands_db=zeros)], label="v023b:eq_zero")
        j2, p2 = self._export([self._file(f, eq_bands_db=None)], label="v023b:eq_null")
        j3, p3 = self._export([self._file(f)], label="v023b:eq_repeat")
        j4, p4 = self._export([self._file(f, eq_bands_db=["0"] * 10)], label="v023b:eq_zero_strings")
        b0 = _pcm_bytes(p0)
        b1, b2, b3, b4 = _pcm_bytes(p1), _pcm_bytes(p2), _pcm_bytes(p3), _pcm_bytes(p4)
        self.assertEqual(b0, b1, "omitted eq_bands_db vs explicit 10 zeros must be bit-identical (legacy path preserved)")
        self.assertEqual(b0, b2, "eq_bands_db=null must behave like omitted/all-zero")
        self.assertEqual(b0, b3, "default export must be deterministic")
        self.assertEqual(b0, b4, "10 numeric-string zeros must behave like all-zero (no EQ path)")
        for tag, j in (("default", j0), ("zeros", j1), ("null", j2), ("zero-strings", j4)):
            log = "\n".join(j.get("log") or [])
            self.assertNotRegex(log, LOG_EQ_RE, f"{tag}: all-zero/default EQ must not append an EQ 10段 log: {log[-300:]}")
            self.assertRegex(log, LOG_BW_RE, f"{tag}: brightness/wet log substring must be preserved: {log[-300:]}")
        self.evidence["defaults"] = {"bit_identical": True, "bytes": len(b0)}
        print(f"\n[evidence] default/zero/null/zero-strings eq_bands_db bit-identical ({len(b0)} PCM bytes), no EQ 10段 log", flush=True)

    # ------------------------------------------------------------------ 02 single-band ±12 response + reference
    def test_02_single_band_response_and_reference(self):
        f = self.f_multi
        xin = _to_float(_read_pcm(f)[0])
        jf, pf = self._export([self._file(f)], label="v023b:mt_flat")
        yf = _to_float(_read_pcm(pf)[0])
        sl = slice(int(0.35 * SR), None)
        ev = {}
        far = {0: 7, 2: 7, 5: 0, 7: 0, 9: 0}  # distant band to check no bleed (>=4 octaves away)
        for idx, gain in ((0, 12.0), (2, 12.0), (5, 12.0), (7, 12.0), (9, 12.0), (2, -12.0), (7, -12.0)):
            bands = [0.0] * 10
            bands[idx] = gain
            j1, p1 = self._export([self._file(f, eq_bands_db=bands)], label=f"v023b:band{idx}_{int(gain):+d}")
            y1 = _to_float(_read_pcm(p1)[0])
            target = _band_db_delta(y1[sl], yf[sl], *MEAS_BANDS[idx])
            ref = _reference_track(xin, bands=bands)
            ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
            ref_delta = _band_db_delta(ref[sl][:, 0], xin[sl][:, 0], *MEAS_BANDS[idx])
            corr = _corr(y1, ref_pcm)
            far_delta = _band_db_delta(y1[sl], yf[sl], *MEAS_BANDS[far[idx]])
            ev[f"{BAND_LABELS[idx]}_{int(gain):+d}"] = {"target_db": round(target, 2), "ref_db": round(ref_delta, 2), "corr": round(corr, 6), "far": BAND_LABELS[far[idx]], "far_db": round(far_delta, 2)}
            self.assertAlmostEqual(target, ref_delta, delta=0.6, msg=f"{BAND_LABELS[idx]} {gain:+.0f} dB export delta {target:.2f} != independent RBJ reference {ref_delta:.2f}")
            self.assertGreater(corr, 0.999, f"{BAND_LABELS[idx]} {gain:+.0f} dB output must match independent RBJ reference (corr={corr:.6f})")
            self.assertLess(abs(far_delta), 1.0, f"{BAND_LABELS[idx]} {gain:+.0f} dB must not disturb distant band {BAND_LABELS[far[idx]]}: {far_delta:+.2f} dB")
            if gain > 0:
                self.assertGreaterEqual(target, 9.0, f"{BAND_LABELS[idx]} +12 dB should boost its band strongly: {target:+.2f}")
            else:
                self.assertLessEqual(target, -9.0, f"{BAND_LABELS[idx]} -12 dB should cut its band strongly: {target:+.2f}")
            print(f"[evidence] {BAND_LABELS[idx]} {gain:+.0f}: target={target:+.2f} dB (ref {ref_delta:+.2f}), far {BAND_LABELS[far[idx]]} {far_delta:+.2f}, corr={corr:.6f}", flush=True)
        self.evidence["single_bands"] = ev

    # ------------------------------------------------------------------ 03 multi-band / preset bands + reference
    def test_03_multiband_and_preset_reference(self):
        f = self.f_multi
        xin = _to_float(_read_pcm(f)[0])
        jf, pf = self._export([self._file(f)], label="v023b:mt_flat2")
        yf = _to_float(_read_pcm(pf)[0])
        sl = slice(int(0.35 * SR), None)
        # (a) preset-shaped bands on the 10-tone fixture
        jp, pp = self._export([self._file(f, eq_bands_db=PRESET_BANDS)], label="v023b:mt_preset_shape")
        yp = _to_float(_read_pcm(pp)[0])
        ref = _reference_track(xin, bands=PRESET_BANDS)
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr = _corr(yp, ref_pcm)
        rel = float(np.linalg.norm(yp - ref_pcm) / max(1e-12, np.linalg.norm(ref_pcm)))
        self.assertGreater(corr, 0.999, f"preset bands on 10-tone fixture must match RBJ reference: corr={corr:.6f}")
        self.assertLess(rel, 0.02, f"preset bands ref rel_err too large: {rel:.4f}")
        deltas = {BAND_LABELS[i]: _band_db_delta(yp[sl], yf[sl], *MEAS_BANDS[i]) for i in range(10)}
        # reference deltas too (single-sample float path)
        ref_d = {BAND_LABELS[i]: _band_db_delta(ref[sl][:, 0], xin[sl][:, 0], *MEAS_BANDS[i]) for i in range(10)}
        self.assertLess(deltas["32Hz"], 0.8, f"32 Hz band (0 dB in preset) should stay flat: {deltas['32Hz']:+.2f}")
        self.assertLess(deltas["125Hz"], -0.4, f"125 Hz -1.0 dB expected: {deltas['125Hz']:+.2f}")
        self.assertLess(deltas["1kHz"], -0.15, f"1 kHz -0.5 dB expected: {deltas['1kHz']:+.2f}")
        self.assertGreater(deltas["4kHz"], 1.8, f"4 kHz +3.0 dB expected: {deltas['4kHz']:+.2f}")
        self.assertGreater(deltas["16kHz"], 1.2, f"16 kHz +2.0 dB expected: {deltas['16kHz']:+.2f}")
        for lab in ("32Hz", "125Hz", "1kHz", "4kHz", "16kHz", "8kHz"):
            self.assertAlmostEqual(deltas[lab], ref_d[lab], delta=0.8, msg=f"preset band {lab}: export {deltas[lab]:+.2f} vs ref {ref_d[lab]:+.2f}")
        # (b) mixed multi-band (some zeros) on noise -> reference + log non-zero band list
        bands = [3.0, 0.0, -6.0, 0.0, 4.0, -3.0, 0.0, 8.0, -4.0, 0.0]
        fn = self.f_noise
        xn = _to_float(_read_pcm(fn)[0])
        jmix, pmix = self._export([self._file(fn, eq_bands_db=bands)], label="v023b:mixed_bands")
        ymix = _to_float(_read_pcm(pmix)[0])
        refn = _reference_track(xn, bands=bands)
        refn_pcm = np.rint(np.clip(refn, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr2 = _corr(ymix, refn_pcm)
        rel2 = float(np.linalg.norm(ymix - refn_pcm) / max(1e-12, np.linalg.norm(refn_pcm)))
        self.assertGreater(corr2, 0.999, f"mixed bands output must match RBJ reference: corr={corr2:.6f}")
        self.assertLess(rel2, 0.025, f"mixed bands rel_err too large: {rel2:.4f}")
        log = "\n".join(jmix.get("log") or [])
        segs = _parse_eq_log(log)
        want = [(BAND_LABELS[i], bands[i]) for i in range(10) if bands[i] != 0]
        self.assertEqual([s[0] for s in segs], [w[0] for w in want], f"EQ 10段 log must list only non-zero bands in frequency order: {segs}")
        for (gl, gv), (wl, wv) in zip(segs, want):
            self.assertAlmostEqual(gv, wv, delta=0.06, msg=f"EQ log value mismatch for {gl}: {gv} vs {wv}")
        self.assertRegex(log, LOG_BW_RE, f"brightness/wet log substring must be preserved: {log[-400:]}")
        self.assertNotIn("64Hz", segs.__str__(), "zero band 64Hz must not appear in EQ 10段 log")
        self.evidence["multiband"] = {"preset_corr": round(corr, 6), "preset_rel": round(rel, 5), "preset_deltas": {k: round(v, 2) for k, v in deltas.items()}, "preset_ref_deltas": {k: round(v, 2) for k, v in ref_d.items()}, "mixed_corr": round(corr2, 6), "mixed_rel": round(rel2, 5), "log_segments": segs}
        print(f"\n[evidence] preset bands on 10-tone: corr={corr:.6f} rel={rel:.5f}; deltas={ {k: round(v, 2) for k, v in deltas.items()} }; mixed corr={corr2:.6f}; EQ log segments={segs}", flush=True)

    # ------------------------------------------------------------------ 04 combined chain with brightness/wet/gain/pan + log format
    def test_04_combined_chain_and_log(self):
        f = self.f_noise
        xin = _to_float(_read_pcm(f)[0])
        bands = [3.0, 0.0, -6.0, 0.0, 4.0, -3.0, 0.0, 8.0, -4.0, 0.0]
        kw = dict(eq_bands_db=bands, brightness_db=1.5, wet=0.12, gain_db=-2.0, pan=-0.4)
        j, p = self._export([self._file(f, **kw)], master_gain_db=-1.0, label="v023b:eq_full_chain")
        y = _to_float(_read_pcm(p)[0])
        ref = _reference_track(xin, bands=bands, brightness_db=1.5, wet=0.12, gain_db=-2.0, pan=-0.4, ir=self.ir)
        ref *= 10.0 ** (-1.0 / 20.0)
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr = _corr(y, ref_pcm)
        rel = float(np.linalg.norm(y - ref_pcm) / max(1e-12, np.linalg.norm(ref_pcm)))
        self.assertGreater(corr, 0.999, f"combined chain (10-band EQ + preset + brightness + wet + gain + pan + master) corr={corr:.6f}")
        self.assertLess(rel, 0.03, f"combined chain rel_err too large: {rel:.4f}")
        log = "\n".join(j.get("log") or [])
        segs = _parse_eq_log(log)
        want = [(BAND_LABELS[i], bands[i]) for i in range(10) if bands[i] != 0]
        self.assertEqual([s[0] for s in segs], [w[0] for w in want], f"EQ 10段 log labels/order wrong: {segs}")
        for (gl, gv), (wl, wv) in zip(segs, want):
            self.assertAlmostEqual(gv, wv, delta=0.06, msg=f"EQ log value mismatch for {gl}: {gv} vs {wv}")
        self.assertRegex(log, r"透亮度\s*\+1\.5\s*dB，干湿度\s*12%", f"brightness/wet log must be preserved: {log[-400:]}")
        eqm = LOG_EQ_RE.search(log)
        self.assertIsNotNone(eqm, f"non-zero EQ must log `EQ 10段 … dB`: {log[-400:]}")
        self.evidence["combined"] = {"corr": round(corr, 6), "rel_err": round(rel, 5), "eq_log": eqm.group(0)}
        print(f"[evidence] combined chain corr={corr:.6f} rel={rel:.5f}; eq_log={eqm.group(0)!r}", flush=True)

    # ------------------------------------------------------------------ 05 clamp / numeric strings / old-field ignore / invalid payloads
    def test_05_clamp_strings_old_fields_and_invalid(self):
        f = self.f_noise
        all12 = [12.0] * 10
        allm12 = [-12.0] * 10
        j12, p12 = self._export([self._file(f, eq_bands_db=all12)], label="v023b:clamp_hi")
        j99, p99 = self._export([self._file(f, eq_bands_db=[99] * 10)], label="v023b:clamp_over")
        jm12, pm12 = self._export([self._file(f, eq_bands_db=allm12)], label="v023b:clamp_lo")
        jm99, pm99 = self._export([self._file(f, eq_bands_db=[-99] * 10)], label="v023b:clamp_under")
        jmix12, pmix12 = self._export([self._file(f, eq_bands_db=[99, -99, 12, -12, 0, 0, 0, 0, 0, 0])], label="v023b:clamp_mixed")
        jmixref, pmixref = self._export([self._file(f, eq_bands_db=[12, -12, 12, -12, 0, 0, 0, 0, 0, 0])], label="v023b:clamp_mixed_ref")
        self.assertEqual(_pcm_bytes(p12), _pcm_bytes(p99), "EQ +99 must clamp to +12 (bit-identical)")
        self.assertEqual(_pcm_bytes(pm12), _pcm_bytes(pm99), "EQ -99 must clamp to -12 (bit-identical)")
        self.assertEqual(_pcm_bytes(pmix12), _pcm_bytes(pmixref), "EQ mixed out-of-range must clamp per band (bit-identical)")
        # numeric strings accepted, identical to numbers
        jstr, pstr = self._export([self._file(f, eq_bands_db=["3", "-6", "0", "0", "4", "0", "0", "8", "0", "-4"])], label="v023b:numeric_strings")
        jnum, pnum = self._export([self._file(f, eq_bands_db=[3, -6, 0, 0, 4, 0, 0, 8, 0, -4])], label="v023b:numeric_numbers")
        self.assertEqual(_pcm_bytes(pstr), _pcm_bytes(pnum), "numeric strings in eq_bands_db must behave like numbers (bit-identical)")
        # old 3-band fields are ignored (deprecated)
        jdef, pdef = self._export([self._file(f)], label="v023b:old_default")
        jold, pold = self._export([self._file(f, eq_low_db=12, eq_mid_db=12, eq_high_db=12)], label="v023b:old_3band_only")
        jold2, pold2 = self._export([self._file(f, eq_low_db=12, eq_mid_db=-12, eq_high_db=6, eq_bands_db=[0] * 10)], label="v023b:old_3band_plus_zero_bands")
        jmesh, pmesh = self._export([self._file(f, eq_low_db=12, eq_mid_db=-12, eq_high_db=6, eq_bands_db=[3, -6, 0, 0, 4, 0, 0, 8, 0, -4])], label="v023b:old_plus_bands")
        self.assertEqual(_pcm_bytes(pdef), _pcm_bytes(pold), "old eq_low/mid/high fields must be ignored (equal to default output)")
        self.assertEqual(_pcm_bytes(pdef), _pcm_bytes(pold2), "old 3-band fields + zero eq_bands_db must equal default output")
        self.assertEqual(_pcm_bytes(pmesh), _pcm_bytes(pnum), "when both given, only eq_bands_db applies (old fields ignored)")
        log_old = "\n".join(jold.get("log") or [])
        self.assertNotRegex(log_old, LOG_EQ_RE, f"old 3-band fields must not produce an EQ 10段 log: {log_old[-300:]}")
        # invalid payloads -> readable Chinese error + no residue
        bad_cases = [
            ("len9", [0] * 9), ("len11", [0] * 11), ("len0", []),
            ("str", "abc"), ("num", 5), ("dict", {"0": 1}), ("bool-top", True),
            ("nonnum-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, "abc"]),
            ("bool-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, True]),
            ("none-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, None]),
            ("nan-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, float("nan")]),
            ("inf-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, float("inf")]),
            ("ninf-item", [1, 2, 3, 4, 5, 6, 7, 8, 9, float("-inf")]),
        ]
        for name, bad in bad_cases:
            before = self._snapshot()
            job = H.run_task(self.api, "export_mix", {"format": "wav", "files": [self._file(f, eq_bands_db=bad)]}, timeout=120, label=f"v023b:bad_{name}", poll=0.15)
            self.assertEqual(job.get("status"), "error", f"invalid eq_bands_db ({name}) must fail: {H.job_brief(job)}")
            err = str(job.get("error") or "")
            self.assertTrue(any(k in err for k in ("参数无效", "必须是", "长度", "数字", "数组", "有限", "无效")), f"error should be readable Chinese ({name}): {err!r}")
            self.assertEqual(before, self._snapshot(), f"failed export ({name}) must not leave output files")
        self.evidence["validation"] = {"clamp_ok": True, "string_ok": True, "old_fields_ignored": True, "bad_cases": len(bad_cases)}
        print(f"\n[evidence] clamp +12/-12 bit-identical; numeric strings accepted; old 3-band fields ignored (= default); {len(bad_cases)} invalid eq_bands_db cases rejected with Chinese errors & no residue", flush=True)

    # ------------------------------------------------------------------ 06 real 15 s project preset: tracks == files SHA, log, vocal-only band A/B, tracks invalid
    def test_06_preset_tracks_vs_files_same_sha(self):
        clips = H.ensure_clips()
        clip = H.copy_into_workspace(clips["short_15"], "uploads", "v023b_vocal_15s.mp3")
        imp = H.run_task(self.api, "import", {"paths": [str(clip)]}, timeout=180, label="v023b:eq_import")
        self.assertEqual(imp["status"], "done", H.job_brief(imp))
        pid = imp["result"]["project_ids"][0]
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS}, timeout=600, label="v023b:eq_separate", poll=0.4)
        self.assertEqual(sep["status"], "done", H.job_brief(sep))
        proj = next(p for p in self.api.get_state()["projects"] if p["id"] == pid)
        stems = {s["kind"]: s for s in proj["stems"]}
        voc, instr = stems["vocals"], stems["instrumental"]
        pdir = config.PROJECTS_DIR / pid
        preset = dict(eq_bands_db=PRESET_BANDS, brightness_db=1.5, wet=0.12)
        base_tracks = [{"stem_id": instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
                       {"stem_id": voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}]
        tracks = [base_tracks[0], dict(base_tracks[1], **preset)]
        jt, pt = self._export(tracks=tracks, project_id=pid, label="v023b:eq_preset_tracks")
        def _wav(stem):
            for k in ("wav", "path", "file"):
                if stem.get(k):
                    return Path(stem[k])
            if stem.get("rel"):
                return pdir / stem["rel"]
            raise AssertionError(f"no wav/path/rel in stem: {stem}")
        vi, vv = _wav(instr), _wav(voc)
        files = [self._file(vi), self._file(vv, **preset)]
        jf, pf = self._export(files=files, label="v023b:eq_preset_files")
        self.assertEqual(_pcm_bytes(pt), _pcm_bytes(pf), "tracks-mode and files-mode export of same audio+eq_bands_db params must be bit-identical")
        res = jt["result"]
        info = H.ffprobe(pt)
        self.assertEqual((info.get("sample_rate"), info.get("channels")), (44100, 2))
        self.assertAlmostEqual(float(res["duration"]), 15.0, delta=0.6)
        log = "\n".join(jt.get("log") or [])
        segs = _parse_eq_log(log)
        want = [(BAND_LABELS[i], PRESET_BANDS[i]) for i in range(10) if PRESET_BANDS[i] != 0]
        self.assertEqual([s[0] for s in segs], [w[0] for w in want], f"preset export EQ 10段 log labels/order wrong: {segs}")
        for (gl, gv), (wl, wv) in zip(segs, want):
            self.assertAlmostEqual(gv, wv, delta=0.06, msg=f"preset EQ log value mismatch for {gl}: {gv} vs {wv}")
        self.assertRegex(log, r"透亮度\s*\+1\.5\s*dB，干湿度\s*12%")
        # vocal-only A/B band deltas (avoids instrumental diluting a band)
        jvf, pvf = self._export(files=[self._file(vv)], label="v023b:eq_vocal_flat")
        jvp, pvp = self._export(files=[self._file(vv, **preset)], label="v023b:eq_vocal_preset")
        yb = _core_mono(pvf)
        yp = _core_mono(pvp)
        sl = slice(int(0.3 * SR), None)
        d125 = _band_db_delta(yp[sl], yb[sl], 105, 148)
        d250 = _band_db_delta(yp[sl], yb[sl], 215, 292)
        d1k = _band_db_delta(yp[sl], yb[sl], 850, 1170)
        d4k = _band_db_delta(yp[sl], yb[sl], 3450, 4650)
        d8k = _band_db_delta(yp[sl], yb[sl], 7000, 9100)
        self.assertLess(d125, -0.2, f"preset 125 Hz -1.0 dB should reduce 105-148 Hz (vocal-only): {d125:+.2f}")
        self.assertLess(d250, -0.6, f"preset 250 Hz -2.0 dB should reduce 215-292 Hz: {d250:+.2f}")
        self.assertLess(d1k, -0.2, f"preset 1 kHz -0.5 dB should reduce 850-1170 Hz: {d1k:+.2f}")
        self.assertGreater(d4k, 1.2, f"preset 4 kHz +3.0 dB should lift 3.45-4.65 kHz: {d4k:+.2f}")
        self.assertGreater(d8k, 0.8, f"preset 8 kHz +2.5 dB (+brightness +1.5 dB) should lift 7-9.1 kHz: {d8k:+.2f}")
        # tracks-mode invalid payload: length 9 -> Chinese error, no residue in project exports
        before = self._snapshot()
        jbad = H.run_task(self.api, "export_mix", {"format": "wav", "project_id": pid, "tracks": [dict(base_tracks[1], eq_bands_db=[0] * 9)]}, timeout=120, label="v023b:tracks_bad_len", poll=0.15)
        self.assertEqual(jbad.get("status"), "error", f"tracks-mode invalid eq_bands_db must fail: {H.job_brief(jbad)}")
        self.assertTrue(any(k in str(jbad.get("error") or "") for k in ("参数无效", "长度", "数字", "数组", "无效")), f"tracks error should be readable Chinese: {jbad.get('error')!r}")
        self.evidence["project_preset"] = {"pid": pid, "duration": res["duration"], "tracks_equals_files": True, "d125": round(d125, 2), "d250": round(d250, 2), "d1k": round(d1k, 2), "d4k": round(d4k, 2), "d8k": round(d8k, 2), "log_segments": segs}
        print(f"\n[evidence] preset on 15 s project: tracks==files PCM identical; d125={d125:+.2f} d250={d250:+.2f} d1k={d1k:+.2f} d4k={d4k:+.2f} d8k={d8k:+.2f} dB; log segments={len(segs)}", flush=True)

    # ------------------------------------------------------------------ 07 3-min stereo performance
    def test_07_three_minute_stereo_performance(self):
        rng = np.random.default_rng(20261230)
        n = int(180.0 * SR)
        big = np.empty((n, 2), dtype=np.float32)
        chunk = 44100
        for i in range(0, n, chunk):
            m = min(chunk, n - i)
            big[i:i + m] = 0.18 * rng.standard_normal((m, 2)).astype(np.float32)
        f3 = H.WORKSPACE / "uploads" / "v023b_180s_stereo.wav"
        sf.write(str(f3), big, SR, subtype="PCM_16")
        bands = [2.0, -1.0, -1.0, -2.0, -1.5, -0.5, 1.0, 3.0, 2.5, 2.0]
        t0 = time.time()
        j, p = self._export([self._file(f3, eq_bands_db=bands, brightness_db=1.5, wet=0.12)], label="v023b:eq_180s", timeout=300)
        elapsed = time.time() - t0
        info = H.ffprobe(p)
        self.assertAlmostEqual(float(info.get("duration") or 0), 180.0, delta=0.4)
        self.assertLess(elapsed, 25.0, f"3-min stereo export with 10-band EQ + brightness + wet too slow: {elapsed:.1f}s")
        self.evidence["perf_180s"] = {"elapsed_s": round(elapsed, 2), "duration": info.get("duration")}
        print(f"\n[evidence] 3-min stereo 10-band EQ + brightness + wet export: {elapsed:.2f}s (limit 25s), duration={info.get('duration')}", flush=True)


def _core_mono(path: Path) -> np.ndarray:
    pcm, _, ch = _read_pcm(path)
    x = _to_float(pcm)
    return x.mean(axis=1) if ch > 1 else x


if __name__ == "__main__":
    unittest.main(verbosity=2)
