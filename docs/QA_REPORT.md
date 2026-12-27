# MusicCover Studio · QA 测试报告（T6 测试经理）

> 维护：qa（测试经理，独立验证）。测试计划见 [tests/PLAN.md](../tests/PLAN.md)；可重复测试在 `tests/`（除 `test_pipeline.py`、`test_rvc.py` 归开发）。
> 本报告所有结果均为**真实执行**：真实歌曲（含网易云 `.ncm`）、真实 UVR/Applio 引擎、真实 pywebview 窗口；每条 PASS/FAIL 附命令、关键输出与文件证据。测试时间：2026-12-27 19:10–20:30（Asia/Shanghai）；被测试版本：工作区未提交状态（`backend/`、`web/dist`、`scripts/`、`docs/`），UI 测试所用最终 dist 为 **19:49 构建**（`index-DaC_MkkG.js` + `style-nwJlkoIg.css`，含启动竞态/隐藏窗口 rAF 修复；`web/dist/index.html` mtime 19:49）。

## 0. 结论摘要

- **自动化用例**：A 状态/契约 5/5 ✅、B 导入 5/5 ✅、C 分离 5/5 ✅、D 转换 6/6 ✅、E 训练 4/4 ✅、F 混音 6/6 ✅、G 健壮性 12/12 ✅（136.9s）、I 脚本静态 6/6 ✅；H UI 冒烟（真实 pywebview，19:49 dist）**52/52 检查通过 + 19 步 UI 驱动主流程全部通过 + 12 张截图** ✅。
- **主流程真实跑通**：NCM 解密导入 → 分离（UVR + 去混响 + 降噪，含多人声真实 diarization 与降级）→ RVC 转换（test01 与自训练 `qa_mini`）→ 混音导出（WAV/MP3）→ 训练（10 epochs，产出 2 个保存点 + 2 个 11.98s 试听 + index）。**UI 端到端**：真实窗口内点击「开始分离」→「转换为所选音色」→「导出混音（WAV）」，对应真实 separate/convert/export_mix 任务全部完成，导出 `exports/mix_20261227_200935.wav`（2,646,044B / 15.0s）。
- **P0/P1 缺陷**：QA 独立测试**未发现遗留 P0/P1 产品缺陷**；测试期间发现并已由对应 owner 修复/验证的问题见 §5（diarization 状态语义、Applio `--save-every-weights` flag 反转、UI bridge 注入竞态、路径穿越/删除保护、缓存刷新、下载失败/运行中删除等）。
- **重要环境风险**：MPS 上**两个独立进程同时训练/推理会互相卡死**（R-35，实测两次：QA training × rvc selftest、QA training × PM 推理/UI；应用内单实例 + HEAVY 信号量可避免同 workspace/同进程并发，跨实例/多实例仍可能发生）；训练被外部终止会保留 `incomplete` 保存点（R-37 截断 pth 校验已由 rvc 补，QA 未做写入瞬间故障注入复测）；屏幕锁定期间 `screencapture` 黑屏且 WebKit 暂停 rAF（截图改用 WKWebView 原生快照 + 测试侧禁动画/rAF 兜底）。详见 §6。
- **Windows 未实机验证**（静态审查通过）；全新机器从零安装、多人合唱主观质量等未验证项见 §6；全曲 279.6s 分离由 PM 独立实测 170.6s（轻中度负载），QA 以 75s 片段顺序基线 + PM 数据交叉记录。

## 1. 环境与测试数据

| 项 | 值 |
|---|---|
| 机器 | Apple Silicon（M4 / 10 核：4P+6E / 16GB），macOS（`platform=darwin`），2026-12-27 |
| 桥接 Python | `/Users/music/tool/envs/uvr/bin/python`（audio-separator 0.49.1、pywebview 6.2.1、ncmdump、sherpa-onnx 2.0.4、numpy、soundfile、gradio） |
| RVC/Applio | `/Users/music/tool/rvc/Applio`，`.venv/bin/python`（torch 2.11，MPS 可用）；Applio 3.x `core.py` |
| UVR 模型 | `/Users/music/tool/models/uvr`：`UVR-MDX-NET-Inst_HQ_3.onnx`、`Kim_Vocal_2.onnx`、`5_HP-Karaoke-UVR.pth`、`UVR-DeEcho-DeReverb.pth`、`UVR-DeNoise.pth`（121MB，测试前由 lead 补下载）+ 3 个索引 json |
| RVC 模型 | `/Users/music/tool/models/rvc/test01`（保存点 `1e_6s`/`2e_12s`、`test01.index`；初始无 previews）；QA 在隔离 workspace 中用 `cp -Rc` 克隆使用，不污染共享目录 |
| 多人声模型 | `workspace/models/diarization/`：pyannote segmentation 3.0 + 3dspeaker campplus 16k（QA 资产 `/tmp/music-cover-qa/assets/diarization`，`tests/_helpers.py` 播种到每个测试 workspace；阈值 `MUSIC_COVER_DIAR_THRESHOLD` 默认 **0.75**） |
| 测试隔离 | 每模块独立 workspace：`/tmp/music-cover-qa/<module>/workspace`（`MUSIC_COVER_DATA`）；`settings.json` 指向本机引擎；`rvc_models_dir` 用克隆的 test01；每模块运行前清空 |
| 真实素材 | `~/Downloads/颜人中 - 夏夜最后的烟火.mp3`（279.588s，11.7MB）；`~/Downloads/房东的猫+-+你是我最愚蠢的一次浪漫.mp3`（212.466s，8.6MB）；`~/Music/网易云音乐/颜人中 - 夏夜最后的烟火.ncm`（11.2MB）；`欣小萌,ilem - 勾指起誓 (甜美版伴奏).ncm`（208.2s）；`洛天依Official,ilem - 勾指起誓 (Vocaloid版伴奏).ncm`（183.5s） |
| 片段 | 由真实歌曲 ffmpeg 截取（`/tmp/music-cover-qa/media/`，不入库）：75s（分离主用例）、60s、40s（两歌手拼接：夏夜 20s + 房东的猫 20s）、25s、15s、12s |

**资源争抢说明（影响耗时数字）**：测试期间多个 agent 同时运行真实 UVR/Applio/UI 任务，机器多次出现 3–4 个 audio-separator 并发、负载 8–10、swap 12–16GB/16GB。**并发时的绝对耗时远高于顺序基线**（例：25s 片段 UVR 并发下 159.6s；pipeline 顺序实测 hq3 25s 仅 29.7s）。§5 同时给出“QA 观测值（注明负载）”与“顺序基线（pipeline/devmgr 实测引用）”。

**运行方式**（bridge python；无 pytest 依赖，纯 unittest）：

```bash
cd /Users/music/tool/music-cover
# 单模块（独立 workspace，自动清理；重任务请串行、勿并发训练/推理）
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only state
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only import,separate,convert,mixer,robustness,scripts
/Users/music/tool/envs/uvr/bin/python tests/run_all.py --only training      # 约 3.5 分钟（空闲单跑）
# UI 冒烟（真实 pywebview + WKWebView 截图 + 驱动主流程 + entry/lock 冒烟；确保 42001 空闲）
/Users/music/tool/envs/uvr/bin/python tests/ui_smoke.py                    # 完整（含 UVR/RVC/导出 UI 驱动）
/Users/music/tool/envs/uvr/bin/python tests/ui_smoke.py --display-only     # 仅六页签+截图（不占 MPS）
/Users/music/tool/envs/uvr/bin/python tests/ui_smoke.py --entry-only       # 仅 main.py --test-js + 单实例锁
# 直接 unittest（共用默认 workspace）
cd tests && /Users/music/tool/envs/uvr/bin/python -m unittest -v test_state
```

