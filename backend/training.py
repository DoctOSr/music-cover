"""RVC training pipeline for MusicCover Studio (CONTRACT §4 ``train`` + CONTRACT_V2 §5).

Sources: ``sources: [{project_id, stem_id}]`` (v0.1 project stems) and/or
``files: ["<workspace 内音频路径>"]`` (v0.2 standalone tool uploads) — at least
one material in total; file paths are resolved inside ``WORKSPACE`` ("路径无效"
otherwise).  Both kinds are converted to mono 44.1 kHz WAVs under
``WORKSPACE/datasets/<name>/`` and then share the exact same pipeline.

Flow: validate params/sources+files → convert source vocals to mono 44.1 kHz WAVs
under ``WORKSPACE/datasets/<name>/`` → Applio ``preprocess`` → ``extract`` →
``train`` (``save_every_weights`` is ON by default; the ``--save-every-weights``
flag must NOT be passed because Applio declares it as a default-True Click flag,
where passing it *toggles it off* — see ``_train``) → ``index`` → 12 s MP3
preview per save point → ``rvc_state.json`` update.

Applio's ``core.py`` prints ``... failed for model ...`` and still exits 0, so
every stage is verified twice: by scanning the captured output for failure
markers and by checking the artifacts it must have produced.

Concurrency note (docs/REVIEW.md R-35): two Applio trainings on Apple MPS at
the same time can both hang on Metal GPU submission at a save epoch.  The app
serialises heavy tasks inside the bridge; do not run two instances/trainings
concurrently on the same machine.

Retention policy (see docs/REVIEW.md R-15 and docs/PRODUCT.md “不丢已有成果”):
* kept: inference checkpoints ``<name>_<e>e_<s>s.pth``, ``<name>.index``,
  ``previews/``, ``reference.wav``, ``config.json``, ``model_info.json``,
  ``WORKSPACE/datasets/<name>/`` (the prepared training set; safe to delete
  manually — a model never needs it for inference/convert);
* removed after a successful run: ``sliced_audios/``, ``f0/``, ``f0_voiced/``,
  ``extracted/``, ``eval/``, ``filelist.txt``, ``training_data.json`` and the
  resume checkpoints ``G_*.pth`` / ``D_*.pth``;
* on failure **before any inference checkpoint exists**, the partial model dir
  and dataset are removed so the same model name can be retried immediately;
* on failure **after ≥1 inference checkpoint exists** (mid-training crash or a
  later index/preview error), the save points are preserved as required by
  PRODUCT: the model dir, its save points/index/previews (if any),
  ``reference.wav`` and the dataset stay, intermediates + G_/D_ are cleaned,
  and ``rvc_state.json`` records ``source=trained``.  A mid-training failure is
  marked ``incomplete=true``; retrying with the same model name replaces that
  incomplete model, while a *completed* model still rejects duplicate names.
"""
from __future__ import annotations

import re
import shutil
import time
from pathlib import Path

from . import config, rvc, store
from .jobs import Job

_FORBIDDEN_NAME_CHARS = set('/\\:*?"<>|\x00')
_SUPPORTED_SAMPLE_RATES = (40000,)
_SUPPORTED_F0_METHODS = ("rmvpe", "fcpe")
_ALLOWED_SOURCE_KINDS = ("vocals", "speaker", "chorus", "converted")
_INTERMEDIATE_DIRS = ("sliced_audios", "f0", "f0_voiced", "extracted", "eval")
_INTERMEDIATE_FILES = ("filelist.txt", "training_data.json")
_RESUME_PREFIXES = ("G_", "D_")
_SOFT_EPOCH_RE = re.compile(r"\bepoch=(\d+)")


# --------------------------------------------------------------------------- small helpers
def _as_int(value, label: str, lo: int, hi: int, default: int) -> int:
    if value is None or value == "":
        value = default
    try:
        n = int(value)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"{label}格式错误（需为整数）") from exc
    if n < lo or n > hi:
        raise RuntimeError(f"{label}应在 {lo}~{hi} 之间（当前 {n}）")
    return n


def _safe_rmtree(path: Path, allowed_root: Path) -> bool:
    """Remove ``path`` only when it is strictly inside ``allowed_root``."""
    try:
        rp = path.resolve()
        root = allowed_root.resolve()
        if rp == root or root not in rp.parents:
            return False
        if rp.is_dir():
            shutil.rmtree(rp, ignore_errors=True)
        elif rp.is_file():
            rp.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _dir_size(path: Path) -> int:
    total = 0
    try:
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return total


