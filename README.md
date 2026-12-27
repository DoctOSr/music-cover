# MusicCover Studio

> **你的本地 AI 翻唱工作台（v0.2 · Electron 桌面应用）**：新建项目（上传原唱，含网易云 `.ncm`）→ 分离人声/伴奏 → 去混响/降噪 → 多人声/合唱分轨 → RVC 音色训练与转换 → 混音实时预览与导出；也可以不建项目，直接用「分离台 / 音色转换 / 人声训练 / 混音台」四个独立工具。全程本地运行，**音频不上传云端**，普通用户不用碰命令行。

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**快速导航**：[第一首翻唱](#第一首翻唱7-步速览) · [傻瓜教程](docs/QUICKSTART.md) · [安装指南](docs/INSTALL.md) · [Electron 说明](docs/ELECTRON.md) · [产品说明](docs/PRODUCT.md) · [验收清单](docs/ACCEPTANCE.md) · [测试报告](docs/QA_REPORT.md) · [v0.2 契约](docs/CONTRACT_V2.md)

---

## 这是什么

想做一首 AI 翻唱，通常要拼五六个工具：`.ncm` 解密、UVR 分离、去混响、多人声分离、RVC 训练/推理，最后再到 DAW 里对轨混音——每一步都有独立的安装、路径、参数和报错。

**MusicCover Studio v0.2.1** 把这些能力收进一个 **Electron 桌面应用**，并把使用方式分成两条主线：

```
项目线（完整做一首歌，持久保存）
  首页 → 新建项目（上传原唱）→ 项目详情：分离 → 音色 → 混音 → 导出
工具线（临时用一下，不建项目）
  分离台 / 音色转换 / 人声训练 / 混音台
```

- **Electron 桌面应用**：原生窗口 + 内嵌 H5 界面；H5 通过桥接调用本机 Python 引擎（stdio 通信，**不使用自建 Python Web 后端、无 HTTP API 端口、不用打开浏览器**）。macOS 保留系统红绿灯；Windows/Linux 无边框 + 自绘窗口按钮；**自绘顶栏**统一放品牌、面包屑、任务中心、引擎状态与新建项目。
- **本地优先**：歌曲、分离结果、模型、导出文件都在你的电脑上；没有账号、没有云上传、没有遥测。运行环境与模型下载完成后可离线使用。
- **开箱引导**：即使电脑上还没有 Python/引擎，应用也能打开并引导你一键安装运行环境、下载模型（不再启动即报错）。
- **跨平台**：macOS（Apple Silicon 实机验证；未签名 dmg 首次打开需右键「打开」）与 Windows 10/11 x64（构建配置/脚本/CI 已提供，**本轮未实机验证**）；Linux 源码可运行但未验证、不提供安装包。

### 界面预览
> **v0.2.1 增量（本次用户反馈）**：① 转换轨/转换结果统一以**音色名**（模型名，如 `test01`）命名；② 音色阶段与音色转换新增**去电音修复（S/SH 电音，实验性）**复选框（默认开启、可关）与「**自然（少电音）**」预设（`protect 0.5` / `index_rate 0.5` / `rmvpe`），并给出 A/B 步骤与局限（见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)）；③ 菜单栏/关于/打包 Dock/任务栏应用名统一 **MusicCover Studio**（不再显示 Electron）；④ 新**极简石墨图标**（银白 5 栏声波 + 中间一条 Logic 蓝，无圆环/星弧/投影）；⑤ 版本 **0.2.1**，截图由 QA 在最终 dist 重拍后校准。


> 以下为 Electron 应用截图（**v0.2.1 最终 dist `index-C8uay1ls.js` / `style-D20E0S05.css`（22:52，frontend 冻结）**；**QA 已在最终 dist 重拍/新增：最终 21 张 = 01–21**——更新 `01/02/05/06/08/11/12/13/14/16/17`，新增 `19-new-icon.png`（极简图标对照）、`20-menubar-appname.png`（**打包 app** 菜单栏 MusicCover Studio）、`21-menubar-dev-electron.png`（dev 菜单栏仍 Electron 对照）；`03/04/07/09/10/15/18` 沿用 v0.2.0 图（内容未受 v0.2.1 影响，页脚 v0.2.0）；About 面板未截图；清单见 `docs/QA_REPORT.md` §0.1.6/§11.1；旧 v0.1 与早期多彩版截图已归档替换）。

| 首页 | 项目列表 |
|---|---|
| ![首页](docs/screenshots/01-home.png) | ![项目列表](docs/screenshots/02-projects.png) |
| **新建项目（必须上传原唱）** | **项目详情 · 分离** |
| ![新建项目](docs/screenshots/03-new-project.png) | ![项目详情·分离](docs/screenshots/04-project-separate.png) |
| **项目详情 · 音色** | **项目详情 · 混音** |
| ![项目详情·音色](docs/screenshots/05-project-voice.png) | ![项目详情·混音](docs/screenshots/06-project-mixer.png) |

| 工具 · 分离台 | 工具 · 音色转换 |
|---|---|
| ![工具·分离台](docs/screenshots/07-tool-separate.png) | ![工具·音色转换](docs/screenshots/08-tool-voice.png) |
| **工具 · 人声训练** | **工具 · 混音台** |
| ![工具·人声训练](docs/screenshots/09-tool-train.png) | ![工具·混音台](docs/screenshots/10-tool-mixer.png) |
| **设置** | **导入 RVC 模型（弹窗）** |
| ![设置](docs/screenshots/11-settings.png) | ![导入RVC模型](docs/screenshots/17-import-model-dialog.png) |
| **工具 · 音色转换结果** | **任务中心 / 首启引导等** |
| ![工具·音色转换结果](docs/screenshots/16-tool-voice-result.png) | 见 `docs/screenshots/`：`12-setup-firstrun.png`、`13-window-desktop.png`、`14-1280x800.png`、`15-task-center.png`、`18-import-model-result.png` 等（QA 最终清单） |

> 截图清单：`01-home`、`02-projects`、`03-new-project`、`04-project-separate`、`05-project-voice`、`06-project-mixer`、`07-tool-separate`、`08-tool-voice`、`09-tool-train`、`10-tool-mixer`、`11-settings`、`12-setup-firstrun`、`13-window-desktop`、`14-1280x800`、`15-task-center`、`16-tool-voice-result`、`17-import-model-dialog`、`18-import-model-result`、**`19-new-icon`（极简图标对照）、`20-menubar-appname`（打包菜单栏=MusicCover Studio）、`21-menubar-dev-electron`（dev 菜单栏仍 Electron，限制说明）**；最终 21 张（01–21），以 `docs/screenshots/` 实际文件与 `docs/QA_REPORT.md` §0.1.6 / §11.1 为准。
>
> **v0.2.1 极简新图标**（`build/icon.png` 1024 + brand-icon/favicon 512/128/64/32；`19-new-icon.png`）；**菜单栏实测**：`20-menubar-appname.png`（打包 app = `MusicCover Studio 编辑 窗口 帮助`）、`21-menubar-dev-electron.png`（dev 源码运行仍 Electron；见 INSTALL/ELECTRON §8.1）：
>
> ![v0.2.1 极简新图标](docs/screenshots/19-new-icon.png)

### 两条主线一览

| | 项目（工作区） | 独立工具 |
|---|---|---|
| 适合 | 完整做一首翻唱、保留每一步结果 | 临时分离一首歌 / 换一段人声 / 训个模型 / 混几段音频 |
| 入口 | 首页/项目列表 → 新建项目/打开项目 | 侧边栏「工具」四个页面 |
| 产出 | 原曲、stems、转换轨、项目导出（`projects/<id>/`） | 临时分离结果（不入项目列表）、转换 wav、模型、混音导出（`exports/`） |
| 生命周期 | 持久保存，直到你删除 | 会话内保留（切页/重启可恢复）；可在工具页或设置页清理 |

