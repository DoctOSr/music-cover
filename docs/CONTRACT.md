> **v0.2 说明（2026-12-27）**：桌面外壳已由 pywebview 切换为 **Electron**，信息架构拆为「项目 / 独立工具」，并新增 `import(ephemeral/name)`、`export_mix(files)`、`convert_file`、`train(files)`、`audio_file`、`get_project`、`cleanup_tool_projects` 等接口。
> 本文件的 pywebview 相关描述属于 v0.1 历史；**v0.2 以 `docs/CONTRACT_V2.md` 为准**，其余数据模型/任务语义继续沿用本文件。

# MusicCover Studio · 开发契约（前后端 / 各模块共享）

> 所有 agent 必须遵守本文件定义的接口与数据结构。改契约先改本文件并通知全队。
> 架构：**H5 前端（Vite + Vue3，构建为静态 dist）+ Python 桥接（pywebview JS API）**。
> 不启动任何 Python Web 服务；所有计算通过 pywebview 的 `window.pywebview.api.*` 调用。
> 音频通过 base64（mp3 预览）在浏览器内用 Web Audio API 解码、混音、实时预览。

## 1. 目录与归属

```
music-cover/
├── backend/
│   ├── config.py        [lead]  路径/引擎探测/设置
│   ├── store.py         [lead]  项目与模型 JSON 存储、ID、活跃项目
│   ├── jobs.py          [lead]  后台任务管理
│   ├── bridge.py        [lead]  pywebview JS API（window.pywebview.api）
│   ├── main.py          [lead]  桌面入口
│   ├── downloads.py     [lead]  依赖检查/一键下载、engine_status
│   ├── media.py         [pipeline] 音频 payload(base64 mp3 + peaks)、ffmpeg 裁剪
│   ├── separation.py    [pipeline] import / separate 任务
│   ├── mixer.py         [pipeline] export_mix 任务
│   ├── ncm.py           [pipeline] .ncm 解密（ncmdump）
│   ├── rvc.py           [rvc]   模型扫描、convert 任务、checkpoint 预览
│   ├── training.py      [rvc]   train 任务（预处理/提取/训练/索引/预览）
│   ├── diarization.py   [rvc]   多人声分离（sherpa-onnx，离线）
├── web/                 [frontend] Vite + Vue3 + TS 源码，web/dist 构建产物（提交）
├── scripts/             [docs]   一键安装/启动脚本（mac + win）
├── docs/                [docs]   QUICKSTART.md 傻瓜教程、截图
├── scripts/smoke_test.py? [lead]
├── README.md            [docs 主笔，lead 补充]
```

模块导出约定：

- `separation.py`: `TASKS = {"import": import_task, "separate": separate_task}`
- `mixer.py`: `TASKS = {"export_mix": export_mix_task}`
- `rvc.py`: `TASKS = {"convert": convert_task, "preview_checkpoints": preview_task}`，并导出同步函数 `set_active_checkpoint(model_id, checkpoint_id)` / `list_models()` / `get_model()` / `delete_model()`。
- `training.py`: `TASKS = {"train": train_task}`, 并导出 `train(model_id)` 供内部。
- 任务函数签名：`def xxx_task(job, params: dict) -> dict`；内部一切重活在此函数中完成（已经在线程里运行）。
- `job.report(progress=0..100, stage="", message="")`，`job.log(line)`。
- 模块 `deps()` 返回缺失依赖清单（见 §6），`downloads.py` 汇总下载。
- 所有重依赖（torch / sherpa_onnx / ncmdump）在函数内部 import，保证桥接启动不因缺失依赖崩溃。

## 2. 环境（config.py）

- `APP_DIR` = 仓库根目录；`WORKSPACE` = 默认 `APP_DIR/workspace`（gitignore），可用 `MUSIC_COVER_DATA` 覆盖。
- `workspace/settings.json`：`uvr_python`, `rvc_dir`, `rvc_python`, `uvr_models_dir`, `rvc_models_dir`, `ffmpeg`。
  未设置时自动探测（开发机布局）：`../envs/uvr/bin/python`、`../rvc/Applio`、`../models/uvr`、`../models/rvc`；
  也支持 `engines/uvr-venv`、`engines/Applio` 分发布局。Windows 下 python 路径换 `.venv/Scripts/python.exe`。