## 2. 结果总览

| 模块 | 用例 | 结果 | 耗时 | 证据 |
|---|---|---|---|---|
| A 状态/契约 `test_state.py` | 5 | ✅ PASS 5/5 | 2.5s | `/tmp/music-cover-qa/logs/state.log` |
| B 导入 `test_import.py` | 5 | ✅ PASS 5/5 | 2.4s | `/tmp/music-cover-qa/logs/import.log` |
| C 分离 `test_separate.py` | 5 | ✅ PASS 5/5 | 99.2s（最终低负载重跑；75s 默认分离 36.09s） | `/tmp/music-cover-qa/logs/separate.log`、`/tmp/music-cover-qa/separate/evidence/` |
| D 转换 `test_convert.py` | 6 | ✅ PASS 6/6 | 198.3s | `/tmp/music-cover-qa/logs/convert.log` |
| E 训练 `test_training.py` | 4 | ✅ PASS 4/4 | 214.6s | `/tmp/music-cover-qa/logs/training.log` |
| F 混音 `test_mixer.py` | 6 | ✅ PASS 6/6 | 173.4s（含 25s UVR 争抢 159.6s） | `/tmp/music-cover-qa/logs/mixer.log` |
| G 健壮性 `test_robustness.py` | 12 | ✅ PASS 12/12 | 137.1s | `/tmp/music-cover-qa/logs/robustness.log`（完整日志，12 tests OK） |
| H UI 冒烟 `tests/ui_smoke.py` | 52 检查 + 19 步驱动流程 + entry/lock | ✅ PASS | ~1.5–2min（含 entry 9.1s、lock <1s） | `docs/screenshots/`、`ui_smoke_report.json` |
| I 脚本 `test_scripts.py` | 6 | ✅ PASS 6/6 | 1.1s | `/tmp/music-cover-qa/logs/scripts.log` |

## 3. 详细结果与证据

### A. 状态与契约（`tests/test_state.py`）— ✅ PASS 5/5（2.5s）

| 用例 | 结果 | 证据 |
|---|---|---|
| A1 `get_state()` 字段/类型/JSON 可序列化/路径存在 | ✅ | 顶层 `version=0.1.0`、`platform=darwin`、`workspace`、`engines`、`deps`、`models`、`projects`、`active_project_id`、`settings`、`recent_jobs` + `task_errors={}`、`tasks`；settings 6 键路径全部存在 |
| A2 引擎检测 | ✅ | `engines.uvr.ok=true`（python=桥接 python，5 模型全 true）；`engines.rvc.ok=true`（dir=/Users/music/tool/rvc/Applio，`pretraineds` 6 键：contentvec/rmvpe/fcpe/swift/f0G40k/f0D40k 全 true）；`engines.diarization={ok:true,message:''}`（模型已播种）且 deps 无 diarization 项 |
| A3 deps 仅列缺失且结构完整 | ✅ | 播种后 `deps=[]`；空 workspace 时 `deps=['diarization.segmentation','diarization.embedding']`，均含 `id/label/module/dest/urls/kind/size_mb`，且 file 依赖 dest 不存在、archive 未解压 |
| A4 tasks / ping / save_settings | ✅ | `tasks` 含 7 个契约任务：`import/separate/convert/preview_checkpoints/train/export_mix/download_deps`（`set_active_checkpoint` 为同步 API，不在 TASKS；与 UI `state_compare.tasks` 7 项一致）；`ping()={ok:true,version:'0.1.0'}`；`save_settings` 持久化、未知键忽略 |
| A5 空 workspace 自动探测（无 settings.json） | ✅ | 0.17s；`projects=[]`、`active_project_id=null`、`task_errors={}`；自动探测 uvr_python/rvc_dir/uvr_models_dir/rvc_models_dir(=/Users/music/tool/models/rvc，发现 test01)；**无 diarization 模型时** `engines.diarization={ok:false, message:'缺少多人声分离模型（说话人分割模型、说话人声纹模型），请在设置页一键下载'}`，deps 正确列 2 项（`state_empty_autodetect.json`） |

观察（P2，不影响使用）：空 workspace 首次 `get_state()` 只创建目录、不写 `settings.json`（首次 `save_settings` 才落盘）；自动探测路径已生效。

### B. 导入（`tests/test_import.py`）— ✅ PASS 5/5（2.4s）

| 用例 | 结果 | 证据 |
|---|---|---|
| B1 NCM 解密导入 | ✅ | `颜人中 - 夏夜最后的烟火.ncm` → `p_04d1b0f3`，`name='夏夜最后的烟火'`（取 NCM `musicName` 元数据），`source.filename` 保留 `.ncm` 原名，`rel=original/颜人中 - 夏夜最后的烟火.mp3`，279.588s / 44100Hz / 2ch / mp3 / 11,198,684B；ffprobe 可解码，前 20s RMS −23.43dB；`state=imported`、`stems=[]`、`active_project_id=pid` |
| B2 mp3 导入 | ✅ | `房东的猫+-+你是我最愚蠢的一次浪漫.mp3` → `p_69882886`，212.466s / 44.1k / 2ch；`original/*.mp3` 与源字节数一致（8,575,800B，原样拷贝）；RMS −16.93dB |
| B3 多文件原子导入 | ✅ | 两份 NCM 一次导入 → 2 个项目：`勾指起誓 (甜美版伴奏)`（208.235s/44.1k/2ch）、`勾指起誓 (Vocaloid版伴奏)`（183.529s/48k/2ch）；`active_project_id=最后一个`；均有完整目录与可解码音频 |
| B4 非法输入 | ✅ | 不存在路径 → `导入失败：文件不存在：…`；目录 → `不支持导入文件夹：media（…）`；`.txt` → `不支持的文件格式：.txt（not_audio.txt）。支持 mp3 / wav / flac / m4a / mp4 等音频，以及网易云 .ncm 加密文件。`；均 job error、error 非空、**不创建项目/不残留目录**（整批原子校验） |
| B5 当前项目切换/持久化 | ✅ | `set_active_project` 生效；新 `Api()` 实例（模拟重启）读到相同 active；不存在 id 抛可读错误且 active 不变 |

### C. 分离（`tests/test_separate.py`）— ✅ PASS 5/5（99.2s，最终重跑低负载单独执行）

> 真实歌曲 75s 片段 `xianye_75s.mp3`（`颜人中 - 夏夜最后的烟火` 45–120s）；真实 UVR hq3/kim + dereverb + denoise；多人声用两歌手交替拼接 40s（夏夜 20s + 房东的猫 20s，**无重叠**）。最终重跑 20:15–20:17，机器低负载、无并发 UVR/训练（PM 链已结束）；新日志 `/tmp/music-cover-qa/logs/separate.log`（Ran 5 tests OK），evidence 在 `/tmp/music-cover-qa/separate/evidence/`（含 `multi_singer_project.json`、`sep_run1/`、`timings.json`）。

