# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证）· Windows 10/11 构建配置已提供（未实机验证）· **v0.2.2（已发布）** · **v0.2.3（本地候选，未发布）** · [MIT License](LICENSE) · [Releases 下载（v0.2.2）](https://github.com/Naiteiy/music-cover/releases/latest)

**快速导航**：[能做什么](#能做什么) · [界面与功能](#界面与功能) · [快速开始](#快速开始) · [配置](#配置) · [已知限制](#已知限制) · [文档](#文档)

## v0.2.3 新变化（本地候选，未发布）

> 本轮只做**本地实现、构建与验证**：**不 push / 不 tag / 不发 Release**，GitHub 与 Release 保持 **v0.2.2**；版本 label 为 `0.2.3`（本地候选，未发布、不提供下载）。用户反馈五件事：项目进度重复、主音量在最底下、分轨缺 EQ、AI 翻唱“假/闷”、底栏信息略多。

- **项目进度合并为一条可点击的阶段进度**：删除下方三卡阶段切换，只保留顶部进度条并升级为阶段导航——`导入（· 已完成，done 勾，不可点）→ 分离（· N 条音轨/待分离）→ 音色（可选；· N 条转换轨/可转换/需先分离）→ 混音（· 待导出/已导出/需先分离）`；保留**连接线**（已完成高亮/未完成灰色）、**状态**（done 勾 / 当前高亮 / 待办序号）与**阶段名+摘要**；点 分离/音色/混音 节点即可切阶段（`aria-current="step"`、`aria-label`、`data-testid="stage-step-import|separate|voice|mixer"`）；**任务运行中仍可切换阶段（后台继续）**；音色 0 条转换轨仍可点；混音无分轨也可点（显示空态）；内容区仍只渲染当前阶段（`stage-content`），子页签/底栏不变；下方三卡 `.pd-tabs` 已删除。
- **混音台 Master/主音量上移到顶部**：顶部 Master 条（色点 + Master +「主音量」水平滑块 `-60…+6 dB` 步 0.5 + dB 值 + 导出摘要；`master-row`/`master-volume` 保留，**无 FX/M/S/删除**），轨道行在其下方依次排列；**底部不再重复 Master 行**；底栏 transport/导出不变。
- **每轨「高级 EQ」**（在「特效」折叠面板内，随特效展开；3 段 RBJ biquad，**±12 dB、步 0.5**）：低音 **120 Hz low-shelf**、中音 **1 kHz peaking（Q=1.0）**、高音 **8 kHz high-shelf**（`mixer-eq-low/mid/high`，含 `-value` 数值）；一键 **「清晰去闷」**（低 **-1.0 dB** / 中 **-2.0 dB** / 高 **+3.0 dB**、透亮度 **+1.5 dB**、干湿度 **12%**；可继续手调；`mixer-eq-preset`）与 **EQ 重置**（`mixer-eq-reset`，仅 EQ 归零）；「重置」仍一次清 响度/声像/透亮度/干湿度/EQ。DSP 顺序 `EQ 低→中→高 → 透亮度(3200 Hz) → 增益 → 声像 → 干湿 → 汇总 → Master`；**展开「特效」（含高级 EQ）行高约 297px**（v0.2.2 仅声像/透亮/干湿时约 194px；1440/1280 同）；**默认/全 0 与旧输出逐位一致**；导出新增可选 `eq_low_db`/`eq_mid_db`/`eq_high_db`（clamp ±12、默认 0，缺省/0 逐位一致）；非零 EQ 日志追加 `EQ 低 +x.x/中 +x.x/高 +x.x dB`；非默认时 FX 圆点与摘要包含 EQ。
- **底栏精简**：各页摘要压缩为 **≤3 个关键项**（文本+`·`分隔，仅阻塞/警告用轻量 chip；主操作与 transport 保留）：Voice=`源 N 条/未选择` · `音色 <模型> · <保存点>` · `去电音 开/关`（同一项含 `清晰人声 开/关`）；Mix=transport + `发声 N/M`（如 `发声 2/3`；独奏时另显 `独奏 N 轨`） · `主音量 ±x.x dB` · `格式 WAV/MP3`；新建=`原唱` · `项目` · `自动分离 开/关`；分离台/项目分离=`选项 …` · `已有 N 条分轨` · `临时项目`/`正式项目`；训练=`素材 N 项` · `模型 <名>` · `N 轮`；参数/结果数/输出位置/预设/修复提示/音色摘要/保存位置等不再放底栏；底栏仍 **68px 单行、主按钮 42px、次按钮 36px**、内容留白 108px、Toast 88px。
- **AI 翻唱“假/闷”优化（确定性 DSP，不是 AI 音质修复）**：新增 **「清晰人声（去闷/提亮，实验性）」`de_muffle`**（UI 默认勾选、可关 A/B；`convert`/`convert_file` 可选 `de_muffle?: bool`，默认 `false`）：高通透 **70 Hz**（highpass Q0.707）→ 去浑浊 **250 Hz -2.5 dB**（peaking Q1.0）→ 临场感 **3500 Hz +3.0 dB**（peaking Q0.9）→ 空气感 **9000 Hz +2.5 dB**（high-shelf S=1）；只作用于转换后的干声，**不改语速/音高/时长**，在 `de_electric` 之后执行；失败会保留转换结果并回填 `de_muffle=false`+`de_muffle_error`+日志警告（结果/日志显示「清晰人声（去闷/提亮）：已应用（…）」/「已关闭（A/B 对比）」/「清晰人声（去闷/提亮）失败，已保留转换结果：…」）。转换预设保留 **「自然（少电音）」**（protect 0.33 / index 0.5 / rmvpe / 原调 / 去电音开 / 清晰人声关），新增 **「清晰（去闷）」**（protect 0.33 / index 0.6 / rmvpe / 原调 / 去电音开 / 清晰人声开）；混音阶段用 **高级 EQ +「清晰去闷」预设 + 透亮度/干湿度（少量 8–15% 起步）**。成因、逐项排查表、推荐流程、训练建议与边界见 **[docs/DE_FAKE.md](docs/DE_FAKE.md)**（§2 成因分类、§4 现象→原因→选项对照表、§5 推荐流程与 A/B、§6 选项范围/默认/副作用、§8 边界与诚实声明）：模型与训练数据仍是第一因素；后处理只改善听感，**不修音色身份、不修跑调、不修复劣质素材、不是 AI 音质修复**；未做盲听，不承诺“一键变真人”。

> **本地候选构建（仅本地验证，不发布/不提供下载）**：冻结 dist `index-C9rf-quE.js`（447,235B，sha256 `644e4f0d…`）/`style-BJVYUMVb.css`（143,734B，`aaecdf11…`）/`index.html`（`ab789826…`）；本地候选包 dmg **131,821,533 B**（sha256 `81d0926651726a2b6ae916e38ac76dc91a34f7962cd7187e9d501d2f961dab21`）/ zip **117,785,528 B**（sha256 `879e34f0aed19605744203e70fcab9761472496d2f5b17fefaaf2efb38136a4c`），app 内 dist 同 hash，`--app-version`=`MusicCover Studio 0.2.3`、Info.plist 0.2.3（23:39–23:41 构建；详见 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md)）。**未 push/tag/Release、无 CI/下载**；已发布版与下载仍为 [v0.2.2](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.2)。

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
- **AI 翻唱“假/闷”优化（v0.2.3）**：`de_muffle` 清晰人声（70 Hz 高通/250 Hz −2.5 dB/3500 Hz +3 dB/9000 Hz +2.5 dB）、自然/清晰预设、混音高级 EQ+「清晰去闷」预设、透亮度与少量干湿；**确定性后处理，非 AI 修复/修音**，详见 [docs/DE_FAKE.md](docs/DE_FAKE.md)。
- **Logic 风格混音台（v0.2.2 横向轨道行 → v0.2.3 顶部 Master + 高级 EQ）**：每轨一行——**左侧响度水平滑块（-60…+6 dB 步 0.5）+ 「特效」下拉（默认折叠、不默认展开）**；行内轨名/音色名、M/S、试听、波形、重置等；**Master/主音量条移到轨道列表顶部**（v0.2.3）；Web Audio 实时试听；**「特效」展开后含 声像 / 透亮度（-12…+12 dB 高架）/ 干湿度（0–100% 卷积混响）/ 高级 EQ（低 120 Hz、中 1 kHz、高 8 kHz，±12 dB 步 0.5）+「清晰去闷」预设**；**波形/transport 可按住拖动定位**；导出 WAV（44.1k/16-bit/立体声）或 MP3（320k）。
- **波形可拖动（v0.2.2）**：所有预览波形（分轨/转换轨/源人声/混音通道/transport）支持鼠标按住拖动进度指针；预览卡片拖动时先暂停、松开从落点播放；混音台播放中实时 seek；键盘 `←/→/Home/End` 同样可用。
- **清晰布局（v0.2.2 → v0.2.3）**：项目页**单一可点击阶段进度条**（导入→分离→音色→混音，v0.2.3，下方重复三卡已删除）+ 子页签一次只展示一件事 + 底部固定操作栏（**68px 单行、主按钮 42px、次按钮 36px**；v0.2.3 摘要精简为每页 **≤3 个关键摘要**；不遮挡内容/不压 Toast）+ 等高卡片，1280×800 与 1440×920 均无横向滚动、主操作始终可见。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。转换轨直接以**音色名**（模型名）显示，一眼分清。

