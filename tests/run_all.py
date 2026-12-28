#!/usr/bin/env python3
"""QA test runner for MusicCover Studio.

Runs each test module in its own process with an isolated workspace under
``/tmp/music-cover-qa/<module>/workspace`` (cleaned before each run), so a slow
training test can run independently from the rest.

Usage (bridge python):
  python tests/run_all.py                      # all modules, sequential
  python tests/run_all.py --only state,import  # selected modules
  python tests/run_all.py --list
  python tests/run_all.py --tag full           # workspace root /tmp/music-cover-qa-full
  python tests/run_all.py --no-clean
Exit code = number of failed modules.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent

# module -> (test file, timeout seconds, needs real engines?)
MODULES: dict[str, tuple[str, int]] = {
    "state": ("test_state.py", 300),
    "import": ("test_import.py", 600),
    "separate": ("test_separate.py", 1200),
    "convert": ("test_convert.py", 1200),
    "training": ("test_training.py", 2400),
    "mixer": ("test_mixer.py", 900),
    "robustness": ("test_robustness.py", 900),
    "scripts": ("test_scripts.py", 120),
    # ---- v0.2 (Electron + tool/project split)
    "v02_rpc": ("test_v02_rpc.py", 900),
    "v02_backend": ("test_v02_backend.py", 1200),
    "v02_import_model": ("test_v02_import_model.py", 900),
    "v02_visual": ("test_v02_visual.py", 180),
    # ---- v0.2.1 (converted naming / de_electric / app name / minimal icon)
    "v021": ("test_v021.py", 900),
    "v021_assets": ("test_v021_assets.py", 120),
    # ---- v0.2.2 (mixer DSP brightness/wet)
    "v022_dsp": ("test_v022_dsp.py", 600),
    "ui_electron": ("ui_electron.py", 1200),
    "packaging": ("test_packaging.py", 420),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="comma separated module names")
    ap.add_argument("--tag", default="", help="workspace root suffix: /tmp/music-cover-qa-<tag>")
    ap.add_argument("--no-clean", action="store_true", help="reuse module workspace")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--pattern", default="", help=argparse.SUPPRESS)
    ap.add_argument("--ui-mode", default="all", choices=["all", "light", "probe", "display", "firstrun", "flow", "desktop", "lock", "packaged", "static", "discover"],
                    help="mode passed to ui_electron.py when the ui_electron module runs (default: all)")
    args = ap.parse_args()

    if args.list:
        for k, (f, t) in MODULES.items():
            print(f"{k:12s} {f:24s} timeout={t}s")
        return 0

    names = [n.strip() for n in args.only.split(",") if n.strip()] or list(MODULES)
    for n in names:
        if n not in MODULES:
            print(f"unknown module: {n}", file=sys.stderr)
            return 2

    root = Path(f"/tmp/music-cover-qa-{args.tag}" if args.tag else "/tmp/music-cover-qa")
    logs = root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    python = sys.executable

    summary: list[dict] = []
    t_all = time.perf_counter()
    for name in names:
        fname, timeout = MODULES[name]
        ws_root = root / name
        if not args.no_clean and ws_root.exists():
            shutil.rmtree(ws_root, ignore_errors=True)
        ws_root.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env["MUSIC_COVER_QA_ROOT"] = str(ws_root)
        env["PYTHONPATH"] = str(TESTS_DIR) + os.pathsep + str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        log_path = logs / f"{name}.log"
        if fname == "ui_electron.py":
            # ui_electron.py is a standalone runner (not unittest): drives real Electron modes and prints TEST_JS_RESULT
            cmd = [python, fname, "--mode", args.ui_mode]
        else:
            cmd = [python, "-m", "unittest", "-v", fname] if not args.pattern else [python, "-m", "unittest", "-v", "-k", args.pattern, fname]
        t0 = time.perf_counter()
        print(f"\n{'=' * 78}\n== [{name}] {fname} (timeout {timeout}s) -> {log_path}\n{'=' * 78}", flush=True)
        try:
            with open(log_path, "w", encoding="utf-8") as fh:
                proc = subprocess.run(cmd, cwd=str(TESTS_DIR), env=env, stdout=fh, stderr=subprocess.STDOUT,
                                      timeout=timeout, text=True)
            rc = proc.returncode
            timed_out = False
        except subprocess.TimeoutExpired:
            rc = 124
            timed_out = True
        elapsed = round(time.perf_counter() - t0, 1)
        # print (possibly long) log tail
        try:
            text = log_path.read_text("utf-8", errors="replace")
        except Exception:
            text = ""
        lines = text.splitlines()
        print("\n".join(lines[-80:]))
        if len(lines) > 80:
            print(f"... ({len(lines) - 80} earlier lines in {log_path})")
        status = "PASS" if rc == 0 else ("TIMEOUT" if timed_out else "FAIL")
        print(f"== [{name}] {status} in {elapsed}s (rc={rc})", flush=True)
        summary.append({"module": name, "file": fname, "status": status, "rc": rc, "elapsed_s": elapsed,
                        "log": str(log_path), "timed_out": timed_out})

    total = round(time.perf_counter() - t_all, 1)
    out = {"tag": args.tag or "default", "total_elapsed_s": total, "modules": summary,
           "at": time.strftime("%Y-%m-%d %H:%M:%S")}
    out_path = logs / f"summary_{args.tag or 'default'}.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), "utf-8")
    print(f"\n{'=' * 78}\n== SUMMARY ({total}s) -> {out_path}")
    for row in summary:
        print(f"  {row['status']:7s} {row['module']:12s} {row['elapsed_s']:7.1f}s  {row['log']}")
    failed = sum(1 for r in summary if r["status"] != "PASS")
    print(f"== {len(summary) - failed}/{len(summary)} modules passed")
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