def _cleanup_intermediates(model_dir: Path, job=None) -> int:
    """Delete Applio training intermediates + resume checkpoints; returns freed bytes."""
    freed = 0
    for name in _INTERMEDIATE_DIRS:
        p = model_dir / name
        if p.is_dir():
            freed += _dir_size(p)
            shutil.rmtree(p, ignore_errors=True)
    for name in _INTERMEDIATE_FILES:
        p = model_dir / name
        if p.is_file():
            try:
                freed += p.stat().st_size
                p.unlink()
            except OSError:
                pass
    try:
        for p in model_dir.iterdir():
            if p.is_file() and p.suffix.lower() == ".pth" and p.name.startswith(_RESUME_PREFIXES):
                try:
                    freed += p.stat().st_size
                    p.unlink()
                except OSError:
                    pass
    except OSError:
        pass
    if job is not None:
        job.log(f"已清理训练中间产物，释放约 {freed / 1048576:.1f} MB")
    return freed


# --------------------------------------------------------------------------- validation
def validate_model_name(raw: object) -> str:
    """Validate + normalize a new model name (also used as its directory name)."""
    if not isinstance(raw, str):
        raise RuntimeError("请填写模型名称")
    name = raw.strip()
    if not name:
        raise RuntimeError("请填写模型名称")
    if len(name) > 64:
        raise RuntimeError("模型名称过长（最多 64 个字符）")
    if any(ch in _FORBIDDEN_NAME_CHARS or ord(ch) < 32 for ch in name):
        raise RuntimeError('模型名称包含非法字符（不能包含 / \\ : * ? " < > | 等）')
    if name in (".", "..") or name.startswith("."):
        raise RuntimeError("模型名称不能以 . 开头")
    if name.startswith(_RESUME_PREFIXES) or name.lower().endswith((".pth", ".index")):
        raise RuntimeError("模型名称不能以 G_/D_ 开头，也不能使用 .pth/.index 后缀")
    root = rvc.models_root()
    try:
        target = (root / name).resolve()
    except OSError as exc:
        raise RuntimeError("模型名称非法") from exc
    if target.parent != root:
        raise RuntimeError("模型名称非法（路径越界）")
    return name


def _check_new_model(name: str, job=None) -> tuple[Path, Path]:
    root = rvc.models_root()
    root.mkdir(parents=True, exist_ok=True)
    model_dir = root / name
    dataset_dir = config.DATASETS_DIR / name
    dataset_root = config.DATASETS_DIR.resolve()
    if (dataset_dir.resolve()).parent != dataset_root:
        raise RuntimeError("模型名称非法（数据集路径越界）")
    if model_dir.exists():
        state = rvc.read_state()
        entry = state.get(name) if isinstance(state.get(name), dict) else {}
        # V2-20: pre-v0.2 state entries have no "source"; state_source() treats a
        # non-empty legacy entry as "trained" so old incomplete models stay retrainable.
        if model_dir.is_dir() and rvc.state_source(entry) == "trained" and entry.get("incomplete"):
            # A previous failed run kept its save points (PRODUCT: 保留已生成保存点).
            # Retrying with the same name explicitly replaces that incomplete model.
            if job is not None:
                job.log(f"检测到上次未完成训练的同名模型“{name}”，重新训练将清理其保存点与数据集")
            _safe_rmtree(model_dir, root)
            _safe_rmtree(dataset_dir, config.DATASETS_DIR)
            rvc.remove_state_entry(name)
        else:
            raise RuntimeError(f"同名模型已存在：{name}，请更换模型名称")
    return model_dir, dataset_dir


