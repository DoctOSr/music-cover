"""QA independent verification for v0.2.5 §12.2 — symmetric -24…+24 dB gain chain (LOCAL candidate, unpublished).

Independent of pipeline's ``tests/test_mixer.py`` additions: builds its own sine fixtures (small-amplitude sine for
linear gain ratios, normal-amplitude sine for clipping) and drives the real ``export_mix`` task in files mode:

  - default 0 dB: two exports are bit-identical (SHA-256), log shows 增益 +0.0 dB / 主增益 +0.0 dB, no clipping warning;
  - per-track gain sweep -24 / -12 / 0 / +12 / +24: measured RMS ratio vs 0 dB == 10^(dB/20) (~±2%);
  - master gain sweep ±24 / +12 and combined track+master (+12 & +12 -> ~15.85×);
  - +24 ≈ 15.85×, -24 ≈ 0.063× (contract values) on a small-amplitude signal (peak stays below 0 dBFS);
  - backend clamp GAIN_LIMIT (-80, 24): gain_db=+30 -> 24 (same output as +24; log 增益 +24.0 dB);
    gain_db=-100 -> -80; master_gain_db=+30 -> +24 (log 主增益 +24.0 dB); master -100 -> -80; no crash;
  - clipping: normal-level sine + track gain +24 (and master +24) -> export succeeds, WAV hard-limited to [-1, 1]
    (int16 peaks at ±32767), log contains the 削波/警告 warning with peak/over-0 dBFS, no exception;
  - log formats: 增益 +24.0 dB / 主增益 -24.0 dB / 透亮度... etc preserved.
"""

from __future__ import annotations

import hashlib
import math
import struct
import unittest
import wave
from pathlib import Path

import _helpers as H

H.setup_env()
import numpy as np  # noqa: E402

SR = 44100
DUR = 1.5


def _make_sine_wav(path: Path, amp: float, freq: float = 440.0, dur: float = DUR, sr: int = SR) -> Path:
    n = int(sr * dur)
    frames = bytearray()
    for i in range(n):
        v = int(round(amp * 32767.0 * math.sin(2.0 * math.pi * freq * i / sr)))
        v = max(-32768, min(32767, v))
        frames += struct.pack("<hh", v, v)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))
    return path


