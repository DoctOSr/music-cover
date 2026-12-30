# MusicCover Studio v0.2.4（未发布 · 本地候选 · **已作废/历史**）

> ⚠️ **本文档为 v0.2.4 本地候选草稿（已作废/历史）**：v0.2.4 未单独发布，其全部改动（专辑封面/项目页按钮/混音台 4 行）已并入 **v0.2.5（已发布 2026-12-30；见 [RELEASE_NOTES_v0.2.5.md](RELEASE_NOTES_v0.2.5.md)）**。文中本地包 hashes（dmg 131,875,243 B/`b7855fb3…`、zip 117,821,123 B/`a0c0c7fd…`）仅历史；旧本地包在 `/tmp/mc-obsolete-release-v024/` 已作废；**下载/校验以 Release v0.2.5 为准**。

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。**当前最新已发布 = v0.2.3（2026-12-29）**——Release [v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)（tag `v0.2.3`→`34dd1f1`；CI run 52429843988；6 附件）；GitHub `main` 为 `72a8386`（v0.2.3 后 docs 修复，不含 v0.2.4 代码）；**v0.2.4 仅为本地候选（版本号已本地 bump 为 0.2.4），未提交/未打 tag/未触发 CI/未创建 Release**。下载/校验请仍以 [Release v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3) 为准；本文件是**本地候选草稿**，不构成发布说明；待用户明确要求发布后，才补 CI/Release/6 附件校验与正式发布记录。
>
> **v0.2.4 本地候选范围（CONTRACT_V2 §11）**：① 专辑封面（默认取歌曲文件内嵌封面；整个项目流程头部显示；无封面不展示）；② 项目页按钮布局（ProjectCard 删除按钮/格式徽标不再重叠；ProjectDetailPage 头部操作按钮分组/间距/换行）；③ 混音台音轨左侧列 3 行→4 行（`特效`/`EQ`/`重置` 操作行，行高约 118–124px，Master 行对齐）；④ 附带说明：v0.2.3 Release 的 Contributors「1280」误识别已修（发布说明去 `@1280` 数字 @mention，`gh release edit` 已处理，属 v0.2.3 发布记录修复）。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.4 是按用户试用反馈做的**本地候选增量**（基于已发布的 v0.2.3）：项目页与工具页混音台左列按钮不再拥挤、行高更舒展；项目卡片与项目详情页按钮/徽标不再重叠；导入歌曲时自动提取内嵌专辑封面并在项目流程头部展示（取不到就不显示、不阻塞导入）。核心功能与 v0.2.3 一致（10 段图示 EQ 面板、进度合并、Master 上移、`de_muffle`、底栏精简、Issue #1 安装含模型/下载鲁棒性/国内镜像、波形拖动、透亮度/干湿度等）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 v0.2.4 GitHub Release / 无 CI 产物 / 无 v0.2.4 下载链接**；以下为本地 `npm run dist:mac` 构建与冒烟记录，**仅供本地验证**，不作为正式发布包分发。**当前已发布仍为 v0.2.3**（Release 6 附件，见 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)）。旧 v0.2.3 本地验证包（dmg 131,848,584 B/`72a86953…`；zip 117,801,744 B/`3f7ceebd…`）已移出 `release/` 至 `/tmp/mc-obsolete-release-v023/` 作废；`release/` 仅保留 v0.2.4 本地候选包（已 gitignore）。

