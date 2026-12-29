# MusicCover Studio v0.2.3（已发布 · 2026-12-29）

> ✅ **v0.2.3 已发布（2026-12-29）**：GitHub Release → **https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3**；tag `v0.2.3` → `34dd1f1`；CI run **52429843988**（https://github.com/Naiteiy/music-cover/actions/runs/52429843988）；下载/校验以 Release 的 **6 个 CI 附件**为准（见下）。**关联 GitHub issue #1**：本次修复随 v0.2.3 发布（提交/说明含 `Refs #1`，**不自动关闭 issue**）；issue 保持 **open**，待反馈者验证后由维护者关闭。当前最新发布 = **v0.2.3**；v0.2.2 为上一版本（历史基线，tag/Release 仍保留）。
>
> **本版本要点（v0.2.3b + Issue #1 修复）**：① 每轨 **10 段图示均衡器**（「EQ」按钮 → 点击打开面板；`eq_bands_db`）；② **Issue #1 修复**——「安装/修复运行环境」**同时自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）**，下载失败**不中止安装**（运行环境仍成功、退出码 0，可在「设置 → 缺失依赖」一键重试）；RVC 预训练 `hf-mirror → ModelScope 国内镜像 → HuggingFace` 回退 + 重试/断点续传；提示框内新增直接下载按钮；可选 `swift.onnx` 不再拖累必需下载；③ 项目页进度合并 / Master 主音量上移 / `de_muffle` 清晰人声 / 底栏精简。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.3 是按用户试用反馈与 issue #1 反馈完成的**正式发布**：项目页进度合并成一条可点击的阶段进度；混音台主音量上移到顶部；每轨新增 **10 段图示均衡器（EQ 按钮 + 弹出面板）** 与「清晰去闷」预设；转换阶段新增「清晰人声（去闷/提亮，实验性）」`de_muffle` 与「清晰（去闷）」预设；底栏摘要精简为 ≤3 关键项；并修复 issue #1（安装含模型/下载鲁棒性/国内镜像/提示框一键下载）。核心能力与 v0.2.2 一致（Electron 桌面 + Logic Pro 风格、项目/工具双主线、UVR 分离清洗、RVC 换声/导入模型、去电音、横向轨道行混音台、波形拖动、透亮度/干湿度、子页签+底栏+等高卡片）。

## 下载与校验（GitHub Release v0.2.3 的 6 个 CI 附件）

