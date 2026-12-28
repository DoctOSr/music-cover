# MusicCover Studio v0.2.3（未发布 · 本地候选）

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。GitHub `main` 仍为 `dbc3c0d`（v0.2.2 收尾）、tag 最新为 `v0.2.2`（`be582dd`）、**Release 最新为 v0.2.2**（2026-12-28T15:13:57Z）。本文件是**本地候选草稿**，不构成发布说明；v0.2.3 **没有** GitHub 下载、CI 构建或 Release 附件。已发布版下载与校验请仍以 [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md) 与 [Releases 页面](https://github.com/Naiteiy/music-cover/releases/latest)（v0.2.2）为准。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.3 是按用户试用反馈做的**本地候选增量**：项目页进度合并成一条可点击的阶段进度；混音台主音量上移到顶部；每轨新增 3 段高级 EQ 与「清晰去闷」预设；转换阶段新增「清晰人声（去闷/提亮，实验性）」`de_muffle` 与「清晰（去闷）」预设；底栏摘要精简为 ≤3 关键项。核心能力与已发布的 v0.2.2 一致（Electron 桌面 + Logic Pro 风格、项目/工具双主线、UVR 分离清洗、RVC 换声/导入模型、去电音、横向轨道行混音台、波形拖动、透亮度/干湿度、子页签+底栏+等高卡片）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 GitHub Release / 无 CI 产物 / 无下载链接**；以下为本地 `npm run dist:mac` 构建与冒烟记录，**仅供本地验证**，不作为正式发布包分发。旧 v0.2.2 本地包已清出；`release/` 仅保留 v0.2.3 本地包（已 gitignore）。

| 本地候选产物（`release/`） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.3-arm64.dmg` | 131,821,533 B / 126 MiB | `81d0926651726a2b6ae916e38ac76dc91a34f7962cd7187e9d501d2f961dab21` |
| `MusicCover Studio-0.2.3-arm64.zip` | 117,785,528 B / 112 MiB | `879e34f0aed19605744203e70fcab9761472496d2f5b17fefaaf2efb38136a4c` |
| `release/mac-arm64/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-C9rf-quE.js` + `style-BJVYUMVb.css`（与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.3 / MusicCover Studio |

- **本地候选构建信息**：main 基线 `dbc3c0d`（v0.2.2）+ 本地 v0.2.3 工作区改动（未提交；本地 commit 由 lead 统一）；frontend 冻结 dist `index-C9rf-quE.js` / `style-BJVYUMVb.css`（`ab789826fd35e0ce04f7e058434867dae2d95ce5d06be1653a734d4c578fe31b`）；`2026-12-28 23:39–23:41` 本地 `npm run dist:mac`（2026-12-28 23:39–23:41；build:web 复现冻结 dist → zip → `scripts/make_dmg.sh`/hdiutil，`hdiutil verify` 通过）。
- **本地冒烟**：DMG 只读挂载→拷出 app→`--app-version`=`MusicCover Studio 0.2.3`；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；zip 解压→`MusicCover Studio 0.2.3`；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI@1280×800：7 路由无 JS 错误/无横向溢出；`get_state().version=0.2.3`；`info()`：appName=`MusicCover Studio`、appVersion=0.2.3、packaged=true、menuFirstLabel=`MusicCover Studio`、zoomFactor=1、inner=1280×800；**底栏精简/几何**：`--actionbar-h=68px`、barH=68、主按钮 42、次按钮 36、摘要 24px 单行且 ≤3 关键项（新建：原唱/项目/自动分离；分离：选项/已有 0 条分轨/待导入；Voice：源/音色/去电音+清晰人声；训练：素材/模型/60 轮）、page-wrap 底部 108px、barBottom=800；app 内 dist=`index-C9rf-quE.js`+`style-BJVYUMVb.css` 与仓库同 hash；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.3；bundle 含 `stage-step-*`/`mixer-eq-low`/`mixer-eq-preset`/`de_muffle`/`master-row`/`protect 0.33`/`0.5=关闭保护`；进度合并/阶段切换、Master 顶部、高级 EQ/预设、`de_muffle`、横向混音台展开行高 297 等交互由 QA/devmgr/frontend 真实 Electron 数据用例验证（见 `docs/QA_REPORT.md`/`docs/REVIEW.md` v0.2.3）
- **发布纪律**：v0.2.3 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.2。是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态。

## v0.2.3 新增

### 1. 项目页：单一行可点击阶段进度（合并重复面板）

- 删除项目详情下方重复的 `.pd-tabs` 三卡阶段切换；**只保留顶部一条阶段进度**，并升级为**可点击导航**：`导入（已完成/不可点）→ 分离 → 音色（可选）→ 混音`。
- 每个阶段节点同时保留/展示：**连接线**（已完成段高亮、未完成段灰色）、**状态**（done 勾 / 当前高亮 / 待办圆点）、阶段名与可选标记、**阶段计数/摘要**（如「分离 · 5 条音轨」「音色 · 1 条转换轨」「混音 · 待导出/已导出」）；`aria-current`/`aria-label`，`data-testid=stage-step-<key>`。
- 点击 分离/音色/混音 节点即可切换阶段；当前阶段高亮、done 保留；与子页签/底栏不冲突；1440/1280 不换行溢出；`stage-content` 仍只渲染当前阶段，空态逻辑不变；头部歌名/元信息/任务进度不变。任务运行中可切阶段（后台任务不中断）。

### 2. 混音台：Master / 主音量上移到顶部

- **Master/主音量行移到轨道行列表上方**（顶部 Master 条：色点 + Master + 「主音量」水平滑块 -60…+6 dB 步 0.5 + dB 值 + 导出摘要；保留 `data-testid=master-row`、`master-volume`），轨道行在其下方依次排列；**不再在底部重复 Master 行**。
- 视觉上 Master 行略强调（更深背景/顶部圆角），与轨道行同宽；无 FX/M/S/删除；轨道行等高/无横向滚动/底栏 transport+导出不变。

### 3. 每轨高级 EQ（3 段）+「清晰去闷」预设

在每轨「特效」折叠面板内新增 **高级 EQ**（默认折叠，随「特效」一起展开）：

| 控制 | 范围 / 默认 / 步进 | 实现 |
|---|---|---|
| **低音** `eq_low_db` | ±12 dB / 0 / 0.5 dB | low-shelf **120 Hz** |
| **中音** `eq_mid_db` | ±12 dB / 0 / 0.5 dB | peaking **1000 Hz**，Q=1.0 |
| **高音** `eq_high_db` | ±12 dB / 0 / 0.5 dB | high-shelf **8000 Hz** |

- testids：`mixer-eq-low` / `mixer-eq-mid` / `mixer-eq-high`（含 `-value` 显示）、`mixer-eq-preset`（一键「清晰去闷」）、`mixer-eq-reset`（仅 EQ 归零）；每轨「重置」仍一次清空 响度/声像/透亮度/干湿度/EQ。
- **「清晰去闷」EQ 预设**（可继续手调）：低音 **-1.0 dB**、中音 **-2.0 dB**、高音 **+3.0 dB**、透亮度 **+1.5 dB**、干湿度 **12%**；非默认时 FX 圆点与摘要包含 EQ。
- **DSP 顺序与配方**：`EQ low(120 shelf) → EQ mid(1000 peak Q1) → EQ high(8000 shelf) → 透亮度(3200 shelf) → 增益 → 等功率声像 → 干湿 → 汇总 → Master`；全部 RBJ biquad（shelf S=1/Q=0.7071、peaking Q=1.0）。Web Audio 增加 `BiquadFilterNode(lowshelf 120 / peaking 1000,Q=1 / highshelf 8000)` 于 3200 shelf 之前，拖滑块 `setTargetAtTime` 实时生效、不重启播放。
- **导出**：`export_mix` 的 `tracks[]`/`files[]` 新增可选 `eq_low_db`/`eq_mid_db`/`eq_high_db`（clamp ±12，默认 0）；缺省/0 与旧输出**逐位一致**；日志保留 `透亮度 ±x.x dB，干湿度 n%` 子串，非零 EQ 追加 `EQ 低 +x.x/中 +x.x/高 +x.x dB`；非法值中文报错；`docs/MIXER_DSP.md` 补充 EQ 配方与验证（由 DSP owner 维护）。混音 DSP 仍为**确定性 EQ/卷积混响处理**，不是 AI 音质修复。

### 4. 人声「闷/假」优化：`de_muffle`（清晰人声）+ 预设 + `DE_FAKE.md`

- **新调研文档** [`docs/DE_FAKE.md`](DE_FAKE.md)：系统梳理 AI 翻唱“假/电音/闷/齿音/机械/干瘪”的成因与缓解路径（含引用与局限），并映射到本应用选项；不夸大、不做“一键变真人”承诺。
- **转换阶段新增可选 `de_muffle`（「清晰人声（去闷/提亮，实验性）」）**：
  - API：`convert` / `convert_file` 新增可选 `de_muffle?: bool`，默认 `false`；UI 复选框**默认勾选**、可关 A/B，与去电音同区块、独立开关。
  - DSP（确定性、只作用于转换后的干声，不改语速/音高/时长）：`highpass 70 Hz (Q 0.7071) → peaking 250 Hz -2.5 dB (Q1.0) → peaking 3500 Hz +3.0 dB (Q0.9) → high-shelf 9000 Hz +2.5 dB (S=1)`；在 `de_electric` 之后执行；未启用/0 不处理、旧输出逐位一致；失败保留转换并回填 `de_muffle=false` + `de_muffle_error` + 日志警告；成功 `de_muffle=true`；时长/采样率/声道保持；结果/日志/UI 显示去闷状态。
- **转换预设**：保留「**自然（少电音）**」（`protect 0.33` / `index_rate 0.5` / `rmvpe` / 原调 / 去电音开 / 清晰人声关）；新增「**清晰（去闷）**」（`protect 0.33` / `index_rate 0.6` / `rmvpe` / 原调 / 去电音开 / 清晰人声开）；两者均可继续手调。
  - **关于 `protect` 语义**：RVC 官方语义为 **0.5 = 关闭保护，数值越低保护越强**（并非“越高越保护”）；因此 v0.2.3 将「自然（少电音）」「清晰（去闷）」两个预设的 `protect` 统一设为 **0.33**（较默认更强保护清辅音/呼吸），并保留手动可调（0–0.5 区间）。
- **混音阶段**：高级 EQ + 「清晰去闷」预设 + 透亮度/干湿度组合；`DE_FAKE.md` 提供“假感”逐项排查表（电音→去电音/自然预设/参数；闷→清晰人声/EQ 高音+透亮度/减中低；干瘪→少量干湿 8–15%；过亮/刺→降高音/透亮度；机械→模型素材/训练数据/换保存点；假空间→干湿；音准/咬字→模型与训练）。
- **边界（不夸大）**：训练数据与模型仍是第一因素；后处理只改善听感，不改变音色身份、不修复劣质素材、不是 AI 音质修复/修音/去电音；未做盲测的部分如实声明；不承诺“一键变真人”。

### 5. 底栏精简

- 各页底部操作栏摘要压缩为 **≤3 个关键项**（文本 + `·` 分隔；仅阻塞/警告用轻量 chip；主操作与 transport 保留）：
  - Voice：`源 N 条/未选择` · `音色 <模型> · <保存点>` · `去电音 开/关`（同项含 `清晰人声 开/关`）；
  - Mix：transport + `发声 N/M`（独奏时另显 `独奏 N 轨`）· `主音量 ±x.x dB` · `格式 WAV/MP3`；
  - 新建：`原唱` · `项目` · `自动分离 开/关`；
  - 分离：`选项 …` · `已有 N 条分轨` · `临时项目/正式项目`；
  - 训练：`素材 N 项` · `模型 <名>` · `N 轮`。
- 底栏规格不变：**68px 单行 / 主按钮 42px / 次按钮 36px / 内容底部留白 108px / Toast 88px**；参数/结果/输出/预设/保存位置等明细移入页面；1440/1280 不溢出、不裁关键项。

## 兼容性与升级（本地候选）

- 从 v0.2.2 升级：直接使用新本地候选包；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- 旧项目/旧工具输出/旧 API 调用（不带 `eq_low_db`/`eq_mid_db`/`eq_high_db`/`de_muffle` 等新字段）行为不变；`export_mix` 返回结构不变（`rel/path/duration`）；缺省或 0 值与旧版输出逐位一致。
- `de_muffle` 默认 `false`（API）/UI 默认勾选（可关）；`de_electric` 与 `de_muffle` 可独立开关；旧数据无需迁移。
- 本轮**未改**数据格式/运行环境/安装脚本/打包配置；版本号本地标为 `0.2.3`（未发布候选）。

## 安装与首次配置

（与 v0.2.2 相同，详见 [docs/INSTALL.md](INSTALL.md)：安装包不含运行环境与模型；首次启动按引导安装运行环境约 10–40 分钟、下载模型约 1.5 GB；`userData` 数据位置与清理方式不变。）

## 已知限制与未验证项

- **v0.2.3 未发布**：无 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64）。**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证；安装包**未签名/未公证**；无自动更新。
- **高级 EQ / 清晰去闷 / 清晰人声**为确定性 DSP（RBJ EQ + 卷积混响），**不是 AI 音质修复/修音/降噪/去电音**；不能修复劣质录音或劣质模型带来的机械感；听感与效果因素材/模型/设备/预设而异，**未做大规模盲测**，建议 A/B 试听并以导出结果复核（起步建议：EQ 小幅 ±1–3 dB、透亮度 ±2–4 dB、干湿度 15–40%，EQ 预设「清晰去闷」可作起点再手调）。
- 进度合并后仅顶部一条阶段进度；运行中任务可切阶段查看，但同一时间仍只建议一个重任务（分离/转换/训练串行）；旧截图 01–21/22–26 部分为 v0.2.2 布局，v0.2.3 新图（进度合并/Master 顶/高级 EQ/清晰人声/底栏精简）由 QA 重拍/新增（最终以 `docs/screenshots/` 落盘为准）。
- 去电音（v0.2.1 引入）仍为实验性；多人声/对唱为实验性；训练数据与模型仍是音质第一因素。
- **验证与测试证据（v0.2.3 本地候选）**：后端 `tests/test_mixer.py`（含 EQ 默认逐位一致/频段/顺序/clamp/日志）、`tests/test_v023_eq.py`（QA 独立 RBJ 参考 **7/7 PASS**）、`tests/test_rvc.py` + `tests/test_v023_demuffle.py`（默认不处理逐位一致/四段频响/失败回退/顺序/预设；**QA 独立 `test_v023_demuffle` 的 test_02–05 多次整跑在本机并发内存压力下被系统 SIGKILL/EXIT=137，非产品失败**；DSP helper 独立参考与 `test_rvc` 自测通过，详见 QA_REPORT §0.3）；QA 最终回执（23:56，`docs/QA_REPORT.md` §0.3 终稿；`ui_electron_report.json` **999 checks / 0 failed / 30 图**）：**`packaged` PASS**（firstrun_nopy 4.5s + real_env 10.35s，新包重拍 12）+ **`test_packaging` 13/13 PASS**（20.1s）；Electron `flow` 43/43、`layout` 229/229、`interact` 76/76、`v023` 59/59、`desktop` PASS；后端 `test_v023_eq` 7/7、`test_mixer` 20/20、`v022_dsp` 8/8、`v021_assets` 5/5（版本断言 0.2.3）、`v02_visual` 7/7；frontend mock/真实 Electron 断言（含 0.33 修正版 7 项）PASS；截图 27–30 已落盘（30 张）。以 `docs/QA_REPORT.md` §0.3 与 `docs/REVIEW.md` V23 为准。**RVC 推理跨 run 本身非确定性**（同源同模型两次转换 corr≈0.93–0.95），属既有特性/非回归，比较时勿要求逐位相同。
- 完整风险与证据见 [docs/QA_REPORT.md](QA_REPORT.md) 与 [docs/REVIEW.md](REVIEW.md) 的 v0.2.3 章节（本地候选）。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [混音 DSP 配方与验证](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（**当前已发布版本**）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
