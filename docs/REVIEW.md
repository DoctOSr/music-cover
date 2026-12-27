# MusicCover Studio · 开发经理审查记录（docs/REVIEW.md）

> 审查人：devmgr（T7 开发经理）｜审查基线：`docs/CONTRACT.md`（2026-12-27 20:13 版）｜最终签署：2026-12-27 20:20（见 §6）
> 状态图例：`OPEN` 待处理 / `WIP` 修复中 / `FIXED` 已修复待复核 / `CLOSED` 复核通过 / `ACCEPTED` 已知限制（记录不阻塞）
> 严重级别：**P0** 数据丢失/安全/主流程完全不可用；**P1** 功能错误或契约破坏，交付前必须解决；**P2** 体验/健壮性/文档问题，可带已知问题交付。

---

# 第二部分 · v0.2 改版审核（Electron + 项目/工具分离）

> 审查基线：`docs/CONTRACT_V2.md`（2026-12-27 20:45 版）；未提及部分沿用 `docs/CONTRACT.md`。
> 审查状态：**完成**（2026-12-27 20:45 启动，21:42 终签；各 owner 已落盘，QA v0.2 报告/最终包/回归已完成，lead 已提交 `c7b7360`，`git status` 干净）。v0.2 最终结论见 V2.5；以下 §1–§6 为 v0.1 审查归档。
> 严重级别沿用：P0 数据丢失/安全/主流程不可用；P1 功能错误/契约破坏/安全基线缺失；P2 体验/健壮性/文档。

## V2.1 审查计划与清单

### 目标
1. 对照 `CONTRACT_V2.md` 审核：Electron 主进程/预加载安全、RPC 协议、Python 探测与缺失降级、打包路径、新路由/页面逻辑、后端增量（ephemeral/convert_file/train files/export_mix files/audio_file/get_project/cleanup_tool_projects）、图标/顶栏/窗口控制、脚本/文档。
2. 真实冒烟（串行）：`npm run electron:dev` / `--test-js`（真实 Electron 窗口 + 真实 Python RPC）→ 缺 Python 场景 → 打包产物启动 → 真实主流程（新建项目上传原唱→自动分离→项目详情三阶段；4 工具页独立；设置/清理）→ 退出后子进程清理 → Windows 静态。
3. 问题清单（V2-xx，含 P0/P1/P2、owner、状态、证据），修复复核；输出 v0.2 最终「通过/不通过 + 已验证范围 + 未验证/风险 + 遗留」。

### 模块审查清单
| 范围 | owner | 审查要点 | 状态 |
|---|---|---|---|
| `backend/rpc_server.py` | lead | stdio 行 JSON 协议、stdout 洁净（Python 与 fd/C 层）、UTF-8（Windows）、并发/响应乱序/id、错误传播、大 payload、stdin EOF/退出清理、allowlist、非法输入 | 初稿已读（V2-03） |
| `backend/bridge.py` 新增 + `config.py` | lead | `audio_file`/`get_project`/`cleanup_tool_projects` 路径校验与语义、`MUSIC_COVER_ENGINES_DIR`/`APP_DIR`、ephemeral active、`HEAVY_TASKS`、版本、删除 `main.py`/pywebview | 部分落盘（V2-04/06/08/09/11） |
| `separation.py`（ephemeral） | pipeline | `ephemeral` 项目字段/命名、active、get_state 含/前端过滤、cleanup、重复/删除/清理、旧行为不变 | 落盘中 |
| `mixer.py`（files 模式） | pipeline | `files` vs `tracks` 二选一、路径在 workspace、输出 `WORKSPACE/exports`、rel 相对 workspace、增益/声像/静音/削波/错误路径、tracks 回归 | 落盘中 |
| `rvc.py`/`training.py`（convert_file/train files） | rvc | `convert_file` 路径校验/输出 `WORKSPACE/tools/convert`/结果字段/原子写/错误；`train files` 与 sources 混用/校验/清理；TASKS；HEAVY | 落盘中 |
| `electron/`（main/preload） | infra | contextIsolation/nodeIntegration/sandbox/webSecurity/导航与新窗口拦截/CSP/IPC 白名单/sender；Python 探测与 spawn/env/cwd；`runtime_info`/`run_setup`/`setup_status`；`pick_files`/`reveal`/`open_workspace`；窗口控制；单实例；退出杀子进程；`--test-js/--headless` | 待落盘 |
| 图标/打包/CI/脚本 | infra | icon.png/icns/ico、brand-icon.svg、electron-builder 配置/files/asar:false/产物启动、GitHub Actions、scripts 改 Electron + `--engines-dir`、`.gitignore`、INSTALL/ELECTRON.md | 待落盘（V2-05/07/08） |
| `web/` 前端 | frontend | 新路由/侧边栏/顶栏（红绿灯/非 mac 按钮/面包屑/任务中心/引擎胶囊）、新建项目必传原唱、项目详情三阶段（含保存点试听/设为当前/缺试听补生成/无模型引导）、4 独立工具（ephemeral/convert_file/train files/mixer files）、ephemeral 过滤、mock 隔离、无 pywebview、runtime_info 优先启动/缺 Python 引导、空/错/加载状态、1280×800 | 待落盘 |
| 文档/测试 | pm/qa/lead | README/QUICKSTART/INSTALL/PRODUCT/ACCEPTANCE/UI_NOTES/QA_REPORT 更新到 v0.2（无 pywebview/六页签/素材库/RVC 音色/42001 残留）；tests 去 pywebview、新增 v0.2 用例；截图更新 | 待落盘 |

### 冒烟计划（串行，避免并发重任务）
1. `node --version` / `npm --version` / Electron 安装与 `npm run electron:dev`；`--test-js` 同步/异步返回值探测。
2. 真实 Electron：启动无白屏、runtime_info、get_state、六新路由/工具页；**新建项目必须上传原唱**；上传→自动分离→项目详情三阶段；工具页（分离 ephemeral、音色 convert_file、训练 files、混音 files）→ 导出→reveal/audio_file；设置/清理临时项目；1280×800；顶栏/窗口按钮（mac 红绿灯；win 用 mock/静态）。
3. 缺 Python：`MUSIC_COVER_PYTHON` 指向不存在 + 空 engines 目录（或临时 userData）→ 应用仍打开 → `runtime_info().python_found=false` → 引导可见；`run_setup` 路径（不实际全量重装；检查调用/日志/非交互）。
4. 打包产物：macOS app/dmg（或已解包 .app）启动；`app.getAppPath()`/userData 路径；图标；无 pywebview 依赖；退出后无残留 Python/UVR/Applio/端口。
5. 退出/单实例：运行 separate 中退出 → 子进程清理；双开 → 第二实例退出/聚焦；`.app.lock` 协调。
6. 安全探针：渲染进程 `window.require`/`process`/`ipcRenderer` 不可用；`window.musicCover` 仅白名单且冻结；尝试外部导航/`window.open` 被阻止；RPC 未知方法/`_manager`/路径越界（audio_file/convert_file/train files/export_mix files）被拒；`run_setup` 无参数注入。
7. 回归：v0.1 后端测试（state/import/convert/training/mixer/robustness）在 v0.2 下通过/更新（TASKS 8 项）。

## V2.2 契约预审发现（落盘前，已同步 lead/owner）

> 以下为读 `CONTRACT_V2.md` + 初期落盘（rpc_server/bridge/config）发现的**设计缺口/风险**，尽早提出避免返工。

| ID | 级别 | 状态 | owner | 问题 / 建议 |
|---|---|---|---|---|
| V2-01 | P1 | OPEN | infra+frontend+lead | **`pick_files()` 外部路径 vs workspace 校验断层**：`convert_file`/`train.files`/`export_mix.files` 要求路径 resolve 在 `WORKSPACE` 内，但原生 `pick_files()` 返回用户任意路径；渲染层无文件系统权限，唯一写入通道 `save_upload(base64)` 只接受 `File` 对象。若工具页用 `pick_files` 取文件再传后端 → 必被“路径无效”拒绝；若全部改用 `<input type=file>`+`save_upload`，大文件 base64 开销大且 `pick_files` 在工具页形同虚设。**建议**：Electron 主进程 `pick_files()` 将选中文件复制到 `<MUSIC_COVER_DATA>/uploads/picked_<id>/<原名>` 后返回 **workspace 内路径**（对新建项目 `import` 与 4 工具页统一可用；`save_upload` 仍服务拖拽）；或新增 `stage_file(path)` 原生/RPC。同时明确 `pick_folder()` 用途与返回路径是否在 workspace 内。需 lead/infra/frontend 尽快定口径。 |
| V2-02 | P1 | OPEN | lead+infra | **退出/关窗不遗留子进程（v0.1 R-03 应借 Electron 修复）**：`rpc_server` 在 stdin EOF 时仅 `executor.shutdown(wait=True)`，运行中的 separate/convert/train 子进程（`separation._run_uvr`/`rvc.run_applio` 用 `start_new_session=True`，逃逸 Python 进程组）会成为孤儿继续写 workspace/占 GPU；Electron 退出也未杀 Python。**建议**：① `backend/proc_registry.py`（或 jobs 内）登记活跃子进程组；separation/rvc 在 `register/unregister`；② RPC server 在 stdin EOF/SIGTERM 时先终止全部登记子进程组（POSIX `killpg(SIGKILL)`，Windows `taskkill /T /F`）再退出；③ Electron `before-quit`/`will-quit` 对 Python 子进程树做 SIGTERM→grace→SIGKILL（Win `taskkill /T /F`），并 `app.requestSingleInstanceLock()` 防双实例；④ 明确运行中关窗行为（确认/直接中断并清理，部分产物可留）。核查点：separate/train 运行中退出，`ps` 无 audio-separator/Applio/worker 残留；`.tmp_sep`/日志/断点状态可解释。 |
| V2-03 | P1 | WIP | lead+infra | **RPC 协议健壮性**：① 现 `sys.stdout = sys.stderr` 只拦 Python 层，C 扩展/lib 直写 fd 1 会污染协议；建议 `proto_fd = os.dup(1); os.dup2(2, 1)`，协议只往 `proto_fd` 写 UTF-8 bytes；② Windows 下 stdout 编码可能非 UTF-8 → 中文 error/JSON 乱码；须 `PYTHONUTF8=1/PYTHONIOENCODING=utf-8` 或二进制写协议；③ 非法 JSON 行当前静默丢弃（Electron 会挂起该请求）——建议记 stderr 并对可解析 id 回 error；④ Node 端：`readline` 大行、JSON.parse 异常只记日志并 reject 对应/全部 pending；child exit 时 reject 全部 pending 为可读错误；pending 超时策略（get_state/audio 可长，不设硬超时或 >120s）；⑤ `json.dumps` 遇 NaN 会输出非法 JSON（`allow_nan` 默认 True）→ Node JSON.parse 失败；建议 `_send` 用 `allow_nan=False` + 兜底或净化非有限浮点；⑥ 乱序响应按 `id` 匹配（已如此）✓、`_out_lock` ✓、allowlist（已显式集合，排除 `pick_files/reveal/open_workspace/_manager`）✓；⑦ `get_state` 首调引擎探测可能 1–3s，勿阻塞 Electron 窗口显示（异步/就绪前 loading）。 |
| V2-04 | P1 | WIP | lead+pipeline+frontend | **ephemeral 项目生命周期**：① `import ephemeral:true` 是否改 `active_project_id`？若改，首页/项目列表/当前项目会串入临时项目；建议 **ephemeral 不改 active**（或前端全部过滤含 active）；② `get_state` 返回全部项目（含 ephemeral）→ 前端所有统计/列表/最近项目/当前项目选择器必须过滤（QA 专项）；③ `cleanup_tool_projects`（已实现：跳过 active 项目、只删 ephemeral、返回 `{deleted}`）不清理 `WORKSPACE/tools/convert` 输出、`WORKSPACE/exports`、`uploads/` → 工具页反复使用后磁盘增长；建议明确清理范围（可选：一并清理无引用 tool 输出/空 uploads，或设置页分项清理+文档说明）；④ ephemeral 项目的 separate 结果/`stems/` 清理、`delete_stem`、`audio()` 可用；⑤ 直接访问 `#/projects/<ephemeral>` 行为（禁止/只读/正常）。 |
| V2-05 | P1 | OPEN | infra | **`.gitignore` 冲突**：现 `.gitignore:40` `/build/` 会忽略契约要求提交的 `build/icon.png/icns/ico`（实测 `git check-ignore build/icon.png` 命中）→ 打包图标/CI 缺失；且未忽略 electron-builder 输出 `dist/`（`dist/` 目前未被忽略，dmg/zip/app 不能入库；`*.zip` 已忽略、`*.dmg` 未忽略）。**建议**：`.gitignore` 增加 `!build/` + `build/*` 白名单（或移除 `/build/` 并忽略 build 中间物）、`/dist/`、`.electron-builder/`、`/release/`、`*.dmg`、`*.AppImage`；确认 `package-lock.json`、`.github/`、`electron/`、`build/icon.*`、`web/public/brand-icon.svg` 不被忽略；`node_modules/`、`web/node_modules/`、`workspace/`、`engines/`、`userData` 忽略。 |
| V2-06 | P1 | OPEN | lead+rvc | **`convert_file` 加入 HEAVY_TASKS**：`jobs.HEAVY_TASKS` 目前仅 `{separate, convert, train, preview_checkpoints}`；工具页 `convert_file` 若不进 HEAVY，会与训练/转换并行 → MPS 并发卡死（v0.1 R-35/R-39 实测）与 OOM。请把 `convert_file` 纳入 HEAVY；`active_for_model` 按 `params.model_id` 已覆盖（核验）；`export_mix files` 保持轻量可与推理并行（记录峰值）。另 `train files` 走 train → 已 HEAVY ✓。 |
| V2-07 | P1 | OPEN | infra+scripts+lead | **`run_setup` 非交互与完成后恢复**：① setup 脚本被 Electron spawn 时无 TTY，不能出现 `read`/暂停/交互确认（`pause_on_error` 等须 `--yes`/`MUSIC_COVER_NONINTERACTIVE=1`/stdin=ignore 下跳过）；否则 `setup_status` 永久 running；② 日志 UTF-8、去 ANSI、tail 限长；失败 exit code→error、可重试幂等；③ 安装完成（或 RPC 未启动时）主进程需**重新探测 Python 并惰性启动 RPC**（或前端提示重启），否则首启缺 Python 安装完仍不能用；`runtime_info` 应反映最新；④ `--engines-dir`/`MUSIC_COVER_ENGINES_DIR` 含空格/中文路径（mac/Windows 引号）与 Windows PowerShell `-ExecutionPolicy Bypass -File`；⑤ 并发点 `run_setup` 防重入；Electron 退出时 setup 子进程处理（终止/保留说明）。 |
| V2-08 | P1 | WIP | infra+lead | **打包版模型目录归属**：`engines_dir=<userData>/engines`（venv+Applio），但 UVR 模型/多人声/RVC 预训练/用户 RVC 模型落点未写明；`config._dir_candidates` 当前 bases=`APP_DIR/engines, APP_DIR.parent, WORKSPACE`（不含 `engines_dir()`），若 setup 把 UVR 模型放 `engines_dir/models/uvr` 会探测不到。**建议统一**：models 一律在 `<MUSIC_COVER_DATA>/models/{uvr,rvc,diarization}`（`ensure_workspace` 已建 `models/uvr`；`resolve_settings` 默认 `WORKSPACE/models/*`）；`setup --with-models`/`download_models.py` 写入 workspace models；`rvc` 预训练仍在 `engines_dir/Applio/rvc/models`（Applio 自带）；`uvr_models_dir`/`rvc_models_dir` 写 settings 或自动探测一致；docs/ELECTRON.md/INSTALL/settings 显示一致。并在打包版实测探测结果。 |
| V2-09 | P2 | OPEN | lead | **bridge 新方法细节**：① `audio_file` 契约写 `→ ... | null`，实现缺文件/路径越界/非音频均抛 `RuntimeError`（`null` 不会返回）——统一契约（推荐“错误抛异常、成功返回 payload；仅无数据返回 null”）或实现；② `_workspace_path` 用 `base not in p.parents`，Windows 大小写/盘符需 `os.path.normcase` 后再比；③ `audio_file` 缺文件报“音频文件不存在”，路径越界报“路径无效：只能访问工作区内的文件”（中文可读 ✓）；④ `cleanup_tool_projects` 已跳过运行中项目 ✓；若 active 指向 ephemeral 由 `store.delete_project` 清空 ✓；⑤ `get_project` 对非法/不存在返回 None ✓；⑥ `get_state` 含 ephemeral 后 payload 随临时项目增长（前端及时清理）；⑦ `app_version()` 仍 `0.1.0` → 需 `0.2.0`（package.json/关于/文档一致）。 |
| V2-10 | P1 | OPEN | infra+lead | **Electron 安全基线**（main/preload 落盘后逐项核验）：`webPreferences`: `contextIsolation:true`、`nodeIntegration:false`、`sandbox:true`（preload 仅用 `contextBridge`/`ipcRenderer`）、`webSecurity:true`、`allowRunningInsecureContent:false`、`webviewTag:false`；`preload` 仅暴露 `window.musicCover` 白名单并 `Object.freeze`（不暴露 `ipcRenderer`/`require`/`process`/`shell`）；`setWindowOpenHandler(() => ({action:'deny'}))`；`will-navigate` 仅允许本应用 `file://.../index.html`（含 hash）并阻止一切外部 URL；`will-attach-webview` 拒绝；`session.setPermissionRequestHandler` 拒绝；`ipcMain.handle('rpc')` 校验 sender 来源 + method ∈ 白名单 + args 数组；native 方法参数校验（`reveal`/`open_workspace` 限 workspace 或已存在路径；`run_setup` 无任意命令/参数；`pick_files` filters 固定）；建议 CSP（`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob: data:; connect-src 'none'`）；`--test-js/--headless` 仅 CLI、不经 IPC 暴露；生产可关 devtools。 |
| V2-11 | P2 | OPEN | lead+infra+pm | **清理/版本/文档**：删除 `backend/main.py`、`requirements.txt` 移除 pywebview、旧 pywebview 启动脚本/`tests/ui_smoke.py`+`ui_probe.js`/`scripts/dev_run_macos.sh` pywebview 逻辑、`backend/bridge.py` 头部注释；`app_version`/package.json `0.2.0`；文档清除 pywebview/六页签/素材库/RVC 音色/42001/“无需端口”等 v0.1 残留（历史说明除外）；新增 `docs/ELECTRON.md`、打包/首启/路径/Windows 声明；QA_REPORT v0.2；旧 v0.1 截图替换/归档；`CONTRACT.md` 标注 v0.1 归档。 |
| V2-12 | P2 | OPEN | infra+devmgr | **打包/启动/自动化验证**：`electron:dev` 依赖 `web/dist`（需先 `npm run build:web` 或脚本自动构建）；`--test-js` 输出格式与 Promise 行为需与 QA 对齐（`webContents.executeJavaScript` 对 async/Promise 的解析、`--test-wait`、`--headless` 实现方式）；electron-builder `files` 仅含 `electron/backend/web/dist/scripts/package.json` 等、`asar:false`、图标、mac dmg+zip/win nsis+zip；dev 与 packaged 的 userData/workspace/engines 隔离（dev 用 repo/workspace，packaged 用 userData）；单实例锁 `app.requestSingleInstanceLock()` 与 `.app.lock`；Windows 自绘按钮/路径/`taskkill /T`/NSIS；Linux 未验证声明；GitHub Actions `npm ci`（根+web）、build web、electron-builder、artifact；本机打包 `.app`/dmg 启动与图标/Dock 实测。 |
| V2-13 | P2 | OPEN | frontend | **前端核对清单**（落盘后逐项）：新路由 `#/`、`#/projects`、`#/projects/new`、`#/projects/:id`、`#/tools/{separate,voice,train,mixer}`、`#/settings` + 未知路由回退；侧边栏工作区/工具/设置；顶栏（mac 红绿灯留白 ~78px、非 mac 自绘按钮仅 win32/linux、品牌 `brand-icon.svg`、面包屑：项目页含歌名+阶段、工具页工具名、首页/项目列表框、`新建项目` 仅首页/项目列表、任务中心角标+浮层、引擎胶囊、drag/no-drag、52–56px 高）；新建项目必传原唱（未选禁用+提示、拖拽/选择文件、NCM 元数据回填、默认选项、自动分离、导入失败中文、跳转 `#/projects/<id>`）；项目详情三阶段（分离确认清旧轨含 converted/进度/分轨；音色多选源+模型+保存点试听/缺试听补生成/设为当前/参数/转换/结果；混音内嵌项目混音台+互斥默认/导出/reveal；无模型引导 `#/tools/train?from=&stems=`）；4 独立工具（分离 ephemeral+重分离+清空；音色转换上传→convert_file→试听/reveal+模型/保存点试听入口；训练多文件上传+`?from` 预选+模型列表试听/设为当前/删除；混音 files 模式多文件→增益/声像/静音/独奏/移除/主音量/播放/跳转/导出 WAV/MP3/reveal）；ephemeral 全站过滤（项目列表/首页统计/最近项目/当前项目/选择器）；`runtime_info()` 优先于 `get_state`，Python 缺失显示引导（安装命令+`run_setup`+`setup_status`）不白屏；`window.musicCover` 平台判断（非 UA）；无 pywebview/mock 生产隔离；1280×800；空/错/加载状态；版权/并发风险提示；incomplete 徽标（可选）。 |
| V2-14 | P2 | OPEN | qa+lead | **测试/QA 更新**：`tests/test_state.py` `EXPECTED_TASKS` 加 `convert_file`（8 项：import/separate/convert/convert_file/preview_checkpoints/train/export_mix/download_deps）；新增 ephemeral import/get_state 含/cleanup（跳过运行中、只删 ephemeral、active 清理）、`export_mix files`（越界/增益/静音/mp3/rel/tracks+files 冲突）、`convert_file`（成功/越界/坏模型/坏 ckpt/输出路径/结果字段）、`train files`（与 sources 混用/越界）、`audio_file`（workspace 内/越界/缺文件）、`get_project`；移除 pywebview 测试；Electron `--test-js` UI 自动化（新路由/新建必传原唱/三阶段/4 工具/顶栏/1280×800/缺 Python 引导/run_setup 调用）；打包产物启动；退出子进程清理；单实例；Windows 静态；截图更新为 v0.2；`docs/QA_REPORT.md` v0.2 章节。 |
| V2-15 | P1 | OPEN | rvc+frontend | **【新增需求】RVC 模型导入 `import_model`（CONTRACT_V2 §5/§6.5；task-16/17）审查清单**：① 路径：`paths`(1+ .pth)、`index_path`、`reference_path` 全部 resolve 且在 WORKSPACE 内（`..`/外部绝对/软链/目录/非 .pth/.index 拒绝，中文可读）；② pth 校验：每个必须通过 `is_valid_checkpoint_file`；**必须拒绝 `G_*`/`D_*`**（训练断点不是推理模型，不能“复制了却不显示”），坏/截断 pth 报“不是有效的 RVC 模型”；③ 名称：空→首个 pth 文件名去扩展名并去常见 `_e_...s` 后缀；走 `validate_model_name`（非法字符/长度/`.`/保留名/`G_`/`D_`）；同名模型目录已存在→“模型已存在”（不覆盖）；与已存在模型/state 冲突；多 pth 重名加后缀；④ 原子性：先全部校验→复制到临时目录→rename；任一步失败清理临时/不残留半成品/不写 state；并发同名导入保护；⑤ 文件：pth 按原名复制（保留文件名）；index 保留文件名且 `index_rel` 识别（可用 `_find_index_rel`）；`reference_path` 建议转码为 `<model>/reference.wav`（或保证 `resolve_preview_reference`/`_prepare_reference_audio` 能处理非 wav 扩展名）；`source="imported"` 写入 state；⑥ **扫描器兼容任意推理 pth**：`scan_checkpoints` 收非 `G_/D_` 且 `is_valid_checkpoint_file` 的任意 `.pth`；保留 `*_e_*s.pth` 旧 label；其它用文件名主干；checkpoint id 稳定；`incomplete=false`；设置合理默认采样率/f0（40k/rmvpe）；⑦ `preview_checkpoints` 支持 `path`（workspace 内，与 project_id/stem_id 互斥且优先；校验/错误/参考保存）；有参考音频时导入后自动生成或由前端链式调用（明确谁生成、是否进 HEAVY_TASKS/串行；避免 MPS 并发）；⑧ `TASKS` 增 `import_model`（9 项，同步 state/QA/CONTRACT/文档）；`import_model` 是否进 HEAVY_TASKS（若内部调用推理/生成试听则必须）；⑨ 导入后模型可 `convert`/`convert_file`（含 index、active checkpoint、任意 pth 文件名）；可 `delete_model`/设为当前/重命名（无）；同名导入失败不破坏已有模型；⑩ UI：三入口（训练页模型列表、音色转换页、项目详情音色阶段）→ 弹窗（模型名可选、.pth 必选可多选用 `pick_files("model")`、.index 可选、参考音频可选、说明会复制到工作区、提交按钮禁用/加载、进度/轮询、成功刷新+选中新模型+提示、失败 toast 可读、可重复导入/关闭、空选择校验）；导入模型出现在模型下拉/保存点试听/设为当前/删除；⑪ 测试：rvc 单测/真实导入（用 test01 pth 复制改名 + 伪造 index/参考音频/坏 pth/G_ 前缀/同名/越界/软链/多 pth/空）+ convert_file 用导入模型；QA 用例 + Electron UI 弹窗流程 + mock；文档（README/QUICKSTART/PRODUCT/ACCEPTANCE/QA_REPORT/§6.5 三入口）同步。 |
| V2-16 | P1 | WIP | lead | **RPC 大 payload 写完整性**：`rpc_server._send` 用单次 `os.write(_PROTO_FD, data)`；对多 MB 的 audio/checkpoint_audio 结果，POSIX `write` 可能短写（>PIPE_BUF、被信号中断/部分读）→ JSON 行截断 → Electron JSON.parse 失败/请求挂起。建议循环写：`mv=memoryview(data); while mv: n=os.write(fd, mv); mv=mv[n:]`（处理短写/InterruptedError）；并实测 3–5 分钟音频经 RPC `audio_file` 返回完整（b64 解码长度/mp3 头/peaks 数量）。目前 test_v02_rpc 仅用 12–15s 小素材（约百 KB 级）。 |
| V2-17 | P2 | FIXED（待 Electron 宽限复核） | lead+infra | **Windows 退出清理的 psutil 依赖**：requirements 已加 `psutil>=5.9,<8` ✓；**Electron 宽限仍 1500ms（`terminateRpc`/`terminateSetup`），与 rpc_server 1.5s 子进程树清理竞争**——建议 `terminateRpc` 宽限 ≥3000ms（rpc_server SIGTERM→1.5s→SIGKILL；否则 Python 被 SIGKILL 后其 `start_new_session` 子进程可能成孤儿）；`terminateSetup` 可 2000ms。 |
| V2-18 | P1 | OPEN | infra+frontend | **web 锁文件与 `npm ci` 不一致**：`web/` 只有 `bun.lock`、无 `package-lock.json`，但根 `package.json` 的 `install:web` 为 `npm --prefix web ci`（无 lock 会失败），CONTRACT_V2 写 CI `npm ci/build web`。请统一：① web 生成并提交 `package-lock.json`（npm 10 可用）并保留/删除 bun.lock；或 ② 根/CI 改用 `bun install --frozen-lockfile` + `bun run build`（CI setup-bun），并同步 README/INSTALL/CI/`install:web`。`web/package.json` version 仍 `0.1.0`→建议 `0.2.0`；`docs/INSTALL.md` 进包但 `docs/ELECTRON.md` 未进 `build.files`（打包内链接可能失效，注意）。 |
| V2-19 | P1 | OPEN | lead+rvc | **`import_model` 不在 `HEAVY_TASKS`**：rvc 实现中 `import_model` 带参考音频时会**自动 `make_previews`（Applio `core.py infer`，MPS）**；`jobs.HEAVY_TASKS` 仍 `{separate,convert,convert_file,train,preview_checkpoints}` → 与训练/转换/分离并发 → MPS 卡死（R-35/R-39）风险。请把 `import_model` 加入 `HEAVY_TASKS`（或让前端链式 `preview_checkpoints` 且 import_model 不跑推理）；另 `active_for_model` 只匹配 `train`（按 name）或 `params.model_id` → `import_model` 的 `params.name` 不被保护，`delete_model` 可在导入中删目录；建议 `params.model_id` 传 name 或 `active_for_model` 兼容 `import_model` 的 `name`。 |
| V2-20 | P2 | OPEN | rvc | **旧 state 的 `source` 兼容**：`_build_model` 对缺失 `source` 的目录现默认 `"imported"`；v0.1 训练写入的 state 条目（含 `incomplete:true`）**没有 `source` 字段** → 升级用户旧模型显示“已导入”，且 `_check_new_model` 仅 `entry.get("source")=="trained" and incomplete` 才允许同名重训 → 旧 v0.1 未完成模型无法同名重训（与原行为回退）。建议：无 `source` 但 state 条目非空（有 `checkpoints`/`params`/`incomplete`）视为 `"trained"`；无 state 的裸目录（如外部 test01）仍 `"imported"`；并加迁移用例（旧 state 无 source + incomplete → 可重训）。 |
| V2-21 | P2 | OPEN | rvc | **`import_model` 边界**：① 直接 `target.mkdir()` 后复制、随后 `patch_state`、再生成试听 → 异常会回滚（✓），但**进程被杀**在复制中/生成试听中会留半成品目录（无 state 时 `_build_model` 默认 imported、可能被列出；有 state 时无 preview）→ 建议临时目录+rename 或写 `incomplete` 标记；② 并发同名导入第二个 `mkdir(exist_ok=False)` 抛 `FileExistsError`（英文 `[Errno 17] File exists`）→ 应捕获为“模型已存在”；③ `G_/D_` 前缀检查大小写敏感（`g_*`/`d_*` 会当普通推理 pth）；④ `import_model` 需 `require_rvc_env`（即使仅复制 pth 无参考音频）——环境缺失时无法导入；可接受但文档注明；⑤ `preview_error` 时任务仍 done（模型保留）→ UI 需提示“已导入但试听生成失败”，QA 覆盖；⑥ `make_previews` 自动生成 12s 参考；`reference.wav` 转码 ✓。 |
| V2-22 | P2 | OPEN | infra | **CLI/QA 钩子细节**：① `--print-runtime`/`--app-version`/`--test-js` 在已有实例持有单实例锁时（同 userData）会 `app.quit()` 静默退出（无输出/exit 0）——QA 脚本应传 `--allow-multiple-instances` 或独立 `--user-data-dir`；建议文档/脚本注明，或 `--print-runtime` 等只读模式绕过单实例锁；② `mc:bootstrap` 的 trusted 判断依赖 `event.sender.getURL()`；preload 阶段若 URL 尚为空/about:blank → 返回 `qa:false`/空 versions → `__musicCoverQA` 不挂载、QA 截图不可用；需实测；若复现，允许 `event.sender===win.webContents` 且窗口初始加载中；③ `--setup-args`/`MUSIC_COVER_SETUP_ARGS` 仅 CLI/env（无 IPC 注入），可考虑仅 QA_MODE 生效并文档标注；④ `--python` 显式坏路径会回退自动探测（`--no-python` 才强制缺失）；⑤ `stagePickedFiles` 中途失败会留已复制的前序文件（小泄漏，可清理）；⑥ `isAppUrl` 未校验 host（`file://host/...` 理论绕过；建议 host 必须空/localhost）；⑦ `child.stdin` 无 `error` 监听（子进程崩溃瞬间写入可能触发未处理 error；虽 uncaughtException 兜底记录）；⑧ `settings`/`data` 路径含中文/空格需实测。 |
| V2-23 | P1 | OPEN | frontend | **【用户新反馈】Logic Pro 风格视觉重做（CONTRACT_V2 §6 21:07 重写）**：① 去除所有多彩渐变/玻璃拟态：`linear-gradient`/`radial-gradient` 不得作主背景/按钮底（允许的极少数如电平条/进度条需逐项确认）、`backdrop-filter: blur()` 清零、发光阴影/霓虹/大装饰图形去除、`transform: scale()` 装饰去除；单一 Logic 蓝 `#4DA3FF` 强调；中性深灰表面 `#1C1C1E/#232326/#2A2A2D/#303034/#3A3A3D`、文字 `#EDEDED/#C7C7CC/#98989D/#6E6E73`；成功/警告/错误仅 `#4CD964/#FFB300/#FF453A`；圆角 6–10px。② 顶栏 44–48px 实色 `#2A2A2D`、底 1px `#3A3A3D`、品牌 13–14px 中等字重（无渐变字）、面包屑 12px、蓝色小按钮（非渐变）、任务中心小角标、引擎状态绿/黄点、非 mac 细线窗口按钮、逻辑分区；mac 红绿灯留白。③ 混音台改**通道条**：每轨一列（轨道名/颜色点、M/S 小按钮 Logic 式、声像小条、竖直推子 fader + 电平条、波形/信息区）、主输出通道条（Master）、transport 播放控制条（深灰底/小按钮/等宽数字）；波形 Logic 蓝/灰、背景 `#1F1F21`、播放头白/蓝细线；保留全部既有功能（音量/声像/静音/独奏/主音量/播放/跳转/导出/reveal/互斥提示）。④ 首页去大号渐变 hero；新建/项目详情/工具页面板式布局；图标细线 1.5px 同色系（减少彩色 emoji）；动效仅 120–180ms 颜色/亮度。⑤ 逐项 grep 复核（见 V2-S6 基线）与目视截图验收；1280×800 无横向滚动；保留 v0.1/v0.2 功能与 QA 选择器（或同步更新 QA 脚本）。⑥ 文档/截图同步到 Logic 风格（PRODUCT/UI_NOTES/QA_REPORT/screenshots；禁止再写“渐变/玻璃/紫青”）。 |
| V2-24 | P1 | OPEN | frontend+infra | **【用户新反馈】字体模糊修复（CONTRACT_V2 §6.2）**：① 字体栈 `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Helvetica Neue", "Segoe UI", "Microsoft YaHei", sans-serif`；数字 `tabular-nums`；等宽 `"SF Mono", ui-monospace, Menlo, Consolas`；② 字号：正文 12.5–13.5px、**最小 11px**（禁止 10–10.5px 正文/标签）；面板标题 14–16px；页面标题 22–26px；工具栏 12px；按钮 12.5–13px；行高 1.4–1.5；③ **移除** `-webkit-font-smoothing: antialiased` 与 `text-rendering: optimizeLegibility`（暗底小字会发虚），用默认 auto；④ html/body/#app/文字祖先禁止 `transform/scale/zoom/filter/backdrop-filter/will-change`（包括居中 `translate(-50%,-50%)` 若含文字、`translateZ(0)`、`will-change: transform`、`opacity` 动画残影）；⑤ Electron：`webPreferences.zoomFactor:1`、`did-finish-load` 后 `webContents.setZoomFactor(1)`、拦截 Cmd/Ctrl + `+/-/0`（固定 100% 或仅重置 1）、禁 pinch zoom（`setVisualZoomLevelLimits(1,1)`）、不强制 deviceScaleFactor；`<meta name="viewport" content="width=device-width, initial-scale=1">`；⑥ 实测：Electron 内 `window.devicePixelRatio`、`webFrame.getZoomFactor()`=1、读取 computed font-size 最小值≥11px、无 computed transform/zoom/filter 于 `html/body/#app/main` 及文字节点祖先；截图目视文字清晰；1280×800 无横向滚动；⑦ 可能诱因排查：`filter: drop-shadow`、`opacity<1` 于容器、`backdrop-filter`、`transform: translate3d`、`will-change`、`zoom`、`text-rendering`、非整数缩放/`--force-device-scale-factor`、CSS `scale` 动画、`-webkit-text-stroke`、`text-shadow`。 |
| V2-25 | P2 | OPEN | infra+frontend | **图标重做（CONTRACT_V2 §6.6）**：深石墨 squircle（#1C1C1E→#2A2A2D 轻微层次或纯石墨）+ 银白/浅灰声波或音符 + Logic 蓝细线/高光；禁紫青大渐变/发光星芒；1024×1024 透明外缘、mac squircle、32/64px 清晰；重新生成 `build/icon.png|icns|ico` 与 `web/public/brand-icon.svg`（同一 mark），`build/icon.svg`/`build/brand-icon.svg`/`scripts/build_icons.mjs` 同步；顶栏/侧边栏 `BrandMark`/`AppIcon` 用新 mark；Dock/任务栏/窗口图标/关于页一致；旧多彩 svg/预览图清理；目视至少 1 次（大图+32px 缩放）并附截图/预览。 |
| V2-26 | P2 | OPEN | qa+pm+lead | **视觉改版后的测试/文档/截图同步**：QA `ui_electron.py`/`electron_probe.js` 选择器若因通道条/顶栏改版变化需更新（不能只跑旧断言）；视觉验收项（grep 无渐变/毛玻璃、字号≥11px、zoom=1、无 transform 模糊诱因、1280×800 无横向滚动、通道条/transport/顶栏布局 DOM 断言）；截图全部重拍（新 Logic 风格主页/项目/新建/详情三阶段/工具/混音通道条/设置/首启/缺 Python/打包）；`docs/QA_REPORT` v0.2 记录视觉验收结果；PRODUCT/UI_NOTES/README/ACCEPTANCE/CONTRACT_V2 描述与截图一致（无“渐变/玻璃/紫青”残留）；旧 v0.1/旧 v0.2 多彩截图归档或删除。 |

