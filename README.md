# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证）· Windows 10/11 构建配置已提供（未实机验证）· **v0.2.3（已发布，2026-12-29）** · v0.2.2（历史基线） · [MIT License](LICENSE) · [Releases 下载（v0.2.3）](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)

**快速导航**：[能做什么](#能做什么) · [界面与功能](#界面与功能) · [快速开始](#快速开始) · [配置](#配置) · [已知限制](#已知限制) · [文档](#文档)

## v0.2.3 新变化（已发布，2026-12-29）

> **v0.2.3 已发布（2026-12-29，Release v0.2.3；tag `v0.2.3`→`34dd1f1`；CI run 52429843988 全绿）**：**6 个 CI 附件**（macOS arm64 dmg/zip、Intel x64 dmg/zip、Windows x64 setup/win zip；**下载/校验以下载表与 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) 为准**）；v0.2.2 保留为历史基线；旧本地候选/中间包仅作历史/作废。**v0.2.3b 起 EQ 按用户最终反馈改为「EQ」按钮 → 10 段图示均衡器面板**（替代 v0.2.3 的 3 段内嵌 EQ；旧 3 段/`eq_low_db`/`eq_mid_db`/`eq_high_db`/`mixer-eq-low/mid/high` 作废）。

- **项目进度合并为一条可点击的阶段进度**：删除下方三卡阶段切换，只保留顶部进度条并升级为阶段导航——`导入（· 已完成，done 勾，不可点）→ 分离（· N 条音轨/待分离）→ 音色（可选；· N 条转换轨/可转换/需先分离）→ 混音（· 待导出/已导出/需先分离）`；保留**连接线**（已完成高亮/未完成灰色）、**状态**（done 勾 / 当前高亮 / 待办序号）与**阶段名+摘要**；点 分离/音色/混音 节点即可切阶段（`aria-current="step"`、`aria-label`、`data-testid="stage-step-import|separate|voice|mixer"`）；**任务运行中仍可切换阶段（后台继续）**；音色 0 条转换轨仍可点；混音无分轨也可点（显示空态）；内容区仍只渲染当前阶段（`stage-content`），子页签/底栏不变；下方三卡 `.pd-tabs` 已删除。
- **混音台 Master/主音量上移到顶部**：顶部 Master 条（色点 + Master +「主音量」水平滑块 `-60…+6 dB` 步 0.5 + dB 值 + 导出摘要；`master-row`/`master-volume` 保留，**无 FX/M/S/删除**），轨道行在其下方依次排列；**底部不再重复 Master 行**；底栏 transport/导出不变。
- **每轨「EQ」按钮 → 10 段图示均衡器面板**：`mixer-eq-toggle`（与「特效」并列；**默认不展开**；非默认显示小圆点）点击打开该轨 **EQ 面板**（`mixer-eq-panel`，浮层/`mixer-eq-overlay` + `role="dialog"`/`aria-modal`；**同一时间仅一个**）；面板标题 `均衡器 · 轨名`、标尺 `+12/+6/0/-6/-12`、`EQ 已调整`/`全 0 dB` badge、右上 X（`关闭均衡器`）；`完成`（`mixer-eq-close`）/Esc/X/点遮罩（`mixer-eq-overlay` click.self）/再点「EQ」/切轨/切页签/开「特效」/删轨/整轨重置 均关闭。`EQ` 按钮 `aria-controls="eq-panel"`、`title`/`aria` 形如 `均衡器 轨名（EQ 10段 …）` 或 `均衡器 轨名（10 段图示 EQ，全 0 dB）`。**10 段 peaking（Q=1.41）**：中心频率 **32/64/125/250/500/1k/2k/4k/8k/16k Hz**，每段 **±12 dB、步 0.5**、默认 0，10 根竖直滑块 `mixer-eq-band-0..9`（`-value` 显示如 `+3.0 dB`/`0.0 dB`；aria「32 Hz 频段（dB）」等），**实时生效（播放不重启）**；一键 **「清晰去闷」**（`mixer-eq-preset`；bands `[0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]` dB + 透亮度 **+1.5 dB** + 干湿度 **12%**；声像/响度不变；可继续手调）；**重置 EQ**（`mixer-eq-reset`，仅 10 段归零）；「重置」一次清 响度/声像/透亮度/干湿度/10 段 EQ。**「特效」面板仅 声像/透亮度/干湿度**（旧 3 段 EQ 区块移除）。DSP 顺序 `EQ band0..9（peaking 32…16k Q1.41）→ 透亮度(3200 Hz) → 增益 → 声像 → 干湿 → 汇总 → Master`；**默认/全 0/缺省与旧输出逐位一致**（每个 0 dB 段跳过）；**仅传旧 3 段字段等同未传（旧字段废弃/忽略）**；导出新增 `eq_bands_db`（**长度必须 10 的数值数组**；缺省/`null`→全 0；每项 clamp ±12；非数组/长度≠10/非数字/bool/NaN/Inf → 中文错误）；非零段日志追加 `，EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段、频率升序；默认不追加）。**v0.2.3b 的 10 段实测/QA/评审已落盘（QA §0.3b 1006/1006、0 failed、30 图；REVIEW 第六部分）；issue #1 见 v0.2.3c（QA §0.3c 1055/1055、32 图；REVIEW 第七部分 2026-12-29 09:58 通过）。**
- **底栏精简**：各页摘要压缩为 **≤3 个关键项**（文本+`·`分隔，仅阻塞/警告用轻量 chip；主操作与 transport 保留）：Voice=`源 N 条/未选择` · `音色 <模型> · <保存点>` · `去电音 开/关`（同一项含 `清晰人声 开/关`）；Mix=transport + `发声 N/M`（如 `发声 2/3`；独奏时另显 `独奏 N 轨`） · `主音量 ±x.x dB` · `格式 WAV/MP3`；新建=`原唱` · `项目` · `自动分离 开/关`；分离台/项目分离=`选项 …` · `已有 N 条分轨` · `临时项目`/`正式项目`；训练=`素材 N 项` · `模型 <名>` · `N 轮`；参数/结果数/输出位置/预设/修复提示/音色摘要/保存位置等不再放底栏；底栏仍 **68px 单行、主按钮 42px、次按钮 36px**、内容留白 108px、Toast 88px。
- **AI 翻唱“假/闷”优化（确定性 DSP，不是 AI 音质修复）**：新增 **「清晰人声（去闷/提亮，实验性）」`de_muffle`**（UI 默认勾选、可关 A/B；`convert`/`convert_file` 可选 `de_muffle?: bool`，默认 `false`）：高通透 **70 Hz**（highpass Q0.707）→ 去浑浊 **250 Hz -2.5 dB**（peaking Q1.0）→ 临场感 **3500 Hz +3.0 dB**（peaking Q0.9）→ 空气感 **9000 Hz +2.5 dB**（high-shelf S=1）；只作用于转换后的干声，**不改语速/音高/时长**，在 `de_electric` 之后执行；失败会保留转换结果并回填 `de_muffle=false`+`de_muffle_error`+日志警告（结果/日志显示「清晰人声（去闷/提亮）：已应用（…）」/「已关闭（A/B 对比）」/「清晰人声（去闷/提亮）失败，已保留转换结果：…」）。转换预设保留 **「自然（少电音）」**（protect 0.33 / index 0.5 / rmvpe / 原调 / 去电音开 / 清晰人声关），新增 **「清晰（去闷）」**（protect 0.33 / index 0.6 / rmvpe / 原调 / 去电音开 / 清晰人声开）；混音阶段用 **10 段图示均衡器 +「清晰去闷」预设 + 透亮度/干湿度（少量 8–15% 起步）**。**`protect` 官方语义：0.5=关闭保护、越低保护越强**（两预设均 0.33）。成因、逐项排查表、推荐流程、训练建议与边界见 **[docs/DE_FAKE.md](docs/DE_FAKE.md)**；实现/测试见 [DE_FAKE_IMPL.md](docs/DE_FAKE_IMPL.md)；去电音见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。**确定性 DSP，不修音色/跑调/错词、非 AI 音质修复、未盲测。**
- **issue #1 修复（随 v0.2.3 发布；issue #1 保持 open 待反馈）——安装运行环境自动含模型 + 设置页一键下载 + 国内镜像/重试续传**：① **安装/修复运行环境**（`run_setup`）从 v0.2.3 起 = Python/UVR/Applio/FFmpeg **+ 自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）**；macOS 自动带 `--with-models`、Windows `-WithModels`（手动命令同步）；首次较久；**模型下载失败不致命**（运行环境仍安装成功、退出码 0；`MODELS_STATE` 提示未全部完成），按提示去「设置 → 缺失依赖」重试；安装完成仍有缺失 → warning toast「运行环境已就绪，仍有 N 项模型未下载…」。② **设置页**：`[data-testid=settings-warning]`「检测到 N 项需要处理」提示框内直接主按钮 **「一键下载缺失依赖（约 X MB）」**（`settings-warning-download`；X=全部缺失依赖合计；下载中 spinner+`正在下载…`+禁用+`aria-busy`；与下方「缺失依赖」区同源；无缺失不显示）；`SystemBanner` 的 RVC 预训练详情补「（设置页可一键下载）」；`RuntimeSetupCard` 明示「安装/修复运行环境」= 自动安装 Python/UVR/Applio/FFmpeg **并下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）**；手动命令 `bash "<script>" --engines-dir "<engines>" --with-models` / `powershell … -WithModels`。③ **国内镜像/鲁棒性**：下载**重试（默认 4 次尝试 = 首次+3 次重试、退避 0.5/1/2s、单次超时 60s）+ 断点续传（`.part`+`.part.json`/HTTP Range：同 URL 206 追加、200 覆盖；Content-Length/最终大小校验；失败保留 `.part`；跨 URL 丢弃旧 `.part` 防不同源混拼）**；每项按 **hf-mirror（1 次）→ ModelScope（2 次）→ HuggingFace（2 次）** 回退，某必需项全失败仍继续其余、最后汇总失败项；**RVC 预训练 ModelScope 回退**（contentvec `pytorch_model.bin` 官方 378MB / 镜像 189MB、HubertModel 输出等价 + config 同 SHA `2ddde063…`；rmvpe/f0G40k/f0D40k 逐位一致；fcpe 兼容回退、仅最后回退；`swift.onnx` 标记可选、不参与必需下载/失败清单）；目标路径 `<engines>/Applio/rvc/models/{embedders,predictors,pretraineds}/...`（即 `rvc_dir/rvc/models/...`）。④ **FAQ**：见 [QUICKSTART.md](docs/QUICKSTART.md) **Q10b**「安装完运行环境仍提示 RVC 预训练资源缺少怎么办？」；**v0.2.3 已发布（2026-12-29）；issue #1 修复随 v0.2.3 发布，issue 保持 open 待反馈（Refs #1，不自动关闭）**；旧 v0.2.2 用户：升级 v0.2.3，或到「设置 → 缺失依赖」手动点「一键下载全部（N 项）」（历史临时解法）；不承诺所有网络环境/镜像成功（第三方源、网络/代理/磁盘差异）。详见 [INSTALL.md](docs/INSTALL.md) 与 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md)。

## v0.2.2 新变化（已发布）

> 用户反馈三件事：波形不能拖、混音缺「提亮/空间感」、卡片左右高低不齐。v0.2.2 一次补齐：

- **所有预览波形都能按住拖动定位**：分轨/转换轨/源人声/混音轨道行波形/transport 进度条；支持鼠标按住拖动、点击，以及键盘 `←/→/Home/End`。
- **混音台每轨新增「透亮度」与「干湿度」**：透亮度 `-12…+12 dB`（3200 Hz 高架 EQ）；干湿度 `0–100%`（1.2 s 确定性卷积混响，干=1−湿、湿=湿）。**实时预览与导出使用同一配方**，混响尾部按总时长截断，重置按钮一键清零。它们是**确定性 DSP（高架 + 卷积混响），不是 AI 音质修复**，不会把劣质录音变 Hi-Fi。**顺带修复**：声像/电平前后端同律（预览不再用旧 StereoPanner；立体声居中 0 dB、单声道居中 −3.01 dB，旧版立体声居中 −3 dB 偏差消除；后端 pan 律未变、旧输出逐位一致）。
- **卡片布局重做**：每个页面改为**子页签**（如 转换 | 模型库 | 转换结果、混音 | 导出、训练设置 | 模型与保存点）+ **底部固定操作栏**（**高约 68px、单行摘要（关键数据压缩为一排 chips；1280 可隐藏次要并 title）、主按钮约 42px、次按钮约 36px**；主操作始终可见）+ **等高卡片**，不再左右不等高、下方不漂移。

> 发布说明与下载校验见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)；DSP 配方与验证见 [MIXER_DSP.md](docs/MIXER_DSP.md)。

## 能做什么

以前做一首 AI 翻唱，要拼 `.ncm` 解密、UVR 分离、去混响、多人声分离、RVC 训练/推理，最后再到 DAW 里对轨混音——每一步都有独立的安装、路径和参数。MusicCover Studio 把这些收进一个 Electron 桌面应用，并分成两条主线：

```
项目线（完整做一首歌，持久保存）
  新建项目（上传原唱）→ 项目详情：分离 → 音色 → 混音 → 导出

