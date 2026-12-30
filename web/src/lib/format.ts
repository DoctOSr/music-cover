import { t } from './i18n'
import type { Project, Stem, StemKind } from './types'

export const KIND_META: Record<
  StemKind,
  { label: string; short: string; color: string; color2: string; desc: string }
> = {
  instrumental: {
    label: t('伴奏'),
    short: t('伴奏'),
    color: '#98989d',
    color2: '#98989d',
    desc: t('UVR 分离出的纯伴奏'),
  },
  vocals: {
    label: t('人声'),
    short: t('人声'),
    color: '#4da3ff',
    color2: '#4da3ff',
    desc: t('干净人声（可按选项去混响/降噪）'),
  },
  speaker: {
    label: t('说话人'),
    short: t('说话人'),
    color: '#ffb300',
    color2: '#ffb300',
    desc: t('多人声拆分后的单个歌手音轨（非本人片段静音）'),
  },
  chorus: {
    label: t('合唱/重叠'),
    short: t('合唱'),
    color: '#6ab4ff',
    color2: '#6ab4ff',
    desc: t('多人同时发声的重叠片段'),
  },
  converted: {
    label: t('转换轨'),
    short: t('转换'),
    color: '#4cd964',
    color2: '#4cd964',
    desc: t('RVC 音色转换后的人声'),
  },
}

export const FILE_KIND_META = {
  label: t('音频文件'),
  short: t('音频'),
  color: '#98989d',
  color2: '#98989d',
  desc: t('上传的音频文件'),
}

export function kindMeta(kind: string) {
  if (kind === 'file') return FILE_KIND_META
  return (KIND_META as Record<string, (typeof KIND_META)[StemKind]>)[kind] ?? KIND_META.vocals
}

export function clamp(v: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, v))
}

/** `m:ss` or `h:mm:ss`; `--:--` when missing. */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return '--:--'
  const total = Math.round(seconds)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

/** `m:ss.d` (tenths) for the mixer transport; `--:--` when missing. */
export function formatTime(seconds: number | null | undefined, tenths = false): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return '--:--'
  const total = tenths ? Math.floor(seconds * 10) / 10 : Math.floor(seconds)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const secStr = tenths ? s.toFixed(1).padStart(4, '0') : String(Math.floor(s)).padStart(2, '0')
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${secStr}`
  return `${m}:${secStr}`
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  const kb = bytes / 1024
  if (kb < 1024) return `${kb.toFixed(0)} KB`
  const mb = kb / 1024
  if (mb < 1024) return `${mb.toFixed(1)} MB`
  return `${(mb / 1024).toFixed(2)} GB`
}

export function formatMB(mb: number | null | undefined): string {
  if (mb == null || !Number.isFinite(mb) || mb <= 0) return '—'
  if (mb < 1) return '<1 MB'
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`
  return `${Math.round(mb)} MB`
}

export function formatDb(db: number): string {
  if (!Number.isFinite(db)) return '0.0 dB'
  if (db <= -59.9) return '-∞ dB'
  return `${db > 0 ? '+' : ''}${db.toFixed(1)} dB`
}

export function formatPan(pan: number): string {
  if (!Number.isFinite(pan) || Math.abs(pan) < 0.02) return t('居中')
  const pct = Math.round(Math.abs(pan) * 100)
  return pan < 0 ? t('左 {pct}%', { pct }) : t('右 {pct}%', { pct })
}

export function dbToGain(db: number): number {
  if (!Number.isFinite(db)) return 1
  if (db <= -60) return 0
  return Math.pow(10, db / 20)
}

export function formatPercent(p: number | null | undefined): string {
  if (p == null || !Number.isFinite(p)) return '0%'
  return `${Math.round(clamp(p, 0, 100))}%`
}