def _resolve_sources(params: dict, job=None) -> list[dict]:
    """Resolve training material from project stems (``sources``) and/or files (``files``).

    v0.2 CONTRACT_V2 §5: ``files: ["<workspace 内音频路径>", ...]`` may be mixed with
    ``sources`` (at least one material in total).  Every file path is resolved and
    required to lie inside ``WORKSPACE`` (Chinese "路径无效" error otherwise).
    Each returned item is uniform: ``{"source": "stem"|"file", "label", "path", ...}``.
    """
    raw_sources = params.get("sources")
    raw_files = params.get("files")
    if raw_sources is None:
        raw_sources = []
    if raw_files is None:
        raw_files = []
    if not isinstance(raw_sources, list):
        raise RuntimeError("sources 参数格式错误（应为数组）")
    if not isinstance(raw_files, list):
        raise RuntimeError("files 参数格式错误（应为数组）")
    if not raw_sources and not raw_files:
        raise RuntimeError("请选择至少 1 条人声素材用于训练")

    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, item in enumerate(raw_sources):
        if not isinstance(item, dict):
            raise RuntimeError(f"训练素材格式错误（第 {i + 1} 项）")
        pid = str(item.get("project_id") or "").strip()
        sid = str(item.get("stem_id") or "").strip()
        if not pid or not sid:
            raise RuntimeError(f"训练素材缺少 project_id 或 stem_id（第 {i + 1} 项）")
        key = (pid, sid)
        if key in seen:
            continue
        seen.add(key)
        project = store.get_project(pid)
        if not project:
            raise RuntimeError(f"项目不存在：{pid}")
        stem = store.get_stem(project, sid)
        if not stem:
            raise RuntimeError(f"音轨不存在：{sid}（项目 {pid}）")
        if stem.get("kind") == "instrumental":
            raise RuntimeError(f"不能使用伴奏轨训练：{stem.get('label') or sid}")
        if stem.get("kind") not in _ALLOWED_SOURCE_KINDS:
            raise RuntimeError(f"不支持的训练素材类型：{stem.get('kind')}（{stem.get('label') or sid}）")
        path = store.stem_path(project, stem)
        if not path.is_file():
            raise RuntimeError(f"训练素材文件已丢失：{stem.get('label') or sid}（请重新分离或重新转换）")
        out.append(
            {
                "source": "stem",
                "project_id": pid,
                "stem_id": sid,
                "label": str(stem.get("label") or config.KIND_LABELS.get(str(stem.get("kind")), "人声")),
                "path": path,
                "stem": stem,
            }
        )

    seen_files: set[str] = set()
    for i, raw_path in enumerate(raw_files):
        # CONTRACT_V2 §5: paths must resolve inside WORKSPACE, otherwise "路径无效".
        try:
            resolved, rel = rvc.resolve_workspace_path(raw_path, label="训练素材")
        except RuntimeError as exc:
            raise RuntimeError(f"{exc}（第 {i + 1} 个文件）") from exc
        key_s = str(resolved)
        if key_s in seen_files:
            continue
        seen_files.add(key_s)
        info = rvc.media_info(resolved)
        if float(info.get("duration") or 0.0) <= 0:
            raise RuntimeError(f"训练素材不是可读取的音频：{resolved.name}（{rel}）")
        out.append(
            {
                "source": "file",
                "project_id": None,
                "stem_id": None,
                "label": resolved.name,  # v0.2: file sources are labelled by file name
                "path": resolved,
                "rel": rel,
            }
        )

    if not out:
        raise RuntimeError("请选择至少 1 条人声素材用于训练")
    return out


def _resolve_preview_param(params: dict) -> dict:
    pv = params.get("preview")
    if pv in (None, {}, ""):
        return {"mode": "longest"}
    if not isinstance(pv, dict):
        raise RuntimeError("preview 参数格式错误（应为 {project_id, stem_id}）")
    pid = str(pv.get("project_id") or "").strip()
    sid = str(pv.get("stem_id") or "").strip()
    if not pid or not sid:
        raise RuntimeError("preview 参数不完整：需要同时提供 project_id 与 stem_id")
    project = store.get_project(pid)
    if not project:
        raise RuntimeError(f"预览参考素材的项目不存在：{pid}")
    stem = store.get_stem(project, sid)
    if not stem:
        raise RuntimeError(f"预览参考音轨不存在：{sid}")
    path = store.stem_path(project, stem)
    if not path.is_file():
        raise RuntimeError(f"预览参考音轨文件已丢失：{stem.get('label') or sid}")
    return {
        "mode": "preview",
        "project_id": pid,
        "stem_id": sid,
        "label": str(stem.get("label") or "人声"),
        "path": path,
    }


def _check_pretrained(f0_method: str) -> None:
    s = rvc.rvc_settings()
    rvc_dir = s["rvc_dir"]
    if not str(rvc_dir) or not rvc_dir.is_dir():
        raise RuntimeError("缺少 RVC 环境：未找到 Applio，请在“设置”页检查 rvc_dir")
    base = rvc_dir / "rvc" / "models"
    needed = [
        ("embedders/contentvec/pytorch_model.bin", "ContentVec 模型"),
        ("embedders/contentvec/config.json", "ContentVec 配置"),
        ("pretraineds/hifi-gan/f0G40k.pth", "40k 预训练生成器 f0G40k"),
        ("pretraineds/hifi-gan/f0D40k.pth", "40k 预训练判别器 f0D40k"),
    ]
    if f0_method == "rmvpe":
        needed.append(("predictors/rmvpe.pt", "RMVPE 模型"))
    elif f0_method == "fcpe":
        needed.append(("predictors/fcpe.pt", "FCPE 模型"))
    missing = []
    for rel, label in needed:
        p = base / rel
        try:
            ok = p.is_file() and p.stat().st_size > 0
        except OSError:
            ok = False
        if not ok:
            missing.append(label)
    if missing:
        raise RuntimeError(
            "RVC 预训练资源不完整（缺少：" + "、".join(missing) + "），请先在“设置”页一键下载依赖"
        )