| 用例 | 结果 | 证据 |
|---|---|---|
| C1/C2/C3 默认分离（hq3 + 去混响 + 降噪，multi_singer=false） | ✅ | job done **36.09s**；阶段：UVR 0→19.5s、去混响 19.5→29.2s、降噪 29.2→36.1s、整理输出；`stems/instrumental.wav`（`伴奏`，75.0s，44100Hz/2ch，13,230,078B，RMS −18.81dB，silent 0%）与 `stems/vocals.wav`（`人声（已去混响/降噪）`，74.993s，44100Hz/2ch，13,228,878B，RMS −19.28dB，silent 11.6%），均 PCM WAV 可解码；与源时长差 <0.2s；`stems/` 仅 2 个最终文件；项目目录仅 `project.json/original/stems`，无 `.tmp_sep`/raw/中间物，workspace 无 stray 音频（`cache/` 为预览缓存）；`audio()` payload（mp3 b64 + 1500 peaks + duration + format）通过；进度单调至 100、stage 清晰；日志含去混响/降噪阶段与输出；源文件哈希不变 |
| C4 重复分离替换 + 选项生效 | ✅ | 换 `vocal_model=kim`、`dereverb=false`、`denoise=false`：**18.65s**；旧 stems（旧 id）全部替换、`stems/` 仅新 2 文件、无旧残留；run1(hq3+去混响+降噪) vs run2(kim plain)：rms_ratio=1.004、mean_abs_diff=0.00339（音频不同，选项/模型实际生效，非破坏性）；时长 75.0s；`state=separated` |
| C5 多人声（multi_singer=true）—按实际情况 | ✅ | 两歌手交替 40s（无重叠）：control 单人声 12.21s；multi_singer=true **16.11s** → stems = `instrumental` + `speaker A`（人声 A）+ `speaker B`（人声 B）——**2 位说话人；无 chorus**（因片段无重叠，符合契约“如无重叠则无 chorus”）；两 speaker 均 40.0s 对齐、含静音段；对照单人声：control_voiced=750 帧（50ms）、overlap_frames=1/800、未分配 voiced=80 → **coverage 89.33%**、**energy_ratio=1.000**（speaker 能量和与原人声一致，不重复计权）。**降级路径**（首轮无 diarization 模型时实测）：multi_singer=true → 单 `vocals` stem，日志 `说话人分离不可用（缺少 sherpa-onnx 或模型），降级为单人声 stem`，job 不失败。**chorus/重叠分支未出现在 QA 片段**：由 devmgr 构造 20s 真实重叠（A 0–6s、A+B 6–14s、B 14–20s）独立验证——2 speakers + `chorus.wav`(0.64s)，三轨 20.0s 对齐、活跃区 `sum(speakers)+chorus` 与原音逐采样相等（max diff=0）；但 8s 实际重叠只标出 0.64s → 重叠召回有限（chorus 为辅助/实验性）；PM 100s 合成双人：2 speakers + chorus 9.47s（预期约 30s）；rvc 自测 100s 同类约 10s/30s |
| C6 删除音轨 + audio 载荷 | ✅ | 25s 项目分离 10.15s；`delete_stem` 后 JSON 与磁盘同步移除、派生 converted 级联；删除后 `audio()` 抛可读错误；不存在 stem 返回 False 不崩溃；全部删除后 `stems/` 清空 |
| C7 进度/日志可读性 | ✅ | 阶段转换清晰（UVR→去混响→降噪→整理输出）、progress 单调、最终 100；日志前缀 `[UVR 人声分离]/[去混响]/[降噪]/[整理输出]` |
| C8 错误路径 | ✅ | 不存在项目 → `项目不存在或已被删除：p_does_not_exist`；原始音频缺失 → `项目原始音频文件缺失，请重新导入该歌曲后再分离。`；项目保持 imported、未损坏 |

### D. RVC 转换（`tests/test_convert.py`）— ✅ PASS 6/6（198.3s；15s 真实片段 `xianye_15s.mp3` + 克隆 `test01`）

| 用例 | 结果 | 证据 |
|---|---|---|
| D1 模型扫描 | ✅ | `test01`：`source=imported`、2 个保存点 `test01_1e_6s.pth`（第 1 轮 · step 6）/`test01_2e_12s.pth`（第 2 轮 · step 12）、`active_checkpoint_id=c_c2fb26a8`、`index_rel=test01.index`（存在）；`G_*`/`D_*` 不列出；初始 `preview_rel=None`（无 previews） |
| D2 `preview_checkpoints` + `checkpoint_audio` | ✅ | 两个保存点均生成 `previews/test01_1e_6s.mp3`/`test01_2e_12s.mp3`：11.98s、192,722B、mp3、RMS −16.61/−18.03dB；`preview_duration=11.98` 写入；`rvc_state.json` 记录 `checkpoints[filename]={preview_rel,preview_duration}` + `active_checkpoint_id`；`checkpoint_audio` 返回 `{b64,peaks,duration,format:'mp3'}` 且 b64 可解码；重复调用 0.3s 幂等；未知模型/保存点可读报错 |
| D3 转换 stem | ✅ | test01 + 1e 保存点转换 15s 人声：`stems/converted_s_bf103be3_test01_10c310a7.wav`（kind `converted`，label `人声 → test01`，`source_stem_id` 指向源、`model_id=test01`、`checkpoint_id`、`model_label=test01`）；14.98s（源 15.0s）、44100Hz、mono、pcm_s16le、1,321,314B；RMS 非静音；首次 25.03s（MPS 冷启动），重复 16.93s |
| D4 重复转换替换 | ✅ | 同源+同模型+同 checkpoint 再转：旧 converted stem 被替换为新 id；磁盘仅 1 个 `converted_*` 文件；`stems/` 与 `project.stems` 一一对应；无重复记录 |
| D5 active checkpoint | ✅ | `set_active_checkpoint` 切换 → `get_state().models.active_checkpoint_id` 更新、`rvc_state.json` 持久化、新 `Api()` 实例读到；非法 checkpoint 抛可读错误且 active 不变；可恢复 |
| D6 错误与删除安全 | ✅ | 未知模型 → `RVC 模型不存在：no_such_model`；不存在 stem → `源音轨不存在：s_nope`；不存在 checkpoint → `保存点不存在：c_does_not_exist`（均 <0.3s error）；`delete_model` 仅删克隆的 `qa_delete_me`，test01 完好；不存在模型返回可读错误/False；路径穿越/非法名由 `rvc._clean_model_id` 拒绝（见 G test_06） |

备注：`convert` 省略 `checkpoint_id` 时按实现默认使用 `active_checkpoint_id`（代码核对；最终用例中改为验证非法 checkpoint 报错，未单独跑“省略默认”分支）。

### E. 训练（`tests/test_training.py`）— ✅ PASS 4/4（214.6s，空闲单跑，MPS 无并发）

> 素材：复用 separate 产出的真实 75s 干净人声（`p_c73f59f5` 的 vocals，kim 分离）+ convert 的 15s 项目；参数 `epochs=10, batch_size=2, save_every_epoch=5, sample_rate=40000, f0_method=rmvpe`；参考音频=75s 人声（截 12s 试听）。

