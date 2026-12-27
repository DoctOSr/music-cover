<script setup lang="ts">
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import Waveform from './Waveform.vue'
import { isAuditionLoading, isAuditionPaused, isAuditionPlaying, auditionProgress, stemAuditionKey, toggleStemAudition } from '@/lib/audition'
import { formatDuration, kindMeta } from '@/lib/format'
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
  }>(),
  { entry: undefined, busy: false, sourceLabel: '', modelLabel: '', convertedChildren: () => [] },
)

const emit = defineEmits<{
  (e: 'delete', stem: Stem): void
  (e: 'retry', stem: Stem): void
  (e: 'go-rvc', stem: Stem): void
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
const canConvert = computed(() => ['vocals', 'speaker', 'chorus'].includes(props.stem.kind))
const isVocalKind = computed(() => ['vocals', 'speaker', 'chorus'].includes(props.stem.kind))

function onPlay(): void {
  if (!waveOk.value) return
  void toggleStemAudition(props.projectId, props.stem.id, props.stem.label)
}

function sourceText(): string {
  return props.sourceLabel || '源人声已删除'
}
</script>

<template>
  <article class="stem-card card" :class="{ playing: playing || paused, 'is-error': waveErr }">
    <div class="sc-head">
      <div class="sc-title-wrap">
        <span class="kind-badge" :style="kindStyle"><span class="kd-dot" />{{ meta.label }}</span>
        <h3 class="sc-label" :title="stem.label">{{ stem.label }}</h3>
      </div>
      <div class="sc-actions">
        <button
          type="button"
          class="btn btn-sm"
          :class="{ 'btn-primary': playing }"
          :disabled="!waveOk"
          :aria-label="`${playing ? '暂停' : '试听'} ${stem.label}`"
          :title="waveOk ? '试听此音轨' : '音频尚未加载'"
          @click="onPlay"
        >
          <span v-if="decoding" class="spinner" />
          <AppIcon v-else :name="playing ? 'pause' : 'play'" :size="12" />
          {{ decoding ? '解码中' : playing ? '暂停' : paused ? '继续' : '试听' }}
        </button>
        <button
          type="button"
          class="icon-btn danger"
          :disabled="busy"
          :aria-label="`删除 ${stem.label}`"
          :title="busy ? '任务运行中，暂不能删除' : '删除此音频片段'"
          @click="emit('delete', stem)"
        >
          <AppIcon name="trash" :size="15" />
        </button>
      </div>
    </div>

    <div class="sc-wave">
      <Waveform
        v-if="waveOk"
        :peaks="entry?.peaks || []"
        :progress="progress"
        :height="50"
        :accent="meta.color"
        :accent2="meta.color2"
        :aria-label="`${stem.label} 波形`"
      />
      <div v-else-if="waveErr" class="sc-wave-err">
        <AppIcon name="alert" :size="14" />
        <span>波形与试听不可用：{{ entry?.error || '加载失败' }}</span>
        <button type="button" class="link-btn" @click="emit('retry', stem)">重试</button>
      </div>
      <div v-else class="sc-wave-loading">
        <div class="skeleton" style="height: 44px; width: 100%" />
      </div>
    </div>

    <div class="sc-meta">
      <span class="sc-meta-item"><AppIcon name="clock" :size="12" /> {{ formatDuration(duration) }}</span>
      <span v-if="stem.sample_rate" class="sc-meta-item">{{ (stem.sample_rate / 1000).toFixed(1) }} kHz</span>
      <span v-if="stem.channels" class="sc-meta-item">{{ stem.channels === 1 ? '单声道' : '立体声' }}</span>
      <span v-if="stem.kind === 'speaker'" class="sc-meta-item faint">非本人片段已静音，时间轴与原曲对齐</span>
      <span v-if="stem.kind === 'converted'" class="sc-rel">
        <AppIcon name="wand" :size="12" />
        由「{{ sourceText() }}」转换<span v-if="modelLabel"> · {{ modelLabel }}</span>
      </span>
      <span v-else-if="convertedChildren.length" class="sc-rel">
        <AppIcon name="sparkles" :size="12" />
        已生成 {{ convertedChildren.length }} 个转换版本：
        {{ convertedChildren.map((c) => c.model_label || c.label).join('、') }}
      </span>
    </div>

    <div v-if="isVocalKind" class="sc-foot">
      <button v-if="canConvert" type="button" class="link-btn" @click="emit('go-rvc', stem)">
        <AppIcon name="rvc" :size="13" /> 用这个声音去转换音色
      </button>
      <span v-if="stem.kind === 'vocals' && convertedChildren.length" class="sc-foot-note">可重新转换为其他音色</span>
    </div>
  </article>
</template>

<style scoped>
.stem-card {
  padding: 15px 16px 13px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.stem-card:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.stem-card.playing {
  border-color: rgba(139, 125, 255, 0.45);
  box-shadow: 0 20px 46px -28px rgba(124, 108, 255, 0.8), var(--shadow);
}

.stem-card.is-error {
  border-color: rgba(251, 113, 133, 0.32);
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
  font-size: 14.5px;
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
  gap: 6px;
  flex: none;
}

.sc-wave {
  min-height: 50px;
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
  min-height: 44px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px dashed rgba(251, 113, 133, 0.35);
  background: rgba(251, 113, 133, 0.06);
  font-size: 11.5px;
  color: #fda4af;
  line-height: 1.5;
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: transparent;
  color: #a5b4fc;
  font-size: 12px;
  font-weight: 650;
  padding: 3px 5px;
  margin: -3px -5px;
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.link-btn:hover {
  background: var(--accent-soft);
  color: #c4b5fd;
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

.sc-rel {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #a5b4fc;
  flex-wrap: wrap;
}

.sc-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 9px;
  border-top: 1px dashed var(--border);
}

.sc-foot-note {
  font-size: 11px;
  color: var(--faint);
}
</style>
