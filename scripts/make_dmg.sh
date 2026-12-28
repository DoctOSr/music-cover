#!/usr/bin/env bash
# MusicCover Studio · 生成 macOS DMG 安装镜像（hdiutil；无需联网/无需 dmgbuild）
#
# 背景：electron-builder 的 DMG 目标会额外从 GitHub 下载 dmgbuild bundle；在受限网络/无 GUI 会话下
# 可能长时间卡住（本机实测卡在下载 dmgbuild）。因此 dist:mac 采用：
#   1) electron-builder 打包 .app + zip（`--mac zip --arm64`）；
#   2) 本脚本用 macOS 自带 hdiutil 把 release/mac-arm64/MusicCover Studio.app 打成标准拖拽 DMG
#      （含 /Applications 快捷方式），结果与 electron-builder DMG 等效：拖入「应用程序」即可。
# electron-builder 的 dmg 配置仍保留（可用 npm run dist:mac:eb-dmg 走原生 DMG 路径；CI 默认走本脚本）。
#
# 用法:
#   bash scripts/make_dmg.sh [--arch arm64|x64] [--all]
#   npm run make:dmg
#
# 输入：release/mac-arm64/MusicCover Studio.app（arm64）或 release/mac/MusicCover Studio.app（x64）
# 输出：release/MusicCover Studio-<version>-<arch>.dmg

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ARCH="arm64"
ALL=0
while [ $# -gt 0 ]; do
    case "$1" in
        --arch)
            shift
            [ $# -gt 0 ] || { echo "[dmg] --arch 需要 arm64 或 x64" >&2; exit 2; }
            ARCH="$1"
            ;;
        --arch=*) ARCH="${1#*=}" ;;
        --all) ALL=1 ;;
        -h|--help)
            sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            echo "[dmg] 未知参数: $1" >&2
            exit 2
            ;;
    esac
    shift
done

if [ "$(uname -s)" != "Darwin" ]; then
    echo "[dmg] 仅支持在 macOS 上生成 DMG（当前系统: $(uname -s)）；Windows 请用 nsis/zip。" >&2
    exit 2
fi
if ! command -v hdiutil >/dev/null 2>&1; then
    echo "[dmg] 找不到 hdiutil（macOS 系统自带）；无法生成 DMG。" >&2
    exit 2
fi

VERSION="$(sed -n 's/^[[:space:]]*"version":[[:space:]]*"\([0-9][0-9A-Za-z.+-]*\)".*/\1/p' package.json | head -1)"
if [ -z "$VERSION" ]; then
    echo "[dmg] 无法从 package.json 读取 version" >&2
    exit 1
fi

app_path_for() {
    case "$1" in
        arm64) printf '%s\n' "$ROOT/release/mac-arm64/MusicCover Studio.app" ;;
        x64)   printf '%s\n' "$ROOT/release/mac/MusicCover Studio.app" ;;
        *)     return 1 ;;
    esac
}

make_one() {
    local arch="$1"
    local app out stage
    app="$(app_path_for "$arch")" || { echo "[dmg] 不支持的架构: $arch" >&2; return 1; }
    if [ ! -d "$app" ]; then
        echo "[dmg] 找不到已打包的 App：$app" >&2
        echo "      请先运行：npm run dist:mac:zip（arm64）或 node scripts/run_electron_builder.mjs --mac zip --$arch --publish never" >&2
        return 1
    fi
    out="$ROOT/release/MusicCover Studio-${VERSION}-${arch}.dmg"
    stage="$(mktemp -d "${TMPDIR:-/tmp}/mc-dmg-stage.XXXXXX")"
    mkdir -p "$stage"
    # ditto 保留 app bundle 的符号链接、权限与扩展属性
    ditto "$app" "$stage/MusicCover Studio.app"
    ln -s /Applications "$stage/Applications"
    rm -f "$out"
    echo "[dmg] 生成 ${out}（约 265MB app → 压缩镜像，需几十秒）..."
    hdiutil create \
        -volname "MusicCover Studio" \
        -srcfolder "$stage" \
        -ov -format UDZO -fs HFS+ \
        "$out" >/dev/null
    rm -rf "$stage"
    echo "[dmg] 校验镜像..."
    hdiutil verify "$out" >/dev/null
    echo "[dmg] 完成：$(ls -lh "$out" | awk '{print $5}')  $out"
    shasum -a 256 "$out" | awk '{print "[dmg] sha256: " $1}'
}

if [ "$ALL" = "1" ]; then
    make_one arm64
    if [ -d "$(app_path_for x64)" ]; then
        make_one x64
    else
        echo "[dmg] 未找到 x64 App（release/mac/MusicCover Studio.app），跳过 x64 DMG"
    fi
else
    make_one "$ARCH"
fi
