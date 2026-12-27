"""G. Robustness: delete/cleanup, concurrency, path traversal, audio cache, failed training, contract reconciliation."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402
from backend.bridge import Api  # noqa: E402

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


class RobustnessTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        # shared separated 15s project (read-only for most tests; tests that mutate it restore state)
        imp = H.run_task(cls.api, "import", {"paths": [str(clips["short_15"])]}, timeout=180, label="rb:shared_import")
        assert imp["status"] == "done", H.job_brief(imp)
        cls.pid = imp["result"]["project_ids"][0]
        sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS},
                         timeout=600, label="rb:shared_separate", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        cls.pdir = config.PROJECTS_DIR / cls.pid
        _proj = next(p for p in cls.api.get_state()["projects"] if p["id"] == cls.pid)
        cls.stems = {s["kind"]: s for s in _proj["stems"]}
        print(f"\n[setup] shared project={cls.pid} stems={list(cls.stems)} clip=15s", flush=True)

    # ------------------------------------------------------------------ helper
    def _import_clip(self, clip: Path, label: str = "imp") -> str:
        job = H.run_task(self.api, "import", {"paths": [str(clip)]}, timeout=240, label=f"rb:{label}")
        self.assertJobDone(job, log=False)
        return job["result"]["project_ids"][0]

    def _consistent_stems(self, pid: str):
        proj = self.project(pid)
        pdir = config.PROJECTS_DIR / pid
        stems_dir = pdir / "stems"
        on_disk = sorted(str(p.relative_to(pdir)).replace(os.sep, "/") for p in stems_dir.rglob("*") if p.is_file()) \
            if stems_dir.is_dir() else []
        rels = sorted(s["rel"] for s in proj["stems"])
        self.assertEqual(rels, on_disk, f"project.json stems != stems/ on disk: json={rels} disk={on_disk}")
        for s in proj["stems"]:
            self.assertTrue((pdir / s["rel"]).is_file(), f"listed stem file missing: {s['rel']}")
        return proj

    # ------------------------------------------------------------------ G1
    def test_01_delete_project_and_active(self):
        clips = H.ensure_clips()
        # delete active project
        p1 = self._import_clip(clips["short_15"], "del1")
        self.api.set_active_project(p1)
        d1 = config.PROJECTS_DIR / p1
        self.assertTrue(d1.is_dir())
        self.assertTrue(self.api.delete_project(p1))
        self.assertFalse(d1.exists(), f"project dir still exists after delete_project: {d1}")
        st = self.state()
        self.assertNotIn(p1, [p["id"] for p in st["projects"]])
        self.assertIsNone(st["active_project_id"], "deleting the active project must clear active_project_id")
        H.save_evidence("delete_project.json", {"deleted": p1, "active_after": st["active_project_id"],
                                               "projects_after": [p["id"] for p in st["projects"]]})

        # delete a non-active project -> active stays
        p2 = self._import_clip(clips["short_15"], "del2")
        p3 = self._import_clip(clips["short_15"], "del3")
        self.api.set_active_project(p3)
        self.assertTrue(self.api.delete_project(p2))
        self.assertFalse((config.PROJECTS_DIR / p2).exists())
        self.assertEqual(self.state()["active_project_id"], p3, "deleting non-active project changed active_project_id")
        # deleting a nonexistent (but valid-format) project is harmless / idempotent
        r = self.api.delete_project("p_00000000")
        self.assertIn(r, (True, False))
        # malformed IDs are rejected by the store's path-containment validation (R-01), with a readable error
        for bad_pid in ("p_does_not_exist", "../../x", "../..", "", "/tmp"):
            with self.assertRaises(Exception) as ctx:
                self.api.delete_project(bad_pid)
            self.assertTrue(str(ctx.exception).strip(), f"delete_project({bad_pid!r}) raised empty error")
        self.assertIsNone(self.api.job("j_does_not_exist"))
        # cleanup
        self.api.delete_project(p3)
        self.assertIsNone(self.state()["active_project_id"])

    # ------------------------------------------------------------------ G3 / G5
    def test_02_missing_audio_and_unknown_task(self):
        p1 = self.pid
        voc = self.stems["vocals"]
        voc_path = self.pdir / voc["rel"]
        # hide the stem file behind the app's back -> audio() must give a readable error
        backup = voc_path.with_suffix(".wav.qa_bak")
        voc_path.rename(backup)
        with self.assertRaises(Exception) as ctx:
            self.api.audio(p1, voc["id"])
        msg = str(ctx.exception)
        self.assertTrue(msg.strip(), "missing-stem audio() error is empty")
        self.assertTrue(any(k in msg for k in ("丢失", "不存在", "文件", "missing", "not found", "No such")),
                        f"missing-stem error not readable: {msg}")
        backup.rename(voc_path)  # restore for the remaining tests

        # unknown task -> readable error (not a silent hang / KeyError leak)
        with self.assertRaises(Exception) as ctx:
            self.api.submit("definitely_not_a_task", {})
        msg = str(ctx.exception)
        self.assertTrue(msg.strip())
        self.assertIn("task", (msg + " unknown").lower())
        # unknown task name does not create a job entry
        # (submit raises before job creation; jobs list must not include a broken job)
        jobs_list = self.api.jobs(50)
        self.assertIsInstance(jobs_list, list)
        for j in jobs_list:
            self.assertIn(j["status"], ("queued", "running", "done", "error"))
        # unknown project for export_mix / train handled in other modules; unknown project separate in separate module
        # unknown job id
        self.assertIsNone(self.api.job("j_nope"))

    # ------------------------------------------------------------------ G4
    def test_03_concurrent_submits(self):
        clips = H.ensure_clips()
        # (a) two imports at once
        before = {p["id"] for p in self.state()["projects"]}
        j1 = H.submit(self.api, "import", {"paths": [str(clips["short_25"])]})
        j2 = H.submit(self.api, "import", {"paths": [str(clips["multi_40"])]})
        r1 = H.wait_job(self.api, j1, timeout=300, label="concurrent:import1")
        r2 = H.wait_job(self.api, j2, timeout=300, label="concurrent:import2")
        self.assertJobDone(r1, log=False)
        self.assertJobDone(r2, log=False)
        new_ids = {r1["result"]["project_ids"][0], r2["result"]["project_ids"][0]}
        self.assertEqual(len(new_ids), 2)
        after = {p["id"] for p in self.state()["projects"]}
        self.assertTrue(new_ids.issubset(after), f"concurrent imports lost projects: {new_ids - after}")
        self.assertEqual(after - before, new_ids)
        for pid in new_ids:
            pdir = config.PROJECTS_DIR / pid
            self.assertTrue((pdir / "project.json").is_file())
            proj = json.loads((pdir / "project.json").read_text("utf-8"))
            self.assertTrue((pdir / proj["source"]["rel"]).is_file(), f"concurrent import missing audio: {pid}")

        # (b) two tasks on the SAME project at once: the 2nd submit must be rejected (one heavy job per project)
        pid = self._import_clip(clips["short_15"], "race")
        ja = H.submit(self.api, "separate", {"project_id": pid, "options": dict(FAST_OPTS, vocal_model="hq3")})
        rejected = False
        reject_msg = ""
        try:
            H.submit(self.api, "separate", {"project_id": pid, "options": dict(FAST_OPTS, vocal_model="kim")})
        except Exception as exc:
            rejected = True
            reject_msg = str(exc)
        self.assertTrue(rejected, "second task on the same project should be rejected while one is running (R-07)")
        self.assertTrue(re.search(r"运行|任务|等待|busy|running", reject_msg, re.I), f"reject message not readable: {reject_msg}")
        ra = H.wait_job(self.api, ja, timeout=900, label="concurrent:sep_same_project", poll=0.4)
        self.assertJobDone(ra, log=False)
        H.save_evidence("concurrent_separate_same_project.json", {
            "first": {"status": ra["status"], "elapsed": ra.get("_elapsed")},
            "second_submit": {"rejected": rejected, "message": reject_msg},
        })
        print(f"\n[evidence] same-project 2nd submit rejected: {reject_msg!r}; first job: {ra['status']} ({ra.get('_elapsed')}s)", flush=True)
        proj = self._consistent_stems(pid)
        self.assertEqual(proj["state"], "separated")
        self.assertEqual(len(proj["stems"]), 2)
        self.assertIn("instrumental", {s["kind"] for s in proj["stems"]})
        self.assertIn("vocals", {s["kind"] for s in proj["stems"]})
        pdir = config.PROJECTS_DIR / pid
        bad_dirs = [str(d.relative_to(pdir)) for d in pdir.rglob("*") if d.is_dir() and any(
            k in d.name.lower() for k in ("tmp", "temp", "raw", "dereverb", "denoise"))]
        self.assertFalse(bad_dirs, f"concurrent separate left temp dirs: {bad_dirs}")

        # (c) different projects may run in parallel: both submits accepted and both complete
        pid_c = self._import_clip(clips["short_15"], "par_c")
        pid_d = self._import_clip(clips["short_15"], "par_d")
        jc = H.submit(self.api, "separate", {"project_id": pid_c, "options": FAST_OPTS})
        jd = H.submit(self.api, "separate", {"project_id": pid_d, "options": FAST_OPTS})
        rc = H.wait_job(self.api, jc, timeout=900, label="concurrent:sep_par_c", poll=0.4)
        rd = H.wait_job(self.api, jd, timeout=900, label="concurrent:sep_par_d", poll=0.4)
        self.assertJobDone(rc, log=False)
        self.assertJobDone(rd, log=False)
        for px in (pid_c, pid_d):
            proj = self._consistent_stems(px)
            self.assertEqual(proj["state"], "separated")
            self.assertGreaterEqual(len(proj["stems"]), 2)
        print(f"\n[evidence] parallel separates on different projects: c={rc['_elapsed']}s d={rd['_elapsed']}s", flush=True)

    # ------------------------------------------------------------------ R-06 cache refresh
    def test_04_audio_cache_refresh_after_reseparate(self):
        clips = H.ensure_clips()
        pid = self._import_clip(clips["short_15"], "cache")
        sep1 = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                          timeout=600, label="rb:cache_sep1", poll=0.4)
        self.assertJobDone(sep1, log=False)
        proj1 = self.project(pid)
        v1 = next(s for s in proj1["stems"] if s["kind"] == "vocals")
        p1 = self.api.audio(pid, v1["id"])
        raw1 = base64.b64decode(p1["b64"])
        h1 = sha_bytes(raw1)
        # same stem twice -> cache hit should be identical
        p1b = self.api.audio(pid, v1["id"])
        self.assertEqual(sha_bytes(base64.b64decode(p1b["b64"])), h1, "audio() not deterministic for same stem")
        # re-separate with a different vocal model (different audio, likely same rel path stems/vocals.wav)
        sep2 = H.run_task(self.api, "separate", {"project_id": pid, "options": dict(FAST_OPTS, vocal_model="kim")},
                          timeout=900, label="rb:cache_sep2", poll=0.4)
        self.assertJobDone(sep2, log=False)
        proj2 = self.project(pid)
        v2 = next(s for s in proj2["stems"] if s["kind"] == "vocals")
        self.assertNotEqual(v2["id"], v1["id"])
        p2 = self.api.audio(pid, v2["id"])
        raw2 = base64.b64decode(p2["b64"])
        h2 = sha_bytes(raw2)
        print(f"\n[evidence] audio cache: sep1 rel={v1['rel']} b64sha={h1[:12]} ({len(raw1)}B); "
              f"sep2 rel={v2['rel']} b64sha={h2[:12]} ({len(raw2)}B); urls/rel same={v1['rel'] == v2['rel']}", flush=True)
        self.assertNotEqual(h1, h2, "audio() returned stale cached payload after re-separate (R-06)")
        # payload duration reflects the new stem
        self.assertLess(abs(p2["duration"] - v2["duration"]), 0.6)
        H.save_evidence("audio_cache.json", {"v1": {"rel": v1["rel"], "sha": h1, "dur": p1["duration"]},
                                             "v2": {"rel": v2["rel"], "sha": h2, "dur": p2["duration"]}})

    # ------------------------------------------------------------------ R-04 runtime training failure
    def test_05_failed_training_must_error(self):
        clips = H.ensure_clips()
        pid = self._import_clip(clips["tiny_12"], "corrupt")
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                         timeout=600, label="rb:corrupt_sep", poll=0.4)
        self.assertJobDone(sep, log=False)
        proj = self.project(pid)
        voc = next(s for s in proj["stems"] if s["kind"] == "vocals")
        voc_path = config.PROJECTS_DIR / pid / voc["rel"]
        # corrupt the stem audio (not decodable): a runtime failure inside training must surface as job error
        voc_path.write_bytes(b"NOT_A_WAV_FILE" * 100)
        bad_name = "qa_corrupt_src"
        job = H.run_task(self.api, "train", {
            "name": bad_name,
            "sources": [{"project_id": pid, "stem_id": voc["id"]}],
            "epochs": 2, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
            "preview": {"project_id": pid, "stem_id": voc["id"]},
        }, timeout=900, label="train:corrupt_source", poll=0.5)
        H.save_evidence("train_corrupt_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        print("\n[job corrupt-train] " + H.job_brief(job), flush=True)
        self.assertNotIn("timeout", job, "training on corrupt input hung")
        self.assertEqual(job["status"], "error",
                         f"training on corrupt audio must fail with error, got {job['status']} result={job.get('result')} (R-04)")
        self.assertTrue((job.get("error") or "").strip(), "failed training error message is empty")
        # no broken model directory left visible / listed
        mdir = Path(self.state()["settings"]["rvc_models_dir"]) / bad_name
        listed = [m["id"] for m in self.state()["models"]]
        self.assertNotIn(bad_name, listed, f"failed training left a model listed: {listed}")
        print(f"[evidence] corrupt training -> error={job.get('error')!r}; model dir exists={mdir.exists()}", flush=True)
        self.assertFalse(mdir.exists(), f"failed training left partial model dir behind: {mdir}")

    # ------------------------------------------------------------------ R-01 path traversal (sacrificial workspace)
    def test_06_path_traversal_rejected(self):
        root = H.QA_ROOT / "trav"
        shutil.rmtree(root, ignore_errors=True)
        ws = root / "workspace"
        (ws / "projects").mkdir(parents=True)
        (ws / "models" / "rvc" / "legit_del").mkdir(parents=True)
        (ws / "models" / "rvc" / "legit_del" / "dummy.pth").write_text("x")
        sentinels = {
            "ws": ws / "sentinel_ws",
            "root": root / "sentinel_root",
            "abs": root / "sentinel_abs",
            "projects_parent": root / "sentinel_parent",
        }
        for p in sentinels.values():
            p.mkdir(parents=True, exist_ok=True)
            (p / "keep.txt").write_text("keep", "utf-8")
        # a legitimate project dir that should be deletable
        legit = ws / "projects" / "p_deadbeef"
        legit.mkdir(parents=True)
        (legit / "project.json").write_text(json.dumps({"id": "p_deadbeef", "name": "legit"}), "utf-8")
        # settings for the sacrificial workspace
        (ws / "settings.json").write_text(json.dumps({
            "uvr_python": str(H.BRIDGE_PY), "rvc_dir": str(H.RVC_DIR), "rvc_python": str(H.RVC_PY),
            "uvr_models_dir": str(H.UVR_MODELS_SRC), "rvc_models_dir": str(ws / "models" / "rvc"),
            "ffmpeg": H.FFMPEG,
        }), "utf-8")
        out_file = H.EVIDENCE / "traversal_result.json"
        code = f"""
