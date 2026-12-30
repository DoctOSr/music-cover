# MusicCover Studio v0.2.6 更新日志（2026-12-30）

> ✅ **已发布 v0.2.6（2026-12-30）**：GitHub Release → **https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6**；tag `v0.2.6` → `e72fb89`（annotated tag object `6e642d5d…`）；CI run **52712337146**（https://github.com/Naiteiy/music-cover/actions/runs/52712337146；Windows 2m19s + macOS 5m20s + Publish 51s，全绿）；Release 状态：**Latest / 非 draft / 非 prerelease**，发布时间 **2026-12-30T08:42:16Z（本地 2026-12-30 16:42:16 +08:00）**；**6 个 CI 附件**（macOS arm64/x64 dmg+zip、Windows x64 setup.exe+zip；bytes/SHA-256 见下）。
>
> **关联 GitHub issue #1**：v0.2.3 已修复的「安装/修复运行环境含模型 + 下载鲁棒性/国内镜像」在 v0.2.6 继续保留；本次发布说明/提交仍写 **`Refs #1`（不自动关闭 issue）**，issue 保持 **open**，待反馈者验证后由维护者关闭（**不写 Fixes/Closes**）。
>
> **版本关系**：**v0.2.5 为上一已发布版本**（2026-12-30；tag `v0.2.5`→`709bd58`；CI run 52660737328；Release v0.2.5 6 附件保留为历史）；v0.2.6 在其上新增**应用界面英文选项（i18n）**，并继续包含 v0.2.5/v0.2.4/v0.2.3 的全部功能与修复；v0.2.4 本地候选未单独发布、已作废/历史。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.6 是按用户要求新增**应用界面英文选项**：默认简体中文（不改变现有体验）；设置页「界面语言」选 **English** 后自动保存并刷新界面，重启后保持；支持中英切换（含页面文案、按钮、标题、`aria-label`/`title`/`placeholder`、toast、确认框、错误/空态、任务/进度/引擎/依赖状态等），后端可见消息也通过精确表+正则规则英译；英文下 9 条路由界面无中文残留、1280/1440 布局不破版。同时保留 v0.2.5 全部内容（混音台左列 192/197、波形 786/941、音量滑块 ±24 dB 0 dB 居中/中点填充/中心刻度/削波提示；专辑封面；项目页按钮；4 行左列；10 段 EQ；进度合并；Master 上移；`de_muffle`；底栏精简；Issue #1 安装含模型/镜像；波形拖动；透亮度/干湿度等）。

## 下载与校验（GitHub Release v0.2.6 的 6 个 CI 附件）