> 构建由 GitHub Actions 在 tag `v0.2.3` 上完成：[运行记录 52429843988](https://github.com/Naiteiy/music-cover/actions/runs/52429843988)（macOS 6m39s + Windows 3m05s + Publish 54s，全绿）；tag `v0.2.3` → `34dd1f1`；Release 发布时间 2026-12-29T02:09:51Z（本地 2026-12-29 10:09:51 +08:00）。GitHub 会把附件名中的空格显示为点（本地构建产物为 `MusicCover Studio-…`）。

| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.3-arm64.dmg` | 131,819,071 | `e841ff371474d1008aba2aed08301fa9f9505d6c6021407b16e42c3b39326d1f` |
| `MusicCover.Studio-0.2.3-arm64.zip` | 117,807,539 | `dad76dd705b57c895a5a58b7ac2fad798851b14d48a4d2abda30789251aabc9d` |
| `MusicCover.Studio-0.2.3-x64.dmg` | 137,322,093 | `49901eb66919f1e3eead916225cbe09335ee750326fa765a6c3f068a078210c9` |
| `MusicCover.Studio-0.2.3-x64.zip` | 121,959,642 | `03b2507e3cb0dc45fb2595d32d6031613a473f6139df844babeaf40f561b0039` |
| `MusicCover.Studio-0.2.3-x64-setup.exe` | 121,928,049 | `043bd2f5207c7722d56ed09ac3f55423f22097d6700e79034c70c7cf873bb5e3` |
| `MusicCover.Studio-0.2.3-x64-win.zip` | 153,975,446 | `75ed8ffa8a5fc00f95cc0a3a4b86b7074b18de466a9d760de7d5b174ad1794ff` |

> 校验示例（macOS）：`shasum -a 256 MusicCover.Studio-0.2.3-arm64.dmg`；Windows PowerShell：`Get-FileHash .\MusicCover.Studio-0.2.3-x64-setup.exe -Algorithm SHA256`。以上 6 项来自 GitHub Release v0.2.3 的附件元数据（发布后复核）。
> **x64 macOS 与 Windows 产物由 CI 构建、未实机运行验证**；CI 附件与本地验证包 app 内容一致（dist=`index-yOEpaKbd.js`/`style-BqPuBp_R.css`、icon=`876f3488…`、Info.plist 0.2.3），容器哈希因打包时间戳不同。

### CI arm64 dmg 冒烟（发布后本机验证）

本机对 CI Release 的 `MusicCover.Studio-0.2.3-arm64.dmg`（**131,819,071 B**；sha256 `e841ff371474d1008aba2aed08301fa9f9505d6c6021407b16e42c3b39326d1f`，与 GitHub Release digest 一致）做了发布后冒烟：下载→校验→只读挂载成功（含 app + `/Applications` 软链）→拷出 app→`--app-version`=`MusicCover Studio 0.2.3`；Info.plist 0.2.3 / Name=DisplayName=Executable=MusicCover Studio / bundleID `com.naiteiy.musiccover`；app 内 dist=`index-yOEpaKbd.js`（`55995a24…`）+`style-BqPuBp_R.css`（`582ede41…`）=仓库冻结版；`icon.icns`=`build/icon.icns`（`876f3488…`）；包内 `electron/main.js`、`scripts/setup_macos.sh`/`setup_windows.ps1`、`backend/downloads.py`、`backend/rvc.py` 与仓库**逐文件同 hash**；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI@1280×800：7 路由无 JS 错误/无横向溢出、`get_state().version=0.2.3`、`appName/menuFirstLabel=MusicCover Studio`、`zoomFactor=1`；设置页 `setup-manual-command` = `bash "…/scripts/setup_macos.sh" --engines-dir "…/engines" --with-models`（含 `--with-models`）、设置页/首页含 `约 1.5 GB` 与「安装运行环境并下载模型」、`runtime-setup-run` 存在、无横向溢出（`--no-python` 下缺项提示框不显示属预期；真实缺 contentvec config→提示框一键下载由 QA `v023c` 24/24 覆盖）；带真实 Python 运行 6s 后退出：运行中 rpc_server PID 消失、无新增残留（退出清理正常）。x64 dmg / win 为 CI 构建、**未实机运行**。

## 本地验证记录（历史；v0.2.3 发布前本地候选阶段，非发布物）

> 以下为发布前本地 `npm run dist:mac` 验证记录；旧包均已移出 `release/` 作废。**下载/校验以 Release 的 CI 6 附件为准**；本地包与 CI 附件 app 内容一致、容器哈希因时间戳不同。

- 本地验证包（2026-12-29 09:43–09:44 构建；本地 commit 基线 `b79755e` + Issue #1 工作区，后由 lead 提交为 `34dd1f1` 并打 tag `v0.2.3`）：dmg `131,848,584 B` / `72a86953…`；zip `117,801,744 B` / `3f7ceebd…`；app 内 dist=`index-yOEpaKbd.js` + `style-BqPuBp_R.css`（index `bff85790…`）。
- 本地冒烟（发布前）：DMG 挂载/拷出、zip 解压、`--print-runtime --no-python`、无 Python 首启 13/13、7 路由@1280×800、设置页 `setup-manual-command` 含 `--with-models`、设置页/首页 `约 1.5 GB` 文案、无横向溢出；包内 `electron/main.js`/`scripts/*`/`backend/downloads.py`/`rvc.py` 与仓库同 hash。
- 旧候选作废：v0.2.3b（10 段 EQ、无 Issue #1）旧 dist `CwewHTdc`/`CMcwKONn` 与旧包（dmg 131,831,214 B/`82d34ce3…`；zip 117,791,146 B/`eb51ed5c…`）→ `/tmp/mc-v023b-issue1-old/`；旧 3 段 EQ 包（`C9rf-quE`/`BJVYUMVb`；dmg `81d09266…`/zip `879e34f0…`）→ `/tmp/mc-v023-old-eq3/`；旧 v0.2.2 本地包 → `/tmp/mc-obsolete-release-v022/`。**均仅作历史、不再用于下载/校验**。
- 发布流程：发布前为本地候选（未 push/tag/CI/Release）；**用户明确授权后**，lead 推送 `34dd1f1`（含 `Refs #1`）并打 tag `v0.2.3` 触发 CI → Release v0.2.3；未移动 `v0.2.2` tag/Release。

## v0.2.3 新增

### 1. 项目页：单一行可点击阶段进度（合并重复面板）

- 删除项目详情下方重复的 `.pd-tabs` 三卡阶段切换；**只保留顶部一条阶段进度**，并升级为**可点击导航**：`导入（已完成/不可点）→ 分离 → 音色（可选）→ 混音`。
- 每个阶段节点同时保留/展示：**连接线**（已完成段高亮、未完成段灰色）、**状态**（done 勾 / 当前高亮 / 待办圆点）、阶段名与可选标记、**阶段计数/摘要**（如「分离 · 5 条音轨」「音色 · 1 条转换轨」「混音 · 待导出/已导出」）；`aria-current`/`aria-label`，`data-testid=stage-step-<key>`。
- 点击 分离/音色/混音 节点即可切换阶段；当前阶段高亮、done 保留；与子页签/底栏不冲突；1440/1280 不换行溢出；`stage-content` 仍只渲染当前阶段，空态逻辑不变；头部歌名/元信息/任务进度不变。任务运行中可切阶段（后台任务不中断）。

### 2. 混音台：Master / 主音量上移到顶部

- **Master/主音量行移到轨道行列表上方**（顶部 Master 条：色点 + Master + 「主音量」水平滑块 -60…+6 dB 步 0.5 + dB 值 + 导出摘要；保留 `data-testid=master-row`、`master-volume`），轨道行在其下方依次排列；**不再在底部重复 Master 行**。
- 视觉上 Master 行略强调（更深背景/顶部圆角），与轨道行同宽；无 FX/M/S/删除；轨道行等高/无横向滚动/底栏 transport+导出不变。

### 3. 每轨 10 段图示均衡器（「EQ」按钮 → 面板）+「清晰去闷」预设

**入口**：每轨左侧控制行新增紧凑 **「EQ」按钮**（`data-testid=mixer-eq-toggle`、`aria-expanded`/`aria-controls`；非默认时显示小圆点；与「特效」按钮并列，左列仍 `clamp(232px,21%,268px)` 不溢出）。**默认不展开**；点击打开该轨 **EQ 面板**（同一时间仅一个；`data-testid=mixer-eq-panel`；Esc/点外部/完成关闭）；Master 无 EQ。

**10 段图示 EQ**：中心频率固定为 `[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000] Hz`；每段 ±12 dB、步进 0.5 dB、默认 0；每段为 RBJ **peaking** 滤波器（Q=1.41，约 1 倍频程）。面板为 10 根竖直滑块（带频率刻度与 dB 数值，`data-testid=mixer-eq-band-0..9` + `mixer-eq-band-<i>-value`），标尺 ±12/0；实时生效（`setTargetAtTime`，不重启播放）。按钮：`清晰去闷`（`mixer-eq-preset`）、`重置 EQ`（`mixer-eq-reset`）、`完成`（`mixer-eq-close`）。

- **「清晰去闷」预设**（可继续手调）：10 段（32→16k）= `[0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]` dB，同时透亮度 **+1.5 dB**、干湿度 **12%**（声像/响度不变）；整轨「重置」清空 响度/声像/透亮度/干湿度/10 段 EQ。
- **「特效」下拉面板**：仅保留 声像 Pan、透亮度（3200 Hz high-shelf ±12 dB）、干湿度（0–100% 卷积混响）；移除 3 段 EQ 区块。
- **DSP 链与配方**：`EQ band0..9 (peaking 32..16k Hz, Q=1.41) → 透亮度(3200 Hz shelf) → 增益 → 等功率声像 → 干湿 → 汇总 → Master`。全部 RBJ biquad；**默认/全 0/缺省 → 旧路径逐位一致**；每个 0 dB 段跳过。Web Audio 在 3200 highshelf 前串联 10 个 `BiquadFilterNode('peaking', freq, Q=1.41, gain=band)`，实时更新 `gain` 不重启；`exportTracks`/payload/mock/`__mcLastExport` 使用 `eq_bands_db`（10 元数组）。
- **导出**：`export_mix` 的 `tracks[]`/`files[]` 新增可选 **`eq_bands_db`**（长度必须为 10 的数值数组；缺省/null → 全 0；每项 clamp [-12,12]；非数组/长度≠10/非数字/bool/NaN/Inf → 中文可读错误；数字字符串接受）；旧 `eq_low_db`/`eq_mid_db`/`eq_high_db` 字段**废弃（不再使用）**。日志保留 `透亮度 ±x.x dB，干湿度 n%` 子串；任一 EQ 段非零时追加 `，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段）；默认不追加；结果仍 `{rel,path,duration}`。
- `docs/MIXER_DSP.md` §10 已同步 10 段配方与验证（替换原 3 段）；混音 DSP 仍为**确定性 EQ/卷积混响处理**，不是 AI 音质修复。
- **旧 3 段 EQ 作废**：`mixer-eq-low/mid/high` 三滑块/`eq_low_db` 等为 v0.2.3 中间设计（23:40 包），已替换为上述 10 段按钮面板；旧 3 段测试与文档同步替换。

### 4. 人声「闷/假」优化：`de_muffle`（清晰人声）+ 预设 + `DE_FAKE.md`

- **新调研文档** [`docs/DE_FAKE.md`](DE_FAKE.md)：系统梳理 AI 翻唱“假/电音/闷/齿音/机械/干瘪”的成因与缓解路径（含引用与局限），并映射到本应用选项；不夸大、不做“一键变真人”承诺。
- **转换阶段新增可选 `de_muffle`（「清晰人声（去闷/提亮，实验性）」）**：
  - API：`convert` / `convert_file` 新增可选 `de_muffle?: bool`，默认 `false`；UI 复选框**默认勾选**、可关 A/B，与去电音同区块、独立开关。
  - DSP（确定性、只作用于转换后的干声，不改语速/音高/时长）：`highpass 70 Hz (Q 0.7071) → peaking 250 Hz -2.5 dB (Q1.0) → peaking 3500 Hz +3.0 dB (Q0.9) → high-shelf 9000 Hz +2.5 dB (S=1)`；在 `de_electric` 之后执行；未启用/0 不处理、旧输出逐位一致；失败保留转换并回填 `de_muffle=false` + `de_muffle_error` + 日志警告；成功 `de_muffle=true`；时长/采样率/声道保持；结果/日志/UI 显示去闷状态。
- **转换预设**：保留「**自然（少电音）**」（`protect 0.33` / `index_rate 0.5` / `rmvpe` / 原调 / 去电音开 / 清晰人声关）；新增「**清晰（去闷）**」（`protect 0.33` / `index_rate 0.6` / `rmvpe` / 原调 / 去电音开 / 清晰人声开）；两者均可继续手调。
  - **关于 `protect` 语义**：RVC 官方语义为 **0.5 = 关闭保护，数值越低保护越强**（并非“越高越保护”）；因此 v0.2.3 将「自然（少电音）」「清晰（去闷）」两个预设的 `protect` 统一设为 **0.33**（较默认更强保护清辅音/呼吸），并保留手动可调（0–0.5 区间）。
- **混音阶段**：10 段 EQ + 「清晰去闷」预设 + 透亮度/干湿度组合；`DE_FAKE.md` 提供“假感”逐项排查表（电音→去电音/自然预设/参数；闷→清晰人声/EQ 高音+透亮度/减中低；干瘪→少量干湿 8–15%；过亮/刺→降高音/透亮度；机械→模型素材/训练数据/换保存点；假空间→干湿；音准/咬字→模型与训练）。
- **边界（不夸大）**：训练数据与模型仍是第一因素；后处理只改善听感，不改变音色身份、不修复劣质素材、不是 AI 音质修复/修音/去电音；未做盲测的部分如实声明；不承诺“一键变真人”。

### 5. 底栏精简

- 各页底部操作栏摘要压缩为 **≤3 个关键项**（文本 + `·` 分隔；仅阻塞/警告用轻量 chip；主操作与 transport 保留）：
  - Voice：`源 N 条/未选择` · `音色 <模型> · <保存点>` · `去电音 开/关`（同项含 `清晰人声 开/关`）；
  - Mix：transport + `发声 N/M`（独奏时另显 `独奏 N 轨`）· `主音量 ±x.x dB` · `格式 WAV/MP3`；
  - 新建：`原唱` · `项目` · `自动分离 开/关`；
  - 分离：`选项 …` · `已有 N 条分轨` · `临时项目/正式项目`；
  - 训练：`素材 N 项` · `模型 <名>` · `N 轮`。
- 底栏规格不变：**68px 单行 / 主按钮 42px / 次按钮 36px / 内容底部留白 108px / Toast 88px**；参数/结果/输出/预设/保存位置等明细移入页面；1440/1280 不溢出、不裁关键项。

### 6. Issue #1 修复：安装/修复运行环境即含模型 + 下载鲁棒性/国内镜像

> **现象（GitHub issue #1，v0.2.1 macOS）**：点「安装/修复运行环境」后引擎 3/3 就绪，但一直提示「RVC 预训练资源：缺少 contentvec / rmvpe / fcpe / f0G40k / f0D40k」。
> **根因**：① Electron `run_setup` 只装 Python/UVR/Applio/FFmpeg，**不下载**约 1.5 GB 模型；② RVC 预训练大文件走 HuggingFace Xet（`hf-mirror` 302 → `cas-bridge.xethub.hf.co`），国内网络易失败；③ 失败后只有底部「缺失依赖」区可重试，提示框无直接入口；④ 可选 `swift.onnx` 混在必需下载中，失败会拖垮整批（本应用未使用 swift）。

- **安装即含模型**：`electron/main.js` 的 `run_setup` 现在 macOS 追加 **`--with-models`**、Windows 追加 **`-WithModels`**（QA 模式仍可追加 `--setup-args`）；`setupManualCommand` 手动命令同步带 `--with-models`/`-WithModels`。即：**「安装 / 修复运行环境」= Python/UVR/Applio/FFmpeg + 自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）**；首次耗时视网络（典型 5–20 分钟）。
- **模型下载失败不致命**：`scripts/setup_macos.sh` / `scripts/setup_windows.ps1` 在 `--with-models`/`-WithModels` 下——下载失败**只警告并继续**（mac `warn` + 继续、退出码 0；win `Warning` + 继续、不 `throw`），运行环境安装仍成功；`MODELS_STATE`/`$ModelsState` = **`未全部完成（可在应用「设置 → 缺失依赖」一键重试）`**；成功 = `下载完成（缺失项已安装）`；找不到 Python 解释器时同样 warn/Warning 后继续。未带 `--with-models` 时行为不变（提示待下载）。`--help`/注释已说明 Electron 安装默认含模型（约 1.5 GB）与失败重试。
- **提示框直接可下载**：设置页「检测到 N 项需要处理」提示框内新增主按钮 **「一键下载缺失依赖（约 X MB）」**（直接调用 `download_deps`，下载中显示 spinner/禁用，与下方「缺失依赖」同源，完成后自动刷新）；`SystemBanner` 的 RVC 预训练资源详情与 `RuntimeSetupCard`/安装完成 toast 同步文案：安装完成若仍有缺失依赖 → 警告提示「运行环境已就绪，仍有 N 项模型未下载…点一键下载重试」，否则成功提示。
- **下载鲁棒性**（`backend/downloads.py`）：`_download_to` 重试（**首试 + 3 次重试**，退避 0.5/1/2 s，60 s 超时）+ **`.part` + `Range` 断点续传**（206 追加 / 200 重下；Content-Length 与最终大小校验；失败保留有效 `.part` 供下次续传/续跑）+ 日志记录重试/续传/失败来源；`download_missing` 对每个必需依赖按 `urls` 顺序尝试**全部来源**（`hf-mirror` **1 次**、ModelScope/HuggingFace **各最多 2 次**），某来源失败后继续其余项、最后汇总失败项与重试提示，成功后清缓存并重新检测；**可选 `rvc.swift` 不参与必需下载**（不在缺失清单/失败清单，不影响 RVC 就绪判定）；`deps()` 的 `urls` 含全部回退镜像与来源标记。
- **国内镜像回退**（`backend/rvc.py`）：RVC 预训练资源 URL 顺序 = **`hf-mirror` → ModelScope 国内镜像 → HuggingFace 官方**（`deps()` 同时返回 `sources`：`hf-mirror`/`modelscope`/`huggingface`，日志注明来源）；contentvec `pytorch_model.bin`（**189 MB**，与官方 378 MB 在 `HubertModel` 输出逐值一致、config 同 hash）、contentvec `config.json`（同 SHA）、rmvpe（SHA `6d62215f…` 与官方逐位一致）、f0G40k（`3b2c4403…`）、f0D40k（`6b6ab091…`）；fcpe 为 torchfcpe 兼容模型、仅作最后回退（非 Applio 同名文件逐位一致，日志注明）；每 URL 最多 2 次尝试 + 合理超时；`swift.onnx` 标记 optional。不新增第三方依赖（stdlib + numpy）。
- **注意（不夸大）**：`hf-mirror`/ModelScope/HuggingFace 的可用性与速度随网络/地区/时间变化；**不承诺所有网络环境都能一次成功**；失败时按上述「非致命 + 设置页一键重试 + 断点续传/镜像回退」路径处理。
- **关联 issue #1 与升级指引（v0.2.3 已发布）**：修复随 **v0.2.3** 发布；提交/说明含 **`Refs #1`（不自动关闭 issue）**，**issue 保持 open**，待反馈者验证后由维护者关闭（不写 `Fixes/Closes`）。v0.2.2 用户可升级到 v0.2.3；也可临时在应用「设置」页点「一键下载缺失依赖」（或 `scripts/download_models.py`；网络受限先设代理）。
- **测试与验收**：`tests/test_scripts.py`（含新增 `test_09_issue1_install_includes_models`：`main.js` 含 `--with-models`/`-WithModels` + QA extra 保留；mac 失败不 `die`、`MODELS_STATE` 文案、无 HELPER_PY warn、`bash -n`；win 失败不 `throw`、`$ModelsState`、help 说明）**9/9 PASS**；`tests/test_packaging.py` 增断言并 **13/13 PASS**；后端下载/镜像测试与 QA 端到端（缺 contentvec `config.json`→一键下载→恢复+校验、真实 `download_models.py --list`、镜像可达/哈希）结果以 `docs/QA_REPORT.md` 与 `docs/REVIEW.md` 的 Issue #1/v0.2.3c 章节为准：QA v0.2.3 / Issue #1 终稿（`docs/QA_REPORT.md` §0.3c，09:52，237,164 B）：`ui_electron_report.json` **1055 checks / 1055 passed / 0 failed / 0 JS error / 32 图 / shot_quality**；`flow` 1008/1008、`layout` 1017/1017、`interact` 1022/1022、`v023` 1023/1023、`v023c` **24/24**（真实缺 contentvec `config.json`→首页 Banner/设置提示框/`--with-models` 手动命令→点击一键下载→`download_deps` done（hf-mirror）→恢复 SHA `2ddde063…` 与备份一致；1440/1280 无溢出；新图 31/32）、`desktop` PASS；**`packaged` PASS**（firstrun_nopy 4.54s + real_env 10.33s；`12-setup-firstrun.png` 09:52 新包重拍）+ **`test_packaging` 13/13 PASS**（11.85s，新包；devmgr 独立复跑 13/13 20.025s）；后端 `test_downloads_v023` 14/14、QA 独立 `test_downloads_indep_qa` 5/5、`test_scripts` **9/9**（含 `test_09_issue1_install_includes_models`）、`test_state` 5/5、`test_v023_eq` 7/7、`test_mixer` 20/20、`v022_dsp` 8/8、`test_rvc test_08` PASS 5.01s；QA mock 35/35、frontend mock 73、真实 Electron 21；**devmgr 独立复核**：下载鲁棒性 **12/12**（重试/206 续传/忽略 Range 覆盖/Content-Length/`.part`+meta 跨 run/跨 URL 丢弃/416/404/预算/optional/失败继续汇总）、RVC 镜像/可选/恢复 **7/7**；rmvpe/f0G40k/f0D40k 与官方逐位一致、contentvec 镜像 == `official.half()` 且 `HubertModel` 输出 maxdiff=0.0、fcpe 官方+镜像均 torchfcpe 加载推理、config 同 SHA `2ddde063…`、ModelScope 直连 config 0.46s、hf-mirror 真实恢复 1.4s；`setup_macos.sh` 沙箱失败非致命 **EXIT=0** + `未全部完成（…一键重试）`；隔离 rvc_dir 缺 config 真实 Electron **15/15**（警告框/按钮/下载中禁用+spinner+aria-busy/恢复 SHA/1280+1440 无溢出）；v0.2.3b 回归新 dist 1440/1280 各 33/33；详见 `docs/ISSUE1_FIX.md` 与 QA §0.3c。**截图 32 张（01–32）**：新增 `31-settings-warning-download.png`（466,424 B/09:51，设置页提示框「一键下载缺失依赖（约 1 MB）」）、`32-home-banner-rvc-missing.png`（329,628 B/09:51，首页 RVC 预训练缺失 Banner）；旧 30 张中 01/11/12/06/10/14/22–25/27/28/30 等重拍、15/18/19/20/29 沿用（详见 QA §0.3c.4）。`test_v023_demuffle` 沿用 v0.2.3 结论（主机内存压力 OOM 137 非产品 + 交叉证据）；RVC 推理跨 run 非确定性为既有特性。。

## 兼容性与升级

- 从 v0.2.2 升级：下载安装 v0.2.3 Release 附件即可；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- 旧项目/旧工具输出/旧 API 调用（不带 `eq_bands_db`/`de_muffle` 等新字段）行为不变；`export_mix` 返回结构不变（`rel/path/duration`）；**缺省/全 0 值与旧版输出逐位一致**。
- `eq_bands_db` 为 v0.2.3b 唯一 EQ 导出字段；旧 `eq_low_db`/`eq_mid_db`/`eq_high_db` 废弃（不再使用，旧 3 段中间版数据不作为兼容目标）。
- `de_muffle` 默认 `false`（API）/UI 默认勾选（可关）；`de_electric` 与 `de_muffle` 可独立开关；旧数据无需迁移。
- **Issue #1 兼容**：`run_setup` 现在默认下载模型；模型下载失败不影响运行环境安装；已有运行环境/模型会被复用（幂等）。旧 v0.2.2 用户无需迁移数据；升级 v0.2.3 或临时在设置页手动一键下载均可。
- 本轮**未改**数据格式/打包配置；安装脚本参数向后兼容（不带 `--with-models`/`-WithModels` 时不下载模型）；版本为 `0.2.3`。

## 安装与首次配置

（与 v0.2.2 相同，详见 [docs/INSTALL.md](INSTALL.md)：安装包不含运行环境与模型；首次启动按引导安装运行环境约 10–40 分钟、下载模型约 1.5 GB；`userData` 数据位置与清理方式不变。）

## 已知限制与未验证项

- **v0.2.3 已发布（2026-12-29）**：提供 CI 6 附件（macOS arm64/x64、Windows x64）；**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证（x64 与 Windows 为 CI 构建、未实机运行）；安装包**未签名/未公证**；无自动更新。
- **10 段 EQ / 清晰去闷 / 清晰人声**为确定性 DSP（RBJ EQ + 卷积混响），**不是 AI 音质修复/修音/降噪/去电音**；不能修复劣质录音或劣质模型带来的机械感；听感与效果因素材/模型/设备/预设而异，**未做大规模盲测**，建议 A/B 试听并以导出结果复核（起步建议：EQ 小幅 ±1–3 dB、透亮度 ±2–4 dB、干湿度 15–40%，EQ 预设「清晰去闷」可作起点再手调）。
- 进度合并后仅顶部一条阶段进度；运行中任务可切阶段查看，但同一时间仍只建议一个重任务（分离/转换/训练串行）；**截图 32 张（01–32）**：v0.2.3b 更新 25 张（28=EQ 面板打开、14=1280 EQ 面板打开、06/10 默认 EQ 按钮、22 FX 仅 3 项、27/30 重拍、12 首启）；Issue #1 新增 `31-settings-warning-download.png`（设置页提示框一键下载）、`32-home-banner-rvc-missing.png`（首页 RVC 预训练缺失 Banner）；沿用 15/18/19/20/29；旧 01–21/22–26 部分为 v0.2.2 布局（最终以 `docs/screenshots/` 与 QA §0.3c.4 为准）。
- **Issue #1 / 模型下载**：安装含模型后首次耗时明显变长（约 1.5 GB；视网络 5–20 分钟或更久）；**不承诺所有网络环境成功**——下载失败不致命，可在「设置 → 缺失依赖」重试（支持重试/断点续传/国内镜像回退）；模型镜像（ModelScope）可用性/速度随时间与地区而异，fcpe 回退模型与 Applio 同名文件非逐位一致（仅兼容回退）；RVC 预训练目标目录 `<engines>/Applio/rvc/models/...`；`swift.onnx` 可选、不影响必需下载。
- 去电音（v0.2.1 引入）仍为实验性；多人声/对唱为实验性；训练数据与模型仍是音质第一因素。
- **验证与测试证据（发布前本地候选验证；v0.2.3b + Issue #1）**：v0.2.3b（10 段 EQ）阶段 QA 终稿（§0.3b，09:29）为 1006/1006/0 failed/30 图；**Issue #1 最终 QA 终稿（§0.3c，09:52）**见 §6「测试与验收」：**1055/1055/0 failed/0 JS error/32 图**（flow 1008/1008、layout 1017/1017、interact 1022/1022、v023 1023/1023、v023c 24/24、packaged PASS、test_packaging 13/13；`test_downloads_v023` 14/14、`test_downloads_indep_qa` 5/5、`test_scripts` 9/9、`test_state` 5/5、`test_v023_eq` 7/7、`test_mixer` 20/20、`v022_dsp` 8/8）；devmgr 独立复核见 `docs/ISSUE1_FIX.md` 与 `docs/REVIEW.md`；`test_v023_demuffle` 沿用 v0.2.3 结论（OOM 137 非产品+交叉证据）；RVC 推理跨 run 非确定性为既有特性；**截图 32 张**（新增 31/32）。
- 完整风险与证据见 [docs/QA_REPORT.md](QA_REPORT.md) §0.3c 与 [docs/REVIEW.md](REVIEW.md) 第七部分（v0.2.3c 本地候选；发布后 CI 冒烟见上）。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)（**当前已发布版本**） · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（上一版本）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。

---

*发布信息：v0.2.3 于 2026-12-29 发布（tag `v0.2.3` → `34dd1f1`；CI run 52429843988；Release 6 附件）；关联 issue #1（`Refs #1`，不自动关闭，待反馈后由维护者关闭）。*
