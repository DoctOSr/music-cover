/**
 * Multi-track Web Audio preview engine for 混音台.
 *
 * - Each track: AudioBufferSourceNode → GainNode (dB) → StereoPannerNode (pan) → master GainNode → destination.
 * - All sources are scheduled to start at the same AudioContext timestamp for sync playback.
 * - Gain / pan / mute / solo / master changes apply live via AudioParam.setTargetAtTime.
 * - Effective audible gain = (muted || (anySolo && !solo)) ? 0 : 10^(gainDb/20).
 * - On unmount / project switch: sources stop & disconnect, buffers and cached payloads are released.
 */
import { computed, onBeforeUnmount, ref, watch, type ComputedRef } from 'vue'
import {
  clearProjectAudio,
  decodePayload,
  dropStemPayload,
  ensureAudioContextRunning,
  getAudioContext,
  loadStemPayload,
} from './audio'
import { convertedSourceIds, mixableStems } from './derived'
import { humanizeError } from './errors'
import { clamp, dbToGain, sortStems } from './format'
import { toast } from './toast'
import type { Project, Stem } from './types'

export interface MixerTrack {
  id: string
  stem: Stem
  loading: boolean
  error: string
  buffer: AudioBuffer | null
  peaks: number[]
  duration: number
  gainDb: number
  pan: number
  muted: boolean
  solo: boolean
  /** True when the track was muted by default because a converted version of it exists. */
  defaultMuted: boolean
  /** True when a source stem has converted versions in this project. */
  hasConverted: boolean
}