> 由 GitHub Actions 在 tag `v0.2.6` 上构建并发布：[运行记录 52712337146](https://github.com/Naiteiy/music-cover/actions/runs/52712337146)（Windows 02:30:57–02:33:16Z / 2m19s；macOS 02:35:58–02:41:18Z / 5m20s，runner 排队约 5min；Publish 02:41:26–02:42:17Z / 51s）；tag `v0.2.6` → `e72fb89`；Release 发布时间 2026-12-30T08:42:16Z（本地 16:42:16）。GitHub 附件名以点代空格（本地构建产物为 `MusicCover Studio-…`）。

| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.6-arm64.dmg` | 131,939,829 | `a915c4fde1f3552d78630eab13b90ee9b763067ee19bcbe852be10ebcd267aea` |
| `MusicCover.Studio-0.2.6-arm64.zip` | 117,905,936 | `547b9c2f2d4b4d489250c2c749168ac56e9d1270776d7c0e0315eebb87aec922` |
| `MusicCover.Studio-0.2.6-x64.dmg` | 137,461,360 | `12e06dd0c1fd457b428defac3536091a760190559c5f2be33877e20eea84e3ed` |
| `MusicCover.Studio-0.2.6-x64.zip` | 122,058,039 | `785b29721f8cdd5154f3232d3e768009692a34b482b41c87a1c3d299b3c9451d` |
| `MusicCover.Studio-0.2.6-x64-setup.exe` | 121,992,471 | `6a1a82cb93390aa03e50fa73090276445b7b21302786a8d9a0c4f9f31fb5e0b7` |
| `MusicCover.Studio-0.2.6-x64-win.zip` | 154,073,838 | `2f7d245e41f689dbfd1fe462ff3f6f7ebf7b904819b4ee216756a7ef67b30512` |

> 校验示例（macOS）：`shasum -a 256 MusicCover.Studio-0.2.6-arm64.dmg`；Windows PowerShell：`Get-FileHash .\MusicCover.Studio-0.2.6-x64-setup.exe -Algorithm SHA256`。以上 6 项来自 GitHub Release v0.2.6 的附件元数据（已与下载校验核对）。
> **x64 macOS 与 Windows 产物由 CI 构建、未实机运行验证**；CI 附件与本地验证包 app 内容一致（dist `index-DdwVSkUr.js` / `style-CUjGkHIW.css` / index `ef538eb4…`、icon `876f3488…`、Info.plist 0.2.6），容器哈希因打包时间戳不同。**发布前本地验证包**（dmg `131,912,344 B`/`675a95b4…`、zip `117,897,519 B`/`8a25f041…`）已移出 `release/` 至 `/tmp/mc-obsolete-release-v026/` 作废，仅历史；**下载与校验以本页 CI 6 附件为准**。

### CI arm64 dmg 冒烟（发布后本机验证）

本机对 CI Release 的 `MusicCover.Studio-0.2.6-arm64.dmg`（**131,939,829 B**；sha256 `a915c4fde1f3552d78630eab13b90ee9b763067ee19bcbe852be10ebcd267aea`，与 GitHub Release digest 一致）与 `MusicCover.Studio-0.2.6-arm64.zip`（**117,905,936 B**；sha256 `547b9c2f2d4b4d489250c2c749168ac56e9d1270776d7c0e0315eebb87aec922`，=digest）做了发布后冒烟：下载→校验→DMG 只读挂载（app + `/Applications` 软链）→拷出 app→`--app-version`=`MusicCover Studio 0.2.6`；Info.plist 0.2.6 / Name=DisplayName=Executable=MusicCover Studio / bundleID `com.naiteiy.musiccover`；app 内 dist=`index-DdwVSkUr.js`（`0b3c4324…`；671,069 B）+`style-CUjGkHIW.css`（`0839c342…`；151,419 B）+index `ef538eb4…`=仓库冻结版；zip 解压→`MusicCover Studio 0.2.6`、dist 同 hash；`icon.icns`=`build/icon.icns`（`876f3488…`）；包内 `electron/main.js`、`electron/preload.js`、`backend/covers.py`/`bridge.py`/`rpc_server.py`/`separation.py`/`config.py`/`mixer.py`/`rvc.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；bundle `settings-language`=4、`settings-language-card`=1、`mc.uiLang`=1、`mc.langSync`=3、`LanguageSwitch`=1、`简体中文`=3、`English`=1；
`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；**默认 zh**：`state.version=0.2.6`、`settings.language=zh`、`<html lang>=zh-CN`、`mc.uiLang`=null、设置页 `settings-language-card` 存在、`settings-language`=zh、选项 `[简体中文, English]`、`设置 · MusicCover Studio`、7 路由 zh 无 JS 错误/无横滚；**切 English**（真实设置页 select→dispatch change）→`settings.json language=en`→刷新界面（脚本被 reload 中断属预期）；**重启同 user-data/data-dir 保持 EN**：`settings.language=en`、`<html lang>=en`、`mc.uiLang=en`、`Settings · MusicCover Studio`、select=en；**9 路由（首页/项目/新建/项目详情[分离+混音]/分离台/音色转换/人声训练/混音台/设置）CJK 残留=0**（allowlist：`简体中文`/品牌/技术名/用户数据 庐州月/宴宁/许嵩/心安之地/test01）；**1280 与 1440 均无横滚**；**EN 混音（真实 5 轨，庐州月）**：行高 122、左列 **192（1280 宽）/ 197（1440 宽）**、右列 **796/951**（波形内容 786/941）、`FX` 59×26 / `EQ` 34×26 / `Reset` 48×26（x 251/317/387→392；Reset 右缘 435/440 均在左列内、距边 4）、滑块 `min=-24/max=24/step=0.5/value=0`；**退出清理**：运行中 rpc PID 81753 消失、ours bundle rpc 无残留（`none`）。x64 dmg/zip、win setup/zip 仅 CI 构建与 Release 元数据静态核对（digest/bytes），**未实机运行**。

## 更新日志

### 新增

- **应用界面英文选项（i18n）**：默认简体中文；设置页新增「界面语言」卡片（`data-testid="settings-language-card"`）与下拉 `data-testid="settings-language"`（选项 `简体中文`/`English`，原生语言名不翻译）。切换语言 = 保存后端 `settings.language`（`workspace/settings.json`，其他设置 patch 不清掉；`backend/config.py` `normalize_language` 归一 `zh`/`en`，默认 `zh`，旧 settings.json 无 language → zh）→ 写入首屏缓存 `localStorage 'mc.uiLang'` → 刷新 renderer，模块级文案按新语言重建 → 立即生效；**重启保持**（仅后端 en 无缓存时 `syncLanguageFromSettings` 一次性 reload，`sessionStorage 'mc.langSync'` 防循环）；`<html lang>` 同步 `zh-CN`/`en`；页面/路由标题随语言。
- **i18n 架构与词典**：`web/src/lib/i18n.ts`：`t('中文源串', {vars})`（源串即 key；英文词典按区 `web/src/lib/locales/en/{common,projects,voice,mixer,tools,backend}.ts`，`t` 合并全部）；`tm(后端消息)` 先精确表、再 `backend.ts` 正则规则（变量/数字/路径模板，只命中中文），未知消息原样返回（缺译不破坏界面）；`hasCjk()` 供检查；`LANG_OPTIONS`。
- **翻译范围**：模板可见文本（标题/副标题/说明/按钮/标签/空态/提示/徽标/步骤/图例/`<option>`）、属性（`title`/`aria-label`/`placeholder`/`alt`/组件 props）、脚本可见字符串（toast/确认框/错误/校验/禁用原因/空态/派生标签/动态拼接）；页面覆盖：首页/项目列表/新建项目/项目详情三阶段（分离/音色/混音）/工具四页（分离台/音色转换/人声训练/混音台）/设置/顶栏与任务中心/模型库/导入模型弹窗/删除确认/提示与错误。
- **后端可见消息英译**：`web/src/lib/locales/en/backend.ts`（282 条正则规则 + 精确表）覆盖 job stage/message/error、引擎/依赖/安装/下载状态、常见 RuntimeError 校验等；`docs/I18N_BACKEND.md`（13,731 B）记录范围/覆盖/规则/已知未译/证据；原始长日志（`job.log` 行）可保留中文。
- **覆盖率检查**：`scripts/check_i18n.py`（忽略注释与 `locales/en/*`；允许 `简体中文` 原生语言名）报告未包裹 `t()`/`tm()` 的中文界面串；冻结前 **unwrapped CJK = 0**。
- **一致术语表**（`docs/I18N.md` §5）：首页/项目/新建项目 = Home / Projects / New project；分离/音色/混音/导出 = Separate / Voice / Mixer / Export；分离台/音色转换/人声训练/混音台 = Separator / Voice conversion / Voice training / Mixer；原唱/伴奏/人声 = Original song / Accompaniment / Vocals；源人声/转换轨 = Source vocal / Converted track；模型库/模型 = Model library / Model；试听/保存点/设为当前 = Audition / Checkpoint / Set as current；响度/主音量 = Volume / Master volume；特效/重置 = FX / Reset；透亮度/干湿度/声像 = Brightness / Dry-wet / Pan；静音/独奏/试听 = Mute / Solo / Preview；10 段均衡器/EQ = 10-band EQ / EQ；预设/恢复默认 = Preset / Restore defaults；削波/硬限幅 = Clipping / Hard limit；设置/运行环境/引擎 = Settings / Runtime / Engines；依赖/缺失依赖 = Dependencies / Missing dependencies；一键下载缺失依赖 = Download missing dependencies；安装/修复运行环境 = Install / Repair runtime；工作区/临时项目 = Workspace / Temporary project；任务/任务中心 = Jobs / Job center；自然（少电音）= Natural (less robotic)；清晰（去闷）= Clear (de-muffle)。

### 改进

- **英文界面完整性与布局**：EN 下 9 条路由界面 **CJK 残留=0**（允许 `简体中文`、品牌/技术名、用户数据/日志）；**1280 与 1440 均无横滚**；英文文案较长时仍保持布局：混音台左列 **192/197**、波形 **786/941**，`FX` 59×26 / `EQ` 34×26 / `Reset` 48×26（`Reset` 靠右、距列边 4）、行高 122、Master 同高；项目页头部/卡片操作行、设置页语言卡片、模型库、导入模型弹窗、工具四页、任务中心/确认框/toast 1280/1440 不溢出/不重叠。
- **中英来回切换**：QA EN E2E 覆盖 `zh_default → switch_en(reload) → en_main → switch_zh(reload) → zh_after → empty_en → setup_en` 全过；切回中文恢复；默认 zh 下现有中文流程/既有测试不回归。
- **后端消息与状态**：英文模式下进度条标题/阶段/错误/引擎与依赖状态/一键下载提示等高频可见消息英文（`tm()`）；后端语言设置 `language` 持久化、混合 patch 保留、非法值归一 zh。
- **继续保留 v0.2.5 改进**：混音台左列再收窄（192/197；波形 786/941；`≤1120`/`≤900` 适配）；音量/主音量滑块对称 **-24…+24 dB、0 dB 居中**（中点填充、0 dB 中心刻度、`-24`/`+24` 端点、`0.0/+24.0/-24.0 dB`、+24 dB 削波提示/硬限幅 ±1）；专辑封面（内嵌封面提取/`project.source.cover`/`project_cover` RPC/`project-cover` 84×84/无封面不渲染/不联网）；项目页按钮布局（ProjectCard 去浮动删除、`pd-actions` gap/分隔/`flex-wrap`）；混音台左列 4 行（head/meta/音量行/操作行；Master 同高+导出摘要；展开特效约 +100；EQ 浮层 880×389）；10 段图示 EQ、进度合并、Master 上移、`de_muffle`、底栏精简、Issue #1 安装含模型/国内镜像/重试续传、波形拖动、透亮度/干湿度等。

### 修复

- **应用页面缺少英文选项**（用户要求「应用页面提供英文选项」）：v0.2.6 已支持简体中文/English 切换、保存与重启保持；默认仍简体中文。
- **英文模式下界面/状态文案残留**：通过源串即 key + 6 词典 + 后端精确表/282 规则 + `check_i18n.py` 清零；QA EN E2E 167/167、EN 扫描 35 项 0 CJK、EN 真实导出 WAV 有效（+24 dB/主音量 0）。
- **继续保留 v0.2.5/v0.2.4 的修复**：专辑封面缺失（导入时读取内嵌封面并在项目流程头部展示；无内嵌不展示/不阻塞导入/不联网）；项目页删除按钮与格式徽标/其它按钮重叠（ProjectCard 删除仅底部操作行、头部按钮分组/分隔/换行）；混音台左列按钮过挤（3→4 行 + 滑块对称 ±24、0 dB 居中）；v0.2.3 Release Contributors 数字误识别已修（发布说明去数字 @ 提及 + `gh release edit`；本更新日志**无数字 @ 提及**）；Issue #1（安装/修复运行环境含模型约 1.5 GB、失败不中止安装可重试、镜像回退/续传/一键下载）继续保留。

### 兼容与升级

- 从 **v0.2.5（已发布）** 升级：直接使用 v0.2.6 Release 附件；默认仍简体中文，界面/流程/数据不变；`settings.language` 默认 `zh`，旧 `settings.json` 无 language 字段 → zh；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- 切换 English 会保存 `settings.language=en` 并刷新界面；重启保持；切回 `简体中文` 恢复中文。项目/模型/训练数据/导出文件不因语言变化；**用户数据**（项目名/歌名/歌手/模型名/文件名/路径/日志原文）保持原样不翻译；品牌/技术名（`MusicCover Studio`、`UVR`、`RVC`、`Applio`、`FFmpeg`、`ncmdump`、`sherpa-onnx`、`hf-mirror`、`ModelScope`、`HuggingFace`、`ContentVec`、`rmvpe`/`fcpe`、`f0G40k`/`f0D40k`、`swift` 等）不译。
- 旧项目/旧工具输出/旧 API 调用行为不变；`export_mix` 返回结构不变；未改数据格式/打包配置/安装脚本；版本为 `0.2.6`。
- 混音台/滑块/封面/按钮等边界与 v0.2.5 相同（±24 dB 大幅提升可能削波；封面仅内嵌不联网；旧 `-60…+6` 项目按新范围 clamp）。

### 安装与首次配置

（与 v0.2.5/v0.2.3 相同，详见 [docs/INSTALL.md](INSTALL.md) 与 [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)：安装包不含运行环境与模型；**v0.2.3 起「安装/修复运行环境」会自动下载缺失模型约 1.5 GB**，失败不中止安装、可「设置 → 缺失依赖」一键重试；`userData` 位置与清理不变。**语言切换**：设置 → 界面语言 → English / 简体中文（自动保存并刷新；重启保持）。）

### 已知限制与未验证项

- **实机验证范围**：仅 **macOS arm64** 实机验证；**x64 macOS 与 Windows 为 CI 构建、未实机运行**；Windows/Linux/Intel Mac 实机、空机器完整联网首装未验证；安装包**未签名/未公证**；无自动更新。
- **英文模式范围/残留**：仅支持简体中文/English（无其他语言）；原始长日志（`job.log` 行）可能保留中文；用户数据/项目名/文件名/模型名/品牌/技术名不翻译；未覆盖的稀有错误/动态拼接可能回退中文（`tm()` 未知消息原样返回），以 QA §0.3h/§0.3i 残留清单为准；英文文案较长，1280/1440 已验、极窄窗口非本轮验收范围。
- **截图 41 张（01–41）**：新增 `36`–`41`（英文界面：设置/首页/项目/混音/工具等）；重拍 `11`（含语言卡）、`12`（0.2.6 包首启）、`13`、`21` 及 01–09/15–16/17–18/22–28/30；沿用 `19/20/29/31/32`（`31` 为 v0.2.5 旧图：设置页警告态未含新语言卡片；`v023c` 未重跑，详见 QA §0.3h）；`36`–`41` 中 `37/39/40` 显示真实环境横幅 `Runtime is not fully ready — Multi-vocal separation models missing …`（v026 工作区未 seed diarization 模型；EN 文案，非残留）。
- 混音台左列 192/197、滑块 ±24/0 居中、专辑封面/项目页按钮/4 行、10 段 EQ/去闷/安装含模型等边界与 v0.2.5 相同；去电音/多人声/训练等边界与 v0.2.3 相同。
- **验证与测试证据（v0.2.6）**：QA v0.2.6 终稿（`docs/QA_REPORT.md` **§0.3h 331,733 B/16:23:30 + §0.3i 发布验收 344,722 B/16:51:54**；§0.3g/§0.3f/§0.3d 保留）：`ui_electron_report.json` **955,915 B/16:51:41**（`published_version=v0.2.6`、`release_v0_2_6_published`、`ci.v0_2_6`）：**1352 checks / 0 failed / 0 errors / 41 图 / shot_quality 37/41**（v0.2.5 基线 1189 − legacy flow 68 + v0.2.6 增量 231；`published_version=v0.2.5`、`v0_2_6_local_candidate`）；`qa_timings.json` 55,944 B/16:51:41；**EN E2E（冻结 dist 重跑）`v0.2.6-*` 167/167 全 PASS、0 JS errors**；EN 扫描 35 项 0 CJK；EN 真实导出 WAV 有效（+24 dB/主音量 0）；布局 1440/1280 全过；`zh_default→switch_en(reload)→en_main→switch_zh(reload)→zh_after→empty_en→setup_en` 全过；静态 12/12（UI 1604 / backend 215 + 282 rules、strict 89.2%）；language 5/5；中文回归 `v022_flow/layout/interact` + v023/v024/v025/desktop/packaged（0.2.6 包 4.33+10.31s）+ `test_packaging` 13/13（19.64s）+ 后端全套（`v02_backend` 7/7 135.7s、`test_mixer` 23/23、`test_pipeline --skip-uvr` 191 passed/7 skipped）全 PASS；`docs/I18N_BACKEND.md` 282 rules；**截图 41 张**：新增 `36`–`41`（英文界面：设置/首页/项目/混音/工具等）；重拍 `11`（含语言卡 391,125 B/16:16）、`12`（0.2.6 包首启 216,957 B/16:19）、`13`（2,535,908 B/16:22）、`21`（302,973 B/16:22）及 01–09/15–16/17–18/22–28/30；沿用 `19/20/29/31/32`（`31` 为 v0.2.5 旧图：设置页警告态未含新语言卡片；`v023c` 未重跑，详见 QA §0.3h）；`36`=427,727B/16:19、`37`=363,551B/16:20、`38`=370,624B/16:19、`39`=392,485B/16:19、`40`=404,301B/16:19、`41`=357,584B/16:21；`33`=179,121B、`34`=363,408B、`35`=389,512B/16:13、`02`=170,415B、`14`=312,341B；说明：`36–41` 中 `37/39/40` 可见真实环境横幅 `Runtime is not fully ready — Multi-vocal separation models missing (speaker segmentation model, speaker embedding model) …`（v026 工作区未 seed diarization 模型；EN 文案非残留）；**QA 发布验收 §0.3i**：独立下载 arm64 dmg+zip（`a915c4fd…`/`547b9c2f…`=digest）→挂载/解压→`--app-version`=MusicCover Studio 0.2.6→dist `DdwVSkUr`/`CUjGkHIW`/`ef538eb4…`=冻结版→icon `876f3488…`→包内 6 文件同 repo→zip dist `0b3c4324…`；Release body=更新日志 **13,720 字符/≈90 行（strip 89 行）**（`Refs #1`、6 SHA、无 @/无 Closes/Fixes）；Release 页 `Contributors` 仅 body 正文 1 次、无 Contributors 区块/user-mention/1280/1440 用户链接；issue #1 OPEN/comments 2；`release/` 空、旧本地包 `/tmp/mc-obsolete-release-v026/`；**devmgr 独立复核/REVIEW 第十二部分（发布附录）见 `docs/REVIEW.md`**。

### 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [English README](README.en.md) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md) · [界面英文（I18N）](I18N.md) · [后端消息英译（I18N_BACKEND）](I18N_BACKEND.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.6](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6)（**当前已发布版本**） · [v0.2.5 更新日志](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.5.md)（上一版本） · [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。

---

*发布信息：MusicCover Studio v0.2.6 于 2026-12-30 发布（tag `v0.2.6` → `e72fb89`；CI run 52712337146；Release 6 附件；Latest / 非 draft / 非 prerelease）；关联 issue #1（`Refs #1`，不自动关闭，待反馈后由维护者关闭）。*
