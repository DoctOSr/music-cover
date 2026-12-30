<script setup lang="ts">
/**
 * Logic-style sub-tabs (v0.2.2): segmented / underline tabs with optional count badges.
 *
 * - v-model = active tab key; emits `update:modelValue` + `change`.
 * - Accessibility: role=tablist/tab, aria-selected, roving tabindex, ArrowLeft/Right/Home/End.
 * - data-testid: container `subtabs`; each tab `subtab-<key>` (override with item.testid).
 *   Pair each tab with a panel: `<section role="tabpanel" :id="`subtab-panel-${active}`" :aria-labelledby="`subtab-${active}`">`.
 * - Standard keys: voice `convert|models|results`; mix `mix|export`; separate `settings|results`; train `settings|models`.
 */
import { t } from '@/lib/i18n'
import { nextTick, ref } from 'vue'
import AppIcon from './AppIcon.vue'

export interface SubTabItem {
  key: string
  label: string
  /** Optional count badge (e.g. results count / model count). */
  count?: number | string | null
  /** Optional leading icon (AppIcon name). */
  icon?: string
  /** Optional extra badge text (e.g. "新"). */
  badge?: string
  badgeClass?: string
  disabled?: boolean
  title?: string
  /** Override data-testid (default `subtab-<key>`). */
  testid?: string
}

const props = withDefaults(
  defineProps<{
    tabs: SubTabItem[]
    modelValue: string
    ariaLabel?: string
    variant?: 'underline' | 'segmented'
    testidPrefix?: string
  }>(),
  { ariaLabel: t('子页签'), variant: 'underline', testidPrefix: '' },
)

const emit = defineEmits<{
  (e: 'update:modelValue', key: string): void
  (e: 'change', key: string): void
}>()

const btns = ref<HTMLButtonElement[]>([])

function setBtn(el: Element | ComponentPublicInstance | null, i: number): void {
  if (el && el instanceof HTMLButtonElement) btns.value[i] = el
}

function testidOf(t: SubTabItem): string {
  if (t.testid) return t.testid
  return props.testidPrefix ? `subtab-${props.testidPrefix}-${t.key}` : `subtab-${t.key}`
}

function select(t: SubTabItem, focus = false): void {
  if (t.disabled) return
  if (t.key !== props.modelValue) {
    emit('update:modelValue', t.key)
    emit('change', t.key)
  }
  if (focus) {
    const i = props.tabs.findIndex((x) => x.key === t.key)
    void nextTick(() => btns.value[i]?.focus())
  }
}

function onKeydown(e: KeyboardEvent, i: number): void {
  const list = props.tabs
  if (!list.length) return
  let next = i
  if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (i + 1) % list.length
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (i - 1 + list.length) % list.length
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = list.length - 1
  else return
  e.preventDefault()
  let tries = 0
  const step = e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 1
  while (list[next]?.disabled && tries < list.length) {
    next = (next + step + list.length) % list.length
    tries++
  }
  const t = list[next]
  if (t && !t.disabled) select(t, true)
}
</script>

<script lang="ts">
import type { ComponentPublicInstance } from 'vue'
</script>

<template>
  <div
    class="subtabs"
    :class="[`subtabs-${variant}`]"
    role="tablist"
    :aria-label="ariaLabel"
    data-testid="subtabs"
    :data-subtab-variant="variant"
  >
    <button
      v-for="(t, i) in tabs"
      :key="t.key"
      :ref="(el) => setBtn(el, i)"
      type="button"
      class="subtab"
      :class="{ active: t.key === modelValue, disabled: t.disabled }"
      role="tab"
      :id="`subtab-${t.key}`"
      :aria-selected="t.key === modelValue"
      :tabindex="t.key === modelValue ? 0 : -1"
      :disabled="t.disabled"
      :title="t.title || t.label"
      :data-testid="testidOf(t)"
      :data-subtab-key="t.key"
      @click="select(t)"
      @keydown="onKeydown($event, i)"
    >
      <AppIcon v-if="t.icon" :name="t.icon" :size="14" class="subtab-icon" />
      <span class="subtab-label">{{ t.label }}</span>
      <span
        v-if="t.count !== undefined && t.count !== null && t.count !== ''"
        class="subtab-count num"
        :data-subtab-count="t.count"
      >({{ t.count }})</span>
      <span v-if="t.badge" class="subtab-badge" :class="t.badgeClass">{{ t.badge }}</span>
    </button>
  </div>
</template>

<style scoped>
.subtabs {
  display: flex;
  align-items: center;
  min-width: 0;
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
  user-select: none;
}

.subtabs::-webkit-scrollbar {
  display: none;
}

/* underline variant (default): hairline row + blue active underline */
.subtabs-underline {
  gap: 2px;
  border-bottom: 1px solid #3a3a3d;
}

.subtabs-underline .subtab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 38px;
  padding: 0 12px;
  border: none;
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  background: transparent;
  color: var(--muted);
  font-family: inherit;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  flex: none;
  transition: color 0.14s ease, background 0.14s ease, border-color 0.14s ease;
}

.subtabs-underline .subtab:hover:not(.disabled) {
  color: var(--text);
  background: #26262a;
}

.subtabs-underline .subtab.active {
  color: #ffffff;
  font-weight: 600;
  border-bottom-color: var(--accent);
}

.subtabs-underline .subtab:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
  border-radius: 6px 6px 0 0;
}

/* segmented variant: Logic-style compact control */
.subtabs-segmented {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  border: 1px solid #3a3a3d;
  border-radius: 8px;
  background: #1f1f21;
  max-width: 100%;
}

.subtabs-segmented .subtab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--muted);
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  flex: none;
  transition: color 0.14s ease, background 0.14s ease, border-color 0.14s ease;
}

.subtabs-segmented .subtab:hover:not(.disabled) {
  color: var(--text);
  background: #2a2a2d;
}

.subtabs-segmented .subtab.active {
  color: #ffffff;
  font-weight: 600;
  background: #3a3a3e;
  border-color: #4a4a4e;
}

.subtabs-segmented .subtab:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

.subtab:disabled,
.subtab.disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.subtab-icon {
  flex: none;
  color: inherit;
}

.subtab-label {
  line-height: 1;
}

.subtab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 17px;
  padding: 0 2px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 11px;
  font-weight: 500;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  flex: none;
}

.subtab.active .subtab-count {
  color: #9ecbff;
}

.subtab-badge {
  display: inline-flex;
  align-items: center;
  height: 17px;
  padding: 0 5px;
  border-radius: 4px;
  background: var(--surface-3);
  border: 1px solid var(--border);
  color: var(--muted);
  font-size: 11px;
  font-weight: 500;
  line-height: 1;
}
</style>
