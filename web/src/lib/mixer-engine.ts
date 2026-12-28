/**
 * Multi-track Web Audio preview engine (track-source agnostic).
 *
 * Used by both the embedded project mixer (stems via `audio(pid, sid)`) and the standalone mixer
 * tool (workspace audio files via `audio_file(path)`). Each track (v0.2.2, CONTRACT_V2 §8.2):
 *   BufferSource → EQ low(lowshelf 120 Hz) → EQ mid(peaking 1000 Hz, Q 1.0) → EQ high(highshelf 8000 Hz)
 *     → BiquadFilter(highshelf 3200 Hz, Q 0.7071, gain=brightness_db)
 *     → GainNode(fader dB) → upmix GainNode (mono: ×0.7071, explicit 2ch speakers; stereo: ×1)
 *     → ChannelSplitter(2) → GainL(gl) / GainR(gr) → ChannelMerger(2)
 *     → split: dry Gain(1-wet) → master; wet → Convolver(deterministic IR, normalize=false) → wet Gain(wet) → master
 *   master GainNode(master_gain_db) → destination.
 * Pan follows the backend `_pan_gains` law exactly (equal-power, unity at centre, capped at 1):
 *   gl = min(1, √2·cos((pan+1)·π/4)), gr = min(1, √2·sin((pan+1)·π/4))  → pan=0 → (1,1), pan=-1 → (1,0), pan=+1 → (0,1).
 * This replaces StereoPannerNode (whose stereo centre is −3.01 dB and whose law differs) so the live
 * preview matches the exported mix for mono/stereo tracks at any pan value.
 * The reverb IR is generated deterministically (same recipe as backend/mixer.py) so preview and the
 * exported mix agree. 0 dB / wet=0 is identity for the tone controls.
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
  /** v0.2.2 tone controls (default 0 = identity). */
  brightnessDb?: number
  wet?: number
  /** v0.2.3 advanced EQ (3-band; default 0 = identity). */
  eqLowDb?: number
  eqMidDb?: number
  eqHighDb?: number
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
  /** v0.2.2 high-shelf gain in dB (-12..+12, default 0). */
  brightnessDb: number
  /** v0.2.2 reverb wet amount 0..1 (UI 0..100%, default 0). */
  wet: number
  /** v0.2.3 advanced EQ: low-shelf 120 Hz / peaking 1000 Hz Q1 / high-shelf 8000 Hz (dB, default 0). */
  eqLowDb: number
  eqMidDb: number
  eqHighDb: number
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
  /** v0.2.2 tone controls (0 = identity; export payload fields match CONTRACT_V2 §8.2). */
  brightness_db: number
  wet: number
  /** v0.2.3 advanced EQ (0 = identity; CONTRACT_V2 §9.3). */
  eq_low_db: number
  eq_mid_db: number
  eq_high_db: number
}

interface LiveNode {
  src: AudioBufferSourceNode
  eqLow: BiquadFilterNode
  eqMid: BiquadFilterNode
  eqHigh: BiquadFilterNode
  shelf: BiquadFilterNode
  gain: GainNode
  upmix: GainNode
  splitter: ChannelSplitterNode
  gainL: GainNode
  gainR: GainNode
  merger: ChannelMergerNode
  dry: GainNode
  wetGain: GainNode
  convolver: ConvolverNode
}

const SMOOTH = 0.012
const LOAD_CONCURRENCY = 3
const SLOW_LOAD_MS = 7000
const GAIN_MIN = -60
const GAIN_MAX = 6
/* v0.2.2 tone controls (CONTRACT_V2 §8.2) */
const BRIGHTNESS_MIN = -12
const BRIGHTNESS_MAX = 12
const WET_MIN = 0
const WET_MAX = 1
const SHELF_FREQ = 3200
const SHELF_Q = 0.7071
/* v0.2.3 advanced EQ (CONTRACT_V2 §9.3): lowshelf 120 Hz / peaking 1000 Hz Q1.0 / highshelf 8000 Hz */
const EQ_LOW_FREQ = 120
const EQ_MID_FREQ = 1000
const EQ_MID_Q = 1.0
const EQ_HIGH_FREQ = 8000
const EQ_MIN = -12
const EQ_MAX = 12
const IR_SECONDS = 1.2
const IR_PREDELAY_SECONDS = 0.02
const IR_FADE_SECONDS = 0.005
const IR_DECAY_NEPERS = 6.9078
const IR_SEED_LEFT = 0x4d435631
const IR_SEED_RIGHT = 0x4d435632
/** Mono→stereo upmix gain (backend `_pan_gains` convention: mono tracks are ×0.7071 per channel). */
const MONO_UPGAIN = Math.SQRT1_2