| 用例 | 结果 | 证据 |
|---|---|---|
| E1 小模型训练产出 | ✅ | job done，`elapsed=202.23s`；阶段：准备训练 1.0s / 音频预处理 2.0s / 提取特征 9.1s / 训练模型 178.1s / 生成索引 1.0s / 生成试听 11.1s；产出 `qa_mini_5e_70s.pth`（55.17MB）与 `qa_mini_10e_140s.pth`（55.17MB）；`qa_mini.index`（12.7MB）；`reference.wav`（1.06MB）；`model_info.json`；模型目录 119MB；`datasets/qa_mini` 6.3MB；`list_models/get_state().models` 立即可见 `qa_mini`（`source=trained`、`active_checkpoint_id=10e`、`incomplete=false`、2 个 checkpoint `第 5 轮 · step 70`/`第 10 轮 · step 140`）；中间件 `sliced_audios/extracted/f0/f0_voiced/eval/G_*.pth/D_*.pth` 已清理 |
| E2 每个保存点有试听 | ✅ | `previews/qa_mini_5e_70s.mp3`、`previews/qa_mini_10e_140s.mp3`：均 11.98s / 192,722B / mp3 / RMS −22.91dB、−19.69dB；`preview_duration=11.98` 写入 rvc_state；`checkpoint_audio` 对两保存点均返回 b64/peaks/duration |
| E3 进度/日志可读 | ✅ | progress 采样 18 个不同值（0→7→16→36→41→…→86→88→90→94.5→100）；stage 覆盖 准备训练/音频预处理/提取特征/训练模型/生成索引/生成试听/训练完成；日志 81 行（epoch=1..10、step、保存、索引、试听） |
| E4 训练后模型可立即转换 | ✅ | 用 `qa_mini` 的 10e 保存点转换 12–15s 人声：`stems/converted_s_bf103be3_qa_mini_cff75ed2.wav`（label `人声 → qa_mini`），14.98s、44100Hz、RMS −20.03dB，耗时 6.09s |
| E5 同名重训 | ✅ | 同名 `qa_mini` 再训 → job error `同名模型已存在：qa_mini，请更换模型名称`（1.0s），旧模型（2 保存点）完整保留未被破坏 |
| E6 训练错误路径 | ✅ | 空 sources → `请选择至少 1 条人声素材用于训练`；不存在 stem → `音轨不存在：s_nope`；非法模型名 `../qa_escape`/`..`/`qa/escape`/`''` → 可读中文错误，无越界目录/无模型目录残留 |

性能：总 202.23s；**每 epoch 20.2s（整体）/ 17.9s（训练阶段）**；空闲单跑下 epoch 5 的 `G_/D_`（1.3GB）与 `qa_mini_5e_70s.pth` 保存、10e 保存均在数十秒内完成（并发 3 个 UVR 时曾 >2min，见 §7）。R-36（`--save-every-weights` flag 反转）修复后 5e/10e 保存点均正确产出。

### F. 混音导出（`tests/test_mixer.py`）— ✅ PASS 6/6（173.4s，含 25s UVR 并发争抢 159.6s；导出本身 0.1–0.5s/次）

| 用例 | 结果 | 证据 |
|---|---|---|
| F1 两轨 WAV（项目内 exports/） | ✅ | `exports/mix_20261227_192446.wav`：4,410,088B；`pcm_s16le` / 44100Hz / 2ch / 16-bit / 25.0s；`result={rel:'exports/…wav', path:'<project>/exports/…wav', duration:25.0}`；`path==project_dir/rel` 存在；`workspace/exports` 无泄漏；两轨混音 RMS 高于仅伴奏 |
| F2 muted 轨不参与 | ✅ | 人声 muted 与仅伴奏：RMS 均 0.11516、时长 25.0s；全轨 muted → 可读错误 `所有音轨均已静音，没有可导出的声音。请取消静音后再导出。`（不产生静音文件） |
| F3 gain / pan / master | ✅ | 0dB→−6dB RMS 0.11516→0.05771（比值 0.501，理论 0.501）；master −6dB 比值 0.501；pan −1：L=0.11457 R=0；pan +1：L=0 R=0.11643；center vs hard-left 能量差 −3.08dB（等功率） |
| F4 mp3 导出 | ✅ | `exports/mix_20261227_192450.mp3`：1,003,145B，codec=mp3，25.0s，可解码非静音 |
| F5 错误路径 | ✅ | 空 tracks / 坏 stem / 不存在项目 / 非法格式 `ogg` 均 job error 且中文可读（`没有可导出的音轨…`、`音轨不存在：s_nope（第 1 条）`、`项目不存在或已被删除：p_nope`、`不支持的导出格式：ogg（仅支持 wav 或 mp3）`） |
| F6 无副作用/重复导出 | ✅ | 连续导出不同时间戳文件（同秒用 `_1` 后缀，不覆盖）；相同输入字节一致；源 stem SHA 不变；项目 stems 不变 |

### G. 健壮性（`tests/test_robustness.py`）— ✅ PASS 12/12（137.1s，完整日志 `/tmp/music-cover-qa/logs/robustness.log`）

> 15s 真实片段；共享 15s 已分离项目用于只读/可恢复用例；路径穿越在独立牺牲 workspace 子进程中验证（避免 bug 毁证据）；deps 失败用关闭端口的代理在牺牲 workspace 验证。最终重跑单独执行（MPS 空闲、无并发训练）。

| 用例 | 结果 | 证据 |
|---|---|---|
| G1 删除项目与 active 处理 | ✅ | 删 active 项目：目录消失、项目列表移除、`active_project_id=null`；删非 active：active 不变；合法格式但不存在 `p_00000000` 幂等；非法 ID（`p_does_not_exist`/`../../x`/`../..`/`""`/`/tmp`）抛可读 `ValueError` 且不触碰任何目录 |
| G2 缺失音频/未知任务 | ✅ | 隐藏 stem 文件后 `audio()` 抛可读错误；`submit('definitely_not_a_task')` 抛可读错误；`job('j_nope')=None`；`jobs()` 摘要状态合法 |
| G3 并发提交 | ✅ | 两个 import 并发均 done、项目均存在且 JSON 合法；**同项目**运行中第二次 separate 被拒：`该项目有任务正在运行，请等待完成后再试`（首任务 8.88s 完成、状态一致）；**不同项目**并行：分别 9.67s / 14.93s 均完成、各自 2 stems 一致 |
| G4 audio 缓存刷新（R-06） | ✅ | 15s 项目 hq3 分离 → `audio()` b64 sha `0310e92aa652`；换 kim 重分离（同 rel `stems/vocals.wav`）→ 新 stem b64 sha `42c3a8581ae7`（不同）；同 stem 重复调用一致 |
| G5 坏输入训练必须 error（R-04） | ✅ | 把 vocals 写坏后 train：job error（`音频处理失败（ffmpeg）：…Invalid data…`），未生成保存点、无模型目录/无残留；不是“假 done” |
| G6 路径穿越（R-01） | ✅ | 牺牲 workspace 子进程（rc=0）：`delete_project` 对 `../sentinel_ws`、`../../sentinel_root`、绝对路径、`..`、`../..`、`""`、`../projects` 全部 `invalid project id`；`delete_model` 对 `..`/`../..`/绝对路径/root 全部 `非法模型名称`；sentinel 全部存活、workspace 未被删；合法 `p_deadbeef` 与 `legit_del` 正常删除（不过度拦截） |
| G7 中文/括号/空格文件名上传导入 | ✅ | `save_upload("颜人中 - 测试 (伴奏) [live] + x.mp3", dataURL)` → `uploads/u_xxx/颜人中 - 测试 (伴奏) [live] + x.mp3`（保留原名、字节一致、在 uploads 内）；import → 项目 `p_3659ffd7`，`name='颜人中 - 测试 (伴奏) [live] + x'` |
| G8 契约对账 | ✅ | 真实 `get_state()`（projects=9、models=1、stem kinds=instrumental/vocals）全字段对账通过（Project/Stem/Model/Checkpoint/Job 摘要键齐全、kind/state/source 合法）；脱敏样例写入 `docs/screenshots/state_sample.json` |
| G9 运行中项目删除被拒 | ✅ | separate 运行中 `delete_project` → `该项目有任务正在运行，请等待任务完成后再删除`；`delete_stem` 同；项目目录/JSON 完好；任务 6.85s 完成后仍可正常删除；空闲后可删 |
| G10 损坏原始音频分离 | ✅ | 原始 mp3 写坏后 separate → job error `音频转换为 WAV 失败：…Invalid data…`；无 `.tmp_sep`/残留；项目保持 imported、stems 为空 |
| G11 deps 下载失败必须 error | ✅ | 牺牲 workspace（空 UVR 模型目录 + 代理指向关闭端口）：`download_deps` job **error**，错误信息 `以下依赖下载失败，请检查网络或代理后重试：UVR · MDX HQ3 人声模型、…`，逐项日志 `失败: …`；无 `.part`/`archive` 残留 |
| G12 deps 完整时 noop | ✅ | 依赖齐全 workspace 调 `download_deps` → done、`downloaded=[]`、日志 `所有依赖均已就绪。`（不触网） |

