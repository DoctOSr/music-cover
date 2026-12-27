/**
 * Thin wrapper around pywebview's `window.pywebview.api`.
 *
 * - Every bridge method returns a Promise from pywebview; we normalise sync/async results.
 * - `call(name, ...args)` is the single entry point used by the whole UI.
 * - Timeouts and errors are converted to readable messages and surfaced as toasts (unless silent).
 * - No HTTP calls to a local Python server are ever made.
 */
import { humanizeError } from './errors'
import { toast } from './toast'

export type BridgeErrorCode = 'unavailable' | 'unsupported' | 'timeout' | 'failed'

export class BridgeError extends Error {
  code: BridgeErrorCode
  constructor(message: string, code: BridgeErrorCode = 'failed') {
    super(message)
    this.name = 'BridgeError'
    this.code = code
  }
}

const METHOD_LABELS: Record<string, string> = {
  get_state: '读取工作区状态',
  submit: '提交任务',
  job: '查询任务进度',
  jobs: '读取任务列表',
  pick_files: '打开文件选择框',
  save_upload: '上传音频文件',
  audio: '加载音频波形',
  checkpoint_audio: '加载试听音频',
  delete_project: '删除项目',
  delete_stem: '删除音轨',
  set_active_project: '切换当前项目',
  set_active_checkpoint: '设置当前保存点',
  delete_model: '删除模型',
  reveal: '在文件夹中显示',
  save_settings: '保存设置',
  open_workspace: '打开工作目录',
  ping: '连接桌面桥接',
}

const METHOD_TIMEOUTS: Record<string, number> = {
  get_state: 90_000,
  ping: 8_000,
  job: 15_000,
  jobs: 15_000,
  submit: 30_000,
  audio: 120_000,
  checkpoint_audio: 120_000,
  pick_files: 0, // user may take as long as they like in the native dialog
  save_upload: 240_000,
  delete_project: 30_000,
  delete_stem: 30_000,
  set_active_project: 20_000,
  set_active_checkpoint: 20_000,
  delete_model: 30_000,
  reveal: 15_000,
  save_settings: 30_000,
  open_workspace: 15_000,
}

const DEFAULT_TIMEOUT = 30_000

export function bridgeApi(): PywebviewApi | undefined {
  if (typeof window === 'undefined') return undefined
  return window.pywebview?.api
}

/**
 * pywebview (api.js + finish.js) creates an EMPTY `window.pywebview = { api: {} }` at document start
 * and only populates the real methods in `finish.js` (didFinishNavigation), right before dispatching
 * `pywebviewready`. Checking `!!window.pywebview.api` therefore races and can resolve before any
 * method exists — so readiness means "the API methods are actually callable".
 */
export function hasBridgeApi(api: PywebviewApi | null | undefined): boolean {
  if (!api || typeof api !== 'object') return false
  const a = api as Record<string, unknown>
  return typeof a.get_state === 'function' && typeof a.submit === 'function' && typeof a.job === 'function'
}

export function isBridgeReady(): boolean {
  return hasBridgeApi(bridgeApi())
}

export function isMockMode(): boolean {
  // `__MOCK_MODE__` is a compile-time constant: `false` in the production build, so the whole
  // expression (and the window flag string) is stripped from web/dist.
  return __MOCK_MODE__ && typeof window !== 'undefined' && !!window.__MUSICCOVER_MOCK__
}

/**
 * Wait for pywebview to inject `window.pywebview.api` and fire `pywebviewready`.
 * Keeps listening for `pywebviewready` AND polling until the API methods are callable (an empty
 * `window.pywebview.api` placeholder does not count). Resolves false after `timeoutMs` if the page
 * was opened in a plain browser.
 */