- UVR 通过子进程调用 `envs/uvr/bin/audio-separator`（或 `uvr_python -m audio_separator` 不行，必须用入口
  脚本或 `uvr_python` + `[audio_separator.cli]`？——统一用 `[uvr_python, <repo or engines>/...]`；
  实际做法：`subprocess.run([uvr_python, "-m", "audio_separator.utils.cli", ...])` **不可用**，
  直接用同目录的 `audio-separator` 可执行文件：`Path(uvr_python).with_name("audio-separator")`）。
- RVC 通过子进程调用 Applio：`[rvc_python, "core.py", <subcommand>, ...]`，`cwd=rvc_dir`，
  env 需带 `APPLIO_LOGS_DIR=<rvc_models_dir>`、`PYTORCH_ENABLE_MPS_FALLBACK=1`、`OMP_NUM_THREADS=1`、
  `KMP_DUPLICATE_LIB_OK=TRUE`。mac 上 MPS 可用。
- 模型目录：UVR 模型在 `uvr_models_dir`（需带 `download_checks.json`/`vr_model_data.json`/`mdx_model_data.json`）；
  RVC 模型在 `rvc_models_dir/<模型目录名>/`。

## 3. 数据模型（store.py / JSON）

项目目录 `WORKSPACE/projects/<project_id>/`，内 `project.json`：

```jsonc
{
  "id": "p_ab12cd34",
  "name": "歌曲名",
  "created_at": "2026-12-27T19:00:00+08:00",
  "updated_at": "...",
  "state": "imported" | "separated",
  "source": { "filename": "x.ncm", "rel": "original/x.mp3", "duration": 240.0,
              "sample_rate": 44100, "channels": 2, "format": "mp3", "size": 1234567 },
  "options": { /* 上次 separation 选项，见 §4 */ },
  "stems": [ Stem, ... ]
}
```

Stem：

```jsonc
{
  "id": "s_ab12cd34",
  "kind": "instrumental" | "vocals" | "speaker" | "chorus" | "converted",
  "label": "伴奏" | "人声（已去混响/降噪）" | "人声 A" | "合唱/重叠" | "人声 → 张三",
  "rel": "stems/vocals.wav",          // 相对项目目录
  "duration": 240.0, "sample_rate": 44100, "channels": 1,
  "source_stem_id": null,             // converted 指向原始人声 stem
  "model_id": null, "checkpoint_id": null, "model_label": null,
  "created_at": "..."
}
```

RVC 模型扫描（rvc.py 实时从 `rvc_models_dir` 读取，不依赖 model.json）：

```jsonc
{
  "id": "中文模型名",                    // 目录名（即模型名）
  "dir": "workspace/models/rvc/<id>",
  "name": "中文模型名",
  "source": "trained" | "imported",
  "checkpoints": [
    { "id": "c_ab12cd34", "label": "第 20 轮 · step 123", "epoch": 20, "step": 123,
      "filename": "xxx_20e_123s.pth", "rel": "xxx_20e_123s.pth",
      "preview_rel": "previews/xxx_20e_123s.mp3" | null, "preview_duration": 12.0 | null }
  ],
  "active_checkpoint_id": "c_xxx",
  "index_rel": "xxx.index" | null,
  "incomplete": false,                 // 训练中途失败但保留了保存点时为 true；前端可提示“未完成，可重训/补试听”
  "created_at": "...", "params": { "sample_rate": 40000, "f0_method": "rmvpe", ... }
}
```
模型元数据/预览/active 状态存于 `WORKSPACE/rvc_state.json`（key=模型目录名）及模型目录下 `previews/`。
扫描规则：`<name>_<epoch>e_<step>s.pth`（+ 兼容 `*_e_*s.pth`）。`G_*.pth`/`D_*.pth` 不是推理模型，不列。