# --------------------------------------------------------------------------- training stages
def _run_stage(
    job,
    args: list[str],
    *,
    stage: str,
    action: str,
    log_file: Path | None,
    timeout: float,
    on_line=None,
) -> dict:
    res = rvc.run_applio(
        args,
        job=job,
        stage=stage,
        timeout=timeout,
        log_file=log_file,
        on_line=on_line,
    )
    err = rvc.applio_failure(res, action)
    if err:
        raise RuntimeError(err)
    return res


def _tail_text(res: dict, n: int = 5) -> str:
    tail = " / ".join(res.get("tail", [])[-n:])
    return f"：{tail}" if tail else ""


def _prepare_dataset(
    job,
    name: str,
    sources: list[dict],
    dataset_dir: Path,
) -> list[dict]:
    """Convert source vocals into mono 44.1 kHz WAVs under ``dataset_dir``."""
    dataset_root = config.DATASETS_DIR.resolve()
    if dataset_dir.exists():
        _safe_rmtree(dataset_dir, dataset_root)
    dataset_dir.mkdir(parents=True, exist_ok=True)
    copied: list[dict] = []
    total = len(sources)
    for i, src in enumerate(sources):
        # Stems use their stem id; v0.2 file sources fall back to a sanitised filename.
        raw_id = src.get("stem_id") or f"file_{Path(src['path']).stem}"
        sid_safe = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw_id)).strip("_")[:24] or f"src{i + 1}"
        dst = dataset_dir / f"src_{i + 1:02d}_{sid_safe}.wav"
        job.report(
            progress=2 + (i / max(1, total)) * 4,
            stage="准备训练集",
            message=f"转换素材 {i + 1}/{total}：{src['label']}",
        )
        rvc.run_ffmpeg(
            [
                "-i",
                str(src["path"]),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "44100",
                "-c:a",
                "pcm_s16le",
                str(dst),
            ]
        )
        info = rvc.media_info(dst)
        dur = float(info.get("duration") or 0.0)
        if dur <= 0:
            raise RuntimeError(f"训练素材转换失败：{src['label']} 未生成有效音频")
        copied.append({**src, "wav": dst, "duration": round(dur, 3)})
        job.log(f"素材 {i + 1}/{total}：{src['label']} → {dst.name}（{dur:.1f}s）")
    return copied


def _preprocess(job, name: str, sample_rate: int, dataset_dir: Path, model_dir: Path, log_file: Path) -> int:
    job.report(progress=7, stage="音频预处理", message="切分训练音频（3.0s 片段）")
    args = [
        "preprocess",
        "--model-name",
        name,
        "--dataset-path",
        str(dataset_dir),
        "--sample-rate",
        str(sample_rate),
        "--cpu-cores",
        "6",
        "--cut-preprocess",
        "Simple",
        "--chunk-len",
        "3.0",
        "--overlap-len",
        "0.3",
        "--normalization-mode",
        "none",
    ]
    res = _run_stage(
        job,
        args,
        stage="音频预处理",
        action="音频预处理",
        log_file=log_file,
        timeout=3600,
    )
    sliced_dir = model_dir / "sliced_audios"
    slices = [p for p in sliced_dir.glob("*.wav")] if sliced_dir.is_dir() else []
    slices = [p for p in slices if p.stat().st_size > 0]
    if not slices:
        raise RuntimeError("音频预处理失败：未生成切片文件（sliced_audios 为空）" + _tail_text(res))
    job.log(f"预处理完成：{len(slices)} 个切片")
    return len(slices)


