<script setup lang="ts">
/**
 * Custom application titlebar (fixed across all pages).
 * - macOS: leaves ~78px for native traffic lights (hiddenInset); shows decorative dots in browser mock.
 * - Windows/Linux: self-drawn minimize / maximize-restore / close calling window_* bridge methods.
 * - Drag region covers the bar; every interactive element is `.no-drag`.
 * - Left: brand + breadcrumbs. Right: 新建项目 (home/projects), task center (badge + popover),
 *   engine status capsule, window controls.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import BrandMark from './BrandMark.vue'
import TaskList from './TaskList.vue'
import { callSilent, isMac as bridgeIsMac } from '@/lib/bridge'
import { routePath } from '@/lib/router'
import { depsForModule, engineIssues } from '@/lib/derived'
import { t } from '@/lib/i18n'
import {
  app,
  deps,
  hasBackend,
  navigate,
  navigateTo,
  needsSetup,
  projectById,
  stageLabel,
  state,
} from '@/lib/store'
import {
  closePanel,
  jobCenter,
  openPanel,
  refreshJobs,
  runningJobCount,
  togglePanel,
} from '@/lib/job-center'
import { toast } from '@/lib/toast'
import type { RouteName } from '@/lib/router'

const isMac = computed(() => bridgeIsMac())
const isMock = computed(() => app.mock)
const runningCount = computed(() => runningJobCount())
const jobsBadge = computed(() => (runningCount.value > 0 ? `${runningCount.value}` : ''))
const hasAnyJobs = computed(() => (jobCenter.jobs || []).length > 0)

/* ------------------------------------------------------------ breadcrumbs */

interface Crumb {
  label: string
  to?: string
  onClick?: () => void
}

const TOOL_LABELS: Record<string, string> = {
  'tool-separate': t('分离台'),
  'tool-voice': t('音色转换'),
  'tool-train': t('人声训练'),
  'tool-mixer': t('混音台'),
}

const crumbs = computed<Crumb[]>(() => {
  const r = app.route
  const go = (name: RouteName) => () => navigateTo(name)
  switch (r.name) {
    case 'home':
      return [{ label: t('工作区'), to: routePath('home') }, { label: t('首页') }]
    case 'projects':
      return [{ label: t('工作区'), to: routePath('home') }, { label: t('项目') }]
    case 'project-new':
      return [{ label: t('项目'), to: routePath('projects') }, { label: t('新建项目') }]
    case 'project-detail': {
      const p = projectById(r.projectId)
      return [
        { label: t('项目'), to: routePath('projects') },
        { label: p?.name || t('项目详情'), to: routePath('project-detail', { id: r.projectId }) },
        { label: stageLabel(r.stage) },
      ]
    }
    case 'tool-separate':
    case 'tool-voice':
    case 'tool-train':
    case 'tool-mixer':
      return [{ label: t('工具'), to: routePath('home') }, { label: TOOL_LABELS[r.name] || t('工具') }]
    case 'settings':
      return [{ label: t('工作区'), to: routePath('home') }, { label: t('设置') }]
    default:
      return [{ label: t('工作区'), to: routePath('home') }, { label: t('页面不存在') }]
  }
})

function onCrumb(c: Crumb): void {
  if (c.onClick) c.onClick()
  else if (c.to) navigate(c.to)
}

/* ------------------------------------------------------------ new project */

const showNewProject = computed(() => app.route.name === 'home' || app.route.name === 'projects')

/* ------------------------------------------------------------ engine capsule */

const capsule = computed<{ cls: 'ok' | 'warn' | 'danger'; text: string; title: string }>(() => {
  if (needsSetup.value) {
    return { cls: 'danger', text: t('环境未就绪'), title: t('未检测到 Python 运行环境，点击前往设置安装/修复') }
  }
  if (!hasBackend.value) {
    return { cls: 'danger', text: t('后端未连接'), title: t('本地后端未就绪，点击前往设置查看') }
  }
  const issues = engineIssues(state.value)
  const depCount = deps.value.length
  const diarMissing = depsForModule(state.value, 'diarization').length
  if (!issues.length && !depCount) {
    return { cls: 'ok', text: t('引擎就绪'), title: t('UVR / RVC / 多人声 / FFmpeg 均已就绪') }
  }
  if (depCount) return { cls: 'warn', text: t('缺 {n} 项依赖', { n: depCount }), title: t('有 {n} 项模型/资源待下载，点击前往设置一键下载', { n: depCount }) }
  if (diarMissing) return { cls: 'warn', text: t('多人声未就绪'), title: t('缺少多人声离线模型，点击前往设置下载') }
  if (issues.length === 1 && issues[0].key === 'diarization') {
    return { cls: 'warn', text: t('多人声不可用'), title: t('{detail}；仍可正常单人声分离，点击前往设置', { detail: issues[0].detail }) }
  }
  return { cls: 'warn', text: t('{n} 项待处理', { n: issues.length }), title: issues.map((i) => t('{label}：{detail}', { label: i.label, detail: i.detail })).join(t('；')) }
})