### V2.3 冒烟与复核记录（进行中）
| # | 项目 | 结果 | 证据 |
|---|---|---|---|
| V2-S1 | 契约/初版后端预审（20:45–20:58） | 完成 | 读 CONTRACT_V2、rpc_server、bridge/config/jobs/separation/mixer 初版；预审发现 V2-01～V2-14 已同步 lead/各 owner；lead 已裁决 V2-01 主进程 staging、V2-02 rpc_server 树清理、V2-04 ephemeral 不改 active、V2-06 HEAVY 加 convert_file、V2-08 模型目录；infra 已改 `.gitignore`（`/release/`/`/dist/`/`*.dmg`，去掉 `/build/`） |
| V2-S2 | QA `tests/test_v02_rpc.py` 独立复跑（20:49–20:52，隔离 QA root `/tmp/music-cover-qa/devmgr-rpc`） | **6/6 OK（194.9s）** | 协议：ping/get_state/jobs、错误 `{ok:false,error}`、未知/原生方法拒绝、畸形 JSON 容忍（回 error）；`separate` 运行中并发 RPC 读延迟 max **0.06s**（job 123.7s）；`audio_file` 越界/软链/缺文件/空路径全部中文拒绝；`get_project`/`cleanup_tool_projects`（`deleted=2, while-running=0, after-done=1`）；`MUSIC_COVER_ENGINES_DIR` 布局探测（uvr/rvc true，models=[test01]）；stderr 日志仅非协议行。**注**：test_03 的 15s UVR 用时 123.7s（当时机器有并发负载）；test_06 在 dev 仓下 uvr_models 仍探到 `../models/uvr`（打包布局会落 `WORKSPACE/models/uvr`，需打包实测确认） |
| V2-S3 | `rpc_server.py` 更新复核（20:48） | 通过（余 V2-16/17） | fd 级隔离（dup fd1→协议、dup2(2,1)）、UTF-8 reconfigure、`allow_nan=False` 兜底、非法 JSON 回 error、SIGTERM/SIGINT/SIGHUP + stdin EOF 后 `kill_descendants`（ps 树；SIGTERM→1.5s→SIGKILL）、allowlist 17 方法（无 pick_files/reveal/open_workspace/_manager）均核验；**仍缺 os.write 循环（V2-16）**；Windows psutil（V2-17） |
| V2-S4 | pipeline 非 UVR 回归（20:54，我独立复跑当前代码） | **187 passed / 7 skipped / 0 failed（7.2s）** | `tests/test_pipeline.py --skip-uvr`；随后 pipeline 加固 active 后自测 191 passed（我复跑需再确认）；`separation.py` ephemeral 分支已不调 `set_active_project`（L490-505 核对 ✓），仅返回当前真实 active 或 None；`jobs.HEAVY_TASKS` 已含 convert_file；`requirements.txt` 已含 psutil、去 pywebview |
| V2-S5 | Electron 静态审阅（`electron/preload.js`、`electron/main.js` 20:53 版、`package.json`、`.gitignore`、`requirements.txt`） | 基本通过；待运行验证 + 若干 P2 | preload：冻结白名单 17 后端+11 原生、`{ok,result|error}`→Error、无 ipcRenderer/require/process/shell、`__musicCoverQA` 仅 QA 模式；main：`contextIsolation:true/nodeIntegration:false/sandbox:true/webSecurity:true/webviewTag:false/allowRunningInsecureContent:false`、`setWindowOpenHandler`（仅 http/https 交系统浏览器，其余 deny）、`will-navigate`/`will-redirect` 仅本应用 file URL、`will-attach-webview` 拒绝、权限全拒、IPC sender+method 白名单+args 校验、`reveal` 限 workspace/engines、`pick_files` staging 到 `uploads/picked_*`、`run_setup` 无参（`--yes`/NONINTERACTIVE/stdin ignore/终止 RPC 后装/清探测缓存/惰性重启）、单实例+第二实例聚焦、`window-all-closed`→quit（mac 也关窗即退）、`before-quit`→terminateSetup+terminateRpc→exit、`--test-js/--headless/--print-runtime/--no-python/--qa/--allow-multiple-instances` QA 钩子、`devTools` 生产关闭、菜单最小化、`--print-runtime`/DIST 缺失 exit 3；**开放项见 V2-16/17/22**（os.write 循环、宽限 1500ms、bootstrap 信任/单实例 CLI 互斥、isAppUrl host、stdin error、--setup-args gating） |
| V2-S6 | 视觉改版前基线 grep（21:08，`web/src`） | 需重做 | `linear-gradient` 70 处、`backdrop-filter` 23 处、`radial-gradient` 8 处、`transform: scale` 5 处、`text-rendering` 1 处（`-webkit-font-smoothing` 0、`translateZ` 0、`will-change` 0、`zoom:` 0）→ 改版后复测应：gradient/backdrop-filter 仅允许极少数功能性用法（如电平/进度条、头像/图标内嵌纹理；需逐条列出）；scale 装饰=0；`text-rendering` 0；`-webkit-font-smoothing` 0；`transform/zoom/filter/will-change` 不在 html/body/#app/文字祖先。 |
| V2-S7 | 真实 Electron 冒烟批 1（21:00–21:20，二进制直启+清 `ELECTRON_RUN_AS_NODE`；隔离 dirs） | 通过 | ① 大 payload：`audio_file` 279.6s 歌 → RPC 8.95MB b64（2.74s；缓存 0.04s）→ Electron IPC 完整往返（解码 6.71MB、ID3、peaks 1500、2.88s）→ V2-16 验证通过；② 单实例：第二实例 0.3s 退出 rc=0 无输出、第一实例继续返回结果；③ 安全探针：renderer 无 require/process/ipcRenderer/module/Buffer/electron；`musicCover`/api 冻结；`window.open(file:/data:)` 均拒（null）；`__musicCoverQA.shot` 在 `--qa` 下可用（bootstrap 信任 OK）；versions={electron 45.8.2, chrome 156, node 24.24, app 0.2.0}；④ `--print-runtime`：python=engines/app-venv/bin/python、app_dir/data_dir/engines_dir/setup_script 正确；`npm run electron:dev`（launch_electron.mjs）正常；⑤ **退出清理（V2-02）**：separate running（UVR 加载模型）时 test-js 结束→Electron 退出：1s/3s 后无 audio-separator/rpc_server 残留；**RPC stdin EOF**（模拟崩溃）→0.5s 内 rpc_server rc=0 且子进程 audio-separator 清零、无项目残留；⑥ `api.import_model` 假方法问题已由 lead 采纳移除（白名单回到 28）；⑦ `ELECTRON_RUN_AS_NODE=1`（DSH 环境）导致 `node_modules/.bin/electron` 当 Node 跑（v24.24.0）→ QA 需清 env 或走 launch_electron；`--print-runtime` 遇已有实例持锁会静默退出（测试传 `--allow-multiple-instances` 或独立 userData）。 |

### V2.3b 冒烟与复核记录（第二批，21:00–21:40）
| # | 项目 | 结果 | 证据 |
|---|---|---|---|
| V2-S8 | Logic 风格/清晰度客观审计（21:06 dist 首轮 + 21:08/21:13 复测；隔离 dirs；我自写 JS） | 通过（改版后） | `web/src` grep：`backdrop-filter` 0、`radial-gradient` 0、`transform: scale` 0、`text-rendering` 0、`-webkit-font-smoothing` 0、`linear-gradient` **1**（`main.css:666` 进度条填充，唯一功能性，UI_NOTES 已注明）；`--accent:#4da3ff`；`--topbar-h:46px`；「新建项目」按钮 `background-image:none` + `rgb(77,163,255)` 纯色。Electron 内 computed（8 路由）：`html/body/#app/main` 的 transform=none/zoom=1/filter=none/backdropFilter=none/willChange=auto/textRendering=auto/webkitFontSmoothing=auto；含直接文字元素中 **transform/filter/backdrop 命中 0、<11px 命中 0**；最小字号=11px（`tb-brand-sub`）；8 路由 title/heading 正常（首页/项目/新建项目/分离台/音色转换/人声训练/混音台/设置）；1440 下 `scrollWidth==innerWidth` 无横向滚动；QA display 95/95（含 1280×800 min font≥11 与无横向滚动）。 |
| V2-S9 | 首启缺 Python 实测（我独立：dev 21:08 dist + 打包 21:13 app，`--no-python` 隔离 dirs） | 通过 | `runtime_info().python_found=false`；`get_state`/`audio_file` reject 可读（“未找到 Python 运行环境…scripts/setup_macos.sh”）；页面显示「运行环境尚未就绪 / 未检测到 Python / 首次启动引导 / 前往设置安装 / 复制目录 / 手动安装命令」；无白屏、无 JS 错误；截图 `/tmp/mc-devmgr-ui3/fr/.../logic-firstrun.png`（dev）与 `/tmp/mc-pkg-smoke/fr/.../packaged-firstrun.png`（打包）；QA firstrun **13/13 PASS**。 |
| V2-S10 | 打包产物实测（`.app` 21:13 重建；`release/`：app 261MB、dmg 126.4MB、zip 129MB） | 通过 | Info.plist：icon.icns / `com.naiteiy.musiccover` / 0.2.0；`Resources/app` 含 backend/build/docs/electron/package.json/requirements/scripts/web/dist，**不含** tests/workspace/engines/node_modules；打包 app 内 dist 与仓库一致（21:13 `DqFr5D9I`/`Bw2FAmVa`）；打包 + `--engines-dir repo/engines`：Logic 首页、python_found=true、get_state tasks=9、zoom=1；打包 `--no-python` 首启引导正常；QA packaged **85 checks 0 fails**、dmg mount/codesign 信息、`packaged:firstrun_nopy`/`real_env` rc0；dmg 未签名（ad-hoc/无公证）已在 README/INSTALL 声明。 |
| V2-S11 | `run_setup`/`setup_status` 非交互 E2E（我独立；`--setup-args "--skip-app --skip-uvr --skip-applio"`，隔离 dirs） | 通过（跳过重型安装） | `setup_status` idle→running→**done**（~94s，其中 uv 下载 ~90s）；`run_setup` 返回 `{started:true}`；并发二次调用 `{started:false,message:'运行环境安装已在进行中…'}`；tail 2301 字；`userData/logs/setup.log` 写入；`workspace/settings.json` 写入 `models/uvr`、`models/rvc`、uvr/rvc 路径；stdin=ignore 全程无交互挂起；脚本结束 code=0；Electron 保持运行返回结果；`runtime_info` 在 `--no-python` 下仍 false（正常）；未执行完整 10–40 分钟安装（见 V2-29）。 |
| V2-S12 | RVC 模型导入独立验证 | 通过 | QA `test_v02_import_model.py`：**4/4 OK**（rvc 58.7s；我独立 56.6s，隔离 root）：自动试听/`auto_preview:false`+链式/`convert_file` 用导入模型/`preview_checkpoints(path)`/同名与名称规则（`../`、`G_evil`、`D_evil`、`.pth` 后缀、保留名）/坏/截断/非 pth/G_ 文件/缺失/空/路径矩阵（含软链越界）全过；rvc `test_11` 修 `res5` 测试 bug 后 **5/5 PASS 86.2s**（`/tmp/rvc_v2_final.log`；full 538.9s 其余 10 项此前 PASS）；`_build_model` 旧 state 兼容：旧 incomplete→trained 可重训、裸目录/test01→imported。 |
| V2-S13 | 静态/回归自测（我独立） | 部分通过（余 QA 测试同步） | `tests/test_state.py` 5/5；`tests/test_scripts.py`（QA 重写）8/8；`tests/test_pipeline.py --skip-uvr` 191 passed/7 skipped/0 failed（8.2s）；`tests/test_v02_rpc.py` 6/6（早前 194.9s）；`test_v02_import_model` 4/4；`tests/test_packaging.py` 静态 7 项：**3 通过 / 4 失败均为 QA 测试自身待同步**（test_02 NATIVE_METHODS 正则把 `PICK_FILTERS` 键算入 14≠11；test_03 `main.js:279` 注释含 pywebview；test_06 workflow 用 `run_electron_builder.mjs` 无字面 electron-builder；test_07 README 已由 PM 去 pywebview，旧版 INSTALL/UI_NOTES 仍待/已更新）——已通知 QA 修；`v02_backend` 旧日志 1 fail 为断言 8 任务（现应 9，需更新）。 |
| V2-S14 | QA Electron 自动化结果（我核对 `ui_electron_report.json` 21:14 版） | probe/display/firstrun/packaged 通过；flow 重跑中 | probe：**60+ checks 0 fails**（含 28 API 键、import_model 非 API、安全探针、audio_file 越界、window.open(file:/data:) 拒、external will-navigate 拦、zoomFactor=1、快捷键 blocked 3 后仍 1、viewport 不变、Logic computed/grep、minFont 11、8 路由+项目三阶段+面包屑+topbar 78px 留白/drag、`__musicCoverQA.info()`/shot）；display：**95/95**（含 1280×800、截图 01–11/14/17 等）；firstrun：13/13；packaged：85/85；desktop：截图；**flow 首跑 21:13:26 因父进程退出（EPIPE）中断**（非产品失败；数据只到「新建→15s 已分离」），QA 21:14 已单独重跑（进行中）——最终以 QA 报告与 flow 结果为准。 |
| V2-S15 | 视觉/图标目视（我读图） | 通过 | 首页、新建项目、首启引导、混音台通道条（伴奏/人声/人声→test01/Master 四列：轨道名/M·S/声像/竖直推子+12 段电平/波形/重置；transport 播放·停止·时间·跳转；导出面板）、音色转换（模型/保存点试听·设为当前·导入模型按钮）截图均 Logic 风格、无渐变/毛玻璃/霓虹、文字清晰；`build/icon.png`=石墨 squircle+银白声波+Logic 蓝弧、32px 可辨；`build/brand-icon.svg` 与 `web/public/brand-icon.svg` 同 hash；favicon 已换新（2621B）；旧多彩页面/旧页 `LibraryPage/MixerPage/RvcPage/SeparatePage/TrainPage` 已删。 |
| V2-S16 | **独立真实 UI 全链路**（我自写 JS + 自备 flow 脚本；隔离 `/tmp/mc-devmgr-flow`；最终 dist 21:13 `DqFr5D9I`；Electron 直启+`--python envs/uvr/bin/python`；约 3 分钟；0 JS 错误） | **通过** | ① 新建项目：拖拽 15s mp3→已选择→名称自定义→「创建项目并开始分离」启用→跳 `#/projects/p_fba35d04`→separate done/state=separated/stems=[instrumental,vocals]；② 项目·音色：test01 2 保存点显示、试听进入暂停/加载、设为当前切换并持久化、转换为所选音色 done→新增转换轨 `s_2ea07e78`（toast「转换完成，已生成 1 个转换版本」）；③ 项目·混音：通道条加载、导出混音 WAV done→`projects/p_fba35d04/exports/mix_20261227_211836.wav`（15s）、「导出完成」显示；④ 工具·音色转换：拖拽 12s wav→模型库→转换为新文件 done→`tools/convert/convert_20261227_211840_test01.wav`（11.98s）；最终 state 仅 1 真实项目、active 正确、无 ephemeral 污染；截图 `/tmp/mc-devmgr-flow/shots/flow-01..05`（我目视 flow-04：4 通道条+Master+transport+导出面板+toast，正常）。**未覆盖**（由 QA flow/QA 用例补）：工具分离 ephemeral、工具训练 files、导入模型弹窗真实点击、工具混音 files、设置清理、任务中心——这些在 QA flow 21:18 轮均已执行（仅 5 个脚本/并发问题，见 V2-30）。 |
| V2-S17 | 提交后一致性与收尾核对（21:20–21:35） | 通过（已提交） | lead 已提交 `6d27d40`（v0.2 主体；无 release/node_modules 入库）；提交后 `web/src/lib/bridge.ts` 小改（`waitForBridge` 无 bridge 时 2.5s 快速降级）+ 重建 dist `index-BiTXgRsq.js`（21:21）→ infra 用新 dist 重打包 `.app`（21:22 含 `BiTXgRsq`）/dmg/zip（最终 21:23）；`tests/test_packaging.py::PackagingStaticTest` 我复跑 **7/7 OK**（QA 已修 4 项；main.js 注释/workflow 注释/README 措辞/正则均改）；`17-import-model-dialog.png` 已更新为真实弹窗（模型名/.pth 必选可多选/.index/参考音频/版权提示/按钮禁用提示）目视通过；README 21:17 已删“确认提示”表述；`docs/UI_NOTES.md`、`INSTALL.md`、`ELECTRON.md` 已更新；QA `--mode flow` 21:18 轮 111/116 → 21:22 轮 112/116（5→4 fails 全部定位为 QA 脚本/并发，见 V2-S19/S21）→ 最终 434/434 全 PASS。 |
| V2-S18 | **最终发布产物冻结与验证**（infra 21:22–21:25；**我独立复核** 21:26） | 通过 | frontend 冻结 dist = `index-BiTXgRsq.js`（387,940B）+ `style-Bw2FAmVa.css`；最终产物：`release/MusicCover Studio-0.2.0-arm64.dmg` = 132,567,935B / 126MiB（sha256 `0848c0f21241fad6eb899a756326c798fa7597232f580bd0d5ac9d4c434c1102`）、`...-arm64.zip` = 118,524,965B / 113MiB（sha256 `6829f84d005487f0790571b5f3a4d3c35a5b411a9c652beb28f336ce124aad6f`）、`release/mac-arm64/MusicCover Studio.app` 内 dist 与仓库同 hash（`14732c815b09c742d463008bd3bafaed2db83095cf4d9e35584116deab4aa060`）；DMG 由 `scripts/make_dmg.sh`（hdiutil，10s，verify 通过，含 Applications 软链）生成（electron-builder 原生 dmg 目标因 GitHub 下载 `dmgbuild-bundle` 卡死而绕过；`dist:mac` = builder zip + make_dmg.sh；CI 同步；`dist:mac:eb-dmg` 保留）；**我独立复核**：dmg/zip sha256 与 infra 报告一致；hdiutil 挂载 DMG 见 `Applications`+`MusicCover Studio.app`，其内 dist=`BiTXgRsq`/`Bw2FAmVa`；从挂载 DMG 内 app 运行 `--print-runtime --no-python` 正常（app_dir 指向挂载卷、`python_found:false`、setup_script 在 app 内）；最终 `.app`+repo engines 运行 probe：Logic 首页、`python_found:true`、get_state tasks=9、zoom=1/dpr=1/inner 1440×920、6 导航、0 JS 错误；infra 另验：DMG 拷出 app/zip 解压 app 启动、无 Python 首启 13/13、7 路由、run_setup done、退出无 rpc_server 残留、`PackagingStaticTest` 7/7。上述 bridge.ts/dist/ELECTRON/INSTALL 等后续已随 `e9dc66b`/`23eaf8d`/`c7b7360` 提交（我复核 git 干净）。 |
| V2-S19 | QA flow 轮次与失败项根因（21:18 轮 111/116，21:22 轮 112/116；21:27 light 链 384 checks 0 fails；**最终合并 434/434，见 V2-S21**） | 非产品问题，已闭环 | ① 3 个 artifact ffprobe null：`ui_electron.py` 从仓库根运行时 `sys.path` 无仓库根 → `_helpers`（`from backend import config`）导入失败 → 脚本顶部 `H=None` → `_ffprobe` 返回 error → 报告只显示 null；**实际产物完好**（我实测：project mix 2,646,044B/15.0s/44.1k/2ch/pcm_s16le、tool convert 1,056,714B/11.98s、tool mix 2,646,044B/15.0s；`tests/` 下 `H.ffprobe` 正常）；QA 加 `mode_flow_recheck`（保留 flow/data 后置校验）后全部 PASS：`project mix 15.0s/44.1k/2ch`、`tool convert 11.98s/1ch`、`tool mix 15.0s/44.1k/2ch`、`no leftover []`（scope 过滤后）；② `import_model selectable`：QA 改为在 **voice 页**验证（`voice_verify` 13/13；train 页 ModelLibrary 为管理用途 `:selectable="false"` 设计如此）→ PASS（“verified on voice page”），`18-import-model-result.png` 重拍；③ leftover 曾命中我监控 shell（`bash -c ... grep audio-separator...`）→ QA 改 scope（`rpc_server.py`/data/userdata）→ 消失；④ 21:18 轮 artifact 被 21:22 新一轮清 data 覆盖 → QA 保留 data + 后置检查解决。`ui_electron_report.json` 21:27 版 332KB：384 checks 0 fails（light 链）；最终 21:31 版 350KB：**434 checks 0 fails**（含 `final_summary`/`shot_quality`/`flow_artifacts`/`info_plist`/`packaged_*`/`voice_verify`/`flow_recheck`/`shots_final`；`final_screenshots` 18 张 01–18）；flow 12 张截图清晰度（Laplacian≥12/原生 1440×920）全 PASS；`docs/screenshots/` 清理为 18 张 Logic 新图 + 3 json（21 文件；旧 v0.1/旧多彩图/`ui_smoke_report`/`probe-window` 归档 `/tmp/music-cover-qa/archive-v01/`）。 |
| V2-S20 | **QA_REPORT v0.2 落盘 + 最终回归链（21:25–21:40）** | 全部通过 | `docs/QA_REPORT.md` 最终 **110,593B / mtime 21:39:35**（v0.2 主体 + v0.1 原文附录；0 占位符；§2 全模块、§4 flow 逐步骤、§5 Logic/清晰度、§6 打包、§7 回归链、§9 问题清单、§10 风险、§11 证据索引；v0.1 原文归档 `/tmp/music-cover-qa/archive-v01/`）：**v0.2 验收结论 PASS（macOS arm64 本机；Windows 实机与空机器完整联网安装未验证）**；§2 总览 **434/434**（probe 101/101、display 162/162、flow 170.92s/0 JS error、voice_verify 13/13、flow_recheck 7/7、firstrun、lock、desktop、packaged 85/85、dmg、shots_final）。**QA 最终回归链**（`run_all` 21:25–21:38，**745.8s，全部 PASS**）：v02_backend 7/7（164.9s）、v02_import_model 4/4（49.0s）、convert 6/6（31.7s）、training 4/4（334.8s）、mixer 6/6（19.7s）、robustness 12/12（70.9s）；**separate 链中首轮 3 FAIL 根因 = v0.1 测试旧假设 `allowed_top` 未含 v0.2 新增 `workspace/tools`（测试问题、非产品回归）**；QA 补 `tools` 后单跑 **5/5 PASS（207.4s；multi_singer 2 speakers/coverage 89.33%/energy 1.000）**；`test_packaging` **13/13**（静态 7 + 动态 6，最终 app/zip/dmg；另修 NATIVE 正则/`allowRunningInsecureContent`/深链/进程 scope/`_run` 清 `ELECTRON_RUN_AS_NODE`）；`v02_visual` 7/7；`12-setup-firstrun.png` 由最终打包 app 重拍（13/13）；上述 QA_REPORT/18 新图+3 json/REVIEW 均已随 lead `23eaf8d`/`c7b7360` 提交（我复核 git 干净）。 |
| V2-S21 | **QA FINAL 对账 + 最终提交状态**（QA 21:40 消息；我 21:42 复核） | 全部闭环 | ① `docs/QA_REPORT.md` **110,593B / 21:39:35 / 0 占位** ✓；② `ui_electron_report.json` **434/434 PASS / 0 failed / 0 JS error** ✓（384 为 light 链阶段值，最终含 shots_final/voice_verify 为 434）；③ flow 4 项结论与我定位一致（train 页管理型不可选→voice_verify；ffprobe null=脚本 `H=None`→修+flow_recheck；残留误判=grep 包装→scope 修正；非产品缺陷）；④ 回归链最终全 PASS（745.8s；separate 首轮 FAIL 为 v0.1 测试 `allowed_top` 缺 `workspace/tools`，补后 5/5 207.4s；首轮详情保留于 `run_regression_chain.log`，`logs/separate.log` 已被重跑覆盖）；⑤ 打包 13/13、v02_visual 7/7、`12-setup-firstrun.png` 重拍；⑥ lead 已提交 **`23eaf8d`**（`docs(v0.2): final QA report, review sign-off, Logic-style screenshots`；含 QA_REPORT 110,593B、旧图删除、18 新图+3 json、tests 更新、本 REVIEW 21:40 版）；我复核时 `git status` **干净**、`docs/screenshots/` 21 文件、报告 0 占位；⑦ 仅本 REVIEW 的 QA FINAL 数字/Bug 根因对账更新（21:42）需 lead 再补一小次 docs 提交。RAW 证据：`/tmp/music-cover-qa/{logs,ui_electron,packaging,v02_*,separate,convert,training,mixer,robustness}`、`run_{regression_chain,separate_rerun,ui_flow,ui_light_final,shots_pkg_final}.log`。 |

