# MusicCover Studio · Electron 架构与开发说明（v0.2）

> 面向开发者、QA 与打包维护者。用户安装步骤见 [INSTALL.md](INSTALL.md)；产品与验收见 [PRODUCT.md](PRODUCT.md)、[ACCEPTANCE.md](ACCEPTANCE.md)。
> 契约基线：[CONTRACT_V2.md](CONTRACT_V2.md)（增量）+ [CONTRACT.md](CONTRACT.md)（后端任务/数据模型）。

---

## 1. 架构总览

```
┌──────────────────────────── Electron 主进程（electron/main.js）────────────────────────────┐
│  BrowserWindow（web/dist/index.html, file://）                                              │
│    ├─ preload（electron/preload.js, sandbox + contextIsolation）                            │
│    │    └─ contextBridge → window.musicCover（冻结；28 个方法）                              │
│    │         ├─ 后端方法：ipcRenderer.invoke('mc:rpc', method, args)                        │
│    │         └─ 原生方法：ipcRenderer.invoke('mc:native', method, args)                     │
│    ├─ IPC 校验：sender / mainFrame / file:// 本应用 URL / 方法白名单 / 参数数组               │
│    ├─ 原生实现：pick_files/pick_folder/reveal/open_workspace/窗口控制/runtime_info/          │
│    │            run_setup/setup_status（+ QA: mc:qa-shot / mc:qa-resize）                    │
│    ├─ 安全：setWindowOpenHandler / will-navigate / will-redirect / will-attach-webview /     │
│    │         permission handler 全拒绝 / 生产关 devtools / 最小菜单 / CSP 由前端 index.html    │
│    ├─ 单实例：app.requestSingleInstanceLock()（按 userData 生效；第二实例聚焦并退出）          │
│    └─ 子进程：Python RPC（stdio 逐行 JSON）+ 安装脚本（run_setup）                             │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
                    │ stdin/stdout: {"id":1,"method":"get_state","args":[]} ⇄ {"id":1,"ok":true,"result":...}
                    ▼
        <python> -u <app_dir>/backend/rpc_server.py   （cwd = app_dir；stderr → userData/logs/python.log）
                    │ 复用 backend/bridge.py（Api）+ backend/{separation,rvc,mixer,training,diarization,...}
                    ├─ UVR：<engines_dir>/uvr-venv/bin/audio-separator（子进程）
                    ├─ RVC：<engines_dir>/Applio/core.py（子进程）
                    └─ 用户数据：<data_dir>/workspace/{projects,models,uploads,exports,tools,datasets,logs}
```

要点：

- **没有自建 HTTP 服务、不需要浏览器、不监听本地端口**（v0.1 pywebview 的 `127.0.0.1:42001` 内部服务已随 pywebview 移除；Electron 用 `file://` 加载 `web/dist`，通过 IPC 通信）。
- 前端生产构建 `web/dist` 不包含 mock；`web/dist-mock` 仅用于浏览器 mock 演示。
- `backend/bridge.py` 保留，`rpc_server.py` 直接复用 `Api`；`backend/main.py`（pywebview 入口）已废弃/删除。
- 关闭窗口 = 退出应用（macOS 同样），**会终止运行中的任务与子进程**；需要保留结果请等任务完成。

---

## 2. 目录与关键文件

| 路径 | 作用 |
|---|---|
| `electron/main.js` | 主进程：参数解析、窗口、Python 探测与 RPC、原生 IPC、安装管理、单实例、退出清理、QA 钩子 |
| `electron/preload.js` | 仅 `contextBridge` 暴露冻结的 `window.musicCover`（+ QA 模式下的 `window.__musicCoverQA`） |
| `scripts/launch_electron.mjs` | `npm run electron:dev` 入口：找到 Electron 二进制并**清除 `ELECTRON_RUN_AS_NODE`** 后启动 |
| `scripts/run_electron_builder.mjs` | `dist:*` 的 electron-builder 包装器：在 Electron-as-Node 环境下自动改用真实 Node/bun（见 §10.2） |
| `scripts/build_icons.mjs` | 由 `build/icon.svg`、`build/brand-icon.svg` 生成 `build/icon.png|icns|ico` 与 `web/public/brand-icon.svg` |
| `scripts/setup_macos.sh` / `setup_windows.ps1` | 安装运行环境（支持 `--engines-dir`/`-EnginesDir`、`--yes`/`-Yes`，非交互，Electron `run_setup` 调用） |
| `scripts/start_macos.command` / `start_windows.bat` | 源码/仓库启动脚本（Electron；缺 dist 时尝试 bun 构建，否则给指引） |
| `scripts/dev_run_macos.sh` | 开发机并排布局启动（`../envs/uvr/bin/python` 作为后端 Python） |
| `build/icon.svg` / `build/brand-icon.svg` | 图标矢量源（提交）；生成物 `icon.png`（1024）、`icon.icns`、`icon.ico` |
| `web/dist/` | 前端生产构建（提交；Electron 加载 `index.html`） |
| `backend/rpc_server.py` | stdio JSON-RPC 入口（`ALLOWED_METHODS` 与 Electron 白名单一致） |
| `package.json` / `package-lock.json` | 根依赖（electron 45.8.2 / electron-builder 26.18.0 / sharp 0.35.6）与 electron-builder 配置 |
| `.github/workflows/build.yml` | CI：macOS（arm64+x64）+ Windows（x64）打包并上传 artifacts |
| `release/` | electron-builder 输出（gitignore：dmg/zip/exe/解包目录） |

---

## 3. 启动时序与进程管理

### 3.1 启动流程（`electron/main.js`）

1. 解析 CLI（`process.argv`；见 §6），确定 `APP_DIR`、`USER_DATA_DIR`、`DATA_DIR`、`ENGINES_DIR`、`RPC_SCRIPT`、`SETUP_SCRIPT`。
2. `app.setName('MusicCover Studio')`；`app.setPath('userData', USER_DATA_DIR)`（并同步 `sessionData`）。
3. 单实例：`--print-runtime`/`--app-version` 只读模式不取锁；其它模式（`--allow-multiple-instances` 除外）调用 `app.requestSingleInstanceLock()`；拿不到锁 → `app.quit()`，由首个实例的 `second-instance` 事件恢复/聚焦已有窗口。
4. `app.whenReady()` 后：创建日志目录、注册安全策略/IPC/菜单；处理 `--print-runtime`/`--app-version`（打印后退出）；校验 `web/dist/index.html`（缺失 exit 3）；`createWindow()`。
5. 窗口 `show:false` + `ready-to-show` 后显示（`--headless` 时不显示、macOS 隐藏 Dock）；背景色 `#1C1C1E`；加载 `web/dist/index.html`；`dom-ready`/`did-finish-load`/`did-navigate` 时强制缩放回 100%（见 §6.6）。
6. 首次调用后端方法时才**惰性**启动 Python RPC（`startRpc()`）；`runtime_info()` 仅探测不启动。
7. 退出：`before-quit` 拦截一次 → 终止安装脚本 → 终止 Python 子进程树 → `app.exit(code)`；`window-all-closed` 触发 `app.quit()`（macOS 同样退出）。

### 3.2 Python 探测（CONTRACT_V2 §4）

优先级（默认值，可用 CLI/环境变量覆盖）：

1. `--python` / `MUSIC_COVER_PYTHON`：**显式指定，只使用它**；不存在/不可执行 → `python_found:false`（不回退自动探测；便于 QA 用坏路径模拟缺失）。
2. `<engines_dir>/app-venv/{bin/python|Scripts/python.exe}`
3. `<engines_dir>/uvr-venv/...`
4. `<app_dir>/engines/app-venv/...`、`<app_dir>/engines/uvr-venv/...`
5. 开发机 fallback：`<app_dir>/../envs/uvr/{bin/python|Scripts/python.exe}`（仅 dev，packaged 不探测）

