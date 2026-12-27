# MusicCover Studio · 前端实现说明（UI Notes）

> 归属：frontend（T4）｜对应契约：`docs/CONTRACT.md` §5 / §7（2026-12-27 更新版）
> 源码：`web/`｜构建产物：`web/dist/`（已构建，随仓库提交；`web/dist-mock/` 为 gitignore 的 Mock 演示构建）

> ## v0.2 更新（2026-12-27，PM 代记；以下 §1–§7 为 v0.1 实现记录，已归档）
>
> **v0.2 以 `docs/CONTRACT_V2.md`、`docs/PRODUCT.md` §3/§4、`docs/ACCEPTANCE.md` 与 `web/src/` 源码为准**；本文件旧章节（pywebview 六页签、深色玻璃拟态、旧路由 `#/library` 等）仅作历史参考。v0.2 实现要点：
>
> - **技术栈/构建**：Vue 3 + Vite + TypeScript（`web/`，构建由 bun 管理；`npm run install:web`/`build:web`→`web/dist`）；零运行时第三方依赖；hash 路由；Electron preload 暴露 `window.musicCover`（无 pywebview）。
> - **路由**：`#/`（首页）、`#/projects`、`#/projects/new`、`#/projects/:id?stage=separate|voice|mixer`、`#/tools/{separate,voice,train,mixer}`、`#/settings`；未知路由回退；`#/tools/train?from=<projectId>&stems=...` 预载项目人声（可选）。
> - **页面/组件**（`web/src/pages`、`components`）：`HomePage`、`ProjectsPage`、`NewProjectPage`、`ProjectDetailPage`（阶段：`ProjectSeparateStage` / `VoiceWorkbench(project)` / `MixWorkbench(project)`）、`ToolSeparatePage`、`ToolVoicePage`、`ToolTrainPage`、`ToolMixerPage`、`SettingsPage`；`TopBar`（自绘控制栏/面包屑/任务中心/引擎胶囊/非 mac 窗口按钮）、`SidebarNav`、`ModelLibrary`（保存点试听/生成/设为当前/删除/导入模型）、`ImportModelModal`（3 入口共用）、`VoiceWorkbench`（项目/工具两种模式）、`MixWorkbench`（通道条）、`RuntimeSetupCard`、`SystemBanner`、`TaskList`、`DropZone`、`ProjectCard`、`PageHeader`、`BrandMark` 等。
> - **视觉（Logic Pro 风格，用户改版要求）**：`src/styles/` 采用中性深灰（`#1C1C1E`/`#232326`/`#2A2A2D`/`#303034`/`#3A3A3D`）、单一 Logic 蓝 `#4DA3FF`、扁平面板、细发丝分隔；**无渐变主背景/按钮、无 `backdrop-filter`、无发光/霓虹**；系统字体栈、正文 12.5–13.5px、**最小 11px**、`font-smoothing:auto`、`text-rendering:auto`；仅滑块填充用 `linear-gradient`/eq 动画 `scaleY(.45)`（功能性）。详见 `docs/PRODUCT.md` §3.9 与 `CONTRACT_V2.md` §6。
> - **混音台**：Logic 通道条（每轨：名/色点/M/S/声像/竖直推子+电平条/波形；Master 通道条；transport bar）；波形蓝/灰、背景 `#1F1F21`、播放头白/蓝细线；项目混音（tracks）与工具混音（files）共用 `MixWorkbench`。
> - **导入模型**：`ModelLibrary` 的「导入模型」→ `ImportModelModal`（模型名可选、`.pth` 必选可多选、`.index` 可选、参考音频可选；同名不覆盖；`G_`/`D_` 忽略；版权提示）→ `import_model` → 刷新 state；三入口（训练模型库/音色转换/项目音色阶段）共用；导入后模型库显示「导入模型」来源、保存点试听/设为当前/转换/删除。
> - **工具会话**：`localStorage` 记忆（分离台临时项目/音色转换结果/训练素材/混音音轨）；ephemeral 项目仅 `get_state` 返回、前端过滤（项目列表/首页/统计不显示）；设置「清理临时工具项目」。
> - **缩放/清晰度（V2-24）**：Electron 侧 `zoomFactor:1`、复位、`setVisualZoomLevelLimits(1,1)`、`disable-pinch`、拦截 Cmd/Ctrl `+/-/0`；前端不依赖 `zoom`/`transform: scale()`；100% 下 1280×800 无横向滚动（PM 9 页审计：minFont=11px、overflow=0）。
> - **自动化/测试**：`tests/ui_electron*`（`--test-js/--headless/--qa/--screenshot/--window-size`；`__musicCoverQA={shot,resize,info,triggerZoom}`）；截图 `docs/screenshots/` 为 QA 重拍的 Logic 风格最终版（01–18）；旧 v0.1 图已归档。
> - **已知小项**：`.pd-cover-fmt` 曾为 8.5px，frontend 已修（PM 复测 11px）；不存在项目面包屑显示 `项目 / 项目详情 / 分离`（PM-V2-01，P2）；「引擎就绪」title 含 FFmpeg 而 FFmpeg 可选未就绪（PM-V2-02，P2）。
>
> ---

