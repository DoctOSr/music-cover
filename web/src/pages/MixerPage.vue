<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import JobProgress from '@/components/JobProgress.vue'
import Waveform from '@/components/Waveform.vue'
import { stopAudition } from '@/lib/audition'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import { findCheckpoint, findModel, findStem, globalRunningJobs, sourceStemOf } from '@/lib/derived'
import {
  clamp,
  formatDb,
  formatDuration,
  formatPan,
  formatTime,
  isMacPlatform,
  KIND_META,
  kindMeta,
  projectGradient,
} from '@/lib/format'
import { useMixerEngine, type MixerTrack } from '@/lib/mixer-engine'
import { app, currentProject, navigate, projects, refreshState, setActiveProject } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Project } from '@/lib/types'

const project = currentProject
const pid = computed(() => project.value?.id || null)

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
  hasConverted,
  defaultMutedNames,
  isEffectivelyMuted,
  play,
  pause,
  stop,
  togglePlay,
  seekTo,
  seekRatio,
  setGainDb,
  setPan,
  toggleMute,
  toggleSolo,
  toggleTrackPlay,
  resetTrack,
  setMasterGainDb,
  retryTrack,
  removeTrack,
  exportTracks,
} = useMixerEngine(project)

const format = ref<'wav' | 'mp3'>('wav')
const exportResult = ref<{ rel: string; path: string; duration: number; format: string } | null>(null)
const revealing = ref(false)
const seekDrag = ref<number | null>(null)

const exportRunner = useTaskRunner({
  task: 'export_mix',
  onDone(job) {
    handleExportDone(job)
  },
})

const exportJob = computed(() => exportRunner.job.value)
const otherRunningJobs = computed(() => globalRunningJobs(app.state))
const actionsLocked = computed(
  () => exportRunner.isBusy.value || otherRunningJobs.value.length > 0 || loadingAny.value,
)
const soloCount = computed(() => tracks.value.filter((t) => t.solo).length)

const seekDisplay = computed(() => seekDrag.value ?? position.value)
const playDisabled = computed(() => loadingAny.value || playableCount.value === 0)
const playDisabledReason = computed(() => {
  if (loadingAny.value) return `正在加载音频（${tracks.value.length - loadingCount.value} / ${tracks.value.length}），请稍候`
  if (errorCount.value > 0 && playableCount.value === 0) return '所有音轨加载失败，请重试或重新分离'
  if (playableCount.value === 0) return '没有可播放的音轨'
  return ''
})

const exportBlockReason = computed(() => {
  if (!project.value) return '请先选择当前项目'
  if (!tracks.value.length) return '当前项目没有可混合的音轨'
  if (loadingAny.value) return `正在加载音频（${tracks.value.length - loadingCount.value} / ${tracks.value.length}），请稍候`
  if (exportRunner.isBusy.value) return '正在导出，请稍候…'
  if (audibleCount.value === 0) return '所有音轨都处于静音状态（或独奏模式下没有可导出音轨），请先取消静音'
  return ''
})
const canExport = computed(() => !exportBlockReason.value)

const revealLabel = computed(() => (isMacPlatform(app.state?.platform) ? '在 Finder 显示' : '在文件夹中显示'))

const convertedRelations = computed(() =>
  tracks.value
    .filter((t) => t.stem.kind === 'converted')
    .map((t) => ({ track: t, source: sourceStemOf(project.value, t.stem) })),
)
const defaultMutedSourceNames = computed(() =>
  tracks.value.filter((t) => t.defaultMuted && t.stem.kind !== 'converted').map((t) => t.stem.label),
)
const defaultMutedOlderConvertedNames = computed(() =>
  tracks.value.filter((t) => t.defaultMuted && t.stem.kind === 'converted').map((t) => t.stem.label),
)

const hasTracks = computed(() => tracks.value.length > 0)
const isEmptyProject = computed(() => !!project.value && !hasTracks.value && !loadingAny.value)

/* ------------------------------------------------------------ playback & seek */

function trackProgress(t: MixerTrack): number {
  const total = t.buffer?.duration || t.duration || duration.value || 0
  if (total <= 0) return 0
  return clamp(position.value / total, 0, 1)
}

function onSeek(t: MixerTrack, ratio: number): void {
  if (t.loading || t.error) return
  seekDrag.value = null
  void seekRatio(ratio)
}

function onSeekInput(e: Event): void {
  seekDrag.value = Number((e.target as HTMLInputElement).value)
}

function onSeekCommit(e: Event): void {
  const v = Number((e.target as HTMLInputElement).value)
  seekDrag.value = null
  void seekTo(v)
}

function onStop(): void {
  seekDrag.value = null
  stop()
}

async function onPlayPause(): Promise<void> {
  if (playDisabled.value) {
    if (playDisabledReason.value) toast.warning(playDisabledReason.value)
    return
  }
  await togglePlay()
}

/* ------------------------------------------------------------ track controls */