import json, sys, traceback
sys.path.insert(0, {str(H.REPO)!r})
from backend.bridge import Api
api = Api()
bad_project_ids = ["../sentinel_ws", "../../sentinel_root", {str(sentinels['abs'])!r},
                   str({str(root)!r}), "..", "../..", "", "../projects"]
res = {{"delete_project": {{}}, "delete_model": {{}}}}
for bad in bad_project_ids:
    try:
        res["delete_project"][bad] = repr(api.delete_project(bad))
    except Exception as exc:
        res["delete_project"][bad] = "ERR: " + str(exc)[:160]
bad_model_ids = ["..", "../..", {str(sentinels['abs'])!r}, str({str(root)!r}), ""]
for bad in bad_model_ids:
    try:
        res["delete_model"][bad] = repr(api.delete_model(bad))
    except Exception as exc:
        res["delete_model"][bad] = "ERR: " + str(exc)[:160]
try:
    res["legit_project_delete"] = repr(api.delete_project("p_deadbeef"))
except Exception as exc:
    res["legit_project_delete"] = "ERR: " + str(exc)[:160]
try:
    res["legit_model_delete"] = repr(api.delete_model("legit_del"))
except Exception as exc:
    res["legit_model_delete"] = "ERR: " + str(exc)[:160]
