# MusicCover Studio · 前端实现说明（UI Notes · v0.2.3b）

> 归属：frontend（task-9 / task-17 / task-33 / task-43）｜对应契约：`docs/CONTRACT_V2.md`（含 §6 Logic Pro 视觉规范、§6.5 模型导入、§9.3 v0.2.3b 10 段 EQ）、`docs/PRODUCT.md`、`docs/ACCEPTANCE.md`
> 源码：`web/`｜生产构建：`web/dist/`（随仓库提交，**已冻结**）｜Mock 构建：`web/dist-mock/`（gitignore）
> **当前版本：v0.2.6 本地候选（界面英文选项 i18n；开发中；用户已授权「改完测完后发布 0.2.6」；开发期间不 push/tag/Release/gh）**：
> - **dist 由 lead 统一构建/冻结**（frontend 不再运行 `bun run build`）；**最终冻结（2026-12-30 16:01:35）**：`web/dist/assets/index-DdwVSkUr.js`（671,069 B，sha256 `0b3c43247dc331b86a406db52d59c73856593405b01aa75168b6a9dd47fc0352`）+ `style-CUjGkHIW.css`（151,419 B，sha256 `0839c34200f041cb0f501efa6a9194f0c21852e42e90be45335257f6657faebd`）+ `index.html`（927 B，sha256 `ef538eb4a742f086d2aca1da99e79d9b2e8a463d11161e127342520f45666258`）；含 A–D EN 残留修复（TaskList `tm(stage/message)`；`normalizeState` 英文化后端 stem/checkpoint 标签；VoiceWorkbench tool `checkpoint_label` `tm`；引号统一；diarization 顿号规则）。15:57 构建 `index-BBvpIWkx.js` 为中间版（已被冻结版取代）。
> - **版本：0.2.6**（根/`web/package.json`、`store.ts`、`backend/config.py` `app_version()`、mock 均已 0.2.6；本地包待 infra 按 lead 冻结 dist 重打）。
> - 冻结内容：**v0.2.6（界面语言选项：设置页简体中文 / English，整页英文化，默认简体中文）** + v0.2.5（左列 192/197、音量滑块 ±24 dB 0 dB 居中、削波提示）+ v0.2.4（封面/项目页按钮/4 行左列）+ v0.2.3（issue #1 一键下载/安装含模型、10 段 EQ、进度合并、Master 顶置、de_muffle 0.33、底栏精简）+ backend 0.2.6（`settings.language` 持久化等）。
> - 旧版：v0.2.5（`index-By9gFPof.js` `49bc2798…` / `style-BKblF6Mf.css` `cbd399a8…` / `index.html` `bd00969d…`，09:05；本地包 dmg 131,854,069 B `080dfe03…`、zip 117,832,576 B `eacfbb3f…`）→ 已被 v0.2.6 取代（本地候选/发布状态以 lead 为准）；v0.2.4 及更早见下方历史。**发布纪律：v0.2.6 发布由 lead/infra 在测试通过后执行；开发期间不 push/tag/Release/gh**。
>
> 历史：v0.2.5 冻结于 2026-12-30 09:05（`index-By9gFPof.js` / `style-BKblF6Mf.css` / `index.html` `bd00969d…`）→ 已被 v0.2.6 取代；v0.2.4 冻结于 2026-12-29 23:27（`index-DVOIXPZp.js` / `style-_R7jem13.css` / `index.html` `0a6775ed…`）→ 已被 v0.2.5 取代；v0.2.3 / issue #1 修复冻结于 2026-12-29 09:43（`index-yOEpaKbd.js` / `style-BqPuBp_R.css` / `index.html` `bff85790…`）→ 已被 v0.2.4 取代；v0.2.3b（10 段 EQ）冻结于 2026-12-29 09:17（`index-CwewHTdc.js` / `style-CMcwKONn.css` / `index.html` `970b03a9…`）→ 已被 issue #1 版取代；v0.2.3 初版（3 段内嵌 EQ）冻结于 2026-12-28 23:39（`index-C9rf-quE.js` / `style-BJVYUMVb.css` / `index.html` `ab789826…`）→ 已被 v0.2.3b 取代；v0.2.2 最终 `index-Bx6pT2zf.js` / `style-Csk8zdlT.css`（22:48，已发布 GitHub v0.2.2）；v0.2.1 冻结于 2026-12-27 22:51（`index-C8uay1ls.js` / `style-D20E0S05.css`）；v0.2.0 冻结于 2026-12-27 21:22。GitHub 远端保持 v0.2.2（`dbc3c0d` / tag/Release v0.2.2）不动。

---

## v0.2.6 增量（界面英文选项 i18n：设置页可选 English，整页英文化，默认简体中文；本地候选，lead 统一冻结 dist）

> 依据：`docs/I18N.md`（约定/API/术语表/分工）与用户要求「设置里可选 English；整页英文；默认简体中文；改完测完后发布 0.2.6」。**开发期间不 push/tag/Release/gh；`bun run build` 由 lead 统一执行冻结 dist；frontend 只改自己区域文件与词典**。
> 本节由 frontend 汇总（**混音区域为 frontend/T74 实测**；其余区域由 projects/voice/tools/lead 完成，状态见各节/最终冻结记录；QA EN E2E/截图/最终 dist 与包 hash 待回填）。

### 1) i18n 架构（lead 落盘；详见 `docs/I18N.md`）

- 核心 `web/src/lib/i18n.ts`：**源串即 key**，`t('中文源串', {n}/{name}…)`；`tm(后端消息)`；**UI 词典与后端词典已拆两个 map**（`t()` 只用 common/projects/voice/mixer/tools；`tm()` 才用 backend.ts 精确表+正则）；缺 EN 回退中文源串（不破 UI）。
- 语言状态：`uiLang`（`zh` 默认 / `en`）；`settings.language` 持久化到 `workspace/settings.json`；`localStorage['mc.uiLang']` 缓存保证首屏；切换 = 保存设置 → 写缓存 → `html[lang]=en`/`zh-CN` → 刷新 renderer（模块级 `t()` 重建）；`LanguageSwitch.vue` 已接入设置页（`data-testid="settings-language"`；`save_settings` 传单对象 patch）。
- 词典：`web/src/lib/locales/en/{common,projects,voice,mixer,tools,backend}.ts`；**UI 词典跨文件同 key 同值冲突 = 0**（frontend 脚本核对 common/projects/voice/mixer/tools 合并，1603+ 条；canonical：`项目`→`Projects`、`在文件夹中显示`→`Show in folder`、`已在文件夹中显示`→`Revealed in folder`、`运行环境尚未就绪`→`Runtime not ready`、`转换`→`Convert`、`音频`→`Audio` 等）。
- 自检工具：`python3 scripts/check_i18n.py <files>`（未包裹 CJK 行）；QA `tests/test_v026_i18n_static.py`（key 完整/占位符/跨文件冲突/EN CJK/glossary/后端覆盖率）；`cd web && npx vue-tsc --noEmit`（当前全仓 0 error）。

### 2) 混音区域（frontend / T74 完成）

- 范围：`web/src/components/MixWorkbench.vue`、`web/src/pages/ToolMixerPage.vue`、`web/src/lib/mixer-engine.ts`、`web/src/lib/mix-inputs.ts` + 词典 `web/src/lib/locales/en/mixer.ts`（**253 条**；含 `相对项目：`/`相对工作区：`、`项目 exports`、`工作区 exports`、`FX · 特效`→`FX · Tone`、`清晰去闷`→`Clear (de-muffle)`、`重置 EQ`→`Reset EQ`、`已重新加载「{label}」`、`「{label}」加载失败：{err}` 等；common 已有词（混音/导出/重置/特效/响度/主音量/透亮度/干湿度/声像/静音/独奏/暂停/播放/完成/重试…）复用不重复定义）。
- 覆盖：模板文本、`title`/`aria-label`、EQ/FX 面板、预设/重置、导出格式/统计/空态/结果/tips、底栏 transport/摘要/面板切换、削波条、重叠提示、加载/错误/重试、删除/清空确认与 toast、拖入/添加/上传进度、文件模式说明、`mix-inputs` 转换/源/说话人/合唱 subtitle、`mixer-engine` 播放/跳转/加载失败/重试 toast 与逐轨 `error`（`t()` + 动态 `{label}`/`{err}`；后端错误/`humanizeError` 经 `tm()`）；全部动态值用 `{n}`/`{name}` 占位符，无 `'中文' + n` 拼接。
- 保留：全部 `data-testid`/布局/行高 122/左列 192/197/滑块 ±24 0 居中/波形 786/941/按钮尺寸与间距（中文默认不变）；`t` 命名冲突处理：轨道模板 `v-for` 变量改名 `t`→`tr`，保留 `t()` 调用；`eqSummary` 参数改名 `tr`（`vue-tsc` 0 error）。
- **英文小型自适应（`html[lang='en']` scoped CSS，中文默认零变化）**：`.tr-vol-row .ch-mini-label` 改 `width:auto; min-width:24/32px`（EN 9.5px，`Volume` 37px / `Master volume` 73px）；`.vol-slider { flex:1 1 44px; min-width:44px }`（EN slider 93@1280 / 98@1440）；`.master-summary` EN 10px；Master 摘要整句 key（zh 原文 `导出格式 WAV·参与导出 2 / 4 条` / `保存至 项目 exports`；en 紧凑 `Export WAV · 2 / 4 tracks` / `Saved to Project exports`，184/189px 完整不截断）。其余：EN `FX` 变短（59px）、`Reset` 变宽（48px），操作行仍 4px 内缩、FX↔EQ 7px、Reset 靠右。
- **EN 实测（`/tmp/mc-en-mixer.mjs`：45 断言全 PASS；截图 `/tmp/mc-shots/en-mixer-01..08`）**：
  - **1280**：左列 **192**、行高全 **122**、波形 **786×52**；按钮 **FX 59×26 / EQ 34×26 / Reset 48×26**；距列边 **4/4**；间距 **FX↔EQ 7px、EQ↔Reset 36px**；`ops/left/head/meta` 全部无溢出；音量行 `Volume`(37px)/`Master volume`(73px)、slider 93px；Master 摘要两行 184/184 完整；Master 提示不溢出；底栏 3 项 `Audible 2/4` / `Master volume 0.0 dB` / `Format WAV`（h28、709/709）；`mixer-hint` 不溢出；整页无横滚。
  - **1440**：左列 **197**、波形 **941×52**、行高 122；按钮 59/34/48；距边 4/4；间距 **7/41**；摘要 189/189；底栏不溢出；无横滚。
  - 交互：+24 削波条 EN 完整换行（h=58、1018/1018；`Volume / master volume boosted a lot (> +12 dB) — clipping risk: … hard-limits to ±1 … 15.85× / 0.063×`）；FX 面板 `Pan / Brightness / Dry/wet`、`Left -1/Center 0/Right +1`、`-12 darker/0 original/+12 brighter`、`0% dry/50% balanced/100% wet`、行高 **228**（122+106）；**EN EQ 浮层 880×406**（zh 389；EN 长文案自然高 +17px，仍在 1280×800 内 200,197→1080,603；标题 `Equalizer · 伴奏`、`All 0 dB`、按钮 `Clear (de-muffle)` 141 / `Reset EQ` 77 / `Done` 71 均在框内、频段 aria `32 Hz band (dB)`、行高 122 不变）→ **EN 断言勿写死 389**；导出面板 `WAV Lossless` / `MP3 Small`、`Included 2 / 4 tracks` / `Master volume 0.0 dB` / `Export length …` / `Save location Project exports folder`、空态 `No exported files yet`、按钮 `Export mix (WAV)`、无溢出；删除确认 `Delete track “伴奏”? … Cancel / Delete track`；EN 残留扫描：我的区域 CJK 命中 62 条全为允许（曲名/音轨名/转换轨名/项目名，含 title/aria），**未译 0**。
  - **中文回归**：左列 192、行高 122、波形 786、按钮 **特效 67 / EQ 34 / 重置 40**、insets 4/4、间距 7/36、Master 摘要原文与底栏原文不变、无横滚。
- **ToolMixerPage EN（`/tmp/mc-en-toolmixer.mjs`：18 断言全 PASS；截图 `/tmp/mc-shots/en-toolmixer-01..05`）**：`TOOL · STANDALONE` / `Mixer` / `Back to Home` / `Add multiple audio files…`；按钮 `Clear tracks` / `Add audio files`；紧凑 DropZone `Drop more audio files here, or click to add` / `Add`；空态完整 DropZone `Drop audio files here, or click to choose (multiple allowed)`、`Choose audio files (multiple)`、`Supports .wav …`、3 提示 `Live multi-track preview` / `Export to workspace exports` / `Session auto-save`；列表头 `2 track(s)`、`伴奏.wav · 人声.wav`、title `伴奏.wav, 人声.wav`；加载失败行 `Failed to load` / `Retry`；重试 toast EN（`2 track(s) failed to load “伴奏.wav”: Invalid path: only files inside the workspace can be used. Pick or upload the file again.` — `tm()` 译后端错误）；清空确认 `Clear all mixer tracks? … This removes the 2 current track(s) and stops playback. Original audio files in the workspace are not deleted…`；清空 toast `Track list cleared` / `Workspace files are kept`；footer EN 含 `uploads/`/`exports/`；1280 无横滚；我的区域未译 CJK 0（仅文件名允许）；中文回归（`混音台`/`返回首页`/`添加音频文件`/完整 DropZone/3 提示）通过。
- 自检：`check_i18n.py <4 文件>` **0**；4 文件 `t()/tm()` 提取 **253 unique keys 全命中**、0 缺失/0 占位符不一致/0 EN CJK；`vue-tsc` 我的 4 文件 0 error。
- 已知残留/限制（本区域）：① EN 下曲名/音轨名/转换轨名/项目名/文件名为用户数据保留中文（含 `title`/`aria-label` 中曲名，如 `Track 伴奏`、`Mute 伴奏` — 允许）；② `job.log` 原始后端日志行保留中文（`tm()` 覆盖 stage/error/状态/失败原因；QA 扫描 EN 页面时请排除日志区）；③ 未知后端/第三方错误经 `tm()` 回退原文（可能中文）；④ EN EQ 浮层高 406（zh 389）为自然高度；⑤ 中文默认布局/文案与 v0.2.5 完全一致（上测）。
- 待补（本节后续更新）：projects/voice/tools/settings 各区域 EN 实测与词典条数；QA EN E2E + 截图（36+，编号与 PM 定）；最终冻结 dist hash / 本地包 dmg+zip hash / 冒烟；`RELEASE_NOTES_v0.2.6.md`、`ELECTRON.md`、`INSTALL.md`；`tests/test_v026_i18n_static.py` 全绿；发布记录（lead/infra 在测试通过后执行，开发期间不 push/tag/Release）。

---

## v0.2.5 增量（混音台左列再收窄 + 响度/主音量滑块对称 −24…+24 dB、0 dB 居中；本地候选）

> 对应 `docs/CONTRACT_V2.md` §12（**v0.2.5 本地候选，未发布；禁止 push/tag/Release/gh；当前已发布仍 v0.2.3；v0.2.4 本地候选已作废/历史**）。用户反馈：① 混音页面左侧再窄一点；② 分贝滑块现在增大不了多少声音，要一半一半默认在中间（0 dB）。
> 前端改动文件：`web/src/components/MixWorkbench.vue`、`web/src/lib/mixer-engine.ts`、`web/src/lib/store.ts`/`SidebarNav`/`SettingsPage`/`App.vue`（版本 0.2.5）、`web/src/lib/mock-bridge.ts`、`docs/UI_NOTES.md`；后端：`backend/mixer.py`（`GAIN_LIMIT_DB=(-80,24)` 既有，接受 +24；硬限幅 ±1 + 峰值/削波告警；`config.py` 0.2.5）；QA/PM/infra 配套。
> **最终 dist：`index-By9gFPof.js` / `style-BKblF6Mf.css` / `index.html` `bd00969d…`（09:05，可复现）**；**版本 0.2.5**；mock 构建 `web/dist-mock` 保留（`?cover=1`/`?cover=fail`/`?longname=1`/`?rvcpre=missing`）。

### 1) 混音台左列再收窄（`MixWorkbench.vue`）

- `.tr-main` 第一列：`clamp(232px, 21%, 268px)` → **`clamp(192px, 17%, 212px)`**（1280=**192** / 1440=**197**；`≤1120px` 媒体查询 `clamp(184px, 22%, 204px)` + gap 8；`≤900px` 仍单列堆叠）；列 gap 保持 10；右列波形随之变长：**786×52@1280 / 941×52@1440**（原 746/895；`tr-main` 内容 998/1158 − 左列 192/197 − gap 10 = 796/951 `.tr-right`，`.ch-wave` 内区 786/941）；行宽 1020/1180、**行高 122**（Master 与全部轨道同 122，差 0）、4 行结构 head 24 / meta 16 / 音量行 26 / 操作行 26 不变。
- `.tr-left` 新增 **`padding: 0 4px`**（满足 §12.1「按钮距列边 ≥4px」）：左列内宽 184（1280）/189（1440）；操作行按钮居 4px 内缩；`特效` 67×26、`EQ` 34×26、`重置` 40×26（尺寸不变）；间距：特效↔EQ **7px**；EQ↔重置 **36px@1280 / 41px@1440**（`重置` 仍 `margin-left:auto` 靠右，距左列右缘 **4px**；v0.2.4 为 0px）；按钮 rect 互不重叠、同一行、均在左列内；`tr-ops-row`/`tr-left`/`tr-head`/`tr-meta`/轨道行 `scrollWidth<=clientWidth`（无溢出/不换行/不裁切）；名称/子标题省略+`title`；按钮距列边实测 4/4；≤1120（1100 视口）：左列 **187**，操作行仍不溢出、按钮距边 4；≤900（880 视口）：单列（`grid-template-columns` 1 列，波形在左列下方）；5 轨（真实 6 行）纵向滚动、1280/1440 无横滚。
- FX 展开仍 **+106**（122→228）；EQ 浮层仍 **880×389**、不改行高；`master-summary` 摘要两行不变。

### 2) 响度/主音量滑块：对称 −24…+24 dB、0 dB 居中（`mixer-engine.ts` + `MixWorkbench.vue`）

- **范围**：每轨 `mixer-volume` 与 Master `master-volume` 统一 `min=-24`、`max=24`、`step=0.5`、默认 `0`（滑块正中，一半负/一半正）；`data-min="-24"`/`data-max="24"`/`data-step="0.5"`/`data-value` 同步；`mixer-engine` **`GAIN_MIN=-24`/`GAIN_MAX=24`**（`setGainDb`/`setMasterGainDb` clamp；`resetTrack` 置 0；`exportTracks`/payload `gain_db`、`master_gain_db` 同步）；`gainFill` 映射改 `(db+24)/48`（`gainFillLo`/`gainFillHi`）；电平 `meterOn`/`masterMeterOn` 分母 66→48（`(eff+24)/48`）；`formatDb`：`0.0 dB` / `+24.0 dB` / `-24.0 dB` / `+12.0 dB` / `-12.0 dB`（`-∞` 阈值仍 ≤-59.9，范围外不影响）。
- **对称中点填充**（`.vol-range` + inline `--fill-lo`/`--fill-hi`）：CSS 轨道灰色底 + accent 段（从 0 dB 中心 50% 到 thumb）：`0` → **50%/50%**（无高亮）；`+24` → **50%→100%**（正向右满半区）；`-24` → **0%→50%**（负向左满半区）；`+12` → 50%→75%；`-12` → 25%→50%；thumb 浅色+蓝色光环（居中突出）；轨道 4px 高。
- **中心 0 刻度 + 端点**：每滑块 `.vol-slider` 内 `<span class="vol-zero-tick" data-testid="vol-zero-tick" aria-hidden="true" />`（`left:50%; top:50%`，1×11px，z-index 1 在 input(z2) 之下 → thumb 居中时被覆盖、移动后可见；实测 tick.x=333 = input 中心 333（1280）/334 vs 333（真实 5 轨））；两端 `-24`/`+24` 标签（`.vol-end-lo`/`.vol-end-hi`，7.5px 顶部）；轨道 50% 处即 0 dB；真实指针点击轨道中心 → `value=0` / `0.0 dB`，点 75% → ≈+13.5、点 25% → ≈-13.5（原生 range 几何）。
- **文案/aria**：`mixer-volume` aria=`伴奏 响度（-24…+24 dB，0 dB 居中）`（各轨 `${label} 响度…`）；`master-volume` aria=`主音量（-24…+24 dB，0 dB 居中）`；两者 `title="-24…+24 dB（0 dB 居中）；大幅提升可能削波（导出时硬限幅 ±1 保护）"`；**旧 `-60…+6` 界面文案/属性已清零**（bundle `min="-60"` / `-60…+6` 0 次；`-60` 仅可能残留于历史文档说明）。
- **削波提示**：
  - 条件提示（新增）`[data-testid="mixer-clip-hint"]`（`.callout.warn`，位于 `.channels` 上方）：当 **Master > +12 dB 或任一发声轨 > +12 dB** 时显示；文案：`响度 / 主音量已大幅提升（> +12 dB），可能削波：导出时后端会硬限幅 ±1 并在日志告警；建议先试听，必要时降低推子或主音量。范围 -24…+24 dB（0 dB 居中；+24 dB ≈ 15.85×，-24 dB ≈ 0.063×）。`；+12 不触发、+12.5/+24 触发；0 不显示；出现/消失不改变行高（仍 122）。
  - 静态说明：Master 右侧 hint（`响度/主音量范围 -24…+24 dB（0 dB 居中，默认 0 dB）；…大幅提升可能削波`）、`mixer-hint`、导出页说明（`-24…+24 dB，0 dB 居中；+24 ≈ 15.85×，-24 ≈ 0.063×；大幅提升可能削波，导出硬限幅 ±1`）、导出 tips「防削波」；设置页/导出结果 toast 不含该提示。
  - 后端：`GAIN_LIMIT_DB=(-80, 24)`（既有）接受 +24；导出时硬限幅 ±1，峰值 >0 dBFS 时日志 `警告：混音峰值 X（+Y dBFS）超过 0 dBFS，N 个采样将被削波；建议降低音量或主增益。`（真实 Electron +24：峰值 14.139 / +23.01 dBFS / 14,148,959 采样将削波，导出仍成功）；默认 0 dB 的原有混音若本身峰值 >1 也会自然告警（如真实默认混音峰值 1.284 → +2.17 dBFS / 661 采样；与旧版行为一致，非本次回归）。
- **重置/越界**：整轨「重置」→ 响度 0 dB（填充 50/50、提示消失）；Master 无独立重置按钮（与 v0.2.4 一致；回 0 用滑块/点中心；重载/切项目归 0）；越界：UI range 天然夹到 ±24；后端 `GAIN_LIMIT_DB=(-80,24)` clamp（+30→+24）；mock `gainLimit(-80,24)` 同步。
- **mock**：`runExport` 增益 clamp (-80,24)；`applied_tracks/applied_files` 回显 `gain_db`；日志对齐后端：`音轨「伴奏」：增益 +24.0 dB，透亮度 …，干湿度 …`、`项目：… 主增益 +12.0 dB · 硬限幅 ±1`（保留 `透亮度 …，干湿度 …` 子串）；全 0：`增益 +0.0 dB` / `主增益 +0.0 dB`。

### 3) 测试记录

- **Mock E2E `/tmp/mc-e2e-v250.mjs`（最终 dist-mock 同源码，09:05）**：**70 断言全 PASS、零 JS 错误**：
  - A 左列：1280 左列 192（Master 同宽）、行 1020、波形 786；1440 左列 197、行 1180、波形 941；1100 视口左列 187；880 视口单列；行高全 122、Master 等高；4 行 24/16/26/26；按钮 67/34/40×26、距边 4/4、间距 7 / 36（1440 7/41）、不重叠；head/meta/ops/left/row 无溢出；5 行滚动、无横滚。
  - B 滑块：5 个（4 轨+Master）min/max/step/value = -24/24/0.5/0；`data-*`；aria/title；默认填充 50/50、`0.0 dB`；5 个中心刻度（tick.x=333=input 中心，高 11）；端点 -24/+24；+24→50/100/`+24.0 dB`+提示；-24→0/50/`-24.0 dB`；+12→50/75/`+12.0 dB`（无提示）；-12→25/50/`-12.0 dB`；+12.5→提示；0→50/50/无提示；Master ±24 同；真实点击中心→value 0/`0.0 dB`、75%→13.5、25%→-13.5；整轨重置→0/50/50。
  - C 导出：payload `伴奏 gain_db=24`、`晚风男声=-24`、`人声=0`、`master_gain_db=12`，同次导出 EQ 预设 `eq_bands_db` 10 元（4k +3）；日志 `音轨「伴奏」：增益 +24.0 dB，透亮度 +1.5 dB，干湿度 12%，EQ 10段 …`、`音轨「晚风男声」：增益 -24.0 dB…`、`主增益 +12.0 dB · 硬限幅 ±1`；applied 回显；全 0 导出 payload 全 0、日志 `增益 +0.0 dB` / `主增益 +0.0 dB`、无 +24 残留。
  - D 1440 构图（**35 场景**）：Master 0（50/50）、伴奏 +24（50→100）、人声 -24（0→50）、星野 +12（50→75）、晚风男声 0；`mixer-clip-hint` 可见；行高仍全 122；封面 84×84、pd-actions 4 按钮+分隔线、进度 4 节点、底栏 3 项、侧栏 v0.2.5 回归；FX +106；EQ 880×389 不改行高；卡片无 `.pc-del`。
  - 截图：`/tmp/mc-shots/v250-01..09-*.png`（01 默认 1280、02 1440、03 1100、04 +24 削波提示、05 bipolar、06 导出、07 35 状态 1440、08 FX、09 卡片回归）。