export function formatTimeAgo(iso: string | null | undefined): string {
  if (!iso) return '—'
  const ts = Date.parse(iso)
  if (!Number.isFinite(ts)) return '—'
  const diff = Date.now() - ts
  if (diff < 0) return t('刚刚')
  const sec = Math.floor(diff / 1000)
  if (sec < 60) return t('刚刚')
  const min = Math.floor(sec / 60)
  if (min < 60) return t('{n} 分钟前', { n: min })
  const hour = Math.floor(min / 60)
  if (hour < 24) return t('{n} 小时前', { n: hour })
  const day = Math.floor(hour / 24)
  if (day < 30) return t('{n} 天前', { n: day })
  const d = new Date(ts)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const ts = Date.parse(iso)
  if (!Number.isFinite(ts)) return '—'
  const d = new Date(ts)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function extensionOf(name: string): string {
  const m = /\.([A-Za-z0-9]+)$/.exec(name || '')
  return m ? m[1].toLowerCase() : ''
}

export const IMPORT_EXTENSIONS = [
  'ncm',
  'mp3',
  'wav',
  'flac',
  'm4a',
  'aac',
  'ogg',
  'opus',
  'wma',
  'aiff',
  'aif',
  'ape',
  'mp4',
  'mkv',
  'mov',
  'webm',
]

export function isSupportedAudioFile(name: string): boolean {
  return IMPORT_EXTENSIONS.includes(extensionOf(name))
}

/** Native file-picker accept string (audio + ncm + common video containers). */
export const PICK_ACCEPT = IMPORT_EXTENSIONS.map((e) => `.${e}`).join(',')

export function fileNameOf(path: string | null | undefined): string {
  if (!path) return ''
  return String(path).split(/[\\/]/).pop() || String(path)
}

export function baseNameOf(path: string | null | undefined): string {
  const name = fileNameOf(path)
  const m = /\.([A-Za-z0-9]+)$/.exec(name)
  return m ? name.slice(0, -m[0].length) : name
}

/** Clean a display name derived from a path/filename: strip save_upload timestamp prefix. */
export function cleanDisplayName(raw: string | null | undefined): string {
  const name = fileNameOf(raw || '')
  return name.replace(/^\d{10,}_/, '') || t('未命名音频')
}

/** Absolute path of a project stem inside the workspace (for reveal / construction). */
export function stemAbsPath(workspace: string | null | undefined, projectId: string, stem: { rel?: string | null }): string {
  const base = String(workspace || '').replace(/[\\/]+$/, '')
  return `${base}/projects/${projectId}/${stem.rel || ''}`
}

/** Human summary of a project's stems, e.g. 「伴奏 + 人声 + 2 条转换轨」. */
export function projectSummary(project: Project): string {
  const stems = project.stems || []
  if (!stems.length) return project.state === 'separated' ? t('暂无音频片段') : t('尚未分离')
  const inst = stems.filter((s) => s.kind === 'instrumental').length
  const vocals = stems.filter((s) => s.kind === 'vocals').length
  const speakers = stems.filter((s) => s.kind === 'speaker').length
  const chorus = stems.filter((s) => s.kind === 'chorus').length
  const converted = stems.filter((s) => s.kind === 'converted').length
  const parts: string[] = []
  if (inst) parts.push(t('伴奏'))
  if (vocals) parts.push(t('人声'))
  if (speakers) parts.push(t('{n} 条说话人轨', { n: speakers }))
  if (chorus) parts.push(t('合唱/重叠'))
  if (converted) parts.push(t('{n} 条转换轨', { n: converted }))
  return parts.join(' + ') || t('{n} 条音轨', { n: stems.length })
}

export function sourceFormatLabel(project: Project): string {
  const fmt = project.source?.format || extensionOf(project.source?.filename || '')
  return fmt ? fmt.toUpperCase() : 'AUDIO'
}

export function stemCountByKind(stems: Stem[], kind: StemKind): number {
  return stems.filter((s) => s.kind === kind).length
}

export function sortStems(stems: Stem[]): Stem[] {
  const order: Record<string, number> = {
    instrumental: 0,
    vocals: 1,
    speaker: 2,
    chorus: 3,
    converted: 4,
  }
  return [...stems].sort((a, b) => {
    const d = (order[a.kind] ?? 9) - (order[b.kind] ?? 9)
    if (d !== 0) return d
    return (a.created_at || '').localeCompare(b.created_at || '')
  })
}

export function isMacPlatform(platform?: string): boolean {
  return (platform || '').toLowerCase().startsWith('darwin') || (platform || '').toLowerCase().includes('mac')
}

export function platformLabel(platform?: string): string {
  const p = (platform || '').toLowerCase()
  if (p.startsWith('darwin')) return 'macOS'
  if (p.startsWith('win')) return 'Windows'
  if (p.startsWith('linux')) return 'Linux'
  return platform || t('未知平台')
}

/** Pick a stable gradient for a project card based on name hash. */
/** Flat muted cover color for a project (Logic-style neutral tiles; no gradients). */
export function projectGradient(name: string): string {
  const palette = ['#3a3d42', '#363b43', '#3d3a40', '#343a3f', '#3c3c3f', '#383b40']
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0
  return palette[h % palette.length]
}