- 自动候选需通过 `python -c "import ncmdump"`（10s 超时，`cwd=app_dir`）；v0.2 不再需要 pywebview。
- 探测结果缓存 1.5s；`run_setup` 完成/失败时清缓存；`--no-python` 强制视为无 Python。
- `runtime_info()` 返回：`{python_found, python, app_dir, data_dir, engines_dir, setup_script, platform}`（每次实时探测）。
- **Python 缺失时应用照常打开**；首个后端调用 reject `Error("未找到 Python 运行环境：…")`；设置页/引导可调用 `run_setup`。

### 3.3 数据/引擎路径（dev vs packaged）

| 项 | dev（`!app.isPackaged`） | packaged |
|---|---|---|
| `userData` | `~/Library/Application Support/MusicCover Studio`（mac；可用 `--user-data-dir` 改） | 同左（`appData/MusicCover Studio`；Win `%APPDATA%\MusicCover Studio`） |
| `data_dir` | `<repo>/workspace` | `<userData>/workspace` |
| `engines_dir` | `<repo>/engines` | `<userData>/engines` |
| `app_dir` | 仓库根（`app.getAppPath()`） | `.../Resources/app`（`asar:false`） |
| `setup_script` | `<app_dir>/scripts/setup_macos.sh` | 同左（打进 app；`setup_windows.ps1` on win） |
| 日志 | `<userData>/logs/{electron,setup,python}.log` | 同左 |

- CLI 覆盖（优先级高于环境变量与默认）：`--data-dir`、`--engines-dir`、`--user-data-dir`、`--python`、`--rpc-script`；环境变量：`MUSIC_COVER_DATA`、`MUSIC_COVER_ENGINES_DIR`、`MUSIC_COVER_USER_DATA`、`MUSIC_COVER_PYTHON`、`MUSIC_COVER_RPC_SCRIPT`、`MUSIC_COVER_NO_PYTHON`、`MUSIC_COVER_RPC_TIMEOUT_MS`、`MUSIC_COVER_SETUP_ARGS`（仅 QA 模式）、`MUSIC_COVER_NODE`（builder 包装器）。
- 模型统一在 `<data_dir>/models/{uvr,rvc,diarization}`；RVC 预训练资源在 `<engines_dir>/Applio/rvc/models/`；`engines_dir` 只放 venv + Applio。
- 后端 env（由主进程注入）：`MUSIC_COVER_DATA`、`MUSIC_COVER_ENGINES_DIR`、`MUSIC_COVER_APP_DIR`、`MUSIC_COVER_SHELL=electron`、`PYTHONUNBUFFERED=1`、`PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`、`PYTORCH_ENABLE_MPS_FALLBACK=1`、`OMP_NUM_THREADS=1`、`KMP_DUPLICATE_LIB_OK=TRUE`；`NO_PROXY`/`no_proxy` 追加 `localhost,127.0.0.1,::1`；macOS 下 `PATH` 前补 `/opt/homebrew/bin:/usr/local/bin`（让后端/安装脚本在 Finder 启动时也能找到 ffmpeg/brew 工具）；继承代理环境变量供模型下载；移除 `ELECTRON_RUN_AS_NODE`。

### 3.4 RPC 协议与健壮性

- 请求：`{"id": <int>, "method": "<name>", "args": [...]}\n`；响应：`{"id": <int>, "ok": true, "result": ...}` / `{"id": <int>, "ok": false, "error": "中文错误"}`；一行一个 JSON，大字段（audio base64）允许。
- 主进程角色：逐行读取 stdout → JSON.parse（坏行记 `python.log` 后忽略）；按 id 匹配 pending；`ok:false` → reject `Error(error)`；主进程对 pending 请求有超时（默认 180s，`MUSIC_COVER_RPC_TIMEOUT_MS` 可调）。
- 并发：主进程可同时发多个请求；`rpc_server.py` 用线程池并发处理；慢 `get_state` 不阻塞 job 轮询。
- 错误：`mc:rpc`/`mc:native` 统一返回 `{ok, result|error}` 信封，preload 解包为 `result` 或**干净的 `Error(message)`**（无 Electron "Error invoking remote method" 前缀）。
- 子进程退出/启动失败：reject 全部 pending（附 stderr 尾部 ≤700 字符）；下次请求自动重新 `startRpc()`（惰性重启）；RPC 超时只 reject 该请求并清理 pending。
- stderr → `userData/logs/python.log`（>5MB 启动时截断）；stdout 仅协议行（`rpc_server.py` 在 fd 层把 stdout dup 到 stderr，协议走独立 fd）。
- 关闭：`stdin.end()` + 向进程组发 `SIGTERM`（POSIX `spawn(... detached:true)` → `kill(-pid)`；Windows `taskkill /PID <pid> /T /F`）；**宽限 3000ms** 后 `SIGKILL`（给 `rpc_server.kill_descendants` 的 1.5s 清理留足时间）；guard 兜底 4.2s；`before-quit` 先终止安装脚本（宽限 2s）再终止 RPC。
- 孤儿风险：运行中 `separate`/`train` 会派生 UVR/Applio 子进程；正常退出由 Python 的 `SIGTERM` 处理器 + 进程组 kill 双保险清理。强制杀/崩溃时可能残留（受限于 OS/第三方进程行为；见 §11）。

### 3.5 单实例

- 锁：`app.requestSingleInstanceLock()`（基于 `userData` 路径）。第二实例静默退出（exit 0），首实例 `second-instance` → `restore/show/focus`。
- 并行/自动化：每用例使用独立 `--user-data-dir`（不同锁域），或加 `--allow-multiple-instances`。**同一 userData 且共享 workspace 并行会产生数据竞争**，不要这样用。
- 只读模式（`--print-runtime`/`--app-version`）不取锁，可在已有实例运行时执行。
- 注意：`--test-js`/`--headless` **不自动绕锁**；若前一个实例未退出，第二个测试实例会静默 exit 0（无 `TEST_JS_RESULT`）。

---

## 4. 桥接 API：`window.musicCover`

preload 通过 `contextBridge` 暴露**只读、冻结**对象（`Object.freeze` 逐层；不暴露 `ipcRenderer`/`require`/`process`/`shell`）：

```ts
window.musicCover = {
  isElectron: true,
  platform: "darwin" | "win32" | "linux",
  versions: { electron, chrome, node, app },
  api: { /* 17 后端 + 11 原生 = 28 个方法，全部返回 Promise */ },
}
```

- 版本/平台来自主进程 `mc:bootstrap` 同步 IPC（preload 阶段不依赖 `getURL()`）。
- 参数：尾部 `undefined` 自动裁剪（可选参数可省略）；参数须可 JSON 序列化；后端方法参数必须为数组。
- 失败统一 `reject(new Error(message))`；`message` 为后端/Python 的中文错误或主进程错误。

### 4.1 Python 后端方法（17；与 `rpc_server.ALLOWED_METHODS` 一致）

`ping`、`get_state`、`submit(task, params)`、`job(id)`、`jobs(limit?)`、`audio(project_id, stem_id)`、`checkpoint_audio(model_id, checkpoint_id)`、`save_upload(filename, b64)`、`delete_project(id)`、`delete_stem(project_id, stem_id)`、`set_active_project(id)`、`set_active_checkpoint(model_id, checkpoint_id)`、`delete_model(model_id)`、`save_settings(patch)`、`audio_file(path)`、`get_project(project_id)`、`cleanup_tool_projects()`。

> 任务型能力（`import`、`separate`、`convert`、`convert_file`、`train`、`preview_checkpoints`、`export_mix`、`import_model`、`download_deps`）一律通过 `submit(task, params)` 提交，**不是桥接方法**。

### 4.2 原生方法（11；主进程实现）

