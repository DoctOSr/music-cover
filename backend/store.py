"""Project / app-state persistence (JSON files under WORKSPACE)."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config

_lock = threading.RLock()
APP_STATE_FILE = config.WORKSPACE / "app_state.json"

_PROJECT_ID_RE = re.compile(r"^p_[0-9a-f]{8}$")
_STEM_ID_RE = re.compile(r"^s_[0-9a-f]{8}$")


def is_valid_project_id(project_id: object) -> bool:
    return isinstance(project_id, str) and bool(_PROJECT_ID_RE.match(project_id))


def is_valid_stem_id(stem_id: object) -> bool:
    return isinstance(stem_id, str) and bool(_STEM_ID_RE.match(stem_id))


def _safe_project_path(project_id: str) -> Path:
    """Resolve a project dir and guarantee it stays inside PROJECTS_DIR."""
    if not is_valid_project_id(project_id):
        raise ValueError(f"invalid project id: {project_id!r}")
    base = config.PROJECTS_DIR.resolve()
    target = (base / project_id).resolve()
    if target.parent != base:
        raise ValueError(f"invalid project id: {project_id!r}")
    return target


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def new_id(prefix: str = "id") -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text("utf-8"))
    except Exception:
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(path)


def project_dir(project_id: str) -> Path:
    return _safe_project_path(project_id)


def project_file(project_id: str) -> Path:
    return project_dir(project_id) / "project.json"


def list_projects() -> list[dict]:
    with _lock:
        config.ensure_workspace()
        out: list[dict] = []
        if config.PROJECTS_DIR.is_dir():
            for d in sorted(config.PROJECTS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if not d.is_dir():
                    continue
                data = _read_json(d / "project.json")
                if isinstance(data, dict) and data.get("id"):
                    out.append(data)
        out.sort(key=lambda p: p.get("updated_at") or "", reverse=True)
        return out


def get_project(project_id: str) -> dict | None:
    if not is_valid_project_id(project_id):
        return None
    with _lock:
        data = _read_json(project_file(project_id))
        return data if isinstance(data, dict) and data.get("id") else None


def save_project(project: dict) -> dict:
    with _lock:
        pid = project.get("id")
        _safe_project_path(pid)
        project["updated_at"] = now_iso()
        _write_json(project_file(pid), project)
        return project


def delete_project(project_id: str) -> bool:
    if not is_valid_project_id(project_id):
        raise ValueError(f"invalid project id: {project_id!r}")
    with _lock:
        d = _safe_project_path(project_id)
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
        app_state = get_app_state()
        if app_state.get("active_project_id") == project_id:
            app_state["active_project_id"] = None
            set_app_state(app_state)
        return True


def stem_path(project: dict, stem: dict) -> Path:
    return project_dir(project["id"]) / stem["rel"]


def add_stem(project: dict, *, kind: str, label: str, rel: str, **fields) -> dict:
    """Append a stem record to project['stems'] (does not write audio)."""
    stem = {
        "id": new_id("s"),
        "kind": kind,
        "label": label,
        "rel": rel,
        "duration": fields.pop("duration", None),
        "sample_rate": fields.pop("sample_rate", None),
        "channels": fields.pop("channels", None),
        "source_stem_id": fields.pop("source_stem_id", None),
        "model_id": fields.pop("model_id", None),
        "checkpoint_id": fields.pop("checkpoint_id", None),
        "model_label": fields.pop("model_label", None),
        "created_at": now_iso(),
    }
    stem.update(fields)
    project.setdefault("stems", []).append(stem)
    return stem


def get_stem(project: dict, stem_id: str) -> dict | None:
    if not is_valid_stem_id(stem_id):
        return None
    for s in project.get("stems", []):
        if s.get("id") == stem_id:
            return s
    return None


def remove_stem(project: dict, stem_id: str, delete_file: bool = True) -> bool:
    if not is_valid_stem_id(stem_id):
        return False
    stems = project.get("stems", [])
    for i, s in enumerate(stems):
        if s.get("id") == stem_id:
            stems.pop(i)
            if delete_file:
                try:
                    p = stem_path(project, s)
                    if p.is_file():
                        p.unlink()
                except OSError:
                    pass
            return True
    return False


def get_app_state() -> dict:
    with _lock:
        data = _read_json(APP_STATE_FILE, {})
        return data if isinstance(data, dict) else {}


def set_app_state(patch: dict) -> dict:
    with _lock:
        data = get_app_state()
        data.update(patch)
        _write_json(APP_STATE_FILE, data)
        return data


def get_active_project() -> dict | None:
    pid = get_app_state().get("active_project_id")
    return get_project(pid) if pid else None


def set_active_project(project_id: str | None) -> None:
    if project_id is not None and (not is_valid_project_id(project_id) or not project_file(project_id).is_file()):
        raise ValueError(f"project not found: {project_id}")
    set_app_state({"active_project_id": project_id})
