#!/usr/bin/env bash
# MusicCover Studio · macOS 一键安装脚本
#
# 用法:
#   bash scripts/setup_macos.sh                # 完整安装（幂等，可重复运行）
#   bash scripts/setup_macos.sh --with-models  # 安装依赖并下载缺失模型（Electron 安装/修复默认启用；约 1.5 GB）
#   bash scripts/setup_macos.sh --help         # 查看全部选项
#
# v0.2：Electron 桌面外壳 + Python stdio JSON-RPC 后端（backend/rpc_server.py）。
# 安装内容（默认位于仓库内，不污染系统 Python / 不写死本机路径）：
#   <engines>/app-venv   后端运行环境（requirements.txt：ncmdump/sherpa-onnx/numpy/soundfile/requests/psutil）
#   <engines>/uvr-venv   UVR 人声分离环境（requirements-uvr.txt: audio-separator[cpu]）
#   <engines>/Applio     RVC 引擎（git clone + .venv，安装 Applio 的 requirements-engine.txt）
#   workspace/           用户数据、模型、settings.json（已 gitignore）
# <engines> 默认 <repo>/engines；可用 --engines-dir 或 MUSIC_COVER_ENGINES_DIR 指定
# （Electron 打包版调用时传 <userData>/engines；workspace 由 MUSIC_COVER_DATA 指定）。
#
# 详细说明与常见问题见 docs/INSTALL.md。

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# ---------------------------------------------------------------------------
# 输出工具
# ---------------------------------------------------------------------------
if [ -t 1 ] && [ "${NO_COLOR:-}" = "" ]; then
    C_RESET=$'\033[0m'; C_BLUE=$'\033[1;34m'; C_GREEN=$'\033[1;32m'
    C_YELLOW=$'\033[1;33m'; C_RED=$'\033[1;31m'
else
    C_RESET=''; C_BLUE=''; C_GREEN=''; C_YELLOW=''; C_RED=''
