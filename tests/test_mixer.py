"""F. Mixer export tests: WAV format/duration/gain/pan/mute/master, mp3, errors, paths.

v0.2.2 (CONTRACT_V2 §8.2): ``MixerDspTest`` covers per-track brightness_db (RBJ high-shelf
3200 Hz) and wet (deterministic convolution reverb), with an independent numpy reference
implementation of the contract recipe (no UVR needed).

v0.2.5 (CONTRACT_V2 §12): ``MixerGainRangeTest`` verifies the ±24 dB gain range for
``gain_db`` / ``master_gain_db`` (gain law 10^(dB/20), clamp, 0 dB bit-identical, hard
clipping ±1 + warning, logs, tracks/files SHA).

v0.2.3b (CONTRACT_V2 §9.3): ``MixerEqTest`` covers the shared ``backend/dsp_eq.py`` toolkit
and the per-track 10-band graphic EQ (``eq_bands_db``: RBJ peaking Q=1.41 at
32/64/125/250/500/1k/2k/4k/8k/16k Hz), the adaptive FIR kernels / merged cascade,
the 「清晰去闷」preset, and the de_muffle chain (§9.4) that rvc reuses from the same helpers.
The legacy 3-band fields (eq_low_db/eq_mid_db/eq_high_db) are deprecated and ignored.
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
from backend import config, dsp_eq, media, mixer, store  # noqa: E402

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


# =========================================================================== v0.2.3b 10-band graphic EQ
REF_Q = 1.41  # independent reference Q for the 10-band graphic EQ (CONTRACT_V2 §9.3)
REF_LABELS = ("32Hz", "64Hz", "125Hz", "250Hz", "500Hz", "1kHz", "2kHz", "4kHz", "8kHz", "16kHz")


def _ref_rbj(kind, freq, gain_db=0.0, q=None, sr=DSP_SR):
    """Independent RBJ coefficients for the test reference (cookbook formulas, not dsp_eq)."""
    w0 = 2.0 * math.pi * freq / sr
    c = math.cos(w0)
    s = math.sin(w0)
    if kind in ("lowshelf", "highshelf"):
        A = 10.0 ** (gain_db / 40.0)
        alpha = s / math.sqrt(2.0)  # S = 1
        sa = math.sqrt(A)
        if kind == "highshelf":
            b0 = A * ((A + 1) + (A - 1) * c + 2 * sa * alpha)
            b1 = -2 * A * ((A - 1) + (A + 1) * c)
            b2 = A * ((A + 1) + (A - 1) * c - 2 * sa * alpha)
            a0 = (A + 1) - (A - 1) * c + 2 * sa * alpha
            a1 = 2 * ((A - 1) - (A + 1) * c)
            a2 = (A + 1) - (A - 1) * c - 2 * sa * alpha
        else:
            b0 = A * ((A + 1) - (A - 1) * c + 2 * sa * alpha)
            b1 = 2 * A * ((A - 1) - (A + 1) * c)
            b2 = A * ((A + 1) - (A - 1) * c - 2 * sa * alpha)
            a0 = (A + 1) + (A - 1) * c + 2 * sa * alpha
            a1 = -2 * ((A - 1) + (A + 1) * c)
            a2 = (A + 1) + (A - 1) * c - 2 * sa * alpha
    elif kind == "peaking":
        A = 10.0 ** (gain_db / 40.0)
        qq = 1.0 if q is None else q
        alpha = s / (2.0 * qq)
        b0 = 1 + alpha * A
        b1 = -2 * c
        b2 = 1 - alpha * A
        a0 = 1 + alpha / A
        a1 = -2 * c
        a2 = 1 - alpha / A
    elif kind == "highpass":
        qq = 0.7071 if q is None else q
        alpha = s / (2.0 * qq)
        b0 = (1 + c) / 2
        b1 = -(1 + c)
        b2 = (1 + c) / 2
        a0 = 1 + alpha
        a1 = -2 * c
        a2 = 1 - alpha
    elif kind == "lowpass":
        qq = 0.7071 if q is None else q
        alpha = s / (2.0 * qq)
        b0 = (1 - c) / 2
        b1 = 1 - c
        b2 = (1 - c) / 2
        a0 = 1 + alpha
        a1 = -2 * c
        a2 = 1 - alpha
    else:
        raise ValueError(kind)
    return (b0 / a0, b1 / a0, b2 / a0), (1.0, a1 / a0, a2 / a0)


def _ref_filter_td(x, kind, freq, gain_db=0.0, q=None, sr=DSP_SR):
    """Independent time-domain DF2T biquad (float64) for reference comparisons."""
    b, a = _ref_rbj(kind, freq, gain_db, q, sr)
    x = np.asarray(x, dtype=np.float64)
    y = np.empty_like(x)
    s1 = s2 = 0.0
    for i in range(x.size):
        xn = float(x[i])
        yn = b[0] * xn + s1
        s1 = b[1] * xn - a[1] * yn + s2
        s2 = b[2] * xn - a[2] * yn
        y[i] = yn
    return y


def _ref_response_db(stages, freqs, sr=DSP_SR):
    """Independent RBJ frequency response in dB for ``[(kind, freq, gain, q), ...]``."""
    f = np.atleast_1d(np.asarray(freqs, dtype=np.float64))
    z = np.exp(-1j * 2.0 * np.pi * f / sr)
    z2 = z * z
    h = np.ones(f.shape, dtype=np.complex128)
    for kind, freq, gain, q in stages:
        b, a = _ref_rbj(kind, freq, gain, q, sr)
        h *= (b[0] + b[1] * z + b[2] * z * z) / (1.0 + a[1] * z + a[2] * z * z)
    return 20.0 * np.log10(np.abs(h))


def _bands_stages(bands):
    """Independent reference stages for a 10-band gain list: [(peaking, f, g, 1.41), ...]."""
    return [
        ("peaking", float(f), float(g), REF_Q)
        for f, g in zip(dsp_eq.GRAPHIC_EQ_FREQS, bands)
        if float(g) != 0.0
    ]


def _reference_full_track(x, *, eq_stages=(), brightness_db=0.0, wet=0.0, gain_db=0.0, pan=0.0, n_out=None, sr=DSP_SR):
    """Independent reference: EQ stages -> 3200 shelf -> gain -> pan -> dry/wet (2-D stereo input)."""
    sig = np.array(x, dtype=np.float64, copy=True)
    n = sig.shape[0]
    for kind, freq, gain, q in eq_stages:
        for c in range(sig.shape[1]):
            sig[:, c] = _ref_filter_td(sig[:, c], kind, freq, gain, q, sr)
    if brightness_db != 0.0:
        for c in range(sig.shape[1]):
            sig[:, c] = _ref_filter_td(sig[:, c], "highshelf", 3200.0, brightness_db, None, sr)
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


def _tone_energy(sig, f0, bw=12.0, sr=DSP_SR):
    sig = np.asarray(sig, dtype=np.float64)
    w = np.hanning(len(sig))
    spec = np.fft.rfft(sig * w)
    fr = np.fft.rfftfreq(len(sig), 1.0 / sr)
    m = (fr >= f0 - bw) & (fr <= f0 + bw)
    return float(np.sum(np.abs(spec[m]) ** 2))


def _gain_db(after, before, f0, bw=12.0):
    return 10.0 * math.log10(max(_tone_energy(after, f0, bw), 1e-30) / max(_tone_energy(before, f0, bw), 1e-30))


_LABEL_PAT = "|".join(re.escape(x) for x in REF_LABELS)
EQ_LOG_RE = re.compile(
    rf"EQ 10段 (?:{_LABEL_PAT}) [+-]\d+\.\d(?:/(?:{_LABEL_PAT}) [+-]\d+\.\d)* dB"
)


class MixerEqTest(H.QATestCase):
    """v0.2.3b 10-band graphic EQ (CONTRACT_V2 §9.3) + shared ``backend/dsp_eq.py`` (de_muffle §9.4).

    Synthetic fixtures (no UVR): 10-band multi-tone probe (32..16k Hz), stereo noise for the
    combined-chain reference, 500 Hz tone for log tests, and a synthetic tracks-mode project
    whose stems are byte-identical copies of the uploads.
    """

    EQ_FREQS = np.asarray(dsp_eq.GRAPHIC_EQ_FREQS, dtype=np.float64)  # 10 centre frequencies
    DE_FREQS = np.array([60.0, 250.0, 3500.0, 12000.0])
    TONE_AMP = 0.05
    SL = slice(int(0.25 * DSP_SR), None)  # skip filter start-up transient in tone measurements
    PRESET_BANDS = [0.0, 0.0, -1.0, -2.0, -1.5, -0.5, 1.0, 3.0, 2.5, 2.0]
    PRESET_LOG = "EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +3.0/8kHz +2.5/16kHz +2.0 dB"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ups = H.WORKSPACE / "uploads"
        cls.ups.mkdir(parents=True, exist_ok=True)
        # 10-band multi-tone probe: 32/64/125/250/500/1k/2k/4k/8k/16k Hz, 2.0 s stereo, amp 0.05 each
        t = np.arange(2 * DSP_SR, dtype=np.float64) / DSP_SR
        mono = np.zeros_like(t)
        for f in cls.EQ_FREQS:
            mono += cls.TONE_AMP * np.sin(2.0 * np.pi * f * t)
        cls.f_multi = cls.ups / "eq_multi_tones.wav"
        media.write_wav_pcm16(cls.f_multi, np.stack([mono, mono], axis=1), DSP_SR)
        # deterministic stereo noise for the combined reference (L/R differ)
        rng = np.random.default_rng(20261228)
        noise = np.stack([0.15 * rng.standard_normal(DSP_SR), 0.13 * rng.standard_normal(DSP_SR)], axis=1).astype(np.float32)
        cls.f_noise = cls.ups / "eq_noise_1s.wav"
        media.write_wav_pcm16(cls.f_noise, noise, DSP_SR)
        # extra 1.0 s 500 Hz tone (unique label for multi-track log tests)
        ts = np.arange(DSP_SR, dtype=np.float64) / DSP_SR
        short = (0.15 * np.sin(2.0 * np.pi * 500.0 * ts)).astype(np.float32)
        cls.f_short = cls.ups / "eq_short_1s.wav"
        media.write_wav_pcm16(cls.f_short, np.stack([short, short], axis=1), DSP_SR)
        # de_muffle probe: 60 / 250 / 3500 / 12000 Hz tones (2.0 s)
        dm = np.zeros_like(t)
        for f in cls.DE_FREQS:
            dm += 0.06 * np.sin(2.0 * np.pi * f * t)
        cls.de_multi = dm.astype(np.float32)
        # synthetic tracks-mode project (stems byte-identical to uploads)
        pid = store.new_id("p")
        pdir = config.PROJECTS_DIR / pid
        (pdir / "original").mkdir(parents=True, exist_ok=True)
        (pdir / "stems").mkdir(parents=True, exist_ok=True)
        project = {
            "id": pid, "name": "eq10-synth", "created_at": store.now_iso(), "updated_at": store.now_iso(),
            "state": "separated",
            "source": {"filename": "eq_multi_tones.wav", "rel": "original/eq_multi_tones.wav", "duration": 2.0,
                       "sample_rate": DSP_SR, "channels": 2, "format": "wav", "size": 0},
            "options": {}, "stems": [],
        }
        stems = {}
        for key, src in (("multi", cls.f_multi), ("noise", cls.f_noise)):
            rel = f"stems/{key}.wav"
            shutil.copy2(src, pdir / rel)
            info = media.probe(pdir / rel)
            stems[key] = store.add_stem(
                project, kind="vocals", label=key, rel=rel,
                duration=info["duration"], sample_rate=info["sample_rate"], channels=info["channels"],
            )
        store.save_project(project)
        cls.pid, cls.pdir, cls.stems = pid, pdir, stems
        print(f"\n[setup:eq10] tones={[int(x) for x in cls.EQ_FREQS]} Hz; project={pid}", flush=True)

    # ------------------------------------------------------------------ helpers
    def _run(self, params, label="dsp:eq", timeout=240):
        job = H.run_task(self.api, "export_mix", params, timeout=timeout, label=label)
        self.assertJobDone(job, label=label, log=False)
        res = job["result"]
        self.assertEqual(set(res), {"rel", "path", "duration"}, f"export_mix result structure changed: {res}")
        return job, res, Path(res["path"])

    def _files(self, items, *, fmt="wav", master=0.0, label="dsp:eq_files"):
        return self._run({"files": items, "format": fmt, "master_gain_db": master}, label=label)

    def _tracks(self, items, *, fmt="wav", master=0.0, label="dsp:eq_tracks"):
        return self._run({"project_id": self.pid, "tracks": items, "format": fmt, "master_gain_db": master}, label=label)

    def _file(self, path, **kw):
        return {"path": str(path), **kw}

    def _stem(self, key, **kw):
        return {"stem_id": self.stems[key]["id"], **kw}

    def _decode(self, path):
        data, sr = H.read_audio(path)
        return data, sr

    def _bands(self, **kw):
        """Ten zero bands with optional ``{index: gain}`` overrides."""
        out = [0.0] * 10
        for idx, val in kw.items():
            out[int(idx)] = float(val)
        return out

    # ------------------------------------------------------------------ T00 dsp_eq units
    def test_00_dsp_eq_units(self):
        # ---- 10-band contract constants
        self.assertEqual(tuple(dsp_eq.GRAPHIC_EQ_FREQS), (32.0, 64.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0))
        self.assertEqual(tuple(dsp_eq.GRAPHIC_EQ_LABELS), REF_LABELS)
        self.assertEqual(dsp_eq.GRAPHIC_EQ_Q, 1.41)
        self.assertEqual(dsp_eq.GRAPHIC_EQ_BANDS, 10)
        self.assertEqual(dsp_eq.GRAPHIC_EQ_LIMIT_DB, (-12.0, 12.0))
        # old 3-band helpers are gone (contract: deprecated fields are ignored by mixer)
        self.assertFalse(hasattr(dsp_eq, "mixer_eq_specs"), "legacy 3-band mixer_eq_specs must be removed")
        self.assertFalse(hasattr(dsp_eq, "MIXER_EQ_SPECS"), "legacy 3-band MIXER_EQ_SPECS must be removed")
        self.assertFalse(hasattr(dsp_eq, "MIXER_EQ_LOW_FREQ"))
        # ---- graphic_eq_specs: order, Q, skipping 0 dB, clamping, numeric strings
        self.assertEqual(dsp_eq.graphic_eq_specs(None), [])
        self.assertEqual(dsp_eq.graphic_eq_specs([0.0] * 10), [])
        specs = dsp_eq.graphic_eq_specs([1.0, 0.0, -2.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0, -4.0])
        self.assertEqual([s.freq for s in specs], [32.0, 125.0, 1000.0, 16000.0])
        self.assertEqual([s.gain_db for s in specs], [1.0, -2.0, 3.0, -4.0])
        self.assertEqual([s.kind for s in specs], ["peaking"] * 4)
        self.assertTrue(all(s.effective_q == 1.41 for s in specs))
        self.assertEqual([s.label for s in specs], ["EQ 32Hz", "EQ 125Hz", "EQ 1kHz", "EQ 16kHz"])
        self.assertEqual([s.gain_db for s in dsp_eq.graphic_eq_specs([99.0] * 10)], [12.0] * 10)
        self.assertEqual([s.gain_db for s in dsp_eq.graphic_eq_specs([-99.0] * 10)], [-12.0] * 10)
        self.assertEqual([s.gain_db for s in dsp_eq.graphic_eq_specs(["1", "-2.5", "0", 0, 0, 0, 0, 0, 0, "0.5"])], [1.0, -2.5, 0.5])
        # invalid bands -> Chinese ValueError
        bad_bands = [
            lambda: dsp_eq.graphic_eq_specs("x"),
            lambda: dsp_eq.graphic_eq_specs(123),
            lambda: dsp_eq.graphic_eq_specs({}),
            lambda: dsp_eq.graphic_eq_specs([0.0] * 9),
            lambda: dsp_eq.graphic_eq_specs([0.0] * 11),
            lambda: dsp_eq.graphic_eq_specs([0, "loud", 0, 0, 0, 0, 0, 0, 0, 0]),
            lambda: dsp_eq.graphic_eq_specs([0, True, 0, 0, 0, 0, 0, 0, 0, 0]),
            lambda: dsp_eq.graphic_eq_specs([0, None, 0, 0, 0, 0, 0, 0, 0, 0]),
            lambda: dsp_eq.graphic_eq_specs([0, [1], 0, 0, 0, 0, 0, 0, 0, 0]),
            lambda: dsp_eq.graphic_eq_specs([float("nan"), 0, 0, 0, 0, 0, 0, 0, 0, 0]),
            lambda: dsp_eq.graphic_eq_specs([0, 0, 0, 0, 0, 0, 0, 0, 0, float("inf")]),
        ]
        for fn in bad_bands:
            with self.assertRaises(ValueError) as ctx:
                fn()
            self.assertRegex(str(ctx.exception), r"[\u4e00-\u9fff]", f"error should be Chinese: {ctx.exception}")

        # ---- FilterSpec validation & RBJ coefficients (unchanged from v0.2.3)
        self.assertEqual(dsp_eq.peaking(1000.0, 3.0).effective_q, 1.0)
        self.assertEqual(dsp_eq.highpass(70.0).effective_q, 0.7071)
        self.assertEqual(dsp_eq.low_shelf(120.0, 0.0).is_identity, True)
        self.assertEqual(dsp_eq.peaking(1000.0, 0.0).is_identity, True)
        self.assertEqual(dsp_eq.highpass(70.0).is_identity, False)
        for fn in (
            lambda: dsp_eq.FilterSpec("bogus", 100.0),
            lambda: dsp_eq.FilterSpec("peaking", 0.0, 3.0),
            lambda: dsp_eq.FilterSpec("peaking", 100.0, float("nan")),
            lambda: dsp_eq.FilterSpec("peaking", 100.0, 3.0, 0.0),
            lambda: dsp_eq.coefficients(dsp_eq.peaking(30000.0, 3.0), 44100),
        ):
            with self.assertRaises(ValueError) as ctx:
                fn()
            self.assertRegex(str(ctx.exception), r"[\u4e00-\u9fff]")
        for kind in ("lowshelf", "highshelf", "peaking"):
            b, a = dsp_eq.coefficients(dsp_eq.FilterSpec(kind, 1000.0, 0.0))
            self.assertTrue(np.allclose(b, a, atol=1e-12), f"{kind} 0 dB must be identity")
        for db in (12.0, -12.0):
            A = 10.0 ** (db / 20.0)
            b, a = dsp_eq.coefficients(dsp_eq.high_shelf(3200.0, db))
            dc = (b[0] + b[1] + b[2]) / (1 + a[1] + a[2])
            ny = (b[0] - b[1] + b[2]) / (1 - a[1] + a[2])
            self.assertAlmostEqual(dc, 1.0, delta=1e-9)
            self.assertAlmostEqual(ny, A, delta=1e-9)
            for i, f in enumerate(dsp_eq.GRAPHIC_EQ_FREQS):
                b, a = dsp_eq.coefficients(dsp_eq.peaking(f, db, 1.41))
                z = np.exp(-1j * 2 * math.pi * f / DSP_SR)
                h = (b[0] + b[1] * z + b[2] * z * z) / (1 + a[1] * z + a[2] * z * z)
                self.assertAlmostEqual(20 * math.log10(abs(h)), db, delta=1e-6, msg=f"peaking {f:g} Hz centre gain")

        # ---- adaptive kernels: lengths, cache, accuracy, and unchanged v0.2.2/v0.2.3 stages
        expect_len = {32.0: 31744, 64.0: 16384, 125.0: 8192, 250.0: 4096, 500.0: 4096,
                      1000.0: 4096, 2000.0: 4096, 4000.0: 4096, 8000.0: 4096, 16000.0: 4096}
        for f, n in expect_len.items():
            self.assertEqual(dsp_eq.default_kernel_length(dsp_eq.peaking(f, 12.0, 1.41), DSP_SR), n, f"{f:g} Hz +12 kernel length")
        self.assertEqual(dsp_eq.default_kernel_length(dsp_eq.peaking(32.0, -12.0, 1.41), DSP_SR), 8192)
        self.assertEqual(dsp_eq.default_kernel_length(dsp_eq.peaking(64.0, -12.0, 1.41), DSP_SR), 4096)
        self.assertEqual(dsp_eq.default_kernel_length(dsp_eq.high_shelf(3200.0, 6.0), DSP_SR), 4096, "3200 shelf must stay 4096 (v0.2.2 bit-identical)")
        self.assertEqual([dsp_eq.default_kernel_length(s, DSP_SR) for s in dsp_eq.DE_MUFFLE_SPECS], [8192, 4096, 4096, 4096], "de_muffle kernel lengths must not change")
        k32 = dsp_eq.design_fir(dsp_eq.peaking(32.0, 12.0, 1.41))
        self.assertEqual(len(k32), 31744)
        self.assertIs(k32, dsp_eq.design_fir(dsp_eq.peaking(32.0, 12.0, 1.41)), "kernel must be cached")
        self.assertFalse(k32.flags.writeable, "cached kernel must be read-only")
        # 32 Hz +12 kernel matches independent recursive biquad over the full 31744 samples;
        # the truncated tail is tiny (< 1e-9 in the last 1000 samples)
        impulse = np.zeros(31744, dtype=np.float64)
        impulse[0] = 1.0
        ref = _ref_filter_td(impulse, "peaking", 32.0, 12.0, 1.41, DSP_SR)
        self.assertLess(float(np.abs(k32 - ref).max()), 1e-12, "32 Hz +12 kernel vs independent recursive biquad")
        self.assertLess(float(np.abs(k32[-1000:]).max()), 1e-9, "32 Hz +12 truncated tail must be tiny")
        for spec in (dsp_eq.peaking(1000.0, 12.0, 1.41), dsp_eq.high_shelf(8000.0, -12.0),
                     dsp_eq.highpass(70.0, 0.7071)):
            imp = np.zeros(len(dsp_eq.design_fir(spec)), dtype=np.float64)
            imp[0] = 1.0
            got = dsp_eq.apply_filter(imp, spec)
            r = _ref_filter_td(imp, spec.kind, spec.freq, spec.gain_db, spec.q, DSP_SR)
            self.assertLess(float(np.abs(got - r).max()), 1e-12, f"kernel mismatch for {spec.describe()}")

        # ---- cascade FIR: merged chain equals sequential stages; shape/dtype/cache
        bands = [12.0, -12.0, 5.0, -8.0, 2.0, 6.0, -4.0, 9.0, 3.0, 10.0]
        chain = dsp_eq.graphic_eq_specs(bands) + [dsp_eq.high_shelf(3200.0, 6.0)]
        rng = np.random.default_rng(11)
        x_cas = (rng.standard_normal((DSP_SR, 2)) * 0.08).astype(np.float32)
        x_copy = x_cas.copy()
        y_seq = dsp_eq.apply_eq_chain(x_cas, chain, DSP_SR)
        y_cas = dsp_eq.apply_cascade(x_cas, chain, DSP_SR)
        self.assertEqual(y_cas.shape, x_cas.shape)
        self.assertEqual(y_cas.dtype, np.float64)
        self.assertTrue(np.array_equal(x_cas, x_copy), "apply_cascade must not modify its input")
        cas_err = float(np.abs(y_seq - y_cas).max())
        self.assertLess(cas_err, 1e-7, f"cascade vs sequential mismatch {cas_err:.3e}")
        ck = dsp_eq.cascade_fir(chain, DSP_SR)
        self.assertEqual(len(ck), 31744, "cascade kernel length follows the slowest stage (32 Hz +12)")
        self.assertIs(ck, dsp_eq.cascade_fir(chain, DSP_SR), "cascade kernel must be cached")
        self.assertFalse(ck.flags.writeable)
        self.assertEqual(len(dsp_eq.cascade_fir([dsp_eq.peaking(1000.0, 3.0, 1.41)], DSP_SR)), 4096)
        self.assertTrue(np.array_equal(dsp_eq.apply_cascade(x_cas, []), x_cas.astype(np.float64)), "empty cascade is identity")

        # ---- shapes / identity / non-mutation / validation (apply_filter / apply_eq_chain)
        x1 = np.linspace(-0.3, 0.3, 512)
        x2 = np.stack([x1, -x1], axis=1).astype(np.float32)
        out1 = dsp_eq.apply_filter(x1, dsp_eq.peaking(1000.0, 6.0, 1.41))
        out2 = dsp_eq.apply_filter(x2, dsp_eq.peaking(1000.0, 6.0, 1.41))
        self.assertEqual((out1.shape, out2.shape), (x1.shape, x2.shape))
        self.assertEqual(out1.dtype, np.float64)
        self.assertFalse(np.shares_memory(out1, x1))
        ident = dsp_eq.apply_eq_chain(x2, dsp_eq.graphic_eq_specs([0.0] * 10))
        self.assertTrue(np.array_equal(ident, x2.astype(np.float64)), "all-zero bands must be exact identity")
        self.assertEqual(dsp_eq.apply_filter(np.zeros(0), dsp_eq.highpass(70.0)).shape, (0,))
        with self.assertRaises(ValueError):
            dsp_eq.apply_filter(np.zeros((2, 2, 2)), dsp_eq.highpass(70.0))
        self.assertEqual(dsp_eq.chain_response([dsp_eq.low_shelf(120.0, 6.0)], [80.0, 1000.0]).shape, (2,))
        self.assertAlmostEqual(abs(dsp_eq.chain_response(dsp_eq.high_shelf(8000.0, 12.0), 8000.0)), 10 ** (6 / 20), delta=1e-6)

        # ---- rvc de_muffle chain unchanged (specs + measured gains + 2-D / silence / perf)
        self.assertEqual(len(dsp_eq.DE_MUFFLE_SPECS), 4)
        got_specs = [(s.kind, s.freq, s.gain_db, s.effective_q if s.kind in ("peaking", "highpass", "lowpass") else None) for s in dsp_eq.DE_MUFFLE_SPECS]
        self.assertEqual(got_specs, [
            ("highpass", 70.0, 0.0, 0.7071),
            ("peaking", 250.0, -2.5, 1.0),
            ("peaking", 3500.0, 3.0, 0.9),
            ("highshelf", 9000.0, 2.5, None),
        ])
        y_de = dsp_eq.apply_de_muffle(self.de_multi)
        self.assertEqual((y_de.shape, y_de.dtype), (self.de_multi.shape, np.float64))
        de_stages = [("highpass", 70.0, 0.0, 0.7071), ("peaking", 250.0, -2.5, 1.0), ("peaking", 3500.0, 3.0, 0.9), ("highshelf", 9000.0, 2.5, None)]
        exp_de = _ref_response_db(de_stages, self.DE_FREQS)
        for f, e in zip(self.DE_FREQS, exp_de):
            got = _gain_db(y_de, self.de_multi, float(f))
            self.assertAlmostEqual(got, e, delta=0.35, msg=f"de_muffle @{f:g}Hz: measured {got:+.2f} dB vs reference {e:+.2f} dB")
        de_gain = {f: _gain_db(y_de, self.de_multi, float(f)) for f in self.DE_FREQS}
        self.assertLess(de_gain[60.0], -3.5)
        self.assertLess(de_gain[250.0], -1.8)
        self.assertGreater(de_gain[3500.0], 2.2)
        self.assertGreater(de_gain[12000.0], 1.5)
        st = np.stack([self.de_multi[: DSP_SR // 2], -self.de_multi[: DSP_SR // 2]], axis=1)
        y_st = dsp_eq.apply_de_muffle(st)
        self.assertEqual(y_st.shape, st.shape)
        self.assertLess(float(np.abs(y_st[:, 0] + y_st[:, 1]).max()), 1e-9)
        self.assertEqual(float(np.abs(dsp_eq.apply_de_muffle(np.zeros(1024))).max()), 0.0)
        self.assertEqual(dsp_eq.apply_de_muffle(np.zeros(0)).shape, (0,))
        rng = np.random.default_rng(7)
        big = (rng.standard_normal(180 * DSP_SR) * 0.05).astype(np.float32)
        t0 = time.perf_counter()
        y_big = dsp_eq.apply_de_muffle(big)
        el_de = time.perf_counter() - t0
        self.assertEqual(y_big.shape, big.shape)
        self.assertLess(el_de, 10.0, f"3 min mono de_muffle too slow: {el_de:.2f}s")
        H.record_timing("dsp_eq_de_muffle_3min_mono", {"elapsed_s": round(el_de, 2), "audio_seconds": 180.0})
        print(f"\n[evidence] dsp_eq: cascade-vs-seq maxerr={cas_err:.2e}; kernel lens 32Hz+12={expect_len[32.0]}; de_muffle gains { {int(k): round(v, 2) for k, v in de_gain.items()} } dB; 3min mono {el_de:.2f}s", flush=True)

    # ------------------------------------------------------------------ T01 default / 0 / deprecated fields
    def test_01_eq_default_and_zero_bit_identical(self):
        # ---- files mode: legacy formula reference (2 files, gain/pan + master)
        items = [
            {"path": str(self.f_noise), "gain_db": -1.5, "pan": -0.4},
            {"path": str(self.f_multi), "gain_db": 2.0, "pan": 0.3},
        ]
        legacy = _legacy_reference([(self.f_noise, -1.5, -0.4, False), (self.f_multi, 2.0, 0.3, False)], master_db=-0.7)
        ref_path = self.ups / "_expected_eq10_legacy_files.wav"
        media.write_wav_pcm16(ref_path, legacy, DSP_SR)
        expected_sha = sha(ref_path)
        job, res, out = self._files(items, master=-0.7, label="dsp:eq10_default")
        self.assertEqual(sha(out), expected_sha, "files mode: omitted eq_bands_db must be bit-identical to legacy mix")
        self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
        log_txt = "\n".join(job.get("log") or [])
        self.assertNotIn("EQ 10段", log_txt, "default tracks must not log an EQ suffix")
        self.assertNotIn("DSP：", log_txt, "no DSP stage log when everything is 0")
        self.assertIn("透亮度 +0.0 dB，干湿度 0%", log_txt)
        self.assertEqual(len(DSP_LOG_RE.findall(log_txt)), 2)
        # explicit all-zero arrays / None / numeric strings -> identical bytes
        variants = [
            [dict(items[0], eq_bands_db=[0] * 10), dict(items[1], eq_bands_db=[0.0] * 10)],
            [dict(items[0], eq_bands_db=None), dict(items[1], eq_bands_db=None)],
            [dict(items[0], eq_bands_db=["0"] * 10), dict(items[1], eq_bands_db=["0.0", "-0.0", 0, 0.0, "0", 0, 0.0, "0", 0, 0])],
        ]
        for i, variant in enumerate(variants):
            _, _, out_i = self._files(variant, master=-0.7, label=f"dsp:eq10_zero_{i}")
            self.assertEqual(sha(out_i), expected_sha, f"files mode variant {i}: eq_bands_db 0/null/string 0 must equal legacy bytes")
        # deprecated 3-band fields are ignored entirely (alone or together with eq_bands_db)
        old_only = [dict(items[0], eq_low_db=12, eq_mid_db=-12, eq_high_db=12), dict(items[1], eq_low_db=-12, eq_mid_db=12, eq_high_db=-12)]
        _, _, out_old = self._files(old_only, master=-0.7, label="dsp:eq10_deprecated_only")
        self.assertEqual(sha(out_old), expected_sha, "deprecated eq_low_db/eq_mid_db/eq_high_db must be ignored (no effect)")
        bands_a = self._bands(**{"0": 3.0, "3": -2.0})
        bands_b = self._bands(**{"9": 5.0})
        with_old = [dict(items[0], eq_bands_db=bands_a, eq_low_db=12, eq_mid_db=-12, eq_high_db=12), dict(items[1], eq_bands_db=bands_b, eq_low_db=-12, eq_mid_db=12, eq_high_db=-12)]
        plain = [dict(items[0], eq_bands_db=bands_a), dict(items[1], eq_bands_db=bands_b)]
        _, _, out_wo = self._files(with_old, master=-0.7, label="dsp:eq10_with_old")
        _, _, out_pl = self._files(plain, master=-0.7, label="dsp:eq10_plain")
        self.assertEqual(sha(out_wo), sha(out_pl), "eq_bands_db must win; deprecated fields add no effect")
        self.assertNotEqual(sha(out_pl), expected_sha, "non-zero eq_bands_db must change the export")
        # EQ all-zero is identity even when other DSP is active (brightness/wet set)
        dsp_items = [
            {"path": str(self.f_noise), "gain_db": -1.5, "pan": -0.4, "brightness_db": 6.0, "wet": 0.5},
            {"path": str(self.f_multi), "gain_db": 2.0, "pan": 0.3, "brightness_db": -3.0, "wet": 0.2},
        ]
        _, _, out_a = self._files(dsp_items, master=-0.7, label="dsp:eq10_no_eq_other_dsp")
        dsp_zero = [dict(dsp_items[0], eq_bands_db=[0] * 10), dict(dsp_items[1], eq_bands_db=None)]
        _, _, out_b = self._files(dsp_zero, master=-0.7, label="dsp:eq10_zero_other_dsp")
        self.assertEqual(sha(out_a), sha(out_b), "all-zero eq_bands_db with brightness/wet active must be bit-identical to omitting EQ")

        # ---- tracks mode: same sources as stems (byte-identical copies)
        tracks = [
            {"stem_id": self.stems["noise"]["id"], "gain_db": -1.5, "pan": -0.4},
            {"stem_id": self.stems["multi"]["id"], "gain_db": 2.0, "pan": 0.3},
        ]
        job_t, res_t, out_t = self._tracks(tracks, master=-0.7, label="dsp:eq10_tracks_default")
        self.assertEqual(sha(out_t), expected_sha, "tracks mode: omitted eq_bands_db must be bit-identical to legacy mix")
        self.assertTrue(res_t["rel"].startswith("exports/"))
        self.assertEqual(out_t.resolve(), (self.pdir / res_t["rel"]).resolve())
        tracks0 = [dict(tracks[0], eq_bands_db=[0] * 10, eq_low_db=12), dict(tracks[1], eq_bands_db=None, eq_mid_db=-12, eq_high_db=12)]
        _, _, out_t0 = self._tracks(tracks0, master=-0.7, label="dsp:eq10_tracks_zero")
        self.assertEqual(sha(out_t0), expected_sha, "tracks mode: zero/null eq_bands_db + deprecated fields must equal legacy bytes")
        log_t = "\n".join(job_t.get("log") or [])
        self.assertNotIn("EQ 10段", log_t)

    # ------------------------------------------------------------------ T02 single-band frequency response
    def test_02_eq_bands_frequency_response(self):
        base, base_sr = self._decode(self._files([self._file(self.f_multi)], label="dsp:eq10_base")[2])
        self.assertEqual(base_sr, DSP_SR)
        self.assertEqual(base.shape, (2 * DSP_SR, 2))
        sl = self.SL
        measured: dict[tuple[int, float], dict[float, float]] = {}
        for i, f0 in enumerate(self.EQ_FREQS):
            for val in (12.0, -12.0):
                bands = [0.0] * 10
                bands[i] = val
                job, res, out = self._files([self._file(self.f_multi, eq_bands_db=bands)], label=f"dsp:eq10_b{i}_{val:+.0f}")
                data, sr = self._decode(out)
                self.assertEqual((data.shape, sr), (base.shape, DSP_SR))
                self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
                expected = _ref_response_db([("peaking", float(f0), val, REF_Q)], self.EQ_FREQS)
                got_map = {}
                for f, exp_db in zip(self.EQ_FREQS, expected):
                    got = _gain_db(data[sl, 0], base[sl, 0], float(f))
                    got_map[float(f)] = got
                    self.assertAlmostEqual(
                        got, exp_db, delta=0.5,
                        msg=f"band {i} ({f0:g} Hz) {val:+.0f} dB @{f:g} Hz: measured {got:+.2f} vs independent reference {exp_db:+.2f} dB",
                    )
                measured[(i, val)] = got_map
                # target band centre must be the full ±12 dB
                target = got_map[float(f0)]
                if val > 0:
                    self.assertGreater(target, 11.4, f"band {i} ({f0:g} Hz) {val:+.0f}: centre gain {target:+.2f} dB")
                else:
                    self.assertLess(target, -11.4, f"band {i} ({f0:g} Hz) {val:+.0f}: centre gain {target:+.2f} dB")
                # log: only the non-zero band, exact label/value, after the 透亮度/干湿度 substring
                log_txt = "\n".join(job.get("log") or [])
                suffix = f"EQ 10段 {REF_LABELS[i]} {val:+.1f} dB"
                self.assertIn(suffix, log_txt, f"log suffix should be exactly {suffix!r}: {log_txt[-300:]}")
                self.assertRegex(log_txt, EQ_LOG_RE)
                self.assertRegex(log_txt, DSP_LOG_RE, "透亮度/干湿度 substring must be preserved before EQ suffix")
                self.assertLess(log_txt.index("透亮度"), log_txt.index("EQ 10段"))
                self.assertIn("DSP：", log_txt)
                self.assertIn("EQ 10 段 32Hz–16kHz", log_txt)
        # Q=1.41 shape: ±12 dB at a band centre; +12 has ≈ +2.53 dB at 1 octave, ≈ +0.54 dB at 2 octaves
        for idx in (3, 5, 7):  # 250 Hz, 1 kHz, 4 kHz bands (neighbours are the adjacent bands)
            fog = measured[(idx, 12.0)]
            f0 = float(self.EQ_FREQS[idx])
            oct1_lo = fog[float(self.EQ_FREQS[idx - 1])]
            oct1_hi = fog[float(self.EQ_FREQS[idx + 1])]
            for g in (oct1_lo, oct1_hi):
                self.assertTrue(1.9 <= g <= 3.2, f"Q=1.41 @{f0:g}Hz +12: 1-octave neighbour should be ~+2.53 dB, got {g:+.2f}")
            if idx == 5:
                self.assertTrue(0.2 <= fog[250.0] <= 1.0, f"2-octave neighbour (250 Hz) should be ~+0.54 dB, got {fog[250.0]:+.2f}")
                self.assertTrue(0.2 <= fog[4000.0] <= 1.0, f"2-octave neighbour (4 kHz) should be ~+0.54 dB, got {fog[4000.0]:+.2f}")
        # ±12 symmetric at every band centre
        for i, f0 in enumerate(self.EQ_FREQS):
            self.assertAlmostEqual(measured[(i, 12.0)][float(f0)], -measured[(i, -12.0)][float(f0)], delta=0.25)
        # tracks mode: same params -> identical bytes to files mode; measured gains consistent
        tr_bands = [0.0, 0.0, 0.0, 0.0, 0.0, 12.0, -6.0, 0.0, 3.0, 0.0]
        _, _, out_tr = self._tracks([self._stem("multi", eq_bands_db=tr_bands)], label="dsp:eq10_tracks_bands")
        _, _, out_fl = self._files([self._file(self.f_multi, eq_bands_db=tr_bands)], label="dsp:eq10_files_bands")
        self.assertEqual(sha(out_tr), sha(out_fl), "tracks/files modes must agree for eq_bands_db")
        data_tr, _ = self._decode(out_tr)
        exp_tr = _ref_response_db(_bands_stages(tr_bands), [1000.0, 4000.0])
        self.assertAlmostEqual(_gain_db(data_tr[sl, 0], base[sl, 0], 1000.0), float(exp_tr[0]), delta=0.5)
        self.assertAlmostEqual(_gain_db(data_tr[sl, 0], base[sl, 0], 4000.0), float(exp_tr[1]), delta=0.5)
        tr_dir = self.pdir / "exports"
        self.assertTrue(out_tr.resolve().is_relative_to(tr_dir.resolve()))
        # summary numbers for the report
        centres = {f"{int(f):g}": round(measured[(i, 12.0)][float(f)], 2) for i, f in enumerate(self.EQ_FREQS)}
        print(f"\n[evidence] 10-band +12 centre gains (measured): {centres}", flush=True)

    # ------------------------------------------------------------------ T03 combined chain & preset
    def test_03_eq_combined_chain_and_preset(self):
        sl = self.SL
        x = media.decode_audio(self.f_noise, sr=DSP_SR, channels=2)
        bands = [3.0, -2.0, 0.4, 4.0, 1.0, 0.0, -3.0, 2.5, 0.0, 5.0]
        args = dict(eq_bands_db=bands, brightness_db=6.0, wet=0.5, gain_db=-2.0, pan=-0.3)
        ref = _reference_full_track(
            x, eq_stages=_bands_stages(bands), brightness_db=6.0, wet=0.5, gain_db=-2.0, pan=-0.3, n_out=x.shape[0],
        )
        job, res, out = self._files([self._file(self.f_noise, **args)], label="dsp:eq10_combined")
        y, sr = self._decode(out)
        self.assertEqual((y.shape, sr), ((DSP_SR, 2), DSP_SR))
        self.assertAlmostEqual(res["duration"], 1.0, delta=0.01)
        err = float(np.abs(y - ref).max())
        self.assertLess(err, 1.2e-3, f"combined 10-band EQ+brightness+wet+gain+pan must match independent reference (maxerr {err:.2e})")
        corr = float(np.corrcoef(y[:, 0], ref[:, 0])[0, 1])
        self.assertGreater(corr, 0.9999, f"combined chain correlation {corr:.6f}")
        log_txt = "\n".join(job.get("log") or [])
        expect_suffix = "EQ 10段 32Hz +3.0/64Hz -2.0/125Hz +0.4/250Hz +4.0/500Hz +1.0/2kHz -3.0/4kHz +2.5/16kHz +5.0 dB"
        self.assertIn(expect_suffix, log_txt)
        self.assertIn("透亮度 +6.0 dB，干湿度 50%", log_txt)
        self.assertLess(log_txt.index("透亮度 +6.0 dB，干湿度 50%"), log_txt.index("EQ 10段"))
        # tracks mode: same params on the byte-identical stem -> identical bytes
        _, _, out_tr = self._tracks([self._stem("noise", **args)], label="dsp:eq10_combined_tracks")
        self.assertEqual(sha(out_tr), sha(out), "tracks/files modes must produce identical bytes for combined 10-band EQ+DSP")

        # ---- 「清晰去闷」preset (CONTRACT_V2 §9.3): 10-band preset + brightness +1.5 + wet 12%
        preset = dict(eq_bands_db=self.PRESET_BANDS, brightness_db=1.5, wet=0.12)
        base, _ = self._decode(self._files([self._file(self.f_multi)], label="dsp:eq10_preset_base")[2])
        job_p, res_p, out_p = self._files([self._file(self.f_multi, **preset)], label="dsp:eq10_preset")
        yp, _ = self._decode(out_p)
        xm = media.decode_audio(self.f_multi, sr=DSP_SR, channels=2)
        ref_p = _reference_full_track(
            xm, eq_stages=_bands_stages(self.PRESET_BANDS), brightness_db=1.5, wet=0.12, n_out=xm.shape[0],
        )
        self.assertLess(float(np.abs(yp - ref_p).max()), 1.2e-3, "preset must match independent reference")
        self.assertAlmostEqual(res_p["duration"], 2.0, delta=0.01)
        for f in self.EQ_FREQS:
            got = _gain_db(yp[sl, 0], base[sl, 0], float(f))
            exp_wet = _gain_db(ref_p[sl, 0], base[sl, 0], float(f))
            self.assertAlmostEqual(got, exp_wet, delta=0.3, msg=f"preset(wet) @{f:g}Hz: export {got:+.2f} dB vs reference {exp_wet:+.2f} dB")
        self.assertIn(self.PRESET_LOG, "\n".join(job_p.get("log") or []))
        self.assertIn("透亮度 +1.5 dB，干湿度 12%", "\n".join(job_p.get("log") or []))
        # dry preset (EQ + brightness, wet=0): band gains vs independent RBJ response
        preset_dry = dict(eq_bands_db=self.PRESET_BANDS, brightness_db=1.5)
        job_pd, res_pd, out_pd = self._files([self._file(self.f_multi, **preset_dry)], label="dsp:eq10_preset_dry")
        yd, _ = self._decode(out_pd)
        exp_p = _ref_response_db(_bands_stages(self.PRESET_BANDS) + [("highshelf", 3200.0, 1.5, None)], self.EQ_FREQS)
        got_p = {}
        for f, e in zip(self.EQ_FREQS, exp_p):
            got = _gain_db(yd[sl, 0], base[sl, 0], float(f))
            got_p[float(f)] = got
            self.assertAlmostEqual(got, e, delta=0.6, msg=f"preset dry @{f:g}Hz: measured {got:+.2f} dB vs reference {e:+.2f} dB")
        self.assertLess(got_p[250.0], -1.5, f"preset should cut 250 Hz ({got_p[250.0]:+.2f} dB)")
        self.assertGreater(got_p[4000.0], 3.5, f"preset should lift 4 kHz ({got_p[4000.0]:+.2f} dB)")
        self.assertGreater(got_p[16000.0], 2.5, f"preset should lift 16 kHz ({got_p[16000.0]:+.2f} dB)")
        self.assertLess(abs(got_p[32.0]), 0.8, f"preset leaves 32 Hz near flat ({got_p[32.0]:+.2f} dB)")
        self.assertLess(abs(got_p[64.0]), 0.8, f"preset leaves 64 Hz near flat ({got_p[64.0]:+.2f} dB)")
        self.assertIn(self.PRESET_LOG, "\n".join(job_pd.get("log") or []))
        self.assertIn("透亮度 +1.5 dB，干湿度 0%", "\n".join(job_pd.get("log") or []))
        self.assertAlmostEqual(res_pd["duration"], 2.0, delta=0.01)
        # preset tracks==files SHA identical (same stem bytes)
        _, _, out_ptr = self._tracks([self._stem("multi", **preset)], label="dsp:eq10_preset_tracks")
        self.assertEqual(sha(out_ptr), sha(out_p), "preset tracks/files must be byte-identical")
        print(f"\n[evidence] 10-band combined: maxerr={err:.2e} corr={corr:.6f}; preset dry gains 250Hz={got_p[250.0]:+.2f} 4k={got_p[4000.0]:+.2f} 16k={got_p[16000.0]:+.2f} dB", flush=True)

    # ------------------------------------------------------------------ T04 clamp / errors / logs
    def test_04_eq_clamp_errors_and_logs(self):
        raw = [99, -99, 0, 5, -5, 0, 0, 0, 0, 0]
        clamped = [12, -12, 0, 5, -5, 0, 0, 0, 0, 0]
        job_c, _, pc = self._files([self._file(self.f_multi, eq_bands_db=raw)], label="dsp:eq10_clamp_raw")
        _, _, pcl = self._files([self._file(self.f_multi, eq_bands_db=clamped)], label="dsp:eq10_clamp_bound")
        self.assertEqual(sha(pc), sha(pcl), "per-band clamp: out-of-range values must equal the clamped values")
        log_c = "\n".join(job_c.get("log") or [])
        self.assertIn("EQ 10段 32Hz +12.0/64Hz -12.0/250Hz +5.0/500Hz -5.0 dB", log_c)
        self.assertRegex(log_c, EQ_LOG_RE)
        # numeric strings accepted (same bytes as numbers); None whole-field -> default 0 (no suffix)
        _, _, p_str = self._files([self._file(self.f_multi, eq_bands_db=["3", "-2.5", "0", 0, "1", 0, 0, 0, 0, 0])], label="dsp:eq10_numstr")
        _, _, p_num = self._files([self._file(self.f_multi, eq_bands_db=[3.0, -2.5, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0])], label="dsp:eq10_num")
        self.assertEqual(sha(p_str), sha(p_num), "numeric strings in eq_bands_db should behave like numbers")
        job_null, _, _ = self._files([self._file(self.f_multi, eq_bands_db=None)], label="dsp:eq10_null")
        self.assertNotIn("EQ 10段", "\n".join(job_null.get("log") or []))
        # illegal payloads -> readable Chinese errors (files & tracks), no output written
        b = self._bands()
        bad_payloads = [
            ("non-array string", "x", ["数组", "长度"]),
            ("non-array number", 123, ["数组", "长度"]),
            ("non-array bool", True, ["数组", "长度"]),
            ("non-array object", {}, ["数组", "长度"]),
            ("empty array", [], ["数组", "0 项"]),
            ("9 entries", [0] * 9, ["数组", "9 项"]),
            ("11 entries", [0] * 11, ["数组", "11 项"]),
            ("non-numeric element", [0, "loud", 0, 0, 0, 0, 0, 0, 0, 0], ["第 2 项", "必须是数字"]),
            ("bool element", [0, 0, 0, 0, True, 0, 0, 0, 0, 0], ["第 5 项", "必须是数字"]),
            ("null element", [0, 0, 0, 0, 0, 0, None, 0, 0, 0], ["第 7 项", "必须是数字"]),
            ("nested array element", [0, [1], 0, 0, 0, 0, 0, 0, 0, 0], ["第 2 项", "必须是数字"]),
            ("NaN element", [0, 0, 0, 0, 0, 0, 0, 0, 0, float("nan")], ["第 10 项", "有限数字"]),
            ("Inf element", [float("inf"), 0, 0, 0, 0, 0, 0, 0, 0, 0], ["第 1 项", "有限数字"]),
        ]
        exports_dir = H.WORKSPACE / "exports"
        proj_exports = self.pdir / "exports"
        before_ws = {p.name for p in exports_dir.iterdir() if p.is_file()} if exports_dir.is_dir() else set()
        before_pr = {p.name for p in proj_exports.iterdir() if p.is_file()} if proj_exports.is_dir() else set()
        for tag, payload, kws in bad_payloads:
            for mode in ("files", "tracks"):
                params = (
                    {"files": [{"path": str(self.f_multi), "eq_bands_db": payload}], "format": "wav"}
                    if mode == "files"
                    else {"project_id": self.pid, "tracks": [{"stem_id": self.stems["multi"]["id"], "eq_bands_db": payload}], "format": "wav"}
                )
                job = H.run_task(self.api, "export_mix", params, timeout=120, label=f"dsp:eq10_err_{mode}")
                self.assertJobError(job, log=False)
                err = job.get("error") or ""
                self.assertIn("参数无效", err, f"{mode} {tag}: {err}")
                self.assertIn("第 1 条音轨", err, f"{mode} {tag}: {err}")
                self.assertIn("eq_bands_db", err, f"{mode} {tag}: {err}")
                self.assertTrue(all(k in err for k in kws), f"{mode} {tag}: error missing {kws}: {err}")
        # second track index in the message
        job2 = H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.f_multi)}, {"path": str(self.f_noise), "eq_bands_db": [0] * 9}], "format": "wav"}, timeout=120, label="dsp:eq10_err_track2")
        self.assertJobError(job2, log=False)
        self.assertIn("第 2 条音轨", job2.get("error") or "")
        # muted track still validates eq_bands_db
        jobm = H.run_task(self.api, "export_mix", {
            "files": [{"path": str(self.f_multi), "muted": True, "eq_bands_db": [0, "bad", 0, 0, 0, 0, 0, 0, 0, 0]}], "format": "wav"}, timeout=120, label="dsp:eq10_err_muted")
        self.assertJobError(jobm, log=False)
        self.assertIn("eq_bands_db", jobm.get("error") or "")
        after_ws = {p.name for p in exports_dir.iterdir() if p.is_file()} if exports_dir.is_dir() else set()
        after_pr = {p.name for p in proj_exports.iterdir() if p.is_file()} if proj_exports.is_dir() else set()
        self.assertEqual(after_ws, before_ws, "rejected EQ requests must not write workspace export files")
        self.assertEqual(after_pr, before_pr, "rejected EQ requests must not write project export files")

        # logs: non-zero bands only, ascending labels; muted not logged; two audible tracks -> two EQ lines
        bands1 = self._bands(**{"0": 2.0, "2": -1.5, "7": 3.0})  # 32 +2, 125 -1.5, 4k +3
        bands2 = self._bands(**{"9": -6.0})  # 16k -6
        job, res, _ = self._files([
            self._file(self.f_multi, eq_bands_db=bands1, brightness_db=1.5, wet=0.12),
            self._file(self.f_noise, muted=True, eq_bands_db=[9.0] * 10),
            self._file(self.f_short, eq_bands_db=bands2),
        ], label="dsp:eq10_logs")
        logs = job.get("log") or []
        tone_lines = [ln for ln in logs if "音轨「" in ln and "透亮度" in ln]
        self.assertEqual(len(tone_lines), 2, f"expected 2 tone lines, got: {tone_lines}")
        self.assertTrue(all(DSP_LOG_RE.search(ln) for ln in tone_lines))
        self.assertEqual(sum(1 for ln in tone_lines if EQ_LOG_RE.search(ln)), 2)
        self.assertIn("EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB", tone_lines[0])
        self.assertIn("透亮度 +1.5 dB，干湿度 12%", tone_lines[0])
        self.assertLess(tone_lines[0].index("透亮度 +1.5 dB，干湿度 12%"), tone_lines[0].index("EQ 10段"))
        self.assertIn("EQ 10段 16kHz -6.0 dB", tone_lines[1])
        self.assertIn("透亮度 +0.0 dB，干湿度 0%", tone_lines[1])
        self.assertNotIn("eq_noise_1s.wav", "\n".join(tone_lines), "muted track must not be logged as mixed")
        self.assertIn("eq_short_1s.wav", tone_lines[1])
        self.assertTrue(any("DSP：" in ln and "EQ 10 段 32Hz–16kHz" in ln and "Q=1.41" in ln for ln in logs), "DSP summary should mention the 10-band EQ")
        self.assertEqual(set(res), {"rel", "path", "duration"})

    # ------------------------------------------------------------------ T05 modes / mp3 / side effects
    def test_05_eq_modes_mp3_and_side_effects(self):
        bands = [2.0, -1.0, 1.5, -2.0, 0.5, 1.0, -1.5, 2.5, -0.5, 3.0]
        tracks = [
            {"stem_id": self.stems["multi"]["id"], "gain_db": -2.0, "pan": -0.3,
             "eq_bands_db": bands, "brightness_db": 6.0, "wet": 0.3},
        ]
        files = [
            {"path": str(self.f_multi), "gain_db": -2.0, "pan": -0.3,
             "eq_bands_db": bands, "brightness_db": 6.0, "wet": 0.3},
        ]
        stem_hash = sha(self.pdir / self.stems["multi"]["rel"])
        file_hash = sha(self.f_multi)
        res_t = self._tracks(tracks, label="dsp:eq10_modes_tracks")[1]
        out_t = Path(res_t["path"])
        info = H.ffprobe(out_t)
        self.assertEqual((info.get("sample_rate"), info.get("channels"), info.get("bits_per_sample")), (44100, 2, 16))
        self.assertAlmostEqual(res_t["duration"], 2.0, delta=0.01)
        self.assertTrue(res_t["rel"].startswith("exports/"))
        self.assertEqual(out_t.resolve(), (self.pdir / res_t["rel"]).resolve())
        self.assertGreater(H.audio_stats(out_t)["rms"], 0.01)
        job_f, res_f, out_f = self._files(files, label="dsp:eq10_modes_files")
        self.assertEqual(sha(out_f), sha(out_t), "tracks/files must be byte-identical for identical sources & 10-band params")
        # EQ changes the audio vs. the same mix without EQ; deprecated fields do not
        plain = [{"stem_id": self.stems["multi"]["id"], "gain_db": -2.0, "pan": -0.3, "brightness_db": 6.0, "wet": 0.3}]
        _, _, out_plain = self._tracks(plain, label="dsp:eq10_modes_plain")
        self.assertNotEqual(sha(out_t), sha(out_plain), "10-band EQ must change the exported audio")
        old = [dict(plain[0], eq_low_db=12.0, eq_mid_db=-12.0, eq_high_db=12.0)]
        _, _, out_old = self._tracks(old, label="dsp:eq10_modes_oldfields")
        self.assertEqual(sha(out_old), sha(out_plain), "deprecated 3-band fields must have no effect in tracks mode")
        # sources untouched
        self.assertEqual(sha(self.pdir / self.stems["multi"]["rel"]), stem_hash, "tracks mode modified stem")
        self.assertEqual(sha(self.f_multi), file_hash, "files mode modified source")
        # mp3 export with 10-band EQ
        _, res_m, out_m = self._files(files, fmt="mp3", label="dsp:eq10_modes_mp3")
        info_m = H.ffprobe(out_m)
        self.assertEqual(info_m.get("codec_name"), "mp3")
        self.assertTrue(res_m["rel"].endswith(".mp3"))
        self.assertAlmostEqual(res_m["duration"], 2.0, delta=0.01)
        self.assertAlmostEqual(info_m["duration"], 2.0, delta=0.35)
        self.assertGreater(H.audio_stats(out_m)["rms"], 0.01)

    # ------------------------------------------------------------------ T06 performance
    def test_06_eq_performance_3min_stereo(self):
        big = self.ups / "dsp_big_180s.wav"  # may exist from MixerDspTest; generate otherwise
        if not big.is_file():
            rng = np.random.default_rng(20261228)
            n = 180 * DSP_SR
            t = np.arange(n, dtype=np.float64) / DSP_SR
            mono = 0.12 * np.sin(2 * np.pi * 220.0 * t) + 0.08 * np.sin(2 * np.pi * 6000.0 * t) + 0.03 * rng.standard_normal(n)
            media.write_wav_pcm16(big, np.stack([mono, mono], axis=1).astype(np.float32), DSP_SR)
        bands = [2.0, -1.0, 1.5, -2.0, 0.5, 1.0, -1.5, 2.5, -0.5, 3.0]  # all 10 bands non-zero
        args = dict(eq_bands_db=bands, brightness_db=6.0, wet=0.4)
        t0 = time.perf_counter()
        job, res, out = self._files([self._file(big, **args)], label="dsp:eq10_perf_3min")
        elapsed = time.perf_counter() - t0
        info = H.ffprobe(out)
        self.assertAlmostEqual(res["duration"], 180.0, delta=0.05)
        self.assertAlmostEqual(info["duration"], 180.0, delta=0.15)
        self.assertEqual((info.get("sample_rate"), info.get("channels")), (44100, 2))
        self.assertLess(elapsed, 10.0, f"3 min stereo 10-band EQ+brightness+wet must export in < 10 s (got {elapsed:.2f}s)")
        dsp_logs = [ln for ln in (job.get("log") or []) if "DSP 音轨" in ln]
        self.assertTrue(dsp_logs, f"DSP timing log expected: {(job.get('log') or [])[-6:]}")
        log_txt = "\n".join(job.get("log") or [])
        self.assertIn("EQ 10段 32Hz +2.0/64Hz -1.0/125Hz +1.5/250Hz -2.0/500Hz +0.5/1kHz +1.0/2kHz -1.5/4kHz +2.5/8kHz -0.5/16kHz +3.0 dB", log_txt)
        self.assertRegex(log_txt, DSP_LOG_RE)
        H.record_timing("export_mix_eq10_3min_stereo", {
            "elapsed_s": round(elapsed, 2), "audio_seconds": 180.0,
            "eq_bands_db": bands, "brightness_db": 6.0, "wet": 0.4, "dsp_log": dsp_logs[-1],
        })
        print(f"\n[evidence] 3min stereo 10-band(all non-zero)+brightness+6+wet40%: elapsed={elapsed:.2f}s (incl. decode+encode); {dsp_logs[-1]}", flush=True)


# =========================================================================== v0.2.5 ±24 dB gain range
class MixerGainRangeTest(H.QATestCase):
    """v0.2.5 gain-range verification (CONTRACT_V2 §12): UI range -24..+24 dB (step 0.5, 0 dB centre).

    Backend `GAIN_LIMIT_DB = (-80, 24)` already accepts +24; this class verifies the exported
    gain law for per-track ``gain_db`` and ``master_gain_db`` at +24/+12/0/-12/-24 (RMS /
    amplitude = 10^(dB/20)), the clamp behaviour for out-of-range values (+30 -> +24,
    -100 -> -80), bit-identical 0 dB / default output, hard clipping ±1 + warning, logs
    (``增益 +24.0 dB`` / ``主增益 +24.0 dB``), and tracks/files SHA equality.
    """
    SR = DSP_SR
    EXPECT = {24.0: 10.0 ** (24.0 / 20.0), 12.0: 10.0 ** (12.0 / 20.0), 0.0: 1.0,
              -12.0: 10.0 ** (-12.0 / 20.0), -24.0: 10.0 ** (-24.0 / 20.0)}
    # +24 = 15.848932...; -24 = 0.0630957...; product = 251.188643...
    EXPECT_24 = 15.848932
    EXPECT_M24 = 0.0630957

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ups = H.WORKSPACE / "uploads"
        cls.ups.mkdir(parents=True, exist_ok=True)
        t = np.arange(2 * cls.SR, dtype=np.float64) / cls.SR
        cls.waveforms = {}
        for name, amp in (("gain_sine_005.wav", 0.05), ("gain_loud_05.wav", 0.5), ("gain_tiny_002.wav", 0.002)):
            x = (amp * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)
            p = cls.ups / name
            media.write_wav_pcm16(p, np.stack([x, x], axis=1), cls.SR)
            cls.waveforms[name] = p
        cls.f_quiet = cls.waveforms["gain_sine_005.wav"]
        cls.f_loud = cls.waveforms["gain_loud_05.wav"]
        cls.f_tiny = cls.waveforms["gain_tiny_002.wav"]
        # synthetic tracks-mode project (stems are byte-identical copies of the uploads)
        pid = store.new_id("p")
        pdir = config.PROJECTS_DIR / pid
        (pdir / "original").mkdir(parents=True, exist_ok=True)
        (pdir / "stems").mkdir(parents=True, exist_ok=True)
        project = {
            "id": pid, "name": "gain-synth", "created_at": store.now_iso(), "updated_at": store.now_iso(),
            "state": "separated",
            "source": {"filename": "gain_sine_005.wav", "rel": "original/gain_sine_005.wav", "duration": 2.0,
                       "sample_rate": cls.SR, "channels": 2, "format": "wav", "size": 0},
            "options": {}, "stems": [],
        }
        stems = {}
        for key, src in (("quiet", cls.f_quiet), ("loud", cls.f_loud)):
            rel = f"stems/{key}.wav"
            shutil.copy2(src, pdir / rel)
            info = media.probe(pdir / rel)
            stems[key] = store.add_stem(
                project, kind="vocals", label=key, rel=rel,
                duration=info["duration"], sample_rate=info["sample_rate"], channels=info["channels"],
            )
        store.save_project(project)
        cls.pid, cls.pdir, cls.stems = pid, pdir, stems
        print(f"\n[setup:gain] sines 440 Hz (0.05/0.5/0.002) + project={pid}", flush=True)

    # ------------------------------------------------------------------ helpers
    def _run(self, params, label="gain", timeout=180):
        job = H.run_task(self.api, "export_mix", params, timeout=timeout, label=label)
        self.assertJobDone(job, label=label, log=False)
        res = job["result"]
        self.assertEqual(set(res), {"rel", "path", "duration"})
        return job, res, Path(res["path"])

    def _files(self, items, *, master=0.0, label="gain_files"):
        return self._run({"files": items, "format": "wav", "master_gain_db": master}, label=label)

    def _tracks(self, items, *, master=0.0, label="gain_tracks"):
        return self._run({"project_id": self.pid, "tracks": items, "format": "wav", "master_gain_db": master}, label=label)

    def _file(self, path, **kw):
        return {"path": str(path), **kw}

    def _stem(self, key, **kw):
        return {"stem_id": self.stems[key]["id"], **kw}

    def _decode(self, path):
        data, sr = H.read_audio(path)
        return np.asarray(data, dtype=np.float64), sr

    @staticmethod
    def _rms(x):
        return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))

    def _logs(self, job, kind="track"):
        if kind == "track":
            return [ln for ln in (job.get("log") or []) if "音轨「" in ln and "透亮度" in ln]
        return [ln for ln in (job.get("log") or []) if "主增益" in ln]

    # ------------------------------------------------------------------ T00 gain law + logs
    def test_00_gain_law_tracks_and_master(self):
        base, base_sr = self._decode(self._files([self._file(self.f_quiet)], label="gain:base")[2])
        self.assertEqual(base_sr, self.SR)
        base_rms = self._rms(base)
        base_peak = float(np.abs(base).max())
        self.assertGreater(base_rms, 0.03)
        # ---- per-track gain_db: actual RMS/amplitude ratio == 10^(dB/20)
        for db in (24.0, 12.0, 0.0, -12.0, -24.0):
            expect = self.EXPECT[db]
            job, res, out = self._files([self._file(self.f_quiet, gain_db=db)], label=f"gain:track_{db:+.0f}")
            y, sr = self._decode(out)
            self.assertEqual((sr, y.shape), (self.SR, base.shape))
            self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
            ratio = self._rms(y) / base_rms
            self.assertAlmostEqual(ratio, expect, delta=expect * 0.005, msg=f"track {db:+.0f} dB RMS ratio {ratio:.6f} vs {expect:.6f}")
            peak_ratio = float(np.abs(y).max()) / base_peak
            self.assertAlmostEqual(peak_ratio, expect, delta=expect * 0.008, msg=f"track {db:+.0f} dB peak ratio {peak_ratio:.6f}")
            logs = self._logs(job, "track")
            self.assertEqual(len(logs), 1)
            self.assertIn(f"增益 {db:+.1f} dB", logs[0], f"track log must show 增益 {db:+.1f} dB")
            self.assertNotIn("警告：混音峰值", "\n".join(job.get("log") or []), f"quiet sine at {db:+.0f} dB must not clip")
        # headline constants: +24 ~= 15.847x, -24 ~= 0.0631x
        r24 = self._rms(self._decode(self._files([self._file(self.f_quiet, gain_db=24.0)], label="gain:r24")[2])[0]) / base_rms
        rm24 = self._rms(self._decode(self._files([self._file(self.f_quiet, gain_db=-24.0)], label="gain:rm24")[2])[0]) / base_rms
        self.assertAlmostEqual(r24, self.EXPECT_24, delta=0.02, msg=f"+24 dB should be ~15.85x, got {r24:.5f}")
        self.assertAlmostEqual(rm24, self.EXPECT_M24, delta=0.0005, msg=f"-24 dB should be ~0.0631x, got {rm24:.6f}")
        # ---- master_gain_db: same law, summary log 主增益 +24.0 dB / -24.0 dB
        for db in (24.0, 12.0, 0.0, -12.0, -24.0):
            expect = self.EXPECT[db]
            job, res, out = self._files([self._file(self.f_quiet)], master=db, label=f"gain:master_{db:+.0f}")
            y, _ = self._decode(out)
            ratio = self._rms(y) / base_rms
            self.assertAlmostEqual(ratio, expect, delta=expect * 0.005, msg=f"master {db:+.0f} dB RMS ratio {ratio:.6f} vs {expect:.6f}")
            self.assertIn(f"主增益 {db:+.1f} dB", "\n".join(job.get("log") or []), f"summary log must show 主增益 {db:+.1f} dB")
            self.assertNotIn("警告：混音峰值", "\n".join(job.get("log") or []))
        # ---- tracks vs files: identical sources + params -> byte-identical WAV
        for db in (24.0, -24.0):
            _, _, out_f = self._files([self._file(self.f_quiet, gain_db=db)], master=db, label=f"gain:tf_files_{db:+.0f}")
            _, _, out_t = self._tracks([self._stem("quiet", gain_db=db)], master=db, label=f"gain:tf_tracks_{db:+.0f}")
            self.assertEqual(sha(out_f), sha(out_t), f"tracks/files must be byte-identical for gain={db:+.0f}, master={db:+.0f}")
        # ---- combined +24 track AND +24 master on a tiny sine: 10^(48/20) = 251.19x (no clipping)
        tiny_base, _ = self._decode(self._files([self._file(self.f_tiny)], label="gain:tiny_base")[2])
        job_c, res_c, out_c = self._files([self._file(self.f_tiny, gain_db=24.0)], master=24.0, label="gain:tiny_24_24")
        yc, _ = self._decode(out_c)
        ratio_c = self._rms(yc) / self._rms(tiny_base)
        self.assertAlmostEqual(ratio_c, 10.0 ** (48.0 / 20.0), delta=10.0 ** (48.0 / 20.0) * 0.005,
                               msg=f"+24 track + +24 master should be ~251.19x, got {ratio_c:.3f}")
        self.assertLess(float(np.abs(yc).max()), 1.0, "tiny sine at +48 dB total should stay below 0 dBFS")
        logs_c = "\n".join(job_c.get("log") or [])
        self.assertIn("增益 +24.0 dB", logs_c)
        self.assertIn("主增益 +24.0 dB", logs_c)
        self.assertNotIn("警告：混音峰值", logs_c)
        print(f"\n[evidence] gain law: track +24 ratio={r24:.5f} (expect 15.84893), -24 ratio={rm24:.6f} (expect 0.063096); +24&+24 tiny ratio={ratio_c:.2f}; tracks/files SHA equal", flush=True)

    # ------------------------------------------------------------------ T01 default/0 bit-identical + clamp
    def test_01_default_zero_and_out_of_range_clamp(self):
        # 0 dB / omitted -> identical bytes; explicit 0 == omitted; matches legacy reference
        items = [self._file(self.f_quiet)]
        legacy = _legacy_reference([(self.f_quiet, 0.0, 0.0, False)], master_db=0.0)
        ref_path = self.ups / "_expected_gain_legacy.wav"
        media.write_wav_pcm16(ref_path, legacy, self.SR)
        expected_sha = sha(ref_path)
        job0, _, out0 = self._files(items, label="gain:default")
        self.assertEqual(sha(out0), expected_sha, "default 0 dB must be bit-identical to the legacy reference")
        for label, kw in (
            ("explicit0", dict(gain_db=0.0, master=0.0)),
            ("explicit0_int", dict(gain_db=0, master=0)),
            ("string0", dict(gain_db="0", master="0")),
        ):
            items_v = [self._file(self.f_quiet, gain_db=kw["gain_db"])]
            _, _, out_v = self._files(items_v, master=kw["master"], label=f"gain:zero_{label}")
            self.assertEqual(sha(out_v), expected_sha, f"{label}: gain_db=0 / master=0 must be bit-identical to default")
        # +24 is accepted verbatim (not clamped away) and is NOT equal to 0 dB
        _, _, out_24 = self._files([self._file(self.f_quiet, gain_db=24.0)], label="gain:accepted24")
        self.assertNotEqual(sha(out_24), expected_sha, "+24 dB must actually change the output")
        # clamp: +30 / +24.5 -> +24 (bit-identical to +24, log shows effective +24.0)
        for raw in (30, 24.5, 100):
            job, _, out = self._files([self._file(self.f_quiet, gain_db=raw)], label=f"gain:clamp_track_{raw}")
            self.assertEqual(sha(out), sha(out_24), f"track gain_db={raw} must clamp to +24 (same bytes as +24)")
            self.assertIn("增益 +24.0 dB", "\n".join(job.get("log") or []), f"log must show clamped 增益 +24.0 dB for {raw}")
        # clamp lower bound: -100 -> -80 (bit-identical to -80, log -80.0); -24 stays -24
        _, _, out_m80 = self._files([self._file(self.f_quiet, gain_db=-80.0)], label="gain:-80")
        token = "gain:clamp_low"
        for raw in (-100, -81, -80.5):
            job, _, out = self._files([self._file(self.f_quiet, gain_db=raw)], label=f"{token}_{raw}")
            self.assertEqual(sha(out), sha(out_m80), f"track gain_db={raw} must clamp to -80 (same bytes as -80)")
            self.assertIn("增益 -80.0 dB", "\n".join(job.get("log") or []))
        _, _, out_m24 = self._files([self._file(self.f_quiet, gain_db=-24.0)], label="gain:m24")
        self.assertNotEqual(sha(out_m24), sha(out_m80), "-24 dB must not be clamped to -80")
        # master clamp: +30 -> +24, -100 -> -80 (summary log shows 主增益 +24.0 / -80.0 dB)
        _, _, out_m24_master = self._files([self._file(self.f_quiet)], master=24.0, label="gain:master24")
        for raw in (30, 24.5):
            job, _, out = self._files([self._file(self.f_quiet)], master=raw, label=f"gain:clamp_master_{raw}")
            self.assertEqual(sha(out), sha(out_m24_master), f"master_gain_db={raw} must clamp to +24")
            self.assertIn("主增益 +24.0 dB", "\n".join(job.get("log") or []))
        _, _, out_m80_master = self._files([self._file(self.f_quiet)], master=-80.0, label="gain:master_m80")
        job_l, _, out_l = self._files([self._file(self.f_quiet)], master=-100.0, label="gain:clamp_master_low")
        self.assertEqual(sha(out_l), sha(out_m80_master), "master_gain_db=-100 must clamp to -80")
        self.assertIn("主增益 -80.0 dB", "\n".join(job_l.get("log") or []))
        # tracks mode default == files default and explicit 0 -> same legacy bytes
        _, _, out_t = self._tracks([self._stem("quiet")], label="gain:tracks_default")
        self.assertEqual(sha(out_t), expected_sha, "tracks mode default 0 dB must equal legacy bytes")
        print(f"\n[evidence] default/0 dB SHA==legacy; clamp: +30/+24.5/+100 == +24, -100/-81/-80.5 == -80 (bytes equal, logs show effective)", flush=True)

    # ------------------------------------------------------------------ T02 clipping: hard limit + warning
    def test_02_clipping_hard_limit_and_warning(self):
        # baseline loud sine (amp 0.5) -> reference for clipping expectation
        base, _ = self._decode(self._files([self._file(self.f_loud)], label="gain:loud_base")[2])
        expect_clip = np.clip(base * 10.0 ** (24.0 / 20.0), -1.0, 1.0)
        # A) track +24 dB: peak 7.92 -> hard-limited to ±1, warning logged, export completes
        job, res, out = self._files([self._file(self.f_loud, gain_db=24.0)], label="gain:clip_track24")
        y, sr = self._decode(out)
        self.assertEqual((sr, y.shape), (self.SR, base.shape))
        self.assertAlmostEqual(res["duration"], 2.0, delta=0.01)
        self.assertLessEqual(float(np.abs(y).max()), 1.0 + 1e-6, "export must be hard-limited to <= 0 dBFS")
        self.assertGreaterEqual(float(np.abs(y).max()), 0.999, "clipped output should reach full scale")
        err = float(np.abs(y - expect_clip).max())
        self.assertLess(err, 1e-3, f"clipped output should equal clip(sine*10^(24/20)) (maxerr {err:.2e})")
        logs = "\n".join(job.get("log") or [])
        self.assertIn("[混音] 警告：混音峰值", logs, "clipping must produce the peak warning")
        self.assertIn("超过 0 dBFS", logs)
        self.assertIn("个采样将被削波", logs)
        self.assertIn("建议降低音量或主增益", logs)
        import re as _re

        m = _re.search(r"(\d+) 个采样将被削波", logs)
        self.assertIsNotNone(m)
        self.assertGreater(int(m.group(1)), 100000, "a 0.5-amp sine at +24 dB should clip many samples")
        self.assertIn("增益 +24.0 dB", logs)
        # B) master +24 dB: same clipping + warning; result structure unchanged
        job_m, res_m, out_m = self._files([self._file(self.f_loud)], master=24.0, label="gain:clip_master24")
        ym, _ = self._decode(out_m)
        self.assertLessEqual(float(np.abs(ym).max()), 1.0 + 1e-6)
        self.assertLess(float(np.abs(ym - expect_clip).max()), 1e-3)
        logs_m = "\n".join(job_m.get("log") or [])
        self.assertIn("[混音] 警告：混音峰值", logs_m)
        self.assertIn("主增益 +24.0 dB", logs_m)
        self.assertEqual(set(res_m), {"rel", "path", "duration"})
        # C) track +24 AND master +24 on the loud sine: harder clipping, still limited to ±1, still one warning
        job_c, _, out_c = self._files([self._file(self.f_loud, gain_db=24.0)], master=24.0, label="gain:clip_both24")
        yc, _ = self._decode(out_c)
        self.assertLessEqual(float(np.abs(yc).max()), 1.0 + 1e-6)
        self.assertGreaterEqual(float(np.abs(yc).max()), 0.999)
        self.assertIn("[混音] 警告：混音峰值", "\n".join(job_c.get("log") or []))
        # D) negative gains never clip; quiet sine at +24 stays below full scale and logs the peak (no warning)
        job_q, _, out_q = self._files([self._file(self.f_quiet, gain_db=24.0)], label="gain:quiet24")
        yq, _ = self._decode(out_q)
        self.assertLess(float(np.abs(yq).max()), 0.8)
        logs_q = "\n".join(job_q.get("log") or [])
        self.assertNotIn("警告：混音峰值", logs_q, "quiet +24 dB (peak ~0.79) must not warn")
        self.assertIn("[混音] 混音峰值 0.792", logs_q)
        job_neg, _, out_neg = self._files([self._file(self.f_loud, gain_db=-24.0)], label="gain:loud_m24")
        yn, _ = self._decode(out_neg)
        self.assertLess(float(np.abs(yn).max()), 0.05)
        self.assertNotIn("警告：混音峰值", "\n".join(job_neg.get("log") or []))
        self.assertIn("增益 -24.0 dB", "\n".join(job_neg.get("log") or []))
        print(f"\n[evidence] clipping: +24 track peak->1.000, maxerr vs clip ref={err:.2e}, warning={m.group(0)}; +24&+24 clipped too; quiet+24 peak={float(np.abs(yq).max()):.3f} no warning", flush=True)

if __name__ == "__main__":
    unittest.main(verbosity=2)
