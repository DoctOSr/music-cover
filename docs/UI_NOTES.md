# MusicCover Studio · 前端实现说明（UI Notes · v0.2.2）

> 归属：frontend（task-9 / task-17）｜对应契约：`docs/CONTRACT_V2.md`（含 §6 Logic Pro 视觉规范、§6.5 模型导入）、`docs/PRODUCT.md`、`docs/ACCEPTANCE.md`
> 源码：`web/`｜生产构建：`web/dist/`（随仓库提交，**已冻结**）｜Mock 构建：`web/dist-mock/`（gitignore）
> **当前最终冻结产物（v0.2.3 本地候选，2026-12-28 23:39；未发布，不 push/tag/Release）**：
> - `web/dist/index.html`（927 B，sha256 `ab789826fd35e0ce04f7e058434867dae2d95ce5d06be1653a734d4c578fe31b`）
> - `web/dist/assets/index-C9rf-quE.js`（447,235 B，sha256 `644e4f0dd89b7a97f432d674d6abea47a72f538e9d8ee0f7e94ce8c6dd71298d`）
> - `web/dist/assets/style-BJVYUMVb.css`（143,734 B，sha256 `aaecdf11660223b6070360db015e6d6f84f4d73d6ac8c734f312a542a0c8109c`）
> - `web/dist/brand-icon.svg`（616 B，md5 `ed5ea1d1…`）、`web/dist/favicon.svg`（1,014 B，md5 `391a6a46…`）未变。
> - 可复现：`cd web && bun run build` 连跑两次得到相同三个 hash；`bun run build:mock` 同步生成 `web/dist-mock`。
> - 冻结内容：frontend（进度合并 / Master 顶置 / 3 段高级 EQ + 清晰去闷预设 / de_muffle + 清晰（去闷）预设 / Voice·Mix 精简底栏）+ frontend-b 4 页精简底栏（23:28:59）+ backend 已落盘的 EQ/de_muffle 配方（pipeline task-35 / rvc task-36）；**最终 dist 仅由 frontend 执行 `bun run build` 生成**；**仅本地候选，未推远端/未打 tag/未发 Release**（发布纪律见 CONTRACT_V2 §9.5）。
> - 本地候选包（infra 已按此 dist 打包并验证；**仅本地，未 push/tag/Release**）：`release/MusicCover Studio-0.2.3-arm64.dmg` **131,821,533 B** / sha256 `81d0926651726a2b6ae916e38ac76dc91a34f7962cd7187e9d501d2f961dab21`；`release/MusicCover Studio-0.2.3-arm64.zip` **117,785,528 B** / sha256 `879e34f0aed19605744203e70fcab9761472496d2f5b17fefaaf2efb38136a4c`；app 内 dist 与仓库冻结版同 hash（`644e4f0d…`/`aaecdf11…`/`ab789826…`）；Info.plist 0.2.3、`--app-version`=`MusicCover Studio 0.2.3`；DMG 挂载/拷出、zip 解压、无 Python 首启 13/13、7 路由@1280×800 无 JS 错误/无横向溢出、`state.version=0.2.3`、底栏 68/42/36/单行≤3/108 均通过（截图/记录见 `docs/ELECTRON.md`、`docs/RELEASE_NOTES_v0.2.3.md`、`docs/INSTALL.md`）；**23:36 候选包（`BHzPsr_x`/`BSe9XUpw`）已移出作废**。
>
> 历史版本：v0.2.1 冻结于 2026-12-27 22:51（`index-C8uay1ls.js` / `style-D20E0S05.css`）；v0.2.0 冻结于 2026-12-27 21:22（`index-BiTXgRsq.js` / `style-Bw2FAmVa.css`）；v0.1（pywebview 六页签 / 深色玻璃拟态 / `#/library`）记录已归档到 git 历史。当前以 v0.2.2 为准（增量见下方「v0.2.2 增量」）。

---

## v0.2.3 增量（本地候选 · 进度合并 / 主音量上移 / 高级 EQ / 去闷优化 / 底栏精简）

> 对应 `docs/CONTRACT_V2.md` §9（**本地候选，未发布**）；用户反馈：① 项目进度两个面板重复 → 合并；② 混音台主音量移到上面；③ 每轨高级 EQ；④ AI 翻唱“假/闷”优化（`docs/DE_FAKE.md`）；⑤ 底栏标签过多 → **≤3 关键项、轻量文本**；⑥ **未明确要求不发布仓库/Release**（本轮未 push/tag/gh 远端）。
> 改动文件：`ProjectDetailPage.vue`、`MixWorkbench.vue`、`VoiceWorkbench.vue`、`mixer-engine.ts`、`types.ts`、`mock-bridge.ts`、`main.css`（`.ab-text`/`.ab-dot`）、`store.ts`/`SidebarNav`/`SettingsPage`/`App.vue`（版本 0.2.3）、`docs/UI_NOTES.md`；frontend-b：`NewProjectPage.vue`/`ToolSeparatePage.vue`/`ProjectSeparateStage.vue`/`ToolTrainPage.vue`（底栏精简，23:28:59）；后端：`backend/dsp_eq.py`/`mixer.py`、`backend/de_muffle.py`/`rvc.py`（pipeline/rvc）。
> **最终 dist：`index-C9rf-quE.js` / `style-BJVYUMVb.css` / `index.html` `ab789826…`（23:39，可复现）**。

### 1) 项目页进度合并（`ProjectDetailPage.vue`）

- **删除下方 `.pd-tabs` 三卡**（`.pd-tab`/`.pt-*` 一并移除）；**顶部 `.pd-progress`（`role=navigation`、`aria-label="制作阶段导航"`）成为唯一点击式阶段导航**，4 节点一行（不换行；1280/1440 不溢出）：
  - `[data-testid="stage-step-import"]`：`导入` + summary `已完成`；`disabled`（不可点），无 `aria-current`。
  - `[data-testid="stage-step-separate"]`：`分离` + `${stems.length} 条音轨`（无分轨时 `待分离`）；`done=progress.separated`。
  - `[data-testid="stage-step-voice"]`：`音色` + `可选` 小标 + `${convertedCount} 条转换轨`（无转换轨：有人声 `可转换`，否则 `需先分离`）；`done=progress.voiced`。
  - `[data-testid="stage-step-mixer"]`：`混音` + `已导出`（`isExported`）/`待导出`/`需先分离`；`done=progress.mixed`。
  - 每个节点：圆点（done 勾/当前高亮环/待办序号）+ 阶段名 + `.step-summary`；连接线 `.step-line`×3（已完成段蓝色高亮、未完成灰）；当前节点 `.current` + `aria-current="step"`；`aria-label="分离阶段：5 条音轨（点击切换）"`；点击分离/音色/混音节点切阶段（与子页签/底栏不冲突）；导入不可点；任务中仍可切；无转换轨/无分轨时节点仍可点（对应阶段显示既有空态）；`.pd-tabs` 已删（QA/PM 探针已确认 0 次）。
- 头部其余（歌名/元信息/操作按钮/任务进度）与 `stage-content`、空态逻辑不变。

### 2) 混音台：Master 行移到轨道列表上方（`MixWorkbench.vue`）

- `[data-testid="master-row"]` 为 `.channels.track-list` **首项**（5 轨时 `row order=[master-row, channel×5]`），视觉在轨道行上方；**底部不再有 Master 行**（仅 1 个）；行宽与轨道行一致（1020/1180），背景略强调（`#2c2c30`、`border #4a4a4f`）；`data-testid="channel-master"` 保留在 Master 行内层 `.tr-main`（兼容旧选择器）；主音量 `[data-testid="master-volume"]`（-60..+6 步 0.5，aria `主音量（dB）`）+ `master-volume-value`；右列导出摘要 `导出格式 WAV · 参与导出 N/M 条 · 保存至 项目 exports` + 提示；无 FX/M/S/删除/波形。

### 3) 每轨高级 EQ（3 段）+「清晰去闷」预设

