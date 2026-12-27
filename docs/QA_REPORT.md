# MusicCover Studio · QA 测试报告（T6 测试经理）

> 维护：qa（测试经理，独立验证）。测试计划见 [tests/PLAN.md](../tests/PLAN.md)；可重复测试在 `tests/`（除 `test_pipeline.py`、`test_rvc.py` 归开发）。
> 本报告所有结果均为**真实执行**（真实歌曲、真实 UVR/Applio 引擎、真实 pywebview 窗口），每条 PASS/FAIL 附命令、关键输出与文件证据。
>
> **状态：进行中（草稿）** — 已完成的模块：A 状态/契约、B 导入、F 混音、I 脚本；其余模块（C 分离、D 转换、E 训练、G 健壮性、H UI）执行中，完成后补全并给出最终结论。

## 1. 环境与测试数据

| 项 | 值 |
|---|---|
| 机器 | Apple Silicon（M4 / 10 核 / 16GB），macOS（`platform=darwin`），2026-12-27 |
| 桥接 Python | `/Users/music/tool/envs/uvr/bin/python`（audio-separator 0.49.1、pywebview 6.2.1、ncmdump、sherpa-onnx 2.0.4、numpy、soundfile、gradio） |
| RVC/Applio | `/Users/music/tool/rvc/Applio`，`.venv/bin/python`（torch 2.11，MPS 可用） |
| UVR 模型 | `/Users/music/tool/models/uvr`：`UVR-MDX-NET-Inst_HQ_3.onnx`、`Kim_Vocal_2.onnx`、`5_HP-Karaoke-UVR.pth`、`UVR-DeEcho-DeReverb.pth`、`UVR-DeNoise.pth`（121MB，测试前由 lead 补下载）+ 3 个索引 json |
| RVC 模型 | `/Users/music/tool/models/rvc/test01`（2 个保存点 `1e_6s`/`2e_12s`、`test01.index`；初始无 previews） |
| 多人声模型 | `workspace/models/diarization/`：pyannote segmentation 3.0 + 3dspeaker campplus 16k（测试 workspace 中由 `tests/_helpers.py` 从 QA 资产目录播种，确保可真实跑 diarization） |
| 测试隔离 | 每个模块独立 workspace：`/tmp/music-cover-qa/<module>/workspace`（`MUSIC_COVER_DATA`）；`settings.json` 指向本机引擎；`rvc_models_dir` 用 `cp -Rc` 克隆的 test01，训练/删除不污染共享模型目录 |
| 真实素材 | `~/Downloads/颜人中 - 夏夜最后的烟火.mp3`（279.588s，11.7MB）；`~/Downloads/房东的猫+-+你是我最愚蠢的一次浪漫.mp3`（212.466s，8.6MB）；`~/Music/网易云音乐/颜人中 - 夏夜最后的烟火.ncm`（11.2MB）；`欣小萌,ilem - 勾指起誓 (甜美版伴奏).ncm`（208.2s）；`洛天依Official,ilem - 勾指起誓 (Vocaloid版伴奏).ncm`（183.5s） |
| 片段 | 由真实歌曲用 ffmpeg 截取：75s（分离主用例）、60s（训练素材）、40s（两歌手拼接：夏夜 20s + 房东的猫 20s）、25s、15s、12s；均放在 `/tmp/music-cover-qa/media/`，不入库 |

**环境说明（重要）**：测试期间多个 agent 同时运行真实 UVR/Applio/UI 任务，机器出现明显资源争抢（4 个 audio-separator 并发、负载 8–10、swap 一度 12–14GB/16GB）。因此**绝对耗时明显高于顺序基线**（例：25s 片段 UVR 在本轮并发下耗时 159.6s；pipeline 顺序实测 hq3 25s 仅 29.7s）。本报告性能章节会同时给出“并发观测值”与“顺序/无争抢基线”引用，并在结论中注明。

**运行方式**：

