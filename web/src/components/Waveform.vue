<script setup lang="ts">
/**
 * Self-drawn canvas waveform from `peaks` (0..1) with pointer/keyboard scrubbing (v0.2.2).
 *
 * Interaction (when `interactive`):
 * - Pointer: `pointerdown` → capture + immediate pointer move; `pointermove` (rAF throttled);
 *   `pointerup` ends; emits `scrub-start(ratio)`, `scrub(ratio)`, `scrub-end(ratio)`, `scrub-cancel()`.
 * - Keyboard: ←/→ ±2%, PageUp/PageDown ±10%, Home 0, End 1 → emits `seek(ratio)`.
 * - Accessible slider: role=slider, aria-valuemin/max/now/valuetext, tabindex=0, focus ring.
 * - Visual playhead (`.waveform-head`) follows the pointer while dragging; after release the local
 *   position is held briefly until the parent's `progress` catches up.
 * - data-testid=`waveform` (+ data-stem-id / data-track-id / data-kind / data-progress / data-playing /
 *   data-dragging / data-duration / data-waveform-id) for automation; see docs/UI_NOTES.md.
 */
import { t } from '@/lib/i18n'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { clamp, formatTime } from '@/lib/format'

const props = withDefaults(
  defineProps<{
    peaks?: number[]
    progress?: number
    height?: number
    interactive?: boolean
    loading?: boolean
    accent?: string
    accent2?: string
    dim?: boolean
    disabled?: boolean
    playing?: boolean
    /** Total duration in seconds (for aria-valuetext / data-duration). */
    duration?: number
    ariaLabel?: string
    /** Automation metadata. */
    testid?: string
    waveId?: string
    stemId?: string
    trackId?: string
    kind?: string
  }>(),
  {
    peaks: () => [],
    progress: 0,
    height: 48,
    interactive: false,
    loading: false,
    accent: '#4da3ff',
    accent2: '#4da3ff',
    dim: false,
    disabled: false,
    playing: false,
    duration: 0,
    ariaLabel: t('音频波形'),
    testid: 'waveform',
    waveId: '',
    stemId: '',
    trackId: '',
    kind: '',
  },
)

const emit = defineEmits<{
  (e: 'seek', ratio: number): void
  (e: 'scrub-start', ratio: number): void
  (e: 'scrub', ratio: number): void
  (e: 'scrub-end', ratio: number): void
  (e: 'scrub-cancel'): void
}>()

const wrap = ref<HTMLDivElement | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)
let width = 0
let ro: ResizeObserver | null = null
let rafDraw = 0

/* ------------------------------------------------------------ drag state */

const dragRatio = ref<number | null>(null)
const holdRatio = ref<number | null>(null)
const pendingRatio = ref<number | null>(null)
let rafMove = 0
let holdTimer = 0

const dragging = computed(() => dragRatio.value !== null)
const shown = computed(() => clamp(dragRatio.value ?? holdRatio.value ?? props.progress ?? 0, 0, 1))
const canInteract = computed(() => props.interactive && !props.disabled)
const pct = computed(() => Math.round(shown.value * 100))

const ariaValueText = computed(() => {
  const dur = Number(props.duration) || 0
  if (dur > 0) {
    return `${formatTime(shown.value * dur)} / ${formatTime(dur)}${t('（{pct}%）', { pct: pct.value })}`
  }
  return t('播放进度 {pct}%', { pct: pct.value })
})

function clearHoldTimer(): void {
  if (holdTimer) {
    window.clearTimeout(holdTimer)
    holdTimer = 0
  }
}

function clearHold(): void {
  clearHoldTimer()
  holdRatio.value = null
}

function holdAt(r: number, ms = 900): void {
  clearHoldTimer()
  holdRatio.value = r
  holdTimer = window.setTimeout(() => {
    holdTimer = 0
    holdRatio.value = null
  }, ms)
}

watch(
  () => props.progress,
  (p) => {
    if (holdRatio.value != null && Math.abs((p || 0) - holdRatio.value) < 0.03) clearHold()
  },
)

/* ------------------------------------------------------------ drawing */

function placeholder(i: number): number {
  return 0.2 + 0.16 * Math.abs(Math.sin(i * 0.52 + 1.1)) + 0.11 * Math.abs(Math.sin(i * 0.21 + 0.35))
}

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rad = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + rad, y)
  ctx.arcTo(x + w, y, x + w, y + h, rad)
  ctx.arcTo(x + w, y + h, x, y + h, rad)
  ctx.arcTo(x, y + h, x, y, rad)
  ctx.arcTo(x, y, x + w, y, rad)
  ctx.closePath()
  ctx.fill()
}

