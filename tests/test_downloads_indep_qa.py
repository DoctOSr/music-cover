"""QA independent verification for Issue #1 (v0.2.3; local candidate, unpublished).

Covers (independent of rvc's own ``test_downloads_v023.py`` — same contract, separate implementation):
  * ``rvc.deps()``: 6 required pretrained deps (contentvec bin+config, rmvpe, fcpe, f0G40k, f0D40k), optional
    ``swift`` never listed; URL order hf-mirror → ModelScope mirror(s) → huggingface with parallel ``sources``;
    exact ModelScope URLs from CONTRACT §10.3; mirror notes; existing files skipped.
  * ``downloads._download_to`` against a local HTTP stand-in: retry on HTTP 500; Range resume (``.part`` +
    ``.part.json``, 206/Content-Range); server ignoring Range (200 → overwrite); cross-URL stale ``.part`` discarded;
    Content-Length/truncation validation with ``.part`` kept; HTTP 416 drops the partial and retries fresh;
    success cleans ``.part``/meta; failure returns False.
  * ``downloads.download_missing``: optional deps skipped (log 跳过可选资源); per-URL fallback (first URL fails →
    second succeeds); one failed required dep does not abort others, final aggregate Chinese RuntimeError;
    ``download_deps_task`` returns downloaded ids and invalidates the probe cache; per-URL retry budget
    (hf-mirror 1 attempt, mirrors/HF 2 attempts).
  * Mirror evidence (hash-verified): local dev-layout models vs downloaded ModelScope mirror files
    (rmvpe 6d62215f… / f0G40k 3b2c4403… / f0D40k 6b6ab091… identical; contentvec MS 189 MB ffb0dc37… with config
    2ddde063… identical; fcpe MS b9aeaeb6…), plus rvc's ``/tmp/ms_test/verify_v023.json`` (HubertModel output
    equivalence maxdiff=0.0, fcpe load/infer) when present.
  * CLI ``scripts/download_models.py --list`` → currently 0 missing.

Runs offline except localhost; hash checks use files already downloaded by QA/rvc (skipped gracefully if absent).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import _helpers as H

H.setup_env()
from backend import downloads, rvc  # noqa: E402

TOOLS = Path("/Users/music/tool")
LOCAL_MODELS = TOOLS / "rvc" / "Applio" / "rvc" / "models"
MS_TEST = Path("/tmp/ms_test")
MS_QA = Path("/tmp/music-cover-qa/issue1-mirror")
BODY = b"0123456789abcdefghij"  # 20 bytes


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class _Job:
    def __init__(self):
        self.logs: list[str] = []
        self.reports: list[str] = []

    def log(self, line):
        self.logs.append(str(line))

    def report(self, progress=None, stage=None, message=None):
        if message:
            self.reports.append(str(message))

    @property
    def text(self):
        return "\n".join(self.logs)


class _Server:
    """Tiny threaded HTTP stand-in; route -> callable(handler, state) -> None."""

    def __init__(self):
        self.hits: list[tuple[str, str | None]] = []
        self.state: dict = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):  # noqa: D401 - silence
                pass

            def do_GET(self):  # noqa: N802
                rng = self.headers.get("Range")
                outer.hits.append((self.path, rng))
                route = self.path.split("?")[0]
                fn = ROUTES.get(route)
                if fn is None:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                fn(self, rng, outer)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _send(h, status: int, body: bytes, headers: dict | None = None, *, truncate_to: int | None = None):
    h.send_response(status)
    for k, v in (headers or {}).items():
        h.send_header(k, v)
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body[:truncate_to] if truncate_to is not None else body)
    h.wfile.flush()
    if truncate_to is not None:
        try:
            h.close_connection = True
        except Exception:
            pass


def _ok(h, rng, outer, body: bytes = BODY):
    if rng and rng.startswith("bytes="):
        start = int(rng[6:].split("-")[0])
        if start >= len(body):
            _send(h, 416, b"", {"Content-Range": f"bytes */{len(body)}"})
            return
        return _send(h, 206, body[start:], {"Content-Range": f"bytes {start}-{len(body) - 1}/{len(body)}"})
    return _send(h, 200, body)


def _ok_ignore_range(h, rng, outer, body: bytes = BODY):
    return _send(h, 200, body)


def _flaky2(h, rng, outer, body: bytes = BODY):
    key = "flaky2"
    n = outer.state.get(key, 0) + 1
    outer.state[key] = n
    if n <= 2:
        return _send(h, 500, b"err")
    return _send(h, 200, body)


def _trunc_once_then_resume(h, rng, outer, body: bytes = BODY):
    if rng and rng.startswith("bytes="):
        return _ok(h, rng, outer, body)
    key = "trunc_once"
    n = outer.state.get(key, 0) + 1
    outer.state[key] = n
    if n == 1:
        return _send(h, 200, body, truncate_to=7)  # Content-Length 20 but only 7 bytes -> IncompleteRead
    return _send(h, 200, body)


def _always500(h, rng, outer):
    return _send(h, 500, b"nope")


ROUTES = {
    "/ok": _ok,
    "/ok2": _ok,
    "/ignore-range": _ok_ignore_range,
    "/flaky2": _flaky2,
    "/trunc-once": _trunc_once_then_resume,
    "/always500": _always500,
}


class Issue1IndependentTest(H.QATestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.evidence: dict = {}

    def tearDown(self):
        if self.evidence:
            H.save_evidence("issue1_indep_evidence.json", self.evidence)

    # ------------------------------------------------------------------ 01 rvc.deps() contract
    def test_01_rvc_deps_contract_mirror_order_and_swift(self):
        tmp = Path(tempfile.mkdtemp(prefix="qa-issue1-rvc-", dir=str(H.WORKSPACE)))
        try:
            base = tmp / "rvc" / "models"
            base.mkdir(parents=True)
            orig = rvc.rvc_settings
            rvc.rvc_settings = lambda: {"rvc_dir": tmp}  # type: ignore[assignment]
            try:
                deps = rvc.deps()
                ids = [d["id"] for d in deps]
                self.assertEqual(ids, ["rvc.contentvec.bin", "rvc.contentvec.config", "rvc.rmvpe", "rvc.fcpe", "rvc.f0G40k", "rvc.f0D40k"], f"required deps unexpected: {ids}")
                self.assertNotIn("rvc.swift", ids, "optional swift must never be listed by deps()")
                for d in deps:
                    urls, srcs = d["urls"], d["sources"]
                    self.assertEqual(len(urls), len(srcs), f"urls/sources length mismatch: {d['id']}")
                    self.assertTrue(urls[0].startswith("https://hf-mirror.com/IAHispano/Applio/resolve/main/Resources/"), f"{d['id']} first URL should be hf-mirror: {urls[0]}")
                    self.assertEqual(urls[-1], "https://huggingface.co/IAHispano/Applio/resolve/main/Resources/" + d["filename"], f"{d['id']} last URL should be official HF")
                    self.assertIn("modelscope", srcs, f"{d['id']} should include a ModelScope fallback: {srcs}")
                    self.assertEqual(srcs[0], "hf-mirror")
                    self.assertEqual(srcs[-1], "huggingface")
                    self.assertTrue(all(u.startswith("https://www.modelscope.cn/models/") for u, s in zip(urls, srcs) if s == "modelscope"), f"{d['id']} modelscope URL unexpected: {urls}")
                by_id = {d["id"]: d for d in deps}
                self.assertIn("baicai1145/usvc-pretrained/resolve/master/contentvec/pytorch_model.bin", by_id["rvc.contentvec.bin"]["urls"][1])
                self.assertIn("baicai1145/usvc-pretrained/resolve/master/contentvec/config.json", by_id["rvc.contentvec.config"]["urls"][1])
                self.assertIn("rookie6667/RVC-BaseModels/resolve/master/rmvpe/rmvpe.pt", by_id["rvc.rmvpe"]["urls"][1])
                self.assertIn("rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0G40k.pth", by_id["rvc.f0G40k"]["urls"][1])
                self.assertIn("rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0D40k.pth", by_id["rvc.f0D40k"]["urls"][1])
                self.assertIn("licyks/rvc-model/resolve/master/fcpe/fcpe_c_v001.pt", by_id["rvc.fcpe"]["urls"][1])
                self.assertIn("HubertModel", by_id["rvc.contentvec.bin"].get("mirror_note", ""))
                self.assertIn("非逐位", by_id["rvc.fcpe"].get("mirror_note", ""))
                # only swift.onnx present -> still 6 required missing; optional never listed
                swift = base / "predictors" / "swift.onnx"
                swift.parent.mkdir(parents=True, exist_ok=True)
                swift.write_bytes(b"x" * 16)
                self.assertEqual(len(rvc.deps()), 6, "swift.onnx present must not change the required list")
                # make all required present (0-byte files are 'missing', so write 1 byte each) -> deps []
                for d in deps:
                    p = Path(d["dest"])
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(b"x")
                self.assertEqual(rvc.deps(), [], "all required present -> deps() empty (swift optional ignored)")
            finally:
                rvc.rvc_settings = orig  # type: ignore[assignment]
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertIn("swift", downloads.RVC_PRETRAINED, "downloads.RVC_PRETRAINED keeps swift for engine status")
        self.assertEqual(downloads.RVC_OPTIONAL_PRETRAINED, {"swift"})
        self.assertEqual(downloads._url_attempt_retries("https://hf-mirror.com/x"), 0, "hf-mirror: single attempt")
        self.assertEqual(downloads._url_attempt_retries("https://www.modelscope.cn/x"), 1, "ModelScope: 1 retry (2 attempts)")
        self.assertEqual(downloads._url_attempt_retries("https://huggingface.co/x"), 1, "HF: 1 retry (2 attempts)")
        self.evidence["deps_contract"] = {"required_ids": ids, "swift_optional": True, "hf_mirror_attempts": 1, "mirror_attempts": 2}
        print(f"\n[evidence] deps(): 6 required {ids}; swift optional never listed; URLs hf-mirror→ModelScope→HF; hf-mirror 1 attempt/mirrors 2", flush=True)

    # ------------------------------------------------------------------ 02 _download_to retry / resume / validation
    def test_02_download_to_retry_resume_validation(self):
        srv = _Server()
        try:
            work = Path(tempfile.mkdtemp(prefix="qa-issue1-dl-", dir=str(H.WORKSPACE)))
            # (a) retry: 500, 500, then 200
            job = _Job()
            dest = work / "a.bin"
            ok = downloads._download_to(srv.url("/flaky2"), dest, job, "flaky", retries=3, backoff=(0.02, 0.02, 0.02), timeout=10.0)
            self.assertTrue(ok, f"retry should succeed: {job.text}")
            self.assertEqual(dest.read_bytes(), BODY)
            flaky_hits = [h for h in srv.hits if h[0] == "/flaky2"]
            self.assertEqual(len(flaky_hits), 3, f"expected 3 attempts (2 failures + success), got {len(flaky_hits)}")
            self.assertFalse(dest.with_suffix(dest.suffix + ".part").exists(), ".part cleaned after success")
            self.assertFalse((dest.with_suffix(dest.suffix + ".part")).with_name(dest.name + ".part.json").exists(), ".part.json cleaned after success")
            self.assertIn("下载完成", job.text)
            # (b) resume: pre-existing .part + matching meta -> Range bytes=5- -> 206 appended
            dest2 = work / "b.bin"
            part2 = dest2.with_suffix(".bin.part")
            part2.write_bytes(BODY[:5])
            (part2.parent / (part2.name + ".json")).write_text(json.dumps({"url": srv.url("/ok"), "total": len(BODY)}), "utf-8")
            job2 = _Job()
            ok = downloads._download_to(srv.url("/ok"), dest2, job2, "resume", retries=1, backoff=(0.02,), timeout=10.0)
            self.assertTrue(ok, f"resume should succeed: {job2.text}")
            self.assertEqual(dest2.read_bytes(), BODY, "resumed file must be full body (no loss/dup)")
            rng_hits = [h for h in srv.hits if h[0] == "/ok"]
            self.assertIn("bytes=5-", [h[1] for h in rng_hits], f"Range header not sent: {rng_hits}")
            self.assertIn("断点续传", job2.text)
            self.assertFalse(part2.exists())
            # (c) server ignores Range: 200 full body overwrites stale .part
            dest3 = work / "c.bin"
            part3 = dest3.with_suffix(".bin.part")
            part3.write_bytes(BODY[:5])
            (part3.parent / (part3.name + ".json")).write_text(json.dumps({"url": srv.url("/ignore-range"), "total": len(BODY)}), "utf-8")
            job3 = _Job()
            ok = downloads._download_to(srv.url("/ignore-range"), dest3, job3, "ignore", retries=0, timeout=10.0)
            self.assertTrue(ok, job3.text)
            self.assertEqual(dest3.read_bytes(), BODY, "server ignoring Range must restart full download (not append)")
            self.assertIn("服务端忽略 Range", job3.text)
            # (d) stale .part from another URL is discarded (cross-URL; no Range sent)
            dest4 = work / "d.bin"
            part4 = dest4.with_suffix(".bin.part")
            part4.write_bytes(BODY[:5])
            (part4.parent / (part4.name + ".json")).write_text(json.dumps({"url": srv.url("/ok2"), "total": len(BODY)}), "utf-8")
            job4 = _Job()
            ok = downloads._download_to(srv.url("/ok"), dest4, job4, "cross", retries=0, timeout=10.0)
            self.assertTrue(ok, job4.text)
            self.assertEqual(dest4.read_bytes(), BODY, "stale .part from a different URL must not corrupt the new download")
            ok_hits = [h for h in srv.hits if h[0] == "/ok"][-1]
            self.assertIsNone(ok_hits[1], f"no Range should be sent after discarding foreign .part: {ok_hits}")
            # (e) truncation (Content-Length 20, only 7 bytes) -> first attempt fails, .part kept; retry resumes -> success
            dest5 = work / "e.bin"
            job5 = _Job()
            ok = downloads._download_to(srv.url("/trunc-once"), dest5, job5, "trunc", retries=2, backoff=(0.02, 0.02), timeout=10.0)
            self.assertTrue(ok, f"truncated first attempt should be retried with resume: {job5.text}")
            self.assertEqual(dest5.read_bytes(), BODY, "retry must resume from kept .part and produce full body")
            trunc_hits = [h for h in srv.hits if h[0] == "/trunc-once"]
            self.assertEqual(len(trunc_hits), 2, f"expected trunc + resumed attempt: {trunc_hits}")
            self.assertIn("bytes=7-", [h[1] for h in trunc_hits], f"resume should start at 7: {trunc_hits}")
            self.assertFalse(dest5.with_suffix(".bin.part").exists())
            # (f) 416: oversized/invalid .part -> dropped + fresh full download
            dest6 = work / "f.bin"
            part6 = dest6.with_suffix(".bin.part")
            part6.write_bytes(b"x" * (len(BODY) + 5))
            (part6.parent / (part6.name + ".json")).write_text(json.dumps({"url": srv.url("/ok"), "total": len(BODY)}), "utf-8")
            job6 = _Job()
            ok = downloads._download_to(srv.url("/ok"), dest6, job6, "416", retries=1, backoff=(0.02,), timeout=10.0)
            self.assertTrue(ok, f"416 should drop bad .part and retry fresh: {job6.text}")
            self.assertEqual(dest6.read_bytes(), BODY)
            self.assertIn("416", job6.text)
            # (g) persistent failure: returns False, keeps no dest; .part preserved only if bytes arrived
            dest7 = work / "g.bin"
            job7 = _Job()
            ok = downloads._download_to(srv.url("/always500"), dest7, job7, "fail", retries=1, backoff=(0.02,), timeout=10.0)
            self.assertFalse(ok, "persistent 500 must return False")
            self.assertFalse(dest7.exists(), "no dest on failure")
            self.assertEqual(len([h for h in srv.hits if h[0] == "/always500"]), 2, "retries=1 -> 2 attempts")
            self.assertIn("下载失败", job7.text)
            self.evidence["download_to"] = {"retry_attempts": 3, "resume_range": "bytes=5-", "ignore_range_ok": True, "cross_url_ok": True, "trunc_resume": "bytes=7-", "http416_ok": True, "failure_returns_false": True}
            print("\n[evidence] _download_to: retry(500x2→ok, 3 attempts) · Range resume(bytes=5-→206) · ignore-Range restart · cross-URL stale .part discard · truncation retry resumes(bytes=7-) · 416 fresh retry · persistent failure False", flush=True)
        finally:
            srv.close()

    # ------------------------------------------------------------------ 03 download_missing: optional / fallback / aggregate / cache
    def test_03_download_missing_optional_fallback_and_aggregate(self):
        srv = _Server()
        try:
            work = Path(tempfile.mkdtemp(prefix="qa-issue1-dm-", dir=str(H.WORKSPACE)))
            A = work / "A.bin"
            B = work / "B.bin"
            C = work / "C.bin"
            O = work / "O.bin"
            fake = [
                {"id": "req.a", "label": "必需A", "module": "rvc", "dest": str(A), "urls": [srv.url("/always500"), srv.url("/ok")], "kind": "file", "size_mb": 1},
                {"id": "req.b", "label": "必需B", "module": "rvc", "dest": str(B), "urls": [srv.url("/always500"), srv.url("/always500")], "kind": "file", "size_mb": 1},
                {"id": "req.c", "label": "必需C", "module": "rvc", "dest": str(C), "urls": [srv.url("/ok")], "kind": "file", "size_mb": 1},
                {"id": "opt.o", "label": "可选O", "module": "rvc", "dest": str(O), "urls": [srv.url("/ok")], "kind": "file", "size_mb": 1, "optional": True},
            ]
            orig_missing, orig_retries, orig_inv = downloads.missing_deps, downloads._url_attempt_retries, downloads.invalidate_cache
            inv_calls = []
            downloads.missing_deps = lambda: fake  # type: ignore[assignment]
            # local test server host is not "hf-mirror"/"modelscope" -> default 1 retry (2 attempts); keep it fast
            downloads._url_attempt_retries = lambda url: 0  # type: ignore[assignment]
            downloads.invalidate_cache = lambda: inv_calls.append(1)  # type: ignore[assignment]
            try:
                job = _Job()
                with self.assertRaises(RuntimeError) as ctx:
                    downloads.download_missing(job)
                err = str(ctx.exception)
                self.assertIn("以下依赖下载失败", err, f"aggregate error message unexpected: {err}")
                self.assertIn("必需B", err, f"failed label missing from aggregate error: {err}")
                self.assertNotIn("可选O", err, "optional entry must not appear in failure summary")
                self.assertEqual(A.read_bytes(), BODY, "required A should fall back to 2nd URL and succeed")
                self.assertEqual(C.read_bytes(), BODY, "required C should still download after required B failed")
                self.assertFalse(B.exists(), "failed required B must not exist")
                self.assertFalse(O.exists(), "optional O must not be downloaded")
                self.assertEqual([h for h in srv.hits if h[0] == "/always500"], [("/always500", None)] * 3, f"expected 1 attempt per failing URL with retries=0: {srv.hits}")
                self.assertIn("跳过可选资源", job.text, f"optional skip should be logged: {job.text[-400:]}")
                self.assertIn("完成:", job.text)
                self.assertIn("失败:", job.text)
                # download_deps_task: all-ok path returns downloaded ids + invalidates cache
                okdep = {"id": "req.d", "label": "必需D", "module": "rvc", "dest": str(work / "D.bin"), "urls": [srv.url("/ok")], "kind": "file", "size_mb": 1}
                downloads.missing_deps = lambda: [okdep]  # type: ignore[assignment]
                job2 = _Job()
                res = downloads.download_deps_task(job2, {})
                self.assertEqual(res, {"downloaded": ["req.d"]}, f"download_deps_task result unexpected: {res}")
                self.assertTrue((work / "D.bin").is_file())
                self.assertTrue(inv_calls, "invalidate_cache should be called after download_deps_task")
            finally:
                downloads.missing_deps, downloads._url_attempt_retries, downloads.invalidate_cache = orig_missing, orig_retries, orig_inv  # type: ignore[assignment]
            self.evidence["download_missing"] = {"optional_skipped": True, "fallback_ok": True, "failed_continues": True, "aggregate_error": "必需B", "cache_invalidated": True}
            print("\n[evidence] download_missing: optional skipped/logged; A falls back 2nd URL ok; C still downloads; B failure aggregated in Chinese RuntimeError; download_deps_task -> {downloaded:[req.d]} + cache invalidated", flush=True)
        finally:
            srv.close()

    # ------------------------------------------------------------------ 04 mirror hashes & equivalence evidence
    def test_04_mirror_hashes_and_equivalence_evidence(self):
        local = {
            "rmvpe": LOCAL_MODELS / "predictors" / "rmvpe.pt",
            "f0G40k": LOCAL_MODELS / "pretraineds" / "hifi-gan" / "f0G40k.pth",
            "f0D40k": LOCAL_MODELS / "pretraineds" / "hifi-gan" / "f0D40k.pth",
            "contentvec_config": LOCAL_MODELS / "embedders" / "contentvec" / "config.json",
            "contentvec_official": LOCAL_MODELS / "embedders" / "contentvec" / "pytorch_model.bin",
            "fcpe_local": LOCAL_MODELS / "predictors" / "fcpe.pt",
        }
        for k, p in local.items():
            self.assertTrue(p.is_file(), f"local model file missing: {k}: {p}")
        lsha = {k: _sha(p) for k, p in local.items()}
        self.assertTrue(lsha["rmvpe"].startswith("6d62215f"), f"local rmvpe sha unexpected: {lsha['rmvpe']}")
        self.assertTrue(lsha["f0G40k"].startswith("3b2c4403"), f"local f0G40k sha unexpected: {lsha['f0G40k']}")
        self.assertTrue(lsha["f0D40k"].startswith("6b6ab091"), f"local f0D40k sha unexpected: {lsha['f0D40k']}")
        self.assertTrue(lsha["contentvec_config"].startswith("2ddde063"), f"local contentvec config sha unexpected: {lsha['contentvec_config']}")
        self.assertTrue(lsha["contentvec_official"].startswith("d8dd400e"), f"local contentvec bin sha unexpected: {lsha['contentvec_official']}")
        # mirror downloads (QA's own curl copies, identical to rvc /tmp/ms_test)
        ms = MS_QA if (MS_QA / "rmvpe.pt").is_file() else MS_TEST
        self.assertTrue((ms / "rmvpe.pt").is_file(), f"mirror files not found in {MS_QA} or {MS_TEST} (run curl download first)")
        m = {
            "rmvpe": ms / "rmvpe.pt",
            "f0G40k": ms / "f0G40k.pth",
            "f0D40k": ms / "f0D40k.pth",
            "contentvec_ms": ms / "contentvec_ms.bin" if (ms / "contentvec_ms.bin").is_file() else ms / "contentvec_ms.bin",
            "fcpe_ms": ms / "fcpe_ms.pt" if (ms / "fcpe_ms.pt").is_file() else ms / "fcpe_v001.pt",
        }
        if not m["contentvec_ms"].is_file() and (MS_TEST / "cv_ms" / "pytorch_model.bin").is_file():
            m["contentvec_ms"] = MS_TEST / "cv_ms" / "pytorch_model.bin"
        for k in ("rmvpe", "f0G40k", "f0D40k"):
            ms_sha = _sha(m[k])
            self.assertEqual(ms_sha, lsha[k], f"ModelScope {k} must be byte-identical to local official file ({ms_sha[:16]} vs {lsha[k][:16]})")
        self.assertTrue(m["contentvec_ms"].is_file(), "ModelScope contentvec bin missing")
        cv_ms_sha = _sha(m["contentvec_ms"])
        cv_ms_size = m["contentvec_ms"].stat().st_size
        self.assertTrue(cv_ms_sha.startswith("ffb0dc37"), f"MS contentvec bin sha unexpected: {cv_ms_sha}")
        self.assertEqual(cv_ms_size, 189_206_647, f"MS contentvec expected ~189 MB (189,206,647), got {cv_ms_size}")
        self.assertLess(cv_ms_size, int(local["contentvec_official"].stat().st_size * 0.55), "MS contentvec should be ~half the official 378 MB file (189 MB vs 378 MB)")
        cfg_ms = ms / "config_ms.json" if (ms / "config_ms.json").is_file() else MS_TEST / "cv_ms" / "config.json"
        self.assertTrue(cfg_ms.is_file(), "MS contentvec config.json missing")
        self.assertEqual(_sha(cfg_ms), lsha["contentvec_config"], "MS contentvec config.json must have the same SHA as local config")
        self.assertTrue(m["fcpe_ms"].is_file(), "MS fcpe file missing")
        fcpe_ms_sha = _sha(m["fcpe_ms"])
        self.assertTrue(fcpe_ms_sha.startswith("b9aeaeb6"), f"MS fcpe sha unexpected: {fcpe_ms_sha}")
        self.assertNotEqual(fcpe_ms_sha, lsha["fcpe_local"], "MS fcpe is the torchfcpe-compatible fallback (not byte-identical by design)")
        # rvc's equivalence evidence (HubertModel output maxdiff / fcpe load+infer) when present
        ver_path = MS_TEST / "verify_v023.json"
        ver = None
        if ver_path.is_file():
            ver = json.loads(ver_path.read_text("utf-8"))
            txt = json.dumps(ver, ensure_ascii=False)
            self.assertIn("maxdiff", txt.lower(), f"verify_v023.json should record HubertModel maxdiff: {txt[:300]}")
        self.evidence["mirror_hashes"] = {
            "local": {k: v[:16] for k, v in lsha.items()},
            "mirror": {"rmvpe": _sha(m["rmvpe"])[:16], "f0G40k": _sha(m["f0G40k"])[:16], "f0D40k": _sha(m["f0D40k"])[:16], "contentvec_ms": cv_ms_sha[:16], "contentvec_ms_size": cv_ms_size, "fcpe_ms": fcpe_ms_sha[:16]},
            "verify_v023_json": str(ver_path) if ver else None,
            "verify_v023": ver,
        }
        print(f"\n[evidence] mirror hashes: rmvpe/f0G40k/f0D40k byte-identical to local ({lsha['rmvpe'][:8]}…/{lsha['f0G40k'][:8]}…/{lsha['f0D40k'][:8]}…); contentvec MS 189,206,647B {cv_ms_sha[:8]}… (config {lsha['contentvec_config'][:8]}… same); fcpe MS {fcpe_ms_sha[:8]}…; verify_v023.json={'present' if ver else 'absent'}", flush=True)

    # ------------------------------------------------------------------ 05 CLI --list
    def test_05_cli_list_reports_zero_missing(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(H.REPO)
        proc = subprocess.run([sys.executable, str(H.REPO / "scripts" / "download_models.py"), "--list"], capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(proc.returncode, 0, f"download_models.py --list failed:\n{proc.stdout[-600:]}\n{proc.stderr[-600:]}")
        out = proc.stdout + proc.stderr
        self.assertIn("所有模型依赖均已就绪", out, f"--list should report 0 missing on this machine: {out[-400:]}")
        self.evidence["cli_list"] = {"rc": proc.returncode, "tail": out.strip().splitlines()[-2:]}
        print(f"\n[evidence] scripts/download_models.py --list -> rc=0, 0 missing ({out.strip().splitlines()[-1][:60]})", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
