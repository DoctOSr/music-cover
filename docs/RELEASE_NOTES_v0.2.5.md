# MusicCover Studio v0.2.5（未发布 · 本地候选）

> ⚠️ **本版本尚未发布，仅本地实现 / 本地构建 / 本地验证**：**未执行** `git push`、`git tag`、GitHub Release、`gh release`/`gh repo edit` 等任何远端/发布操作。**当前最新已发布 = v0.2.3（2026-12-29）**——Release [v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)（tag `v0.2.3`→`34dd1f1`；CI run 52429843988；6 附件）；GitHub `main` 为 `72a8386`（v0.2.3 后 docs 修复，不含 v0.2.4/v0.2.5 代码）；本地 `git log` 为 `cab9275`（v0.2.4 本地候选提交，未 push）+ v0.2.5 工作区改动。**v0.2.5 仅为本地候选（版本号已本地 bump 为 0.2.5），未提交/未打 tag/未触发 CI/未创建 Release**。下载/校验请仍以 [Release v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3) 为准；本文件是**本地候选草稿**，不构成发布说明；待用户明确要求发布后，才补 CI/Release/6 附件校验与正式发布记录。
>
> **v0.2.5 本地候选范围（CONTRACT_V2 §12）**：① **混音台左列再收窄**——`clamp(232px,21%,268px)` → `clamp(192px,17%,212px)`（1280≈192 / 1440≈197），波形随之变长约 **786px@1280 / 941px@1440**；② **音量滑块对称 -24…+24 dB、默认 0 dB 居中**——每轨「响度」与 Master「主音量」统一 `min=-24, max=24, step=0.5`、默认 0 dB、滑块位于正中；对称「中点填充」+ 50% 处 0 dB 中心刻度；**v0.2.4 本地候选（专辑封面/项目页按钮/混音台 4 行）已合并入 v0.2.5，v0.2.4 本地候选作废/历史**（旧 v0.2.4 本地包已移出 `release/` 作废）。
>
> **与 v0.2.4 本地候选的关系**：v0.2.4 是上一轮本地候选（未发布；本地包 dmg 131,875,243 B/`b7855fb3…`、zip 117,821,123 B/`a0a0c7fd…`，已移出 `release/` 至 `/tmp/mc-obsolete-release-v024/` **作废**，仅历史）；v0.2.5 在其基础上继续调整混音台左列宽度与音量滑块并取代 v0.2.4 本地候选；v0.2.4 的专辑封面/项目页按钮/4 行布局等改动均包含在 v0.2.5 中。

**本地 AI 翻唱工作台 · 把「上传原唱 → 分离 → 换声 → 混音导出」收进一个桌面应用。** 全程本机处理，音频不上传云端。

v0.2.5 是按用户试用反馈做的**本地候选增量**（基于已发布的 v0.2.3 + v0.2.4 本地候选改动）：混音台左侧列更窄、波形更长；音量/主音量滑块改为对称 **-24…+24 dB** 且 **0 dB 默认居中**（一半负、一半正，想推大音量有充足余量），并加中点填充与 0 dB 中心刻度；同时保留 v0.2.4 的专辑封面（导入提取内嵌封面、项目流程头部展示）、项目页按钮布局与混音台左列 4 行；核心功能与 v0.2.3 一致（10 段图示 EQ 面板、进度合并、Master 上移、`de_muffle`、底栏精简、Issue #1 安装含模型/下载鲁棒性/国内镜像、波形拖动、透亮度/干湿度等）。

## 本地候选构建（仅本机验证；未发布、无 CI/Release）

