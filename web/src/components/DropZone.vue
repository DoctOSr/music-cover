<script setup lang="ts">
/**
 * File drop zone + native picker trigger. Emits `pick` (parent opens pick_files or uploader) and
 * `drop(files)` (parent uploads via save_upload). Supports single/multiple and compact variants.
 */
import { ref } from 'vue'
import { t } from '@/lib/i18n'
import AppIcon from './AppIcon.vue'

const props = withDefaults(
  defineProps<{
    title?: string
    desc?: string
    hint?: string
    icon?: string
    buttonText?: string
    multiple?: boolean
    disabled?: boolean
    busy?: boolean
    compact?: boolean
    progressText?: string
    progressPct?: number
    formats?: string[]
  }>(),
  {
    title: t('把文件拖到这里，或点击选择'),
    desc: '',
    hint: '',
    icon: 'upload',
    buttonText: t('选择文件'),
    multiple: false,
    disabled: false,
    busy: false,
    compact: false,
    progressText: '',
    progressPct: -1,
    formats: () => ['NCM', 'MP3', 'WAV', 'FLAC', 'M4A', 'AAC', 'OGG'],
  },
)

const emit = defineEmits<{ (e: 'pick'): void; (e: 'drop', files: File[]): void }>()

const dragOver = ref(false)
let depth = 0

function hasFiles(e: DragEvent): boolean {
  const types = e.dataTransfer?.types
  if (!types) return false
  for (let i = 0; i < types.length; i++) if (types[i] === 'Files') return true
  return false
}

function onDragEnter(e: DragEvent): void {
  if (props.disabled || props.busy || !hasFiles(e)) return
  e.preventDefault()
  depth++
  dragOver.value = true
}

function onDragOver(e: DragEvent): void {
  if (props.disabled || props.busy || !hasFiles(e)) return
  e.preventDefault()
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
  dragOver.value = true
}

function onDragLeave(e: DragEvent): void {
  if (!hasFiles(e)) return
  depth = Math.max(0, depth - 1)
  if (depth === 0) dragOver.value = false
}

function onDrop(e: DragEvent): void {
  if (props.disabled || props.busy) return
  const files = Array.from(e.dataTransfer?.files || [])
  depth = 0
  dragOver.value = false
  if (!files.length) return
  e.preventDefault()
  e.stopPropagation()
  emit('drop', props.multiple ? files : [files[0]])
}

function onPick(): void {
  if (props.disabled || props.busy) return
  emit('pick')
}
</script>

<template>
  <div
    class="dropzone"
    :class="{ 'drag-over': dragOver, 'is-busy': busy, 'is-disabled': disabled, compact }"
    :role="disabled ? undefined : 'button'"
    :tabindex="disabled || busy ? undefined : 0"
    :aria-disabled="disabled || busy ? 'true' : undefined"
    :aria-label="title"
    @click="onPick"
    @keydown.enter.prevent="onPick"
    @keydown.space.prevent="onPick"
    @dragenter="onDragEnter"
    @dragover="onDragOver"
    @dragleave="onDragLeave"
    @drop="onDrop"
  >
    <div class="dz-icon">
      <span v-if="busy" class="spinner lg" />
      <AppIcon v-else :name="icon" :size="compact ? 20 : 26" :stroke-width="1.7" />
    </div>
    <div class="dz-body">
      <div class="dz-title">{{ busy ? progressText || t('正在处理…') : title }}</div>
      <div v-if="desc && !compact" class="dz-desc">{{ desc }}</div>
      <div v-if="busy && progressPct >= 0" class="dz-progress">
        <div class="progress thin"><div class="progress-bar running" :style="{ width: `${Math.max(4, progressPct)}%` }" /></div>
        <span class="num">{{ progressPct }}%</span>
      </div>
      <div v-if="!compact && formats.length" class="dz-formats">
        <span v-for="f in formats" :key="f" class="dz-fmt">.{{ f.toLowerCase() }}</span>
      </div>
      <div v-if="hint && !compact" class="dz-hint"><AppIcon name="info" :size="12" /> {{ hint }}</div>
    </div>
    <button
      type="button"
      class="btn btn-sm dz-btn"
      :class="compact ? '' : 'btn-primary'"
      :disabled="disabled || busy"
      @click.stop="onPick"
    >
      <AppIcon name="folderOpen" :size="14" />
      {{ buttonText }}
    </button>
  </div>
</template>

<style scoped>
.dropzone {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 20px 18px;
  border-radius: 8px;
  border: 1.5px dashed rgba(77, 163, 255, 0.38);
  background: #2f3034;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease, box-shadow 0.16s ease;
  text-align: left;
}

.dropzone:hover:not(.is-disabled):not(.is-busy) {
  border-color: rgba(77, 163, 255, 0.68);
  background: #2f3034;
}

.dropzone:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 3px;
}

.dropzone.drag-over {
  border-color: var(--accent);
  border-style: solid;
  background: #2f3034;
  box-shadow: none;

}

.dropzone.is-disabled,
.dropzone.is-busy {
  cursor: default;
  opacity: 0.72;
}

.dropzone.compact {
  padding: 11px 13px;
  gap: 10px;
  border-radius: 8px;
  border-width: 1px;
}

.dz-icon {
  width: 48px;
  height: 48px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  flex: none;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: none;
}

.dropzone.compact .dz-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
}

.dz-body {
  flex: 1;
  min-width: 0;
}

.dz-title {
  font-size: 13.5px;
  font-weight: 700;
  color: #fff;
  line-height: 1.45;
}

.dropzone.compact .dz-title {
  font-size: 12.5px;
  font-weight: 600;
}

.dz-desc {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.6;
  margin-top: 2px;
}

.dz-formats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 7px;
}

.dz-fmt {
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 600;
  color: var(--text-2);
  padding: 1px 5px;
  border-radius: 5px;
  border: 1px solid var(--border);
  background: #1c1c1e;
}

.dz-hint {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  margin-top: 6px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.5;
}

.dz-hint svg {
  flex: none;
  margin-top: 2px;
}

.dz-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 7px;
  font-size: 11px;
  color: #9ecbff;
  font-weight: 700;
}

.dz-progress .progress {
  flex: 1;
  max-width: 220px;
}

.dz-btn {
  flex: none;
}

@media (max-width: 640px) {
  .dropzone {
    flex-wrap: wrap;
  }
  .dz-btn {
    width: 100%;
  }
}
</style>
