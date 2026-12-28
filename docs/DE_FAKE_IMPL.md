# 清晰人声（去闷/提亮）`de_muffle` 实现说明（v0.2.3 / task-36）

> 需求与调研见 `docs/DE_FAKE.md` / `docs/DE_ELECTRIC.md`；契约见 `docs/CONTRACT_V2.md` §9.4；混音台共享 DSP 见 `docs/MIXER_DSP.md`。本文记录**实现**：文件、DSP 链、API/结果/日志、失败语义、测试用开关、验证证据与限制。

## 1. 文件与职责

| 文件 | 职责 |
|---|---|
| `backend/dsp_eq.py`（task-35，pipeline） | **唯一** RBJ 系数 / FIR kernel / FFT 卷积实现；`DE_MUFFLE_SPECS` 定义 §9.4 链，`apply_de_muffle(samples, sr)` 应用链；mixer EQ 与 rvc 共用。 |
| `backend/de_muffle.py`（task-36，rvc） | 只负责 WAV 读/写（16-bit PCM，stdlib `wave` + numpy）、原子替换、结果/错误契约与 `MUSIC_COVER_DE_MUFFLE_FORCE_FAIL` 测试用开关；**DSP 全部调用 `dsp_eq`，不复制系数/卷积代码**。 |
| `backend/rvc.py` | `convert` / `convert_file` 接入可选 `de_muffle`：在 `de_electric` 之后、发布之前对 44.1k 临时 WAV 应用；结果字段、日志、失败回退、多 stem 部分失败语义。 |
| `tests/test_rvc.py::test_13_de_muffle` | 链规格/解析频响、helper 确定性 DSP（合成信号高低频、stereo、静音、坏输入、FORCE_FAIL）、端到端 convert_file/项目 convert 默认 vs true、失败回退、多 stem 部分失败、与 de_electric 组合/独立失败、日志断言。 |
| `docs/DE_FAKE_IMPL.md` | 本文件。 |

`backend/de_muffle.py` 顶层仅 `os/time/wave/pathlib` + `from . import dsp_eq`；在 bridge 进程内直接运行（numpy + stdlib），无需子进程/Applio venv/scipy/librosa。

## 2. DSP 链（确定性 RBJ，顺序敏感）

| # | 类型 (`type`) | 频率 | 增益 | Q / 斜率 | 作用 |
|---|---|---|---|---|---|
| 1 | `highpass` | 70 Hz | — | Q 0.7071 | 高通透：去次低频隆隆声/喷麦 |
| 2 | `peaking` | 250 Hz | -2.5 dB | Q 1.0 | 去浑浊：减中低频“闷/糊” |
| 3 | `peaking` | 3500 Hz | +3.0 dB | Q 0.9 | 临场感：提清辅音/咬字清晰度 |
| 4 | `highshelf` | 9000 Hz | +2.5 dB | S=1（等价 Q 0.7071） | 空气感：提亮高频 |

- 定义在 `dsp_eq.DE_MUFFLE_SPECS`（`de_muffle.muffle_chain()` 由它生成；`de_muffle_chain` 结果字段的 `type` 与 `FilterSpec.kind` 一致：`highpass` / `peaking` / `highshelf`；`gain_db` 对 highpass 省略；highshelf 带 `s: 1.0` 与 `label`）。
- 解析频响（`dsp_eq.chain_response`，44.1 kHz）：30 Hz **-14.90 dB**、60 Hz **-4.71 dB**、70 Hz **-3.22 dB**（HPF 单独约 -3.0 dB，叠加 250 Hz 衰减后 -3.22）、250 Hz **-2.51 dB**、1 kHz +0.14 dB、3500 Hz **+3.02 dB**、9 kHz +1.72 dB、12 kHz **+2.31 dB**、16 kHz +2.52 dB。
- 与直接时域递归（DF2T）逐样本对比：max error ≈ 5e-14（dsp_eq 的 FIR+OLA 实现）。

## 3. API 与行为