| 方法 | 行为 / 返回 | 校验与说明 |
|---|---|---|
| `pick_files(kind?)` | 打开原生多选对话框；**选中文件复制到 `<data_dir>/uploads/picked_<ts>_<rand>/<原名>`**（重名自动 `-1` 后缀）并返回这些 workspace 内路径；取消返回 `[]` | `kind`: `"audio"`（默认：mp3/wav/flac/m4a/aac/ogg/opus/wma/ncm/mp4/mkv/mov/webm）、`"model"`（pth/index + 音频参考）、`"any"`（所有文件）；未知 kind → reject；复制中途失败会清理本次 staging 目录；单个文件不存在/不可读 → reject |
| `pick_folder()` | 原生目录选择；返回本机路径或 `null` | 返回的宿主路径不保证在 workspace 内（备用；受限后端接口不接受） |
| `reveal(path)` | `shell.showItemInFolder`；返回 boolean | 仅允许位于 `data_dir` 或 `engines_dir` 内且**已存在**的路径；否则 `false`（不抛错） |
| `open_workspace()` | 在 Finder/资源管理器打开 `data_dir`；返回 boolean | 自动创建目录；`shell.openPath` 成功为 `true` |
| `window_minimize()` | 最小化；返回 `true` | 无参数 |
| `window_toggle_maximize()` | 切换最大化；返回**切换后的** `win.isMaximized()` boolean | 前端可直接用返回值更新图标 |
| `window_is_maximized()` | 返回当前是否最大化 | 初始状态查询 |
| `window_close()` | 关闭窗口（先回包再关窗）；返回 `true` | 关窗=退出应用并清理子进程 |
| `runtime_info()` | `{python_found, python, app_dir, data_dir, engines_dir, setup_script, platform}` | 每次实时探测（1.5s 缓存） |
| `run_setup()` | 启动运行环境安装；`{started: true}` 或 `{started:false, message}` | 防重入；找不到脚本返回 `{started:false,message}`；先停旧 RPC；非交互（stdin ignore）；Windows `powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File setup_windows.ps1 -EnginesDir <dir> -Yes`；mac/linux `bash setup_macos.sh --engines-dir <dir> --yes` |
| `setup_status()` | `{state: "idle"|"running"|"done"|"error", tail: string}` | tail 去 ANSI、UTF-8、≤16000 字符；日志文件 `<userData>/logs/setup.log`（每次 run_setup 截断重写）；退出码 0→done，非 0→error；结束后清 Python 缓存，下次 RPC 惰性重启 |

### 4.3 QA 专用全局（仅 `--test-js` / `--screenshot` / `--qa` 模式挂载）

```ts
window.__musicCoverQA = {
  shot(name: string) → Promise<string>,           // 写 PNG 到 --screenshot 目录（否则 userData/screenshots/），返回绝对路径
  resize(width, height) → Promise<{width, height, maximized}>,  // 最小 1120×720，小于则被钳制；同时复位缩放
  info() → Promise<{                             // 只读诊断（防模糊/布局断言）
    zoomFactor, window: {width,height,x,y}, content: {width,height},
    maximized, fullScreen, displayScaleFactor, zoomBlockedCount, lastZoomInput,
    dpr, inner: {width,height}, outer: {width,height}, visualScale
  }>,
  triggerZoom(action: 'in'|'out'|'reset') → Promise<{
    action, before: {zoomFactor, zoomBlockedCount},
    after: {zoomFactor, zoomBlockedCount, lastZoomInput, window: {width,height}}
  }>,  // 用 webContents.sendInputEvent 发真实 Cmd/Ctrl + '='/'-'/'0'，经 before-input-event 拦截；非法 action reject
}
```

生产（普通启动）不注入该对象。`mc:qa-shot`/`mc:qa-resize`/`mc:qa-info`/`mc:qa-zoom` 同样校验 QA 模式与调用来源。

---

## 5. 运行环境安装（run_setup）与模型

- `run_setup()` 执行 `scripts/setup_macos.sh --engines-dir <engines_dir> --yes`（Windows 对应 `setup_windows.ps1 -EnginesDir <dir> -Yes`），env 带 `MUSIC_COVER_ENGINES_DIR`、`MUSIC_COVER_DATA`、`MUSIC_COVER_NONINTERACTIVE=1`；`stdin` 为 `ignore`，脚本无 `read`/暂停。
- 安装内容：`<engines>/app-venv`（requirements.txt：ncmdump/sherpa-onnx/numpy/soundfile/requests/psutil；**无 pywebview**）、`<engines>/uvr-venv`（audio-separator[cpu] 0.49.1 + torch 2.15.0 锁定）、`<engines>/Applio` + `.venv`（Applio requirements-engine.txt；Windows 可选 CUDA/CPU）、`ffmpeg` 检测（不自动装；mac 会探测 `/opt/homebrew/bin`、`/usr/local/bin`）、写 `<data_dir>/settings.json`（保留有效旧值）。
- 状态机：`idle → running → done|error`；运行中再次调用返回 `{started:false, message:'运行环境安装已在进行中，请稍候。'}`；应用退出会终止安装子进程（`terminateSetup`，宽限 2s，POSIX 进程组 / Windows `taskkill /T /F`）。
- 完成后：`invalidatePython()` → 下次 `runtime_info()` / RPC 使用新环境；若安装前有旧 RPC 已被终止，下一次调用自动惰性重启。
- **模型不在 run_setup 里下载**：应用内「设置 → 一键下载缺失依赖」（`submit('download_deps')`）；`setup_*.sh --with-models` 仅手动/CLI 可用。模型清单/位置见 [INSTALL.md](INSTALL.md) §4。
- QA 快速测试：`UV_BIN=/path/to/uv MUSIC_COVER_SETUP_ARGS="--skip-app --skip-engines"`（见 §6.4）。

---

## 6. CLI 与 QA 自动化

### 6.1 启动方式

```bash
# 开发/源码（推荐；自动清除 ELECTRON_RUN_AS_NODE）
npm run electron:dev -- <flags>

# 或启动脚本（会检查 web/dist；缺 dist 时尝试 bun 构建）
bash scripts/start_macos.command <flags>

# 开发机并排布局（后端 Python 用 ../envs/uvr/bin/python）
bash scripts/dev_run_macos.sh <flags>

# 打包版二进制（Finder 双击等价；自动化时注意 unset ELECTRON_RUN_AS_NODE）
env -u ELECTRON_RUN_AS_NODE "release/mac-arm64/MusicCover Studio.app/Contents/MacOS/MusicCover Studio" <flags>
```

> ⚠️ **`ELECTRON_RUN_AS_NODE` 陷阱**：某些 IDE/DSH/Node 集成环境会设置 `ELECTRON_RUN_AS_NODE=1`（甚至其 `node` 包装器会重新注入）。此时直接执行 Electron 二进制或 `node_modules/.bin/electron` 会以 Node 模式运行（`electron --version` 输出 `v24.x` 而非 `v45.8.2`，`app` 未定义）。`npm run electron:dev`（`scripts/launch_electron.mjs`）与 `start_*.{command,bat}` 已处理；**自动化脚本直启 Electron 二进制/打包二进制时请 `env.pop('ELECTRON_RUN_AS_NODE', None)` 或 `env -u ELECTRON_RUN_AS_NODE`**。正式用户从 Finder/开始菜单启动不受影响。

### 6.2 完整 flag 表

