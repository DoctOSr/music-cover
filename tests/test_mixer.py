"""F. Mixer export tests: WAV format/duration/gain/pan/mute/master, mp3, errors, paths."""
from __future__ import annotations

import hashlib
import time
import unittest
from pathlib import Path

import numpy as np

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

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
        # exports live inside the project dir (lead ruling), not workspace/exports
        ws_exports = H.WORKSPACE / "exports"
        stray = [p.name for p in ws_exports.iterdir() if p.is_file()] if ws_exports.is_dir() else []
        self.assertFalse(stray, f"export leaked into workspace/exports: {stray}")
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