/** Equal-power pan gains, identical to backend/mixer.py `_pan_gains`. */
function panGains(pan: number): [number, number] {
  const p = clamp(Number.isFinite(Number(pan)) ? Number(pan) : 0, -1, 1)
  const theta = ((p + 1) * Math.PI) / 4
  const gl = Math.min(1, Math.SQRT2 * Math.cos(theta))
  const gr = Math.min(1, Math.SQRT2 * Math.sin(theta))
  return [gl, gr]
}

/** xorshift32 (Marsaglia): x ^= x<<13; x ^= x>>17; x ^= x<<5 (mod 2^32) — mirrors backend/mixer.py. */
function xorshift32(state: number): number {
  let x = state >>> 0
  x = (x ^ ((x << 13) >>> 0)) >>> 0
  x = (x ^ (x >>> 17)) >>> 0
  x = (x ^ ((x << 5) >>> 0)) >>> 0
  return x >>> 0
}

let irCache: { ctx: AudioContext; buffer: AudioBuffer } | null = null

/**
 * Deterministic stereo reverb IR (CONTRACT_V2 §8.2, locked with backend/mixer.py):
 * 1.2 s total incl. 20 ms pre-delay; xorshift32 seeds L=0x4D435631 / R=0x4D435632; uniform [-1,1);
 * exp(-6.9078*k/n) envelope on the noise part (n = total - pre); 5 ms linear fade-in;
 * one-pole low-pass y += 0.5*(x-y); per-channel unit energy (sum y^2 = 1).
 */
