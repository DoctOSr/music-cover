# 后端可见消息英译（v0.2.6，`tm()` / `locales/en/backend.ts`）

> 范围：本文件记录 v0.2.6 界面英文选项中**后端来源消息**的翻译机制、覆盖范围、已知未译与验证证据。
> 相关：`docs/I18N.md`（总约定）、`web/src/lib/i18n.ts`（`t()` / `tm()`）、`web/src/lib/locales/en/backend.ts`（后端专用词典 + 规则）、`docs/QA_REPORT.md` §0.3h（QA 验收）。
> 版本：v0.2.6 本地候选（未发布前不 push/tag/Release）。

## 1. 机制（与 UI 词典分离）

- `t('中文源串', vars)` 只查 **UI 词典**（`common/projects/voice/mixer/tools`），用于源码内的界面文案。
- `tm(raw)` 用于**后端来源字符串**（job `stage` / `message` / `error`、引擎/依赖状态、setup 状态消息、下载进度、后端校验错误）：
  1. 中文模式（默认 `zh`）：原样返回（仅做 `{var}` 插值）；
  2. 英文模式：先查 `backend.ts` 的 `en` 精确表 → 再查 UI 词典（兜底常见词）→ 再按顺序应用 `backend.ts` 的 `rules`（`[RegExp, replacement]`，捕获组保留变量/数字/路径）→ 仍未命中则**回退中文原串**（缺译不破坏界面）。
- `tm()` 为**单次替换**：规则按数组顺序匹配；替换后若仍含中文会继续尝试后续规则（用于“先译依赖标签/来源名，再译外层模板”的级联）；正常情况下应写**整句规则**（锚定 `^…$`），让一次替换即得完整英文。
- `backend.ts` 必须是**静态字面量**：`export const en: Record<string, string> = { '中文': 'English', … }` 与 `export const rules: Array<[RegExp, string]> = [ [/^…$/, '…'], … ]`，不得使用 spread/变量/动态 `new RegExp`（QA 静态测试 `tests/test_v026_i18n_static.py` 直接解析字面量）。
- 新后端消息若未命中：英文模式会显示中文原串；请按本文件 §5 增补 `en` 或 `rules` 并复跑静态测试。

## 2. 覆盖范围（`web/src/lib/locales/en/backend.ts`）

截至本文件落盘：`en` **215 条**、`rules` **282 条**（QA 静态解析；最终冻结）；覆盖模块：

| 来源 | 覆盖内容 |
|---|---|
| 任务 stage（`job.report(stage=…)`） | 导入音频 / 准备音频 / 等待 / 整理输出 / 多人声分离 / RVC 音色转换 / 生成试听 / 导入模型 / 准备训练集 / 音频预处理 / 特征提取 / 训练模型 / 生成索引 / 准备训练 / 训练完成 / 准备音轨 / 混音计算 / 导出混音 / 下载依赖（`en` 精确 + stage 完成/超时规则） |
| 任务 message（`job.report(message=…)`） | 导入/分离/转换/训练/混音/下载/模型导入/试听生成的全部 51 条模板：静态者精确；含变量者用 `rules`（例如 `解码音轨：…`、`转换 x（i/n）→ model`、`训练中 第 ep/epochs 轮…`、`已导出 x（时长 x s，用时 x s）`、下载进度/完成/准备、`模型“x”已导入（n 个保存点）` 等） |
| 引擎 / 依赖状态 | UVR 环境/模型索引/预训练缺失提示、RVC 环境/预训练提示、多人声分离未就绪/sherpa-onnx 缺失、ffmpeg 未检测到；`deps[]` 17 个依赖标签；`engineIssues` 标签与说明；derived 层阻塞原因模板（`UVR 引擎未就绪：…`、`缺少…`、`缺少 F0 提取模型：…`、`缺少训练用预训练模型：…` 等） |
| setup / 下载 | `run_setup` 消息（安装已在进行中、找不到安装脚本、无法启动安装脚本、Python 运行环境未找到）；`download_deps` 的 stage/message/失败汇总；下载来源名（hf-mirror/ModelScope/HuggingFace/其他来源）；断点续传/大小校验/空文件错误 |
| 校验 / RuntimeError | `bridge.py`（项目/音轨/路径/模型/保存点/删除占用/上传）、`media.py`（ffmpeg/ffprobe/解码/时长/空文件）、`ncm.py`（.ncm 校验/解密/缺 ncmdump）、`mixer.py`（gain/pan/EQ/eq_bands_db 参数、tracks/files 校验、路径/工作区、空混音、静音、导出格式）、`separation.py`（导入校验/缺 UVR/模型/超时/输出不符/任务取消）、`rvc.py`（环境/模型/保存点/参数/变调/F0/选轨/导入模型/试听/去电音/去闷警告等高频项）、`training.py`（模型名/素材/参数/时长/预训练/索引/试听/训练失败）、`de_muffle.py`/`de_electric.py`、`diarization.py`、`dsp_eq.py`、`rpc_server.py`（未知方法/args） |

