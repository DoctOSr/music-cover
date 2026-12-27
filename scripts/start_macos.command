#!/usr/bin/env bash
# MusicCover Studio · macOS 启动器（Finder 双击即可；也可 bash scripts/start_macos.command）
#
# 定位 Python 的顺序（选第一个能 `import webview` 的解释器）：
#   1) 环境变量 MUSIC_COVER_PYTHON
#   2) engines/app-venv/bin/python        （setup_macos.sh 安装的主程序环境）
#   3) engines/uvr-venv/bin/python        （只装了 UVR 环境时也能启动）
#   4) .venv/bin/python、venv/bin/python  （仓库根手动建的 venv）
#   5) ../envs/uvr/bin/python             （开发机布局 fallback）
#
# 首次从浏览器下载的 ZIP 可能丢失执行权限：chmod +x scripts/start_macos.command
# 若被 Gatekeeper 拦截：右键（Control-点击）→ 打开 → 打开。详见 docs/INSTALL.md。

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1

pause_on_error() {
    if [ -t 0 ] && [ -t 1 ]; then
        printf '\n按回车键关闭窗口...'
        read -r _ || true
        printf '\n'
    fi
}

die() {
    printf '\n[启动失败] %s\n' "$*" >&2
    pause_on_error
    exit 1
}

candidate_pythons() {
    if [ -n "${MUSIC_COVER_PYTHON:-}" ]; then
        printf '%s\n' "$MUSIC_COVER_PYTHON"
    fi
    printf '%s\n' \
        "$ROOT/engines/app-venv/bin/python" \
        "$ROOT/engines/uvr-venv/bin/python" \
        "$ROOT/.venv/bin/python" \
        "$ROOT/venv/bin/python" \
        "$ROOT/../envs/uvr/bin/python"
}

PY=""
NEAR_MISS=""
while IFS= read -r cand; do
    [ -n "$cand" ] || continue
    [ -x "$cand" ] || continue
    if "$cand" -c "import webview" >/dev/null 2>&1; then
        PY="$cand"
        break
    fi
    if [ -z "$NEAR_MISS" ]; then
        NEAR_MISS="$cand"
    fi
done < <(candidate_pythons)

if [ -z "$PY" ]; then
    if [ -n "$NEAR_MISS" ]; then
        printf '\n[启动失败] 找到 Python 但缺少 pywebview：%s\n' "$NEAR_MISS" >&2
        printf '  - 推荐运行一键安装：bash scripts/setup_macos.sh\n' >&2
        printf '  - 或给该环境补装：uv pip install --python "%s" -r requirements.txt\n' "$NEAR_MISS" >&2
    else
        printf '\n[启动失败] 未找到可用的运行环境（engines/app-venv、engines/uvr-venv、.venv、../envs/uvr 均不可用）。\n' >&2
        printf '  - 请先运行一键安装：bash scripts/setup_macos.sh\n' >&2
        printf '  - 开发机可运行：bash scripts/dev_run_macos.sh\n' >&2
        printf '  - 也可手动指定：MUSIC_COVER_PYTHON=/path/to/python bash scripts/start_macos.command\n' >&2
    fi
    pause_on_error
    exit 2
fi

if [ "$#" -eq 0 ] && [ ! -f "$ROOT/web/dist/index.html" ]; then
    printf '\n[启动失败] 找不到前端构建产物：%s\n' "$ROOT/web/dist/index.html" >&2
    printf '  - 正式发布包应已包含 web/dist；请确认仓库完整。\n' >&2
    printf '  - 开发机请在 web/ 目录执行：bun install && bun run build\n' >&2
    pause_on_error
    exit 3
fi

# 中文路径/日志编码更稳；MPS 回退开关与 backend/config.py 保持一致。
export PYTHONUTF8=1
export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"

printf 'MusicCover Studio\n'
printf '  仓库根目录: %s\n' "$ROOT"
printf '  运行环境  : %s\n' "$PY"
printf '  启动中（关闭应用窗口即退出）...\n\n'

exec "$PY" "$ROOT/backend/main.py" "$@"