### H. UI 冒烟（`tests/ui_smoke.py` + `tests/ui_probe.js`）— ✅ PASS（52/52 检查 + 19 步流程 + 12 截图）

> 真实 pywebview 窗口（与 `backend/main.py` 相同参数：1440×920、`web/dist/index.html`、`js_api=Api()`）；**最终 dist = 19:49 构建（`index-DaC_MkkG.js` + `style-nwJlkoIg.css`，含启动竞态/隐藏窗口 rAF 修复）**；真实数据：演示项目 `夏夜最后的烟火（演示）`（15s，分离 + test01 转换轨 + previews）+ 训练模型 `qa_mini`（2 保存点/试听）+ 流程项目 `夏夜最后的烟火_15s`。截图使用 **WKWebView 原生 `takeSnapshot`**（锁屏下亦可用；测试侧注入 `animation/transition:none` + `requestAnimationFrame=setTimeout` 兜底，不改业务代码）；最终完整 run 时屏幕已解锁（`screen_locked=false`，`screencapture -x` 成功，另存真实桌面窗口图）。锁屏期间另有一次 `--display-only` 运行同样 33/33 通过。

| 检查 | 结果 | 证据 |
|---|---|---|
| H1 应用启动/六页签/桥接真实性 | ✅ | `main.py --test-js` 入口冒烟：rc=0（9.1s）、`ok=true`、`nav=['素材库 2','分离台 02','RVC 音色 03','人声训练 2','混音台 05','设置']`、`hasBridge=true`、`isMock=false`、`splash=false`、`missingTabs=[]`；完整 run 52/52 检查通过；**0 条 JS runtime/console error** |
| H2 `window.pywebview.api` 真实调用与契约一致 | ✅ | JS `get_state()` 经 pywebview 解析成功；`state.workspace == UI workspace`；JS 返回的 `projects/models/tasks/deps/engines` 与 Python `Api().get_state()` 完全一致（`state_compare`：projects=[flow,demo]、models=[qa_mini,test01]、tasks 7 项、engines 全 true、deps=[]）；`__MUSICCOVER_MOCK__` 不存在 |
| H3 六页签切换 + 真实数据渲染 | ✅ | 依次点击并校验真实内容：素材库（项目卡/开始分离/当前项目/合法提示）、分离台（伴奏/人声/重新分离）、RVC 音色（qa_mini 2 保存点/第 10 轮·step 140/已转换 → test01/转换为所选音色）、人声训练（qa_mini 自训练/2 保存点/当前第 10 轮·step 140/试听）、混音台（3 轨：伴奏/人声已静音/转换轨 test01；导出混音按钮）、设置（UVR/RVC/多人声 就绪、工作目录）；每页留图 |
| H4 UI 驱动主流程（19 步全部 PASS） | ✅ | 素材库点流程项目「开始分离」→ 分离台 → 点「开始分离」→ **真实 separate job** 完成 → 页面刷新出伴奏/人声 → RVC 页选 `test01` + 保存点 + 全选源 → 点「转换为所选音色」→ **真实 convert job** 完成 → 出现转换轨 → 混音台等待音轨加载（导出按钮可用）→ 点「导出混音（WAV）」→ **真实 export_mix job** 完成 → 页面显示「导出完成」→ 导出文件 `exports/mix_20261227_200935.wav`（2,646,044B，15.0s，位于 `projects/p_8c6966ba/exports/`）；流程项目最终 stems=`instrumental/vocals/converted`、state=separated；**0 JS 错误** |
| H5 1280×800 | ✅ | resize 后 `innerWidth=1280`、6 导航项可见、`scrollWidth==1280` 无横向溢出；`10-flow-mixer-1280x800.png`（混音台 1280×800，流程项目 3 轨 + 导出完成）、`11-settings-1280x800.png` |
| H6 单实例锁（R-28） | ✅ | 持有 `.app.lock` 时启动第二个 `main.py`：rc=4、stdout `MusicCover Studio 已经在运行，请切换到已打开的窗口。`（用假 `osascript` 避免阻塞弹窗）；端口回退亦验证：42001 被占时 main.py 自动使用随机端口（如 60610）并正常启动 |
| H7 截图（12 张，均已降采样至 1600px 宽，`docs/screenshots/`） | ✅ | `00-app-window-desktop.png`（解锁后真实桌面 + MusicCover Studio 窗口，非黑屏）、`01-library.png`、`02-separate.png`、`03-rvc.png`、`04-train.png`、`05-mixer.png`、`06-settings.png`、`07-flow-separated.png`、`08-flow-converted.png`、`09-flow-exported.png`、`10-flow-mixer-1280x800.png`、`11-settings-1280x800.png`；`ui_smoke_report.json` 记录全部检查/流程/状态对比/截图清单；`qa_timings.json`、`state_sample.json` |

### I. 安装/启动脚本（`tests/test_scripts.py`）— ✅ PASS 6/6（1.1s，静态 + 安全 dry-run）

