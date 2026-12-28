<script setup lang="ts">
/**
 * Logic-style multi-track mixer (v0.2.2): sub-tabs `混音 | 导出`, full-width channel strips,
 * fixed bottom action bar (transport + export), per-track 透亮度 (brightness_db) & 干湿度 (wet).
 *
 * - project mode: tracks from project stems (`audio`), export via `export_mix.tracks`
 * - files mode:   tracks from workspace files (`audio_file`), export via `export_mix.files`
 * - Channel waveform / transport progress support real pointer scrubbing (v0.2.2): while playing the
 *   transport keeps playing and resumes from the drop point; while paused only the pointer moves.
 * - Export payload is written to `window.__mcLastExport` right before submit for QA/diagnostics; it is
 *   the exact `export_mix` payload (`tracks[]`/`files[]` include `brightness_db` and `wet` 0..1).
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import BottomActionBar from './BottomActionBar.vue'
import JobProgress from './JobProgress.vue'
import SubTabs from './SubTabs.vue'
import Waveform from './Waveform.vue'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import { buildFileTrackInputs, buildProjectTrackInputs } from '@/lib/mix-inputs'
import { useMixerEngine, type MixerTrack } from '@/lib/mixer-engine'
import { clamp, formatDb, formatDuration, formatPan, formatTime, isMacPlatform, kindMeta } from '@/lib/format'
import { app, markExported, refreshState, state } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Project, ToolMixerFile } from '@/lib/types'

const props = withDefaults(
  defineProps<{
    mode: 'project' | 'files'
    contextKey: string
    project?: Project | null
    projectId?: string
    files?: ToolMixerFile[]
  }>(),
  { project: null, projectId: '', files: () => [] },
)

const emit = defineEmits<{
  (e: 'remove-file', id: string): void
  (e: 'exported', result: { path: string; rel: string; duration: number; format: string }): void
}>()

const isProject = computed(() => props.mode === 'project')
const engine = useMixerEngine()
const {
  tracks,
  playing,
  position,
  duration,
  masterGainDb,
  loadingSlow,
  loadingAny,
  loadingCount,
  errorCount,
  playableCount,
  audibleCount,
  soloActive,
  isEffectivelyMuted,
  effectiveGain,
  loadInputs,
  addInputs,
  play,
  pause,
  stop,
  togglePlay,
  seekTo,
  seekRatio,
  setGainDb,
  setPan,
  setBrightnessDb,
  setWet,
  toggleMute,
  toggleSolo,
  toggleTrackPlay,
  resetTrack,
  setMasterGainDb,
  retryTrack,
  removeTrack,
  exportTracks,
} = engine

/* ------------------------------------------------------------ tabs & layout state */

const tab = ref<'mix' | 'export'>('mix')
const tabs = computed(() => [
  { key: 'mix', label: '混音', count: tracks.value.length ? tracks.value.length : undefined, icon: 'sliders' },
  { key: 'export', label: '导出', badge: exportResult.value ? '新' : undefined, badgeClass: 'badge-ok' },
])

const format = ref<'wav' | 'mp3'>('wav')
const exportResult = ref<{ path: string; rel: string; duration: number; format: string } | null>(null)
const revealing = ref(false)
let loadToken = 0
const tpBar = ref<HTMLDivElement | null>(null)

/* ------------------------------------------------------------ scrubbing state */

/** Pointer scrub state: transport progress or a channel waveform. While set, the time/pointer uses `ratio`. */
const scrub = ref<{ source: string; ratio: number } | null>(null)
let scrubEndTimer = 0

const seekDisplay = computed(() => {
  if (scrub.value && duration.value > 0) return clamp(scrub.value.ratio, 0, 1) * duration.value
  return position.value
})
const seekPct = computed(() => (duration.value > 0 ? clamp(seekDisplay.value / duration.value, 0, 1) * 100 : 0))
const seekAriaText = computed(() => `${formatTime(seekDisplay.value, true)} / ${formatTime(duration.value, true)}`)

function clearScrubTimer(): void {
  if (scrubEndTimer) {
    window.clearTimeout(scrubEndTimer)
    scrubEndTimer = 0
  }
}

function beginScrub(source: string, ratio: number): void {
  clearScrubTimer()
  scrub.value = { source, ratio: clamp(ratio, 0, 1) }
}
function updateScrub(source: string, ratio: number): void {
  if (!scrub.value || scrub.value.source !== source) beginScrub(source, ratio)
  else scrub.value = { source, ratio: clamp(ratio, 0, 1) }
}
function cancelScrub(): void {
  clearScrubTimer()
  scrub.value = null
}

/** Finish a scrub: seek to the drop point; playing state is preserved (play continues from there). */
async function endScrub(source: string, ratio: number): Promise<void> {
  const r = clamp(ratio, 0, 1)
  const total = duration.value
  if (!total) {
    cancelScrub()
    return
  }
  clearScrubTimer()
  scrub.value = { source, ratio: r }
  try {
    await seekTo(r * total)
  } catch {
    /* seekTo already toasts */
  }
  scrubEndTimer = window.setTimeout(() => {
    scrubEndTimer = 0
    if (scrub.value && scrub.value.source === source) scrub.value = null
  }, 140)
}

function channelScrubStart(t: MixerTrack, r: number): void {
  beginScrub(t.id, r)
}
function channelScrub(t: MixerTrack, r: number): void {
  updateScrub(t.id, r)
}
function channelScrubEnd(t: MixerTrack, r: number): void {
  void endScrub(t.id, r)
}
/** Keyboard seek on a channel waveform: playing → seek & keep playing; paused → move pointer only. */
function channelSeek(t: MixerTrack, r: number): void {
  if (playing.value) void seekRatio(r)
  else void seekTo(clamp(r, 0, 1) * duration.value)
}

/* ------------------------------------------------------------ transport bar */

function ratioFromEl(el: HTMLElement | null, clientX: number): number {
  if (!el) return 0
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return 0
  return clamp((clientX - rect.left) / rect.width, 0, 1)
}

function onTpPointerDown(e: PointerEvent): void {
  if (playDisabled.value || e.button > 0) return
  e.preventDefault()
  try {
    tpBar.value?.setPointerCapture(e.pointerId)
  } catch {
    /* ignore */
  }
  beginScrub('transport', ratioFromEl(tpBar.value, e.clientX))
}
function onTpPointerMove(e: PointerEvent): void {
  if (!scrub.value || scrub.value.source !== 'transport') return
  e.preventDefault()
  updateScrub('transport', ratioFromEl(tpBar.value, e.clientX))
}
function onTpPointerUp(e: PointerEvent): void {
  if (!scrub.value || scrub.value.source !== 'transport') return
  try {
    tpBar.value?.releasePointerCapture(e.pointerId)
  } catch {
    /* ignore */
  }
  void endScrub('transport', ratioFromEl(tpBar.value, e.clientX))
}
function onTpPointerCancel(): void {
  if (scrub.value && scrub.value.source === 'transport') cancelScrub()
}
function onTpLostCapture(): void {
  if (scrub.value && scrub.value.source === 'transport') cancelScrub()
}
function onTpKeydown(e: KeyboardEvent): void {
  if (playDisabled.value || !duration.value) return
  const cur = clamp(seekDisplay.value / duration.value, 0, 1)
  let next: number | null = null
  if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') next = clamp(cur - 0.02, 0, 1)
  else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') next = clamp(cur + 0.02, 0, 1)
  else if (e.key === 'PageDown') next = clamp(cur - 0.1, 0, 1)
  else if (e.key === 'PageUp') next = clamp(cur + 0.1, 0, 1)
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = 1
  if (next == null) return
  e.preventDefault()
  // Playing: seek in place (stays playing); paused: only move the pointer.
  if (playing.value) void seekRatio(next)
  else void seekTo(next * duration.value)
}

