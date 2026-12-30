#!/usr/bin/env python3
"""v0.2.6 QA staging helper (English-mode acceptance; local candidate, unpublished).

Prepares isolated English workspaces for the ``v026`` Electron mode:
  A. ``v026/data``        populated English workspace:
       - ``EN Mix QA``: 15 s English-named song (embedded ASCII cover) → real UVR separate + 3 real RVC conversions
         (test01, Naiteiy_tain_mic, Naiteiy_music_train) → 5-track mixer;
       - ``EN Long Project Name For Header Layout Check At 1280 And 1440``: long English name, not separated
         (separate-stage initial state + header layout check);
       - ``EN Delete Me``: temporary project for delete-confirm (cancel + confirm) in English;
       - models: shared read-only ``ui_electron/v024/data/models/rvc`` (test01 / Naiteiy_tain_mic / Naiteiy_music_train);
       - ``settings.json`` language=zh (default) so P1 verifies default Chinese and the real Settings switch.
  B. ``v026/data_empty``  empty workspace, engines available, empty model dir, settings language=en
       (new profile + backend en reconcile, empty Projects/Jobs/Model library states, EN banner/warnings).
  C. ``v026/data_setup``  empty data dir for the no-python run (P5: Setup onboarding in EN using the
       ``mc.uiLang=en`` cache seeded by P4's userdata).

Fixtures live in ``/tmp/music-cover-qa/v026-fixtures`` (ASCII names/metadata). Idempotent: existing projects
(by English name) and converted tracks are reused. Writes ``/tmp/music-cover-qa/v026_stage.json``.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path("/tmp/music-cover-qa/ui_electron")
BASE = ROOT / "v026"
DATA = BASE / "data"
DATA_EMPTY = BASE / "data_empty"
DATA_SETUP = BASE / "data_setup"
EMPTY_MODELS = BASE / "empty_models"
ENGINES = BASE / "engines"
FIX = Path("/tmp/music-cover-qa/v026-fixtures")
STAGE_JSON = Path("/tmp/music-cover-qa/v026_stage.json")

EN_SRC = Path("/tmp/music-cover-qa/ui_electron/v022_flow/data/uploads/u_12fa7cf1/v02_short_15.mp3")
COVER_SRC = Path("/tmp/music-cover-qa/v024-fixtures/cover_a.png")
MODELS_SHARED = ROOT / "v024" / "data" / "models" / "rvc"
UVR_PY = "/Users/music/tool/envs/uvr/bin/python"
RVC_DIR = "/Users/music/tool/rvc/Applio"
RVC_PY = "/Users/music/tool/rvc/Applio/.venv/bin/python"
UVR_MODELS = "/Users/music/tool/models/uvr"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

MIX_NAME = "EN Mix QA"
LONG_NAME = "EN Long Project Name For Header Layout Check At 1280 And 1440"
DELETE_NAME = "EN Delete Me"
MODELS = ["test01", "Naiteiy_tain_mic", "Naiteiy_music_train"]

os.environ["MUSIC_COVER_DATA"] = str(DATA)
os.environ["MUSIC_COVER_ENGINES_DIR"] = str(ENGINES)
sys.path.insert(0, str(REPO))
from backend.bridge import Api  # noqa: E402


def ff(args: list[str]) -> None:
    p = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr[-300:]}")


def ensure_fixtures() -> Path:
    FIX.mkdir(parents=True, exist_ok=True)
    mp3 = FIX / "Night_Breeze.mp3"
    if not mp3.is_file():
        if not EN_SRC.is_file():
            raise RuntimeError(f"source audio missing: {EN_SRC}")
        if not COVER_SRC.is_file():
            raise RuntimeError(f"cover fixture missing: {COVER_SRC}")
        ff(["-i", str(EN_SRC), "-i", str(COVER_SRC), "-map", "0:a", "-map", "1:v",
            "-c:a", "libmp3lame", "-b:a", "128k", "-id3v2_version", "3",
            "-metadata", "title=Night Breeze", "-metadata", "artist=QA Singer", "-metadata", "album=English QA",
            "-c:v", "copy", "-disposition:v", "attached_pic", str(mp3)])
    return mp3


def write_settings(data: Path, *, language: str, rvc_models_dir: Path) -> None:
    eng = ENGINE_ENV.copy() if False else {}
    settings = {
        "uvr_python": UVR_PY, "rvc_dir": RVC_DIR, "rvc_python": RVC_PY,
        "uvr_models_dir": UVR_MODELS, "rvc_models_dir": str(rvc_models_dir), "ffmpeg": FFMPEG,
        "language": language,
    }
    data.mkdir(parents=True, exist_ok=True)
    (data / "settings.json").write_text(json.dumps(settings, ensure_ascii=False, indent=2), "utf-8")


def wait_job(api: Api, jid: str, timeout: float = 420.0) -> dict:
    t0 = time.time()
    jj = None
    while time.time() - t0 < timeout:
        jj = api.job(jid) or {}
        if jj.get("status") in ("done", "error"):
            return jj
        time.sleep(0.6)
    return jj or {"status": "timeout"}


def import_if_missing(api: Api, name: str, mp3: Path, upload_name: str) -> tuple[str, dict]:
    st = api.get_state()
    for p in st.get("projects", []):
        if not p.get("ephemeral") and p.get("name") == name:
            return p["id"], p
    up = DATA / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    dst = up / upload_name
    if not dst.is_file():
        shutil.copyfile(mp3, dst)
    j = api.submit("import", {"paths": [str(dst)], "name": name})
    jj = wait_job(api, j["id"], timeout=180)
    if jj.get("status") != "done":
        raise RuntimeError(f"import {name} failed: {jj.get('error')}")
    pid = (jj.get("result") or {}).get("project_ids", [None])[0]
    return pid, api.get_project(pid)


def ensure_mix_project(api: Api, mp3: Path) -> tuple[str, dict]:
    pid, proj = import_if_missing(api, MIX_NAME, mp3, "Night_Breeze.mp3")
    stems = proj.get("stems") or []
    if not any(s.get("kind") == "vocals" for s in stems) or not any(s.get("kind") == "instrumental" for s in stems):
        j = api.submit("separate", {"project_id": pid})
        jj = wait_job(api, j["id"], timeout=300)
        if jj.get("status") != "done":
            raise RuntimeError(f"separate {MIX_NAME} failed: {jj.get('error')}")
        proj = api.get_project(pid)
        stems = proj.get("stems") or []
    voc = next((s for s in stems if s.get("kind") == "vocals"), None)
    if not voc:
        raise RuntimeError(f"{MIX_NAME}: no vocals stem after separation")
    for mid in MODELS:
        have = [s for s in stems if s.get("kind") == "converted" and (s.get("model_label") == mid or s.get("label") == mid)]
        if have:
            continue
        j = api.submit("convert", {"project_id": pid, "stem_ids": [voc["id"]], "model_id": mid, "pitch": 0,
                                   "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe",
                                   "de_electric": False, "de_muffle": False})
        jj = wait_job(api, j["id"], timeout=300)
        if jj.get("status") != "done":
            raise RuntimeError(f"convert {mid} failed: {jj.get('error')}")
        proj = api.get_project(pid)
        stems = proj.get("stems") or []
    return pid, proj


def main() -> int:
    mp3 = ensure_fixtures()
    BASE.mkdir(parents=True, exist_ok=True)
    ENGINES.mkdir(parents=True, exist_ok=True)
    EMPTY_MODELS.mkdir(parents=True, exist_ok=True)
    DATA_SETUP.mkdir(parents=True, exist_ok=True)

    # ---------------- A: populated English workspace (language zh default)
    write_settings(DATA, language="zh", rvc_models_dir=MODELS_SHARED)
    (DATA / "uploads").mkdir(parents=True, exist_ok=True)
    api = Api()
    mix_pid, mix_proj = ensure_mix_project(api, mp3)
    long_pid, long_proj = import_if_missing(api, LONG_NAME, mp3, "EN_Long_Project_Name.mp3")
    del_pid, del_proj = import_if_missing(api, DELETE_NAME, mp3, "EN_Delete_Me.mp3")
    # keep default language zh at the end of staging
    cur = json.loads((DATA / "settings.json").read_text("utf-8"))
    cur["language"] = "zh"
    (DATA / "settings.json").write_text(json.dumps(cur, ensure_ascii=False, indent=2), "utf-8")

    # ---------------- B: empty workspace, engines available, empty models, backend language=en
    write_settings(DATA_EMPTY, language="en", rvc_models_dir=EMPTY_MODELS)
    (DATA_EMPTY / "uploads").mkdir(parents=True, exist_ok=True)
    for sub in ("projects", "exports", "models"):
        (DATA_EMPTY / sub).mkdir(parents=True, exist_ok=True)

    # ---------------- C: empty data dir for the no-python setup onboarding run (uses userdata_b's mc.uiLang=en cache)
    (DATA_SETUP / "uploads").mkdir(parents=True, exist_ok=True)

    stems = mix_proj.get("stems") or []
    stage = {
        "base": str(BASE), "data": str(DATA), "data_empty": str(DATA_EMPTY), "data_setup": str(DATA_SETUP),
        "userdata_a": str(BASE / "userdata_a"), "userdata_b": str(BASE / "userdata_b"),
        "engines": str(ENGINES), "empty_models": str(EMPTY_MODELS), "fixture_mp3": str(mp3), "fixture_cover": str(COVER_SRC),
        "mix_pid": mix_pid, "mix_name": MIX_NAME,
        "long_pid": long_pid, "long_name": LONG_NAME,
        "delete_pid": del_pid, "delete_name": DELETE_NAME,
        "models": MODELS,
        "mix_stems": [{"kind": s.get("kind"), "label": s.get("label"), "model_label": s.get("model_label"), "id": s.get("id")} for s in stems],
        "mix_stem_count": len(stems),
        "mix_source": mix_proj.get("source"),
        "long_has_cover": bool(((long_proj.get("source") or {}).get("cover"))),
        "long_stem_count": len(long_proj.get("stems") or []),
        "frames": {"mix": {"stems": len(stems), "converted": len([s for s in stems if s.get("kind") == "converted"])}},
    }
    STAGE_JSON.write_text(json.dumps(stage, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps({k: stage[k] for k in ("mix_pid", "mix_name", "mix_stem_count", "long_pid", "long_name", "delete_pid", "delete_name", "models")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
