/** Turn backend / bridge errors into short, human-readable Chinese messages. */

const CLASS_PREFIX = /^[A-Za-z_][\w.]*(?:Error|Exception|Warning):\s*/

const RULES: Array<[RegExp, string]> = [
  [/路径无效|只能访问工作区内的文件/i, '路径无效：只能使用工作区内的文件，请重新选择/上传文件'],
  [/未知桥接方法/i, '当前桌面桥接版本不匹配，请更新应用后重试'],
  [/未找到.*python|python.*(未找到|未安装|not found)|rpc|后端未启动|spawn.*enoent|enoent/i, '本地 Python 后端未就绪，请在「设置 → 运行环境」安装或修复后重试'],
  [/project not found|项目不存在/i, '项目不存在或已被删除，请返回项目列表重新选择'],
  [/stem not found|音轨不存在|音频片段不存在/i, '音轨不存在或已被删除，请刷新后重试'],
  [/model not found|模型不存在/i, '模型不存在或已被删除，请重新选择模型'],
  [/保存点不存在|checkpoint not found/i, '保存点不存在，请重新选择保存点'],
  [/音频文件已丢失|audio file missing/i, '音频文件已丢失，请重新分离或重新转换'],
  [/音频文件不存在/i, '音频文件不存在或已被清理，请重新上传/选择'],
  [/unknown task|不支持的任务/i, '当前后端不支持该任务，请检查安装是否完整'],
  [/no such file|filenotfound|文件不存在/i, '文件不存在或已被移动，请检查后重试'],
  [/failed to fetch|networkerror|network error/i, '与本地引擎通信失败，请重试或重启应用'],
  [/permission denied|not permitted|权限/i, '没有文件访问权限，请检查目录权限后重试'],
  [/no space left|磁盘空间不足|enospc/i, '磁盘空间不足，请清理空间后重试'],
  [/out of memory|内存不足|bad_alloc|killed/i, '内存不足，请关闭其他任务或降低参数后重试'],
  [/deadlock|database is locked/i, '本地数据被占用，请稍后重试'],
  [/timed out|timeout|超时/i, '操作超时，请检查本地引擎是否响应后重试'],
  [/ffmpeg/i, 'FFmpeg 不可用或执行失败，请在设置页检查 FFmpeg 路径后重试'],
]

export function stripErrorClass(message: string): string {
  return message.replace(CLASS_PREFIX, '').trim()
}

export function humanizeError(err: unknown): string {
  let raw = ''
  if (err == null) raw = ''
  else if (typeof err === 'string') raw = err
  else if (err instanceof Error) raw = err.message || err.name
  else if (typeof err === 'object') {
    const anyErr = err as { message?: unknown; error?: unknown; detail?: unknown }
    raw = String(anyErr.message ?? anyErr.error ?? anyErr.detail ?? '').trim() || String(err)
  } else raw = String(err)

  // Electron ipcRenderer.invoke wraps backend errors as:
  //   "Error invoking remote method 'rpc': Error: <message>"
  let msg = raw.replace(/^Error invoking remote method '[^']+':\s*/i, '').trim()
  msg = stripErrorClass(msg)
  // Some webview bridges wrap the original error text in quotes / "Error:" twice.
  msg = stripErrorClass(msg.replace(/^["'`]+|["'`]+$/g, ''))
  if (!msg) return '操作失败，请稍后重试'
  for (const [re, friendly] of RULES) {
    if (re.test(msg)) {
      // Keep a short original suffix when it adds concrete context (e.g. missing filename).
      if (/no such file|filenotfound/i.test(msg)) {
        const m = /[:：]\s*['"]?([^'"\n]{3,120})['"]?$/.exec(msg)
        if (m && m[1] && !/^no such file/i.test(m[1])) {
          return `${friendly}（${m[1]}）`
        }
      }
      return friendly
    }
  }
  if (msg.length > 320) msg = `${msg.slice(0, 317)}…`
  return msg
}
