"""F. Mixer export tests: WAV format/duration/gain/pan/mute/master, mp3, errors, paths.

v0.2.2 (CONTRACT_V2 §8.2): ``MixerDspTest`` covers per-track brightness_db (RBJ high-shelf
3200 Hz) and wet (deterministic convolution reverb), with an independent numpy reference
implementation of the contract recipe (no UVR needed).
"""
from __future__ import annotations

import hashlib
import math
import re
import shutil
import time
import unittest
from pathlib import Path

import numpy as np

import _helpers as H

H.setup_env()
from backend import config, media, mixer, store  # noqa: E402

FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


class MixerTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        imp = H.run_task(cls.api, "import", {"paths": [str(clips["short_25"])]}, timeout=180, label="mix:import")
        assert imp["status"] == "done", H.job_brief(imp)
        cls.pid = imp["result"]["project_ids"][0]
        cls.pdir = config.PROJECTS_DIR / cls.pid
        sep = H.run_task(cls.api, "separate", {"project_id": cls.pid, "options": FAST_OPTS},
                         timeout=600, label="separate:mix", poll=0.4)
        assert sep["status"] == "done", H.job_brief(sep)
        proj = cls.api.get_state()
        proj = next(p for p in proj["projects"] if p["id"] == cls.pid)
        cls.stems = {s["kind"]: s for s in proj["stems"]}
        assert "instrumental" in cls.stems and "vocals" in cls.stems, cls.stems
        cls.instr = cls.stems["instrumental"]
        cls.voc = cls.stems["vocals"]
        cls.instr_path = cls.pdir / cls.instr["rel"]
        cls.voc_path = cls.pdir / cls.voc["rel"]
        cls.instr_sha = sha(cls.instr_path)
        cls.voc_sha = sha(cls.voc_path)
        cls.instr_dur = H.duration(cls.instr_path)
        cls.voc_dur = H.duration(cls.voc_path)
        print(f"\n[setup] project={cls.pid} instr={cls.instr_dur}s vocals={cls.voc_dur}s", flush=True)

    def _export(self, tracks, *, fmt="wav", master_gain_db=0.0, timeout=180, label="export_mix", expect_error=False):
        # v0.2.2: workspace/exports legitimately holds files-mode exports (other test classes),
        # so snapshot it first and only assert that *this* tracks-mode export adds nothing there.
        ws_exports = H.WORKSPACE / "exports"
        ws_before = {p.name for p in ws_exports.iterdir() if p.is_file()} if ws_exports.is_dir() else set()
        params = {"project_id": self.pid, "tracks": tracks, "format": fmt, "master_gain_db": master_gain_db}
        job = H.run_task(self.api, "export_mix", params, timeout=timeout, label=label)
        if expect_error:
            return self.assertJobError(job)
        self.assertJobDone(job, label=label)
        res = job["result"]
        for k in ("rel", "path", "duration"):
            self.assertIn(k, res, f"export_mix result missing {k}: {res}")
        rel = res["rel"]
        path = Path(res["path"])
        self.assertTrue(rel.startswith("exports/"), f"rel should be exports/... relative to project: {rel}")
        self.assertTrue(path.is_absolute(), f"path should be absolute: {path}")
        self.assertEqual(path.resolve(), (self.pdir / rel).resolve(),
                         f"path {path} != project_dir/rel {(self.pdir / rel)}")
        self.assertTrue(path.is_file(), f"exported file missing: {path}")
        self.assertGreater(path.stat().st_size, 10_000, "exported file too small")
        # tracks-mode exports live inside the project dir (lead ruling), not workspace/exports
        ws_after = {p.name for p in ws_exports.iterdir() if p.is_file()} if ws_exports.is_dir() else set()
        leaked = sorted(ws_after - ws_before)
        self.assertFalse(leaked, f"tracks-mode export leaked into workspace/exports: {leaked}")
        return res, path

    def _tracks(self, **overrides):
        tracks = [
            {"stem_id": self.instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
            {"stem_id": self.voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False},
        ]
        for t in tracks:
            if t["stem_id"] in overrides:
                t.update(overrides[t["stem_id"]])
        return tracks

    # ------------------------------------------------------------------ F1
    def test_01_wav_two_tracks(self):
        res, path = self._export(self._tracks(), label="export:wav_two_tracks")
        info = H.ffprobe(path)
        print(f"\n[evidence] export: rel={res['rel']} path={path} size={info['size']} "
              f"dur={info.get('duration')} sr={info.get('sample_rate')} ch={info.get('channels')} "
              f"bits={info.get('bits_per_sample')} codec={info.get('codec_name')} result_dur={res['duration']}", flush=True)
        self.assertEqual(info.get("sample_rate"), 44100, f"export sample rate: {info}")
        self.assertEqual(info.get("channels"), 2, f"export should be stereo for panning: {info}")
        self.assertEqual(info.get("bits_per_sample"), 16, f"export should be 16-bit PCM: {info}")
        self.assertEqual(info.get("codec_name"), "pcm_s16le")
        expected = max(self.instr_dur, self.voc_dur)
        self.assertAlmostEqual(info["duration"], expected, delta=0.15,
                               msg=f"export duration {info['duration']} vs max track {expected}")
        self.assertAlmostEqual(res["duration"], expected, delta=0.2)
        st = H.audio_stats(path)
        self.assertGreater(st["rms"], 0.001, f"export silent: {st}")
        # two tracks must be louder than instrumental alone (vocals contribute)
        res_i, path_i = self._export([t for t in self._tracks() if t["stem_id"] == self.instr["id"]],
                                     label="export:wav_instr_only")
        st_i = H.audio_stats(path_i)
        self.assertGreater(st["rms"], st_i["rms"] * 1.02, "mixing vocals did not add energy")

    # ------------------------------------------------------------------ F2
    def test_02_muted_track(self):
        res_m, path_m = self._export(self._tracks(**{self.voc["id"]: {"muted": True}}),
                                     label="export:muted_vocals")
        res_i, path_i = self._export([t for t in self._tracks() if t["stem_id"] == self.instr["id"]],
                                     label="export:instr_only")
        sm, si = H.audio_stats(path_m), H.audio_stats(path_i)
        print(f"\n[evidence] muted-vocals rms={sm['rms']:.5f} dur={sm['duration']}; instr-only rms={si['rms']:.5f} "
              f"dur={si['duration']}", flush=True)
        self.assertAlmostEqual(sm["duration"], si["duration"], delta=0.05,
                               msg="muted track should not extend the mix duration")
        self.assertAlmostEqual(sm["rms"], si["rms"], delta=max(0.02 * si["rms"], 1e-4),
                               msg="muted vocals still affect the mix")
        # all tracks muted -> silent output (or readable error; contract says muted skipped)
        job = H.run_task(self.api, "export_mix", {
            "project_id": self.pid,
            "tracks": [{"stem_id": self.instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": True}],
            "format": "wav",
        }, timeout=120, label="export:all_muted")
        if job["status"] == "done":
            st = H.audio_stats(Path(job["result"]["path"]))
            self.assertLess(st["rms"], 0.01, f"all-muted export not silent: {st['rms']}")
            print(f"[evidence] all-muted export -> silent (rms={st['rms']:.6f})", flush=True)
        else:
            print(f"[info] all-muted export -> error: {job.get('error')}", flush=True)

    # ------------------------------------------------------------------ F3
    def test_03_gain_pan_master(self):
        # gain_db: -6 dB on instrumental -> RMS ratio ~0.5 vs 0 dB
        _, p0 = self._export([{"stem_id": self.instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}],
                             label="export:gain0")
        _, p6 = self._export([{"stem_id": self.instr["id"], "gain_db": -6.0, "pan": 0.0, "muted": False}],
                             label="export:gain-6")
        rms0, rms6 = H.audio_stats(p0)["rms"], H.audio_stats(p6)["rms"]
        ratio = rms6 / max(rms0, 1e-9)
        print(f"\n[evidence] gain 0dB rms={rms0:.5f}, -6dB rms={rms6:.5f}, ratio={ratio:.3f} (expect 0.501)", flush=True)
        self.assertAlmostEqual(ratio, 0.501, delta=0.06, msg=f"-6dB gain ratio {ratio:.3f} != 0.5")

        # master_gain_db -6 dB
        _, pm = self._export([{"stem_id": self.instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}],
                             master_gain_db=-6.0, label="export:master-6")
        rmsm = H.audio_stats(pm)["rms"]
        ratio_m = rmsm / max(rms0, 1e-9)
        print(f"[evidence] master -6dB rms={rmsm:.5f}, ratio={ratio_m:.3f}", flush=True)
        self.assertAlmostEqual(ratio_m, 0.501, delta=0.06, msg=f"master -6dB ratio {ratio_m:.3f} != 0.5")

        # pan -1 / +1: hard left / hard right
        _, pl = self._export([{"stem_id": self.voc["id"], "gain_db": 0.0, "pan": -1.0, "muted": False}],
                             label="export:pan-left")
        _, pr = self._export([{"stem_id": self.voc["id"], "gain_db": 0.0, "pan": 1.0, "muted": False}],
                             label="export:pan-right")
        sl, sr = H.audio_stats(pl), H.audio_stats(pr)
        l_on_left, r_on_left = sl["per_channel_rms"]
        l_on_right, r_on_right = sr["per_channel_rms"]
        print(f"[evidence] pan -1: L={l_on_left:.5f} R={r_on_left:.5f}; pan +1: L={l_on_right:.5f} R={r_on_right:.5f}", flush=True)
        self.assertGreater(l_on_left, r_on_left * 3, f"pan=-1 should put energy on left: {sl['per_channel_rms']}")
        self.assertGreater(r_on_right, l_on_right * 3, f"pan=+1 should put energy on right: {sr['per_channel_rms']}")
        # equal-power pan: total energy at hard pan ~ center (within 2 dB)
        _, pc = self._export([{"stem_id": self.voc["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}],
                             label="export:pan-center")
        sc = H.audio_stats(pc)
        e_center = float(np.sqrt(np.mean(np.array(sc["per_channel_rms"]) ** 2)))
        e_pan = float(np.sqrt(np.mean(np.array(sl["per_channel_rms"]) ** 2)))
        db = 20 * np.log10(max(e_pan, 1e-9) / max(e_center, 1e-9))
        print(f"[evidence] pan energy center={e_center:.5f} hard-left={e_pan:.5f} diff={db:.2f}dB", flush=True)
        self.assertLess(abs(db), 3.5, f"equal-power pan energy differs from center by {db:.2f}dB")

        # pan -1 and pan +1 must differ (and not be mono)
        self.assertNotAlmostEqual(l_on_left, l_on_right, places=3)

    # ------------------------------------------------------------------ F4
    def test_04_mp3_export(self):
        res, path = self._export(self._tracks(), fmt="mp3", label="export:mp3")
        self.assertTrue(res["rel"].endswith(".mp3"), f"mp3 rel should end with .mp3: {res['rel']}")
        info = H.ffprobe(path)
        print(f"\n[evidence] mp3 export: {res} size={info.get('size')} dur={info.get('duration')} "
              f"codec={info.get('codec_name')}", flush=True)
        self.assertEqual(info.get("codec_name"), "mp3")
        self.assertAlmostEqual(info["duration"], max(self.instr_dur, self.voc_dur), delta=0.35)
        st = H.audio_stats(path)
        self.assertGreater(st["rms"], 0.001, f"mp3 export silent: {st}")
        H.record_timing("export_mp3_25s", {"elapsed_s": None})

    # ------------------------------------------------------------------ F5
    def test_05_errors(self):
        base = {"project_id": self.pid, "format": "wav", "tracks": []}
        job = H.run_task(self.api, "export_mix", dict(base), timeout=120, label="export:empty_tracks")
        self.assertJobError(job, log=True)
        err = (job.get("error") or "") + " " + " ".join(job.get("log") or [])
        self.assertTrue(err.strip())

        job = H.run_task(self.api, "export_mix", {
            "project_id": self.pid, "format": "wav",
            "tracks": [{"stem_id": "s_nope", "gain_db": 0.0, "pan": 0.0, "muted": False}],
        }, timeout=120, label="export:bad_stem")
        self.assertJobError(job, log=True)
        self.assertTrue(any(k in ((job.get("error") or "") + " ".join(job.get("log") or []))
                            for k in ("音轨", "stem", "不存在", "not found")), "bad-stem error not readable")

        job = H.run_task(self.api, "export_mix", {
            "project_id": "p_nope", "format": "wav",
            "tracks": [{"stem_id": self.instr["id"], "gain_db": 0.0, "pan": 0.0, "muted": False}],
        }, timeout=120, label="export:bad_project")
        self.assertJobError(job, log=True)

        # invalid format -> readable error
        job = H.run_task(self.api, "export_mix", {"project_id": self.pid, "format": "ogg", "tracks": self._tracks()},
                         timeout=120, label="export:bad_format")
        if job["status"] == "error":
            self.assertJobError(job, log=True)
        else:
            print(f"[info] unsupported format fell back to: {job.get('result')}", flush=True)

    # ------------------------------------------------------------------ F6
    def test_06_side_effects_and_repeat(self):
        res1, p1 = self._export(self._tracks(), label="export:repeat1")
        time.sleep(1.1)
        res2, p2 = self._export(self._tracks(), label="export:repeat2")
        self.assertNotEqual(p1, p2, "repeated exports should not overwrite each other (timestamp naming)")
        self.assertTrue(p1.is_file() and p2.is_file())
        self.assertEqual(sha(p1), sha(p2), "identical inputs should produce identical WAV bytes")
        # source stems untouched
        self.assertEqual(sha(self.instr_path), self.instr_sha, "export_mix modified the instrumental stem")
        self.assertEqual(sha(self.voc_path), self.voc_sha, "export_mix modified the vocals stem")
        # project JSON stems untouched
        proj = self.project(self.pid)
        self.assertEqual({s["id"] for s in proj["stems"]}, {self.instr["id"], self.voc["id"]})


# =========================================================================== v0.2.2 mixer DSP
DSP_SR = 44100
DSP_LOG_RE = re.compile(r"透亮度 [+-]\d+(?:\.\d+)? dB，干湿度 \d+%")


def _tone(freqs, seconds, sr=DSP_SR):
    """Stereo sine mix, e.g. ``[(200, 0.2), (8000, 0.2)]``."""
    t = np.arange(int(round(seconds * sr)), dtype=np.float64) / sr
    mono = np.zeros_like(t)
    for f, a in freqs:
        mono += a * np.sin(2.0 * np.pi * f * t)
    mono = mono.astype(np.float32)
    return np.stack([mono, mono], axis=1)


def _band_energy(mono, f0, bw=25.0, sr=DSP_SR):
    w = np.hanning(len(mono))
    spec = np.fft.rfft(np.asarray(mono, dtype=np.float64) * w)
    fr = np.fft.rfftfreq(len(mono), 1.0 / sr)
    m = (fr >= f0 - bw) & (fr <= f0 + bw)
    return float(np.sum(np.abs(spec[m]) ** 2))


def _rms(x):
    x = np.asarray(x, dtype=np.float64)
    return float(np.sqrt(np.mean(x * x))) if x.size else 0.0


def _reference_ir(sr=DSP_SR):
    """Independent re-implementation of the §8.2 reverb IR (deliberately different code)."""
    total = int(round(1.2 * sr))
    pre = int(round(0.02 * sr))
    n = total - pre
    out = np.zeros((total, 2), dtype=np.float64)
    for c, seed in enumerate((0x4D435631, 0x4D435632)):
        state = seed
        x = np.empty(n, dtype=np.float64)
        for k in range(n):
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= state >> 17
            state ^= (state << 5) & 0xFFFFFFFF
            state &= 0xFFFFFFFF
            noise = (state / 4294967296.0) * 2.0 - 1.0  # [-1, 1)
            x[k] = noise * math.exp(-6.9078 * k / n) * min(1.0, k / (0.005 * sr))
        y = np.empty(n, dtype=np.float64)
        prev = 0.0
        for k in range(n):
            prev = prev + 0.5 * (x[k] - prev)
            y[k] = prev
        y /= math.sqrt(float(np.sum(y * y)))
        out[pre:, c] = y
    return out


_REF_IR = None


def _ref_ir():
    global _REF_IR
    if _REF_IR is None:
        _REF_IR = _reference_ir()
    return _REF_IR


def _reference_shelf(x, gain_db, sr=DSP_SR):
    """Independent time-domain RBJ high-shelf (DF2T, float64; S=1 == Q 0.7071)."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * 3200.0 / sr
    c = math.cos(w0)
    s = math.sin(w0)
    alpha = s / math.sqrt(2.0)
    sa = math.sqrt(a_lin)
    b0 = a_lin * ((a_lin + 1) + (a_lin - 1) * c + 2 * sa * alpha)
    b1 = -2 * a_lin * ((a_lin - 1) + (a_lin + 1) * c)
    b2 = a_lin * ((a_lin + 1) + (a_lin - 1) * c - 2 * sa * alpha)
    a0 = (a_lin + 1) - (a_lin - 1) * c + 2 * sa * alpha
    a1 = 2 * ((a_lin - 1) - (a_lin + 1) * c)
    a2 = (a_lin + 1) - (a_lin - 1) * c - 2 * sa * alpha
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    x = np.asarray(x, dtype=np.float64)
    y = np.empty_like(x)
    s1 = s2 = 0.0
    for i in range(x.size):
        xn = float(x[i])
        yn = b0 * xn + s1
        s1 = b1 * xn - a1 * yn + s2
        s2 = b2 * xn - a2 * yn
        y[i] = yn
    return y


def _reference_track(x, *, gain_db=0.0, pan=0.0, brightness_db=0.0, wet=0.0, n_out=None, sr=DSP_SR):
    """Independent reference chain: shelf -> gain -> equal-power pan -> dry/wet (tail to n_out)."""
    sig = np.array(x, dtype=np.float64, copy=True)
    n = sig.shape[0]
    if brightness_db != 0.0:
        for c in range(2):
            sig[:, c] = _reference_shelf(sig[:, c], brightness_db, sr)
    gain = 10.0 ** (gain_db / 20.0)
    th = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4.0
    gl = min(1.0, math.sqrt(2.0) * math.cos(th))
    gr = min(1.0, math.sqrt(2.0) * math.sin(th))
    sig[:, 0] *= gain * gl
    sig[:, 1] *= gain * gr
    if wet <= 0.0:
        return sig
    out_len = max(n, int(n_out) if n_out is not None else n)
    ir = _ref_ir()
    out = np.zeros((out_len, 2), dtype=np.float64)
    out[:n] = (1.0 - wet) * sig
    for c in range(2):
        m = ir.shape[0]
        size = 1 << int(math.ceil(math.log2(max(2, n + m - 1))))
        conv = np.fft.irfft(np.fft.rfft(sig[:, c], size) * np.fft.rfft(ir[:, c], size), size)
        k = min(out_len, n + m - 1)
        out[:k, c] += wet * conv[:k]
    return out


def _legacy_reference(items, master_db=0.0, sr=DSP_SR):
    """Legacy (v0.1/v0.2) mixing math: decode -> gain -> equal-power pan -> float32 sum -> master."""
    decoded = []
    n = 0
    for path, gain_db, pan, muted in items:
        if muted:
            continue
        data = media.decode_audio(path, sr=sr, channels=2)
        decoded.append((data, gain_db, pan))
        n = max(n, int(data.shape[0]))
    mix = np.zeros((n, 2), dtype=np.float32)
    for data, gain_db, pan in decoded:
        gain = 10.0 ** (gain_db / 20.0)
        th = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4.0
        gl = min(1.0, math.sqrt(2.0) * math.cos(th))
        gr = min(1.0, math.sqrt(2.0) * math.sin(th))
        m = int(data.shape[0])
        mix[:m, 0] += data[:, 0] * np.float32(gain * gl)
        mix[:m, 1] += data[:, 1] * np.float32(gain * gr)
    mg = 10.0 ** (master_db / 20.0)
    if abs(mg - 1.0) > 1e-9:
        mix *= np.float32(mg)
    return mix


class MixerDspTest(H.QATestCase):
    """v0.2.2 mixer DSP (CONTRACT_V2 §8.2): per-track brightness_db high-shelf + wet convolution reverb.

    Synthetic fixtures only (no UVR): files mode + a synthetic tracks-mode project whose stems
    are byte-identical copies of the uploads (so tracks/files outputs must match exactly).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ups = H.WORKSPACE / "uploads"
        cls.ups.mkdir(parents=True, exist_ok=True)

        def write(name, data):
            p = cls.ups / name
            media.write_wav_pcm16(p, data, DSP_SR)
            return p

        cls.f_tone = write("dsp_tone_lo_hi.wav", _tone([(200.0, 0.2), (8000.0, 0.2)], 2.0))
        cls.f_aux = write("dsp_aux_660.wav", _tone([(660.0, 0.25)], 2.0))
        cls.f_lead = write("dsp_lead_440.wav", _tone([(440.0, 0.5)], 2.0))
        cls.f_tone400 = write("dsp_tone_400ms.wav", _tone([(440.0, 0.3)], 0.4))
        imp = np.zeros((2 * DSP_SR, 2), dtype=np.float32)
        imp[0, :] = 0.5
        cls.f_impulse = write("dsp_impulse.wav", imp)
        imp_end = np.zeros((DSP_SR, 2), dtype=np.float32)
        imp_end[-1, :] = 0.5
        cls.f_impulse_end = write("dsp_impulse_end.wav", imp_end)
        # unequal-length fixtures: 1.0 s (0.35 s burst + silence) and 2.0 s low tone
        burst = np.zeros((DSP_SR, 2), dtype=np.float32)
        t_b = np.arange(int(0.35 * DSP_SR), dtype=np.float64) / DSP_SR
        bm = (0.30 * np.sin(2.0 * np.pi * 440.0 * t_b)).astype(np.float32)
        burst[: bm.size, 0] = bm
        burst[: bm.size, 1] = bm
        cls.f_short = write("dsp_short_1s.wav", burst)
        cls.f_long = write("dsp_long_2s.wav", _tone([(200.0, 0.1)], 2.0))
        cls._make_project()
        print(f"\n[setup:dsp] fixtures in {cls.ups}; project={cls.pid} stems={sorted(cls.stems)}", flush=True)

    @classmethod
    def _make_project(cls):
        pid = store.new_id("p")
        pdir = config.PROJECTS_DIR / pid
        (pdir / "original").mkdir(parents=True, exist_ok=True)
        (pdir / "stems").mkdir(parents=True, exist_ok=True)
        project = {
            "id": pid,
            "name": "dsp-synth",
            "created_at": store.now_iso(),
            "updated_at": store.now_iso(),
            "state": "separated",
            "source": {
                "filename": "dsp_lead_440.wav", "rel": "original/dsp_lead_440.wav", "duration": 2.0,
                "sample_rate": DSP_SR, "channels": 2, "format": "wav", "size": 0,
            },
            "options": {},
            "stems": [],
        }
        stems = {}
        for key, src in (
            ("lead", cls.f_lead), ("aux", cls.f_aux), ("tone", cls.f_tone),
            ("impulse", cls.f_impulse), ("short", cls.f_short), ("long", cls.f_long),
        ):
            rel = f"stems/{key}.wav"
            shutil.copy2(src, pdir / rel)  # byte-identical to the uploads
            info = media.probe(pdir / rel)
            stems[key] = store.add_stem(
                project, kind="instrumental" if key == "aux" else "vocals", label=key, rel=rel,
                duration=info["duration"], sample_rate=info["sample_rate"], channels=info["channels"],
            )
        store.save_project(project)
        cls.pid = pid
        cls.pdir = pdir
        cls.stems = stems

    # ------------------------------------------------------------------ helpers
    def _run(self, params, label="dsp:export", timeout=240):
        job = H.run_task(self.api, "export_mix", params, timeout=timeout, label=label)
        self.assertJobDone(job, label=label, log=False)
        res = job["result"]
        self.assertEqual(set(res), {"rel", "path", "duration"}, f"export_mix result structure changed: {res}")
        return job, res, Path(res["path"])

    def _files(self, items, *, fmt="wav", master=0.0, label="dsp:files"):
        return self._run({"files": items, "format": fmt, "master_gain_db": master}, label=label)

    def _tracks(self, items, *, fmt="wav", master=0.0, label="dsp:tracks"):
        return self._run({"project_id": self.pid, "tracks": items, "format": fmt, "master_gain_db": master}, label=label)

    def _file(self, path, **kw):
        return {"path": str(path), **kw}

    def _stem(self, key, **kw):
        return {"stem_id": self.stems[key]["id"], **kw}

    # ------------------------------------------------------------------ T00 recipe units
    def test_00_dsp_recipe_units(self):
        ir = mixer.reverb_ir(DSP_SR)
        self.assertEqual(ir.shape, (52920, 2), "IR total length must be 1.2 s (incl. 20 ms pre-delay)")
        self.assertEqual((int(round(1.2 * DSP_SR)), int(round(0.02 * DSP_SR))), (52920, 882))
        self.assertAlmostEqual(float((ir[:, 0] ** 2).sum()), 1.0, places=9, msg="sum(y^2)=1 left")
        self.assertAlmostEqual(float((ir[:, 1] ** 2).sum()), 1.0, places=9, msg="sum(y^2)=1 right")
        self.assertEqual(float(np.abs(ir[:882]).max()), 0.0, "first 20 ms must be pre-delay zeros")
        self.assertGreater(float(np.abs(ir[882:]).max()), 1e-3)
        self.assertFalse(np.array_equal(ir[:, 0], ir[:, 1]), "L/R IR must differ (different seeds)")
        ref = _ref_ir()
        self.assertLess(float(np.abs(ir - ref).max()), 1e-12, "module IR must match the independent recipe")
        tail = ir[882:, 0]
        half = tail.size // 2
        self.assertGreater(float((tail[:half] ** 2).sum()), 50.0 * float((tail[half:] ** 2).sum()),
                           "IR should decay strongly (-60 dB envelope)")
        # high-shelf coefficients: 0 dB identity; DC unity; Nyquist = +12 dB amplitude; 3200 Hz ~ half gain
        b0, a0 = mixer.highshelf_coefficients(0.0)
        self.assertTrue(np.allclose(b0, a0, atol=1e-12), "0 dB high-shelf must be the identity")
        b, a = mixer.highshelf_coefficients(12.0)
        dc = (b[0] + b[1] + b[2]) / (1.0 + a[1] + a[2])
        ny = (b[0] - b[1] + b[2]) / (1.0 - a[1] + a[2])
        self.assertAlmostEqual(dc, 1.0, delta=1e-9)
        self.assertAlmostEqual(ny, 10.0 ** (12.0 / 20.0), delta=1e-6)
        z = np.exp(-1j * 2 * math.pi * 3200.0 / DSP_SR)
        h = (b[0] + b[1] * z + b[2] * z * z) / (1.0 + a[1] * z + a[2] * z * z)
        self.assertAlmostEqual(20 * math.log10(abs(h)), 6.0, delta=0.05)
        # cached FIR kernel == recursive biquad impulse response
        k = np.asarray(mixer.highshelf_kernel(6.0), dtype=np.float64)
        ref_k = _reference_shelf(np.eye(1, 4096)[0], 6.0)
        self.assertLess(float(np.abs(k - ref_k).max()), 1e-12)

    # ------------------------------------------------------------------ T01 default / 0 bit-identical
    def test_01_default_and_zero_bit_identical(self):
        # ---- files mode: legacy formula reference
        items = [
            {"path": str(self.f_lead), "gain_db": -1.5, "pan": -0.4},
            {"path": str(self.f_aux), "gain_db": 2.0, "pan": 0.3},
        ]
        legacy = _legacy_reference([(self.f_lead, -1.5, -0.4, False), (self.f_aux, 2.0, 0.3, False)], master_db=-0.7)
        legacy_path = self.ups / "_expected_legacy_files.wav"
        media.write_wav_pcm16(legacy_path, legacy, DSP_SR)
        expected_sha = sha(legacy_path)
        job, res, out = self._files(items, master=-0.7, label="dsp:files_default")
        self.assertEqual(sha(out), expected_sha, "files mode: omitted brightness/wet must be bit-identical to legacy mix")
        self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
        self.assertAlmostEqual(H.duration(out), 2.0, delta=0.01)
        info = H.ffprobe(out)
        self.assertEqual((info.get("sample_rate"), info.get("channels"), info.get("bits_per_sample")), (44100, 2, 16))
        self.assertFalse(str(out.resolve()).startswith(str(self.pdir.resolve())), "files mode export leaked into project dir")
        # explicit 0 / 0.0 / "0" / null -> identical bytes
        variants = [
            [dict(items[0], brightness_db=0, wet=0), dict(items[1], brightness_db=0.0, wet=0.0)],
            [dict(items[0], brightness_db=None, wet=None), dict(items[1], brightness_db=None, wet=None)],
            [dict(items[0], brightness_db="0", wet="0"), dict(items[1], brightness_db="0.0", wet="0")],
        ]
        for i, variant in enumerate(variants):
            _, _, out_i = self._files(variant, master=-0.7, label=f"dsp:files_zero_{i}")
            self.assertEqual(sha(out_i), expected_sha, f"files mode variant {i}: explicit 0/null/string 0 must equal legacy bytes")
        _, _, out_rep = self._files(items, master=-0.7, label="dsp:files_repeat")
        self.assertEqual(sha(out_rep), expected_sha, "repeated default export must be deterministic")
        log_txt = "\n".join(job.get("log") or [])
        self.assertIn("透亮度 +0.0 dB，干湿度 0%", log_txt, "default tracks must still log tone fields")
        self.assertEqual(len(DSP_LOG_RE.findall(log_txt)), 2, f"one tone log line per audible track:\n{log_txt}")
        self.assertFalse(any("DSP：" in ln for ln in (job.get("log") or [])), "no DSP stage log when all tracks are 0/0")

        # ---- tracks mode: same params on stems (byte-identical copies of uploads)
        lead_path = self.pdir / self.stems["lead"]["rel"]
        aux_path = self.pdir / self.stems["aux"]["rel"]
        legacy_t = _legacy_reference([(lead_path, -1.5, -0.4, False), (aux_path, 2.0, 0.3, False)], master_db=-0.7)
        legacy_t_path = self.ups / "_expected_legacy_tracks.wav"
        media.write_wav_pcm16(legacy_t_path, legacy_t, DSP_SR)
        expected_t = sha(legacy_t_path)
        tracks = [
            {"stem_id": self.stems["lead"]["id"], "gain_db": -1.5, "pan": -0.4},
            {"stem_id": self.stems["aux"]["id"], "gain_db": 2.0, "pan": 0.3},
        ]
        job_t, res_t, out_t = self._tracks(tracks, master=-0.7, label="dsp:tracks_default")
        self.assertEqual(sha(out_t), expected_t, "tracks mode: omitted brightness/wet must be bit-identical to legacy mix")
        self.assertTrue(res_t["rel"].startswith("exports/"), f"tracks rel: {res_t['rel']}")
        self.assertEqual(out_t.resolve(), (self.pdir / res_t["rel"]).resolve(), "tracks mode export must stay under <project>/exports")
        tracks0 = [dict(tracks[0], brightness_db=0, wet=0), dict(tracks[1], brightness_db=0.0, wet=None)]
        _, _, out_t0 = self._tracks(tracks0, master=-0.7, label="dsp:tracks_zero")
        self.assertEqual(sha(out_t0), expected_t, "tracks mode: explicit 0/null must equal legacy bytes")
        # muted track with DSP fields is skipped entirely (no audio, no tone log line)
        jobm, _, out_m = self._tracks(
            [dict(tracks[0]), dict(tracks[1], muted=True, brightness_db=9.0, wet=0.9)], master=0.0, label="dsp:tracks_muted")
        job_solo, _, out_s = self._tracks([dict(tracks[0])], master=0.0, label="dsp:tracks_solo")
        self.assertEqual(sha(out_m), sha(out_s), "muted track (even with DSP fields) must not affect the mix")
        log_m = "\n".join(jobm.get("log") or [])
        self.assertEqual(len(DSP_LOG_RE.findall(log_m)), 1, "muted track must not emit a tone log line")
        self.assertNotIn("音轨「aux」", log_m)

    # ------------------------------------------------------------------ T02 brightness high-shelf
    def test_02_brightness_shelf_energy_tracks_and_files(self):
        e0 = None
        ratios = {}
        jobs = {}
        for bright in (0.0, 12.0, 6.0, -6.0, -12.0):
            job, res, out = self._files([self._file(self.f_tone, brightness_db=bright)], label=f"dsp:bright_{bright:+.0f}")
            jobs[bright] = job
            data, sr = H.read_audio(out)
            self.assertEqual(sr, 44100)
            self.assertEqual(data.shape, (2 * DSP_SR, 2))
            self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
            hi = _band_energy(data[:, 0], 8000.0)
            low = _band_energy(data[:, 0], 200.0)
            if e0 is None:
                e0 = (hi, low)
            ratios[bright] = (hi / e0[0], low / e0[1])
            log_txt = "\n".join(job.get("log") or [])
            self.assertIn(f"透亮度 {bright:+.1f} dB", log_txt, f"log should show effective brightness {bright:+.1f} dB")
            self.assertIn("干湿度 0%", log_txt)
            self.assertRegex(log_txt, DSP_LOG_RE)
            if bright != 0.0:
                self.assertTrue(any("DSP：" in ln for ln in (job.get("log") or [])), "DSP summary log expected when brightness != 0")
        # 3200 Hz high-shelf gains: +12 -> +11.73 dB @ 8k, +6 -> +5.89, -6 -> -5.89, -12 -> -11.73 (power ratios)
        bounds = {12.0: (11.0, 19.0), 6.0: (3.3, 4.6), -6.0: (0.21, 0.31), -12.0: (0.05, 0.085)}
        for bright, (lo, hi) in bounds.items():
            r_hi, r_lo = ratios[bright]
            self.assertTrue(lo <= r_hi <= hi, f"brightness {bright:+.1f}: 8 kHz energy ratio {r_hi:.3f} not in [{lo}, {hi}]")
            self.assertAlmostEqual(r_lo, 1.0, delta=0.03, msg=f"brightness {bright:+.1f} must not change 200 Hz band")
        self.assertGreater(ratios[12.0][0] / ratios[-12.0][0], 100.0, "+12 vs -12 high-band energy ratio should be > 100x")
        # tracks mode: same tone stem -> same high-band ratios
        _, _, out_p = self._tracks([self._stem("tone", brightness_db=12.0)], label="dsp:tracks_bright+12")
        _, _, out_0 = self._tracks([self._stem("tone", brightness_db=0.0)], label="dsp:tracks_bright0")
        _, _, out_m = self._tracks([self._stem("tone", brightness_db=-12.0)], label="dsp:tracks_bright-12")
        dp, _ = H.read_audio(out_p)
        d0, _ = H.read_audio(out_0)
        dm, _ = H.read_audio(out_m)
        rp = _band_energy(dp[:, 0], 8000.0) / _band_energy(d0[:, 0], 8000.0)
        rm = _band_energy(dm[:, 0], 8000.0) / _band_energy(d0[:, 0], 8000.0)
        self.assertTrue(11.0 <= rp <= 19.0, f"tracks +12 high-band ratio {rp:.3f}")
        self.assertTrue(0.05 <= rm <= 0.085, f"tracks -12 high-band ratio {rm:.3f}")
        self.assertAlmostEqual(_band_energy(dp[:, 0], 200.0) / _band_energy(d0[:, 0], 200.0), 1.0, delta=0.03)

    # ------------------------------------------------------------------ T03 wet reverb / dry-wet / tail
    def test_03_wet_reverb_dry_wet_and_tail(self):
        ir = _ref_ir()
        # --- impulse at sample 0 in a 2.0 s track: wet=0 / 0.5 / 1
        _, _, out0 = self._files([self._file(self.f_impulse, wet=0.0)], label="dsp:wet_0")
        d0, _ = H.read_audio(out0)
        self.assertAlmostEqual(float(d0[0, 0]), 0.5, delta=1e-4)
        self.assertLess(float(np.abs(d0[1:]).max()), 1e-6, "wet=0 must remain a pure dry impulse")
        _, _, out1 = self._files([self._file(self.f_impulse, wet=1.0)], label="dsp:wet_1")
        d1, _ = H.read_audio(out1)
        exp1 = 0.5 * ir
        self.assertLess(float(np.abs(d1[: len(ir)] - exp1).max()), 2e-4, "wet=1 impulse must equal 0.5*IR (int16 tolerance)")
        self.assertLess(float(np.abs(d1[len(ir):]).max()), 1e-6, "wet tail must end after the 1.2 s IR")
        self.assertLess(float(np.abs(d1[:882]).max()), 1e-5, "pre-delay: first 20 ms silent for wet=1")
        self.assertAlmostEqual(float((d1[:, 0] ** 2).sum()), 0.25, delta=0.002, msg="wet=1 per-channel energy = 0.5^2 * unit-energy IR")
        self.assertAlmostEqual(float((d1 ** 2).sum()), 0.5, delta=0.004, msg="wet=1 total energy (both channels) = 2 * 0.5^2")
        _, _, out5 = self._files([self._file(self.f_impulse, wet=0.5)], label="dsp:wet_05")
        d5, _ = H.read_audio(out5)
        exp5 = 0.25 * ir.copy()
        exp5[0, :] += 0.25  # dry impulse (1-wet)*0.5 at n=0; IR[0]=0 (pre-delay)
        self.assertLess(float(np.abs(d5[: len(ir)] - exp5).max()), 2e-4, "wet=0.5 impulse = dry delta + 0.25*IR")
        self.assertAlmostEqual(float(d5[0, 0]), 0.25, delta=1e-4, msg="dry gain must be (1-wet)*0.5 = 0.25")
        self.assertLess(float(np.abs(d5[1:882]).max()), 1e-6, "pre-delay region before first reflection")
        dry_e = float((d5[:882, 0] ** 2).sum())
        wet_e = float((d5[882:, 0] ** 2).sum())
        self.assertAlmostEqual(dry_e, 0.0625, delta=0.002, msg="dry energy (1-wet)^2 * 0.5^2")
        self.assertAlmostEqual(wet_e, 0.0625, delta=0.002, msg="wet tail energy wet^2 * 0.5^2")
        self.assertAlmostEqual(float((d5[:, 0] ** 2).sum()), 0.125, delta=0.003, msg="per-channel dry+wet energy = 0.0625+0.0625")
        self.assertAlmostEqual(float((d5 ** 2).sum()), 0.25, delta=0.005, msg="total dry+wet energy (both channels) = 2 * 0.125")
        lin = 0.5 * d0 + 0.5 * d1
        self.assertLess(float(np.abs(d5 - lin).max()), 2e-4, "dry/wet must be linear: (1-wet)*dry + wet*wet")
        # --- impulse at the last sample of a 1.0 s file: duration unchanged, tail truncated at track end
        _, rend, out_end = self._files([self._file(self.f_impulse_end, wet=0.5)], label="dsp:wet_tail_truncate")
        dend, _ = H.read_audio(out_end)
        self.assertEqual(dend.shape, (DSP_SR, 2), "reverb tail must not extend the export duration")
        self.assertAlmostEqual(rend["duration"], 1.0, delta=0.01)
        self.assertAlmostEqual(float(dend[-1, 0]), 0.25, delta=1e-4, msg="dry part at last sample = (1-wet)*0.5")
        self.assertLess(float(np.abs(dend[:-1]).max()), 1e-6, "wet tail beyond the total duration is dropped")
        self.assertAlmostEqual(float((dend[:, 0] ** 2).sum()), 0.0625, delta=0.002, msg="only dry impulse remains (tail truncated)")
        self.assertAlmostEqual(float((dend ** 2).sum()), 0.125, delta=0.004, msg="total energy (both channels) = 2 * 0.25^2")
        # --- gain & pan come before dry/wet: impulse + wet=0.5 + gain -6 + pan -1
        _, _, out_gp = self._files([self._file(self.f_impulse, gain_db=-6.0, pan=-1.0, wet=0.5)], label="dsp:wet_gain_pan")
        dgp, _ = H.read_audio(out_gp)
        g6 = 10.0 ** (-6.0 / 20.0)
        self.assertAlmostEqual(float(dgp[0, 0]), 0.25 * g6, delta=2e-4, msg="dry impulse includes gain, left channel")
        self.assertLess(float(np.abs(dgp[:, 1]).max()), 1e-5, "pan=-1: right channel (dry+wet) must be silent")
        exp_gp = 0.25 * g6 * ir[:, 0].copy()
        exp_gp[0] += 0.25 * g6  # dry delta + wet*IR[0]=0
        self.assertLess(float(np.abs(dgp[: len(ir), 0] - exp_gp).max()), 3e-4, "wet tail includes gain/pan")
        # --- UNEQUAL track lengths: 1.0 s short track (wet=1) + 2.0 s long track (dry)
        #     Reverb tail rings from the short track to the end of the total mix (2.0 s), like Web Audio preview.
        _, ru, out_u = self._files(
            [self._file(self.f_short, wet=1.0), self._file(self.f_long, gain_db=0.0)], label="dsp:tail_to_total_files")
        du, _ = H.read_audio(out_u)
        self.assertEqual(du.shape, (2 * DSP_SR, 2), "mix length = longest track (2.0 s)")
        self.assertAlmostEqual(ru["duration"], 2.0, delta=0.01)
        short_x = media.decode_audio(self.f_short, sr=DSP_SR, channels=2)
        long_x = media.decode_audio(self.f_long, sr=DSP_SR, channels=2)
        ref_u = _reference_track(short_x, wet=1.0, n_out=2 * DSP_SR)
        ref_u[: len(long_x)] += long_x
        self.assertLess(float(np.abs(du - ref_u).max()), 8e-4,
                        "unequal-length mix must match reference with the wet tail running to total duration")
        tail_only_ref = ref_u[DSP_SR:] - long_x[DSP_SR:]  # short track's reverb tail during 1.0-2.0 s
        self.assertGreater(_rms(tail_only_ref), 5e-4, "reference should have measurable reverb tail in 1.0-2.0 s")
        tail_only_out = du[DSP_SR:] - long_x[DSP_SR:]
        self.assertGreater(_rms(tail_only_out), 5e-4, "1.0-2.0 s region must contain the short track's reverb tail (not dropped)")
        self.assertLess(float(np.abs(tail_only_out - tail_only_ref).max()), 8e-4)
        # tracks mode: identical fixtures as stems -> identical bytes to files mode
        _, _, out_ut = self._tracks(
            [self._stem("short", wet=1.0), self._stem("long", gain_db=0.0)], label="dsp:tail_to_total_tracks")
        self.assertEqual(sha(out_ut), sha(out_u), "tracks/files modes must agree (incl. tail-to-total-duration)")
        # --- independent combined reference: shelf(+6) + gain(-3) + pan(-0.4) + wet(0.5) on a 0.4 s tone
        tone_x = media.decode_audio(self.f_tone400, sr=DSP_SR, channels=2)
        args = dict(gain_db=-3.0, pan=-0.4, brightness_db=6.0, wet=0.5)
        ref = _reference_track(tone_x, n_out=tone_x.shape[0], **args)
        _, _, out_ref = self._files([self._file(self.f_tone400, **args)], label="dsp:combined_reference")
        dref, _ = H.read_audio(out_ref)
        self.assertLess(float(np.abs(dref - ref).max()), 1e-3, "combined shelf+gain+pan+wet must match independent reference chain")
        # tracks mode combined: 'tone' (2.0 s) with brightness +6, wet 0.4, gain -2, pan +0.3
        tone2_x = media.decode_audio(self.f_tone, sr=DSP_SR, channels=2)
        args2 = dict(gain_db=-2.0, pan=0.3, brightness_db=6.0, wet=0.4)
        ref2 = _reference_track(tone2_x, n_out=tone2_x.shape[0], **args2)
        _, _, out_ref2 = self._tracks([self._stem("tone", **args2)], label="dsp:tracks_combined_reference")
        dref2, _ = H.read_audio(out_ref2)
        self.assertLess(float(np.abs(dref2 - ref2).max()), 1e-3, "tracks mode combined DSP must match independent reference chain")

    # ------------------------------------------------------------------ T04 clamp / errors / logs
    def test_04_clamp_errors_and_logs(self):
        # clamp: out-of-range numeric values are clamped (no error) and produce the same bytes as the bound
        clamp_pairs = [
            ({"brightness_db": 99}, {"brightness_db": 12}, "brightness upper"),
            ({"brightness_db": -99}, {"brightness_db": -12}, "brightness lower"),
            ({"wet": 5}, {"wet": 1}, "wet upper"),
            ({"wet": -3}, {"wet": 0}, "wet lower"),
        ]
        for a, b, label in clamp_pairs:
            _, _, pa = self._files([self._file(self.f_tone, **a)], label="dsp:clamp_a")
            _, _, pb = self._files([self._file(self.f_tone, **b)], label="dsp:clamp_b")
            self.assertEqual(sha(pa), sha(pb), f"clamp {label}: {a} should equal {b}")
        # clamped effective values appear in the log
        job, _, _ = self._files([self._file(self.f_tone, brightness_db=99, wet=5)], label="dsp:clamp_log_hi")
        line = next(ln for ln in (job.get("log") or []) if "音轨「" in ln and "透亮度" in ln)
        self.assertIn("透亮度 +12.0 dB，干湿度 100%", line)
        self.assertRegex(line, DSP_LOG_RE)
        job, _, _ = self._files([self._file(self.f_tone, brightness_db=-99, wet=-3)], label="dsp:clamp_log_lo")
        line = next(ln for ln in (job.get("log") or []) if "音轨「" in ln and "透亮度" in ln)
        self.assertIn("透亮度 -12.0 dB，干湿度 0%", line)
        # numeric strings accepted (consistent with gain_db/pan)
        _, _, p_str = self._files([self._file(self.f_tone, brightness_db="6", wet="0.5")], label="dsp:numstr")
        _, _, p_num = self._files([self._file(self.f_tone, brightness_db=6.0, wet=0.5)], label="dsp:num")
        self.assertEqual(sha(p_str), sha(p_num), "numeric strings should behave like numbers")
        # illegal values -> readable Chinese error, for both files and tracks modes, no output written
        bads = [
            ("brightness_db", "loud", ["brightness_db", "必须是数字"]),
            ("wet", "abc", ["wet", "必须是数字"]),
            ("brightness_db", True, ["brightness_db", "必须是数字"]),
            ("wet", False, ["wet", "必须是数字"]),
            ("brightness_db", float("nan"), ["brightness_db", "有限数字"]),
            ("wet", float("inf"), ["wet", "有限数字"]),
            ("brightness_db", [], ["brightness_db", "必须是数字"]),
        ]
        for key, val, kws in bads:
            for mode in ("files", "tracks"):
                params = (
                    {"files": [{"path": str(self.f_tone), key: val}], "format": "wav"}
                    if mode == "files"
                    else {"project_id": self.pid, "tracks": [{"stem_id": self.stems["tone"]["id"], key: val}], "format": "wav"}
                )
                job = H.run_task(self.api, "export_mix", params, timeout=120, label=f"dsp:err_{mode}")
                self.assertJobError(job, log=False)
                err = job.get("error") or ""
                self.assertIn("参数无效", err, f"{mode} {key}={val!r}: {err}")
                self.assertTrue(all(k in err for k in kws), f"{mode} {key}={val!r} error not readable: {err}")
                self.assertIn("第 1 条音轨", err)
        # invalid value on a muted track is still validated (same as gain_db/pan)
        job = H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.f_tone), "muted": True, "wet": "bad"}], "format": "wav"}, timeout=120, label="dsp:err_muted")
        self.assertJobError(job, log=False)
        self.assertIn("wet", job.get("error") or "")
        # logs: one tone line per audible track, muted not logged, DSP summary, result structure unchanged
        job, res, _ = self._files([
            self._file(self.f_tone, brightness_db=6, wet=0.5),
            self._file(self.f_aux, muted=True),
            self._file(self.f_lead, wet=1.0),
        ], label="dsp:logs")
        logs = job.get("log") or []
        tone_lines = [ln for ln in logs if "音轨「" in ln and "透亮度" in ln]
        self.assertEqual(len(tone_lines), 2, f"expected 2 tone log lines, got: {tone_lines}")
        self.assertTrue(all(DSP_LOG_RE.search(ln) for ln in tone_lines))
        self.assertTrue(any("干湿度 50%" in ln for ln in tone_lines))
        self.assertTrue(any("干湿度 100%" in ln for ln in tone_lines))
        self.assertNotIn("dsp_aux_660.wav", "\n".join(tone_lines), "muted track must not be logged as a mixed track")
        self.assertTrue(any("DSP：" in ln for ln in logs), "DSP summary log expected")
        self.assertEqual(set(res), {"rel", "path", "duration"})

    # ------------------------------------------------------------------ T05 modes / mp3 / sources untouched
    def test_05_tracks_files_modes_mp3_and_side_effects(self):
        tracks = [
            {"stem_id": self.stems["lead"]["id"], "gain_db": -2.0, "pan": -0.3, "brightness_db": 6.0, "wet": 0.3},
            {"stem_id": self.stems["aux"]["id"], "gain_db": 1.0, "pan": 0.2, "brightness_db": -3.0, "wet": 0.6},
        ]
        files = [
            {"path": str(self.f_lead), "gain_db": -2.0, "pan": -0.3, "brightness_db": 6.0, "wet": 0.3},
            {"path": str(self.f_aux), "gain_db": 1.0, "pan": 0.2, "brightness_db": -3.0, "wet": 0.6},
        ]
        stem_hashes = {k: sha(self.pdir / s["rel"]) for k, s in self.stems.items()}
        file_hashes = {p.name: sha(p) for p in (self.f_lead, self.f_aux)}
        job_t, res_t, out_t = self._tracks(tracks, master=-1.0, label="dsp:tracks_both")
        info = H.ffprobe(out_t)
        self.assertEqual((info.get("sample_rate"), info.get("channels"), info.get("bits_per_sample")), (44100, 2, 16))
        self.assertAlmostEqual(res_t["duration"], 2.0, delta=0.01)
        self.assertAlmostEqual(info["duration"], 2.0, delta=0.02)
        self.assertTrue(res_t["rel"].startswith("exports/"))
        self.assertEqual(out_t.resolve(), (self.pdir / res_t["rel"]).resolve())
        self.assertGreater(H.audio_stats(out_t)["rms"], 0.01)
        # same sources/params in files mode -> identical bytes (stems are byte-identical copies)
        job_f, res_f, out_f = self._files(files, master=-1.0, label="dsp:files_both")
        self.assertEqual(sha(out_t), sha(out_f), "tracks/files modes must produce identical bytes for identical sources & params")
        # DSP actually changed the audio vs. the same mix without tone/reverb fields
        tracks_plain = [{"stem_id": t["stem_id"], "gain_db": t["gain_db"], "pan": t["pan"]} for t in tracks]
        _, _, out_plain = self._tracks(tracks_plain, master=-1.0, label="dsp:tracks_plain")
        self.assertNotEqual(sha(out_t), sha(out_plain), "brightness/wet must change the exported audio")
        # sources untouched
        for k, s in self.stems.items():
            self.assertEqual(sha(self.pdir / s["rel"]), stem_hashes[k], f"tracks mode modified stem {k}")
        for p in (self.f_lead, self.f_aux):
            self.assertEqual(sha(p), file_hashes[p.name], f"files mode modified source {p.name}")
        # files mode mp3 export with DSP
        _, res_m, out_m = self._files(files, fmt="mp3", master=-1.0, label="dsp:files_mp3")
        info_m = H.ffprobe(out_m)
        self.assertEqual(info_m.get("codec_name"), "mp3")
        self.assertTrue(res_m["rel"].endswith(".mp3"))
        self.assertTrue(out_m.resolve() == (H.WORKSPACE / res_m["rel"]).resolve())
        self.assertAlmostEqual(res_m["duration"], 2.0, delta=0.01)
        self.assertAlmostEqual(info_m["duration"], 2.0, delta=0.35)
        self.assertGreater(H.audio_stats(out_m)["rms"], 0.01)
        # mp3 input with DSP (files mode)
        mp3_in = self.ups / "dsp_tone_in.mp3"
        media.encode_mp3(self.f_tone, mp3_in, "192k")
        _, res_mi, out_mi = self._files([self._file(mp3_in, brightness_db=6.0, wet=0.4)], fmt="mp3", label="dsp:mp3_in")
        info_mi = H.ffprobe(out_mi)
        self.assertEqual(info_mi.get("codec_name"), "mp3")
        self.assertAlmostEqual(info_mi["duration"], 2.0, delta=0.2)
        self.assertGreater(H.audio_stats(out_mi)["rms"], 0.01)
        self.assertAlmostEqual(res_mi["duration"], 2.0, delta=0.02)

    # ------------------------------------------------------------------ T06 performance
    def test_06_performance_3min_stereo(self):
        big = self.ups / "dsp_big_180s.wav"
        if not big.is_file():
            rng = np.random.default_rng(20261228)
            n = 180 * DSP_SR
            t = np.arange(n, dtype=np.float64) / DSP_SR
            mono = 0.12 * np.sin(2 * np.pi * 220.0 * t) + 0.08 * np.sin(2 * np.pi * 6000.0 * t) + 0.03 * rng.standard_normal(n)
            data = np.stack([mono, mono], axis=1).astype(np.float32)
            media.write_wav_pcm16(big, data, DSP_SR)
        t0 = time.perf_counter()
        job, res, out = self._files(
            [self._file(big, brightness_db=6.0, wet=0.4)], label="dsp:perf_3min")
        elapsed = time.perf_counter() - t0
        info = H.ffprobe(out)
        self.assertAlmostEqual(res["duration"], 180.0, delta=0.05)
        self.assertAlmostEqual(info["duration"], 180.0, delta=0.15)
        self.assertEqual((info.get("sample_rate"), info.get("channels")), (44100, 2))
        self.assertLess(elapsed, 10.0, f"3 min stereo track with brightness+wet must export in < 10 s (got {elapsed:.2f}s)")
        dsp_logs = [ln for ln in (job.get("log") or []) if "DSP 音轨" in ln]
        self.assertTrue(dsp_logs, f"DSP timing log expected: {(job.get('log') or [])[-6:]}")
        self.assertRegex("\n".join(job.get("log") or []), DSP_LOG_RE)
        H.record_timing("export_mix_dsp_3min_stereo", {
            "elapsed_s": round(elapsed, 2), "audio_seconds": 180.0,
            "brightness_db": 6.0, "wet": 0.4, "dsp_log": dsp_logs[-1],
        })
        print(f"\n[evidence] 3min stereo DSP export: brightness +6 dB, wet 40%, elapsed={elapsed:.2f}s (incl. decode+encode); {dsp_logs[-1]}", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