- **真实 Electron（最终 dist + 真实后端 0.2.5；「庐州月」5 轨，1280×800）**：**40 断言全 PASS**（`/tmp/mc-electron-v250.js`；截图 `/tmp/mc-fe-electron-shots-v250/fe-v250-01..07-*.png`）：
  - 侧栏/后端 v0.2.5；5 轨+Master=**6 行全 122**；左列 192；波形 **786×52**；6 滑块 -24/24/0.5/默认 0、填充 50/50；6 个中心刻度（334 vs 333）；端点 -24/+24；按钮 67/34/40、距列边 4/4、间距 7/36、不重叠；6 行纵向滚动（1267>754）、无横滚。
  - 真实 +24：`+24.0 dB`、填充 50→100、`mixer-clip-hint` 出现（文案含 `> +12 dB`/`硬限幅 ±1`/`15.85×`），行高仍 122；-24：`-24.0 dB`、0→50；整轨重置→0、提示消失；Master +24 同。
  - **真实导出 +24**：payload `伴奏 gain_db=24`、`master_gain_db=0`、`eq_bands_db` 10 元全 0；真实文件 `exports/mix_20261230_091054.wav`；日志 `音轨「伴奏」：255.53s，增益 +24.0 dB…`、`主增益 +0.0 dB`、`警告：混音峰值 14.139（+23.01 dBFS）超过 0 dBFS，14148959 个采样将被削波；建议降低音量或主增益。`（后端硬限幅 ±1，导出成功不崩）；**全 0 再导出**：payload 全 0、真实文件 `exports/mix_20261230_091057.wav`、日志 `增益 +0.0 dB` / `主增益 +0.0 dB`、无 ±非零增益残留（默认混音自身峰值 1.284 → 自然告警 661 采样，属既有行为）。
  - 回归：EQ 浮层 880×389 / 行高 122；无封面项目仍不渲染占位；卡片无 `.pc-del`；进度 4 节点 + pd-actions 4 按钮+分隔线；项目页无横滚。真实 `+24 ≈ 15.85×` 倍数由后端单测（task-69）/QA 能量测量验证；前端仅保证 payload/显示/提示与 clamp。
- 外部（同步）：infra 已按 09:05 dist 打 **v0.2.5 本地包**并冒烟/真实探针通过（dmg `131,854,069 B`/`080dfe03…`、zip `117,832,576 B`/`eacfbb3f…`；app 内 dist=冻结版、`--app-version`=MusicCover Studio 0.2.5、Info.plist 0.2.5；bundle `vol-zero-tick`=4/`vol-end`=8/`mixer-clip-hint`=1/`fill-lo`=2/`fill-hi`=2/`v0.2.5`=1/旧 `min="-60"`=0；探针：左列 192/197、波形 786/941、行高 122、按钮 67/34/40、滑块 0 居中/中心刻度×6/端点/填充、+24 提示（+12 无 +13 有）、无横滚、无 rpc 残留）；QA 更新 v025 断言/重拍 34/28/14/06/10/22/30 等（**35-mixer-volume-center.png** 如加由 QA/PM 定；我的对照 `v250-07-35-1440-gains.png` 与真实 `fe-v250-02/03`）；PM 更新 README/QS/PRODUCT/ACC（v0.2.5 本地候选、未发布、旧 -60…+6 文案清除、下载/校验仍 v0.2.3）；devmgr 复核；task-69 后端验证 ±24 增益链路；task-68 本地打包/文档（`RELEASE_NOTES_v0.2.5.md` 19054 B/`ELECTRON.md`/`INSTALL.md`，QA §0.3f 终稿/35 图已回填）。
- 历史/作废：v0.2.4（`DVOIXPZp`/`_R7jem13`）已被取代；其 232/243 左列、746/895 波形、-60…+6 dB 范围、重置距右缘 0、EQ↔重置 84/95 等均为旧口径。

### 4) v0.2.5 选择器 / 已知事项

- 左列：`.tr-main`（grid `clamp(192px,17%,212px) minmax(0,1fr)`；≤1120 `clamp(184px,22%,204px)` gap 8；≤900 单列）；`.tr-left`（`padding: 0 4px`）；`.tr-head`/`.tr-meta`/`.tr-vol-row`/`.tr-ops-row`；`mixer-fx-toggle`（67×26）、`mixer-eq-toggle`（34×26）、`channel-reset`（40×26）；行高 122。
- 滑块：`mixer-volume`/`master-volume`（`input[type=range]`，`-24..24` 步 0.5，`data-min/max/step/value`，inline `--fill-lo`/`--fill-hi`）；`.vol-slider`、`.vol-range`、`.vol-zero-tick[data-testid="vol-zero-tick"]`、`.vol-end-lo`（`-24`）、`.vol-end-hi`（`+24`）；显示 `mixer-volume-value`/`master-volume-value`（`0.0 dB`/`+24.0 dB`/`-24.0 dB`）。
- 削波提示：`[data-testid="mixer-clip-hint"]`（`> +12 dB` 条件）；静态文案见 Master hint / mixer-hint / 导出说明 / tips。
- 导出：`tracks[].gain_db`、`master_gain_db`（±24 可为负/正）；mock 日志 `增益 +X.X dB，…`、`主增益 +X.X dB · 硬限幅 ±1`；真实后端日志 `增益 +X.X dB`、`主增益 +X.X dB`、峰值/削波告警；`tracks/files` 同 SHA（后端既有）。
- 已知事项：① `.tr-left` 加 4px 内缩 → 重置距右缘 4px（不是 0）；EQ↔重置间距 = 剩余空间（36@1280 / 41@1440），特效↔EQ 固定 7px；② 5 轨真实项目 = 6 行（Master+5），mock `p_demo_wind` 4 轨+Master=5 行；③ `vol-zero-tick` 数量 = 滑块数（4 轨+Master=5；真实 5 轨=6）；④ 桶/填充只看 `--fill-lo`/`--fill-hi`（0→50/50；+24→50/100；-24→0/50；+12→50/75；-12→25/50）；⑤ 削波提示是前端软提示（>+12 dB），不阻塞导出；真实削波/硬限幅/告警由后端按样本执行；默认 0 dB 混音若本身峰值 >1 仍会由后端自然告警（既有行为）；⑥ Master 无独立重置按钮（同旧版）；⑦ 版本 0.2.5 本地候选未发布，GitHub 仍 v0.2.3；**不 push/tag/Release/gh**；⑧ 真实 Electron 未触发真实带封面 NCM 导入（QA 覆盖）；测试副本未改；`web/dist-mock` 保留。

---

## v0.2.4 增量（专辑封面 + 项目页按钮布局 + 混音台左列 4 行；本地候选）

> 对应 `docs/CONTRACT_V2.md` §11（**v0.2.4 本地候选，未发布；禁止 push/tag/Release/gh；GitHub 已发布仍为 v0.2.3**）。用户反馈：① 项目页/卡片删除按钮与 MP3 等徽标重叠；② 混音台音轨左侧按钮太挤（响度+特效+EQ+重置一行）；③ 希望从歌曲文件内嵌封面自动显示专辑封面（取不到不展示）。
> 前端改动文件：`web/src/pages/ProjectDetailPage.vue`、`web/src/components/ProjectCard.vue`、`web/src/components/MixWorkbench.vue`、`web/src/lib/bridge.ts`、`web/src/lib/types.ts`、`web/src/lib/mock-bridge.ts`、`web/src/lib/store.ts`/`SidebarNav`/`SettingsPage`/`App.vue`（版本 0.2.4）、`docs/UI_NOTES.md`；后端：`backend/covers.py`/`separation.py`/`bridge.py`（pipeline task-58）、`rpc_server.py`/`preload.js`/`main.js` 白名单；QA/PM/infra 配套。
> **最终 dist：`index-DVOIXPZp.js` / `style-_R7jem13.css` / `index.html` `0a6775ed…`（23:27，可复现）**；**版本 0.2.4**；mock 构建 `web/dist-mock` 保留（`?cover=1`/`?cover=fail`/`?longname=1`）。

### 1) 专辑封面（`ProjectDetailPage.vue` + `bridge.ts` + mock）

- **类型/桥接**：`SourceInfo.cover?: string | null`（后端有封面时 `source.cover = "cover.jpg|png|webp"`，无封面时**没有该键**）；`bridge.ts` 注册 `project_cover`（label `读取专辑封面`，timeout 15s，`METHOD_LABELS`/`METHOD_TIMEOUTS`）并导出 `getProjectCover(projectId)`：`callSilent('project_cover', [projectId], { timeoutMs: 15000 })`；仅当返回 `data_url` 为 `data:image/*` 字符串时视为成功，**任何异常/缺失/非法返回 → `null`（静默，不弹错）**。
- **加载与缓存**：`ProjectDetailPage` 仅在 `project.source?.cover` 存在时调用 `getProjectCover`（watch `[project.id, source.cover]`，`immediate`；缓存 `coverData`；请求 token 防竞态）；三阶段（separate/voice/mixer）共用同一头部，切阶段**不重新请求、不闪烁、保持显示**；切项目/卸载清空。
- **显示**：`coverData` 有值时渲染 `<div class="pd-cover pd-cover-art">`（**84×84**、圆角 10、`overflow:hidden`；inset ring 代替 border 保证 img 填满 84×84）+ `<img class="pd-cover-img" :src="coverData" alt="专辑封面" data-testid="project-cover" @error="onCoverError" draggable="false" />`（`object-fit: cover`）+ 保留格式小标 `.pd-cover-fmt`（`sourceFormatLabel(project)`，如 `MP3`/`FLAC`/`NCM`，叠加右下 6px）。
- **无封面/失败**：无 `source.cover` → **不渲染 `.pd-cover`/`project-cover`/任何占位或渐变图标**，`pd-info` 从头部左侧 padding 开始（1280：head.x=236，info.x=253=+16+1）；RPC 返回 null（mock `?cover=fail`、真实无封面/坏图/越界）或 `<img @error>` → `coverData=null` → 元素整体移除（无破图、无占位、无 toast）；旧项目（无 cover）自然不显示。
- **mock**：`?cover=1|true` → `p_demo_wind.source.cover='cover.jpg'` 且 `api.project_cover('p_demo_wind')` 返回 `{data_url:'data:image/png;base64,...', mime:'image/png', size:15762}`（96×96 内嵌 PNG，base64 常量）；`?cover=fail` → `source.cover` 存在但 RPC 返回 `{data_url:null,mime:'',size:0}`（验证失败隐藏）；默认无 cover；无 cover 项目调用返回 `{data_url:null,mime:'',size:0}`；`?longname=1` → `p_demo_wind` 超长项目名（布局压力）。
- **真实链路**：pipeline `project_cover` 已落盘（白名单齐全，永不抛错）；真实 Electron 验证：在测试副本注入 `cover.png`+`source.cover='cover.png'` → 真实 RPC 返回 `data:image/png`（size 15762）→ 头部 84×84 显示（格式小标 `MP3`），三阶段保持；真实无封面项目（lead_clip）→ 不渲染占位/破图、`pd-info` 从左侧（info.x=253 / head.x=236）；测试后已恢复副本（`project.json` 还原、`cover.png` 删除）。真实「导入带封面 NCM/mp3/flac/m4a」端到端由 QA（真实 NCM 样本）验证；提取范围/限制见 `docs/COVER_IMPL.md`。
- **布局**：有封面 1280：cover `253→337`、info `x=351 w=535`、actions `900→1239`、progress `y=182`，互不重叠、头部无溢出；1440：cover 84×84、按钮不重叠、不压标题/进度；无封面时 `pd-info` 宽 633（1280）自适应。项目列表卡片本轮不显示封面（保持原样，仅修重叠）。

### 2) `ProjectCard.vue`：移除浮动删除

- **删除封面右上角浮动 `.pc-del`**（模板 + CSS 一并移除，bundle 中 `pc-del` 0 次；此前压住 `MP3` 徽标）；删除只在底部操作行保留：`打开项目`（btn-primary）+ `删除`（btn-ghost，trash 图标）+ 右侧 `下一步：…`；`.pc-actions` `gap: 7px`、可换行；`@click.stop` 防止误触打开；点击「删除」弹确认框且不跳转。
- 封面区 `.pc-cover`：`.pc-cover-icon`（42×42 左）+ `.pc-cover-fmt`（格式徽标右，`justify-content: space-between; gap: 8px`），无按钮、不重叠（1280：icon `250→292`、fmt `511→553`、cover 宽 329）。
- `compact` 卡（首页最近项目）：`compact` 时 `.pc-actions{display:none}` 且无浮动删除（DOM：`.pc-del`=0、`.pc-cover button`=0、`.pc-actions`=0）；保留图标+格式徽标。
- 项目列表（`#/projects`）`showActions` → 操作行三段；首页最近项目 `compact` 无操作行；1280/1440 无溢出、间距 ≥6（打开↔删除 7px、删除↔下一步 37px）。

### 3) 项目详情 `pd-actions`：分组/分隔/换行

- 保留 4 按钮与既有 title/aria：`在文件夹中显示`（title `在文件夹中显示项目目录`）、`去混音台`（btn-primary，title `进入混音阶段并导出`）、`导出`（title `导出混音`）、删除（`.icon-btn.danger.pd-del-btn`，`aria-label="删除项目"`，`title="删除项目"`）；无 data-testid（沿用原样）。
- 分组：前三按钮 + 分隔线 `.pd-actions-sep`（1×18px 竖线，`margin: 0 2px`，`aria-hidden`）+ 删除按钮（`margin-left: 2px`）；`.pd-actions { gap: 8px; flex-wrap: wrap; justify-content: flex-end; flex: 0 1 auto; max-width: 100%; }`；`.pd-head { flex-wrap: wrap; gap: 14px; }`；`.pd-info { flex: 1 1 260px; min-width: 200px; max-width: 100%; }`；`.pd-name` ellipsis（长名不撑破）。
- 实测：常规名 1280 四按钮同行：`在文件夹中显示 900→1022`、`去混音台 1030→1116`、`导出 1124→1186`、分隔线 `x=1196`、删除 `1209→1239`；gap：8 / 8 / 23（含分隔线与额外间距）；`?longname=1`（长项目名）1280/1440：按钮同行不重叠、不压标题/info/进度、头部无溢出；窄宽时 `.pd-actions` 可换行（`flex-wrap`，与标题/信息保持 flex 布局不重叠）。
- 头部溢出隐藏保留（`overflow:hidden`），实测 `head.scrollWidth=1018=clientWidth`（1280）/1440 同。

### 4) `MixWorkbench.vue` 左列 4 行（去紧凑）

- 左列宽保持 `clamp(232px, 21%, 268px)`（**1280=232 / 1440=243**）；`tr-main` grid 未改 → 波形宽 **746（1280）/ 895（1440）**、高 52 不变；轨道行宽 1020 / 1180。
- **行高 122px**（实测 Master 与全部轨道均 122，差 0；由 padding 8×2+border 2+head 24+meta 16+音量行 26+操作行 26+行距 4×3 组成）：
  1. `head`（24）：色点 + 音色名 + M/S/试听/删除（不变）；
  2. `meta`（16）：副标题 + kind/状态徽标（不变）；
  3. **音量行**（`.tr-vol-row`，26）：`响度` + range（占满剩余宽，`flex:1 1 80px`）+ dB 值（`mixer-volume`/`mixer-volume-value`，**行内无按钮**）；
  4. **操作行**（`.tr-ops-row`，26）：`特效`（`mixer-fx-toggle`，icon+文字+caret）、`EQ`（`mixer-eq-toggle`，文案 `EQ`）、`重置`（`channel-reset`，`margin-left:auto` 靠右至左列右缘，距右缘 0px）；按钮高 **26px**、字号 **11px**、padding 0 8px、圆角 6px；`特效`↔`EQ` gap **7px**；`EQ`↔`重置` 为剩余空间（**84px@1280 / 95px@1440**）；三者同 y、互不重叠、均在左列内、操作行 `scrollWidth<=clientWidth`、无换行/裁切；默认/激活态（`.open`/`.has-fx`/`.has-eq` 圆点）保留。
- **Master 行对齐同高**：第 1–3 行同结构（主音量行仅 主音量+range+dB；删除 `.master-vol-spacer`）；第 4 行左列 `.tr-ops-row.master-ops-row`（26px）→ `.master-summary` 两行：`导出格式 WAV·参与导出 N / M 条`（`·` 文本 + `.ms-dot` 样式）/`保存至 项目 exports`（tool：`工作区 exports`）；右侧 `.master-right` 仅一行提示：`响度在每轨左侧调整；声像/透亮度/干湿度在「特效」、10 段 EQ 在行内「EQ」按钮展开；试听与导出使用同一配方（0 dB / 0% 与旧输出一致）。`（不重复导出摘要）；Master 无任何按钮。
- **FX 展开**：`+106px`（122 → 228；`fx-panel` 高 99，仍仅 声像/透亮度/干湿度 3 项、无 EQ 控件）；**EQ 浮层** 仍 **880×389**、不改行高（保持 122）；5 轨（真实「庐州月」= Master+5 = 6 行）纵向滚动、1280/1440 无横滚；`w>h*3` 仍成立（1020>366）。
- 交互回归：`mixer-volume`/`master-volume`/`mixer-fx-toggle`/`mixer-eq-toggle`/`channel-reset`/`master-row`/`channel` 等 testid 全保留；新布局下 10 段 EQ 预设→导出 payload `eq_bands_db`（10 元）+ 日志 `EQ 10段` 仍通过；`channel-reset` 清响度/EQ/特效并关 EQ 面板；底栏 3 项 `发声 2/4 · 主音量 0.0 dB · 格式 WAV` 不变；进度合并 4 节点不变。
- 说明文案：`mixer-hint` 已同步（声像/透亮度/干湿度在「特效」、EQ 用行内「EQ」按钮、重置清 10 段 EQ）。

### 5) 版本 / mock / 测试记录

- 版本 **0.2.4**：根/`web/package.json`（已由 lead/infra 升级）、`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App.vue` splash/无桥接、`mock-bridge` `state.version`/`ping`/`versions.app` 均 0.2.4；`--app-version`/Info.plist 由 infra 新包核对；**本地候选未发布**（GitHub 仍 v0.2.3）。
- mock 新 hooks：`?cover=1|true`（带封面示例）、`?cover=fail`（RPC null → 隐藏）、`?longname=1`（超长项目名）；`api.project_cover(pid)`；`?rvcpre=missing`/`?scenario=deps` 等旧 hook 保留。
- **Mock E2E `/tmp/mc-e2e-v240.mjs`（最终 dist-mock 同源码，23:27）**：**96 断言全 PASS、零 JS 错误**：
  - A 无封面（默认 `?scenario=demo`）：`project-cover`/`.pd-cover`/`.pd-head img` 均 0；`pd-info` 从左侧（x=253=head.x+16）；RPC 返回 `{data_url:null,mime:'',size:0}`；separate/voice/mixer 三阶段均无封面；无横滚。
  - B `?cover=1`：`project-cover` `<img>` alt=专辑封面、data:image/png、源图 96×96；渲染 84×84、圆角 10、object-fit cover；格式小标 `FLAC` 在封面内；无 glow/svg 占位；头部 cover/info/actions/progress 互不重叠、无溢出；三阶段保持同一 data URL；1440 封面 84×84/按钮不重叠；`?cover=fail`：无元素/无占位/无 toast、`pd-info` 回左、RPC null。
  - C ProjectCard：`.pc-del`=0；封面区无按钮；图标左/格式徽标右 gap≥6；操作行 `打开项目`+`删除`+`下一步` gap 7/37px、不重叠、在卡片内、无溢出；点击删除→确认框且不跳转；1440 同；compact 卡无操作行/无浮动删除、保留图标+徽标。
  - D pd-actions：4 按钮/title/aria 保留；gap 8；分隔线 1×18 + 额外间距（导出→删除 23px）；长项目名 1280/1440 按钮同行不重叠、不压标题/info/进度、头部无溢出；常规名同行。
  - E 混音台：5 行（Master+4）均 122；Master 等高；左列 232/1440=243；4 行 24/16/26/26、顺序与行距 4；音量行 0 按钮；操作行 3 按钮 26px、间距 7/84（1440 7/95）、重置贴右缘 0px、不重叠/不溢出；Master 第 4 行摘要两行 + 右侧仅提示/无按钮；波形 746×52（1440 895）；FX 展开 +106（228）、3 项无 EQ；EQ 浮层 880×389、行高不变；预设→导出 payload `eq_bands_db`/日志 `EQ 10段`、`channel-reset` 清空；`#app-main` 纵向滚动、无横滚；底栏 3 项/进度/侧栏 v0.2.4。
  - 截图：`/tmp/mc-shots/v240-01..15-*.png`（01 无封面、02 cover separate、03 cover mixer、04 cover 1440、05 cover fail、06 卡片、07 删除确认、08 卡片 1440、09 首页 compact、10 长名 1280、11 长名 1440、12 常规 actions、13 4 行 1280、14 FX 展开、15 4 行 1440）。
- **真实 Electron（最终 dist + 真实后端 0.2.4 + 真实 `project_cover` RPC；「庐州月」5 轨注入 `cover.png`+`source.cover`、lead_clip 无封面）**：**42 断言全 PASS**（`/tmp/mc-electron-v240.js`；截图 `/tmp/mc-fe-electron-shots-v240/fe-v240-01..07-*.png`）：
  - 侧栏/后端 v0.2.4；真实 RPC 有封面返回 `data:image/png`（size 15762）、无封面返回 `{data_url:null,mime:'',size:0}`；真实头部封面 84×84/alt=专辑封面/源图 96×96/格式小标 `MP3`；三阶段保持；真实无封面项目（lead_clip）无 `project-cover`/`.pd-cover`/img、`pd-info` 从左侧；封面/信息/操作/进度互不重叠、4 按钮 gap≥8、删除前 1×18 分隔线 + 额外间距（导出→删除 23px）、title/aria 保留。
  - 项目列表：`.pc-del`=0、封面区无按钮、操作行 打开项目+删除、间距 ≥6、图标/格式徽标不重叠、无溢出。
  - 混音台（5 轨+Master=6 行）：行高全 122；Master 等高；左列 232；波形 746×52；音量行 26 无按钮 + 操作行 26 三按钮；按钮 26px、间距 7/84、重置靠右 0px、不重叠；Master 第 4 行 `导出格式 WAV·参与导出 2 / 5 条` / `保存至 项目 exports`、右侧仅提示；6 行纵向滚动（1282>754）、无横滚；FX 展开 +106；EQ 浮层 880×389 不改行高；进度合并回归。
  - 真实工作区已恢复（`project.json` 还原、注入的 `cover.png` 删除）；真实带封面 NCM/mp3/flac/m4a 导入端到端由 QA 用真实样本验证（`[导入] 已提取专辑封面` + `source.cover` + 页面显示）。
- 外部（同步）：pipeline `project_cover`/`covers.py`/`separation.py` 已落盘（白名单已含、永不抛错）；QA 用真实 NCM 样本（带封面 `许嵩 - 心安之地.ncm` / 无封面 `庐州月.ncm`）端到端 + 重拍 02/06/10/14/22/27/28/30 + 新增 `33-project-cover`/`34-mixer-left-spacious`（不新增 35）；**infra 已按 23:27 dist 重打 v0.2.4 本地包并完成冒烟**：dmg `131,875,243 B` / `b7855fb3…`、zip `117,821,123 B` / `a0a0c7fd…`；解压核对 app 内 dist = 冻结版、Info.plist/`--app-version` 0.2.4；`release/` 仅 0.2.4 新包（旧 0.2.3/issue #1 包作废）；真实探针（有/无封面、5 轨 Master 122、按钮 67/34/40×26、重置靠右、`master-summary`、`pd-actions-sep`、列表 `pc-del`=0、无横滚）与我的 mock 96 + 真实 Electron 42 断言数值逐项一致；`docs/RELEASE_NOTES_v0.2.4.md`/`ELECTRON.md`/`INSTALL.md` 已按 v0.2.4 更新（仅 `{{V024_QA_EVIDENCE}}` 待 QA）；PM 更新 README/QS/PRODUCT/ACC（v0.2.4 本地候选、未发布）；devmgr 独立复核。
- **历史（已作废，不再作为验收口径）**：v0.2.3/issue #1（`yOEpaKbd`/`BqPuBp_R`，09:43）；v0.2.3b 10 段 EQ（`CwewHTdc`/`CMcwKONn`，09:17）；v0.2.3 初版 3 段 EQ（`C9rf-quE`/`BJVYUMVb`）——其行高 88 / 297 / 按钮挤在一行等均为旧口径。

### 6) v0.2.4 选择器 / 已知事项

- 封面：`[data-testid="project-cover"]`（`<img>`，alt=`专辑封面`，位于 `.pd-cover.pd-cover-art` 84×84 内；格式小标 `.pd-cover-fmt`；无封面/失败时两者均不存在）；`bridge.getProjectCover(pid)` → `project_cover` RPC（15s silent）；mock `?cover=1`/`?cover=fail`；`?longname=1`。
- ProjectCard：无 `.pc-del`；`.pc-actions`（`打开项目`/`删除`/`.pc-next`）；`.pc-cover-icon`/`.pc-cover-fmt`；`compact` 无 `.pc-actions`。
- pd-actions：`.pd-actions`（4 按钮）、`.pd-actions-sep`、`.pd-del-btn`；按钮 title/aria 见上。
- 混音台：`.tr-left`（4 行）、`.tr-head`/`.tr-meta`/`.tr-vol-row`/`.tr-ops-row`；`mixer-fx-toggle`/`mixer-eq-toggle`/`channel-reset` 位于 `.tr-ops-row`；Master：`master-row`/`master-ops-row`/`.master-summary`/`.master-right`；`master-vol-spacer` 已移除；行高 122、左列 232/243、波形 746/895、FX +106、EQ 880×389。
- 已知事项：① 封面仅来自歌曲文件内嵌元数据（MP3 ID3v2 APIC/PIC、FLAC PICTURE、M4A covr、NCM 解密后），不联网抓取；无内嵌封面（Ogg/WAV 等）→ 不显示；项目列表卡片本轮不显示封面（仅修重叠）。② 真实封面页在数据/路径异常时静默隐藏（不弹错）；mock `?cover=fail` 覆盖 RPC null，真实 `img @error` 也隐藏。③ `?longname=1`/`?cover=1` 为 mock 注入；真实封面需真实导入带内嵌封面文件（QA NCM 样本）。④ `pd-actions` 4 按钮无 data-testid（沿用文本/title/aria）；如需可加，但会改 QA 旧断言，故保持。⑤ 版本 0.2.4 本地候选未发布；GitHub 仍 v0.2.3；**不 push/tag/Release/gh**。⑥ 真实 Electron 本次未触发真实 `run_setup`/未导入真实带封面 NCM（由 QA 真实样本端到端覆盖）；测试副本已恢复。

