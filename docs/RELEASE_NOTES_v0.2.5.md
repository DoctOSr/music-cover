# MusicCover Studio v0.2.5 更新日志（2026-12-30）

> ✅ **已发布 v0.2.5（2026-12-30）**：GitHub Release → **https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5**；tag `v0.2.5` → `709bd58`；CI run **52660737328**（https://github.com/Naiteiy/music-cover/actions/runs/52660737328；macOS 5m48s + Windows 2m52s + Publish 1m12s，全绿）；Release 状态：**Latest / 非 draft / 非 prerelease**，发布时间 **2026-12-30T02:18:47Z（本地 2026-12-30 10:18:47 +08:00）**；**6 个 CI 附件**（macOS arm64/x64 dmg+zip、Windows x64 setup.exe+zip；bytes/SHA-256 见下）。
>
> **关联 GitHub issue #1**：v0.2.3 已修复的「安装/修复运行环境含模型 + 下载鲁棒性/国内镜像」在 v0.2.5 继续保留；本次发布说明/提交仍写 **`Refs #1`（不自动关闭 issue）**，issue 保持 **open**，待反馈者验证后由维护者关闭（**不写 Fixes/Closes**）。
>
> **本版本包含 v0.2.5 + v0.2.4 的全部改动**（v0.2.4 为未发布的本地候选，已并入 v0.2.5；旧 v0.2.4 本地包作废，仅历史）。上一已发布版本为 **v0.2.3**（2026-12-29；Release v0.2.3 6 附件保留为历史）。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.5 聚焦用户试用反馈的三件事：**混音台左侧列更窄、波形更长**；**音量/主音量滑块改为对称 -24…+24 dB 且 0 dB 默认居中**（一半负、一半正，想推大音量有充足余量，并带中点填充与 0 dB 中心刻度）；**专辑封面**（导入时读取歌曲内嵌封面，项目流程头部展示；取不到就不显示）；以及**项目页按钮/混音台左列布局整理**。核心能力与 v0.2.3 一致（10 段图示 EQ 面板、进度合并、Master 上移、`de_muffle`、底栏精简、Issue #1 安装含模型/下载鲁棒性/国内镜像、波形拖动、透亮度/干湿度等）。

## 下载与校验（GitHub Release v0.2.5 的 6 个 CI 附件）

