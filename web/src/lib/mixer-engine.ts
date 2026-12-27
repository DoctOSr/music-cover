/**
 * Multi-track Web Audio preview engine (track-source agnostic).
 *
 * Used by both the embedded project mixer (stems via `audio(pid, sid)`) and the standalone mixer
 * tool (workspace audio files via `audio_file(path)`). Each track:
 *   AudioBufferSourceNode → GainNode(dB) → StereoPannerNode(pan) → master GainNode → destination.
 *
 * - Sources are scheduled at the same AudioContext timestamp for sync playback.
 * - Gain / pan / mute / solo / master changes apply live via AudioParam.setTargetAtTime.
 * - Effective audible gain = (muted || (anySolo && !solo)) ? 0 : 10^(gainDb/20).
 * - On unmount / context change: sources stop & disconnect, buffers are released.
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { decodePayload, ensureAudioContextRunning, getAudioContext } from './audio'
import { humanizeError } from './errors'
import { clamp, dbToGain } from './format'
import { toast } from './toast'
import type { AudioPayload } from './types'

export type MixerTrackKind = 'instrumental' | 'vocals' | 'speaker' | 'chorus' | 'converted' | 'file'

export interface MixerTrackInput {
  id: string
  label: string
  kind: MixerTrackKind
  /** Short relation / source line shown on the right of the track header. */
  subtitle?: string
  /** Optional extra note (e.g. "与转换版本叠加"). */
  note?: string
  duration?: number
  defaultMuted?: boolean
  hasConverted?: boolean
  /** Fetch a compressed audio payload (workspace / bridge); engine decodes it. */
  load: () => Promise<AudioPayload>
  /** Called after successful decode so callers can release compressed payload caches. */
  onLoaded?: () => void
}

export interface MixerTrack {
  id: string
  label: string
  kind: MixerTrackKind
  subtitle: string
  note: string
  loading: boolean
  error: string
  buffer: AudioBuffer | null
  peaks: number[]
  duration: number
  gainDb: number
  pan: number
  muted: boolean
  solo: boolean
  defaultMuted: boolean
  hasConverted: boolean
}

export interface MixerExportTrack {
  id: string
  gain_db: number
  pan: number
  muted: boolean
}

interface LiveNode {
  src: AudioBufferSourceNode
  gain: GainNode
  pan: StereoPannerNode
}

const SMOOTH = 0.012
const LOAD_CONCURRENCY = 3
const SLOW_LOAD_MS = 7000
const GAIN_MIN = -60
const GAIN_MAX = 6