```bash
cd /Users/music/tool/music-cover
# 单个模块（独立 workspace，自动清理）
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only state
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only import,separate,convert,mixer,robustness,scripts
# 较长训练模块（建议独立后台跑）
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only training
# UI 冒烟（真实 pywebview 窗口 + 截图；确保 42001 端口空闲、无其他实例）
/Users/music/tool/envs/uvr/bin/python tests/ui_smoke.py
# 直接 unittest（所有模块共用默认 workspace）
cd tests && /Users/music/tool/envs/uvr/bin/python -m unittest -v test_state
```

## 2. 结果总览

| 模块 | 用例 | 结果 | 耗时（本轮） | 证据 |
|---|---|---|---|---|
| A 状态/契约 `test_state.py` | 5 | ✅ PASS 5/5 | 2.5s | `/tmp/music-cover-qa/logs/state.log` |
| B 导入 `test_import.py` | 5 | ✅ PASS 5/5 | 2.4s | `/tmp/music-cover-qa/logs/import.log` |
| C 分离 `test_separate.py` | 5 | ⏳ 执行中 | — | `/tmp/music-cover-qa/logs/separate.log` |
| D 转换 `test_convert.py` | 6 | ⏳ 待执行 | — | — |
| E 训练 `test_training.py` | 4 | ⏳ 待执行（后台） | — | — |
| F 混音 `test_mixer.py` | 6 | ✅ PASS 6/6 | 173.4s（含 25s 片段 UVR 159.6s 并发争抢） | `/tmp/music-cover-qa/logs/mixer.log` |
| G 健壮性 `test_robustness.py` | 12 | ⏳ 待执行 | — | — |
| H UI 冒烟 `ui_smoke.py` | — | ⏳ 待执行 | — | `docs/screenshots/` |
| I 脚本 `test_scripts.py` | 6 | ✅ PASS 6/6 | 1.1s | `/tmp/music-cover-qa/logs/scripts.log` |

## 3. 详细结果与证据

### A. 状态与契约（`tests/test_state.py`）— ✅ PASS 5/5

运行：`/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only state`（隔离 workspace，播种 diarization 模型）。

| 用例 | 结果 | 证据 |
|---|---|---|
| A1 `get_state()` 字段齐全、JSON 可序列化、settings 路径存在 | ✅ | 顶层含 `version=0.1.0`、`platform=darwin`、`workspace`、`engines`、`deps`、`models`、`projects`、`active_project_id`、`settings`、`recent_jobs`、`task_errors={}`、`tasks`；settings 6 键路径全部存在 |
| A2 引擎检测 | ✅ | `engines.uvr.ok=true`、`python=…/envs/uvr/bin/python`、5 模型 alias 全 true；`engines.rvc.ok=true`、`dir=/Users/music/tool/rvc/Applio`、`pretraineds` 6 键（contentvec/rmvpe/fcpe/swift/f0G40k/f0D40k）全 true；`engines.diarization={ok:true,message:''}`（模型已播种） |
| A3 deps 仅列缺失且结构完整 | ✅ | 播种后 `deps=[]`（`deps.json`）；空 workspace 时 `deps=['diarization.segmentation','diarization.embedding']`（见 A5），每项含 `id/label/module/dest/urls/kind/size_mb`，file 依赖 dest 不存在、archive 依赖未解压 |
| A4 tasks / ping / save_settings | ✅ | `tasks` 含 7 个契约任务 + 额外 `set_active_checkpoint`；`ping()={ok:true,version:'0.1.0'}`；`save_settings` 持久化到 `workspace/settings.json`，未知键被忽略 |
| A5 空 workspace 自动探测（无 settings.json） | ✅ | 0.17s 完成；`projects=[]`、`active_project_id=null`、`task_errors={}`；自动探测 `uvr_python`、`rvc_dir`、`uvr_models_dir`、`rvc_models_dir=/Users/music/tool/models/rvc`（发现 `test01`）；**lead 修复后**：无 diarization 模型时 `engines.diarization={ok:false, message:'缺少多人声分离模型（说话人分割模型、说话人声纹模型），请在设置页一键下载'}`，deps 正确列出 2 项（见 `state_empty_autodetect.json`） |

备注：`empty-start settings.json exists: False` —— 空 workspace 首次 `get_state()` 只创建目录，不写 `settings.json`（首次 `save_settings` 才写）；`MUSIC_COVER_DATA/settings.json` 的自动探测路径工作正常，不影响使用，已在报告中记录。