工具线（临时用一下，不建项目）
  分离台 / 音色转换 / 人声训练 / 混音台
```

- **原唱导入**：支持网易云 `.ncm`（自动解密为 mp3、项目名自动取歌名）、mp3/wav/flac/m4a/aac/ogg，以及 mp4/mkv/mov 等视频（自动提取音轨）。
- **分离与清洗**：UVR 人声/伴奏分离（MDX HQ3、Kim Vocal 2、HP-Karaoke 可选）→ 去混响 → 降噪；可选多人声分轨（对唱/合唱拆成 `人声 A/B` + `合唱/重叠` 轨）。
- **RVC 换声**：选模型与保存点、试听、设为当前、批量转换；可调变调、`rmvpe/fcpe`、`index_rate`、`protect`；也支持**导入自己的 RVC 模型**。**v0.2.3**：新增 **「清晰人声（去闷/提亮，实验性）」`de_muffle`**（默认开、可关）与 **「清晰（去闷）」** 预设（保留「自然（少电音）」）。
- **去电音（实验性）**：转换时可选 S/SH 电音修复（默认开启、可关 A/B）和「自然（少电音）」预设；只修长擦音高频电音，详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- **AI 翻唱“假/闷”优化（v0.2.3）**：`de_muffle` 清晰人声（70 Hz 高通/250 Hz −2.5 dB/3500 Hz +3 dB/9000 Hz +2.5 dB）、自然/清晰预设、混音 10 段图示均衡器+「清晰去闷」预设、透亮度与少量干湿；**确定性后处理，非 AI 修复/修音**，详见 [docs/DE_FAKE.md](docs/DE_FAKE.md)。
- **Logic 风格混音台（v0.2.2 横向轨道行 → v0.2.3 顶部 Master → v0.2.3b 10 段 EQ 按钮/面板）**：每轨一行——**左侧响度水平滑块（-60…+6 dB 步 0.5）+「EQ」按钮（`mixer-eq-toggle`，打开 10 段图示均衡器浮层面板；默认不展开）+「特效」下拉（默认折叠；仅声像/透亮度/干湿度）**；行内轨名/音色名、M/S、试听、波形、重置等；**Master/主音量条移到轨道列表顶部**（v0.2.3）；Web Audio 实时试听；**波形/transport 可按住拖动定位**；导出 WAV（44.1k/16-bit/立体声）或 MP3（320k）。
- **波形可拖动（v0.2.2）**：所有预览波形（分轨/转换轨/源人声/混音通道/transport）支持鼠标按住拖动进度指针；预览卡片拖动时先暂停、松开从落点播放；混音台播放中实时 seek；键盘 `←/→/Home/End` 同样可用。
- **清晰布局（v0.2.2 → v0.2.3）**：项目页**单一可点击阶段进度条**（导入→分离→音色→混音，v0.2.3，下方重复三卡已删除）+ 子页签一次只展示一件事 + 底部固定操作栏（**68px 单行、主按钮 42px、次按钮 36px**；v0.2.3 摘要精简为每页 **≤3 个关键摘要**；不遮挡内容/不压 Toast）+ 等高卡片，1280×800 与 1440×920 均无横向滚动、主操作始终可见。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。转换轨直接以**音色名**（模型名）显示，一眼分清。

## 界面与功能

> 以下为真实 Electron 截图；v0.2.2 最终截图 **01–26** 在 [docs/screenshots/](docs/screenshots/)。
>
> **v0.2.2 截图说明**：**重拍** `01`–`14`、`16`、`17`、`21`–`26`（`22`–`26` 为新增；第 4 轮按紧凑左列/长波形重拍 `06`/`10`/`22`/`23`/`14`/`26` 等）：`06`=横向轨道行默认折叠、`22`=展开「特效」（声像/透亮度/干湿度）+设值+播放中、`10`=工具混音默认折叠、`23`=轨道波形拖动、`24`=子页签+68px 单行底栏、`25`=音色子页签、`26`=1280×800 音色页；`15`/`18`–`20` 沿用 v0.2.1 的环境/图标/应用名图。最终清单以 `docs/screenshots/` 与 [QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿为准；截图均取自真实 Electron 运行（最终包）。**v0.2.3 本地候选截图（共 30 张 `01`–`30`）**：**重拍 22 张**（`01`–`14`、`16`、`17`、`21`–`30`；**新增 `27`–`30`**：`27-project-progress-merged`（单一进度合并）、`28-mixer-master-eq`（v0.2.3b 重拍：**EQ 10 段面板打开**：清晰去闷预设 + 播放中）、`29-tool-voice-demuffle`（清晰人声/预设/结果）、`30-voice-bottom-slim`（Voice 底栏精简））+ **沿用 4 张**（`15`/`18`/`19`/`20`）；最终清单/数字以 `QA_REPORT.md` §0.3 与 `docs/screenshots/` 为准。**

### 1. 首页与项目列表

| 首页 | 项目列表 |
|---|---|
| ![首页](docs/screenshots/01-home.png) | ![项目列表](docs/screenshots/02-projects.png) |

首页是仪表盘：顶部 4 张等宽统计卡（项目数、RVC 模型数、引擎状态、最近任务），下面是全宽等高网格的最近项目、4 等宽工具入口与最近任务（v0.2.2 起无并排不等高列）。项目列表集中管理所有持久项目，可打开、查看阶段进度或删除。顶栏固定显示面包屑、**任务中心**（运行中角标 + 进度/日志浮层）、**引擎状态**与「新建项目」。

### 2. 新建项目（必须上传原唱）

![新建项目](docs/screenshots/03-new-project.png)

- 拖拽或选择原唱文件（`.ncm` / mp3 / wav / flac / m4a 等，或视频自动提取音轨）；`.ncm` 自动解密并读取歌名/歌手。
- 项目名可选（默认用原唱文件名或歌名，最多 60 字），可展开「默认分离选项」，默认勾选「创建后自动开始分离」。
- 创建后自动进入项目详情并开始分离；也可以取消勾选，稍后手动开始。
- **底部固定操作栏**（v0.2.2；**v0.2.3 精简为 `原唱` · `项目` · `自动分离 开/关`**，阻塞/就绪提示仅必要时追加）+ 主按钮「创建项目并开始分离」；滚动时始终可见，不遮挡内容。上传与项目设置为全宽/等高分组，不再左右不等高。

### 3. 项目详情 · 分离

![项目详情 · 分离](docs/screenshots/04-project-separate.png)

- 选择人声/伴奏模型（MDX HQ3 推荐 / Kim Vocal 2 / HP-Karaoke）、是否去混响、降噪、多人声分轨。
- **顶部单一可点击阶段进度条**（v0.2.3：`导入 → 分离 → 音色（可选）→ 混音`，含连接线/done/当前/待办与计数；点 分离/音色/混音 直接切阶段；下方重复的三卡已删除）+ 实时日志；切到别的阶段或页面任务仍在后台继续。
- 完成后得到伴奏、人声（及可选多人声/合唱轨）；可改选项后「重新分离」（会清空当前片段，原曲保留）。
- **子页签**（v0.2.2）：`分离设置 | 分离结果(N)`；底栏（v0.2.3 精简为 `选项 …` · `已有 N 条分轨` · `正式项目`）承载「开始分离 / 重新分离」。结果卡波形可**按住拖动**定位试听（见下）。

### 4. 项目详情 · 音色（RVC 换声）

![项目详情 · 音色](docs/screenshots/05-project-voice.png)

- 选择源人声、模型与保存点；每个保存点都能**试听**、**设为当前**；可批量转换所有选中源轨。
- 转换参数：变调、音高算法（`rmvpe`/`fcpe`）、`index_rate`、`protect`（**官方语义：0.5=关闭保护，数值越低保护越强**）；一键 **「自然（少电音）」**（`protect 0.33` / `index_rate 0.5` / `rmvpe` / 原调 / 去电音开 / 清晰人声关）或 **「清晰（去闷）」**（v0.2.3：`protect 0.33` / `index_rate 0.6` / `rmvpe` / 原调 / 去电音开 / 清晰人声开）。
- **去电音修复（S/SH 电音，实验性）**：默认开启，可关闭做 A/B；结果显示修复段数（未检出长 S/SH 属正常，不视为失败）；失败会保留转换结果并提示。
- **清晰人声 `de_muffle`（v0.2.3，实验性）**：默认勾选、可关 A/B；确定性四段 EQ（70 Hz 高通 / 250 Hz −2.5 dB / 3500 Hz +3 dB / 9000 Hz +2.5 dB），只作用于转换后的干声、不改语速/音高/时长，与去电音可独立开关；结果/日志显示去闷状态（成功/未检出/关闭/失败回退）；边界见 [DE_FAKE.md](docs/DE_FAKE.md)。
- 没有模型时可去「人声训练」训练，或直接**导入自己的 RVC 模型**。
- **子页签与底栏**（v0.2.2；v0.2.3 精简/新增）：`转换 | 模型库 | 转换结果(N)`；底部操作栏 = `源 N 条/未选择` · `音色 <模型> · <保存点>` · `去电音 开/关`（同项含 `清晰人声 开/关`）+ 「转换为所选音色」主按钮（**v0.2.3 起新增清晰人声与「清晰（去闷）」预设**，见上）；源人声与转换轨卡片波形可按住拖动定位试听。

### 5. 项目详情 · 混音与导出

| 项目 · 混音台（横向轨道行） | 音色转换结果（去电音 + 音色命名） |
|---|---|
| ![项目混音台](docs/screenshots/06-project-mixer.png) | ![音色转换结果](docs/screenshots/16-tool-voice-result.png) |

- **子页签与底栏**（v0.2.2/v0.2.3）：`混音 | 导出`；底部固定操作栏显示 transport（播放/暂停/停止/时间/跳转）+ 导出按钮（**v0.2.3 摘要精简为 ≤3 个关键摘要**）；混音通道全宽等高排列。
- **Master/主音量上移（v0.2.3）**：Master 条位于轨道行列表**上方**（色点 + Master +「主音量」滑块 `-60…+6 dB` 步 0.5 + dB 值 + 导出摘要；无 FX/M/S/删除），底部不再重复 Master 行。
- **横向轨道行（每轨一行）**：**左控制列约 232–268px**（实测 1280=232 / 1440=243；`clamp(232px,21%,268px)`）——色点+轨名/kind/子标题、M/S、试听、删除、**响度水平滑块（-60…+6 dB 步 0.5）**、**「EQ」按钮（`mixer-eq-toggle`；非默认小圆点；打开 10 段图示均衡器浮层面板）**、**精简「特效」按钮（icon+「特效」+caret；默认折叠；仅声像/透亮度/干湿度；非默认小圆点，摘要放 `title`/`aria` 与展开面板）**、紧凑重置（宽约 33px）；**右侧横向长波形（高 52px；实测 1280≈746 / 1440≈895，可拖）**；**Master 横向行**（主音量/导出摘要，无 EQ/特效/重置/M/S）。「特效」展开后可调**声像 -1…+1 步 0.05 / 透亮度 / 干湿度**（数值/aria 明确；同一时间只展开一轨）；**10 段 EQ 由「EQ」按钮打开独立浮层面板**（默认不展开；同一时间仅一个；`完成`/Esc/点遮罩关闭）；折叠/关闭时保留当前设置。
- **透亮度**（`-12…+12 dB`，默认 0，步进 0.5 dB）：3200 Hz 高架 EQ——正值更亮/更透，负值更闷。**干湿度**（`0–100%`，默认 0，步进 1%）：1.2 s 确定性卷积混响的干湿比（干=1−湿、湿=湿）；0% 为全干，100% 为全湿。二者在每轨左侧**「特效」下拉**中展开调节（**默认折叠不展示**；展开后显示数值与明确 `aria-label`）；**10 段 EQ 在「EQ」按钮打开的独立浮层面板**。**重置**同时清 响度/声像/透亮度/干湿度/10 段 EQ（0/0/0/0/[0×10]）；**「重置 EQ」**仅清 10 段；`完成`/Esc/点遮罩关闭面板。
- **10 段图示均衡器（v0.2.3b，在「EQ」按钮打开的 10 段面板内）**：10 段 peaking（Q=1.41）32/64/125/250/500/1k/2k/4k/8k/16k Hz，均 ±12 dB 步 0.5，10 根竖直滑块实时生效（播放不重启）；一键 **「清晰去闷」**（bands `[0, 0, -1, -2, -1.5, -0.5, +1, +3, +2.5, +2]` dB、透亮度 +1.5 dB、干湿度 12%）与 **「重置 EQ」**（仅 10 段归零）；「重置」清 5 类（响度/声像/透亮度/干湿度/10 段 EQ）；`完成`/Esc/点遮罩关闭；非默认时「EQ」按钮小圆点/摘要含非零段、**「特效」面板仅 声像/透亮度/干湿度**；DSP 顺序 `EQ band0..9 → 透亮度 → 增益 → 声像 → 干湿 → Master`，默认/全 0 与旧输出逐位一致；导出字段 `eq_bands_db`（10 元；旧 `eq_low_db/mid_db/high_db` 废弃/忽略）；日志追加 `EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段）。**“假感”排查表**见 [DE_FAKE.md](docs/DE_FAKE.md)。
- 实时预览与导出使用**同一 DSP 配方**（v0.2.3：`EQ band0..9 → 透亮度 → 增益/声像 → 干湿混合`；**声像/电平律前后端同律**：v0.2.2 起用 splitter/gainL/R/merger 与后端 `_pan_gains` 一致，旧 StereoPanner 立体声中心 −3 dB 差异已消除），混响尾部按总时长截断、不改变导出时长；导出 WAV/MP3 时把 `brightness_db`、`wet`（v0.2.3 起还含 `eq_bands_db`）一并写入（缺省/0 与旧版逐位一致）。**这是确定性 DSP，不是 AI 音质修复**；效果因素材而异，以主观试听为准（详见 [MIXER_DSP.md](docs/MIXER_DSP.md) 与 [DE_FAKE.md](docs/DE_FAKE.md)）。
- **波形/transport 可拖动**（v0.2.2）：按住轨道行波形或 transport 进度条拖动即可定位；播放中从新位置继续，暂停时只移动指针；点波形跳转仍可用。
- 转换轨标题直接显示**音色名**（如 `test01`、`Naiteiy_tain_mic`），源人声与保存点放在子标题；旧数据自动回退兼容。
- 默认保留最新转换轨并静音源人声，避免原声与转换声叠加；可随时取消静音或独奏对比。
- 导出与试听同口径：默认按当前推子/声像/M/S/透亮度/干湿度/EQ 导出 WAV 或 MP3 到项目 `exports/`。