- **位置**：每轨「特效」折叠面板内（`[data-testid="mixer-fx-panel"]`）；默认折叠不渲染；展开后行高由 88 → **297px**（含 EQ 区；仅声像/透亮/干湿时为 194，v0.2.3 起为 297，1280/1440 同）。
- **控件**（均在面板内，带 `data-track-id`/`data-value`）：
  - `[data-testid="mixer-eq-low"]`：`eq_low_db` low-shelf **120 Hz**，±12 dB 步 0.5；`aria-label="低音（低架 120 Hz，dB）"`；显示 `mixer-eq-low-value`（`+3.0 dB`/`-1.0 dB`/`0.0 dB`）。
  - `[data-testid="mixer-eq-mid"]`：`eq_mid_db` peaking **1000 Hz Q 1.0**，±12 dB 步 0.5；`aria-label="中音（峰值 1 kHz Q1，dB）"`；显示 `mixer-eq-mid-value`。
  - `[data-testid="mixer-eq-high"]`：`eq_high_db` high-shelf **8000 Hz**，±12 dB 步 0.5；`aria-label="高音（高架 8 kHz，dB）"`；显示 `mixer-eq-high-value`。
  - 标题 `.fx-eq-head`（`高级 EQ` + 说明 `低架 120 Hz · 中频 1 kHz Q1 · 高架 8 kHz；与透亮度/干湿度同配方，试听与导出实时一致`）+ **`[data-testid="mixer-eq-preset"]`「清晰去闷」** + **`[data-testid="mixer-eq-reset"]`「重置 EQ」**（仅 3 段 EQ 归零；保留透亮/干湿/声像/响度；EQ 全 0 时 disabled）。
  - **「清晰去闷」预设**：`eq_low_db=-1.0`、`eq_mid_db=-2.0`、`eq_high_db=+3.0`、`brightness_db=+1.5`、`wet=12%`（0.12）；可继续手调。
  - FX 按钮仍精简为 icon+`特效`+caret；非默认（含 EQ 非 0）时 `.has-fx`+`.fx-dot`；`title`/`aria-label` 摘要包含 EQ：`特效 · 透亮 +1.5 dB · 干湿 12% · EQ 低 -1.0/中 -2.0/高 +3.0 dB` / `特效 伴奏（透亮 +1.5 dB，干湿 12%，EQ 低 -1.0/中 -2.0/高 +3.0 dB）`。
  - **「重置」**（`channel-reset`）：一次清空 响度/声像/透亮度/干湿度/**EQ 三段**；aria `重置 X 音量、声像、透亮度、干湿度与 EQ`。
- **DSP 链（`mixer-engine.ts`，与 `backend/mixer.py` 同配方）**：`EQ low(lowshelf 120) → EQ mid(peaking 1000 Q1) → EQ high(highshelf 8000) → 透亮度(highshelf 3200 Q0.7071) → gain → upmix(mono×0.7071) → splitter → GainL/R → merger → dry(1-wet)/Convolver→wet(wet) → master`；全部 `setTargetAtTime` 实时（不重启播放；真实 Electron：播放中调 EQ `data-playing` 保持 true、进度继续）；0 dB 恒等；`exportTracks()` 带 `eq_low_db/eq_mid_db/eq_high_db`（与 `brightness_db/wet/pan/gain_db`）；`mixer-eq-preset` 实时同步底栏无影响。
- **导出 payload/日志**：`tracks[]`/`files[]` 新增 `eq_low_db`/`eq_mid_db`/`eq_high_db`（clamp ±12；0 仍带字段）；`window.__mcLastExport` 同步；后端/mock 日志保留 `透亮度 +x.x dB，干湿度 n%` 子串，非零 EQ 追加 `，EQ 低 -1.0/中 -2.0/高 +4.0 dB`；mock `applied_tracks/applied_files` 回显含 EQ；非法值中文报错（mock：`导出失败：音轨 X 的 eq_*_db 无效（需为 -12…12 的数字）`）。

### 4) 转换阶段：清晰人声（去闷/提亮）+ 预设

- **`de_muffle` 复选框**：`input[aria-label="清晰人声（去闷/提亮，实验性）"]`，**默认勾选**；badge `已开启 · 默认` / `已关闭（A/B 对比）`；与去电音同排、**独立开关**；`resetParams` 恢复两个默认开；提交 `convert`/`convert_file` 均带 `de_muffle: true|false`（连同 `de_electric`）；`pendingFileMeta.muffle` 快照。
- **DSP 说明（UI 引用）**：只对转换后的干声：`70 Hz 高通 → 250 Hz 去浑浊 -2.5 dB → 3.5 kHz 临场感 +3.0 dB → 9 kHz 空气感 +2.5 dB`；不改语速/音高/时长；失败保留转换并提示；模型与素材仍是第一因素；引 `docs/DE_FAKE.md`（`docs/DE_ELECTRIC.md` 同步）。UI 显示 `de_muffle` 状态/失败回退（见下）。
- **预设（保护语义：0.5=关闭保护、越低保护越强；两预设 protect 均为 0.33）**：
  - `自然（少电音）`：protect **0.33** / index_rate 0.5 / rmvpe / 原调 0 / **去电音开** / **清晰人声关**（`applyNaturalPreset` 同时设 `deMuffle=false`；`naturalActive` 要求 `!deMuffle`）。
  - `清晰（去闷）`：protect **0.33** / index_rate 0.6 / rmvpe / 原调 0 / **去电音开** / **清晰人声开**；`clarityActive` 对应匹配；note 引 `docs/DE_FAKE.md`。
  - 两个预设均可继续手调；参数在 `#subtab-panel-convert` 内（`#vw-pitch/#vw-index/#vw-protect/#vw-f0`）；保护 hint 已改为「0.5=关闭保护；越低越保原声清辅音（默认 0.33，可试 0.3–0.45）」，无「提高 protect」残留。
- **结果/历史/日志显示**：
  - 项目结果区：`.de-result` 内新增 `[data-testid="muffle-result"]`：`清晰人声（去闷/提亮）：已应用（…）` / `已关闭（A/B 对比）` / `未能完成，已保留原始转换结果（err）`；`.de-result` 在 de 或 muffle 出错时 `.warn`；`de_result` 字段扩展 `{muffle, muffleError, muffleReported}`。
  - 文件结果卡：新增 `[data-testid="muffle-line"]`（`.de-line.mu-line`，`.warn`/`.off`），文本 `清晰人声（去闷/提亮）：已应用…` / `已关闭（A/B 对比）` / `清晰人声失败，已保留转换结果：…`。
  - 历史行 badge：`清晰人声`（已应用）/`清晰人声关`/`清晰人声失败 · 已回退`；副行显示 `de_muffle_error`；`ConvertFileResult` 扩展 `de_muffle`/`de_muffle_error` 并持久化。
  - 日志（后端/mock）：`清晰人声（去闷/提亮）：已开启（…）` / 应用/关闭 / `警告：清晰人声（去闷/提亮）失败，已保留原转换结果（…）`；mock hook `?demuffle=fail`（URL search 在 `#` 前，如 `dev.html?scenario=demo&demuffle=fail#/tools/voice`）；成功 `de_muffle=true`，关闭 `de_muffle=false`，失败 `de_muffle=false` + `de_muffle_error`（转换保留）；与 `de_electric` 独立/可组合。
- 后端字段对齐：`convert`/`convert_file` 返回 `de_muffle`（bool）、`de_muffle_error`（失败时）、可选 `de_muffle_chain`；旧后端缺省 → UI 不显示去闷行（`muffleReported=false`）。

### 5) 底栏精简（≤3 关键项，轻量文本）

- 视觉：`#summary` 改为无边框/无底色的 **`.ab-text`**（`<b>` 弱化标签 11px muted + 值 11.5px text-2；长值 `.ab-ell` 省略+title）+ 分隔 **`.ab-dot`**（`·` faint）；仅**关键阻塞/警告**使用 `.ab-chip.warn`（≤1）；不再用 chip 展示次要数据；底栏仍 68px、主按钮 42、次按钮 36、单行、留白 108、Toast 88；`actionbar`/`actionbar-summary`/`action-primary` 保留；无 `actionbar-summary-2`。
- **Voice（项目/工具）**：≤3 项 = `源 N 条`（工具：`源 <文件名|未选择>`）· `音色 <model> · <保存点>`（如 `星野 · 温柔女声 · 第 60 轮 · step 1200`）· `去电音 开/关 · 清晰人声 开/关`；阻塞时追加 `.ab-chip.warn` `提示 <blockReason>`。**已删除**：参数摘要/结果数/输出位置/预设/修复提示/保存点独立 chip 等；`#actions` 保留「结果 N」快捷按钮。
- **Mix（项目/工具）**：`[data-testid="transport"]`（播放/停止/时间/进度/EQ 指示）+ `发声 N/M` · `主音量 x dB` · `格式 WAV`；独奏时追加 `· 独奏 N 轨`；导出被阻塞（`exportBlockReason && !exportBusy`）时追加 `.ab-chip.warn`；**已删除**：音色摘要（透亮/干湿/EQ）、保存位置、普通状态下的长摘要。导出面板内仍显示完整统计/说明。
- **frontend-b 4 页**（23:28:59）：新建=`原唱 …` · `项目 …` · `自动分离 开/关`（阻塞/缺资源时末尾 `.ab-chip.warn`；「就绪」平时不显示）；分离台=`选项 <模型/选项>` · `已有 N 条分轨` · `临时项目|待导入`（仅 `startBlockReason` 时 warn；不显示非阻塞「重新分离会清空」）；项目分离=`选项 …` · `已有 N 条分轨` · `正式项目`（转换轨数在 title；仅阻塞 warn）；训练=`素材 N 项` · `模型 <名>` · `N 轮`（仅 `blockReason` 时 warn；F0/保存间隔/模型库/已选源明细进 title）。`actionbar-summary` 保留、无 `.ab-row`/`actionbar-summary-2`。

### 6) 版本 / mock / 测试记录

- 版本 **0.2.3**：`web/package.json`、`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App.vue` splash/无桥接说明、`mock-bridge` `state.version`/`ping`/`versions.app` 均 0.2.3；根/backend/electron 版本由 lead/infra 同步（本地候选，未发布）。
- mock 新 hooks：`?demuffle=fail`（清晰人声失败回退）；`runConvert`/`runConvertFile` 返回 `de_muffle`/`de_muffle_error` 与 `applied_params.de_muffle`；`runExport` 支持/校验/clamp `eq_low_db`/`eq_mid_db`/`eq_high_db`、日志追加 `，EQ 低 ±x.x/中 ±x.x/高 ±x.x dB`、`applied_*` 回显含 EQ。
- **Mock E2E `/tmp/mc-e2e-v23.mjs`（最终 dist-mock 同源码，23:39/23:40）**：**149 断言全 PASS、零 JS 错误**：
  - A 进度：`.pd-tabs`=0、4 节点、import disabled、`aria-current="step"`、分离 `4 条音轨`/音色 `可选 · 2 条转换轨`/混音 `待导出`、`.step-line`×3、节点同行不溢出、点击 voice/mixer/separate 切阶段、导出后混音节点 `已导出`、1280+1440 无溢出。
  - B Mix：`row order=[master-row,channel×4]`、仅 1 Master、master-volume+摘要；精简底栏（`.ab-text` 3：`发声`/`主音量`/`格式`，无旧次要项）；EQ 默认折叠 → 展开 → 三段属性/数值 `0.0 dB` → 清晰去闷 `-1/-2/+3/+1.5/12%` 与显示 `-1.0/-2.0/+3.0 dB`、`+1.5 dB`、`12%` → FX 圆点+title/aria 含 `EQ 低 -1.0/中 -2.0/高 +3.0 dB` → `mixer-eq-reset` 仅清 EQ → `channel-reset` 清 7 项 → 播放中调 EQ 不重启 → 导出 payload `eq_low_db=-1,eq_mid_db=-2,eq_high_db=4,brightness_db=1.5,wet=0.12`、applied 回显、日志 `透亮度 +1.5 dB，干湿度 12%` + `EQ 低 -1.0/中 -2.0/高 +4.0 dB`、导出结果；1440 无溢出。
  - C Voice：两个独立复选框、清晰人声默认开+说明（70Hz/9kHz）；精简底栏 3 项（`源 1 条`/`音色 星野 · 温柔女声 · 第 60 轮 · step 1200`/`去电音 开 · 清晰人声 开`）；清晰（去闷）`0.33/0.6/rmvpe/0/去电音开/清晰人声开`+note；自然 `0.33/0.5/去电音开/清晰人声关`+note；项目 convert 返回 `de_muffle=true`+日志+`[data-testid=muffle-result]`；工具 A/B 关 → `de_muffle=false`+`清晰人声关`/结果卡「已关闭」；`?demuffle=fail` → 任务成功保留结果、`de_muffle=false`+`de_muffle_error`、日志 WARNING、`[data-testid=muffle-line].warn`、副行/历史 badge `清晰人声失败 · 已回退`；`clear` 后重勾恢复。
  - D 底栏：分离台 `选项 HQ3 · 去混响 · 降噪 | 已有 0 条分轨 | 待导入`；训练 `素材 0 项 | 模型 我的音色 2026-12-28 | 60 轮`；新建 `原唱 未选择 | 项目 默认名称 | 自动分离 开`；项目分离 `选项 HQ3 · 去混响 · 降噪 | 已有 4 条分轨 | 正式项目`；`.ab-text` 3、无多余 chips、无 summary-2、单行不溢出；侧栏/设置 `v0.2.3`；1280/1440 无溢出。
  - 截图：`/tmp/mc-shots/v23-01..12-*.png`。
- **真实 Electron（真实后端 0.2.3、隔离 workspace 副本「庐州月」5 轨 + 「lead_clip」60s）**：
  - 23:36 等价版（仅预设值 0.45/0.5，后改为 0.33；其它相同）：**92 断言全 PASS** —— 进度合并（`导入 已完成` / `分离 5 条音轨` / `音色 可选 3 条转换轨` / `混音 待导出`；点击切阶段；无 `.pd-tabs`；1280 不溢出）；Master 首行+5 轨（`row order=[master-row,channel×5]`）；精简底栏 `发声 2/5 | 主音量 0.0 dB | 格式 WAV`；真实 EQ 清晰去闷（-1/-2/+3/+1.5/12%）、播放中调 EQ 不重启、**真实导出成功** `exports/mix_20261228_233724.wav`（payload `eq_low_db=-1,eq_mid_db=-2,eq_high_db=4,brightness_db=1.5,wet=0.12`；日志 `音轨「伴奏」… 透亮度 +1.5 dB，干湿度 12%，EQ 低 -1.0/中 -2.0/高 +4.0 dB`）；`mixer-eq-reset` 仅清 EQ；**真实 convert 返回 `de_muffle=true`** + 日志含「清晰人声（去闷/提亮）」+ 结果区 `[data-testid=muffle-result]` 显示已应用；Voice 精简底栏 `源 1 条 | 音色 Naiteiy_music_train · naiteiy_best | 去电音 开 · 清晰人声 开`；分离/训练/新建各 3 项；截图 `/tmp/mc-fe-electron-shots-v23/fe-v23-01..08-*.png`。
  - **最终 23:39 版（protect 0.33）补充真实 Electron 预设校验**：`/tmp/mc-electron-v23b.js` **7 断言全 PASS** —— de_muffle 默认勾选；清晰（去闷）= `protect 0.33 / index 0.6 / rmvpe / 原调 0 / 去电音开 / 清晰人声开`；自然（少电音）= `protect 0.33 / index 0.5 / 去电音开 / 清晰人声关`；底栏 `源 1 条 · 音色 Naiteiy_music_train · naiteiy_best · 去电音 开 · 清晰人声 开/关`（真实项目 5 轨）；截图 `fe-v23-09-voice-clarity-033.png`、`fe-v23-10-voice-natural-033.png`。
- **外部**：QA `electron_v023` 等脚本按最终 hash `C9rf-quE` 重跑；devmgr 独立验证后端 EQ 16/16、de_muffle 15/16、Web Audio EQ 探针 0.000 dB、代码审阅通过（等最终 dist 跑 1440+1280 全套）；frontend-b 4 页 159/159 自测通过；PM 候选探针在 23:36 版全通过（预设 0.33 后复跑）。

### 7) v0.2.3 选择器 / 文案速查与已知事项

- 进度：`[data-testid="stage-step-import|separate|voice|mixer"]`；当前 `aria-current="step"`；`.pd-progress`、`.step-summary`、`.step-line`；`.pd-tabs` 不存在。`aria-label`：`分离阶段：N 条音轨（点击切换）` 等。
- Mix：`master-row`（`.track-list` 首项；内层 `channel-master`）、`master-volume`/`master-volume-value`；`channel` 行 1020×88（1440：1180×88）；`mixer-volume`/`mixer-volume-value`；`mixer-fx-toggle`（文案恒 `特效`；title/aria 含摘要）；`mixer-fx-panel`（默认不渲染；单开互斥；`id="fx-panel-<id>"`）；`mixer-pan`/`mixer-pan-value`、`mixer-tone-brightness`/`-value`、`mixer-tone-wet`/`-value`、`mixer-eq-low`/`-value`、`mixer-eq-mid`/`-value`、`mixer-eq-high`/`-value`、`mixer-eq-preset`、`mixer-eq-reset`；`channel-reset`；`.fx-eq-head`；展开面板行高 297px（仅 3 项旧面板 194px）；导出 payload 字段 `gain_db/pan/muted/brightness_db/wet/eq_low_db/eq_mid_db/eq_high_db`；`window.__mcLastExport`。
- Voice：`input[aria-label="去电音修复（S/SH 电音，实验性）"]`、`input[aria-label="清晰人声（去闷/提亮，实验性）"]`；预设按钮文本 `自然（少电音）`、`清晰（去闷）`；`#vw-pitch/#vw-index/#vw-protect/#vw-f0` 在 `#subtab-panel-convert`；`[data-testid="muffle-result"]`、`[data-testid="muffle-line"]`；历史 badge `清晰人声`/`清晰人声关`/`清晰人声失败 · 已回退`；结果/日志文案 `清晰人声（去闷/提亮）：已应用…`/`已关闭（A/B 对比）`/`清晰人声失败，已保留转换结果：…`。
- 底栏：`.ab-text`（`<b>` + 值，可含 `.ab-ell`）、`.ab-dot`、`.ab-chip.warn`（仅阻塞/警告）；`actionbar`/`actionbar-summary`/`action-primary` 保留；`.ab-row` 已无页面使用（`display:contents` 兼容保留）；`actionbar-summary-2` 不存在；68px/42/36/108/88 不变。
- 已知事项：
  - **预设点击时序（非 bug）**：`.click()` 后 Vue 在下一 tick 更新 DOM/参数（约 30ms；同步读时 `checked`/`#vw-index`/`.preset-note.clarity` 可能尚未更新）；自动化请在点击后等待 100–300ms 或 `nextTick` 再断言（PM/QA 已告知）。
  - 展开特效（含 EQ）行高 297px；5 轨+Master 在 1280×800 需纵向滚动（不挤压、行完整）。
  - RVC protect 语义：0.5=关闭保护、越低保护越强；两预设均 0.33；自然=清晰人声关、清晰=清晰人声开（0.5 关闭保护已反映在 title/note/toast/hint）。
  - 底栏次要信息移入 title/导出页/各阶段结果区；1280 下长名称/阻塞原因可省略+title（`.ab-ell`），关键数据不裁；不溢出。
  - `docs/DE_FAKE.md` 由 research 撰写（§9.4 调研/对照表/局限）；UI 引用之；未做盲测的主观结论以该文档声明为准；后处理不改变音色身份、不修音准/咬字、不替代模型与素材。
  - **发布纪律**：v0.2.3 仅本地候选；未执行 `git push`/`git tag`/GitHub Release/`gh`；远端保持 v0.2.2 状态（按 CONTRACT §9.5 与 lead 指示）。本地 release 包由 infra 构建（仅本地）。

---

## v0.2.2b/c 最终增量（混音台横向轨道行 · 68px 单行底栏 · 单行摘要）

> 用户最终反馈：① 竖向通道条不好看 → 混音台改**横向轨道行**（每轨一行；左侧响度；特效收进左侧下拉、默认折叠不展示；Master 横向行）；② 84px 两行底栏仍偏高 → **68px 单行摘要**，主按钮 42px、次按钮 36px，关键数据一排 chips（1280 下次要 chip 可隐藏）。对应 `docs/CONTRACT_V2.md` §8.5。
> 改动文件：`web/src/components/MixWorkbench.vue`（横向行/FX 下拉/Master 行/单行摘要）、`BottomActionBar.vue`（68px/42/36/单行）、`main.css`（变量/单行 chips/`.ab-opt`/`.ab-fixed`/`.ab-shrink`/`.ab-row{display:contents}`）、`VoiceWorkbench.vue`（单行摘要）、frontend-b：`NewProjectPage.vue`/`ProjectSeparateStage.vue`/`ToolSeparatePage.vue`/`ToolTrainPage.vue`（单行摘要 + 关键 chip 宽度调优）；`docs/UI_NOTES.md`。
> **最终 dist：`index-0ukKQ5gD.js` / `style-CZO3xZb3.css` / `index.html` `8df75b07…`（22:36，可复现）**。

### 0) v0.2.2d 最终修订（左控制列收窄 · 波形加长 · 特效按钮精简）

> 用户反馈「混音台左侧太长」：压缩左侧控制列，把右侧横向波形拉长。**仅改 `MixWorkbench.vue`（+ 本文档）**；底栏 68px 单行、其它页面、导出/实时/FX 语义均不变。**最终 dist：`index-Bx6pT2zf.js` / `style-Csk8zdlT.css` / `index.html` `37e30979…`（22:48，可复现）**。

- **列宽**：`.tr-main { grid-template-columns: clamp(232px, 21%, 268px) minmax(0, 1fr); gap: 10px }` → 实测 **1280：左列 232px、波形 746px（行宽 1020）**；**1440：左列 243px、波形 895px（行宽 1180）**；行高保持 **88px**（展开特效约 194px）；Master 行同网格（左列 232/243，右列导出摘要）。
- **左列 3 行紧凑**（232px 内不溢出/不换行/不裁关键值；控制行 `scrollWidth=clientWidth=232`）：
  - 行1 `tr-head`：色点 + `.ch-name`（flex 省略 + title）+ **M / S / 试听**（`.ms-btn` 22×22）+ 删除（`.ch-del` 20×22）。
  - 行2 `tr-meta`：`.ch-sub`（10.5px，省略 + title）+ `.ch-tags`（kind/状态/叠加 badge，17px 高）。
  - 行3 `tr-vol-row`：`响度` 标签（10.5px，24px 宽；Master `主音量` 32px）+ **`[data-testid="mixer-volume"]`**（-60..+6 步 0.5，flex min-width 40，aria `<label> 响度（dB）`）+ **`[data-testid="mixer-volume-value"]`**（10.5px mono，`0.0 dB`/`-3.0 dB`）+ **`[data-testid="mixer-fx-toggle"]`**（**精简为 icon + `特效` + caret**；非默认保留 `.has-fx` + `.fx-dot`，摘要移入 `title`/`aria-label`：`特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%` / `特效 伴奏（声像 左 40%，透亮 +6.0 dB，干湿 50%）`）+ **`[data-testid="channel-reset"]`**（紧凑文字「重置」）。
  - Master 行：`主音量` 标签 + `master-volume`（-60..+6/0.5）+ `master-volume-value` + 导出摘要（格式/参与导出/保存位置）+ 提示；无波形/fx/M/S/删除。
- **不变**：FX 默认折叠（`v-if` 不渲染 `mixer-fx-panel`/`mixer-pan`/`mixer-tone-*`）；点击展开（单开互斥、`aria-expanded`/`aria-controls`、`id="fx-panel-<id>"`）；展开后行高 194；面板内声像 `居中/左 40%/右 30%`、透亮度 `+6.0 dB`、干湿度 `50%`；滑块实时不重启；导出 payload/`__mcLastExport`/日志/结果不变；旧 testid 全保留。
- **测试（最终 dist）**：mock E2E **211 断言**（v22d 61：左列 232/波形 746/行高 88/控制行不溢出/FX 按钮=`特效`+title+aria+dot/折叠展开互斥/拖动/导出/1440 几何 243/895；v22e 150：68 单行底栏）；真实 Electron **116 断言**（真实「庐州月」5 轨：左列 232、波形 746、行高 88、控制行不溢出；FX 精简 + title/aria/dot；播放中滑块不重启；行波形拖动；**真实导出** `exports/mix_20261228_224834.wav` + 日志 `透亮度 +3.0 dB，干湿度 40%` + payload `gain_db=-3/pan=-0.2/brightness_db=3/wet=0.4`；Voice/分离/训练/新建 68 单行）。截图 `/tmp/mc-fe-electron-shots-v22d/fe-v22c-01..08-*.png`、mock `/tmp/mc-shots/v22d-*.png`、`v22e-*.png`。
- **旧值说明**：本节之后文本中出现的「左列 clamp(320px,34%,370px)」「波形 637×52」「FX 按钮内联摘要」「v22d 55 断言 / Electron 111 断言」等为 22:36 版（`0ukKQ5gD`）记录，已被本 §0 取代；其余功能/选择器/底栏口径仍适用。

### 1) 混音台：横向轨道行（项目 & 工具共用 `MixWorkbench`）

- 结构：`混音` 页签下 `.channels.track-list` 纵向堆叠；每条音轨 = `<article class="track-row channel-strip" data-testid="channel" data-track-id data-kind data-fx-open data-playing aria-label="轨道 X">`；**全宽横向**（1280≈1020×88px；1440≈1180×88px；宽>高×3；纵向无并排；5 轨+Master 可纵向滚动但行完整）、**行高 88px（展开特效约 194px）**；旧竖向 `.ch-fader`/列布局移除；旧 `.channel-strip/.ch-name/.ch-sub/.ch-tags/.kind-badge/.ch-del/.ms-*/.ch-reset` 保留。
- 左列（v0.2.2d：`clamp(232px, 21%, 268px) minmax(0,1fr)`；旧 320–370px 已收窄，见 §0）：
  - 行1 `tr-head`：色点 + `.ch-name`（单行省略，title 全名）+ **M**（`.ms-m`，aria `静音/取消静音 X`）+ **S**（`.ms-s`，aria `独奏/取消独奏 X`）+ **试听**（`.ms-play`，aria `独奏试听 X`/`暂停 X`）+ 删除（`.ch-del`）。
  - 行2 `tr-meta`：`.ch-sub`（来源/保存点/说明，省略+title）+ `.ch-tags`（kind badge、状态 badge：已静音/独奏中/加载中/加载失败/叠加）。
  - 行3 `tr-vol-row`：`响度` 标签 + **`input[type=range][data-testid="mixer-volume"]`**（min=-60 max=6 step=0.5，value=`gain_db`，`aria-label="<label> 响度（dB）"`，`data-track-id`/`data-value`）+ **`[data-testid="mixer-volume-value"]`**（`0.0 dB`/`-3.0 dB`）+ **`[data-testid="mixer-fx-toggle"]`** + **`[data-testid="channel-reset"]`**（文案「重置」，aria `重置 X 音量、声像、透亮度与干湿度`；重置 4 项；默认时 disabled）。
- 右列：`.ch-wave` 内 **横向长波形** `[data-testid="waveform"]`（高 **52px**，v0.2.2d 宽≈746px@1280 / ≈895px@1440；`data-seekable="true"`、`role=slider`、`data-track-id/data-kind/data-progress/data-playing/data-dragging/data-duration`）；拖动语义不变（播放中 `data-playing` 保持 true、松手从落点续播；暂停仅移指针；静音行 `.is-muted` 变暗）；加载/失败占位与重试不变。
- **特效下拉（默认折叠，`v-if` 不渲染）**：
  - `[data-testid="mixer-fx-toggle"]` 每轨一个：`aria-expanded="false|true"`、`aria-controls="fx-panel-<id>"`、`aria-label="特效 X（…）"`；默认文案 `特效`；v0.2.2d 起按钮精简为 icon+`特效`+caret（**不再内联摘要**）；非默认（pan≠0 / brightness≠0 / wet>0）时 `.has-fx` + `.fx-dot`，摘要见 `title`/`aria-label`（`特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%` / `特效 伴奏（…）`）；点击展开/收起。
  - 展开后该轨出现 `[data-testid="mixer-fx-panel"]`（`role=region`、`aria-label="X 特效"`、`id="fx-panel-<id>"`）；**同一时间只开一轨**（开另一轨自动收起；再点/切导出页签/切换项目/删除该轨自动收起）。
  - 面板内 3 个水平滑块 + 数值（`data-track-id`/`data-value`）：**声像** `[data-testid="mixer-pan"]`（-1..1 步 0.05，默认 0，aria `声像（左 -1 到右 +1）`，`mixer-pan-value` 显示 **`居中`/`左 40%`/`右 30%`**）；**透亮度** `[data-testid="mixer-tone-brightness"]`（-12..12 步 0.5，aria `透亮度（dB）`，`mixer-tone-brightness-value` `+6.0 dB`）；**干湿度** `[data-testid="mixer-tone-wet"]`（UI 0..100 步 1，aria `干湿度（%）`，`mixer-tone-wet-value` `50%`；导出 `wet`=值/100）。
  - 默认折叠时 `mixer-fx-panel`/`mixer-pan`/`mixer-tone-brightness`/`mixer-tone-wet` **均不在 DOM**。
- **Master 横向行**：`<article class="track-row master-row" data-testid="master-row" data-kind="master">`（全宽 1020×88；内层 `.tr-main` 另带 `data-testid="channel-master"` 兼容旧选择器）；左列：色点+`Master`+`OUT`/`L / R` + 副标题 + **`[data-testid="master-volume"]`**（主音量 -60..+6 步 0.5，aria `主音量（dB）`，`master-volume-value`）；右列：`导出格式 WAV · 参与导出 N / M 条 · 保存至 项目 exports` + 提示；**无 fx-toggle / M / S / 删除 / 透亮度 / 干湿度**。
- 实时/导出不变：滑块 `setTargetAtTime` 不重启（真实 Electron：播放中 透亮 +6→+3、干湿 50→40、pan -0.4→-0.2，`data-playing` 保持 true、进度继续）；导出页 `subtab-mixer-export`/`subtab-panel-export`/`action-primary` 不变；`__mcLastExport.tracks[] = {stem_id,gain_db,pan,muted,brightness_db,wet}`（响度→`gain_db`）不变；真实导出实测成功（`exports/mix_20261228_223628.wav`，日志 `音轨「伴奏」… 增益 -3.0 dB，声像 -0.20，透亮度 +3.0 dB，干湿度 40%`）；`resetTrack` 清 4 项；导出页不渲染轨道行（一次一屏）；工具混音台同样横向行、空态无子页签/底栏、添加文件后出现轨道行+Master。

### 2) 底栏：68px 单行摘要 + 42px 主按钮 / 36px 次按钮

- `--actionbar-h: 68px`；`[data-testid=actionbar]`：`position: fixed; left: var(--sidebar-w); right:0; bottom:0; height: 68px`；`bottom===innerHeight`、`left=212`（1280/1440）；opacity-only 入场；**单行摘要**（无第二行；`actionbar-summary-2` 全部移除；`.ab-row` 仅作 `display: contents` 兼容包裹）。
- 按钮：`[data-testid=action-primary]` **高 42px**（padding 0 18px / font 13.5 / min-width 138 / radius 7）；底栏内 `.ab-actions` 中非 primary 的 `.btn/.btn-sm/.btn-ghost/.icon-btn` **高 36px**（padding 0 12 / font 12.5）。
- 摘要 chips：**高 24px / 11px 字**，单行 `gap 5px`，`overflow:hidden`；`.ab-chip.ab-fixed` 不压缩（关键数据）；`.ab-chip.ab-shrink`（min-width 56，内 `.ab-ell` 省略 + `title`）；`.ab-chip.ab-opt` 在 **≤1360px 隐藏**（次要数据，1440 显示）；`.ab-ell` 省略 + `title`；行不换行、`scrollWidth<=clientWidth`、无芯片越界、页面无横向溢出。
- 留白/Toast：`html.has-actionbar #app .page-wrap { padding-bottom: calc(var(--actionbar-h)+40px) }` = **108px**；`html.has-actionbar .toast-host { bottom: calc(var(--actionbar-h)+20px) }` = **88px**（实测 toast.bottom=712 ≤ bar.top=732）。
- **Voice（项目/工具）单行**：`源 …`、`音色 …`、`保存点 …`、`去电音 开/关`、`参数 变调 0 · 索引 0.75 · 保护 0.33 · rmvpe`（title 含「半音/相似度/保护」全称）、`结果 N 条`（工具 `N 个`）；**≥1361 才显示** `.ab-opt`：`预设 自然`（应用预设时）、`输出 当前项目`/`tools/convert/`、`修复 只修长 S/SH 高频（模型/素材第一）`（转换后变 已修复 N 段 / 未检出长 S/SH 片段 / A/B 关闭（不修复） / 失败已回退（保留原转换））；不可转换时固定 `提示 <blockReason>`。工具转换完成后自动切「转换结果(N)」并 `结果` 更新。
- **Mix（项目/工具）单行**：`[data-testid=transport]`（播放/停止/时间/进度/EQ；`transport*` 全部保留，高 28 与摘要同行）与 `发声 N/M`、`主音量 0.0 dB`、`格式 WAV/MP3`、`音色 <摘要>` 同排；独奏时 `独奏 N`；**≥1361 才显示** `保存 项目 exports`/`工作区 exports`；音色摘要：无设置 `透亮度/干湿度 0（与旧输出一致）`，有设置如 `伴奏 透亮 +6.0 dB / 干湿 50%`（多轨 `、` 连接，超长省略 + title 全量）。
- **frontend-b 页面单行**（4 页 22:35:35 版）：新建=`原唱 …`·`项目 …`·`创建后自动分离|仅导入`·`默认选项 …`·状态（阻塞/缺资源/就绪）；分离台=`选项 …`·`原曲 …`·`已有 N 条分轨`·`临时项目|待导入`·状态；项目分离=`选项 …`·`原曲 …`·`已有 N 条分轨`·`正式项目`·状态（**`转换轨 N 条` 为 `.ab-opt`，1440 才显示**；警告长文案 1280 省略+title）；训练=`素材 N 项`·`模型 …`·`N 轮 · 每 N 轮保存 · F0`·`模型库 N`·`已选源 …`·提示；关键 chips `.ab-fixed` 不裁剪（原曲+时长/模型名/选项完整），长警告/提示 1280 省略+title。
- 首页/项目列表/设置：无底栏（不设 `has-actionbar`）。