export interface MixerExportTrack {
  stem_id: string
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
const TRACK_LOAD_CONCURRENCY = 3
const SLOW_LOAD_MS = 7000
const GAIN_MIN = -60
const GAIN_MAX = 6

export function useMixerEngine(projectRef: ComputedRef<Project | null>) {
  const tracks = ref<MixerTrack[]>([])
  const playing = ref(false)
  const position = ref(0)
  const masterGainDb = ref(0)
  const loadingSlow = ref(false)

  let ctx: AudioContext | null = null
  let masterNode: GainNode | null = null
  const liveNodes = new Map<string, LiveNode>()
  let rafId = 0
  let startedAt = 0
  let startOffset = 0
  let loadSeq = 0
  let slowTimer = 0
  let loadedProjectId: string | null = null
  let disposed = false

  const duration = computed(() => {
    let d = 0
    for (const t of tracks.value) {
      const x = t.buffer?.duration ?? t.stem.duration ?? 0
      if (Number.isFinite(x) && x > d) d = x
    }
    return d
  })
  const loadingCount = computed(() => tracks.value.filter((t) => t.loading).length)
  const errorCount = computed(() => tracks.value.filter((t) => t.error).length)
  const playableCount = computed(() => tracks.value.filter((t) => !!t.buffer).length)
  const loadingAny = computed(() => loadingCount.value > 0)
  const soloActive = computed(() => tracks.value.some((t) => t.solo))
  const hasConverted = computed(() => tracks.value.some((t) => t.stem.kind === 'converted'))
  const defaultMutedNames = computed(() =>
    tracks.value.filter((t) => t.defaultMuted).map((t) => t.stem.label),
  )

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
        // A track that fails to schedule should never break the others.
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

  /* ------------------------------------------------------------ track loading */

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

  async function loadProject(project: Project | null): Promise<void> {
    const seq = ++loadSeq
    stop()
    tracks.value = []
    clearSlowTimer()
    if (!project) return
    const stems = sortStems(mixableStems(project))
    if (!stems.length) return
    const sources = convertedSourceIds(project)
    // Only the newest converted version per source is enabled by default; older conversions are muted.
    const newestBySource = new Map<string, string>()
    const convertedStems = stems
      .filter((s) => s.kind === 'converted' && s.source_stem_id)
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
    for (const c of convertedStems) {
      const srcId = c.source_stem_id as string
      if (!newestBySource.has(srcId)) newestBySource.set(srcId, c.id)
    }
    const initial: MixerTrack[] = stems.map((s) => {
      const hasConv = sources.has(s.id)
      const olderConverted = s.kind === 'converted' && !!s.source_stem_id && newestBySource.get(s.source_stem_id) !== s.id
      const mutedByDefault = hasConv || olderConverted
      return {
        id: s.id,
        stem: s,
        loading: true,
        error: '',
        buffer: null,
        peaks: [],
        duration: s.duration || 0,
        gainDb: 0,
        pan: 0,
        muted: mutedByDefault,
        solo: false,
        defaultMuted: mutedByDefault,
        hasConverted: hasConv,
      }
    })
    tracks.value = initial
    const queue = [...initial]
    const worker = async (): Promise<void> => {
      while (queue.length) {
        if (seq !== loadSeq || disposed) return
        const item = queue.shift()
        if (!item) return
        const target = findTrack(item.id)
        if (!target || !target.loading) continue
        try {
          const payload = await loadStemPayload(project.id, item.stem.id)
          const buffer = await decodePayload(payload)
          if (seq !== loadSeq || disposed) return
          target.peaks = payload.peaks || []
          target.buffer = buffer
          target.duration = buffer.duration || item.stem.duration || 0
          target.error = ''
          target.loading = false
          // Compressed payload is no longer needed once decoded; release it early.
          dropStemPayload(project.id, item.stem.id)
        } catch (err) {
          if (seq !== loadSeq || disposed) return
          target.loading = false
          target.error = humanizeError(err)
        }
      }
    }
    await Promise.all(Array.from({ length: Math.min(TRACK_LOAD_CONCURRENCY, queue.length) }, () => worker()))
    if (seq !== loadSeq || disposed) return
    clearSlowTimer()
    const failed = tracks.value.filter((t) => t.error)
    if (failed.length) {
      toast.warning(
        `${failed.length} 条音轨加载失败，其余音轨可正常播放与导出`,
        failed.map((t) => `「${t.stem.label}」：${t.error}`).join('；'),
      )
    }
  }

  async function retryTrack(id: string): Promise<void> {
    const t = findTrack(id)
    const project = projectRef.value
    if (!t || !project || t.loading) return
    t.loading = true
    t.error = ''
    try {
      const payload = await loadStemPayload(project.id, t.stem.id, { force: true })
      const buffer = await decodePayload(payload)
      if (disposed || !findTrack(id)) return
      t.peaks = payload.peaks || []
      t.buffer = buffer
      t.duration = buffer.duration || t.stem.duration || 0
      t.loading = false
      t.error = ''
      dropStemPayload(project.id, t.stem.id)
      toast.success(`已重新加载「${t.stem.label}」`)
    } catch (err) {
      t.loading = false
      t.error = humanizeError(err)
      toast.error(`「${t.stem.label}」加载失败：${t.error}`)
    }
  }

  /** Remove a track locally after the backend stem was deleted; keeps playing if possible. */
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
    if (!t) return
    if (playing.value && t.solo && tracks.value.filter((x) => x.solo).length === 1) {
      pause()
      return
    }
    for (const x of tracks.value) x.solo = x.id === id
    if (playing.value) {
      applyLive()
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
      stem_id: t.stem.id,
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

  watch(
    () => projectRef.value?.id ?? null,
    async (id) => {
      if (loadedProjectId && loadedProjectId !== id) {
        clearProjectAudio(loadedProjectId)
      }
      loadedProjectId = id
      await loadProject(projectRef.value)
    },
    { immediate: true },
  )

  function handleBeforeUnload(): void {
    stop()
  }
  window.addEventListener('beforeunload', handleBeforeUnload)

  onBeforeUnmount(() => {
    disposed = true
    window.removeEventListener('beforeunload', handleBeforeUnload)
    clearProjectAudio(loadedProjectId)
    release()
  })

  return {
    // state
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
    hasConverted,
    defaultMutedNames,
    // helpers
    isEffectivelyMuted,
    effectiveGain,
    // actions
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
    // constants
    GAIN_MIN,
    GAIN_MAX,
  }
}