> **无 v0.2.5 GitHub Release / 无 CI 产物 / 无 v0.2.5 下载链接**；以下为本地 `npm run dist:mac` 构建与冒烟记录，**仅供本地验证**，不作为正式发布包分发。**当前已发布仍为 v0.2.3**（Release 6 附件，见 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)）。旧 v0.2.4 本地候选包（dmg 131,875,243 B/`b7855fb3…`；zip 117,821,123 B/`a0c0c7fd…`）已移出 `release/` 至 `/tmp/mc-obsolete-release-v024/` 作废；旧 v0.2.3 本地验证包在 `/tmp/mc-obsolete-release-v023/` 作废；`release/` 仅保留 v0.2.5 本地候选包（已 gitignore）。

| 本地候选产物（`release/`，v0.2.5） | 大小（bytes） | SHA-256 |
|---|---|---|
| `MusicCover Studio-0.2.5-arm64.dmg` | 131,854,069 B / 126 MiB | `080dfe0324ac06161b973768e2ec73a0e2ffae846b1fb7498ee4fd45d27677c1` |
| `MusicCover Studio-0.2.5-arm64.zip` | 117,832,576 B / 112 MiB | `eacfbb3f39aa6edb436f43b42c32e355c7361ba9dc9675b2cf7247deb17821c8` |
| `release/mac-arm64/MusicCover Studio.app` | 约 265 MB | app 内 dist=`index-By9gFPof.js` + `style-BKblF6Mf.css`（与仓库 `web/dist` 同 hash）；`icon.icns`=`build/icon.icns`（`876f3488…`）；Info.plist 0.2.5 / MusicCover Studio；`--app-version`=`MusicCover Studio 0.2.5` |

- **本地候选构建信息**：main 基线 `cab9275`（v0.2.4 本地候选提交，未 push；其父 `72a8386` = GitHub 当前 main/v0.2.3 后 docs 修复）+ v0.2.5 本地工作区改动（未提交；本地 commit 由 lead 统一，未 push）；frontend 冻结 dist `index-By9gFPof.js` / `style-BKblF6Mf.css`（`bd00969dcd061b14e116921a40d6e29ae68940fba243a6842af0106272872a29`）；`2026-12-30 09:06–09:08` 本地 `npm run dist:mac`（build:web 复现冻结 dist → zip → `scripts/make_dmg.sh`/hdiutil，`hdiutil verify` 通过）。
- **本地冒烟**：DMG 只读挂载→拷出 app→`--app-version`=`MusicCover Studio 0.2.5`；`--print-runtime --no-python`（空 engines→`python_found:false`、app_dir 在 .app 内）；zip 解压→`MusicCover Studio 0.2.5`；无 Python 首启 `tests/electron_firstrun.js` **13/13**、无 JS 错误；真实桥接 UI@1280×800：7 路由无 JS 错误/无横向溢出；`get_state().version=0.2.5`；`info()`：appName=`MusicCover Studio`、appVersion=0.2.5、packaged=true、menuFirstLabel=`MusicCover Studio`、zoomFactor=1、inner=1280×800；**包内核对**：app 内 `electron/main.js`/`preload.js`、`backend/covers.py`/`bridge.py`/`rpc_server.py`/`separation.py`/`config.py`、`scripts/setup_macos.sh` 与仓库**逐文件同 hash**；`icon.icns`=`876f3488…`；dist=`index-By9gFPof.js`（`49bc2798…`；455,263 B）+`style-BKblF6Mf.css`（`cbd399a8…`；150,894 B）+index `bd00969d…`；bundle `vol-zero-tick`=4、`vol-end`=8、`mixer-clip-hint`=1、`fill-lo`=2、`fill-hi`=2、`v0.2.5`=1、`project-cover`=1、`project_cover`=3、`master-summary`=1、`pc-del`=0、旧 `min="-60"`=0；**真实项目副本实测（庐州月 5 轨+Master；1280×900/1440×900）**：① 左列 `.tr-left` **192px@1280 / 197px@1440**；波形内容（skeleton/canvas）**786px@1280 / 941px@1440**（`.tr-right` 列 796/951；行宽 1005/1158；行高全 **122px**、Master **122px**）；② 操作行 `特效` 67×26 / `EQ` 34×26 / `重置` 40×26：两两**不重叠**、无截断、距列边 **4px**（`fxEdgeGap=4`）；③ 每轨与 Master 滑块：`min=-24`、`max=24`、`step=0.5`、默认 `value=0`、显示 `0.0 dB`、`--fill-lo/--fill-hi`=`50%/50%`；`vol-zero-tick`×6、端点 `-24`/`+24`；`title`/aria=`-24…+24 dB（0 dB 居中）…`；④ 交互：设 **+24** → `+24.0 dB`、fill `50%→100%`、`mixer-clip-hint` 出现（「已大幅提升（> +12 dB），可能削波…」）；**+12** 不出现、**+13** 出现；设 **-24** → `-24.0 dB`、fill `0%→50%`；回 **0** → `0.0 dB`、`50%/50%`、提示消失；⑤ `master-summary`=「导出格式 WAV·参与导出 2 / 5 条 保存至 项目 exports」；无横滚；旧 `-60/+6` 文本=0；⑥ 退出清理：带真实 Python 运行 6s 后退出→运行中 rpc PID 消失、无新增残留（`new_rpc_after_exit=[]`）。
- **发布纪律**：v0.2.5 未 push、未打 tag、未触发 CI、未创建 Release；GitHub 仍 v0.2.3（main `72a8386`、tag `v0.2.3`→`34dd1f1`、Release v0.2.3 6 附件）；本地 `git log` 为 `cab9275`（未 push）；是否/何时发布由用户明确决定；本文件在获得明确发布要求前保持「未发布 · 本地候选」状态（发布时再补 CI run、6 附件 bytes/SHA-256、CI 冒烟、Release URL）。

