"""Desktop entry: pywebview window + Python bridge (no HTTP server)."""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# never send localhost traffic through an HTTP proxy
for _key in ("NO_PROXY", "no_proxy"):
    _cur = os.environ.get(_key, "")
    _parts = [p for p in _cur.split(",") if p]
    for _h in ("localhost", "127.0.0.1", "::1"):
        if _h not in _parts:
            _parts.append(_h)
    os.environ[_key] = ",".join(_parts)

from backend import config  # noqa: E402
from backend.bridge import Api  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="MusicCover Studio")
    p.add_argument("--debug", action="store_true", help="enable webview devtools & logs")
    p.add_argument("--version", action="store_true", help="print version and exit")
    p.add_argument(
        "--test-js",
        metavar="FILE",
        help="QA hook: after load, evaluate a JS file inside the window, print result, then exit",
    )
    p.add_argument("--test-wait", type=float, default=3.0, help="seconds to wait before evaluating --test-js")
    return p


def _find_free_port(preferred: int = 42001) -> int:
    """Prefer the stable port (keeps localStorage across restarts), fall back to any free one."""
    for port in (preferred, 0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", port))
            return int(sock.getsockname()[1])
        except OSError:
            continue
        finally:
            sock.close()
    raise RuntimeError("no free local port available")


def _acquire_single_instance(lock_path: Path):
    """OS-level file lock, auto-released when the process exits. Returns file handle or None."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+")
    try:
        fh.seek(0)
        fh.write("x")
        fh.flush()
        if sys.platform.startswith("win"):
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fh
    except OSError:
        try:
            fh.close()
        except Exception:
            pass
        return None


def _notify_already_running() -> None:
    msg = "MusicCover Studio 已经在运行，请切换到已打开的窗口。"
    print(msg, flush=True)
    try:
        if sys.platform == "darwin":
            subprocess.run(
                ["osascript", "-e", f'display dialog "{msg}" buttons {{"好"}} default button 1 with icon note'],
                timeout=30,
                check=False,
            )
        elif sys.platform.startswith("win"):
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, msg, "MusicCover Studio", 0x40)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.version:
        print(config.app_version())
        return 0

    config.ensure_workspace()

    lock = _acquire_single_instance(config.WORKSPACE / ".app.lock")
    if lock is None:
        _notify_already_running()
        return 4

    try:
        import webview
    except Exception as exc:  # noqa: BLE001
        print("缺少 pywebview，请运行安装脚本 scripts/setup_macos.sh 或 scripts/setup_windows.ps1")
        print(f"详情: {exc}")
        return 2

    dist = ROOT / "web" / "dist" / "index.html"
    if not dist.is_file():
        print(f"找不到前端构建产物: {dist}")
        print("请确认仓库包含 web/dist（已构建），或在 web/ 目录执行 `bun install && bun run build`。")
        return 3

    api = Api()
    window = webview.create_window(
        "MusicCover Studio",
        url=str(dist),
        js_api=api,
        width=1440,
        height=920,
        min_size=(1120, 720),
        background_color="#0b0e14",
        text_select=True,
        confirm_close=False,
    )
    api._window = window

    if args.test_js:
        js_path = Path(args.test_js).expanduser().resolve()

        def _run_test():
            try:
                time.sleep(max(0.5, args.test_wait))
                code = js_path.read_text("utf-8")
                # evaluate_js has an async variant returning a promise result
                result = window.evaluate_js(code)
                print("TEST_JS_RESULT: " + json.dumps(result, ensure_ascii=False, default=str), flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"TEST_JS_ERROR: {exc}", flush=True)
            finally:
                try:
                    window.destroy()
                except Exception:
                    pass

        threading.Thread(target=_run_test, daemon=True).start()

    port = _find_free_port(42001)
    webview.start(
        debug=args.debug,
        private_mode=False,
        storage_path=str(config.WORKSPACE / "webview"),
        http_server=False,
        http_port=port,
    )
    try:
        lock.close()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
