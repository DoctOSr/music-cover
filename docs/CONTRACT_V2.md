# MusicCover Studio · v0.2 契约与设计说明（Electron + 项目/工具分离）

> 本文件是 v0.2 的增量契约；未提到的部分沿用 `docs/CONTRACT.md`（后端任务/数据模型/Job/Stem/Model 结构不变）。
> 所有 agent 必须遵守本文件；改动先改这里并通知 lead。

## 1. 总体架构变更（v0.1 → v0.2）

| 项 | v0.1 | v0.2 |
|---|---|---|
| 桌面外壳 | pywebview（Python 窗口） | **Electron**（Node 主进程），跨平台（macOS / Windows / Linux） |
| H5↔Python 桥 | pywebview `js_api` | **Electron preload `contextBridge` → IPC → Python 子进程 stdio JSON-RPC**（无 HTTP 服务） |
| 窗口 | 系统标题栏 | 自绘**顶栏工具栏**（mac 用 hiddenInset 保留红绿灯；win/linux 无边框 + 自绘窗口按钮） |
| 导航 | 6 个平级页签 | **项目**（首页/项目列表/新建项目/项目详情）+ **独立工具**（分离台/音色转换/人声训练/混音台）+ 设置 |
| 打包 | 源码运行 | electron-builder：macOS dmg/zip、Windows nsis/zip，GitHub Actions 构建 |

Python 子进程入口：`backend/rpc_server.py`（新，lead 写）。Electron 主进程负责定位 Python 并 spawn：
`<python> -u backend/rpc_server.py`，cwd=应用根，env 见 §4。

**删除/替换**：`backend/main.py`（pywebview）删除；`requirements.txt` 移除 pywebview；启动脚本改为 Electron。
（`backend/bridge.py` 保留，RPC server 复用它，测试也可直接 import。）

## 2. Electron 桥 API（window.musicCover）

preload 暴露（只读、冻结）：

```ts
window.musicCover = {
  isElectron: true,
  platform: "darwin" | "win32" | "linux",
  versions: { electron, chrome, node, app },
  api: {
    // —— Python 后端方法（与 v0.1 Api 同名、同参数、同返回；全部返回 Promise，失败 reject(Error(message))）
    get_state(), ping(), submit(task, params) → {id}, job(id), jobs(limit),
    audio(project_id, stem_id), checkpoint_audio(model_id, checkpoint_id),
    delete_project(id), delete_stem(project_id, stem_id),
    set_active_project(id), set_active_checkpoint(model_id, checkpoint_id),
    delete_model(model_id), save_upload(filename, b64) → {path},
    save_settings(patch),
    // —— v0.2 新增后端方法
    audio_file(path) → {b64, peaks, duration, format},           // 仅允许 WORKSPACE 内路径；越界/不存在时 reject(Error)
    get_project(project_id) → Project | null,
    cleanup_tool_projects() → {deleted: number},
    // —— Electron 原生方法（主进程实现）
    pick_files(kind?) → string[],       // kind: "audio"(默认，音频/视频/ncm) | "model"(RVC 模型: pth/index/音频参考) | "any"；原生对话框选中后**复制到 WORKSPACE/uploads/picked_<id>/<原名>**再返回（保证路径在工作区内）
    pick_folder() → string | null,
    reveal(path) → boolean,             // Finder/资源管理器显示
    open_workspace() → boolean,
    // 自绘标题栏（win/linux 由页面按钮调用；mac 保留红绿灯）
    window_minimize(), window_toggle_maximize(), window_close(),
    window_is_maximized() → boolean,
    // 运行环境（Electron 主进程，用于首启引导/设置页）
    runtime_info() → { python_found, python, app_dir, data_dir, engines_dir, setup_script, platform },
    run_setup() → {started: boolean, message?: string},
    setup_status() → { state: "idle"|"running"|"done"|"error", tail: string },
  }
}
```

- Python 与 Electron 之间协议（**内部**，由 Electron/`rpc_server.py` 实现）：
  - Electron → Python：每行一个 JSON `{"id": 1, "method": "get_state", "args": []}`。
  - Python → Electron：`{"id": 1, "ok": true, "result": ...}` 或 `{"id": 1, "ok": false, "error": "中文错误"}`。
  - stdout 只允许 JSON 行（Python 必须把普通 print 重定向到 stderr）；请求并发处理；大字段（audio b64 ~数 MB）允许。
- 前端开发期 mock：由 frontend 提供（`window.musicCover` 模拟），生产 dist 不含 mock。
- 所有 UI 文案中文；平台判断用 `window.musicCover.platform`。

## 3. 信息架构（页面与路由，hash 路由）

侧边栏：
- 工作区：**首页** `#/`、**项目** `#/projects`
- 工具：**分离台** `#/tools/separate`、**音色转换** `#/tools/voice`、**人声训练** `#/tools/train`、**混音台** `#/tools/mixer`
- 底部：**设置** `#/settings` + 运行环境状态

**顶栏工具栏（全应用固定）**：
- 左：mac 红绿灯留白（约 78px）/ 非 mac 品牌图标；品牌图标+名称（用 `web/public/brand-icon.svg`，与 Electron 应用图标同源）。
- 中左：面包屑。项目页显示 `项目 / <歌名> / <阶段>`；工具页 `工具 / <名称>`；首页/项目列表 `工作区 / …`。
- 右：`新建项目` 主按钮（首页/项目列表显示）、任务中心（运行中任务数角标 + 点击弹出最近任务/进度/日志）、引擎状态小胶囊（全部就绪/缺依赖，点击去设置）、非 mac 的最小化/最大化/关闭按钮。
- 样式：高约 52–56px，深色玻璃质感，`-webkit-app-region: drag`；所有可交互元素 `no-drag`。标题栏下与内容区有清晰分隔。
- 自绘窗口按钮仅在 `win32`/`linux` 显示；macOS 使用 `titleBarStyle: "hiddenInset"`，内容左侧给红绿灯留空间。

### 3.1 首页 `#/`
- 欢迎/概览：项目数、模型数、引擎就绪状态（缺失依赖提示条 → 设置）。
- 主行动：**新建项目**（主按钮）、**快速分离**（去分离台）。
- 最近项目（最多 6 个卡片，显示阶段状态、时长、更新时间）。
- 工具快捷入口（4 个工具卡片）。
- 最近任务（可展开日志）。

### 3.2 项目 `#/projects`
- 项目卡片网格：封面渐变/图标（按名称生成）、项目名、原曲文件名/格式/时长、阶段状态（已导入/已分离/已转换/已导出）、音轨数、更新时间；操作：打开、删除（确认）。
- 空状态：引导新建项目。
- **新建项目**按钮 → `#/projects/new`。

### 3.3 新建项目 `#/projects/new`（必须有「上传原唱」）
- 表单：
  1. **上传原唱**（必填）：拖拽区 + 选择文件；支持 `.ncm / mp3 / wav / flac / m4a / aac / ogg`；显示已选文件名/大小；选中后可试听（可选）。
  2. **项目名称**（可选，默认取文件名；NCM 用元数据歌名，导入后回填）。
  3. **默认分离选项**（可折叠，默认 hq3 + 去混响 + 降噪，多人声默认关）：与分离台一致。
  4. `创建后自动开始分离` 复选框（默认开）。
- 提交：先 `save_upload`（拖拽时）或直接 `import`（所选路径）→ `set_active_project` → 若勾选自动分离则 `submit("separate", ...)` → 跳转 `#/projects/<id>`，项目页显示进度。
- 未选择原唱时按钮禁用并提示；导入失败显示中文错误。
- 通过 `/tmp` 拖拽（base64）时注意大文件提示改用「选择文件」。

### 3.4 项目详情 `#/projects/:id`（歌曲上下文串联）
- 头部：项目封面图标、歌名、原曲信息（文件名/时长/格式）、状态胶囊、操作（去混音台、导出、删除）与阶段进度条（导入 → 分离 → 音色 → 混音）。
- **阶段导航**（页内步骤/标签，默认显示「概览」或「分离」）：`分离`、`音色`、`混音`。每一步都复用独立工具的核心组件但**限定在当前项目**：
  - **分离**：选项 + 开始/重新分离（确认清除旧音轨含转换轨）+ 进度/日志 + 分轨卡片（波形/试听/删除/转换关系）。
  - **音色**：选择源人声（vocals/speaker/chorus，多选）→ 模型选择（旁有「导入自己的模型」入口：.pth 必选可多个 + .index 可选 + 参考音频可选 + 模型名；导入后可生成/试听保存点）→ 保存点选择（**每个保存点可试听**，`checkpoint_audio`；缺试听时可 `preview_checkpoints`；可「设为当前」）→ 参数（pitch/index_rate/protect/f0）→ 转换 → 结果列表（试听、去混音台）。
  - **混音**：内嵌项目混音台（伴奏/人声/转换轨；默认互斥；音量/声像/静音/独奏/主音量/播放/跳转/导出 WAV/MP3、reveal）。
  - 无模型时引导 `#/tools/train`（可携带 `?from=<projectId>&stems=s_xxx` 预选当前人声素材）；训练完成回到项目页选择新模型。