def _extract(job, name: str, sample_rate: int, f0_method: str, model_dir: Path, log_file: Path) -> int:
    job.report(progress=16, stage="提取特征", message=f"提取音高与 ContentVec 特征（f0={f0_method}）")
    args = [
        "extract",
        "--model-name",
        name,
        "--f0-method",
        f0_method,
        "--cpu-cores",
        "6",
        "--gpu",
        "0",
        "--sample-rate",
        str(sample_rate),
        "--embedder-model",
        "contentvec",
        "--include-mutes",
        "0",
    ]
    res = _run_stage(
        job,
        args,
        stage="提取特征",
        action="特征提取",
        log_file=log_file,
        timeout=3600,
    )
    extracted_dir = model_dir / "extracted"
    feats = [p for p in extracted_dir.glob("*.npy")] if extracted_dir.is_dir() else []
    if not feats:
        raise RuntimeError("特征提取失败：未生成特征文件（extracted 为空）" + _tail_text(res))
    if not (model_dir / "filelist.txt").is_file():
        raise RuntimeError("特征提取失败：未生成 filelist.txt" + _tail_text(res))
    job.log(f"特征提取完成：{len(feats)} 个特征文件")
    return len(feats)


def _train(
    job,
    name: str,
    *,
    epochs: int,
    batch_size: int,
    save_every_epoch: int,
    sample_rate: int,
    model_dir: Path,
    log_file: Path,
) -> tuple[list[dict], int]:
    job.report(
        progress=36,
        stage="训练模型",
        message=f"开始训练：{epochs} 轮，batch {batch_size}，每 {save_every_epoch} 轮保存",
    )
    seen: dict = {"epoch": 0, "last_pct": 36.0}

    def _on_line(line: str) -> None:
        if "epoch" not in line:
            return
        m = _SOFT_EPOCH_RE.search(line)
        if not m:
            return
        try:
            ep = int(m.group(1))
        except ValueError:
            return
        if ep <= 0:
            return
        ep = min(ep, epochs)
        if ep <= seen["epoch"]:
            return
        seen["epoch"] = ep
        pct = 36.0 + 50.0 * (ep / max(1, epochs))
        if pct - seen["last_pct"] >= 0.4 or ep == epochs:
            seen["last_pct"] = pct
            saves = 0
            try:
                for p in model_dir.iterdir():
                    if p.is_file() and p.suffix.lower() == ".pth" and rvc.CKPT_RE.match(p.name):
                        saves += 1
            except OSError:
                pass
            job.report(
                progress=pct,
                stage="训练模型",
                message=f"训练中 第 {ep}/{epochs} 轮（已保存 {saves} 个保存点）",
            )

    args = [
        "train",
        "--model-name",
        name,
        "--vocoder",
        "HiFi-GAN",
        "--checkpointing",
        "--save-every-epoch",
        str(save_every_epoch),
        "--save-only-latest",
        # NOTE: do NOT pass "--save-every-weights"!  In Applio's core.py it is
        # declared as `is_flag=True, default=True`, and Click *toggles* a
        # default-True flag when it is present on the command line — passing it
        # sets save_every_weights=False, so no "<name>_<e>e_<s>s.pth" save points
        # are written (only G_/D_ checkpoints + the final epoch).  Omitting the
        # flag keeps the desired True default.  (Verified with Click CliRunner
        # and a real training run: argv[10] was "False" when the flag was passed.)
        "--total-epoch",
        str(epochs),
        "--sample-rate",
        str(sample_rate),
        "--batch-size",
        str(batch_size),
        "--gpu",
        "0",
        "--pretrained",
        "--index-algorithm",
        "Auto",
    ]
    res = _run_stage(
        job,
        args,
        stage="训练模型",
        action="模型训练",
        log_file=log_file,
        timeout=6 * 3600,
        on_line=_on_line,
    )
    checkpoints = rvc.scan_checkpoints(name, model_dir, {})
    if not checkpoints:
        # R-37: point out truncated/half-written pth files instead of silently ignoring them.
        bad: list[str] = []
        try:
            if model_dir.is_dir():
                for p in sorted(model_dir.iterdir()):
                    if (
                        p.is_file()
                        and p.suffix.lower() == ".pth"
                        and not p.name.startswith(("G_", "D_"))
                        and rvc.CKPT_RE.match(p.name)
                        and not rvc.is_valid_checkpoint_file(p)
                    ):
                        bad.append(f"{p.name}（{p.stat().st_size / 1048576:.1f} MB，疑似写入中断/损坏）")
        except OSError:
            pass
        if bad:
            job.log("发现不完整或被截断的模型文件（已忽略，不作为保存点）：" + "、".join(bad))
        raise RuntimeError(
            "模型训练失败：未生成可用的推理模型文件（<name>_<e>e_<s>s.pth）" + _tail_text(res)
        )
    # If epoch lines were missing entirely, still surface some progress info.
    if seen["epoch"] == 0:
        job.log("提示：未从训练输出解析到 epoch 进度，已按保存点数量推断完成")
    job.report(
        progress=86,
        stage="训练模型",
        message=f"训练完成（{seen['epoch'] or epochs}/{epochs} 轮，{len(checkpoints)} 个保存点）",
    )
    job.log(f"训练完成：{len(checkpoints)} 个保存点 → " + ", ".join(c["filename"] for c in checkpoints))
    return checkpoints, int(seen["epoch"])