| 用例 | 结果 | 证据 |
|---|---|---|
| I1 必需文件/可执行位 | ✅ | 11 个文件齐全（setup_macos.sh 22,853B、setup_windows.ps1 28,331B、start_macos.command 3,309B、start_windows.bat 2,954B、requirements*.txt、INSTALL.md 38,769B、QUICKSTART.md 29,733B、README.md 24,797B、.gitignore、LICENSE）；mac 脚本可执行 |
| I2 语法检查 | ✅ | `bash -n`：setup_macos.sh / dev_run_macos.sh / start_macos.command；`py_compile`：configure_settings.py / download_models.py |
| I3 无本机路径硬编码 | ✅ | scripts/、backend/*.py、web/src、web/dist、requirements*.txt 无 `/Users/music/tool`、`/Users/naiteiy` 等；docs 仅作开发机示例（INSTALL 1、REVIEW 7、ACCEPTANCE 13 处，风险中说明） |
| I4 Windows 脚本静态 | ✅（仅静态） | `setup_windows.ps1`：param() 块、requirements/Applio/ffmpeg/venv/audio-separator、UTF-8 BOM；`start_windows.bat`：`%~dp0` 定位仓库、`backend\main.py`、pywebview 检测、CRLF；**本机无 pwsh/Windows，未实机执行** |
| I5 仓库卫生 | ✅ | `.gitignore` 覆盖 workspace/engines/pth/onnx/index/node_modules/__pycache__ 且未忽略 `web/dist`；仓库（除 gitignore 目录）无 >8MB 文件；requirements 含 pywebview/ncmdump/sherpa-onnx/numpy/soundfile/requests 与 audio-separator |
| I6 安全 dry-run | ✅ | `setup_macos.sh --help`（36 行，含 `--skip-engines`/`--with-models`）、`configure_settings.py --help`、`download_models.py --help` 正常；`start_macos.command` 含 `MUSIC_COVER_PYTHON`/`engines/app-venv`/`web/dist`/`backend/main.py` 回退链 |

## 4. 性能记录（M4 / 16GB / macOS）

> 说明：本轮多 agent 并发严重（3–4 个 UVR、双 MPS 训练、swap 12–16GB）。**带“并发”标注的数字仅供参考**；`顺序基线` 为低负载单跑/独立实测。UI 与训练等“空闲单跑”数字是推荐引用值。

| 项目 | 素材/配置 | 耗时 | 备注 |
|---|---|---|---|
| UVR hq3 分离（25s） | 顺序单跑 | **29.7s** | pipeline 自测 S18 / devmgr 引用 |
| 分离 25s（hq3 + 去混响 + 降噪） | 顺序单跑 | **45.8s**（UVR 29.7 + 去混响 9 + 降噪 7） | pipeline S18；QA 并发观测 159.6s（mixer 用例，4 UVR 并发） |
| 分离 75s（hq3 + 去混响 + 降噪） | 并发 4 UVR（首轮） | 511.3s（UVR 阶段 ~482s 被严重饿死；去混响 ~11s、降噪 ~15s） | 仅作“极端并发”记录 |
| 分离 75s（hq3 + 去混响 + 降噪） | **低负载单跑（最终重跑）** | **36.09s**（UVR 18.3 + 去混响 9.7 + 降噪 6.9） | QA 最终顺序基线（§4.1）；首轮 4 UVR 并发下为 511.3s |
| 分离 75s（kim，无去混响/降噪） | 首轮中等负载 / 最终低负载 | 54.1s / **18.65s**（UVR） | test_02；最终基线 18.65s |
| 分离 15s（hq3） | 并发 4 UVR / 低负载 | 97.4s / 8.88–14.93s；25s→10.15s | convert 用例 / robustness / separate C6 |
| 分离 40s ×2 + diarization（两歌手） | 最终低负载 | control 12.21s + multi 16.11s（含 diarization ≈3.9s） | 2 speakers、无 chorus（无重叠）；coverage 89.33%、energy 1.000 |
| 分离 25s（hq3） | 并发 4 UVR / 低负载 | 159.6s / 10.15s | mixer setUp（并发）/ separate C6（低负载） |
| RVC convert 15s（test01，MPS） | 首次 / 热身后 | 25.03s / 16.93s | 含模型加载；冷启动占大头 |
| RVC convert 15s（qa_mini 10e，MPS） | 热身后 | 6.09s | E4；rvc 自测 12s 转换 7.9s |
| preview_checkpoints（2 保存点 × 12s） | 首次 / 再次 | 48.96s（≈24.5s/点）/ 0.3s | 再次为幂等复用；rvc 自测 2 点 16.2s |
| 训练（75s 人声，10 epochs，bs2，save5） | **空闲单跑** | **202.23s**（20.2s/epoch 整体；训练阶段 17.9s/epoch） | 准备 1.0 / 预处理 2.0 / 提取 9.1 / 训练 178.1 / 索引 1.0 / 试听 11.1s；rvc 自测 bs4 75s = 243s |
| 训练产物 | 模型目录 / 数据集 | 119MB / 6.3MB；2×pth 55.17MB、index 12.7MB、reference 1.06MB、2×preview 192,722B | 训练期间临时 D/G 各 1.3GB（结束清理）；rvc 自测 index 12.7MB |
| export_mix WAV 25s（2 轨） | — | 0.1–0.5s/次；4,410,088B | 16-bit/44.1k/2ch |
| export_mix MP3 25s | — | 0.2–0.5s；1,003,145B | — |
| UI 冒烟 display-only（六页签+截图+entry+lock） | 真实窗口 | ~60s（entry 9.1s、lock <1s） | 33/33 检查（锁屏期） |
| UI 端到端驱动（final，解锁） | 真实窗口 + 15s 流程 | ~1.5–2min（含 15s UVR 分离 + test01 15s 转换 + 导出 0.1s + entry 9.1s + lock） | 52/52 检查；导出 2,646,044B/15.0s |
| 全曲 279.6s 分离（3′40″ 歌曲，hq3+去混响+降噪） | PM 独立 workspace，轻中度负载 | **170.6s**（降噪 38.6s；UVR/去混响含在总时长内） | PM 实测（`/tmp/pm-evidence/seed1.log`）；产出 instrumental+vocals 各 279.6s、无残留 |
| 多人声 100s 合成双人（2 段重叠，关去混响/降噪） | PM 独立 workspace，4 UVR 并发 | 193.3s（UVR 166.3s，diarization ~5–9s） | 2 speakers + chorus；solo 45.66/17.82s、重叠 9.47s（`/tmp/pm-evidence/stage3c.log`） |

### 4.1 最终基线补充

- **分离（低负载单跑，最终重跑）**：75s hq3+去混响+降噪 **36.09s**（UVR 18.3s + 去混响 9.7s + 降噪 6.9s）；75s kim 18.65s；25s hq3 10.15s；15s hq3 8.88–14.93s；40s 两歌手 control 12.21s + multi 16.11s（diarization≈3.9s）。
- **全曲 279.6s**：PM 独立 workspace 轻中度负载 **170.6s**（hq3+去混响+降噪；降噪 38.6s），产出 instrumental+vocals 各 279.6s、无残留（`/tmp/pm-evidence/seed1.log`）；与 QA 75s 36.09s 的线性外推（≈134s 理想空闲）量级一致（PM 测试时另有 1–2 个 UVR）。
- **转换/预览（MPS）**：15s 首次 25.03s（冷启动）/ 热身后 16.93s；qa_mini 12–15s 6.09s；2 保存点预览首次 48.96s（rvc 自测 16.2s）/ 幂等 0.3s。
- **训练（空闲单跑）**：202.23s（≈20.2s/epoch 整体、训练阶段 17.9s/epoch）；rvc 自测 bs4/75s = 243s。并发双训练（R-35）会卡死，不具参考性。
- **导出**：WAV 25s 0.1–0.5s（4.41MB）；MP3 25s 0.2–0.5s（1.0MB）；UI 流程导出 15s 2,646,044B/0.1s。
- **UI 冒烟**：display-only（六页签+截图+entry+lock）~60s；full（六页签+19 步驱动流程+entry+lock）~1.5–2min（低负载）。
- 说明：首轮并发观测值（75s 511.3s、25s 159.6s、15s 97.4s、kim 54.1s 等）由多 agent 同时运行 UVR/训练/swap 造成，仅作极端负载记录；本报告推荐引用**最终低负载基线**与 PM 全曲数据。

## 5. 缺陷 / 问题清单（按严重级别）

> QA 不修改业务代码；以下为测试期间发现并跟踪的问题（含 QA 在测试代码层面的修正，透明记录）。

| 编号 | 级别 | 问题 | 发现/修复/复测 | 状态 |
|---|---|---|---|---|
| Q-01 | P2 | `engines.diarization.ok` 仅检查 `import sherpa_onnx`，模型缺失时仍 true，与 deps（列出 2 项模型）语义不一致 | QA 发现并报 lead/rvc/devmgr；lead 改为 `diarization.is_available()` + `unavailable_reason()` | ✅ 已修复并复测：有模型 ok=true/deps=[]；空 workspace ok=false + 中文原因 + deps 2 项 |
| Q-02 | P0（训练功能，测试期间） | Applio `--save-every-weights` 是 `default=True` 的 Click flag，显式传参反而变 False → 只有最终 pth、无每 save 点保存点 | rvc 定位并修（training.py 不再传该 flag）；QA 重跑验证 | ✅ 已修复并复测：`qa_mini_5e_70s.pth` + `qa_mini_10e_140s.pth` 均生成（55.17MB），2 个 preview |
| Q-03 | P1（启动） | pywebview 注入前 `window.pywebview.api` 为空对象时前端误判就绪，脚本驱动停在“无法读取工作区状态/重试读取” | PM 发现；frontend 修 `isBridgeReady` 并重建 dist（19:31），随后再修隐藏窗口 rAF 并重建最终 dist（19:49，`index-DaC_MkkG.js`） | ✅ 已修复并复测：entry smoke ok（9.1s）、最终 full UI 52/52 检查通过（19 步流程 + 0 JS error）、`get_state` 经桥接解析并与 Python 状态一致 |
| Q-04 | P1（安全） | `delete_project`/`delete_model` 路径穿越与运行中删除 | lead/devmgr/rvc 修（ID 校验/containment/运行中拒绝/模型名校验）；QA 牺牲 workspace 验证 | ✅ 已修复并复测：穿越全部被拒且 victim 存活；运行中删除被拒、空闲可删 |
| Q-05 | P1（安全/数据） | `save_upload` 原名被加时间戳/路径处理；`audio()` 缓存重分离后陈旧 | lead/devmgr/pipeline 修（uploads/u_<id>/原名、缓存按 mtime/size/inode）；QA 验证 | ✅ 已修复并复测 |
| Q-06 | P1（下载） | 依赖下载失败时任务不应成功 | lead 修（失败抛中文错误）；QA 代理失败场景验证 | ✅ 已修复并复测：job error + 中文原因 + 无 .part 残留 |
| Q-07 | P2（环境） | 仓库根出现空目录 `$TMP`（非 git 跟踪，来源为某次临时命令变量未展开，scripts 无字面量） | QA 发现；devmgr 清理 | ✅ 已清理；scripts 检查通过 |
| Q-08 | 环境/风险（R-35） | 两个独立进程同时在 MPS 训练/推理会互相卡死（Metal `IOGPUCommandQueueSubmitBuffers` 等待；实测两次：QA training × rvc selftest、QA training × PM infer，均在 epoch 5 附近挂起 8–10min 无进展） | devmgr/QA/lead/rvc 定位为环境级并发问题；应用内已加单实例锁 + HEAVY 信号量（同进程/同 workspace 不并发） | ⚠️ 环境风险，已写入 §7；多实例/跨 workspace 并发使用 MPS 仍可能触发，训练/转换需串行 |
| Q-09 | 风险（R-37） | 训练被外部终止/写入中断时可能留下截断 `.pth`；已存在保存点时会保留 `incomplete` 模型 | devmgr 提 rvc；rvc 增加 `is_valid_checkpoint_file`（zip/大小校验）与外部终止摘要；QA 并发压测中曾观察到 5e pth 正在写入（53KB→14MB→30MB→55MB），未在最终空闲单跑复现 | ⚠️ rvc 已修（19:59 后代码）；QA 最终训练在空闲单跑通过；建议保留 §7 风险说明 |
| Q-10 | P2（观察） | 空 workspace 首次 `get_state()` 不自动写 `settings.json`（首次 save_settings 才写）；自动探测已生效 | QA 记录；无功能影响 | ℹ️ 记录，不阻塞 |
| Q-11 | P2（UI/环境） | 屏幕锁定期间 `screencapture` 为黑屏、WebKit 暂停 rAF 导致 Vue 过渡页不挂载 | PM 发现；QA 在 ui_smoke 用 WKWebView 原生快照 + 注入禁动画/rAF=setTimeout 绕过（不改仓库代码）；解锁后补拍真实窗口图 | ✅ 已规避；截图齐全；人工在锁屏环境跑 UI 不受影响（真实用户解锁使用） |
| Q-12 | — | QA 测试代码自身缺陷（非产品）：`_check_cleanup` 未豁免 `workspace/cache/audio`（导致旧进程 test_02/03 误报）；并发用例误用 dict 键；缺 `import re`；`cls.project` 类方法误用；`clips` 键名笔误；ui_smoke `ws` 作用域/入口结果解析 | QA 逐项修正并重跑 | ✅ 已修正；最终结果以修复后重跑为准（§3 即最终结果） |

**未发现遗留 P0/P1 产品缺陷**；上述 P0/P1 均在测试期间发现并由 owner 修复，QA 已复测通过。

## 6. 未验证 / 风险与限制

1. **Windows 全流程**：`setup_windows.ps1`、`start_windows.bat` 仅静态审查（语法/关键步骤/编码/路径），本机无 pwsh/Windows 未实机运行；CUDA/CPU 选择、`.exe` 路径、PowerShell 执行策略、Windows 下长路径/中文路径均未验证。`start_windows.bat` 为 CRLF（84 行）。
2. **全新机器从零安装**：QA 使用预装引擎（bridge python、Applio、模型）与 `--help`/语法级脚本检查；未在空机器上完整跑 `setup_macos.sh`（安装体积大、耗时且会改动共享环境；infra 已在仓库内实际装出 `engines/app-venv` 并冒烟）。网络镜像/下载大模型（UVR ~1.5GB、Applio 数百 MB）的成功率与耗时未全量验证（失败路径已验证 error；noop 已验证）。
3. **MPS 并发（R-35，重要）**：**不同 workspace/多实例同时训练/推理会卡死**（Metal `IOGPUCommandQueueSubmitBuffers` 等待；实测两次：① QA training × rvc selftest 在 epoch 5 互相挂起 8–10min；② QA training × PM 推理/UI，由 lead 清理后单独重跑即正常）。应用内已加**单实例锁 + HEAVY 信号量**（同 workspace/同进程不并发），但用户若同时开两个不同 workspace 实例并都做训练/转换仍可能触发。**建议 README/INSTALL 明确“重任务串行、勿多实例同时训练/推理”**。QA 独立验证：空闲单跑下 10 epochs 训练 202s、保存点写入正常。
4. **训练中断与截断 pth（R-37）**：训练被系统/外部终止且已有保存点时，会保留已产出的保存点并标记 `incomplete=true`（非半成品回滚）；若进程恰好在写 `.pth` 时被杀，可能留下未完成的 pth。rvc 已加 `is_valid_checkpoint_file` 校验（scan/get_model/list_models 跳过坏文件，training 日志列出被忽略文件；rvc 单测用截断 6MB/4KB pth 验证）；QA 未做“写入瞬间 kill”故障注入复测，但并发压测中观察过 pth 写入过程（53KB→14MB→30MB→55MB）且最终空闲单跑完整产出 55.17MB。QA 并发压测中曾观察到 5e pth 正在写入（53KB→14MB→30MB→55MB）的过程，最终空闲单跑完整产出（55.17MB）。
5. **多人声/合唱质量**：QA 真实两歌手交替 40s（无重叠）：2 speakers、无 chorus、对齐 40.0s、coverage 89.33%、energy_ratio 1.000（不重复计权）；降级路径（无模型）也验证。**chorus/重叠分支**：devmgr 构造 20s 真实重叠（A 0–6s、A+B 6–14s、B 14–20s）验证 2 speakers + chorus.wav 0.64s（三轨对齐、sum 与原音逐采样相等），但 8s 实际重叠仅标出 0.64s；PM 100s 合成双人 chorus 9.47s（预期约 30s）；rvc 自测约 10s/30s → **重叠召回有限，chorus 为辅助/实验性**（与 PRODUCT §7.1 一致）。真实演唱声纹与讲话不同，合唱/和声、说唱/耳语/童声、多人同时演唱等场景未覆盖；主观质量（换声自然度、去混响/降噪听感）未打分，仅验证非静音/时长/对齐/能量。
6. **全曲（4′40″）分离**：QA 以 75s 片段做默认分离/重分离/多人声真实基线（§4.1）；全曲 279.6s 由 PM 独立实测 170.6s（轻中度负载，`/tmp/pm-evidence/seed1.log`，产出 279.6s 双轨、无残留）。QA 未在空闲单跑复测全曲；长歌曲内存/磁盘峰值未单独测。
7. **大模型/长训练**：仅 10 epochs/75s 小模型（训练阶段临时 D/G 各 1.3GB，结束清理，模型 119MB + 数据集 6.3MB）；未验证 60–300 epochs、多源 30 分钟素材、训练中断恢复、磁盘满（代码有 600MB 预检，未实测）。
8. **版权/合规**：UI 素材库底部与训练页有“请仅导入你合法拥有的音频/训练音色需授权”提示，README/PRODUCT 有说明；软件不校验素材授权，`.ncm` 解密仅面向用户合法获得文件；分发/商用合规由使用者负责。QA 仅使用本机已有个人素材做功能验证。
9. **其他**：macOS 锁屏/隐藏窗口下 UI 动画与 `screencapture` 的限制（非产品缺陷，真实使用需解锁；QA 用 WKWebView 快照规避）；Windows 上 `audio-separator.exe`/`python.exe` 命名与 RVC `.venv\Scripts` 路径只做代码/脚本审查；非 1280×800 分辨率未逐一验证；Web Audio 实时混音听感由 PM 实测交互与导出，QA 验证导出结果与数值；`convert` 省略 `checkpoint_id` 默认 active 的运行时分支未单独用例覆盖（代码核对）；`download_deps` 成功下载大模型（非失败路径）未在 QA 隔离环境全量执行（避免重复下载 1.5GB；noop 与失败路径已验证）；`save_upload` 的坏 base64/空文件中文错误由 devmgr 独立验证，QA 仅验证正常上传。
10. **测试环境**：本轮多 agent 并发 + 锁屏/解锁切换造成耗时波动；跨模块复用了真实产物（separate 75s 项目供 training、convert 15s 项目供 training/UI、training 的 `qa_mini` 供 UI 训练页）以控制总时长，均为真实引擎产物而非 mock。

## 7. 截图与证据索引

**截图（`docs/screenshots/`，PNG 统一降采样至 1600px 宽，总约 13MB）**：
- `00-app-window-desktop.png`：解锁后 `screencapture -x` 真实桌面 + MusicCover Studio 窗口（非黑屏；含项目卡/引擎状态）
- `01-library.png`、`02-separate.png`、`03-rvc.png`、`04-train.png`、`05-mixer.png`、`06-settings.png`：六页签（真实数据：演示项目 + test01 转换轨/预览 + `qa_mini` 2 保存点；1440×920；WKWebView 快照）
- `07-flow-separated.png`、`08-flow-converted.png`、`09-flow-exported.png`：UI 驱动流程（开始分离→转换→导出完成；09 含 3 轨波形、`导出完成` 与 toast、导出路径）
- `10-flow-mixer-1280x800.png`、`11-settings-1280x800.png`：1280×800 响应式
- 数据文件：`ui_smoke_report.json`（52 检查、19 步流程、state 对比、各页签 DOM/按钮/选择器、截图清单、entry/lock 结果）、`state_sample.json`（脱敏真实 State 样例，契约对账）、`qa_timings.json`（各模块耗时汇总）
- 说明：已删除重复/废弃图（`00-app-loaded.png` 与 `01-library.png` 同图、lead 备用 `04-training.png`、锁屏期黑屏 `00-app-window-screencapture.png` → 替换为解锁后真实桌面图 `00-app-window-desktop.png`）。

**日志 / 证据**（`/tmp/music-cover-qa/`，保留至会话结束；关键摘录已写入本报告）：
- `logs/{state,import,separate,convert,training,mixer,robustness,scripts}.log`、`run_*.log`、`logs/summary_default.json`；**separate 最终重跑**：`logs/separate.log`（Ran 5 tests OK，99.0s）+ `separate/evidence/{multi_singer_project.json,sep_run1/,sep_run1_meta.json,separate_*_job.json,timings.json}`；**robustness 最终重跑**：`logs/robustness.log`（Ran 12 tests OK，136.9s）+ `robustness/evidence/{traversal_probe.json,deps_fail_probe.json,audio_cache.json,state_full_sample.json}`；UI：`run_ui_full.log`、`run_ui_display.log`、`docs/screenshots/ui_smoke_report.json`
- 各模块 `evidence/`：`state_empty*.json`、`deps.json`、`import_ncm_project.json`、`separate_default_job.json`、`sep_run1/`、`multi_singer_project.json`、`model_test01.json`、`preview_job.json`、`converted_stem.json`、`trained_model.json`、`train_trace.json`、`train_previews.json`、`concurrent_separate_same_project.json`、`traversal_probe.json`、`deps_fail_probe.json`、`audio_cache.json`、`timings.json`
- 交叉验证来源：PM `/tmp/pm-evidence/seed1.log`（全曲 170.6s）、`/tmp/pm-evidence/stage3c.log`（100s 多人声 2 speakers+chorus）；rvc `/tmp/rvc_selftest_full.log`、`/tmp/music-cover-rvc-selftest/evidence/{timings,results}.json`（8/8 OK，320.9s）；devmgr `docs/REVIEW.md`
- 测试代码：`tests/PLAN.md`、`tests/_helpers.py`、`tests/run_all.py`、`tests/full_song_bench.py`、`tests/test_{state,import,separate,convert,training,mixer,robustness,scripts}.py`、`tests/ui_smoke.py`、`tests/ui_probe.js`；`tests/test_pipeline.py`、`tests/test_rvc.py` 归开发。

**沟通记录**：QA 与 lead/rvc/pipeline/frontend/infra/devmgr/pm 的缺陷与协调消息见会话记录；关键问题（Q-01、Q-02、Q-08、Q-09）均已同步 lead + owner + devmgr。

## 8. 结论

在 macOS M4/16GB 实机环境下，MusicCover Studio 的 **A–I 全部测试项通过**：状态/契约、NCM/mp3 导入、真实歌曲分离（UVR + 去混响 + 降噪 + 多人声/降级 + 清理/替换）、RVC 模型扫描/预览/转换/替换/active、训练（10 epochs 产出 2 保存点 + 试听 + index + 可转换 + 同名保护 + 错误路径）、混音导出（WAV/MP3、增益/声像/静音/主增益、项目内 exports）、健壮性（删除保护、路径穿越、并发互斥、缓存刷新、坏输入 error、deps 失败 error）、脚本静态审查，以及**真实 pywebview UI 冒烟与端到端点击流程（50+ 检查、0 JS 错误、12 张截图）**。测试期间发现的 P0/P1 问题均已在对应模块修复并复测通过；**无遗留 P0/P1**。遗留风险集中在 Windows 未实机验证、全新机器安装、MPS 跨进程并发、多人合唱召回与主观质量、长训练/大素材等（见 §6），建议在 README/INSTALL 中明确提示“训练/转换等重任务串行、避免多实例同时使用 MPS”。
