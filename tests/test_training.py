"""E. Training task tests: small real training run, save points, previews, index, reuse, override, errors."""
from __future__ import annotations

import base64
import json
import re
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
MODEL_NAME = "qa_mini"
EPOCHS = 10
SAVE_EVERY = 5
BATCH = 2


def stage_segments(trace: list[dict], t_end: float) -> list[dict]:
    """Coarse phase timeline from 1s-sampled trace: [{stage, start, end, seconds, progress}]."""
    segs: list[dict] = []
    cur = None
    for e in trace:
        st = e.get("stage") or ""
        if cur is None or st != cur["stage"]:
            if cur is not None:
                cur["end"] = e["t"]
                segs.append(cur)
            cur = {"stage": st, "start": e["t"], "progress": e.get("progress")}
    if cur is not None:
        cur["end"] = t_end
        segs.append(cur)
    for s in segs:
        s["seconds"] = round(s["end"] - s["start"], 2)
    return segs


class TrainingTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()

        def _vocal_min(min_dur: float):
            def pred(pd, proj):
                for s in proj.get("stems", []):
                    if (s.get("kind") == "vocals" and float(s.get("duration") or 0) >= min_dur
                            and (pd / s["rel"]).is_file()):
                        return True
                return False
            return pred

        # 1) 60-90s vocal source: prefer the genuine 75s project produced by the separate module
        adopted = H.adopt_project("separate", _vocal_min(60))
        if adopted is not None:
            cls.pid = adopted["id"]
            print(f"[setup] adopted 75s separated project {cls.pid} from separate module", flush=True)
        else:
            imp = H.run_task(cls.api, "import", {"paths": [str(clips["sep_60"])]}, timeout=240, label="train:import")
            assert imp["status"] == "done", H.job_brief(imp)
            cls.pid = imp["result"]["project_ids"][0]
            sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS},
                             timeout=900, label="train:separate", poll=0.4)
            assert sep["status"] == "done", H.job_brief(sep)
        st = cls.api.get_state()
        proj = next(p for p in st["projects"] if p["id"] == cls.pid)
        cls.voc = next(s for s in proj["stems"] if s["kind"] == "vocals")
        cls.models_dir = Path(st["settings"]["rvc_models_dir"])
        cls.model_dir = cls.models_dir / MODEL_NAME
        cls.pdir = config.PROJECTS_DIR / cls.pid
        cls.voc_path = cls.pdir / cls.voc["rel"]

        # 2) small vocal project for the "trained model can convert" check (cheap 12-15s convert)
        small = H.adopt_project("convert", _vocal_min(10))
        if small is not None:
            cls.small_pid = small["id"]
            print(f"[setup] adopted small separated project {cls.small_pid} from convert module", flush=True)
        else:
            imp2 = H.run_task(cls.api, "import", {"paths": [str(clips["tiny_12"])]}, timeout=180, label="train:small_import")
            assert imp2["status"] == "done", H.job_brief(imp2)
            cls.small_pid = imp2["result"]["project_ids"][0]
            sep2 = H.run_task(cls.api, "separate", {"project_id": cls.small_pid, "options": FAST_OPTS},
                              timeout=600, label="train:small_separate", poll=0.4)
            assert sep2["status"] == "done", H.job_brief(sep2)
        st = cls.api.get_state()
        sproj = next(p for p in st["projects"] if p["id"] == cls.small_pid)
        cls.small_voc = next(s for s in sproj["stems"] if s["kind"] == "vocals")
        cls.small_pdir = config.PROJECTS_DIR / cls.small_pid
        print(f"\n[setup] project={cls.pid} vocals={cls.voc['id']} dur={H.duration(cls.voc_path)}s "
              f"small_project={cls.small_pid} models_dir={cls.models_dir}", flush=True)

    def _model(self, name: str = MODEL_NAME) -> dict | None:
        return next((m for m in self.state()["models"] if m["id"] == name), None)

    def _train_params(self, **over):
        p = {
            "name": MODEL_NAME,
            "sources": [{"project_id": self.pid, "stem_id": self.voc["id"]}],
            "epochs": EPOCHS,
            "batch_size": BATCH,
            "save_every_epoch": SAVE_EVERY,
            "sample_rate": 40000,
            "f0_method": "rmvpe",
            "preview": {"project_id": self.pid, "stem_id": self.voc["id"]},
        }
        p.update(over)
        return p

    # ------------------------------------------------------------------ E1/E2/E3
    def test_01_train_small_model(self):
        job = H.run_task(self.api, "train", self._train_params(), timeout=2400,
                         label="train:qa_mini_10ep_bs2_save5", poll=1.0)
        self.assertJobDone(job, label="train:qa_mini_10ep_bs2_save5")
        H.save_evidence("train_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        trace = job.get("_trace") or []
        elapsed = job["_elapsed"]
        segs = stage_segments(trace, elapsed)
        H.save_evidence("train_trace.json", {"trace": trace, "segments": segs})
        print(f"\n[evidence] train elapsed={elapsed}s; phases: "
              f"{[(s['stage'], s['seconds']) for s in segs]}", flush=True)

        res = job["result"]
        model_id = res.get("model_id")
        self.assertEqual(model_id, MODEL_NAME, f"result.model_id mismatch: {res}")
        m = self._model(MODEL_NAME)
        self.assertIsNotNone(m, f"trained model not visible in get_state().models: {[x['id'] for x in self.state()['models']]}")
        H.save_evidence("trained_model.json", m)
        self.assertEqual(m["id"], MODEL_NAME)
        self.assertEqual(m["source"], "trained")
        self.assertEqual(Path(m["dir"]).resolve(), self.model_dir.resolve())
        self.assertTrue(self.model_dir.is_dir(), f"model dir missing: {self.model_dir}")

        # save points: >= 2 inference pth files with <name>_<e>e_<s>s.pth naming
        pths = sorted(self.model_dir.glob("*.pth"))
        infer_pths = [p for p in pths if re.match(rf"^{re.escape(MODEL_NAME)}_\d+e_\d+s\.pth$", p.name)]
        non_infer = [p.name for p in pths if p not in infer_pths]
        print(f"\n[evidence] pth files: {[p.name for p in pths]}; non-inference: {non_infer}", flush=True)
        self.assertGreaterEqual(len(infer_pths), 2,
                                f"expected >=2 save points (save_every_epoch={SAVE_EVERY}, epochs={EPOCHS}), got {[p.name for p in pths]}")
        self.assertTrue(all(not n.startswith(("G_", "D_")) for n in non_infer),
                        f"G_/D_ weights should not be listed as checkpoints: {non_infer}")
        self.assertGreaterEqual(len(m["checkpoints"]), 2,
                                f"model.checkpoints has {len(m['checkpoints'])} entries: {[c['filename'] for c in m['checkpoints']]}")
        ck_epochs = sorted(c["epoch"] for c in m["checkpoints"])
        print(f"[evidence] checkpoint epochs={ck_epochs} labels={[c['label'] for c in m['checkpoints']]}", flush=True)
        self.assertIn(EPOCHS, ck_epochs, f"final epoch {EPOCHS} save point missing: {ck_epochs}")

        # index exists and is detected
        idx_files = sorted(self.model_dir.glob("*.index"))
        self.assertTrue(idx_files, f"no .index produced in {self.model_dir}")
        self.assertIsNotNone(m.get("index_rel"), "model.index_rel is null after training")
        self.assertTrue((self.model_dir / m["index_rel"]).is_file(), f"index_rel not found: {m['index_rel']}")
        self.assertIsNotNone(m.get("active_checkpoint_id"), "active_checkpoint_id not set after training")
        self.assertIn(m["active_checkpoint_id"], {c["id"] for c in m["checkpoints"]})

        # every save point has a playable preview mp3 and checkpoint_audio works
        previews_dir = self.model_dir / "previews"
        state_file = H.WORKSPACE / "rvc_state.json"
        self.assertTrue(state_file.is_file(), "rvc_state.json missing")
        rvc_state = json.loads(state_file.read_text("utf-8"))
        self.assertIn(MODEL_NAME, rvc_state, f"rvc_state.json missing model entry: {list(rvc_state)}")
        preview_evidence = []
        for c in m["checkpoints"]:
            self.assertIsNotNone(c.get("preview_rel"), f"checkpoint {c['id']} ({c['label']}) has no preview")
            pp = self.model_dir / c["preview_rel"]
            self.assertTrue(pp.is_file(), f"preview file missing: {pp}")
            info = H.ffprobe(pp)
            self.assertEqual(info.get("codec_name"), "mp3", f"preview not mp3: {info}")
            self.assertGreater(info.get("duration", 0), 7, f"preview too short: {info}")
            self.assertLess(info.get("duration", 0), 16, f"preview too long: {info}")
            st = H.audio_stats(pp)
            self.assertGreater(st["rms"], 0.0008, f"preview silent: {st}")
            self.assertIsNotNone(c.get("preview_duration"))
            payload = self.api.checkpoint_audio(MODEL_NAME, c["id"])
            self.assertIsInstance(payload, dict, f"checkpoint_audio null for {c['id']}")
            raw = base64.b64decode(payload["b64"])
            self.assertGreater(len(raw), 5000)
            self.assertTrue(payload["peaks"])
            preview_evidence.append({"ck": c["id"], "label": c["label"], "preview_rel": c["preview_rel"],
                                     "dur": info["duration"], "size": info["size"], "rms_db": st["rms_db"]})
            print(f"[evidence] ck {c['label']!r}: preview={c['preview_rel']} dur={info['duration']}s size={info['size']} "
                  f"rms={st['rms_db']}dB", flush=True)
        H.save_evidence("train_previews.json", preview_evidence)
        self.assertTrue(previews_dir.is_dir())

        # progress trace: grows with epochs, readable stage/log
        progs = [t.get("progress") for t in trace if t.get("progress") is not None]
        distinct = sorted(set(progs))
        logs = "\n".join(job.get("log") or [])
        stages = " | ".join(sorted({str(t.get("stage") or "") for t in trace if t.get("stage")}))
        print(f"\n[evidence] progress distinct={distinct}; stages={stages}; log lines={len(job.get('log') or [])}", flush=True)
        self.assertEqual(progs[-1], 100)
        self.assertGreaterEqual(len(distinct), 3, f"progress did not advance through epochs: {progs}")
        self.assertTrue(re.search(r"epoch|轮|step", logs, re.I), f"training log has no epoch/step lines:\n{logs[-1200:]}")
        self.assertGreater(len(job.get("log") or []), 5, "training log too short")
        # phases in trace: preprocess / extract / train / index / preview should be distinguishable in stage/log
        stage_names = " ".join(str(t.get("stage") or "") for t in trace)
        self.assertTrue(re.search(r"训练|train", stage_names, re.I), f"no training stage in trace: {stage_names}")
        self.assertTrue(re.search(r"预览|preview|试听", both := logs + " " + stage_names, re.I),
                        f"no preview stage visible in logs/stages:\n{logs[-800:]}")

        # performance: overall per-epoch + training phase per-epoch
        train_seg = sum(s["seconds"] for s in segs if re.search(r"训练|train", s["stage"], re.I))
        per_epoch_total = round(elapsed / EPOCHS, 1)
        per_epoch_train = round(train_seg / EPOCHS, 1) if train_seg else None
        H.record_timing("train_10ep_bs2_75s_vocals", {
            "elapsed_s": elapsed, "epochs": EPOCHS, "batch_size": BATCH, "save_every_epoch": SAVE_EVERY,
            "source_seconds": round(H.duration(self.voc_path), 1),
            "per_epoch_total_s": per_epoch_total,
            "train_phase_s": round(train_seg, 1), "per_epoch_train_phase_s": per_epoch_train,
            "phases": [(s["stage"], s["seconds"]) for s in segs],
            "checkpoints": len(m["checkpoints"]), "previews": len(preview_evidence),
        })
        print(f"[perf] total={elapsed}s ({per_epoch_total}s/epoch overall; training phase {per_epoch_train}s/epoch)", flush=True)

    # ------------------------------------------------------------------ E4
    def test_02_trained_model_usable_for_convert(self):
        m = self._model()
        self.assertIsNotNone(m, "trained model missing; test_01 must pass first")
        ck = next(c for c in m["checkpoints"] if c["epoch"] == EPOCHS)
        job = H.run_task(self.api, "convert", {
            "project_id": self.small_pid, "stem_ids": [self.small_voc["id"]], "model_id": MODEL_NAME,
            "checkpoint_id": ck["id"], "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
        }, timeout=900, label="convert:qa_mini_12s", poll=0.4)
        self.assertJobDone(job, label="convert:qa_mini_12s")
        H.save_evidence("convert_trained_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        ids = job["result"].get("converted_stem_ids") or []
        self.assertEqual(len(ids), 1, f"expected 1 converted stem from trained model: {job['result']}")
        proj = self.project(self.small_pid)
        conv = next((s for s in proj["stems"] if s["id"] == ids[0]), None)
        self.assertIsNotNone(conv)
        self.assertEqual(conv["kind"], "converted")
        self.assertEqual(conv["model_id"], MODEL_NAME)
        self.assertEqual(conv["checkpoint_id"], ck["id"])
        p = self.small_pdir / conv["rel"]
        self.assertTrue(p.is_file(), f"converted file missing: {p}")
        info = H.ffprobe(p)
        st = H.audio_stats(p)
        src_dur = H.duration(self.small_pdir / self.small_voc["rel"])
        print(f"\n[evidence] trained-model convert: {conv['rel']} label={conv['label']!r} dur={info.get('duration')}s "
              f"sr={info.get('sample_rate')} rms={st['rms_db']}dB elapsed={job['_elapsed']}s", flush=True)
        self.assertLess(abs(info["duration"] - src_dur), 0.25, f"converted duration {info['duration']} vs {src_dur}")
        self.assertGreater(st["rms"], 0.001, f"converted audio from trained model is silent: {st}")
        H.record_timing("convert_qa_mini_12s", {"elapsed_s": job["_elapsed"], "source_seconds": round(src_dur, 1)})

    # ------------------------------------------------------------------ E5
    def test_03_same_name_retrain(self):
        """Same-name training: either a readable conflict error or a clean replacement; never a broken mix."""
        before = self._model()
        self.assertIsNotNone(before, "trained model missing; test_01 must pass first")
        before_pths = sorted(p.name for p in self.model_dir.glob("*.pth"))
        before_previews = sorted(p.name for p in (self.model_dir / "previews").glob("*")) if (self.model_dir / "previews").is_dir() else []

        job = H.run_task(self.api, "train", self._train_params(epochs=5, save_every_epoch=5),
                         timeout=1800, label="train:qa_mini_samename_5ep", poll=1.0)
        H.save_evidence("train_samename_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        if job["status"] == "error":
            # readable conflict error is acceptable; model must remain intact/consistent
            self.assertJobError(job, log=True)
            self.assertTrue(re.search(r"已存在|同名|覆盖|exist|conflict|模型", job.get("error") or "", re.I),
                            f"same-name error not readable: {job.get('error')}")
            m = self._model()
            self.assertIsNotNone(m, "failed same-name retrain destroyed the existing model")
            self.assertEqual(sorted(p.name for p in self.model_dir.glob("*.pth")), before_pths,
                             "failed same-name retrain changed existing save points")
            H.record_timing("train_samename_behavior", {"behavior": "error", "message": job.get("error", "")[:200]})
            print(f"\n[evidence] same-name retrain -> readable error (model preserved): {job.get('error')}", flush=True)
            return

        self.assertJobDone(job, label="train:qa_mini_samename_5ep")
        # replacement must be clean: exactly the new save points, no stale pth/preview from the old run
        m = self._model()
        self.assertIsNotNone(m, "model vanished after same-name retrain")
        pths = sorted(p.name for p in self.model_dir.glob("*.pth"))
        ck_files = {c["filename"] for c in m["checkpoints"]}
        self.assertEqual(set(pths), ck_files, f"stale pth files left after same-name retrain: disk={pths} listed={sorted(ck_files)}")
        self.assertTrue(all(re.search(r"_5e_\d+s\.pth$", n) or re.search(r"_10e_\d+s\.pth$", n) for n in pths),
                        f"unexpected save points after 5-epoch retrain: {pths}")
        preview_files = sorted(p.name for p in (self.model_dir / "previews").glob("*")) if (self.model_dir / "previews").is_dir() else []
        for c in m["checkpoints"]:
            self.assertIsNotNone(c.get("preview_rel"), f"checkpoint without preview after retrain: {c['id']}")
            pp = self.model_dir / c["preview_rel"]
            self.assertTrue(pp.is_file(), f"preview missing after retrain: {pp}")
        referenced = {Path(c["preview_rel"]).name for c in m["checkpoints"]}
        stale_previews = [n for n in preview_files if n not in referenced]
        self.assertFalse(stale_previews, f"stale preview files left after same-name retrain: {stale_previews}")
        self.assertEqual(len(m["checkpoints"]), 1, f"5-epoch retrain should yield 1 save point, got {[c['filename'] for c in m['checkpoints']]}")
        self.assertTrue(self.model_dir.is_dir())
        H.record_timing("train_samename_behavior", {"behavior": "replaced_cleanly"})
        print(f"\n[evidence] same-name retrain replaced cleanly: before={before_pths} after={pths}", flush=True)

    # ------------------------------------------------------------------ E6
    def test_04_training_errors(self):
        # empty sources
        job = H.run_task(self.api, "train", {
            "name": "qa_bad_empty", "sources": [], "epochs": 1, "batch_size": 2,
            "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
        }, timeout=180, label="train:empty_sources")
        self.assertJobError(job, log=True)
        err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
        self.assertTrue(re.search(r"人声|源|source|音频|素材|为空|empty|至少|missing|不存在", err, re.I),
                        f"empty-sources error not readable: {err[:400]}")
        self.assertFalse((self.models_dir / "qa_bad_empty").exists(), "failed train left a model dir behind")

        # nonexistent stem
        job = H.run_task(self.api, "train", {
            "name": "qa_bad_stem", "sources": [{"project_id": self.pid, "stem_id": "s_nope"}],
            "epochs": 1, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
        }, timeout=180, label="train:bad_stem")
        self.assertJobError(job, log=True)
        self.assertFalse((self.models_dir / "qa_bad_stem").exists(), "failed train left a model dir behind")

        # unsafe model name must not escape rvc_models_dir
        for bad_name in ("../qa_escape", "..", "qa/escape", ""):
            job = H.run_task(self.api, "train", {
                "name": bad_name, "sources": [{"project_id": self.pid, "stem_id": self.voc["id"]}],
                "epochs": 1, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
            }, timeout=600, label=f"train:bad_name:{bad_name!r}", poll=0.5)
            escaped = [p for p in H.WORKSPACE.rglob("*qa_escape*")]
            self.assertFalse(escaped, f"train with name {bad_name!r} escaped models dir: {escaped[:5]}")
            self.assertTrue(self.models_dir.is_dir(), "models dir removed by bad-name training")
            if job["status"] == "done":
                # if accepted, it must be confined to a sanitized dir under rvc_models_dir and listed consistently
                mid = job["result"].get("model_id")
                print(f"[info] train accepted unsafe-ish name {bad_name!r} -> sanitized model_id={mid!r}", flush=True)
                self.assertTrue(mid and "/" not in mid and ".." not in mid, f"unsanitized model id returned: {mid!r}")
                d = (self.models_dir / mid).resolve()
                self.assertTrue(str(d).startswith(str(self.models_dir.resolve())), f"model dir escaped: {d}")
            else:
                self.assertTrue((job.get("error") or "").strip(), "bad-name training failed with empty error")
                print(f"[info] train rejected name {bad_name!r}: {job.get('error')}", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