### V2.4 问题清单（v0.2）复核状态（21:40）
| ID | 状态 | 复核结论/证据 |
|---|---|---|
| V2-01 | ✅ FIXED | 主进程 `pick_files` staging 实现（`uploads/picked_<ts>_<rand>/<原名>`，清洗/重名后缀/失败清理）；`pick_files("model")` 供模型导入；音色/训练/混音工具用 File 选择+`save_upload` 或 `pick_files()`（返回 workspace 内路径）；import 接受 workspace 内外路径（staging 后均在 ws 内）。**未自动化点击原生对话框**（Electron 原生 dialog 不可脚本点选）：证据=代码审阅+staging 逻辑+QA flow 用拖拽/save_upload 路径；`pick_folder` 返回本机路径、未被受限后端使用（文档说明）。 |
| V2-02 | ✅ FIXED | `rpc_server` fd 级隔离+树清理（`ps` 找后代 SIGTERM→1.5s→SIGKILL；Windows psutil）；Electron `before-quit`/`will-quit` 终止 setup+RPC（grace 3000ms）、`requestSingleInstanceLock`、`window-all-closed`→quit（mac 也关窗即退）；实测：运行中退出 1s/3s 无 audio-separator/rpc_server 残留；RPC stdin EOF 0.5s 内清子进程；QA flow/packaged 退出无残留检查 PASS（flow 最终 434/434、退出无残留 PASS；packaged 85/85）；文档明示“运行任务时勿关窗/关窗会中断”。**无手动取消/断点续训**（继承 v0.1 已知限制，文档已写）；无关窗确认弹窗（见 V2-28）。 |
| V2-03 | ✅ FIXED | fd dup 协议通道+`os.dup2(2,1)`；UTF-8（reconfigure+env）；`allow_nan=False` 兜底；非法 JSON 回 error；`memoryview` 循环写（V2-16）；allowlist 17 方法；Node 端 child exit reject pending、stdin error 监听、`method` 白名单、超时 180s、大行按 `\n` 切分；实测 8.95MB 行完整。残余：malformed 行 Node 仅记日志（pending 靠 180s 超时兜底，见 V2-27 相关）。 |
| V2-04 | ✅ FIXED | `import ephemeral` 不改 `active_project_id`（返回当前真实 active 或 None；pipeline 191 tests 覆盖旧脏 active 指向 ephemeral）；`cleanup_tool_projects` 只删 ephemeral、跳过运行中、清 active；前端 `realProjects/ephemeralProjects` 全站过滤（首页/列表/最近/侧栏临时计数/设置清理）；`syncActiveProject` 已跳过 ephemeral/未知 id；工具输出/上传保留（README/设置说明清理范围）。 |
| V2-05 | ✅ FIXED | `.gitignore`：去 `/build/`、加 `/release/`/`/dist/`/`/.electron-builder/`/`*.dmg`/`*.AppImage`；`build/icon.*`、`package-lock.json`、`.github/`、`electron/`、`web/public/brand-icon.svg` 不被忽略（我 check-ignore 实测）；`release/` 不入库。 |
| V2-06 | ✅ FIXED | `HEAVY_TASKS={separate,convert,convert_file,train,preview_checkpoints,import_model}`；`active_for_model` 兼容 `train`/`import_model` 的 `name` 与 `params.model_id`；rvc `import_model` `setdefault("model_id", name)`；并发跑训练/转换实测无 MPS 卡死（rvc 5e 保存/后续推进；QA flow 串行）。 |
| V2-07 | ✅ FIXED | 见 V2-S11（非交互/日志/状态/重入/设置/惰性探测）；脚本无 `read`/暂停；`--yes`/`-Yes`；`--engines-dir` 引号安全；`run_setup` 防重入；`setup_status` 去 ANSI/UTF-8/tail；失败 exit→error。残余：`--skip-app` 仍会检查/安装 uv（联网）；完整安装未实跑（V2-29）。 |
| V2-08 | ✅ FIXED | 模型统一 `<MUSIC_COVER_DATA>/models/{uvr,rvc,diarization}`；engines=venv+Applio+rvc 预训练；`config` 候选含 `engines_dir`/workspace；setup 写 settings 指向 workspace models；我实测 settings.json 写入、打包 `--engines-dir repo/engines` 探测、QA packaged 85/85、v02_rpc engines-dir 布局用例通过。 |
| V2-09 | ✅ FIXED | `audio_file` 契约改为 reject 错误（CONTRACT_V2 已改，实现一致）；`app_version`/package/web/UI/get_state/runtime 均 0.2.0；`get_project` 非法 id→None；`cleanup` 语义文档化；`_workspace_path` resolve+containment（Windows 盘符大小写未实机，静态；符号链接越界实测拒）。 |
| V2-10 | ✅ FIXED | 安全基线：代码审阅 + QA probe 60+ 检查 + packaged 85 检查 + 我独立探针：无 require/process/ipcRenderer/module/Buffer/electron；`musicCover`/api/versions 冻结；`window.open(file:/data:)` 均拒；external will-navigate 被拦；权限全拒；IPC sender+白名单+args；native 参数校验（reveal 限 workspace/engines、pick_files filters、run_setup 无参、`--setup-args` 仅 QA）；CSP meta 在 file:// 下正常（未拦资源）；生产非 debug 关 devtools/最小菜单；QA 钩子仅 `--test-js/--screenshot/--qa`。 |
| V2-11 | ✅ FIXED | `backend/main.py` 删除；`bridge.Api.pick_files` 删除；requirements 去 pywebview 加 psutil；启动/安装脚本 Electron 化；`docs/ELECTRON.md` 52.9KB、INSTALL 49.7KB、README 44.7KB、QUICKSTART 50.7KB、PRODUCT 139KB、ACCEPTANCE 99.5KB、UI_NOTES 36.1KB 均已更新；README 已无 pywebview（1 处已改）；版本 0.2.0；`tests/ui_smoke.py`/`ui_probe.js` 归档至 `/tmp/music-cover-qa/archive-v01/`；旧页删除。残余：`docs/QA_REPORT.md` 仍 20:17 旧版（QA 正在写 v0.2，见 V2-30）。 |
| V2-12 | ✅ FIXED | `electron:dev`=launch_electron.mjs（清 ELECTRON_RUN_AS_NODE）；`build:web`/`install:web`=bun；`run_electron_builder.mjs`；`--test-js/--test-timeout/--headless/--qa/--screenshot/--print-runtime/--app-version/--no-python/--window-size/--data-dir/--engines-dir/--user-data-dir/--python/--rpc-script/--allow-multiple-instances/--setup-args` 齐备并与 QA 脚本对齐；`__musicCoverQA={shot,info,triggerZoom}`；**最终产物（V2-S18）**：app 261MB/dmg 126MiB/zip 113MiB（sha256 记录于 S18），app 内 dist = 仓库 dist `BiTXgRsq`；dmg 由 `make_dmg.sh` 生成（绕开 builder 原生 dmg 卡死）；CI workflow（npm ci+bun+run_electron_builder+make_dmg.sh+dmg/zip/exe artifacts）；dev/packaged userData/workspace/engines 隔离；`ELECTRON_RUN_AS_NODE` 陷阱写入 ELECTRON.md/README/测试。残余：GitHub Actions 未实际运行；Windows/Linux 未实机（V2-32/33）。 |
| V2-13 | ✅ FIXED | 路由/侧栏/顶栏/面包屑/任务中心/引擎胶囊/新建项目按钮规则/新建必传原唱（未选禁用+提示+法律提示）/项目详情三阶段+stepper/音色试听·设当前·导入模型/混音通道条/4 工具/首启引导/1280×800 均实测（probe/display/my audit/截图）；旧页删除；favicon 更新；`syncActiveProject` 修 ephemeral。flow 全链路与 `17` 真实弹窗截图已由 QA 最终 flow/display/voice_verify 落盘（V2-S21）；残余仅 `pick_files` 原生框未脚本点击（V2-01/V2-31）。 |
| V2-14 | ✅ 完成 | state 5/5、scripts 8/8、v02_rpc 6/6、**v02_backend 7/7（164.9s）**、**v02_import_model 4/4（49.0s）**、convert 6/6（31.7s）、training 4/4（334.8s）、mixer 6/6（19.7s）、robustness 12/12（70.9s）、**separate 5/5（207.4s；首轮 FAIL 为 v0.1 测试 `allowed_top` 缺 `workspace/tools`，补后通过）**、**test_packaging 13/13（静态 7+动态 6，最终包）**、v02_visual 7/7、pipeline 191；UI 合并报告 **434/434**、QA_REPORT 汇总 434/434；`docs/QA_REPORT.md` 最终 110,593B/21:39:35（PASS、0 占位）；回归链 745.8s 全 PASS；lead `23eaf8d` 已提交（我复核 git 干净）。 |
| V2-15 | ✅ FIXED | 见 V2-S12：import_model 后端/扫描器/preview path/自动试听/原子/同名/G_/D_ 文件+名称/坏 pth/路径矩阵/convert 可用/旧 state 兼容全通过；前端三入口（训练 ModelLibrary、音色转换 VoiceWorkbench、项目详情音色阶段共用 ModelLibrary）+ ImportModelModal（模型名/.pth 多选/.index/参考音频/校验/进度/错误/成功后选中+缺试听链式）；**弹窗已由 QA 验证**（`17-import-model-dialog.png` 为真实弹窗截图；`voice_verify` 13/13：导入模型在音色页可选中/试听/设为当前并重拍 `18-import-model-result.png`；提交用 `submit` 因原生文件框不可脚本点选；display/flow 记录见 V2-S19/S21）；CONTRACT §5“合法化”表述已与严格校验实现对齐/说明（文档核对）。 |
| V2-16 | ✅ FIXED | `_send` memoryview 循环写；实测 279.588s 歌：RPC 8,948,668 chars → 解码 6,711,501B/ID3/peaks 1500（2.74s；缓存 0.04s）→ Electron IPC 完整（2.88s）；无截断。 |
| V2-17 | ✅ FIXED | `requirements.txt` 加 psutil；`terminateRpc` 宽限 3000ms、`terminateSetup` 2000ms；实测 EOF 0.5s 清子进程、正常退出无残留；QA packaged/flow 退出检查。 |
| V2-18 | ✅ FIXED | 根 npm（`package-lock.json` 已提交）+ web bun（`install:web` bun frozen-lockfile、`build:web` bun；CI setup-bun 1.4.2）；`web/package.json` 0.2.0；README/INSTALL/ELECTRON/CI 一致。残余：CI 未实跑。 |
| V2-19 | ✅ FIXED | `HEAVY_TASKS` 含 `import_model`；`active_for_model` 兼容 import_model 名称；rvc 双保险 `model_id`；并发实测无卡死。 |
| V2-20 | ✅ FIXED | `state_source()`：显式 source 优先；无 source 仅 `incomplete`/`params.epochs` 判 trained，其余（含 test01 仅 previews 旧条目）→ imported；rvc `test_11` 6 组断言 + 旧 incomplete→trained→可同名重训；test01 显示 imported ✓（与我复核一致）。 |
| V2-21 | ✅ FIXED | 临时 staging 目录（`.import_*` 扫描忽略）→完整复制/reference.wav→加锁复核同名→`os.replace` 原子发布；异常清理 staging/已发布目录/state；FileExists/竞态转中文“模型已存在/导入进行中”；`g_*/d_*` 大小写不敏感排除（scan+import）；`preview_error` 透出；`auto_preview` 默认有参考即生成。 |
| V2-22 | ✅ FIXED | `READONLY_MODE`（`--print-runtime/--app-version` 绕单实例锁，实测持锁时仍输出）；bootstrap QA/versions 正常（实测 `__musicCoverQA.shot/info/triggerZoom`、versions 正确）；`--setup-args` 仅 QA；staging 失败清理；`isAppUrl` 校验 host；`stdin.on('error')`；中文/空格路径 `--print-runtime`/get_state 实测通过；`--python` 显式坏路径会回退自动探测（ELECTRON.md 说明/`--no-python` 强制缺失）。 |
| V2-23 | ✅ FIXED | 见 V2-S8/S15：Logic 风格完成（中性深灰/单一蓝/扁平面板/无渐变毛玻璃/无霓虹；顶栏 46px；通道条混音台；首页去 hero；细线图标）；`linear-gradient` 仅进度填充 1 处；旧多彩页删除；QA display 95/95；截图目视通过。残余：截图/文档最终清单（V2-30）。 |
| V2-24 | ✅ FIXED | zoom 锁定实现并实测：`zoomFactor:1`+`setZoomFactor(1)`（dom-ready/did-navigate/did-finish-load/enforceZoom）+`before-input-event` 拦 Cmd/Ctrl +/-/0/小键盘（blockedCount）+`zoom-changed` 复位+`setVisualZoomLevelLimits(1,1)`+`disable-pinch`；QA probe：zoomFactor 1、三次快捷键后仍 1、blockedCount 3、viewport/visualScale 不变、dpr=1；无强制 deviceScaleFactor；字体栈/最小 11px（`pd-cover-fmt` 已 11）/无 antialiased+optimizeLegibility/无文字祖先 transform；viewport meta 1.0；1280×800 QA 通过。残余：用户“模糊”主观感受需真机目视确认（截图清晰；系统显示缩放非 100% 时仍可能观感差异，README/INSTALL 已提示）。 |
| V2-25 | ✅ FIXED | 新图标：石墨 squircle+银白声波+Logic 蓝弧；`icon.png` 1024/114KB、`icon.icns` 440KB、`icon.ico` 43.9KB、`icon.svg`、`brand-icon.svg`（build/public 同 hash）；favicon 同步；32px 目视清晰；Dock 用 `build/icon.png`；打包 Info.plist icon.icns；旧紫青图标清除。 |
| V2-26 | ✅ FIXED（已提交 23eaf8d/c7b7360） | 文档：README/QUICKSTART/PRODUCT/ACCEPTANCE/INSTALL/ELECTRON/UI_NOTES 已更新（Logic 风格/导入模型/新导航/首启/限制/最终 DMG/CI/最终 hashes/证据索引；README 已去 pywebview 与“确认提示”；PM 21:40 同步最终 QA 数字）；`docs/QA_REPORT.md` 最终 110,593B/21:39:35（v0.2 主体 + v0.1 附录、0 占位）；`docs/screenshots/` 终态 **18 张 Logic 新图（01–18）+ qa_timings/state_sample/ui_electron_report.json（21 文件）**；README 截图引用 13 处全部存在（我脚本核对无 missing）；旧图/旧测试归档 `/tmp/music-cover-qa/archive-v01/`；lead `23eaf8d`/`c7b7360` 已提交（我复核 git 干净）。 |

新增问题（收尾阶段）：
| ID | 级别 | 状态 | owner | 问题/建议 |
|---|---|---|---|---|
| V2-27 | P2 | OPEN | infra | `printLine`（main.js:222）在父进程关闭 stdout（如 QA 父进程被杀）时：`fs.writeSync` 抛 EPIPE → catch 里 `console.log` 异步再抛 EPIPE → `uncaughtException`（已兜底记录，应用不崩）；建议 catch 内忽略 EPIPE/不再 console.log。属边缘健壮性；也解释了 21:13 flow 中断时 electron.log 的 EPIPE 噪声（父进程先退出，非产品失败）。 |
| V2-28 | P2 | FIXED | pm+lead | README 已删除“或留意确认提示”表述（21:17 复核无该措辞；其余“运行任务时请勿关闭/关窗会中断”保留 ✓）；当前仍无关闭确认弹窗（设计如此：关窗即退出并清理子进程，文档已如实）；如后续要加确认弹窗需 Electron+前端配合，非本次必需。 |
| V2-29 | P2 | ACCEPTED | infra+qa | 未实跑完整首次安装（10–40 分钟、Applio/uvr-venv/模型下载，需网络）；我仅验证「非交互/状态机/重入/日志/settings/--skip-*」路径；`--skip-app` 仍会联网安装 uv（本机 ~90s）；Electron GUI 启动时若用户仅依赖系统代理（无 `https_proxy` 环境变量），脚本提示“代理未设置”可能下载慢/失败（README/INSTALL 已写 export 代理；建议 INSTALL 醒目标注）。 |
| V2-30 | P2 | FIXED（已闭环，已提交） | ① ✅ test_packaging 13/13（静态 7+动态 6）；② ✅ 回归链全 PASS：v02_backend 7/7、v02_import_model 4/4、convert 6/6、training 4/4、mixer 6/6、robustness 12/12、separate 5/5（首轮 FAIL 系 v0.1 测试 `allowed_top` 缺 `workspace/tools`，已修）、v02_visual 7/7；③ ✅ flow recheck+voice_verify 后 UI 合并报告 **434/434**；④ ✅ `docs/QA_REPORT.md` 110,593B/21:39:35（PASS、0 占位）；⑤ ✅ 截图 18 新图+3 json（21 文件）；⑥ ✅ 最终 `.app`（BiTXgRsq）packaged 85/85、dmg、12-setup-firstrun 重拍；⑦ ✅ lead `23eaf8d`/`c7b7360` 提交（git 干净）；⑧ ✅ REVIEW QA FINAL 对账已提交（`c7b7360`）。 |
| V2-31 | P2 | ACCEPTED | lead+qa | 未自动化项/残余：原生 `pick_files`/`pick_folder` 对话框未脚本点击（代码+staging；flow 用拖拽/save_upload）；`--python` 坏路径回退自动探测；`cleanup_tool_projects` 不含工具输出/uploads（文档化）；`get_state` 含 ephemeral（前端过滤）；`syncActiveProject` 已修；测试中 `ephemeral` 计数/清理范围与截图以最终 QA 为准。 |
| V2-32 | P2 | ACCEPTED（静态通过） | infra+qa | Windows 静态：`TopBar` 非 mac 自绘三按钮（min/max·restore/close + `window_is_maximized` 同步）、`frame:false`（win/linux）、`taskkill /T /F`、psutil 兜底、`setup_windows.ps1 -Yes/-EnginesDir` 无交互、`start_windows.bat` 清 ELECTRON_RUN_AS_NODE/自动构建、`icon.ico`、NSIS/zip 配置、CI windows job；**未实机**（按钮/Snap/路径/CUDA/杀软/NSIS 安装器风险见 QA/REPORT）。Linux 未验证、无包。 |
| V2-33 | P2 | ACCEPTED | lead+qa | 验证范围声明：GitHub Actions 未实际运行（仅有 workflow 静态+本机 mac arm64 打包）；Intel Mac/Linux/Windows 未实机；完整首装/模型下载 1.5GB 未实跑；真实对唱/合唱质量未验证；长训练/超长音频/多实例并发/写入瞬间强杀未专项注入；未签名 dmg/NSIS 需手动放行。 |

### V2.5 最终结论（v0.2）

> **结论：通过（附已验证范围 + 未验证项 + 已知限制/遗留）**——产品与工程质量已由我的独立全链路（V2-S16）、QA 最终合并报告 **434/434 PASS / 0 failed / 0 JS error**（flow 经 recheck/voice_verify 闭环，5 项旧失败与 separate 链中首轮失败均已定位为 QA 测试/脚本/并发而非产品；probe 101/101、display 162/162、firstrun 13/13、packaged 85/85、static/lock/desktop/dmg/shots_final）、QA 回归链 **745.8s 全 PASS**（v02_backend/v02_import_model/convert/training/mixer/robustness/separate 重跑）、`test_packaging` 13/13、`v02_visual` 7/7、`docs/QA_REPORT.md` 最终 110,593B（21:39:35，PASS）与最终打包产物实测（V2-S18）证实；lead 已提交 `23eaf8d`（我复核 `git status` 干净）。
>
> 依据：CONTRACT_V2 全部核心项已落地并复核——Electron 安全基线/导航与新窗口拦截/权限/IPC 白名单（probe 60+、packaged 85 项全过；我独立探针通过）；RPC 协议（fd 级 stdout 洁净、UTF-8、并发、大 payload 8.95MB 完整、错误传播、子进程树清理）；Python 探测与缺 Python 降级（dev+打包均实测应用可开、引导可见、错误可读）；`MUSIC_COVER_DATA/ENGINES_DIR` 与打包路径（含中文/空格）；Logic Pro 风格与字体清晰度（grep 0 渐变/毛玻璃/scale/antialiased/text-rendering（仅 1 处功能性进度渐变）；computed 无文字祖先 transform/filter；最小字号 11px；顶栏 46px；通道条混音台；图标重做同源）；zoom 固定 100%（`zoomFactor=1`、快捷键拦截、禁 pinch；实测三次快捷键后仍 1）；新路由/新建必传原唱/项目三阶段/4 独立工具/ephemeral 不入列表/首启引导；RVC 模型导入（后端/扫描/预览/转换/同名/坏文件/G_/D_；QA 4/4 + 我 4/4 + rvc 5/5）；`run_setup` 非交互状态机/日志/重入/settings；打包 `.app`+dmg 126.4MB+zip 129MB 实测启动/缺 Python/85 项。

**已验证范围（v0.2）**
- 契约/后端：rpc_server 协议与安全（独立 tree-kill/EOF、fd 隔离、大 payload）；bridge 新方法（audio_file/get_project/cleanup_tool_projects/import_model 非 API 而 submit 任务）；`import(ephemeral/name)`、`export_mix(files)`、`convert_file`、`train(files)`、`import_model`、`preview_checkpoints(path)`、`TASKS=9`；HEAVY 串行；旧 state 兼容；pipeline 191 非 UVR 回归；state 5/5；scripts 8/8；v02_rpc 6/6；v02_import_model 4/4；rvc targeted 5/5（full 其余 10 项此前 PASS）。
- Electron/打包：安全配置与探针；zoom/QA 钩子；单实例/只读模式；退出清理（before-quit+EOF 两层）；`--print-runtime`/`--no-python`/`--window-size`/`--data-dir` 等；打包 `.app`（Info.plist/图标/资源清单/无 tests·workspace·engines）与 dmg/zip；打包 85 项 + firstrun + dmg mount。
- UI/视觉：8 路由+项目三阶段+顶栏/面包屑/任务中心/引擎胶囊/通道条/新建必传原唱/4 工具/导入模型入口/首启引导；probe 60+、display 95/95、firstrun 13/13、packaged 85/85；grep+computed 审计+目视截图；1280×800；新图标 32px。
- 文档：README/QUICKSTART/INSTALL/PRODUCT/ACCEPTANCE/ELECTRON/UI_NOTES/CONTRACT_V2/REVIEW 更新到 v0.2（Logic 风格/新导航/导入模型/首启/打包/限制/版权）；CONTRACT.md 标 v0.1 归档。

**未验证/风险（须随交付声明）**
1. Windows/Linux 未实机（自绘按钮/Snap/NSIS/路径/CUDA/杀软/Linux 无包）；GitHub Actions 未实际运行（CI 仅静态+本机 mac arm64 打包）；Intel Mac 未验证。
2. 完整首次安装（10–40 分钟、Applio/uvr-venv、1.5GB 模型下载）未实跑；仅验证非交互状态机/日志/设置/跳过路径；系统代理未自动注入（需 `https_proxy`）；`--skip-app` 仍联网装 uv。
3. 真实对唱/合唱质量未验证（沿用 v0.1：重叠召回有限、chorus 辅助/实验性）；长训练/超长音频/多实例 MPS 并发/写入瞬间强杀未专项注入。
4. 原生 `pick_files`/`pick_folder` 对话框未自动化点击（代码+staging 审阅；flow 用拖拽/save_upload，模型导入弹窗真实打开并校验文件名/提示/按钮禁用逻辑，文件选择用 `submit` 因原生 dialog 不可脚本点选）；`17-import-model-dialog.png` 已为真实弹窗截图（QA display/voice_verify/flow 证据）。
5. 未签名构建（dmg/NSIS 需手动放行）；无自动更新/公证；无手动取消/断点续训/关窗确认（文档已警示）；`--python` 显式坏路径回退自动探测；`cleanup_tool_projects` 不含工具输出/uploads（文档化）。
6. 用户“字体模糊”主观感受：已做 zoom 固定/无 transform/无 antialiased/最小 11px/系统字体/无渐变；截图清晰；若系统显示缩放非 100% 或外接非整数缩放屏仍可能观感差异（文档说明）。

