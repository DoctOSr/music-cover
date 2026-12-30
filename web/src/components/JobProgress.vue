<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { taskLabel } from '@/lib/derived'
import { humanizeError } from '@/lib/errors'
import { t, tm } from '@/lib/i18n'
import type { Job } from '@/lib/types'

const props = withDefaults(
  defineProps<{
    job: Job | null
    title?: string
    defaultOpen?: boolean
    compact?: boolean
  }>(),
  { title: '', defaultOpen: false, compact: false },
)

const logOpen = ref(props.defaultOpen)
const logEl = ref<HTMLDivElement | null>(null)
const now = ref(Date.now())
let timer = 0

const status = computed(() => props.job?.status || 'queued')
const isRunning = computed(() => status.value === 'queued' || status.value === 'running')
const percent = computed(() => {
  const p = props.job?.progress
  if (typeof p !== 'number' || !Number.isFinite(p)) return 0
  return Math.min(100, Math.max(0, p))
})
const statusText = computed(() => {
  switch (status.value) {
    case 'queued':
      return t('排队中')
    case 'running':
      return t('进行中')
    case 'done':
      return t('已完成')
    case 'error':
      return t('失败')
    default:
      return t('处理中')
  }
})
const statusBadgeClass = computed(() => {
  switch (status.value) {
    case 'done':
      return 'badge-ok'
    case 'error':
      return 'badge-danger'
    default:
      return 'badge-info'
  }
})
const barClass = computed(() => {
  if (status.value === 'error') return 'error'
  if (status.value === 'done') return 'done'
  return 'running'
})
const stageText = computed(() => {
  const j = props.job
  if (!j) return ''
  if (j.status === 'queued') return t('已提交，等待后台开始…')
  const stage = tm((j.stage || '').trim())
  const msg = tm((j.message || '').trim())
  if (stage && msg && msg !== stage) return `${stage} · ${msg}`
  return stage || msg || (j.status === 'done' ? t('任务完成') : t('正在处理…'))
})
const errorText = computed(() => {
  const j = props.job
  if (!j || j.status !== 'error') return ''
  return humanizeError(j.error || j.message || t('任务执行失败'))
})
const logLines = computed(() => {
  const lines = props.job?.log || []
  return lines.length > 600 ? lines.slice(-600) : lines
})
const logCount = computed(() => props.job?.log?.length || 0)
const elapsedText = computed(() => {
  const j = props.job
  if (!j) return ''
  const start = Date.parse(j.created_at || '')
  if (!Number.isFinite(start)) return ''
  const end = isRunning.value ? now.value : Date.parse(j.updated_at || '') || now.value
  const sec = Math.max(0, Math.round((end - start) / 1000))
  if (sec < 60) return t('{n} 秒', { n: sec })
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return t('{m} 分 {s} 秒', { m, s: String(s).padStart(2, '0') })
})
const elapsedLabel = computed(() => {
  if (!props.job) return ''
  if (isRunning.value) return t('已运行 {time}', { time: elapsedText.value })
  if (status.value === 'done') return t('用时 {time}', { time: elapsedText.value })
  if (status.value === 'error') return t('耗时 {time}', { time: elapsedText.value })
  return ''
})

function lineClass(line: string): string {
  if (/^ERROR|Traceback|Error:|Exception:/i.test(line)) return 'log-error'
  if (/失败|错误|error/i.test(line)) return 'log-warn'
  if (/^==|^完成|^done|成功/i.test(line)) return 'log-ok'
  return ''
}

watch(
  () => props.job?.status,
  (s) => {
    if (s === 'error') logOpen.value = true
  },
  { immediate: true },
)

watch(
  () => [props.job?.log?.length, logOpen.value],
  async () => {
    if (!logOpen.value) return
    await nextTick()
    if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight
  },
)

