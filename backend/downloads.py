"""Dependency detection + one-click download of missing models."""
from __future__ import annotations

import os
import shutil
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

from . import config

UVR_MODEL_FILES = {
    "hq3": "UVR-MDX-NET-Inst_HQ_3.onnx",
    "kim": "Kim_Vocal_2.onnx",
    "karaoke": "5_HP-Karaoke-UVR.pth",
    "dereverb": "UVR-DeEcho-DeReverb.pth",
    "denoise": "UVR-DeNoise.pth",
}
UVR_AUX_FILES = ["download_checks.json", "vr_model_data.json", "mdx_model_data.json"]

RVC_PRETRAINED = {
    "contentvec": ["embedders/contentvec/pytorch_model.bin", "embedders/contentvec/config.json"],
    "rmvpe": ["predictors/rmvpe.pt"],
    "fcpe": ["predictors/fcpe.pt"],
    "swift": ["predictors/swift.onnx"],
    "f0G40k": ["pretraineds/hifi-gan/f0G40k.pth"],
    "f0D40k": ["pretraineds/hifi-gan/f0D40k.pth"],
}

_probe_cache: dict[tuple[str, str], tuple[float, bool]] = {}


def invalidate_cache() -> None:
    _probe_cache.clear()


def _probe_python(python: str, module: str, ttl: float = 8.0) -> bool:
    key = (python, module)
    now = time.time()
    hit = _probe_cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    ok = False
    if python and Path(python).is_file():
        try:
            proc = subprocess.run(
                [python, "-c", f"import {module}"],
                capture_output=True, timeout=30, env=config.python_env(),
            )
            ok = proc.returncode == 0
        except Exception:
            ok = False
    _probe_cache[key] = (now, ok)
    return ok


