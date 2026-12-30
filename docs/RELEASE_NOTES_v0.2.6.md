# MusicCover Studio v0.2.6（未发布 · 本地候选）

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。**当前最新已发布 = v0.2.5（2026-12-30）**——Release [v0.2.5](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5)（tag `v0.2.5`→`709bd58`；CI run 52660737328；6 附件）；**v0.2.6 仅为本地候选（版本号本地 bump 为 0.2.6）**，未提交/未打 tag/未触发 CI/未创建 Release。下载/校验请仍以 [Release v0.2.5](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5) 为准；本文件是**本地候选草稿**，不构成发布说明；待用户明确要求发布后，才补 CI/Release/6 附件校验与正式发布记录。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.6 是按用户要求新增**应用界面英文选项**（默认简体中文；设置页切 English 后刷新并持久化，重启保持）：界面文案（模板、按钮、标题、aria/title/placeholder、toast、确认框、错误/空态、任务/进度/引擎/依赖状态等）支持中英切换；后端可见消息通过精确表+正则规则英译；同时保留 v0.2.5 的全部功能（混音台左列 192/197、波形 786/941、音量滑块 ±24 dB 0 dB 居中/中点填充/中心刻度/削波提示；专辑封面；项目页按钮；4 行左列；10 段 EQ；进度合并；Master 上移；`de_muffle`；底栏精简；Issue #1 安装含模型/镜像；波形拖动；透亮度/干湿度等）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 v0.2.6 GitHub Release / 无 CI 产物 / 无 v0.2.6 下载链接**；以下为本地 `npm run dist:mac` 构建与冒烟记录，**仅供本地验证**，不作为正式发布包分发。**当前已发布仍为 v0.2.5**（Release 6 附件，见 [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)）。旧 v0.2.5 本地验证包已移出 `release/` 至 `/tmp/mc-obsolete-release-v025/` 作废；旧 v0.2.4/v0.2.3 本地验证包分别在 `/tmp/mc-obsolete-release-v024/`、`/tmp/mc-obsolete-release-v023/`；`release/` 仅保留 v0.2.6 本地候选包（已 gitignore）。

| 本地候选产物（`release/`，v0.2.6） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.6-arm64.dmg` | 131,912,344 B / 126 MiB | `675a95b4d2bc031be96230d859aacd94e21c0c49eb0953d5ea988675453764d4` |
| `MusicCover Studio-0.2.6-arm64.zip` | 117,897,519 B / 112 MiB | `8a25f0410171596be58a1f789ef0a5aacb2b03780698dadc840d7c53eaba3cb6` |
| `release/mac-arm64/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-DdwVSkUr.js` + `style-CUjGkHIW.css`（与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.6 / MusicCover Studio；`--app-version`=`MusicCover Studio 0.2.6` |

- **本地候选构建信息**：本地工作区（v0.2.5 发布基线 `075fc3b` + v0.2.6 i18n 改动；本地 commit 由 lead 统一，未 push）；frontend 冻结 dist `index-DdwVSkUr.js` / `style-CUjGkHIW.css`（`ef538eb4a742f086d2aca1da99e79d9b2e8a463d11161e127342520f45666258`）；`2026-12-30 16:01–16:02` 本地 `npm run dist:mac`（build:web 复现冻结 dist → zip → `scripts/make_dmg.sh`/hdiutil，`hdiutil verify` 通过）。
- **本地冒烟**：**默认 zh（fresh user-data/data-dir）**：`state.version=0.2.6`、`settings.language=zh`、`<html lang>=zh-CN`、`mc.uiLang`=null、设置页 `settings-language-card` 存在、`settings-language` 值 `zh`、选项 `[简体中文, English]`、aria `应用界面语言`、页面中文（设置/首页）、无横滚；首启 `tests/electron_firstrun.js` **13/13**；7 路由 zh 无 JS 错误/无横滚；DMG 挂载/拷出、zip 解压→`MusicCover Studio 0.2.6`。**切 English（真实设置页 select→dispatch change）**：`LanguageSwitch` 保存 `save_settings({language:'en'})`→`settings.json language=en`→刷新界面（脚本被 reload 中断属预期：`TEST_JS_ERROR: WebFrame was removed…`）。**重启同 user-data/data-dir 保持 EN**：`state.version=0.2.6`、`settings.language=en`、`<html lang>=en`、`mc.uiLang=en`（系统 `userLang=zh-CN` 但界面 EN）、设置页标题 `Settings · MusicCover Studio`、select=`en`；**9 路由（首页/项目/新建/项目详情[分离+混音]/分离台/音色转换/人声训练/混音台/设置）CJK 残留=0**（allowlist：`简体中文`/品牌/技术名/用户数据 庐州月/宴宁/许嵩/心安之地/test01）；**1280 与 1440 均无横滚**；**EN 混音（真实 5 轨，庐州月）**：行高 122、左列 **192（1280 宽）/ 197（1440 宽）**、右列 **796/951**（波形内容 786/941）、`FX` 59×26 / `EQ` 34×26 / `Reset` 48×26（x 251/317/387→392；Reset 右缘 435/440 均在左列内、距边 4）、滑块 `min=-24/max=24/step=0.5/value=0`；`mixer` 独立页无文件时无轨道行（预期）。**包内核对**：app 内 `electron/main.js`/`preload.js`、`backend/covers.py`/`bridge.py`/`rpc_server.py`/`separation.py`/`config.py`/`mixer.py`/`rvc.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；bundle `settings-language`=4、`settings-language-card`=1、`mc.uiLang`=1、`mc.langSync`=3、`LanguageSwitch`=1、`简体中文`=3、`English`=1；backend `config.py` 含 `normalize_language`/默认 `language: zh`；`icon.icns`=`876f3488…`。**`test_packaging` 13/13 OK（19.933s）**（DMG 125.8MB 挂载/cleanup、无 Python 首启、exit cleanup `leftover=[]`）；我的 EN 退出清理：ours bundle rpc 无残留（并发仓库 backend rpc 不计）；`scripts/check_i18n.py` unwrapped CJK = **0**。
- **发布纪律**：v0.2.6 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.5（tag `v0.2.5`→`709bd58`、Release v0.2.5 6 附件）；是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态。

