"""v0.2.1 incremental backend tests: converted-track naming (model name) + optional de_electric post-processing.

Covers (CONTRACT_V2 §5/§6.7, docs/DE_ELECTRIC.md):
- convert (project) and convert_file labels = model/voice name (no "源人声 → 模型" prefix); model_label/model_id/
  source_stem_id preserved; TASKS unchanged; version recorded.
- de_electric omitted/false: no repair; true: output exists, same duration/sample-rate/length, measurable difference
  vs the non-repaired output, de_electric=true + de_electric_segments>0 in result, log mentions the repair;
  both convert and convert_file support it.
- failure fallback: conversion kept + readable warning + de_electric=false/de_electric_error (injected failure).
- legacy workspace data compatibility at the backend boundary (old label "人声 → test01" with model_label kept).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
MODEL = "test01"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load_mono(path: Path) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(path), always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    return data.astype(np.float32), int(sr)


def highpass_rms(x: np.ndarray) -> float:
    """First-difference RMS as a cheap high-frequency energy proxy (44.1k signal)."""
    if len(x) < 3:
        return 0.0
    d = np.diff(x)
    return float(np.sqrt(np.mean(d * d)))


class V021Test(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        cls.clip = H.copy_into_workspace(clips["short_15"], "uploads", "v021_vocal_15s.mp3")
        cls.imp = H.run_task(cls.api, "import", {"paths": [str(cls.clip)]}, timeout=180, label="v021:import")
        assert cls.imp["status"] == "done", H.job_brief(cls.imp)
        cls.pid = cls.imp["result"]["project_ids"][0]
        cls.pdir = config.PROJECTS_DIR / cls.pid
        sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS}, timeout=600, label="v021:separate_15s", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        st = cls.api.get_state()
        proj = next(p for p in st["projects"] if p["id"] == cls.pid)
        cls.vocals = cls.pdir / next(s["rel"] for s in proj["stems"] if s["kind"] == "vocals")
        cls.model = next(m for m in st["models"] if m["id"] == MODEL)
        cls.ckpt_id = cls.model["active_checkpoint_id"]
        cls.stem_id = next(s["id"] for s in proj["stems"] if s["kind"] == "vocals")
        cls.evidence: dict = {}
        cls.result_keys_seen: dict = {}
        print(f"\n[setup] project={cls.pid} vocals={cls.vocals.name} ({H.duration(cls.vocals)}s) ckpt={cls.ckpt_id} version={st['version']}", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v021_evidence.json", self.evidence)

    def _project(self, pid: str | None = None) -> dict:
        return self.api.get_project(pid or self.pid)

    def _converted(self, proj: dict | None = None) -> list[dict]:
        p = proj or self._project()
        return [s for s in p.get("stems", []) if s.get("kind") == "converted"]

    def _after(self, path: Path | None = None) -> np.ndarray:
        return H.ffprobe(path or self.vocals)

    def _run_convert_file(self, de: bool | None, label: str, timeout: float = 600) -> tuple[dict, dict]:
        params = {"path": str(self.vocals), "model_id": MODEL, "checkpoint_id": self.ckpt_id,
                  "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"}
        if de is not None:
            params["de_electric"] = de
        job = H.run_task(self.api, "convert_file", params, timeout=timeout, label=label, poll=0.3)
        self.assertJobDone(job, label=label, log=False)
        self.result_keys_seen.setdefault("convert_file", sorted(job["result"].keys()))
        return job, job["result"]

    # ------------------------------------------------------------------ 01
    def test_01_tasks_version_and_convert_label_is_model_name(self):
        st = self.state()
        self.assertEqual(len(st["tasks"]), 9, f"TASKS must stay 9 (no new task for de_electric): {sorted(st['tasks'])}")
        self.assertIn("convert", st["tasks"])
        self.assertIn("convert_file", st["tasks"])
        self.assertRegex(st["version"], r"^0\.2\.\d+$", f"version should stay 0.2.x: {st['version']!r}")
        self.evidence["version"] = st["version"]
        # project convert, de_electric omitted (default off)
        job = H.run_task(self.api, "convert", {"project_id": self.pid, "stem_ids": [self.stem_id],
                                                "model_id": MODEL, "checkpoint_id": self.ckpt_id,
                                                "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"},
                         timeout=600, label="v021:convert_default", poll=0.3)
        self.assertJobDone(job, label="v021:convert_default", log=False)
        self.result_keys_seen.setdefault("convert", sorted((job.get("result") or {}).keys()))
        conv = self._converted()
        self.assertTrue(conv, f"no converted stem after convert: {[(s['kind'], s.get('label')) for s in self._project()['stems']]}")
        stem = conv[-1]
        self.assertEqual(stem["label"], MODEL, f"converted label must be the voice/model name {MODEL!r}, got {stem['label']!r}")
        self.assertNotIn("→", stem["label"], f"converted label must not contain '源人声 → 模型': {stem['label']!r}")
        self.assertEqual(stem.get("model_label"), MODEL, f"model_label must stay {MODEL}: {stem.get('model_label')!r}")
        self.assertEqual(stem.get("model_id"), MODEL)
        self.assertEqual(stem.get("source_stem_id"), self.stem_id, "source_stem_id must be preserved for relation display")
        out = self.pdir / stem["rel"]
        self.assertTrue(out.is_file(), f"converted file missing: {out}")
        info = H.ffprobe(out)
        self.assertEqual(info.get("sample_rate"), 44100)
        self.assertAlmostEqual(info.get("duration", 0), H.duration(self.vocals), delta=0.25)
        # default de_electric must be OFF (falsy flag, no repaired segments)
        de = job.get("result") or {}
        self.assertIn(de.get("de_electric", False), (False, None), f"default de_electric must be off: { {k: de.get(k) for k in de if 'electric' in k} }")
        self.assertIn(de.get("de_electric_segments", 0) or 0, (0, None), f"default should repair 0 segments: {de.get('de_electric_segments')}")
        self.evidence["convert_default"] = {"label": stem["label"], "model_label": stem.get("model_label"), "result": {k: de.get(k) for k in de if "electric" in k}}
        print(f"\n[evidence] convert default: label={stem['label']!r} model_label={stem.get('model_label')!r} result_electric={{k:v for k,v in de.items() if 'electric' in k}}", flush=True)

    # ------------------------------------------------------------------ 02
    def test_02_convert_file_naming_and_de_electric_behavior(self):
        # (a) default (de_electric omitted) -> false output
        job0, res0 = self._run_convert_file(None, "v021:convert_file_default")
        self.assertEqual(res0["label"], MODEL, f"convert_file label must be model name {MODEL!r}, got {res0['label']!r}")
        self.assertNotIn("→", str(res0.get("label", "")))
        p0 = Path(res0["path"])
        self.assertTrue(p0.is_file())
        info0 = H.ffprobe(p0)
        self.assertEqual(info0.get("sample_rate"), 44100)
        self.assertIn(info0.get("channels"), (1, 2))
        x0, sr0 = load_mono(p0)
        self.assertEqual(sr0, 44100)
        self.assertFalse(bool(res0.get("de_electric", False)), f"default convert_file must have de_electric off: {res0.get('de_electric')}")
        self.assertIn(res0.get("de_electric_segments", 0) or 0, (0, None))
        # (b) de_electric=true -> repaired output
        job1, res1 = self._run_convert_file(True, "v021:convert_file_de_on")
        self.assertEqual(res1["label"], MODEL, f"convert_file label with de_electric must still be {MODEL!r}: {res1['label']!r}")
        p1 = Path(res1["path"])
        self.assertTrue(p1.is_file())
        self.assertNotEqual(p1.resolve(), p0.resolve(), "second convert_file must not overwrite first output")
        info1 = H.ffprobe(p1)
        self.assertEqual(info1.get("sample_rate"), 44100, f"de_electric output sample rate changed: {info1}")
        self.assertEqual(info1.get("channels"), info0.get("channels"), "de_electric must keep channel layout")
        self.assertAlmostEqual(info1.get("duration", 0), info0.get("duration", 0), delta=0.05,
                               msg=f"de_electric must keep duration: {info1.get('duration')} vs {info0.get('duration')}")
        x1, sr1 = load_mono(p1)
        self.assertEqual(sr1, 44100)
        self.assertLessEqual(abs(len(x1) - len(x0)), int(0.02 * sr0) + 2048, f"de_electric must keep sample length: {len(x1)} vs {len(x0)}")
        self.assertIn(res1.get("de_electric"), (True,), f"result.de_electric must be True when repaired: {res1.get('de_electric')!r}")
        segs = int(res1.get("de_electric_segments") or 0)
        self.assertGreater(segs, 0, f"expected de_electric_segments > 0 on real 15s vocal, got {segs}; result={ {k: res1.get(k) for k in res1 if 'electric' in k} }")
        # measurable difference: waveform diff + high-frequency band diff (repair replaces >1.5k in S/SH segments)
        n = min(len(x0), len(x1))
        d = x1[:n] - x0[:n]
        diff_rms = float(np.sqrt(np.mean(d * d)))
        base_rms = float(np.sqrt(np.mean(x0[:n] ** 2)))
        hp0, hp1 = highpass_rms(x0[:n]), highpass_rms(x1[:n])
        hp_diff = abs(hp1 - hp0) / max(hp0, 1e-9)
        self.assertGreater(diff_rms, 1e-5, f"de_electric output identical to non-repaired output (diff_rms={diff_rms:.2e})")
        self.assertGreater(diff_rms / max(base_rms, 1e-9), 1e-4, f"de_electric difference too small: diff/base={diff_rms / max(base_rms, 1e-9):.2e}")
        # localized: difference should be concentrated in the repaired segments (not a global gain/fade change)
        self.assertGreater(hp_diff, 0.002, f"high-frequency energy did not change measurably (hp0={hp0:.5f}, hp1={hp1:.5f})")
        log_txt = "\n".join(job1.get("log") or [])
        self.assertIn("去电音", log_txt, f"job log should mention 去电音 repair: {log_txt[-400:]}")
        self.evidence["convert_file"] = {
            "default": {"label": res0["label"], "de_electric": res0.get("de_electric"), "segments": res0.get("de_electric_segments"),
                        "path": str(p0), "duration": info0.get("duration"), "size": info0.get("size")},
            "de_on": {"label": res1["label"], "de_electric": res1.get("de_electric"), "segments": segs,
                      "path": str(p1), "duration": info1.get("duration"), "size": info1.get("size"),
                      "diff_rms": round(diff_rms, 6), "base_rms": round(base_rms, 6), "hp_diff_rel": round(float(hp_diff), 5),
                      "log_tail": [ln for ln in (job1.get("log") or []) if "电音" in ln or "S/SH" in ln or "sibilant" in ln][-4:]},
            "result_keys": self.result_keys_seen.get("convert_file"),
            "elapsed": {"default": job0["_elapsed"], "de_on": job1["_elapsed"]},
        }
        print(f"\n[evidence] convert_file: label={res1['label']!r} de={res1.get('de_electric')} segments={segs} "
              f"dur {info0.get('duration')}->{info1.get('duration')} diff_rms={diff_rms:.5f} hp_diff={hp_diff:.4f} "
              f"elapsed default={job0['_elapsed']}s on={job1['_elapsed']}s", flush=True)

    # ------------------------------------------------------------------ 03
    def test_03_convert_project_with_de_electric(self):
        before = self._converted()
        self.assertTrue(before, "test_01 must have created a converted stem")
        old_rel = before[-1]["rel"]
        old_path = self.pdir / old_rel
        old_hash = sha(old_path) if old_path.is_file() else None
        job = H.run_task(self.api, "convert", {"project_id": self.pid, "stem_ids": [self.stem_id],
                                                "model_id": MODEL, "checkpoint_id": self.ckpt_id,
                                                "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
                                                "de_electric": True},
                         timeout=600, label="v021:convert_de_on", poll=0.3)
        self.assertJobDone(job, label="v021:convert_de_on", log=False)
        conv = self._converted()
        self.assertTrue(conv)
        stem = conv[-1]
        self.assertEqual(stem["label"], MODEL, f"converted label must remain model name {MODEL!r} with de_electric: {stem['label']!r}")
        self.assertNotIn("→", stem["label"])
        self.assertEqual(stem.get("model_label"), MODEL)
        out = self.pdir / stem["rel"]
        self.assertTrue(out.is_file(), f"converted file missing: {out}")
        info = H.ffprobe(out)
        self.assertEqual(info.get("sample_rate"), 44100)
        self.assertAlmostEqual(info.get("duration", 0), H.duration(self.vocals), delta=0.25)
        res = job.get("result") or {}
        self.assertIn(res.get("de_electric"), (True,), f"convert result.de_electric must be True: {res.get('de_electric')!r} (keys={sorted(res.keys())})")
        segs = int(res.get("de_electric_segments") or 0)
        self.assertGreater(segs, 0, f"convert de_electric_segments expected > 0, got {segs}")
        log_txt = "\n".join(job.get("log") or [])
        self.assertIn("去电音", log_txt, f"convert log should mention 去电音: {log_txt[-300:]}")
        # repaired output differs from the earlier default conversion (same rel name may be replaced in place)
        x_new, _ = load_mono(out)
        hp_new = highpass_rms(x_new)
        self.evidence["convert_de_on"] = {"label": stem["label"], "segments": segs, "de_electric": res.get("de_electric"),
                                          "rel": stem["rel"], "old_hash_changed": (old_hash != sha(out)) if old_hash else None,
                                          "hp_new": round(float(hp_new), 6), "elapsed": job["_elapsed"],
                                          "result": {k: res.get(k) for k in res if "electric" in k}}
        print(f"\n[evidence] convert de_electric=true: label={stem['label']!r} segments={segs} hp_new={hp_new:.5f} elapsed={job['_elapsed']}s result_electric={ {k: res.get(k) for k in res if 'electric' in k} }", flush=True)

    # ------------------------------------------------------------------ 04
    def test_04_de_electric_failure_falls_back_keep_conversion(self):
        """Injected de_electric failure: conversion must still succeed, with readable warning + de_electric=false."""
        import importlib

        rvc = importlib.import_module("backend.rvc")
        de_mod = importlib.import_module("backend.de_electric")
        # Implementation documents the patchable seam: rvc.de_electric.apply_de_electric (best-effort wrapper
        # _postprocess_de_electric catches exceptions and keeps the plain conversion).
        self.assertTrue(hasattr(de_mod, "apply_de_electric"), "backend.de_electric.apply_de_electric missing")
        self.assertIs(getattr(rvc, "de_electric", None), de_mod, "rvc.de_electric should be the backend.de_electric module")
        orig_fn = de_mod.apply_de_electric
        patched = [("de_electric.apply_de_electric", orig_fn)]

        def _boom(*a, **k):
            raise RuntimeError("QA injected de_electric failure")

        de_mod.apply_de_electric = _boom
        self.evidence["de_electric_symbols"] = [n for n in dir(rvc) if "electric" in n.lower() or "sibilant" in n.lower()]
        self.evidence["injected"] = ["de_electric.apply_de_electric"]
        try:
                job, res = self._run_convert_file(True, "v021:convert_file_de_fail_fallback")
                out = Path(res["path"])
                self.assertTrue(out.is_file() and out.stat().st_size > 50_000, f"conversion output must be kept on de_electric failure: {out}")
                info = H.ffprobe(out)
                self.assertEqual(info.get("sample_rate"), 44100)
                self.assertAlmostEqual(info.get("duration", 0), H.duration(self.vocals), delta=0.3)
                self.assertIn(res.get("de_electric", False), (False, None), f"failed de_electric must be reported as false: {res.get('de_electric')!r}")
                self.assertTrue(str(res.get("de_electric_error") or "").strip(), f"result must carry readable de_electric_error: {res.get('de_electric_error')!r}")
                self.assertIn("QA injected de_electric failure", str(res.get("de_electric_error")))
                log_txt = "\n".join(job.get("log") or [])
                self.assertRegex(log_txt, r"去电音.*(失败|保留)|警告|warning|de_electric", f"job log should warn about the failed repair: {log_txt[-500:]}")
                self.evidence["fallback"] = {"injected": [p[0] for p in patched], "label": res.get("label"), "de_electric": res.get("de_electric"),
                                             "error": res.get("de_electric_error"), "out_duration": info.get("duration"),
                                             "log_warn": [ln for ln in (job.get("log") or []) if "电音" in ln][-3:]}
                print(f"\n[evidence] de_electric failure fallback: injected={[p[0] for p in patched]} de_electric={res.get('de_electric')!r} error={str(res.get('de_electric_error'))[:100]!r} out_ok={out.stat().st_size}B", flush=True)
        finally:
            try:
                de_mod.apply_de_electric = orig_fn
            except Exception:
                pass

    # ------------------------------------------------------------------ 05
    def test_05_legacy_data_compat_at_backend_boundary(self):
        """Old workspace data (label '人声 → test01' + model_label) must keep working: get_state/get_project/export_mix."""
        src = self.pdir
        legacy_id = "p_1e6ac001"
        dst = config.PROJECTS_DIR / legacy_id
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        pj = json.loads((dst / "project.json").read_text("utf-8"))
        pj["id"] = legacy_id
        pj["name"] = "旧数据兼容项目"
        for s in pj.get("stems", []):
            if s.get("kind") == "converted":
                s["label"] = f"人声 → {s.get('model_label') or MODEL}"  # v0.2 old label format
        (dst / "project.json").write_text(json.dumps(pj, ensure_ascii=False, indent=2), "utf-8")
        try:
            proj = self.api.get_project(legacy_id)
            self.assertIsNotNone(proj)
            conv = [s for s in proj["stems"] if s.get("kind") == "converted"]
            self.assertTrue(conv)
            self.assertIn("→", conv[-1]["label"], "legacy label should be preserved as stored in project.json")
            self.assertEqual(conv[-1].get("model_label"), MODEL, "legacy converted stems still carry model_label for the UI fallback")
            st = self.state()
            self.assertIn(legacy_id, {p["id"] for p in st["projects"]})
            # mixing a legacy converted track must still work (tracks mode)
            job = H.run_task(self.api, "export_mix", {"project_id": legacy_id,
                                                       "tracks": [{"stem_id": conv[-1]["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}],
                                                       "format": "wav"}, timeout=180, label="v021:export_legacy")
            self.assertJobDone(job, label="v021:export_legacy", log=False)
            out = Path(job["result"]["path"])
            self.assertTrue(out.is_file())
            info = H.ffprobe(out)
            self.assertEqual(info.get("sample_rate"), 44100)
            self.assertAlmostEqual(info.get("duration", 0), 15.0, delta=0.6)
            self.evidence["legacy_compat"] = {"legacy_pid": legacy_id, "label": conv[-1]["label"], "model_label": conv[-1].get("model_label"),
                                              "export": job["result"]}
            print(f"\n[evidence] legacy compat: label={conv[-1]['label']!r} model_label={conv[-1].get('model_label')!r} export={job['result']}", flush=True)
        finally:
            try:
                self.api.delete_project(legacy_id)
            except Exception:
                shutil.rmtree(dst, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
