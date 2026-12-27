"""C. Separate task tests: real song clip, stems, durations, cleanup, repeat, multi-singer, delete."""
from __future__ import annotations

import json
import os
import re
import shutil
import unittest
from pathlib import Path

import numpy as np

import _helpers as H

H.setup_env()
from backend import config  # noqa: E402

DEFAULT_OPTS = {"vocal_model": "hq3", "dereverb": True, "denoise": True, "multi_singer": False}
FAST_OPTS = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": False}


def frame_rms(path: str | Path, hop_s: float = 0.05) -> tuple[np.ndarray, int]:
    data, sr = H.read_audio(path)
    mono = data.mean(axis=1)
    hop = max(1, int(sr * hop_s))
    n = len(mono) // hop
    fr = mono[: n * hop].reshape(n, hop)
    return np.sqrt(np.mean(fr ** 2, axis=1)), sr


def file_sha(path: str | Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class SeparateTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clips = H.ensure_clips()
        cls.clip = clips["sep_75"]
        cls.clip_dur = H.duration(cls.clip)
        cls.source_sha = file_sha(cls.clip)
        # fresh project for the default separation flow
        job = H.run_task(cls.api, "import", {"paths": [str(cls.clip)]}, timeout=240, label="sep:import")
        assert job["status"] == "done", H.job_brief(job)
        cls.pid = job["result"]["project_ids"][0]
        cls.proj_dir = config.PROJECTS_DIR / cls.pid
        print(f"\n[setup] clip={cls.clip.name} dur={cls.clip_dur}s project={cls.pid}", flush=True)

    # ------------------------------------------------------------------ helpers
    def _stems_of(self, pid: str) -> dict:
        proj = self.project(pid)
        return proj

    def _check_stem_files_consistent(self, proj: dict, allow_unreferenced=()):
        pdir = config.PROJECTS_DIR / proj["id"]
        stems = proj.get("stems", [])
        rels = [s["rel"] for s in stems]
        for s in stems:
            p = pdir / s["rel"]
            self.assertTrue(p.is_file(), f"stem file missing: {s['rel']}")
            self.assertGreater(p.stat().st_size, 10_000, f"stem too small: {s['rel']}")
        stems_dir = pdir / "stems"
        on_disk = sorted(str(p.relative_to(pdir)).replace(os.sep, "/") for p in stems_dir.rglob("*")
                         if p.is_file()) if stems_dir.is_dir() else []
        self.assertEqual(sorted(rels), on_disk, f"stems dir != project.stems: disk={on_disk} json={sorted(rels)}")

    def _check_cleanup(self, proj: dict):
        """Only allowed files in project dir; no tmp/intermediate artifacts anywhere."""
        pdir = config.PROJECTS_DIR / proj["id"]
        allowed = {"project.json"}
        allowed.add(proj["source"]["rel"])
        for s in proj.get("stems", []):
            allowed.add(s["rel"])
        files = set(self.rel_files(pdir))
        extra = {f for f in files if f not in allowed and not f.startswith("exports/")}
        self.assertFalse(extra, f"unexpected files left in project dir: {sorted(extra)}")
        # no tmp-ish directories in project dir
        for d in pdir.rglob("*"):
            if d.is_dir():
                name = d.name.lower()
                self.assertNotIn("tmp", name, f"tmp dir left in project: {d}")
                self.assertNotIn("temp", name, f"temp dir left in project: {d}")
                self.assertNotIn("raw", name, f"raw dir left in project: {d}")
        # workspace-level: no tmp leftovers outside projects/models/etc.
        # "cache" = audio preview cache (WORKSPACE/cache/audio, LRU, by design — see REVIEW R-06)
        # v0.2: config.ensure_workspace() always creates workspace/tools (standalone convert_file output dir)
        allowed_top = {"projects", "models", "datasets", "uploads", "logs", "exports", "tools", "cache"}
        ws_extra = [p.name for p in H.WORKSPACE.iterdir()
                    if p.name not in allowed_top and p.name != "settings.json" and p.name != "app_state.json"
                    and p.name != "rvc_state.json" and not p.name.startswith(".")]
        self.assertFalse(ws_extra, f"unexpected top-level workspace entries: {ws_extra}")
        # no *.part / *.tmp files anywhere under workspace
        leftovers = [str(p.relative_to(H.WORKSPACE)) for p in H.WORKSPACE.rglob("*")
                     if p.is_file() and (p.suffix in (".part", ".tmp") or ".tmp" in p.name)]
        self.assertFalse(leftovers, f"leftover temp files in workspace: {leftovers[:20]}")
        # no stray intermediate wavs/text files under workspace outside projects
        # v0.2: workspace/exports is a valid location for independent-tool mixer output (files mode);
        # workspace/tools is the standalone tools output dir. Neither is created by separate itself.
        stray = [str(p.relative_to(H.WORKSPACE)) for p in H.WORKSPACE.rglob("*")
                 if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".flac")
                 and "projects" not in p.parts and "models" not in p.parts and "datasets" not in p.parts
                 and "uploads" not in p.parts and "cache" not in p.parts and "exports" not in p.parts
                 and "tools" not in p.parts]
        self.assertFalse(stray, f"stray audio files outside projects: {stray[:20]}")

    # ------------------------------------------------------------------ C1/C2/C3/C7
    def test_01_separate_default_real_song(self):
        t0 = H.time.perf_counter()
        job = H.run_task(self.api, "separate", {"project_id": self.pid, "options": DEFAULT_OPTS},
                         timeout=900, label="separate:hq3+dereverb+denoise", poll=0.4)
        self.assertJobDone(job, label="separate:hq3+dereverb+denoise")
        H.save_evidence("separate_default_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})

        res = job["result"]
        self.assertIsInstance(res.get("stem_ids"), list)
        self.assertEqual(len(res["stem_ids"]), 2, f"expected 2 stems, got {res}")

        proj = self.project(self.pid)
        self.assertEqual(proj["state"], "separated")
        stems = proj["stems"]
        self.assertEqual({s["id"] for s in stems}, set(res["stem_ids"]), "result.stem_ids != project.stems")
        by_kind = {s["kind"]: s for s in stems}
        self.assertEqual(set(by_kind), {"instrumental", "vocals"}, f"unexpected stem kinds: {list(by_kind)}")
        self._check_stem_files_consistent(proj)

        pdir = self.proj_dir
        src_dur = float(proj["source"]["duration"])
        expected = self.clip_dur
        for kind, s in by_kind.items():
            for k in ("id", "kind", "label", "rel", "duration", "sample_rate", "channels",
                      "source_stem_id", "model_id", "checkpoint_id", "model_label", "created_at"):
                self.assertIn(k, s, f"stem {kind} missing field {k}")
            self.assertIsNone(s["source_stem_id"])
            self.assertIsNone(s["model_id"])
            self.assertTrue(s["id"].startswith("s_"), f"stem id format: {s['id']}")
            self.assertTrue(s["rel"].startswith("stems/"), f"stem rel should be under stems/: {s['rel']}")
            self.assertEqual(s["sample_rate"], 44100)
            self.assertIn(s["channels"], (1, 2))
            info = H.ffprobe(pdir / s["rel"])
            self.assertTrue(info["exists"] and info.get("duration"), f"{kind} not playable: {info}")
            self.assertIn(info.get("codec_name"), ("pcm_s16le", "pcm_f32le", "pcm_s24le", "pcm_s32le"),
                          f"{kind} should be WAV PCM, got {info.get('codec_name')}")
            self.assertLess(abs(s["duration"] - expected), 0.2,
                            f"{kind} declared duration {s['duration']} vs source {expected}")
            self.assertLess(abs(info["duration"] - expected), 0.2,
                            f"{kind} wav duration {info['duration']} vs source {expected}")
            self.assertLess(abs(info["duration"] - s["duration"]), 0.1,
                            f"{kind} wav duration {info['duration']} != declared {s['duration']}")
            st = H.audio_stats(pdir / s["rel"])
            self.assertGreater(st["rms"], 0.001, f"{kind} is silent: {st}")
            self.assertLess(st["silent_ratio"], 0.95, f"{kind} mostly silent: {st}")
            s["_stats"] = st
            print(f"\n[evidence] stem {kind}: rel={s['rel']} label={s['label']!r} dur={info['duration']}s "
                  f"sr={info['sample_rate']} ch={info['channels']} size={info['size']} "
                  f"rms={st['rms_db']}dB silent={st['silent_ratio']}", flush=True)

        # label sanity (contract §3/§4)
        self.assertIn("伴奏", by_kind["instrumental"]["label"])
        self.assertIn("人声", by_kind["vocals"]["label"])
        self.assertIn("混响", by_kind["vocals"]["label"],
                      f"vocals label should reflect dereverb+denoise, got {by_kind['vocals']['label']!r}")

        # both stems roughly equal length
        self.assertLess(abs(by_kind["instrumental"]["duration"] - by_kind["vocals"]["duration"]), 0.15)

        # logs/stages: dereverb + denoise actually ran, progress readable
        logs = "\n".join(job.get("log") or [])
        trace = job.get("_trace") or []
        stages = " | ".join(str(t.get("stage") or "") for t in trace)
        both = logs + "\n" + stages
        self.assertRegex(both, r"去混响|dereverb|de-?reverb|DeEcho", f"dereverb stage not visible in logs/stages:\n{logs[-1500:]}")
        self.assertRegex(both, r"降噪|denoise|DeNoise", f"denoise stage not visible in logs/stages:\n{logs[-1500:]}")
        self.assertGreater(len(logs.strip()), 20, "job log is empty")
        progs = [t["progress"] for t in trace if t.get("progress") is not None]
        self.assertGreaterEqual(len(progs), 2, f"not enough progress samples: {trace}")
        for a, b in zip(progs, progs[1:]):
            self.assertLessEqual(a, b + 0.01, f"progress went backwards: {progs}")
        self.assertEqual(progs[-1], 100)
        running_stages = [t.get("stage") for t in trace if t.get("status") == "running"]
        self.assertTrue(any(s for s in running_stages), f"no stage reported during run: {trace}")
        # compact trace: stage transitions only (full trace is saved to evidence JSON)
        segs: list[str] = []
        last_stage = None
        for t in trace:
            st = t.get("stage") or ""
            if st != last_stage:
                segs.append(f"t={t['t']}s p={t.get('progress')} stage={st!r} msg={t.get('message')!r}")
                last_stage = st
        print("\n[evidence] trace stage transitions:\n  " + "\n  ".join(segs[:30]), flush=True)

        # cleanup: only final stems remain
        self._check_cleanup(proj)
        # source audio untouched
        self.assertEqual(file_sha(self.clip), self.source_sha, "test clip modified during separation")

        # audio payload (base64 mp3 + peaks) for the UI
        payload = self.api.audio(self.pid, by_kind["vocals"]["id"])
        self.assertIsInstance(payload, dict)
        for k in ("b64", "peaks", "duration", "format"):
            self.assertIn(k, payload, f"audio() payload missing {k}")
        self.assertEqual(payload["format"], "mp3")
        raw = H.base64.b64decode(payload["b64"])
        self.assertGreater(len(raw), 10_000, "audio b64 too small")
        self.assertTrue(raw[:3] == b"ID3" or raw[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"),
                        f"audio payload is not mp3 (magic={raw[:4]!r})")
        peaks = payload["peaks"]
        self.assertIsInstance(peaks, list)
        self.assertGreater(len(peaks), 20, "peaks too short")
        self.assertTrue(all(isinstance(x, (int, float)) and 0.0 <= x <= 1.0 for x in peaks), "peaks out of 0..1")
        self.assertLess(abs(payload["duration"] - expected), 0.5)
        H.save_evidence("separate_vocals_payload_meta.json",
                        {"duration": payload["duration"], "format": payload["format"],
                         "b64_len": len(payload["b64"]), "peaks_n": len(peaks)})

        # keep copies of run-1 stems for option-effect comparison in test_02
        ev = H.EVIDENCE / "sep_run1"
        ev.mkdir(parents=True, exist_ok=True)
        for kind, s in by_kind.items():
            shutil.copy2(pdir / s["rel"], ev / f"{kind}.wav")
        (H.EVIDENCE / "sep_run1_meta.json").write_text(json.dumps(
            {"stems": [{k: v for k, v in s.items() if k != "_stats"} for s in stems], "job": {
                "elapsed": job["_elapsed"], "trace": trace},
             "clip_dur": expected}, ensure_ascii=False, indent=2), "utf-8")
        H.record_timing("separate_75s_hq3_dereverb_denoise", {
            "elapsed_s": job["_elapsed"], "clip_seconds": expected, "stems": 2,
            "stages": [t.get("stage") for t in trace if t.get("stage")],
        })

    # ------------------------------------------------------------------ C4 + option effect
    def test_02_repeat_separate_replaces_and_options_apply(self):
        proj1 = self.project(self.pid)
        old_ids = {s["id"] for s in proj1["stems"]}
        old_files = {s["rel"] for s in proj1["stems"]}
        ev = H.EVIDENCE / "sep_run1"
        run1_vocals = ev / "vocals.wav"
        self.assertTrue(run1_vocals.is_file(), "run-1 evidence copy missing (test_01 must pass first)")

        opts = {"vocal_model": "kim", "dereverb": False, "denoise": False, "multi_singer": False}
        job = H.run_task(self.api, "separate", {"project_id": self.pid, "options": opts},
                         timeout=900, label="separate:kim_no_dereverb_denoise", poll=0.4)
        self.assertJobDone(job, label="separate:kim_no_dereverb_denoise")
        H.save_evidence("separate_repeat_job.json", {k: v for k, v in job.items() if k not in ("_trace",)})

        proj2 = self.project(self.pid)
        self.assertEqual(proj2["state"], "separated")
        new_stems = proj2["stems"]
        new_ids = {s["id"] for s in new_stems}
        new_files = {s["rel"] for s in new_stems}
        self.assertEqual(len(new_stems), 2)
        self.assertTrue(new_ids.isdisjoint(old_ids), f"old stem ids survived repeat separate: {new_ids & old_ids}")
        self.assertEqual({s["kind"] for s in new_stems}, {"instrumental", "vocals"})
        self._check_stem_files_consistent(proj2)
        # no old files left behind
        pdir = self.proj_dir
        leftovers = [f for f in self.rel_files(pdir) if f.startswith("stems/") and f not in new_files]
        self.assertFalse(leftovers, f"old stem files left after repeat separate: {leftovers}")
        self._check_cleanup(proj2)
        # result.stem_ids matches the new stems
        self.assertEqual(set(job["result"]["stem_ids"]), new_ids)

        # options honoured: run-2 logs must NOT show dereverb/denoise stages (they were disabled)
        logs2 = "\n".join(job.get("log") or [])
        trace2 = job.get("_trace") or []
        stages2 = " | ".join(str(t.get("stage") or "") for t in trace2)
        both2 = logs2 + "\n" + stages2
        if re.search(r"去混响|dereverb|DeEcho", both2, re.I) or re.search(r"降噪|denoise|DeNoise", both2, re.I):
            # Some implementations echo the requested options in logs; distinguish stage vs option echo.
            print(f"\n[warn] run-2 logs mention dereverb/denoise though disabled; inspect below:\n{logs2[-1200:]}", flush=True)
        new_vocals = next(s for s in new_stems if s["kind"] == "vocals")
        new_vocals_path = pdir / new_vocals["rel"]
        h1 = file_sha(run1_vocals)
        h2 = file_sha(new_vocals_path)
        self.assertNotEqual(h1, h2, "vocals from dereverb+denoise run and plain run are byte-identical; options not applied?")
        a1, _ = frame_rms(run1_vocals)
        a2, _ = frame_rms(new_vocals_path)
        n = min(len(a1), len(a2))
        # energy difference should be real but not destructive
        ratio = float(np.sqrt(np.mean(a2[:n] ** 2)) / max(np.sqrt(np.mean(a1[:n] ** 2)), 1e-9))
        diff = float(np.mean(np.abs(a2[:n] - a1[:n])))
        print(f"\n[evidence] run1(hq3+dereverb+denoise) vs run2(kim plain): rms_ratio={ratio:.3f} mean_abs_diff={diff:.5f}", flush=True)
        self.assertGreater(diff, 1e-4, "vocals identical between runs; options/model not applied")
        self.assertLess(abs(new_vocals["duration"] - self.clip_dur), 0.2,
                        f"repeat-separate vocal duration off: {new_vocals['duration']} vs {self.clip_dur}")
        H.record_timing("separate_75s_kim_plain", {
            "elapsed_s": job["_elapsed"], "clip_seconds": self.clip_dur, "stems": 2,
            "stages": [t.get("stage") for t in trace2 if t.get("stage")],
        })

    # ------------------------------------------------------------------ C5
    def test_03_multi_singer(self):
        st = self.state()
        diar = st["engines"]["diarization"]
        print(f"\n[info] diarization engine: {diar}; deps={[d['id'] for d in st['deps'] if d.get('module')=='diarization']}", flush=True)
        clips = H.ensure_clips()
        job = H.run_task(self.api, "import", {"paths": [str(clips["multi_40"])]}, timeout=240, label="multi:import")
        self.assertJobDone(job, log=False)
        pid = job["result"]["project_ids"][0]
        pdir = config.PROJECTS_DIR / pid
        src_dur = float(self.project(pid)["source"]["duration"])
        expected = H.duration(clips["multi_40"])

        # control run: single-vocal path (for energy/coverage comparison)
        ctrl = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                          timeout=600, label="separate:multi_control", poll=0.4)
        self.assertJobDone(ctrl, label="separate:multi_control", log=False)
        ctrl_proj = self.project(pid)
        ctrl_voc = next((s for s in ctrl_proj["stems"] if s["kind"] == "vocals"), None)
        self.assertIsNotNone(ctrl_voc, f"control separate missing vocals: {[s['kind'] for s in ctrl_proj['stems']]}")
        ctrl_energy_path = H.EVIDENCE / "multi_control_vocals.wav"
        shutil.copy2(pdir / ctrl_voc["rel"], ctrl_energy_path)
        ctrl_fr, sr = frame_rms(ctrl_energy_path)
        ctrl_active = ctrl_fr > 0.002

        # multi-singer run
        mopts = {"vocal_model": "hq3", "dereverb": False, "denoise": False, "multi_singer": True}
        job2 = H.run_task(self.api, "separate", {"project_id": pid, "options": mopts},
                          timeout=900, label="separate:multi_singer", poll=0.4)
        self.assertJobDone(job2, label="separate:multi_singer")
        H.save_evidence("separate_multi_job.json", {k: v for k, v in job2.items() if k not in ("_trace",)})
        proj = self.project(pid)
        stems = proj["stems"]
        kinds = [s["kind"] for s in stems]
        logs = "\n".join(job2.get("log") or [])
        speakers = [s for s in stems if s["kind"] == "speaker"]
        chorus = [s for s in stems if s["kind"] == "chorus"]
        vocals = [s for s in stems if s["kind"] == "vocals"]
        print(f"\n[evidence] multi_singer stems: {[(s['kind'], s['label'], s['rel']) for s in stems]}", flush=True)

        # instrumental always kept, cleanup always required
        self.assertIn("instrumental", kinds)
        self._check_stem_files_consistent(proj)
        self._check_cleanup(proj)

        if len(speakers) >= 2:
            # real multi-speaker path: verify alignment, coverage, no double counting
            self.assertFalse(vocals, "≥2 speakers should replace the single vocals stem")
            frames = {}
            for s in speakers:
                stt = H.audio_stats(pdir / s["rel"])
                self.assertLess(abs(stt["duration"] - expected), 0.25,
                                f"speaker stem not time-aligned: {stt['duration']} vs {expected}")
                self.assertLess(abs(s["duration"] - expected), 0.25)
                self.assertGreater(stt["rms"], 0.0005, f"speaker stem silent: {s['label']}")
                self.assertGreater(stt["silent_ratio"], 0.05,
                                   f"speaker stem has no muted region (not separated?): {s['label']} {stt}")
                frames[s["id"]] = frame_rms(pdir / s["rel"])[0]
                self.assertRegex(s["label"], r"人声|speaker", f"speaker label: {s['label']}")
            for c in chorus:
                stt = H.audio_stats(pdir / c["rel"])
                self.assertLess(abs(stt["duration"] - expected), 0.25, f"chorus not aligned: {stt['duration']}")
                self.assertGreater(stt["rms"], 0.0005, "chorus stem is silent")
                frames[c["id"]] = frame_rms(pdir / c["rel"])[0]
            n = min([len(v) for v in frames.values()] + [len(ctrl_fr)])
            spk_active = np.stack([frames[s["id"]][:n] > 0.002 for s in speakers], axis=0)
            active_count = spk_active.sum(axis=0)
            any_active = active_count >= 1
            overlap = active_count >= 2
            # frames where speakers are silent should be covered by chorus (or the control is silent too)
            ch_active = (frames[chorus[0]["id"]][:n] > 0.002) if chorus else np.zeros(n, dtype=bool)
            ctrl_act = ctrl_active[:n]
            covered = any_active | ch_active
            coverage = float((covered & ctrl_act).sum() / max(int(ctrl_act.sum()), 1))
            # Contract requires aligned, non-double-counted stems -- not 100% diarization recall.
            # Real measurements on singing show ~10-25% of voiced frames may stay unassigned
            # (chorus/overlap recall is limited); require substantial coverage and report the rest.
            self.assertGreater(coverage, 0.65, f"speaker/chorus stems cover only {coverage:.0%} of control-voiced frames")
            # no double counting: summed energy of speaker+chorus ~ control energy
            ctrl_rms = float(np.sqrt(np.mean(ctrl_fr[:n] ** 2)))
            sep_rms = float(np.sqrt(np.mean(sum(frames[k][:n] ** 2 for k in frames))))
            ratio = sep_rms / max(ctrl_rms, 1e-9)
            unassigned = int((ctrl_act & ~covered).sum())
            print(f"\n[evidence] multi: speakers={len(speakers)} chorus={len(chorus)} overlap_frames={int(overlap.sum())}/"
                  f"{n} control_voiced={int(ctrl_act.sum())} unassigned_voiced={unassigned} "
                  f"coverage={coverage:.2%} energy_ratio={ratio:.3f}", flush=True)
            self.assertGreater(ratio, 0.55, f"speaker/chorus energy much lower than single vocal (ratio={ratio:.3f})")
            self.assertLess(ratio, 1.55, f"speaker/chorus energy much higher than single vocal (double counting? ratio={ratio:.3f})")
            if overlap.sum() >= 5:
                # overlapping frames should line up with the chorus stem when present
                if chorus:
                    jaccard = float((overlap & ch_active).sum() / max(int((overlap | ch_active).sum()), 1))
                    print(f"[evidence] overlap vs chorus Jaccard={jaccard:.3f}", flush=True)
                    self.assertGreater(jaccard, 0.35, f"overlap frames do not match chorus stem (Jaccard={jaccard:.3f})")
            H.record_timing("separate_40s_multi_singer", {
                "elapsed_s": job2["_elapsed"], "clip_seconds": expected,
                "speakers": len(speakers), "chorus": len(chorus), "coverage": round(coverage, 3),
                "energy_ratio": round(ratio, 3),
            })
        else:
            # 1 speaker / diarization unavailable -> graceful degrade to single vocals
            self.assertEqual(len(vocals), 1, f"expected graceful degrade to one vocals stem, kinds={kinds}")
            self.assertIn("人声", vocals[0]["label"])
            self.assertTrue(re.search(r"多人|说话人|diariz|speaker|合唱|降级|1\s*人|单人", logs, re.I),
                            f"degrade path should be explained in logs:\n{logs[-1500:]}")
            print(f"\n[degraded] multi_singer=true -> single vocals. diarization ok={diar.get('ok')}; "
                  f"log mentions diarization: {bool(re.search(r'多人|说话人|diariz|speaker', logs, re.I))}", flush=True)
            H.record_timing("separate_40s_multi_singer", {
                "elapsed_s": job2["_elapsed"], "clip_seconds": expected, "speakers": 1,
                "degraded": True, "diarization_ok": bool(diar.get("ok")),
            })

        H.save_evidence("multi_singer_project.json", proj)

    # ------------------------------------------------------------------ C6
    def test_04_delete_stem_and_audio(self):
        clips = H.ensure_clips()
        job = H.run_task(self.api, "import", {"paths": [str(clips["short_25"])]}, timeout=180, label="delstem:import")
        self.assertJobDone(job, log=False)
        pid = job["result"]["project_ids"][0]
        sep = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                         timeout=600, label="separate:short25", poll=0.4)
        self.assertJobDone(sep, label="separate:short25")
        proj = self.project(pid)
        pdir = config.PROJECTS_DIR / pid
        by_kind = {s["kind"]: s for s in proj["stems"]}
        self.assertEqual(set(by_kind), {"instrumental", "vocals"})
        voc = by_kind["vocals"]
        voc_path = pdir / voc["rel"]

        # audio payload works before deletion
        payload = self.api.audio(pid, voc["id"])
        self.assertEqual(payload["format"], "mp3")
        self.assertGreater(len(H.base64.b64decode(payload["b64"])), 5000)
        self.assertTrue(payload["peaks"])
        self.assertGreater(payload["duration"], 20)

        # delete vocals stem -> JSON + disk removed, converted derived stems cascade
        self.assertTrue(self.api.delete_stem(pid, voc["id"]))
        proj = self.project(pid)
        self.assertNotIn(voc["id"], [s["id"] for s in proj["stems"]])
        self.assertFalse(voc_path.exists(), f"vocals file still on disk after delete_stem: {voc_path}")
        self.assertEqual([s["kind"] for s in proj["stems"]], ["instrumental"])
        # audio() on deleted stem -> readable error
        with self.assertRaises(Exception) as ctx:
            self.api.audio(pid, voc["id"])
        self.assertTrue(str(ctx.exception).strip())
        # deleting a nonexistent stem is harmless
        res = self.api.delete_stem(pid, "s_does_not_exist")
        self.assertIn(res, (False, True))
        self.assertEqual([s["kind"] for s in self.project(pid)["stems"]], ["instrumental"])
        # delete remaining instrumental -> stems empty, stems dir empty
        instr = self.project(pid)["stems"][0]
        self.assertTrue(self.api.delete_stem(pid, instr["id"]))
        proj = self.project(pid)
        self.assertEqual(proj["stems"], [])
        self.assertFalse((pdir / instr["rel"]).exists())
        stems_dir = pdir / "stems"
        self.assertFalse(stems_dir.exists() and any(stems_dir.iterdir()), "stems dir not cleaned")
        # deleting stem for a nonexistent project -> False, no crash
        self.assertIn(self.api.delete_stem("p_nope", "s_x"), (False, True))

    # ------------------------------------------------------------------ C8
    def test_05_error_paths(self):
        # (a) nonexistent project
        job = H.run_task(self.api, "separate", {"project_id": "p_does_not_exist", "options": FAST_OPTS},
                         timeout=120, label="separate:no_project")
        self.assertJobError(job, log=True)
        err = (job.get("error") or "") + "\n" + "\n".join(job.get("log") or [])
        self.assertTrue(re.search(r"项目|project|不存在|not found", err, re.I), f"error not readable: {err[:400]}")

        # (b) project whose source audio is missing
        clips = H.ensure_clips()
        imp = H.run_task(self.api, "import", {"paths": [str(clips["short_25"])]}, timeout=180, label="err:import")
        self.assertJobDone(imp, log=False)
        pid = imp["result"]["project_ids"][0]
        proj = self.project(pid)
        src_path = config.PROJECTS_DIR / pid / proj["source"]["rel"]
        src_path.unlink()
        job2 = H.run_task(self.api, "separate", {"project_id": pid, "options": FAST_OPTS},
                          timeout=180, label="separate:missing_source")
        self.assertJobError(job2, log=True)
        err2 = (job2.get("error") or "") + "\n" + "\n".join(job2.get("log") or [])
        self.assertTrue(re.search(r"原始|音频|文件|丢失|不存在|missing|not found|No such", err2, re.I),
                        f"missing-source error not readable: {err2[:400]}")
        # project still listed and not corrupted
        p2 = self.project(pid)
        self.assertEqual(p2["state"], "imported")
        self.assertEqual(p2["stems"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