### 6. 导入自己的 RVC 模型

| 导入模型弹窗 | 导入结果（可试听/设为当前/转换） |
|---|---|
| ![导入模型](docs/screenshots/17-import-model-dialog.png) | ![导入结果](docs/screenshots/18-import-model-result.png) |

- 入口：人声训练模型列表、独立音色转换页、项目音色阶段，共用「导入模型」。
- 选 `.pth`（可多个保存点）+ 可选 `.index` + 可选参考音频（给参考时自动生成各保存点试听）；模型名可选，默认取 pth 文件名。
- 导入后可试听、设为当前、用于转换；同名不覆盖；坏文件/训练断点/`G_*`/`D_*`/非法名会被拒绝。仅导入自己训练或已获授权的模型。

### 7. 四个独立工具

不建项目也能用；工具页的临时分离项目不会进入项目列表，可在工具页或设置页清理。

| 工具 · 分离台 | 工具 · 音色转换 |
|---|---|
| ![分离台](docs/screenshots/07-tool-separate.png) | ![音色转换](docs/screenshots/08-tool-voice.png) |
| **工具 · 人声训练** | **工具 · 混音台** |
| ![人声训练](docs/screenshots/09-tool-train.png) | ![混音台](docs/screenshots/10-tool-mixer.png) |

- **分离台**：上传歌曲 → 临时分离（可换模型/去混响/降噪/多人声），不依赖当前项目；子页签 `分离设置 | 分离结果(N)` + 底栏（v0.2.3：`选项` · `已有 N 条分轨` · `临时项目`）「开始分离/重新分离」。
- **音色转换**：上传一段人声，选模型/保存点直接转换；支持去电音、清晰人声与「自然（少电音）」「清晰（去闷）」预设；结果保存在工作区 `tools/convert/`；子页签 `转换 | 模型库 | 转换结果(N)` + 底栏（v0.2.3 精简摘要 + 转换为新文件）。
- **人声训练**：上传多段人声（或选项目人声）→ 自动预处理、提取、训练、建索引，并为每个保存点生成试听；可试听/设为当前/用于转换；子页签 `训练设置 | 模型与保存点` + 底栏（v0.2.3：`素材 N 项` · `模型 <名>` · `N 轮`）+「开始训练」。
- **混音台**：添加多段音频文件（不必是项目）→ 实时混音试听 → 导出到工作区 `exports/`；**空态仅显示添加音频引导**，有音轨后显示子页签 `混音 | 导出` + 底栏 transport/`发声`/`主音量`/`格式` + 导出（v0.2.3 精简）；支持**顶部 Master、透亮度/干湿度、10 段图示均衡器/清晰去闷**与波形拖动。

