# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，自动完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台里对轨、导出。全程本机运行，**音频不上传云端**。

![首页](docs/screenshots/01-home.png)

> macOS 12+（Apple Silicon 实机验证） · Windows 10/11 构建配置已提供（未实机验证） · 版本 v0.2.1 · [MIT License](LICENSE)

## 能做什么

以前做一首 AI 翻唱要拼 `.ncm` 解密、UVR 分离、去混响、RVC 训练/推理、DAW 混音五六个工具，现在收进一个桌面应用：

- **项目线**：新建项目（必须上传原唱）→ **分离 → 音色 → 混音** 三阶段在同一项目页完成，结果持久保存。
- **工具线**：分离台、音色转换、人声训练、混音台四个独立工具，随用随走，不用建项目。
- **换声**：训练自己的 RVC 模型（多文件一键训练、每个保存点可试听/设为当前），或**导入自己的 RVC 模型**（`.pth` + 可选 `.index`/参考音频）。
- **混音**：Logic 式通道条、实时试听、音量/声像/静音/独奏/主音量，导出 WAV/MP3；转换轨直接以**音色名**显示。
- **去电音（实验性）**：可选的 S/SH 电音修复（默认开启、可 A/B）+「自然（少电音）」预设；只修长擦音高频电音，模型与素材仍是第一因素，详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- **本地优先**：无账号、无云上传、无遥测；运行环境与模型装好后可离线使用。

| 项目 · 混音台（Logic 式通道条） | 工具 · 音色转换（含去电音与导入模型） |
|---|---|
| ![项目混音台](docs/screenshots/06-project-mixer.png) | ![音色转换](docs/screenshots/16-tool-voice-result.png) |

更多截图见 [docs/screenshots/](docs/screenshots/)（21 张，均为真实 Electron 截图）。

## 快速开始

### 方式一：安装包（普通用户，推荐）

1. 取 **`release/MusicCover Studio-0.2.1-arm64.dmg`**（约 126 MB；`release/` 是本机构建产物，不入库，可用文末「自己打包」或 GitHub Actions 生成）→ 拖入「应用程序」。
2. 首次打开：当前构建**未签名/未公证**，在「应用程序」里**右键 → 打开**即可（或 系统设置 → 隐私与安全性 → 仍要打开）。
3. 首次启动按界面引导完成两步：**安装运行环境**（约 10–40 分钟）→ **下载模型**（约 1.5 GB）。完成后引擎胶囊变绿，即可离线使用。

Windows：安装包/脚本/CI 已提供（NSIS + zip，未实机验证），见 [docs/INSTALL.md](docs/INSTALL.md)。

### 方式二：源码运行（开发/进阶）

需要 macOS/Windows/Linux、**Node.js ≥ 22.12**、npm、**bun 1.4.2**（构建前端）、git；建议安装 `ffmpeg`。

```bash
npm install
npm run install:web      # 安装前端依赖（bun）
npm run build:web        # 构建前端
npm run electron:dev     # 启动应用
```

已有本机 Python 引擎/模型会自动探测复用；也可按下方「配置」指定路径。

### 方式三：自己打包

```bash
npm run dist:mac         # macOS arm64：app + zip + dmg（输出到 release/）
npm run dist:win         # Windows x64（需在 Windows 或 CI 构建）
npm run dist:mac:all     # macOS arm64 + x64（x64 未验证）
```

打包细节、CI、代理、排错见 [docs/INSTALL.md](docs/INSTALL.md) 与 [docs/ELECTRON.md](docs/ELECTRON.md)。

## 配置

应用默认开箱即用，只有下面几处值得知道（完整说明见 [docs/INSTALL.md](docs/INSTALL.md)）：

| 配置项 | 默认位置 | 说明 |
|---|---|---|
| 工作区数据 | 打包版 `~/Library/Application Support/MusicCover Studio/workspace`；源码 `./workspace` | 项目、歌曲、分离结果、模型、导出文件；可用环境变量 `MUSIC_COVER_DATA` 覆盖 |
| 运行环境 | 打包版 `<userData>/engines`；源码 `./engines` | Python/UVR/Applio 等；首次启动引导安装，可用 `MUSIC_COVER_ENGINES_DIR` 覆盖 |
| 引擎与模型路径 | 设置页，或 `workspace/settings.json` | 可指定 UVR Python、Applio 目录、UVR/RVC 模型目录；对应环境变量 `MUSIC_COVER_UVR_PYTHON`、`MUSIC_COVER_RVC_DIR`、`MUSIC_COVER_UVR_MODELS`、`MUSIC_COVER_RVC_MODELS` |
| 首次启动 | 应用内引导 | ① 安装运行环境 → ② 一键下载模型；进度与日志在设置页 / 首页卡片 |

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
| [docs/CONTRACT_V2.md](docs/CONTRACT_V2.md) · [docs/CONTRACT.md](docs/CONTRACT.md) | 前后端契约（v0.2 / v0.1 历史） |

## 已知限制

- **平台**：macOS arm64 已实机验证；Windows/Linux、Intel、CI 实跑与空机器完整联网首装**未验证**；安装包未签名/未公证。
- **去电音**：实验性，只修复长 S/SH 高频“电子感”，不消除劣质模型/素材的整体机械感（演示模型 `test01` 由合成 TTS 训练，不代表正常效果）。
- **重任务**：同一时间只跑一个分离/转换/训练任务；并行跑多个 RVC 任务会互相卡死。
- **多人声/对唱**：实验性，重叠/和声可能漏检；版权与合规见 [docs/QUICKSTART.md](docs/QUICKSTART.md) §13。
- 完整风险与未验证项见 [docs/QA_REPORT.md](docs/QA_REPORT.md) §10 与 [docs/PRODUCT.md](docs/PRODUCT.md) §8。

## 许可与致谢

本项目以 **MIT** 许可发布（见 [LICENSE](LICENSE)）。基于/使用以下开源项目：Electron、Vue 3、Vite、[Applio](https://github.com/IAHispano/Applio)、[audio-separator](https://github.com/nomadkaraoke/python-audio-separator)/UVR、sherpa-onnx、ncmdump、FFmpeg；去电音后处理适配自 [RVC_natural](https://github.com/yurij-maruda/RVC_natural)（MIT，见 [third_party/](third_party/)）。仅用于处理你合法拥有或已获授权的音频与声音。