- 页内保留项目上下文（id 不丢）；切换侧边栏工具后再回到项目继续。

### 3.5 独立工具页（普通页面，不依赖当前项目）
- **分离台 `#/tools/separate`**：上传原曲（选择文件或拖拽；单选即可）→ 分离选项（同项目页）→ 开始 → 结果分轨（波形/试听/在 Finder 显示/清理）。内部用 **ephemeral 项目**（`import` 时 `ephemeral:true`）承载；结果不进入项目列表；支持「重新分离」「清空临时结果」。可给「最近临时结果」列表（ephemeral 项目按时间）。
- **音色转换 `#/tools/voice`**：上传一段人声 → 模型下拉 + 保存点下拉（**可试听保存点**、可设为当前）→ 参数 → 转换为新文件 → 试听/在 Finder 显示；同时显示模型列表与保存点试听入口（补 v0.1 的 RVC 页无试听）。**提供「导入自己的 RVC 模型」入口**（选择 .pth 可多个 + .index 可选 + 模型名 + 可选参考音频；导入成功后模型出现在列表，可为它生成保存点试听）。仅使用 `convert_file` / `import_model` / `preview_checkpoints` 任务。
- **人声训练 `#/tools/train`**：上传多个人声素材（或从项目选择？**必须支持多文件上传**）→ 名称、epochs、batch、save_every、f0（rmvpe/fcpe，采样率固定 40000）→ 一键训练（预处理→提取→训练→索引→每个保存点试听）→ 模型列表（保存点试听、设为当前、删除、**导入模型**）；也支持 `?from=<projectId>&stems=...` 预载入项目人声作为素材（可选加分）。
- **混音台 `#/tools/mixer`**：添加音频文件（多选上传/选择文件）形成音轨 → 每轨波形/音量(dB)/声像/静音/独奏/移除 → 主音量/播放/暂停/停止/点击波形跳转 → Web Audio 实时预览 → 导出 WAV/MP3（`export_mix` 的 `files` 模式）→ reveal 结果。
- 工具页不显示项目选择器；可用 `localStorage` 记住页面本次会话的临时项目/文件列表；切换页面后回来可继续（ephemeral 项目仍在 workspace；设置页可清理）。

### 3.6 设置 `#/settings`
- 运行环境：Electron 应用信息、Python/引擎检测（UVR/RVC/多人声）、缺失依赖列表 + 一键下载（`download_deps`）、运行环境安装/修复（`run_setup` + `setup_status`，Electron 原生；若不可用则显示安装命令）。
- 数据与路径：workspace、engines、UVR/RVC 模型目录、打开工作区、清理临时工具项目（`cleanup_tool_projects`）、清理音频缓存（可选加分）。
- 高级路径设置（uvr_python/rvc_dir/...）保留。
- 关于/开源许可/版权提示/单实例与并发风险说明。

## 4. 环境与路径（Electron 打包）

- **dev（仓库内）**：`MUSIC_COVER_DATA` 默认 `repo/workspace`；engines 默认 `repo/engines`（或 dev 布局 `../envs/uvr`、`../rvc/Applio` 自动探测，保持兼容）。
- **packaged**：Electron 主进程设置：
  - `MUSIC_COVER_DATA = <app.getPath('userData')>/workspace`
  - `MUSIC_COVER_ENGINES_DIR = <app.getPath('userData')>/engines`
  - `MUSIC_COVER_APP_DIR = app.getAppPath()`（代码根，含 backend/、web/dist/、scripts/）
  - Python 探测顺序：`MUSIC_COVER_PYTHON` → `<engines_dir>/app-venv` → `<engines_dir>/uvr-venv` → `<app_dir>/engines/...` → dev fallback `../envs/uvr`（开发机）。所有候选需能 `import webview`？——**v0.2 不再需要 pywebview**；只需 `import ncmdump, sherpa_onnx, numpy, soundfile, requests`（`audio_separator` 由 UVR venv 单独提供）。探测可用 `import ncmdump`。
  - `backend/config.py` 需支持 `MUSIC_COVER_ENGINES_DIR` 作为引擎候选根（lead 改）。
- `scripts/setup_macos.sh` / `scripts/setup_windows.ps1` 增加支持 `--engines-dir <dir>`（或环境变量 `MUSIC_COVER_ENGINES_DIR`），默认仍是 `repo/engines`；供 Electron 的首启安装/修复调用。
- Electron 主进程 spawn Python：cwd=`app_dir`；env 加 `PYTHONUNBUFFERED=1`、`PYTORCH_ENABLE_MPS_FALLBACK=1`、`OMP_NUM_THREADS=1`、`KMP_DUPLICATE_LIB_OK=TRUE`、`MUSIC_COVER_*`；NO_PROXY 包含 localhost。
- 打包：`electron-builder`；产物：
  - macOS：`release/MusicCover Studio-<ver>-arm64.dmg`（+ zip）；本机需实机构建验证。
  - Windows：nsis + zip（在 macOS 上尽量产出或通过 GH Actions；未实机需声明）。
  - 应用文件：electron/、backend/、web/dist/、scripts/、package.json、build/（图标）等；**不打包** engines/workspace/models/大文件。
  - `asar: false`（简化 Python 访问）；图标 `build/icon.icns`/`icon.ico`/`icon.png`（1024）。
  - GitHub Actions：`.github/workflows/build.yml`（macos-latest + windows-latest，npm ci/build web/electron-builder）。
- 首启：Electron 即使找不到 Python 也要能打开窗口，`runtime_info()` 返回 `python_found:false`，前端显示引导（安装命令 + 运行环境安装按钮 `run_setup`；`run_setup` 在 Electron 主进程执行 setup 脚本并写日志，`setup_status` 可查）。设置页可见。

## 5. 后端任务增量（输出保持 JSON 可序列化）

- `import`：**ephemeral 项目不得改动 `app_state.active_project_id`**（前端也不应对 ephemeral 调 set_active_project）。params 增加 `ephemeral?: bool`（项目写 `"ephemeral": true`，名称可为 "临时 · <name>"）与 `name?: str`（可选的自定义项目名；只传 1 个路径时生效，多路径时忽略）。get_state 返回所有项目（含 ephemeral，前端自行过滤项目列表）；新增 `get_project(id)`、`cleanup_tool_projects()`。
- `export_mix`：新增 `files: [{"path","gain_db","pan","muted"}]` 模式（与 `tracks` 二选一）；输出到 `WORKSPACE/exports/mix_<ts>.<ext>`，结果 `{rel(相对 workspace), path, duration}`；`tracks` 模式行为不变。
- `convert_file`：`{"path": "<workspace 内音频>", "model_id", "checkpoint_id", "pitch", "index_rate", "protect", "f0_method", "de_electric"?: bool}` → 输出到 `WORKSPACE/tools/convert/convert_<ts>_<slug>.wav`，结果 `{"path": abs, "rel": 相对 workspace, "duration": s, "label": "..."}`；校验路径在工作区内；复用现有转换校验/原子写入；TASKS 中新增 `convert_file`。
- `train`：来源增加 `files: ["<workspace 内音频路径>", ...]`（与 `sources` 可混用，至少一个）；其余不变。
- `import_model`（新增，rvc）：把用户自己的 RVC 模型导入模型库。`{"paths": ["<workspace 内 .pth>", ... 1 个或多个],"index_path": "<workspace 内 .index>" | null | "","name": "自定义模型名" | "","reference_path": "<workspace 内参考音频>" | null, "auto_preview": true|false（可选）}`。
  **试听策略**：`auto_preview` 省略时 = 是否给了 `reference_path`；为真则导入后用该参考音频为每个 checkpoint 生成 12s 试听（MPS 调用），false 则轻量导入、试听由前端链式 `preview_checkpoints {model_id, path: reference_path}` 生成；`import_model` 属于 HEAVY_TASKS（与训练/转换串行）。规则：仅接受 workspace 内路径；每个 pth 必须通过 `is_valid_checkpoint_file`；name 为空时取第一个 pth 文件名（去扩展名，可去掉常见的 `_e_...s` 后缀；默认名会做安全处理）；**自定义名字非法（含 `/ \ ..`、以 `.` 开头、`G_`/`D_` 前缀、`.pth/.index` 后缀、Windows 保留名、超长 >64）直接拒绝**（中文错误）；若模型目录已存在则报错“模型已存在”；创建 `rvc_models_dir/<id>/`，按原名复制 pth（重名加后缀）、可选复制 index（保留文件名，`index_rel` 识别）、可选 `reference.wav`；模型来源标记 `source="imported"`，写入 rvc_state；**扫描器需支持导入模型里任意推理 pth**（排除 `G_*`/`D_*`；保存点 label 用文件名主干；保持 `*_e_*s.pth` 旧 label 规则）；结果 `{"model_id","name","checkpoints":[{"id","label","filename"}]}`。`TASKS` 增加 `import_model`。
