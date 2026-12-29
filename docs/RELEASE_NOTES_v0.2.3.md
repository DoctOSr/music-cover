# MusicCover Studio v0.2.3（v0.2.3b 最终口径 · 未发布 · 本地候选）

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。GitHub `main` 仍为 `dbc3c0d`（v0.2.2 收尾）、tag 最新为 `v0.2.2`（`be582dd`）、**Release 最新为 v0.2.2**（2026-12-28T15:13:57Z）。本文件是**本地候选草稿**，不构成发布说明；v0.2.3 **没有** GitHub 下载、CI 构建或 Release 附件。已发布版下载与校验请仍以 [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md) 与 [Releases 页面](https://github.com/Naiteiy/music-cover/releases/latest)（v0.2.2）为准。
>
> **本文件对应 v0.2.3b 最终口径**：每轨 EQ 改为 **「EQ」按钮 → 点击打开 10 段图示均衡器面板**（`eq_bands_db`）；此前的 3 段 EQ（`eq_low_db/eq_mid_db/eq_high_db`）与 23:40 的旧 v0.2.3 本地包/旧 dist **均作废**（中间构建，仅作历史说明，不再提供/不用于校验）。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.3 是按用户试用反馈做的**本地候选增量**：项目页进度合并成一条可点击的阶段进度；混音台主音量上移到顶部；每轨新增 **10 段图示均衡器（EQ 按钮 + 弹出面板）** 与「清晰去闷」预设；转换阶段新增「清晰人声（去闷/提亮，实验性）」`de_muffle` 与「清晰（去闷）」预设；底栏摘要精简为 ≤3 关键项。核心能力与已发布的 v0.2.2 一致（Electron 桌面 + Logic Pro 风格、项目/工具双主线、UVR 分离清洗、RVC 换声/导入模型、去电音、横向轨道行混音台、波形拖动、透亮度/干湿度、子页签+底栏+等高卡片）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 GitHub Release / 无 CI 产物 / 无下载链接**；以下为本地 `npm run dist:mac` 构建与冒烟记录，**仅供本地验证**，不作为正式发布包分发。旧 v0.2.2 本地包已清出；**旧 v0.2.3（3 段 EQ）中间包**（dmg `81d09266…`/zip `879e34f0…`、dist `C9rf-quE`/`BJVYUMVb`）已移出 `release/` 作废；`release/` 仅保留 **v0.2.3b（10 段 EQ）** 本地包（已 gitignore）。

| 本地候选产物（`release/`，v0.2.3b） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.3-arm64.dmg` | 131,831,214 B / 126 MiB | `82d34ce30b6e7bcf3a709aecc99c1de1b3f0f6b6b9005b73aac86ad1168161f7` |
| `MusicCover Studio-0.2.3-arm64.zip` | 117,791,146 B / 112 MiB | `eb51ed5c0ff2f277bb521830076b67c16f7a6283cd0e948432bc685df931c224` |
| `release/mac-arm64/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-CwewHTdc.js` + `style-CMcwKONn.css`（与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.3 / MusicCover Studio |

- **本地候选构建信息**：本地 commit 基线 `97dc20b`（v0.2.3 第一版）+ v0.2.3b 工作区改动（10 段 EQ；本地 commit 由 lead 统一，未 push）；frontend 冻结 dist `index-CwewHTdc.js` / `style-CMcwKONn.css`（`970b03a9f37c2c4333780564dd373198651a5c0cfe7d2dcb974d3496fbd1fa31`）；`2026-12-29 09:17–09:18` 本地 `npm run dist:mac`（build:web 复现冻结 dist → zip → `scripts/make_dmg.sh`/hdiutil，`hdiutil verify` 通过）。
- **本地冒烟**：DMG 只读挂载→拷出 app→`--app-version`=`MusicCover Studio 0.2.3`；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；zip 解压→`MusicCover Studio 0.2.3`；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI@1280×800：7 路由无 JS 错误/无横向溢出；`get_state().version=0.2.3`；`info()`：appName=`MusicCover Studio`、appVersion=0.2.3、packaged=true、menuFirstLabel=`MusicCover Studio`、zoomFactor=1、inner=1280×800；**底栏几何**：`--actionbar-h=68px`、barH=68、主按钮 42、次按钮 36、摘要 24px 单行 ≤3 项（新建：原唱/项目/自动分离；分离：选项/已有 0 条分轨/待导入；Voice：源/音色/去电音+清晰人声；训练：素材/模型/60 轮）、page-wrap pb=108px、barBottom=800；**EQ 按钮+10 段面板实测（真实项目「庐州月」5 轨 mix 阶段，打包 app）**：`stage-step-import/separate/voice/mixer` 四节点（导入 已完成 / 分离 5 条音轨 / 音色 可选 3 条转换轨 / 4 混音 待导出）；点 `stage-step-mixer` → `trackRows=5`、`master-row` 在轨道行顶部、`mixer-eq-toggle`=5（默认 `aria-expanded=false`、面板默认不渲染）；点首轨 → `mixer-eq-panel` 打开 rect `200,205→1080,595`（880×389）；`mixer-eq-band-0..9` 共 10 个（min -12/max 12/step 0.5/默认 0）；点预设 → `[0.0, 0.0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0] dB`；点重置 → 全 `0.0 dB`；点完成 → 面板关闭；混音底栏=`0:00.0 / 4:15.5 · 发声 2/5 · 主音量 0.0 dB · 格式 WAV`；无横向溢出；退出无残留 rpc；app 内 dist 与仓库同 hash、`icon.icns`=`build/icon.icns`（`876f3488…`）、Info.plist 0.2.3；bundle 含 `mixer-eq-toggle`/`mixer-eq-panel`/`mixer-eq-band-`/`mixer-eq-preset`/`mixer-eq-reset`/`mixer-eq-close`/`eq_bands_db`/`EQ 10段`/`protect 0.33`/`de_muffle`，旧 `mixer-eq-low`/`eq_low_db`=0
- **发布纪律**：v0.2.3 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.2。是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态。

## v0.2.3 新增

### 1. 项目页：单一行可点击阶段进度（合并重复面板）

- 删除项目详情下方重复的 `.pd-tabs` 三卡阶段切换；**只保留顶部一条阶段进度**，并升级为**可点击导航**：`导入（已完成/不可点）→ 分离 → 音色（可选）→ 混音`。
- 每个阶段节点同时保留/展示：**连接线**（已完成段高亮、未完成段灰色）、**状态**（done 勾 / 当前高亮 / 待办圆点）、阶段名与可选标记、**阶段计数/摘要**（如「分离 · 5 条音轨」「音色 · 1 条转换轨」「混音 · 待导出/已导出」）；`aria-current`/`aria-label`，`data-testid=stage-step-<key>`。
- 点击 分离/音色/混音 节点即可切换阶段；当前阶段高亮、done 保留；与子页签/底栏不冲突；1440/1280 不换行溢出；`stage-content` 仍只渲染当前阶段，空态逻辑不变；头部歌名/元信息/任务进度不变。任务运行中可切阶段（后台任务不中断）。

### 2. 混音台：Master / 主音量上移到顶部

- **Master/主音量行移到轨道行列表上方**（顶部 Master 条：色点 + Master + 「主音量」水平滑块 -60…+6 dB 步 0.5 + dB 值 + 导出摘要；保留 `data-testid=master-row`、`master-volume`），轨道行在其下方依次排列；**不再在底部重复 Master 行**。
- 视觉上 Master 行略强调（更深背景/顶部圆角），与轨道行同宽；无 FX/M/S/删除；轨道行等高/无横向滚动/底栏 transport+导出不变。

### 3. 每轨 10 段图示均衡器（「EQ」按钮 → 面板）+「清晰去闷」预设

**入口**：每轨左侧控制行新增紧凑 **「EQ」按钮**（`data-testid=mixer-eq-toggle`、`aria-expanded`/`aria-controls`；非默认时显示小圆点；与「特效」按钮并列，左列仍 `clamp(232px,21%,268px)` 不溢出）。**默认不展开**；点击打开该轨 **EQ 面板**（同一时间仅一个；`data-testid=mixer-eq-panel`；Esc/点外部/完成关闭）；Master 无 EQ。

**10 段图示 EQ**：中心频率固定为 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`；每段 ±12 dB、步进 0.5 dB、默认 0；每段为 RBJ **peaking** 滤波器（Q=1.41，约 1 倍频程）。面板为 10 根竖直滑块（带频率刻度与 dB 数值，`data-testid=mixer-eq-band-0..9` + `mixer-eq-band-<i>-value`），标尺 ±12/0；实时生效（`setTargetAtTime`，不重启播放）。按钮：`清晰去闷`（`mixer-eq-preset`）、`重置 EQ`（`mixer-eq-reset`）、`完成`（`mixer-eq-close`）。

- **「清晰去闷」预设**（可继续手调）：10 段（32→16k）= `[0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]` dB，同时透亮度 **+1.5 dB**、干湿度 **12%**（声像/响度不变）；整轨「重置」清空 响度/声像/透亮度/干湿度/10 段 EQ。
- **「特效」下拉面板**：仅保留 声像 Pan、透亮度（3200 Hz high-shelf ±12 dB）、干湿度（0–100% 卷积混响）；移除 3 段 EQ 区块。
- **DSP 链与配方**：`EQ band0..9 (peaking 32..16k Hz, Q=1.41) → 透亮度(3200 Hz shelf) → 增益 → 等功率声像 → 干湿 → 汇总 → Master`。全部 RBJ biquad；**默认/全 0/缺省 → 旧路径逐位一致**；每个 0 dB 段跳过。Web Audio 在 3200 highshelf 前串联 10 个 `BiquadFilterNode('peaking', freq, Q=1.41, gain=band)`，实时更新 `gain` 不重启；`exportTracks`/payload/mock/`__mcLastExport` 使用 `eq_bands_db`（10 元数组）。
- **导出**：`export_mix` 的 `tracks[]`/`files[]` 新增可选 **`eq_bands_db`**（长度必须为 10 的数值数组；缺省/null → 全 0；每项 clamp [-12,12]；非数组/长度≠10/非数字/bool/NaN/Inf → 中文可读错误；数字字符串接受）；旧 `eq_low_db`/`eq_mid_db`/`eq_high_db` 字段**废弃（不再使用）**。日志保留 `透亮度 ±x.x dB，干湿度 n%` 子串；任一 EQ 段非零时追加 `，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段）；默认不追加；结果仍 `{rel,path,duration}`。
- `docs/MIXER_DSP.md` §10 已同步 10 段配方与验证（替换原 3 段）；混音 DSP 仍为**确定性 EQ/卷积混响处理**，不是 AI 音质修复。
- **旧 3 段 EQ 作废**：`mixer-eq-low/mid/high` 三滑块/`eq_low_db` 等为 v0.2.3 中间设计（23:40 包），已替换为上述 10 段按钮面板；旧 3 段测试与文档同步替换。

### 4. 人声「闷/假」优化：`de_muffle`（清晰人声）+ 预设 + `DE_FAKE.md`

- **新调研文档** [`docs/DE_FAKE.md`](DE_FAKE.md)：系统梳理 AI 翻唱“假/电音/闷/齿音/机械/干瘪”的成因与缓解路径（含引用与局限），并映射到本应用选项；不夸大、不做“一键变真人”承诺。
- **转换阶段新增可选 `de_muffle`（「清晰人声（去闷/提亮，实验性）」）**：
  - API：`convert` / `convert_file` 新增可选 `de_muffle?: bool`，默认 `false`；UI 复选框**默认勾选**、可关 A/B，与去电音同区块、独立开关。
  - DSP（确定性、只作用于转换后的干声，不改语速/音高/时长）：`highpass 70 Hz (Q 0.7071) → peaking 250 Hz -2.5 dB (Q1.0) → peaking 3500 Hz +3.0 dB (Q0.9) → high-shelf 9000 Hz +2.5 dB (S=1)`；在 `de_electric` 之后执行；未启用/0 不处理、旧输出逐位一致；失败保留转换并回填 `de_muffle=false` + `de_muffle_error` + 日志警告；成功 `de_muffle=true`；时长/采样率/声道保持；结果/日志/UI 显示去闷状态。
- **转换预设**：保留「**自然（少电音）**」（`protect 0.33` / `index_rate 0.5` / `rmvpe` / 原调 / 去电音开 / 清晰人声关）；新增「**清晰（去闷）**」（`protect 0.33` / `index_rate 0.6` / `rmvpe` / 原调 / 去电音开 / 清晰人声开）；两者均可继续手调。
  - **关于 `protect` 语义**：RVC 官方语义为 **0.5 = 关闭保护，数值越低保护越强**（并非“越高越保护”）；因此 v0.2.3 将「自然（少电音）」「清晰（去闷）」两个预设的 `protect` 统一设为 **0.33**（较默认更强保护清辅音/呼吸），并保留手动可调（0–0.5 区间）。
- **混音阶段**：10 段 EQ + 「清晰去闷」预设 + 透亮度/干湿度组合；`DE_FAKE.md` 提供“假感”逐项排查表（电音→去电音/自然预设/参数；闷→清晰人声/EQ 高音+透亮度/减中低；干瘪→少量干湿 8–15%；过亮/刺→降高音/透亮度；机械→模型素材/训练数据/换保存点；假空间→干湿；音准/咬字→模型与训练）。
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
- 旧项目/旧工具输出/旧 API 调用（不带 `eq_bands_db`/`de_muffle` 等新字段）行为不变；`export_mix` 返回结构不变（`rel/path/duration`）；**缺省/全 0 值与旧版输出逐位一致**。
- `eq_bands_db` 为 v0.2.3b 唯一 EQ 导出字段；旧 `eq_low_db`/`eq_mid_db`/`eq_high_db` 废弃（不再使用，旧 3 段中间版数据不作为兼容目标）。
- `de_muffle` 默认 `false`（API）/UI 默认勾选（可关）；`de_electric` 与 `de_muffle` 可独立开关；旧数据无需迁移。
- 本轮**未改**数据格式/运行环境/安装脚本/打包配置；版本号本地标为 `0.2.3`（未发布候选）。

## 安装与首次配置

（与 v0.2.2 相同，详见 [docs/INSTALL.md](INSTALL.md)：安装包不含运行环境与模型；首次启动按引导安装运行环境约 10–40 分钟、下载模型约 1.5 GB；`userData` 数据位置与清理方式不变。）

## 已知限制与未验证项

- **v0.2.3 未发布**：无 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64）。**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证；安装包**未签名/未公证**；无自动更新。
- **10 段 EQ / 清晰去闷 / 清晰人声**为确定性 DSP（RBJ EQ + 卷积混响），**不是 AI 音质修复/修音/降噪/去电音**；不能修复劣质录音或劣质模型带来的机械感；听感与效果因素材/模型/设备/预设而异，**未做大规模盲测**，建议 A/B 试听并以导出结果复核（起步建议：EQ 小幅 ±1–3 dB、透亮度 ±2–4 dB、干湿度 15–40%，EQ 预设「清晰去闷」可作起点再手调）。
- 进度合并后仅顶部一条阶段进度；运行中任务可切阶段查看，但同一时间仍只建议一个重任务（分离/转换/训练串行）；截图 30 张：v0.2.3b 更新 25 张（含 28=EQ 面板打开、14=1280 EQ 面板打开、06/10 默认 EQ 按钮、22 FX 仅 3 项、27/30 重拍、12 首启 09:28），沿用 5 张（15/18/19/20/29）；旧 01–21/22–26 部分为 v0.2.2 布局，v0.2.3 新图（进度合并/Master 顶/10 段 EQ 面板/清晰人声/底栏精简）由 QA 重拍/新增（最终以 `docs/screenshots/` 落盘为准）。
- 去电音（v0.2.1 引入）仍为实验性；多人声/对唱为实验性；训练数据与模型仍是音质第一因素。
- **验证与测试证据（v0.2.3b 本地候选）**：QA v0.2.3b 终稿（`docs/QA_REPORT.md` §0.3b，09:29）：`ui_electron_report.json` **1006 checks / 1006 passed / 0 failed / 30 图**；**`packaged` PASS**（firstrun_nopy 4.43s + real_env 10.36s；`12-setup-firstrun.png` 09:28 重拍）+ **`test_packaging` 13/13 PASS**（20.17s；09:18 新包 dmg `82d34ce3…`/zip `eb51ed5c…`、app 内 dist `CwewHTdc`/`CMcwKONn`、0.2.3）；Electron：`flow` 569/569（43/43；88.76s）、`layout` 822/822（229/229；90.12s）、`interact` 916/916（76/76；52.54s）、`v023` 73/73（95.58s）、`desktop` PASS；后端：`test_v023_eq` 7/7（29.9s）、`test_mixer` 20/20、`v022_dsp` 8/8、`v02_rpc` 6/6、`v02_backend` 7/7、`v02_import_model` 4/4、`v02_visual` 7/7、`v021_assets` 5/5；`test_v023_demuffle` 沿用 v0.2.3 结论（主机内存压力 OOM 137 非产品 + 交叉证据）；旧 3 段作废（`mixer-eq-low`/`eq_low_db` 0 次）；截图 30 张（更新 25：含 28=EQ 面板打开 09:27、14=1280 EQ 面板打开 09:29、06/10 默认 EQ 按钮、22 FX 仅 3 项、27/30 重拍、12 09:28；沿用 5）
- 完整风险与证据见 [docs/QA_REPORT.md](QA_REPORT.md) 与 [docs/REVIEW.md](REVIEW.md) 的 v0.2.3/v0.2.3b 章节（本地候选）。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [混音 DSP 配方与验证](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（**当前已发布版本**）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