/* ------------------------------------------------------------ export */

const exportRunner = useTaskRunner({
  task: 'export_mix',
  onDone(job) {
    handleExportDone(job)
  },
})
const exportJob = computed(() => exportRunner.job.value)
const exportBusy = computed(() => exportRunner.isBusy.value)
const soloCount = computed(() => tracks.value.filter((t) => t.solo).length)
const playDisabled = computed(() => loadingAny.value || playableCount.value === 0)
const playDisabledReason = computed(() => {
  if (loadingAny.value) return `正在加载音频（${tracks.value.length - loadingCount.value} / ${tracks.value.length}），请稍候`
  if (errorCount.value > 0 && playableCount.value === 0) return '所有音轨加载失败，请重试或重新分离'
  if (playableCount.value === 0) return '没有可播放的音轨'
  return ''
})

const hasConverted = computed(() => tracks.value.some((t) => t.kind === 'converted'))
const mutedSourceNames = computed(() => tracks.value.filter((t) => t.defaultMuted && t.kind !== 'converted').map((t) => t.label))
const mutedOlderConverted = computed(() => tracks.value.filter((t) => t.defaultMuted && t.kind === 'converted').map((t) => t.label))

const exportBlockReason = computed(() => {
  if (!tracks.value.length) return '还没有可混合的音轨'
  if (loadingAny.value) return `正在加载音频（${tracks.value.length - loadingCount.value} / ${tracks.value.length}），请稍候`
  if (exportBusy.value) return '正在导出，请稍候…'
  if (audibleCount.value === 0) return '所有音轨都处于静音状态（或独奏模式下没有可导出音轨），请先取消静音'
  if (!isProject.value && !props.files.length) return '还没有添加音频文件'
  return ''
})
const canExport = computed(() => !exportBlockReason.value)
const exportButtonLabel = computed(() => `导出混音（${format.value.toUpperCase()}）`)
const exportButtonTitle = computed(() => (canExport.value ? exportButtonLabel.value : exportBlockReason.value || exportButtonLabel.value))
const revealLabel = computed(() => (isMacPlatform(app.platform || state.value.platform) ? '在 Finder 显示' : '在文件夹中显示'))
const actionsLocked = computed(() => exportBusy.value || loadingAny.value)

/* ------------------------------------------------------------ input loading / syncing */

function projectInputs() {
  if (!props.project) return []
  return buildProjectTrackInputs(props.project, state.value)
}

async function reloadProject(): Promise<void> {
  const seq = ++loadToken
  if (seq !== loadToken) return
  exportResult.value = null
  cancelScrub()
  await loadInputs(projectInputs())
}

async function syncFiles(): Promise<void> {
  const seq = loadToken
  const files = props.files || []
  const currentIds = tracks.value.map((t) => t.id)
  const nextIds = files.map((f) => f.id)
  const removed = currentIds.filter((id) => !nextIds.includes(id))
  const added = files.filter((f) => !currentIds.includes(f.id))
  if (!nextIds.length) {
    stop()
    exportResult.value = null
    cancelScrub()
    await loadInputs([])
    return
  }
  if (removed.length) {
    for (const id of removed) await removeTrack(id)
  }
  if (added.length && seq === loadToken) {
    await addInputs(buildFileTrackInputs(added))
  }
}

watch(
  () => props.contextKey,
  (key, old) => {
    if (old && key !== old) {
      exportResult.value = null
      cancelScrub()
      tab.value = 'mix'
    }
    if (isProject.value) void reloadProject()
  },
  { immediate: true },
)

watch(
  () => (isProject.value ? '' : (props.files || []).map((f) => f.id).join('|')),
  () => {
    if (!isProject.value) void syncFiles()
  },
)

/* ------------------------------------------------------------ transport actions */

function trackProgress(t: MixerTrack): number {
  const total = t.buffer?.duration || t.duration || duration.value || 0
  if (total <= 0) return 0
  return clamp(position.value / total, 0, 1)
}
function onStop(): void {
  cancelScrub()
  stop()
}
async function onPlayPause(): Promise<void> {
  if (playDisabled.value) {
    if (playDisabledReason.value) toast.warning(playDisabledReason.value)
    return
  }
  await togglePlay()
}

function onGainInput(t: MixerTrack, e: Event): void {
  setGainDb(t.id, Number((e.target as HTMLInputElement).value))
}
function onPanInput(t: MixerTrack, e: Event): void {
  setPan(t.id, Number((e.target as HTMLInputElement).value))
}
function onBrightnessInput(t: MixerTrack, e: Event): void {
  setBrightnessDb(t.id, Number((e.target as HTMLInputElement).value))
}
/** UI slider is 0..100 %; engine/export store 0..1. */
function onWetInput(t: MixerTrack, e: Event): void {
  setWet(t.id, Number((e.target as HTMLInputElement).value) / 100)
}
function onMasterInput(e: Event): void {
  setMasterGainDb(Number((e.target as HTMLInputElement).value))
}
function gainFill(db: number): string {
  return `${clamp(((db + 60) / 66) * 100, 0, 100)}%`
}
function panFill(pan: number): string {
  return `${clamp(((pan + 1) / 2) * 100, 0, 100)}%`
}
function brightnessFill(db: number): string {
  return `${clamp(((db + 12) / 24) * 100, 0, 100)}%`
}
function brightnessLabel(db: number): string {
  const n = Math.round((Number(db) || 0) * 10) / 10
  return `${n > 0 ? '+' : ''}${n.toFixed(1)} dB`
}
function wetPct(wet: number): number {
  return Math.round(clamp(Number(wet) || 0, 0, 1) * 100)
}
function wetFill(wet: number): string {
  return `${wetPct(wet)}%`
}
function wetLabel(wet: number): string {
  return `${wetPct(wet)}%`
}
function isChannelDefault(t: MixerTrack): boolean {
  return t.gainDb === 0 && t.pan === 0 && t.brightnessDb === 0 && t.wet === 0
}
function trackPlayingAlone(t: MixerTrack): boolean {
  return playing.value && t.solo && soloCount.value === 1
}
function trackChip(t: MixerTrack): { text: string; cls: string } | null {
  if (t.error) return { text: '加载失败', cls: 'badge-danger' }
  if (t.loading) return { text: '加载中', cls: 'badge-info' }
  if (t.solo) return { text: '独奏中', cls: 'badge-accent' }
  if (t.muted) return { text: '已静音', cls: 'badge-neutral' }
  if (soloActive.value && !t.solo) return { text: '被独奏静音', cls: 'badge-neutral' }
  return null
}
function kindStyle(t: MixerTrack) {
  const m = kindMeta(t.kind)
  return { color: m.color, background: `${m.color}1f`, borderColor: `${m.color}45` }
}
function meterOn(t: MixerTrack, seg: number): boolean {
  if (isEffectivelyMuted(t)) return false
  const eff = effectiveGain(t)
  const base = clamp((eff + 60) / 66, 0, 1)
  const lift = playing.value ? 0.22 : 0.08
  return seg / 12 <= clamp(base * 0.78 + lift, 0, 1)
}
function masterMeterOn(seg: number): boolean {
  const base = clamp((masterGainDb.value + 60) / 66, 0, 1)
  const lift = playing.value ? 0.22 : 0.08
  return seg / 12 <= clamp(base * 0.78 + lift, 0, 1)
}