## v0.2.5 新增

### 1. 混音台左列再收窄（192 / 197；波形 ≈786 / 941）

- **左列宽**：`.tr-main` 第一列 `clamp(232px, 21%, 268px)` → **`clamp(192px, 17%, 212px)`**（1280≈**192px** / 1440≈**197px**）；`≤1120px` 媒体查询 `clamp(184px, 22%, 204px)`；`≤900px` 仍单列；列 gap 保持 10（`≤1120` 为 8）。
- **右侧波形随之变长**：约 **786px@1280 / 941px@1440**（原 746/895；实测为准，误差 ±4px）；行宽/行高（约 122px）/4 行结构不变；Master 行同宽。
- **左列 4 行内容在 192px 内不溢出、不换行、不裁关键值**：head（色点 + 音色名省略+`title` + M/S/试听 22px + 删除 20px）、meta（子标题省略 + kind/状态徽标）、音量行（`响度` + range 占满剩余 + dB 值）、操作行（`特效` + `EQ` + `重置`：高约 26px、gap 7、重置靠右）；按钮 rect 互不重叠、距列边 ≥4px；文字不截断（`title` 兜底但视觉不挤压）。
- 5 轨纵向滚动、无横滚；1440/1280 无溢出；`data-testid`/aria/交互/EQ 面板/FX 展开不变（`mixer-volume`/`mixer-volume-value`、`mixer-fx-toggle`、`mixer-eq-toggle`、`channel-reset`、`master-row`/`master-volume`、`channel` 等）。

### 2. 音量滑块：对称 -24…+24 dB，0 dB 居中（默认）