## v0.2.6 新增：应用界面英文选项（i18n）

### 1. 语言切换与持久化

- **默认简体中文**（不改变现有体验与既有中文测试）；设置页新增「界面语言」卡片（`data-testid="settings-language-card"`）：下拉 `data-testid="settings-language"`，选项 `简体中文`（`zh`，默认）/ `English`（`en`，原生语言名不翻译）。
- **切换流程**：在设置页选 `English` → 保存后端 `settings.language`（`workspace/settings.json`，之后其他设置 patch 不清掉 language）→ 写入首屏缓存 `localStorage 'mc.uiLang'` → 刷新 renderer（模块级 `t()` 文案按新语言重建）→ 立即生效；**重启后保持**（后端 settings + localStorage 缓存；若仅后端为 en 而无缓存，首次加载会一次性同步并刷新，`sessionStorage 'mc.langSync'` 防循环）；切回 `简体中文` 同理。
- **`<html lang>`**：`zh-CN` / `en` 同步；页面标题/路由标题随语言切换。
- **后端**：`settings.language` 默认 `"zh"`、可保存 `"zh"|"en"`；`get_state()` 返回 `settings.language`；旧 `settings.json`（无 language）兼容默认 zh；非法值按实现归一到 zh。

### 2. 翻译范围与架构