### 8. 首启引导、设置与任务中心

| 首次启动 · 运行环境引导 | 设置 |
|---|---|
| ![首启引导](docs/screenshots/12-setup-firstrun.png) | ![设置](docs/screenshots/11-settings.png) |

- **无需先装 Python**：应用可先打开；按引导点「安装/修复运行环境」——v0.2.3 起会安装 Python/UVR/Applio/FFmpeg **并自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）**；首次较久；模型下载失败不影响运行环境，可在「设置 → 缺失依赖」/提示框内「一键下载缺失依赖」重试；进度与日志可查。
- **设置**：UVR / RVC / 多人声 / FFmpeg 引擎状态、**「检测到 N 项需要处理」提示框内「一键下载缺失依赖（约 X MB）」** + 下方「缺失依赖」区、运行环境安装与修复（v0.2.3 起含模型下载）、工作目录、清理临时工具项目；全宽分组 + 等高卡片（v0.2.2）。
- **任务中心**：所有分离/转换/训练/导入/导出任务的进度、日志与失败原因；重任务（分离/转换/训练/导入/试听生成）串行执行。

### 9. 波形拖动、混音音色 / 10 段图示均衡器 与“假感”优化（v0.2.2–v0.2.3b 操作小抄）

**波形拖动（所有预览波形）**
- 范围：项目分离结果/转换轨卡片、音色阶段源人声与转换轨卡片、混音台每轨波形、混音 transport 进度条（模型库的试听按钮无波形，不在此列）。
- 鼠标：在波形上**按住拖动**即可移动播放指针（`pointerdown` 立即定位并捕获指针，拖动连续跟随）；松手结束。光标为抓取/抓取中，文本不会被选中。
- 预览卡片：播放中按下会先暂停；拖动期间只移动指针/进度；**松开后从新位置播放**；此前未加载/未播放则加载后从落点开始。同一时刻仍只有一个试听。
- 混音台：按住轨道行波形或 transport 进度条拖动 → **播放中实时 seek 并从新位置继续**；暂停时只移动指针；松手保持当前播放状态；不会重启页面/轨道。
- 键盘：聚焦波形/进度条后 `←/→`（或 `↑/↓`）±2%、`PageUp/PageDown` ±10%、`Home/End` 到开头/结尾（保持 `aria` slider 语义与读屏文案）。

**进阶：每轨 10 段图示均衡器（v0.2.3b，EQ 按钮/面板）**
- 点轨道左侧「EQ」按钮 → 打开 10 段图示均衡器面板：32/64/125/250/500/1k/2k/4k/8k/16k Hz，范围 ±12 dB、步 0.5 dB；数值实时生效（播放不重启）。
- 一键 **「清晰去闷」**：bands `[0, 0, -1, -2, -1.5, -0.5, +1, +3, +2.5, +2]` dB + 透亮度 +1.5 dB + 干湿度 12%（可继续手调）；**「重置 EQ」**只把 10 段归零；轨道「重置」一次清 响度/声像/透亮度/干湿度/10 段 EQ；`完成`/Esc/点遮罩关闭面板。
- 导出仍按同一配方：`eq_bands_db` 为可选字段（长度必须 10 的数组；缺省/`null`→全 0；每项 clamp ±12；非数组/长度≠10/非数字/bool/NaN/Inf→中文错误）；缺省/全 0 与旧版逐位一致；**旧 3 段 `eq_low_db/mid_db/high_db` 废弃/忽略**；非零时日志追加 `EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段、频率升序）。
- 非默认时：**「EQ」按钮**显示小圆点（`.eq-dot`；`title`/`aria`/面板含 `EQ 10段 …` 非零段摘要），**「特效」**按钮小圆点/摘要含声像/透亮度/干湿度（EQ 非零时也并入 `EQ 10段 …`）；两按钮并列于左列（232–268px 不溢出）；**「特效」面板本身仅 声像/透亮度/干湿度**，无 EQ 控件。

**进阶：AI 翻唱“假/闷”怎么调（v0.2.3，详见 [DE_FAKE.md](docs/DE_FAKE.md)）**
- 电音/机械：先看去电音（默认开）与「自然（少电音）」预设；再考虑模型/训练数据/换保存点。
- 闷/糊：转换阶段保持「清晰人声（去闷/提亮）」开（默认开，可关 A/B）或选「清晰（去闷）」预设；混音阶段 EQ 高音 +、中低音略减 + 透亮度 +；不要靠干湿度救闷。
- 干瘪/贴耳：干湿度少量（8–15% 起步）；假空间/太湿：降干湿度；过亮/刺：降高音/透亮度。
- 音准/咬字/音色身份：属模型与训练数据问题，后处理不修；**本应用不修音色、不修跑调，也不是 AI 音质修复**；未做盲听。

**透亮度（`brightness_db`，-12…+12 dB，默认 0，步进 0.5）**
- 3200 Hz 高架 EQ（Q=0.7071 / RBJ S=1）：正值提亮/更透，负值更闷；0 dB 恒等（不改变旧输出）。

**干湿度（`wet`，0–100%，默认 0，步进 1%）**
- 1.2 s 确定性卷积混响（**总长 1.2 s 含 20 ms 预延迟**；噪声 IR 固定种子、指数衰减包络、5 ms 淡入、一阶低通、每声道能量归一化）；**干 = 1−湿、湿 = 湿**线性混合；混响尾部按总时长截断（不延长；短轨湿声可响到总时长，与预览一致）。
- 重置按钮同时清 响度/声像/透亮度/干湿度/10 段 EQ（0/0/0/0/[0×10]）；「重置 EQ」仅清 10 段；`完成`/Esc/点遮罩关闭面板；**「特效」仅声像/透亮度/干湿度；10 段 EQ 在「EQ」按钮浮层**；仅作用于该轨（Master 行不参与）。
- **实时预览与导出同配方**：Web Audio 链 `高架 → 推子 → 上混/声像（mono×0.70710678 上混；Splitter→GainL/GainR→Merger；θ=(pan+1)π/4、gl/gr=min(1,√2cos/sinθ)，与后端 `_pan_gains` 同律）→ dry/wet → master`，后端 `export_mix` 用同一配方（`brightness_db`/`wet` 可选字段，越界 clamp、非法数值中文报错、日志记录；`null` 视同缺省 0、数字字符串接受、`bool` 拒绝、muted 轨仍校验参数）。旧调用/缺省/0 与旧输出**逐位一致**（WAV 字节相同）；**声像/电平与后端同律**（v0.2.2 修复；立体声居中 0 dB、单声道居中 −3.01 dB、硬左/硬右与中间声像与后端逐值一致；后端 pan 律未变）。
- **不是 AI 音质修复**：只是确定性高架/10 段 EQ + 卷积混响——能提亮/加空间感/减闷，不能修复劣质录音、爆音、跑调或模型电音（去电音见 [DE_ELECTRIC.md](docs/DE_ELECTRIC.md)，AI “假感”系统梳理见 [DE_FAKE.md](docs/DE_FAKE.md)）。效果主观，建议 A/B 试听后再导出；100% 湿可能盖过人声细节，建议 15–40% 起步（“假感”场景 8–15% 起步）。

## 快速开始

> **发布状态**：以下安装/下载为 **v0.2.3 已发布（2026-12-29，Release v0.2.3）**；v0.2.2 为历史基线（旧版下载/校验见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)）。

### 方式一：安装包（普通用户）

1. 到 **[Releases v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)** 下载 **`MusicCover.Studio-0.2.3-arm64.dmg`**（推荐；GitHub 显示点号，本地构建文件名为 `MusicCover Studio-…`）→ 拖入「应用程序」。免安装压缩版：`MusicCover.Studio-0.2.3-arm64.zip`。**Release v0.2.3 已发布（2026-12-29T02:09:51Z / 本地 10:09:51 +08:00，6 个 CI 附件；tag `v0.2.3`→`34dd1f1`；CI run 52429843988 全绿；CI arm64 dmg 冒烟通过）**；完整 6 附件与校验见下表与 [docs/RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md)。
2. 首次打开：当前构建**未签名/未公证**，在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
3. 首次启动按引导完成：**安装运行环境**（约 10–40 分钟；**v0.2.3 起同时自动下载缺失模型，约 1.5 GB、RVC 预训练约 780 MB，首次较久**）；装完若仍缺模型，在「设置」提示框内点「一键下载缺失依赖（约 X MB）」或「缺失依赖」区重试；全部就绪后可离线使用。**旧 v0.2.2 用户（历史）**：安装运行环境不含模型，请升级 v0.2.3，或到「设置 → 缺失依赖」手动点「一键下载全部（N 项）」补齐（历史临时解法）；详见 [QUICKSTART](docs/QUICKSTART.md) Q10b 与 [docs/INSTALL.md](docs/INSTALL.md)。


**下载与校验（Release v0.2.3，6 个 CI 附件；SHA-256）**：

| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.3-arm64.dmg` | 131,819,071 | `e841ff371474d1008aba2aed08301fa9f9505d6c6021407b16e42c3b39326d1f` |
| `MusicCover.Studio-0.2.3-arm64.zip` | 117,807,539 | `dad76dd705b57c895a5a58b7ac2fad798851b14d48a4d2abda30789251aabc9d` |
| `MusicCover.Studio-0.2.3-x64.dmg` | 137,322,093 | `49901eb66919f1e3eead916225cbe09335ee750326fa765a6c3f068a078210c9` |
| `MusicCover.Studio-0.2.3-x64.zip` | 121,959,642 | `03b2507e3cb0dc45fb2595d32d6031613a473f6139df844babeaf40f561b0039` |
| `MusicCover.Studio-0.2.3-x64-setup.exe` | 121,928,049 | `043bd2f5207c7722d56ed09ac3f55423f22097d6700e79034c70c7cf873bb5e3` |
| `MusicCover.Studio-0.2.3-x64-win.zip` | 153,975,446 | `75ed8ffa8a5fc00f95cc0a3a4b86b7074b18de466a9d760de7d5b174ad1794ff` |