## 4. 任务（bridge.submit(task, params)）

所有任务异步执行，返回 `job_id`；前端轮询 `api.job(job_id)`。

### import
`params = {"paths": ["/abs/a.ncm", "/abs/b.mp3", ...]}`（可多个；目录不支持，前端展开）
- 每个路径 → 新建一个项目；ncm 解密（ncmdump）；音频复制进 `original/`；ffprobe 元数据。
- 结果 `{"project_ids": ["p_..."], "active_project_id": "p_..."}`。

### separate
`params = {"project_id": "p_x", "options": {"vocal_model": "hq3"|"kim"|"karaoke",
"dereverb": true, "denoise": true, "multi_singer": true}}`
- 流程：UVR 人声/伴奏 → dereverb(去混响) → denoise(降噪) → 多人声 diarization（可选）→ 清理中间产物。
- **只保留最终 stem**：`instrumental` + 干净人声（单人或 `speaker`×N + 可选 `chorus`）。
  所有中间文件（原始人声、去混响中间、降噪中间、临时 wav）必须删除。
- 重建 stems：删除本项目所有旧 stems（包括 converted）；清空 stems 目录。
- 结果 `{"stem_ids": ["s_..."]}`。state 置 "separated"。
- 多人声：diarization 不可用/只有 1 人 → 只留一个 `vocals` stem（label "人声（已去混响/降噪）"）。
  ≥2 人：每个说话人一个 `speaker` stem（非本人片段静音，保持时间轴对齐），
  同时发声的重叠段（合唱）→ `chorus` stem；三段拼接后与原人声等长（不重复计权）。
  speaker 占位静音会保留；如无重叠则无 chorus。

### convert
`params = {"project_id": "p_x", "stem_ids": ["s_1", "s_2"], "model_id": "张三",
"checkpoint_id": "c_x", "pitch": 0, "index_rate": 0.75, "protect": 0.33, "f0_method": "rmvpe"}`
- 对每个源 stem 调 Applio `core.py infer`，输出 `stems/converted_<源stem id>_<模型slug>_<checkpoint短id>.wav`，
  kind="converted"，`source_stem_id` 指向源，label 如 "人声 A → 张三"。
- 替换口径：`(source_stem_id, model_id)` 唯一 —— 同一源轨 + 同一模型只保留最近一次转换（换 checkpoint/参数会替换旧轨旧文件）；不同模型、不同源可并存。失败不得留下悬空 converted 记录。
- 结果 `{"converted_stem_ids": [...]}`。

### train
`params = {"name": "新模型名", "sources": [{"project_id": "p_x", "stem_id": "s_y"}, ...],
"epochs": 60, "batch_size": 4, "save_every_epoch": 10, "sample_rate": 40000,
"f0_method": "rmvpe", "preview": {"project_id": "p_x", "stem_id": "s_z"}? }`
- v1 训练参数限制：`sample_rate` **仅 40000**；`f0_method` 仅 `rmvpe` / `fcpe`。
- 把源人声（可多个 project）转 wav 44.1k 单声道后拷入训练集 → Applio preprocess → extract →
  train（**不要传 `--save-every-weights`**：Applio 里它是 `is_flag=True, default=True`，Click 对默认 True 的 flag 显式传参会翻成 False，反而不写每轮推理模型；不传即默认每轮保存 `<name>_<e>e_<s>s.pth`）→ index。
- 训练完成后对每个 save 点生成试听：用 preview 源（默认取数据集中最长音频的前 12s）跑一次 infer，
  输出 mp3 到模型目录 `previews/`，写入 rvc_state。
- 结果 `{"model_id": "..."}`；模型立刻可从 `api.get_state().models` 看到。
- 训练进度：解析 Applio 输出 `epoch=(\d+)`，进度 = epoch/总轮数。