| 本地候选产物（`release/`，v0.2.4） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.4-arm64.dmg` | 131,875,243 B / 126 MiB | `b7855fb33c441d65abaa98405c167ff4a82afbf14526f6ef5ee594f5cbe2c2e7` |
| `MusicCover Studio-0.2.4-arm64.zip` | 117,821,123 B / 112 MiB | `a0a0c7fdd0f2269c279edb14e1bd8ff89e1d0d96c36a8fe02c5f46ff9025f134` |
| `release/mac-arm64/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-DVOIXPZp.js` + `style-_R7jem13.css`（与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.4 / MusicCover Studio；`--app-version`=`MusicCover Studio 0.2.4` |

- **本地候选构建信息**：main 基线 `72a8386`（v0.2.3 后 docs 修复）+ v0.2.4 本地工作区改动（未提交；本地 commit 由 lead 统一，未 push）；frontend 冻结 dist `index-DVOIXPZp.js` / `style-_R7jem13.css`（`0a6775ed73df9055493882a9e95972f92b28d5dde4a86f9d875000971a75b8a6`）；`2026-12-29 23:27–23:28` 本地 `npm run dist:mac`（build:web 复现冻结 dist → zip → `scripts/make_dmg.sh`/hdiutil，`hdiutil verify` 通过）。
- **本地冒烟**：DMG 只读挂载→拷出 app→`--app-version`=`MusicCover Studio 0.2.4`；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；zip 解压→`MusicCover Studio 0.2.4`；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI@1280×800：7 路由无 JS 错误/无横向溢出；`get_state().version=0.2.4`；`info()`：appName=`MusicCover Studio`、appVersion=0.2.4、packaged=true、menuFirstLabel=`MusicCover Studio`、zoomFactor=1、inner=1280×800；**包内核对**：app 内 `electron/main.js`、`electron/preload.js`、`backend/covers.py`、`backend/bridge.py`、`backend/rpc_server.py`、`backend/separation.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；`project_cover` 在 app 内 `bridge.py`/`rpc_server.py`；bundle 含 `project-cover`=1、`project_cover`=3、`master-summary`=1、`tr-ops-row`=2、`pd-actions-sep`=1、`v0.2.4`=1，**旧浮动删除 `pc-del`=0**；**真实项目副本实测（1280×800，2 个项目）**：① 有封面项目（`p_0612ef41` 庐州月；副本注入 `cover.png` + `source.cover`，走真实 `project_cover` RPC）→ 头部 `[data-testid="project-cover"]` 显示：`alt=专辑封面`、`src=data:image/png;base64,…`、natural 1024×1024、rect **84×84**（x253,y171）；与头部 4 按钮（在文件夹中显示/去混音台/导出/删除）**无重叠**（`coverOverlapsButtons=false`）；`pd-actions-sep`×1；切到分离/混音阶段封面保持；无横向溢出；② 无封面项目（`p_c01de1ca`）→ `project-cover` 数量 **0**（不渲染占位/无元素）、`pd-info` 从 x=253 起、头部按钮无重叠、无横向溢出；③ **混音台 5 轨 + Master**：5 个轨道行高 **122px**、`master-row` 高 **122px**（等高）；`tr-ops-row` 存在；首轨按钮 rect：`特效` 67×26、`EQ` 34×26、`重置` 40×26（y754–780），两两**无重叠**、文字无截断（`truncFx/Eq/Reset=false`）；`master-summary`=「导出格式 WAV·参与导出 2 / 5 条 保存至 项目 exports」；`mixer-eq-toggle` 默认折叠、无横向溢出；④ 项目列表：`pc-del`=0（无浮动删除）、卡片 2 个、底部操作行「删除」按钮保留（2）、无横向溢出；⑤ 退出清理：带真实 Python 运行 6s 后退出，运行中 rpc_server PID 消失、无新增残留（`new_rpc_after_exit=[]`）。
- **发布纪律**：v0.2.4 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.3（`34dd1f1` tag / Release v0.2.3）；是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态（发布时再补 CI run、6 附件 bytes/SHA-256、CI 冒烟、Release URL）。

## v0.2.4 新增

### 1. 专辑封面（导入时提取内嵌封面；项目流程头部展示）

- **提取（默认内嵌；导入时执行，失败/没有不报错、不阻塞导入）**：MP3 ID3v2 `APIC`/`PIC`（front cover type 3 优先）、FLAC `PICTURE`（type 3 优先）、M4A/MP4 `covr`；NCM 解密后的文件内嵌封面（ncmdump 已嵌入）；可选 ffmpeg 回退（仅当系统 ffmpeg 可用且纯解析未取到时）；上限约 8 MB，magic 校验（JPEG/PNG/WebP），不支持/损坏 → 忽略。Ogg/WAV 等无内嵌封面 → 不展示。
- **存储**：`workspace/projects/<pid>/cover.<jpg|png|webp>`；成功时 `project.source.cover = "cover.jpg"`（相对项目目录，仅成功存在）；不写入 `original/`/`stems/`；删除项目随目录清理；失败不留半成品。
- **API**：`project_cover(project_id)`（RPC）→ `{data_url, mime, size}`；无封面返回 `{data_url: null, mime: ""}`；校验项目存在与封面在项目目录内、mime 合法；**按需加载**（不把 base64 塞进 `get_state`/`get_project`）；bridge/mock 同步；错误可忽略（不弹错）。
- **UI**：`ProjectDetailPage` 头部（分离/音色/混音三阶段共用）：有封面 → 头部左上显示圆角专辑封面（约 84×84、`object-fit: cover`，替换原渐变音乐图标占位；`data-testid="project-cover"`、`alt="专辑封面"`；保留格式小标）；**无封面 → 不渲染任何封面占位/元素**（头部自适应，`pd-info` 从左开始）；加载失败 → 隐藏；封面不影响头部按钮/进度条；1440/1280 不重叠/不溢出；mock 提供带封面示例（如 `?cover=1`）。项目列表卡片本轮不强制显示封面（保持原样，仅修重叠）。
- **边界**：只读取**歌曲文件内嵌**封面（不联网抓取、不读取目录中的随机图片）；无内嵌封面（Ogg/WAV/部分 MP3）→ 不显示封面但导入/流程完全正常；旧项目（无 `source.cover`）不显示封面、无迁移需求。