fi
step() { printf '\n%s==> %s%s\n' "$C_BLUE" "$*" "$C_RESET"; }
info() { printf '    %s\n' "$*"; }
ok()   { printf '%s[ok]%s %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '%s[警告]%s %s\n' "$C_YELLOW" "$C_RESET" "$*" >&2; }
err()  { printf '%s[错误]%s %s\n' "$C_RED" "$C_RESET" "$*" >&2; }
die()  { err "$*"; exit 1; }

on_error() {
    local code=$?
    local line="${BASH_LINENO[0]:-?}"
    printf '\n' >&2
    err "安装未完成（退出码 ${code}，位置约在第 ${line} 行）。"
    cat >&2 <<'HINTS'
常见原因与处理：
  - 网络/下载失败：先设置代理再重试，例如 export https_proxy=http://127.0.0.1:7897（端口按你的代理改）
    或换 PyPI 镜像：export UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
  - uv 下载 Python 3.12 失败：先设置代理；或指定已安装的 Python 3.12：
    MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12 bash scripts/setup_macos.sh
  - git clone Applio 失败：设置代理后重试；或手动 git clone 到 engines/Applio（或 --engines-dir 指定目录下）再运行本脚本
  - 本脚本可重复运行：已完成的步骤会自动跳过，不会删除已有引擎和模型。
HINTS
    exit "$code"
}
trap on_error ERR

usage() {
    cat <<'USAGE'
MusicCover Studio · macOS 一键安装

用法:
  bash scripts/setup_macos.sh [选项]

选项:
  --engines-dir <dir> 引擎安装目录（默认 <repo>/engines；Electron 打包版传 <userData>/engines）
  --with-models      安装完成后立即下载缺失模型（约 1.5 GB；Electron 安装/修复默认启用；
                     下载失败不会中止安装，可在应用「设置 → 缺失依赖」一键重试）
  --update           强制同步已有 venv 的依赖（默认健康则跳过）
  --update-applio    对已有 <engines>/Applio 执行 git pull --ff-only 并同步依赖
  --skip-app         跳过 app-venv（主程序/后端环境）
  --skip-uvr         跳过 uvr-venv（UVR 人声分离环境）
  --skip-applio      跳过 Applio（RVC 环境）
  --skip-engines     等价于 --skip-uvr --skip-applio（只更新主程序环境和 settings）
  --no-uv-install    找不到 uv 时不自动安装（直接报错）
  -y, --yes          非交互确认（兼容 Electron/CI 调用；脚本本身不会询问或暂停）
  -h, --help         显示帮助

环境变量（可选）:
  HTTPS_PROXY / https_proxy   透传给 uv / git / curl；本机示例: http://127.0.0.1:7897
  UV_DEFAULT_INDEX            PyPI 镜像，例如 https://pypi.tuna.tsinghua.edu.cn/simple
  PIP_INDEX_URL               未设 UV_DEFAULT_INDEX 时作为默认源
  PIP_EXTRA_INDEX_URL         未设 UV_EXTRA_INDEX_URL 时作为附加源
  UV_OFFLINE=1                离线模式（仅用 uv 缓存；首次安装不适用）
  UV_HTTP_TIMEOUT             下载超时秒数（默认 300）
  UV_BIN                      指定 uv 可执行文件路径
  MUSIC_COVER_PYTHON_VERSION  默认 3.12；也可填已安装的 Python 3.12 解释器路径
  MUSIC_COVER_DATA            自定义 workspace 目录（默认 <repo>/workspace）
  MUSIC_COVER_ENGINES_DIR     引擎安装目录（默认 <repo>/engines；--engines-dir 优先）
  APPLIO_REPO                 Applio 仓库地址（默认 https://github.com/IAHispano/Applio.git）

安装目录:
  <engines>/app-venv   <engines>/uvr-venv   <engines>/Applio (+ <engines>/Applio/.venv)
  workspace/           （用户数据、模型、settings.json，已 gitignore）

Electron 打包版：MUSIC_COVER_ENGINES_DIR=<userData>/engines、MUSIC_COVER_DATA=<userData>/workspace，
由主进程以 `--engines-dir <dir> --yes` 非交互调用，stdin 关闭；日志写到 <userData>/logs/setup.log。

注意:
  - 本脚本不会自动安装 ffmpeg；检测不到时会提示 brew install ffmpeg（或写入已有路径）。
  - 本脚本不会自动安装 Homebrew、git；git 随 Xcode Command Line Tools 提供（xcode-select --install）。
  - 模型文件（UVR / RVC 预训练 / 多人声，约 1.5 GB；RVC 预训练约 780 MB）：Electron 安装/修复（--with-models）
    会默认下载；下载失败不会导致安装失败（退出码 0），可稍后在应用「设置 → 缺失依赖」一键重试，或设代理后重跑 --with-models。
    单独命令行运行默认不下载；也可用 --with-models 或稍后在应用内设置页下载。
USAGE
}

# ---------------------------------------------------------------------------
# 参数
# ---------------------------------------------------------------------------
WITH_MODELS=0
FORCE_UPDATE=0
UPDATE_APPLIO=0
SKIP_APP=0
SKIP_UVR=0
SKIP_APPLIO=0
NO_UV_INSTALL=0
ENGINES_DIR_ARG=""
ASSUME_YES=0

while [ $# -gt 0 ]; do
    case "$1" in
        --engines-dir)
            shift
            [ $# -gt 0 ] || die "--engines-dir 需要一个目录参数"
            ENGINES_DIR_ARG="$1"
            ;;
        --engines-dir=*)  ENGINES_DIR_ARG="${1#*=}" ;;
        --with-models)    WITH_MODELS=1 ;;
        --update)         FORCE_UPDATE=1 ;;
        --update-applio)  UPDATE_APPLIO=1 ;;
        --skip-app)       SKIP_APP=1 ;;
        --skip-uvr)       SKIP_UVR=1 ;;
        --skip-applio)    SKIP_APPLIO=1 ;;
        --skip-engines)   SKIP_UVR=1; SKIP_APPLIO=1 ;;
        --no-uv-install)  NO_UV_INSTALL=1 ;;
        -y|--yes)         ASSUME_YES=1 ;;
        -h|--help)        usage; exit 0 ;;
        *)                err "未知参数: $1"; usage; exit 2 ;;
    esac
    shift
done