### B. 导入（`tests/test_import.py`）— ✅ PASS 5/5

运行：`/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only import`。

| 用例 | 结果 | 证据 |
|---|---|---|
| B1 NCM 解密导入 | ✅ | `~/Music/网易云音乐/颜人中 - 夏夜最后的烟火.ncm` → 项目 `p_04d1b0f3`，`name='夏夜最后的烟火'`（来自 NCM `musicName` 元数据），`source.filename='颜人中 - 夏夜最后的烟火.ncm'`，`rel='original/颜人中 - 夏夜最后的烟火.mp3'`，时长 279.588s / 44100Hz / 2ch / mp3 / 11,198,684B；ffprobe 可解码；前 20s RMS −23.43dB（非静音）；`state=imported`、`stems=[]`；目录含 `project.json`、`original/`；`active_project_id=pid` |
| B2 mp3 导入 | ✅ | `房东的猫+-+你是我最愚蠢的一次浪漫.mp3` → `p_69882886`，`name='房东的猫+-+你是我最愚蠢的一次浪漫'`，时长 212.466s / 44100 / 2ch；`original/*.mp3` 与源文件字节数一致（8,575,800B，原样拷贝）；RMS −16.93dB |
| B3 多文件原子导入 | ✅ | 两份 NCM（勾指起誓甜美版/ Vocaloid 版）一次导入 → 2 个项目 `p_3447baff`（`勾指起誓 (甜美版伴奏)`，208.235s/44.1k/2ch）、`p_1a251e3a`（`勾指起誓 (Vocaloid版伴奏)`，183.529s/48k/2ch）；`active_project_id=最后一个`；均有完整目录与可解码音频 |
| B4 非法输入 | ✅ | 不存在路径 → error `导入失败：文件不存在：…`；目录 → error `不支持导入文件夹：media（…）`；`.txt` → error `不支持的文件格式：.txt（not_audio.txt）。支持 mp3 / wav / flac / m4a / mp4 等音频，以及网易云 .ncm 加密文件。`；三者的 job 均 `status=error`、error 非空；未创建任何项目/残留目录（项目集与目录集前后一致） |
| B5 当前项目切换/持久化 | ✅ | `set_active_project` 生效；新 `Api()` 实例读取到相同的 `active_project_id`（模拟重启）；不存在的 id 抛可读错误且 active 不变 |

### C. 分离（`tests/test_separate.py`）— ⏳ 执行中

### D. RVC 转换（`tests/test_convert.py`）— ⏳ 待执行

### E. 训练（`tests/test_training.py`）— ⏳ 待执行

### F. 混音导出（`tests/test_mixer.py`）— ✅ PASS 6/6

运行：`/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only mixer`（真实歌曲 25s 片段 `xianye_25s.mp3`；hq3 分离后导出；本轮 25s UVR 受并发争抢耗时 159.6s，导出本身 0.1–0.5s/次）。

| 用例 | 结果 | 证据 |
|---|---|---|
| F1 两轨 WAV 导出（项目内 exports/） | ✅ | `exports/mix_20261227_192446.wav`：4,410,088B；ffprobe `pcm_s16le` / 44100Hz / 2ch / 16-bit / 25.0s；`result={rel:'exports/mix_…wav', path:'<project>/exports/mix_…wav', duration:25.0}`；`path == project_dir/rel` 存在；`workspace/exports` 无泄漏；两轨混音 RMS 高于仅伴奏 |
| F2 muted 轨不参与 | ✅ | 人声 muted 导出与仅伴奏导出：RMS 均 0.11516、时长均 25.0s（一致）；全轨 muted → 可读错误 `所有音轨均已静音，没有可导出的声音。请取消静音后再导出。`（不产生静音文件） |
| F3 gain / pan / master | ✅ | 0dB→−6dB RMS 0.11516→0.05771，比值 0.501（理论 0.501）；master −6dB 比值 0.501；pan −1：L=0.11457 R=0；pan +1：L=0 R=0.11643；等功率校验：center vs hard-left 能量差 −3.08dB（契约“pan −1..1 等功率平衡”与实现 `_pan_gains` 一致：center 单位增益、hard pan 单声道单位增益） |
| F4 mp3 导出 | ✅ | `exports/mix_20261227_192450.mp3`：1,003,145B，codec=mp3，时长 25.0s，可解码非静音 |
| F5 错误路径 | ✅ | 空 tracks → `没有可导出的音轨…`；不存在 stem → `音轨不存在：s_nope（第 1 条）`；不存在项目 → `项目不存在或已被删除：p_nope`；非法格式 `ogg` → `不支持的导出格式：ogg（仅支持 wav 或 mp3）`；均为 job error 且信息可读 |
| F6 无副作用/重复导出 | ✅ | 连续两次导出生成不同文件（`mix_…446.wav`、`mix_…447.wav`；同秒冲突用 `_1` 后缀，未覆盖）；相同输入字节完全一致；源 stem 哈希不变；项目 stems 未变 |