---

## v0.2.3c / issue #1 修复增量（安装含模型 + 提示框一键下载 + 国内镜像/重试；本地候选）

> 对应 `docs/CONTRACT_V2.md` §10（GitHub issue #1：v0.2.1 macOS 装完运行环境仍提示 RVC 预训练缺失 contentvec/rmvpe/fcpe/f0G40k/f0D40k；**本地候选，未发布；禁止 push/tag/Release/gh**）。根因：① Electron `run_setup` 只装 Python/UVR/Applio/FFmpeg 不下载模型；② RVC 预训练走 HuggingFace Xet 国内易失败；③ 提示框无直接重试入口；④ 可选 `swift.onnx` 拖累整批。修复跨 infra（`electron/main.js` `--with-models`/`-WithModels`、setup 脚本模型失败非致命 + `MODELS_STATE`）、rvc（重试/续传、ModelScope 回退、swift optional）、frontend（本文件）。
> 前端改动文件：`web/src/pages/SettingsPage.vue`、`web/src/components/RuntimeSetupCard.vue`、`web/src/components/SystemBanner.vue`、`web/src/lib/store.ts`、`web/src/lib/derived.ts`、`web/src/lib/mock-bridge.ts`、`docs/UI_NOTES.md`。
> **最终 dist：`index-yOEpaKbd.js` / `style-BqPuBp_R.css` / `index.html` `bff85790…`（09:43，可复现）**；版本/侧栏仍 **v0.2.3**（不升版本号）。

### 1) 设置页：提示框内直接一键下载（`SettingsPage.vue`）

- **提示框** `[data-testid="settings-warning"]`（`.callout.warn`）：条件 `issues.length || taskErrorEntries.length || deps.length`；标题 `检测到 {{ warningCount }} 项需要处理`，`warningCount = issues.length + taskErrorEntries.length`，两者为 0 时退回 `deps.length`（如真实仅缺 contentvec config → `检测到 1 项需要处理`；`?rvcpre=missing` → `检测到 1 项需要处理`；`?scenario=deps` → `1 项`）。
- 缺依赖（`deps.length > 0`）时提示框内出现动作区 `[data-testid="settings-warning-actions"]`：
  - 主按钮 **`[data-testid="settings-warning-download"]`**（`.btn.btn-primary.btn-sm.warning-dl-btn`）：默认文案 **`一键下载缺失依赖（约 X MB）`**，`X = Math.round(全部缺失 deps 的 size_mb 合计)`（真实仅缺 contentvec config：`size_mb=1` → `约 1 MB`；`?scenario=deps` 242 MB；`?rvcpre=missing` 782 MB；`?scenario=firstrun` 212 MB）；`disabled = !canDownload`（与下方「缺失依赖」按钮同源：`hasBackend && !needsSetup && deps.length>0 && !downloading`）；`aria-busy="true|false"`；`title` 含当前状态/下载说明。
  - **下载中**：按钮禁用 + `.spinner` + 文案 `正在下载…` + `aria-busy="true"`；下方「缺失依赖」按钮同步禁用 + spinner + `正在下载…`；行内提示切换为 `下载中，进度见下方「缺失依赖」；完成后自动重新检测并刷新本提示。`
  - 点击 → 复用 `onDownloadDeps()` → `depsRunner.submit({})` → bridge `submit('download_deps')`（mock：`window.musicCover.api.submit('download_deps')`）；完成后自动刷新：缺依赖清空 → 提示框与按钮消失、依赖区 `全部就绪`、按钮 `无缺失依赖` disabled；若仍有缺失（部分失败）→ 按钮恢复可用，可重试。
  - 说明文案（默认）：`若提示 RVC 预训练资源（contentvec / rmvpe / fcpe / f0G40k / f0D40k）缺失，点此即可补齐（RVC 预训练约 780 MB；上方按钮按全部缺失项合计约 X MB）。也可重新运行上方「安装 / 修复运行环境」（现在会自动下载缺失模型）。`
  - 提示框底部提示：`部分功能可能不可用；可点上方按钮下载缺失模型（或到下方「缺失依赖」），也可重新运行「安装 / 修复运行环境」后刷新检测。`
  - 布局：`.issue-actions` flex-wrap；按钮 32px 高、`.issue-action-hint` 弹性占满；1280 提示框宽 1020（按钮 225 + 说明 735 同行，均在框内）；1440 宽 1180；无横向溢出；≤900 按钮占满行。
- **「缺失依赖」区保留**（`[data-testid="settings-deps"]`）：按钮仍 `一键下载全部缺失依赖`（文案不变），与提示框按钮状态一致；说明更新为 `…约 X MB；RVC 预训练约 780 MB，支持重试与断点续传）。下载过程中会实时刷新进度与日志，完成后自动重新检测引擎；上方提示框与本区按钮状态一致。`
- 引擎区副标题更新：`检测结果来自本地后端；缺失项可在上方提示框或下方「缺失依赖」一键下载（安装/修复运行环境也会自动下载缺失模型）`。
- 无缺失：提示框与按钮**均不渲染**；依赖区显示 `全部就绪` + `无缺失依赖`（disabled）。

### 2) `RuntimeSetupCard`：安装/修复含模型文案（设置页 + 首启）

- 标题/按钮：`安装 / 修复运行环境`（按钮加 `data-testid="runtime-setup-run"`，`title="安装 Python / UVR / Applio / FFmpeg 并自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）"`）；已就绪标题仍 `本地运行环境已就绪`。
- `pythonOk` 说明：`Python 与引擎环境已检测到；若模型仍缺失，点下方「缺失依赖」的「一键下载」补齐（安装脚本也会自动下载缺失模型）。`
- 未就绪说明（设置页/首启同）：`…点击「安装 / 修复运行环境」会调用安装脚本（需要网络），自动安装上述运行环境并下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB），首次较久，完成后自动重新检测。模型下载失败不影响运行环境，可在设置页「缺失依赖」重试；也可以按下方命令在终端手动执行。`
- 首启 3 步：1 `安装运行环境并下载模型` — `Python + UVR 人声分离 + Applio (RVC) + FFmpeg + 自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB），由安装脚本自动完成；模型下载失败不影响运行环境完成。`；2 `补齐模型资源（如仍有缺失）` — `安装脚本会自动下载；若仍有缺失或网络中断，可在「设置 → 缺失依赖」或提示框内「一键下载」补齐（支持重试与断点续传）。`；3 `开始制作` 不变。
- 按钮旁 `.rt-note`：`含自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）；模型下载失败不影响运行环境，可稍后一键重试；脚本日志见下方`。
- 手动命令块：`code[data-testid="setup-manual-command"]`（`.rt-manual`）；hint 增加 `命令已含 --with-models（Windows 为 -WithModels），会自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）；模型下载失败不影响运行环境，可稍后在设置页一键重试。`

### 3) store：手动命令 / `runSetup` 完成提示（`store.ts`）

- `setupManualCommand`：macOS `bash "<script>" --engines-dir "<engines>" --with-models`；Windows `powershell -ExecutionPolicy Bypass -File "<script>" --engines-dir "<engines>" -WithModels`（真实 Electron 实测 mac 命令含 `--with-models`）。
- `runSetup()` 完成（`setup_status = done` → `loadRuntime()` → `refreshState()`）后：
  - 若 `state.deps.length > 0` → **`toast.warning`**：标题 **`运行环境已就绪，仍有 N 项模型未下载`**；描述 **`点「一键下载全部缺失依赖」重试（约 X MB）；也可重新运行安装/修复`**（`N = deps.length`，`X = Math.round(sum size_mb)`）。
  - 否则 → `toast.success('运行环境安装完成', '已重新检测 Python 与引擎状态；缺失模型已全部就绪')`。
  - 超时（45 分钟）/启动失败/脚本失败（`setup_status=error`）文案保留不变。
- 可重复测试（纯 mock，不跑真实安装）：`?scenario=deps`（2 项 / 242 MB）、`?scenario=demo&rvcpre=missing`（**issue #1 精确**：5 项 / 782 MB）、`?scenario=demo`（success）、`?scenario=firstrun`（3 项 / 212 MB）；点击 `[data-testid="runtime-setup-run"]`，mock `run_setup` 约 3.6s 后完成；toast DOM `.toast.toast-warning` > `.toast-msg` / `.toast-detail`。

### 4) `derived.ts` / `SystemBanner`：RVC 预训练详情提示

- `engineIssues` 的 `rvc-pretraineds`（`rvc.ok && pretraineds 中非 swift 项为 false`）detail：**`缺少 contentvec / rmvpe / fcpe / f0G40k / f0D40k（设置页可一键下载）`**；`swift` 仍不参与 issue（optional）。
- `SystemBanner`：新增 `data-testid="system-banner"` / `data-testid="system-banner-text"`（`title` 全文）；`text` 由 issues（前 3 条）+ deps 组成；`?rvcpre=missing` 时：`RVC 预训练资源（缺少 contentvec / rmvpe / fcpe / f0G40k / f0D40k（设置页可一键下载））；5 项依赖待下载（约 782 MB）`；`.sb-text` 2 行截断（h≈33px）+ `title` 全文；1280/1440 无横向溢出、banner 在视口内；设置页不显示 banner（按旧逻辑）。
- 真实缺 contentvec config 时：`RVC 预训练资源（缺少 contentvec（设置页可一键下载））；1 项依赖待下载（约 1 MB）`（QA 真实端到端）。

### 5) mock：新增 `?rvcpre=missing` 注入（issue #1 精确场景）

- URL search（`#` 前）加 `rvcpre=missing`：`engines.rvc.pretraineds = {contentvec:false, rmvpe:false, fcpe:false, f0G40k:false, f0D40k:false, swift:false}`（`rvc.ok=true`），`deps` = 5 项 `DEPS_RVCPRE`（ContentVec 378 / rmvpe 180 / fcpe 80 / f0G40k 72 / f0D40k 72 = **782 MB ≈ 780 MB**；id `rvc.contentvec`/`rvc.rmvpe`/`rvc.fcpe`/`rvc.f0G40k`/`rvc.f0D40k`；label/filename 见 mock）；`download_deps` 逐项把对应 pretraineds 置 true 并移出 deps；`run_setup` 完成后仍保留缺失（用于 warning toast 注入）。`?scenario=deps` 保持原样（uvr.denoise 62 + rvc.swift 180 = 242 MB）。
- `web/dist-mock/` 保留（`dev.html` 入口；`python3 -m http.server 8811 --directory web/dist-mock`）；`?rvcpre=missing` 仅模拟用途，不影响默认 `demo`。

### 6) 测试记录

- **Mock E2E `/tmp/mc-e2e-v23c.mjs`（最终 dist-mock 同源码，09:43）**：**73 断言全 PASS、零 JS 错误**：
  - A `?scenario=deps`：提示框存在、标题 `检测到 1 项需要处理`；按钮 `一键下载缺失依赖（约 242 MB）` enabled；依赖区按钮 `一键下载全部缺失依赖` enabled、徽标 `2 项 · 约 242 MB`；说明含 RVC 预训练约 780MB + 安装修复自动下载；按钮/说明在框内、框无横滚、页面无横滚；点击 → 出现 `download_deps` 任务；下载中提示框按钮与依赖区按钮均 disabled + spinner + `正在下载…` + `aria-busy=true`、提示切「下载中…」、提示框保留；完成刷新 → 提示框/按钮消失、依赖区 `全部就绪`、按钮 `无缺失依赖` disabled、引擎就绪；离开再回设置页仍无提示框/按钮。
  - B `?rvcpre=missing`：项目页 Banner 文本含 `RVC 预训练资源` + `缺少 contentvec / rmvpe / fcpe / f0G40k / f0D40k（设置页可一键下载）` + `5 项依赖待下载（约 782 MB）`；banner 在 1280 视口内、无横滚、`.sb-text` ≤2 行且 `title` 全文；设置页标题 `检测到 1 项需要处理`、按钮 `一键下载缺失依赖（约 782 MB）`、依赖区 `5 项 · 约 782 MB`；点击下载中 disabled+spinner；完成后提示框消失、项目页 Banner 消失、引擎卡片就绪。
  - C 无缺失（`?scenario=demo`）：无提示框/按钮；依赖区 `全部就绪`/`无缺失依赖`；RuntimeSetupCard `若模型仍缺失…` / `含自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）` / `模型下载失败不影响运行环境`；mac 命令 `bash "…setup_macos.sh" --engines-dir "…" --with-models`；hint 含 `--with-models`/`-WithModels`/1.5GB/780MB；1280+1440 无溢出；Windows（`?platform=win32`）命令 `powershell … -WithModels`、不含 `--with-models`。
  - D `runSetup`：`?scenario=deps` → warning toast `运行环境已就绪，仍有 2 项模型未下载` / `点「一键下载全部缺失依赖」重试（约 242 MB）；也可重新运行安装/修复`（无 success 误报；安装状态 安装完成；提示框按钮可重试）；`?scenario=demo&rvcpre=missing` → `仍有 5 项模型未下载` / `约 782 MB`；`?scenario=demo` → success toast `运行环境安装完成` / `已重新检测 Python 与引擎状态；缺失模型已全部就绪`（无 warning/警告框）。
  - E 首启（`?scenario=firstrun`）：首启说明含 `自动安装上述运行环境并下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）`、`模型下载失败不影响运行环境`；步骤 1/2 新文案；按钮旁说明；手动命令 `--with-models`；1280/1440 无溢出。
  - F 1440×920 `?rvcpre=missing`：提示框宽 1180、按钮 225、说明 895 同行在框内、无横滚；按钮 `一键下载缺失依赖（约 782 MB）`。
  - 截图：`/tmp/mc-shots/v23c-01..14-*.png`。
- **真实 Electron（最终 dist + 真实后端；真实工作区 deps=0、rvc pretraineds 全 true）**：**21 断言全 PASS**（`/tmp/mc-electron-v23c.js`；截图 `/tmp/mc-fe-electron-shots-v23c/fe-v23c-01..03-*.png`）：
  - 真实无缺失：设置页不显示提示框/一键下载按钮；依赖区 `全部就绪`；RuntimeSetupCard 文案（`若模型仍缺失…` / `含自动下载缺失模型（约 1.5 GB；RVC 预训练约 780 MB）` / `模型下载失败不影响运行环境`）；手动命令 `bash "…setup_macos.sh" --engines-dir "…" --with-models`；hint 含两者与大小；1280 无横滚；项目页无 SystemBanner。
  - 回归：进度合并（无 `.pd-tabs`/4 节点）；10 段 EQ 按钮每轨 1 个 + Master 首行 + 面板可打开（`均衡器 · 伴奏`）；混音页无横滚。
  - 真实缺依赖/一键下载：本机真实工作区模型齐全（deps=0），未在共享 engines 上做删除注入（避免与 QA 真实缺 config 用例冲突）；真实点击/下载中/完成刷新由 **mock 73 断言** + **QA 真实缺 contentvec config 端到端** 覆盖；ModelScope 镜像实测可达（`config.json` HEAD 200）。真实 `run_setup`（会跑完整安装脚本/联网）未在真实 Electron 触发，warning/success toast 由 mock 注入验证。
- 外部（同步）：rvc 后端（重试/续传/镜像/`de_muffle` 不变）、infra（`electron/main.js` `--with-models`/`-WithModels`、setup 脚本模型失败非致命、新本地包）、QA（真实缺 contentvec config 端到端 + `31-settings-warning-download.png` + 11/12/01 重拍）、PM（README/QS/INSTALL/PRODUCT/ACC/RELEASE_NOTES/FAQ）、devmgr 复核。
- **infra 新包 + 打包冒烟（09:44–09:45；仅本地）**：dmg `131,848,584 B` / `72a86953…`、zip `117,801,744 B` / `3f7ceebd…`；解压/挂载 app 内 dist = `index-yOEpaKbd.js`（`55995a24…`）+`style-BqPuBp_R.css`（`582ede41…`）+ index `bff85790…`（=仓库冻结版）；`--app-version`=`MusicCover Studio 0.2.3`、Info.plist 0.2.3、`icon.icns`=`876f3488…`；旧 0.2.3b 包已移出 `release/`（`/tmp/mc-v023b-issue1-old/` 作废）；包内 `electron/main.js`/`scripts/*`/`backend/downloads.py`/`rvc.py` 与仓库同 hash。冒烟：DMG 挂载/拷出→0.2.3、`--print-runtime --no-python`（`python_found:false`、app_dir 在 .app 内）、zip 解压→0.2.3、无 Python 首启 13/13、7 路由@1280×800 无 JS 错误/无横向溢出、`state.version=0.2.3`。**Issue #1 实测**：设置页 `setup-manual-command`=`bash ".../setup_macos.sh" --engines-dir ".../engines" --with-models`；设置页/首页含 `约 1.5 GB`、`安装运行环境并下载模型`；`runtime-setup-run` 存在、无横向溢出；`--no-python` 下 `settings-warning-download` 不显示（预期：无后端缺项；真实缺项/`?rvcpre=missing` 由 QA E2E 验证）；bundle 含 `一键下载缺失依赖`/`with-models`/`WithModels`/`eq_bands_db`/`mixer-eq-toggle`，旧 `mixer-eq-low`=0。

### 7) issue #1 选择器 / 文案速查与已知事项

- 设置页提示框：`[data-testid="settings-warning"]`（标题 `.callout-title`、明细 `.issue-line`）、`[data-testid="settings-warning-actions"]`、`[data-testid="settings-warning-download"]`（`一键下载缺失依赖（约 X MB）` / 下载中 `正在下载…`）；说明 `.issue-action-hint`；依赖区 `[data-testid="settings-deps"]` 按钮保持 `一键下载全部缺失依赖`。
- 设置页/首启：`[data-testid="runtime-setup-run"]`（`安装 / 修复运行环境`）、`[data-testid="setup-manual-command"]`（`--with-models` / `-WithModels`）。
- Banner：`[data-testid="system-banner"]`、`[data-testid="system-banner-text"]`（`title` 全文）。
- 文案关键串：`检测到 N 项需要处理`、`一键下载缺失依赖（约 X MB）`、`一键下载全部缺失依赖`、`无缺失依赖`、`全部就绪`、`RVC 预训练约 780 MB`、`约 1.5 GB`、`自动下载缺失模型`、`模型下载失败不影响运行环境`、`（设置页可一键下载）`、`运行环境已就绪，仍有 N 项模型未下载`、`点「一键下载全部缺失依赖」重试（约 X MB）；也可重新运行安装/修复`、`运行环境安装完成`、`已重新检测 Python 与引擎状态；缺失模型已全部就绪`。
- 已知事项：X 为全部缺失依赖 `size_mb` 合计四舍五入（真实仅缺 contentvec config=1 → `约 1 MB`；`?rvcpre=missing` 782 MB）；`?rvcpre=missing` 为 mock 注入（5 项 RVC 预训练）；`swift` 为 optional，不计入 issue/必需下载（mock `?scenario=deps` 仍含 swift 以兼容旧场景）；真实 Electron 无缺失时不显示按钮；真实缺 config 端到端由 QA 备份/恢复执行（我的 Electron 未改共享 engines）；真实 `run_setup` 未在 Electron 触发（mock 覆盖 warning/success toast；真实链路由 infra 打包冒烟 + QA 可控验证）；`docs/DE_FAKE.md` 等文档由 PM/infra 同步；**发布纪律：本地候选未发布，不 push/tag/Release/gh**（GitHub 仍 v0.2.2）。

---

## v0.2.3b 增量（10 段图示均衡器：EQ 按钮 + 弹出面板；取代 3 段 EQ）

> 对应 `docs/CONTRACT_V2.md` §9.3（**v0.2.3b 用户最终口径：EQ 要是按钮选项，点击打开 EQ 面板，做成 10 段均衡器**；**本地候选，未发布；禁止 push/tag/Release/gh**）。用户反馈：3 段 EQ 内嵌在「特效」里不符合心智 → 改为行内紧凑 **EQ 按钮** + **10 段图示均衡器浮动面板**；「特效」仅保留 声像/透亮度/干湿度。
> 改动文件：`web/src/components/MixWorkbench.vue`、`web/src/lib/mixer-engine.ts`、`web/src/lib/mock-bridge.ts`、`docs/UI_NOTES.md`（+ 配套后端 `backend/dsp_eq.py`/`mixer.py`、测试/文档由 pipeline/QA/PM 更新；无新增组件文件、frontend-b 4 页未动）。
> **最终 dist：`index-CwewHTdc.js` / `style-CMcwKONn.css` / `index.html` `970b03a9…`（09:17，可复现）**；**旧 3 段实现（`mixer-eq-low/mid/high`、`eq_low_db/eq_mid_db/eq_high_db`、`fx-eq-head`、`EQ 低/中/高` 日志）已彻底移除**。

### 1) 入口：每轨紧凑 EQ 按钮（默认不渲染面板）

- 每轨左控制行顺序：`响度` 水平滑块（`mixer-volume`，-60..+6 步 0.5）+ dB 值 → **`特效`**（`mixer-fx-toggle`，icon+`特效`+caret）→ **`EQ`**（`mixer-eq-toggle`，文案固定 `EQ`，24×24）→ `重置`（`channel-reset`）。Master 行无 EQ/FX。
- **默认只显示按钮、不渲染 EQ 面板**：DOM 中不存在 `[data-testid="mixer-eq-panel"]`/`[data-testid="mixer-eq-overlay"]`/`mixer-eq-band-*`/`mixer-eq-preset`/`mixer-eq-close`。
- `mixer-eq-toggle` 属性：`aria-expanded="false|true"`、`aria-controls="eq-panel"`、`data-track-id`、`title`/`aria-label`；打开时加 `.open`；**非默认（任一 band 非 0）** 加 `.has-eq` 并显示 `.eq-dot` 小圆点；默认 `aria-label="均衡器 伴奏（10 段图示 EQ，全 0 dB）"`、`title="均衡器 伴奏（10 段图示 EQ · 全 0 dB；点击打开面板）"`。
- 左列仍 `clamp(232px, 21%, 268px)`（1280=232 / 1440≈243），控制行紧凑不溢出、4 控件同排不重叠（1280 实测：fx 55 / eq 24 / 重置 30 / 音量 53；6 字符内）。重新点击当前轨 EQ 按钮 → 关闭面板。
- 互斥：打开 EQ 面板会关闭该轨/其它轨的 FX 面板；打开 FX 面板会关闭 EQ 面板；同一时间仅一个 EQ 面板（点另一轨 EQ 按钮 → 面板切到该轨，不新增第二个）。

### 2) 10 段图示均衡器浮动面板（Teleport 到 body）

- **形态**：`<Teleport to="body">` → 遮罩 `[data-testid="mixer-eq-overlay"]`（`position: fixed; inset: 0; z-index: 320; background: rgba(0,0,0,.58)`；`@click.self` 关闭）→ 面板 `[data-testid="mixer-eq-panel"]`（`id="eq-panel"`、`role="dialog"`、`aria-modal="true"`、`aria-labelledby="eq-panel-title"`、`aria-label="均衡器 · <轨名>"`；宽 `min(880px, calc(100vw - 40px))`、`max-height: calc(100vh - 40px)`、内部可滚动）。
- **标题**：`<h2 id="eq-panel-title" class="eq-title">均衡器 · {{ 轨名 }}</h2>`（如 `均衡器 · 伴奏`、`均衡器 · 人声（已去混响/降噪）`）；右侧状态 badge `EQ 已调整` / `全 0 dB`；说明：`10 段图示 EQ · 32 Hz–16 kHz · 每段 ±12 dB（步 0.5）· RBJ peaking Q 1.41 · 实时生效不重启播放；试听与导出同配方（0 dB 段跳过）`；右上 `关闭均衡器` 图标按钮（`aria-label="关闭均衡器"`，Esc 亦可）。
- **10 根竖直滑块**（`.eq-bands` 10 列同排；`.eq-band-range` 为 `input[type=range]`，`writing-mode: vertical-lr; direction: rtl`，高 170px；≤900 宽媒体查询高 150px，**1280 用 150px**；`min=-12`、`max=12`、`step=0.5`、默认 0）：
  - 顺序/中心频率：`[32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]` Hz；`data-testid="mixer-eq-band-0"`…`"mixer-eq-band-9"`、`data-track-id`、`data-band-index="0..9"`、`data-freq="32..16000"`、`data-value="<dB>"`。
  - `aria-label`：`32 Hz 频段（dB）`、`64 Hz 频段（dB）`、`125 Hz 频段（dB）`、`250 Hz 频段（dB）`、`500 Hz 频段（dB）`、`1 kHz 频段（dB）`、`2 kHz 频段（dB）`、`4 kHz 频段（dB）`、`8 kHz 频段（dB）`、`16 kHz 频段（dB）`。
  - 数值显示 `[data-testid="mixer-eq-band-<i>-value"]`：`+3.0 dB` / `-2.0 dB` / `0.0 dB`（非零高亮 `.on`）；频率刻度 `.eq-band-freq`：`32Hz,64Hz,125Hz,250Hz,500Hz,1kHz,2kHz,4kHz,8kHz,16kHz`。
  - 标尺 `.eq-ruler`（`aria-hidden`）：`+12 / +6 / 0 / -6 / -12`；每列 0 dB 处有参考线 `.eq-zero-line`。
  - 150/170px 滑块区域高；面板在 **1280×800** 实测 rect `200,205 → 1080,595`（10 列同排、底部按钮可见、无横滚/纵滚）；**1440×920** 同样完整（mock panelFit 断言：面板/遮罩 `scrollWidth<=clientWidth`、10 滑块同排递增、按钮在面板内且在视口内）。