| flag | 说明 |
|---|---|
| `--test-js <file|inline>` | 等 `did-finish-load` + `--test-wait` 后 `webContents.executeJavaScript(code)`（**支持 async/await/Promise**，会 await 结果）；输出 `TEST_JS_RESULT: <JSON>` 后退出（exit 0）；异常输出 `TEST_JS_ERROR: <msg>` 并 exit 1。`<arg>` 若为存在的文件则读文件内容，否则当作 JS 代码 |
| `--test-wait <秒>` | 页面加载后等待时间，默认 3（≥0） |
| `--test-timeout <秒>` | `--test-js` 兜底超时，默认 240；超时输出 `TEST_JS_ERROR: test-js 执行超时（N 秒）` 并 exit 1 |
| `--window-size <WxH>` | 初始窗口尺寸（如 `1280x800`）；小于最小尺寸会被钳制到 1120×720；非法值 exit 2（`TEST_JS_ERROR` 提示）。默认 1440×920。实测 `--window-size 1280x800` → `innerWidth/Height` 恰为 1280/800（`info().inner`） |
| `--headless` | 不显示窗口（macOS 同时 `app.dock.hide()`；不抢焦点/不弹 Dock）；页面正常渲染，`capturePage`、`__musicCoverQA.shot` 可用（实测）；`backgroundThrottling:false`、`paintWhenInitiallyHidden:true` |
| `--screenshot <dir>` | 在 `--test-js` 完成后（无 test-js 时等 `--test-wait` 后）自动 `capturePage()` 写 `<dir>/window.png` 并打印 `TEST_SCREENSHOT: <abs path>`；失败打印 `TEST_SCREENSHOT_ERROR: ...` |
| `--qa` | 启用 QA 模式（注入 `__musicCoverQA`；`--test-js`/`--screenshot` 也会启用） |
| `--data-dir <dir>` | 覆盖 `MUSIC_COVER_DATA`（workspace 根） |
| `--engines-dir <dir>` | 覆盖 `MUSIC_COVER_ENGINES_DIR`（引擎根） |
| `--user-data-dir <dir>` | 覆盖 Electron `userData`（日志、会话、单实例锁域） |
| `--python <path>` | 覆盖 `MUSIC_COVER_PYTHON`（显式指定；无效则 `python_found:false`，不回退） |
| `--rpc-script <path>` | 覆盖 RPC 入口（默认 `<app_dir>/backend/rpc_server.py`；可指向 mock 脚本，参数仍为 `-u <script>`） |
| `--no-python` | 强制 `python_found:false`（不探测） |
| `--allow-multiple-instances` | 绕过单实例锁（同一 userData 也可并行；注意 workspace 竞争） |
| `--setup-args <args>` | 仅 QA 模式下追加给 setup 脚本的参数（等价 `MUSIC_COVER_SETUP_ARGS`；普通模式忽略） |
| `--print-runtime` | 打印 `runtime_info()` JSON 到 stdout 后退出（只读模式，不取单实例锁、不开窗） |
| `--app-version` | 打印 `MusicCover Studio <版本>` 后退出（只读模式） |
| `--debug` | 主进程日志（stdout/stderr）、`rpc_server.py --debug`（异常堆栈）、打开 devtools、菜单加「视图」 |

退出码：`0` 成功/正常退出，以及第二实例被单实例锁拒绝（`app.quit()`，通常无输出）；`1` `--test-js` 失败、页面加载失败或未捕获启动错误；`2` 参数错误（如非法 `--window-size`）或启动脚本找不到 Electron；`3` 缺 `web/dist/index.html`；`4` 当前未使用（保留）。

### 6.3 输出约定

- **stdout**：`TEST_JS_RESULT: <JSON>`、`TEST_JS_ERROR: <msg>`、`TEST_SCREENSHOT: <abs path>`、`TEST_SCREENSHOT_ERROR: <msg>`、`--print-runtime` 的 JSON、`--app-version` 的文本、`--debug` 的 `[electron] ...`。
- **stderr**：Electron/Chromium 自身诊断（在沙箱/无显示环境可能出现 `CVDisplayLinkCreateWithCGDisplay failed`、`bootstrap_look_up ... Permission denied`、`sandbox_extension_issue_file failed` 等噪声，**不影响功能**）；请按行解析 stdout，勿把 stderr 当失败判据。
- 截图：`window.png`（`--screenshot`）与 `shot(name)` 写的 PNG 均为 `webContents.capturePage()` 原始尺寸（受窗口尺寸/缩放影响）；`--headless` 下实测 1440×920 与 1820KB 级 PNG 正常。

### 6.4 最短可用示例（QA）

```bash
# 每用例独立 userData/data/engines；engines 可用真实 dev 引擎或留空（配合 --no-python 模拟缺环境）
npm run electron:dev --silent -- \
  --user-data-dir /tmp/mc-qa/case1/ud \
  --data-dir /tmp/mc-qa/case1/data \
  --engines-dir /Users/music/tool/music-cover/engines \
  --headless --window-size 1440x920 \
  --test-js /tmp/qa_case1.js --test-wait 2 --test-timeout 120 \
  --screenshot /tmp/mc-qa/case1/shots
```

```js
// /tmp/qa_case1.js —— 单文件 async IIFE；一次 evaluate 内可完成多步交互 + 命名截图
(async () => {
  const api = window.musicCover.api
  const rt = await api.runtime_info()
  const st = await api.get_state()
  await window.__musicCoverQA.shot('01-home')
  await window.__musicCoverQA.resize(1280, 800)   // 1280×800 布局测试
  // 例：点击新建项目、提交 import → 轮询 job → 截图 …（按实际 UI 选择器）
  return { rt, projects: st.projects.length, title: document.title }
})()
```

其它常用：

```bash
# 仅检查运行环境（不开窗、不受单实例锁影响）
npm run electron:dev --silent -- --print-runtime
# 模拟无 Python（窗口仍打开；RPC reject 干净错误）
npm run electron:dev --silent -- --no-python --headless --test-js /tmp/nopy.js --test-wait 2
# 快速测 run_setup / setup_status（跳过重型环境；用本机 uv 避免自动安装 uv）
UV_BIN=/Users/music/tool/bin/uv MUSIC_COVER_SETUP_ARGS="--skip-app --skip-engines" \
  npm run electron:dev --silent -- --user-data-dir /tmp/mc-qa/setup/ud \
  --data-dir /tmp/mc-qa/setup/data --engines-dir /tmp/mc-qa/setup/engines \
  --headless --test-js /tmp/setup_probe.js --test-wait 2
# 用 mock RPC 脚本（绕过真实后端）
npm run electron:dev --silent -- --rpc-script /tmp/mock_rpc.py --headless --test-js /tmp/probe.js
```

`run_setup` 探测示例：

```js
(async () => {
  const api = window.musicCover.api
  const started = await api.run_setup()
  let st = { state: 'idle', tail: '' }
  for (let i = 0; i < 240; i++) {
    await new Promise(r => setTimeout(r, 250))
    st = await api.setup_status()
    if (st.state !== 'running' && st.state !== 'idle') break
  }
  return { started, state: st.state, tail: st.tail.slice(-400) }
})()
```

实测（本机）：`run_setup` → `{started:true}` → `state:'done'`；运行中二次调用 → `{started:false,message:'运行环境安装已在进行中，请稍候。'}`；日志写入 `<userData>/logs/setup.log`；`--print-runtime` 在另一实例持锁时仍可执行。

### 6.5 自动化注意事项

- **不要**依赖 `pick_files`/`pick_folder` 原生对话框可被自动点选；它们无法在无 UI 自动化下驱动。测试上传/导入请用 `save_upload(filename, b64)`（拖拽路径）或直接把文件放入 `<data_dir>/uploads/` 后用 `submit('import', {paths})`；`pick_files` 的 staging 逻辑在手动冒烟验证（选中后复制到 `uploads/picked_*`）。
- `window.__musicCoverQA.shot/resize` 仅在 QA 模式存在；生产无此全局。
- 同一 `data_dir` 上不要并行跑会写数据的用例；不同 `--user-data-dir` + 不同 `--data-dir` 可并行。
- 关闭应用会终止运行中的 UVR/Applio 子进程；自动化结束请等 `TEST_JS_RESULT` 后进程自然退出（测试结束后会走 `terminateRpc`/`terminateSetup`）。
- `--test-js` 的值若像文件路径但文件不存在，会被当 JS 代码执行并报语法错（`TEST_JS_ERROR`）。
- 截图尺寸：`capturePage()` 输出与设备缩放相关。本机无头环境 `info().dpr === 1`、`displayScaleFactor === 1`，1440×920 窗口的 PNG 为 1440×920；Retina（dpr=2）上应为 2880×1840 物理像素（可用 `info().dpr` 与 PNG 尺寸交叉断言 `pngW ≈ innerW * dpr`；本机无法复现 dpr=2）。

### 6.6 缩放锁定与清晰度（V2-24）

用户反馈字体模糊/缩放异常，Electron 侧固定 100% 缩放并保持高 DPI：

