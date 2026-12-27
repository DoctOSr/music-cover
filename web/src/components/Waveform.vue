<script setup lang="ts">
/**
 * Self-drawn canvas waveform from `peaks` (0..1).
 * - Non-interactive: progress bar / playhead display for audition cards.
 * - Interactive: click / arrow keys emit `seek(ratio)` (used by the mixer).
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { clamp } from '@/lib/format'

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
    ariaLabel?: string
  }>(),
  {
    peaks: () => [],
    progress: 0,
    height: 48,
    interactive: false,
    loading: false,
    accent: '#8b7dff',
    accent2: '#22d3ee',
    dim: false,
    ariaLabel: '音频波形',
  },
)

const emit = defineEmits<{ (e: 'seek', ratio: number): void }>()

const wrap = ref<HTMLDivElement | null>(null)
const canvas = ref<HTMLCanvasElement | null>(null)
let width = 0
let ro: ResizeObserver | null = null
let rafDraw = 0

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
  const progress = clamp(props.progress || 0, 0, 1)

  const grad = ctx.createLinearGradient(0, 0, w, 0)
  grad.addColorStop(0, props.accent)
  grad.addColorStop(1, props.accent2)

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
      ctx.fillStyle = `rgba(148, 163, 184, ${0.16 * baseAlpha})`
      roundRect(ctx, x, y, barW, barH, 1.5)
    } else if (played) {
      ctx.fillStyle = grad
      roundRect(ctx, x, y, barW, barH, 1.5)
    } else {
      ctx.fillStyle = `rgba(148, 163, 184, ${(props.dim ? 0.2 : 0.34) * baseAlpha})`
      roundRect(ctx, x, y, barW, barH, 1.5)
    }
  }

  // Playhead
  if (progress > 0.0005 && progress < 0.9995) {
    const px = Math.round(progress * w) + 0.5
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.9)'
    ctx.lineWidth = 1.5
    ctx.beginPath()
    ctx.moveTo(px, 2)
    ctx.lineTo(px, h - 2)
    ctx.stroke()
    ctx.fillStyle = '#ffffff'
    ctx.beginPath()
    ctx.arc(px, 4, 2.6, 0, Math.PI * 2)
    ctx.fill()
  }
}

function scheduleDraw(): void {
  // rAF is paused while the window is hidden/occluded (e.g. WKWebView in the background):
  // draw immediately in that case so waveforms are ready as soon as the page becomes visible.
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

function onVisibilityChange(): void {
  if (!document.hidden) scheduleDraw()
}

function measure(): void {
  const el = wrap.value
  if (!el) return
  width = Math.floor(el.clientWidth)
  scheduleDraw()
}

function onClick(e: MouseEvent): void {
  if (!props.interactive) return
  const el = wrap.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  emit('seek', clamp((e.clientX - rect.left) / rect.width, 0, 1))
}

function onKeydown(e: KeyboardEvent): void {
  if (!props.interactive) return
  let next: number | null = null
  if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') next = clamp((props.progress || 0) - 0.02, 0, 1)
  else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') next = clamp((props.progress || 0) + 0.02, 0, 1)
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = 1
  if (next != null) {
    e.preventDefault()
    emit('seek', next)
  }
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
})

watch(
  () => [props.peaks, props.progress, props.height, props.accent, props.accent2, props.loading, props.dim],
  () => scheduleDraw(),
)
</script>

<template>
  <div
    ref="wrap"
    class="waveform"
    :class="{ interactive, loading, dim }"
    :style="{ height: `${height}px` }"
    :role="interactive ? 'slider' : undefined"
    :tabindex="interactive ? 0 : undefined"
    :aria-label="interactive ? ariaLabel : undefined"
    :aria-valuemin="interactive ? 0 : undefined"
    :aria-valuemax="interactive ? 100 : undefined"
    :aria-valuenow="interactive ? Math.round((progress || 0) * 100) : undefined"
    :aria-valuetext="interactive ? `播放进度 ${Math.round((progress || 0) * 100)}%` : undefined"
    @click="onClick"
    @keydown="onKeydown"
  >
    <canvas ref="canvas" aria-hidden="true" />
  </div>
</template>

<style scoped>
.waveform {
  position: relative;
  width: 100%;
  border-radius: 8px;
  overflow: hidden;
  cursor: default;
}

.waveform.interactive {
  cursor: pointer;
}

.waveform.interactive:focus-visible {
  outline: 2px solid #67e8f9;
  outline-offset: 3px;
}

.waveform.loading {
  animation: pulse-soft 1.4s ease-in-out infinite;
}

.waveform canvas {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
