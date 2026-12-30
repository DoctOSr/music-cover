#!/usr/bin/env python3
"""v0.2.7 — macOS ad-hoc signing & first-launch UX checks.

Why: v0.0.2.6 and earlier shipped an outer `.app` bundle that was not deeply signed
(`codesign --verify` failed with "code has no resources but signature indicates they must be
present"). Browser downloads carry `com.apple.quarantine`, so macOS Gatekeeper showed the
misleading "MusicCover Studio.app is damaged / 已损坏" dialog and only offered "Move to Trash".
v0.2.7 adds an electron-builder afterPack hook that deep ad-hoc signs the app; Gatekeeper now
offers "Open Anyway / 仍要打开" in System Settings → Privacy & Security, and the DMG bundles
`Open MusicCover Studio.command` (clears quarantine + opens) plus `FIRST LAUNCH.txt`.

Run:
  python3 -m unittest tests.test_macos_signing -v
  /Users/music/tool/envs/uvr/bin/python -m unittest tests.test_macos_signing -v
"""
from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PKG = json.loads((REPO / "package.json").read_text("utf-8"))
VERSION = PKG["version"]
APP_NAME = "MusicCover Studio.app"
HELPER = "Open MusicCover Studio.command"
GUIDE = "FIRST LAUNCH.txt"
CODESIGN = "/usr/bin/codesign"
XATTR = "/usr/bin/xattr"
HDIUTIL = "/usr/bin/hdiutil"


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def discover_artifacts() -> dict:
    """Locate release artifacts for the current version (arm64 DMG/zip prioritized)."""
    release = REPO / "release"
    out: dict[str, Path | None] = {"app": None, "dmg": None, "zip": None}
    if not release.is_dir():
        return out
    dmg = release / f"MusicCover Studio-{VERSION}-arm64.dmg"
    out["dmg"] = dmg if dmg.is_file() else None
    zips = sorted(release.glob(f"MusicCover Studio-{VERSION}-*arm64*.zip"))
    out["zip"] = zips[0] if zips else None
    apps = sorted(release.glob("mac*/MusicCover Studio.app"))
    out["app"] = apps[0] if apps else None
    return out


ART = discover_artifacts()
HAS_APP = bool(ART["app"])
HAS_DMG = bool(ART["dmg"])
HAS_ZIP = bool(ART["zip"])


def codesign_info(app: Path) -> str:
    r = run([CODESIGN, "-dv", "--verbose=2", str(app)])
    return (r.stdout or "") + (r.stderr or "")


def codesign_verify(app: Path) -> tuple[bool, str]:
    r = run([CODESIGN, "--verify", "--deep", "--strict", "--verbose=2", str(app)])
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()


