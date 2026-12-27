<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { confirmState, resolveConfirm } from '@/lib/confirm'

const confirmBtn = ref<HTMLButtonElement | null>(null)
const cancelBtn = ref<HTMLButtonElement | null>(null)

function onKeydown(e: KeyboardEvent): void {
  if (!confirmState.open) return
  if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    resolveConfirm(false)
  } else if (e.key === 'Tab') {
    // Minimal focus trap between the two dialog buttons.
    const a = cancelBtn.value
    const b = confirmBtn.value
    if (!a || !b) return
    const active = document.activeElement
    if (e.shiftKey && active === a) {
      e.preventDefault()
      b.focus()
    } else if (!e.shiftKey && active === b) {
      e.preventDefault()
      a.focus()
    }
  }
}

watch(
  () => confirmState.open,
  async (open) => {
    if (typeof document === 'undefined') return
    document.body.style.overflow = open ? 'hidden' : ''
    if (open) {
      await nextTick()
      // Destructive dialogs default to "cancel" to avoid accidental Enter-confirm.
      if (confirmState.danger) cancelBtn.value?.focus()
      else confirmBtn.value?.focus()
    }
  },
)

onMounted(() => window.addEventListener('keydown', onKeydown, true))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown, true)
  if (typeof document !== 'undefined') document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="confirmState.open"
      class="modal-backdrop"
      role="presentation"
      @mousedown.self="resolveConfirm(false)"
    >
      <div
        class="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-message"
      >
        <div class="modal-head">
          <div class="modal-icon" :class="{ danger: confirmState.danger }">
            <AppIcon :name="confirmState.icon" :size="19" :stroke-width="1.9" />
          </div>
          <div>
            <div id="confirm-title" class="modal-title">{{ confirmState.title }}</div>
          </div>
        </div>
        <div id="confirm-message" class="modal-body">{{ confirmState.message }}</div>
        <div class="modal-actions">
          <button ref="cancelBtn" type="button" class="btn" @click="resolveConfirm(false)">
            {{ confirmState.cancelText }}
          </button>
          <button
            ref="confirmBtn"
            type="button"
            class="btn"
            :class="confirmState.danger ? 'btn-danger' : 'btn-primary'"
            @click="resolveConfirm(true)"
          >
            <AppIcon v-if="confirmState.danger" name="trash" :size="14" />
            {{ confirmState.confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