> 由 GitHub Actions 在 tag `v0.2.5` 上构建并发布：[运行记录 52660737328](https://github.com/Naiteiy/music-cover/actions/runs/52660737328)（macOS 5m48s + Windows 2m52s + Publish 1m12s，全绿）；tag `v0.2.5` → `709bd58`；Release 发布时间 2026-12-30T02:18:47Z（本地 2026-12-30 10:18:47 +08:00）。GitHub 附件名以点代空格（本地构建产物为 `MusicCover Studio-…`）。

| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.5-arm64.dmg` | 131,837,718 | `da4100717d226900a576a4aeab71d864c48ced58dd4879dfb2628fbc26e4e026` |
| `MusicCover.Studio-0.2.5-arm64.zip` | 117,835,576 | `95cea69a6d73f9ff5a032d05bea458b682ae184ab0e63ffc59c61d3b90232c4c` |
| `MusicCover.Studio-0.2.5-x64.dmg` | 137,371,369 | `8c3b0416b343a909217d310a025739d0f29eeab4396199c71171ee58ae523b34` |
| `MusicCover.Studio-0.2.5-x64.zip` | 121,987,679 | `c38d35d46c2578775517d9da185ed5dee0fd259df74b05e6538e9548dd7148c8` |
| `MusicCover.Studio-0.2.5-x64-setup.exe` | 121,948,626 | `fc8978934361c6ee32d2396ceeb475e4149b1dd592e5dab1d5604e0c4183980f` |
| `MusicCover.Studio-0.2.5-x64-win.zip` | 154,003,555 | `9e117efcf46af31b9d676a9f19a8356a765fefdbe41c95218e5b1e35692a6632` |

> 校验示例（macOS）：`shasum -a 256 MusicCover.Studio-0.2.5-arm64.dmg`；Windows PowerShell：`Get-FileHash .\MusicCover.Studio-0.2.5-x64-setup.exe -Algorithm SHA256`。以上 6 项来自 GitHub Release v0.2.5 的附件元数据（已与下载校验核对）。
> **x64 macOS 与 Windows 产物由 CI 构建、未实机运行验证**；CI 附件与本地验证包 app 内容一致（dist `index-By9gFPof.js` / `style-BKblF6Mf.css`、index `bd00969d…`、icon `876f3488…`、Info.plist 0.2.5），容器哈希因打包时间戳不同。本地验证包（dmg `131,854,069 B`/`080dfe03…`、zip `117,832,576 B`/`eacfbb3f…`）仅本地验证/历史，**下载与校验以本页 CI 6 附件为准**。

### CI arm64 dmg 冒烟（发布后本机验证）

本机对 CI Release 的 `MusicCover.Studio-0.2.5-arm64.dmg`（**131,837,718 B**；sha256 `da4100717d226900a576a4aeab71d864c48ced58dd4879dfb2628fbc26e4e026`，与 GitHub Release digest 一致）与 `MusicCover.Studio-0.2.5-arm64.zip`（**117,835,576 B**；sha256 `95cea69a6d73f9ff5a032d05bea458b682ae184ab0e63ffc59c61d3b90232c4c`，=digest）做了发布后冒烟：下载→校验→DMG 只读挂载成功（含 app + `/Applications` 软链）→拷出 app→`--app-version`=`MusicCover Studio 0.2.5`；Info.plist 0.2.5 / Name=DisplayName=Executable=MusicCover Studio / bundleID `com.naiteiy.musiccover`；app 内 dist=`index-By9gFPof.js`（`49bc2798…`；455,263 B）+`style-BKblF6Mf.css`（`cbd399a8…`；150,894 B）+index `bd00969d…`=仓库冻结版；zip 解压→`MusicCover Studio 0.2.5`、dist 同 hash；`icon.icns`=`build/icon.icns`（`876f3488…`）；包内 `electron/main.js`、`electron/preload.js`、`backend/covers.py`/`bridge.py`/`rpc_server.py`/`separation.py`/`config.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；bundle `vol-zero-tick`=4、`vol-end`=8、`mixer-clip-hint`=1、`fill-lo`=2、`fill-hi`=2、`v0.2.5`=1、`project-cover`=1、`project_cover`=3、`master-summary`=1、`pc-del`=0、旧 `min="-60"`=0；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI（1280×800）：7 路由无 JS 错误/无横向溢出、`get_state().version=0.2.5`、`appName/menuFirstLabel=MusicCover Studio`、`zoomFactor=1`；**真实 5 轨（庐州月副本）**：左列 `.tr-left` **192（1280 宽）/ 197（1440 宽）**、波形内容（skeleton/canvas）**786（1280 宽）/ 941（1440 宽）**（`.tr-right` 列 796/951）；5 轨行高 **122**/Master **122**；`特效` 67×26 / `EQ` 34×26 / `重置` 40×26 无重叠/无截断/`fxEdgeGap=4`；5 轨+Master 滑块 `-24/24/0.5/0`、`0.0 dB`、fill 50/50、`vol-zero-tick`×6、端点 `-24/+24`；+24→`+24.0 dB`/fill 50→100/`mixer-clip-hint` 出现（+12 无、+13 有、回 0 消失）；-24→`-24.0 dB`/fill 0→50；回 0→`0.0 dB`/50/50；`master-summary`「导出格式 WAV·参与导出 2 / 5 条 保存至 项目 exports」；无横滚；退出清理无 rpc 残留（`new_rpc_after_exit=[]`）。x64 dmg/zip / win setup/zip 仅 CI 构建与 Release 元数据静态核对（digest/bytes），**未实机运行**。

## 更新日志

### 新增

- **专辑封面（导入时提取内嵌封面，项目流程头部展示）**——`ProjectDetailPage` 头部（分离/音色/混音三阶段共用）显示圆角专辑封面（约 84×84、`object-fit: cover`，`data-testid="project-cover"`、`alt="专辑封面"`，替换原渐变音乐图标占位）；**无封面不渲染任何占位/元素**，加载失败隐藏，不影响头部按钮/进度条；1440/1280 不重叠/不溢出；mock 带封面示例（`?cover=1`）。项目列表卡片本轮不强制显示封面。
- **内嵌封面提取与存储**：MP3 ID3v2 `APIC`/`PIC`（front cover type 3 优先、type 0 回退）、FLAC `PICTURE`（type 3 优先）、M4A/MP4 `covr`、NCM 解密后内嵌封面；可选 ffmpeg 回退（仅当系统 ffmpeg 可用且纯解析未取到）；上限约 8 MB + magic 校验（JPEG/PNG/WebP）；**失败/无封面不报错、不阻塞导入**；存 `workspace/projects/<pid>/cover.<jpg|png|webp>`，成功时 `project.source.cover`（相对项目目录）；不写入 `original/`/`stems/`；删除项目随目录清理、失败不留半成品。
- **按需封面 RPC**：新增可选 `project_cover(project_id)` → `{data_url, mime, size}`（无封面 `{data_url: null, mime: ""}`）；校验项目存在/封面在项目目录内/mime 合法；**不把 base64 塞进 `get_state`/`get_project`**；bridge/mock 同步；错误可忽略（不弹错）；旧客户端不用即无影响。
- **混音台音轨左列 4 行**（`head` 色点+音色名+M/S/试听/删除；`meta` 子标题+kind/状态徽标；`音量行` 响度+range+dB 值；`操作行` `特效`+`EQ`+`重置`）：按钮高约 26px、字号 11px、内边距 8–10px、间距 6–8px、`重置` 靠右；行高约 **122px**（4 行+间距+padding）；**Master 行对齐同高**（第 1–3 行同结构，第 4 行显示导出摘要 `导出格式 WAV · 参与导出 N/M 条 · 保存至 …`）；展开特效约 +100px（`fx-panel` 不变）；EQ 浮层仍 880×389 不改行高；5 轨纵向滚动、无横滚。
- **0 dB 中心刻度与对称中点填充**：音量/主音量滑块轨道 50% 处显示 0 dB 中心刻度（细线，thumb 居中时被覆盖、移动后可见）；从 0 dB 中心到当前滑块位置高亮（正向向右、负向向左），其余轨道灰；端点标注 `-24` / `+24`。
- **削波提示**：任一轨或主音量 > +12 dB 时显示 `mixer-clip-hint`（`响度 / 主音量已大幅提升（> +12 dB），可能削波：导出时后端会硬限幅 ±1 并在日志告警；建议先试听，必要时降低推子或主音量。范围 -24…+24 dB（0 dB 居中；+24 dB ≈ 15.85×，-24 dB ≈ 0.063×）`）；静态说明同步。

### 改进

- **混音台左列再收窄、波形更长**：`.tr-main` 第一列 `clamp(232px, 21%, 268px)` → **`clamp(192px, 17%, 212px)`**（1280 宽≈**192px** / 1440 宽≈**197px**）；`≤1120px` 为 `clamp(184px, 22%, 204px)`，`≤900px` 仍单列；列 gap 保持 10（`≤1120` 为 8）。右侧波形内容约 **786px（1280 宽）/ 941px（1440 宽）**（原 746/895）；行高 122、4 行结构、Master 同宽不变；192px 内 4 行不溢出/不换行/不裁关键值，按钮 rect 互不重叠、距列边 ≥4px；`data-testid`/aria/交互/EQ 面板/FX 展开不变。
- **音量滑块对称 -24…+24 dB、0 dB 居中（默认）**：每轨「响度」与 Master「主音量」统一 `min=-24, max=24, step=0.5`、默认 0 dB、thumb 位于正中；`data-testid=mixer-volume`/`master-volume` 的 `min/max/step/value` 同步；`mixer-engine` `GAIN_MIN=-24, GAIN_MAX=24`（`setGainDb`/`setMasterGainDb` clamp）；`gainFill`/电平表映射 `(db+24)/48`；后端 `GAIN_LIMIT_DB=(-80, 24)` 已接受 +24（未改；payload/log/导出/削波均已验证）；dB 值显示 `0.0 dB` / `+24.0 dB` / `-24.0 dB`；`title`/aria 说明 `-24…+24 dB（0 dB 居中）`；移除界面/当前文档/测试中的旧 `-60…+6 dB` 范围文案（历史注记保留）。
- **项目页按钮布局**：`ProjectCard` 移除封面右上浮动删除图标（与 `MP3` 等格式徽标重叠）；删除只在底部操作行保留（`打开项目` / `删除` / `下一步`）；格式徽标与封面图标左右分布不重叠；按钮/文字间距 ≥6px（实测操作行 gap 7）；compact 卡（首页最近项目）无操作行/无浮动删除。`ProjectDetailPage` 头部 `pd-actions`：gap ≥8px（实测 8/8/23）、分组清晰、删除与其它按钮用分隔线（`pd-actions-sep`）区分、`flex-wrap` 允许换行；长项目名、1280/1440 下按钮之间/与标题/进度条不重叠；保留 `在文件夹中显示 / 去混音台 / 导出 / 删除` 与现有 testid/title/aria。
- **专辑封面与既有能力协同**：切分离/音色/混音阶段封面保持；与 10 段 EQ、进度合并、Master 上移、`de_muffle`、底栏精简、波形拖动、透亮度/干湿度共存（未回归）。

### 修复

- **专辑封面缺失**（用户反馈「添加歌曲专辑封面」）：现在导入歌曲时默认读取内嵌封面并在项目流程头部展示；无内嵌封面（Ogg/WAV/部分 MP3）不显示占位、不阻塞导入；不联网抓取；损坏/伪造/过大忽略。
- **项目页删除按钮与格式徽标/其它按钮重叠**（用户反馈）：ProjectCard 删除仅保留在底部操作行；头部按钮分组/分隔/可换行；1280/1440 不重叠不溢出。
- **混音台左列按钮过于紧凑**（用户反馈）：3 行改 4 行（音量行只留 `响度`+range+dB 值；`特效`/`EQ`/`重置` 独立操作行）；行高约 122px、Master 同高；滑块对称 ±24 dB、0 dB 居中，提升空间充足。
- **v0.2.3 Release Contributors 数字误识别**（发布记录修复，非 v0.2.4/v0.2.5 代码）：GitHub Release 的 Contributors 取自说明中的数字 @ 提及；已改写 v0.2.2/v0.2.3 发布说明（去除数字 @ 提及）并 `gh release edit`；本更新日志**不含任何数字 @ 提及**，避免 Contributors 再出现非贡献者条目。属文档/发布记录修复，不影响产物。
- **Issue #1（v0.2.3 已修复，v0.2.5 继续保留）**：「安装/修复运行环境」默认同时下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）；模型下载失败**不中止安装**（warn/Warning 继续、退出码 0；`MODELS_STATE="未全部完成（可在应用「设置 → 缺失依赖」一键重试）"`）；设置页提示框「一键下载缺失依赖」；`downloads.py` 重试（首试+3 次、退避 0.5/1/2s、60s 超时）+ `.part`/Range 断点续传 + 大小校验；`rvc.py` 预训练 URL 顺序 `hf-mirror → ModelScope → HuggingFace`；`swift.onnx` 可选不再拖累必需下载。详见 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md) §6 与 [ISSUE1_FIX.md](ISSUE1_FIX.md)。

### 兼容与升级

- 从 **v0.2.3（已发布）** 升级：下载安装 v0.2.5 Release 附件即可；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- **增益范围变化**：滑块由旧 `-60…+6 dB` 改为 `-24…+24 dB`（0 dB 居中）；**默认 0 dB 输出逐位一致**；旧项目/设置若存有旧范围增益，读取时按新范围 clamp 到 `-24…+24`（低于 -24 的旧负增益夹到 -24 dB，需要更低音量请用轨道 M/S）。
- **专辑封面**：旧项目（无 `source.cover`）不显示封面、无需迁移；历史项目不自动补封面（v0.2.5 范围为导入时提取；如需可重新导入）；`project_cover` 为新增可选 RPC。
- v0.2.4 本地候选**未单独发布、已作废**（其全部改动已包含在 v0.2.5）；v0.2.4 本地包已移出 `release/`（`/tmp/mc-obsolete-release-v024/`，仅历史）；v0.2.3 已发布记录保留。
- 本轮**未改**数据格式/打包配置/安装脚本；旧项目/旧工具输出/旧 API 调用（不带新字段）行为不变；`export_mix` 返回结构不变；版本为 `0.2.5`。

### 安装与首次配置

（与 v0.2.3 相同，详见 [docs/INSTALL.md](INSTALL.md) 与 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)：安装包不含运行环境与模型；**v0.2.3 起「安装/修复运行环境」会自动下载缺失模型约 1.5 GB**，失败不中止安装、可「设置 → 缺失依赖」一键重试；`userData` 位置与清理不变。首次启动请按引导安装运行环境；未签名/未公证时按 INSTALL 的首次打开说明操作。）

