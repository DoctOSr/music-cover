# v0.2 测试计划（Electron + 项目/工具分离，CONTRACT_V2）

> v0.1 计划保留在文末（历史）。v0.2 变更：桌面外壳 pywebview → **Electron**（preload `window.musicCover` → IPC → Python `backend/rpc_server.py` stdio JSON-RPC）；导航 6 页签 → **首页/项目/新建项目/项目详情 + 4 独立工具 + 设置**；新增后端能力 import ephemeral / export_mix files / convert_file / train files / import_model / audio_file / get_project / cleanup_tool_projects / preview_checkpoints(path)；打包 electron-builder（macOS dmg/zip + Windows nsis/zip）。

## V2-A 后端新能力与 RPC（tests/test_v02_rpc.py、test_v02_backend.py、test_v02_import_model.py）
- **RPC 协议**：stdin/stdout 每行一个 JSON；stdout 仅协议行（非 JSON 行为 0）；请求并发（慢 job 运行时 get_state/jobs 延迟 <4s，实测 ≤0.1s）；未知方法/原生方法（pick_files/run_setup/window_*/runtime_info 等）经 RPC 被拒（未知桥接方法）；args 非数组报错；坏 JSON/空行/缺 id 容错；job error 经 RPC 以 `{ok:false,error}` 返回可读中文；stderr 仅诊断、不含协议行。
- **ephemeral import**：`ephemeral:true` → 项目 `ephemeral:true`、名称 `临时 · <name>`；**不改 active_project_id**；`name` 参数仅单路径生效；get_state 含 ephemeral；`cleanup_tool_projects` 只删 ephemeral（跳过运行中 job）、不删普通项目、active 不悬空、幂等、返回 `{deleted}`。
- **export_mix files**：`files:[{path,gain_db,pan,muted}]` 与 tracks 二选一（同时传报错）；输出 `WORKSPACE/exports/mix_<ts>.<ext>`，`rel` 相对 workspace、`path` 绝对；WAV 44.1k/2ch/16-bit、MP3 可解码；时长=最长轨；gain −6dB ratio≈0.501、master −6dB≈0.501、pan 硬左/右、muted 跳过、全静音→可读错误；tracks 模式回归（项目内 exports 不变）。
- **convert_file**：输入 workspace 内音频 → `WORKSPACE/tools/convert/convert_<ts>_<slug>.wav`，结果 `{path,rel,duration,label,...}`，44.1k/时长≈源/非静音；重复调用不覆盖旧文件；不创建项目/stem、不改源；坏模型/坏 ckpt/坏 pitch/坏路径/非音频→可读 error。
- **train files**：`files` 单用 / `files+sources` 混用；产出 ≥1 保存点 + 预览（默认最长素材 12s）+ index；dataset 落盘、中间件清理；空/坏/越界/同名/非法名→error 无残留。
- **import_model（用户新增需求 §6.5）**：多 pth + 可选 index + 可选 reference；默认名剥离 `_<e>e_<s>s`、自定义名；同名冲突报“模型已存在”不覆盖；G_/D_ 拒绝；坏/截断 pth 拒绝；重名 pth 加后缀；自动为每个保存点生成试听（有 reference）；`preview_checkpoints(path)`；设为当前并持久化；convert_file 可用；delete_model 仅删该模型；越界/软链/前缀/相对穿越 → “路径无效”；失败不留目录。
- **audio_file / get_project / cleanup / 路径矩阵**：4 个新入口 × 5 类坏路径（外部绝对、/etc/passwd、前缀同名兄弟目录、workspace 内软链指向外部、相对穿越）全部“路径无效”；无残留；audio_file payload `{b64,peaks,duration,format:'mp3'}`。
- **环境/打包路径**：`MUSIC_COVER_ENGINES_DIR` + `workspace/models/{uvr,rvc}` 自动探测（engines/uvr-venv、engines/Applio 软链布局）；tasks=9、version=0.2.0。