- **面板底部**：
  - 说明：`先素材/模型，再预设；「清晰去闷」= 125 Hz −1.0 / 250 Hz −2.0 / 500 Hz −1.5 / 1 kHz −0.5 / 2 kHz +1.0 / 4 kHz +3.0 / 8 kHz +2.5 / 16 kHz +2.0 dB，并设 透亮度 +1.5 dB、干湿度 12%（声像/响度不变）；过度提亮可能刺耳（见 docs/DE_FAKE.md）。`
  - **`[data-testid="mixer-eq-preset"]`「清晰去闷」**（`<AppIcon sparkles/>`）：设 `eq_bands_db = [0, 0, -1.0, -2.0, -1.5, -0.5, +1.0, +3.0, +2.5, +2.0]`，同时 `brightness_db=+1.5`、`wet=0.12`（12%）；**声像/响度不变**；可继续手调；面板保持打开。
  - **`[data-testid="mixer-eq-reset"]`「重置 EQ」**：仅 10 段归 0（保留响度/声像/透亮度/干湿度）；EQ 全 0 时 `disabled`。
  - **`[data-testid="mixer-eq-close"]`「完成」**（primary）：关闭面板（保留已调值）。
- **关闭方式**（全部实现并实测）：`完成`；Esc（window keydown）；点击遮罩（`@click.self` 或点面板外空白）；再次点击该轨 EQ 按钮；打开另一轨 EQ 面板（切到该轨，仍唯一）；打开 FX 面板；切导出页签；切项目/上下文；删除该轨；整轨「重置」；组件卸载。
- **实时**：拖动滑块 `@input` → `setEqBand` → Web Audio 各 band `gain.setTargetAtTime`，**不重启播放**（真实 Electron：播放中调 16 kHz +2 时 `transport[data-playing]="true"`、`transport-play` aria 仍 `暂停`、无暂停态、播放进度前进、面板保持、数值即时 `+2.0 dB`）。
- **按钮摘要**（非默认时，只列非零段，格式 `EQ 10段 <freq> <signed dB>/… dB`）：
  - 预设后：`EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +3.0/8kHz +2.5/16kHz +2.0 dB`（32Hz/64Hz 为 0 不列）。
  - 手动 125Hz -2 / 4kHz +3：`EQ 10段 125Hz -2.0/4kHz +3.0 dB`。
  - EQ 按钮：`aria-label="均衡器 伴奏（EQ 10段 …）"`、`title="均衡器 伴奏：EQ 10段 …（点击打开 10 段图示 EQ 面板）"`；FX 按钮：`aria-label="特效 伴奏（透亮 +1.5 dB，干湿 12%，EQ 10段 …）"`、`title="特效 · 透亮 +1.5 dB · 干湿 12% · EQ 10段 … —— 声像 / 透亮度 / 干湿度（默认折叠；点击展开）"`；`has-fx`/`.fx-dot` 在 EQ 非零时同样出现。
  - EQ 归零后：EQ 按钮圆点消失；若透亮/干湿非默认，FX 按钮仍保留 `has-fx`/圆点。

### 3) 「特效」面板仅保留 声像 / 透亮度 / 干湿度；整轨重置

- `[data-testid="mixer-fx-panel"]`：`mixer-pan`/`mixer-pan-value`、`mixer-tone-brightness`/`-value`、`mixer-tone-wet`/`-value` 3 项；**无任何 EQ 控件/旧 `.fx-eq-head`/`.eq-grid`**（旧 3 段已删）；展开行高回到 **194px**（1280 实测 194，旧 3 段版为 297）；`fx-panel-note` 提示 EQ 请用行内「EQ」按钮；其余说明不变；默认折叠互斥。
- 整轨「重置」（`channel-reset`，`@click="onChannelReset"`）：清空 响度/声像/透亮度/干湿度/**10 段 EQ**，并**关闭该轨 EQ 面板**（若打开）；按钮 disabled 条件 = 7 类全默认。
- `mixer-hint` 与导出页说明同步为 10 段按钮/面板口径。

### 4) mixer-engine：10 × peaking 链（与后端同配方）

- `MixerTrack`：`eqBands: number[10]`（默认全 0）；`MixerTrackInput.eqBandsDb?: number[]`；`MixerExportTrack.eq_bands_db: number[10]`（**始终 10 元，全 0 也带**；旧 `eq_low_db/eq_mid_db/eq_high_db` 字段删除）。
- 常量：`EQ_BAND_FREQS=[32,64,125,250,500,1000,2000,4000,8000,16000]`、`EQ_BAND_Q=1.41`、`EQ_MIN=-12`、`EQ_MAX=12`；`setEqBand(id,index,db)`、`setEqBands(id,bands)`、`resetEqBands(id)`；`resetTrack` 置全 0；`exportTracks()` 输出 `eq_bands_db`（四舍五入 0.1）。
- Web Audio 链：`BufferSource → 10 × BiquadFilter('peaking', freq[i], Q=1.41, gain=band[i]) → BiquadFilter(highshelf 3200, Q0.7071, gain=brightness_db) → Gain(fader) → upmix(mono×0.7071) → splitter → GainL/R → merger → dry(1-wet)/Convolver(wet) → master`；`applyLive()` 对 10 个 band + shelf + gain/pan/wet 全部 `setTargetAtTime`，实时不重启；0 dB 段增益恒等；全 0 与旧路径一致。
- 导出 payload：`tracks[]`/`files[]` 带 `eq_bands_db`（10 元数组，全 0 也带；无旧字段）；`window.__mcLastExport.payload.tracks/files[].eq_bands_db` 同步；`__mcLastExport` 结构不变。
- 后端（已落盘，与前端同配方）：`eq_bands_db` 长度必须 10（缺省/null→全 0；每项 clamp ±12；bool/非数字/NaN/Inf/非数组/长度≠10 → 中文可读错误；数字字符串接受）；旧 `eq_low_db/mid_db/high_db` 忽略；日志保留 `透亮度 ±x.x dB，干湿度 n%` 子串，任一非零段追加 `，EQ 10段 <只列非零段> dB`（频率 `32Hz/64Hz/125Hz/250Hz/500Hz/1kHz/2kHz/4kHz/8kHz/16kHz`，升序）；全 0 不追加；tracks/files 同 SHA；3min 性能通过。
- mock：`runExport` 支持/校验/clamp `eq_bands_db`（相同错误文案，如 `导出失败：音轨 X 的 eq_bands_db 无效（需为长度 10 的数值数组）`、`导出失败：音轨 X 的 eq_bands_db[k] 无效（需为 -12…12 的数字）`）、`applied_tracks/applied_files` 回显 `eq_bands_db`、日志同格式；旧 `eq_low_db/mid_db/high_db` 忽略；全 0 汇总行不再含 `EQ 10段` 字样。

### 5) v0.2.3 既有功能（保留/回归）

- **项目进度合并**（`ProjectDetailPage.vue`）：`.pd-tabs` 删除；顶部 `.pd-progress` 唯一导航 4 节点（`stage-step-import|separate|voice|mixer`、`aria-current="step"`、计数摘要、`.step-line`×3、点击切阶段、1280/1440 不换行溢出）。
- **Master 行顶置**（`MixWorkbench.vue`）：`master-row` 为 `.track-list` 首项、底部无重复；`master-volume`/`master-volume-value`/`channel-master`/导出摘要保留；5 轨横向行 1020×88（1440：1180×88）。
- **de_muffle + 预设**（`VoiceWorkbench.vue`）：`清晰人声（去闷/提亮，实验性）` 默认勾选、独立开关；`自然（少电音）`=protect **0.33**/index 0.5/rmvpe/原调/去电音开/**清晰人声关**；`清晰（去闷）`=protect **0.33**/index 0.6/rmvpe/原调/去电音开/**清晰人声开**（0.5=关闭保护、越低保护越强）；结果区 `[data-testid="muffle-result"]`、`[data-testid="muffle-line"]`、历史 badge、失败回退（`de_muffle=false`+`de_muffle_error`，保留转换）；mock `?demuffle=fail`。
- **底栏精简**：Voice/Mix 与 frontend-b 4 页均 `.ab-text`≤3 + `.ab-dot` + 仅阻塞 `.ab-chip.warn`；68px/42/36/108/88 不变；无 `actionbar-summary-2`；1280/1440 不溢出（详见下文 v0.2.3 段）。
- 版本 0.2.3（侧栏/设置/关于/`--app-version`/Info.plist/mock/后端）。

### 6) v0.2.3b 测试记录

- **Mock E2E `/tmp/mc-e2e-v23b.mjs`（最终 dist-mock 同源码，09:17/09:18）**：**98 断言全 PASS、零 JS 错误**：
  - A 默认/布局：无 overlay/panel/band/预设（DOM 0）；4 个 `EQ` 按钮（Master 无）、`EQ`/aria-expanded=false/aria-controls=eq-panel/无圆点；FX 按钮 4 个；旧 `mixer-eq-low/mid/high` 0 个；左列 1280=232、控制行不溢出、4 控件同排不重叠、EQ 按钮 24×24；1280 无横滚；FX 面板仅 pan/brightness/wet、无 EQ 控件/`.fx-eq-head`、展开行高 193.84px。
  - B 面板：overlay+panel 唯一、Teleport body/fixed、role=dialog/aria-modal、标题 `均衡器 · 伴奏`；10 滑块顺序/range(-12..12,0.5)/默认 0/aria 10 项、默认值 `0.0 dB`×10、标尺 +12/0/-12、说明含 10 段/32Hz–16kHz/Q1.41/全 0 dB；1280 panelFit；预设 bands/显示/toggle `.has-eq`+`.eq-dot`+aria/title 摘要/FX 按钮含摘要/`EQ 已调整`；完成关闭→FX 读透亮 1.5/干湿 12/声像 0/响度 0；重开保留→重置 EQ 仅清 10 段（面板留/disabled/全 0 dB；EQ 圆点消失、FX 仍亮）；关→FX 读透亮/干湿仍 1.5/12；手动 125Hz -2/4kHz +3、摘要只列非零；播放中调 16kHz +2 不重启（progress 前进/playing=true/aria=暂停/无暂停态/面板留/值即时）；重开保留值；Esc 关；遮罩关；切轨唯一（标题 `均衡器 · 人声`、exp 切换）；FX↔EQ 互斥；整轨重置（vol=0/圆点消失/面板关/重开全 0/声像透亮干湿归零）；1440 panelFit + 左列 + 无溢出。
  - C 项目导出：4 轨 `eq_bands_db` 恒 10 元（其余全 0 也带）；无旧字段；轨道0 `[0,0,-1,-2,-1.5,-0.5,1,4,2.5,2]`+透亮 1.5+干湿 0.12+声像/响度 0；日志 `透亮度 +1.5 dB，干湿度 12%` + `EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +4.0/8kHz +2.5/16kHz +2.0 dB`；`applied_tracks` 回显（含全 0 轨 10 元）；全 0 再导出：payload 全 10 元 0、日志无 `EQ 10段`、仍含 `透亮度 +0.0 dB，干湿度 0%`。
  - D files 模式（mock API `submit('export_mix', {files})` 直测）：applied_files 回显 10 元（含全 0 文件）、预设 bands+透亮 1.5/干湿 0.12、日志只列非零；全 0 不追加；旧 `eq_low/mid/high` 字段忽略；clamp（`'20'→12`、`-99→-12`、`'3.5'`、`'12'`）；5 类非法（长度≠10/非数组/bool/null/NaN 字符串）→ error + 中文可读错误、无 result 残留；工具混音台空态正常；回归进度合并/预设 0.33/Voice 底栏 3 项。
  - 截图：`/tmp/mc-shots/v23b-01..11-*.png`。
- **真实 Electron（最终 dist + 真实后端 10 段；真实「庐州月」5 轨）**：**60 断言全 PASS**（`/tmp/mc-electron-v23b.js`；截图 `/tmp/mc-fe-electron-shots-v23b/fe-v23b-01..07-*.png`）：
  - 默认无面板/无预设/5 个 EQ 按钮；左列 232、fx 55/eq 24/reset 30/音量 53 同排不重叠、行不溢出；5 条横向行；FX 展开仅 3 项、行高 **194px**；1280 无横滚。
  - 面板：Teleport/fixed/dialog/aria-modal/标题 `均衡器 · 伴奏`；10 滑块顺序/aria/range/默认；1280×800 rect `200,205→1080,595`；预设 bands/显示/summary/FX 摘要/`EQ 已调整`；播放中调 16kHz +2 不重启（progress 前进）；完成/Esc/遮罩/切轨（标题 `均衡器 · 人声（已去混响/降噪）`）/FX 互斥/整轨重置（关面板+圆点消失+重开全 0）；EQ 重置仅 10 段（透亮 1.5/干湿 12 保留）；手动 125Hz -2/4kHz +3 摘要 `EQ 10段 125Hz -2.0/4kHz +3.0 dB`。
  - **真实导出** `exports/mix_20261229_091803.wav`：payload 每轨恒 10 元 `eq_bands_db`（其余全 0）、无旧字段；轨道0 `[0,0,-1,-2,-1.5,-0.5,1,4,2.5,2]`+透亮 1.5+干湿 0.12；日志 `音轨「伴奏」：… 透亮度 +1.5 dB，干湿度 12%，EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +4.0/8kHz +2.5/16kHz +2.0 dB`；DSP 汇总 `EQ 10 段 32Hz–16kHz（RBJ peaking Q=1.41，0 dB 段跳过）→ 高架 3200 Hz…`；**全 0 再导出**：payload 全 0 10 元、日志无 `EQ 10段`、仍含 `透亮度 +0.0 dB，干湿度 0%`。
  - 回归：进度合并（无 `.pd-tabs`/4 节点/`混音 已导出`）；Mix 底栏 3 项 `发声 2/5 | 主音量 0.0 dB | 格式 WAV`；清晰（去闷）0.33/0.6/去电音开/清晰人声开；自然 0.33/0.5/清晰人声关。
- 外部（同步）：devmgr 后端独立验证 21/21（10 段 RBJ Q1.41 频响/组合 corr 0.99999999/默认逐位/旧字段忽略/日志只列非零/tracks==files/3min/DE_MUFFLE 不变）；pipeline `test_mixer` 20/20；QA `test_v023_eq` 7/7；QA Electron 脚本按本 hash 重跑；infra 按本 hash 重打本地包。
- **历史（已作废，不再作为验收口径）**：v0.2.3 初版 3 段 EQ（`mixer-eq-low/mid/high`、`eq_low_db/eq_mid_db/eq_high_db`）；当时 mock E2E 149 断言、真实 Electron 92+7 断言、展开行高 297px、日志 `EQ 低/中/高` 均属于旧口径。

### 7) v0.2.3b 选择器 / 文案速查与已知事项

- **EQ 按钮**：`[data-testid="mixer-eq-toggle"]`（文案 `EQ`；`aria-expanded`、`aria-controls="eq-panel"`、`data-track-id`、`title`/`aria-label`；`.open` / `.has-eq` / `.eq-dot`）；每轨 1 个，Master 无。
- **EQ 面板**：`[data-testid="mixer-eq-overlay"]`（fixed 遮罩）、`[data-testid="mixer-eq-panel"]`（`role=dialog`、`aria-modal=true`、`id=eq-panel`、`aria-labelledby=eq-panel-title`、`data-track-id`、`aria-label="均衡器 · <轨名>"`）；`.eq-title`（`均衡器 · <轨名>`）、`.eq-ruler`（+12/+6/0/-6/-12）、`.eq-bands`、`.eq-band-col`、`.eq-band-val`、`.eq-band-range`、`.eq-band-freq`；`[data-testid="mixer-eq-band-0..9"]`（`input[type=range]`、min -12/max 12/step 0.5、`data-band-index`/`data-freq`/`data-value`/`data-track-id`、`aria-label` 如 `125 Hz 频段（dB）`）；`[data-testid="mixer-eq-band-<i>-value"]`（`+3.0 dB`/`-2.0 dB`/`0.0 dB`）；`[data-testid="mixer-eq-preset"]`（`清晰去闷`）、`[data-testid="mixer-eq-reset"]`（`重置 EQ`）、`[data-testid="mixer-eq-close"]`（`完成`），三者均在面板 footer，preset/reset 带 `data-track-id`。
- **特效**：`[data-testid="mixer-fx-toggle"]`（`特效`，`.has-fx`/`.fx-dot`、aria/title 含摘要）、`[data-testid="mixer-fx-panel"]`（仅 `mixer-pan`/`mixer-tone-brightness`/`mixer-tone-wet`；默认不渲染；互斥）；`[data-testid="channel-reset"]`（`重置`，整轨清 7 类并关 EQ 面板）；`[data-testid="channel"]` 行 1020×88 / 1440 1180×88；`master-row` 首项；`mixer-volume`、`mixer-pan`、`mixer-tone-*`、`mixer-eq-*`、`transport*`、`actionbar*`/`action-primary`/`actionbar-summary`、`subtab-*` 均保留。
- **导出 payload**：`tracks[]`/`files[]` 字段 `gain_db/pan/muted/brightness_db/wet/eq_bands_db`（**`eq_bands_db` 恒 10 元**；无 `eq_low_db/eq_mid_db/eq_high_db`）；`window.__mcLastExport` 同步。
- **已知事项 / 设计说明**：
  - 3 段 EQ 作废：旧 `mixer-eq-low/mid/high`、`.fx-eq-head`、`eq_low_db/eq_mid_db/eq_high_db`、日志 `EQ 低/中/高`、展开行高 297px 均为 v0.2.3 初版历史，v0.2.3b 起不再出现；旧 3 段测试/截图作废（QA 重拍 14/28 等）。
  - 预设按钮点击后 Vue 在下一 tick 更新 DOM/参数（约 30ms）；自动化请点击后等待 100–300ms 再断言（已在 QA/PM 说明）。
  - 滑块竖直方向：`writing-mode: vertical-lr; direction: rtl`，最小 -12 在底部、最大 +12 在顶部；0 dB 在中间；fill 自底部延伸。
  - 面板在 1280×800 完整可见（rect 200,205→1080,595）；遮罩覆盖全屏并阻止误点背景（面板内交互正常，底部按钮可点）；不改变页面纵向滚动位置；关闭后恢复。
  - 与 3 段相比：预设现在作用于 8 个频段（32/64 保持 0），比原 3 段更精细；「清晰去闷」同时设透亮度 +1.5、干湿度 12%，声像/响度不变；重置 EQ 只清 10 段；整轨重置清 响度/声像/透亮度/干湿度/10 段 EQ。
  - 音频配方/局限见 `docs/MIXER_DSP.md`、`docs/DE_FAKE.md`；前端 Web Audio 与后端 10 段 peaking（32..16k Q1.41）同配方（devmgr/QA 独立频响验证通过）；泛音/刺耳风险由预设说明与文档提示，不替代模型/素材。
  - **发布纪律**：v0.2.3b 仍为本地候选（未发布）；未执行 `git push`/`git tag`/GitHub Release/`gh`；远端保持 v0.2.2（`dbc3c0d`/tag/Release v0.2.2）。本地 release 包由 infra 按新 dist 重建（仅本地）。

---

## v0.2.2b/c 最终增量（混音台横向轨道行 · 68px 单行底栏 · 单行摘要）

> 用户最终反馈：① 竖向通道条不好看 → 混音台改**横向轨道行**（每轨一行；左侧响度；特效收进左侧下拉、默认折叠不展示；Master 横向行）；② 84px 两行底栏仍偏高 → **68px 单行摘要**，主按钮 42px、次按钮 36px，关键数据一排 chips（1280 下次要 chip 可隐藏）。对应 `docs/CONTRACT_V2.md` §8.5。
> 改动文件：`web/src/components/MixWorkbench.vue`（横向行/FX 下拉/Master 行/单行摘要）、`BottomActionBar.vue`（68px/42/36/单行）、`main.css`（变量/单行 chips/`.ab-opt`/`.ab-fixed`/`.ab-shrink`/`.ab-row{display:contents}`）、`VoiceWorkbench.vue`（单行摘要）、frontend-b：`NewProjectPage.vue`/`ProjectSeparateStage.vue`/`ToolSeparatePage.vue`/`ToolTrainPage.vue`（单行摘要 + 关键 chip 宽度调优）；`docs/UI_NOTES.md`。
> **最终 dist：`index-0ukKQ5gD.js` / `style-CZO3xZb3.css` / `index.html` `8df75b07…`（22:36，可复现）**。

### 0) v0.2.2d 最终修订（左控制列收窄 · 波形加长 · 特效按钮精简）

> 用户反馈「混音台左侧太长」：压缩左侧控制列，把右侧横向波形拉长。**仅改 `MixWorkbench.vue`（+ 本文档）**；底栏 68px 单行、其它页面、导出/实时/FX 语义均不变。**最终 dist：`index-Bx6pT2zf.js` / `style-Csk8zdlT.css` / `index.html` `37e30979…`（22:48，可复现）**。

- **列宽**：`.tr-main { grid-template-columns: clamp(232px, 21%, 268px) minmax(0, 1fr); gap: 10px }` → 实测 **1280：左列 232px、波形 746px（行宽 1020）**；**1440：左列 243px、波形 895px（行宽 1180）**；行高保持 **88px**（展开特效约 194px）；Master 行同网格（左列 232/243，右列导出摘要）。
- **左列 3 行紧凑**（232px 内不溢出/不换行/不裁关键值；控制行 `scrollWidth=clientWidth=232`）：
  - 行1 `tr-head`：色点 + `.ch-name`（flex 省略 + title）+ **M / S / 试听**（`.ms-btn` 22×22）+ 删除（`.ch-del` 20×22）。
  - 行2 `tr-meta`：`.ch-sub`（10.5px，省略 + title）+ `.ch-tags`（kind/状态/叠加 badge，17px 高）。
  - 行3 `tr-vol-row`：`响度` 标签（10.5px，24px 宽；Master `主音量` 32px）+ **`[data-testid="mixer-volume"]`**（-60..+6 步 0.5，flex min-width 40，aria `<label> 响度（dB）`）+ **`[data-testid="mixer-volume-value"]`**（10.5px mono，`0.0 dB`/`-3.0 dB`）+ **`[data-testid="mixer-fx-toggle"]`**（**精简为 icon + `特效` + caret**；非默认保留 `.has-fx` + `.fx-dot`，摘要移入 `title`/`aria-label`：`特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%` / `特效 伴奏（声像 左 40%，透亮 +6.0 dB，干湿 50%）`）+ **`[data-testid="channel-reset"]`**（紧凑文字「重置」）。
  - Master 行：`主音量` 标签 + `master-volume`（-60..+6/0.5）+ `master-volume-value` + 导出摘要（格式/参与导出/保存位置）+ 提示；无波形/fx/M/S/删除。
- **不变**：FX 默认折叠（`v-if` 不渲染 `mixer-fx-panel`/`mixer-pan`/`mixer-tone-*`）；点击展开（单开互斥、`aria-expanded`/`aria-controls`、`id="fx-panel-<id>"`）；展开后行高 194；面板内声像 `居中/左 40%/右 30%`、透亮度 `+6.0 dB`、干湿度 `50%`；滑块实时不重启；导出 payload/`__mcLastExport`/日志/结果不变；旧 testid 全保留。
- **测试（最终 dist）**：mock E2E **211 断言**（v22d 61：左列 232/波形 746/行高 88/控制行不溢出/FX 按钮=`特效`+title+aria+dot/折叠展开互斥/拖动/导出/1440 几何 243/895；v22e 150：68 单行底栏）；真实 Electron **116 断言**（真实「庐州月」5 轨：左列 232、波形 746、行高 88、控制行不溢出；FX 精简 + title/aria/dot；播放中滑块不重启；行波形拖动；**真实导出** `exports/mix_20261228_224834.wav` + 日志 `透亮度 +3.0 dB，干湿度 40%` + payload `gain_db=-3/pan=-0.2/brightness_db=3/wet=0.4`；Voice/分离/训练/新建 68 单行）。截图 `/tmp/mc-fe-electron-shots-v22d/fe-v22c-01..08-*.png`、mock `/tmp/mc-shots/v22d-*.png`、`v22e-*.png`。
- **旧值说明**：本节之后文本中出现的「左列 clamp(320px,34%,370px)」「波形 637×52」「FX 按钮内联摘要」「v22d 55 断言 / Electron 111 断言」等为 22:36 版（`0ukKQ5gD`）记录，已被本 §0 取代；其余功能/选择器/底栏口径仍适用。

### 1) 混音台：横向轨道行（项目 & 工具共用 `MixWorkbench`）

- 结构：`混音` 页签下 `.channels.track-list` 纵向堆叠；每条音轨 = `<article class="track-row channel-strip" data-testid="channel" data-track-id data-kind data-fx-open data-playing aria-label="轨道 X">`；**全宽横向**（1280≈1020×88px；1440≈1180×88px；宽>高×3；纵向无并排；5 轨+Master 可纵向滚动但行完整）、**行高 88px（展开特效约 194px）**；旧竖向 `.ch-fader`/列布局移除；旧 `.channel-strip/.ch-name/.ch-sub/.ch-tags/.kind-badge/.ch-del/.ms-*/.ch-reset` 保留。
- 左列（v0.2.2d：`clamp(232px, 21%, 268px) minmax(0,1fr)`；旧 320–370px 已收窄，见 §0）：
  - 行1 `tr-head`：色点 + `.ch-name`（单行省略，title 全名）+ **M**（`.ms-m`，aria `静音/取消静音 X`）+ **S**（`.ms-s`，aria `独奏/取消独奏 X`）+ **试听**（`.ms-play`，aria `独奏试听 X`/`暂停 X`）+ 删除（`.ch-del`）。
  - 行2 `tr-meta`：`.ch-sub`（来源/保存点/说明，省略+title）+ `.ch-tags`（kind badge、状态 badge：已静音/独奏中/加载中/加载失败/叠加）。
  - 行3 `tr-vol-row`：`响度` 标签 + **`input[type=range][data-testid="mixer-volume"]`**（min=-60 max=6 step=0.5，value=`gain_db`，`aria-label="<label> 响度（dB）"`，`data-track-id`/`data-value`）+ **`[data-testid="mixer-volume-value"]`**（`0.0 dB`/`-3.0 dB`）+ **`[data-testid="mixer-fx-toggle"]`** + **`[data-testid="channel-reset"]`**（文案「重置」，aria `重置 X 音量、声像、透亮度与干湿度`；重置 4 项；默认时 disabled）。
- 右列：`.ch-wave` 内 **横向长波形** `[data-testid="waveform"]`（高 **52px**，v0.2.2d 宽≈746px@1280 / ≈895px@1440；`data-seekable="true"`、`role=slider`、`data-track-id/data-kind/data-progress/data-playing/data-dragging/data-duration`）；拖动语义不变（播放中 `data-playing` 保持 true、松手从落点续播；暂停仅移指针；静音行 `.is-muted` 变暗）；加载/失败占位与重试不变。
- **特效下拉（默认折叠，`v-if` 不渲染）**：
  - `[data-testid="mixer-fx-toggle"]` 每轨一个：`aria-expanded="false|true"`、`aria-controls="fx-panel-<id>"`、`aria-label="特效 X（…）"`；默认文案 `特效`；v0.2.2d 起按钮精简为 icon+`特效`+caret（**不再内联摘要**）；非默认（pan≠0 / brightness≠0 / wet>0）时 `.has-fx` + `.fx-dot`，摘要见 `title`/`aria-label`（`特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%` / `特效 伴奏（…）`）；点击展开/收起。
  - 展开后该轨出现 `[data-testid="mixer-fx-panel"]`（`role=region`、`aria-label="X 特效"`、`id="fx-panel-<id>"`）；**同一时间只开一轨**（开另一轨自动收起；再点/切导出页签/切换项目/删除该轨自动收起）。
  - 面板内 3 个水平滑块 + 数值（`data-track-id`/`data-value`）：**声像** `[data-testid="mixer-pan"]`（-1..1 步 0.05，默认 0，aria `声像（左 -1 到右 +1）`，`mixer-pan-value` 显示 **`居中`/`左 40%`/`右 30%`**）；**透亮度** `[data-testid="mixer-tone-brightness"]`（-12..12 步 0.5，aria `透亮度（dB）`，`mixer-tone-brightness-value` `+6.0 dB`）；**干湿度** `[data-testid="mixer-tone-wet"]`（UI 0..100 步 1，aria `干湿度（%）`，`mixer-tone-wet-value` `50%`；导出 `wet`=值/100）。
  - 默认折叠时 `mixer-fx-panel`/`mixer-pan`/`mixer-tone-brightness`/`mixer-tone-wet` **均不在 DOM**。
- **Master 横向行**：`<article class="track-row master-row" data-testid="master-row" data-kind="master">`（全宽 1020×88；内层 `.tr-main` 另带 `data-testid="channel-master"` 兼容旧选择器）；左列：色点+`Master`+`OUT`/`L / R` + 副标题 + **`[data-testid="master-volume"]`**（主音量 -60..+6 步 0.5，aria `主音量（dB）`，`master-volume-value`）；右列：`导出格式 WAV · 参与导出 N / M 条 · 保存至 项目 exports` + 提示；**无 fx-toggle / M / S / 删除 / 透亮度 / 干湿度**。
- 实时/导出不变：滑块 `setTargetAtTime` 不重启（真实 Electron：播放中 透亮 +6→+3、干湿 50→40、pan -0.4→-0.2，`data-playing` 保持 true、进度继续）；导出页 `subtab-mixer-export`/`subtab-panel-export`/`action-primary` 不变；`__mcLastExport.tracks[] = {stem_id,gain_db,pan,muted,brightness_db,wet}`（响度→`gain_db`）不变；真实导出实测成功（`exports/mix_20261228_223628.wav`，日志 `音轨「伴奏」… 增益 -3.0 dB，声像 -0.20，透亮度 +3.0 dB，干湿度 40%`）；`resetTrack` 清 4 项；导出页不渲染轨道行（一次一屏）；工具混音台同样横向行、空态无子页签/底栏、添加文件后出现轨道行+Master。

### 2) 底栏：68px 单行摘要 + 42px 主按钮 / 36px 次按钮

- `--actionbar-h: 68px`；`[data-testid=actionbar]`：`position: fixed; left: var(--sidebar-w); right:0; bottom:0; height: 68px`；`bottom===innerHeight`、`left=212`（1280/1440）；opacity-only 入场；**单行摘要**（无第二行；`actionbar-summary-2` 全部移除；`.ab-row` 仅作 `display: contents` 兼容包裹）。
- 按钮：`[data-testid=action-primary]` **高 42px**（padding 0 18px / font 13.5 / min-width 138 / radius 7）；底栏内 `.ab-actions` 中非 primary 的 `.btn/.btn-sm/.btn-ghost/.icon-btn` **高 36px**（padding 0 12 / font 12.5）。
- 摘要 chips：**高 24px / 11px 字**，单行 `gap 5px`，`overflow:hidden`；`.ab-chip.ab-fixed` 不压缩（关键数据）；`.ab-chip.ab-shrink`（min-width 56，内 `.ab-ell` 省略 + `title`）；`.ab-chip.ab-opt` 在 **≤1360px 隐藏**（次要数据，1440 显示）；`.ab-ell` 省略 + `title`；行不换行、`scrollWidth<=clientWidth`、无芯片越界、页面无横向溢出。
- 留白/Toast：`html.has-actionbar #app .page-wrap { padding-bottom: calc(var(--actionbar-h)+40px) }` = **108px**；`html.has-actionbar .toast-host { bottom: calc(var(--actionbar-h)+20px) }` = **88px**（实测 toast.bottom=712 ≤ bar.top=732）。
- **Voice（项目/工具）单行**：`源 …`、`音色 …`、`保存点 …`、`去电音 开/关`、`参数 变调 0 · 索引 0.75 · 保护 0.33 · rmvpe`（title 含「半音/相似度/保护」全称）、`结果 N 条`（工具 `N 个`）；**≥1361 才显示** `.ab-opt`：`预设 自然`（应用预设时）、`输出 当前项目`/`tools/convert/`、`修复 只修长 S/SH 高频（模型/素材第一）`（转换后变 已修复 N 段 / 未检出长 S/SH 片段 / A/B 关闭（不修复） / 失败已回退（保留原转换））；不可转换时固定 `提示 <blockReason>`。工具转换完成后自动切「转换结果(N)」并 `结果` 更新。
- **Mix（项目/工具）单行**：`[data-testid=transport]`（播放/停止/时间/进度/EQ；`transport*` 全部保留，高 28 与摘要同行）与 `发声 N/M`、`主音量 0.0 dB`、`格式 WAV/MP3`、`音色 <摘要>` 同排；独奏时 `独奏 N`；**≥1361 才显示** `保存 项目 exports`/`工作区 exports`；音色摘要：无设置 `透亮度/干湿度 0（与旧输出一致）`，有设置如 `伴奏 透亮 +6.0 dB / 干湿 50%`（多轨 `、` 连接，超长省略 + title 全量）。
- **frontend-b 页面单行**（4 页 22:35:35 版）：新建=`原唱 …`·`项目 …`·`创建后自动分离|仅导入`·`默认选项 …`·状态（阻塞/缺资源/就绪）；分离台=`选项 …`·`原曲 …`·`已有 N 条分轨`·`临时项目|待导入`·状态；项目分离=`选项 …`·`原曲 …`·`已有 N 条分轨`·`正式项目`·状态（**`转换轨 N 条` 为 `.ab-opt`，1440 才显示**；警告长文案 1280 省略+title）；训练=`素材 N 项`·`模型 …`·`N 轮 · 每 N 轮保存 · F0`·`模型库 N`·`已选源 …`·提示；关键 chips `.ab-fixed` 不裁剪（原曲+时长/模型名/选项完整），长警告/提示 1280 省略+title。
- 首页/项目列表/设置：无底栏（不设 `has-actionbar`）。