- `webPreferences.zoomFactor: 1`；不设置 `--force-device-scale-factor` / `deviceScaleFactor`，保持系统默认高 DPI。
- 窗口 `dom-ready` / `did-finish-load` / `did-navigate` / `zoom-changed` 事件与创建后立即调用 `enforceZoom()`：`webContents.setZoomFactor(1)` + `setVisualZoomLevelLimits(1, 1)`（Promise 结果忽略）。
- `before-input-event` 拦截 Cmd(mac)/Ctrl(win/linux) + `+`、`=`、`-`、`_`、`0`，以及 `code` 为 `Equal/Minus/Digit0/NumpadAdd/NumpadSubtract/Numpad0/NumpadEqual` 的按键：`event.preventDefault()` 并复位缩放（`--debug` 同样拦截）；`0`/`-`/`=` 全部被拦截并复位为 1。
- `app.commandLine.appendSwitch('disable-pinch')` 禁用双指捏合；`zoom-changed`（滚轮/捏合）复位；菜单无 `zoomIn/zoomOut/resetZoom` 角色；生产关闭 devtools。
- QA/实测（`--window-size 1280x800 --headless --no-python`）：
  - 初始 `info()`：`zoomFactor:1`、`window/content/inner/outer` 均 1280×800、`dpr:1`、`visualScale:1`、`displayScaleFactor:1`（本机无头显示为 1x）；
  - `triggerZoom('in'/'out'/'reset')` 依次返回 `after.zoomFactor` 均为 1，`zoomBlockedCount` 1→2→3，`lastZoomInput` 为 `=/Equal`、`-/Minus`、`0/Digit0`（证明键盘缩放事件到达并被拦截）；
  - `resize(1280,800)` → `inner 1280×800`、`resize(1440,920)` → `inner 1440×920`，期间 `zoomFactor` 恒为 1。
- 前端配合（契约 §6.2）：system 字体栈、移除 `-webkit-font-smoothing: antialiased`/`text-rendering: optimizeLegibility`、不在祖先上用 `transform`/`scale`/`zoom`/`filter`/`backdrop-filter`/`will-change`；窗口背景 `#1C1C1E` 与页面一致避免白闪（由 frontend 落地）。
- 若用户通过外部命令行参数强行传入 `--force-device-scale-factor`，Electron 会遵循该参数；应用自身不传。

---

## 7. 安全基线

已实现（devmgr 静态审核 + 实测）：

- `webPreferences`：`contextIsolation: true`、`nodeIntegration: false`、`sandbox: true`、`webSecurity: true`、`webviewTag: false`、`allowRunningInsecureContent: false`、`nodeIntegrationInWorker: false`、`nodeIntegrationInSubFrames: false`、`navigateOnDragDrop: false`、`spellcheck: false`、`zoomFactor: 1`；生产（非 debug）`devTools: false`；窗口 `backgroundColor: '#1C1C1E'`。
- preload：仅 `contextBridge.exposeInMainWorld`；`window.musicCover`、`api`、`versions` 逐层 `Object.freeze`；不暴露 `ipcRenderer`/`require`/`process`/`shell`；QA 全局仅 QA 模式注入。
- 导航：`will-navigate` / `will-redirect` 只允许本应用 `file://.../web/dist/index.html`（`URL.pathname` 匹配且 `host === ''`）；其它 URL 阻止，`http(s)` 交系统浏览器（`shell.openExternal`，仅 http/https）。
- 新窗口：`setWindowOpenHandler` 一律 `deny`（http/https 交系统浏览器；`file://` 等直接拒绝）；`will-attach-webview` 拒绝。
- 权限：`session.defaultSession.setPermissionRequestHandler` / `setPermissionCheckHandler` 一律拒绝（媒体、通知、剪贴板读取等）。
- IPC：`event.sender === win.webContents`、主框架（`frame.parent` 为空）、`file://` 本应用 URL（`isTrustedEvent`）；`mc:bootstrap` 仅校验 sender（preload 阶段 URL 可能为空）；`mc:rpc` 校验 method ∈ 17 后端白名单且 args 为数组、参数可序列化；`mc:native` 校验 method ∈ 11 原生白名单；`mc:qa-shot`/`mc:qa-resize` 额外要求 QA 模式；`mc:rpc`/`mc:native`/`mc:qa-*` 返回 `{ok, result|error}` 信封。
- 原生参数：`reveal` 仅 `data_dir`/`engines_dir` 内已存在路径；`pick_files` filters 固定三档；staging 文件名清洗（去路径分隔符/控制字符、限长）、重名后缀、失败清理；`run_setup` 以参数数组 spawn（无 shell 注入），脚本路径在 `app_dir/scripts/`；`--setup-args`/`MUSIC_COVER_SETUP_ARGS` 仅 QA 模式生效；`run_setup` 防重入。
- CSP：生产 `web/index.html` 含  
  `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'`。  
  （`web/dist` 由前端构建带入；dev mock 页不加。）
- 菜单：macOS 仅 App/编辑/窗口（debug 时加视图）；win/linux 无菜单栏；生产无 Reload/DevTools 入口。
- `shell.openExternal` 仅 http/https；无远程内容加载；应用不加载 `http://` 页面。
- `--test-js`/`--screenshot`/`--qa`/`--headless` 仅 CLI 生效；生产正常启动不注入 QA 全局。

> 说明：`asar:false` 是为简化 Python 读取 `backend/`、`scripts/`、`web/dist` 而做的取舍（应用为本地离线工具，包内无 secrets；不加载远程代码）。签名/公证：当前构建为**未签名**（`identity: null`），分发时用户需右键打开/放行；正式对外发布建议配置 Apple Developer ID 与公证 + Windows 代码签名（本仓库未包含证书）。

---

## 8. 图标与品牌

- 设计（2026-12 按用户反馈改为 **Apple Logic Pro 风格**，覆盖旧紫青渐变版）：深石墨色圆角 squircle（`#3A3A40 → #2A2A2E → #202023 → #161618` 轻微上下层次，无多彩渐变/发光/星芒），中央为**银白/浅灰 5 栏声波**（白 → 银灰金属渐变 + 极细顶部高光 + 克制投影），外加中性灰细环与顶部一段 **Logic 蓝 `#4DA3FF` 弧线**作强调（类似专业音频设备的刻度/电平环）；透明外缘；1024 画布 + 100px 留白 + 连续圆角（macOS squircle 规范）；Windows 同源 ICO；32/64px 下声波仍清晰可辨（已目视检查 32/48/64/96 及顶栏 34px 预览）。
- 源文件：`build/icon.svg`（应用图标，1024）、`build/brand-icon.svg`（顶栏品牌，128；同款石墨底 + 银白声波 + 蓝弧线，略浅底色以便在 `#2A2A2D` 顶栏上有对比）。
- 生成：`npm run build:icons`（`node scripts/build_icons.mjs`，依赖 sharp；macOS 上额外用系统 `iconutil` 生成 icns；非 mac 跳过 icns 并保留已提交文件）。
  - 输出（新图标）：`build/icon.png`（1024×1024 RGBA，约 111KB）、`build/icon.ico`（16/24/32/48/64/128/256 PNG 条目，约 43KB）、`build/icon.icns`（约 430KB）、`web/public/brand-icon.svg`（由 `build/brand-icon.svg` 复制，约 2.6KB）。
  - 校验：`node scripts/build_icons.mjs --check`。
- 应用图标接入：electron-builder `mac.icon`/`win.icon`/`dmg.icon`；开发模式 `app.dock.setIcon(build/icon.png)`（mac）与 `BrowserWindow.icon`（非 mac）；`build/icon.*` 随 app 打包并在 `files` 中显式包含。
- 顶栏/侧边栏使用 `web/public/brand-icon.svg`（`<img src="./brand-icon.svg">`；Vite 拷到 dist 根）。
- 应用名：**MusicCover Studio**；appId：`com.naiteiy.musiccover`；窗口标题 `MusicCover Studio`；版本 `0.2.0`。

---

## 9. 开发与调试

### 9.1 环境要求

- **Node.js ≥ 22.12**（Electron 45.8.2 的 engines 要求；本机实测 v22.17.1 与 v24.21.0 均可用）。
- **bun**（仅构建前端 `web/` 需要；版本锁 `web/bun.lock`，本机 1.4.2）。普通用户不需要 Node/bun。
- `npm`（根依赖）；`git`（克隆 Applio）；`ffmpeg`（运行功能）。
- 国内网络：npm 可用镜像（`npm config set registry https://registry.npmmirror.com` 或 `--registry`）；Electron 二进制可用 `ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/`；pip/uv 见 INSTALL §7。

