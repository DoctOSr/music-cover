"""Shared helpers for MusicCover Studio QA tests (stdlib + numpy/soundfile only).

Design:
- Every test run gets an isolated workspace under ``$MUSIC_COVER_QA_ROOT/workspace``
  (default ``/tmp/music-cover-qa/default/workspace``), never the repo's real workspace.
- ``settings.json`` points at this machine's real engines/models (UVR env, Applio, UVR models)
  but uses a *cloned* RVC models dir so training / delete tests never touch
  /Users/music/tool/models/rvc.
- Run one module per process via ``python tests/run_all.py``; it cleans the module workspace
  first. ``python -m unittest discover -s tests`` also works (all under the default root).

No pytest required: tests are plain ``unittest``.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
import wave
from pathlib import Path

# --------------------------------------------------------------------------- paths
REPO = Path(__file__).resolve().parent.parent
TOOLS = Path(os.environ.get("MUSIC_COVER_TOOLS", "/Users/music/tool"))
BRIDGE_PY = TOOLS / "envs" / "uvr" / "bin" / "python"
RVC_DIR = TOOLS / "rvc" / "Applio"
RVC_PY = RVC_DIR / ".venv" / "bin" / "python"
UVR_MODELS_SRC = TOOLS / "models" / "uvr"
RVC_MODELS_SRC = TOOLS / "models" / "rvc"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

# real user media (never modified)
HOME = Path.home()
SONGS = {
    "xianye": HOME / "Downloads" / "颜人中 - 夏夜最后的烟火.mp3",
    "fangdong": HOME / "Downloads" / "房东的猫+-+你是我最愚蠢的一次浪漫.mp3",
}
NCMS = {
    "xianye": HOME / "Music" / "网易云音乐" / "颜人中 - 夏夜最后的烟火.ncm",
    "gouzhi_sweet": HOME / "Music" / "网易云音乐" / "欣小萌,ilem - 勾指起誓 (甜美版伴奏).ncm",
    "gouzhi_vocaloid": HOME / "Music" / "网易云音乐" / "洛天依Official,ilem - 勾指起誓 (Vocaloid版伴奏).ncm",
}

QA_ROOT = Path(os.environ.get("MUSIC_COVER_QA_ROOT", "/tmp/music-cover-qa/default")).resolve()
WORKSPACE = QA_ROOT / "workspace"
MEDIA = QA_ROOT / "media"
EVIDENCE = QA_ROOT / "evidence"
# diarization models: prefer QA asset cache, fall back to the dev repo workspace
DIAR_ASSETS = Path(os.environ.get("MUSIC_COVER_QA_DIAR_ASSETS", "/tmp/music-cover-qa/assets/diarization"))
DIAR_FALLBACK = REPO / "workspace" / "models" / "diarization"

# Real timings recorded by tests -> merged into the report.
_TIMINGS: dict[str, dict] = {}


# --------------------------------------------------------------------------- ffmpeg helpers
def _run(cmd: list[str], timeout: float = 120, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)


def ffprobe(path: str | Path) -> dict:
    """Return {duration, sample_rate, channels, codec_name, bits_per_sample, size, format_name}."""
    p = Path(path)
    out = {
        "path": str(p),
        "exists": p.is_file(),
        "size": p.stat().st_size if p.is_file() else 0,
    }
    if not p.is_file():
        return out
    proc = _run(
        [FFPROBE, "-v", "error", "-show_entries",
         "format=duration,size,format_name:stream=codec_type,codec_name,sample_rate,channels,bits_per_sample",
         "-of", "json", str(p)],
        timeout=60,
    )
    if proc.returncode != 0:
        out["error"] = proc.stderr.strip()[:500]
        return out
    try:
        data = json.loads(proc.stdout)
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"bad ffprobe json: {exc}"
        return out
    fmt = data.get("format") or {}
    try:
        out["duration"] = round(float(fmt.get("duration") or 0.0), 3)
    except (TypeError, ValueError):
        out["duration"] = 0.0
    out["format_name"] = fmt.get("format_name")
    for st in data.get("streams") or []:
        if st.get("codec_type") == "audio":
            for k in ("codec_name", "sample_rate", "channels", "bits_per_sample"):
                if st.get(k) is not None:
                    out[k] = int(st[k]) if k in ("sample_rate", "channels", "bits_per_sample") else st[k]
            break
    return out


def duration(path: str | Path) -> float:
    return float(ffprobe(path).get("duration") or 0.0)


def read_audio(path: str | Path, max_seconds: float | None = None):
    """Return (samples float32 [n, ch], sample_rate) decoded via soundfile (ffmpeg fallback)."""
    import numpy as np
    import soundfile as sf

    p = Path(path)
    try:
        data, sr = sf.read(str(p), dtype="float32", always_2d=True)
    except Exception:
        tmp = EVIDENCE / f"_decode_{p.stem}.wav"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        proc = _run([FFMPEG, "-y", "-v", "error", "-i", str(p), "-ar", "44100", "-ac", "2", str(tmp)], timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(f"cannot decode {p}: {proc.stderr[:300]}")
        data, sr = sf.read(str(tmp), dtype="float32", always_2d=True)
    if max_seconds is not None:
        data = data[: int(sr * max_seconds)]
    return data, int(sr)


def audio_stats(path: str | Path, max_seconds: float | None = None) -> dict:
    """RMS (linear + dBFS), peak, channel balance, non-silent ratio."""
    import numpy as np

    data, sr = read_audio(path, max_seconds=max_seconds)
    if data.size == 0:
        return {"duration": 0.0, "sr": sr, "rms": 0.0, "rms_db": -999.0, "peak": 0.0, "silent_ratio": 1.0,
                "frames": 0}
    mono = data.mean(axis=1)
    rms = float(np.sqrt(np.mean(mono ** 2)))
    peak = float(np.max(np.abs(data)))
    # frame-level silence ratio (50 ms frames below -60 dBFS)
    hop = max(1, int(sr * 0.05))
    fr = mono[: (len(mono) // hop) * hop].reshape(-1, hop)
    frame_rms = np.sqrt(np.mean(fr ** 2, axis=1)) if len(fr) else np.array([0.0])
    silent_ratio = float(np.mean(frame_rms < 1e-3)) if len(fr) else 1.0
    per_ch = [float(np.sqrt(np.mean(data[:, c] ** 2))) for c in range(data.shape[1])]
    return {
        "duration": round(len(data) / sr, 3),
        "sr": sr,
        "channels": int(data.shape[1]),
        "rms": rms,
        "rms_db": round(20 * np.log10(max(rms, 1e-9)), 2),
        "peak": round(peak, 4),
        "silent_ratio": round(silent_ratio, 3),
        "per_channel_rms": [round(x, 5) for x in per_ch],
        "frames": int(len(data)),
    }


def make_clip(src: str | Path, dst: str | Path, start: float, dur: float, fmt: str = "wav",
              sr: int = 44100, channels: int = 2) -> Path:
    """Cut a clip with ffmpeg; re-encodes (safe for mp3/ncm-derived sources)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-y", "-v", "error", "-ss", f"{start}", "-t", f"{dur}", "-i", str(src),
           "-ar", str(sr), "-ac", str(channels)]
    if fmt == "mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", "192k", str(dst)]
    elif fmt == "wav":
        cmd += ["-c:a", "pcm_s16le", str(dst)]
    else:
        cmd += [str(dst)]
    proc = _run(cmd, timeout=180)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg clip failed: {proc.stderr[:400]}")
    return dst


