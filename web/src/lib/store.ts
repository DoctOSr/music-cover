/** Global reactive application state, hash router and state refresh helpers. */
import { computed, reactive } from 'vue'
import { call, callSilent, isMockMode, waitForBridge } from './bridge'
import { humanizeError } from './errors'
import { toast } from './toast'
import type { AppState, PageKey, Project } from './types'

export interface PageMeta {
  key: PageKey
  label: string
  icon: string
  title: string
  subtitle: string
  step?: string
}

export const PAGES: PageMeta[] = [
  {
    key: 'library',
    label: '素材库',
    icon: 'library',
    title: '素材库',
    subtitle: '导入并管理歌曲项目，这是整条翻唱流水线的起点。',
    step: '01',
  },
  {
    key: 'separate',
    label: '分离台',
    icon: 'separate',
    title: '分离台',
    subtitle: '一键拆出伴奏与干净人声，可选去混响、降噪与多人声分轨。',
    step: '02',
  },
  {
    key: 'rvc',
    label: 'RVC 音色',
    icon: 'rvc',
    title: 'RVC 音色',
    subtitle: '挑选目标音色与保存点，把当前项目的人声批量换成目标音色。',
    step: '03',
  },
  {
    key: 'train',
    label: '人声训练',
    icon: 'train',
    title: '人声训练',
    subtitle: '用干净人声素材训练专属音色；每个保存点自动生成试听，挑一个设为当前。',
    step: '04',
  },
  {
    key: 'mixer',
    label: '混音台',
    icon: 'mixer',
    title: '混音台',
    subtitle: '多轨实时预览：音量、声像、静音、独奏；调好后导出 WAV / MP3。',
    step: '05',
  },
  {
    key: 'settings',
    label: '设置',
    icon: 'settings',
    title: '设置',
    subtitle: '查看引擎状态、一键补齐缺失依赖、查看或修改路径与工作目录。',
    step: '06',
  },
]

const PAGE_KEYS = PAGES.map((p) => p.key)