## V2-B Electron UI 自动化（tests/ui_electron.py + electron_*.js）
- 接口：`--test-js <file>`（async/await，输出 `TEST_JS_RESULT:`）、`--test-wait`、`--test-timeout`、`--headless`、`--qa`、`--screenshot <dir>`（+ `__musicCoverQA.shot(name)`）、`--data-dir`、`--engines-dir`、`--user-data-dir`、`--python`、`--rpc-script`、`--no-python`、`--allow-multiple-instances`、`--print-runtime`、`--app-version`、`--window-size`（待 infra）；隔离目录 `/tmp/music-cover-qa/ui_electron/<case>/{data,engines,userdata}`。
- **static/probe**：`--app-version`=0.2.x、`--print-runtime`（真实 python / `--no-python`）；渲染层安全（无 require/process/ipcRenderer/module/Buffer；musicCover/api/versions 冻结；api 白名单=17 后端+11 原生+import_model，无额外键；写入被拒）；RPC 安全（audio_file /etc/passwd、外部 /tmp、get_project 穿越、未知任务、import /etc/passwd 可读 error）；window.open(file:/data:) 拒绝、will-navigate 外部拦截；runtime_info 字段（python_found/python/data_dir/engines_dir/app_dir/setup_script/platform）；get_state（workspace/version/tasks=9/engines/deps/models/projects）；顶栏（品牌/任务中心/引擎胶囊/新建项目/拖拽区/红绿灯留白/自定义窗口按钮仅非 mac）；10 路由渲染 + 面包屑。
- **display**：真实数据（复用 convert 转换项目 + test01 previews + qa_mini + 一个 ephemeral 项目）走查全部路由并截图 `01-home … 11-settings`、`14-1280x800`（`--window-size` 或 resize）、`15-task-center`、`17-import-model-dialog`；验证项目列表过滤 ephemeral、任务中心浮层、导入模型入口 3 处（训练页/独立音色页/项目音色阶段）与弹窗字段。
- **flow（真实端到端，串行不并发 MPS）**：新建项目（拖拽上传 15s 原唱 → 自动分离）→ 项目详情三阶段（分离结果/音色：保存点试听+设为当前+转换/混音导出）→ 4 独立工具（分离 ephemeral 不进项目列表；音色转换 convert_file；训练 files 小模型；混音 files 导出）→ 设置（清理临时项目）→ 导入模型（选文件/弹窗）→ 截图 03-06、07-10、16；校验 no JS error、文件落盘、Workspace 状态一致。
- **firstrun**：`--no-python` + 空 data/engines → 窗口打开、`runtime_info.python_found=false`、引导可见、get_state/audio_file 可读报错、setup_status 可查、截图 `12-setup-firstrun.png`。
- **lock**：同 userData 第二实例快速退出且不执行 test-js（focus 第一实例）；`--allow-multiple-instances` 可并跑。
- **desktop**：可见窗口 + `screencapture` 拍 `13-window-desktop.png`（锁屏则记录并降级为 Electron 窗口图）。
- **窗口 1280×800**：`--window-size 1280x800`，无横向溢出、导航可见、截图 `14-1280x800.png`。

## V2-C 打包产物冒烟（tests/test_packaging.py）
- 静态：package.json（appId com.naiteiy.musiccover/0.2.0/asar:false/files 不含 engines/workspace/models/electron+backend+web/dist+scripts+icons）、main/preload 安全（contextIsolation/sandbox/nodeIntegration=false、禁外部导航、单实例、退出清理）、无 pywebview 残留（requirements/backend/electron/main.py 删除）、生产 dist 无 mock、图标 `build/icon.{png,icns,ico}` 1024、`.github/workflows/build.yml`、启动/安装脚本 Electron 化 + `--engines-dir/--yes`。
- 动态（release 产物存在时）：`MusicCover Studio.app` + dmg 存在；Info.plist id/version/icon；不打包 engines/workspace/models；`--app-version`、`--print-runtime`（真实/`--no-python`）、`--headless --test-js`（真实 bridge）；DMG 只读挂载含 app；退出后无 rpc_server/audio-separator/Applio 进程残留。

## V2-D 回归与报告
- v0.1 回归（保留/更新）：test_state（tasks=9/version 0.2）、import、separate、convert、training、mixer、robustness（去掉 pywebview 假设）；`ui_smoke.py`/`ui_probe.js` 删除（pywebview）；`test_scripts.py` 重写为 Electron/打包/脚本静态；`full_song_bench.py` 保留。
- 串行：训练/转换/分离不并发；截图写入 `docs/screenshots/` 并清理旧 v0.1 图；`docs/QA_REPORT.md` 重写为 v0.2（保留 v0.1 附录）。

---

# MusicCover Studio · QA 测试计划（T6 测试经理）

