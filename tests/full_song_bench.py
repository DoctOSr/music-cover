#!/usr/bin/env python3
"""Full-song separation benchmark (3-4 minute song) for the QA performance record.

Runs the real default pipeline (UVR hq3 + dereverb + denoise) on the full
`颜人中 - 夏夜最后的烟火.mp3` (279.6 s) in an isolated workspace, verifies the final
stems, and records stage timings to docs/screenshots/qa_timings.json.

Run alone (no other heavy UVR/training) for a clean baseline:
  /Users/music/tool/envs/uvr/bin/python tests/full_song_bench.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO = TESTS_DIR.parent
ROOT = Path(os.environ.get("MUSIC_COVER_QA_FULLSONG_ROOT", "/tmp/music-cover-qa/fullsong"))
os.environ["MUSIC_COVER_QA_ROOT"] = str(ROOT)
os.environ.setdefault("MUSIC_COVER_DATA", str(ROOT / "workspace"))
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO))

import _helpers as H  # noqa: E402

OUT_FILE = REPO / "docs" / "screenshots" / "qa_timings.json"
SONG = H.SONGS["xianye"]


def main() -> int:
    H.setup_env(clean=True)
    api = H.make_api()
    t_all = time.perf_counter()
    print(f"[full] song={SONG} size={SONG.stat().st_size}B dur={H.duration(SONG)}s workspace={H.WORKSPACE}", flush=True)

    imp = H.run_task(api, "import", {"paths": [str(SONG)]}, timeout=300, label="full:import")
    assert imp["status"] == "done", H.job_brief(imp)
    pid = imp["result"]["project_ids"][0]
    src_dur = float(H.duration(SONG))

    sep = H.run_task(api, "separate", {
        "project_id": pid,
        "options": {"vocal_model": "hq3", "dereverb": True, "denoise": True, "multi_singer": False},
    }, timeout=1800, label="full:separate", poll=1.0)
    assert sep["status"] == "done", H.job_brief(sep)
    trace = sep.get("_trace") or []
    # stage transition timeline
    segs = []
    last = None
    for t in trace:
        st = t.get("stage") or ""
        if st != last:
            segs.append({"t": t["t"], "stage": st, "progress": t.get("progress")})
            last = st
    segs.append({"t": sep["_elapsed"], "stage": "<done>", "progress": 100})
    stages = []
    for a, b in zip(segs, segs[1:]):
        stages.append({"stage": a["stage"], "start": a["t"], "end": b["t"], "seconds": round(b["t"] - a["t"], 1)})

    st = api.get_state()
    proj = next(p for p in st["projects"] if p["id"] == pid)
    pdir = H.WORKSPACE / "projects" / pid
    stems = []
    for s in proj["stems"]:
        p = pdir / s["rel"]
        stt = H.audio_stats(p)
        info = H.ffprobe(p)
        stems.append({"kind": s["kind"], "label": s["label"], "rel": s["rel"], "duration": s["duration"],
                      "sample_rate": s["sample_rate"], "channels": s["channels"], "size": info.get("size"),
                      "ffprobe_dur": info.get("duration"), "rms_db": stt["rms_db"], "silent_ratio": stt["silent_ratio"]})
    # cleanup check
    files = sorted(str(p.relative_to(pdir)) for p in pdir.rglob("*") if p.is_file())
    leftovers = [f for f in files if ".tmp" in f or "raw" in f or "dereverb" in f and not f.startswith("stems/")]
    total = round(time.perf_counter() - t_all, 1)

    result = {
        "song": SONG.name, "song_seconds": round(src_dur, 2), "song_mb": round(SONG.stat().st_size / 1048576, 1),
        "options": {"vocal_model": "hq3", "dereverb": True, "denoise": True, "multi_singer": False},
        "import_s": imp.get("_elapsed"), "separate_s": sep.get("_elapsed"), "total_s": total,
        "stages": stages, "stems": stems,
        "cleanup_ok": not leftovers and all(not d.name.startswith(".tmp") for d in pdir.iterdir() if d.is_dir()),
        "files": files,
        "workspace_top": sorted(p.name for p in H.WORKSPACE.iterdir()),
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(OUT_FILE.read_text("utf-8")) if OUT_FILE.is_file() else {}
    cur["full_song_279s_hq3_dereverb_denoise"] = result
    OUT_FILE.write_text(json.dumps(cur, ensure_ascii=False, indent=2), "utf-8")
    print("[full] RESULT: " + json.dumps(result, ensure_ascii=False), flush=True)
    ok = (len([s for s in stems if s["kind"] == "instrumental"]) == 1
          and len([s for s in stems if s["kind"] == "vocals"]) == 1
          and all(abs((s.get("ffprobe_dur") or 0) - src_dur) < 0.25 for s in stems)
          and all((s.get("rms_db") or -99) > -40 for s in stems)
          and result["cleanup_ok"])
    print(f"[full] {'PASS' if ok else 'FAIL'} -> {OUT_FILE}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
