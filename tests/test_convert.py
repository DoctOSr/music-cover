"""D. RVC tests: model scan, checkpoint previews, convert, active checkpoint, errors/delete."""
from __future__ import annotations

import base64
import json
import re
import shutil
import unittest
from pathlib import Path

import numpy as np

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
MODEL = "test01"


class ConvertTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        imp = H.run_task(cls.api, "import", {"paths": [str(clips["short_15"])]}, timeout=180, label="conv:import")
        assert imp["status"] == "done", H.job_brief(imp)
        cls.pid = imp["result"]["project_ids"][0]
        cls.pdir = config.PROJECTS_DIR / cls.pid
        sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS},
                         timeout=600, label="conv:separate", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        st = cls.api.get_state()
        proj = next(p for p in st["projects"] if p["id"] == cls.pid)
        cls.voc = next(s for s in proj["stems"] if s["kind"] == "vocals")
        cls.voc_path = cls.pdir / cls.voc["rel"]
        cls.voc_dur = H.duration(cls.voc_path)
        cls.models_dir = Path(st["settings"]["rvc_models_dir"])
        cls.model_dir = cls.models_dir / MODEL
        print(f"\n[setup] project={cls.pid} vocals={cls.voc['id']} dur={cls.voc_dur}s models_dir={cls.models_dir}", flush=True)

    def _model(self, model_id: str = MODEL) -> dict | None:
        return next((m for m in self.state()["models"] if m["id"] == model_id), None)

    # ------------------------------------------------------------------ D1
    def test_01_model_scan(self):
        st = self.state()
        self.assertTrue(self.models_dir.is_dir())
        m = self._model(MODEL)
        self.assertIsNotNone(m, f"test01 not discovered in {self.models_dir}; models={[x['id'] for x in st['models']]}")
        H.save_evidence("model_test01.json", m)
        for k in ("id", "dir", "name", "source", "checkpoints", "active_checkpoint_id", "index_rel", "created_at"):
            self.assertIn(k, m, f"model missing field {k}")
        self.assertEqual(m["id"], MODEL)
        self.assertEqual(Path(m["dir"]).resolve(), self.model_dir.resolve())
        self.assertEqual(m["name"], MODEL)
        self.assertEqual(m["source"], "imported")
        cks = m["checkpoints"]
        self.assertEqual(len(cks), 2, f"expected 2 checkpoints (1e/2e), got {[c.get('filename') for c in cks]}")
        fnames = {c["filename"] for c in cks}
        self.assertEqual(fnames, {"test01_1e_6s.pth", "test01_2e_12s.pth"})
        for c in cks:
            for k in ("id", "label", "epoch", "step", "filename", "rel", "preview_rel", "preview_duration"):
                self.assertIn(k, c, f"checkpoint missing {k}: {c}")
            self.assertTrue(c["id"].startswith("c_"), f"checkpoint id format: {c['id']}")
            self.assertIsInstance(c["epoch"], int)
            self.assertIsInstance(c["step"], int)
            self.assertTrue((self.model_dir / c["rel"]).is_file(), f"checkpoint pth missing: {c['rel']}")
            self.assertTrue(c["label"].strip())
            self.assertNotRegex(c["filename"], r"^[GD]_", "G_/D_ weights must not be listed")
            self.assertTrue(c["preview_rel"] is None or (self.model_dir / c["preview_rel"]).is_file())
            print(f"[evidence] ck: id={c['id']} label={c['label']!r} epoch={c['epoch']} step={c['step']} "
                  f"file={c['filename']} preview={c['preview_rel']}", flush=True)
        self.assertIn(m["active_checkpoint_id"], {c["id"] for c in cks}, "active_checkpoint_id invalid")
        self.assertIsNotNone(m["index_rel"], "test01.index should be detected")
        self.assertTrue((self.model_dir / m["index_rel"]).is_file(), f"index missing: {m['index_rel']}")
        # no G_/D_ or unrelated pth leaked into checkpoint list
        all_pth = sorted(p.name for p in self.model_dir.glob("*.pth"))
        self.assertEqual(set(all_pth), fnames, f"unexpected .pth in model dir: {all_pth}")
        # initial previews: test01 ships without previews -> preview_rel should be None before generation
        cls_has_previews = (self.model_dir / "previews").is_dir() and any((self.model_dir / "previews").glob("*.mp3"))
        print(f"[info] previews present before preview task: {cls_has_previews}", flush=True)

    # ------------------------------------------------------------------ D2
    def test_02_preview_checkpoints_and_audio(self):
        m = self._model()
        need = [c for c in m["checkpoints"] if not c.get("preview_rel")]
        if not need:
            print("\n[info] all checkpoints already have previews; re-running preview task should be a no-op", flush=True)
        job = H.run_task(self.api, "preview_checkpoints", {
            "model_id": MODEL, "project_id": self.pid, "stem_id": self.voc["id"],
        }, timeout=600, label="preview_checkpoints:test01", poll=0.4)
        self.assertJobDone(job, label="preview_checkpoints:test01")
        H.save_evidence("preview_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        res = job["result"]
        previews = res.get("previews")
        self.assertIsInstance(previews, list)
        self.assertGreaterEqual(len(previews), len(need), f"expected previews for {len(need)} checkpoints, got {res}")

        m2 = self._model()
        cks = m2["checkpoints"]
        for c in cks:
            self.assertIsNotNone(c.get("preview_rel"), f"checkpoint without preview after task: {c['id']} ({c['label']})")
            p = self.model_dir / c["preview_rel"]
            self.assertTrue(p.is_file(), f"preview file missing: {p}")
            info = H.ffprobe(p)
            self.assertEqual(info.get("codec_name"), "mp3", f"preview should be mp3: {info}")
            self.assertGreater(info.get("duration", 0), 8, f"preview too short: {info}")
            self.assertLess(info.get("duration", 0), 16, f"preview should be ~12s: {info}")
            st = H.audio_stats(p)
            self.assertGreater(st["rms"], 0.001, f"preview silent: {st}")
            self.assertIsNotNone(c.get("preview_duration"), f"preview_duration not recorded: {c}")
            self.assertAlmostEqual(c["preview_duration"], info["duration"], delta=0.5)
            print(f"[evidence] preview: ck={c['id']} rel={c['preview_rel']} dur={info['duration']} "
                  f"size={info['size']} rms={st['rms_db']}dB", flush=True)

        # rvc_state.json persisted
        state_file = H.WORKSPACE / "rvc_state.json"
        self.assertTrue(state_file.is_file(), "rvc_state.json not written")
        rvc_state = json.loads(state_file.read_text("utf-8"))
        self.assertIn(MODEL, rvc_state, f"rvc_state.json should be keyed by model dir name, keys={list(rvc_state)}")
        print(f"[evidence] rvc_state[{MODEL}] keys: {list(rvc_state[MODEL].keys()) if isinstance(rvc_state[MODEL], dict) else type(rvc_state[MODEL])}", flush=True)

        # checkpoint_audio returns b64 + peaks + duration + format
        ck = cks[0]
        payload = self.api.checkpoint_audio(MODEL, ck["id"])
        self.assertIsInstance(payload, dict, f"checkpoint_audio returned {payload!r}")
        for k in ("b64", "peaks", "duration", "format"):
            self.assertIn(k, payload, f"checkpoint_audio payload missing {k}")
        raw = base64.b64decode(payload["b64"])
        self.assertEqual(payload["format"], "mp3")
        self.assertGreater(len(raw), 5000)
        self.assertTrue(raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"))
        self.assertGreater(len(payload["peaks"]), 20)
        self.assertTrue(all(0.0 <= float(x) <= 1.0 for x in payload["peaks"]))
        self.assertGreater(payload["duration"], 8)
        H.save_evidence("checkpoint_audio_meta.json", {
            "checkpoint_id": ck["id"], "format": payload["format"], "duration": payload["duration"],
            "b64_len": len(payload["b64"]), "peaks_n": len(payload["peaks"]),
        })

        # idempotent: second call should be fast / return existing previews without breaking
        job2 = H.run_task(self.api, "preview_checkpoints", {
            "model_id": MODEL, "project_id": self.pid, "stem_id": self.voc["id"],
        }, timeout=300, label="preview_checkpoints:again", poll=0.3)
        self.assertJobDone(job2, label="preview_checkpoints:again", log=False)
        print(f"[info] preview repeat elapsed={job2['_elapsed']}s result={job2['result']}", flush=True)

        # unknown model / checkpoint errors are readable
        bad = H.run_task(self.api, "preview_checkpoints", {"model_id": "no_such_model"}, timeout=120, label="preview:bad_model")
        self.assertJobError(bad, log=False)
        self.assertTrue((bad.get("error") or "").strip())
        with self.assertRaises(Exception) as ctx:
            self.api.checkpoint_audio(MODEL, "c_does_not_exist")
        self.assertTrue(str(ctx.exception).strip())

    # ------------------------------------------------------------------ D3
    def test_03_convert_stem(self):
        m = self._model()
        ck = m["checkpoints"][0]
        params = {
            "project_id": self.pid, "stem_ids": [self.voc["id"]], "model_id": MODEL,
            "checkpoint_id": ck["id"], "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
        }
        job = H.run_task(self.api, "convert", params, timeout=900, label="convert:test01_15s", poll=0.4)
        self.assertJobDone(job, label="convert:test01_15s")
        H.save_evidence("convert_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        res = job["result"]
        ids = res.get("converted_stem_ids")
        self.assertIsInstance(ids, list)
        self.assertEqual(len(ids), 1, f"expected 1 converted stem, got {res}")
        proj = self.project(self.pid)
        conv = next((s for s in proj["stems"] if s["id"] == ids[0]), None)
        self.assertIsNotNone(conv, "converted stem not in project.stems")
        H.save_evidence("converted_stem.json", conv)
        for k in ("id", "kind", "label", "rel", "duration", "sample_rate", "channels", "source_stem_id",
                  "model_id", "checkpoint_id", "model_label", "created_at"):
            self.assertIn(k, conv, f"converted stem missing {k}")
        self.assertEqual(conv["kind"], "converted")
        self.assertEqual(conv["source_stem_id"], self.voc["id"])
        self.assertEqual(conv["model_id"], MODEL)
        self.assertEqual(conv["checkpoint_id"], ck["id"])
        self.assertTrue((conv.get("model_label") or "").strip(), "model_label empty")
        self.assertTrue(conv["rel"].startswith("stems/"), f"converted rel: {conv['rel']}")
        p = self.pdir / conv["rel"]
        self.assertTrue(p.is_file(), f"converted file missing: {p}")
        info = H.ffprobe(p)
        print(f"\n[evidence] converted: rel={conv['rel']} label={conv['label']!r} model_label={conv['model_label']!r} "
              f"dur={info.get('duration')} sr={info.get('sample_rate')} ch={info.get('channels')} "
              f"codec={info.get('codec_name')} size={info.get('size')}", flush=True)
        self.assertIn("test01", conv["label"] + " " + str(conv["model_label"]), f"label should mention model: {conv['label']!r}")
        self.assertLess(abs(conv["duration"] - self.voc_dur), 0.2,
                        f"converted duration {conv['duration']} vs source {self.voc_dur}")
        self.assertLess(abs(info["duration"] - self.voc_dur), 0.25)
        self.assertEqual(conv["sample_rate"], 44100,
                         f"converted stem sample_rate should be 44100 for mixing, got {conv['sample_rate']}")
        self.assertIn(info.get("codec_name"), ("pcm_s16le", "pcm_f32le", "pcm_s24le"))
        st = H.audio_stats(p)
        self.assertGreater(st["rms"], 0.001, f"converted audio silent: {st}")
        self.assertLess(st["silent_ratio"], 0.95, f"converted audio mostly silent: {st}")
        # original vocals stem untouched
        self.assertTrue(self.voc_path.is_file())
        self.assertGreater(self.voc_path.stat().st_size, 100_000)
        H.record_timing("convert_test01_15s", {"elapsed_s": job["_elapsed"], "source_seconds": round(self.voc_dur, 2)})

    # ------------------------------------------------------------------ D4
    def test_04_repeat_convert_replaces(self):
        m = self._model()
        ck = m["checkpoints"][0]
        params = {
            "project_id": self.pid, "stem_ids": [self.voc["id"]], "model_id": MODEL,
            "checkpoint_id": ck["id"], "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
        }
        before = [s for s in self.project(self.pid)["stems"] if s["kind"] == "converted"]
        self.assertTrue(before, "run test_03 first / no converted stem to replace")
        old_file = self.pdir / before[0]["rel"]
        old_mtime = old_file.stat().st_mtime
        job = H.run_task(self.api, "convert", params, timeout=900, label="convert:repeat", poll=0.4)
        self.assertJobDone(job, label="convert:repeat", log=False)
        proj = self.project(self.pid)
        convs = [s for s in proj["stems"] if s["kind"] == "converted"]
        self.assertEqual(len(convs), 1, f"repeat convert left {len(convs)} converted stems: {[c['id'] for c in convs]}")
        new = convs[0]
        self.assertEqual(new["source_stem_id"], self.voc["id"])
        self.assertNotEqual(new["id"], before[0]["id"], "repeat convert should create a fresh stem record")
        # only one converted file on disk, for this source+model
        conv_files = [p.name for p in (self.pdir / "stems").glob("converted_*")]
        self.assertEqual(len(conv_files), 1, f"stale converted files left: {conv_files}")
        self.assertTrue((self.pdir / new["rel"]).is_file())
        self.assertEqual(Path(new["rel"]).name, conv_files[0])
        # stems/ matches project.stems exactly
        self.assertEqual(sorted(self.rel_files(self.pdir / "stems")),
                         sorted(s["rel"].removeprefix("stems/") for s in proj["stems"]))
        # converted id in result
        self.assertEqual(set(job["result"]["converted_stem_ids"]), {new["id"]})
        print(f"\n[evidence] repeat convert: old={before[0]['id']} -> new={new['id']} rel={new['rel']} "
              f"old_mtime={old_mtime:.0f} files={conv_files}", flush=True)

    # ------------------------------------------------------------------ D5
    def test_05_active_checkpoint(self):
        m = self._model()
        cks = m["checkpoints"]
        old_active = m["active_checkpoint_id"]
        other = next(c for c in cks if c["id"] != old_active)
        self.assertTrue(self.api.set_active_checkpoint(MODEL, other["id"]))
        m2 = self._model()
        self.assertEqual(m2["active_checkpoint_id"], other["id"], "active_checkpoint_id not updated in state")
        rvc_state = json.loads((H.WORKSPACE / "rvc_state.json").read_text("utf-8"))
        saved = rvc_state.get(MODEL, {})
        saved_active = saved.get("active_checkpoint_id") if isinstance(saved, dict) else None
        self.assertEqual(saved_active, other["id"], f"rvc_state.json active not persisted: {saved}")
        # persists across fresh bridge instance
        api2 = H.make_api()
        m3 = next(x for x in api2.get_state()["models"] if x["id"] == MODEL)
        self.assertEqual(m3["active_checkpoint_id"], other["id"])
        # invalid checkpoint -> readable error, active unchanged
        with self.assertRaises(Exception) as ctx:
            self.api.set_active_checkpoint(MODEL, "c_nope")
        self.assertTrue(str(ctx.exception).strip())
        self.assertEqual(self._model()["active_checkpoint_id"], other["id"])
        # restore
        self.assertTrue(self.api.set_active_checkpoint(MODEL, old_active))
        self.assertEqual(self._model()["active_checkpoint_id"], old_active)
        print(f"\n[evidence] active checkpoint switched {old_active} -> {other['id']} -> restored", flush=True)

    # ------------------------------------------------------------------ D6
    def test_06_convert_errors_and_delete_model(self):
        # unknown model
        job = H.run_task(self.api, "convert", {
            "project_id": self.pid, "stem_ids": [self.voc["id"]], "model_id": "no_such_model",
            "checkpoint_id": "c_x", "pitch": 0,
        }, timeout=120, label="convert:bad_model")
        self.assertJobError(job, log=True)
        self.assertTrue(re.search(r"模型|model|不存在|not found", (job.get("error") or "") + " " + " ".join(job.get("log") or []), re.I))

        # missing stem id
        job = H.run_task(self.api, "convert", {
            "project_id": self.pid, "stem_ids": ["s_nope"], "model_id": MODEL,
            "checkpoint_id": self._model()["active_checkpoint_id"], "pitch": 0,
        }, timeout=120, label="convert:bad_stem")
        self.assertJobError(job, log=True)

        # invalid checkpoint -> readable error, fast (no inference)
        job = H.run_task(self.api, "convert", {
            "project_id": self.pid, "stem_ids": [self.voc["id"]], "model_id": MODEL,
            "checkpoint_id": "c_does_not_exist", "pitch": 0,
        }, timeout=120, label="convert:bad_checkpoint")
        self.assertJobError(job, log=True)
        self.assertTrue(re.search(r"保存点|checkpoint|不存在|not found",
                                  (job.get("error") or "") + " " + " ".join(job.get("log") or []), re.I),
                        "bad-checkpoint error not readable")

        # delete_model: clone test01 into a throwaway model dir, delete only that
        clone = self.models_dir / "qa_delete_me"
        if clone.exists():
            shutil.rmtree(clone)
        shutil.copytree(self.model_dir, clone)
        self.assertIn("qa_delete_me", [x["id"] for x in self.state()["models"]], "cloned model not discovered")
        self.assertTrue(self.api.delete_model("qa_delete_me"))
        self.assertFalse(clone.exists(), "delete_model did not remove the model dir")
        self.assertNotIn("qa_delete_me", [x["id"] for x in self.state()["models"]])
        self.assertTrue(self.model_dir.is_dir(), "delete_model removed wrong model (test01)!")
        # deleting a nonexistent model: readable error or False, never touches existing models
        try:
            r = self.api.delete_model("no_such_model")
            self.assertFalse(r, f"delete_model('no_such_model') should not report success")
        except Exception as exc:
            self.assertTrue(str(exc).strip(), "delete_model error must be readable")
        self.assertTrue(self.model_dir.is_dir(), "delete_model('no_such_model') harmed test01")
        # NOTE: traversal probes for delete_model/delete_project run in a sacrificial workspace
        # (tests/test_robustness.py) so a buggy implementation cannot destroy real test evidence.


if __name__ == "__main__":
    unittest.main(verbosity=2)
