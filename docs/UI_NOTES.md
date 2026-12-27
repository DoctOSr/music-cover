# MusicCover Studio · 前端实现说明（UI Notes · v0.2.1）

> 归属：frontend（task-9 / task-17）｜对应契约：`docs/CONTRACT_V2.md`（含 §6 Logic Pro 视觉规范、§6.5 模型导入）、`docs/PRODUCT.md`、`docs/ACCEPTANCE.md`
> 源码：`web/`｜生产构建：`web/dist/`（随仓库提交，**已冻结**）｜Mock 构建：`web/dist-mock/`（gitignore）
> **当前最终冻结产物（v0.2.1，2026-12-27 22:51）**：
> - `web/dist/index.html`（927 B，sha256 `3162512cbe734e80c26b335412d460475181e298c06eb5a1e15f3e1d60d1fc9d`）
> - `web/dist/assets/index-C8uay1ls.js`（395,577 B，sha256 `5a4715b5336ef8eb65418c9f98053b53010ca56ab456b16f682cdbf82ada4577`）
> - `web/dist/assets/style-D20E0S05.css`（129,777 B，sha256 `090df269486bc37d057312d0c37c864b84e7bcbb94eb286eebd07919a49f199d`）
> - `web/dist/brand-icon.svg`（616 B，md5 `ed5ea1d1…`，极简 5 竖条符号版）= `web/public/brand-icon.svg` = `build/brand-icon.svg`；`web/dist/favicon.svg`（1,014 B，md5 `391a6a46…`，squircle 同款）= `web/public/favicon.svg` = `build/favicon.svg`。
> - release（infra 已按此 dist 重打并验证）：**`release/MusicCover Studio-0.2.1-arm64.dmg`（131,730,666 B，sha256 `5a567084…`）、`...-arm64.zip`（117,732,109 B，sha256 `99902847…`）**；app 内 dist 与冻结版同 hash（`5a4715b5…`/`090df269…`），旧 0.2.0 包与 22:49 旧构建已清。打包 app 实测 @1280×800：7 路由渲染、无 JS 错误、无横向溢出（5 轨+Master 弹性宽度生效）、无 Python 首启 13/13、顶栏新符号版 brand-icon 正常（截图 `/tmp/mc-preview-v021/`；详见 `docs/ELECTRON.md` §12）。
>
> 历史版本：v0.2.0 冻结于 21:22（`index-BiTXgRsq.js` / `style-Bw2FAmVa.css`）；v0.1（pywebview 六页签 / 深色玻璃拟态 / `#/library`）记录已归档到 git 历史。当前以 v0.2.1 为准（增量见下方「v0.2.1 增量」）。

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