**已知限制/遗留（P2，不阻塞）**
V2-27（printLine EPIPE 噪声，边缘）、V2-29（完整首装/代理/`--skip-app` 仍装 uv）、V2-31（原生对话框自动化/`--python` 回退/cleanup 范围）、V2-32（Windows 静态）、V2-33（验证范围/未签名/GitHub Actions 未实跑）；**已闭环**：V2-28（README 措辞已改）、V2-30（QA 收尾/回归/报告/截图全部完成）；另沿用 v0.1 已知限制：关窗中断任务无取消/续训、`_jobs` 无淘汰、`save_upload` 无大小上限、TrainPage 未显示 incomplete 徽标（README 已说明）、短素材训练边界、MPS 并发提示、`CONTRACT §4` 细节补写建议。

**签署条件（交付前）**：① ✅ QA flow/UI 已闭环——`ui_electron_report.json` 最终 **434/434 PASS**（flow 12 张截图+artifacts：project mix 15.0s/44.1k/2ch、tool convert 11.98s、tool mix 15.0s/44.1k/2ch、退出无残留；`voice_verify` 13/13；`mode_flow_recheck` 7/7；`shots_final`/`shot_quality`）；5 个旧 fail 均定位为 QA 脚本/并发；② ✅ 回归链全 PASS（745.8s）：v02_backend 7/7、v02_import_model 4/4、convert 6/6、training 4/4、mixer 6/6、robustness 12/12、separate 5/5（首轮 FAIL=v0.1 测试 `allowed_top` 缺 `workspace/tools`，已修）、test_packaging 13/13、v02_visual 7/7、state/scripts/rpc/pipeline 全过；③ ✅ `docs/QA_REPORT.md` 最终 110,593B/21:39:35（PASS、0 占位）与 18 张 Logic 新截图 + 3 json（21 文件）落盘、旧图清理、README 13 处截图引用无 missing；④ ✅ README 确认提示措辞已修正（V2-28）；⑤ ✅ lead 已提交 `23eaf8d`/`c7b7360`（含 QA_REPORT/旧图删除/新截图/tests/README/ACCEPTANCE/PRODUCT/REVIEW QA FINAL 对账版）；我复核 `git status` 干净、`release/` 忽略、无 node_modules/大文件；⑥ ✅ 本 REVIEW 的 QA FINAL 数字/根因对账已提交（`c7b7360`），仅余本次“残余待办措辞清零”文字微调（同文件）待 lead 最后一并提交。

**签署（devmgr，2026-12-27 21:42，QA FINAL 对账后终签；21:44 残余措辞清零）**：v0.2 改版审查结论 **通过**（附已验证范围 + 未验证项 + 已知限制/遗留，见上）。审查覆盖：CONTRACT_V2 契约预审（V2-01～V2-14 预审项）、Electron 安全/RPC/路径/打包静态审阅与真实运行（`electron/main.js`/`preload.js`/`rpc_server.py` 逐行复核 + 10 余次独立冒烟：大 payload 8.95MB、单实例、退出树清理（before-quit + EOF 两层）、中文/空格路径、只读模式、安全探针）、Logic 风格与清晰度客观审计（grep + computed + 目视 + 图标 32px）、我的独立真实 UI 全链路（V2-S16）、缺 Python 首启（dev+打包）、`run_setup` 非交互 E2E、`import_model` 独立复跑（4/4，与 QA/rvc 交叉）、最终 DMG/zip/app 独立复核（sha256/挂载/打印/探针，V2-S18）、测试回归与 QA 报告对账（QA_REPORT 最终 110,593B/21:39:35、UI 434/434、回归链 745.8s 全 PASS、separate 重跑 5/5、test_packaging 13/13、v02_visual 7/7）、文档一致性/grep/链接/仓库卫生核对（`git status` 干净 @`c7b7360`）。特别记录：审查过程中多次坚持对账，推动修正 QA 报告“未跑先写/占位/证据未落盘”与 5 项 flow 脚本/并发误报、`api.import_model` 假方法、`preview_checkpoints` 校验跳过、`import_model` G_/D_ 名称/原子性/旧 state 兼容、HEAVY 并发、`.gitignore /build/`、`web` 锁与 CI、DMG 卡死/产物过期、`bridge.ts` 后置改动一致性等；所有发现均有 owner 修复与复核记录（V2-01～V2-33）。

---

# 第一部分 · v0.1 审查归档（2026-12-27 20:20 签署）

> 以下 §1–§6 为 v0.1（pywebview 六页签版）审查记录，保留用于历史追溯；v0.2 结论见上方「第二部分」。

## 1. 审查目标与计划

### 1.1 目标
1. 对照 `docs/CONTRACT.md` 审核 lead 模块（config/store/jobs/bridge/main/downloads）与各开发模块（pipeline / rvc / frontend / infra），确认**接口、字段、任务参数、错误路径**一致。
2. 实际冒烟：后端子模块导入、`get_state`/任务/文件 API、pywebview 启动界面、`bun run build`、`web/dist` 与资源路径。
3. 重点风险：JS API 可序列化与线程安全、子进程（UVR/Applio）调用与清理、音频 base64 缓存失效、中间产物与 workspace 体积、路径/文件名安全、契约漂移、错误可读性、跨平台与合规。
4. 输出问题清单（P0/P1/P2 + owner + 状态 + 证据），修复后复核；最终给出「通过/不通过 + 遗留问题」。

### 1.2 模块审查清单

| 模块 | owner | 审查要点 | 状态 |
|---|---|---|---|
| `config.py` | lead | 路径探测（dev/engines 布局、Win）、settings 缓存失效、uvr/ffmpeg 可执行文件解析、`python_env` NO_PROXY/MPS | 已审（见 R-09/R-10） |
| `store.py` | lead | 原子写、ID 校验/路径穿越、stems 增删、active 项目、APP_STATE | 已审（见 R-01） |
| `jobs.py` | lead | 状态机、锁、错误可读、日志上限、无界增长、并发/取消 | 已审（见 R-03/R-11） |
| `downloads.py` | lead | `engine_status`/`deps` 汇总、urls 结构、下载/解压、进度、失败重试、缓存失效 | 已审（见 R-02/R-10） |
| `bridge.py` | lead | JS API 全量对齐 §5、参数校验、异常→Promise reject、线程安全、删除/上传/音频/预览 | 已审（见 R-01/R-03/R-12） |
| `main.py` | lead | `python backend/main.py` 启动、dist 定位、本地加载与代理（502/白屏）、`--test-js`、退出清理 | 已审 + 实测（见 R-13） |
| `ncm.py` / `media.py` / `separation.py` / `mixer.py` | pipeline | import/separate 流程、只留最终 stem、缓存失效、payload（b64/peaks/时长）、混音导出、deps、错误路径 | 已审 + 实测（见 S12/S13/S17/S18/S19） |
| `rvc.py` / `training.py` / `diarization.py` | rvc | 模型扫描/rvc_state、convert 命名与替换、preview、train 全流程与进度/失败识别、路径安全、deps、多人声/合唱对齐与降级 | 已审 + 实测（见 S20/S21/S23；R-22～R-24 待修） |
| `web/` | frontend | `base:'./'`、dist、六页签、`call` 包装与错误提示、轮询清理、Web Audio 混音、互斥提示、1280×800 | 已审 lib；组件落盘中，`bun run build` 待通过（S25） |
| `scripts/` + 文档 | infra / pm | 一键安装幂等、Win/mac 启动、无硬编码本机路径、`.gitignore`、教程准确性（多人声/合唱限制、版权提示） | 部分已审（`.gitignore`/`dev_run`/`start`/`configure_settings`/`download_models`/INSTALL/QUICKSTART） |
| `docs/CONTRACT.md` | lead | 歧义/风险/自相矛盾处 | 已审（见 R-02/R-17/R-25） |

### 1.3 接口一致性检查项（逐项核对）
- [ ] `TASKS` 注册表：`import/separate/export_mix/convert/preview_checkpoints/train/download_deps` 与 `get_state().tasks` 一致
- [ ] `submit` 返回 `{"id": job_id}`；`job` 的 `status ∈ queued|running|done|error`；`result`/`error` 形状
- [ ] Job 字段：`id/task/status/progress/stage/message/log/result/error/created_at/updated_at`
- [ ] Project 字段（§3）：`id/name/created_at/updated_at/state/source/options/stems`；`state ∈ imported|separated`
- [ ] Stem 字段：`id/kind/label/rel/duration/sample_rate/channels/source_stem_id/model_id/checkpoint_id/model_label/created_at`；`kind ∈ instrumental|vocals|speaker|chorus|converted`
- [ ] Model/Checkpoint 字段：`id/dir/name/source/checkpoints/active_checkpoint_id/index_rel/created_at/params`；checkpoint `id/label/epoch/step/filename/rel/preview_rel/preview_duration`
- [ ] `get_state()`：`version/platform/workspace/engines/deps/models/projects/active_project_id/settings/recent_jobs`（+ `task_errors/tasks`）
- [ ] `engines`：`uvr{ok,python,message,models}`、`rvc{ok,dir,python,message,pretraineds}`、`diarization{ok,message,num_speakers}`
- [ ] deps 项：`id/label/module/dest/urls(list[str])/kind/size_mb`（`downloads.py` 实际消费的键）
- [ ] 各任务 params/result 字段与 §4 完全一致；错误信息中文可读
- [ ] 所有 bridge 返回值 JSON 可序列化（无 Path/bytes/datetime）
- [ ] 单测/QA 结果与模块实现交叉验证（与 qa 互查）

---

## 2. 已完成的冒烟与证据

| # | 命令/方式 | 结果摘要 | 结论 |
|---|---|---|---|
| S1 | `envs/uvr/bin/python -c "import backend.{config,store,jobs,downloads,bridge}"` | 导入成功；`bridge.Api()` 加载任务无崩溃 | PASS |
| S2 | `Api().get_state()`（全新 `MUSIC_COVER_DATA`，模块未落盘时） | 返回完整 State 字段；`task_errors` 记录 4 个缺失模块；`tasks=['download_deps']`；`json.dumps` 通过；未知任务 `submit` 抛 `RuntimeError: unknown task: nope` | PASS（缺失模块被隔离，UI 不会因导入崩溃） |
| S3 | 空 settings 自动探测（`MUSIC_COVER_DATA=$(mktemp -d)`） | 用 `envs/uvr/bin/python` 启动：`uvr_python=/Users/music/tool/envs/uvr/bin/python`（靠 `sys.executable` 兜底），`rvc_dir=/Users/music/tool/rvc/Applio`，`rvc_python=.../.venv/bin/python`，`uvr_models_dir=/Users/music/tool/models/uvr`，`rvc_models_dir=/Users/music/tool/models/rvc`，`ffmpeg=/opt/homebrew/bin/ffmpeg` | 见 R-09 |
| S4 | 同 S3 改用 `rvc/Applio/.venv/bin/python` 启动 | `uvr_python=''`（未探测到 dev 布局 `../envs/uvr/bin/python`） | 见 R-09 |
| S5 | pywebview 6.2.1 独立探针（`/tmp` 最小页面 + `type="module"` 脚本，系统代理 HTTP/HTTPS=127.0.0.1:7897 开启） | 窗口正常打开；页面实际加载自 `http://127.0.0.1:<随机端口>/index.html`（pywebview 自动本地服务）；ES module 执行成功（`mod:true`）；`window.pywebview.api` 可用；API 返回嵌套中文/数组正常；API 抛错时 JS reject 为 `RuntimeError: boom-中文` | 无白屏/502（本机代理例外含 127.0.0.1） |
| S6 | pywebview `evaluate_js` 行为探针 | 同步表达式/`JSON.stringify(...)` 正常返回；**async IIFE/Promise 返回 `{}`（不 await）**；主线程 `started` 回调与后台线程调用均可用；后台线程 `win.destroy()` 能正常退出 | 见 R-13 |
| S7 | 路径穿越验证（`/tmp/mc-sec-*` 隔离目录） | 修复前：`store.delete_project('../../victim')` 返回 `True` 并删除了工作区外 `victim/`。**修复后复测**：`delete_project('../../victim'/'x'/'p_zzzzzzzz'/'')` 均抛 `ValueError: invalid project id`；`get_project` 返回 `None`；`victim/keep.txt` 保留；合法 `p_deadbeef` 可正常删除 | R-01 已修复，见 §3 |
| S8 | deps URLs 结构探针 | 修复前按 §6 旧示例传 `{"mirror":..,"url":..}` → `下载失败 ... unknown url type: {'mirror'`。**修复后**：`download_missing` 兼容 dict 取 `url`；坏 URL 全部失败时 job 置 `error`，`error="RuntimeError: 以下依赖下载失败，请检查网络或代理后重试：测试依赖"`，日志含逐项失败原因 | R-02 已修复，见 §3 |
| S9 | 仓库卫生 | 当前 `git status`：`backend/ docs/ tests/ workspace/` 均未跟踪；**无 `.gitignore`**，`workspace/settings.json` 含本机绝对路径；`web/`、`scripts/` 尚未落盘 | 见 R-16 |
| S10 | lead 修复后复测（2026-12-27 19:16） | ① store 路径穿越全部拒绝且 victim 保留；② 假依赖坏 URL：`download_deps` job 状态 `error`、中文错误 + 日志失败项；③ 假 runner 运行中 `bridge.delete_project` 被拒（`active_for_project` 命中）；④ 用 `rvc/Applio/.venv/bin/python` 启动空 workspace 自动探测：`uvr_python='/Users/music/tool/envs/uvr/bin/python'`（R-09 修复生效） | R-01/R-02/R-09 已修，R-03 部分 |
| S11 | QA `tests/run_all.py --only state`（模块未落盘阶段） | 5 项中 4 失败：A2 `pretraineds` 多出 `swift`（契约/QA 预期 5 键）；A4 缺 6 个任务、A5 task_errors 非空（模块尚未落盘，预期）；A1 通过 | 见 R-19；模块落盘后需重跑 |
| S12 | `media.get_audio_payload` 缓存失效实测（临时 workspace + 手工项目） | 先 1s 440Hz 再覆盖同路径为 2s 880Hz：payload 的 `b64/peaks/duration` 均刷新（duration 1.0→2.0，peaks 1500 点），缓存生成新 key；再次调用同文件 0.005s 命中；`bridge.audio` 返回 `{b64,peaks,duration,format}`；缺失 stem/project 报中文错误 | R-06 已验证 |
| S13 | 真实长歌曲 payload 基准（212.47s mp3） | 首次 1.90s（含 peaks 解码 + mp3 编码），缓存 0.005s；mp3 4.86MB → b64 6.49MB（JSON ~6.5MB）；1500 peaks 均在 [0,1]；进程 maxRSS 60.7MB | 见 R-21 |
| S14 | 真实 `backend/main.py --test-js`（临时仓库副本 + 最小 dist，同步返回 JSON） | 窗口正常打开并退出（3s）；`TEST_JS_RESULT`：`moduleLoaded:true`、`api:true`、`href=http://127.0.0.1:<random>/index.html`、标题正确；暴露的 api 键中额外出现 **`manager` 与 `window`**（见 R-20）；workspace/webview 自动创建 | 主流程可启动；发现 R-20 |
| S15 | `active_for_model` / `delete_model` 运行中保护 | 假 convert/train 任务运行中：`delete_model('张三')`/`delete_model('新模型')` 均被拒（`RuntimeError: 该模型有任务正在运行…`）；无关模型不阻塞 | R-18 已修 |
| S16 | `.gitignore` 规则核验 | `web/dist/index.html`、`web/dist/assets/*.js`、`docs/screenshots/*.png`、`backend/*.py`、`scripts/*.sh`、`web/src/*.ts` 均**未**被忽略；`web/node_modules/`、`workspace/settings.json`、`models/**/*.pth`、`workspace/*.mp3` 被忽略 | R-16 已修 |
| S17 | `ncm.decrypt` 真实 NCM（`颜人中 - 夏夜最后的烟火.ncm`） | 0.05s 解密 10.68MB mp3（ffprobe 279.59s/44.1k/2ch）；title/artist/album/format 正确；坏头/空文件/缺失文件中文报错 | PASS |
| S18 | `import + separate` 全链路（25s clip，临时 workspace） | import 0.2s（original/clip25.mp3 + project.json，source 完整）；separate（hq3+dereverb+denoise）45.8s：UVR 29.7s→去混响 9s→降噪 7s；最终仅 `stems/instrumental.wav`(2ch/44.1k/25.0s) + `stems/vocals.wav`(label 人声（已去混响/降噪）/24.99s)；state=separated、options 正确；项目内无 `.tmp*`，workspace 无残留；`task_errors={}`，tasks 含 8 项（7 契约 + set_active_checkpoint） | PASS |
| S19 | `mixer.export_mix` 数值/格式/错误路径（合成双轨） | WAV `pcm_s16le/44100/2ch` 1.5s、`rel/path` 在项目内；muted 1.5s 轨不计入长度（输出 1.0s）；gain -6dB RMS 比 0.501；pan=-1 时 L=0.354/R=0.000；mp3 输出 42KB；空轨/全静音/坏 stem/坏 format/坏项目/路径穿越均 error+中文；同秒导出加 `_1.._4` 后缀；源 stem 未被修改 | PASS |
| S20 | RVC 冒烟（test01 克隆 2 checkpoints + 12s 人声，临时 workspace；19:24 旧版行为） | 扫描：2 保存点/active=最新/index_rel/source=imported；`preview_checkpoints` 37.7s 生成 2 个 11.98s mp3 并写 state，`checkpoint_audio` 385KB b64+1500 peaks+11.98s；`convert` 22.7s：44.1k 单声道 11.98s，label/rel(含 slug+ckpt 短 id)/source/model/checkpoint 正确，重复转换仅 1 条+1 文件；`set_active_checkpoint` 持久化；坏模型/坏 checkpoint/pitch=99/坏 stem/穿越 `../../x` 均中文报错；LOGS_DIR 无临时残留 | PASS（R-05 路径安全亦验证）；**19:25 后 rvc 已将替换规则改为“同源+同模型（不论 checkpoint）只保留最新”**（与 PRODUCT 一致），见 R-17/R-23 |
| S21 | `delete_model` 路径安全（临时 rvc_models） | `..`/`../victim`/`../../victim`/`/tmp`/`evil_1e_1s/..`/`x/y`/`.hidden` 全部 `ValueError 非法模型名称`；`victim/keep.txt` 保留；合法模型可删且 state 清理；bridge 包装为 `RuntimeError 删除模型失败: …` | R-05 通过 |
| S22 | 同项目任务互斥（lead R-07 修复） | 假 runner 运行中：同项目 `convert/separate/export_mix/train(sources)/preview_checkpoints` 全部被拒（`RuntimeError 该项目有任务正在运行，请等待完成后再试`）；不同项目、import 允许；任务完成后恢复可提交；非 dict 参数触发原生 `AttributeError`（见 R-26） | R-07 已修 |
| S23 | `diarization.split_speakers` 直接实测（2 人拼接 40s / 单人 15s） | 2 人：10.4s，检测 2 位（A solo 14.75s、B 16.62s，无重叠→无 chorus）；两轨长度=原长、44.1k 单声道；**活跃区 sum(A+B) 与原音逐采样相等（max diff=0）**，未分配（非活跃/未被检测）区间占 21.6% 原非零采样→静音；单人：2.1s，1 位、输出整轨（max diff=0），separation 会降级为单 vocals | PASS（见 R-27 备注） |
| S24 | RVC 软失败检测/训练限制（代码核验） | `rvc.applio_failure` 匹配 `preprocessing|feature extraction|training|index generation|inference|conversion failed`、Traceback、OOM、no space 等；training 每阶段另校验产物（切片/特征/filelist/ckpt/index/试听）；`sample_rate` 仅 40000、f0 仅 rmvpe/fcpe；`_cleanup_intermediates` 删 sliced_audios/f0/f0_voiced/extracted/eval/filelist/training_data/G_/D_，保留 ckpt/index/previews/reference/datasets | R-04/R-14/R-15 已落实（真实训练待 QA/rvc 跑） |
| S25 | `bun run build` | 19:23 首次失败（PageKey 导出、mock-bridge 缺失、lastRefreshAt）；19:25 重跑**通过**：`vue-tsc --noEmit && vite build` → `dist/index.html` 0.61kB、`assets/index-BeZQQE5n.js` 274.08kB、`style-DY6Wfn7E.css` 95.64kB、`favicon.svg`；`index.html` 资源均为 `./assets/...`、`./favicon.svg`（base './' ✓） | PASS |
| S26 | 真实 `backend/main.py` + 真实 `web/dist` GUI 探针（`--test-js` 同步返回，临时 workspace + 真实引擎/模型） | 5s 内退出；标题「素材库 · MusicCover Studio」、hash `#/library`；六页签文案全部存在（tabsMissing=[]）；`#app` 已渲染（bodyLen 549，含空素材库引导文案）；顶部引擎迷你状态 UVR/RVC/多人声均「就绪」；暴露 API=16 契约+ping；无 boot-error/no-bridge。**但同时出现 `OSError: [Errno 48] Address already in use` traceback**（见 R-28） | 页面可渲染；发现 R-28 |
| S27 | 双实例 pywebview 端口探针（显式 `http_port=<free>`，private_mode=False） | 两个实例分别用 55699/55701 同时启动：各自 `location.href` 指向自己的端口、无 bind 错误、页面加载并注入 API（`api:true`）；证明显式端口可消除 42001 冲突（单实例锁仍需 lead 加，防 workspace 竞争） | R-28 修复方案验证 |
| S28 | 训练校验/失败路径（临时 workspace + 真实 Applio；8.7s 人声样本） | 非法名 `../evil`、重名 `exists_model`、`sample_rate=48000`、`f0=crepe`、空 sources、伴奏源、坏 stem → 全部 0.2s 内 error + 中文原因；有效参数但素材过短（2 切片）→ 41.7s 后训练阶段失败：`RuntimeError: 模型训练失败：Training failed for model shorty...`，**半成品模型目录与 datasets 均被清理**（rvc_models 仅剩既有模型、datasets 空），保留 `logs/train_shorty_*.log` 供排查 | R-14/R-15/R-04 失败清理通过；见 R-29 错误摘要 |
| S29 | 启动器/脚本实测 | `bash scripts/dev_run_macos.sh --version` → 写 settings + 检查 dist + 输出 `0.1.0`；`bash scripts/start_macos.command --version` → 选 `engines/app-venv/bin/python` → `0.1.0`；`bash scripts/setup_macos.sh --help` exit 0；`bash -n` 三个 shell 脚本 OK；`py_compile` 两个 py 脚本 OK；`download_models.py --list` 报“所有模型依赖均已就绪” | PASS（完整安装由 infra 实跑，Windows 仅静态） |
| S30 | 六页签 GUI 导航（真实 dist + 显式空闲端口 + 真实 Api；临时 workspace） | `get_state` 经 GUI 调用成功（projects=0、tasks=7、state 12 键）；依次切 `#/library|separate|rvc|train|mixer|settings`：标题分别为「素材库/分离台/RVC 音色/人声训练/混音台/设置 · MusicCover Studio」，hash 正确、`#app` 渲染、六页签文案齐全、无 boot-error、无错误 toast；body 长度随页面变化（settings 1905 字） | PASS（QA 另做完整流程 UI + 截图） |
| S31 | 转换失败保留旧结果 + f0 校验（损坏 pth，旧 converted 存在） | `f0_method='pm'` → 0.31s error「不支持的音高提取算法：pm（可选 rmvpe / fcpe / crepe）」；损坏 pth → 4.0s error「RVC 音色转换失败：Traceback (most recent call last):（人声）」；**旧 converted 记录与文件完整保留**；stems 无残留；LOGS_DIR 无临时文件 | R-23/R-24 通过；见 R-29 |
| S32 | 拖拽上传链路 `save_upload → import`（修复后复测） | `../../evil name.mp3`→`uploads/u_deef828f/evil name.mp3`、`C:\Windows\x.mp3`→`u_.../x.mp3`、中文括号名保留、`.mp3`→`mp3`、`..`/空→`upload.bin`；坏 base64/空文件 → 中文 `RuntimeError`；import 后项目名 `'clip'`、`source.filename='clip.mp3'`、`source.rel='original/clip.mp3'` | R-32 已修（`.mp3` 无名文件失扩展名属极端边缘） |
| S33 | R-28 单实例锁 + 端口策略实测（临时 workspace，fake osascript 避免弹窗干扰） | ① 同 workspace 第一实例运行中，第二实例：打印「MusicCover Studio 已经在运行，请切换到已打开的窗口。」、调用 osascript 弹窗、**exit 4**；② 第一实例退出后同 workspace 可正常启动（exit 0、`#/library` 渲染）；③ 不同 workspace 并行：两实例各自加载（端口 56577/56589，42001 被占时回退随机端口），无 bind traceback；④ 42001 空闲时 main.py 使用 `http://127.0.0.1:42001/...`；`_find_free_port(42001)` 返回 42001。锁文件 `workspace/.app.lock` 留盘（ignored） | R-28 已修（真实 osascript 弹窗会阻塞第二实例最多 30s，自动化用例需 fake osascript 或等待） |
| S34 | 训练校验/失败清理实测（临时 workspace + 真实 Applio） | 非法名 `../evil`、重名 `exists_model`、`sample_rate=48000`、`f0=crepe`、空 sources、伴奏源、坏 stem → 均 0.2s 内 error+中文；有效参数但 8.7s 短素材 → 41.7s 后在训练阶段失败（`Training failed for model shorty...`），**无保存点→半成品模型目录与 datasets 均清理**（rvc_models 仅剩既有模型），保留 `logs/train_shorty_*.log` | R-14/R-15/R-04 失败清理通过；见 R-31 短素材边界 |
| S35 | 重任务串行信号量（lead 19:31 新增 `HEAVY_TASKS` + `MUSIC_COVER_MAX_HEAVY_JOBS` 默认 1） | 假 runner：separate 运行中 → train 提交后 `queued`（等待信号量，`queued` 现可观测），import 轻任务并行 `running`；separate 完成后 train 自动 `running→done`；顺序正确 | R-07/R-11 改进确认 |
| S36 | 前端 E11 复核 + dist 新鲜度（19:34） | `derived.ts` `F0_OPTIONS` 已移除 crepe（仅 rmvpe/fcpe），TrainPage 下拉不再出现 crepe/swift；`find web/src -newer web/dist/index.html` 为空（dist 19:31 已含最新源码；`index-Wwt3I0s2.js`/`style-Cznjxh7q.css`）；`bun run build` 通过 | E11 通过（R-25 项1） |
| S37 | infra T5 交付交叉核对（脚本/安装/仓库卫生） | 我复核：`bash -n` 三个 shell 脚本 OK、`py_compile` 两个 py 脚本 OK、`dev_run_macos.sh --version`→0.1.0、`start_macos.command --version`→0.1.0（优先 app-venv）、`setup_macos.sh --help` exit 0、`download_models.py --list` 就绪、`.gitignore` 规则、无本机路径硬编码（仅 docs 示例）、无 >5MB 非忽略文件；infra 另实跑 app-venv 创建/幂等/uv 自动安装/引擎复用/`--update/--with-models/--skip-app`/双实例与端口回退；Windows 仅静态（PS1 AST、BAT 逐行；未实机） | PASS（macOS）；Windows 未实机（已如实标注） |
| S38 | 真实 diarization 端到端（pipeline `test_pipeline.py --real-diarization`，独立 temp workspace + 真实 sherpa 模型） | 两歌手 40s（夏夜 20s + 房东的猫 20s 拼接）：separate 26.75s → `instrumental` + `speaker_A(人声 A)` + `speaker_B(人声 B)`，无 chorus（无重叠），speaker 44.1k mono/40.0s 对齐，stems/ 3 文件、项目无残留；单人 12s（multi_singer=true）→ 12.61s，真实检测 1 人降级单 `vocals`（日志「仅检测到 1 位说话人」）；fake diarization（2 人+chorus、相对路径）与不可用/异常/缺文件/坏返回等 6 类降级分支通过。另：分离模块新增 `_display_name()` 兼容旧 uploads 时间戳前缀；`_cleanup_stale_tmp` 顺序修正；`_run_uvr` 改 `start_new_session`+进程组 kill（含 ffmpeg 子进程） | PASS（真实多人声路径 + 降级路径）；与 S23 一致 |
| S39 | 前端自测（mock bridge + 本地静态服务，`/tmp/mc-flow.log`、`/tmp/mc-scenarios.log`；代理证据非独立验收） | 主流程 60 assertions 全 PASS、`JS ERRORS: none`、`CONSOLE: []`：素材库 pick_files/拖拽上传导入（含 .ncm）、顶栏切换、分离台多人声+重分离确认+旧 converted 清理+试听+删除、RVC 批量转换+试听、训练页、混音台实时参数导出/静音跳过/reveal/删轨、设置页引擎卡/刷新/打开工作区/高级设置/合规提示；firstrun 场景：缺依赖横幅/12 项缺失/一键下载后清空/引擎本体缺失不误报/保存路径重检 | 前端交互面证据（mock）；真实 pywebview 桥接由 S26/S30 与 QA ui_smoke 覆盖 |
| S40 | 最终 dist + 真实 GUI 复核（19:52，临时 workspace + 真实 Api；dist `index-DaC_MkkG.js`/`style-nwJlkoIg.css`，19:49 构建，无 src 更新） | `get_state` 经 GUI 成功；`tasks` = 7 契约任务（`convert/download_deps/export_mix/import/preview_checkpoints/separate/train`，已去掉额外 set_active_checkpoint）；models=['test01']；API 键 17（16 契约+ping）；六页签切换标题/hash/渲染全部正常（train 503 字，已无 crepe）；无 JS 错误/boot-error | 通过（最终前端构建） |
| S41 | rvc 全量自测（20:07 完成，`/tmp/rvc_selftest_full.log`；单跑无并发） | 8 tests OK / 320.9s：模型扫描/预览/convert/重复替换/active/删除安全/训练校验/软失败/真实训练 `test_06_train_small_model_and_use` 243.0s 产出 checkpoints/previews/index/active；无卡死 | PASS（rvc 模块级全量） |
| S42 | R-29②/R-37 复核（20:06 合成输入 + 截断 pth） | 截断 6MB pth：`is_valid_checkpoint_file=False`；`list_models()` 跳过该目录（[]）；真实 test01 pth valid；外部终止 res(rc=-9 + epoch/Saved/resource_tracker) → `模型训练失败：Applio 进程被外部终止（信号 9），未输出错误原因；可能是内存/显存不足或被系统终止…`；软失败仍给 `音频预处理失败：Preprocessing failed for model foo…` | R-29②/R-37 通过 |
| S43 | 真实重叠音频 diarization（20:13；20s：A 独唱 0–6s → A+B 硬混 6–14s → B 独唱 14–20s，真实人声/真实 sherpa 阈值 0.75） | 0.7s：num_speakers=2；speaker_A(solo 10.55s)、speaker_B(solo 4.47s)、**chorus(0.64s)** 三轨均 20.0s/44.1k mono 对齐；`sum(speakers)+chorus` 活跃区与原音 max diff=0；**局限**：8s 实际重叠仅 0.64s 被标为 overlap（6.5–13.5s：A 仍发声 RMS 0.31、chorus≈0、B 静音）→ 真实重叠检测覆盖有限，chorus 为辅助/实验性（与 PRODUCT §7.1 一致） | chorus 分支机制验证通过；真实对唱/齐唱质量未验证（见最终结论） |
| S44 | QA 数据核对（20:14，发现问题并要求修正） | 发现：robustness 无完整新日志、UI full 因 `ui_smoke.py` bool bug 崩溃、C 节/证据仍首轮降级路径、`@@*@@` 占位、dist 版本过期 → 已要求 QA 重跑/如实修正 | 驱动 QA 完成以下 S45 修正 |
| S45 | QA 最终修正版核对（20:17–20:18） | `docs/QA_REPORT.md` 49,893B / 20:17 / **0 占位符**；C 节按新重跑（`separate.log` Ran 5 tests OK **99.0s**，20:16；C5 如实：两歌手交替无重叠→**2 speakers 无 chorus**，coverage 89.33%/overlap 1/800/energy_ratio 1.000；chorus 分支引用 S43 真实重叠 0.64s/8s 与 PM 100s 9.47s/30s 并标“辅助/实验性”）；robustness 新日志 12/12（136.9s）；training 4/4、convert 6/6、mixer 6/6、state/import/scripts 全 PASS；UI 52/52 + 19 步 flow（`ui_smoke_report.json` at 20:08）+ 12 张降采样截图（删重复/黑屏）；证据清单齐备（`separate/evidence/multi_singer_project.json` 等） | **全部对账通过**；QA 报告诚实完整 |