def _index(job, name: str, model_dir: Path, log_file: Path) -> str:
    job.report(progress=88, stage="生成索引", message="生成检索索引（.index）")
    args = ["index", "--model-name", name, "--index-algorithm", "Auto"]
    res = _run_stage(
        job,
        args,
        stage="生成索引",
        action="索引生成",
        log_file=log_file,
        timeout=1800,
    )
    cands: list[Path] = []
    try:
        for p in model_dir.iterdir():
            if p.is_file() and p.suffix.lower() == ".index" and p.stat().st_size > 0:
                cands.append(p)
    except OSError:
        cands = []
    preferred = model_dir / f"{name}.index"
    chosen: Path | None = None
    if preferred in cands:
        chosen = preferred
    elif cands:
        cands.sort(key=lambda p: (p.name.startswith("added"), -p.stat().st_mtime))
        chosen = cands[0]
    if chosen is None:
        raise RuntimeError(
            "索引生成失败：未生成索引文件（<name>.index）" + _tail_text(res)
        )
    job.log(f"索引已生成：{chosen.name}（{chosen.stat().st_size / 1048576:.2f} MB）")
    return chosen.name


# --------------------------------------------------------------------------- task entry
def train_task(job, params: dict) -> dict:
    """Background ``train`` task (CONTRACT §4)."""
    params = params or {}
    started = time.time()
    job.report(progress=0, stage="准备训练", message="校验参数与素材")
    name = validate_model_name(params.get("name"))
    epochs = _as_int(params.get("epochs", 60), "训练轮数", 1, 2000, 60)
    batch_size = _as_int(params.get("batch_size", 4), "batch 大小", 1, 50, 4)
    save_every_epoch = _as_int(params.get("save_every_epoch", 10), "保存间隔", 1, 100, 10)
    try:
        sample_rate = int(params.get("sample_rate") or 40000)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("采样率格式错误（需为整数）") from exc
    if sample_rate not in _SUPPORTED_SAMPLE_RATES:
        raise RuntimeError("当前仅支持 40000 Hz 训练（预训练模型为 40K；32K/48K 暂未提供预训练资源）")
    f0_method = str(params.get("f0_method") or "rmvpe").strip().lower()
    if f0_method not in _SUPPORTED_F0_METHODS:
        raise RuntimeError(f"音高提取算法仅支持 {' / '.join(_SUPPORTED_F0_METHODS)}（当前：{f0_method or '空'}）")

    sources = _resolve_sources(params, job)
    preview_param = _resolve_preview_param(params)
    # All read-only validation (engine, pretrained resources, disk) happens BEFORE
    # `_check_new_model`, which may delete an incomplete same-name model kept from a
    # previous failure (R-33): a failing dependency check must never destroy it.
    rvc_dir, _rvc_python, models_root = rvc.require_rvc_env()
    _check_pretrained(f0_method)
    rvc.ensure_disk_space(models_root if models_root.exists() else models_root.parent, 600, "模型训练")
    model_dir, dataset_dir = _check_new_model(name, job)

    created_at = store.now_iso()
    ts = time.strftime("%Y%m%d-%H%M%S")
    log_file = config.LOGS_DIR / f"train_{rvc.model_slug(name)}_{ts}.log"
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    trained_ok = False
    dataset_kept = False
    try:
        job.log(f"训练模型：{name}（{epochs} 轮 / batch {batch_size} / 每 {save_every_epoch} 轮保存 / {sample_rate} Hz / f0={f0_method}）")
        job.log(f"训练日志：{log_file}")
        job.log(f"训练集：{config.DATASETS_DIR / name}")
        if save_every_epoch > epochs:
            job.log(f"提示：保存间隔（{save_every_epoch}）大于总轮数（{epochs}），只会在最后一轮保存 1 个保存点")

        # ---- 1. dataset
        copied = _prepare_dataset(job, name, sources, dataset_dir)
        total_duration = sum(c["duration"] for c in copied)
        longest = max(copied, key=lambda c: c["duration"])
        job.log(f"训练集准备完成：{len(copied)} 条，共 {total_duration:.1f}s（最长 {longest['duration']:.1f}s）")
        if total_duration < 5:
            raise RuntimeError(f"训练素材总时长过短（{total_duration:.1f}s），请至少选择 10 秒以上的人声")

        # ---- 2. preprocess
        _preprocess(job, name, sample_rate, dataset_dir, model_dir, log_file)

        # ---- 3. extract
        _extract(job, name, sample_rate, f0_method, model_dir, log_file)

        # ---- 4. train
        checkpoints, parsed_epoch = _train(
            job,
            name,
            epochs=epochs,
            batch_size=batch_size,
            save_every_epoch=save_every_epoch,
            sample_rate=sample_rate,
            model_dir=model_dir,
            log_file=log_file,
        )
        trained_ok = True

        # ---- 5. index
        index_rel = _index(job, name, model_dir, log_file)

        # ---- 6. state (active = latest save point)
        latest = checkpoints[-1]
        preview_meta: dict
        if preview_param["mode"] == "preview":
            ref_source = Path(preview_param["path"])
            preview_meta = {
                "mode": "preview",
                "project_id": preview_param["project_id"],
                "stem_id": preview_param["stem_id"],
                "label": preview_param["label"],
            }
        else:
            ref_source = longest["wav"]
            preview_meta = {
                "mode": "longest",
                "file": longest["wav"].name,
                "source": longest.get("source", "stem"),
                "project_id": longest.get("project_id"),
                "stem_id": longest.get("stem_id"),
                "label": longest["label"],
                "duration": longest["duration"],
            }
            if longest.get("source") == "file":
                # v0.2: remember which workspace upload the longest clip came from.
                preview_meta["origin_file"] = longest.get("rel")
        rvc.patch_state(
            name,
            {
                "name": name,
                "source": "trained",
                "created_at": created_at,
                "index_rel": index_rel,
                "active_checkpoint_id": latest["id"],
                "dataset_rel": f"datasets/{name}",
                "preview_source": preview_meta,
                "incomplete": False,
                "params": {
                    "sample_rate": sample_rate,
                    "f0_method": f0_method,
                    "epochs": epochs,
                    "batch_size": batch_size,
                    "save_every_epoch": save_every_epoch,
                    "dataset_seconds": round(total_duration, 1),
                    "source_count": len(copied),
                    "source_files": sum(1 for s in copied if s.get("source") == "file"),
                    "preview_duration": 12.0,
                },
            },
        )

        # ---- 7. previews (one 12 s MP3 per save point)
        model = rvc.get_model(name)
        if model is None:
            raise RuntimeError("训练完成但模型扫描失败，请检查模型目录")
        targets = list(model.get("checkpoints") or [])
        job.report(progress=90, stage="生成试听", message=f"为 {len(targets)} 个保存点生成试听")
        # A preview source explicitly chosen by the caller wins; otherwise the
        # longest dataset clip (first 12 s) is used (CONTRACT §4).
        previews = rvc.make_previews(
            model,
            ref_source,
            targets,
            job=job,
            progress_start=90.0,
            progress_end=99.0,
            save_reference=True,
            overwrite_reference=True,
        )

        # ---- 8. verify + cleanup intermediates
        final_model = rvc.get_model(name)
        if final_model is None:
            raise RuntimeError("训练完成但模型扫描失败，请检查模型目录")
        missing_prev = [
            c["filename"]
            for c in final_model.get("checkpoints", [])
            if not c.get("preview_rel")
        ]
        if missing_prev:
            raise RuntimeError(
                f"试听生成不完整：{len(missing_prev)} 个保存点缺少试听（{', '.join(missing_prev[:3])}）"
            )
        if not final_model.get("index_rel"):
            raise RuntimeError("索引生成失败：模型目录中找不到 .index 文件")
        _cleanup_intermediates(model_dir, job)
        dataset_kept = True
        job.report(progress=100, stage="训练完成", message=f"模型“{name}”训练完成，共 {len(final_model['checkpoints'])} 个保存点")
        job.log(
            f"模型目录：{model_dir}（保留：{len(final_model['checkpoints'])} 个推理模型、索引、试听、reference.wav；"
            f"训练集保留在 {dataset_dir}）"
        )
        job.log(f"训练总耗时：{time.time() - started:.1f}s")
        return {
            "model_id": name,
            "checkpoints": [
                {
                    "id": c["id"],
                    "label": c["label"],
                    "filename": c["filename"],
                    "preview_rel": c["preview_rel"],
                    "preview_duration": c["preview_duration"],
                }
                for c in final_model["checkpoints"]
            ],
            "previews": previews,
            "index_rel": final_model.get("index_rel"),
            "active_checkpoint_id": final_model.get("active_checkpoint_id"),
            "dataset_duration": round(total_duration, 1),
            "elapsed_s": round(time.time() - started, 1),
        }
    except BaseException as exc:
        # PRODUCT “不丢已有成果 / 保留已生成保存点”: if training already produced
        # inference checkpoints, keep the model (and its dataset) usable; only a
        # run with zero save points is rolled back so the same name can be retried.
        try:
            ckpts_now = rvc.scan_checkpoints(name, model_dir, {}) if model_dir.is_dir() else []
        except Exception:
            ckpts_now = []
        hint = ""
        if ckpts_now:
            kept_names = ", ".join(c["filename"] for c in ckpts_now[:4])
            if len(ckpts_now) > 4:
                kept_names += f" 等 {len(ckpts_now)} 个"
            try:
                entry = rvc.read_state().get(name)
                if not isinstance(entry, dict) or entry.get("source") != "trained":
                    # Failure happened mid-train or at the index step, before the
                    # normal state write: register the preserved save points now.
                    index_rel_kept = None
                    try:
                        for p in model_dir.iterdir():
                            if p.is_file() and p.suffix.lower() == ".index" and p.stat().st_size > 0:
                                if index_rel_kept is None or p.name == f"{name}.index":
                                    index_rel_kept = p.name
                    except OSError:
                        pass
                    patch: dict = {
                        "name": name,
                        "source": "trained",
                        "created_at": created_at,
                        "active_checkpoint_id": ckpts_now[-1]["id"],
                        "dataset_rel": f"datasets/{name}",
                        "params": {
                            "sample_rate": sample_rate,
                            "f0_method": f0_method,
                            "epochs": epochs,
                            "batch_size": batch_size,
                            "save_every_epoch": save_every_epoch,
                            "source_count": len(sources),
                            "source_files": sum(1 for s in sources if s.get("source") == "file"),
                        },
                        "incomplete": not trained_ok,
                    }
                    if index_rel_kept:
                        patch["index_rel"] = index_rel_kept
                    rvc.patch_state(name, patch)
                _cleanup_intermediates(model_dir, job)
                dataset_kept = True
            except Exception as keep_exc:  # noqa: BLE001
                job.log(f"警告：保留已生成保存点/清理训练中间产物时出错：{keep_exc}")
            job.log(f"训练未完成，但已保留 {len(ckpts_now)} 个可推理保存点：{kept_names}")
            job.log("保留内容：保存点、索引（如有）、试听（如有）、reference.wav 与训练集；中间产物与 G_/D_ 断点已清理")
            if trained_ok:
                hint = (
                    f"模型已训练完成并保留 {len(ckpts_now)} 个保存点，索引/试听等后续步骤失败，"
                    "可稍后在“RVC 音色”页为保存点补生成试听"
                )
            else:
                hint = (
                    f"已保留 {len(ckpts_now)} 个可推理保存点，可在“RVC 音色”页使用；"
                    "重新训练同名模型将覆盖此未完成模型"
                )
        else:
            job.log("训练失败且未生成任何可推理保存点，清理本次训练的临时产物（模型目录与训练集拷贝），可直接重试")
            _safe_rmtree(model_dir, rvc.models_root())
            _safe_rmtree(dataset_dir, config.DATASETS_DIR)
            try:
                rvc.remove_state_entry(name)
            except Exception:
                pass
            hint = "未生成保存点，已清理本次训练临时产物，可直接重试"
        try:
            job.log(f"训练日志：{log_file}")
        except Exception:
            pass
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        raise RuntimeError(f"{exc}（{hint}）") from exc
    finally:
        if not dataset_kept:
            # Only drop the dataset when the run left no usable model behind.
            try:
                has_model = model_dir.is_dir() and bool(rvc.scan_checkpoints(name, model_dir, {}))
            except Exception:
                has_model = False
            if not has_model:
                _safe_rmtree(dataset_dir, config.DATASETS_DIR)


def train(model_id: str, params: dict | None = None, job=None) -> dict:
    """Programmatic entry point: run training with ``model_id`` as the model name.

    ``bridge`` uses the ``train`` task through :data:`TASKS`; this helper is for
    internal callers/tests that want to run the pipeline synchronously.
    """
    p = dict(params or {})
    p["name"] = model_id
    runner_job = job if job is not None else Job(store.new_id("j"), "train", p)
    return train_task(runner_job, p)


TASKS = {"train": train_task}

__all__ = ["TASKS", "train", "train_task", "validate_model_name"]
