# 去电音（de_electric）实现说明（v0.2.1 / task-18）

> 需求与调研见 `docs/DE_ELECTRIC.md`；契约见 `docs/CONTRACT_V2.md` §6.7。本文只记录**实现**：文件、接口、行为、归属、测试与限制。

## 1. 文件与归属

| 文件 | 作用 |
|---|---|
| `backend/de_electric.py` | 适配自 `yurij-maruda/RVC_natural`（MIT）的 sibilant-transplant 算法（`auto_segments` / `output_bandwidth` / `transplant` / `apply_sibilant_transplant`，算法与常数保持上游原样），**同时**充当独立 helper（`--apply`）与 bridge 侧协调器（`apply_de_electric`）。模块顶层仅导入标准库；`librosa/scipy/soundfile/numpy` 全部延迟导入，helper 用 **Applio（RVC）venv 的 Python** 运行（`config.resolved_settings()["rvc_python"]` 或 `MUSIC_COVER_DE_ELECTRIC_PYTHON`）。 |
| `third_party/RVC_natural-LICENSE` | 上游 MIT 许可全文（Copyright (c) 2023 liujing04；2023 源文雨；2023 Ftps；2026 Yurij Maruda (RVC_natural fork)）。 |
| `third_party/RVC_natural-sibilant_transplant.py` | 上游未修改源码（`infer/lib/sibilant_transplant.py`，8233 B），供审计/对照。原项目：<https://github.com/yurij-maruda/RVC_natural>。 |
| `backend/rvc.py` | `convert` / `convert_file` 接入：可选 `de_electric`、`_postprocess_de_electric`（永不抛错）、结果字段、日志；同时完成 converted label = 音色名（见 §4）。 |
| `tests/test_rvc.py` | `make_sibilant_source` fixture + `test_12_de_electric_and_voice_naming`；旧 label 断言更新为音色名。 |
| `docs/DE_ELECTRIC_IMPL.md` | 本文件。 |

算法本身（S/SH 段检测阈值、1.5 kHz 交叉、6 dB 色彩 EQ、输出带宽自适应、响度跟随）与上游一致；我们只做了工程适配：

1. 上游 `transplant`/`apply_sibilant_transplant` 在 RVC 推理进程内调用；这里抽出为**独立 helper**，由 bridge 用子进程调用（Applio venv），避免 bridge 依赖 librosa/scipy 且不把后处理耦合进 MPS 推理进程。
2. helper 支持 44.1 kHz 目标：仅对 `z48-y48` 的变化量重采样回目标采样率再叠加（线性），段外样本不经过 48 kHz 往返；写回 PCM_16 时保持原采样率/声道数/时长/样本数（多声道目标把同一 mono delta 加到各声道）。
3. 写回采用同目录临时文件 + `os.replace` 原子替换；`segments == 0` 时**不重写**目标（与 `de_electric=false` 输出位等）；任何异常目标保持原样。
4. helper 在 stdout 打印**一行 JSON**（`{"ok", "segments", "changed", "segments_s", "bandwidth_hz", "sample_rate", "channels", "duration"}`）；诊断信息走 stderr；失败也输出 `{"ok": false, "error": ...}` 并以非 0 退出。

## 2. 接口

### 2.1 `convert` / `convert_file` 参数

- `de_electric?: bool`（默认 `false`；`_as_bool_flag` 也接受 `"true"/"1"/"yes"/"on"` 与 `"false"/"0"/"no"/"off"/""`）。
- `convert`：每个源 stem 用**该 stem 自己的源音频**作参考（`store.stem_path`）；`convert_file`：用 `params.path`（原始上传文件）作参考。
- 处理对象：RVC 输出经 ffmpeg 重采样后的 **44.1 kHz 最终 WAV**（发布到 `stems/` 或 `tools/convert/` 之前，在临时文件上完成，随后仍原子发布）。
- `TASKS` 与 `HEAVY_TASKS` 不变（`convert`/`convert_file` 本就属于 HEAVY，后处理随任务串行执行，不额外占并发槽）。