### 功能亮点

- **Electron 桌面体验**：自绘顶栏（mac 红绿灯留白 / Windows 自绘最小化·最大化·关闭）、面包屑、任务中心（运行中角标 + 浮层进度/日志）、引擎状态胶囊、新建项目按钮；**v0.2.1 极简石墨图标**——深石墨圆角底 + 银白 5 栏声波、仅中间一栏 Logic 蓝（无圆环/星弧/蓝弧/投影），贯穿 Dock/任务栏/关于/顶栏/侧边栏；**应用名统一 MusicCover Studio**（**打包 app** 的菜单栏顶层/关于/Dock/任务栏/Info.plist/进程名均为 MusicCover Studio；**源码 dev 运行**时 macOS 菜单栏顶层/Dock/切换器仍显示 Electron（Electron.app bundle 名限制；仅自定义菜单项「关于 MusicCover Studio…」与 About 面板为 MusicCover Studio）；**验收以打包 `.app`/dmg 为准**，见 INSTALL §3.1/ELECTRON §8.1；`20-menubar-appname.png`=打包菜单栏、`21-menubar-dev-electron.png`=dev 对比）。
- **Apple Logic Pro 风格界面**（用户要求改版）：中性深灰面板、扁平控件、细发丝分隔、**单一 Logic 蓝 `#4DA3FF`** 强调、系统字体、紧凑专业；**无紫青渐变/毛玻璃/霓虹**；混音台为 Logic 式**通道条**（M/S、声像、竖直推子、电平条、Master 通道条；**转换轨标题=音色名**）；正文最小 11px、100% 缩放、1280×800 可用且无横向滚动。
- **转换轨以音色名命名（v0.2.1）**：项目与工具的转换结果不再显示「人声（已去混响/降噪）→ 模型」这类长源名，而是直接以**音色名（模型名）**显示（如 `test01`、`Naiteiy_tain_mic`）；源人声/保存点/参数放在子标题或来源信息里；旧 workspace 数据（label 含 `→`）自动取箭头后的音色名，无 `model_label` 时回退 `model_id`/「转换轨」；混音通道条/结果列表/选择器统一。
- **去电音（v0.2.1 新增，实验性）**：项目「音色」阶段与「音色转换」工具的转换面板新增复选框「**去电音修复（S/SH 电音，实验性）**」（**默认开启、可关闭做 A/B**）与「**自然（少电音）**」一键预设（`protect=0.5` / `index_rate=0.5` / `rmvpe` / 变调 0）；只修长 S/SH 擦音的高频电音，**不消除模型/素材本身造成的整体机械感**（模型与素材仍是第一因素）；失败自动回退不影响换声；详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- **新建项目必须上传原唱**：支持 `.ncm`（自动解密为 mp3、项目名自动取元数据歌名）与 mp3/wav/flac/m4a 等，以及常见视频（mp4/mkv/mov 自动提取音轨）；可改项目名（≤60 字）、预设分离选项、默认创建后自动开始分离并进入项目详情。
- **项目详情三阶段串联**：分离 → 音色 → 混音，同一页面内切换；项目上下文不丢，任务后台继续。
- **四个独立工具**：分离台（临时分离，不建项目）、音色转换（上传一段人声直接转换）、人声训练（多文件一键训练 + 保存点试听）、混音台（添加多段音频实时混音导出）。
- **导入自己的 RVC 模型**：在人声训练模型列表、音色转换工具、项目音色阶段都能点「导入模型」——选 `.pth`（可多个）+ 可选 `.index` + 可选参考音频，导入后即可试听保存点、设为当前、用于转换；同名不可覆盖。
- **保存点试听/设为当前**：项目「音色」阶段与「音色转换」工具都能试听每个保存点；训练完成的模型自动带 12 秒试听；导入模型可用参考音频/当前人声生成试听；设为当前后全局默认使用。
- **一键训练**：多段人声素材 → 预处理→提取→训练→索引→每个保存点试听全自动；训练失败保留已生成保存点（标记未完成）。
- **混音所见即所得**：Web Audio 实时预览；音量/声像/静音/独奏/主音量；默认静音源人声避免与转换轨叠加（**转换轨标题=音色名**）；导出与监听同口径（WAV 44.1k/16-bit/立体声；MP3 320kbps）。
- **运行环境引导**：无 Python 也能开窗；设置页一键安装/修复运行环境（`run_setup`，约 10–40 分钟，含日志/进度）与一键下载模型（约 1.5 GB）。
- **失败可读**：任务失败给「发生了什么 + 怎么办」，日志可查，不白屏；退出/关窗会清理子进程（运行任务时请勿关闭应用）。
- **临时会话可清理**：设置页「清理临时工具项目」/清理缓存；工具页可清空临时结果；不误删持久项目/模型。

---

## 系统要求

| 项目 | 要求 |
|---|---|
| 操作系统 | **macOS 12+**（Apple Silicon 实机验证；Intel 未验证；未签名 dmg 首次需右键「打开」）；**Windows 10/11 x64**（安装包/脚本/CI 已提供，**未实机验证**）；Linux 源码可运行、未验证、无安装包 |
| 内存 | 建议 **16 GB**（8 GB 可做分离/转换，训练容易内存不足；一次只跑一个重任务） |
| 磁盘 | 建议预留 **10 GB 以上**（Electron 应用约 200–300 MB + 运行环境/模型约数 GB + 每首歌数百 MB + 训练模型/训练集/工具输出） |
| 网络 | 首次安装运行环境（约 10–40 分钟）与下载模型（约 1.5 GB）需要联网；之后可离线使用（国内可用 hf-mirror 镜像，见 `docs/INSTALL.md`） |
| 仅源码运行 | **Node.js ≥ 22.12**（Electron 45 要求）、npm、**bun 1.4.2**（仅构建前端）、git；`ffmpeg`（建议）；首次 `npm install` 会下载 Electron |
| 安装包用户 | 不需要 Node/Python：应用会引导安装运行环境到用户目录；`ffmpeg` 建议安装（或由运行环境脚本处理，见 INSTALL） |

> Apple Silicon 的 MPS 加速由引擎自动使用；同一时间只建议跑一个重任务（分离/转换/训练/试听生成），两个 RVC 任务并行会互相卡死（见「已知限制」）。Windows 有 NVIDIA 显卡可在安装运行环境时选 CUDA 版 Applio（否则 CPU 运行，训练较慢）。

---

## 安装与启动

> **零基础用户请直接看 [docs/QUICKSTART.md](docs/QUICKSTART.md)（从下载到出第一首翻唱）**；完整安装/打包/代理/Windows/排错见 [docs/INSTALL.md](docs/INSTALL.md) 与 [docs/ELECTRON.md](docs/ELECTRON.md)。

### 方式一：安装包（推荐普通用户）

**macOS**