### 3) v0.2.2b/c 测试记录（最终 dist `0ukKQ5gD` / `CZO3xZb3`，22:36）

- **Mock E2E（22:36 版 `0ukKQ5gD`；v0.2.2d 最终版重跑 v22d 61 + v22e 150 = 211 断言全 PASS，v22f 110 于 22:36 版通过，frontend-b 文件未改）：315 断言全 PASS、零 JS 错误**：
  - `/tmp/mc-e2e-v22e.mjs`（150）：Voice 项目 1280/1440 单行（chips=源/音色/保存点/去电音/参数/结果；1280 隐藏 输出/修复，1440 显示 预设/输出/修复、参数随预设变 0.50/0.50）、工具 Voice（结果 0 个→1 个、1440 输出 tools/convert/）；Mix 项目（transport 与 `发声 2/4`/主音量/格式/音色 同排；设音色后 `音色 伴奏 透亮 +6.0 dB / 干湿 50%`；1440 保存 项目 exports）；工具 Mix（1440 保存 工作区 exports）；bar 68/42/36/摘要单行/无 summary-2/留白 108/Toast 88/无溢出。
  - `/tmp/mc-e2e-v22d.mjs`（55）：横向行 4 轨 1020×88 + Master 1020×88、全宽/横向/等高/堆叠、`.ch-fader`=0、旧类保留；`mixer-volume`/`master-volume` 属性；行内波形 637×52；FX 默认 DOM 无 pan/tone/panel；展开单开互斥、再点关闭、行高 88→194；设 左 40% / +6.0 dB / 50% → 数值与按钮摘要 `特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%`、底栏音色摘要同步；重置 4 项归零；播放中调 FX 不重启；行波形播放中拖动（落点 0.55、playing 保持 true、续播）；导出 payload `gain_db=-3/pan=-0.2/brightness_db=3/wet=0.4`；Toast 不压 68px 底栏（712≤732）；1440 行 1180×88 无溢出；工具混音台横向行/默认折叠/files payload。
  - `/tmp/mc-e2e-v22f.mjs`（110）：新建/分离台/项目分离/训练 1280+1440 单行（无 summary-2、chips 同行、无越界、关键数据、bar 68/42/36、留白 108、toast 88、无溢出）；首页/项目/设置无底栏且无溢出。
  - 截图：`/tmp/mc-shots/v22e-01..05-*.png`、`v22d-01..05-*.png`、`v22f-01..05-*.png`。
- **真实 Electron（最终 dist，真实后端 0.2.2，隔离 workspace 副本中真实项目「庐州月」5 轨）**：**111 断言全 PASS** —— Voice 68px 单行（`源 人声（已去混响/降噪）| 音色 Naiteiy_music_train | 保存点 naiteiy_best | 去电音 开 | 参数 变调 0 · 索引 0.75 · 保护 0.33 · rmvpe | 结果 3 条`）+ 源声拖动；Mix 5 条横向行 1020×88 + Master 1020×88、无竖推子、FX 默认折叠/展开/互斥/`左 40%`/+6.0 dB/50%/-3.0 dB、播放中滑块不重启（0→0.004 继续）、行波形拖动（中途 0.419 → 松手续播 0.5500、playing 保持 true）、**真实导出成功** `exports/mix_20261228_223628.wav`（payload `gain_db:-3, pan:-0.2, brightness_db:3, wet:0.4`；日志 `音轨「伴奏」：… 增益 -3.0 dB，声像 -0.20，透亮度 +3.0 dB，干湿度 40%`）、导出页签结果卡；项目分离（`选项…|原曲 许嵩 - 庐州月.ncm · 4:16|已有 5 条分轨|正式项目|重新分离会清空…`）、训练（`模型 我的音色 2026-12-28` 完整）、新建 68px 单行；全部页面留白 108/Toast 88/无溢出/无 JS 错误。截图 `/tmp/mc-fe-electron-shots-v22c/fe-v22c-01-voice-68bar-single-row.png`、`02-mixer-rows-5tracks.png`、`03-mixer-fx-open.png`、`04-mixer-playing-fx.png`、`05-mixer-export-result.png`、`06-separate-single-row.png`、`07-train-single-row.png`、`08-new-single-row.png`。
- **外部**：QA 已按 22:34 候选启动全链路并会在 22:36 最终版重跑；devmgr 第二轮复核（84px 中间版 1280 125/125、1440 全过、可见窗口 8/8）已确认底栏改造，随后按最终 68px 横向行跑 1440+1280+可见窗口；frontend-b 自测 99/99（单行/关键 chips 0 裁剪）。

### 4) 已知事项（v0.2.2b/c）

- 混音通道/transport 拖动仍为「播放中保持播放、松手一次性 seek 到落点」（拖动中音频按旧位置、指针/时间/进度跟手）；暂停时松手仍暂停。预览卡 End=停末尾、Home=从 0 播放。
- 1280×800 下底栏次要 chip 隐藏（`.ab-opt` ≤1360：预设/输出/修复提示/保存位置/转换轨条数），需完整信息可看 1440 或各 chip 的 `title`/导出页；关键数据（源/音色/保存点/去电音/参数/结果；transport/发声/主音量/格式/音色）始终显示；名称类超长省略+title；长警告/提示 1280 省略+title。
- 混音台 5 轨+Master 在 1280×800 可视区需纵向滚动（约 6×88+8×5=568px + 上方头部）；不挤压、行完整；1440×920 同。
- 导出 payload/字段/日志与后端 `export_mix` 完全一致；`window.__mcLastExport` 为调试/QA 只读全局；旧 v0.2.1/v0.2.2 中间版选择器 `.ch-fader`/`channel-master`（根）/`actionbar-summary-2`/84px 两行/竖向通道条已废弃（`channel-master` 作为 Master 行内层保留兼容；`master-row` 为根）。
- **已知次要外观（P3，不阻塞，不重建）**：1440 下 `project-separate` 的 `转换轨 N 条`（`.ab-chip.ab-opt`，未加 `.ab-fixed`）可能被压缩为 `转… N 条`，同时长警告在 1440/1280 下按可用宽度省略（如 `…操作前会再…`）；二者均带 `title` 全文，所有关键数据（原曲+时长/模型名/选项/分轨数/正式项目/模型库/已选源）在 1440 与 1280 均完整显示；后续如需一致优化可在该 chip 补 `.ab-fixed`（需重建 dist，本次冻结不做）。
- 上一节 A–G 中「竖向通道条、弹性通道条、84px 两行底栏、motion 动画」等描述已被本最终版取代；波形拖动语义、DSP 配方/同律、子页签组件、导出字段等仍以 A–G 为准（其中底栏高度/Toast/留白数值以本节 68/88/108 为准）。

---

## v0.2.2 增量（波形拖动 · 透亮度/干湿度 · 子页签+底栏布局重做）

> 对应 `docs/CONTRACT_V2.md` §8、`docs/MIXER_DSP.md`（前后端同配方）；用户反馈：① 所有预览波形可鼠标拖动进度指针；② 混音台每轨新增「透亮度」与「干湿度」，实时预览 + 导出一致；③ 卡片布局重做（子页签 + 吸底操作栏 + 等高卡片）。
> 写范围：frontend：`Waveform.vue`、`StemCard.vue`、`VoiceWorkbench.vue`、`MixWorkbench.vue`、`ModelLibrary.vue`、`SubTabs.vue`(新)、`BottomActionBar.vue`(新)、`audition.ts`、`mixer-engine.ts`、`types.ts`、`mock-bridge.ts`、`ToolVoicePage.vue`、`ToolMixerPage.vue`、`ProjectDetailPage.vue`、`main.css`、`docs/UI_NOTES.md`；frontend-b：Home/Projects/NewProject/ToolSeparate/ToolTrain/Settings/ProjectSeparateStage（见其 READY 清单）。

### A. 波形拖动（Waveform + audition + 四类预览 + transport）