---

## 3. 问题清单

### P0

#### R-01 [P0][FIXED][owner: lead] `delete_project` 等接口存在路径穿越，可删除工作区外任意目录
- **位置**：`backend/store.py` `project_dir()/delete_project()`（无 ID 校验）；`backend/bridge.py` `delete_project()` 直接透传 `project_id`；同类风险：`rvc.get_model()/delete_model()`（`model_id` 为目录名，落盘后核验）、`store.stem_path()`（`rel` 来自 project.json）。
- **证据**：隔离目录中 `store.delete_project('../../victim')` 删除工作区外 `victim/`（S7）。`delete_project('../../../../..')` 理论可波及用户目录。
- **影响**：JS API 可被前端 bug/注入/误传触发真实数据删除；`p_` 不存在也返回 `True`，无法区分。
- **修复复核（2026-12-27 19:16）**：`store.py` 已加 `is_valid_project_id/is_valid_stem_id`（`^p_/^s_[0-9a-f]{8}$`）与 `_safe_project_path`（resolve 后父目录必须等于 `PROJECTS_DIR`），`project_dir/get_project/save_project/delete_project/get_stem/remove_stem/set_active_project` 全部校验；`bridge.delete_project` 对非法 ID 经 `ValueError` reject。隔离目录复测通过（见 S7）。**遗留**：`rvc.delete_model/get_model` 的同类校验仍待 rvc 落盘核验（R-05）；`stem_path` 仍信任 `project.json` 中 `rel`（本地文件可信，暂接受）。

### P1

#### R-02 [P1][FIXED][owner: lead + pipeline/rvc] CONTRACT §6 的 `urls` 结构与 §4/downloads.py 冲突，按 §6 实现会导致下载全部失败
- **位置**：`docs/CONTRACT.md` L238 `"urls":[{mirror,url}...]`；L174 已改为 `["https://..."]`；`backend/downloads.py` `_download_to(url: str)` 直接用 `urllib.request.Request(url)`。
- **证据**：S8 传入 dict 项 → `下载失败 ... unknown url type: {'mirror'` → 返回 False。`download_missing` 会逐个 URL 尝试全部失败，`done=[]`，任务 `done` 但什么都没下。
- **修复复核（2026-12-27 19:16）**：CONTRACT §6 示例已改为 `urls: ["https://..."]`；`download_missing` 对 dict 项取 `url`；失败项汇总后 `raise RuntimeError("以下依赖下载失败…")`，Job 正确进入 `error`（S8 复测）。**仍需**：pipeline/rvc 的 `deps()` 落盘后按 §4 输出 `list[str]`（我审模块时核验）；`_download_to` 内第 127 行 `_failed_reasons` 为未用变量（清理即可）。

#### R-03 [P1][ACCEPTED-已知限制][owner: lead + pipeline/rvc] 删除运行中项目/任务不可取消；存在“幽灵项目”与孤儿进程风险
- **位置**：`backend/bridge.py` `delete_project → _kill_project_jobs`（注释“Jobs cannot be interrupted safely”）；`backend/jobs.py` 线程为 daemon，无取消事件/进程组管理；`backend/main.py` 关闭窗口无清理；`store.save_project` 会 `mkdir(parents=True)`。
- **影响**：用户在分离/转换/训练中删除项目：任务继续运行并可能在删除后 `save_project` 重建项目目录（无音频或半成品）→ 素材库出现幽灵项目；训练/转换子进程继续占用 CPU/磁盘；关闭窗口时子进程可能孤儿化并继续写 workspace。
- **建议**（按成本排序）：
  1. 模块在关键写回前检查项目仍存在（`store.get_project` 为 None 则中止并清理自己的临时产物）；
  2. `JobManager` 增加 per-job `cancel_event`/`cancel(job_id)`，runner 轮询/子进程 terminate（先 SIGTERM，超时 SIGKILL；Windows `taskkill /T /F` 或 `CREATE_NEW_PROCESS_GROUP`）；`bridge.delete_project` 先 cancel 相关任务再删除；`main.py` 退出时取消/终止子进程；
  3. 至少在契约/UI 中禁用“运行中删除”或二次确认，并让前端在 job 运行期间禁用删除按钮。
- **修复复核（2026-12-27 19:16，19:22 更新）**：lead 已实现 `JobManager.active_for_project()` 与 `active_for_model()`；`bridge.delete_project/delete_stem` 对有 queued/running 任务的项目直接拒绝并返回中文提示；`bridge.delete_model` 对运行中 convert/train 模型同样拒绝（S10/S15 实测）。模块侧：separation/mixer 在写回前 `_ensure_project_alive` + `_cleanup_ghost`，中途项目被删会取消并清理幽灵目录（S18 代码核验）；rvc/training 依赖 bridge 拒绝删除。**仍遗留**：① 关闭窗口/应用退出时终止子进程与清理临时文件（lead 记入遗留；separation 的 audio-separator、rvc 的 Applio 均无窗口关闭联动，仅靠 daemon 线程与子进程组）；② 真正的取消能力仍无（任务不能手动取消；UI 运行期间禁用删除/提交）；③ `run_applio` 超时缺陷见 R-22。

#### R-04 [P1][FIXED][owner: rvc] Applio CLI 运行期失败仍退出码 0 —— 若只看 `returncode` 会把失败当成功
- **位置**：`rvc/Applio/core.py` `run_preprocess_script/run_extract_script/run_train_script/run_index_script` 失败时 `return "Preprocessing failed for model ..."` 等字符串，click 命令 `click.echo(result)` 后 **exit 0**。
- **证据**：读 `core.py` L382–640；`bin/train` 旧脚本同样只 `set -e` 依赖退出码（旧脚本对此也脆弱）。
- **要求**：`backend/training.py`/`rvc.py` 调用 `core.py` 时必须：
  - 合并 stdout/stderr 并匹配失败文案（`failed for model`、`Failed`、`Traceback` 等）且/或校验预期产物（`sliced_audios`、`extracted`、`*.pth`、`*.index`、输出 wav 存在且非空、时长合理）；
  - 训练失败要把 Applio 日志尾部写进 `job.log` 并 `raise RuntimeError("训练失败：<可读原因>")`，让 Job 状态为 `error`；
  - 注意 `core.py train` **内部已调用 `run_index_script`**（还可能静默失败），模块需校验 `.index` 是否生成；重复调用 `core.py index` 可接受但需同样校验；
  - `--save-every-weights` 默认 True（`is_flag`），Applio 在 `epoch % save_every_epoch == 0` 以及最后一轮保存 `<name>_<e>e_<s>s.pth`；试听应针对全部实际产出的 save 点生成；
  - 进度解析：训练 stdout 有 `name | epoch=N | step=M | ...` 行（flush），stderr 有 tqdm `epoch=N | step=M`；正则 `epoch=(\d+)` 可用，注意取第一个匹配并防止 `lowest_value=(epoch N ...)` 干扰（其为 `epoch ` 无 `=`）。
- **修复复核（S24，代码核验）**：`rvc.run_applio` + `rvc.applio_failure` 已实现软失败扫描；training 四个阶段均校验产物（`sliced_audios`/`extracted`/`filelist.txt`/`*.pth`/`*.index`/试听文件），失败抛中文 `RuntimeError` 并附日志尾部；`_train` 解析 `epoch=(\d+)` 单调映射 36→86%，并实际调用 `core.py index` 校验 `.index`；`_cleanup_intermediates` 清理中间产物。**真实训练整流程仍待 QA/rvc 实测**（本机完成代码核验 + 预览/转换实跑）；另 `run_applio` 超时缺陷见 R-22。

#### R-05 [P1][FIXED][owner: rvc] RVC 模型 ID / 路径安全待核验（`get_model`/`delete_model`/`checkpoint_audio`/预览路径）
- **复核结果（通过，S20/S21）**：`rvc._clean_model_id` 拒绝空/超长/非法字符/`.`/`..`/前导点；`model_dir()` 要求 `resolve()` 后父目录 == `rvc_models_dir`；`delete_model` 仅删该目录；`_resolve_preview_rel`/`_find_index_rel` 均校验位于模型目录内；`training.validate_model_name` 禁 `/ \ : * ? " < > |`、控制字符、前导点、`G_/D_` 前缀、`.pth/.index` 后缀，并校验 resolved 父目录 == `rvc_models_dir` / `DATASETS_DIR`；实例化测试（S21）全部拒绝且工作区外 victim 完整；`set_active_checkpoint('../../x')` 被拒（S20）。

#### R-06 [P1][FIXED][owner: pipeline] 音频缓存失效：重新分离后同名文件必须刷新
- **实现复核（`backend/media.py` 已落盘）**：缓存键 `(CACHE_VERSION, abs_path, mtime_ns, size, inode, PEAK_POINTS)` → 同路径重写会失效；磁盘缓存 `WORKSPACE/cache/audio`，LRU 上限 400 项/600MB；payload `{b64, peaks(1500 点,0..1), duration, format:"mp3"}`；mp3 192k 立体声 44.1k；缓存首次生成后 5ms 命中。**实测**：覆盖同路径后 b64/peaks/duration 全部刷新（S12）；212s 歌曲 4.86MB→b64 6.49MB、首调 1.9s（S13）。`bridge.audio` 错误可读。**备注**：`_cache_lock` 在整个 ffmpeg 编码期间持有（首次并发加载多轨会串行，首调 1.9s×N；功能正确，可在后续优化为 per-key 锁）；`write_wav_pcm16` 临时文件名仅毫秒+取模，极端同毫秒同目标并发写有理论碰撞（低风险）；stems 清理/中间产物仍待 separation 落盘核验。

#### R-07 [P1][FIXED][owner: lead + pipeline/rvc] 同项目并发任务存在数据竞争（桥接层互斥）
- `JobManager.submit` 立即起线程、无并发上限（status `queued` 实际不可观测）；16GB M4 上同时 train+separate/convert 易 OOM/极慢。
- 同项目：两个 separate 并发、separate 与 convert 并发、convert 与 delete_stem 并发等可能交叉写 `stems/` 与 `project.json`（store 只有单次读写锁，无项目级事务/任务锁；`store.save_project` 整对象覆盖会丢并发修改）。
- **修复复核（19:22，19:34 更新，S22/S35）**：① lead 在 `bridge.submit` 加 `_submit_lock`，对 `project_id` 与 `sources[].project_id` 做 queued/running 互斥，命中抛中文错误；实测同项目 5 类任务全部被拒、异项目/import 正常、完成后恢复。② 19:31 新增 `HEAVY_TASKS={separate,convert,train,preview_checkpoints}` + `Semaphore(MUSIC_COVER_MAX_HEAVY_JOBS 默认 1)`：不同项目的重任务默认串行（第二个保持 `queued`，`queued` 现可观测，S35 实测），避免 16GB 机器 OOM；import 等轻任务可并行。separation 另有 per-project `_project_lock`。**残留（接受/记录）**：① `export_mix`/`download_deps` 不在 HEAVY_TASKS（导出可与推理并行，内存峰值较高但通常可接受）；② 直接调用 `JobManager.submit`（非 bridge）不受项目互斥保护（内部/测试路径）；③ 训练页若用 preview 参数引用另一项目，仅 sources 受保护（影响小）；④ 设置 `MUSIC_COVER_MAX_HEAVY_JOBS>1` 可放宽并行（用户自担 OOM 风险）。

### P2

#### R-09 [P2][FIXED][owner: lead] UVR 自动探测未覆盖开发布局 `../envs/uvr/bin/python`
- `config._venv_python` 只查 `<base>/.venv/bin/python`、`<base>/venv/bin/python`；dev 布局是 `envs/uvr/bin/python`（无 `.venv`）。
- 现状因启动解释器即 UVR 环境（`sys.executable` 兜底）而碰巧成功；若以独立 bridge venv（infra 的 setup 脚本所建）启动且 `settings.json` 为空，则 `uvr_python=''`，UVR 显示不可用。
- **修复复核（2026-12-27 19:16）**：`_uvr_candidates` 已增加 `../envs/uvr/bin/python`（Win 为 `Scripts/python.exe`）直连候选；用 `rvc/Applio/.venv/bin/python` 在全新 workspace 下复测得到 `uvr_python='/Users/music/tool/envs/uvr/bin/python'`，不再依赖 `sys.executable` 兜底。未去重（无害）。

#### R-10 [P2][FIXED][owner: lead] downloads 细节：探测缓存、空目录、静默吞导入错误
- **修复复核（19:18）**：`downloads.invalidate_cache()` 已加，`bridge.save_settings` 与 `download_deps_task` 结束均调用；`_extract` 已用 `filter="data"`（`TypeError` 回退旧 Python）；`_failed_reasons` 已删。**仍存（低优先）**：`engine_status` 未设置 `uvr_models_dir` 时 `Path("")`=cwd（语义脆弱，建议显式判空）；`_load_modules` 静默吞导入错误（bridge `task_errors` 可部分体现，deps 为空不提示）；`ffmpeg_bin(resolved)` 忽略入参。

#### R-11 [P2][ACCEPTED][owner: lead] JobManager 细节
- **已改进（19:31）**：`queued` 状态现可观测（重任务信号量等待期）；`HEAVY_TASKS` 串行化（S35）。**仍存（低优先）**：`_jobs` 与日志常驻内存无上限（单 job 日志上限 1200 行；建议保留最近 N 个）；`manager.list(limit)` 对 `limit=0`/负数/超大值语义未定义（bridge `int(limit or 20)`，`_order[-0:]` 返回全部；建议 clamp 1..100）；`_run` 中 `job.status/progress/result` 有若干无锁赋值（轮询可能看到瞬态不一致）；错误文案 `TypeName: msg` 对无消息异常可读性一般（前端 humanizeError 已兜底）；`active_for_project/active_for_model` 读 `job.status` 未持 job 锁（良性竞态）。

#### R-12 [P2][ACCEPTED][owner: lead] bridge 细节
- `save_upload`：无大小上限（整段 base64 已在内存），拖入大 WAV 可能卡死桥；建议限制（如 ≤300MB 解码前检查长度）并返回可读错误；`base64.b64decode` 失败信息不友好。
- `pick_files`：异常时返回 `[]`（仅写 `task_errors`），用户无感知；建议抛可读错误或前端提示。
- `get_state`：`engine_status` 异常时返回 `engines={"error": ...}` 而非 `{uvr,rvc,diarization}` 形状；前端必须防御 `engines.uvr?.ok`，否则白屏（审查前端时核验）。
- `get_state` 首次同步探测子进程（`import audio_separator` 等），极端慢环境可能阻塞首屏；可考虑缓存 + 前端 loading。
- `jobs(limit)` 的 `int(limit or 20)` 对非数字入参抛 ValueError；`set_active_project(None)` 传 null 时 store 允许清空（与 `project_id: str` 契约略宽，可接受）。
- `reveal(path)` 接受任意路径；本地应用风险低，建议仅允许 workspace 内或已存在路径。

#### R-13 [P2][OPEN][owner: lead + qa] pywebview 实测行为（影响 QA 的 UI 冒烟脚本）
- 本地 dist 由 pywebview 自动以 `http://127.0.0.1:<随机端口>` 提供（即使 `webview.start(http_server=False)`；`url=` 传本地路径）；ES module 正常加载。当前系统代理（HTTP/HTTPS=127.0.0.1:7897）下无 502，因为系统代理例外含 `127.0.0.1/localhost` 且 main.py/config 设置了 `NO_PROXY`。
- **`evaluate_js` 不 await Promise**：`(async () => ({...}))()` 返回 `{}`；`--test-js` 脚本必须**同步返回**（如 `JSON.stringify({...})`）或设置 `window.__x` 后再同步读取。
- `--test-js` 的 `evaluate_js` 与 `destroy()` 从后台线程调用在本机可用；首轮探针中“async IIFE 内 await API 调用”曾出现窗口不退出（>60s，需手工 kill）——建议 QA 冒烟脚本避免 async IIFE，改用同步返回值 + 轮询/分步注入。
- API 抛异常时：JS `await` 会 reject，错误串为 `RuntimeError: <msg>`（可读）；Python 侧 stderr 会打印 traceback（略噪，无害）。
- 窗口关闭/`confirm_close` 未处理运行中任务；见 R-03。

#### R-14 [P2][FIXED][owner: rvc] Applio 预训练按需下载写死 huggingface.co（不读 HF_ENDPOINT）
- `rvc/lib/tools/prerequisites_download.py` `url_base = "https://huggingface.co/..."`；`downloads.py` 的 `RVC_PRETRAINED` 只覆盖 40k 的 `f0G40k/f0D40k`。
- 若训练页/参数允许 `sample_rate=32000/48000`，`core.py train --pretrained` 会触发 Applio 现场下载对应 f0G32k/48k，国内网络可能超时/失败且不走镜像；建议：① 训练参数校验并默认/只开放 40000（契约默认 40000），或 ② `deps()` 补齐 32k/48k 并在 downloads 中走镜像，或 ③ 明确文档说明并测试失败提示。
- **处理方式（已复核）**：`training.py` 将采样率限制为仅 40000 Hz（32k/48k 报中文错误），f0 仅 rmvpe/fcpe，`_check_pretrained` 预检 contentvec / f0G40k / f0D40k / rmvpe|fcpe；`rvc.applio_env` 额外传 `HF_ENDPOINT=https://hf-mirror.com` 兜底；契约已同步。**遗留文档同步**：`docs/PRODUCT.md` 仍写训练页支持 32k/48k 与 swift（R-25，已通知 pm/前端/lead）。

#### R-15 [P2][FIXED][owner: rvc + pm] 训练产物与 workspace 体积
- 实测既有模型 `models/rvc/test01`：2 个 checkpoint 共 ~106MB（每个 ~53MB），另有 `sliced_audios` 5.1MB、`extracted` 4.8MB、`eval` 0.75MB、`index` 4.9MB；约 121MB/2 epochs。
- 默认 60 epochs、每 10 轮保存 → 6 个 save 点 ≈ 320MB+，加 `G_2333333.pth`/`D_2333333.pth`（`--save-only-latest` 仍会留一份断点，约 100MB）与训练集；需在训练结束后清理临时文件（数据集拷贝、转换临时 wav、`sliced_audios/extracted/f0/f0_voiced/eval` 视是否保留断点续训决定），至少文档说明磁盘占用并给出“清理中间文件/旧 checkpoint”入口或删除模型即整目录清理。
- **实现核验（19:31 更新）**：成功与“已有保存点后失败”均清理 `sliced_audios/f0/f0_voiced/extracted/eval/filelist.txt/training_data.json/G_*.pth/D_*.pth`，保留推理 ckpt、index、previews、reference.wav、config/model_info 与 `WORKSPACE/datasets/<name>/`；**无任何保存点的失败**回滚模型目录+数据集（可同名重试）；**已生成保存点后失败**保留保存点并在 `rvc_state` 标 `incomplete=true`，同名重训会先清理该未完成模型再重训（与 PRODUCT “保留已生成保存点”对齐）。**仍需**：README/INSTALL/QUICKSTART 写明训练集保留与可手工清理；QA 真实训练后记录模型目录/workspace 实际体积与耗时；`incomplete` 未暴露在 Model/UI（见 R-34）。

#### R-16 [P2][FIXED][owner: infra] 仓库卫生：尚无 `.gitignore`；`workspace/` 含本机绝对路径 settings 且未被忽略
- 当前 `git status`：`backend/ docs/ tests/ workspace/` 均未跟踪；`workspace/settings.json` 写有 `/Users/music/tool/...`。一旦 `git add -A` 会把本机路径、测试音频/大文件/模型误提交。
- **复核（S16 + infra T5 交付）**：`.gitignore` 已落盘并经 `git check-ignore` 逐项验证：`/workspace/`、`/engines/`、`/envs/`、`node_modules/`、`__pycache__/`、音频/模型/权重类、密钥忽略；`web/dist/index.html`、`web/dist/assets/*.js`、`docs/screenshots/*.png`、`backend/*.py`、`scripts/*.sh`、`web/src/*.ts` 保留。infra 实跑：全新 `engines/app-venv`（24 包）、幂等跳过、uv 自动安装分支、已有引擎复用、`--update/--with-models/--skip-app/--help/未知参数`、启动器回退链、单实例/端口回退联调、`configure_settings.py` venv resolve bug、bash 3.2 中文变量 bug 均修复/验证；Windows 仅静态（PS1 AST 解析 OK、CPU requirements 生成逻辑验证；未实机）。`engines/app-venv` 留在本机（97MB，ignored）。**最终提交前复核**：`git status`/`git diff --stat` 确认无大文件/密钥（当前排除 ignored 后无 >5MB 文件；`web/dist` 376KB、`tests` 836KB、`docs/screenshots` 0B 待 QA 填充）。

#### R-17 [P2][ACCEPTED-文档补充][owner: lead + pm] 契约歧义待明确（多数已由实现/裁决明确，建议补入 CONTRACT/文档）
1. `separate.options`：实现默认 `hq3/dereverb=true/denoise=true/multi_singer=false`，非法 `vocal_model` 中文报错，布尔接受 true/false 字符串；`stem_ids` 顺序 = instrumental 在前、speakers 按 A/B、chorus 最后。✔ 已明确（建议写入 §4）
2. `import` 多路径部分失败：实现为**整批前置校验 + 任一失败回滚本次已创建项目**（严格原子）；QA B4 只测单文件非法，符合；建议写入 §4 或说明可接受。
3. `convert` 命名/替换：`converted_<源stemid>_<模型slug>_<checkpoint短id>.wav`；**19:25 后替换规则 = 同 `(source_stem_id, model_id)` 只保留最新一次（换 checkpoint/参数也替换旧轨），不同模型/不同源共存**（与 PRODUCT 4.3 一致）；CONTRACT §4 仍写“同源+同模型+同 checkpoint 重复转换先删旧文件”，请 lead 更新为“同源+同模型只保留最新”；失败时旧记录/旧文件保留到新音频就绪后才替换（R-23 已修）。模型名 slug 化。✔
4. `delete_stem`：bridge 级联删除 converted（实现）；不存在 stem 返回 `True`（QA 允许 true/false）；建议写入 §5。
5. `export_mix`：空 tracks/全 muted → 中文报错；muted 不计入长度；同秒冲突追加 `_1..`；削波仅警告+裁剪（不自动归一化）；`rel` 相对项目、`path` 绝对。✔ 已明确（建议写入 §4）
6. `audio()`：`peaks` 固定 1500 点（0..1）；mp3 192k 立体声 44.1k；实测 212s→4.86MB/b64 6.49MB/首调 1.9s（S13）；`format` 恒为 `"mp3"`。✔ 建议写入 §5
7. `delete_model`：仅允许删 `rvc_models_dir` 下目录（S21）；`G_/D_` 无有效检查点的模型目录不列出，也不会被删。✔
8. 训练模型名：trim、≤64 字符、禁 `/ \ : * ? " < > |`/控制字符/前导点/`G_/D_` 前缀/`.pth/.index` 后缀；同名已存在 → 报错（不覆盖）；`source` 由 rvc_state `source` 判定，训练模型写 `trained`，其余默认 `imported`。✔ 建议写入 §4/§3
9. `training` 进度：准备训练集 0–6% → 预处理 7–16% → 提取 16–36% → 训练 36–86%（随 epoch）→ 索引 88% → 试听 90–99% → 100%；结果含 `model_id` + `checkpoints/previews/index_rel/active_checkpoint_id/dataset_duration/elapsed_s`（超集）。✔ 建议写入 §4
10. `state`：convert/train 不改 `state`（保持 `separated`）；删除全部 stem 后不回退（`state` 仍 `separated`，前端按 `stems` 判断）；`delete_stem` 只删对象不重置 state。建议写入契约/前端按 stems 判断。

#### R-18 [P2][FIXED][owner: lead + rvc] `delete_model` 没有运行中任务保护
- `bridge.delete_model(model_id)` 直接调用 `rvc.delete_model`，未像 `delete_project` 那样检查 queued/running 任务；训练（`train` 的 `name`）或转换（`convert` 的 `model_id`）进行中删除同名模型，可能删掉正在写入的目录导致任务异常/半成品/模型元数据错乱。
- **修复复核（19:18）**：`JobManager.active_for_model()` 已实现（train 比对 `name`，其余比对 `model_id`），`bridge.delete_model` 命中即拒绝；假 convert/train 任务实测拒绝生效（S15）。