function draw(): void {
  const el = canvas.value
  if (!el || width <= 0) return
  const dpr = Math.min(2.5, window.devicePixelRatio || 1)
  const h = Math.max(24, props.height)
  const w = width
  if (el.width !== Math.round(w * dpr) || el.height !== Math.round(h * dpr)) {
    el.width = Math.round(w * dpr)
    el.height = Math.round(h * dpr)
  }
  const ctx = el.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)

  const barW = 2
  const gap = 2
  const step = barW + gap
  const count = Math.max(10, Math.floor((w + gap) / step))
  const peaks = props.peaks || []
  const usable = h - 4
  const isPlaceholder = peaks.length === 0
  const baseAlpha = props.dim ? 0.45 : 1
  const progress = shown.value

  const offset = (w - (count * step - gap)) / 2
  for (let i = 0; i < count; i++) {
    let sample = 0
    if (isPlaceholder) {
      sample = placeholder(i)
    } else {
      const from = Math.floor((i / count) * peaks.length)
      const to = Math.max(from + 1, Math.floor(((i + 1) / count) * peaks.length))
      let m = 0
      for (let j = from; j < to && j < peaks.length; j++) {
        if (peaks[j] > m) m = peaks[j]
      }
      sample = m
    }
    const barH = Math.max(3, Math.round(3 + clamp(sample, 0, 1) * (usable - 3)))
    const x = offset + i * step
    const y = (h - barH) / 2
    const played = !isPlaceholder && (i + 0.5) / count <= progress
    if (isPlaceholder || props.loading) {
      ctx.fillStyle = `rgba(152, 152, 157, ${0.22 * baseAlpha})`
      roundRect(ctx, x, y, barW, barH, 1.5)
    } else if (played) {
      ctx.fillStyle = props.accent
      ctx.globalAlpha = props.dim ? 0.6 : 1
      roundRect(ctx, x, y, barW, barH, 1.5)
      ctx.globalAlpha = 1
    } else {
      ctx.fillStyle = props.dim ? 'rgba(110, 110, 115, 0.55)' : 'rgba(140, 140, 146, 0.72)'
      roundRect(ctx, x, y, barW, barH, 1.5)
    }
  }
}

function scheduleDraw(): void {
  // rAF is paused while the window is hidden/occluded: draw immediately so waveforms are ready.
  if (typeof document !== 'undefined' && document.hidden) {
    if (rafDraw) {
      cancelAnimationFrame(rafDraw)
      rafDraw = 0
    }
    draw()
    return
  }
  if (rafDraw) return
  rafDraw = requestAnimationFrame(() => {
    rafDraw = 0
    draw()
  })
}

function measure(): void {
  const el = wrap.value
  if (!el) return
  width = Math.floor(el.clientWidth)
  scheduleDraw()
}

/* ------------------------------------------------------------ pointer interaction */

function ratioFromEvent(e: PointerEvent): number {
  const el = wrap.value
  if (!el) return 0
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return 0
  return clamp((e.clientX - rect.left) / rect.width, 0, 1)
}

function onPointerDown(e: PointerEvent): void {
  if (!canInteract.value || e.button > 0) return
  const el = wrap.value
  if (!el) return
  e.preventDefault()
  clearHold()
  try {
    el.setPointerCapture(e.pointerId)
  } catch {
    /* pointer capture may be unavailable; move/up on the element still work */
  }
  const r = ratioFromEvent(e)
  dragRatio.value = r
  emit('scrub-start', r)
  emit('scrub', r)
}

function flushMove(): void {
  rafMove = 0
  const v = pendingRatio.value
  if (v == null || dragRatio.value == null) return
  dragRatio.value = v
  emit('scrub', v)
}

function onPointerMove(e: PointerEvent): void {
  if (dragRatio.value == null) return
  e.preventDefault()
  pendingRatio.value = ratioFromEvent(e)
  if (rafMove) return
  rafMove = requestAnimationFrame(flushMove)
}

function finishPointer(e: PointerEvent, cancelled: boolean): void {
  if (dragRatio.value == null) return
  if (rafMove) {
    cancelAnimationFrame(rafMove)
    rafMove = 0
  }
  const r = cancelled ? dragRatio.value : ratioFromEvent(e)
  try {
    wrap.value?.releasePointerCapture(e.pointerId)
  } catch {
    /* ignore */
  }
  dragRatio.value = null
  pendingRatio.value = null
  if (cancelled) {
    holdRatio.value = null
    clearHoldTimer()
    emit('scrub-cancel')
    return
  }
  holdAt(r)
  emit('scrub-end', r)
}

function onPointerUp(e: PointerEvent): void {
  finishPointer(e, false)
}

function onPointerCancel(e: PointerEvent): void {
  finishPointer(e, true)
}