> 维护：qa（测试经理）。本文件是测试设计与执行计划，执行结果与证据见 [docs/QA_REPORT.md](../docs/QA_REPORT.md)。
> 写范围：`tests/`（除 `test_pipeline.py`、`test_rvc.py` 归开发）、`docs/QA_REPORT.md`、`docs/screenshots/`。
> 测试不修改业务代码；发现缺陷先报 lead + 对应 owner，修复后复测。

## 1. 目标与策略

独立验证 MusicCover Studio 是否满足 `docs/CONTRACT.md` 的接口与验收标准，重点：

1. **契约一致性**：`get_state()` / Job / Project / Stem / Model 字段、任务名、返回值、错误结构。
2. **真实端到端**：用本机真实歌曲（含 `.ncm` 与 mp3）跑 导入 → 分离 → RVC 转换 → 混音导出 → 训练，
   而不是只做 mock。控制单次分离时长（约 75s 片段），另跑一首 3–4 分钟全曲做性能记录。
3. **清理与幂等**：`stems/` 只留最终 stem、项目目录无 tmp 中间产物、重复 separate 不残留旧 stems、
   重复 convert 替换、失败/删除后可恢复。
4. **健壮性**：空项目、缺失音频、无模型、同名覆盖、并发 submit、错误信息可读。
5. **UI 冒烟**：pywebview 真实启动，检查六页签、关键文案、无 JS 错误，尽量用 `evaluate_js` 驱动主流程并截图。
6. **性能**：M4/16G/macOS 下记录分离、转换、训练每 epoch 耗时。

测试层级：

| 层 | 方式 | 文件 |
|---|---|---|
| 模块/API 契约 | 直接实例化 `backend.bridge.Api`（不启窗口），黑盒调用 Bridge API + 轮询 job | `test_state.py` 等 |
| 端到端流程 | 真实音频 + 真实 UVR/Applio 引擎，子进程跑真实任务 | `test_import.py`、`test_separate.py`、`test_convert.py`、`test_training.py`、`test_mixer.py`、`test_robustness.py` |
| UI 冒烟 | `backend/main.py --test-js`（pywebview 窗口 + evaluate_js） + screencapture | `ui_smoke.py` |
| 安装脚本（交叉） | infra 的脚本幂等/路径检查（只读执行 + 记录） | `test_scripts.py`（轻量） |

## 2. 环境与隔离

- 机器：macOS（M4 / 16G）。桥接 Python：`/Users/music/tool/envs/uvr/bin/python`
  （audio-separator 0.49.1、pywebview、ncmdump、sherpa-onnx 2.0.4、numpy、soundfile、gradio）。
- RVC/Applio：`/Users/music/tool/rvc/Applio`，Python `.venv/bin/python`（torch 2.11，MPS 可用）。
- 模型：UVR `/Users/music/tool/models/uvr`、RVC `/Users/music/tool/models/rvc`（`test01`）。
- 测试隔离：`MUSIC_COVER_DATA=/tmp/music-cover-qa/workspace`（每次套件运行前清空），
  写 `workspace/settings.json` 指向本机引擎与模型；`rvc_models_dir` 指向临时目录（`cp -Rc` 克隆 `test01`，
  避免训练/删除测试污染共享模型目录）。UVR 模型目录只读复用。
- 真实歌曲：
  - `~/Downloads/颜人中 - 夏夜最后的烟火.mp3`（279.6s，44.1k 立体声，11.7MB）——全曲性能；
  - `~/Downloads/房东的猫+-+你是我最愚蠢的一次浪漫.mp3`（212.5s）——片段分离；
  - `~/Music/网易云音乐/颜人中 - 夏夜最后的烟火.ncm`（11.2MB）——NCM 解密导入；
  - `~/Music/网易云音乐/欣小萌,ilem - 勾指起誓 (甜美版伴奏).ncm`、`洛天依Official,ilem - 勾指起誓 (Vocaloid版伴奏).ncm`——多文件/伴奏型素材。
- 片段生成：ffmpeg 从真实歌曲截 70–80s 到 `/tmp/music-cover-qa/media/`，不放仓库。

## 3. 用例清单