def make_concat_clip(pairs: list[tuple[str | Path, float, float]], dst: str | Path, fmt: str = "mp3") -> Path:
    """Concatenate (src, start, dur) slices into one clip (re-encoded 44.1k stereo)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-y", "-v", "error"]
    for src, start, dur in pairs:
        cmd += ["-ss", f"{start}", "-t", f"{dur}", "-i", str(src)]
    n = len(pairs)
    streams = "".join(f"[{i}:a]" for i in range(n))
    cmd += ["-filter_complex", f"{streams}concat=n={n}:v=0:a=1[out]", "-map", "[out]",
            "-ar", "44100", "-ac", "2"]
    cmd += ["-c:a", "libmp3lame", "-b:a", "192k", str(dst)] if fmt == "mp3" else ["-c:a", "pcm_s16le", str(dst)]
    proc = _run(cmd, timeout=180)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg concat failed: {proc.stderr[:400]}")
    return dst


def ncm_to_mp3(src: str | Path, dst: str | Path) -> Path:
    """Decrypt NCM with the same ncmdump library the app uses (for test fixtures only)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    import ncmdump  # bridge env

    # ncmdump.dump(input_path, output_path=None, skip=True): 2nd arg is the output *file* path
    ncmdump.dump(str(src), str(dst))
    if dst.is_file():
        return dst
    raise RuntimeError(f"ncmdump produced nothing for {src} -> {dst}")