function onGainInput(t: MixerTrack, e: Event): void {
  setGainDb(t.id, Number((e.target as HTMLInputElement).value))
}

function onPanInput(t: MixerTrack, e: Event): void {
  setPan(t.id, Number((e.target as HTMLInputElement).value))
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

function seekFill(): string {
  const d = duration.value
  return d > 0 ? `${clamp((seekDisplay.value / d) * 100, 0, 100)}%` : '0%'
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
  const m = kindMeta(t.stem.kind)
  return { color: m.color, background: `${m.color}1f`, borderColor: `${m.color}45` }
}

function sourceLabelOf(t: MixerTrack): string {
  return findStem(project.value, t.stem.source_stem_id)?.label || '源人声已删除'
}

function modelInfoOf(t: MixerTrack): string {
  const m = findModel(app.state, t.stem.model_id)
  const cp = findCheckpoint(m, t.stem.checkpoint_id)
  return [t.stem.model_label || m?.name || '', cp?.label || ''].filter(Boolean).join(' · ')
}

function relationOf(t: MixerTrack): string {
  if (t.stem.kind === 'converted') {
    const info = modelInfoOf(t)
    return `由「${sourceLabelOf(t)}」转换${info ? ' · ' + info : ''}`
  }
  if (t.hasConverted) {
    const kids = tracks.value.filter((x) => x.stem.kind === 'converted' && x.stem.source_stem_id === t.stem.id)
    return `源音轨 · 已生成 ${kids.length} 个转换版本${kids.length ? '（' + kids.map((k) => k.stem.model_label || k.stem.label).join('、') + '）' : ''}`
  }
  if (t.stem.kind === 'speaker') return '说话人轨 · 非本人片段已静音，时间轴与原曲对齐'
  if (t.stem.kind === 'chorus') return '多人同时发声的重叠片段，保留它可避免重叠段漏音'
  return kindMeta(t.stem.kind).desc
}

async function onDeleteTrack(t: MixerTrack): Promise<void> {
  if (!project.value) return
  if (actionsLocked.value) {
    toast.warning(exportRunner.isBusy.value ? '正在导出，暂不能删除音轨' : '任务运行中或音频加载中，暂不能删除音轨')
    return
  }
  const kids = tracks.value.filter((x) => x.stem.kind === 'converted' && x.stem.source_stem_id === t.stem.id)
  let msg = '音频文件会从项目与磁盘移除，且无法恢复。'
  if (t.stem.kind === 'converted') {
    msg = '该转换版本会从项目中移除，且无法恢复；源人声不受影响。'
  } else if (kids.length > 0) {
    msg = `删除后，由它转换出的 ${kids.length} 个版本也会一并删除，且无法恢复。`
  }
  const ok = await confirmDialog({
    title: `删除音轨「${t.stem.label}」？`,
    message: msg,
    confirmText: '删除音轨',
    danger: true,
  })
  if (!ok) return
  try {
    await call('delete_stem', project.value.id, t.stem.id)
    await removeTrack(t.id)
    await refreshState({ silent: true, force: true })
    if (tracks.value.length === 0) onStop()
    toast.success(`已删除音轨「${t.stem.label}」`)
  } catch {
    /* call() already toasted */
  }
}

/* ------------------------------------------------------------ export */

function fileNameOf(path: string): string {
  const parts = (path || '').split(/[\\/]/)
  return parts[parts.length - 1] || path
}

function formatFromPath(path: string): 'wav' | 'mp3' {
  return /\.mp3$/i.test(path || '') ? 'mp3' : 'wav'
}

function handleExportDone(job: Job): void {
  const res = (job.result || {}) as { rel?: string; path?: string; duration?: number; format?: string }
  const path = typeof res.path === 'string' ? res.path : ''
  const rel = typeof res.rel === 'string' ? res.rel : ''
  if (!path && !rel) {
    toast.info('导出任务已完成，但未返回文件路径', '请展开任务日志，或到工作区 exports 目录查看')
    return
  }
  exportResult.value = {
    rel,
    path: path || rel,
    duration: Number(res.duration) || 0,
    format: res.format === 'mp3' ? 'mp3' : formatFromPath(path || rel),
  }
  toast.success('混音导出完成', path || rel)
  void nextTick(() => {
    document.getElementById('export-result-anchor')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  })
}

async function onExport(): Promise<void> {
  if (!project.value) return
  if (exportBlockReason.value) {
    toast.warning(exportBlockReason.value)
    return
  }
  exportResult.value = null
  const tracksPayload = exportTracks()
  await exportRunner.submit({
    project_id: project.value.id,
    tracks: tracksPayload,
    format: format.value,
    master_gain_db: Math.round(masterGainDb.value * 10) / 10,
  })
}

async function onReveal(): Promise<void> {
  const target = exportResult.value?.path || exportResult.value?.rel
  if (!target || revealing.value) return
  revealing.value = true
  try {
    await call('reveal', target)
    toast.success('已在文件夹中显示', target)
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

/* ------------------------------------------------------------ project switching */

async function chooseOtherProject(event: Event): Promise<void> {
  const id = (event.target as HTMLSelectElement).value
  if (id && id !== project.value?.id) await setActiveProject(id)
}

watch(
  pid,
  (id, old) => {
    if (old && id !== old) {
      // Cleanup for the previous project: stop export polling, clear result, stop audio.
      exportRunner.stop()
      exportRunner.reset()
      exportResult.value = null
      seekDrag.value = null
      stopAudition()
    }
  },
)

onMounted(() => {
  stopAudition()
  void exportRunner.resume()
})

onBeforeUnmount(() => {
  seekDrag.value = null
})
</script>

<template>
  <div class="mixer-page">
    <!-- no project -->
    <div v-if="!project" class="card">
      <EmptyState
        icon="mixer"
        title="还没有当前项目"
        desc="混音台会把「当前项目」的伴奏、人声、说话人、合唱与转换轨组成多轨。先到素材库导入并分离一首歌。"
      >
        <button type="button" class="btn btn-primary" @click="navigate('library')">
          <AppIcon name="library" :size="15" /> 去素材库
        </button>
        <div v-if="projects.length" class="proj-pick">
          <select class="select select-sm" aria-label="选择当前项目" @change="chooseOtherProject">
            <option value="" selected disabled>或直接选择已有项目…</option>
            <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
        </div>
      </EmptyState>
    </div>

    <!-- project with no mixable stems -->
    <div v-else-if="isEmptyProject" class="card">
      <EmptyState
        icon="separate"
        :title="tracks.length === 0 ? '当前项目还没有可混合的音轨' : '音轨已全部删除'"
        desc="混音台需要至少一条音轨（伴奏 / 人声 / 说话人 / 合唱 / 转换轨）。请先到分离台完成分离，或到 RVC 音色转换人声。"
      >
        <button type="button" class="btn btn-primary" @click="navigate('separate')">
          <AppIcon name="separate" :size="15" /> 去分离台
        </button>
        <button type="button" class="btn" @click="navigate('rvc')">
          <AppIcon name="rvc" :size="14" /> 去 RVC 音色
        </button>
      </EmptyState>
    </div>

    <template v-else>
      <!-- project strip -->
      <section class="proj-card card">
        <div class="proj-thumb" :style="{ background: projectGradient(project.name) }">
          <AppIcon name="mixer" :size="22" />
        </div>
        <div class="proj-info">
          <div class="proj-title-row">
            <h2 class="proj-name">{{ project.name }}</h2>
            <span class="badge badge-accent"><AppIcon name="mixer" :size="11" /> {{ tracks.length }} 条音轨</span>
            <span v-if="hasConverted" class="badge badge-info"><AppIcon name="wand" :size="11" /> 含转换轨</span>
          </div>
          <div class="proj-meta">
            <span><AppIcon name="clock" :size="12" /> {{ formatDuration(duration || project.source?.duration) }}</span>
            <span v-if="project.source?.filename" class="proj-file">{{ project.source.filename }}</span>
            <span>实时预览在浏览器内完成，导出由本地引擎硬混音</span>
          </div>
        </div>
        <div class="proj-actions">
          <button type="button" class="btn btn-sm" @click="navigate('separate')">
            <AppIcon name="separate" :size="14" /> 分离台
          </button>
          <button type="button" class="btn btn-sm" @click="navigate('rvc')">
            <AppIcon name="rvc" :size="14" /> RVC 音色
          </button>
        </div>
      </section>

      <!-- converted / source mutual exclusion notice -->
      <div v-if="hasConverted" class="callout accent conv-notice">
        <AppIcon name="info" :size="16" class="callout-icon" />
        <div class="callout-body">
          <div class="callout-title">转换轨与源人声内容重叠，已默认静音源人声</div>
          <div>
            检测到转换后人声：已默认保留最新的转换轨，并静音源人声{{ defaultMutedSourceNames.length ? `（${defaultMutedSourceNames.join('、')}）` : '' }}{{ defaultMutedOlderConvertedNames.length ? `及较早的转换版本（${defaultMutedOlderConvertedNames.join('、')}）` : '' }}，避免原声与转换声同时叠加。
            可随时取消静音或使用「独奏」对比；若同时开启，轨道上会提示「与转换版本叠加」。导出时按当前静音 / 独奏状态计算。
          </div>
        </div>
      </div>

      <!-- loading strip -->
      <div v-if="loadingAny" class="loading-strip card">
        <div class="row" style="flex: 1; min-width: 0">
          <span class="spinner" />
          <span class="ls-text">正在加载音频 {{ tracks.length - loadingCount }} / {{ tracks.length }} · 首次加载需轻量转码与解码</span>
          <span class="ls-hint" v-if="loadingSlow"><AppIcon name="info" :size="12" /> 音频较长时可能需要十几秒，请稍候…</span>
        </div>
        <div class="progress thin ls-progress">
          <div
            class="progress-bar running"
            :style="{ width: `${tracks.length ? Math.max(4, ((tracks.length - loadingCount) / tracks.length) * 100) : 0}%` }"
          />
        </div>
      </div>
      <div v-else-if="errorCount > 0" class="callout warn">
        <AppIcon name="alert" :size="16" class="callout-icon" />
        <div class="callout-body">
          {{ errorCount }} 条音轨预览加载失败（已跳过播放，仍按当前参数参与导出）；其余音轨可正常播放。可在对应轨道上点击「重试」。
        </div>
      </div>

      <div v-if="hasTracks" class="mixer-grid">
        <!-- left: transport + tracks -->
        <div class="mixer-main">
          <section class="transport card">
            <div class="transport-main">
              <div class="transport-buttons">
                <button
                  type="button"
                  class="transport-play"
                  :class="{ playing }"
                  :disabled="playDisabled"
                  :aria-label="playing ? '暂停' : '播放'"
                  :title="playDisabled ? playDisabledReason : playing ? '暂停（空格可操作当前焦点按钮）' : '播放混音预览'"
                  @click="onPlayPause"
                >
                  <AppIcon :name="playing ? 'pause' : 'play'" :size="20" />
                </button>
                <button
                  type="button"
                  class="transport-stop"
                  :disabled="!playing && position === 0"
                  aria-label="停止并回到开头"
                  title="停止并回到开头"
                  @click="onStop"
                >
                  <AppIcon name="stop" :size="15" />
                </button>
              </div>
              <div class="transport-time" aria-live="off">
                <span class="t-now num">{{ formatTime(seekDisplay, true) }}</span>
                <span class="t-sep">/</span>
                <span class="t-total num">{{ formatTime(duration, true) }}</span>
                <span class="t-label">当前播放位置</span>
              </div>
              <div class="transport-master">
                <div class="tm-head">
                  <span class="tm-label"><AppIcon name="volume" :size="14" /> 主音量</span>
                  <span class="tm-value num">{{ formatDb(masterGainDb) }}</span>
                </div>
                <input
                  class="range"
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
            <div class="seek-row">
              <span class="seek-label">跳转</span>
              <input
                class="range seek-range"
                type="range"
                min="0"
                :max="Math.max(0.01, duration)"
                step="0.05"
                :value="seekDisplay"
                :style="{ '--fill': seekFill() }"
                :disabled="playDisabled"
                aria-label="播放位置（秒）"
                @input="onSeekInput"
                @change="onSeekCommit"
              />
            </div>
            <div class="transport-foot">
              <span v-if="soloActive" class="badge badge-accent"><AppIcon name="headphones" :size="11" /> 独奏模式：仅独奏音轨发声 / 导出</span>
              <span v-else class="tf-hint"><AppIcon name="info" :size="12" /> 点击任意轨道波形可跳转播放位置；可拖动音量 / 声像实时试听</span>
              <span v-if="playing" class="tf-playing"><span class="eq"><i /><i /><i /></span> 正在播放</span>
              <span class="tf-count">{{ audibleCount }} / {{ tracks.length }} 条发声</span>
            </div>
          </section>

          <div class="track-list">
            <article
              v-for="t in tracks"
              :key="t.id"
              class="track-card card"
              :class="{
                'is-muted': isEffectivelyMuted(t),
                'is-solo': t.solo,
                'is-error': !!t.error,
                'is-loading': t.loading,
                'is-conv': t.stem.kind === 'converted',
              }"
            >
              <div class="tc-head">
                <div class="tc-title-wrap">
                  <span class="kind-badge" :style="kindStyle(t)"><span class="kd-dot" />{{ kindMeta(t.stem.kind).label }}</span>
                  <h3 class="tc-label" :title="t.stem.label">{{ t.stem.label }}</h3>
                  <span v-if="trackChip(t)" class="badge" :class="trackChip(t)?.cls">{{ trackChip(t)?.text }}</span>
                  <span v-if="t.defaultMuted && !t.muted" class="badge badge-warn">
                    <AppIcon name="alert" :size="11" /> 源人声已开启，与转换版本叠加
                  </span>
                </div>
                <div class="tc-relation">
                  <AppIcon :name="t.stem.kind === 'converted' ? 'wand' : 'link'" :size="12" />
                  <span>{{ relationOf(t) }}</span>
                </div>
              </div>

              <!-- waveform / loading / error -->
              <div class="tc-wave">
                <template v-if="t.loading">
                  <div class="wave-skeleton">
                    <div class="skeleton" style="height: 46px; width: 100%" />
                    <span class="ws-text"><span class="spinner" style="width: 11px; height: 11px" /> 正在加载音频…</span>
                  </div>
                </template>
                <template v-else-if="t.error">
                  <div class="track-error">
                    <AppIcon name="alert" :size="15" />
                    <div class="te-body">
                      <div class="te-title">音频加载失败：{{ t.error }}</div>
                      <div class="te-hint">该轨已跳过预览；可重试，或重新分离 / 重新转换后再试。</div>
                    </div>
                    <button type="button" class="btn btn-sm" :disabled="t.loading" @click="retryTrack(t.id)">
                      <AppIcon name="refresh" :size="12" /> 重试
                    </button>
                  </div>
                </template>
                <Waveform
                  v-else
                  :peaks="t.peaks"
                  :progress="trackProgress(t)"
                  :height="50"
                  interactive
                  :accent="kindMeta(t.stem.kind).color"
                  :accent2="kindMeta(t.stem.kind).color2"
                  :dim="isEffectivelyMuted(t)"
                  :aria-label="`${t.stem.label} 波形（点击或方向键跳转）`"
                  @seek="(r: number) => onSeek(t, r)"
                />
              </div>

              <div class="tc-controls">
                <div class="tc-toggles">
                  <button
                    type="button"
                    class="tog play-tog"
                    :class="{ active: trackPlayingAlone(t) }"
                    :disabled="playDisabled || t.loading || !!t.error"
                    :aria-label="`${trackPlayingAlone(t) ? '暂停' : '独奏试听'} ${t.stem.label}`"
                    :title="playDisabled ? playDisabledReason : '独奏试听此轨'"
                    @click="toggleTrackPlay(t.id)"
                  >
                    <AppIcon :name="trackPlayingAlone(t) ? 'pause' : 'play'" :size="12" />
                    {{ trackPlayingAlone(t) ? '暂停' : '试听' }}
                  </button>
                  <button
                    type="button"
                    class="tog mute-tog"
                    :class="{ active: t.muted }"
                    :aria-pressed="t.muted"
                    :aria-label="`${t.muted ? '取消静音' : '静音'} ${t.stem.label}`"
                    :title="t.muted ? '取消静音' : '静音此轨（M）'"
                    @click="toggleMute(t.id)"
                  >
                    <AppIcon name="volumeX" :size="12" /> 静音
                  </button>
                  <button
                    type="button"
                    class="tog solo-tog"
                    :class="{ active: t.solo }"
                    :aria-pressed="t.solo"
                    :aria-label="`${t.solo ? '取消独奏' : '独奏'} ${t.stem.label}`"
                    :title="t.solo ? '取消独奏' : '只播放此轨（S）'"
                    @click="toggleSolo(t.id)"
                  >
                    <AppIcon name="headphones" :size="12" /> 独奏
                  </button>
                  <button
                    type="button"
                    class="icon-btn danger btn-sm tc-del"
                    :disabled="actionsLocked"
                    :aria-label="`删除音轨 ${t.stem.label}`"
                    :title="actionsLocked ? '任务运行中或音频加载中，暂不能删除' : '从项目中删除此音轨'"
                    @click="onDeleteTrack(t)"
                  >
                    <AppIcon name="trash" :size="14" />
                  </button>
                </div>

                <div class="tc-sliders">
                  <div class="slider-group">
                    <div class="slider-head">
                      <span class="slider-label">音量</span>
                      <span class="slider-val num">{{ formatDb(t.gainDb) }}</span>
                    </div>
                    <input
                      class="range"
                      type="range"
                      min="-60"
                      max="6"
                      step="0.5"
                      :value="t.gainDb"
                      :style="{ '--fill': gainFill(t.gainDb) }"
                      :disabled="t.loading"
                      :aria-label="`${t.stem.label} 音量（dB）`"
                      @input="onGainInput(t, $event)"
                    />
                  </div>
                  <div class="slider-group">
                    <div class="slider-head">
                      <span class="slider-label">声像</span>
                      <span class="slider-val num">{{ formatPan(t.pan) }}</span>
                    </div>
                    <input
                      class="range"
                      type="range"
                      min="-1"
                      max="1"
                      step="0.05"
                      :value="t.pan"
                      :style="{ '--fill': panFill(t.pan) }"
                      :disabled="t.loading"
                      :aria-label="`${t.stem.label} 声像（左 -1 到右 +1）`"
                      @input="onPanInput(t, $event)"
                    />
                  </div>
                  <button
                    type="button"
                    class="btn btn-sm btn-ghost tc-reset"
                    :disabled="t.loading || (t.gainDb === 0 && t.pan === 0)"
                    title="重置音量与声像"
                    @click="resetTrack(t.id)"
                  >
                    <AppIcon name="refresh" :size="12" /> 重置
                  </button>
                </div>
              </div>
            </article>
          </div>
        </div>

        <!-- right: export -->
        <aside class="mixer-side">
          <section class="card card-pad export-card">
            <div class="eyebrow">EXPORT · 导出</div>
            <div class="panel-title"><AppIcon name="download" :size="17" /> 导出混音</div>
            <div class="panel-sub" style="margin-top: 4px">
              导出由本地引擎用原始音轨做硬性混音，按当前音量 / 声像 / 静音 / 独奏 / 主音量计算，与试听保持一致。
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
              <div class="es-row"><span>保存位置</span><span>项目内 exports 目录</span></div>
            </div>

            <div v-if="soloActive" class="callout warn" style="margin-top: 10px">
              <AppIcon name="headphones" :size="15" class="callout-icon" />
              <div class="callout-body">当前处于独奏模式：未独奏的音轨会按静音导出（所见即所得）。如需导出全部音轨，请先取消独奏。</div>
            </div>
            <div v-else-if="errorCount > 0 && playableCount > 0" class="callout warn" style="margin-top: 10px">
              <AppIcon name="alert" :size="15" class="callout-icon" />
              <div class="callout-body">{{ errorCount }} 条音轨未能加载预览，仍会按当前参数参与导出；若导出失败请重试或重新分离。</div>
            </div>
            <div v-if="defaultMutedNames.length" class="export-note">
              <AppIcon name="info" :size="12" /> 默认静音的轨道（{{ defaultMutedNames.join('、') }}）不会参与导出。
            </div>

            <button
              type="button"
              class="btn btn-primary btn-lg btn-block"
              :disabled="!canExport"
              :title="exportBlockReason || '导出混音'"
              @click="onExport"
            >
              <span v-if="exportRunner.isBusy.value" class="spinner" />
              <AppIcon v-else name="download" :size="17" />
              {{ exportRunner.isBusy.value ? '正在导出…' : `导出混音（${format.toUpperCase()}）` }}
            </button>
            <div v-if="exportBlockReason" class="export-block-hint"><AppIcon name="alert" :size="12" /> {{ exportBlockReason }}</div>
            <div v-else-if="otherRunningJobs.length" class="export-block-hint">
              <AppIcon name="info" :size="12" /> 有 {{ otherRunningJobs.length }} 个后台任务运行中，同时运行可能变慢；若当前项目已有任务，导出会被后端拒绝并提示
            </div>
            <div v-else class="export-block-hint ok"><AppIcon name="info" :size="12" /> 每次导出都会生成新文件，不会覆盖旧导出</div>

            <JobProgress v-if="exportJob" :job="exportJob" title="导出混音" compact />

            <div v-if="exportResult" id="export-result-anchor" class="export-result">
              <div class="er-head">
                <div class="er-icon"><AppIcon name="check" :size="16" :stroke-width="2.4" /></div>
                <div class="er-title-wrap">
                  <div class="er-title">导出完成</div>
                  <div class="er-sub">时长 {{ formatDuration(exportResult.duration) }} · {{ exportResult.format.toUpperCase() }}</div>
                </div>
              </div>
              <div class="er-file mono" :title="exportResult.path">{{ fileNameOf(exportResult.path) }}</div>
              <div class="path-box">
                <div class="path-text">{{ exportResult.path || exportResult.rel }}</div>
                <button type="button" class="icon-btn btn-sm" aria-label="复制导出路径" title="复制完整路径" @click="copyPath">
                  <AppIcon name="copy" :size="13" />
                </button>
              </div>
              <div v-if="exportResult.rel" class="er-rel">相对项目：<span class="mono break">{{ exportResult.rel }}</span></div>
              <div class="er-actions">
                <button type="button" class="btn btn-primary btn-sm" :disabled="revealing" @click="onReveal">
                  <span v-if="revealing" class="spinner" />
                  <AppIcon v-else name="folderOpen" :size="13" /> {{ revealLabel }}
                </button>
                <button type="button" class="btn btn-sm" @click="exportResult = null">继续调整</button>
              </div>
            </div>
          </section>

          <section class="card card-pad tips-card">
            <div class="panel-title" style="font-size: 13px"><AppIcon name="sparkles" :size="15" /> 混音小贴士</div>
            <ul class="tips-list">
              <li><b>互斥</b>：转换轨与原人声内容重叠，默认静音源人声；对比时可用「独奏」。</li>
              <li><b>试听</b>：每轨「试听」会独奏该轨并开始播放，再次点击暂停。</li>
              <li><b>所见即所得</b>：独奏时只有独奏轨参与导出；静音轨会被跳过。</li>
              <li><b>防削波</b>：多轨叠加过响时，适当降低轨道音量或主音量后再导出。</li>
              <li><b>内存</b>：切换页签或项目时会停止播放并释放已解码音频。</li>
            </ul>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.mixer-page {
  display: flex;
  flex-direction: column;
  gap: 13px;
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

.proj-pick {
  width: 230px;
  max-width: 100%;
}

/* project strip */
.proj-card {
  display: flex;
  align-items: center;
  gap: 13px;
  padding: 13px 16px;
  flex-wrap: wrap;
}

.proj-thumb {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: 0 12px 26px -14px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.proj-info {
  flex: 1;
  min-width: 220px;
}

.proj-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.proj-name {
  font-size: 16px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.015em;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.proj-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 3px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.proj-meta > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.proj-file {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--faint);
}

.proj-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
}

.conv-notice {
  border-color: rgba(139, 125, 255, 0.32);
}

/* loading strip */
.loading-strip {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 11px 14px;
  flex-wrap: wrap;
  border-color: rgba(96, 165, 250, 0.26);
  background: linear-gradient(180deg, rgba(96, 165, 250, 0.07), rgba(255, 255, 255, 0.018));
}

.ls-text {
  font-size: 12.5px;
  font-weight: 600;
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
  width: 180px;
  flex: none;
}

/* layout */
.mixer-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 316px;
  gap: 14px;
  align-items: start;
}

.mixer-main {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
}

/* transport */
.transport {
  position: sticky;
  top: 74px;
  z-index: 12;
  padding: 13px 15px 10px;
  display: flex;
  flex-direction: column;
  gap: 9px;
  background: linear-gradient(180deg, rgba(20, 27, 48, 0.94), rgba(13, 18, 33, 0.92));
  border-color: rgba(139, 125, 255, 0.28);
  box-shadow: 0 24px 60px -28px rgba(0, 0, 0, 0.9), inset 0 1px 0 rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
}

.transport-main {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.transport-buttons {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
}

.transport-play {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  border: none;
  display: grid;
  place-items: center;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 14px 30px -12px rgba(124, 108, 255, 0.95), inset 0 1px 0 rgba(255, 255, 255, 0.32);
  cursor: pointer;
  transition: transform 0.14s ease, filter 0.14s ease, box-shadow 0.14s ease;
}

.transport-play:hover:not(:disabled) {
  transform: scale(1.05);
  filter: brightness(1.08);
}

.transport-play:active:not(:disabled) {
  transform: scale(0.98);
}

.transport-play:disabled {
  opacity: 0.42;
  cursor: not-allowed;
  filter: saturate(0.5);
}

.transport-play.playing {
  background: linear-gradient(135deg, #22d3ee, #8b7dff);
  box-shadow: 0 0 0 4px rgba(34, 211, 238, 0.14), 0 14px 30px -12px rgba(34, 211, 238, 0.8);
}

.transport-stop {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--muted);
  display: grid;
  place-items: center;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.transport-stop:hover:not(:disabled) {
  background: var(--surface-3);
  color: var(--text);
}

.transport-stop:disabled {
  opacity: 0.38;
  cursor: not-allowed;
}

.transport-time {
  display: flex;
  align-items: baseline;
  gap: 4px;
  flex: none;
  flex-wrap: wrap;
}

.t-now {
  font-family: var(--mono);
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}

.t-sep {
  color: var(--faint);
  font-size: 13px;
}

.t-total {
  font-family: var(--mono);
  font-size: 13px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.t-label {
  font-size: 10px;
  color: var(--faint);
  margin-left: 5px;
  white-space: nowrap;
}

.transport-master {
  flex: 1;
  min-width: 150px;
  display: flex;
  flex-direction: column;
  gap: 1px;
  margin-left: auto;
}

.tm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tm-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 650;
  color: var(--muted);
}

.tm-value {
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 700;
  color: #c4b5fd;
}

.seek-row {
  display: flex;
  align-items: center;
  gap: 9px;
}

.seek-label {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--faint);
  flex: none;
}

.seek-range {
  flex: 1;
  --fill: 0%;
}

.transport-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--faint);
  padding-top: 2px;
}

.tf-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  line-height: 1.5;
}