1. 获取构建产物：`release/MusicCover Studio-0.2.1-arm64.dmg`（约 126MB；推荐）或 `...-arm64.zip`（约 113MB）；也可直接运行未打包的 `release/mac-arm64/MusicCover Studio.app`（约 265MB）。构建方式见下「方式三」。**最终产物（v0.2.1，按最终 dist `index-C8uay1ls.js` 重打包；`release/` 仅 0.2.1，旧 0.2.0 已清）**：`MusicCover Studio-0.2.1-arm64.dmg` 131,730,666B / 126 MiB，sha256 `5a56708418437125f799680742b0157e071726891f329e76a48d704e2ce1c982`；`…-0.2.1-arm64.zip` 117,732,109B / 112 MiB，sha256 `999028474855ea5578def77df6c4ee23a37fa29ed0b2c38029e042b8a21a3d51`（dmg 由 `scripts/make_dmg.sh` + `hdiutil` 生成、只读挂载含 app + Applications 软链；实测 DMG 挂载/zip 解压/无 Python 首启 13/13/真实 UI 7 路由/打包 `lsappinfo`=MusicCover Studio）。
2. 双击 dmg → 把 **MusicCover Studio** 拖入「应用程序」→ 推出 dmg。
3. 首次打开：因当前构建**未签名/未公证**，系统可能提示「无法验证开发者」→ 在「应用程序」里**右键（Control-点击）应用 → 打开 → 再点打开**；或到「系统设置 → 隐私与安全性」点「仍要打开」。
4. 首次启动后按界面引导安装运行环境并下载模型（见下「首次启动后」）。

**Windows**

1. 获取 `release/MusicCover Studio-0.2.1-x64-setup.exe`（或 `-x64-win.zip` 免安装版；以实际构建为准；**本机 mac 不产 Windows 包**，需在 Windows 或 CI 构建）。
2. 运行安装器（NSIS：可选安装目录、创建桌面/开始菜单快捷方式；可设置是否安装后立即运行）；SmartScreen 可能提示未知发布者 → 选择「更多信息 → 仍要运行」。
3. 首次启动按引导安装运行环境并下载模型。
> Windows 实机未验证：窗口自绘按钮、安装运行环境（PowerShell 脚本/Applio CUDA/CPU）、路径与杀软兼容等风险见 `docs/INSTALL.md` 与 `docs/QA_REPORT.md`；如遇问题请保留日志反馈。

### 方式二：源码运行（开发/进阶；macOS 开发机）

需要 **Node.js ≥ 22.12**（Electron 45 要求）、npm、**bun 1.4.2**（仅构建前端）、git；建议先装 `ffmpeg`。

```bash
cd music-cover
# 1) 安装依赖（根 + web）并构建前端
npm install
npm run install:web          # = cd web && bun install --frozen-lockfile（需先装 bun 1.4.2）
npm run build:web
# 2) 启动 Electron（首次会下载 Electron 运行时）
npm run electron:dev
# 或：bash scripts/start_macos.command（会检查 Electron 与 web/dist，缺依赖给指引）
```

- 开发机若已有本机引擎（`../envs/uvr`、`../rvc/Applio`、`../models/*`），应用会自动探测并复用；也可用 `MUSIC_COVER_DATA` / `MUSIC_COVER_ENGINES_DIR` 或 `workspace/settings.json` 指定（见 `docs/INSTALL.md`、`docs/ELECTRON.md`）。
- `scripts/dev_run_macos.sh` 为开发机便捷入口（自动以 `../envs/uvr/bin/python` 作后端）；`scripts/setup_macos.sh` 等环境安装脚本仍可用于手动/开发场景（详见 INSTALL）。
- 不带 Node 的纯用户不需要这一步，直接用安装包即可。

### 方式三：自己打包（macOS / Windows）

```bash
npm run dist:mac       # macOS arm64：build:web → electron-builder zip → make_dmg.sh(hdiutil) → release/…-arm64.dmg + …-arm64.zip
npm run dist:mac:zip   # 只出 app + zip（不产 dmg）
npm run dist:mac:all   # arm64 + x64（x64 未验证）
npm run dist:win       # Windows x64：release/…-x64-setup.exe + …-x64-win.zip（需在 Windows/CI 构建）
npm run make:dmg       # 仅把已有 release/mac-arm64/*.app 打成 dmg（hdiutil，约 10 秒）
npm run dist:mac:dir   # 只出未打包 .app（调试用）
```

- 产物输出到 `release/`（不提交仓库）；`build/icon.*` 为图标资源（由 `npm run build:icons` 从 `build/icon.svg` 生成）。**DMG 说明**：electron-builder 原生 dmg 目标在受限网络下会卡在下载 `dmgbuild`，故 `dist:mac` 改为「electron-builder 出 `.app`+zip → `scripts/make_dmg.sh`（`hdiutil`）出 dmg」；`dist:mac:eb-dmg` 保留原生 dmg 作为可选；CI 同样走 zip + `make_dmg.sh`。
- `.github/workflows/build.yml` 提供 macOS + Windows 的 CI 构建与 artifacts 上传（Windows 首次跑通待确认）。
- 打包版**不包含** Python 引擎与模型（不打包 `engines/`、`workspace/`、`models/`），首次使用需联网安装运行环境与下载模型。

### 首次启动后：安装运行环境 + 下载模型

首次启动（尤其安装包/新电脑）需要两步，界面会分别引导：

1. **安装运行环境**：首页/设置显示「运行环境尚未安装」→ 点「安装/修复运行环境」（`run_setup`）。应用会在后台把 Python 依赖、UVR、Applio 安装到引擎目录（约 **10–40 分钟**，视网络；日志在 `userData/logs/setup.log`）。完成后会自动重新探测并连接后端（无需手敲命令；若未刷新可点「刷新/重新检测」或重启应用）。**运行中不要关闭应用**。
2. **下载模型**：运行环境就绪后，到「设置」→「缺失依赖（N 项）」→ 点「一键下载全部（N 项）」（UVR 五类 + RVC 预训练 + 多人声离线模型，完整约 **1.5 GB**）。完成后引擎胶囊变绿、全部就绪。
3. 之后即可离线使用（模型下载完成后）。若安装失败/网络受限：查看日志尾部与 `docs/INSTALL.md` 的代理/镜像/手动安装章节；可重试或手动执行安装脚本。

---

## 第一首翻唱（7 步速览）

> 详细图文步骤、工具页玩法、参数小抄与 25+ FAQ 见 **[docs/QUICKSTART.md](docs/QUICKSTART.md)**。

1. **新建项目**：首页/项目列表点「新建项目」（或顶栏按钮）→ **上传原唱**（`.ncm`/mp3/wav/flac 等；可拖拽或选择文件）→ 可改项目名、展开分离选项；保持「创建后自动开始分离」→ 点「创建项目」。
2. **项目详情 · 分离**：自动跳到项目详情并显示分离进度 → 完成后试听「伴奏」与「人声（已去混响/降噪）」；对唱/多人歌可在分离前勾选「多人声分轨」。
3. **项目详情 · 音色**：没有可用模型？点「去人声训练」→ 在「人声训练」上传/使用项目人声素材训练（建议 10–30 分钟干净人声）→ 逐个试听保存点 → 设为当前 → 回项目音色阶段；已有模型则直接选模型/保存点（可试听）→ 转换面板保持「**去电音修复（S/SH 电音，实验性）**」勾选（默认）→ 点「转换为所选音色」。转换完成后转换轨以**音色名**（模型名，如 `test01`）显示。
4. （可选）**高级参数与去电音**：变调（男→女 +12 / 女→男 -12 起步）、索引相似度、清辅音保护、F0（rmvpe/fcpe）；觉得电音/金属感重先点「**自然（少电音）**」预设（rmvpe + index_rate 0.5 + protect 0.5 + 原调），再按需微调；去电音复选框可关掉做 A/B（详见下文与 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)）。
5. **项目详情 · 混音**：默认保留「伴奏 + 转换轨」并静音源人声（互斥提示）→ 转换轨标题即**音色名**（模型名，如 `test01`），便于区分不同模型 → 调音量/声像，用独奏逐轨检查，点击波形跳转。
6. **导出**：选 WAV（无损）或 MP3（体积小）→ 点「导出混音（WAV/MP3）」→ 完成后点「在 Finder 显示」（Windows 为资源管理器）拿到 `projects/<项目>/exports/mix_<时间戳>.<ext>`。
7. **（可选）清理**：不需要的项目在项目列表删除（原曲/结果/导出一并删）；临时工具结果在设置页「清理临时工具项目」清理。