- `preview_checkpoints`：params 增加可选 `path`（workspace 内音频路径）作为试听参考（与 project_id/stem_id 互斥，优先 path）；供导入模型用任意人声生成保存点试听。
- `audio_file(path)`（bridge/lead）：只允许解析后位于 WORKSPACE 内的文件；返回 `media.get_audio_payload(path)`。
- 校验范围：所有接受路径的新增入口必须 `resolve()` 并确认在 WORKSPACE 内，否则中文报错"路径无效"。

## 6. 视觉设计规范（Apple Logic Pro 风格）与应用图标

**总方向（用户明确要求，覆盖 v0.2 旧“玻璃/渐变”方案）**：按 **Apple Logic Pro** 这类专业音频工作站的观感做——中性深灰、扁平面板、细发丝分隔线、克制的单一蓝色强调色、系统字体、紧凑但清晰的桌面软件排版；**不要紫色/青色多彩渐变、不要玻璃拟态/毛玻璃/霓虹光晕/大面积装饰图形**。看起来要像正规专业桌面应用，而不是营销落地页。

### 6.1 颜色与表面
- 背景：`#1C1C1E`（窗口底）/ `#232326`（面板）/ `#2A2A2D`（次级面板、标题栏）/ `#303034`（悬停）/ `#3A3A3D`（分隔、1px 描边）。
- 文字：主 `#EDEDED`；次 `#C7C7CC`；弱 `#98989D`；极弱 `#6E6E73`。
- 强调色：Logic 蓝 `#4DA3FF`（主按钮/选中/焦点/播放头），悬停可用 `#6AB4FF`；成功 `#4CD964`；警告 `#FFB300`；错误 `#FF453A`。**全应用仅此几色，不使用多色渐变按钮**。
- 选中态用浅灰底或蓝色细描边；卡片 = 扁平深灰 + 1px `#3A3A3D` 边框 + 极小阴影（或无阴影）；圆角 6–10px（按钮 6–8px，面板 8–10px）。
- 禁止：`linear-gradient`/`radial-gradient` 作为主背景或按钮底色、`backdrop-filter: blur()`、发光 box-shadow、`transform: scale()` 装饰、闪烁/大幅入场动画（可保留 120–160ms 的 opacity/位移微动效）。

### 6.2 字体与清晰度（解决字体模糊）
- 字体栈：`-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Helvetica Neue", "Segoe UI", "Microsoft YaHei", sans-serif`；数字/时间/波形参数用 `font-variant-numeric: tabular-nums`；等宽信息用 `"SF Mono", ui-monospace, Menlo, Consolas`。
- 字号：正文 12.5–13.5px（最小 11px，**禁止 10–10.5px 正文/标签**）；面板标题 14–16px；页面标题 22–26px；工具栏标签 12px；按钮 12.5–13px。行高 1.4–1.5。
- **移除** `-webkit-font-smoothing: antialiased` 与 `text-rendering: optimizeLegibility`（在 Electron 暗底上会让小字发虚/过细）；用默认 `auto`。不要在 `html/body/#app` 或文字祖先上使用 `transform`、`scale`、`zoom`、`filter`、`backdrop-filter`、`will-change`。
- Electron 侧（infra）：`webPreferences.zoomFactor: 1`，窗口 `did-finish-load` 后 `webContents.setZoomFactor(1)`；拦截 Cmd/Ctrl + `+/-/0` 缩放快捷键（固定 100%，或只允许重置为 1）；保持高 DPI（不要强制 device scale factor）；页面 `<meta name="viewport" content="width=device-width, initial-scale=1">`。
- 布局：100% 缩放下，1280×800 可用且无横向滚动；内容区不要依赖 `zoom`/`transform: scale()` 适配。

### 6.3 顶栏 / 工具栏（Logic 风格控制栏）
- 高 44–48px，深灰 `#2A2A2D` 实色（无模糊），底部 1px `#3A3A3D`。
- 左：mac 红绿灯留白 / 非 mac 品牌小图标；品牌名用 13–14px 中等字重（不做发光渐变字）；面包屑 12px 灰色，当前项白色。
- 右：`新建项目` 用蓝色小按钮（非渐变）、任务中心图标按钮（运行中显示蓝色小圆点/数字角标）、引擎状态小指示（绿点/黄点 + 一行小字）、非 mac 的最小化/最大化/关闭（细线图标，悬停 `#3A3A3D` 弱或红色关闭）。
- 可用分隔线把工具栏分成 2–3 个区段（类似 Logic 控制栏的 transport / display 分区），但信息不要堆砌。

### 6.4 混音台（Logic 风格）
- `MixWorkbench` 做成**通道条**：每条轨道一列——顶部轨道名/颜色点、`M`/`S` 小按钮（Logic 式，M 黄/S 蓝或统一蓝灰）、声像小条、竖直推子（fader）+ 电平条（可用 CSS 或 canvas 显示简化电平）、轨道波形/音频信息区可保留在轨道卡另一区；底部/右侧主输出通道条（Master volume）。不要用大号圆角卡片+紫青渐变。
- 波形颜色：Logic 蓝/灰，背景 #1F1F21；播放头白色/蓝色细线。
- 播放控制条（播放/暂停/停止/时间/跳转）放在混音区上方，风格类似 Logic transport bar（黑色/深灰底、圆角小按钮、等宽数字）。

### 6.5 页面通用
- 首页（仪表盘）不要大号渐变 hero：用简洁的标题 + 新建项目/快速分离按钮 + 状态条 + 最近项目列表/网格 + 工具入口（低调的小卡）。
- 新建项目、项目详情阶段、工具页用“面板式”布局（左侧/顶部阶段导航 + 右侧工作区）；分隔线、分组标题（11–12px 灰色小标题）清晰；按钮工具栏紧凑。
- 图标全部用细线风格（1.5px stroke）同色系；不要彩色 emoji 作为主要图标（可少量保留但统一风格）。
- 动效：悬停 120–180ms 颜色/亮度变化即可；禁止入场 scale/发光。

### 6.6 应用图标（v0.2.1 重做：更简约）
- 用户反馈上一版图标偏复杂/不好看 → 重做为**极简**：
  - 深石墨色圆角 squircle（纯色或极轻的纵向明暗，不要渐变发光、不要同心圆环、不要星芒、不要蓝色弧形装饰、不要投影）。
  - 中心只保留一个干净的音乐/声波符号：推荐 **5 根等宽圆角竖条**（中间最高，左右对称递减；统一银白/浅灰，仅中间一根用 Logic 蓝 `#4DA3FF` 做唯一强调色）；或同等的极简“波形/音符”符号。整体一眼可辨，32px 下仍清晰。
  - 1024×1024，透明外缘，mac 圆角规范（边缘留白 ~10%）。
- 生成 `build/icon.png`（1024）、`build/icon.icns`、`build/icon.ico`、`build/icon.svg`；`build/brand-icon.svg`、`web/public/brand-icon.svg`、`web/public/favicon.svg` 使用同一极简 mark（小尺寸版可去掉 squircle，仅符号）。
- **应用名称**：菜单栏 / Dock / 任务栏 / 关于面板必须显示 **MusicCover Studio**（dev 模式也不能显示 Electron）：Electron 主进程 `app.setName('MusicCover Studio')`，macOS 自定义应用菜单首项 label 为 MusicCover Studio（含关于/隐藏/退出），`app.setAboutPanelOptions` 设置应用名；打包 productName/可执行文件名一致。窗口标题保持 `MusicCover Studio` / 路由页标题。

### 6.7 去电音（可选，实验性）
- 用户要求：RVC 转换后“电音”难免，需要可选的去电音功能。
- 方案（详见 `docs/DE_ELECTRIC.md`，调研结论）：
  1. **参数预设**：`protect` 0.5、`index_rate` 0.5、`f0=rmvpe`、避免极端变调/自动修音；前端提供「自然（少电音）」一键预设。
  2. **S/SH 电音修复后处理**（默认接入）：参考 `yurij-maruda/RVC_natural` 的 sibilant-transplant（MIT），在长 S/SH 段把转换输出的高频替换为原始输入的真实气声，保持时长/采样率；作为 `convert`/`convert_file` 的可选 `de_electric` 开关；UI 复选框默认开启并标注“实验性”，可关闭 A/B。
  3. 调研但本轮不默认接入：`0xcjy/uv-mel-residual-repair`（清辅音 Mel 残差修复，需要额外 ONNX 权重）、VoiceFixer/Resemble-Enhance（通用语音修复，可能改变音色/音质）；文档说明后续可加。
- **显式口径**：后端 `convert`/`convert_file` 的 `de_electric` 默认 `false`（省略不启用，`false` 与旧输出一致）；UI 复选框默认勾选并显式传 `true`（可关 A/B）；失败时保留转换结果并回填 `de_electric=false` + `de_electric_error`（job 日志 warning）；成功回填 `de_electric=true` + `de_electric_segments`。
- 说明与限制：仅修复这一类电音/气声伪影，不能消除训练数据/模型本身导致的机械感；模型质量与素材仍是第一因素；若原始素材中检测不到长 S/SH（如纯元音片段），segments 可为 0，不视为失败。

## 6.5 RVC 模型导入（用户补充需求）

