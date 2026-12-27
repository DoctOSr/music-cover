#!/usr/bin/env bash
# MusicCover Studio · macOS 启动器（v0.2 Electron 外壳；Finder 双击即可）
#
# 启动顺序：
#   1) 仓库内 Electron（node_modules/electron/dist/Electron.app/...）→ 开发/源码运行
#   2) release/ 下已打包的 MusicCover Studio.app → 已执行过 npm run dist:mac(:dir) 时可直接启动
#   3) 都找不到 → 打印安装/构建指引（Node 20+ 与 bun 仅源码运行/构建需要；发布版 dmg 用户直接拖入「应用程序」）
#
# 需要先构建前端：web/dist/index.html（缺失时若 web 依赖已装且系统有 bun，会尝试自动构建）。
# 支持把参数透传给 Electron，如：--debug（自动映射为 --mc-debug；Electron 拒绝 --debug）、--test-js <file>、--headless、--print-runtime、--app-version。
# 详见 docs/INSTALL.md 与 docs/ELECTRON.md。

set -u

# 某些终端/Node 环境会设置 ELECTRON_RUN_AS_NODE=1，导致 Electron 以 Node 模式运行；启动前清除。
unset ELECTRON_RUN_AS_NODE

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

find_electron_bin() {
    local cand rel
    # 1) 仓库内 electron（npm install 后；优先直接二进制，不依赖系统 node）
    if [ -n "${MUSIC_COVER_ELECTRON_BIN:-}" ] && [ -x "${MUSIC_COVER_ELECTRON_BIN}" ]; then
        printf '%s\n' "${MUSIC_COVER_ELECTRON_BIN}"
        return 0
    fi
    if [ -f "$ROOT/node_modules/electron/path.txt" ]; then
        rel="$(cat "$ROOT/node_modules/electron/path.txt" 2>/dev/null || true)"
        cand="$ROOT/node_modules/electron/dist/$rel"
        if [ -n "$rel" ] && [ -x "$cand" ]; then
            printf '%s\n' "$cand"
            return 0
        fi
    fi
    cand="$ROOT/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
    if [ -x "$cand" ]; then
        printf '%s\n' "$cand"
        return 0
    fi
    # 2) 已打包 app（npm run dist:mac / dist:mac:dir 产物）
    local app_bin
    for app_bin in "$ROOT"/release/mac*/MusicCover\ Studio.app/Contents/MacOS/MusicCover\ Studio; do
        if [ -x "$app_bin" ]; then
            printf '%s\n' "$app_bin"
            return 0
        fi
    done
    return 1
}

print_install_help() {
    cat >&2 <<'HELP'
需要先准备 Electron 运行环境与前端产物（仅源码运行/自行构建时需要；发布版 dmg 用户无需这些）：

  # 1) 安装根依赖（Electron 等；需要 Node.js 20+）
  npm install
  # 2) 安装并构建前端（需要 bun；也可用已安装的依赖）
  cd web && bun install --frozen-lockfile && bun run build && cd ..
  # 或：npm run build:web
  # 3) 启动
  npm run electron:dev
  # 或者直接双击本脚本；也可打包：npm run dist:mac（产物在 release/）

如果只是想使用应用（不开发）：下载 release/ 里的 dmg，把 MusicCover Studio 拖进「应用程序」后双击即可。
首次启动若提示缺少运行环境，在应用「设置 → 运行环境」点「安装/修复运行环境」。
HELP
}

ELECTRON_BIN="$(find_electron_bin || true)"

if [ -z "$ELECTRON_BIN" ]; then
    printf '\n[启动失败] 未找到 Electron（node_modules/electron 或 release/ 下的已打包 App 均不存在）。\n' >&2
    print_install_help
    pause_on_error
    exit 2
fi

# 开发/仓库内 Electron 需要 web/dist；已打包 app 自带 dist，不需要检查仓库 dist
case "$ELECTRON_BIN" in
    "$ROOT"/release/*)
        ;;
    *)
        if [ ! -f "$ROOT/web/dist/index.html" ]; then
            if [ -d "$ROOT/web/node_modules" ] && command -v bun >/dev/null 2>&1; then
                printf '未找到前端构建产物，正在自动构建（cd web && bun run build）...\n'
                if ! ( cd "$ROOT/web" && bun run build ); then
                    die "前端构建失败。请手动执行：cd web && bun install --frozen-lockfile && bun run build"
                fi
            else
                die "找不到前端构建产物：$ROOT/web/dist/index.html。请执行：cd web && bun install --frozen-lockfile && bun run build（或 npm run build:web）"
            fi
            if [ ! -f "$ROOT/web/dist/index.html" ]; then
                die "前端构建后仍找不到 $ROOT/web/dist/index.html，请检查 web/ 构建输出。"
            fi
        fi
        ;;
esac

export PYTHONUTF8=1
export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"

printf 'MusicCover Studio（Electron）\n'
printf '  仓库根目录: %s\n' "$ROOT"
printf '  启动程序  : %s\n' "$ELECTRON_BIN"
printf '  启动中（关闭应用窗口即退出）...\n\n'

# Electron/Node 会拒绝 `--debug`（DEP0062）；统一映射为应用层开关 `--mc-debug`
PASS_ARGS=()
for _a in "$@"; do
    if [ "$_a" = "--debug" ]; then _a="--mc-debug"; fi
    PASS_ARGS+=("$_a")
done
if [ "${#PASS_ARGS[@]}" -gt 0 ]; then set -- "${PASS_ARGS[@]}"; else set --; fi

case "$ELECTRON_BIN" in
    "$ROOT"/release/*)
        "$ELECTRON_BIN" "$@"
        ;;
    *)
        "$ELECTRON_BIN" "$ROOT" "$@"
        ;;
esac
RC=$?

if [ "$RC" -ne 0 ]; then
    printf '\n[启动失败] 应用退出码 %s，请查看上方错误信息。\n' "$RC" >&2
    if [ "$RC" -eq 3 ]; then
        printf '  （退出码 3：前端构建产物缺失；请执行 npm run build:web）\n' >&2
    fi
    pause_on_error
fi
exit "$RC"