### 2.2 结果字段

| 场景 | `convert` 结果 | `convert_file` 结果 |
|---|---|---|
| 未请求 / `false` | `de_electric: false`（无 segments/error；不调用后处理） | 同左 |
| `true` 且全部成功 | `de_electric: true`、`de_electric_segments: <各 stem 之和>` | `de_electric: true`、`de_electric_segments: n`（n 可为 0：成功执行但未检出长 S/SH，输出不变） |
| `true` 且失败 | `de_electric: false`、`de_electric_segments: <已成功 stem 之和>`、`de_electric_error: "<源label>: 去电音失败：…；…"`（失败 stem 保留**原转换**，成功 stem 保持修复；任务仍 done） | `de_electric: false`、`de_electric_segments: 0`、`de_electric_error: "去电音失败：…"`（保留原转换，任务仍 done） |

日志（`job.log`）：
- 请求时：`去电音：已开启 S/SH 电音修复（实验性后处理，失败时保留原转换结果）`；
- 成功：`去电音：… 已应用 S/SH 修复（检测到并修复 n 个长擦音片段…）` 或 `去电音：… 已执行 S/SH 修复，但未检测到长 S/SH 片段（输出保持不变…）`；
- 失败：`警告：去电音失败，已保留原转换结果（…）：<原因>`。

### 2.3 可注入/可测试的接缝

- `backend.de_electric.apply_de_electric(source_path, target_wav, *, python=None, job=None, timeout=180.0) -> dict`（`rvc` 调用同一函数；monkeypatch `backend.de_electric.apply_de_electric` 或 `backend.rvc.de_electric.apply_de_electric` 即可模拟失败/返回 `{"ok": False, ...}`）。
- `backend.rvc._postprocess_de_electric(job, source_path, target_wav, *, label_for_log="")`：永不抛错的外层；可单独 patch。
- `MUSIC_COVER_DE_ELECTRIC_PYTHON`：显式指定 helper 解释器；**显式覆盖即使路径不存在也不会静默回退**（→ 可读失败「未找到 Applio（RVC）Python 环境」/退出码错误），便于注入故障。
- helper 直接调用：
  `"<rvc_python>" -u backend/de_electric.py --apply --input <源> --output <44.1k.wav>`（stdout 一行 JSON）。
- 超时：默认 180 s（`DEFAULT_TIMEOUT_S`）；超时 → 失败回退、目标不变。

## 3. 失败策略与边界

- 任何后处理异常（解释器缺失/退出码非 0/JSON 解析失败/超时/源缺失/目标缺失/目标非音频/写回校验时长或采样率异常）→ 返回 `ok=False`；`rvc` 保留原转换、写 warning、结果 `de_electric=false` + `de_electric_error`，**任务不失败**。
- `segments == 0`：helper 不写文件，目标字节级不变；结果 `de_electric=true, de_electric_segments=0`（表示已执行、未发现需要修复的长擦音）。
- 时长/采样率/声道：helper 写回后重新读取校验（`check_sr == sr` 且样本数误差 ≤1），否则报错并保留原文件。
- 非 44.1k 目标（如单测直接调 helper 的 40k WAV）：保持目标采样率；RVC 管线内固定 44.1k。
- 输出路径/参数校验仍由 `convert`/`convert_file` 既有逻辑完成；`de_electric` 不引入新的用户路径参数。

## 4. converted 轨命名（v0.2.1，同批改动）