---

## 1. 技术选型与目录

- **Vue 3.5 + Vite 6 + TypeScript 5.8**（`vue-tsc --noEmit` 严格类型检查后构建），**零运行时第三方依赖**（无 UI 库、无路由库、无图标包、无 CDN、无外部字体）。
- 图标全部内联 SVG（`src/lib/icons.ts`），视觉系统为自研深色玻璃拟态 CSS（`src/styles/main.css`）。
- 路由：**hash 路由**（`#/library`、`#/separate`…）+ 内存状态；不依赖 `history.pushState` 路径，也不会向本地服务请求子路径（本地 http / file 打开均不会 404）。页面切换不依赖 Vue `<Transition>`（见 §6 的 WKWebView 发现）。
- 音频：Web Audio API（`AudioContext.decodeAudioData` + `BufferSource` / `GainNode` / `StereoPannerNode`），波形用 `peaks` 自绘 canvas；**不请求任何本地 HTTP API**，所有数据只经 `window.pywebview.api`。

```
web/
├── index.html            生产入口（只加载 src/main.ts → 真实 pywebview 桥接；不引用 mock）
├── dev.html              Mock 开发入口（加载 src/dev-main.ts → 安装 mock 后加载应用）
├── mock-bridge.ts        浏览器 Mock 桥接（仅 dev.html / dist-mock 使用，详见 §5）
├── package.json / bun.lock / vite.config.ts / tsconfig.json / env.d.ts
├── public/favicon.svg
├── src/
│   ├── main.ts / dev-main.ts / App.vue
│   ├── styles/main.css   设计系统（tokens / 玻璃卡片 / 按钮 / 表单 / 滑杆 / 弹窗 / Toast / 响应式 / 动效降级）
│   ├── lib/
│   │   ├── bridge.ts          call()/callOpts/callSilent、超时、错误、submit {id} 兼容、pywebview 竞态处理
│   │   ├── store.ts           全局响应式 state、refreshState、hash 路由、顶栏项目切换
│   │   ├── derived.ts         就绪判定（UVR/RVC/多人声/依赖）、引擎问题汇总、模型/音轨关系
│   │   ├── use-task-runner.ts 任务提交 + 轮询 + 隐藏降频 + 卸载清理 + resume + 自动刷新
│   │   ├── audio.ts           audio()/checkpoint_audio payload 缓存（LRU 16）、base64 解码、AudioBuffer 解码
│   │   ├── audition.ts        单轨试听播放器（全局唯一，切换即停，释放 buffer）
│   │   ├── mixer-engine.ts    多轨 Web Audio 引擎（同步起播、实时增益/声像/静音/独奏、跳转、清理）
│   │   ├── use-stem-payloads.ts 分离台/RVC 页波形 peaks 与试听 payload 懒加载
│   │   ├── importer.ts        拖拽队列、File → base64
│   │   ├── toast.ts / confirm.ts / errors.ts / format.ts / icons.ts / types.ts
│   ├── components/            AppIcon / Waveform / JobProgress / ToastHost / ConfirmDialog / EmptyState / StemCard
│   └── pages/                 LibraryPage / SeparatePage / RvcPage / TrainPage / MixerPage / SettingsPage
└── dist/                      生产构建（index.html + assets + favicon；可离线加载）
```

### 构建命令（`web/` 目录）

```bash
bun install          # 依赖已安装；bun.lock 已生成（使用 npmmirror 安装）
bun run build        # vue-tsc --noEmit && vite build → web/dist（base './'，相对资源）
bun run build:mock   # 构建浏览器 Mock 演示到 web/dist-mock（gitignore；供无 Python 环境验收/截图）
bun run dev          # Vite dev server，打开 /dev.html（Mock，默认 scenario=demo）
bun run dev:real     # Vite dev server，打开 /index.html（需真实 pywebview 注入，一般用不到）
bun run typecheck    # 仅类型检查
```

- 依赖安装：本机直连 `registry.npmjs.org` 超时，使用 `bun install --registry=https://registry.npmmirror.com` 安装；`bun.lock` 已提交保证可复现。若在其它网络环境，可删 `bun.lock` 后用官方源重装或 `npm install`。
- 生产构建验证：`web/dist/index.html` 位于 dist 根目录，脚本/样式为 `./assets/...` 相对路径；`dist` 内**不含** mock 桥接、演示数据、合成音频或 `fetch()` 调用（见 §4）。
- `web/node_modules/`、`web/dist-mock/` 已由 `web/.gitignore` 忽略；`web/dist/` 必须提交。

---

## 2. 与 Python 桥接的对接（CONTRACT §5）

### 2.1 `call()` 封装