### A. 状态与契约（`test_state.py`）
- A1 `get_state()` 顶层字段：`version/platform/workspace/engines/deps/models/projects/active_project_id/settings/recent_jobs`（+ `task_errors`/`tasks`）齐全且类型正确。
- A2 `engines.uvr/rvc/diarization` 结构：`ok`、`python/dir/message`、`models`、`pretraineds` 等；本机应全 `ok=true`。`uvr` 模型 5 个 alias 与 expected 一致。
- A3 `deps`：当前本机缺少的 UVR 降噪模型（`UVR-DeNoise.pth`）应被正确列出（或已下载则为空），结构含 `id/label/module/dest/urls/kind`；不缺失的项不出现。
- A4 `tasks` 含 `import/separate/convert/preview_checkpoints/train/export_mix/download_deps`；`ping()` 返回 ok；`save_settings` 生效并可回读。
- A5 空 workspace：`projects=[]`、`active_project_id=null`、`models` 仅含 test01；不抛异常。

### B. 导入（`test_import.py`）
- B1 NCM 单文件导入：项目建立、`original/` 有可播放音频、ffprobe 时长/采样率/声道合理、`name` 为歌曲名（非随机乱码）、`source.filename` 保留原文件名、`state=imported`。
- B2 mp3 单文件导入：同上；`source.format=mp3`。
- B3 多文件一次导入（ncm + mp3 或两个 ncm）：返回 `project_ids` 数量=文件数、`active_project_id` 为最后一个；每个项目目录结构完整（`project.json`、`original/`）。
- B4 非法路径/不存在文件：job 进入 `error`，`error` 信息可读；不产生半成品项目或目录残留。
- B5 `active_project_id` 持久化与 `set_active_project` 生效；`get_state().projects` 含完整 stems。

### C. 分离（`test_separate.py`）
- C1 真实片段（~75s）默认选项（hq3 + dereverb + denoise，关闭多人声）：job done；产出 `instrumental` + `vocals` 两 stem；kind/label/rel/duration/sample_rate/channels 字段完整；音频可被 ffprobe/ffmpeg 解码（非空、非静音，RMS > 阈值）。
- C2 时长：两 stem 与原曲时长差 < 0.2s；两 stem 长度一致（±0.1s）；采样率 44100。
- C3 去混响/降噪生效：日志含相应阶段；中间文件已删除；`stems/` 仅含最终 2 个文件；项目目录内无 `tmp`/`*_raw*`/`*_dereverb*`/`*_denoise*` 等中间产物；`workspace/tmp` 无残留。
- C4 重复 separate（换 `vocal_model=kim` 或同配置）：旧 stems（含 converted）被替换，`stems` 列表与 `stems/` 文件一一对应，无旧文件、无旧 stem id；`state=separated`。
- C5 `multi_singer=true`：若 diarization 可用则返回 speaker×N（+可选 chorus），拼接总时长与原人声一致；若不可用/仅 1 人则降级为单个 `vocals`，job 不失败，日志说明降级。
- C6 `delete_stem`：删除 stem 后 JSON 与磁盘文件同步移除；删 converted 源 stem 时级联清理由其派生的 converted；删除不存在 stem 返回 false 或不崩溃。
- C7 分离过程日志/进度可读：progress 单调递增至 100，stage 非空，log 非空；`result.stem_ids` 与 stems 匹配。
- C8 错误路径：对不存在 project_id / 无音频项目 submit separate → job error 且信息可读。

### D. RVC 转换（`test_convert.py`）
- D1 模型扫描：`get_state().models` 含 `test01`；`checkpoints` 含 `test01_1e_6s.pth` / `test01_2e_12s.pth`，字段 `id/label/epoch/step/filename/rel/preview_rel`；`G_*`/`D_*` 不列出；`active_checkpoint_id` 非空；`index_rel` 指向存在 index。
- D2 `preview_checkpoints`：对 test01（无 preview）用 12s 人声 wav 生成预览 mp3；返回 previews；`preview_rel` 文件存在且可播放；写入 `rvc_state.json`；model checkpoint 的 `preview_rel/preview_duration` 更新；`checkpoint_audio` 返回 `b64/peaks/duration/format`，b64 可解码为 mp3。
- D3 `convert`：用 test01 + 指定 checkpoint 转一个人声 stem（可截 20–30s 控制时间）：输出 `converted` stem，rel 文件存在，`source_stem_id` 指向源，`model_id/checkpoint_id/model_label` 正确，时长与源差 < 0.2s；音频可解码且非静音。
- D4 重复 convert（同源+同模型+同 checkpoint）：旧 converted 被替换，不产生重复文件/重复 stem 记录。
- D5 `set_active_checkpoint` 生效并持久化（`rvc_state.json`、`active_checkpoint_id` 更新）；非法 checkpoint 报可读错误。
- D6 转换错误路径：无模型/不存在 model_id → job error 且信息可读；`delete_model` 仅删 workspace 内模型（用克隆模型测试）。