- **每轨「响度」与 Master「主音量」滑块统一**：`min=-24, max=24, step=0.5`，**默认值 0 dB**，滑块位于正中（一半负、一半正）；`data-testid=mixer-volume` / `master-volume` 的 `min`/`max`/`step`/`value` 同步；`mixer-engine` `GAIN_MIN=-24`、`GAIN_MAX=24`（`setGainDb`/`setMasterGainDb` clamp）；`gainFill`/电平表映射同步（`(db+24)/48`）；后端 `GAIN_LIMIT_DB=(-80, 24)` 已接受 +24（无需改；验证 payload/log/导出/削波）。
- **视觉（对称中点填充）**：从 0 dB 中心到当前滑块位置高亮（正向向右、负向向左），其余轨道灰；滑块轨道 **50% 处显示 0 dB 中心刻度**（细线；thumb 居中时被覆盖，移动后可见）；dB 值显示 `0.0 dB` / `+24.0 dB` / `-24.0 dB`；`title`/aria 说明 `-24…+24 dB（0 dB 居中）`。
- **范围与削波**：+24 dB 相对 0 dB 为 10^(24/20)≈**15.85×** 增益；-24 dB≈**0.063×**；大幅提升可能削波（保留后端硬限幅 ±1 + 警告）；**默认 0 dB 导出仍逐位一致**。
- **文案清理**：移除界面/文档/测试中的旧 `-60…+6 dB` 当前范围文案（历史文档可保留历史注记）；旧 UI 标题/说明/加载状态量程随新范围更新。
- **测试**：滑块 `min/max/step/default/中心位置`（thumb 位于轨道 50%±2px）；±24、±12、0 设置后 dB 显示/导出 payload `gain_db`/`master_gain_db`/日志/增益倍数（或导出能量）正确；后端 clamp 允许 +24、越界被夹取；默认零逐位；中心刻度/填充方向截图；左列宽度/波形宽度/按钮 rect 新断言；更新旧 -60/+6 断言；回归（EQ/透亮/干湿/拖动/重置/底栏/进度/封面/项目页按钮）。

### 3. 继续包含 v0.2.4 本地候选改动（专辑封面 / 项目页按钮 / 混音台 4 行）

- **专辑封面**（导入时提取内嵌封面：MP3 ID3v2 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后内嵌；可选 ffmpeg 回退；≤约 8 MB + magic 校验；失败/无封面不阻塞导入）：存 `workspace/projects/<pid>/cover.<jpg|png|webp>` + `project.source.cover`；新增可选 RPC `project_cover(project_id)`（按需返回 `{data_url,mime,size}`；无封面 `{data_url:null,mime:""}`；不塞进 `get_state`/`get_project`）；`ProjectDetailPage` 头部 `data-testid="project-cover"`（约 84×84；无封面不渲染占位/加载失败隐藏/三阶段共用）；仅内嵌封面、不联网抓取；历史项目不自动补封面。
- **项目页按钮布局**：`ProjectCard` 移除封面右上浮动删除（与格式徽标重叠），删除仅底部操作行；`pd-actions` gap ≥8px/分隔/`flex-wrap`，长项目名 1280/1440 不重叠。
- **混音台左列 4 行**：head / meta / 音量行 / 操作行（`特效`+`EQ`+`重置`）；行高约 118–124px（v0.2.5 实测 122px）、Master 行对齐同高（第 4 行导出摘要）；展开特效约 +100px；EQ 浮层 880×389 不变；5 轨纵向滚动、无横滚。
- **详细说明**见 [v0.2.4 本地候选草稿](RELEASE_NOTES_v0.2.4.md)（已作废/历史；其中本地包 hashes 已作废，v0.2.5 以本文件与 Release v0.2.3 为准）。

### 4. 附带修复（v0.2.3 发布记录，非 v0.2.4/v0.2.5 代码）

- **Release Contributors「1280」误识别**：GitHub Release 的 Contributors 取自说明中的 `@mention`；v0.2.3 发布说明中的 `UI@1280×800` 等被识别为 GitHub 用户 `1280`。已改写 v0.2.2/v0.2.3 发布说明（去除数字 @mention）并 `gh release edit`；v0.2.2/v0.2.3 Release 页面已无 Contributors/1280。属文档/发布记录修复，不影响产物。

## 兼容性与升级（本地候选）

