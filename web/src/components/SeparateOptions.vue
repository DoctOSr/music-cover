<script setup lang="ts">
/** Separation options (vocal model / dereverb / denoise / multi-singer) shared by new project,
 * project detail "分离" stage and standalone separation tool. Includes readiness blockers. */
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import { t } from '@/lib/i18n'
import { diarizationStatus, UVR_MODEL_LABELS, UVR_MODEL_OPTIONS, uvrBlockers, uvrModelReady } from '@/lib/derived'
import { navigateTo, state } from '@/lib/store'
import type { SeparationOptions } from '@/lib/types'

const props = withDefaults(
  defineProps<{
    modelValue: SeparationOptions
    disabled?: boolean
    showBlockers?: boolean
    compact?: boolean
  }>(),
  { disabled: false, showBlockers: true, compact: false },
)

const emit = defineEmits<{ (e: 'update:modelValue', value: SeparationOptions): void }>()

const opts = computed(() => props.modelValue)
const blockers = computed(() => uvrBlockers(state.value, opts.value))
const diar = computed(() => diarizationStatus(state.value))
const diarReady = computed(() => diar.value.ready)

function patch(p: Partial<SeparationOptions>): void {
  if (props.disabled) return
  emit('update:modelValue', { ...opts.value, ...p })
}

function onMultiSinger(e: Event): void {
  if (!diarReady.value) return
  patch({ multi_singer: (e.target as HTMLInputElement).checked })
}

function modelReady(key: string): boolean {
  return uvrModelReady(state.value, key)
}
</script>