- 所有调用统一走 `src/lib/bridge.ts`：`call(name, ...args)` / `callSilent(name, args, opts)` / `callOpts(name, args, opts)`。
- **submit 返回值**：按契约更新兼容 `{"id": job_id}`，同时兼容裸字符串（`jobIdFromSubmit`）。
- **超时**：按方法区分（`get_state` 90s、`audio`/`checkpoint_audio` 120s、`save_upload` 240s、`pick_files` 无超时、`submit` 30s、其余 15–30s）；超时给出可读中文提示并 toast。
- **错误**：统一 `humanizeError()`（去 `RuntimeError:` 等类名前缀、把 `project not found` / `音轨不存在` / `no such file` / 超时 / 磁盘满 / 内存不足等映射为可读中文），由 `call()` 自动 toast；`callSilent()` 留给调用方做行内错误/静默重试（如音频单轨失败、任务轮询）。
- **`engines` 容错**：`normalizeState()` 补齐缺失的 `uvr/rvc/diarization` 默认对象；`derived.ts` 全程可选链；`engines.error`、`task_errors` 非空时在顶部横幅与设置页明确展示。
- **`peaks`**：不假设长度，波形组件按 canvas 宽度重采样；`peaks` 为空/缺失时绘制占位波形，不崩溃。
- **`checkpoint_audio` 返回 `null`**：视为「暂无试听」，UI 显示「生成试听」而非报错；播放时才请求，返回 null 会 toast「该保存点还没有试听音频」。`audio()` reject 时该轨/卡片显示行内错误 + 重试，不阻塞其它轨。

### 2.2 pywebview 启动竞态（已修复，PM/lead 实测确认）

pywebview 在 document start 建空 `window.pywebview = { api: {} }`，`finish.js` 在 `didFinishNavigation` 才填充方法并派发 `pywebviewready`。旧实现 `!!window.pywebview?.api` 会被空对象骗过。现实现：

1. `hasBridgeApi()` / `isBridgeReady()`：要求 `get_state`、`submit`、`job` 均为函数才算就绪；
2. `waitForBridge()`：不因 api 对象存在而短路，始终监听 `pywebviewready` + 每 120ms 轮询 `isBridgeReady()`，默认 20s 超时；
3. `callOpts()`：若桥接存在但目标方法还不是函数，先 `await waitForBridge(3000)` 再重取一次；
4. 启动流程：`waitForBridge` → `ping()`（可选，失败忽略兼容旧桥）→ `get_state()`；失败显示「无法读取工作区状态 + 重试读取」，无白屏。

**启动状态机**：`connecting`（品牌启动页 + 提示）→ `no-bridge`（浏览器直接打开时的引导页：如何启动桌面端 / 如何用 mock）或 `ready`（← `get_state` 失败时错误页 + 重试）；`ready` 但首次 state 未回时仍显示加载页。

### 2.3 任务与轮询（`use-task-runner.ts`）

- 提交 `submit(task, params)` → 立即在页面显示 `JobProgress`（乐观 queued 态）→ 轮询 `job(id)`：**650ms**（页面隐藏时 ≥2200ms，回到前台立即补一次）；重复提交被 `submitting/running` 拦截，按钮进入 loading/禁用态。
- `job.status === 'done'`：先 `refreshState({ force: true })` 再触发页面 `onDone`（Toast + 跳转引导/滚动到结果）；`error`：toast「XX失败：可读原因」+ 错误条 + 日志；错误时也静默刷新 state（保留已产出的保存点/stems）。
- 切页/卸载：清理全部定时器、停止轮询；后台任务继续。回到页面时 `resume()` 通过 `api.jobs(12)` 找回**同任务且 running/queued** 的任务并继续展示/轮询（`import` / `separate` / `convert` / `train` / `preview_checkpoints` / `export_mix` / `download_deps` 均已接入）。
- 训练页额外 `autoRefreshMs: 4000`：训练中每 4s 静默 `get_state()`，保存点/模型列表随训练推进自动出现。
- **同项目互斥（R-07）**：`submit` 被后端以「该项目有任务正在运行，请等待完成后再试」拒绝时，`call()` 自动 toast 该文案；前端不因其它后台任务而禁用本页提交（仅本页 pending/running 时禁用防重复），并在按钮下方提示「有 N 个后台任务运行中，同时运行可能变慢；若当前项目已有任务，提交会被后端拒绝并提示」。
- **破坏性操作保护**：删除项目/音轨/模型在所有后台任务运行中、或本页/音频加载中禁用（`deleteBlocked`/`actionsLocked`）；重新分离、删除项目/音轨/模型、设当前等均有二次确认；确认文案说明级联（删源人声会同时删其 converted；删项目含项目内 exports；删模型不影响项目内转换轨——与 `bridge.delete_stem` 的级联实现及 PRODUCT 一致）。

### 2.4 导出位置