class StaticConfigTest(unittest.TestCase):
    """Config/scripts must keep the signing + helper pipeline wired up."""

    def test_01_build_config_has_afterpack_hook(self):
        build = PKG.get("build") or {}
        self.assertEqual(build.get("afterPack"), "scripts/after_pack_macos_sign.cjs")
        hook = REPO / "scripts" / "after_pack_macos_sign.cjs"
        self.assertTrue(hook.is_file(), "afterPack hook missing")
        src = hook.read_text("utf-8")
        for needle in [
            "--force",
            "--deep",
            "--sign",
            "'-'",
            "--verify",
            "--strict",
            "electronPlatformName !== 'darwin'",
            "MC_ADHOC_SIGN",
            "CSC_LINK",
            "CSC_NAME",
        ]:
            self.assertIn(needle, src, f"hook should contain {needle!r}")

    def test_02_dmg_script_verifies_signature_and_bundles_helpers(self):
        src = (REPO / "scripts" / "make_dmg.sh").read_text("utf-8")
        for needle in [
            "codesign --verify --deep --strict",
            "Open MusicCover Studio.command",
            "FIRST LAUNCH.txt",
            "open_macos.command",
            "chmod 755",
        ]:
            self.assertIn(needle, src, f"make_dmg.sh should contain {needle!r}")
        self.assertTrue((REPO / "scripts" / "open_macos.command").is_file())
        self.assertTrue((REPO / "scripts" / "FIRST_LAUNCH.txt").is_file())

    def test_03_helper_removes_quarantine_and_opens(self):
        src = (REPO / "scripts" / "open_macos.command").read_text("utf-8")
        for needle in [
            "xattr -dr com.apple.quarantine",
            "open -a",
            "MC_APP_PATH",
            "MC_DRY_RUN",
            "MC_SKIP_OPEN",
            "MC_ASSUME_YES",
            "version_gt",
            "系统设置",
            "仍要打开",
            "Open Anyway",
        ]:
            self.assertIn(needle, src, f"helper should contain {needle!r}")

    def test_04_ci_verifies_signing_and_dmg_helpers(self):
        wf = (REPO / ".github" / "workflows" / "build.yml").read_text("utf-8")
        for needle in [
            "Verify ad-hoc code signing",
            "codesign --verify --deep --strict",
            "Open MusicCover Studio.command",
            "FIRST LAUNCH.txt",
        ]:
            self.assertIn(needle, wf, f"workflow should contain {needle!r}")

    def test_05_guide_explains_both_allow_paths(self):
        txt = (REPO / "scripts" / "FIRST_LAUNCH.txt").read_text("utf-8")
        for needle in ["仍要打开", "Open Anyway", "Open MusicCover Studio.command", "xattr", "已损坏", "SHA-256"]:
            self.assertIn(needle, txt, f"FIRST LAUNCH guide should contain {needle!r}")

    def test_06b_runtime_never_writes_bytecode_into_bundle(self):
        main = (REPO / "electron" / "main.js").read_text("utf-8")
        self.assertIn("env.PYTHONDONTWRITEBYTECODE = '1'", main)
        rpc = (REPO / "backend" / "rpc_server.py").read_text("utf-8")
        self.assertIn("sys.dont_write_bytecode = True", rpc)

    def test_06_version_surfaces(self):
        self.assertRegex(VERSION, r"^0\.2\.\d+$")
        webpkg = json.loads((REPO / "web" / "package.json").read_text("utf-8"))
        self.assertEqual(webpkg["version"], VERSION)
        sys.path.insert(0, str(REPO))
        try:
            import backend.config as cfg  # noqa: PLC0415
            self.assertEqual(cfg.app_version(), VERSION)
        finally:
            sys.path.pop(0)