.tf-playing {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #6ee7b7;
  font-weight: 600;
}

.eq {
  display: inline-flex;
  align-items: flex-end;
  gap: 2px;
  height: 11px;
}

.eq i {
  width: 2px;
  background: #34d399;
  border-radius: 1px;
  animation: eq-bounce 0.8s ease-in-out infinite;
}

.eq i:nth-child(1) {
  height: 5px;
  animation-delay: 0s;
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

.tf-count {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* track cards */
.track-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.track-card {
  padding: 12px 14px 11px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.18s ease, opacity 0.18s ease, box-shadow 0.18s ease;
  scroll-margin-top: 190px;
}

.track-card.is-conv {
  border-color: rgba(34, 211, 238, 0.22);
}

.track-card.is-solo {
  border-color: rgba(139, 125, 255, 0.55);
  box-shadow: 0 20px 48px -30px rgba(124, 108, 255, 0.85), var(--shadow);
}

.track-card.is-muted:not(.is-solo) {
  opacity: 0.72;
}

.track-card.is-error {
  border-color: rgba(251, 113, 133, 0.34);
}

.tc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.tc-title-wrap {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  min-width: 0;
}

.tc-label {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.008em;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.tc-relation {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  min-width: 0;
}

.tc-relation svg {
  flex: none;
  color: #a5b4fc;
}

.tc-relation span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tc-wave {
  min-height: 50px;
  display: flex;
  align-items: center;
}

.wave-skeleton {
  width: 100%;
  position: relative;
}

.ws-text {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 11px;
  color: var(--muted);
}

.track-error {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px dashed rgba(251, 113, 133, 0.38);
  background: rgba(251, 113, 133, 0.06);
  color: #fda4af;
  flex-wrap: wrap;
}

.track-error > svg {
  flex: none;
}

.te-body {
  flex: 1;
  min-width: 140px;
}

.te-title {
  font-size: 12px;
  font-weight: 650;
  line-height: 1.5;
  word-break: break-word;
}

.te-hint {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  margin-top: 1px;
}

.tc-controls {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px 16px;
  flex-wrap: wrap;
}

.tc-toggles {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.tog {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 9px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 650;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
  white-space: nowrap;
}

.tog:hover:not(:disabled) {
  background: var(--surface-3);
  color: var(--text);
  border-color: var(--border-strong);
}

.tog:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.tog.play-tog.active {
  background: rgba(139, 125, 255, 0.26);
  border-color: rgba(139, 125, 255, 0.6);
  color: #fff;
}

.tog.mute-tog.active {
  background: var(--danger-soft);
  border-color: rgba(251, 113, 133, 0.5);
  color: #fda4af;
}

.tog.solo-tog.active {
  background: var(--warn-soft);
  border-color: rgba(251, 191, 36, 0.55);
  color: #fcd34d;
}

.tc-del {
  margin-left: 2px;
}

.tc-sliders {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex: 1;
  min-width: 260px;
  max-width: 430px;
}

.slider-group {
  flex: 1;
  min-width: 92px;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.slider-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.slider-label {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--muted);
}

.slider-val {
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 700;
  color: #c4b5fd;
  white-space: nowrap;
}

.tc-reset {
  height: 28px;
  padding: 0 8px;
  font-size: 11px;
  flex: none;
  margin-bottom: 1px;
}

/* side */
.mixer-side {
  display: flex;
  flex-direction: column;
  gap: 11px;
  position: sticky;
  top: 74px;
  min-width: 0;
}

.export-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.export-card .eyebrow {
  margin-bottom: -2px;
}

.format-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.format-opt {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 10px;
  border-radius: 11px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.36);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.format-opt:hover {
  border-color: var(--border-strong);
}

.format-opt:focus-within {
  outline: 2px solid #67e8f9;
  outline-offset: 2px;
}

.format-opt.selected {
  border-color: rgba(139, 125, 255, 0.55);
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.13), rgba(34, 211, 238, 0.03));
}

.fo-radio {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  border: 2px solid var(--border-strong);
  flex: none;
  margin-top: 2px;
  position: relative;
}

.format-opt.selected .fo-radio {
  border-color: #a5b4fc;
}

.format-opt.selected .fo-radio::after {
  content: '';
  position: absolute;
  inset: 2px;
  border-radius: 50%;
  background: var(--accent-grad);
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
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.fo-tag {
  font-size: 10px;
  font-weight: 600;
  color: var(--muted);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 0 5px;
  line-height: 16px;
}

.fo-desc {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
}

.export-stats {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 9px 10px;
  border-radius: 10px;
  background: rgba(7, 10, 18, 0.36);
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
  font-weight: 600;
}

.export-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.55;
}

.export-note svg {
  flex: none;
  margin-top: 2px;
}

.export-block-hint {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  justify-content: center;
  font-size: 11px;
  color: #fcd34d;
  line-height: 1.5;
  text-align: center;
}

.export-block-hint.ok {
  color: var(--faint);
}

.export-block-hint svg {
  flex: none;
  margin-top: 2px;
}

.export-result {
  margin-top: 4px;
  padding: 11px;
  border-radius: 12px;
  border: 1px solid rgba(52, 211, 153, 0.36);
  background: linear-gradient(180deg, rgba(52, 211, 153, 0.1), rgba(255, 255, 255, 0.02));
  display: flex;
  flex-direction: column;
  gap: 7px;
  animation: fadeUp 0.24s ease both;
}

.er-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.er-icon {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  background: var(--ok-soft);
  color: #6ee7b7;
  flex: none;
}

.er-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #fff;
  line-height: 1.35;
}

.er-sub {
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.4;
}

.er-file {
  font-size: 11.5px;
  color: #a7f3d0;
  word-break: break-all;
  line-height: 1.5;
}

.er-rel {
  font-size: 10.5px;
  color: var(--faint);
  line-height: 1.5;
  word-break: break-all;
}

.er-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.tips-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tips-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
}

.tips-list li {
  position: relative;
  padding-left: 11px;
}

.tips-list li::before {
  content: '';
  position: absolute;
  left: 1px;
  top: 7px;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #8b7dff;
}

.tips-list b {
  color: var(--text-2);
  font-weight: 700;
}

@media (max-width: 1120px) {
  .mixer-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .mixer-side {
    position: static;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    align-items: start;
  }
}

@media (max-width: 860px) {
  .mixer-side {
    grid-template-columns: minmax(0, 1fr);
  }
  .transport {
    top: 57px;
  }
}

@media (max-width: 640px) {
  .tc-controls {
    flex-direction: column;
    align-items: stretch;
  }
  .tc-sliders {
    max-width: none;
    min-width: 0;
  }
  .tc-relation span {
    white-space: normal;
  }
  .transport-master {
    margin-left: 0;
    width: 100%;
  }
}
</style>
