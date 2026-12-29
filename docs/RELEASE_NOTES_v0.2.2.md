# MusicCover Studio v0.2.2

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

这是继 v0.2.1 首个公开发布版之后的**体验更新**：按用户试用反馈，补齐了**所有预览波形直接用鼠标拖动进度**、混音台每轨的**透亮度/干湿度**音色控制，并把卡片布局重做为**子页签 + 底部固定操作栏 + 等高卡片**，让 1280×800 与 1440×920 下的操作更稳定、主操作始终可见。

> 完整基线能力（Electron 桌面应用 + Logic Pro 风格界面、项目/工具双主线、UVR 分离与清洗、RVC 换声与模型导入、去电音（实验性）、混音导出、运行环境/模型引导）与 v0.2.1 相同，详见 [v0.2.1 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.1.md)。

## 下载

> 构建由 GitHub Actions 在 `v0.2.2` tag 上完成：[运行记录 52319847533](https://github.com/Naiteiy/music-cover/actions/runs/52319847533)（macOS 8m00s + Windows 3m18s + Publish 1m48s，全绿；tag `v0.2.2` → `be582dd`）；GitHub 会把附件名中的空格显示为点（本地构建产物为 `MusicCover Studio-…`）。

| 平台 | Release 附件 | 说明 |
|---|---|---|
| macOS 12+（Apple Silicon） | `MusicCover.Studio-0.2.2-arm64.dmg` | **推荐**；拖入「应用程序」即可 |
| macOS 12+（Apple Silicon） | `MusicCover.Studio-0.2.2-arm64.zip` | 免安装压缩版 |
| macOS（Intel，未实机验证） | `MusicCover.Studio-0.2.2-x64.dmg` / `…-x64.zip` | CI 交叉构建 |
| Windows 10/11 x64（**未实机验证**） | `MusicCover.Studio-0.2.2-x64-setup.exe` | NSIS 安装器；SmartScreen 选「更多信息 → 仍要运行」 |
| Windows 10/11 x64（**未实机验证**） | `MusicCover.Studio-0.2.2-x64-win.zip` | 免安装版 |

Release 页面：<https://github.com/Naiteiy/music-cover/releases/tag/v0.2.2>

> 说明：上文/下表以 **CI 构建的 Release 附件**为准（下载请从 Release 页面取）；本地验证包与 CI 产物的 app 内容一致，但容器哈希会因打包时间戳不同。本地验证（macOS arm64，main `edee1b8`，最终冻结 dist `index-Bx6pT2zf.js`/`style-Csk8zdlT.css`）：dmg `131,773,121 B`（sha256 `fc1dcea2…`）、zip `117,764,697 B`（sha256 `6909d83e…`）；DMG 挂载/拷出启动、zip 解压、无 Python 首启 13/13、真实桥接 UI 7 路由 1280×800 无 JS 错误/无横向溢出、子页签+底栏标记、底栏实测（68px/主按钮 42px/次按钮 36px/单行摘要/108px 留白）均已实测；横向轨道行/特效折叠/导出由 QA/devmgr/frontend 真实 Electron 验证。

### 校验（SHA-256，CI 产物）

<!-- CI_CHECKSUMS_START -->
| 附件（GitHub Release 文件名） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover.Studio-0.2.2-arm64.dmg` | 131,744,555 | `0c01ff510ae9dd479d9cb549e989571b51932952a7206bb0ca52842166cbe258` |
| `MusicCover.Studio-0.2.2-arm64.zip` | 117,764,688 | `c928a845e54a0e1dc1558a6ec7022a8cbad3f6ea8eb431cf2a8675d37d52be6b` |
| `MusicCover.Studio-0.2.2-x64.dmg` | 137,273,881 | `9b44fc862c0ffbc1c8e0b262d6c932ce3600e8594a0e2030f32e68d95b26d176` |
| `MusicCover.Studio-0.2.2-x64.zip` | 121,916,791 | `a16522e382a9c05c3d507b04490952d04b26f8f46c0d9fbf1c2a4a74c5235f79` |
| `MusicCover.Studio-0.2.2-x64-setup.exe` | 121,891,598 | `d0ae491bdd2fdd9d6dc0a867fb4da3a1998ab7a00a7732ff12e5dd04092c651c` |
| `MusicCover.Studio-0.2.2-x64-win.zip` | 153,932,498 | `53f6861e5c14da23aa0b1a18b479ecbae0e8446d3050666fa685c5f72d512afc` |
<!-- CI_CHECKSUMS_END -->

> 校验示例（macOS）：`shasum -a 256 MusicCover.Studio-0.2.2-arm64.dmg`；Windows PowerShell：`Get-FileHash .\MusicCover.Studio-0.2.2-x64-setup.exe -Algorithm SHA256`。以上 6 项来自 GitHub Release v0.2.2 的附件元数据（发布后复核）。

<!-- CI_SMOKE_START -->
本机对 CI Release 的 `MusicCover.Studio-0.2.2-arm64.dmg`（**131,744,555 B**；sha256 `0c01ff510ae9dd479d9cb549e989571b51932952a7206bb0ca52842166cbe258`，与 GitHub Release digest 一致）做了冒烟：只读挂载成功（含 app + `/Applications` 软链）→ 拷出 app（模拟拖入 Applications）→ `--app-version` = `MusicCover Studio 0.2.2`；Info.plist 0.2.2 / Name=DisplayName=Executable=MusicCover Studio / bundleID `com.naiteiy.musiccover`；app 内 `web/dist/assets` = `index-Bx6pT2zf.js`（sha256 `83508af5…`）+ `style-Csk8zdlT.css`（`0d0547cc…`），与冻结前端/仓库一致；`icon.icns` 与 `build/icon.icns` 同 hash（`876f3488…`）；`--print-runtime --no-python`（空 engines → `python_found:false`、app_dir 在 .app 内）；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI 1280×800：7 路由无 JS 错误/无横向溢出、`get_state().version=0.2.2`、`appName/menuFirstLabel=MusicCover Studio`、`zoomFactor=1`、`inner=1280×800`；带真实 Python 运行 6s 后退出：运行中 `rpc_server` PID 消失、无新增残留 rpc_server（退出清理正常）。Windows 产物由 CI 构建、**未在 Windows 实机运行**。
<!-- CI_SMOKE_END -->

> 构建未签名/未公证：macOS 首次打开请在「应用程序」里**右键 → 打开**（或 系统设置 → 隐私与安全性 → 仍要打开）。
> 安装包**不含** Python 引擎与模型：首次启动按引导完成两步——① 安装运行环境（约 10–40 分钟）② 下载模型（约 1.5 GB），之后可离线使用。

## v0.2.2 新增

### 1. 所有预览波形支持鼠标拖动进度指针

- **范围**：项目与工具里所有使用波形的预览——分轨/转换轨/结果卡片（`StemCard`）、音色转换页的源人声列表与转换轨、混音台每个通道条波形，以及混音台 transport 进度条（模型库仅试听按钮、无波形，不在拖动范围）。
- **操作**：在波形/进度条上**按下即定位**，按住拖动时播放指针连续跟随；松开后结束拖动。仍支持点击定位与键盘（方向键 / Home / End，保持 `aria` slider 语义）。
- **播放语义**：
  - 预览卡片：按下时若正在播放会先暂停，拖动期间只移动指针（进度/时间显示立即跟随），**松开后从新位置播放**；若此前未加载/未播放，则加载后从落点开始播放。同一时刻仍只有一个试听（audition 单例）。
  - 混音台：通道波形/transport 按下与拖动**实时 seek**（播放中从新位置继续，暂停时只移动指针），不重启页面/通道；松手保持当前播放状态。
- 光标 `grab/grabbing`、`touch-action: none`、拖动时禁止选中文本；拖动中不触发整页重绘/重建。

### 2. 混音台每轨「透亮度」与「干湿度」

混音台改为**横向轨道行**布局：每条音轨一行（左侧控制列约 **232–243px**（1280=232 / 1440=243）：**响度** -60…+6 dB 步进 0.5 dB + **「特效」按钮**（icon + 「特效」+ caret，默认折叠；展开后为 声像 / 透亮度 / 干湿度，同一时刻只展开一轨；重置紧凑）；右侧**横向波形**尽量拉长（1280 宽约 **746px**、1440 宽约 **895px**）；Master 为横向行；行高约 88px）；「透亮度」「干湿度」即位于该「特效」面板内，**实时预览与导出使用同一配方**。同时 v0.2.2 对齐了 Web Audio 预览与后端导出的**声像/电平规律**（等功率声像、推子/响度/Master 与后端同律），做到「预览≈导出」，避免试听与成品的声像/电平偏差：

| 控制 | 范围 / 默认 / 步进 | 实现 | 听感 |
|---|---|---|---|
| **透亮度** `brightness_db` | **-12 … +12 dB** / 0 / 0.5 dB | 高架滤波（high-shelf）：中心频率 **3200 Hz**、`Q=0.7071` | 正值提亮/更“透”，负值更闷 |
| **干湿度** `wet` | **0 … 100%**（0…1）/ 0 / 1% | 线性干湿比 `dry=1-wet`；混响为**确定性立体声卷积混响**（1.2 s IR、20 ms 预延迟、固定种子 xorshift32、指数包络 + 5 ms 淡入 + 一阶低通、每声道能量归一化） | 0 为全干；越高空间/混响感越强 |

- **实时预览**：每轨 Web Audio 链为 `BufferSource → Biquad(highshelf 3200Hz, gain=brightness_db) → Gain(推子) → 声像/上混（mono×0.7071；stereo×1）→ ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2) → 分支：dry(1-wet) → master；wet → Convolver(IR, normalize=false) → wet(wet) → master`（`gl/gr = min(1, √2·cosθ)` / `min(1, √2·sinθ)`，与后端 `_pan_gains` 同律；v0.2.2 修复了旧 `StereoPanner` 对立体声输入在中心位置的 −3 dB 偏差）；拖滑块通过 `setTargetAtTime` 实时生效，**不重启播放**；静音/独奏/推子/声像语义不变。
- **导出**：`export_mix` 的 `tracks[]` 与 `files[]` 每项支持可选 `brightness_db`、`wet`（缺省/0 时跳过处理，**与旧版输出逐位一致**）；非法数值给中文可读错误；日志记录每条 `透亮度 ±x dB，干湿度 n%`；导出时长/采样率/声道不变，混响尾部按总时长截断。
- **预览=导出同律**：声像采用等功率 pan（`gl/gr = min(1, √2·cosθ)`/`min(1, √2·sinθ)`，与后端 `_pan_gains` 同律；立体声输入不额外 −3 dB，mono 先 ×0.7071 上混）、推子/增益/Master 与后端 `export_mix` 同律；透亮度/干湿度与后端同配方；湿声尾部按总时长截断（不延长导出）；拖动滑块实时生效不重启播放。混音台导出前请以实际导出文件复核（不同设备/耳机的听感差异仍存在）。
- **重置**：轨道行重置同时还原 响度/声像/透亮度/干湿度（0 dB / 0 / 0 / 0）；Master 不参与透亮度/干湿度；控件有明确标签与当前数值显示。
- **不夸大**：这两项是**确定性 DSP 音色处理（高架 EQ + 卷积混响）**，**不是 AI 音质修复/降噪/修音/去电音**，不能修复劣质录音或劣质模型带来的机械感；效果因曲目/人声/模型/设备而异、未做大规模盲测，建议从透亮度 ±2–4 dB、干湿度 15–40% 起步做 A/B 试听，并以导出结果复核。

**实现与验证摘要**（细节与 JS 参考实现见 [docs/MIXER_DSP.md](https://github.com/Naiteiy/music-cover/blob/main/docs/MIXER_DSP.md)）：

- **旧行为逐位一致**：缺省 / 显式 0 / null 的 `brightness_db`/`wet` 不进入 DSP，输出与 v0.2.1 **SHA 相同**；`export_mix` 返回结构不变。
- **透亮度**：RBJ high-shelf 3200 Hz（S=1 ⇔ Q=0.7071）±12 dB；实测 8 kHz 能量 +12 dB → 约 14.9×、-12 dB → 约 0.067×，200 Hz 基本不变。
- **干湿度**：确定性立体声卷积混响（1.2 s 含 20 ms 预延迟、双种子 xorshift32、-60 dB 指数包络、单位能量 IR）；线性干湿比；**不延长导出时长**（混响尾按总时长截断，短轨尾响到总时长，与 Web Audio 预览一致）。
- **前后端同配方**：Electron 45.8.2 Web Audio 实测 highshelf 与 Python RBJ 相对误差 ≤1.4e-7；`ConvolverNode(normalize=false)` 脉冲输出即 IR；仅左输入→右输出为 0；JS/Python 生成 IR 一致。
- **性能**：3 分钟立体声（+6 dB / wet 40%）总耗时约 1.03 s（含解码/写文件；DSP 约 0.66 s），远低于 10 s/轨目标。
- **测试**：`tests/test_mixer.py` 13/13（旧 6 + 新 DSP 7）；QA `tests/test_v022_dsp.py` 8/8；`tests/test_v02_backend.py` 7/7；`tests/test_pipeline.py --skip-uvr` 191 passed；tracks/files 两模式同源同参输出 SHA 相同；clamp/非法值/日志/muted 校验按契约。

### 3. 卡片布局重做：子页签 + 底部固定操作栏 + 等高卡片

- **不再并排使用高度不可控的不对称卡片列**：功能分区改用 **子页签（SubTabs）**（Logic 风格分段/下划线标签，带数量 badge），一次只展示一个页签；页签内容单列或等高网格（`stretch`、等宽等高、固定 `min-height`）。
- **底部固定操作栏（BottomActionBar）**：sticky 于内容区底部、实色 + 顶部分隔线（`--actionbar-h: 68px`）；**最终高度约 68px**（v0.2.2 最终按用户反馈定稿：**单行摘要、主按钮约 42px、次按钮约 36px**、整体更紧凑；1280×800 下仍不遮挡内容/不横向滚动）；承载当前页主操作与关键摘要（当前选择/模型/保存点/参数/数量/阻塞原因），主按钮固定右侧；内容区底部留白，Toast 自动抬到底栏上方、不重叠；切页签/滚动时位置固定不漂移。
- **各页面**：
  - **首页**：统计条（4 等宽卡）→ 最近项目（全宽等高网格）→ 独立工具（4 等宽卡）→ 最近任务（全宽卡）。
  - **新建项目**：上传原唱 → 项目设置（单列/等高分组）→ 底栏「创建项目并开始分离」。
  - **项目详情**：分离阶段 `分离设置 | 分离结果(N)` + 底栏「开始/重新分离」；音色阶段 `转换 | 模型库 | 转换结果(N)` + 底栏摘要 + 转换按钮；混音阶段 `混音 | 导出` + 底栏 transport（播放/停止/时间）+ 导出按钮；**混音台为横向轨道行**（左控制列约 232–243px（1280=232/1440=243）：响度 + 「特效」按钮默认折叠，展开含声像/透亮度/干湿度、同时只展开一轨；右侧横向波形约 746px（1280）/ 895px（1440）；Master 横向行；行高约 88px），全宽无横向滚动。
  - **工具页**：分离台 `分离设置 | 分离结果`；音色转换同音色阶段（含文件上传）；人声训练 `训练设置 | 模型与保存点`；混音台 `混音 | 导出`（同为横向轨道行 + Master 横向行）——均带底栏主操作与摘要。
  - **设置 / 项目列表**：全宽分组 / 等高网格，不出现并排不等高卡。
- 1280×800 与 1440×920 均无横向滚动；主操作在底栏始终可见；切页签不导致布局漂移；内容区底部留白，Toast 不压底栏；保留既有语义/aria/文案，并新增自动化用 `data-testid`（如 `subtab-*`、`actionbar`、`action-primary`、`waveform`、`mixer-tone-brightness`、`mixer-tone-wet`、`transport-progress`）。

## 兼容性与升级

- **从 v0.2.1 升级**：直接安装 v0.2.2 覆盖应用即可；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用。
- **旧项目/旧工具输出/旧 API 调用**（不带 `brightness_db`/`wet` 字段）行为不变；`export_mix` 返回结构不变（`rel/path/duration`）；缺省或 0 值与旧版输出逐位一致。
- 旧数据里的 `brightness_db`/`wet` 缺省按 0 处理；无需迁移。
- 数据位置与清理方式不变（详见 [docs/INSTALL.md](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md) §11）。

## 安装与首次配置

1. 下载对应安装包并安装（macOS：dmg 拖入「应用程序」；Windows：运行 setup.exe）。
2. 首次打开按界面引导：
   - **安装运行环境**：首页/设置 →「安装/修复运行环境」（约 10–40 分钟，日志在 `userData/logs/setup.log`）。
   - **下载模型**：设置 →「缺失依赖」→ 一键下载全部（约 1.5 GB）。
3. 数据默认保存在：macOS `~/Library/Application Support/MusicCover Studio/workspace`；运行环境在 `<userData>/engines`；可用 `MUSIC_COVER_DATA`、`MUSIC_COVER_ENGINES_DIR` 覆盖。

## 已知限制与未验证项

- **macOS arm64 已实机验证**（含 CI Release `arm64.dmg` 本机冒烟：挂载/拷出/`--app-version`/dist/icon/无 Python 首启 13/13/退出清理）；**Windows/Linux 实机、Intel Mac、空机器完整联网首装**未验证；**Intel Mac（x64）由 CI 交叉构建，未实机运行**；安装包**未签名/未公证**。
- **截图说明**：`docs/screenshots/` 中 01–21 部分旧图为 v0.2.1 布局；v0.2.2 新布局/波形拖动/横向轨道行混音台/透亮度-干湿度截图由 QA 重拍/新增（见 QA 报告与 README 截图说明）。
- **中间构建作废声明**：v0.2.2 发布前曾出现底栏 60px/84px（两行摘要）、旧竖向通道条混音台、以及 320–370px 宽左控制列的中间构建；这些均**作废**，不提供下载/校验，最终以本说明与 GitHub Release v0.2.2 的附件为准（底栏 68px 单行、主按钮 42px、次按钮 36px；混音台横向轨道行、左控制列约 232–243px、横向波形约 746/895px、FX 按钮 icon+「特效」+caret、行高约 88px）。
- **dev 源码运行**：菜单栏顶层应用名/Dock/切换器仍显示 Electron（Electron.app bundle 限制）；**打包 app** 菜单栏/Dock/切换器/关于/进程名均为 MusicCover Studio，验收以打包 app 为准。
- 透亮度/干湿度为确定性 DSP（高架 EQ + 卷积混响），**不是 AI 音质修复/降噪/修音/去电音**，不能修复劣质录音或模型机械感；听感与效果因素材/模型/设备而异，未做大规模盲测。
- 波形拖动依赖指针/触控与键盘；在极小窗口或超长音频下拖动定位精度受波形像素密度限制（仍可配合时间显示/键盘微调）。
- 去电音（v0.2.1 引入）仍为实验性功能，效果因曲目/模型而异（主观听感，未做盲测）。
- 同一时间只建议跑一个分离/转换/训练任务；多人声/对唱为实验性，重叠与和声可能漏检。
- 完整风险与证据见 [docs/QA_REPORT.md](https://github.com/Naiteiy/music-cover/blob/main/docs/QA_REPORT.md) 与 [docs/REVIEW.md](https://github.com/Naiteiy/music-cover/blob/main/docs/REVIEW.md) 的 v0.2.2 章节。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [产品规格](https://github.com/Naiteiy/music-cover/blob/main/docs/PRODUCT.md) · [Electron 架构](https://github.com/Naiteiy/music-cover/blob/main/docs/ELECTRON.md) · [验收清单](https://github.com/Naiteiy/music-cover/blob/main/docs/ACCEPTANCE.md)
- [混音 DSP 配方与验证](https://github.com/Naiteiy/music-cover/blob/main/docs/MIXER_DSP.md) · [QA 报告](https://github.com/Naiteiy/music-cover/blob/main/docs/QA_REPORT.md) · [评审记录](https://github.com/Naiteiy/music-cover/blob/main/docs/REVIEW.md)
- [v0.2.1 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.1.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。特别感谢 Applio、audio-separator/UVR、sherpa-onnx、ncmdump、Electron、Vue、Vite 与 RVC_natural 等开源项目。仅用于处理你合法拥有或已获授权的音频与声音。