/* ------------------------------------------------------------ task popover */

function onTaskButton(): void {
  togglePanel()
  if (jobCenter.open) void refreshJobs()
}

function onDocDown(e: MouseEvent): void {
  if (!jobCenter.open) return
  const el = e.target as Element | null
  if (el && el.closest && el.closest('.tc-wrap')) return
  closePanel()
}

function onKeydown(e: KeyboardEvent): void {
  if (e.key === 'Escape' && jobCenter.open) {
    e.preventDefault()
    closePanel()
  }
}

/* ------------------------------------------------------------ window controls */

const maximized = ref(false)
const winBusy = ref(false)

async function initWindowState(): Promise<void> {
  if (isMac.value) return
  try {
    const v = await callSilent<boolean>('window_is_maximized', [], { timeoutMs: 5000 })
    maximized.value = !!v
  } catch {
    /* ignore */
  }
}

async function onMinimize(): Promise<void> {
  if (winBusy.value) return
  winBusy.value = true
  try {
    await callSilent('window_minimize', [], { timeoutMs: 5000 })
  } catch {
    /* ignore */
  } finally {
    winBusy.value = false
  }
}

async function onToggleMaximize(): Promise<void> {
  if (winBusy.value) return
  winBusy.value = true
  try {
    const res = await callSilent<boolean | null>('window_toggle_maximize', [], { timeoutMs: 5000 })
    if (typeof res === 'boolean') {
      maximized.value = res
    } else {
      const v = await callSilent<boolean>('window_is_maximized', [], { timeoutMs: 5000 })
      maximized.value = !!v
    }
  } catch {
    /* ignore */
  } finally {
    winBusy.value = false
  }
}

async function onClose(): Promise<void> {
  if (winBusy.value) return
  winBusy.value = true
  try {
    await callSilent('window_close', [], { timeoutMs: 5000 })
  } catch {
    /* ignore */
  } finally {
    winBusy.value = false
  }
}

function onTitleDblClick(e: MouseEvent): void {
  if (isMac.value) return
  const el = e.target as Element | null
  if (el && el.closest && el.closest('.no-drag')) return
  void onToggleMaximize()
}

onMounted(() => {
  document.addEventListener('mousedown', onDocDown)
  window.addEventListener('keydown', onKeydown)
  void initWindowState()
})

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocDown)
  window.removeEventListener('keydown', onKeydown)
})

defineExpose({ maximized })
void openPanel
void toast
</script>

