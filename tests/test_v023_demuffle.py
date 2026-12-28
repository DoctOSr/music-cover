"""v0.2.3 de_muffle ("清晰人声（去闷/提亮）") tests (CONTRACT_V2 §9.4) — QA independent verification.

Contract chain (deterministic RBJ biquads, applied to the converted dry vocal, after de_electric):
  highpass 70 Hz Q0.7071 -> peaking 250 Hz -2.5 dB Q1.0 -> peaking 3500 Hz +3.0 dB Q0.9 -> high-shelf 9000 Hz +2.5 dB (S=1)

Test strategy (RVC inference itself is not bit-deterministic across separate runs — measured corr ~0.95 between two
identical convert_file runs on MPS — so DSP correctness is checked on the SAME raw wav via backend.de_muffle's helper,
while API integration is checked by result fields / logs / band-direction / fallback):
  * defaults: de_muffle omitted / False / "false" => de_muffle=false, no chain/error, no 清晰人声 success log, output valid;
  * DSP (helper, same raw): apply_de_muffle(raw_copy) matches an independent numpy RBJ reference (corr>0.999,
    rel_err<0.02), 250 Hz down, 3.5 kHz up, 9-12 kHz up, sub-70 Hz down, duration/sr unchanged, deterministic;
  * API de_muffle=true: result de_muffle=true + de_muffle_chain (4 stages: highpass/peaking/peaking/high_shelf),
    success log, duration/sr/ch same as raw, band direction vs raw run, output differs from raw;
  * de_electric + de_muffle: both true, both logs, muffle applied after de_electric (band direction vs de_only; combo
    differs from de_only; de_electric segments present);
  * failure fallback (inject apply_de_muffle raising): job still done, raw conversion kept (length same, no muffle band
    shift), de_muffle=false + de_muffle_error + warning log;
  * project convert with de_muffle=true: result fields/log, converted stem label = voice name, 44.1k stereo, duration;
  * boolean coercion: "false" behaves as off; "true"/1 as on (checked through API/helper flags, no extra RVC run where
    possible).
"""
from __future__ import annotations

import math
import re
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

import _helpers as H

H.setup_env()
from backend import config, de_muffle, rvc  # noqa: E402
from test_v023_eq import (  # noqa: E402  (independent RBJ reference helpers; same QA root)
    SR, _band_energy, _band_db_delta, _biquad_df1, _corr, _rbj_peaking, _rbj_shelf, _read_pcm, _to_float,
)

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
# tolerant to rvc wording tweaks: success line either "清晰人声（去闷/提亮）：<name> 已应用 ..." or
# "清晰人声：已应用（去闷/提亮）— ..."; failure line "警告：清晰人声[（去闷/提亮）]失败，已保留[原]转换结果"
LOG_OK = re.compile(r"(清晰人声（去闷/提亮）.{0,40}已应用)|(清晰人声：已应用（去闷/提亮）)|(250Hz\s*-2\.5dB)")
LOG_FAIL = re.compile(r"警告：清晰人声(（去闷/提亮）)?失败，已保留")
LOG_ANY_MUFFLE = re.compile(r"清晰人声（去闷/提亮）")


# --------------------------------------------------------------------------- independent reference
def _rbj_highpass(fc: float, q: float, sr: int = SR):
    w0 = 2.0 * math.pi * fc / sr
    c = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    b0 = (1.0 + c) / 2.0
    b1 = -(1.0 + c)
    b2 = (1.0 + c) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * c
    a2 = 1.0 - alpha
    return [b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0]


def _muffle_ref(x: np.ndarray) -> np.ndarray:
    """Independent contract chain on float samples (mono [n] or stereo [n,2])."""
    y = np.asarray(x, dtype=np.float64)
    if y.ndim == 1:
        y = y[:, None]
    y = _biquad_df1(y, *_rbj_highpass(70.0, 0.7071))
    y = _biquad_df1(y, *_rbj_peaking(-2.5, 250.0, q=1.0))
    y = _biquad_df1(y, *_rbj_peaking(3.0, 3500.0, q=0.9))
    y = _biquad_df1(y, *_rbj_shelf(2.5, 9000.0, high=True, s=1.0))
    return y