### 9.2 首次准备

```bash
# 根依赖（Electron 二进制通过 postinstall 下载；国内建议先设 ELECTRON_MIRROR 或代理）
ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/ npm install
# 若 Electron 二进制未就绪：npm run electron:install（= node node_modules/electron/install.js）
# 前端依赖 + 构建（bun）
npm run install:web      # cd web && bun install --frozen-lockfile
npm run build:web        # cd web && bun run build
# 启动
npm run electron:dev
```

- `postinstall` 会执行 `node node_modules/electron/install.js` 下载 Electron 二进制；`ELECTRON_MIRROR` 控制镜像。若安装时网络失败可单独运行 `npm run electron:install`。
- 开发时 `web/dist` 必须存在；推荐前端开发流程：`cd web && bun run dev`（mock 浏览器调试）→ 需要真实 Electron 时 `bun run build` 后 `npm run electron:dev`。
- 根 `package-lock.json` 已提交（`npm ci` 用）；`web/bun.lock` 由 bun 使用（`bun install --frozen-lockfile`）。

### 9.3 调试

- `npm run electron:dev:debug` 或 `npm run electron:dev -- --debug`：`[electron]` 启动日志、`rpc_server.py --debug` 堆栈、DevTools（独立窗口）、菜单「视图」。
- 日志：`<userData>/logs/electron.log`（启动参数/路径/异常）、`python.log`（RPC 子进程 stderr + 退出）、`setup.log`（安装）；dev 默认 userData=`~/Library/Application Support/MusicCover Studio/`。
- `--debug --print-runtime` 可看实际解析的路径（stdout 的 `[electron]` 行包含 app_dir/data_dir/engines_dir/user_data）。
- 后端 RPC 手工验证：

  ```bash
  echo '{"id":1,"method":"ping","args":[]}' | engines/app-venv/bin/python -u backend/rpc_server.py
  # → {"id": 1, "ok": true, "result": {"ok": true, "version": "0.2.0"}}
  ```
- 用 mock RPC 验证壳层（`--rpc-script /tmp/mock_rpc.py`）：mock 需从 stdin 读行、向 stdout 写 `{"id","ok","result"}`，普通日志走 stderr。
- 常见错误：
  - `Unknown argument: .../electron-builder`：在 Electron-as-Node 环境直接跑 electron-builder 触发 yargs 兼容问题 → 用 `scripts/run_electron_builder.mjs`（`npm run dist:*` 已用）；详见 §10.2。
  - `npm run electron:dev` 以 Node 跑（`app` undefined）：launcher 已清除 `ELECTRON_RUN_AS_NODE`；直启二进制时请 `env -u ELECTRON_RUN_AS_NODE`。
  - `web/dist` 缺失：`npm run build:web`。
  - `Python 后端已退出（code=1）：…`：看 `userData/logs/python.log`；多为缺依赖（运行 setup/`--update`）或 rpc_server 启动异常。

---

## 10. 打包与发布

### 10.1 配置（`package.json` → `build`）

- `appId: com.naiteiy.musiccover`；`productName: MusicCover Studio`；`asar: false`；`npmRebuild: false`；`directories.output: release`；`directories.buildResources: build`。
- `files`：`electron/**`、`backend/**`、`web/dist/**`、`scripts/{setup_macos.sh,setup_windows.ps1,configure_settings.py,download_models.py}`、`requirements*.txt`、`build/icon.{png,icns,ico}`、`docs/{INSTALL,ELECTRON}.md`、`LICENSE`、`package.json`；排除 `__pycache__`/`*.pyc`/`.DS_Store`/`backend/main.py`。**不包含** `engines/`、`workspace/`、`models/`、`tests/`、`web/src`、`node_modules`、`.github/`。
- macOS：`icon: build/icon.icns`；`target: [dmg, zip]`；`identity: null`（未签名）；`hardenedRuntime: false`；`artifactName: MusicCover Studio-${version}-${arch}.${ext}`；`dmg` 含 Applications 快捷方式。
- Windows：`icon: build/icon.ico`；`target: [nsis, zip]`；`artifactName: MusicCover Studio-${version}-${arch}-win.${ext}`；`nsis.artifactName: MusicCover Studio-${version}-${arch}-setup.${ext}`；`oneClick: false`、`allowToChangeInstallationDirectory: true`、`perMachine: false`、`deleteAppDataOnUninstall: false`、桌面/开始菜单快捷方式、`shortcutName: MusicCover Studio`。
- 产物命名：`release/MusicCover Studio-0.2.0-arm64.dmg|.zip`（+ `-x64` 可选）、`release/MusicCover Studio-0.2.0-x64-setup.exe`、`release/MusicCover Studio-0.2.0-x64-win.zip`；解包目录 `release/mac-arm64/MusicCover Studio.app`、`release/win-unpacked/`。`release/` 已 gitignore。

### 10.2 本机构建命令与 builder 包装器

```bash
npm run dist:mac        # build:web → electron-builder zip（arm64）→ scripts/make_dmg.sh（hdiutil）→ dmg + zip
npm run dist:mac:zip    # 只出 app + zip（不生成 dmg）
npm run dist:mac:eb-dmg # 走 electron-builder 原生 dmg+zip（会下载 dmgbuild；受限网络可能长时间卡住）
npm run dist:mac:x64    # 仅 x64（zip + hdiutil dmg；未验证）
npm run dist:mac:all    # arm64 + x64（zip 各一份 + make_dmg.sh --all）
npm run dist:mac:dir    # 仅未打包 .app（release/mac-arm64/；快速验证）
npm run make:dmg        # 仅用 hdiutil 把已有 release/mac-arm64/*.app 打成 dmg
npm run dist:win        # 需在 Windows 或 CI 上运行（macOS 上构建 NSIS 需 wine，本机未验证）
npm run dist:win:dir
```

**为什么 `dist:mac` 的 DMG 用 hdiutil 而不是 electron-builder 的 dmg 目标**：本机实测 `electron-builder --mac --arm64`（配置含 dmg）在 zip/blockmap 完成后卡在 DMG 阶段 7 分钟无子进程——原因是它要从 GitHub 下载 `dmgbuild-bundle-arm64`（临时目录里可见未完成的 tar.gz，网络受限时挂起）。`scripts/make_dmg.sh` 用 macOS 自带 `hdiutil` 把 electron-builder 产出的 `.app` 打成标准 UDZO 镜像（内含 `MusicCover Studio.app` + `/Applications` 软链），10 秒完成、无需联网；`hdiutil verify` 校验通过。`electron-builder` 的 `mac.target: [dmg, zip]` 与 `dmg` 配置仍保留，供网络良好时用 `dist:mac:eb-dmg`；CI 与默认 `dist:mac` 走 hdiutil 方案。
- `dist:*` 调用 `scripts/run_electron_builder.mjs`：正常情况下等价于直接运行 electron-builder；若当前 Node 进程是 **Electron-as-Node**（`process.versions.electron` 存在，例如 DSH/IDE 内置 Node），electron-builder 26 的 yargs 会报 `Unknown argument: .../electron-builder`。包装器自动寻找真实 Node（`/usr/local/bin/node`、`/opt/homebrew/bin/node`、`/usr/bin/node`，或 `MUSIC_COVER_NODE`）或 bun 来运行；CI/普通环境直接用当前 Node。
- Electron 二进制缓存：`~/Library/Caches/electron/`（`electron-v45.8.2-*.zip`）；本地可用 `ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/` 加速；`CSC_IDENTITY_AUTO_DISCOVERY=false` 可避免无证书时探测签名。
- 本机实测（macOS 27.4 arm64）：`dist:mac:dir` 成功产出 `release/mac-arm64/MusicCover Studio.app`（265MB；`CFBundleIdentifier=com.naiteiy.musiccover`、`CFBundleName=MusicCover Studio`、版本 `0.2.0`、`icon.icns` 已入包；`Resources/app` 含 backend/electron/web/dist/scripts/docs/build/requirements，无 engines/workspace/node_modules/tests）；`dist:mac` 产出 `release/MusicCover Studio-0.2.0-arm64.dmg`（约 126MB）与 `...-arm64.zip`（约 113MB）；DMG 只读挂载验证内含 app + Applications 软链、挂载卷内 app `--app-version` 正常；`hdiutil verify` 校验通过。最终数字见 §12。

