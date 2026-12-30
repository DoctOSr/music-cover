/**
 * localStorage-backed session state for standalone tool pages, so switching pages / reloading keeps
 * the current ephemeral project, uploaded files and results. All access is defensive: a broken or
 * stale storage entry must never break the UI (ephemeral ids are validated against live state).
 */
import { t } from './i18n'
import type { ConvertFileResult, SeparationOptions, ToolMixerFile } from './types'

const PREFIX = 'mc.v02.'

export function loadJSON<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(PREFIX + key)
    if (!raw) return fallback
    const parsed = JSON.parse(raw)
    return (parsed ?? fallback) as T
  } catch {
    return fallback
  }
}

export function saveJSON(key: string, value: unknown): void {
  try {
    window.localStorage.setItem(PREFIX + key, JSON.stringify(value))
  } catch {
    /* storage disabled / quota: session memory only */
  }
}

export function removeKey(key: string): void {
  try {
    window.localStorage.removeItem(PREFIX + key)
  } catch {
    /* ignore */
  }
}

/* ------------------------------------------------------------ exported project badges */

export function loadExportedIds(): string[] {
  const v = loadJSON<unknown>('exported', [])
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []
}

export function saveExportedIds(ids: string[]): void {
  saveJSON('exported', Array.from(new Set(ids)).slice(-80))
}

/* ------------------------------------------------------------ tool: separate */

export interface ToolSeparateSession {
  projectId: string | null
  pendingImportJobId: string | null
  sourcePath: string | null
  sourceName: string | null
  options: SeparationOptions
  autoSeparate?: boolean
}

export const DEFAULT_SEPARATE_OPTIONS: SeparationOptions = {
  vocal_model: 'hq3',
  dereverb: true,
  denoise: true,
  multi_singer: false,
}

export function loadSeparateSession(): ToolSeparateSession {
  const raw = loadJSON<Partial<ToolSeparateSession>>('toolSeparate', {})
  const o: Partial<SeparationOptions> = raw.options || {}
  const model = o.vocal_model
  return {
    projectId: typeof raw.projectId === 'string' ? raw.projectId : null,
    pendingImportJobId: typeof raw.pendingImportJobId === 'string' ? raw.pendingImportJobId : null,
    sourcePath: typeof raw.sourcePath === 'string' ? raw.sourcePath : null,
    sourceName: typeof raw.sourceName === 'string' ? raw.sourceName : null,
    options: {
      vocal_model: model === 'kim' || model === 'karaoke' || model === 'hq3' ? model : 'hq3',
      dereverb: o.dereverb !== false,
      denoise: o.denoise !== false,
      multi_singer: !!o.multi_singer,
    },
  }
}

export function saveSeparateSession(patch: Partial<ToolSeparateSession>): void {
  const cur = loadSeparateSession()
  saveJSON('toolSeparate', { ...cur, ...patch })
}

/* ------------------------------------------------------------ tool: voice */

export function loadVoiceResults(): ConvertFileResult[] {
  const raw = loadJSON<unknown>('toolVoice.results', [])
  if (!Array.isArray(raw)) return []
  return raw
    .filter((r): r is Record<string, unknown> => !!r && typeof r === 'object' && typeof (r as Record<string, unknown>).path === 'string')
    .map((r) => ({
      path: String(r.path),
      rel: typeof r.rel === 'string' ? r.rel : undefined,
      duration: typeof r.duration === 'number' ? r.duration : undefined,
      label: typeof r.label === 'string' ? r.label : undefined,
      source_name: typeof r.source_name === 'string' ? r.source_name : undefined,
      model_label: typeof r.model_label === 'string' ? r.model_label : undefined,
      checkpoint_label: typeof r.checkpoint_label === 'string' ? r.checkpoint_label : undefined,
      de_electric: typeof r.de_electric === 'boolean' ? r.de_electric : undefined,
      de_electric_segments: typeof r.de_electric_segments === 'number' ? r.de_electric_segments : undefined,
      de_electric_error: typeof r.de_electric_error === 'string' ? r.de_electric_error : undefined,
    }))
    .slice(0, 10)
}

export function saveVoiceResults(results: ConvertFileResult[]): void {
  saveJSON('toolVoice.results', results.slice(0, 10))
}

/* ------------------------------------------------------------ tool: mixer */

export function loadMixerFiles(): ToolMixerFile[] {
  const raw = loadJSON<unknown>('toolMixer.files', [])
  if (!Array.isArray(raw)) return []
  return raw
    .filter((f): f is Record<string, unknown> => !!f && typeof f === 'object' && typeof (f as Record<string, unknown>).path === 'string' && typeof (f as Record<string, unknown>).id === 'string')
    .map((f) => ({
      id: String(f.id),
      path: String(f.path),
      name: typeof f.name === 'string' && f.name ? f.name : String(f.path).split(/[\\/]/).pop() || t('音频'),
      size: typeof f.size === 'number' ? f.size : undefined,
      addedAt: typeof f.addedAt === 'string' ? f.addedAt : undefined,
    }))
}

export function saveMixerFiles(files: ToolMixerFile[]): void {
  saveJSON('toolMixer.files', files.slice(0, 16))
}
