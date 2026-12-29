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
   source, converted stem metadata + non-silence (v0.2.1: stem ``label`` is the
   voice/model name only, e.g. ``"test01"``, no ``"源 → 模型"`` prefix; source
   relation kept via ``source_stem_id``); repeated conversion replaces the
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
9. v0.2 CONTRACT_V2 §5 ``convert_file`` (standalone tool): active-checkpoint
   default, workspace-relative input, 44.1 kHz mono WAV under
   ``tools/convert/convert_<ts>_<slug>.wav``, atomic output/no temp leak, no
   project/stem created, no overwrite between runs; path confinement (outside
   workspace, ``..`` traversal, symlink escape, directory, missing → "路径无效"),
   bad model/checkpoint/f0/pitch, non-audio file.
10. v0.2 CONTRACT_V2 §5 training ``files`` sources: mixed with ``sources`` in a
    real short run (2 epochs, save every epoch) → 2 save points + previews +
    index + reference.wav, both materials converted to 44.1 kHz mono in the
    dataset, longest-file preview reference recorded in state; ``files`` path
    confinement/validation errors; ``convert_file`` with a Chinese-named model
    (ASCII-safe slug).
11. v0.2 CONTRACT_V2 §5 / §6.5 ``import_model`` (lead ruling A): importing cloned
    ``test01`` pths + index + reference into a custom-named model → reference given
    ⇒ auto previews for every checkpoint (playable via ``checkpoint_audio``), then
    the frontend's chained ``preview_checkpoints {model_id, path}`` reuses them
    without regenerating; ``set_active_checkpoint``; usable by ``convert_file`` and
    project ``convert``; ``auto_preview:false`` keeps the import lightweight (only
    reference.wav saved) and a later preview falls back to reference.wav;
    arbitrary-named pth (``myvoice.pth``) → default name, label = file stem, no
    epoch/step, no reference ⇒ no previews, ``preview_checkpoints`` with workspace
    ``path`` (bad/missing/non-audio rejected, path wins over project/stem, caches
    reference.wav); duplicate pth names get ``_2`` suffix; same-name / G_/D_
    (case-insensitive) / truncated / tiny / non-.pth / outside-workspace / bad
    index / bad reference / empty / >10 files / reserved & G_-prefixed names / name
    traversal rejected readably with no leftovers or staging dirs; V2-20 legacy-state
    migration (non-empty entry without ``source`` → trained & retrainable; bare dir
    → imported).
12. v0.2.1 CONTRACT_V2 §6.7 de-electric + voice naming: converted labels are the
    voice name for both project ``convert`` and ``convert_file`` (kept
    ``source_stem_id``/``model_label``/``model_id``/``checkpoint_id``; imported
    models use their name too); ``de_electric`` defaults to false (no helper call,
    plain output, result ``de_electric=false``); with ``de_electric=true`` on a
    12 s vocal containing long synthetic S/SH bursts the S/SH transplant runs
    (helper under the Applio venv), reports ``de_electric=true`` +
    ``de_electric_segments >= 1``, preserves duration/sample-rate/channels/sample
    count and measurably changes the output; failure injection
    (``rvc.de_electric.apply_de_electric`` raising) keeps the plain conversion,
    logs a warning and reports ``de_electric=false`` + ``de_electric_error``; the
    helper edge cases (missing source/target, non-audio target, no-S reference →
    bit-identical target, bad ``MUSIC_COVER_DE_ELECTRIC_PYTHON``) fail safe
    without touching the converted WAV; ``_as_bool_flag`` string/bool parsing.
13. v0.2.3 CONTRACT_V2 §9.4 de-muffle ("清晰人声（去闷/提亮）") + shared
    ``backend.dsp_eq``: chain spec order (HP 70 Hz Q0.7071 → peaking 250 Hz
    -2.5 dB Q1.0 → peaking 3500 Hz +3.0 dB Q0.9 → high-shelf 9000 Hz +2.5 dB S=1)
    and analytic response (30 Hz cut, -3 dB at 70 Hz, 250 Hz -2.5 dB, 3500 Hz
    +3.0 dB, 12 kHz > +1.5 dB); deterministic helper DSP on a synthetic tone+noise
    signal (low/mid/presence/air band gains, mono & stereo I/O, sample count /
    sample rate / duration preserved, helper output == independent
    ``dsp_eq.apply_de_muffle`` reference bit-for-bit, corr > 0.9999); silent input
    untouched; bad/missing target errors leave file untouched; test-only
    ``MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1`` injection; end-to-end
    ``convert_file`` default (spy: post-process never called, ``de_muffle=false``,
    no error — even with FORCE_FAIL set when disabled) vs ``de_muffle=true``
    (``de_muffle=true`` + 4-step ``de_muffle_chain``, log
    ``清晰人声（去闷/提亮）：已应用（…）``, duration/sr/channels/sample count preserved,
    output differs, low-mid cut / presence & air lift, closer to the EQ'd
    reference than to plain output); failure fallback (FORCE_FAIL end-to-end,
    monkeypatched raise) keeps conversion + log
    ``警告：清晰人声（去闷/提亮）失败，已保留原转换结果`` + ``de_muffle=false`` +
    ``de_muffle_error``; project ``convert`` default vs true (stem label =
    voice name, replaced conversion, duration, band changes), failure fallback,
    multi-stem partial failure (successful stem EQ'd, failed stem keeps previous
    stage, top-level ``de_muffle=false`` + error names failed stem); combination
    with ``de_electric``: order ``de_electric → de_muffle``, both flags/segments,
    independent failures (de_electric fails → de_muffle still applied; de_muffle
    fails → de_electric result kept).