### 10.3 GitHub Actions（`.github/workflows/build.yml`）

- 触发：`push`（main、`v*` tag）、`pull_request`、`workflow_dispatch`；`permissions: contents: read`。
- `build-macos`（`macos-latest`）：checkout → setup-node@v4（Node 22，npm cache）→ `oven-sh/setup-bun@v2`（bun 1.4.2）→ 根 `npm ci` → `web/` `bun install --frozen-lockfile` → `bun run build` → `node scripts/run_electron_builder.mjs --mac zip --arm64 --x64 --publish never`（electron-builder 出 app+zip；`CSC_IDENTITY_AUTO_DISCOVERY=false`）→ `bash scripts/make_dmg.sh --all`（hdiutil 出 dmg）→ upload-artifact `release/*.dmg`、`release/*.zip`（`musiccover-macos`，保留 14 天）。
- `build-windows`（`windows-latest`）：同流程 → `node scripts/run_electron_builder.mjs --win --x64 --publish never`（electron-builder nsis+zip）→ upload `release/*.exe`、`release/*.zip`（`musiccover-windows`）。
- 无需 secrets（未签名构建）；`--publish never` 不发布 Release。tag 构建目前也只上传 artifacts；如需自动发布 GitHub Release，可后续按需加步骤。
- **CI 状态**：workflow 已落盘并通过 YAML 解析/本地等价命令验证（mac 侧）；**尚未在 GitHub 上实际运行**（Windows 构建首次 CI 跑通待确认）。Windows 实机未验证。

### 10.4 分发注意

- 当前产物**未签名/未公证**：macOS 首次打开需右键「打开」或 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"`；Windows 可能触发 SmartScreen「更多信息 → 仍要运行」。正式对外发布建议配置签名证书与公证（Apple Developer ID + notarize；Windows 代码签名）。
- 应用不包含运行环境与模型：首次启动需 `run_setup`（安装到 `<userData>/engines`）与设置页下载模型；`userData` 在应用升级/重装时保留。
- 不要跨平台拷贝 `userData/engines`（venv 与平台绑定）；`workspace/`（项目/模型/导出）与 `models/` 可备份迁移（路径变化后靠自动探测或设置页高级路径）。

---

## 11. 已知限制与排错

- **Windows 未实机验证**：外壳、路径、脚本、NSIS/zip 配置与 CI 已就绪，但首次实机可能遇到 PowerShell 策略、路径/编码、Python 探测、CUDA/CPU 依赖、`taskkill` 时机等问题；Linux 仅理论可运行（`frame:false` + 自绘按钮），不提供安装包/未验证。
- **退出清理**：正常退出（关窗/Cmd+Q/`app.quit`）会终止安装与 Python 进程树（POSIX 进程组 SIGTERM→3s→SIGKILL；Windows `taskkill /T /F`）；若应用被强制杀（`kill -9`/崩溃）或子进程自行 `setsid`，可能残留 UVR/Applio 进程；可在活动监视器/任务管理器按 `audio-separator`、`Applio`、`core.py`、`rpc_server.py` 清理。运行中任务被中断可能留下未完成文件/半成品模型（训练失败会清理半成品；见 rvc/training 模块说明）。
- **关闭窗口即退出**：任务运行中关闭会中断；界面/文档已提示「任务运行中不要关闭应用」。macOS 无「关窗保留后台」模式。
- **无签名/无公证/无自动更新**：首次打开需手动放行；升级需重新安装产物。
- **`ELECTRON_RUN_AS_NODE`**：见 §6.1；自动化脚本请用 `npm run electron:dev` 或清除该 env。
- **builder 的 yargs 兼容**：见 §10.2；`npm run dist:*`/CI 已用包装器，不要直接 `npx electron-builder`（在 Electron-as-Node 环境会失败）。
- **electron-builder 原生 DMG 卡住**：dmg 目标会下载 `dmgbuild` bundle，受限网络下可能长时间无输出；用 `npm run dist:mac`（zip + hdiutil）或 `npm run make:dmg`；`dist:mac:eb-dmg` 仅在网络良好时使用。CI 已走 hdiutil。
- **stderr 噪声**：无显示/沙箱环境出现 Chromium 诊断属正常；勿据此判失败。
- **清晰度/缩放**：应用固定 100% 缩放且不强制 device scale factor；本机无头显示环境 `dpr=1`，Retina 上由系统按 2x 渲染（`capturePage` 输出物理像素）。若外部强制 `--force-device-scale-factor` 或系统缩放异常，需在用户系统层面排查；旧版紫青渐变图标/皮肤已替换为 Logic Pro 风格（石墨 + 银白 + Logic 蓝），`web/dist` 需由前端重新构建后才会体现新皮肤。
- **`--headless` 动画/rAF**：窗口隐藏时页面仍渲染、截图正常（实测）；若某些依赖 `requestAnimationFrame` 的动画在隐藏窗口不推进，可加 `--window-size` 保持窗口可见做视觉用例，或等待 `--test-wait` 后用 DOM/状态断言。`backgroundThrottling:false` 已设置以尽量保持定时器/rAF。
- **首次 `pick_files` staging 复制大文件**：选中大文件会先复制到 `uploads/picked_*`（返回 workspace 路径），耗时随文件大小增加；`uploads/` 可定期手动清理（确认无运行中任务）。
- **RPC 超时**：默认 180s/请求；若某次 `audio`/`audio_file`/`get_state` 超时，可调 `MUSIC_COVER_RPC_TIMEOUT_MS`；任务本身是异步 job（submit 立即返回），不会因超时中断。
- **模型下载/依赖安装仍受网络影响**：见 INSTALL §7/§8。
- **`--setup-args`/`MUSIC_COVER_SETUP_ARGS` 仅 QA 模式**：普通运行忽略，避免意外改变安装行为。

---

## 12. 本次实测记录（2026-12-27，macOS 27.4 arm64；Electron 45.8.2 / electron-builder 26.18.0 / Node v22.17.1 与 v24.21.0 / bun 1.4.2）