> 只想临时用一下？直接去侧边栏「工具」：分离台（不建项目临时分离）、音色转换（上传一段人声直接转换）、人声训练（多文件训练音色）、混音台（添加多段音频混音导出）。工具页结果不会进入项目列表，详见下文与 QUICKSTART。

---

## 页面与流程

### 顶栏工具栏（全应用固定）

- 左：macOS 红绿灯留白（约 78px，`hiddenInset`） / Windows·Linux 品牌图标；品牌图标 + **MusicCover Studio**（点击回首页）。
- 中左：**面包屑**——首页 `工作区 / 首页`、项目列表 `工作区 / 项目`、新建项目 `项目 / 新建项目`、项目详情 `项目 / <歌名> / <阶段>`、工具 `工具 / <名称>`、设置 `设置`。
- 右：**新建项目**（首页/项目列表）、**任务中心**（运行中角标 + 浮层：最近任务/进度/阶段/日志）、**引擎状态胶囊**（全部就绪 / 缺依赖 / 未就绪 → 去设置）、Windows/Linux 的**最小化 / 最大化·还原 / 关闭**（macOS 用系统红绿灯）。
- 顶栏空白处可拖动窗口；按钮/胶囊/面包屑等可点击；任务运行中顶部可见进度。

### 项目详情 · 三阶段

- **分离**：模型（MDX HQ3 推荐 / Kim Vocal 2 / HP-Karaoke）、去混响、降噪、多人声分轨；进度/阶段/日志；结果卡片（波形/试听/删除）；重新分离需确认（清空旧结果含转换版本）；中间文件自动清理。多人声：对唱/多人→人声 A/B + 合唱/重叠；单人/缺模型自动降级；同时发声的合唱无法拆成两条独立声部（见「合唱/重叠轨」）。
- **音色**：源人声（人声/人声 A/B/合唱，可多选）→ 模型/保存点（试听/生成试听/设为当前）→ 高级参数 + **去电音修复复选框（默认开启）** +「自然（少电音）」预设 → 转换；**转换轨/结果以音色名（模型名）命名**（如 `test01`；旧数据含 `→` 取箭头后名称，回退 `model_id`/「转换轨」）；同一源+同一模型只保留最新结果（替换），不同模型可并存；无模型空状态引导去「人声训练」；缺引擎/预训练引导设置。
- **混音**：Logic 通道条——自动载入全部音轨（每轨：轨道名/色点、M/S、声像、竖直推子+电平条、波形、试听/移除/重置）+ Master 输出通道条 + transport bar；**转换轨的轨道名=音色名（模型名，如 `test01`），源人声信息在子标题**（通道条中转换轨按创建时间排列、位置不固定；不同模型以音色名区分）；有转换轨时默认保留最新转换轨 + 静音源人声（互斥）；导出 WAV/MP3 到项目 `exports/`；导出结果卡可「在 Finder 显示」。

### 四个独立工具

| 工具 | 做什么 | 结果去哪 |
|---|---|---|
| **分离台** | 临时分离一首歌（选项同分离）；可重跑/清空；最近临时结果 | 临时项目（`ephemeral`，**不进项目列表**）+ 结果可试听/在 Finder 显示；设置可清理 |
| **音色转换** | 上传一段人声 + 选模型/保存点（可试听/生成/设为当前）→（可勾选「去电音修复」，默认开；可点「自然（少电音）」预设）→ 转换为新文件 | `workspace/tools/convert/convert_<时间戳>_<model_slug>.wav`（44.1k 单声道；中文模型名用 `m<hash6>`）；结果卡标签=**音色名**；可试听/在 Finder 显示/「再转换一份（覆盖同路径）」/「清空结果列表」；换模型或保存点再转生成新文件；不建项目 |
| **人声训练** | 多文件上传（或从项目预载）→ 一键训练 → 保存点试听/设为当前/删除模型 | 模型进入全局模型列表（项目音色阶段/音色转换可用；持久）；训练集在 `workspace/datasets/<模型名>/` |
| **混音台** | 添加多段音频 → 实时调音 → 导出 | `workspace/exports/mix_<时间戳>.wav/.mp3`；不写项目 |

**工具页临时会话规则**：不显示/不影响项目；工具页列表与参数会记住（切页/重启回来可继续，若临时文件仍在）；分离台临时项目不进项目列表/首页统计；训练模型是持久资产（不随临时清理删除）；设置页可「清理临时工具项目」/清理缓存；输出文件保留至手动删除或按实现清理（文档/页面会说明）。

### 运行环境与首启引导

- 应用启动时检测本机 Python/引擎；**找不到 Python 也能打开窗口**：首页/设置显示「运行环境尚未安装」+ 安装按钮/命令/文档链接；顶部胶囊显示未就绪；分离/转换/训练等不可用时给出原因与下一步。
- 设置页「运行环境」显示 Python/UVR/RVC/多人声/FFmpeg 状态、`runtime_info`（Python 路径/app_dir/data_dir/engines_dir）；「安装/修复运行环境」→ 后台安装（进度/日志尾部/状态 idle|running|done|error）；完成后自动重新探测/惰性重连；失败可重试/按 INSTALL 手动。
- 模型缺失（运行环境已装但模型未下）：顶部横幅/胶囊「缺依赖 / N 项待下载」→ 设置「缺失依赖（N 项）」→「一键下载全部（N 项）」；下载完成自动重检。
- **安装运行环境 ≠ 下载模型**：先装引擎环境，再下载模型，两步都完成才可分离/转换/训练。

---

## 导入自己的 RVC 模型（v0.2 新增）

不需要手动翻目录：应用内提供**「导入模型」**，三个入口都能用——**人声训练 → 模型列表**、**工具·音色转换**、**项目详情 → 音色阶段**。

**导入流程**

1. 在任一入口点「导入模型」→ 弹出导入对话框。
2. 填写 **模型名**（可选；留空默认取第一个 `.pth` 文件名，自动去掉常见 `_e_...s` 后缀）。
3. 选择 **`.pth`**（必选，可多选；同一模型的多个保存点可一次导入）。
4. 选择 **`.index`**（可选；与模型配套的检索索引，影响「索引相似度」）。
5. 选择 **参考音频**（可选；一段干净人声；**选了会在导入任务里自动给每个保存点生成 12 秒试听**——属重任务，与训练/转换串行；不选则导入不推理、无试听，之后可用「生成试听」+ 当前人声/项目人声生成）。
6. 提交 → 成功后模型立即出现在模型库/下拉（来源显示「导入模型」）；有参考音频时自动生成 12 秒试听（无参考则显示「暂无试听」，可稍后生成）；之后可逐个试听保存点、设为当前、用于转换。
7. 不需要的导入模型可在模型列表删除（确认后删模型目录；不删训练集/项目转换轨/工具输出）。

**文件要求**

