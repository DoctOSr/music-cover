/**
 * v0.2.6 English UI strings — mixer area (MixWorkbench / ToolMixerPage / mixer-engine / mix-inputs).
 * Keys are exact Chinese source strings used with t(); shared words also exist in common.ts (kept
 * consistent here). Glossary: docs/I18N.md.
 */
export const en: Record<string, string> = {
  // tabs / shared labels
  '新': 'New',
  '混音': 'Mixer',
  '导出': 'Export',
  '重置': 'Reset',
  '响度': 'Volume',
  '主音量': 'Master volume',
  '特效': 'FX',
  '透亮度': 'Brightness',
  '干湿度': 'Dry/wet',
  '声像': 'Pan',
  '静音': 'Mute',
  '独奏': 'Solo',
  '暂停': 'Pause',
  '播放': 'Play',
  '完成': 'Done',
  '加载失败': 'Failed to load',
  '重试': 'Retry',
  '提示': 'Tip',
  '工作区': 'Workspace',
  '正在导出…': 'Exporting…',
  '已导出': 'Exported',
  '、': ', ',
  '；': '; ',
  '，': ', ',

  // script: loading / play / export guards
  '正在加载音频（{done} / {total}），请稍候': 'Loading audio ({done} / {total}), please wait',
  '所有音轨加载失败，请重试或重新分离': 'All tracks failed to load. Retry or separate again.',
  '没有可播放的音轨': 'No playable tracks',
  '还没有可混合的音轨': 'No tracks to mix yet',
  '正在导出，请稍候…': 'Exporting, please wait…',
  '所有音轨都处于静音状态（或独奏模式下没有可导出音轨），请先取消静音':
    'All tracks are muted (or solo mode leaves nothing audible). Unmute a track first.',
  '还没有添加音频文件': 'No audio files added yet',
  '导出混音（{fmt}）': 'Export mix ({fmt})',
  '在 Finder 显示': 'Show in Finder',
  '项目 exports': 'Project exports',
  '工作区 exports': 'Workspace exports',

  // script: tone summary helpers (legacy titles)
  '透亮度/干湿度 0（与旧输出一致）': 'Brightness / dry-wet at 0 (same as legacy output)',
  '{label} 透亮 {b} / 干湿 {w}': '{label} brightness {b} / dry-wet {w}',
  '全部音轨 透亮度 0 dB / 干湿度 0%：不启用高架与混响，与旧输出一致':
    'All tracks: brightness 0 dB / dry-wet 0% — no high shelf or reverb, same as legacy output',
  '已启用音色处理的音轨（{n}）：{list}': 'Tracks with tone processing ({n}): {list}',

  // script: EQ / FX summaries
  'EQ 10段 {parts} dB': 'EQ 10-band {parts} dB',
  '均衡器 {label}：{summary}（点击打开 10 段图示 EQ 面板）': 'Equalizer — {label}: {summary} (click to open the 10-band EQ panel)',
  '均衡器 {label}（10 段图示 EQ · 全 0 dB；点击打开面板）': 'Equalizer — {label} (10-band EQ · all 0 dB; click to open the panel)',
  '均衡器 {label}（{summary}）': 'Equalizer — {label} ({summary})',
  '均衡器 {label}（10 段图示 EQ，全 0 dB）': 'Equalizer — {label} (10-band EQ, all 0 dB)',
  '声像 {pan}': 'Pan {pan}',
  '透亮 {b}': 'Brightness {b}',
  '干湿 {w}': 'Dry/wet {w}',
  '特效 · {parts}': 'FX · {parts}',
  '特效 {label}（{parts}）': 'FX — {label} ({parts})',
  '特效 {label}（默认关闭）': 'FX — {label} (off by default)',

  // script: track chips
  '加载中': 'Loading',
  '独奏中': 'Solo',
  '已静音': 'Muted',
  '被独奏静音': 'Muted by solo',

  // script: delete / remove
  '正在导出，暂不能删除音轨': 'Exporting — tracks cannot be deleted right now',
  '音频加载中，暂不能删除音轨': 'Audio loading — tracks cannot be deleted right now',
  '删除音轨「{label}」？': 'Delete track “{label}”?',
  '该转换版本会从项目中移除，且无法恢复；源人声不受影响。':
    'This converted version will be removed from the project and cannot be recovered. The source vocal is not affected.',
  '音频文件会从项目与磁盘移除，且无法恢复；由它转换出的版本也会一并删除。':
    'The audio file will be removed from the project and disk and cannot be recovered. Converted versions made from it will also be deleted.',
  '删除音轨': 'Delete track',
  '已删除音轨「{label}」': 'Deleted track “{label}”',
  '已移除音轨「{label}」': 'Removed track “{label}”',

  // script: export done / reveal / copy
  '导出任务已完成，但未返回文件路径': 'Export finished but no file path was returned',
  '请到任务中心展开日志，或在工作区 exports 目录查看': 'Open the job log in Job center, or check the workspace exports folder.',
  '混音导出完成': 'Mix exported',
  '没有可导出的音频文件': 'No audio files to export',
  '无法在文件夹中显示': 'Could not reveal in folder',
  '文件可能已被移动或清理：{path}': 'The file may have been moved or cleaned up: {path}',
  '已在文件夹中显示': 'Revealed in folder',
  '已复制路径': 'Path copied',
  '复制失败，请手动选择路径文本复制': 'Copy failed — select the path text and copy it manually.',

  // script: overlap notice
  '（{names}）': ' ({names})',
  '及较早的转换版本（{names}）': ' and older conversions ({names})',
  '已默认保留最新的转换轨，并静音源人声{src}{older}，避免原声与转换声同时叠加。':
    'Kept the latest converted track by default and muted the source vocal{src}{older} to avoid stacking the original and converted vocals.',
  '可随时取消静音或使用「S 独奏」对比；导出按当前静音 / 独奏状态计算。':
    'Unmute at any time or use S (Solo) to compare; export follows the current mute/solo state.',

  // template: notice / loading / errors
  '转换轨与源人声内容重叠，已默认静音源人声': 'Converted tracks overlap the source vocal — source vocal muted by default',
  '正在加载音频 {done} / {total} · 首次加载需轻量转码与解码': 'Loading audio {done} / {total} · first load does a light transcode and decode',
  '音频较长时可能需要十几秒，请稍候…': 'Long audio may take 10+ seconds — please wait…',
  '{n} 条音轨预览加载失败（已跳过播放，仍按当前参数参与导出）；其余音轨可正常播放。可在对应通道条上点击「重试」。':
    '{n} track(s) failed to load for preview (skipped in playback, still exported with current settings); other tracks play normally. Click Retry on the affected track.',
  '混音子页签': 'Mixer tabs',

  // template: clip hint
  '响度 / 主音量已大幅提升（> +12 dB），可能削波': 'Volume / master volume boosted a lot (> +12 dB) — clipping risk',
  '：导出时后端会硬限幅 ±1 并在日志告警；建议先试听，必要时降低推子或主音量。范围 -24…+24 dB（0 dB 居中；+24 dB ≈ 15.85×，-24 dB ≈ 0.063×）。':
    ': the backend hard-limits to ±1 and logs a warning on export. Preview first and lower faders or master volume if needed. Range -24…+24 dB (0 dB centered; +24 dB ≈ 15.85×, -24 dB ≈ 0.063×).',

  // template: master row
  '混音轨道': 'Mixer tracks',
  '主输出 Master': 'Master output',
  '主输出 · 立体声 · 导出按当前推子与 M/S 状态计算':
    'Master out · Stereo · Export follows current faders and M/S state',
  '主音量（-24…+24 dB，0 dB 居中）': 'Master volume (-24…+24 dB, 0 dB centered)',
  '-24…+24 dB（0 dB 居中）；大幅提升可能削波（导出时硬限幅 ±1 保护）':
    '-24…+24 dB (0 dB centered); large boosts may clip (export hard-limits to ±1)',
  '导出格式 {fmt}·参与导出 {n} / {total} 条': 'Export {fmt} · {n} / {total} tracks',
  '保存至 {loc}': 'Saved to {loc}',
  '响度/主音量范围 -24…+24 dB（0 dB 居中，默认 0 dB）；声像/透亮度/干湿度在「特效」、10 段 EQ 在行内「EQ」按钮展开；大幅提升可能削波；试听与导出使用同一配方（0 dB / 0% 与旧输出一致）。':
    'Volume / master volume: -24…+24 dB (0 dB centered, default 0 dB); Pan / Brightness / Dry-wet live in FX and the 10-band EQ opens from the inline EQ button; large boosts may clip. Preview and export share the same chain (0 dB / 0% matches legacy output).',

  // template: track controls
  '轨道 {label}': 'Track {label}',
  '取消静音 {label}': 'Unmute {label}',
  '静音 {label}': 'Mute {label}',
  '取消静音 (M)': 'Unmute (M)',
  '静音 (M)': 'Mute (M)',
  '取消独奏 {label}': 'Unsolo {label}',
  '独奏 {label}': 'Solo {label}',
  '取消独奏 (S)': 'Unsolo (S)',
  '独奏 (S)': 'Solo (S)',
  '暂停 {label}': 'Pause {label}',
  '独奏试听 {label}': 'Solo preview {label}',
  '独奏试听此轨': 'Solo-preview this track',
  '删除音轨 {label}': 'Delete track {label}',
  '移除音轨 {label}': 'Remove track {label}',
  '任务运行中，暂不能移除': 'A job is running — cannot remove yet',
  '从项目中删除此音轨': 'Remove this track from the project',
  '从混音移除（文件仍保留在工作区）': 'Remove from mixer (the file stays in the workspace)',
  '源人声已开启，与转换版本叠加': 'Source vocal is on and stacks with converted versions',
  '叠加': 'Stacked',
  '{label} 响度（-24…+24 dB，0 dB 居中）': '{label} volume (-24…+24 dB, 0 dB centered)',
  '{summary} —— 声像 / 透亮度 / 干湿度（默认折叠；点击展开）':
    '{summary} — Pan / Brightness / Dry-wet (collapsed by default; click to open)',
  '重置 {label} 音量、声像、透亮度、干湿度与 EQ': 'Reset {label} volume, pan, brightness, dry-wet and EQ',
  '重置 {label}：响度 0 dB / 声像居中 / 透亮度 0 dB / 干湿度 0% / EQ 10 段全 0 dB':
    'Reset {label}: volume 0 dB / pan center / brightness 0 dB / dry-wet 0% / 10-band EQ all 0 dB',
  '{label} 波形（可拖动定位）': '{label} waveform (drag to seek)',
  '{label} 特效': '{label} FX',

  // template: FX panel
  'FX · 特效': 'FX · Tone',
  '实时生效，不重启播放；默认值（居中 / 0 dB / 0%）不改变原声；EQ 请用行内「EQ」按钮打开 10 段面板；导出使用相同参数':
    'Applies in real time without restarting playback; defaults (center / 0 dB / 0%) leave audio unchanged; open the 10-band EQ from the inline EQ button; export uses the same settings.',
  '收起特效': 'Collapse FX',
  '声像 Pan': 'Pan',
  '声像（左 -1 到右 +1）': 'Pan (left -1 to right +1)',
  '左 -1': 'Left -1',
  '居中 0': 'Center 0',
  '右 +1': 'Right +1',
  '透亮度（dB）': 'Brightness (dB)',
  '-12 更闷': '-12 darker',
  '0 原声': '0 original',
  '+12 更透亮': '+12 brighter',
  '干湿度（%）': 'Dry/wet (%)',
  '0% 干声': '0% dry',
  '50% 平衡': '50% balanced',
  '100% 强混响': '100% wet',
  '每轨一行：左侧调节「响度」（-24…+24 dB，0 dB 居中；默认 0 dB），M 静音 / S 独奏 / 试听；声像、透亮度、干湿度收在「特效」下拉里（默认折叠）；「EQ」按钮打开 10 段图示均衡器面板（默认不展示）；右侧长波形可点击或拖动跳转播放位置；「重置」一键还原响度 / 声像 / 透亮度 / 干湿度 / 10 段 EQ。大幅提升响度/主音量（> +12 dB）可能削波，导出时后端硬限幅 ±1 并告警。独奏时仅独奏轨参与导出（所见即所得）。':
    'One row per track: adjust Volume on the left (-24…+24 dB, 0 dB centered; default 0 dB); M mutes, S solos, play auditions; Pan, Brightness and Dry-wet live in the FX dropdown (collapsed by default); the EQ button opens the 10-band graphic equalizer (hidden by default); click or drag the waveform to seek; Reset restores volume / pan / brightness / dry-wet / 10-band EQ. Large boosts (> +12 dB) may clip — export hard-limits to ±1 and logs a warning. Solo exports only soloed tracks (what you hear is what you get).',

  // template: export settings
  'EXPORT · 导出设置': 'EXPORT · Settings',
  '导出格式与范围': 'Export format & scope',
  '由本地引擎用原始音轨做硬性混音，保存在当前项目的 exports 目录。':
    'Hard-mixed by the local engine from the original tracks and saved to this project’s exports folder.',
  '由本地引擎把工作区音频文件做硬性混音，保存在工作区 exports 目录。':
    'Hard-mixed by the local engine from workspace audio files and saved to the workspace exports folder.',
  '按当前音量 / 声像 / 透亮度 / 干湿度 / 静音 / 独奏 / 主音量计算，与试听一致（每轨响度与主音量范围 -24…+24 dB，0 dB 居中；+24 dB ≈ 15.85×，-24 dB ≈ 0.063×；大幅提升可能削波，导出硬限幅 ±1）。':
    'Calculated from current volume / pan / brightness / dry-wet / mute / solo / master volume, matching preview (per-track and master volume range -24…+24 dB, 0 dB centered; +24 dB ≈ 15.85×, -24 dB ≈ 0.063×; large boosts may clip — export hard-limits to ±1).',
  '导出格式': 'Export format',
  '无损': 'Lossless',
  '16-bit PCM，音质最好，体积较大': '16-bit PCM — best quality, larger files',
  '体积小': 'Small',
  '便于分享，需本机 FFmpeg 可用': 'Easy to share — requires local FFmpeg',
  '参与导出': 'Included',
  '{n} / {total} 条音轨': '{n} / {total} tracks',
  '导出时长': 'Export length',
  '保存位置': 'Save location',
  '项目内 exports 目录': 'Project exports folder',
  '工作区 exports 目录': 'Workspace exports folder',
  '当前处于独奏模式：未独奏的音轨会按静音导出（所见即所得）。如需导出全部音轨，请先取消独奏。':
    'Solo mode is on: non-soloed tracks are exported as muted (what you hear is what you get). To export all tracks, exit solo first.',
  '{n} 条音轨未能加载预览，仍会按当前参数参与导出；若导出失败请重试或重新分离。':
    '{n} track(s) could not load for preview and will still be exported with current settings; if export fails, retry or separate again.',
  '默认静音的轨道（{names}）不会参与导出。': 'Tracks muted by default ({names}) are excluded from export.',
  '透亮度（高架滤波 3200 Hz，±12 dB）与干湿度（确定性卷积混响，0–100%）在「特效」中调节；10 段图示 EQ 在每轨「EQ」按钮面板中调节（导出 `eq_bands_db`）；全 0 时与旧输出一致。':
    'Brightness (high-shelf 3200 Hz, ±12 dB) and Dry-wet (deterministic convolution reverb, 0–100%) are adjusted in FX; the 10-band graphic EQ is adjusted in each track’s EQ panel (exported as `eq_bands_db`); all-zero matches legacy output.',
  '导出混音': 'Export mix',
  '点击右下角「导出混音」开始；每次导出都会生成新文件，不会覆盖旧导出':
    'Click “Export mix” at the bottom right to start; each export creates a new file and never overwrites old exports.',

  // template: export result / empty
  'RESULT · 导出结果': 'RESULT · Export',
  '导出文件': 'Exported file',
  '导出完成': 'Export complete',
  '时长 {dur} · {fmt}': 'Duration {dur} · {fmt}',
  '复制导出路径': 'Copy export path',
  '复制完整路径': 'Copy full path',
  '相对项目：': 'Relative to project: ',
  '相对工作区：': 'Relative to workspace: ',
  '主音量（Master 推子）': 'Master volume (Master fader)',
  '发声音轨数 / 总音轨数（导出仅包含发声轨）': 'Audible tracks / total tracks (only audible tracks are exported)',
  '导出格式（可在「导出」页签切换 WAV / MP3）': 'Export format (switch WAV / MP3 on the Export tab)',
  '继续调整': 'Keep adjusting',
  '返回混音': 'Back to mixer',
  '还没有导出文件': 'No exported files yet',
  '在「混音」页调好各轨音量、声像、透亮度与干湿度后，点击右下角「{btn}」生成混音文件；导出完成后会显示在这里，可复制路径、在文件夹中显示。':
    'Adjust each track’s volume, pan, brightness and dry-wet in Mixer, then click “{btn}” at the bottom right to render a mix; the result appears here with copy-path and reveal-in-folder actions.',
  '返回混音调整': 'Back to mixer',

  // template: tips
  '互斥': 'Exclusivity',
  '：转换轨与原人声内容重叠，默认静音源人声；对比时可用「S」独奏。':
    ': converted tracks overlap the original vocal, so the source vocal is muted by default; use S (Solo) to compare.',
  '文件模式': 'File mode',
  '：音轨来自你添加的音频文件；移除音轨不会删除工作区原文件。':
    ': tracks come from audio files you added; removing a track does not delete the workspace file.',
  '所见即所得': 'WYSIWYG',
  '：独奏时只有独奏轨参与导出；静音轨会被跳过；透亮度/干湿度与试听使用同一配方。':
    ': in solo mode only soloed tracks are exported; muted tracks are skipped; brightness/dry-wet use the same chain as preview.',
  '防削波': 'Clipping protection',
  '：响度/主音量范围 -24…+24 dB（0 dB 居中）；大幅提升（> +12 dB）可能削波，导出时后端硬限幅 ±1 并在日志告警；多轨叠加过响时适当降低轨道或 Master 推子。':
    ': volume / master volume range -24…+24 dB (0 dB centered); large boosts (> +12 dB) may clip — export hard-limits to ±1 and logs a warning; lower tracks or the Master fader when the mix gets too hot.',
  '内存': 'Memory',
  '：切换页面或项目时会停止播放并释放已解码音频。':
    ': playback stops and decoded audio is released when switching pages or projects.',

  // template: transport / bottom bar / empty
  '停止并回到开头': 'Stop and return to start',
  '播放位置（秒）': 'Playback position (seconds)',
  '播放混音预览': 'Play mix preview',
  '暂停播放': 'Pause playback',
  '发声': 'Audible',
  '格式': 'Format',
  '{n} 轨': '{n} track(s)',
  '独奏模式：仅 {n} 条独奏轨参与导出（所见即所得）': 'Solo mode: only {n} soloed track(s) are exported (WYSIWYG)',
  '查看导出设置与结果': 'View export settings and result',
  '返回混音通道': 'Back to mixer channels',
  '导出面板': 'Export panel',
  '混音面板': 'Mixer panel',
  '请先完成分离，或在混音台工具中添加音频文件。': 'Separate a song first, or add audio files in the Mixer tool.',

  // template: EQ dialog
  '均衡器 · {label}': 'Equalizer · {label}',
  'EQ 已调整': 'EQ adjusted',
  '全 0 dB': 'All 0 dB',
  '10 段图示 EQ · 32 Hz–16 kHz · 每段 ±12 dB（步 0.5）· RBJ peaking Q 1.41 · 实时生效不重启播放；试听与导出同配方（0 dB 段跳过）':
    '10-band graphic EQ · 32 Hz–16 kHz · ±12 dB per band (0.5 steps) · RBJ peaking Q 1.41 · live without restarting playback; preview and export share the same chain (0 dB bands skipped)',
  '关闭均衡器': 'Close equalizer',
  '关闭（Esc）': 'Close (Esc)',
  '{label} 10 段均衡器': '{label} 10-band equalizer',
  '{freq} 频段（dB）': '{freq} band (dB)',
  '先素材/模型，再预设；「清晰去闷」= 125 Hz −1.0 / 250 Hz −2.0 / 500 Hz −1.5 / 1 kHz −0.5 / 2 kHz +1.0 / 4 kHz +3.0 / 8 kHz +2.5 / 16 kHz +2.0 dB，并设 透亮度 +1.5 dB、干湿度 12%（声像/响度不变）；过度提亮可能刺耳（见 docs/DE_FAKE.md）。':
    'Source and model first, then presets. “Clear (de-muffle)” = 125 Hz −1.0 / 250 Hz −2.0 / 500 Hz −1.5 / 1 kHz −0.5 / 2 kHz +1.0 / 4 kHz +3.0 / 8 kHz +2.5 / 16 kHz +2.0 dB, plus Brightness +1.5 dB and Dry-wet 12% (pan/volume unchanged); over-brightening may sound harsh (see docs/DE_FAKE.md).',
  '清晰去闷': 'Clear (de-muffle)',
  '一键「清晰去闷」：10 段 EQ + 透亮度 +1.5 dB + 干湿度 12%（可继续手调；声像/响度不变）':
    'One-click “Clear (de-muffle)”: 10-band EQ + Brightness +1.5 dB + Dry-wet 12% (keep tweaking; pan/volume unchanged)',
  '重置 EQ': 'Reset EQ',
  '仅将 10 段 EQ 归零（不影响响度/声像/透亮度/干湿度）':
    'Zero the 10-band EQ only (keeps volume/pan/brightness/dry-wet)',
  '完成并关闭（Esc）': 'Done — close (Esc)',

  // ToolMixerPage
  'TOOL · 独立使用': 'TOOL · Standalone',
  '添加多个音频文件，实时调节音量、声像、静音与独奏，点击波形跳转试听；调好后导出 WAV / MP3 到工作区 exports。不需要先建项目。':
    'Add multiple audio files, adjust volume, pan, mute and solo in real time, and click the waveform to seek. Export WAV / MP3 to workspace exports — no project needed.',
  '清空音轨': 'Clear tracks',
  '添加音频文件到音轨列表': 'Add audio files to the track list',
  '上传中 {done}/{total}…': 'Uploading {done}/{total}…',
  '添加音频文件': 'Add audio files',
  '运行环境尚未就绪': 'Runtime not ready',
  '混音预览与导出需要本地后端。请先到设置页安装/修复运行环境。':
    'Mix preview and export need the local backend. Install or repair the runtime in Settings first.',
  '本地后端尚未就绪，暂时无法加载音轨与导出。': 'The local backend is not ready — tracks cannot be loaded or exported yet.',
  '把音频文件拖到这里，或点击选择（可多选）': 'Drop audio files here, or click to choose (multiple allowed)',
  '可添加伴奏、人声、转换结果等任意音频文件组成多轨；文件会复制到工作区 uploads，原始文件不会被修改。':
    'Add accompaniment, vocals, converted tracks or any audio files to build a multi-track mix; files are copied into workspace uploads and originals are never modified.',
  '支持 .wav / .mp3 / .flac / .m4a / .aac / .ogg 等常见格式；最多 16 条音轨':
    'Supports .wav / .mp3 / .flac / .m4a / .aac / .ogg and more; up to 16 tracks',
  '选择音频文件（可多选）': 'Choose audio files (multiple)',
  '正在上传 {done} / {total} · {cur}': 'Uploading {done} / {total} · {cur}',
  '多轨实时预览': 'Live multi-track preview',
  '每轨独立音量（dB）、声像、静音、独奏；主音量与播放/暂停/停止；点击任意轨波形跳转。':
    'Per-track volume (dB), pan, mute and solo; master volume and play/pause/stop; click any waveform to seek.',
  '导出到工作区 exports': 'Export to workspace exports',
  '所见即所得：音量、声像、静音、独奏与主音量都会进入导出；支持 WAV / MP3，完成后可在 Finder 显示。':
    'WYSIWYG: volume, pan, mute, solo and master volume all go into the export; WAV / MP3 supported, with reveal-in-Finder when done.',
  '会话自动记住': 'Session auto-save',
  '音轨列表保存在本机会话中，切换页面或刷新后回来可继续；移除音轨只影响列表，不删除工作区原文件。':
    'The track list is saved in local session storage and restored after switching pages or refreshing; removing a track only changes the list and never deletes workspace files.',
  '{n} 条音轨': '{n} track(s)',
  '拖入更多音频文件，或点击添加': 'Drop more audio files here, or click to add',
  '添加': 'Add',
  '上传中 {done}/{total}': 'Uploading {done}/{total}',
  '音轨文件位于工作区 {up}，导出文件位于 {ex}；移除音轨不会删除原文件。如需清理上传副本，可到设置页打开工作区手动管理；临时工具项目可在设置页一键清理。':
    'Track files live in workspace {up} and exports go to {ex}; removing a track does not delete the original file. To clean up uploaded copies, open the workspace from Settings; temporary tool projects can be cleared from Settings in one click.',
  '所选文件已在音轨列表中': 'The selected files are already in the track list',
  '已添加 {n} 条音轨': 'Added {n} track(s)',
  '可在下方调节音量、声像并试听': 'Adjust volume and pan below, then preview.',
  '清空混音台音轨？': 'Clear all mixer tracks?',
  '将移除当前 {n} 条音轨并停止播放。\n\n工作区中的原音频文件不会被删除；需要时可重新添加。':
    'This removes the {n} current track(s) and stops playback.\n\nOriginal audio files in the workspace are not deleted; you can add them again if needed.',
  '已清空音轨列表': 'Track list cleared',
  '工作区原文件保留，可重新添加': 'Workspace files are kept — you can add them again.',

  // mixer-engine
  '还没有可播放的音轨，请等待音频加载完成': 'No playable tracks yet — wait for audio to finish loading',
  '播放失败：{msg}': 'Playback failed: {msg}',
  '跳转失败：{msg}': 'Seek failed: {msg}',
  '音轨源已失效，请重新添加': 'The track source is no longer available — add it again',
  '{n} 条音轨加载失败，其余音轨可正常播放与导出': '{n} track(s) failed to load; other tracks can still play and export',
  '「{label}」：{err}': '“{label}”: {err}',
  '{n} 条音轨加载失败': '{n} track(s) failed to load',
  '已重新加载「{label}」': 'Reloaded “{label}”',
  '「{label}」加载失败：{err}': '“{label}” failed to load: {err}',

  // mix-inputs
  '源人声已删除': 'Source vocal deleted',
  '由「{src}」转换{cp}': 'Converted from “{src}”{cp}',
  '源音轨 · 已生成 {n} 个转换版本（{names}）': 'Source vocal · {n} converted version(s) created ({names})',
  '说话人轨 · 非本人片段已静音，时间轴与原曲对齐': 'Speaker track · non-target segments muted, timeline aligned with the original',
  '多人同时发声的重叠片段，保留它可避免重叠段漏音': 'Overlapping segments where multiple people sing at once — keep it to avoid missing audio in overlaps',
}