### preview_checkpoints
`params = {"model_id": "张三", "project_id": "p_x"?, "stem_id": "s_y"?}`
- 给没有 preview 的 checkpoint 生成试听（参考音频优先用传入 stem，否则用模型目录里的 reference.wav，
  否则用已存在的任一 preview 音频截 12s，都没有则报错）。结果 `{"previews": [{"checkpoint_id","preview_rel"}]}`。

### export_mix
`params = {"project_id": "p_x", "tracks": [{"stem_id": "s_1", "gain_db": 0.0, "pan": 0.0,
"muted": false}], "format": "wav"|"mp3", "master_gain_db": 0.0}`
- 硬性混音（numpy 求和，16-bit WAV），长度取所有轨最大值；muted 跳过；pan -1..1 等功率平衡。
- 输出到**项目内** `projects/<pid>/exports/mix_<时间戳>.<ext>`；结果 `{"rel": "exports/...", "path": "/abs/...", "duration": 240.0}`（rel 相对项目目录）。

### download_deps
`params = {}`，由 downloads.py 汇总各模块 `deps()` 缺失项下载（UVR 模型 / RVC 预训练 / 发音模型）。
结果 `{"downloaded": [ids]}`。

**deps() 返回项结构**（downloads.py 只认这些键）：
```jsonc
{"id": "uvr.denoise", "label": "UVR 降噪模型", "module": "uvr",
 "dest": "/abs/目标文件或目录",          // 文件模型写目标文件路径；目录/压缩包写目标目录
 "urls": ["https://镜像优先...", "https://备用..."],
 "kind": "file" | "tar.bz2" | "zip",    // 默认 file；压缩包会下载后解压到 dest
 "size_mb": 121}                         // 仅用于展示
```
`deps()` 只返回**当前缺失**的项（存在即跳过）。三个 UVR 辅助 json 的 id 建议 `uvr.aux.<name>`。

## 5. Bridge JS API（window.pywebview.api）

所有方法返回可 JSON 序列化的值；前端统一 `call(name, ...args)` 包 Promise。

| 方法 | 参数 | 返回 |
|---|---|---|
| `get_state()` | – | State（见下） |
| `submit(task, params)` | 任务名, dict | job id |
| `job(job_id)` | – | Job |
| `jobs(limit?)` | – | [Job 摘要] |
| `pick_files()` | – | `[绝对路径]` / `[]`（原生打开文件对话框，过滤音频+ncm） |
| `save_upload(filename, b64)` | 拖拽上传兜底 | `{"path": 绝对路径}` |
| `audio(project_id, stem_id)` | – | `{"b64": mp3 base64, "peaks": [0..1 × N], "duration": s, "format": "mp3"}` |
| `checkpoint_audio(model_id, checkpoint_id)` | – | 同上（无预览则返回 null） |
| `delete_project(project_id)` | – | true |
| `delete_stem(project_id, stem_id)` | – | true |
| `set_active_project(project_id)` | – | true |
| `set_active_checkpoint(model_id, checkpoint_id)` | – | true |
| `delete_model(model_id)` | – | true（仅删 workspace 里的模型目录，谨慎） |
| `reveal(path)` | 绝对路径 | true（在 Finder/资源管理器里显示） |
| `save_settings(patch)` | dict | 最新 settings |
| `open_workspace()` | – | true |
| `ping()` | – | `{"ok": true, "version": "..."}` |

补充：`submit` 返回 `{"id": job_id}`；`get_state()` 还附带 `task_errors`（模块加载失败原因）与 `tasks`（已注册任务名）。
`save_upload` 的 `b64` 可以是纯 base64 或 data URL；返回 `{"path": 绝对路径}`，随后把该路径放进 `import` 的 `paths`。

Job：
```jsonc
{ "id": "j_xxx", "task": "separate", "status": "queued|running|done|error",
  "progress": 0..100, "stage": "UVR 人声分离", "message": "…",
  "log": ["…", "…"], "result": {...}|null, "error": "...|null",
  "created_at": "...", "updated_at": "..." }
```