- **`.pth`**：RVC 推理用模型权重，通常 50MB+；需与 Applio 推理格式兼容（常见 RVC v2 40k）。训练断点 `G_*.pth`/`D_*.pth` 不是推理模型，不能导入/不会被列出；损坏/截断/非 RVC 的 `.pth` 会被拒绝并提示「不是有效的 RVC 模型」。
- **`.index`**（可选）：与模型配套的检索索引；保留原文件名；没有索引模型也能用，只是「索引相似度」不起作用。
- **参考音频**（可选）：任意干净人声（建议 12 秒以上、无伴奏/少混响），用于生成保存点试听；不是模型的一部分，不会改变模型推理效果。
- **多保存点**：一次导入多个 `.pth` 时，每个 `.pth` 成为一个保存点（`*_e_*s.pth` 显示「第 N 轮 · step M」，其他按文件名主干显示）；同名文件自动加后缀不覆盖。
- **同名/命名规则**：**不允许覆盖已有模型**——若模型名已存在（自训练或已导入），会提示「模型已存在」，请改个名字或先删除旧模型。自定义模型名走与训练一致校验：**非法字符、路径分隔符、`G_`/`D_` 前缀、保留名、`.pth` 后缀会被直接中文拒绝（不做替换）**；留空则自动取首个 `.pth` 主干并去掉 `_e_...s` 后缀。
- **文件暂存**：选择文件后 Electron 会把它们复制到工作目录 `uploads/picked_<id>/` 再导入（后端只接受工作目录内路径）；大文件请等待选择/复制完成。
- **兼容手动放置**：仍可把模型文件夹手动放进 RVC 模型目录（见下）后刷新/重开应用扫描；但**推荐用应用内导入**。