- **核心 API**（`web/src/lib/i18n.ts`）：`t('中文源串', {vars})`（源串即 key；英文词典 `web/src/lib/locales/en/*.ts` 按区域拆分：`common`/`projects`/`voice`/`mixer`/`tools`/`backend`）；`tm(后端消息)` 先精确表、再正则规则（带变量/数字/路径的模板，只命中中文），未知消息原样返回（缺译不破坏界面）。
- **覆盖范围**：模板可见文本（标题/副标题/说明/按钮/标签/空态/提示/徽标/步骤/图例/`<option>`）、属性（`title`/`aria-label`/`placeholder`/`alt`/组件 props）、脚本可见字符串（toast/确认框/错误/校验/禁用原因/空态/派生标签/动态拼接）；后端可见消息（分离/RVC/训练/混音 job 的 stage/message/error、引擎/依赖状态、安装/下载提示等）经 `tm()`；页面覆盖：首页/项目列表/新建项目/项目详情三阶段（分离/音色/混音）/工具四页（分离台/音色转换/人声训练/混音台）/设置/顶栏与任务中心/模型库/导入模型弹窗/删除确认/提示与错误。
- **不翻译**（按 `docs/I18N.md` §4）：品牌/产品名（`MusicCover Studio`、`Applio`、`UVR`、`RVC`、`FFmpeg`、`Electron`、`ncmdump`、`sherpa-onnx`、`hf-mirror`、`ModelScope`、`HuggingFace`、`ContentVec`、`rmvpe`/`fcpe`、`f0G40k`/`f0D40k`、`swift` 等）；技术标识/格式（`WAV`/`MP3`/`FLAC`/`M4A`/`NCM`、`EQ`、`FX`、`M/S`、`UVR`、testid/CSS/URL/路径/环境变量/命令/`data-*`）；用户数据（项目名、歌曲/歌手/模型名、文件名、路径、日志原文）；原生语言名（`简体中文`/`English`）；注释。
- **术语表**（统一译法，详见 `docs/I18N.md` §5）：首页/项目/新建项目 = Home / Projects / New project；分离/音色/混音/导出 = Separate / Voice / Mixer / Export；分离台/音色转换/人声训练/混音台 = Separator / Voice conversion / Voice training / Mixer；原唱/伴奏/人声 = Original song / Accompaniment / Vocals；源人声/转换轨 = Source vocal / Converted track；模型库/模型 = Model library / Model；试听/保存点/设为当前 = Audition / Checkpoint / Set as current；响度/主音量 = Volume / Master volume；特效/重置 = FX / Reset；透亮度/干湿度/声像 = Brightness / Dry-wet / Pan；静音/独奏/试听 = Mute / Solo / Preview；10 段均衡器/EQ = 10-band EQ / EQ；预设/恢复默认 = Preset / Restore defaults；波形/拖动定位 = Waveform / Drag to seek；削波/硬限幅 = Clipping / Hard limit；设置/运行环境/引擎 = Settings / Runtime / Engines；依赖/缺失依赖 = Dependencies / Missing dependencies；一键下载缺失依赖 = Download missing dependencies；安装/修复运行环境 = Install / Repair runtime；工作区/临时项目 = Workspace / Temporary project；任务/任务中心 = Jobs / Job center；保存/取消/确认/删除 = Save / Cancel / Confirm / Delete；打开/重试/刷新/返回 = Open / Retry / Refresh / Back；自然（少电音）= Natural (less robotic)；清晰（去闷）= Clear (de-muffle)。
- **英文布局**：英文文案可能略长——需保证 1280/1440 下按钮/标签/摘要/提示不溢出、不重叠、不换行错位（混音台左列仍 192/197、波形仍 786/941，`FX`/`EQ`/`Reset` 间距 7、`Reset` 靠右；项目页头部/卡片操作行/设置页/模型库/导入弹窗/工具页不破版）。

### 3. 覆盖检查与测试

