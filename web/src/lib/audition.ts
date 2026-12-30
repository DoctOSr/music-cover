/**
 * Single-track audition player shared by 分离台 / RVC 音色 / 人声训练.
 * Only one preview can play at a time; switching tabs or starting another preview stops the previous one.
 * The decoded buffer is released when playback stops or finishes.
 */
import { reactive } from 'vue'
import {
  decodePayload,
  ensureAudioContextRunning,
  getAudioContext,
  loadCheckpointPayload,
  loadFilePayload,
  loadStemPayload,
} from './audio'
import { humanizeError } from './errors'
import { t } from './i18n'
import { clamp } from './format'
import { toast } from './toast'

export type AuditionPhase = 'idle' | 'loading' | 'playing' | 'paused'

export interface AuditionState {
  key: string | null
  state: AuditionPhase
  position: number
  duration: number
  label: string
}

export const audition = reactive<AuditionState>({
  key: null,
  state: 'idle',
  position: 0,
  duration: 0,
  label: '',
})

let source: AudioBufferSourceNode | null = null
let gainNode: GainNode | null = null
let currentBuffer: AudioBuffer | null = null
let startedAt = 0
let startOffset = 0
let raf = 0
let token = 0

function clearRaf(): void {
  if (raf) {
    cancelAnimationFrame(raf)
    raf = 0
  }
}

function clearSource(): void {
  if (source) {
    try {
      source.onended = null
      source.stop()
    } catch {
      /* already stopped */
    }
    try {
      source.disconnect()
    } catch {
      /* ignore */
    }
    source = null
  }
  if (gainNode) {
    try {
      gainNode.disconnect()
    } catch {
      /* ignore */
    }
    gainNode = null
  }
}

function resetState(): void {
  clearSource()
  clearRaf()
  currentBuffer = null
  audition.key = null
  audition.state = 'idle'
  audition.position = 0
  audition.duration = 0
  audition.label = ''
}

function tick(): void {
  if (audition.state !== 'playing') return
  try {
    const ctx = getAudioContext()
    const pos = startOffset + (ctx.currentTime - startedAt)
    audition.position = clamp(pos, 0, audition.duration)
    raf = requestAnimationFrame(tick)
  } catch {
    resetState()
  }
}

async function startPlayback(offset: number): Promise<void> {
  if (!currentBuffer) throw new Error(t('没有可播放的音频'))
  const ctx = await ensureAudioContextRunning()
  clearSource()
  clearRaf()
  const src = ctx.createBufferSource()
  src.buffer = currentBuffer
  const gain = ctx.createGain()
  gain.gain.value = 0.9
  src.connect(gain)
  gain.connect(ctx.destination)
  const safe = clamp(offset, 0, Math.max(0, currentBuffer.duration - 0.02))
  src.onended = () => {
    // Only natural completion reaches here; pause()/stop() clear onended before stopping.
    if (source !== src) return
    resetState()
  }
  source = src
  gainNode = gain
  startedAt = ctx.currentTime + 0.01
  startOffset = safe
  audition.position = safe
  audition.duration = currentBuffer.duration
  audition.state = 'playing'
  src.start(startedAt, safe)
  raf = requestAnimationFrame(tick)
}

export function pauseAudition(): void {
  if (audition.state !== 'playing') return
  try {
    const ctx = getAudioContext()
    const pos = clamp(startOffset + (ctx.currentTime - startedAt), 0, audition.duration)
    clearSource()
    clearRaf()
    audition.state = 'paused'
    audition.position = pos
  } catch {
    resetState()
  }
}

export function stopAudition(): void {
  token++
  resetState()
}

/** Toggle preview for `key`: play → pause → resume; switching key stops the previous preview. */
export async function toggleAudition(
  key: string,
  loader: () => Promise<AudioBuffer>,
  opts: { label?: string } = {},
): Promise<void> {
  if (audition.key === key) {
    if (audition.state === 'loading') return
    if (audition.state === 'playing') {
      pauseAudition()
      return
    }
    if (audition.state === 'paused') {
      try {
        await startPlayback(audition.position)
      } catch (err) {
        resetState()
        toast.error(t('播放失败：{err}', { err: humanizeError(err) }))
      }
      return
    }
  }
  const myToken = ++token
  clearSource()
  clearRaf()
  currentBuffer = null
  audition.key = key
  audition.label = opts.label || ''
  audition.state = 'loading'
  audition.position = 0
  audition.duration = 0
  let buf: AudioBuffer
  try {
    buf = await loader()
  } catch (err) {
    if (myToken !== token) return
    resetState()
    toast.error(t('试听失败：{err}', { err: humanizeError(err) }))
    return
  }
  if (myToken !== token) return
  currentBuffer = buf
  audition.duration = buf.duration
  try {
    await startPlayback(0)
  } catch (err) {
    if (myToken !== token) return
    resetState()
    toast.error(t('播放失败：{err}', { err: humanizeError(err) }))
  }
}