Run with real engines; timings are recorded in ``<TEST_ROOT>/evidence/timings.json``.
Note: the full suite now takes ~11-12 minutes (two short real trainings: 10 epochs
+ 2 epochs, plus real previews/conversions for import/convert_file, de-electric
and de-muffle checks).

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
        sr, ch, n, width = w.getframerate(), w.getnchannels(), w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
    data = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    if data.size == 0:
        return {"sr": sr, "channels": ch, "width": width, "duration": 0.0, "rms": 0.0, "peak": 0.0}
    return {
        "sr": sr,
        "channels": ch,
        "width": width,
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


def make_sibilant_source(src: Path, dst: Path) -> Path:
    """Copy a vocal clip and overlay two long synthetic S/SH hiss bursts.

    Used by the de-electric tests: the overlaid 3.8 kHz+ noise bursts give
    ``auto_segments`` clear long fricatives (>=80 ms, centroid >6 kHz) so the
    sibilant-transplant has segments to repair deterministically.
    """
    import numpy as np

    with wave.open(str(src), "rb") as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    rng = np.random.default_rng(42)

    def _add_hiss(x: "np.ndarray", t0: float, t1: float, amp: float = 0.16) -> None:
        a, b = int(t0 * sr), int(t1 * sr)
        m = b - a
        noise = rng.standard_normal(m).astype("float32")
        spec = np.fft.rfft(noise)
        freqs = np.fft.rfftfreq(m, 1.0 / sr)
        spec[freqs < 3800] = 0
        hiss = np.fft.irfft(spec, m).astype("float32")
        hiss = hiss / (float(np.abs(hiss).max()) + 1e-9) * amp
        env = np.ones(m, dtype="float32")
        k = max(1, int(0.01 * sr))
        env[:k] = np.linspace(0, 1, k)
        env[-k:] = np.linspace(1, 0, k)
        x[a:b] = np.clip(x[a:b] + hiss * env, -0.98, 0.98)

    _add_hiss(x, 2.0, 2.45)
    _add_hiss(x, 7.2, 7.65)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1.0, 1.0) * 32767).astype("<i2").tobytes())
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
        # The real test01 dir may have been used by the app (previews/reference.wav);
        # strip them from the clone so this suite always starts from a fresh model
        # (test_01 expects null previews, test_02 generates them from a passed stem).
        for p in sorted((dst_test01 / "previews").glob("*")) if (dst_test01 / "previews").is_dir() else []:
            try:
                if p.is_file():
                    p.unlink()
            except OSError:
                pass
        try:
            (dst_test01 / "reference.wav").unlink(missing_ok=True)
        except OSError:
            pass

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

        # v0.2 CONTRACT_V2 §5: standalone tool files must live inside WORKSPACE
        uploads = WORKSPACE / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        cls.ws_files = {
            "tool_12": uploads / "tool_vocal_12s.wav",
            "extra_30": uploads / "extra_train_30s.wav",
        }
        shutil.copyfile(cls.media["ref_12"], cls.ws_files["tool_12"])
        extra = make_clip(vocals_a, MEDIA / "extra_train_30s.wav", 70, 30)
        shutil.copyfile(extra, cls.ws_files["extra_30"])
        # v0.2.1 de-electric fixture: 12 s vocal with two long synthetic S/SH bursts
        # (usable both as a standalone workspace upload and as a project stem)
        cls.media["de_12"] = make_sibilant_source(cls.media["ref_12"], MEDIA / "vocal_sibilant_12s.wav")
        cls.ws_files["de_12"] = uploads / "tool_vocal_12s_sibilant.wav"
        shutil.copyfile(cls.media["de_12"], cls.ws_files["de_12"])

        # --- project with vocal stems
        pdir = store.project_dir(cls.pid)
        (pdir / "original").mkdir(parents=True, exist_ok=True)
        (pdir / "stems").mkdir(parents=True, exist_ok=True)
        # keep project self-contained: copy the clips into the project
        for key, rel in (
            ("train_75", "stems/vocals_train.wav"),
            ("conv_25", "stems/vocals_conv.wav"),
            ("ref_12", "stems/vocals_ref.wav"),
            ("de_12", "stems/vocals_de.wav"),
        ):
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
            ("de_12", "人声（S/SH 测试）", "stems/vocals_de.wav"),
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
        self.assertIn("convert_file", st["tasks"], "v0.2 CONTRACT_V2 §5 convert_file task missing")
        self.assertIn("import_model", st["tasks"], "v0.2 CONTRACT_V2 §5 import_model task missing")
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
        # v0.2.1 naming: converted track label is the voice/model name only (no "源 → 模型" prefix)
        self.assertEqual(stem["label"], "test01", f"converted label must be the voice name: {stem['label']!r}")
        self.assertEqual(stem["label"], stem["model_label"])
        self.assertNotIn("→", stem["label"])
        self.assertNotIn("人声", stem["label"])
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
            self.assertNotIn("set_active_checkpoint", self.state().get("tasks", []), "TASKS are only the contract tasks")
            self.assertEqual(
                set(rvc.TASKS), {"convert", "convert_file", "import_model", "preview_checkpoints"}
            )
            self.assertNotIn("set_active_checkpoint", rvc.TASKS)
            for task in ("convert", "convert_file", "import_model", "preview_checkpoints"):
                self.assertIn(task, self.state().get("tasks", []), f"{task} not exposed via bridge tasks")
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
        # v0.2.1: label = voice name only
        self.assertEqual(conv_stem["label"], name)
        self.assertNotIn("→", conv_stem["label"])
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
            # v0.2.3 issue #1: swift.onnx is optional → 6 required entries, never swift
            self.assertEqual(len(missing), 6, f"expected 6 required missing pretrained files, got {[d['id'] for d in missing]}")
            self.assertFalse(any("swift" in d["id"] for d in missing), "optional rvc.swift must not be a required dep")
            self.assertEqual(
                [d["id"] for d in missing],
                ["rvc.contentvec.bin", "rvc.contentvec.config", "rvc.rmvpe", "rvc.fcpe", "rvc.f0G40k", "rvc.f0D40k"],
            )
            for d in missing:
                self.assertEqual(d["module"], "rvc")
                self.assertTrue(d["id"].startswith("rvc."))
                self.assertIsInstance(d["urls"], list)
                self.assertEqual(len(d["urls"]), 3, d)
                self.assertTrue(any("hf-mirror" in u for u in d["urls"]), d)
                self.assertTrue(any("modelscope" in u for u in d["urls"]), d)
                self.assertTrue(any("huggingface.co" in u for u in d["urls"]), d)
                self.assertEqual(d["sources"], ["hf-mirror", "modelscope", "huggingface"], d)
                self.assertTrue(d.get("mirror_note"), f"mirror_note missing: {d}")
                self.assertEqual(d["kind"], "file")
                self.assertTrue(str(d["dest"]).startswith(str(fake_dir)))
        finally:
            rvc.rvc_settings = real_settings  # type: ignore[assignment]
        self.assertEqual(rvc.deps(), [])
        self.results["validation"] = {"soft_failure_detected": True, "missing_dep_ids": [d["id"] for d in missing]}

    # ------------------------------------------------------------------ 9. v0.2 convert_file
    def test_09_convert_file_tool(self):
        """CONTRACT_V2 §5: standalone file conversion with workspace-confined paths."""
        model = rvc.get_model("test01")
        active_id = model["active_checkpoint_id"]
        ws = WORKSPACE.resolve()
        src = self.ws_files["tool_12"]
        src_dur = wav_stats(src)["duration"]
        out_dir = WORKSPACE / "tools" / "convert"
        before_files = set(p.name for p in out_dir.glob("*")) if out_dir.is_dir() else set()
        projects_before = len(self.state()["projects"])
        project_dirs_before = len([p for p in config.PROJECTS_DIR.iterdir() if p.is_dir()]) if config.PROJECTS_DIR.is_dir() else 0
        stems_before = len(self.project()["stems"])
        src_stat_before = (src.stat().st_size, src.stat().st_mtime_ns)

        # --- success (no checkpoint_id -> model's active checkpoint)
        job = self.submit(
            "convert_file",
            {"path": str(src), "model_id": "test01", "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"},
            timeout=420,
            label="convert_file_test01_12s",
        )
        res = self.assert_done(job, "convert_file")
        print(f"\n[job] convert_file elapsed={job['_elapsed']}s res={res}", flush=True)
        for key in ("path", "rel", "duration", "label"):
            self.assertIn(key, res, f"convert_file result missing {key}")
        out_path = Path(res["path"])
        self.assertTrue(out_path.is_absolute(), "path must be absolute")
        self.assertTrue(out_path.is_file(), f"output missing: {out_path}")
        self.assertEqual(out_path.resolve().parent, ws / "tools" / "convert")
        self.assertEqual(res["rel"], out_path.resolve().relative_to(ws).as_posix())
        self.assertRegex(res["rel"], r"^tools/convert/convert_\d{8}_\d{6}_test01(_\d+)?\.wav$")
        self.assertRegex(res["rel"], r"^[ -~]+$", "convert_file output name must be ASCII-safe")
        self.assertEqual(res["checkpoint_id"], active_id, "omitted checkpoint_id must fall back to active checkpoint")
        self.assertEqual(res["model_id"], "test01")
        self.assertEqual(res["model_label"], "test01")
        # v0.2.1: label = voice name only (no "人声 → 模型" prefix)
        self.assertEqual(res["label"], "test01", f"convert_file label must be the voice name: {res['label']!r}")
        self.assertEqual(res["label"], res["model_label"])
        self.assertNotIn("→", res["label"])
        self.assertNotIn("人声", res["label"])
        stats = wav_stats(out_path)
        self.assertEqual(stats["sr"], 44100)
        self.assertEqual(stats["channels"], 1)
        self.assertEqual(stats["width"], 2, "convert_file output must be 16-bit PCM")
        self.assertAlmostEqual(stats["duration"], src_dur, delta=0.25)
        self.assertAlmostEqual(res["duration"], stats["duration"], delta=0.01)
        self.assertGreater(stats["rms"], 0.002, f"converted file is silent: {stats}")
        # the input file is never modified
        self.assertEqual((src.stat().st_size, src.stat().st_mtime_ns), src_stat_before, "convert_file must not modify its input")
        # standalone: no project / stem created; nothing else changed
        self.assertEqual(len(self.state()["projects"]), projects_before, "convert_file must not create projects")
        self.assertEqual(len([p for p in config.PROJECTS_DIR.iterdir() if p.is_dir()]), project_dirs_before, "convert_file must not create project dirs")
        self.assertEqual(len(self.project()["stems"]), stems_before, "convert_file must not create stems")
        self.assertEqual(sorted(p.name for p in out_dir.glob("*")), sorted(before_files | {out_path.name}))
        self.assertEqual([p.name for p in (WORKSPACE / "logs").glob("convert_file_*")], [], "temp files leaked in logs/")

        # --- second call: explicit checkpoint + workspace-relative input path -> distinct output
        other = next(c for c in model["checkpoints"] if c["id"] != active_id)
        job2 = self.submit(
            "convert_file",
            {"path": res["rel"], "model_id": "test01", "checkpoint_id": other["id"]},
            timeout=420,
            label="convert_file_test01_other_ckpt",
        )
        res2 = self.assert_done(job2, "convert_file(other ckpt)")
        self.assertEqual(res2["checkpoint_id"], other["id"])
        self.assertNotEqual(res2["path"], res["path"], "separate results must not overwrite each other")
        self.assertTrue(Path(res2["path"]).is_file() and out_path.is_file())
        self.assertEqual(wav_stats(Path(res2["path"]))["sr"], 44100)
        expected_files = before_files | {out_path.name, Path(res2["path"]).name}
        self.assertEqual(sorted(p.name for p in out_dir.glob("*")), sorted(expected_files))

        # same-second name collision helper -> "_2" suffix instead of overwriting
        probe_stem = "convert_20260101_000000_test01"
        probe = out_dir / f"{probe_stem}.wav"
        probe.write_bytes(b"x")
        try:
            self.assertEqual(rvc._unique_output_path(out_dir, probe_stem).name, f"{probe_stem}_2.wav")
        finally:
            probe.unlink(missing_ok=True)

        # --- path confinement: outside WORKSPACE, traversal, symlink escape, directory, missing
        outside_file = TEST_ROOT / "outside_secret.wav"
        outside_file.write_bytes(src.read_bytes())
        evil_link = WORKSPACE / "uploads" / "evil_link.wav"
        try:
            if evil_link.exists() or evil_link.is_symlink():
                evil_link.unlink()
            evil_link.symlink_to(outside_file)
            bad_paths = [
                str(outside_file),  # outside workspace
                str(WORKSPACE / ".." / "outside_secret.wav"),  # traversal
                "../outside_secret.wav",
                "/etc/passwd",
                str(evil_link),  # symlink inside workspace -> outside
                str(src.parent),  # directory, not an audio file
                str(WORKSPACE / "uploads" / "missing.wav"),  # missing inside workspace
                "",
            ]
            for bad in bad_paths:
                j = self.submit("convert_file", {"path": bad, "model_id": "test01"}, timeout=60, label="convert_file_bad_path")
                self.assert_error(j, "路径无效")
            # missing path parameter entirely
            j = self.submit("convert_file", {"model_id": "test01"}, timeout=60, label="convert_file_no_path")
            self.assert_error(j, "路径无效")
        finally:
            try:
                evil_link.unlink()
            except OSError:
                pass
        self.assertEqual(sorted(p.name for p in out_dir.glob("*")), sorted(expected_files), "rejected paths must not create outputs")

        # --- bad model / checkpoint / params
        j = self.submit("convert_file", {"path": str(src), "model_id": "no_such_model"}, timeout=60, label="convert_file_bad_model")
        self.assert_error(j, "模型不存在")
        j = self.submit("convert_file", {"path": str(src), "model_id": "test01", "checkpoint_id": "c_deadbeef"}, timeout=60, label="convert_file_bad_ckpt")
        self.assert_error(j, "保存点不存在")
        j = self.submit("convert_file", {"path": str(src), "model_id": "test01", "f0_method": "pm"}, timeout=60, label="convert_file_bad_f0")
        self.assert_error(j, "不支持的音高提取算法")
        j = self.submit("convert_file", {"path": str(src), "model_id": "test01", "pitch": 30}, timeout=60, label="convert_file_bad_pitch")
        self.assert_error(j, "变调范围")
        # non-audio file inside workspace -> readable error, no output
        not_audio = WORKSPACE / "uploads" / "not_audio.wav"
        not_audio.write_text("this is not audio", "utf-8")
        try:
            j = self.submit("convert_file", {"path": str(not_audio), "model_id": "test01"}, timeout=60, label="convert_file_not_audio")
            self.assert_error(j, "音色转换失败", "音频")
        finally:
            not_audio.unlink(missing_ok=True)
        self.assertEqual(sorted(p.name for p in out_dir.glob("*")), sorted(expected_files))

        self.results["convert_file"] = {
            "path": res["path"],
            "rel": res["rel"],
            "duration": res["duration"],
            "src_duration": src_dur,
            "label": res["label"],
            "elapsed_s": job["_elapsed"],
            "second_rel": res2["rel"],
        }

    # ------------------------------------------------------------------ 10. v0.2 training with files
    def test_10_train_with_files(self):
        """CONTRACT_V2 §5: training accepts ``files`` (mixed with ``sources``), paths in WORKSPACE."""
        name = "文件训练小模型"
        rvc_root = WORKSPACE / "models" / "rvc"
        model_dir = rvc_root / name
        dataset_dir = WORKSPACE / "datasets" / name
        ws_file = self.ws_files["extra_30"]
        extra_dur = wav_stats(ws_file)["duration"]
        base = {
            "name": name,
            "sources": [{"project_id": self.pid, "stem_id": self.stems["ref_12"]}],
            "files": [str(ws_file)],
            "epochs": 2,
            "batch_size": 4,
            "save_every_epoch": 1,
            "sample_rate": 40000,
            "f0_method": "rmvpe",
        }

        # --- validation errors (fast; no inference/training starts)
        outside = TEST_ROOT / "outside_train.wav"
        outside.write_bytes(ws_file.read_bytes())
        not_audio = WORKSPACE / "uploads" / "not_audio_train.wav"
        not_audio.write_text("not audio", "utf-8")

        def expect_bad(params: dict, *needles: str) -> str:
            j = self.submit("train", params, timeout=60)
            return self.assert_error(j, *needles)

        try:
            expect_bad({**base, "name": "校验文件", "files": [str(outside)]}, "路径无效")
            expect_bad({**base, "name": "校验文件", "files": ["../outside_train.wav"]}, "路径无效")
            expect_bad({**base, "name": "校验文件", "files": ["/etc/passwd"]}, "路径无效")
            expect_bad({**base, "name": "校验文件", "files": [str(WORKSPACE / "uploads" / "missing.wav")]}, "路径无效")
            expect_bad({**base, "name": "校验文件", "sources": [], "files": [str(outside)]}, "路径无效")
            expect_bad({**base, "name": "校验文件", "files": "not-a-list"}, "files 参数格式错误")
            expect_bad({**base, "name": "校验文件", "sources": [], "files": []}, "至少 1 条")
            expect_bad({**base, "name": "校验文件", "sources": [], "files": [str(not_audio)]}, "不是可读取的音频")
        finally:
            outside.unlink(missing_ok=True)
            not_audio.unlink(missing_ok=True)
        self.assertFalse((rvc_root / "校验文件").exists(), "rejected files requests must not leave a model dir")
        self.assertFalse((WORKSPACE / "datasets" / "校验文件").exists(), "rejected files requests must not leave a dataset")
        self.assertNotIn("校验文件", rvc.read_state())

        # --- real short run: files + sources mixed, 2 epochs, save every epoch
        job = self.submit("train", base, timeout=900, label="train_files_2ep")
        res = self.assert_done(job, "train(files mixed)")
        print(f"\n[job] train(files mixed) elapsed={job['_elapsed']}s result_keys={sorted(res.keys())}", flush=True)
        self.assertEqual(res.get("model_id"), name, f"result: {res}")
        model = rvc.get_model(name)
        self.assertIsNotNone(model, "train-files model not discoverable")
        self.assertEqual(model["source"], "trained")
        self.assertIs(model.get("incomplete"), False)
        self.assertEqual([c["epoch"] for c in model["checkpoints"]], [1, 2], f"expected 2 save points: {[c['filename'] for c in model['checkpoints']]}")
        self.assertRegex(model["checkpoints"][0]["filename"], rf"^{re.escape(name)}_1e_\d+s\.pth$")
        self.assertRegex(model["checkpoints"][1]["filename"], rf"^{re.escape(name)}_2e_\d+s\.pth$")
        self.assertTrue((model_dir / f"{name}.index").is_file(), "index missing for files training")
        self.assertTrue((model_dir / "model_info.json").is_file())

        # dataset: both materials converted to 44.1 kHz mono WAVs
        ds_wavs = sorted(dataset_dir.glob("*.wav"))
        self.assertEqual(len(ds_wavs), 2, f"dataset should contain stem+file: {[p.name for p in ds_wavs]}")
        ds_durs = []
        for p in ds_wavs:
            st = wav_stats(p)
            self.assertEqual(st["sr"], 44100, f"dataset wav not 44.1k: {p.name}")
            self.assertEqual(st["channels"], 1, f"dataset wav not mono: {p.name}")
            self.assertEqual(st["width"], 2, f"dataset wav not 16-bit: {p.name}")
            ds_durs.append(st["duration"])
        self.assertTrue(any(abs(d - 12.0) < 0.3 for d in ds_durs), f"stem material duration missing: {ds_durs}")
        self.assertTrue(any(abs(d - extra_dur) < 0.3 for d in ds_durs), f"file material duration missing: {ds_durs}")

        # previews: one per save point; default reference = longest dataset clip (the 30 s file)
        for c in model["checkpoints"]:
            self.assertIsNotNone(c.get("preview_rel"), f"{c['filename']} has no preview")
            pp = model_dir / c["preview_rel"]
            self.assertTrue(pp.is_file(), f"preview missing: {pp}")
            self.assertGreater(pp.stat().st_size, 5000)
            info = ffprobe(pp)
            self.assertEqual(info["codec"], "mp3")
            self.assertGreater(info["duration"], 8.0)
        self.assertTrue((model_dir / "reference.wav").is_file())
        state = rvc.read_state().get(name) or {}
        self.assertEqual(state.get("source"), "trained")
        self.assertIs(state.get("incomplete"), False)
        self.assertEqual((state.get("params") or {}).get("source_count"), 2)
        self.assertEqual((state.get("params") or {}).get("source_files"), 1)
        pv = state.get("preview_source") or {}
        self.assertEqual(pv.get("mode"), "longest")
        self.assertEqual(pv.get("source"), "file")
        self.assertEqual(pv.get("origin_file"), "uploads/extra_train_30s.wav")
        self.assertEqual(pv.get("label"), "extra_train_30s.wav", "file material label should be the file name")
        self.assertAlmostEqual(float(pv.get("duration") or 0.0), extra_dur, delta=0.3)

        # progress parsed from epoch lines; both materials logged; intermediates cleaned
        trace = job["_trace"]
        self.assertTrue([t for t in trace if "训练中 第" in (t.get("message") or "")], f"no epoch progress: {trace[-8:]}")
        logs = "\n".join(job["log"])
        self.assertIn("训练集准备完成：2 条", logs)
        self.assertIn("已清理训练中间产物", logs)
        self.assertFalse((model_dir / "sliced_audios").exists())
        self.assertFalse(any(p.name.startswith(("G_", "D_")) for p in model_dir.glob("*.pth")))

        # --- convert_file with the new Chinese-named model (ASCII-safe slug)
        cf = self.submit(
            "convert_file",
            {"path": str(self.ws_files["tool_12"]), "model_id": name},
            timeout=420,
            label="convert_file_new_model",
        )
        cf_res = self.assert_done(cf, "convert_file(new model)")
        self.assertRegex(cf_res["rel"], r"^tools/convert/convert_\d{8}_\d{6}_m[0-9a-f]{6}(_\d+)?\.wav$")
        self.assertEqual(cf_res["model_id"], name)
        self.assertEqual(cf_res["label"], name, "convert_file label = voice name")
        self.assertEqual(cf_res["label"], cf_res["model_label"])
        self.assertNotIn("→", cf_res["label"])
        self.assertEqual(cf_res["checkpoint_id"], model["active_checkpoint_id"])
        cf_stats = wav_stats(Path(cf_res["path"]))
        self.assertEqual(cf_stats["sr"], 44100)
        self.assertEqual(cf_stats["width"], 2)
        self.assertGreater(cf_stats["rms"], 0.002)
        self.assertAlmostEqual(cf_stats["duration"], wav_stats(self.ws_files["tool_12"])["duration"], delta=0.3)

        self.results["train_files"] = {
            "model_id": name,
            "elapsed_s": job["_elapsed"],
            "checkpoints": [c["filename"] for c in model["checkpoints"]],
            "previews": {c["filename"]: c["preview_rel"] for c in model["checkpoints"]},
            "dataset_wavs": [(p.name, round(wav_stats(p)["duration"], 2)) for p in ds_wavs],
            "preview_source": pv,
            "convert_file_rel": cf_res["rel"],
            "convert_file_s": cf["_elapsed"],
        }

    # ------------------------------------------------------------------ 11. v0.2 import_model
    def test_11_import_model(self):
        """CONTRACT_V2 §5 / §6.5: import user RVC models, arbitrary pth scan, preview via path."""
        rvc_root = WORKSPACE / "models" / "rvc"
        src_model = rvc_root / "test01"
        imp_src = WORKSPACE / "uploads" / "import_src"
        imp_src.mkdir(parents=True, exist_ok=True)
        for fn in ("test01_1e_6s.pth", "test01_2e_12s.pth", "test01.index"):
            shutil.copyfile(src_model / fn, imp_src / fn)
        # arbitrary-named inference pth (valid RVC pth, non-epoch filename) -> default name "myvoice"
        shutil.copyfile(src_model / "test01_2e_12s.pth", imp_src / "myvoice.pth")
        ref = self.ws_files["tool_12"]
        ref_dur = wav_stats(ref)["duration"]

        def staging_leftovers() -> list[str]:
            return sorted(p.name for p in rvc_root.iterdir() if p.name.startswith(".import_"))

        def snapshot_files(d: Path) -> list[tuple[str, int]]:
            return sorted((p.name, p.stat().st_size) for p in d.iterdir() if p.is_file()) if d.is_dir() else []

        # ============ A. import cloned test01 (2 pths + index + reference) under a custom name
        name1 = "导入音色A"
        job = self.submit(
            "import_model",
            {
                "paths": [str(imp_src / "test01_1e_6s.pth"), str(imp_src / "test01_2e_12s.pth")],
                "index_path": str(imp_src / "test01.index"),
                "name": name1,
                "reference_path": str(ref),
            },
            timeout=300,
            label="import_model_test01_clone",
        )
        res = self.assert_done(job, "import_model(test01 clone)")
        print(
            f"\n[job] import_model elapsed={job['_elapsed']}s model={res.get('model_id')} "
            f"cks={[c['filename'] for c in res.get('checkpoints', [])]} previews={len(res.get('previews') or [])}",
            flush=True,
        )
        self.assertEqual(res.get("model_id"), name1)
        self.assertEqual(res.get("name"), name1)
        self.assertEqual(res.get("source"), "imported")
        self.assertEqual(res.get("index_rel"), "test01.index")
        # Lead ruling A: reference_path supplied -> auto previews generated by import_model
        self.assertEqual(
            len(res.get("previews") or []), 2, f"import with reference should auto-generate previews: {res.get('previews')}"
        )
        self.assertNotIn("preview_error", res)
        cks = res.get("checkpoints") or []
        self.assertEqual(len(cks), 2)
        self.assertEqual([c["filename"] for c in cks], ["test01_1e_6s.pth", "test01_2e_12s.pth"])
        self.assertEqual([c["label"] for c in cks], ["第 1 轮 · step 6", "第 2 轮 · step 12"], "v0.1 *_e_*s.pth label rule kept")
        self.assertTrue(all(c["preview_rel"] for c in cks), f"auto previews should be attached to checkpoints: {cks}")
        imp_dir = rvc_root / name1
        self.assertTrue(imp_dir.is_dir())
        self.assertEqual(imp_dir.resolve().parent, rvc_root.resolve())
        for fn in ("test01_1e_6s.pth", "test01_2e_12s.pth", "test01.index", "reference.wav"):
            self.assertTrue((imp_dir / fn).is_file(), f"imported file missing: {fn}")
        self.assertEqual((imp_dir / "test01_2e_12s.pth").stat().st_size, (src_model / "test01_2e_12s.pth").stat().st_size)
        self.assertLessEqual(wav_stats(imp_dir / "reference.wav")["duration"], 12.2)
        auto_mp3s = sorted(p.name for p in (imp_dir / "previews").glob("*.mp3")) if (imp_dir / "previews").is_dir() else []
        self.assertEqual(auto_mp3s, ["test01_1e_6s.mp3", "test01_2e_12s.mp3"], "auto preview mp3s missing")
        self.assertEqual(staging_leftovers(), [], "no staging dirs left after import")
        # state + discovery
        state = rvc.read_state()[name1]
        self.assertEqual(state.get("source"), "imported")
        self.assertEqual(state.get("index_rel"), "test01.index")
        self.assertIs(state.get("incomplete"), False)
        self.assertEqual(state.get("active_checkpoint_id"), cks[-1]["id"])
        self.assertEqual(
            state.get("imported_from"),
            ["uploads/import_src/test01_1e_6s.pth", "uploads/import_src/test01_2e_12s.pth", "uploads/import_src/test01.index"],
        )
        model = rvc.get_model(name1)
        self.assertIsNotNone(model)
        self.assertEqual(model["source"], "imported")
        self.assertEqual(model["index_rel"], "test01.index")
        self.assertEqual(model["active_checkpoint_id"], cks[-1]["id"])
        self.assertEqual(len(model["checkpoints"]), 2)
        self.assertEqual([c["id"] for c in model["checkpoints"]], [c["id"] for c in cks], "checkpoint ids must be stable across scans")
        self.assertIn(name1, [m["id"] for m in rvc.list_models()])
        # set active works; auto previews are playable immediately
        self.assertTrue(self.api.set_active_checkpoint(name1, cks[0]["id"]))
        self.assertEqual(rvc.get_model(name1)["active_checkpoint_id"], cks[0]["id"])
        payload_auto = self.api.checkpoint_audio(name1, cks[0]["id"])
        self.assertIsNotNone(payload_auto, "auto preview should be playable right after import")
        self.assertGreater(len(payload_auto.get("b64") or ""), 1000)

        # frontend chain: preview_checkpoints {model_id, path} reuses existing previews (fast, no regen)
        snap_prev = {p.name: p.stat().st_mtime_ns for p in (imp_dir / "previews").glob("*.mp3")}
        pj = self.submit("preview_checkpoints", {"model_id": name1, "path": str(ref)}, timeout=420, label="preview_imported_path")
        pres = self.assert_done(pj, "preview_checkpoints(path)")
        self.assertEqual(len(pres.get("previews") or []), 2)
        self.assertLess(pj["_elapsed"], 15.0, f"chained preview should reuse auto previews, took {pj['_elapsed']}s")
        self.assertEqual(
            {p.name: p.stat().st_mtime_ns for p in (imp_dir / "previews").glob("*.mp3")}, snap_prev,
            "existing auto previews must not be regenerated by the chained call",
        )
        model = rvc.get_model(name1)
        for c in model["checkpoints"]:
            self.assertIsNotNone(c["preview_rel"], f"{c['filename']} missing preview")
            pp = imp_dir / c["preview_rel"]
            self.assertTrue(pp.is_file())
            self.assertEqual(ffprobe(pp)["codec"], "mp3")
            self.assertGreater(ffprobe(pp)["duration"], 8.0)
            payload = self.api.checkpoint_audio(name1, c["id"])
            self.assertIsNotNone(payload, "checkpoint_audio should work for imported model preview")
            self.assertGreater(len(payload.get("b64") or ""), 1000)

        # even with all previews present, an invalid explicit `path` must still be
        # rejected before the no-op return (V2-19 follow-up / CONTRACT_V2 §5)
        outside_after = TEST_ROOT / "outside_ref_after_previews.wav"
        outside_after.write_bytes(ref.read_bytes())
        try:
            j = self.submit("preview_checkpoints", {"model_id": name1, "path": str(outside_after)}, timeout=60, label="preview_existing_bad_path")
            self.assert_error(j, "路径无效")
            j = self.submit("preview_checkpoints", {"model_id": name1, "path": "../outside_ref_after_previews.wav"}, timeout=60, label="preview_existing_bad_path2")
            self.assert_error(j, "路径无效")
            j = self.submit("preview_checkpoints", {"model_id": name1, "stem_id": self.stems["ref_12"]}, timeout=60, label="preview_existing_bad_pair")
            self.assert_error(j, "预览参数不完整")
        finally:
            outside_after.unlink(missing_ok=True)
        # no reference params at all + previews already exist -> fast no-op done
        noop = self.submit("preview_checkpoints", {"model_id": name1}, timeout=60, label="preview_existing_noop")
        noop_res = self.assert_done(noop, "preview_checkpoints(no-op)")
        self.assertEqual(len(noop_res.get("previews") or []), 2)
        self.assertLess(noop["_elapsed"], 10.0, f"no-op preview should be fast, took {noop['_elapsed']}s")

        # usable by convert_file and by project convert (active = 1e checkpoint)
        cj = self.submit("convert_file", {"path": str(self.ws_files["tool_12"]), "model_id": name1}, timeout=420, label="convert_file_imported")
        cres = self.assert_done(cj, "convert_file(imported)")
        self.assertEqual(cres["checkpoint_id"], cks[0]["id"])
        self.assertEqual(cres["label"], name1, "convert_file label = imported model voice name")
        self.assertNotIn("→", cres["label"])
        self.assertEqual(wav_stats(Path(cres["path"]))["sr"], 44100)
        self.assertAlmostEqual(wav_stats(Path(cres["path"]))["duration"], ref_dur, delta=0.3)
        cvj = self.submit(
            "convert",
            {"project_id": self.pid, "stem_ids": [self.stems["ref_12"]], "model_id": name1, "checkpoint_id": cks[1]["id"]},
            timeout=420,
            label="convert_imported",
        )
        cvres = self.assert_done(cvj, "convert(imported)")
        conv_ids = cvres.get("converted_stem_ids") or []
        self.assertEqual(len(conv_ids), 1)
        conv_stem = store.get_stem(self.project(), conv_ids[0])
        self.assertEqual(conv_stem["model_id"], name1)
        self.assertEqual(conv_stem["checkpoint_id"], cks[1]["id"])
        self.assertTrue(store.stem_path(self.project(), conv_stem).is_file())
        self.assertEqual(conv_stem["label"], name1, "project convert label = imported model voice name")
        self.assertNotIn("→", conv_stem["label"])

        # ============ B. arbitrary pth -> default name from file stem (myvoice); preview via path
        job2 = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")]}, timeout=120, label="import_model_myvoice")
        res2 = self.assert_done(job2, "import_model(arbitrary pth)")
        self.assertEqual(res2["model_id"], "myvoice", "default name should be the pth stem")
        self.assertEqual(res2["name"], "myvoice")
        self.assertEqual(res2["previews"], [])
        self.assertEqual(len(res2["checkpoints"]), 1)
        ck2 = res2["checkpoints"][0]
        self.assertEqual(ck2["filename"], "myvoice.pth")
        self.assertEqual(ck2["label"], "myvoice", "arbitrary pth label = filename stem")
        self.assertIsNone(ck2["epoch"])
        self.assertIsNone(ck2["step"])
        self.assertIsNone(ck2["preview_rel"])
        my_dir = rvc_root / "myvoice"
        self.assertTrue((my_dir / "myvoice.pth").is_file())
        self.assertFalse((my_dir / "reference.wav").exists())
        self.assertEqual(rvc.read_state()["myvoice"]["source"], "imported")
        self.assertIsNone(rvc.get_model("myvoice")["index_rel"])
        # no reference at all -> readable "缺少预览参考音频"
        j = self.submit("preview_checkpoints", {"model_id": "myvoice"}, timeout=60, label="preview_myvoice_noref")
        self.assert_error(j, "缺少预览参考音频")
        # preview_checkpoints path must be workspace-confined and decodable audio
        outside_audio = TEST_ROOT / "outside_ref.wav"
        outside_audio.write_bytes(ref.read_bytes())
        not_audio = WORKSPACE / "uploads" / "not_audio_ref.wav"
        not_audio.write_text("not audio", "utf-8")
        try:
            j = self.submit("preview_checkpoints", {"model_id": "myvoice", "path": str(outside_audio)}, timeout=60, label="preview_bad_path")
            self.assert_error(j, "路径无效")
            j = self.submit("preview_checkpoints", {"model_id": "myvoice", "path": "../outside_ref.wav"}, timeout=60, label="preview_bad_path2")
            self.assert_error(j, "路径无效")
            j = self.submit("preview_checkpoints", {"model_id": "myvoice", "path": str(WORKSPACE / "uploads" / "missing_ref.wav")}, timeout=60, label="preview_missing_path")
            self.assert_error(j, "路径无效")
            j = self.submit("preview_checkpoints", {"model_id": "myvoice", "path": str(not_audio)}, timeout=60, label="preview_not_audio")
            self.assert_error(j, "不是可读取的音频")
        finally:
            outside_audio.unlink(missing_ok=True)
            not_audio.unlink(missing_ok=True)
        self.assertFalse((my_dir / "reference.wav").exists(), "rejected preview refs must not cache reference.wav")
        # good path via preview_checkpoints -> preview + cached reference.wav
        pj2 = self.submit("preview_checkpoints", {"model_id": "myvoice", "path": str(ref)}, timeout=420, label="preview_myvoice_path")
        pres2 = self.assert_done(pj2, "preview_checkpoints(myvoice, path)")
        self.assertEqual(len(pres2.get("previews") or []), 1)
        self.assertTrue((my_dir / "reference.wav").is_file(), "path reference should be cached as reference.wav")
        self.assertLessEqual(wav_stats(my_dir / "reference.wav")["duration"], 12.2)
        m2 = rvc.get_model("myvoice")
        self.assertIsNotNone(m2["checkpoints"][0]["preview_rel"])
        self.assertTrue((my_dir / m2["checkpoints"][0]["preview_rel"]).is_file())
        # path takes priority over project/stem when both are passed
        resolved_ref, ref_kind = rvc.resolve_preview_reference(
            m2, {"path": str(ref), "project_id": self.pid, "stem_id": self.stems["ref_12"]}
        )
        self.assertEqual(ref_kind, "path")
        self.assertEqual(Path(resolved_ref).resolve(), ref.resolve())
        # arbitrary pth usable by convert_file
        cj2 = self.submit("convert_file", {"path": str(ref), "model_id": "myvoice"}, timeout=420, label="convert_file_myvoice")
        cres2 = self.assert_done(cj2, "convert_file(myvoice)")
        self.assertEqual(cres2["model_id"], "myvoice")
        self.assertRegex(cres2["rel"], r"^tools/convert/convert_\d{8}_\d{6}_myvoice(_\d+)?\.wav$")
        self.assertEqual(wav_stats(Path(cres2["path"]))["sr"], 44100)
        self.assertGreater(wav_stats(Path(cres2["path"]))["rms"], 0.002)

        # ============ C. opt-in auto_preview=true (default is lightweight / false)
        job3 = self.submit(
            "import_model",
            {"paths": [str(imp_src / "myvoice.pth")], "name": "自动试听导入", "reference_path": str(ref), "auto_preview": True},
            timeout=420,
            label="import_model_auto_preview",
        )
        res3 = self.assert_done(job3, "import_model(auto_preview=true)")
        self.assertEqual(res3["model_id"], "自动试听导入")
        self.assertEqual(len(res3.get("previews") or []), 1, "auto_preview=true should generate previews")
        auto_dir = rvc_root / "自动试听导入"
        self.assertTrue((auto_dir / "reference.wav").is_file())
        self.assertIsNotNone(rvc.get_model("自动试听导入")["checkpoints"][0]["preview_rel"])
        self.assertTrue((auto_dir / rvc.get_model("自动试听导入")["checkpoints"][0]["preview_rel"]).is_file())

        # ============ C2. explicit auto_preview=false with reference -> lightweight import;
        # reference.wav is still saved and preview_checkpoints falls back to it.
        job_c2 = self.submit(
            "import_model",
            {"paths": [str(imp_src / "myvoice.pth")], "name": "手动试听导入", "reference_path": str(ref), "auto_preview": False},
            timeout=120,
            label="import_model_auto_off",
        )
        res_c2 = self.assert_done(job_c2, "import_model(auto_preview=false)")
        self.assertEqual(res_c2["previews"], [], "auto_preview=false must skip inference")
        c2_dir = rvc_root / "手动试听导入"
        self.assertTrue((c2_dir / "reference.wav").is_file(), "reference.wav should still be saved")
        self.assertIsNone(rvc.get_model("手动试听导入")["checkpoints"][0]["preview_rel"])
        self.assertFalse((c2_dir / "previews").is_dir() and any((c2_dir / "previews").glob("*.mp3")), "auto_preview=false wrote preview mp3s")
        pj_c2 = self.submit("preview_checkpoints", {"model_id": "手动试听导入"}, timeout=420, label="preview_manual_after_off")
        pres_c2 = self.assert_done(pj_c2, "preview_checkpoints(reference.wav fallback)")
        self.assertEqual(len(pres_c2.get("previews") or []), 1, "preview should use the copied reference.wav")
        self.assertIsNotNone(rvc.get_model("手动试听导入")["checkpoints"][0]["preview_rel"])
        self.assertTrue(self.api.delete_model("手动试听导入"))

        # ============ D. duplicate pth names -> "_2" suffix; no reference -> no previews
        d1 = WORKSPACE / "uploads" / "import_dup1"
        d2 = WORKSPACE / "uploads" / "import_dup2"
        d1.mkdir(parents=True, exist_ok=True)
        d2.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_model / "test01_2e_12s.pth", d1 / "dup.pth")
        shutil.copyfile(src_model / "test01_1e_6s.pth", d2 / "dup.pth")
        job4 = self.submit(
            "import_model",
            {"paths": [str(d1 / "dup.pth"), str(d2 / "dup.pth")], "name": "重名导入"},
            timeout=120,
            label="import_model_dup_names",
        )
        res4 = self.assert_done(job4, "import_model(duplicate names)")
        self.assertEqual([c["filename"] for c in res4["checkpoints"]], ["dup.pth", "dup_2.pth"])
        self.assertEqual([c["label"] for c in res4["checkpoints"]], ["dup", "dup_2"])
        self.assertEqual(res4["previews"], [])
        dup_dir = rvc_root / "重名导入"
        self.assertTrue((dup_dir / "dup.pth").is_file() and (dup_dir / "dup_2.pth").is_file())
        self.assertFalse((dup_dir / "reference.wav").exists())

        # ============ E. errors: same name / bad pth / G_/D_ / outside / bad index/ref / empty / >10 / names
        snap = snapshot_files(imp_dir)
        j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "name": name1}, timeout=60, label="import_same_name")
        self.assert_error(j, "模型已存在")
        self.assertEqual(snapshot_files(imp_dir), snap, "failed same-name import must not touch the existing model")
        self.assertIn(name1, [m["id"] for m in rvc.list_models()])
        j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")]}, timeout=60, label="import_default_name_conflict")
        self.assert_error(j, "模型已存在")
        # G_/D_ resume files rejected explicitly (never copied silently)
        g_src = imp_src / "G_2333333.pth"
        shutil.copyfile(src_model / "test01_2e_12s.pth", g_src)
        try:
            j = self.submit("import_model", {"paths": [str(g_src)]}, timeout=60, label="import_G_resume")
            self.assert_error(j, "训练断点", "不是推理模型")
            self.assertFalse((rvc_root / "G_2333333").exists())
        finally:
            g_src.unlink(missing_ok=True)
        # bad pth: truncated (6 MB, not a zip), tiny file, non-.pth
        trunc = imp_src / "broken_2e_12s.pth"
        with open(src_model / "test01_2e_12s.pth", "rb") as fh, open(trunc, "wb") as out:
            out.write(fh.read(6 * 1024 * 1024))
        tiny = imp_src / "tiny.pth"
        tiny.write_bytes(b"P" * 4096)
        nonpth = imp_src / "model.bin"
        nonpth.write_bytes(b"not a model")
        try:
            j = self.submit("import_model", {"paths": [str(trunc)]}, timeout=60, label="import_truncated")
            self.assert_error(j, "不是有效的 RVC 模型文件")
            j = self.submit("import_model", {"paths": [str(tiny)]}, timeout=60, label="import_tiny")
            self.assert_error(j, "不是有效的 RVC 模型文件")
            j = self.submit("import_model", {"paths": [str(nonpth)]}, timeout=60, label="import_nonpth")
            self.assert_error(j, ".pth 格式")
            for nm in ("broken_2e_12s", "tiny", "model"):
                self.assertFalse((rvc_root / nm).exists(), f"bad pth import left a model dir: {nm}")
        finally:
            trunc.unlink(missing_ok=True)
            tiny.unlink(missing_ok=True)
            nonpth.unlink(missing_ok=True)
        # workspace confinement for pth / index / reference
        out_pth = TEST_ROOT / "outside_model.pth"
        shutil.copyfile(src_model / "test01_2e_12s.pth", out_pth)
        out_idx = TEST_ROOT / "outside.index"
        shutil.copyfile(src_model / "test01.index", out_idx)
        out_ref = TEST_ROOT / "outside_ref2.wav"
        out_ref.write_bytes(ref.read_bytes())
        bad_idx = imp_src / "fake.txt"
        bad_idx.write_text("not an index", "utf-8")
        not_audio2 = WORKSPACE / "uploads" / "not_audio_ref2.wav"
        not_audio2.write_text("not audio", "utf-8")
        expected_bad = ["越界导入", "越界索引", "坏索引", "越界参考", "坏参考"]
        try:
            j = self.submit("import_model", {"paths": [str(out_pth)], "name": "越界导入"}, timeout=60, label="import_outside_pth")
            self.assert_error(j, "路径无效")
            j = self.submit("import_model", {"paths": ["../outside_model.pth"], "name": "越界导入"}, timeout=60, label="import_traversal")
            self.assert_error(j, "路径无效")
            j = self.submit("import_model", {"paths": [str(imp_src / "missing.pth")], "name": "越界导入"}, timeout=60, label="import_missing_pth")
            self.assert_error(j, "路径无效")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "index_path": str(out_idx), "name": "越界索引"}, timeout=60, label="import_outside_index")
            self.assert_error(j, "路径无效")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "index_path": str(bad_idx), "name": "坏索引"}, timeout=60, label="import_bad_index")
            self.assert_error(j, ".index 格式")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "reference_path": str(out_ref), "name": "越界参考"}, timeout=60, label="import_outside_ref")
            self.assert_error(j, "路径无效")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "reference_path": str(not_audio2), "name": "坏参考"}, timeout=60, label="import_bad_ref")
            self.assert_error(j, "不是可读取的音频")
            j = self.submit("import_model", {"paths": []}, timeout=60, label="import_empty")
            self.assert_error(j, "至少 1 个")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")] * 11}, timeout=60, label="import_too_many")
            self.assert_error(j, "最多导入 10 个")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "name": "G_导入"}, timeout=60, label="import_name_G")
            self.assert_error(j, "G_/D_")
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "name": "CON"}, timeout=60, label="import_name_reserved")
            self.assert_error(j, "保留名")
        finally:
            out_pth.unlink(missing_ok=True)
            out_idx.unlink(missing_ok=True)
            out_ref.unlink(missing_ok=True)
            bad_idx.unlink(missing_ok=True)
            not_audio2.unlink(missing_ok=True)
        for bad_name in expected_bad + ["G_导入", "CON"]:
            self.assertFalse((rvc_root / bad_name).exists(), f"failed import left a model dir: {bad_name}")
            self.assertNotIn(bad_name, rvc.read_state(), f"failed import wrote state for: {bad_name}")
        # unsafe custom names are rejected (never rewritten into something that could
        # be mistaken for an escaped path) — including "../evil", "..", "a/b", "G_evil", "D_evil"
        for bad_name in ("../evil", "..", "a/b", "qa/escape", "G_evil", "D_evil", "evil.pth", "x" * 80):
            j = self.submit("import_model", {"paths": [str(imp_src / "myvoice.pth")], "name": bad_name}, timeout=60, label="import_bad_name")
            err = self.assert_error(j)
            self.assertTrue(err.strip(), f"bad name {bad_name!r} must fail readably")
        for leaked in (WORKSPACE / "evil", TEST_ROOT / "evil", WORKSPACE / "qa", rvc_root / "evil"):
            self.assertFalse(leaked.exists(), f"unsafe name created {leaked}")
        self.assertEqual(staging_leftovers(), [], "no staging dirs left after rejected names")

        # ============ F. V2-20 legacy state migration + case-insensitive resume exclusion
        # A pre-v0.2 state entry (no "source", incomplete) is a trained model and must
        # stay retrainable with the same name; a bare dir without state is "imported".
        legacy_name = "旧版未完成模型"
        legacy_dir = rvc_root / legacy_name
        legacy_dir.mkdir(parents=True, exist_ok=True)
        legacy_pth = f"{legacy_name}_5e_70s.pth"
        shutil.copyfile(src_model / "test01_2e_12s.pth", legacy_dir / legacy_pth)
        rvc.patch_state(
            legacy_name,
            {"name": legacy_name, "incomplete": True, "active_checkpoint_id": rvc.checkpoint_id_for(legacy_name, legacy_pth)},
        )
        self.assertNotIn("source", rvc.read_state()[legacy_name], "fixture: legacy entry has no source")
        lm = rvc.get_model(legacy_name)
        self.assertIsNotNone(lm)
        self.assertEqual(lm["source"], "trained", "V2-20: legacy incomplete entry without source => trained")
        self.assertIs(lm["incomplete"], True)
        # a preview/active-only legacy entry (bare model like test01) stays "imported"
        self.assertEqual(rvc.state_source({"checkpoints": {"x.pth": {"preview_rel": "previews/x.mp3"}}}), "imported")
        self.assertEqual(rvc.state_source({"active_checkpoint_id": "c_x"}), "imported")
        self.assertEqual(rvc.state_source({"incomplete": True}), "trained")
        self.assertEqual(rvc.state_source({"params": {"epochs": 60}}), "trained")
        self.assertEqual(rvc.state_source({}), "imported")
        self.assertEqual(rvc.state_source(None), "imported")
        self.assertEqual(rvc.state_source({"source": "imported", "incomplete": True}), "imported")
        # same-name retrain of the legacy incomplete model is allowed (old incomplete model replaced)
        model_dir_res, _dataset_res = training._check_new_model(legacy_name, None)
        self.assertEqual(model_dir_res, legacy_dir)
        self.assertFalse(legacy_dir.exists(), "V2-20: legacy incomplete model should be cleaned for a same-name retrain")
        self.assertTrue((rvc_root / name1).is_dir(), "unrelated imported model must not be touched by retrain cleanup")
        self.assertNotIn(legacy_name, rvc.read_state())
        # bare model dir without state => imported; arbitrary pth label = stem
        bare_name = "裸目录模型"
        bare_dir = rvc_root / bare_name
        bare_dir.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copyfile(src_model / "test01_2e_12s.pth", bare_dir / "bare_voice.pth")
            bm = rvc.get_model(bare_name)
            self.assertIsNotNone(bm)
            self.assertEqual(bm["source"], "imported", "bare model dir without state => imported")
            self.assertEqual(bm["checkpoints"][0]["label"], "bare_voice")
        finally:
            shutil.rmtree(bare_dir, ignore_errors=True)
        # g_/d_ case variants are training-resume files: never listed as checkpoints, not importable
        case_dir = rvc_root / "大小写断点"
        case_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_model / "test01_2e_12s.pth", case_dir / "g_resume.pth")
        shutil.copyfile(src_model / "test01_1e_6s.pth", case_dir / "D_resume.pth")
        shutil.copyfile(src_model / "test01_2e_12s.pth", case_dir / "voice.pth")
        g_lower = imp_src / "g_resume.pth"
        shutil.copyfile(src_model / "test01_2e_12s.pth", g_lower)
        try:
            case_ck = rvc.scan_checkpoints("大小写断点", case_dir, {})
            self.assertEqual([c["filename"] for c in case_ck], ["voice.pth"], "g_/D_ case variants must not be listed")
            j = self.submit("import_model", {"paths": [str(g_lower)], "name": "小写断点导入"}, timeout=60, label="import_g_lower")
            self.assert_error(j, "训练断点")
            self.assertFalse((rvc_root / "小写断点导入").exists())
        finally:
            g_lower.unlink(missing_ok=True)
            shutil.rmtree(case_dir, ignore_errors=True)

        self.assertEqual(staging_leftovers(), [], "no staging dirs left after all imports")

        self.results["import_model"] = {
            "from_test01": {
                "model_id": name1,
                "checkpoints": [c["filename"] for c in cks],
                "previews": [c["preview_rel"] for c in rvc.get_model(name1)["checkpoints"]],
                "convert_file_rel": cres["rel"],
                "project_convert_stem_rel": conv_stem["rel"],
            },
            "arbitrary_pth": {"model_id": "myvoice", "label": ck2["label"], "convert_file_rel": cres2["rel"]},
            "auto_preview": {"model_id": res3["model_id"], "previews": res3["previews"]},
            "dup_names": [c["filename"] for c in res4["checkpoints"]],
            "unsafe_names_rejected": True,
            "legacy_state_migration": {"legacy_source": "trained", "bare_dir_source": "imported"},
            "elapsed_s": job["_elapsed"],
        }

    # ------------------------------------------------------------------ 12. v0.2.1 de-electric + voice naming
    def test_12_de_electric_and_voice_naming(self):
        """CONTRACT_V2 §6.7: converted label = voice name; optional S/SH de-electric repair."""
        import numpy as np

        src = self.ws_files["de_12"]
        src_dur = wav_stats(src)["duration"]
        de_mod = rvc.de_electric
        orig_apply = de_mod.apply_de_electric
        calls: list[str] = []

        def spy(source, target, **kw):
            calls.append(Path(source).name)
            return orig_apply(source, target, **kw)

        def boom(source, target, **kw):
            calls.append("BOOM:" + Path(source).name)
            raise RuntimeError("模拟去电音异常")

        def read_mono(p: Path):
            with wave.open(str(p), "rb") as w:
                sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
                raw = w.readframes(n)
            y = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
            if ch > 1:
                y = y.reshape(-1, ch).mean(axis=1)
            return y, sr

        def diff_rms(a, b) -> float:
            n = min(len(a), len(b))
            d = a[:n] - b[:n]
            return float(np.sqrt(np.mean(d * d))) if len(d) else 0.0

        # bool flag parsing (API default false; strings accepted)
        self.assertIs(rvc._as_bool_flag(None), False)
        self.assertIs(rvc._as_bool_flag(False), False)
        self.assertIs(rvc._as_bool_flag("false"), False)
        self.assertIs(rvc._as_bool_flag("0"), False)
        self.assertIs(rvc._as_bool_flag("off"), False)
        self.assertIs(rvc._as_bool_flag(True), True)
        self.assertIs(rvc._as_bool_flag("true"), True)
        self.assertIs(rvc._as_bool_flag("1"), True)

        tmp = TEST_ROOT / "de_test"
        tmp.mkdir(parents=True, exist_ok=True)

        # ============ A. convert_file default (de_electric omitted) = plain conversion
        de_mod.apply_de_electric = spy
        try:
            j0 = self.submit("convert_file", {"path": str(src), "model_id": "test01"}, timeout=420, label="convert_file_de_default")
            r0 = self.assert_done(j0, "convert_file(default)")
            self.assertIs(r0.get("de_electric"), False, "de_electric must default to False")
            self.assertNotIn("de_electric_segments", r0)
            self.assertNotIn("de_electric_error", r0)
            self.assertEqual(calls, [], "de_electric=false/default must not run the post-process")
            self.assertEqual(r0["label"], "test01")
            self.assertNotIn("→", r0["label"])
            out0 = Path(r0["path"])
            st0 = wav_stats(out0)
            self.assertEqual(st0["sr"], 44100)
            self.assertEqual(st0["channels"], 1)
            self.assertEqual(st0["width"], 2)
            self.assertAlmostEqual(st0["duration"], src_dur, delta=0.25)
            self.assertGreater(st0["rms"], 0.002)
            raw0 = tmp / "cf_default.wav"
            shutil.copyfile(out0, raw0)

            # ============ B. convert_file de_electric=true -> S/SH transplant applied
            calls.clear()
            j1 = self.submit(
                "convert_file", {"path": str(src), "model_id": "test01", "de_electric": True}, timeout=420, label="convert_file_de_true"
            )
            r1 = self.assert_done(j1, "convert_file(de_electric=true)")
            self.assertEqual(len(calls), 1, f"de_electric=true should run the post-process once: {calls}")
            self.assertIs(r1.get("de_electric"), True)
            self.assertGreaterEqual(int(r1.get("de_electric_segments") or 0), 1, f"expected long S/SH segments in fixture: {r1}")
            self.assertNotIn("de_electric_error", r1)
            self.assertEqual(r1["label"], "test01")
            out1 = Path(r1["path"])
            st1 = wav_stats(out1)
            self.assertEqual(st1["sr"], 44100)
            self.assertEqual(st1["channels"], 1)
            self.assertEqual(st1["width"], 2)
            self.assertAlmostEqual(st1["duration"], st0["duration"], delta=0.05, msg="de_electric must preserve duration")
            self.assertLessEqual(abs(st1["duration"] - src_dur), 0.25)
            self.assertGreater(st1["rms"], 0.002)
            y0, _ = read_mono(out0)
            y1, _ = read_mono(out1)
            self.assertEqual(len(y0), len(y1), "sample count must be unchanged")
            self.assertGreater(float(np.abs(y0 - y1).max()), 1e-3, "de_electric output should differ from plain output")
            self.assertGreater(diff_rms(y0, y1), 1e-5)
            logs1 = "\n".join(j1.get("log") or [])
            self.assertIn("去电音", logs1)
            self.assertIn("S/SH", logs1)
            self.assertTrue(
                "已应用 S/SH 修复" in logs1 or "未检测到长 S/SH" in logs1, f"missing de-electric log: {logs1[-600:]}"
            )
            fixed1 = tmp / "cf_fixed.wav"
            shutil.copyfile(out1, fixed1)

            # ============ C. failure fallback (convert_file): post-process raises -> conversion kept
            calls.clear()
            de_mod.apply_de_electric = boom
            jc = self.submit(
                "convert_file", {"path": str(src), "model_id": "test01", "de_electric": True}, timeout=420, label="convert_file_de_fail"
            )
            rc = self.assert_done(jc, "convert_file(de_electric failure fallback)")
            self.assertIs(rc.get("de_electric"), False)
            self.assertEqual(rc.get("de_electric_segments"), 0)
            self.assertIn("模拟去电音异常", str(rc.get("de_electric_error") or ""))
            self.assertEqual(rc["label"], "test01")
            outc = Path(rc["path"])
            stc = wav_stats(outc)
            self.assertTrue(outc.is_file())
            self.assertGreater(stc["rms"], 0.002)
            self.assertAlmostEqual(stc["duration"], st0["duration"], delta=0.05)
            logsc = "\n".join(jc.get("log") or [])
            self.assertIn("警告：去电音失败", logsc)
            self.assertIn("已保留原转换结果", logsc)
            self.assertEqual(len(calls), 1, "failure fallback should still have attempted the post-process once")
            de_mod.apply_de_electric = spy
        finally:
            de_mod.apply_de_electric = orig_apply

        # ============ D. project convert de_electric=true on the sibilant stem
        calls.clear()
        de_mod.apply_de_electric = spy
        try:
            jp1 = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01", "de_electric": True},
                timeout=420,
                label="convert_project_de_true",
            )
            rp1 = self.assert_done(jp1, "project convert(de_electric=true)")
            self.assertEqual(len(calls), 1, f"de_electric=true should run the post-process once per stem: {calls}")
            self.assertIs(rp1.get("de_electric"), True)
            self.assertGreaterEqual(int(rp1.get("de_electric_segments") or 0), 1, f"expected segments: {rp1}")
            self.assertNotIn("de_electric_error", rp1)
            ids1 = rp1.get("converted_stem_ids") or []
            self.assertEqual(len(ids1), 1)
            stem1 = store.get_stem(self.project(), ids1[0])
            # v0.2.1 naming in project convert: voice name only; relation kept via source_stem_id
            self.assertEqual(stem1["label"], "test01", f"converted label must be the voice name: {stem1['label']!r}")
            self.assertNotIn("→", stem1["label"])
            self.assertNotIn("人声", stem1["label"])
            self.assertEqual(stem1["label"], stem1["model_label"])
            self.assertEqual(stem1["source_stem_id"], self.stems["de_12"])
            self.assertEqual(stem1["model_id"], "test01")
            self.assertEqual(stem1["model_label"], "test01")
            self.assertTrue(stem1.get("checkpoint_id"))
            p1 = store.stem_path(self.project(), stem1)
            self.assertTrue(p1.is_file())
            sp1 = wav_stats(p1)
            self.assertEqual(sp1["sr"], 44100)
            self.assertEqual(sp1["channels"], 1)
            self.assertAlmostEqual(sp1["duration"], src_dur, delta=0.25)
            self.assertGreater(sp1["rms"], 0.002)
            logs_p1 = "\n".join(jp1.get("log") or [])
            self.assertIn("去电音", logs_p1)
            self.assertIn("S/SH", logs_p1)
            proj_fixed = tmp / "proj_fixed.wav"
            shutil.copyfile(p1, proj_fixed)

            # ============ E. project convert default (de_electric omitted) -> plain output, same voice label
            calls.clear()
            jp0 = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01"},
                timeout=420,
                label="convert_project_de_default",
            )
            rp0 = self.assert_done(jp0, "project convert(default)")
            self.assertEqual(calls, [], "default project convert must not run de_electric")
            self.assertIs(rp0.get("de_electric"), False)
            self.assertNotIn("de_electric_segments", rp0)
            self.assertNotIn("de_electric_error", rp0)
            ids0 = rp0.get("converted_stem_ids") or []
            self.assertEqual(len(ids0), 1)
            stem0 = store.get_stem(self.project(), ids0[0])
            self.assertEqual(stem0["label"], "test01")
            self.assertEqual(stem0["label"], stem0["model_label"])
            self.assertEqual(stem0["source_stem_id"], self.stems["de_12"])
            p0 = store.stem_path(self.project(), stem0)
            sp0 = wav_stats(p0)
            self.assertEqual(sp0["sr"], 44100)
            self.assertAlmostEqual(sp0["duration"], sp1["duration"], delta=0.05, msg="de_electric must preserve duration")
            yp0, _ = read_mono(p0)
            yp1, _ = read_mono(proj_fixed)
            self.assertEqual(len(yp0), len(yp1), "sample count must be unchanged")
            self.assertGreater(float(np.abs(yp0 - yp1).max()), 1e-3, "repaired project stem should differ from plain conversion")
            self.assertGreater(diff_rms(yp0, yp1), 1e-5)
            # replacement rule: same source + model keeps only one converted stem
            conv_for_de = [
                s
                for s in self.project()["stems"]
                if s.get("kind") == "converted" and s.get("source_stem_id") == self.stems["de_12"] and s.get("model_id") == "test01"
            ]
            self.assertEqual(len(conv_for_de), 1, "same source+model conversion should replace the previous converted stem")

            # ============ F. project convert failure fallback (multi-stem style error aggregation)
            calls.clear()
            de_mod.apply_de_electric = boom
            jpf = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01", "de_electric": True},
                timeout=420,
                label="convert_project_de_fail",
            )
            rpf = self.assert_done(jpf, "project convert(de_electric failure fallback)")
            self.assertIs(rpf.get("de_electric"), False)
            self.assertEqual(rpf.get("de_electric_segments"), 0)
            err = str(rpf.get("de_electric_error") or "")
            self.assertIn("模拟去电音异常", err)
            self.assertIn("人声（S/SH 测试）", err, "error should name the failed source stem")
            idsf = rpf.get("converted_stem_ids") or []
            self.assertEqual(len(idsf), 1)
            stemf = store.get_stem(self.project(), idsf[0])
            self.assertEqual(stemf["label"], "test01")
            pf = store.stem_path(self.project(), stemf)
            self.assertTrue(pf.is_file())
            stf = wav_stats(pf)
            self.assertGreater(stf["rms"], 0.002)
            self.assertAlmostEqual(stf["duration"], src_dur, delta=0.25)
            logsf = "\n".join(jpf.get("log") or [])
            self.assertIn("警告：去电音失败", logsf)
            self.assertIn("已保留原转换结果", logsf)
            self.assertEqual(len(calls), 1, "failure fallback should still have attempted the post-process once")
        finally:
            de_mod.apply_de_electric = orig_apply

        # ============ G. helper-level edge cases (coordinator direct, no MCP)
        r_missing_t = de_mod.apply_de_electric(src, tmp / "no_such_target.wav")
        self.assertIs(r_missing_t["ok"], False)
        self.assertIn("转换结果文件不存在", r_missing_t["error"])
        r_missing_s = de_mod.apply_de_electric(tmp / "no_such_source.wav", raw0)
        self.assertIs(r_missing_s["ok"], False)
        self.assertIn("源音频不存在", r_missing_s["error"])

        quiet = WORKSPACE / "uploads" / "quiet_de_2s.wav"
        with wave.open(str(quiet), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * (2 * 44100))
        old_env = os.environ.get("MUSIC_COVER_DE_ELECTRIC_PYTHON")
        try:
            noseg_target = tmp / "noseg_target.wav"
            shutil.copyfile(raw0, noseg_target)
            before = noseg_target.read_bytes()
            # no long S/SH in the reference -> ok, 0 segments, target bit-identical
            r_ns = de_mod.apply_de_electric(quiet, noseg_target)
            self.assertIs(r_ns["ok"], True)
            self.assertEqual(r_ns["segments"], 0)
            self.assertIs(r_ns.get("changed"), False)
            self.assertEqual(noseg_target.read_bytes(), before, "0 segments must leave the converted WAV bit-identical")
            # broken helper interpreter (env override) -> readable failure, target untouched
            os.environ["MUSIC_COVER_DE_ELECTRIC_PYTHON"] = "/bin/false"
            r_badpy = de_mod.apply_de_electric(src, noseg_target)
            self.assertIs(r_badpy["ok"], False)
            self.assertIn("去电音失败", r_badpy["error"])
            self.assertEqual(noseg_target.read_bytes(), before, "failed post-process must not touch the target")
            if old_env is None:
                os.environ.pop("MUSIC_COVER_DE_ELECTRIC_PYTHON", None)
            else:
                os.environ["MUSIC_COVER_DE_ELECTRIC_PYTHON"] = old_env
            # non-audio target -> readable failure, file untouched
            bad_target = tmp / "bad_target.wav"
            bad_target.write_bytes(b"not audio")
            r_bad = de_mod.apply_de_electric(src, bad_target)
            self.assertIs(r_bad["ok"], False)
            self.assertTrue(r_bad["error"].startswith("去电音失败"), f"unexpected error: {r_bad}")
            self.assertEqual(bad_target.read_bytes(), b"not audio", "failed post-process must not touch the target")
        finally:
            if old_env is None:
                os.environ.pop("MUSIC_COVER_DE_ELECTRIC_PYTHON", None)
            else:
                os.environ["MUSIC_COVER_DE_ELECTRIC_PYTHON"] = old_env
            quiet.unlink(missing_ok=True)

        self.results["de_electric"] = {
            "fixture": {"src": src.name, "duration": src_dur, "segments_detected": r1.get("de_electric_segments")},
            "convert_file_default": {"label": r0["label"], "de_electric": r0.get("de_electric"), "rel": r0["rel"]},
            "convert_file_true": {
                "label": r1["label"],
                "de_electric": r1.get("de_electric"),
                "segments": r1.get("de_electric_segments"),
                "rel": r1["rel"],
            },
            "convert_file_fail": {"de_electric": rc.get("de_electric"), "error": rc.get("de_electric_error"), "rel": rc["rel"]},
            "project_true": {
                "label": stem1["label"],
                "model_label": stem1["model_label"],
                "source_stem_id": stem1["source_stem_id"],
                "de_electric": rp1.get("de_electric"),
                "segments": rp1.get("de_electric_segments"),
                "rel": stem1["rel"],
            },
            "project_default": {"label": stem0["label"], "de_electric": rp0.get("de_electric"), "rel": stem0["rel"]},
            "project_fail": {"de_electric": rpf.get("de_electric"), "error": rpf.get("de_electric_error"), "rel": stemf["rel"]},
            "diff": {
                "convert_file_maxdiff": float(np.abs(y0 - y1).max()),
                "convert_file_rmsdiff": diff_rms(y0, y1),
                "project_maxdiff": float(np.abs(yp0 - yp1).max()),
                "project_rmsdiff": diff_rms(yp0, yp1),
            },
        }

    # ------------------------------------------------------------------ 13. v0.2.3 de_muffle
    def test_13_de_muffle(self):
        """v0.2.3 CONTRACT_V2 §9.4: optional "clear voice" (de-muffle / presence) EQ chain."""
        import numpy as np
        from backend import de_muffle as dm_mod
        from backend import dsp_eq

        src = self.ws_files["de_12"]
        src_dur = wav_stats(src)["duration"]
        SR = 44100
        orig_muffle = dm_mod.apply_de_muffle
        orig_el = rvc.de_electric.apply_de_electric
        calls: list[str] = []
        order: list[str] = []

        def spy_muffle(target, **kw):
            calls.append(Path(target).name)
            order.append("muffle")
            return orig_muffle(target, **kw)

        def boom_muffle(target, **kw):
            calls.append("BOOM:" + Path(target).name)
            order.append("muffle")
            raise RuntimeError("模拟去闷异常")

        def spy_el(source, target, **kw):
            order.append("electric")
            return orig_el(source, target, **kw)

        def boom_el(source, target, **kw):
            order.append("electric")
            raise RuntimeError("模拟去电音异常")

        def read_mono16(path):
            with wave.open(str(path), "rb") as w:
                sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
                raw = w.readframes(n)
            y = np.frombuffer(raw, dtype="<i2").astype("float64") / 32768.0
            if ch > 1:
                y = y.reshape(-1, ch).mean(axis=1)
            return y, sr, ch, n

        def write_pcm16(path, samples, sr=SR):
            arr = np.asarray(samples, dtype="float64")
            if arr.ndim == 1:
                arr = arr[:, None]
            pcm = np.clip(np.rint(arr * 32768.0), -32768.0, 32767.0).astype("<i2")
            with wave.open(str(path), "wb") as w:
                w.setnchannels(arr.shape[1])
                w.setsampwidth(2)
                w.setframerate(int(sr))
                w.writeframes(pcm.tobytes())

        def corr(a, b) -> float:
            n = min(len(a), len(b))
            if not n:
                return 0.0
            a = a[:n]
            b = b[:n]
            return float(np.corrcoef(a, b)[0, 1])

        def diff_stats(a, b):
            n = min(len(a), len(b))
            if not n:
                return 0.0, 0.0
            d = a[:n] - b[:n]
            return float(np.abs(d).max()), float(np.sqrt(np.mean(d * d)))

        def band_db(y, lo, hi, sr=SR) -> float:
            spec = np.abs(np.fft.rfft(y)) ** 2
            freqs = np.fft.rfftfreq(len(y), 1.0 / sr)
            m = (freqs >= lo) & (freqs < hi)
            return 10.0 * np.log10(float(spec[m].sum()) + 1e-12)

        def eq_ref(y):
            """Independent reference: shared dsp_eq chain on raw samples, quantised to PCM16."""
            z = dsp_eq.apply_de_muffle(np.asarray(y, dtype="float64"), SR)
            return np.clip(np.rint(z * 32768.0), -32768.0, 32767.0).astype("<i2").astype("float64") / 32768.0

        def band_deltas(after, before):
            return {
                "low_20_70": round(band_db(after, 20, 70) - band_db(before, 20, 70), 2),
                "lowmid_180_330": round(band_db(after, 180, 330) - band_db(before, 180, 330), 2),
                "presence_3000_4500": round(band_db(after, 3000, 4500) - band_db(before, 3000, 4500), 2),
                "air_6000_16000": round(band_db(after, 6000, 16000) - band_db(before, 6000, 16000), 2),
            }

        tmp = TEST_ROOT / "muffle_test"
        tmp.mkdir(parents=True, exist_ok=True)
        results: dict = {}
        try:
            # ---------- 0. flag parsing + deterministic chain spec
            self.assertIs(rvc._as_bool_flag(None), False)
            self.assertIs(rvc._as_bool_flag(False), False)
            self.assertIs(rvc._as_bool_flag("false"), False)
            self.assertIs(rvc._as_bool_flag("0"), False)
            self.assertIs(rvc._as_bool_flag(True), True)
            self.assertIs(rvc._as_bool_flag("true"), True)
            chain = dm_mod.muffle_chain()
            self.assertEqual([c["type"] for c in chain], ["highpass", "peaking", "peaking", "highshelf"])
            self.assertEqual([c["freq_hz"] for c in chain], [70.0, 250.0, 3500.0, 9000.0])
            self.assertEqual([c.get("gain_db") for c in chain], [None, -2.5, 3.0, 2.5])
            self.assertEqual([c.get("q") for c in chain], [0.7071, 1.0, 0.9, None])
            self.assertEqual(chain[3].get("s"), 1.0)
            self.assertEqual(chain[0].get("label"), "高通透")
            self.assertEqual(chain[3].get("label"), "空气感")
            # chain is sourced from the shared dsp_eq preset (single source of truth)
            self.assertEqual(len(dsp_eq.DE_MUFFLE_SPECS), 4)
            self.assertEqual(tuple(chain), tuple(dm_mod.muffle_chain()))

            # ---------- 1. analytic frequency response (shared chain_response, §9.4)
            probe = [30.0, 60.0, 70.0, 250.0, 3500.0, 9000.0, 12000.0]
            resp = dsp_eq.chain_response(dsp_eq.DE_MUFFLE_SPECS, probe, SR)
            gain = {f: 20.0 * float(np.log10(abs(h))) for f, h in zip(probe, resp)}
            self.assertLess(gain[30.0], -10.0, f"70 Hz highpass should cut sub-bass rumble: {gain}")
            self.assertLess(gain[60.0], -3.5, f"60 Hz should be attenuated: {gain}")
            self.assertAlmostEqual(gain[70.0], -3.0, delta=0.5, msg=f"highpass 70 Hz Q0.7071 → ≈ -3 dB at cutoff: {gain}")
            self.assertAlmostEqual(gain[250.0], -2.5, delta=0.25, msg=f"peaking 250 Hz -2.5 dB: {gain}")
            self.assertAlmostEqual(gain[3500.0], 3.0, delta=0.25, msg=f"peaking 3500 Hz +3.0 dB: {gain}")
            self.assertGreater(gain[12000.0], 1.5, f"high-shelf 9000 Hz +2.5 dB should lift air band: {gain}")
            self.assertLess(gain[12000.0], 2.7)
            results["analytic_gain_db"] = {str(int(f)): round(g, 2) for f, g in gain.items()}

            # ---------- 2. deterministic helper DSP on synthetic tones + noise
            n = SR * 2
            t = np.arange(n) / SR
            rng = np.random.default_rng(23)
            synth = (
                0.10 * np.sin(2 * np.pi * 50.0 * t)
                + 0.12 * np.sin(2 * np.pi * 250.0 * t)
                + 0.10 * np.sin(2 * np.pi * 3500.0 * t)
                + 0.08 * np.sin(2 * np.pi * 12000.0 * t)
                + 0.02 * rng.standard_normal(n)
            )
            synth_path = tmp / "synth.wav"
            write_pcm16(synth_path, synth)
            raw_s, _sr, _ch, _n = read_mono16(synth_path)
            eq_path = tmp / "synth_eq.wav"
            shutil.copyfile(synth_path, eq_path)
            info_s = orig_muffle(eq_path)
            self.assertIs(info_s["ok"], True, f"helper failed: {info_s}")
            self.assertIs(info_s["changed"], True)
            eq_s, sr_s, ch_s, n_s = read_mono16(eq_path)
            self.assertEqual((sr_s, ch_s, n_s), (SR, 1, n))
            self.assertEqual(info_s["duration"], 2.0)
            self.assertEqual(info_s["sample_rate"], SR)
            self.assertEqual(info_s["channels"], 1)
            self.assertEqual(info_s["frames"], n)
            self.assertEqual(info_s["chain"], chain)
            ref_s = eq_ref(raw_s)
            c_s = corr(eq_s, ref_s)
            max_s, rms_s = diff_stats(eq_s, ref_s)
            self.assertGreater(c_s, 0.9999, f"helper output vs independent dsp_eq reference: corr={c_s}")
            self.assertLessEqual(max_s, 2.0 / 32768.0, f"helper vs reference should match within 1-2 LSB (maxdiff={max_s})")
            sg = band_deltas(eq_s, raw_s)
            self.assertLess(sg["low_20_70"], -5.0, f"helper: 50 Hz tone strongly attenuated: {sg}")
            self.assertAlmostEqual(sg["lowmid_180_330"], -2.5, delta=0.7, msg=f"helper: 250 Hz ≈ -2.5 dB: {sg}")
            self.assertAlmostEqual(sg["presence_3000_4500"], 3.0, delta=0.7, msg=f"helper: 3500 Hz ≈ +3 dB: {sg}")
            self.assertAlmostEqual(sg["air_6000_16000"], 2.3, delta=0.7, msg=f"helper: 12 kHz ≈ +2.3 dB: {sg}")

            # stereo I/O: both channels filtered, shape/sr/frames/channels preserved
            stereo = tmp / "stereo.wav"
            write_pcm16(stereo, np.stack([synth, synth * 0.6], axis=1))
            with wave.open(str(stereo), "rb") as w:
                st_frames = w.getnframes()
            info_st = orig_muffle(stereo)
            self.assertIs(info_st["ok"], True, f"stereo helper failed: {info_st}")
            self.assertIs(info_st["changed"], True)
            self.assertEqual((info_st["sample_rate"], info_st["channels"], info_st["frames"]), (SR, 2, st_frames))
            with wave.open(str(stereo), "rb") as w:
                self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (2, SR, st_frames))
                raw_st = w.readframes(st_frames)
            st_arr = np.frombuffer(raw_st, dtype="<i2").astype("float64").reshape(-1, 2) / 32768.0
            self.assertGreater(band_db(st_arr[:, 0], 3000, 4500) - band_db(raw_s, 3000, 4500), 2.0, "stereo L should be EQ'd")

            # silent input → unchanged, file not rewritten (bit-identical)
            silent = tmp / "silent.wav"
            write_pcm16(silent, np.zeros(SR))
            silent_before = silent.read_bytes()
            info_sil = orig_muffle(silent)
            self.assertIs(info_sil["ok"], True)
            self.assertIs(info_sil["changed"], False)
            self.assertEqual(silent.read_bytes(), silent_before)

            # bad / missing target → readable failure, file untouched
            bad = tmp / "bad.wav"
            bad.write_bytes(b"not a wav")
            bad_before = bad.read_bytes()
            info_bad = orig_muffle(bad)
            self.assertIs(info_bad["ok"], False)
            self.assertTrue(str(info_bad["error"]).startswith("去闷失败"), f"unexpected error: {info_bad}")
            self.assertEqual(bad.read_bytes(), bad_before, "failed de_muffle must not touch target")
            info_missing = orig_muffle(tmp / "no_such_target.wav")
            self.assertIs(info_missing["ok"], False)
            self.assertIn("转换结果文件不存在", info_missing["error"])

            # test-only FORCE_FAIL switch: controlled failure, WAV untouched
            ff_copy = tmp / "force_fail.wav"
            shutil.copyfile(synth_path, ff_copy)
            ff_before = ff_copy.read_bytes()
            os.environ[dm_mod.FORCE_FAIL_ENV] = "1"
            try:
                info_ff = orig_muffle(ff_copy)
            finally:
                os.environ.pop(dm_mod.FORCE_FAIL_ENV, None)
            self.assertIs(info_ff["ok"], False)
            self.assertIn("测试用失败注入", info_ff["error"])
            self.assertIn("MUSIC_COVER_DE_MUFFLE_FORCE_FAIL", info_ff["error"])
            self.assertEqual(ff_copy.read_bytes(), ff_before, "FORCE_FAIL must not modify the WAV")
            results["helper"] = {
                "synth_band_deltas_db": sg,
                "helper_vs_dsp_eq_corr": round(c_s, 7),
                "helper_vs_dsp_eq_maxdiff": round(max_s, 7),
                "stereo": {"channels": info_st["channels"], "frames": info_st["frames"]},
                "force_fail_error": info_ff["error"],
            }

            # ============ A. convert_file default (de_muffle omitted): no post-process, de_muffle=false
            dm_mod.apply_de_muffle = spy_muffle
            j0 = self.submit("convert_file", {"path": str(src), "model_id": "test01"}, timeout=420, label="convert_file_muffle_default")
            r0 = self.assert_done(j0, "convert_file(de_muffle default)")
            self.assertEqual(calls, [], "de_muffle=false/default must not invoke the post-process")
            self.assertIs(r0.get("de_muffle"), False, "de_muffle must default to False")
            self.assertNotIn("de_muffle_error", r0)
            self.assertNotIn("de_muffle_chain", r0)
            self.assertIs(r0.get("de_electric"), False)
            self.assertEqual(r0["label"], "test01")
            out0 = Path(r0["path"])
            st0 = wav_stats(out0)
            self.assertEqual((st0["sr"], st0["channels"], st0["width"]), (44100, 1, 2))
            self.assertAlmostEqual(st0["duration"], src_dur, delta=0.25)
            self.assertGreater(st0["rms"], 0.002)
            y0, _, _, _len0 = read_mono16(out0)
            raw0 = tmp / "cf_default.wav"
            shutil.copyfile(out0, raw0)

            # explicit de_muffle:false + FORCE_FAIL set: disabled ⇒ post-process never runs, no failure
            os.environ[dm_mod.FORCE_FAIL_ENV] = "1"
            jf = self.submit(
                "convert_file", {"path": str(src), "model_id": "test01", "de_muffle": False}, timeout=420, label="convert_file_muffle_false"
            )
            rf = self.assert_done(jf, "convert_file(de_muffle=false + FORCE_FAIL)")
            os.environ.pop(dm_mod.FORCE_FAIL_ENV, None)
            self.assertEqual(calls, [], "de_muffle=false must not call the post-process even when FORCE_FAIL is set")
            self.assertIs(rf.get("de_muffle"), False)
            self.assertNotIn("de_muffle_error", rf)
            self.assertIs(rf.get("de_electric"), False)

            # ============ B. convert_file de_muffle=true
            calls.clear()
            order.clear()
            j1 = self.submit(
                "convert_file", {"path": str(src), "model_id": "test01", "de_muffle": True}, timeout=420, label="convert_file_muffle_true"
            )
            r1 = self.assert_done(j1, "convert_file(de_muffle=true)")
            self.assertEqual(len(calls), 1, f"de_muffle=true should run the post-process once: {calls}")
            self.assertIs(r1.get("de_muffle"), True)
            self.assertNotIn("de_muffle_error", r1)
            self.assertIs(r1.get("de_electric"), False)
            self.assertEqual(r1["label"], "test01")
            chain1 = r1.get("de_muffle_chain") or []
            self.assertEqual(len(chain1), 4)
            self.assertEqual([c["type"] for c in chain1], ["highpass", "peaking", "peaking", "highshelf"])
            self.assertEqual([c["freq_hz"] for c in chain1], [70.0, 250.0, 3500.0, 9000.0])
            out1 = Path(r1["path"])
            st1 = wav_stats(out1)
            self.assertEqual((st1["sr"], st1["channels"], st1["width"]), (44100, 1, 2))
            self.assertAlmostEqual(st1["duration"], st0["duration"], delta=0.05, msg="de_muffle must preserve duration")
            self.assertLessEqual(abs(st1["duration"] - src_dur), 0.25)
            self.assertGreater(st1["rms"], 0.002)
            y1, _, _, len1 = read_mono16(out1)
            self.assertEqual(len(y1), len(y0), "de_muffle must preserve sample count")
            maxd, rmsd = diff_stats(y1, y0)
            self.assertGreater(maxd, 1e-3, "de_muffle output must differ from plain output")
            self.assertGreater(rmsd, 1e-5)
            logs1 = "\n".join(j1.get("log") or [])
            self.assertIn("清晰人声", logs1)
            self.assertIn("去闷/提亮", logs1)
            self.assertIn("清晰人声（去闷/提亮）：已应用", logs1)
            self.assertIn("70Hz 高通", logs1)
            bd1 = band_deltas(y1, y0)
            self.assertLess(bd1["low_20_70"], -2.5, f"end-to-end: 70 Hz highpass should cut rumble: {bd1}")
            self.assertLess(bd1["lowmid_180_330"], -1.0, f"end-to-end: 250 Hz cut should reduce low-mid: {bd1}")
            self.assertGreater(bd1["presence_3000_4500"], 0.8, f"end-to-end: 3500 Hz presence lift missing: {bd1}")

            # deterministic reference on the SAME base: default output → de_muffle helper / rvc post-process
            ref_expected = eq_ref(y0)  # independent dsp_eq reference computed on the plain output
            helper_copy = tmp / "cf_helper.wav"
            shutil.copyfile(raw0, helper_copy)
            info_h = orig_muffle(helper_copy)
            self.assertIs(info_h["ok"], True, f"helper on default output failed: {info_h}")
            yh, _, _, _ = read_mono16(helper_copy)
            corr_h = corr(yh, ref_expected)
            max_h, _ = diff_stats(yh, ref_expected)
            self.assertGreater(corr_h, 0.9999, f"helper output vs independent reference corr={corr_h}")
            self.assertLessEqual(max_h, 2.0 / 32768.0, f"helper output vs independent reference maxdiff={max_h}")
            rvc_ref_copy = tmp / "cf_rvc_ref.wav"
            shutil.copyfile(raw0, rvc_ref_copy)
            job_ref = Job("j_muffle_ref", "convert_file", {})
            res_ref = rvc._postprocess_de_muffle(job_ref, rvc_ref_copy)
            self.assertIs(res_ref.get("ok"), True, f"rvc._postprocess_de_muffle failed: {res_ref}")
            yref, _, _, _ = read_mono16(rvc_ref_copy)
            corr_r = corr(yref, ref_expected)
            max_r, _ = diff_stats(yref, ref_expected)
            self.assertGreater(corr_r, 0.9999, f"rvc post-process vs independent reference corr={corr_r}")
            self.assertLessEqual(max_r, 2.0 / 32768.0)
            self.assertIn("清晰人声（去闷/提亮）：已应用", "\n".join(job_ref.logs or []))
            # even with RVC run-to-run variance, the true output is closer to the EQ'd
            # reference than to the plain output from the other run
            corr_eq_ref = corr(y1, ref_expected)
            corr_plain = corr(y1, y0)
            self.assertGreater(corr_eq_ref, 0.75, f"true output vs EQ'd reference corr too low: {corr_eq_ref}")
            self.assertGreater(corr_eq_ref, corr_plain + 0.005, f"true output should be closer to EQ'd ref ({corr_eq_ref:.4f}) than to plain ({corr_plain:.4f})")
            fixed1 = tmp / "cf_true.wav"
            shutil.copyfile(out1, fixed1)

            # ============ C1. failure fallback end-to-end via test-only FORCE_FAIL switch
            calls.clear()
            order.clear()
            os.environ[dm_mod.FORCE_FAIL_ENV] = "1"
            try:
                jff = self.submit(
                    "convert_file", {"path": str(src), "model_id": "test01", "de_muffle": True}, timeout=420, label="convert_file_muffle_force_fail"
                )
                rff = self.assert_done(jff, "convert_file(de_muffle FORCE_FAIL fallback)")
            finally:
                os.environ.pop(dm_mod.FORCE_FAIL_ENV, None)
            self.assertEqual(len(calls), 1, "FORCE_FAIL should still attempt the post-process once")
            self.assertIs(rff.get("de_muffle"), False)
            self.assertEqual(len(rff.get("de_muffle_chain") or []), 4)
            err_ff = str(rff.get("de_muffle_error") or "")
            self.assertIn("测试用失败注入", err_ff)
            self.assertIn("MUSIC_COVER_DE_MUFFLE_FORCE_FAIL", err_ff)
            self.assertIs(rff.get("de_electric"), False)
            outff = Path(rff["path"])
            stff = wav_stats(outff)
            self.assertGreater(stff["rms"], 0.002)
            self.assertAlmostEqual(stff["duration"], st0["duration"], delta=0.05)
            logsff = "\n".join(jff.get("log") or [])
            self.assertIn("警告：清晰人声（去闷/提亮）失败，已保留原转换结果", logsff)
            self.assertIn("已保留原转换结果", logsff)
            self.assertNotIn("清晰人声（去闷/提亮）：已应用", logsff)

            # ============ C2. failure fallback (convert_file): post-process raises
            calls.clear()
            order.clear()
            dm_mod.apply_de_muffle = boom_muffle
            jb = self.submit(
                "convert_file", {"path": str(src), "model_id": "test01", "de_muffle": True}, timeout=420, label="convert_file_muffle_raise"
            )
            rb = self.assert_done(jb, "convert_file(de_muffle fallback on exception)")
            dm_mod.apply_de_muffle = spy_muffle
            self.assertEqual(len(calls), 1)
            self.assertIs(rb.get("de_muffle"), False)
            self.assertIn("模拟去闷异常", str(rb.get("de_muffle_error") or ""))
            self.assertIn("去闷失败", str(rb.get("de_muffle_error") or ""))
            self.assertEqual(len(rb.get("de_muffle_chain") or []), 4)
            outb = Path(rb["path"])
            stb = wav_stats(outb)
            self.assertGreater(stb["rms"], 0.002)
            self.assertAlmostEqual(stb["duration"], st0["duration"], delta=0.05)
            logsb = "\n".join(jb.get("log") or [])
            self.assertIn("警告：清晰人声（去闷/提亮）失败，已保留原转换结果", logsb)
            self.assertIn("模拟去闷异常", logsb)

            # ============ D. project convert default (de_muffle omitted)
            # (reset any converted stems for this source/model to observe creation cleanly)
            calls.clear()
            order.clear()
            jp0 = self.submit(
                "convert", {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01"}, timeout=420, label="convert_project_muffle_default"
            )
            rp0 = self.assert_done(jp0, "project convert(de_muffle default)")
            self.assertEqual(calls, [], "default project convert must not run de_muffle")
            self.assertIs(rp0.get("de_muffle"), False)
            self.assertNotIn("de_muffle_error", rp0)
            self.assertNotIn("de_muffle_chain", rp0)
            self.assertIs(rp0.get("de_electric"), False)
            ids0 = rp0.get("converted_stem_ids") or []
            self.assertEqual(len(ids0), 1)
            stem0 = store.get_stem(self.project(), ids0[0])
            self.assertEqual(stem0["label"], "test01")
            self.assertEqual(stem0["label"], stem0["model_label"])
            self.assertEqual(stem0["source_stem_id"], self.stems["de_12"])
            p0 = store.stem_path(self.project(), stem0)
            self.assertTrue(p0.is_file())
            yp0, _, _, _ = read_mono16(p0)
            sp0 = wav_stats(p0)
            self.assertEqual((sp0["sr"], sp0["channels"], sp0["width"]), (44100, 1, 2))
            self.assertAlmostEqual(sp0["duration"], src_dur, delta=0.25)
            self.assertGreater(sp0["rms"], 0.002)
            proj_default = tmp / "proj_default.wav"
            shutil.copyfile(p0, proj_default)

            # ============ E. project convert de_muffle=true
            calls.clear()
            order.clear()
            jp1 = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01", "de_muffle": True},
                timeout=420,
                label="convert_project_muffle_true",
            )
            rp1 = self.assert_done(jp1, "project convert(de_muffle=true)")
            self.assertEqual(len(calls), 1, f"de_muffle=true should run once per stem: {calls}")
            self.assertIs(rp1.get("de_muffle"), True)
            self.assertNotIn("de_muffle_error", rp1)
            self.assertIs(rp1.get("de_electric"), False)
            chainp = rp1.get("de_muffle_chain") or []
            self.assertEqual([c["type"] for c in chainp], ["highpass", "peaking", "peaking", "highshelf"])
            self.assertEqual([c["freq_hz"] for c in chainp], [70.0, 250.0, 3500.0, 9000.0])
            ids1 = rp1.get("converted_stem_ids") or []
            self.assertEqual(len(ids1), 1)
            stem1 = store.get_stem(self.project(), ids1[0])
            self.assertEqual(stem1["label"], "test01", f"project converted label must be voice name: {stem1['label']!r}")
            self.assertNotIn("→", stem1["label"])
            self.assertEqual(stem1["model_label"], "test01")
            self.assertEqual(stem1["model_id"], "test01")
            self.assertEqual(stem1["source_stem_id"], self.stems["de_12"])
            self.assertTrue(stem1.get("checkpoint_id"))
            p1 = store.stem_path(self.project(), stem1)
            self.assertTrue(p1.is_file())
            sp1 = wav_stats(p1)
            self.assertEqual((sp1["sr"], sp1["channels"], sp1["width"]), (44100, 1, 2))
            self.assertAlmostEqual(sp1["duration"], sp0["duration"], delta=0.05, msg="de_muffle must preserve project stem duration")
            self.assertGreater(sp1["rms"], 0.002)
            logs_p1 = "\n".join(jp1.get("log") or [])
            self.assertIn("清晰人声（去闷/提亮）：已应用", logs_p1)
            yp1, _, _, _ = read_mono16(p1)
            self.assertEqual(len(yp1), len(yp0), "de_muffle must preserve project stem sample count")
            maxdp, rmsdp = diff_stats(yp1, yp0)
            self.assertGreater(maxdp, 1e-3)
            self.assertGreater(rmsdp, 1e-5)
            bd_p = band_deltas(yp1, yp0)
            self.assertLess(bd_p["low_20_70"], -2.5, f"project end-to-end: 70 Hz highpass: {bd_p}")
            self.assertLess(bd_p["lowmid_180_330"], -1.0, f"project end-to-end: 250 Hz cut: {bd_p}")
            self.assertGreater(bd_p["presence_3000_4500"], 0.8, f"project end-to-end: 3500 Hz presence: {bd_p}")
            proj_ref = eq_ref(yp0)
            corr_p_eq = corr(yp1, proj_ref)
            corr_p_plain = corr(yp1, yp0)
            self.assertGreater(corr_p_eq, 0.75, f"project true vs EQ'd reference corr too low: {corr_p_eq}")
            self.assertGreater(corr_p_eq, corr_p_plain + 0.005, f"project true closer to EQ'd ref ({corr_p_eq:.4f}) than plain ({corr_p_plain:.4f})")
            # replacement rule: same source + model keeps only one converted stem
            conv_for_de = [
                s
                for s in self.project()["stems"]
                if s.get("kind") == "converted" and s.get("source_stem_id") == self.stems["de_12"] and s.get("model_id") == "test01"
            ]
            self.assertEqual(len(conv_for_de), 1)
            proj_fixed = tmp / "proj_fixed.wav"
            shutil.copyfile(p1, proj_fixed)

            # ============ F. project convert failure fallback
            calls.clear()
            dm_mod.apply_de_muffle = boom_muffle
            jpf = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"]], "model_id": "test01", "de_muffle": True},
                timeout=420,
                label="convert_project_muffle_fail",
            )
            rpf = self.assert_done(jpf, "project convert(de_muffle failure fallback)")
            dm_mod.apply_de_muffle = spy_muffle
            self.assertEqual(len(calls), 1)
            self.assertIs(rpf.get("de_muffle"), False)
            errp = str(rpf.get("de_muffle_error") or "")
            self.assertIn("模拟去闷异常", errp)
            self.assertIn("人声（S/SH 测试）", errp, "error should name the failed source stem")
            self.assertEqual(len(rpf.get("de_muffle_chain") or []), 4)
            idsf = rpf.get("converted_stem_ids") or []
            self.assertEqual(len(idsf), 1)
            stemf = store.get_stem(self.project(), idsf[0])
            self.assertEqual(stemf["label"], "test01")
            pf = store.stem_path(self.project(), stemf)
            self.assertTrue(pf.is_file())
            stf = wav_stats(pf)
            self.assertGreater(stf["rms"], 0.002)
            self.assertAlmostEqual(stf["duration"], src_dur, delta=0.25)
            logsf = "\n".join(jpf.get("log") or [])
            self.assertIn("警告：清晰人声（去闷/提亮）失败，已保留原转换结果", logsf)

            # ============ G. project convert multi-stem partial failure semantics (same as de_electric)
            calls.clear()
            flaky_state = {"n": 0}

            def flaky_muffle(target, **kw):
                calls.append(Path(target).name)
                order.append("muffle")
                flaky_state["n"] += 1
                if flaky_state["n"] == 1:
                    raise RuntimeError("模拟去闷异常（首轨）")
                return orig_muffle(target, **kw)

            dm_mod.apply_de_muffle = flaky_muffle
            jpp = self.submit(
                "convert",
                {"project_id": self.pid, "stem_ids": [self.stems["de_12"], self.stems["conv_25"]], "model_id": "test01", "de_muffle": True},
                timeout=420,
                label="convert_project_muffle_partial",
            )
            rpp = self.assert_done(jpp, "project convert(de_muffle partial failure)")
            dm_mod.apply_de_muffle = spy_muffle
            self.assertEqual(len(calls), 2, f"two stems should each attempt de_muffle once: {calls}")
            self.assertIs(rpp.get("de_muffle"), False, "top-level de_muffle must be False when one stem fails")
            errpp = str(rpp.get("de_muffle_error") or "")
            self.assertIn("模拟去闷异常（首轨）", errpp)
            self.assertIn("人声（S/SH 测试）", errpp, "failed stem should be named in the aggregated error")
            self.assertNotIn("人声 A:", errpp, "successful second stem must not be in the error list")
            self.assertEqual(len(rpp.get("de_muffle_chain") or []), 4)
            idspp = rpp.get("converted_stem_ids") or []
            self.assertEqual(len(idspp), 2, "both stems should still be converted")
            stems_pp = [store.get_stem(self.project(), sid) for sid in idspp]
            for st in stems_pp:
                self.assertEqual(st["label"], "test01")
                pth = store.stem_path(self.project(), st)
                self.assertTrue(pth.is_file())
                stats = wav_stats(pth)
                self.assertGreater(stats["rms"], 0.002)
                src_stem_obj = store.get_stem(self.project(), st["source_stem_id"])
                src_d = wav_stats(store.stem_path(self.project(), src_stem_obj))["duration"]
                self.assertAlmostEqual(stats["duration"], src_d, delta=0.3)
            logspp = "\n".join(jpp.get("log") or [])
            self.assertIn("警告：清晰人声（去闷/提亮）失败，已保留原转换结果", logspp)
            self.assertIn("清晰人声（去闷/提亮）：已应用", logspp, "successful stem should log the applied de_muffle")
            self.assertEqual(logspp.count("警告：清晰人声（去闷/提亮）失败，已保留原转换结果"), 1, "exactly one stem should have failed")
            self.assertEqual(logspp.count("清晰人声（去闷/提亮）：已应用"), 1, "exactly one stem should have been de-muffled")

            # ============ H. combination with de_electric: order electric → muffle
            calls.clear()
            order.clear()
            rvc.de_electric.apply_de_electric = spy_el
            jh = self.submit(
                "convert_file",
                {"path": str(src), "model_id": "test01", "de_electric": True, "de_muffle": True},
                timeout=420,
                label="convert_file_electric_muffle_combo",
            )
            rh = self.assert_done(jh, "convert_file(de_electric + de_muffle)")
            self.assertEqual(order, ["electric", "muffle"], f"post-process order must be de_electric → de_muffle: {order}")
            self.assertIs(rh.get("de_electric"), True)
            self.assertGreaterEqual(int(rh.get("de_electric_segments") or 0), 1)
            self.assertIs(rh.get("de_muffle"), True)
            self.assertNotIn("de_muffle_error", rh)
            self.assertNotIn("de_electric_error", rh)
            self.assertEqual(len(rh.get("de_muffle_chain") or []), 4)
            self.assertEqual(rh["label"], "test01")
            srh = wav_stats(Path(rh["path"]))
            self.assertEqual((srh["sr"], srh["channels"]), (44100, 1))
            self.assertAlmostEqual(srh["duration"], st0["duration"], delta=0.05)
            self.assertGreater(srh["rms"], 0.002)
            yh2, _, _, _ = read_mono16(Path(rh["path"]))
            self.assertEqual(len(yh2), len(y0))
            self.assertGreater(diff_stats(yh2, y0)[0], 1e-3, "combo output must differ from plain output")
            logsh = "\n".join(jh.get("log") or [])
            self.assertIn("去电音", logsh)
            self.assertIn("已应用 S/SH 修复", logsh)
            self.assertIn("清晰人声（去闷/提亮）：已应用", logsh)

            # ============ I. independence: de_muffle fails (FORCE_FAIL) → de_electric still applied
            calls.clear()
            order.clear()
            os.environ[dm_mod.FORCE_FAIL_ENV] = "1"
            try:
                ji = self.submit(
                    "convert_file",
                    {"path": str(src), "model_id": "test01", "de_electric": True, "de_muffle": True},
                    timeout=420,
                    label="convert_file_electric_ok_muffle_fail",
                )
                ri = self.assert_done(ji, "convert_file(de_electric ok + de_muffle forced fail)")
            finally:
                os.environ.pop(dm_mod.FORCE_FAIL_ENV, None)
            self.assertEqual(order, ["electric", "muffle"])
            self.assertIs(ri.get("de_electric"), True, "de_electric must still succeed when de_muffle fails")
            self.assertGreaterEqual(int(ri.get("de_electric_segments") or 0), 1)
            self.assertIs(ri.get("de_muffle"), False)
            self.assertIn("测试用失败注入", str(ri.get("de_muffle_error") or ""))
            self.assertNotIn("de_electric_error", ri)
            sti = wav_stats(Path(ri["path"]))
            self.assertGreater(sti["rms"], 0.002)
            self.assertAlmostEqual(sti["duration"], st0["duration"], delta=0.05)
            yi, _, _, _ = read_mono16(Path(ri["path"]))
            self.assertGreater(diff_stats(yi, y0)[0], 1e-3, "de_electric result should be kept in output")
            logsi = "\n".join(ji.get("log") or [])
            self.assertIn("已应用 S/SH 修复", logsi)
            self.assertIn("警告：清晰人声（去闷/提亮）失败，已保留原转换结果", logsi)

            # ============ J. independence: de_electric fails → de_muffle still applied
            calls.clear()
            order.clear()
            rvc.de_electric.apply_de_electric = boom_el
            jj = self.submit(
                "convert_file",
                {"path": str(src), "model_id": "test01", "de_electric": True, "de_muffle": True},
                timeout=420,
                label="convert_file_electric_fail_muffle_ok",
            )
            rj = self.assert_done(jj, "convert_file(de_electric fail + de_muffle ok)")
            rvc.de_electric.apply_de_electric = orig_el
            self.assertEqual(order, ["electric", "muffle"])
            self.assertIs(rj.get("de_electric"), False)
            self.assertEqual(rj.get("de_electric_segments"), 0)
            self.assertIn("模拟去电音异常", str(rj.get("de_electric_error") or ""))
            self.assertIs(rj.get("de_muffle"), True, "de_muffle must still succeed when de_electric fails")
            self.assertNotIn("de_muffle_error", rj)
            self.assertEqual(len(rj.get("de_muffle_chain") or []), 4)
            srj = wav_stats(Path(rj["path"]))
            self.assertGreater(srj["rms"], 0.002)
            self.assertAlmostEqual(srj["duration"], st0["duration"], delta=0.05)
            yrj, _, _, _ = read_mono16(Path(rj["path"]))
            bd_rj = band_deltas(yrj, y0)
            self.assertLess(bd_rj["lowmid_180_330"], -1.0, f"de_electric failure must not prevent de_muffle EQ: {bd_rj}")
            self.assertGreater(bd_rj["presence_3000_4500"], 0.8, f"de_electric failure must not prevent de_muffle EQ: {bd_rj}")
            logsj = "\n".join(jj.get("log") or [])
            self.assertIn("警告：去电音失败", logsj)
            self.assertIn("清晰人声（去闷/提亮）：已应用", logsj)

            results = {
                "fixture": {"src": src.name, "duration": src_dur},
                "convert_file_default": {"label": r0["label"], "de_muffle": r0.get("de_muffle"), "rel": r0["rel"]},
                "convert_file_true": {
                    "label": r1["label"],
                    "de_muffle": r1.get("de_muffle"),
                    "chain": [c["type"] for c in chain1],
                    "rel": r1["rel"],
                    "band_deltas_db": bd1,
                    "maxdiff_vs_default": round(maxd, 4),
                    "rmsdiff_vs_default": round(rmsd, 5),
                },
                "convert_file_force_fail": {"de_muffle": rff.get("de_muffle"), "error": rff.get("de_muffle_error"), "rel": rff["rel"]},
                "convert_file_raise_fail": {"de_muffle": rb.get("de_muffle"), "error": rb.get("de_muffle_error"), "rel": rb["rel"]},
                "same_base_reference": {
                    "corr_helper_vs_dsp_eq": round(corr_h, 7),
                    "maxdiff_helper_vs_dsp_eq": round(max_h, 7),
                    "corr_rvc_postprocess_vs_dsp_eq": round(corr_r, 7),
                    "maxdiff_rvc_postprocess_vs_dsp_eq": round(max_r, 7),
                },
                "end_to_end_corr": {
                    "true_vs_eq_ref": round(corr_eq_ref, 4),
                    "true_vs_plain": round(corr_plain, 4),
                    "note": "RVC output is not bit-deterministic run-to-run (baseline corr ~0.93); deterministic corr>0.999 is verified on the same base above",
                },
                "convert_project_default": {"label": stem0["label"], "de_muffle": rp0.get("de_muffle"), "rel": stem0["rel"]},
                "convert_project_true": {
                    "label": stem1["label"],
                    "de_muffle": rp1.get("de_muffle"),
                    "band_deltas_db": bd_p,
                    "maxdiff_vs_default": round(maxdp, 4),
                    "rmsdiff_vs_default": round(rmsdp, 5),
                    "rel": stem1["rel"],
                },
                "convert_project_fail": {"de_muffle": rpf.get("de_muffle"), "error": rpf.get("de_muffle_error"), "rel": stemf["rel"]},
                "convert_project_partial": {
                    "de_muffle": rpp.get("de_muffle"),
                    "error": rpp.get("de_muffle_error"),
                    "converted": len(idspp),
                    "log_warnings": logspp.count("警告：清晰人声（去闷/提亮）失败，已保留原转换结果"),
                    "log_applied": logspp.count("清晰人声（去闷/提亮）：已应用"),
                },
                "combo": {
                    "order": order,
                    "de_electric": rh.get("de_electric"),
                    "de_electric_segments": rh.get("de_electric_segments"),
                    "de_muffle": rh.get("de_muffle"),
                    "rel": rh["rel"],
                },
                "combo_muffle_fail": {"de_electric": ri.get("de_electric"), "de_muffle": ri.get("de_muffle"), "error": ri.get("de_muffle_error")},
                "combo_electric_fail": {"de_electric": rj.get("de_electric"), "de_muffle": rj.get("de_muffle"), "error": rj.get("de_electric_error")},
            }
        finally:
            dm_mod.apply_de_muffle = orig_muffle
            rvc.de_electric.apply_de_electric = orig_el
            os.environ.pop(dm_mod.FORCE_FAIL_ENV, None)

        self.results["de_muffle"] = results


if __name__ == "__main__":
    unittest.main(verbosity=2)