**版权与授权（重要）**：只能导入**你自己训练的模型**或**已获明确授权**的 RVC 模型；不要导入来源不明或他人未授权的音色模型。导入与使用须遵守 [版权与合规](#版权与合规请务必阅读) 与 Applio 使用条款；因模型来源/授权问题产生的后果由使用者承担。

**手动放入模型目录（备选/进阶）**

- 模型目录：默认 `<workspace>/models/rvc/`（dev：`repo/workspace/models/rvc`；安装包：`~/Library/Application Support/MusicCover Studio/workspace/models/rvc` 或 `%APPDATA%\MusicCover Studio\workspace\models\rvc`；以「设置」页显示/配置的目录为准）。
- 目录结构：

```
<RVC 模型目录>/
└── 模型名/                      # 目录名 = 模型名
    ├── 模型名_20e_123s.pth      # 推理保存点：<名字>_<轮>e_<步>s.pth（必需）
    ├── 模型名_10e_61s.pth       # 其他保存点（可选）
    ├── 模型名.index             # 检索索引（可选）
    ├── model_info.json          # 可选
    └── previews/                # 试听（可选；没有可在应用内「生成试听」）
```

- 扫描规则：列出 `*_e_*s.pth` 与导入模型里的推理 `.pth`；`G_*.pth`/`D_*.pth` 不列出；按轮次/文件名排序；有 `.index` 支持索引相似度；设置页可查看/打开目录。通过「导入模型」或手动放入的模型，来源显示「导入模型」。

## 文件保存在哪里
**转换轨命名与去电音（v0.2.1）**：项目转换轨与工具转换结果以**音色名（模型名）**命名（如 `test01`）；项目混音的通道条标题即音色名，源人声/保存点在子标题。转换面板新增「去电音修复（S/SH 电音，实验性）」复选框（默认开启）与「自然（少电音）」预设；A/B 时先导出/复制首版再关开关重转（同源同模型会替换旧轨；不同模型可并存），或换模型对比。详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。


- **安装包版**：`<userData>/workspace/`、`<userData>/engines/`、`<userData>/logs/`。macOS userData = `~/Library/Application Support/MusicCover Studio/`；Windows = `%APPDATA%\MusicCover Studio\`（以设置页/`docs/ELECTRON.md` 为准）。
- **源码/dev**：默认 `repo/workspace/`、`repo/engines/`（可用 `MUSIC_COVER_DATA`、`MUSIC_COVER_ENGINES_DIR` 覆盖；本机已有引擎可自动探测）。

```
<userData 或 repo>/
├── workspace/
│   ├── projects/<项目>/       # 原曲、stems、转换轨、项目导出（exports/）、project.json
│   │                          # 临时工具项目（ephemeral）也在此，但不进项目列表
│   ├── tools/convert/         # 工具·音色转换输出
│   ├── exports/               # 工具·混音台导出
│   ├── models/{uvr,rvc,diarization}/  # 模型（RVC 预训练在 engines/Applio/rvc/models）
│   ├── datasets/<模型名>/     # 训练集（可手动清理）
│   ├── cache/audio/           # 预览缓存（可清理）
│   ├── uploads/               # 上传/暂存文件
│   ├── logs/                  # 训练/任务日志
│   └── settings.json
├── engines/                   # 运行环境：app-venv / uvr-venv / Applio
└── logs/                      # setup.log（运行环境安装）、python.log（后端 stderr）
```

- 分离/训练中间产物自动清理；`stems/` 只保留最终音轨；训练模型目录只保留 pth/index/试听/reference/配置（中间产物与 G_/D_ 清理）；训练集保留可手动清理。
- **导入模型**存放到 `workspace/models/rvc/<模型名>/`（pth/index/reference.wav/previews）；与手动放入的模型共用模型库；删除模型不删训练集/项目转换轨/工具输出。
- **项目导出**：`projects/<项目>/exports/mix_<时间戳>.<ext>`；**工具导出**：`workspace/exports/mix_<时间戳>.<ext>`。
- 删除项目删项目目录（不删模型/训练集/工具输出）；删除模型删模型目录（不删训练集/项目转换轨/工具输出）；设置页可清理临时工具项目/缓存。
- 卸载：删除应用 + `<userData>`（Windows 安装器默认卸载不删 userData，需手动清理）；保留模型可备份 `workspace/models/rvc`。

---

## 常见问题（精选）

> 完整排查见 [docs/QUICKSTART.md](docs/QUICKSTART.md) 与 [docs/INSTALL.md](docs/INSTALL.md)。

- **首次打开提示「无法验证开发者」/ SmartScreen？** 当前构建未签名：macOS 在「应用程序」右键应用 →「打开」→ 再点「打开」（或系统设置 → 隐私与安全性 → 仍要打开；也可 `xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"`）；Windows 选「更多信息 → 仍要运行」。
- **首页显示「运行环境尚未安装」/ Python 未找到？** 到「设置」→「运行环境」→ 点「安装/修复运行环境」（约 10–40 分钟，保持应用开启、不要关窗）；完成后会自动重连；仍不行看 `userData/logs/setup.log` 与 INSTALL。安装运行环境后还需下载模型。
- **分离/转换按钮不可用 / 缺依赖？** 设置页「缺失依赖（N 项）」→「一键下载全部（N 项）」；下载完成后自动就绪。
- **重复双击应用没反应？** 默认单实例：第二次启动会聚焦已有窗口，不会开第二个；请切到已打开窗口。
- **界面字太小/发虚，或想放大界面？** 界面为 Logic Pro 风格：系统字体、正文 12.5–13.5px、最小 11px；为保持清晰，应用固定 **100% 缩放**，`Cmd/Ctrl + +/-/0` 不生效（避免 Electron 缩放导致发虚），请把系统「显示缩放」设为 100% 使用；1280×800 下布局可用且无横向滚动。
- **运行任务时关闭应用会怎样？** 会直接退出应用并终止引擎子进程、中断运行中的任务（**当前无关闭确认弹窗**）；已完成的结果/保存点保留，训练/分离/转换需重新开始；请等任务完成再关闭。
- **可以同时训练和转换吗？** 不建议。应用内重任务默认串行（同时只跑一个，其余排队）；同一项目/同源任务有互斥提示；训练期间不要同时分离/转换，也不要在 Apple Silicon 上并行多个 RVC 进程/多开实例（MPS 并发可能卡死）。
- **工具页提示「路径无效」/ 选择文件后不能用？** 工具页（音色转换/训练/混音）只接受应用工作目录内的文件：选择文件后 Electron 会暂存到工作目录（`uploads/`），拖拽经上传；若你手动改动了工作目录/文件被移走，请重新选择/添加。
- **工具页的结果会出现在项目列表吗？** 不会。分离台用临时项目（不进入项目/统计）；音色转换输出独立 wav；混音导出在 `workspace/exports/`；模型（训练产出）会出现在模型列表并可被项目/工具使用。临时项目可在工具页清空或设置页「清理临时工具项目」。
- **训练很久 / 效果不像？** 取决于轮数/素材/硬件（M4：90s 素材 10 轮约 3′25″，每轮约 16s）；建议 10–30 分钟干净人声；先小轮数试训再增加。12 秒试听只用于比较，以整首转换试听为准。
- **训练失败/模型还在吗？** 若失败前已生成保存点，会保留（模型标记未完成；当前列表可能未显示徽标，见 PRODUCT §9）；同名重试会覆盖未完成模型；训练集在 `workspace/datasets/<模型名>/` 可手动清理。
- **怎么导入自己的 RVC 模型？** 人声训练模型列表 / 音色转换 / 项目音色阶段 →「导入模型」→ 选 `.pth`（可多个）+ 可选 `.index` + 可选参考音频 → 导入后即可试听保存点、设为当前、用于转换。同名模型不能覆盖（先删或改名）；损坏/非 RVC/`G_*`/`D_*` 会被拒绝。只能导入自己训练或已获授权的模型。
- **导入模型提示「模型已存在」/「不是有效的 RVC 模型」？** 前者改个模型名或先删除同名模型；后者确认 `.pth` 是完整的 RVC 推理模型（通常 50MB+，非训练断点/非截断文件、非其他框架格式），换文件重试。
- **转换出来有电音/破音/金属感？** ① 先点转换面板的「**自然（少电音）**」预设（`rmvpe` + `index_rate 0.5` + `protect 0.5` + 原调），再按需微调；② 保持「**去电音修复（S/SH 电音，实验性）**」勾选（默认开启）；③ 关掉复选框再转一遍做 **A/B**（同源同模型会替换旧轨：先试听/导出/复制首版，或换一个模型再转使两条并存）；④ 整首都「电」多为模型/训练素材问题：用 40k、10–30 分钟干净干声重训（演示模型 `test01` 是 TTS 合成音训练，不代表正常模型效果）；⑤ 大幅变调会放大伪影。去电音只修长 S/SH 高频，不能消除模型本身的机械感；详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- **转换轨/转换结果为什么显示 `test01` 而不是「人声 → test01」？** v0.2.1 起转换轨统一以**音色名（模型名）**命名，源人声/保存点信息放在子标题或来源里；旧工作区数据（旧 label 含 `→`）自动取箭头后的音色名，无 `model_label` 时回退 `model_id`/「转换轨」。不同模型可并存，用音色名区分更直观。
- **菜单栏/Dock 还显示 Electron？** v0.2.1 已修复应用名：**打包 app**（dmg/zip/`.app`）菜单栏顶层 `MusicCover Studio 编辑 窗口 帮助`（`20-menubar-appname.png`）、Dock/切换器/关于/进程名（`lsappinfo`）均为 **MusicCover Studio**；**dev 源码运行**（`npm run electron:dev`，`Electron.app`）系统菜单栏顶层/Dock/切换器/进程名仍显示 Electron（`21-menubar-dev-electron.png`；Electron.app bundle 名限制），仅自定义菜单项（关于 MusicCover Studio…）与 About 面板为 MusicCover Studio——**验收以打包 app 为准**（详见 INSTALL §3.1/ELECTRON §8.1）。应用图标改为**极简石墨**：深石墨圆角底 + 银白 5 栏声波、仅中间一栏 Logic 蓝（无圆环/星弧/蓝弧/投影）；`19-new-icon.png` 为 1024 + brand/favicon 512/128/64/32 对照；Dock/任务栏/关于/顶栏/侧边栏/favicon 同款。
- **多人声没分开 / 只有一个人声轨？** 可能只检测到 1 位歌手、模型未就绪（已降级）或整首齐唱；重叠/和声可能漏检（实验性能力）。详见下文。
- **为什么转换轨（单声道）在混音里比原 wav 小约 3 dB？** 转换轨/说话人/合唱轨是单声道，预览与导出都按等功率上混为立体声（每声道 -3 dB）；两者一致。觉得人声偏小可调高约 +3 dB。
- **导出 MP3 失败？** 需要 FFmpeg；先导 WAV，或按 INSTALL 安装 ffmpeg 并在设置里确认路径。
- **找不到导出文件？** 项目导出在 `projects/<项目>/exports/`（混音结果卡点「在 Finder 显示」）；工具混音在 `workspace/exports/`；工具转换在 `workspace/tools/convert/`；或「设置 → 打开工作目录」。
- **数据会被上传吗？** 不会。所有处理在本机完成；只有安装运行环境/下载模型/点击文档链接时联网。

---

## 多人声 / 对唱与「合唱/重叠」轨

开启「多人声分轨」（项目详情·分离 或 工具·分离台）后，系统按时间轴判断「当前谁在唱」：

- 只有 A 在唱 → 「人声 A」；只有 B 在唱 → 「人声 B」；**A、B 同时发声** → 「合唱/重叠」（A/B 该段静音）；
- 各轨时间轴对齐、长度一致；检测到的独唱段与重叠段互斥、不重复计权；没有重叠段就没有合唱轨；
- **重叠/和声可能漏检**：未识别片段在各轨保持静音（不会重复计入，但可能漏掉部分重叠/和声）；各人声轨独唱时长可能不均；
- 缺多人声模型或只检测到 1 人 → 自动退回单人声并提示。

**技术边界**：同时发声的两个人声**无法**拆成两条各自独立的干净声部（UVR 分不出人数，说话人分离只能判断「谁在唱」）。产品用「合唱/重叠轨」兜底：合唱轨可保留原声，也可整体换成一个音色；A/B 可分别换成不同音色。

- 对唱、轮流唱、主歌各唱各的 → 分轨收益最大；
- 副歌齐唱/和声很重 → 重叠段进合唱轨、A/B 在副歌静音（正常行为）；想分别换两个音色需官方分轨/多轨素材；
- 整首齐唱 → 建议不勾选多人声，按单人声处理；
- 说唱快嘴/和声多可能误判；真实对唱质量本机缺素材未验证（合成双人实测 100s：2 speakers + 合唱；30s 重叠检出 9.47s；详见 PRODUCT §8.1）。

---

## 版权与合规（请务必阅读）

- **只处理你合法拥有或已获授权的音频**：自己购买/下载的歌曲、自己录制的素材、已获授权的内容。`.ncm` 解密仅用于你在平台**合法获得**的本地文件，方便个人制作翻唱；不得用于绕过付费/DRM、批量抓取、传播解密文件或商业分发。
- **AI 音色（RVC/训练）**：只能使用**本人声音或已获明确授权的声音**；严禁用于冒充他人、诈骗、诽谤、骚扰、色情低俗、虚假信息、政治敏感等违法违规用途；遵守《民法典》声音权、《生成式人工智能服务管理暂行办法》《互联网信息服务深度合成管理规定》等适用法规。
- **翻唱发布**：词曲/录音/表演者权利归权利人所有；公开发布（尤其商业用途）前请确认已获授权或符合平台授权机制；建议显著标注「AI 翻唱 / 音色转换」并遵守平台规则。
- **开源组件**：Applio（MIT，另需遵守其 `TERMS_OF_USE.md`）、audio-separator（MIT）、sherpa-onnx（Apache-2.0）、ncmdump（MIT）、Electron（MIT）、Vue（MIT）、FFmpeg（按所安装构建的许可）等；本项目不包含歌曲、音色模型或受版权保护的素材。
- **免责声明**：本软件按「现状」提供，不保证分离/转换/训练效果满足特定用途；因用户违规或不当使用造成的后果由用户自行承担；文档与应用内提示不构成法律意见。

> 应用内同样会在新建项目/工具页/训练页/设置 → 关于与合规展示上述提示。

---

## 已知限制与未验证项

**产品边界（设计如此，不是故障）**

- 同时发声的合唱不能拆成两人各自独立声部 → 用「合唱/重叠」轨方案（重叠召回有限，实验性）。
- 只改音色，不改歌词/语言/旋律/节奏/口音；不做自动修音准、作曲作词、MV、多轨录音、专业效果器、多轨剪辑与淡入淡出。
- 训练不是零样本，效果取决于素材；不支持断点续训/训练中途改参数；v0.2 训练/转换采样率固定 40k，F0 仅 rmvpe/fcpe（32k/48k、swift/crepe 训练列入后续规划）；训练失败保留已生成保存点（标记未完成），同名重试覆盖；训练集保留需手动清理。
- 混音：转换轨/说话人/合唱轨单声道按等功率上混（-3 dB，预览/导出一致）；导出为硬求和裁剪（无自动限幅，过载会削波）；不提供效果器。**转换轨以音色名（模型名）命名**（旧数据含 `→` 自动取箭头后名称；回退 `model_id`/「转换轨」）；同源+同模型（换保存点/参数）会替换旧转换轨，不同模型可并存。
- **去电音（v0.2.1，实验性）**：只修复长 S/SH 擦音（≥80ms 高频）的「电子感」；不消除模型/训练素材造成的整体机械感（模型与素材仍是第一因素）；无 S/SH 片段无影响；方言/特殊唱法可能检测不到片段；效果因歌/模型而异，以主观试听为准；失败自动回退、不影响换声；开关默认开启（后端 API 默认 false）。详见 [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md)。
- 工具页临时会话/目录：分离台临时项目不进项目列表；转换/混音输出不写项目；**设置「清理临时项目」只删临时项目，不删 `tools/convert/`、`exports/`、`uploads/`**（这些需手动清理；缓存用「清理音频缓存」）；输出文件默认保留至手动清理。
- 导入 RVC 模型：同名不可覆盖；仅接受工作区内文件（应用已暂存）；需与 Applio 推理格式兼容（不做模型格式转换）；`G_*`/`D_*` 断点不作推理模型；`.index` 需与模型配套；仅可导入本人训练或已获明确授权的模型。
- 不支持网络链接/流媒体/其他 DRM/文件夹直接导入；常见视频（mp4/mkv/mov）会自动提取音轨；超长歌曲/多轨不保证流畅。
- 界面固定 100% 缩放（不提供界面缩放/大字体模式）；最小字号 11px、1280×800 可用；视觉为 Logic Pro 风格（无渐变/毛玻璃）；若系统显示缩放非 100% 可能影响观感。v0.2.1 图标改为**极简石墨**（银白 5 栏声波 + 中间 Logic 蓝，无圆环/星弧/投影）；应用名：**打包 app** 统一 MusicCover Studio（dev 源码运行菜单栏顶层/Dock/切换器仍显示 Electron，属运行时限制；验收以打包 app 为准，见 ELECTRON §8.1）。
- Electron 打包版**不内置**运行环境与模型；首次需联网安装与下载（约 10–40 分钟 + 约 1.5 GB）；安装后离线可用。
- 单实例：重复启动只聚焦已有窗口；不同数据目录多开不推荐（MPS 并发风险）。
- 运行任务时关闭应用会中断并清理子进程；需要重新开始（已完成产物保留）。

**本轮验证范围**

- ✅ macOS Apple Silicon（M4/16GB）实机（**v0.2.0 基线**）：打包 `.app`（约 265MB）/zip（约 113MB）/dmg（约 126MB，`scripts/make_dmg.sh`+`hdiutil`，已挂载验证）已产出（dist `BiTXgRsq`；dmg 132,567,935B/sha256 `0848c0f2…`；zip 118,524,965B/sha256 `6829f84d…`；v0.2.1 最终：dist `C8uay1ls`/`D20E0S05`、dmg 131,730,666B/sha256 `5a567084…`、zip 117,732,109B/sha256 `99902847…`，详见 INSTALL §3.1/ELECTRON）；**QA 最终报告 `docs/QA_REPORT.md`（v0.2）结论 PASS：UI 合并报告 434/434 checks、0 error、18 张最终截图**（含真实 E2E flow 170.92s：项目全流程 + 4 工具 + 导入模型自动试听/UI + 清理 + 退出无残留；另 probe/display/firstrun/lock/desktop/packaged、`test_packaging` 13/13、`v02_visual` 7/7）；**v0.1 回归模块全部在 v0.2 复跑 PASS**：`separate` 5/5（207.6s；首轮 3 FAIL 为旧测试断言 `allowed_top` 未含 `workspace/tools`，修正后通过，非产品回归）、`convert` 6/6、`training` 4/4（334.8s）、`mixer` 6/6、`robustness` 12/12；回归链 745.8s；全曲 279.6s 分离/真实对唱 100s/10–30 分钟训练等长场景沿用 v0.1 基线（`docs/QA_REPORT.md` §7/§10）；Electron dev/打包产物、新导航/顶栏、新建项目（真实 `.ncm`/mp3）、项目详情三阶段、4 工具页、设置、运行环境/依赖引导、v0.1 核心能力回归等——详见 [docs/QA_REPORT.md](docs/QA_REPORT.md)（v0.2 主体）与 `docs/PRODUCT.md` §9.1。
- ⚠️ **Windows**：安装包/脚本/CI/自绘窗口按钮均提供并静态审查，**未实机验证**（CI 首次跑通待确认）；CUDA/CPU、路径、杀软/安装器/窗口按钮风险见 INSTALL/QA_REPORT。
- ⚠️ **打包版从零安装运行环境**（网络/耗时/权限/中文路径）、真实对唱素材质量、长训练/超长音频、多实例 MPS 并发、写入瞬间强杀等：按 QA 报告与 PRODUCT 边界为准，不夸大。
- ⚠️ **Linux**：源码可运行（自绘按钮）但未验证、无安装包；**Intel Mac**：未验证；**移动端**：不支持。
- ⚠️ 未签名构建：Gatekeeper/SmartScreen 需手动放行；正式分发建议签名/公证。
- ⚠️ **视觉改版（Logic Pro 风格）与截图**：逻辑/功能不变，视觉按用户反馈改版（中性深灰、蓝色单强调、通道条混音台、新图标）；最终截图以 QA 重拍 + `docs/screenshots/` 为准；字体清晰度（最小 11px、固定 100% 缩放、无模糊）已纳入验收（ACCEPTANCE N12/N17–N20）。
- ✅ **v0.2.1 增量验证（QA_REPORT §0.1 结论 PASS；127,148B/22:57:54/0 占位）**：最终 dist `index-C8uay1ls.js`/`style-D20E0S05.css` 上——合并 UI 报告 **517/517**（0 failed/0 JS error、21 图）；`test_v021` 5/5、`test_v021_assets` 5/5、`v021_flow` 60/60（74.06s）、`final_shots` 124/124、`mixer_shot` 265/265、`desktop` 131/131、`packaged` 250/250、`static` 261/261、`test_packaging` 13/13、`v02_import_model` 4/4、`v02_visual` 7/7、rvc 定向 test_12/test_03/09 PASS。**残留/未覆盖**：v0.2 长回归链未在 v0.2.1 窗口重跑（后端未改路径，沿用 v0.2 基线）；rvc full selftest 报告定稿时运行中（rvc 另报）；去电音为实验性（仅长 S/SH 高频；段数/波形差异可测，未做听感盲测）；About 面板未截图；`03/04/07/09/10/15/18` 沿用 v0.2.0 图（页脚 v0.2.0）。详见 `docs/QA_REPORT.md` §0.1.7 与 `docs/REVIEW.md` v0.2.1。
- 详细实测数据、性能与问题记录见 [docs/QA_REPORT.md](docs/QA_REPORT.md)、[docs/REVIEW.md](docs/REVIEW.md)、[docs/PRODUCT.md §9](docs/PRODUCT.md#9-实测记录与问题建议)。

---

## 文档索引

| 文档 | 内容 | 读者 |
|---|---|---|
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | 傻瓜式教程：安装/首启运行环境→新建项目→三阶段→工具页→FAQ | 所有用户（先看这个） |
| [docs/INSTALL.md](docs/INSTALL.md) | Electron 安装/打包/运行环境安装/数据目录/代理镜像/Windows/排错/卸载（PM 主笔 + infra 技术审改；含用户视角 §10） | 安装/打包/排错 |
| [docs/ELECTRON.md](docs/ELECTRON.md) | Electron 架构、RPC 协议、路径约定、安全基线、自动化参数、已知限制 | 开发者 / 进阶 |
| [docs/PRODUCT.md](docs/PRODUCT.md) | v0.2.1 产品定位、页面规格、工具临时会话、首启引导、限制边界、合规、去电音/音色命名、实测 + v0.1 历史 | 用户 / 产品 / 开发 / 测试 |
| [docs/DE_ELECTRIC.md](docs/DE_ELECTRIC.md) | 去电音（RVC 后「电音/机械感」）调研、实现、自然预设、A/B 步骤与局限 | 想改善电音的用户 / 开发者 |
| [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) | v0.2 可勾选验收清单（Electron/新 IA/两主线/首启/回归/风险） | 测试 / 验收 |
| [docs/QA_REPORT.md](docs/QA_REPORT.md) | v0.2 独立测试结果、证据、性能、风险（+ v0.1 历史基线） | 验收 / 维护者 |
| [docs/REVIEW.md](docs/REVIEW.md) | 开发经理评审：第二部分 v0.2 结论与遗留（+ v0.1 历史） | 维护者 |
| [docs/CONTRACT_V2.md](docs/CONTRACT_V2.md) | v0.2 契约（Electron 桥、路由、新任务、打包、验收） | 开发者 |
| [docs/CONTRACT.md](docs/CONTRACT.md) | v0.1 后端契约（任务/数据模型/Bridge；v0.2 未变更部分沿用；已归档历史） | 开发者 |

---

## 项目结构与技术栈

```
music-cover/
├── electron/         Electron 主进程 + preload（窗口/顶栏/单实例/子进程/运行环境/安全基线；infra）
├── backend/          Python 后端（rpc_server.py 为 v0.2 入口；bridge/separation/rvc/training/mixer…；已移除旧版 Python 窗口入口）
├── web/              H5 前端（Vue 3 + Vite + TS；新导航/项目/工具/顶栏/设置）；web/dist 构建产物
├── build/            应用图标源与产物（icon.svg → icon.png/icns/ico）
├── scripts/          启动/安装/模型下载/图标脚本（Electron 启动；环境安装脚本）
├── tests/            后端 v0.2/v0.1 回归 + Electron UI 自动化（tests/ui_electron*）
├── docs/             产品/验收/安装/Electron/测试/评审/教程/截图
├── release/          打包产物（dmg/zip/exe；gitignore，不提交）
├── workspace/        运行时数据（默认 dev；gitignore；可用 MUSIC_COVER_DATA 覆盖）
├── engines/          运行环境（dev；gitignore；打包版在 userData/engines）
├── package.json      Electron/脚本/electron-builder 配置（v0.2.x）
├── .github/workflows CI（macOS + Windows 构建）
└── README.md / LICENSE
```

- **桌面外壳**：Electron 45（Node 主进程 + preload `contextBridge`，`contextIsolation`/无 `nodeIntegration`，仅暴露白名单 `window.musicCover`）。
- **桥接**：H5 → preload → IPC → Python 子进程 `backend/rpc_server.py`（stdio 行 JSON-RPC）；无 HTTP 服务/端口；请求并发、大 payload（音频 base64）、错误中文透传。
- **前端**：Vue 3 + Vite + TS；hash 路由（`#/`、`#/projects`、`#/projects/new`、`#/projects/:id`、`#/tools/*`、`#/settings`）；Web Audio 实时混音；自绘顶栏与面包屑。
- **后端**：UVR（audio-separator 子进程）、Applio（RVC 训练/推理）、sherpa-onnx（多人声离线）、ncmdump（NCM）、ffmpeg；JSON 文件 + 本地 wav/mp3（无数据库）；9 个任务：`import/separate/convert/convert_file/preview_checkpoints/train/export_mix/download_deps/import_model`。
- **打包**：electron-builder（`release/`：mac app+zip+dmg[`make_dmg.sh`/hdiutil]；win nsis+zip；GitHub Actions）；`asar:false`；未签名构建。

### 开发与测试（贡献者）

```bash
# 前端构建 + 启动（见上「方式二」）
npm run build:web && npm run electron:dev

# 后端自动化测试（用含依赖的 Python；隔离工作目录；详见 tests/PLAN.md 与 docs/QA_REPORT.md）
engines/app-venv/bin/python tests/run_all.py --only state,import,mixer,scripts
engines/app-venv/bin/python tests/run_all.py            # 全量（真实 UVR/Applio/训练；耗时较长，勿与 RVC 任务并发）

# Electron UI 自动化 / 验收参数（electron/main.js）：--test-js/--test-wait/--test-timeout、--headless、--screenshot DIR、--qa（__musicCoverQA={shot,resize,info,triggerZoom}）、--window-size、--data-dir、--engines-dir、--user-data-dir、--python、--rpc-script、--no-python、--allow-multiple-instances、--print-runtime、--app-version（详见 docs/ELECTRON.md 与 tests/ui_electron*）
# 注意：MPS 训练/转换/UVR 重任务串行；UI 驱动与训练测试不要并行
# 打包
npm run dist:mac
```

- 验收：`docs/ACCEPTANCE.md`（v0.2）；契约：`docs/CONTRACT_V2.md` + `docs/CONTRACT.md`；测试计划：`tests/PLAN.md`。
- 开发机已有引擎可用 `MUSIC_COVER_ENGINES_DIR` / `workspace/settings.json` / `scripts/dev_run_macos.sh`；`MUSIC_COVER_DATA` 可隔离数据。

---

## 致谢与许可

- 本项目代码以 [MIT License](LICENSE) 开源。
- 感谢以下开源项目与社区：**Electron**、**Vue**、**Applio**（RVC 训练/推理）、**audio-separator / Ultimate Vocal Remover** 模型生态、**sherpa-onnx**（离线说话人分离）、**ncmdump**（NCM 解密）、**FFmpeg** 等。
- 模型与素材的版权归各自权利人所有；使用前请阅读各项目许可与使用条款（尤其 Applio 的 `TERMS_OF_USE.md`）。

---

*MusicCover Studio v0.2.1 · Electron 桌面版 · 本地优先的 AI 翻唱工作台 · 请合法、合规、尊重版权地使用*
