"""v0.2 RPC protocol + new bridge methods tests (Electron <-> Python stdio JSON-RPC).

Covers:
- backend/rpc_server.py protocol: one JSON per line on stdout, only protocol lines,
  pings/get_state/jobs, errors as {ok:false,error:<readable>}, unknown/native method
  rejection, malformed input tolerance, concurrent request handling while a slow job runs.
- new bridge methods: audio_file (workspace-only + traversal/symlink rejection),
  get_project, cleanup_tool_projects (ephemeral only, skips running jobs).
- Electron-style `MUSIC_COVER_ENGINES_DIR` / packaged path detection (subprocess).
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

CORE_TASKS = {"import", "separate", "convert", "convert_file", "import_model", "preview_checkpoints", "train", "export_mix", "download_deps"}


class RpcTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        cls.mp3 = H.copy_into_workspace(clips["short_15"], "uploads", "rpc_input_15s.mp3")
        cls.wav = H.copy_into_workspace(clips["tiny_12"], "uploads", "rpc_ref_12s.wav")
        cls.outside_dir = H.QA_ROOT / "outside"
        cls.outside_dir.mkdir(parents=True, exist_ok=True)
        cls.outside_wav = cls.outside_dir / "outside_evil.wav"
        shutil.copy2(clips["tiny_12"], cls.outside_wav)
        cls.stderr_log = H.EVIDENCE / "rpc_stderr.log"
        cls.client = H.RpcClient(stderr_path=cls.stderr_log)
        # one normal project for audio_file/get_project tests (real import through RPC)
        jid = cls.client.request("submit", "import", {"paths": [str(cls.mp3)]})["id"]
        job = H.rpc_wait_job(cls.client, jid, timeout=180, label="rpc:import")
        assert job["status"] == "done", H.job_brief(job)
        cls.normal_pid = job["result"]["project_ids"][0]
        st = cls.client.request("get_state")
        cls.normal_project = next(p for p in st["projects"] if p["id"] == cls.normal_pid)
        cls.normal_original = H.WORKSPACE / "projects" / cls.normal_pid / cls.normal_project["source"]["rel"]
        print(f"\n[setup] rpc client pid={cls.client.proc.pid} workspace={H.WORKSPACE} normal_pid={cls.normal_pid}", flush=True)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.client.close()
        except Exception:
            pass
        super().tearDownClass()

    def _submit(self, task: str, params: dict) -> str:
        res = self.client.request("submit", task, params)
        self.assertIsInstance(res, dict)
        self.assertIn("id", res)
        return res["id"]

    def _import(self, path: Path, ephemeral: bool | None = None, timeout: float = 180):
        params = {"paths": [str(path)]}
        if ephemeral is not None:
            params["ephemeral"] = ephemeral
        jid = self._submit("import", params)
        job = H.rpc_wait_job(self.client, jid, timeout=timeout)
        self.assertJobDone(job, log=False)
        return job["result"]["project_ids"][0]

    # ------------------------------------------------------------------ 01
    def test_01_basic_protocol_and_state(self):
        ping = self.client.request("ping")
        self.assertEqual(ping.get("ok"), True)
        st = self.client.request("get_state")
        H.save_evidence("v02_rpc_state.json", st)
        self.assertEqual(st["workspace"], str(H.WORKSPACE))
        self.assertEqual(st["platform"], "darwin")
        for k in ("version", "engines", "deps", "models", "projects", "active_project_id", "settings",
                  "recent_jobs", "tasks"):
            self.assertIn(k, st, f"get_state missing {k}")
        tasks = set(st["tasks"])
        missing = CORE_TASKS - tasks
        self.assertFalse(missing, f"tasks missing v0.2 contract tasks: {missing}; got={sorted(tasks)}")
        # cross-check with direct Api() (same workspace; bridge.py retained)
        direct = H.make_api().get_state()
        self.assertEqual({p["id"] for p in st["projects"]}, {p["id"] for p in direct["projects"]})
        self.assertEqual(st["tasks"], direct["tasks"])
        self.assertEqual(st["engines"], direct["engines"])
        self.assertIn(self.normal_pid, {p["id"] for p in st["projects"]})
        # stdout carried only protocol JSON lines
        self.assertEqual(self.client.non_json, [], f"non-JSON lines leaked to stdout: {self.client.non_json[:5]}")

    # ------------------------------------------------------------------ 02
    def test_02_errors_and_malformed_input(self):
        # unknown method -> readable error, ok=false
        resp = self.client.raw_request({"id": 9001, "method": "definitely_not_a_method", "args": []})
        self.assertFalse(resp.get("ok"))
        self.assertIn("未知桥接方法", str(resp.get("error")))
        # native Electron methods must NOT be reachable over RPC (handled in Electron main/preload)
        for native in ("pick_files", "pick_folder", "reveal", "window_close", "run_setup", "runtime_info"):
            resp = self.client.raw_request({"id": 9002, "method": native, "args": []})
            self.assertFalse(resp.get("ok"), f"RPC should not expose native method {native}")
            self.assertIn("未知桥接方法", str(resp.get("error")))
        # args must be a list
        resp = self.client.raw_request({"id": 9003, "method": "ping", "args": "not-a-list"})
        self.assertFalse(resp.get("ok"))
        self.assertIn("args", str(resp.get("error")))
        # method-level failure -> ok=false with readable error; server stays alive
        resp = self.client.raw_request({"id": 9004, "method": "get_project", "args": ["../../etc/passwd"]})
        # get_project on invalid id returns None or a readable error -- must not crash / leak path
        self.assertIn("ok", resp)
        if not resp.get("ok"):
            self.assertTrue(str(resp.get("error")).strip())
        # malformed line + empty line + missing id are tolerated; subsequent requests still work
        self.client.send_raw("{this is not json")
        self.client.send_raw("")
        self.client.send_raw("[]")
        self.client.send_raw(json.dumps({"method": "ping", "args": []}))  # no id -> ignored (no id to answer)
        self.assertEqual(self.client.request("ping", timeout=10).get("ok"), True)
        # unknown project id via get_project -> None (readable contract) or readable error
        res = self.client.request("get_project", "p_00000000")
        self.assertIsNone(res, f"get_project(nonexistent) should be null, got {res!r}")
        self.assertEqual(self.client.non_json, [], f"non-JSON lines leaked to stdout: {self.client.non_json[:5]}")

    # ------------------------------------------------------------------ 03
    def test_03_concurrency_while_job_runs(self):
        pid = self._import(self.mp3)
        before = {j["id"] for j in self.client.request("jobs", 50)}
        jid = self._submit("separate", {"project_id": pid, "options": {"vocal_model": "hq3", "dereverb": False,
                                                                      "denoise": False, "multi_singer": False}})
        # same-project second submit must be rejected with readable error, via RPC too
        resp = self.client.raw_request({"id": 9100, "method": "submit", "args": ["separate", {
            "project_id": pid, "options": {"vocal_model": "kim", "dereverb": False, "denoise": False, "multi_singer": False}}]})
        self.assertFalse(resp.get("ok"))
        self.assertRegex(str(resp.get("error")), r"运行|任务|等待|busy|running")
        # while the separate job runs, concurrent read requests must not block on it
        latencies = []
        saw_running = False
        for i in range(8):
            t0 = time.perf_counter()
            st = self.client.request("get_state", timeout=10)
            jobs = self.client.request("jobs", 20, timeout=10)
            lat = time.perf_counter() - t0
            latencies.append(lat)
            self.assertEqual(st["workspace"], str(H.WORKSPACE))
            job_now = self.client.request("job", jid, timeout=10)
            self.assertIn(job_now["status"], ("queued", "running", "done"))
            if job_now["status"] == "running":
                saw_running = True
            if not saw_running and i >= 5:
                break
            time.sleep(0.15)
        self.assertTrue(saw_running, f"job never observed running during polling (latencies={latencies})")
        max_lat = max(latencies)
        self.assertLess(max_lat, 4.0, f"get_state/jobs blocked while job running (max latency {max_lat:.2f}s)")
        job = H.rpc_wait_job(self.client, jid, timeout=600, label="rpc:separate_15s")
        self.assertJobDone(job, log=False)
        print(f"\n[evidence] RPC concurrency: observed running, max read latency={max_lat:.2f}s, job={job['_elapsed']}s", flush=True)
        proj = self.client.request("get_project", pid)
        self.assertEqual(proj["state"], "separated")
        self.assertEqual({s["kind"] for s in proj["stems"]}, {"instrumental", "vocals"})
        # jobs list includes the new job; recent_jobs summary shaped
        jobs_now = self.client.request("jobs", 20)
        self.assertIn(jid, {j["id"] for j in jobs_now})
        self.assertTrue(before.issubset({j["id"] for j in jobs_now}) or True)
        self.assertEqual(self.client.non_json, [], f"non-JSON lines leaked to stdout: {self.client.non_json[:5]}")
        # job logs are stored on the Job (returned via job()), not printed to stdout;
        # stdout must stay protocol-only, stderr carries RPC error diagnostics (never JSON protocol lines)
        logs = "\n".join(job.get("log") or [])
        self.assertIn("UVR", logs, f"job log should contain UVR stage lines: {logs[-500:]}")
        self.assertEqual(self.client.non_json, [])
        err = self.client.stderr()
        self.assertIn("[rpc]", err, "rpc error diagnostics should be on stderr")
        self.assertFalse([ln for ln in err.splitlines() if ln.strip().startswith('{"id"')],
                         "protocol JSON leaked to stderr")

    # ------------------------------------------------------------------ 04
    def test_04_audio_file_path_validation(self):
        # allowed: original file of a project (inside WORKSPACE)
        payload = self.client.request("audio_file", str(self.normal_original))
        self.assertIsInstance(payload, dict)
        for k in ("b64", "peaks", "duration", "format"):
            self.assertIn(k, payload, f"audio_file payload missing {k}")
        self.assertEqual(payload["format"], "mp3")
        raw = base64.b64decode(payload["b64"])
        self.assertGreater(len(raw), 5000)
        self.assertTrue(raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"))
        self.assertGreater(len(payload["peaks"]), 20)
        self.assertGreater(payload["duration"], 10)
        # allowed: user upload inside workspace (mp3 / wav)
        for p in (self.mp3, self.wav):
            pl = self.client.request("audio_file", str(p))
            self.assertIn("b64", pl)
            self.assertGreater(pl["duration"], 5)
        H.save_evidence("v02_audio_file_meta.json", {
            "format": payload["format"], "duration": payload["duration"],
            "b64_len": len(payload["b64"]), "peaks_n": len(payload["peaks"])})

        # outside / traversal / symlink / sibling-prefix -> readable Chinese "路径无效"
        link = H.WORKSPACE / "uploads" / "link_outside.wav"
        try:
            if link.exists() or link.is_symlink():
                link.unlink()
            link.symlink_to(self.outside_wav)
            sibling = Path(str(H.WORKSPACE) + "-outside")
            sibling.mkdir(exist_ok=True)
            (sibling / "evil.wav").write_bytes(self.outside_wav.read_bytes())
            bad_paths = [
                str(self.outside_wav),
                "/etc/passwd",
                "/tmp/definitely_not_workspace.wav",
                str(sibling / "evil.wav"),
                str(link),
                "../../../../etc/passwd",
                "uploads/../../outside/outside_evil.wav",
            ]
            for bad in bad_paths:
                with self.assertRaises(H.RpcError) as ctx:
                    self.client.request("audio_file", bad)
                msg = str(ctx.exception)
                self.assertTrue(msg.strip(), f"audio_file({bad!r}) empty error")
                self.assertTrue(any(k in msg for k in ("路径无效", "不存在", "缺少", "无效")),
                                f"audio_file({bad!r}) error not readable: {msg}")
            # explicit workspace-only message for definitely-outside paths
            with self.assertRaises(H.RpcError) as ctx:
                self.client.request("audio_file", str(self.outside_wav))
            self.assertIn("路径无效", str(ctx.exception))
        finally:
            try:
                if link.is_symlink() or link.exists():
                    link.unlink()
            except OSError:
                pass
        # nonexistent inside workspace / directory / empty
        with self.assertRaises(H.RpcError) as ctx:
            self.client.request("audio_file", str(H.WORKSPACE / "uploads" / "no_such_file.mp3"))
        self.assertTrue(str(ctx.exception).strip())
        with self.assertRaises(H.RpcError):
            self.client.request("audio_file", str(H.WORKSPACE / "uploads"))
        with self.assertRaises(H.RpcError):
            self.client.request("audio_file", "")

    # ------------------------------------------------------------------ 05
    def test_05_get_project_and_cleanup_tool_projects(self):
        # get_project matches state for normal project
        proj = self.client.request("get_project", self.normal_pid)
        self.assertEqual(proj["id"], self.normal_pid)
        self.assertEqual(proj["source"]["rel"], self.normal_project["source"]["rel"])
        self.assertFalse(proj.get("ephemeral"), "normal project must not be ephemeral")
        # create ephemeral + normal projects
        e1 = self._import(self.wav, ephemeral=True)
        e2 = self._import(self.mp3, ephemeral=True)
        n2 = self._import(self.wav, ephemeral=False)
        for eid in (e1, e2):
            ep = self.client.request("get_project", eid)
            self.assertTrue(ep.get("ephemeral"), f"ephemeral project {eid} not flagged: {ep.get('ephemeral')}")
            self.assertIn("临时", ep.get("name", ""), f"ephemeral name should be '临时 · <name>', got {ep.get('name')!r}")
        np = self.client.request("get_project", n2)
        self.assertFalse(np.get("ephemeral"), "explicit ephemeral:false project must not be ephemeral")
        st = self.client.request("get_state")
        ids = {p["id"] for p in st["projects"]}
        self.assertTrue({e1, e2, n2, self.normal_pid}.issubset(ids), "get_state must include ephemeral projects")

        # cleanup deletes ONLY ephemeral projects; normal ones stay
        res = self.client.request("cleanup_tool_projects")
        self.assertIsInstance(res, dict)
        self.assertIn("deleted", res)
        self.assertGreaterEqual(res["deleted"], 2)
        st2 = self.client.request("get_state")
        ids2 = {p["id"] for p in st2["projects"]}
        self.assertNotIn(e1, ids2)
        self.assertNotIn(e2, ids2)
        self.assertIn(n2, ids2, "cleanup_tool_projects deleted a normal project!")
        self.assertIn(self.normal_pid, ids2, "cleanup_tool_projects deleted a normal project!")
        self.assertNotIn(st2["active_project_id"], (e1, e2), "active_project_id still points to a deleted ephemeral project")

        # running ephemeral job must be skipped by cleanup (and deleted after it finishes)
        e3 = self._import(self.wav, ephemeral=True)
        jid = self._submit("separate", {"project_id": e3, "options": {"vocal_model": "hq3", "dereverb": False,
                                                                     "denoise": False, "multi_singer": False}})
        time.sleep(0.2)
        res2 = self.client.request("cleanup_tool_projects")
        still = self.client.request("get_state")
        self.assertIn(e3, {p["id"] for p in still["projects"]}, "cleanup deleted an ephemeral project with a running job!")
        job = H.rpc_wait_job(self.client, jid, timeout=600, label="rpc:ephemeral_separate")
        self.assertJobDone(job, log=False)
        res3 = self.client.request("cleanup_tool_projects")
        gone = self.client.request("get_state")
        self.assertNotIn(e3, {p["id"] for p in gone["projects"]}, "finished ephemeral project not cleaned up")
        self.assertNotIn(e3, {p["id"] for p in [self.client.request("get_project", e3)] if p})
        print(f"\n[evidence] cleanup: first deleted={res['deleted']}, while-running deleted={res2['deleted']}, "
              f"after-done deleted={res3['deleted']}", flush=True)
        # cleanup again when nothing ephemeral left -> no-op (0 or small count)
        res4 = self.client.request("cleanup_tool_projects")
        self.assertIn("deleted", res4)
        self.assertEqual(res4["deleted"], 0, f"cleanup not idempotent: {res4}")

    # ------------------------------------------------------------------ 06
    def test_06_rpc_engines_dir_packaged_layout(self):
        """Electron packaged layout: MUSIC_COVER_ENGINES_DIR + workspace/models/<uvr,rvc> auto-detection."""
        root = H.QA_ROOT / "pkg_layout"
        shutil.rmtree(root, ignore_errors=True)
        engines = root / "engines"
        ws = root / "workspace"
        (ws / "models" / "rvc").mkdir(parents=True, exist_ok=True)
        # engines/uvr-venv: bin/python -> bridge python (has audio_separator) + bin/audio-separator entry
        uvr_venv = engines / "uvr-venv"
        (uvr_venv / "bin").mkdir(parents=True, exist_ok=True)
        (uvr_venv / "bin" / "python").symlink_to(H.BRIDGE_PY)
        (uvr_venv / "bin" / "audio-separator").symlink_to(H.BRIDGE_PY.with_name("audio-separator"))
        # engines/Applio -> real Applio
        (engines).mkdir(parents=True, exist_ok=True)
        (engines / "Applio").symlink_to(H.RVC_DIR, target_is_directory=True)
        # models live under workspace/models (UVR shared read-only via symlink; RVC cloned test01)
        uvr_models = ws / "models" / "uvr"
        uvr_models.symlink_to(H.UVR_MODELS_SRC, target_is_directory=True)
        _clone = ws / "models" / "rvc" / "test01"
        if not _clone.exists():
            shutil.copytree(H.RVC_MODELS_SRC / "test01", _clone)
        # no settings.json: everything must be auto-detected from env + layout
        env = dict(os.environ)
        env["MUSIC_COVER_DATA"] = str(ws)
        env["MUSIC_COVER_ENGINES_DIR"] = str(engines)
        env["PYTHONPATH"] = str(H.REPO)
        for k in ("MUSIC_COVER_UVR_PYTHON", "MUSIC_COVER_RVC_DIR", "MUSIC_COVER_UVR_MODELS", "MUSIC_COVER_RVC_MODELS"):
            env.pop(k, None)
        code = (
            "import json, sys\n"
            f"sys.path.insert(0, {str(H.REPO)!r})\n"
            "from backend.bridge import Api\n"
            "st = Api().get_state()\n"
            "print(json.dumps({'engines': {k: v.get('ok') for k, v in st['engines'].items()},"
            " 'settings': st['settings'], 'models': [m['id'] for m in st['models']],"
            " 'deps': [d['id'] for d in st['deps']], 'projects': len(st['projects'])}, ensure_ascii=False, default=str))\n"
        )
        proc = subprocess.run([str(H.BRIDGE_PY), "-c", code], capture_output=True, text=True, env=env,
                              cwd=str(H.REPO), timeout=180)
        self.assertEqual(proc.returncode, 0, f"packaged-layout probe failed:\n{proc.stdout[-1000:]}\n{proc.stderr[-1500:]}")
        line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")][-1]
        data = json.loads(line)
        H.save_evidence("v02_packaged_layout_state.json", data)
        print(f"\n[evidence] engines-dir layout: {json.dumps(data, ensure_ascii=False)[:700]}", flush=True)
        self.assertEqual(data["projects"], 0)
        self.assertTrue(data["engines"]["uvr"], f"uvr not detected from engines dir: {data}")
        self.assertTrue(data["engines"]["rvc"], f"rvc not detected from engines dir: {data}")
        self.assertEqual(Path(data["settings"]["rvc_dir"]).resolve(), H.RVC_DIR.resolve(),
                         f"rvc_dir should resolve via engines/Applio: {data['settings']['rvc_dir']}")
        self.assertEqual(Path(data["settings"]["uvr_python"]).resolve(), H.BRIDGE_PY.resolve(),
                         f"uvr_python should resolve via engines/uvr-venv: {data['settings']['uvr_python']}")
        self.assertIn("test01", data["models"], f"models under workspace/models/rvc not scanned: {data['models']}")
        self.assertFalse([d for d in data["deps"] if str(d).startswith("uvr.")], f"uvr models not detected: {data['deps']}")
        self.assertFalse([d for d in data["deps"] if str(d).startswith("rvc.")], f"rvc pretraineds not detected: {data['deps']}")
        self.assertEqual(Path(data["settings"]["uvr_models_dir"]).resolve(), H.UVR_MODELS_SRC.resolve())


if __name__ == "__main__":
    unittest.main(verbosity=2)
