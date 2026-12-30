/** File → base64 helper for `save_upload` (drag & drop uploads). */
import { t } from './i18n'

/** Read a File as pure base64 (data-URL prefix stripped); what `save_upload` accepts. */
export function fileToBase64(file: File): Promise<string> {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : ''
      const comma = result.indexOf(',')
      resolve(comma >= 0 ? result.slice(comma + 1) : result)
    }
    reader.onerror = () => reject(new Error(t('无法读取文件「{file}」，请检查文件权限', { file: file.name })))
    reader.onabort = () => reject(new Error(t('读取文件「{file}」被中断', { file: file.name })))
    try {
      reader.readAsDataURL(file)
    } catch {
      reject(new Error(t('无法读取文件「{file}」', { file: file.name })))
    }
  })
}