#### R-19 [P2][FIXED][owner: lead + qa + rvc] `engines.rvc.pretraineds` 多出 `swift`，与 CONTRACT §5 示例及 QA 断言不一致
- 证据：`downloads.RVC_PRETRAINED` 含 `swift`（`predictors/swift.onnx`），`engine_status().rvc.pretraineds` 返回 6 键；CONTRACT §5 示例与 `tests/test_state.py` `RVC_PRE` 只列 5 键（contentvec/rmvpe/fcpe/f0G40k/f0D40k），QA A2 实测 `AssertionError: Items in the first set but not the second: 'swift'`（S11）。
- 影响：QA state 用例必失败；前端若遍历 pretraineds 展示需与契约一致。
- **裁决与复核（19:18）**：lead 采纳方案①——CONTRACT §5 已补 `"swift": true`（6 键），已通知 qa 更新 `RVC_PRE`；模块落盘后重跑 state 用例复核。

#### R-20 [P1][FIXED][owner: lead] pywebview 将 `Api` 的公开属性 `window`、`manager` 暴露给页面 JS，超出契约 API 面
- **证据**：真实 `main.py --test-js` 中 `Object.keys(window.pywebview.api)` 除契约方法外还有 `manager`（可调 `submit/get/list/active_for_project/active_for_model`）与 `window`（可调 `load_url/load_html/evaluate_js/run_js/create_file_dialog/destroy/...`）（S14）。原因：pywebview `util.get_functions()` 递归暴露所有不以 `_` 开头的公开属性。
- **影响**：① 页面脚本（含未来任何注入/第三方脚本）可调用 `api.window.load_url(...)` 把 webview 导航到任意外部页面，而 pywebview 的 js_api 在导航后仍注入 → 外部页面可调用全部桥接方法（含删除项目/模型、读取音频）；② 暴露面与契约 §5 不一致，QA 若断言 API 键集合会失败；③ `manager` 绕过 bridge 的校验/包装。
- **修复复核（19:18）**：lead 已改为 `_window/_manager/_task_errors/_runners`（main.py 同步 `api._window`）。真实 GUI 复测 `Object.keys(window.pywebview.api)` = 16 个契约方法 + `ping`，`extra=[]`。**建议 QA 在 ui_smoke 中加断言**：暴露键集合 == 契约方法 + ping。

#### R-21 [P2][ACCEPTED-待优化][owner: frontend + pipeline] 音频内存/体积实测（非缺陷，记录限制）
- 实测 212s 歌曲：mp3 预览 4.86MB → base64 6.49MB；首次生成 1.9s，命中缓存 5ms；后端 maxRSS 61MB（S13）。
- 前端：payload LRU 上限 16 条（mp3 base64 字符串，约 16×6.5MB≈100MB 上限）；`AudioContext.decodeAudioData` 后每条 44.1k 立体声 float32 约 98MB/4.5min 歌曲；混音台同时加载 3–4 轨 ≈ 300–400MB 内存（16GB 机器可接受，但不宜同时开 10+ 轨）。建议：混音台切换项目/卸载时释放 AudioBuffer 与节点；QA 性能测试记录实际内存；文档提示 16GB 内存建议。

#### R-22 [P1][FIXED][owner: rvc] `run_applio` 的 timeout 在子进程不关闭 stdout 时不会生效
- **位置**：`backend/rvc.py` `run_applio()`：`for raw in proc.stdout:` 阻塞读取直到 EOF，`proc.wait(timeout=timeout)` 在其后；若 Applio/worker 卡死且不关闭管道，循环永不结束，convert（1800s）/preview（1200s/个）/train（21600s）的超时参数形同虚设。
- **对比**：`separation._run_uvr` 使用 `threading.Timer(_UVR_TIMEOUT, _kill)`，能正确超时。
- **修复复核（19:25）**：`rvc.run_applio` 已加 `threading.Timer(timeout, _on_timeout)`（置 `timed_out` 并 `_kill_process_tree`），读取循环结束后若 `timed_out` 抛 `RuntimeError(f"{stage}超时…")`；`finally` cancel timer；另将 `proc.wait(timeout=30)` 作为收尾兜底。代码核验通过（实际卡死场景未刻意注入；由 QA 超时用例/正常训练间接覆盖）。

#### R-23 [P2][FIXED][owner: rvc] convert 替换旧结果失败时磁盘记录悬空
- **位置**：`rvc.convert_task`：每个源轨先删除旧 converted 文件并从内存 `project["stems"]` 移除旧记录，但 `store.save_project(project)` 仅在新转换成功后调用；若本次转换失败（Applio 错误/磁盘不足/超时），磁盘 `project.json` 仍保留旧 converted 记录，而旧音频文件已被删除 → `audio()` 报“音频文件已丢失”，混音台出现空轨。
- **修复复核（19:25）**：convert 改为先写临时 wav（`LOGS_DIR/convert_<job>_<idx>_<src>.raw.wav` / `.44k.wav`），成功后删除旧 converted 文件/记录，再 `os.replace` 新文件到 `stems/`，最后 `save_project`；失败时旧转换与 project.json 保持不变，临时文件在 `finally` 清理（代码核验）。同源+同模型（任意 checkpoint）替换，与 PRODUCT 对齐。

#### R-24 [P2][FIXED][owner: rvc] `convert` 的 `f0_method` 白名单含 Applio 不支持的值
- **修复复核（19:25）**：白名单已收窄为 `("rmvpe","fcpe","crepe")`（与前端 F0_OPTIONS 一致；19:25 前 `pm/harvest/rmvpe_gpu` 会 click 退出码 2）。训练侧仍仅 rmvpe/fcpe（R-25 待前端训练页去掉 crepe 选项）。

#### R-25 [P2][WIP][owner: lead + pm + frontend] 文档/契约与实现同步项
1. **已对齐（19:31）**：`docs/PRODUCT.md` 已改为训练采样率固定 40k、f0 仅 rmvpe/fcpe（32k/48k/swift/crepe 列后续规划）；前端 `F0_OPTIONS` 移除 crepe（仅 rmvpe/fcpe），TrainPage 不再暴露 crepe/swift，dist 19:31 已重建（S36，E11 通过）；CONTRACT/README/QUICKSTART 一致。
2. 训练失败保留保存点：**已实现**（19:27 training：已有保存点则保留并标 `incomplete=true`，可同名重训覆盖；无保存点才回滚，见 R-15）；PRODUCT 文案已对齐。
3. `docs/PRODUCT.md` 写训练素材“转换轨不建议/不允许”；`training._ALLOWED_SOURCE_KINDS` 允许 `converted`（前端可能已排除）。统一即可（允许不伤功能，建议文档写“不推荐”）。
4. `docs/PRODUCT.md` 提到「模型存在但无可用保存点（仅 G_/D_）」提示；`rvc.list_models` 对无有效 checkpoint 的目录直接不列出，此状态不会出现（可接受，文档可删或后续增强）。
5. `CONTRACT §4 convert` 已由 lead 更新：命名 `converted_<源stemid>_<模型slug>_<checkpoint短id>.wav`；替换口径 `(source_stem_id, model_id)` 唯一、失败不得悬空；实现一致（S20/S31）。
6. `CONTRACT §5` 移除 diarization `num_speakers` 后与实现一致；`engines.uvr.aux` 为额外字段（前端已用，可在契约注明）。
7. `CONTRACT §4 import/separate` 仍未写入“整批原子回滚”“options 默认值/非法值”“export_mix 空轨/全静音报错、muted 不计长度、同秒后缀”“peaks=1500、mp3 192k”“state 在删光 stems 后保持 separated”等已实现约定（见 R-17），建议交付前补一段，避免文档与实现漂移。

#### R-26 [P2][ACCEPTED][owner: lead] `bridge.submit` 未校验 params 为 dict
- `api.submit('import', 'not-a-dict')` 在 `_touched_projects` 中触发 `AttributeError: 'str' object has no attribute 'get'`（非中文、非 RuntimeError）；前端始终传对象，风险低。建议 `if not isinstance(params, dict): raise RuntimeError("参数格式错误：应为对象")`。另 `_touched_projects` 对 `sources` 非 list 已用 `or []` 兜底，迭代 dict 时 `isinstance(src, dict)` 保护，安全。

#### R-33 [P2][FIXED][owner: rvc] 同名“未完成模型”重训时，后续依赖检查失败会先删掉旧保存点
- `training.train_task` 顺序：`_resolve_sources` → `_resolve_preview_param` → `_check_new_model`（发现 `incomplete=true` 旧模型即删除其目录/数据集/state）→ `require_rvc_env` → `_check_pretrained` → `ensure_disk_space`。若用户重训同名未完成模型时恰好缺预训练/引擎失效/磁盘不足，旧保存点已被删而新训练未开始 → 丢失上次成果。
- **建议**：把 `require_rvc_env` / `_check_pretrained` / `ensure_disk_space` 放到 `_check_new_model` 之前（或先做只读校验、确认可训练后再清理旧 incomplete 模型）。属小改，不阻塞主流程（正常环境不触发）。

#### R-34 [P2][WIP][owner: rvc + frontend + pm] 训练失败保留的保存点未在 Model/UI 标注 `incomplete`
- `training` 在 `rvc_state` 写 `incomplete=true`（仅 `_check_new_model` 重训覆盖时使用）；`rvc._build_model` 未把 `incomplete` 输出到 Model，前端模型卡片也无法提示“未完成训练/可能缺索引或试听”。用户看到的是一个普通模型（有部分保存点，可能无 index/preview），靠 job 失败提示与日志理解。
- **建议**（可选）：`_build_model` 透出 `incomplete: bool`；TrainPage 模型卡片显示“未完成训练，可重训或补生成试听”；或保持现状并在 README/QUICKSTART 说明“失败后已保留的保存点会出现在模型列表，可先试听/使用或同名重训覆盖”。不阻塞。

#### R-35 [P2][ACCEPTED-风险][owner: lead + pm + qa] 两个 MPS 训练并发时可能互相卡死（环境级）
- **现象（19:39–19:45 实测）**：QA 的 `qa_mini` 训练（`core.py train` + worker）与 rvc 的 `测试小模型` 训练同时运行时，两者 worker 均从 19:39 起停在 epoch 5 末尾（QA 日志最后 `epoch=5 | step=69 | batch=13/14`、模型目录只有 `G_/D_2333333`、无 5e 保存点），进程状态 `U`；`sample` 显示 worker 阻塞在 Metal `IOGPUCommandQueueSubmitBuffers`（GPU 提交挂起）。停掉一个/单独重跑后正常（rvc/pipeline 单训练均通过）。
- **影响**：同一应用实例内已有单实例锁 + `HEAVY_TASKS` 串行信号量（默认 1），正常不会并发两个训练；仅当用户以不同 `MUSIC_COVER_DATA` 同时开两个实例并各自训练、或同时运行其它 MPS 任务时可能触发；表现为任务长时间无进度、不报错（无超时语义在训练内除 6h 外）。
- **建议**：① README/INSTALL/QUICKSTART 风险清单明示“一次只跑一个重任务；不要同时开两个实例做训练/转换（MPS 并发可能卡住）”；② QA 报告记为环境风险（并发测试时避免双训练，或用 `MUSIC_COVER_MAX_HEAVY_JOBS=1` 单实例串行）；③ 可选改进：训练进度超过 N 分钟无输出时在 UI 提示“可能被其它 GPU 任务阻塞”，或对 `core.py` 单训练加外部 watchdog（当前 6h 超时无法覆盖 GPU 挂起语义外的静默停滞——注意 R-22 的 Timer 仍会在 6h 后 kill，但用户需等很久）。

#### R-36 [P1][FIXED][owner: rvc] 传 `--save-every-weights` 反而关闭保存点：Click 对 default=True 的 flag 是“取反”语义
- **现象（QA 19:44 训练实测 + rvc 定位，19:44 修复）**：`training._train` 曾显式传 `--save-every-weights`；Applio `core.py` 中该选项为 `click.option("--save-every-weights", is_flag=True, default=True)`——在命令行**出现**该 flag 时 Click 将其置为 **False**。结果：epoch 5 只保存 `G_2333333.pth`/`D_2333333.pth`（断点），**未生成 `qa_mini_5e_70s.pth` 推理保存点**；按 60 epochs/每 10 轮将只剩最后一轮保存点 → “每个保存点试听/选取”退化为 1 个点。
- **修复（19:44，已复核代码）**：`training.py` 移除 `--save-every-weights` 传参，保留默认 True；注释说明原因。rvc 用 Click CliRunner + 真实训练验证：传 flag → argv[10]="False"；不传 → "True"。当前 QA 重跑训练（19:49:40 起）应在 epoch 5 产出 `qa_mini_5e_*.pth`，待确认。
- **教训/回归**：`tests/test_training.py` E1 断言 `>=2 个保存点且含最终 epoch` 可捕获此问题；rvc selftest/QA 训练均需保留该断言；建议 Applio 侧改为显式 `--no-save-every-weights` 或去掉 default=True flag（外部项目，本地已规避）。
- **附带 P2（错误可读性）**：训练进程被系统强杀/崩溃且未打印错误行时，`applio_failure` 回退到 tail，可能把 tqdm 进度行 + `resource_tracker` 警告当成错误摘要（QA 首轮见 `模型训练失败：epoch=7 | step=87 ... /Users/.../resource_tracker.py...`）。建议从 tail 过滤 tqdm 进度行（含 `%|`/`it/s]`）与 `resource_tracker`/`UserWarning`，无有效错误时提示“Applio 进程异常退出（可能内存不足或被系统终止），请查看日志/降低 batch 重试”。

#### R-37 [P2][FIXED][owner: rvc] 截断/半成品 `.pth` 可能被当作可用保存点
- **场景**：训练 worker 在 `extract_model` 写 `<name>_<e>e_<s>s.pth` 过程中被系统/外部终止（QA 19:49 轮在 epoch 5 后遭遇内存高压终止；该轮 5e 点是否完整无法事后验证，因随后同名重训清理了目录）。`rvc.scan_checkpoints` 仅按文件名正则 + `is_file` 判定，未校验文件完整性；`training.py` 的失败保留逻辑会把部分文件当保存点保留（`incomplete=true`），用户试听/转换时才会遇到 pth 损坏（R-29 会给可读错误，但体验差）。
- **修复复核（20:02，rvc）**：新增 `rvc.is_valid_checkpoint_file()`（size ≥ 5MB 且 `zipfile.is_zipfile`，兼容 legacy torch pickle 头）；`scan_checkpoints` 跳过不完整文件（list/get_state 不列）；training 无有效保存点时日志列出被忽略坏文件；失败保留基于 scan → 截断文件不被保留。rvc 单测：截断 6MB + 4KB 假 pth → invalid、scan=[]、get_model None；真实 test01 pth 通过；5.1MB 合法 zip 假 pth 保留逻辑仍工作。待我最终代码抽查（已读说明，无新风险）。

#### R-38 [P2][FIXED][owner: rvc] 训练进程被外部/系统终止时错误摘要仍为进度/保存行（R-29 残余）
- **实测（QA 19:49 轮）**：worker 在 epoch 5 后被杀（swap 15.5GB/16GB 高压；无 Traceback/异常行、core.py 未打印 Training failed 行，rc != 0），`applio_failure` → `_failure_detail` 第 4 步回退 `lines[-3:]`，Job.error 变成 `模型训练失败：qa_mini | epoch=5 | step=70 | ... / Saved model '.../G_2333333.pth' / Saved model '.../D_2333333.pth'`，不含“进程异常退出/可能内存不足”提示。
- **修复复核（20:02，rvc）**：`applio_failure` 返回 `(detail, concrete)`；rc != 0 且无异常/soft/errors 时输出 `Applio 进程被外部终止（信号 9）/异常退出（退出码 N），未输出错误原因；可能内存/显存不足或被系统终止…`；`_is_failure_noise` 覆盖 tqdm/`resource_tracker:`/`warnings.warn`/`UserWarning`；单测 rc=-9 进度行场景摘要不含 Saved/epoch/resource_tracker；损坏 pth 仍给出 `PytorchStreamReader failed...`。✔

#### R-39 [P2][ACCEPTED-已缓解][owner: qa + lead] 训练/重任务在内存高压下被系统终止（环境风险，非逻辑缺陷）
- QA 19:49 轮训练：swap 15.5GB/16GB、4+ UVR 与其它测试并发，worker 在 epoch 5 后被终止（无异常行）；R-15 保留策略保留 5e 保存点（incomplete）、清理 1260MB 中间件；QA 19:56 低负载单跑：**PASS 4/4（214.6s）**，epoch 5 产出 `qa_mini_5e_70s.pth`（17s/epoch）、epoch 10 产出 `10e_140s.pth`、`qa_mini.index` 12MB、`reference.wav` 1.0MB、2 个 preview 各 188KB；同名重训/错误路径通过（rvc 转述 + QA 日志 OK）。
- **结论**：单实例+HEAVY 信号量下正常使用不会触发；风险仅在多实例/多脚本并发重任务或其它内存大户同时运行时。README/QUICKSTART 已写明“一次只跑一个重任务/不要并行训练”；QA_REPORT 需记录该环境观测与低负载基线。

#### R-27 [ACCEPTED][owner: rvc + qa] 多人声分离实测观察与覆盖语义
- S23：2 人合成 40s（两首不同歌曲拼接）→ 2 位说话人、无 chorus；两轨长度=原长；**活跃区 sum 与原音逐采样相等（max diff 0）**；未被 diarization 分配的非零原采样占 21.6%（非演唱/间隙/低置信段）→ 在所有 speaker 轨中静音。单人 15s → 1 位、输出整轨，separation 走降级为 `vocals`。
- 与 CONTRACT §4「speaker 占位静音会保留；如无重叠则无 chorus；拼接后与原人声等长（不重复计权）」一致（“等长/不重复计权”在活跃区严格成立；未分配段静音）。**QA 覆盖阈值**（multi 用例覆盖率 >80%）取决于控制组 `vocals` 活跃帧与 diarization 分割覆盖；若实测覆盖不足，可调整 `_filter_segments` 阈值/补 gap 归并，或产品说明“未检测到歌手的片段不进入分轨”。待 QA 实跑结果；若失败按 P1 回报 rvc。
- 模型就绪：`workspace/models/diarization/` 含 segmentation `model.onnx`（6MB）与 3D-Speaker（28MB），`is_available()=True`；`download_models.py --list` 报“所有模型依赖均已就绪”。

#### R-29 [P2][FIXED][owner: rvc] 转换/训练失败时错误摘要不够具体（Traceback 头代替根因）
- 实测损坏 pth：`convert` 返回 `RuntimeError: RVC 音色转换失败：Traceback (most recent call last):（人声）`（S31 补充证据）；真实根因（如 `PytorchStreamReader failed...`/`RuntimeError: ...`）在 `job.log` 尾部完整保留，但 Job.error/前端 toast 只显示 Traceback 头，用户需要展开日志才能看到原因。
- **建议**：`applio_failure` 组装 `detail` 时，若 soft 命中仅含 `Traceback` 头，则优先取 `res["errors"]` 最后 1–2 条非 Traceback 行或 `tail` 中最后一条 `Error/Exception` 行；训练/试听失败同理（S28 的 `Training failed for model ...` 已可读，可保留）。
- 不阻塞：日志完整、job 状态正确；属错误可读性优化。已记录并会告知 rvc。

#### R-30 [P2][FIXED][owner: pm + qa] 文档收尾项
1. **已落盘并修正（20:17:58 最终版）**：`docs/QA_REPORT.md` 50,114B、0 占位符；C 节按 20:15–20:17 重跑改写（99.0s；C5 如实 2 speakers 无 chorus；chorus 分支引用 S43/PM 并标辅助/实验性）；§6 R-37 已按 rvc 对齐（未做写入瞬间 kill 注入，压测观察 53KB→14MB→30MB→55MB，最终单跑 55.17MB）；dist 标注 19:49 `index-DaC_MkkG.js`；`docs/screenshots/` 12 张 1600px 截图（~13MB）+ `ui_smoke_report.json`（52/52、19 步 flow）+ `state_sample.json` + `qa_timings.json`；重复/黑屏截图已清理。
2. README “不占用端口”已改为“无需配置端口；桌面框架仅在本机回环地址加载内嵌页面，关闭即释放；同一工作目录同时只开一个实例”（已核实）；R-28 后端口优先 42001、被占回退随机。
3. 多人声/合唱表述：README/QUICKSTART 已写明“同时发声的两人无法拆成两条独立声部；重叠段进合唱轨；整首齐唱建议不勾选”；QA 报告 §6 写明两首交替拼接 40s→2 人无 chorus、真实 8s 重叠仅 0.64s 进 chorus（S43）、PM 100s 重叠 9.47s/约 30s、未做真实对唱主观质量评估。
4. `docs/PRODUCT.md` 已按实现改为训练固定 40k、f0 仅 rmvpe/fcpe、训练失败保留保存点/incomplete 等（R-25 项1–2）；`CONTRACT §4 convert` 替换口径已更新为 `(source_stem_id, model_id)` 唯一。
5. 遗留小项：`CONTRACT §4 import/separate/export` 细节补写、TrainPage 未显示 `incomplete` 徽标（R-34 残）——不阻塞，列 6.4。

#### R-31 [P2][ACCEPTED][owner: rvc + pm] 极短训练素材在 Applio 训练阶段失败（非校验错误）
- S28：8.7s 素材（2 切片）通过前置校验（>5s 阈值），进入训练后 Applio 报 `Training failed for model ...`，job 40s 后 error 并清理半成品。产品已提示“<3 分钟素材偏少/效果不稳定”，但用户仍可能用 5–10s 素材试跑并得到训练失败。
- 建议（可选）：把 `total_duration` 最小阈值提高到 ≥15–20s，或在 <30s 时给出更明确提示/二次确认（“素材过短，训练大概率失败”）；或保留现状并在 README/QUICKSTART 写明“至少约 20–30 秒才能训出模型”。不阻塞（错误可读、清理正确）。

#### R-32 [P2][FIXED][owner: lead + pipeline] 拖拽上传的项目名/原始文件名带时间戳前缀；坏 base64 错误为英文
- **证据（S32）**：`bridge.save_upload` 落盘名为 `<int(time*1000)>_<sanitized>`；`separation._import_one` 非 NCM 用 `raw.stem` 作项目名、`raw.name` 作 `source.filename` → 拖入 `clip.mp3` 后素材库项目名 `1798370924896_clip`，source.filename 也带前缀（与“原文件名”语义不符）；系统“选择文件”路径不受影响。坏 base64 时 `save_upload` 直接抛 `Error: Invalid base64-encoded string...`（英文技术信息）。
- **修复复核（19:30，S32）**：`save_upload` 改为 `uploads/u_<id>/<sanitized 原名>`，坏 base64/空文件抛中文 `RuntimeError`；import 后项目名 `clip`、`source.filename=clip.mp3`。**小边缘**：文件名恰为 `.mp3` 时 `strip(".")` 得 `mp3`（失扩展名，导入时按不支持格式报错）；Windows 保留名（CON/NUL 等）未特殊处理；`uploads/` 会累积每次上传副本（导入后原文件又复制进 `original/`），可后续在导入成功后清理 uploads 源或文档说明。

#### R-28 [P1][FIXED][owner: lead] 固定端口 42001 + 无单实例锁：第二实例会 bind 失败、桥接调用失效，且多实例共享 workspace 有数据竞争
- **根因**：`pywebview/__init__.py` L275-276：`if not _state['private_mode'] and not http_port: http_port = settings['DEFAULT_HTTP_PORT']`（=42001）。`main.py` 传 `private_mode=False` 且未传 `http_port`，因此固定占用 42001，而非随机端口。
- **证据（S26）**：实测时另一 `backend/main.py`（PID 17323）已监听 127.0.0.1:42001；新实例启动打印 `OSError: [Errno 48] Address already in use`（wsgiref make_server），但窗口仍打开 `http://127.0.0.1:42001/index.html#/library`——加载的是第一个实例的页面；第二个实例的 `js_api` 回调注册在自身启动失败的 server 上，实际调用 `window.pywebview.api.*` 会失败/挂起（我的探针仅检查 DOM/键名故看似正常；若第一个实例是旧构建或已退出则白屏/502）。同时两个后端共享同一 workspace：`project.json` 整对象覆盖、`rvc_state.json`、job 状态、模型训练/转换目录均可能互相破坏。
- **修复方案（S27 已验证）**：① `main.py` 启动前用 `socket.bind(('127.0.0.1', 0))` 取空闲端口，`webview.start(..., http_port=free_port)`（无需改 create_window）；两实例分别 55699/55701 同时启动互不干扰。② 增加单实例锁（`WORKSPACE/.app.lock` + `fcntl.flock(LOCK_EX|LOCK_NB)` / Windows `msvcrt.locking`）：已运行则提示“MusicCover Studio 已在运行”并退出（可选用 pywebview 小窗口/系统弹窗），避免共享 workspace 双进程。③ 文档/QA 提醒：`--test-js` 会自动销毁窗口；手工冒烟后清理残留 `backend/main.py`，UI 并发用例用独立 `MUSIC_COVER_DATA` 并串行（修好后可并行）。
- **修复复核（19:30，S33）**：`main.py` 已加 `WORKSPACE/.app.lock`（POSIX `fcntl.flock` / Windows `msvcrt.locking`，进程退出自动释放）+ `_notify_already_running()`（mac `osascript display dialog`、Win `MessageBoxW`、打印中文）+ 退出码 4；端口改为 `_find_free_port(42001)`（优先 42001，被占回退随机空闲端口）并传 `webview.start(http_port=...)`。实测：同 workspace 第二实例被拒（exit 4 + 消息 + 弹窗调用）；退出后可重启；不同 workspace 并行各自加载、无 bind 错误；42001 空闲时使用 42001。**备注**：真实 `osascript` 弹窗会阻塞第二实例至多 30s（`subprocess.run(timeout=30)`），自动化测试用 fake osascript 或建议加 `MUSIC_COVER_NO_DIALOG=1` 跳过弹窗；42001 刚释放处于 TIME_WAIT 时可能短暂回退随机端口（不影响功能）。

---

## 4. 待办（审查推进）
- [ ] 等待前端收尾：`bun run build` 通过、`web/dist` 生成、`base:'./'` 资源路径/体积检查、六个页签 + 无白屏/JS 错误（`--test-js` 同步脚本 + 截图）。
- [ ] 复核 R-22/R-23/R-24 修复；复核 R-25 文档/训练页参数同步。
- [ ] 复核 `scripts/`：`setup_macos.sh --skip-engines` 幂等实跑（避免重装大依赖）、`dev_run_macos.sh`、`start_macos.command`、`scripts/configure_settings.py`；Windows PS/BAT 仅静态审查（文档已声明未实测）。
- [ ] 复核 `README.md`/`docs/QUICKSTART.md`/`docs/INSTALL.md` 与实现一致性（限制、版权、Windows 未实测、磁盘/耗时）。
- [ ] 全链路复核：import → separate → convert → train（小）→ mix；与 qa 的 tests/QA_REPORT 交叉验证（尤其 multi_singer 覆盖阈值、训练耗时/产物体积、G4 并发）。
- [ ] 复核 R-19 后重跑 `tests/run_all.py --only state`（qa 更新 RVC_PRE 后）。
- [ ] 最终提交前仓库卫生：`git status`/`git diff --stat` 无大文件/密钥/本机路径；`web/dist` 存在且未被忽略；README 不含本机绝对路径（示例除外）。
- [ ] 输出最终「通过/不通过 + 遗留问题」结论。

---

## 5. QA 独立验证交叉核对（qa / docs/QA_REPORT.md）

> 数据来源：QA 消息 + `/tmp/music-cover-qa/logs/*.log` + `docs/QA_REPORT.md`（QA 持续更新中）；我另外独立实测见 §2。