/* ------------------------------------------------------------ remove track */

async function onDeleteTrack(t: MixerTrack): Promise<void> {
  if (actionsLocked.value) {
    toast.warning(exportBusy.value ? '正在导出，暂不能删除音轨' : '音频加载中，暂不能删除音轨')
    return
  }
  if (isProject.value) {
    if (!props.projectId) return
    const ok = await confirmDialog({
      title: `删除音轨「${t.label}」？`,
      message:
        t.kind === 'converted'
          ? '该转换版本会从项目中移除，且无法恢复；源人声不受影响。'
          : '音频文件会从项目与磁盘移除，且无法恢复；由它转换出的版本也会一并删除。',
      confirmText: '删除音轨',
      danger: true,
    })
    if (!ok) return
    try {
      await call('delete_stem', props.projectId, t.id)
      await removeTrack(t.id)
      await refreshState({ silent: true, force: true })
      if (!tracks.value.length) onStop()
      toast.success(`已删除音轨「${t.label}」`)
    } catch {
      /* call() already toasted */
    }
  } else {
    emit('remove-file', t.id)
    toast.success(`已移除音轨「${t.label}」`)
  }
}

/* ------------------------------------------------------------ export */

function fileNameOf(path: string): string {
  return (path || '').split(/[\\/]/).pop() || path
}
function formatFromPath(path: string): 'wav' | 'mp3' {
  return /\.mp3$/i.test(path || '') ? 'mp3' : 'wav'
}

function handleExportDone(job: Job): void {
  const res = (job.result || {}) as { rel?: string; path?: string; duration?: number; format?: string }
  const path = typeof res.path === 'string' ? res.path : ''
  const rel = typeof res.rel === 'string' ? res.rel : ''
  if (!path && !rel) {
    toast.info('导出任务已完成，但未返回文件路径', '请到任务中心展开日志，或在工作区 exports 目录查看')
    return
  }
  const fmt = res.format === 'mp3' ? 'mp3' : formatFromPath(path || rel)
  exportResult.value = { path: path || rel, rel, duration: Number(res.duration) || 0, format: fmt }
  if (isProject.value && props.projectId) markExported(props.projectId)
  emit('exported', exportResult.value!)
  toast.success('混音导出完成', path || rel)
  tab.value = 'export'
  void nextTick(() => document.getElementById(`export-result-${props.contextKey}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }))
}

async function onExport(): Promise<void> {
  if (exportBlockReason.value) {
    toast.warning(exportBlockReason.value)
    return
  }
  exportResult.value = null
  const payloadTracks = exportTracks()
  const master = Math.round(masterGainDb.value * 10) / 10
  let payload: Record<string, unknown>
  if (isProject.value) {
    if (!props.projectId) return
    payload = {
      project_id: props.projectId,
      tracks: payloadTracks.map((t) => ({
        stem_id: t.id,
        gain_db: t.gain_db,
        pan: t.pan,
        muted: t.muted,
        brightness_db: t.brightness_db,
        wet: t.wet,
      })),
      format: format.value,
      master_gain_db: master,
    }
  } else {
    const pathById = new Map((props.files || []).map((f) => [f.id, f.path]))
    const files = payloadTracks
      .map((t) => ({
        path: pathById.get(t.id) || '',
        gain_db: t.gain_db,
        pan: t.pan,
        muted: t.muted,
        brightness_db: t.brightness_db,
        wet: t.wet,
      }))
      .filter((f) => !!f.path)
    if (!files.length) {
      toast.warning('没有可导出的音频文件')
      return
    }
    payload = { files, format: format.value, master_gain_db: master }
  }
  // QA/diagnostics: exact export_mix payload (window.musicCover.api is frozen, so expose it here).
  try {
    ;(window as unknown as { __mcLastExport?: unknown }).__mcLastExport = {
      mode: props.mode,
      payload,
      at: new Date().toISOString(),
    }
  } catch {
    /* ignore */
  }
  tab.value = 'export'
  await exportRunner.submit(payload)
  void nextTick(() => document.getElementById(`export-result-${props.contextKey}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }))
}

async function onReveal(): Promise<void> {
  const target = exportResult.value?.path || exportResult.value?.rel
  if (!target || revealing.value) return
  revealing.value = true
  try {
    const ok = await call<boolean>('reveal', target)
    if (ok === false) toast.warning('无法在文件夹中显示', '文件可能已被移动或清理：' + target)
    else toast.success('已在文件夹中显示', target)
  } catch {
    /* call() already toasted */
  } finally {
    revealing.value = false
  }
}

async function copyPath(): Promise<void> {
  const target = exportResult.value?.path || exportResult.value?.rel || ''
  if (!target) return
  try {
    await navigator.clipboard.writeText(target)
    toast.success('已复制路径')
  } catch {
    toast.warning('复制失败，请手动选择路径文本复制')
  }
}

onMounted(() => {
  if (isProject.value) void reloadProject()
  else void syncFiles()
})

onBeforeUnmount(() => {
  loadToken++
  cancelScrub()
  exportResult.value = null
})
</script>