- 导出结果以 `result.path`（绝对路径）与 `result.rel` 为准展示，不拼接固定目录；真实后端将导出放在项目内 `exports/`（`projects/<id>/exports/mix_<时间戳>.<ext>`），UI 标签为「项目内 exports 目录」，`reveal(path)` 用绝对路径。
- 导出参数严格按 §4：`{project_id, tracks:[{stem_id, gain_db, pan, muted}], format:'wav'|'mp3', master_gain_db}`；**独奏模式生效时，非独奏轨以 `muted: true` 导出**（所见即所得），导出面板有明确提示；全部静音时禁用导出并说明原因。

---

## 3. 六个页签与全局框架

全局：侧边栏（品牌 + 六页签 + 项目/模型计数 + 运行环境迷你状态 + 版本/演示模式标记）→ 窄窗（≤1024px）自动变为顶部横向导航；顶栏（步骤眉题 + 标题/副标题 + 当前项目切换 + 刷新状态）；**引擎/依赖横幅**（任一引擎未就绪、`deps>0`、`task_errors` 非空时显示，隐藏于设置页，带「前往设置」）；全局拖拽导入（拖到窗口任意位置 → 自动切到素材库并导入）；Toast（成功/信息/警告/错误，可关闭、自动消失）；确认弹窗（Esc 取消、焦点默认在「取消」防误触）；空状态/加载态/错误态/按钮禁用态全覆盖。

| 页签 | 要点 |
|---|---|
| **素材库** | 首次空状态大拖拽区 + 四步流程；已有项目时顶部导入条 + 卡片网格（封面渐变、格式标签、状态「待分离/已分离」、时长/采样率/声道/大小/更新时间、stems 摘要、下一步提示）；「选择文件导入」→ `pick_files` → import；拖拽 → FileReader base64 → `save_upload` → import（逐个上传进度、失败明细、部分成功仍导入）；卡片点击/「设为当前」→ `set_active_project`；已分离无转换 → 主按钮「转换音色」，有转换 → 主按钮「去混音台」；删除项目二次确认（含级联说明）。**不提供重命名**（契约无对应 bridge 方法）。 |
| **分离台** | 当前项目上下文卡；UVR 模型单选卡（HQ3/Kim/Karaoke，缺模型标「待下载」）；去混响/降噪/多人声勾选（缺模型/缺 diarization 时明确提示与去设置链接，多人声不可用禁用并说明）；**开始前拦截**（引擎/所选模型/索引/去混响/降噪任一缺失 → 禁用 + 列出缺失项 + 去设置）；已有 stems → 二次确认「重新分离会清空…」；进度/阶段/日志折叠；stems 卡片（波形 + 试听/暂停 + 时长 + kind 徽标 + 采样率/声道 + 删除 + 「用这个声音去转换音色」+ converted 来源/已转换版本提示）；stem 试听失败行内错误 + 重试；空状态/降级/错误日志。 |
| **RVC 音色** | 源人声多选（`vocals/speaker/chorus`，默认选主唱类不含 chorus，可全选/清空；每源波形 + 试听；每个源显示已转换版本、当前模型+保存点已转换时提示「重复转换将替换」）；模型下拉（显示「当前 保存点」/`当前` 标记）、保存点下拉、模型信息（来源/保存点数/索引/采样率/f0）；高级参数默认收起并显示摘要（变调 -24..+24、索引相似度 0..1、清辅音保护 0..0.5、f0 仅 rmvpe/fcpe，缺模型禁用；无索引时提示 Index Rate 不生效）；一键批量转换 + 进度/日志；转换结果卡（试听、来源/模型/保存点、本次生成高亮、删除、去混音台 CTA）；最近转换任务（成功/失败/进行中/错误信息）；无模型/无可用保存点 → 明显引导「去人声训练」+ 查看模型目录；RVC 环境/预训练缺失 → 开始前拦截 + 去设置。 |
| **人声训练** | 跨项目人声素材（按项目分组、全选/半选、逐条试听、时长汇总与提示：<3 分钟警告 / 3–10 分钟建议补充 / 10–30 分钟推荐 / >60 分钟提示收益递减；chorus 标「不推荐」）；模型名称（必填、非法字符/重名/长度校验、默认 `我的音色 YYYY-MM-DD` 自动避重、训练成功后自动换新默认名）；epochs 1–10000（快捷键 20/60/100/200）、保存间隔 1–100 且 ≤ epochs、batch 1..50、**sample_rate 固定 40000**、**f0 仅 rmvpe/fcpe**、试听参考可选（自动取最长素材 / 指定已选素材）；训练中进度（第 x/y 轮、阶段、日志、用时）、每 4s 自动刷新；完成后高亮新模型 + Toast + 滚动到模型；每个模型展示来源/当前保存点/采样率/f0/时间，每个保存点：试听（`checkpoint_audio`）/无预览时「生成试听」（`preview_checkpoints`，携带参考音频）/「设为当前」（`set_active_checkpoint`）；生成试听进度条；删除模型二次确认（说明已转换轨不受影响）；「用它去转换」→ 跳 RVC 并选中该模型；合规提示常驻。 |
| **混音台** | 详见 §4。 |
| **设置** | 4 张引擎卡（UVR / RVC / 多人声 / FFmpeg）：状态徽标（就绪/部分就绪/未就绪/不可用）、原因、资源 chips（UVR 5 模型+索引；RVC 6 预训练；多人声运行时+离线模型）、路径展示 + 复制；缺失依赖列表（名称/id/模块/大小/总大小）+「一键下载全部」+ 进度/日志 + 完成自动重检；引擎未安装时明确说明「一键下载只补模型，不装引擎本体」；工作目录卡片（路径/复制/打开工作目录/目录结构说明/删除影响与磁盘提醒）；高级设置（6 个路径字段，默认折叠、未保存提示、保存并重新检测、清空恢复自动探测）；关于与合规（版本/平台/运行模式/已注册任务/开源组件/本地处理/版权与声音授权/免责声明）；`task_errors` 与残余环境问题提示。 |
| **全局** | 首次启动引导：空项目 + 横幅；无桥接引导页；无法读取 state 错误页 + 重试；`task_errors` 展示。 |

