<div align="center">
  <img src="build/icon.png" width="120" alt="MusicCover Studio 图标">
  <h1>MusicCover Studio</h1>
  <p><strong>本地 AI 翻唱工作台 · 分离、换声、混音、导出，全程在本机完成</strong></p>
  <p>
    <a href="https://github.com/Naiteiy/music-cover/releases/latest"><img src="https://img.shields.io/github/v/release/Naiteiy/music-cover?style=for-the-badge&label=release&color=4da3ff" alt="最新 Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ea44f?style=for-the-badge" alt="MIT License"></a>
    <a href="https://github.com/Naiteiy/music-cover/releases/latest"><img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-1f6feb?style=for-the-badge&logo=apple&logoColor=white" alt="平台：macOS / Windows"></a>
    <a href="package.json"><img src="https://img.shields.io/badge/desktop-Electron%20%2B%20Vue-41B883?style=for-the-badge&logo=electron&logoColor=white" alt="Electron + Vue"></a>
    <a href="backend/"><img src="https://img.shields.io/badge/AI-RVC%20%2B%20UVR-FF6F00?style=for-the-badge&logo=python&logoColor=white" alt="RVC + UVR"></a>
  </p>
  <p>
    <strong>简体中文</strong> ·
    <a href="README.en.md">English</a>
  </p>
</div>

---

**MusicCover Studio** 是一个本地优先的 AI 翻唱桌面应用：上传一首歌，完成人声/伴奏分离、去混响降噪、RVC 换声（或训练自己的音色）、10 段 EQ 混音，最后导出 WAV / MP3。从导入到导出都在你的电脑上完成，**音频不上传云端**。

当前版本 **v0.2.6（2026-12-30）**：应用页面新增**英文界面选项**——默认简体中文；**设置 → 界面语言**切 **English** 后保存并刷新界面、重启保持；全站页面与后端可见消息提供英文；其余沿用 v0.2.5（专辑封面、项目页按钮、混音台左列 192/197、音量 ±24 dB 0 dB 居中、削波提示）。macOS 12+（Apple Silicon 已实机验证）与 Windows 10/11 x64（CI 构建）可用。

## 快速入口