export function buildReverbIR(ctx: AudioContext): AudioBuffer {
  if (irCache && irCache.ctx === ctx) return irCache.buffer
  const sr = ctx.sampleRate
  const total = Math.round(IR_SECONDS * sr)
  const pre = Math.round(IR_PREDELAY_SECONDS * sr)
  const n = Math.max(1, total - pre)
  const fadeLen = IR_FADE_SECONDS * sr
  const buffer = ctx.createBuffer(2, total, sr)
  for (let ch = 0; ch < 2; ch++) {
    let state = (ch === 0 ? IR_SEED_LEFT : IR_SEED_RIGHT) >>> 0
    const x = new Float64Array(n)
    for (let k = 0; k < n; k++) {
      state = xorshift32(state)
      const noise = state / 2147483648.0 - 1.0
      const env = Math.exp((-IR_DECAY_NEPERS * k) / n)
      const fade = Math.min(1, k / fadeLen)
      x[k] = noise * env * fade
    }
    const y = new Float64Array(n)
    let prev = 0
    let energy = 0
    for (let k = 0; k < n; k++) {
      prev = prev + 0.5 * (x[k] - prev)
      y[k] = prev
      energy += prev * prev
    }
    const norm = energy > 0 ? Math.sqrt(energy) : 1
    const data = buffer.getChannelData(ch)
    for (let k = 0; k < n; k++) data[pre + k] = y[k] / norm
  }
  irCache = { ctx, buffer }
  return buffer
}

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
      for (const n of [node.eqLow, node.eqMid, node.eqHigh, node.shelf, node.gain, node.upmix, node.splitter, node.gainL, node.gainR, node.merger, node.dry, node.wetGain, node.convolver]) {
        try {
          n.disconnect()
        } catch {
          /* ignore */
        }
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
      node.eqLow.gain.setTargetAtTime(clamp(t.eqLowDb, EQ_MIN, EQ_MAX), now, SMOOTH)
      node.eqMid.gain.setTargetAtTime(clamp(t.eqMidDb, EQ_MIN, EQ_MAX), now, SMOOTH)
      node.eqHigh.gain.setTargetAtTime(clamp(t.eqHighDb, EQ_MIN, EQ_MAX), now, SMOOTH)
      node.shelf.gain.setTargetAtTime(clamp(t.brightnessDb, BRIGHTNESS_MIN, BRIGHTNESS_MAX), now, SMOOTH)
      node.gain.gain.setTargetAtTime(effectiveGain(t), now, SMOOTH)
      const [gl, gr] = panGains(t.pan)
      node.gainL.gain.setTargetAtTime(gl, now, SMOOTH)
      node.gainR.gain.setTargetAtTime(gr, now, SMOOTH)
      node.dry.gain.setTargetAtTime(1 - clamp(t.wet, WET_MIN, WET_MAX), now, SMOOTH)
      node.wetGain.gain.setTargetAtTime(clamp(t.wet, WET_MIN, WET_MAX), now, SMOOTH)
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
    const ir = buildReverbIR(c)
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
      // v0.2.3 chain: EQ low(120 shelf) → EQ mid(1k peak Q1) → EQ high(8k shelf) → 透亮度(3200 shelf) → fader → upmix → splitter → gainL/R → merger → (dry + convolver wet) → master
      const eqLow = c.createBiquadFilter()
      eqLow.type = 'lowshelf'
      eqLow.frequency.value = EQ_LOW_FREQ
      eqLow.gain.value = clamp(t.eqLowDb, EQ_MIN, EQ_MAX)
      const eqMid = c.createBiquadFilter()
      eqMid.type = 'peaking'
      eqMid.frequency.value = EQ_MID_FREQ
      eqMid.Q.value = EQ_MID_Q
      eqMid.gain.value = clamp(t.eqMidDb, EQ_MIN, EQ_MAX)
      const eqHigh = c.createBiquadFilter()
      eqHigh.type = 'highshelf'
      eqHigh.frequency.value = EQ_HIGH_FREQ
      eqHigh.gain.value = clamp(t.eqHighDb, EQ_MIN, EQ_MAX)
      const shelf = c.createBiquadFilter()
      shelf.type = 'highshelf'
      shelf.frequency.value = SHELF_FREQ
      shelf.Q.value = SHELF_Q
      shelf.gain.value = clamp(t.brightnessDb, BRIGHTNESS_MIN, BRIGHTNESS_MAX)
      const gain = c.createGain()
      gain.gain.value = effectiveGain(t)
      // Backend parity: mono sources are up-mixed at ×0.7071 per channel; stereo passes through.
      const upmix = c.createGain()
      upmix.channelCount = 2
      upmix.channelCountMode = 'explicit'
      upmix.channelInterpretation = 'speakers'
      upmix.gain.value = (t.buffer?.numberOfChannels || 1) === 1 ? MONO_UPGAIN : 1
      const splitter = c.createChannelSplitter(2)
      const [gl, gr] = panGains(t.pan)
      const gainL = c.createGain()
      gainL.gain.value = gl
      const gainR = c.createGain()
      gainR.gain.value = gr
      const merger = c.createChannelMerger(2)
      const wet = clamp(t.wet, WET_MIN, WET_MAX)
      const dry = c.createGain()
      dry.gain.value = 1 - wet
      const convolver = c.createConvolver()
      convolver.normalize = false
      convolver.buffer = ir
      const wetGain = c.createGain()
      wetGain.gain.value = wet
      src.connect(eqLow)
      eqLow.connect(eqMid)
      eqMid.connect(eqHigh)
      eqHigh.connect(shelf)
      shelf.connect(gain)
      gain.connect(upmix)
      upmix.connect(splitter)
      splitter.connect(gainL, 0)
      splitter.connect(gainR, 1)
      gainL.connect(merger, 0, 0)
      gainR.connect(merger, 0, 1)
      merger.connect(dry)
      dry.connect(master)
      merger.connect(convolver)
      convolver.connect(wetGain)
      wetGain.connect(master)
      try {
        src.start(startTime, offset)
      } catch {
        try {
          for (const n of [src, eqLow, eqMid, eqHigh, shelf, gain, upmix, splitter, gainL, gainR, merger, dry, convolver, wetGain]) n.disconnect()
        } catch {
          /* ignore */
        }
        continue
      }
      liveNodes.set(t.id, { src, eqLow, eqMid, eqHigh, shelf, gain, upmix, splitter, gainL, gainR, merger, dry, wetGain, convolver })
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
      brightnessDb: clamp(Number(input.brightnessDb) || 0, BRIGHTNESS_MIN, BRIGHTNESS_MAX),
      wet: clamp(Number(input.wet) || 0, WET_MIN, WET_MAX),
      eqLowDb: clamp(Number(input.eqLowDb) || 0, EQ_MIN, EQ_MAX),
      eqMidDb: clamp(Number(input.eqMidDb) || 0, EQ_MIN, EQ_MAX),
      eqHighDb: clamp(Number(input.eqHighDb) || 0, EQ_MIN, EQ_MAX),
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

  /** v0.2.2: 透亮度 (-12..+12 dB high-shelf @ 3200 Hz). */
  function setBrightnessDb(id: string, db: number): void {
    const t = findTrack(id)
    if (!t) return
    const n = Number(db)
    t.brightnessDb = clamp(Number.isFinite(n) ? n : 0, BRIGHTNESS_MIN, BRIGHTNESS_MAX)
  }

  /** v0.2.2: 干湿度 (0..1 linear dry/wet with the deterministic reverb IR). */
  function setWet(id: string, wet: number): void {
    const t = findTrack(id)
    if (!t) return
    const n = Number(wet)
    t.wet = clamp(Number.isFinite(n) ? n : 0, WET_MIN, WET_MAX)
  }

  /** v0.2.3: 高级 EQ 低音 (low-shelf 120 Hz, ±12 dB). */
  function setEqLowDb(id: string, db: number): void {
    const t = findTrack(id)
    if (!t) return
    const n = Number(db)
    t.eqLowDb = clamp(Number.isFinite(n) ? n : 0, EQ_MIN, EQ_MAX)
  }

  /** v0.2.3: 高级 EQ 中音 (peaking 1000 Hz Q 1.0, ±12 dB). */
  function setEqMidDb(id: string, db: number): void {
    const t = findTrack(id)
    if (!t) return
    const n = Number(db)
    t.eqMidDb = clamp(Number.isFinite(n) ? n : 0, EQ_MIN, EQ_MAX)
  }

  /** v0.2.3: 高级 EQ 高音 (high-shelf 8000 Hz, ±12 dB). */
  function setEqHighDb(id: string, db: number): void {
    const t = findTrack(id)
    if (!t) return
    const n = Number(db)
    t.eqHighDb = clamp(Number.isFinite(n) ? n : 0, EQ_MIN, EQ_MAX)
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
    // v0.2.2: reset volume / pan / brightness / wet together (0/0/0/0).
    t.gainDb = 0
    t.pan = 0
    t.brightnessDb = 0
    t.wet = 0
    t.eqLowDb = 0
    t.eqMidDb = 0
    t.eqHighDb = 0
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
      brightness_db: Math.round(clamp(t.brightnessDb, BRIGHTNESS_MIN, BRIGHTNESS_MAX) * 10) / 10,
      wet: Math.round(clamp(t.wet, WET_MIN, WET_MAX) * 1000) / 1000,
      eq_low_db: Math.round(clamp(t.eqLowDb, EQ_MIN, EQ_MAX) * 10) / 10,
      eq_mid_db: Math.round(clamp(t.eqMidDb, EQ_MIN, EQ_MAX) * 10) / 10,
      eq_high_db: Math.round(clamp(t.eqHighDb, EQ_MIN, EQ_MAX) * 10) / 10,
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
    () => tracks.value.map((t) => [t.id, t.gainDb, t.pan, t.brightnessDb, t.wet, t.eqLowDb, t.eqMidDb, t.eqHighDb, t.muted, t.solo] as const),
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
    setBrightnessDb,
    setWet,
    setEqLowDb,
    setEqMidDb,
    setEqHighDb,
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
    BRIGHTNESS_MIN,
    BRIGHTNESS_MAX,
    WET_MIN,
    WET_MAX,
    EQ_MIN,
    EQ_MAX,
  }
}