| QA 模块 | 截至 19:35 状态 | 关键证据 / 我的交叉核对 |
|---|---|---|
| A 状态/契约 `test_state` | ✅ 5/5 PASS（2.5s） | 空 workspace 自动探测 uvr/rvc ok、deps 列 diarization 2 项；RVC_PRE 6 键（含 swift）已对齐 R-19 |
| B 导入 `test_import` | ✅ 5/5 PASS（2.3s） | 真实 NCM 名称/279.588s/44.1k/2ch；mp3 字节一致；多文件；非法/目录/txt 均 error 且无残留；与我 S17/S32 一致 |
| F 混音 `test_mixer` | ✅ 6/6 PASS（173s） | WAV PCM16/44.1k/2ch、gain -6dB、pan、muted、mp3 1,003,145B、错误路径、重复导出不覆盖、源哈希不变；与我 S19 一致 |
| I 脚本 `test_scripts` | ✅ 6/6 PASS | 与我 S29/S37 及 infra 实跑一致；Windows 仅静态 |
| D 转换 `test_convert` | ✅ 6/6 PASS（198.9s） | 模型扫描/预览生成/checkpoint_audio/convert（MPS 17.4s，14.98s 44.1k 单声道）/重复替换/active checkpoint/错误与删除；与我 S20/S21/S31 一致 |
| C 分离 `test_separate` | ✅ **PASS 5/5（99.0s，20:15–20:17 低负载重跑，新日志+evidence）** | C1/C2/C3 默认 36.09s：75s 两 stems（44.1k/2ch，RMS −18.8/−19.3dB）；C4 kim 18.65s 替换+选项生效（rms_ratio 1.004，diff 0.00339）；C5 两歌手交替 40s→**2 speakers 无 chorus**（coverage 89.33%、overlap 1/800、energy_ratio 1.000）；C6 删除/载荷/级联；C7 进度日志；C8 错误路径；与 pipeline S38、我的 S18/S23/S43 一致 |
| E 训练 `test_training` | ✅ **PASS 4/4（214.6s，20:00，低负载单跑）** | 10 epochs/75s 素材/bs2/save5：`qa_mini_5e_70s.pth` + `qa_mini_10e_140s.pth`（各 ~53MB）、`qa_mini.index` 12MB、`reference.wav` 1.0MB、2 个 preview 各 188KB；17s/epoch；进度/阶段/日志断言通过；test_02 用 epoch-10 点 convert 成功；test_03 同名重训（incomplete 覆盖）通过；test_04 坏输入/非法名 path traversal 全部中文拒绝。此前两轮失败原因：① R-36 Click flag（已修，见 R-36）；② 高压并发下训练进程被系统终止（R-39，非逻辑缺陷）。与 rvc 转述一致；我 S28/S34/S20 交叉验证 |
| G 健壮性 `test_robustness` | ✅ **PASS 12/12（136.9s，新日志 `/tmp/music-cover-qa/logs/robustness.log`，20:08；evidence 齐备）** | 首轮 8/12 的 4 项均为测试代码问题（已修）；重跑通过：删项目/active（非法 ID 抛可读错误、合法不存在幂等）、缺失音频/未知任务、并发提交（同项目第二次被拒+首任务完成；不同项目并行）、audio 重分离缓存刷新、坏训练必须 error+清理、路径穿越全拒+victim 保留、中文括号名上传导入、契约对账、运行中删除被拒、坏源分离 error+imported、deps 下载失败 error/无残留、deps 完整 noop；我 S7/S10/S15/S21/S22/S33 独立交叉覆盖 |
| H UI 冒烟 `ui_smoke` | ✅ **PASS：52/52 检查 + 19 步真实点击流程 + 12 张截图（dist 19:49，`run_ui_full.log` 20:09）** | 真实 pywebview 窗口：入口冒烟（main.py --test-js, 9.1s, isMock=false）+ 单实例锁（rc=4）；六页签/真实数据/1280×800；**真实点击流程**：开始分离→UVR+去混响+降噪→RVC 转换→混音导出 WAV（`exports/mix_20261227_200935.wav`，15.0s，2.6MB，3 stems）；`ui_smoke_report.json` checks=52/52、flow steps=19、shots=12；我目视 01-library/05-mixer 正常，S26/S30/S40 独立验证真实 main.py+dist |

**需 QA/PM 在报告中如实登记（QA 20:17 版已全部落实）**：① test_02 失败结论（已定位为旧测试 cache 断言，非实现）；② multi_singer 素材与覆盖（两首交替拼接 40s，无重叠→无 chorus；真实重叠召回有限见 S43；未做真实对唱主观评估）；③ Windows 未实机、全新机器从零安装未全量重装、真实对唱质量未验证；④ 并发争抢下性能偏高（已引用低负载重跑与 PM 全曲 170.6s 数据）；⑤ `docs/QA_REPORT.md` 20:17 最终版与 12 张截图已落盘（~13MB）。

### 5.1 QA 收尾对账（20:10 初查 → 20:18 复核通过，devmgr 核查）

已核实：`test_state` 5/5、`test_import` 5/5、`test_mixer` 6/6、`test_convert` 6/6、`test_training` 4/4、`test_scripts` 6/6 均有完成日志（`/tmp/music-cover-qa/logs/*.log` + `summary_default.json`）；UI display-only 33/33 与截图 00–06/10/11 已落盘；`docs/QA_REPORT.md` 20:03 版 41KB 已写入完整报告；`docs/screenshots/` 12 张 PNG + `ui_smoke_report.json` + `state_sample.json` + `qa_timings.json`。
**20:18 复核结果（全部闭环）**：① robustness 已重跑：12/12 OK（136.9s，新日志+evidence）；② `ui_smoke.py` 两处 bug 已修，full 流程 52/52 + 19 步通过（真实点击 separate→convert→export_mix，导出 `exports/mix_20261227_200935.wav` 15.0s/2.6MB，3 stems），07/08/09 截图已生成；③ QA_REPORT 已更新为 dist 19:49 `index-DaC_MkkG.js`；④ C 节按 20:15–20:17 独立重跑改写（99.0s；C5 如实：2 speakers、无 chorus；chorus 分支引用 S43/PM 数据并标“辅助/实验性”）；⑤ `@@*@@` 占位 0 个；⑥ 截图清理为 12 张（降采样 ~1MB/张，删重复/黑屏；保留解锁后真实桌面窗口图 `00-app-window-desktop.png`）。**核查中我一度发现 QA 报告存在“未跑先写/证据未落盘/占位符”问题（C 节、UI full、robustness、dist 版本），已坚持要求重跑/如实修正并复核通过——记录为审查过程治理项（无产品缺陷）。**
- [ ] `bun run build` 与 `web/dist` 检查（`base:'./'`、资源路径、index.html、体积、是否误提交 node_modules）。
- [ ] 真实启动 `python backend/main.py`（含 `--test-js` 同步脚本）检查六页签、白屏、控制台错误、代理 502。
- [ ] 全链路复核：import → separate → convert → train（小）→ mix 的边界与数据一致性；与 qa 交叉验证。
- [ ] 输出最终「通过/不通过 + 遗留问题」结论。

---

## 6. 最终结论（devmgr，2026-12-27 20:20）

### 6.1 结论

> **通过（附已验证范围 + 未验证项 + P2 遗留）**。
>
> 依据：无遗留 P0；原 P1 问题（路径穿越、URL 契约、运行中删除/并发、Applio 失败检测、音频缓存、模型路径安全、同项目并发、UVR 探测、端口冲突/单实例、Click flag 保存点、Applio 超时、转换失败悬空、f0 白名单、截断 pth、外部终止摘要等）均已修复并复核；剩余 P1 仅为**已知限制**（关闭窗口不等待/不终止子进程、无手动取消/断点续训），已在 README/QUICKSTART 明示并列入 QA 风险；P2 项均为可带风险交付的小项（见 6.4）。

### 6.2 已验证范围（证据摘要）

| 范围 | 结论 | 关键证据 |
|---|---|---|
| 后端基础（config/store/jobs/bridge/main/downloads） | OK | S1–S10、S15、S22、S28、S33、S35、S40、S42；路径穿越拒绝、删除/模型保护、单实例锁+端口回退、HEAVY 信号量、URL 兼容、settings 缓存失效、deps 失败→error |
| 导入（NCM/mp3/多文件/非法） | OK | S17、S32、QA B 5/5；NCM 279.588s/44.1k/2ch；中文括号/空格文件名；跨目录名安全 |
| 分离（UVR+dereverb+denoise） | OK（功能+清理） | QA C 5/5（99.0s 最终重跑：75s 默认 36.09s、kim 18.65s、25s 10.15s；2×75.0s/44.1k/2ch；重复替换/删除/错误路径/进度）；S18（25s→45.8s，仅 2 最终 stems）；C5=2 speakers 无 chorus（交替无重叠 40s，coverage 89.33%） |
| 多人声/合唱（实验性） | 机制通过，质量未验证 | QA C5（交替 40s→2 speakers、coverage 89.33%、energy_ratio 1.000、无 chorus）；S23（同）；S43（真实重叠 8s 仅 0.64s 进 chorus，sum==原音）；pipeline S38（真实 diarization 端到端、fake 6 类降级）；PM 100s 重叠 9.47s/约 30s；README/PRODUCT/QA 已明示“辅助/实验性、召回有限、未做真实对唱主观评估” |
| RVC 模型/预览/转换 | OK | S20、S21、S31、S41；test01 2 保存点、preview 37.7s、convert 22.7s、重复替换、失败保留旧结果、路径穿越全拒；QA D 6/6 |
| 训练（小模型 10 epochs） | OK | S28/S34/S42（校验/失败清理/保留）；QA E 4/4（214.6s，低负载单跑）：5e+10e 保存点、index 12MB、2×188KB 试听、reference 1.0MB、17s/epoch；R-36/R-37/R-38 修复；rvc selftest 8/8 + 真实训练 243s |
| 混音导出 | OK | S19（WAV PCM16 44.1k 2ch / gain/pan/mute / mp3 / 错误路径 / 同秒后缀 / 源不变）；QA F 6/6 |
| 前端与真实 GUI | OK | 构建通过（`bun run build`，dist 19:49 `index-DaC_MkkG.js`）；S26/S30/S40 真实 main.py+dist 六页签/get_state/tasks=7/API=17；QA H 52/52 + 19 步真实点击流程（分离→转换→导出）+ 12 截图 + 1280×800 + entry/lock；前端 mock E2E 60 断言 + 场景 33 断言 0 JS 错误 |
| 安装/启动脚本 | OK（macOS 实跑；Windows 静态） | S29/S37、infra 实跑（app-venv/幂等/uv 自动安装/引擎复用/--update/--with-models/端口回退/双实例拒绝）；QA I 6/6；Windows 未实机（已标注） |
| 文档/仓库卫生 | 基本 OK，个别待 QA/PM 收尾 | README/QUICKSTART/INSTALL/PRODUCT/CONTRACT/ACCEPTANCE/UI_NOTES/REVIEW/QA_REPORT 齐备；`.gitignore` 生效、无本机路径硬编码（源码）、无 >5MB 非忽略文件、截图降采样 12 张 ~13MB；**QA_REPORT C 节/占位待修正（§5.1）** |

### 6.3 未验证项与风险（交付时须保留声明）
1. **Windows 实机**：安装/启动/GPU(CUDA/CPU)/WebView2/长路径未验证（脚本静态 + PS1 AST + CPU requirements 生成逻辑已验证；文档已标注）。
2. **全新机器从零安装**：infra 验证了 app-venv/幂等/uv 自动安装/引擎复用/`--with-models` 调用与清理；UVR/Applio 全量重装未跑完（网络/体积原因），实际新机首次安装时间/失败分支未完全验证。
3. **真实对唱/多人合唱质量**：未做真实对唱主观质量评估；两首拼接 40s 可检出 2 人（无重叠→无 chorus，符合契约）；真实 8s 重叠仅 0.64s 被标 overlap（S43）→ chorus 为辅助/实验性，不能保证齐唱段完整进 chorus；整首齐唱建议不勾选多人声（文档已写）。
4. **MPS 多实例/多脚本并发**：同一应用内单实例 + HEAVY 信号量（默认 1）可避免；不同 workspace 双实例/多脚本同时训练/推理可能互相卡死（R-35/R-39 实测两次；Metal 提交阻塞）或 OOM（swap 15GB/16GB 高压下训练被系统终止）。README/QUICKSTART 已写“一次只跑一个重任务、不要并行训练/多开”。导出/下载未纳入 HEAVY（可与推理并行，内存峰值需注意）。
5. **关闭窗口/取消/断点续训**：训练/分离运行中关闭窗口不终止子进程、无手动取消（R-03 已知限制）；关闭可能留下未完成/不完整产物（截断 pth 已由 R-37 校验规避）。文档已警示“不要关闭应用/不提供断点续训”。
6. **性能**：75s 片段低负载顺序基线（QA）与 279.6s 全曲（PM 实测 170.6s 轻中度负载）已记录；超长音频（>5min）、>8 轨、60–300 epochs 大训练、多源 30 分钟素材、磁盘满/空间不足故障注入未验证（磁盘预检 600MB 仅代码核验）。
7. **隔离工作区/测试夹具**：`tests/_helpers.py` 与本机素材路径为开发机夹具（`MUSIC_COVER_TOOLS` 可覆盖）；CI/他机运行需准备素材与引擎。

### 6.4 P2 遗留（不阻塞交付，建议后续/已知记录）
| 项 | 内容 | 处置 |
|---|---|---|
| R-03 残 | 关窗不终止子进程、无 cancel/断点续训 | 已知限制（文档+QA 风险）；后续加关窗确认/进程树终止/cancel |
| R-11 | `_jobs` 无淘汰、`list(limit)` 边界、少量无锁赋值 | 记录；长会话建议淘汰 |
| R-12 | `save_upload` 无大小上限、`pick_files` 吞异常、`jobs(limit)` 非数字 | 记录；README 已提示大文件用「选择文件」 |
| R-17 / R-25 / R-30 | CONTRACT §4 import/separate/export 细节补写；QA_REPORT C 节/占位修正；README “模型标记未完成”与 UI 无徽标措辞 | 文档收尾（QA/PM/lead）；不影响功能 |
| R-34 残 | `incomplete` 已透出 Model，但前端未显示徽标 | 建议 TrainPage 加“未完成训练”徽标或改文档措辞 |
| R-31 | 5–10s 极短素材会进入训练后失败（~40s） | 已有提示/清理；可选提高阈值或文档写“≥20–30s” |
| R-35 / R-39 | MPS 并发/内存高压风险 | 环境级；单实例+HEAVY 已缓解；文档/QA 风险 |
| R-29/R-37/R-38 | 已修（错误摘要/截断 pth/外部终止）；写入瞬间故障注入未做 | 代码+合成测试通过；QA 未做故障注入复测 |
| 小边缘 | `save_upload` 文件名恰 `.mp3` 失扩展名；`uploads/` 累积；训练集 `datasets/<model>/` 需手动清理；`export_mix`/`download_deps` 非 HEAVY | 记录/文档已写 |

### 6.5 交付前检查（20:20）
- [x] 无 P0 遗留；P1 均修复或转为明示已知限制
- [x] `bun run build` 通过、`web/dist` 最新（19:49）且未被 `.gitignore` 忽略；真实 GUI 六页签/get_state/tasks=7/API 键复核
- [x] 安全：路径穿越（project/stem/model）拒绝；运行中删除/并发拒绝；单实例锁；无本机路径硬编码（源码/脚本）；无密钥/大文件（截图 12 张已降采样 ~13MB；`engines/`、`workspace/` 被忽略）
- [x] 错误路径：缺 ffmpeg/缺模型/坏音频/坏 pth/坏 base64/磁盘预检/deps 失败/未知任务/未知项目/路径穿越均中文可读（Applio 外部终止/损坏摘要已改进）
- [x] 文档：README/QUICKSTART/INSTALL/PRODUCT/ACCEPTANCE/UI_NOTES/REVIEW/QA_REPORT 齐备；限制/版权/Windows 未实机/并发风险已声明
- [x] QA 收尾（20:17:58 最终版）：`docs/QA_REPORT.md` 50,114B / 0 占位；C 节按重跑如实改写（99.0s；C5 2 speakers 无 chorus；chorus 辅助/实验性）；robustness 12/12、UI 52/52+19 步、12 张降采样截图、evidence 齐备（S45）
- [ ] Lead：最终 commit（当前工作区未提交修改含 rvc/training/前端/文档/测试/截图）；提交后 `git status` 干净、无大文件/密钥

### 6.6 签署
- 审查人：devmgr（T7 开发经理）｜审查基线：`docs/CONTRACT.md`（20:13 版）｜独立实测：S1–S45｜交叉验证：`docs/QA_REPORT.md`（20:17:58 最终版）、`tests/test_pipeline.py`、rvc selftest、PM 全链路（EXPORT_CHECK 90s / JS_ERRORS=[]、全曲 170.6s）。
- 结论：**通过（附已验证范围 + 未验证项 + P2 遗留）**；上述 6.3 未验证项与 6.4 P2 遗留应随交付说明一并告知用户/验收人。

---

*本文件随审查进展持续更新；问题修复后请 owner 在任务板/消息中注明，devmgr 复核后改状态。*

---

# 第三部分 · v0.2.1 增量审核（2026-12-27 22:42–23:10）

> 触发：用户新反馈 4 项——① 转换轨以**音色名**显示（不再「源人声 → 模型」）；② 可选**去电音**（S/SH 电音修复，实验性）+「自然（少电音）」预设；③ 任务栏/菜单栏应用名 **MusicCover Studio**；④ **极简新图标**。
> 对应任务：task-18(rvc)、task-19(frontend)、task-20(infra)、task-21(qa)、task-22(pm)、**task-23(devmgr 审核)**；契约增量见 `docs/CONTRACT_V2.md` §5/§6.6/§6.7，方案见 `docs/DE_ELECTRIC.md`。
> 审核范围：`backend/de_electric.py`、`backend/rvc.py`、`backend/config.py`、`web/src`（命名/去电音 UI/图标引用/版本）、`electron/main.js`、`build/icon.*`、`web/public/{brand-icon,favicon}.svg`、`scripts/*`、`package.json`、`tests/*`、`docs/*`、`release/*`（重打包）。写范围：仅 `docs/REVIEW.md`；未改业务代码。
> 环境/时间：macOS 27.4 arm64；最终 dist `index-C8uay1ls.js` / `style-D20E0S05.css`（22:51 冻结）；最终包 22:52–22:53。

## V21.1 审核清单与结果
| ID | 审核项 | 结果 | 证据/结论 |
|---|---|---|---|
| V21-01 | `convert` 命名：converted stem `label`=音色名，`model_label`/`model_id`/`source_stem_id`/`checkpoint_id` 保留 | ✅ 通过 | `rvc.convert_task`：`label=model_name`；我独立 E2E 项目 convert：stem `label="test01"`、`model_label="test01"`、`model_id="test01"`、`source_stem_id="s_17c2ed55"`、`rel=stems/converted_s_17c2ed55_test01_c2fb26a8.wav`、14.98s；`tests/test_v021.py::test_01` PASS（label=test01、无 `→`、source_stem_id 保留）；`tests/test_rvc.py` 命名断言更新；QA `v021_flow` PASS。 |
| V21-02 | `convert_file` 命名：结果 `label`=音色名（无「人声 →」前缀），保留 `model_label/model_id/checkpoint_id` | ✅ 通过 | `rvc.convert_file_task`：`label = model_name`；我 RPC 级 E2E（默认/失败注入）：`label="test01"`、`model_label="test01"`；UI 结果卡标题=所选模型名（如 `Naiteiy_music_train`/`test01`），源文件与保存点在副标题；QA `test_v021::test_02`；rvc `test_12`。 |
| V21-03 | 旧数据兼容（旧 label 含 `→` + 有/无 `model_label`） | ✅ 通过 | 前端 `derived.convertedToneName`：`clean(model_label) → clean(label 取最后一个 → 之后) → clean(model_id) → '转换轨'`；`mix-inputs`/`StemCard`/`ProjectSeparateStage`/`VoiceWorkbench` 统一；**我构造旧数据实测**：legacyA（`label="人声（已去混响/降噪） → test01"` + `model_label="test01"`）与 legacyB（`label="人声 → test01"`、`model_label=null`）在混音通道条标题均显示 **`test01`**、无 `→`，子标题「由「人声」转换 · 第 2 轮 · step 12」；后端 `test_v021::test_05`（旧 project.json 可 get_state/get_project/export_mix，1.5s 导出 14.98s）；mock `?legacy=1` 复用同场景。 |
| V21-04 | `de_electric` 默认关闭（API）；`false`/省略与旧输出一致 | ✅ 通过 | `rvc._as_bool_flag`（None/False/"false"/"0"/"off"/"" → False；true/"1"/"on" → True）；`_resolve_conversion_setup` 默认 False；我 E2E：`convert_file` 省略 → `de_electric=false`、`de_electric_segments` 未出现/0、无「去电音」日志、输出 11.98s/label test01，与旧行为一致；QA `test_v021::test_01/02` 断言默认 off；rvc `test_12` spy `calls==0`。 |
| V21-05 | `de_electric=true`：S/SH 修复生效、时长/采样率/声道/样本数保持、结果字段与日志 | ✅ 通过 | 真实人声：QA `test_v021::test_02/03`（15s vocals → `de_electric=true, segments=1`；`diff_rms=0.05366`、`hp_diff=0.0469`、时长 14.98→14.98、44.1k、样本数差 ≤0.02s；result `de_electric=true`+`de_electric_segments`；job.log 含去电音/S/SH）与 rvc `test_12`（合成擦音 → `segments=2`、`maxdiff=0.546`、`rmsdiff=0.0446`、样本数完全一致）；我独立 E2E：项目 convert `de_electric=true` → `de_electric=true, de_electric_segments=1`、日志「已修复 1 个长擦音片段」、stem 14.98s/label test01。**无长擦音素材**（QA `ref_12s` / 我合成 12s）→ `de_electric=true, segments=0`、输出保持（日志「未检测到长 S/SH 片段」；segments==0 文件位等）——合法结果，非缺陷。 |
| V21-06 | 失败回退：转换保留 + 可读 warning + `de_electric=false`/`de_electric_error`，不阻断换声 | ✅ 通过 | 三层验证：① **我 RPC 级独立注入**（env `MUSIC_COVER_DE_ELECTRIC_PYTHON=/bin/false`，最终 Electron+真实 rpc_server）：`convert_file de_electric=true` → job **done**、输出保留 `convert_..._test01.wav`（11.98s）、`label="test01"`、`de_electric=false`、`de_electric_segments=0`、`de_electric_error="去电音失败：未找到 Applio（RVC）Python 环境，无法运行 S/SH 修复"`、job.log 含「警告：去电音失败，已保留原转换结果…」；② **UI 回退**（同一 env 注入，真实切页/拖拽/点「转换为新文件」）：toast「音色转换完成，但去电音修复失败 已保留原始转换结果：…」、结果卡黄条「去电音修复失败，已保留转换结果：…」、列表 badge「去电音失败 · 已回退」+ 错误文本、输出文件 11.98s 有效；③ QA `test_v021::test_04`（monkeypatch 抛异常 → done、输出有效、error 含注入信息、log warning）与 rvc `test_12`（project/convert_file 失败注入、目标不变、错误含 `<源label>: 去电音失败…`）；helper 边界（缺源/缺目标/非音频目标字节不变/静音 0 段）由 rvc 测试覆盖。 |
| V21-07 | 实现/安全/MIT 归属/资源约束 | ✅ 通过 | `backend/de_electric.py` 顶层仅 stdlib（bridge 可安全 import），重依赖（librosa/numpy/scipy/soundfile）只在 Applio venv 的 helper CLI/子进程中；协调器 `subprocess.run(list, timeout=180s, env=config.python_env, cwd=repo)` 无 shell；helper 写临时 `.<name>.de_<pid>.tmp.wav` 后 `os.replace` 原子替换，并回读校验采样率/样本数；segments==0 不写文件；目标/源路径由 rvc 先做 workspace 校验（`resolve_workspace_path`），helper 仅接受 rvc 传入路径；`MUSIC_COVER_DE_ELECTRIC_PYTHON` 显式 override（不存在 → 可读失败；存在但退出码非 0 → 报错）；TASKS 仍 9、HEAVY 不变；**MIT 归属**：`de_electric.py` 文件头注明 Adapted from `yurij-maruda/RVC_natural`（URL + 上游文件）、`third_party/RVC_natural-LICENSE`（MIT 全文，含原 RVC 作者 liujing04/源文雨/Ftps + 2026 Yurij Maruda）、`third_party/RVC_natural-sibilant_transplant.py`（未改上游源）、DE_ELECTRIC/README 引用；未发现密钥/本机路径硬编码（`MUSIC_COVER_DE_ELECTRIC_PYTHON` 为可选覆盖）。 |
| V21-08 | 契约/默认口径一致性（API 默认 false vs UI 默认开启） | ✅ 通过（建议 1 行补强） | 实现：`de_electric` 缺省 false；UI 项目音色阶段与独立音色工具复选框**默认勾选**且传 `true`，可关 A/B；QA `test_v021`（API 默认 off）与 `v021_flow`（UI 默认 checked + A/B 切换）双向验证；`docs/DE_ELECTRIC.md` §2.2/§2.4、`docs/PRODUCT.md` §866/§1038、README 明确“API 默认 false；UI 默认勾选”；`CONTRACT_V2.md` §6.7 写“可选 `de_electric` 开关/UI 复选框默认开启/默认接入”但未显式写“后端默认 false”——**建议 lead 在 §6.7 补一句**（非阻塞，见 V21-F02）。 |
| V21-09 | 前端去电音 UI：复选框/默认/说明/预设/结果展示/失败提示 | ✅ 通过 | 我 E2E：工具音色页复选框存在且 `checked=true`、badge「已开启 · 默认」、下方实验性说明与 `docs/DE_ELECTRIC.md` 引用；取消勾选→「已关闭（A/B 对比）」后可再开（QA flow A/B toggle PASS）；点「自然（少电音）」→ `protect=0.5`、`index_rate=0.5`、`f0=rmvpe`、`pitch=0` + 提示条 + toast（专项复测稳定，`preset-after.png`）；项目音色阶段同样（QA flow：默认勾选、预设应用、结果区「去电音修复：已修复 1 个…」）；结果卡/历史条目显示段数/关闭/失败回退（我失败注入截图 `e2e-ui-fallback.png`）；`resetParams` 恢复 0.75/0.33+默认开；`VoiceWorkbench` 两处 payload 均传 `de_electric`；mock `?delectric=fail|none|ok` 覆盖。 |
| V21-10 | 混音/项目/工具/选择器统一显示音色名；长模型名可辨；5 轨@1280；无缩放模糊回归 | ✅ 通过 | 我 E2E 通道条：`伴奏 / 人声（sub: 源音轨 · 已生成 1 个转换版本（test01）） / test01（is-conv；sub: 由「人声」转换 · 第 2 轮 · step 12） / Master`；项目页阶段卡/转换结果卡标题=音色名；`MixWorkbench` 通道条标题 2 行 + `overflow-wrap:anywhere`、`ch-sub` 2 行、转换轨白色标题/绿色点；`StemCard`/`ProjectSeparateStage`/`VoiceWorkbench` 删除确认/aria-label/试听键改用音色名；`convertedToneName` 兜底 `model_id`/「转换轨」；frontend 最终 CSS（`C8uay1ls`）通道条弹性宽度（`flex:1 1 122px`、Master 108–128px、导出列 270px）→ 真实 Electron 1280×800 下 5 轨+Master 全部完整可见、无横向滚动（`channelsW=740, scrollW=738, masterRight=975 ≤ chRight=976`，frontend 实测 + QA `final_shots` 124/124、`14-1280x800.png` 重拍）；无新增 transform/scale/backdrop/毛玻璃（`backdrop-filter`0、`radial-gradient`0、`transform: scale`0、`text-rendering`0、`font-smoothing`0、`linear-gradient` 仍仅 2 处功能性滑块/推子填充）；`v02_visual` 7/7；dev/打包 probe zoom=1/dpr 不变。 |
| V21-11 | 应用名：dev 菜单/About；打包菜单栏/Dock/切换器/About/进程名 | ✅ 通过（**dev 限制须如实文档化，见 V21-F01**） | 代码：`app.setName('MusicCover Studio')` 在 ready 前（模块顶层）；`setAboutPanelOptions`（applicationName/version/copyright/credits/authors/iconPath）；mac 自定义菜单首项 `MusicCover Studio`（关于/隐藏/隐藏其他/全部显示/退出 + 编辑/窗口/帮助；`缩放窗口` 自定义 toggle 非 `role:zoom`；`--mc-debug` 才加视图）；win `setAppUserModelId('com.naiteiy.musiccover')`；`--debug→--mc-debug` 映射（启动器/脚本/README/ELECTRON）。**dev 实测**：`__musicCoverQA.info()` → `appName="MusicCover Studio"`、`menuFirstLabel="MusicCover Studio"`、`menuLabels=[MusicCover Studio,编辑,窗口,帮助]`、`appVersion="0.2.1"`、`packaged=false`；**打包实测**：`lsappinfo name="MusicCover Studio"`、ps comm=`.../MusicCover Studio.app/.../MusicCover Studio`、`--app-version`=`MusicCover Studio 0.2.1`、Info.plist Name/DisplayName/Executable=MusicCover Studio、version 0.2.1；**打包菜单栏截屏** `/tmp/mc-v021-pkgmenu/menubar.png`（`MusicCover Studio 编辑 窗口 帮助`，已作为 `20-menubar-appname.png` 落盘）。QA `v021_flow` 的 appName/menuFirstLabel/appVersion/menu labels 检查 PASS；desktop 流程报告了菜单栏截屏（但初版截的是 dev 顶栏=Electron，见 V21-F01）。**dev 限制**：源码运行使用 `Electron.app` bundle，系统菜单栏顶层标题/Dock/切换器仍显示 Electron（无法仅靠 setName/Menu label 改）；自定义菜单项（关于 MusicCover Studio…）/About 面板为 MusicCover Studio；验收以打包 app 为准。 |
| V21-12 | 极简新图标：设计规范/资产一致/打包图标 | ✅ 通过 | 设计：深石墨 squircle（`#28282C→#1B1B1E` 极轻纵向）+ 5 根等宽圆角竖条（中心最高、左右对称、中间一根 `#4DA3FF`、其余 `#EDEEF0`）；无圆环/星芒/蓝弧/投影/发光/径向渐变；透明外缘、约 10% 留白；`build/icon.svg`→`icon.png`（1024×1024 RGBA，21KB）、`icon.icns`（89–91KB，512…16）、`icon.ico`（16/24/32/48/64/128/256，9.5KB）；`brand-icon.svg` 仅 5 竖条（透明底）；`favicon.svg` 石墨 squircle+5 竖条（小尺寸可辨）；**同源 hash**：`build/brand-icon.svg = web/public/brand-icon.svg = web/dist/brand-icon.svg`（`bd83bbeb…`）；`build/favicon.svg = web/public/favicon.svg = web/dist/favicon.svg`（`f15c117b…`）；`build/icon.icns` = 打包 `Contents/Resources/icon.icns`（`876f3488…`）；`test_v021_assets` 5/5（SVG 5 竖条对称/仅中心蓝/无圆环星芒/无滤镜、PNG 像素构成与 32/64 可辨、icns/ico magic+sizes、dist favicon 引用、main.js 应用名/菜单/无需 Electron 默认菜单）；我目视 1024/32px 与 `19-new-icon.png`（420/128/64/32@4x）清晰可辨；`BrandMark` 回退 SVG 同步新 mark；favicon/dist 引用 `./favicon.svg`，顶栏 brand 加载成功。 |
| V21-13 | 版本号一致性（0.2.1） | ✅ 通过 | `backend/config.app_version()="0.2.1"`；`package.json`/`web/package.json`/`package-lock.json`=`0.2.1`；`web/src/lib/store.ts` 回退 version、`SidebarNav` 回退 `'0.2.1'`；`appVersion="0.2.1"`（dev/打包）；Info.plist `CFBundleShortVersionString/CFBundleVersion=0.2.1`；`--app-version`=`MusicCover Studio 0.2.1`；`get_state().version=0.2.1`；QA `v021_flow` versions.app=0.2.1；README/PRODUCT/ACCEPTANCE/QUICKSTART/INSTALL/ELECTRON/DE_ELECTRIC 均标 v0.2.1；release 仅 0.2.1（旧 0.2.0 dmg/zip 已删）。 |
| V21-14 | 重打包产物：hash/大小/启动/DMG/无 Python 首启/图标/名称 | ✅ 通过 | 最终包（22:52–22:53，dist=`C8uay1ls`）：`release/MusicCover Studio-0.2.1-arm64.dmg` **131,730,666 B**（126MiB），sha256 `5a56708418437125f799680742b0157e071726891f329e76a48d704e2ce1c982`；`...-arm64.zip` **117,732,109 B**（112MiB），sha256 `999028474855ea5578def77df6c4ee23a37fa29ed0b2c38029e042b8a21a3d51`；app 260MB，dist=`index-C8uay1ls.js`/`style-D20E0S05.css`（与仓库同 hash `5a4715b5…`/`090df269…`），`index.html` `3162512c…`；Info.plist Name/DisplayName/Executable=MusicCover Studio、version 0.2.1、appId、icon.icns；icon hash=build；`--app-version`=`MusicCover Studio 0.2.1`；**我独立复核**：DMG 挂载含 `Applications`+app、dist/hash/`--app-version`/`--print-runtime --no-python` 正常；最终 `.app`+repo engines probe：appName/menuFirstLabel=MusicCover Studio、packaged=true、version 0.2.1、tasks=9、zoom=1/dpr=1、brand 加载；打包 `--no-python` 首启：`python_found=false`、可读错误、引导页（安装/修复运行环境、首次启动），appName/appVersion 正确；`lsappinfo`=MusicCover Studio；**`test_packaging` Runtime 6/6 PASS**（bundle metadata/icon/version/app name、app-version+print-runtime、packaged window real bridge、no-python firstrun、DMG mount、退出无残留）；QA merged report 含 packaged/firstrun/dmg/dmg_codesign/info_plist/packaging_paths 全 PASS；infra 另验 DMG 拷出/zip 解压启动、打包 UI 7 路由@1280×800、首启 13/13。 |
| V21-15 | 测试更新与回归（新增/受影响模块） | ✅ 完成（rvc full 另报） | `tests/test_v021.py` **5/5 PASS（67.0s）**（命名/default off/de on+diff/失败注入/legacy 导出）；`tests/test_v021_assets.py` **5/5 PASS**（我复跑）；`test_packaging` **13/13（静态 7/7 + Runtime 6/6）**（QA 22:56 修静态 0.2.0→0.2.1 断言并加与 `backend.config.app_version()` 一致断言；我 22:55 首跑发现的旧断言 FAIL 已闭环；Runtime 6/6 我独立跑过）；`v02_import_model` **4/4 PASS（62.4s）**；`v02_visual` **7/7 PASS**；rvc `test_12` PASS 54.2s、`test_03+09` PASS 73.8s、fast 5/5；**rvc full 01–12** 22:54 起跑（报告定稿时 test_06 训练中；full 结果由 rvc 另报；其余已由 test_12/定向重跑+QA test_v021 覆盖）；QA `v021_flow` **60/60**（最终 dist C8uay1ls，74.06s）；`final_shots` 124/124（legacy 1280×800、01/02/14/17 重拍）；`desktop` 131/131（20=打包菜单栏/21=dev 对照；dev lsappinfo=Electron）；`mixer_shot` 265/265；`packaged` 250/250（首启 13/13、真实环境 10.36s、`12-setup-firstrun` 重拍）；`static` 261/261；合并 `ui_electron_report.json` **517/517、0 failed、0 JS error、21 图**；`run_all` 已加 `v021`/`v021_assets`。未在 v0.2.1 窗口重跑 v0.2 长回归链（后端未改路径沿用 v0.2 基线；QA_REPORT §0.1.5/§0.1.7 如实注明）。 |
| V21-16 | 文档同步（DE_ELECTRIC/README/PRODUCT/ACCEPTANCE/QUICKSTART/ELECTRON/INSTALL/UI_NOTES/QA_REPORT/CONTRACT） | ✅ 完成（PM 终校 1–2 行中） | `docs/QA_REPORT.md` 最终 **127,148B / mtime 22:57:54 / 0 占位**：§0.1 七小节（命名/de_electric 含 `segments=0` 合法与失败回退/应用名 dev vs 打包/图标/回归与 flow/21 图清单/风险）+ v0.2 基线原文保留（§0.1.1–0.1.7 我逐节核过，未发现夸大；dev 限制/未重跑项/截图页脚如实声明）；`docs/DE_ELECTRIC.md`（6.7KB）✓；`docs/DE_ELECTRIC_IMPL.md`（rvc，10KB）✓；`CONTRACT_V2.md` §6.7 已加**显式口径**（后端默认 false、UI 默认勾选传 true、失败/成功字段、segments=0 合法）✓（V21-F02 闭环）；README（22:57，21 处截图引用无 missing；70/362/FAQ 已加打包 vs dev 限定）/PRODUCT/ACCEPTANCE/QUICKSTART（22:57）✓；INSTALL（22:57，587 行：产物名/最终 hashes/图标/应用名/dev 限制/`--debug`/Q12a）✓；ELECTRON（22:57，539 行：§8.1 重写为如实 dev 限制+打包验收口径、§11 新增 dev 菜单栏/Dock 限制、只读 DMG 噪声；§6.1 `--debug`、图标、QA info 新字段、最终 hashes）✓；UI_NOTES（22:52，53814B，v0.2.1 增量/选择器/测试记录）✓；**残余**：README:311 FAQ 仍有一句旧表述（“菜单栏应用菜单（dev 与打包）显示 MusicCover Studio”），PM 正做最后 1–2 行校准；QA_REPORT §11 仍列 v0.2 历史截图名（00–18 基线；已注明最终清单见 §0.1.6；旧 v0.1 图已删，属历史引用非死链依赖）。 |
| V21-17 | 截图/证据清单与索引 | ✅ 完成 | `docs/screenshots/` 终态 **21 张（01–21）+ 3 json**：01/02/05/06/08/11/12/13/14/16/17 重拍；新增 `19-new-icon.png`（极简图标拼图）、`20-menubar-appname.png`（**打包 app 菜单栏** `MusicCover Studio 编辑 窗口 帮助`，22:57，178,749B=我的实测图）、`21-menubar-dev-electron.png`（dev 顶栏 Electron 对照/限制证据）；README 21 处截图引用无 missing（我脚本核对）；ACCEPTANCE 引用无 missing；`13-window-desktop.png` 含新图标/标题；`ui_electron_report.json` 合并 28 modes / 517 checks 0 fails；**P2 记录**：沿用图 `03/04/07/09/10/15/18` 页脚仍显示 v0.2.0（内容未变；QA_REPORT §0.1.6/§0.1.7 已如实注明，不影响 v0.2.1 验收；可选后续重拍）。 |
| V21-18 | 最终提交/仓库卫生（0.2.1 改动入库、无临时/大文件；release 忽略） | ⏳ 待 lead 提交（已确认 80 项改动，`release/` 忽略） | 工作树 80 项未提交（`backend/{rvc,config,de_electric}.py`、`web/src/*`、`web/dist` 新 hash `C8uay1ls`/`D20E0S05` 并删旧 `BiTXgRsq`/`Bw2FAmVa`、`electron/main.js`、`build/icon.*`、`build/favicon.svg`、`web/public/{brand-icon,favicon}.svg`、`scripts/*`、`package*.json`、`web/package.json`、`tests/*`（含 `test_v021*`、`test_rvc`、`test_packaging`、`ui_electron`、`electron_v021_flow.js`、`run_all`）、`docs/*`（REVIEW/QA_REPORT/DE_ELECTRIC*/README/PRODUCT/ACCEPTANCE/QUICKSTART/INSTALL/ELECTRON/UI_NOTES/CONTRACT）、`third_party/*`、`docs/screenshots/*`）；`release/` 仅 0.2.1（旧 0.2.0 已清，被忽略）；无 release/node_modules/临时/大文件入库（`git status` 未出现）；`docs/REVIEW.md`（本部分）由我维护。lead 即将提交；提交后 `git status` 干净即闭环。 |

