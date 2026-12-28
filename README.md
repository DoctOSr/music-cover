# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证）· Windows 10/11 构建配置已提供（未实机验证）· **v0.2.2** · [MIT License](LICENSE) · [Releases 下载](https://github.com/Naiteiy/music-cover/releases/latest)

**快速导航**：[能做什么](#能做什么) · [界面与功能](#界面与功能) · [快速开始](#快速开始) · [配置](#配置) · [已知限制](#已知限制) · [文档](#文档)

## v0.2.2 新变化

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
- **RVC 换声**：选模型与保存点、试听、设为当前、批量转换；可调变调、`rmvpe/fcpe`、`index_rate`、`protect`；也支持**导入自己的 RVC 模型**。
- **去电音（实验性）**：转换时可选 S/SH 电音修复（默认开启、可关 A/B）和「自然（少电音）」预设；只修长擦音高频电音，详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- **Logic 风格混音台（v0.2.2 横向轨道行）**：每轨一行——**左侧响度水平滑块（-60…+6 dB 步 0.5）+ 「特效」下拉（默认折叠、不默认展开）**；行内轨名/音色名、M/S、试听、波形、重置等；**Master 横向行**（主音量/电平）；Web Audio 实时试听；**每轨「透亮度」（-12…+12 dB 高架）与「干湿度」（0–100% 卷积混响）在「特效」展开后调节**；**波形/transport 可按住拖动定位**；导出 WAV（44.1k/16-bit/立体声）或 MP3（320k）。
- **波形可拖动（v0.2.2）**：所有预览波形（分轨/转换轨/源人声/混音通道/transport）支持鼠标按住拖动进度指针；预览卡片拖动时先暂停、松开从落点播放；混音台播放中实时 seek；键盘 `←/→/Home/End` 同样可用。
- **清晰布局（v0.2.2）**：子页签一次只展示一件事 + 底部固定操作栏（高约 68px、单行摘要（chips）、主按钮约 42px、次按钮约 36px；不遮挡内容/不压 Toast）+ 等高卡片，1280×800 与 1440×920 均无横向滚动、主操作始终可见。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。转换轨直接以**音色名**（模型名）显示，一眼分清。

## 界面与功能

> 以下为真实 Electron 截图；v0.2.2 最终截图 **01–26** 在 [docs/screenshots/](docs/screenshots/)。
>
> **v0.2.2 截图说明**：**重拍** `01`–`14`、`16`、`17`、`21`–`26`（`22`–`26` 为新增；第 4 轮按紧凑左列/长波形重拍 `06`/`10`/`22`/`23`/`14`/`26` 等）：`06`=横向轨道行默认折叠、`22`=展开「特效」（声像/透亮度/干湿度）+设值+播放中、`10`=工具混音默认折叠、`23`=轨道波形拖动、`24`=子页签+68px 单行底栏、`25`=音色子页签、`26`=1280×800 音色页；`15`/`18`–`20` 沿用 v0.2.1 的环境/图标/应用名图。最终清单以 `docs/screenshots/` 与 [QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿为准；截图均取自真实 Electron 运行（最终包）。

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
- **底部固定操作栏**（v0.2.2）：显示已选原唱/项目名摘要 + 主按钮「创建项目并开始分离」；滚动时始终可见，不遮挡内容。上传与项目设置为全宽/等高分组，不再左右不等高。

### 3. 项目详情 · 分离

![项目详情 · 分离](docs/screenshots/04-project-separate.png)

- 选择人声/伴奏模型（MDX HQ3 推荐 / Kim Vocal 2 / HP-Karaoke）、是否去混响、降噪、多人声分轨。
- 进度条 + 阶段 + 实时日志；切到别的阶段或页面任务仍在后台继续。
- 完成后得到伴奏、人声（及可选多人声/合唱轨）；可改选项后「重新分离」（会清空当前片段，原曲保留）。
- **子页签**（v0.2.2）：`分离设置 | 分离结果(N)`；底栏承载「开始分离 / 重新分离」。结果卡波形可**按住拖动**定位试听（见下）。

### 4. 项目详情 · 音色（RVC 换声）

![项目详情 · 音色](docs/screenshots/05-project-voice.png)

- 选择源人声、模型与保存点；每个保存点都能**试听**、**设为当前**；可批量转换所有选中源轨。
- 转换参数：变调、音高算法（`rmvpe`/`fcpe`）、`index_rate`、`protect`；一键「**自然（少电音）**」预设（`protect 0.5` / `index_rate 0.5` / `rmvpe` / 原调）。
- **去电音修复（S/SH 电音，实验性）**：默认开启，可关闭做 A/B；结果显示修复段数（未检出长 S/SH 属正常，不视为失败）；失败会保留转换结果并提示。
- 没有模型时可去「人声训练」训练，或直接**导入自己的 RVC 模型**。
- **子页签与底栏**（v0.2.2）：`转换 | 模型库 | 转换结果(N)`；底部操作栏摘要当前源/模型/保存点/去电音状态 + 「转换为所选音色」主按钮；源人声与转换轨卡片波形可按住拖动定位试听。

### 5. 项目详情 · 混音与导出

| 项目 · 混音台（横向轨道行） | 音色转换结果（去电音 + 音色命名） |
|---|---|
| ![项目混音台](docs/screenshots/06-project-mixer.png) | ![音色转换结果](docs/screenshots/16-tool-voice-result.png) |

- **子页签与底栏**（v0.2.2）：`混音 | 导出`；底部固定操作栏显示 transport（播放/暂停/停止/时间/跳转）+ 导出按钮；混音通道全宽等高排列。
- **横向轨道行（每轨一行）**：**左控制列约 232–268px**（实测 1280=232 / 1440=243；`clamp(232px,21%,268px)`）——色点+轨名/kind/子标题、M/S、试听、删除、**响度水平滑块（-60…+6 dB 步 0.5）**、**精简「特效」按钮（icon+「特效」+caret；默认折叠；非默认小圆点，摘要放 `title`/`aria` 如「特效 伴奏（声像 左 30%，透亮 +6.0 dB，干湿 30%）」与展开面板）**、紧凑重置（宽约 33px）；**右侧横向长波形（高 52px；实测 1280≈746 / 1440≈895，可拖；lead 目标 ≈760/≈900，差 5–14px 按“≈”接受）**；**Master 横向行**（主音量/导出摘要，无特效/重置/M/S）。展开「特效」后可调**声像 -1…+1 步 0.05 / 透亮度 / 干湿度**（数值/aria 明确；同一时间只展开一轨）；折叠时保留当前设置。
- **透亮度**（`-12…+12 dB`，默认 0，步进 0.5 dB）：3200 Hz 高架 EQ——正值更亮/更透，负值更闷。**干湿度**（`0–100%`，默认 0，步进 1%）：1.2 s 确定性卷积混响的干湿比（干=1−湿、湿=湿）；0% 为全干，100% 为全湿。二者在每轨左侧**「特效」下拉**中展开调节（**默认折叠不展示**；展开后显示数值与明确 `aria-label`）。**重置**同时还原音量/声像/透亮度/干湿度为 0。
- 实时预览与导出使用**同一 DSP 配方**（高架 → 推子/声像 → 干湿混合；**声像/电平律前后端同律**：v0.2.2 起用 splitter/gainL/R/merger 与后端 `_pan_gains` 一致，旧 StereoPanner 立体声中心 −3 dB 差异已消除），混响尾部按总时长截断、不改变导出时长；导出 WAV/MP3 时把 `brightness_db`、`wet` 一并写入（缺省/0 与旧版逐位一致）。**这是确定性 DSP，不是 AI 音质修复**；效果因素材而异，以主观试听为准（详见 [MIXER_DSP.md](docs/MIXER_DSP.md)）。
- **波形/transport 可拖动**（v0.2.2）：按住轨道行波形或 transport 进度条拖动即可定位；播放中从新位置继续，暂停时只移动指针；点波形跳转仍可用。
- 转换轨标题直接显示**音色名**（如 `test01`、`Naiteiy_tain_mic`），源人声与保存点放在子标题；旧数据自动回退兼容。
- 默认保留最新转换轨并静音源人声，避免原声与转换声叠加；可随时取消静音或独奏对比。
- 导出与试听同口径：默认按当前推子/声像/M/S/透亮度/干湿度导出 WAV 或 MP3 到项目 `exports/`。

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

- **分离台**：上传歌曲 → 临时分离（可换模型/去混响/降噪/多人声），不依赖当前项目；子页签 `分离设置 | 分离结果(N)` + 底栏「开始分离/重新分离」。
- **音色转换**：上传一段人声，选模型/保存点直接转换；支持去电音与「自然」预设；结果保存在工作区 `tools/convert/`；子页签 `转换 | 模型库 | 转换结果(N)` + 底栏（摘要 + 转换为新文件）。
- **人声训练**：上传多段人声（或选项目人声）→ 自动预处理、提取、训练、建索引，并为每个保存点生成试听；可试听/设为当前/用于转换；子页签 `训练设置 | 模型与保存点` + 底栏「开始训练」+ 摘要。
- **混音台**：添加多段音频文件（不必是项目）→ 实时混音试听 → 导出到工作区 `exports/`；**空态仅显示添加音频引导**，有音轨后显示子页签 `混音 | 导出` + 底栏 transport/导出；同样支持**透亮度/干湿度**与波形拖动。

### 8. 首启引导、设置与任务中心

| 首次启动 · 运行环境引导 | 设置 |
|---|---|
| ![首启引导](docs/screenshots/12-setup-firstrun.png) | ![设置](docs/screenshots/11-settings.png) |

- **无需先装 Python**：应用可先打开；按引导「安装/修复运行环境」→「一键下载模型」两步完成初始化，进度与日志可查。
- **设置**：UVR / RVC / 多人声 / FFmpeg 引擎状态、缺失依赖一键下载、运行环境安装与修复、工作目录、清理临时工具项目；全宽分组 + 等高卡片（v0.2.2）。
- **任务中心**：所有分离/转换/训练/导入/导出任务的进度、日志与失败原因；重任务（分离/转换/训练/导入/试听生成）串行执行。

### 9. 波形拖动与混音音色（v0.2.2 操作小抄）

**波形拖动（所有预览波形）**
- 范围：项目分离结果/转换轨卡片、音色阶段源人声与转换轨卡片、混音台每轨波形、混音 transport 进度条（模型库的试听按钮无波形，不在此列）。
- 鼠标：在波形上**按住拖动**即可移动播放指针（`pointerdown` 立即定位并捕获指针，拖动连续跟随）；松手结束。光标为抓取/抓取中，文本不会被选中。
- 预览卡片：播放中按下会先暂停；拖动期间只移动指针/进度；**松开后从新位置播放**；此前未加载/未播放则加载后从落点开始。同一时刻仍只有一个试听。
- 混音台：按住轨道行波形或 transport 进度条拖动 → **播放中实时 seek 并从新位置继续**；暂停时只移动指针；松手保持当前播放状态；不会重启页面/轨道。
- 键盘：聚焦波形/进度条后 `←/→`（或 `↑/↓`）±2%、`PageUp/PageDown` ±10%、`Home/End` 到开头/结尾（保持 `aria` slider 语义与读屏文案）。

**透亮度（`brightness_db`，-12…+12 dB，默认 0，步进 0.5）**
- 3200 Hz 高架 EQ（Q=0.7071 / RBJ S=1）：正值提亮/更透，负值更闷；0 dB 恒等（不改变旧输出）。

**干湿度（`wet`，0–100%，默认 0，步进 1%）**
- 1.2 s 确定性卷积混响（**总长 1.2 s 含 20 ms 预延迟**；噪声 IR 固定种子、指数衰减包络、5 ms 淡入、一阶低通、每声道能量归一化）；**干 = 1−湿、湿 = 湿**线性混合；混响尾部按总时长截断（不延长；短轨湿声可响到总时长，与预览一致）。
- 重置按钮同时还原音量/声像/透亮度/干湿度（0/0/0/0）；**特效下拉展开后显示当前数值**；仅作用于该轨（Master 行不参与）。
- **实时预览与导出同配方**：Web Audio 链 `高架 → 推子 → 上混/声像（mono×0.70710678 上混；Splitter→GainL/GainR→Merger；θ=(pan+1)π/4、gl/gr=min(1,√2cos/sinθ)，与后端 `_pan_gains` 同律）→ dry/wet → master`，后端 `export_mix` 用同一配方（`brightness_db`/`wet` 可选字段，越界 clamp、非法数值中文报错、日志记录；`null` 视同缺省 0、数字字符串接受、`bool` 拒绝、muted 轨仍校验参数）。旧调用/缺省/0 与旧输出**逐位一致**（WAV 字节相同）；**声像/电平与后端同律**（v0.2.2 修复；立体声居中 0 dB、单声道居中 −3.01 dB、硬左/硬右与中间声像与后端逐值一致；后端 pan 律未变）。
- **不是 AI 音质修复**：只是确定性高架 EQ + 卷积混响——能提亮/加空间感，不能修复劣质录音、爆音、跑调或模型电音（去电音见 [DE_ELECTRIC.md](docs/DE_ELECTRIC.md)）。效果主观，建议 A/B 试听后再导出；100% 湿可能盖过人声细节，建议 15–40% 起步。

## 快速开始

### 方式一：安装包（普通用户）

1. 到 **[Releases](https://github.com/Naiteiy/music-cover/releases/latest)** 下载 **`MusicCover.Studio-0.2.2-arm64.dmg`**（推荐；GitHub 会显示点号，本地构建文件名为 `MusicCover Studio-…`）→ 拖入「应用程序」。免安装压缩版：`MusicCover.Studio-0.2.2-arm64.zip`。**本地验证包（2026-12-28 22:52，第 4 轮最终构建，dist `index-Bx6pT2zf.js`/`style-Csk8zdlT.css`）**：dmg **131,773,121 B / 126 MiB**，SHA-256 `fc1dcea2d874d3be991bdddfebc08a1499661582f16f024f8ba9c276fec0a445`；zip **117,764,697 B / 112 MiB**，SHA-256 `6909d83e76ec06a05a0b5ef7663e21fa67f62293c0076c1d71b658128a266382`。**CI Release 6 附件（含 Intel/Windows）大小、SHA-256、CI 冒烟与 Release 状态以 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)、[docs/ELECTRON.md](docs/ELECTRON.md) 与 Release 页面为准**（CI 由新 tag `v0.2.2` 构建；本地包与 CI 容器哈希不同、app 内容一致；旧 60px/84px/第三轮中间构建与旧 tag CI 均作废、不提供下载）。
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
- **混音音色（v0.2.2）**：透亮度是 3200 Hz 高架 EQ、干湿度是 1.2 s 确定性卷积混响（干=1−湿），**不是 AI 音质修复/降噪/修音/去电音**；不能修复劣质录音或模型本身的机械感；效果主观，因素材/曲风而异；混响尾部按总时长截断；0 dB/0% 与旧版输出逐位一致；仅作用于音轨行（Master 行不参与）；**特效默认折叠在每轨左侧「特效」下拉中**。
- **波形拖动（v0.2.2）**：仅改变播放/定位位置与试听起点，不改变音频本身；预览卡片拖动会先暂停、松开从落点播放；混音台播放中实时 seek；极小窗口/超长音频下定位精度受波形像素密度限制（可配合时间显示/键盘 `←/→` 微调）；触控/触控笔行为按浏览器指针事件。
- **声像/电平（v0.2.2 修复）**：预览不再用旧 StereoPanner，改为与后端 `_pan_gains` 同律（单声道 ×0.70710678 上混、居中 0 dB；单声道居中 −3.01 dB；硬左/右只留一侧）；旧版立体声轨居中 −3 dB 的偏差已消除；后端 pan 律未变（旧导出逐位一致）。
- **底栏窄宽省略（P3 外观，不阻塞）**：底栏**次要数据**在 1280/1440 窄宽下可能省略（如 `转换轨 N 条` 压缩为 `转… N 条`、长警告省略为 `…`；悬停 `title` 可看全文）；**关键数据（原曲+时长 / 模型名 / 选项 / 分轨数 / 正式项目 / 模型库 / 已选源等）在 1440 与 1280 均完整、不溢出、不换行**。
- **布局/截图/构建（v0.2.2）**：子页签 + **混音台横向轨道行**（左列约 **232–268px**：色点/轨名/M/S/试听/删除 + 子标题 + 响度水平滑块 -60…+6 dB 步 0.5 + 精简「特效」按钮（icon+特效+caret；默认折叠、非默认小圆点、摘要 title/aria 与展开面板）+ 重置；右侧横向长波形（1280≈760 / 1440≈900，可拖）；**Master 横向行**）+ 底部固定操作栏（**68px 单行摘要（chips，无第二行；1280 隐藏次要并 title）、主按钮 42px、次按钮 36px、内容留白 108px、Toast 88px**）+ 等高卡片为新布局；**最终冻结（第 4 轮紧凑左列/长波形）dist `index-Bx6pT2zf.js`（439,495B，sha256 `83508af5…`）/ `style-Csk8zdlT.css`（144,742B，sha256 `0d0547cc…`）/ `index.html`（`37e30979…`）；main `be582dd`（`edee1b8` + docs `e0631da`/`be582dd`）；tag `v0.2.2`（CI run 52319847533）**；本地最终包 dmg 131,773,121B / zip 117,764,697B（SHA-256 见上）；CI Release 6 附件（含 Intel/Windows）大小、SHA-256、冒烟与 Release 状态以 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)、[docs/ELECTRON.md](docs/ELECTRON.md) 与 Release 页面为准（旧 60px/84px/第三轮 `0ukKQ5gD` 中间构建与旧 tag CI 均作废）；截图 01–26（第 4 轮重拍 06/10/22/23/14/26 等；其余 01–14/16/17/21–26 按第 3 轮最终包重拍；沿用 15/18–20 v0.2.1 环境/图标/应用名图；最终清单以 `docs/screenshots/` 与 `QA_REPORT.md` v0.2.2 为准）；**Windows/Intel 未实机、安装包未签名/未公证**。
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

## 验证与测试（v0.2.2 摘要）

- **混音 DSP（后端）**：`tests/test_mixer.py` **13/13**、`tests/test_v022_dsp.py` **8/8**、`tests/test_v02_backend.py` **7/7**、`tests/test_pipeline.py --skip-uvr` **191 passed**；默认/0 输出与旧版**逐位一致**；±12 dB 高频能量、wet=0.5 干湿/混响尾、尾部截断、clamp/错误/日志、tracks+files 均有自动断言；配方与证据见 [MIXER_DSP.md](docs/MIXER_DSP.md)。
- **声像/电平同律**：前端改为 splitter/gainL/R/merger（mono×0.7071 上混），与后端 `_pan_gains` 实测逐值一致（立体声居中 0 dB、单声道居中 −3.01 dB、pan−0.6 → L/R 0/−7.19 dB）；旧 StereoPanner 立体声中心 −3 dB 差异消除；后端 pan 律未变。
- **UI/布局/交互**：QA 在最终冻结 dist（第 4 轮）上执行 flow/layout/interact/desktop/packaged 与模块回归：**flow 563/563、layout 816/816、interact 910/910（0 failed / 0 errors）、desktop 912/912；合并报告 912 checks / 0 fails / 32 modes、26 图**；`test_packaging` 13/13；最终报告/截图清单以 [QA_REPORT.md](docs/QA_REPORT.md) v0.2.2 定稿为准；PM 独立轻量核对（**第 4 轮最终冻结 dist `index-Bx6pT2zf.js`/`style-Csk8zdlT.css`**，证据 `/tmp/pm-v22-evidence5/`）：**底栏固定 68px、主按钮高 42px、单行摘要（无第二行）**；**3 条横向轨道行（1180×88@1440 / 1020×88@1280；展开 194px）**，左列 **243@1440 / 232@1280**、右侧波形 **895@1440 / 746@1280**（高 52；devmgr/frontend 口径；PM 探针 `.ch-wave` 容器 905/756）、重置宽约 33；左响度 `-60…+6 dB` 步 0.5；**「特效」按钮文本恒为「特效」+caret；折叠时 tone 控件不在 DOM；展开后声像 -1…+1 步 0.05 / 透亮度 -12…+12 dB 步 0.5 / 干湿度 0–100% 步 1，同时只展开一轨；非默认小圆点 + title/aria 摘要（`特效 伴奏（声像 左 30%，透亮 +6.0 dB，干湿 30%）`）**；轨道行波形按住拖动 0→0.60（`aria-valuenow=60`）；Master 横向行无特效/重置/M/S；导出 WAV 15.0 s/2,646,044B；1280×800 底栏 68px、无横向滚动（≤1360px 自动隐藏次要 chips：Voice 预设/输出/修复提示、Mix 保存、项目分离转换轨条数；1440 显示）；内容底部留白 108px、Toast 位于底栏上方 88px；**无 JS error**。
- **评审**：[REVIEW.md](docs/REVIEW.md) v0.2.2 **第四轮最终签署（devmgr，22:56，v0.2.2 最终轮）：通过**——底栏 68/42/36/单行/108/88（1440/1280 各 97/97 + 可见窗口 8/8）；横向轨道行/左响度/FX 精简默认折叠（左列 232/243、波形 746/895、行高 88）/Master 行/波形拖动/transport；`test_packaging` 13/13；**收尾项：QA_REPORT v0.2.2 定稿 + tag CI run 52319847533 的 6 附件/Release 回填以落盘/Release 为准**。
- **构建/冒烟**：第 4 轮新本地最终包（22:52，dmg 131,773,121 B / zip 117,764,697 B，SHA-256 见上）已重建；DMG 挂载/拷出启动、zip 解压、无 Python 首启 **13/13**、7 路由@1280×800 无 JS 错误/无横向溢出、`state.version=0.2.2`、`--app-version`=`MusicCover Studio 0.2.2`、app 内 dist 与冻结前端一致；底栏 68/主按钮 42/次按钮 36/单行 24px/内容留白 108/Toast 88；CI 6 附件/冒烟见 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md)；旧 60px/84px 中间构建作废、不提供下载。

## 文档

| 文档 | 看什么 |
|---|---|
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | **新手教程**：从安装到第一首翻唱、工具玩法、FAQ（第一次用先看这个） |
| [docs/INSTALL.md](docs/INSTALL.md) | 安装/打包/运行环境/数据目录/代理镜像/Windows/卸载/排错 |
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