<template>
  <header class="topbar drag" @dblclick="onTitleDblClick">
    <!-- macOS traffic-light space (native hiddenInset overlays here) -->
    <div v-if="isMac" class="tb-mac-space" aria-hidden="true">
      <template v-if="isMock">
        <span class="fake-light close" />
        <span class="fake-light min" />
        <span class="fake-light max" />
      </template>
    </div>

    <!-- brand -->
    <a class="tb-brand no-drag" href="#/" :aria-label="`MusicCover Studio ${t('首页')}`" @click.prevent="navigateTo('home')">
      <BrandMark :size="28" />
      <span class="tb-brand-text">
        <span class="tb-brand-name">MusicCover</span>
        <span class="tb-brand-sub">Studio</span>
      </span>
    </a>

    <span class="tb-sep" aria-hidden="true" />

    <!-- breadcrumbs -->
    <nav class="tb-crumbs no-drag" :aria-label="t('面包屑')">
      <template v-for="(c, i) in crumbs" :key="i">
        <span v-if="i > 0" class="crumb-sep" aria-hidden="true">/</span>
        <button
          v-if="i < crumbs.length - 1 && (c.to || c.onClick)"
          type="button"
          class="crumb crumb-link"
          @click="onCrumb(c)"
        >
          {{ c.label }}
        </button>
        <span v-else class="crumb" :class="{ current: i === crumbs.length - 1 }" :title="c.label">{{ c.label }}</span>
      </template>
    </nav>

    <div class="tb-spacer" />

    <!-- right cluster -->
    <div class="tb-right no-drag">
      <button
        v-if="showNewProject"
        type="button"
        class="btn btn-primary btn-sm tb-new no-drag"
        :title="t('新建项目（上传原唱）')"
        @click="navigateTo('project-new')"
      >
        <AppIcon name="plus" :size="15" />
        <span class="tb-new-label">{{ t('新建项目') }}</span>
      </button>

      <!-- task center -->
      <div class="tc-wrap no-drag">
        <button
          type="button"
          class="tb-tool tc-btn no-drag"
          :class="{ active: jobCenter.open, 'has-running': runningCount > 0 }"
          :aria-expanded="jobCenter.open"
          aria-haspopup="dialog"
          :aria-label="runningCount ? t('任务中心，{n} 个任务运行中', { n: runningCount }) : t('任务中心')"
          :title="runningCount ? t('{n} 个任务运行中 · 点击查看任务中心', { n: runningCount }) : t('任务中心：最近任务、进度与日志')"
          @click="onTaskButton"
        >
          <AppIcon name="list" :size="17" />
          <span class="tb-tool-label">{{ t('任务') }}</span>
          <span v-if="runningCount > 0" class="tc-badge"><span class="tc-badge-dot" />{{ jobsBadge }}</span>
          <span v-else-if="hasAnyJobs" class="tc-idle-dot" aria-hidden="true" />
        </button>

        <div v-if="jobCenter.open" class="tc-popover" role="dialog" :aria-label="t('任务中心')">
          <div class="tc-pop-head">
            <div class="tc-pop-title">
              <AppIcon name="list" :size="15" /> {{ t('任务中心') }}
              <span v-if="runningCount" class="badge badge-info"><span class="spinner" style="width: 10px; height: 10px" /> {{ t('{n} 个运行中', { n: runningCount }) }}</span>
              <span v-else class="badge badge-neutral">{{ t('空闲') }}</span>
            </div>
            <div class="tc-pop-actions">
              <button type="button" class="icon-btn btn-sm" :title="t('刷新任务列表')" :aria-label="t('刷新任务列表')" @click="refreshJobs">
                <AppIcon name="refresh" :size="13" />
              </button>
              <button type="button" class="icon-btn btn-sm" :title="t('关闭')" :aria-label="t('关闭任务中心')" @click="closePanel">
                <AppIcon name="x" :size="13" />
              </button>
            </div>
          </div>
          <div class="tc-pop-body">
            <TaskList :limit="12" dense />
          </div>
          <div class="tc-pop-foot">
            <AppIcon name="info" :size="12" />
            <span>{{ t('离开页面后任务仍在后台运行；完成后会提示并自动刷新状态。点击任务可展开日志。') }}</span>
          </div>
        </div>
      </div>

      <!-- engine capsule -->
      <button
        type="button"
        class="engine-capsule no-drag"
        :class="capsule.cls"
        :title="capsule.title"
        :aria-label="t('引擎状态：{text}，点击前往设置', { text: capsule.text })"
        @click="navigateTo('settings')"
      >
        <span class="ec-dot" />
        <span class="ec-text">{{ capsule.text }}</span>
      </button>

      <!-- windows / linux self-drawn window controls -->
      <div v-if="!isMac" class="win-controls no-drag" role="group" :aria-label="t('窗口控制')">
        <button type="button" class="win-btn" :aria-label="t('最小化')" :title="t('最小化')" :disabled="winBusy" @click="onMinimize">
          <AppIcon name="minimize" :size="15" />
        </button>
        <button
          type="button"
          class="win-btn"
          :aria-label="maximized ? t('还原窗口') : t('最大化')"
          :title="maximized ? t('还原窗口') : t('最大化')"
          :disabled="winBusy"
          @click="onToggleMaximize"
        >
          <AppIcon :name="maximized ? 'restore' : 'maximize'" :size="13" />
        </button>
        <button type="button" class="win-btn win-close" :aria-label="t('关闭窗口')" :title="t('关闭')" :disabled="winBusy" @click="onClose">
          <AppIcon name="x" :size="15" />
        </button>
      </div>
    </div>
  </header>
</template>

<style scoped>
/* Logic-style control bar: solid #2a2a2d, 1px hairline, compact controls, no blur/glow. */
.topbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 60;
  height: var(--topbar-h);
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px 0 12px;
  background: #2a2a2d;
  border-bottom: 1px solid #3a3a3d;
  user-select: none;
  -webkit-user-select: none;
}

.tb-mac-space {
  width: 78px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  padding-left: 4px;
  -webkit-app-region: no-drag;
}

.fake-light {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  display: inline-block;
}

.fake-light.close {
  background: #ff5f57;
}

.fake-light.min {
  background: #febc2e;
}

.fake-light.max {
  background: #28c840;
}

.tb-brand {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
  border-radius: 6px;
  padding: 3px 5px;
  margin-left: -3px;
  transition: background 0.14s ease;
}

.tb-brand:hover {
  background: #343438;
}

.tb-brand:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.tb-brand-text {
  display: flex;
  align-items: baseline;
  gap: 5px;
  line-height: 1;
}

.tb-brand-name {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text);
  letter-spacing: 0;
}