- `convert` / `convert_file` 新增可选 `de_muffle?: bool`，**默认 `false`**；`_as_bool_flag` 与 `de_electric` 同一严格语义（`true/1/yes/on` 为真；`false/0/no/off/""/None` 为假；其它类型按 Python 真值）。
- 顺序：`RVC 输出 → ffmpeg 重采样 44.1k → de_electric（若开）→ de_muffle（若开）→ 发布`；两个开关**互相独立**，可任意组合。
- `convert`：每个源 stem 在自己的 44.1k 临时 WAV 上依次处理（`de_electric` 用该 stem 源音频作参考；`de_muffle` 不需要参考源）。
- `convert_file`：`params.path` 仅用于 `de_electric` 参考；`de_muffle` 只处理转换结果 WAV。
- **未启用 / `false`**：不调用 `de_muffle`、不读不写转换 WAV（RVC 输出直接发布；与旧行为一致）。注意 RVC 推理本身 run-to-run 非确定性（见 §6），"不触碰"用 spy/单次 run 验证。
- **启用**：原地原子替换（同目录 `.tmp.wav` → 校验采样率/声道/帧数 → `os.replace`）；保持时长、采样率、声道数、样本数；不产生尾音；静音输入量化后不变 → 不重写文件（`changed=false`）；输出按 16-bit 截幅（`[-1,1]`，极端过载会削波，`clipped_samples` 记录）。
- 失败（helper 异常、缺文件、非 16-bit、非音频、写回校验失败、`FORCE_FAIL` 等）：**原转换（或 de_electric 结果）保留**，任务仍 done；`de_muffle=false` + `de_muffle_error`（可读中文，如 `去闷失败：…`）+ job.log 警告；`de_muffle_chain` 仍随结果返回（表示请求过）。

### 3.1 结果字段

| 场景 | `convert` 结果 | `convert_file` 结果 |
|---|---|---|
| 未请求 / false | `de_muffle: false`（无 `de_muffle_chain` / `de_muffle_error`；不调用 DSP） | 同左 |
| true 且成功 | `de_muffle: true`、`de_muffle_chain: [4 项]` | 同左 |
| true 且失败（单个/全部） | `de_muffle: false`、`de_muffle_chain`、`de_muffle_error: "<源label>: 去闷失败：…；…"`（失败 stem 保留上一阶段，成功 stem 保持去闷结果；任务 done） | `de_muffle: false`、`de_muffle_chain`、`de_muffle_error: "去闷失败：…"`（保留原转换；任务 done） |

`de_electric` 字段/语义不变；两开关独立：`de_electric` 失败不影响 `de_muffle` 执行（对 plain 转换做 EQ），`de_muffle` 失败不影响 `de_electric` 结果（保留 de_electric 后的 WAV）。

### 3.2 日志（`job.log`）

- 请求时：`清晰人声（去闷/提亮）：已开启（实验性 DSP，在去电音之后执行；失败时保留原转换结果）`
- 成功（每 stem 一行）：`清晰人声（去闷/提亮）：已应用（70Hz 高通 / 250Hz -2.5dB / 3500Hz +3.0dB / 9000Hz +2.5dB，实验性 DSP，耗时 xs）— {name}`
- 失败（每失败 stem 一行）：`警告：清晰人声（去闷/提亮）失败，已保留原转换结果：{err}（{name}）`
- 未请求/false：不打印任何"清晰人声"行。

> 口径：成功/失败文案与 UI（`VoiceWorkbench.vue` 结果文案）、`docs/PRODUCT.md`、`docs/QUICKSTART.md` §5.5 及 QA `tests/test_v023_demuffle.py` 的 `MUFFLE_LOG_OK` / `MUFFLE_FAIL_LOG` 正则对齐。

## 4. 测试用失败注入开关（**仅测试/诊断**）

- 环境变量 `MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1`（也接受 `true/yes/on`）：`de_muffle.apply_de_muffle` 在**触碰 WAV 之前**返回受控失败
  `{"ok": false, "error": "去闷失败：测试用失败注入（MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1）", "chain": [...], "changed": false}`；WAV 字节不变、临时文件不产生。
- 用途：端到端验证失败回退（`de_muffle=false` + `de_muffle_error` + 警告日志 + 原转换保留）；`de_muffle=false` 时即使置位也不会触发（不调用 DSP）。
- **生产环境不要设置**；默认未设置 → 正常运行。其它注入方式：monkeypatch `backend.de_muffle.apply_de_muffle` / `backend.rvc.de_muffle.apply_de_muffle`（抛异常或返回 `{"ok": false, ...}`）。

## 5. 转换预设（前端传参，后端只认 `de_electric`/`de_muffle`）

> `protect` 语义（v0.2.3 修正）：**0.5 = 关闭保护**，Applio 仅在 `protect < 0.5` 时生效；**数值越低保护越强**（保留更多原输入的气息/清辅音），**默认 0.33**（可试 0.30–0.45；过低可能不够像目标音色）。不再使用旧值 0.5/0.45。