- **覆盖率检查**：`scripts/check_i18n.py` 报告未包裹 `t()`/`tm()` 的中文界面串（忽略注释与 `locales/en/*`；允许 `简体中文` 原生语言名）；冻结前目标 **0**（或仅剩有理由的例外并记录）。
- **英文 E2E**（`tests/electron_v026_i18n.js` / QA §0.3h）：真实 Electron 默认 zh 验证；设置页切 English → 刷新 → 重启保持 en；EN 下遍历 8–9 路由/组件（首页/项目/新建/项目三阶段/工具四页/设置/任务中心/确认框/toast/空态/错误/模型库/导入模型弹窗/删除确认），扫描可见文本与 `title`/`placeholder`/`aria-label` 的 CJK 残留（允许：用户数据/文件名/品牌/技术名/`简体中文`）；关键流程 EN 交互（导入/分离/转换/混音滑块 ±24/导出/切语言/重置）；1440+1280 无溢出/按钮不重叠；切回中文恢复。
- **中文回归**：现有 flow/layout/interact/v023/v024/v025/desktop/packaged 全过（默认 zh 不回归）；后端 `test_*`（含 language 设置测试）；`test_packaging` 13/13（新包）；`test_covers_v024`/`test_v023_eq`/`test_mixer` 等沿用。
- **后端消息英译**：`locales/en/backend.ts` 覆盖高频可见消息（job stage/message/error、引擎/依赖/安装/下载提示、常见 RuntimeError）；原始长日志（`job.log` 行）可保留中文并在 `docs/I18N_BACKEND.md` 记录范围/已知未译/证据。
- **测试与验收证据（v0.2.6 本地候选）**：QA v0.2.6 终稿（`docs/QA_REPORT.md` §0.3h，16:23:30，331,733 B；§0.3g/§0.3f/§0.3d 保留）：`ui_electron_report.json` 943,490 B/16:23:01：**1352 checks / 0 failed / 0 errors / 41 图 / shot_quality 37/41**（v0.2.5 基线 1189 − legacy flow 68 + v0.2.6 增量 231；`published_version=v0.2.5`、`v0_2_6_local_candidate` 本地候选未发布）；`qa_timings.json` 47,669 B/16:23:04；**EN E2E（冻结 dist 重跑）`v0.2.6-*` 167/167 全 PASS、0 JS errors**；EN 扫描 35 项 0 CJK；EN 真实导出 WAV 有效（+24/master 0）；布局 1440/1280 全过；`zh_default→switch_en(reload)→en_main→switch_zh(reload)→zh_after→empty_en→setup_en` 全过；静态 12/12（UI 1604 / backend 215 + 282 rules、strict 89.2%）；language 5/5；中文回归 `v022_flow/layout/interact` + v023/v024/v025/desktop/packaged（0.2.6 包 4.33+10.31s）+ `test_packaging` 13/13（19.64s）+ 后端全套（`v02_backend` 7/7 135.7s、`test_mixer` 23/23、`test_pipeline --skip-uvr` 191 passed/7 skipped）全 PASS；`docs/I18N_BACKEND.md` 282 rules；**截图 41 张**：新增 `36`–`41`（英文界面：设置/首页/项目/混音/工具等）；重拍 `11`（含语言卡 `391,125 B/16:16`）、`12`（0.2.6 包首启 `216,957 B/16:19`）、`13`（`2,535,908 B/16:22`）、`21`（`302,973 B/16:22`）及 01–09/15–16/17–18/22–28/30；沿用 `19/20/29/31/32`（`31` 为 v0.2.5 旧图：设置页警告态未含新语言卡片；`v023c` 未重跑，详见 QA §0.3h）；`36`=427,727B/16:19、`37`=363,551B/16:20、`38`=370,624B/16:19、`39`=392,485B/16:19、`40`=404,301B/16:19、`41`=357,584B/16:21；`33`=179,121B、`34`=363,408B、`35`=389,512B/16:13、`02`=170,415B、`14`=312,341B；说明：`36–41` 中 `37/39/40` 可见真实环境横幅 `Runtime is not fully ready — Multi-vocal separation models missing (speaker segmentation model, speaker embedding model) …`（v026 工作区未 seed diarization 模型；EN 文案非残留）；devmgr 独立复核见 `docs/REVIEW.md` 第十二部分。

## 继续包含 v0.2.5 的全部改动（上一本地候选/已发布基线）

- **混音台左列 192/197、波形 786/941**：`.tr-main` 第一列 `clamp(192px,17%,212px)`（1280≈192 / 1440≈197；`≤1120` `clamp(184px,22%,204px)`；`≤900` 单列）；波形约 786（1280 宽）/941（1440 宽）；4 行结构、行高约 122、Master 对齐同高（第 4 行导出摘要）；展开特效约 +100；EQ 浮层 880×389；5 轨纵向滚动、无横滚。
- **音量滑块对称 -24…+24 dB、0 dB 居中**：每轨「响度」与 Master「主音量」`min=-24, max=24, step=0.5`、默认 0 dB 居中；`mixer-engine` `GAIN_MIN=-24, GAIN_MAX=24`；`gainFill`/电平映射 `(db+24)/48`；对称中点填充 + 50% 处 0 dB 中心刻度 + `-24`/`+24` 端点；`0.0/+24.0/-24.0 dB`；+24 dB 大幅提升可能削波（`mixer-clip-hint` 在 > +12 dB 触发；后端硬限幅 ±1 + 告警）；默认 0 dB 导出逐位一致；后端 `GAIN_LIMIT_DB=(-80,24)` 已接受 +24；旧范围 `-60…+6` 项目按新范围 clamp。
- **专辑封面**（v0.2.4）：导入时提取内嵌封面（MP3 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后内嵌；可选 ffmpeg 回退；≤约 8 MB + magic 校验）；`project.source.cover`；`project_cover` RPC（按需 `{data_url,mime,size}`）；`ProjectDetailPage` 头部 `project-cover` 84×84（无封面不渲染、加载失败隐藏、三阶段共用）；仅内嵌、不联网；历史项目不自动补封面。
- **项目页按钮布局**（v0.2.4）：ProjectCard 去浮动删除（删除仅底部操作行）、徽标不重叠；`pd-actions` gap ≥8/分隔/`flex-wrap`；长项目名 1280/1440 不重叠。
- **混音台左列 4 行**（v0.2.4）：head/meta/音量行/操作行（`特效`+`EQ`+`重置`）；按钮高约 26、间距 7、`重置` 靠右。
- **v0.2.3 起既有**：10 段图示 EQ（「EQ」按钮 → 面板）、项目页进度合并、Master 主音量上移、`de_muffle` 清晰人声、底栏精简、Issue #1 安装/修复运行环境含模型（约 1.5 GB；失败不中止安装可重试）+ 镜像回退/续传/提示框一键下载、波形拖动、透亮度/干湿度、R2 等。
- **v0.2.5 已发布记录**：`RELEASE_NOTES_v0.2.5.md`（2026-12-30；tag `v0.2.5`→`709bd58`；CI run 52660737328；Release 6 附件）；v0.2.5 已发布，v0.2.6 为**下一本地候选**，待用户明确发布后才发布。