<template>
  <div class="mix-wb">
    <!-- project mutex notice (full width, above tabs) -->
    <div v-if="isProject && hasConverted" class="callout accent conv-notice">
      <AppIcon name="info" :size="15" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">转换轨与源人声内容重叠，已默认静音源人声</div>
        <div>
          已默认保留最新的转换轨，并静音源人声{{ mutedSourceNames.length ? `（${mutedSourceNames.join('、')}）` : '' }}{{ mutedOlderConverted.length ? `及较早的转换版本（${mutedOlderConverted.join('、')}）` : '' }}，避免原声与转换声同时叠加。
          可随时取消静音或使用「S 独奏」对比；导出按当前静音 / 独奏状态计算。
        </div>
      </div>
    </div>

    <!-- loading / errors -->
    <div v-if="loadingAny" class="loading-strip card">
      <div class="row" style="flex: 1; min-width: 0">
        <span class="spinner" />
        <span class="ls-text">正在加载音频 {{ tracks.length - loadingCount }} / {{ tracks.length }} · 首次加载需轻量转码与解码</span>
        <span v-if="loadingSlow" class="ls-hint"><AppIcon name="info" :size="12" /> 音频较长时可能需要十几秒，请稍候…</span>
      </div>
      <div class="progress thin ls-progress">
        <div class="progress-bar running" :style="{ width: `${tracks.length ? Math.max(4, ((tracks.length - loadingCount) / tracks.length) * 100) : 0}%` }" />
      </div>
    </div>
    <div v-else-if="errorCount > 0" class="callout warn">
      <AppIcon name="alert" :size="15" class="callout-icon" />
      <div class="callout-body">
        {{ errorCount }} 条音轨预览加载失败（已跳过播放，仍按当前参数参与导出）；其余音轨可正常播放。可在对应通道条上点击「重试」。
      </div>
    </div>

    <template v-if="tracks.length">
      <!-- sub tabs: 混音 | 导出 -->
      <SubTabs v-model="tab" :tabs="tabs" testid-prefix="mixer" aria-label="混音子页签" />

      <!-- ============================== MIX PANEL ============================== -->
      <section v-if="tab === 'mix'" id="subtab-panel-mix" class="subtab-panel" role="tabpanel" aria-labelledby="subtab-mix" data-testid="subtab-panel-mix">
        <div class="channels" role="group" aria-label="混音通道条">
          <article
            v-for="t in tracks"
            :key="t.id"
            class="channel channel-strip"
            :class="{
              'is-muted': isEffectivelyMuted(t),
              'is-solo': t.solo,
              'is-error': !!t.error,
              'is-loading': t.loading,
              'is-conv': t.kind === 'converted',
            }"
            :aria-label="`通道 ${t.label}`"
            :data-testid="'channel'"
            :data-track-id="t.id"
            :data-kind="t.kind"
            :data-playing="playing && !isEffectivelyMuted(t) ? 'true' : 'false'"
          >
            <div class="ch-top">
              <span class="ch-color" :style="{ background: kindMeta(t.kind).color }" aria-hidden="true" />
              <span class="ch-name" :title="t.label">{{ t.label }}</span>
              <button
                type="button"
                class="ch-del"
                :disabled="actionsLocked"
                :aria-label="`${isProject ? '删除音轨' : '移除音轨'} ${t.label}`"
                :title="actionsLocked ? '任务运行中，暂不能移除' : isProject ? '从项目中删除此音轨' : '从混音移除（文件仍保留在工作区）'"
                @click="onDeleteTrack(t)"
              >
                <AppIcon name="trash" :size="12" />
              </button>
            </div>
            <div class="ch-sub" :title="t.subtitle || kindMeta(t.kind).desc">{{ t.subtitle || kindMeta(t.kind).desc }}</div>
            <div class="ch-tags">
              <span class="kind-badge" :style="kindStyle(t)"><span class="kd-dot" />{{ kindMeta(t.kind).label }}</span>
              <span v-if="trackChip(t)" class="badge" :class="trackChip(t)?.cls">{{ trackChip(t)?.text }}</span>
              <span v-if="t.defaultMuted && !t.muted" class="badge badge-warn" title="源人声已开启，与转换版本叠加">叠加</span>
            </div>

            <div class="ch-ms">
              <button
                type="button"
                class="ms-btn ms-m"
                :class="{ active: t.muted }"
                :aria-pressed="t.muted"
                :aria-label="`${t.muted ? '取消静音' : '静音'} ${t.label}`"
                :title="t.muted ? '取消静音 (M)' : '静音 (M)'"
                @click="toggleMute(t.id)"
              >
                M
              </button>
              <button
                type="button"
                class="ms-btn ms-s"
                :class="{ active: t.solo }"
                :aria-pressed="t.solo"
                :aria-label="`${t.solo ? '取消独奏' : '独奏'} ${t.label}`"
                :title="t.solo ? '取消独奏 (S)' : '独奏 (S)'"
                @click="toggleSolo(t.id)"
              >
                S
              </button>
              <button
                type="button"
                class="ms-btn ms-play"
                :class="{ active: trackPlayingAlone(t) }"
                :disabled="playDisabled || t.loading || !!t.error"
                :aria-label="`${trackPlayingAlone(t) ? '暂停' : '独奏试听'} ${t.label}`"
                :title="playDisabled ? playDisabledReason : '独奏试听此轨'"
                @click="toggleTrackPlay(t.id)"
              >
                <AppIcon :name="trackPlayingAlone(t) ? 'pause' : 'play'" :size="11" />
              </button>
            </div>

            <div class="ch-pan">
              <span class="ch-mini-label">Pan</span>
              <input
                class="range ch-pan-range"
                type="range"
                min="-1"
                max="1"
                step="0.05"
                :value="t.pan"
                :style="{ '--fill': panFill(t.pan) }"
                :disabled="t.loading"
                :aria-label="`${t.label} 声像（左 -1 到右 +1）`"
                @input="onPanInput(t, $event)"
              />
              <span class="ch-val num">{{ formatPan(t.pan) }}</span>
            </div>

            <!-- v0.2.2 tone controls: 透亮度 (-12..+12 dB) / 干湿度 (0..100%) -->
            <div class="ch-tone">
              <span class="ch-mini-label ch-tone-label">透亮度</span>
              <input
                class="range ch-tone-range"
                type="range"
                min="-12"
                max="12"
                step="0.5"
                :value="t.brightnessDb"
                :style="{ '--fill': brightnessFill(t.brightnessDb) }"
                :disabled="t.loading"
                aria-label="透亮度（dB）"
                data-testid="mixer-tone-brightness"
                :data-track-id="t.id"
                :data-value="t.brightnessDb"
                @input="onBrightnessInput(t, $event)"
              />
              <span class="ch-val ch-tone-val num" data-testid="mixer-tone-brightness-value" :data-track-id="t.id">{{ brightnessLabel(t.brightnessDb) }}</span>
            </div>
            <div class="ch-tone">
              <span class="ch-mini-label ch-tone-label">干湿度</span>
              <input
                class="range ch-tone-range"
                type="range"
                min="0"
                max="100"
                step="1"
                :value="wetPct(t.wet)"
                :style="{ '--fill': wetFill(t.wet) }"
                :disabled="t.loading"
                aria-label="干湿度（%）"
                data-testid="mixer-tone-wet"
                :data-track-id="t.id"
                :data-value="wetPct(t.wet)"
                @input="onWetInput(t, $event)"
              />
              <span class="ch-val ch-tone-val num" data-testid="mixer-tone-wet-value" :data-track-id="t.id">{{ wetLabel(t.wet) }}</span>
            </div>

            <div class="ch-fader-area">
              <div class="ch-meter level-meter" :class="{ muted: isEffectivelyMuted(t) }" aria-hidden="true">
                <span v-for="n in 12" :key="n" class="meter-seg" :class="{ on: meterOn(t, n), hot: n >= 10 && meterOn(t, n) }" />
              </div>
              <div class="ch-fader-wrap">
                <input
                  class="ch-fader fader"
                  type="range"
                  min="-60"
                  max="6"
                  step="0.5"
                  :value="t.gainDb"
                  :style="{ '--fill': gainFill(t.gainDb) }"
                  :disabled="t.loading"
                  :aria-label="`${t.label} 音量（dB）`"
                  @input="onGainInput(t, $event)"
                />
              </div>
            </div>
            <div class="ch-db num">{{ formatDb(t.gainDb) }}</div>

            <div class="ch-wave">
              <template v-if="t.loading">
                <div class="skeleton" style="height: 34px; width: 100%" />
              </template>
              <template v-else-if="t.error">
                <div class="ch-err">
                  <AppIcon name="alert" :size="13" />
                  <span class="ch-err-text" :title="t.error">加载失败</span>
                  <button type="button" class="ch-retry" @click="retryTrack(t.id)">重试</button>
                </div>
              </template>
              <Waveform
                v-else
                :peaks="t.peaks"
                :progress="trackProgress(t)"
                :height="34"
                :interactive="true"
                :playing="playing && !isEffectivelyMuted(t)"
                :duration="t.buffer?.duration || t.duration || duration"
                :accent="kindMeta(t.kind).color === '#98989d' ? '#6ab4ff' : kindMeta(t.kind).color"
                :accent2="kindMeta(t.kind).color"
                :dim="isEffectivelyMuted(t)"
                :track-id="t.id"
                :kind="t.kind"
                :aria-label="`${t.label} 波形（可拖动定位）`"
                @scrub-start="(r: number) => channelScrubStart(t, r)"
                @scrub="(r: number) => channelScrub(t, r)"
                @scrub-end="(r: number) => channelScrubEnd(t, r)"
                @scrub-cancel="cancelScrub"
                @seek="(r: number) => channelSeek(t, r)"
              />
            </div>
            <button
              type="button"
              class="ch-reset"
              data-testid="channel-reset"
              :disabled="t.loading || isChannelDefault(t)"
              :aria-label="`重置 ${t.label} 音量、声像、透亮度与干湿度`"
              :title="`重置 ${t.label}：音量 0 / 声像居中 / 透亮度 0 dB / 干湿度 0%`"
              @click="resetTrack(t.id)"
            >
              重置
            </button>
          </article>

          <!-- master output strip -->
          <article class="channel channel-strip master" aria-label="主输出通道 Master" data-testid="channel-master" data-kind="master">
            <div class="ch-top">
              <span class="ch-color master-dot" aria-hidden="true" />
              <span class="ch-name">Master</span>
            </div>
            <div class="ch-sub">主输出 · 立体声</div>
            <div class="ch-tags">
              <span class="badge badge-neutral">OUT</span>
              <span class="badge badge-neutral">L / R</span>
            </div>
            <div class="ch-ms">
              <span class="master-tag" title="主输出通道不带 M/S；请在各轨道上操作">MASTER</span>
            </div>
            <div class="ch-pan">
              <span class="ch-mini-label">Pan</span>
              <span class="ch-val">Stereo</span>
            </div>
            <div class="ch-tone ch-tone-master">
              <span class="ch-mini-label ch-tone-label">音色</span>
              <span class="ch-tone-note">在各轨道调节</span>
            </div>
            <div class="ch-tone ch-tone-master">
              <span class="ch-mini-label ch-tone-label">干湿</span>
              <span class="ch-tone-note">在各轨道调节</span>
            </div>
            <div class="ch-fader-area">
              <div class="ch-meter level-meter" aria-hidden="true">
                <span v-for="n in 12" :key="n" class="meter-seg" :class="{ on: masterMeterOn(n), hot: n >= 10 && masterMeterOn(n) }" />
              </div>
              <div class="ch-fader-wrap">
                <input
                  class="ch-fader fader"
                  type="range"
                  min="-60"
                  max="6"
                  step="0.5"
                  :value="masterGainDb"
                  :style="{ '--fill': gainFill(masterGainDb) }"
                  aria-label="主音量（dB）"
                  @input="onMasterInput"
                />
              </div>
            </div>
            <div class="ch-db num">{{ formatDb(masterGainDb) }}</div>
            <div class="ch-wave master-info">
              <div class="master-time num">{{ formatTime(seekDisplay, true) }}</div>
              <div class="master-total num">/ {{ formatTime(duration, true) }}</div>
            </div>
            <span class="ch-reset master-tip">导出按当前推子与 M/S 状态计算</span>
          </article>
        </div>

        <div class="mixer-hint">
          <AppIcon name="info" :size="12" />
          每轨可「试听」（独奏该轨）、M 静音、S 独奏；拖动推子 / Pan / 透亮度 / 干湿度实时试听；点击或拖动轨道波形跳转播放位置；「重置」一键还原该轨音量 / 声像 / 透亮度 / 干湿度。独奏时仅独奏轨参与导出（所见即所得）。
        </div>
      </section>

      <!-- ============================== EXPORT PANEL ============================== -->
      <section v-else id="subtab-panel-export" class="subtab-panel export-panel" role="tabpanel" aria-labelledby="subtab-export" data-testid="subtab-panel-export">
        <div class="equal-grid cols-2 export-grid">
          <!-- export settings -->
          <section class="card card-pad export-card">
            <div class="eyebrow">EXPORT · 导出设置</div>
            <div class="page-section-title"><AppIcon name="download" :size="15" /> 导出格式与范围</div>
            <div class="panel-sub">
              {{ isProject ? '由本地引擎用原始音轨做硬性混音，保存在当前项目的 exports 目录。' : '由本地引擎把工作区音频文件做硬性混音，保存在工作区 exports 目录。' }}
              按当前音量 / 声像 / 透亮度 / 干湿度 / 静音 / 独奏 / 主音量计算，与试听一致。
            </div>

            <div class="format-row" role="radiogroup" aria-label="导出格式">
              <label class="format-opt" :class="{ selected: format === 'wav' }">
                <input v-model="format" class="sr-only" type="radio" name="export-format" value="wav" />
                <span class="fo-radio" aria-hidden="true" />
                <span class="fo-body">
                  <span class="fo-title">WAV <span class="fo-tag">无损</span></span>
                  <span class="fo-desc">16-bit PCM，音质最好，体积较大</span>
                </span>
              </label>
              <label class="format-opt" :class="{ selected: format === 'mp3' }">
                <input v-model="format" class="sr-only" type="radio" name="export-format" value="mp3" />
                <span class="fo-radio" aria-hidden="true" />
                <span class="fo-body">
                  <span class="fo-title">MP3 <span class="fo-tag">体积小</span></span>
                  <span class="fo-desc">便于分享，需本机 FFmpeg 可用</span>
                </span>
              </label>
            </div>

            <div class="export-stats">
              <div class="es-row"><span>参与导出</span><span class="num">{{ audibleCount }} / {{ tracks.length }} 条音轨</span></div>
              <div class="es-row"><span>主音量</span><span class="num">{{ formatDb(masterGainDb) }}</span></div>
              <div class="es-row"><span>导出时长</span><span class="num">{{ formatDuration(duration) }}</span></div>
              <div class="es-row"><span>保存位置</span><span>{{ isProject ? '项目内 exports 目录' : '工作区 exports 目录' }}</span></div>
            </div>

            <div v-if="soloActive" class="callout warn">
              <AppIcon name="headphones" :size="14" class="callout-icon" />
              <div class="callout-body">当前处于独奏模式：未独奏的音轨会按静音导出（所见即所得）。如需导出全部音轨，请先取消独奏。</div>
            </div>
            <div v-else-if="errorCount > 0 && playableCount > 0" class="callout warn">
              <AppIcon name="alert" :size="14" class="callout-icon" />
              <div class="callout-body">{{ errorCount }} 条音轨未能加载预览，仍会按当前参数参与导出；若导出失败请重试或重新分离。</div>
            </div>
            <div v-if="isProject && mutedSourceNames.length" class="export-note">
              <AppIcon name="info" :size="12" /> 默认静音的轨道（{{ [...mutedSourceNames, ...mutedOlderConverted].join('、') }}）不会参与导出。
            </div>
            <div class="export-tone-note">
              <AppIcon name="sliders" :size="12" />
              <span>透亮度（高架滤波 3200 Hz，±12 dB）与干湿度（确定性卷积混响，0–100%）在「混音」页每轨调节；0 dB / 0% 时与旧输出一致。</span>
            </div>

            <JobProgress v-if="exportJob" :job="exportJob" title="导出混音" compact />

            <div class="export-block-hint" :class="{ ok: canExport }">
              <AppIcon :name="canExport ? 'info' : 'alert'" :size="12" />
              {{ canExport ? '点击右下角「导出混音」开始；每次导出都会生成新文件，不会覆盖旧导出' : exportBlockReason }}
            </div>
          </section>

          <!-- export result -->
          <section class="card card-pad export-result-card">
            <div class="eyebrow">RESULT · 导出结果</div>
            <div class="page-section-title">
              <AppIcon name="check" :size="15" /> 导出文件
              <span v-if="exportResult" class="badge badge-ok">已导出</span>
            </div>

            <div v-if="exportResult" :id="`export-result-${contextKey}`" class="export-result">
              <div class="er-head">
                <div class="er-icon"><AppIcon name="check" :size="14" :stroke-width="2.4" /></div>
                <div class="er-title-wrap">
                  <div class="er-title">导出完成</div>
                  <div class="er-sub">时长 {{ formatDuration(exportResult.duration) }} · {{ exportResult.format.toUpperCase() }}</div>
                </div>
              </div>
              <div class="er-file mono" :title="exportResult.path">{{ fileNameOf(exportResult.path) }}</div>
              <div class="path-box">
                <div class="path-text">{{ exportResult.path || exportResult.rel }}</div>
                <button type="button" class="icon-btn btn-sm" aria-label="复制导出路径" title="复制完整路径" @click="copyPath">
                  <AppIcon name="copy" :size="12" />
                </button>
              </div>
              <div v-if="exportResult.rel" class="er-rel">相对{{ isProject ? '项目' : '工作区' }}：<span class="mono break">{{ exportResult.rel }}</span></div>
              <div class="er-actions">
                <button type="button" class="btn btn-primary btn-sm" :disabled="revealing" @click="onReveal">
                  <span v-if="revealing" class="spinner on-solid" />
                  <AppIcon v-else name="folderOpen" :size="12" /> {{ revealLabel }}
                </button>
                <button type="button" class="btn btn-sm" @click="exportResult = null">继续调整</button>
                <button type="button" class="btn btn-sm btn-ghost" @click="tab = 'mix'">
                  <AppIcon name="mixer" :size="12" /> 返回混音
                </button>
              </div>
            </div>
            <div v-else class="export-empty">
              <div class="export-empty-icon"><AppIcon name="download" :size="24" /></div>
              <div class="empty-title">还没有导出文件</div>
              <div class="empty-desc">
                在「混音」页调好各轨音量、声像、透亮度与干湿度后，点击右下角「{{ exportButtonLabel }}」生成混音文件；导出完成后会显示在这里，可复制路径、在文件夹中显示。
              </div>
              <div class="empty-actions">
                <button type="button" class="btn" @click="tab = 'mix'">
                  <AppIcon name="mixer" :size="14" /> 返回混音调整
                </button>
              </div>
            </div>

            <ul class="tips-list">
              <li v-if="isProject"><b>互斥</b>：转换轨与原人声内容重叠，默认静音源人声；对比时可用「S」独奏。</li>
              <li v-else><b>文件模式</b>：音轨来自你添加的音频文件；移除音轨不会删除工作区原文件。</li>
              <li><b>所见即所得</b>：独奏时只有独奏轨参与导出；静音轨会被跳过；透亮度/干湿度与试听使用同一配方。</li>
              <li><b>防削波</b>：多轨叠加过响时，适当降低轨道或 Master 推子后再导出。</li>
              <li><b>内存</b>：切换页面或项目时会停止播放并释放已解码音频。</li>
            </ul>
          </section>
        </div>
      </section>

      <!-- ============================== FIXED BOTTOM ACTION BAR ============================== -->
      <BottomActionBar
        :primary-label="exportButtonLabel"
        :primary-loading="exportBusy"
        primary-loading-label="正在导出…"
        :primary-disabled="!canExport"
        :primary-title="exportButtonTitle"
        primary-icon="download"
        @primary="onExport"
      >
        <template #summary>
          <div class="tp-bar" data-testid="transport" :data-playing="playing ? 'true' : 'false'">
            <button
              type="button"
              class="tp-btn tp-play"
              data-testid="transport-play"
              :class="{ playing }"
              :disabled="playDisabled"
              :aria-label="playing ? '暂停' : '播放'"
              :title="playDisabled ? playDisabledReason : playing ? '暂停播放' : '播放混音预览'"
              @click="onPlayPause"
            >
              <AppIcon :name="playing ? 'pause' : 'play'" :size="15" />
            </button>
            <button
              type="button"
              class="tp-btn"
              data-testid="transport-stop"
              :disabled="!playing && position === 0"
              aria-label="停止并回到开头"
              title="停止并回到开头"
              @click="onStop"
            >
              <AppIcon name="stop" :size="12" />
            </button>
            <div class="tp-time">
              <span class="tp-now num" data-testid="transport-time">{{ formatTime(seekDisplay, true) }}</span>
              <span class="tp-sep">/</span>
              <span class="tp-total num" data-testid="transport-total">{{ formatTime(duration, true) }}</span>
            </div>
            <div
              ref="tpBar"
              class="tp-seek"
              data-testid="transport-progress"
              role="slider"
              tabindex="0"
              aria-label="播放位置（秒）"
              aria-valuemin="0"
              :aria-valuemax="Number(duration.toFixed(2))"
              :aria-valuenow="Number(seekDisplay.toFixed(2))"
              :aria-valuetext="seekAriaText"
              :data-progress="duration > 0 ? (seekDisplay / duration).toFixed(3) : '0.000'"
              :data-dragging="scrub && scrub.source === 'transport' ? 'true' : 'false'"
              :data-playing="playing ? 'true' : 'false'"
              @pointerdown="onTpPointerDown"
              @pointermove="onTpPointerMove"
              @pointerup="onTpPointerUp"
              @pointercancel="onTpPointerCancel"
              @lostpointercapture="onTpLostCapture"
              @keydown="onTpKeydown"
            >
              <div class="tp-track">
                <div class="tp-fill" :style="{ width: `${seekPct}%` }" />
                <div class="tp-knob" :style="{ left: `${seekPct}%` }" />
              </div>
            </div>
            <span v-if="playing" class="tp-playing" data-testid="transport-playing"><span class="eq"><i /><i /><i /></span></span>
            <span v-if="soloActive" class="badge badge-accent tp-chip"><AppIcon name="headphones" :size="11" /> 独奏</span>
            <span class="tp-count num tp-chip">{{ audibleCount }} / {{ tracks.length }} 条发声</span>
          </div>
        </template>
        <template #actions>
          <button type="button" class="btn btn-sm btn-ghost tp-switch" :title="tab === 'mix' ? '查看导出设置与结果' : '返回混音通道'" @click="tab = tab === 'mix' ? 'export' : 'mix'">
            <AppIcon :name="tab === 'mix' ? 'download' : 'mixer'" :size="13" /> {{ tab === 'mix' ? '导出面板' : '混音面板' }}
          </button>
        </template>
      </BottomActionBar>
    </template>

    <!-- empty (project stems all removed while mounted) -->
    <div v-else class="card card-pad">
      <div class="empty">
        <div class="empty-icon"><AppIcon name="mixer" :size="24" /></div>
        <div class="empty-title">还没有可混合的音轨</div>
        <div class="empty-desc">请先完成分离，或在混音台工具中添加音频文件。</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.mix-wb {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.loading-strip {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 9px 12px;
  flex-wrap: wrap;
  border-color: rgba(77, 163, 255, 0.32);
}

.ls-text {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text);
}

