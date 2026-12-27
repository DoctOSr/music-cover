"""B. Import task tests: NCM decrypt, mp3, multi-file, bad input, active project."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import config, store  # noqa: E402
from backend.bridge import Api  # noqa: E402

XIANYE_NCM = H.NCMS["xianye"]
GOUZHI_SWEET_NCM = H.NCMS["gouzhi_sweet"]
GOUZHI_VOC_NCM = H.NCMS["gouzhi_vocaloid"]
FANGDONG_MP3 = H.SONGS["fangdong"]


class ImportTest(H.QATestCase):
    def _project_dir(self, pid: str) -> Path:
        return config.PROJECTS_DIR / pid

    def _assert_project_skeleton(self, pid: str) -> dict:
        pdir = self._project_dir(pid)
        self.assertTrue(pdir.is_dir(), f"project dir missing: {pdir}")
        self.assertTrue((pdir / "project.json").is_file(), "project.json missing")
        self.assertTrue((pdir / "original").is_dir(), "original/ dir missing")
        proj = json.loads((pdir / "project.json").read_text("utf-8"))
        self.assertEqual(proj["id"], pid)
        return proj

    def _import_one(self, path: Path) -> str:
        job = H.run_task(self.api, "import", {"paths": [str(path)]}, timeout=240, label=f"import:{path.name}")
        self.assertJobDone(job, label=f"import:{path.name}", log=False)
        print("\n[job] " + H.job_brief(job), flush=True)
        res = job["result"]
        self.assertIsInstance(res.get("project_ids"), list)
        self.assertEqual(len(res["project_ids"]), 1)
        pid = res["project_ids"][0]
        self.assertEqual(res.get("active_project_id"), pid)
        self.assertTrue(pid.startswith("p_"), f"project id format: {pid}")
        return pid

    # ------------------------------------------------------------------ B1
    def test_01_import_ncm(self):
        pid = self._import_one(XIANYE_NCM)
        proj = self._assert_project_skeleton(pid)
        self.assertEqual(proj["state"], "imported")
        self.assertEqual(proj.get("stems", []), [])
        src = proj["source"]
        for k in ("filename", "rel", "duration", "sample_rate", "channels", "format", "size"):
            self.assertIn(k, src, f"source missing {k}")
        # metadata reasonableness
        self.assertIn("夏夜", proj["name"], f"project name should come from NCM metadata, got {proj['name']!r}")
        self.assertNotIn(".ncm", proj["name"])
        self.assertEqual(src["filename"], XIANYE_NCM.name, "source.filename should keep the original input filename")
        self.assertIn(src["format"], ("mp3", "flac"))
        audio = self._project_dir(pid) / src["rel"]
        self.assertTrue(audio.is_file(), f"original audio missing: {audio}")
        self.assertTrue(str(src["rel"]).startswith("original/"))
        info = H.ffprobe(audio)
        self.assertTrue(info.get("exists") and info["size"] > 1_000_000, f"decoded audio too small: {info}")
        self.assertEqual(info.get("sample_rate"), 44100)
        self.assertEqual(info.get("channels"), 2)
        self.assertAlmostEqual(src["duration"], info["duration"], delta=0.35,
                               msg=f"declared duration {src['duration']} vs ffprobe {info['duration']}")
        self.assertAlmostEqual(src["duration"], 279.59, delta=2.0, msg="NCM song should be ~279.6s")
        self.assertEqual(src["sample_rate"], 44100)
        self.assertEqual(src["channels"], 2)
        self.assertEqual(src["format"], "mp3")
        self.assertGreater(src["size"], 1_000_000)
        st = H.audio_stats(audio, max_seconds=20)
        self.assertGreater(st["rms"], 0.005, f"decoded NCM audio looks silent: {st}")
        print(f"\n[evidence] NCM -> {pid} name={proj['name']!r} source={src} audio_stats={st}", flush=True)
        H.save_evidence("import_ncm_project.json", proj)
        # active project set
        st = self.state()
        self.assertEqual(st["active_project_id"], pid)
        self.assertIn(pid, [p["id"] for p in st["projects"]])

    # ------------------------------------------------------------------ B2
    def test_02_import_mp3(self):
        pid = self._import_one(FANGDONG_MP3)
        proj = self._assert_project_skeleton(pid)
        src = proj["source"]
        self.assertEqual(proj["state"], "imported")
        self.assertEqual(src["format"], "mp3")
        self.assertEqual(src["filename"], FANGDONG_MP3.name)
        audio = self._project_dir(pid) / src["rel"]
        self.assertTrue(audio.is_file())
        self.assertEqual(audio.stat().st_size, FANGDONG_MP3.stat().st_size, "mp3 import should copy bytes as-is")
        info = H.ffprobe(audio)
        self.assertAlmostEqual(info["duration"], 212.47, delta=2.0)
        self.assertAlmostEqual(src["duration"], info["duration"], delta=0.35)
        self.assertEqual(info["sample_rate"], 44100)
        self.assertEqual(info["channels"], 2)
        self.assertTrue(proj["name"].strip(), "project name must not be empty")
        self.assertTrue(("房东的猫" in proj["name"]) or ("浪漫" in proj["name"]),
                        f"unexpected name for mp3 import: {proj['name']!r}")
        st = H.audio_stats(audio, max_seconds=20)
        self.assertGreater(st["rms"], 0.005, f"imported mp3 looks silent: {st}")
        print(f"\n[evidence] mp3 -> {pid} name={proj['name']!r} source={src} audio_stats={st}", flush=True)

    # ------------------------------------------------------------------ B3
    def test_03_import_multiple(self):
        before = {p["id"] for p in self.state()["projects"]}
        paths = [str(GOUZHI_SWEET_NCM), str(GOUZHI_VOC_NCM)]
        job = H.run_task(self.api, "import", {"paths": paths}, timeout=300, label="import:multi")
        self.assertJobDone(job, label="import:multi")
        res = job["result"]
        ids = res.get("project_ids") or []
        self.assertEqual(len(ids), 2, f"multi import should create 2 projects, got {ids}")
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(res.get("active_project_id"), ids[-1], "active project should be the last imported")
        st = self.state()
        projects = {p["id"]: p for p in st["projects"]}
        for pid in ids:
            self.assertIn(pid, projects)
            self.assertNotIn(pid, before)
            proj = self._assert_project_skeleton(pid)
            src = proj["source"]
            audio = self._project_dir(pid) / src["rel"]
            self.assertTrue(audio.is_file(), f"original missing for {pid}")
            info = H.ffprobe(audio)
            self.assertIn(info.get("format_name"), ("mp3",))
            self.assertGreater(info["duration"], 150)
            self.assertAlmostEqual(src["duration"], info["duration"], delta=0.35)
            self.assertIn("勾指起誓", proj["name"], f"NCM metadata title missing in name: {proj['name']!r}")
            print(f"\n[evidence] multi -> {pid} name={proj['name']!r} dur={src['duration']} sr={src['sample_rate']} "
                  f"ch={src['channels']} rel={src['rel']}", flush=True)
        self.assertEqual(st["active_project_id"], ids[-1])

    # ------------------------------------------------------------------ B4
    def test_04_import_invalid_inputs(self):
        before = {p["id"] for p in self.state()["projects"]}
        # (a) nonexistent path
        missing = H.QA_ROOT / "media" / "does_not_exist_12345.mp3"
        job = H.run_task(self.api, "import", {"paths": [str(missing)]}, timeout=120, label="import:missing")
        self.assertJobError(job, log=True)
        err = (job.get("error") or "") + "\n" + "\n".join(job.get("log") or [])
        self.assertTrue(any(k in err for k in ("不存在", "not found", "No such", "找不到", "not exist", "missing")),
                        f"error message not readable/actionable: {err[:500]}")
        # (b) a directory (contract: directories not supported)
        dir_job = H.run_task(self.api, "import", {"paths": [str(H.QA_ROOT / "media")]}, timeout=120, label="import:dir")
        self.assertJobError(dir_job, log=True)
        # (c) non-audio text file
        txt = H.MEDIA / "not_audio.txt"
        txt.write_text("this is not audio", "utf-8")
        txt_job = H.run_task(self.api, "import", {"paths": [str(txt)]}, timeout=120, label="import:txt")
        self.assertJobError(txt_job, log=True)
        # no bogus projects / half-created dirs left behind
        after = {p["id"] for p in self.state()["projects"]}
        self.assertEqual(after, before, f"invalid imports created projects: {after - before}")
        dirs = {d.name for d in config.PROJECTS_DIR.iterdir() if d.is_dir()}
        self.assertEqual(dirs, before, f"orphan project dirs left: {dirs - before}")

    # ------------------------------------------------------------------ B5
    def test_05_active_project_switch(self):
        st = self.state()
        ids = [p["id"] for p in st["projects"]]
        self.assertGreaterEqual(len(ids), 2, "need >=2 imported projects for this test")
        a, b = ids[-1], ids[0]
        self.assertTrue(self.api.set_active_project(a))
        self.assertEqual(self.state()["active_project_id"], a)
        # persists across a fresh bridge instance (app restart)
        api2 = Api()
        self.assertEqual(api2.get_state()["active_project_id"], a)
        self.assertTrue(api2.set_active_project(b))
        self.assertEqual(self.state()["active_project_id"], b)
        # invalid project id -> readable error, state unchanged
        with self.assertRaises(Exception) as ctx:
            self.api.set_active_project("p_does_not_exist")
        self.assertTrue(str(ctx.exception).strip(), "error must be readable")
        self.assertEqual(self.state()["active_project_id"], b)
        # restore to the most recent project
        self.api.set_active_project(a)
        self.assertEqual(self.state()["active_project_id"], a)


if __name__ == "__main__":
    unittest.main(verbosity=2)