- 「自然（少电音）」：`protect 0.33` / `index_rate 0.5` / `f0 rmvpe` / 原调 / `de_electric true` / `de_muffle false`。
- 「清晰（去闷）」：`protect 0.33` / `index_rate 0.6` / `f0 rmvpe` / 原调 / `de_electric true` / `de_muffle true`。

## 6. 关于 RVC 推理的 run-to-run 非确定性（重要，验证方法）

v0.2.3 排查确认：**同一输入 + 同一模型/保存点/参数两次 `convert`/`convert_file`，RVC 输出并非逐位相同**（Applio/MPS 推理本身行为，v0.2.1 起既有；与 `de_muffle` 无关；不修改推理）：

| 测量（test01，12 s 源） | corr | maxdiff |
|---|---|---|
| 两次默认 `convert_file`（无任何后处理） | 0.9285（另一次探针 0.946） | 0.637 FS |

因此：
- "默认/未启用**不触碰**输出"应通过 **spy（`rvc.de_muffle.apply_de_muffle` 调用次数 0）+ 单次 run 内不重写** 验证；跨 run 的 `corr>0.9995` / 逐位相等不成立（两个 run 的 RVC 基座已不同）。
- "`de_muffle=true` 与独立参考一致（corr>0.999）"应**在同一基座**上验证：取默认 run 输出 → 复制 → `de_muffle.apply_de_muffle`（或 `rvc._postprocess_de_muffle`）→ 与独立 numpy RBJ 参考（或 `dsp_eq.apply_de_muffle` 量化结果）比较：`test_13` 实测 **corr=1.000000、maxdiff=0.0（逐位相等）**。
- 跨 run 的端到端校验用：spy 调用顺序（`de_electric`→`de_muffle`）、flags/segments、时长/采样率/声道/样本数、频段方向（实测：250 Hz −2.2~−2.6 dB、3.5 kHz +1.8~+3.6 dB、<70 Hz −4.6~−6.4 dB、air 受 run 噪声影响较弱）以及 `corr(true, EQ(default)) > corr(true, default)`（实测 0.903 vs 0.847；基线两默认 run corr≈0.93）。组合顺序亦可同 base 验证：对 de_electric-only 输出施加 muffle 参考，与同基 run 比较。
- 失败回退：注入后保留同一 target 文件（sha 不变）或跨 run corr>0.90；`test_13` 用 spy + FORCE_FAIL/monkeypatch + 输出有效性/时长/日志验证。

## 7. 验证证据（2026-12-28）

