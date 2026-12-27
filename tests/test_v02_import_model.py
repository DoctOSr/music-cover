"""v0.2 RVC model import tests (import_model + preview_checkpoints path + imported model usage).

Contract: CONTRACT_V2 §5 (import_model / preview_checkpoints path) and §6.5 (RVC 模型导入).
Covers: multi-pth/index/reference import, default & custom name, same-name conflict, bad/truncated
pth, G_/D_ exclusion, duplicate basenames, path validation (traversal/symlink/outside),
list_models/get_state, preview auto-generation with reference + preview_checkpoints(path),
set_active_checkpoint, convert_file with imported model, delete_model, and no side effects.
"""
from __future__ import annotations

import json
import re
import shutil
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

MODEL_SRC = H.RVC_MODELS_SRC / "test01"
PTH_A = MODEL_SRC / "test01_1e_6s.pth"     # valid 55MB inference checkpoint
PTH_B = MODEL_SRC / "test01_2e_12s.pth"
INDEX_SRC = MODEL_SRC / "test01.index"


class ImportModelTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        cls.vocal = H.copy_into_workspace(clips["short_15"], "uploads", "import_vocal_15s.mp3")
        cls.ref = H.copy_into_workspace(clips["tiny_12"], "uploads", "import_ref_12s.wav")
        cls.rvc_models = Path(cls.api.get_state()["settings"]["rvc_models_dir"])
        # workspace-internal valid pth/index fixtures (fast APFS clones)
        cls.up = H.WORKSPACE / "uploads"
        (cls.up / "dup_a").mkdir(parents=True, exist_ok=True)
        (cls.up / "dup_b").mkdir(parents=True, exist_ok=True)
        cls.pth_a = cls._clone(PTH_A, cls.up / "imported_voice_3e_9s.pth")
        cls.pth_b = cls._clone(PTH_B, cls.up / "imported_voice_6e_18s.pth")
        cls.index = cls._clone(INDEX_SRC, cls.up / "imported_voice.index")
        cls.dup1 = cls._clone(PTH_A, cls.up / "dup_a" / "dup_model_2e_4s.pth")
        cls.dup2 = cls._clone(PTH_B, cls.up / "dup_b" / "dup_model_2e_4s.pth")
        # outside / bad fixtures
        cls.outside_dir = H.QA_ROOT / "outside"
        cls.outside_dir.mkdir(parents=True, exist_ok=True)
        cls.outside_pth = cls._clone(PTH_A, cls.outside_dir / "outside_evil.pth")
        cls.sibling_dir = Path(str(H.WORKSPACE) + "-outside")
        cls.sibling_dir.mkdir(parents=True, exist_ok=True)
        cls.sibling_pth = cls._clone(PTH_A, cls.sibling_dir / "evil.pth")
        cls.bad_pth = H.WORKSPACE / "uploads" / "bad_garbage.pth"
        cls.bad_pth.write_bytes(b"NOT A PTH FILE" * 500)
        cls.trunc_pth = H.WORKSPACE / "uploads" / "bad_truncated.pth"
        with open(PTH_A, "rb") as fh:
            cls.trunc_pth.write_bytes(fh.read(80_000))
        cls.g_pth = cls._clone(PTH_A, H.WORKSPACE / "uploads" / "G_2333333.pth")
        cls.txt_file = H.write_text_file_in_workspace("not_a_model.txt", "hello")
        cls.evidence: dict = {}
        print(f"\n[setup] pth_a={cls.pth_a.name} ({cls.pth_a.stat().st_size}B) index={cls.index.name} "
              f"ref={cls.ref.name} rvc_models={cls.rvc_models}", flush=True)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "evidence", None):
            H.save_evidence("v02_import_model_evidence.json", cls.evidence)
        super().tearDownClass()

    @staticmethod
    def _clone(src: Path, dst: Path) -> Path:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            dst.unlink()
        proc = H._run(["cp", "-c", str(src), str(dst)], timeout=120)
        if proc.returncode != 0 or not dst.is_file():
            shutil.copy2(src, dst)
        return dst

    def _import(self, params: dict, *, expect_error: bool = False, timeout: float = 600, label: str = "import_model"):
        job = H.run_task(self.api, "import_model", params, timeout=timeout, label=label, poll=0.3)
        if expect_error:
            return self.assertJobError(job)
        self.assertJobDone(job, label=label, log=False)
        return job

    def _model(self, model_id: str) -> dict | None:
        return next((m for m in self.state()["models"] if m["id"] == model_id), None)

    def _cleanup_model(self, model_id: str):
        try:
            if self._model(model_id):
                self.api.delete_model(model_id)
        except Exception:
            pass

    # ------------------------------------------------------------------ 01
    def test_01_tasks_and_basic_import_multi(self):
        st = self.state()
        self.assertIn("import_model", st["tasks"], f"tasks missing import_model: {st['tasks']}")
        self.assertEqual(len(st["tasks"]), 9, f"expected 9 contract tasks (incl import_model), got {sorted(st['tasks'])}")
        before = {m["id"] for m in st["models"]}
        job = self._import({"paths": [str(self.pth_a), str(self.pth_b)], "index_path": str(self.index),
                            "reference_path": str(self.ref), "name": "qa_imported"},
                           label="v02:import_model_multi")
        res = job["result"]
        H.save_evidence("v02_import_model_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        for k in ("model_id", "name", "checkpoints"):
            self.assertIn(k, res, f"import_model result missing {k}: {res}")
        mid = res["model_id"]
        self.assertEqual(mid, "qa_imported", f"custom model name not applied: {res}")
        self.assertEqual(res["name"], "qa_imported")
        cks = res["checkpoints"]
        self.assertEqual(len(cks), 2, f"expected 2 imported checkpoints: {cks}")
        for c in cks:
            for k in ("id", "label", "filename"):
                self.assertIn(k, c, f"imported checkpoint missing {k}: {c}")
            self.assertTrue(c["label"].strip())
        self.assertEqual({c["filename"] for c in cks}, {self.pth_a.name, self.pth_b.name},
                         f"imported pth should keep original filenames: {[c['filename'] for c in cks]}")
        # model visible in get_state/list_models with expected fields
        st2 = self.state()
        m = self._model(mid)
        self.assertIsNotNone(m, f"imported model not in get_state().models: {[x['id'] for x in st2['models']]}")
        H.save_evidence("v02_imported_model.json", m)
        self.assertEqual(m["source"], "imported")
        self.assertEqual(m["name"], "qa_imported")
        mdir = Path(m["dir"])
        self.assertEqual(mdir.resolve(), (self.rvc_models / mid).resolve())
        self.assertTrue(mdir.is_dir())
        for c in m["checkpoints"]:
            self.assertTrue((mdir / c["rel"]).is_file(), f"imported checkpoint file missing: {c['rel']}")
            self.assertGreater((mdir / c["rel"]).stat().st_size, 1_000_000, f"checkpoint file too small: {c['rel']}")
        # index copied & detected; reference copied as reference.wav
        self.assertIsNotNone(m.get("index_rel"), "index_rel not detected for imported model")
        self.assertTrue((mdir / m["index_rel"]).is_file(), f"index file missing: {m['index_rel']}")
        self.assertTrue((mdir / "reference.wav").is_file(), "reference audio not saved as reference.wav")
        self.assertTrue(m.get("active_checkpoint_id") in {c["id"] for c in m["checkpoints"]},
                        f"active_checkpoint_id invalid: {m.get('active_checkpoint_id')}")
        # rvc_state entry written
        rs = json.loads((H.WORKSPACE / "rvc_state.json").read_text("utf-8"))
        self.assertIn(mid, rs, f"rvc_state.json missing imported model entry: {list(rs)}")
        # Decision A (lead 20:59, CONTRACT_V2 §6.5): reference_path given -> previews are generated for every
        # checkpoint inside import_model by default (auto_preview omitted = true when reference given);
        # explicit auto_preview:false disables it (then the UI chains preview_checkpoints).
        m_auto = self._model(mid)
        prev_ok = []
        for c in m_auto["checkpoints"]:
            self.assertIsNotNone(c.get("preview_rel"), f"import_model with reference_path did not auto-generate preview: {c}")
            pp = Path(m_auto["dir"]) / c["preview_rel"]
            self.assertTrue(pp.is_file(), f"auto preview file missing: {pp}")
            info = H.ffprobe(pp)
            self.assertEqual(info.get("codec_name"), "mp3")
            self.assertGreater(info.get("duration", 0), 7)
            self.assertLess(info.get("duration", 0), 16)
            self.assertGreater(H.audio_stats(pp)["rms"], 0.0008)
            prev_ok.append({"ck": c["id"], "preview": c["preview_rel"], "dur": info["duration"], "size": info["size"]})
        payload = self.api.checkpoint_audio(mid, m_auto["checkpoints"][0]["id"])
        self.assertIsInstance(payload, dict)
        self.assertIn("b64", payload)
        self.assertTrue(payload["peaks"])
        print(f"\n[evidence] imported model (A): id={mid} cks={[(c['id'], c['label'], c['filename']) for c in m_auto['checkpoints']]} "
              f"index={m_auto['index_rel']} auto_previews={prev_ok} import_elapsed={job['_elapsed']}s", flush=True)
        self.evidence["multi"] = {"model_id": mid, "name": m_auto["name"], "checkpoints": [c["filename"] for c in m_auto["checkpoints"]],
                                  "labels": [c["label"] for c in m_auto["checkpoints"]], "index_rel": m_auto["index_rel"],
                                  "previews": prev_ok, "elapsed_s": job["_elapsed"]}
        # frontend chain call after import: previews already exist -> returns existing results quickly (no re-infer)
        pv_chain = H.run_task(self.api, "preview_checkpoints", {"model_id": mid, "path": str(self.ref)},
                              timeout=300, label="v02:imported_preview_chain_idempotent", poll=0.3)
        self.assertJobDone(pv_chain, label="v02:imported_preview_chain_idempotent", log=False)
        m_after = self._model(mid)
        self.assertEqual({c["preview_rel"] for c in m_after["checkpoints"]}, {c["preview_rel"] for c in m_auto["checkpoints"]},
                         "idempotent preview_checkpoints changed existing previews")
        print(f"[evidence] chain preview_checkpoints on already-previewed model: {pv_chain['_elapsed']}s", flush=True)
        self.evidence["multi"]["chain_after_auto_s"] = pv_chain["_elapsed"]
        # explicit auto_preview:false -> no auto previews; chain preview_checkpoints {model_id, path} generates them
        man_job = self._import({"paths": [str(self.pth_a)], "reference_path": str(self.ref),
                                "name": "qa_imported_manual", "auto_preview": False},
                               label="v02:import_model_manual_preview")
        mid_man = man_job["result"]["model_id"]
        try:
            mm = self._model(mid_man)
            self.assertIsNotNone(mm)
            for c in mm["checkpoints"]:
                self.assertFalse(c.get("preview_rel"), f"auto_preview:false still generated preview: {c}")
            self.assertTrue((Path(mm["dir"]) / "reference.wav").is_file(), "reference.wav not saved with auto_preview:false")
            chain = H.run_task(self.api, "preview_checkpoints", {"model_id": mid_man, "path": str(self.ref)},
                               timeout=600, label="v02:imported_manual_preview_chain", poll=0.3)
            self.assertJobDone(chain, label="v02:imported_manual_preview_chain", log=False)
            mm2 = self._model(mid_man)
            ck = mm2["checkpoints"][0]
            self.assertIsNotNone(ck.get("preview_rel"), f"chain preview_checkpoints did not attach preview: {ck}")
            pp = Path(mm2["dir"]) / ck["preview_rel"]
            self.assertTrue(pp.is_file(), f"chain preview missing: {pp}")
            self.assertEqual(H.ffprobe(pp).get("codec_name"), "mp3")
            self.assertGreater(H.audio_stats(pp)["rms"], 0.0008)
            print(f"[evidence] auto_preview:false + chain: import={man_job['_elapsed']}s chain={chain['_elapsed']}s preview={ck['preview_rel']}", flush=True)
            self.evidence["manual_preview"] = {"model_id": mid_man, "import_elapsed_s": man_job["_elapsed"],
                                               "chain_elapsed_s": chain["_elapsed"], "preview": ck["preview_rel"]}
        finally:
            self._cleanup_model(mid_man)
        # existing models untouched
        self.assertTrue(before.issubset({x["id"] for x in self.state()["models"]}))
        self.assertTrue((self.rvc_models / "test01").is_dir())

    # ------------------------------------------------------------------ 02
    def test_02_imported_model_usage(self):
        """Imported model: set_active_checkpoint, convert_file, preview_checkpoints(path), delete_model."""
        mid = "qa_imported"
        m = self._model(mid)
        self.assertIsNotNone(m, f"{mid} missing; test_01 must run first")
        cks = m["checkpoints"]
        # set active checkpoint (switch to the other one)
        other = next(c for c in cks if c["id"] != m["active_checkpoint_id"])
        self.assertTrue(self.api.set_active_checkpoint(mid, other["id"]))
        m2 = self._model(mid)
        self.assertEqual(m2["active_checkpoint_id"], other["id"])
        rs = json.loads((H.WORKSPACE / "rvc_state.json").read_text("utf-8"))
        self.assertEqual(rs[mid].get("active_checkpoint_id"), other["id"], "active checkpoint not persisted for imported model")
        # convert_file with imported model + selected checkpoint
        job = H.run_task(self.api, "convert_file", {
            "path": str(self.vocal), "model_id": mid, "checkpoint_id": other["id"],
            "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
        }, timeout=600, label="v02:convert_imported_model", poll=0.3)
        self.assertJobDone(job, label="v02:convert_imported_model", log=False)
        res = job["result"]
        out = Path(res["path"])
        self.assertTrue(out.is_file(), f"converted output missing: {out}")
        self.assertTrue(res["rel"].startswith("tools/convert/"))
        info = H.ffprobe(out)
        stt = H.audio_stats(out)
        self.assertEqual(info.get("sample_rate"), 44100)
        self.assertAlmostEqual(info["duration"], H.duration(self.vocal), delta=0.25)
        self.assertGreater(stt["rms"], 0.001)
        self.assertIn("qa_imported", str(res.get("label", "")) + str(res.get("model_label", "")) + str(res.get("model_id", "")))
        print(f"\n[evidence] imported-model convert_file: rel={res['rel']} dur={info['duration']} rms={stt['rms_db']}dB "
              f"label={res.get('label')!r} elapsed={job['_elapsed']}s", flush=True)
        self.evidence["convert"] = {"rel": res["rel"], "duration": info["duration"], "elapsed_s": job["_elapsed"],
                                   "label": res.get("label")}
        # preview_checkpoints with `path` reference (workspace audio) on a model imported WITHOUT reference
        job2 = self._import({"paths": [str(self.pth_a)], "name": "qa_imported_noprev"}, label="v02:import_model_noprev")
        mid2 = job2["result"]["model_id"]
        try:
            m3 = self._model(mid2)
            self.assertIsNotNone(m3)
            ck = m3["checkpoints"][0]
            # no reference was supplied -> preview may legitimately be absent
            # path traversal via preview_checkpoints.path must be rejected (do this while previews are missing,
            # because preview_task skips all work when every checkpoint already has a preview)
            bad = H.run_task(self.api, "preview_checkpoints", {"model_id": mid2, "path": str(self.outside_pth)},
                             timeout=120, label="v02:preview_bad_path")
            self.assertJobError(bad, log=False)
            self.assertIn("路径无效", (bad.get("error") or "") + " " + " ".join(bad.get("log") or []),
                          f"preview_checkpoints bad path error not readable: {bad.get('error')}")
            m_after_bad = self._model(mid2)
            self.assertFalse(any(c.get("preview_rel") for c in m_after_bad["checkpoints"]),
                             "rejected preview_checkpoints(path outside) still created previews")
            print(f"[evidence] preview_checkpoints bad path -> error: {(bad.get('error') or '')[:110]}", flush=True)
            # now the real path-based preview (workspace audio, no reference was supplied at import)
            pv = H.run_task(self.api, "preview_checkpoints", {"model_id": mid2, "path": str(self.vocal)},
                            timeout=600, label="v02:preview_imported_by_path", poll=0.3)
            self.assertJobDone(pv, label="v02:preview_imported_by_path", log=False)
            m4 = self._model(mid2)
            ck4 = next(c for c in m4["checkpoints"] if c["id"] == ck["id"])
            self.assertIsNotNone(ck4.get("preview_rel"), f"preview_checkpoints(path) did not attach preview: {ck4}")
            pp = Path(m4["dir"]) / ck4["preview_rel"]
            self.assertTrue(pp.is_file(), f"path-based preview missing: {pp}")
            pinfo = H.ffprobe(pp)
            self.assertEqual(pinfo.get("codec_name"), "mp3")
            self.assertGreater(pinfo.get("duration", 0), 7)
            self.assertGreater(H.audio_stats(pp)["rms"], 0.0008)
            print(f"[evidence] preview_checkpoints(path): ck={ck4['id']} preview={ck4['preview_rel']} dur={pinfo['duration']}s", flush=True)
            # V2-19 follow-up: invalid path must ALSO be rejected after previews already exist (validated before
            # the targets/no-op check), otherwise an out-of-workspace path would be silently accepted.
            bad2 = H.run_task(self.api, "preview_checkpoints", {"model_id": mid2, "path": str(self.outside_pth)},
                              timeout=120, label="v02:preview_bad_path_after_previews")
            self.assertJobError(bad2, log=False)
            self.assertIn("路径无效", (bad2.get("error") or "") + " " + " ".join(bad2.get("log") or []),
                          f"preview_checkpoints bad path (previews exist) not rejected: {bad2.get('error')}")
            self.assertFalse(bad2.get("status") == "done", "preview_checkpoints accepted an out-of-workspace path when previews already existed")
            print(f"[evidence] preview_checkpoints bad path after previews exist -> error: {(bad2.get('error') or '')[:100]}", flush=True)
            self.evidence["preview_by_path"] = {"model_id": mid2, "preview": ck4["preview_rel"], "dur": pinfo["duration"],
                                                "bad_path_rejected": True, "bad_path_after_previews_rejected": True}
        finally:
            self._cleanup_model(mid2)
        # delete imported model via delete_model (only that model; test01 untouched)
        self.assertTrue(self.api.delete_model(mid))
        self.assertIsNone(self._model(mid))
        self.assertFalse((self.rvc_models / mid).exists(), "delete_model did not remove imported model dir")
        self.assertTrue((self.rvc_models / "test01").is_dir(), "delete_model harmed test01")
        self.assertEqual(len(self._model("test01")["checkpoints"]), 2, "delete_model harmed test01 checkpoints")
        self.assertNotIn(mid, json.loads((H.WORKSPACE / "rvc_state.json").read_text("utf-8")),
                         "rvc_state.json still references deleted imported model")

    # ------------------------------------------------------------------ 03
    def test_03_name_rules_and_conflicts(self):
        # default name: first pth filename, strip extension and common `_e_...s` suffix
        p = self._clone(PTH_A, H.WORKSPACE / "uploads" / "my_voice_4e_12s.pth")
        job = self._import({"paths": [str(p)]}, label="v02:import_model_default_name")
        res = job["result"]
        mid = res["model_id"]
        try:
            self.assertEqual(mid, "my_voice", f"default model id should strip _e_...s suffix: {mid!r}")
            self.assertEqual(res["name"], "my_voice")
            self.assertEqual(len(self._model(mid)["checkpoints"]), 1)
            # without reference -> previews are not auto-generated; checkpoints still listed
            print(f"[evidence] default-name import -> id={mid!r} name={res['name']!r}", flush=True)
            self.evidence["default_name"] = {"model_id": mid, "name": res["name"]}
        finally:
            self._cleanup_model(mid)
        # same-name conflict: test01 already exists -> readable error, existing model untouched, no overwrite
        t_before = self._model("test01")
        t_pth_before = sorted((self.rvc_models / "test01").glob("*.pth"))
        j = H.run_task(self.api, "import_model", {"paths": [str(self.pth_a)], "name": "test01"}, timeout=180, label="v02:import_model_conflict")
        self.assertJobError(j, log=False)
        err = (j.get("error") or "") + " " + " ".join(j.get("log") or [])
        self.assertTrue(re.search(r"已存在|同名|exist|conflict", err, re.I), f"same-name error not readable: {err[:300]}")
        self.assertEqual(sorted((self.rvc_models / "test01").glob("*.pth")), t_pth_before, "conflict import modified existing test01 model")
        self.assertEqual({c["id"] for c in self._model("test01")["checkpoints"]}, {c["id"] for c in t_before["checkpoints"]})
        # duplicate basenames in one import -> both kept (suffix on duplicate), 2 checkpoints
        job = self._import({"paths": [str(self.dup1), str(self.dup2)], "name": "qa_imported_dup"}, label="v02:import_model_dup_basenames")
        mid = job["result"]["model_id"]
        try:
            m = self._model(mid)
            self.assertEqual(len(m["checkpoints"]), 2, f"duplicate-basename pths should both import: {[c['filename'] for c in m['checkpoints']]}")
            names = [c["filename"] for c in m["checkpoints"]]
            self.assertEqual(len(set(names)), 2, f"duplicate filenames not disambiguated: {names}")
            for c in m["checkpoints"]:
                self.assertTrue((Path(m["dir"]) / c["rel"]).is_file())
            print(f"[evidence] duplicate basenames -> {names}", flush=True)
            self.evidence["dup_basenames"] = names
        finally:
            self._cleanup_model(mid)
        # unsafe model names must be rejected/sanitized without escaping rvc_models_dir
        dirs_before = set(p.name for p in self.rvc_models.iterdir())
        for bad_name in ("../qa_escape", "..", "qa/escape", "G_evil", "D_evil"):
            j = H.run_task(self.api, "import_model", {"paths": [str(self.pth_a)], "name": bad_name}, timeout=180,
                           label=f"v02:import_model_badname:{bad_name!r}")
            escaped = list(H.WORKSPACE.rglob("*qa_escape*")) + list((H.QA_ROOT).rglob("*qa_escape*"))
            self.assertFalse(escaped, f"import_model name {bad_name!r} escaped models dir: {escaped[:4]}")
            dirs_now = set(p.name for p in self.rvc_models.iterdir())
            if j["status"] == "done":
                got = j["result"]["model_id"]
                d = (self.rvc_models / got).resolve()
                self.assertTrue(str(d).startswith(str(self.rvc_models.resolve())), f"model dir escaped: {d}")
                self.assertFalse(got.startswith(("G_", "D_")), f"G_/D_ prefix accepted as model id: {got}")
                print(f"[info] import_model accepted name {bad_name!r} as sanitized id {got!r}", flush=True)
                self._cleanup_model(got)
            else:
                self.assertTrue((j.get("error") or "").strip(), f"bad name {bad_name!r} failed with empty error")
                self.assertTrue(any(ch in (j.get("error") or "") for ch in ("非法", "不能", "无效", "保留", "过长")),
                                f"bad name {bad_name!r} error not readable: {j.get('error')}")
                self.assertEqual(dirs_now, dirs_before, f"rejected name {bad_name!r} created dirs: {dirs_now - dirs_before}")
                print(f"[info] import_model rejected name {bad_name!r}: {j.get('error')[:100]}", flush=True)

    # ------------------------------------------------------------------ 04
    def test_04_invalid_files_and_path_validation(self):
        before_models = {m["id"] for m in self.state()["models"]}
        before_dirs = set(p.name for p in self.rvc_models.iterdir())
        # bad / truncated / non-pth / G_ / missing files -> readable error, no model dir left behind
        cases = {
            "garbage_pth": {"paths": [str(self.bad_pth)], "name": "qa_bad_garbage"},
            "truncated_pth": {"paths": [str(self.trunc_pth)], "name": "qa_bad_trunc"},
            "txt_file": {"paths": [str(self.txt_file)], "name": "qa_bad_txt"},
            "missing_pth": {"paths": [str(H.WORKSPACE / "uploads" / "nope.pth")], "name": "qa_bad_missing"},
            "empty_paths": {"paths": [], "name": "qa_bad_empty"},
            "missing_index": {"paths": [str(self.pth_a)], "index_path": str(H.WORKSPACE / "uploads" / "nope.index"), "name": "qa_bad_index"},
            "missing_reference": {"paths": [str(self.pth_a)], "reference_path": str(H.WORKSPACE / "uploads" / "nope.wav"), "name": "qa_bad_ref"},
        }
        for label, params in cases.items():
            job = H.run_task(self.api, "import_model", params, timeout=180, label=f"v02:import_model_bad:{label}")
            self.assertJobError(job, log=False)
            err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
            self.assertTrue(err.strip(), f"{label}: empty error")
            print(f"[evidence] import_model {label} -> error: {(job.get('error') or '')[:120]}", flush=True)
        # G_/D_ named valid pth: either rejected or not listed as inference checkpoint
        gjob = H.run_task(self.api, "import_model", {"paths": [str(self.g_pth)], "name": "qa_bad_g"}, timeout=180, label="v02:import_model_g")
        if gjob["status"] == "done":
            gm = self._model(gjob["result"]["model_id"])
            self.assertFalse([c for c in (gm or {}).get("checkpoints", []) if c["filename"].startswith(("G_", "D_"))],
                             f"G_/D_ pth listed as inference checkpoint: {gm and gm.get('checkpoints')}")
            print(f"[info] import_model accepted G_ pth but excluded from checkpoints: {gjob['result']}", flush=True)
            self._cleanup_model(gjob["result"]["model_id"])
        else:
            self.assertTrue((gjob.get("error") or "").strip())
            print(f"[info] import_model rejected G_ pth: {gjob.get('error')[:120]}", flush=True)
        # no model/dir left from failed imports
        self.assertEqual({m["id"] for m in self.state()["models"]}, before_models)
        self.assertEqual(set(p.name for p in self.rvc_models.iterdir()), before_dirs,
                         f"failed import_model left model dirs: {set(p.name for p in self.rvc_models.iterdir()) - before_dirs}")

        # path validation: traversal / outside / symlink / sibling-prefix for paths, index_path, reference_path
        link = H.WORKSPACE / "uploads" / "link_outside.pth"
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(self.outside_pth)
        bad_ref_link = H.WORKSPACE / "uploads" / "link_ref_outside.wav"
        if bad_ref_link.exists() or bad_ref_link.is_symlink():
            bad_ref_link.unlink()
        bad_ref_link.symlink_to(self.outside_dir / "outside_evil.pth")
        bad_paths = {
            "outside_abs": str(self.outside_pth),
            "etc_passwd": "/etc/passwd",
            "sibling_prefix": str(self.sibling_pth),
            "symlink_out": str(link),
            "relative_escape": "../../../../etc/passwd",
        }
        try:
            for name, bad in bad_paths.items():
                for label, params in (
                    ("path", {"paths": [bad], "name": f"qa_badp_{name}"}),
                    ("index", {"paths": [str(self.pth_a)], "index_path": bad, "name": f"qa_badi_{name}"}),
                    ("reference", {"paths": [str(self.pth_a)], "reference_path": bad, "name": f"qa_badr_{name}"}),
                ):
                    job = H.run_task(self.api, "import_model", params, timeout=120, label=f"v02:import_bad_{label}_{name}")
                    self.assertEqual(job["status"], "error", f"import_model {label}={name} should error, got {job['status']}")
                    err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
                    self.assertIn("路径无效", err, f"import_model {label}={name} error should mention 路径无效: {err[:200]}")
            self.assertEqual({m["id"] for m in self.state()["models"]}, before_models)
            self.assertEqual(set(p.name for p in self.rvc_models.iterdir()), before_dirs,
                             f"rejected import_model left model dirs: {set(p.name for p in self.rvc_models.iterdir()) - before_dirs}")
            self.evidence["path_validation"] = {"bad_paths": list(bad_paths), "entries": ["paths", "index_path", "reference_path"],
                                               "all_rejected_with": "路径无效"}
            print(f"\n[evidence] import_model path matrix OK: {list(bad_paths)} rejected for paths/index/reference with '路径无效'", flush=True)
        finally:
            for lk in (link, bad_ref_link):
                try:
                    if lk.is_symlink() or lk.exists():
                        lk.unlink()
                except OSError:
                    pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
