#!/usr/bin/env python3
"""UI smoke + end-to-end UI-driven flow for MusicCover Studio (real pywebview window).

Usage (bridge python):
  python tests/ui_smoke.py --prep-only     # prepare a realistic UI workspace (real songs/engines)
  python tests/ui_smoke.py                 # run the pywebview window, drive UI, save screenshots
  python tests/ui_smoke.py --skip-prep     # reuse an existing prepared workspace
  python tests/ui_smoke.py --entry-only    # only run `backend/main.py --test-js tests/ui_probe.js`

Design notes (pywebview 6.2.1):
- `window.evaluate_js` does NOT await Promises: every bridge call from JS is kicked off and its
  result stored on a global (`window.__qaState`), then Python polls the global synchronously.
- Screenshots use WKWebView `takeSnapshot` (works without Screen Recording permission); a
  best-effort `screencapture -x` of the real window is also attempted.
- The page is loaded from `web/dist/index.html` exactly like `backend/main.py`; the JS API is the
  real `backend.bridge.Api` (asserted: no `__MUSICCOVER_MOCK__`, workspace matches UI workspace).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

# UI workspace root must be set before importing helpers/backend.
UI_ROOT = Path(os.environ.get("MUSIC_COVER_UI_ROOT", "/tmp/music-cover-qa/ui")).resolve()
os.environ["MUSIC_COVER_QA_ROOT"] = str(UI_ROOT)
os.environ.setdefault("MUSIC_COVER_DATA", str(UI_ROOT / "workspace"))

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import _helpers as H  # noqa: E402

OUT = REPO / "docs" / "screenshots"
UI_WS = UI_ROOT / "workspace"
READY_FILE = UI_ROOT / "ui_ready.json"
REPORT_FILE = OUT / "ui_smoke_report.json"

DEMO_NAME = "夏夜最后的烟火_75s"
FLOW_NAME = "夏夜最后的烟火_15s"
TAB_LABELS = ["素材库", "分离台", "RVC 音色", "人声训练", "混音台", "设置"]


# =========================================================================== prep
def prep(clean: bool = True) -> dict:
    """Build a realistic UI workspace cheaply by reusing artifacts from the convert/training
    test workspaces when available (demo project with separated+converted stems, test01 previews,
    a trained model), plus a fresh flow project for the UI-driven end-to-end run.

    Falls back to a full real import+separate+preview+convert prep if those artifacts are absent.
    """
    OUT.mkdir(parents=True, exist_ok=True)
    if clean and UI_ROOT.exists():
        shutil.rmtree(UI_ROOT, ignore_errors=True)
    H.setup_env()
    api = H.make_api()
    clips = H.ensure_clips()
    print(f"[prep] workspace={UI_WS} media={H.MEDIA}", flush=True)

    def run(task, params, timeout=1200, label=""):
        t0 = time.perf_counter()
        job = H.run_task(api, task, params, timeout=timeout, poll=0.5, label=label)
        print(f"[prep] {label or task}: {job.get('status')} in {time.perf_counter() - t0:.1f}s"
              + (f" error={job.get('error')}" if job.get("status") != "done" else ""), flush=True)
        if job.get("status") != "done":
            raise RuntimeError(f"prep {label or task} failed: {job.get('error')}\n{H.job_brief(job)}")
        return job

    rvc_models = Path(api.get_state()["settings"]["rvc_models_dir"])
    demo_pid = None
    trained_copied: list[str] = []

    # ---- reuse a separated+converted project from the convert test workspace as the demo project
    conv_ws = Path("/tmp/music-cover-qa/convert/workspace")
    if (conv_ws / "projects").is_dir():
        for pd in sorted((conv_ws / "projects").iterdir()):
            pj = pd / "project.json"
            if not pj.is_file():
                continue
            proj = json.loads(pj.read_text("utf-8"))
            if any(s.get("kind") == "converted" for s in proj.get("stems", [])):
                dst = UI_WS / "projects" / pd.name
                if not dst.exists():
                    shutil.copytree(pd, dst)
                proj["name"] = "夏夜最后的烟火（演示）"
                (dst / "project.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2), "utf-8")
                demo_pid = pd.name
                print(f"[prep] demo project reused from convert workspace: {pd.name} ({proj['name']})", flush=True)
                break
    # test01 model dir from convert workspace carries previews/
    src_test01 = conv_ws / "models" / "rvc" / "test01"
    if src_test01.is_dir():
        dst_test01 = rvc_models / "test01"
        shutil.rmtree(dst_test01, ignore_errors=True)
        shutil.copytree(src_test01, dst_test01)
    # trained models from the training test workspace
    train_ws = Path("/tmp/music-cover-qa/training/workspace")
    if (train_ws / "models" / "rvc").is_dir():
        for md in sorted((train_ws / "models" / "rvc").iterdir()):
            if md.is_dir() and md.name.startswith("qa_") and (md / "previews").is_dir():
                dst = rvc_models / md.name
                if not dst.exists():
                    shutil.copytree(md, dst)
                    trained_copied.append(md.name)
    # merge rvc_state.json entries (previews + active checkpoint) from those workspaces
    state_dst = UI_WS / "rvc_state.json"
    cur = json.loads(state_dst.read_text("utf-8")) if state_dst.is_file() else {}
    for sws in (conv_ws, train_ws):
        sf = sws / "rvc_state.json"
        if sf.is_file():
            try:
                data = json.loads(sf.read_text("utf-8"))
                for k, v in data.items():
                    if (rvc_models / k).is_dir():
                        cur[k] = v
            except Exception as exc:  # noqa: BLE001
                print(f"[prep] merge rvc_state {sf} failed: {exc}", flush=True)
    state_dst.write_text(json.dumps(cur, ensure_ascii=False, indent=2), "utf-8")

    # ---- flow project: a fresh 15s Chinese-named clip, imported only (UI drives separate -> RVC -> mix)
    flow_clip = H.make_clip(clips["short_15"], H.MEDIA / f"{FLOW_NAME}.mp3", 0, 15, fmt="mp3")
    jb = run("import", {"paths": [str(flow_clip)]}, label="import flow")
    flow_pid = jb["result"]["project_ids"][0]

    # ---- fallback: no reusable demo project -> build it for real (25s clip, full default flow)
    if demo_pid is None:
        print("[prep] no reusable converted project; building demo project for real...", flush=True)
        demo_clip = H.make_clip(clips["short_25"], H.MEDIA / f"{DEMO_NAME}.mp3", 0, 25, fmt="mp3")
        ja = run("import", {"paths": [str(demo_clip)]}, label="import demo")
        demo_pid = ja["result"]["project_ids"][0]
        run("separate", {"project_id": demo_pid, "options": {"vocal_model": "hq3", "dereverb": True,
                                                             "denoise": True, "multi_singer": False}},
            label="separate demo (hq3+dereverb+denoise)")
        st = api.get_state()
        demo = next(p for p in st["projects"] if p["id"] == demo_pid)
        voc = next(s for s in demo["stems"] if s["kind"] == "vocals")
        run("preview_checkpoints", {"model_id": "test01", "project_id": demo_pid, "stem_id": voc["id"]},
            timeout=600, label="preview test01")
        run("convert", {"project_id": demo_pid, "stem_ids": [voc["id"]], "model_id": "test01",
                        "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"},
            timeout=1200, label="convert demo with test01")

    api.set_active_project(demo_pid)
    st = api.get_state()
    ready = {
        "workspace": str(UI_WS),
        "demo_pid": demo_pid,
        "flow_pid": flow_pid,
        "demo_name": "夏夜最后的烟火（演示）",
        "flow_name": FLOW_NAME,
        "trained_models": trained_copied,
        "projects": [{"id": p["id"], "name": p["name"], "state": p["state"], "stems": [s["kind"] for s in p["stems"]]}
                     for p in st["projects"]],
        "models": [m["id"] for m in st["models"]],
        "deps": [d["id"] for d in st["deps"]],
    }
    READY_FILE.write_text(json.dumps(ready, ensure_ascii=False, indent=2), "utf-8")
    print("[prep] READY: " + json.dumps(ready, ensure_ascii=False), flush=True)
    return ready


# =========================================================================== snapshot util
class Shooter:
    """Saves WKWebView snapshots (no Screen Recording permission needed) + optional screencapture."""

    def __init__(self):
        self.saved: list[str] = []
        self.notes: list[str] = []

    def snap_webview(self, win, name: str) -> bool:
        try:
            from webview.platforms.cocoa import BrowserView
            import AppKit
            import threading
            # the BrowserView instance may not have its WKWebView attached yet right after start
            wv = None
            for _ in range(60):
                for inst in list(BrowserView.instances.values()):
                    cand = getattr(inst, "webview", None)
                    if cand is not None:
                        wv = cand
                        break
                if wv is not None:
                    break
                time.sleep(0.25)
            if wv is None:
                self.notes.append(f"{name}: no BrowserView.webview instance")
                return False
            ev = threading.Event()
            holder: dict = {}

            def handler(image, error):
                holder["image"] = image
                holder["error"] = error
                ev.set()

            wv.takeSnapshotWithConfiguration_completionHandler_(None, handler)
            if not ev.wait(20) or holder.get("image") is None:
                self.notes.append(f"{name}: snapshot failed ({holder.get('error')})")
                return False
            tiff = holder["image"].TIFFRepresentation()
            rep = AppKit.NSBitmapImageRep.imageRepWithData_(tiff)
            data = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
            out = OUT / name
            data.writeToFile_atomically_(str(out), True)
            if out.is_file() and out.stat().st_size > 5000:
                self.saved.append(name)
                return True
            self.notes.append(f"{name}: snapshot file empty")
            return False
        except Exception as exc:  # noqa: BLE001
            self.notes.append(f"{name}: snapshot exception {type(exc).__name__}: {exc}")
            return False

    def screencapture(self, name: str) -> bool:
        if _screen_locked():
            self.notes.append(f"screencapture skipped ({name}): screen is locked (CGSSessionScreenIsLocked=true); "
                              f"WKWebView takeSnapshot is used instead")
            return False
        out = OUT / name
        try:
            proc = subprocess.run(["screencapture", "-x", str(out)], capture_output=True, text=True, timeout=20)
            if proc.returncode == 0 and out.is_file() and out.stat().st_size > 10_000:
                self.saved.append(name)
                return True
            self.notes.append(f"screencapture failed: rc={proc.returncode} {proc.stderr.strip()[:120]}")
        except Exception as exc:  # noqa: BLE001
            self.notes.append(f"screencapture exception: {exc}")
        return False


def _screen_locked() -> bool:
    """macOS: detect locked screen via ioreg (screencapture returns a black lockscreen image when locked)."""
    if sys.platform != "darwin":
        return False
    try:
        import plistlib
        proc = subprocess.run(["ioreg", "-n", "Root", "-d1", "-a"], capture_output=True, timeout=10)
        data = plistlib.loads(proc.stdout)
        return "CGSSessionScreenIsLocked" in str(data)
    except Exception:
        return False


# =========================================================================== JS snippets
JS_HOOK_ERRORS = r"""
(() => {
  if (window.__qaHook) return 'already';
  window.__qaHook = true;
  window.__qaErrors = [];
  // The screen may be locked during automated runs: WebKit pauses rAF and CSS transitions then,
  // which stalls Vue <Transition mode="out-in"> page switches. Drive rAF with timers and make
  // transitions instant so page components mount deterministically (test-side only; no repo change).
  try {
    window.requestAnimationFrame = (cb) => setTimeout(() => cb(performance.now()), 16);
    window.cancelAnimationFrame = (id) => clearTimeout(id);
    const st = document.createElement('style');
    st.id = 'qa-no-transition';
    // `animation: none` (not just 0s duration) so entrance animations with fill-mode:both cannot
    // leave content stuck at opacity:0 while rAF is paused (locked screen / hidden window).
    st.textContent = '*, *::before, *::after { animation: none !important; transition: none !important; }';
    (document.head || document.documentElement).appendChild(st);
  } catch (e) {}
  window.addEventListener('error', (e) => {
    window.__qaErrors.push('error: ' + (e.message || e.type) + ' @' + (e.filename || '') + ':' + (e.lineno || 0));
  });
  window.addEventListener('unhandledrejection', (e) => {
    const r = e.reason;
    window.__qaErrors.push('unhandledrejection: ' + String((r && (r.message || r)) || r));
  });
  const oe = console.error;
  console.error = function (...a) {
    try { window.__qaErrors.push('console.error: ' + a.map((x) => { try { return typeof x === 'string' ? x : JSON.stringify(x); } catch (_) { return String(x); } }).join(' ')); } catch (_) {}
    oe.apply(console, a);
  };
  return 'hooked';
})()
"""

JS_CLICK_NAV = r"""
(() => {
  const label = %s;
  const items = [...document.querySelectorAll('nav .nav-item')];
  const el = items.find((e) => (e.innerText || '').includes(label));
  if (!el) return JSON.stringify({ok: false, labels: items.map((e) => (e.innerText || '').trim())});
  el.click();
  return JSON.stringify({ok: true, hash: location.hash});
})()
"""

JS_PAGE_INFO = r"""
(() => {
  const main = document.querySelector('main.content') || document.body;
  const text = (main.innerText || '').replace(/\s+/g, ' ').trim();
  const nav = [...document.querySelectorAll('nav .nav-item')].map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim());
  const active = [...document.querySelectorAll('nav .nav-item.active')].map((e) => (e.innerText || '').trim());
  return JSON.stringify({
    hash: location.hash,
    active,
    nav,
    title: document.title,
    len: text.length,
    text: text.slice(0, 1600),
    canvases: document.querySelectorAll('canvas').length,
    buttons: [...main.querySelectorAll('button')].map((b) => (b.innerText || '').replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 40),
    selects: [...main.querySelectorAll('select')].map((s) => ({id: s.id, value: s.value, options: [...s.options].map((o) => o.value)})),
    errors: window.__qaErrors || [],
  });
})()
"""

JS_STATE_FETCH = r"""
(() => {
  window.__qaState = null; window.__qaStateErr = null;
  try {
    window.pywebview.api.get_state().then((s) => { window.__qaState = s; }).catch((e) => { window.__qaStateErr = String(e); });
    return 'called';
  } catch (e) { window.__qaStateErr = String(e); return 'threw'; }
})()
"""

JS_STATE_READ = r"""
JSON.stringify({state: window.__qaState, err: window.__qaStateErr,
  mock: !!window.__MUSICCOVER_MOCK__, hasApi: !!(window.pywebview && window.pywebview.api),
  workspace: window.__qaState ? window.__qaState.workspace : null})
