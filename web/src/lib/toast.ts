import { ref } from 'vue'
import { t, tm } from './i18n'
import type { ToastItem, ToastKind } from './types'

export const toasts = ref<ToastItem[]>([])

let seq = 0
const timers = new Map<number, number>()

const DURATIONS: Record<ToastKind, number> = {
  success: 3800,
  info: 4800,
  warning: 6200,
  error: 8000,
}

export function dismissToast(id: number): void {
  const t = timers.get(id)
  if (t != null) {
    window.clearTimeout(t)
    timers.delete(id)
  }
  toasts.value = toasts.value.filter((item) => item.id !== id)
}

export function pushToast(
  kind: ToastKind,
  message: string,
  opts: { detail?: string; duration?: number } = {},
): number {
  const id = ++seq
  const text = tm(String(message ?? '').trim() || t('操作完成'))
  toasts.value = [...toasts.value.slice(-4), { id, kind, message: text, detail: opts.detail ? tm(opts.detail) : undefined }]
  const ms = opts.duration ?? DURATIONS[kind]
  if (ms > 0) {
    const timer = window.setTimeout(() => dismissToast(id), ms)
    timers.set(id, timer)
  }
  return id
}

export function clearToasts(): void {
  for (const id of Array.from(timers.keys())) dismissToast(id)
  toasts.value = []
}

export const toast = {
  success: (message: string, detail?: string) => pushToast('success', message, { detail }),
  error: (message: string, detail?: string) => pushToast('error', message, { detail }),
  info: (message: string, detail?: string) => pushToast('info', message, { detail }),
  warning: (message: string, detail?: string) => pushToast('warning', message, { detail }),
  dismiss: dismissToast,
  clear: clearToasts,
}