- **`Waveform.vue` 重写交互**：`pointerdown`（`setPointerCapture`、立即把指针移到按下位置、`preventDefault`）→ `pointermove`（rAF 节流，`data-progress`/指针跟手）→ `pointerup`（`scrub-end`）/`pointercancel`/`lostpointercapture`（`scrub-cancel`）；`cursor: grab / grabbing`、`touch-action: none`、`user-select: none`、`@click.stop`（拖源声波形不再误切换选中源）。播放指针为独立 `.waveform-head`（`data-testid="waveform-head"`，`left=progress*100%`；canvas 只画柱）。
- **事件**：`scrub-start(ratio)` / `scrub(ratio)` / `scrub-end(ratio)` / `scrub-cancel()` / `seek(ratio)`（键盘）。**可访问性**：`role="slider"`、`tabindex="0"`、`aria-label`（如「人声 波形（可拖动定位）」）、`aria-valuemin=0`、`aria-valuemax=100`、`aria-valuenow`、`aria-valuetext`（`0:03 / 0:14（42%）`）；键盘 ←/→ ±2%、PageUp/PageDown ±10%、Home→0、End→1（**预览卡 End 停末尾不播放**，见下）。
- **数据属性（自动化）**：根 `data-testid="waveform"`、`data-waveform-id`、`data-stem-id`（StemCard/Voice 源声/转换轨）、`data-track-id`（Mix 通道）、`data-kind`（`instrumental|vocals|speaker|chorus|converted|file`）、`data-progress`（0..1 三位小数）、`data-duration`（秒）、`data-playing`、`data-dragging`、`data-seekable`（可交互时 `"true"`；conv 卡加载中为 `"false"`）。
- **预览卡片（`StemCard` 分轨/转换轨、Voice 源声卡、Voice 转换轨卡）**：
  - 按下：若正在播放先 `pauseAudition()`；拖动期间只移动指针（`data-dragging="true"`、卡片 `data-playing="false"`，时间/`data-progress` 立即跟手）。
  - 松开：`playStemFrom(pid, stemId, ratio, label)`（`audition.ts` 新增 `startAuditionAt` / `playStemFrom` / `playFileFrom`；未加载则加载后从落点播放）；加载/缓存音频后从落点继续；单例 audition 语义不变。
  - 卡片根：`.stem-card` / `.source-card` / `.conv-card` 带 `data-playing`、`data-paused`、`data-stem-id`、`data-kind`；时间显示 `[data-testid="audition-time"]`（文本 `0:03 / 0:14`，位于 `.sc-meta` / `.src-dur` / `.conv-dur`；拖动中即跟手）；按钮 `aria-label` 仍为 `试听 X` / `暂停 X`（X=显示名：StemCard 音色名、源声名、转换轨音色名；真实项目源声如 `暂停 人声（已去混响/降噪）`）。
  - **键盘 End 行为（devmgr 反馈）**：`r >= 0.995` 时只暂停当前播放并把指针停在末尾（`pendingRatio` 保持 5s：`data-progress≈1`、`aria-valuenow=100`、卡片不播放、不会瞬间回到 0）；Home 仍从 0 播放（`StemCard.onWaveSeek`、Voice 源声/转换轨 `onStemSeek`）。
  - 输入：`StemCard` 与 Voice 源声/转换轨在加载成功后 `interactive=true`；`onScrubStart` 暂停、`onScrub` 更新 pending、`onScrubEnd` 调 `playStemFrom`；`pendingRatio` 在真实播放进度接近落点后让位给真实进度，否则短暂保持（1.6–1.9s）。
- **混音台（通道波形 + transport 进度条）**：
  - 通道波形：`@scrub-start` 记录 `scrub={source,ratio}`；`@scrub` 实时更新指针/时间显示；`@scrub-end` 调 `seekTo(ratio*total)`。**播放中 `data-playing` 保持 true（不暂停、不重启页面/通道），松手从落点继续播放；暂停时只移动指针、松手仍暂停**；键盘 `seek`：播放中 `seekRatio`（保持播放），暂停时 `seekTo`。
  - transport：原 `<input type=range>` 改为自绘进度条 `[data-testid="transport-progress"]`（`role=slider`、`tabindex=0`、`aria-label="播放位置（秒）"`、`aria-valuemin/max/now`、`aria-valuetext`、`data-progress`、`data-dragging`、`data-playing`；真实 pointerdown→move→up 可拖；←→ ±2% / PageUp/Down ±10% / Home / End；播放中保持播放、松手从落点继续；暂停只移指针）。
  - transport 其余：`[data-testid="transport"]`（根，`data-playing`）、`[data-testid="transport-play"]`（`aria-label="播放"`/`"暂停"`）、`[data-testid="transport-stop"]`、`[data-testid="transport-time"]`（`0:00.0`）、`[data-testid="transport-total"]`、`[data-testid="transport-playing"]`（播放中 EQ 指示）。
  - 混响尾部：短轨 Convolver 会响到 transport 结束（总时长）再随 `stop()` 停止，与后端 `n_out=total` 截断一致。

### B. 混音台「透亮度 / 干湿度」+ 声像/电平同律（前后端同配方）

- **UI**：每个非 Master 通道条新增两行：
  - 透亮度 `input[type=range][data-testid="mixer-tone-brightness"]`：`min=-12 max=12 step=0.5`，`value`=dB（默认 0），`aria-label="透亮度（dB）"`，`data-track-id`、`data-value`；显示 `[data-testid="mixer-tone-brightness-value"]`（`+6.0 dB` / `0.0 dB` / `-3.0 dB`）。
  - 干湿度 `input[type=range][data-testid="mixer-tone-wet"]`：**UI 值=百分比 0..100 整数**（`min=0 max=100 step=1`，默认 0），`aria-label="干湿度（%）"`，`data-track-id`、`data-value`（百分比）；显示 `[data-testid="mixer-tone-wet-value"]`（`40%`）；**导出 payload 的 `wet` = 百分比/100（0..1）**。
  - 重置按钮 `[data-testid="channel-reset"]`（文案「重置」，`aria-label="重置 X 音量、声像、透亮度与干湿度"`）：同时清音量 0 / 声像 0 / 透亮度 0 / 干湿度 0（`isChannelDefault` 时禁用）；Master 无音色/干湿行（提示「在各轨道调节」）。
  - 通道根：`article.channel.channel-strip` 带 `data-testid="channel"`、`data-track-id`、`data-kind`、`data-playing`（仅非静音轨发声时为 true）；Master 为 `[data-testid="channel-master"]`、`data-kind="master"`。数值/滑杆 aria 用音色名/轨名。
- **`mixer-engine.ts` DSP 链（最终实现，与 `backend/mixer.py` 逐点对齐）**：
  `BufferSource → BiquadFilter(highshelf, 3200 Hz, Q=0.7071, gain=brightnessDb) → GainNode(fader dB, 有效增益) → upmix GainNode（mono: ×0.70710678 且 channelCount=2/explicit/speakers；stereo: ×1）→ ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2) → dry Gain(1-wet) → master；merger → Convolver(IR, normalize=false) → wet Gain(wet) → master；master Gain(master_gain_db) → destination`。
  - **声像同律（P1，lead 裁决）**：移除 `StereoPannerNode`（其对立体声中心 −3.01 dB）；改用 `gl=min(1,√2·cos((pan+1)π/4))`、`gr=min(1,√2·sin((pan+1)π/4))`（与后端 `_pan_gains` 同式：pan=0→(1,1)、-1→(1,0)、+1→(0,1)、-0.6→(1.0,0.437)）；mono 先 ×0.7071 上混、stereo 原样；实时拖动 pan 用 `setTargetAtTime` 更新 GainL/GainR（不重启）。devmgr OfflineAudioContext 实测 mono/stereo × pan∈{0,±0.6,±1} 与后端一致。
  - **混响 IR**（`buildReverbIR(ctx)`）：总长 1.2s（含 20ms 预延迟；44.1k 时 52920 = 882 零 + 52038 噪声）；xorshift32（先推进再取噪声；左 seed `0x4D435631`、右 `0x4D435632`）；`noise = state/2147483648 - 1`；`env = exp(-6.9078*k/n)`；`fade = min(1, k/(0.005*sr))`（浮点比值）；一阶低通 `y += 0.5*(x-y)`；每声道 `sum(y²)=1` 归一化；写入 `[pre+k]`；IR 缓存按 AudioContext 复用；`ConvolverNode.normalize=false`（否则湿声电平与导出不一致）。
  - **实时**：`tracks` 的 `[gainDb, pan, brightnessDb, wet, muted, solo]` 变化 → `applyLive()` 对 `shelf.gain / gain.gain / gainL.gain / gainR.gain / dry.gain / wetGain.gain` 全部 `setTargetAtTime(…, SMOOTH=0.012)`；**不重启播放**（真实 Electron 实测播放中调滑块 `data-playing` 保持 true、进度继续；devmgr `createBufferSource` 计数不变）。
  - **导出**：`exportTracks()` 每项新增 `brightness_db`（round 0.1）与 `wet`（0..1，round 0.001），`pan` 仍 -1..1；`resetTrack` 清 4 项；`brightness` clamp [-12,12]、`wet` clamp [0,1]；旧数据/缺省 0 为恒等。
- **导出 payload 与 mock**：
  - `MixWorkbench.onExport()` 构造与后端 `export_mix` 一致的 payload，并在提交前写入 **`window.__mcLastExport = { mode:'project'|'files', payload, at }`**（`window.musicCover.api` 冻结，供 QA/诊断读取）；项目模式 `tracks[] = {stem_id, gain_db, pan, muted, brightness_db, wet}`；文件模式 `files[] = {path, gain_db, pan, muted, brightness_db, wet}`；`format`、`master_gain_db` 不变；导出入口在底栏 `[data-testid="action-primary"]`（文案 `导出混音（WAV）` / `导出混音（MP3）`）；点击后自动切到「导出」页签，完成后 `.export-result` 显示文件名/路径/相对路径/在文件夹显示/复制路径/继续调整/返回混音。
  - mock `runExport`：解析并 clamp `brightness_db`/`wet`（缺省/null/'' → 0；非数字 → 中文错误 `导出失败：音轨 X 的 brightness_db/wet 无效…`）；日志逐轨写 `音轨「X」：透亮度 +3.0 dB，干湿度 55%` + `音色处理：N 轨启用…`（0/0 时写「与旧输出一致，跳过处理」）；result 追加 mock-only `applied_tracks` / `applied_files` 回显；`rel/path/duration/format` 不变。真实后端 `export_mix` 字段/日志同口径（pipeline task-24）。

### C. 布局重做：SubTabs + BottomActionBar + 等高卡片（1280×800 / 1440×920）

- **`SubTabs.vue`（新，共享组件）**：props `{ tabs: {key,label,count?,icon?,badge?,badgeClass?,disabled?,title?,testid?}[], modelValue, ariaLabel?='子页签', variant?:'underline'|'segmented'='underline', testidPrefix? }`；emits `update:modelValue(key)`、`change(key)`；`role=tablist/tab`、`aria-selected`、roving tabindex、←→↑↓/Home/End；容器 `data-testid="subtabs"`；tab `data-testid` = `item.testid` || (`testidPrefix` ? `subtab-${prefix}-${key}` : `subtab-${key}`)；**count 显示为 `(N)`**，以 `data-subtab-count="N"` 暴露（**不再使用 `subtab-*-count` 的 data-testid**，避免与 `[data-testid^=subtab-]` 冲突）；激活态 `.active` + `aria-selected="true"`。父级用 `v-if` 只渲染激活面板：`<section class="subtab-panel" role="tabpanel" :id="'subtab-panel-'+key" :aria-labelledby="'subtab-'+key" :data-testid="'subtab-panel-'+key">`。
- **`BottomActionBar.vue`（新，共享组件）**：`Teleport to="body"` + `position: fixed; left: var(--sidebar-w); right: 0; bottom: 0; height: var(--actionbar-h)=60px; z-index:45`（**不随滚动/transform 漂移**）；实色 `#2a2a2d` + 顶部 1px 发丝线 + 轻阴影；**入场动画仅 opacity（无 translateY）**，首帧即贴视口底（消除自动化 +6px 瞬态）。props：`summary?`、`primaryLabel?`、`primaryDisabled?`、`primaryLoading?`、`primaryLoadingLabel?`、`primaryTitle?`、`primaryIcon?`、`primaryTestid?='action-primary'`、`primaryClass?`、`ariaLabel?='底部操作栏'`、`testid?='actionbar'`；emits `primary`；slots：`#summary`（左，摘要；全局类 `.ab-chip`/`.ab-chip.ok`/`.ab-chip.warn`/`.ab-chip b`/`.ab-label`/`.ab-sep`；`.ab-summary` 单行溢出省略）、`#actions` 与默认插槽（右，附加按钮，渲染在内置主按钮之前）；传 `primaryLabel` 时组件渲染主按钮 `data-testid="action-primary"`（loading 显示 spinner）；也可自行在 `#actions` 渲染主按钮并加 `data-testid="action-primary"`（不传 `primaryLabel`）。挂载时给 `<html>` 加 `has-actionbar`（计数支持多个）；`main.css`：`html.has-actionbar #app .page-wrap { padding-bottom: calc(var(--actionbar-h) + 40px) }`（内容底部留白，不被遮挡）；`html.has-actionbar .toast-host { bottom: calc(var(--actionbar-h) + 20px) }`（Toast 位于底栏上方：实测 toast.bottom=720 ≤ bar.top=740 @1280×800）。
- **`main.css` 新增布局层**：`:root { --actionbar-h:60px; --subtab-h:38px; --card-gap:12px; --page-gap:14px; --grid-gap:12px }`；`.subtab-panel`/`[role=tabpanel]`（单列 stack，一次一屏）；`.equal-grid` + `.cols-2/.cols-3/.cols-4`（`align-items: stretch` 等高、`min-width:0`、`height:100%`；≤860 两列、≤560 单列）；`.panel-toolbar`；`#app .page-wrap { gap: var(--page-gap) }`；≤1024 `--sidebar-w: 60px`（与 SidebarNav 折叠一致，底栏左边界跟随）。
- **Voice 阶段 & 工具音色（`VoiceWorkbench.vue`）**：子页签 `转换 | 模型库 (N) | 转换结果 (N)`（prefix `voice` → `subtab-voice-convert/models/results`；面板 `subtab-panel-convert/models/results`）；一次只渲染一个面板；`转换` 面板单列（源选择/上传 + 参数卡，去电音+自然预设保留；主按钮移至底栏，参数卡仅保留提示行）；`模型库` 面板内 `ModelLibrary` 全宽；`转换结果` 面板含项目结果（去电音横幅 `.de-result`、`.conv-grid`）或文件结果/历史/空态（项目无结果时等高 EmptyState + 「去转换」）。底栏摘要 chips：`源 …`、`音色 …`、`保存点 …`、`去电音 开/关`、`预设 自然（少电音）`（按需）、`提示 <blockReason>`（不可转换时）；主按钮 `转换为所选音色（N 条）` / `转换为新文件`（loading、disabled+title 同旧语义）；`#actions` 加「结果」快捷按钮（带数量 badge）。转换完成自动切到 `转换结果` 页签；**默认模型/保存点自动选择**（因模型库不再常驻挂载：模型加载/项目切换/选择失效时选 preferredModelId（`?model=`）或首个有保存点模型的 active 保存点，`pickDefaultSelection`）；`activeTab` 变化时 `scrollMainToTop()`；切换页面/项目时清理 pending/试听。
- **`ModelLibrary.vue`**：全宽等高适配：`.ml-list` 改为 `grid-template-columns: repeat(auto-fit, minmax(460px, 1fr))`（≥2 模型在 1280 为 2 列；≤900 单列），`align-items: stretch` + `.ml-model{height:100%}`；保留全部功能/文案/aria（导入、试听、设为当前、删除、保存点单选框 `.ml-cp.selected`、空态、工具栏）。
- **Mix 阶段 & 工具混音台（`MixWorkbench.vue`）**：子页签 `混音 (N) | 导出`（prefix `mixer` → `subtab-mixer-mix/export`；面板 `subtab-panel-mix/export`）；上方保留互斥/加载/错误提示（全宽）。`混音` 面板：**通道条全宽等高**（`.channels` 占满内容宽；`.channel{flex:1 1 150px; min-width:150px; max-width:270px}`、Master `min-width:136px; max-width:190px`；5 轨+Master → 6 条等高 461px、`scrollWidth=clientWidth=1018` 无需横向滚动；通道内新增透亮度/干湿度行、`.ch-name` 2 行、`.ch-sub` 2 行、`.ch-wave` 内 `Waveform` 可拖动、`.ch-reset`）。`导出` 面板：`.equal-grid.cols-2` 两卡等高——左「导出设置」（格式 WAV/MP3 单选、参与导出/主音量/时长/保存位置统计、独奏/加载失败提示、默认静音轨提示、音色处理说明、`JobProgress`、可导出提示），右「导出结果」（`.export-result`：完成态/路径/复制/在文件夹显示/继续调整/返回混音；空态 `.export-empty` 占位 + 操作提示；`.tips-list`）；导出自动切到导出页签并显示结果。底栏：`#summary` 内嵌 transport 条（`[data-testid=transport]` 播放/停止/时间/进度条/播放 EQ/独奏 chip/发声计数），`#actions`「导出面板/混音面板」切换按钮，主按钮 `导出混音（WAV/MP3）`（`canExport` 禁用 + title 说明原因；loading `正在导出…`）；无音轨时显示 EmptyState 且不渲染底栏。
- **`ProjectDetailPage.vue`**：头部/阶段条/进度保持；去除标题行重复「已导出」胶囊（阶段胶囊已显示，QA P2）；`.pd-stage` 加 `data-testid="stage-content"`；各阶段组件自带子页签+底栏（分离阶段=frontend-b `ProjectSeparateStage`；音色=VoiceWorkbench；混音=MixWorkbench）；`page-wrap` 底部留白由全局 `has-actionbar` 处理。
- **工具页**：`ToolVoicePage` 仅 PageHeader + VoiceWorkbench + 提示卡（全宽、无左右列）；`ToolMixerPage` 保留空态 DropZone / `.tm-bar`（添加/清空/文件名）+ MixWorkbench（文件模式）+ 页脚；`data-testid="page-tool-voice"` / `page-tool-mixer`；空态无底栏，加载音轨后出现底栏。
- **frontend-b 页面（7 文件，同套组件）**：Home 四分区全宽（`home-stats` 4 等宽卡 / `home-recent` / `home-tools` / `home-tasks`）；Projects（`projects-summary`/`projects-grid` 等高网格）；NewProject（`new-upload`/`new-settings` 单列 + 底栏「创建项目并开始分离」）；Settings（`settings-engines` 2×2 等高 + `settings-deps/data/about/advanced`，无底栏）；ToolSeparate/ProjectSeparateStage（`subtab-separate-settings/results`、`separate-options`/`separate-results`/`tool-separate-*` + 底栏「开始/重新分离」）；ToolTrain（`subtab-train-settings/models`、`train-sources`/`train-models` + 底栏「开始训练」）；Home/Projects/Settings 无底栏。`ProjectSeparateStage` 内 StemCard 波形可拖动（本次已接通）。