# ---------------------------------------------------------------------------
# 路径与常量
# ---------------------------------------------------------------------------
ENGINES_DIR="${ENGINES_DIR_ARG:-${MUSIC_COVER_ENGINES_DIR:-$ROOT/engines}}"
case "$ENGINES_DIR" in
    "~"/*) ENGINES_DIR="$HOME/${ENGINES_DIR#\~/}" ;;
esac
case "$ENGINES_DIR" in
    /*) ;;
    *) ENGINES_DIR="$ROOT/$ENGINES_DIR" ;;
esac
mkdir -p "$ENGINES_DIR"
ENGINES_DIR="$(cd "$ENGINES_DIR" && pwd)"
export MUSIC_COVER_ENGINES_DIR="$ENGINES_DIR"

APP_VENV="$ENGINES_DIR/app-venv"
APP_PY="$APP_VENV/bin/python"
UVR_VENV="$ENGINES_DIR/uvr-venv"
UVR_PY="$UVR_VENV/bin/python"
UVR_BIN="$UVR_VENV/bin/audio-separator"
RVC_DIR="$ENGINES_DIR/Applio"
RVC_PY="$RVC_DIR/.venv/bin/python"
APPLIO_REPO="${APPLIO_REPO:-https://github.com/IAHispano/Applio.git}"
PY_SPEC="${MUSIC_COVER_PYTHON_VERSION:-3.12}"

WORKSPACE="${MUSIC_COVER_DATA:-$ROOT/workspace}"
case "$WORKSPACE" in
    "~"/*) WORKSPACE="$HOME/${WORKSPACE#\~/}" ;;
esac

export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-300}"
export PYTHONUTF8=1
if [ -z "${UV_DEFAULT_INDEX:-}" ] && [ -n "${PIP_INDEX_URL:-}" ]; then
    export UV_DEFAULT_INDEX="$PIP_INDEX_URL"
fi
if [ -z "${UV_EXTRA_INDEX_URL:-}" ] && [ -n "${PIP_EXTRA_INDEX_URL:-}" ]; then
    export UV_EXTRA_INDEX_URL="$PIP_EXTRA_INDEX_URL"
fi

UNAME_S="$(uname -s 2>/dev/null || echo unknown)"
if [ "$UNAME_S" != "Darwin" ]; then
    warn "本脚本面向 macOS（当前系统: ${UNAME_S}）；路径与命令基本兼容 Linux，但未做验证。"
fi

if [ "$ASSUME_YES" = "1" ]; then
    export MUSIC_COVER_NONINTERACTIVE=1
fi

printf '%s\n' "MusicCover Studio · macOS 安装（v0.2 Electron 后端环境）"
printf '  仓库根目录 : %s\n' "$ROOT"
printf '  引擎目录   : %s\n' "$ENGINES_DIR"
printf '  工作区目录 : %s\n' "$WORKSPACE"
printf '  Python 版本: %s（由 uv 准备）\n' "$PY_SPEC"
if [ -n "${HTTPS_PROXY:-${https_proxy:-}}" ]; then
    printf '  代理       : 已设置（透传给 uv / git / curl）\n'
else
    printf '  代理       : 未设置（网络慢/无法访问 GitHub 时可 export https_proxy=http://127.0.0.1:7897）\n'
fi
if [ -n "${UV_DEFAULT_INDEX:-}" ]; then
    printf '  PyPI 源    : %s\n' "$UV_DEFAULT_INDEX"
fi
if [ "${UV_OFFLINE:-}" = "1" ]; then
    printf '  uv 模式    : 离线（UV_OFFLINE=1）\n'
fi

mkdir -p "$ENGINES_DIR" "$WORKSPACE/models/uvr" "$WORKSPACE/models/rvc"

# ---------------------------------------------------------------------------
# 健康检查函数
# ---------------------------------------------------------------------------
app_healthy() {
    [ -x "$APP_PY" ] && "$APP_PY" -c "import ncmdump, sherpa_onnx, numpy, soundfile, requests, psutil" >/dev/null 2>&1
}

uvr_healthy() {
    [ -x "$UVR_PY" ] && [ -x "$UVR_BIN" ] && "$UVR_PY" -c "import audio_separator" >/dev/null 2>&1
}

applio_healthy() {
    [ -f "$RVC_DIR/core.py" ] && [ -x "$RVC_PY" ] && \
        "$RVC_PY" -c "import torch, faiss, librosa, soundfile, onnxruntime, torchcrepe, torchfcpe, transformers, einops, click, tensorboard" >/dev/null 2>&1 && \
        ( cd "$RVC_DIR" && "$RVC_PY" core.py --help >/dev/null 2>&1 )
}

find_uv() {
    if [ -n "${UV_BIN:-}" ] && [ -x "${UV_BIN}" ]; then
        UV="$UV_BIN"; return 0
    fi
    if command -v uv >/dev/null 2>&1; then
        UV="$(command -v uv)"; return 0
    fi
    local c
    for c in "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv" "/opt/homebrew/bin/uv" "/usr/local/bin/uv"; do
        if [ -x "$c" ]; then
            UV="$c"; return 0
        fi
    done
    return 1
}

detect_ffmpeg() {
    local c
    if [ -n "${FFMPEG_BIN:-}" ] && [ -x "${FFMPEG_BIN}" ]; then
        printf '%s\n' "$FFMPEG_BIN"; return 0
    fi
    c="$(command -v ffmpeg 2>/dev/null || true)"
    if [ -z "$c" ]; then
        for c in /opt/homebrew/bin/ffmpeg /usr/local/bin/ffmpeg; do
            if [ -x "$c" ]; then
                printf '%s\n' "$c"; return 0
            fi
        done
        printf '\n'
        return 0
    fi
    printf '%s\n' "$c"
}

pick_helper_python() {
    local c
    for c in "$APP_PY" "$UVR_PY" "$RVC_PY"; do
        if [ -x "$c" ]; then
            printf '%s\n' "$c"; return 0
        fi
    done
    if command -v python3 >/dev/null 2>&1; then
        command -v python3; return 0
    fi
    return 1
}

# ---------------------------------------------------------------------------
# 1/7 uv 与 Python
# ---------------------------------------------------------------------------
step "1/7 检查 uv 与 Python"
UV=""
if ! find_uv; then
    if [ "$NO_UV_INSTALL" = "1" ]; then
        die "未找到 uv（--no-uv-install 禁止自动安装）。请先安装 uv：brew install uv 或 https://docs.astral.sh/uv/ ，或设置 UV_BIN=/path/to/uv。"
    fi
    if ! command -v curl >/dev/null 2>&1; then
        die "未找到 uv 且系统缺少 curl。请先安装 uv（brew install uv 或 https://docs.astral.sh/uv/）后重试。"
    fi
    info "未找到 uv，使用官方脚本安装（curl -LsSf https://astral.sh/uv/install.sh | sh）..."
    if ! curl -LsSf https://astral.sh/uv/install.sh | sh; then
        die "uv 自动安装失败。可改用 brew install uv，或手动安装 uv 后重试；网络问题请先设置 https_proxy。"
    fi
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    if ! find_uv; then
        die "uv 安装后仍未找到。请重新打开终端后再运行本脚本，或设置 UV_BIN=/path/to/uv。"
    fi
fi
UV_VER="$("$UV" --version 2>/dev/null || echo "$UV")"
ok "uv: $UV_VER"
info "Python: ${PY_SPEC}（若本机没有，uv 会自动下载 CPython 3.12）"

# ---------------------------------------------------------------------------
# 2/7 ffmpeg
# ---------------------------------------------------------------------------
step "2/7 检查 ffmpeg"
FFMPEG_BIN="$(detect_ffmpeg)"
FFMPEG_STATE=""
if [ -n "$FFMPEG_BIN" ] && [ -x "$FFMPEG_BIN" ]; then
    ok "ffmpeg: $FFMPEG_BIN"
    FFMPEG_STATE="就绪: $FFMPEG_BIN"
else
    FFMPEG_BIN=""
    warn "未找到 ffmpeg：导入/裁剪/导出 mp3、RVC 预处理等会用到它。"
    info "macOS 安装：brew install ffmpeg（Homebrew: https://brew.sh）"
    info "或从 https://evermeet.cx/ffmpeg/ 下载后放入 PATH；本脚本不会自动安装 ffmpeg。"
    info "装好后重新运行本脚本，可把 ffmpeg 路径写入 workspace/settings.json。"
    FFMPEG_STATE="未找到（需手动安装，见 docs/INSTALL.md）"
fi

# ---------------------------------------------------------------------------
# 3/7 主程序环境 app-venv（Electron 后端 Python 环境）
# ---------------------------------------------------------------------------
step "3/7 主程序环境（${APP_VENV}）"
install_app() {
    if [ ! -x "$APP_PY" ]; then
        if [ -e "$APP_VENV" ]; then
            warn "检测到不完整的 ${APP_VENV}，将重建"
            "$UV" venv --clear "$APP_VENV" --python "$PY_SPEC" || \
                die "创建 ${APP_VENV} 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
        else
            "$UV" venv "$APP_VENV" --python "$PY_SPEC" || \
                die "创建 ${APP_VENV} 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
        fi
    fi
    info "安装 requirements.txt（ncmdump / sherpa-onnx / numpy / soundfile / requests / psutil；Electron 后端依赖）..."
    "$UV" pip install --python "$APP_PY" -r "$ROOT/requirements.txt" || \
        die "安装 requirements.txt 失败。检查网络/代理或 PyPI 镜像后重试（脚本可重复运行）。"
    app_healthy || \
        die "主程序环境自检失败（import ncmdump/sherpa_onnx/numpy/soundfile/requests/psutil 不通过）。可重新运行本脚本，或检查上面的安装输出。"
}

APP_STATE=""
if [ "$SKIP_APP" = "1" ]; then
    warn "已跳过主程序环境（--skip-app）"
    if app_healthy; then APP_STATE="跳过（已有可用环境）"; else APP_STATE="已跳过（当前没有可用的 app-venv）"; fi
elif [ "$FORCE_UPDATE" = "0" ] && app_healthy; then
    ok "${APP_VENV} 已就绪，跳过（加 --update 可强制同步依赖）"
    APP_STATE="就绪（复用已有）"
else
    info "创建/更新 ${APP_VENV} ..."
    install_app
    ok "${APP_VENV} 就绪：$APP_PY"
    APP_STATE="就绪"
fi

# ---------------------------------------------------------------------------
# 4/7 UVR 环境 uvr-venv
# ---------------------------------------------------------------------------
step "4/7 UVR 人声分离环境（${UVR_VENV}）"
install_uvr() {
    if [ ! -x "$UVR_PY" ]; then
        if [ -e "$UVR_VENV" ]; then
            warn "检测到不完整的 ${UVR_VENV}，将重建"
            "$UV" venv --clear "$UVR_VENV" --python "$PY_SPEC" || \
                die "创建 ${UVR_VENV} 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
        else
            "$UV" venv "$UVR_VENV" --python "$PY_SPEC" || \
                die "创建 ${UVR_VENV} 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
        fi
    fi
    info "安装 requirements-uvr.txt（audio-separator[cpu]，会下载 torch/onnxruntime；首次约 1–2 GB，请耐心等待）..."
    "$UV" pip install --python "$UVR_PY" -r "$ROOT/requirements-uvr.txt" || \
        die "安装 UVR 依赖失败。检查网络/代理或 PyPI 镜像后重试（脚本可重复运行）。"
    [ -x "$UVR_BIN" ] || \
        die "未生成 audio-separator 入口脚本（期望 ${UVR_BIN}）。可尝试 --update 重新安装，或检查 requirements-uvr.txt 的 [cpu] extra。"
    uvr_healthy || die "UVR 环境自检失败（import audio_separator 不通过）。请查看上方安装输出。"
}

UVR_STATE=""
if [ "$SKIP_UVR" = "1" ]; then
    warn "已跳过 UVR 环境（--skip-uvr）"
    if uvr_healthy; then UVR_STATE="跳过（已有可用环境）"; else UVR_STATE="已跳过（当前没有可用的 uvr-venv）"; fi
elif [ "$FORCE_UPDATE" = "0" ] && uvr_healthy; then
    ok "${UVR_VENV} 已就绪，跳过（加 --update 可强制同步依赖）"
    UVR_STATE="就绪（复用已有）"
else
    info "创建/更新 ${UVR_VENV} ..."
    install_uvr
    ok "${UVR_VENV} 就绪：$UVR_PY"
    UVR_STATE="就绪"
fi

# ---------------------------------------------------------------------------
# 5/7 RVC 引擎 Applio
# ---------------------------------------------------------------------------
step "5/7 RVC 引擎（${RVC_DIR}）"
install_applio_deps() {
    info "安装 Applio requirements-engine.txt（只装引擎依赖，不装 Gradio 界面；首次约 2–4 GB）..."
    "$UV" pip install --python "$RVC_PY" -r "$RVC_DIR/requirements-engine.txt" || \
        die "安装 Applio requirements-engine.txt 失败。检查网络/代理或 PyPI 镜像后重试（脚本可重复运行）。"
    applio_healthy || \
        die "Applio 环境自检失败（import / core.py --help 不通过）。请查看上方安装输出；可加 --update 重试。"
}

APPLIO_STATE=""
if [ "$SKIP_APPLIO" = "1" ]; then
    warn "已跳过 Applio（--skip-applio）"
    if applio_healthy; then APPLIO_STATE="跳过（已有可用环境）"; else APPLIO_STATE="已跳过（当前没有可用的 Applio 环境）"; fi
else
    if [ ! -f "$RVC_DIR/core.py" ]; then
        if [ -e "$RVC_DIR" ]; then
            die "$RVC_DIR 已存在但不是有效的 Applio 仓库（找不到 core.py）。请先删除该目录后重试，或手动克隆 Applio 到该位置。"
        fi
        command -v git >/dev/null 2>&1 || \
            die "缺少 git。请先运行 xcode-select --install 安装 Xcode Command Line Tools，再重新运行本脚本。"
        info "克隆 Applio 到 ${RVC_DIR}（--depth 1）..."
        GIT_TERMINAL_PROMPT=0 git clone --depth 1 "$APPLIO_REPO" "$RVC_DIR" || \
            die "克隆 Applio 失败。可先 export https_proxy=http://127.0.0.1:7897（按实际代理端口）后重试；或手动执行：git clone $APPLIO_REPO \"$RVC_DIR\""
        ok "Applio 克隆完成"
    else
        ok "${RVC_DIR} 已存在（$(git -C "$RVC_DIR" rev-parse --short HEAD 2>/dev/null || echo '非 git 目录')）"
        if [ "$UPDATE_APPLIO" = "1" ] && [ -d "$RVC_DIR/.git" ]; then
            info "更新 Applio（git pull --ff-only）..."
            if git -C "$RVC_DIR" pull --ff-only; then
                ok "Applio 已更新"
            else
                warn "git pull 失败（可能有本地修改或网络问题），继续使用当前版本"
            fi
        fi
    fi
    [ -f "$RVC_DIR/requirements-engine.txt" ] || \
        die "找不到 $RVC_DIR/requirements-engine.txt，Applio 仓库结构异常；请删除 ${RVC_DIR} 后重试。"

    if [ "$FORCE_UPDATE" = "0" ] && [ "$UPDATE_APPLIO" = "0" ] && applio_healthy; then
        ok "${RVC_DIR}/.venv 已就绪，跳过依赖安装（加 --update 可强制同步）"
        APPLIO_STATE="就绪（复用已有）"
    else
        if [ ! -x "$RVC_PY" ]; then
            if [ -e "$RVC_DIR/.venv" ]; then
                warn "检测到不完整的 ${RVC_DIR}/.venv，将重建"
                "$UV" venv --clear "$RVC_DIR/.venv" --python "$PY_SPEC" || \
                    die "创建 ${RVC_DIR}/.venv 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
            else
                "$UV" venv "$RVC_DIR/.venv" --python "$PY_SPEC" || \
                    die "创建 ${RVC_DIR}/.venv 失败。检查网络/代理，或指定已有 Python 3.12：MUSIC_COVER_PYTHON_VERSION=/path/to/python3.12"
            fi
        fi
        install_applio_deps
        ok "${RVC_DIR}/.venv 就绪：$RVC_PY"
        APPLIO_STATE="就绪"
    fi
fi

# ---------------------------------------------------------------------------
# 6/7 settings.json
# ---------------------------------------------------------------------------
step "6/7 写入 workspace/settings.json"
HELPER_PY="$(pick_helper_python || true)"
SETTINGS_STATE=""
if [ -z "$HELPER_PY" ]; then
    warn "找不到可用 Python 来写入 settings.json；应用首次启动时会自动探测引擎路径。"
    SETTINGS_STATE="未写入（缺少 Python）"
else
    SETTINGS_ARGS=(--uvr-models-dir "$WORKSPACE/models/uvr" --rvc-models-dir "$WORKSPACE/models/rvc")
    if [ -x "$UVR_PY" ]; then SETTINGS_ARGS+=(--uvr-python "$UVR_PY"); fi
    if [ -f "$RVC_DIR/core.py" ]; then SETTINGS_ARGS+=(--rvc-dir "$RVC_DIR"); fi
    if [ -x "$RVC_PY" ]; then SETTINGS_ARGS+=(--rvc-python "$RVC_PY"); fi
    if [ -n "$FFMPEG_BIN" ] && [ -x "$FFMPEG_BIN" ]; then SETTINGS_ARGS+=(--ffmpeg "$FFMPEG_BIN"); fi
    "$HELPER_PY" "$ROOT/scripts/configure_settings.py" "${SETTINGS_ARGS[@]}" || die "写入 workspace/settings.json 失败"
    SETTINGS_STATE="$WORKSPACE/settings.json"
fi

# ---------------------------------------------------------------------------
# 7/7 模型
# ---------------------------------------------------------------------------
step "7/7 模型文件"
MODELS_STATE=""
if [ "$WITH_MODELS" = "1" ]; then
    # issue #1（v0.2.3）：模型下载是「尽力而为」——失败只警告并继续，运行环境安装仍成功（退出码 0），
    # 缺失模型可在应用「设置 → 缺失依赖」一键重试（无需重装运行环境）。
    if [ -z "$HELPER_PY" ]; then
        warn "无法下载模型：找不到可用的 Python 解释器；运行环境安装继续。可稍后在应用「设置 → 缺失依赖」一键重试。"
        MODELS_STATE="未全部完成（可在应用「设置 → 缺失依赖」一键重试）"
    else
        info "运行 scripts/download_models.py 下载缺失模型（UVR / RVC 预训练 / 多人声，合计约 1.5 GB）..."
        info "如网络慢或失败：设置代理后重试，或稍后在应用「设置 → 缺失依赖」一键重试（下载失败不会中止安装）。"
        if "$HELPER_PY" "$ROOT/scripts/download_models.py"; then
            MODELS_STATE="下载完成（缺失项已安装）"
        else
            warn "模型下载未全部成功（运行环境已就绪，安装继续）。可稍后在应用「设置 → 缺失依赖」一键重试，或设置代理后运行：\"$HELPER_PY\" scripts/download_models.py"
            MODELS_STATE="未全部完成（可在应用「设置 → 缺失依赖」一键重试）"
        fi
    fi
else
    info "安装脚本默认不下载模型（UVR / RVC 预训练 / 多人声模型合计约 1.5 GB）。"
    info "主路径：启动应用 → 「设置」页 → 「一键下载缺失依赖」。"
    info "命令行方式：\"${HELPER_PY:-python3}\" scripts/download_models.py （或重新运行本脚本加 --with-models）。"
    MODELS_STATE="待下载（应用「设置」页一键下载，或 setup --with-models）"
fi

# ---------------------------------------------------------------------------
# 完成汇总
# ---------------------------------------------------------------------------
printf '\n%s================ 安装完成 ================%s\n' "$C_GREEN" "$C_RESET"
printf '  引擎目录   : %s\n' "$ENGINES_DIR"
printf '  主程序环境 : %s\n' "$APP_STATE"
printf '  UVR 环境   : %s\n' "$UVR_STATE"
printf '  RVC 引擎   : %s\n' "$APPLIO_STATE"
printf '  ffmpeg     : %s\n' "$FFMPEG_STATE"
printf '  settings   : %s\n' "$SETTINGS_STATE"
printf '  模型       : %s\n' "$MODELS_STATE"
printf '\n下一步:\n'
printf '  1) 启动应用：双击 scripts/start_macos.command（Electron 外壳；需先 npm install 并 npm run build:web）\n'
printf '     （终端也可：bash scripts/start_macos.command；首次可能需 chmod +x scripts/start_macos.command scripts/setup_macos.sh）\n'
printf '  2) 若提示缺少模型/依赖：到「设置」页点击「一键下载缺失依赖」重试（下载失败不影响运行环境）；模型就绪后即可导入歌曲开始使用。\n'
printf '  3) 详细说明与常见问题：docs/INSTALL.md\n'
if [ "$SKIP_UVR" = "1" ] || [ "$SKIP_APPLIO" = "1" ]; then
    printf '\n%s提示：本次跳过了部分引擎。若对应环境实际未安装，分离 / RVC 功能将不可用；\n' "$C_YELLOW"
    printf '      请去掉 --skip-uvr / --skip-applio / --skip-engines 后重新运行本脚本。%s\n' "$C_RESET"
fi
if [ -z "$FFMPEG_BIN" ]; then
    printf '\n%s提示：ffmpeg 尚未安装，部分功能会报错；请执行 brew install ffmpeg 后重新运行本脚本。%s\n' "$C_YELLOW" "$C_RESET"
fi
printf '\n'
