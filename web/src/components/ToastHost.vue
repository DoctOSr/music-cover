<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import { t } from '@/lib/i18n'
import { dismissToast, toasts } from '@/lib/toast'
import type { ToastKind } from '@/lib/types'

const ICON: Record<ToastKind, string> = {
  success: 'check',
  error: 'alert',
  warning: 'alert',
  info: 'info',
}
</script>

<template>
  <div class="toast-host" aria-live="polite" aria-atomic="false">
    <div
      v-for="item in toasts"
      :key="item.id"
      class="toast"
      :class="`toast-${item.kind}`"
      :role="item.kind === 'error' ? 'alert' : 'status'"
    >
      <div class="toast-icon">
        <AppIcon :name="ICON[item.kind]" :size="15" :stroke-width="2.1" />
      </div>
      <div class="toast-body">
        <div class="toast-msg">{{ item.message }}</div>
        <div v-if="item.detail" class="toast-detail">{{ item.detail }}</div>
      </div>
      <button type="button" class="toast-close" :aria-label="t('关闭提示')" @click="dismissToast(item.id)">
        <AppIcon name="x" :size="13" :stroke-width="2.2" />
      </button>
    </div>
  </div>
</template>