### D. 版本 / mock / 其它

- 版本 0.2.2：`web/package.json`、`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App.vue` splash/无桥接说明、`mock-bridge` `state.version`/`ping`/`versions.app` 均 0.2.2（根/backend/electron 由 infra 同步）。
- mock 保留 v0.2.1 hooks；`?delectric`/`?legacy` 仍可用；新增导出 payload 回显与日志（见 B）。
- 未改 `electron/`、`backend/`、`scripts/`、root `package.json`；未改 frontend-b 的文件。

### E. 测试记录（v0.2.2）

- **Mock 浏览器 E2E（`/tmp/mc-e2e-v22.mjs`，最终 22:14 dist + `dist-mock`）**：**165 断言全 PASS、零 JS 错误**（真实 CDP `Input.dispatchMouseEvent` 鼠标事件）：
  - A. Voice 项目：3 页签仅渲染激活面板、`(N)` 计数、`data-subtab-count`；底栏 fixed（1280→bottom=800/left=212/h=60；1440→920）、`has-actionbar`、无横向溢出；**源声拖动**（0.25→0.65：拖动中 `data-progress=0.65`/`data-dragging=true`/卡片暂停；松开 playing=true、进度从 0.65 续播、按钮变 `暂停 人声`、时间 `2:11 / 3:06`、选中态未丢）；键盘 → +6%、**End→`data-progress=1`/`aria-valuenow=100`/不播放/时间 `3:06 / 3:06`**、Home→从 0 播放；模型库 2 列等高（283/283）；转换轨拖动（0.3→0.6）→松开续播、单例仅 1 卡播放；1440 布局。
  - B. 分离阶段：`subtab-separate-results` + 底栏；StemCard 伴奏波形 0.2→0.55 → 松开 playing、`data-progress≈0.61`、`暂停 伴奏`、`0:08 / 0:14`。
  - C. Mix 项目：5 通道（4 轨+Master）、`data-testid=channel`×4+`channel-master`、等高 461、全宽无滚动；透亮度/干湿度默认/范围/aria/数值/重置（0/0/0/0）；播放中调滑块不重启（progress 0.052→0.118）；transport 拖动（playing 保持 true、落点 0.62、松手续播、之后继续推进）；暂停时 drag 仅移指针（停在 0.48 仍暂停）；通道波形暂停/播放中拖动（播放中保持 true、落点 0.7/0.55 续播）；**导出**：`window.__mcLastExport` payload（`brightness_db=3, wet=0.55` / `-3, 0.25`）、任务 `applied_tracks` 回显、日志含 `透亮度 +3.0 dB，干湿度 55%`、自动切导出页签、`.export-result`；Toast 不压底栏（720≤740）；1440 无溢出。
  - D. 工具：音色（摘要 `源 新歌 / 音色 星野 · 温柔女声 / 保存点 第 60 轮 · step 1200 / 去电音 开`、`转换为新文件` → 自动切结果页签 `(1)`、结果卡音色名、1440）；混音台（空态无底栏 → 选文件后底栏；导出 `files` payload `brightness_db=4, wet=0.3`、`applied_files`、日志；1440）。
  - E. 其它：首页 4 等宽卡/无底栏；项目/新建/分离台/训练/设置 1280 无横向溢出；新建/分离/训练 底栏 fixed；分离/训练子页签存在；首页 1440 无溢出。
  - 截图：`/tmp/mc-shots/v22-01..18-*.png`（Voice tabs/拖动/模型库/结果、StemCard、Mixer 默认/滑块/播放/transport/导出/Toast/1440、工具、首页/各页）。
- **真实 Electron 自测（最终 22:14 dist，真实后端 0.2.2，隔离 workspace 副本中真实项目「庐州月」5 轨：伴奏 / 人声（已去混响/降噪）/ test01 / Naiteiy_tain_mic / Naiteiy_music_train）**：**41 断言全 PASS** —— Voice 子页签/底栏(bottom=800,left=212,h=60)/源声拖动(0.65→播 2:46/4:16)/转换轨拖动(0.6→播 2:33/4:15)/单例/模型库 3 模型网格；Mix 6 通道等高 461、`sw=cw=1018` 无横向滚动、底栏 transport、透亮度/干湿度滑块(默认/范围/数值)、播放中调滑块不重启、transport 拖动(playing 保持 true、落点 0.62 续播)、通道波形暂停/播放拖动、重置 4 项、导出页签与底栏主按钮；无 JS 错误。截图 `/tmp/mc-fe-electron-shots-v22/fe-v22-01..06-*.png`（`fe-v22-04-mixer-5tracks.png` 5 轨+Master 全宽；`fe-v22-01-voice-source-drag.png`；`fe-v22-05-mixer-playing-tone.png` 透亮度 +6/干湿度 40% + 播放中；`fe-v22-06-mixer-export-tab.png`；`fe-v22-02/03`）。
- **外部验证**：devmgr 用 OfflineAudioContext 逐值验证 pan 同律（mono/stereo × pan）与 IR/shelf/干湿/链序/applyLive/exportTracks ✓，并独立真实 Electron E2E 通过；pipeline 后端 13/13、QA DSP 8/8 通过；frontend-b 真实 Electron 自测 122/125（3 项为 `ab-in` +6px 瞬态，本最终版已改 opacity-only 消除）；QA 将按最终 `index-BDvP9WaT.js` 重跑 layout/interact 并重拍截图。
- **`docs/MIXER_DSP.md`**（pipeline）含前后端同配方与 JS 参考实现；本实现 IR/高架/干湿/链序与之逐条对齐；按 lead 裁决的差异：声像用 splitter+GainL/R+merger + mono×0.7071（替代 StereoPanner），与后端 `_pan_gains`/ffmpeg 上混逐值一致。

### F. v0.2.2 选择器 / 文案速查（QA & 自动化）

- 子页签：`[data-testid=subtabs]`、`[data-testid=subtab-<key>]`（`aria-selected=true`+`.active`）；`[data-testid=subtab-panel-<key>]`（仅激活在 DOM）；count 用 `[data-subtab-count]` 或页签 innerText 的 `(N)`。键：Voice `subtab-voice-convert|models|results`；Mix `subtab-mixer-mix|export`；Separate `subtab-separate-settings|results`；Train `subtab-train-settings|models`。**用 `[role=tab]` 计页签数；不要用 `[data-testid^=subtab-]`（会同时命中 `subtab-panel-*`）**。
- 底栏：`[data-testid=actionbar]`（fixed，bottom=innerHeight，h=60，left=212）、`[data-testid=actionbar-summary]`、`[data-testid=action-primary]`；`<html class="has-actionbar">`；Toast `.toast-host` bottom=80（1280×800）。
- 波形：`[data-testid=waveform]`（`role=slider`、`data-progress`、`data-dragging`、`data-playing`、`data-seekable`、`data-duration`、`data-stem-id`/`data-track-id`/`data-kind`、`aria-valuenow`/`aria-valuetext`）、`[data-testid=waveform-head]`、`[data-testid=audition-time]`；卡片根 `.stem-card`/`.source-card`/`.conv-card` 的 `data-playing`/`data-paused`/`data-stem-id`/`data-kind`；播放按钮 `aria-label`：`试听 X`/`暂停 X`（StemCard 内按钮；源声 `.play-btn`）。
- 混音：`[data-testid=channel]`（`data-track-id`/`data-kind`/`data-playing`）、`[data-testid=channel-master]`；`input[data-testid=mixer-tone-brightness]`（`aria-label="透亮度（dB）"`，`data-track-id`/`data-value`）、`input[data-testid=mixer-tone-wet]`（`aria-label="干湿度（%）"`，UI 0..100）；数值 `[data-testid=mixer-tone-brightness-value]` / `[data-testid=mixer-tone-wet-value]`；`[data-testid=channel-reset]`；transport：`[data-testid=transport]`（`data-playing`）、`transport-play`、`transport-stop`、`transport-time`、`transport-total`、`transport-progress`（`data-progress`/`data-dragging`/`data-playing`、`aria-valuenow` 秒）、`transport-playing`；导出：`window.__mcLastExport`、`.export-result`、`.export-empty`、`.format-opt`；日志 `音轨「X」：透亮度 ±x dB，干湿度 n%`、`音色处理：…`；mock result `applied_tracks`/`applied_files`。
- frontend-b testid：`home-stats/recent/tools/tasks`、`projects-summary/grid`、`new-upload/settings`、`settings-engines/deps/data/about/advanced`（`data-engine`）、`tool-separate-source/options/results`、`separate-recent`、`project-separate-stage`、`separate-options/results`、`train-sources/models`；旧 `.stat-grid/.tool-grid/.project-grid/.engine-grid`、`.ml-list/.ml-model/.ml-cp.selected`、`.ch-name/.ch-sub`、`.rc-list`、`.de-result`、`aria-label="去电音修复（S/SH 电音，实验性）"`、`自然（少电音）`、`重置`、`#app-main` 等全部保留。
- 版本/图标：`.sb-ver`=`v0.2.2`；`brand-icon.svg`/`favicon.svg` 同 v0.2.1。

### G. 已知事项 / 限制（v0.2.2）

- 混音通道/transport 拖动采用「播放中保持播放、松手时一次性 seek 到落点」（拖动中音频仍按旧位置播放、指针/时间/进度跟手），避免拖动时反复重建音频节点造成卡顿；断言以松手后 `data-playing=true` 且 `data-progress ≈ 落点` 继续推进为准。暂停时松手位置停留落点且仍暂停。
- 预览卡键盘 `End` 为「停末尾」语义（不触发瞬间播放重置）；鼠标拖到最右端松开仍按正常松开逻辑从落点播放（会立刻播完回到 0）。
- 预览与导出 DSP 现为同配方（高架 3200Hz/Q0.7071、1.2s 确定性 IR/20ms 预延迟/归一化、干湿线性、声像 `_pan_gains`+mono×0.7071、短轨尾部按总时长截断）；Web Audio float32 与后端 float64 有 ~1e-7 级数值差，属容差；主观音色仍取决于模型/素材（见 `docs/DE_ELECTRIC.md`）。
- 无底栏页面（首页/项目列表/设置）不设置 `has-actionbar`；`page-wrap` 底部留白与 Toast 抬高仅在底栏存在时生效。切页签会把 `#app-main` 滚回顶部；同页内不同子页签内容高度不同属自然滚动，底栏位置不变。
- 工具混音台空态不显示底栏；添加音轨后出现；全部移除后回到空态。
- QA P2「06-project-mixer 头部两次已导出」已修（去重；阶段胶囊保留）；QA 截屏空白帧为 headless 时序，非产品问题。

---

## v0.2.1 增量（音色命名 · 去电音 · 极简图标 · 版本 0.2.1）

> 对应 `docs/CONTRACT_V2.md`（v0.2.1：§5/§6.6/§6.7）、`docs/DE_ELECTRIC.md`；用户反馈：① 混音台/项目/工具里的 converted 轨主标题显示**音色名**；② 增加**去电音修复**（S/SH 电音，实验性，默认开）+「自然（少电音）」预设；③ 新极简图标；④ 版本 0.2.1。

### A. 音色命名（converted 轨主标题 = 音色名）

- **Helpers（`src/lib/derived.ts`）**：`convertedToneName(stem)` = `model_label` 优先，否则 `label`，并去掉旧式 `… → ` 前缀（取最后一个 `→` 之后）；再回退 `model_id` / `'转换轨'`；`convertedCheckpointName(stem, state)` = 保存点 label（按 `model_id/checkpoint_id` 查）；`stemDisplayName(stem)`。
- **展示位置统一**：
  - 混音通道条（`mix-inputs.ts` → `MixWorkbench`）：`label` = 音色名；`subtitle` = `由「源人声」转换 · 保存点`；M/S/试听/推子/声像/删除/波形 `aria-label` 与确认弹窗均用音色名；互斥提示中的“较早转换版本”列表也用音色名；通道 `.ch-name` 允许 2 行、`overflow-wrap:anywhere`，`.ch-sub` 2 行显示来源+保存点；**通道条弹性宽度**（`flex:1 1 122px`、Master 108–128px、导出列 270px）→ 1280×800 下 5 轨（伴奏+人声+3 音色）+ Master 全部完整可见且无需横向滚动。
  - 项目分离阶段 `StemCard`：converted 标题=音色名；子标题 `由「源」转换 · 保存点`；源人声卡片“已生成 N 个转换版本：音色1、音色2”；删除确认/Toast/试听名均用音色名。
  - 项目音色阶段 `VoiceWorkbench`：转换结果卡 `.conv-label`=音色名（2 行）、子标题=来源+保存点；源人声已转换 chips `→ 音色名`（替代旧 `→ model_label`）；试听/删除 aria-label 用音色名。
  - 独立音色转换（`VoiceWorkbench` file 模式）：`convert_file` 结果 `label`=音色名；当前结果卡主标题=音色名、副标题 `由「源文件」转换 · 保存点`；历史列表主标题=音色名 + 来源/保存点副行；`ConvertFileResult` 扩展 `source_name/model_label/checkpoint_label/de_electric/de_electric_segments/de_electric_error` 并持久化到 `mc.v02.toolVoice.results`；旧持久化结果（如 `新歌 → test01`）经 `resultTitle()` 剥离箭头显示 `test01`。
- **旧数据兼容**：真实旧 workspace（`label: "人声（已去混响/降噪） → test01"`, `model_label: "test01"`）与更旧的无 `model_label` 数据（`?legacy=1` mock）均显示 `test01 / Naiteiy_tain_mic / Naiteiy_music_train` 等音色名，不显示箭头长前缀；T18 之后新转换的 `label/model_label` 直接为音色名。

### B. 去电音修复（S/SH 电音，实验性）+「自然（少电音）」预设

- **位置**：`VoiceWorkbench`（项目详情「音色」阶段与独立「音色转换」共用）参数卡内，模型/源选择下方。
- **复选框**：`aria-label="去电音修复（S/SH 电音，实验性）"`，**默认勾选**；选中显示 badge「已开启 · 默认」，关闭显示「已关闭（A/B 对比）」；`resetParams()` 恢复默认同时重新勾选。提交时 `convert` / `convert_file` 均带 `de_electric: true|false`。
- **文案（引用 DE_ELECTRIC）**：只修复长 **S/SH** 擦音的高频“电音”——用原始输入真实气声替换转换输出该片段高频，其余保持 RVC 输出、时长不变；**模型与训练素材质量仍是第一因素**；可取消勾选做 A/B；失败保留原始结果并提示；指向 `docs/DE_ELECTRIC.md`。
- **「自然（少电音）」预设**：参数卡头部按钮（`leaf` 图标）；点击设置 `protect=0.5、index_rate=0.5、f0=rmvpe、pitch=0`（原调），可继续手动微调；命中参数时按钮高亮（`.btn-primary`）并显示 `.preset-note` 说明（提示可关闭去电音做 A/B、或继续降 index_rate/提 protect）。
- **结果与日志**：
  - 项目模式：`convert` 结果 `{de_electric, de_electric_segments, de_electric_error?}`；结果区 `.de-result` 横幅显示：`已修复 N 个 S/SH 电音片段` / `未检测到需要修复的长 S/SH 片段（模型与素材质量仍是第一因素）` / `已关闭（A/B 对比）`（`.off`）/ 失败 `.warn`：`未能完成，已保留原始转换结果（error）`；Toast 同样按开/关/0 段/失败（warning）区分。
  - 文件模式：当前结果卡 `.de-line`（正常/`.off`/`.warn`）+ Toast；历史行 badge：`去电音 N 段` / `去电音关` / `去电音失败 · 已回退`，并在副行显示错误原因；持久化。
  - 日志：后端/ mock 均写入 `去电音修复：已修复 N 个 S/SH 电音片段…` / `未检测到长 S/SH 片段` / `去电音修复：关闭（A/B 对比）` / `WARNING 去电音修复失败，已保留转换结果：…`。
  - 失败回退：转换任务仍成功、转换轨/结果保留并高亮；`de_electric=false` + `de_electric_error`；UI warning + toast，不阻断。
- **字段对齐**：后端 T18 返回 `de_electric`（bool）、`de_electric_segments`（int）、`de_electric_error`（str，失败时），`convert_file` 还返回 `label`（音色名）/`model_label`；前端兼容缺省（无字段时视为未启用，不显示去电信息）。
- **Mock**：`runConvert` / `runConvertFile` 支持 `de_electric`，结果含 `de_electric/de_electric_segments/de_electric_error` 与仅 mock 的 `applied_params`（便于 E2E 校验参数确实传入）；URL hooks：`?delectric=ok`（默认，模拟修复段数）、`?delectric=none`（0 段）、`?delectric=fail`（失败回退）；`?legacy=1`（旧 label 种子）。