- `convert`：`store.add_stem(kind="converted", label=<音色名>)` —— 即 `model["name"]`（`model_label`；如 `test01`、`Naiteiy_tain_mic`、导入模型 `qa_imported`），不再写 `"<源人声> → <模型>"`；`source_stem_id` / `model_id` / `model_label` / `checkpoint_id` 均保留。日志仍用 `源 → 模型` 便于排查。
- `convert_file`：结果 `label = 音色名`（与 `model_label` 相同），其余字段不变（`path/rel/duration/model_id/checkpoint_id/model_label`）。
- 旧数据：历史 converted stem 的 `label` 仍含箭头，前端用 `model_label` 回退显示（后端 `_stem_source_label` 也仍能解析旧 label）。

## 5. 测试与实测证据（2026-12-27）

- `tests/test_rvc.py::test_12_de_electric_and_voice_naming` **PASS（54.2 s）**（`/tmp/rvc_v021_t12b.log`，evidence `/tmp/music-cover-rvc-t12/evidence/`）：
  - fixture：12 s 人声（`ref_12`，55–67 s 窗口）叠加 2 段 3.8 kHz+ 噪声（2.0–2.45 s、7.2–7.65 s，固定随机种子 42）；`auto_segments` 稳定检出 **2 段**（6.79–6.88 s、7.49–7.65 s）。
  - `convert_file` 默认：后处理调用 0 次、`de_electric=false`、无 segments/error、`label="test01"`、44.1k/mono/16bit、时长 12.0 s、非静音。
  - `convert_file` `de_electric=true`：调用 1 次、`de_electric=true`、`segments=2`、时长与样本数完全一致、maxdiff≈0.546 / rmsdiff≈0.0446、日志含去电音/S/SH。
  - 失败回退（monkeypatch 抛 `RuntimeError("模拟去电音异常")`）：任务 done、`de_electric=false`、`de_electric_segments=0`、`de_electric_error` 含原因、输出有效且时长一致、日志含 warning/`已保留原转换结果`。
  - 项目 `convert`：`true` → `de_electric=true, segments=2`、stem `label="test01"`（无 `→`）、`source_stem_id`/`model_label`/`model_id`/`checkpoint_id` 保留、时长一致、与默认输出 maxdiff≈0.498 / rmsdiff≈0.0466；默认 → 不调用后处理、`de_electric=false`、同 label；失败 → `de_electric=false`、error 列出失败 stem（`人声（S/SH 测试）: 去电音失败：…`）、stem 保留有效；同源+同模型仍只保留 1 条 converted。
  - helper 边界：缺源/缺目标/非音频目标（字节不变）/静音源（0 段、目标位等）/`MUSIC_COVER_DE_ELECTRIC_PYTHON=/bin/false`（失败且目标不变）。
- 独立 E2E（devmgr，Electron + 真实 RPC）：`MUSIC_COVER_DE_ELECTRIC_PYTHON=/bin/false` → 任务 done、原转换保留、`de_electric=false`、`de_electric_error="去电音失败：未找到 Applio（RVC）Python 环境，无法运行 S/SH 修复"`、日志 warning；真实项目 convert `de_electric=true` → `segments=1`、label=`test01`。
- 真实人声素材上 `segments` 取决于素材是否含 ≥80 ms、质心 ≥6 kHz 的擦音，可能为 0（输出不变）——这是算法预期，不是失败。
- `test_rvc` 其余用例的 label 断言同步更新（`test_03/06/09/10/11`）。

## 6. 已知限制

- 只修复长 S/SH 擦音的高频“合成噪声感”；对模型/训练数据导致的整体机械感、混响、音高抖动无效（见 `docs/DE_ELECTRIC.md` §1/§4）。
- 检测基于**原始输入**，若输入本身没有可用的长擦音/高频（如低码率/强降噪素材），可能检测不到片段（`segments=0`，输出不变）。
- 多声道目标：所有声道加同一 mono delta（RVC 管线输出为 mono，不影响）。
- 后处理依赖 Applio venv 的 librosa/scipy/soundfile；缺失时自动回退（保留原转换并报错）。
- 处理耗时：12 s 素材约 1 s（含解释器启动/库导入），相对转换（~8 s）可忽略；超时 180 s。
