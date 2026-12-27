#!/usr/bin/env python3
"""Self-test for T3: RVC scan/convert/preview + training + diarization.

Runs against real engines (Applio + MPS, sherpa-onnx) in an **isolated**
workspace so the repo workspace and the real ``/Users/music/tool/models/rvc``
are never modified:

    cd music-cover
    /Users/music/tool/envs/uvr/bin/python tests/test_rvc.py -v

or run a subset::

    /Users/music/tool/envs/uvr/bin/python tests/test_rvc.py -v -k preview

Environment overrides:
    MUSIC_COVER_RVC_TEST_ROOT   scratch dir (default /tmp/music-cover-rvc-selftest)
    MUSIC_COVER_TOOLS           tool root (default /Users/music/tool)
    RVC_SELFTEST_SKIP_TRAIN=1   skip the (slow) real training test
    RVC_SELFTEST_KEEP=1         do not wipe the scratch dir before/after

What is covered
---------------
1. ``rvc.list_models()`` finds a cloned ``test01`` (active/index/checkpoint shape,
   G_/D_ filtered, path-traversal guards, previews start as null, TASKS surface).
2. ``preview_checkpoints`` generates playable MP3 previews for both checkpoints
   (12 s ref), persists state, ``checkpoint_audio`` works, and a second call is
   idempotent.
3. ``convert`` with ``test01`` on a 25 s vocal: 44.1 kHz mono WAV, duration matches
   source, converted stem metadata + non-silence; repeated conversion replaces the
   old stem/file; a different checkpoint replaces the old result (same source+model
   keeps only the latest, CONTRACT §4 + PRODUCT “转换记录”), a different model
   coexists; a failed replacement leaves the previous stem/file intact and no
   dangling temp files; f0/pitch/model/stem error paths.
4. ``set_active_checkpoint`` persistence + readable errors.
5. Diarization (default threshold 0.75): two-singer clips (30 s & alternating
   A/B/A/B 70 s) → 2 aligned speaker stems with assignment checked; single-singer
   clips (12 s & 60 s real song vocals) → 1 speaker; solo/overlap mask logic;
   graceful degradation when models are missing.
6. Small real training run (75 s vocal, 10 epochs, batch 4, save every 5):
   ≥2 save points, index, preview per save point, reference.wav, state updated,
   intermediates cleaned, model immediately usable for convert.
7. ``delete_model`` safety (only inside rvc_models_dir).
8. Train validation errors, Applio soft-failure detection (exit 0 but "failed" in
   output), retention of save points on mid-training/preview failure (PRODUCT:
   保留已生成保存点, ``incomplete`` + same-name retry), and ``rvc.deps()`` URLs.

Run with real engines; timings are recorded in ``<TEST_ROOT>/evidence/timings.json``.

IMPORTANT (R-35): never run two MPS trainings at the same time (e.g. this test
and QA's ``test_training``): two concurrent Applio MPS workers can both hang on
Metal GPU submission at a save epoch.  Run heavy tests serially; the in-app
bridge already serialises heavy tasks with a semaphore.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
import wave
import zipfile
from pathlib import Path

# --------------------------------------------------------------------------- paths / env
ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(os.environ.get("MUSIC_COVER_TOOLS", "/Users/music/tool"))
TEST_ROOT = Path(os.environ.get("MUSIC_COVER_RVC_TEST_ROOT", "/tmp/music-cover-rvc-selftest")).resolve()
WORKSPACE = TEST_ROOT / "workspace"
MEDIA = TEST_ROOT / "media"
EVIDENCE = TEST_ROOT / "evidence"
RVC_DIR = TOOLS / "rvc" / "Applio"
RVC_PY = RVC_DIR / ".venv" / "bin" / "python"
RVC_MODELS_SRC = TOOLS / "models" / "rvc"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
BRIDGE_PY = TOOLS / "envs" / "uvr" / "bin" / "python"

# Real vocal material available on this machine (clean-ish vocals for training/convert/diarization).
VOCALS_A_CANDIDATES = [
    TOOLS / "out" / "uvr-ui" / "20261227-182015" / "颜人中 - 夏夜最后的烟火_(Vocals)_Kim_Vocal_2.wav",
    Path.home() / "Downloads" / "vocal_颜人中 - 夏夜最后的烟火.mp3",
    TOOLS / "data" / "vocals_raw" / "test01" / "bank1_(Vocals)_UVR-MDX-NET-Inst_HQ_3.wav",
]
VOCALS_B_CANDIDATES = [
    Path.home() / "Downloads" / "vocal_房东的猫-你是我最愚蠢的一次浪漫.mp3_10.mp3",
    Path.home() / "Downloads" / "房东的猫+-+你是我最愚蠢的一次浪漫.mp3",
    TOOLS / "data" / "vocals_raw" / "test01" / "bank2_(Vocals)_UVR-MDX-NET-Inst_HQ_3.wav",
]
REAL_DIAR_MODELS = [
    TOOLS / "music-cover" / "workspace" / "models" / "diarization",
    ROOT / "workspace" / "models" / "diarization",
]

if "MUSIC_COVER_DATA" not in os.environ:
    os.environ["MUSIC_COVER_DATA"] = str(WORKSPACE)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import config, diarization, rvc, store, training  # noqa: E402
from backend.bridge import Api  # noqa: E402
from backend.jobs import Job  # noqa: E402

KEEP = os.environ.get("RVC_SELFTEST_KEEP") == "1"
SKIP_TRAIN = os.environ.get("RVC_SELFTEST_SKIP_TRAIN") == "1"


# --------------------------------------------------------------------------- tiny media helpers
def _run(cmd: list[str], timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def ffprobe(path: Path) -> dict:
    out: dict = {"duration": 0.0, "sample_rate": None, "channels": None, "codec": None, "size": 0}
    if not path.is_file():
        return out
    out["size"] = path.stat().st_size
    proc = _run(
        [
            FFPROBE,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,codec_name,sample_rate,channels",
            "-of",
            "json",
            str(path),
        ]
    )
    if proc.returncode != 0:
        return out
    data = json.loads(proc.stdout or "{}")
    try:
        out["duration"] = round(float((data.get("format") or {}).get("duration") or 0.0), 3)
    except (TypeError, ValueError):
        pass
    for st in data.get("streams") or []:
        if st.get("codec_type") == "audio":
            out["codec"] = st.get("codec_name")
            if st.get("sample_rate") is not None:
                out["sample_rate"] = int(st["sample_rate"])
            if st.get("channels") is not None:
                out["channels"] = int(st["channels"])
            break
    return out


def wav_stats(path: Path) -> dict:
    """RMS / peak / sample-rate / channels for a 16-bit WAV (no external deps)."""
    import numpy as np

    with wave.open(str(path), "rb") as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = w.readframes(n)
    data = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    if data.size == 0:
        return {"sr": sr, "channels": ch, "duration": 0.0, "rms": 0.0, "peak": 0.0}
    return {
        "sr": sr,
        "channels": ch,
        "duration": round(data.size / float(sr), 3),
        "rms": float(np.sqrt(float(np.mean(data * data)))),
        "peak": float(np.max(np.abs(data))),
    }


def rms_between(path: Path, start: float, end: float) -> float:
    import numpy as np

    with wave.open(str(path), "rb") as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = w.readframes(n)
    data = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    seg = data[int(start * sr) : int(end * sr)]
    if seg.size == 0:
        return 0.0
    return float(np.sqrt(float(np.mean(seg * seg))))


def make_clip(src: Path, dst: Path, start: float, dur: float, *, channels: int = 1) -> Path:
    proc = _run(
        [
            FFMPEG,
            "-y",
            "-v",
            "error",
            "-ss",
            str(start),
            "-t",
            str(dur),
            "-i",
            str(src),
            "-vn",
            "-ac",
            str(channels),
            "-ar",
            "44100",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ]
    )
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"ffmpeg clip failed for {src}: {proc.stderr[-300:]}")
    return dst


def concat_wavs(inputs: list[Path], dst: Path) -> Path:
    args: list[str] = [FFMPEG, "-y", "-v", "error"]
    for p in inputs:
        args += ["-i", str(p)]
    graph = "".join(f"[{i}:a]" for i in range(len(inputs))) + f"concat=n={len(inputs)}:v=0:a=1[out]"
    args += ["-filter_complex", graph, "-map", "[out]", "-ac", "1", "-ar", "44100", str(dst)]
    proc = _run(args)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"concat failed: {proc.stderr[-300:]}")
    return dst


def first_existing(cands: list[Path]) -> Path:
    for p in cands:
        if p.is_file():
            return p
    raise RuntimeError("找不到测试用真实人声素材：" + ", ".join(str(p) for p in cands))


# --------------------------------------------------------------------------- test case
class RvcSelfTest(unittest.TestCase):
    api: Api
    pid: str = "p_5e1f2a3b"
    stems: dict[str, str] = {}

    # ------------------------------------------------------------------ setup
    @classmethod
    def setUpClass(cls):
        if Path(config.WORKSPACE).resolve() != WORKSPACE:
            raise unittest.SkipTest(
                "test_rvc.py needs its own process/workspace (run: python tests/test_rvc.py)"
            )
        if not KEEP and TEST_ROOT.exists():
            shutil.rmtree(TEST_ROOT, ignore_errors=True)
        for d in (WORKSPACE, MEDIA, EVIDENCE):
            d.mkdir(parents=True, exist_ok=True)

        # --- isolated workspace: same engines, cloned test01, copied diarization models
        rvc_models = WORKSPACE / "models" / "rvc"
        rvc_models.mkdir(parents=True, exist_ok=True)
        test01_src = RVC_MODELS_SRC / "test01"
        if not test01_src.is_dir():
            raise RuntimeError(f"missing test01 model dir: {test01_src}")
        dst_test01 = rvc_models / "test01"
        if dst_test01.exists():
            shutil.rmtree(dst_test01, ignore_errors=True)
        cp = _run(["cp", "-Rc", str(test01_src), str(dst_test01)], timeout=300)
        if cp.returncode != 0:
            shutil.copytree(test01_src, dst_test01)

        diar_dst = WORKSPACE / "models" / "diarization"
        diar_src = next((p for p in REAL_DIAR_MODELS if (p / "segmentation").is_dir()), None)
        if diar_src is not None and not diar_dst.exists():
            _run(["cp", "-Rc", str(diar_src), str(diar_dst)], timeout=300)
            if not diar_dst.exists():
                shutil.copytree(diar_src, diar_dst)

        settings = {
            "uvr_python": str(BRIDGE_PY),
            "rvc_dir": str(RVC_DIR),
            "rvc_python": str(RVC_PY),
            "uvr_models_dir": str(TOOLS / "models" / "uvr"),
            "rvc_models_dir": str(rvc_models),
            "ffmpeg": FFMPEG,
        }
        (WORKSPACE / "settings.json").write_text(json.dumps(settings, indent=2, ensure_ascii=False), "utf-8")
        # start from a clean RVC state even when reusing a workspace (RVC_SELFTEST_KEEP=1)
        try:
            (WORKSPACE / "rvc_state.json").unlink(missing_ok=True)
        except OSError:
            pass
        config.invalidate_settings_cache()
        config.ensure_workspace()

        # --- clips
        vocals_a = first_existing(VOCALS_A_CANDIDATES)
        vocals_b = first_existing(VOCALS_B_CANDIDATES)
        cls.media = {
            "train_75": make_clip(vocals_a, MEDIA / "vocals_train_75s.wav", 40, 75),
            "conv_25": make_clip(vocals_a, MEDIA / "vocals_conv_25s.wav", 50, 25),
            "ref_12": make_clip(vocals_a, MEDIA / "ref_12s.wav", 55, 12),
            "single_60": make_clip(vocals_a, MEDIA / "single_singer_60s.wav", 50, 60),
            "two_singers": MEDIA / "two_singers_30s.wav",
            "alt_70": MEDIA / "alt_two_singers_70s.wav",
        }
        # two singers: 15 s each
        a15 = make_clip(vocals_a, MEDIA / "_singer_a_15s.wav", 55, 15)
        b15 = make_clip(vocals_b, MEDIA / "_singer_b_15s.wav", 60, 15)
        # alternating A/B/A/B: 20 + 20 + 15 + 15 = 70 s (the case that over-segmented at
        # sherpa's default threshold 0.5; default is now 0.75)
        a20 = make_clip(vocals_a, MEDIA / "_singer_a_20s.wav", 50, 20)
        b20 = make_clip(vocals_b, MEDIA / "_singer_b_20s.wav", 60, 20)
        # (singer B's vocal stem is silent around 100-120 s — use 120-135 s instead)
        a15b = make_clip(vocals_a, MEDIA / "_singer_a_15s_2.wav", 100, 15)
        b15b = make_clip(vocals_b, MEDIA / "_singer_b_15s_2.wav", 120, 15)
        concat_wavs([a15, b15], cls.media["two_singers"])
        concat_wavs([a20, b20, a15b, b15b], cls.media["alt_70"])
        cls.vocals_src = {"a": vocals_a, "b": vocals_b}

        # --- project with 3 vocal stems
        pdir = store.project_dir(cls.pid)
        (pdir / "original").mkdir(parents=True, exist_ok=True)
        (pdir / "stems").mkdir(parents=True, exist_ok=True)
        # keep project self-contained: copy the clips into the project
        for key, rel in (("train_75", "stems/vocals_train.wav"), ("conv_25", "stems/vocals_conv.wav"), ("ref_12", "stems/vocals_ref.wav")):
            shutil.copyfile(cls.media[key], pdir / rel)
        first = cls.media["train_75"]
        src_meta = ffprobe(first)
        project = {
            "id": cls.pid,
            "name": "RVC 自测项目",
            "created_at": store.now_iso(),
            "updated_at": store.now_iso(),
            "state": "separated",
            "source": {
                "filename": first.name,
                "rel": "original/selftest.wav",
                "duration": src_meta["duration"],
                "sample_rate": 44100,
                "channels": 1,
                "format": "wav",
                "size": first.stat().st_size,
            },
            "options": {},
            "stems": [],
        }
        for key, label, rel in (
            ("train_75", "人声（已去混响/降噪）", "stems/vocals_train.wav"),
            ("conv_25", "人声 A", "stems/vocals_conv.wav"),
            ("ref_12", "人声参考", "stems/vocals_ref.wav"),
        ):
            info = wav_stats(pdir / rel)
            stem = store.add_stem(
                project,
                kind="vocals",
                label=label,
                rel=rel,
                duration=info["duration"],
                sample_rate=info["sr"],
                channels=info["channels"],
            )
            cls.stems[key] = stem["id"]
        store.save_project(project)
        cls.project_path = store.project_file(cls.pid)

        cls.api = Api()
        cls.timings = {}
        cls.results = {}
        print("\n[setup] workspace =", WORKSPACE, flush=True)
        print("[setup] vocals_a =", vocals_a, flush=True)
        print("[setup] vocals_b =", vocals_b, flush=True)
        print("[setup] stems =", cls.stems, flush=True)

    @classmethod
    def tearDownClass(cls):
        try:
            EVIDENCE.mkdir(parents=True, exist_ok=True)
            (EVIDENCE / "timings.json").write_text(json.dumps(cls.timings, ensure_ascii=False, indent=2), "utf-8")
            (EVIDENCE / "results.json").write_text(json.dumps(cls.results, ensure_ascii=False, indent=2, default=str), "utf-8")
        except Exception:
            pass
        if not KEEP and TEST_ROOT.exists():
            # keep evidence, drop heavy workspace (models/training ~hundreds of MB)
            shutil.rmtree(WORKSPACE, ignore_errors=True)

    # ------------------------------------------------------------------ helpers
    def project(self) -> dict:
        p = store.get_project(self.pid)
        self.assertIsNotNone(p, "project disappeared")
        return p

    def state(self) -> dict:
        return self.api.get_state()

    def submit(self, task: str, params: dict, timeout: float = 600.0, label: str = "") -> dict:
        t0 = time.perf_counter()
        job_id = self.api.submit(task, params)["id"]
        trace: list[dict] = []
        last = None
        while True:
            job = self.api.job(job_id)
            self.assertIsNotNone(job, f"job {job_id} vanished")
            now = time.perf_counter() - t0
            if job["status"] != last or (not trace or now - trace[-1]["t"] >= 1.0):
                trace.append(
                    {
                        "t": round(now, 2),
                        "status": job["status"],
                        "progress": job["progress"],
                        "stage": job["stage"],
                        "message": job["message"],
                    }
                )
                last = job["status"]
            if job["status"] in ("done", "error"):
                job["_elapsed"] = round(now, 2)
                job["_trace"] = trace
                if label:
                    self.timings[label] = {"elapsed_s": job["_elapsed"], "status": job["status"], "task": task}
                return job
            if now > timeout:
                job["_elapsed"] = round(now, 2)
                job["_trace"] = trace
                job["timeout"] = True
                return job
            time.sleep(0.25)

    def assert_done(self, job: dict, label: str = "") -> dict:
        if job.get("timeout"):
            self.fail(f"{label} timed out after {job['_elapsed']}s; log tail:\n" + "\n".join(job["log"][-15:]))
        self.assertEqual(job["status"], "done", f"{label} failed: {job.get('error')}\n" + "\n".join(job["log"][-20:]))
        self.assertIsInstance(job.get("result"), dict)
        return job["result"]

    def assert_error(self, job: dict, *needles: str) -> str:
        if job.get("timeout"):
            self.fail("expected error but timed out")
        self.assertEqual(job["status"], "error", f"expected error, got {job['status']}: {job.get('result')}")
        err = str(job.get("error") or "")
        self.assertTrue(err.strip(), "error message must not be empty")
        for n in needles:
            self.assertIn(n, err + "\n" + "\n".join(job.get("log") or []), f"error should mention {n!r}: {err}")
        return err

    # ------------------------------------------------------------------ 1. scan / safety
    def test_01_list_models_discovers_test01(self):
        models = rvc.list_models()
        ids = [m["id"] for m in models]
        self.assertIn("test01", ids, f"test01 not discovered: {ids}")
        m = rvc.get_model("test01")
        self.assertIsNotNone(m)
        self.assertEqual(m["id"], "test01")
        self.assertEqual(m["name"], "test01")
        self.assertEqual(m["source"], "imported")
        self.assertTrue(Path(m["dir"]).is_dir())
        self.assertEqual(Path(m["dir"]).resolve(), (WORKSPACE / "models" / "rvc" / "test01").resolve())
        self.assertEqual(m["index_rel"], "test01.index")
        self.assertTrue((Path(m["dir"]) / m["index_rel"]).is_file())
        ckpts = m["checkpoints"]
        self.assertEqual([c["filename"] for c in ckpts], ["test01_1e_6s.pth", "test01_2e_12s.pth"])
        for c in ckpts:
            for key in ("id", "label", "epoch", "step", "filename", "rel", "preview_rel", "preview_duration"):
                self.assertIn(key, c, f"checkpoint missing {key}")
            self.assertRegex(c["id"], r"^c_[0-9a-f]{8}$")
            self.assertNotIn("G_", c["filename"])
            self.assertNotIn("D_", c["filename"])
            self.assertIsNone(c["preview_rel"], "freshly cloned test01 must not have previews")
            self.assertIsNone(c["preview_duration"])
            self.assertTrue((Path(m["dir"]) / c["rel"]).is_file())
        self.assertEqual([c["epoch"] for c in ckpts], [1, 2])
        self.assertEqual([c["step"] for c in ckpts], [6, 12])
        self.assertEqual(ckpts[-1]["id"], m["active_checkpoint_id"])
        self.assertEqual(m["params"]["sample_rate"], 40000)
        self.assertIs(m["incomplete"], False, "existing models default to complete")
        # G_/D_ resume files are never listed
        self.assertFalse(any(c["filename"].startswith(("G_", "D_")) for c in ckpts))

        # state file is optional for discovery / active fallback
        self.assertTrue(Path(m["dir"]).is_dir())
        state_before = json.loads(rvc.state_file().read_text("utf-8")) if rvc.state_file().is_file() else {}
        self.assertNotIn("test01", state_before, "scan must not need the state file")

        # state / bridge view
        st = self.state()
        self.assertEqual(st.get("task_errors"), {})
        st_m = next((x for x in st["models"] if x["id"] == "test01"), None)
        self.assertIsNotNone(st_m)
        self.assertEqual(st_m["active_checkpoint_id"], m["active_checkpoint_id"])
        self.assertIn("convert", st["tasks"])
        self.assertIn("preview_checkpoints", st["tasks"])
        self.assertIn("train", st["tasks"])

        # path traversal guards
        for bad in ("../rvc/Applio", "..", "a/b", "/etc", "", "test01/..", ".hidden", "test01/../test01"):
            self.assertIsNone(rvc.get_model(bad), f"get_model must reject {bad!r}")
        with self.assertRaises(ValueError):
            rvc.delete_model("../rvc/Applio")
        with self.assertRaises(ValueError):
            rvc.delete_model("a/b")
        self.assertFalse(rvc.delete_model("does_not_exist_xyz"))
        self.assertTrue((WORKSPACE / "models" / "rvc" / "test01").is_dir())

        self.results["list_models"] = {k: models[0].get(k) for k in ("id", "active_checkpoint_id", "index_rel")}
        print(f"\n[info] checkpoints: {[(c['id'], c['label'], c['preview_rel']) for c in ckpts]}", flush=True)

    # ------------------------------------------------------------------ 2. previews
    def test_02_preview_checkpoints_for_test01(self):
        model_dir = WORKSPACE / "models" / "rvc" / "test01"
        job = self.submit(
            "preview_checkpoints",
            {"model_id": "test01", "project_id": self.pid, "stem_id": self.stems["ref_12"]},
            timeout=420,
            label="preview_test01",
        )
        res = self.assert_done(job, "preview_checkpoints")
        print(f"\n[job] preview_checkpoints elapsed={job['_elapsed']}s previews={res.get('previews')}", flush=True)
        previews = res.get("previews") or []
        self.assertEqual(len(previews), 2, f"expected 2 previews, got {previews}")
        model = rvc.get_model("test01")
        self.assertIsNotNone(model)
        for c in model["checkpoints"]:
            self.assertIsNotNone(c["preview_rel"], f"checkpoint {c['filename']} has no preview_rel")
            self.assertRegex(c["preview_rel"], r"^previews/.*\.mp3$")
            p = model_dir / c["preview_rel"]
            self.assertTrue(p.is_file(), f"preview file missing: {p}")
            self.assertGreater(p.stat().st_size, 5000, "preview mp3 too small")
            info = ffprobe(p)
            self.assertEqual(info["codec"], "mp3")
            self.assertGreater(info["duration"], 8.0, f"preview too short: {info}")
            self.assertLess(info["duration"], 13.5, f"preview too long: {info}")
            self.assertIsInstance(c["preview_duration"], float)
            self.assertAlmostEqual(c["preview_duration"], info["duration"], delta=0.3)
        # previews are recorded in rvc_state.json
        state = json.loads(rvc.state_file().read_text("utf-8"))
        self.assertIn("test01", state)
        ck_meta = state["test01"].get("checkpoints") or {}
        self.assertEqual(
            set(ck_meta.keys()), {"test01_1e_6s.pth", "test01_2e_12s.pth"}, f"state checkpoints: {ck_meta}"
        )
        for fn, meta in ck_meta.items():
            self.assertTrue((model_dir / meta["preview_rel"]).is_file())
            self.assertGreater(meta["preview_duration"], 8.0)
        # reference.wav cached for future previews
        self.assertTrue((model_dir / "reference.wav").is_file(), "passed ref should be cached as reference.wav")
        self.assertLessEqual(wav_stats(model_dir / "reference.wav")["duration"], 12.2)

        # bridge.checkpoint_audio -> mp3 payload (pipeline's media.py)
        c0 = model["checkpoints"][0]
        payload = self.api.checkpoint_audio("test01", c0["id"])
        self.assertIsNotNone(payload)
        self.assertIn("b64", payload)
        self.assertGreater(len(payload["b64"]), 1000)
        self.assertIn("peaks", payload)
        self.assertEqual(payload.get("format"), "mp3")
        self.assertGreater(payload.get("duration") or 0, 8.0)
        # unknown checkpoint -> readable error from the bridge
        with self.assertRaises(RuntimeError) as ctx_ck:
            self.api.checkpoint_audio("test01", "c_00000000")
        self.assertIn("保存点不存在", str(ctx_ck.exception))

        # idempotent second call: no regeneration, returns existing previews
        snap = {p.name: p.stat().st_mtime_ns for p in (model_dir / "previews").iterdir()}
        job2 = self.submit(
            "preview_checkpoints",
            {"model_id": "test01", "project_id": self.pid, "stem_id": self.stems["ref_12"]},
            timeout=120,
            label="preview_test01_idempotent",
        )
        res2 = self.assert_done(job2, "preview_checkpoints(idempotent)")
        self.assertEqual(len(res2.get("previews") or []), 2)
        after = {p.name: p.stat().st_mtime_ns for p in (model_dir / "previews").iterdir()}
        self.assertEqual(snap, after, "second preview call should reuse existing previews")

        # invalid model / dangling ref -> readable errors
        job3 = self.submit("preview_checkpoints", {"model_id": "no_such_model"}, timeout=60, label="preview_missing_model")
        self.assert_error(job3, "模型不存在")
        self.results["test01_previews"] = {c["filename"]: {"preview_rel": c["preview_rel"], "preview_duration": c["preview_duration"]} for c in model["checkpoints"]}

    # ------------------------------------------------------------------ 3. convert
    def test_03_convert_test01_and_replace(self):
        model = rvc.get_model("test01")
        active_id = model["active_checkpoint_id"]
        src_stem = store.get_stem(self.project(), self.stems["conv_25"])
        src_path = store.stem_path(self.project(), src_stem)
        src_dur = wav_stats(src_path)["duration"]

        job = self.submit(
            "convert",
            {
                "project_id": self.pid,
                "stem_ids": [self.stems["conv_25"]],
                "model_id": "test01",
                "checkpoint_id": active_id,
                "pitch": 0,
                "index_rate": 0.75,
                "protect": 0.33,
                "f0_method": "rmvpe",
            },
            timeout=420,
            label="convert_test01_25s",
        )
        res = self.assert_done(job, "convert")
        ids = res.get("converted_stem_ids") or []
        self.assertEqual(len(ids), 1, f"unexpected converted ids: {ids}")
        print(f"\n[job] convert elapsed={job['_elapsed']}s ids={ids}", flush=True)

        project = self.project()
        stem = store.get_stem(project, ids[0])
        self.assertIsNotNone(stem)
        self.assertEqual(stem["kind"], "converted")
        self.assertEqual(stem["source_stem_id"], self.stems["conv_25"])
        self.assertEqual(stem["model_id"], "test01")
        self.assertEqual(stem["checkpoint_id"], active_id)
        self.assertEqual(stem["model_label"], "test01")
        self.assertIn("→", stem["label"])
        self.assertIn("test01", stem["label"])
        self.assertRegex(stem["rel"], r"^stems/converted_.*\.wav$")
        self.assertNotIn(" ", stem["rel"])
        self.assertRegex(stem["rel"], r"^[ -~]+$", "converted filename must be ASCII")
        self.assertEqual(stem["sample_rate"], 44100)
        self.assertEqual(stem["channels"], 1)
        out_path = store.stem_path(project, stem)
        self.assertTrue(out_path.is_file(), f"converted file missing: {out_path}")
        stats = wav_stats(out_path)
        self.assertEqual(stats["sr"], 44100)
        self.assertEqual(stats["channels"], 1)
        self.assertAlmostEqual(stats["duration"], src_dur, delta=0.25, msg="duration must match source")
        self.assertGreater(stats["rms"], 0.002, f"converted audio is silent: {stats}")
        self.assertLessEqual(abs(stem["duration"] - stats["duration"]), 0.01)
        self.assertNotIn("_convert_", stem["rel"], "temporary convert wav must not leak into stems/")

        # stems/ contains only source stems + the single converted wav
        stems_files = sorted(p.name for p in (store.project_dir(self.pid) / "stems").iterdir() if p.is_file())
        self.assertEqual(len([n for n in stems_files if n.startswith("converted_")]), 1, stems_files)

        # --- repeat the exact same conversion: replace, no duplicates
        job2 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01", "checkpoint_id": active_id},
            timeout=420,
            label="convert_test01_replace",
        )
        res2 = self.assert_done(job2, "convert(replace)")
        ids2 = res2.get("converted_stem_ids") or []
        self.assertEqual(len(ids2), 1)
        self.assertNotEqual(ids2[0], ids[0], "replacement should create a fresh stem id")
        project = self.project()
        converted = [s for s in project["stems"] if s["kind"] == "converted"]
        self.assertEqual(len(converted), 1, f"duplicate converted stems: {[s['id'] for s in converted]}")
        stems_files2 = sorted(p.name for p in (store.project_dir(self.pid) / "stems").iterdir() if p.is_file())
        self.assertEqual(len([n for n in stems_files2 if n.startswith("converted_")]), 1, stems_files2)
        self.assertTrue((store.project_dir(self.pid) / converted[0]["rel"]).is_file())
        self.assertIn("替换已有转换结果", "\n".join(job2["log"]), "log should mention replacement")

        # --- different checkpoint, same source+model => replaces old (PRODUCT: 同一源轨+
        # 同一模型仅保留最近一次转换结果); filename carries the checkpoint short id so
        # the new file never collides with the old one before it is removed.
        other = next(c for c in model["checkpoints"] if c["id"] != active_id)
        job3 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01", "checkpoint_id": other["id"]},
            timeout=420,
            label="convert_test01_other_ckpt",
        )
        res3 = self.assert_done(job3, "convert(other checkpoint)")
        ids3 = res3.get("converted_stem_ids") or []
        self.assertEqual(len(ids3), 1)
        project = self.project()
        converted = [s for s in project["stems"] if s["kind"] == "converted"]
        self.assertEqual(len(converted), 1, f"same source+model must keep only the latest conversion: {[s['id'] for s in converted]}")
        self.assertEqual(converted[0]["checkpoint_id"], other["id"])
        self.assertEqual(converted[0]["model_id"], "test01")
        self.assertNotEqual(converted[0]["rel"], stem["rel"], "checkpoint short id must change the filename")
        new_path = store.stem_path(project, converted[0])
        self.assertTrue(new_path.is_file())
        self.assertFalse(out_path.exists(), f"old converted file should be removed: {out_path}")
        self.assertAlmostEqual(wav_stats(new_path)["duration"], src_dur, delta=0.25)
        names3 = [n for n in (store.project_dir(self.pid) / "stems").iterdir() if n.name.startswith("converted_")]
        self.assertEqual(len(names3), 1, f"stale converted files left in stems/: {[n.name for n in names3]}")
        self.assertIn("替换已有转换结果", "\n".join(job3["log"]))

        # --- different model on the same source => coexists (PRODUCT: 不同模型的结果可并存)
        clone_model = WORKSPACE / "models" / "rvc" / "test01_b"
        if clone_model.exists():
            shutil.rmtree(clone_model, ignore_errors=True)
        cp = _run(["cp", "-Rc", str(WORKSPACE / "models" / "rvc" / "test01"), str(clone_model)], timeout=300)
        if cp.returncode != 0:
            shutil.copytree(WORKSPACE / "models" / "rvc" / "test01", clone_model)
        model_b = rvc.get_model("test01_b")
        self.assertIsNotNone(model_b, "cloned model test01_b should be discoverable")
        job4 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01_b"},
            timeout=420,
            label="convert_test01b_same_source",
        )
        res4 = self.assert_done(job4, "convert(other model)")
        self.assertEqual(len(res4.get("converted_stem_ids") or []), 1)
        project = self.project()
        converted = [s for s in project["stems"] if s["kind"] == "converted"]
        self.assertEqual(len(converted), 2, f"two models should coexist: {[(s['model_id'], s['rel']) for s in converted]}")
        self.assertEqual({s["model_id"] for s in converted}, {"test01", "test01_b"})
        self.assertEqual({s["source_stem_id"] for s in converted}, {self.stems["conv_25"]})
        for s in converted:
            self.assertTrue((store.project_dir(self.pid) / s["rel"]).is_file(), f"missing file for {s['rel']}")
            self.assertRegex(s["rel"], r"^stems/converted_.*\.wav$")
        self.assertNotEqual(converted[0]["rel"], converted[1]["rel"])
        # deleting the extra model keeps its already-converted stem (PRODUCT: 已转换轨保留)
        self.assertTrue(self.api.delete_model("test01_b"))
        project = self.project()
        converted = [s for s in project["stems"] if s["kind"] == "converted"]
        self.assertEqual(len(converted), 2)
        for s in converted:
            self.assertTrue(store.stem_path(project, s).is_file())

        # --- failed conversion must NOT delete the previous result (no dangling stem)
        prev = next(s for s in converted if s["model_id"] == "test01")
        prev_rel = prev["rel"]
        prev_file = store.stem_path(project, prev)
        prev_bytes = prev_file.stat().st_size
        stems_before = sorted(n.name for n in (store.project_dir(self.pid) / "stems").iterdir() if n.is_file())

        def fake_run_applio(args, **kwargs):
            return {
                "returncode": 1,
                "lines": ["Converting audio ...", "RuntimeError: simulated MPS failure"],
                "tail": ["RuntimeError: simulated MPS failure"],
                "errors": ["RuntimeError: simulated MPS failure"],
                "cmd": ["python", "core.py", *args],
            }

        orig_run = rvc.run_applio
        rvc.run_applio = fake_run_applio  # type: ignore[assignment]
        try:
            job_fail = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01"},
                timeout=120,
                label="convert_simulated_failure",
            )
            self.assert_error(job_fail, "RVC 音色转换失败")
            # R-29: error summary should surface the root cause, not just the traceback header
            self.assertIn("simulated MPS failure", str(job_fail["error"]))
            self.assertNotIn("Traceback (most recent call last)", str(job_fail["error"]))
        finally:
            rvc.run_applio = orig_run  # type: ignore[assignment]
        project_after = self.project()
        still = store.get_stem(project_after, prev["id"])
        self.assertIsNotNone(still, "previous converted stem must survive a failed replacement")
        self.assertEqual(still["rel"], prev_rel)
        self.assertTrue(prev_file.is_file(), "previous converted file must survive a failed replacement")
        self.assertEqual(prev_file.stat().st_size, prev_bytes)
        stems_after = sorted(n.name for n in (store.project_dir(self.pid) / "stems").iterdir() if n.is_file())
        self.assertEqual(stems_before, stems_after, "failed conversion must not leave temp files in stems/")
        self.assertEqual(len([s for s in project_after["stems"] if s["kind"] == "converted"]), 2)

        # --- error paths
        job4 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "no_such_model"},
            timeout=60,
            label="convert_missing_model",
        )
        self.assert_error(job4, "模型不存在")
        job5 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": ["s_missing"], "model_id": "test01"},
            timeout=60,
            label="convert_missing_stem",
        )
        self.assert_error(job5, "源音轨不存在")
        job6 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01", "checkpoint_id": "c_deadbeef"},
            timeout=60,
            label="convert_missing_ckpt",
        )
        self.assert_error(job6, "保存点不存在")
        # f0 whitelist matches Applio's click choices (rmvpe/fcpe/crepe); pitch range -24..24
        job7 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01", "f0_method": "pm"},
            timeout=60,
            label="convert_bad_f0",
        )
        self.assert_error(job7, "不支持的音高提取算法")
        job8 = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["conv_25"]], "model_id": "test01", "pitch": 30},
            timeout=60,
            label="convert_bad_pitch",
        )
        self.assert_error(job8, "变调范围")
        self.results["convert"] = {
            "src_duration": src_dur,
            "out_duration": stats["duration"],
            "rms": stats["rms"],
            "rel": converted[0]["rel"],
            "elapsed_s": job["_elapsed"],
        }

    # ------------------------------------------------------------------ 4. active checkpoint
    def test_04_set_active_checkpoint(self):
        model = rvc.get_model("test01")
        c1, c2 = model["checkpoints"][0], model["checkpoints"][-1]
        orig = model["active_checkpoint_id"]
        try:
            self.assertTrue(self.api.set_active_checkpoint("test01", c1["id"]))
            self.assertEqual(rvc.get_model("test01")["active_checkpoint_id"], c1["id"])
            state = json.loads(rvc.state_file().read_text("utf-8"))
            self.assertEqual(state["test01"]["active_checkpoint_id"], c1["id"])
            self.assertEqual(next(x for x in self.state()["models"] if x["id"] == "test01")["active_checkpoint_id"], c1["id"])
            # set_active_checkpoint is a synchronous bridge call, NOT a submit task
            self.assertNotIn("set_active_checkpoint", self.state().get("tasks", []), "TASKS must stay convert/preview_checkpoints only")
            self.assertEqual(set(rvc.TASKS), {"convert", "preview_checkpoints"})
            # switching again persists as well
            self.assertTrue(self.api.set_active_checkpoint("test01", c2["id"]))
            self.assertEqual(rvc.get_model("test01")["active_checkpoint_id"], c2["id"])
            state = json.loads(rvc.state_file().read_text("utf-8"))
            self.assertEqual(state["test01"]["active_checkpoint_id"], c2["id"])
            # readable errors
            with self.assertRaises(RuntimeError) as ctx:
                self.api.set_active_checkpoint("test01", "c_00000000")
            self.assertIn("保存点不存在", str(ctx.exception))
            with self.assertRaises(RuntimeError) as ctx:
                self.api.set_active_checkpoint("no_such_model", c1["id"])
            self.assertIn("模型不存在", str(ctx.exception))
        finally:
            # restore original active checkpoint for later tests
            self.api.set_active_checkpoint("test01", orig)
        self.assertEqual(rvc.get_model("test01")["active_checkpoint_id"], orig)

    # ------------------------------------------------------------------ 5. diarization
    def test_05_diarization(self):
        self.assertTrue(diarization.is_available(), f"diarization unavailable: {diarization.unavailable_reason()}")
        self.assertEqual(diarization.deps(), [], "all diarization models should be present in the test workspace")

        # --- timeline helper: solo/overlap masks are disjoint and cover active samples
        segs = [(0.0, 2.0, 0), (1.0, 3.0, 1)]
        sr = 1000
        n = 4 * sr
        masks = diarization._build_track_masks(segs, n, sr)
        self.assertEqual(masks["speakers"], [0, 1])
        solo0, solo1, ov = masks["solo"][0], masks["solo"][1], masks["overlap"]
        self.assertFalse(bool((solo0 & solo1).any()), "solo masks must not overlap")
        self.assertFalse(bool((solo0 & ov).any()), "solo A must not overlap chorus")
        self.assertFalse(bool((solo1 & ov).any()), "solo B must not overlap chorus")
        self.assertEqual(int(ov.sum()), 1 * sr, "overlap is exactly 1.0s-2.0s")
        self.assertEqual(int(solo0.sum()), 1 * sr, "speaker 0 solo = 0-1s")
        self.assertEqual(int(solo1.sum()), 1 * sr, "speaker 1 solo = 2-3s")
        # each sample covered at most once (no double counting)
        covered = solo0.astype(int) + solo1.astype(int) + ov.astype(int)
        self.assertLessEqual(int(covered.max()), 1, "samples must never be counted twice")

        # --- real 2-singer clip
        out_dir = WORKSPACE / "diar_two"
        t0 = time.perf_counter()
        res = diarization.split_speakers(self.media["two_singers"], out_dir)
        elapsed = round(time.perf_counter() - t0, 2)
        self.timings["diarization_2singer_30s"] = {"elapsed_s": elapsed, "status": "done", "task": "diarization"}
        print(f"\n[job] split_speakers(2 singers, 30s) elapsed={elapsed}s res={res}", flush=True)
        self.assertEqual(res["num_speakers"], 2, f"expected 2 speakers, got {res}")
        self.assertEqual(len(res["speakers"]), 2)
        self.assertEqual([s["label"] for s in res["speakers"]], ["人声 A", "人声 B"])
        src_stats = wav_stats(self.media["two_singers"])
        for spk in res["speakers"]:
            p = Path(spk["path"])
            self.assertTrue(p.is_absolute(), "split_speakers must return absolute paths")
            self.assertTrue(p.is_file(), f"speaker stem missing: {p}")
            self.assertTrue(str(p).startswith(str(out_dir.resolve())), f"{p} must live under out_dir")
            st = wav_stats(p)
            self.assertEqual(st["sr"], 44100)
            self.assertEqual(st["channels"], 1)
            self.assertAlmostEqual(st["duration"], src_stats["duration"], delta=0.05, msg="stems must stay time-aligned")
            self.assertAlmostEqual(spk["duration"], st["duration"], delta=0.01)
            self.assertGreater(st["rms"], 0.001, f"speaker stem is silent: {p}")
        # assignment check: singer A sings 0-15s, singer B 15-30s (diarization boundaries
        # can drift ~1s, so compare 1-14s vs 18-29s)
        pa, pb = Path(res["speakers"][0]["path"]), Path(res["speakers"][1]["path"])
        a_first, a_second = rms_between(pa, 1, 14), rms_between(pa, 18, 29)
        b_first, b_second = rms_between(pb, 1, 14), rms_between(pb, 18, 29)
        self.assertGreater(a_first, a_second * 3, f"A should dominate first half (a1={a_first:.4f}, a2={a_second:.4f})")
        self.assertGreater(b_second, b_first * 3, f"B should dominate second half (b1={b_first:.4f}, b2={b_second:.4f})")
        self.assertIsNone(res["chorus"], "sequential singers have no overlap -> chorus must be None")
        self.assertFalse((out_dir / "chorus.wav").exists() and (out_dir / "chorus.wav").stat().st_size > 1000)
        self.assertTrue((out_dir / "speaker_A.wav").is_file())
        self.assertTrue((out_dir / "speaker_B.wav").is_file())

        # --- alternating A/B/A/B (70 s): the over-segmentation case from PM's test.
        # Default threshold 0.75 must merge to 2 speakers (0.5 produced 4).
        self.assertEqual(diarization.CLUSTER_THRESHOLD, 0.75)
        out_alt = WORKSPACE / "diar_alt"
        t_alt = time.perf_counter()
        res_alt = diarization.split_speakers(self.media["alt_70"], out_alt)
        alt_elapsed = round(time.perf_counter() - t_alt, 2)
        print(f"[job] split_speakers(alt 2 singers, 70s) elapsed={alt_elapsed}s n={res_alt['num_speakers']}", flush=True)
        self.assertEqual(res_alt["num_speakers"], 2, f"alternating duet should give 2 speakers at threshold 0.75, got {res_alt}")
        self.assertEqual([s["label"] for s in res_alt["speakers"]], ["人声 A", "人声 B"])
        # first singer dominates 0-20s and 40-55s; second singer 20-40s and 55-70s
        p_alt_a, p_alt_b = Path(res_alt["speakers"][0]["path"]), Path(res_alt["speakers"][1]["path"])
        self.assertGreater(rms_between(p_alt_a, 2, 18), rms_between(p_alt_a, 22, 38) * 2)
        self.assertGreater(rms_between(p_alt_b, 22, 38), rms_between(p_alt_b, 2, 18) * 2)
        self.assertGreater(rms_between(p_alt_a, 42, 53), rms_between(p_alt_b, 42, 53) * 2)
        self.assertGreater(rms_between(p_alt_b, 57, 68), rms_between(p_alt_a, 57, 68) * 2)

        # --- single-singer clips -> 1 speaker, full track kept (12 s clip + 60 s real song vocals)
        out_single = WORKSPACE / "diar_single"
        res1 = diarization.split_speakers(self.media["ref_12"], out_single)
        print(f"[job] split_speakers(1 singer, 12s) res={res1}", flush=True)
        self.assertEqual(res1["num_speakers"], 1, f"single singer should yield 1 speaker, got {res1}")
        self.assertEqual(len(res1["speakers"]), 1)
        self.assertIsNone(res1["chorus"])
        p1 = Path(res1["speakers"][0]["path"])
        self.assertEqual(p1.name, "speaker_A.wav")
        st1 = wav_stats(p1)
        self.assertAlmostEqual(st1["duration"], wav_stats(self.media["ref_12"])["duration"], delta=0.05)
        self.assertGreater(st1["rms"], 0.001)

        out_single60 = WORKSPACE / "diar_single60"
        t_s60 = time.perf_counter()
        res_s60 = diarization.split_speakers(self.media["single_60"], out_single60)
        s60_elapsed = round(time.perf_counter() - t_s60, 2)
        print(f"[job] split_speakers(1 singer, 60s real song) elapsed={s60_elapsed}s n={res_s60['num_speakers']}", flush=True)
        self.assertEqual(res_s60["num_speakers"], 1, f"60s single real singer must stay 1 speaker, got {res_s60}")
        self.assertEqual(len(res_s60["speakers"]), 1)
        self.assertIsNone(res_s60["chorus"])
        self.assertAlmostEqual(
            wav_stats(Path(res_s60["speakers"][0]["path"]))["duration"],
            wav_stats(self.media["single_60"])["duration"],
            delta=0.05,
        )

        # --- graceful degradation: models missing
        orig_seg, orig_emb = diarization._seg_model_path, diarization._embed_model_path
        try:
            diarization._seg_model_path = lambda: None  # type: ignore[assignment]
            diarization._embed_model_path = lambda: None  # type: ignore[assignment]
            self.assertFalse(diarization.is_available())
            self.assertIn("缺少多人声分离模型", diarization.unavailable_reason())
            missing = diarization.deps()
            self.assertEqual({d["id"] for d in missing}, {"diarization.segmentation", "diarization.embedding"})
            for d in missing:
                for key in ("id", "label", "module", "dest", "urls", "kind"):
                    self.assertIn(key, d, f"dep missing {key}")
                self.assertEqual(d["module"], "diarization")
                self.assertIsInstance(d["urls"], list)
                self.assertTrue(all(isinstance(u, str) for u in d["urls"]))
                self.assertTrue(any("hf-mirror" in u for u in d["urls"]) or any("gh-" in u for u in d["urls"]))
            with self.assertRaises(RuntimeError) as ctx:
                diarization.split_speakers(self.media["ref_12"], WORKSPACE / "diar_missing")
            self.assertIn("多人声分离不可用", str(ctx.exception))
        finally:
            diarization._seg_model_path = orig_seg  # type: ignore[assignment]
            diarization._embed_model_path = orig_emb  # type: ignore[assignment]
        self.assertTrue(diarization.is_available())
        self.assertEqual(diarization.deps(), [])
        self.results["diarization"] = {
            "threshold": diarization.CLUSTER_THRESHOLD,
            "two_singer_30s": {
                "elapsed_s": elapsed,
                "num_speakers": res["num_speakers"],
                "chorus": res["chorus"],
                "labels": [s["label"] for s in res["speakers"]],
            },
            "alt_two_singers_70s": {"elapsed_s": alt_elapsed, "num_speakers": res_alt["num_speakers"]},
            "single_singer_12s": {"num_speakers": res1["num_speakers"]},
            "single_real_song_60s": {"elapsed_s": s60_elapsed, "num_speakers": res_s60["num_speakers"]},
            "a_first_rms": round(a_first, 4),
            "a_second_rms": round(a_second, 4),
            "b_first_rms": round(b_first, 4),
            "b_second_rms": round(b_second, 4),
        }

    # ------------------------------------------------------------------ 6. training
    def test_06_train_small_model_and_use(self):
        if SKIP_TRAIN:
            self.skipTest("RVC_SELFTEST_SKIP_TRAIN=1")
        name = "测试小模型"
        rvc_root = WORKSPACE / "models" / "rvc"
        model_dir = rvc_root / name
        dataset_dir = WORKSPACE / "datasets" / name
        params = {
            "name": name,
            "sources": [{"project_id": self.pid, "stem_id": self.stems["train_75"]}],
            "epochs": 10,
            "batch_size": 4,
            "save_every_epoch": 5,
            "sample_rate": 40000,
            "f0_method": "rmvpe",
        }
        job = self.submit("train", params, timeout=1500, label="train_10ep")
        res = self.assert_done(job, "train")
        print(f"\n[job] train elapsed={job['_elapsed']}s result_keys={sorted(res.keys())}", flush=True)
        self.assertEqual(res.get("model_id"), name, f"result: {res}")
        self.assertEqual(job["result"].get("model_id"), name)

        # progress was reported from Applio epoch lines (not stuck at 0/100)
        trace = job["_trace"]
        mids = [t for t in trace if isinstance(t.get("progress"), (int, float)) and 36 <= t["progress"] < 90]
        self.assertTrue(mids, f"no training epoch progress observed: {trace}")
        self.assertTrue(any("训练中 第" in (t.get("message") or "") for t in trace), f"epoch messages missing: {trace[-10:]}")
        logs = "\n".join(job["log"])
        self.assertIn("训练完成", logs)
        self.assertIn("试听已生成", logs)
        self.assertIn("已清理训练中间产物", logs)

        # --- checkpoints / index / model_info
        self.assertTrue(model_dir.is_dir(), f"model dir missing: {model_dir}")
        self.assertEqual(model_dir.resolve().parent, rvc_root.resolve())
        pths = sorted(p.name for p in model_dir.glob("*.pth"))
        ck_names = sorted(p for p in pths if not p.startswith(("G_", "D_")))
        self.assertGreaterEqual(len(ck_names), 2, f"expected >=2 save points, got {pths}")
        for fn in ck_names:
            self.assertRegex(fn, rf"^{re.escape(name)}_\d+e_\d+s\.pth$")
        index_file = model_dir / f"{name}.index"
        self.assertTrue(index_file.is_file() and index_file.stat().st_size > 0, f"index missing: {model_dir}")
        self.assertTrue((model_dir / "model_info.json").is_file(), "model_info.json missing")
        self.assertTrue((model_dir / "reference.wav").is_file(), "reference.wav missing")
        self.assertTrue((model_dir / "previews").is_dir(), "previews dir missing")

        # --- model discovered live with source=trained
        model = rvc.get_model(name)
        self.assertIsNotNone(model, "new model not discoverable")
        self.assertEqual(model["source"], "trained")
        self.assertEqual(model["name"], name)
        self.assertEqual(model["index_rel"], f"{name}.index")
        self.assertGreaterEqual(len(model["checkpoints"]), 2)
        self.assertEqual(model["active_checkpoint_id"], model["checkpoints"][-1]["id"])
        self.assertEqual(model["params"]["sample_rate"], 40000)
        self.assertEqual(model["params"]["epochs"], 10)
        self.assertEqual(model["params"]["batch_size"], 4)
        self.assertEqual(model["params"]["save_every_epoch"], 5)
        st = self.state()
        st_models = {m["id"]: m for m in st["models"]}
        self.assertIn(name, st_models)
        self.assertEqual(st_models[name]["source"], "trained")

        # --- each save point has a playable preview + state metadata
        state = json.loads(rvc.state_file().read_text("utf-8"))
        entry = state.get(name)
        self.assertIsInstance(entry, dict, "rvc_state.json missing model entry")
        self.assertEqual(entry.get("source"), "trained")
        self.assertEqual(entry.get("index_rel"), f"{name}.index")
        self.assertEqual(entry.get("active_checkpoint_id"), model["active_checkpoint_id"])
        self.assertIs(entry.get("incomplete"), False, "successful training must mark the model complete")
        self.assertIs(model.get("incomplete"), False, "Model.incomplete should be exposed (R-34)")
        for c in model["checkpoints"]:
            self.assertIsNotNone(c["preview_rel"], f"{c['filename']} has no preview")
            p = model_dir / c["preview_rel"]
            self.assertTrue(p.is_file(), f"preview missing: {p}")
            self.assertGreater(p.stat().st_size, 5000)
            info = ffprobe(p)
            self.assertEqual(info["codec"], "mp3")
            self.assertGreater(info["duration"], 8.0)
            self.assertLess(info["duration"], 13.5)
            self.assertIsInstance(c["preview_duration"], float)
            self.assertAlmostEqual(c["preview_duration"], info["duration"], delta=0.3)
            self.assertIn(c["filename"], (entry.get("checkpoints") or {}))
            payload = self.api.checkpoint_audio(name, c["id"])
            self.assertIsNotNone(payload, f"checkpoint_audio returned None for {c['filename']}")
            self.assertGreater(len(payload.get("b64") or ""), 1000)
        # default preview ref = longest dataset audio, first 12s
        ref_dur = wav_stats(model_dir / "reference.wav")["duration"]
        self.assertGreater(ref_dur, 8.0)
        self.assertLessEqual(ref_dur, 12.2)
        self.assertEqual((entry.get("preview_source") or {}).get("mode"), "longest")

        # --- retention policy: intermediates + resume ckpts cleaned, dataset kept
        self.assertFalse((model_dir / "sliced_audios").exists(), "sliced_audios should be cleaned")
        self.assertFalse((model_dir / "extracted").exists(), "extracted should be cleaned")
        self.assertFalse(any(p.startswith(("G_", "D_")) for p in pths), f"G_/D_ resume ckpts should be cleaned: {pths}")
        self.assertFalse((model_dir / "training_data.json").exists())
        self.assertTrue((model_dir / "config.json").is_file(), "config.json should be kept")
        self.assertTrue(dataset_dir.is_dir(), "training dataset should be kept")
        ds_wavs = list(dataset_dir.glob("*.wav"))
        self.assertEqual(len(ds_wavs), 1, f"dataset files: {ds_wavs}")
        # no stray temp files inside model dir
        allowed_suffix = {".pth", ".index", ".json", ".wav", ".mp3"}
        stray = [p.name for p in model_dir.iterdir() if p.is_file() and p.suffix.lower() not in allowed_suffix]
        self.assertFalse(stray, f"unexpected files in model dir: {stray}")

        # --- model is immediately usable for convert (QA E4)
        conv_job = self.submit(
            "convert",
            {
                "project_id": self.pid,
                "stem_ids": [self.stems["ref_12"]],
                "model_id": name,
                "checkpoint_id": model["checkpoints"][0]["id"],
                "pitch": 0,
            },
            timeout=420,
            label="convert_new_model_12s",
        )
        conv_res = self.assert_done(conv_job, "convert(new model)")
        conv_ids = conv_res.get("converted_stem_ids") or []
        self.assertEqual(len(conv_ids), 1)
        project = self.project()
        conv_stem = store.get_stem(project, conv_ids[0])
        self.assertEqual(conv_stem["model_id"], name)
        self.assertEqual(conv_stem["model_label"], name)
        self.assertEqual(conv_stem["checkpoint_id"], model["checkpoints"][0]["id"])
        self.assertIn(name, conv_stem["label"])
        conv_path = store.stem_path(project, conv_stem)
        self.assertTrue(conv_path.is_file())
        conv_stats = wav_stats(conv_path)
        self.assertEqual(conv_stats["sr"], 44100)
        self.assertGreater(conv_stats["rms"], 0.002)
        self.assertAlmostEqual(conv_stats["duration"], wav_stats(self.media["ref_12"])["duration"], delta=0.25)
        self.assertRegex(conv_stem["rel"], r"^stems/converted_.*\.wav$")
        self.assertRegex(conv_stem["rel"], r"^[ -~]+$", "new-model converted filename must be ASCII-safe")

        self.results["train"] = {
            "model_id": name,
            "elapsed_s": job["_elapsed"],
            "checkpoints": ck_names,
            "previews": {c["filename"]: c["preview_rel"] for c in model["checkpoints"]},
            "reference_duration": ref_dur,
            "index_bytes": index_file.stat().st_size,
            "convert_new_model_s": conv_job["_elapsed"],
        }

    # ------------------------------------------------------------------ 7. delete safety
    def test_07_delete_model_safety(self):
        src = WORKSPACE / "models" / "rvc" / "test01"
        clone = WORKSPACE / "models" / "rvc" / "test01_copy"
        if clone.exists():
            shutil.rmtree(clone, ignore_errors=True)
        cp = _run(["cp", "-Rc", str(src), str(clone)], timeout=300)
        if cp.returncode != 0:
            shutil.copytree(src, clone)
        names = [m["id"] for m in rvc.list_models()]
        self.assertIn("test01_copy", names)
        model = rvc.get_model("test01_copy")
        self.assertEqual(model["source"], "imported")
        # set active -> writes a state entry; delete must remove it too
        self.assertTrue(self.api.set_active_checkpoint("test01_copy", model["checkpoints"][0]["id"]))
        self.assertIn("test01_copy", json.loads(rvc.state_file().read_text("utf-8")))
        self.assertTrue(self.api.delete_model("test01_copy"))
        self.assertFalse(clone.exists(), "clone dir should be deleted")
        self.assertNotIn("test01_copy", [m["id"] for m in rvc.list_models()])
        self.assertNotIn("test01_copy", json.loads(rvc.state_file().read_text("utf-8")))
        self.assertTrue(src.is_dir(), "real test01 must not be touched")
        self.assertIn("test01", [m["id"] for m in rvc.list_models()])
        # non-existent model -> False; unsafe ids -> error; outside files untouched
        self.assertFalse(self.api.delete_model("definitely_not_a_model"))
        outside = WORKSPACE / "models" / "outside_probe"
        outside.mkdir(parents=True, exist_ok=True)
        (outside / "keep.txt").write_text("x", "utf-8")
        for bad in ("../outside_probe", "../rvc/Applio", "../../models/outside_probe", "/tmp"):
            with self.assertRaises(RuntimeError) as ctx:
                self.api.delete_model(bad)
            self.assertTrue((outside / "keep.txt").is_file(), f"unsafe delete touched outside dir: {bad}")
            self.assertIn("非法", str(ctx.exception), f"{bad} -> {ctx.exception}")
        self.assertTrue(outside.is_dir())
        self.assertEqual((outside / "keep.txt").read_text("utf-8"), "x")

    # ------------------------------------------------------------------ 8. validation / failure detection
    def test_08_train_validation_and_soft_failure(self):
        before_dirs = set(p.name for p in (WORKSPACE / "models" / "rvc").iterdir())
        before_ds = set(p.name for p in (WORKSPACE / "datasets").iterdir()) if (WORKSPACE / "datasets").is_dir() else set()

        def expect_error(params: dict, *needles: str, timeout: float = 30) -> str:
            job = self.submit("train", params, timeout=timeout)
            return self.assert_error(job, *needles)

        base = {
            "name": "校验测试",
            "sources": [{"project_id": self.pid, "stem_id": self.stems["train_75"]}],
            "epochs": 10,
            "batch_size": 4,
            "save_every_epoch": 5,
        }
        expect_error({**base, "name": "../evil"}, "非法字符")
        expect_error({**base, "name": "a/b"}, "非法字符")
        expect_error({**base, "name": ".."}, "模型名称")
        expect_error({**base, "name": "G_bad"}, "G_/D_")
        expect_error({**base, "name": "   "}, "模型名称")
        expect_error({**base, "name": "test01"}, "同名模型已存在")
        expect_error({**base, "name": "x" * 80}, "过长")
        expect_error({**base, "name": "校验测试", "sources": []}, "至少 1 条")
        expect_error({**base, "name": "校验测试", "sources": [{"project_id": self.pid, "stem_id": "s_missing"}]}, "音轨不存在")
        expect_error({**base, "name": "校验测试", "sample_rate": 32000}, "40000")
        expect_error({**base, "name": "校验测试", "epochs": 0}, "训练轮数")
        expect_error({**base, "name": "校验测试", "batch_size": 999}, "batch")
        expect_error({**base, "name": "校验测试", "save_every_epoch": 0}, "保存间隔")
        expect_error({**base, "name": "校验测试", "f0_method": "harvest"}, "rmvpe")
        expect_error({**base, "name": "校验测试", "preview": {"project_id": self.pid}}, "preview")
        expect_error({**base, "name": "校验测试", "preview": {"project_id": "p_nope", "stem_id": "s_x"}}, "项目不存在")
        # no directories leaked by rejected requests
        self.assertEqual(before_dirs, set(p.name for p in (WORKSPACE / "models" / "rvc").iterdir()))
        self.assertEqual(before_ds, set(p.name for p in (WORKSPACE / "datasets").iterdir()) if (WORKSPACE / "datasets").is_dir() else set())
        self.assertFalse((TEST_ROOT / "evil").exists())

        # --- Applio soft failure (exit 0 + "Preprocessing failed ..." in output): must be
        # detected, reported in Chinese, and the partial model dir/dataset cleaned up.
        calls = {"n": 0}

        def fake_run_applio(args, **kwargs):
            calls["n"] += 1
            return {
                "returncode": 0,
                "lines": [f"Starting preprocess...", f"Preprocessing failed for model 失败测试."],
                "tail": ["Preprocessing failed for model 失败测试."],
                "errors": ["Preprocessing failed for model 失败测试."],
                "cmd": ["python", "core.py", *args],
            }

        orig = rvc.run_applio
        rvc.run_applio = fake_run_applio  # type: ignore[assignment]
        try:
            params = {**base, "name": "失败测试"}
            job = Job("j_softfail_test", "train", params)
            with self.assertRaises(RuntimeError) as ctx:
                training.train_task(job, params)
            err = str(ctx.exception)
            self.assertIn("音频预处理失败", err)
            self.assertIn("Preprocessing failed", err)
            self.assertEqual(calls["n"], 1)
            self.assertFalse((WORKSPACE / "models" / "rvc" / "失败测试").exists(), "partial model dir must be cleaned")
            self.assertFalse((WORKSPACE / "datasets" / "失败测试").exists(), "partial dataset must be cleaned")
            self.assertIn("清理本次训练的临时产物", "\n".join(job.logs))
        finally:
            rvc.run_applio = orig  # type: ignore[assignment]
        self.assertNotIn("失败测试", [m["id"] for m in rvc.list_models()])

        # --- R-37: truncated / tiny .pth files must never be listed as usable checkpoints
        bad_model = WORKSPACE / "models" / "rvc" / "破损模型"
        bad_model.mkdir(parents=True, exist_ok=True)
        src_pth = WORKSPACE / "models" / "rvc" / "test01" / "test01_2e_12s.pth"
        with open(src_pth, "rb") as fh, open(bad_model / "破损模型_5e_30s.pth", "wb") as out:
            out.write(fh.read(6 * 1024 * 1024))  # truncated mid-file: ~6 MB, not a valid zip
        (bad_model / "破损模型_10e_60s.pth").write_bytes(b"P" * 4096)  # far too small
        self.assertTrue(rvc.is_valid_checkpoint_file(src_pth), "real checkpoint must pass integrity check")
        self.assertFalse(rvc.is_valid_checkpoint_file(bad_model / "破损模型_5e_30s.pth"))
        self.assertFalse(rvc.is_valid_checkpoint_file(bad_model / "破损模型_10e_60s.pth"))
        self.assertEqual(rvc.scan_checkpoints("破损模型", bad_model, {}), [])
        self.assertIsNone(rvc.get_model("破损模型"), "model with only broken pth must not be listed")
        self.assertNotIn("破损模型", [m["id"] for m in rvc.list_models()])
        shutil.rmtree(bad_model, ignore_errors=True)

        # --- R-29: a killed/silent Applio process must not be summarized with progress lines
        res_killed = {
            "returncode": -9,
            "lines": [
                "qa_mini | epoch=5 | step=70 | time=19:53:17 | training_speed=0:00:46",
                "Saved model '/x/G_2333333.pth' (epoch 5)",
                "Saved model '/x/D_2333333.pth' (epoch 5)",
                "/x/resource_tracker.py:279: UserWarning: resource_tracker: There appear to be 15 leaked semaphore objects",
                "warnings.warn('resource_tracker: There appear to be %d '",
            ],
            "errors": [],
            "tail": [],
        }
        msg = rvc.applio_failure(res_killed, "模型训练") or ""
        self.assertIn("Applio 进程被外部终止", msg)
        self.assertIn("信号 9", msg)
        for noisy in ("Saved model", "epoch=5", "resource_tracker", "training_speed"):
            self.assertNotIn(noisy, msg, f"progress/noise leaked into error summary: {msg}")
        res_silent = {"returncode": 1, "lines": ["epoch=1 | step=14 | time=00:00:10"], "errors": [], "tail": []}
        msg2 = rvc.applio_failure(res_silent, "模型训练") or ""
        self.assertIn("异常退出", msg2)
        self.assertIn("退出码 1", msg2)
        self.assertNotIn("epoch=1", msg2)

        # --- scripted Applio: exercise failure-after-savepoint (PRODUCT: 保留已有保存点)
        # and preview failure retention without spending minutes on real training.
        def make_fake_pth(path: Path) -> None:
            """A structurally valid checkpoint stand-in: zip archive > 5 MB (R-37)."""
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as zf:
                zf.writestr("archive/data.pkl", b"\x00" * (5 * 1024 * 1024 + 65536))

        def stage_fake(name: str, *, train_saves=(5,), fail_at: str | None = None):
            mdir = WORKSPACE / "models" / "rvc" / name

            def fake(args, **kwargs):
                on_line = kwargs.get("on_line")
                cmd = str(args[0]) if args else ""
                lines: list[str] = []
                if cmd == "preprocess":
                    if fail_at == "preprocess":
                        lines = [f"Preprocessing failed for model {name}."]
                        return {"returncode": 0, "lines": lines, "tail": lines, "errors": lines, "cmd": []}
                    (mdir / "sliced_audios").mkdir(parents=True, exist_ok=True)
                    (mdir / "sliced_audios" / "0_0_0.wav").write_bytes(b"RIFF" + b"\0" * 100)
                    (mdir / "model_info.json").write_text(json.dumps({"total_seconds": 75.0}), "utf-8")
                    lines = [f"Model {name} preprocessed successfully."]
                elif cmd == "extract":
                    (mdir / "extracted").mkdir(parents=True, exist_ok=True)
                    (mdir / "extracted" / "0_0_0.npy").write_bytes(b"\0" * 32)
                    (mdir / "filelist.txt").write_text("x\n", "utf-8")
                    lines = [f"Model {name} extracted successfully."]
                elif cmd == "train":
                    (mdir / "f0").mkdir(parents=True, exist_ok=True)
                    (mdir / "f0" / "x.npy").write_bytes(b"\0" * 8)
                    (mdir / "G_2333333.pth").write_bytes(b"G" * 64)
                    (mdir / "D_2333333.pth").write_bytes(b"D" * 64)
                    for ep in train_saves:
                        make_fake_pth(mdir / f"{name}_{ep}e_{ep * 6}s.pth")
                    rec = f"{name} | epoch={train_saves[0]} | step={train_saves[0] * 6} | time=00:00:01"
                    lines = [rec]
                    if on_line:
                        on_line(rec)
                    if fail_at == "train":
                        fail = f"Training failed for model {name}."
                        lines = [rec, fail]
                        return {"returncode": 0, "lines": lines, "tail": lines, "errors": [fail], "cmd": []}
                    lines.append(f"Model {name} trained successfully.")
                elif cmd == "index":
                    (mdir / f"{name}.index").write_bytes(b"I" * 128)
                    lines = [f"Index file for {name} generated successfully."]
                else:
                    lines = ["Converting audio ...", "Conversion completed."]
                return {"returncode": 0, "lines": lines, "tail": lines, "errors": [], "cmd": []}

            return fake

        # case B: training fails at epoch 5 after saving 1 checkpoint -> keep the save point,
        # mark incomplete, clean intermediates; same-name retry replaces it.
        name_b = "中断测试"
        model_b = WORKSPACE / "models" / "rvc" / name_b
        ds_b = WORKSPACE / "datasets" / name_b
        orig = rvc.run_applio
        rvc.run_applio = stage_fake(name_b, train_saves=(5,), fail_at="train")  # type: ignore[assignment]
        try:
            params = {**base, "name": name_b}
            job = Job("j_midfail_test", "train", params)
            with self.assertRaises(RuntimeError) as ctx:
                training.train_task(job, params)
            err = str(ctx.exception)
            logs = "\n".join(job.logs)
            self.assertIn("模型训练失败", err)
            self.assertIn("已保留 1 个可推理保存点", err)
            self.assertTrue(model_b.is_dir(), "model dir with a save point must be preserved")
            self.assertTrue((model_b / f"{name_b}_5e_30s.pth").is_file())
            self.assertFalse((model_b / "G_2333333.pth").exists(), "G_ resume checkpoint should be cleaned")
            self.assertFalse((model_b / "D_2333333.pth").exists())
            self.assertFalse((model_b / "sliced_audios").exists())
            self.assertFalse((model_b / "f0").exists())
            self.assertTrue(ds_b.is_dir(), "dataset should be kept alongside the preserved save point")
            state = json.loads(rvc.state_file().read_text("utf-8"))
            self.assertEqual(state[name_b].get("source"), "trained")
            self.assertIs(state[name_b].get("incomplete"), True)
            m_b = rvc.get_model(name_b)
            self.assertIsNotNone(m_b, "preserved save point must be discoverable")
            self.assertEqual(m_b["source"], "trained")
            self.assertEqual(len(m_b["checkpoints"]), 1)
            self.assertIs(m_b.get("incomplete"), True, "Model.incomplete should expose the incomplete state (R-34)")
            self.assertIn("保留内容", logs)
        finally:
            rvc.run_applio = orig  # type: ignore[assignment]

        # R-33: if a dependency check fails during a same-name retry, the preserved
        # incomplete model must NOT be deleted (destructive cleanup happens only after
        # all read-only validation passes).
        orig_pretrained = training._check_pretrained
        training._check_pretrained = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("RVC 预训练资源不完整（缺少：模拟）"))  # type: ignore[assignment]
        try:
            params = {**base, "name": name_b}
            job = Job("j_midfail_depcheck", "train", params)
            with self.assertRaises(RuntimeError) as ctx:
                training.train_task(job, params)
            self.assertIn("预训练资源不完整", str(ctx.exception))
            self.assertTrue((model_b / f"{name_b}_5e_30s.pth").is_file(), "R-33: dependency failure must not delete preserved save points")
            self.assertTrue(model_b.is_dir())
            self.assertIs(json.loads(rvc.state_file().read_text("utf-8"))[name_b].get("incomplete"), True)
        finally:
            training._check_pretrained = orig_pretrained  # type: ignore[assignment]

        # retry with the same name: incomplete model is replaced, then fails at preprocess
        # (no save points) -> everything is cleaned and the name is free again.
        rvc.run_applio = stage_fake(name_b, fail_at="preprocess")  # type: ignore[assignment]
        try:
            params = {**base, "name": name_b}
            job = Job("j_midfail_retry", "train", params)
            with self.assertRaises(RuntimeError) as ctx:
                training.train_task(job, params)
            err = str(ctx.exception)
            logs = "\n".join(job.logs)
            self.assertIn("音频预处理失败", err)
            self.assertIn("未生成保存点", err)
            self.assertIn("重新训练将清理", logs)
            self.assertFalse(model_b.exists(), "incomplete model should be replaced on retry")
            self.assertFalse(ds_b.exists())
            self.assertNotIn(name_b, rvc.read_state())
        finally:
            rvc.run_applio = orig  # type: ignore[assignment]

        # case C: training + index succeed, preview generation fails -> keep model/index,
        # state stays complete (incomplete=False), previews can be generated later.
        name_c = "保点测试"
        model_c = WORKSPACE / "models" / "rvc" / name_c
        ds_c = WORKSPACE / "datasets" / name_c
        orig_prev = rvc.make_previews

        def boom(*args, **kwargs):
            raise RuntimeError("试听生成失败：模拟错误")

        rvc.run_applio = stage_fake(name_c, train_saves=(5, 10))  # type: ignore[assignment]
        rvc.make_previews = boom  # type: ignore[assignment]
        try:
            params = {**base, "name": name_c}
            job = Job("j_previewfail_test", "train", params)
            with self.assertRaises(RuntimeError) as ctx:
                training.train_task(job, params)
            err = str(ctx.exception)
            logs = "\n".join(job.logs)
            self.assertIn("试听生成失败", err)
            self.assertIn("已训练完成并保留 2 个保存点", err)
            self.assertTrue(model_c.is_dir(), "trained model must be kept when only previews failed")
            self.assertTrue((model_c / f"{name_c}_5e_30s.pth").is_file())
            self.assertTrue((model_c / f"{name_c}_10e_60s.pth").is_file())
            self.assertTrue((model_c / f"{name_c}.index").is_file())
            self.assertFalse((model_c / "G_2333333.pth").exists())
            self.assertFalse((model_c / "sliced_audios").exists())
            self.assertTrue(ds_c.is_dir())
            state = json.loads(rvc.state_file().read_text("utf-8"))
            self.assertEqual(state[name_c].get("source"), "trained")
            self.assertIs(state[name_c].get("incomplete"), False)
            m_c = rvc.get_model(name_c)
            self.assertIsNotNone(m_c)
            self.assertEqual(len(m_c["checkpoints"]), 2)
            self.assertEqual(m_c["index_rel"], f"{name_c}.index")
            self.assertEqual(m_c["active_checkpoint_id"], m_c["checkpoints"][-1]["id"])
            self.assertTrue(all(c["preview_rel"] is None for c in m_c["checkpoints"]))
            self.assertIs(m_c.get("incomplete"), False, "post-train preview failure keeps the model complete")
        finally:
            rvc.make_previews = orig_prev  # type: ignore[assignment]
            rvc.run_applio = orig  # type: ignore[assignment]
        self.assertTrue(self.api.delete_model(name_c))
        shutil.rmtree(ds_c, ignore_errors=True)

        # --- rvc.deps: all present locally; missing ones listed with hf-mirror URLs
        self.assertEqual(rvc.deps(), [], "all RVC pretrained resources present on this machine")
        real_settings = rvc.rvc_settings
        try:
            fake_dir = TEST_ROOT / "fake_rvc"
            (fake_dir / "rvc" / "models").mkdir(parents=True, exist_ok=True)
            rvc.rvc_settings = lambda: {**real_settings(), "rvc_dir": fake_dir}  # type: ignore[assignment]
            missing = rvc.deps()
            self.assertEqual(len(missing), 7, f"expected 7 missing pretrained files, got {[d['id'] for d in missing]}")
            for d in missing:
                self.assertEqual(d["module"], "rvc")
                self.assertTrue(d["id"].startswith("rvc."))
                self.assertIsInstance(d["urls"], list)
                self.assertTrue(any("hf-mirror" in u for u in d["urls"]), d)
                self.assertTrue(any("huggingface.co" in u for u in d["urls"]), d)
                self.assertEqual(d["kind"], "file")
                self.assertTrue(str(d["dest"]).startswith(str(fake_dir)))
        finally:
            rvc.rvc_settings = real_settings  # type: ignore[assignment]
        self.assertEqual(rvc.deps(), [])
        self.results["validation"] = {"soft_failure_detected": True, "missing_dep_ids": [d["id"] for d in missing]}


if __name__ == "__main__":
    unittest.main(verbosity=2)
