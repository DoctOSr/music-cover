#!/usr/bin/env bash
# MusicCover Studio · macOS first-launch / upgrade helper (v0.2.7)
#
# Double-click this file in Finder (it sits next to the app inside the DMG):
#   1) installs or upgrades /Applications/MusicCover Studio.app from the copy next to this script
#      (it asks before replacing an older version; never touches project/model data in
#      ~/Library/Application Support/MusicCover Studio);
#   2) removes the com.apple.quarantine flag from the installed app;
#   3) opens the app, or explains how to allow it in System Settings → Privacy & Security.
#
# Why: browser downloads get a quarantine flag; because this build is ad-hoc signed (not
# notarized by Apple), macOS blocks the first launch until the user allows it. This helper
# performs the same "xattr" step documented in README/INSTALL without typing a Terminal command,
# and makes sure an older installed copy (e.g. v0.2.6) is not what gets opened by mistake.
#
# Env overrides (for automated tests):
#   MC_APP_PATH=/path/to/MusicCover Studio.app   target app (default /Applications/...)
#   MC_SOURCE_APP=/path/to/app                   source app in the DMG / next to this script
#   MC_DRY_RUN=1                                 print planned actions, do not copy/remove/open
#   MC_SKIP_OPEN=1                               remove quarantine but do not open (tests)
#   MC_ASSUME_YES=1                              replace an older installed app without prompting
set -u

# DSH/IDE terminals may export ELECTRON_RUN_AS_NODE=1; never let it leak into the launch.
unset ELECTRON_RUN_AS_NODE || true

APP="${MC_APP_PATH:-/Applications/MusicCover Studio.app}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${MC_SOURCE_APP:-$HERE/MusicCover Studio.app}"
DRY="${MC_DRY_RUN:-0}"
SKIP_OPEN="${MC_SKIP_OPEN:-0}"
ASSUME_YES="${MC_ASSUME_YES:-0}"
PLISTBUDDY="/usr/libexec/PlistBuddy"

say() { printf '%s\n' "$*"; }
pause() {
  if [ -t 0 ] && [ -t 1 ] && [ "$DRY" != "1" ]; then
    printf '\n按回车键关闭窗口… / Press Return to close…'
    read -r _ || true
    printf '\n'
  fi
}

app_version() {
  "$PLISTBUDDY" -c 'Print :CFBundleShortVersionString' "$1/Contents/Info.plist" 2>/dev/null || true
}

# true when $1 is a strictly newer version than $2 (dot-separated numeric versions).
version_gt() {
  [ -n "$1" ] && [ -n "$2" ] && [ "$1" != "$2" ] || return 1
  [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | tail -1)" = "$1" ]
}

is_running() {
  pgrep -f "$1/Contents/MacOS/" >/dev/null 2>&1
}

# ---------------------------------------------------------------- install / upgrade
if [ ! -d "$APP" ]; then
  if [ -d "$SRC" ]; then
    say "未在「应用程序」找到 MusicCover Studio，正在从当前文件夹复制…"
    say "MusicCover Studio is not installed yet; copying it from this folder to /Applications …"
    if [ "$DRY" = "1" ]; then
      say "[dry-run] would run: ditto \"$SRC\" \"$APP\""
    elif ! /usr/bin/ditto "$SRC" "$APP" 2>/dev/null; then
      say "复制失败（可能没有写入「应用程序」的权限）。"
      say "请手动把 MusicCover Studio 拖到「应用程序」文件夹，然后再双击本脚本。"
      say "Copy failed. Please drag MusicCover Studio into Applications manually, then run this script again."
      pause
      exit 1
    fi
  else
    say "未找到 /Applications/MusicCover Studio.app。"
    say "请先把 MusicCover Studio 拖到「应用程序」文件夹（或把本脚本与应用放在同一文件夹），再运行本脚本。"
    say "MusicCover Studio.app was not found in /Applications. Drag it into Applications (or keep this script next to the app), then run again."
    pause
    exit 1
  fi
elif [ -d "$SRC" ]; then
  APP_VER="$(app_version "$APP")"
  SRC_VER="$(app_version "$SRC")"
  if version_gt "$SRC_VER" "$APP_VER"; then
    say "检测到已安装旧版 v${APP_VER:-?}，当前文件夹为 v${SRC_VER:-?}。"
    say "Found existing v${APP_VER:-?}; this folder contains v${SRC_VER:-?}."
    if is_running "$APP"; then
      say "旧版正在运行：请先退出应用（⌘Q），再重新双击本脚本以替换为新版；本次先打开现有版本。"
      say "The installed app is running. Quit it (⌘Q), then run this script again to replace it; opening the current version for now."
    else
      DO_REPLACE=1
      if [ "$DRY" != "1" ] && [ "$ASSUME_YES" != "1" ] && [ -t 0 ] && [ -t 1 ]; then
        printf '替换「应用程序」中的版本并打开新版？[Y/n] / Replace the installed app with v%s? [Y/n] ' "$SRC_VER"
        read -r ans || ans=""
        case "$ans" in
          n|N|no|No|NO) DO_REPLACE=0 ;;
        esac
      fi
      if [ "$DO_REPLACE" = "1" ]; then
        say "正在替换为 v${SRC_VER:-?}（项目/模型数据保留在 ~/Library/Application Support/MusicCover Studio）…"
        say "Replacing the installed app with v${SRC_VER:-?} (project/model data stays in Application Support) …"
        if [ "$DRY" = "1" ]; then
          say "[dry-run] would run: rm -rf \"$APP\" && ditto \"$SRC\" \"$APP\""
        else
          if rm -rf "$APP" && /usr/bin/ditto "$SRC" "$APP"; then
            say "已更新到 v${SRC_VER:-?}。 / Updated to v${SRC_VER:-?}."
          else
            say "替换失败。请先退出旧版，再手动把新版拖入「应用程序」替换，然后重新打开。"
            say "Replacement failed. Quit the old app, drag the new version into Applications manually, then open it."
            pause
            exit 1
          fi
        fi
      elif [ "$DRY" != "1" ]; then
        say "保留已安装版本 v${APP_VER:-?}，打开现有应用。 / Keeping v${APP_VER:-?}; opening the installed app."
      fi
    fi
  fi
fi

# ---------------------------------------------------------------- clear quarantine + open
say "正在清除隔离标记并启动 MusicCover Studio…"
say "Removing the quarantine flag and opening MusicCover Studio…"
if [ "$DRY" = "1" ]; then
  say "[dry-run] would run: xattr -dr com.apple.quarantine \"$APP\""
  say "[dry-run] would run: open -a \"$APP\""
  exit 0
fi

/usr/bin/xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
if [ "$SKIP_OPEN" = "1" ]; then
  say "[test] skipped open (MC_SKIP_OPEN=1)"
  exit 0
fi
if /usr/bin/open -a "$APP"; then
  say "已启动。若系统仍提示无法验证开发者：请到 系统设置 → 隐私与安全性 → 点「仍要打开」。"
  say "Opened. If macOS still blocks it: System Settings → Privacy & Security → click Open Anyway."
  sleep 1
  exit 0
fi

say "启动失败。请打开 系统设置 → 隐私与安全性，找到 MusicCover Studio 并点「仍要打开」。"
say "Failed to open. Go to System Settings → Privacy & Security and click Open Anyway for MusicCover Studio."
pause
exit 1
