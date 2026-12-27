/** Shared drag-and-drop import plumbing (global window drop → Library page import). */
import { ref } from 'vue'

export const pendingDropFiles = ref<File[]>([])
export const dragActive = ref(false)

type DropHandler = (files: File[]) => void
let handler: DropHandler | null = null

export function registerDropHandler(fn: DropHandler | null): void {
  handler = fn
}

export function dispatchDropFiles(files: File[]): boolean {
  if (!handler) return false
  handler(files)
  return true
}

export function queueDropFiles(files: File[]): void {
  pendingDropFiles.value = [...pendingDropFiles.value, ...files]
}

export function takePendingDropFiles(): File[] {
  const files = pendingDropFiles.value
  pendingDropFiles.value = []
  return files
}

/** Read a File as pure base64 (data-URL prefix stripped); what `save_upload` accepts. */
export function fileToBase64(file: File): Promise<string> {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : ''
      const comma = result.indexOf(',')
      resolve(comma >= 0 ? result.slice(comma + 1) : result)
    }
    reader.onerror = () => reject(new Error(`无法读取文件「${file.name}」，请检查文件权限`))
    reader.onabort = () => reject(new Error(`读取文件「${file.name}」被中断`))
    try {
      reader.readAsDataURL(file)
    } catch {
      reject(new Error(`无法读取文件「${file.name}」`))
    }
  })
}