高频可见消息（英文模式下最常出现）已全部覆盖：进度条 `stage`、进度 `message`、错误 toast/错误面板（`job.error`）、引擎/依赖/运行环境状态、一键下载提示与依赖名、清空/删除/导入/重命名/导出等操作失败提示、去电音/去闷/封面/混音/10 段 EQ 相关提示。

## 3. 覆盖统计与证据

- **QA 静态覆盖**（`tests/test_v026_i18n_static.py`，Node 实载词典+rules）：
  - 后端词典：`en` 215 键、`rules` 282 条，全部正则/替换有效、无重复规则、无中文残留、占位符/捕获组一致；
  - **strict（stage / 显式 error / report 消息）288/323 = 89.2%**（QA 阈值 ≥75% → 达标）；
  - 全部后端中文串（含 raw log/other）按“仅 backend 词典+rules”统计 284/622 = 45.7%；raw `job.log` 行 64/95（不要求）；
  - 说明：strict 中“未覆盖”的 36 条绝大多数是**提取器看到的 f-string 模板**（如 `完成 {len(done)}/{total}`、`{label} 下载中 {done_mb:.1f}/{total / 1048576:.1f} MB（{source}）`、`检测到 {len(order)} 位说话人，生成音轨`、`训练中 第 {ep}/{epochs} 轮（已保存 {saves} 个保存点）`、`{stage}完成（{elapsed:.1f}s）`）——其**运行时文本**（`完成 3/5`、`UVR · MDX HQ3 vocal model 下载中 12.3/100.0 MB（hf-mirror mirror）` 等）会被对应 `rules` 命中并译为英文；静态统计按模板原文计数，故计为未覆盖。其余少量为极罕见内部错误/调试消息（见 §4）。
- **我的实跑**（QA root 隔离；2026-12-30）：
  - `tests/test_state.py`：**6/6 OK**（含新增 `test_04b_settings_language_persisted_and_patch_safe`；1.4 s）；
  - `tests/test_v02_backend.py`：见交付汇报（v0.2.6 语言设置/默认路径回归）；
  - `tests/test_v026_i18n_static.py`：**12/12 OK**（含 UI 冲突=0、glossary、backend 覆盖、映射分离）；
  - `scripts/check_i18n.py web/src/pages/ToolSeparatePage.vue web/src/pages/ToolTrainPage.vue`：**0 未包裹中文**；
  - `cd web && npx vue-tsc --noEmit`：**0 errors**（全工程，含本任务文件）。
- 工具页：`ToolSeparatePage.vue`（127 个 `t()` 键）、`ToolTrainPage.vue`（149 个 `t()` 键）+ 共用/动态键 → `locales/en/tools.ts` 258 条；未包裹中文 0；后端 stage/message/error 经 `tm()`（`JobProgress` 组件内由 T75/共用组件处理，页面内 `blockers`/`timeAgo` 经 `tm()` 兜底）。