| 用途 | 链接 |
| --- | --- |
| 下载最新版（v0.2.6）· 更新日志 / 校验值 | <https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6> · [RELEASE_NOTES_v0.2.6.md](docs/RELEASE_NOTES_v0.2.6.md) |
| 新手教程 · 安装与排错 | [docs/QUICKSTART.md](docs/QUICKSTART.md) · [docs/INSTALL.md](docs/INSTALL.md) |
| 界面截图（35 张） | [docs/screenshots/](docs/screenshots/) |
| 产品规格与验收 | [docs/PRODUCT.md](docs/PRODUCT.md) · [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) |
| 问题反馈 | [GitHub Issues](https://github.com/Naiteiy/music-cover/issues) |

## 能做什么

项目线（完整做一首歌，持久保存）：**新建项目 → 分离 → 音色 → 混音 → 导出**；工具线（临时用一下，不建项目）：**分离台 / 音色转换 / 人声训练 / 混音台**。

- **原唱导入**：网易云 `.ncm`（自动解密）、mp3/wav/flac/m4a/aac/ogg、mp4/mkv/mov（自动提取音轨）；导入时默认读取歌曲**内嵌**专辑封面（仅内嵌、不联网；取不到不显示）。
- **分离与清洗**：UVR 人声/伴奏分离（HQ3 / Kim / Karaoke 可选）→ 去混响 → 降噪；可选多人声分轨（对唱/合唱）。
- **RVC 换声**：选模型与保存点、试听、批量转换；可调变调、`rmvpe/fcpe`、`index_rate`、`protect`；支持**导入自己的 RVC 模型**与**人声训练**。
- **“假/闷”优化**：去电音（S/SH 修复）、清晰人声 `de_muffle`（去闷/提亮）、「自然（少电音）/清晰（去闷）」预设；混音台有 **10 段图示均衡器**、**透亮度**、**干湿度**。均为确定性 DSP，不是 AI 音质修复（见 [docs/DE_FAKE.md](docs/DE_FAKE.md)）。
- **Logic 风格混音台**：每轨一行横向轨道；左侧 4 行（head / meta / 响度 / 操作行 `特效`+`EQ`+`重置`）；顶部 Master 主音量；波形可按住拖动；导出 WAV / MP3。左列 192@1280 / 197@1440，波形 786/941；响度/主音量 **-24…+24 dB、默认 0 dB 居中**。
- **清爽布局与本地优先**：项目页可点击阶段进度、子页签、固定底栏（68px 单行、主按钮 42px）、等高卡片，1440/1280 无横向滚动；无账号、无云上传、无遥测，环境与模型就绪后可离线使用。

## 主要界面

> 点击缩略图查看大图；全部 **41 张**真实 Electron 截图（v0.2.6：新增 36–41 语言切换 / 英文界面；v0.2.5：33–35 封面 / 左列 / 音量居中）见 [docs/screenshots/](docs/screenshots/)。

<table>
  <tr>
    <td align="center"><a href="docs/screenshots/01-home.png"><img src="docs/screenshots/01-home.png" width="200" alt="首页"></a><br><sub>首页</sub></td>
    <td align="center"><a href="docs/screenshots/02-projects.png"><img src="docs/screenshots/02-projects.png" width="200" alt="项目列表"></a><br><sub>项目列表</sub></td>
    <td align="center"><a href="docs/screenshots/03-new-project.png"><img src="docs/screenshots/03-new-project.png" width="200" alt="新建项目"></a><br><sub>新建项目</sub></td>
    <td align="center"><a href="docs/screenshots/04-project-separate.png"><img src="docs/screenshots/04-project-separate.png" width="200" alt="项目 · 分离"></a><br><sub>项目 · 分离</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/05-project-voice.png"><img src="docs/screenshots/05-project-voice.png" width="200" alt="项目 · 音色（RVC 换声）"></a><br><sub>项目 · 音色（RVC 换声）</sub></td>
    <td align="center"><a href="docs/screenshots/28-mixer-master-eq.png"><img src="docs/screenshots/28-mixer-master-eq.png" width="200" alt="项目 · 混音台 + 10 段 EQ"></a><br><sub>项目 · 混音台 + 10 段 EQ</sub></td>
    <td align="center"><a href="docs/screenshots/07-tool-separate.png"><img src="docs/screenshots/07-tool-separate.png" width="200" alt="工具 · 分离台"></a><br><sub>工具 · 分离台</sub></td>
    <td align="center"><a href="docs/screenshots/29-tool-voice-demuffle.png"><img src="docs/screenshots/29-tool-voice-demuffle.png" width="200" alt="工具 · 音色转换（清晰人声）"></a><br><sub>工具 · 音色转换（清晰人声）</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/09-tool-train.png"><img src="docs/screenshots/09-tool-train.png" width="200" alt="工具 · 人声训练"></a><br><sub>工具 · 人声训练</sub></td>
    <td align="center"><a href="docs/screenshots/10-tool-mixer.png"><img src="docs/screenshots/10-tool-mixer.png" width="200" alt="工具 · 混音台"></a><br><sub>工具 · 混音台</sub></td>
    <td align="center"><a href="docs/screenshots/11-settings.png"><img src="docs/screenshots/11-settings.png" width="200" alt="设置"></a><br><sub>设置</sub></td>
    <td align="center"><a href="docs/screenshots/31-settings-warning-download.png"><img src="docs/screenshots/31-settings-warning-download.png" width="200" alt="设置 · 缺失依赖一键下载"></a><br><sub>设置 · 缺失依赖一键下载</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/06-project-mixer.png"><img src="docs/screenshots/06-project-mixer.png" width="200" alt="项目 · 混音（4 行左列 + 封面）"></a><br><sub>项目 · 混音（4 行左列 + 封面）</sub></td>
    <td align="center"><a href="docs/screenshots/33-project-cover.png"><img src="docs/screenshots/33-project-cover.png" width="200" alt="项目头部 · 内嵌专辑封面"></a><br><sub>项目头部 · 内嵌专辑封面</sub></td>
    <td align="center"><a href="docs/screenshots/34-mixer-left-spacious.png"><img src="docs/screenshots/34-mixer-left-spacious.png" width="200" alt="混音台 · 4 行左列（更窄）"></a><br><sub>混音台 · 4 行左列（更窄）</sub></td>
    <td align="center"><a href="docs/screenshots/35-mixer-volume-center.png"><img src="docs/screenshots/35-mixer-volume-center.png" width="200" alt="混音台 · 音量 ±24 dB / 0 dB 居中"></a><br><sub>混音台 · 音量 ±24 dB / 0 dB 居中</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/screenshots/36-settings-language.png"><img src="docs/screenshots/36-settings-language.png" width="200" alt="设置 · 界面语言"></a><br><sub>设置 · 界面语言</sub></td>
    <td align="center"><a href="docs/screenshots/38-home-en.png"><img src="docs/screenshots/38-home-en.png" width="200" alt="首页（English）"></a><br><sub>首页（English）</sub></td>
    <td align="center"><a href="docs/screenshots/39-project-en.png"><img src="docs/screenshots/39-project-en.png" width="200" alt="项目 · 分离（English）"></a><br><sub>项目 · 分离（English）</sub></td>
    <td align="center"><a href="docs/screenshots/40-mixer-en.png"><img src="docs/screenshots/40-mixer-en.png" width="200" alt="混音台（English）"></a><br><sub>混音台（English）</sub></td>
  </tr>
</table>

## 下载与安装

到 **[Releases v0.2.6](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.6)** 下载（2026-12-30 发布）：

| 平台 | 推荐下载 | 说明 |
|---|---|---|
| macOS Apple Silicon | `MusicCover.Studio-0.2.6-arm64.dmg` | 已实机验证；免安装版用 `…-arm64.zip` |
| macOS Intel | `MusicCover.Studio-0.2.6-x64.dmg` | CI 构建，未实机验证 |
| Windows 10/11 x64 | `MusicCover.Studio-0.2.6-x64-setup.exe` | CI 构建，未实机验证；免安装版用 `…-x64-win.zip` |

1. 下载后打开；当前构建**未签名/未公证**，首次需执行xattr -dr com.apple.quarantine "/Applications/MusicCover Studio.app"打开。
2. 首次启动按引导**安装运行环境**（约 10–40 分钟）。**v0.2.3 起会同时自动下载缺失模型**（约 1.5 GB；RVC 预训练约 780 MB），首次耗时较长。
3. 若网络原因导致模型未下完：设置页会出现「检测到 N 项需要处理」，点提示框内 **「一键下载缺失依赖」** 重试即可；也可重新运行「安装 / 修复运行环境」。详见 [QUICKSTART](docs/QUICKSTART.md) 与 [INSTALL](docs/INSTALL.md)（含国内镜像说明）。
4. 环境与模型就绪后可**离线使用**；项目、模型与导出文件默认保存在 `~/Library/Application Support/MusicCover Studio/`。

<details>
<summary>SHA-256 校验值（v0.2.6 · 6 个 CI 附件；与 Release 页一致）</summary>

| 附件 | bytes | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.6-arm64.dmg` | 131,939,829 | `a915c4fde1f3552d78630eab13b90ee9b763067ee19bcbe852be10ebcd267aea` |
| `MusicCover.Studio-0.2.6-arm64.zip` | 117,905,936 | `547b9c2f2d4b4d489250c2c749168ac56e9d1270776d7c0e0315eebb87aec922` |
| `MusicCover.Studio-0.2.6-x64.dmg` | 137,461,360 | `12e06dd0c1fd457b428defac3536091a760190559c5f2be33877e20eea84e3ed` |
| `MusicCover.Studio-0.2.6-x64.zip` | 122,058,039 | `785b29721f8cdd5154f3232d3e768009692a34b482b41c87a1c3d299b3c9451d` |
| `MusicCover.Studio-0.2.6-x64-setup.exe` | 121,992,471 | `6a1a82cb93390aa03e50fa73090276445b7b21302786a8d9a0c4f9f31fb5e0b7` |
| `MusicCover.Studio-0.2.6-x64-win.zip` | 154,073,838 | `2f7d245e41f689dbfd1fe462ff3f6f7ebf7b904819b4ee216756a7ef67b30512` |

macOS：`shasum -a 256 <file>`；Windows：`Get-FileHash <file> -Algorithm SHA256`。**更新日志 / 完整发布说明见 [RELEASE_NOTES_v0.2.6.md](docs/RELEASE_NOTES_v0.2.6.md)**。

</details>

### 从源码运行 / 自己打包

需要 Node.js ≥ 22.12、npm、bun 1.4.2、git（建议安装 ffmpeg）；详见 [INSTALL.md](docs/INSTALL.md)。

```bash
npm install && npm run install:web     # 安装依赖
npm run build:web && npm run electron:dev   # 开发运行
npm run dist:mac                       # 打包 macOS（输出 release/）
npm run dist:win                       # 打包 Windows（需在 Windows 或 CI）
```

## v0.2.6 更新（2026-12-30）

- **界面语言可选 English / 简体中文**：设置 → 界面语言（`data-testid="settings-language"`）；**默认简体中文**；选 English 后保存 `settings.language` 并立即刷新界面，**重启后保持**，可随时切回中文；`<html lang>` 同步 `zh-CN` / `en`。
- **全站英文**：首页、项目列表、新建项目、项目详情三阶段、四个工具页、设置、任务中心、弹窗、toast、空态、校验/错误与**后端可见消息**（阶段 / 状态 / 错误提示）均提供英文；`title`/`aria-label`/`placeholder` 同步英文。
- **不译与限制**：品牌/技术名（MusicCover Studio、UVR、RVC、FFmpeg、`rmvpe`/`fcpe`、WAV/MP3 等）、用户数据（项目/歌曲/模型/文件名/路径）与原始日志原样；原始日志（`job.log` 行、setup 脚本原始输出）与未覆盖的稀有/复合后端消息可保留中文或部分中文；macOS 原生应用菜单保持中文（本次范围为应用页面），系统对话框/文件选择器按系统语言。
- **其余沿用 v0.2.5**：封面、项目页按钮、混音台左列 4 行 192/197、±24 dB 0 dB 居中、削波提示、10 段 EQ / 去电音 / `de_muffle` / issue #1 修复不变；完整更新日志见 **[RELEASE_NOTES_v0.2.6.md](docs/RELEASE_NOTES_v0.2.6.md)**。

## v0.2.5 更新（2026-12-30，已发布；历史）

- **专辑封面与项目页按钮**：导入读取**内嵌**封面（仅内嵌、不联网；取不到/损坏/不支持 → 不显示、不占位；流程页头部 84×84，列表卡片不显示）；项目卡片移除浮动删除，头部按钮分隔/可换行，长名 1280/1440 不重叠。
- **混音台左列更窄 + 音量滑块 ±24 dB 0 dB 居中**：左列 **192@1280 / 197@1440**、波形 **786×52 / 941×52**、行高 **122**、Master 同宽同高；响度/主音量 `-24…+24 dB` 步 0.5、默认 0 dB 居中（中点填充 + 中心 0 刻度 + 端点 `-24`/`+24`；+24≈15.85×、-24≈0.063×）；Master/发声轨 **> +12 dB** 显示削波提示；后端硬限幅 ±1 + 日志告警，默认 0 dB 导出逐位一致。
- **沿用与更早版本**：v0.2.3 的 10 段 EQ、透亮度/干湿度、去电音、`de_muffle`、进度合并、Master 顶置、底栏精简、issue #1 修复保留；更早 v0.2.2（波形拖动、透亮度/干湿度、68px 底栏、横向轨道行）、v0.2.1（去电音、新名与图标）见 [v0.2.3](docs/RELEASE_NOTES_v0.2.3.md) / [v0.2.2](docs/RELEASE_NOTES_v0.2.2.md) / [v0.2.1](docs/RELEASE_NOTES_v0.2.1.md)。

## 已知限制

- **平台**：macOS arm64 已实机验证；Windows、Linux、Intel Mac 与空机器完整联网首装未实机验证；安装包未签名/未公证；`≤1120` / `≤900` 视口仅 mock 覆盖。
- **专辑封面**：仅读取歌曲文件**内嵌**封面；不联网抓取/不补图；取不到、损坏、超过约 8MB 或格式不支持（如 Ogg/WAV 无内嵌）→ 不显示；项目列表卡片不显示；旧项目不显示。
- **音量滑块 ±24**：+24 dB 对正常电平素材会硬削波失真（后端硬限幅 ±1 + 日志告警，无自动归一化；结果无 `peak`/`clipped` 字段），建议留余量；旧项目低于 -24 dB 的增益按 -24 处理。
- **音质后处理不是“AI 修复”**：去电音、`de_muffle`、10 段 EQ、透亮度、干湿度均为确定性 DSP，不修跑调/咬字/情感；模型与训练素材仍是第一因素；效果主观、未做盲听。
- **界面语言**：默认简体中文；English 覆盖应用页面与后端可见消息。保留中文/原样：① 原始 `job.log` 长日志与 setup 脚本输出/tail；② 复合错误外层已译、内层罕见未覆盖错误可能留中文；③ 极少数低频内部错误回退中文；④ 用户数据（项目名/曲名/文件名/模型名/路径/自定义标签）；⑤ macOS 原生应用菜单（本次范围=应用页面；系统对话框/文件选择器按系统语言）。英文长文案使部分区域高度略增（EQ 浮层 880×406 vs 中文 389；行高/按钮 26 不变）；英文混音台 `FX` 59 / `Reset` 48 略宽；192/197 左列内长标签省略（`title`/`aria` 全称、Master 摘要完整）；仍适配 1280/1440；切换语言会保存并刷新界面。
- **下载与重任务**：模型下载依赖网络与第三方镜像（hf-mirror / ModelScope / HuggingFace），失败不破坏运行环境、可重试/续传；同一时间建议只跑一个分离/转换/训练任务，多人声/对唱为实验性。

## 文档

| 文档 | 内容 |
| --- | --- |
| [README.en.md](README.en.md) · [docs/I18N.md](docs/I18N.md) | English overview（英文简介）；v0.2.6 界面英文约定/术语表/范围与限制 |
| [QUICKSTART.md](docs/QUICKSTART.md) | 新手教程：安装、各页面操作、常见问题 FAQ |
| [INSTALL.md](docs/INSTALL.md) | 安装/排错、模型下载与国内镜像、FAQ |
| [RELEASE_NOTES_v0.2.6.md](docs/RELEASE_NOTES_v0.2.6.md) · [v0.2.5](docs/RELEASE_NOTES_v0.2.5.md) | v0.2.6（当前已发布，2026-12-30）：界面英文选项更新日志、下载校验（CI 6 附件）、CI 与已知限制；v0.2.5（历史，2026-12-30 发布）：更新日志与历史校验 |
| [PRODUCT.md](docs/PRODUCT.md) · [ACCEPTANCE.md](docs/ACCEPTANCE.md) | 产品规格与完整功能说明；验收清单与发布验收 |
| [DE_FAKE.md](docs/DE_FAKE.md) · [MIXER_DSP.md](docs/MIXER_DSP.md) | “假/闷”成因与优化；透亮度/干湿度/10 段 EQ 与 ±24 dB 增益链路 |
| [QA_REPORT.md](docs/QA_REPORT.md) · [REVIEW.md](docs/REVIEW.md) | 测试证据（v0.2.6 发布验收 §0.3i 定稿 344,722B/16:51:54：1352/1352、41 图、Release/更新日志/issue #1 通过；本地候选 §0.3h；v0.2.5 §0.3g）与评审（第十二部分：本地候选 2026-12-30 16:26 + 2026-12-30 16:56 发布通过（签署二）；第十一部分） |
| [ELECTRON.md](docs/ELECTRON.md) · [UI_NOTES.md](docs/UI_NOTES.md) · [COVER_IMPL.md](docs/COVER_IMPL.md) | Electron 架构与打包、界面实现备注、专辑封面技术记录 |
| [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) · [ISSUE1_FIX.md](docs/ISSUE1_FIX.md) | v0.2.3 历史发布说明；Issue #1 技术修复记录 |
| [docs/screenshots/](docs/screenshots/) | 41 张真实 Electron 截图（v0.2.6：新增 36–41 英文/语言界面；v0.2.5：35 张） |

## 许可与致谢

[MIT License](LICENSE)；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。特别感谢 Applio、audio-separator / UVR、sherpa-onnx、ncmdump、Electron、Vue、Vite 与 RVC_natural 等开源项目。

仅用于处理你合法拥有或已获授权的音频与声音。问题与建议欢迎提 [Issue](https://github.com/Naiteiy/music-cover/issues)。