.ls-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--warn);
}

.ls-progress {
  width: 170px;
  flex: none;
}

/* ------------------------------------------------------------ channels (full width, equal height) */

.channels {
  display: flex;
  align-items: stretch;
  gap: 0;
  width: 100%;
  background: #232326;
  border: 1px solid #3a3a3d;
  border-radius: 8px;
  overflow-x: auto;
  overflow-y: hidden;
}

.channel {
  flex: 1 1 150px;
  min-width: 150px;
  max-width: 270px;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 6px;
  padding: 9px 9px 10px;
  border-right: 1px solid #3a3a3d;
  background: #232326;
  transition: background 0.14s ease;
}

.channel:hover {
  background: #27272a;
}

.channel.is-conv {
  background: #242629;
}

.channel.is-solo {
  background: #292c31;
  border-right-color: #4a4a4e;
}

.channel.is-muted:not(.is-solo) {
  opacity: 0.8;
}

.channel.is-error {
  background: #2a2425;
}

.channel.master {
  background: #2a2a2d;
  border-right: none;
  border-left: 1px solid #4a4a4e;
  flex: 1 1 140px;
  min-width: 136px;
  max-width: 190px;
}

.ch-top {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  min-width: 0;
}

.ch-color {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex: none;
  margin-top: 4px;
}