## 兼容与升级

- 从 **v0.2.5（已发布）** 升级：默认仍简体中文，界面/流程/数据不变；`settings.language` 默认 `zh`，旧 `settings.json` 无 language 字段 → zh；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- 切换 English 会保存 `settings.language=en` 并刷新界面；重启保持；切回 `简体中文` 恢复中文。项目/模型/训练数据/导出文件不因语言变化；用户数据（项目名/歌名/模型名/文件名/日志原文）保持原样不翻译。
- 旧项目/旧工具输出/旧 API 调用行为不变；`export_mix` 返回结构不变；未改数据格式/打包配置/安装脚本；版本为 `0.2.6`。
- v0.2.6 未发布：下载/校验仍以 Release v0.2.5（6 附件）为准；v0.2.6 正式发布后下载其 Release 附件即可。

## 安装与首次配置

（与 v0.2.5/v0.2.3 相同，详见 [docs/INSTALL.md](INSTALL.md) 与 [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)：安装包不含运行环境与模型；**v0.2.3 起「安装/修复运行环境」会自动下载缺失模型约 1.5 GB**，失败不中止安装、可「设置 → 缺失依赖」一键重试；`userData` 位置与清理不变。）

## 已知限制与未验证项

- **v0.2.6 未发布**：无 v0.2.6 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64）；**当前已发布仍为 v0.2.5**。**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证；安装包**未签名/未公证**；无自动更新。
- **英文模式范围/残留**：仅支持简体中文/English 两种语言（无其他语言）；原始长日志（`job.log` 行）可能保留中文并在 `docs/I18N_BACKEND.md` 记录；用户数据/项目名/文件名/模型名/品牌/技术名不翻译；未覆盖的稀有错误/动态拼接可能回退中文（`tm()` 未知消息原样返回），以 QA §0.3h 残留清单为准；英文文案较长，1280/1440 已验，极窄窗口非本轮验收范围。
- 混音台左列 192/197、滑块 ±24/0 居中、专辑封面/项目页按钮/4 行、10 段 EQ/去闷/安装含模型等边界与 v0.2.5 相同（±24 dB 大幅提升可能削波；封面仅内嵌不联网；历史项目不自动补封面；旧 `-60…+6` 项目按新范围 clamp）。
- 去电音/多人声/训练等边界与 v0.2.3 相同；完整风险/证据见 [docs/QA_REPORT.md](QA_REPORT.md) §0.3h 与 [docs/REVIEW.md](REVIEW.md) 第十二部分（v0.2.6）。
- **截图**：**41 张（01–41）**：新增 `36`–`41`（英文界面：设置/首页/项目/混音/工具等）；重拍 `11`（含语言卡）、`12`（0.2.6 包首启 216,957 B/16:19）、`13`、`21` 及 01–09/15–16/17–18/22–28/30；沿用 `19/20/29/31/32`（`31` 为 v0.2.5 旧图：设置页警告态未含新语言卡片；`v023c` 未重跑，详见 QA §0.3h）；`36`=427,727B/16:19、`37`=363,551B/16:20、`38`=370,624B/16:19、`39`=392,485B/16:19、`40`=404,301B/16:19、`41`=357,584B/16:21；`33`=179,121B、`34`=363,408B、`35`=389,512B/16:13、`02`=170,415B、`14`=312,341B（详见 QA §0.3h）。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md) · [界面英文（I18N）](I18N.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.5](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5)（**当前已发布版本**） · [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md) · [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