# --------------------------------------------------------------------------- env / workspace
def _clone_dir(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    if shutil.which("cp") and sys.platform == "darwin":
        proc = _run(["cp", "-Rc", str(src), str(dst)], timeout=300)
        if proc.returncode == 0 and dst.is_dir():
            return
        if dst.exists():
            shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)


def setup_env(clean: bool = False) -> dict:
    """Create the isolated workspace, write settings, seed test01, set MUSIC_COVER_DATA.

    Safe to call from every test module; only cleans when ``clean=True``.
    Returns the resolved settings dict.
    """
    if clean and QA_ROOT.exists():
        shutil.rmtree(QA_ROOT, ignore_errors=True)
    for d in (WORKSPACE, MEDIA, EVIDENCE):
        d.mkdir(parents=True, exist_ok=True)
    os.environ["MUSIC_COVER_DATA"] = str(WORKSPACE)

    rvc_models_dir = WORKSPACE / "models" / "rvc"
    rvc_models_dir.mkdir(parents=True, exist_ok=True)
    test01_src = RVC_MODELS_SRC / "test01"
    if test01_src.is_dir():
        _clone_dir(test01_src, rvc_models_dir / "test01")
    # seed diarization models into the isolated workspace when available, so the
    # multi-speaker path can be exercised for real (deps become empty in that workspace)
    diar_dst = WORKSPACE / "models" / "diarization"
    diar_src = DIAR_ASSETS if DIAR_ASSETS.is_dir() else DIAR_FALLBACK
    if diar_src.is_dir() and not diar_dst.exists():
        _clone_dir(diar_src, diar_dst)

    settings = {
        "uvr_python": str(BRIDGE_PY),
        "rvc_dir": str(RVC_DIR),
        "rvc_python": str(RVC_PY),
        "uvr_models_dir": str(UVR_MODELS_SRC),
        "rvc_models_dir": str(rvc_models_dir),
        "ffmpeg": FFMPEG,
    }
    (WORKSPACE / "settings.json").write_text(json.dumps(settings, indent=2, ensure_ascii=False), "utf-8")

    # import path
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from backend import config

    config.invalidate_settings_cache()
    return settings


def fresh_workspace(tag: str) -> Path:
    """Create an empty workspace dir (for subprocess-based empty-state tests)."""
    d = QA_ROOT / f"fresh_{tag}"
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "workspace").mkdir(parents=True, exist_ok=True)
    return d / "workspace"


