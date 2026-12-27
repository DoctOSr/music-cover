#!/usr/bin/env python3
"""Standalone self-test for the audio pipeline backend (task-2).

Covers ``backend/ncm.py``, ``backend/media.py``, ``backend/separation.py`` and
``backend/mixer.py`` with real audio and the real UVR engine (audio-separator).

Run (use the bridge runtime Python — the one with ncmdump/numpy/pywebview):

    /Users/music/tool/envs/uvr/bin/python tests/test_pipeline.py
    /Users/music/tool/envs/uvr/bin/python tests/test_pipeline.py --keep
    /Users/music/tool/envs/uvr/bin/python tests/test_pipeline.py --skip-uvr   # unit/media/mixer only
    /Users/music/tool/envs/uvr/bin/python tests/test_pipeline.py --real-diarization  # + real sherpa diarization

The test creates an isolated temp workspace (``MUSIC_COVER_DATA``) so the real
``workspace/`` is never touched; big media files stay in the temp dir and are removed at
the end (unless ``--keep`` or there are failures).  UVR models are reused read-only from
``/Users/music/tool/models/uvr`` (override with ``MUSIC_COVER_UVR_MODELS``); the UVR
Python with ``audio-separator`` is auto-detected (override with ``MUSIC_COVER_UVR_PYTHON``).

Real runs use:
  * ~75 s clip  -> full pipeline (hq3 + dereverb + denoise) + cleanup + export_mix
  * ~15 s clips -> quick pipeline, re-separation with kim, fake multi-singer mapping
  * ~10 s clips -> diarization fallback + concurrent project deletion
  * synthetic 2 s sine stems -> exact gain/pan/muted/master/clipping math

v0.2 coverage (CONTRACT_V2 §5): ephemeral import + custom project name, and
``export_mix`` files mode (workspace-confined paths, WORKSPACE/exports output, mp3).
Both run without UVR (``--skip-uvr``).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

# --------------------------------------------------------------------------- CLI
_AP = argparse.ArgumentParser(description="MusicCover Studio pipeline self-test")
_AP.add_argument("--keep", action="store_true", help="keep the temp workspace for inspection")
_AP.add_argument("--skip-uvr", action="store_true", help="skip tests that invoke the real UVR engine")
_AP.add_argument("--real-diarization", action="store_true",
                 help="also run real backend.diarization integration (needs sherpa models; ~2 min extra)")
_AP.add_argument("--clip-seconds", type=int, default=75, help="main separation clip length (default 75)")
_ARGS = _AP.parse_args()

# --------------------------------------------------------------------------- isolated workspace
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="music-cover-pipeline-"))
_WORKSPACE = _TMP_ROOT / "workspace"
_MEDIA = _TMP_ROOT / "media"
_WORKSPACE.mkdir(parents=True, exist_ok=True)
_MEDIA.mkdir(parents=True, exist_ok=True)
os.environ["MUSIC_COVER_DATA"] = str(_WORKSPACE)
# Make sure modules resolve config.WORKSPACE to the temp workspace.
for _k in ("MUSIC_COVER_UVR_PYTHON", "MUSIC_COVER_UVR_MODELS"):
    if os.environ.get(_k):
        os.environ[_k] = str(Path(os.environ[_k]).expanduser())

from backend import config, media, mixer, ncm, separation, store  # noqa: E402
from backend.bridge import Api  # noqa: E402
from backend.jobs import Job  # noqa: E402

config.invalidate_settings_cache()
config.ensure_workspace()


def _detect_and_write_settings() -> dict:
    """Write settings.json for the temp workspace pointing at local engines (when present)."""
    ffmpeg = shutil.which("ffmpeg") or ""
    uvr_py = os.environ.get("MUSIC_COVER_UVR_PYTHON") or ""
    if not uvr_py:
        for cand in (
            Path("/Users/music/tool/envs/uvr/bin/python"),
            REPO.parent / "envs" / "uvr" / "bin" / "python",
            Path(sys.executable),
        ):
            if cand.is_file():
                uvr_py = str(cand)
                break
    models = os.environ.get("MUSIC_COVER_UVR_MODELS") or ""
    if not models:
        for cand in (Path("/Users/music/tool/models/uvr"), REPO.parent / "models" / "uvr"):
            if cand.is_dir():
                models = str(cand)
                break
    settings = {
        "uvr_python": uvr_py,
        "rvc_dir": "",
        "rvc_python": "",
        "uvr_models_dir": models,
        "rvc_models_dir": str(_WORKSPACE / "models" / "rvc"),
        "ffmpeg": ffmpeg,
    }
    (config.SETTINGS_FILE).write_text(json.dumps(settings, indent=2, ensure_ascii=False), "utf-8")
    config.invalidate_settings_cache()
    return settings


SETTINGS = _detect_and_write_settings()

# --------------------------------------------------------------------------- media sources
HOME = Path.home()
NCM_SONG = Path(os.environ.get("MUSIC_COVER_TEST_NCM", HOME / "Music/网易云音乐/颜人中 - 夏夜最后的烟火.ncm"))
MP3_SONG = Path(os.environ.get("MUSIC_COVER_TEST_MP3", HOME / "Downloads/房东的猫+-+你是我最愚蠢的一次浪漫.mp3"))
MP3_SONG2 = Path(os.environ.get("MUSIC_COVER_TEST_MP3B", HOME / "Downloads/颜人中 - 夏夜最后的烟火.mp3"))
FFMPEG = SETTINGS.get("ffmpeg") or shutil.which("ffmpeg") or "ffmpeg"

# --------------------------------------------------------------------------- tiny test harness
_RESULTS: list[dict] = []
_SECTION = ""
_T0 = time.time()
_TIMINGS: dict[str, float] = {}


def section(title: str) -> None:
    global _SECTION
    _SECTION = title
    print(f"\n=== {title} ===", flush=True)


def check(name: str, cond: bool, detail: str = "") -> bool:
    ok = bool(cond)
    _RESULTS.append({"section": _SECTION, "name": name, "ok": ok, "detail": detail})
    status = "PASS" if ok else "FAIL"
    line = f"  [{status}] {name}"
    if detail:
        line += f" — {detail}"
    print(line, flush=True)
    return ok


def skip(name: str, reason: str) -> None:
    _RESULTS.append({"section": _SECTION, "name": name, "ok": True, "skipped": True, "detail": reason})
    print(f"  [SKIP] {name} — {reason}", flush=True)


def timed(name: str):
    class _Ctx:
        def __enter__(self):
            self.t = time.perf_counter()
            return self

        def __exit__(self, *exc):
            _TIMINGS[name] = round(time.perf_counter() - self.t, 2)
            return False

    return _Ctx()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_wav(path: Path):
    """Return (samples float32 (n, ch), sr, channels, sampwidth)."""
    import numpy as np

    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        width = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return arr.reshape(-1, ch), sr, ch, width


def _rms(samples) -> float:
    import numpy as np

    arr = np.asarray(samples, dtype=np.float64)
    return float(np.sqrt(np.mean(arr * arr))) if arr.size else 0.0


def _peak(samples):
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    return np.max(np.abs(arr), axis=0) if arr.size else np.zeros(2)


class RecJob(Job):
    """Job subclass that records progress/stage transitions for assertions."""

    def __init__(self, task: str, params: dict):
        super().__init__(store.new_id("j"), task, params)
        self.trace: list[float] = []
        self.stages: list[str] = []

    def report(self, progress=None, stage=None, message=None) -> None:
        super().report(progress=progress, stage=stage, message=message)
        if progress is not None:
            self.trace.append(round(float(progress), 3))
        if stage:
            self.stages.append(stage)


def run_task(task: str, params: dict) -> tuple[RecJob, dict | None, Exception | None]:
    job = RecJob(task, params)
    try:
        result = separation.TASKS.get(task, mixer.TASKS.get(task))(job, params)
        return job, result, None
    except Exception as exc:  # noqa: BLE001
        return job, None, exc


def _monotonic(trace: list[float]) -> bool:
    return all(b >= a - 1e-6 for a, b in zip(trace, trace[1:]))


def _ffmpeg_cut(src: Path, dst: Path, start: float, dur: float) -> Path:
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start), "-t", str(dur), "-i", str(src),
        "-c:a", "libmp3lame", "-b:a", "192k", str(dst),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=180)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg cut failed: {proc.stderr.decode('utf-8', 'replace')[-400:]}")
    return dst


def _ffmpeg_concat(pairs: list[tuple[Path, float, float]], dst: Path) -> Path:
    """Concatenate ``(src, start, dur)`` slices into one 44.1k stereo mp3 clip."""
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
    for src, start, dur in pairs:
        cmd += ["-ss", str(start), "-t", str(dur), "-i", str(src)]
    streams = "".join(f"[{i}:a]" for i in range(len(pairs)))
    cmd += [
        "-filter_complex", f"{streams}concat=n={len(pairs)}:v=0:a=1[out]", "-map", "[out]",
        "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(dst),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=180)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg concat failed: {proc.stderr.decode('utf-8', 'replace')[-400:]}")
    return dst


def _sine(freq: float, amp: float, seconds: float = 2.0, sr: int = 44100):
    import numpy as np

    t = np.arange(int(seconds * sr), dtype=np.float32) / float(sr)
    mono = (amp * np.sin(2 * math.pi * freq * t)).astype(np.float32)
    return np.stack([mono, mono], axis=1)


def _new_synth_project(name: str, stem_defs: list[tuple[str, str, str, object]]) -> dict:
    import numpy as np

    pid = store.new_id("p")
    pdir = store.project_dir(pid)
    (pdir / "original").mkdir(parents=True, exist_ok=True)
    (pdir / "stems").mkdir(parents=True, exist_ok=True)
    project = {
        "id": pid,
        "name": name,
        "created_at": store.now_iso(),
        "updated_at": store.now_iso(),
        "state": "separated",
        "source": {
            "filename": "synth.wav", "rel": "original/synth.wav", "duration": 2.0,
            "sample_rate": 44100, "channels": 2, "format": "wav", "size": 0,
        },
        "options": {},
        "stems": [],
    }
    for fname, kind, label, samples in stem_defs:
        rel = f"stems/{fname}"
        media.write_wav_pcm16(pdir / rel, np.asarray(samples, dtype=np.float32), 44100)
        info = media.probe(pdir / rel)
        store.add_stem(
            project, kind=kind, label=label, rel=rel,
            duration=info["duration"], sample_rate=info["sample_rate"], channels=info["channels"],
        )
    store.save_project(project)
    return project


# =========================================================================== tests
def test_deps() -> None:
    section("1. deps() — UVR 模型与索引清单")
    real_models = separation._uvr_models_dir()
    print(f"  settings: uvr_models_dir={SETTINGS.get('uvr_models_dir')} uvr_python={SETTINGS.get('uvr_python')}", flush=True)
    print(f"  real models dir: {real_models}", flush=True)

    # 1a) Empty models dir -> all 5 models + 3 aux json must be reported as missing.
    empty = _TMP_ROOT / "models_empty"
    empty.mkdir(parents=True, exist_ok=True)
    orig_fn = separation._uvr_models_dir
    try:
        separation._uvr_models_dir = lambda: empty  # type: ignore[assignment]
        ds = separation.deps()
    finally:
        separation._uvr_models_dir = orig_fn  # type: ignore[assignment]
    expected_ids = [
        "uvr.hq3", "uvr.kim", "uvr.karaoke", "uvr.dereverb", "uvr.denoise",
        "uvr.aux.download_checks", "uvr.aux.vr_model_data", "uvr.aux.mdx_model_data",
    ]
    check("missing list has all 8 entries (5 models + 3 aux)", [d["id"] for d in ds] == expected_ids, str([d["id"] for d in ds]))
    required = {"id", "label", "module", "dest", "urls", "kind", "size_mb"}
    keys_ok = all(required <= set(d) for d in ds)
    check("each dep has id/label/module/dest/urls/kind/size_mb", keys_ok)
    urls_ok = all(isinstance(d["urls"], list) and d["urls"] and all(isinstance(u, str) and u.startswith("https://") for u in d["urls"]) for d in ds)
    check("urls are non-empty list[str] (https)", urls_ok)
    check("dep kind is 'file' for all", all(d["kind"] == "file" for d in ds))
    model_deps = [d for d in ds if not d["id"].startswith("uvr.aux.")]
    aux_deps = [d for d in ds if d["id"].startswith("uvr.aux.")]
    check(
        "model URLs: hf-mirror first, GitHub + gh-proxy fallback",
        all(
            d["urls"][0].startswith("https://hf-mirror.com/Blane187/all_public_uvr_models/resolve/main/")
            and any(u.startswith("https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/") for u in d["urls"])
            and any(u.startswith("https://gh-proxy.com/https://github.com/") for u in d["urls"])
            for d in model_deps
        ),
        f"e.g. {model_deps[0]['urls']}",
    )
    check(
        "aux URLs: raw.githubusercontent first + gh-proxy fallback, real upstream paths",
        all(
            d["urls"][0].startswith("https://raw.githubusercontent.com/TRvlvr/application_data/main/")
            and any(u.startswith("https://gh-proxy.com/https://raw.githubusercontent.com/") for u in d["urls"])
            for d in aux_deps
        )
        and "filelists/download_checks.json" in aux_deps[0]["urls"][0]
        and "vr_model_data/model_data_new.json" in aux_deps[1]["urls"][0]
        and "mdx_model_data/model_data_new.json" in aux_deps[2]["urls"][0],
    )
    check(
        "dest is an absolute path under the resolved uvr_models_dir",
        all(Path(d["dest"]).is_absolute() and Path(d["dest"]).parent == empty for d in ds),
        f"e.g. {ds[0]['dest']}",
    )

    # 1b) Partial dir: hq3 + aux present -> only the other 4 models missing.
    partial = _TMP_ROOT / "models_partial"
    partial.mkdir(parents=True, exist_ok=True)
    for name in ("UVR-MDX-NET-Inst_HQ_3.onnx", "download_checks.json", "vr_model_data.json", "mdx_model_data.json"):
        (partial / name).write_bytes(b"x")
    try:
        separation._uvr_models_dir = lambda: partial  # type: ignore[assignment]
        ds2 = separation.deps()
    finally:
        separation._uvr_models_dir = orig_fn  # type: ignore[assignment]
    check(
        "deps() only returns missing items",
        [d["id"] for d in ds2] == ["uvr.kim", "uvr.karaoke", "uvr.dereverb", "uvr.denoise"],
        str([d["id"] for d in ds2]),
    )

    # 1c) Real models dir: all present -> [] (or report what is missing).
    real_deps = separation.deps()
    present = {a: (real_models / separation.UVR_MODELS[a]["filename"]).is_file() for a in ("hq3", "kim", "karaoke", "dereverb", "denoise")}
    aux_present = all((real_models / n).is_file() for n in separation.UVR_AUX)
    print(f"  real model presence: {present} aux={aux_present}", flush=True)
    if all(present.values()) and aux_present:
        check("real models dir complete -> deps() == []", real_deps == [], f"deps={[d['id'] for d in real_deps]}")
    else:
        check("real models dir: missing items listed with valid structure", all(required <= set(d) for d in real_deps), f"deps={[d['id'] for d in real_deps]}")

    # 1d) downloads.missing_deps aggregates our deps without crashing.
    from backend import downloads

    agg = downloads.missing_deps()
    check("downloads.missing_deps() accepts our dep entries", isinstance(agg, list) and all("urls" in d and isinstance(d["urls"], list) for d in agg), f"count={len(agg)}")


def test_ncm_unit() -> None:
    section("2. ncm.py — 解密与错误处理")
    check("ncm.is_available()", ncm.is_available())
    check("looks_like_ncm on a real ncm", NCM_SONG.is_file() and ncm.looks_like_ncm(NCM_SONG), str(NCM_SONG))
    bad = _MEDIA / "fake.ncm"
    bad.write_bytes(b"not an ncm file at all")
    try:
        ncm.decrypt(bad, _MEDIA / "ncm_bad")
        check("bad magic raises readable error", False)
    except RuntimeError as exc:
        check("bad magic raises readable error", "CTENFDAM" in str(exc) or "ncm" in str(exc).lower(), str(exc)[:100])
    try:
        ncm.decrypt(_MEDIA / "missing.ncm", _MEDIA / "ncm_missing")
        check("missing ncm raises readable error", False)
    except RuntimeError as exc:
        check("missing ncm raises readable error", "不存在" in str(exc), str(exc)[:100])
    # missing ncmdump -> clear Chinese error (simulate by hiding the module)
    saved = sys.modules.get("ncmdump", "__absent__")
    sys.modules["ncmdump"] = None  # type: ignore[assignment]
    try:
        ncm.decrypt(NCM_SONG, _MEDIA / "ncm_noncmdump")
        check("ncmdump unavailable raises readable error", False)
    except RuntimeError as exc:
        check("ncmdump unavailable raises readable error", "ncmdump" in str(exc) and "安装" in str(exc), str(exc)[:80])
    finally:
        if saved == "__absent__":
            sys.modules.pop("ncmdump", None)
        else:
            sys.modules["ncmdump"] = saved  # type: ignore[assignment]
    # sanitize_filename safety
    check(
        "sanitize_filename removes illegal chars",
        ncm.sanitize_filename('a/b:c*d?"e<f>g|h') == "a／b：c＊d？＂e＜f＞g｜h",
        ncm.sanitize_filename('a/b:c*d?"e<f>g|h'),
    )


def test_import() -> dict:
    section("3. import 任务 — NCM / mp3 / 非法输入")
    out: dict = {}
    results: dict[str, object] = {}

    # 3a) NCM import
    with timed("import_ncm"):
        job, res, err = run_task("import", {"paths": [str(NCM_SONG)]})
    check("NCM import succeeds", err is None and res is not None, f"err={err}")
    if err is None and res:
        pid = res["project_ids"][0]
        results["ncm_pid"] = pid
        p = store.get_project(pid)
        src = p["source"]
        pdir = store.project_dir(pid)
        check("NCM: name from metadata (夏夜最后的烟火)", "夏夜" in p["name"] and ".ncm" not in p["name"], repr(p["name"]))
        check("NCM: result active_project_id == last project", res["active_project_id"] == pid)
        check("NCM: source.filename keeps original", src["filename"] == NCM_SONG.name, src["filename"])
        check("NCM: rel under original/", str(src["rel"]).startswith("original/"), src["rel"])
        audio = pdir / src["rel"]
        check("NCM: decrypted audio exists and is sizable", audio.is_file() and audio.stat().st_size > 1_000_000, f"{audio.stat().st_size if audio.exists() else 0} bytes")
        check("NCM: format mp3 / 44.1k / 2ch", (src["format"], src["sample_rate"], src["channels"]) == ("mp3", 44100, 2), f"{src['format']}/{src['sample_rate']}/{src['channels']}")
        check("NCM: duration ~279.6s and matches ffprobe", abs(src["duration"] - 279.59) < 2.0 and abs(src["duration"] - media.probe(audio)["duration"]) < 0.1, f"{src['duration']}s")
        check("NCM: state=imported, stems=[], options={}", p["state"] == "imported" and p["stems"] == [] and p["options"] == {})
        tree = sorted(str(x.relative_to(pdir)) + ("/" if x.is_dir() else "") for x in pdir.rglob("*"))
        check("NCM: project tree only project.json + original/ + stems/", tree == ["original/", f"original/{audio.name}", "project.json", "stems/"], str(tree))
        check("NCM: active project persisted", store.get_app_state().get("active_project_id") == pid)
        check("NCM: logs readable", any("解密 NCM" in l for l in job.logs) and any("夏夜最后的烟火" in l for l in job.logs), f"{len(job.logs)} log lines")
        out["ncm_project"] = p
        out["ncm_audio"] = audio

    # 3b) mp3 import (bytes copied as-is)
    if MP3_SONG.is_file():
        with timed("import_mp3"):
            job, res, err = run_task("import", {"paths": [str(MP3_SONG)]})
        check("mp3 import succeeds", err is None and res is not None, f"err={err}")
        if err is None and res:
            pid = res["project_ids"][0]
            results["mp3_pid"] = pid
            p = store.get_project(pid)
            src = p["source"]
            audio = store.project_dir(pid) / src["rel"]
            check("mp3: copied byte-for-byte", audio.is_file() and audio.stat().st_size == MP3_SONG.stat().st_size, f"{audio.stat().st_size if audio.exists() else 0} vs {MP3_SONG.stat().st_size}")
            check("mp3: format=mp3, duration ~212.5s", src["format"] == "mp3" and abs(src["duration"] - 212.47) < 2.0, f"{src['format']} {src['duration']}s")
            check("mp3: name keeps filename stem", "房东的猫" in p["name"] or "浪漫" in p["name"], repr(p["name"]))
            check("mp3: source.filename original", src["filename"] == MP3_SONG.name)
        # 3b-2) drag-upload path: save_upload prefixes "<13-digit ms>_"; import must strip it
        up_src = _MEDIA / "upload_probe.mp3"
        _ffmpeg_cut(MP3_SONG, up_src, 40.0, 3.0)
        config.ensure_workspace()
        up_name = "1798370924896_clip_upload.mp3"
        shutil.copy2(up_src, config.UPLOADS_DIR / up_name)
        job, res, err = run_task("import", {"paths": [str(config.UPLOADS_DIR / up_name)]})
        check("upload-prefixed mp3 import succeeds", err is None and res is not None, f"err={err}")
        if err is None and res:
            up_p = store.get_project(res["project_ids"][0])
            up_dir = store.project_dir(up_p["id"])
            check("upload import strips timestamp prefix from project name", up_p["name"] == "clip_upload", repr(up_p["name"]))
            check("upload import strips timestamp prefix from source.filename", up_p["source"]["filename"] == "clip_upload.mp3", up_p["source"]["filename"])
            check("upload import stores original as original/clip_upload.mp3", up_p["source"]["rel"] == "original/clip_upload.mp3" and (up_dir / up_p["source"]["rel"]).is_file(), up_p["source"]["rel"])
    else:
        skip("mp3 import", f"missing {MP3_SONG}")
    out["results"] = results

    # 3c) Invalid inputs — readable errors, no projects/dirs created.
    before_projects = {p["id"] for p in store.list_projects()}
    before_dirs = {d.name for d in config.PROJECTS_DIR.iterdir() if d.is_dir()}
    png = _MEDIA / "cover.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 128)
    txt = _MEDIA / "notes.txt"
    txt.write_text("not audio", "utf-8")
    bad_cases = [
        ("nonexistent path", [str(_MEDIA / "nope_12345.mp3")], ["不存在"]),
        ("directory", [str(_MEDIA)], ["文件夹", "目录"]),
        ("image file", [str(png)], ["图片"]),
        ("text file", [str(txt)], ["不支持"]),
        ("empty paths", [], ["paths"]),
    ]
    for label, paths, keywords in bad_cases:
        job, res, err = run_task("import", {"paths": paths})
        msg = str(err) if err else ""
        check(f"invalid import ({label}) -> error", err is not None and any(k in msg for k in keywords), msg[:120])
    # corrupt .mp3: passes extension validation, fails in probe -> project rolled back
    corrupt = _MEDIA / "corrupt.mp3"
    corrupt.write_bytes(b"ID3" + b"\x00" * 64)
    job, res, err = run_task("import", {"paths": [str(corrupt)]})
    check("corrupt mp3 -> readable error", err is not None and ("无法读取音频" in str(err) or "音频" in str(err)), str(err)[:140] if err else "no error")
    # batch rollback: valid mp3 first, corrupt second -> neither imported
    if MP3_SONG.is_file():
        job, res, err = run_task("import", {"paths": [str(MP3_SONG), str(corrupt)]})
        check("batch with one bad file fails as a whole (rollback, no partial project)", err is not None and res is None, str(err)[:120] if err else "no error")
    after_projects = {p["id"] for p in store.list_projects()}
    after_dirs = {d.name for d in config.PROJECTS_DIR.iterdir() if d.is_dir()}
    check("invalid imports created no projects or orphan dirs", after_projects == before_projects and after_dirs == before_dirs, f"projects delta={after_projects - before_projects} dirs delta={after_dirs - before_dirs}")
    return out


def test_ephemeral_import() -> None:
    """v0.2 CONTRACT_V2 §5: import ephemeral projects + custom project name."""
    section("3b. import — ephemeral 临时项目 + 自定义项目名 name（v0.2）")
    if not MP3_SONG.is_file():
        skip("ephemeral import tests", f"missing {MP3_SONG}")
        return
    clip_a = _ffmpeg_cut(MP3_SONG, _MEDIA / "eph_clip_a.mp3", 40.0, 3.0)
    clip_b = _ffmpeg_cut(MP3_SONG, _MEDIA / "eph_clip_b.mp3", 45.0, 3.0)
    active_ref = store.get_app_state().get("active_project_id")
    check("precondition: a real project is active before ephemeral tests", bool(active_ref), str(active_ref))

    # a) ephemeral mp3: flag + prefixed name
    job, res, err = run_task("import", {"paths": [str(clip_a)], "ephemeral": True})
    check("ephemeral mp3 import succeeds", err is None and res is not None, f"err={err}")
    if err is None and res:
        pid = res["project_ids"][0]
        p = store.get_project(pid)
        check("ephemeral: project['ephemeral'] is True", p.get("ephemeral") is True, repr(p.get("ephemeral")))
        check('ephemeral: name is "临时 · eph_clip_a"', p["name"] == "临时 · eph_clip_a", repr(p["name"]))
        check("ephemeral: source.filename stays original", p["source"]["filename"] == "eph_clip_a.mp3", p["source"]["filename"])
        check("ephemeral: still a full project (state=imported, original audio on disk)", p["state"] == "imported" and (store.project_dir(pid) / p["source"]["rel"]).is_file(), p["source"]["rel"])
        check("ephemeral: listed by store.list_projects (frontend filters)", any(x["id"] == pid for x in store.list_projects()))
        check("ephemeral: does NOT change active_project_id (result + app_state)", res["active_project_id"] == active_ref and store.get_app_state().get("active_project_id") == active_ref and pid != active_ref, f"result={res['active_project_id']} app={store.get_app_state().get('active_project_id')} ref={active_ref}")
        check("ephemeral: log mentions 临时项目", any("临时项目" in l for l in job.logs), "")

    # b) non-ephemeral unchanged: no ephemeral key, plain filename name
    job, res, err = run_task("import", {"paths": [str(clip_b)]})
    check("non-ephemeral import still succeeds", err is None and res is not None, f"err={err}")
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check("non-ephemeral: 'ephemeral' key absent (v0.1 unchanged)", "ephemeral" not in p, str(sorted(p.keys())))
        check("non-ephemeral: name is plain filename stem", p["name"] == "eph_clip_b", repr(p["name"]))
        check("non-ephemeral: active_project_id set to imported project (v0.1 unchanged)", res["active_project_id"] == p["id"] and store.get_app_state().get("active_project_id") == p["id"], f"{res['active_project_id']} vs {p['id']}")
        active_ref = p["id"]

    # c) ephemeral NCM: metadata title kept as the base name
    if NCM_SONG.is_file():
        job, res, err = run_task("import", {"paths": [str(NCM_SONG)], "ephemeral": True})
        check("ephemeral NCM import succeeds", err is None and res is not None, f"err={err}")
        if err is None and res:
            p = store.get_project(res["project_ids"][0])
            check('ephemeral NCM: name "临时 · 夏夜最后的烟火" (metadata base kept)', p["name"] == "临时 · 夏夜最后的烟火", repr(p["name"]))
            check("ephemeral NCM: ephemeral=True & format=mp3", p.get("ephemeral") is True and p["source"]["format"] == "mp3", str(p.get("ephemeral")))
            check("ephemeral NCM: active_project_id unchanged", res["active_project_id"] == active_ref and store.get_app_state().get("active_project_id") == active_ref, f"{res['active_project_id']} vs {active_ref}")
    else:
        skip("ephemeral NCM import", f"missing {NCM_SONG}")

    # d) custom name on single path: overrides filename; trims whitespace
    job, res, err = run_task("import", {"paths": [str(clip_a)], "name": "  我的翻唱练习  "})
    check("custom name import succeeds", err is None and res is not None, f"err={err}")
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check("custom name: single path -> project name = trimmed custom name", p["name"] == "我的翻唱练习", repr(p["name"]))
        check("custom name: 'ephemeral' key absent", "ephemeral" not in p, str(p.get("ephemeral")))
        check("custom name: source.filename unaffected", p["source"]["filename"] == "eph_clip_a.mp3", p["source"]["filename"])
        active_ref = p["id"]

    # e) custom name overrides NCM metadata title
    if NCM_SONG.is_file():
        job, res, err = run_task("import", {"paths": [str(NCM_SONG)], "name": "翻唱练习 01"})
        if err is None and res:
            p = store.get_project(res["project_ids"][0])
            check("custom name overrides NCM metadata name", p["name"] == "翻唱练习 01", repr(p["name"]))
            check("custom name NCM: active_project_id updated", store.get_app_state().get("active_project_id") == p["id"])
            active_ref = p["id"]
        else:
            check("custom name overrides NCM metadata name", False, f"err={err}")

    # f) ephemeral + custom name -> "临时 · <custom>"
    job, res, err = run_task("import", {"paths": [str(clip_a)], "ephemeral": True, "name": "我的临时混音"})
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check('ephemeral + custom name -> "临时 · 我的临时混音"', p["name"] == "临时 · 我的临时混音" and p.get("ephemeral") is True, repr(p["name"]))
        check("ephemeral + custom name: active_project_id unchanged", res["active_project_id"] == active_ref and store.get_app_state().get("active_project_id") == active_ref, f"{res['active_project_id']} vs {active_ref}")
    else:
        check('ephemeral + custom name -> "临时 · 我的临时混音"', False, f"err={err}")

    # g) empty / whitespace name falls back to default
    job, res, err = run_task("import", {"paths": [str(clip_b)], "name": "   "})
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check("whitespace-only name falls back to filename stem", p["name"] == "eph_clip_b", repr(p["name"]))
        active_ref = p["id"]
    else:
        check("whitespace-only name falls back to filename stem", False, f"err={err}")
    if NCM_SONG.is_file():
        job, res, err = run_task("import", {"paths": [str(NCM_SONG)], "name": ""})
        if err is None and res:
            p = store.get_project(res["project_ids"][0])
            check("empty name falls back to NCM metadata title", p["name"] == "夏夜最后的烟火", repr(p["name"]))
            active_ref = p["id"]
        else:
            check("empty name falls back to NCM metadata title", False, f"err={err}")

    # h) multi-path: name ignored; ephemeral applies to all
    job, res, err = run_task("import", {"paths": [str(clip_a), str(clip_b)], "name": "不应生效的名字"})
    check("multi-path import with name succeeds", err is None and res is not None, f"err={err}")
    if err is None and res and len(res["project_ids"]) == 2:
        p1, p2 = (store.get_project(pid) for pid in res["project_ids"])
        check("multi-path: name ignored (default names used)", [p1["name"], p2["name"]] == ["eph_clip_a", "eph_clip_b"], f"{p1['name']!r}, {p2['name']!r}")
        check("multi-path: no ephemeral key", "ephemeral" not in p1 and "ephemeral" not in p2)
        check("multi-path: log explains name is ignored", any("忽略自定义项目名" in l for l in job.logs), "")
        check("multi-path non-ephemeral: active = last imported", res["active_project_id"] == res["project_ids"][-1] and store.get_app_state().get("active_project_id") == res["project_ids"][-1])
        active_ref = res["project_ids"][-1]
    job, res, err = run_task("import", {"paths": [str(clip_a), str(clip_b)], "ephemeral": True, "name": "也不应生效"})
    if err is None and res and len(res["project_ids"]) == 2:
        p1, p2 = (store.get_project(pid) for pid in res["project_ids"])
        check("ephemeral multi-path: both prefixed & flagged; name ignored", [p1["name"], p2["name"]] == ["临时 · eph_clip_a", "临时 · eph_clip_b"] and p1.get("ephemeral") is True and p2.get("ephemeral") is True, f"{p1['name']!r}, {p2['name']!r}")
        check("ephemeral multi-path: active_project_id unchanged", res["active_project_id"] == active_ref and store.get_app_state().get("active_project_id") == active_ref, f"{res['active_project_id']} vs {active_ref}")
    else:
        check("ephemeral multi-path: both prefixed & flagged; name ignored", False, f"err={err}")

    # i) truthy/falsy spellings for ephemeral (string / int)
    job, res, err = run_task("import", {"paths": [str(clip_a)], "ephemeral": "true"})
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check('ephemeral="true" string accepted', p.get("ephemeral") is True and p["name"].startswith("临时 · "), repr(p.get("ephemeral")))
        check('ephemeral="true": active_project_id unchanged', store.get_app_state().get("active_project_id") == active_ref)
    job, res, err = run_task("import", {"paths": [str(clip_b)], "ephemeral": "false"})
    if err is None and res:
        p = store.get_project(res["project_ids"][0])
        check('ephemeral="false" treated as non-ephemeral', "ephemeral" not in p and p["name"] == "eph_clip_b", repr(p.get("ephemeral")))
        active_ref = p["id"]

    # j) invalid input with ephemeral still fails cleanly & creates nothing
    before = {p["id"] for p in store.list_projects()}
    job, res, err = run_task("import", {"paths": [str(_MEDIA / "nope_eph.mp3")], "ephemeral": True, "name": "坏文件"})
    after = {p["id"] for p in store.list_projects()}
    check("ephemeral + invalid path -> readable error, no project created", err is not None and "不存在" in str(err) and before == after, str(err)[:100] if err else "no error")
    check("ephemeral + invalid path: active_project_id unchanged", store.get_app_state().get("active_project_id") == active_ref)

    # j-2) even if app_state.active points at an ephemeral project (legacy/stale data), an
    # ephemeral import must neither mutate it nor echo it back as active_project_id.
    stale_id = next(p["id"] for p in store.list_projects() if p.get("ephemeral"))
    store.set_active_project(stale_id)
    job, res, err = run_task("import", {"paths": [str(clip_a)], "ephemeral": True})
    if err is None and res:
        check("stale active=ephemeral: import returns active_project_id=None (real active or None)", res["active_project_id"] is None, repr(res.get("active_project_id")))
        check("stale active=ephemeral: import did NOT call set_active_project (app_state untouched)", store.get_app_state().get("active_project_id") == stale_id, str(store.get_app_state().get("active_project_id")))
        check("stale active=ephemeral: project still created with ephemeral=True", store.get_project(res["project_ids"][0]).get("ephemeral") is True)
    else:
        check("stale active=ephemeral: ephemeral import succeeds", False, f"err={err}")
    store.set_active_project(active_ref)  # restore the real active project for later checks
    check("real active_project_id restored for subsequent checks", store.get_app_state().get("active_project_id") == active_ref)

    # k) get_state includes ephemeral projects; cleanup_tool_projects removes only them
    api = Api()
    st = api.get_state()
    eph_ids = {p["id"] for p in st["projects"] if p.get("ephemeral")}
    normal_ids = {p["id"] for p in st["projects"] if not p.get("ephemeral")}
    check("get_state() returns ephemeral projects too (frontend filters)", len(eph_ids) >= 5 and active_ref in normal_ids, f"ephemeral={len(eph_ids)} normal={len(normal_ids)}")
    check("get_state(): ephemeral flag present only on ephemeral projects", all(p.get("ephemeral") is True for p in st["projects"] if p["id"] in eph_ids) and all("ephemeral" not in p for p in st["projects"] if p["id"] in normal_ids))
    check("get_state(): active_project_id still the real project", st["active_project_id"] == active_ref, f"{st['active_project_id']} vs {active_ref}")
    cleanup = api.cleanup_tool_projects()
    remaining = {p["id"] for p in store.list_projects()}
    check("cleanup_tool_projects() returns deleted count and removes all ephemeral", isinstance(cleanup, dict) and cleanup.get("deleted") == len(eph_ids) and not (eph_ids & remaining), f"{cleanup}; eph={len(eph_ids)} left={sorted(eph_ids & remaining)}")
    check("cleanup removed ephemeral dirs (original/stems included); real projects intact", all(not (config.PROJECTS_DIR / pid).exists() for pid in eph_ids) and normal_ids <= remaining, f"missing={sorted(normal_ids - remaining)}")
    check("cleanup leaves active_project_id untouched (real project)", store.get_app_state().get("active_project_id") == active_ref, str(store.get_app_state().get("active_project_id")))
    check("get_state() after cleanup has no ephemeral projects", not [p for p in api.get_state()["projects"] if p.get("ephemeral")])


def test_media(real_vocal: Path | None) -> None:
    section("4. media.py — probe / to_wav / peaks / payload + 缓存失效")
    if not MP3_SONG.is_file():
        skip("media tests", f"missing {MP3_SONG}")
        return
    # probe
    info = media.probe(MP3_SONG)
    check("probe() fields", set(("duration", "sample_rate", "channels", "format")) <= set(info) and info["format"] == "mp3" and info["sample_rate"] == 44100 and info["channels"] == 2, str(info))
    # to_wav + decode_audio
    wav_out = _MEDIA / "converted.wav"
    with timed("to_wav"):
        media.to_wav(MP3_SONG, wav_out, sr=44100, channels=2)
    winfo = media.probe(wav_out)
    check("to_wav() produces 44.1k stereo PCM16 WAV", winfo["format"] == "wav" and winfo["sample_rate"] == 44100 and winfo["channels"] == 2 and winfo["codec"] == "pcm_s16le", str(winfo))
    data = media.decode_audio(wav_out, sr=44100, channels=2)
    check("decode_audio() shape/float", data.ndim == 2 and data.shape[1] == 2 and str(data.dtype) == "float32" and abs(data.shape[0] / 44100 - winfo["duration"]) < 0.05, f"shape={data.shape}")
    check("decode_audio() non-silent", float(abs(data).max()) > 0.05, f"peak={float(abs(data).max()):.3f}")

    # compute_peaks
    peaks = media.compute_peaks(MP3_SONG)
    check("compute_peaks() fixed 1500 points in [0,1]", len(peaks) == 1500 and all(0.0 <= v <= 1.0 for v in peaks) and abs(max(peaks) - 1.0) < 1e-6, f"len={len(peaks)} max={max(peaks)}")

    # payload: b64 mp3 + peaks + cached
    target = real_vocal if (real_vocal and real_vocal.is_file()) else wav_out
    with timed("payload_build"):
        pl = media.get_audio_payload(target)
    raw = base64.b64decode(pl["b64"])
    is_mp3 = raw[:3] == b"ID3" or (len(raw) > 1 and raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0)
    check("payload keys {b64,peaks,duration,format}", set(pl) == {"b64", "peaks", "duration", "format"} and pl["format"] == "mp3", str(sorted(pl)))
    check("payload b64 decodes to MP3 bytes", is_mp3 and len(raw) > 20_000, f"{len(raw)} bytes head={raw[:3]!r}")
    check("payload peaks=1500 in [0,1]", len(pl["peaks"]) == 1500 and all(0.0 <= v <= 1.0 for v in pl["peaks"]))
    want_dur = media.probe(target)["duration"]
    check("payload duration matches source", abs(pl["duration"] - want_dur) < 0.15, f"{pl['duration']} vs {want_dur}")
    with timed("payload_cached"):
        pl2 = media.get_audio_payload(target)
    check("second payload call is cached (identical, fast)", pl2["b64"] == pl["b64"] and pl2["peaks"] == pl["peaks"] and _TIMINGS["payload_cached"] < 0.5, f"{_TIMINGS['payload_cached']}s")
    cache_files = sorted(p.name for p in media.cache_dir().iterdir())
    check("cache stores mp3 + peaks json", any(n.endswith(".mp3") for n in cache_files) and any(n.endswith(".peaks.json") for n in cache_files), str(cache_files[:4]))

    # cache invalidation: overwrite the same path with different content/length
    import numpy as np

    a = _sine(440.0, 0.4, seconds=2.0)
    b = _sine(440.0, 0.4, seconds=3.0)
    p_same = _MEDIA / "overwrite_me.wav"
    media.write_wav_pcm16(p_same, a, 44100)
    pl_a = media.get_audio_payload(p_same)
    time.sleep(0.02)
    media.write_wav_pcm16(p_same, b, 44100)
    pl_b = media.get_audio_payload(p_same)
    check("cache invalidates when same path content/mtime changes", abs(pl_a["duration"] - 2.0) < 0.05 and abs(pl_b["duration"] - 3.0) < 0.05 and pl_a["b64"] != pl_b["b64"], f"before={pl_a['duration']}s after={pl_b['duration']}s")

    # error paths
    try:
        media.get_audio_payload(_MEDIA / "missing_audio.wav")
        check("payload on missing file -> readable error", False)
    except RuntimeError as exc:
        check("payload on missing file -> readable error", "不存在" in str(exc), str(exc)[:80])
    try:
        media.probe(_MEDIA / "cover.png" if (_MEDIA / "cover.png").exists() else MP3_SONG.with_suffix(".nope"))
        check("probe on non-audio -> readable error", False)
    except RuntimeError as exc:
        check("probe on non-audio -> readable error", True, str(exc)[:90])


def test_separate(real_vocal: Path | None) -> dict:
    """Real UVR end-to-end runs. Returns context dict for later tests."""
    section("5. separate 任务 — 真实 UVR（hq3 + 去混响 + 降噪）+ 清理 + 重建 stems")
    ctx: dict = {}
    if _ARGS.skip_uvr:
        skip("real UVR separate", "--skip-uvr")
        return ctx
    if not MP3_SONG.is_file():
        skip("real UVR separate", f"missing {MP3_SONG}")
        return ctx
    models_dir = separation._uvr_models_dir()
    need_files = [separation.UVR_MODELS[a]["filename"] for a in ("hq3", "dereverb", "denoise")] + list(separation.UVR_AUX)
    missing_files = [n for n in need_files if not (models_dir / n).is_file()]
    if missing_files:
        skip("real UVR separate", f"UVR models/index incomplete: {missing_files}")
        return ctx
    try:
        separation._resolve_uvr()
    except RuntimeError as exc:
        skip("real UVR separate", str(exc))
        return ctx

    # Long clip for full chain + cleanup + mixer
    clip = _ffmpeg_cut(MP3_SONG, _MEDIA / f"clip_{_ARGS.clip_seconds}s.mp3", 40.0, float(_ARGS.clip_seconds))
    job, res, err = run_task("import", {"paths": [str(clip)]})
    assert err is None and res, f"clip import failed: {err}"
    pid = res["project_ids"][0]
    ctx["main_pid"] = pid
    ctx["main_clip"] = clip
    p = store.get_project(pid)
    pdir = store.project_dir(pid)
    original = pdir / p["source"]["rel"]
    original_hash = _sha256(original)
    src_dur = p["source"]["duration"]

    # Seed old stems (incl. converted) + stale tmp dir to prove rebuild/cleanup.
    old_a = pdir / "stems" / "old_vocals.wav"
    old_b = pdir / "stems" / "converted_old.wav"
    media.write_wav_pcm16(old_a, _sine(330.0, 0.2, seconds=1.0), 44100)
    media.write_wav_pcm16(old_b, _sine(330.0, 0.2, seconds=1.0), 44100)
    old_stems = [
        store.add_stem(p, kind="vocals", label="旧人声", rel="stems/old_vocals.wav", duration=1.0, sample_rate=44100, channels=2),
        store.add_stem(p, kind="converted", label="旧转换", rel="stems/converted_old.wav", duration=1.0, sample_rate=44100, channels=2, source_stem_id=old_a.stem),
    ]
    old_ids = {s["id"] for s in old_stems}
    stale = pdir / ".tmp_sep" / "stale.wav"
    stale.parent.mkdir(parents=True, exist_ok=True)
    media.write_wav_pcm16(stale, _sine(220.0, 0.1, seconds=0.5), 44100)
    store.save_project(p)

    # Run full separation
    params = {
        "project_id": pid,
        "options": {"vocal_model": "hq3", "dereverb": True, "denoise": True, "multi_singer": False},
    }
    with timed("separate_full"):
        job, res, err = run_task("separate", params)
    elapsed = _TIMINGS["separate_full"]
    check("separate (hq3+dereverb+denoise) succeeds", err is None and res is not None, f"err={err}; {elapsed}s")
    if err is not None:
        print("  logs:", "\n    ".join(job.logs[-20:]), flush=True)
        return ctx
    ctx["main_job"] = job
    ctx["main_elapsed"] = elapsed
    check("result.stem_ids matches project stems", res["stem_ids"] == [s["id"] for s in store.get_project(pid)["stems"]], str(res))

    p = store.get_project(pid)
    stems = p["stems"]
    print(f"  separate_full elapsed={elapsed}s; stems={[(s['kind'], s['label'], s['rel']) for s in stems]}", flush=True)
    check("state=separated & options saved", p["state"] == "separated" and p["options"] == params["options"], str(p["options"]))
    check("exactly 2 final stems: instrumental + vocals", [s["kind"] for s in stems] == ["instrumental", "vocals"], str([s["kind"] for s in stems]))
    check("labels: 伴奏 / 人声（已去混响/降噪）", [s["label"] for s in stems] == ["伴奏", "人声（已去混响/降噪）"], str([s["label"] for s in stems]))
    check("rel: stems/instrumental.wav + stems/vocals.wav", [s["rel"] for s in stems] == ["stems/instrumental.wav", "stems/vocals.wav"], str([s["rel"] for s in stems]))
    check("old stems (incl. converted) removed from JSON", not (old_ids & {s["id"] for s in stems}), f"old ids={old_ids}")
    check("stem fields complete", all(all(k in s and s[k] is not None for k in ("kind", "label", "rel", "duration", "sample_rate", "channels")) for s in stems))
    check("stems 44.1k stereo WAV, duration matches source (±0.2s)", all(s["sample_rate"] == 44100 and s["channels"] == 2 and abs(s["duration"] - src_dur) < 0.2 for s in stems), f"src={src_dur}s stems={[s['duration'] for s in stems]}")
    check("instrumental/vocals lengths agree (±0.1s)", abs(stems[0]["duration"] - stems[1]["duration"]) < 0.1, f"{stems[0]['duration']} vs {stems[1]['duration']}")
    for s in stems:
        assert (pdir / s["rel"]).is_file()
        info = media.probe(pdir / s["rel"])
        wav_data, sr, ch, width = _read_wav(pdir / s["rel"])
        rms = _rms(wav_data)
        peak = float(_peak(wav_data).max())
        print(f"  stem {s['rel']}: dur={info['duration']}s sr={sr} ch={ch} bits={width * 8} rms={rms:.4f} peak={peak:.3f}", flush=True)
        if s["kind"] == "instrumental":
            check("instrumental non-silent & PCM16", rms > 0.01 and width == 2 and peak > 0.05, f"rms={rms:.4f} peak={peak:.3f}")
        else:
            check("vocals non-silent & PCM16", rms > 0.002 and width == 2 and peak > 0.02, f"rms={rms:.4f} peak={peak:.3f}")

    # Cleanup hard requirements
    tree = sorted(str(x.relative_to(pdir)) + ("/" if x.is_dir() else "") for x in pdir.rglob("*"))
    stems_files = sorted(x.name for x in (pdir / "stems").iterdir())
    check("stems/ contains ONLY the final files", stems_files == ["instrumental.wav", "vocals.wav"], str(stems_files))
    check("old stem files deleted", not old_a.exists() and not old_b.exists())
    check("stale .tmp_sep/ removed", not (pdir / ".tmp_sep").exists() and not stale.exists())
    expected_tree = ["original/", f"original/{original.name}", "project.json", "stems/", "stems/instrumental.wav", "stems/vocals.wav"]
    check("project dir has no tmp/wav leftovers (only original/ stems/ project.json)", tree == expected_tree, str(tree))
    check("original source file untouched", _sha256(original) == original_hash)
    leftover_tmp = [x for x in pdir.rglob("*") if x.name.startswith(".tmp") or x.name.endswith(".part") or ".part" in x.name]
    check("no .tmp*/.part leftovers anywhere in project", not leftover_tmp, str(leftover_tmp))
    check("no tmp dir under workspace root", not (config.WORKSPACE / "tmp").exists(), str(list(config.WORKSPACE.iterdir())))

    # Logs & progress
    logs = "\n".join(job.logs)
    check("logs mention UVR + 去混响 + 降噪 stages", all(k in logs for k in ("UVR 人声分离", "去混响", "降噪", "整理输出")), f"{len(job.logs)} lines")
    check("logs show (No Reverb) & (No Noise) stems", "No Reverb" in logs and "No Noise" in logs)
    check("progress monotonic, 0..100", _monotonic(job.trace) and job.trace and job.trace[0] == 0.0 and job.trace[-1] == 100.0, f"first={job.trace[:3]} last={job.trace[-3:]}")
    check("stage transitions include prepare/UVR/去混响/降噪/整理输出", all(any(s == want for s in job.stages) for want in ("准备音频", "UVR 人声分离", "去混响", "降噪", "整理输出")), str(dict.fromkeys(job.stages)))
    ctx["main_project"] = p
    return ctx


def test_reseparation() -> dict:
    """Short clip: minimal options -> re-separate with kim & old converted stems replaced."""
    section("6. separate 任务 — 最小流程 / kim 模型 / 重复分离替换旧 stems")
    ctx: dict = {}
    if _ARGS.skip_uvr or not MP3_SONG.is_file():
        skip("re-separation tests", "--skip-uvr" if _ARGS.skip_uvr else "missing song")
        return ctx
    clip = _ffmpeg_cut(MP3_SONG, _MEDIA / "clip_15s.mp3", 40.0, 15.0)
    job, res, err = run_task("import", {"paths": [str(clip)]})
    assert err is None and res, f"clip import failed: {err}"
    pid = res["project_ids"][0]
    ctx["short_pid"] = pid
    pdir = store.project_dir(pid)
    src_dur = store.get_project(pid)["source"]["duration"]

    # 6a) minimal pipeline: no dereverb/denoise/multi_singer -> label "人声"
    params = {"project_id": pid, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}}
    with timed("separate_hq3_only"):
        job, res, err = run_task("separate", params)
    check("separate (hq3 only, no dereverb/denoise) succeeds", err is None and res is not None, f"err={err}; {_TIMINGS.get('separate_hq3_only')}s")
    if err is not None:
        print("  logs:", "\n    ".join(job.logs[-15:]), flush=True)
        return ctx
    p = store.get_project(pid)
    check("labels adapt when dereverb/denoise off (伴奏 / 人声)", [s["label"] for s in p["stems"]] == ["伴奏", "人声"], str([s["label"] for s in p["stems"]]))
    check("durations ~15s", all(abs(s["duration"] - src_dur) < 0.2 for s in p["stems"]), f"{[s['duration'] for s in p['stems']]} vs {src_dur}")
    check("logs do NOT claim dereverb/denoise ran", not any("去混响" in l for l in job.logs) and not any("降噪" in l for l in job.logs))
    stems_files = sorted(x.name for x in (pdir / "stems").iterdir())
    check("stems/ only final 2 files", stems_files == ["instrumental.wav", "vocals.wav"], str(stems_files))
    old_ids = {s["id"] for s in p["stems"]}

    # 6b) seed old converted stem, re-separate with kim -> all old stems replaced
    conv = pdir / "stems" / "converted_old.wav"
    media.write_wav_pcm16(conv, _sine(500.0, 0.2, seconds=1.0), 44100)
    p = store.get_project(pid)
    old_conv = store.add_stem(p, kind="converted", label="旧转换", rel="stems/converted_old.wav", duration=1.0, sample_rate=44100, channels=2, source_stem_id=p["stems"][0]["id"])
    store.save_project(p)
    old_ids.add(old_conv["id"])
    params2 = {"project_id": pid, "options": {"vocal_model": "kim", "dereverb": False, "denoise": False, "multi_singer": False}}
    with timed("separate_kim_resep"):
        job2, res2, err2 = run_task("separate", params2)
    check("re-separate with kim succeeds", err2 is None and res2 is not None, f"err={err2}; {_TIMINGS.get('separate_kim_resep')}s")
    if err2 is not None:
        print("  logs:", "\n    ".join(job2.logs[-15:]), flush=True)
        return ctx
    p2 = store.get_project(pid)
    new_ids = {s["id"] for s in p2["stems"]}
    check("old stem ids all replaced (incl. converted)", not (old_ids & new_ids), f"old={old_ids} new={new_ids}")
    check("kim model actually used", any("Kim_Vocal_2.onnx" in l for l in job2.logs), "log mentions Kim_Vocal_2.onnx")
    stems_files = sorted(x.name for x in (pdir / "stems").iterdir())
    check("stems/ exactly 2 new files; old converted deleted", stems_files == ["instrumental.wav", "vocals.wav"] and not conv.exists(), str(stems_files))
    check("JSON stems and files correspond 1:1", {s["rel"] for s in p2["stems"]} == {f"stems/{n}" for n in stems_files})
    check("options updated & state=separated", p2["options"] == params2["options"] and p2["state"] == "separated")
    tree = sorted(str(x.relative_to(pdir)) for x in pdir.rglob("*") if not x.is_dir())
    check("no leftovers after re-separation", tree == ["original/clip_15s.mp3", "project.json", "stems/instrumental.wav", "stems/vocals.wav"], str(tree))
    ctx["short_project"] = p2
    return ctx


class _FakeDiarization:
    """Fake backend.diarization module for deterministic multi-singer mapping tests."""

    def __init__(self, mode: str = "two", relative_paths: bool = False, report: bool = True):
        self.mode = mode
        self.relative_paths = relative_paths
        self.report = report
        self.called = 0
        self.last_args: tuple | None = None

    def is_available(self) -> bool:
        return True

    def split_speakers(self, wav_path, out_dir, job=None):
        self.called += 1
        self.last_args = (str(wav_path), str(out_dir))
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        data = media.decode_audio(wav_path, sr=44100, channels=1)
        n = int(data.shape[0])
        if job is not None:
            if self.report:
                job.log("fake: 开始拆分说话人")
                job.report(progress=50, message="fake 50%")
        if self.mode == "one":
            pa = out / "speaker_A.wav"
            media.write_wav_pcm16(pa, data, 44100)
            return {"speakers": [{"label": "人声 A", "path": str(pa), "duration": round(n / 44100, 3)}], "chorus": None, "num_speakers": 1}
        a = data.copy()
        a[n // 2:] = 0
        b = data.copy()
        b[: n // 2] = 0
        c = data.copy()
        c[: n * 4 // 10] = 0
        c[n * 6 // 10:] = 0
        pa, pb, pc = out / "speaker_A.wav", out / "speaker_B.wav", out / "chorus.wav"
        media.write_wav_pcm16(pa, a, 44100)
        media.write_wav_pcm16(pb, b, 44100)
        media.write_wav_pcm16(pc, c, 44100)
        speakers = [
            {"label": "人声 A", "path": str(pa), "duration": round(n / 44100, 3)},
            {"label": "人声 B", "path": "speaker_B.wav" if self.relative_paths else str(pb), "duration": round(n / 44100, 3)},
        ]
        return {
            "speakers": speakers,
            "chorus": "chorus.wav" if self.relative_paths else str(pc),
            "num_speakers": 2,
        }


def test_diarization() -> None:
    section("7. 多人声 diarization — 降级分支 + ≥2 人映射 + chorus")
    dummy = _MEDIA / "dummy_vocal.wav"
    media.write_wav_pcm16(dummy, _sine(440.0, 0.3, seconds=1.0)[:, :1], 44100)
    out_dir = _TMP_ROOT / "diar_unit"

    class Base:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    orig_loader = separation._load_diarization
    try:
        # 7a) module missing / import broken -> graceful fallback
        separation._load_diarization = lambda: None  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "a", 80.0, 92.0)
        check("diarization module missing -> None + 降级日志", r is None and any("降级为单人声" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")

        # 7b) is_available False
        mod = Base(is_available=lambda: False, split_speakers=lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not be called")))
        separation._load_diarization = lambda: mod  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "b", 80.0, 92.0)
        check("is_available()=False -> None + 不可用日志 (no split call)", r is None and any("不可用" in l and "降级" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")

        # 7c) split_speakers raises -> graceful fallback
        def _boom(*a, **k):
            raise RuntimeError("sherpa exploded")

        mod = Base(is_available=lambda: True, split_speakers=_boom)
        separation._load_diarization = lambda: mod  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "c", 80.0, 92.0)
        check("split_speakers exception -> None + 失败降级日志", r is None and any("说话人分离失败" in l and "降级" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")

        # 7d) only 1 speaker -> fallback to single vocals
        one = _FakeDiarization("one")
        separation._load_diarization = lambda: one  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "d", 80.0, 92.0)
        check("num_speakers=1 -> None + 保持单人声日志", r is None and any("仅检测到 1 位说话人" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")

        # 7e) missing speaker file -> fallback
        def _missing(*a, **k):
            return {"speakers": [{"label": "人声 A", "path": "/no/such/file.wav"}], "chorus": None, "num_speakers": 2}

        mod = Base(is_available=lambda: True, split_speakers=_missing)
        separation._load_diarization = lambda: mod  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "e", 80.0, 92.0)
        check("missing speaker file -> None + fallback log", r is None and any("缺失" in l and "降级" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")

        # 7f) malformed result -> fallback
        mod = Base(is_available=lambda: True, split_speakers=lambda *a, **k: "oops")
        separation._load_diarization = lambda: mod  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "f", 80.0, 92.0)
        check("malformed result -> None + fallback log", r is None and any("格式异常" in l for l in j.logs))

        # 7g) 2 speakers + chorus (relative paths resolved against out_dir)
        fake = _FakeDiarization("two", relative_paths=True)
        separation._load_diarization = lambda: fake  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "g", 80.0, 92.0)
        kinds = [e["kind"] for e in r] if r else []
        check("2 speakers + chorus -> 3 entries (speaker, speaker, chorus)", kinds == ["speaker", "speaker", "chorus"], str(kinds))
        check("relative diarization paths resolved to existing files", bool(r) and all(Path(e["path"]).is_file() for e in r))
        check("labels preserved from diarization + chorus label", bool(r) and [e["label"] for e in r] == ["人声 A", "人声 B", "合唱/重叠"], str([e["label"] for e in r]) if r else "")
        check("diarization progress mapped into stage range monotonically", bool(j.trace) and all(80.0 <= p <= 92.0 for p in j.trace) and _monotonic(j.trace), f"trace={j.trace}")
        check("child job log prefixed", any("[多人声分离] fake: 开始拆分说话人" in l for l in j.logs), str(j.logs[-2:]))

        # 7h) 2 speakers, no chorus -> 2 entries
        fake2 = _FakeDiarization("two")
        orig_split = fake2.split_speakers

        def _no_chorus(wav_path, o, job=None):
            r2 = orig_split(wav_path, o, job=job)
            r2["chorus"] = None
            return r2

        fake2.split_speakers = _no_chorus  # type: ignore[method-assign]
        separation._load_diarization = lambda: fake2  # type: ignore[assignment]
        j = RecJob("separate", {})
        r = separation._try_diarize(j, dummy, out_dir / "h", 80.0, 92.0)
        check("no overlap -> no chorus entry", r is not None and [e["kind"] for e in r] == ["speaker", "speaker"], str([e["kind"] for e in r]) if r else "")
        check("logs say 无重叠段", any("无重叠段" in l for l in j.logs), str(j.logs[-1]) if j.logs else "")
    finally:
        separation._load_diarization = orig_loader  # type: ignore[assignment]


def test_diarization_flow() -> dict:
    """Full separate with fake 2-speaker diarization -> speaker_A/B + chorus stems."""
    section("8. separate + 多人声（注入 fake diarization）— speaker/chorus stems 映射")
    ctx: dict = {}
    if _ARGS.skip_uvr or not MP3_SONG.is_file():
        skip("multi-singer flow", "--skip-uvr" if _ARGS.skip_uvr else "missing song")
        return ctx
    clip = _ffmpeg_cut(MP3_SONG, _MEDIA / "clip_15s_b.mp3", 40.0, 15.0)
    job, res, err = run_task("import", {"paths": [str(clip)]})
    assert err is None and res, f"clip import failed: {err}"
    pid = res["project_ids"][0]
    pdir = store.project_dir(pid)
    fake = _FakeDiarization("two", relative_paths=True)
    orig_loader = separation._load_diarization
    separation._load_diarization = lambda: fake  # type: ignore[assignment]
    try:
        params = {"project_id": pid, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": True}}
        with timed("separate_multi_fake"):
            job, res, err = run_task("separate", params)
    finally:
        separation._load_diarization = orig_loader  # type: ignore[assignment]
    check("separate with fake 2-speaker diarization succeeds", err is None and res is not None, f"err={err}; {_TIMINGS.get('separate_multi_fake')}s")
    if err is not None:
        print("  logs:", "\n    ".join(job.logs[-20:]), flush=True)
        return ctx
    check("diarization called once with clean vocal + tmp out_dir", fake.called == 1 and fake.last_args is not None and ".tmp_sep" in fake.last_args[1], str(fake.last_args))
    p = store.get_project(pid)
    stems = p["stems"]
    print(f"  multi stems={[(s['kind'], s['label'], s['rel'], s['duration']) for s in stems]}", flush=True)
    check("kinds: instrumental, speaker, speaker, chorus", [s["kind"] for s in stems] == ["instrumental", "speaker", "speaker", "chorus"], str([s["kind"] for s in stems]))
    check("labels: 伴奏 / 人声 A / 人声 B / 合唱/重叠", [s["label"] for s in stems] == ["伴奏", "人声 A", "人声 B", "合唱/重叠"], str([s["label"] for s in stems]))
    check("rels: stems/speaker_A.wav, speaker_B.wav, chorus.wav", [s["rel"] for s in stems] == ["stems/instrumental.wav", "stems/speaker_A.wav", "stems/speaker_B.wav", "stems/chorus.wav"], str([s["rel"] for s in stems]))
    check("speaker/chorus are mono 44.1k & aligned length", all(s["sample_rate"] == 44100 and s["channels"] == 1 and abs(s["duration"] - 15.0) < 0.2 for s in stems[1:]), str([(s["channels"], s["duration"]) for s in stems[1:]]))
    stems_files = sorted(x.name for x in (pdir / "stems").iterdir())
    check("stems/ exactly 4 files, no diarization temp left", stems_files == ["chorus.wav", "instrumental.wav", "speaker_A.wav", "speaker_B.wav"], str(stems_files))
    tree = sorted(str(x.relative_to(pdir)) for x in pdir.rglob("*") if not x.is_dir())
    check("project clean after multi-singer separation", tree == ["original/clip_15s_b.mp3", "project.json", "stems/chorus.wav", "stems/instrumental.wav", "stems/speaker_A.wav", "stems/speaker_B.wav"], str(tree))
    check("progress monotonic incl. mapped diarization progress", _monotonic(job.trace) and job.trace[-1] == 100.0, f"trace={job.trace}")
    check("logs include fake diarization + detection summary", any("fake: 开始拆分说话人" in l for l in job.logs) and any("检测到 2 位说话人" in l for l in job.logs), "")
    ctx["multi_pid"] = pid
    return ctx


def _real_diar_models_dir() -> Path | None:
    """Locate real sherpa-onnx diarization models (dev workspace or env override)."""
    cands: list[Path] = []
    env = os.environ.get("MUSIC_COVER_TEST_DIAR_MODELS")
    if env:
        cands.append(Path(env).expanduser())
    cands += [
        REPO / "workspace" / "models" / "diarization",
        REPO.parent / "models" / "diarization",
    ]
    for c in cands:
        if c.is_dir() and (c / "segmentation").is_dir():
            return c
    return None


def test_real_diarization() -> dict:
    """Real backend.diarization integration (optional via --real-diarization).

    - Two-singer clip (20s song A + 20s song B) -> 2 speaker stems (+ optional chorus).
    - Solo clip -> 1 speaker detected -> graceful fallback to a single vocals stem.
    """
    section("8b. separate + 真实 diarization（可选 --real-diarization）")
    ctx: dict = {}
    if not _ARGS.real_diarization:
        skip("real diarization integration", "pass --real-diarization to enable")
        return ctx
    if _ARGS.skip_uvr or not (MP3_SONG.is_file() and MP3_SONG2.is_file()):
        skip("real diarization integration", "needs --skip-uvr off and both test songs")
        return ctx
    src = _real_diar_models_dir()
    if src is None:
        skip("real diarization integration", "sherpa diarization models not found (set MUSIC_COVER_TEST_DIAR_MODELS)")
        return ctx
    link = _WORKSPACE / "models" / "diarization"
    try:
        if not link.exists():
            link.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(src, link)
        from backend import diarization as diar_mod
        if not diar_mod.is_available():
            skip("real diarization integration", f"diarization.is_available() False (models symlinked from {src})")
            return ctx
    except Exception as exc:  # noqa: BLE001
        skip("real diarization integration", f"diarization unavailable: {exc}")
        return ctx

    # 8b-1) two singers: 20s xianye + 20s fangdong (same recipe as QA two_singers_40s)
    two = _ffmpeg_concat([(MP3_SONG2, 55.0, 20.0), (MP3_SONG, 40.0, 20.0)], _MEDIA / "two_singers_40s.mp3")
    job, res, err = run_task("import", {"paths": [str(two)]})
    assert err is None and res, f"two-singer import failed: {err}"
    pid = res["project_ids"][0]
    pdir = store.project_dir(pid)
    params = {"project_id": pid, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": True}}
    with timed("separate_real_diar_two"):
        job, res, err = run_task("separate", params)
    check("real 2-singer separate succeeds", err is None and res is not None, f"err={err}; {_TIMINGS.get('separate_real_diar_two')}s")
    if err is not None:
        print("  logs:", "\n    ".join(job.logs[-25:]), flush=True)
        return ctx
    p = store.get_project(pid)
    stems = p["stems"]
    print(f"  real diarization stems={[(s['kind'], s['label'], s['rel'], s['duration']) for s in stems]}", flush=True)
    spk = [s for s in stems if s["kind"] == "speaker"]
    other = [s for s in stems if s["kind"] not in ("instrumental", "speaker", "chorus")]
    check("real 2-singer: 2 speaker stems detected", len(spk) == 2 and not other, str([(s["kind"], s["label"]) for s in stems]))
    check("real 2-singer: labels 人声 A / 人声 B", [s["label"] for s in spk][:2] == ["人声 A", "人声 B"], str([s["label"] for s in spk]))
    check("real 2-singer: stems instrumental + speaker×2 (+ optional chorus)", stems[0]["kind"] == "instrumental" and {s["kind"] for s in stems} <= {"instrumental", "speaker", "chorus"}, str(sorted({s["kind"] for s in stems})))
    check("real 2-singer: speaker stems mono 44.1k, duration = source (40s ±0.3)", all(s["sample_rate"] == 44100 and s["channels"] == 1 and abs(s["duration"] - 40.0) < 0.3 for s in spk), str([(s["channels"], s["duration"]) for s in spk]))
    check("real 2-singer: stems/ files match JSON (instrumental + speaker_A/B + optional chorus)", sorted(x.name for x in (pdir / "stems").iterdir()) == sorted(Path(s["rel"]).name for s in stems), str(sorted(x.name for x in (pdir / "stems").iterdir())))
    check("real 2-singer: no temp/leftover in project", sorted(str(x.relative_to(pdir)) for x in pdir.rglob("*") if not x.is_dir()) == sorted(["project.json", f"original/{two.name}"] + [s["rel"] for s in stems]), str(sorted(str(x.relative_to(pdir)) for x in pdir.rglob("*") if not x.is_dir())))
    check("real 2-singer: progress monotonic & logs show real detection", _monotonic(job.trace) and job.trace[-1] == 100.0 and any("检测到 2 位说话人" in l for l in job.logs) and any("sherpa" in l.lower() or "说话人" in l for l in job.logs), "")
    ctx["real_diar_two_pid"] = pid

    # 8b-2) solo singer -> 1 speaker -> graceful fallback to single vocals
    solo = _ffmpeg_cut(MP3_SONG2, _MEDIA / "solo_12s.mp3", 55.0, 12.0)
    job, res, err = run_task("import", {"paths": [str(solo)]})
    assert err is None and res, f"solo import failed: {err}"
    pid2 = res["project_ids"][0]
    params2 = {"project_id": pid2, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": True}}
    with timed("separate_real_diar_solo"):
        job, res, err = run_task("separate", params2)
    check("real solo separate (multi_singer=True) succeeds", err is None and res is not None, f"err={err}; {_TIMINGS.get('separate_real_diar_solo')}s")
    if err is None:
        p2 = store.get_project(pid2)
        check("real solo: 1 speaker detected -> single vocals stem (no speaker stems)", [s["kind"] for s in p2["stems"]] == ["instrumental", "vocals"], str([s["kind"] for s in p2["stems"]]))
        check("real solo: fallback logged (仅检测到 1 位说话人)", any("仅检测到 1 位说话人" in l for l in job.logs), "")
        d2 = store.project_dir(pid2)
        check("real solo: project clean", sorted(str(x.relative_to(d2)) for x in d2.rglob("*") if not x.is_dir()) == ["original/solo_12s.mp3", "project.json", "stems/instrumental.wav", "stems/vocals.wav"], str(sorted(str(x.relative_to(d2)) for x in d2.rglob("*") if not x.is_dir())))
    return ctx


def test_fallback_and_delete() -> None:
    section("9. separate — diarization 不可用降级 & 项目运行中被删保护")
    if _ARGS.skip_uvr or not MP3_SONG.is_file():
        skip("fallback / delete tests", "--skip-uvr" if _ARGS.skip_uvr else "missing song")
        return
    # 9a) multi_singer requested but diarization module unavailable -> single vocals, no failure
    clip = _ffmpeg_cut(MP3_SONG, _MEDIA / "clip_8s.mp3", 40.0, 8.0)
    job, res, err = run_task("import", {"paths": [str(clip)]})
    assert err is None and res, f"clip import failed: {err}"
    pid = res["project_ids"][0]
    orig_loader = separation._load_diarization
    separation._load_diarization = lambda: None  # type: ignore[assignment]
    try:
        with timed("separate_fallback"):
            job, res, err = run_task("separate", {"project_id": pid, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": True}})
    finally:
        separation._load_diarization = orig_loader  # type: ignore[assignment]
    check("multi_singer=True + diarization unavailable -> job succeeds (graceful)", err is None and res is not None, f"err={err}")
    if err is None:
        p = store.get_project(pid)
        check("fallback keeps a single vocals stem", [s["kind"] for s in p["stems"]] == ["instrumental", "vocals"], str([s["kind"] for s in p["stems"]]))
        check("fallback logged (降级为单人声)", any("降级为单人声" in l for l in job.logs), "")
        check("fallback project clean", sorted(str(x.relative_to(store.project_dir(pid))) for x in store.project_dir(pid).rglob("*") if not x.is_dir()) == ["original/clip_8s.mp3", "project.json", "stems/instrumental.wav", "stems/vocals.wav"])

    # 9b) project deleted while separation is running -> readable error, no ghost dir
    clip2 = _ffmpeg_cut(MP3_SONG, _MEDIA / "clip_10s.mp3", 40.0, 10.0)
    job, res, err = run_task("import", {"paths": [str(clip2)]})
    assert err is None and res, f"clip import failed: {err}"
    pid2 = res["project_ids"][0]
    pdir2 = store.project_dir(pid2)
    result_box: dict = {}

    def _worker():
        j = RecJob("separate", {})
        try:
            r = separation.separate_task(j, {"project_id": pid2, "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}})
            result_box["result"] = r
        except Exception as exc:  # noqa: BLE001
            result_box["error"] = exc
        result_box["job"] = j

    th = threading.Thread(target=_worker, daemon=True)
    th.start()
    # Wait until the task has started working (tmp dir created or 1s elapsed), then delete the project.
    deadline = time.time() + 8.0
    while time.time() < deadline and not (pdir2 / ".tmp_sep").exists():
        time.sleep(0.05)
    time.sleep(0.3)
    store.delete_project(pid2)
    th.join(timeout=120)
    check("delete-during-separate: thread finished", not th.is_alive(), f"alive={th.is_alive()}")
    exc = result_box.get("error")
    check("delete-during-separate: readable error", isinstance(exc, RuntimeError) and ("项目已被删除" in str(exc) or "任务已取消" in str(exc)), f"{type(exc).__name__}: {exc}" if exc else f"no error, result={result_box.get('result')}")
    check("delete-during-separate: no ghost project dir recreated", not pdir2.exists(), str(pdir2))
    check("delete-during-separate: project absent from store", store.get_project(pid2) is None)


def test_preflight_errors(main_pid: str | None) -> None:
    section("10. separate 错误路径 — 缺模型 / 缺索引 / 非法参数 / 项目不存在")
    if not main_pid:
        skip("preflight error tests", "no separated project available")
        return
    pdir = store.project_dir(main_pid)
    before = store.get_project(main_pid)
    before_ids = [s["id"] for s in before["stems"]]
    before_stems = sorted(x.name for x in (pdir / "stems").iterdir())

    real_models = separation._uvr_models_dir()
    orig_fn = separation._uvr_models_dir

    def _linked_models(name: str, files: list[str]) -> Path:
        d = _TMP_ROOT / f"models_{name}"
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        for f in files:
            src = real_models / f
            if src.is_file():
                os.symlink(src, d / f)
        return d

    all_aux = list(separation.UVR_AUX)
    all_models = [separation.UVR_MODELS[a]["filename"] for a in ("hq3", "kim", "karaoke", "dereverb", "denoise")]

    cases = [
        ("denoise missing", _linked_models("no_denoise", all_aux + [f for f in all_models if f != "UVR-DeNoise.pth"]),
         {"vocal_model": "hq3", "dereverb": True, "denoise": True, "multi_singer": False}, ["缺少", "降噪", "UVR-DeNoise.pth", "一键下载"]),
        ("dereverb missing", _linked_models("no_dereverb", all_aux + [f for f in all_models if f != "UVR-DeEcho-DeReverb.pth"]),
         {"vocal_model": "hq3", "dereverb": True, "denoise": False, "multi_singer": False}, ["缺少", "去混响", "UVR-DeEcho-DeReverb.pth", "一键下载"]),
        ("vocal model missing (empty dir)", _linked_models("empty", []),
         {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}, ["缺少", "HQ3"]),
        ("aux index missing", _linked_models("no_aux", all_models),
         {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}, ["索引文件缺失", "一键下载"]),
    ]
    for label, mdir, opts, keywords in cases:
        try:
            separation._uvr_models_dir = lambda d=mdir: d  # type: ignore[assignment]
            job, res, err = run_task("separate", {"project_id": main_pid, "options": opts})
        finally:
            separation._uvr_models_dir = orig_fn  # type: ignore[assignment]
        msg = str(err) if err else ""
        check(f"{label} -> readable error", err is not None and all(k in msg for k in keywords), msg[:150])
        after = store.get_project(main_pid)
        check(f"{label}: old stems untouched", [s["id"] for s in after["stems"]] == before_ids and sorted(x.name for x in (pdir / "stems").iterdir()) == before_stems and not (pdir / ".tmp_sep").exists())

    # invalid vocal_model / nonexistent project / missing original
    job, res, err = run_task("separate", {"project_id": main_pid, "options": {"vocal_model": "bogus"}})
    check("invalid vocal_model -> readable error", err is not None and "不支持" in str(err) and "bogus" in str(err), str(err)[:100])
    job, res, err = run_task("separate", {"project_id": "p_does_not_exist"})
    check("nonexistent project -> readable error", err is not None and "不存在" in str(err), str(err)[:100])
    job, res, err = run_task("separate", {})
    check("missing project_id -> readable error", err is not None and "project_id" in str(err), str(err)[:100])
    # project whose original audio file is gone
    synth = _new_synth_project("missing-src", [("vocals.wav", "vocals", "人声", _sine(440.0, 0.2, seconds=1.0))])
    job, res, err = run_task("separate", {"project_id": synth["id"], "options": {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}})
    check("missing original audio -> readable error", err is not None and "原始音频" in str(err), str(err)[:100])


def test_mixer_synthetic() -> None:
    section("11. export_mix — 合成音频精确验证（gain/pan/muted/master/削波/mp3/错误）")
    import numpy as np

    s1 = _sine(440.0, 0.5, seconds=2.0)  # peak 0.5, rms 0.3536
    s2 = _sine(660.0, 0.25, seconds=2.0)  # peak 0.25, rms 0.1768
    proj = _new_synth_project("synth-mix", [("lead.wav", "vocals", "主唱", s1), ("aux.wav", "instrumental", "伴奏", s2)])
    pid = proj["id"]
    pdir = store.project_dir(pid)
    stems = {s["label"]: s["id"] for s in proj["stems"]}
    lead_id, aux_id = stems["主唱"], stems["伴奏"]
    lead_hash_before = _sha256(pdir / "stems/lead.wav")

    def _run(tracks, fmt="wav", master=0.0):
        job = RecJob("export_mix", {})
        params = {"project_id": pid, "tracks": tracks, "format": fmt, "master_gain_db": master}
        res = mixer.export_mix_task(job, params)
        return job, res

    def _export_peaks(res):
        p = Path(res["path"])
        assert p.is_file(), f"missing export {p}"
        data, sr, ch, width = _read_wav(p)
        return data, sr, ch, width

    # 11a) single track, 0 dB, pan 0 -> exact peak 0.5
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0, "muted": False}])
    check("result keys {rel,path,duration} + rel under exports/", set(res) == {"rel", "path", "duration"} and res["rel"].startswith("exports/mix_") and res["rel"].endswith(".wav") and Path(res["path"]).is_absolute(), f"{res}")
    check("export file lives in <project>/exports/", Path(res["path"]).parent == pdir / "exports" and (pdir / "exports" / Path(res["path"]).name).is_file(), str(Path(res["path"]).parent))
    data, sr, ch, width = _export_peaks(res)
    pk = _peak(data)
    check("WAV is 44.1k stereo PCM16", sr == 44100 and ch == 2 and width == 2, f"sr={sr} ch={ch} bits={width * 8}")
    check("duration = 2.0s (±0.01)", abs(res["duration"] - 2.0) < 0.01 and abs(data.shape[0] / 44100 - 2.0) < 0.01, f"res={res['duration']} samples={data.shape[0]}")
    check("pan=0, 0 dB -> peak ≈ 0.500 on both channels", abs(pk[0] - 0.5) < 0.003 and abs(pk[1] - 0.5) < 0.003, f"peak={pk}")
    exp_rms = 0.5 / math.sqrt(2)
    check("RMS ≈ 0.3536 (0.5/sqrt2)", abs(_rms(data) - exp_rms) < 0.005, f"rms={_rms(data):.4f}")

    # 11b) gain -6 dB -> half amplitude
    job, res = _run([{"stem_id": lead_id, "gain_db": -6.0, "pan": 0.0}])
    data, *_ = _export_peaks(res)
    pk6 = _peak(data)
    check("gain_db=-6 -> peak ≈ 0.2506", abs(pk6[0] - 0.5 * 10 ** (-6 / 20)) < 0.003 and abs(pk6[1] - 0.5 * 10 ** (-6 / 20)) < 0.003, f"peak={pk6}")
    check("gain -6/-0 RMS ratio ≈ 0.501", abs(_rms(data) / exp_rms - 10 ** (-6 / 20)) < 0.02, f"ratio={_rms(data) / exp_rms:.4f}")

    # 11c) pan hard left / hard right
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": -1.0}])
    data, *_ = _export_peaks(res)
    pkL = _peak(data)
    check("pan=-1 -> left 0.5, right ~0", abs(pkL[0] - 0.5) < 0.003 and pkL[1] < 0.002, f"peak={pkL}")
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 1.0}])
    data, *_ = _export_peaks(res)
    pkR = _peak(data)
    check("pan=+1 -> left ~0, right 0.5", pkR[0] < 0.002 and abs(pkR[1] - 0.5) < 0.003, f"peak={pkR}")
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": -0.5}])
    data, *_ = _export_peaks(res)
    pkH = _peak(data)
    check("pan=-0.5 -> equal-power-ish: L=0.5, R≈0.2706", abs(pkH[0] - 0.5) < 0.003 and abs(pkH[1] - 0.2706) < 0.004, f"peak={pkH}")
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0}, {"stem_id": aux_id, "gain_db": 0.0, "pan": 0.0}])
    data, *_ = _export_peaks(res)
    exp_peak = 0.5 + 0.25  # 440Hz and 660Hz peaks do not align exactly; bound instead
    pkS = _peak(data)
    check("two tracks sum (no clipping, peak ≤ 0.75 and > 0.6)", 0.6 < pkS[0] <= 0.7501 and 0.6 < pkS[1] <= 0.7501, f"peak={pkS}")
    exp_rms_sum = math.sqrt(0.5 ** 2 + 0.25 ** 2) / math.sqrt(2)
    check("two-track RMS ≈ sqrt(0.5²+0.25²)/√2 ≈ 0.3953", abs(_rms(data) - exp_rms_sum) < 0.006, f"rms={_rms(data):.4f}")

    # 11d) master gain -6 dB
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0}], master=-6.0)
    data, *_ = _export_peaks(res)
    pkM = _peak(data)
    check("master_gain_db=-6 halves the mix", abs(pkM[0] - 0.2506) < 0.003, f"peak={pkM}")

    # 11e) muted track skipped (identical bytes to single-track export; does not extend length)
    job, res_a = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0}])
    job, res_b = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0}, {"stem_id": aux_id, "gain_db": 3.0, "pan": 1.0, "muted": True}])
    data_a, *_ = _export_peaks(res_a)
    data_b, *_ = _export_peaks(res_b)
    check("muted track contributes nothing (audio identical)", np.array_equal(data_a, data_b), f"maxdiff={float(np.abs(data_a - data_b).max())}")

    # 11f) clipping logged when sum exceeds 0 dBFS
    job, res = _run([{"stem_id": lead_id, "gain_db": 6.0, "pan": 0.0}, {"stem_id": aux_id, "gain_db": 6.0, "pan": 0.0}])
    data, *_ = _export_peaks(res)
    pkC = _peak(data)
    check("clipping: hard sum clipped to 1.0", abs(pkC[0] - 1.0) < 0.001 and abs(pkC[1] - 1.0) < 0.001, f"peak={pkC}")
    check("clipping warning logged", any("削波" in l and "0 dBFS" in l for l in job.logs), str([l for l in job.logs if "削波" in l]))

    # 11g) mp3 export
    job, res = _run([{"stem_id": lead_id, "gain_db": 0.0, "pan": 0.0}], fmt="mp3")
    p_mp3 = Path(res["path"])
    info = media.probe(p_mp3)
    d_mp3 = media.decode_audio(p_mp3, sr=44100, channels=2)
    check("mp3 export: rel ends .mp3, file decodable", res["rel"].endswith(".mp3") and p_mp3.is_file() and info["format"] == "mp3", f"{res['rel']} {info['format']}")
    check("mp3 export: duration ~2.0s & audible", abs(info["duration"] - 2.0) < 0.15 and _rms(d_mp3) > 0.3, f"dur={info['duration']} rms={_rms(d_mp3):.3f}")
    leftover = [x.name for x in (pdir / "exports").iterdir() if x.name.startswith(".") or x.name.endswith(".tmp.wav")]
    check("no temp wav left in exports/", not leftover, str(leftover))

    # 11h) repeated export -> distinct timestamped files
    job, res1 = _run([{"stem_id": lead_id}])
    job, res2 = _run([{"stem_id": lead_id}])
    check("repeated export creates a new file (no overwrite)", res1["path"] != res2["path"] and Path(res1["path"]).is_file() and Path(res2["path"]).is_file(), f"{Path(res1['path']).name} / {Path(res2['path']).name}")

    # 11i) source stems untouched
    check("source stems untouched by export", (pdir / "stems/lead.wav").is_file() and _sha256(pdir / "stems/lead.wav") == lead_hash_before)

    # 11j) error paths
    err_cases = [
        ("empty tracks", {"project_id": pid, "tracks": [], "format": "wav"}, ["没有可导出", "音轨"]),
        ("all muted", {"project_id": pid, "tracks": [{"stem_id": lead_id, "muted": True}], "format": "wav"}, ["静音"]),
        ("unknown stem", {"project_id": pid, "tracks": [{"stem_id": "s_nope", "gain_db": 0}], "format": "wav"}, ["音轨不存在"]),
        ("unknown project", {"project_id": "p_nope", "tracks": [{"stem_id": lead_id}], "format": "wav"}, ["项目不存在"]),
        ("invalid format", {"project_id": pid, "tracks": [{"stem_id": lead_id}], "format": "ogg"}, ["不支持", "ogg"]),
        ("bad gain", {"project_id": pid, "tracks": [{"stem_id": lead_id, "gain_db": "loud"}], "format": "wav"}, ["gain_db", "数字"]),
        ("bad track entry", {"project_id": pid, "tracks": ["nope"], "format": "wav"}, ["格式"]),
    ]
    for label, params, keywords in err_cases:
        try:
            mixer.export_mix_task(RecJob("export_mix", {}), params)
            check(f"export error ({label}) -> readable error", False)
        except RuntimeError as exc:
            check(f"export error ({label}) -> readable error", all(k in str(exc) for k in keywords), str(exc)[:110])

    # 11k) a deleted project mid-export is not recreated (simulate: project dir removed before task)
    gone = _new_synth_project("gone", [("a.wav", "vocals", "人声", s1)])
    shutil.rmtree(store.project_dir(gone["id"]))
    try:
        mixer.export_mix_task(RecJob("export_mix", {}), {"project_id": gone["id"], "tracks": [{"stem_id": gone["stems"][0]["id"]}], "format": "wav"})
        check("deleted project -> readable error, no ghost dir", False)
    except RuntimeError as exc:
        check("deleted project -> readable error, no ghost dir", "项目" in str(exc) and not store.project_dir(gone["id"]).exists(), str(exc)[:100])


def test_mixer_files() -> None:
    """v0.2 CONTRACT_V2 §5: export_mix files mode (standalone tool mixer)."""
    section("11b. export_mix — files 模式（独立工具混音台，v0.2）")
    import numpy as np

    ws = config.WORKSPACE.resolve()
    uploads = config.UPLOADS_DIR.resolve()
    uploads.mkdir(parents=True, exist_ok=True)
    lead_wav = uploads / "tool_lead.wav"
    aux_wav = uploads / "tool_aux.wav"
    mp3_in = uploads / "tool_track.mp3"
    media.write_wav_pcm16(lead_wav, _sine(440.0, 0.5, 2.0), 44100)
    media.write_wav_pcm16(aux_wav, _sine(660.0, 0.25, 2.0), 44100)
    media.encode_mp3(lead_wav, mp3_in, "192k")
    txt_in = uploads / "tool_not_audio.txt"
    txt_in.write_text("this is not audio", "utf-8")
    lead_hash_before = _sha256(lead_wav)
    mp3_hash_before = _sha256(mp3_in)
    ws_exports = ws / "exports"
    projects_before = sorted(d.name for d in config.PROJECTS_DIR.iterdir() if d.is_dir())
    pre = sorted(x.name for x in ws_exports.iterdir() if x.is_file()) if ws_exports.is_dir() else []
    check("tracks-mode exports did not leak into workspace/exports", pre == [], str(pre))

    def _run_files(items, fmt="wav", master=0.0, extra=None):
        job = RecJob("export_mix", {})
        params = {"files": items, "format": fmt, "master_gain_db": master}
        if extra:
            params.update(extra)
        res = mixer.export_mix_task(job, params)
        return job, res

    # 1) single wav file, 0 dB, pan 0 -> peak 0.5; output in WORKSPACE/exports; rel relative to workspace
    job, res = _run_files([{"path": str(lead_wav), "gain_db": 0.0, "pan": 0.0, "muted": False}])
    out = Path(res["path"])
    check("files mode: result keys exactly {rel,path,duration}", set(res) == {"rel", "path", "duration"}, str(sorted(res)))
    check("files mode: output written to WORKSPACE/exports/mix_*", out.parent == ws_exports and out.is_file() and out.name.startswith("mix_") and out.suffix == ".wav", f"{out.parent} / {out.name}")
    check("files mode: path is absolute; rel is relative to workspace and resolves to it", Path(res["path"]).is_absolute() and res["rel"].startswith("exports/mix_") and (ws / res["rel"]).resolve() == out.resolve(), f"rel={res['rel']} path={res['path']}")
    data, sr, ch, width = _read_wav(out)
    pk = _peak(data)
    check("files mode: WAV 44.1k stereo PCM16, 2.0s", sr == 44100 and ch == 2 and width == 2 and abs(res["duration"] - 2.0) < 0.01 and abs(data.shape[0] / 44100 - 2.0) < 0.01, f"sr={sr} ch={ch} bits={width * 8} dur={res['duration']}")
    check("files mode: single file 0 dB/pan 0 -> peak ≈ 0.500 both channels", abs(pk[0] - 0.5) < 0.003 and abs(pk[1] - 0.5) < 0.003, f"peak={pk}")
    check("files mode: progress monotonic 0..100, stages 准备音轨/混音计算/导出混音", _monotonic(job.trace) and job.trace[-1] == 100.0 and {"准备音轨", "混音计算", "导出混音"} <= set(job.stages), f"trace={job.trace[:5]}... stages={list(dict.fromkeys(job.stages))}")

    # 2) multiple files: shared sum logic (same numbers as tracks mode)
    job, res = _run_files([
        {"path": str(lead_wav), "gain_db": 0.0, "pan": 0.0},
        {"path": str(aux_wav), "gain_db": 0.0, "pan": 0.0},
    ])
    data, *_ = _read_wav(Path(res["path"]))
    pk = _peak(data)
    exp_rms_sum = math.sqrt(0.5 ** 2 + 0.25 ** 2) / math.sqrt(2)
    check("files mode: two files hard-summed (peak ~0.714, RMS ≈ 0.3953)", 0.6 < pk[0] <= 0.7501 and abs(_rms(data) - exp_rms_sum) < 0.006, f"peak={pk} rms={_rms(data):.4f}")

    # 3) gain / pan / master reuse the exact shared logic (0.5 -> -6dB -6dB, hard left)
    job, res = _run_files([{"path": str(lead_wav), "gain_db": -6.0, "pan": -1.0}], master=-6.0)
    data, *_ = _read_wav(Path(res["path"]))
    pk = _peak(data)
    exp = 0.5 * 10 ** (-6 / 20) * 10 ** (-6 / 20)
    check("files mode: gain_db/pan/master_gain shared logic (L≈0.1256, R≈0)", abs(pk[0] - exp) < 0.003 and pk[1] < 0.002, f"peak={pk} expected={exp:.4f}")

    # 4) muted file contributes neither audio nor length (bytes identical to single-track export)
    job, res_a = _run_files([
        {"path": str(lead_wav), "gain_db": 0.0, "pan": 0.0},
        {"path": str(aux_wav), "gain_db": 3.0, "pan": 1.0, "muted": True},
    ])
    job, res_b = _run_files([{"path": str(lead_wav), "gain_db": 0.0, "pan": 0.0}])
    check("files mode: muted file contributes nothing (audio bytes identical)", _sha256(Path(res_a["path"])) == _sha256(Path(res_b["path"])), f"{res_a['rel']} vs {res_b['rel']}")

    # 5) mp3 input -> mp3 output; mp3 input -> wav output; same file twice sums
    job, res = _run_files([{"path": str(mp3_in), "gain_db": 0.0, "pan": 0.0}], fmt="mp3")
    p_mp3 = Path(res["path"])
    info = media.probe(p_mp3)
    check("files mode: mp3 input + mp3 output (format mp3, duration ≈ 2.0s, rel under exports/)", res["rel"].startswith("exports/mix_") and res["rel"].endswith(".mp3") and p_mp3.parent == ws_exports and info["format"] == "mp3" and abs(info["duration"] - 2.0) < 0.15, f"{res['rel']} {info['format']} {info['duration']}s")
    check("files mode: mp3 output audible (RMS > 0.3)", _rms(media.decode_audio(p_mp3, sr=44100, channels=2)) > 0.3, f"rms={_rms(media.decode_audio(p_mp3, sr=44100, channels=2)):.3f}")
    job, res = _run_files([{"path": str(mp3_in), "gain_db": 0.0, "pan": 0.0}, {"path": str(mp3_in), "gain_db": 0.0, "pan": 0.0}])
    data, *_ = _read_wav(Path(res["path"]))
    pk = _peak(data)
    check("files mode: mp3 input decoded to WAV & duplicate file summed (peak ~1.0)", Path(res["path"]).suffix == ".wav" and 0.85 < pk[0] <= 1.0001, f"peak={pk}")

    # 6) repeated export -> distinct names; exports dir clean (only mix_*, no temp wav)
    job, r1 = _run_files([{"path": str(lead_wav)}])
    job, r2 = _run_files([{"path": str(lead_wav)}])
    exports_now = sorted(x.name for x in ws_exports.iterdir())
    check("files mode: repeated exports get distinct timestamped names", r1["path"] != r2["path"] and Path(r1["path"]).is_file() and Path(r2["path"]).is_file(), f"{Path(r1['path']).name} / {Path(r2['path']).name}")
    check("files mode: workspace/exports only contains mix_* files, no temp leftovers", all(n.startswith("mix_") and n.endswith((".wav", ".mp3")) for n in exports_now) and len(exports_now) >= 7, str(exports_now))
    check("files mode: source files untouched", _sha256(lead_wav) == lead_hash_before and _sha256(mp3_in) == mp3_hash_before and lead_wav.is_file())

    # 7) path confinement / validation errors (all readable Chinese, no export written)
    outside = MP3_SONG  # ~/Downloads/... -> outside WORKSPACE
    symlink_in = uploads / "escape_link.wav"
    try:
        if symlink_in.exists() or symlink_in.is_symlink():
            symlink_in.unlink()
        os.symlink(outside, symlink_in)
    except OSError:
        symlink_in = None  # type: ignore[assignment]
    err_cases: list[tuple[str, dict, list[str]]] = [
        ("neither tracks nor files", {}, ["没有可导出", "音轨"]),
        ("both lists empty", {"tracks": [], "files": []}, ["没有可导出"]),
        ("outside absolute path", {"files": [{"path": str(outside)}]}, ["路径无效", "工作区"]),
        ("relative path resolving outside workspace", {"files": [{"path": os.path.relpath("/etc/hosts", str(Path.cwd()))}]}, ["路径无效", "工作区"]),
        ("path traversal with ..", {"files": [{"path": str(uploads / ".." / ".." / ".." / "etc" / "passwd")}]}, ["路径无效", "工作区"]),
        ("directory inside workspace", {"files": [{"path": str(uploads)}]}, ["路径无效", "目录"]),
        ("missing path", {"files": [{"path": ""}]}, ["缺少音频路径"]),
        ("nonexistent file inside workspace", {"files": [{"path": str(uploads / "nope.wav")}]}, ["不存在"]),
        ("non-audio file inside workspace", {"files": [{"path": str(txt_in)}]}, ["音频解码失败"]),
        ("empty files list", {"files": []}, ["没有可导出"]),
        ("tracks and files both provided", {"files": [{"path": str(lead_wav)}], "tracks": [{"stem_id": "s_x"}]}, ["二选一"]),
        ("all files muted", {"files": [{"path": str(lead_wav), "muted": True}]}, ["静音"]),
        ("invalid format", {"files": [{"path": str(lead_wav)}], "format": "ogg"}, ["不支持", "ogg"]),
        ("bad entry type", {"files": ["nope"]}, ["格式"]),
        ("bad gain", {"files": [{"path": str(lead_wav), "gain_db": "loud"}]}, ["gain_db", "数字"]),
        ("files not a list", {"files": "tool_lead.wav"}, ["files", "列表"]),
    ]
    if symlink_in is not None:
        err_cases.insert(2, ("symlink escaping workspace", {"files": [{"path": str(symlink_in)}]}, ["路径无效", "工作区"]))
    before_names = {x.name for x in ws_exports.iterdir()}
    for label, params, keywords in err_cases:
        try:
            mixer.export_mix_task(RecJob("export_mix", {}), params)
            check(f"files mode error ({label}) -> readable error", False)
        except RuntimeError as exc:
            check(f"files mode error ({label}) -> readable error", all(k in str(exc) for k in keywords), str(exc)[:130])
    after_names = {x.name for x in ws_exports.iterdir()}
    check("files mode: rejected requests wrote no export file", after_names == before_names, f"new={sorted(after_names - before_names)}")

    # 8) files mode is project-independent: bogus project_id ignored; tracks=[] + files works
    job, res = _run_files([{"path": str(lead_wav)}], extra={"project_id": "p_nope", "tracks": []})
    check("files mode ignores project_id / empty tracks (no project needed)", Path(res["path"]).parent == ws_exports and Path(res["path"]).is_file(), res["rel"])
    # relative path that resolves inside WORKSPACE is accepted (plain resolve() semantics, like bridge.audio_file)
    rel_inside = os.path.relpath(str(lead_wav), str(Path.cwd()))
    job, res = _run_files([{"path": rel_inside, "gain_db": 0.0, "pan": 0.0}])
    check("files mode: relative path resolving inside workspace accepted", Path(res["path"]).is_file() and Path(res["path"]).parent == ws_exports, f"{rel_inside} -> {res['rel']}")
    # files mode never creates or touches project directories
    projects_after = sorted(d.name for d in config.PROJECTS_DIR.iterdir() if d.is_dir())
    check("files mode: no project directories created/modified", projects_after == projects_before, f"delta={sorted(set(projects_after) ^ set(projects_before))}")
    # tracks mode still writes to the project dir (not workspace/exports)
    synth = _new_synth_project("tracks-vs-files", [("a.wav", "vocals", "人声", _sine(440.0, 0.3, 1.0))])
    res_tr = mixer.export_mix_task(RecJob("export_mix", {}), {"project_id": synth["id"], "tracks": [{"stem_id": synth["stems"][0]["id"]}], "format": "wav"})
    tr_path = Path(res_tr["path"])
    check("tracks mode unchanged: writes to <project>/exports, rel relative to project", tr_path.parent == store.project_dir(synth["id"]) / "exports" and res_tr["rel"] == f"exports/{tr_path.name}" and (store.project_dir(synth["id"]) / res_tr["rel"]).resolve() == tr_path.resolve(), f"{res_tr['rel']} -> {tr_path}")


def test_mixer_real(ctx: dict) -> None:
    section("12. export_mix — 真实分离 stems + 桥接 Api 线程调用 + payload")
    main_pid = ctx.get("main_pid")
    if not main_pid or not store.get_project(main_pid):
        skip("real export_mix", "no separated project")
        return
    p = store.get_project(main_pid)
    pdir = store.project_dir(main_pid)
    by_kind = {s["kind"]: s for s in p["stems"]}
    instr, voc = by_kind["instrumental"], by_kind["vocals"]
    src_hash_i = _sha256(pdir / instr["rel"])
    src_hash_v = _sha256(pdir / voc["rel"])
    tracks = [
        {"stem_id": instr["id"], "gain_db": -2.0, "pan": -0.3, "muted": False},
        {"stem_id": voc["id"], "gain_db": 1.0, "pan": 0.2, "muted": False},
    ]
    with timed("export_real_wav"):
        job = RecJob("export_mix", {})
        res = mixer.export_mix_task(job, {"project_id": main_pid, "tracks": tracks, "format": "wav", "master_gain_db": -1.0})
    p_out = Path(res["path"])
    data, sr, ch, width = _read_wav(p_out)
    info = media.probe(p_out)
    check("real 2-track WAV export succeeds", p_out.is_file() and res["rel"].startswith("exports/mix_") and res["rel"].endswith(".wav"), f"{res['rel']} {p_out.stat().st_size} bytes")
    check("real export: 44.1k stereo PCM16, duration matches max stem", sr == 44100 and ch == 2 and width == 2 and abs(res["duration"] - p["source"]["duration"]) < 0.2, f"dur={res['duration']} src={p['source']['duration']}")
    check("real export: non-silent, not clipped", _rms(data) > 0.01 and float(_peak(data).max()) <= 1.0, f"rms={_rms(data):.4f} peak={float(_peak(data).max()):.3f}")
    check("real export: source stems untouched", _sha256(pdir / instr["rel"]) == src_hash_i and _sha256(pdir / voc["rel"]) == src_hash_v)
    check("real export: progress monotonic 0..100", _monotonic(job.trace) and job.trace[-1] == 100.0, str(job.trace[:8]))
    print(f"  real export: {res['rel']} {info['duration']}s {p_out.stat().st_size} bytes (elapsed {_TIMINGS.get('export_real_wav')}s)", flush=True)

    # muted vocals -> identical to instrumental-only export
    res_solo = mixer.export_mix_task(RecJob("export_mix", {}), {"project_id": main_pid, "tracks": [tracks[0]], "format": "wav", "master_gain_db": -1.0})
    res_mut = mixer.export_mix_task(RecJob("export_mix", {}), {"project_id": main_pid, "tracks": [tracks[0], dict(tracks[1], muted=True)], "format": "wav", "master_gain_db": -1.0})
    check("real export: muted vocals == instrumental-only (bytes identical)", _sha256(Path(res_solo["path"])) == _sha256(Path(res_mut["path"])))

    # real mp3 export
    job = RecJob("export_mix", {})
    res_mp3 = mixer.export_mix_task(job, {"project_id": main_pid, "tracks": tracks, "format": "mp3", "master_gain_db": 0.0})
    p_mp3 = Path(res_mp3["path"])
    mp3_info = media.probe(p_mp3)
    check("real mp3 export: format mp3 & duration matches", res_mp3["rel"].endswith(".mp3") and mp3_info["format"] == "mp3" and abs(mp3_info["duration"] - p["source"]["duration"]) < 0.25, f"{mp3_info['format']} {mp3_info['duration']}s")
    check("real mp3 export: decodable & non-silent", _rms(media.decode_audio(p_mp3, sr=44100, channels=2)) > 0.01)

    # exports dir has no temp leftovers
    exports = sorted(x.name for x in (pdir / "exports").iterdir())
    check("real exports dir only mix_* files", all(n.startswith("mix_") and n.endswith((".wav", ".mp3")) for n in exports) and len(exports) >= 4, str(exports))

    # bridge Api: state, audio(), async export_mix through JobManager
    api = Api()
    state = api.get_state()
    check("Api.get_state(): tasks include import/separate/export_mix", {"import", "separate", "export_mix"} <= set(state.get("tasks", [])), str(state.get("tasks")))
    check("Api.get_state(): separation/mixer loaded without task_errors", not ({"separation", "mixer"} & set((state.get("task_errors") or {}).keys())), str(state.get("task_errors")))
    check("Api.get_state(): project with stems listed", any(pr["id"] == main_pid and len(pr.get("stems", [])) == 2 for pr in state["projects"]))
    audio_payload = api.audio(main_pid, voc["id"])
    raw = base64.b64decode(audio_payload["b64"])
    check("bridge api.audio() returns mp3 payload {b64,peaks,duration,format}", set(audio_payload) == {"b64", "peaks", "duration", "format"} and len(audio_payload["peaks"]) == 1500 and audio_payload["format"] == "mp3" and (raw[:3] == b"ID3" or raw[0] == 0xFF), f"b64={len(audio_payload['b64'])} dur={audio_payload['duration']}")
    # async export via JobManager (runs in a worker thread)
    jid = api.submit("export_mix", {"project_id": main_pid, "tracks": [tracks[0]], "format": "wav", "master_gain_db": 0.0})["id"]
    jobdict = None
    deadline = time.time() + 60
    while time.time() < deadline:
        jd = api.job(jid)
        if jd and jd["status"] in ("done", "error"):
            jobdict = jd
            break
        time.sleep(0.15)
    check("bridge api.submit('export_mix') runs in JobManager thread & completes", jobdict is not None and jobdict["status"] == "done" and Path(jobdict["result"]["path"]).is_file(), f"status={jobdict['status'] if jobdict else 'timeout'} result={jobdict.get('result') if jobdict else None}")
    if jobdict and jobdict["status"] == "done":
        check("async export result rel/path/duration valid", jobdict["result"]["rel"].startswith("exports/") and Path(jobdict["result"]["path"]).is_file() and jobdict["result"]["duration"] > 0)
        check("async export file landed in project exports/", Path(jobdict["result"]["path"]).parent == pdir / "exports", str(Path(jobdict["result"]["path"]).parent))


def test_final_cleanup(ctx: dict) -> None:
    section("13. 最终清理与项目目录审计")
    dirs = [d for d in config.PROJECTS_DIR.iterdir() if d.is_dir()]
    bad = []
    for d in dirs:
        pj = d / "project.json"
        if not pj.is_file():
            bad.append(f"{d.name}: no project.json")
            continue
        try:
            proj = json.loads(pj.read_text("utf-8"))
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{d.name}: bad json {exc}")
            continue
        name = d.name
        for p in d.rglob("*"):
            rel = str(p.relative_to(d))
            if p.is_dir():
                if p.name.startswith(".tmp"):
                    bad.append(f"{name}: leftover tmp dir {rel}")
                continue
            if p.name.startswith(".tmp") or p.name.endswith(".part") or ".part" in p.name:
                bad.append(f"{name}: leftover temp file {rel}")
            if p.suffix.lower() == ".wav" and not (rel.startswith("stems/") or rel.startswith("original/") or rel.startswith("exports/")):
                bad.append(f"{name}: stray wav {rel}")
        # stems dir must match JSON exactly
        if proj.get("state") == "separated":
            stems_dir = d / "stems"
            on_disk = sorted(x.name for x in stems_dir.iterdir()) if stems_dir.is_dir() else []
            in_json = sorted(Path(s["rel"]).name for s in proj.get("stems", []))
            if on_disk != in_json:
                bad.append(f"{name}: stems dir {on_disk} != json {in_json}")
            for s in proj.get("stems", []):
                if not (d / s["rel"]).is_file():
                    bad.append(f"{name}: missing stem file {s['rel']}")
    check("every project dir clean: only expected files, stems/ == JSON, no tmp/wav leftovers", not bad, "; ".join(bad[:6]) if bad else f"audited {len(dirs)} projects")
    # completed separate projects keep their original + stems only
    for pid in [ctx.get("main_pid"), ctx.get("multi_pid")]:
        if not pid or not store.get_project(pid):
            continue
        d = store.project_dir(pid)
        files = sorted(str(x.relative_to(d)) for x in d.rglob("*") if not x.is_dir())
        allowed = ["project.json"]
        for sub in ("original", "stems", "exports"):
            sd = d / sub
            if sd.is_dir():
                allowed += [f"{sub}/{x.name}" for x in sd.iterdir() if x.is_file()]
        check(f"project {pid}: no unexpected files", files == sorted(allowed), f"extra={sorted(set(files) - set(allowed))}")


# =========================================================================== main
def main() -> int:
    print("MusicCover Studio — pipeline self-test (task-2)", flush=True)
    print(f"repo: {REPO}", flush=True)
    print(f"temp workspace: {_WORKSPACE}", flush=True)
    print(f"python: {sys.executable}", flush=True)
    print(f"settings: {json.dumps(SETTINGS, ensure_ascii=False)}", flush=True)
    print(f"env: ffmpeg={FFMPEG} ncm={NCM_SONG.is_file()} mp3={MP3_SONG.is_file()}", flush=True)

    ctx: dict = {}
    try:
        test_deps()
        test_ncm_unit()
        imp = test_import()
        ctx["ncm_pid"] = imp.get("results", {}).get("ncm_pid")
        test_ephemeral_import()
        test_media(ctx.get("ncm_audio") if isinstance(imp.get("ncm_audio"), Path) else None)
        sep_ctx = test_separate(None)
        ctx.update(sep_ctx)
        ctx.update(test_reseparation())
        test_diarization()
        ctx.update(test_diarization_flow())
        ctx.update(test_real_diarization())
        test_fallback_and_delete()
        test_preflight_errors(ctx.get("main_pid"))
        test_mixer_synthetic()
        test_mixer_files()
        test_mixer_real(ctx)
        test_final_cleanup(ctx)
    except Exception as exc:  # noqa: BLE001 - a crashed section must still produce a report
        import traceback

        traceback.print_exc()
        check("test runner completed without unexpected exception", False, f"{type(exc).__name__}: {exc}")

    # ------------------------------------------------------------------ summary
    passed = [r for r in _RESULTS if r["ok"] and not r.get("skipped")]
    skipped = [r for r in _RESULTS if r.get("skipped")]
    failed = [r for r in _RESULTS if not r["ok"]]
    total_elapsed = round(time.time() - _T0, 1)
    print("\n" + "=" * 72, flush=True)
    print(f"SUMMARY: {len(passed)} passed, {len(skipped)} skipped, {len(failed)} failed  (total {total_elapsed}s)", flush=True)
    if _TIMINGS:
        print("timings:", json.dumps(_TIMINGS, ensure_ascii=False), flush=True)
    if failed:
        print("\nFAILED CHECKS:", flush=True)
        for r in failed:
            print(f"  - [{r['section']}] {r['name']} {('— ' + r['detail']) if r['detail'] else ''}", flush=True)
    print(f"temp workspace: {_WORKSPACE}", flush=True)
    keep = _ARGS.keep or bool(failed)
    if keep:
        print("kept temp workspace for inspection (remove manually):", _TMP_ROOT, flush=True)
    else:
        shutil.rmtree(_TMP_ROOT, ignore_errors=True)
        print("temp workspace removed.", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