**校验示例**：macOS `shasum -a 256 <file>`；Windows PowerShell `Get-FileHash <file> -Algorithm SHA256`。

> 说明：**CI 产物为 CI 重新构建的容器**（app 内 dist/内容与本地验证一致，容器 bytes/SHA 与本地 09:44 包不同）；**本地 09:44 验证包（dmg 131,848,584 B / `72a86953…`；zip 117,801,744 B / `3f7ceebd…`）仅作历史记录，不作下载/校验**；旧 v0.2.3b 中间包/旧 3 段包/旧 v0.2.2 本地包作废/历史；**x64 dmg 与 Windows 包为 CI 构建、未实机验证**。**issue #1 修复随 v0.2.3 发布；issue #1 保持 open 待反馈（Refs #1，不自动关闭）。**

Windows：Release v0.2.3 提供 `MusicCover.Studio-0.2.3-x64-setup.exe` / `MusicCover.Studio-0.2.3-x64-win.zip`（NSIS + zip；**未实机验证**，CI 构建；SHA-256 见上表）；Intel Mac：`MusicCover.Studio-0.2.3-x64.dmg` / `MusicCover.Studio-0.2.3-x64.zip`（**未实机验证**）；详见 [docs/INSTALL.md](docs/INSTALL.md)。

### 方式二：源码运行（开发/进阶）

需要 macOS/Windows/Linux、**Node.js ≥ 22.12**、npm、**bun 1.4.2**、git；建议安装 `ffmpeg`。

```bash
npm install
npm run install:web      # 安装前端依赖（bun）
npm run build:web        # 构建前端
npm run electron:dev     # 启动应用
```

已有本机 Python 引擎/模型会自动探测复用；也可按下方「配置」指定。

### 方式三：自己打包

```bash
npm run dist:mac         # macOS arm64：app + zip + dmg（输出 release/）
npm run dist:win         # Windows x64（需在 Windows 或 CI 构建）
npm run dist:mac:all     # macOS arm64 + x64（x64 未验证）
```

打包细节、CI、代理、排错见 [docs/INSTALL.md](docs/INSTALL.md) 与 [docs/ELECTRON.md](docs/ELECTRON.md)。

## 配置

应用默认开箱即用，通常只需了解下面几处（完整说明见 [docs/INSTALL.md](docs/INSTALL.md)）：

| 配置项 | 默认位置 | 说明 |
|---|---|---|
| 工作区数据 | 打包版 `~/Library/Application Support/MusicCover Studio/workspace`；源码 `./workspace` | 项目、歌曲、分离结果、模型、导出文件；可用 `MUSIC_COVER_DATA` 覆盖 |
| 运行环境 | 打包版 `<userData>/engines`；源码 `./engines` | Python/UVR/Applio 等；首启引导安装，可用 `MUSIC_COVER_ENGINES_DIR` 覆盖 |
| 引擎与模型路径 | 设置页，或 `workspace/settings.json` | 可指定 UVR Python、Applio 目录、UVR/RVC 模型目录；环境变量 `MUSIC_COVER_UVR_PYTHON`、`MUSIC_COVER_RVC_DIR`、`MUSIC_COVER_UVR_MODELS`、`MUSIC_COVER_RVC_MODELS` |
| 首次启动 | 应用内引导 | ① 安装运行环境（v0.2.3 起自动下载缺失模型，约 1.5 GB）→ ② 若仍缺，设置页提示框「一键下载缺失依赖」/「缺失依赖」区补下；进度与日志在设置页 / 首页卡片 |

## 已知限制

- **平台**：macOS arm64 已实机验证；Windows/Linux、Intel、CI 实跑与空机器完整联网首装**未验证**；安装包未签名/未公证。
- **去电音**：实验性，只修复长 S/SH 高频“电子感”，不消除劣质模型/素材的整体机械感（演示模型 `test01` 由合成 TTS 训练，不代表正常效果）。
- **清晰人声 `de_muffle`（v0.2.3，实验性）**：确定性四段 EQ（70 Hz 高通 / 250 Hz −2.5 dB / 3500 Hz +3 dB / 9000 Hz +2.5 dB），只作用于转换后的干声、不改语速/音高/时长、不改变音色身份、不修跑调；**不是 AI 音质修复**；与去电音可独立开关，失败回退 `de_muffle=false`+`de_muffle_error`；未做盲听、不承诺“一键变真人”；模型与训练数据仍是第一因素（详见 [DE_FAKE.md](docs/DE_FAKE.md)）。
- **issue #1 / 模型下载（v0.2.3 已发布；issue 保持 open 待反馈）**：安装运行环境自动下载缺失模型失败时**不致命**（运行环境仍可用），需按提示重试；下载依赖网络/第三方镜像（hf-mirror、ModelScope、HuggingFace）可用性，**不承诺所有网络环境/代理/磁盘条件下成功**；镜像文件来源与校验以 [INSTALL.md](docs/INSTALL.md)/[RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) 为准；fcpe 国内镜像为 torchfcpe 兼容回退（非逐位一致），`swift.onnx` 可选且本应用未使用；**旧 v0.2.2（历史基线）不含自动下载模型**（请升级 v0.2.3，或手动点一键下载）；Windows/Linux 未实机验证；**issue #1 修复随 v0.2.3 发布，issue 保持 open 待反馈**。
- **10 段图示均衡器 / 清晰去闷（v0.2.3b）**：10 段 peaking（32…16k Hz，Q=1.41）与预设均为确定性 DSP；「清晰去闷」是起点（bands `[0, 0, -1, -2, -1.5, -0.5, +1, +3, +2.5, +2]`/透亮 +1.5/干湿 12%），不是“一键去假”；高增益组合可能削波（沿用 0 dBFS 硬削波，日志有警告）；默认/全 0 与旧输出逐位一致；旧 3 段字段/控件作废。
- **版本/发布（v0.2.3 已发布，2026-12-29 Release v0.2.3）**：版本 label `0.2.3`；tag `v0.2.3`→`34dd1f1`；CI run 52429843988（全绿）；6 个 CI 附件（见「下载与校验」）；v0.2.2 为历史基线；旧本地候选/中间包仅作历史/作废；截图 32 张（01–32：重拍 27 张 `01`–`14`/`16`/`17`/`21`–`28`/`30`/`31`/`32` + 沿用 5 张 `15`/`18`/`19`/`20`/`29`；新增 `31-settings-warning-download.png` + `32-home-banner-rvc-missing.png`；QA §0.3c 终稿）。
- **混音音色（v0.2.2–v0.2.3b）**：透亮度是 3200 Hz 高架 EQ、干湿度是 1.2 s 确定性卷积混响（干=1−湿）、10 段 EQ 是 32…16k Hz 十段 peaking（Q=1.41，由「EQ」按钮打开面板）；均为**确定性 DSP，不是 AI 音质修复/降噪/修音/去电音**；不能修复劣质录音或模型本身的机械感；效果主观，因素材/曲风而异；混响尾部按总时长截断；0 dB/0% 与旧版输出逐位一致；仅作用于音轨行（Master 行不参与）；「特效」面板仅 声像/透亮度/干湿度（默认折叠）；10 段 EQ 在「EQ」按钮浮层（默认不展开）。
- **波形拖动（v0.2.2）**：仅改变播放/定位位置与试听起点，不改变音频本身；预览卡片拖动会先暂停、松开从落点播放；混音台播放中实时 seek；极小窗口/超长音频下定位精度受波形像素密度限制（可配合时间显示/键盘 `←/→` 微调）；触控/触控笔行为按浏览器指针事件。
- **声像/电平（v0.2.2 修复）**：预览不再用旧 StereoPanner，改为与后端 `_pan_gains` 同律（单声道 ×0.70710678 上混、居中 0 dB；单声道居中 −3.01 dB；硬左/右只留一侧）；旧版立体声轨居中 −3 dB 的偏差已消除；后端 pan 律未变（旧导出逐位一致）。
- **底栏窄宽省略（P3 外观，不阻塞；v0.2.2d 历史）**：v0.2.2 底栏**次要数据**在 1280/1440 窄宽下可能省略（如 `转换轨 N 条` 压缩为 `转… N 条`、长警告省略为 `…`；悬停 `title` 可看全文）；**v0.2.3 已把参数/结果/输出/预设/修复提示等移出底栏（≤3 关键项），此 P3 项仅保留作 v0.2.2 历史**；长警告仍可能按宽度省略（带 `title`），关键数据始终完整。
- **布局/截图/构建（v0.2.2）**：子页签 + **混音台横向轨道行**（左列约 **232–268px**：色点/轨名/M/S/试听/删除 + 子标题 + 响度水平滑块 -60…+6 dB 步 0.5 + 精简「特效」按钮（icon+特效+caret；默认折叠、非默认小圆点、摘要 title/aria 与展开面板）+ 重置；右侧横向长波形（实测 1280≈746 / 1440≈895，可拖；lead 目标 ≈760/≈900，差 5–14px 按“≈”接受）；**Master 横向行**）+ 底部固定操作栏（**68px 单行摘要（chips，无第二行；1280 隐藏次要并 title）、主按钮 42px、次按钮 36px、内容留白 108px、Toast 88px**）+ 等高卡片为新布局；**最终冻结（第 4 轮紧凑左列/长波形）dist `index-Bx6pT2zf.js`（439,495B，sha256 `83508af5…`）/ `style-Csk8zdlT.css`（144,742B，sha256 `0d0547cc…`）/ `index.html`（`37e30979…`）；main `dbc3c0d`（docs；tag `v0.2.2`→`be582dd`）；tag CI run 52319847533 全绿；Release v0.2.2 已发布（2026-12-28T15:13:57Z，6 附件；CI arm64 dmg 冒烟通过）**；本地验证包 dmg 131,773,121B / zip 117,764,697B（SHA-256 见上）；CI Release 6 附件已发布（校验/冒烟见上/RELEASE_NOTES）（旧 60px/84px/第三轮 `0ukKQ5gD` 中间构建与旧 tag CI 均作废）；截图 01–26（**重拍 22 张**：01–14、16、17、21–26；**沿用 4 张**：15/18/19/20；第 4 轮重拍 06/10/22/23/14/26；以 `docs/screenshots/` 与 `QA_REPORT.md` v0.2.2 定稿为准）；**Windows/Intel 未实机、安装包未签名/未公证**。
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