### E. 训练（`test_training.py`）
- E1 小模型训练：60–90s 人声 stem，`epochs=10`（或 15–20），`batch_size=2–4`，`save_every_epoch=5`：job done；产出 ≥2 个 `<name>_<e>e_<s>s.pth`；`index` 存在；`model_info.json` 存在；`list_models`/`get_state().models` 可见新模型，`source=trained`。
- E2 每个 save 点有 preview mp3（`previews/` 下存在、可播放、非空），`rvc_state.json` 记录 `preview_rel/preview_duration`；`checkpoint_audio` 可取到 b64/peaks。
- E3 训练进度/日志可读：`progress` 随 epoch 增长（记录采样），`stage` 含预处理/特征/训练/索引/预览等阶段；最终 progress=100。
- E4 训练后模型可立即用于 convert（抽一个 checkpoint 转 12s 人声验证）。
- E5 同名模型覆盖行为：同名再训——按契约/实现预期处理（覆盖旧目录或报可读错误），不得留下损坏的半成品目录；记录实际行为。
- E6 训练错误路径：空 sources / 不存在 stem → job error 且信息可读。
- 性能：记录每 epoch 耗时（总训练耗时 / epochs）、预处理/提取/索引/预览耗时。

### F. 混音导出（`test_mixer.py`）
- F1 两轨（instrumental + vocals）不同 gain/pan 导出 WAV：产物位于**项目内** `projects/<pid>/exports/mix_<ts>.wav`（lead 裁决 2026-12-27：`rel` 相对项目目录，`path` 为绝对路径；不写 workspace/exports）；ffprobe 采样率 44100、16-bit、双声道（或契约约定）；时长=两轨最大值（±0.15s）；`result.rel/path/duration` 正确且 `project_dir/rel == path` 存在。
- F2 静音轨（muted=true）不影响输出：与只有未静音轨的导出对比幅度/时长一致（或时长按未静音轨）。
- F3 gain_db 生效：0dB vs -6dB 同一轨 RMS 比值约 0.5（±10%）；pan=-1/1 时左右声道能量差异明显；master_gain_db 生效。
- F4 mp3 导出（可选）：`format=mp3` 输出存在、可解码、时长正确；结果 rel 以 `.mp3` 结尾。
- F5 错误路径：空 tracks、不存在 stem、不存在 project → job error 且信息可读。
- F6 混音不破坏源 stem 文件；重复导出生成不同时间戳文件；导出文件位于项目目录 `exports/` 下（不在 workspace/exports/）。

### G. 清理/删除/健壮性（`test_robustness.py`）
- G1 `delete_project`：目录消失、`projects` 列表移除；若为 active 则 `active_project_id` 清空；删除不存在项目返回 true/false 不崩溃。
- G2 `delete_stem` + `delete_project` 清理磁盘与 JSON 一致；删除后 `audio()` 报可读错误。
- G3 缺失音频：手工删除 stem 文件后 `audio()` 返回可读错误；separate/convert 失败信息可读。
- G4 并发：连续两次 `submit('import', ...)` 同/不同文件、同时 submit separate 同一项目——不崩溃、不丢项目/不损坏 JSON；记录实际行为（若仅部分允许需在报告说明）。
- G5 未知 task / 未知 project：`submit` 抛可读错误 / job error。
- G6 契约对账：用一次真实 `get_state()` JSON 逐字段对照 §5 & §3（脚本断言），并把脱敏 JSON 存 `docs/screenshots/state_sample.json` 或报告附录。
- G7 中文/空格文件名导入与路径处理（真实歌曲名含空格、中文、括号、`+`）。

