import { reactive } from 'vue'
import { t } from './i18n'

export interface ConfirmOptions {
  title: string
  message: string
  confirmText?: string
  cancelText?: string
  danger?: boolean
  icon?: string
}

interface ConfirmState {
  open: boolean
  title: string
  message: string
  confirmText: string
  cancelText: string
  danger: boolean
  icon: string
  resolve: ((value: boolean) => void) | null
}

export const confirmState = reactive<ConfirmState>({
  open: false,
  title: '',
  message: '',
  confirmText: t('确认'),
  cancelText: t('取消'),
  danger: false,
  icon: 'info',
  resolve: null,
})

export function confirmDialog(opts: ConfirmOptions): Promise<boolean> {
  if (confirmState.resolve) {
    const prev = confirmState.resolve
    confirmState.resolve = null
    prev(false)
  }
  return new Promise<boolean>((resolve) => {
    confirmState.open = true
    confirmState.title = opts.title
    confirmState.message = opts.message
    confirmState.confirmText = opts.confirmText ?? t('确认')
    confirmState.cancelText = opts.cancelText ?? t('取消')
    confirmState.danger = !!opts.danger
    confirmState.icon = opts.icon ?? (opts.danger ? 'alert' : 'info')
    confirmState.resolve = resolve
  })
}

export function resolveConfirm(value: boolean): void {
  const resolver = confirmState.resolve
  confirmState.open = false
  confirmState.resolve = null
  resolver?.(value)
}