class HelperBehaviourTest(unittest.TestCase):
    """Run the bundled helper against temporary copies (no real app launch)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mc-helper-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def test_10_dry_run_existing_target(self):
        target = self.tmp / APP_NAME
        target.mkdir()
        env = {**os.environ, "MC_APP_PATH": str(target), "MC_DRY_RUN": "1"}
        env.pop("ELECTRON_RUN_AS_NODE", None)
        r = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("xattr -dr com.apple.quarantine", r.stdout)
        self.assertIn("open -a", r.stdout)
        self.assertNotIn("[dry-run] would run: ditto", r.stdout)

    def test_11_dry_run_copies_from_source_when_missing(self):
        src = self.tmp / "source" / APP_NAME
        src.mkdir(parents=True)
        target = self.tmp / "Applications" / APP_NAME
        env = {
            **os.environ,
            "MC_APP_PATH": str(target),
            "MC_SOURCE_APP": str(src),
            "MC_DRY_RUN": "1",
        }
        env.pop("ELECTRON_RUN_AS_NODE", None)
        r = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[dry-run] would run: ditto", r.stdout)

    def test_12_missing_app_and_missing_source_is_actionable(self):
        env = {
            **os.environ,
            "MC_APP_PATH": str(self.tmp / "missing.app"),
            "MC_SOURCE_APP": str(self.tmp / "missing-src.app"),
            "MC_DRY_RUN": "1",
        }
        env.pop("ELECTRON_RUN_AS_NODE", None)
        r = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("未找到", r.stdout)
        self.assertIn("not found in /Applications", r.stdout)

    # -- upgrade handling: source (DMG) newer/older/same as installed app -------------------
    def _fake_app(self, name: str, version: str) -> Path:
        app = self.tmp / name / APP_NAME
        (app / "Contents" / "MacOS").mkdir(parents=True)
        plist = {
            "CFBundleShortVersionString": version,
            "CFBundleIdentifier": "com.naiteiy.musiccover",
            "CFBundleExecutable": "MusicCover Studio",
        }
        import plistlib
        (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(plist))
        return app

    def test_14_dry_run_would_replace_older_installed_app(self):
        src = self._fake_app("source-new", "0.2.7")
        target = self._fake_app("installed-old", "0.2.6")
        env = {
            **os.environ,
            "MC_APP_PATH": str(target),
            "MC_SOURCE_APP": str(src),
            "MC_DRY_RUN": "1",
        }
        env.pop("ELECTRON_RUN_AS_NODE", None)
        r = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("已安装旧版 v0.2.6", r.stdout)
        self.assertIn("[dry-run] would run: rm -rf", r.stdout)
        self.assertIn("&& ditto", r.stdout)

    def test_15_same_or_older_source_does_not_replace(self):
        for src_ver, app_ver in (("0.2.7", "0.2.7"), ("0.2.6", "0.2.7")):
            with self.subTest(src=src_ver, installed=app_ver):
                base = self.tmp / f"case-{src_ver}-{app_ver}"
                shutil.rmtree(base, ignore_errors=True)
                src = self._fake_app(f"case-{src_ver}-{app_ver}/source", src_ver)
                target = self._fake_app(f"case-{src_ver}-{app_ver}/installed", app_ver)
                env = {
                    **os.environ,
                    "MC_APP_PATH": str(target),
                    "MC_SOURCE_APP": str(src),
                    "MC_DRY_RUN": "1",
                }
                env.pop("ELECTRON_RUN_AS_NODE", None)
                r = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertNotIn("would run: rm -rf", r.stdout)
                self.assertNotIn("已安装旧版", r.stdout)

    @unittest.skipUnless(HAS_ZIP, "requires release arm64 zip (build first)")
    def test_13_helper_clears_simulated_browser_quarantine(self):
        """Copy app out of the zip, add a Safari-style quarantine flag, run helper with
        MC_SKIP_OPEN=1: quarantine must be gone and the signature must remain valid."""
        extract = self.tmp / "extract"
        extract.mkdir()
        unzip = "/usr/bin/unzip"
        r = run([unzip, "-q", str(ART["zip"]), "-d", str(extract)])
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        app = extract / APP_NAME
        self.assertTrue(app.is_dir(), f"zip did not contain {APP_NAME}")
        q = run([XATTR, "-w", "com.apple.quarantine", "0083;6b34fefe;Safari;00000000-0000-0000-0000-000000000000", str(app)])
        self.assertEqual(q.returncode, 0, q.stderr)
        self.assertIn("com.apple.quarantine", run([XATTR, "-l", str(app)]).stdout)
        env = {
            **os.environ,
            "MC_APP_PATH": str(app),
            "MC_SKIP_OPEN": "1",
        }
        env.pop("ELECTRON_RUN_AS_NODE", None)
        h = run(["/bin/bash", str(REPO / "scripts" / "open_macos.command")], env=env)
        self.assertEqual(h.returncode, 0, h.stdout + h.stderr)
        self.assertIn("[test] skipped open", h.stdout)
        self.assertNotIn("com.apple.quarantine", run([XATTR, "-l", str(app)]).stdout)
        ok, detail = codesign_verify(app)
        self.assertTrue(ok, detail)
        self.assertIn("Identifier=com.naiteiy.musiccover", codesign_info(app))


@unittest.skipUnless(HAS_APP, "requires release/mac-arm64 app (build first)")
class ArtifactSigningTest(unittest.TestCase):
    """Verify the built artifact: valid deep ad-hoc signature (not 'damaged')."""

    def test_20_app_deep_signature_valid(self):
        app = ART["app"]
        ok, detail = codesign_verify(app)
        self.assertTrue(ok, detail)
        info = codesign_info(app)
        self.assertIn("Identifier=com.naiteiy.musiccover", info)
        self.assertIn("Signature=adhoc", info)
        self.assertNotIn("linker-signed", info)
        self.assertRegex(info, r"Sealed Resources version=\d+ rules=\d+ files=\d+")
        # spctl rejects ad-hoc as unnotarized (expected: user allows via Open Anyway),
        # but it must NOT report the broken-bundle error that causes the "damaged" dialog.
        sp = run(["/usr/sbin/spctl", "-a", "-vvv", "-t", "execute", str(app)])
        out = (sp.stdout or "") + (sp.stderr or "")
        self.assertNotIn("code has no resources", out)
        self.assertNotIn("invalid API object reference", out)
        self.assertIn("rejected", out)

    def test_20b_no_bytecode_cache_in_packaged_app(self):
        """A clean build must not contain __pycache__/*.pyc inside the signed app; the runtime
        env fix (PYTHONDONTWRITEBYTECODE) keeps it that way after launch."""
        app = ART["app"]
        pyc = [str(p.relative_to(app)) for p in app.rglob("*.pyc")]
        caches = [str(p.relative_to(app)) for p in app.rglob("__pycache__") if p.is_dir()]
        self.assertEqual(pyc, [], f"packaged app contains .pyc files: {pyc[:5]}")
        self.assertEqual(caches, [], f"packaged app contains __pycache__ dirs: {caches[:5]}")

    def test_21_app_version(self):
        plist = plistlib.loads((ART["app"] / "Contents" / "Info.plist").read_bytes())
        self.assertEqual(plist.get("CFBundleShortVersionString"), VERSION)
        self.assertEqual(plist.get("CFBundleIdentifier"), "com.naiteiy.musiccover")

    @unittest.skipUnless(HAS_ZIP, "requires release arm64 zip")
    def test_22_zip_app_signed_and_same_version(self):
        with tempfile.TemporaryDirectory(prefix="mc-zip-verify-") as td:
            r = run(["/usr/bin/unzip", "-q", str(ART["zip"]), "-d", td])
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            app = Path(td) / APP_NAME
            ok, detail = codesign_verify(app)
            self.assertTrue(ok, detail)
            self.assertIn("Identifier=com.naiteiy.musiccover", codesign_info(app))
            plist = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
            self.assertEqual(plist.get("CFBundleShortVersionString"), VERSION)

    @unittest.skipUnless(HAS_DMG, "requires release arm64 dmg")
    def test_23_dmg_app_signed_and_contains_first_launch_helpers(self):
        mnt = Path(tempfile.mkdtemp(prefix="mc-dmg-verify-"))
        self.addCleanup(lambda: shutil.rmtree(mnt, ignore_errors=True))
        try:
            a = run([HDIUTIL, "attach", "-nobrowse", "-readonly", "-mountpoint", str(mnt), str(ART["dmg"])])
            self.assertEqual(a.returncode, 0, (a.stdout + a.stderr)[-500:])
            try:
                app = mnt / APP_NAME
                self.assertTrue(app.is_dir(), "DMG is missing MusicCover Studio.app")
                ok, detail = codesign_verify(app)
                self.assertTrue(ok, detail)
                info = codesign_info(app)
                self.assertIn("Identifier=com.naiteiy.musiccover", info)
                self.assertIn("Signature=adhoc", info)
                helper = mnt / HELPER
                guide = mnt / GUIDE
                self.assertTrue(helper.is_file(), f"DMG missing {HELPER}")
                self.assertTrue(os.access(helper, os.X_OK), f"{HELPER} is not executable")
                self.assertTrue(guide.is_file(), f"DMG missing {GUIDE}")
                self.assertIn("仍要打开", guide.read_text("utf-8"))
                self.assertTrue((mnt / "Applications").is_symlink(), "DMG missing Applications shortcut")
                plist = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
                self.assertEqual(plist.get("CFBundleShortVersionString"), VERSION)
            finally:
                run([HDIUTIL, "detach", str(mnt), "-quiet"])
        finally:
            # rmdir only if the mountpoint is now empty (attach may have failed above)
            try:
                mnt.rmdir()
            except OSError:
                pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