export function useMixerEngine() {
  const tracks = ref<MixerTrack[]>([])
  const playing = ref(false)
  const position = ref(0)
  const masterGainDb = ref(0)
  const loadingSlow = ref(false)

  let ctx: AudioContext | null = null
  let masterNode: GainNode | null = null
  const liveNodes = new Map<string, LiveNode>()
  const inputsById = new Map<string, MixerTrackInput>()
  let rafId = 0
  let startedAt = 0
  let startOffset = 0
  let loadSeq = 0
  let slowTimer = 0
  let disposed = false

  const duration = computed(() => {
    let d = 0
    for (const t of tracks.value) {
      const x = t.buffer?.duration ?? t.duration ?? 0
      if (Number.isFinite(x) && x > d) d = x
    }
    return d
  })
  const loadingCount = computed(() => tracks.value.filter((t) => t.loading).length)
  const errorCount = computed(() => tracks.value.filter((t) => t.error).length)
  const playableCount = computed(() => tracks.value.filter((t) => !!t.buffer).length)
  const loadingAny = computed(() => loadingCount.value > 0)
  const soloActive = computed(() => tracks.value.some((t) => t.solo))
  const audioReady = computed(() => tracks.value.length > 0 && !loadingAny.value && playableCount.value > 0)

  function isEffectivelyMuted(t: MixerTrack): boolean {
    return t.muted || (soloActive.value && !t.solo)
  }

  function effectiveGain(t: MixerTrack): number {
    if (isEffectivelyMuted(t)) return 0
    return dbToGain(t.gainDb)
  }

  const audibleCount = computed(() => tracks.value.filter((t) => !isEffectivelyMuted(t)).length)

  function findTrack(id: string): MixerTrack | undefined {
    return tracks.value.find((t) => t.id === id)
  }

  /* ------------------------------------------------------------ graph */

  function ensureGraph(): { ctx: AudioContext; master: GainNode } {
    if (!ctx) ctx = getAudioContext()
    if (!masterNode) {
      masterNode = ctx.createGain()
      masterNode.gain.value = dbToGain(masterGainDb.value)
      masterNode.connect(ctx.destination)
    }
    return { ctx, master: masterNode }
  }

  function stopNodes(): void {
    if (rafId) {
      cancelAnimationFrame(rafId)
      rafId = 0
    }
    for (const node of liveNodes.values()) {
      try {
        node.src.onended = null
        node.src.stop()
      } catch {
        /* already stopped */
      }
      try {
        node.src.disconnect()
      } catch {
        /* ignore */
      }
      try {
        node.gain.disconnect()
      } catch {
        /* ignore */
      }
      try {
        node.pan.disconnect()
      } catch {
        /* ignore */
      }
    }
    liveNodes.clear()
  }

  function applyLive(): void {
    if (!ctx || !masterNode) return
    const now = ctx.currentTime
    for (const [id, node] of liveNodes) {
      const t = findTrack(id)
      if (!t) continue
      node.gain.gain.setTargetAtTime(effectiveGain(t), now, SMOOTH)
      node.pan.pan.setTargetAtTime(clamp(t.pan, -1, 1), now, SMOOTH)
    }
    masterNode.gain.setTargetAtTime(dbToGain(masterGainDb.value), now, SMOOTH)
  }

  function tick(): void {
    if (!playing.value || !ctx) return
    const pos = startOffset + (ctx.currentTime - startedAt)
    if (pos >= duration.value - 0.005) {
      position.value = duration.value
      stopNodes()
      playing.value = false
      return
    }
    position.value = Math.max(0, pos)
    rafId = requestAnimationFrame(tick)
  }

  async function startSources(from: number): Promise<void> {
    if (!tracks.value.some((t) => t.buffer)) {
      playing.value = false
      return
    }
    const c = await ensureAudioContextRunning()
    const { master } = ensureGraph()
    stopNodes()
    const total = duration.value
    let offset = clamp(from, 0, Math.max(0, total - 0.02))
    if (offset >= total - 0.05) offset = 0
    const startTime = c.currentTime + 0.07
    let scheduled = 0
    for (const t of tracks.value) {
      if (!t.buffer) continue
      if (offset >= t.buffer.duration - 0.02) continue
      const src = c.createBufferSource()
      src.buffer = t.buffer
      const gain = c.createGain()
      gain.gain.value = effectiveGain(t)
      const pan = c.createStereoPanner()
      pan.pan.value = clamp(t.pan, -1, 1)
      src.connect(gain)
      gain.connect(pan)
      pan.connect(master)
      try {
        src.start(startTime, offset)
      } catch {
        try {
          src.disconnect()
          gain.disconnect()
          pan.disconnect()
        } catch {
          /* ignore */
        }
        continue
      }
      liveNodes.set(t.id, { src, gain, pan })
      scheduled++
    }
    if (scheduled === 0) {
      playing.value = false
      position.value = 0
      return
    }
    startOffset = offset
    startedAt = startTime
    position.value = offset
    playing.value = true
    if (rafId) cancelAnimationFrame(rafId)
    rafId = requestAnimationFrame(tick)
  }

  async function play(): Promise<void> {
    if (playing.value || disposed) return
    if (loadingAny.value) return
    if (!tracks.value.some((t) => t.buffer)) {
      toast.warning('还没有可播放的音轨，请等待音频加载完成')
      return
    }
    let from = position.value
    if (from >= duration.value - 0.05) from = 0
    try {
      await startSources(from)
    } catch (err) {
      stopNodes()
      playing.value = false
      toast.error(`播放失败：${humanizeError(err)}`)
    }
  }

  function pause(): void {
    if (!playing.value || !ctx) return
    const pos = clamp(startOffset + (ctx.currentTime - startedAt), 0, duration.value)
    stopNodes()
    playing.value = false
    position.value = pos
  }

  function stop(): void {
    stopNodes()
    playing.value = false
    position.value = 0
  }

  async function seekTo(seconds: number): Promise<void> {
    const total = duration.value
    if (!total) return
    const target = clamp(seconds, 0, total)
    if (playing.value) {
      try {
        await startSources(target)
      } catch (err) {
        stop()
        toast.error(`跳转失败：${humanizeError(err)}`)
      }
    } else {
      position.value = target
    }
  }

  async function seekRatio(ratio: number): Promise<void> {
    await seekTo(clamp(ratio, 0, 1) * duration.value)
  }

  async function togglePlay(): Promise<void> {
    if (playing.value) pause()
    else await play()
  }

  /* ------------------------------------------------------------ loading */

  function clearSlowTimer(): void {
    if (slowTimer) {
      window.clearTimeout(slowTimer)
      slowTimer = 0
    }
    loadingSlow.value = false
  }

  watch(loadingAny, (any) => {
    clearSlowTimer()
    if (any) {
      slowTimer = window.setTimeout(() => {
        if (loadingAny.value) loadingSlow.value = true
      }, SLOW_LOAD_MS)
    }
  })

  function makeTrack(input: MixerTrackInput): MixerTrack {
    return {
      id: input.id,
      label: input.label,
      kind: input.kind,
      subtitle: input.subtitle || '',
      note: input.note || '',
      loading: true,
      error: '',
      buffer: null,
      peaks: [],
      duration: input.duration || 0,
      gainDb: 0,
      pan: 0,
      muted: !!input.defaultMuted,
      solo: false,
      defaultMuted: !!input.defaultMuted,
      hasConverted: !!input.hasConverted,
    }
  }

  async function loadTrack(id: string, seq: number): Promise<void> {
    if (seq !== loadSeq || disposed) return
    const target = findTrack(id)
    const input = inputsById.get(id)
    if (!target) return
    if (!input) {
      target.loading = false
      target.error = '音轨源已失效，请重新添加'
      return
    }
    try {
      const payload = await input.load()
      if (seq !== loadSeq || disposed) return
      const buffer = await decodePayload(payload)
      if (seq !== loadSeq || disposed) return
      target.peaks = payload.peaks || []
      target.buffer = buffer
      target.duration = buffer.duration || input.duration || target.duration || 0
      target.error = ''
      target.loading = false
      try {
        input.onLoaded?.()
      } catch {
        /* ignore release errors */
      }
    } catch (err) {
      if (seq !== loadSeq || disposed) return
      target.loading = false
      target.error = humanizeError(err)
    }
  }

  async function runLoadQueue(ids: string[], seq: number): Promise<void> {
    const queue = [...ids]
    const worker = async (): Promise<void> => {
      while (queue.length) {
        if (seq !== loadSeq || disposed) return
        const id = queue.shift()
        if (!id) return
        await loadTrack(id, seq)
      }
    }
    const n = Math.min(LOAD_CONCURRENCY, queue.length)
    if (n > 0) await Promise.all(Array.from({ length: n }, () => worker()))
  }

  /** Replace all tracks and load their audio (stops playback first). */
  async function loadInputs(inputs: MixerTrackInput[]): Promise<void> {
    const seq = ++loadSeq
    stop()
    clearSlowTimer()
    tracks.value = []
    inputsById.clear()
    if (!inputs.length) return
    for (const input of inputs) inputsById.set(input.id, input)
    tracks.value = inputs.map(makeTrack)
    await runLoadQueue(inputs.map((i) => i.id), seq)
    if (seq !== loadSeq || disposed) return
    clearSlowTimer()
    const failed = tracks.value.filter((t) => t.error)
    if (failed.length) {
      toast.warning(
        `${failed.length} 条音轨加载失败，其余音轨可正常播放与导出`,
        failed.map((t) => `「${t.label}」：${t.error}`).join('；'),
      )
    }
  }

  /** Append new tracks without touching existing ones (tool mixer: add files). */
  async function addInputs(inputs: MixerTrackInput[]): Promise<void> {
    const fresh = inputs.filter((i) => !inputsById.has(i.id))
    if (!fresh.length) return
    if (playing.value) {
      // Keep the combined timeline coherent: adding tracks resets transport to 0.
      stop()
    }
    const seq = loadSeq
    for (const input of fresh) {
      inputsById.set(input.id, input)
      tracks.value = [...tracks.value, makeTrack(input)]
    }
    await runLoadQueue(fresh.map((i) => i.id), seq)
    if (seq !== loadSeq || disposed) return
    clearSlowTimer()
    const failed = tracks.value.filter((t) => t.error && fresh.some((f) => f.id === t.id))
    if (failed.length) {
      toast.warning(
        `${failed.length} 条音轨加载失败`,
        failed.map((t) => `「${t.label}」：${t.error}`).join('；'),
      )
    }
  }

  async function retryTrack(id: string): Promise<void> {
    const t = findTrack(id)
    if (!t || t.loading) return
    t.loading = true
    t.error = ''
    await loadTrack(id, loadSeq)
    if (disposed) return
    const cur = findTrack(id)
    if (cur && !cur.error) toast.success(`已重新加载「${cur.label}」`)
    else if (cur?.error) toast.error(`「${cur.label}」加载失败：${cur.error}`)
  }

  /** Remove a track locally; keeps playing from the same position when possible. */
  async function removeTrack(id: string): Promise<void> {
    const idx = tracks.value.findIndex((t) => t.id === id)
    if (idx < 0) return
    let resumeAt = position.value
    const wasPlaying = playing.value
    if (wasPlaying && ctx) {
      resumeAt = clamp(startOffset + (ctx.currentTime - startedAt), 0, duration.value)
      stopNodes()
      playing.value = false
    }
    inputsById.delete(id)
    tracks.value = tracks.value.filter((t) => t.id !== id)
    const total = duration.value
    if (wasPlaying && playableCount.value > 0 && resumeAt < total - 0.05) {
      try {
        await startSources(resumeAt)
      } catch {
        stop()
      }
    } else if (wasPlaying) {
      playing.value = false
      position.value = Math.min(resumeAt, total)
    } else {
      position.value = Math.min(position.value, total)
    }
  }

  /* ------------------------------------------------------------ controls */

  function setGainDb(id: string, db: number): void {
    const t = findTrack(id)
    if (!t) return
    t.gainDb = clamp(Number(db) || 0, GAIN_MIN, GAIN_MAX)
  }

  function setPan(id: string, pan: number): void {
    const t = findTrack(id)
    if (!t) return
    t.pan = clamp(Number(pan) || 0, -1, 1)
  }

  function toggleMute(id: string): void {
    const t = findTrack(id)
    if (!t) return
    t.muted = !t.muted
  }

  function toggleSolo(id: string): void {
    const t = findTrack(id)
    if (!t) return
    t.solo = !t.solo
  }

  /** Per-track play button: solo just this track and start/resume playback. */
  async function toggleTrackPlay(id: string): Promise<void> {
    const t = findTrack(id)
    if (!t || t.loading || t.error) return
    if (playing.value && t.solo && tracks.value.filter((x) => x.solo).length === 1) {
      pause()
      return
    }
    for (const x of tracks.value) x.solo = x.id === id
    if (playing.value) {
      applyLive()
      // If this track is shorter than the current position, restart from 0.
      const total = duration.value
      const trackDur = t.buffer?.duration || t.duration || total
      if (position.value >= trackDur - 0.05) await seekTo(0)
    } else {
      await play()
    }
  }

  function resetTrack(id: string): void {
    const t = findTrack(id)
    if (!t) return
    t.gainDb = 0
    t.pan = 0
  }

  function setMasterGainDb(db: number): void {
    masterGainDb.value = clamp(Number(db) || 0, GAIN_MIN, GAIN_MAX)
  }

  function exportTracks(): MixerExportTrack[] {
    return tracks.value.map((t) => ({
      id: t.id,
      gain_db: Math.round(t.gainDb * 10) / 10,
      pan: Math.round(t.pan * 100) / 100,
      // Solo is honoured on export: non-solo tracks are exported muted (what you hear is what you get).
      muted: t.muted || (soloActive.value && !t.solo),
    }))
  }

  function release(): void {
    loadSeq++
    stop()
    clearSlowTimer()
    tracks.value = []
    inputsById.clear()
    if (masterNode) {
      try {
        masterNode.disconnect()
      } catch {
        /* ignore */
      }
      masterNode = null
    }
    ctx = null
  }

  /* ------------------------------------------------------------ watchers & lifecycle */

  watch(
    () => tracks.value.map((t) => [t.id, t.gainDb, t.pan, t.muted, t.solo] as const),
    () => {
      if (playing.value) applyLive()
    },
    { deep: true },
  )

  watch(masterGainDb, () => {
    if (!ctx || !masterNode) return
    if (playing.value) {
      masterNode.gain.setTargetAtTime(dbToGain(masterGainDb.value), ctx.currentTime, SMOOTH)
    } else {
      masterNode.gain.value = dbToGain(masterGainDb.value)
    }
  })

  function handleBeforeUnload(): void {
    stop()
  }
  window.addEventListener('beforeunload', handleBeforeUnload)

  onBeforeUnmount(() => {
    disposed = true
    window.removeEventListener('beforeunload', handleBeforeUnload)
    release()
  })

  return {
    tracks,
    playing,
    position,
    duration,
    masterGainDb,
    loadingSlow,
    loadingAny,
    loadingCount,
    errorCount,
    playableCount,
    audibleCount,
    soloActive,
    audioReady,
    isEffectivelyMuted,
    effectiveGain,
    loadInputs,
    addInputs,
    play,
    pause,
    stop,
    togglePlay,
    seekTo,
    seekRatio,
    setGainDb,
    setPan,
    toggleMute,
    toggleSolo,
    toggleTrackPlay,
    resetTrack,
    setMasterGainDb,
    retryTrack,
    removeTrack,
    exportTracks,
    release,
    GAIN_MIN,
    GAIN_MAX,
  }
}