### 2. 项目页按钮布局（删除/徽标不再重叠）

- **ProjectCard**：移除封面右上角浮动删除图标（与 `MP3` 等格式徽标重叠）；删除只在底部操作行保留（`打开项目` / `删除` / `下一步`）；格式徽标与封面图标左右分布不重叠；按钮/文字间距 ≥6px；compact 卡（首页最近项目）无操作行/无浮动删除；1440/1280 不重叠不溢出。
- **ProjectDetailPage 头部 `pd-actions`**：按钮分组/间距清晰（gap ≥8px），删除与其它按钮用分隔（左侧分隔线/额外间距）区分，`flex-wrap` 允许窄宽换行；长项目名、1280/1440 下按钮之间/与标题/进度条不重叠；保留 `在文件夹中显示 / 去混音台 / 导出 / 删除` 与现有 testid/title/aria。

### 3. 混音台音轨左侧按钮（去紧凑：3 行 → 4 行）

- 左列宽保持 `clamp(232px,21%,268px)`（1280=232 / 1440=243；波形 746/895 不变），由 3 行改 **4 行**：
  1. head：色点 + 音色名 + M/S/试听/删除（不变）；
  2. meta：子标题 + kind/状态徽标（不变）；
  3. 音量行：`响度` + range（占满剩余宽度）+ dB 值（**不再放按钮**）；
  4. **操作行**：`特效`（icon + 文字 + caret）、`EQ`、`重置` 三按钮——高约 26px、字号 11px、内边距 8–10px、间距 6–8px；`重置` 可右对齐；不换行/不溢出/不裁切；默认态与激活态（open/圆点）保留。
- **行高**由约 88px → 约 **118–124px**（4 行 + 间距 + padding）；**Master 行对齐同一高度**：第 1–3 行同结构，第 4 行显示导出摘要（`导出格式 WAV · 参与导出 N/M 条 · 保存至 …`），右侧只保留说明提示（不重复第一行）；轨道行与 Master 行等高（差 ≤2px）；展开特效后行高约 +100px（`fx-panel` 不变）；EQ 浮层仍 880×389 不改行高；5 轨纵向滚动、无横滚。
- 保留/更新 testid：`mixer-volume`/`mixer-volume-value`、`mixer-fx-toggle`、`mixer-eq-toggle`、`channel-reset`、`master-row`/`master-volume`、`channel` 等；`特效`/`EQ`/`重置` 三按钮 rect 互不重叠、与左列边界间距 ≥4px；文字不截断（允许 `title` 兜底但视觉不应挤压）。

### 4. 附带修复（v0.2.3 发布记录，非 v0.2.4 代码）

- **Release Contributors「1280」误识别**：GitHub Release 的 Contributors 取自说明中的 `@mention`；v0.2.3 发布说明中的 `UI@1280×800` 等被识别为 GitHub 用户 `1280`。已改写 v0.2.2/v0.2.3 发布说明（去除数字 @mention）并 `gh release edit`；v0.2.2/v0.2.3 Release 页面已无 Contributors/1280。属文档/发布记录修复，不影响 v0.2.3 产物。

## 兼容性与升级（本地候选）

- 从 v0.2.3（已发布）升级：待 v0.2.4 正式发布后下载其 Release 附件即可；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- 旧项目（无封面字段）不显示封面、无需迁移；旧项目/旧工具输出/旧 API 调用（不带 v0.2.4 新字段）行为不变；`project_cover` 为新增可选 RPC（旧客户端不用即无影响）。
- 历史项目在下次导入/提取前不会自动补封面（v0.2.4 范围：导入时提取内嵌封面；如需可重新导入或后续版本提供刷新）。
- 本轮**未改**数据格式/打包配置/安装脚本；版本号本地标为 `0.2.4`（未发布候选）；v0.2.4 **未发布**，当前已发布仍 v0.2.3。

## 安装与首次配置

（与 v0.2.3 相同，详见 [docs/INSTALL.md](INSTALL.md) 与 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)：安装包不含运行环境与模型；v0.2.3 起「安装/修复运行环境」会自动下载缺失模型约 1.5 GB，失败不中止安装、可「设置 → 缺失依赖」一键重试；`userData` 位置与清理不变。）

## 已知限制与未验证项

