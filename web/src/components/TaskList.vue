<script setup lang="ts">
/**
 * Global recent-jobs list with inline expandable logs. Shared by the topbar task-center popover and
 * the home "最近任务" card. Summaries come from jobCenter (polled); the expanded job detail is
 * fetched via `job(id)` and refreshed while it is still running.
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { jobStatusLabel, taskLabel } from '@/lib/derived'
import { humanizeError } from '@/lib/errors'
import { t, tm } from '@/lib/i18n'
import { formatTimeAgo } from '@/lib/format'
import { jobCenter, refreshExpanded, toggleExpand } from '@/lib/job-center'
import type { JobSummary } from '@/lib/types'

const props = withDefaults(defineProps<{ limit?: number; dense?: boolean }>(), { limit: 8, dense: false })

const logEl = ref<HTMLDivElement | null>(null)
const expandedId = computed(() => {
  if (!jobCenter.expandedId) return null
  // The expanded job must be visible in this list.
  return visibleJobs.value.some((j) => j.id === jobCenter.expandedId) ? jobCenter.expandedId : null
})
const visibleJobs = computed<JobSummary[]>(() => {
  const list = jobCenter.jobs || []
  // When something is expanded, make sure it stays within the visible slice.
  if (jobCenter.expandedId) {
    const idx = list.findIndex((j) => j.id === jobCenter.expandedId)
    if (idx >= props.limit) return list.slice(0, props.limit - 1).concat(list[idx])
  }
  return list.slice(0, props.limit)
})

const expandedJob = computed(() => (expandedId.value && jobCenter.expandedJob?.id === expandedId.value ? jobCenter.expandedJob : null))
const logLines = computed(() => {
  const lines = expandedJob.value?.log || []
  return lines.length > 400 ? lines.slice(-400) : lines
})

let pollTimer = 0

function stopPoll(): void {
  if (pollTimer) {
    window.clearTimeout(pollTimer)
    pollTimer = 0
  }
}

function schedulePoll(): void {
  stopPoll()
  const j = jobCenter.expandedJob
  if (!j || j.id !== jobCenter.expandedId) return
  if (j.status === 'queued' || j.status === 'running') {
    pollTimer = window.setTimeout(async () => {
      if (!jobCenter.expandedId) return
      await refreshExpanded()
      schedulePoll()
    }, 700)
  }
}

watch(
  () => [jobCenter.expandedId, jobCenter.expandedJob?.id, jobCenter.expandedJob?.status],
  () => {
    stopPoll()
    schedulePoll()
    void scrollLog()
  },
)

watch(
  () => jobCenter.expandedJob?.log?.length,
  () => void scrollLog(),
)

async function scrollLog(): Promise<void> {
  await nextTick()
  if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight
}

function onRowClick(id: string): void {
  toggleExpand(id)
  void scrollLog()
}

function statusIcon(status: string): string {
  if (status === 'done') return 'check'
  if (status === 'error') return 'alert'
  return 'clock'
}

function statusBadge(status: string): string {
  if (status === 'done') return 'badge-ok'
  if (status === 'error') return 'badge-danger'
  if (status === 'running') return 'badge-info'
  return 'badge-neutral'
}

function errText(j: JobSummary): string {
  return humanizeError(j.error || j.message || t('任务失败'))
}

function lineClass(line: string): string {
  if (/^ERROR|Traceback|Error:|Exception:/i.test(line)) return 'log-error'
  if (/失败|错误|error/i.test(line)) return 'log-warn'
  if (/^==|^完成|成功|done/i.test(line)) return 'log-ok'
  return ''
}

onBeforeUnmount(stopPoll)
</script>

<template>
  <div class="task-list" :class="{ dense }">
    <div v-if="!visibleJobs.length" class="tl-empty">
      <div class="tl-empty-icon"><AppIcon name="history" :size="20" /></div>
      <div class="tl-empty-title">{{ t('暂无任务记录') }}</div>
      <div class="tl-empty-desc">{{ t('分离、音色转换、训练、导出等任务会显示在这里，点击可展开日志。') }}</div>
    </div>

    <div v-for="j in visibleJobs" :key="j.id" class="tl-item" :class="{ expanded: expandedId === j.id, failed: j.status === 'error' }">
      <button
        type="button"
        class="tl-row"
        :aria-expanded="expandedId === j.id"
        :aria-label="t('{task}，{status}，点击{action}日志', { task: taskLabel(j.task), status: jobStatusLabel(j.status), action: expandedId === j.id ? t('收起') : t('展开') })"
        @click="onRowClick(j.id)"
      >
        <span class="tl-icon" :class="j.status">
          <span v-if="j.status === 'queued' || j.status === 'running'" class="spinner" style="width: 12px; height: 12px" />
          <AppIcon v-else :name="statusIcon(j.status)" :size="14" :stroke-width="2.2" />
        </span>
        <span class="tl-main">
          <span class="tl-title-row">
            <span class="tl-title">{{ taskLabel(j.task) }}</span>
            <span class="badge" :class="statusBadge(j.status)">{{ jobStatusLabel(j.status) }}</span>
            <span class="tl-time">{{ formatTimeAgo(j.updated_at || j.created_at) }}</span>
            <AppIcon :name="expandedId === j.id ? 'chevronDown' : 'chevronRight'" :size="13" class="tl-chev" />
          </span>
          <span v-if="j.status === 'error'" class="tl-error"><AppIcon name="alert" :size="11" /> {{ errText(j) }}</span>
          <span v-else-if="j.message || j.stage" class="tl-msg">
            {{ tm(j.stage || '') }}{{ j.stage && j.message && j.message !== j.stage ? ' · ' : '' }}{{ tm(j.message || '') }}
            <span v-if="j.status === 'running' || j.status === 'queued'" class="tl-pct num"> · {{ Math.round(j.progress || 0) }}%</span>
          </span>
          <span v-if="j.status === 'running' || j.status === 'queued'" class="progress thin tl-progress">
            <span class="progress-bar running" :style="{ width: `${Math.max(4, j.progress || 0)}%` }" />
          </span>
        </span>
      </button>

      <div v-if="expandedId === j.id" class="tl-detail">
        <div v-if="!expandedJob && jobCenter.expandedLoading" class="tl-detail-loading"><span class="spinner" /> {{ t('正在读取任务详情…') }}</div>
        <template v-else-if="expandedJob">
          <div v-if="expandedJob.status === 'error'" class="tl-detail-error">
            <AppIcon name="alert" :size="14" />
            <div>
              <div class="tde-title">{{ t('任务失败') }}</div>
              <div class="tde-msg">{{ humanizeError(expandedJob.error || expandedJob.message || t('任务执行失败')) }}</div>
            </div>
          </div>
          <div v-if="expandedJob.stage || expandedJob.message" class="tl-detail-stage">
            <AppIcon name="info" :size="12" />
            <span>{{ tm(expandedJob.stage || '') }}{{ expandedJob.stage && expandedJob.message && expandedJob.message !== expandedJob.stage ? ' · ' : '' }}{{ tm(expandedJob.message || '') }}</span>
          </div>
          <div class="tl-log-head">
            <span><AppIcon name="terminal" :size="12" /> {{ t('日志（{n} 行）', { n: expandedJob.log?.length || 0 }) }}</span>
            <span class="faint">{{ t('更新于 {time}', { time: formatTimeAgo(expandedJob.updated_at) }) }}</span>
          </div>
          <div ref="logEl" class="tl-log" tabindex="0" :aria-label="t('任务日志')">
            <div v-if="!(expandedJob.log || []).length" class="tl-log-empty">{{ t('暂无日志输出…') }}</div>
            <div v-for="(line, i) in logLines" :key="i" class="tl-log-line" :class="lineClass(line)">{{ line }}</div>
          </div>
        </template>
        <div v-else class="tl-detail-loading"><AppIcon name="info" :size="13" /> {{ t('该任务记录已过期（应用可能已重启），无法读取日志。') }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tl-item {
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  overflow: hidden;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.tl-item:hover {
  border-color: var(--border-strong);
}

.tl-item.expanded {
  border-color: rgba(77, 163, 255, 0.42);
  background: #232326;
}

.tl-item.failed {
  border-color: rgba(255, 69, 58, 0.32);
}

.tl-row {
  width: 100%;
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 10px;
  border: none;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
}

.tl-row:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
  border-radius: 8px;
}

.tl-icon {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--ok-soft);
  color: #7be387;
  margin-top: 0;
}

.tl-icon.running,
.tl-icon.queued {
  background: var(--info-soft);
  color: #6ab4ff;
}

.tl-icon.error {
  background: var(--danger-soft);
  color: #ff7a72;
}

.tl-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tl-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.tl-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.tl-time {
  margin-left: auto;
  font-size: 11px;
  color: var(--faint);
  white-space: nowrap;
}

.tl-chev {
  color: var(--faint);
  flex: none;
}

.tl-msg {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
  word-break: break-word;
}

.tl-pct {
  color: #6ab4ff;
  font-weight: 700;
}

.tl-error {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  font-size: 11.5px;
  color: #ff7a72;
  line-height: 1.5;
  word-break: break-word;
}

.tl-error svg {
  flex: none;
  margin-top: 2px;
}

.tl-progress {
  display: block;
  margin-top: 4px;
}

.tl-detail {
  padding: 0 10px 10px 45px;
  display: flex;
  flex-direction: column;
  gap: 7px;
  animation: fadeUp 0.18s ease both;
}

.tl-detail-loading {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  padding: 4px 0;
}

.tl-detail-error {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 9px;
  border-radius: 9px;
  border: 1px solid rgba(255, 69, 58, 0.32);
  background: rgba(255, 69, 58, 0.08);
  color: #ff9b95;
}

.tl-detail-error > svg {
  flex: none;
  margin-top: 2px;
}

.tde-title {
  font-size: 11.5px;
  font-weight: 700;
  color: #ff7a72;
}

.tde-msg {
  font-size: 11.5px;
  line-height: 1.55;
  word-break: break-word;
}

.tl-detail-stage {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
}

.tl-detail-stage svg {
  flex: none;
  margin-top: 2px;
}

.tl-log-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  color: var(--muted);
  font-weight: 600;
}

.tl-log-head > span:first-child {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.tl-log {
  max-height: 200px;
  overflow: auto;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: #1a1a1c;
  padding: 8px 10px;
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.62;
  color: #a8b3c7;
  white-space: pre-wrap;
  word-break: break-word;
  user-select: text;
}

.tl-log-empty {
  color: var(--faint);
  font-style: italic;
}

.tl-log-line.log-error {
  color: #ff7a72;
}

.tl-log-line.log-warn {
  color: #ffc94d;
}

.tl-log-line.log-ok {
  color: #7be387;
}

.tl-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 5px;
  padding: 22px 16px;
}

.tl-empty-icon {
  width: 42px;
  height: 42px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--muted);
  margin-bottom: 3px;
}

.tl-empty-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text-2);
}

.tl-empty-desc {
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.6;
  max-width: 320px;
}

.dense .tl-row {
  padding: 7px 8px;
}

.dense .tl-detail {
  padding-left: 35px;
}

.dense .tl-log {
  max-height: 170px;
}
</style>
