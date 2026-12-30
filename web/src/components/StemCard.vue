<script setup lang="ts">
/** Stem result card: waveform + audition + metadata + relation + delete/reveal/convert links. */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import Waveform from './Waveform.vue'
import { t, tm } from '@/lib/i18n'
import {
  auditionProgress,
  isAuditionLoading,
  isAuditionPaused,
  isAuditionPlaying,
  pauseAudition,
  playStemFrom,
  stemAuditionKey,
  toggleStemAudition,
} from '@/lib/audition'
import { convertedToneName } from '@/lib/derived'
import { formatDuration, formatTime, kindMeta } from '@/lib/format'
import type { Stem } from '@/lib/types'
import type { StemPayloadEntry } from '@/lib/use-stem-payloads'

const props = withDefaults(
  defineProps<{
    stem: Stem
    projectId: string
    entry?: StemPayloadEntry
    busy?: boolean
    sourceLabel?: string
    modelLabel?: string
    convertedChildren?: Stem[]
    revealable?: boolean
    showConvertLink?: boolean
  }>(),
  {
    entry: undefined,
    busy: false,
    sourceLabel: '',
    modelLabel: '',
    convertedChildren: () => [],
    revealable: false,
    showConvertLink: true,
  },
)

const emit = defineEmits<{
  (e: 'delete', stem: Stem): void
  (e: 'retry', stem: Stem): void
  (e: 'go-voice', stem: Stem): void
  (e: 'reveal', stem: Stem): void
}>()

const meta = computed(() => kindMeta(props.stem.kind))
const kindStyle = computed(() => ({
  color: meta.value.color,
  background: `${meta.value.color}1f`,
  borderColor: `${meta.value.color}45`,
}))
const key = computed(() => stemAuditionKey(props.projectId, props.stem.id))
const playing = computed(() => isAuditionPlaying(key.value))
const paused = computed(() => isAuditionPaused(key.value))
const decoding = computed(() => isAuditionLoading(key.value))
const progress = computed(() => auditionProgress(key.value))
const waveOk = computed(() => props.entry?.status === 'ok')
const waveErr = computed(() => props.entry?.status === 'error')
const duration = computed(() => props.entry?.payload?.duration ?? props.stem.duration)
const isVocalKind = computed(() => ['vocals', 'speaker', 'chorus'].includes(props.stem.kind))
const sourceText = computed(() => props.sourceLabel || t('源人声已删除'))
/** v0.2.1: converted tracks show the tone name as the main title (old "源 → 音色" labels are stripped). */
const displayName = computed(() => (props.stem.kind === 'converted' ? convertedToneName(props.stem) : props.stem.label))
const childNames = computed(() => props.convertedChildren.map((c) => convertedToneName(c)).join(t('、')))

/* v0.2.2 waveform scrubbing: pause on press → pointer follows → release plays from drop position. */
const pendingRatio = ref<number | null>(null)
let pendingTimer = 0
function clearPendingTimer(): void {
  if (pendingTimer) {
    window.clearTimeout(pendingTimer)
    pendingTimer = 0
  }
}
function setPending(r: number | null, holdMs = 1600): void {
  clearPendingTimer()
  pendingRatio.value = r
  if (r != null) {
    pendingTimer = window.setTimeout(() => {
      pendingTimer = 0
      pendingRatio.value = null
    }, holdMs)
  }
}
function clearPending(): void {
  clearPendingTimer()
  pendingRatio.value = null
}
const shownProgress = computed(() => pendingRatio.value ?? progress.value)
watch([progress, playing], ([pr, pl]) => {
  if (pendingRatio.value == null) return
  if (pl && Math.abs(pr - pendingRatio.value) < 0.12) clearPending()
})
watch(progress, (pr) => {
  if (pendingRatio.value != null && Math.abs(pr - pendingRatio.value) < 0.06) clearPending()
})
onBeforeUnmount(clearPendingTimer)

function onScrubStart(r: number): void {
  if (playing.value) pauseAudition()
  setPending(r)
}
function onScrub(r: number): void {
  setPending(r)
}
function onScrubEnd(r: number): void {
  setPending(r, 1800)
  if (!props.projectId) return
  void playStemFrom(props.projectId, props.stem.id, r, displayName.value)
}
function onScrubCancel(): void {
  clearPending()
}
function onWaveSeek(r: number): void {
  // End (≈1.0): park the pointer at the end instead of playing a zero-length tail (would reset to 0).
  if (r >= 0.995) {
    if (playing.value) pauseAudition()
    setPending(r, 5000)
    return
  }
  setPending(r, 1800)
  if (!props.projectId) return
  void playStemFrom(props.projectId, props.stem.id, r, displayName.value)
}

function onPlay(): void {
  if (!waveOk.value) return
  clearPending()
  void toggleStemAudition(props.projectId, props.stem.id, displayName.value)
}
</script>