### C. 极简新图标 / 版本 0.2.1

- `web/public/brand-icon.svg`（616 B，仅符号版：5 根圆角竖条、中间 Logic 蓝、透明底；顶栏/侧栏/登录页 `BrandMark` 以 `./brand-icon.svg` 引用）；`web/public/favicon.svg`（1,014 B，squircle+符号同款）；`BrandMark` 内联回退也改为同款极简 5 竖条（石墨 squircle + 4 银白 + 中间蓝），无渐变/圆环/星芒/投影。
- 版本：`web/package.json` = `0.2.1`；`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App` splash/无桥接说明、`mock-bridge` 的 `state.version`/`ping`/`versions.app` 均 0.2.1；侧栏/设置/关于显示 v0.2.1（真实后端 0.2.1 已核对）。
- `BrandMark` 顶栏视觉：新图标为无底 5 竖条符号，深色 46px 顶栏上更干净（infra 提供）；如需带 squircle 底可换 `build/icon.svg`（当前保持符号版）。

### D. v0.2.1 测试记录

- **Mock E2E（新增 2 套，共 82 断言全 PASS、零 JS 错误）**：
  - `/tmp/mc-e2e-v21-project.mjs`（54）：分离/音色/混音标题=音色名、子标题来源+保存点、旧数据 `?legacy=1`（无 model_label 也剥箭头）、去电音默认开/结果段数/日志、自然预设参数实际传入 `convert`、A/B 关闭传 `de_electric:false`、导入第三模型后 3 音色并存且通道可辨/完整显示/aria-label 可区分、按音色名独奏试听、`?delectric=fail` 失败回退（toast+结果区 warn+日志 WARNING+结果保留）、`?delectric=none`（0 段说明）。
  - `/tmp/mc-e2e-v21-tools.mjs`（28）：独立音色转换标题=音色名+来源副标题、去电音默认开/段数/结果卡/历史 badge、自然预设、A/B 关闭、旧持久化结果 `新歌 → test01` 回退 `test01`、`?delectric=fail` 失败回退、v0.2.1 版本、新图标、其余工具/设置冒烟。
- **真实 Electron 只读冒烟（`/tmp/mc-electron-v21.js`，隔离 workspace 副本，真实后端 0.2.1，真实项目「庐州月」3 音色）**：**40 断言全 PASS** —— 混音通道 `伴奏 / 人声（已去混响/降噪）/ test01 / Naiteiy_tain_mic / Naiteiy_music_train / Master`；三个音色标题 2 行内完整显示；5 轨+Master 在 1280×800 完整可见、无横向滚动（`channelsW=740, scrollW=738, masterRight=975 ≤ chRight=976`）；子标题 `由「人声（已去混响/降噪）」转换 · 第 2 轮 · step 12 / nnaiteiy_mic / naiteiy_best`；音色阶段结果卡标题=三个音色名；去电音默认开、预设（.75/.33 → .5/.5/rmvpe/0）、A/B 勾选切换；版本 v0.2.1、新图标、设置 4 引擎卡；无 JS/CSP 错误。截图：`/tmp/mc-fe-electron-shots-v21/fe-v21-01-mixer-tone-titles.png`、`fe-v21-02-voice-de-electric.png`。
- **QA**：v0.2.1 真实 flow 首跑 55/56（唯一 FAIL 为 QA 断言误设 12s 素材须 segments>0；后端 15s 素材实测 segments=1，非产品问题）；de_electric 默认开/预设/A-B/convert+convert_file/结果 badge/通道标题=test01/旧标签回退/0 JS error 均通过；QA 将按最终 dist `C8uay1ls` 重跑+重拍。
- **devmgr**：既有核验通过（音色名/旧数据回退/预设/以 `/bin/false` 注入失败 → toast/结果卡/badge 回退）；指出 22:50 包内 `Ca3uuUQY` 已过期，须按 `C8uay1ls` 重打。
- **v0.2.0 回归**：本次增量只改展示与转换参数；v0.2.0 的 294 断言覆盖的功能路径（新建/分离/转换/混音导出/工具/设置/场景）未改结构；v0.2.1 E2E 已覆盖其关键路径（导入模型、转换、通道条、试听、A/B、设置、版本、图标）。

### E. v0.2.1 新增选择器/文案（QA 速查）

- 去电音复选框：`.de-toggle input`（`aria-label="去电音修复（S/SH 电音，实验性）"`，默认 checked）；badge `.de-toggle .badge-accent`（已开启 · 默认）/ `.badge-neutral`（已关闭（A/B 对比））；提示 `.de-desc`。
- 预设按钮：文案含 `自然（少电音）`（`.btn-primary` 表示已应用）；说明 `.preset-note`；输入 `#vw-pitch/#vw-index/#vw-protect/#vw-f0`。
- 项目结果横幅：`.de-result`（`.warn` 失败 / `.off` 关闭）；文件结果卡：`.de-line`（`.warn`/`.off`）；历史 badge 文案：`去电音 N 段` / `去电音关` / `去电音失败 · 已回退`。
- 混音通道：`.channel-strip .ch-name`（音色名，2 行）、`.ch-sub`（`由「…」转换 · <保存点>`）；M/S/试听/推子/声像 `aria-label` 使用音色名（`静音 test01`/`取消静音 星野 · 温柔女声`/`独奏试听 Naiteiy_tain_mic`/`Naiteiy_music_train 音量（dB）` 等；具体为 `静音` 或 `取消静音` 取决于默认静音状态）；通道顺序：`伴奏`、`人声…`、音色轨（按 `created_at`，**不要写死音色顺序**）、`Master`。
- 版本/图标：`.sb-ver` = `v0.2.1`；`.tb-brand .brand-img` src `./brand-icon.svg`；设置关于 `v0.2.1`。

---

## 1. 交付概览

- **Electron 桌面应用**（Vue 3 + Vite + TS，hash 路由，零运行时第三方依赖；由 `window.musicCover` preload 桥接驱动，无 pywebview 残留）。
- **信息架构**：首页仪表盘 / 项目列表 / 新建项目 / 项目详情（分离→音色→混音三阶段）/ 4 个独立工具（分离台、音色转换、人声训练、混音台）/ 设置；mac 原生红绿灯留白 + 自绘 46px Logic 控制栏；Windows/Linux 自绘窗口按钮。
- **Logic Pro 视觉体系**（用户改版要求，`CONTRACT_V2.md` §6）：中性深灰 + 单一 Logic 蓝 `#4DA3FF`、扁平面板、1px 发丝线、6–10px 小圆角、系统字体、最小字号 11px、无渐变/毛玻璃/发光/装饰缩放；混音台为 Logic 通道条（竖直推子 + 电平条 + M/S + Pan + Master）。
- **新需求（§6.5）**：导入自己的 RVC 模型（`.pth` 多选 + `.index` 可选 + 参考音频可选；三入口：训练模型库 / 独立音色转换 / 项目音色阶段；`ModelLibrary` 共享入口 + `ImportModelModal`；`submit("import_model")`；有参考音频时自动生成保存点试听；同名拒绝；可删除/试听/设为当前/转换）。
- **测试证据**：Mock 浏览器 E2E **294 断言全过**（4 套脚本，零 JS 错误）；真实 Electron 只读冒烟 **59 断言全过**（真实后端/真实音频/7 路由/1280×800/字号/缩放）；QA 独立实测 probe 101/101、display 159/162（唯一真实项 `.pd-cover-fmt` 8.5px 已修复为 11px）；infra 最终包 7 路由 + 无 Python 首启 13/13。
- 截图：Mock 视觉/流程 `docs/screenshots/`（QA 重拍 01–18）；本机自测 `/tmp/mc-shots/`、Electron 只读冒烟 `/tmp/mc-fe-electron-shots/`（`window.png` 等）。

---

## 2. 技术栈 / 构建 / 目录

- **Vue 3.5 + Vite 6 + TypeScript（strict）**；`bun run build` = `vue-tsc --noEmit && vite build` → `web/dist`；`bun run build:mock` → `web/dist-mock`（仅 `dev.html` 入口，生产包不引用 mock）。
- **bun 管理依赖**（`web/bun.lock`；`npm run install:web` = `bun install --frozen-lockfile`，`npm run build:web` = `cd web && bun run build`）；`web/package.json` version `0.2.0`；根 `package.json` 的 `electron:dev`/打包脚本由 infra 维护。
- 生产 `web/index.html`：CSP meta（含 `file:` 以便 Electron `file://` 加载本地 assets；仍禁止远程脚本/连接）、`viewport 1.0`、`color-scheme: dark`、`title MusicCover Studio`；`html/body` 底色 `#1C1C1E` 与 Electron `backgroundColor` 一致（防白闪）。
- `web/mock-bridge.ts`：浏览器 Mock 桥接（仅 `dev.html`/`dev-main.ts` 引用；生产构建中 `__MOCK_MODE__=false`，`dist` 内 grep `installMockBridge/__MUSICCOVER_MOCK__/mock-bridge/MusicCover mock/p_demo_*` 均为 0）。

```
web/
├── index.html / dev.html / mock-bridge.ts / env.d.ts / vite.config.ts / package.json / bun.lock
├── public/{brand-icon.svg, favicon.svg}
└── src/
    ├── main.ts（生产入口，只接 window.musicCover）/ dev-main.ts（?scenario=... → 安装 mock 后加载应用）
    ├── App.vue（启动/无桥接/就绪壳体 + 路由容器 + Toast/Confirm；页面同步挂载，不做 Transition out-in）
    ├── styles/main.css（Logic 设计系统：tokens / 卡片 / 按钮 / 表单 / 滑杆 / 徽标 / 进度 / 空态 / 弹窗 / Toast / 动效）
    ├── lib/
    │   ├── router.ts（hash 路由解析/构造：home|projects|project-new|project-detail|tool-{separate,voice,train,mixer}|settings|not-found）
    │   ├── bridge.ts（window.musicCover 调用封装、超时、错误中文化、waitForBridge 快速无桥接降级）
    │   ├── store.ts（app/setup 响应式、bootApp、runtime_info、refreshState、路由同步、syncActiveProject 过滤 ephemeral、runSetup 轮询）
    │   ├── derived.ts（UVR/RVC/多人声就绪与阻断、依赖、项目阶段/进度、保存点/模型工具）
    │   ├── job-center.ts（全局任务中心：1.5s/3s 轮询、未认领完成 toast + 刷新、展开日志、运行计数）
    │   ├── use-task-runner.ts（提交+轮询+后台降频+resume+claim/bump+autoRefreshMs/onDone）
    │   ├── audio.ts / audition.ts / mixer-engine.ts / use-stem-payloads.ts / mix-inputs.ts（Web Audio 试听与多轨引擎）
    │   ├── uploader.ts（pick_files(kind) 原生选择 + 拖拽 save_upload）/ importer.ts / tool-session.ts（localStorage 会话）
    │   ├── format.ts / errors.ts / confirm.ts / toast.ts / icons.ts / types.ts
    ├── components/（TopBar, SidebarNav, BrandMark, PageHeader, DropZone, ProjectCard, StemCard, Waveform, JobProgress,
    │               TaskList, SystemBanner, RuntimeSetupCard, SeparateOptions, ModelLibrary, ImportModelModal,
    │               VoiceWorkbench, MixWorkbench, ProjectSeparateStage, EmptyState, ToastHost, ConfirmDialog, AppIcon）
    └── pages/（HomePage, ProjectsPage, NewProjectPage, ProjectDetailPage, ToolSeparatePage, ToolVoicePage,
                ToolTrainPage, ToolMixerPage, SettingsPage）
```

---

## 3. Logic Pro 设计系统与清晰度（V2-23/24 对照）

### 3.1 Tokens（`src/styles/main.css`）

- 表面：`--bg #1C1C1E`、`--surface #232326`、`--surface-2 #2A2A2D`、`--surface-3 #303034`、分隔/描边 `#3A3A3D`（hover `#4A4A4E`）。
- 文字：`#EDEDED` / `#C7C7CC` / `#98989D` / `#6E6E73`。
- 强调：`--accent #4DA3FF`（hover `#6AB4FF`）、成功 `#4CD964`、警告 `#FFB300`、错误 `#FF453A`；`--accent-grad` 定义为**纯色** `#4da3ff`（兼容旧变量名，但任何按钮/背景都不再渐变）；音轨类型色仅用蓝/灰/绿/琥珀 `KIND_META`。
- 圆角：卡片/面板 8–10px，按钮 6–7px，徽标 5px；`--shadow: none`；`--topbar-h: 46px`；`--sidebar-w: 212px`（≤1120 → 190，≤1024 → 60 图标栏）。
- 字体：`-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", "Segoe UI", "Microsoft YaHei", sans-serif`；等宽 `"SF Mono", ui-monospace, Menlo, Consolas`；`body { font-size: 13px; line-height: 1.5; font-variant-numeric: tabular-nums }`。
- 字号：正文 12.5–14px；辅助/标签 **最小 11px**（全站已无 8.5/9/10/10.5px）；页面标题 22–26px（首页 24、新建/详情 20–21、面板标题 14–16）；按钮 12.5–13px；行高 1.35–1.6。

### 3.2 清晰度与禁用项（grep 统计 · `web/src` + `mock-bridge.ts`）

| 检查项 | 结果 |
| --- | --- |
| `-webkit-font-smoothing: antialiased` / `text-rendering: optimizeLegibility` | **0** |
| `backdrop-filter` / `-webkit-backdrop-filter` | **0** |
| `radial-gradient` / `conic-gradient` | **0** |
| `linear-gradient` | **2**（均为功能性滑块填充：`main.css:666` 横向 range、`MixWorkbench.vue:1309` 竖直 fader；见下） |
| 旧紫/青配色（`#8b7dff` / `#22d3ee` / `#a5b4fc` / `#60a5fa` 等） | **0** |
| `transform: scale()` 装饰 | **0**；仅 `MixWorkbench` 播放中等化条 `scaleY(0.45↔1)`（功能性动效，非文字节点） |
| `transform` 其余出现 | 仅 spinner `rotate(360deg)`、页面/弹窗/Toast 入场 `translateY(4–6px)`（≤160ms）、`text-transform: uppercase` 文本属性 |
| `filter` / `drop-shadow` / `text-shadow` / `will-change` | **0** |
| `< 11px` 字号 | **0**（QA 报的 `.pd-cover-fmt` 8.5px 已改为 11px） |
| `pywebview` | **0**（含注释） |
| 生产 dist 中 mock 标记 | **0** |

说明：唯一两处 `linear-gradient` 仅用于 `input[type=range]` 的“已填充轨道”着色（`--fill` 百分比，随值变化），不是装饰背景/按钮底色；`eq` 竖条 `scaleY` 仅播放中指示动画。根节点/文字祖先无 `transform`/`zoom`/`filter`/`backdrop-filter`/`will-change`；页面适配不依赖 `zoom`/`scale`。

### 3.3 顶栏 / 侧栏 / 图标

- **TopBar**：固定 46px、实色 `#2A2A2D`、底 1px `#3A3A3D`、`-webkit-app-region: drag`（交互元素 `no-drag`）。mac：78px 红绿灯留白（`trafficLightPosition {x:16,y:20}`，mock/浏览器显示装饰红绿灯）；非 mac 无留白、显示自绘最小化/最大化（还原）/关闭。左：新 graphite `BrandMark`（`./brand-icon.svg`，13.5px 名称 + 11px 灰色 Studio，无渐变字）+ 面包屑（12px，当前项白色）。右：`新建项目` 蓝色小按钮（仅首页/项目页/新建页显示）、任务中心按钮（运行中蓝色数字角标、空闲小灰点；点击弹 420px 实色任务面板，可刷新/关闭/点任务展开日志）、引擎状态胶囊（绿/黄/红点 + 一句状态 → 设置）、非 mac 窗口控制细线图标。
- **SidebarNav**：`#232326` + 右侧 1px 线；分组 工作区（首页/项目+项目数）、工具（分离台/音色转换/人声训练+模型数/混音台）+「N 个临时工具项目」提示；底部：设置、运行环境状态卡（绿/黄/红点 + 主副文案）、版本 `v0.2.0`、演示 pill；选中态 `#303034` + 左 2px 蓝条；≤1024 收成 60px 图标栏（title 提示）。
- **图标**：`AppIcon` 统一 1.5–2.2px 细线 stroke 内联 SVG（`icons.ts`，新增 home/projects/minimize/maximize/restore/folderPlus/eraser/terminal/zap/briefcase/fileAudio/history/bell/list/edit/search/plug/cpu 等）；品牌 mark 用 infra 生成的 graphite 图标（`BrandMark` `<img src="./brand-icon.svg">` + 内联石墨回退）。

### 3.4 首页与通用页面