function onLostCapture(): void {
  // If capture is lost mid-drag (e.g. window blur), end without starting playback.
  if (dragRatio.value != null) {
    if (rafMove) {
      cancelAnimationFrame(rafMove)
      rafMove = 0
    }
    dragRatio.value = null
    pendingRatio.value = null
    clearHold()
    emit('scrub-cancel')
  }
}

/* ------------------------------------------------------------ keyboard */

function onKeydown(e: KeyboardEvent): void {
  if (!canInteract.value) return
  const cur = shown.value
  let next: number | null = null
  if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') next = clamp(cur - 0.02, 0, 1)
  else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') next = clamp(cur + 0.02, 0, 1)
  else if (e.key === 'PageDown') next = clamp(cur - 0.1, 0, 1)
  else if (e.key === 'PageUp') next = clamp(cur + 0.1, 0, 1)
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = 1
  if (next != null) {
    e.preventDefault()
    holdAt(next, 700)
    emit('seek', next)
  }
}

function onVisibilityChange(): void {
  if (!document.hidden) scheduleDraw()
}

onMounted(() => {
  measure()
  document.addEventListener('visibilitychange', onVisibilityChange)
  if (typeof ResizeObserver !== 'undefined' && wrap.value) {
    ro = new ResizeObserver(() => measure())
    ro.observe(wrap.value)
  } else {
    window.addEventListener('resize', measure)
  }
  draw()
})

onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', onVisibilityChange)
  if (ro) ro.disconnect()
  else window.removeEventListener('resize', measure)
  if (rafDraw) cancelAnimationFrame(rafDraw)
  if (rafMove) cancelAnimationFrame(rafMove)
  clearHoldTimer()
})

watch(
  () => [props.peaks, props.progress, props.height, props.accent, props.accent2, props.loading, props.dim],
  () => scheduleDraw(),
)
watch(shown, () => scheduleDraw())
</script>

<template>
  <div
    ref="wrap"
    class="waveform"
    :class="{ interactive: canInteract, disabled, loading, dim, 'is-dragging': dragging, 'is-playing': playing }"
    :style="{ height: `${height}px` }"
    :role="interactive ? 'slider' : undefined"
    :tabindex="canInteract ? 0 : undefined"
    :aria-label="interactive ? ariaLabel : undefined"
    :aria-valuemin="interactive ? 0 : undefined"
    :aria-valuemax="interactive ? 100 : undefined"
    :aria-valuenow="interactive ? pct : undefined"
    :aria-valuetext="interactive ? ariaValueText : undefined"
    :aria-disabled="disabled ? 'true' : undefined"
    :data-testid="testid"
    :data-waveform-id="waveId || undefined"
    :data-stem-id="stemId || undefined"
    :data-track-id="trackId || undefined"
    :data-kind="kind || undefined"
    :data-progress="shown.toFixed(3)"
    :data-duration="Number(duration) > 0 ? Number(Number(duration).toFixed(2)) : undefined"
    :data-playing="playing ? 'true' : 'false'"
    :data-dragging="dragging ? 'true' : 'false'"
    :data-seekable="canInteract ? 'true' : 'false'"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerCancel"
    @lostpointercapture="onLostCapture"
    @keydown="onKeydown"
    @click.stop
    @dragstart.prevent
  >
    <canvas ref="canvas" aria-hidden="true" />
    <div class="waveform-head" data-testid="waveform-head" :style="{ left: `${shown * 100}%` }" aria-hidden="true" />
  </div>
</template>

<style scoped>
.waveform {
  position: relative;
  width: 100%;
  border-radius: 6px;
  overflow: hidden;
  cursor: default;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
}

.waveform.interactive {
  cursor: grab;
}

.waveform.interactive:hover {
  background: rgba(255, 255, 255, 0.025);
}

.waveform.interactive.is-dragging {
  cursor: grabbing;
}

.waveform.disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.waveform:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.waveform.loading {
  animation: pulse-soft 1.4s ease-in-out infinite;
}

.waveform canvas {
  display: block;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.waveform-head {
  position: absolute;
  top: 2px;
  bottom: 2px;
  width: 1.5px;
  margin-left: -0.75px;
  background: #ffffff;
  border-radius: 1px;
  pointer-events: none;
  transition: opacity 0.12s ease;
  opacity: 0.9;
}

.waveform-head::after {
  content: '';
  position: absolute;
  top: -1px;
  left: 50%;
  width: 5px;
  height: 5px;
  margin-left: -2.5px;
  border-radius: 50%;
  background: #ffffff;
}

.waveform.is-dragging .waveform-head {
  background: var(--accent);
  width: 2px;
  margin-left: -1px;
}

.waveform.is-dragging .waveform-head::after {
  background: var(--accent);
}
</style>