- 入口：人声训练页模型列表、独立音色转换页、项目详情「音色」阶段 → 「导入模型」。
- 流程：点击导入 → 弹窗填写模型名（可选）→ 选择 `.pth`（必选，可多选）→ 选择 `.index`（可选）→ 选择参考音频（可选，用于生成保存点试听）→ 提交 `submit("import_model", {paths, index_path, name, reference_path})` → 成功刷新 state 并把新模型设为当前；失败显示可读错误（如“模型已存在/不是有效的 RVC 模型”）。
- 导入的模型立即出现在模型下拉中，保存点可试听（有参考音频则导入后自动生成；否则用 `preview_checkpoints` 配合当前人声/已选 source）；可设为当前；可在 `convert` / `convert_file` 中使用。
- 导入文件用 `pick_files("model")`（Electron 会复制到 workspace/uploads）；模型名默认取 pth 文件名（去掉 `_e_...s` 后缀）。
- 可删除导入的模型（现有 delete_model）；同名模型存在时不允许覆盖（提示先删除或改名）。

## 7. 验收（v0.2）

- `npm run electron:dev` / 打包后的 app 能打开；窗口自定义顶栏正常（mac 红绿灯、win 自绘按钮）；图标出现在 Dock/任务栏与窗口。
- 首页/项目/新建项目/项目详情/4 个独立工具/设置 全部可用；新建项目必须上传原唱；项目详情三阶段串联；独立工具可离线（不含当前项目）完成。
- 无 Python/依赖时应用能打开并引导安装/下载；有环境时完整主流程跑通。
- QA：Electron UI 冒烟 + 真实主流程；旧 v0.1 测试更新/删除 pywebview 依赖。
- 文档（README/QUICKSTART/INSTALL/PRODUCT/ACCEPTANCE/QA_REPORT/REVIEW）更新到 v0.2（Electron、新导航、新项目流程、工具页、打包方法、跨平台声明）。
- 提交并推送到 GitHub main。

---

## 8. v0.2.2 增量（用户反馈：波形拖动 / 卡片布局重做 / 混音台音色与干湿）

> 版本 0.2.2；对应 task-24（后端混音 DSP）、task-25/26（前端）、task-27（QA）、task-28（PM）、task-29（devmgr）、task-30（infra/release）。

### 8.1 所有预览波形支持鼠标拖动进度指针
- 适用范围：项目中所有使用 `Waveform` 的预览位置（StemCard 分轨/转换轨/结果、VoiceWorkbench 源人声列表、转换轨卡片、MixWorkbench 每个通道条波形）+ 混音台 transport 进度条。ModelLibrary 无波形（仅试听按钮，不在此列）。
- 交互：`pointerdown` 立即把播放指针移到按下位置并 `setPointerCapture`；按住拖动时指针连续跟随（`pointermove`，rAF 节流）；`pointerup/pointercancel` 结束；也支持点击、方向键/Home/End（保持 aria slider）。`cursor: grab/grabbing`、`touch-action: none`、禁止选中文本。
- 预览卡片（StemCard / Voice 源人声 / 转换轨）：按下时若正在播放先暂停，拖动期间只移动指针（进度显示立即跟随）；松开后从新位置播放；若此前未加载/未播放，则加载后从落点开始播放。同一时刻仍只有一个试听（audition 单例）。
- 混音台通道波形/transport：按下与拖动实时 seek（播放中从新位置继续，暂停时只移动指针）；不得因拖动重启整个页面/通道；松手后继续当前播放状态。
- 键盘与 aria 保持；QA 需用真实指针事件验证拖动前后指针位置、进度/时间显示与播放状态。

### 8.2 混音台：每轨「透亮度」与「干湿度」（实时预览 + 导出一致）
- 每个音轨通道条（非 Master）新增两项「音色」控制：
  - **透亮度** `brightness_db`：范围 **-12 … +12 dB**（默认 0，步进 0.5 dB）；高架滤波（high-shelf），中心频率 **3200 Hz**，`Q=0.7071`（RBJ shelf S=1）；正值提亮/更透，负值更闷。
  - **干湿度** `wet`：范围 **0 … 1**（UI 0–100%，默认 0，步进 1%）；线性干湿比 `dry=(1-wet)`、`wet=wet`，混响为确定性立体声卷积混响（recipe 见下）。
  - 重置按钮同时还原音量/声像/透亮度/干湿度（0/0/0/0）。控制值与 `aria-label` 明确（如“透亮度（dB）”“干湿度（%）”），通道条显示当前数值。
- **实时预览**：`mixer-engine` 每轨 Web Audio 链：`BufferSource → BiquadFilter(highshelf 3200Hz, gain=brightness_db) → GainNode(推子) → 声像/上混 → 分支：dry Gain(1-wet) → master；wet → Convolver(IR, normalize=false) → wet Gain(wet) → master`。拖滑块用 `setTargetAtTime` 实时生效（不重启播放）；静音/独奏/推子/声像语义不变；导出仅统计发声轨。
- **声像/电平必须与后端同律（v0.2.2 修复 P1）**：不再用 `StereoPannerNode`。前端：单声道轨先等功率上混为立体声 `L=R=mono×0.70710678`（与后端 ffmpeg `-ac 2` 一致）；立体声轨保持；随后与后端相同的平衡声像 `θ=(pan+1)·π/4`、`gl=min(1,√2cosθ)`、`gr=min(1,√2sinθ)`（`pan=0 → 1,1` 即 0 dB；硬左/硬右只留一侧），用 `ChannelSplitter(2)→GainL/GainR→ChannelMerger(2)` 实现，实时更新两增益。目标：任一 mono/stereo 轨在任意 `gain_db/pan` 下，预览与导出电平/声像逐点一致（中心立体声 0 dB、单声道中心 −3.01 dB；硬左/右与中间声像与 `_pan_gains` 一致）。旧导出 `_pan_gains` 不变（保持旧输出逐位一致）。
- **导出（后端 `export_mix`）**：`tracks[]` 与 `files[]` 每项新增可选字段 `brightness_db`（默认 0，clamp [-12,12]）、`wet`（默认 0，clamp [0,1]）；`master_gain_db` 不变。缺省/0 时必须与旧输出逐位一致（跳过处理，保证旧测试与行为不变）。非法数值给中文可读错误（沿用 `_num` 风格）。日志记录每条 `透亮度 ±x dB，干湿度 n%`。
- **DSP recipe（前后端必须按同一配方实现）**：
  - 高架：Web Audio `highshelf` 3200 Hz / Q 0.7071 / gain dB；Python 用 RBJ 高架（S=1, fc=3200, A=10^(dB/40)），可经 FFT/OLA 施加；0 dB 时恒等。
  - 混响 IR（秒级，采样率取输出 SR，Python=44100；JS 用 `ctx.sampleRate`）：长度 **1.2 s**；预延迟 **20 ms** 零；xorshift32，左种子 `0x4D435631`、右种子 `0x4D435632`；均匀噪声 `[-1,1)`；包络 `exp(-6.9078*n/N)`；前 5 ms 线性淡入；一阶低通 `y[n]=y[n-1]+0.5*(x[n]-y[n-1])`；每声道按 `sum(y^2)=1` 归一化。JS `ConvolverNode.normalize=false` 并载入同配方 IR；Python 用同配方 IR 做卷积（每声道与对应 IR 卷积）。
  - 顺序：先高架 → 推子/声像（等功率）→ 干湿混合 → 汇总；混响尾部按总时长截断（不延长导出时长）。
- **测试**：`export_mix` tracks/files 两模式：默认参数结果与旧版逐位一致；brightness +12/-12 高频段能量显著升降；wet=0.5 时出现可测混响衰减（如脉冲/静音尾部能量）且 `dry=1-wet`；时长/采样率/声道不变；clamp/非法数值报错；日志含新字段。前端：滑块可实时改动（播放中不中断）、值与导出 payload 一致、mock/真实 Electron 可验证；QA 实跑导出并用频谱/能量验证。

### 8.3 卡片布局重做 + 子页签 + 底部固定操作栏
- 问题：左右两列卡片高度不一致、下方卡片位置漂移；信息层级散。重做原则：
  1. **不再并排使用高度不可控的不对称卡片列**；功能分区改用**子页签**（`SubTabs`，Logic 风格分段/下划线标签，带数量 badge），一次只展示一个页签内容；页签内容单列或等高网格（`align-items: stretch`、等宽等高、固定 min-height）。
  2. **底部固定操作栏**（`BottomActionBar`，sticky 于内容区底部、实色+顶部分隔线、高约 56–64px）：承载当前页主操作与关键摘要（如当前选择/模型/参数/数量），主按钮固定在右侧；不遮挡内容（内容区底部留白）；Toast 不与操作栏重叠。切页签/滚动时操作栏位置固定。
  3. 卡片统一 `.card` 间距、内边距、圆角、标题层级；列表/网格行高一致；无内容时用等高 EmptyState，避免高度突变。