/**
 * Start (or restart) a preview at `ratio` (0..1) of the audio, loading it first when needed.
 * Used by waveform scrubbing / keyboard seeking (v0.2.2): preview cards pause on press, move the
 * pointer while dragging, then play from the drop position on release.
 */
export async function startAuditionAt(
  key: string,
  loader: () => Promise<AudioBuffer>,
  ratio: number,
  opts: { label?: string } = {},
): Promise<void> {
  const myToken = ++token
  clearSource()
  clearRaf()
  currentBuffer = null
  audition.key = key
  audition.label = opts.label || ''
  audition.state = 'loading'
  audition.position = 0
  audition.duration = 0
  let buf: AudioBuffer
  try {
    buf = await loader()
  } catch (err) {
    if (myToken !== token) return
    resetState()
    toast.error(t('试听失败：{err}', { err: humanizeError(err) }))
    return
  }
  if (myToken !== token) return
  currentBuffer = buf
  audition.duration = buf.duration
  const safe = clamp(ratio, 0, 1) * Math.max(0, buf.duration - 0.02)
  audition.position = safe
  try {
    await startPlayback(safe)
  } catch (err) {
    if (myToken !== token) return
    resetState()
    toast.error(t('播放失败：{err}', { err: humanizeError(err) }))
  }
}

export function stemAuditionKey(pid: string, sid: string): string {
  return `stem:${pid}:${sid}`
}

export function checkpointAuditionKey(mid: string, cid: string): string {
  return `ck:${mid}:${cid}`
}

export function fileAuditionKey(path: string): string {
  return `file:${path}`
}

export function toggleStemAudition(pid: string, sid: string, label?: string): Promise<void> {
  const key = stemAuditionKey(pid, sid)
  return toggleAudition(
    key,
    async () => {
      const payload = await loadStemPayload(pid, sid)
      return decodePayload(payload)
    },
    { label },
  )
}

/** Play a stem preview starting at `ratio` (0..1); used by waveform drag-release / keyboard seek. */
export function playStemFrom(pid: string, sid: string, ratio: number, label?: string): Promise<void> {
  return startAuditionAt(
    stemAuditionKey(pid, sid),
    async () => {
      const payload = await loadStemPayload(pid, sid)
      return decodePayload(payload)
    },
    ratio,
    { label },
  )
}

/** Play a workspace audio file starting at `ratio` (0..1). */
export function playFileFrom(path: string, ratio: number, label?: string): Promise<void> {
  return startAuditionAt(
    fileAuditionKey(path),
    async () => {
      const payload = await loadFilePayload(path)
      return decodePayload(payload)
    },
    ratio,
    { label },
  )
}

export function toggleCheckpointAudition(mid: string, cid: string, label?: string): Promise<void> {
  const key = checkpointAuditionKey(mid, cid)
  return toggleAudition(
    key,
    async () => {
      const payload = await loadCheckpointPayload(mid, cid)
      if (!payload) throw new Error(t('该保存点还没有试听音频，请先点击「生成试听」'))
      return decodePayload(payload)
    },
    { label },
  )
}

/** Audition a workspace audio file (tool pages: uploaded/picked/convert/export results). */
export function toggleFileAudition(path: string, label?: string): Promise<void> {
  const key = fileAuditionKey(path)
  return toggleAudition(
    key,
    async () => {
      const payload = await loadFilePayload(path)
      return decodePayload(payload)
    },
    { label },
  )
}

export function isAuditionPlaying(key: string): boolean {
  return audition.key === key && audition.state === 'playing'
}

export function isAuditionLoading(key: string): boolean {
  return audition.key === key && audition.state === 'loading'
}

export function isAuditionPaused(key: string): boolean {
  return audition.key === key && audition.state === 'paused'
}

export function auditionProgress(key: string): number {
  if (audition.key !== key || audition.duration <= 0) return 0
  return clamp(audition.position / audition.duration, 0, 1)
}

export function disposeAudition(): void {
  stopAudition()
}
