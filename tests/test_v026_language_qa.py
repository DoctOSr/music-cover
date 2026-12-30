#!/usr/bin/env python3
"""v0.2.6 QA — backend `settings.language` persistence (independent of T77's backend unit tests).

Uses an isolated QA root (`/tmp/music-cover-qa/v026_lang` by default; override with MUSIC_COVER_QA_ROOT)
so it never touches the shared default workspace.

Covers:
  1. default language = 'zh' on a fresh workspace and on a legacy settings.json without a `language` key;
  2. save_settings({language:'en'}) persists to workspace/settings.json and survives a reload
     (cache invalidated / fresh Api instance);
  3. mixed patches (other settings) keep `language`; toggling `language` keeps the other settings;
  4. invalid values (e.g. 'fr', None, 123): documented behaviour — must not crash, must not lose the key,
     and whatever is stored is normalised by the frontend (`normalizeUiLang`, verified in the EN E2E);
  5. get_state contract: `settings.language` present, unknown setting keys ignored, no side effects.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("MUSIC_COVER_QA_ROOT", "/tmp/music-cover-qa/v026_lang")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _helpers as H  # noqa: E402

H.setup_env(clean=True)
H.setup_env()

from backend import config  # noqa: E402
from backend.bridge import Api  # noqa: E402

SETTINGS_FILE = H.WORKSPACE / "settings.json"


class LanguageSettingsTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.behavior: dict = {}

    def setUp(self):
        # Each test starts from a clean, default-zh settings state.
        self._write({"language": "zh"})
        self._reload()

    def tearDown(self):
        try:
            self._write({"language": "zh"})
            self._reload()
        except Exception:
            pass

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _write(patch: dict) -> None:
        cur = {}
        if SETTINGS_FILE.is_file():
            try:
                cur = json.loads(SETTINGS_FILE.read_text("utf-8"))
            except Exception:
                cur = {}
        cur.update(patch or {})
        SETTINGS_FILE.write_text(json.dumps(cur, indent=2, ensure_ascii=False), "utf-8")

    @staticmethod
    def _reload() -> None:
        config.invalidate_settings_cache()

    def _disk(self) -> dict:
        return json.loads(SETTINGS_FILE.read_text("utf-8"))

    # ------------------------------------------------------------------ 1
    def test_01_default_zh_fresh_and_legacy(self):
        # fresh workspace (no settings.json at all)
        SETTINGS_FILE.unlink(missing_ok=True)
        self._reload()
        st = self.api.get_state()
        self.assertEqual(st["settings"].get("language"), "zh", f"fresh workspace default language: {st['settings'].get('language')!r}")
        self.assertEqual(config.load_settings().get("language"), "zh")
        self.assertEqual(config.resolved_settings().get("language"), "zh")
        # legacy settings.json without a `language` key (v0.2.5 files)
        SETTINGS_FILE.write_text(json.dumps({"ffmpeg": "/opt/homebrew/bin/ffmpeg", "uvr_models_dir": str(H.UVR_MODELS_SRC)}, ensure_ascii=False, indent=2), "utf-8")
        self._reload()
        st2 = self.api.get_state()
        self.assertEqual(st2["settings"].get("language"), "zh", "legacy settings.json without language must default to zh")
        self.assertEqual(st2["settings"].get("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "legacy keys preserved")
        self.assertEqual(json.loads(SETTINGS_FILE.read_text("utf-8")).get("language"), None, "reading defaults must not rewrite the legacy file")

    # ------------------------------------------------------------------ 2
    def test_02_save_en_persists_and_survives_reload(self):
        out = self.api.save_settings({"language": "en"})
        self.assertEqual(out.get("language"), "en", f"save_settings returned: {out.get('language')!r}")
        disk = self._disk()
        self.assertEqual(disk.get("language"), "en", "language=ne must be written to workspace/settings.json")
        # reload: drop caches + use a fresh Api instance (same process, like an app restart)
        self._reload()
        st = self.api.get_state()
        self.assertEqual(st["settings"].get("language"), "en")
        self._reload()
        fresh = Api()
        self.assertEqual(fresh.get_state()["settings"].get("language"), "en", "fresh Api instance must read en from disk")
        self.assertEqual(config.load_settings().get("language"), "en")
        self.assertIn("language", json.loads(SETTINGS_FILE.read_text("utf-8")))

    # ------------------------------------------------------------------ 3
    def test_03_mixed_patch_keeps_language(self):
        self.api.save_settings({"language": "en"})
        self.assertEqual(self._disk().get("language"), "en")
        # patch another setting -> language must stay en
        self.api.save_settings({"ffmpeg": H.FFMPEG or "/opt/homebrew/bin/ffmpeg"})
        disk = self._disk()
        self.assertEqual(disk.get("language"), "en", f"patching ffmpeg dropped language: {disk}")
        self.assertEqual(disk.get("ffmpeg"), H.FFMPEG or "/opt/homebrew/bin/ffmpeg")
        self._reload()
        self.assertEqual(self.api.get_state()["settings"].get("language"), "en")
        # toggle language -> other settings must stay
        self.api.save_settings({"language": "zh"})
        disk2 = self._disk()
        self.assertEqual(disk2.get("language"), "zh")
        self.assertEqual(disk2.get("ffmpeg"), H.FFMPEG or "/opt/homebrew/bin/ffmpeg", f"language toggle dropped ffmpeg: {disk2}")
        # unknown keys are ignored (whitelist in config.save_settings)
        self.api.save_settings({"bogus_setting": "x", "language": "en"})
        disk3 = self._disk()
        self.assertNotIn("bogus_setting", disk3)
        self.assertEqual(disk3.get("language"), "en")

    # ------------------------------------------------------------------ 4
    def test_04_invalid_language_value_documented(self):
        """Document actual backend behaviour for invalid values; must never crash or drop the key.
        Frontend normalises non-'en' values to 'zh' (normalizeUiLang; verified in EN E2E boot)."""
        for bad in ("fr", "", None, 123, ["en"]):
            out = self.api.save_settings({"language": bad})
            self.assertIn("language", out)
            self._reload()
            st = self.api.get_state()
            self.assertIn("language", st["settings"], f"language key lost after saving {bad!r}")
            disk = self._disk()
            self.assertIn("language", disk)
            self.behavior[repr(bad)] = {"stored": disk.get("language"), "state": st["settings"].get("language")}
            # backend must never crash and the value must be usable by the frontend normaliser
            self.assertIn(st["settings"].get("language"), ("fr", "", None, 123, ["en"], "zh"))
        # restore valid values
        self.api.save_settings({"language": "en"})
        self._reload()
        self.assertEqual(self.api.get_state()["settings"].get("language"), "en")
        self.api.save_settings({"language": "zh"})
        self._reload()
        self.assertEqual(self.api.get_state()["settings"].get("language"), "zh")
        H.save_evidence("v026_language_invalid_behavior.json", {"note": "backend stores invalid values as-is (no validation, no crash); frontend normalizeUiLang maps anything != 'en' to 'zh'", "observed": self.behavior})

    # ------------------------------------------------------------------ 5
    def test_05_state_contract_and_no_side_effects(self):
        before = self.api.get_state()
        self.assertIn("language", before["settings"])
        proj_ids = [p["id"] for p in before.get("projects", [])]
        model_ids = [m["id"] for m in before.get("models", [])]
        self.api.save_settings({"language": "en"})
        self._reload()
        after = self.api.get_state()
        self.assertEqual(after["settings"].get("language"), "en")
        self.assertEqual([p["id"] for p in after.get("projects", [])], proj_ids, "language change must not affect projects")
        self.assertEqual([m["id"] for m in after.get("models", [])], model_ids, "language change must not affect models")
        for k in ("uvr_python", "rvc_dir", "rvc_python", "uvr_models_dir", "rvc_models_dir", "ffmpeg", "language"):
            self.assertIn(k, after["settings"], f"settings key {k} missing")
        self.assertIsInstance(after["settings"]["language"], str)
        self.assertEqual(after["version"], config.app_version())


if __name__ == "__main__":
    unittest.main(verbosity=2)