- 页面规划（可微调，但必须达成"无不对称、下方不漂移、主操作固定"）：
  - **首页**：统计条（4 等宽卡）→ 最近项目（全宽等高网格）→ 独立工具（全宽 4 等宽卡）→ 最近任务（全宽卡，无并排不对称列）。
  - **新建项目**：上传原唱 → 项目设置（垂直分组或等高卡）→ 底部操作栏「创建项目并开始分离」；无左右不等高。
  - **项目详情**：头部/阶段条/task 进度保持；分离阶段子页签 `分离设置 | 分离结果(N)` + 底栏「开始/重新分离」；音色阶段子页签 `转换 | 模型库 | 转换结果(N)` + 底栏（当前源/模型/保存点摘要 + 去电音状态 + 转换按钮）；混音阶段子页签 `混音 | 导出` + 底栏（transport 播放/停止/时间 + 导出按钮）；混音通道全宽等高。
  - **独立工具**：分离台（`分离设置 | 分离结果` + 底栏）；音色转换（同音色阶段，含文件上传）；人声训练（`训练设置 | 模型与保存点` + 底栏「开始训练」+ 摘要；任务进度置顶）；混音台（`混音 | 导出` + 底栏 transport+导出）。
  - **设置/项目列表**：全宽分组/等高网格；不出现并排不等高卡。
- 1280×800 与 1440×920 均不得横向滚动；主操作在底部栏始终可见；页签切换不导致布局跳动（内容区高度稳定/自然滚动）。
- 保留语义/aria/可见文案以便自动化；新增关键元素 `data-testid`（如 `subtab-*`、`actionbar`、`action-primary`、`waveform`、`mixer-tone-brightness`、`mixer-tone-wet`）。

### 8.4 兼容与验收
- 旧项目/旧工具输出/旧 API 调用（不带新字段）行为不变；`export_mix` 返回结构不变（`rel/path/duration`）。
- 版本 0.2.2（package.json / web / config / 文档 / 打包）；QA 更新 Electron 流程与截图、waveform 拖动与 mixer DSP 验证；README/QUICKSTART/PRODUCT/ACCEPTANCE/REVIEW/QA_REPORT 更新；打 tag `v0.2.2` 自动发布 GitHub Release。

### 8.5 用户第二轮反馈（v0.2.2 内）：底栏单行精炼 + 混音台横向轨道行
> 用户反馈演进：初版底栏 60px 太矮 → 加高到 84px+两行摘要后，用户觉得**太高**，要求「**保留一行的选项，再窄一些**」→ 最终口径：**单行摘要 + 68px 高 + 按钮略大于初版（主按钮 42px / 次按钮 36px）**；混音台改为**横向轨道行**（每轨响度在左侧、特效左侧下拉默认折叠）不变。
- **底部操作栏（BottomActionBar）**：`--actionbar-h: 68px`（初版 60、两行版 84 均作废）；主按钮 `.ab-primary` 高 **42px**（font 13.5–14px，padding 0 18px）；底栏内次按钮/ghost 高 **36px**、图标按钮 36×36；左侧摘要**单行**（不再有第二行 `actionbar-summary-2`），把关键数据压缩进一排 chips（保留每页主数据 + 关键参数；次要信息在 1280 下可隐藏/省略并带 `title` 全文）：
  - Voice（项目/工具）：源 / 音色 / 保存点 / 去电音 / 预设（如有）/ 参数摘要（变调·索引·保护·F0）/ 结果数（窄屏可省输出/提示）。
  - Mix（项目/工具）：transport 后：发声 N/M / 主音量 / 格式 / 音色摘要（如 `test01 透亮 +6.0 dB·干湿 50%`；无设置显示透亮 0/干湿 0）。
  - 分离：选项 / 原曲+时长 / 分轨数 / 项目或临时；训练：素材 N / 模型名 / N 轮·每 N 轮保存·F0 / 模型库 N / 已选源；新建：原唱 / 项目名 / 自动分离 / 默认选项 / 阻塞或就绪。
  - 联动：`html.has-actionbar .page-wrap` bottom padding = `--actionbar-h + 40px`；`.toast-host` bottom = `--actionbar-h + 20px`；底栏保持 opacity-only 入场、fixed、`bottom==innerHeight`。1440×920 与 1280×800 无横向滚动、单行摘要不裁剪关键数据/不溢出（次要 chip 可 1280 隐藏）、主按钮可见可点；切页签底栏 rect 稳定。
- **混音台（MixWorkbench，项目+工具共用；替换竖向通道条）**：
  - 每个音轨一行**横向轨道行**（`data-testid=channel`；保留 `.ch-name` 等可读类名）：左侧控制区**紧凑**（`clamp(232px, 21%, 268px)`，1280≈232 / 1440≈248；早期 320–370px 作废）含色点、音色名、M / S / 试听 / 删除，以及**响度**水平滑块（gain_db，`data-testid=mixer-volume`，显示 dB）、**特效**按钮、重置（紧凑）；右侧为**横向长波形**（`data-testid=waveform`，高约 52px，1280 下宽约 750–780、1440 下约 880–910；点击/拖动 seek，静音变暗）。行高约 88px（折叠）。
  - **特效下拉**（左侧）：按钮 `data-testid=mixer-fx-toggle`（`aria-expanded`、`aria-controls`；显示 `icon + 特效 + caret`，非默认值时显示小圆点；完整摘要（如「声像 左 40% · 透亮 +6.0 dB · 干湿 50%」）放 `title`/`aria-label`，不再内联长文本），默认**关闭且不渲染面板**；点击后展开 `data-testid=mixer-fx-panel`（位于该轨下方），含 声像 Pan（`mixer-pan`）、透亮度（`mixer-tone-brightness` + `-value`）、干湿度（`mixer-tone-wet` + `-value`）；同一时间只展开一轨；实时预览不重启、导出 payload/字段/日志/语义不变；重置还原响度/声像/透亮度/干湿度。
  - **Master 行**：`data-testid=master-row`，左侧色点 + Master + **主音量**水平滑块（`master-volume`，`-60..+6 dB`，显示 dB）；右侧主输出说明/摘要（不再用竖向推子）。
  - 保留子页签 `混音 | 导出` 与底栏（transport 播放/停止/时间/进度 + 导出按钮 + 两行摘要）；导出页签内容不变；tool-mixer 空态行为不变。
  - 1440×920 / 1280×800：无横向滚动；行完整；5 轨 + Master 可纵向滚动；行高折叠约 82–88px，展开特效面板增高；QA 需断言「默认不展示特效控件 → 点击特效后出现」并重拍 06/10/22/23 等。

---

## 9. v0.2.3 增量（本地候选；**未发布**）——进度合并 / 主音量上移 / 高级 EQ / “假”感优化

> 用户反馈：① 项目进度两个面板重复 → 下方阶段卡并入上方进度条，保留连线与状态；② 混音台主音量移到上面；③ 每个分轨提供 EQ 高级设置；④ 调研 AI 翻唱“假”感（电音、人声闷等）并给出优化选项；⑤ **未明确要求前不得发布仓库/Release**（本轮只做本地实现、构建与验证，不 push/tag/Release/改 GitHub）。

### 9.1 项目页单一行进度（合并重复面板）
- 删除下方 `.pd-tabs` 三卡阶段切换；**只保留顶部一条进度条**，并升级为可点击的阶段导航：`导入（已完成/不可点）→ 分离 → 音色（可选）→ 混音`。
- 每个阶段节点必须同时保留/展示：**连接线**（已完成段高亮/未完成段灰色）、**状态**（done 勾/当前高亮/待办圆点，保留阶段计数或摘要，如「分离 · 5 条音轨」「音色 · 1 条转换轨」「混音 · 待导出/已导出」）、阶段名与可选标记；点击 分离/音色/混音 节点切换阶段（`aria-current`/`aria-label`，`data-testid=stage-step-<key>`）；当前阶段高亮、done 保留；与子页签/底栏不冲突；1440/1280 不换行溢出。
- 头部其余元素（歌名/元信息/操作按钮/任务进度）不变；`stage-content` 仍只渲染当前阶段；空态逻辑不变。

### 9.2 混音台主音量移到上面
- **Master/主音量行移到轨道行列表上方**（顶部 Master 条：色点 + Master + 「主音量」水平滑块 -60..+6 dB 步 0.5 + dB 值 + 导出摘要；`data-testid=master-row`、`master-volume` 保留），轨道行在其下方依次排列；不再在底部重复 Master 行。布局/等高/无横滚约束保持；底栏 transport/导出不变。
- 视觉上 Master 行可略强调（如更深的背景/顶部圆角），与轨道行同宽；无 FX/M/S/删除。