.tb-brand-sub {
  font-size: 11px;
  font-weight: 400;
  color: var(--muted);
  letter-spacing: 0;
}

.tb-sep {
  width: 1px;
  height: 20px;
  background: #3a3a3d;
  flex: none;
  margin: 0 2px;
}

.tb-crumbs {
  display: flex;
  align-items: center;
  gap: 2px;
  min-width: 0;
  font-size: 12px;
  overflow: hidden;
}

.crumb {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 6px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-family: inherit;
  font-size: 12px;
  font-weight: 400;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 220px;
}

.crumb-link {
  cursor: pointer;
  transition: background 0.14s ease, color 0.14s ease;
}

.crumb-link:hover {
  background: #343438;
  color: var(--text);
}

.crumb.current {
  color: var(--text);
  font-weight: 500;
  max-width: 240px;
}

.crumb-sep {
  color: var(--faint);
  font-size: 11px;
  flex: none;
  padding: 0 1px;
}

.tb-spacer {
  flex: 1;
  min-width: 8px;
  align-self: stretch;
}

.tb-right {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.tb-new {
  height: 28px;
  padding: 0 10px;
  font-size: 12px;
  border-radius: 6px;
  gap: 4px;
}

.tb-tool {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-2);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.14s ease, color 0.14s ease, border-color 0.14s ease;
  -webkit-app-region: no-drag;
}

.tb-tool:hover,
.tb-tool.active {
  background: #3a3a3e;
  border-color: #4a4a4e;
  color: var(--text);
}

.tb-tool:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.tb-tool-label {
  font-size: 12px;
}

.tc-badge {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 99px;
  background: var(--accent);
  color: #0b0f14;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.tc-badge-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #0b0f14;
}

.tc-idle-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--faint);
}

.tc-wrap {
  position: relative;
}

.tc-popover {
  position: absolute;
  top: calc(100% + 8px);
  right: -6px;
  width: min(420px, calc(100vw - 28px));
  max-height: min(72vh, 560px);
  display: flex;
  flex-direction: column;
  border-radius: 10px;
  border: 1px solid #4a4a4e;
  background: #2a2a2d;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.5);
  overflow: hidden;
  animation: popIn 0.14s ease both;
  z-index: 70;
}

@keyframes popIn {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.tc-pop-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px 8px;
  border-bottom: 1px solid #3a3a3d;
}

.tc-pop-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.tc-pop-actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

.tc-pop-body {
  padding: 8px 10px;
  overflow-y: auto;
  flex: 1;
  min-height: 80px;
}

.tc-pop-foot {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  padding: 8px 12px 10px;
  border-top: 1px solid #3a3a3d;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
}

.tc-pop-foot svg {
  flex: none;
  margin-top: 2px;
}

.engine-capsule {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-2);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
  -webkit-app-region: no-drag;
}

.engine-capsule:hover {
  background: #3a3a3e;
  border-color: #4a4a4e;
  color: var(--text);
}

.engine-capsule:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.ec-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
  background: var(--faint);
}

.engine-capsule.ok .ec-dot {
  background: var(--ok);
}

.engine-capsule.warn .ec-dot {
  background: var(--warn);
}

.engine-capsule.danger .ec-dot {
  background: var(--danger);
}

.engine-capsule.ok {
  color: var(--text-2);
}

.engine-capsule.warn {
  color: #ffc94d;
}

.engine-capsule.danger {
  color: #ff8a83;
}

/* window controls (Windows / Linux) */
.win-controls {
  display: flex;
  align-items: center;
  gap: 1px;
  margin-left: 2px;
  padding-left: 6px;
  border-left: 1px solid #3a3a3d;
}

.win-btn {
  width: 32px;
  height: 28px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: var(--text-2);
  display: grid;
  place-items: center;
  cursor: pointer;
  transition: background 0.13s ease, color 0.13s ease;
  -webkit-app-region: no-drag;
}

.win-btn:hover:not(:disabled) {
  background: #3a3a3e;
  color: var(--text);
}

.win-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}

.win-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.win-btn.win-close:hover:not(:disabled) {
  background: #d93a30;
  color: #fff;
}

@media (max-width: 1180px) {
  .tb-brand-sub {
    display: none;
  }
  .tb-new-label {
    display: none;
  }
  .tb-new {
    padding: 0 8px;
  }
  .tb-tool-label {
    display: none;
  }
  .tb-tool {
    padding: 0 7px;
  }
}

@media (max-width: 980px) {
  .crumb {
    max-width: 130px;
  }
  .tb-brand-text {
    display: none;
  }
  .ec-text {
    max-width: 80px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

@media (max-width: 760px) {
  .tb-crumbs {
    display: none;
  }
  .tb-sep {
    display: none;
  }
}
</style>
