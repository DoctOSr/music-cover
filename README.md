# MusicCover Studio

**本地 AI 翻唱工作台**：上传一首歌，完成人声/伴奏分离、去混响降噪，用 RVC 换成你的音色，再到 Logic 风格混音台对轨、导出。全程本机运行，**音频不上传云端**。

> macOS 12+（Apple Silicon 已实机验证）· Windows 10/11 / Intel Mac 提供 CI 构建（未实机验证）· 当前已发布 **v0.2.3（2026-12-29）** · **v0.2.5 本地候选（未发布）** · [MIT License](LICENSE)
>
> **[下载 v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)** · [新手教程](docs/QUICKSTART.md) · [安装与排错](docs/INSTALL.md) · [完整文档](#文档)

## 能做什么

把「`.ncm` 解密 → UVR 分离 → 去混响/降噪 → 多人声分轨 → RVC 换声/训练 → 混音导出」收进一个桌面应用，分成两条主线：

```
项目线（完整做一首歌，持久保存）：新建项目 → 分离 → 音色 → 混音 → 导出
工具线（临时用一下，不建项目）：分离台 / 音色转换 / 人声训练 / 混音台
```

- **原唱导入**：网易云 `.ncm`（自动解密）、mp3/wav/flac/m4a/aac/ogg、mp4/mkv/mov（自动提取音轨）；**v0.2.4 起（v0.2.5 本地候选保留）**：默认读取歌曲内嵌专辑封面（MP3/FLAC/M4A/NCM 解密后；仅内嵌、不联网；取不到不显示），有则显示在项目流程页头部。
- **分离与清洗**：UVR 人声/伴奏分离（HQ3 / Kim / Karaoke 可选）→ 去混响 → 降噪；可选多人声分轨（对唱/合唱）。
- **RVC 换声**：选模型与保存点、试听、批量转换；可调变调、`rmvpe/fcpe`、`index_rate`、`protect`；支持**导入自己的 RVC 模型**与**人声训练**。
- **“假/闷”优化**：去电音（S/SH 修复）、清晰人声 `de_muffle`（去闷/提亮）、「自然（少电音）/清晰（去闷）」预设；混音台有 **10 段图示均衡器**、**透亮度**、**干湿度**。均为确定性 DSP，不是 AI 音质修复（见 [docs/DE_FAKE.md](docs/DE_FAKE.md)）。
- **Logic 风格混音台**：每轨一行横向轨道；左侧 4 行（head / meta / 响度 / 操作行 特效+EQ+重置）+ **EQ 按钮（10 段 EQ 浮层面板）** + 特效（声像/透亮度/干湿度）；顶部 Master 主音量；波形可按住拖动；导出 WAV / MP3。**v0.2.5 本地候选**：左列再收窄（**192@1280 / 197@1440**，clamp 192–212；≤1120 为 184–204）→ 波形约 **786/941**；行高 122、按钮 26、`特效↔EQ` gap 7、`重置` 靠右；**响度与主音量滑块改 -24…+24 dB 步 0.5、默认 0 dB 居中**（中点填充 0→thumb + 中心 0 刻度；+24≈15.85×、-24≈0.063×；`> +12 dB` 显示削波警示条，大幅提升可能削波）；`重置` 靠右（距右缘 4px）；Master 同宽同高 + 导出摘要。
- **清爽布局**：项目页一条可点击阶段进度、子页签、固定底栏（68px 单行摘要、主按钮 42px）、等高卡片，1440 与 1280 均无横向滚动。
- **本地优先**：无账号、无云上传、无遥测；运行环境和模型装好后可离线使用。

## 主要界面

> 点击缩略图查看大图；全部 **35 张**真实 Electron 截图（v0.2.5 本地候选：新增 33 封面/34 混音台左列/35 音量 ±24 居中；重拍 06/10/14/22/28/30/27/34 等；最终以 QA §0.3f 为准）见 [docs/screenshots/](docs/screenshots/)。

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
</table>

## 下载与安装

到 **[Releases v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)** 下载（2026-12-29 发布）：

| 平台 | 推荐下载 | 说明 |
|---|---|---|
| macOS Apple Silicon | `MusicCover.Studio-0.2.3-arm64.dmg` | 已实机验证；免安装版用 `…-arm64.zip` |
| macOS Intel | `MusicCover.Studio-0.2.3-x64.dmg` | CI 构建，未实机验证 |
| Windows 10/11 x64 | `MusicCover.Studio-0.2.3-x64-setup.exe` | CI 构建，未实机验证；免安装版用 `…-x64-win.zip` |

1. 下载后打开；当前构建**未签名/未公证**，首次需在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
2. 首次启动按引导**安装运行环境**（约 10–40 分钟）。**v0.2.3 起会同时自动下载缺失模型**（约 1.5 GB；RVC 预训练约 780 MB），首次耗时较长。
3. 若网络原因导致模型未下完：设置页会出现「检测到 N 项需要处理」，点提示框内 **「一键下载缺失依赖」** 或「缺失依赖」区的按钮重试即可；也可重新运行「安装 / 修复运行环境」。详见 [QUICKSTART](docs/QUICKSTART.md) 与 [INSTALL](docs/INSTALL.md)（含国内镜像说明）。
4. 环境与模型就绪后可**离线使用**；项目、模型与导出文件默认保存在 `~/Library/Application Support/MusicCover Studio/`。

<details>
<summary>SHA-256 校验值（6 个 CI 附件；与 Release 页一致）</summary>

| 附件 | bytes | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.3-arm64.dmg` | 131,819,071 | `e841ff371474d1008aba2aed08301fa9f9505d6c6021407b16e42c3b39326d1f` |
| `MusicCover.Studio-0.2.3-arm64.zip` | 117,807,539 | `dad76dd705b57c895a5a58b7ac2fad798851b14d48a4d2abda30789251aabc9d` |
| `MusicCover.Studio-0.2.3-x64.dmg` | 137,322,093 | `49901eb66919f1e3eead916225cbe09335ee750326fa765a6c3f068a078210c9` |
| `MusicCover.Studio-0.2.3-x64.zip` | 121,959,642 | `03b2507e3cb0dc45fb2595d32d6031613a473f6139df844babeaf40f561b0039` |
| `MusicCover.Studio-0.2.3-x64-setup.exe` | 121,928,049 | `043bd2f5207c7722d56ed09ac3f55423f22097d6700e79034c70c7cf873bb5e3` |
| `MusicCover.Studio-0.2.3-x64-win.zip` | 153,975,446 | `75ed8ffa8a5fc00f95cc0a3a4b86b7074b18de466a9d760de7d5b174ad1794ff` |

macOS：`shasum -a 256 <file>`；Windows：`Get-FileHash <file> -Algorithm SHA256`。完整发布说明见 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md)。

</details>

### 从源码运行 / 自己打包

需要 Node.js ≥ 22.12、npm、bun 1.4.2、git（建议安装 ffmpeg）；详见 [INSTALL.md](docs/INSTALL.md)。

```bash
npm install && npm run install:web     # 安装依赖
npm run build:web && npm run electron:dev   # 开发运行
npm run dist:mac                       # 打包 macOS（输出 release/）
npm run dist:win                       # 打包 Windows（需在 Windows 或 CI）
```

## v0.2.5 本地候选（未发布；当前已发布仍 v0.2.3）

> 本轮只做**本地实现/构建/验证**：**未 push/tag/Release/gh**，GitHub 与下载仍为 **v0.2.3**（6 个 CI 附件不变）；**v0.2.5 为本地候选、未发布**；v0.2.4 本地候选（专辑封面/项目页按钮/左列 4 行）已并入本候选并保留，**v0.2.4 本地候选作废/历史**。**QA §0.3f 已定稿（`QA_REPORT.md` 290,872B/09:23；report 773,218B/09:23:11、1189/1189、0 failed、0 errors、35 图、shot_quality 31/35）；REVIEW 第十部分通过（2026-12-30 09:40 签署；v0.2.5 本地候选、未发布）**。详见 [QA_REPORT.md](docs/QA_REPORT.md) §0.3f、[REVIEW.md](docs/REVIEW.md) 第十部分与 [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md)（19,054B/09:24:19）。

- **混音台左列再收窄（v0.2.5）**：左列 `clamp(192px,17%,212px)`（**1280≈192 / 1440≈197**；≤1120px `clamp(184px,22%,204px)`，1100 视口实测 187；≤900 单列）→ 波形内容约 **786×52@1280 / 941×52@1440**（`.tr-right` 列 796/951；原 746/895）；4 行结构与行高 **122**、Master 同宽/同高、按钮 26/`特效↔EQ` gap 7/`重置` 靠右（距右缘 4px）不变；5 轨纵向滚动、无横滚。
- **音量滑块：对称 ±24 dB、0 dB 居中（v0.2.5）**：每轨「响度」与 Master「主音量」统一 `min=-24 / max=24 / step=0.5`、**默认 0 dB 位于正中**（一半负/一半正）；**中点填充**（0 dB 时 50/50，正向向右/负向向左高亮到 thumb）+ **中心 0 dB 刻度**；dB 显示 `0.0 dB`/`+24.0 dB`/`-24.0 dB`；+24≈**15.85×**（后端实测 15.848×）、-24≈**0.0631×**；`> +12 dB`（Master 或任一发声轨）显示削波警示条（`mixer-clip-hint`，不改行高）；**大幅提升可能削波**（保留后端硬限幅 ±1 + 警告日志；无自动限幅/归一化）；后端 `GAIN_LIMIT(-80,24)` 接受 +24；默认 0 dB 导出仍逐位一致；旧 `-60…+6 dB` 文案全部移除（仅历史注记）。
- **专辑封面（v0.2.4 并入）**：导入默认读**内嵌**封面（MP3/FLAC/M4A/NCM 解密后；front cover 优先；≤8 MiB；JPEG/PNG/WebP；仅内嵌、不联网/无网络请求；取不到/损坏/不支持→不显示、不占位、不破图；`source` 无封面时不写 `cover` 键）；项目流程页头部三阶段共用约 **84×84** 圆角封面（无封面不渲染占位）；**项目列表卡片本轮不显示封面**；旧项目不显示。
- **项目页按钮（v0.2.4 并入）**：项目卡片移除浮动删除、删除仅底部操作行（`打开项目`/`删除`/`下一步`；compact 无）；`pd-actions` 4 按钮 gap 8/分隔/可换行，长名与 1280/1440 不重叠。
- **本地构建与验证（仅本地；未发布；细节见 PRODUCT §9.1 M 与 QA §0.3f）**：dist `By9gFPof`（455,263 B，`49bc2798…`）/`BKblF6Mf`（150,894 B，`cbd399a8…`）/index `bd00969d…`（09:05）；本地包 dmg **131,854,069 B**（`080dfe03…`）/zip **117,832,576 B**（`eacfbb3f…`），构建 09:06–09:08，app 0.2.5、冒烟通过；旧 v0.2.4 本地包作废；真实 5 轨探针（左列 192/197、波形 786/941、6 行 122、滑块 ±24 0 居中、`vol-zero-tick`×6、`mixer-clip-hint`）。**QA §0.3f 定稿（1189/1189、0 failed、35 图）；REVIEW 第十部分 2026-12-30 09:40 通过；devmgr 独立（UI 54/54、gain 15/15、后端 17/17、默认 0 逐位同 SHA）**；35 图（新增 35=389,968B/09:21；重拍 34/33/28/14/06/10/22–25/27/30/01–09/11/13/16/17/21/26/02/12；沿用 15/18/19/20/29/31/32）。
- **本轮不改**：10 段 EQ/透亮度/干湿度/去电音/`de_muffle` 算法与导出格式；下载/校验仍 v0.2.3；本地新包/新 dist 仅本地验证（[RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md)）。

## v0.2.3 亮点（2026-12-29）

- **项目进度合并**：删除下方重复三卡，顶部进度条升级为可点击阶段导航（导入 → 分离 → 音色 → 混音），保留连线、状态与计数。
- **Master 置顶**：混音台主音量条移到轨道列表顶部，底部不再重复。
- **10 段图示均衡器**：每轨「EQ」按钮 → 10 段面板（32/64/125/250/500/1k/2k/4k/8k/16k Hz，±12 dB 步 0.5）；自带「清晰去闷」预设与「重置 EQ」；「特效」只留声像/透亮度/干湿度。
- **清晰人声 `de_muffle`**：转换默认开启、可关 A/B；新增「清晰（去闷）」预设，保留「自然（少电音）」（两预设 `protect 0.33`，官方语义 0.5 = 关闭保护）。
- **底栏精简**：各页摘要收敛为 ≤3 个关键项；底栏仍 68px 单行、主按钮 42px、次按钮 36px。
- **修复安装后 RVC 预训练资源缺失**：安装运行环境现在自动下载缺失模型（失败不致命，可重试）；RVC 预训练加入国内 ModelScope 镜像、重试与断点续传；设置页提示框内可直接「一键下载缺失依赖」。

更早版本：v0.2.2 加入波形拖动、透亮度/干湿度、子页签 + 68px 底栏 + 等高卡片与横向轨道行；v0.2.1 加入去电音、MusicCover Studio 应用名与新图标。见 [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) / [v0.2.2](docs/RELEASE_NOTES_v0.2.2.md) / [v0.2.1](docs/RELEASE_NOTES_v0.2.1.md)。

## 已知限制

- **平台**：macOS arm64 已实机验证；Windows、Linux、Intel Mac 与空机器完整联网首装未实机验证；安装包未签名/未公证。
- **专辑封面（v0.2.4 并入 v0.2.5 本地候选）**：仅读取歌曲文件**内嵌**封面（MP3/FLAC/M4A/NCM 解密后；front cover 优先）；**不联网抓取/不补图/无网络请求**；取不到、损坏、超过约 8MB 或格式不支持（如 Ogg/WAV 无内嵌）→ 不显示（不占位、不破图）；**项目列表卡片本轮不显示封面**；旧项目无封面不显示。
- **音量滑块 ±24 / 0 dB 居中（v0.2.5 本地候选）**：每轨响度与主音量 `-24…+24 dB` 步 0.5、默认 0 dB 居中；`+24≈15.85×`、`-24≈0.063×`；**大幅提升可能削波**（后端**硬限幅 ±1 + 警告日志**；**无自动限幅/归一化**；结果无 `peak`/`clipped` 字段，仅日志），建议留余量；+24 对正常电平素材会硬削波失真、对很小音量素材可正常提升；后端 clamp `[-80,+24]`（+30→+24、-100→-80）；0 dB/默认与旧输出逐位一致；旧 `-60…+6 dB` 为 v0.2.4 及更早历史。
- **v0.2.5 为本地候选、未发布**：下载/校验/Release 仍为 **v0.2.3**；v0.2.4/v0.2.5 本地候选包仅本地记录（v0.2.4 本地候选作废/历史；QA §0.3f 定稿 290,872B/09:23、REVIEW 第十部分 2026-12-30 09:40 通过；见 [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md)）x64/win 未本地构建、真实完整 `run_setup` 未跑、封面仅内嵌（Ogg/WAV 无封面不显示、GIF/BMP 不支持、>8MiB 忽略）、卡片不显示封面；发布待用户明确要求。
- **音质后处理不是“AI 修复”**：去电音、`de_muffle`、10 段 EQ、透亮度、干湿度均为确定性 DSP，不修跑调/咬字/情感，不改变音色身份；模型与训练素材仍是第一因素；效果主观、未做盲听。
- **模型下载依赖网络与第三方镜像**（hf-mirror / ModelScope / HuggingFace）；失败不会破坏运行环境，可重试或断点续传；fcpe 国内镜像为兼容回退，contentvec 镜像输出等价但字节不同；`swift.onnx` 可选且本应用未使用。旧版 v0.2.2 安装不含模型，请升级或手动一键下载。
- **重任务**：同一时间只建议跑一个分离/转换/训练任务。
- **多人声/对唱**：实验性，重叠与和声可能漏检。
- 完整风险与未验证项见 [QA_REPORT.md](docs/QA_REPORT.md)、[REVIEW.md](docs/REVIEW.md) 与 [ACCEPTANCE.md](docs/ACCEPTANCE.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [QUICKSTART.md](docs/QUICKSTART.md) | 新手教程：安装、各页面操作、常见问题 FAQ |
| [INSTALL.md](docs/INSTALL.md) | 安装/排错、模型下载与国内镜像、国内网络、FAQ |
| [PRODUCT.md](docs/PRODUCT.md) | 产品规格与完整功能说明 |
| [ACCEPTANCE.md](docs/ACCEPTANCE.md) | 验收清单与发布验收 |
| [DE_FAKE.md](docs/DE_FAKE.md) | AI 翻唱“假/闷”感成因与优化选项（电音、闷、齿音、气息、动态等） |
| [DE_ELECTRIC.md](docs/DE_ELECTRIC.md) | 去电音（S/SH 修复）说明 |
| [MIXER_DSP.md](docs/MIXER_DSP.md) | 透亮度 / 干湿度 / 10 段 EQ 的 DSP 配方与验证 |
| [RELEASE_NOTES_v0.2.3.md](docs/RELEASE_NOTES_v0.2.3.md) | v0.2.3（当前已发布）发布说明、下载校验、CI 与已知限制 |
| [RELEASE_NOTES_v0.2.5.md](docs/RELEASE_NOTES_v0.2.5.md) | v0.2.5 本地候选（未发布）：左列收窄 192/197 + 音量 ±24/0 居中 + 封面/项目页按钮（v0.2.4 并入）、本地构建记录与已知限制（v0.2.4 本地候选作废/历史） |
| [QA_REPORT.md](docs/QA_REPORT.md) · [REVIEW.md](docs/REVIEW.md) | 测试证据与开发经理评审（含 v0.2.3 发布记录；v0.2.5 本地候选 §0.3f 定稿 / 第十部分 09:40 通过；v0.2.4 见 §0.3e / 第九部分历史） |
| [ELECTRON.md](docs/ELECTRON.md) · [UI_NOTES.md](docs/UI_NOTES.md) | Electron 架构、打包与界面实现备注 |
| [ISSUE1_FIX.md](docs/ISSUE1_FIX.md) | Issue #1（RVC 预训练资源缺失）技术修复记录 |
| [COVER_IMPL.md](docs/COVER_IMPL.md) | v0.2.4 专辑封面技术记录（提取格式/安全/存储/导入/API/证据/限制） |
| [docs/screenshots/](docs/screenshots/) | 35 张真实 Electron 截图（v0.2.5 本地候选：新增 35；重拍 33/34/28/14/06/10/22–25/27/30/01–09/11/13/16/17/21/26/02/12；沿用 15/18/19/20/29/31/32；QA §0.3f） |

## 许可与致谢

[MIT License](LICENSE)；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。特别感谢 Applio、audio-separator / UVR、sherpa-onnx、ncmdump、Electron、Vue、Vite 与 RVC_natural 等开源项目。

仅用于处理你合法拥有或已获授权的音频与声音。问题与建议欢迎提 [Issue](https://github.com/Naiteiy/music-cover/issues)。