### 9.3 每轨 10 段图示均衡器（EQ 按钮 + 弹出面板；v0.2.3b 用户最终口径）
> 用户反馈：EQ 要是**按钮选项**，点击打开 **EQ 面板**，做成 **10 段均衡器**即可（替代 3 段 EQ 内嵌在「特效」里的做法）。
- **入口**：每轨左侧控制行新增紧凑 **「EQ」按钮**（`data-testid=mixer-eq-toggle`，`aria-expanded`/`aria-controls`，非默认时显示小圆点；与「特效」按钮并列，左列仍 `clamp(232px,21%,268px)` 不溢出）。**默认不展开**；点击打开该轨 EQ 面板（同一时间仅一个；`data-testid=mixer-eq-panel`；Esc/点外部/完成关闭）。Master 无 EQ。
- **10 段图示 EQ**：中心频率固定为 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`；每段 ±12 dB、步进 0.5 dB、默认 0；每段为 RBJ **peaking** 滤波器（Q=1.41，约 1 倍频程）。面板为 10 根竖直滑块（带频率刻度与 dB 数值，`data-testid=mixer-eq-band-0..9` + `mixer-eq-band-<i>-value`），标尺 ±12/0；实时生效（`setTargetAtTime`，不重启播放）。按钮 `清晰去闷`（`mixer-eq-preset`）、`重置 EQ`（`mixer-eq-reset`）、`完成`（`mixer-eq-close`）。
- **「清晰去闷」预设**：EQ 10 段（32→16k）= `[0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]` dB，同时透亮度 +1.5 dB、干湿度 12%（声像/响度不变）；可继续手调。整轨「重置」清空 响度/声像/透亮度/干湿度/10 段 EQ。
- **「特效」下拉面板**：仅保留 声像 Pan、透亮度（3200Hz high-shelf ±12）、干湿度（0–100% 卷积混响）；移除 3 段 EQ 区块。
- **DSP 链**：`EQ band0..9 (peaking 32..16k Q1.41) → 透亮度(3200 shelf) → 增益 → 等功率声像 → 干湿 → 汇总 → Master`。默认/全 0/缺省 → 旧路径逐位一致；每个 0 dB 段跳过。
- **导出**：`tracks[]`/`files[]` 新增可选 `eq_bands_db`（长度必须为 10 的数值数组；缺省/null → 全 0；每项 clamp [-12,12]；非数组/长度≠10/非数字/bool/NaN/Inf → 中文可读错误；数字字符串接受）；旧 `eq_low_db/eq_mid_db/eq_high_db` 字段废弃（不再使用）。日志保留 `透亮度 ±x.x dB，干湿度 n%` 子串；任一 EQ 段非零时追加 `，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段；频率标签 32Hz…16kHz）。默认不追加。结果仍 `{rel,path,duration}`。
- **Web Audio**：在 3200 highshelf 前串联 10 个 `BiquadFilterNode('peaking', freq, Q=1.41, gain=band)`；实时更新 `gain` 不重启；`exportTracks`/payload/mock/`__mcLastExport` 改为 `eq_bands_db`（10 元数组）；`docs/MIXER_DSP.md` 同步 10 段配方与验证（替换原 3 段 §10）；`docs/DE_FAKE.md`/README/QUICKSTART/PRODUCT/ACCEPTANCE/UI_NOTES 同步。
- **测试**：默认/全 0/缺省逐位一致；单段与多段频响（32Hz/125Hz/1kHz/4kHz/16kHz 等）对独立 RBJ 参考；组合链（含透亮度/干湿/gain/pan）corr；`eq_bands_db` 长度/类型/clamp/错误无残留；tracks/files 同 SHA；3min 性能；Web Audio 与后端同配方；面板默认不渲染→点 EQ 按钮打开→10 滑块范围/实时/预设/重置/关闭；导出 payload/日志；旧 3 段测试与文档同步替换。

### 9.4 人声“闷/假”优化选项（转换阶段 + 混音阶段 + 研究文档）
- 新调研文档 `docs/DE_FAKE.md`：系统梳理 AI 翻唱“假/电音/闷/齿音/机械/干瘪”的成因与去除/缓解路径（含引用与局限），并映射到本应用选项；不夸大、不做“一键变真人”承诺。
- **转换阶段新增可选 `de_muffle`（「清晰人声（去闷/提亮，实验性）」）**：
  - API：`convert` / `convert_file` 新增可选 `de_muffle?: bool`，默认 `false`；UI 复选框默认勾选，可关 A/B。
  - DSP（确定性、只作用于转换后的干声，不改语速/音高/时长）：高通透 70 Hz（highpass Q0.707）→ 去浑浊 peaking 250 Hz **-2.5 dB** Q1.0 → 临场感 peaking 3500 Hz **+3.0 dB** Q0.9 → 空气感 high-shelf 9000 Hz **+2.5 dB**（S=1）；0/未启用不处理；失败保留转换并回填 `de_muffle=false`+`de_muffle_error`+日志警告；成功 `de_muffle=true`，时长/采样率/声道保持；`de_electric` 之后执行。
  - 结果/日志/UI 显示去闷状态；与去电音可独立开关。
- **转换预设**（v0.2.3 修正 protect 语义：**0.5=关闭保护、越低保护越强**，Applio 仅 `protect<0.5` 生效；原 0.5 预设作废）：
  - 「自然（少电音）」= **protect 0.33** / index 0.5 / rmvpe / 原调 / 去电音开 / 清晰人声关；
  - 「**清晰（去闷）**」= **protect 0.33** / index 0.6 / rmvpe / 原调 / 去电音开 / 清晰人声开；
  - 两者均可继续手调；UI 参数区提示必须写清「0.5=关闭保护；越低越保留原声呼吸/齿音等清辅音（默认 0.33，可试 0.30–0.45）；过低可能不够像目标音色」；文档不得再出现“提高 protect 减少电音”的错误方向。
- **混音阶段**：高级 EQ + 「清晰去闷」预设（§9.3）+ 透亮度/干湿度；文档给出“假感”逐项排查表（电音→去电音/自然预设/参数；闷→清晰人声/EQ 高音+透亮度/减中低；干瘪→少量干湿 8–15%；过亮/刺→降高音/透亮度；机械→模型素材/训练数据/换保存点；假空间→干湿；音准/咬字→模型与训练）。
- 限制：训练数据与模型仍是第一因素；后处理只改善听感，不改变音色身份/不修复劣质素材/不是 AI 音质修复或修音；未做盲测的部分如实声明。