- 从 v0.2.3（已发布）或 v0.2.4 本地候选升级：v0.2.4 本地候选已作废，使用 v0.2.5 本地候选包验证；`userData`（项目/模型/设置/训练集/运行环境）默认保留沿用；v0.2.5 正式发布后下载其 Release 附件即可。
- **增益范围变化**：滑块由旧 `-60…+6 dB` 改为 `-24…+24 dB`（0 dB 居中）；**默认 0 dB 输出逐位一致**；旧项目/设置若存有旧范围增益，读取时按新范围 clamp 到 `-24…+24`（超出 -24 的旧负增益会被夹到 -24 dB，需要更低音量请用轨道 M/S 或后续版本），需在 QA/升级说明中如实记录。
- 旧项目（无封面字段）不显示封面、无需迁移；`project_cover` 为新增可选 RPC（旧客户端不用即无影响）；旧 API 调用（不带 v0.2.4/v0.2.5 新字段）行为不变；`export_mix` 返回结构不变。
- 本轮**未改**数据格式/打包配置/安装脚本；版本号本地标为 `0.2.5`（未发布候选）；v0.2.5 **未发布**，当前已发布仍 v0.2.3。

## 安装与首次配置

（与 v0.2.3 相同，详见 [docs/INSTALL.md](INSTALL.md) 与 [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md)：安装包不含运行环境与模型；v0.2.3 起「安装/修复运行环境」会自动下载缺失模型约 1.5 GB，失败不中止安装、可「设置 → 缺失依赖」一键重试；`userData` 位置与清理不变。）

## 已知限制与未验证项

- **v0.2.5 未发布**：无 v0.2.5 GitHub Release/CI 产物/下载链接；仅本地候选构建与本地验证（macOS arm64）；**当前已发布仍为 v0.2.3**。**Windows/Linux/Intel Mac 实机、空机器完整联网首装**未验证；安装包**未签名/未公证**；无自动更新。
- **音量滑块 / 削波**：-24…+24 dB 为对称范围；**大幅提升（尤其接近 +24 dB）可能削波**，后端保留硬限幅 ±1 与告警；默认 0 dB 导出逐位一致；+24 dB ≈15.85×、-24 dB≈0.063×；旧范围 `-60…+6` 项目按新范围 clamp（详见兼容性）；建议逐步调整并以导出复核。
- **左列宽度**：v0.2.5 左列 192px（1280）/197px（1440）下，音色名/子标题以省略号+`title` 展示；按钮/徽标在极小宽度下以不重叠/不溢出为先；`≤1120px` 使用 `clamp(184px,22%,204px)`、`≤900` 单列；`<1280` 非本轮主要验收宽度。
- **专辑封面边界**（v0.2.4 起）：仅内嵌封面（MP3 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后内嵌；可选 ffmpeg 回退）；**不联网抓取**；无内嵌封面（Ogg/WAV 等）不展示；>约 8 MB 或损坏/伪造/不支持格式 → 忽略（不阻塞导入）；历史项目不自动补封面；项目列表卡片本轮不强制显示封面。
- 去电音/多人声/训练等边界与 v0.2.3 相同；完整风险/证据见 [docs/QA_REPORT.md](QA_REPORT.md)、[docs/REVIEW.md](REVIEW.md) 的 v0.2.3 发布记录与 v0.2.5 章节（本地候选）。
- **截图**：**35 张（01–35）**：新增 `35-mixer-volume-center.png`（389,968 B/09:21，1440：Master 0 dB 居中、伴奏 +24、人声 -24、test01 +12、中心刻度/±24 端点/削波提示）；重拍 34/28/14/06/10/22/23/24/25/27/30/01–09/11/13/16/17/21/26/33/02/12；沿用 15/18/19/20/29/31/32（详见 QA §0.3f.4）。
- **验证与测试证据（v0.2.5 本地候选）**：QA v0.2.5 终稿（`docs/QA_REPORT.md` §0.3f，09:23，290,872 B）：`ui_electron_report.json` **1189/1189 / 0 failed / 0 errors / 35 图 / shot_quality 31/35**；`v025` **PASS**（80.25s，8 次真实导出 + Python RMS/削波分析）；`flow`/`layout`/`interact`/`v023`/`v024`/`desktop`/`packaged` 全 PASS；`test_packaging` **13/13**（20.528s）；`test_v025_gain_indep_qa` 6/6、`test_mixer` 23/23、`test_v023_eq` 7/7、`test_covers_v024` 11/11、`v02_*`、`test_scripts` 9/9、`test_state` 5/5、`test_downloads_v023` 14/14、`v02_visual` 7/7、`test_v021_assets` 5/5；真实导出：+24 dB → `exports/mix_20261230_091054.wav`（日志 `增益 +24.0 dB`；峰值 14.139 / 14,148,959 采样削波告警，硬限幅 ±1、导出成功）、全 0 dB → `exports/mix_20261230_091057.wav`（`增益 +0.0 dB`/`主增益 +0.0 dB`；默认混音峰值 1.284 → 661 采样自然告警，既有行为）；frontend mock **70** + 真实 Electron **40** PASS；**devmgr 独立复核**：dmg 131,854,069 B/`080dfe03…`、zip 117,832,576 B/`eacfbb3f…`、dmg 挂载+zip 解压 app 内 dist=`By9gFPof`/`BKblF6Mf`/`bd00969d…`、app 内 `covers`/`bridge`/`rpc_server`/`separation`/`config`/`main`/`preload`/`setup_macos` 同 repo、plist/`--app-version` **0.2.5**、icon `876f3488…`、bundle markers（`vol-zero-tick`=4/`vol-end`=8/`mixer-clip-hint`=1/`fill-lo`=2/`fill-hi`=2/`v0.2.5`=1/`pc-del`=0/旧 `min=-60`=0）、`--print-runtime --no-python`、包内 firstrun 13/13、`test_packaging` 独立 **13/13**（23.331s）；`docs/REVIEW.md` 第十部分已签（2026-12-30 09:40，v0.2.5 本地候选、未发布 → 通过）；旧 0.2.4 本地包 `/tmp/mc-obsolete-release-v024/` 作废、`release/` 仅 0.2.5、当前已发布仍 v0.2.3。