## 4. `settings.language`（后端持久化，v0.2.6）

- `backend/config.py`：`VALID_LANGUAGES = ("zh", "en")`、`DEFAULT_LANGUAGE = "zh"`、`normalize_language(value)`：仅字符串（忽略大小写/首尾空白）`"en"` → `"en"`，其余一律 `"zh"`。
- `load_settings()`：默认 `"zh"`；读取 `workspace/settings.json` 已知键；**旧 settings.json 无 `language` → `"zh"`**；旧/手工文件里的未知值 → `"zh"`；未知键忽略。
- `save_settings(patch)`：只写已知键；`language` 写入前 `normalize_language`；**其他键 patch 不会清除 language**（先 `load_settings()` 合并再写回）；`bridge.Api.save_settings` 对非 dict patch 有守卫（返回/忽略，不破坏设置）。
- `resolve_settings()` / `resolved_settings()`：`language` 始终为 `"zh"|"en"`（再归一化）；`get_state().settings.language` 即该值（并含默认/解析后的路径项）；`get_project` 不含语言。
- 非法值行为（已用测试固化）：`"fr"`、`""`、`None`、`1`、`True`、`"english"`、`["en"]` → 存为 `"zh"`；`"EN"`/`" en "` → `"en"`。前端 `syncLanguageFromSettings` 以 `settings.language` 为准同步 `localStorage` 缓存并刷新。
- 证据：`tests/test_state.py::test_04b_settings_language_persisted_and_patch_safe`（默认 zh；save en→磁盘/load/resolved/get_state/新 Api 实例可见；patch ffmpeg/uvr_models_dir 后仍 en；切回 zh；非法值归一；旧 settings.json 无 language 兼容；未知值兼容；finally 恢复原 settings.json）。

## 5. 已知未译 / 限制（如实声明）

1. **原始 `job.log` 行保留中文**（约定允许）：`[导入] …`、`[分离] …`、`[混音] 音轨…`、`[训练] …`、`[多人声分离] …`、下载重试日志、`[electron] …` setup 日志等长日志按原样显示/落盘（日志面板与 `logs/` 文件）；仅**进度标题/阶段/错误/引擎与依赖状态/短消息**译为英文。raw log 中少量常见前缀已顺带覆盖（64/95），但不作为要求。
2. **setup 脚本 stdout/stderr 与 `setup.tail`**：安装脚本原始输出（shell 中文/英文混合）不逐行翻译；`run_setup`/`setup_status` 的 `message`/`error` 字段已覆盖。
3. **复合/拼接错误**：例如批量导入 `导入失败：A；B`、任务包装 `xxx（第 N 个文件）` 等，外层前缀已译（`Import failed: …`），内部若含未覆盖的罕见错误可能仍留中文（`tm()` 单次规则不递归重译已替换文本中的子串）；常见单条错误均直接覆盖。
4. **极少数低频/内部错误**：`de_muffle`/`de_electric` 内部 DSP 校验、`diarization` 部分阶段片段（`准备音频（16 kHz 单声道）` 等已覆盖）、RVC 模型导入的个别旁支校验、`dsp_eq` 直接 ValueError（通常被 mixer 中文错误先行拦截）等；不影响正常流程与常见错误提示。
5. **用户数据/技术名**：项目名、歌曲/歌手/模型名、文件名、路径、`[混音]` 日志里的标签与数值、`NCM/APIC/IR/ULA/ffmpeg/Applio/UVR` 等技术名保持原样（按 `docs/I18N.md` §4）。
6. **数字/单位**：使用英文小数点与既有 `dB / s / MB / Hz / kHz` 单位；不引入本地化千分位/日期格式（沿用既有 `formatDateTime` 等）。
7. **规则维护**：新增后端消息若需英文，必须同步 `backend.ts`（`en` 或 `rules`）并保持字面量；`tm()` 的“先 backend → 再 UI → 再 rules”顺序由 `i18n.ts` 固定；新增规则应锚定整句并确保捕获组数与替换 `$n` 一致（`test_05_backend_rules_valid` 会校验）。
8. **UI 词典与 backend 词典分离**：同一中文串在 UI 与后端可各自不同（`t()` 用 UI；`tm()` 先 backend），v0.2.6 架构已拆分，二者差异不算冲突；UI 五文件间冲突由静态测试强制为 0。