.ch-color.master-dot {
  background: var(--text-2);
}

.ch-name {
  flex: 1;
  min-width: 0;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  line-height: 1.35;
  min-height: 34px;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.channel.is-conv .ch-name {
  color: #ffffff;
}

.channel.is-conv .ch-color {
  box-shadow: 0 0 0 1px rgba(76, 217, 100, 0.35);
}

.ch-del {
  width: 20px;
  height: 20px;
  display: grid;
  place-items: center;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--faint);
  cursor: pointer;
  flex: none;
}

.ch-del:hover:not(:disabled) {
  background: var(--danger-soft);
  color: #ff7a72;
}

.ch-del:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.ch-sub {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.4;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  white-space: normal;
  word-break: break-word;
  min-height: 30px;
}

.ch-tags {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  min-height: 20px;
}

.ch-tags .kind-badge,
.ch-tags .badge {
  height: 19px;
  font-size: 11px;
}

.ch-ms {
  display: flex;
  align-items: center;
  gap: 3px;
}

.ms-btn {
  height: 24px;
  min-width: 26px;
  padding: 0 5px;
  border-radius: 4px;
  border: 1px solid #4a4a4e;
  background: #303034;
  color: var(--text-2);
  font-family: inherit;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 0.13s ease, color 0.13s ease, border-color 0.13s ease;
}