- **首页**：无渐变 hero；标题（24px）+ 新建项目/快速分离 + 本地处理提示 + 细线分隔；4 个扁平状态卡（项目 / RVC 模型 / 引擎就绪 x/3 / 任务）；最近项目网格（ProjectCard 扁平封面 + 阶段徽标 + 4 步进度点）；独立工具 4 卡 + 最近任务 5 条。首次运行（`python_found:false`）显示 `RuntimeSetupCard onboarding`；后端异常显示错误卡 + 重试；无项目空态；无桥接时显示启动说明页（见 §4）。
- **项目/新建/详情/工具/设置**：均为「面板式」布局（左/上阶段与设置 + 右/下结果或预览），分组小标题 11px 大写灰字、发丝分隔线、紧凑工具栏；卡片扁平淡边框；动效仅颜色/亮度 120–160ms 与 ≤6px 入场位移。
- **混音台**（§6.4）：见 §6.3。

---

## 4. 应用壳体与启动流程

- **启动状态机**（`store.bootApp`）：`connecting`（BrandMark + “正在连接桌面桥接与本地后端…”）→ `waitForBridge()`：若完全无 `window.musicCover`（普通浏览器/生产 dist 直接打开），**2.5s 内**判定无桥接 → `no-bridge` 引导页（解释 Electron 启动 `npm run electron:dev`、Mock 预览 `bun run dev`、重新连接按钮、无需 pywebview）；有桥接 → `runtime_info()`：`python_found:false` → `phase=ready` 但 `state=null`，由首页 `RuntimeSetupCard(onboarding)` 引导安装（不白屏、不报错）；`python_found:true` → `ping()` + `get_state()` → `phase=ready`；失败显示后端错误卡 + 重试。
- **路由**：hash 路由；`hashchange` → `syncRouteFromHash` → `app.route`；`navigate/ navigateTo /setStage`；`#/projects/:id?stage=separate|voice|mixer`（默认 separate）；未知路径 → `not-found` 卡片（保留壳体、返回首页/项目）；不存在的项目 → “项目不存在或已被删除”回退页（`get_project` + 刷新 state 后判断）；面包屑：`项目 / <歌名> / <阶段>`、`工具 / <名>`、`工作区 / …`。
- **页面切换**：同步挂载（无 `<Transition mode="out-in">`，避免隐藏/遮挡窗口 rAF 暂停导致页面不挂载）；`App` 监听路由：关闭任务面板、停止试听、主滚动区回顶、更新 `document.title`；`project-detail` 挂载时 `syncActiveProject(id)`（**ephemeral 与未知项目跳过**）。
- **任务中心**：`startJobCenter` 在 boot 完成后启动（页面可见 1.5s / 空闲 3s / 隐藏 5s）；`useTaskRunner` 认领（claim）自己启动/恢复的任务，未认领任务完成/失败由全局 toast + 刷新；顶栏角标显示运行中数量；首页“最近任务”与弹层共用 `TaskList`（可展开 700ms 轮询日志、错误自动展开、最多 400 行）。
- **系统横幅 `SystemBanner`**（非设置页）：需要安装 → 提示安装/查看进度；后端未连接 → 重试连接 + 设置；引擎/依赖问题 → 列出前 3 项 + 依赖数 + 前往设置；全部就绪时不显示。
- **全局提示**：`ToastHost`（成功/警告/错误/信息 + 详情）、`ConfirmDialog`（危险操作：删项目/音轨/模型/清空临时结果/清理临时项目/重新分离/清空音轨）；Esc/遮罩关闭（import 弹窗执行中不可关闭）。
- **无桥接页**：说明三段（正常用 Electron / Mock 预览 / 刚启动重试）+ 重新连接按钮；生产 dist 打开时 `window.musicCover === undefined`、`__MUSICCOVER_MOCK__` 未定义、页面底色 `#1C1C1E`、品牌图标在 CSP 下可加载。

---

## 5. 页面清单

| 路由 | 页面 | 要点 |
| --- | --- | --- |
| `#/` | `HomePage` | 首次运行 onboarding（`RuntimeSetupCard`）→ 安装完成后自动切回仪表盘并提示待下载依赖；状态卡/最近项目/工具入口/最近任务；后端错误重试；空项目引导。 |
| `#/projects` | `ProjectsPage` | 仅正式项目（过滤 ephemeral）；阶段徽标（已导出/已转换/已分离/待分离）+ 4 步进度；汇总条（项目/已转换/已导出 + 工具页临时项目提示与清理入口）；卡片打开/删除（确认 + 运行中任务保护）；空态引导。 |
| `#/projects/new` | `NewProjectPage` | **必须上传原唱**（拖拽或「选择原唱文件」；`.ncm` 等）；已选文件卡（大小/本地 `<audio>` 预览/更换/移除）；名称可选（≤60 字；留空由后端用文件名或 .ncm 元数据回填）；默认分离选项可折叠（默认 HQ3+去混响+降噪+单人声；可切 Kim/Karaoke/多人声/开关）；「创建后自动开始分离」默认开、缺资源时禁用并提示“只导入不自动分离”；创建链：拖拽文件 → `save_upload` → `import({paths, name?})` → `set_active_project`（silent）→ 可选 `submit('separate')` → 跳 `#/projects/:id`；失败可读错误、不产生空项目；运行中可恢复 import。 |
| `#/projects/:id?stage=` | `ProjectDetailPage` | 头部封面（扁平色块 + 格式徽标 11px）、歌名/阶段/已导出/临时徽标、来源/时长/采样率/音轨数/更新时间；操作：在文件夹显示项目目录、去混音台、导出、删除；4 步进度（可点阶段）；三阶段标签（含状态点/描述）；临时项目提示；`ProjectSeparateStage` / `VoiceWorkbench(project)` / `MixWorkbench(project)`；无分轨时音色/混音给出引导。 |
| 分离阶段 | `ProjectSeparateStage` | `SeparateOptions`（模型单选卡 + 去混响/降噪/多人声开关，缺模型/多人声不可用实时阻断）；开始/重新分离（已有结果二次确认，说明清空转换版本）；`separate` runner（可恢复）；JobProgress；结果 `StemCard`（波形/试听/在 Finder 显示/删除/去音色/显示转换版本与来源模型）；“分离完成/中间文件已清理”提示；下一步按钮；当前引擎/项目事实。 |
| 音色阶段 | `VoiceWorkbench(project)` | 源人声复选（默认非 chorus，波形+试听+已转换 chips + 同源同模型将替换提示）；模型库（保存点试听/生成试听/设为当前/导入模型/删除）；参数（pitch -24..24、index_rate、protect 0..0.5、F0 仅 rmvpe/fcpe）；`convert`；结果卡（高亮本次生成、来源/模型/保存点、试听、删除、去混音台）；阻断原因（无源人声/无模型/无保存点/RVC 资源缺）；无模型引导带 `?from=&stems=` 去训练。 |
| 混音阶段 | `MixWorkbench(project)` | 通道条 + transport + 导出面板（见 §6.3）；无分轨时引导去分离。 |
| `#/tools/separate` | `ToolSeparatePage` | 独立分离台：选/拖原曲（`pick_files` 或 `save_upload`）→ `import({paths:[...], ephemeral:true})` → 自动 `separate`；临时项目（“临时 · 原名”）不进项目列表、不改 active；结果分轨（试听/在 Finder 显示/删除/重新分离/清空临时结果/显示结果目录）；最近临时结果列表（可切换查看）；清理全部临时项目；localStorage 会话恢复（进行中的 import/separate 可恢复，重进页面继续链式）；缺资源阻断；选项摘要折叠（默认 HQ3+去混响+降噪+单人声）。 |
| `#/tools/voice` | `ToolVoicePage` + `VoiceWorkbench(file)` | 上传/选择一段人声（`pick_files`/`save_upload`）→ 模型/保存点（可试听/生成试听/设为当前/导入/删除）→ 参数 → `convert_file` → 结果卡（试听/在 Finder 显示/复制路径/再转换）+ 历史结果（localStorage，最多 10，试听/显示/移除/清空）；结果位于工作区 `tools/convert/`；不创建项目。 |
| `#/tools/train` | `ToolTrainPage` | 多文件上传（`pick_files` 多选 / 拖拽）+ 从项目添加人声（含临时项目；`?from=<pid>&stems=...` 预载入，`from` 存在时显示“返回项目”）；素材汇总与时长建议；配置：模型名（默认 `我的音色 YYYY-MM-DD`，重名/非法拦截）、epochs 1–10000 + 快捷 20/60/100/200、save_every 1–100 且 ≤ epochs（估算保存点数）、batch 2/4/8/16、采样率固定 40000、F0 rmvpe/fcpe、试听参考可选（默认自动取最长素材前 12s）；授权提示；`train`（autoRefresh 4s、可恢复）；训练完成高亮「刚生成」并滚动、重置默认名、Toast、返回项目 CTA；`ModelLibrary`（allow-delete/allow-use/allow-import）：保存点试听/生成试听/设为当前/删除/「用它去转换」（→ `#/tools/voice?model=`）/导入模型；无素材/缺资源阻断。 |
| `#/tools/mixer` | `ToolMixerPage` + `MixWorkbench(files)` | 空态上传多文件（`pick_files` 多选 / 拖拽），文件列表 `localStorage` 记忆；通道条混音；`export_mix({files:[{path,gain_db,pan,muted}], format, master_gain_db})` → 工作区 `exports/mix_<ts>.<ext>`；试听/导出/reveal；追加音轨、移除（不删原文件）、清空（确认）；说明“从项目提取音轨请到项目详情页”。 |
| `#/settings` | `SettingsPage` | 运行环境卡片（`RuntimeSetupCard`：Python 状态/路径事实/安装修复/重新检测/重试连接/实时日志/手动命令+复制）；问题汇总；4 引擎卡（UVR / RVC / 多人声(可选) / FFmpeg(可选) + 缺失依赖徽标）；缺失依赖列表 + 一键下载全部（`download_deps`，可恢复，完成后自动刷新）；数据与工作区（workspace 路径复制、打开工作区、临时工具项目计数+清理、音频预览缓存清理、`uploads/picked_*`/`tools/convert`/`exports` 清理说明）；高级路径设置（折叠：`uvr_python/rvc_dir/rvc_python/uvr_models_dir/rvc_models_dir/ffmpeg`，dirty 提示、保存并重新检测、撤销、恢复自动探测）；关于与合规（版本/模式/平台/运行时/工作区/任务类型、开源致谢、版权与声音授权、单实例与并发风险、文档指引）。 |
| 未知 | not-found / missing project | 保留壳体的回退卡片（返回首页/项目/新建）；不存在的项目可返回列表。 |

---

## 6. 核心组件与数据流

### 6.1 `VoiceWorkbench`（项目 / 文件双模式）

- 项目模式：源人声 = 项目 `vocals/speaker/chorus`；已转换轨随项目状态刷新；`convert {project_id, stem_ids, model_id, checkpoint_id, pitch, index_rate, protect, f0_method}`；结果 `converted_stem_ids` 高亮「本次生成」；同源+同模型重复转换由后端替换，不同模型并存；源人声默认勾选非 chorus，至少 1 条。
- 文件模式：`convert_file {path, model_id, checkpoint_id, ...}` → `{path, rel, duration, label}`；结果持久化 `mc.v02.toolVoice.results`（最多 10）；支持 `?model=<id>` 预选（从训练页「用它去转换」进入）；同页 query 变化时切换选中模型。
- 两侧共用 `ModelLibrary`（`selectable`）与 `previewRef`：项目模式优先已选源人声（`{project_id, stem_id}`），文件模式用已选人声路径（`{path}`），供「生成试听」使用。
- 参数与阻断：pitch 整数 -24..24；index_rate 0..1（模型无索引时禁用并说明）；protect 0..0.5；F0 仅 rmvpe/fcpe 且未下载项禁用/自动回退；RVC 只读阻断（引擎/ContentVec/F0）逐条列出 → 设置。

### 6.2 `ModelLibrary` + `ImportModelModal`（含 §6.5 导入模型）

- `ModelLibrary`：模型卡（名称、来源徽标「自训练」/「导入模型」、保存点数、默认保存点、索引、采样率/F0、时间；无保存点徽标）；保存点行（单选 radio/标签按钮、当前/已选/暂无试听徽标、文件名、试听/暂停（`checkpoint_audio`）、无试听时「生成试听」（`preview_checkpoints`，带 `previewRef`，全部已有则后端跳过）、设为当前（`set_active_checkpoint`，成功后刷新并同步选中））；`allowDelete`（确认：只删模型库，不影响已转换音频）与 `allowUse`；`allowImport` 工具栏「导入模型」；`preferModelId`（`?model=` 优先）；空状态可选自定义 slot（项目音色阶段带 `?from=&stems=` 去训练；训练页带导入入口）；无模型/无保存点等引导。
- 三入口共用：训练页模型库 header「导入模型」、独立音色转换模型库工具栏、项目详情音色阶段模型库工具栏。
- `ImportModelModal`：名称可选（placeholder 显示默认：首个 pth 文件名去 `_e_…s`；前端校验非法字符/长度/同名）；`.pth` 必选可多选（`pick_files("model")` 后按扩展名过滤；忽略 `G_`/`D_` 并提示）；`.index` 可选单个；参考音频可选（说明用于自动生成试听）；提交按钮未选 pth/同名时禁用；`submit("import_model", {paths, index_path, name, reference_path})`（不传 `auto_preview` → 有参考音频时后端自动生成试听）；弹窗内 JobProgress、错误可读并保留已选便于改名；成功：刷新 state、自动选中新模型、Toast「模型「X」已导入」、关闭弹窗；若仍有保存点缺试听且给了参考音频，再链式 `preview_checkpoints({model_id, path})`（已有预览时跳过）。失败示例：同名 → 前端预校验 + 后端兜底；非有效 RVC 模型 / G_/D_ / 路径无效 → 任务错误展示在弹窗并 toast。

### 6.3 `MixWorkbench`（Logic 通道条，§6.4）

- 输入：项目模式 `buildProjectTrackInputs(project, state)`（`audio(pid,sid)`；排序；转换轨保留最新，旧转换与源人声默认 `muted`；字幕含来源/模型/保存点）；文件模式 `buildFileTrackInputs(files)`（`audio_file(path)`，只加载工作区路径）。
- **Transport**（Logic 风格）：深灰条 `#2A2A2D`、播放/停止小按钮（播放蓝底）、等宽 `0:00.0 / 0:14.0`、跳转滑杆、独奏/播放中/发声数状态。
- **通道条**（`.channels` 横向滚动容器，每轨 `.channel-strip`）：顶部色点（按类型：伴奏灰、人声蓝、说话人琥珀、合唱浅蓝、转换轨绿）+ 轨道名（最多 2 行）+ 删除；副标题（来源/模型/保存点 / kind 说明）；类型徽标 + 状态（加载失败/加载中/独奏中/已静音/被独奏静音/叠加）；`M`（静音，黄底激活）/`S`（独奏，蓝底激活）/▶（独奏试听）；`Pan` 小滑杆 + 值；**竖直 fader**（`input[type=range]`，`writing-mode: vertical-lr; direction: rtl`，`--fill` 蓝填充）+ **电平条**（12 段 `.level-meter`，随有效增益/主音量/播放状态简化点亮，静音时灰）；dB 读数；轨道波形（`Waveform`，Logic 蓝/灰、背景 `#1F1F21`、可点击/方向键跳转、播放头白线）；「重置」。
- **Master 通道条**：`OUT / L·R`、`MASTER` 标签、竖直主推子（-60..+6 dB）、电平条、dB、当前/总时长、提示。
- 行为：`togglePlay/play/pause/stop/seek/toggleMute/toggleSolo/toggleTrackPlay/setGainDb/setPan/setMasterGainDb/resetTrack/retryTrack/removeTrack`；独奏 = 仅独奏轨发声/导出（导出所见即所得）；全部静音/加载中/无音轨时禁用导出并说明；导出 WAV/MP3（`export_mix`：项目 `tracks` 模式 → 项目 `exports/`；文件模式 `files` 模式 → 工作区 `exports/`），结果卡（文件名/路径/相对路径/复制/在 Finder 显示），`markExported` 使项目卡片/头部显示已导出；项目模式删除音轨（确认；转换轨只删版本，源删除连带转换版本；运行中/加载中禁用）；文件模式移除只改列表；互斥提示条列出默认静音轨。
- 释放：切换阶段/项目/离开页面时停止播放并释放已解码音频（`useMixerEngine` cleanup）；文件模式 `watch(files)` 增量 add/remove，清空时停止并释放。

### 6.4 语音/混音相关通用

- `Waveform`：canvas 柱状波；`document.hidden` 时同步绘制（避免隐藏窗口 rAF 暂停导致空白）；交互模式点击/方向键 `seek`；播放头白色细线；无渐变（单色 `accent`，未播放灰）。
- `useStemPayloads`：并发 3 懒加载 `audio(pid,sid)`；失败 toast 汇总；卸载时清理项目音频缓存。
- `audition`：全局唯一试听源；切换/停止/卸载即停；支持 stem / checkpoint / file 三种 key 与进度。
- `useFileIntake`：`pickPaths(kind='audio')` → `pick_files`（Electron 复制到 `uploads/picked_<ts>_<rand>/<原名>` 并返回工作区路径）；`uploadFiles(files)` → 逐文件 `save_upload(name, base64)`（进度/部分失败）；仅接受支持的音频扩展。
- `tool-session` localStorage 键：`mc.v02.exported`、`mc.v02.toolSeparate`、`mc.v02.toolVoice.results`、`mc.v02.toolMixer.files`（键名与内容均容错解析）。
- 错误文案：`errors.ts` 去除 Electron `Error invoking remote method` 前缀、映射超时/桥接缺失/路径无效/ENOENT 等；`call` 默认 toast（`silent` 可关）。

