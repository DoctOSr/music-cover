# MusicCover Studio v0.2.7（未发布 · 本地候选）

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。**当前最新已发布 = v0.2.6（2026-12-30）**——Release [v0.2.6](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6)（tag `v0.2.6`→`e72fb89`；CI run 52712337146；6 附件）；**v0.2.7 仅为本地候选（版本号本地 bump 为 0.2.7）**，未提交/未打 tag/未触发 CI/未创建 Release。下载/校验请仍以 [Release v0.2.6](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6) 为准；本文件是**本地候选草稿**，不构成发布说明；待用户明确要求发布后，才补 CI/Release/6 附件校验与正式发布记录。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.7 专注修复用户反馈的 macOS 首次打开问题：下载 v0.2.6 后系统提示「**已损坏，无法移到废纸篓**」（根因：外层 `.app` 仅 linker-signed、未做完整深度签名；浏览器下载附加 quarantine 后 Gatekeeper 误判）。本版做 **ad-hoc 深度签名 + 首次打开帮助**：构建时对 `.app` 做完整 ad-hoc 深签（有效本地签名 + sealed resources），DMG 内新增 **`Open MusicCover Studio.command`** 一键脚本与 **`FIRST LAUNCH.txt`** 首次打开说明，并在运行时禁止 Python 向签名包内写 `__pycache__`（保持签名长期有效）；用户可通过 **系统设置 → 隐私与安全性 → 「仍要打开」** 或运行 helper 脚本允许一次即可。同时保留 v0.2.6 全部功能（应用界面英文选项 i18n、混音台左列 192/197、音量 ±24/0 dB 居中、专辑封面、10 段 EQ、Issue #1 安装含模型等）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 v0.2.7 GitHub Release / 无 CI 产物 / 无 v0.2.7 下载链接**；以下为本地 `npm run dist:mac` / `dist:mac:all` 构建与验证记录，**仅供本地验证**，不作为正式发布包分发。**当前已发布仍为 v0.2.6**（Release 6 附件，见 [v0.2.6 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.6.md)）。旧 v0.2.6/0.2.5/0.2.4/0.2.3 本地验证包分别在 `/tmp/mc-obsolete-release-v026/`、`/tmp/mc-obsolete-release-v025/`、`/tmp/mc-obsolete-release-v024/`、`/tmp/mc-obsolete-release-v023/` 作废；`release/` 仅保留 v0.2.7 本地候选包（已 gitignore）。