### H. UI 冒烟（`ui_smoke.py` + `docs/screenshots/`）
- H1 `python backend/main.py` 真实启动 pywebview 窗口，加载 `web/dist/index.html`；无白屏。
- H2 用 `--test-js` 注入脚本检查：六页签文案（素材库/分离台/RVC 音色/人声训练/混音台/设置）存在；`window.pywebview.api` 可用；无 `console.error`/未捕获异常（监听 window.onerror、unhandledrejection；若 pywebview 可注入 console hook 则收集）。
- H3 依次点击/切换六个页签，验证关键区域渲染（真实 state 数据：项目/模型/引擎状态）。
- H4 尽可能用真实 state 驱动：素材库显示已导入项目 → 分离台显示 stem/波形 → RVC 页显示 test01 与 checkpoint → 混音台显示音轨与导出按钮 → 设置页显示引擎状态与依赖。
- H5 截图：每个页签至少 1 张（`screencapture -x` 或 pywebview 截图），存 `docs/screenshots/`，命名 `01-library.png` … `06-settings.png`；另有主流程状态图。
- H6 若主流程自动化不可行：明确记录“人工/未自动化”及原因，并给出可复现的手动步骤。
- H7 1280×800 窗口尺寸可用性（缩放窗口后的基本检查，若可自动化）。

### I. 脚本交叉检查（`test_scripts.py`，轻量）
- I1 `scripts/` 下脚本存在、可执行位、路径不硬编码本机 `/Users/music/tool`（grep 检查）；`bash -n` 语法检查。
- I2 启动脚本能定位 Python 与 `backend/main.py`；不实际跑重安装（避免改动本机环境），仅静态 + 安全 dry-run（如有）。
- I3 `.gitignore` 覆盖 `workspace/`、模型、大文件；仓库内无音乐/大模型/密钥。

## 4. 性能记录

| 项目 | 素材 | 指标 | 目标 |
|---|---|---|---|
| 完整分离（UVR hq3 + dereverb + denoise） | 3–4 分钟真实歌曲（夏夜最后的烟火 279.6s） | 总耗时、各阶段耗时、峰值内存（若可测） | 记录实测 |
| 分离片段（70–80s） | 房东的猫片段 | 耗时（用于回归对照） | — |
| RVC convert | test01 模型，20–30s 人声 | 总耗时、每源耗时 | 记录实测 |
| 训练 | 60–90s 人声，10–15 epochs，batch 2–4 | 总耗时、每 epoch 耗时、预处理/提取/索引/预览耗时 | 记录实测 |
| 预览生成 | 12s 参考音频 × 2 checkpoint | 耗时 | 记录实测 |

计时在测试内用 `time.perf_counter()` 记录并写入 `docs/QA_REPORT.md`（或 `/tmp/music-cover-qa/timings.json` 汇总）。

## 5. 缺陷分级与流程

- **P0 阻塞**：主流程不可用、数据损坏/丢失、契约核心字段缺失、启动即崩、清理后仍残留/误删用户文件。
- **P1 严重**：主要功能结果错误（时长/声道/静音/转换失败）、错误不可读、任务卡死、重复运行残留、UI 白屏/JS 报错、安全（任意删除）。
- **P2 一般**：非关键字段缺失/命名不一致、体验问题、文档不符、性能明显偏慢。

流程：复现 → 抓证据（命令/日志/文件路径）→ `send_message` 给 `lead` + 对应 owner（pipeline/rvc/frontend/infra）→ 记入报告问题表 → 修复后按原用例复测 → 更新状态（OPEN→FIXED→VERIFIED/REOPENED）。不修改业务代码。

## 6. 退出标准

- P0=0，P1 清零或有明确书面豁免（lead 确认）；每条用例有 PASS/FAIL/BLOCKED 状态与证据。
- `docs/QA_REPORT.md` 含：结论、环境、逐条结果与证据、性能、问题清单与复测状态、未验证/风险清单。
- `docs/screenshots/` 含六页签与主流程截图。
- 未验证项明确列出：Windows 安装/启动/GPU、多人合唱质量、版权合规提示、全新机器从零安装、长时间稳定性等。

## 7. 未验证/风险（预计）

- Windows 全流程（脚本、路径、CUDA/CPU、`.exe` 命名）——本机仅 macOS 验证；只能静态检查脚本。
- 多人声/合唱分离质量（需要真实多说话人素材；仅能验证算法路径与降级）。
- 全新机器从零安装（网络/下载体积/镜像可用性）；本机环境已预装，只验证已有环境复用 + 缺依赖检测/下载逻辑（谨慎，不破坏共享模型）。
- 版权/合规：软件仅提供技术能力，需用户确认素材合法；UI 是否有版权提示待查。
- 长时间/大文件稳定性（超长歌曲、超大模型、磁盘满）与内存峰值。
