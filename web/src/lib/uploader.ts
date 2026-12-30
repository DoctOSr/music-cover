/**
 * Shared file picking / drag-upload helper for v0.2 pages.
 *
 * - `pickPaths()`: native Electron dialog via `pick_files()` → workspace paths
 *   (Electron copies picked files into `workspace/uploads/picked_<id>/...`; they can be passed to
 *   import, convert_file, train files, export_mix files and audio_file directly).
 * - `uploadFiles(files)`: drag & drop → `save_upload(name, base64)` → workspace paths.
 */
import { reactive, ref } from 'vue'
import { call, callSilent } from './bridge'
import { humanizeError } from './errors'
import { isSupportedAudioFile } from './format'
import { t } from './i18n'
import { fileToBase64 } from './importer'
import { toast } from './toast'

export interface UploadFailure {
  name: string
  error: string
}

export function useFileIntake(opts: { multiple?: boolean } = {}) {
  const multiple = opts.multiple !== false
  const upload = reactive({ active: false, done: 0, total: 0, current: '' })
  const failed = ref<UploadFailure[]>([])
  const uploading = ref(false)

  /** Open the native picker (Electron) and return workspace paths for supported files. */
  async function pickPaths(): Promise<string[]> {
    let res: unknown
    try {
      res = await call<unknown>('pick_files')
    } catch {
      return []
    }
    let paths = Array.isArray(res) ? res.filter((p): p is string => typeof p === 'string' && !!p.trim()) : []
    if (!multiple) paths = paths.slice(0, 1)
    const supported = paths.filter((p) => isSupportedAudioFile(p))
    if (paths.length && !supported.length) {
      toast.warning(t('所选文件不是支持的音频格式'), t('支持 .ncm / mp3 / wav / flac / m4a / aac / ogg 等常见格式'))
      return []
    }
    if (supported.length < paths.length) {
      toast.warning(t('已忽略 {n} 个不支持的文件', { n: paths.length - supported.length }))
    }
    return supported
  }

  /** Upload dragged files via save_upload; returns workspace paths (partial success allowed). */
  async function uploadFiles(files: File[]): Promise<string[]> {
    if (!files.length) return []
    const supported = files.filter((f) => isSupportedAudioFile(f.name))
    const skipped = files.length - supported.length
    if (!supported.length) {
      toast.warning(t('未检测到支持的音频文件'), t('支持 .ncm / mp3 / wav / flac / m4a / aac / ogg 等常见格式'))
      return []
    }
    if (skipped > 0) toast.warning(t('已忽略 {n} 个不支持的文件', { n: skipped }))
    const list = multiple ? supported : supported.slice(0, 1)
    const paths: string[] = []
    const errs: UploadFailure[] = []
    upload.active = true
    uploading.value = true
    upload.total = list.length
    upload.done = 0
    upload.current = list[0].name
    for (let i = 0; i < list.length; i++) {
      const file = list[i]
      upload.current = file.name
      try {
        const b64 = await fileToBase64(file)
        const res = await callSilent<{ path?: string }>('save_upload', [file.name, b64], { timeoutMs: 300_000 })
        if (!res || typeof res.path !== 'string' || !res.path) throw new Error(t('上传后未返回文件路径'))
        paths.push(res.path)
      } catch (err) {
        errs.push({ name: file.name, error: humanizeError(err) })
      }
      upload.done = i + 1
    }
    upload.active = false
    upload.current = ''
    uploading.value = false
    failed.value = errs
    if (errs.length) {
      toast.warning(t('{n} 个文件上传失败', { n: errs.length }), errs.map((f) => t('{file}：{err}', { file: f.name, err: f.error })).join(t('；')))
    }
    return paths
  }

  function clearFailed(): void {
    failed.value = []
  }

  return { multiple, upload, uploading, failed, pickPaths, uploadFiles, clearFailed }
}
