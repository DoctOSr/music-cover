<script setup lang="ts">
import AppIcon from './AppIcon.vue'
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
      v-for="t in toasts"
      :key="t.id"
      class="toast"
      :class="`toast-${t.kind}`"
      :role="t.kind === 'error' ? 'alert' : 'status'"
    >
      <div class="toast-icon">
        <AppIcon :name="ICON[t.kind]" :size="15" :stroke-width="2.1" />
      </div>
      <div class="toast-body">
        <div class="toast-msg">{{ t.message }}</div>
        <div v-if="t.detail" class="toast-detail">{{ t.detail }}</div>
      </div>
      <button type="button" class="toast-close" aria-label="关闭提示" @click="dismissToast(t.id)">
        <AppIcon name="x" :size="13" :stroke-width="2.2" />
      </button>
    </div>
  </div>
</template>