State：
```jsonc
{
  "version": "0.1.0", "platform": "darwin|win32|linux", "workspace": "/abs",
  "engines": {
    "uvr": {"ok": true, "python": "...", "message": "",
             "models": {"hq3": true, "kim": true, "karaoke": true, "dereverb": true, "denoise": true}},
    "rvc": {"ok": true, "dir": "...", "python": "...", "message": "",
             "pretraineds": {"contentvec": true, "rmvpe": true, "fcpe": true, "swift": true, "f0G40k": true, "f0D40k": true}},
    "diarization": {"ok": true, "message": ""}
  },
  "deps": [ {"id": "uvr.denoise", "label": "UVR 降噪模型", "module": "uvr", "size_mb": 121} ],
  "models": [ Model ],
  "projects": [ Project ],          // 含完整 stems
  "active_project_id": "p_x" | null,
  "settings": {...},
  "recent_jobs": [ Job 摘要 ]
}
```

## 6. deps() 清单

- `separation.deps()`：UVR 模型文件（hq3/kim/karaoke/dereverb/denoise + 三个 json），
  `{"id":"uvr.<alias>", "label":"UVR · MDX HQ3 人声模型", "module":"uvr", "filename":"...", "urls":["https://镜像优先...", "https://备用..."], "dest":"<abs>", "kind":"file"}`
- `rvc.deps()`：contentvec(`pytorch_model.bin`, `config.json`)、rmvpe、fcpe、swift、f0G40k、f0D40k。
- `diarization.deps()`：sherpa-onnx 分割模型与说话人 embedding 模型（解压目录也算 ok）。
- 下载实现（downloads.py，lead）：依次尝试 urls（hf-mirror → 官方 → 代理），必要时 aria2；解压 tar.bz2。
  已存在则跳过。

## 7. 前端要求（frontend）

- Vite + Vue 3 + TypeScript，`base: "./"`，构建到 `web/dist`（提交 dist）。
- 页面（侧边栏或顶部页签）：**素材库 / 分离台 / RVC 音色 / 人声训练 / 混音台 / 设置**。
- 深色现代 UI，响应式到 1280×800 窗口；关键交互有 loading/进度/错误提示；中文界面。
- 音频：`call('audio', pid, sid)` → base64 → `AudioContext.decodeAudioData`；波形用 peaks 自绘 canvas。
  混音台用 Web Audio（GainNode/PannerNode/主增益）实时预览全部轨；每轨 音量(dB)/声像/静音/独奏；
  播放/暂停/停止/点击波形跳转；导出按钮 `submit('export_mix', ...)`。
- 任务进度：提交后每 500-800ms 轮询 `job`，显示 stage/progress/log；完成后重新 `get_state()`。
- 轮询实现注意：页面隐藏时降低频率；组件卸载/切换项目时清理定时器。
- 首次进入若 `engines.*.ok === false` 或 `deps.length > 0`，顶部横幅引导到「设置」一键下载。
- 设置页：各引擎状态、缺失依赖列表 + 一键下载、打开工作目录、各路径显示。
- 支持拖拽音频文件到页面：用 `save_upload(name, base64)` 上传后走 import。
- 训练页：选择若干人声 stem（跨项目可多选）→ 名称/轮数/batch/保存间隔 → 开始训练；
  模型列表显示每个 checkpoint 的试听（`checkpoint_audio`）、"设为当前"按钮。
- 混音台：项目内 instrumental/vocals/speaker/chorus/converted 都可加入音轨；converted 与源 stem 默认互斥提示。

## 8. 验收

- `python backend/main.py` 启动窗口；无引擎/依赖缺失时界面能打开并提示。
- 用本机歌曲（含 .ncm）完成：导入 → 分离（UVR+去混响+降噪，多人声可选）→ RVC 转换 → 混音导出。
- 训练页能一键训出模型并在混音台预览。
- 所有中间产物清理：项目 `stems/` 只含最终 stem。
