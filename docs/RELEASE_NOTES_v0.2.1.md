# MusicCover Studio v0.2.1

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

这是 MusicCover Studio 的**首个公开发布版**：在 v0.2（Electron 桌面化、Logic Pro 风格与项目/工具新架构）基础上，按用户试用反馈补齐了音色命名、去电音、应用名与极简图标。

## 下载

> 构建由 GitHub Actions 在 `v0.2.1` tag 上完成（[运行记录](https://github.com/Naiteiy/music-cover/actions/runs/52209717039)）；GitHub 会把附件名中的空格显示为点（本地构建产物为 `MusicCover Studio-…`）。

| 平台 | Release 附件 | 说明 |
|---|---|---|
| macOS 12+（Apple Silicon） | `MusicCover.Studio-0.2.1-arm64.dmg` | **推荐**；拖入「应用程序」即可 |
| macOS 12+（Apple Silicon） | `MusicCover.Studio-0.2.1-arm64.zip` | 免安装压缩版 |
| macOS（Intel，未实机验证） | `MusicCover.Studio-0.2.1-x64.dmg` / `…-x64.zip` | CI 交叉构建 |
| Windows 10/11 x64（**未实机验证**） | `MusicCover.Studio-0.2.1-x64-setup.exe` | NSIS 安装器；SmartScreen 选「更多信息 → 仍要运行」 |
| Windows 10/11 x64（**未实机验证**） | `MusicCover.Studio-0.2.1-x64-win.zip` | 免安装版 |

### 校验（SHA-256，CI 产物）

| 附件 | 大小 | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.1-arm64.dmg` | 131,717,223 B | `d33ab3663e142f5e97c6bf258a11fa2941d681a51c410fee05abf771afba59f1` |
| `MusicCover.Studio-0.2.1-arm64.zip` | 117,738,339 B | `2a26e810c4e245fba4bb97daf333cb586e9ab8a9095c30cbb2705249782e1414` |
| `MusicCover.Studio-0.2.1-x64.dmg` | 137,255,308 B | `9abc877414fc6fee5336dab1a35cacd3c47d372a7d6a7e0379eb35fe63ed7123` |
| `MusicCover.Studio-0.2.1-x64.zip` | 121,890,442 B | `1adbfb1b3822cb4d100c0bee6b95a7035b49e853700c50f6ff21c84a1cb18b2d` |
| `MusicCover.Studio-0.2.1-x64-setup.exe` | 121,870,427 B | `d7b29a6e2a5ad00d82739c5718e4d2f9972841ebb7d50a7e125830f5f86a0f59` |
| `MusicCover.Studio-0.2.1-x64-win.zip` | 153,906,130 B | `897c5e3e422429955e7249beab64b371b068718c4e9d6a29bef02cd56e520119` |

本机对 Release 的 `arm64.dmg` 做了冒烟：只读挂载 → `--app-version` = `MusicCover Studio 0.2.1`；app 内 `web/dist/assets` = `index-C8uay1ls.js` + `style-D20E0S05.css`（与验证过的冻结前端一致）；`icon.icns` 与 `build/icon.icns` 同 hash；Info.plist 0.2.1 / MusicCover Studio。Windows 产物由 CI 构建、未在 Windows 实机运行。

> 构建未签名/未公证：macOS 首次打开请在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
> 安装包**不含** Python 引擎与模型：首次启动按引导完成两步——① 安装运行环境（约 10–40 分钟）② 下载模型（约 1.5 GB），之后可离线使用。

## 这个版本能做什么

- **Electron 桌面应用 + Logic Pro 风格界面**：中性深灰、单一 Logic 蓝、系统字体、Logic 式通道条混音台；mac 原生红绿灯 / Windows 自绘窗口按钮；无浏览器、无 HTTP 后端。
- **两条主线**：
  - **项目线**：新建项目（必须上传原唱，支持网易云 `.ncm` 自动解密、mp3/wav/flac/m4a、视频提取音轨）→ **分离 → 音色 → 混音** 三阶段同页完成，持久保存。
  - **工具线**：分离台、音色转换、人声训练、混音台四个独立工具，随用随走。
- **分离与清洗**：UVR 人声/伴奏（MDX HQ3 / Kim Vocal 2 / HP-Karaoke）→ 去混响 → 降噪；可选多人声分轨（`人声 A/B` + `合唱/重叠`）。
- **RVC 换声**：模型与保存点试听/设为当前/批量转换；变调、`rmvpe/fcpe`、`index_rate`、`protect`。
- **导入自己的 RVC 模型**：`.pth`（多保存点）+ 可选 `.index` + 可选参考音频，自动生成试听；同名不覆盖、坏文件/`G_*`/`D_*`/非法名拒绝。
- **混音所见即所得**：M/S、声像、竖直推子、电平、Master、Web Audio 实时试听；导出 WAV（44.1 kHz/16-bit/立体声）或 MP3（320 kbps）。
- **开箱引导**：无 Python 也能开窗；设置页一键安装/修复运行环境、下载模型；任务中心集中查看进度/日志/失败原因。

## v0.2.1 新增（试用反馈）

- **转换轨以音色名命名**：项目、工具、混音通道条的转换轨直接显示模型名（如 `test01`、`Naiteiy_tain_mic`），不再显示长源名；源人声与保存点放子标题；旧数据自动兼容。
- **可选去电音（实验性）**：转换面板新增「去电音修复（S/SH 电音，实验性）」（默认开启、可关闭 A/B）与「自然（少电音）」预设（`protect 0.5` / `index_rate 0.5` / `rmvpe` / 原调）。
  - 原理：S/SH 电音修复（sibilant transplant，适配自 [RVC_natural](https://github.com/yurij-maruda/RVC_natural)，MIT）——在长 S/SH 片段用原始输入的真实气声替换转换输出的高频。
  - 局限：只修长擦音的高频“电子感”，**不消除劣质模型/素材造成的整体机械感**；`segments=0`（无长 S/SH）属正常；模型与素材仍是第一因素。详见 [docs/DE_ELECTRIC.md](https://github.com/Naiteiy/music-cover/blob/main/docs/DE_ELECTRIC.md)。
- **应用名统一为 MusicCover Studio**：打包 app 的菜单栏、Dock、切换器、关于面板、进程名/Info.plist 均为 MusicCover Studio（dev 源码运行仍显示 Electron，属 Electron.app bundle 限制）。
- **极简新图标**：深石墨圆角底 + 5 根银白圆角竖条，仅中间一根 Logic 蓝；无圆环/星芒/投影；Dock/任务栏/关于/顶栏/favicon 统一。

## 安装与首次配置

1. 下载对应安装包并安装（macOS：dmg 拖入「应用程序」；Windows：运行 setup.exe）。
2. 首次打开按界面引导：
   - **安装运行环境**：首页/设置 →「安装/修复运行环境」（约 10–40 分钟，日志在 `userData/logs/setup.log`）。
   - **下载模型**：设置 →「缺失依赖」→ 一键下载全部（约 1.5 GB）。
3. 数据默认保存在：macOS `~/Library/Application Support/MusicCover Studio/workspace`；运行环境在 `<userData>/engines`；可用 `MUSIC_COVER_DATA`、`MUSIC_COVER_ENGINES_DIR` 覆盖。详见 [docs/INSTALL.md](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)。

## 已知限制与未验证项

- macOS arm64 已实机验证；**Windows/Linux 实机、Intel Mac、空机器完整联网首装**未验证；安装包未签名/未公证。
- 去电音为实验性功能，效果因曲目/模型而异（主观听感，未做盲测）。
- 同一时间只建议跑一个分离/转换/训练任务；多人声/对唱为实验性，重叠与和声可能漏检。
- 完整风险与证据见 [docs/QA_REPORT.md](https://github.com/Naiteiy/music-cover/blob/main/docs/QA_REPORT.md) §10、[docs/REVIEW.md](https://github.com/Naiteiy/music-cover/blob/main/docs/REVIEW.md)。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [去电音调研](https://github.com/Naiteiy/music-cover/blob/main/docs/DE_ELECTRIC.md) · [产品规格](https://github.com/Naiteiy/music-cover/blob/main/docs/PRODUCT.md) · [Electron 架构](https://github.com/Naiteiy/music-cover/blob/main/docs/ELECTRON.md)
- [QA 报告](https://github.com/Naiteiy/music-cover/blob/main/docs/QA_REPORT.md) · [验收清单](https://github.com/Naiteiy/music-cover/blob/main/docs/ACCEPTANCE.md) · [评审记录](https://github.com/Naiteiy/music-cover/blob/main/docs/REVIEW.md)

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。特别感谢 Applio、audio-separator/UVR、sherpa-onnx、ncmdump、Electron、Vue、Vite 与 RVC_natural 等开源项目。仅用于处理你合法拥有或已获授权的音频与声音。
