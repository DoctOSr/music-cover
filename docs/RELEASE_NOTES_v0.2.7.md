# MusicCover Studio v0.2.7 更新日志（2026-12-30）

> ✅ **已发布 v0.2.7（2026-12-30）**：GitHub Release → **https://github.com/Naiteiy/music-cover/releases/tag/v0.2.7**；tag `v0.2.7` → `1bfbe2f`（annotated tag object `ce0559d2…`；父 `206f99e`，已 rebase 保留用户 README `xattr` 编辑）；CI run **52758659433**（https://github.com/Naiteiy/music-cover/actions/runs/52758659433；Windows 3m56s + macOS 7m08s + Publish 1m24s，全绿；含新步骤「Verify ad-hoc code signing and DMG first-launch helpers (v0.2.7)」通过）；Release 状态：**Latest / 非 draft / 非 prerelease**，发布时间 **2026-12-30T13:30:05Z（本地 2026-12-30 21:30:05 +08:00）**；**6 个 CI 附件**（macOS arm64/x64 dmg+zip、Windows x64 setup.exe+win.zip；bytes/SHA-256 见下）。
>
> **关联 GitHub issue #1**：v0.2.3 修复（安装/修复运行环境含模型 + 下载鲁棒性/国内镜像）在 v0.2.7 继续保留；本次发布说明/提交写 **`Refs #1`（不自动关闭 issue）**，issue 保持 **open**（comments 2），待反馈者验证后由维护者关闭（**不写 Fixes/Closes**）。
>
> **版本关系**：**v0.2.6 为上一已发布版本**（2026-12-30；tag `v0.2.6`→`e72fb89`；CI run 52712337146；Release v0.2.6 6 附件保留为历史）；v0.2.7 在其上修复 macOS 首次打开「已损坏」问题并新增首次打开帮助与运行时签名保护，继续包含 v0.2.6/v0.2.5/v0.2.4/v0.2.3 的全部功能与修复；v0.2.4 本地候选未单独发布、已作废/历史。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.7 专注修复用户反馈的 macOS 首次打开问题：下载 v0.2.6 后系统提示「**已损坏，无法移到废纸篓**」（根因：外层 `.app` 仅 linker-signed、未做完整深度签名；浏览器下载附加 quarantine 后 Gatekeeper 误判）。本版做 **ad-hoc 深度签名 + 首次打开帮助**：构建时对 `.app` 做完整 ad-hoc 深签（有效本地签名 + sealed resources），DMG 内新增 **`Open MusicCover Studio.command`** 一键脚本与 **`FIRST LAUNCH.txt`** 首次打开说明，并在运行时禁止 Python 向签名包内写 `__pycache__`（保持签名长期有效）；用户可通过 **系统设置 → 隐私与安全性 → 「仍要打开」** 或运行 helper 脚本允许一次即可（**用户侧已确认收到「仍要打开」并手动允许成功**）。同时保留 v0.2.6 全部功能（应用界面英文选项 i18n、混音台左列 192/197、音量 ±24/0 dB 居中、专辑封面、10 段 EQ、Issue #1 安装含模型等）。

## 下载与校验（GitHub Release v0.2.7 的 6 个 CI 附件）

