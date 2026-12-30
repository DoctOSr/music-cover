/**
 * Tiny hash router for v0.2 information architecture.
 *
 *   #/                              home
 *   #/projects                      project list
 *   #/projects/new                  new project
 *   #/projects/:id[?stage=voice]    project detail (stage: separate|voice|mixer)
 *   #/tools/separate|voice|train|mixer
 *   #/settings
 *
 * Hash routing works with Electron file:// loads, keeps deep links refresh-safe, and never asks the
 * Python/Electron side for a sub-path.
 */

import { t } from './i18n'

export type RouteName =
  | 'home'
  | 'projects'
  | 'project-new'
  | 'project-detail'
  | 'tool-separate'
  | 'tool-voice'
  | 'tool-train'
  | 'tool-mixer'
  | 'settings'
  | 'not-found'

export type StageKey = 'separate' | 'voice' | 'mixer'

export interface RouteState {
  name: RouteName
  path: string
  projectId?: string
  stage?: StageKey
  query: Record<string, string>
}

const STAGES: StageKey[] = ['separate', 'voice', 'mixer']

export function isStageKey(v: unknown): v is StageKey {
  return typeof v === 'string' && (STAGES as string[]).includes(v)
}

export function stageLabel(stage: StageKey | undefined): string {
  switch (stage) {
    case 'voice':
      return t('音色')
    case 'mixer':
      return t('混音')
    default:
      return t('分离')
  }
}

function parseQuery(raw: string): Record<string, string> {
  const out: Record<string, string> = {}
  if (!raw) return out
  const sp = new URLSearchParams(raw)
  sp.forEach((v, k) => {
    out[k] = v
  })
  return out
}

function buildQuery(query?: Record<string, string | undefined | null>): string {
  if (!query) return ''
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) {
    if (v == null || v === '') continue
    sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

/** Parse a location.hash (e.g. `#/projects/p_x?stage=voice`) into a route. */
export function parseHash(hash: string): RouteState {
  const raw = String(hash || '').replace(/^#/, '')
  const [pathPart, queryPart] = raw.split('?')
  const path = pathPart.startsWith('/') ? pathPart : `/${pathPart}`
  const segs = path.split('/').filter(Boolean).map((s) => {
    try {
      return decodeURIComponent(s)
    } catch {
      return s
    }
  })
  const query = parseQuery(queryPart || '')
  const base = { path, query }

  if (segs.length === 0) return { ...base, name: 'home' }
  if (segs[0] === 'settings') return { ...base, name: 'settings' }
  if (segs[0] === 'projects') {
    if (segs.length === 1) return { ...base, name: 'projects' }
    if (segs[1] === 'new') return { ...base, name: 'project-new' }
    if (segs.length === 2) {
      const stage = isStageKey(query.stage) ? query.stage : 'separate'
      return { ...base, name: 'project-detail', projectId: segs[1], stage }
    }
    return { ...base, name: 'not-found' }
  }
  if (segs[0] === 'tools' && segs.length === 2) {
    const map: Record<string, RouteName> = {
      separate: 'tool-separate',
      voice: 'tool-voice',
      train: 'tool-train',
      mixer: 'tool-mixer',
    }
    const name = map[segs[1]]
    if (name) return { ...base, name }
  }
  return { ...base, name: 'not-found' }
}

export interface RouteOptions {
  id?: string
  stage?: StageKey
  query?: Record<string, string | undefined | null>
}

/** Build a hash path for a route. */
export function routePath(name: RouteName, opts: RouteOptions = {}): string {
  switch (name) {
    case 'home':
      return '/'
    case 'projects':
      return `/projects${buildQuery(opts.query)}`
    case 'project-new':
      return `/projects/new${buildQuery(opts.query)}`
    case 'project-detail': {
      const q: Record<string, string | undefined | null> = { ...(opts.query || {}) }
      if (opts.stage && opts.stage !== 'separate') q.stage = opts.stage
      return `/projects/${encodeURIComponent(opts.id || '')}${buildQuery(q)}`
    }
    case 'tool-separate':
      return `/tools/separate${buildQuery(opts.query)}`
    case 'tool-voice':
      return `/tools/voice${buildQuery(opts.query)}`
    case 'tool-train':
      return `/tools/train${buildQuery(opts.query)}`
    case 'tool-mixer':
      return `/tools/mixer${buildQuery(opts.query)}`
    case 'settings':
      return `/settings${buildQuery(opts.query)}`
    default:
      return `/${buildQuery(opts.query)}`
  }
}

export function hashOf(path: string): string {
  const p = path.startsWith('/') ? path : `/${path}`
  return `#${p}`
}