- `tests/test_rvc.py::test_13_de_muffle`：**PASS，单跑 144.6 s（EXIT=0，无并发）**（`/tmp/rvc_v023_t13c.log`，evidence `/tmp/music-cover-rvc-t13b/evidence/`；首次 230.3 s 与 QA `test_v023_eq`/UVR 并发时各 convert 被拖慢至 15–52 s，属机器竞争，非失败）。
  - 解析频响（`dsp_eq.chain_response`）：30 Hz −14.86、60 Hz −4.71、70 Hz −3.22、250 Hz −2.51、3500 Hz +3.02、9 kHz +1.72、12 kHz +2.31 dB（断言 30 Hz <−10、60 Hz <−3.5、70 Hz≈−3.0、250≈−2.5、3500≈+3.0、12 kHz∈(1.5,2.7)）。
  - 合成信号 helper：50 Hz 强衰减、250 Hz≈−2.5、3.5 kHz≈+3.0、12 kHz≈+2.3 dB；helper vs `dsp_eq` 参考 **corr=1.0、maxdiff=0.0**；stereo（2ch/帧数保持）、静音（不重写、字节不变）、坏/缺失目标（`去闷失败：…`、字节不变）、FORCE_FAIL（`测试用失败注入…`、字节不变）全过。
  - convert_file 默认（spy calls=0、`de_muffle=false`、无 chain/error、`de_electric=false`、label=test01、44.1k mono 16bit、时长≈源）；显式 `false` + FORCE_FAIL → 仍成功且不调用；`true` → `de_muffle=true`、chain 4 段（`highpass/peaking/peaking/highshelf`）、日志 `清晰人声（去闷/提亮）：已应用（…250Hz -2.5dB…3500Hz +3.0dB…9000Hz +2.5dB…）`、时长/采样率/声道/样本数一致、与默认差异（maxdiff≈0.605、rmsdiff≈0.071）、band：<70 Hz **−6.53**、250 Hz **−2.24**、3.5 kHz **+3.13**、6–16 kHz **+2.88** dB；`corr(true, EQ(default))=0.9055 > corr(true, default)=0.842`；同 base 参考：`de_muffle.apply_de_muffle` 与 `rvc._postprocess_de_muffle` 均 **corr=1.0、maxdiff=0.0**。
  - 失败回退：FORCE_FAIL 端到端（error=`去闷失败：测试用失败注入（MUSIC_COVER_DE_MUFFLE_FORCE_FAIL=1）`）与 monkeypatch 抛异常（error=`去闷失败：RuntimeError: 模拟去闷异常`）均 → done、`de_muffle=false`、`de_muffle_error` 含原因、`de_muffle_chain` 仍返回、日志 `警告：清晰人声（去闷/提亮）失败，已保留原转换结果：…`、输出有效且时长/样本数一致。
  - 项目 convert：默认（spy 0、false、无 chain）；true → `de_muffle=true`、stem `label="test01"`、`source_stem_id/model_label/model_id/checkpoint` 保留、时长/样本数一致、band：<70 **−7.26**、250 **−2.42**、3.5 kHz **+2.84**、6–16 kHz **+2.43** dB；替换规则仍 1 条 converted；失败回退（error 含 `人声（S/SH 测试）`）；多 stem 部分失败（`converted=2`、1 条 warning + 1 条 applied、顶层 `de_muffle=false`、error 只列失败 stem）。
  - 组合：spy 顺序 `["electric","muffle"]`；`de_electric=true segments=2` + `de_muffle=true`；`de_muffle` 失败（FORCE_FAIL）→ `de_electric=true/segments≥1` 保留；`de_electric` 失败（mock 抛错）→ `de_muffle=true` 且 band 方向正确（250 Hz −、3.5 kHz +）。
  - 单跑 timings（秒）：convert_file default 9.36 / explicit-false 8.85 / true 9.09 / FORCE_FAIL 22.28* / raise 17.43* / project default 14.67 / true 13.67 / fail 7.61 / partial 14.71 / combo 7.10 / muffle-fail 10.11 / electric-fail 6.59（*期间有 Electron flow / 其他 MPS 任务竞争）。
- 独立复核：devmgr 独立参考链（RBJ 链 40/70/150/250/1k/3.5k/9k/12k 实测增益 vs 参考 ±<0.1 dB；整段 maxdiff 2e-5；stereo/静音/失败/时长采样率声道/`DE_MUFFLE_SPECS` 全对；RPC/Electron 集成 15/16，唯一 fail 为其 harness 旧日志措辞、已对齐）；pipeline 独立核对 dsp_eq（60 Hz −4.71 / 250 Hz −2.51 / 3500 Hz +3.02 / 12 kHz +2.31；`test_v023_eq.py` 7/7）。
- QA `tests/test_v023_demuffle.py`（独立验证）：按"RVC 跨 run 非确定性 → 同 raw helper 参考 + 同 run/跨 run 方向"更新后，`test_01` 已 PASS（default/false/'false'：无 chain/error/log、同长度、cross-run corr 0.9410 仅记录、band diff≈0）；其 `test_02` 曾因并发内存压力被 SIGKILL（EXIT=137，非断言失败），最终整跑由 QA 在 MPS 空闲时串行完成并以其报告为准。
- 真实人声（test01 12 s）：见上；"去闷" band 方向（<70 / 250 / 3.5k / 6–16k）与解析频响一致；`de_electric_segments` 无关。
- 性能：12 s mono `apply_de_muffle` ≈ 0.06 s（bridge 进程内，含读写）；3 min mono 见 `docs/MIXER_DSP.md`（dsp_eq 0.58–0.9 s）。

## 8. 限制

- 仅调整音色（EQ）：不修复音准/咬字/节奏/音色身份/模型机械感/混响；不是“一键变真人”。
- +3.0 dB @3.5 kHz / +2.5 dB @9 kHz 可能让本来刺耳的齿音/嘶声更明显；过载素材可能削波；建议 A/B（`de_muffle=false` 或预设对比），如刺耳则降 `de_electric`/换素材而非继续加亮。
- 70 Hz 高通会削弱男低音/和声低频厚度（音乐中通常希望人声低频干净；如需保留可 A/B）。
- 仅 16-bit PCM WAV 输入（RVC 管线输出即 44.1k/16-bit/mono；stereo 亦支持）；其它位深报「仅支持 16-bit PCM WAV」并保留原转换。
- 未做盲听/主观评分；`docs/DE_FAKE.md` 已声明边界。