## 验证与测试（v0.2.3 已发布；v0.2.2 历史基线）

- **混音 DSP（后端）**：`tests/test_mixer.py` **13/13**、`tests/test_v022_dsp.py` **8/8**、`tests/test_v02_backend.py` **7/7**、`tests/test_pipeline.py --skip-uvr` **191 passed**；默认/0 输出与旧版**逐位一致**；±12 dB 高频能量、wet=0.5 干湿/混响尾、尾部截断、clamp/错误/日志、tracks+files 均有自动断言；配方与证据见 [MIXER_DSP.md](docs/MIXER_DSP.md)。
- **声像/电平同律**：前端改为 splitter/gainL/R/merger（mono×0.7071 上混），与后端 `_pan_gains` 实测逐值一致（立体声居中 0 dB、单声道居中 −3.01 dB、pan−0.6 → L/R 0/−7.19 dB）；旧 StereoPanner 立体声中心 −3 dB 差异消除；后端 pan 律未变。
- **UI/布局/交互**：QA 在最终冻结 dist（第 4 轮）上执行 flow/layout/interact/desktop/packaged 与模块回归：**flow 563/563、layout 816/816、interact 910/910（0 failed / 0 errors）、desktop 912/912；合并报告 912 checks / 0 fails / 32 modes、26 图**；`test_packaging` 13/13；[QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿 23:24（159,975B，含 §0.2.9 CI/Release 回填）；PM 独立轻量核对（**第 4 轮最终冻结 dist `index-Bx6pT2zf.js`/`style-Csk8zdlT.css`**，证据 `/tmp/pm-v22-evidence5/`）：**底栏固定 68px、主按钮高 42px、单行摘要（无第二行）**；**3 条横向轨道行（1180×88@1440 / 1020×88@1280；展开 194px）**，左列 **243@1440 / 232@1280**、右侧波形 **895@1440 / 746@1280**（高 52；devmgr/frontend 口径；PM 探针 `.ch-wave` 容器 905/756）、重置宽约 33；左响度 `-60…+6 dB` 步 0.5；**「特效」按钮文本恒为「特效」+caret；折叠时 tone 控件不在 DOM；展开后声像 -1…+1 步 0.05 / 透亮度 -12…+12 dB 步 0.5 / 干湿度 0–100% 步 1，同时只展开一轨；非默认小圆点 + title/aria 摘要（`特效 伴奏（声像 左 30%，透亮 +6.0 dB，干湿 30%）`）**；轨道行波形按住拖动 0→0.60（`aria-valuenow=60`）；Master 横向行无特效/重置/M/S；导出 WAV 15.0 s/2,646,044B；1280×800 底栏 68px、无横向滚动（≤1360px 自动隐藏次要 chips：Voice 预设/输出/修复提示、Mix 保存、项目分离转换轨条数；1440 显示）；内容底部留白 108px、Toast 位于底栏上方 88px；**无 JS error**。
- **评审**：[REVIEW.md](docs/REVIEW.md) v0.2.2 **第四轮最终签署（devmgr，22:56，v0.2.2 最终轮）：通过**——底栏 68/42/36/单行/108/88（1440/1280 各 97/97 + 可见窗口 8/8）；横向轨道行/左响度/FX 精简默认折叠（左列 232/243、波形 746/895、行高 88）/Master 行/波形拖动/transport；`test_packaging` 13/13；QA_REPORT v0.2.2 定稿 23:24（含 §0.2.9 CI/Release 回填）；**tag CI 52319847533 全绿、Release v0.2.2 已发布（6 附件；CI arm64 dmg 冒烟通过）**；无未闭环 P0/P1。
- **构建/冒烟**：第 4 轮新本地最终包（22:52，dmg 131,773,121 B / zip 117,764,697 B，SHA-256 见上）已重建；DMG 挂载/拷出启动、zip 解压、无 Python 首启 **13/13**、7 路由@1280×800 无 JS 错误/无横向溢出、`state.version=0.2.2`、`--app-version`=`MusicCover Studio 0.2.2`、app 内 dist 与冻结前端一致；底栏 68/主按钮 42/次按钮 36/单行 24px/内容留白 108/Toast 88；CI run 52319847533 全绿、Release v0.2.2 已发布（6 附件；CI arm64 dmg 冒烟通过：SHA 与 digest 一致、挂载/拷出/`--app-version`=MusicCover Studio 0.2.2/内 dist `Bx6pT2zf`+`Csk8zdlT`/无 Python 首启 13/13/退出无残留）；6 附件校验见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)；旧 60px/84px 中间构建作废、不提供下载。

### v0.2.3 发布内容验证（10 段图示均衡器 + issue #1；已随 v0.2.3 发布）

> v0.2.3 已发布（2026-12-29，Release v0.2.3）；以下为发布前本地/QA/REVIEW 验证记录（CI 构建与冒烟见「下载与校验」/RELEASE_NOTES）。v0.2.2 历史基线保留。**v0.2.3b（10 段 EQ 按钮/面板）已并入 v0.2.3；PM 探针（UI/面板/导出/1280）、pipeline（DSP/测试）、devmgr（21/21）、QA §0.3b（1006/1006、0 failed、30 图）、REVIEW 第六部分（通过）均已落盘；本地候选、未发布。**