### 3) v0.2.2b/c 测试记录（最终 dist `0ukKQ5gD` / `CZO3xZb3`，22:36）

- **Mock E2E（22:36 版 `0ukKQ5gD`；v0.2.2d 最终版重跑 v22d 61 + v22e 150 = 211 断言全 PASS，v22f 110 于 22:36 版通过，frontend-b 文件未改）：315 断言全 PASS、零 JS 错误**：
  - `/tmp/mc-e2e-v22e.mjs`（150）：Voice 项目 1280/1440 单行（chips=源/音色/保存点/去电音/参数/结果；1280 隐藏 输出/修复，1440 显示 预设/输出/修复、参数随预设变 0.50/0.50）、工具 Voice（结果 0 个→1 个、1440 输出 tools/convert/）；Mix 项目（transport 与 `发声 2/4`/主音量/格式/音色 同排；设音色后 `音色 伴奏 透亮 +6.0 dB / 干湿 50%`；1440 保存 项目 exports）；工具 Mix（1440 保存 工作区 exports）；bar 68/42/36/摘要单行/无 summary-2/留白 108/Toast 88/无溢出。
  - `/tmp/mc-e2e-v22d.mjs`（55）：横向行 4 轨 1020×88 + Master 1020×88、全宽/横向/等高/堆叠、`.ch-fader`=0、旧类保留；`mixer-volume`/`master-volume` 属性；行内波形 637×52；FX 默认 DOM 无 pan/tone/panel；展开单开互斥、再点关闭、行高 88→194；设 左 40% / +6.0 dB / 50% → 数值与按钮摘要 `特效 · 声像 左 40% · 透亮 +6.0 dB · 干湿 50%`、底栏音色摘要同步；重置 4 项归零；播放中调 FX 不重启；行波形播放中拖动（落点 0.55、playing 保持 true、续播）；导出 payload `gain_db=-3/pan=-0.2/brightness_db=3/wet=0.4`；Toast 不压 68px 底栏（712≤732）；1440 行 1180×88 无溢出；工具混音台横向行/默认折叠/files payload。
  - `/tmp/mc-e2e-v22f.mjs`（110）：新建/分离台/项目分离/训练 1280+1440 单行（无 summary-2、chips 同行、无越界、关键数据、bar 68/42/36、留白 108、toast 88、无溢出）；首页/项目/设置无底栏且无溢出。
  - 截图：`/tmp/mc-shots/v22e-01..05-*.png`、`v22d-01..05-*.png`、`v22f-01..05-*.png`。
- **真实 Electron（最终 dist，真实后端 0.2.2，隔离 workspace 副本中真实项目「庐州月」5 轨）**：**111 断言全 PASS** —— Voice 68px 单行（`源 人声（已去混响/降噪）| 音色 Naiteiy_music_train | 保存点 naiteiy_best | 去电音 开 | 参数 变调 0 · 索引 0.75 · 保护 0.33 · rmvpe | 结果 3 条`）+ 源声拖动；Mix 5 条横向行 1020×88 + Master 1020×88、无竖推子、FX 默认折叠/展开/互斥/`左 40%`/+6.0 dB/50%/-3.0 dB、播放中滑块不重启（0→0.004 继续）、行波形拖动（中途 0.419 → 松手续播 0.5500、playing 保持 true）、**真实导出成功** `exports/mix_20261228_223628.wav`（payload `gain_db:-3, pan:-0.2, brightness_db:3, wet:0.4`；日志 `音轨「伴奏」：… 增益 -3.0 dB，声像 -0.20，透亮度 +3.0 dB，干湿度 40%`）、导出页签结果卡；项目分离（`选项…|原曲 许嵩 - 庐州月.ncm · 4:16|已有 5 条分轨|正式项目|重新分离会清空…`）、训练（`模型 我的音色 2026-12-28` 完整）、新建 68px 单行；全部页面留白 108/Toast 88/无溢出/无 JS 错误。截图 `/tmp/mc-fe-electron-shots-v22c/fe-v22c-01-voice-68bar-single-row.png`、`02-mixer-rows-5tracks.png`、`03-mixer-fx-open.png`、`04-mixer-playing-fx.png`、`05-mixer-export-result.png`、`06-separate-single-row.png`、`07-train-single-row.png`、`08-new-single-row.png`。
- **外部**：QA 已按 22:34 候选启动全链路并会在 22:36 最终版重跑；devmgr 第二轮复核（84px 中间版 1280 125/125、1440 全过、可见窗口 8/8）已确认底栏改造，随后按最终 68px 横向行跑 1440+1280+可见窗口；frontend-b 自测 99/99（单行/关键 chips 0 裁剪）。

### 4) 已知事项（v0.2.2b/c）

- 混音通道/transport 拖动仍为「播放中保持播放、松手一次性 seek 到落点」（拖动中音频按旧位置、指针/时间/进度跟手）；暂停时松手仍暂停。预览卡 End=停末尾、Home=从 0 播放。
- 1280×800 下底栏次要 chip 隐藏（`.ab-opt` ≤1360：预设/输出/修复提示/保存位置/转换轨条数），需完整信息可看 1440 或各 chip 的 `title`/导出页；关键数据（源/音色/保存点/去电音/参数/结果；transport/发声/主音量/格式/音色）始终显示；名称类超长省略+title；长警告/提示 1280 省略+title。
- 混音台 5 轨+Master 在 1280×800 可视区需纵向滚动（约 6×88+8×5=568px + 上方头部）；不挤压、行完整；1440×920 同。
- 导出 payload/字段/日志与后端 `export_mix` 完全一致；`window.__mcLastExport` 为调试/QA 只读全局；旧 v0.2.1/v0.2.2 中间版选择器 `.ch-fader`/`channel-master`（根）/`actionbar-summary-2`/84px 两行/竖向通道条已废弃（`channel-master` 作为 Master 行内层保留兼容；`master-row` 为根）。
- **已知次要外观（P3，不阻塞，不重建）**：1440 下 `project-separate` 的 `转换轨 N 条`（`.ab-chip.ab-opt`，未加 `.ab-fixed`）可能被压缩为 `转… N 条`，同时长警告在 1440/1280 下按可用宽度省略（如 `…操作前会再…`）；二者均带 `title` 全文，所有关键数据（原曲+时长/模型名/选项/分轨数/正式项目/模型库/已选源）在 1440 与 1280 均完整显示；后续如需一致优化可在该 chip 补 `.ab-fixed`（需重建 dist，本次冻结不做）。
- 上一节 A–G 中「竖向通道条、弹性通道条、84px 两行底栏、motion 动画」等描述已被本最终版取代；波形拖动语义、DSP 配方/同律、子页签组件、导出字段等仍以 A–G 为准（其中底栏高度/Toast/留白数值以本节 68/88/108 为准）。

---

## v0.2.2 增量（波形拖动 · 透亮度/干湿度 · 子页签+底栏布局重做）

> 对应 `docs/CONTRACT_V2.md` §8、`docs/MIXER_DSP.md`（前后端同配方）；用户反馈：① 所有预览波形可鼠标拖动进度指针；② 混音台每轨新增「透亮度」与「干湿度」，实时预览 + 导出一致；③ 卡片布局重做（子页签 + 吸底操作栏 + 等高卡片）。
> 写范围：frontend：`Waveform.vue`、`StemCard.vue`、`VoiceWorkbench.vue`、`MixWorkbench.vue`、`ModelLibrary.vue`、`SubTabs.vue`(新)、`BottomActionBar.vue`(新)、`audition.ts`、`mixer-engine.ts`、`types.ts`、`mock-bridge.ts`、`ToolVoicePage.vue`、`ToolMixerPage.vue`、`ProjectDetailPage.vue`、`main.css`、`docs/UI_NOTES.md`；frontend-b：Home/Projects/NewProject/ToolSeparate/ToolTrain/Settings/ProjectSeparateStage（见其 READY 清单）。

### A. 波形拖动（Waveform + audition + 四类预览 + transport）

- **`Waveform.vue` 重写交互**：`pointerdown`（`setPointerCapture`、立即把指针移到按下位置、`preventDefault`）→ `pointermove`（rAF 节流，`data-progress`/指针跟手）→ `pointerup`（`scrub-end`）/`pointercancel`/`lostpointercapture`（`scrub-cancel`）；`cursor: grab / grabbing`、`touch-action: none`、`user-select: none`、`@click.stop`（拖源声波形不再误切换选中源）。播放指针为独立 `.waveform-head`（`data-testid="waveform-head"`，`left=progress*100%`；canvas 只画柱）。
- **事件**：`scrub-start(ratio)` / `scrub(ratio)` / `scrub-end(ratio)` / `scrub-cancel()` / `seek(ratio)`（键盘）。**可访问性**：`role="slider"`、`tabindex="0"`、`aria-label`（如「人声 波形（可拖动定位）」）、`aria-valuemin=0`、`aria-valuemax=100`、`aria-valuenow`、`aria-valuetext`（`0:03 / 0:14（42%）`）；键盘 ←/→ ±2%、PageUp/PageDown ±10%、Home→0、End→1（**预览卡 End 停末尾不播放**，见下）。
- **数据属性（自动化）**：根 `data-testid="waveform"`、`data-waveform-id`、`data-stem-id`（StemCard/Voice 源声/转换轨）、`data-track-id`（Mix 通道）、`data-kind`（`instrumental|vocals|speaker|chorus|converted|file`）、`data-progress`（0..1 三位小数）、`data-duration`（秒）、`data-playing`、`data-dragging`、`data-seekable`（可交互时 `"true"`；conv 卡加载中为 `"false"`）。
- **预览卡片（`StemCard` 分轨/转换轨、Voice 源声卡、Voice 转换轨卡）**：
  - 按下：若正在播放先 `pauseAudition()`；拖动期间只移动指针（`data-dragging="true"`、卡片 `data-playing="false"`，时间/`data-progress` 立即跟手）。
  - 松开：`playStemFrom(pid, stemId, ratio, label)`（`audition.ts` 新增 `startAuditionAt` / `playStemFrom` / `playFileFrom`；未加载则加载后从落点播放）；加载/缓存音频后从落点继续；单例 audition 语义不变。
  - 卡片根：`.stem-card` / `.source-card` / `.conv-card` 带 `data-playing`、`data-paused`、`data-stem-id`、`data-kind`；时间显示 `[data-testid="audition-time"]`（文本 `0:03 / 0:14`，位于 `.sc-meta` / `.src-dur` / `.conv-dur`；拖动中即跟手）；按钮 `aria-label` 仍为 `试听 X` / `暂停 X`（X=显示名：StemCard 音色名、源声名、转换轨音色名；真实项目源声如 `暂停 人声（已去混响/降噪）`）。
  - **键盘 End 行为（devmgr 反馈）**：`r >= 0.995` 时只暂停当前播放并把指针停在末尾（`pendingRatio` 保持 5s：`data-progress≈1`、`aria-valuenow=100`、卡片不播放、不会瞬间回到 0）；Home 仍从 0 播放（`StemCard.onWaveSeek`、Voice 源声/转换轨 `onStemSeek`）。
  - 输入：`StemCard` 与 Voice 源声/转换轨在加载成功后 `interactive=true`；`onScrubStart` 暂停、`onScrub` 更新 pending、`onScrubEnd` 调 `playStemFrom`；`pendingRatio` 在真实播放进度接近落点后让位给真实进度，否则短暂保持（1.6–1.9s）。
- **混音台（通道波形 + transport 进度条）**：
  - 通道波形：`@scrub-start` 记录 `scrub={source,ratio}`；`@scrub` 实时更新指针/时间显示；`@scrub-end` 调 `seekTo(ratio*total)`。**播放中 `data-playing` 保持 true（不暂停、不重启页面/通道），松手从落点继续播放；暂停时只移动指针、松手仍暂停**；键盘 `seek`：播放中 `seekRatio`（保持播放），暂停时 `seekTo`。
  - transport：原 `<input type=range>` 改为自绘进度条 `[data-testid="transport-progress"]`（`role=slider`、`tabindex=0`、`aria-label="播放位置（秒）"`、`aria-valuemin/max/now`、`aria-valuetext`、`data-progress`、`data-dragging`、`data-playing`；真实 pointerdown→move→up 可拖；←→ ±2% / PageUp/Down ±10% / Home / End；播放中保持播放、松手从落点继续；暂停只移指针）。
  - transport 其余：`[data-testid="transport"]`（根，`data-playing`）、`[data-testid="transport-play"]`（`aria-label="播放"`/`"暂停"`）、`[data-testid="transport-stop"]`、`[data-testid="transport-time"]`（`0:00.0`）、`[data-testid="transport-total"]`、`[data-testid="transport-playing"]`（播放中 EQ 指示）。
  - 混响尾部：短轨 Convolver 会响到 transport 结束（总时长）再随 `stop()` 停止，与后端 `n_out=total` 截断一致。

### B. 混音台「透亮度 / 干湿度」+ 声像/电平同律（前后端同配方）

- **UI**：每个非 Master 通道条新增两行：
  - 透亮度 `input[type=range][data-testid="mixer-tone-brightness"]`：`min=-12 max=12 step=0.5`，`value`=dB（默认 0），`aria-label="透亮度（dB）"`，`data-track-id`、`data-value`；显示 `[data-testid="mixer-tone-brightness-value"]`（`+6.0 dB` / `0.0 dB` / `-3.0 dB`）。
  - 干湿度 `input[type=range][data-testid="mixer-tone-wet"]`：**UI 值=百分比 0..100 整数**（`min=0 max=100 step=1`，默认 0），`aria-label="干湿度（%）"`，`data-track-id`、`data-value`（百分比）；显示 `[data-testid="mixer-tone-wet-value"]`（`40%`）；**导出 payload 的 `wet` = 百分比/100（0..1）**。
  - 重置按钮 `[data-testid="channel-reset"]`（文案「重置」，`aria-label="重置 X 音量、声像、透亮度与干湿度"`）：同时清音量 0 / 声像 0 / 透亮度 0 / 干湿度 0（`isChannelDefault` 时禁用）；Master 无音色/干湿行（提示「在各轨道调节」）。
  - 通道根：`article.channel.channel-strip` 带 `data-testid="channel"`、`data-track-id`、`data-kind`、`data-playing`（仅非静音轨发声时为 true）；Master 为 `[data-testid="channel-master"]`、`data-kind="master"`。数值/滑杆 aria 用音色名/轨名。
- **`mixer-engine.ts` DSP 链（最终实现，与 `backend/mixer.py` 逐点对齐）**：
  `BufferSource → BiquadFilter(highshelf, 3200 Hz, Q=0.7071, gain=brightnessDb) → GainNode(fader dB, 有效增益) → upmix GainNode（mono: ×0.70710678 且 channelCount=2/explicit/speakers；stereo: ×1）→ ChannelSplitter(2) → GainL(gl)/GainR(gr) → ChannelMerger(2) → dry Gain(1-wet) → master；merger → Convolver(IR, normalize=false) → wet Gain(wet) → master；master Gain(master_gain_db) → destination`。
  - **声像同律（P1，lead 裁决）**：移除 `StereoPannerNode`（其对立体声中心 −3.01 dB）；改用 `gl=min(1,√2·cos((pan+1)π/4))`、`gr=min(1,√2·sin((pan+1)π/4))`（与后端 `_pan_gains` 同式：pan=0→(1,1)、-1→(1,0)、+1→(0,1)、-0.6→(1.0,0.437)）；mono 先 ×0.7071 上混、stereo 原样；实时拖动 pan 用 `setTargetAtTime` 更新 GainL/GainR（不重启）。devmgr OfflineAudioContext 实测 mono/stereo × pan∈{0,±0.6,±1} 与后端一致。
  - **混响 IR**（`buildReverbIR(ctx)`）：总长 1.2s（含 20ms 预延迟；44.1k 时 52920 = 882 零 + 52038 噪声）；xorshift32（先推进再取噪声；左 seed `0x4D435631`、右 `0x4D435632`）；`noise = state/2147483648 - 1`；`env = exp(-6.9078*k/n)`；`fade = min(1, k/(0.005*sr))`（浮点比值）；一阶低通 `y += 0.5*(x-y)`；每声道 `sum(y²)=1` 归一化；写入 `[pre+k]`；IR 缓存按 AudioContext 复用；`ConvolverNode.normalize=false`（否则湿声电平与导出不一致）。
  - **实时**：`tracks` 的 `[gainDb, pan, brightnessDb, wet, muted, solo]` 变化 → `applyLive()` 对 `shelf.gain / gain.gain / gainL.gain / gainR.gain / dry.gain / wetGain.gain` 全部 `setTargetAtTime(…, SMOOTH=0.012)`；**不重启播放**（真实 Electron 实测播放中调滑块 `data-playing` 保持 true、进度继续；devmgr `createBufferSource` 计数不变）。
  - **导出**：`exportTracks()` 每项新增 `brightness_db`（round 0.1）与 `wet`（0..1，round 0.001），`pan` 仍 -1..1；`resetTrack` 清 4 项；`brightness` clamp [-12,12]、`wet` clamp [0,1]；旧数据/缺省 0 为恒等。