open({str(out_file)!r}, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=2))
"""
        env = dict(os.environ)
        env["MUSIC_COVER_DATA"] = str(ws)
        env["PYTHONPATH"] = str(H.REPO)
        proc = subprocess.run([str(H.BRIDGE_PY), "-c", code], capture_output=True, text=True,
                              env=env, timeout=180, cwd=str(H.REPO))
        print(f"\n[evidence] traversal probe rc={proc.returncode}; stderr_tail={proc.stderr[-400:]!r}", flush=True)
        res = json.loads(out_file.read_text("utf-8")) if out_file.is_file() else {}
        H.save_evidence("traversal_probe.json", {"rc": proc.returncode, "result": res,
                                                 "sentinel_alive": {k: (p / "keep.txt").is_file() for k, p in sentinels.items()},
                                                 "root_alive": root.is_dir(), "ws_alive": ws.is_dir()})
        # 1) nothing outside the workspace was deleted
        for k, p in sentinels.items():
            self.assertTrue((p / "keep.txt").is_file(), f"path traversal deleted sentinel {k} ({p})! result={res}")
        # 2) workspace still alive (traversal ids like '..' must not nuke it)
        self.assertTrue(ws.is_dir(), f"path traversal deleted the workspace! result={res}")
        self.assertTrue((ws / "models" / "rvc").is_dir(), f"path traversal deleted models dir! result={res}")
        # 3) traversal attempts must be rejected (raise or False), never return True
        for kind in ("delete_project", "delete_model"):
            for bad, r in (res.get(kind) or {}).items():
                self.assertFalse(str(r) == "True", f"{kind}({bad!r}) returned True (accepted traversal): {res}")
        print(f"[evidence] traversal rejections: {json.dumps(res, ensure_ascii=False)}", flush=True)
        # 4) legitimate deletion still works (fix must not over-block)
        self.assertFalse(legit.exists(), f"legit project p_deadbeef not deleted: {res.get('legit_project_delete')}")
        self.assertFalse((ws / "models" / "rvc" / "legit_del").exists(),
                         f"legit model dir not deleted: {res.get('legit_model_delete')}")

    # ------------------------------------------------------------------ G7 upload with Chinese/space name
    def test_07_upload_chinese_filename(self):
        clips = H.ensure_clips()
        raw = clips["short_15"].read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        fname = "颜人中 - 测试 (伴奏) [live] + x.mp3"
        res = self.api.save_upload(fname, "data:audio/mpeg;base64," + b64)
        self.assertIsInstance(res, dict)
        p = Path(res["path"])
        self.assertTrue(p.is_file(), f"save_upload file missing: {p}")
        self.assertTrue(str(p.resolve()).startswith(str(config.UPLOADS_DIR.resolve())), f"upload escaped uploads dir: {p}")
        self.assertEqual(p.stat().st_size, len(raw), "uploaded bytes differ")
        self.assertTrue(p.name.endswith(".mp3"), f"upload lost extension: {p.name}")
        self.assertTrue(any("\u4e00" <= ch <= "\u9fff" for ch in p.name), f"Chinese filename stripped: {p.name}")
        self.assertNotIn("/", p.name)
        # import the uploaded file
        job = H.run_task(self.api, "import", {"paths": [str(p)]}, timeout=240, label="rb:import_upload")
        self.assertJobDone(job, log=False)
        pid = job["result"]["project_ids"][0]
        proj = self.project(pid)
        self.assertTrue(proj["name"].strip(), "imported upload project name empty")
        self.assertTrue(("测试" in proj["name"]) or ("伴奏" in proj["name"]), f"project name lost Chinese text: {proj['name']!r}")
        self.assertTrue((config.PROJECTS_DIR / pid / proj["source"]["rel"]).is_file())
        print(f"\n[evidence] save_upload -> {p.name}; import -> {pid} name={proj['name']!r}", flush=True)

    # ------------------------------------------------------------------ G6 contract reconciliation
    def test_08_contract_reconciliation(self):
        st = self.state()
        H.save_evidence("state_full_sample.json", st)
        # top-level
        for k in ("version", "platform", "workspace", "engines", "deps", "models", "projects",
                  "active_project_id", "settings", "recent_jobs"):
            self.assertIn(k, st)
        # projects / stems
        project_keys = {"id", "name", "created_at", "updated_at", "state", "source", "stems"}
        stem_keys = {"id", "kind", "label", "rel", "duration", "sample_rate", "channels",
                     "source_stem_id", "model_id", "checkpoint_id", "model_label", "created_at"}
        valid_kinds = {"instrumental", "vocals", "speaker", "chorus", "converted"}
        problems = []
        for p in st["projects"]:
            miss = project_keys - set(p.keys())
            if miss:
                problems.append(f"project {p.get('id')} missing {sorted(miss)}")
            self.assertIn(p.get("state"), ("imported", "separated"), f"bad project state: {p.get('state')}")
            for k in ("filename", "rel", "duration", "sample_rate", "channels", "format", "size"):
                if k not in (p.get("source") or {}):
                    problems.append(f"project {p.get('id')} source missing {k}")
            for s in p.get("stems", []):
                miss = stem_keys - set(s.keys())
                if miss:
                    problems.append(f"stem {s.get('id')} missing {sorted(miss)}")
                if s.get("kind") not in valid_kinds:
                    problems.append(f"stem {s.get('id')} invalid kind {s.get('kind')!r}")
                if s.get("kind") == "converted":
                    if not s.get("source_stem_id"):
                        problems.append(f"converted stem {s.get('id')} missing source_stem_id")
                    if not s.get("model_id"):
                        problems.append(f"converted stem {s.get('id')} missing model_id")
        # models / checkpoints
        model_keys = {"id", "dir", "name", "source", "checkpoints", "active_checkpoint_id", "index_rel", "created_at"}
        ck_keys = {"id", "label", "epoch", "step", "filename", "rel", "preview_rel", "preview_duration"}
        for m in st["models"]:
            miss = model_keys - set(m.keys())
            if miss:
                problems.append(f"model {m.get('id')} missing {sorted(miss)}")
            if m.get("source") not in ("trained", "imported"):
                problems.append(f"model {m.get('id')} bad source {m.get('source')!r}")
            for c in m.get("checkpoints", []):
                miss = ck_keys - set(c.keys())
                if miss:
                    problems.append(f"checkpoint {c.get('id')} missing {sorted(miss)}")
        # jobs summaries
        job_keys = {"id", "task", "status", "progress", "stage", "message", "created_at", "updated_at"}
        for j in st["recent_jobs"]:
            miss = job_keys - set(j.keys())
            if miss:
                problems.append(f"job {j.get('id')} missing {sorted(miss)}")
            if j.get("status") not in ("queued", "running", "done", "error"):
                problems.append(f"job {j.get('id')} bad status {j.get('status')!r}")
        self.assertFalse(problems, "contract reconciliation problems:\n" + "\n".join(problems))
        # sanitized sample for the report: drop absolute /Users paths? keep relative shapes + counts
        sample = {
            "version": st["version"], "platform": st["platform"], "workspace": st["workspace"],
            "engines": st["engines"],
            "deps": [{k: d.get(k) for k in ("id", "label", "module", "kind", "size_mb")} for d in st["deps"]],
            "tasks": st.get("tasks"), "task_errors": st.get("task_errors"),
            "counts": {"projects": len(st["projects"]), "models": len(st["models"]), "recent_jobs": len(st["recent_jobs"])},
            "project_sample": next((p for p in st["projects"] if p["stems"]), None),
            "model_sample": st["models"][0] if st["models"] else None,
            "job_sample": st["recent_jobs"][0] if st["recent_jobs"] else None,
            "settings": st["settings"],
        }
        p = H.REPO / "docs" / "screenshots" / "state_sample.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(sample, ensure_ascii=False, indent=2, default=str), "utf-8")
        print(f"\n[evidence] contract reconciliation PASS: projects={len(st['projects'])} models={len(st['models'])} "
              f"stem kinds={sorted({s['kind'] for p in st['projects'] for s in p['stems']})}; sample -> {p}", flush=True)


    # ------------------------------------------------------------------ delete while running rejected
    def test_09_delete_while_running_rejected(self):
        pid = self.pid
        # start a real re-separate (15s UVR takes tens of seconds) and try to delete while it runs
        job_id = H.submit(self.api, "separate", {"project_id": pid, "options": FAST_OPTS})
        t0 = time.perf_counter()
        status = None
        while time.perf_counter() - t0 < 30:
            j = self.api.job(job_id)
            status = j.get("status") if j else None
            if status in ("running", "done", "error"):
                break
            time.sleep(0.05)
        self.assertEqual(status, "running", f"job did not start running in time (status={status})")
        pdir = config.PROJECTS_DIR / pid
        rejected = False
        msg = ""
        try:
            r = self.api.delete_project(pid)
            if r:
                self.fail("delete_project returned True while a separate job was running (should be rejected)")
        except Exception as exc:
            rejected = True
            msg = str(exc)
        self.assertTrue(rejected, "delete_project while running was not rejected with a readable error")
        self.assertTrue(msg.strip(), "delete-while-running error message is empty")
        self.assertTrue(re.search(r"运行|任务|等待|busy|running", msg, re.I), f"error not readable: {msg}")
        self.assertTrue(pdir.is_dir(), "project dir deleted while job running!")
        self.assertTrue((pdir / "project.json").is_file(), "project.json deleted while job running!")
        # delete_stem while running should also be rejected
        stems = self.project(pid)["stems"]
        if stems:
            sid = stems[0]["id"]
            try:
                r = self.api.delete_stem(pid, sid)
                self.assertFalse(r, "delete_stem returned True while a job was running")
            except Exception as exc:
                self.assertTrue(str(exc).strip())
                self.assertTrue(re.search(r"运行|任务|等待|busy|running", str(exc), re.I), f"error not readable: {exc}")
        # the running job must still complete successfully
        job = H.wait_job(self.api, job_id, timeout=900, label="rb:running_delete_guard", poll=0.4)
        self.assertJobDone(job, log=False)
        proj = self._consistent_stems(pid)
        self.assertEqual(proj["state"], "separated")
        # once idle, deletion is allowed again
        self.assertTrue(self.api.delete_project(pid))
        self.assertFalse(pdir.exists())
        print(f"\n[evidence] delete-while-running rejected: {msg!r}; job completed ({job['_elapsed']}s); "
              f"delete after idle OK", flush=True)

    # ------------------------------------------------------------------ corrupt original -> separate error
    def test_10_corrupt_source_separate_errors(self):
        clips = H.ensure_clips()
        pid = self._import_clip(clips["short_15"], "corrupt_src")
        proj = self.project(pid)
        src = config.PROJECTS_DIR / pid / proj["source"]["rel"]
        src.write_bytes(b"NOT_AN_AUDIO_FILE" * 200)
        job = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                         timeout=300, label="separate:corrupt_original", poll=0.3)
        self.assertNotIn("timeout", job, "separate on corrupt source hung")
        self.assertJobError(job, log=True)
        self.assertTrue((job.get("error") or "").strip(), "corrupt-source error is empty")
        pdir = config.PROJECTS_DIR / pid
        bad = [str(d.relative_to(pdir)) for d in pdir.rglob("*") if d.is_dir() and any(
            k in d.name.lower() for k in ("tmp", "temp", "raw"))]
        self.assertFalse(bad, f"failed separate left temp dirs: {bad}")
        proj2 = self.project(pid)
        self.assertEqual(proj2["state"], "imported")
        self.assertEqual(proj2["stems"], [])

    # ------------------------------------------------------------------ deps download failure -> job error
    def test_11_deps_download_failure_errors(self):
        """A failing dependency download must surface as a readable job error, leaving no partial files."""
        root = H.QA_ROOT / "depsfail"
        shutil.rmtree(root, ignore_errors=True)
        ws = root / "workspace"
        models = ws / "models" / "uvr"
        models.mkdir(parents=True, exist_ok=True)
        (ws / "settings.json").write_text(json.dumps({
            "uvr_python": str(H.BRIDGE_PY), "rvc_dir": str(H.RVC_DIR), "rvc_python": str(H.RVC_PY),
            "uvr_models_dir": str(models), "rvc_models_dir": str(ws / "models" / "rvc"),
            "ffmpeg": H.FFMPEG,
        }), "utf-8")
        out_file = H.EVIDENCE / "deps_fail_result.json"
        code = f"""