"""


def js_json(win, code: str):
    """Evaluate JS expected to return a JSON string; return parsed object (or raw)."""
    res = win.evaluate_js(code)
    if isinstance(res, str):
        try:
            return json.loads(res)
        except Exception:
            return res
    return res


# =========================================================================== UI run
def run_ui(skip_prep: bool = False, display_only: bool = False) -> dict:
    import webview
    from backend.bridge import Api

    OUT.mkdir(parents=True, exist_ok=True)
    if not skip_prep or not READY_FILE.is_file():
        ready = prep(clean=True)
    else:
        ready = json.loads(READY_FILE.read_text("utf-8"))
    demo_pid, flow_pid = ready["demo_pid"], ready["flow_pid"]
    demo_name = ready["demo_name"]
    flow_name = ready["flow_name"]
    api = Api()
    ws = H.WORKSPACE
    dist = REPO / "web" / "dist" / "index.html"
    if not dist.is_file():
        raise RuntimeError(f"web/dist not built: {dist}")

    report: dict = {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "screen_locked": _screen_locked(),
        "env": {"workspace": str(ws), "platform": sys.platform, "python": sys.executable,
                "dist": str(dist), "dist_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(dist.stat().st_mtime))},
        "ready": ready,
        "display_only": bool(display_only),
        "checks": [],
        "tabs": [],
        "errors": [],
        "shots": [],
        "notes": [],
    }

    def check(name: str, ok: bool, detail="") -> bool:
        report["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:800]})
        print(f"[ui] {'PASS' if ok else 'FAIL'} {name}" + (f" :: {str(detail)[:240]}" if detail and not ok else ""), flush=True)
        return bool(ok)

    shooter = Shooter()
    win = webview.create_window(
        "MusicCover Studio", url=str(dist), js_api=api,
        width=1440, height=920, min_size=(1120, 720),
        background_color="#0b0e14", text_select=True, confirm_close=False,
    )

    def driver():
        try:
            _drive(win, api, shooter, report, check, ready, demo_pid, flow_pid, demo_name, flow_name, ws, display_only)
        except Exception as exc:  # noqa: BLE001
            report["errors"].append(f"driver exception: {type(exc).__name__}: {exc}\n{traceback.format_exc()[-2000:]}")
            print(f"[ui] DRIVER EXCEPTION: {exc}\n{traceback.format_exc()[-1200:]}", flush=True)
        finally:
            report["shots"] = shooter.saved
            report["notes"] += shooter.notes
            try:
                REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), "utf-8")
            except Exception as exc:  # noqa: BLE001
                print(f"[ui] failed to write report: {exc}", flush=True)
            try:
                win.destroy()
            except Exception:
                pass

    webview.start(func=driver, debug=False, private_mode=False,
                  storage_path=str(ws / "webview"), http_server=False)
    # after window closed: entry smoke via backend/main.py --test-js
    entry = entry_smoke(ws)
    report["entry_smoke"] = entry
    lock_res = lock_smoke(ws)
    report["single_instance_lock"] = lock_res
    try:
        REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), "utf-8")
    except Exception:
        pass
    return report


def _poll_js(win, code: str, predicate, timeout: float = 20.0, interval: float = 0.2):
    """Poll a JSON-returning JS snippet until predicate(value) is truthy."""
    t0 = time.perf_counter()
    last = None
    while time.perf_counter() - t0 < timeout:
        try:
            last = js_json(win, code)
        except Exception as exc:  # noqa: BLE001
            last = {"_exc": str(exc)}
        try:
            if predicate(last):
                return last
        except Exception:
            pass
        time.sleep(interval)
    return last


def _drive(win, api, shooter, report, check, ready, demo_pid, flow_pid, demo_name, flow_name, ws, display_only=False):
    def js(code):
        return win.evaluate_js(code)

    def poll_js(code, predicate, timeout=20.0):
        return _poll_js(win, code, predicate, timeout=timeout)

    # ---- 1. wait for page + bridge ready (handle pywebview bridge-injection race:
    #         if the UI shows its "无法读取工作区状态 / 重试读取" screen, click retry and wait)
    def _ready(v):
        return isinstance(v, dict) and v.get("len", 0) > 80 and len(v.get("nav") or []) >= 6

    info = poll_js(JS_PAGE_INFO, _ready, timeout=15)
    for attempt in range(4):
        if _ready(info):
            break
        retry = js_json(win, r"""
        (() => {
          const btns = [...document.querySelectorAll('button')];
          const b = btns.find((x) => /重试/.test(x.innerText || ''));
          if (b) { b.click(); return JSON.stringify({clicked: true, text: (b.innerText || '').trim()}); }
          return JSON.stringify({clicked: false, body: (document.body.innerText || '').slice(0, 260)});
        })()
        """)
        report["notes"].append(f"page not ready (attempt {attempt + 1}); retry: {json.dumps(retry, ensure_ascii=False)[:240]}")
        print(f"[ui] page not ready; retry attempt {attempt + 1}: {json.dumps(retry, ensure_ascii=False)[:200]}", flush=True)
        info = poll_js(JS_PAGE_INFO, _ready, timeout=25)
    check("page loaded (nav >= 6, content rendered)", isinstance(info, dict) and len(info.get("nav") or []) >= 6,
          json.dumps(info, ensure_ascii=False)[:500] if isinstance(info, dict) else repr(info))
    nav_labels = [x for x in (info.get("nav") or [])]
    joined = " | ".join(nav_labels)
    for label in TAB_LABELS:
        check(f"nav tab present: {label}", label in joined, joined)
    ok_pywebview = js("Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api.get_state === 'function')")
    check("real pywebview bridge present (window.pywebview.api)", bool(ok_pywebview))
    mock_flag = js("Boolean(window.__MUSICCOVER_MOCK__)")
    check("NOT running against the dev mock (no __MUSICCOVER_MOCK__)", not bool(mock_flag))
    js(JS_HOOK_ERRORS)

    # ---- 2. real state through JS bridge == Python bridge state
    js(JS_STATE_FETCH)
    st_obj = poll_js(JS_STATE_READ, lambda v: isinstance(v, dict) and (v.get("state") or v.get("err")), timeout=30)
    js_state = (st_obj or {}).get("state") if isinstance(st_obj, dict) else None
    py_state = api.get_state()
    check("JS get_state() resolved through pywebview", isinstance(js_state, dict) and not (st_obj or {}).get("err"),
          str((st_obj or {}).get("err"))[:300])
    if isinstance(js_state, dict):
        check("JS state.workspace == UI workspace", js_state.get("workspace") == str(ws), f"{js_state.get('workspace')} vs {ws}")
        check("JS state matches Python state (projects/models/tasks)",
              js_state.get("projects") == py_state.get("projects")
              and js_state.get("models") == py_state.get("models")
              and js_state.get("tasks") == py_state.get("tasks"),
              f"js projects={len(js_state.get('projects', []))} models={len(js_state.get('models', []))} "
              f"py projects={len(py_state.get('projects', []))} models={len(py_state.get('models', []))}")
        report["state_compare"] = {
            "workspace": js_state.get("workspace"),
            "projects": [p.get("id") for p in js_state.get("projects", [])],
            "models": [m.get("id") for m in js_state.get("models", [])],
            "tasks": js_state.get("tasks"),
            "deps": [d.get("id") for d in js_state.get("deps", [])],
            "engines": {k: v.get("ok") for k, v in (js_state.get("engines") or {}).items()},
            "active_project_id": js_state.get("active_project_id"),
        }

    # ---- 3. walk all six tabs, snapshot each, check expected content
    expectations = {
        "素材库": [demo_name, flow_name, "开始分离", "当前项目", "合法"],
        "分离台": ["伴奏", "人声"],
        "RVC 音色": ["test01", "转换"],
        "人声训练": ["训练"] + list(ready.get("trained_models") or []),
        "混音台": ["导出混音"],
        "设置": ["UVR", "RVC", "工作目录"],
    }
    tab_snaps = {"素材库": "01-library.png", "分离台": "02-separate.png", "RVC 音色": "03-rvc.png",
                 "人声训练": "04-train.png", "混音台": "05-mixer.png", "设置": "06-settings.png"}
    for label in TAB_LABELS:
        r = js_json(win, JS_CLICK_NAV % json.dumps(label, ensure_ascii=False))
        clicked = isinstance(r, dict) and r.get("ok")
        page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and label in " ".join(v.get("active") or [])
                       and v.get("len", 0) > 100, timeout=15)
        page_info = page if isinstance(page, dict) else {}
        text = page_info.get("text", "")
        missing = [t for t in expectations.get(label, []) if t not in text]
        check(f"tab switch: {label}", clicked and label in " ".join(page_info.get("active") or []),
              json.dumps({"click": r, "active": page_info.get("active")}, ensure_ascii=False))
        check(f"tab content: {label} shows expected data", not missing,
              f"missing={missing}; text={text[:400]}")
        # let async page data settle before the screenshot (audio payloads / waveforms / previews)
        if label == "混音台":
            poll_js(r"""
            (() => {
              const b = [...document.querySelectorAll('main.content button')].find((x) => /导出混音/.test(x.innerText || ''));
              const t = (document.querySelector('main.content')?.innerText || '');
              return JSON.stringify({ready: !!(b && !b.disabled), loading: t.includes('正在加载音频'),
                canvases: document.querySelectorAll('main.content canvas').length});
            })()
            """, lambda v: isinstance(v, dict) and v.get("ready"), timeout=35)
            time.sleep(0.8)
        else:
            time.sleep(2.0)
        snap = tab_snaps[label]
        ok_snap = shooter.snap_webview(win, snap)
        check(f"screenshot: {snap}", ok_snap, "; ".join(shooter.notes[-2:]))
        report["tabs"].append({"label": label, "snap": snap, "hash": page_info.get("hash"),
                               "active": page_info.get("active"), "len": page_info.get("len"),
                               "canvases": page_info.get("canvases"),
                               "buttons": page_info.get("buttons", [])[:16],
                               "selects": page_info.get("selects", []),
                               "text_head": text[:500]})
        if label == "设置":
            # engine states rendered
            st_eng = (page_info.get("text") or "")
            check("settings shows UVR/RVC/diarization status", all(k in st_eng for k in ("UVR", "RVC", "多人声")), st_eng[:300])
        if label == "人声训练":
            report["train_page_text"] = text[:1200]

    # ---- 4. UI-driven flow: Library -> Separate -> RVC -> Mixer -> Export on the flow project
    # (skipped in --display-only mode: it avoids the UVR separate + RVC convert MPS steps)
    if display_only:
        report["flow"] = {"skipped": True, "note": "display-only run: UVR/RVC/export flow skipped"}
    else:
        # ---- 4. UI-driven flow: Library -> Separate -> RVC -> Mixer -> Export on the flow project
        flow = {"steps": []}

        def step(name, ok, detail=""):
            flow["steps"].append({"step": name, "ok": bool(ok), "detail": str(detail)[:600]})
            return check(f"UI flow: {name}", ok, detail)

        # 4a. library: click "开始分离" on the flow project card
        js(JS_CLICK_NAV % json.dumps("素材库", ensure_ascii=False))
        poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and "素材库" in " ".join(v.get("active") or []), timeout=10)
        click_card = js_json(win, r"""
        (() => {
          const name = %s;
          const cards = [...document.querySelectorAll('.project-card')];
          const card = cards.find((c) => (c.querySelector('.pc-title')?.textContent || '').includes(name));
          if (!card) return JSON.stringify({ok: false, err: 'card not found', titles: cards.map((c) => c.querySelector('.pc-title')?.textContent)});
          const btn = [...card.querySelectorAll('button')].find((b) => (b.innerText || '').includes('开始分离'));
          if (!btn) return JSON.stringify({ok: false, err: 'no start button', btns: [...card.querySelectorAll('button')].map((b) => b.innerText.trim())});
          btn.click();
          return JSON.stringify({ok: true, name: card.querySelector('.pc-title')?.textContent});
        })()
        """ % json.dumps(flow_name, ensure_ascii=False))
        step("library: click '开始分离' on flow project", isinstance(click_card, dict) and click_card.get("ok"), click_card)
        page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and "分离台" in " ".join(v.get("active") or [])
                       and flow_name in (v.get("text") or ""), timeout=15)
        step("navigated to 分离台 with flow project active",
             isinstance(page, dict) and "分离台" in " ".join(page.get("active") or []) and flow_name in page.get("text", ""),
             (page or {}).get("active") if isinstance(page, dict) else page)

        # 4b. separate page: click start; watch real jobs from Python side
        before_jobs = {j["id"] for j in api.jobs(50)}
        click_sep = js_json(win, r"""
        (() => {
          const btns = [...document.querySelectorAll('main.content button')];
          const b = btns.find((x) => /开始分离|重新分离/.test(x.innerText || ''));
          if (!b) return JSON.stringify({ok: false, err: 'start button not found', btns: btns.map((x) => (x.innerText || '').trim()).filter(Boolean)});
          if (b.disabled) return JSON.stringify({ok: false, err: 'start button disabled', title: b.title});
          b.click();
          return JSON.stringify({ok: true, text: (b.innerText || '').trim()});
        })()
        """)
        step("separate page: click 开始分离", isinstance(click_sep, dict) and click_sep.get("ok"), click_sep)
        sep_job = _wait_new_job(api, before_jobs, "separate", timeout=60, report=report)
        if sep_job:
            done = H.wait_job(api, sep_job["id"], timeout=900, poll=0.5, label="ui:separate")
            step("UI-submitted separate job completed", done.get("status") == "done", done.get("error") or f"{done.get('_elapsed')}s")
            # wait for UI to refresh and show stems
            page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and "伴奏" in (v.get("text") or "")
                           and "人声" in (v.get("text") or "") and ("重新分离" in (v.get("text") or "")
                           or "已分离" in (v.get("text") or "") or v.get("canvases", 0) >= 2), timeout=40)
            step("separate page refreshed with 伴奏 + 人声 stems",
                 isinstance(page, dict) and "伴奏" in page.get("text", "") and "人声" in page.get("text", ""),
                 (page or {}).get("text", "")[:300] if isinstance(page, dict) else page)
            shooter.snap_webview(win, "07-flow-separated.png")
            p = next((x for x in api.get_state()["projects"] if x["id"] == flow_pid), None)
            step("flow project state == separated with 2 stems (Python check)",
                 bool(p and p.get("state") == "separated" and len(p.get("stems", [])) >= 2),
                 f"state={p.get('state') if p else None} stems={[s['kind'] for s in (p or {}).get('stems', [])]}")
        else:
            step("separate job appeared after clicking 开始分离", False, "no separate job observed within 60s")

        # 4c. RVC page: select test01 + checkpoint, convert
        js(JS_CLICK_NAV % json.dumps("RVC 音色", ensure_ascii=False))
        page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and "RVC 音色" in " ".join(v.get("active") or [])
                       and v.get("selects"), timeout=15)
        set_model = js_json(win, r"""
        (() => {
          const s = document.querySelector('#rvc-model');
          if (!s) return JSON.stringify({ok: false, err: 'no #rvc-model', html: (document.querySelector('main.content')?.innerText || '').slice(0, 300)});
          const opt = [...s.options].find((o) => o.value === 'test01');
          if (!opt) return JSON.stringify({ok: false, err: 'test01 option missing', opts: [...s.options].map((o) => o.value)});
          s.value = 'test01';
          s.dispatchEvent(new Event('change', {bubbles: true}));
          return JSON.stringify({ok: true, title: s.title});
        })()
        """)
        step("RVC page: select model test01", isinstance(set_model, dict) and set_model.get("ok"), set_model)
        time.sleep(0.6)
        set_ckpt = js_json(win, r"""
        (() => {
          const s = document.querySelector('#rvc-ckpt');
          if (!s) return JSON.stringify({ok: false, err: 'no #rvc-ckpt'});
          if (!s.value && s.options.length) {
            s.value = s.options[0].value;
            s.dispatchEvent(new Event('change', {bubbles: true}));
          }
          return JSON.stringify({ok: true, value: s.value, opts: [...s.options].map((o) => o.value)});
        })()
        """)
        step("RVC page: checkpoint selected", isinstance(set_ckpt, dict) and set_ckpt.get("ok"), set_ckpt)
        # ensure all vocal stems selected
        js(r"""(() => { const b = [...document.querySelectorAll('main.content button')].find((x) => (x.innerText || '').trim() === '全选'); if (b) b.click(); return 'ok'; })()""")
        time.sleep(0.5)
        before_jobs = {j["id"] for j in api.jobs(50)}
        click_conv = js_json(win, r"""
        (() => {
          const btns = [...document.querySelectorAll('main.content button')];
          const b = btns.find((x) => /转换为所选音色/.test(x.innerText || ''));
          if (!b) return JSON.stringify({ok: false, err: 'convert button not found', btns: btns.map((x) => (x.innerText || '').trim()).filter(Boolean)});
          if (b.disabled) return JSON.stringify({ok: false, err: 'convert button disabled', title: b.title, text: (b.innerText || '').trim()});
          b.click();
          return JSON.stringify({ok: true, text: (b.innerText || '').trim()});
        })()
        """)
        step("RVC page: click 转换为所选音色", isinstance(click_conv, dict) and click_conv.get("ok"), click_conv)
        conv_job = _wait_new_job(api, before_jobs, "convert", timeout=90, report=report)
        if conv_job:
            done = H.wait_job(api, conv_job["id"], timeout=900, poll=0.5, label="ui:convert")
            step("UI-submitted convert job completed", done.get("status") == "done", done.get("error") or f"{done.get('_elapsed')}s")
            page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and ("已生成" in (v.get("text") or "")
                           or "转换轨" in (v.get("text") or "")), timeout=40)
            step("RVC page refreshed with converted stem",
                 isinstance(page, dict) and ("已生成" in page.get("text", "") or "转换轨" in page.get("text", "")),
                 (page or {}).get("text", "")[:300] if isinstance(page, dict) else page)
            shooter.snap_webview(win, "08-flow-converted.png")
            p = next((x for x in api.get_state()["projects"] if x["id"] == flow_pid), None)
            step("flow project has converted stem (Python check)",
                 bool(p and any(s["kind"] == "converted" for s in p.get("stems", []))),
                 [s["kind"] for s in (p or {}).get("stems", [])])
        else:
            step("convert job appeared after clicking 转换为所选音色", False, "no convert job observed within 90s")

        # 4d. Mixer: wait for tracks & audio load, click export, verify
        js(JS_CLICK_NAV % json.dumps("混音台", ensure_ascii=False))
        page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and "混音台" in " ".join(v.get("active") or [])
                       and "导出混音" in (v.get("text") or ""), timeout=20)
        step("navigated to 混音台 with tracks", isinstance(page, dict) and "导出混音" in page.get("text", ""),
             (page or {}).get("text", "")[:300] if isinstance(page, dict) else page)
        # wait until export button enabled (audio payloads loaded)
        ready_export = poll_js(r"""
        (() => {
          const b = [...document.querySelectorAll('main.content button')].find((x) => /导出混音/.test(x.innerText || ''));
          if (!b) return JSON.stringify({ready: false, why: 'no button'});
          return JSON.stringify({ready: !b.disabled, text: (b.innerText || '').trim(), title: b.title,
            canvases: document.querySelectorAll('canvas').length,
            loading: (document.querySelector('main.content')?.innerText || '').includes('正在加载音频')});
        })()
        """, lambda v: isinstance(v, dict) and v.get("ready"), timeout=60)
        step("mixer: export button enabled (audio tracks loaded)",
             isinstance(ready_export, dict) and ready_export.get("ready"), ready_export)
        before_jobs = {j["id"] for j in api.jobs(50)}
        click_exp = js_json(win, r"""
        (() => {
          const b = [...document.querySelectorAll('main.content button')].find((x) => /导出混音/.test(x.innerText || ''));
          if (!b) return JSON.stringify({ok: false, err: 'export button not found'});
          if (b.disabled) return JSON.stringify({ok: false, err: 'export button disabled', title: b.title});
          b.click();
          return JSON.stringify({ok: true, text: (b.innerText || '').trim()});
        })()
        """)
        step("mixer: click 导出混音", isinstance(click_exp, dict) and click_exp.get("ok"), click_exp)
        exp_job = _wait_new_job(api, before_jobs, "export_mix", timeout=60, report=report)
        if exp_job:
            done = H.wait_job(api, exp_job["id"], timeout=300, poll=0.4, label="ui:export_mix")
            step("UI-submitted export_mix job completed", done.get("status") == "done", done.get("error") or f"{done.get('_elapsed')}s")
            res = done.get("result") or {}
            p = next((x for x in api.get_state()["projects"] if x["id"] == flow_pid), None)
            exp_path = Path(res.get("path") or "")
            step("exported WAV exists inside project exports/", exp_path.is_file() and exp_path.parent.name == "exports",
                 f"path={exp_path} exists={exp_path.is_file()} rel={res.get('rel')}")
            page = poll_js(JS_PAGE_INFO, lambda v: isinstance(v, dict) and ("导出完成" in (v.get("text") or "")
                           or "export-result" in (v.get("text") or "")), timeout=30)
            has_anchor = bool(js("Boolean(document.querySelector('#export-result-anchor'))"))
            step("mixer UI shows 导出完成 result", has_anchor or (isinstance(page, dict) and "导出完成" in page.get("text", "")),
                 f"anchor={has_anchor} text={(page or {}).get('text', '')[:300] if isinstance(page, dict) else page}")
            step("export duration ~15s", abs(float(res.get("duration") or 0) - 15.0) < 1.2, res.get("duration"))
            shooter.snap_webview(win, "09-flow-exported.png")
            flow["export"] = {"rel": res.get("rel"), "path": str(exp_path), "duration": res.get("duration"),
                              "size": exp_path.stat().st_size if exp_path.is_file() else 0}
        else:
            step("export_mix job appeared after clicking 导出混音", False, "no export_mix job observed within 60s")

        # ---- 5. UI flow result state check (active project is flow project)
        st = api.get_state()
        flow_state = next((x for x in st["projects"] if x["id"] == flow_pid), None)
        flow["final_project"] = {
            "id": flow_pid, "state": flow_state.get("state") if flow_state else None,
            "stems": [s["kind"] for s in (flow_state or {}).get("stems", [])],
        }
        report["flow"] = flow

    # ---- 6. errors after interactions
    errs = js("JSON.stringify(window.__qaErrors || [])")
    try:
        errs = json.loads(errs) if isinstance(errs, str) else errs
    except Exception:
        errs = [str(errs)]
    report["errors"] += [str(e) for e in (errs or [])]
    real_errs = [e for e in (errs or []) if not any(benign in str(e) for benign in (
        "NotAllowedError", "The user aborted a request", "play() failed", "AbortError"))]
    check("no JS runtime/console errors during UI interactions", not real_errs, json.dumps(real_errs[:8], ensure_ascii=False))

    # ---- 7. 1280x800 responsiveness
    try:
        win.resize(1280, 800)
        time.sleep(1.2)
        resp = js_json(win, r"""
        (() => {
          const nav = [...document.querySelectorAll('nav .nav-item')].filter((e) => e.offsetParent !== null).length;
          return JSON.stringify({w: window.innerWidth, h: window.innerHeight,
            scrollW: document.documentElement.scrollWidth, bodyScrollW: document.body.scrollWidth,
            navVisible: nav, hasHScroll: document.documentElement.scrollWidth > window.innerWidth + 2});
        })()
        """)
        check("1280x800: window resized, nav visible, no horizontal overflow",
              isinstance(resp, dict) and resp.get("w") == 1280 and resp.get("navVisible") == 6 and not resp.get("hasHScroll"),
              resp)
        report["responsive_1280x800"] = resp
        shooter.snap_webview(win, "10-flow-mixer-1280x800.png")
        # settings at 1280x800 as well
        js(JS_CLICK_NAV % json.dumps("设置", ensure_ascii=False))
        time.sleep(0.8)
        shooter.snap_webview(win, "11-settings-1280x800.png")
    except Exception as exc:  # noqa: BLE001
        check("1280x800 resize check", False, f"{type(exc).__name__}: {exc}")

    # ---- 8. real screen capture (best effort; may be blocked by Screen Recording permission)
    try:
        win.resize(1440, 920)
        time.sleep(0.6)
        js(JS_CLICK_NAV % json.dumps("素材库", ensure_ascii=False))
        time.sleep(0.8)
        got = shooter.screencapture("00-app-window-screencapture.png")
        report["notes"].append(f"screencapture ok={got}")
    except Exception as exc:  # noqa: BLE001
        report["notes"].append(f"screencapture exception: {exc}")

    # ---- 9. summary
    passed = sum(1 for c in report["checks"] if c["ok"])
    report["summary"] = {"checks": len(report["checks"]), "pass": passed,
                         "fail": len(report["checks"]) - passed,
                         "errors": len(report["errors"]), "shots": len(shooter.saved)}
    print(f"\n[ui] SUMMARY: {passed}/{len(report['checks'])} checks passed; {len(shooter.saved)} screenshots; "
          f"{len(report['errors'])} errors", flush=True)


def _wait_new_job(api, before_ids: set, task: str, timeout: float = 60.0, poll: float = 0.25, report=None):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        for j in api.jobs(50):
            if j["id"] not in before_ids and j.get("task") == task:
                return j
        time.sleep(poll)
    if report is not None:
        report["notes"].append(f"no new {task} job within {timeout}s; jobs={[(j['id'], j['task'], j['status']) for j in api.jobs(20)]}")
    return None


# =========================================================================== entry smoke (backend/main.py --test-js)
def entry_smoke(ws: Path) -> dict:
    """Launch the real backend/main.py entry with --test-js and verify the window + DOM."""
    js_file = TESTS_DIR / "ui_probe.js"
    env = H.bridge_env()
    env["MUSIC_COVER_DATA"] = str(ws)
    env["NO_PROXY"] = "localhost,127.0.0.1,::1"
    env["no_proxy"] = "localhost,127.0.0.1,::1"
    cmd = [str(H.BRIDGE_PY), str(REPO / "backend" / "main.py"), "--test-js", str(js_file), "--test-wait", "9"]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90, env=env, cwd=str(REPO))
        out, err, rc = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        err = (exc.stderr or "") if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", "replace")
        rc = 124
    elapsed = round(time.perf_counter() - t0, 1)
    result = None
    for line in out.splitlines():
        if line.startswith("TEST_JS_RESULT: "):
            try:
                result = json.loads(line[len("TEST_JS_RESULT: "):])
            except Exception:
                result = {"raw": line}
    # main.py prints json.dumps(evaluate_js_result); the probe itself returns a JSON string,
    # so the parsed value can be a string that needs one more decode.
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except Exception:
            result = {"raw": result}
    res = {"rc": rc, "elapsed_s": elapsed, "result": result,
           "stdout_tail": out[-1200:], "stderr_tail": err[-1200:]}
    print(f"\n[entry] main.py --test-js rc={rc} in {elapsed}s result={json.dumps(result, ensure_ascii=False)[:600] if result else None}", flush=True)
    return res


def lock_smoke(ws: Path) -> dict:
    """R-28: a second instance on the same workspace must exit 4 with a readable message.

    The current process holds the OS file lock on <workspace>/.app.lock; a fake `osascript`
    in PATH prevents the macOS modal dialog from blocking automation.
    """
    import fcntl
    ws = Path(ws)
    ws.mkdir(parents=True, exist_ok=True)
    lock_path = ws / ".app.lock"
    fh = open(lock_path, "a+")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fakebin = UI_ROOT / "fakebin"
        fakebin.mkdir(parents=True, exist_ok=True)
        fake_osascript = fakebin / "osascript"
        fake_osascript.write_text("#!/bin/sh\nexit 0\n", "utf-8")
        fake_osascript.chmod(0o755)
        env = H.bridge_env()
        env["MUSIC_COVER_DATA"] = str(ws)
        env["PATH"] = str(fakebin) + os.pathsep + env.get("PATH", "")
        env["NO_PROXY"] = "localhost,127.0.0.1,::1"
        env["no_proxy"] = "localhost,127.0.0.1,::1"
        cmd = [str(H.BRIDGE_PY), str(REPO / "backend" / "main.py"), "--test-js", str(TESTS_DIR / "ui_probe.js"), "--test-wait", "1"]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=25, env=env, cwd=str(REPO))
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            rc, out, err = 124, (exc.stdout or ""), (exc.stderr or "")
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
            if isinstance(err, bytes):
                err = err.decode("utf-8", "replace")
        elapsed = round(time.perf_counter() - t0, 2)
        ok = rc == 4 and "已经在运行" in out
        res = {"ok": ok, "rc": rc, "elapsed_s": elapsed, "stdout": out.strip()[-500:], "stderr": err.strip()[-300:]}
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            fh.close()
        except Exception:
            pass
        try:
            (ws / ".app.lock").unlink(missing_ok=True)
        except OSError:
            pass
    print(f"[lock] single-instance second launch -> rc={res['rc']} ok={res['ok']} msg={res['stdout'][:80]!r}", flush=True)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep-only", action="store_true")
    ap.add_argument("--skip-prep", action="store_true")
    ap.add_argument("--entry-only", action="store_true")
    ap.add_argument("--display-only", action="store_true", help="tabs+screenshots only; skip UVR/RVC MPS flow")
    ap.add_argument("--clean", action="store_true", default=True)
    args = ap.parse_args(argv)
    if args.prep_only:
        prep(clean=True)
        return 0
    if args.entry_only:
        ready = json.loads(READY_FILE.read_text("utf-8")) if READY_FILE.is_file() else {"workspace": str(UI_WS)}
        res = entry_smoke(Path(ready["workspace"]))
        ok = res["result"] and res["result"].get("ok")
        lock_res = lock_smoke(Path(ready["workspace"]))
        return 0 if (ok and lock_res.get("ok")) else 1
    report = run_ui(skip_prep=args.skip_prep, display_only=args.display_only)
    s = report.get("summary", {})
    entry_ok = bool(((report.get("entry_smoke") or {}).get("result") or {}).get("ok"))
    lock_ok = bool(((report.get("single_instance_lock") or {}).get("ok")))
    print(f"[ui] entry smoke ok={entry_ok}; checks {s.get('pass')}/{s.get('checks')} pass, {s.get('fail')} fail; "
          f"report -> {REPORT_FILE}", flush=True)
    return 0 if (s.get("fail", 1) == 0 and not report.get("errors") and entry_ok and lock_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