- **导出 payload 与 mock**：
  - `MixWorkbench.onExport()` 构造与后端 `export_mix` 一致的 payload，并在提交前写入 **`window.__mcLastExport = { mode:'project'|'files', payload, at }`**（`window.musicCover.api` 冻结，供 QA/诊断读取）；项目模式 `tracks[] = {stem_id, gain_db, pan, muted, brightness_db, wet}`；文件模式 `files[] = {path, gain_db, pan, muted, brightness_db, wet}`；`format`、`master_gain_db` 不变；导出入口在底栏 `[data-testid="action-primary"]`（文案 `导出混音（WAV）` / `导出混音（MP3）`）；点击后自动切到「导出」页签，完成后 `.export-result` 显示文件名/路径/相对路径/在文件夹显示/复制路径/继续调整/返回混音。
  - mock `runExport`：解析并 clamp `brightness_db`/`wet`（缺省/null/'' → 0；非数字 → 中文错误 `导出失败：音轨 X 的 brightness_db/wet 无效…`）；日志逐轨写 `音轨「X」：透亮度 +3.0 dB，干湿度 55%` + `音色处理：N 轨启用…`（0/0 时写「与旧输出一致，跳过处理」）；result 追加 mock-only `applied_tracks` / `applied_files` 回显；`rel/path/duration/format` 不变。真实后端 `export_mix` 字段/日志同口径（pipeline task-24）。

### C. 布局重做：SubTabs + BottomActionBar + 等高卡片（1280×800 / 1440×920）

- **`SubTabs.vue`（新，共享组件）**：props `{ tabs: {key,label,count?,icon?,badge?,badgeClass?,disabled?,title?,testid?}[], modelValue, ariaLabel?='子页签', variant?:'underline'|'segmented'='underline', testidPrefix? }`；emits `update:modelValue(key)`、`change(key)`；`role=tablist/tab`、`aria-selected`、roving tabindex、←→↑↓/Home/End；容器 `data-testid="subtabs"`；tab `data-testid` = `item.testid` || (`testidPrefix` ? `subtab-${prefix}-${key}` : `subtab-${key}`)；**count 显示为 `(N)`**，以 `data-subtab-count="N"` 暴露（**不再使用 `subtab-*-count` 的 data-testid**，避免与 `[data-testid^=subtab-]` 冲突）；激活态 `.active` + `aria-selected="true"`。父级用 `v-if` 只渲染激活面板：`<section class="subtab-panel" role="tabpanel" :id="'subtab-panel-'+key" :aria-labelledby="'subtab-'+key" :data-testid="'subtab-panel-'+key">`。
- **`BottomActionBar.vue`（新，共享组件）**：`Teleport to="body"` + `position: fixed; left: var(--sidebar-w); right: 0; bottom: 0; height: var(--actionbar-h)=60px; z-index:45`（**不随滚动/transform 漂移**）；实色 `#2a2a2d` + 顶部 1px 发丝线 + 轻阴影；**入场动画仅 opacity（无 translateY）**，首帧即贴视口底（消除自动化 +6px 瞬态）。props：`summary?`、`primaryLabel?`、`primaryDisabled?`、`primaryLoading?`、`primaryLoadingLabel?`、`primaryTitle?`、`primaryIcon?`、`primaryTestid?='action-primary'`、`primaryClass?`、`ariaLabel?='底部操作栏'`、`testid?='actionbar'`；emits `primary`；slots：`#summary`（左，摘要；全局类 `.ab-chip`/`.ab-chip.ok`/`.ab-chip.warn`/`.ab-chip b`/`.ab-label`/`.ab-sep`；`.ab-summary` 单行溢出省略）、`#actions` 与默认插槽（右，附加按钮，渲染在内置主按钮之前）；传 `primaryLabel` 时组件渲染主按钮 `data-testid="action-primary"`（loading 显示 spinner）；也可自行在 `#actions` 渲染主按钮并加 `data-testid="action-primary"`（不传 `primaryLabel`）。挂载时给 `<html>` 加 `has-actionbar`（计数支持多个）；`main.css`：`html.has-actionbar #app .page-wrap { padding-bottom: calc(var(--actionbar-h) + 40px) }`（内容底部留白，不被遮挡）；`html.has-actionbar .toast-host { bottom: calc(var(--actionbar-h) + 20px) }`（Toast 位于底栏上方：实测 toast.bottom=720 ≤ bar.top=740 @1280×800）。
- **`main.css` 新增布局层**：`:root { --actionbar-h:60px; --subtab-h:38px; --card-gap:12px; --page-gap:14px; --grid-gap:12px }`；`.subtab-panel`/`[role=tabpanel]`（单列 stack，一次一屏）；`.equal-grid` + `.cols-2/.cols-3/.cols-4`（`align-items: stretch` 等高、`min-width:0`、`height:100%`；≤860 两列、≤560 单列）；`.panel-toolbar`；`#app .page-wrap { gap: var(--page-gap) }`；≤1024 `--sidebar-w: 60px`（与 SidebarNav 折叠一致，底栏左边界跟随）。
- **Voice 阶段 & 工具音色（`VoiceWorkbench.vue`）**：子页签 `转换 | 模型库 (N) | 转换结果 (N)`（prefix `voice` → `subtab-voice-convert/models/results`；面板 `subtab-panel-convert/models/results`）；一次只渲染一个面板；`转换` 面板单列（源选择/上传 + 参数卡，去电音+自然预设保留；主按钮移至底栏，参数卡仅保留提示行）；`模型库` 面板内 `ModelLibrary` 全宽；`转换结果` 面板含项目结果（去电音横幅 `.de-result`、`.conv-grid`）或文件结果/历史/空态（项目无结果时等高 EmptyState + 「去转换」）。底栏摘要 chips：`源 …`、`音色 …`、`保存点 …`、`去电音 开/关`、`预设 自然（少电音）`（按需）、`提示 <blockReason>`（不可转换时）；主按钮 `转换为所选音色（N 条）` / `转换为新文件`（loading、disabled+title 同旧语义）；`#actions` 加「结果」快捷按钮（带数量 badge）。转换完成自动切到 `转换结果` 页签；**默认模型/保存点自动选择**（因模型库不再常驻挂载：模型加载/项目切换/选择失效时选 preferredModelId（`?model=`）或首个有保存点模型的 active 保存点，`pickDefaultSelection`）；`activeTab` 变化时 `scrollMainToTop()`；切换页面/项目时清理 pending/试听。
- **`ModelLibrary.vue`**：全宽等高适配：`.ml-list` 改为 `grid-template-columns: repeat(auto-fit, minmax(460px, 1fr))`（≥2 模型在 1280 为 2 列；≤900 单列），`align-items: stretch` + `.ml-model{height:100%}`；保留全部功能/文案/aria（导入、试听、设为当前、删除、保存点单选框 `.ml-cp.selected`、空态、工具栏）。
- **Mix 阶段 & 工具混音台（`MixWorkbench.vue`）**：子页签 `混音 (N) | 导出`（prefix `mixer` → `subtab-mixer-mix/export`；面板 `subtab-panel-mix/export`）；上方保留互斥/加载/错误提示（全宽）。`混音` 面板：**通道条全宽等高**（`.channels` 占满内容宽；`.channel{flex:1 1 150px; min-width:150px; max-width:270px}`、Master `min-width:136px; max-width:190px`；5 轨+Master → 6 条等高 461px、`scrollWidth=clientWidth=1018` 无需横向滚动；通道内新增透亮度/干湿度行、`.ch-name` 2 行、`.ch-sub` 2 行、`.ch-wave` 内 `Waveform` 可拖动、`.ch-reset`）。`导出` 面板：`.equal-grid.cols-2` 两卡等高——左「导出设置」（格式 WAV/MP3 单选、参与导出/主音量/时长/保存位置统计、独奏/加载失败提示、默认静音轨提示、音色处理说明、`JobProgress`、可导出提示），右「导出结果」（`.export-result`：完成态/路径/复制/在文件夹显示/继续调整/返回混音；空态 `.export-empty` 占位 + 操作提示；`.tips-list`）；导出自动切到导出页签并显示结果。底栏：`#summary` 内嵌 transport 条（`[data-testid=transport]` 播放/停止/时间/进度条/播放 EQ/独奏 chip/发声计数），`#actions`「导出面板/混音面板」切换按钮，主按钮 `导出混音（WAV/MP3）`（`canExport` 禁用 + title 说明原因；loading `正在导出…`）；无音轨时显示 EmptyState 且不渲染底栏。
- **`ProjectDetailPage.vue`**：头部/阶段条/进度保持；去除标题行重复「已导出」胶囊（阶段胶囊已显示，QA P2）；`.pd-stage` 加 `data-testid="stage-content"`；各阶段组件自带子页签+底栏（分离阶段=frontend-b `ProjectSeparateStage`；音色=VoiceWorkbench；混音=MixWorkbench）；`page-wrap` 底部留白由全局 `has-actionbar` 处理。
- **工具页**：`ToolVoicePage` 仅 PageHeader + VoiceWorkbench + 提示卡（全宽、无左右列）；`ToolMixerPage` 保留空态 DropZone / `.tm-bar`（添加/清空/文件名）+ MixWorkbench（文件模式）+ 页脚；`data-testid="page-tool-voice"` / `page-tool-mixer`；空态无底栏，加载音轨后出现底栏。
- **frontend-b 页面（7 文件，同套组件）**：Home 四分区全宽（`home-stats` 4 等宽卡 / `home-recent` / `home-tools` / `home-tasks`）；Projects（`projects-summary`/`projects-grid` 等高网格）；NewProject（`new-upload`/`new-settings` 单列 + 底栏「创建项目并开始分离」）；Settings（`settings-engines` 2×2 等高 + `settings-deps/data/about/advanced`，无底栏）；ToolSeparate/ProjectSeparateStage（`subtab-separate-settings/results`、`separate-options`/`separate-results`/`tool-separate-*` + 底栏「开始/重新分离」）；ToolTrain（`subtab-train-settings/models`、`train-sources`/`train-models` + 底栏「开始训练」）；Home/Projects/Settings 无底栏。`ProjectSeparateStage` 内 StemCard 波形可拖动（本次已接通）。

### D. 版本 / mock / 其它

- 版本 0.2.2：`web/package.json`、`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App.vue` splash/无桥接说明、`mock-bridge` `state.version`/`ping`/`versions.app` 均 0.2.2（根/backend/electron 由 infra 同步）。
- mock 保留 v0.2.1 hooks；`?delectric`/`?legacy` 仍可用；新增导出 payload 回显与日志（见 B）。
- 未改 `electron/`、`backend/`、`scripts/`、root `package.json`；未改 frontend-b 的文件。

### E. 测试记录（v0.2.2）

- **Mock 浏览器 E2E（`/tmp/mc-e2e-v22.mjs`，最终 22:14 dist + `dist-mock`）**：**165 断言全 PASS、零 JS 错误**（真实 CDP `Input.dispatchMouseEvent` 鼠标事件）：
  - A. Voice 项目：3 页签仅渲染激活面板、`(N)` 计数、`data-subtab-count`；底栏 fixed（1280→bottom=800/left=212/h=60；1440→920）、`has-actionbar`、无横向溢出；**源声拖动**（0.25→0.65：拖动中 `data-progress=0.65`/`data-dragging=true`/卡片暂停；松开 playing=true、进度从 0.65 续播、按钮变 `暂停 人声`、时间 `2:11 / 3:06`、选中态未丢）；键盘 → +6%、**End→`data-progress=1`/`aria-valuenow=100`/不播放/时间 `3:06 / 3:06`**、Home→从 0 播放；模型库 2 列等高（283/283）；转换轨拖动（0.3→0.6）→松开续播、单例仅 1 卡播放；1440 布局。
  - B. 分离阶段：`subtab-separate-results` + 底栏；StemCard 伴奏波形 0.2→0.55 → 松开 playing、`data-progress≈0.61`、`暂停 伴奏`、`0:08 / 0:14`。
  - C. Mix 项目：5 通道（4 轨+Master）、`data-testid=channel`×4+`channel-master`、等高 461、全宽无滚动；透亮度/干湿度默认/范围/aria/数值/重置（0/0/0/0）；播放中调滑块不重启（progress 0.052→0.118）；transport 拖动（playing 保持 true、落点 0.62、松手续播、之后继续推进）；暂停时 drag 仅移指针（停在 0.48 仍暂停）；通道波形暂停/播放中拖动（播放中保持 true、落点 0.7/0.55 续播）；**导出**：`window.__mcLastExport` payload（`brightness_db=3, wet=0.55` / `-3, 0.25`）、任务 `applied_tracks` 回显、日志含 `透亮度 +3.0 dB，干湿度 55%`、自动切导出页签、`.export-result`；Toast 不压底栏（720≤740）；1440 无溢出。
  - D. 工具：音色（摘要 `源 新歌 / 音色 星野 · 温柔女声 / 保存点 第 60 轮 · step 1200 / 去电音 开`、`转换为新文件` → 自动切结果页签 `(1)`、结果卡音色名、1440）；混音台（空态无底栏 → 选文件后底栏；导出 `files` payload `brightness_db=4, wet=0.3`、`applied_files`、日志；1440）。
  - E. 其它：首页 4 等宽卡/无底栏；项目/新建/分离台/训练/设置 1280 无横向溢出；新建/分离/训练 底栏 fixed；分离/训练子页签存在；首页 1440 无溢出。
  - 截图：`/tmp/mc-shots/v22-01..18-*.png`（Voice tabs/拖动/模型库/结果、StemCard、Mixer 默认/滑块/播放/transport/导出/Toast/1440、工具、首页/各页）。
- **真实 Electron 自测（最终 22:14 dist，真实后端 0.2.2，隔离 workspace 副本中真实项目「庐州月」5 轨：伴奏 / 人声（已去混响/降噪）/ test01 / Naiteiy_tain_mic / Naiteiy_music_train）**：**41 断言全 PASS** —— Voice 子页签/底栏(bottom=800,left=212,h=60)/源声拖动(0.65→播 2:46/4:16)/转换轨拖动(0.6→播 2:33/4:15)/单例/模型库 3 模型网格；Mix 6 通道等高 461、`sw=cw=1018` 无横向滚动、底栏 transport、透亮度/干湿度滑块(默认/范围/数值)、播放中调滑块不重启、transport 拖动(playing 保持 true、落点 0.62 续播)、通道波形暂停/播放拖动、重置 4 项、导出页签与底栏主按钮；无 JS 错误。截图 `/tmp/mc-fe-electron-shots-v22/fe-v22-01..06-*.png`（`fe-v22-04-mixer-5tracks.png` 5 轨+Master 全宽；`fe-v22-01-voice-source-drag.png`；`fe-v22-05-mixer-playing-tone.png` 透亮度 +6/干湿度 40% + 播放中；`fe-v22-06-mixer-export-tab.png`；`fe-v22-02/03`）。
- **外部验证**：devmgr 用 OfflineAudioContext 逐值验证 pan 同律（mono/stereo × pan）与 IR/shelf/干湿/链序/applyLive/exportTracks ✓，并独立真实 Electron E2E 通过；pipeline 后端 13/13、QA DSP 8/8 通过；frontend-b 真实 Electron 自测 122/125（3 项为 `ab-in` +6px 瞬态，本最终版已改 opacity-only 消除）；QA 将按最终 `index-BDvP9WaT.js` 重跑 layout/interact 并重拍截图。
- **`docs/MIXER_DSP.md`**（pipeline）含前后端同配方与 JS 参考实现；本实现 IR/高架/干湿/链序与之逐条对齐；按 lead 裁决的差异：声像用 splitter+GainL/R+merger + mono×0.7071（替代 StereoPanner），与后端 `_pan_gains`/ffmpeg 上混逐值一致。

### F. v0.2.2 选择器 / 文案速查（QA & 自动化）

- 子页签：`[data-testid=subtabs]`、`[data-testid=subtab-<key>]`（`aria-selected=true`+`.active`）；`[data-testid=subtab-panel-<key>]`（仅激活在 DOM）；count 用 `[data-subtab-count]` 或页签 innerText 的 `(N)`。键：Voice `subtab-voice-convert|models|results`；Mix `subtab-mixer-mix|export`；Separate `subtab-separate-settings|results`；Train `subtab-train-settings|models`。**用 `[role=tab]` 计页签数；不要用 `[data-testid^=subtab-]`（会同时命中 `subtab-panel-*`）**。
- 底栏：`[data-testid=actionbar]`（fixed，bottom=innerHeight，h=60，left=212）、`[data-testid=actionbar-summary]`、`[data-testid=action-primary]`；`<html class="has-actionbar">`；Toast `.toast-host` bottom=80（1280×800）。
- 波形：`[data-testid=waveform]`（`role=slider`、`data-progress`、`data-dragging`、`data-playing`、`data-seekable`、`data-duration`、`data-stem-id`/`data-track-id`/`data-kind`、`aria-valuenow`/`aria-valuetext`）、`[data-testid=waveform-head]`、`[data-testid=audition-time]`；卡片根 `.stem-card`/`.source-card`/`.conv-card` 的 `data-playing`/`data-paused`/`data-stem-id`/`data-kind`；播放按钮 `aria-label`：`试听 X`/`暂停 X`（StemCard 内按钮；源声 `.play-btn`）。
- 混音：`[data-testid=channel]`（`data-track-id`/`data-kind`/`data-playing`）、`[data-testid=channel-master]`；`input[data-testid=mixer-tone-brightness]`（`aria-label="透亮度（dB）"`，`data-track-id`/`data-value`）、`input[data-testid=mixer-tone-wet]`（`aria-label="干湿度（%）"`，UI 0..100）；数值 `[data-testid=mixer-tone-brightness-value]` / `[data-testid=mixer-tone-wet-value]`；`[data-testid=channel-reset]`；transport：`[data-testid=transport]`（`data-playing`）、`transport-play`、`transport-stop`、`transport-time`、`transport-total`、`transport-progress`（`data-progress`/`data-dragging`/`data-playing`、`aria-valuenow` 秒）、`transport-playing`；导出：`window.__mcLastExport`、`.export-result`、`.export-empty`、`.format-opt`；日志 `音轨「X」：透亮度 ±x dB，干湿度 n%`、`音色处理：…`；mock result `applied_tracks`/`applied_files`。
- frontend-b testid：`home-stats/recent/tools/tasks`、`projects-summary/grid`、`new-upload/settings`、`settings-engines/deps/data/about/advanced`（`data-engine`）、`tool-separate-source/options/results`、`separate-recent`、`project-separate-stage`、`separate-options/results`、`train-sources/models`；旧 `.stat-grid/.tool-grid/.project-grid/.engine-grid`、`.ml-list/.ml-model/.ml-cp.selected`、`.ch-name/.ch-sub`、`.rc-list`、`.de-result`、`aria-label="去电音修复（S/SH 电音，实验性）"`、`自然（少电音）`、`重置`、`#app-main` 等全部保留。
- 版本/图标：`.sb-ver`=`v0.2.2`；`brand-icon.svg`/`favicon.svg` 同 v0.2.1。

### G. 已知事项 / 限制（v0.2.2）

- 混音通道/transport 拖动采用「播放中保持播放、松手时一次性 seek 到落点」（拖动中音频仍按旧位置播放、指针/时间/进度跟手），避免拖动时反复重建音频节点造成卡顿；断言以松手后 `data-playing=true` 且 `data-progress ≈ 落点` 继续推进为准。暂停时松手位置停留落点且仍暂停。
- 预览卡键盘 `End` 为「停末尾」语义（不触发瞬间播放重置）；鼠标拖到最右端松开仍按正常松开逻辑从落点播放（会立刻播完回到 0）。
- 预览与导出 DSP 现为同配方（高架 3200Hz/Q0.7071、1.2s 确定性 IR/20ms 预延迟/归一化、干湿线性、声像 `_pan_gains`+mono×0.7071、短轨尾部按总时长截断）；Web Audio float32 与后端 float64 有 ~1e-7 级数值差，属容差；主观音色仍取决于模型/素材（见 `docs/DE_ELECTRIC.md`）。
- 无底栏页面（首页/项目列表/设置）不设置 `has-actionbar`；`page-wrap` 底部留白与 Toast 抬高仅在底栏存在时生效。切页签会把 `#app-main` 滚回顶部；同页内不同子页签内容高度不同属自然滚动，底栏位置不变。
- 工具混音台空态不显示底栏；添加音轨后出现；全部移除后回到空态。
- QA P2「06-project-mixer 头部两次已导出」已修（去重；阶段胶囊保留）；QA 截屏空白帧为 headless 时序，非产品问题。

---

## v0.2.1 增量（音色命名 · 去电音 · 极简图标 · 版本 0.2.1）

> 对应 `docs/CONTRACT_V2.md`（v0.2.1：§5/§6.6/§6.7）、`docs/DE_ELECTRIC.md`；用户反馈：① 混音台/项目/工具里的 converted 轨主标题显示**音色名**；② 增加**去电音修复**（S/SH 电音，实验性，默认开）+「自然（少电音）」预设；③ 新极简图标；④ 版本 0.2.1。

### A. 音色命名（converted 轨主标题 = 音色名）

- **Helpers（`src/lib/derived.ts`）**：`convertedToneName(stem)` = `model_label` 优先，否则 `label`，并去掉旧式 `… → ` 前缀（取最后一个 `→` 之后）；再回退 `model_id` / `'转换轨'`；`convertedCheckpointName(stem, state)` = 保存点 label（按 `model_id/checkpoint_id` 查）；`stemDisplayName(stem)`。
- **展示位置统一**：
  - 混音通道条（`mix-inputs.ts` → `MixWorkbench`）：`label` = 音色名；`subtitle` = `由「源人声」转换 · 保存点`；M/S/试听/推子/声像/删除/波形 `aria-label` 与确认弹窗均用音色名；互斥提示中的“较早转换版本”列表也用音色名；通道 `.ch-name` 允许 2 行、`overflow-wrap:anywhere`，`.ch-sub` 2 行显示来源+保存点；**通道条弹性宽度**（`flex:1 1 122px`、Master 108–128px、导出列 270px）→ 1280×800 下 5 轨（伴奏+人声+3 音色）+ Master 全部完整可见且无需横向滚动。
  - 项目分离阶段 `StemCard`：converted 标题=音色名；子标题 `由「源」转换 · 保存点`；源人声卡片“已生成 N 个转换版本：音色1、音色2”；删除确认/Toast/试听名均用音色名。
  - 项目音色阶段 `VoiceWorkbench`：转换结果卡 `.conv-label`=音色名（2 行）、子标题=来源+保存点；源人声已转换 chips `→ 音色名`（替代旧 `→ model_label`）；试听/删除 aria-label 用音色名。
  - 独立音色转换（`VoiceWorkbench` file 模式）：`convert_file` 结果 `label`=音色名；当前结果卡主标题=音色名、副标题 `由「源文件」转换 · 保存点`；历史列表主标题=音色名 + 来源/保存点副行；`ConvertFileResult` 扩展 `source_name/model_label/checkpoint_label/de_electric/de_electric_segments/de_electric_error` 并持久化到 `mc.v02.toolVoice.results`；旧持久化结果（如 `新歌 → test01`）经 `resultTitle()` 剥离箭头显示 `test01`。
- **旧数据兼容**：真实旧 workspace（`label: "人声（已去混响/降噪） → test01"`, `model_label: "test01"`）与更旧的无 `model_label` 数据（`?legacy=1` mock）均显示 `test01 / Naiteiy_tain_mic / Naiteiy_music_train` 等音色名，不显示箭头长前缀；T18 之后新转换的 `label/model_label` 直接为音色名。

### B. 去电音修复（S/SH 电音，实验性）+「自然（少电音）」预设

- **位置**：`VoiceWorkbench`（项目详情「音色」阶段与独立「音色转换」共用）参数卡内，模型/源选择下方。
- **复选框**：`aria-label="去电音修复（S/SH 电音，实验性）"`，**默认勾选**；选中显示 badge「已开启 · 默认」，关闭显示「已关闭（A/B 对比）」；`resetParams()` 恢复默认同时重新勾选。提交时 `convert` / `convert_file` 均带 `de_electric: true|false`。
- **文案（引用 DE_ELECTRIC）**：只修复长 **S/SH** 擦音的高频“电音”——用原始输入真实气声替换转换输出该片段高频，其余保持 RVC 输出、时长不变；**模型与训练素材质量仍是第一因素**；可取消勾选做 A/B；失败保留原始结果并提示；指向 `docs/DE_ELECTRIC.md`。
- **「自然（少电音）」预设**：参数卡头部按钮（`leaf` 图标）；点击设置 `protect=0.5、index_rate=0.5、f0=rmvpe、pitch=0`（原调），可继续手动微调；命中参数时按钮高亮（`.btn-primary`）并显示 `.preset-note` 说明（提示可关闭去电音做 A/B、或继续降 index_rate/提 protect）。
- **结果与日志**：
  - 项目模式：`convert` 结果 `{de_electric, de_electric_segments, de_electric_error?}`；结果区 `.de-result` 横幅显示：`已修复 N 个 S/SH 电音片段` / `未检测到需要修复的长 S/SH 片段（模型与素材质量仍是第一因素）` / `已关闭（A/B 对比）`（`.off`）/ 失败 `.warn`：`未能完成，已保留原始转换结果（error）`；Toast 同样按开/关/0 段/失败（warning）区分。
  - 文件模式：当前结果卡 `.de-line`（正常/`.off`/`.warn`）+ Toast；历史行 badge：`去电音 N 段` / `去电音关` / `去电音失败 · 已回退`，并在副行显示错误原因；持久化。
  - 日志：后端/ mock 均写入 `去电音修复：已修复 N 个 S/SH 电音片段…` / `未检测到长 S/SH 片段` / `去电音修复：关闭（A/B 对比）` / `WARNING 去电音修复失败，已保留转换结果：…`。
  - 失败回退：转换任务仍成功、转换轨/结果保留并高亮；`de_electric=false` + `de_electric_error`；UI warning + toast，不阻断。
- **字段对齐**：后端 T18 返回 `de_electric`（bool）、`de_electric_segments`（int）、`de_electric_error`（str，失败时），`convert_file` 还返回 `label`（音色名）/`model_label`；前端兼容缺省（无字段时视为未启用，不显示去电信息）。
- **Mock**：`runConvert` / `runConvertFile` 支持 `de_electric`，结果含 `de_electric/de_electric_segments/de_electric_error` 与仅 mock 的 `applied_params`（便于 E2E 校验参数确实传入）；URL hooks：`?delectric=ok`（默认，模拟修复段数）、`?delectric=none`（0 段）、`?delectric=fail`（失败回退）；`?legacy=1`（旧 label 种子）。