| 本地候选产物（`release/`，v0.2.7） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.7-arm64.dmg` | 130,797,754 B / 125 MiB | `ad4562f04f1e4684b8adaa961c6060ca4ba90ad3d8c1e6da4e21a7f64a1746cf` |
| `MusicCover Studio-0.2.7-arm64.zip` | 116,707,965 B / 111 MiB | `2b64d3158383952eadf92c0c9b2a6fd0a87fee9c46f8c34d562ba94f3cbf369c` |
| `MusicCover Studio-0.2.7-x64.dmg` | 139,377,042 B / 133 MiB | `3430d9d2e6ab2f113ff0a6ebcdbc1d62a35b8a55198bcb6d9c92a11d3eab44b7` |
| `MusicCover Studio-0.2.7-x64.zip` | 123,857,148 B / 118 MiB | `4d941ec57503a1bb7db515d4fc83a07ad736cdb8d5e0dc2bad919b5285dcc209` |
| `release/mac-arm64/MusicCover Studio.app` / `release/mac/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-ECzM9i-T.js` + `style-CDyPcF70.css`（index `501b98ff47f8fc2eb7066cfc3ea836373f1e5880d5e2d2cbc480686275bf450b`；与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.7 / MusicCover Studio；`--app-version`=`MusicCover Studio 0.2.7`；**ad-hoc 深度签名**（`Identifier=com.naiteiy.musiccover`、`Signature=adhoc`、`Sealed Resources` 完整） |

- **本地候选构建信息**：本地 `git log` 基线 `0201928`（v0.2.6 发布文档收尾）+ v0.2.7 工作区改动（`scripts/after_pack_macos_sign.cjs`、`scripts/open_macos.command`、`scripts/FIRST_LAUNCH.txt`、`scripts/make_dmg.sh`、`electron/main.js`、`backend/rpc_server.py`、`.github/workflows/build.yml`、tests、版本 0.2.7 等；本地 commit 由 lead 统一，未 push；远端 main 含用户 README 编辑 `206f99e`，由 lead rebase 合并）；frontend 冻结 dist `index-ECzM9i-T.js` / `style-CDyPcF70.css`（`501b98ff47f8fc2eb7066cfc3ea836373f1e5880d5e2d2cbc480686275bf450b`）；`2026-12-30 21:06–21:10（arm64 zip 21:07:00/app 21:06:18；x64 zip 21:08:51/app 21:07:28；DMG 21:09:58/21:10:10 为采纳 helper 升级建议后的第三轮最终重打；zip/app/dist 未变）` 本地构建（arm64 + x64 zip/dmg；`hdiutil verify` 通过）。
- **本地验证**：**签名/产物**：arm64/x64 `.app` 均 `codesign --verify --deep --strict` 通过（`Identifier=com.naiteiy.musiccover`、`Signature=adhoc`、`Sealed Resources files=50`）；DMG 内 app valid + `__pycache__`=0；zip 解压 app valid + `__pycache__`=0；`--app-version`=`MusicCover Studio 0.2.7`；Info.plist 0.2.7；`icon.icns`=`876f3488…`；app 内 dist=`index-ECzM9i-T.js`（`361ac1dc…`）/`style-CDyPcF70.css`（`77f12dae…`）/index `501b98ff…`=仓库；`spctl` 对 ad-hoc 为 `rejected`（预期，非损坏包）。**DMG**：arm64/x64 DMG 均含 `MusicCover Studio.app`、`Applications -> /Applications`、`Open MusicCover Studio.command`（755）、`FIRST LAUNCH.txt`（644，3,738 B）；helper 含版本比较/替换逻辑。**helper 沙箱（/tmp 伪 app；未触碰 /Applications）**：T1 未安装→从源复制+清 quarantine（v0.2.7，quarantine=none）；T2 已装 v0.2.6+源 v0.2.7→提示替换并更新到 0.2.7（项目/模型数据路径不变）；T3 同版本→不替换；T4 `MC_DRY_RUN=1`→仅打印计划、不改动；T5 旧版运行中→提示先 ⌘Q、不替换；T6 已装更新版本（0.2.8）→不降级；quarantine 清除实测（`0081;…;Safari;`→none）。**首启/EN（新 DMG 干净副本，独立 user-data/data-dir；用户 /Applications 的 v0.2.6 未触碰）**：运行前 `codesign --verify` PASS；无 Python 首启 `electron_firstrun.js` **13/13**、0 错误；默认 zh（`state.version=0.2.7`、`settings.language=zh`、html lang=`zh-CN`、`mc.uiLang`=null、`settings-language`=zh、选项 `[简体中文, English]`、`设置 · MusicCover Studio`）→ 设置页切 English（`settings.json language=en`；reload 中断脚本属预期）→ 重启同 user-data 保持 EN（html lang=`en`、`mc.uiLang=en`、`Settings · MusicCover Studio`）→ **9 路由 CJK=0**（allowlist 用户数据 庐州月/宴宁/许嵩/心安之地/test01/`简体中文`/品牌技术名）→ **1280/1440 无横滚** → EN 混音 5 轨（行高 122、左列 **192/197**、右列 **796/951**、`FX` 59×26/`EQ` 34×26/`Reset` 48×26、滑块 -24/24/0.5/0）。**运行时签名保持（v0.2.7 关键修复）**：真实 Python 首启/EN/混音运行后再次 `codesign --verify --deep --strict` **仍 PASS**、app 内 `__pycache__`=**0**（旧包运行后 17 pyc + verify FAIL 的问题已消除）；`test_macos_signing.py` **18/18 OK**（11.785s；含 06b/20b、helper 10–13、20/21/22/23）；退出清理：运行中 rpc PID 15494 退出后 ours bundle rpc=none；`release/mac-arm64`、`release/mac` 测试后仍 verify PASS/0 pyc。**用户侧 Gatekeeper 路径**：lead 模拟 Safari quarantine → open 不再「已损坏」→ 系统设置 → 隐私与安全性 → 「已阻止…」+「仍要打开」→ 管理员认证可打开；**用户已反馈收到系统设置「仍要打开」请求并手动允许（Open Anyway 路径用户侧确认）**；`spctl` 对 ad-hoc 仍 `rejected`（预期）。
- **发布纪律**：v0.2.7 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.6（tag `v0.2.6`→`e72fb89`、Release v0.2.6 6 附件）；是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态。

## v0.2.7 修复与新增

### 1. 修复「已损坏，无法移到废纸篓」（ad-hoc 深度签名）

- **根因**：无 Apple Developer ID 时 `mac.identity=null`，electron-builder 只让 Electron 自带二进制保持 linker-signed，**外层 `.app` 未完整签名**（`codesign --verify` 报 `code has no resources but signature indicates they must be present`）；浏览器下载给 DMG/app 附加 `com.apple.quarantine` 后，Gatekeeper 拒绝启动并给出误导性的「**已损坏 / is damaged**」，且只提供「移到废纸篓」，没有「仍要打开」入口。
- **修复（构建期）**：新增 electron-builder `afterPack` 钩子 `scripts/after_pack_macos_sign.cjs`（`package.json` `build.afterPack`）：对打包后的 `.app` 执行 **`codesign --force --deep --sign - --timestamp=none`** 并 **`codesign --verify --deep --strict`** 校验；日志打印 `Identifier=com.naiteiy.musiccover`、`flags=adhoc`、`Sealed Resources`。若将来配置 `CSC_LINK`/`CSC_NAME`/`CSC_IDENTITY`（Developer ID），钩子自动让位正式签名；`MC_ADHOC_SIGN=0` 可跳过（仅实验用，DMG 步骤会拒绝未通过校验的 app）。
- **修复（打包期）**：`scripts/make_dmg.sh` 打 DMG 前强制 `codesign --verify --deep --strict`；失败即中止（避免把签名不完整的包发出去）；成功后把 app 与 `Open MusicCover Studio.command`、`FIRST LAUNCH.txt` 一起 `ditto` 进 DMG（并保留 `/Applications` 快捷方式）。
- **修复（CI 校验）**：`.github/workflows/build.yml` 新增「Verify ad-hoc code signing and DMG first-launch helpers (v0.2.7)」步骤：分别校验 arm64/x64 `.app`（`codesign --verify --deep --strict --verbose=2` + `-dv` 的 `Identifier=`/`Signature=`/`Sealed Resources`）；挂载每个 DMG 校验其中的 app 签名、`Open MusicCover Studio.command` 可执行、`FIRST LAUNCH.txt` 存在。
- **用户侧表现（实测）**：对 ad-hoc 深签后的 app 模拟 Safari quarantine 后 `open`：不再出现「已损坏」，而是「正在验证…」→ 打开 **系统设置 → 隐私与安全性**，显示「已阻止“MusicCover Studio.app”以保护 Mac」+ **「仍要打开」** 按钮，管理员认证后即可打开（即用户要求的「在设置隐私与安全中允许」路径）；`spctl` 对 ad-hoc 未公证应用仍会 `rejected`（属预期，不是损坏包）。
- **`xattr` 备选（终端）**：`xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` 后 `open -a "/Applications/MusicCover Studio.app"`；v0.2.6 及更早版本若已提示「已损坏」，也可用此命令先清除隔离标记（建议直接升级 v0.2.7）。

### 2. 首次打开帮助（DMG 内 helper + 说明）

- **`Open MusicCover Studio.command`**（DMG 根目录，`chmod 755`）：双击运行——若 `/Applications/MusicCover Studio.app` 尚不存在则从当前文件夹 `ditto` 复制到「应用程序」；执行 `xattr -dr com.apple.quarantine` 清除隔离标记；然后 `open -a` 启动；若仍被拦截则提示「系统设置 → 隐私与安全性 → 仍要打开」。自带 `unset ELECTRON_RUN_AS_NODE`（避免 IDE/DSH 终端环境变量泄漏）；支持 `MC_APP_PATH`/`MC_SOURCE_APP`/`MC_DRY_RUN=1`/`MC_SKIP_OPEN=1` 供自动化测试。**升级**：若「应用程序」已装旧版（如 v0.2.6），helper 会比较版本——源更新→提示替换为 v0.2.7（`rm -rf`+`ditto`；保留 `~/Library/Application Support/MusicCover Studio` 项目/模型数据；旧版运行中→提示先 ⌘Q、不替换；`MC_ASSUME_YES=1` 可非交互）；同版本/旧源不替换；也可直接拖入「应用程序」替换。
- **`FIRST LAUNCH.txt`**（DMG 根目录，`chmod 644`）：中文+英文首次打开说明——安装（拖入 Applications）、方式 A（双击 → 系统设置 → 隐私与安全性 → 仍要打开）、方式 B（`Open MusicCover Studio.command`）、方式 C（终端 `xattr` + `open`）；「已损坏」的说明（v0.2.7 起正常不再出现；若仍出现先核对 SHA-256/重新下载，**不要点「移到废纸篓」**）；v0.2.6 及更早未完整签名需升级；未公证说明与未来 Developer ID 预留。
- **DMG 内容**：`MusicCover Studio.app`、`Applications -> /Applications`、`Open MusicCover Studio.command`（755）、`FIRST LAUNCH.txt`（644）。
- **helper 实测（沙箱伪 app，未触碰 `/Applications` 中用户正在运行的 v0.2.6）**：T1 未安装→从源复制+清 quarantine；T2 已装 v0.2.6+源 v0.2.7→提示替换并更新到 0.2.7；T3 同版本→不替换；T4 `MC_DRY_RUN=1`→仅打印计划；T5 旧版运行中→提示先 ⌘Q、不替换；T6 已装更新版本（0.2.8）→不降级；quarantine `0081;…;Safari;`→none。

### 3. 运行时不再破坏签名（禁止向签名包内写 `__pycache__`）

- **问题**：签名 sealed resources 包含 `Contents/Resources/app/backend/**`；真实运行时 Python 默认在 `backend/__pycache__/` 写入 `.pyc`，会新增密封清单外文件 → 首启后 `codesign --verify --deep --strict` 报 `a sealed resource is missing or invalid`，ad-hoc 签名随即失效（与 v0.2.7 修复目标相悖；实测运行前 valid、运行后 17 个 `.pyc` 出现并失效）。
- **修复**：`electron/main.js` `childEnv()` 设置 `PYTHONDONTWRITEBYTECODE='1'`；`backend/rpc_server.py` 顶部 `sys.dont_write_bytecode = True`；运行时不再向 `app/backend` 写 `__pycache__`，签名保持有效。`tests/test_macos_signing.py` 新增 `test_06b_runtime_never_writes_bytecode_into_bundle`（静态检查两处防护）与 `test_20b_no_bytecode_cache_in_packaged_app`（构建产物内无 `__pycache__`；运行真实桥接后仍无）；helper 升级逻辑测试同步，**现共 18 tests**（本机 18/18 OK，11.785s）。
- **验证**：app 内 `__pycache__`=0；真实 Python 运行首启/EN 切换/混音后再次 `codesign --verify --deep --strict` 仍通过、无 `.pyc` 新增。

### 4. 未来接入 Developer ID + 公证（notarization）

- 当前无 Apple Developer ID 证书/CI secrets，因此只做 **ad-hoc 深签**（未公证）。首次放行需用户在「系统设置 → 隐私与安全性 → 仍要打开」允许一次，或运行 helper/`xattr`。
- 将来配置 `CSC_LINK`/`CSC_NAME`（及 `APPLE_ID`/`APPLE_APP_SPECIFIC_PASSWORD`/`APPLE_TEAM_ID` 等公证凭据）后：`afterPack` 钩子自动让位 electron-builder 正式签名；`make_dmg.sh` 的 `codesign --verify --deep --strict` 与 CI 校验步骤同样适用；需再补 notarize + staple（本版未做）。

### 5. 继续保留 v0.2.6 全部功能

- **应用界面英文选项（i18n）**：默认简体中文；设置 → 界面语言 → English，保存 `settings.language` 并刷新、重启保持；`t()`/`tm()` + 6 词典 + 后端 282 规则；EN 9 路由 CJK=0、1280/1440 无横滚（详见 [v0.2.6 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.6.md)）。
- 混音台左列 192/197、波形 786/941；音量滑块对称 -24…+24 dB / 0 dB 居中/中点填充/中心刻度/削波提示；专辑封面、项目页按钮、4 行左列；10 段 EQ、进度合并、Master 上移、`de_muffle`、底栏精简；Issue #1 安装含模型/国内镜像/重试续传；波形拖动、透亮度/干湿度等。
- UI 变化仅版本字符串（`0.2.7`）与版本回落值；其余交互/布局不变。

## 兼容与升级

- 从 **v0.2.6（已发布）** 升级：下载 v0.2.7 的 DMG/zip，替换「应用程序」中的旧 app 即可；`userData`（项目/模型/设置/训练集/运行环境，位于 `~/Library/Application Support/MusicCover Studio`）默认保留沿用；无需重新安装运行环境或模型。
- **v0.2.6 用户若已遇到「已损坏」**：可直接升级 v0.2.7；如仍需使用 v0.2.6，可先执行 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` 再打开（v0.2.7 起正常不再出现）。
- 数据格式/打包配置/安装脚本（`setup_macos.sh`/`setup_windows.ps1`）与 v0.2.6 相同；版本为 `0.2.7`；Windows 构建无行为变化（无签名/helper 相关改动）。
- v0.2.6 为上一已发布版本（tag/Release 6 附件保留为历史）；v0.2.4 本地候选作废/历史；v0.2.3 历史保留。

## 安装与首次配置

- **安装**：打开 v0.2.7 DMG → 把 `MusicCover Studio` 拖入「Applications（应用程序）」（若提示已存在旧版，选「替换」）→ 推出 DMG。
- **首次打开（三选一）**：A. 双击应用 → 若被拦截，打开 **系统设置 → 隐私与安全性** → 找到 MusicCover Studio → 点 **「仍要打开」** → 输入密码/确认；B. 双击 DMG 内 **`Open MusicCover Studio.command`**（自动复制到 Applications（若未安装）、清 quarantine、打开；若旧版已存在请先拖入替换）；C. 终端 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"` 后 `open -a "/Applications/MusicCover Studio.app"`。详见 DMG 内 `FIRST LAUNCH.txt` 与 [docs/INSTALL.md](INSTALL.md)。
- **切勿点「移到废纸篓」**：若仍出现「已损坏」，先核对 Release 页 SHA-256 并重新下载（多为下载不完整）。
- 首次启动后按应用内引导安装运行环境与模型（约 1.5 GB）；应用本地处理音频、不上传。

## 已知限制与未验证项

- **v0.2.7 未发布**：无 v0.2.7 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64 实机；x64 仅本机/CI 构建与签名校验，未实机运行）；**当前已发布仍为 v0.2.6**。
- **未公证（ad-hoc）**：无 Apple Developer ID；首次打开仍需用户在系统设置允许一次（或 helper/`xattr`）；`spctl` 对 ad-hoc 应用会 `rejected`（预期）；不同 macOS 版本 Gatekeeper 文案/入口略有差异（以「隐私与安全性 → 仍要打开」为准）；`xattr`/helper 会清除隔离标记（仅本地构建，未公证）。
- **helper 边界**：已装旧版会提示替换（旧版运行中需先 ⌘Q；`MC_ASSUME_YES=1` 可非交互；替换保留 Application Support 数据）；同版本/旧源不替换；helper 自身若被 Gatekeeper 拦截，需右键 → 打开或系统设置允许一次；替换失败时按提示手动拖入。
- **Windows/Linux**：Windows 构建/行为无变化（本次仅 macOS 签名/DMG 改动）；Windows 实机仍未验证；Linux 未验证；x64 macOS 未实机运行；未签名/未公证；无自动更新。
- 界面/功能边界与 v0.2.6 相同（i18n 仅 zh/en；原始日志/用户数据不译；±24 dB 削波提示；封面仅内嵌；历史项目不自动补封面）。
- **截图**：**41 张（01–41）**：仅重拍 `12-setup-firstrun.png`（0.2.7 首启：**214,986 B / 21:14:29**；sha256 `83e4b23b514ff07e4bacf34ed6e240824fb60f8ecf2ac4a365ead198e82ce270`；1440×920）；其余 40 张沿用（含 v0.2.6 新增 36–41 英文界面等）；总 41；`11` 含语言卡（391,125 B/16:16）、`13`/`21` 等沿用 v0.2.6 终值；`31` 为 v0.2.5 旧图、`v023c` 未重跑（见 QA §0.3h/§0.3j）。
- **验证与测试证据（v0.2.7 本地候选）**：QA v0.2.7 终稿（`docs/QA_REPORT.md` **§0.3j 361,351 B/21:17:14**（L941–L1010；§0.3h/§0.3i 保留；0 `{{`）；`ui_electron_report.json` **987,832 B/21:17:20**：**1433 checks / 0 failed / 0 errors / 41 图 / quality 37/41**（`published_version=v0.2.6`、`version=0.2.7 LOCAL CANDIDATE`、`v0_2_7_local_candidate`）；`qa_timings.json` 66,457 B/21:17:14（`v0_2_7`）；**QA 独立复核**：`test_macos_signing` **18/18 OK**（7.708s）；`test_packaging` **13/13 OK**（独占 56.414s；不可并发）；静态 12/12、language 5/5、assets 5/5；arm64+x64 DMG（`hdiutil verify` VALID、挂载、app verify rc=0、`Identifier=com.naiteiy.musiccover`、`Signature=adhoc`、`Sealed Resources version=2 rules=13 files=50`、`spctl` rejected 非 damaged、helper 6,775 B sha `8442a67f…`、guide 3,738 B）；x64 zip（verify/plist 0.2.7/dist 一致/0 pyc）；arm64 zip（`--app-version`=MusicCover Studio 0.2.7、`--print-runtime --no-python` `python_found=false`）；helper quarantine 清除+verify 保持+旧版替换（test_14/15）；**clean arm64 zip 副本 smoke**：zh 7/7→切 EN reload→重启保持 EN→EN 1440 宽 16/16 → EN 1280 宽 16/16（12 路由 + Job center 0 CJK、无横滚）→运行后 0 pyc、verify rc=0、`spctl` rejected、0 rpc 残留；`test_packaging` 后 release app 仍 0 pyc + verify rc=0；**放行=lead 实机触发「仍要打开」+ 用户手动允许成功**（QA 未重复管理员认证）；**限制**：未公证、v0.2.6 旧版仍可能「已损坏」、x64/Windows 未实机、`test_packaging` 不可并发；devmgr 独立复核/REVIEW 第十三部分见 `docs/REVIEW.md`。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [English README](README.en.md) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md) · [界面英文（I18N）](I18N.md) · [后端消息英译（I18N_BACKEND）](I18N_BACKEND.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.6](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6)（**当前已发布版本**） · [v0.2.6 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.6.md) · [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
