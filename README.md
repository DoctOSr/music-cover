# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证）· Windows 10/11 构建配置已提供（未实机验证）· **v0.2.1** · [MIT License](LICENSE) · [Releases 下载](https://github.com/Naiteiy/music-cover/releases/latest)

**快速导航**：[能做什么](#能做什么) · [界面与功能](#界面与功能) · [快速开始](#快速开始) · [配置](#配置) · [已知限制](#已知限制) · [文档](#文档)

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
- **Logic 风格混音台**：通道条、M/S、声像、竖直推子、电平、Master、Web Audio 实时试听；导出 WAV（44.1k/16-bit/立体声）或 MP3（320k）。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。转换轨直接以**音色名**（模型名）显示，一眼分清。

## 界面与功能

> 以下均为真实 Electron 截图；全部 21 张在 [docs/screenshots/](docs/screenshots/)。

### 1. 首页与项目列表

| 首页 | 项目列表 |
|---|---|
| ![首页](docs/screenshots/01-home.png) | ![项目列表](docs/screenshots/02-projects.png) |

首页是仪表盘：项目数、RVC 模型数、引擎状态、最近项目与最近任务、四个工具入口、新建项目。项目列表集中管理所有持久项目，可打开、查看阶段进度或删除。顶栏固定显示面包屑、**任务中心**（运行中角标 + 进度/日志浮层）、**引擎状态**与「新建项目」。

### 2. 新建项目（必须上传原唱）

![新建项目](docs/screenshots/03-new-project.png)

- 拖拽或选择原唱文件（`.ncm` / mp3 / wav / flac / m4a 等，或视频自动提取音轨）；`.ncm` 自动解密并读取歌名/歌手。
- 项目名可选（默认用原唱文件名或歌名，最多 60 字），可展开「默认分离选项」，默认勾选「创建后自动开始分离」。
- 创建后自动进入项目详情并开始分离；也可以取消勾选，稍后手动开始。

### 3. 项目详情 · 分离

![项目详情 · 分离](docs/screenshots/04-project-separate.png)

- 选择人声/伴奏模型（MDX HQ3 推荐 / Kim Vocal 2 / HP-Karaoke）、是否去混响、降噪、多人声分轨。
- 进度条 + 阶段 + 实时日志；切到别的阶段或页面任务仍在后台继续。
- 完成后得到伴奏、人声（及可选多人声/合唱轨）；可改选项后「重新分离」（会清空当前片段，原曲保留）。

### 4. 项目详情 · 音色（RVC 换声）

![项目详情 · 音色](docs/screenshots/05-project-voice.png)

- 选择源人声、模型与保存点；每个保存点都能**试听**、**设为当前**；可批量转换所有选中源轨。
- 转换参数：变调、音高算法（`rmvpe`/`fcpe`）、`index_rate`、`protect`；一键「**自然（少电音）**」预设（`protect 0.5` / `index_rate 0.5` / `rmvpe` / 原调）。
- **去电音修复（S/SH 电音，实验性）**：默认开启，可关闭做 A/B；结果显示修复段数（未检出长 S/SH 属正常，不视为失败）；失败会保留转换结果并提示。
- 没有模型时可去「人声训练」训练，或直接**导入自己的 RVC 模型**。

### 5. 项目详情 · 混音与导出

| 项目 · 混音台（Logic 式通道条） | 音色转换结果（去电音 + 音色命名） |
|---|---|
| ![项目混音台](docs/screenshots/06-project-mixer.png) | ![音色转换结果](docs/screenshots/16-tool-voice-result.png) |

- 每轨一个通道条：音色名/轨名、M/S（静音/独奏）、试听、声像、竖直推子、电平、波形、重置；右侧 Master 通道条 + 导出面板。
- 转换轨标题直接显示**音色名**（如 `test01`、`Naiteiy_tain_mic`），源人声与保存点放在子标题；旧数据自动回退兼容。
- 默认保留最新转换轨并静音源人声，避免原声与转换声叠加；可随时取消静音或独奏对比。
- 实时预览音量、声像、静音、独奏、主音量；导出与试听同口径。默认按当前推子与 M/S 导出 WAV 或 MP3 到项目 `exports/`。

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

- **分离台**：上传歌曲 → 临时分离（可换模型/去混响/降噪/多人声），不依赖当前项目。
- **音色转换**：上传一段人声，选模型/保存点直接转换；支持去电音与「自然」预设；结果保存在工作区 `tools/convert/`。
- **人声训练**：上传多段人声（或选项目人声）→ 自动预处理、提取、训练、建索引，并为每个保存点生成试听；可试听/设为当前/用于转换。
- **混音台**：添加多段音频文件（不必是项目）→ 实时混音试听 → 导出到工作区 `exports/`。

### 8. 首启引导、设置与任务中心

| 首次启动 · 运行环境引导 | 设置 |
|---|---|
| ![首启引导](docs/screenshots/12-setup-firstrun.png) | ![设置](docs/screenshots/11-settings.png) |

- **无需先装 Python**：应用可先打开；按引导「安装/修复运行环境」→「一键下载模型」两步完成初始化，进度与日志可查。
- **设置**：UVR / RVC / 多人声 / FFmpeg 引擎状态、缺失依赖一键下载、运行环境安装与修复、工作目录、清理临时工具项目。
- **任务中心**：所有分离/转换/训练/导入/导出任务的进度、日志与失败原因；重任务（分离/转换/训练/导入/试听生成）串行执行。

## 快速开始

### 方式一：安装包（普通用户）

1. 到 **[Releases](https://github.com/Naiteiy/music-cover/releases/latest)** 下载 **`MusicCover.Studio-0.2.1-arm64.dmg`**（约 126 MB；GitHub 会显示点号，本地构建文件名为 `MusicCover Studio-…`）→ 拖入「应用程序」。
2. 首次打开：当前构建**未签名/未公证**，在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
3. 首次启动按引导完成：**安装运行环境**（约 10–40 分钟）→ **下载模型**（约 1.5 GB）；之后即可离线使用。

Windows：Releases 中提供 `MusicCover.Studio-0.2.1-x64-setup.exe` / `MusicCover.Studio-0.2.1-x64-win.zip`（NSIS + zip，**未实机验证**，由 CI 构建）；详见 [docs/INSTALL.md](docs/INSTALL.md)。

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
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

## 文档

| 文档 | 看什么 |
|---|---|
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | **新手教程**：从安装到第一首翻唱、工具玩法、FAQ（第一次用先看这个） |
| [docs/INSTALL.md](docs/INSTALL.md) | 安装/打包/运行环境/数据目录/代理镜像/Windows/卸载/排错 |
| [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md) | 去电音调研：原因、方案、自然预设、A/B 与局限 |
| [docs/PRODUCT.md](docs/PRODUCT.md) | 产品规格：页面/流程/参数/边界/合规 |
| [docs/ELECTRON.md](docs/ELECTRON.md) | 技术架构：Electron/RPC/路径/安全/打包/自动化参数 |
| [docs/QA_REPORT.md](docs/QA_REPORT.md) | 测试报告：真实 Electron 流程、模块回归、证据与风险 |
| [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) | 验收清单 |
| [docs/REVIEW.md](docs/REVIEW.md) | 开发经理评审与结论 |
| [docs/RELEASE_NOTES_v0.2.1.md](docs/RELEASE_NOTES_v0.2.1.md) | v0.2.1 发布说明、下载与 SHA-256 校验 |
| [docs/CONTRACT_V2.md](docs/CONTRACT_V2.md) · [docs/CONTRACT.md](docs/CONTRACT.md) | 前后端契约（v0.2 / v0.1 历史） |

## 许可与致谢

本项目以 **MIT** 许可发布（见 [LICENSE](LICENSE)）。基于/使用以下开源项目：Electron、Vue 3、Vite、[Applio](https://github.com/IAHispano/Applio)、[audio-separator](https://github.com/nomadkaraoke/python-audio-separator)/UVR、sherpa-onnx、ncmdump、FFmpeg；去电音后处理适配自 [RVC_natural](https://github.com/yurij-maruda/RVC_natural)（MIT，见 [third_party/](third_party/)）。完整第三方声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