### G. 健壮性（`tests/test_robustness.py`）— ⏳ 待执行

### H. UI 冒烟（`tests/ui_smoke.py`）— ⏳ 待执行

### I. 安装/启动脚本（`tests/test_scripts.py`）— ✅ PASS 6/6

运行：`/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only scripts`。

| 用例 | 结果 | 证据 |
|---|---|---|
| I1 必需文件/可执行位 | ✅ | 11 个文件齐全：`setup_macos.sh`(22,853B)、`setup_windows.ps1`(28,331B)、`start_macos.command`(3,309B)、`start_windows.bat`(2,954B)、`requirements.txt`(1,652B)、`requirements-uvr.txt`(1,443B)、`INSTALL.md`(38,769B)、`QUICKSTART.md`(29,733B)、`README.md`(24,797B)、`.gitignore`、`LICENSE`；mac 脚本有可执行位 |
| I2 语法检查 | ✅ | `bash -n` 通过：`setup_macos.sh`、`dev_run_macos.sh`、`start_macos.command`；`py_compile` 通过：`configure_settings.py`、`download_models.py` |
| I3 无本机路径硬编码 | ✅ | `scripts/`、`backend/*.py`、`web/src`、`web/dist`、`requirements*.txt` 未发现 `/Users/music/tool`、`/Users/naiteiy` 等本机路径；docs 中仅作开发机示例出现（INSTALL.md 1 处、REVIEW.md 7 处、ACCEPTANCE.md 13 处，已在风险中说明） |
| I4 Windows 脚本静态检查 | ✅（静态） | `setup_windows.ps1` 含 `param()`、requirements、Applio、ffmpeg、venv、audio-separator，无 bash 头；`start_windows.bat` 用 `%~dp0` 定位仓库并以 `backend\main.py` 启动，含 pywebview 检测；UTF-8 BOM；**本机无 pwsh，仅静态审查（见未验证）** |
| I5 仓库卫生 | ✅ | `.gitignore` 覆盖 `/workspace/`、`/engines/`、`*.pth`、`*.onnx`、`*.index`、`node_modules/`、`__pycache__/`，且未忽略 `web/dist`；仓库（除 gitignore 的 engines/workspace/node_modules）无 >8MB 大文件；requirements 含 pywebview/numpy/soundfile/requests/ncmdump 与 audio-separator |
| I6 安全 dry-run | ✅ | `setup_macos.sh --help` 正常（36 行，含 `--skip-engines`/`--with-models`）；`configure_settings.py --help`、`download_models.py --help` 正常；`start_macos.command` 含 `MUSIC_COVER_PYTHON`、`engines/app-venv`、`web/dist`、`backend/main.py` 回退链 |

备注：`start_windows.bat` 为 CRLF（84 CRLF / 84 LF）；仓库根曾出现空目录 `$TMP`（非 git 跟踪），devmgr 已清理，scripts 中未发现字面量来源（疑似临时命令变量未展开），列为 P2 观察项。

## 4. 性能记录（待补全）

## 5. 问题清单（待补全）

## 6. 未验证 / 风险（待补全）

## 7. 证据索引（待补全）