def adopt_project(module: str, predicate) -> dict | None:
    """Copy a finished project from another QA module workspace into this module's workspace.

    Used only to avoid re-running expensive real UVR separations in later modules
    (training / UI prep). The adopted project is a genuine output of the real pipeline.
    ``predicate(project_dir, project_dict) -> bool`` selects it.
    """
    src_root = QA_ROOT.parent / module / "workspace" / "projects"
    if not src_root.is_dir():
        return None
    try:
        dirs = sorted(src_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for pd in dirs:
        pj = pd / "project.json"
        if not pj.is_file():
            continue
        try:
            proj = json.loads(pj.read_text("utf-8"))
        except Exception:
            continue
        if proj.get("id") != pd.name:
            continue
        try:
            if not predicate(pd, proj):
                continue
        except Exception:
            continue
        dst = WORKSPACE / "projects" / pd.name
        if dst.exists():
            shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(pd, dst)
        return proj
    return None


def bridge_env(extra: dict | None = None) -> dict:
    env = dict(os.environ)
    env["MUSIC_COVER_DATA"] = str(WORKSPACE)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    env.setdefault("OMP_NUM_THREADS", "1")
    env.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    if extra:
        env.update(extra)
    return env


# --------------------------------------------------------------------------- bridge api / jobs
def make_api():
    from backend.bridge import Api

    return Api()


def submit(api, task: str, params: dict) -> str:
    res = api.submit(task, params or {})
    if isinstance(res, dict):
        return res["id"]
    return str(res)


def wait_job(api, job_id: str, timeout: float = 600.0, poll: float = 0.25, on_tick=None, label: str = "") -> dict:
    """Poll api.job until done/error or timeout. Records timing + optional progress trace."""
    t0 = time.perf_counter()
    trace: list[dict] = []
    last_status = None
    while True:
        job = api.job(job_id)
        if job is None:
            raise AssertionError(f"job {job_id} disappeared")
        now = round(time.perf_counter() - t0, 2)
        if on_tick:
            try:
                on_tick(job, now)
            except Exception:
                pass
        if job.get("status") != last_status or (trace and abs(now - trace[-1]["t"]) >= 1.0):
            trace.append({"t": now, "status": job.get("status"), "progress": job.get("progress"),
                          "stage": job.get("stage"), "message": job.get("message")})
            last_status = job.get("status")
        if job.get("status") in ("done", "error"):
            job["_elapsed"] = round(time.perf_counter() - t0, 2)
            job["_trace"] = trace
            if label:
                _TIMINGS[label] = {"elapsed_s": job["_elapsed"], "status": job["status"],
                                   "task": job.get("task"), "trace": trace}
            return job
        if time.perf_counter() - t0 > timeout:
            job = dict(job)
            job["_elapsed"] = round(time.perf_counter() - t0, 2)
            job["_trace"] = trace
            job["timeout"] = True
            return job
        time.sleep(poll)


def run_task(api, task: str, params: dict, timeout: float = 600.0, poll: float = 0.25,
             label: str = "", on_tick=None) -> dict:
    job_id = submit(api, task, params)
    return wait_job(api, job_id, timeout=timeout, poll=poll, label=label, on_tick=on_tick)


def save_evidence(name: str, data) -> Path:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    p = EVIDENCE / name
    if isinstance(data, (dict, list)):
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), "utf-8")
    else:
        p.write_text(str(data), "utf-8")
    return p


def record_timing(name: str, data: dict) -> None:
    _TIMINGS[name] = data
    save_evidence("timings.json", _TIMINGS)


def timings() -> dict:
    return dict(_TIMINGS)


def job_brief(job: dict, log_tail: int = 12) -> str:
    return (f"status={job.get('status')} elapsed={job.get('_elapsed')}s progress={job.get('progress')} "
            f"stage={job.get('stage')!r} error={str(job.get('error'))[:300]!r}\n"
            f"log_tail:\n" + "\n".join((job.get("log") or [])[-log_tail:]))


# --------------------------------------------------------------------------- test base
class QATestCase(unittest.TestCase):
    """Base test case: per-test timeout guard (cooperative) + readable evidence dumps."""

    maxDiff = None
    api = None

    @classmethod
    def setUpClass(cls):
        setup_env()
        cls.api = make_api()
        cls.timings = []

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "timings", None):
            for name, data in cls.timings:
                record_timing(name, data)

    def assertJobDone(self, job: dict, label: str = "", log: bool = True) -> dict:
        if label:
            self.timings.append((label, {"elapsed_s": job.get("_elapsed"), "status": job.get("status"),
                                         "task": job.get("task"), "trace": job.get("_trace")}))
            record_timing(label, {"elapsed_s": job.get("_elapsed"), "status": job.get("status"),
                                  "task": job.get("task"), "trace": job.get("_trace")})
        if log:
            print("\n[job] " + job_brief(job), flush=True)
        self.assertNotEqual(job.get("status"), "error",
                            f"job failed: {job.get('error')}\n{job_brief(job)}")
        self.assertNotIn("timeout", job, f"job timed out after {job.get('_elapsed')}s\n{job_brief(job)}")
        self.assertEqual(job.get("status"), "done", job_brief(job))
        self.assertIsInstance(job.get("result"), dict)
        return job

    def assertJobError(self, job: dict, *, contains: str | None = None, log: bool = True) -> dict:
        if log:
            print("\n[job-error expected] " + job_brief(job), flush=True)
        self.assertEqual(job.get("status"), "error",
                         f"expected error but got {job.get('status')}\n{job_brief(job)}")
        err = str(job.get("error") or "")
        self.assertTrue(err.strip(), "error message must not be empty")
        self.assertNotIn("timeout", job)
        if contains:
            self.assertIn(contains, err + " " + "\n".join(job.get("log") or []))
        return job

    def state(self) -> dict:
        return self.api.get_state()

    def project(self, pid: str) -> dict:
        st = self.state()
        for p in st.get("projects", []):
            if p.get("id") == pid:
                return p
        self.fail(f"project {pid} not in get_state().projects")

    def all_files(self, root: Path) -> list[Path]:
        return sorted(p for p in root.rglob("*") if p.is_file())

    def rel_files(self, root: Path) -> list[str]:
        return sorted(str(p.relative_to(root)).replace(os.sep, "/") for p in self.all_files(root))


