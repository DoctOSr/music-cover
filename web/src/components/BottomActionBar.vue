<script setup lang="ts">
/**
 * Fixed bottom action bar (v0.2.2, Logic-style): always visible at the bottom of the app area,
 * solid surface + top hairline, left = current summary, right = actions (extra slots + primary).
 *
 * - Teleported to <body> and `position: fixed; left: var(--sidebar-w); bottom: 0` so it never drifts
 *   with page content / transforms and stays fixed while scrolling. Height = `--actionbar-h` (68px).
 *   Left summary is a single inline row of chips (`.ab-row` wrappers are `display: contents`);
 *   right actions: primary 42px, other buttons 36px.
 * - Adds `html.has-actionbar` while mounted → main.css gives `.page-wrap` bottom padding and lifts
 *   `.toast-host` above the bar so Toasts never overlap it.
 * - data-testid: bar `actionbar`; summary `actionbar-summary`; primary button `action-primary`
 *   (override with `primaryTestid`). Slots: `#summary`, `#actions` / default.
 */
import { t } from '@/lib/i18n'
import { onBeforeUnmount, onMounted } from 'vue'
import AppIcon from './AppIcon.vue'

const props = withDefaults(
  defineProps<{
    /** Plain-text summary shown when the `#summary` slot is not used. */
    summary?: string
    /** Primary action label; omit to render only the slots. */
    primaryLabel?: string
    primaryDisabled?: boolean
    primaryLoading?: boolean
    primaryLoadingLabel?: string
    primaryTitle?: string
    primaryIcon?: string
    primaryTestid?: string
    primaryClass?: string
    ariaLabel?: string
    testid?: string
  }>(),
  {
    summary: '',
    primaryLabel: '',
    primaryDisabled: false,
    primaryLoading: false,
    primaryLoadingLabel: '',
    primaryTitle: '',
    primaryIcon: '',
    primaryTestid: 'action-primary',
    primaryClass: '',
    ariaLabel: t('底部操作栏'),
    testid: 'actionbar',
  },
)

const emit = defineEmits<{ (e: 'primary'): void }>()

let barCount = 0

function syncClass(on: boolean): void {
  if (typeof document === 'undefined') return
  barCount = Math.max(0, barCount + (on ? 1 : -1))
  document.documentElement.classList.toggle('has-actionbar', barCount > 0)
}

onMounted(() => syncClass(true))
onBeforeUnmount(() => syncClass(false))
void props
</script>

<template>
  <Teleport to="body">
    <div class="actionbar" :data-testid="testid" role="region" :aria-label="ariaLabel">
      <div class="actionbar-inner" data-testid="actionbar-inner">
        <div class="ab-summary" data-testid="actionbar-summary">
          <slot name="summary">
            <span v-if="summary" class="ab-summary-text">{{ summary }}</span>
          </slot>
        </div>
        <div class="ab-actions">
          <slot name="actions" />
          <slot />
          <button
            v-if="primaryLabel"
            type="button"
            class="btn btn-primary ab-primary"
            :class="primaryClass"
            :data-testid="primaryTestid"
            :disabled="primaryDisabled || primaryLoading"
            :title="primaryTitle || primaryLabel"
            @click="emit('primary')"
          >
            <span v-if="primaryLoading" class="spinner on-solid" />
            <AppIcon v-else-if="primaryIcon" :name="primaryIcon" :size="15" />
            {{ primaryLoading ? primaryLoadingLabel || primaryLabel : primaryLabel }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.actionbar {
  position: fixed;
  left: var(--sidebar-w, 212px);
  right: 0;
  bottom: 0;
  z-index: 45;
  height: var(--actionbar-h, 68px);
  background: #2a2a2d;
  border-top: 1px solid #3a3a3d;
  box-shadow: 0 -8px 22px rgba(0, 0, 0, 0.28);
  padding-bottom: env(safe-area-inset-bottom, 0px);
  /* Opacity-only entrance: no translateY, so the bar is geometrically pinned to the viewport bottom
     from the first frame (no transient +6px drift for automated layout checks / no visual drift). */
  animation: ab-in 0.14s ease both;
}

@keyframes ab-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.actionbar-inner {
  height: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 24px;
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.ab-summary {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: nowrap;
  overflow: hidden;
  font-size: 12.5px;
  color: var(--text-2);
  line-height: 1.4;
}

.ab-summary-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ab-summary :deep(.ab-chip) {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: #1f1f21;
  color: var(--text-2);
  font-size: 11.5px;
  line-height: 1;
  white-space: nowrap;
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ab-summary :deep(.ab-chip b) {
  color: var(--text);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ab-summary :deep(.ab-chip svg) {
  color: var(--muted);
  flex: none;
}

.ab-summary :deep(.ab-chip.ok) {
  border-color: rgba(76, 217, 100, 0.32);
  background: rgba(76, 217, 100, 0.07);
  color: #8bea95;
}

.ab-summary :deep(.ab-chip.ok b) {
  color: #b7f4bd;
}

.ab-summary :deep(.ab-chip.warn) {
  border-color: rgba(255, 179, 0, 0.36);
  background: rgba(255, 179, 0, 0.07);
  color: #ffd166;
}

.ab-summary :deep(.ab-chip.warn b) {
  color: #ffe0a3;
}

.ab-summary :deep(.ab-chip.off) {
  color: var(--muted);
}

.ab-summary :deep(.ab-chip.off b) {
  color: var(--text-2);
}

.ab-summary :deep(.ab-label) {
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
  flex: none;
}

.ab-summary :deep(.ab-sep) {
  width: 1px;
  height: 16px;
  background: var(--border);
  flex: none;
}

.ab-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}

/* Right-side actions (68px bar): built-in primary 42px; extra .btn/.icon-btn in #actions = 36px. */
.ab-actions {
  align-items: center;
  gap: 6px;
}

.ab-primary {
  min-width: 138px;
  height: 42px;
  padding: 0 18px;
  font-size: 13.5px;
  font-weight: 600;
  border-radius: 7px;
  gap: 6px;
}

.ab-actions :deep(.btn:not(.ab-primary)) {
  height: 36px;
  padding: 0 12px;
  font-size: 12.5px;
  border-radius: 7px;
  gap: 5px;
}

.ab-actions :deep(.icon-btn:not(.ab-primary)) {
  height: 36px;
  min-width: 36px;
  width: 36px;
}

.ab-actions :deep(.btn:not(.ab-primary) svg) {
  flex: none;
}

@media (max-width: 1120px) {
  .actionbar-inner {
    padding: 0 18px;
  }
}

@media (max-width: 900px) {
  .actionbar-inner {
    gap: 8px;
    padding: 0 12px;
  }
  .ab-primary {
    min-width: 104px;
    height: 38px;
    padding: 0 10px;
    font-size: 12.5px;
  }
  .ab-actions {
    gap: 5px;
  }
  .ab-actions :deep(.btn:not(.ab-primary)) {
    height: 34px;
    padding: 0 9px;
  }
}
</style>