export function pageFromHash(): PageKey {
  const raw = (typeof location !== 'undefined' ? location.hash : '').replace(/^#\/?/, '').split('?')[0]
  const key = raw.toLowerCase()
  return (PAGE_KEYS as string[]).includes(key) ? (key as PageKey) : 'library'
}

export const app = reactive({
  /** connecting: waiting for pywebview; ready: shell usable; no-bridge: opened in a plain browser. */
  phase: 'connecting' as 'connecting' | 'ready' | 'no-bridge',
  booting: true,
  state: null as AppState | null,
  page: pageFromHash() as PageKey,
  refreshing: false,
  refreshError: '',
  bootError: '',
  mock: isMockMode(),
  lastRefreshAt: 0,
})

/** UI preferences shared across pages (not persisted). */
export const ui = reactive({
  preferredModelId: null as string | null,
  preferredRvcStemId: null as string | null,
  libraryHighlightProjectId: null as string | null,
})

export const pages = PAGES

export function currentPageMeta(): PageMeta {
  return PAGES.find((p) => p.key === app.page) ?? PAGES[0]
}

export function navigate(page: PageKey): void {
  if (!PAGE_KEYS.includes(page)) page = 'library'
  if (app.page !== page) app.page = page
  const target = `#/${page}`
  if (typeof location !== 'undefined' && location.hash !== target) {
    // Setting hash pushes a history entry; hashchange listener also syncs state.
    location.hash = target
  }
}

export function syncPageFromHash(): void {
  const page = pageFromHash()
  if (app.page !== page) app.page = page
}

function normalizeState(raw: AppState): AppState {
  const s: AppState = { ...raw }
  s.engines = s.engines && typeof s.engines === 'object' ? s.engines : ({} as AppState['engines'])
  if (!s.engines.uvr) s.engines.uvr = { ok: false, message: '未返回 UVR 状态' }
  if (!s.engines.rvc) s.engines.rvc = { ok: false, message: '未返回 RVC 状态' }
  if (!s.engines.diarization) s.engines.diarization = { ok: false, message: '未返回多人声状态' }
  s.deps = Array.isArray(s.deps) ? s.deps : []
  s.models = Array.isArray(s.models) ? s.models : []
  s.projects = (Array.isArray(s.projects) ? s.projects : []).map((p) => ({
    ...p,
    stems: Array.isArray(p.stems) ? p.stems : [],
  }))
  s.recent_jobs = Array.isArray(s.recent_jobs) ? s.recent_jobs : []
  s.settings = s.settings && typeof s.settings === 'object' ? s.settings : {}
  if (s.active_project_id && !s.projects.some((p) => p.id === s.active_project_id)) {
    s.active_project_id = null
  }
  return s
}

let refreshPromise: Promise<AppState | null> | null = null

export async function refreshState(
  opts: { silent?: boolean; toastOnError?: boolean; force?: boolean } = {},
): Promise<AppState | null> {
  if (refreshPromise) {
    if (!opts.force) return refreshPromise
    // A newer state is required (e.g. right after a job finished): wait for the in-flight
    // snapshot, then fetch again so we never show a pre-completion state.
    try {
      await refreshPromise
    } catch {
      /* ignore */
    }
  }
  app.refreshing = true
  refreshPromise = (async () => {
    try {
      const raw = await callSilent<AppState>('get_state', [], { timeoutMs: 90_000 })
      if (!raw || typeof raw !== 'object' || !Array.isArray(raw.projects)) {
        throw new Error('工作区状态数据格式异常')
      }
      app.state = normalizeState(raw)
      app.refreshError = ''
      app.bootError = ''
      app.lastRefreshAt = Date.now()
      return app.state
    } catch (err) {
      const msg = humanizeError(err)
      app.refreshError = msg
      if (!app.state) app.bootError = msg
      if (!opts.silent && opts.toastOnError !== false) toast.error(`读取工作区状态失败：${msg}`)
      return null
    } finally {
      app.refreshing = false
      refreshPromise = null
    }
  })()
  return refreshPromise
}

export async function bootApp(): Promise<void> {
  app.phase = 'connecting'
  app.booting = true
  app.mock = isMockMode()
  const ok = await waitForBridge(20_000)
  if (!ok) {
    app.phase = 'no-bridge'
    app.booting = false
    return
  }
  // ping() is optional (newer bridges expose it); ignore failures so older bridges still work.
  try {
    await callSilent('ping', [], { timeoutMs: 5000 })
  } catch {
    /* ignore */
  }
  app.phase = 'ready'
  await refreshState({ silent: true })
  app.booting = false
}

export async function retryBoot(): Promise<void> {
  app.bootError = ''
  await refreshState({ silent: true })
}

/* ------------------------------------------------------------------ computed getters */

export const state = computed(() => app.state)
export const projects = computed<Project[]>(() => app.state?.projects ?? [])
export const currentProject = computed<Project | null>(() => {
  const s = app.state
  if (!s || !s.active_project_id) return null
  return s.projects.find((p) => p.id === s.active_project_id) ?? null
})
export const deps = computed(() => app.state?.deps ?? [])
export const models = computed(() => app.state?.models ?? [])
export const engines = computed(() => app.state?.engines ?? null)

export function getProject(projectId: string | null | undefined): Project | null {
  if (!projectId || !app.state) return null
  return app.state.projects.find((p) => p.id === projectId) ?? null
}

/* ------------------------------------------------------------------ mutations */

export async function setActiveProject(projectId: string, opts: { silent?: boolean } = {}): Promise<boolean> {
  try {
    await call('set_active_project', projectId)
    await refreshState({ silent: true })
    if (!opts.silent) {
      const p = getProject(projectId)
      toast.success(`已切换当前项目：${p?.name || projectId}`)
    }
    return true
  } catch {
    return false
  }
}

export function setPageMeta(page: PageKey) {
  const meta = PAGES.find((p) => p.key === page)
  document.title = meta ? `${meta.label} · MusicCover Studio` : 'MusicCover Studio'
}

export function openSettings(): void {
  navigate('settings')
}