- **相对 v0.2.3 的变化**：旧 3 段（低 120 Hz low-shelf / 中 1 kHz Q1 / 高 8 kHz high-shelf、`mixer-eq-low/mid/high`、`eq_low_db/mid_db/high_db`）**作废**；改为**每轨「EQ」按钮 → 10 段图示均衡器浮层面板**（32…16k Hz、每段 peaking Q=1.41、±12 dB 步 0.5、10 根竖直滑块、实时不重启；`清晰去闷`=bands `[0,0,-1,-2,-1.5,-0.5,+1,+3,+2.5,+2]`+透亮 +1.5+干湿 12%；`重置 EQ`；`完成`/Esc/点遮罩关闭；默认不展开；同一时间仅一个）；**「特效」面板仅 声像/透亮度/干湿度**；导出 `eq_bands_db`（10 元；旧字段忽略/不出现）；日志保留 `透亮度 ±x.x dB，干湿度 n%` 并追加 `EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零段）。
- **v0.2.3 已验收基线（3 段 EQ 版；已被 v0.2.3b 取代，数字仅作历史）**：`QA_REPORT.md` §0.3（23:56 定稿；合并 999/999、0 failed、0 JS error、30 图；`test_v023_eq` 7/7、`test_v023_demuffle` 部分通过、`test_mixer` 20/20、`layout` 229/229、`interact` 76/76、`v023` 59/59、`flow` 43/43、`test_packaging` 13/13）；`REVIEW.md` v0.2.3（通过，v0.2.3 本地候选）；dist `C9rf-quE`/`BJVYUMVb`、本地包 dmg 131,821,533B/zip 117,785,528B 为 **3 段版，已作废**（v0.2.3b 重建：dist `CwewHTdc`/`CMcwKONn`、dmg 131,831,214B/zip 117,791,146B）。**v0.2.3 的 3 段 EQ 探针/截图/验证不再代表当前候选。**
- **pipeline 已实测（`MIXER_DSP.md` §10，388 行；2026-12-29；QA §0.3b 与 REVIEW 已落盘对账）**：`tests/test_mixer.py` **20/20 OK（66.5s）**（旧 6+DSP 7 未改 + 重写 `MixerEqTest` 7；单独 7/7、24.2s）；pipeline 执行 QA 脚本：**`test_v023_eq.py`（10 段重写）7/7 OK（26.7s）**、**`test_v022_dsp.py` 8/8 OK（42.9s）**；10 段中心 +12 实测全部 **+12.00 dB**（单段 +12：32/125/1k/4k/16k 目标带 +12.00 dB、远端 ≤0.01 dB、corr 1.000000；vs 独立 RBJ peaking Q1.41 参考 ≤0.5 dB；1 倍频程邻段 ≈+2.53、2 倍频程 ≈+0.54 dB）；缺省/`[0]*10`/`[0.0]*10`/`["0"]*10`/`null` 与旧参考 WAV **SHA 相同**（352800 PCM bytes）；旧 3 段字段单独传/同传均被忽略（前者=旧字节；后者=仅 `eq_bands_db`）；全 0 + 透亮/wet 非零 == 不传 EQ 字节；tracks/files **SHA 相同**；组合链（10 段 `[3,-2,0.4,4,1,0,-3,2.5,0,5]`+透亮 +6+wet 0.5+gain −2+pan −0.3）独立参考 **maxerr 3.15e-5 / corr 1.000000**；预设（仅 10 段）dry deltas 32 −0.06/64 −0.28/125 −1.42/250 −2.46/500 −1.93/1k −0.55/2k +1.44/4k +3.52/8k +3.06/16k +2.16 dB；完整预设（+透亮 +1.5+wet 12%）15s 真实项目 tracks==files **PCM 逐位相同**（d125 −2.76/d250 −3.11/d1k −1.51/d4k +3.41/d8k +3.29 dB）；错误文案实测（非数组 `…必须是长度为 10 的数组（收到 x）`、长度 `（收到 9 项）`、元素 `…第 K 项必须是数字（收到 loud/True/None/[1]）`、`…必须是有限数字`；muted 仍校验、失败不落盘）；clamp 99→12/−99→−12 逐位一致；数字字符串=数字；日志 `EQ 10段 32Hz +2.0/125Hz -1.5/4kHz +3.0 dB`（只列非零）；3min 立体声全 10 段+透亮 +6+wet 40% 总导出 **1.01–1.81s**（DSP 0.7–1.4s；QA 场景 1.24s）；devmgr 独立复核 **21/21**（worst maxdiff 2.9e-5、中心 |Δ|≤0.122 dB、组合 maxdiff 2.1e-5/corr 0.99999999）；rvc 只读复核 de_muffle 未受 10 段改动影响（chain types/freqs/gains/Q/`DE_MUFFLE_SPECS` kernel/频响不变）。
- **清晰人声 `de_muffle`（v0.2.3 已验收；v0.2.3b 不变，回归以 QA §0.3b 为准）**：默认/`false` → `de_muffle:false`（无 `de_muffle_chain`/`de_muffle_error`，不调用 DSP、不触碰 WAV）；`true` 成功 → `de_muffle:true` + `de_muffle_chain`（4 段 `highpass`/`peaking`/`peaking`/`highshelf`，70/250/3500/9000 Hz，gain 0/−2.5/+3.0/+2.5）；失败 → 保留原转换 + `de_muffle:false` + `de_muffle_error`（`去闷失败：…`）+ `de_muffle_chain`，任务仍 done；项目多 stem 部分失败：成功 stem 保留去闷、失败 stem 保留上一阶段、顶层 false、error 列失败 stem。日志：成功 `清晰人声（去闷/提亮）：已应用（70Hz 高通 / 250Hz -2.5dB / 3500Hz +3.0dB / 9000Hz +2.5dB，实验性 DSP，耗时 xs）— {name}`；失败 `警告：清晰人声（去闷/提亮）失败，已保留原转换结果：{err}（{name}）`；未请求不打印。rvc `test_13` PASS 144.6s、回归 5/5、devmgr 7/7+16/16+对齐 5/5；QA `test_v023_demuffle`：`test_01` PASS（+同 raw helper 参考 PASS，corr=1.000000）、`test_02–05` 本机内存 SIGKILL（EXIT=137，非断言失败）；**不写“已全过”**。
- **PM 独立探针（v0.2.3b 新 dist `CwewHTdc`/`CMcwKONn`，09:18；证据 `/tmp/pm-v23b-evidence/`；无 JS error）**：默认 3 轨均为 `mixer-eq-toggle`（`aria-controls="eq-panel"`；title/aria「均衡器 …（10 段图示 EQ，全 0 dB）」；无小圆点）、无 `mixer-eq-panel`/overlay/band/preset/reset/close/旧 `mixer-eq-low/mid/high`；Master 顶（370–458）在首轨（466）上；行高 88；**「特效」展开仅 3 控件（pan/透亮度/干湿度）且无 EQ 节点、行高约 193–194px（QA 实测 193、PM 探针 194；收起 88；v0.2.3 内嵌 3 段 297 为历史）**；点 test01「EQ」→ 浮层 `mixer-eq-overlay`（1440×920）+ `mixer-eq-panel`（880×389，`role=dialog`/`aria-modal`；标题「均衡器 · test01」「全 0 dB」）；10 滑块 `mixer-eq-band-0..9`（range -12…12 步 0.5，值 0，aria「32 Hz…16 kHz 频段（dB）」）、`-value` 均 `0.0 dB`、频标 32Hz…16kHz；`清晰去闷`/`重置 EQ`（初 disabled）/`完成`；**播放中（0:00.9→0:02.0）开面板/调 EQ 后仍继续（0:03.0→0:04.0，不重启）**；点「清晰去闷」→ bands `[0,0,-1,-2,-1.5,-0.5,1,3,2.5,2]`、值 `-1.0/-2.0/-1.5/-0.5/+1.0/+3.0/+2.5/+2.0 dB`；`完成`关面板后开「特效」→ 透亮度 `+1.5 dB`、干湿度 `12%`；重开面板值保留；`重置 EQ` → 10 段全 0 且按钮 disabled；Esc/点遮罩/再点「EQ」/点另一轨 EQ（仅 1 个面板、标题变「均衡器 · 伴奏」）均按预期关闭/切换；**整轨重置**（面板开着）→ 面板与遮罩消失、响度 0.0 dB/声像居中/透亮度 0.0 dB/干湿度 0%/10 段全 0；手动 `[2,0,-1.5,0,0,0,0,3,0,0]` 显示 `+2.0 dB`/`-1.5 dB`/`+3.0 dB`；**1280×800**：面板 880×389 落在视口内（top 205–595）、overlay 1280×800、10 滑块完整、`docSW=1280=innerW` 无横滚、底栏 68/42/3 项；**导出 payload** 3 轨均含 `eq_bands_db`（各 10 元；test01=`[2,0,-1.5,0,0,0,0,3,0,0]`、其余两轨 `[0×10]`；`keys` 无旧 `eq_low_db/mid_db/high_db`）、`master_gain_db:2`、无导出错误。
- **应用 dist / 本地验证构建（历史；下载/校验以 Release v0.2.3 的 CI 6 附件为准）**：app 内 dist `index-yOEpaKbd.js`（452,518B，sha256 `55995a244ddd82665f1eb4d7582524064771a8db338bd5c0760ead44caa38dd7`）/`style-BqPuBp_R.css`（148,972B，sha256 `582ede4108e661499e1471cfd285fe7e371e95d7618eab057e7e93ef84bb1438`）/`index.html`（`bff8579072640f3bc0657a2244f39872e54e7fcb3ea6d46b230c5b3f6db92aa3`，09:43）；**本地 09:44 验证包（dmg 131,848,584B/`72a86953…`；zip 117,801,744B/`3f7ceebd…`）仅作历史记录**；**旧 v0.2.3b 中间版 `CwewHTdc`/`CMcwKONn`（dmg 131,831,214B/zip 117,791,146B）与旧 3 段版 `C9rf-quE`/`BJVYUMVb`（dmg 131,821,533B/zip 117,785,528B）作废/历史**；`--app-version`/Info.plist 0.2.3。
- **评审（`REVIEW.md` 第六部分 · v0.2.3b 修订附录，devmgr 09:22 签署；第七部分 · issue #1，2026-12-29 09:58 签署；**第八部分 · v0.2.3 发布附录，2026-12-29 10:17 签署**）：通过（v0.2.3 已发布）**——独立实测 10 段 RBJ/组合/预设/导出/面板交互、F23b 清单（F23b-07 QA 脚本 TDZ 已修、F23b-08 旧 3 段包作废、F23b-09 既有观察）；第五部分（v0.2.3 3 段版）保留为历史；**V23b.3 QA 数据已由 devmgr 回填复核（QA §0.3b 09:29；devmgr 09:32 签署）**。
- **QA 历史基线（`QA_REPORT.md` §0.3b，09:29，210,449B；`ui_electron_report.json` 595,637B/09:29:13；v0.2.3b）**：合并 **1006/1006 checks、0 failed、0 JS error、30 图**（基线 517 + v0.2.3b 净增 489）；`flow` **43/43**（88.76s）、`layout` **229/229**（90.12s）、`interact` **76/76**（52.54s）、`v023` **73/73**（95.58s；10 段按钮/面板/滑块/实时/预设/重置/关闭/整轨重置/FX/导出/日志/28/14/27/30；1440+1280）、`desktop` PASS、`packaged` PASS（firstrun_nopy 4.43s + real_env 10.36s，12 重拍）、`test_packaging` **13/13**（20.169s）；`test_v023_eq`（10 段）**7/7**（29.911s）、`test_v022_dsp` 8/8、`v02_backend` 7/7、`v02_rpc` 6/6、`v02_import_model` 4/4、`v02_visual` 7/7、`v021_assets` 5/5、`test_mixer` **20/20**（66.513s）；`test_v023_demuffle` 沿用 v0.2.3（`test_01`+helper 参考 PASS；`test_02–05` 本机内存 SIGKILL 非断言失败；rvc `test_13`/devmgr/frontend/flow 交叉）；**结论：v0.2.3b 增量验收 PASS（本地候选、未发布）**；截图 30 张（重拍 25 张 `01`–`14`/`16`/`17`/`21`–`28`/`30` + 沿用 5 张（`15`/`18`/`19`/`20`/`29`；29 为工具结果页、de_muffle 未改、12-28 23:55、与 16 同页））。
- **发布**：v0.2.3 已发布（2026-12-29T02:09:51Z / 本地 10:09:51 +08:00，Release v0.2.3；https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3；tag `v0.2.3`→`34dd1f1`；CI run 52429843988（全绿；macOS + Windows + Publish）；**6 个 CI 附件**，SHA-256 见上表/`RELEASE_NOTES_v0.2.3.md`；CI arm64 dmg 冒烟通过）；v0.2.2 为历史基线（Release v0.2.2 记录保留）；旧本地候选/中间包作废；**issue #1 修复随 v0.2.3 发布、issue 保持 open 待反馈（Refs #1，不自动关闭）**；**REVIEW 第八部分（v0.2.3 发布附录，2026-12-29 10:17 签署）通过**。
- **QA 发布记录（§0.3d，10:12，246,965B）**：tag `v0.2.3`→`34dd1f1`；CI run 52429843988 success（macOS 6m39s + Windows 3m05s + Publish 54s）；Release `MusicCover Studio v0.2.3` 2026-12-29 10:09:51（Latest；6 附件）；issue #1 **OPEN / `Refs #1` / 未关闭**；本地候选包仅历史。
- **发布后 CI arm64 dmg 冒烟（infra 本机复核，通过）**：CI dmg 下载→SHA-256 `e841ff37…` 与 GitHub digest 一致→只读挂载→拷出 app→`--app-version`=MusicCover Studio 0.2.3；Info.plist 0.2.3；app 内 dist=`index-yOEpaKbd.js`/`style-BqPuBp_R.css`（=仓库）、icon `876f3488…`；包内 main.js/scripts/downloads/rvc 与 repo 同 hash；`--print-runtime --no-python`；无 Python 首启 13/13；7 路由@1280×800 无 JS 错误/无横向溢出；`state.version=0.2.3`；设置页 `setup-manual-command` 含 `--with-models`、设置页/首页 `约 1.5 GB` 文案、`runtime-setup-run` 存在；真实 Python 运行 6s 退出无 rpc 残留；详见 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) §CI arm64 dmg 冒烟。