---

## 4. 混音台实现细节（重点）

### 4.1 音频图与同步

- 每轨：`AudioBufferSourceNode → GainNode(dB) → StereoPannerNode(pan) → master GainNode → destination`。
- 播放时所有轨以同一个 `AudioContext.currentTime + 0.07s` 起播，带 offset 同步；短轨自然结束，不影响其它轨；单轨 schedule 失败只跳过该轨。
- 播放中调音量/声像/静音/独奏/主音量：直接 `AudioParam.setTargetAtTime(..., 0.012)` 即时生效（不重建 source）。
- 有效增益：`muted || (anySolo && !solo) ? 0 : 10^(gainDb/20)`；主音量 `10^(masterDb/20)`；`gainDb` 范围 -60..+6 dB，`pan` -1..+1，`master` -60..+6 dB。
- 传输：播放/暂停/停止、当前/总时长（十分之一秒）、主音量、可键盘操作的 seek 滑杆；点击任意轨波形按比例跳转（播放中重建 source 从目标位置继续，暂停/停止时仅移动位置）；`Space` 等由原生按钮/滑杆键盘行为支持，波形为 `role="slider"`（←/→ 2%，Home/End）。
- 时间推进用 `requestAnimationFrame`（基于 `ctx.currentTime`，暂停/停止后位置准确）；窗口隐藏时 rAF 暂停不影响音频，恢复可见后位置自动追上。

### 4.2 默认互斥策略（契约 §7 + PRODUCT 4.5）

- 对每个源 stem：若存在 converted 子轨 → **源 stem 默认静音**；同一源有多个转换版本 → **仅最新一条（按 `created_at`）默认启用，较早的转换版本也默认静音**。
- 顶部 callout 明确列出被默认静音的源人声与较早转换版本，说明「可取消静音/独奏对比，同时开启会提示叠加」；轨道上实时显示「已静音 / 独奏中 / 被独奏静音 / 源人声已开启，与转换版本叠加 / 加载失败 / 加载中」。
- 转换轨标注「由「源 label」转换 · 模型 · 保存点」；源轨标注「源音轨 · 已生成 N 个转换版本（…）」。
- 每轨「试听」= 独奏该轨并播放/暂停；「静音」「独奏」为独立开关；「重置」恢复 0 dB / 居中。

### 4.3 加载、失败与内存

- 逐轨并行加载（并发 3）：`audio(pid, sid)` → 缓存 peaks → `decodeAudioData` → 释放该轨压缩 payload；每轨独立 loading/error/重试；加载中显示进度条（已加载/总数）与骨架，>7s 显示「较长音频可能需要十几秒」。
- 单轨失败不阻塞其它轨（错误行内 + 重试 + 顶部提示）；全部失败时禁止播放；导出仍按后端实际文件执行（提示）。
- 播放按钮在加载完成前禁用并说明原因；全部静音时禁用导出并说明原因。
- 切换项目/卸载：停止 source、断开所有节点、取消 rAF、清空 tracks（释放 AudioBuffer）、清理该项目 payload 缓存、清空导出结果与轮询；`beforeunload` 兜底停止。
- 试听播放器与混音引擎独立：进入混音台/切页时 `stopAudition()`；试听只保留当前 buffer，暂停保留、停止/播完释放。

### 4.4 导出

- 面板：WAV（无损 16-bit）/ MP3（体积小，需 FFmpeg）单选；统计（参与导出轨数、主音量、时长、保存位置）；独奏/轨道失败/默认静音提示；「导出混音（格式）」按钮（导出中 loading 防重复）。
- 提交 `export_mix` → 进度/日志（阶段：准备音轨 → 混音计算 → 写入/编码）；完成展示文件名、绝对路径（可复制）、相对项目路径、时长、格式 +「在 Finder 显示」（非 mac 为「在文件夹中显示」）→ `reveal(path)`；失败保留当前混音参数可重试；每次导出生成新文件。
- WYSIWYG：音量、声像、静音、独奏（→ mute）、主音量全部进入导出参数；Mock 测试已验证实际 payload 日志（如 `参与混音：伴奏 gain=-12dB pan=-0.5`、`跳过（静音）：人声 A`）。