<template>
  <div class="sep-options" :class="{ compact }">
    <div class="field-block">
      <div class="field-label">{{ t('人声 / 伴奏模型') }}</div>
      <div class="model-list" :role="'radiogroup'" :aria-label="t('人声/伴奏模型')">
        <label
          v-for="m in UVR_MODEL_OPTIONS"
          :key="m.value"
          class="model-option"
          :class="{ selected: opts.vocal_model === m.value, disabled }"
        >
          <input
            class="sr-only"
            type="radio"
            name="vocal_model"
            :value="m.value"
            :checked="opts.vocal_model === m.value"
            :disabled="disabled"
            @change="patch({ vocal_model: m.value })"
          />
          <span class="mo-radio" aria-hidden="true" />
          <span class="mo-body">
            <span class="mo-title-row">
              <span class="mo-title">{{ m.title }}</span>
              <span v-if="m.badge" class="badge badge-accent">{{ m.badge }}</span>
              <span v-if="!modelReady(m.value)" class="badge badge-danger">{{ t('模型待下载') }}</span>
            </span>
            <span class="mo-desc">{{ m.desc }}</span>
          </span>
        </label>
      </div>
    </div>

    <div class="field-block">
      <div class="field-label">{{ t('人声后处理') }}</div>
      <div class="toggle-list">
        <label class="toggle-row" :class="{ active: opts.dereverb, warn: opts.dereverb && !modelReady('dereverb'), disabled }">
          <input
            type="checkbox"
            :checked="opts.dereverb"
            :disabled="disabled"
            @change="patch({ dereverb: ($event.target as HTMLInputElement).checked })"
          />
          <span class="tr-body">
            <span class="tr-title-row">
              <span class="tr-title">{{ t('去混响') }} <span class="tr-en">Dereverb</span></span>
              <span v-if="!modelReady('dereverb')" class="badge badge-danger">{{ t('模型待下载') }}</span>
            </span>
            <span class="tr-desc">{{ t('去除人声里的房间混响与回声，让声音更「干」，RVC 转换与训练更干净。') }}</span>
          </span>
        </label>
        <label class="toggle-row" :class="{ active: opts.denoise, warn: opts.denoise && !modelReady('denoise'), disabled }">
          <input
            type="checkbox"
            :checked="opts.denoise"
            :disabled="disabled"
            @change="patch({ denoise: ($event.target as HTMLInputElement).checked })"
          />
          <span class="tr-body">
            <span class="tr-title-row">
              <span class="tr-title">{{ t('降噪') }} <span class="tr-en">Denoise</span></span>
              <span v-if="!modelReady('denoise')" class="badge badge-danger">{{ t('模型待下载') }}</span>
            </span>
            <span class="tr-desc">{{ t('压低人声轨里的底噪与电流声；如果原曲本身很干净，也可以关闭。') }}</span>
          </span>
        </label>
        <label class="toggle-row" :class="{ active: opts.multi_singer, disabled: disabled || !diarReady }">
          <input type="checkbox" :checked="opts.multi_singer" :disabled="disabled || !diarReady" @change="onMultiSinger" />
          <span class="tr-body">
            <span class="tr-title-row">
              <span class="tr-title">{{ t('多人声分轨') }} <span class="tr-en">Multi-singer</span></span>
              <span v-if="!diarReady" class="badge badge-warn">{{ t('模型未就绪') }}</span>
              <span v-else class="badge badge-ok">{{ t('可用') }}</span>
            </span>
            <span class="tr-desc">
              {{ t('按「谁在唱」把对唱/多人歌拆成 人声 A / 人声 B…，同时发声的重叠段落到「合唱/重叠」轨。') }}
              <template v-if="!diarReady">
                {{ t('当前不可用（{reason}）。可先按单人声分离，或', { reason: diar.reason }) }}
                <button type="button" class="inline-link" @click="navigateTo('settings')">{{ t('去设置下载模型') }}</button>{{ t('。') }}
              </template>
              <template v-else>{{ t('只检测到 1 人时会自动退回单人声；同时发声的合唱无法完全拆成独立声部。') }}</template>
            </span>
          </span>
        </label>
      </div>
    </div>

    <div v-if="showBlockers && blockers.length" class="callout warn blockers">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">{{ t('当前选项缺少必要资源，暂时无法开始分离') }}</div>
        <div v-for="b in blockers" :key="b" class="blocker-line">· {{ t('{b}（{label}）', { b, label: UVR_MODEL_LABELS[b] || b }) }}</div>
        <div class="blocker-actions">
          <button type="button" class="btn btn-sm" @click="navigateTo('settings')">
            <AppIcon name="download" :size="13" /> {{ t('前往设置下载') }}
          </button>
          <span class="faint tiny">{{ t('也可先关闭缺少模型的选项（如去混响 / 降噪）') }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sep-options {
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

.field-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.model-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.model-option {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
}

.model-option:hover:not(.disabled) {
  border-color: var(--border-strong);
  background: #2a2a2d;
}

.model-option:focus-within {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.model-option.selected {
  border-color: rgba(77, 163, 255, 0.58);
  background: #2f3034;
  box-shadow: none;
}

.model-option.disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.mo-radio {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid var(--border-strong);
  flex: none;
  margin-top: 1px;
  position: relative;
  transition: border-color 0.16s ease;
}

.model-option.selected .mo-radio {
  border-color: #6ab4ff;
}

.model-option.selected .mo-radio::after {
  content: '';
  position: absolute;
  inset: 2px;
  border-radius: 50%;
  background: var(--accent-grad);
}

.mo-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mo-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.mo-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}

.model-option.selected .mo-title {
  color: #fff;
}

.mo-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}

.toggle-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.toggle-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.toggle-row:hover:not(.disabled) {
  border-color: var(--border-strong);
}

.toggle-row:focus-within {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.toggle-row.active {
  border-color: rgba(77, 163, 255, 0.4);
  background: #2f3034;
}

.toggle-row.warn {
  border-color: rgba(255, 69, 58, 0.36);
}

.toggle-row.disabled {
  opacity: 0.72;
  cursor: not-allowed;
}

.toggle-row input[type='checkbox'] {
  accent-color: #4da3ff;
  width: 16px;
  height: 16px;
  margin: 2px 0 0;
  flex: none;
  cursor: pointer;
}

.toggle-row.disabled input {
  cursor: not-allowed;
}

.tr-body {
  min-width: 0;
  flex: 1;
}

.tr-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.tr-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.tr-en {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--faint);
  margin-left: 2px;
}

.tr-desc {
  display: block;
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
}

.inline-link {
  border: none;
  background: transparent;
  color: #6ab4ff;
  font-size: inherit;
  font-weight: 600;
  padding: 0;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.inline-link:hover {
  color: #9ecbff;
}

.blockers {
  margin-top: -2px;
}

.blocker-line {
  font-size: 12px;
  line-height: 1.65;
}

.blocker-actions {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.compact {
  gap: 10px;
}

.compact .mo-desc {
  font-size: 11px;
  line-height: 1.45;
}
</style>
