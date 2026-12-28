# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证）· Windows 10/11 构建配置已提供（未实机验证）· **v0.2.2** · [MIT License](LICENSE) · [Releases 下载](https://github.com/Naiteiy/music-cover/releases/latest)

**快速导航**：[能做什么](#能做什么) · [界面与功能](#界面与功能) · [快速开始](#快速开始) · [配置](#配置) · [已知限制](#已知限制) · [文档](#文档)

## v0.2.2 新变化

> 用户反馈三件事：波形不能拖、混音缺「提亮/空间感」、卡片左右高低不齐。v0.2.2 一次补齐：

- **所有预览波形都能按住拖动定位**：分轨/转换轨/源人声/混音通道条/transport 进度条；支持鼠标按住拖动、点击，以及键盘 `←/→/Home/End`。
- **混音台每轨新增「透亮度」与「干湿度」**：透亮度 `-12…+12 dB`（3200 Hz 高架 EQ）；干湿度 `0–100%`（1.2 s 确定性卷积混响，干=1−湿、湿=湿）。**实时预览与导出使用同一配方**，混响尾部按总时长截断，重置按钮一键清零。它们是**确定性 DSP（高架 + 卷积混响），不是 AI 音质修复**，不会把劣质录音变 Hi-Fi。
- **卡片布局重做**：每个页面改为**子页签**（如 转换 | 模型库 | 转换结果、混音 | 导出、训练设置 | 模型与保存点）+ **底部固定操作栏**（主操作始终可见）+ **等高卡片**，不再左右不等高、下方不漂移。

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
- **Logic 风格混音台**：通道条、M/S、声像、竖直推子、电平、Master、Web Audio 实时试听；**每轨「透亮度」（-12…+12 dB 高架）与「干湿度」（0–100% 卷积混响，v0.2.2）**；**波形/transport 可按住拖动定位**；导出 WAV（44.1k/16-bit/立体声）或 MP3（320k）。
- **波形可拖动（v0.2.2）**：所有预览波形（分轨/转换轨/源人声/混音通道/transport）支持鼠标按住拖动进度指针；预览卡片拖动时先暂停、松开从落点播放；混音台播放中实时 seek；键盘 `←/→/Home/End` 同样可用。
- **清晰布局（v0.2.2）**：子页签一次只展示一件事 + 底部固定操作栏（摘要 + 主按钮）+ 等高卡片，1280×800 与 1440×920 均无横向滚动、主操作始终可见。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。转换轨直接以**音色名**（模型名）显示，一眼分清。

## 界面与功能

> 以下为真实 Electron 截图；当前 21 张在 [docs/screenshots/](docs/screenshots/)（v0.2.1 布局；v0.2.2 重拍/新增见下方说明）。
>
> **v0.2.2 截图说明**：v0.2.2 重做了子页签/底栏/通道条控件/卡片布局——**当前 01–21 仍为 v0.2.1 截图**（布局与控件位置不同）；QA 在 v0.2.2 最终包上重拍 `01`–`11`/`14`/`16`/`17` 并新增 `22-mixer-tone-brightness-wet`（透亮度/干湿度）、`23-waveform-drag`（波形拖动）、`24-subtabs-actionbar`（子页签+底栏）、`25-voice-subtabs`、`26-1280x800-voice`（最终清单/沿用图以 `docs/QA_REPORT.md` v0.2.2 为准）。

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

| 项目 · 混音台（Logic 式通道条） | 音色转换结果（去电音 + 音色命名） |
|---|---|
| ![项目混音台](docs/screenshots/06-project-mixer.png) | ![音色转换结果](docs/screenshots/16-tool-voice-result.png) |

- **子页签与底栏**（v0.2.2）：`混音 | 导出`；底部固定操作栏显示 transport（播放/暂停/停止/时间/跳转）+ 导出按钮；混音通道全宽等高排列。
- 每轨一个通道条：音色名/轨名、M/S（静音/独奏）、试听、声像、竖直推子、电平、**透亮度**、**干湿度**、波形、重置；右侧 Master 通道条（仅主音量/电平）。
- **透亮度**（`-12…+12 dB`，默认 0，步进 0.5 dB）：3200 Hz 高架 EQ——正值更亮/更透，负值更闷。**干湿度**（`0–100%`，默认 0，步进 1%）：1.2 s 确定性卷积混响的干湿比（干=1−湿、湿=湿）；0% 为全干，100% 为全湿。**重置**同时还原音量/声像/透亮度/干湿度为 0。
- 实时预览与导出使用**同一 DSP 配方**（高架 → 推子/声像 → 干湿混合），混响尾部按总时长截断、不改变导出时长；导出 WAV/MP3 时把 `brightness_db`、`wet` 一并写入（缺省/0 与旧版逐位一致）。**这是确定性 DSP，不是 AI 音质修复**；效果因素材而异，以主观试听为准（详见 [MIXER_DSP.md](docs/MIXER_DSP.md)）。
- **波形/transport 可拖动**（v0.2.2）：按住通道波形或 transport 进度条拖动即可定位；播放中从新位置继续，暂停时只移动指针；点波形跳转仍可用。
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
- 范围：项目分离结果/转换轨卡片、音色阶段源人声与转换轨卡片、混音台每个通道条波形、混音 transport 进度条（模型库的试听按钮无波形，不在此列）。
- 鼠标：在波形上**按住拖动**即可移动播放指针（`pointerdown` 立即定位并捕获指针，拖动连续跟随）；松手结束。光标为抓取/抓取中，文本不会被选中。
- 预览卡片：播放中按下会先暂停；拖动期间只移动指针/进度；**松开后从新位置播放**；此前未加载/未播放则加载后从落点开始。同一时刻仍只有一个试听。
- 混音台：按住通道波形或 transport 进度条拖动 → **播放中实时 seek 并从新位置继续**；暂停时只移动指针；松手保持当前播放状态；不会重启页面/通道。
- 键盘：聚焦波形/进度条后 `←/→`（或 `↑/↓`）±2%、`PageUp/PageDown` ±10%、`Home/End` 到开头/结尾（保持 `aria` slider 语义与读屏文案）。

**透亮度（`brightness_db`，-12…+12 dB，默认 0，步进 0.5）**
- 3200 Hz 高架 EQ（Q=0.7071 / RBJ S=1）：正值提亮/更透，负值更闷；0 dB 恒等（不改变旧输出）。

**干湿度（`wet`，0–100%，默认 0，步进 1%）**
- 1.2 s 确定性卷积混响（**总长 1.2 s 含 20 ms 预延迟**；噪声 IR 固定种子、指数衰减包络、5 ms 淡入、一阶低通、每声道能量归一化）；**干 = 1−湿、湿 = 湿**线性混合；混响尾部按总时长截断（不延长；短轨湿声可响到总时长，与预览一致）。
- 重置按钮同时还原音量/声像/透亮度/干湿度（0/0/0/0）；每轨显示当前数值；仅作用于该轨（Master 不参与）。
- **实时预览与导出同配方**：Web Audio 链 `高架 → 推子 → 声像 → dry/wet → master`，后端 `export_mix` 用同一配方（`brightness_db`/`wet` 可选字段，越界 clamp、非法数值中文报错、日志记录；`null` 视同缺省 0、数字字符串接受、`bool` 拒绝、muted 轨仍校验参数）。旧调用/缺省/0 与旧输出**逐位一致**（WAV 字节相同）。
- **不是 AI 音质修复**：只是确定性高架 EQ + 卷积混响——能提亮/加空间感，不能修复劣质录音、爆音、跑调或模型电音（去电音见 [DE_ELECTRIC.md](docs/DE_ELECTRIC.md)）。效果主观，建议 A/B 试听后再导出；100% 湿可能盖过人声细节，建议 15–40% 起步。

## 快速开始

### 方式一：安装包（普通用户）

1. 到 **[Releases](https://github.com/Naiteiy/music-cover/releases/latest)** 下载 **`MusicCover.Studio-0.2.2-arm64.dmg`**（约 126 MB；GitHub 会显示点号，本地构建文件名为 `MusicCover Studio-…`）→ 拖入「应用程序」。**附件名/大小/SHA-256 以 Releases 与 [RELEASE_NOTES_v0.2.2.md](docs/RELEASE_NOTES_v0.2.2.md) 为准**（v0.2.1 为上一版本）。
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
- **混音音色（v0.2.2）**：透亮度是 3200 Hz 高架 EQ、干湿度是 1.2 s 确定性卷积混响（干=1−湿），**不是 AI 音质修复/降噪/修音/去电音**；不能修复劣质录音或模型本身的机械感；效果主观，因素材/曲风而异；混响尾部按总时长截断；0 dB/0% 与旧版输出逐位一致；仅作用于通道条（Master 不参与）。
- **波形拖动（v0.2.2）**：仅改变播放/定位位置与试听起点，不改变音频本身；预览卡片拖动会先暂停、松开从落点播放；混音台播放中实时 seek；极小窗口/超长音频下定位精度受波形像素密度限制（可配合时间显示/键盘 `←/→` 微调）；触控/触控笔行为按浏览器指针事件。
- **布局/截图（v0.2.2）**：子页签 + 底部操作栏 + 等高卡片为 v0.2.2 新布局；`docs/screenshots/` 中 v0.2.1 旧图待 QA 重拍替换（以 `QA_REPORT.md` v0.2.2 为准）。
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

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