def _module_ok_here(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


def engine_status() -> dict:
    s = config.resolved_settings()
    uvr_python = s.get("uvr_python") or ""
    uvr_models_dir = Path(s.get("uvr_models_dir") or "")
    uvr_ok = bool(uvr_python) and _probe_python(uvr_python, "audio_separator")
    uvr_models = {}
    for alias, fname in UVR_MODEL_FILES.items():
        uvr_models[alias] = (uvr_models_dir / fname).is_file()
    aux_ok = all((uvr_models_dir / f).is_file() for f in UVR_AUX_FILES)
    uvr_msg = ""
    if not uvr_ok:
        uvr_msg = "未找到 UVR 环境（需要安装 audio-separator）"
    elif not aux_ok:
        uvr_msg = "UVR 模型索引文件缺失，可在设置页一键下载"

    rvc_dir = Path(s.get("rvc_dir") or "")
    rvc_python = s.get("rvc_python") or ""
    rvc_ok = bool(rvc_dir) and (rvc_dir / "core.py").is_file() and bool(rvc_python) and Path(rvc_python).is_file()
    pre = {}
    for key, rels in RVC_PRETRAINED.items():
        pre[key] = all((rvc_dir / "rvc" / "models" / rel).is_file() for rel in rels)
    rvc_msg = "" if rvc_ok else "未找到 RVC（Applio）环境"
    if rvc_ok and not all(pre.values()):
        rvc_msg = "RVC 预训练资源不完整，可在设置页一键下载"

    try:
        diar_mod = __import__(f"{__package__}.diarization", fromlist=["is_available"])
        diar_ok = bool(diar_mod.is_available())
        if diar_ok:
            diar_msg = ""
        elif _module_ok_here("sherpa_onnx"):
            reason = ""
            try:
                reason = diar_mod.unavailable_reason()
            except Exception:
                pass
            diar_msg = reason or "多人声分离模型未就绪（可在设置页一键下载）"
        else:
            diar_msg = "未安装 sherpa-onnx（多人声分离不可用）"
    except Exception:
        diar_ok, diar_msg = False, "多人声分离模块不可用"

    return {
        "uvr": {"ok": uvr_ok, "python": uvr_python, "message": uvr_msg, "models": uvr_models, "aux": aux_ok},
        "rvc": {"ok": rvc_ok, "dir": str(rvc_dir), "python": rvc_python, "message": rvc_msg, "pretraineds": pre},
        "diarization": {"ok": diar_ok, "message": diar_msg},
    }


def _load_modules():
    mods = []
    for name in ("separation", "rvc", "diarization"):
        try:
            mod = __import__(f"{__package__}.{name}", fromlist=["deps"])
            if hasattr(mod, "deps"):
                mods.append(mod)
        except Exception:
            pass
    return mods


def missing_deps() -> list[dict]:
    out: list[dict] = []
    for mod in _load_modules():
        try:
            for dep in mod.deps() or []:
                out.append(dep)
        except Exception:
            pass
    return out


def _download_to(url: str, dest: Path, job, label: str, size_hint: float = 0) -> bool:
    import urllib.request

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "MusicCoverStudio/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as fh:
            total = int(resp.headers.get("Content-Length") or 0)
            got = 0
            last = 0.0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                fh.write(chunk)
                got += len(chunk)
                now = time.time()
                if now - last > 0.5:
                    last = now
                    mb = got / 1048576
                    if total:
                        job.report(message=f"{label} 下载中 {mb:.1f}/{total / 1048576:.1f} MB")
                    else:
                        job.report(message=f"{label} 下载中 {mb:.1f} MB")
        tmp.replace(dest)
        return True
    except Exception as exc:  # noqa: BLE001
        job.log(f"下载失败 {url}: {exc}")
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def _extract(archive: Path, dest: Path, kind: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    if kind == "tar.bz2" or archive.name.endswith((".tar.bz2", ".tar.gz", ".tgz")):
        with tarfile.open(archive) as tf:
            try:
                tf.extractall(dest, filter="data")
            except TypeError:  # Python < 3.12
                tf.extractall(dest)
    elif kind == "zip" or archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(dest)


def download_missing(job) -> list[str]:
    deps = missing_deps()
    if not deps:
        job.log("所有依赖均已就绪。")
        return []
    done: list[str] = []
    failed: list[str] = []
    total = len(deps)
    for i, dep in enumerate(deps):
        dep_id = dep.get("id", "?")
        label = dep.get("label", dep_id)
        dest = Path(dep["dest"])
        kind = dep.get("kind", "file")
        marker = dep.get("marker")
        if kind != "file":
            installed = dest.is_dir() and any(dest.iterdir())
            if marker:
                installed = (dest / marker).exists() or installed
        else:
            installed = dest.is_file() and dest.stat().st_size > 0
        if installed:
            continue
        job.report(progress=i * 100 / total, stage="下载依赖", message=f"准备下载 {label}")
        job.log(f"== 下载 {label} ==")
        ok = False
        failed_reasons: list[str] = []
        for raw_url in dep.get("urls", []):
            url = raw_url.get("url") if isinstance(raw_url, dict) else raw_url
            if not url:
                continue
            job.report(message=f"{label}：{url}")
            if kind == "file":
                if _download_to(url, dest, job, label):
                    ok = True
                    break
            else:
                tmpdir = dest.parent / f".tmp_{dep_id.replace('.', '_')}"
                shutil.rmtree(tmpdir, ignore_errors=True)
                tmpdir.mkdir(parents=True, exist_ok=True)
                archive = tmpdir / "archive"
                if _download_to(url, archive, job, label):
                    try:
                        _extract(archive, dest, kind)
                        ok = True
                    except Exception as exc:  # noqa: BLE001
                        job.log(f"解压失败: {exc}")
                shutil.rmtree(tmpdir, ignore_errors=True)
                if ok:
                    break
        if ok:
            done.append(dep_id)
            job.log(f"完成: {label}")
        else:
            failed.append(label)
            job.log(f"失败: {label}")
        job.report(progress=(i + 1) * 100 / total)
    job.report(progress=100, stage="下载依赖", message=f"完成 {len(done)}/{total}")
    if failed:
        raise RuntimeError("以下依赖下载失败，请检查网络或代理后重试：" + "、".join(failed))
    return done


def download_deps_task(job, params: dict) -> dict:
    try:
        downloaded = download_missing(job)
    finally:
        invalidate_cache()
    return {"downloaded": downloaded}


TASKS = {"download_deps": download_deps_task}
