#!/usr/bin/env python3
"""v0.2.4 QA staging helper (local candidate; unpublished).

Prepares the dedicated QA workspace ``ui_electron/v024/data`` for the ``v024`` Electron mode:
  - copies the retained v0.2.1/v0.2.2 workspace on first run (settings rvc_models_dir patched to this workspace);
  - copies the real user models ``Naiteiy_tain_mic`` / ``Naiteiy_music_train`` and converts the retained project's
    vocals with each so the project mixer has **5 tracks** (伴奏 / 人声 / test01 / Naiteiy_tain_mic / Naiteiy_music_train);
  - builds independent cover fixtures (PIL + ffmpeg + mutagen) and imports real cover / no-cover / bad-cover /
    long-name / NCM projects through the real ``import`` task;
  - corrupts the stored cover of the "bad cover" project (source.cover present, magic invalid) for the
    "bad cover -> hidden, no crash" UI check;
  - writes ``/tmp/music-cover-qa/v024_stage.json`` (pids + expectations) consumed by ``electron_v024.js``.

Idempotent: existing projects (by display name) and existing converted tracks are reused.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path("/tmp/music-cover-qa/ui_electron")
DATA = ROOT / "v024" / "data"
ENG = ROOT / "v022_flow" / "engines"
FLOW_DATA = ROOT / "v022_flow" / "data"
STAGE_JSON = Path("/tmp/music-cover-qa/v024_stage.json")
FIX = Path("/tmp/music-cover-qa/v024-fixtures")
NCM_COVER = Path("/Users/music/tool/music-cover/workspace/uploads/u_6c8181ad/许嵩 - 心安之地.ncm")
NCM_NOCOVER = Path("/Users/music/tool/music-cover/workspace/uploads/u_8977895f/许嵩 - 庐州月.ncm")
REAL_MODELS = Path("/Users/music/tool/models/rvc")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FIVETRACK_PID = "p_5932bd68"
LONG_NAME = "v0.2.4 封面长名验收 · 这是一个非常非常长的项目名称用于验证项目详情头部四个按钮与删除按钮在 1280 和 1440 下都不会与标题或进度条重叠溢出的极端情况"

os.environ["MUSIC_COVER_DATA"] = str(DATA)
os.environ["MUSIC_COVER_ENGINES_DIR"] = str(ENG)
sys.path.insert(0, str(REPO))
from PIL import Image, ImageDraw  # noqa: E402
from mutagen.flac import FLAC, Picture  # noqa: E402
from mutagen.id3 import APIC, ID3  # noqa: E402

from backend.bridge import Api  # noqa: E402


def ff(args: list[str]) -> None:
    p = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {p.stderr[-300:]}")


def mkimg(path: Path, size: int, bg, accent, label: str) -> bytes:
    im = Image.new("RGB", (size, size), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([size // 6, size // 6, size * 5 // 6, size * 5 // 6], fill=accent)
    d.ellipse([size // 3, size // 3, size * 2 // 3, size * 2 // 3], fill=(18, 18, 22))
    d.text((10, 10), label, fill=(255, 255, 255))
    im.save(path)
    return path.read_bytes()


def ensure_fixtures() -> dict:
    FIX.mkdir(parents=True, exist_ok=True)
    png = mkimg(FIX / "cover_a.png", 320, (26, 86, 156), (242, 204, 64), "QA")
    jpg = mkimg(FIX / "cover_b.jpg", 320, (156, 40, 72), (120, 226, 124), "QA")
    wav = FIX / "base.wav"
    if not wav.is_file():
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            w.writeframes(b"".join(struct.pack("<h", int(6000 * __import__("math").sin(2 * 3.141592653589793 * 220 * i / 44100))) for i in range(44100 * 2)))
    mp3 = FIX / "cover_mp3.mp3"
    if not mp3.is_file():
        ff(["-i", str(wav), "-i", str(FIX / "cover_a.png"), "-map", "0:a", "-map", "1:v", "-c:a", "libmp3lame", "-b:a", "128k", "-id3v2_version", "3", "-c:v", "copy", "-disposition:v", "attached_pic", str(mp3)])
    flac = FIX / "cover_flac.flac"
    if not flac.is_file():
        ff(["-i", str(wav), "-i", str(FIX / "cover_b.jpg"), "-map", "0:a", "-map", "1:v", "-c:a", "flac", "-c:v", "copy", "-disposition:v", "attached_pic", str(flac)])
    m4a = FIX / "cover_m4a.m4a"
    if not m4a.is_file():
        ff(["-i", str(wav), "-i", str(FIX / "cover_a.png"), "-map", "0:a", "-map", "1:v", "-c:a", "aac", "-b:a", "128k", "-c:v", "copy", "-disposition:v", "attached_pic", str(m4a)])
    nocover = FIX / "no_cover.mp3"
    if not nocover.is_file():
        ff(["-i", str(wav), "-c:a", "libmp3lame", "-b:a", "128k", str(nocover)])
    return {"png": png, "jpg": jpg, "mp3": mp3, "flac": flac, "m4a": m4a, "nocover": nocover}


def ensure_workspace() -> Api:
    if not (DATA / "projects").is_dir():
        DATA.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(FLOW_DATA, DATA)
    # patch settings so this workspace uses its own models dir
    sp = DATA / "settings.json"
    d = json.loads(sp.read_text("utf-8")) if sp.is_file() else {}
    d["rvc_models_dir"] = str(DATA / "models" / "rvc")
    if not d.get("uvr_models_dir"):
        d["uvr_models_dir"] = "/Users/music/tool/models/uvr"
    sp.write_text(json.dumps(d, ensure_ascii=False, indent=2), "utf-8")
    for mid in ("Naiteiy_tain_mic", "Naiteiy_music_train"):
        src = REAL_MODELS / mid
        dst = DATA / "models" / "rvc" / mid
        if src.is_dir() and not dst.exists():
            shutil.copytree(src, dst)
    return Api()


def ensure_fivetrack(api: Api) -> str:
    proj = api.get_project(FIVETRACK_PID)
    if not proj:
        raise RuntimeError(f"retained 5-track project {FIVETRACK_PID} missing in {DATA}")
    stems = proj.get("stems") or []
    voc = next((s for s in stems if s.get("kind") == "vocals"), None)
    if not voc:
        raise RuntimeError("retained project has no vocals stem")
    for mid in ("Naiteiy_tain_mic", "Naiteiy_music_train"):
        have = [s for s in stems if s.get("kind") == "converted" and (s.get("model_label") == mid or s.get("label") == mid)]
        if have:
            continue
        j = api.submit("convert", {"project_id": FIVETRACK_PID, "stem_ids": [voc["id"]], "model_id": mid, "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe", "de_electric": False, "de_muffle": False})
        for _ in range(400):
            jj = api.job(j["id"])
            if jj and jj.get("status") in ("done", "error"):
                break
            time.sleep(0.7)
        if jj.get("status") != "done":
            raise RuntimeError(f"convert {mid} failed: {jj.get('error')}")
        proj = api.get_project(FIVETRACK_PID)
        stems = proj.get("stems") or []
    return FIVETRACK_PID


def import_if_missing(api: Api, name: str, src: Path, *, upload_name: str | None = None) -> tuple[str, dict]:
    """Import ``src`` as a project named ``name`` unless a non-ephemeral project with that name already exists."""
    st = api.get_state()
    for p in st.get("projects", []):
        if not p.get("ephemeral") and p.get("name") == name:
            return p["id"], p
    up = DATA / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    dst = up / (upload_name or f"v024_{src.name}")
    shutil.copyfile(src, dst)
    j = api.submit("import", {"paths": [str(dst)], "name": name})
    for _ in range(300):
        jj = api.job(j["id"])
        if jj and jj.get("status") in ("done", "error"):
            break
        time.sleep(0.25)
    if jj.get("status") != "done":
        raise RuntimeError(f"import {name} failed: {jj.get('error')}")
    pid = (jj.get("result") or {}).get("project_ids", [None])[0]
    return pid, api.get_project(pid)


def main() -> int:
    fx = ensure_fixtures()
    api = ensure_workspace()
    ft = ensure_fivetrack(api)
    stage = {"fivetrack": ft, "fixtures": {k: str(v) for k, v in fx.items()}}
    specs = [
        ("cover_mp3", "v0.2.4 封面验收 · MP3", fx["mp3"], "cover.png", "image/png"),
        ("cover_flac", "v0.2.4 封面验收 · FLAC", fx["flac"], "cover.jpg", "image/jpeg"),
        ("cover_m4a", "v0.2.4 封面验收 · M4A", fx["m4a"], "cover.png", "image/png"),
        ("nocover", "v0.2.4 无封面验收", fx["nocover"], None, ""),
    ]
    for key, name, src, want_cover, mime in specs:
        pid, proj = import_if_missing(api, name, src)
        stage[key] = {"pid": pid, "name": name, "cover": want_cover, "mime": mime, "source_cover": (proj.get("source") or {}).get("cover")}
    # long-name cover project
    pid, proj = import_if_missing(api, LONG_NAME, fx["mp3"], upload_name="v024_longname.mp3")
    stage["longname"] = {"pid": pid, "name": LONG_NAME, "cover": "cover.png", "mime": "image/png", "source_cover": (proj.get("source") or {}).get("cover")}
    # real NCM: 心安之地 (has embedded JPEG 262,429B) / 庐州月 (no cover)
    if NCM_COVER.is_file():
        pid, proj = import_if_missing(api, "v0.2.4 封面验收 · NCM", NCM_COVER, upload_name="v024_ncm_cover.ncm")
        stage["cover_ncm"] = {"pid": pid, "name": "v0.2.4 封面验收 · NCM", "cover": "cover.jpg", "mime": "image/jpeg", "source_cover": (proj.get("source") or {}).get("cover")}
    if NCM_NOCOVER.is_file():
        pid, proj = import_if_missing(api, "v0.2.4 NCM 无封面验收", NCM_NOCOVER, upload_name="v024_ncm_nocover.ncm")
        stage["ncm_nocover"] = {"pid": pid, "name": "v0.2.4 NCM 无封面验收", "source_cover": (proj.get("source") or {}).get("cover")}
    # bad cover project: import with a valid cover, then corrupt the stored cover bytes (keep source.cover field)
    pid, proj = import_if_missing(api, "v0.2.4 坏封面验收", fx["mp3"], upload_name="v024_badcover.mp3")
    sc = (proj.get("source") or {}).get("cover")
    bp = DATA / "projects" / pid / (sc or "cover.png")
    if not bp.is_file():
        raise RuntimeError(f"bad-cover project {pid} has no stored cover: {sc}")
    if bp.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n":
        bp.write_bytes(b"BROKEN-NOT-AN-IMAGE" * 8)
    stage["badcover"] = {"pid": pid, "name": "v0.2.4 坏封面验收", "source_cover": sc, "corrupted": True}
    # summary
    st = api.get_state()
    stage["projects"] = [{"id": p["id"], "name": p["name"], "stems": len(p.get("stems") or []), "cover": (p.get("source") or {}).get("cover")} for p in st.get("projects", [])]
    xt = api.get_project(stage["cover_mp3"]["pid"])
    stage["mp3_source"] = {"filename": (xt.get("source") or {}).get("filename"), "format": (xt.get("source") or {}).get("format")}
    STAGE_JSON.parent.mkdir(parents=True, exist_ok=True)
    STAGE_JSON.write_text(json.dumps(stage, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps({k: (v.get("pid") if isinstance(v, dict) and "pid" in v else v) for k, v in stage.items() if k in ("cover_mp3", "cover_flac", "cover_m4a", "cover_ncm", "longname", "nocover", "badcover", "ncm_nocover", "fivetrack")}, ensure_ascii=False), flush=True)
    print("STAGE OK", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        print(f"STAGE FAIL: {type(e).__name__}: {e}", flush=True)
        sys.exit(1)