export function waitForBridge(timeoutMs = 20_000): Promise<boolean> {
  if (isBridgeReady()) return Promise.resolve(true)
  return new Promise<boolean>((resolve) => {
    let settled = false
    let timer = 0
    let poll = 0
    const finish = (ok: boolean) => {
      if (settled) return
      settled = true
      window.clearTimeout(timer)
      window.clearInterval(poll)
      window.removeEventListener('pywebviewready', onReady)
      document.removeEventListener('pywebviewready', onReady as EventListener)
      resolve(ok)
    }
    const onReady = () => {
      if (isBridgeReady()) finish(true)
    }
    window.addEventListener('pywebviewready', onReady)
    document.addEventListener('pywebviewready', onReady as EventListener)
    // pywebview usually fires the event, but polling covers older / race-prone injections.
    poll = window.setInterval(onReady, 120)
    timer = window.setTimeout(() => finish(isBridgeReady()), timeoutMs)
    onReady()
  })
}

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  if (!ms || ms <= 0) return promise
  return new Promise<T>((resolve, reject) => {
    const timer = window.setTimeout(() => {
      reject(new BridgeError(`「${label}」超时（${Math.round(ms / 1000)} 秒），请检查本地引擎是否卡住后重试`, 'timeout'))
    }, ms)
    promise.then(
      (value) => {
        window.clearTimeout(timer)
        resolve(value)
      },
      (err) => {
        window.clearTimeout(timer)
        reject(err)
      },
    )
  })
}

export interface CallOptions {
  /** Do not toast automatically; caller handles the error. */
  silent?: boolean
  /** Override the default per-method timeout (0 = no timeout). */
  timeoutMs?: number
}

export async function callOpts<T = unknown>(name: string, args: unknown[], opts: CallOptions = {}): Promise<T> {
  const label = METHOD_LABELS[name] || name
  const notify = (message: string) => {
    if (!opts.silent) toast.error(message)
  }
  const bridge = bridgeApi()
  let api = bridge
  if (!hasBridgeApi(api)) {
    // Late injection (pywebview finish.js / slow machines): give the bridge a short grace period.
    await waitForBridge(3000)
    api = bridgeApi()
  }
  if (!api) {
    const err = new BridgeError('尚未连接到本地桌面桥接，请通过 MusicCover Studio 应用启动', 'unavailable')
    notify(err.message)
    throw err
  }
  let fn: ((...args: unknown[]) => unknown) | undefined = api[name]
  if (typeof fn !== 'function') {
    // The API object exists but methods are still being populated — wait once, then re-check.
    await waitForBridge(3000)
    api = bridgeApi()
    fn = api?.[name]
  }
  if (typeof fn !== 'function') {
    const err = new BridgeError(`当前桌面桥接缺少「${name}」接口，请确认应用版本是否匹配`, 'unsupported')
    notify(err.message)
    throw err
  }
  const ms = opts.timeoutMs ?? METHOD_TIMEOUTS[name] ?? DEFAULT_TIMEOUT
  try {
    // Never assume pywebview always returns a Promise: wrap whatever it returns.
    const raw = fn.apply(api, args)
    const result = await withTimeout(Promise.resolve(raw), ms, label)
    return result as T
  } catch (err) {
    if (err instanceof BridgeError) {
      notify(err.message)
      throw err
    }
    const message = humanizeError(err)
    notify(message)
    throw new BridgeError(message, 'failed')
  }
}

/** Unified bridge call: `call('audio', projectId, stemId)`. Toasts on failure. */
export function call<T = unknown>(name: string, ...args: unknown[]): Promise<T> {
  return callOpts<T>(name, args, {})
}

/** Like `call`, but errors are returned to the caller instead of toasted. */
export function callSilent<T = unknown>(name: string, args: unknown[] = [], opts: Omit<CallOptions, 'silent'> = {}): Promise<T> {
  return callOpts<T>(name, args, { ...opts, silent: true })
}

/**
 * `submit` returns `{"id": job_id}` per CONTRACT §5; accept a bare string too for backwards compatibility.
 */
export function jobIdFromSubmit(res: unknown): string {
  if (typeof res === 'string' && res.trim()) return res.trim()
  if (res && typeof res === 'object') {
    const anyRes = res as { id?: unknown; job_id?: unknown }
    if (typeof anyRes.id === 'string' && anyRes.id.trim()) return anyRes.id.trim()
    if (typeof anyRes.job_id === 'string' && anyRes.job_id.trim()) return anyRes.job_id.trim()
  }
  // Plain Error: the caller (`useTaskRunner`) decides how to surface this one.
  throw new Error('任务提交失败：后端没有返回任务 ID')
}