### 9.5 发布纪律
- **未经用户明确要求，不执行**：`git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。本轮只在本地实现、构建、测试、安装验证；GitHub main/Release 保持 v0.2.2（`dbc3c0d`）不变。版本号本地标为 `0.2.3`（未发布候选）。

---

## 10. Issue #1 修复（v0.2.3；本地候选，**未发布**）——RVC 预训练资源缺失 / 安装脚本

> 现象（GitHub issue #1，v0.2.1 macOS）：点「安装/修复运行环境」后引擎 3/3 就绪，但一直提示「RVC 预训练资源：缺少 contentvec / rmvpe / fcpe / f0G40k / f0D40k」。根因：① Electron 的 `run_setup` 只调用安装脚本装 Python/UVR/Applio/FFmpeg，**不下载**约 1.5 GB 模型资源；② RVC 预训练大文件走 HuggingFace Xet（`hf-mirror` 302 → `cas-bridge.xethub.hf.co`），国内网络易失败；③ 失败后仅底部「缺失依赖」区可重试，提示框无直接入口；④ 可选 `swift.onnx` 混在必需下载中，失败会拖垮整批（本应用实际未使用 swift）。

### 10.1 安装即含模型（Electron + 脚本）
- `electron/main.js` 的 `run_setup`：macOS 追加 `--with-models`，Windows 追加 `-WithModels`（QA 模式仍可追加 `--setup-args`；普通运行固定包含）。手动命令（`setupManualCommand`）同步带 `--with-models` / `-WithModels`。
- `scripts/setup_macos.sh` / `scripts/setup_windows.ps1`：`--with-models` 下**模型下载失败不再让整个安装失败**：打印清晰警告/重试指引并继续，`MODELS_STATE="未全部完成（可在应用「设置 → 缺失依赖」一键重试）"`；运行环境安装仍成功（退出码 0）。下载成功则 `MODELS_STATE="下载完成（缺失项已安装）"`。
- 文案：设置页/首启说明写明「安装/修复运行环境」会安装 Python/UVR/Applio/FFmpeg **并自动下载缺失模型（约 1.5 GB，RVC 预训练约 780 MB）**；安装完成 toast 若仍有缺失依赖→警告提示「仍有 N 项模型未下载，请点一键下载重试」，否则成功提示；`RuntimeSetupCard` 就绪文案更新。

### 10.2 提示框直接可下载（前端）
- 设置页「检测到 N 项需要处理」提示框内新增主按钮「**一键下载缺失依赖（约 X MB）**」（直接调用现有 `download_deps`，下载中显示 spinner/禁用；与下方「缺失依赖」同源）；`SystemBanner` 的 RVC 预训练资源详情补「可在设置页一键下载」提示；`engineIssues` 文案保持简短。
- 设置页「缺失依赖」区保留；两处按钮状态一致；下载完成后自动刷新并更新提示框/徽标。

### 10.3 下载鲁棒性 + 国内镜像（后端）
- `backend/downloads.py`：
  - `_download_to` 支持**重试（默认 3 次，指数退避）与断点续传**（`.part` + `Range`；服务端忽略 Range 时重下；Content-Length 校验；失败保留 `.part` 供下次续传）；HTTP 错误/超时/大小不符均重试；日志记录重试与进度。
  - `download_missing`：每个依赖尝试所有 URL；**可选资源（`rvc.swift`）不参与必需下载**（`deps()` 跳过 `optional`；`RVC_PRETRAINED` 状态保留但不在缺失下载清单/失败清单中）；任一必需项失败时仍继续其余项，最后汇总失败项与重试提示；成功后清缓存并重新检测。
  - 下载顺序：hf-mirror → 国内镜像（若配置）→ huggingface；每个 URL 内部重试；`.part` 跨次复用。
- `backend/rvc.py`：
  - RVC 预训练资源**国内 ModelScope 镜像回退**（已验证）：
    - contentvec `pytorch_model.bin`：`baicai1145/usvc-pretrained/resolve/master/contentvec/pytorch_model.bin`（189MB；与官方 378MB 文件在 `HubertModel` 上输出逐值一致、config 同 hash，日志注明用国内镜像）；
    - contentvec `config.json`：同仓库（同 SHA）；
    - rmvpe：`rookie6667/RVC-BaseModels/resolve/master/rmvpe/rmvpe.pt`（SHA `6d62215f…` 与官方逐位一致）；
    - f0G40k：`rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0G40k.pth`（SHA `3b2c4403…` 逐位一致）；
    - f0D40k：`rookie6667/RVC-BaseModels/resolve/master/pretrained_v2/f0D40k.pth`（SHA `6b6ab091…` 逐位一致）；
    - fcpe：`licyks/rvc-model/resolve/master/fcpe/fcpe_c_v001.pt`（torchfcpe 兼容模型，可被 `spawn_infer_model_from_pt` 加载并推理；非 Applio 同名文件逐位一致，仅作最后回退，日志注明）；
    - `swift.onnx` 标记 optional（不参与必需下载）。
  - URL 顺序：hf-mirror → HF → ModelScope（或 hf-mirror → ModelScope → HF；确保国内可回退且官方源优先；最终以实现与测试为准，需在日志注明来源）。若首选失败则无需等太久：每 URL 最多 2 次尝试 + 合理超时。
  - `deps()` 返回 `urls` 含全部回退镜像；`size_mb` 保持估算（说明可能因镜像而略异）。
- 不引入新第三方依赖（仅 stdlib + numpy 已有）。

### 10.4 测试与验收
- 后端单测：本地 HTTP 测试 `_download_to` 重试/续传/校验/`.part` 清理；`deps()` 含镜像顺序、swift 不进入下载；模拟 hf-mirror 失败→镜像成功（用本地 HTTP 替身或 URL 注入）；contentvec/rmvpe/f0 镜像 hash 断言（已有实测记录）；不破坏既有 `download_models.py --list`/`test_scripts`/`test_state`。
- 静态/脚本：`test_packaging`/`test_scripts` 断言 electron main 含 `--with-models`/`-WithModels`、setup 脚本模型失败非致命、`--help` 说明；`test_state` 保持；setup 脚本 shellcheck 语法。
- Electron/UI：设置页提示框「一键下载缺失依赖」按钮存在、点击触发下载（mock/真实）、下载中禁用；`runSetup` 完成且仍有 deps → warning toast；设置页说明/首启文案；`setupManualCommand` 含 `--with-models`；无缺失时按钮不显示/禁用；布局 1440/1280 不溢出。
- 真实链路：至少验证（1）`scripts/download_models.py --list` 当前 0 缺失；（2）受控缺 1 项小文件（如 contentvec config）→ 设置页/CLI 下载恢复；（3）镜像 URL 可达/哈希（rmvpe/f0/contentvec 已实测记录）。（4）本地重建包/首启/打包测试。
- 文档：README/QUICKSTART/INSTALL/RELEASE_NOTES_v0.2.3/FAQ 说明「安装运行环境含模型」「若失败如何重试/国内镜像」「issue #1 修复」；REVIEW 记录。
- **发布纪律**：本轮仍不 push/tag/Release；GitHub 仅回复 issue（说明原因/临时解法/修复在下一版）；是否发布待用户明确指示。

---

## 11. v0.2.4 本地候选（**未发布**）——专辑封面 + 项目页/混音台按钮布局

> 用户反馈：① Release 出现陌生贡献者「1280」（已修：GitHub Release 的 Contributors 取自说明里的 `@mention`，`UI@1280×800` 等被当作 GitHub 用户 1280；已改写发布说明并 `gh release edit`，v0.2.3/v0.2.2 页面已无 Contributors/1280；文档见 `docs/RELEASE_NOTES_v0.2.2/0.2.3.md`）；② 添加歌曲专辑封面：默认从歌曲文件内嵌封面取，取不到就不展示；取到的在整个项目流程上部分显示；③ 优化项目页按钮布局（删除按钮与其它按钮/徽标重合）；④ 混音台音轨左侧按钮太紧凑。本轮只做本地实现/构建/验证，**不 push/tag/Release**（等待用户明确发布要求）。

### 11.1 专辑封面
- **提取（默认内嵌；导入时执行，失败/没有不报错、不阻塞导入）**：MP3 ID3v2 `APIC`/`PIC`（front cover type 3 优先）、FLAC `PICTURE`（type 3 优先）、M4A/MP4 `covr`；NCM 解密后的文件内嵌封面（ncmdump 已嵌入）；可选 ffmpeg 回退（仅当系统 ffmpeg 可用且纯解析未取到时）；上限约 8 MB，magic 校验（JPEG/PNG/WebP），不支持/损坏 → 忽略。Ogg/WAV 等无内嵌封面 → 不展示。
- **存储**：`workspace/projects/<pid>/cover.<jpg|png|webp>`；成功时 `project.source.cover = "cover.jpg"`（相对项目目录，仅成功存在）；不入 `original/`/`stems/`；删除项目随目录清理；失败不留半成品。
- **API**：`bridge.project_cover(project_id)` → `{data_url, mime, size}`；无封面返回 `{data_url: null, mime: ""}`；校验项目存在与封面在项目目录内、mime 合法；按需加载（不把 base64 塞进 `get_state`/`get_project`）；`bridge.ts`/mock 同步；错误可忽略（不弹错）。
- **UI**：项目流程页 `ProjectDetailPage` 头部（分离/音色/混音三阶段共用，即“整个项目流程上部分”）：有封面 → 头部左上显示圆角专辑封面（约 84×84，`object-fit: cover`，替换原渐变音乐图标占位；`data-testid="project-cover"`、`alt="专辑封面"`；保留格式小标）；**无封面 → 不渲染任何封面占位/元素**（头部自适应，`pd-info` 从左开始）；加载失败 → 隐藏；封面不影响头部按钮/进度条，1440/1280 不重叠/不溢出；`mock` 提供带封面示例（如 `?cover=1`）。项目列表卡片本轮不强制显示封面（保持原样，仅修重叠）。
- **测试**：生成带封面 mp3/flac/m4a 夹具（ffmpeg 嵌入或构造）→ 导入 → `source.cover`、`project_cover` data URL 可解码且尺寸/mime 正确、头部显示；无封面文件 → 无 `source.cover`、无 `project-cover`、导入成功；损坏/伪造/过大/路径越界安全；旧项目（无 cover）不显示；三阶段切换封面保持；1440/1280 无重叠/无横滚。

### 11.2 项目页按钮布局
- **ProjectCard**：移除封面右上角浮动删除图标（与 `MP3` 等格式徽标重叠）；删除只在底部操作行保留（`打开项目` / `删除` / `下一步`）；格式徽标与封面图标左右分布不重叠；按钮/文字间距 ≥6px；compact 卡（首页最近项目）无操作行/无浮动删除；1440/1280 不重叠不溢出。
- **ProjectDetailPage 头部 `pd-actions`**：按钮分组/间距清晰（gap ≥8px），删除与其它按钮用分隔（如左侧分隔线/额外间距）区分，`flex-wrap` 允许窄宽换行；长项目名、1280/1440 下按钮之间/与标题/进度条不重叠；保留 `在文件夹中显示 / 去混音台 / 导出 / 删除` 与现有 testid/title/aria。

### 11.3 混音台音轨左侧按钮（去紧凑）
- 左列宽保持 `clamp(232px,21%,268px)`（1280=232 / 1440=243；波形 746/895 不变），由 3 行改 **4 行**：
  1. head：色点 + 音色名 + M/S/试听/删除（不变）；
  2. meta：子标题 + kind/状态徽标（不变）；
  3. 音量行：`响度` + range（占满剩余宽度）+ dB 值（**不再放按钮**）；
  4. **操作行**：`特效`（icon+文字+caret）、`EQ`、`重置` 三按钮，高约 26px、字号 11px、内边距 8–10px、间距 6–8px；`重置` 可右对齐；不换行/不溢出/不裁切；默认态与激活态（open/圆点）保留。
- 行高由约 88px → 约 **118–124px**（含 4 行 + 间距 + padding）；Master 行对齐同一高度：第 1–3 行同结构，第 4 行显示导出摘要（`导出格式 WAV · 参与导出 N/M 条 · 保存至 …`），右侧只保留说明提示（不重复第一行）；轨道行与 Master 行等高（差 ≤2px）；展开特效后行高约 +100px（`fx-panel` 不变）；EQ 浮层仍 880×389 不改行高；5 轨纵向滚动、无横滚。
- 保留/更新 testid：`mixer-volume`/`mixer-volume-value`、`mixer-fx-toggle`、`mixer-eq-toggle`、`channel-reset`、`master-row`/`master-volume`、`channel` 等；`特效`/`EQ`/`重置` 三个按钮 rect 互不重叠、与左列边界间距 ≥4px；文字不截断（允许 `title` 兜底但视觉不应挤压）。
- 测试/截图/文档更新：QA 更新行高/按钮 rect/间距断言；重拍 06/10/14/22/28/27/02 等；UI_NOTES/PRODUCT/QUICKSTART/ACCEPTANCE/QA_REPORT/REVIEW 同步。

### 11.4 版本与纪律
- 版本 bump **0.2.4**（package/web/config/lock）；**本地候选，未发布**；不 push/tag/Release/gh 写；本地 commit 由 lead 统一；本地 `dist:mac` + 安装 `/Applications` 验证；文档写明当前已发布仍为 v0.2.3（README 下载/校验不变），v0.2.4 为本地候选。

---

## 12. v0.2.5 本地候选（**未发布**）——混音台左列再收窄 + 音量滑块对称 ±24 dB（0 dB 居中）

> 用户反馈：① 混音页面左侧再窄一点；② 调整分贝的滑块现在增大不了很多声音，要一半一半默认在中间，0 dB。本轮只做本地实现/构建/验证，**不 push/tag/Release**（等待用户明确发布要求；当前已发布仍 v0.2.3；v0.2.4 本地候选作废/历史）。

### 12.1 混音台左列再收窄
- `.tr-main` 第一列：`clamp(232px, 21%, 268px)` → **`clamp(192px, 17%, 212px)`**（1280≈192 / 1440≈197）；`≤1120px` 媒体查询 `clamp(184px, 22%, 204px)`；`≤900` 仍单列。gap 保持 10（≤1120 为 8）。
- 右列波形随之变长：约 **786px@1280 / 941px@1440**（原 746/895；实测为准，误差 ±4px）；行宽/行高（122）/4 行结构不变；Master 同宽。
- 左列 4 行内容在 192px 内不溢出、不换行、不裁关键值：head（色点+名省略+title + M/S/试听 22px + 删除 20px）、meta（子标题省略 + kind/状态徽标）、音量行（`响度` + range flex + dB 值）、操作行（`特效` + `EQ` + `重置`，高 26、gap 7、重置靠右）。按钮 rect 互不重叠、距列边 ≥4px。
- 5 轨纵向滚动、无横滚；1440/1280 无溢出；`data-testid`/aria/交互/EQ 面板/FX 展开不变。

### 12.2 音量滑块：对称 -24…+24 dB，0 dB 居中（默认）
- **每轨「响度」与 Master「主音量」滑块统一**：`min=-24, max=24, step=0.5`，**默认值 0 dB**，滑块位于正中（一半负、一半正）；`data-testid=mixer-volume`/`master-volume` 的 min/max/step/value 同步；`mixer-engine` `GAIN_MIN=-24, GAIN_MAX=24`（`setGainDb`/`setMasterGainDb` clamp）；`gainFill`/电平表映射同步（(db+24)/48）；后端 `GAIN_LIMIT_DB=(-80,24)` 已接受 +24（无需改；验证 payload/log/导出/削波）。
- **视觉**：对称「中点填充」——从 0 dB 中心到当前滑块位置高亮（正向向右、负向向左），其余轨道灰；滑块轨道 50% 处显示 **0 dB 中心刻度**（细线，thumb 居中时被覆盖，移动后可见）；dB 值显示 `0.0 dB` / `+24.0 dB` / `-24.0 dB`；`title`/aria 说明 `-24…+24 dB（0 dB 居中）`；大幅提升可能削波（保留后端硬限幅±1 + 警告；文档提示）。
- 移除界面/文档/测试里的旧 `-60…+6 dB` 范围文案（历史文档可保留历史注记）；默认 0 dB 导出仍逐位一致；+24 dB 导出增益 10^(24/20)≈15.85×（相对 0 dB）；-24 dB≈0.063×。
- 测试：滑块 min/max/step/default/中心位置（thumb 位于轨道 50%±2px）；±24、±12、0 设置后 dB 显示/导出 payload `gain_db`/`master_gain_db`/日志/增益倍数（或导出能量）正确；后端 clamp 允许 +24、拒绝/夹取越界（-80 下界既有）；默认零逐位；中心刻度/填充方向截图；左列宽度/波形宽度/按钮 rect 新断言；更新旧 -60/+6 断言；回归（EQ/透亮/干湿/拖动/重置/底栏/进度/封面/项目页按钮）。
- 版本 bump **0.2.5**（本地候选；当前已发布仍 v0.2.3）；本地构建/安装/文档/QA/REVIEW；**不 push/tag/Release/gh**。

---

## 13. v0.2.6（用户授权：改完测完后发布）——应用界面英文选项（i18n）

> 用户反馈：README 已双语后，要求「应用页面也要提供英文选项，改完测完后发布 0.2.6」。**本轮已获发布授权**（改完、测完、通过 QA/REVIEW 后 push/tag/CI/Release v0.2.6；开发期间不提前 push/发布）。详细开发约定见 `docs/I18N.md`。

### 13.1 语言选项与持久化
- 设置页新增「界面语言 / Language」卡片（`LanguageSwitch.vue`）：`data-testid="settings-language-card"` / `data-testid="settings-language"`；选项 **简体中文**（默认）/ **English**；中文源串 `简体中文`/`English` 永不翻译。
- 切换：`save_settings({language:'en'|'zh'})` → 写 `settings.language` 到 `workspace/settings.json` → localStorage 缓存 `mc.uiLang` → 刷新 renderer（模块级 `t()` 按新语言重建）；重启后保持；`<html lang>` 同步 `zh-CN`/`en`；页面标题/路由标题随语言。
- 默认 **zh**（不破坏现有中文体验与既有中文 E2E）；旧 `settings.json`（无 language）按 zh；`get_state().settings.language` 返回；`settings` 其他字段（路径）保存/读取不受影响；mock bridge 由 localStorage 维持切换（刷新后保持）。
- 启动协调：`refreshState` 后用 `syncLanguageFromSettings` 对齐后端与本地缓存；不一致时一次性 reload（防循环）。

### 13.2 英文覆盖
- **范围**：全部应用页面与组件（首页/项目列表/新建/项目详情三阶段/工具四页/设置/任务中心/确认框/toast/空态/错误/模型库/导入模型弹窗/顶栏/侧栏/分页签/底栏/进度/封面等）的可见文本、属性（title/aria-label/placeholder/alt）、props、校验/禁用原因、toast/confirm、前端生成的错误与提示；**后端可见消息**（job stage/message/error、引擎/依赖状态、setup 输出/warning、常见校验错误）经 `tm()` 精确表+正则翻译；未知消息原样回退。
- **不译**：品牌/产品名、技术名/格式（WAV/MP3/FLAC/NCM/EQ/FX/UVR/RVC/rmvpe/fcpe/de_muffle…）、`data-testid`/CSS/URL/路径/命令、用户数据（项目名/文件名/模型名/路径）、原始长日志（`job.log` 行；可在英文界面保留中文，文档如实注明）、语言原生名（简体中文/English）、**macOS 原生应用菜单保持中文（本次范围=应用页面）；系统对话框/文件选择器按系统语言**。
- **术语表**见 `docs/I18N.md`；词典分区：`common/projects/voice/mixer/tools/backend`；英文文案在 1280/1440 不溢出/不重叠/不破版（左列 192/197 行高 122、按钮、头部、卡片、设置页、工具页/弹窗）；中文默认布局/行为/测试全部不回归。

### 13.3 测试/文档/发布
- 静态覆盖：`scripts/check_i18n.py`（未包裹中文清零/合理说明）；英文 E2E：真实 Electron 切 EN→刷新→重启保持→遍历页面/弹窗/toast/空态，可见文本与属性无中文残留（允许用户数据/品牌/技术名/`简体中文`）；关键 EN 交互（导入/分离/转换/混音 ±24/导出/切回 zh）；中文回归（flow/layout/interact/v024/v025/desktop/packaged/test_packaging + 后端）；1440+1280 英文布局；截图新增 36–41（设置语言卡片/English 设置页/Home EN/项目 EN/混音 EN/工具 EN；最终编号以 QA/PM 为准）+ 重拍设置页等；QA §0.3h、REVIEW 第十二部分（发布附录）、README 中英 v0.2.6 + 更新日志（`RELEASE_NOTES_v0.2.6.md`）+ QS/PRODUCT/ACCEPTANCE；版本 bump **0.2.6**；CI/Release 6 附件/冒烟/issue #1 保持 open（`Refs #1`）；Release body 用更新日志（无数字 @mention/无 Fixes/Closes）。