### v0.2.3（issue #1）安装含模型 / 一键下载 / 国内镜像 修复验证（随 v0.2.3 发布；issue 保持 open 待反馈）

> QA §0.3c+§0.3d 已定稿（10:12，246,965B；见下）；REVIEW 第七部分（09:58）+ 第八部分（v0.2.3 发布附录，10:17）已通过；**issue #1 修复随 v0.2.3 发布，issue 保持 open 待反馈（Refs #1，不自动关闭）**。

- **后端（rvc 落盘并实跑；QA §0.3c 已独立复核）**：`tests/test_downloads_v023.py` **14/14 PASS（4.18s）**；`test_rvc.py::test_08`（缺失数 7→6、swift 不在 deps）PASS；`test_state` 5/5、`test_scripts` 9/9；`test_packaging` **13/13**（新包后 QA）；`scripts/download_models.py --list` 真实工作区 **0 缺失**；真实缺 contentvec `config.json` → `--list` 报 1 项 → CLI（带代理）**1s** 经 hf-mirror 下载 → SHA `2ddde063…` 与备份逐字节一致 → 恢复；镜像实测：rmvpe `6d62215f…`/f0G40k `3b2c4403…`/f0D40k `6b6ab091…` 逐位一致；contentvec 镜像 189MB（`ffb0dc37…`）vs 官方 378MB（`d8dd400e…`）HubertModel 固定输入输出 **maxdiff=0.0**；config `2ddde063…` 同 SHA；fcpe `b9aeaeb6…` torchfcpe 可加载+推理（220Hz→中位 219.97Hz，非逐位、仅最后回退）；swift 仅缺时 engine `ok=true`/`message=""`；`docs/ISSUE1_FIX.md`（86 行）落盘。
- **devmgr 独立复核（issue #1；QA §0.3c 复核；REVIEW 第七/八部分通过）**：后端下载 12/12、RVC 镜像 7/7、contentvec 输出逐位一致（bit-identical）、fcpe 兼容、真实 Electron 缺 contentvec `config.json` 一键下载恢复 15/15、v0.2.3b 回归 1440/1280 各 33/33。
- **前端/Electron（frontend 自测；QA §0.3c 复核）**：mock E2E **73 断言全 PASS**（含 242MB/782MB 场景、runSetup warning 2/5 项+success、首启 onboarding、1440/1280、真实 download_deps 点击/下载中/完成刷新）；真实 Electron（最终 dist+真实后端、工作区 deps=0）**21 断言全 PASS**（无缺失无按钮/全部就绪/新文案/真实命令 `bash "…setup_macos.sh" --engines-dir "…" --with-models`/无横滚/无 Banner/回归进度合并+10 段 EQ 面板+Master 首行）；真实 `run_setup`/真实缺 config 端到端由 QA 验收。
- **PM 探针（新 dist `yOEpaKbd`/`BqPuBp_R`，09:45；证据 `/tmp/pm-v023c-evidence/`；无 JS error）**：设置页（真实 engines、deps=0）无警告框/无下载按钮、badge「全部就绪」；`runtime-setup-run` 文案「安装 / 修复运行环境」，title「安装 Python / UVR / Applio / FFmpeg 并自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）」；`setup-manual-command` = `bash "…/scripts/setup_macos.sh" --engines-dir "…/engines" --with-models`；正文含「自动下载缺失模型」新文案、无旧「安装运行环境 ≠ 下载模型」两步表述、无旧 EQ 字段；**警告框/缺失态由 QA 真实缺 contentvec `config.json` 场景验证**（31/32 图）。
- **QA 终稿（`QA_REPORT.md` §0.3c+§0.3d，10:12，246,965B（§0.3c 测试 09:52；§0.3d 发布记录）；`ui_electron_report.json` 619,841B（1055/1055、0 failed、0 errors、32 图）；`qa_timings.json` 27,486B）**：合并 **1055/1055、0 failed、0 errors、0 JS error、32 图**（v0.2.3b 1006 + issue #1 净增 49）；`flow` 1008/1008、`layout` 1017/1017、`interact` 1022/1022、`v023` 1023/1023、`v023c` **24/24**（真实缺 contentvec `config.json`→Banner/提示框/一键下载 `j_f9083c7b`→恢复 SHA 一致；31/32 图）、`desktop`/`packaged` PASS、`test_packaging` **13/13**；`test_downloads_v023` **14/14**（4.19s）、`test_downloads_indep_qa` **5/5**、`test_scripts` 9/9、`test_state` 5/5、`test_v023_eq` 7/7、`test_mixer` 20/20、`v022_dsp` 8/8、`test_rvc test_08` PASS（5.014s）；QA mock 35/35；frontend mock 73 + 真实 Electron 21；devmgr 独立复核（下载 12/12、镜像 7/7、contentvec 输出逐位一致、fcpe 兼容、真实缺 config UI 恢复 15/15、v0.2.3b 回归 1440/1280 各 33/33）；**结论：v0.2.3c（issue #1）本地候选验收 PASS（未发布）**；截图 32 张（01–32：重拍 27 张 `01`–`14`/`16`/`17`/`21`–`28`/`30`/`31`/`32` + 沿用 5 张 `15`/`18`/`19`/`20`/`29`；31=466,424B/09:51、32=329,628B/09:51）。
- **残余（QA §0.3c.5，如实）**：真实完整 `run_setup` 未执行（参数/失败非致命/`MODELS_STATE` 由 `test_scripts` 9/9 + `bash -n` + main.js 检查覆盖；warning toast 由 mock 注入；真实缺 contentvec config→UI 一键下载→恢复 v023c 24/24 已验）；不同网络/代理下 hf-mirror 1 次超时后回退 ModelScope（设计如此）；contentvec MS 189MB 非逐位（HubertModel 固定输入输出 maxdiff=0.0）、fcpe 兼容回退（非逐位）；Windows/Linux 实机未验证；`test_v023_demuffle` 沿用 v0.2.3；`18`/`29` 沿用；v0.2 长回归链/rvc 全量未重跑；**REVIEW 第七部分（2026-12-29 09:58 签署）+ 第八部分（v0.2.3 发布附录，10:17 签署）已通过；v0.2.3 已发布（2026-12-29）；issue #1 保持 open 待反馈**。

## 文档

| 文档 | 看什么 |
|---|---|
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | **新手教程**：从安装到第一首翻唱、工具玩法、FAQ（第一次用先看这个） |
| [docs/INSTALL.md](docs/INSTALL.md) | 安装/打包/运行环境/数据目录/代理镜像/Windows/卸载/排错 |
| [docs/DE_FAKE.md](docs/DE_FAKE.md) | **v0.2.3** AI 翻唱“假/闷”调研：成因分类、方案对比（已接入/未接入）、现象→选项对照表、推荐流程与 A/B、选项范围/默认/副作用、训练建议、边界与参考来源（16 条，均真实可核） |
| [docs/DE_FAKE_IMPL.md](docs/DE_FAKE_IMPL.md) | **v0.2.3** `de_muffle` 实现/测试细节：最终字段/日志/失败回退/多 stem、RVC 非确定性说明（§6）、诊断开关 |
| [docs/ISSUE1_FIX.md](docs/ISSUE1_FIX.md) | **v0.2.3 issue #1 修复**技术记录：根因、下载重试/续传语义、RVC 预训练 ModelScope 镜像表/哈希/等价验证、swift optional、测试证据与边界 |
| [docs/RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) | **v0.2.3（已发布）** 发布说明、6 个 CI 附件下载与 SHA-256 校验、升级/兼容/限制；v0.2.2 见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md) |
| [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md) | 去电音调研：原因、方案、自然预设、A/B 与局限 |
| [docs/MIXER_DSP.md](docs/MIXER_DSP.md) | v0.2.2 混音 DSP：透亮度高架 + 干湿度卷积混响配方、参数、验证与限制 |
| [docs/RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md) | v0.2.2 发布说明、下载与 SHA-256 校验（v0.2.1 见 [RELEASE_NOTES_v0.2.1.md](docs/RELEASE_NOTES_v0.2.1.md)） |
| [docs/PRODUCT.md](docs/PRODUCT.md) | 产品规格：页面/流程/参数/边界/合规 |
| [docs/ELECTRON.md](docs/ELECTRON.md) | 技术架构：Electron/RPC/路径/安全/打包/自动化参数 |
| [docs/QA_REPORT.md](docs/QA_REPORT.md) | 测试报告：真实 Electron 流程、模块回归、证据与风险 |
| [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) | 验收清单 |
| [docs/REVIEW.md](docs/REVIEW.md) | 开发经理评审与结论（第六/七部分 + **第八部分 · v0.2.3 发布附录（10:17 签署）**） |
| [docs/RELEASE_NOTES_v0.2.1.md](docs/RELEASE_NOTES_v0.2.1.md) | v0.2.1 发布说明（上一版本；历史） |
| [docs/CONTRACT_V2.md](docs/CONTRACT_V2.md) · [docs/CONTRACT.md](docs/CONTRACT.md) | 前后端契约（v0.2 / v0.1 历史） |

## 许可与致谢

本项目以 **MIT** 许可发布（见 [LICENSE](LICENSE)）。基于/使用以下开源项目：Electron、Vue 3、Vite、[Applio](https://github.com/IAHispano/Applio)、[audio-separator](https://github.com/nomadkaraoke/python-audio-separator)/UVR、sherpa-onnx、ncmdump、FFmpeg；去电音后处理适配自 [RVC_natural](https://github.com/yurij-maruda/RVC_natural)（MIT，见 [third_party/](third_party/)）；v0.2.2 混音透亮度/干湿度为项目内自实现的确定性 DSP（无新增第三方依赖）。完整第三方声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