.ms-btn:hover:not(:disabled) {
  background: #3a3a3e;
  color: var(--text);
}

.ms-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.ms-btn.ms-m.active {
  background: var(--warn);
  border-color: var(--warn);
  color: #1c1c1e;
}

.ms-btn.ms-s.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #0b0f14;
}

.ms-btn.ms-play {
  margin-left: auto;
}

.ms-btn.ms-play.active {
  background: #e5e5e7;
  border-color: #e5e5e7;
  color: #1c1c1e;
}

.master-tag {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 7px;
  border-radius: 4px;
  border: 1px solid #4a4a4e;
  background: #1c1c1e;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
}

.ch-pan,
.ch-tone {
  display: flex;
  align-items: center;
  gap: 4px;
  min-height: 24px;
}

.ch-mini-label {
  font-size: 11px;
  color: var(--muted);
  flex: none;
  width: 30px;
}

.ch-tone-label {
  width: 34px;
}

.ch-pan-range,
.ch-tone-range {
  flex: 1;
  min-width: 0;
  height: 16px;
}

.ch-pan-range::-webkit-slider-thumb,
.ch-tone-range::-webkit-slider-thumb {
  width: 10px;
  height: 10px;
  margin-top: -3px;
}

.ch-val {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--text-2);
  flex: none;
  min-width: 30px;
  text-align: right;
}

.ch-tone-val {
  min-width: 48px;
  white-space: nowrap;
}

.ch-tone-note {
  flex: 1;
  min-width: 0;
  font-size: 11px;
  color: var(--faint);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ch-fader-area {
  display: flex;
  align-items: stretch;
  justify-content: center;
  gap: 8px;
  padding: 2px 0;
}

.ch-meter {
  width: 8px;
  height: 122px;
  display: flex;
  flex-direction: column-reverse;
  gap: 2px;
  padding: 2px;
  border-radius: 3px;
  background: #1c1c1e;
  border: 1px solid #303034;
  flex: none;
}

.meter-seg {
  flex: 1;
  border-radius: 1px;
  background: #2c2c2f;
  transition: background 0.12s ease;
}

.meter-seg.on {
  background: var(--ok);
}

.meter-seg.on.hot {
  background: var(--warn);
}

.ch-meter.muted .meter-seg.on {
  background: #5a5a5f;
}

.ch-fader-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 122px;
  flex: none;
}

.ch-fader {
  -webkit-appearance: none;
  appearance: none;
  writing-mode: vertical-lr;
  direction: rtl;
  width: 22px;
  height: 118px;
  margin: 0;
  background: transparent;
  cursor: ns-resize;
  --fill: 0%;
}

.ch-fader::-webkit-slider-runnable-track {
  width: 4px;
  height: 100%;
  border-radius: 2px;
  background: linear-gradient(to top, var(--accent) 0%, var(--accent) var(--fill, 0%), #3a3a3d var(--fill, 0%), #3a3a3d 100%);
}

.ch-fader::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 26px;
  height: 12px;
  border-radius: 3px;
  border: 1px solid #161618;
  background: #e5e5e7;
  margin-left: -11px;
}

.ch-fader:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: 4px;
}

.ch-fader:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.ch-db {
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 600;
  color: var(--text-2);
  text-align: center;
  line-height: 1.4;
}

.ch-wave {
  height: 36px;
  border-radius: 5px;
  border: 1px solid #303034;
  background: #1f1f21;
  padding: 1px 3px;
  overflow: hidden;
  display: flex;
  align-items: center;
}

.ch-err {
  display: flex;
  align-items: center;
  gap: 4px;
  width: 100%;
  color: #ff7a72;
  font-size: 11px;
  padding: 0 3px;
}

.ch-err-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ch-retry {
  border: 1px solid rgba(255, 69, 58, 0.4);
  background: transparent;
  color: #ff9b95;
  border-radius: 4px;
  font-size: 11px;
  padding: 1px 5px;
  cursor: pointer;
  flex: none;
}

.ch-reset {
  height: 24px;
  border-radius: 5px;
  border: 1px solid #3a3a3d;
  background: transparent;
  color: var(--text-2);
  font-family: inherit;
  font-size: 11px;
  cursor: pointer;
  transition: background 0.13s ease, color 0.13s ease;
}

.ch-reset:hover:not(:disabled) {
  background: #303034;
  color: var(--text);
}

.ch-reset:disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.master-info {
  flex-direction: row;
  align-items: baseline;
  justify-content: center;
  gap: 3px;
  text-align: center;
  padding: 4px;
}

.master-time {
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
}

.master-total {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}