| 项目 | 结果 |
|---|---|
| 根 `npm install` | 291 包；`package-lock.json` 生成；electron/electron-builder/sharp 解析成功（注意：本会话 `~/.npm` 缓存 EEXIST，改用 `--cache /tmp/mc-npm-cache` 成功；常规环境无此问题） |
| Electron 二进制 | `node_modules/electron/install.js` 经 `ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/` 安装成功；直启 `env -u ELECTRON_RUN_AS_NODE .../Electron --version` → `v45.8.2` |
| 图标（Logic 风格重做后） | `node scripts/build_icons.mjs` → `icon.png` 1024×1024 111KB、`icon.ico` 43KB（7 尺寸）、`icon.icns` 430KB、`web/public/brand-icon.svg` 2.6KB；`--check` 通过；目视 1024/96/64/48/32 与顶栏 34px 预览：石墨 squircle + 银白声波 + 灰环 + Logic 蓝弧线，小尺寸清晰、无紫青渐变/发光（旧版已废弃） |
| `--app-version` / `--print-runtime` | dev 与 packaged 均正常；dev 默认 `python_found:true`（`engines/app-venv/bin/python`）；`--no-python` 与无效 `--python` → `python_found:false`；只读模式绕单实例锁实测通过 |
| `window.musicCover` | `isElectron:true`、`platform:'darwin'`、`versions:{electron:'45.8.2',chrome:'156.0.8078.159',node:'24.24.0',app:'0.2.0'}`；API 28（后端 17 + 原生 11）；`__musicCoverQA` 仅在 QA 模式；preload 阶段 `mc:bootstrap` 实测拿到完整 versions/qa（sender 校验方案有效） |
| RPC 真实后端 | dev + packaged：`ping` → `{ok:true,version:'0.2.0'}`；`get_state` 成功（engines uvr/rvc/多人声与项目数据）；`--no-python` 时 reject 干净中文 `Error`；stderr 落 `logs/python.log` |
| `--headless` + `--test-js` | 成功；`capturePage` 输出 1440×920 PNG（约 207KB）；`__musicCoverQA.shot('01-missing-python')` 正常；`--screenshot` 输出 `TEST_SCREENSHOT` |
| `--window-size` / resize | `--window-size 1280x800` → `window/content/inner 均 1280×800`；`resize(1200,760)`、`resize(1440,920)` 生效；`resize(800,500)` 钳制为 `1120×720`；`window_toggle_maximize` 返回 `true→false`，`window_is_maximized` 一致 |
| **缩放锁定 + QA info/triggerZoom** | `info()`：初始 `zoomFactor:1`、`inner 1280×800`、`dpr:1`、`visualScale:1`、`displayScaleFactor:1`；`triggerZoom('in'/'out'/'reset')` → `after.zoomFactor` 均 1、`zoomBlockedCount` 1→2→3、`lastZoomInput`=`=/Equal`、`-/Minus`、`0/Digit0`；`resize(1280,800)/(1440,920)` 后 `zoomFactor` 仍 1；非法 action reject 干净错误；`--screenshot`/`shot()` PNG 为 1440×920（本机 dpr=1） |
| 单实例 | 同 `--user-data-dir` 第一实例运行时：`--print-runtime` 仍可执行（只读绕锁）；第二正常实例静默 exit 0（无输出，聚焦已有窗口）；加 `--allow-multiple-instances` 可并行（独立 data）并正常输出 `TEST_JS_RESULT` |
| `run_setup` / `setup_status` | 真实调用 `scripts/setup_macos.sh --engines-dir <tmp> --yes`（`UV_BIN` 指定本机 uv + `MUSIC_COVER_SETUP_ARGS="--skip-app --skip-engines"`）：`{started:true}` → `state:'done'`，tail 含安装输出，`<userData>/logs/setup.log` 写入，settings 写到 `data_dir`；运行中二次调用返回「已在进行中」；退出时安装进程被终止（日志有「应用退出：终止安装脚本」） |
| `reveal`/`open_workspace`/`pick_files` | `reveal('/etc/hosts')`→false；`reveal(data_dir)`→true（打开 Finder）；`open_workspace` 打开 data_dir；`pick_files` 对话框无法自动化点选，staging 逻辑静态审查+手动验证 |
| 打包 `--dir` | 成功：`release/mac-arm64/MusicCover Studio.app` 265MB；Info.plist appId/name/version/icon 正确；`Resources/app` 内容符合 files 清单；无 engines/workspace/node_modules/tests |
| 打包 app 启动 | 缺 Python 场景（空 engines dir）：窗口打开、`python_found:false`、ping reject 干净错误、API 28、截图正常；带真实 Python + dev 引擎 env：`ping`/`get_state` 成功、`engines.uvr/rvc:true`、deps=2（多人声模型未在临时 workspace）、`reveal` 限制正确、窗口控制正确 |
| `start_macos.command` / `dev_run_macos.sh` | `--app-version`、`--print-runtime`、`--print-runtime --no-python` 均正常；dev_run 后端 Python 为 `../envs/uvr/bin/python`；`unset ELECTRON_RUN_AS_NODE` 生效 |
| `setup_macos.sh` | `--engines-dir`、`--yes`、`--skip-app/--skip-engines` 实测；Electron 健康检查改为 `ncmdump/sherpa_onnx/numpy/soundfile/requests/psutil`（无 pywebview）；`run_setup` 路径验证 |
| `setup_windows.ps1` | 静态：PowerShell 7.7.1 AST 解析 `PARSE_OK`；`-EnginesDir`/`-Yes`/psutil/无 pywebview 变更已审；未实机 |
| CI workflow | YAML 解析通过（2 jobs × 8 steps）；本地未在 GitHub 运行；Windows 构建待 CI 实跑 |
| 打包 zip + hdiutil DMG | `node scripts/run_electron_builder.mjs --mac zip --arm64` → app（265MB）+ zip（113MB）；`scripts/make_dmg.sh --arch arm64` → dmg（126MB，10s，`hdiutil verify` 通过）；只读挂载验证含 `MusicCover Studio.app` 与 `/Applications` 软链，挂载卷内 app `--app-version` 正常。electron-builder 原生 dmg 目标在本机卡在 dmgbuild 下载（已弃用为默认，保留 `dist:mac:eb-dmg`） |
| Logic 新皮肤 UI 冒烟（Electron 内） | 21:13 临时 dist（`index-DqFr5D9I.js`/`style-Bw2FAmVa.css`）在 Electron 中 headless 走 7 个路由（首页/项目/分离台/音色转换/人声训练/混音台/设置）：全部正常渲染、**无 JS 错误**、无横向溢出（1440×920）、顶栏 46px + 新 brand icon（`web/dist/brand-icon.svg` 与 `build/brand-icon.svg` 同 hash）+ Logic 蓝；`get_state` 正常（uvr/rvc 就绪、多人声缺 2 项依赖提示）；`__musicCoverQA.shot` 抓 7 张页面截图目视 Logic 风格正确；`zoomFactor:1`、`dpr:1` |
| **最终产物（frontend 定稿并冻结 dist `index-BiTXgRsq.js` / `style-Bw2FAmVa.css`；`waitForBridge` 无桥接 2.5s 快速降级；frontend 2026-12-27 21:25 确认冻结、不再 rebuild）** | `release/MusicCover Studio-0.2.0-arm64.dmg`（132,567,935 bytes / 126 MiB；sha256 `0848c0f21241fad6eb899a756326c798fa7597232f580bd0d5ac9d4c434c1102`）；`release/MusicCover Studio-0.2.0-arm64.zip`（118,524,965 bytes / 113 MiB；sha256 `6829f84d005487f0790571b5f3a4d3c35a5b411a9c652beb28f336ce124aad6f`）；`release/mac-arm64/MusicCover Studio.app`（约 265MB；app 内 dist = `index-BiTXgRsq.js` + `style-Bw2FAmVa.css`，与仓库 `web/dist` 同 hash）。`npm run dist:mac` 实跑（21:22–21:23）：build:web 668ms → zip → hdiutil dmg（10s，`hdiutil verify` 通过）。dist hash：index.html `198ec6c1…`、`index-BiTXgRsq.js` `14732c81…`、`style-Bw2FAmVa.css` `9f6c2b05…` |
| DMG / zip 实机验证（最终 `BiTXgRsq` 构建） | **DMG**：只读挂载成功，含 `MusicCover Studio.app` + `/Applications` 软链；把 app 拷出到临时目录（模拟拖入 Applications）后 `--app-version`→`MusicCover Studio 0.2.0`、`--print-runtime`（空 engines → `python_found:false`，`app_dir` 在 .app 内）正常。**zip**：`ditto -x -k` 解压后 app `--app-version` 正常。**打包版首启（无 Python）**：`tests/electron_firstrun.js` 13/13 checks 通过（窗口打开、bridge 存在、get_state/audio_file 可读错误、引导文案、setup_status、1440×920@zoom1、截图 `12-setup-firstrun.png`）、无 JS 错误。**打包版真实桥接 UI**：7 路由全部渲染、无 JS 错误、无横向溢出、topbar 46px、zoomFactor 1、dpr 1；UVR/RVC 就绪（dev 引擎 env）、models=1。**打包版 run_setup**：`UV_BIN` + `MUSIC_COVER_SETUP_ARGS="--skip-app --skip-engines"` → `{started:true}` → `state:'done'`、`setup.log` 写入、`settings.json` 生成。**退出清理**：带真实 Python 运行 6s 后退出，运行中 rpc_server PID 消失且无新增残留 rpc_server/audio-separator/Applio 进程（QA 自身并发任务进程除外） |
| 静态检查（QA） | `python tests/test_packaging.py PackagingStaticTest` → 7/7 OK（配置/安全/无旧依赖残留/图标/生产 dist/CI+脚本/文档） |