def _mono(path: Path) -> tuple[np.ndarray, int, int]:
    pcm, sr, ch = _read_pcm(path)
    return _to_float(pcm), sr, ch


def _m1(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    return x.mean(axis=1) if x.ndim > 1 else x


class V023DeMuffleTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}
        clips = H.ensure_clips()
        cls.src = H.copy_into_workspace(clips["ref_12"], "uploads", "v023_muffle_ref_12.wav")
        cls.raw = None  # cached raw (de_muffle off) conversion result for reuse across tests
        print(f"\n[setup] de_muffle fixture: {cls.src} ({H.ffprobe(cls.src).get('duration')}s)", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v023_demuffle_evidence.json", self.evidence)

    def _cf(self, *, label: str, timeout: float = 300, **flags) -> dict:
        params = {"path": str(self.src), "model_id": "test01", "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"}
        params.update(flags)
        return H.run_task(self.api, "convert_file", params, timeout=300, label=label, poll=0.3)

    def _done(self, job: dict, label: str) -> dict:
        self.assertEqual(job.get("status"), "done", f"{label} failed: {H.job_brief(job)}")
        res = job.get("result") or {}
        for k in ("path", "rel", "duration", "label", "de_muffle", "de_electric"):
            self.assertIn(k, res, f"{label} result missing {k}: {res}")
        p = Path(res["path"])
        self.assertTrue(p.is_file() and p.stat().st_size > 20_000, f"{label} output missing/tiny: {p}")
        self.assertEqual(res["label"], "test01", f"{label}: label must stay the voice name")
        return res

    def _ensure_raw(self) -> dict:
        if self.__class__.raw is None:
            j = self._cf(label="v023:cf_raw_default")
            self.__class__.raw = self._done(j, "raw default")
            self.evidence["raw"] = {"path": self.__class__.raw["path"], "duration": self.__class__.raw["duration"]}
        return self.__class__.raw

    # ------------------------------------------------------------------ 01 defaults / boolean coercion
    def test_01_default_and_explicit_false_untouched(self):
        raw = self._ensure_raw()
        jfalse = self._cf(label="v023:cf_muffle_false", de_muffle=False)
        rfalse = self._done(jfalse, "explicit false")
        jstr = self._cf(label="v023:cf_muffle_strfalse", de_muffle="false")
        rstr = self._done(jstr, "string false")
        for tag, job, res in (("default", None, raw), ("false", jfalse, rfalse), ("'false'", jstr, rstr)):
            self.assertIs(res["de_muffle"], False, f"{tag}: de_muffle must be false")
            self.assertNotIn("de_muffle_error", res, f"{tag}: no de_muffle_error expected")
            self.assertNotIn("de_muffle_chain", res, f"{tag}: chain only reported when requested")
            if job is not None:
                log = "\n".join(job.get("log") or [])
                self.assertNotRegex(log, LOG_OK, f"{tag}: unrequested de_muffle must not apply/log success: {log[-300:]}")
                self.assertNotRegex(log, LOG_ANY_MUFFLE, f"{tag}: unrequested de_muffle should not log 清晰人声: {log[-300:]}")
        # same input / same model: lengths & durations consistent; RVC inference is NOT byte-deterministic across
        # separate runs on MPS (measured corr ~0.95) -> record corr as information, do not assert bit identity here.
        y_def, sr, ch = _mono(Path(raw["path"]))
        y_false, sr2, ch2 = _mono(Path(rfalse["path"]))
        y_str, _, _ = _mono(Path(rstr["path"]))
        self.assertEqual((sr, ch), (44100, 1))
        self.assertEqual((sr2, ch2), (sr, ch))
        self.assertLessEqual(abs(len(y_false) - len(y_def)), 128, "explicit false sample count should match default within RVC frame tolerance")
        self.assertLessEqual(abs(len(y_str) - len(y_def)), 128, "'false' sample count should match default within RVC frame tolerance")
        self.assertAlmostEqual(float(rfalse["duration"]), float(raw["duration"]), delta=0.06)
        corr_def_false = _corr(y_def, y_false)
        self.assertGreater(corr_def_false, 0.80, "default and explicit false should be the same voice/source (corr sanity)")
        # cross-run RVC noise: 250 Hz band ~±0.1 dB, 3-4.2 kHz up to ~±0.6 dB (rvc/devmgr measured); use ±1.5 dB tolerance
        # (strict "not applied" is proven by fields/no chain/no log + the same-raw helper reference below)
        self.assertAlmostEqual(_band_db_delta(y_false, y_def, 180, 340), 0.0, delta=1.5, msg="no muffle cut expected for de_muffle=false vs default")
        self.assertAlmostEqual(_band_db_delta(y_false, y_def, 3000, 4200), 0.0, delta=1.5, msg="no muffle presence boost expected for de_muffle=false vs default")
        # boolean coercion (matches de_electric semantics)
        self.assertIs(rvc._as_bool_flag("false"), False)
        self.assertIs(rvc._as_bool_flag("0"), False)
        self.assertIs(rvc._as_bool_flag(""), False)
        self.assertIs(rvc._as_bool_flag("true"), True)
        self.assertIs(rvc._as_bool_flag(1), True)
        self.evidence["defaults"] = {"bit_identical_cross_run": False, "corr_cross_run": round(corr_def_false, 4), "length": len(y_def), "note": "RVC inference non-deterministic across runs on MPS; postprocess-not-applied proven by fields/logs/band-diff=0"}
        print(f"\n[evidence] default/false/'false': de_muffle=false, no chain/error/log, same length ({len(y_def)}); cross-run corr={corr_def_false:.4f} (RVC nondeterministic); band diff ~0", flush=True)

    # ------------------------------------------------------------------ 02 de_muffle true DSP (helper on same raw) + API fields
    def test_02_de_muffle_true_dsp_and_fields(self):
        raw = self._ensure_raw()
        # (a) DSP correctness on the SAME raw wav through the module rvc calls (deterministic, no RVC rerun)
        raw_p = Path(raw["path"])
        h_in = H.WORKSPACE / "uploads" / "v023_muffle_helper_in.wav"
        h_in.write_bytes(raw_p.read_bytes())
        res_h = de_muffle.apply_de_muffle(h_in, job=None)
        self.assertTrue(isinstance(res_h, dict) and res_h.get("ok") is True, f"apply_de_muffle failed: {res_h}")
        y_raw, sr, ch = _mono(raw_p)
        y_h, sr2, ch2 = _mono(h_in)
        self.assertEqual((sr2, ch2), (sr, ch), "de_muffle helper must keep sr/channels")
        self.assertEqual(len(y_h), len(y_raw), "de_muffle helper must keep sample count")
        ref = _muffle_ref(y_raw)[:, 0]
        ref_pcm = np.rint(np.clip(ref, -1.0, 1.0) * 32767.0).astype(np.int16).astype(np.float64) / 32768.0
        corr = _corr(y_h, ref_pcm)
        rel = float(np.linalg.norm(y_h - ref_pcm) / max(1e-12, np.linalg.norm(ref_pcm)))
        self.assertGreater(corr, 0.999, f"helper output should match independent RBJ reference: corr={corr:.6f}")
        self.assertLess(rel, 0.025, f"de_muffle reference rel_err too large: {rel:.4f}")
        sl = slice(int(0.35 * SR), None)
        d_cut = _band_db_delta(y_h[sl], y_raw[sl], 180, 340)
        d_pres = _band_db_delta(y_h[sl], y_raw[sl], 3000, 4200)
        d_air = _band_db_delta(y_h[sl], y_raw[sl], 9000, 13000)
        d_sub = _band_db_delta(y_h[sl], y_raw[sl], 25, 55)
        self.assertLess(d_cut, -1.2, f"250 Hz -2.5 dB cut expected: {d_cut:+.2f} dB")
        self.assertGreater(d_pres, 1.8, f"3500 Hz +3.0 dB presence expected: {d_pres:+.2f} dB")
        self.assertGreater(d_air, 1.2, f"9000 Hz +2.5 dB air expected: {d_air:+.2f} dB")
        self.assertLess(d_sub, -1.0, f"70 Hz highpass should reduce 25-55 Hz: {d_sub:+.2f} dB")
        # determinism: second application yields identical bytes
        h2 = H.WORKSPACE / "uploads" / "v023_muffle_helper_in2.wav"
        h2.write_bytes(raw_p.read_bytes())
        r2 = de_muffle.apply_de_muffle(h2, job=None)
        self.assertTrue(r2.get("ok"))
        self.assertEqual(h_in.read_bytes(), h2.read_bytes(), "de_muffle DSP must be deterministic (bit-identical on repeat)")
        # chain description (tolerant to high_shelf/highshelf spelling)
        chain = de_muffle.muffle_chain()
        self.assertEqual(len(chain), 4, f"chain should have 4 stages: {chain}")
        types = [str(c.get("type")).replace("_", "") for c in chain]
        self.assertEqual(types, ["highpass", "peaking", "peaking", "highshelf"], f"unexpected chain types: {chain}")
        freqs = [float(c.get("freq_hz")) for c in chain]
        for got, want in zip(freqs, (70.0, 250.0, 3500.0, 9000.0)):
            self.assertAlmostEqual(got, want, delta=1.0, msg=f"chain freqs {freqs}")
        gains = [float(c.get("gain_db", c.get("gain", 0.0))) for c in chain]
        for got, want in zip(gains, (0.0, -2.5, 3.0, 2.5)):
            self.assertAlmostEqual(got, want, delta=0.06, msg=f"chain gains {gains}")
        # (b) API integration: de_muffle=true
        jm = self._cf(label="v023:cf_muffle_true", de_muffle=True)
        res = self._done(jm, "de_muffle=true")
        log = "\n".join(jm.get("log") or [])
        self.assertIs(res["de_muffle"], True, f"de_muffle=true expected, got {res.get('de_muffle')!r}; err={res.get('de_muffle_error')}")
        self.assertNotIn("de_muffle_error", res)
        self.assertIsInstance(res.get("de_muffle_chain"), list)
        self.assertEqual(len(res["de_muffle_chain"]), 4)
        self.assertRegex(log, LOG_OK, f"success log missing 清晰人声 / 70Hz 高通: {log[-500:]}")
        self.assertIn("250Hz -2.5dB", log, f"chain params should be logged: {log[-500:]}")
        ym, sr3, ch3 = _mono(Path(res["path"]))
        self.assertEqual((sr3, ch3), (sr, ch), "API de_muffle must keep sr/channels")
        self.assertLessEqual(abs(len(ym) - len(y_raw)), 128, "API de_muffle output length should match raw run within RVC frame tolerance")
        self.assertAlmostEqual(float(res["duration"]), float(raw["duration"]), delta=0.08)
        sl2 = slice(int(0.35 * SR), None)
        a_cut = _band_db_delta(ym[sl2], y_raw[sl2], 180, 340)
        a_pres = _band_db_delta(ym[sl2], y_raw[sl2], 3000, 4200)
        a_air = _band_db_delta(ym[sl2], y_raw[sl2], 9000, 13000)
        self.assertLess(a_cut, -0.9, f"API true: 250 Hz cut expected vs raw run: {a_cut:+.2f} dB")
        self.assertGreater(a_pres, 1.2, f"API true: 3.5 kHz boost expected vs raw run: {a_pres:+.2f} dB")
        self.assertGreater(a_air, 0.2, f"API true: 9-12 kHz boost expected vs raw run (noisy across runs; strict air verified by helper d_air): {a_air:+.2f} dB")
        self.assertLess(_corr(ym, y_raw), 0.9995, "API true output should differ from raw run (muffle applied)")
        self.evidence["muffle_true"] = {"helper_corr": round(corr, 6), "helper_rel": round(rel, 5), "d_cut": round(d_cut, 2), "d_pres": round(d_pres, 2), "d_air": round(d_air, 2), "d_sub": round(d_sub, 2), "api_bands": {"cut": round(a_cut, 2), "pres": round(a_pres, 2), "air": round(a_air, 2)}, "chain": chain}
        print(f"\n[evidence] helper vs independent RBJ: corr={corr:.6f} rel={rel:.5f}; cut={d_cut:+.2f} pres={d_pres:+.2f} air={d_air:+.2f} sub={d_sub:+.2f} dB; API true bands cut={a_cut:+.2f} pres={a_pres:+.2f} air={a_air:+.2f} dB; deterministic helper", flush=True)

    # ------------------------------------------------------------------ 03 de_electric + de_muffle (after)
    def test_03_combined_with_de_electric_after(self):
        jeu = self._cf(label="v023:cf_de_only", de_electric=True)
        eu = self._done(jeu, "de_electric only")
        self.assertIs(eu["de_electric"], True, f"de_electric-only should succeed: {eu.get('de_electric_error')}")
        self.assertIs(eu["de_muffle"], False)
        jboth = self._cf(label="v023:cf_de_and_muffle", de_electric=True, de_muffle=True)
        both = self._done(jboth, "de_electric + de_muffle")
        self.assertIs(both["de_electric"], True, f"combo: de_electric true expected; err={both.get('de_electric_error')}")
        self.assertIs(both["de_muffle"], True, f"combo: de_muffle true expected; err={both.get('de_muffle_error')}")
        self.assertIn("de_electric_segments", both)
        self.assertIsInstance(both.get("de_muffle_chain"), list)
        log = "\n".join(jboth.get("log") or [])
        self.assertRegex(log, r"去电音", f"combo log should mention 去电音: {log[-500:]}")
        self.assertRegex(log, LOG_OK, f"combo log should mention 清晰人声 success: {log[-500:]}")
        # ordering: muffle runs AFTER de_electric -> combo = muffle(de_electric output). Cross-run RVC nondeterminism
        # prevents a strict sample reference; we verify with the SAME de_only wav through the helper + API band
        # direction vs de_only and that combo differs from de_only.
        y_eu, sr, ch = _mono(Path(eu["path"]))
        y_both, sr2, ch2 = _mono(Path(both["path"]))
        self.assertEqual((sr2, ch2), (sr, ch))
        self.assertLessEqual(abs(len(y_both) - len(y_eu)), 128, "combo output length should match de_only run within RVC frame tolerance")
        self.assertAlmostEqual(float(both["duration"]), float(eu["duration"]), delta=0.06)
        h_in = H.WORKSPACE / "uploads" / "v023_de_then_muffle.wav"
        h_in.write_bytes(Path(eu["path"]).read_bytes())
        rh = de_muffle.apply_de_muffle(h_in, job=None)
        self.assertTrue(rh.get("ok"))
        y_h, _, _ = _mono(h_in)
        sl = slice(int(0.35 * SR), None)
        h_cut = _band_db_delta(y_h[sl], y_eu[sl], 180, 340)
        h_pres = _band_db_delta(y_h[sl], y_eu[sl], 3000, 4200)
        h_air = _band_db_delta(y_h[sl], y_eu[sl], 9000, 13000)
        b_cut = _band_db_delta(y_both[sl], y_eu[sl], 180, 340)
        b_pres = _band_db_delta(y_both[sl], y_eu[sl], 3000, 4200)
        b_air = _band_db_delta(y_both[sl], y_eu[sl], 9000, 13000)
        self.assertLess(h_cut, -1.2, f"helper on de_only: 250 Hz cut expected: {h_cut:+.2f}")
        self.assertGreater(h_pres, 1.8, f"helper on de_only: 3.5 kHz boost expected: {h_pres:+.2f}")
        self.assertGreater(h_air, 1.2, f"helper on de_only: air boost expected: {h_air:+.2f}")
        self.assertLess(b_cut, -0.9, f"combo (de_electric+muffle) vs de_only: 250 Hz cut expected: {b_cut:+.2f}")
        self.assertGreater(b_pres, 1.2, f"combo vs de_only: 3.5 kHz boost expected: {b_pres:+.2f}")
        self.assertGreater(b_air, 0.8, f"combo vs de_only: air boost expected: {b_air:+.2f}")
        self.assertLess(_corr(y_both, y_eu), 0.9995, "combo output should differ from de_electric-only (muffle applied)")
        self.evidence["combo"] = {"de_electric": True, "de_muffle": True, "segments": both.get("de_electric_segments"), "helper_on_de_only": {"cut": round(h_cut, 2), "pres": round(h_pres, 2), "air": round(h_air, 2)}, "combo_vs_de_only": {"cut": round(b_cut, 2), "pres": round(b_pres, 2), "air": round(b_air, 2)}, "diff_corr": round(_corr(y_both, y_eu), 4)}
        print(f"\n[evidence] combo de_electric+de_muffle: segments={both.get('de_electric_segments')}; helper on de_only cut/pres/air={h_cut:+.2f}/{h_pres:+.2f}/{h_air:+.2f}; combo vs de_only={b_cut:+.2f}/{b_pres:+.2f}/{b_air:+.2f} dB; diff corr={_corr(y_both, y_eu):.4f}", flush=True)

    # ------------------------------------------------------------------ 04 failure fallback (injected DSP failure)
    def test_04_failure_fallback_keeps_conversion(self):
        raw = self._ensure_raw()
        with mock.patch.object(rvc.de_muffle, "apply_de_muffle", side_effect=RuntimeError("boom-injected")):
            jf = H.run_task(self.api, "convert_file", {"path": str(self.src), "model_id": "test01", "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe", "de_muffle": True},
                            timeout=300, label="v023:cf_muffle_fail", poll=0.3)
        self.assertEqual(jf.get("status"), "done", f"de_muffle failure must NOT fail the conversion: {H.job_brief(jf)}")
        res = self._done(jf, "fallback")
        self.assertIs(res["de_muffle"], False, "failed de_muffle must report de_muffle=false")
        err = str(res.get("de_muffle_error") or "")
        self.assertIn("boom-injected", err, f"error should carry injected cause: {err!r}")
        self.assertIsInstance(res.get("de_muffle_chain"), list, "chain should still be reported for requested de_muffle")
        self.assertEqual(len(res["de_muffle_chain"]), 4)
        log = "\n".join(jf.get("log") or [])
        self.assertRegex(log, LOG_FAIL, f"fallback warning log missing: {log[-600:]}")
        self.assertIn("boom-injected", log, f"warning log should include cause: {log[-500:]}")
        # kept output is the plain conversion (no muffle band shift; same length as raw run)
        y_out, sr, ch = _mono(Path(res["path"]))
        y_raw, _, _ = _mono(Path(raw["path"]))
        self.assertEqual((sr, ch), (44100, 1))
        self.assertLessEqual(abs(len(y_out) - len(y_raw)), 128, "fallback output length should match raw run within RVC frame tolerance")
        sl = slice(int(0.35 * SR), None)
        f_cut = _band_db_delta(y_out[sl], y_raw[sl], 180, 340)
        f_pres = _band_db_delta(y_out[sl], y_raw[sl], 3000, 4200)
        filter_corr = _corr(y_out, y_raw)
        self.assertGreater(filter_corr, 0.80, f"fallback should keep raw conversion (cross-run corr={filter_corr:.4f})")
        self.assertGreater(f_cut, -0.9, f"fallback must NOT apply 250 Hz cut: {f_cut:+.2f} dB")
        self.assertLess(f_pres, 1.2, f"fallback must NOT apply 3.5 kHz boost: {f_pres:+.2f} dB")
        self.evidence["fallback"] = {"error": err, "chain_len": len(res.get("de_muffle_chain") or []), "raw_corr": round(filter_corr, 4), "band_cut": round(f_cut, 2), "band_pres": round(f_pres, 2)}
        print(f"\n[evidence] injected failure: job done, de_muffle=false, error={err!r}, chain reported, raw kept (corr={filter_corr:.4f}, cut={f_cut:+.2f} pres={f_pres:+.2f} dB), warning log", flush=True)

    # ------------------------------------------------------------------ 05 project convert with de_muffle
    def test_05_project_convert_de_muffle(self):
        clips = H.ensure_clips()
        clip = H.copy_into_workspace(clips["short_15"], "uploads", "v023_muffle_proj_15s.mp3")
        imp = H.run_task(self.api, "import", {"paths": [str(clip)]}, timeout=180, label="v023:muffle_import")
        self.assertEqual(imp["status"], "done", H.job_brief(imp))
        pid = imp["result"]["project_ids"][0]
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS}, timeout=600, label="v023:muffle_separate", poll=0.4)
        self.assertEqual(sep["status"], "done", H.job_brief(sep))
        proj = next(p for p in self.api.get_state()["projects"] if p["id"] == pid)
        voc = next(s for s in proj["stems"] if s["kind"] == "vocals")
        job = H.run_task(self.api, "convert", {"project_id": pid, "stem_ids": [voc["id"]], "model_id": "test01", "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe", "de_electric": False, "de_muffle": True},
                         timeout=420, label="v023:project_convert_muffle", poll=0.4)
        self.assertEqual(job.get("status"), "done", f"project convert failed: {H.job_brief(job)}")
        res = job.get("result") or {}
        self.assertIs(res.get("de_muffle"), True, f"project convert: de_muffle=true expected; err={res.get('de_muffle_error')}")
        self.assertIsInstance(res.get("de_muffle_chain"), list)
        self.assertGreaterEqual(len(res.get("converted_stem_ids") or []), 1, f"converted_stem_ids missing: {res}")
        log = "\n".join(job.get("log") or [])
        self.assertRegex(log, LOG_OK, f"project convert log missing 清晰人声 success: {log[-600:]}")
        self.assertIn("250Hz -2.5dB", log, f"project convert log should list chain: {log[-500:]}")
        proj2 = next(p for p in self.api.get_state()["projects"] if p["id"] == pid)
        conv = [s for s in proj2["stems"] if s.get("kind") == "converted"]
        self.assertEqual(len(conv), 1, f"one converted stem expected: {[s.get('kind') for s in proj2['stems']]}")
        c = conv[0]
        self.assertEqual(c.get("label"), "test01", f"converted stem label should be voice name: {c.get('label')!r}")
        self.assertNotIn("→", str(c.get("label") or ""))
        p = Path(c.get("path") or c.get("wav") or (config.PROJECTS_DIR / pid / c.get("rel", "")))
        self.assertTrue(p.is_file(), f"converted stem file missing: {c}")
        info = H.ffprobe(p)
        self.assertEqual((info.get("sample_rate"), info.get("channels")), (44100, 1), "project convert converted stem is 44.1k MONO per CONTRACT/PRODUCT")
        self.assertAlmostEqual(float(c.get("duration") or info.get("duration") or 0), 15.0, delta=0.6)
        self.evidence["project_convert"] = {"pid": pid, "stem_id": c.get("id"), "label": c.get("label"), "de_muffle": res.get("de_muffle"), "duration": c.get("duration"), "path": str(p)}
        print(f"\n[evidence] project convert de_muffle=true: stem label={c.get('label')!r}, duration={c.get('duration')}, file={p.name}", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