---

## 5. Mock 桥接（仅开发/测试）

- `web/mock-bridge.ts` 安装完整的 `window.pywebview.api`（State/Job/所有 bridge 方法 + 合成 WAV base64 + peaks + 模拟延迟/阶段/日志/错误/同项目互斥/下载/导出结果）。
- 入口隔离：**生产 `index.html` → `src/main.ts`，其依赖图中完全没有 mock-bridge**；Mock 只在 `dev.html` → `src/dev-main.ts`（先装 mock 再动态 import 应用）与 `web/dist-mock` 构建中出现。`__MOCK_MODE__` 编译期常量在生产构建为 `false`，因此「演示模式」判定也被 Rollup 剪掉。
- 已验证：`grep '__MUSICCOVER_MOCK__|p_demo|MusicCover mock|scenario|crepe|mock-bridge|synthSamples' web/dist/assets/*.js` 全部 0 命中；生产 dist 直接打开时 `window.pywebview`/`__MUSICCOVER_MOCK__` 均未注入，页面显示「未连接到桌面应用」引导而非 mock。生产 bundle 中唯一的 `fetch(` 来自 Vite 的 modulepreload polyfill（用于预加载自身的静态 JS/CSS 资源），不涉及任何本地 Python API / 本地 HTTP 服务。
- 场景（`/dev.html?scenario=…`）：
  - `demo`（默认）：3 个项目（晚风 Live Cover 含伴奏+人声+2 转换轨；晴天 对唱版 含 2 说话人+合唱；夜曲 待分离）、2 个模型（星野 3 保存点含 1 个缺试听；晚风男声 2 保存点含 1 个缺试听）、引擎全就绪、无缺失依赖。
  - `firstrun`：无项目、UVR/RVC/多人声均未就绪、12 项缺失依赖 → 验证首次引导、下载、下载后仍缺引擎的提示、高级设置填路径后重检。
  - `deps`：引擎就绪但缺 `uvr.denoise` 与 `rvc.swift` → 验证分离台按所选选项拦截、取消降噪即可开始、设置下载后恢复。
  - `nomodel`：有项目/人声但 `models: []` → 验证 RVC 引导、训练页空模型、最近任务空状态。
- 场景中 Mock 也实现了真实后端的关键行为：`submit` 返回 `{id}`、未知任务 reject `RuntimeError: unknown task`、同项目运行中任务互斥 reject、`delete_stem` 级联 converted、`preview_checkpoints` 生成试听、`train` 逐轮产出保存点并生成试听、`export_mix` 跳过静音轨并输出项目内 `exports/` 路径；`save_settings` 对非空路径模拟重检引擎；`audio`/`checkpoint_audio` 返回合成 WAV（`decodeAudioData` 与波形正常）。
- 运行方式：`cd web && bun run dev`（自动打开 `/dev.html`；`bun run build:mock && bun run preview:mock` 可静态预览构建后的 Mock 版）。**真实交付不依赖以上任何内容。**

---

## 6. 视觉与可用性

- 深色现代风格：墨蓝底 + 紫/青渐变光晕 + 微网格；半透明玻璃卡片、克制 hover 位移、进度条流光、播放 EQ 微动效、页面 CSS 入场动画；`prefers-reduced-motion` 下关闭全部动画。
- 字体：系统字体栈（PingFang SC / SF Pro / 微软雅黑），等宽数字用 `tabular-nums`/mono；无外链字体。图标全部内联 SVG。
- 1280×800 为基准：六页签、主操作按钮尽量在首屏；1440×920（桌面默认）更宽松；1024/900/700 宽自适应（侧边栏 → 顶部横向导航、混音台导出面板下移、卡片/表单单列）；已自动验证 700–1280 无横向溢出。
- 可访问性：原生 `button`/`a`/`input[type=range]`/`checkbox`/`radio`/`select`，所有图标按钮有 `aria-label` 与 `title`，波形可聚焦且支持方向键（混音台 seek），弹窗 `role="alertdialog"` + Esc/焦点管理，Toast `aria-live`，进度条 `role="progressbar"`；表单错误与说明就近展示；`focus-visible` 高亮；禁用态有原因提示。
- 反馈：所有成功操作有 Toast；破坏性操作二次确认；空状态解释「为什么空 + 下一步去哪」；加载中骨架/进度；错误给出可读原因 + 下一步。
- 合规文案：素材库（合法音频/ncm 提示）、训练页（仅本人或授权声音）、RVC 页（授权提示）、设置页（本地处理/版权/免责声明/开源组件）。

### WKWebView 实测发现（重要，已规避）

