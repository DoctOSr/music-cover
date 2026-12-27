#!/usr/bin/env bash
# MusicCover Studio · 开发机启动脚本（仅开发机布局使用，不面向普通用户）
#
# 开发机布局（仓库与已有工具链并排）：
#   <parent>/envs/uvr/bin/python   已装 audio-separator + pywebview 等的 UVR 环境
#   <parent>/rvc/Applio            Applio（RVC）仓库，.venv 在其下
#   <parent>/models/uvr            UVR 模型
#   <parent>/models/rvc            用户 RVC 模型（test01 等）
#
# 本脚本用上面的 Python 运行应用，并把对应路径写入 workspace/settings.json
# （workspace/ 已 gitignore，不会提交）。普通用户请用 setup_macos.sh + start_macos.command。
#
# 可用环境变量覆盖：
#   MUSIC_COVER_DEV_PYTHON / MUSIC_COVER_RVC_DIR / MUSIC_COVER_UVR_MODELS /
#   MUSIC_COVER_RVC_MODELS / MUSIC_COVER_PYTHON（仅作为 DEV_PY 未设时的备选）/ FFMPEG_BIN

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DEV_PY="${MUSIC_COVER_DEV_PYTHON:-${MUSIC_COVER_PYTHON:-$ROOT/../envs/uvr/bin/python}}"
RVC_DIR="${MUSIC_COVER_RVC_DIR:-$ROOT/../rvc/Applio}"
UVR_MODELS="${MUSIC_COVER_UVR_MODELS:-$ROOT/../models/uvr}"
RVC_MODELS="${MUSIC_COVER_RVC_MODELS:-$ROOT/../models/rvc}"
FFMPEG_BIN="${FFMPEG_BIN:-$(command -v ffmpeg 2>/dev/null || true)}"

if [ ! -x "$DEV_PY" ]; then
    echo "[错误] 找不到开发机 Python：$DEV_PY" >&2
    echo "  可用 MUSIC_COVER_DEV_PYTHON=/path/to/python 覆盖；或使用通用安装：" >&2
    echo "  bash scripts/setup_macos.sh && bash scripts/start_macos.command" >&2
    exit 2
fi

if ! "$DEV_PY" -c "import webview" >/dev/null 2>&1; then
    echo "[错误] $DEV_PY 缺少 pywebview（开发环境未装全）。" >&2
    echo "  可补装：uv pip install --python \"$DEV_PY\" -r \"$ROOT/requirements.txt\"" >&2
    exit 2
fi

if [ "$#" -eq 0 ] && [ ! -f "$ROOT/web/dist/index.html" ]; then
    echo "[错误] 找不到前端构建产物：$ROOT/web/dist/index.html" >&2
    echo "  开发机请在 web/ 目录执行：bun install && bun run build" >&2
    exit 3
fi

SETTINGS_ARGS=(--overwrite --uvr-python "$DEV_PY")
if [ -f "$RVC_DIR/core.py" ]; then
    SETTINGS_ARGS+=(--rvc-dir "$RVC_DIR")
fi
if [ -x "$RVC_DIR/.venv/bin/python" ]; then
    SETTINGS_ARGS+=(--rvc-python "$RVC_DIR/.venv/bin/python")
fi
if [ -d "$UVR_MODELS" ]; then
    SETTINGS_ARGS+=(--uvr-models-dir "$UVR_MODELS")
else
    echo "[警告] 未找到 UVR 模型目录：${UVR_MODELS}（可在应用设置页下载模型）" >&2
fi
if [ -d "$RVC_MODELS" ]; then
    SETTINGS_ARGS+=(--rvc-models-dir "$RVC_MODELS")
else
    echo "[警告] 未找到 RVC 模型目录：${RVC_MODELS}（将使用 workspace/models/rvc）" >&2
fi
if [ -n "$FFMPEG_BIN" ] && [ -x "$FFMPEG_BIN" ]; then
    SETTINGS_ARGS+=(--ffmpeg "$FFMPEG_BIN")
else
    echo "[警告] 未找到 ffmpeg（macOS: brew install ffmpeg）" >&2
fi

# 写入 workspace/settings.json（保留旧值规则被 --overwrite 覆盖，固定指向开发机布局）
"$DEV_PY" "$ROOT/scripts/configure_settings.py" "${SETTINGS_ARGS[@]}"

export PYTHONUTF8=1
export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"

echo
echo "MusicCover Studio（开发模式）"
echo "  仓库根目录: $ROOT"
echo "  运行环境  : $DEV_PY"
echo "  启动中（关闭应用窗口即退出）..."
echo

exec "$DEV_PY" "$ROOT/backend/main.py" "$@"
