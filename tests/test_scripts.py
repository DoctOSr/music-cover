"""I. Installation / launch scripts cross-checks (static + safe dry-runs; no heavy installs)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import _helpers as H

REPO = H.REPO
SCRIPTS = REPO / "scripts"
DOCS = REPO / "docs"


class ScriptsTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

    # ------------------------------------------------------------------ I1
    def test_01_required_files_and_exec_bits(self):
        required = [
            "scripts/setup_macos.sh", "scripts/setup_windows.ps1",
            "scripts/start_macos.command", "scripts/start_windows.bat",
            "requirements.txt", "requirements-uvr.txt",
            "docs/INSTALL.md", "docs/QUICKSTART.md", "README.md", ".gitignore", "LICENSE",
        ]
        missing = [f for f in required if not (REPO / f).is_file()]
        self.assertFalse(missing, f"required files missing: {missing}")
        for f in ("scripts/setup_macos.sh", "scripts/start_macos.command", "scripts/dev_run_macos.sh"):
            p = REPO / f
            self.assertTrue(os.access(p, os.X_OK), f"{f} should be executable (chmod +x)")
        for f in required:
            p = REPO / f
            self.assertGreater(p.stat().st_size, 100, f"{f} looks empty")
        print(f"\n[evidence] required files present: {len(required)}; sizes: "
              + ", ".join(f"{f}={ (REPO / f).stat().st_size }" for f in required), flush=True)

    # ------------------------------------------------------------------ I2
    def test_02_shell_and_python_syntax(self):
        # bash -n on every shell script
        for p in sorted(SCRIPTS.glob("*.sh")) + sorted(SCRIPTS.glob("*.command")):
            proc = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, f"bash syntax error in {p.name}:\n{proc.stderr}")
        # py_compile on helper python scripts
        for p in sorted(SCRIPTS.glob("*.py")):
            proc = subprocess.run([str(H.BRIDGE_PY), "-m", "py_compile", str(p)], capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, f"py_compile failed for {p.name}:\n{proc.stderr}")
        print("\n[evidence] bash -n + py_compile OK for: " + ", ".join(p.name for p in sorted(SCRIPTS.glob("*")) if p.is_file() and p.suffix in (".sh", ".command", ".py")), flush=True)

    # ------------------------------------------------------------------ I3
    def test_03_no_machine_specific_paths(self):
        """No /Users/music/tool or /Users/naiteiy hardcoded in code/scripts/requirements."""
        patterns = ["/Users/music/tool", "/Users/naiteiy", "/Volumes/", "C:\\\\Users\\\\"]
        offenders = []
        scan = list(SCRIPTS.rglob("*")) + list((REPO / "backend").glob("*.py")) + list((REPO / "web" / "src").rglob("*")) \
            + list(REPO.glob("requirements*.txt"))
        if (REPO / "web" / "dist").exists():
            scan += list((REPO / "web" / "dist").rglob("*"))
        for p in scan:
            if not p.is_file():
                continue
            if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".map", ".pyc"):
                continue
            if "node_modules" in p.parts or "__pycache__" in p.parts:
                continue
            try:
                text = p.read_text("utf-8", errors="ignore")
            except OSError:
                continue
            for pat in patterns:
                for m in re.finditer(re.escape(pat), text):
                    line = text.count("\n", 0, m.start()) + 1
                    # Windows script legitimately mentions C:\Users as an example path; only flag real dev paths
                    if pat == "C:\\\\Users\\\\":
                        continue
                    offenders.append(f"{p.relative_to(REPO)}:{line}: {pat}")
        self.assertFalse(offenders, "machine-specific paths found in shipped code/scripts:\n" + "\n".join(offenders[:20]))
        # docs: dev-layout mentions are allowed only as clearly-marked examples; report count for the report
        doc_hits = []
        for p in list(DOCS.glob("*.md")) + [REPO / "README.md"]:
            if not p.is_file():
                continue
            text = p.read_text("utf-8", errors="ignore")
            n = text.count("/Users/music/tool") + text.count("/Users/naiteiy")
            if n:
                doc_hits.append(f"{p.name}:{n}")
        print(f"\n[info] docs mentioning dev-machine paths (allowed as dev examples, review only): {doc_hits}", flush=True)

    # ------------------------------------------------------------------ I4
    def test_04_windows_scripts_static(self):
        ps = (REPO / "scripts" / "setup_windows.ps1").read_text("utf-8", errors="replace")
        bat = (REPO / "scripts" / "start_windows.bat").read_text("utf-8", errors="replace")
        # PowerShell: should cover venv, requirements, UVR, Applio, ffmpeg, download; no bash-only syntax markers
        for token in ("requirements.txt", "requirements-uvr.txt", "Applio", "ffmpeg", "venv", "audio-separator"):
            self.assertIn(token, ps, f"setup_windows.ps1 missing {token!r}")
        self.assertTrue(re.search(r"pywebview|requirements\.txt", ps))
        self.assertTrue(re.search(r"(?im)^\s*param\s*\(", ps), "setup_windows.ps1 should declare a param() block")
        self.assertNotIn("#!/bin/bash", ps)
        # .bat: must launch backend\\main.py via a python, resolve repo root relative to script
        self.assertIn("backend\\main.py", bat)
        self.assertIn("%~dp0", bat, "start_windows.bat should resolve paths from its own location")
        self.assertTrue(re.search(r"pywebview|findstr|python", bat, re.I))
        # CRLF line endings for .bat are recommended; report actual
        raw_bat = (REPO / "scripts" / "start_windows.bat").read_bytes()
        crlf = raw_bat.count(b"\r\n")
        lf = raw_bat.count(b"\n")
        print(f"\n[info] start_windows.bat line endings: CRLF={crlf} LF={lf}", flush=True)
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if pwsh:
            code = ("$ErrorActionPreference='Stop'; $t=$null; $e=$null; "
                    f"[System.Management.Automation.Language.Parser]::ParseFile('{REPO / 'scripts' / 'setup_windows.ps1'}', [ref]$t, [ref]$e) | Out-Null; "
                    "if ($e -and $e.Count -gt 0) { $e | ForEach-Object { Write-Output $_.Message }; exit 1 } else { Write-Output 'PS_PARSE_OK' }")
            proc = subprocess.run([pwsh, "-NoProfile", "-Command", code], capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, f"PowerShell parse failed:\n{proc.stdout}\n{proc.stderr}")
            print(f"[evidence] PowerShell parser: {proc.stdout.strip()}", flush=True)
        else:
            print("[info] pwsh not installed on this Mac -> setup_windows.ps1 only statically reviewed (not executed)", flush=True)

    # ------------------------------------------------------------------ I5
    def test_05_repo_hygiene(self):
        gi = (REPO / ".gitignore").read_text("utf-8", errors="ignore")
        for pat in ("/workspace/", "/engines/", "*.pth", "*.onnx", "*.index", "node_modules/", "__pycache__/"):
            self.assertIn(pat, gi, f".gitignore missing {pat}")
        # web/dist must NOT be ignored (contract: commit dist for end users); ignore comment lines
        ignore_lines = [ln.strip() for ln in gi.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        dist_ignored = [ln for ln in ignore_lines if ln.rstrip("/") in ("web/dist", "dist", "**/dist", "web/dist/")]
        self.assertFalse(dist_ignored, f".gitignore must not ignore web/dist: {dist_ignored}")
        # no huge files in tracked/untracked repo paths (excluding gitignored dirs & node_modules)
        huge = []
        skip_dirs = {".git", "node_modules", "engines", "workspace", "$TMP"}
        for p in REPO.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(REPO)
            if any(part in skip_dirs for part in rel.parts):
                continue
            if p.stat().st_size > 8 * 1024 * 1024:
                huge.append(f"{rel} ({p.stat().st_size / 1048576:.1f}MB)")
        self.assertFalse(huge, f"large files in repo (should be gitignored/excluded): {huge}")
        # requirements are pinned-ish (at least list real packages)
        req = (REPO / "requirements.txt").read_text("utf-8")
        for token in ("pywebview", "numpy", "soundfile", "requests", "ncmdump"):
            self.assertIn(token, req, f"requirements.txt missing {token}")
        req_uvr = (REPO / "requirements-uvr.txt").read_text("utf-8")
        self.assertIn("audio-separator", req_uvr)
        # stray runtime dirs at repo root (not gitignored) would be a hygiene issue
        stray = [d.name for d in REPO.iterdir() if d.is_dir() and d.name.startswith("$")]
        if stray:
            print(f"[warn] stray empty directories at repo root (not tracked by git, but unclean): {stray}", flush=True)

    # ------------------------------------------------------------------ I6
    def test_06_scripts_help_and_dry_run(self):
        """Safe invocations: --help / diagnostic entrypoints must work without installing anything."""
        setup = SCRIPTS / "setup_macos.sh"
        proc = subprocess.run(["bash", str(setup), "--help"], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, f"setup_macos.sh --help failed:\n{proc.stderr[-800:]}")
        help_text = proc.stdout
        for token in ("--skip-engines", "--with-models", "setup_macos.sh"):
            self.assertIn(token, help_text, f"--help missing {token}")
        print(f"\n[evidence] setup_macos.sh --help OK ({len(help_text.splitlines())} lines)", flush=True)

        # configure_settings.py: supports --help; should not crash
        for script in ("configure_settings.py", "download_models.py"):
            p = SCRIPTS / script
            proc = subprocess.run([str(H.BRIDGE_PY), str(p), "--help"], capture_output=True, text=True, timeout=60,
                                  cwd=str(REPO))
            self.assertEqual(proc.returncode, 0, f"{script} --help failed:\n{proc.stderr[-800:]}")
            self.assertGreater(len(proc.stdout.strip()), 40, f"{script} --help produced no usage")
            print(f"[evidence] {script} --help OK", flush=True)

        # dev_run_macos.sh must be safe: check it only configures settings/launches, or has a --help/--check path
        dev = SCRIPTS / "dev_run_macos.sh"
        txt = dev.read_text("utf-8")
        self.assertIn("settings.json", txt)
        self.assertIn("backend/main.py", txt)

        # start_macos.command should find a python without launching: at least static checks
        start = (SCRIPTS / "start_macos.command").read_text("utf-8")
        for token in ("MUSIC_COVER_PYTHON", "backend/main.py", "engines/app-venv", "web/dist"):
            self.assertIn(token, start, f"start_macos.command missing {token}")
        self.assertTrue(os.access(SCRIPTS / "start_macos.command", os.X_OK))


if __name__ == "__main__":
    unittest.main(verbosity=2)