真实 pywebview（macOS WKWebView）中，当窗口被遮挡/不可见时 `document.visibilityState === 'hidden'` 且 **`requestAnimationFrame` 暂停**。最初使用 Vue `<Transition mode="out-in">` 做页签切换，离开动画依赖 rAF 完成，导致在隐藏窗口下点击导航后旧页面卡在 `page-leave-active`、新页面永不挂载（DOM 只剩旧页）。**修复**：移除路由 `<Transition>`，页面同步挂载，仅用 CSS `@keyframes` 做入场动画；`Waveform` 在 `document.hidden` 时同步绘制并监听 `visibilitychange` 重绘。修复后在隐藏窗口的真实 pywebview 中六页签/真实数据/真实音频解码/试听/混音载入/播放状态均正常（见 §7）。

---

## 7. 自测记录

环境：macOS（Apple Silicon）、bun 1.4.2、node v24、Chrome 159 headless（CDP 驱动，无 Playwright 依赖）、pywebview 6.x + 真实后端（`envs/uvr/bin/python`）。
自测脚本位于 `/tmp`（临时文件，未提交）；截图在 `/tmp/mc-shots/`（未提交，QA 可自行截图存档）。

### 7.1 构建与隔离

- `bun run build`：`vue-tsc --noEmit` 通过；`dist/index.html` 0.61 kB、`assets/index-*.js` ~268 kB（gzip ~92 kB）、`style-*.css` ~96 kB（gzip ~16 kB）。
- `bun run build:mock`：`dist-mock/dev.html` + `assets/main-*.js` + `assets/dev-*.js`（Mock 桥接只在 `dev-*.js`）。
- 生产 dist 扫描：无 `__MUSICCOVER_MOCK__` / `p_demo` / `MusicCover mock` / `scenario` / `crepe` / `mock-bridge` / 合成音频；无本地 API 请求（唯一 `fetch(` 为 Vite modulepreload polyfill 加载自身静态资源）；`dist/index.html` 使用 `./assets/...` 相对路径；`dist/index.html` 位于 dist 根。
- 启动竞态回归：生产 dist + `Page.addScriptToEvaluateOnNewDocument` 注入空 `window.pywebview={api:{}}`，1.5s 后才填充方法并派发 `pywebviewready` → 应用自动进入素材库，无「缺少 get_state」错误、无 mock 标记（`RACE TEST: PASS`）。PM 用真实 pywebview 复测：此前 100% 复现的启动竞态已消除，直接进入素材库。

### 7.2 Mock E2E（Chrome headless，`/dev.html?scenario=demo`）

**60 项断言全部通过，0 条 JS 错误/异常**（截图 01–18）：
- 导入：`pick_files` 导入 2 个文件（.ncm/.flac、自动设当前）；拖拽 `.ncm` → `save_upload` → import（新增项目并设当前）；顶栏切换当前项目。
- 分离：多人声勾选 → 重新分离确认（已有 4 stems 提示清空）→ 阶段进度/日志折叠 → 4 stems（伴奏 + 人声 A/B + 合唱/重叠）→ 旧 converted 清除；stem 试听/暂停；切页回来状态保留。
- RVC：3 源（默认选 2 主唱）、模型/保存点下拉显示当前保存点、高级参数默认收起/可展开、批量转换 2 条 → 转换结果（来源/模型/保存点标注）、试听/暂停、最近任务；生成结果去混音台。
- 训练：20 轮/保存间隔 10 → 2 保存点 + 试听；自动刷新出新模型；保存点试听/暂停；「设为当前」切换为较早保存点并持久化；星野缺试听的保存点点击「生成试听」→ 完成后全部有试听；训练表单无 32k/48k/swift/crepe；训练完成后默认名自动换新（避免重名误报）。
- 混音台：6 轨加载（无错误）；默认静音 2 条源人声 + 较早转换轨（最新转换轨启用）；互斥提示；播放中时间前进；音量 -12dB / 声像 左 50% 即时更新；独奏 → 1/6 发声；暂停保留位置；停止归零；点击波形跳转 50%（0:07.0）；导出 WAV 到 `…/projects/p_demo0001/exports/mix_*.wav`；导出日志含实时参数与静音跳过；「在 Finder 显示」→ `reveal(path)`；MP3 再导出；删除合唱轨（确认 → 项目 stems 同步 5 条）；切换项目停止播放、载入新项目 4 轨、再切回。
- 设置：4 引擎卡、全部就绪、路径展示、刷新引擎检测、打开工作目录、高级设置回填 6 路径、关于与合规信息。

### 7.3 场景与响应式（33 项断言通过，0 JS 错误；截图 20–29）

- `firstrun`：横幅 + 空素材库引导；设置 12 项依赖（约 1.4 GB）→ 一键下载 → deps 清空、模型就绪、引擎本体未装仍如实显示未就绪；高级设置填路径保存 → 重检成功（UVR/RVC 就绪）；横幅仅剩多人声（sherpa-onnx）提示。
- `deps`：分离台因缺少所选降噪模型拦截（按钮禁用 + 缺失项 + 去设置）；取消降噪 → 可开始；下载 2 项后重新勾选降噪 → 可开始。
- `nomodel`：未分离项目 RVC 空状态；切到有人的项目 → 无模型引导「去人声训练」→ 跳训练页空模型；最近任务空状态。
- 响应式：1024×720 / 900×760 / 700×800 下素材库、分离台、混音台均无横向溢出（`scrollWidth == innerWidth`）。
- 生产 dist 直接浏览器打开：先显示连接 splash（不白屏），20s 后显示「未连接到桌面应用」引导 + 重试按钮；无 mock 注入、0 JS 错误。