- **v0.2.4 未发布**：无 v0.2.4 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64）；**当前已发布仍为 v0.2.3**。**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证；安装包**未签名/未公证**；无自动更新。
- **专辑封面边界**：仅内嵌封面（MP3 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后内嵌；可选 ffmpeg 回退）；**不联网抓取**；无内嵌封面（Ogg/WAV 等）不展示；>约 8 MB 或损坏/伪造/不支持格式 → 忽略（不阻塞导入）；历史项目不自动补封面；项目列表卡片本轮不强制显示封面。
- **布局边界**：混音台左列 4 行后行高约 118–124px（5 轨需纵向滚动、无横滚）；展开特效行高约 +100px（与 v0.2.3 相同）；极窄窗口（<1280）非本轮验收范围；长项目名/多按钮在 1280/1440 下已按 `flex-wrap`/分组处理，最终以 QA 截图与断言为准。
- **截图 34 张（01–34）**：新增 `33-project-cover.png`（专辑封面）、`34-mixer-left-spacious.png`（混音台左列 4 行）；重拍 01–11/13/14/16/17/21–28/30/12；沿用 15/18/19/20/29/31/32（详见 QA §0.3e.4）。
- 去电音/多人声/训练等边界与 v0.2.3 相同；完整风险/证据见 [docs/QA_REPORT.md](QA_REPORT.md)、[docs/REVIEW.md](REVIEW.md) 的 v0.2.3 记录与 v0.2.4 章节（本地候选）。
- **验证与测试证据（v0.2.4 本地候选）**：QA v0.2.4 终稿（`docs/QA_REPORT.md` §0.3e，23:42，270,457 B）：`ui_electron_report.json` **1123 checks / 0 failed / 0 errors / 34 图 / shot_quality 30**；**`packaged` PASS**（firstrun_nopy 4.43s + real_env 10.3s；`12-setup-firstrun.png` 23:41 新包重拍）+ **`test_packaging` 13/13**（19.863s；新包 dmg 131,875,243 B/`b7855fb3…`、zip 117,821,123 B/`a0a0c7fd…`；DMG 挂载/拷出、zip、`--print-runtime --no-python`、无 Python 首启、真实窗口桥接、退出无残留）；Electron：`flow` 1058/1058、`layout` 1073/1073、`interact` 77/77、`v023` 74/74、`desktop` 5/5、**`v024` 34/34**（真实 import 带封面 mp3/flac/m4a/NCM→`cover.jpg` 262,429 B == 解密 APIC；`project-cover` 84×84/alt/三阶段保持；无封面/坏封面隐藏不崩；卡片无浮动删除+操作行 gap 7；头部 4 按钮 gap 8/8/23+分隔线；5 轨行高 122/Master 122、左列 243/232、波形 895/746、展开特效 +106、EQ 浮层 880×389）；后端：`test_covers_v024` 11/11、独立 7/7、`test_v023_eq` 7/7、`test_mixer` 20/20、`v022_dsp` 8/8、`v02_*`、`test_scripts`/`state`/`downloads_v023` 全 PASS；frontend mock **96** + 真实 Electron **42** PASS；测试侧修复（非产品）：interact 旧 tool 会话→fresh userdata、desktop 休眠→唤醒重拍 13/21、v024 脚本 `vol` 键、`project_cover` 入 API 白名单（28→29）、`test_v021_assets` 版本断言 0.2.4、报告累计重建（1055+68）→ 0 failed；**截图 34 张**：新增 `33-project-cover.png`（178,878 B/23:37，专辑封面）、`34-mixer-left-spacious.png`（363,476 B/23:38，混音台左列 4 行）；重拍 01–11/13/14/16/17/21–28/30/12；沿用 15/18/19/20/29/31/32（详见 QA §0.3e.4）；**devmgr 独立复核**：后端封面 **36/36**（MP3 v2.3/v2.4 APIC、v2.2 PIC、FLAC、M4A、真实 NCM 心安之地→`cover.jpg` 262,429 B、庐州月无封面；type3 优先/type0 回退；无封面/垃圾/>8MB/截断/坏 magic→None；`save_cover` 原子/清旧扩展名；真实 import→`source.cover`+日志+回滚；`project_cover` 无封面/无效/越界/symlink/扩展名冒充/超限全空；`get_state`/`get_project` 无 base64；删项目清 cover；真实 stdio RPC 白名单实测 PNG 6349B/NCM JPEG 262,429B/无封面空/坏 magic 隐藏）；真实 Electron 1280 **44/44**；包独立复核（dmg/zip/dist/文件同 hash/plist/`--app-version` 0.2.4/icon/bundle markers/`--print-runtime --no-python`/包内 firstrun 13/13）与 `test_packaging` 独立 **13/13**（20.025s）；`test_pipeline --skip-uvr` 191；详见 `docs/REVIEW.md` 第九部分（v0.2.4 本地候选）。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)（**当前已发布版本**） · [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md) · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
