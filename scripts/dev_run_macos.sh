#!/usr/bin/env bash
# MusicCover Studio · 开发机启动脚本（v0.2 Electron；仅开发机并排布局使用）
#
# 开发机布局（仓库与已有工具链并排）：
#   <parent>/envs/uvr/bin/python   已装 audio_separator + ncmdump + sherpa_onnx 等（作为 RPC 后端 Python）
#   <parent>/rvc/Applio            Applio（RVC）仓库，.venv 在其下
#   <parent>/models/uvr            UVR 模型
#   <parent>/models/rvc            用户 RVC 模型（test01 等）
#   <parent>/music-cover/          本仓库（含 web/dist 与 node_modules）
#
# 本脚本导出 MUSIC_COVER_PYTHON=../envs/uvr/bin/python 后启动 Electron；
# 其余引擎路径由 backend/config.py 自动探测（../envs/uvr、../rvc/Applio、../models/...）或沿用
# workspace/settings.json（已 gitignore）。普通用户请用 setup_macos.sh + start_macos.command 或 dmg。
#
# 可用环境变量覆盖：
#   MUSIC_COVER_DEV_PYTHON / MUSIC_COVER_PYTHON / MUSIC_COVER_DATA /
#   MUSIC_COVER_ENGINES_DIR / MUSIC_COVER_ELECTRON_BIN / FFMPEG_BIN
# 参数透传给 Electron：--debug、--test-js <file>、--headless、--print-runtime 等。

set -euo pipefail

# 某些终端/Node 环境会设置 ELECTRON_RUN_AS_NODE=1，导致 Electron 以 Node 模式运行；启动前清除。
unset ELECTRON_RUN_AS_NODE

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DEV_PY="${MUSIC_COVER_DEV_PYTHON:-${MUSIC_COVER_PYTHON:-$ROOT/../envs/uvr/bin/python}}"
RVC_DIR="${MUSIC_COVER_RVC_DIR:-$ROOT/../rvc/Applio}"
UVR_MODELS="${MUSIC_COVER_UVR_MODELS:-$ROOT/../models/uvr}"
RVC_MODELS="${MUSIC_COVER_RVC_MODELS:-$ROOT/../models/rvc}"

# --- Electron（优先仓库内 Node 版；否则 release/ 下已打包 app）---
ELECTRON_BIN=""
if [ -n "${MUSIC_COVER_ELECTRON_BIN:-}" ] && [ -x "${MUSIC_COVER_ELECTRON_BIN}" ]; then
    ELECTRON_BIN="${MUSIC_COVER_ELECTRON_BIN}"
elif [ -f "$ROOT/node_modules/electron/path.txt" ]; then
    REL="$(cat "$ROOT/node_modules/electron/path.txt" 2>/dev/null || true)"
    if [ -n "$REL" ] && [ -x "$ROOT/node_modules/electron/dist/$REL" ]; then
        ELECTRON_BIN="$ROOT/node_modules/electron/dist/$REL"
    fi
fi
if [ -z "$ELECTRON_BIN" ] && [ -x "$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron" ]; then
    ELECTRON_BIN="$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
fi
if [ -z "$ELECTRON_BIN" ]; then
    echo "[错误] 未找到 Electron：请先在仓库根执行 npm install（Node 20+）。" >&2
    echo "  也可打包后使用：npm run dist:mac（产物在 release/）。" >&2
    exit 2
fi
if [ ! -f "$ROOT/web/dist/index.html" ]; then
    echo "[错误] 找不到前端构建产物：$ROOT/web/dist/index.html" >&2
    echo "  请先执行：cd web && bun install --frozen-lockfile && bun run build（或 npm run build:web）" >&2
    exit 3
fi

# --- 开发机 Python 后端环境 ---
if [ -x "$DEV_PY" ] && "$DEV_PY" -c "import ncmdump" >/dev/null 2>&1; then
    export MUSIC_COVER_PYTHON="$DEV_PY"
    PY_STATE="$DEV_PY"
else
    echo "[警告] 开发机 Python 不可用或缺少 ncmdump：$DEV_PY" >&2
    echo "        将回退到 Electron 自动探测（engines/app-venv → engines/uvr-venv → ../envs/uvr）。" >&2
    PY_STATE="(自动探测)"
fi

export MUSIC_COVER_DATA="${MUSIC_COVER_DATA:-$ROOT/workspace}"
export MUSIC_COVER_ENGINES_DIR="${MUSIC_COVER_ENGINES_DIR:-$ROOT/engines}"
export PYTHONUTF8=1
export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"

echo "MusicCover Studio（开发机模式）"
echo "  仓库根目录: $ROOT"
echo "  Electron  : $ELECTRON_BIN"
echo "  后端 Python: $PY_STATE"
echo "  数据目录  : $MUSIC_COVER_DATA"
[ -f "$RVC_DIR/core.py" ] || echo "  [警告] 未找到 Applio：$RVC_DIR" >&2
[ -d "$UVR_MODELS" ] || echo "  [警告] 未找到 UVR 模型目录：$UVR_MODELS" >&2
[ -d "$RVC_MODELS" ] || echo "  [警告] 未找到 RVC 模型目录：$RVC_MODELS" >&2
echo "  启动中（关闭应用窗口即退出）..."
echo

# Electron/Node 会拒绝 `--debug`（DEP0062）；统一映射为应用层开关 `--mc-debug`
PASS_ARGS=()
for _a in "$@"; do
    if [ "$_a" = "--debug" ]; then _a="--mc-debug"; fi
    PASS_ARGS+=("$_a")
done
if [ "${#PASS_ARGS[@]}" -gt 0 ]; then set -- "${PASS_ARGS[@]}"; else set --; fi

exec "$ELECTRON_BIN" "$ROOT" "$@"