# --------------------------------------------------------------------------- media fixtures
_CLIPS: dict[str, Path] = {}


def ensure_clips() -> dict[str, Path]:
    """Create shared real-song clips under QA_ROOT/media (lazy, idempotent)."""
    if _CLIPS:
        return _CLIPS
    MEDIA.mkdir(parents=True, exist_ok=True)
    xianye = SONGS["xianye"]
    fangdong = SONGS["fangdong"]
    if not xianye.is_file():
        raise RuntimeError(f"missing real song: {xianye}")
    if not fangdong.is_file():
        raise RuntimeError(f"missing real song: {fangdong}")
    # 75s pop-song clip for separation (has vocals + accompaniment)
    _CLIPS["sep_75"] = make_clip(xianye, MEDIA / "xianye_75s.mp3", 45, 75, fmt="mp3")
    # 75s folk clip as a second song
    _CLIPS["sep_fang_60"] = make_clip(fangdong, MEDIA / "fangdong_60s.mp3", 40, 60, fmt="mp3")
    # 12s reference for RVC preview (speech/singing from the pop song)
    _CLIPS["ref_12"] = make_clip(xianye, MEDIA / "ref_12s.wav", 55, 12, fmt="wav", channels=1)
    # 25s vocal-ish reference for convert (re-encoded mono 44.1k)
    _CLIPS["conv_25"] = make_clip(xianye, MEDIA / "ref_25s.wav", 50, 25, fmt="wav", channels=1)
    # 25s mp3 for fast separate / mixer / robustness tests
    _CLIPS["short_25"] = make_clip(xianye, MEDIA / "xianye_25s.mp3", 50, 25, fmt="mp3")
    # 15s mp3 for light separate tests
    _CLIPS["short_15"] = make_clip(xianye, MEDIA / "xianye_15s.mp3", 55, 15, fmt="mp3")
    # 12s mp3 (minimal real song clip; preview length)
    _CLIPS["tiny_12"] = make_clip(xianye, MEDIA / "xianye_12s.mp3", 56, 12, fmt="mp3")
    # 60s mp3 for training source (within 60-90s requirement)
    _CLIPS["sep_60"] = make_clip(xianye, MEDIA / "xianye_60s.mp3", 45, 60, fmt="mp3")
    # 40s clip alternating two different singers (20s 颜人中 + 20s 房东的猫) -> 2-speaker diarization candidate
    _CLIPS["multi_40"] = make_concat_clip([(xianye, 55, 20), (fangdong, 40, 20)], MEDIA / "two_singers_40s.mp3")
    # 12s speech-ish reference for TTS diarization tests
    return _CLIPS


# --------------------------------------------------------------------------- v0.2: RPC / workspace helpers
class RpcError(RuntimeError):
    """Error returned by backend/rpc_server.py (ok=false)."""