### 已知限制与未验证项

- **实机验证范围**：仅 **macOS arm64** 实机验证；**x64 macOS 与 Windows 为 CI 构建、未实机运行**；Windows/Linux/Intel Mac 实机、空机器完整联网首装未验证；安装包**未签名/未公证**；无自动更新。
- **音量滑块 / 削波**：-24…+24 dB 为对称范围；**大幅提升（尤其接近 +24 dB）可能削波**，后端保留硬限幅 ±1 与告警；默认 0 dB 导出逐位一致；+24 dB ≈15.85×、-24 dB≈0.063×；旧范围 `-60…+6` 项目按新范围 clamp；建议逐步调整并以导出复核。
- **左列宽度**：v0.2.5 左列约 192px（1280 宽）/197px（1440 宽）；音色名/子标题以省略号+`title` 展示；`≤1120px` 使用 `clamp(184px, 22%, 204px)`、`≤900px` 单列；更窄窗口非本轮主要验收宽度。
- **专辑封面边界**：仅内嵌封面（MP3 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后内嵌；可选 ffmpeg 回退）；**不联网抓取**；无内嵌封面（Ogg/WAV 等）不展示；>约 8 MB 或损坏/伪造/不支持格式 → 忽略（不阻塞导入）；历史项目不自动补封面；项目列表卡片本轮不强制显示封面。
- 去电音/多人声/训练等边界与 v0.2.3 相同；完整风险/证据见 [docs/QA_REPORT.md](QA_REPORT.md) §0.3f 与 [docs/REVIEW.md](REVIEW.md) 第十部分（v0.2.5）。
- **验证与测试证据（v0.2.5）**：QA v0.2.5 终稿（`docs/QA_REPORT.md` §0.3f，**292,746 B/09:29:32**，含 09:29 addendum）；`ui_electron_report.json` **774,436 B/09:29:32 / 1189 checks / 0 failed / 0 errors / 35 图 / shot_quality 31/35**；`qa_timings.json` 38,562 B；`v025` **PASS**（80.25s，8 次真实导出 + Python RMS/削波分析）；`flow`/`layout`/`interact`/`v023`/`v024`/`desktop`/`packaged` 全 PASS；`test_packaging` **13/13**（20.528s）；`test_v025_gain_indep_qa` 6/6（4.588s）、`test_mixer` 23/23（80.507s）、`test_v023_eq` 7/7、`test_covers_v024` 11/11、`v02_*`、`test_scripts` 9/9、`test_state` 5/5（0.859s）、`test_downloads_v023` 14/14、`test_v02_backend` 7/7（170.754s）、`v02_visual` 7/7、`test_v021_assets` 5/5、`test_pipeline --skip-uvr` 191 passed / 7 skipped；真实导出：+24 dB → `exports/mix_20261230_091054.wav`（日志 `增益 +24.0 dB`；峰值 14.139 / 14,148,959 采样削波告警，硬限幅 ±1、导出成功）、全 0 dB → `exports/mix_20261230_091057.wav`（`增益 +0.0 dB`/`主增益 +0.0 dB`；默认混音峰值 1.284 → 661 采样自然告警，既有行为）；frontend mock **70** + 真实 Electron **40** PASS；**devmgr 独立复核**：dmg/zip/app 内 dist/关键文件同 repo/plist/`--app-version` 0.2.5/icon/bundle markers/`--print-runtime --no-python`/firstrun 13/13/`test_packaging` 独立 13/13（23.331s）；`docs/REVIEW.md` 第十部分已签（v0.2.5 本地候选；发布后 CI 验收见 §0.3g）；**截图 35 张**：新增 `35-mixer-volume-center.png`（389,968 B/09:21，1440：Master 0 dB 居中、伴奏 +24、人声 -24、test01 +12、中心刻度/±24 端点/削波提示）；33=178,923 B/09:14、34=364,013 B/09:15、02=361,284 B/09:14、12=216,920 B/09:19、13=907,372 B/09:15、21=151,874 B/09:16 等重拍；沿用 15/18/19/20/29/31/32（详见 QA §0.3f.4）。

### 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.5](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.5)（**当前已发布版本**） · [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)（上一版本） · [v0.2.4 本地候选（已作废/历史）](RELEASE_NOTES_v0.2.4.md) · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。

---

*发布信息：MusicCover Studio v0.2.5 于 2026-12-30 发布（tag `v0.2.5` → `709bd58`；CI run 52660737328；Release 6 附件；Latest / 非 draft / 非 prerelease）；关联 issue #1（`Refs #1`，不自动关闭，待反馈后由维护者关闭）。*