<template>
  <article
    class="stem-card card"
    :class="{ playing: playing || paused, 'is-error': waveErr }"
    :data-playing="playing ? 'true' : 'false'"
    :data-paused="paused ? 'true' : 'false'"
    :data-stem-id="stem.id"
    :data-kind="stem.kind"
  >
    <div class="sc-head">
      <div class="sc-title-wrap">
        <span class="kind-badge" :style="kindStyle"><span class="kd-dot" />{{ meta.label }}</span>
        <h3 class="sc-label" :title="displayName">{{ displayName }}</h3>
      </div>
      <div class="sc-actions">
        <button
          type="button"
          class="btn btn-sm"
          :class="{ 'btn-primary': playing }"
          :disabled="!waveOk"
          :aria-label="t('{action} {name}', { action: playing ? t('暂停') : t('试听'), name: displayName })"
          :title="waveOk ? t('试听此音轨') : t('音频尚未加载')"
          @click="onPlay"
        >
          <span v-if="decoding" class="spinner" />
          <AppIcon v-else :name="playing ? 'pause' : 'play'" :size="12" />
          {{ decoding ? t('解码中') : playing ? t('暂停') : paused ? t('继续') : t('试听') }}
        </button>
        <button
          v-if="revealable"
          type="button"
          class="icon-btn btn-sm"
          :aria-label="t('在文件夹中显示 {name}', { name: displayName })"
          :title="t('在文件夹中显示')"
          @click="emit('reveal', stem)"
        >
          <AppIcon name="folderOpen" :size="14" />
        </button>
        <button
          type="button"
          class="icon-btn danger btn-sm"
          :disabled="busy"
          :aria-label="t('删除 {name}', { name: displayName })"
          :title="busy ? t('任务运行中，暂不能删除') : t('删除此音频片段')"
          @click="emit('delete', stem)"
        >
          <AppIcon name="trash" :size="14" />
        </button>
      </div>
    </div>

    <div class="sc-wave">
      <Waveform
        v-if="waveOk"
        :peaks="entry?.peaks || []"
        :progress="shownProgress"
        :height="48"
        :accent="meta.color"
        :accent2="meta.color2"
        :interactive="true"
        :playing="playing"
        :duration="duration || 0"
        :stem-id="stem.id"
        :kind="stem.kind"
        :aria-label="t('{name} 波形（可拖动定位）', { name: displayName })"
        @scrub-start="onScrubStart"
        @scrub="onScrub"
        @scrub-end="onScrubEnd"
        @scrub-cancel="onScrubCancel"
        @seek="onWaveSeek"
      />
      <div v-else-if="waveErr" class="sc-wave-err">
        <AppIcon name="alert" :size="14" />
        <span>{{ t('波形与试听不可用：{err}', { err: entry?.error ? tm(entry.error) : t('加载失败') }) }}</span>
        <button type="button" class="link-text" @click="emit('retry', stem)">{{ t('重试') }}</button>
      </div>
      <div v-else class="sc-wave-loading">
        <div class="skeleton" style="height: 42px; width: 100%" />
      </div>
    </div>

    <div class="sc-meta">
      <span class="sc-meta-item sc-time num" data-testid="audition-time" :title="t('当前播放位置 / 总时长（可拖动波形定位）')">
        <AppIcon name="clock" :size="12" /> {{ formatTime(shownProgress * (duration || 0)) }} / {{ formatDuration(duration) }}
      </span>
      <span v-if="stem.sample_rate" class="sc-meta-item">{{ (stem.sample_rate / 1000).toFixed(1) }} kHz</span>
      <span v-if="stem.channels" class="sc-meta-item">{{ stem.channels === 1 ? t('单声道') : t('立体声') }}</span>
      <span v-if="stem.kind === 'speaker'" class="sc-meta-item faint">{{ t('非本人片段已静音，时间轴与原曲对齐') }}</span>
      <span v-if="stem.kind === 'converted'" class="sc-rel">
        <AppIcon name="wand" :size="12" />
        {{ t('由「{src}」转换', { src: sourceText }) }}<span v-if="modelLabel"> · {{ modelLabel }}</span>
      </span>
      <span v-else-if="convertedChildren.length" class="sc-rel">
        <AppIcon name="sparkles" :size="12" />
        {{ t('已生成 {n} 个转换版本：{names}', { n: convertedChildren.length, names: childNames }) }}
      </span>
    </div>

    <div v-if="showConvertLink && isVocalKind" class="sc-foot">
      <button type="button" class="link-text" @click="emit('go-voice', stem)">
        <AppIcon name="rvc" :size="13" /> {{ t('用这个声音去转换音色') }}
      </button>
      <span v-if="stem.kind === 'vocals' && convertedChildren.length" class="sc-foot-note">{{ t('可重新转换为其他音色') }}</span>
    </div>
  </article>
</template>

<style scoped>
.stem-card {
  padding: 14px 15px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.stem-card:hover {
  border-color: var(--border-strong);

}

.stem-card.playing {
  border-color: rgba(77, 163, 255, 0.45);
  box-shadow: none;
}

.stem-card.is-error {
  border-color: rgba(255, 69, 58, 0.32);
}

.sc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.sc-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex-wrap: wrap;
}

.sc-label {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.01em;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.sc-actions {
  display: flex;
  align-items: center;
  gap: 5px;
  flex: none;
}

.sc-wave {
  min-height: 48px;
  display: flex;
  align-items: center;
}

.sc-wave-loading {
  width: 100%;
}

.sc-wave-err {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  width: 100%;
  min-height: 42px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px dashed rgba(255, 69, 58, 0.35);
  background: rgba(255, 69, 58, 0.06);
  font-size: 11.5px;
  color: #ff7a72;
  line-height: 1.5;
}

.sc-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px 12px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}

.sc-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-variant-numeric: tabular-nums;
}

.sc-time {
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
  min-width: 92px;
}

.sc-rel {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #6ab4ff;
  flex-wrap: wrap;
}

.sc-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.sc-foot-note {
  font-size: 11px;
  color: var(--faint);
}
</style>
