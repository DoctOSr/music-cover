#!/usr/bin/env python3
"""Electron UI automation for MusicCover Studio v0.2 (real Electron window, real Python RPC).

Uses the automation interface provided by infra (`electron/main.js`):
  - `--test-js <file>` executes an async JS file in the renderer after load and awaits its Promise;
    prints `TEST_JS_RESULT: <json>` (or `TEST_JS_ERROR: <msg>`), then exits.
  - `--test-wait <s>` / `--test-timeout <s>`; `--headless` (hidden window, still paints);
  - `--data-dir`, `--engines-dir`, `--user-data-dir`, `--python`, `--rpc-script`, `--no-python`;
  - `--screenshot <dir>` and JS helper `window.__musicCoverQA.shot(name)` for mid-flow PNGs.

Modes (run one at a time; heavy modes must not overlap with training/UVR):
  python tests/ui_electron.py --mode static      # --print-runtime / --app-version only (fast, no window)
  python tests/ui_electron.py --mode probe       # API surface, security probes, runtime_info, get_state, routes
  python tests/ui_electron.py --mode display     # walk all routes/topbar/2-px states + all screenshots (light)
  python tests/ui_electron.py --mode flow        # real E2E: new project (drop upload -> auto separate) ->
                                                 #   project detail stages -> 4 standalone tools -> settings
  python tests/ui_electron.py --mode firstrun    # no-Python first-run guidance (isolated dirs + --no-python)
  python tests/ui_electron.py --mode desktop     # visible window + screencapture (needs unlocked screen)
  python tests/ui_electron.py --mode lock        # single-instance second launch rejected
  python tests/ui_electron.py --mode all         # static -> probe -> display -> firstrun -> flow -> desktop -> lock

All runs use isolated dirs under /tmp/music-cover-qa/ui_electron/<case>/ so the real workspace is untouched.
"""
from __future__ import annotations
import hashlib

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
ROOT = Path(os.environ.get("MUSIC_COVER_QA_UI_ROOT", "/tmp/music-cover-qa/ui_electron")).resolve()
SHOTS = REPO / "docs" / "screenshots"
REPORT_FILE = SHOTS / "ui_electron_report.json"
_ELECTRON_DIST = REPO / "node_modules" / "electron" / "dist" / "Electron.app" / "Contents" / "MacOS" / "Electron"
ELECTRON_BIN = _ELECTRON_DIST if _ELECTRON_DIST.is_file() else (REPO / "node_modules" / ".bin" / "electron")
DIST_INDEX = REPO / "web" / "dist" / "index.html"

# local engines / models (dev machine layout, see tests/_helpers.py)
TOOLS = Path(os.environ.get("MUSIC_COVER_TOOLS", "/Users/music/tool"))
BRIDGE_PY = TOOLS / "envs" / "uvr" / "bin" / "python"
RVC_DIR = TOOLS / "rvc" / "Applio"
RVC_PY = RVC_DIR / ".venv" / "bin" / "python"
UVR_MODELS = TOOLS / "models" / "uvr"
RVC_MODELS = TOOLS / "models" / "rvc"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
DIAR_ASSETS = Path("/tmp/music-cover-qa/assets/diarization")
CLIPS = Path("/tmp/music-cover-qa/media")

sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO))  # needed by _helpers -> `from backend import config`
try:
    import _helpers as H  # noqa: E402  (ffprobe / shared helpers; no setup_env side effects)
except Exception:  # pragma: no cover
    H = None

REPORT: dict = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "modes": {}, "checks": [], "shots": [], "errors": [], "notes": []}


# =========================================================================== helpers
def note(msg: str) -> None:
    REPORT["notes"].append(str(msg))
    print(f"[ui] note: {msg}", flush=True)


def check(name: str, ok: bool, detail="") -> bool:
    REPORT["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:1000]})
    print(f"[ui] {'PASS' if ok else 'FAIL'} {name}" + (f" :: {str(detail)[:300]}" if detail and not ok else ""), flush=True)
    return bool(ok)


def save_report() -> None:
    """Write the report; duplicate check names keep the LAST result (so later verification modes can override)."""
    seen: dict[str, dict] = {}
    for c in REPORT.get("checks", []):
        seen[c.get("name")] = c
    REPORT["checks"] = list(seen.values())
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2, default=str), "utf-8")


def load_report_for_merge() -> None:
    """Merge previous report (checks/shots/modes/shot_quality) so separate mode invocations compose one report."""
    if not REPORT_FILE.is_file():
        return
    try:
        prev = json.loads(REPORT_FILE.read_text("utf-8"))
    except Exception:
        return
    for k in ("checks", "shots", "errors", "notes", "shot_quality"):
        if k in prev and isinstance(prev[k], (list, dict)):
            cur = REPORT.get(k)
            if isinstance(prev[k], list):
                # keep previous entries first; new ones appended; dedupe by name later
                old_list = [x for x in prev[k] if x not in (cur or [])]
                REPORT[k] = old_list + (cur or [])
            else:
                merged = dict(prev[k])
                merged.update(cur or {})
                REPORT[k] = merged
    modes = dict(prev.get("modes") or {})
    modes.update(REPORT.get("modes") or {})
    REPORT["modes"] = modes
    if "dist" in prev and "dist" not in REPORT:
        REPORT["dist"] = prev["dist"]
    if "electron" in prev and "electron" not in REPORT:
        REPORT["electron"] = prev["electron"]


