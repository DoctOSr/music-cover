#!/usr/bin/env python3
"""Download missing model resources for MusicCover Studio (CLI).

This is the same work as the in-app Settings page "一键下载缺失依赖": it asks
each backend module for its ``deps()`` and downloads whatever is missing
(UVR separation models, RVC pretrained resources, sherpa-onnx diarization
models), using the mirror list provided by the backend.

The in-app Settings page is the primary path; this CLI exists for
``scripts/setup_*.{sh,ps1} --with-models`` and for headless/offline setups.

Usage:
    python scripts/download_models.py            # download everything missing
    python scripts/download_models.py --list     # only list what is missing

Tips:
    * Proxy:   export https_proxy=http://127.0.0.1:7897   (port per your proxy)
    * Re-run is safe: files that already exist are skipped.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class ConsoleJob:
    """Minimal job object compatible with ``backend.downloads.download_missing(job)``."""

    def __init__(self) -> None:
        self._last = ""

    def report(self, progress: float | None = None, stage: str | None = None, message: str | None = None) -> None:
        parts = []
        if stage:
            parts.append(f"[{stage}]")
        if progress is not None:
            parts.append(f"{float(progress):.0f}%")
        if message:
            parts.append(str(message))
        line = " ".join(parts)
        if line and line != self._last:
            self._last = line
            print(line, flush=True)

    def log(self, line: str) -> None:
        print(f"  {line}", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Download missing MusicCover Studio model files")
    ap.add_argument("--list", action="store_true", help="只列出缺失项，不下载")
    args = ap.parse_args(argv)

    try:
        from backend import config, downloads
    except Exception as exc:  # noqa: BLE001
        print(f"[错误] 无法导入 backend：{type(exc).__name__}: {exc}", file=sys.stderr)
        print("请在仓库根目录运行，并先完成依赖安装（scripts/setup_macos.sh / setup_windows.ps1）。", file=sys.stderr)
        return 1

    config.ensure_workspace()

    # Be honest when a backend module is absent/broken: its deps() cannot be listed.
    for name in ("separation", "rvc", "diarization"):
        try:
            __import__(f"backend.{name}")
        except Exception as exc:  # noqa: BLE001
            print(
                f"[警告] backend.{name} 无法加载（{type(exc).__name__}: {exc}），其模型需求可能未计入本次检查。",
                file=sys.stderr,
            )

    try:
        deps = downloads.missing_deps()
    except Exception as exc:  # noqa: BLE001
        print(f"[错误] 检查缺失依赖失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if not deps:
        print("所有模型依赖均已就绪，无需下载。")
        return 0

    print(f"缺失 {len(deps)} 项模型依赖：")
    for dep in deps:
        label = dep.get("label") or dep.get("id") or "?"
        size = dep.get("size_mb")
        extra = f"（约 {size} MB）" if size else ""
        print(f"  - {dep.get('id', '?')}: {label}{extra}")
    if args.list:
        return 0

    job = ConsoleJob()
    print("\n开始下载（已存在的文件会自动跳过；如网络中断可重试，或改用应用内设置页下载）：", flush=True)
    try:
        result = downloads.download_deps_task(job, {})
    except Exception as exc:  # noqa: BLE001
        print(f"\n[错误] 下载中断：{type(exc).__name__}: {exc}", file=sys.stderr)
        print("可稍后在应用「设置」页重试，或检查网络/代理后重新运行本脚本。", file=sys.stderr)
        return 1

    remaining: list[dict] = []
    try:
        remaining = downloads.missing_deps()
    except Exception:  # noqa: BLE001
        pass
    downloaded = (result or {}).get("downloaded", [])
    print(f"\n本次下载完成 {len(downloaded)} 项；仍缺失 {len(remaining)} 项。")
    if remaining:
        for dep in remaining:
            print(f"  - 仍缺失 {dep.get('id', '?')}: {dep.get('label', '')}", file=sys.stderr)
        print("可稍后在应用「设置」页重试，或设置代理后重新运行本脚本。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
