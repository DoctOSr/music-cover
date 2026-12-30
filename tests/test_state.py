"""A. State / contract tests (get_state, engines, deps, settings, empty workspace)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

import _helpers as H

H.setup_env()

from backend import config  # noqa: E402
from backend.bridge import Api  # noqa: E402

EXPECTED_TASKS = {"import", "separate", "convert", "convert_file", "import_model", "preview_checkpoints", "train", "export_mix", "download_deps"}
UVR_ALIASES = {"hq3", "kim", "karaoke", "dereverb", "denoise"}
RVC_PRE = {"contentvec", "rmvpe", "fcpe", "swift", "f0G40k", "f0D40k"}
SETTINGS_KEYS = {"uvr_python", "rvc_dir", "rvc_python", "uvr_models_dir", "rvc_models_dir", "ffmpeg"}


class StateTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Shared QA workspace may retain an active project from other suites; reset it so the default-state
        # assertions below are deterministic (does not touch projects/models/evidence).
        try:
            cls.api.set_active_project(None)
        except Exception:
            pass

    # ------------------------------------------------------------------ A1
    def test_01_state_top_level_fields(self):
        st = self.state()
        H.save_evidence("state_empty.json", st)
        for key in ("version", "platform", "workspace", "engines", "deps", "models", "projects",
                    "active_project_id", "settings", "recent_jobs"):
            self.assertIn(key, st, f"get_state missing key {key}")
        self.assertIsInstance(st["version"], str)
        self.assertTrue(st["version"])
        self.assertEqual(st["platform"], "darwin")
        self.assertEqual(st["workspace"], str(H.WORKSPACE))
        self.assertIsInstance(st["engines"], dict)
        self.assertIsInstance(st["deps"], list)
        self.assertIsInstance(st["models"], list)
        self.assertIsInstance(st["projects"], list)
        self.assertIn(st["active_project_id"], (None,))
        self.assertIsInstance(st["settings"], dict)
        self.assertIsInstance(st["recent_jobs"], list)
        # contract extras
        self.assertEqual(st.get("task_errors"), {}, f"module load errors: {st.get('task_errors')}")
        self.assertIsInstance(st.get("tasks"), list)
        # JSON serializable (pywebview requirement)
        json.dumps(st, ensure_ascii=False)
        # settings resolved to real paths
        s = st["settings"]
        for k in SETTINGS_KEYS:
            self.assertIn(k, s, f"settings missing {k}")
        for k in ("uvr_python", "rvc_dir", "rvc_python", "uvr_models_dir", "rvc_models_dir"):
            self.assertTrue(Path(s[k]).exists(), f"settings.{k} does not exist: {s[k]}")

    # ------------------------------------------------------------------ A2
    def test_02_engines_detected(self):
        st = self.state()
        eng = st["engines"]
        for name in ("uvr", "rvc", "diarization"):
            self.assertIn(name, eng, f"engines missing {name}")
            self.assertIsInstance(eng[name].get("ok"), bool)
            self.assertIsInstance(eng[name].get("message"), str)
        uvr = eng["uvr"]
        self.assertTrue(uvr["ok"], f"uvr engine not ok: {uvr}")
        self.assertEqual(Path(uvr["python"]).resolve(), H.BRIDGE_PY.resolve())
        self.assertEqual(set(uvr["models"].keys()), UVR_ALIASES)
        for alias in UVR_ALIASES:
            self.assertTrue(uvr["models"][alias], f"uvr model {alias} not detected as present")
        rvc = eng["rvc"]
        self.assertTrue(rvc["ok"], f"rvc engine not ok: {rvc}")
        self.assertEqual(Path(rvc["dir"]).resolve(), H.RVC_DIR.resolve())
        self.assertEqual(Path(rvc["python"]).resolve(), H.RVC_PY.resolve())
        self.assertEqual(set(rvc["pretraineds"].keys()), RVC_PRE)
        for k in RVC_PRE:
            self.assertTrue(rvc["pretraineds"][k], f"rvc pretrained {k} not detected")
        diar = eng["diarization"]
        print(f"\n[info] diarization: {diar}", flush=True)
        # this workspace is seeded with diarization models -> full availability required
        self.assertTrue(diar["ok"], f"diarization should be available with models seeded: {diar}")
        self.assertEqual(diar.get("message"), "")
        diar_deps = [d for d in st["deps"] if d.get("module") == "diarization"]
        self.assertEqual(diar_deps, [], f"diarization models are present but deps lists: {[d['id'] for d in diar_deps]}")

    # ------------------------------------------------------------------ A3
    def test_03_deps_missing_only_and_well_formed(self):
        st = self.state()
        deps = st["deps"]
        H.save_evidence("deps.json", deps)
        print(f"\n[info] deps ({len(deps)}): {[d.get('id') for d in deps]}", flush=True)
        for d in deps:
            for key in ("id", "label", "module", "dest", "urls"):
                self.assertIn(key, d, f"dep missing {key}: {d}")
            self.assertIsInstance(d["urls"], list)
            self.assertTrue(d["urls"], f"dep has no urls: {d['id']}")
            self.assertIn(d["module"], ("uvr", "rvc", "diarization"))
            dest = Path(d["dest"])
            # missing-only: a file dep must not already exist with content
            if d.get("kind", "file") == "file":
                self.assertFalse(dest.is_file() and dest.stat().st_size > 0,
                                 f"dep {d['id']} is already present but still listed: {dest}")
            else:
                # archives/dirs: not already extracted
                self.assertFalse(dest.is_dir() and any(dest.iterdir()),
                                 f"dir dep {d['id']} already present but still listed: {dest}")
        # This machine has all UVR models, RVC pretraineds and (hopefully) diarization models.
        uvr_deps = [d for d in deps if d["module"] == "uvr"]
        rvc_deps = [d for d in deps if d["module"] == "rvc"]
        self.assertEqual(uvr_deps, [], f"all UVR models exist on this machine, but deps lists: {uvr_deps}")
        self.assertEqual(rvc_deps, [], f"all RVC pretraineds exist on this machine, but deps lists: {rvc_deps}")

    # ------------------------------------------------------------------ A4
    def test_04_tasks_ping_and_settings(self):
        st = self.state()
        tasks = set(st.get("tasks", []))
        missing = EXPECTED_TASKS - tasks
        self.assertFalse(missing, f"tasks not registered: {missing}; registered={sorted(tasks)}")
        ping = self.api.ping()
        self.assertEqual(ping.get("ok"), True)
        self.assertEqual(ping.get("version"), st["version"])

        # save_settings round-trip (persisted to workspace/settings.json)
        before = self.state()["settings"]
        patch = {"ffmpeg": H.FFMPEG, "uvr_models_dir": str(H.UVR_MODELS_SRC)}
        after = self.api.save_settings(patch)
        self.assertEqual(after["ffmpeg"], H.FFMPEG)
        self.assertEqual(after["uvr_models_dir"], str(H.UVR_MODELS_SRC))
        on_disk = json.loads((H.WORKSPACE / "settings.json").read_text("utf-8"))
        self.assertEqual(on_disk["ffmpeg"], H.FFMPEG)
        # unknown keys are ignored
        self.api.save_settings({"definitely_not_a_setting": "x"})
        on_disk = json.loads((H.WORKSPACE / "settings.json").read_text("utf-8"))
        self.assertNotIn("definitely_not_a_setting", on_disk)
        # settings unchanged semantically after round-trip
        self.assertEqual({k: self.state()["settings"][k] for k in SETTINGS_KEYS},
                         {k: before[k] for k in SETTINGS_KEYS})

    # ------------------------------------------------------------------ A4b
    def test_04b_settings_language_persisted_and_patch_safe(self):
        """v0.2.6: settings.language defaults to zh, persists zh|en, survives other patches, invalid -> zh."""
        from backend import downloads

        sf = H.WORKSPACE / "settings.json"
        raw_before = sf.read_text("utf-8") if sf.is_file() else None

        def _reload():
            config.invalidate_settings_cache()
            downloads.invalidate_cache()
            return config.resolved_settings()

        try:
            # default: zh (set explicitly first in case a previous run left en)
            self.api.save_settings({"language": "zh"})
            st = self.state()
            self.assertEqual(st["settings"].get("language"), "zh", "default settings.language must be zh")
            self.assertEqual(config.load_settings()["language"], "zh")
            self.assertEqual(_reload()["language"], "zh")
            # save en -> persisted on disk + visible via load/resolved/get_state (and a fresh Api instance)
            after = self.api.save_settings({"language": "en"})
            self.assertEqual(after["language"], "en")
            on_disk = json.loads(sf.read_text("utf-8"))
            self.assertEqual(on_disk["language"], "en")
            self.assertEqual(config.load_settings()["language"], "en")
            self.assertEqual(_reload()["language"], "en")
            self.assertEqual(self.state()["settings"]["language"], "en")
            self.assertEqual(Api().get_state()["settings"]["language"], "en",
                             "a new Api instance must see persisted language=en")
            # patching other settings must NOT clear language
            self.api.save_settings({"ffmpeg": H.FFMPEG})
            self.assertEqual(self.state()["settings"]["language"], "en", "saving ffmpeg must keep language=en")
            self.assertEqual(json.loads(sf.read_text("utf-8"))["language"], "en")
            self.api.save_settings({"uvr_models_dir": str(H.UVR_MODELS_SRC)})
            self.assertEqual(self.state()["settings"]["language"], "en")
            # switching back to zh persists too
            after = self.api.save_settings({"language": "zh"})
            self.assertEqual(after["language"], "zh")
            self.assertEqual(self.state()["settings"]["language"], "zh")
            self.assertEqual(json.loads(sf.read_text("utf-8"))["language"], "zh")
            # invalid / unexpected values normalise to zh (documented behaviour)
            for raw in ("fr", "", None, 1, True, "english", ["en"]):
                after = self.api.save_settings({"language": raw})
                self.assertEqual(after["language"], "zh", f"language={raw!r} should normalise to zh")
                self.assertEqual(json.loads(sf.read_text("utf-8"))["language"], "zh")
            # case-insensitive 'EN' is accepted as en
            self.api.save_settings({"language": "EN"})
            self.assertEqual(self.state()["settings"]["language"], "en")
            # legacy settings.json without a language key -> default zh, other keys preserved
            sf.write_text(json.dumps({"ffmpeg": H.FFMPEG, "uvr_models_dir": str(H.UVR_MODELS_SRC)}, ensure_ascii=False), "utf-8")
            self.assertEqual(config.load_settings()["language"], "zh")
            self.assertEqual(_reload()["language"], "zh")
            self.assertEqual(Api().get_state()["settings"]["language"], "zh")
            self.assertEqual(config.load_settings()["ffmpeg"], H.FFMPEG)
            # unknown stored value in an old/hand-edited file -> zh (no crash)
            sf.write_text(json.dumps({"language": "klingon", "ffmpeg": H.FFMPEG}, ensure_ascii=False), "utf-8")
            self.assertEqual(config.load_settings()["language"], "zh")
            self.assertEqual(_reload()["language"], "zh")
            print("\n[evidence] settings.language: default zh; en persisted+reloaded; other patches keep en; "
                  "invalid->zh; legacy file w/o language->zh", flush=True)
        finally:
            if raw_before is not None:
                sf.write_text(raw_before, "utf-8")
            elif sf.exists():
                sf.unlink()
            config.invalidate_settings_cache()
            try:
                downloads.invalidate_cache()
            except Exception:
                pass

    # ------------------------------------------------------------------ A5
    def test_05_empty_workspace_autodetect(self):
        """A brand-new workspace with no settings.json: auto-detect engines, empty lists."""
        ws = H.fresh_workspace("autodetect")
        code = (
            "import json, sys\n"
            f"sys.path.insert(0, {str(H.REPO)!r})\n"
            "from backend.bridge import Api\n"
            "st = Api().get_state()\n"
            "keys = ('version','platform','workspace','engines','deps','models','projects',"
            "'active_project_id','settings','recent_jobs','task_errors','tasks')\n"
            "print(json.dumps({k: st.get(k) for k in keys}, ensure_ascii=False, default=str))\n"
        )
        env = dict(os.environ)
        env["MUSIC_COVER_DATA"] = str(ws)
        env["PYTHONPATH"] = str(H.REPO)
        env.pop("MUSIC_COVER_UVR_PYTHON", None)
        env.pop("MUSIC_COVER_RVC_DIR", None)
        env.pop("MUSIC_COVER_UVR_MODELS", None)
        env.pop("MUSIC_COVER_RVC_MODELS", None)
        t0 = time.perf_counter()
        proc = subprocess.run([str(H.BRIDGE_PY), "-c", code], capture_output=True, text=True,
                              env=env, timeout=180, cwd=str(H.REPO))
        elapsed = round(time.perf_counter() - t0, 2)
        self.assertEqual(proc.returncode, 0, f"empty-workspace bridge failed:\nSTDOUT:{proc.stdout[-1500:]}\nSTDERR:{proc.stderr[-1500:]}")
        line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")][-1]
        st = json.loads(line)
        H.save_evidence("state_empty_autodetect.json", st)
        print(f"\n[info] autodetect empty workspace in {elapsed}s: engines="
              f"uvr:{st['engines'].get('uvr', {}).get('ok')} rvc:{st['engines'].get('rvc', {}).get('ok')} "
              f"diar:{st['engines'].get('diarization', {}).get('ok')} deps={[d.get('id') for d in st['deps']]}", flush=True)
        self.assertEqual(st["workspace"], str(ws))
        self.assertEqual(st["projects"], [])
        self.assertIsNone(st["active_project_id"])
        self.assertEqual(st["task_errors"], {})
        # engines auto-detected from the ../envs, ../rvc, ../models layout (no settings.json)
        self.assertTrue(st["engines"]["uvr"]["ok"], f"uvr auto-detect failed: {st['engines'].get('uvr')}")
        self.assertTrue(st["engines"]["rvc"]["ok"], f"rvc auto-detect failed: {st['engines'].get('rvc')}")
        self.assertEqual(Path(st["settings"]["uvr_python"]).resolve(), H.BRIDGE_PY.resolve())
        self.assertEqual(Path(st["settings"]["rvc_dir"]).resolve(), H.RVC_DIR.resolve())
        self.assertEqual(Path(st["settings"]["uvr_models_dir"]).resolve(), H.UVR_MODELS_SRC.resolve())
        # On the dev layout rvc_models_dir auto-detects ../models/rvc (which holds test01),
        # so models is not necessarily empty; it must match the auto-detected dir.
        detected_rvc_models = Path(st["settings"]["rvc_models_dir"])
        self.assertEqual(detected_rvc_models.resolve(), H.RVC_MODELS_SRC.resolve(),
                         f"rvc_models_dir auto-detect unexpected: {detected_rvc_models}")
        # v0.2.3 issue #1: the dev-layout models dir may also contain imported user models whose
        # checkpoints use arbitrary names (e.g. ``naiteiy_best.pth``; scan_checkpoints accepts any
        # non-G_/D_ .pth), so mirror the real listing rule instead of only v0.1 ``*_e_*s.pth`` names.
        expected_models = sorted(
            d.name for d in H.RVC_MODELS_SRC.iterdir()
            if d.is_dir() and any(
                q.is_file() and q.suffix.lower() == ".pth" and q.name[:2].upper() not in ("G_", "D_")
                for q in d.iterdir()
            )
        )
        self.assertEqual(sorted(m["id"] for m in st["models"]), expected_models,
                         "models should match auto-detected rvc_models_dir")
        # all UVR/RVC deps present on this machine -> only possibly diarization models missing
        dep_ids = [d.get("id") for d in st["deps"]]
        self.assertFalse([i for i in dep_ids if str(i).startswith("uvr.")], f"uvr deps wrongly listed: {dep_ids}")
        self.assertFalse([i for i in dep_ids if str(i).startswith("rvc.")], f"rvc deps wrongly listed: {dep_ids}")
        # fresh workspace has no diarization models -> engine reports not-ok with a readable reason, deps lists both
        diar = st["engines"]["diarization"]
        self.assertFalse(diar["ok"], f"diarization.ok should be false without models (fixed engine_status): {diar}")
        self.assertTrue(diar.get("message"), "diarization not ok must explain why")
        self.assertTrue(re.search(r"模型|sherpa|多人声", diar["message"]), f"diarization message not readable: {diar['message']}")
        self.assertIn("diarization.segmentation", dep_ids, f"missing segmentation dep: {dep_ids}")
        self.assertIn("diarization.embedding", dep_ids, f"missing embedding dep: {dep_ids}")
        # workspace was created with the standard dirs
        for d in ("projects", "models", "exports", "logs"):
            self.assertTrue((ws / d).is_dir(), f"workspace dir {d} not created")
        # informational: settings.json may be created lazily on first save_settings
        print(f"[info] empty-start settings.json exists: {(ws / 'settings.json').exists()}", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