## 文档与资源

- [README](https://github.com/Naiteiy/music-cover#readme) · [新手教程](https://github.com/Naiteiy/music-cover/blob/main/docs/QUICKSTART.md) · [安装/排错](https://github.com/Naiteiy/music-cover/blob/main/docs/INSTALL.md)
- [“假”感成因与优化（DE_FAKE）](DE_FAKE.md) · [Issue #1 修复记录（ISSUE1_FIX）](ISSUE1_FIX.md) · [混音 DSP 配方与验证（MIXER_DSP）](MIXER_DSP.md) · [Electron 架构](ELECTRON.md) · [产品规格](PRODUCT.md) · [验收清单](ACCEPTANCE.md)
- [QA 报告](QA_REPORT.md) · [评审记录](REVIEW.md) · [Release v0.2.3](https://github.com/Naiteiy/music-cover/releases/tag/v0.2.3)（**当前已发布版本**） · [v0.2.3 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.3.md) · [v0.2.4 本地候选（已作废/历史）](RELEASE_NOTES_v0.2.4.md) · [v0.2.2 发布说明](https://github.com/Naiteiy/music-cover/blob/main/docs/RELEASE_NOTES_v0.2.2.md)（历史）

## 许可与致谢

MIT License（[LICENSE](https://github.com/Naiteiy/music-cover/blob/main/LICENSE)）；第三方组件与内嵌代码声明见 [THIRD_PARTY_NOTICES.md](https://github.com/Naiteiy/music-cover/blob/main/THIRD_PARTY_NOTICES.md)。仅用于处理你合法拥有或已获授权的音频与声音。