> 由 GitHub Actions 在 tag `v0.2.7` 上构建并发布：[运行记录 52758659433](https://github.com/Naiteiy/music-cover/actions/runs/52758659433)（Windows 13:21:17–13:25:13Z / 3m56s；macOS 13:21:21–13:28:29Z / 7m08s；Publish 13:28:43–13:30:07Z / 1m24s；含新签名/DMG/helper 校验步骤通过）；tag `v0.2.7` → `1bfbe2f`（annotated `ce0559d2…`）；Release 发布时间 2026-12-30T13:30:05Z（本地 21:30:05）。GitHub 附件名以点代空格（本地构建产物为 `MusicCover Studio-…`）。

| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.7-arm64.dmg` | 131,963,222 | `28bfc763833781f4c62c6fd516e4ce2b3cce294895172f8d9f6bf9882a3b0d59` |
| `MusicCover.Studio-0.2.7-arm64.zip` | 117,936,312 | `c706c5ec8807a222cae452c3e7e737f012b2b2f22f1be76f392348c4d3a700c4` |
| `MusicCover.Studio-0.2.7-x64.dmg` | 139,279,094 | `d1cfc72aacba68bec7cd85568d6180872c54e61c9f12df07f53d0adfcc51581f` |
| `MusicCover.Studio-0.2.7-x64.zip` | 123,861,625 | `2e67c98932fb4603dd8beea0745a0a0bfd615536308f9e3b59c9965074a7601a` |
| `MusicCover.Studio-0.2.7-x64-setup.exe` | 121,998,608 | `46f53e728956c16b560c80ba866b25e0d8d8722eebf142212292d137f10f11ca` |
| `MusicCover.Studio-0.2.7-x64-win.zip` | 154,081,886 | `a04a68c46e0c23c38cc645a3d9b5f999db6978b5870ab8e264c2772c7e7e8328` |

> 校验示例（macOS）：`shasum -a 256 ~/Downloads/MusicCover.Studio-0.2.7-arm64.dmg`；Windows PowerShell：`Get-FileHash .\MusicCover.Studio-0.2.7-x64-setup.exe -Algorithm SHA256`。以上 6 项来自 GitHub Release v0.2.7 附件元数据（digest），已与下载校验核对。
> **x64 macOS 与 Windows 产物由 CI 构建、未实机运行验证**；CI 附件与本地验证包 app 内容一致（dist `index-ECzM9i-T.js` / `style-CDyPcF70.css` / index `501b98ff…`、icon `876f3488…`、Info.plist 0.2.7、`__pycache__`=0），容器哈希因打包时间戳不同。**发布前本地验证包**（dmg `130,797,754 B`/`ad4562f0…`、x64.dmg `139,377,042 B`/`3430d9d2…`、arm64.zip `116,707,965 B`/`2b64d315…`、x64.zip `123,857,148 B`/`4d941ec5…`；2026-12-30 21:06–21:10 第三轮最终构建）已移出 `release/` 至 `/tmp/mc-obsolete-release-v027/` 作废，仅历史；**下载与校验以本页 CI 6 附件为准**。

### CI arm64 dmg 冒烟（发布后本机验证）

本机对 CI Release 的 `MusicCover.Studio-0.2.7-arm64.dmg`（**131,963,222 B**；sha256 `28bfc763833781f4c62c6fd516e4ce2b3cce294895172f8d9f6bf9882a3b0d59`，与 GitHub Release digest 一致）做了发布后冒烟：下载→校验→DMG 只读挂载→根目录含 `MusicCover Studio.app`、`Applications -> /Applications`、`Open MusicCover Studio.command`（`-rwxr-xr-x`，6,775 B，sha256 `8442a67f…`）、`FIRST LAUNCH.txt`（`-rw-r--r--`，3,738 B）→**DMG 内 app `codesign --verify --deep --strict` 通过**（`Identifier=com.naiteiy.musiccover`、`Signature=adhoc`、`Sealed Resources version=2 rules=13 files=50`、`__pycache__`=0；`spctl` 对 ad-hoc 未公证应用仍 `rejected`，属预期、非损坏包）→拷出 app：`--app-version`=`MusicCover Studio 0.2.7`；app 内 dist=`index-ECzM9i-T.js`（`361ac1dc…`；671,069 B）+`style-CDyPcF70.css`（`77f12dae…`；151,419 B）+index `501b98ff…`（927 B）=仓库冻结版；`icon.icns`=`build/icon.icns`（`876f3488…`）；包内 `electron/main.js`、`electron/preload.js`、`backend/covers.py`/`bridge.py`/`rpc_server.py`/`separation.py`/`config.py`/`mixer.py`/`rvc.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；运行时防 pycache 标记 `PYTHONDONTWRITEBYTECODE`/`sys.dont_write_bytecode` 均在（各 1 处）；
无 Python 首启 `tests/electron_firstrun.js` **13/13**、0 错误；**默认 zh**（`state.version=0.2.7`、`settings.language=zh`、`<html lang>=zh-CN`、`mc.uiLang`=null、`settings-language`=zh、选项 `[简体中文, English]`、`设置 · MusicCover Studio`）；**切 English**（真实设置页 select→dispatch change）→`settings.json language=en`→重启同 user-data/data-dir 保持 EN（`<html lang>=en`、`mc.uiLang=en`、`Settings · MusicCover Studio`）→**9 路由 CJK 残留=0**（首页/项目/新建/项目详情[分离+混音]/分离台/音色转换/人声训练/混音台/设置；allowlist 用户数据 庐州月/宴宁/许嵩/心安之地/test01/`简体中文`/品牌技术名）→ **1280 与 1440 均无横滚** → EN 混音（真实 5 轨，庐州月）：行高 122、左列 **192/197**、右列 **796/951**、`FX` 59×26 / `EQ` 34×26 / `Reset` 48×26、滑块 `-24/24/0.5/0`；**运行真实 Python 桥接后再次 `codesign --verify --deep --strict` 仍 PASS、app 内 `__pycache__` 仍为 0**（v0.2.7 关键修复：旧包运行后会出现 17 个 `.pyc` 并导致 verify FAIL）；**helper 升级/清隔离实测（CI DMG 内脚本 + `/tmp` 伪 app，不触碰 `/Applications`）**：旧 v0.2.6→替换为 v0.2.7、`com.apple.quarantine` 清除（none）；退出清理：运行中 rpc PID 23574 退出后 ours bundle rpc 无残留；x64/win 仅 CI 构建+digest 静态核对（未实机）；`MusicCover.Studio-0.2.7-arm64.zip`（**117,936,312 B**；sha256 `c706c5ec8807a222cae452c3e7e737f012b2b2f22f1be76f392348c4d3a700c4`，=digest）独立校验见 QA §0.3k/§0.3j（QA 独立下载 arm64 zip：verify、plist 0.2.7、dist 一致、0 pyc、clean 副本 smoke）。

## 更新日志

### 修复

- **修复「已损坏，无法移到废纸篓」**（用户反馈）：根因是无 Apple Developer ID 时外层 `.app` 仅 linker-signed、未完整签名；浏览器 quarantine 后 Gatekeeper 误判「已损坏」且只提供「移到废纸篓」。修复：新增 electron-builder `afterPack` 钩子 `scripts/after_pack_macos_sign.cjs`（`package.json` `build.afterPack`），对 `.app` 执行 **`codesign --force --deep --sign - --timestamp=none`** 并 `--verify --deep --strict` 校验，产出有效 ad-hoc 深度签名（sealed resources）；`make_dmg.sh` 打 DMG 前强制校验签名（失败中止）；CI 新增「Verify ad-hoc code signing and DMG first-launch helpers (v0.2.7)」步骤校验 arm64/x64 app 与每个 DMG 内 app 签名、helper 可执行、guide 存在。**实测**：ad-hoc 深签 app 模拟 Safari quarantine 后 `open` → 不再「已损坏」，弹「正在验证…」→ 系统设置 → 隐私与安全性 → 「已阻止“MusicCover Studio.app”以保护 Mac」+「仍要打开」→ 管理员认证后可打开；**用户侧已确认收到「仍要打开」请求并手动允许成功**。
- **修复运行时写 `__pycache__` 导致签名失效**：签名 sealed resources 包含 `Contents/Resources/app/backend/**`；真实运行时 Python 默认写入 `.pyc` 会新增密封清单外文件 → 首启后 `codesign --verify --deep --strict` 报 `a sealed resource is missing or invalid`（实测旧包运行前 valid、运行后 17 个 `.pyc` 出现并失效，可能再次触发 Gatekeeper 误判）。修复：`electron/main.js` `childEnv()` 设置 `PYTHONDONTWRITEBYTECODE='1'`、`backend/rpc_server.py` 顶部 `sys.dont_write_bytecode=True`；运行真实 Python 后 app 内 `__pycache__`=0、签名保持有效；`tests/test_macos_signing.py` 新增 `test_06b`/`test_20b` 覆盖。
- **修复「已安装旧版时 helper 误开旧版」**：`Open MusicCover Studio.command` 会比较已安装版本与 DMG 版本——源更新→提示替换（`rm -rf`+`ditto`；保留 `~/Library/Application Support/MusicCover Studio` 项目/模型数据；旧版运行中→提示先 ⌘Q、不替换；`MC_ASSUME_YES=1` 非交互）；同版本/旧源不替换；替换失败给出手动操作提示。
- **继续保留 v0.2.6/v0.2.5/v0.2.4 的修复**：应用界面英文选项（i18n，v0.2.6）；专辑封面、项目页按钮、混音台左列 4 行（v0.2.4/v0.2.5）；音量滑块 ±24 dB/0 dB 居中/中点填充/中心刻度/削波提示（v0.2.5）；Issue #1 安装含模型/国内镜像/重试续传（v0.2.3）；v0.2.3 Release Contributors 数字误识别（发布说明去数字 @ 提及；本更新日志**无数字 @ 提及**）。

### 新增

- **首次打开帮助**：DMG 根目录新增 **`Open MusicCover Studio.command`**（`chmod 755`；未安装→从当前文件夹复制到 `/Applications`；已装旧版→比较版本并提示替换；旧版运行中→提示先 ⌘Q；清除 `com.apple.quarantine`；`open -a` 启动；`unset ELECTRON_RUN_AS_NODE`；支持 `MC_APP_PATH`/`MC_SOURCE_APP`/`MC_DRY_RUN=1`/`MC_SKIP_OPEN=1`/`MC_ASSUME_YES=1`）与 **`FIRST LAUNCH.txt`**（`chmod 644`；中文+英文：安装、方式 A 系统设置 → 隐私与安全性 → 「仍要打开」、方式 B helper、方式 C `xattr -dr com.apple.quarantine` + `open -a`；「已损坏」核对 SHA-256/重新下载、**切勿点「移到废纸篓」**；v0.2.6 及更早说明；未公证与未来 Developer ID 预留）。DMG 内容：`MusicCover Studio.app`、`Applications -> /Applications`、helper、guide。
- **DMG/CI 签名校验**：`scripts/make_dmg.sh` 强制 `codesign --verify --deep --strict`；`.github/workflows/build.yml` 新增签名/DMG helper/guide 校验步骤（arm64+x64 app + 每个 DMG）。
- **未来接入 Developer ID + 公证**：配置 `CSC_LINK`/`CSC_NAME`/`CSC_IDENTITY` 后 `afterPack` 钩子自动让位 electron-builder 正式签名；`make_dmg.sh` 与 CI 校验同样适用；`MC_ADHOC_SIGN=0` 可跳过（仅实验；DMG 步骤会拒绝未通过校验的 app）；后续可再补 notarize + staple（本版未做）。

### 改进

- **helper 升级体验**：已装旧版（如 v0.2.6）双击 helper 时提示替换为当前 DMG 版本（保留 Application Support 数据）；旧版运行中不替换并提示先退出；同版本/旧源不替换；`MC_DRY_RUN=1` 仅打印计划。
- **签名/首次打开文档**：`docs/INSTALL.md` 新增 §7.9 与 FAQ Q31（「已损坏」处理：升级 v0.2.7 / 系统设置「仍要打开」/ helper / `xattr`；切勿移到废纸篓）；`docs/ELECTRON.md` 新增 §5.7（ad-hoc 深签、helper/guide、运行时签名保持、未来 Developer ID）；`FIRST LAUNCH.txt` 随 DMG 分发。
- **继续保留 v0.2.6 改进**：英文界面 9 路由 CJK=0、1280/1440 无横滚、混音台 192/197、英文导出有效、中英来回切换；v0.2.5 改进（混音台左列/波形/滑块/封面/按钮/10 段 EQ 等）。
- **测试**：`tests/test_macos_signing.py` 扩至 **18 tests**（静态配置、helper 行为/隔离/替换、构建产物签名/版本/zip/DMG/无 pycache）；本机 18/18 OK（11.785s；QA 独立 18/18 OK 7.708s）；`test_packaging` 13/13 OK（QA 独占 56.414s；**不可并发运行**）；静态 12/12、language 5/5、assets 5/5；clean zip 副本 smoke：zh 7/7→切 EN→重启保持 EN→EN 1440/1280 16/16（12 路由 + Job center 0 CJK、无横滚）→运行后 0 pyc、verify rc=0、0 rpc 残留。

### 兼容与升级

- 从 **v0.2.6（已发布）** 升级：下载 v0.2.7 的 DMG/zip，替换「应用程序」中的旧 app 即可（或双击 DMG 内 helper 按提示替换）；`userData`（项目/模型/设置/训练集/运行环境，位于 `~/Library/Application Support/MusicCover Studio`）默认保留沿用；无需重新安装运行环境或模型。
- **v0.2.6 用户若已遇到「已损坏」**：可直接升级 v0.2.7；如仍需使用 v0.2.6，可先执行 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` 再打开（v0.2.7 起正常不再出现）。
- 数据格式/打包配置/安装脚本（`setup_macos.sh`/`setup_windows.ps1`）与 v0.2.6 相同；版本为 `0.2.7`（root/web/lock/config/store/fallbacks/App key/test_v021_assets；UI 仅版本串变化）；**Windows 构建无行为变化**（无签名/helper 相关改动）；v0.2.6 为上一已发布版本（tag/Release 6 附件保留为历史）；v0.2.4 本地候选作废/历史；v0.2.3 历史保留。

### 安装与首次配置

- **安装**：打开 v0.2.7 DMG → 把 `MusicCover Studio` 拖入「Applications（应用程序）」（若提示已存在旧版，选「替换」）→ 推出 DMG。
- **首次打开（三选一）**：A. 双击应用 → 若被拦截，打开 **系统设置 → 隐私与安全性** → 找到 MusicCover Studio → 点 **「仍要打开」** → 输入密码/确认；B. 双击 DMG 内 **`Open MusicCover Studio.command`**（未安装→复制；已装旧版→提示替换、保留数据；旧版运行中→提示先 ⌘Q；清 quarantine；打开）；C. 终端 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` 后 `open -a "/Applications/MusicCover Studio.app"`。详见 DMG 内 `FIRST LAUNCH.txt` 与 [docs/INSTALL.md](INSTALL.md)。
- **切勿点「移到废纸篓」**：若仍出现「已损坏」，先核对 Release 页 SHA-256 并重新下载（多为下载不完整）。
- 首次启动后按应用内引导安装运行环境与模型（约 1.5 GB）；应用本地处理音频、不上传。

### 已知限制与未验证项

- **实机验证范围**：仅 **macOS arm64** 实机验证；**x64 macOS 与 Windows 为 CI 构建、未实机运行**；Windows 构建/行为无变化、实机仍未验证；Linux 未验证；安装包**未签名（无 Developer ID）/未公证**；无自动更新。
- **未公证（ad-hoc）**：首次打开仍需用户在「系统设置 → 隐私与安全性 → 仍要打开」允许一次（或 helper/`xattr`）；**用户侧已确认收到「仍要打开」请求并手动允许成功**（QA 未重复管理员认证；lead 实机触发）；`spctl` 对 ad-hoc 未公证应用仍 `rejected`（属预期，不是损坏包）；不同 macOS 版本 Gatekeeper 文案/入口略有差异；`xattr`/helper 会清除隔离标记。
- **v0.2.6 旧版**：仍未完整签名，下载后仍可能显示「已损坏」；请升级 v0.2.7（或旧版 `xattr -dr` 后使用）。
- **helper 边界**：已装旧版会提示替换（旧版运行中需先 ⌘Q；`MC_ASSUME_YES=1` 非交互；替换保留 Application Support 数据）；同版本/旧源不替换；helper 自身若被 Gatekeeper 拦截需右键 → 打开或系统设置允许一次；替换失败时按提示手动拖入。
- **测试环境限制**：`test_packaging` 不可并发运行（并发冲突仅测试环境；QA 独占 13/13）；`release/` 本地验证包已移出作废（`/tmp/mc-obsolete-release-v027/`），`release/` 为空。
- **截图 41 张（01–41）**：仅重拍 `12-setup-firstrun.png`（0.2.7 首启：**214,986 B / 21:14:29**；sha256 `83e4b23b514ff07e4bacf34ed6e240824fb60f8ecf2ac4a365ead198e82ce270`；1440×920）；其余 40 张沿用（含 v0.2.6 新增 36–41 英文界面等）；总 41；`11` 含语言卡（391,125 B/16:16）、`13`/`21` 等沿用 v0.2.6 终值；`31` 为 v0.2.5 旧图、`v023c` 未重跑（见 QA §0.3h/§0.3j）。
- 界面/功能边界与 v0.2.6 相同（i18n 仅 zh/en；原始日志/用户数据不译；±24 dB 削波提示；封面仅内嵌；历史项目不自动补封面）。
- **验证与测试证据（v0.2.7）**：QA v0.2.7 终稿（`docs/QA_REPORT.md` **§0.3j 361,351 B/21:17:14**（L941–L1010；§0.3h/§0.3i 保留；无占位）；`ui_electron_report.json` **987,832 B/21:17:20**：**1433 checks / 0 failed / 0 errors / 41 图 / quality 37/41**（v0.2.6 基线 1352 − 2 + 2 + v0.2.7 增量 81；`published_version=v0.2.6`、`version=0.2.7 LOCAL CANDIDATE`、`v0_2_7_local_candidate`）；`qa_timings.json` 66,457 B/21:17:14（`v0_2_7`）；**QA 独立复核**：`test_macos_signing` **18/18 OK**（7.708s）；`test_packaging` **13/13 OK**（独占 56.414s；不可并发）；`test_v026_i18n_static` 12/12（0.607s）、`language` 5/5（3.510s）、`assets` 5/5（0.060s）；arm64+x64 DMG（`hdiutil verify` VALID、挂载、app verify rc=0、`Identifier=com.naiteiy.musiccover`、`Signature=adhoc`、`Sealed Resources version=2 rules=13 files=50`、`spctl` rejected 非 damaged、helper 6,775 B sha `8442a67f…`、guide 3,738 B）+ 两 zip（verify、plist 0.2.7、dist 一致、0 pyc、0 pyc-in-zip、arm64 `--app-version`=MusicCover Studio 0.2.7、`--print-runtime --no-python` `python_found=false`）；helper quarantine 清除+verify 保持+旧版替换（test_14/15）；**clean arm64 zip 副本 smoke**：zh 7/7→切 EN reload→重启保持 EN→EN 1440 宽 16/16（12 路由 + Job center 0 CJK）→EN 1280 宽 16/16→运行后 0 pyc、verify rc=0、`spctl` rejected、0 rpc 残留；`test_packaging` 后 release app 仍 0 pyc + verify rc=0；**放行=lead 实机触发「仍要打开」+ 用户手动允许成功**（QA 未重复管理员认证）；`release/` 空、本地包 `/tmp/mc-obsolete-release-v027/`；**QA 发布验收 §0.3k 见 `docs/QA_REPORT.md`；devmgr 独立复核/REVIEW 第十三部分见 `docs/REVIEW.md`**。

### 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [English README](README.en.md) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md) · [界面英文（I18N）](I18N.md) · [后端消息英译（I18N_BACKEND）](I18N_BACKEND.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.7](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.7)（**当前已发布版本**） · [v0.2.6 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.6.md)（上一版本） · [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。

---

*发布信息：MusicCover Studio v0.2.7 于 2026-12-30 发布（tag `v0.2.7` → `1bfbe2f`；CI run 52758659433；Release 6 附件；Latest / 非 draft / 非 prerelease）；关联 issue #1（`Refs #1`，不自动关闭，待反馈后由维护者关闭）。*