watch(
  isRunning,
  (running) => {
    if (running) {
      now.value = Date.now()
      if (!timer) timer = window.setInterval(() => (now.value = Date.now()), 1000)
    } else if (timer) {
      window.clearInterval(timer)
      timer = 0
      now.value = Date.now()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <section v-if="job" class="job-progress card" :class="[`jp-${status}`, { compact }]" aria-live="polite">
    <div class="jp-head">
      <div class="jp-icon" :class="status">
        <span v-if="isRunning" class="spinner" />
        <AppIcon v-else-if="status === 'done'" name="check" :size="17" :stroke-width="2.4" />
        <AppIcon v-else name="alert" :size="17" />
      </div>
      <div class="jp-info">
        <div class="jp-title-row">
          <span class="jp-title">{{ title || taskLabel(job.task) }}</span>
          <span class="badge" :class="statusBadgeClass">{{ statusText }}</span>
          <span class="jp-percent num">{{ Math.round(percent) }}%</span>
        </div>
        <div class="jp-stage">{{ stageText }}</div>
      </div>
      <div v-if="elapsedLabel" class="jp-elapsed"><AppIcon name="clock" :size="12" /> {{ elapsedLabel }}</div>
    </div>

    <div class="progress tall" role="progressbar" :aria-valuenow="Math.round(percent)" aria-valuemin="0" aria-valuemax="100" :aria-label="title || taskLabel(job.task)">
      <div class="progress-bar" :class="barClass" :style="{ width: `${Math.max(percent, status === 'done' ? 100 : 2)}%` }" />
    </div>

    <div v-if="errorText" class="jp-error-box">
      <AppIcon name="alert" :size="15" />
      <div class="jp-error-body">
        <div class="jp-error-title">{{ t('任务失败') }}</div>
        <div class="jp-error-msg">{{ errorText }}</div>
      </div>
    </div>

    <div class="jp-foot">
      <button type="button" class="jp-log-toggle" :aria-expanded="logOpen" @click="logOpen = !logOpen">
        <AppIcon name="chevronRight" :size="13" class="chev" :class="{ open: logOpen }" />
        {{ t('日志') }}<span class="jp-log-count">{{ t('（{n} 行）', { n: logCount }) }}</span>
      </button>
      <span v-if="status === 'done' && percent >= 100" class="jp-done-hint"><AppIcon name="check" :size="12" /> {{ t('已刷新工作区状态') }}</span>
      <span v-else-if="isRunning" class="jp-run-hint">{{ t('可切换页签，任务会在后台继续') }}</span>
    </div>

    <div v-if="logOpen" ref="logEl" class="jp-log" tabindex="0" :aria-label="t('任务日志')">
      <div v-if="!logLines.length" class="jp-log-empty">{{ t('暂无日志输出…') }}</div>
      <div v-for="(line, i) in logLines" :key="i" class="jp-log-line" :class="lineClass(line)">{{ line }}</div>
    </div>
  </section>
</template>

<style scoped>
.job-progress {
  padding: 15px 16px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  overflow: hidden;
}

.job-progress.compact {
  padding: 12px 13px;
  gap: 9px;
}

.job-progress.jp-running,
.job-progress.jp-queued {
  border-color: rgba(77, 163, 255, 0.28);
  background: rgba(77, 163, 255, 0.08);
}

.job-progress.jp-done {
  border-color: rgba(76, 217, 100, 0.28);
  background: rgba(76, 217, 100, 0.08);
}

.job-progress.jp-error {
  border-color: rgba(255, 69, 58, 0.36);
  background: rgba(255, 69, 58, 0.08);
}

.jp-head {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.jp-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  flex: none;
  background: rgba(77, 163, 255, 0.14);
  color: #6ab4ff;
}

.jp-icon.done {
  background: var(--ok-soft);
  color: #7be387;
}

.jp-icon.error {
  background: var(--danger-soft);
  color: #ff7a72;
}

.jp-info {
  flex: 1;
  min-width: 0;
}

.jp-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.jp-title {
  font-size: 13.5px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.005em;
}

.jp-percent {
  margin-left: auto;
  font-family: var(--mono);
  font-size: 14px;
  font-weight: 700;
  color: #ededed;
}

.jp-stage {
  margin-top: 2px;
  font-size: 12px;
  color: var(--muted);
  line-height: 1.55;
  word-break: break-word;
}

.jp-elapsed {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  font-size: 11px;
  color: var(--faint);
  padding-top: 4px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.jp-error-box {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 10px;
  background: rgba(255, 69, 58, 0.1);
  border: 1px solid rgba(255, 69, 58, 0.3);
  color: #ff9b95;
}

.jp-error-box > svg {
  flex: none;
  margin-top: 2px;
}

.jp-error-title {
  font-size: 12px;
  font-weight: 700;
  color: #ff7a72;
  margin-bottom: 1px;
}

.jp-error-msg {
  font-size: 12px;
  line-height: 1.55;
  word-break: break-word;
}

.jp-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.jp-log-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 7px 0 4px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.jp-log-toggle:hover {
  background: var(--surface-2);
  color: var(--text);
}

.jp-log-toggle .chev {
  transition: transform 0.16s ease;
}

.jp-log-toggle .chev.open {

}

.jp-log-count {
  color: var(--faint);
  font-weight: 500;
}

.jp-run-hint,
.jp-done-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--faint);
}

.jp-done-hint {
  color: #7be387;
}

.jp-log {
  max-height: 220px;
  overflow: auto;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  padding: 9px 11px;
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.62;
  color: #a8b3c7;
  white-space: pre-wrap;
  word-break: break-word;
  user-select: text;
  animation: fadeIn 0.16s ease both;
}

.jp-log-empty {
  color: var(--faint);
  font-style: italic;
}

.jp-log-line {
  min-height: 1.2em;
}

.jp-log-line.log-error {
  color: #ff7a72;
}

.jp-log-line.log-warn {
  color: #ffc94d;
}

.jp-log-line.log-ok {
  color: #7be387;
}

@media (max-width: 640px) {
  .jp-elapsed {
    display: none;
  }
}
</style>