## 界面与功能

> 以下为真实 Electron 截图；v0.2.2 最终截图 **01–26** 在 [docs/screenshots/](docs/screenshots/)。
>
> **v0.2.2 截图说明**：**重拍** `01`–`14`、`16`、`17`、`21`–`26`（`22`–`26` 为新增；第 4 轮按紧凑左列/长波形重拍 `06`/`10`/`22`/`23`/`14`/`26` 等）：`06`=横向轨道行默认折叠、`22`=展开「特效」（声像/透亮度/干湿度）+设值+播放中、`10`=工具混音默认折叠、`23`=轨道波形拖动、`24`=子页签+68px 单行底栏、`25`=音色子页签、`26`=1280×800 音色页；`15`/`18`–`20` 沿用 v0.2.1 的环境/图标/应用名图。最终清单以 `docs/screenshots/` 与 [QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿为准；截图均取自真实 Electron 运行（最终包）。**v0.2.3 本地候选截图（共 30 张 `01`–`30`）**：**重拍 22 张**（`01`–`14`、`16`、`17`、`21`–`30`；**新增 `27`–`30`**：`27-project-progress-merged`（单一进度合并）、`28-mixer-master-eq`（Master 置顶+高级 EQ+「清晰去闷」）、`29-tool-voice-demuffle`（清晰人声/预设/结果）、`30-voice-bottom-slim`（Voice 底栏精简））+ **沿用 4 张**（`15`/`18`/`19`/`20`）；最终清单/数字以 `QA_REPORT.md` §0.3 与 `docs/screenshots/` 为准。**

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
- **横向轨道行（每轨一行）**：**左控制列约 232–268px**（实测 1280=232 / 1440=243；`clamp(232px,21%,268px)`）——色点+轨名/kind/子标题、M/S、试听、删除、**响度水平滑块（-60…+6 dB 步 0.5）**、**精简「特效」按钮（icon+「特效」+caret；默认折叠；非默认小圆点，摘要放 `title`/`aria` 如「特效 伴奏（声像 左 30%，透亮 +6.0 dB，干湿 30%）」与展开面板）**、紧凑重置（宽约 33px）；**右侧横向长波形（高 52px；实测 1280≈746 / 1440≈895，可拖；lead 目标 ≈760/≈900，差 5–14px 按“≈”接受）**；**Master 横向行**（主音量/导出摘要，无特效/重置/M/S）。展开「特效」后可调**声像 -1…+1 步 0.05 / 透亮度 / 干湿度**（数值/aria 明确；同一时间只展开一轨）；折叠时保留当前设置。
- **透亮度**（`-12…+12 dB`，默认 0，步进 0.5 dB）：3200 Hz 高架 EQ——正值更亮/更透，负值更闷。**干湿度**（`0–100%`，默认 0，步进 1%）：1.2 s 确定性卷积混响的干湿比（干=1−湿、湿=湿）；0% 为全干，100% 为全湿。二者在每轨左侧**「特效」下拉**中展开调节（**默认折叠不展示**；展开后显示数值与明确 `aria-label`）。**重置**同时还原音量/声像/透亮度/干湿度（v0.2.3 起还含 EQ）为 0/0/0/0/0。
- **高级 EQ（v0.2.3，在「特效」面板内）**：低音 120 Hz low-shelf、中音 1 kHz peaking Q=1.0、高音 8 kHz high-shelf，均 ±12 dB 步 0.5；一键 **「清晰去闷」**（低 −1.0 / 中 −2.0 / 高 +3.0 dB、透亮度 +1.5 dB、干湿度 12%）与 **EQ 重置**；DSP 顺序 `EQ 低→中→高 → 透亮度 → 增益 → 声像 → 干湿 → Master`，默认/全 0 与旧输出逐位一致；导出字段 `eq_low_db/eq_mid_db/eq_high_db`（可选，clamp ±12、默认 0）；日志追加 `EQ 低 +x.x/中 +x.x/高 +x.x dB`。**“假感”排查表**见 [DE_FAKE.md](docs/DE_FAKE.md)（电音→去电音/自然预设；闷→清晰人声/EQ 高音+透亮度/减中低；干瘪→少量干湿 8–15%；过亮/刺→降高音/透亮度；机械→模型素材/训练数据/换保存点；假空间→干湿；音准咬字→模型与训练）。
- 实时预览与导出使用**同一 DSP 配方**（v0.2.3：`EQ 低/中/高 → 透亮度 → 增益/声像 → 干湿混合`；**声像/电平律前后端同律**：v0.2.2 起用 splitter/gainL/R/merger 与后端 `_pan_gains` 一致，旧 StereoPanner 立体声中心 −3 dB 差异已消除），混响尾部按总时长截断、不改变导出时长；导出 WAV/MP3 时把 `brightness_db`、`wet`（v0.2.3 起还含 `eq_low_db`/`eq_mid_db`/`eq_high_db`）一并写入（缺省/0 与旧版逐位一致）。**这是确定性 DSP，不是 AI 音质修复**；效果因素材而异，以主观试听为准（详见 [MIXER_DSP.md](docs/MIXER_DSP.md) 与 [DE_FAKE.md](docs/DE_FAKE.md)）。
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
- **混音台**：添加多段音频文件（不必是项目）→ 实时混音试听 → 导出到工作区 `exports/`；**空态仅显示添加音频引导**，有音轨后显示子页签 `混音 | 导出` + 底栏 transport/`发声`/`主音量`/`格式` + 导出（v0.2.3 精简）；支持**顶部 Master、透亮度/干湿度、高级 EQ/清晰去闷**与波形拖动。

### 8. 首启引导、设置与任务中心

| 首次启动 · 运行环境引导 | 设置 |
|---|---|
| ![首启引导](docs/screenshots/12-setup-firstrun.png) | ![设置](docs/screenshots/11-settings.png) |

- **无需先装 Python**：应用可先打开；按引导「安装/修复运行环境」→「一键下载模型」两步完成初始化，进度与日志可查。
- **设置**：UVR / RVC / 多人声 / FFmpeg 引擎状态、缺失依赖一键下载、运行环境安装与修复、工作目录、清理临时工具项目；全宽分组 + 等高卡片（v0.2.2）。
- **任务中心**：所有分离/转换/训练/导入/导出任务的进度、日志与失败原因；重任务（分离/转换/训练/导入/试听生成）串行执行。

### 9. 波形拖动、混音音色 / 高级 EQ 与“假感”优化（v0.2.2–v0.2.3 操作小抄）

**波形拖动（所有预览波形）**
- 范围：项目分离结果/转换轨卡片、音色阶段源人声与转换轨卡片、混音台每轨波形、混音 transport 进度条（模型库的试听按钮无波形，不在此列）。
- 鼠标：在波形上**按住拖动**即可移动播放指针（`pointerdown` 立即定位并捕获指针，拖动连续跟随）；松手结束。光标为抓取/抓取中，文本不会被选中。
- 预览卡片：播放中按下会先暂停；拖动期间只移动指针/进度；**松开后从新位置播放**；此前未加载/未播放则加载后从落点开始。同一时刻仍只有一个试听。
- 混音台：按住轨道行波形或 transport 进度条拖动 → **播放中实时 seek 并从新位置继续**；暂停时只移动指针；松手保持当前播放状态；不会重启页面/轨道。
- 键盘：聚焦波形/进度条后 `←/→`（或 `↑/↓`）±2%、`PageUp/PageDown` ±10%、`Home/End` 到开头/结尾（保持 `aria` slider 语义与读屏文案）。

**进阶：每轨高级 EQ（v0.2.3）**
- 打开轨道左侧「特效」→ 面板内「高级 EQ」：低音 120 Hz / 中音 1 kHz（Q=1.0）/ 高音 8 kHz，范围 ±12 dB、步 0.5 dB；数值实时生效（播放不重启）。
- 一键 **「清晰去闷」**：低 −1.0 / 中 −2.0 / 高 +3.0 dB + 透亮度 +1.5 dB + 干湿度 12%（可继续手调）；**EQ 重置**只把三段 EQ 归零；轨道「重置」一次清 响度/声像/透亮度/干湿度/EQ。
- 导出仍按同一配方：`eq_low_db`/`eq_mid_db`/`eq_high_db` 为可选字段（默认 0，clamp ±12）；缺省/0 与旧版逐位一致；非零时日志追加 `EQ 低 +x.x/中 +x.x/高 +x.x dB`。
- 非默认时 FX 按钮小圆点亮起，`title`/`aria` 与展开面板显示 EQ/声像/透亮度/干湿度摘要。

**进阶：AI 翻唱“假/闷”怎么调（v0.2.3，详见 [DE_FAKE.md](docs/DE_FAKE.md)）**
- 电音/机械：先看去电音（默认开）与「自然（少电音）」预设；再考虑模型/训练数据/换保存点。
- 闷/糊：转换阶段保持「清晰人声（去闷/提亮）」开（默认开，可关 A/B）或选「清晰（去闷）」预设；混音阶段 EQ 高音 +、中低音略减 + 透亮度 +；不要靠干湿度救闷。
- 干瘪/贴耳：干湿度少量（8–15% 起步）；假空间/太湿：降干湿度；过亮/刺：降高音/透亮度。
- 音准/咬字/音色身份：属模型与训练数据问题，后处理不修；**本应用不修音色、不修跑调，也不是 AI 音质修复**；未做盲听。

**透亮度（`brightness_db`，-12…+12 dB，默认 0，步进 0.5）**
- 3200 Hz 高架 EQ（Q=0.7071 / RBJ S=1）：正值提亮/更透，负值更闷；0 dB 恒等（不改变旧输出）。

**干湿度（`wet`，0–100%，默认 0，步进 1%）**
- 1.2 s 确定性卷积混响（**总长 1.2 s 含 20 ms 预延迟**；噪声 IR 固定种子、指数衰减包络、5 ms 淡入、一阶低通、每声道能量归一化）；**干 = 1−湿、湿 = 湿**线性混合；混响尾部按总时长截断（不延长；短轨湿声可响到总时长，与预览一致）。
- 重置按钮同时还原音量/声像/透亮度/干湿度（v0.2.3 起还有 EQ，0/0/0/0/0）；**特效下拉展开后显示当前数值**；仅作用于该轨（Master 行不参与）。
- **实时预览与导出同配方**：Web Audio 链 `高架 → 推子 → 上混/声像（mono×0.70710678 上混；Splitter→GainL/GainR→Merger；θ=(pan+1)π/4、gl/gr=min(1,√2cos/sinθ)，与后端 `_pan_gains` 同律）→ dry/wet → master`，后端 `export_mix` 用同一配方（`brightness_db`/`wet` 可选字段，越界 clamp、非法数值中文报错、日志记录；`null` 视同缺省 0、数字字符串接受、`bool` 拒绝、muted 轨仍校验参数）。旧调用/缺省/0 与旧输出**逐位一致**（WAV 字节相同）；**声像/电平与后端同律**（v0.2.2 修复；立体声居中 0 dB、单声道居中 −3.01 dB、硬左/硬右与中间声像与后端逐值一致；后端 pan 律未变）。
- **不是 AI 音质修复**：只是确定性高架/三段 EQ + 卷积混响——能提亮/加空间感/减闷，不能修复劣质录音、爆音、跑调或模型电音（去电音见 [DE_ELECTRIC.md](docs/DE_ELECTRIC.md)，AI “假感”系统梳理见 [DE_FAKE.md](docs/DE_FAKE.md)）。效果主观，建议 A/B 试听后再导出；100% 湿可能盖过人声细节，建议 15–40% 起步（“假感”场景 8–15% 起步）。

## 快速开始

> **发布状态**：以下安装/下载为**已发布 v0.2.2**；**v0.2.3 为本地候选、未发布、不提供下载**（本地构建/验证见上；GitHub/Release 保持 v0.2.2）。

### 方式一：安装包（普通用户）

1. 到 **[Releases](https://github.com/Naiteiy/music-cover/releases/latest)** 下载 **`MusicCover.Studio-0.2.2-arm64.dmg`**（推荐；GitHub 会显示点号，本地构建文件名为 `MusicCover Studio-…`）→ 拖入「应用程序」。免安装压缩版：`MusicCover.Studio-0.2.2-arm64.zip`。**CI Release v0.2.2 已发布（2026-12-28T15:13:57Z，6 附件；tag `v0.2.2`→`be582dd`；CI run 52319847533 全绿；CI arm64 dmg 冒烟通过）**：macOS arm64 `MusicCover.Studio-0.2.2-arm64.dmg` **131,744,555 B**，SHA-256 `0c01ff510ae9dd479d9cb549e989571b51932952a7206bb0ca52842166cbe258`；`…-arm64.zip` **117,764,688 B**，SHA-256 `c928a845e54a0e1dc1558a6ec7022a8cbad3f6ea8eb431cf2a8675d37d52be6b`；Intel `x64.dmg` **137,273,881 B**（`9b44fc86…d176`）/`x64.zip` **121,916,791 B**（`a16522e3…5f79`）；Windows `x64-setup.exe` **121,891,598 B**（`d0ae491b…651c`）/`x64-win.zip` **153,932,498 B**（`53f6861e…2afc`）。**完整 6 附件表与校验示例（`shasum -a 256`/`Get-FileHash`）见 [docs/RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)**。**本地验证包（22:52，第 4 轮最终构建，dist `Bx6pT2zf`/`Csk8zdlT`）**：dmg **131,773,121 B / 126 MiB**（`fc1dcea2d874d3be991bdddfebc08a1499661582f16f024f8ba9c276fec0a445`）、zip **117,764,697 B / 112 MiB**（`6909d83e76ec06a05a0b5ef7663e21fa67f62293c0076c1d71b658128a266382`）；与 CI 容器哈希不同、app 内容一致。
2. 首次打开：当前构建**未签名/未公证**，在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
3. 首次启动按引导完成：**安装运行环境**（约 10–40 分钟）→ **下载模型**（约 1.5 GB）；之后即可离线使用。

Windows：Releases 中提供 `MusicCover.Studio-0.2.2-x64-setup.exe` / `MusicCover.Studio-0.2.2-x64-win.zip`（NSIS + zip，**未实机验证**，由 CI 构建；以 Releases/RELEASE_NOTES_v0.2.2 为准）；详见 [docs/INSTALL.md](docs/INSTALL.md)。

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
| 首次启动 | 应用内引导 | ① 安装运行环境 → ② 一键下载模型；进度与日志在设置页 / 首页卡片 |

## 已知限制

- **平台**：macOS arm64 已实机验证；Windows/Linux、Intel、CI 实跑与空机器完整联网首装**未验证**；安装包未签名/未公证。
- **去电音**：实验性，只修复长 S/SH 高频“电子感”，不消除劣质模型/素材的整体机械感（演示模型 `test01` 由合成 TTS 训练，不代表正常效果）。
- **清晰人声 `de_muffle`（v0.2.3，实验性）**：确定性四段 EQ（70 Hz 高通 / 250 Hz −2.5 dB / 3500 Hz +3 dB / 9000 Hz +2.5 dB），只作用于转换后的干声、不改语速/音高/时长、不改变音色身份、不修跑调；**不是 AI 音质修复**；与去电音可独立开关，失败回退 `de_muffle=false`+`de_muffle_error`；未做盲听、不承诺“一键变真人”；模型与训练数据仍是第一因素（详见 [DE_FAKE.md](docs/DE_FAKE.md)）。
- **高级 EQ / 清晰去闷（v0.2.3）**：三段 EQ 与预设均为确定性 DSP；「清晰去闷」是起点（低 −1.0/中 −2.0/高 +3.0/透亮 +1.5/干湿 12%），不是“一键去假”；高增益组合可能削波（沿用 0 dBFS 硬削波，日志有警告）；默认/全 0 与旧输出逐位一致。
- **v0.2.3 为本地候选、未发布**：版本 label `0.2.3`；未 push/tag/Release，GitHub 与下载仍为 v0.2.2；v0.2.3 新界面截图以 QA 重拍为准（当前截图为 v0.2.2 已发布版）。
- **混音音色（v0.2.2/v0.2.3）**：透亮度是 3200 Hz 高架 EQ、干湿度是 1.2 s 确定性卷积混响（干=1−湿）、高级 EQ 是 120 Hz/1 kHz/8 kHz 三段 RBJ biquad；均为**确定性 DSP，不是 AI 音质修复/降噪/修音/去电音**；不能修复劣质录音或模型本身的机械感；效果主观，因素材/曲风而异；混响尾部按总时长截断；0 dB/0% 与旧版输出逐位一致；仅作用于音轨行（Master 行不参与）；**特效默认折叠在每轨左侧「特效」下拉中**。
- **波形拖动（v0.2.2）**：仅改变播放/定位位置与试听起点，不改变音频本身；预览卡片拖动会先暂停、松开从落点播放；混音台播放中实时 seek；极小窗口/超长音频下定位精度受波形像素密度限制（可配合时间显示/键盘 `←/→` 微调）；触控/触控笔行为按浏览器指针事件。
- **声像/电平（v0.2.2 修复）**：预览不再用旧 StereoPanner，改为与后端 `_pan_gains` 同律（单声道 ×0.70710678 上混、居中 0 dB；单声道居中 −3.01 dB；硬左/右只留一侧）；旧版立体声轨居中 −3 dB 的偏差已消除；后端 pan 律未变（旧导出逐位一致）。
- **底栏窄宽省略（P3 外观，不阻塞；v0.2.2d 历史）**：v0.2.2 底栏**次要数据**在 1280/1440 窄宽下可能省略（如 `转换轨 N 条` 压缩为 `转… N 条`、长警告省略为 `…`；悬停 `title` 可看全文）；**v0.2.3 已把参数/结果/输出/预设/修复提示等移出底栏（≤3 关键项），此 P3 项仅保留作 v0.2.2 历史**；长警告仍可能按宽度省略（带 `title`），关键数据始终完整。
- **布局/截图/构建（v0.2.2）**：子页签 + **混音台横向轨道行**（左列约 **232–268px**：色点/轨名/M/S/试听/删除 + 子标题 + 响度水平滑块 -60…+6 dB 步 0.5 + 精简「特效」按钮（icon+特效+caret；默认折叠、非默认小圆点、摘要 title/aria 与展开面板）+ 重置；右侧横向长波形（实测 1280≈746 / 1440≈895，可拖；lead 目标 ≈760/≈900，差 5–14px 按“≈”接受）；**Master 横向行**）+ 底部固定操作栏（**68px 单行摘要（chips，无第二行；1280 隐藏次要并 title）、主按钮 42px、次按钮 36px、内容留白 108px、Toast 88px**）+ 等高卡片为新布局；**最终冻结（第 4 轮紧凑左列/长波形）dist `index-Bx6pT2zf.js`（439,495B，sha256 `83508af5…`）/ `style-Csk8zdlT.css`（144,742B，sha256 `0d0547cc…`）/ `index.html`（`37e30979…`）；main `dbc3c0d`（docs；tag `v0.2.2`→`be582dd`）；tag CI run 52319847533 全绿；Release v0.2.2 已发布（2026-12-28T15:13:57Z，6 附件；CI arm64 dmg 冒烟通过）**；本地验证包 dmg 131,773,121B / zip 117,764,697B（SHA-256 见上）；CI Release 6 附件已发布（校验/冒烟见上/RELEASE_NOTES）（旧 60px/84px/第三轮 `0ukKQ5gD` 中间构建与旧 tag CI 均作废）；截图 01–26（**重拍 22 张**：01–14、16、17、21–26；**沿用 4 张**：15/18/19/20；第 4 轮重拍 06/10/22/23/14/26；以 `docs/screenshots/` 与 `QA_REPORT.md` v0.2.2 定稿为准）；**Windows/Intel 未实机、安装包未签名/未公证**。
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

## 验证与测试（v0.2.2 已发布；v0.2.3 本地候选摘要）

- **混音 DSP（后端）**：`tests/test_mixer.py` **13/13**、`tests/test_v022_dsp.py` **8/8**、`tests/test_v02_backend.py` **7/7**、`tests/test_pipeline.py --skip-uvr` **191 passed**；默认/0 输出与旧版**逐位一致**；±12 dB 高频能量、wet=0.5 干湿/混响尾、尾部截断、clamp/错误/日志、tracks+files 均有自动断言；配方与证据见 [MIXER_DSP.md](docs/MIXER_DSP.md)。
- **声像/电平同律**：前端改为 splitter/gainL/R/merger（mono×0.7071 上混），与后端 `_pan_gains` 实测逐值一致（立体声居中 0 dB、单声道居中 −3.01 dB、pan−0.6 → L/R 0/−7.19 dB）；旧 StereoPanner 立体声中心 −3 dB 差异消除；后端 pan 律未变。
- **UI/布局/交互**：QA 在最终冻结 dist（第 4 轮）上执行 flow/layout/interact/desktop/packaged 与模块回归：**flow 563/563、layout 816/816、interact 910/910（0 failed / 0 errors）、desktop 912/912；合并报告 912 checks / 0 fails / 32 modes、26 图**；`test_packaging` 13/13；[QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿 23:24（159,975B，含 §0.2.9 CI/Release 回填）；PM 独立轻量核对（**第 4 轮最终冻结 dist `index-Bx6pT2zf.js`/`style-Csk8zdlT.css`**，证据 `/tmp/pm-v22-evidence5/`）：**底栏固定 68px、主按钮高 42px、单行摘要（无第二行）**；**3 条横向轨道行（1180×88@1440 / 1020×88@1280；展开 194px）**，左列 **243@1440 / 232@1280**、右侧波形 **895@1440 / 746@1280**（高 52；devmgr/frontend 口径；PM 探针 `.ch-wave` 容器 905/756）、重置宽约 33；左响度 `-60…+6 dB` 步 0.5；**「特效」按钮文本恒为「特效」+caret；折叠时 tone 控件不在 DOM；展开后声像 -1…+1 步 0.05 / 透亮度 -12…+12 dB 步 0.5 / 干湿度 0–100% 步 1，同时只展开一轨；非默认小圆点 + title/aria 摘要（`特效 伴奏（声像 左 30%，透亮 +6.0 dB，干湿 30%）`）**；轨道行波形按住拖动 0→0.60（`aria-valuenow=60`）；Master 横向行无特效/重置/M/S；导出 WAV 15.0 s/2,646,044B；1280×800 底栏 68px、无横向滚动（≤1360px 自动隐藏次要 chips：Voice 预设/输出/修复提示、Mix 保存、项目分离转换轨条数；1440 显示）；内容底部留白 108px、Toast 位于底栏上方 88px；**无 JS error**。
- **评审**：[REVIEW.md](docs/REVIEW.md) v0.2.2 **第四轮最终签署（devmgr，22:56，v0.2.2 最终轮）：通过**——底栏 68/42/36/单行/108/88（1440/1280 各 97/97 + 可见窗口 8/8）；横向轨道行/左响度/FX 精简默认折叠（左列 232/243、波形 746/895、行高 88）/Master 行/波形拖动/transport；`test_packaging` 13/13；QA_REPORT v0.2.2 定稿 23:24（含 §0.2.9 CI/Release 回填）；**tag CI 52319847533 全绿、Release v0.2.2 已发布（6 附件；CI arm64 dmg 冒烟通过）**；无未闭环 P0/P1。
- **构建/冒烟**：第 4 轮新本地最终包（22:52，dmg 131,773,121 B / zip 117,764,697 B，SHA-256 见上）已重建；DMG 挂载/拷出启动、zip 解压、无 Python 首启 **13/13**、7 路由@1280×800 无 JS 错误/无横向溢出、`state.version=0.2.2`、`--app-version`=`MusicCover Studio 0.2.2`、app 内 dist 与冻结前端一致；底栏 68/主按钮 42/次按钮 36/单行 24px/内容留白 108/Toast 88；CI run 52319847533 全绿、Release v0.2.2 已发布（6 附件；CI arm64 dmg 冒烟通过：SHA 与 digest 一致、挂载/拷出/`--app-version`=MusicCover Studio 0.2.2/内 dist `Bx6pT2zf`+`Csk8zdlT`/无 Python 首启 13/13/退出无残留）；6 附件校验见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)；旧 60px/84px 中间构建作废、不提供下载。

### v0.2.3 本地候选（未发布）

> 本轮只在本机实现/构建/验证，**不 push/tag/Release**；下方 v0.2.2 发布验证保留作基线。v0.2.3 的 DSP/回归/QA 证据以 `QA_REPORT.md`、`REVIEW.md`、`MIXER_DSP.md`、`DE_FAKE.md` 的 v0.2.3 章节为准（落盘后本段随之更新）。

- **后端/DSP**：`backend/dsp_eq.py`（共享 RBJ biquad / OLA FFT）＋`backend/mixer.py`（高级 EQ，顺序 `EQ 低→中→高→透亮度→增益→声像→干湿→Master`）＋`backend/de_muffle.py`/`backend/rvc.py`（70/250/3500/9000；`de_electric` 后）。
  - **高级 EQ 已实测**：`tests/test_mixer.py` **20/20**（旧 6 + DSP 7 + 新增 `MixerEqTest` 7；194.1s；`/tmp/mixer-v023.log`）；缺省/显式 0/`"0"`/`null` 与旧参考 WAV **SHA 相同**；“EQ 全 0 且透亮度/干湿非零”与“不传 EQ 字段”**字节完全相同**；tracks/files 同源同参 **SHA 相同**；±12 clamp、非法值中文报错、日志追加 `EQ 低 +x.x/中 +x.x/高 +x.x dB`（默认不追加）。**`tests/test_v023_eq.py` 7/7（28.0s；首轮 `d_hi` 为测试脚本笔误，1-token 修复后全过）；`tests/test_v022_dsp.py` 8/8（EQ 改动后回归）；`MIXER_DSP.md` §10（377 行）**。
  - **清晰人声 `de_muffle`（rvc 最终口径）**：默认/`false` → `de_muffle:false`（无 `de_muffle_chain`/`de_muffle_error`，不调用 DSP、不触碰 WAV）；`true` 成功 → `de_muffle:true` + `de_muffle_chain`（4 段 `highpass`/`peaking`/`peaking`/`highshelf`，70/250/3500/9000 Hz，gain 0/−2.5/+3.0/+2.5）；失败 → 保留原转换 + `de_muffle:false` + `de_muffle_error`（`去闷失败：…`）+ `de_muffle_chain`，任务仍 done；项目多 stem 部分失败：成功 stem 保留去闷、失败 stem 保留上一阶段、顶层 false、error 列失败 stem。日志：成功 `清晰人声（去闷/提亮）：已应用（70Hz 高通 / 250Hz -2.5dB / 3500Hz +3.0dB / 9000Hz +2.5dB，实验性 DSP，耗时 xs）— {name}`；失败 `警告：清晰人声（去闷/提亮）失败，已保留原转换结果：{err}（{name}）`；未请求不打印（UI 文案用箭头/短句，以界面为准）。**`tests/test_rvc.py::test_13_de_muffle` PASS（144.6s）**、回归 5/5；`tests/test_v023_demuffle.py` 由 QA 按新口径（RVC 跨 run 非确定性：同 base 参考 corr=1.0、跨 run 方向）串行重跑；**最终通过数/耗时以 `QA_REPORT.md` v0.2.3 为准，不预写“已通过”**；实测频响 30 Hz −14.86/60 −4.71/70 −3.22/250 −2.51/3500 +3.02/12k +2.31 dB；RVC 两次独立推理 corr≈0.93–0.95（MPS/Applio 既有行为，非 v0.2.3 回归；默认不触碰以 spy+单次 run 验证；详见 `DE_FAKE_IMPL.md` §6）。
  - **QA flow 说明**：最终 dist 首轮 flow `569/571` 的 2 项 FAIL 经 QA 定位为**脚本未跟上新预设语义**（旧脚本点「自然」后仍断言 `protect 0.5` 且直接 convert；新口径自然=0.33/清晰人声关 → `de_muffle=false` 是正确行为）；**非产品 bug**，`convert_file` 默认 `de_muffle=true` 已 PASS；QA 已改 flow 并重跑。
  - **本地候选包/冒烟**：dmg `131,821,533B`（`81d09266…ab21`）/zip `117,785,528B`（`879e34f0…6a4c`）；app 内 dist=`C9rf-quE`/`BJVYUMVb`；Info.plist 0.2.3、`--app-version`=`MusicCover Studio 0.2.3`；DMG 挂载/拷出、zip 解压、无 Python 首启 13/13、7 路由@1280×800 无 JS 错误/无溢出、`state.version=0.2.3`；底栏 68/42/36、摘要 24px 单行 ≤3 项、内容留白 108/Toast 88；**仅本地验证、不发布**。
- **PM 独立探针（最终冻结 dist `index-C9rf-quE.js`/`style-BJVYUMVb.css`，23:40–23:41；证据 `/tmp/pm-v23-evidence2/`；23:36 候选 `BHzPsr_x` 已作废）**：项目页 `.pd-tabs`=0、四节点 `stage-step-import/separate/voice/mixer`（已完成/3 条音轨/可选 1 条转换轨/待导出，`aria-current="step"`、连接线/done/禁用正确、点音色切换成功）；Master 在 `.track-list` 首项（top 370–458）、首轨 top 466、底部无重复；高级 EQ 折叠时 0 控件→展开后低/中/高 ±12 步 0.5 + aria、手动值生效、预设=低 -1.0/中 -2.0/高 +3.0 + 透亮 +1.5 + 干湿 12%、EQ 重置只清 EQ、轨道重置清 5 项、非默认 dot/title/aria 含 EQ、展开行高 297；导出 payload `tracks[0]={gain_db:3,pan:-0.3,brightness_db:6,wet:0.3,eq_low_db:2,eq_mid_db:-3,eq_high_db:4}`、`master_gain_db:2`；底栏 Mix 3 项（`发声 2/3 · 主音量 0.0 dB · 格式 WAV`）+transport、68/42、无第二行；1280 行 1020/左列 232/波形 756、无横滚；波形拖动 0→0.60；Voice 清晰人声默认勾选；点「清晰（去闷）」→ checked=true、clarityActive=true、提示 `protect 0.33（0.5=关闭保护、越低保护越强）· index_rate 0.6 · 清晰人声开`；点「自然」→ checked=false、naturalActive=true、提示 `protect 0.33 · index_rate 0.5 · 清晰人声关`；侧栏显示 `v0.2.3`；**无 JS error**（frontend 确认为时序：`.click()` 后 ~30ms 才更新，探针已加等待复测通过）。
- **UI/交互**：项目页单一可点击阶段进度条（连接线/done/当前/计数/可点）、顶部 Master 行、每轨高级 EQ+「清晰去闷」+EQ 重置、清晰人声/自然/清晰预设、底栏 ≤3 摘要；1440×920 与 1280×800 无横向滚动、底栏仍 68/42/36 单行（QA v0.2.3 + REVIEW 复核；最终以 `QA_REPORT.md` §0.3 与 `REVIEW.md` v0.2.3 为准）。
- **评审/验收**：**`REVIEW.md` v0.2.3 结论：通过（v0.2.3 本地候选；未发布，devmgr 23:5x 签署）**——独立复核 EQ 16/16、Web Audio vs RBJ 0.000 dB、进度合并/Master 顶/高级 EQ+清晰去闷/EQ 重置/清晰人声/底栏精简/展开行高 297px、未发布核对（远端 main=`dbc3c0d`、无 v0.2.3 tag/Release）。**QA 最终（`QA_REPORT.md` §0.3 定稿 23:56，189,348B）**：合并 `ui_electron_report.json` **999/999 checks、0 failed、0 JS error、30 图**（基线 v0.2/v0.2.1 517 + v0.2.3 净增 482）；flow **43/43**（新脚本 0 failed；旧 2 条测试侧断言已更新并从合并报告清除）、layout **229/229**、interact **76/76**、v023 **59/59**、desktop 990/990、packaged PASS（firstrun 4.5s + real_env 10.35s）、`test_packaging` 13/13、`v021_assets` 5/5、`v02_visual` 7/7、`test_v023_eq` **7/7**（21.196s）、`test_v022_dsp` 8/8；`test_v023_demuffle`：`test_01` PASS + 同 raw helper 独立参考 PASS（corr=1.000000；250 Hz −2.43/3.5k +2.92/9–12k +1.92/25–55 Hz −9.58 dB；重复应用逐位一致）；`test_02–05` 因本机内存压力被 SIGKILL（EXIT=137，非断言失败）——**交叉证据**：rvc `test_13` PASS 144.6s、rvc 回归 5/5、devmgr 独立复核 7/7+16/16+对齐 5/5、frontend mock 149 + 真实 Electron、QA flow 端到端（`de_muffle=true`+chain 4 段）；**不写“已全过”**；**未发布、未跑 tag CI/Release**；本地包/`--app-version` 见上/`RELEASE_NOTES_v0.2.3.md`/`ELECTRON.md`/`INSTALL.md`；REVIEW 附·补记以 `REVIEW.md` 最新为准。

## 文档

| 文档 | 看什么 |
|---|---|
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | **新手教程**：从安装到第一首翻唱、工具玩法、FAQ（第一次用先看这个） |
| [docs/INSTALL.md](docs/INSTALL.md) | 安装/打包/运行环境/数据目录/代理镜像/Windows/卸载/排错 |
| [docs/DE_FAKE.md](docs/DE_FAKE.md) | **v0.2.3** AI 翻唱“假/闷”调研：成因分类、方案对比（已接入/未接入）、现象→选项对照表、推荐流程与 A/B、选项范围/默认/副作用、训练建议、边界与参考来源（16 条，均真实可核） |
| [docs/DE_FAKE_IMPL.md](docs/DE_FAKE_IMPL.md) | **v0.2.3** `de_muffle` 实现/测试细节：最终字段/日志/失败回退/多 stem、RVC 非确定性说明（§6）、诊断开关 |
| [docs/RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) | **v0.2.3（未发布 · 本地候选）** 说明与本地构建记录；**已发布版/下载仍为 v0.2.2** |
| [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md) | 去电音调研：原因、方案、自然预设、A/B 与局限 |
| [docs/MIXER_DSP.md](docs/MIXER_DSP.md) | v0.2.2 混音 DSP：透亮度高架 + 干湿度卷积混响配方、参数、验证与限制 |
| [docs/RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md) | v0.2.2 发布说明、下载与 SHA-256 校验（v0.2.1 见 [RELEASE_NOTES_v0.2.1.md](docs/RELEASE_NOTES_v0.2.1.md)） |
| [docs/PRODUCT.md](docs/PRODUCT.md) | 产品规格：页面/流程/参数/边界/合规 |
| [docs/ELECTRON.md](docs/ELECTRON.md) | 技术架构：Electron/RPC/路径/安全/打包/自动化参数 |
| [docs/QA_REPORT.md](docs/QA_REPORT.md) | 测试报告：真实 Electron 流程、模块回归、证据与风险 |
| [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) | 验收清单 |
| [docs/REVIEW.md](docs/REVIEW.md) | 开发经理评审与结论 |
| [docs/RELEASE_NOTES_v0.2.1.md](docs/RELEASE_NOTES_v0.2.1.md) | v0.2.1 发布说明（上一版本；历史） |
| [docs/CONTRACT_V2.md](docs/CONTRACT_V2.md) · [docs/CONTRACT.md](docs/CONTRACT.md) | 前后端契约（v0.2 / v0.1 历史） |

## 许可与致谢

本项目以 **MIT** 许可发布（见 [LICENSE](LICENSE)）。基于/使用以下开源项目：Electron、Vue 3、Vite、[Applio](https://github.com/IAHispano/Applio)、[audio-separator](https://github.com/nomadkaraoke/python-audio-separator)/UVR、sherpa-onnx、ncmdump、FFmpeg；去电音后处理适配自 [RVC_natural](https://github.com/yurij-maruda/RVC_natural)（MIT，见 [third_party/](third_party/)）；v0.2.2 混音透亮度/干湿度为项目内自实现的确定性 DSP（无新增第三方依赖）。完整第三方声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