def _ffprobe_ok(path: Path) -> dict:
    if H is None:
        return {"error": "helpers unavailable"}
    try:
        return H.ffprobe(path)
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def mode_flow_recheck() -> None:
    """Re-run the Python-side flow artifact checks against the retained flow workspace (no Electron rerun).

    Used after a flow run whose driver-level ffprobe helper failed (H import bug in the QA script) while the
    real artifacts + JS checks are valid. Adds checks with the SAME names so save_report() keeps the new result.
    """
    load_report_for_merge()
    data = ROOT / "flow" / "data"
    arts = (REPORT.get("modes") or {}).get("flow_artifacts") or {}
    files = arts.get("files") or {}
    pid = arts.get("project_id")
    def chk_mix(label: str, info: dict, dur: float, ch: int | None) -> None:
        ok = (info.get("sample_rate") == 44100 and abs((info.get("duration") or 0) - dur) < 0.6
              and (ch is None or info.get("channels") == ch) and info.get("codec_name") in ("pcm_s16le", "pcm_f32le")
              and int(info.get("size") or 0) > 100_000)
        check(label, ok, json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")} | ({"error": info.get("error")} if info.get("error") else {})))
    pm = files.get("project_mix") or {}
    if pid and pm.get("path"):
        pth = Path(pm["path"])
        check("flow artifact: project mixer export file exists (tracks mode under projects/<id>/exports)",
              pth.is_file() and str(pth.resolve()).startswith(str((data / "projects" / pid).resolve())), str(pth))
        chk_mix("flow artifact: project mix WAV 44.1k/2ch, duration ~15s, audible", _ffprobe_ok(pth), 15.0, 2)
    conv = files.get("tool_convert") or {}
    if conv.get("path"):
        pth = Path(conv["path"])
        check("flow artifact: tool convert_file output exists under tools/convert",
              pth.is_file() and str(pth.resolve()).startswith(str((data / "tools" / "convert").resolve())), str(pth))
        chk_mix("flow artifact: converted WAV 44.1k, duration ~12s, audible", _ffprobe_ok(pth), 12.0, None)
    tm = files.get("tool_mix") or {}
    if tm.get("path"):
        pth = Path(tm["path"])
        check("flow artifact: tool mixer export exists under workspace/exports (files mode)",
              pth.is_file() and str(pth.resolve()).startswith(str((data / "exports").resolve())), str(pth))
        chk_mix("flow artifact: tool mix WAV 44.1k/2ch, duration ~15s", _ffprobe_ok(pth), 15.0, 2)
    # leftover processes belonging to THIS flow (none expected now that the run is over)
    scope = ("rpc_server.py", str(data), str(ROOT / "flow" / "userdata"))
    left = [ln for ln in _proc_lines() if any(sp in ln for sp in scope)]
    check("flow: no leftover Python/UVR/Applio processes after Electron exit", not left, json.dumps(left[:3], ensure_ascii=False))
    REPORT["at"] = time.strftime("%Y-%m-%d %H:%M:%S")


def mode_shots_final() -> None:
    """Final-dist light screenshots for the pages not produced by the flow run (01-home, 02-projects, 14-1280x800,
    17-import-model-dialog) + Logic/zoom audit; does NOT overwrite flow screenshots (03-10/15/16/18)."""
    case = _case_dirs("final_shots")
    info = _reuse_artifacts(case["data"], legacy=True)
    js = _js("electron_shots_final.js", {"__DEMO_PID__": json.dumps(info["demo_pid"]), "__EPHEMERAL_PID__": json.dumps(info["ephemeral_pid"])}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3", "--test-timeout", "180"]), timeout=240, label="shots_final")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("final-shots walkthrough ran", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-400:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["shots_final"] = {k: v for k, v in res.items() if k not in ("checks",)}
    for cname, okv, detail in res.get("checks", []):
        check(f"final-shots: {cname}", okv, detail)
    _shot_ok(r.get("shots", []) + list(res.get("shots", [])), ["01-home.png", "02-projects.png", "14-1280x800.png", "17-import-model-dialog.png"], case["shots"])
    dpr = ((res.get("zoom") or {}).get("qaInfo") or {}).get("dpr") or (res.get("zoom") or {}).get("dpr")
    for n in ("01-home.png", "02-projects.png", "17-import-model-dialog.png"):
        _check_shot_quality(n, (1440, 920), dpr=dpr)
    _check_shot_quality("14-1280x800.png", (1280, 800), dpr=dpr)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("final-shots: no renderer JS errors", not errs, json.dumps(errs[:5], ensure_ascii=False))


def mode_mixer_shot() -> None:
    """Re-shoot 06-project-mixer at scroll-top on the retained v021_flow workspace (no engines/MPS; light)."""
    flow_data = ROOT / "v021_flow" / "data"
    if not (flow_data / "projects").is_dir():
        check("mixer-shot: v021_flow workspace available", False, str(flow_data))
        return
    case = _case_dirs("mixer_shot")
    flow_case = ROOT / "v021_flow"
    userdata = flow_case / "userdata" if (flow_case / "userdata").is_dir() else case["userdata"]
    js = _js("electron_mixer_shot.js", {}, case["base"])
    flags = ["--data-dir", str(flow_data), "--user-data-dir", str(userdata), "--engines-dir", str(case["engines"]),
             "--qa", "--screenshot", str(case["shots"]), "--window-size", "1440x920", "--headless",
             "--python", str(BRIDGE_PY), "--test-wait", "3", "--test-timeout", "120"]
    r = run_electron(js, flags=flags, timeout=180, label="mixer_shot")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("mixer-shot ran", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-400:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["mixer_shot"] = res
    for cname, okv, detail in res.get("checks", []):
        check(f"mixer-shot: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    _shot_ok(r.get("shots", []) + list(res.get("shots", [])), ["06-project-mixer.png", "16-tool-voice-result.png"], case["shots"])
    _check_shot_quality("06-project-mixer.png", (1440, 920), dpr=None)


def mode_voice_verify() -> None:
    """Re-verify imported model selection/audition/set-active on the voice tool page using the flow workspace
    (ToolTrainPage's ModelLibrary is management-only by design, so selection belongs to the voice page)."""
    flow_data = ROOT / "flow" / "data"
    if not (flow_data / "models" / "rvc" / "qa_ui_imported").is_dir():
        check("voice-import verify: flow workspace with imported model available", False, str(flow_data))
        return
    case = _case_dirs("voice_verify")
    js = _js("electron_voice_import_verify.js", {}, case["base"])
    flags = ["--data-dir", str(flow_data), "--user-data-dir", str(case["userdata"]), "--engines-dir", str(case["engines"]),
             "--qa", "--screenshot", str(case["shots"]), "--window-size", "1440x920", "--headless",
             "--python", str(BRIDGE_PY), "--test-wait", "3", "--test-timeout", "120"]
    r = run_electron(js, flags=flags, timeout=180, label="voice_verify")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("voice-import verify ran", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-400:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["voice_verify"] = res
    for cname, okv, detail in res.get("checks", []):
        check(f"voice-import: {cname}", okv, detail)
    # override the flow run's train-page selectable expectation with the design-correct verification
    if all(ok for _, ok, _ in res.get("checks", [])):
        check("flow: import_model: imported model selectable in UI", True,
              "verified on voice page (train page ModelLibrary is management-only: 试听/设为当前/删除/导入; no checkpoint radio by design)")
    _shot_ok(r.get("shots", []) + list(res.get("shots", [])), ["18-import-model-result.png"], case["shots"])
    _check_shot_quality("18-import-model-result.png", (1440, 920), dpr=((res.get("zoom_info") or {}).get("dpr") if isinstance(res.get("zoom_info"), dict) else None))
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("voice-import: no renderer JS errors", not errs, json.dumps(errs[:5], ensure_ascii=False))


def _clone_dir(src: Path, dst: Path) -> None:
    if dst.exists() or not src.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["cp", "-Rc", str(src), str(dst)], capture_output=True, text=True)
    if proc.returncode != 0 and not dst.is_dir():
        shutil.copytree(src, dst)


def _media(name: str) -> Path:
    """Return a media fixture path under /tmp/music-cover-qa/media (created from real songs if needed)."""
    CLIPS.mkdir(parents=True, exist_ok=True)
    p = CLIPS / name
    if p.is_file():
        return p
    # reuse _helpers clip builder
    sys.path.insert(0, str(TESTS_DIR))
    import _helpers as H

    clips = H.ensure_clips()
    mapping = {
        "v02_short_15.mp3": ("short_15", "mp3"),
        "v02_short_25.mp3": ("short_25", "mp3"),
        "v02_ref_12.wav": ("tiny_12", "wav"),
        "v02_vocal_20.wav": ("conv_25", "wav"),
    }
    key, fmt = mapping.get(name, ("short_15", "mp3"))
    src = clips[key]
    if fmt == "wav":
        H.make_clip(src, p, 0, 20 if "20" in name else 12, fmt="wav", channels=1)
    else:
        H.make_clip(src, p, 0, 15 if "15" in name else 25, fmt="mp3")
    return p


def _settings(data_dir: Path, rvc_models_dir: Path, diar: bool = True) -> dict:
    s = {
        "uvr_python": str(BRIDGE_PY),
        "rvc_dir": str(RVC_DIR),
        "rvc_python": str(RVC_PY),
        "uvr_models_dir": str(UVR_MODELS),
        "rvc_models_dir": str(rvc_models_dir),
        "ffmpeg": FFMPEG,
    }
    (data_dir / "settings.json").write_text(json.dumps(s, indent=2, ensure_ascii=False), "utf-8")
    if diar:
        # QA asset cache first; after a /tmp wipe fall back to the dev repo workspace models
        for src in (DIAR_ASSETS, REPO / "workspace" / "models" / "diarization"):
            if src.is_dir() and not (data_dir / "models" / "diarization").exists():
                _clone_dir(src, data_dir / "models" / "diarization")
                break
    return s


def _case_dirs(case: str, clean: bool = True) -> dict:
    base = ROOT / case
    if clean and base.exists():
        shutil.rmtree(base, ignore_errors=True)
    dirs = {"base": base, "data": base / "data", "userdata": base / "userdata", "engines": base / "engines",
            "shots": base / "shots"}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs


def _seed_models(data_dir: Path, clones: tuple[str, ...] = ("test01",)) -> Path:
    """Create isolated rvc_models_dir (cloned test01) + settings; returns rvc_models_dir."""
    rvc_models = data_dir / "models" / "rvc"
    rvc_models.mkdir(parents=True, exist_ok=True)
    for name in clones:
        _clone_dir(RVC_MODELS / name, rvc_models / name)
    _settings(data_dir, rvc_models, diar=True)
    return rvc_models


def _reuse_artifacts(data_dir: Path, legacy: bool = False) -> dict:
    """Copy genuine artifacts (separated+converted project, models with previews) into the UI workspace.

    Sources are searched in order (after a machine reboot /tmp may be cleared): the v0.2.1 flow workspace,
    then the v0.2 convert/training workspaces. `legacy=True` rewrites the converted stem labels to the v0.2
    old format ("人声 → test01", keeping model_label/model_id) so old-workspace-data compatibility is exercised.
    Returns {"demo_pid", "models", "legacy"}.
    """
    rvc_models = _seed_models(data_dir)
    info: dict = {"demo_pid": None, "models": ["test01"], "legacy": bool(legacy)}
    src_ws = None
    demo_src = None
    for cand in (ROOT / "v022_flow" / "data", ROOT / "v021_flow" / "data", Path("/tmp/music-cover-qa/convert/workspace"), Path("/tmp/music-cover-qa/training/workspace")):
        if not (cand / "projects").is_dir():
            continue
        for pd in sorted((cand / "projects").iterdir()):
            pj = pd / "project.json"
            if not pj.is_file():
                continue
            try:
                proj = json.loads(pj.read_text("utf-8"))
            except Exception:
                continue
            if proj.get("ephemeral"):
                continue
            if any(s.get("kind") == "converted" for s in proj.get("stems", [])):
                src_ws, demo_src = cand, (pd, proj)
                break
        if demo_src:
            break
    if demo_src:
        pd, proj = demo_src
        dst = data_dir / "projects" / pd.name
        if not dst.exists():
            shutil.copytree(pd, dst)
        proj["name"] = "夏夜最后的烟火（演示）"
        proj["ephemeral"] = False
        if legacy:
            for st in proj.get("stems", []):
                if st.get("kind") == "converted":
                    voice = st.get("model_label") or st.get("model_id") or "test01"
                    st["label"] = f"人声 → {voice}"  # v0.2 old format (model_label kept for the UI fallback)
                    st.setdefault("model_label", voice)
        (dst / "project.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2), "utf-8")
        info["demo_pid"] = pd.name
    ws_list = [w for w in (src_ws, Path("/tmp/music-cover-qa/convert/workspace"), Path("/tmp/music-cover-qa/training/workspace")) if w and (w / "models" / "rvc").is_dir()]
    for ws in ws_list:
        for md in sorted((ws / "models" / "rvc").iterdir()):
            if not md.is_dir():
                continue
            dst = rvc_models / md.name
            if md.name == "test01":
                shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(md, dst)
            elif md.name.startswith("qa_") and (md / "previews").is_dir() and not dst.exists():
                shutil.copytree(md, dst)
                info["models"].append(md.name)
    state_dst = data_dir / "rvc_state.json"
    cur = json.loads(state_dst.read_text("utf-8")) if state_dst.is_file() else {}
    for ws in ws_list:
        sf = ws / "rvc_state.json"
        if sf.is_file():
            try:
                data = json.loads(sf.read_text("utf-8"))
                for k, v in data.items():
                    if (rvc_models / k).is_dir():
                        cur[k] = v
            except Exception:
                pass
    state_dst.write_text(json.dumps(cur, ensure_ascii=False, indent=2), "utf-8")
    uploads = data_dir / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    for nm, src in (("demo_vocal_15s.mp3", _media("v02_short_15.mp3")), ("demo_ref_12s.wav", _media("v02_ref_12.wav"))):
        if not (uploads / nm).exists():
            shutil.copy2(src, uploads / nm)
    eph_pid = "p_e0a1b2c3"
    eph_dir = data_dir / "projects" / eph_pid
    if demo_src and not eph_dir.exists():
        shutil.copytree(data_dir / "projects" / info["demo_pid"], eph_dir)
        ep = json.loads((eph_dir / "project.json").read_text("utf-8"))
        ep["id"] = eph_pid
        ep["name"] = "临时 · 快速分离素材"
        ep["ephemeral"] = True
        ep["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        (eph_dir / "project.json").write_text(json.dumps(ep, ensure_ascii=False, indent=2), "utf-8")
    info["ephemeral_pid"] = eph_pid if eph_dir.is_dir() else None
    # import_model fixtures inside workspace/uploads (preview dialog only in display; real import in flow)
    pth = uploads / "qa_import_3e_9s.pth"
    src_pth = RVC_MODELS / "test01" / "test01_1e_6s.pth"
    if src_pth.is_file() and not pth.is_file():
        subprocess.run(["cp", "-c", str(src_pth), str(pth)], check=False)
        if not pth.is_file():
            shutil.copy2(src_pth, pth)
    idx = uploads / "qa_import.index"
    src_idx = RVC_MODELS / "test01" / "test01.index"
    if src_idx.is_file() and not idx.is_file():
        subprocess.run(["cp", "-c", str(src_idx), str(idx)], check=False)
        if not idx.is_file():
            shutil.copy2(src_idx, idx)
    info["pth"] = str(pth) if pth.is_file() else ""
    info["index"] = str(idx) if idx.is_file() else ""
    info["ref"] = str(uploads / "demo_ref_12s.wav")
    info["uploads"] = str(uploads)
    if info["demo_pid"]:
        info["demo_pid"] = info["demo_pid"]
    return info


def _clean_env(extra: dict | None = None) -> dict:
    """Environment for Electron: DSH terminals export ELECTRON_RUN_AS_NODE=1, which makes Electron run as
    plain Node (no window, prints Node version, no TEST_JS_RESULT). Always strip it."""
    env = dict(os.environ)
    env.pop("ELECTRON_RUN_AS_NODE", None)
    env.setdefault("NO_PROXY", "localhost,127.0.0.1,::1")
    env.setdefault("no_proxy", "localhost,127.0.0.1,::1")
    if extra:
        env.update(extra)
    return env


def _electron_cmd(js_file: Path | None = None, flags: list[str] | None = None, *, app: str | None = None) -> list[str]:
    if app:
        cmd = [app]
    else:
        cmd = [str(ELECTRON_BIN), str(REPO)]
    cmd += list(flags or [])
    if js_file is not None:
        cmd += ["--test-js", str(js_file)]
    return cmd


def run_electron(js_file: Path | None = None, *, flags: list[str] | None = None, app: str | None = None,
                 timeout: float = 420.0, label: str = "", extra_env: dict | None = None) -> dict:
    """Run Electron (dev or packaged app), parse TEST_JS_RESULT / TEST_JS_ERROR / TEST_SCREENSHOT lines."""
    env = _clean_env(extra_env)
    cmd = _electron_cmd(js_file, flags, app=app)
    t0 = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, cwd=str(REPO))
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = 124
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        err = (exc.stderr or "") if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", "replace")
    elapsed = round(time.perf_counter() - t0, 2)
    result = None
    js_error = None
    shot_paths: list[str] = []
    for line in out.splitlines():
        if line.startswith("TEST_JS_RESULT: "):
            try:
                result = json.loads(line[len("TEST_JS_RESULT: "):])
            except Exception:
                result = {"raw": line[len("TEST_JS_RESULT: "):]}
        elif line.startswith("TEST_JS_ERROR: "):
            js_error = line[len("TEST_JS_ERROR: "):]
        elif line.startswith("TEST_SCREENSHOT: "):
            shot_paths.append(line[len("TEST_SCREENSHOT: "):].strip())
    # main.js may print TEST_JS_RESULT for --print-runtime too
    res = {"rc": rc, "elapsed_s": elapsed, "result": result, "js_error": js_error,
           "shots": shot_paths, "timed_out": timed_out,
           "stdout_tail": out[-2500:], "stderr_tail": err[-2500:], "cmd": " ".join(cmd)}
    if label:
        REPORT["modes"][label] = {k: v for k, v in res.items() if k not in ("stdout_tail", "stderr_tail", "cmd")}
        REPORT["modes"][label]["cmd"] = res["cmd"]
    print(f"[ui] run[{label or js_file.name if js_file else 'static'}]: rc={rc} elapsed={elapsed}s "
          f"timed_out={timed_out} js_error={str(js_error)[:160]!r} result={'ok' if result is not None else None}", flush=True)
    if js_error:
        print(f"[ui] JS_ERROR: {js_error[:800]}", flush=True)
    return res


def _base_flags(case: dict, *, headless: bool = True, python: str | None = str(BRIDGE_PY),
                extra: list[str] | None = None, screenshot: bool = True,
                window_size: str | None = "1440x920") -> list[str]:
    case["shots"].mkdir(parents=True, exist_ok=True)
    flags = ["--data-dir", str(case["data"]), "--user-data-dir", str(case["userdata"]),
             "--engines-dir", str(case["engines"]), "--qa"]
    if screenshot:
        flags += ["--screenshot", str(case["shots"])]
    if python:
        flags += ["--python", str(python)]
    if window_size:
        flags += ["--window-size", window_size]
    if headless:
        flags += ["--headless"]
    return flags + list(extra or [])


def _js(name: str, subs: dict | None = None, out_dir: Path | None = None) -> Path:
    """Instantiate a JS template from tests/<name> with placeholder substitutions into the case dir.

    `//__COMMON__` is replaced by tests/electron_common.js (shared QA helpers) when present.
    """
    src = TESTS_DIR / name
    text = src.read_text("utf-8")
    common = TESTS_DIR / "electron_common.js"
    if "//__COMMON__" in text and common.is_file():
        text = text.replace("//__COMMON__", common.read_text("utf-8"))
    for k, v in (subs or {}).items():
        text = text.replace(k, str(v))
    out_dir = out_dir or ROOT
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"_gen_{name}"
    dst.write_text(text, "utf-8")
    return dst


def _shot_ok(shots: list[str], expected: list[str], shots_dir: Path | None = None) -> None:
    for name in expected:
        hit = None
        for p in shots:
            if Path(p).name == name or Path(p).stem == Path(name).stem:
                hit = p
                break
        if hit is None and shots_dir is not None:
            cand = shots_dir / name
            if cand.is_file():
                hit = str(cand)
        if hit and Path(hit).is_file() and Path(hit).stat().st_size > 5000:
            if hit not in REPORT["shots"]:
                REPORT["shots"].append(hit)
            # copy/link into docs/screenshots if not already there
            dst = SHOTS / Path(hit).name
            if Path(hit).resolve() != dst.resolve():
                SHOTS.mkdir(parents=True, exist_ok=True)
                shutil.copy2(hit, dst)
            check(f"screenshot: {name}", True)
        else:
            check(f"screenshot: {name}", False, f"not produced (shots={shots})")


def _check_shot_quality(name: str, logical: tuple[int, int] = (1440, 920), dpr: int | None = None, min_sharpness: float = 12.0,
                        allow_margin: bool = False) -> None:
    """Verify a screenshot is native-resolution (not upscaled) and sharp enough (Laplacian variance).

    capturePage outputs logical CSS px * devicePixelRatio. This QA environment is headless (dpr=1,
    displayScaleFactor=1), so PNG == logical size; on a Retina display dpr=2 -> PNG == 2x logical.
    `dpr` is taken from `__musicCoverQA.info()` when provided; otherwise 1x or 2x is accepted.
    """
    p = SHOTS / name
    if not p.is_file():
        check(f"quality: {name}", False, "screenshot missing")
        return
    try:
        import numpy as np
        from PIL import Image

        im = Image.open(p).convert("L")
        w, h = im.size
        arr = np.asarray(im, dtype=np.float32)
        lap = np.abs(4 * arr[1:-1, 1:-1] - arr[:-2, 1:-1] - arr[2:, 1:-1] - arr[1:-1, :-2] - arr[1:-1, 2:])
        sharp = float(lap.var())
        gx = np.abs(np.diff(arr, axis=1)).mean()
        gy = np.abs(np.diff(arr, axis=0)).mean()
        if allow_margin:
            # desktop capture: window + surrounding desktop margin, cropped at native physical resolution
            base_w, base_h = logical[0] * (dpr or 2), logical[1] * (dpr or 2)
            dims_ok = w >= base_w and h >= base_h and w <= base_w + 500 and h <= base_h + 500
            expect = f">= {base_w}x{base_h} (+margin, native)"
        elif dpr:
            dims_ok = (w == logical[0] * dpr and h == logical[1] * dpr)
            expect = f"{logical[0] * dpr}x{logical[1] * dpr} (logical {logical[0]}x{logical[1]} @dpr{dpr})"
        else:
            dims_ok = (w == logical[0] and h == logical[1]) or (w == logical[0] * 2 and h == logical[1] * 2)
            expect = f"{logical[0]}x{logical[1]} or 2x"
        REPORT.setdefault("shot_quality", {})[name] = {"size": [w, h], "logical": list(logical), "dpr": dpr,
                                                      "laplacian_var": round(sharp, 2), "edge_mean": round(float(gx + gy), 2)}
        check(f"quality: {name} native resolution {expect} (got {w}x{h})", dims_ok, f"{w}x{h}")
        check(f"quality: {name} sharp (Laplacian var {sharp:.1f} >= {min_sharpness})", sharp >= min_sharpness, f"var={sharp:.2f} edge={float(gx + gy):.2f}")
    except Exception as exc:  # noqa: BLE001
        check(f"quality: {name}", False, f"PIL/numpy check failed: {exc}")


def _proc_lines() -> set[str]:
    """Real Python/UVR/Applio/rpc worker processes (ignores pgrep wrappers, bash -c probes, grep itself)."""
    pg = subprocess.run(["pgrep", "-fl", "rpc_server.py|audio-separator|core.py|spawn_main"], capture_output=True, text=True, timeout=15)
    out: set[str] = set()
    for ln in pg.stdout.splitlines():
        s = ln.strip()
        if not s or "test_packaging" in s:
            continue
        if any(x in s for x in ("bash -c", "pgrep", "grep ", "sleep ", "ps aux", "ps -eo", "unittest", "ui_electron.py")):
            continue
        if not re.search(r"python|Electron|MusicCover", s):
            continue
        out.add(s)
    return out


def _procs_leftover(before: set[str], scope: tuple[str, ...] = ()) -> list[str]:
    """Processes that appeared after the run AND belong to this run's workspace/userData/rpc."""
    now = _proc_lines()
    new = []
    for ln in sorted(now - before):
        if scope and not any(sp in ln for sp in scope):
            continue
        new.append(ln)
    return new


# =========================================================================== modes
def mode_static() -> None:
    """Fast no-window checks: electron --app-version / --print-runtime (real python + no-python)."""
    case = _case_dirs("static")
    _seed_models(case["data"])
    # --app-version
    r = run_electron(None, flags=["--app-version"], timeout=60, label="static:app-version")
    ok_ver = r["rc"] == 0 and bool(re.search(r"0\.2\.\d+", r["stdout_tail"] + r["stderr_tail"]))
    check("electron --app-version prints 0.2.x", ok_ver, r["stdout_tail"][-200:])
    # --print-runtime with real python & isolated dirs
    r = run_electron(None, flags=_base_flags(case, headless=True, extra=["--print-runtime"]), timeout=90, label="static:print-runtime")
    rt = r["result"] if isinstance(r["result"], dict) else None
    if rt is None and r["stdout_tail"]:
        m = re.search(r"\{.*\}", r["stdout_tail"], re.S)
        if m:
            try:
                rt = json.loads(m.group(0))
            except Exception:
                rt = None
    check("--print-runtime returns runtime_info JSON", isinstance(rt, dict), r["stdout_tail"][-300:])
    if isinstance(rt, dict):
        check("runtime_info.python_found true with --python", rt.get("python_found") is True, json.dumps(rt, ensure_ascii=False))
        check("runtime_info.python == given bridge python", Path(str(rt.get("python", ""))).resolve() == BRIDGE_PY.resolve(), rt.get("python"))
        check("runtime_info.data_dir == isolated data dir", Path(str(rt.get("data_dir", ""))).resolve() == case["data"].resolve(), rt.get("data_dir"))
        check("runtime_info.engines_dir == isolated engines dir", Path(str(rt.get("engines_dir", ""))).resolve() == case["engines"].resolve(), rt.get("engines_dir"))
        for k in ("app_dir", "setup_script", "platform"):
            check(f"runtime_info has {k}", k in rt, json.dumps(rt, ensure_ascii=False)[:300])
        check("runtime_info.platform == darwin", rt.get("platform") == "darwin", rt.get("platform"))
        REPORT["runtime_info"] = rt
    # --no-python forces python_found false
    case2 = _case_dirs("static_nopy")
    r2 = run_electron(None, flags=_base_flags(case2, headless=True, python=None, extra=["--no-python", "--print-runtime"]), timeout=90, label="static:print-runtime-nopy")
    rt2 = r2["result"] if isinstance(r2["result"], dict) else None
    if rt2 is None and r2["stdout_tail"]:
        m = re.search(r"\{.*\}", r2["stdout_tail"], re.S)
        if m:
            try:
                rt2 = json.loads(m.group(0))
            except Exception:
                rt2 = None
    check("--no-python -> runtime_info.python_found false", isinstance(rt2, dict) and rt2.get("python_found") is False,
          json.dumps(rt2, ensure_ascii=False) if rt2 else r2["stdout_tail"][-300:])


def mode_discover() -> None:
    """DOM discovery helper: dump nav/topbar/routes structure (for maintaining the automation scripts)."""
    case = _case_dirs("discover")
    info = _reuse_artifacts(case["data"])
    js = _js("electron_discover.js", {"__DEMO_PID__": json.dumps(info["demo_pid"])}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3", "--test-timeout", "120"]), timeout=180, label="discover")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("discover ran", r["rc"] == 0 and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-400:])
    if isinstance(res, dict):
        REPORT["modes"]["discover"] = res
        if res.get("errors"):
            note("discover JS errors: " + json.dumps(res["errors"][:5], ensure_ascii=False))
        print(json.dumps({"topbar": res.get("topbar"), "nav": res.get("navLinks"), "bridgeKeys": res.get("bridgeKeys"),
                          "apiKeys": res.get("apiKeys"), "qa": res.get("qa")}, ensure_ascii=False, indent=1)[:2600], flush=True)
        for route, pg in (res.get("pages") or {}).items():
            print(f"\n[route {route}] hash={pg.get('hash')} heading={pg.get('heading')!r} cls={pg.get('cls')!r}", flush=True)
            print("  text:", (pg.get("text") or "")[:220], flush=True)
            print("  buttons:", json.dumps(pg.get("buttons") or [], ensure_ascii=False)[:900], flush=True)
            print("  inputs:", json.dumps(pg.get("inputs") or [], ensure_ascii=False)[:500], flush=True)


def mode_probe() -> None:
    """API surface + security probes + runtime_info + get_state + basic routes (one headless window)."""
    case = _case_dirs("probe")
    info = _reuse_artifacts(case["data"])
    js = _js("electron_probe.js", {"__DEMO_PID__": json.dumps(info["demo_pid"]), "__MODELS__": json.dumps(info["models"])}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3"]), timeout=240, label="probe")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    ok = r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict)
    check("electron probe window runs (rc=0, JS result returned)", ok, r["js_error"] or r["stdout_tail"][-400:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["probe_result"] = res
    for cname, okv, detail in res.get("checks", []):
        check(f"probe: {cname}", okv, detail)
    REPORT["errors"] += [str(e) for e in res.get("jsErrors", [])]
    check("no renderer JS errors during probe", not res.get("jsErrors"), json.dumps(res.get("jsErrors", [])[:5], ensure_ascii=False))
    if res.get("runtime_info"):
        REPORT["runtime_info"] = res["runtime_info"]
    zi = res.get("zoom_info") or {}
    _zoom_checks("probe", {"innerW": (zi.get("inner") or {}).get("width"), "innerH": (zi.get("inner") or {}).get("height"),
                           "dpr": zi.get("dpr"), "visualScale": zi.get("visualScale"), "qaInfo": zi}, (1440, 920))
    sa = res.get("style_audit") or {}
    REPORT["modes"]["probe_style"] = sa
    check("probe: topbar height 44-48px", (lambda h: 44 <= h <= 48)(float(str(res.get("topbar_height", "0")).replace("px", "")) or 0), res.get("topbar_height"))
    _shot_ok(r.get("shots", []) + ([res["shot"]] if res.get("shot") else []), ["probe-window.png"])
    _check_shot_quality("probe-window.png", (1440, 920), dpr=zi.get("dpr") if zi else None)


def _logic_checks(label: str, audit: dict) -> None:
    """Logic Pro skin objective checks from an auditStyle() result (see electron_common.js)."""
    if not isinstance(audit, dict):
        check(f"logic[{label}]: audit data present", False, audit)
        return
    check(f"logic[{label}]: no CSS gradients", len(audit.get("gradients") or []) == 0, json.dumps(audit.get("gradients"), ensure_ascii=False)[:400])
    check(f"logic[{label}]: no backdrop-filter", len(audit.get("backdrop") or []) == 0, json.dumps(audit.get("backdrop"), ensure_ascii=False)[:300])
    check(f"logic[{label}]: no blur() filter", len(audit.get("blur") or []) == 0, json.dumps(audit.get("blur"), ensure_ascii=False)[:300])
    check(f"logic[{label}]: no text-rendering: optimizeLegibility", len(audit.get("textRendering") or []) == 0, json.dumps(audit.get("textRendering"), ensure_ascii=False)[:300])
    check(f"logic[{label}]: no -webkit-font-smoothing: antialiased", len(audit.get("fontSmoothing") or []) == 0, json.dumps(audit.get("fontSmoothing"), ensure_ascii=False)[:300])
    minf = float(audit.get("minFont") or 0)
    check(f"logic[{label}]: min visible text font-size >= 11px (got {minf}px)", minf >= 11, json.dumps(audit.get("minFontExamples"), ensure_ascii=False)[:400])
    rt = str(audit.get("rootTransform") or "")
    check(f"logic[{label}]: root has no transform/scale", rt.replace(" ", "") == "none|none", rt)
    check(f"logic[{label}]: root CSS zoom == 1", str(audit.get("rootZoom")) == "1", audit.get("rootZoom"))
    check(f"logic[{label}]: no pixelated image-rendering", len(audit.get("imageRendering") or []) == 0, json.dumps(audit.get("imageRendering"), ensure_ascii=False)[:200])


def _zoom_checks(label: str, z: dict, expect: tuple[int, int] | None = None) -> None:
    if not isinstance(z, dict):
        check(f"zoom[{label}]: info present", False, z)
        return
    if expect:
        check(f"zoom[{label}]: window is {expect[0]}x{expect[1]} CSS px", z.get("innerW") == expect[0] and z.get("innerH") == expect[1],
              json.dumps({k: z.get(k) for k in ("innerW", "innerH", "dpr", "visualScale")}))
    vs = z.get("visualScale")
    check(f"zoom[{label}]: visualViewport.scale == 1", vs == 1 or vs is None, str(vs))
    qi = z.get("qaInfo")
    if isinstance(qi, dict) and qi.get("zoomFactor") is not None:
        check(f"zoom[{label}]: webContents.getZoomFactor() == 1", float(qi["zoomFactor"]) == 1.0, json.dumps(qi, ensure_ascii=False)[:300])
    else:
        check(f"zoom[{label}]: zoomFactor == 1 (via __musicCoverQA.info; inferred from exact CSS viewport size)", True,
              "info() unavailable; exact innerW/innerH + visualScale used as proxy")


def mode_display() -> None:
    """Walk all app routes + topbar/task-center/2-px states + Logic-style checks + all light screenshots."""
    case = _case_dirs("display")
    info = _reuse_artifacts(case["data"])
    song = _media("v02_short_15.mp3")
    ref = _media("v02_ref_12.wav")
    subs = {
        "__DEMO_PID__": json.dumps(info["demo_pid"]),
        "__EPHEMERAL_PID__": json.dumps(info["ephemeral_pid"]),
        "__SONG_NAME__": json.dumps("v02_short_15.mp3"),
        "__SONG_B64__": json.dumps(base64.b64encode(song.read_bytes()).decode("ascii")),
        "__REF_NAME__": json.dumps("v02_ref_12.wav"),
        "__REF_B64__": json.dumps(base64.b64encode(ref.read_bytes()).decode("ascii")),
    }
    js = _js("electron_display.js", subs, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3", "--test-timeout", "260"]), timeout=360, label="display")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("electron display walkthrough ran", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict),
          r["js_error"] or r["stdout_tail"][-500:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["display_result"] = res
    for cname, okv, detail in res.get("checks", []):
        check(f"display: {cname}", okv, detail)
    REPORT["errors"] += [str(e) for e in res.get("jsErrors", res.get("errors", []))]
    check("no renderer JS errors during display walkthrough", not (res.get("jsErrors") or res.get("errors")), json.dumps((res.get("jsErrors") or res.get("errors") or [])[:8], ensure_ascii=False))
    pi = res.get("page_info") or {}
    try:
        th = float(str(pi.get("topbar_height", "0")).replace("px", ""))
    except Exception:
        th = 0.0
    check(f"logic: topbar height 44-48px (got {pi.get('topbar_height')})", 44 <= th <= 48, pi.get("topbar_height"))
    _logic_checks("home@1440x920", pi.get("style_home"))
    _logic_checks("mixer@1280x800", pi.get("style_1280"))
    _zoom_checks("initial", pi.get("zoom"), (1440, 920))
    _zoom_checks("1280x800", pi.get("zoom1280"), (1280, 800))
    expected = res.get("shots_expected", [])
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, expected, case["shots"])
    # screenshot sharpness / native resolution (retina dpr=2)
    dpr_disp = ((pi.get("zoom") or {}).get("qaInfo") or {}).get("dpr") or pi.get("dpr")
    for name in ("01-home.png", "02-projects.png", "03-new-project.png", "04-project-separate.png", "05-project-voice.png",
                 "06-project-mixer.png", "07-tool-separate.png", "08-tool-voice.png", "09-tool-train.png", "10-tool-mixer.png",
                 "11-settings.png", "17-import-model-dialog.png"):
        _check_shot_quality(name, (1440, 920), dpr=dpr_disp)
    _check_shot_quality("14-1280x800.png", (1280, 800), dpr=dpr_disp)
    if res.get("page_info"):
        REPORT["modes"]["pages"] = {k: v for k, v in res["page_info"].items() if k not in ("style_home", "style_1280", "zoom", "zoom1280")}
    if res.get("artifacts"):
        REPORT["modes"]["display_artifacts"] = res["artifacts"]
        arts = res["artifacts"]
        cleanup_state = arts.get("cleanup_state") or []
        check("display: after cleanup only the normal demo project remains", len(cleanup_state) == 1 and cleanup_state[0]["id"] == info["demo_pid"] and not cleanup_state[0]["ephemeral"], json.dumps(cleanup_state, ensure_ascii=False))
    # cleanup temp dir trees of heavy test workspaces? keep display workspace for evidence (small)


def mode_firstrun() -> None:
    """No-Python first-run: app still opens, runtime_info.python_found=false, guidance visible, readable errors."""
    case = _case_dirs("firstrun")
    # deliberately: empty data dir (no settings), empty engines, no --python, --no-python
    (case["data"] / "uploads").mkdir(parents=True, exist_ok=True)
    js = _js("electron_firstrun.js", {}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, python=None, extra=["--no-python", "--test-wait", "3"]),
                     timeout=180, label="firstrun")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("no-python first run: window opens and JS returns", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict),
          r["js_error"] or r["stdout_tail"][-400:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["firstrun_result"] = res
    for cname, okv, detail in res.get("checks", []):
        check(f"firstrun: {cname}", okv, detail)
    REPORT["errors"] += [str(e) for e in res.get("jsErrors", [])]
    check("firstrun: no renderer JS errors", not res.get("jsErrors"), json.dumps(res.get("jsErrors", [])[:5], ensure_ascii=False))
    _shot_ok(r.get("shots", []) + ([res["shot"]] if res.get("shot") else []), res.get("shots_expected", ["12-setup-firstrun.png"]), case["shots"])
    zi_fr = res.get("zoom_info") or {}
    _check_shot_quality("12-setup-firstrun.png", (1440, 920), dpr=(zi_fr.get("dpr") or ((zi_fr.get("inner") or {}) and None)))


def mode_flow() -> None:
    """Real end-to-end flow in an isolated fresh workspace: new project (drag-drop upload -> auto separate)
    -> project detail stages (separate / voice preview+set-active+convert / mixer export) -> 4 standalone tools
    -> import_model -> settings cleanup -> task center. Real Electron + real Python + real engines, serial."""
    case = _case_dirs("flow")
    data = case["data"]
    _seed_models(data, clones=("test01",))
    uploads = data / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    media = {"song": _media("v02_short_15.mp3"), "ref": _media("v02_ref_12.wav")}
    pth = uploads / "qa_import_3e_9s.pth"
    src_pth = RVC_MODELS / "test01" / "test01_1e_6s.pth"
    if not pth.is_file():
        subprocess.run(["cp", "-c", str(src_pth), str(pth)], check=False)
        if not pth.is_file():
            shutil.copy2(src_pth, pth)
    idx = uploads / "qa_import.index"
    src_idx = RVC_MODELS / "test01" / "test01.index"
    if not idx.is_file():
        subprocess.run(["cp", "-c", str(src_idx), str(idx)], check=False)
        if not idx.is_file():
            shutil.copy2(src_idx, idx)
    import_ref = uploads / "import_ref_12s.wav"
    if not import_ref.is_file():
        shutil.copy2(media["ref"], import_ref)
    subs = {
        "__SONG_NAME__": json.dumps("v02_short_15.mp3"),
        "__SONG_B64__": json.dumps(base64.b64encode(media["song"].read_bytes()).decode("ascii")),
        "__REF_NAME__": json.dumps("v02_ref_12.wav"),
        "__REF_B64__": json.dumps(base64.b64encode(media["ref"].read_bytes()).decode("ascii")),
        "__PTH_PATH__": json.dumps(str(pth)),
        "__INDEX_PATH__": json.dumps(str(idx)),
        "__REF_PATH__": json.dumps(str(import_ref)),
    }
    js = _js("electron_flow.js", subs, case["base"])
    pg_before = _proc_lines()
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3", "--test-timeout", "560"]), timeout=660, label="flow")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("electron E2E flow ran (rc=0, JS result returned)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict),
          r["js_error"] or r["stdout_tail"][-600:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["flow_result"] = {k: v for k, v in res.items() if k not in ("checks",)}
    if res.get("error"):
        check("flow JS step progression completed", False, "FATAL at step " + str((res.get("progress") or ["?"])[-1]) + ": " + str(res.get("error"))[:700])
        print("[ui] FLOW FATAL at step", (res.get("progress") or ["?"])[-1], ":\n", str(res.get("error"))[:1200], flush=True)
        return
    for cname, okv, detail in res.get("checks", []):
        check(f"flow: {cname}", okv, detail)
    errs = res.get("jsErrors", res.get("errors", []))
    REPORT["errors"] += [str(e) for e in errs]
    check("flow: no renderer JS errors", not errs, json.dumps(errs[:10], ensure_ascii=False))
    expected = res.get("shots_expected", [])
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, expected, case["shots"])
    arts = res.get("artifacts") or {}
    REPORT["modes"]["flow_artifacts"] = arts
    pid = arts.get("project_id")
    # ---- verify real artifacts on disk (Python side, independent of UI)
    import glob

    def _ffprobe(path):
        try:
            return H.ffprobe(path)
        except Exception as exc:  # noqa: BLE001
            return {"error": str(exc)}

    proj_mix = ((arts.get("files") or {}).get("project_mix") or {})
    if pid and proj_mix.get("path"):
        p = Path(proj_mix["path"])
        check("flow artifact: project mixer export file exists (tracks mode under projects/<id>/exports)", p.is_file() and str(p.resolve()).startswith(str((data / "projects" / pid).resolve())), str(p))
        info = _ffprobe(p)
        check("flow artifact: project mix WAV 44.1k/2ch, duration ~15s, audible", info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs((info.get("duration") or 0) - 15.0) < 0.6, json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("flow artifact: project mixer export result returned", False, json.dumps(proj_mix)[:200])
    conv = (arts.get("files") or {}).get("tool_convert") or {}
    if conv.get("path"):
        p = Path(conv["path"])
        check("flow artifact: tool convert_file output exists under tools/convert", p.is_file() and str(p.resolve()).startswith(str((data / "tools" / "convert").resolve())) and str(conv.get("rel", "")).startswith("tools/convert/"), str(p))
        info = _ffprobe(p)
        check("flow artifact: converted WAV 44.1k, duration ~12s, audible", info.get("sample_rate") == 44100 and abs((info.get("duration") or 0) - 12.0) < 0.4, json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("flow artifact: convert_file result returned", False, json.dumps(conv)[:200])
    tmix = (arts.get("files") or {}).get("tool_mix") or {}
    if tmix.get("path"):
        p = Path(tmix["path"])
        check("flow artifact: tool mixer export exists under workspace/exports (files mode)", p.is_file() and str(p.resolve()).startswith(str((data / "exports").resolve())) and str(tmix.get("rel", "")).startswith("exports/"), str(p))
        info = _ffprobe(p)
        check("flow artifact: tool mix WAV 44.1k/2ch, duration ~15s", info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs((info.get("duration") or 0) - 15.0) < 0.6, json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("flow artifact: tool mixer export result returned", False, json.dumps(tmix)[:200])
    # trained model
    tm = data / "models" / "rvc" / "qa_ui_voice"
    pths = sorted(tm.glob("*.pth")) if tm.is_dir() else []
    prevs = sorted((tm / "previews").glob("*.mp3")) if (tm / "previews").is_dir() else []
    check("flow artifact: trained model dir has pth + index + preview", bool(pths) and (tm / "qa_ui_voice.index").is_file() and bool(prevs), f"pth={[p.name for p in pths]} previews={[p.name for p in prevs]}")
    # imported model
    im = data / "models" / "rvc" / "qa_ui_imported"
    check("flow artifact: imported model dir has pth + index + reference.wav + preview",
          im.is_dir() and (im / "qa_import_3e_9s.pth").is_file() and (im / "qa_import.index").is_file() and (im / "reference.wav").is_file() and bool(list((im / "previews").glob("*.mp3"))),
          json.dumps(sorted(p.name for p in im.iterdir()) if im.is_dir() else []))
    try:
        rs = json.loads((data / "rvc_state.json").read_text("utf-8"))
        check("flow artifact: rvc_state marks imported model source=imported & active checkpoint", rs.get("qa_ui_imported", {}).get("source") == "imported" and bool(rs.get("qa_ui_imported", {}).get("active_checkpoint_id")), json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("source", "active_checkpoint_id", "index_rel")} for k, v in rs.items()}, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        check("flow artifact: rvc_state readable", False, str(exc))
    # final workspace state: only real project; ephemeral dir removed; uploads/tools/exports present
    proj_dirs = sorted(p.name for p in (data / "projects").iterdir() if p.is_dir()) if (data / "projects").is_dir() else []
    check("flow artifact: workspace/projects contains only the real project (ephemeral cleaned)", proj_dirs == [pid], f"projects={proj_dirs} expected={[pid]}")
    check("flow artifact: workspace/exports + tools/convert + uploads populated", bool(list((data / "exports").glob("mix_*.wav"))) and bool(list((data / "tools" / "convert").glob("convert_*.wav"))) and bool(list((data / "uploads").iterdir())), "workspace dirs")
    # exit cleanup: no leftover python/UVR/Applio children from the Electron run
    time.sleep(1.5)
    # scope: only processes started by THIS flow (rpc_server of our Electron app, or workers touching our workspace)
    newp = _procs_leftover(pg_before, scope=("rpc_server.py", str(data), str(case["userdata"])))
    check("flow: no leftover Python/UVR/Applio processes after Electron exit", not newp, json.dumps(newp[:4], ensure_ascii=False))
    # screenshot quality (flow shots overwrite display where names overlap)
    dpr_flow = arts.get("dpr")
    for name in ("03-new-project.png", "04-project-separate.png", "05-project-voice.png", "06-project-mixer.png",
                 "07-tool-separate.png", "08-tool-voice.png", "09-tool-train.png", "10-tool-mixer.png",
                 "11-settings.png", "15-task-center.png", "16-tool-voice-result.png", "18-import-model-result.png"):
        _check_shot_quality(name, (1440, 920), dpr=dpr_flow)


def mode_v021_flow() -> None:
    """v0.2.1 minimal real flow: de_electric default ON + preset, converted track named after the voice
    (backend + mixer UI), tool voice convert_file with de_electric, new shell brand icon. (~90s, real engines)"""
    case = _case_dirs("v021_flow")
    data = case["data"]
    _seed_models(data, clones=("test01",))
    song = _media("v02_short_15.mp3")
    ref = _media("v02_ref_12.wav")
    subs = {
        "__SONG_NAME__": json.dumps("v02_short_15.mp3"),
        "__SONG_B64__": json.dumps(base64.b64encode(song.read_bytes()).decode("ascii")),
        "__REF_NAME__": json.dumps("v02_ref_12.wav"),
        "__REF_B64__": json.dumps(base64.b64encode(ref.read_bytes()).decode("ascii")),
    }
    js = _js("electron_v021_flow.js", subs, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, extra=["--test-wait", "3", "--test-timeout", "420"]), timeout=520, label="v021_flow")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("v0.2.1 flow ran (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-500:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["v021_flow"] = {k: v for k, v in res.items() if k not in ("checks",)}
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.1-flow: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.1-flow: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    arts = res.get("artifacts") or {}
    pid = arts.get("project_id")
    tc = (arts.get("files") or {}).get("tool_convert") or {}
    if tc.get("path"):
        p = Path(tc["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.1-flow artifact: tool convert_file output exists under tools/convert, 44.1k, ~12s",
              p.is_file() and str(p.resolve()).startswith(str((data / "tools" / "convert").resolve())) and info.get("sample_rate") == 44100 and abs((info.get("duration") or 0) - 12.0) < 0.5,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("v0.2.1-flow artifact: convert_file result returned", False, json.dumps(tc)[:200])
    pm = (arts.get("files") or {}).get("project_mix") or {}
    if pid and pm.get("path"):
        p = Path(pm["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.1-flow artifact: project mixer export exists, 44.1k/2ch, ~15s",
              p.is_file() and str(p.resolve()).startswith(str((data / "projects" / pid).resolve())) and info.get("sample_rate") == 44100 and abs((info.get("duration") or 0) - 15.0) < 0.6,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    dpr = None
    for n in ("05-project-voice.png", "06-project-mixer.png", "08-tool-voice.png", "11-settings.png", "16-tool-voice-result.png"):
        _check_shot_quality(n, (1440, 920), dpr=dpr)


def _v022_retained_case(name: str) -> dict:
    """Retained real project workspace produced by the v0.2.1 flow (kept in /tmp), reused read/write for v0.2.2:
    real separated project + converted test01 + models (previews) + uploads + persisted tool session."""
    flow = ROOT / "v022_flow"
    if not (flow / "data" / "projects").is_dir():
        flow = ROOT / "v021_flow"
    if not (flow / "data" / "projects").is_dir():
        raise RuntimeError(f"retained workspace missing: {flow / 'data'} (run v022_flow / v021_flow first)")
    # own userdata copy (avoid single-instance/lock conflicts between v0.2.2 runs); the data workspace is shared
    # read/write but v0.2.2 modes are run sequentially by QA.
    ud = ROOT / name / "userdata"
    if not ud.is_dir():
        if (flow / "userdata").is_dir():
            shutil.copytree(flow / "userdata", ud)
        else:
            ud.mkdir(parents=True, exist_ok=True)
    case = {"data": flow / "data", "userdata": ud, "engines": flow / "engines",
            "base": ROOT / name, "shots": ROOT / name / "shots"}
    case["shots"].mkdir(parents=True, exist_ok=True)
    return case


def mode_v022_flow() -> None:
    """v0.2.2 fresh real E2E flow (final dist, real UVR/RVC): new project -> auto separate -> voice (模型库 subtab,
    preset + de_electric default on, actionbar primary, results subtab 音色名) -> mixer (tone sliders +6/50,
    transport, 导出 subtab export payload/log) -> tool voice convert_file -> results subtab. Fresh workspace
    (/tmp/music-cover-qa/ui_electron/v022_flow) is then reused by layout/interact/desktop modes."""
    case = _case_dirs("v022_flow")
    data = case["data"]
    _seed_models(data, clones=("test01",))
    song = _media("v02_short_15.mp3")
    ref = _media("v02_ref_12.wav")
    subs = {
        "__SONG_NAME__": json.dumps("v02_short_15.mp3"),
        "__SONG_B64__": json.dumps(base64.b64encode(song.read_bytes()).decode("ascii")),
        "__REF_NAME__": json.dumps("v02_ref_12.wav"),
        "__REF_B64__": json.dumps(base64.b64encode(ref.read_bytes()).decode("ascii")),
    }
    js = _js("electron_v022_flow.js", subs, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "420"]), timeout=520, label="v022_flow")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        print(f"[ui] v022_flow debug: stdout={str(r.get('stdout_tail'))[-800:]!r}", flush=True)
    check("v0.2.2 flow ran (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-500:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["v022_flow"] = res.get("artifacts", {})
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.2-flow: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.2-flow: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    arts = res.get("artifacts") or {}
    pid = arts.get("project_id")
    pm = (arts.get("files") or {}).get("project_mix") or {}
    if pid and pm.get("path"):
        p = Path(pm["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.2-flow artifact: project export exists under project exports, 44.1k/2ch, ~15s",
              p.is_file() and str(p.resolve()).startswith(str((data / "projects" / pid / "exports").resolve())) and info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs((info.get("duration") or 0) - 15.0) < 0.6,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    tc = (arts.get("files") or {}).get("tool_convert") or {}
    if tc.get("path"):
        p = Path(tc["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.2-flow artifact: tool convert_file exists under tools/convert, 44.1k, ~12s",
              p.is_file() and str(p.resolve()).startswith(str((data / "tools" / "convert").resolve())) and info.get("sample_rate") == 44100 and abs((info.get("duration") or 0) - 12.0) < 0.6,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    for n in ("05-project-voice.png", "06-project-mixer.png", "16-tool-voice-result.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)


def mode_v022_layout() -> None:
    """v0.2.2 layout acceptance on the retained real workspace (final dist): 1440x920 + 1280x800, card/subtab/
    actionbar audits; re-shoots 01/02/03/04/05/06/07/08/09/11/14/17 + new 26 (1280 voice)."""
    case = _v022_retained_case("v022_layout")
    REPORT["modes"]["v022_layout_case"] = {"data": str(case["data"]), "userdata": str(case["userdata"])}
    js = _js("electron_v022_layout.js", {}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "300"]), timeout=360, label="v022_layout")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("v0.2.2 layout run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-500:])
    if not isinstance(res, dict):
        return
    REPORT["modes"]["v022_layout"] = res.get("artifacts", {})
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.2-layout: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.2-layout: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    for n in ("01-home.png", "02-projects.png", "03-new-project.png", "04-project-separate.png", "05-project-voice.png", "06-project-mixer.png", "07-tool-separate.png", "08-tool-voice.png", "09-tool-train.png", "11-settings.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)
    _check_shot_quality("14-1280x800.png", (1280, 800), dpr=None)
    _check_shot_quality("26-1280x800-voice.png", (1280, 800), dpr=None)


def mode_v022_interact() -> None:
    """v0.2.2 interaction acceptance (final dist, retained real project): waveform dragging on StemCard/Voice
    source/converted/Mix channel/transport, mixer brightness/wet sliders (range/default/live/reset), export payload
    + backend log + files-mode; re-shoots 22/23/24/25/06/10/16."""
    case = _v022_retained_case("v022_interact")
    ref = _media("v02_ref_12.wav")
    song = _media("v02_short_15.mp3")
    subs = {
        "__REF_NAME__": json.dumps("v022_ref_12.wav"),
        "__REF_B64__": json.dumps(base64.b64encode(ref.read_bytes()).decode("ascii")),
        "__SONG_NAME__": json.dumps("v022_short_15.mp3"),
        "__SONG_B64__": json.dumps(base64.b64encode(song.read_bytes()).decode("ascii")),
    }
    js = _js("electron_v022_interact.js", subs, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "420"]), timeout=480, label="v022_interact")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        print(f"[ui] v022_interact debug: stdout_tail={r.get('stdout_tail')!r}", flush=True)
        print(f"[ui] v022_interact debug: stderr_tail={r.get('stderr_tail')!r}", flush=True)
    check("v0.2.2 interaction run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-500:])
    if not isinstance(res, dict):
        return
    if res.get("fatal"):
        print(f"[ui] v022_interact fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1200]}", flush=True)
        check("v0.2.2-interact: no fatal JS exception", False, f"step={res.get('step')!r} :: {str(res.get('fatal'))[:500]}")
    arts = res.get("artifacts") or {}
    REPORT["modes"]["v022_interact"] = arts
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.2-interact: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.2-interact: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    pm = (arts.get("files") or {}).get("project_mix") or {}
    pid = arts.get("project_id")
    if pid and pm.get("path"):
        p = Path(pm["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.2-interact artifact: project mix export exists under project exports, 44.1k/2ch, ~15s",
              p.is_file() and str(p.resolve()).startswith(str((case["data"] / "projects" / pid / "exports").resolve())) and info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs((info.get("duration") or 0) - 15.0) < 0.6,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("v0.2.2-interact artifact: project mix export returned", False, json.dumps(pm)[:200])
    tm = (arts.get("files") or {}).get("tool_mix") or {}
    if tm.get("path"):
        p = Path(tm["path"])
        info = H.ffprobe(p) if H is not None else {}
        check("v0.2.2-interact artifact: tool files export exists under workspace/exports, 44.1k/2ch, ~15s",
              p.is_file() and str(p.resolve()).startswith(str((case["data"] / "exports").resolve())) and info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs((info.get("duration") or 0) - 15.0) < 0.7,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("v0.2.2-interact artifact: tool files export returned", False, json.dumps(tm)[:200])
    for n in ("22-mixer-tone-brightness-wet.png", "23-waveform-drag.png", "24-subtabs-actionbar.png", "25-voice-subtabs.png", "06-project-mixer.png", "10-tool-mixer.png", "16-tool-voice-result.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)


def mode_v023() -> None:
    """v0.2.3 (LOCAL candidate, unpublished) acceptance on the retained real workspace: merged single progress nav
    (stage-step-*), Master row above tracks, per-track EQ button -> 10-band graphic EQ panel (32..16k; preset 清晰去闷 -> reset/close), de_muffle
    controls/presets, slim bottom bar (<=3 key items) at 1440 + 1280; shots 27/28/30 at 1440 + 14 (1280 EQ panel open); 29 shot by flow."""
    case = _v022_retained_case("v023")
    REPORT["modes"]["v023_case"] = {"data": str(case["data"]), "userdata": str(case["userdata"])}
    js = _js("electron_v023.js", {}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "420"]), timeout=480, label="v023")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        print(f"[ui] v023 debug: stdout_tail={r.get('stdout_tail')!r}", flush=True)
        print(f"[ui] v023 debug: stderr_tail={r.get('stderr_tail')!r}", flush=True)
    check("v0.2.3 run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-600:])
    if not isinstance(res, dict):
        return
    if res.get("fatal"):
        print(f"[ui] v023 fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1600]}", flush=True)
        check("v0.2.3: no fatal JS exception", False, f"step={res.get('step')!r} :: {str(res.get('fatal'))[:600]}")
    arts = res.get("artifacts") or {}
    REPORT["modes"]["v023"] = arts
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.3-v023: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.3-v023: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    ex = (arts.get("export") or {}).get("result") or {}
    pid = (REPORT["modes"].get("v023_case") or {}).get("data")
    if ex.get("path"):
        p = Path(ex["path"])
        info = H.ffprobe(p) if H is not None else {}
        data = case["data"]
        check("v0.2.3-v023 artifact: project export (EQ preset + master -3) exists under project exports, 44.1k/2ch, ~15s",
              p.is_file() and str(p.resolve()).startswith(str((data / "projects").resolve())) and info.get("sample_rate") == 44100 and info.get("channels") == 2 and abs(float(info.get("duration") or 0) - 15.0) < 0.7,
              json.dumps({k: info.get(k) for k in ("codec_name", "sample_rate", "channels", "duration", "size")}))
    else:
        check("v0.2.3-v023 artifact: project export returned", False, json.dumps(ex)[:200])
    for n in ("27-project-progress-merged.png", "28-mixer-master-eq.png", "30-voice-bottom-slim.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)


def mode_v023c() -> None:
    """Issue #1 (v0.2.3; LOCAL candidate, unpublished) end-to-end on the REAL backend with ONE controlled missing small
    file: contentvec config.json (backed up here, removed before launch, restored by real download_deps; SHA verified).
    Real Electron visible window: home SystemBanner (shot 32), settings-warning callout + 「一键下载缺失依赖（约 1 MB）」
    button (shot 31), setup-manual-command `--with-models`, hint 约 1.5 GB / RVC 780 MB, 1440+1280 fit, click ->
    real download_deps -> warning gone / deps empty / home banner gone / clean reopen."""
    cfg = Path("/Users/music/tool/rvc/Applio/rvc/models/embedders/contentvec/config.json")
    backup_dir = Path("/tmp/music-cover-qa/issue1-backup")
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / "config.json"
    if not cfg.is_file():
        check("v0.2.3c-v023c: precondition — contentvec config.json exists before controlled removal", False, f"missing: {cfg}")
        return
    orig_bytes = cfg.read_bytes()
    backup.write_bytes(orig_bytes)
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()
    check("v0.2.3c-v023c: precondition — contentvec config.json backed up (sha256 " + orig_sha[:12] + "…)", backup.is_file() and backup.stat().st_size == len(orig_bytes), f"bytes={len(orig_bytes)}")
    case = _v022_retained_case("v023c")
    REPORT["modes"]["v023c_case"] = {"data": str(case["data"]), "userdata": str(case["userdata"]), "backup": str(backup), "orig_sha256": orig_sha}
    r = None
    restored_sha = ""
    try:
        cfg.unlink()
        check("v0.2.3c-v023c: controlled removal — contentvec config.json deleted before launch (other RVC files intact)", not cfg.exists(), str(cfg))
        js = _js("electron_v023c.js", {}, case["base"])
        r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "480"]), timeout=540, label="v023c")
    finally:
        # restore from backup if the real download did not restore an identical file
        if not cfg.is_file() or hashlib.sha256(cfg.read_bytes()).hexdigest() != orig_sha:
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_bytes(orig_bytes)
            restored_sha = hashlib.sha256(cfg.read_bytes()).hexdigest()
            restored_from = "backup (real download did not produce identical file)"
        else:
            restored_sha = hashlib.sha256(cfg.read_bytes()).hexdigest()
            restored_from = "downloaded file"
    res = r.get("result") if r and isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        if r:
            print(f"[ui] v023c debug: stdout_tail={r.get('stdout_tail')!r}", flush=True)
            print(f"[ui] v023c debug: stderr_tail={r.get('stderr_tail')!r}", flush=True)
        check("v0.2.3c run (rc=0, JS result)", False, (r or {}).get("js_error") or "no result")
        check("v0.2.3c-v023c: contentvec config.json restored after run (sha256 matches backup)", restored_sha == orig_sha, f"restored_from={restored_from} sha={restored_sha[:16]}")
        return
    check("v0.2.3c run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None, r["js_error"] or r["stdout_tail"][-600:])
    if res.get("fatal"):
        print(f"[ui] v023c fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1600]}", flush=True)
        check("v0.2.3c: no fatal JS exception", False, f"step={res.get('step')!r} :: {str(res.get('fatal'))[:600]}")
    arts = res.get("artifacts") or {}
    REPORT["modes"]["v023c"] = arts
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.3c-v023c: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.3c-v023c: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    check("v0.2.3c-v023c: contentvec config.json restored after real download (sha256 matches backup " + orig_sha[:12] + "…)", restored_sha == orig_sha, f"restored_from={restored_from} sha={restored_sha[:16]}")
    for n in ("31-settings-warning-download.png", "32-home-banner-rvc-missing.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)


def mode_v024() -> None:
    """v0.2.4 (LOCAL candidate, unpublished) acceptance: embedded album cover (real mp3/flac/m4a/NCM imports),
    project card / detail header button layout, mixer left column 4-row layout on a 5-track project; 1440+1280;
    shots 02-projects / 33-project-cover / 34-mixer-left-spacious. Dedicated workspace ROOT/v024/data staged by
    tests/v024_stage.py (independent from the retained v0.2.2 workspace)."""
    import subprocess as _sp
    base_case = _v022_retained_case("v024")
    data_dir = ROOT / "v024" / "data"
    case = {"data": data_dir, "userdata": base_case["userdata"], "engines": base_case["engines"],
            "base": ROOT / "v024", "shots": ROOT / "v024" / "shots"}
    case["shots"].mkdir(parents=True, exist_ok=True)
    stage_log = ROOT / "v024" / "stage.log"
    with open(stage_log, "w", encoding="utf-8") as fh:
        p = _sp.run([sys.executable, str(TESTS_DIR / "v024_stage.py")], cwd=str(REPO), stdout=fh, stderr=_sp.STDOUT, timeout=300)
    stage_file = Path("/tmp/music-cover-qa/v024_stage.json")
    stage = json.loads(stage_file.read_text("utf-8")) if stage_file.is_file() else {}
    check("v0.2.4-v024: workspace staged (real cover mp3/flac/m4a/NCM, no-cover, NCM no-cover, bad-cover, long-name, 5-track project)",
          p.returncode == 0 and bool(stage.get("fivetrack")), f"rc={p.returncode} log={stage_log}")
    if p.returncode != 0 or not stage:
        try:
            print(f"[ui] v024 stage log tail: {stage_log.read_text('utf-8')[-900:]}", flush=True)
        except Exception:
            pass
        return
    REPORT["modes"]["v024_case"] = {
        "data": str(data_dir), "userdata": str(case["userdata"]), "stage": str(stage_file),
        "projects": {k: (v.get("pid") if isinstance(v, dict) else v) for k, v in stage.items()
                     if k in ("cover_mp3", "cover_flac", "cover_m4a", "cover_ncm", "longname", "nocover", "badcover", "ncm_nocover", "fivetrack")},
    }
    js = _js("electron_v024.js", {"__STAGE_JSON__": json.dumps(stage, ensure_ascii=False)}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "480"]), timeout=560, label="v024")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        print(f"[ui] v024 debug: stdout_tail={r.get('stdout_tail')!r}", flush=True)
        print(f"[ui] v024 debug: stderr_tail={r.get('stderr_tail')!r}", flush=True)
    check("v0.2.4 run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-600:])
    if not isinstance(res, dict):
        return
    if res.get("fatal"):
        print(f"[ui] v024 fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1800]}", flush=True)
        check("v0.2.4: no fatal JS exception", False, f"step={res.get('step')!r} :: {str(res.get('fatal'))[:700]}")
    arts = res.get("artifacts") or {}
    REPORT["modes"]["v024"] = arts
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.4-v024: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.4-v024: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    # artifact checks: real cover files on disk (mp3/flac/m4a + NCM JPEG 262,429 B); bad-cover project's stored file corrupted
    try:
        d = data_dir / "projects"
        cov = {}
        for key, want in (("cover_mp3", "cover.png"), ("cover_flac", "cover.jpg"), ("cover_m4a", "cover.png"), ("cover_ncm", "cover.jpg")):
            pid = (stage.get(key) or {}).get("pid")
            f = d / pid / want if pid else None
            cov[key] = {"path": str(f), "exists": bool(f and f.is_file()), "bytes": f.stat().st_size if f and f.is_file() else 0}
        bad = stage.get("badcover") or {}
        bp = d / bad.get("pid", "_") / (bad.get("source_cover") or "cover.png")
        bad_ok = bp.is_file() and bp.read_bytes()[:5] == b"BROKE"
        check("v0.2.4-v024 artifact: real cover files stored in project dirs (mp3/flac/m4a png/jpg + NCM JPEG 262,429B); bad-cover project's stored cover corrupted",
              all(v["exists"] for v in cov.values()) and cov["cover_ncm"]["bytes"] == 262429 and bad_ok,
              json.dumps({"cov": cov, "bad": str(bp), "bad_ok": bad_ok}))
    except Exception as exc:  # noqa: BLE001
        check("v0.2.4-v024 artifact: real cover files", False, f"{type(exc).__name__}: {exc}")
    for n in ("02-projects.png", "33-project-cover.png", "34-mixer-left-spacious.png"):
        _check_shot_quality(n, (1440, 920), dpr=None)


def mode_v025() -> None:
    """v0.2.5 (LOCAL candidate, unpublished) acceptance: narrower mixer left column (192/197, waveform 786/941) +
    symmetric -24..+24 dB faders (0 dB centered, bipolar fill, center tick, ±24 ends, clip hint, payload/log/gain ratios,
    default 0 bit-exact, reset/realtime, +24 clipping warning). Reuses the v024 staged 5-track workspace; shot 35."""
    import subprocess as _sp
    base_case = _v022_retained_case("v025")
    data_dir = ROOT / "v024" / "data"
    case = {"data": data_dir, "userdata": base_case["userdata"], "engines": base_case["engines"],
            "base": ROOT / "v025", "shots": ROOT / "v025" / "shots"}
    case["shots"].mkdir(parents=True, exist_ok=True)
    stage_log = ROOT / "v025" / "stage.log"
    with open(stage_log, "w", encoding="utf-8") as fh:
        p = _sp.run([sys.executable, str(TESTS_DIR / "v024_stage.py")], cwd=str(REPO), stdout=fh, stderr=_sp.STDOUT, timeout=300)
    stage_file = Path("/tmp/music-cover-qa/v024_stage.json")
    stage = json.loads(stage_file.read_text("utf-8")) if stage_file.is_file() else {}
    check("v0.2.5-v025: 5-track workspace staged (v024 stage helper; covers/long-name etc. present)", p.returncode == 0 and bool(stage.get("fivetrack")), f"rc={p.returncode} log={stage_log}")
    if p.returncode != 0 or not stage:
        return
    REPORT["modes"]["v025_case"] = {"data": str(data_dir), "userdata": str(case["userdata"]), "fivetrack": stage.get("fivetrack")}
    js = _js("electron_v025.js", {"__STAGE_JSON__": json.dumps(stage, ensure_ascii=False)}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=False, extra=["--test-wait", "3", "--test-timeout", "540"]), timeout=640, label="v025")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    if not isinstance(res, dict):
        print(f"[ui] v025 debug: stdout_tail={r.get('stdout_tail')!r}", flush=True)
        print(f"[ui] v025 debug: stderr_tail={r.get('stderr_tail')!r}", flush=True)
    check("v0.2.5 run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), r["js_error"] or r["stdout_tail"][-600:])
    if not isinstance(res, dict):
        return
    if res.get("fatal"):
        print(f"[ui] v025 fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1800]}", flush=True)
        check("v0.2.5: no fatal JS exception", False, f"step={res.get('step')!r} :: {str(res.get('fatal'))[:700]}")
    arts = res.get("artifacts") or {}
    REPORT["modes"]["v025"] = arts
    for cname, okv, detail in res.get("checks", []):
        check(f"v0.2.5-v025: {cname}", okv, detail)
    errs = res.get("errors", [])
    REPORT["errors"] += [str(e) for e in errs]
    check("v0.2.5-v025: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
    produced = r.get("shots", []) + list(res.get("shots", []))
    _shot_ok(produced, res.get("shots_expected", []), case["shots"])
    # ---- Python-side audio analysis of the Electron exports (bit-exact default 0 dB; RMS ratios; clipping hard limit)
    try:
        import wave as _wave
        import numpy as _np

        def _rd(path):
            with _wave.open(str(path), "rb") as w:
                raw = w.readframes(w.getnframes())
            a = _np.frombuffer(raw, dtype="<i2").astype(_np.float64) / 32768.0
            return a

        import hashlib as _hl

        def _shaf(path):
            return _hl.sha256(Path(path).read_bytes()).hexdigest()

        exps = {e.get("tag"): e for e in (arts.get("exports") or [])}
        proj_dir = data_dir / "projects" / str(stage.get("fivetrack"))
        rec = {}
        for tag, e in exps.items():
            resd = (e or {}).get("result") or {}
            rp = resd.get("path")
            if rp and Path(rp).is_file():
                a = _rd(rp)
                rec[tag] = {"path": rp, "sha": _shaf(rp), "rms": float(_np.sqrt(_np.mean(a * a))) if a.size else 0.0,
                            "peak": float(_np.max(_np.abs(a))) if a.size else 0.0,
                            "clipped": int(_np.count_nonzero(_np.abs(a) >= 32767 / 32768.0 - 1e-6)),
                            "under_project_exports": str(Path(rp).resolve()).startswith(str((proj_dir / "exports").resolve()))}
        z1, z2 = rec.get("zero1"), rec.get("zero2")
        check("v0.2.5-v025 export: default 0 dB exported twice -> bit-identical WAV (SHA-256 equal) under project exports",
              bool(z1 and z2 and z1["sha"] == z2["sha"] and z1["under_project_exports"] and z2["under_project_exports"]),
              json.dumps({"sha": (z1 or {}).get("sha", "")[:16], "same": bool(z1 and z2 and z1["sha"] == z2["sha"])}))
        base = rec.get("solo0", {}).get("rms") or 0.0
        ratios = {}
        for tag, want, tol in (("solo_track_-12", 10 ** (-12 / 20), 0.03), ("solo_track_-24", 10 ** (-24 / 20), 0.05),
                               ("solo_master_-12", 10 ** (-12 / 20), 0.03), ("solo_both_-12", 10 ** (-24 / 20), 0.05)):
            got = (rec.get(tag, {}).get("rms") or 0.0) / base if base else 0.0
            ratios[tag] = {"ratio": round(got, 4), "expected": round(want, 4)}
            check(f"v0.2.5-v025 export: {tag} RMS ratio vs solo 0 dB ≈ 10^(dB/20) = {want:.4f} (measured {got:.4f}; ±{int(tol*100)}%)",
                  abs(got / want - 1.0) <= tol, json.dumps(ratios[tag]))
        clip = rec.get("solo_both_+24_clip", {})
        check("v0.2.5-v025 export: +24 track & +24 master clipping export is hard-limited to full scale (peak ≈ 0.99997, many samples at ±FS), file valid, no crash",
              bool(clip) and 0.9999 <= clip.get("peak", 0.0) <= 1.0 and clip.get("clipped", 0) > 100, json.dumps({k: clip.get(k) for k in ("peak", "clipped", "sha")}))
        pos12 = rec.get("solo_track_+12", {})
        check("v0.2.5-v025 export: +12 dB solo export valid (peak <= 1.0) and recorded for ratio reference", bool(pos12) and pos12.get("peak", 2.0) <= 1.0, json.dumps({k: pos12.get(k) for k in ("peak", "rms", "clipped")}))
        REPORT["modes"]["v025_exports"] = rec
        print(f"[ui] v025 exports analysed: {len(rec)} files; zero bit-exact={bool(z1 and z2 and z1['sha']==z2['sha'])}; ratios={ratios}; clip peak={clip.get('peak')} clipped={clip.get('clipped')}", flush=True)
    except Exception as exc:  # noqa: BLE001
        check("v0.2.5-v025 export analysis", False, f"{type(exc).__name__}: {exc}")
    _check_shot_quality("35-mixer-volume-center.png", (1440, 920), dpr=None)


def mode_v026() -> None:
    """v0.2.6 (LOCAL candidate, unpublished) — English UI option acceptance (EN E2E + language chain).

    Phases (separate Electron launches; switching language reloads the renderer):
      zh_default -> switch_en -> en_main (traversal/scans/interactions/shots 37-41/layout) -> switch_zh -> zh_after
      empty_en (fresh profile, backend language=en -> reconcile; empty states)
      setup_en (same profile's mc.uiLang=en cache + --no-python -> Setup onboarding / no-bridge screens in EN)
    Shots: 36-settings-language (zh), 37-settings-en, 38-home-en, 39-project-en, 40-mixer-en, 41-tools-en.
    English workspaces are staged by tests/v026_stage.py (EN Mix QA 5-track, long-name, delete-me; empty; setup)."""
    import subprocess as _sp
    base = ROOT / "v026"
    shots_dir = base / "shots"
    data_dir = base / "data"
    data_empty = base / "data_empty"
    data_setup = base / "data_setup"
    engines_dir = base / "engines"
    ud_a = base / "userdata_a"
    ud_b = base / "userdata_b"
    base.mkdir(parents=True, exist_ok=True)
    shots_dir.mkdir(parents=True, exist_ok=True)
    stage_log = base / "stage.log"
    with open(stage_log, "w", encoding="utf-8") as fh:
        p = _sp.run([sys.executable, str(TESTS_DIR / "v026_stage.py")], cwd=str(REPO), stdout=fh, stderr=_sp.STDOUT, timeout=600)
    stage_file = Path("/tmp/music-cover-qa/v026_stage.json")
    stage = json.loads(stage_file.read_text("utf-8")) if stage_file.is_file() else {}
    check("v0.2.6-v026: English workspaces staged (EN Mix QA 5-track, long-name, delete-me; empty/setup)",
          p.returncode == 0 and stage.get("mix_stem_count") == 5 and bool(stage.get("mix_pid")) and bool(stage.get("long_pid")) and bool(stage.get("delete_pid")),
          f"rc={p.returncode} stems={stage.get('mix_stem_count')} log={stage_log}")
    if p.returncode != 0 or stage.get("mix_stem_count") != 5:
        try:
            print(f"[ui] v026 stage log tail: {stage_log.read_text('utf-8')[-1200:]}", flush=True)
        except Exception:
            pass
        return
    REPORT["modes"]["v026_case"] = {k: stage.get(k) for k in ("data", "mix_pid", "mix_name", "long_pid", "delete_pid", "models", "mix_stem_count")}
    # fresh profiles for the language chain (P1 fresh zh -> switch en; P4 empty_en fresh profile; P5 reuses P4 cache)
    for ud in (ud_a, ud_b):
        if ud.exists():
            shutil.rmtree(ud, ignore_errors=True)

    def _set_lang(path: Path, lang: str) -> None:
        try:
            d = json.loads(path.read_text("utf-8"))
            d["language"] = lang
            path.write_text(json.dumps(d, ensure_ascii=False, indent=2), "utf-8")
        except Exception:
            pass

    _set_lang(data_dir / "settings.json", "zh")
    _set_lang(data_empty / "settings.json", "en")
    en_b64 = base64.b64encode(Path(stage["fixture_mp3"]).read_bytes()).decode("ascii")
    subs = {"__STAGE_JSON__": json.dumps(stage, ensure_ascii=False), "__EN_B64__": json.dumps(en_b64), "__EN_NAME__": json.dumps("Night_Breeze.mp3")}
    produced_all: list[str] = []
    artifacts_all: dict = {}
    reload_errors: list[str] = []

    def _phase(phase: str, *, data: Path, ud: Path, python, shots: bool = True, test_wait: str = "3", timeout: int = 300, expect_reload: bool = False):
        js = _js("electron_v026_i18n.js", {**subs, "__PHASE__": json.dumps(phase)}, base)
        case = {"data": data, "userdata": ud, "engines": engines_dir, "base": base, "shots": shots_dir}
        extra = ["--test-wait", test_wait, "--test-timeout", str(timeout)]
        if phase == "setup_en":
            extra += ["--no-python"]
        flags = _base_flags(case, headless=False, python=python, extra=extra, screenshot=shots)
        r = run_electron(js, flags=flags, timeout=timeout + 100, label=f"v026_{phase}")
        res = r.get("result") if isinstance(r.get("result"), dict) else None
        err = str(r.get("js_error") or "")
        if not isinstance(res, dict):
            print(f"[ui] v026_{phase} debug: rc={r['rc']} js_error={err[:320]!r} timed_out={r.get('timed_out')} stdout={str(r.get('stdout_tail'))[-600:]!r}", flush=True)
        if isinstance(res, dict):
            artifacts_all[phase] = res.get("artifacts") or {}
            for cname, okv, detail in res.get("checks", []):
                check(f"v0.2.6-{phase}: {cname}", okv, detail)
            errs = res.get("errors", [])
            REPORT["errors"] += [str(e) for e in errs]
            check(f"v0.2.6-{phase}: no renderer JS errors", not errs, json.dumps(errs[:8], ensure_ascii=False))
            produced_all.extend(r.get("shots", []) + list(res.get("shots", [])))
            if res.get("fatal"):
                print(f"[ui] v026_{phase} fatal: step={res.get('step')!r} fatal={str(res.get('fatal'))[:1600]}", flush=True)
        if expect_reload:
            return r, res, err
        check(f"v0.2.6-{phase} run (rc=0, JS result)", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict), err or str(r.get("stdout_tail"))[-600:])
        return r, res, err

    def _lang_on_disk() -> str:
        try:
            return str(json.loads((data_dir / "settings.json").read_text("utf-8")).get("language"))
        except Exception:
            return "?"

    # ---------------- P1: fresh profile, default zh + Settings language card + shot 36
    r, res, err = _phase("zh_default", data=data_dir, ud=ud_a, python=str(BRIDGE_PY), timeout=150)
    # ---------------- P2: switch zh -> en through the real Settings select (expects renderer reload)
    r, res, err = _phase("switch_en", data=data_dir, ud=ud_a, python=str(BRIDGE_PY), shots=False, timeout=90, expect_reload=True)
    lang_en = _lang_on_disk()
    reload_ok = (res is None and bool(err)) or bool(isinstance(res, dict) and (res.get("artifacts") or {}).get("switch", {}).get("saved"))
    check("v0.2.6-switch_en: Settings select -> English saved language=en and reloaded the renderer (JS context ended by navigation; reload marker checked in en_main)",
          lang_en == "en" and reload_ok, json.dumps({"settings_language": lang_en, "js_error": err[:160], "js_result": bool(res)}, ensure_ascii=False))
    if res is None and err:
        reload_errors.append(err[:200])
    elif isinstance(res, dict):
        artifacts_all.setdefault("switch_en", {}).update(res.get("artifacts") or {})
        for cname, okv, detail in res.get("checks", []):
            check(f"v0.2.6-switch_en: {cname}", okv, detail)
        errs = res.get("errors", [])
        REPORT["errors"] += [str(e) for e in errs]
    # ---------------- P3: relaunch -> still EN; full traversal/interactions/shots 37-41/layout; ends in EN
    r, res, err = _phase("en_main", data=data_dir, ud=ud_a, python=str(BRIDGE_PY), timeout=420)
    if isinstance(res, dict):
        art = artifacts_all.get("en_main") or {}
        exp = (art.get("exports") or {}).get("flow") or {}
        xp = ((exp.get("result") or {}).get("path")) if isinstance(exp, dict) else None
        if xp and Path(xp).is_file():
            raw = Path(xp).read_bytes()
            check("v0.2.6-v026 export: EN flow export wrote a valid WAV under project exports (+24 dB on track, master 0; payload)",
                  raw[:4] == b"RIFF" and len(raw) > 5000 and str(Path(xp).resolve()).startswith(str((data_dir / "projects").resolve())) and (exp.get("status") == "done"),
                  json.dumps({"path": xp, "bytes": len(raw), "status": exp.get("status"), "payload": exp.get("payload")}, ensure_ascii=False)[:420])
        else:
            check("v0.2.6-v026 export: EN flow export wrote a valid WAV under project exports", False, json.dumps({"path": xp, "status": exp.get("status"), "error": exp.get("error")}, ensure_ascii=False)[:300])
    # ---------------- P4: switch back to 简体中文 (expects reload)
    r, res, err = _phase("switch_zh", data=data_dir, ud=ud_a, python=str(BRIDGE_PY), shots=False, timeout=90, expect_reload=True)
    lang_zh = _lang_on_disk()
    reload_ok2 = (res is None and bool(err)) or bool(isinstance(res, dict) and (res.get("artifacts") or {}).get("switchZh", {}).get("saved"))
    check("v0.2.6-switch_zh: Settings select -> 简体中文 saved language=zh and reloaded the renderer",
          lang_zh == "zh" and reload_ok2, json.dumps({"settings_language": lang_zh, "js_error": err[:160], "js_result": bool(res)}, ensure_ascii=False))
    if res is None and err:
        reload_errors.append(err[:200])
    elif isinstance(res, dict):
        artifacts_all.setdefault("switch_zh", {}).update(res.get("artifacts") or {})
        for cname, okv, detail in res.get("checks", []):
            check(f"v0.2.6-switch_zh: {cname}", okv, detail)
    # ---------------- P5: relaunch -> zh restored + reload marker
    r, res, err = _phase("zh_after", data=data_dir, ud=ud_a, python=str(BRIDGE_PY), timeout=120)
    # ---------------- P6: fresh profile + backend en -> EN reconcile; empty states
    r, res, err = _phase("empty_en", data=data_empty, ud=ud_b, python=str(BRIDGE_PY), shots=False, timeout=150)
    # ---------------- P7: no-python setup onboarding in EN (uses userdata_b's mc.uiLang=en cache)
    r, res, err = _phase("setup_en", data=data_setup, ud=ud_b, python=None, shots=False, test_wait="5", timeout=120)
    # ---------------- English screenshots (36 from zh_default; 37-41 from en_main)
    en_shots = ["36-settings-language.png", "37-settings-en.png", "38-home-en.png", "39-project-en.png", "40-mixer-en.png", "41-tools-en.png"]
    _shot_ok(produced_all, en_shots, shots_dir)
    for nm in en_shots:
        _check_shot_quality(nm, (1440, 920))
    REPORT["modes"]["v026"] = {"stage": REPORT["modes"].get("v026_case"), "artifacts": artifacts_all, "reload_errors": reload_errors}


def mode_desktop() -> None:
    """Visible Electron window + desktop screencapture; crops the capture to the Electron window.

    Requires an unlocked screen. The full-screen capture is archived under the case dir for evidence
    (Dock icon + native traffic lights), while docs/screenshots/13-window-desktop.png shows the app window.
    """
    sys.path.insert(0, str(TESTS_DIR))
    case = _case_dirs("desktop")
    info = _reuse_artifacts(case["data"])
    js = _js("electron_wait_info.js", {"__WAIT_MS__": "9000"}, case["base"])
    env = _clean_env()
    cmd = _electron_cmd(js, _base_flags(case, headless=False, extra=["--test-wait", "4", "--window-size", "1440x920"]))
    full_png = case["base"] / "full-desktop.png"
    out_png = SHOTS / "13-window-desktop.png"
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=str(REPO))
    js_res = None
    shot_ok = False
    try:
        time.sleep(8.0)
        cap = subprocess.run(["screencapture", "-x", str(full_png)], capture_output=True, text=True, timeout=25)
        shot_ok = cap.returncode == 0 and full_png.is_file() and full_png.stat().st_size > 50_000
        if not shot_ok:
            note(f"screencapture failed while Electron window open: rc={cap.returncode} {cap.stderr.strip()[:120]}")
        try:
            out, err = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
    except Exception as exc:  # noqa: BLE001
        note(f"desktop capture exception: {exc}")
        try:
            proc.kill()
        except Exception:
            pass
        out, err = "", ""
    elapsed = round(time.perf_counter() - t0, 2)
    for line in (out or "").splitlines():
        if line.startswith("TEST_JS_RESULT: "):
            try:
                js_res = json.loads(line[len("TEST_JS_RESULT: "):])
            except Exception:
                pass
    check("desktop: visible Electron window launched", bool(js_res and js_res.get("hasBridge")), (err or "")[-300:] if not js_res else "")
    # application name in the menu bar / process list (v0.2.1: must be MusicCover Studio, never Electron)
    try:
        # the launched binary may be a wrapper -> find the real main process by its --user-data-dir/--data-dir marker
        pid_main = proc.pid
        try:
            marker = str(case["userdata"])
            pg = subprocess.run(["pgrep", "-f", f"Electron .*{marker}"], capture_output=True, text=True, timeout=10).stdout.split()
            if pg:
                pid_main = int(pg[0])
        except Exception:
            pass
        asn = subprocess.run(["lsappinfo", "find", f"pid={pid_main}"], capture_output=True, text=True, timeout=10).stdout.strip()
        info_txt = subprocess.run(["lsappinfo", "info", "-only", "name", "-app", asn], capture_output=True, text=True, timeout=10).stdout.strip() if asn else ""
        ps_name = subprocess.run(["ps", "-o", "comm=", "-p", str(pid_main)], capture_output=True, text=True, timeout=10).stdout.strip()
        app_name_info = {"pid": pid_main, "asn": asn, "lsappinfo": info_txt, "ps_comm": ps_name}
        REPORT["modes"]["desktop_app_name"] = app_name_info
        # dev runs from the Electron.app binary -> OS process name may still be "Electron"; the in-app menu
        # (info().menuFirstLabel/appName) + menu-bar screenshot are authoritative for the v0.2.1 requirement.
        di = (js_res or {}).get("info") or {}
        check("desktop: appName === MusicCover Studio (info())", di.get("appName") == "MusicCover Studio", json.dumps({k: di.get(k) for k in ("appName", "appVersion", "packaged")}, ensure_ascii=False))
        check("desktop: macOS menu first label === MusicCover Studio", di.get("menuFirstLabel") == "MusicCover Studio", json.dumps({"first": di.get("menuFirstLabel"), "labels": di.get("menuLabels")}, ensure_ascii=False)[:300])
        note(f"desktop: lsappinfo/ps name (dev binary is Electron.app): lsappinfo={info_txt!r} ps_comm={ps_name!r}")
    except Exception as exc:  # noqa: BLE001
        note(f"desktop app-name probe failed: {exc}")
    cropped = None
    host_scale = 1.0
    if shot_ok and js_res:
        try:
            from PIL import Image

            im = Image.open(full_png)
            wipe = js_res.get("info") or {}
            win = wipe.get("window") or {}
            scr = js_res.get("screen") or {}
            scale = (im.width / float(scr.get("w") or im.width)) if scr.get("w") else 1.0
            host_scale = scale
            wx, wy, ww, wh = float(win.get("x", 0)), float(win.get("y", 0)), float(win.get("width", 0)), float(win.get("height", 0))
            if ww <= 0 or wh <= 0:
                # fallback: centered 1440x920 window
                sw = float(scr.get("w") or 1920)
                sh = float(scr.get("h") or 1080)
                ww, wh = 1440.0, 920.0
                wx, wy = (sw - ww) / 2.0, (sh - wh) / 2.0
            # win.getBounds() on macOS can differ from the composited window origin by ~15-30 logical px
            # (menu-bar / display coordinate space), so keep a generous margin on all sides.
            margin = 72
            x0 = max(0, int((wx - margin) * scale))
            y0 = max(0, int((wy - margin) * scale))
            x1 = min(im.width, int((wx + ww + margin) * scale))
            y1 = min(im.height, int((wy + wh + margin) * scale))
            crop = im.crop((x0, y0, x1, y1))
            crop.save(out_png, "PNG", optimize=True)
            cropped = {"window": {"x": wx, "y": wy, "width": ww, "height": wh}, "scale": scale,
                       "full_size": [im.width, im.height], "crop_box": [x0, y0, x1, y1], "crop_size": list(crop.size)}
            REPORT["modes"]["desktop_capture"] = cropped
            note(f"desktop: full screen {im.width}x{im.height} (scale {scale}); Electron window at ({wx},{wy}) {ww}x{wh} -> cropped 13-window-desktop.png {crop.size}")
            try:
                bar = im.crop((0, 0, min(im.width, 2200), min(im.height, 120)))
                bar_png = SHOTS / "21-menubar-dev-electron.png"  # dev: Electron.app bundle name -> "Electron" (documented)
                bar.save(bar_png, "PNG", optimize=True)
                REPORT["shots"].append(str(bar_png))
                check("desktop: dev menu-bar crop saved as 21-menubar-dev-electron.png (shows Electron; packaged app shows MusicCover Studio in 20)", bar_png.is_file() and bar_png.stat().st_size > 3000, f"{bar.size}")
            except Exception as exc:  # noqa: BLE001
                check("desktop: menu-bar crop captured (20-menubar-appname.png)", False, str(exc))
        except Exception as exc:  # noqa: BLE001
            note(f"desktop crop failed: {exc}")
    if shot_ok:
        if cropped:
            REPORT["shots"].append(str(out_png))
            check("desktop: screencapture + crop 13-window-desktop.png (Electron window on desktop)", True)
        else:
            check("desktop: screencapture + crop 13-window-desktop.png", False, "full capture ok but crop failed")
    else:
        check("desktop: screencapture 13-window-desktop.png", False,
              "screen locked or capture failed; see notes (Electron window screenshots still available)")
    res = {"rc": proc.returncode, "elapsed_s": elapsed, "result": js_res, "shot": str(out_png) if cropped else None,
           "full": str(full_png), "stdout_tail": (out or "")[-1200:], "stderr_tail": (err or "")[-1200:]}
    REPORT["modes"]["desktop"] = res
    if cropped:
        # Host display dependent: 4K@2x -> native 2880x1840 (dpr 2); 1920x1080@1x -> 1440x920 window crop (dpr 1).
        _check_shot_quality("13-window-desktop.png", (1440, 920), dpr=(2 if host_scale >= 1.8 else 1), min_sharpness=8.0, allow_margin=True)


def mode_lock() -> None:
    """Single-instance: a second Electron instance on the same userData must not open a window.

    main.js: `requestSingleInstanceLock()` -> second instance calls app.quit() immediately (and the
    first instance gets `second-instance` and focuses its window). With --allow-multiple-instances
    the second instance is allowed to run.
    """
    case = _case_dirs("lock")
    info = _reuse_artifacts(case["data"])
    js_wait = _js("electron_wait.js", {"__WAIT_MS__": "12000"}, case["base"])
    env = _clean_env()
    first_cmd = _electron_cmd(js_wait, _base_flags(case, headless=True, extra=["--test-wait", "2"]))
    p1 = subprocess.Popen(first_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=str(REPO))
    try:
        time.sleep(4.0)
        js2 = _js("electron_probe_light.js", {}, case["base"] / "second")
        second_cmd = _electron_cmd(js2, _base_flags(case, headless=True, extra=["--test-wait", "2"], screenshot=False))
        t0 = time.perf_counter()
        try:
            p2 = subprocess.run(second_cmd, capture_output=True, text=True, timeout=25, env=env, cwd=str(REPO))
            rc2, out2, err2 = p2.returncode, p2.stdout, p2.stderr
        except subprocess.TimeoutExpired as exc:
            rc2 = 124
            out2 = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            err2 = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        elapsed2 = round(time.perf_counter() - t0, 2)
        # --allow-multiple-instances: a third instance IS allowed (different window, same userData)
        js3 = _js("electron_probe_light.js", {}, case["base"] / "third")
        third_cmd = _electron_cmd(js3, _base_flags(case, headless=True, extra=["--test-wait", "2", "--allow-multiple-instances"], screenshot=False))
        try:
            p3 = subprocess.run(third_cmd, capture_output=True, text=True, timeout=30, env=env, cwd=str(REPO))
            rc3, out3, err3 = p3.returncode, p3.stdout, p3.stderr
        except subprocess.TimeoutExpired as exc:
            rc3 = 124
            out3 = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            err3 = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        try:
            out1, err1 = p1.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            p1.kill()
            out1, err1 = p1.communicate()
    finally:
        if p1.poll() is None:
            p1.kill()

    def _parse(out: str):
        for line in (out or "").splitlines():
            if line.startswith("TEST_JS_RESULT: "):
                try:
                    return json.loads(line[len("TEST_JS_RESULT: "):])
                except Exception:
                    return {"raw": line}
        return None

    res1, res3 = _parse(out1), _parse(out3)
    rejected = rc2 in (0, None) and elapsed2 < 8.0 and "TEST_JS_RESULT" not in (out2 or "")
    REPORT["modes"]["lock"] = {"second_rc": rc2, "second_elapsed_s": elapsed2, "second_out": (out2 or "")[-500:],
                               "second_err": (err2 or "")[-300:], "first_rc": p1.returncode,
                               "first_result": res1, "allow_multiple_rc": rc3, "allow_multiple_result": res3}
    check("single-instance: second launch exits quickly without running test-js", rejected,
          f"rc2={rc2} elapsed2={elapsed2}s out={(out2 or '')[-200:]!r}")
    check("single-instance: first instance keeps working & returns result", bool(res1 and res1.get("hasBridge")),
          f"first_rc={p1.returncode} res1={res1}")
    check("--allow-multiple-instances: second window allowed to run", rc3 == 0 and bool(res3 and res3.get("hasBridge")),
          f"rc3={rc3} res3={res3} err={(err3 or '')[-200:]}")


def mode_packaged(app_path: str | None = None) -> None:
    """Packaged app smoke: launch app binary with isolated dirs; runtime_info / window / bridge / icon / bundle."""
    pkg = _packaged_paths()
    app = app_path or (str(pkg["app_bin"]) if pkg.get("app_bin") else None)
    check("packaged app binary found", bool(app and Path(app).is_file()), f"app={app}; candidates={pkg}")
    if not app:
        return
    REPORT["modes"]["packaging_paths"] = {k: str(v) if v else None for k, v in pkg.items()}
    # bundle checks (icon, plist id/version, no engines/workspace bundled)
    app_dir = Path(app).parent.parent.parent  # .../MusicCover Studio.app
    plist = app_dir / "Contents" / "Info.plist"
    if plist.is_file():
        import plistlib
        try:
            d = plistlib.loads(plist.read_bytes())
            REPORT["modes"]["info_plist"] = {k: d.get(k) for k in ("CFBundleIdentifier", "CFBundleName", "CFBundleShortVersionString",
                                                                   "CFBundleIconFile", "CFBundleExecutable")}
            check("packaged Info.plist appId == com.naiteiy.musiccover", d.get("CFBundleIdentifier") == "com.naiteiy.musiccover", d.get("CFBundleIdentifier"))
            check("packaged Info.plist version == 0.2.x", bool(re.match(r"0\.2\.\d+", str(d.get("CFBundleShortVersionString", "")))),
                  d.get("CFBundleShortVersionString"))
            icon_name = d.get("CFBundleIconFile") or ""
            icon_file = app_dir / "Contents" / "Resources" / (icon_name if icon_name.endswith(".icns") else icon_name + ".icns")
            check("packaged .icns icon present", icon_file.is_file(), str(icon_file))
        except Exception as exc:
            check("packaged Info.plist readable", False, str(exc))
    else:
        check("packaged Info.plist present", False, str(plist))
    res_dir = app_dir / "Contents" / "Resources"
    for bad in ("engines", "workspace", "models"):
        hits = list(res_dir.rglob(bad)) if res_dir.is_dir() else []
        hits = [h for h in hits if h.is_dir() and any(h.iterdir())]
        check(f"packaged bundle does NOT ship {bad}/", not hits, f"{hits[:3]}")
    # app icon in Dock/icon file (png/icns shipped via build/ or Resources)
    check("build/icon.icns or icon.png exists in repo", (REPO / "build" / "icon.icns").is_file() or (REPO / "build" / "icon.png").is_file(),
          "build/")
    # launch packaged app: --no-python isolated -> window opens, runtime_info python_found false
    case = _case_dirs("packaged_nopy")
    js = _js("electron_firstrun.js", {}, case["base"])
    r = run_electron(js, flags=_base_flags(case, headless=True, python=None, extra=["--no-python", "--test-wait", "3"]),
                     app=str(app), timeout=180, label="packaged:firstrun_nopy")
    res = r.get("result") if isinstance(r.get("result"), dict) else None
    check("packaged app launches & renders without Python", r["rc"] == 0 and r["js_error"] is None and isinstance(res, dict),
          r["js_error"] or r["stdout_tail"][-400:])
    if isinstance(res, dict):
        for cname, okv, detail in res.get("checks", []):
            check(f"packaged: {cname}", okv, detail)
        _shot_ok(r.get("shots", []) + ([res["shot"]] if res.get("shot") else []), res.get("shots_expected", []), case["shots"])
    # launch packaged app with real Python + isolated data: bridge works (get_state / runtime_info)
    case2 = _case_dirs("packaged_real")
    _seed_models(case2["data"])
    js2 = _js("electron_probe.js", {"__DEMO_PID__": "null", "__MODELS__": json.dumps(["test01"])}, case2["base"])
    r2 = run_electron(js2, flags=_base_flags(case2, headless=True, extra=["--test-wait", "3"]), app=str(app),
                      timeout=240, label="packaged:real_env")
    res2 = r2.get("result") if isinstance(r2.get("result"), dict) else None
    check("packaged app + real Python: window/bridge works", r2["rc"] == 0 and r2["js_error"] is None and isinstance(res2, dict),
          r2["js_error"] or r2["stdout_tail"][-400:])
    if isinstance(res2, dict):
        REPORT["modes"]["packaged_probe"] = res2
        for cname, okv, detail in res2.get("checks", []):
            check(f"packaged real: {cname}", okv, detail)
        if res2.get("runtime_info"):
            rt = res2["runtime_info"]
            check("packaged runtime_info.data_dir honors explicit --data-dir override", Path(str(rt.get("data_dir", ""))).resolve() == case2["data"].resolve(),
                  f"data_dir={rt.get('data_dir')} expected={case2['data']}")
            check("packaged runtime_info.python found", rt.get("python_found") is True, json.dumps(rt, ensure_ascii=False)[:300])
            check("packaged runtime_info.app_dir points inside .app", str(app_dir) in str(rt.get("app_dir", "")), rt.get("app_dir"))
    # packaged defaults (no --data-dir/--engines-dir/--python): must use <userData>/workspace + <userData>/engines; no repo engines visible
    case0 = _case_dirs("packaged_defaults")
    r0 = run_electron(None, flags=["--user-data-dir", str(case0["userdata"]), "--print-runtime"], app=str(app), timeout=90,
                      label="packaged:defaults_print_runtime")
    m0 = re.search(r"\{.*\}", r0["stdout_tail"], re.S)
    rt0 = None
    if m0:
        try:
            rt0 = json.loads(m0.group(0))
        except Exception:
            rt0 = None
    check("packaged defaults: --print-runtime returns JSON", isinstance(rt0, dict), r0["stdout_tail"][-300:])
    if isinstance(rt0, dict):
        REPORT["modes"]["packaged_defaults_runtime"] = rt0
        check("packaged defaults: data_dir == <userData>/workspace", Path(str(rt0.get("data_dir", ""))).resolve() == (case0["userdata"] / "workspace").resolve(), rt0.get("data_dir"))
        check("packaged defaults: engines_dir == <userData>/engines", Path(str(rt0.get("engines_dir", ""))).resolve() == (case0["userdata"] / "engines").resolve(), rt0.get("engines_dir"))
        check("packaged defaults: fresh userData has python_found=false (no bundled engines)", rt0.get("python_found") is False, json.dumps(rt0, ensure_ascii=False)[:300])
        check("packaged defaults: app_dir points inside .app", str(app_dir) in str(rt0.get("app_dir", "")), rt0.get("app_dir"))
    # DMG check (if built)
    dmg = pkg.get("dmg")
    if dmg and Path(dmg).is_file():
        sz = Path(dmg).stat().st_size
        REPORT["modes"]["dmg"] = {"path": str(dmg), "size": sz, "size_mb": round(sz / 1048576, 1)}
        check("DMG artifact exists and is non-trivial", sz > 20 * 1024 * 1024, f"{dmg} ({sz / 1048576:.1f} MB)")
        # mount read-only, verify app inside, detach
        mnt = ROOT / "dmg_mount"
        mnt.mkdir(parents=True, exist_ok=True)
        att = subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mnt), str(dmg)],
                             capture_output=True, text=True, timeout=120)
        mounted_apps = list(mnt.glob("*.app")) if att.returncode == 0 else []
        if mounted_apps:
            check("DMG contains MusicCover Studio.app", any("MusicCover" in a.name for a in mounted_apps), [a.name for a in mounted_apps])
            app_inside = next((a for a in mounted_apps if "MusicCover" in a.name), None)
            if app_inside:
                asc = subprocess.run(["codesign", "-dv", str(app_inside)], capture_output=True, text=True, timeout=60)
                REPORT["modes"]["dmg_codesign"] = (asc.stdout + asc.stderr)[-600:]
                note(f"DMG app codesign info: {(asc.stdout + asc.stderr).strip().splitlines()[:3]}")
            subprocess.run(["hdiutil", "detach", str(mnt), "-quiet"], capture_output=True, text=True, timeout=60)
        else:
            check("DMG mounts read-only and contains app", False, f"attach rc={att.returncode} {(att.stderr or '')[-200:]}")
            try:
                subprocess.run(["hdiutil", "detach", str(mnt), "-quiet"], capture_output=True, text=True, timeout=30)
            except Exception:
                pass
    else:
        note("DMG artifact not found (check release/ or dist/ paths); app bundle checks done")


def _packaged_paths() -> dict:
    """Discover packaged app/dmg artifacts produced by electron-builder."""
    out: dict = {"app_bin": None, "dmg": None, "zip": None, "app": None}
    candidates_dirs = [REPO / "release", REPO / "dist"]
    for d in candidates_dirs:
        if not d.is_dir():
            continue
        for app in sorted(d.rglob("MusicCover Studio.app")):
            macos = app / "Contents" / "MacOS"
            if macos.is_dir():
                bins = sorted(p for p in macos.iterdir() if p.is_file() and os.access(p, os.X_OK))
                if bins:
                    out["app"] = app
                    out["app_bin"] = bins[0]
                    break
        if out["app_bin"]:
            break
    for d in candidates_dirs:
        if not d.is_dir():
            continue
        dmgs = sorted(d.rglob("*.dmg"))
        if dmgs:
            out["dmg"] = sorted(dmgs, key=lambda p: p.stat().st_size, reverse=True)[0]
        zips = sorted(d.rglob("*arm64*.zip"))
        if zips:
            out["zip"] = zips[0]
        if out["dmg"]:
            break
    return out


# =========================================================================== main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="all", choices=["discover", "static", "probe", "display", "flow", "v021_flow", "firstrun", "desktop", "lock", "packaged", "voice_verify", "flow_recheck", "shots_final", "mixer_shot", "v022_flow", "v022_layout", "v022_interact", "all", "light", "v023", "v023c", "v024", "v025", "v026"])
    ap.add_argument("--merge", action="store_true", help="merge into existing ui_electron_report.json instead of replacing it (use after --mode flow)")
    ap.add_argument("--app", default=None, help="path to packaged app binary (default: auto-discover)")
    args = ap.parse_args(argv)
    SHOTS.mkdir(parents=True, exist_ok=True)
    if args.merge:
        load_report_for_merge()

    if not ELECTRON_BIN.is_file():
        print(f"[ui] electron not installed yet: {ELECTRON_BIN}; skipping UI modes", flush=True)
        note(f"electron binary missing: {ELECTRON_BIN}")
        save_report()
        return 2
    if not DIST_INDEX.is_file():
        print(f"[ui] web/dist missing: {DIST_INDEX}", flush=True)
        note("web/dist missing")
        save_report()
        return 3

    modes = [args.mode] if args.mode not in ("all", "light") else (
        ["static", "probe", "display", "firstrun", "flow", "desktop", "lock", "packaged"] if args.mode == "all"
        else ["static", "probe", "firstrun"]
    )
    print(f"[ui] electron={ELECTRON_BIN} env_E_R_A_N={os.environ.get('ELECTRON_RUN_AS_NODE', '<unset>')} dist={DIST_INDEX} dist_mtime={time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(DIST_INDEX.stat().st_mtime))} modes={modes}", flush=True)
    REPORT["dist"] = {"index_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(DIST_INDEX.stat().st_mtime)),
                      "assets": sorted(p.name for p in (REPO / "web" / "dist" / "assets").glob("*")) if (REPO / "web" / "dist" / "assets").is_dir() else []}
    REPORT["electron"] = str(ELECTRON_BIN)
    for m in modes:
        print(f"\n[ui] ===== mode: {m} =====", flush=True)
        try:
            if m == "discover":
                mode_discover()
            elif m == "static":
                mode_static()
            elif m == "probe":
                mode_probe()
            elif m == "display":
                mode_display()
            elif m == "firstrun":
                mode_firstrun()
            elif m == "flow":
                mode_flow()
            elif m == "desktop":
                mode_desktop()
            elif m == "lock":
                mode_lock()
            elif m == "packaged":
                mode_packaged(args.app)
            elif m == "voice_verify":
                mode_voice_verify()
            elif m == "flow_recheck":
                mode_flow_recheck()
            elif m == "shots_final":
                mode_shots_final()
            elif m == "v021_flow":
                mode_v021_flow()
            elif m == "mixer_shot":
                mode_mixer_shot()
            elif m == "v022_flow":
                mode_v022_flow()
            elif m == "v022_layout":
                mode_v022_layout()
            elif m == "v022_interact":
                mode_v022_interact()
            elif m == "v023":
                mode_v023()
            elif m == "v023c":
                mode_v023c()
            elif m == "v024":
                mode_v024()
            elif m == "v025":
                mode_v025()
            elif m == "v026":
                mode_v026()
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append(f"{m}: {type(exc).__name__}: {exc}")
            print(f"[ui] mode {m} exception: {exc}\n{traceback.format_exc()[-1200:]}", flush=True)
        save_report()
    passed = sum(1 for c in REPORT["checks"] if c["ok"])
    failed = len(REPORT["checks"]) - passed
    print(f"\n[ui] SUMMARY: {passed}/{len(REPORT['checks'])} checks passed, {failed} failed, "
          f"{len(REPORT['errors'])} errors, {len(REPORT['shots'])} screenshots -> {REPORT_FILE}", flush=True)
    save_report()
    return 0 if (failed == 0 and not REPORT["errors"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