## V21.2 独立实测记录（devmgr 亲自执行）
| # | 项目 | 结果 | 证据 |
|---|---|---|---|
| V21-S1 | **RPC 级命名/默认/失败注入**（最终 Electron+真实 rpc_server；独立 root `/tmp/mc-v021-e2e`，test01 模型 + 自备 12s 擦音 WAV + 15s 歌 mp3；0 JS 错误） | 通过 | ① `convert_file` 省略 `de_electric`：done、`label="test01"`、`model_label="test01"`、`de_electric=false`、11.98s、无「去电音」日志；② `de_electric=true`（12s 参考无长擦音）：done、`de_electric=true`、`de_electric_segments=0`、输出保持、日志「未检测到长 S/SH 片段」；③ 项目 `import`→`separate`(hq3)→`convert de_electric=true`：done、`de_electric=true`、`de_electric_segments=1`、日志「已修复 1 个长擦音片段」、stem `label="test01"`/`model_label="test01"`/`source_stem_id` 保留/14.98s；④ env `MUSIC_COVER_DE_ELECTRIC_PYTHON=/bin/false`：`convert_file de_electric=true` → done、15? 11.98s 输出保留、`de_electric=false`/`de_electric_segments=0`/`error="去电音失败：未找到 Applio（RVC）Python 环境，无法运行 S/SH 修复"`、日志警告。 |
| V21-S2 | **UI E2E：混音标题/旧数据/去电音 UI/失败回退**（同一 root，Electron 真实窗口驱动） | 通过 | 混音通道条：新项目 `[伴奏, 人声(sub: 源音轨 · 已生成 1 个转换版本（test01）), test01(sub: 由「人声」转换 · 第 2 轮 · step 12; is-conv), Master]`；legacyA（旧 label+model_label）与 legacyB（旧 label、`model_label=null`）均 `test01`；旧数据标题无 `→`；音色工具：复选框默认 checked、A/B 提示、自然预设→0.5/0.5/rmvpe/0 + 提示（`/tmp/mc-v021-preset/shots/preset-after.png`；另一次混合截图因 job-center 刷新瞬间抓到旧帧，专项复测稳定，判定非产品问题）；失败注入（`/bin/false`）UI：结果卡黄条「去电音修复失败，已保留转换结果：…」、列表 badge「去电音失败 · 已回退」、toast「音色转换完成，但去电音修复失败…」，输出有效；截图 `/tmp/mc-v021-e2e/shots/{e2e-mixer-new,e2e-mixer-legacyA,e2e-mixer-legacyB,e2e-ui-fallback}.png`（目视通过）；0 JS 错误。 |
| V21-S3 | **最终包独立复核**（见 V21-14） | 通过 | hashes/sha256/大小/DMG 挂载/plist/icon hash/`--app-version`/`--print-runtime --no-python`/打包 appName+menuFirstLabel+version+tasks+zoom+brand/`--no-python` 首启引导+可读错误/`lsappinfo`=MusicCover Studio/进程名/打包菜单栏截屏 `/tmp/mc-v021-pkgmenu/menubar.png`（=已落盘 `20-menubar-appname.png`）；`test_packaging` Runtime 6/6（我跑）、Static 7/7（我复跑 22:56 修复版）。 |
| V21-S4 | **图标资产与目视** | 通过 | `test_v021_assets` 5/5；hash 同源（brand `bd83bbeb…`、favicon `f15c117b…`、icns `876f3488…`）；1024/32px 目视（120/64/32@4x 见 `19-new-icon.png`）；`BrandMark`/favicon 在 dist 与 Electron 页面加载成功（brandOk、favicon link）；打包 icon.icns 一致。 |
| V21-S5 | **应用名 dev/打包** | 通过（带 dev 限制说明） | dev `info()`：appName/menuFirstLabel=MusicCover Studio、menuLabels 4 项、appVersion 0.2.1；打包：menu bar 截屏=`MusicCover Studio 编辑 窗口 帮助`、lsappinfo/ps/Dock=MusicCover Studio、plist/About 配置、`--app-version`；dev 顶栏实际显示 Electron（QA `20` 初版 + 我的截图证据；已由 QA 换成打包菜单栏并应如实说明 dev 限制）。 |

## V21.3 问题清单（v0.2.1 增量）
| ID | 级别 | 状态 | owner | 问题/处理 |
|---|---|---|---|---|
| V21-F01 | **P1（证据/文档准确性，非产品缺陷）** | **FIXED/闭环**（打包 app 行为正确；证据与文档已如实） | qa+infra+pm | **dev 菜单栏标题仍为 Electron**：macOS 应用菜单顶层标题由 `Electron.app` bundle 名决定，`app.setName`/`Menu` 首项 label/`info().menuFirstLabel` 改不了它；QA 初版 `20-menubar-appname.png` 截的是 dev 顶栏（显示 `Electron`）却标“app name visible”PASS；`desktop_app_name` 探针空；`ELECTRON.md` §8.1 写“菜单栏首项…显示 MusicCover Studio”易误读；README/PRODUCT/ACCEPTANCE 部分句子未限定 dev。**实际打包 app 完全正确**：菜单栏=`MusicCover Studio 编辑 窗口 帮助`（我截屏 `/tmp/mc-v021-pkgmenu/menubar.png`）、`lsappinfo`=`MusicCover Studio`、Dock/切换器/关于/进程名=MusicCover Studio。**整改闭环**：QA 已把 `20-menubar-appname.png` 换成**打包 app 菜单栏**（22:57，178,749B=我的实测图），原 dev 顶栏另存 `21-menubar-dev-electron.png`；desktop 检查名/断言改为 dev=Electron（bundle 限制）/打包=MusicCover Studio，pid 探针改 `pgrep -f` 并记录 dev lsappinfo=Electron；`desktop_app_name` 已可读到真实主进程；`QA_REPORT` §0.1.3/§0.1.7 如实写明“打包 app：菜单栏/Dock/切换器/关于/进程名=MusicCover Studio；dev：菜单栏/Dock/切换器仍 Electron；自定义菜单项与 About 面板=MusicCover Studio；验收以打包 app 为准”；`ELECTRON.md` §8.1/§11、`INSTALL.md`、README/PRODUCT/ACCEPTANCE（22:57）同步限定；`ui_electron_report.json` 增 `v0.2.1-packaged: app menu-bar/Dock/switcher show MusicCover Studio…` 证据。**不影响用户实际使用（打包 app）**；交付文档已如实。 |
| V21-F02 | P2（文档补强） | **FIXED** | lead | `CONTRACT_V2.md` §6.7 已新增**显式口径**：“后端 `convert`/`convert_file` 的 `de_electric` 默认 `false`（省略不启用，`false` 与旧输出一致）；UI 复选框默认勾选并显式传 `true`（可关 A/B）；失败时保留转换结果并回填 `de_electric=false` + `de_electric_error`（job 日志 warning）；成功回填 `de_electric=true` + `de_electric_segments`”；并注明“若原始素材中检测不到长 S/SH，segments 可为 0，不视为失败” → 与实现/DE_ELECTRIC/PRODUCT/README/QA 完全一致。 |
| V21-F03 | P2（测试素材说明） | 已澄清 | qa+rvc | `segments>0` 依赖素材是否含 ≥80ms 高质心擦音：真实 15s 歌曲人声=1 段（QA test_v021/我 E2E）；rvc 专用 55–67s 窗口+合成擦音=2 段（test_12 稳定）；QA `ref_12s` 12s 片段=0 段（合法；QA 已把 flow 断言改 `>=0` 并写明）；非产品问题。 |
| V21-F04 | P2（已知噪声/限制） | 已记录 | infra+qa | 只读 DMG 挂载卷内直接执行 app 时 stderr 可能出现 `shared_memory_switch.cc No rendezvous client`（Chromium 共享内存初始化在只读挂载的噪声；stdout/功能正常；拷出/安装后不复现）→ ELECTRON.md §11 已记；dev 下菜单栏顶层/Dock/切换器仍 Electron（bundle 名）→ §8.1/§11 + README/PRODUCT 记；`--debug` 撞 Electron DEP0062 → 启动器/脚本映射 `--mc-debug`（已实测/文档）；Windows/Linux 实机、CI 实跑、空机器完整联网首装、去电音主观听感/不同曲风效果、真实对唱质量等仍未验证（沿用 v0.2 §6.3 声明，并在 QA_REPORT v0.2.1 §风险 声明）。 |
| V21-F05 | P2（观察） | 记录 | frontend | Run A 中一次 `e2e-voice-tool` 截图恰逢 job-center 对 API 提交任务完成后的状态刷新/Toast 瞬间，抓到预设点击前的旧帧（0.75/0.33）；专项复测 preset 值在 350ms/1850ms/shot 后均稳定 0.5/0.5/rmvpe + `btn-primary` + 提示条（`preset-after.png`）；判定为自动化时序/截图帧问题，非用户可见缺陷（用户点击后状态稳定）。 |
| V21-F06 | P2（截图一致性） | 已记录（不阻塞） | qa+pm | 沿用 v0.2 的 `03/04/07/09/10/15/18` 页脚仍显示 v0.2.0（内容未受 v0.2.1 影响；QA_REPORT §0.1.6/§0.1.7 如实注明“如需全量一致可后续重拍”）；README 已注明重拍清单；不影响 v0.2.1 验收；可选后续统一重拍。 |
| V21-F07 | P2（文档终校） | 进行中（PM 1–2 行） | pm | README:311 FAQ 仍有一句“菜单栏应用菜单与关于面板（dev 与打包）显示 MusicCover Studio”旧表述（与 70/362 行新口径不一致）；已请 PM 在 lead 提交前改为“打包 app=MusicCover Studio；dev 顶层/Dock 切换器仍 Electron（bundle 限制）；自定义菜单项/About=MusicCover Studio；验收以打包 app 为准”；ACCEPTANCE 同步。其余文档已核一致。 |

## V21.4 结论（v0.2.1）

> **结论：通过（v0.2.1 增量；附已验证范围 + 未验证项 + 遗留）**——V21-F01（dev 菜单栏证据/文档准确性）已整改闭环、V21-F02（CONTRACT 默认口径）已补、`docs/QA_REPORT.md` v0.2.1 已落盘（127,148B/22:57:54/0 占位）、QA 合并报告 517/517、最终包已实测；仅余 lead 最终提交与 PM 1–2 行文档终校（不改变结论）。

**已验证（打包 app 为本轮用户反馈的验收对象）**
- 音色命名：`convert`/`convert_file` label=音色名（test01/模型名）；旧 workspace 数据（旧 label 含 `→`，有/无 `model_label`）在混音通道条/项目/工具统一显示音色名、源与保存点在子标题；`source_stem_id`/`model_label`/`model_id`/`checkpoint_id` 保留；后端旧数据 get_state/get_project/export_mix 正常。
- 去电音：API 默认 false；`true` 时 S/SH 修复段数/时长/采样率/声道保持/可测差异（真实 15s 人声 1 段 + QA/rvc 证据）；失败回退（RPC 级 env 注入 + UI 级 + 单测注入）：转换保留、`de_electric=false`+`de_electric_error`+日志警告、UI toast/结果卡/badge 可读；MIT 归属/上游源/LICENSE/实现说明齐备；helper 子进程/超时/原子替换/路径由 rvc 校验；TASKS/HEAVY 不变；「自然（少电音）」预设（0.5/0.5/rmvpe/0）+ 默认勾选 + A/B + 结果段数展示；仅 S/SH 高频电音的局限与 A/B/模型素材第一因素在 UI/DE_ELECTRIC/README/PRODUCT 明示。
- 应用名与图标：打包 app 菜单栏顶层=`MusicCover Studio 编辑 窗口 帮助`、Dock/切换器/关于/进程名/Info.plist/可执行名/`--app-version` 均 MusicCover Studio/0.2.1（`lsappinfo` 实测 + 截屏）；dev `info()` appName/menuFirstLabel/About 配置正确，dev 顶栏/Dock 仍 Electron（bundle 限制，如实文档化）；新极简图标（石墨+5 竖条+中心蓝）在 build/web/public/dist/favicon/打包 icon.icns 同源一致，32/64/1024 目视可辨，无圆环/星芒/蓝弧/投影/发光。
- 版本/产物/文档/测试：0.2.1 全链路一致；最终包 dmg 131,730,666B（sha256 `5a567084…c982`）/zip 117,732,109B（`99902847…3d51`），dist=`C8uay1ls`=（repo），DMG 挂载/启动/无 Python 首启/`test_packaging` **13/13**（Runtime 6/6 + Static 7/7）；`test_v021` 5/5、`test_v021_assets` 5/5、`v02_import_model` 4/4、`v02_visual` 7/7、QA `v021_flow` 60/60（最终 dist）、QA 合并报告 **517/517、0 failed、21 图**、rvc `test_12` PASS（full 01–12 由 rvc 另报）；`docs/QA_REPORT.md` 127,148B/22:57:54/0 占位（§0.1 + v0.2 基线）；README/PRODUCT/ACCEPTANCE/QUICKSTART/DE_ELECTRIC/DE_ELECTRIC_IMPL/INSTALL/ELECTRON/UI_NOTES/CONTRACT 已更新至 v0.2.1 且口径一致（PM 终校 1–2 行中）。

**未验证/风险（沿用 v0.2 并新增）**
1. **去电音效果的主观质量/适用面**：仅自动修复长 S/SH（≥80ms、质心≥6kHz）高频电音，不消除模型/素材导致的整体机械感；不同曲风/语种/唱法/模型下段数与听感差异未做系统听测（以本机 15s 歌曲人声 1 段 + 合成擦音 2 段 + rvc/QA 指标验证；真实用户素材的主观 A/B 需实际体验）；`segments=0` 是常见合法结果。
2. dev 菜单栏顶层/Dock/切换器仍 Electron（Electron 运行时 bundle 限制；打包 app 正确）；About 面板视觉未自动化打开（无辅助功能权限；代码 + `setAboutPanelOptions` + QA info/打包检查）；dev/打包 Dock 图标由系统缓存，首次替换后需重启/清 Dock 缓存（文档说明）。
3. `test_rvc` full 01–12 长回归在 QA_REPORT 定稿时仍在运行（test_06 训练中；**由 rvc 另报**；定向 `test_12`/`test_03+09` + QA `test_v021`/`v02_import_model`/`v02_visual`/`test_packaging` 已覆盖本次改动）；rvc `make_sibilant_source` 依赖固定 55–67s 窗口素材（换机/换素材可能 0 段，测试会显式报错）；v0.2 长回归链未在 v0.2.1 窗口重跑（后端未改路径沿用 v0.2 基线；QA_REPORT §0.1.5/§0.1.7 如实注明）。
4. 沿用 v0.2：Windows/Linux 实机、GitHub Actions 实跑、空机器完整联网首装（10–40min/GB 级）、真实对唱/合唱质量、长训练/超长音频/多实例 MPS 并发/写入瞬间 kill、原生文件对话框自动化、未签名 dmg/NSIS。

**遗留（P2，不阻塞）**
V21-F04（只读 DMG stderr 噪声/`--debug` 映射/dev 限制均已文档化）、V21-F05（自动化截图时序观察）、V21-F06（沿用图 `03/04/07/09/10/15/18` 页脚仍 v0.2.0，已记录，可选后续重拍）、V21-F07（README:311 FAQ 1–2 行终校，PM 处理中）；**已闭环**：V21-F01、V21-F02、V21-F03；沿用 v0.2 P2：V2-27（printLine EPIPE）、V2-29（完整首装/代理/uv）、V2-31（原生对话框/`--python` 回退/cleanup 范围）、V2-32/33（Win/Linux 静态、CI 未实跑）与 v0.1 继承限制（无取消/续训/关窗确认等）。

**签署条件（v0.2.1 交付前，闭环后本结论生效）**：① ✅ V21-F01 整改闭环——`20-menubar-appname.png`=**打包 app 菜单栏**（22:57，178,749B；`21-menubar-dev-electron.png`=dev 对照）；QA desktop 断言/探针修正、QA_REPORT §0.1.3/§0.1.7 如实写 dev 限制；ELECTRON §8.1/§11、INSTALL、README/PRODUCT/ACCEPTANCE（22:57）已限定“验收以打包 app 为准；dev 顶层/Dock 仍 Electron”；② ✅ `docs/QA_REPORT.md` 最终 127,148B/22:57:54/0 占位（§0.1 七小节 + v0.2 基线；517/517；21 图；风险如实）；③ ✅ `test_packaging` 13/13、`test_v021` 5/5、`test_v021_assets` 5/5、`v02_import_model` 4/4、`v02_visual` 7/7、`v021_flow` 60/60、rvc `test_12`+`test_03/09` PASS（full 由 rvc 另报）；④ ✅ `CONTRACT_V2` §6.7 显式口径（V21-F02）；⑤ ⏳ lead 提交全部 v0.2.1 改动（80 项；`release/` 忽略、无大文件/临时/密钥；本 `REVIEW.md` 一并提交）+ PM README:311 1–2 行终校；提交后 `git status` 干净即生效。

**签署（devmgr，2026-12-27 23:08，v0.2.1 增量终签，QA FINAL 对账后）**：**通过**。审核覆盖：契约/DE_ELECTRIC 对照、后端命名与 de_electric 实现（含 MIT/安全/回退/字段）、前端命名与去电音 UI/旧数据兼容/无缩放模糊/5 轨@1280、Electron 应用名（dev/打包/菜单/About/Dock/进程/菜单栏截屏）、极简图标资产与打包图标、最终重打包（dist `C8uay1ls`/hashes/DMG/启动/无 Python 首启/test_packaging 13/13）、测试（QA `test_v021` 5/5、`test_v021_assets` 5/5、`v021_flow` 60/60、517/517 合并；rvc `test_12`/定向；我的独立 RPC+UI E2E 与最终包复核）与文档/截图/仓库卫生；期间独立定位并推动修正：`test_packaging` 静态 0.2.0 旧断言、QA `convert_file segments>0` 素材依赖误报、**`20-menubar-appname` dev 顶栏误标/app name 证据与 dev 菜单栏限制文书**、ELECTRON/README/PRODUCT/INSTALL dev 限制措辞、CONTRACT 默认口径、`--debug→--mc-debug` 与只读 DMG 噪声记录、`segments=0` 合法口径；`third_party/RVC_natural-*` 归属完整、MIT 保留。遗留/未验证项（去电音主观听感、dev 顶栏/Dock 仍 Electron、About 面板未截图、rvc full 另报、v0.2 长回归链未重跑、Windows/Linux/CI/完整首装/对唱/长素材/未签名等）一并向 lead/验收人披露；最终包以 `release/MusicCover Studio-0.2.1-arm64.dmg`（sha256 `5a567084…c982`）为准，验收以打包 app 为准。