### C. 极简新图标 / 版本 0.2.1

- `web/public/brand-icon.svg`（616 B，仅符号版：5 根圆角竖条、中间 Logic 蓝、透明底；顶栏/侧栏/登录页 `BrandMark` 以 `./brand-icon.svg` 引用）；`web/public/favicon.svg`（1,014 B，squircle+符号同款）；`BrandMark` 内联回退也改为同款极简 5 竖条（石墨 squircle + 4 银白 + 中间蓝），无渐变/圆环/星芒/投影。
- 版本：`web/package.json` = `0.2.1`；`store.ts` 回退、`SidebarNav`/`SettingsPage` 回退、`App` splash/无桥接说明、`mock-bridge` 的 `state.version`/`ping`/`versions.app` 均 0.2.1；侧栏/设置/关于显示 v0.2.1（真实后端 0.2.1 已核对）。
- `BrandMark` 顶栏视觉：新图标为无底 5 竖条符号，深色 46px 顶栏上更干净（infra 提供）；如需带 squircle 底可换 `build/icon.svg`（当前保持符号版）。

### D. v0.2.1 测试记录

- **Mock E2E（新增 2 套，共 82 断言全 PASS、零 JS 错误）**：
  - `/tmp/mc-e2e-v21-project.mjs`（54）：分离/音色/混音标题=音色名、子标题来源+保存点、旧数据 `?legacy=1`（无 model_label 也剥箭头）、去电音默认开/结果段数/日志、自然预设参数实际传入 `convert`、A/B 关闭传 `de_electric:false`、导入第三模型后 3 音色并存且通道可辨/完整显示/aria-label 可区分、按音色名独奏试听、`?delectric=fail` 失败回退（toast+结果区 warn+日志 WARNING+结果保留）、`?delectric=none`（0 段说明）。
  - `/tmp/mc-e2e-v21-tools.mjs`（28）：独立音色转换标题=音色名+来源副标题、去电音默认开/段数/结果卡/历史 badge、自然预设、A/B 关闭、旧持久化结果 `新歌 → test01` 回退 `test01`、`?delectric=fail` 失败回退、v0.2.1 版本、新图标、其余工具/设置冒烟。
- **真实 Electron 只读冒烟（`/tmp/mc-electron-v21.js`，隔离 workspace 副本，真实后端 0.2.1，真实项目「庐州月」3 音色）**：**40 断言全 PASS** —— 混音通道 `伴奏 / 人声（已去混响/降噪）/ test01 / Naiteiy_tain_mic / Naiteiy_music_train / Master`；三个音色标题 2 行内完整显示；5 轨+Master 在 1280×800 完整可见、无横向滚动（`channelsW=740, scrollW=738, masterRight=975 ≤ chRight=976`）；子标题 `由「人声（已去混响/降噪）」转换 · 第 2 轮 · step 12 / nnaiteiy_mic / naiteiy_best`；音色阶段结果卡标题=三个音色名；去电音默认开、预设（.75/.33 → .5/.5/rmvpe/0）、A/B 勾选切换；版本 v0.2.1、新图标、设置 4 引擎卡；无 JS/CSP 错误。截图：`/tmp/mc-fe-electron-shots-v21/fe-v21-01-mixer-tone-titles.png`、`fe-v21-02-voice-de-electric.png`。
- **QA**：v0.2.1 真实 flow 首跑 55/56（唯一 FAIL 为 QA 断言误设 12s 素材须 segments>0；后端 15s 素材实测 segments=1，非产品问题）；de_electric 默认开/预设/A-B/convert+convert_file/结果 badge/通道标题=test01/旧标签回退/0 JS error 均通过；QA 将按最终 dist `C8uay1ls` 重跑+重拍。
- **devmgr**：既有核验通过（音色名/旧数据回退/预设/以 `/bin/false` 注入失败 → toast/结果卡/badge 回退）；指出 22:50 包内 `Ca3uuUQY` 已过期，须按 `C8uay1ls` 重打。
- **v0.2.0 回归**：本次增量只改展示与转换参数；v0.2.0 的 294 断言覆盖的功能路径（新建/分离/转换/混音导出/工具/设置/场景）未改结构；v0.2.1 E2E 已覆盖其关键路径（导入模型、转换、通道条、试听、A/B、设置、版本、图标）。

### E. v0.2.1 新增选择器/文案（QA 速查）

- 去电音复选框：`.de-toggle input`（`aria-label="去电音修复（S/SH 电音，实验性）"`，默认 checked）；badge `.de-toggle .badge-accent`（已开启 · 默认）/ `.badge-neutral`（已关闭（A/B 对比））；提示 `.de-desc`。
- 预设按钮：文案含 `自然（少电音）`（`.btn-primary` 表示已应用）；说明 `.preset-note`；输入 `#vw-pitch/#vw-index/#vw-protect/#vw-f0`。
- 项目结果横幅：`.de-result`（`.warn` 失败 / `.off` 关闭）；文件结果卡：`.de-line`（`.warn`/`.off`）；历史 badge 文案：`去电音 N 段` / `去电音关` / `去电音失败 · 已回退`。
- 混音通道：`.channel-strip .ch-name`（音色名，2 行）、`.ch-sub`（`由「…」转换 · <保存点>`）；M/S/试听/推子/声像 `aria-label` 使用音色名（`静音 test01`/`取消静音 星野 · 温柔女声`/`独奏试听 Naiteiy_tain_mic`/`Naiteiy_music_train 音量（dB）` 等；具体为 `静音` 或 `取消静音` 取决于默认静音状态）；通道顺序：`伴奏`、`人声…`、音色轨（按 `created_at`，**不要写死音色顺序**）、`Master`。
- 版本/图标：`.sb-ver` = `v0.2.1`；`.tb-brand .brand-img` src `./brand-icon.svg`；设置关于 `v0.2.1`。

---

## 1. 交付概览

- **Electron 桌面应用**（Vue 3 + Vite + TS，hash 路由，零运行时第三方依赖；由 `window.musicCover` preload 桥接驱动，无 pywebview 残留）。
- **信息架构**：首页仪表盘 / 项目列表 / 新建项目 / 项目详情（分离→音色→混音三阶段）/ 4 个独立工具（分离台、音色转换、人声训练、混音台）/ 设置；mac 原生红绿灯留白 + 自绘 46px Logic 控制栏；Windows/Linux 自绘窗口按钮。
- **Logic Pro 视觉体系**（用户改版要求，`CONTRACT_V2.md` §6）：中性深灰 + 单一 Logic 蓝 `#4DA3FF`、扁平面板、1px 发丝线、6–10px 小圆角、系统字体、最小字号 11px、无渐变/毛玻璃/发光/装饰缩放；混音台为 Logic 通道条（竖直推子 + 电平条 + M/S + Pan + Master）。
- **新需求（§6.5）**：导入自己的 RVC 模型（`.pth` 多选 + `.index` 可选 + 参考音频可选；三入口：训练模型库 / 独立音色转换 / 项目音色阶段；`ModelLibrary` 共享入口 + `ImportModelModal`；`submit("import_model")`；有参考音频时自动生成保存点试听；同名拒绝；可删除/试听/设为当前/转换）。
- **测试证据**：Mock 浏览器 E2E **294 断言全过**（4 套脚本，零 JS 错误）；真实 Electron 只读冒烟 **59 断言全过**（真实后端/真实音频/7 路由/1280×800/字号/缩放）；QA 独立实测 probe 101/101、display 159/162（唯一真实项 `.pd-cover-fmt` 8.5px 已修复为 11px）；infra 最终包 7 路由 + 无 Python 首启 13/13。
- 截图：Mock 视觉/流程 `docs/screenshots/`（QA 重拍 01–18）；本机自测 `/tmp/mc-shots/`、Electron 只读冒烟 `/tmp/mc-fe-electron-shots/`（`window.png` 等）。

---

## 2. 技术栈 / 构建 / 目录

- **Vue 3.5 + Vite 6 + TypeScript（strict）**；`bun run build` = `vue-tsc --noEmit && vite build` → `web/dist`；`bun run build:mock` → `web/dist-mock`（仅 `dev.html` 入口，生产包不引用 mock）。
- **bun 管理依赖**（`web/bun.lock`；`npm run install:web` = `bun install --frozen-lockfile`，`npm run build:web` = `cd web && bun run build`）；`web/package.json` version `0.2.0`；根 `package.json` 的 `electron:dev`/打包脚本由 infra 维护。
- 生产 `web/index.html`：CSP meta（含 `file:` 以便 Electron `file://` 加载本地 assets；仍禁止远程脚本/连接）、`viewport 1.0`、`color-scheme: dark`、`title MusicCover Studio`；`html/body` 底色 `#1C1C1E` 与 Electron `backgroundColor` 一致（防白闪）。
- `web/mock-bridge.ts`：浏览器 Mock 桥接（仅 `dev.html`/`dev-main.ts` 引用；生产构建中 `__MOCK_MODE__=false`，`dist` 内 grep `installMockBridge/__MUSICCOVER_MOCK__/mock-bridge/MusicCover mock/p_demo_*` 均为 0）。

```
web/
├── index.html / dev.html / mock-bridge.ts / env.d.ts / vite.config.ts / package.json / bun.lock
├── public/{brand-icon.svg, favicon.svg}
└── src/
    ├── main.ts（生产入口，只接 window.musicCover）/ dev-main.ts（?scenario=... → 安装 mock 后加载应用）
    ├── App.vue（启动/无桥接/就绪壳体 + 路由容器 + Toast/Confirm；页面同步挂载，不做 Transition out-in）
    ├── styles/main.css（Logic 设计系统：tokens / 卡片 / 按钮 / 表单 / 滑杆 / 徽标 / 进度 / 空态 / 弹窗 / Toast / 动效）
    ├── lib/
    │   ├── router.ts（hash 路由解析/构造：home|projects|project-new|project-detail|tool-{separate,voice,train,mixer}|settings|not-found）
    │   ├── bridge.ts（window.musicCover 调用封装、超时、错误中文化、waitForBridge 快速无桥接降级）
    │   ├── store.ts（app/setup 响应式、bootApp、runtime_info、refreshState、路由同步、syncActiveProject 过滤 ephemeral、runSetup 轮询）
    │   ├── derived.ts（UVR/RVC/多人声就绪与阻断、依赖、项目阶段/进度、保存点/模型工具）
    │   ├── job-center.ts（全局任务中心：1.5s/3s 轮询、未认领完成 toast + 刷新、展开日志、运行计数）
    │   ├── use-task-runner.ts（提交+轮询+后台降频+resume+claim/bump+autoRefreshMs/onDone）
    │   ├── audio.ts / audition.ts / mixer-engine.ts / use-stem-payloads.ts / mix-inputs.ts（Web Audio 试听与多轨引擎）
    │   ├── uploader.ts（pick_files(kind) 原生选择 + 拖拽 save_upload）/ importer.ts / tool-session.ts（localStorage 会话）
    │   ├── format.ts / errors.ts / confirm.ts / toast.ts / icons.ts / types.ts
    ├── components/（TopBar, SidebarNav, BrandMark, PageHeader, DropZone, ProjectCard, StemCard, Waveform, JobProgress,
    │               TaskList, SystemBanner, RuntimeSetupCard, SeparateOptions, ModelLibrary, ImportModelModal,
    │               VoiceWorkbench, MixWorkbench, ProjectSeparateStage, EmptyState, ToastHost, ConfirmDialog, AppIcon）
    └── pages/（HomePage, ProjectsPage, NewProjectPage, ProjectDetailPage, ToolSeparatePage, ToolVoicePage,
                ToolTrainPage, ToolMixerPage, SettingsPage）
```

---

## 3. Logic Pro 设计系统与清晰度（V2-23/24 对照）

### 3.1 Tokens（`src/styles/main.css`）

- 表面：`--bg #1C1C1E`、`--surface #232326`、`--surface-2 #2A2A2D`、`--surface-3 #303034`、分隔/描边 `#3A3A3D`（hover `#4A4A4E`）。
- 文字：`#EDEDED` / `#C7C7CC` / `#98989D` / `#6E6E73`。
- 强调：`--accent #4DA3FF`（hover `#6AB4FF`）、成功 `#4CD964`、警告 `#FFB300`、错误 `#FF453A`；`--accent-grad` 定义为**纯色** `#4da3ff`（兼容旧变量名，但任何按钮/背景都不再渐变）；音轨类型色仅用蓝/灰/绿/琥珀 `KIND_META`。
- 圆角：卡片/面板 8–10px，按钮 6–7px，徽标 5px；`--shadow: none`；`--topbar-h: 46px`；`--sidebar-w: 212px`（≤1120 → 190，≤1024 → 60 图标栏）。
- 字体：`-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Hiragino Sans GB", "Helvetica Neue", "Segoe UI", "Microsoft YaHei", sans-serif`；等宽 `"SF Mono", ui-monospace, Menlo, Consolas`；`body { font-size: 13px; line-height: 1.5; font-variant-numeric: tabular-nums }`。
- 字号：正文 12.5–14px；辅助/标签 **最小 11px**（全站已无 8.5/9/10/10.5px）；页面标题 22–26px（首页 24、新建/详情 20–21、面板标题 14–16）；按钮 12.5–13px；行高 1.35–1.6。

### 3.2 清晰度与禁用项（grep 统计 · `web/src` + `mock-bridge.ts`）

| 检查项 | 结果 |
| --- | --- |
| `-webkit-font-smoothing: antialiased` / `text-rendering: optimizeLegibility` | **0** |
| `backdrop-filter` / `-webkit-backdrop-filter` | **0** |
| `radial-gradient` / `conic-gradient` | **0** |
| `linear-gradient` | **2**（均为功能性滑块填充：`main.css:666` 横向 range、`MixWorkbench.vue:1309` 竖直 fader；见下） |
| 旧紫/青配色（`#8b7dff` / `#22d3ee` / `#a5b4fc` / `#60a5fa` 等） | **0** |
| `transform: scale()` 装饰 | **0**；仅 `MixWorkbench` 播放中等化条 `scaleY(0.45↔1)`（功能性动效，非文字节点） |
| `transform` 其余出现 | 仅 spinner `rotate(360deg)`、页面/弹窗/Toast 入场 `translateY(4–6px)`（≤160ms）、`text-transform: uppercase` 文本属性 |
| `filter` / `drop-shadow` / `text-shadow` / `will-change` | **0** |
| `< 11px` 字号 | **0**（QA 报的 `.pd-cover-fmt` 8.5px 已改为 11px） |
| `pywebview` | **0**（含注释） |
| 生产 dist 中 mock 标记 | **0** |

说明：唯一两处 `linear-gradient` 仅用于 `input[type=range]` 的“已填充轨道”着色（`--fill` 百分比，随值变化），不是装饰背景/按钮底色；`eq` 竖条 `scaleY` 仅播放中指示动画。根节点/文字祖先无 `transform`/`zoom`/`filter`/`backdrop-filter`/`will-change`；页面适配不依赖 `zoom`/`scale`。

### 3.3 顶栏 / 侧栏 / 图标

- **TopBar**：固定 46px、实色 `#2A2A2D`、底 1px `#3A3A3D`、`-webkit-app-region: drag`（交互元素 `no-drag`）。mac：78px 红绿灯留白（`trafficLightPosition {x:16,y:20}`，mock/浏览器显示装饰红绿灯）；非 mac 无留白、显示自绘最小化/最大化（还原）/关闭。左：新 graphite `BrandMark`（`./brand-icon.svg`，13.5px 名称 + 11px 灰色 Studio，无渐变字）+ 面包屑（12px，当前项白色）。右：`新建项目` 蓝色小按钮（仅首页/项目页/新建页显示）、任务中心按钮（运行中蓝色数字角标、空闲小灰点；点击弹 420px 实色任务面板，可刷新/关闭/点任务展开日志）、引擎状态胶囊（绿/黄/红点 + 一句状态 → 设置）、非 mac 窗口控制细线图标。
- **SidebarNav**：`#232326` + 右侧 1px 线；分组 工作区（首页/项目+项目数）、工具（分离台/音色转换/人声训练+模型数/混音台）+「N 个临时工具项目」提示；底部：设置、运行环境状态卡（绿/黄/红点 + 主副文案）、版本 `v0.2.0`、演示 pill；选中态 `#303034` + 左 2px 蓝条；≤1024 收成 60px 图标栏（title 提示）。
- **图标**：`AppIcon` 统一 1.5–2.2px 细线 stroke 内联 SVG（`icons.ts`，新增 home/projects/minimize/maximize/restore/folderPlus/eraser/terminal/zap/briefcase/fileAudio/history/bell/list/edit/search/plug/cpu 等）；品牌 mark 用 infra 生成的 graphite 图标（`BrandMark` `<img src="./brand-icon.svg">` + 内联石墨回退）。

### 3.4 首页与通用页面

- **首页**：无渐变 hero；标题（24px）+ 新建项目/快速分离 + 本地处理提示 + 细线分隔；4 个扁平状态卡（项目 / RVC 模型 / 引擎就绪 x/3 / 任务）；最近项目网格（ProjectCard 扁平封面 + 阶段徽标 + 4 步进度点）；独立工具 4 卡 + 最近任务 5 条。首次运行（`python_found:false`）显示 `RuntimeSetupCard onboarding`；后端异常显示错误卡 + 重试；无项目空态；无桥接时显示启动说明页（见 §4）。
- **项目/新建/详情/工具/设置**：均为「面板式」布局（左/上阶段与设置 + 右/下结果或预览），分组小标题 11px 大写灰字、发丝分隔线、紧凑工具栏；卡片扁平淡边框；动效仅颜色/亮度 120–160ms 与 ≤6px 入场位移。
- **混音台**（§6.4）：见 §6.3。

---

## 4. 应用壳体与启动流程

- **启动状态机**（`store.bootApp`）：`connecting`（BrandMark + “正在连接桌面桥接与本地后端…”）→ `waitForBridge()`：若完全无 `window.musicCover`（普通浏览器/生产 dist 直接打开），**2.5s 内**判定无桥接 → `no-bridge` 引导页（解释 Electron 启动 `npm run electron:dev`、Mock 预览 `bun run dev`、重新连接按钮、无需 pywebview）；有桥接 → `runtime_info()`：`python_found:false` → `phase=ready` 但 `state=null`，由首页 `RuntimeSetupCard(onboarding)` 引导安装（不白屏、不报错）；`python_found:true` → `ping()` + `get_state()` → `phase=ready`；失败显示后端错误卡 + 重试。
- **路由**：hash 路由；`hashchange` → `syncRouteFromHash` → `app.route`；`navigate/ navigateTo /setStage`；`#/projects/:id?stage=separate|voice|mixer`（默认 separate）；未知路径 → `not-found` 卡片（保留壳体、返回首页/项目）；不存在的项目 → “项目不存在或已被删除”回退页（`get_project` + 刷新 state 后判断）；面包屑：`项目 / <歌名> / <阶段>`、`工具 / <名>`、`工作区 / …`。
- **页面切换**：同步挂载（无 `<Transition mode="out-in">`，避免隐藏/遮挡窗口 rAF 暂停导致页面不挂载）；`App` 监听路由：关闭任务面板、停止试听、主滚动区回顶、更新 `document.title`；`project-detail` 挂载时 `syncActiveProject(id)`（**ephemeral 与未知项目跳过**）。
- **任务中心**：`startJobCenter` 在 boot 完成后启动（页面可见 1.5s / 空闲 3s / 隐藏 5s）；`useTaskRunner` 认领（claim）自己启动/恢复的任务，未认领任务完成/失败由全局 toast + 刷新；顶栏角标显示运行中数量；首页“最近任务”与弹层共用 `TaskList`（可展开 700ms 轮询日志、错误自动展开、最多 400 行）。
- **系统横幅 `SystemBanner`**（非设置页）：需要安装 → 提示安装/查看进度；后端未连接 → 重试连接 + 设置；引擎/依赖问题 → 列出前 3 项 + 依赖数 + 前往设置；全部就绪时不显示。
- **全局提示**：`ToastHost`（成功/警告/错误/信息 + 详情）、`ConfirmDialog`（危险操作：删项目/音轨/模型/清空临时结果/清理临时项目/重新分离/清空音轨）；Esc/遮罩关闭（import 弹窗执行中不可关闭）。
- **无桥接页**：说明三段（正常用 Electron / Mock 预览 / 刚启动重试）+ 重新连接按钮；生产 dist 打开时 `window.musicCover === undefined`、`__MUSICCOVER_MOCK__` 未定义、页面底色 `#1C1C1E`、品牌图标在 CSP 下可加载。

---

## 5. 页面清单

| 路由 | 页面 | 要点 |
| --- | --- | --- |
| `#/` | `HomePage` | 首次运行 onboarding（`RuntimeSetupCard`）→ 安装完成后自动切回仪表盘并提示待下载依赖；状态卡/最近项目/工具入口/最近任务；后端错误重试；空项目引导。 |
| `#/projects` | `ProjectsPage` | 仅正式项目（过滤 ephemeral）；阶段徽标（已导出/已转换/已分离/待分离）+ 4 步进度；汇总条（项目/已转换/已导出 + 工具页临时项目提示与清理入口）；卡片打开/删除（确认 + 运行中任务保护）；空态引导。 |
| `#/projects/new` | `NewProjectPage` | **必须上传原唱**（拖拽或「选择原唱文件」；`.ncm` 等）；已选文件卡（大小/本地 `<audio>` 预览/更换/移除）；名称可选（≤60 字；留空由后端用文件名或 .ncm 元数据回填）；默认分离选项可折叠（默认 HQ3+去混响+降噪+单人声；可切 Kim/Karaoke/多人声/开关）；「创建后自动开始分离」默认开、缺资源时禁用并提示“只导入不自动分离”；创建链：拖拽文件 → `save_upload` → `import({paths, name?})` → `set_active_project`（silent）→ 可选 `submit('separate')` → 跳 `#/projects/:id`；失败可读错误、不产生空项目；运行中可恢复 import。 |
| `#/projects/:id?stage=` | `ProjectDetailPage` | 头部封面（扁平色块 + 格式徽标 11px）、歌名/阶段/已导出/临时徽标、来源/时长/采样率/音轨数/更新时间；操作：在文件夹显示项目目录、去混音台、导出、删除；4 步进度（可点阶段）；三阶段标签（含状态点/描述）；临时项目提示；`ProjectSeparateStage` / `VoiceWorkbench(project)` / `MixWorkbench(project)`；无分轨时音色/混音给出引导。 |
| 分离阶段 | `ProjectSeparateStage` | `SeparateOptions`（模型单选卡 + 去混响/降噪/多人声开关，缺模型/多人声不可用实时阻断）；开始/重新分离（已有结果二次确认，说明清空转换版本）；`separate` runner（可恢复）；JobProgress；结果 `StemCard`（波形/试听/在 Finder 显示/删除/去音色/显示转换版本与来源模型）；“分离完成/中间文件已清理”提示；下一步按钮；当前引擎/项目事实。 |
| 音色阶段 | `VoiceWorkbench(project)` | 源人声复选（默认非 chorus，波形+试听+已转换 chips + 同源同模型将替换提示）；模型库（保存点试听/生成试听/设为当前/导入模型/删除）；参数（pitch -24..24、index_rate、protect 0..0.5、F0 仅 rmvpe/fcpe）；`convert`；结果卡（高亮本次生成、来源/模型/保存点、试听、删除、去混音台）；阻断原因（无源人声/无模型/无保存点/RVC 资源缺）；无模型引导带 `?from=&stems=` 去训练。 |
| 混音阶段 | `MixWorkbench(project)` | 通道条 + transport + 导出面板（见 §6.3）；无分轨时引导去分离。 |
| `#/tools/separate` | `ToolSeparatePage` | 独立分离台：选/拖原曲（`pick_files` 或 `save_upload`）→ `import({paths:[...], ephemeral:true})` → 自动 `separate`；临时项目（“临时 · 原名”）不进项目列表、不改 active；结果分轨（试听/在 Finder 显示/删除/重新分离/清空临时结果/显示结果目录）；最近临时结果列表（可切换查看）；清理全部临时项目；localStorage 会话恢复（进行中的 import/separate 可恢复，重进页面继续链式）；缺资源阻断；选项摘要折叠（默认 HQ3+去混响+降噪+单人声）。 |
| `#/tools/voice` | `ToolVoicePage` + `VoiceWorkbench(file)` | 上传/选择一段人声（`pick_files`/`save_upload`）→ 模型/保存点（可试听/生成试听/设为当前/导入/删除）→ 参数 → `convert_file` → 结果卡（试听/在 Finder 显示/复制路径/再转换）+ 历史结果（localStorage，最多 10，试听/显示/移除/清空）；结果位于工作区 `tools/convert/`；不创建项目。 |
| `#/tools/train` | `ToolTrainPage` | 多文件上传（`pick_files` 多选 / 拖拽）+ 从项目添加人声（含临时项目；`?from=<pid>&stems=...` 预载入，`from` 存在时显示“返回项目”）；素材汇总与时长建议；配置：模型名（默认 `我的音色 YYYY-MM-DD`，重名/非法拦截）、epochs 1–10000 + 快捷 20/60/100/200、save_every 1–100 且 ≤ epochs（估算保存点数）、batch 2/4/8/16、采样率固定 40000、F0 rmvpe/fcpe、试听参考可选（默认自动取最长素材前 12s）；授权提示；`train`（autoRefresh 4s、可恢复）；训练完成高亮「刚生成」并滚动、重置默认名、Toast、返回项目 CTA；`ModelLibrary`（allow-delete/allow-use/allow-import）：保存点试听/生成试听/设为当前/删除/「用它去转换」（→ `#/tools/voice?model=`）/导入模型；无素材/缺资源阻断。 |
| `#/tools/mixer` | `ToolMixerPage` + `MixWorkbench(files)` | 空态上传多文件（`pick_files` 多选 / 拖拽），文件列表 `localStorage` 记忆；通道条混音；`export_mix({files:[{path,gain_db,pan,muted}], format, master_gain_db})` → 工作区 `exports/mix_<ts>.<ext>`；试听/导出/reveal；追加音轨、移除（不删原文件）、清空（确认）；说明“从项目提取音轨请到项目详情页”。 |
| `#/settings` | `SettingsPage` | 运行环境卡片（`RuntimeSetupCard`：Python 状态/路径事实/安装修复/重新检测/重试连接/实时日志/手动命令+复制）；问题汇总；4 引擎卡（UVR / RVC / 多人声(可选) / FFmpeg(可选) + 缺失依赖徽标）；缺失依赖列表 + 一键下载全部（`download_deps`，可恢复，完成后自动刷新）；数据与工作区（workspace 路径复制、打开工作区、临时工具项目计数+清理、音频预览缓存清理、`uploads/picked_*`/`tools/convert`/`exports` 清理说明）；高级路径设置（折叠：`uvr_python/rvc_dir/rvc_python/uvr_models_dir/rvc_models_dir/ffmpeg`，dirty 提示、保存并重新检测、撤销、恢复自动探测）；关于与合规（版本/模式/平台/运行时/工作区/任务类型、开源致谢、版权与声音授权、单实例与并发风险、文档指引）。 |
| 未知 | not-found / missing project | 保留壳体的回退卡片（返回首页/项目/新建）；不存在的项目可返回列表。 |