def _read_wav(path: Path):
    with wave.open(str(path), "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch)
    return a, sr, ch, sw, n


def _rms(a) -> float:
    return float(np.sqrt(np.mean(np.square(a)))) if a.size else 0.0


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class GainChainIndependentTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmp = Path(H.WORKSPACE) / "v025_gain_fixtures"
        cls.tmp.mkdir(parents=True, exist_ok=True)
        # small amplitude (0.05) -> +24 dB = 0.792 peak (< 1.0, no clipping): linear ratio measurement
        cls.small = _make_sine_wav(cls.tmp / "small_005.wav", 0.05)
        # normal amplitude (0.5) -> +24 dB = 7.92 peak: exercises clipping safety / warning
        cls.normal = _make_sine_wav(cls.tmp / "normal_050.wav", 0.50)
        # uploaded copies (files mode requires paths inside WORKSPACE)
        cls.up_small = H.copy_into_workspace(cls.small, "uploads", "v025_small_005.wav")
        cls.up_normal = H.copy_into_workspace(cls.normal, "uploads", "v025_normal_050.wav")
        cls.evidence: dict = {}
        print(f"\n[setup] fixtures: small={cls.small.name} (amp .05), normal={cls.normal.name} (amp .50), sr={SR}, dur={DUR}s", flush=True)

    @classmethod
    def tearDownClass(cls):
        H.save_evidence("v025_gain_indep_evidence.json", cls.evidence)
        super().tearDownClass()

    def _export(self, *, path: Path, gain: float | None = None, master: float = 0.0, label: str = "v025:export"):
        item = {"path": str(path), "pan": 0.0, "muted": False}
        if gain is not None:
            item["gain_db"] = gain
        params = {"files": [item], "format": "wav", "master_gain_db": master}
        job = H.run_task(self.api, "export_mix", params, timeout=120, label=label, poll=0.2)
        self.assertEqual(job.get("status"), "done", f"export failed: {H.job_brief(job)}")
        res = job.get("result") or {}
        out = Path(res.get("path") or "")
        self.assertTrue(out.is_file(), f"exported file missing: {out}")
        log = "\n".join(str(x) for x in (job.get("log") or []))
        a, sr, ch, sw, n = _read_wav(out)
        return {"out": out, "sha": _sha(out), "rms": _rms(a), "peak": float(np.max(np.abs(a))) if a.size else 0.0,
                "int16_max": int(np.max(np.abs(a))) if a.size else 0, "samples": a, "log": log, "res": res, "job": job}

    @staticmethod
    def _ratio(a: float, b: float) -> float:
        return a / b if b else float("inf")

    def test_01_default_zero_is_bit_exact(self):
        e1 = self._export(path=self.up_small, gain=0.0, master=0.0, label="v025:zero1")
        e2 = self._export(path=self.up_small, gain=0.0, master=0.0, label="v025:zero2")
        e3 = self._export(path=self.up_small, master=0.0, label="v025:zero3-omit-gain")  # gain_db omitted -> default 0
        self.assertEqual(e1["sha"], e2["sha"], "two 0 dB exports must be bit-identical")
        self.assertEqual(e1["sha"], e3["sha"], "omitted gain_db must default to 0 dB and stay bit-identical")
        self.assertEqual(e1["samples"].tobytes(), e2["samples"].tobytes(), "PCM samples must match exactly at 0 dB")
        # base amplitude: 0.05 sine RMS = 0.05/sqrt(2) ≈ 0.03536
        self.assertAlmostEqual(e1["rms"], 0.05 / math.sqrt(2.0), delta=0.002, msg="0 dB RMS should equal source sine RMS")
        for tag, e in (("gain", e1), ("master", e1)):
            if tag == "gain":
                self.assertRegex(e["log"], r"增益\s*\+0\.0\s*dB", f"log missing 增益 +0.0 dB: {e['log'][-300:]}")
            else:
                self.assertRegex(e["log"], r"主增益\s*\+0\.0\s*dB", f"log missing 主增益 +0.0 dB: {e['log'][-300:]}")
        self.assertNotIn("削波", e1["log"], "0 dB on small signal must not warn about clipping")
        self.assertLess(e1["peak"], 0.1)
        self.evidence["zero"] = {"sha": e1["sha"], "rms": round(e1["rms"], 6), "bit_exact": True, "default_omit_gain_same": True}
        print(f"\n[evidence] 0 dB default: bit-exact SHA {e1['sha'][:16]}…, RMS={e1['rms']:.5f} (source {0.05 / math.sqrt(2):.5f}), log 增益 +0.0 dB/主增益 +0.0 dB, no clipping", flush=True)

    def test_02_track_gain_sweep_matches_10pow(self):
        ev = {}
        base = self._export(path=self.up_small, gain=0.0, master=0.0, label="v025:sweep0")
        for g in (-24.0, -12.0, 12.0, 24.0):
            e = self._export(path=self.up_small, gain=g, master=0.0, label=f"v025:gain{g:+g}")
            want = 10.0 ** (g / 20.0)
            got = self._ratio(e["rms"], base["rms"])
            self.assertLess(abs(got / want - 1.0), 0.02, f"gain {g:+.1f} dB: RMS ratio {got:.4f} should be {want:.4f} (±2%)")
            self.assertRegex(e["log"], re_escape_gain(g), f"log missing 增益 {g:+.1f} dB: {e['log'][-300:]}")
            ev[f"{g:+.1f}"] = {"rms_ratio": round(got, 4), "expected": round(want, 4), "peak": round(e["peak"], 4)}
            print(f"[evidence] track gain {g:+5.1f} dB -> RMS ratio {got:.4f} (expected {want:.4f}); peak {e['peak']:.4f}; log 增益 {g:+.1f} dB", flush=True)
        # contract reference values
        self.assertAlmostEqual(ev["+24.0"]["rms_ratio"], 15.847, delta=0.32)
        self.assertAlmostEqual(ev["-24.0"]["rms_ratio"], 0.0631, delta=0.0013)
        self.evidence["track_sweep"] = ev
        print("[evidence] +24 ≈ 15.85×, -24 ≈ 0.063× confirmed (small signal, no clipping)", flush=True)

    def test_03_master_gain_and_combined(self):
        ev = {}
        base = self._export(path=self.up_small, gain=0.0, master=0.0, label="v025:master0")
        for m in (-24.0, 12.0, 24.0):
            e = self._export(path=self.up_small, gain=0.0, master=m, label=f"v025:master{m:+g}")
            want = 10.0 ** (m / 20.0)
            got = self._ratio(e["rms"], base["rms"])
            self.assertLess(abs(got / want - 1.0), 0.02, f"master {m:+.1f} dB: ratio {got:.4f} vs {want:.4f}")
            self.assertRegex(e["log"], f"主增益\\s*{m:+.1f}\\s*dB".replace("+", "\\+"), f"log missing 主增益 {m:+.1f} dB: {e['log'][-300:]}")
            ev[f"master{m:+.1f}"] = {"rms_ratio": round(got, 4), "expected": round(want, 4)}
        # combined +12 track and +12 master -> 10^(24/20)=15.847x, peak 0.05*15.847=0.792 (no clip)
        e = self._export(path=self.up_small, gain=12.0, master=12.0, label="v025:combined")
        want = 10.0 ** (24.0 / 20.0)
        got = self._ratio(e["rms"], base["rms"])
        self.assertLess(abs(got / want - 1.0), 0.02, f"combined +12/+12: ratio {got:.4f} vs {want:.4f}")
        self.assertLess(e["peak"], 0.95, "combined +12/+12 on small signal should stay below 0 dBFS")
        ev["combined+12+12"] = {"rms_ratio": round(got, 4), "expected": round(want, 4), "peak": round(e["peak"], 4)}
        self.evidence["master"] = ev
        print(f"[evidence] master ±24/+12 & combined +12/+12 -> {got:.4f}× (expected {want:.4f}); log 主增益 +24.0 dB etc.", flush=True)

    def test_04_backend_clamp_limits(self):
        ev = {}
        e24 = self._export(path=self.up_small, gain=24.0, master=0.0, label="v025:clamp+24")
        e30 = self._export(path=self.up_small, gain=30.0, master=0.0, label="v025:clamp+30")
        self.assertEqual(e30["sha"], e24["sha"], "gain_db=+30 must clamp to +24 (identical output to +24)")
        self.assertRegex(e30["log"], r"增益\s*\+24\.0\s*dB", f"clamped gain log should say 增益 +24.0 dB: {e30['log'][-300:]}")
        self.assertNotRegex(e30["log"], r"增益\s*\+30", "clamped gain log must not print +30")
        em30 = self._export(path=self.up_small, gain=0.0, master=30.0, label="v025:master+30")
        em24 = self._export(path=self.up_small, gain=0.0, master=24.0, label="v025:master+24")
        self.assertEqual(em30["sha"], em24["sha"], "master_gain_db=+30 must clamp to +24")
        self.assertRegex(em30["log"], r"主增益\s*\+24\.0\s*dB", f"clamped master log should say 主增益 +24.0 dB: {em30['log'][-300:]}")
        # low clamp -80
        elow = self._export(path=self.up_small, gain=-100.0, master=0.0, label="v025:clamp-100")
        self.assertRegex(elow["log"], r"增益\s*-80\.0\s*dB", f"gain_db=-100 must clamp to -80 (log 增益 -80.0 dB): {elow['log'][-300:]}")
        self.assertLess(elow["rms"], 1e-3, f"-80 dB output should be nearly silent (RMS={elow['rms']})")
        mm = self._export(path=self.up_small, gain=0.0, master=-100.0, label="v025:master-100")
        self.assertRegex(mm["log"], r"主增益\s*-80\.0\s*dB", f"master -100 must clamp to -80: {mm['log'][-300:]}")
        ev = {"gain+30_sha_eq_+24": e30["sha"] == e24["sha"], "master+30_sha_eq_+24": em30["sha"] == em24["sha"],
              "gain-100_rms": round(elow["rms"], 8), "clamp": "GAIN_LIMIT_DB=(-80.0, 24.0)"}
        self.evidence["clamp"] = ev
        print(f"[evidence] clamp (-80,24): +30≡+24 SHA; master +30≡+24; -100 -> -80 (RMS {elow['rms']:.2e}); logs clamped values", flush=True)

    def test_05_clipping_safety_and_warning(self):
        ev = {}
        # normal amplitude 0.5 + +24 dB -> 7.92x = way above 0 dBFS
        e = self._export(path=self.up_normal, gain=24.0, master=0.0, label="v025:clip+24")
        # hard limit to [-1,1] -> int16 domain: peak amplitude 32767/32768 = 0.99997; plenty of samples clamped
        self.assertLessEqual(float(np.max(np.abs(e["samples"]))), 1.0, "WAV must never exceed ±1.0")
        self.assertAlmostEqual(e["peak"], 32767 / 32768.0, delta=1e-4, msg="clipped peaks should sit at full-scale 32767")
        clipped_n = int(np.count_nonzero(np.abs(e["samples"]) >= 32767 / 32768.0 - 1e-6))
        self.assertGreater(clipped_n, 100, f"expected many clipped samples at +24 dB on 0.5-amp sine, got {clipped_n}")
        self.assertIn("警告", e["log"], f"clipping warning missing: {e['log'][-400:]}")
        self.assertIn("削波", e["log"], f"clipping warning should mention 削波: {e['log'][-400:]}")
        self.assertRegex(e["log"], r"超过\s*0\s*dBFS", f"warning should mention over 0 dBFS: {e['log'][-400:]}")
        self.assertRegex(e["log"], r"混音峰值\s*7\.9\d", f"warning should report the pre-clip peak ≈7.92: {e['log'][-400:]}")
        # master +24 on normal signal also warns & stays bounded
        em = self._export(path=self.up_normal, gain=0.0, master=24.0, label="v025:clip-master+24")
        self.assertLessEqual(em["peak"], 32767 / 32768.0 + 1e-6)
        self.assertIn("削波", em["log"])
        self.assertRegex(em["log"], r"主增益\s*\+24\.0\s*dB")
        ev = {"clip_samples_track+24": clipped_n, "peak": round(float(np.max(np.abs(e["samples"]))), 5),
              "warning": [ln for ln in e["log"].splitlines() if "警告" in ln][:1], "master_peak": round(em["peak"], 5),
              "export_ok": True}
        self.evidence["clipping"] = ev
        print(f"[evidence] clipping: 0.5-amp +24 dB -> export OK, {clipped_n} samples clamped at ±full-scale, peak={ev['peak']}; warning: {ev['warning']}", flush=True)

    def test_06_log_format_contract(self):
        e = self._export(path=self.up_small, gain=24.0, master=-24.0, label="v025:logfmt")
        self.assertRegex(e["log"], r"音轨\s*1\s*条", f"log should report track count: {e['log'][-400:]}")
        self.assertRegex(e["log"], r"增益\s*\+24\.0\s*dB", f"log missing 增益 +24.0 dB: {e['log'][-400:]}")
        self.assertRegex(e["log"], r"主增益\s*-24\.0\s*dB", f"log missing 主增益 -24.0 dB: {e['log'][-400:]}")
        self.assertIn("导出完成", e["log"])
        self.assertRegex(e["log"], r"混音峰值", "log should include the peak line")
        # 24 - 24 = 0 dB net -> RMS back to base level; no clipping
        self.assertAlmostEqual(e["rms"], 0.05 / math.sqrt(2.0), delta=0.002, msg="gain +24 with master -24 should net 0 dB")
        self.evidence["logfmt"] = {"gain_plus24_master_minus24_rms": round(e["rms"], 6)}
        print(f"[evidence] log format: 音轨 1 条 / 增益 +24.0 dB / 主增益 -24.0 dB / 混音峰值 / 导出完成; net +24-24 RMS={e['rms']:.5f}", flush=True)


def re_escape_gain(g: float) -> str:
    return f"增益\\s*{g:+.1f}\\s*dB".replace("+", "\\+")


if __name__ == "__main__":
    unittest.main(verbosity=2)