## 6. 维护清单（新增/修改后端消息时）

1. 在 `backend.ts` 的 `en` 增加精确条目（静态消息）或在 `rules` 增加整句规则（动态消息，带变量用 `(\d+)`/`(.+?)` 捕获并在替换中用 `$1…`）。
2. 运行 `python3 tests/test_v026_i18n_static.py`（或 Node 版）确认 12/12（规则有效性、重复规则、覆盖、冲突）。
3. 运行 `python3 scripts/check_i18n.py <改动页面>`（若涉及 UI）与 `cd web && npx vue-tsc --noEmit`。
4. 更新 `docs/I18N_BACKEND.md` §2/§3/§5（覆盖范围/统计/残留）。

## 7. 工具页（`ToolSeparatePage.vue` / `ToolTrainPage.vue`）与 EN 布局自测

- **翻译覆盖**：两页共 275 个 `t()` 字面量键（Separate 127 / Train 148）+ 共用键，全部命中 UI 词典（`tools.ts` 258 条 + `common.ts` 等）；`scripts/check_i18n.py` 两页 **0 未包裹中文**；`vue-tsc --noEmit` **0 errors**（全工程）；后端 `stage/message/error` 经 `JobProgress`（共用组件）与页面内 `tm()`（`blockers`、`timeAgo`、错误提示）处理。
- **动态文案**：下载/上传进度、已选素材摘要、分轨/模型计数、确认框、删除/清理结果、F0 选项说明、训练集/时长提示等均用 `{n}/{name}/{parts}/{dur}` 占位符；JSON/术语（`UVR/RVC/MP3/WAV/EQ/FX/NCM/Applio`）与用户数据（项目名/歌名/文件名/模型名）保持原样。
- **EN 布局静态审计（1280/1440）**：无新增固定宽度/`nowrap` 限制；关键行均允许换行或省略：
  - `.page-section-head` / `.field-label` / `.ts-src-title-row` / `.ts-src-actions` → `flex-wrap: wrap`；
  - 源文件名/路径、结果卡标题、底部栏摘要（`.ab-ell`）→ `overflow:hidden; text-overflow:ellipsis; white-space:nowrap`，完整文本在 `title`；
  - DropZone 说明、callout、tips、`.field-hint`、`src-summary` 为块级文本，自动换行；
  - 最长 EN 文案为训练/分离的说明性段落（242–291 字符，如“点击底部…开始”说明、项目预载入说明），位于整宽 callout/页头/卡片内，仅**增加行高（不产生横向滚动）**；按钮/字段标签（`Save interval`、`Preview reference`、`Preview original song`、`Change song`）在 1280 下宽度充裕或随容器换行；
  - 结果卡 `stem-grid` 为 `auto-fill minmax(260px,1fr)`，英文标题省略 + `title` 兜底；训练集/素材行 `sel-name`、`pk-project` 省略；
  - 已知风险（低）：EN 较长可能使工具页部分区块比 zh 高 1–2 行（教学提示、开始说明、callout）；窄于 1280 时头部 badge 会换行；不影响交互/无横向溢出。最终以 QA Electron 1280/1440 实测与截图为准（`docs/QA_REPORT.md` §0.3h）。
- **回归**：`tests/test_state.py` 6/6（含 language 持久化）；`tests/test_v02_backend.py` 7/7（157.4 s）；`tests/test_v026_i18n_static.py` 12/12；`tests/test_covers_v024.py` / `test_mixer` / 10 段 EQ 等不受本任务改动影响（后端仅 `config.py` language 归一化与 `test_state.py` 新增用例）。