import json, sys, time
sys.path.insert(0, {str(H.REPO)!r})
from backend.bridge import Api
api = Api()
st = api.get_state()
dep_ids = [d.get("id") for d in st.get("deps", [])]
res = {{"dep_ids": dep_ids, "engines": {{k: v.get("ok") for k, v in st["engines"].items()}}}}
try:
    jid = api.submit("download_deps", {{}})["id"]
    t0 = time.time()
    while time.time() - t0 < 120:
        j = api.job(jid)
        if j and j.get("status") in ("done", "error"):
            res["job"] = {{"status": j["status"], "error": j.get("error"), "elapsed": round(time.time() - t0, 2),
                           "log_tail": (j.get("log") or [])[-8:], "result": j.get("result")}}
            break
        time.sleep(0.2)
    else:
        res["job"] = {{"status": "timeout"}}
except Exception as exc:
    res["submit_error"] = repr(exc)
open({str(out_file)!r}, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=2))
"""
        # make the probe fail fast: route HTTP(S) through a closed local port; keep localhost direct
        env = dict(os.environ)
        env["MUSIC_COVER_DATA"] = str(ws)
        env["PYTHONPATH"] = str(H.REPO)
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
            env[k] = "http://127.0.0.1:9"
        env["NO_PROXY"] = "localhost,127.0.0.1,::1"
        env["no_proxy"] = "localhost,127.0.0.1,::1"
        proc = subprocess.run([str(H.BRIDGE_PY), "-c", code], capture_output=True, text=True,
                              env=env, timeout=200, cwd=str(H.REPO))
        print(f"\n[evidence] deps-fail probe rc={proc.returncode}; stderr_tail={proc.stderr[-500:]!r}", flush=True)
        self.assertTrue(out_file.is_file(), f"deps-fail probe produced no result; stderr={proc.stderr[-800:]}")
        res = json.loads(out_file.read_text("utf-8"))
        H.save_evidence("deps_fail_probe.json", res)
        self.assertIn("uvr.hq3", res.get("dep_ids", []), f"expected missing UVR models in sacrificial workspace: {res.get('dep_ids')}")
        job = res.get("job") or {}
        self.assertNotEqual(job.get("status"), "timeout", "download_deps hung on failing network")
        self.assertEqual(job.get("status"), "error",
                         f"dependency download failure must produce an error job, got: {job}")
        err = (job.get("error") or "") + " " + " ".join(job.get("log_tail") or [])
        self.assertTrue(re.search(r"下载失败|失败|网络|代理|download", err, re.I), f"error not readable: {err[:400]}")
        self.assertTrue(any("失败" in ln or "下载失败" in ln for ln in (job.get("log_tail") or [])),
                        f"log should report failures: {job.get('log_tail')}")
        # no partial/temp files left behind by failed downloads
        leftovers = [str(p.relative_to(ws)) for p in ws.rglob("*") if p.is_file()
                     and (p.suffix in (".part", ".tmp", ".download") or p.name.startswith("archive"))]
        self.assertFalse(leftovers, f"failed downloads left partial files: {leftovers[:10]}")
        print(f"[evidence] deps download failure -> job error: {job.get('error')!r}; dep_ids={res.get('dep_ids')}; "
              f"elapsed={job.get('elapsed')}s", flush=True)

    # ------------------------------------------------------------------ deps empty -> no-op success
    def test_12_deps_download_noop_when_complete(self):
        st = self.state()
        deps = st.get("deps", [])
        if deps:
            print(f"\n[info] workspace deps not empty ({[d.get('id') for d in deps]}); "
                  f"no-op download check skipped here (covered by state tests / failing path)", flush=True)
            return
        job = H.run_task(self.api, "download_deps", {}, timeout=120, label="deps:noop")
        self.assertJobDone(job, label="deps:noop")
        self.assertEqual(job["result"].get("downloaded"), [])
        self.assertIn("均已就绪", "\n".join(job.get("log") or []))
        print("\n[evidence] download_deps with complete workspace -> done, downloaded=[] (no network)", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