.master-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: transparent;
  font-size: 11px;
  color: var(--faint);
  cursor: default;
  text-align: center;
  line-height: 1.4;
  padding: 0 2px;
  min-height: 24px;
}

.mixer-hint {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  padding: 0 2px;
}

.mixer-hint svg {
  flex: none;
  margin-top: 2px;
}

/* ------------------------------------------------------------ transport inside the bottom bar */

.tp-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
  width: 100%;
  height: 100%;
}

.tp-buttons {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: none;
}

.tp-btn {
  width: 30px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  border: 1px solid #4a4a4e;
  background: #343438;
  color: var(--text-2);
  cursor: pointer;
  flex: none;
  transition: background 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}

.tp-btn:hover:not(:disabled) {
  background: #3f3f44;
  color: var(--text);
}

.tp-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.tp-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.tp-btn.tp-play {
  background: var(--accent);
  border-color: var(--accent);
  color: #0b0f14;
}

.tp-btn.tp-play:hover:not(:disabled) {
  background: var(--accent-2);
  border-color: var(--accent-2);
  color: #0b0f14;
}

.tp-btn.tp-play.playing {
  background: #e5e5e7;
  border-color: #e5e5e7;
  color: #1c1c1e;
}

.tp-time {
  display: flex;
  align-items: baseline;
  gap: 3px;
  flex: none;
  padding: 0 1px;
}

.tp-now {
  font-family: var(--mono);
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: -0.01em;
  min-width: 46px;
  text-align: right;
}

.tp-sep {
  color: var(--faint);
  font-size: 11px;
}

.tp-total {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--muted);
  min-width: 38px;
}

.tp-seek {
  flex: 1;
  min-width: 110px;
  height: 28px;
  display: flex;
  align-items: center;
  cursor: pointer;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  border-radius: 6px;
}

.tp-seek:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.tp-track {
  position: relative;
  width: 100%;
  height: 4px;
  border-radius: 2px;
  background: #3a3a3d;
}

.tp-fill {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  border-radius: 2px;
  background: var(--accent);
}

.tp-knob {
  position: absolute;
  top: 50%;
  width: 10px;
  height: 10px;
  margin-left: -5px;
  margin-top: -5px;
  border-radius: 50%;
  background: #e5e5e7;
  border: 1px solid #161618;
  box-sizing: border-box;
  pointer-events: none;
}

.tp-seek:hover .tp-knob,
.tp-seek[data-dragging='true'] .tp-knob {
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(77, 163, 255, 0.28);
}

.tp-seek[data-dragging='true'] .tp-fill {
  background: var(--accent-2);
}

.tp-playing {
  display: inline-flex;
  align-items: center;
  flex: none;
}

.eq {
  display: inline-flex;
  align-items: flex-end;
  gap: 2px;
  height: 11px;
}

.eq i {
  width: 2px;
  background: var(--ok);
  border-radius: 1px;
  animation: eq-bounce 0.8s ease-in-out infinite;
}

.eq i:nth-child(1) {
  height: 5px;
}

.eq i:nth-child(2) {
  height: 10px;
  animation-delay: 0.18s;
}

.eq i:nth-child(3) {
  height: 7px;
  animation-delay: 0.34s;
}

@keyframes eq-bounce {
  0%,
  100% {
    transform: scaleY(0.45);
  }
  50% {
    transform: scaleY(1);
  }
}

.tp-chip {
  flex: none;
}

.tp-count {
  color: var(--muted);
  font-size: 11px;
  white-space: nowrap;
  flex: none;
}

.tp-switch {
  flex: none;
}

/* ------------------------------------------------------------ export panel */

.export-grid {
  align-items: stretch;
}

.export-card,
.export-result-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  height: 100%;
}

.export-card .eyebrow,
.export-result-card .eyebrow {
  margin-bottom: -3px;
}

.format-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.format-opt {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 7px 8px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: #1f1f21;
  cursor: pointer;
  transition: border-color 0.14s ease, background 0.14s ease;
}

.format-opt:hover {
  border-color: var(--border-strong);
}

.format-opt:focus-within {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.format-opt.selected {
  border-color: rgba(77, 163, 255, 0.6);
  background: #24272b;
}

.fo-radio {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 1.5px solid var(--border-strong);
  flex: none;
  margin-top: 2px;
  position: relative;
}

.format-opt.selected .fo-radio {
  border-color: var(--accent);
}

.format-opt.selected .fo-radio::after {
  content: '';
  position: absolute;
  inset: 2px;
  border-radius: 50%;
  background: var(--accent);
}

.fo-body {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.fo-title {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
}

.fo-tag {
  font-size: 11px;
  font-weight: 400;
  color: var(--muted);
  background: var(--surface-3);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 0 5px;
  line-height: 16px;
}

.fo-desc {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
}

.export-stats {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 7px 9px;
  border-radius: 6px;
  background: #1f1f21;
  border: 1px solid var(--border);
}

.es-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--muted);
}

.es-row .num {
  color: var(--text-2);
  font-weight: 500;
}

.export-note,
.export-tone-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
}

.export-note svg,
.export-tone-note svg {
  flex: none;
  margin-top: 2px;
}

.export-block-hint {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11.5px;
  color: #ffc94d;
  line-height: 1.5;
  margin-top: auto;
  padding-top: 4px;
}

.export-block-hint.ok {
  color: var(--muted);
}

.export-result {
  padding: 10px;
  border-radius: 8px;
  border: 1px solid rgba(76, 217, 100, 0.4);
  background: #23282a;
  display: flex;
  flex-direction: column;
  gap: 6px;
  animation: fadeUp 0.14s ease both;
}

.er-head {
  display: flex;
  align-items: center;
  gap: 7px;
}

.er-icon {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: grid;
  place-items: center;
  background: var(--ok-soft);
  color: var(--ok);
  flex: none;
}

.er-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text);
  line-height: 1.35;
}

.er-sub {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.4;
}

.er-file {
  font-size: 11px;
  color: #8bea95;
  word-break: break-all;
  line-height: 1.5;
}

.er-rel {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  word-break: break-all;
}

.er-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 1px;
}

.export-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 7px;
  padding: 20px 14px;
  border-radius: 8px;
  border: 1px dashed var(--border);
  background: #1f1f21;
  flex: 1;
  justify-content: center;
}

.export-empty-icon {
  width: 46px;
  height: 46px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--muted);
  margin-bottom: 2px;
}

.tips-list {
  list-style: none;
  margin: 4px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
}

.tips-list li {
  position: relative;
  padding-left: 10px;
}

.tips-list li::before {
  content: '';
  position: absolute;
  left: 1px;
  top: 6px;
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--faint);
}

.tips-list b {
  color: var(--text-2);
  font-weight: 600;
}

/* ------------------------------------------------------------ responsive */

@media (max-width: 1120px) {
  .export-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .tp-count {
    display: none;
  }
}

@media (max-width: 980px) {
  .tp-switch {
    display: none;
  }
}

@media (max-width: 860px) {
  .channel {
    flex-basis: 140px;
    min-width: 140px;
  }
  .tp-time .tp-total {
    display: none;
  }
  .tp-sep {
    display: none;
  }
  .tp-chip {
    display: none;
  }
}

@media (max-width: 640px) {
  .tp-seek {
    min-width: 70px;
  }
  .export-card,
  .export-result-card {
    padding: 11px;
  }
}
</style>