class RpcClient:
    """Minimal stdio JSON-RPC client for backend/rpc_server.py (Electron<->Python protocol).

    Protocol: one JSON object per line on stdin/stdout:
      request  {"id": 1, "method": "get_state", "args": []}
      response {"id": 1, "ok": true, "result": ...} | {"id": 1, "ok": false, "error": "..."}
    stdout must contain ONLY protocol JSON lines; stray prints are redirected to stderr.
    """

    def __init__(self, env: dict | None = None, cwd: str | Path | None = None,
                 stderr_path: str | Path | None = None, timeout: float = 30.0):
        import threading

        self._lock = threading.Lock()
        self._next_id = 0
        self._events: dict[int, "threading.Event"] = {}
        self._responses: dict[int, dict] = {}
        self.non_json: list[str] = []
        self.stderr_path = Path(stderr_path) if stderr_path else (EVIDENCE / "rpc_stderr.log")
        self.stderr_path.parent.mkdir(parents=True, exist_ok=True)
        self._stderr_fh = open(self.stderr_path, "w", encoding="utf-8")
        run_env = env if env is not None else bridge_env()
        self.proc = subprocess.Popen(
            [str(BRIDGE_PY), "-u", str(REPO / "backend" / "rpc_server.py")],
            cwd=str(cwd or REPO), env=run_env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr_fh,
            text=True, encoding="utf-8", bufsize=1,
        )
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        self._ready_timeout = timeout

    def _read_loop(self):
        import json as _json
        try:
            for raw in self.proc.stdout:
                line = raw.strip()
                if not line:
                    continue
                try:
                    obj = _json.loads(line)
                except Exception:
                    self.non_json.append(line[:500])
                    continue
                rid = obj.get("id") if isinstance(obj, dict) else None
                with self._lock:
                    ev = self._events.get(rid)
                    if ev is not None:
                        self._responses[rid] = obj
                        ev.set()
        except Exception:
            pass

    def send_raw(self, text: str):
        with self._lock:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()

    def raw_request(self, payload: dict, timeout: float | None = None):
        """Send an arbitrary JSON object (must contain id/method; args may be anything) and return the raw response."""
        import threading

        timeout = timeout if timeout is not None else self._ready_timeout
        rid = payload.get("id")
        with self._lock:
            ev = threading.Event()
            self._events[rid] = ev
        self.send_raw(json.dumps(payload, ensure_ascii=False))
        if not ev.wait(timeout):
            with self._lock:
                self._events.pop(rid, None)
            raise TimeoutError(f"rpc {payload.get('method')} timed out after {timeout}s")
        with self._lock:
            obj = self._responses.pop(rid, None)
            self._events.pop(rid, None)
        if not isinstance(obj, dict):
            raise RpcError(f"rpc {payload.get('method')}: empty response")
        return obj

    def request(self, method: str, *args, timeout: float | None = None):
        with self._lock:
            self._next_id += 1
            rid = self._next_id
        obj = self.raw_request({"id": rid, "method": method, "args": list(args)}, timeout=timeout)
        if not obj.get("ok"):
            raise RpcError(str(obj.get("error") or "unknown rpc error"))
        return obj.get("result")

    def stderr(self) -> str:
        try:
            self._stderr_fh.flush()
            return self.stderr_path.read_text("utf-8", errors="replace")
        except Exception:
            return ""

    def close(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=8)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        try:
            self._stderr_fh.close()
        except Exception:
            pass
        try:
            self._reader.join(timeout=3)
        except Exception:
            pass


def rpc_wait_job(client: RpcClient, job_id: str, timeout: float = 900.0, poll: float = 0.3,
                 label: str = "", trace: list | None = None) -> dict:
    """Poll a job over RPC until done/error or timeout (records _elapsed/_trace like wait_job)."""
    t0 = time.perf_counter()
    while True:
        job = client.request("job", job_id, timeout=30)
        if not isinstance(job, dict):
            raise AssertionError(f"rpc job({job_id}) returned {job!r}")
        now = round(time.perf_counter() - t0, 2)
        if trace is not None:
            if not trace or abs(now - trace[-1]["t"]) >= 1.0:
                trace.append({"t": now, "status": job.get("status"), "progress": job.get("progress"),
                              "stage": job.get("stage"), "message": job.get("message")})
        if job.get("status") in ("done", "error"):
            job["_elapsed"] = round(time.perf_counter() - t0, 2)
            job["_trace"] = trace or []
            if label:
                _TIMINGS[label] = {"elapsed_s": job["_elapsed"], "status": job["status"],
                                   "task": job.get("task"), "trace": job.get("_trace")}
            return job
        if time.perf_counter() - t0 > timeout:
            job = dict(job)
            job["_elapsed"] = round(time.perf_counter() - t0, 2)
            job["_trace"] = trace or []
            job["timeout"] = True
            return job
        time.sleep(poll)


def copy_into_workspace(src: str | Path, subdir: str = "uploads", name: str | None = None) -> Path:
    """Copy a media fixture into the isolated workspace (allowed path for v0.2 file APIs)."""
    src = Path(src)
    subdir = subdir.strip("/")
    dst_dir = WORKSPACE / subdir
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / (name or src.name)
    if dst.exists():
        dst.unlink()
    shutil.copy2(src, dst)
    return dst


def write_text_file_in_workspace(name: str, content: str = "not audio", subdir: str = "uploads") -> Path:
    dst = WORKSPACE / subdir.strip("/") / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(content, "utf-8")
    return dst