---

## 6. 核心组件与数据流

### 6.1 `VoiceWorkbench`（项目 / 文件双模式）

- 项目模式：源人声 = 项目 `vocals/speaker/chorus`；已转换轨随项目状态刷新；`convert {project_id, stem_ids, model_id, checkpoint_id, pitch, index_rate, protect, f0_method}`；结果 `converted_stem_ids` 高亮「本次生成」；同源+同模型重复转换由后端替换，不同模型并存；源人声默认勾选非 chorus，至少 1 条。
- 文件模式：`convert_file {path, model_id, checkpoint_id, ...}` → `{path, rel, duration, label}`；结果持久化 `mc.v02.toolVoice.results`（最多 10）；支持 `?model=<id>` 预选（从训练页「用它去转换」进入）；同页 query 变化时切换选中模型。
- 两侧共用 `ModelLibrary`（`selectable`）与 `previewRef`：项目模式优先已选源人声（`{project_id, stem_id}`），文件模式用已选人声路径（`{path}`），供「生成试听」使用。
- 参数与阻断：pitch 整数 -24..24；index_rate 0..1（模型无索引时禁用并说明）；protect 0..0.5；F0 仅 rmvpe/fcpe 且未下载项禁用/自动回退；RVC 只读阻断（引擎/ContentVec/F0）逐条列出 → 设置。

### 6.2 `ModelLibrary` + `ImportModelModal`（含 §6.5 导入模型）

- `ModelLibrary`：模型卡（名称、来源徽标「自训练」/「导入模型」、保存点数、默认保存点、索引、采样率/F0、时间；无保存点徽标）；保存点行（单选 radio/标签按钮、当前/已选/暂无试听徽标、文件名、试听/暂停（`checkpoint_audio`）、无试听时「生成试听」（`preview_checkpoints`，带 `previewRef`，全部已有则后端跳过）、设为当前（`set_active_checkpoint`，成功后刷新并同步选中））；`allowDelete`（确认：只删模型库，不影响已转换音频）与 `allowUse`；`allowImport` 工具栏「导入模型」；`preferModelId`（`?model=` 优先）；空状态可选自定义 slot（项目音色阶段带 `?from=&stems=` 去训练；训练页带导入入口）；无模型/无保存点等引导。
- 三入口共用：训练页模型库 header「导入模型」、独立音色转换模型库工具栏、项目详情音色阶段模型库工具栏。
- `ImportModelModal`：名称可选（placeholder 显示默认：首个 pth 文件名去 `_e_…s`；前端校验非法字符/长度/同名）；`.pth` 必选可多选（`pick_files("model")` 后按扩展名过滤；忽略 `G_`/`D_` 并提示）；`.index` 可选单个；参考音频可选（说明用于自动生成试听）；提交按钮未选 pth/同名时禁用；`submit("import_model", {paths, index_path, name, reference_path})`（不传 `auto_preview` → 有参考音频时后端自动生成试听）；弹窗内 JobProgress、错误可读并保留已选便于改名；成功：刷新 state、自动选中新模型、Toast「模型「X」已导入」、关闭弹窗；若仍有保存点缺试听且给了参考音频，再链式 `preview_checkpoints({model_id, path})`（已有预览时跳过）。失败示例：同名 → 前端预校验 + 后端兜底；非有效 RVC 模型 / G_/D_ / 路径无效 → 任务错误展示在弹窗并 toast。

### 6.3 `MixWorkbench`（Logic 通道条，§6.4）

- 输入：项目模式 `buildProjectTrackInputs(project, state)`（`audio(pid,sid)`；排序；转换轨保留最新，旧转换与源人声默认 `muted`；字幕含来源/模型/保存点）；文件模式 `buildFileTrackInputs(files)`（`audio_file(path)`，只加载工作区路径）。
- **Transport**（Logic 风格）：深灰条 `#2A2A2D`、播放/停止小按钮（播放蓝底）、等宽 `0:00.0 / 0:14.0`、跳转滑杆、独奏/播放中/发声数状态。
- **通道条**（`.channels` 横向滚动容器，每轨 `.channel-strip`）：顶部色点（按类型：伴奏灰、人声蓝、说话人琥珀、合唱浅蓝、转换轨绿）+ 轨道名（最多 2 行）+ 删除；副标题（来源/模型/保存点 / kind 说明）；类型徽标 + 状态（加载失败/加载中/独奏中/已静音/被独奏静音/叠加）；`M`（静音，黄底激活）/`S`（独奏，蓝底激活）/▶（独奏试听）；`Pan` 小滑杆 + 值；**竖直 fader**（`input[type=range]`，`writing-mode: vertical-lr; direction: rtl`，`--fill` 蓝填充）+ **电平条**（12 段 `.level-meter`，随有效增益/主音量/播放状态简化点亮，静音时灰）；dB 读数；轨道波形（`Waveform`，Logic 蓝/灰、背景 `#1F1F21`、可点击/方向键跳转、播放头白线）；「重置」。
- **Master 通道条**：`OUT / L·R`、`MASTER` 标签、竖直主推子（-60..+6 dB）、电平条、dB、当前/总时长、提示。
- 行为：`togglePlay/play/pause/stop/seek/toggleMute/toggleSolo/toggleTrackPlay/setGainDb/setPan/setMasterGainDb/resetTrack/retryTrack/removeTrack`；独奏 = 仅独奏轨发声/导出（导出所见即所得）；全部静音/加载中/无音轨时禁用导出并说明；导出 WAV/MP3（`export_mix`：项目 `tracks` 模式 → 项目 `exports/`；文件模式 `files` 模式 → 工作区 `exports/`），结果卡（文件名/路径/相对路径/复制/在 Finder 显示），`markExported` 使项目卡片/头部显示已导出；项目模式删除音轨（确认；转换轨只删版本，源删除连带转换版本；运行中/加载中禁用）；文件模式移除只改列表；互斥提示条列出默认静音轨。
- 释放：切换阶段/项目/离开页面时停止播放并释放已解码音频（`useMixerEngine` cleanup）；文件模式 `watch(files)` 增量 add/remove，清空时停止并释放。

### 6.4 语音/混音相关通用

- `Waveform`：canvas 柱状波；`document.hidden` 时同步绘制（避免隐藏窗口 rAF 暂停导致空白）；交互模式点击/方向键 `seek`；播放头白色细线；无渐变（单色 `accent`，未播放灰）。
- `useStemPayloads`：并发 3 懒加载 `audio(pid,sid)`；失败 toast 汇总；卸载时清理项目音频缓存。
- `audition`：全局唯一试听源；切换/停止/卸载即停；支持 stem / checkpoint / file 三种 key 与进度。
- `useFileIntake`：`pickPaths(kind='audio')` → `pick_files`（Electron 复制到 `uploads/picked_<ts>_<rand>/<原名>` 并返回工作区路径）；`uploadFiles(files)` → 逐文件 `save_upload(name, base64)`（进度/部分失败）；仅接受支持的音频扩展。
- `tool-session` localStorage 键：`mc.v02.exported`、`mc.v02.toolSeparate`、`mc.v02.toolVoice.results`、`mc.v02.toolMixer.files`（键名与内容均容错解析）。
- 错误文案：`errors.ts` 去除 Electron `Error invoking remote method` 前缀、映射超时/桥接缺失/路径无效/ENOENT 等；`call` 默认 toast（`silent` 可关）。

---

## 7. 桥接调用约定（`window.musicCover`）

- preload 暴露 28 个 API：17 后端（`ping/get_state/submit/job/jobs/audio/checkpoint_audio/save_upload/delete_project/delete_stem/set_active_project/set_active_checkpoint/delete_model/save_settings/audio_file/get_project/cleanup_tool_projects`）+ 11 原生（`pick_files/pick_folder/reveal/open_workspace/window_minimize/window_toggle_maximize/window_is_maximized/window_close/runtime_info/run_setup/setup_status`）；**无 `import_model` 直调方法**，统一 `submit("import_model", …)`。
- 任务白名单：`import`、`separate`、`convert`、`convert_file`、`train`、`preview_checkpoints`、`export_mix`、`download_deps`、`import_model`（`import_model` 为 HEAVY，与训练/转换串行；`export_mix.files` 走工作区导出；`convert_file` 走 `tools/convert/`；`import` 支持 `ephemeral`/`name`；`preview_checkpoints` 支持 `path`；`download_deps` 无参数下载全部缺失）。
- 前端对临时项目：不调用 `set_active_project`（`syncActiveProject` 也跳过 ephemeral）；仅通过 `get_state` 的 `ephemeral:true` 识别并在首页/项目列表/统计/选择器中过滤；清理用 `cleanup_tool_projects` 或临时项目 `delete_project`。
- 音频数据：`audio(pid, sid)` 与 `audio_file(path)` 返回 `{b64, peaks, duration, format}`；`checkpoint_audio(model_id, cp_id)` 仅在有 `preview_rel` 时成功。`waveform` 由 peaks 自绘；播放用 Web Audio 解码。
- `reveal(path)` 仅接受工作区内路径（分轨用 `stemAbsPath` 拼接；项目目录 `${workspace}/projects/<id>`；导出/结果用任务返回的 `path`），返回 `false` 时给可读提示。
- `pick_files(kind)`：`audio`（默认，音频/视频/ncm）｜`model`（`.pth/.index/参考音频`）｜`any`；导入模型弹窗用 `"model"` 并按扩展名分拣。

---

## 8. 浏览器 Mock（`web/mock-bridge.ts`）

- 仅 `dev.html` / `dev-main.ts` 使用；`bun run dev`（或 `build:mock` 后静态服务 `dist-mock/dev.html`）。安装 `window.musicCover`（`isElectron:true`、`platform`、`versions`、冻结 `api` 全集）+ `window.__MUSICCOVER_MOCK__ = true`；音频为确定性合成 WAV（16k mono，10–14s，含真实波形峰值），任务用内存 job 引擎 + 延时模拟（import ~1.0s、separate ~2.5s、convert ~1.3s、convert_file ~1.4s、train ~3.4s、preview ~1.2s、export ~1.5s、import_model ~1.5s、download_deps 按项）。
- `?scenario=`：
  - `demo`（默认）：3 个正式项目（`晚风 Live Cover` 4 轨含 2 转换轨；`晴天 对唱版` 多人声 4 轨；`夜曲 (待分离)` 0 轨）+ 1 个临时项目（`临时 · 测试临时歌曲`）；2 个模型（`星野 · 温柔女声` 3 保存点含 1 个无试听；`晚风男声` 2 保存点含 1 个无试听）；引擎/依赖全就绪；4 条种子任务（含 1 条失败示例）。
  - `firstrun`：`python_found:false`；`run_setup` 模拟安装日志约 4s → done；完成后引擎部分就绪（缺 karaoke/denoise/多人声）+ 3 项依赖；`download_deps` 后全部就绪。
  - `deps`：引擎就绪但缺 `uvr.denoise`、`rvc.swift` 2 项依赖；演示项目/模型在；用于验证阻断 → 关闭缺模型选项可分离 → 下载后恢复。
  - `nomodel`：演示项目在、models 为空；验证训练/导入引导与 `?from=&stems=` 预载。
  - `empty`：无项目、无模型；验证空态。
  - `?platform=win32|linux` 覆盖平台（验证非 mac 窗口按钮/无红绿灯留白）。
- Mock 也实现：`import_model`（pth 校验/同名拒绝/G_/D_ 拒绝/非法名称/参考音频自动试听/无参考仅导入）、`preview_checkpoints(path)`、`pick_files('model')` 返回 2 pth + index + wav（按扩展名分拣）、`save_upload` 时间戳前缀清洗、`.ncm` 元数据回填项目名、导出/转换结果音频注册、settings 保存后模拟引擎重探测（空路径=自动探测，含 bad/invalid 路径 → 未就绪）、`cleanup_tool_projects`、`reveal` 仅工作区内、`get_project`、`audio_file` 工作区校验与项目源/分轨解析、窗口控制状态。
- **注意**：Mock 歌曲时长为演示值（3–4 分钟），但合成音频仅 10–14 秒（波形/试听/混音/导出用）；数据仅内存，刷新页面重置；与真实后端行为一致的契约点（替换同源同模型转换、同名模型拒绝、互斥默认静音、R-07 同项目运行中拒绝、未知任务/越界路径报错）均已实现。

---

## 9. 测试与验收记录

### 9.1 Mock 浏览器 E2E（脚本位于 `/tmp`，本机 Chrome headless CDP；不随仓库提交）

统一前置：`python3 -m http.server 8811 --directory web/dist-mock`；驱动 `/tmp/mc-lib.mjs`；每套脚本独立 Chrome profile。
- **`/tmp/mc-e2e-project.mjs`（50 断言 PASS）**：新建项目（必传原唱、未上传禁用、拖拽 `.ncm`、本地预览、自动分离、名称回填、active 切换）→ 项目分离阶段（波形/试听/reveal）→ 音色阶段（源人声/模型/保存点试听/转换/高亮/试听）→ 混音阶段（通道条 4 = 3 轨 + Master、`.fader`/`.level-meter`、默认静音互斥、播放推进、电平点亮、推子 -6dB、M 静音计数、S 独奏提示、停止、导出 WAV/MP3、已导出标记、reveal）→ 项目列表（ephemeral 过滤、已导出徽标、删除确认）。
- **`/tmp/mc-e2e-tools1.mjs`（59 断言 PASS）**：分离台（pick → ephemeral 链式 import+separate、名称、不改 active、最近列表高亮、reveal、删分轨、重新分离确认、清空临时结果、切旧临时结果、清理全部）；独立音色转换 + 导入模型（三入口之一「导入模型」：2 pth 多选 + index + 参考音频 → 自动试听、source/索引/保存点、自动选中、试听、同名预校验+禁用、无参考导入 → 生成试听（path）→ 设为当前 → convert_file → 结果试听/reveal/历史 → 删除模型）。
- **`/tmp/mc-e2e-tools2.mjs`（53 断言 PASS）**：训练（2 文件 + 项目人声、汇总、轮数/保存点估算、训练、模型/保存点/试听/索引/参数、刚生成高亮、用它去转换 `?model=` 预选、删除）；`?from=&stems=` 预载 + 返回项目；文件混音台（添加 2 文件、localStorage 重载恢复、播放、导出 files 模式路径、reveal、追加、移除、清空）；设置（4 引擎卡、依赖就绪、数据清理入口、合规、高级路径错误/恢复自动探测、缓存清理）；临时项目直链不设 active；未知路由/不存在项目回退。
- **`/tmp/mc-e2e-scenarios.mjs`（132 断言 PASS）**：firstrun（onboarding → run_setup 日志 → 3 依赖 → 下载 → 就绪 → 多人声可用）；deps（横幅/顶栏、新建项目阻断与关闭降噪恢复、摘要、下载后恢复、项目分离阶段恢复）；nomodel/empty（引导与 `?from` 预载、训练页导入入口、空态）；win32（无留白、3 按钮、最大化切换/还原、最小化/关闭无错）；生产 dist（无 mock、无桥接说明、底色、品牌图标在 CSP 下加载、CSP meta、深链仍无桥接）；响应式与字号（1280×800 / 1120×720 / 1440×920 × 11 路由：全部无横向溢出、全部可见文字 ≥11px）；设置清理临时项目（确认、删除 1 个、正式项目不变、按钮禁用）。
- 合计 **294 断言**、零 JS 异常/控制台错误。截图：`/tmp/mc-shots/`（`v2-01-home`…`v2-11-settings`、`e2e1-*`、`e2e2-*`、`e2e3-*`、`scenario-*`、`prod-nobridge.png` 等）。

### 9.2 真实 Electron（只读冒烟，隔离 workspace 副本，不占 MPS）

命令（`/tmp/mc-electron-smoke.js`，工作区副本 `/tmp/mc-fe-ws/workspace`，`--python /Users/music/tool/envs/uvr/bin/python`）：
`env -u ELECTRON_RUN_AS_NODE node scripts/launch_electron.mjs --headless --test-js /tmp/mc-electron-smoke.js --test-wait 3 --test-timeout 180 --window-size 1280x800 --data-dir /tmp/mc-fe-ws/workspace --user-data-dir /tmp/mc-fe-ud --python /Users/music/tool/envs/uvr/bin/python --screenshot /tmp/mc-fe-electron-shots`
结果：**`TEST_JS_RESULT.ok = true`，59 断言全过**，含：`isElectron=true/platform=darwin/无 import_model 直调`、`zoomFactor=1`、顶栏 46px + 红绿灯留白 + 新 brand-icon 加载、真实后端返回 1 项目 1 模型（uvr/rvc/diar 就绪、deps 0）、首页不显示 ephemeral、点卡片进 `lead_clip` 项目详情（3 分轨：伴奏/人声/test01 转换轨）、**真实音频波形 canvas 渲染**、**真实音频试听播放中**、音色阶段源人声 + 导入模型入口、混音阶段通道条 = 3 轨 + Master（每轨 `.fader`/`.level-meter`）、transport 播放推进 + 电平点亮、7 路由（项目/新建/分离台/音色/训练/混音台/设置）全部无溢出且字号 ≥11px、设置 4 引擎卡 + 运行环境就绪 + runtime_info 指向隔离 data_dir、返回首页正常；`TEST_SCREENSHOT: /tmp/mc-fe-electron-shots/window.png`；无 CSP 白屏/JS 错误。
（真实重任务流程 convert/train/import_model 的 UI+后端闭环由 QA `tests/electron_flow.js` 在真实 Electron 中执行；本机只读冒烟不占 MPS 以免干扰。）

### 9.3 其他角色独立验证（摘要）

- **QA**：probe 101/101 PASS（安全/冻结/api 28/未知任务/越界 path/window.open 拦截/窗口/10 路由/面包屑/import_model 走 submit 等）；display 159/162，唯一真实项 `.pd-cover-fmt` 8.5px → 已改 11px（最终 dist 已含）；Logic 静态/计算检查通过、zoom 锁定、清晰度指标与截图正常；重拍 `docs/screenshots/`。
- **infra**：最终包（app/zip/dmg）内 dist 与仓库冻结版同 hash `14732c81…`/`9f6c2b05…`；打包 app 无 Python 首启 13/13；真实桥接 7 路由无 JS 错误/无横向溢出、zoom=1、新图标正常；DMG 挂载/拷出/启动验证。
- **devmgr**：V2-23/24/25/26 逐项 grep + Electron 实测（本文件 §3 的统计即对照数据）；`.pd-cover-fmt` 已修；`dev-main.ts` pywebview 注释已清。

---

## 10. 已知限制与说明

- **Mock 音频时长为合成近似**（见 §8）；真实 Electron 使用后端真实音频（已实测波形/试听/通道条）。
- **Web Audio 自动播放策略**：试听/混音播放均由用户点击触发（Electron 侧 `autoplay-policy` 不必放宽）；无用户手势的自动播放不保证。
- **重任务串行**：后端对训练/转换/导入模型等 HEAVY 任务串行（MPS）；前端允许切页后台继续，但同一项目运行中再次提交会被 R-07 拒绝并 toast；训练/转换中不要关闭应用或休眠。
- **无桥接降级**：完全无 `window.musicCover` 时 2.5s 后显示说明页（此前为 12s）；若 preload 注入异常缓慢（>2.5s 且 root 尚未出现）会先显示说明页，可点“重新连接桌面桥接”重试。
- **CSP**：生产 meta 含 `file:`，用于 Electron `file://` 加载本地 JS/CSS/图标/媒体；`connect-src 'self'` 限制远程请求（应用本身不发起 HTTP）；如未来引入远程资源需同步调整 CSP。已实测 Electron 真实加载无白屏/无报错、生产 dist 无 mock。
- **`.ncm` 元数据回填**由后端实现（真实环境）；Mock 内置 3 个示例文件名映射；自定义名称优先。
- **上传副本**：`pick_files`/`save_upload` 会复制到 `uploads/`；副本不会自动删除（设置页有说明与工作区入口），临时项目/结果可在设置或工具页清理。
- **会话持久化**：仅 localStorage（导出标记、分离台会话、语音结果、混音文件、训练页不持久素材）；清除工作区数据后对应标记自动失效（项目按 id 匹配；导出标记保留但不再命中）。
- **小项**：不存在的项目面包屑显示 `项目 / 项目详情 / 分离`（P2，保留回退页与返回入口）；引擎胶囊“引擎就绪”title 曾含 FFmpeg 而 FFmpeg 为可选（P2 文案优化，不阻断）；`docs/screenshots/` 由 QA 统一重拍，本文档截图路径为 frontend 自测证据。
- **不修改范围**：frontend 未改 `electron/`、`backend/`、`scripts/`、根 `package.json`、`tests/`；`web/` 下仅前端源码/构建产物/public 图标/favicon；`docs/UI_NOTES.md` 由 frontend 重写（含 PM v0.2 摘要要点与 QA/devmgr 实测结论）。

---

## 11. QA 自动化选择器/文案速查（与最终版一致）

- 新建项目：`.new-project-page .dropzone` 拖拽（或 button「选择原唱文件」）→ 已选 `.picked`；开始按钮文案「创建项目并开始分离」/「创建项目」；确认跳 `#/projects/p_...`，分离进度 `.job-progress.jp-running → .jp-done`；结果 `.stem-card`。
- 项目页：`.project-detail .pd-name`；阶段标签 `.pd-tab`（分离/音色/混音）；进度 `.pd-progress .step`；URL `?stage=separate|voice|mixer`。
- 音色：`.voice-wb`；源人声 `.source-card`；模型 `.ml-model`、保存点 `.ml-cp`、选择 `.ml-cp-label-btn` 或 `.ml-radio`、试听/暂停/设为当前/生成试听/删除（`aria-label="删除模型 X"`）；转换按钮「转换为所选音色（N 条）」/「转换为新文件」；结果 `.conv-card`（`.highlighted`）/`.result-card.current`。
- 混音：`.mix-wb`；`.channel-strip`（`.master` 为主输出）；`.channel-strip .fader`、`.level-meter`；`M` aria-label `静音 X`/`取消静音 X`；`S` aria-label `独奏 X`/`取消独奏 X`；试听 `独奏试听 X`；推子 `X 音量（dB）`、声像 `X 声像（左 -1 到右 +1）`、主音量 `主音量（dB）`；transport `播放/暂停/停止并回到开头`、`播放位置（秒）`；导出按钮「导出混音（WAV）」/「导出混音（MP3）」；结果 `.export-result`（`.er-file`/`.path-text`/`.er-rel`）、reveal 按钮含「显示」。
- 工具：分离台 `.tool-separate`（「选择原曲文件」「开始分离」「重新分离」「清空临时结果」「清理全部临时项目」、`.recent-row`）；训练 `.train-page`（「上传人声文件（可多选）」「从项目添加人声」、`#tt-name`、`#tt-epochs`、`#tt-save`、`#tt-batch`、`#tt-f0`、「一键训练 · N 轮」、「用它去转换」、`.ml-model.highlighted`）；文件混音台 `.tool-mixer`（「选择音频文件（可多选）」「添加」「清空音轨」）；设置 `.settings-page`（`.engine-card`、`.dep-row`、「一键下载全部缺失依赖」、`.data-row` 临时工具项目「清理」、`.adv-head`/`#adv-uvr_python`/「保存并重新检测」/「恢复自动探测」）。
- 导入模型：`.modal.import-modal`（`#im-name`、「选择 .pth 文件」「选择 .index」「选择参考音频」、`.im-file-row`、`.modal-actions .btn-primary`=「导入模型」；同名时 `.field-error` 含「已存在同名模型」且按钮禁用）；入口：`.ml-toolbar` 内「导入模型」（训练页 / 独立音色转换 / 项目音色阶段）。
- 确认框：`.modal` + `.modal-actions .btn-danger`（文案含「无法恢复」/「只删除模型库」等）；Toast `.toast-msg`/`.toast-detail`。
- 空态/回退：`.empty-title`（「还没有项目，从第一首歌开始吧」「项目不存在或已被删除」「页面不存在」「还没有可用的 RVC 音色模型」）。
- 顶栏：`.topbar`（46px）、`.tb-mac-space`（mac）、`.win-controls`（非 mac 3 按钮）、`.tb-tool` 任务按钮 + `.tc-popover`、`.engine-capsule`、`.tb-new`；侧栏 `.sb-item`、`.sb-env`。
