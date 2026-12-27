/** File → base64 helper for `save_upload` (drag & drop uploads). */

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
