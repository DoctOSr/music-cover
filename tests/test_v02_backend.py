"""v0.2 backend tests: ephemeral import, export_mix files, convert_file, train files,
audio_file/get_project/cleanup_tool_projects, path validation matrix (traversal / symlink / prefix).

Uses the real pipeline (UVR hq3 for one 15s clip) and real test01 / Applio (small 1-5 epoch runs).
Run alone (no concurrent training/UVR):  tests/run_all.py --only v02_backend
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import time
import unittest
from pathlib import Path

import numpy as np

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

CORE_TASKS = {"import", "separate", "convert", "convert_file", "import_model", "preview_checkpoints", "train", "export_mix", "download_deps"}
FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}
MODEL = "test01"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


class V02BackendTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        cls.mp3 = H.copy_into_workspace(clips["short_15"], "uploads", "v02_vocal_15s.mp3")
        cls.wav = H.copy_into_workspace(clips["tiny_12"], "uploads", "v02_ref_12s.wav")
        cls.outside_dir = H.QA_ROOT / "outside"
        cls.outside_dir.mkdir(parents=True, exist_ok=True)
        cls.outside_wav = cls.outside_dir / "outside_evil.wav"
        shutil.copy2(clips["tiny_12"], cls.outside_wav)
        cls.sibling_dir = Path(str(H.WORKSPACE) + "-outside")
        cls.sibling_dir.mkdir(parents=True, exist_ok=True)
        (cls.sibling_dir / "evil.wav").write_bytes(cls.outside_wav.read_bytes())
        # real 15s project: import + hq3 separate -> real vocal/instrumental files inside workspace
        imp = H.run_task(cls.api, "import", {"paths": [str(cls.mp3)]}, timeout=180, label="v02:import")
        assert imp["status"] == "done", H.job_brief(imp)
        cls.pid = imp["result"]["project_ids"][0]
        cls.pdir = config.PROJECTS_DIR / cls.pid
        sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS},
                         timeout=600, label="v02:separate_15s", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        st = cls.api.get_state()
        proj = next(p for p in st["projects"] if p["id"] == cls.pid)
        cls.stems = {s["kind"]: s for s in proj["stems"]}
        cls.vocals = cls.pdir / cls.stems["vocals"]["rel"]
        cls.instr = cls.pdir / cls.stems["instrumental"]["rel"]
        cls.model = next(m for m in st["models"] if m["id"] == MODEL)
        cls.ckpt_id = cls.model["active_checkpoint_id"]
        cls.vocals_sha = sha(cls.vocals)
        cls.evidence: dict = {}
        print(f"\n[setup] project={cls.pid} vocals={cls.vocals.name} ({H.duration(cls.vocals)}s) "
              f"instr={cls.instr.name} ckpt={cls.ckpt_id} version={st['version']}", flush=True)

    def tearDown(self):
        if self.evidence:
            H.save_evidence("v02_backend_evidence.json", self.evidence)

    def _workspace_files(self, sub: str) -> list[str]:
        d = H.WORKSPACE / sub
        return sorted(str(p.relative_to(H.WORKSPACE)) for p in d.rglob("*") if p.is_file()) if d.is_dir() else []

    # ------------------------------------------------------------------ 01
    def test_01_state_tasks_version_and_get_project(self):
        st = self.state()
        H.save_evidence("v02_state.json", st)
        tasks = set(st["tasks"])
        missing = CORE_TASKS - tasks
        self.assertFalse(missing, f"tasks missing v0.2 contract tasks: {missing}; got={sorted(tasks)}")
        self.assertEqual(len(tasks), 9, f"expected 9 contract tasks (incl import_model), got {sorted(tasks)}")
        # version: v0.2 -> 0.2.x
        self.assertRegex(st["version"], r"^0\.2\.\d+$", f"app version should be 0.2.x, got {st['version']!r}")
        # new bridge methods exist on Api
        for name in ("audio_file", "get_project", "cleanup_tool_projects"):
            self.assertTrue(callable(getattr(self.api, name, None)), f"Api missing v0.2 method {name}")
        # rvc.TASKS includes convert_file
        import importlib
        rvc_mod = importlib.import_module("backend.rvc")
        self.assertIn("convert_file", rvc_mod.TASKS)
        self.assertIn("convert", rvc_mod.TASKS)
        self.assertIn("preview_checkpoints", rvc_mod.TASKS)
        # get_project
        proj = self.api.get_project(self.pid)
        self.assertEqual(proj["id"], self.pid)
        self.assertEqual(proj["source"]["rel"], self.project(self.pid)["source"]["rel"])
        self.assertIsNone(self.api.get_project("p_00000000"))
        self.assertIsNone(self.api.get_project("not-a-valid-id"))
        self.assertIsNone(self.api.get_project("../../etc/passwd"))
        # normal project is not ephemeral
        self.assertFalse(proj.get("ephemeral"), "normal project must not carry ephemeral=True")
        # state has no pywebview dependency: engines/tasks unchanged shape
        self.assertIn("uvr", st["engines"])
        self.assertEqual(st["engines"]["uvr"]["ok"], True)

    # ------------------------------------------------------------------ 02
    def test_02_ephemeral_import_and_cleanup(self):
        before = {p["id"] for p in self.state()["projects"]}
        # ephemeral import: flag + name prefix "临时 · "; does NOT steal active_project_id
        self.api.set_active_project(self.pid)
        j1 = H.run_task(self.api, "import", {"paths": [str(self.wav)], "ephemeral": True}, timeout=180, label="v02:ephemeral_import")
        self.assertJobDone(j1, log=False)
        ep1 = j1["result"]["project_ids"][0]
        p1 = self.api.get_project(ep1)
        self.assertTrue(p1.get("ephemeral"), f"ephemeral project not flagged: {p1.get('ephemeral')}")
        self.assertTrue(p1["name"].startswith("临时 · "), f"ephemeral name should start with '临时 · ', got {p1['name']!r}")
        self.assertIn("v02_ref_12s", p1["name"])
        self.assertEqual(p1["state"], "imported")
        self.assertEqual(self.state()["active_project_id"], self.pid,
                         "ephemeral import changed active_project_id (tool pages must not affect current project)")
        # explicit ephemeral:false is a normal project
        j2 = H.run_task(self.api, "import", {"paths": [str(self.wav)], "ephemeral": False}, timeout=180, label="v02:normal_import")
        self.assertJobDone(j2, log=False)
        n2 = j2["result"]["project_ids"][0]
        self.assertFalse(self.api.get_project(n2).get("ephemeral"), "explicit ephemeral:false must not be ephemeral")
        # custom project name on import (new-project page): name param
        j3 = H.run_task(self.api, "import", {"paths": [str(self.wav)], "name": "我的自定义项目名"}, timeout=180, label="v02:named_import")
        self.assertJobDone(j3, log=False)
        n3 = j3["result"]["project_ids"][0]
        p3 = self.api.get_project(n3)
        self.assertEqual(p3["name"], "我的自定义项目名", f"import name param not applied: {p3['name']!r}")
        self.assertFalse(p3.get("ephemeral"))
        # custom name + ephemeral
        j4 = H.run_task(self.api, "import", {"paths": [str(self.wav)], "name": "临时工具素材", "ephemeral": True}, timeout=180, label="v02:ephemeral_named")
        self.assertJobDone(j4, log=False)
        e4 = j4["result"]["project_ids"][0]
        p4 = self.api.get_project(e4)
        self.assertEqual(p4["name"], "临时 · 临时工具素材", f"ephemeral custom name mismatch: {p4['name']!r}")
        # another ephemeral (active check) -- active must remain the normal project
        self.api.set_active_project(self.pid)
        j4b = H.run_task(self.api, "import", {"paths": [str(self.wav)], "ephemeral": True}, timeout=180, label="v02:ephemeral_active_check")
        self.assertJobDone(j4b, log=False)
        e4b = j4b["result"]["project_ids"][0]
        self.assertTrue(self.api.get_project(e4b).get("ephemeral"))
        self.assertEqual(self.state()["active_project_id"], self.pid,
                         "ephemeral import changed active_project_id (tool pages must not affect the current project)")
        # get_state includes ephemeral projects (frontend filters project lists)
        ids = {p["id"] for p in self.state()["projects"]}
        self.assertTrue({ep1, n2, n3, e4, e4b}.issubset(ids), "get_state must include ephemeral projects")
        self.assertTrue(before.issubset(ids))
        # cleanup_tool_projects deletes ONLY ephemeral projects (3 of them); normal ones + active remain
        self.api.set_active_project(n3)
        res = self.api.cleanup_tool_projects()
        self.assertIsInstance(res, dict)
        self.assertIn("deleted", res)
        self.assertEqual(res["deleted"], 3, f"expected 3 ephemeral projects cleaned, got {res}")
        after = {p["id"] for p in self.state()["projects"]}
        for eid in (ep1, e4, e4b):
            self.assertNotIn(eid, after, f"ephemeral project {eid} not cleaned")
        for keep in (self.pid, n2, n3):
            self.assertIn(keep, after, f"cleanup_tool_projects deleted non-ephemeral project {keep}")
        self.assertEqual(self.state()["active_project_id"], n3, "cleanup changed active_project_id of a normal project")
        # idempotent
        self.assertEqual(self.api.cleanup_tool_projects()["deleted"], 0)
        # cleanup when the ACTIVE project is ephemeral: active must not dangle
        j5 = H.run_task(self.api, "import", {"paths": [str(self.wav)], "ephemeral": True}, timeout=180, label="v02:ephemeral_active")
        self.assertJobDone(j5, log=False)
        ep5 = j5["result"]["project_ids"][0]
        self.api.set_active_project(ep5)
        r = self.api.cleanup_tool_projects()
        self.assertGreaterEqual(r["deleted"], 1)
        st = self.state()
        self.assertNotIn(ep5, {p["id"] for p in st["projects"]})
        self.assertNotEqual(st["active_project_id"], ep5, "active_project_id still points to a deleted ephemeral project")
        self.evidence["ephemeral"] = {"ephemeral_pid": ep1, "ephemeral_name": p1["name"],
                                      "custom_name_pid": n3, "custom_name": p3["name"],
                                      "cleanup": res, "active_after": st["active_project_id"]}
        print(f"\n[evidence] ephemeral name={p1['name']!r} cleanup={res} custom_name={p3['name']!r} active_after={st['active_project_id']!r}", flush=True)
        # tidy up the normal test projects
        for pid in (n2, n3):
            self.api.delete_project(pid)

    # ------------------------------------------------------------------ 03
    def test_03_audio_file(self):
        # workspace-internal stem (wav) and upload (mp3)
        for path, min_dur in ((self.vocals, 10), (self.mp3, 10), (self.wav, 8)):
            payload = self.api.audio_file(str(path))
            self.assertIsInstance(payload, dict)
            for k in ("b64", "peaks", "duration", "format"):
                self.assertIn(k, payload, f"audio_file payload missing {k}")
            self.assertEqual(payload["format"], "mp3")
            raw = base64.b64decode(payload["b64"])
            self.assertGreater(len(raw), 5000)
            self.assertTrue(raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"))
            self.assertGreater(len(payload["peaks"]), 20)
            self.assertTrue(all(0.0 <= float(x) <= 1.0 for x in payload["peaks"]))
            self.assertGreater(payload["duration"], min_dur - 0.5, f"duration mismatch for {path.name}: {payload['duration']}")
        self.evidence["audio_file"] = {"duration": self.api.audio_file(str(self.vocals))["duration"]}
        # directory / missing / empty -> readable errors
        with self.assertRaises(Exception) as ctx:
            self.api.audio_file(str(H.WORKSPACE / "uploads"))
        self.assertTrue(str(ctx.exception).strip())
        with self.assertRaises(Exception) as ctx:
            self.api.audio_file(str(H.WORKSPACE / "uploads" / "nope.mp3"))
        self.assertTrue(any(k in str(ctx.exception) for k in ("不存在", "丢失", "无效")), f"not readable: {ctx.exception}")
        with self.assertRaises(Exception):
            self.api.audio_file("")

    # ------------------------------------------------------------------ 04
    def test_04_export_mix_files(self):
        before_project_exports = set(self._workspace_files("projects/" + self.pid))
        tracks_before = [(s["id"], s["rel"]) for s in self.project(self.pid)["stems"]]
        files = lambda **kw: [{"path": str(self.vocals), "gain_db": 0.0, "pan": 0.0, "muted": False},
                              {"path": str(self.instr), "gain_db": 0.0, "pan": 0.0, "muted": False}]

        def export(tracks_or_files, *, fmt="wav", master=0.0, label="v02:export", expect_error=False):
            params = {"files": tracks_or_files, "format": fmt, "master_gain_db": master}
            job = H.run_task(self.api, "export_mix", params, timeout=180, label=label)
            if expect_error:
                return self.assertJobError(job)
            self.assertJobDone(job, label=label, log=False)
            res = job["result"]
            for k in ("rel", "path", "duration"):
                self.assertIn(k, res, f"export_mix files result missing {k}: {res}")
            out = Path(res["path"])
            self.assertTrue(res["rel"].startswith("exports/"), f"files-mode rel should be relative to workspace: {res['rel']}")
            self.assertEqual(out.resolve(), (H.WORKSPACE / res["rel"]).resolve(), f"path != workspace/rel: {res['path']} vs {res['rel']}")
            self.assertTrue(out.is_file(), f"exported file missing: {out}")
            self.assertFalse(str(out.resolve()).startswith(str(self.pdir.resolve())),
                             "files-mode export must not be written inside the project directory")
            return res, out

        # (a) two-file WAV: format/duration/location
        res, out = export(files(), label="v02:files_two_wav")
        info = H.ffprobe(out)
        stt = H.audio_stats(out)
        self.assertEqual(info.get("sample_rate"), 44100)
        self.assertEqual(info.get("channels"), 2)
        self.assertEqual(info.get("bits_per_sample"), 16)
        self.assertEqual(info.get("codec_name"), "pcm_s16le")
        exp_dur = max(H.duration(self.vocals), H.duration(self.instr))
        self.assertAlmostEqual(info["duration"], exp_dur, delta=0.15, msg=f"export duration {info['duration']} vs {exp_dur}")
        self.assertAlmostEqual(res["duration"], exp_dur, delta=0.2)
        self.assertGreater(stt["rms"], 0.001)
        self.evidence["files_two_wav"] = {"rel": res["rel"], "size": info["size"], "duration": info["duration"],
                                          "sr": info.get("sample_rate"), "ch": info.get("channels")}
        print(f"\n[evidence] files WAV: rel={res['rel']} size={info['size']} dur={info['duration']} rms={stt['rms_db']}dB", flush=True)

        # (b) gain: -6 dB on single file -> RMS ratio ~0.5; master -6 dB too
        _, p0 = export([{"path": str(self.vocals), "gain_db": 0.0}], label="v02:files_gain0")
        _, p6 = export([{"path": str(self.vocals), "gain_db": -6.0}], label="v02:files_gain-6")
        r0, r6 = H.audio_stats(p0)["rms"], H.audio_stats(p6)["rms"]
        self.assertAlmostEqual(r6 / max(r0, 1e-9), 0.501, delta=0.06, msg=f"files -6dB ratio {r6 / max(r0, 1e-9):.3f}")
        _, pm = export([{"path": str(self.vocals), "gain_db": 0.0}], master=-6.0, label="v02:files_master-6")
        rm = H.audio_stats(pm)["rms"]
        self.assertAlmostEqual(rm / max(r0, 1e-9), 0.501, delta=0.06, msg=f"files master -6dB ratio {rm / max(r0, 1e-9):.3f}")

        # (c) muted file skipped: same RMS/duration as single-file export
        _, p_muted = export([{"path": str(self.vocals), "gain_db": 0.0, "muted": False},
                             {"path": str(self.instr), "gain_db": 0.0, "muted": True}], label="v02:files_muted")
        sm = H.audio_stats(p_muted)
        self.assertAlmostEqual(sm["rms"], r0, delta=max(0.02 * r0, 1e-4), msg="muted file still affects mix")
        self.assertAlmostEqual(sm["duration"], H.duration(self.vocals), delta=0.1)

        # (d) pan: hard left/right
        _, pl = export([{"path": str(self.vocals), "gain_db": 0.0, "pan": -1.0}], label="v02:files_pan-1")
        _, pr = export([{"path": str(self.vocals), "gain_db": 0.0, "pan": 1.0}], label="v02:files_pan+1")
        sl, sr = H.audio_stats(pl), H.audio_stats(pr)
        self.assertGreater(sl["per_channel_rms"][0], sl["per_channel_rms"][1] * 3, f"pan -1 not left: {sl['per_channel_rms']}")
        self.assertGreater(sr["per_channel_rms"][1], sr["per_channel_rms"][0] * 3, f"pan +1 not right: {sr['per_channel_rms']}")

        # (e) mp3 files mode
        res_mp3, out_mp3 = export(files(), fmt="mp3", label="v02:files_mp3")
        self.assertTrue(res_mp3["rel"].endswith(".mp3"))
        info_mp3 = H.ffprobe(out_mp3)
        self.assertEqual(info_mp3.get("codec_name"), "mp3")
        self.assertAlmostEqual(info_mp3["duration"], exp_dur, delta=0.4)
        self.assertGreater(H.audio_stats(out_mp3)["rms"], 0.001)

        # (f) errors: all muted / tracks+files / empty / missing / bad item / bad format
        all_muted = self.assertJobError(H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.vocals), "muted": True}, {"path": str(self.instr), "muted": True}],
            "format": "wav"}, timeout=120, label="v02:files_all_muted"))
        self.assertTrue(any(k in (all_muted.get("error") or "") for k in ("静音", "没有可导出", "muted")),
                        f"all-muted error not readable: {all_muted.get('error')}")
        both = self.assertJobError(H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.vocals)}], "tracks": [{"stem_id": self.stems["vocals"]["id"]}],
            "format": "wav"}, timeout=120, label="v02:files_and_tracks"))
        self.assertIn("二选一", both.get("error") or "", f"tracks+files error not readable: {both.get('error')}")
        empty = self.assertJobError(H.run_task(self.api, "export_mix", {"files": [], "format": "wav"}, timeout=120, label="v02:files_empty"))
        self.assertTrue((empty.get("error") or "").strip())
        missing = self.assertJobError(H.run_task(self.api, "export_mix", {
            "files": [{"path": str(H.WORKSPACE / "uploads" / "nope.wav")}], "format": "wav"}, timeout=120, label="v02:files_missing"))
        self.assertTrue(any(k in (missing.get("error") or "") for k in ("不存在", "丢失", "无法", "音频")),
                        f"missing-file error not readable: {missing.get('error')}")
        bad_fmt = self.assertJobError(H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.vocals)}], "format": "ogg"}, timeout=120, label="v02:files_bad_format"))
        self.assertTrue((bad_fmt.get("error") or "").strip())

        # (g) side effects: source files & project untouched; nothing written into project exports
        self.assertEqual(sha(self.vocals), self.vocals_sha, "files-mode export modified the source vocal file")
        self.assertEqual([(s["id"], s["rel"]) for s in self.project(self.pid)["stems"]], tracks_before)
        after_project_exports = set(self._workspace_files("projects/" + self.pid))
        self.assertEqual(after_project_exports, before_project_exports,
                         "files-mode export wrote into the project directory or changed project files")

    # ------------------------------------------------------------------ 05
    def test_05_convert_file(self):
        before_projects = {p["id"] for p in self.state()["projects"]}
        before_stems = [s["id"] for s in self.project(self.pid)["stems"]]
        before_tools = set(self._workspace_files("tools/convert"))
        params = {"path": str(self.vocals), "model_id": MODEL, "checkpoint_id": self.ckpt_id,
                  "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"}
        job = H.run_task(self.api, "convert_file", dict(params), timeout=600, label="v02:convert_file_15s", poll=0.3)
        self.assertJobDone(job, label="v02:convert_file_15s", log=False)
        H.save_evidence("v02_convert_file_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})
        res = job["result"]
        for k in ("path", "rel", "duration", "label"):
            self.assertIn(k, res, f"convert_file result missing {k}: {res}")
        out = Path(res["path"])
        self.assertTrue(out.is_absolute())
        self.assertTrue(res["rel"].startswith("tools/convert/"), f"rel should be tools/convert/...: {res['rel']}")
        self.assertEqual(out.resolve(), (H.WORKSPACE / res["rel"]).resolve(), f"path != workspace/rel: {res['path']} vs {res['rel']}")
        self.assertTrue(out.is_file(), f"converted file missing: {out}")
        self.assertRegex(out.name, r"^convert_\d{8}_\d{6}_test01.*\.wav$", f"unexpected output filename: {out.name}")
        info = H.ffprobe(out)
        stt = H.audio_stats(out)
        src_dur = H.duration(self.vocals)
        print(f"\n[evidence] convert_file: rel={res['rel']} dur={info.get('duration')} sr={info.get('sample_rate')} "
              f"ch={info.get('channels')} rms={stt['rms_db']}dB label={res['label']!r} elapsed={job['_elapsed']}s", flush=True)
        self.assertEqual(info.get("sample_rate"), 44100, f"convert_file output should be 44.1k: {info}")
        self.assertIn(info.get("codec_name"), ("pcm_s16le", "pcm_f32le"))
        self.assertAlmostEqual(info["duration"], src_dur, delta=0.25, msg=f"duration {info['duration']} vs source {src_dur}")
        self.assertAlmostEqual(res["duration"], src_dur, delta=0.3)
        self.assertGreater(stt["rms"], 0.001, f"converted audio silent: {stt}")
        self.assertTrue(("test01" in str(res["label"])) or ("test01" in str(res.get("model_label", ""))),
                        f"label should mention model: {res['label']!r}")
        self.evidence["convert_file"] = {k: res.get(k) for k in ("path", "rel", "duration", "label", "model_id", "checkpoint_id")}
        self.evidence["convert_file"]["elapsed_s"] = job["_elapsed"]
        self.evidence["convert_file"]["ffprobe"] = {k: info.get(k) for k in ("duration", "sample_rate", "channels", "codec_name", "size")}
        # no project/stem created; source untouched
        st = self.state()
        self.assertEqual({p["id"] for p in st["projects"]}, before_projects, "convert_file must not create projects")
        self.assertEqual([s["id"] for s in self.project(self.pid)["stems"]], before_stems, "convert_file must not add stems")
        self.assertEqual(sha(self.vocals), self.vocals_sha, "convert_file modified its input file")
        # repeat -> unique file (ts/suffix) and both valid; no overwrite of first output
        job2 = H.run_task(self.api, "convert_file", dict(params), timeout=600, label="v02:convert_file_repeat", poll=0.3)
        self.assertJobDone(job2, label="v02:convert_file_repeat", log=False)
        res2 = job2["result"]
        out2 = Path(res2["path"])
        self.assertTrue(out2.is_file())
        self.assertNotEqual(out2.resolve(), out.resolve(), "repeated convert_file overwrote the previous output")
        self.assertTrue(out.is_file(), "first convert_file output disappeared after repeat")
        # errors: bad model / checkpoint / pitch / missing path / non-audio text
        for label, bad in (
            ("bad_model", {**params, "model_id": "no_such_model"}),
            ("bad_ckpt", {**params, "checkpoint_id": "c_does_not_exist"}),
            ("bad_pitch", {**params, "pitch": 99}),
            ("missing_path", {**params, "path": str(H.WORKSPACE / "uploads" / "nope.wav")}),
        ):
            j = H.run_task(self.api, "convert_file", bad, timeout=180, label=f"v02:convert_file_{label}")
            self.assertJobError(j, log=False)
            self.assertTrue((j.get("error") or "").strip(), f"{label} error empty")
            print(f"[evidence] convert_file {label} -> error: {j.get('error')[:120]}", flush=True)
        txt = H.write_text_file_in_workspace("v02_not_audio.txt")
        try:
            j = H.run_task(self.api, "convert_file", {**params, "path": str(txt)}, timeout=120, label="v02:convert_file_text")
            self.assertJobError(j, log=False)
        finally:
            txt.unlink(missing_ok=True)
        self.assertEqual({p["id"] for p in self.state()["projects"]}, before_projects)

    # ------------------------------------------------------------------ 06
    def test_06_train_files(self):
        # Re-run safety: a previous interrupted run may have left the fixed-name test models/datasets behind.
        for nm in ("qa_v02_files", "qa_v02_mix"):
            shutil.rmtree(H.WORKSPACE / "models" / "rvc" / nm, ignore_errors=True)
            shutil.rmtree(H.WORKSPACE / "datasets" / nm, ignore_errors=True)
        before_models = {m["id"] for m in self.state()["models"]}
        # ---- files-only training (2 files, 5 epochs, save every 5 -> 1 save point, default preview)
        j1 = H.run_task(self.api, "train", {
            "name": "qa_v02_files", "files": [str(self.vocals), str(self.wav)],
            "epochs": 5, "batch_size": 2, "save_every_epoch": 5,
            "sample_rate": 40000, "f0_method": "rmvpe",
        }, timeout=900, label="v02:train_files_5ep", poll=0.8)
        self.assertJobDone(j1, label="v02:train_files_5ep", log=False)
        H.save_evidence("v02_train_files_job.json", {k: v for k, v in j1.items() if k not in ("_trace",)})
        self.assertEqual(j1["result"].get("model_id"), "qa_v02_files", f"train result: {j1['result']}")
        m1 = next((m for m in self.state()["models"] if m["id"] == "qa_v02_files"), None)
        self.assertIsNotNone(m1, "files-trained model not listed in get_state().models")
        self.assertEqual(m1["source"], "trained")
        self.assertGreaterEqual(len(m1["checkpoints"]), 1, f"expected >=1 save point: {m1['checkpoints']}")
        ck1 = m1["checkpoints"][-1]
        self.assertEqual(ck1["epoch"], 5, f"last save point should be epoch 5: {ck1}")
        mdir = Path(m1["dir"])
        self.assertTrue((mdir / ck1["filename"]).is_file(), "save point pth missing")
        self.assertIsNotNone(m1.get("index_rel"), "index_rel missing for files-trained model")
        self.assertTrue((mdir / m1["index_rel"]).is_file(), "index file missing")
        self.assertIsNotNone(ck1.get("preview_rel"), f"save point has no preview: {ck1}")
        pp = mdir / ck1["preview_rel"]
        self.assertTrue(pp.is_file(), f"preview missing: {pp}")
        pinfo = H.ffprobe(pp)
        self.assertEqual(pinfo.get("codec_name"), "mp3")
        self.assertGreater(pinfo.get("duration", 0), 7)
        self.assertLess(pinfo.get("duration", 0), 16)
        self.assertGreater(H.audio_stats(pp)["rms"], 0.0008)
        payload = self.api.checkpoint_audio("qa_v02_files", ck1["id"])
        self.assertIsInstance(payload, dict)
        self.assertIn("b64", payload)
        # dataset copied from files; intermediates cleaned
        ds = H.WORKSPACE / "datasets" / "qa_v02_files"
        ds_files = sorted(p.name for p in ds.glob("*")) if ds.is_dir() else []
        self.assertGreaterEqual(len([f for f in ds_files if f.endswith(".wav")]), 2, f"dataset files: {ds_files}")
        leftovers = [p.name for p in mdir.iterdir() if p.name in ("sliced_audios", "extracted", "f0", "f0_voiced", "eval")
                     or p.name.startswith(("G_", "D_"))]
        self.assertFalse(leftovers, f"training intermediates not cleaned: {leftovers}")
        print(f"\n[evidence] train files-only: elapsed={j1['_elapsed']}s ck={ck1['filename']} preview={ck1['preview_rel']} "
              f"({pinfo['duration']}s/{pinfo['size']}B) index={m1['index_rel']} dataset={ds_files}", flush=True)

        # ---- mixed sources + files (1 epoch, save every 1 -> 1 save point)
        j2 = H.run_task(self.api, "train", {
            "name": "qa_v02_mix", "sources": [{"project_id": self.pid, "stem_id": self.stems["vocals"]["id"]}],
            "files": [str(self.wav)], "epochs": 1, "batch_size": 2, "save_every_epoch": 1,
            "sample_rate": 40000, "f0_method": "rmvpe",
        }, timeout=900, label="v02:train_mixed_1ep", poll=0.8)
        self.assertJobDone(j2, label="v02:train_mixed_1ep", log=False)
        m2 = next((m for m in self.state()["models"] if m["id"] == "qa_v02_mix"), None)
        self.assertIsNotNone(m2, "mixed sources+files trained model not listed")
        self.assertEqual(m2["source"], "trained")
        self.assertGreaterEqual(len(m2["checkpoints"]), 1)
        ck2 = m2["checkpoints"][-1]
        self.assertIsNotNone(ck2.get("preview_rel"), "mixed-trained checkpoint missing preview")
        self.assertTrue((Path(m2["dir"]) / ck2["preview_rel"]).is_file())
        ds2 = H.WORKSPACE / "datasets" / "qa_v02_mix"
        ds2_files = sorted(p.name for p in ds2.glob("*.wav")) if ds2.is_dir() else []
        self.assertEqual(len(ds2_files), 2, f"mixed dataset should have 2 wavs (stem + file): {ds2_files}")
        print(f"[evidence] train mixed: elapsed={j2['_elapsed']}s ck={ck2['filename']} preview={ck2['preview_rel']} dataset={ds2_files}", flush=True)
        # both models visible; existing models untouched
        ids = {m["id"] for m in self.state()["models"]}
        self.assertTrue({"qa_v02_files", "qa_v02_mix"}.issubset(ids))
        self.assertTrue(before_models.issubset(ids))
        self.evidence["train_files"] = {
            "files_only": {"elapsed_s": j1["_elapsed"], "save_points": len(m1["checkpoints"]),
                           "ckpt": ck1["filename"], "preview": ck1["preview_rel"], "index": m1["index_rel"],
                           "dataset_files": ds_files, "model_dir": str(mdir)},
            "mixed": {"elapsed_s": j2["_elapsed"], "save_points": len(m2["checkpoints"]),
                      "preview": ck2["preview_rel"], "dataset_files": ds2_files},
        }
        # ---- error paths for files training
        for label, bad in (
            ("empty", {"files": [], "sources": []}),
            ("missing_file", {"files": [str(H.WORKSPACE / "uploads" / "nope.wav")]}),
            ("bad_name", {"files": [str(self.wav)], "name": "../qa_escape"}),
        ):
            job = H.run_task(self.api, "train", {
                "name": f"qa_v02_bad_{label}", "epochs": 1, "batch_size": 2, "save_every_epoch": 1,
                "sample_rate": 40000, "f0_method": "rmvpe", **bad,
            }, timeout=180, label=f"v02:train_files_{label}")
            self.assertJobError(job, log=False)
            self.assertTrue((job.get("error") or "").strip(), f"{label} error empty")
            self.assertFalse((H.WORKSPACE / "models" / "rvc" / f"qa_v02_bad_{label}").exists(),
                             f"failed train ({label}) left a model dir")
            print(f"[evidence] train files {label} -> error: {job.get('error')[:120]}", flush=True)
        txt = H.write_text_file_in_workspace("v02_train_not_audio.txt")
        try:
            job = H.run_task(self.api, "train", {
                "name": "qa_v02_bad_txt", "files": [str(txt)],
                "epochs": 1, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
            }, timeout=180, label="v02:train_files_txt")
            self.assertJobError(job, log=False)
        finally:
            txt.unlink(missing_ok=True)
        self.assertFalse((H.WORKSPACE / "models" / "rvc" / "qa_v02_bad_txt").exists())
        # same-name conflict
        dup = H.run_task(self.api, "train", {
            "name": "qa_v02_files", "files": [str(self.wav)],
            "epochs": 1, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
        }, timeout=180, label="v02:train_files_dup")
        self.assertJobError(dup, log=False)
        self.assertIn("同名", dup.get("error") or "", f"same-name error not readable: {dup.get('error')}")

    # ------------------------------------------------------------------ 07
    def test_07_path_validation_matrix(self):
        """Every new file-accepting entry must reject paths resolving outside WORKSPACE (中文 '路径无效')."""
        link = H.WORKSPACE / "uploads" / "v02_link_outside.wav"
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(self.outside_wav)
        bad_paths = {
            "outside_abs": str(self.outside_wav),
            "etc_passwd": "/etc/passwd",
            "sibling_prefix": str(self.sibling_dir / "evil.wav"),
            "symlink_out": str(link),
            "relative_escape": "../../../../etc/passwd",
        }
        try:
            exports_before = set(self._workspace_files("exports"))
            tools_before = set(self._workspace_files("tools/convert"))
            datasets_before = set(p.name for p in (H.WORKSPACE / "datasets").iterdir()) if (H.WORKSPACE / "datasets").is_dir() else set()
            models_before = set(p.name for p in (H.WORKSPACE / "models" / "rvc").iterdir())
            projects_before = {p["id"] for p in self.state()["projects"]}

            # audio_file
            for name, bad in bad_paths.items():
                with self.assertRaises(Exception) as ctx:
                    self.api.audio_file(bad)
                msg = str(ctx.exception)
                self.assertIn("路径无效", msg, f"audio_file({name}) should say 路径无效, got: {msg}")
            # convert_file
            for name, bad in bad_paths.items():
                job = H.run_task(self.api, "convert_file", {"path": bad, "model_id": MODEL, "checkpoint_id": self.ckpt_id},
                                 timeout=120, label=f"v02:conv_bad_{name}")
                err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
                self.assertEqual(job["status"], "error", f"convert_file({name}) should error, got {job['status']}")
                self.assertIn("路径无效", err, f"convert_file({name}) error should mention 路径无效: {err[:200]}")
            # export_mix files
            for name, bad in bad_paths.items():
                job = H.run_task(self.api, "export_mix", {"files": [{"path": bad, "gain_db": 0.0}], "format": "wav"},
                                 timeout=120, label=f"v02:mix_bad_{name}")
                err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
                self.assertEqual(job["status"], "error", f"export_mix files({name}) should error, got {job['status']}")
                self.assertIn("路径无效", err, f"export_mix files({name}) error should mention 路径无效: {err[:200]}")
            # train files
            for name, bad in bad_paths.items():
                job = H.run_task(self.api, "train", {
                    "name": f"qa_v02_badpath_{name}", "files": [bad],
                    "epochs": 1, "batch_size": 2, "save_every_epoch": 1, "sample_rate": 40000, "f0_method": "rmvpe",
                }, timeout=120, label=f"v02:train_bad_{name}")
                err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
                self.assertEqual(job["status"], "error", f"train files({name}) should error, got {job['status']}")
                self.assertIn("路径无效", err, f"train files({name}) error should mention 路径无效: {err[:200]}")
            # no side effects from rejected paths
            self.assertEqual(set(self._workspace_files("exports")), exports_before, "rejected export_mix left files in workspace/exports")
            self.assertEqual(set(self._workspace_files("tools/convert")), tools_before, "rejected convert_file left files in tools/convert")
            ds_after = set(p.name for p in (H.WORKSPACE / "datasets").iterdir()) if (H.WORKSPACE / "datasets").is_dir() else set()
            self.assertEqual(ds_after, datasets_before, f"rejected train left datasets: {ds_after - datasets_before}")
            self.assertEqual(set(p.name for p in (H.WORKSPACE / "models" / "rvc").iterdir()), models_before,
                             "rejected train left a model directory")
            self.assertEqual({p["id"] for p in self.state()["projects"]}, projects_before, "rejected paths created projects")
            self.evidence["path_validation"] = {"bad_paths": list(bad_paths), "entries": ["audio_file", "convert_file", "export_mix.files", "train.files"],
                                               "all_rejected_with": "路径无效"}
            print(f"\n[evidence] path matrix OK: {list(bad_paths)} rejected by all 4 entries with '路径无效'", flush=True)
        finally:
            try:
                if link.is_symlink() or link.exists():
                    link.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