---

## 7. 桥接调用约定（`window.musicCover`）

- preload 暴露 28 个 API：17 后端（`ping/get_state/submit/job/jobs/audio/checkpoint_audio/save_upload/delete_project/delete_stem/set_active_project/set_active_checkpoint/delete_model/save_settings/audio_file/get_project/cleanup_tool_projects`）+ 11 原生（`pick_files/pick_folder/reveal/open_workspace/window_minimize/window_toggle_maximize/window_is_maximized/window_close/runtime_info/run_setup/setup_status`）；**无 `import_model` 直调方法**，统一 `submit("import_model", …)`。
- 任务白名单：`import`、`separate`、`convert`、`convert_file`、`train`、`preview_checkpoints`、`export_mix`、`download_deps`、`import_model`（`import_model` 为 HEAVY，与训练/转换串行；`export_mix.files` 走工作区导出；`convert_file` 走 `tools/convert/`；`import` 支持 `ephemeral`/`name`；`preview_checkpoints` 支持 `path`；`download_deps` 无参数下载全部缺失）。
- 前端对临时项目：不调用 `set_active_project`（`syncActiveProject` 也跳过 ephemeral）；仅通过 `get_state` 的 `ephemeral:true` 识别并在首页/项目列表/统计/选择器中过滤；清理用 `cleanup_tool_projects` 或临时项目 `delete_project`。
- 音频数据：`audio(pid, sid)` 与 `audio_file(path)` 返回 `{b64, peaks, duration, format}`；`checkpoint_audio(model_id, cp_id)` 仅在有 `preview_rel` 时成功。`waveform` 由 peaks 自绘；播放用 Web Audio 解码。
- `reveal(path)` 仅接受工作区内路径（分轨用 `stemAbsPath` 拼接；项目目录 `${workspace}/projects/<id>`；导出/结果用任务返回的 `path`），返回 `false` 时给可读提示。
- `pick_files(kind)`：`audio`（默认，音频/视频/ncm）｜`model`（`.pth/.index/参考音频`）｜`any`；导入模型弹窗用 `"model"` 并按扩展名分拣。

---

## 8. 浏览器 Mock（`web/mock-bridge.ts`）

- 仅 `dev.html` / `dev-main.ts` 使用；`bun run dev`（或 `build:mock` 后静态服务 `dist-mock/dev.html`）。安装 `window.musicCover`（`isElectron:true`、`platform`、`versions`、冻结 `api` 全集）+ `window.__MUSICCOVER_MOCK__ = true`；音频为确定性合成 WAV（16k mono，10–14s，含真实波形峰值），任务用内存 job 引擎 + 延时模拟（import ~1.0s、separate ~2.5s、convert ~1.3s、convert_file ~1.4s、train ~3.4s、preview ~1.2s、export ~1.5s、import_model ~1.5s、download_deps 按项）。
- `?scenario=`：
  - `demo`（默认）：3 个正式项目（`晚风 Live Cover` 4 轨含 2 转换轨；`晴天 对唱版` 多人声 4 轨；`夜曲 (待分离)` 0 轨）+ 1 个临时项目（`临时 · 测试临时歌曲`）；2 个模型（`星野 · 温柔女声` 3 保存点含 1 个无试听；`晚风男声` 2 保存点含 1 个无试听）；引擎/依赖全就绪；4 条种子任务（含 1 条失败示例）。
  - `firstrun`：`python_found:false`；`run_setup` 模拟安装日志约 4s → done；完成后引擎部分就绪（缺 karaoke/denoise/多人声）+ 3 项依赖；`download_deps` 后全部就绪。
  - `deps`：引擎就绪但缺 `uvr.denoise`、`rvc.swift` 2 项依赖；演示项目/模型在；用于验证阻断 → 关闭缺模型选项可分离 → 下载后恢复。
  - `nomodel`：演示项目在、models 为空；验证训练/导入引导与 `?from=&stems=` 预载。
  - `empty`：无项目、无模型；验证空态。
  - `?platform=win32|linux` 覆盖平台（验证非 mac 窗口按钮/无红绿灯留白）。
- Mock 也实现：`import_model`（pth 校验/同名拒绝/G_/D_ 拒绝/非法名称/参考音频自动试听/无参考仅导入）、`preview_checkpoints(path)`、`pick_files('model')` 返回 2 pth + index + wav（按扩展名分拣）、`save_upload` 时间戳前缀清洗、`.ncm` 元数据回填项目名、导出/转换结果音频注册、settings 保存后模拟引擎重探测（空路径=自动探测，含 bad/invalid 路径 → 未就绪）、`cleanup_tool_projects`、`reveal` 仅工作区内、`get_project`、`audio_file` 工作区校验与项目源/分轨解析、窗口控制状态。
- **注意**：Mock 歌曲时长为演示值（3–4 分钟），但合成音频仅 10–14 秒（波形/试听/混音/导出用）；数据仅内存，刷新页面重置；与真实后端行为一致的契约点（替换同源同模型转换、同名模型拒绝、互斥默认静音、R-07 同项目运行中拒绝、未知任务/越界路径报错）均已实现。

---

## 9. 测试与验收记录

### 9.1 Mock 浏览器 E2E（脚本位于 `/tmp`，本机 Chrome headless CDP；不随仓库提交）

统一前置：`python3 -m http.server 8811 --directory web/dist-mock`；驱动 `/tmp/mc-lib.mjs`；每套脚本独立 Chrome profile。
- **`/tmp/mc-e2e-project.mjs`（50 断言 PASS）**：新建项目（必传原唱、未上传禁用、拖拽 `.ncm`、本地预览、自动分离、名称回填、active 切换）→ 项目分离阶段（波形/试听/reveal）→ 音色阶段（源人声/模型/保存点试听/转换/高亮/试听）→ 混音阶段（通道条 4 = 3 轨 + Master、`.fader`/`.level-meter`、默认静音互斥、播放推进、电平点亮、推子 -6dB、M 静音计数、S 独奏提示、停止、导出 WAV/MP3、已导出标记、reveal）→ 项目列表（ephemeral 过滤、已导出徽标、删除确认）。
- **`/tmp/mc-e2e-tools1.mjs`（59 断言 PASS）**：分离台（pick → ephemeral 链式 import+separate、名称、不改 active、最近列表高亮、reveal、删分轨、重新分离确认、清空临时结果、切旧临时结果、清理全部）；独立音色转换 + 导入模型（三入口之一「导入模型」：2 pth 多选 + index + 参考音频 → 自动试听、source/索引/保存点、自动选中、试听、同名预校验+禁用、无参考导入 → 生成试听（path）→ 设为当前 → convert_file → 结果试听/reveal/历史 → 删除模型）。
- **`/tmp/mc-e2e-tools2.mjs`（53 断言 PASS）**：训练（2 文件 + 项目人声、汇总、轮数/保存点估算、训练、模型/保存点/试听/索引/参数、刚生成高亮、用它去转换 `?model=` 预选、删除）；`?from=&stems=` 预载 + 返回项目；文件混音台（添加 2 文件、localStorage 重载恢复、播放、导出 files 模式路径、reveal、追加、移除、清空）；设置（4 引擎卡、依赖就绪、数据清理入口、合规、高级路径错误/恢复自动探测、缓存清理）；临时项目直链不设 active；未知路由/不存在项目回退。
- **`/tmp/mc-e2e-scenarios.mjs`（132 断言 PASS）**：firstrun（onboarding → run_setup 日志 → 3 依赖 → 下载 → 就绪 → 多人声可用）；deps（横幅/顶栏、新建项目阻断与关闭降噪恢复、摘要、下载后恢复、项目分离阶段恢复）；nomodel/empty（引导与 `?from` 预载、训练页导入入口、空态）；win32（无留白、3 按钮、最大化切换/还原、最小化/关闭无错）；生产 dist（无 mock、无桥接说明、底色、品牌图标在 CSP 下加载、CSP meta、深链仍无桥接）；响应式与字号（1280×800 / 1120×720 / 1440×920 × 11 路由：全部无横向溢出、全部可见文字 ≥11px）；设置清理临时项目（确认、删除 1 个、正式项目不变、按钮禁用）。
- 合计 **294 断言**、零 JS 异常/控制台错误。截图：`/tmp/mc-shots/`（`v2-01-home`…`v2-11-settings`、`e2e1-*`、`e2e2-*`、`e2e3-*`、`scenario-*`、`prod-nobridge.png` 等）。

### 9.2 真实 Electron（只读冒烟，隔离 workspace 副本，不占 MPS）

命令（`/tmp/mc-electron-smoke.js`，工作区副本 `/tmp/mc-fe-ws/workspace`，`--python /Users/music/tool/envs/uvr/bin/python`）：
`env -u ELECTRON_RUN_AS_NODE node scripts/launch_electron.mjs --headless --test-js /tmp/mc-electron-smoke.js --test-wait 3 --test-timeout 180 --window-size 1280x800 --data-dir /tmp/mc-fe-ws/workspace --user-data-dir /tmp/mc-fe-ud --python /Users/music/tool/envs/uvr/bin/python --screenshot /tmp/mc-fe-electron-shots`
结果：**`TEST_JS_RESULT.ok = true`，59 断言全过**，含：`isElectron=true/platform=darwin/无 import_model 直调`、`zoomFactor=1`、顶栏 46px + 红绿灯留白 + 新 brand-icon 加载、真实后端返回 1 项目 1 模型（uvr/rvc/diar 就绪、deps 0）、首页不显示 ephemeral、点卡片进 `lead_clip` 项目详情（3 分轨：伴奏/人声/test01 转换轨）、**真实音频波形 canvas 渲染**、**真实音频试听播放中**、音色阶段源人声 + 导入模型入口、混音阶段通道条 = 3 轨 + Master（每轨 `.fader`/`.level-meter`）、transport 播放推进 + 电平点亮、7 路由（项目/新建/分离台/音色/训练/混音台/设置）全部无溢出且字号 ≥11px、设置 4 引擎卡 + 运行环境就绪 + runtime_info 指向隔离 data_dir、返回首页正常；`TEST_SCREENSHOT: /tmp/mc-fe-electron-shots/window.png`；无 CSP 白屏/JS 错误。
（真实重任务流程 convert/train/import_model 的 UI+后端闭环由 QA `tests/electron_flow.js` 在真实 Electron 中执行；本机只读冒烟不占 MPS 以免干扰。）

### 9.3 其他角色独立验证（摘要）

- **QA**：probe 101/101 PASS（安全/冻结/api 28/未知任务/越界 path/window.open 拦截/窗口/10 路由/面包屑/import_model 走 submit 等）；display 159/162，唯一真实项 `.pd-cover-fmt` 8.5px → 已改 11px（最终 dist 已含）；Logic 静态/计算检查通过、zoom 锁定、清晰度指标与截图正常；重拍 `docs/screenshots/`。
- **infra**：最终包（app/zip/dmg）内 dist 与仓库冻结版同 hash `14732c81…`/`9f6c2b05…`；打包 app 无 Python 首启 13/13；真实桥接 7 路由无 JS 错误/无横向溢出、zoom=1、新图标正常；DMG 挂载/拷出/启动验证。
- **devmgr**：V2-23/24/25/26 逐项 grep + Electron 实测（本文件 §3 的统计即对照数据）；`.pd-cover-fmt` 已修；`dev-main.ts` pywebview 注释已清。

---

## 10. 已知限制与说明

- **Mock 音频时长为合成近似**（见 §8）；真实 Electron 使用后端真实音频（已实测波形/试听/通道条）。
- **Web Audio 自动播放策略**：试听/混音播放均由用户点击触发（Electron 侧 `autoplay-policy` 不必放宽）；无用户手势的自动播放不保证。
- **重任务串行**：后端对训练/转换/导入模型等 HEAVY 任务串行（MPS）；前端允许切页后台继续，但同一项目运行中再次提交会被 R-07 拒绝并 toast；训练/转换中不要关闭应用或休眠。
- **无桥接降级**：完全无 `window.musicCover` 时 2.5s 后显示说明页（此前为 12s）；若 preload 注入异常缓慢（>2.5s 且 root 尚未出现）会先显示说明页，可点“重新连接桌面桥接”重试。
- **CSP**：生产 meta 含 `file:`，用于 Electron `file://` 加载本地 JS/CSS/图标/媒体；`connect-src 'self'` 限制远程请求（应用本身不发起 HTTP）；如未来引入远程资源需同步调整 CSP。已实测 Electron 真实加载无白屏/无报错、生产 dist 无 mock。
- **`.ncm` 元数据回填**由后端实现（真实环境）；Mock 内置 3 个示例文件名映射；自定义名称优先。
- **上传副本**：`pick_files`/`save_upload` 会复制到 `uploads/`；副本不会自动删除（设置页有说明与工作区入口），临时项目/结果可在设置或工具页清理。
- **会话持久化**：仅 localStorage（导出标记、分离台会话、语音结果、混音文件、训练页不持久素材）；清除工作区数据后对应标记自动失效（项目按 id 匹配；导出标记保留但不再命中）。
- **小项**：不存在的项目面包屑显示 `项目 / 项目详情 / 分离`（P2，保留回退页与返回入口）；引擎胶囊“引擎就绪”title 曾含 FFmpeg 而 FFmpeg 为可选（P2 文案优化，不阻断）；`docs/screenshots/` 由 QA 统一重拍，本文档截图路径为 frontend 自测证据。
- **不修改范围**：frontend 未改 `electron/`、`backend/`、`scripts/`、根 `package.json`、`tests/`；`web/` 下仅前端源码/构建产物/public 图标/favicon；`docs/UI_NOTES.md` 由 frontend 重写（含 PM v0.2 摘要要点与 QA/devmgr 实测结论）。

---

## 11. QA 自动化选择器/文案速查（与最终版一致）

- 新建项目：`.new-project-page .dropzone` 拖拽（或 button「选择原唱文件」）→ 已选 `.picked`；开始按钮文案「创建项目并开始分离」/「创建项目」；确认跳 `#/projects/p_...`，分离进度 `.job-progress.jp-running → .jp-done`；结果 `.stem-card`。
- 项目页：`.project-detail .pd-name`；阶段标签 `.pd-tab`（分离/音色/混音）；进度 `.pd-progress .step`；URL `?stage=separate|voice|mixer`。
- 音色：`.voice-wb`；源人声 `.source-card`；模型 `.ml-model`、保存点 `.ml-cp`、选择 `.ml-cp-label-btn` 或 `.ml-radio`、试听/暂停/设为当前/生成试听/删除（`aria-label="删除模型 X"`）；转换按钮「转换为所选音色（N 条）」/「转换为新文件」；结果 `.conv-card`（`.highlighted`）/`.result-card.current`。
- 混音：`.mix-wb`；`.channel-strip`（`.master` 为主输出）；`.channel-strip .fader`、`.level-meter`；`M` aria-label `静音 X`/`取消静音 X`；`S` aria-label `独奏 X`/`取消独奏 X`；试听 `独奏试听 X`；推子 `X 音量（dB）`、声像 `X 声像（左 -1 到右 +1）`、主音量 `主音量（dB）`；transport `播放/暂停/停止并回到开头`、`播放位置（秒）`；导出按钮「导出混音（WAV）」/「导出混音（MP3）」；结果 `.export-result`（`.er-file`/`.path-text`/`.er-rel`）、reveal 按钮含「显示」。
- 工具：分离台 `.tool-separate`（「选择原曲文件」「开始分离」「重新分离」「清空临时结果」「清理全部临时项目」、`.recent-row`）；训练 `.train-page`（「上传人声文件（可多选）」「从项目添加人声」、`#tt-name`、`#tt-epochs`、`#tt-save`、`#tt-batch`、`#tt-f0`、「一键训练 · N 轮」、「用它去转换」、`.ml-model.highlighted`）；文件混音台 `.tool-mixer`（「选择音频文件（可多选）」「添加」「清空音轨」）；设置 `.settings-page`（`.engine-card`、`.dep-row`、「一键下载全部缺失依赖」、`.data-row` 临时工具项目「清理」、`.adv-head`/`#adv-uvr_python`/「保存并重新检测」/「恢复自动探测」）。
- 导入模型：`.modal.import-modal`（`#im-name`、「选择 .pth 文件」「选择 .index」「选择参考音频」、`.im-file-row`、`.modal-actions .btn-primary`=「导入模型」；同名时 `.field-error` 含「已存在同名模型」且按钮禁用）；入口：`.ml-toolbar` 内「导入模型」（训练页 / 独立音色转换 / 项目音色阶段）。
- 确认框：`.modal` + `.modal-actions .btn-danger`（文案含「无法恢复」/「只删除模型库」等）；Toast `.toast-msg`/`.toast-detail`。
- 空态/回退：`.empty-title`（「还没有项目，从第一首歌开始吧」「项目不存在或已被删除」「页面不存在」「还没有可用的 RVC 音色模型」）。
- 顶栏：`.topbar`（46px）、`.tb-mac-space`（mac）、`.win-controls`（非 mac 3 按钮）、`.tb-tool` 任务按钮 + `.tc-popover`、`.engine-capsule`、`.tb-new`；侧栏 `.sb-item`、`.sb-env`。