### 7.4 真实 pywebview + 真实后端（只读/非破坏性冒烟）

`envs/uvr/bin/python` + `backend.Api` + `web/dist/index.html`（真实 workspace：项目 `lead_clip` 3 stems、模型 `test01` 2 保存点、引擎全就绪）：
- 启动直接进入素材库：1 项目、当前项目 `lead_clip`、无横幅、无演示标记、0 报错。
- 六页签同步切换正常：分离台显示真实 3 stems（含「人声（已去混响/降噪） → test01」）且可重新分离；RVC 显示真实源人声、模型下拉「test01 · 当前 第 2 轮 · step 12」、保存点下拉含当前标记、转换按钮「转换为所选音色（1 条）」；训练页显示真实素材与 `test01` 两个保存点；混音台加载真实 3 轨（`audio()` 真实 mp3 → `decodeAudioData` 成功，0 轨错误），默认静音源人声、保留转换轨，播放进入「正在播放 2 / 3 条发声」；设置页 4 引擎全部就绪、依赖全部就绪、工作目录为真实 `workspace`。
- 真实后端已注册任务与契约一致：`convert/download_deps/export_mix/import/preview_checkpoints/separate/train`；`task_errors: {}`。
- 说明：该冒烟在隐藏窗口下进行（rAF 暂停，混音时间不动属预期）；真实可见窗口中时间/播放头由 rAF 正常推进。测试中在训练页误触了 `test01` 的「生成试听」任务（页面显示「生成中…」），窗口关闭时任务中止，`previews/` 为空、无残留进程/状态文件；真实转换/训练/导出完整流程由 PM/QA/lead 实测。

### 7.5 未覆盖 / 已知限制

- **未由本前端独自实测**：真实 Applio 转换/训练/导出的完整长流程（由 lead/QA/PM 跑主流程）；真实 `reveal`/`open_workspace` 的 macOS 文件管理器行为（已确认传入绝对路径）；Windows 下的字体/路径显示（代码无平台硬编码，仅按 `state.platform` 切换「Finder/文件夹」文案）。
- 混音台不持久化轨道参数（音量/声像/静音/独奏为会话状态）；离开页签会停止播放并释放音频（契约要求），返回后轨道参数恢复默认与默认互斥策略。
- 素材库**不支持重命名**（bridge 无 API；契约标注可选）；不支持拖入文件夹（按文件处理）；超大文件拖拽受 WebView base64 内存限制（UI 提示改用「选择文件」）。
- 混音台试听顺序按 `instrumental → vocals → speaker → chorus → converted`，同 kind 按 `created_at`；不提供轨排序/拖拽/裁切/EQ 等（契约非目标）。
- Mock 的合成音频仅用于交互验证，不代表真实音质；`/dev.html` 场景数据不持久化（刷新即重置）。
- 训练页 `sample_rate` 固定 40000、f0 仅 `rmvpe/fcpe`，与 `training.py` 白名单及 lead 口径一致；如后续后端开放 32k/48k 或更多 f0，需同步放开前端选项与校验。
- 依赖列表与引擎状态以 `get_state()` 为准，前端不重复探测；`get_state` 失败时保留重试入口，不清空已有数据（首次失败显示错误页）。

---

## 8. 给联调 / QA 的提示

- 真实运行：`python backend/main.py`（或 `envs/uvr/bin/python backend/main.py`），确认 `web/dist` 为最新构建（`cd web && bun run build`）。若改动了 `web/src` 或 `web/mock-bridge.ts`，记得重新 build。
- 无 Python 环境预览 UI：`cd web && bun run dev`（Mock，默认 `scenario=demo`）；或 `bun run build:mock` 后用任意静态服务器打开 `dist-mock/dev.html?scenario=demo`（注意用 `http://` 服务而非 `file://`，ES module 需同源）。
- 排查问题：任务失败先展开日志（错误默认展开）；设置页查看 `task_errors`、引擎路径与依赖；`get_state` 慢时首屏会停在「正在连接本地引擎」，20s 无桥接会显示引导页。
- 如需在自动化中驱动真实 pywebview：`evaluate_js` 不 await Promise，建议像 `backend/main.py --test-js` 一样在页面加载后等待若干秒再同步读取 DOM；由于隐藏窗口 rAF 暂停，混音播放时间显示不会推进（音频状态/节点仍建立），属预期，以可见窗口或截图为准。
- 截图/验收可参考运行场景：`demo`（全流程）、`firstrun`（引导与下载）、`deps`（拦截与取消选项）、`nomodel`（缺模型引导）。
