<script setup lang="ts">
/**
 * 项目详情：头部（歌曲上下文 + 阶段进度 + 操作）+ 页内阶段标签（分离 / 音色 / 混音）。
 * 三个阶段复用工具核心组件但限定在当前项目：ProjectSeparateStage / VoiceWorkbench(project) / MixWorkbench(project)。
 */
import { computed, onMounted, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import MixWorkbench from '@/components/MixWorkbench.vue'
import ProjectSeparateStage from '@/components/ProjectSeparateStage.vue'
import VoiceWorkbench from '@/components/VoiceWorkbench.vue'
import { stopAudition } from '@/lib/audition'
import { call, callSilent } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import { projectProgress, projectStageInfo } from '@/lib/derived'
import {
  formatDuration,
  formatTimeAgo,
  projectGradient,
  sourceFormatLabel,
  stemAbsPath,
} from '@/lib/format'
import { runningJobCount } from '@/lib/job-center'
import {
  app,
  hasBackend,
  isExported,
  navigateTo,
  needsSetup,
  projectById,
  refreshState,
  scrollMainToTop,
  setStage,
  state,
  type StageKey,
} from '@/lib/store'
import { toast } from '@/lib/toast'
import type { Project } from '@/lib/types'

const projectId = computed(() => app.route.projectId || '')
const project = computed<Project | null>(() => projectById(projectId.value))
const stage = computed<StageKey>(() => app.route.stage || 'separate')
const loading = ref(true)
const deleting = ref(false)
const revealing = ref(false)
let lastLoadedId = ''

async function ensureProject(force = false): Promise<void> {
  const id = projectId.value
  if (!id) {
    loading.value = false
    return
  }
  if (project.value && !force) {
    loading.value = false
    return
  }
  loading.value = true
  try {
    if (hasBackend.value) {
      // State may be stale (e.g. page opened from a notification): try a fresh state, then get_project.
      if (!project.value) {
        const fresh = await refreshState({ silent: true, force: true })
        if (!project.value || !fresh) {
          const p = await callSilent<Project | null>('get_project', [id], { timeoutMs: 12000 }).catch(() => null)
          if (p && typeof p === 'object' && p.id) {
            await refreshState({ silent: true, force: true })
          }
        }
      }
    }
  } finally {
    loading.value = false
  }
}

watch(
  projectId,
  (id) => {
    if (id === lastLoadedId) return
    lastLoadedId = id
    stopAudition()
    void ensureProject(true)
  },
  { immediate: true },
)

watch(
  () => app.route.stage,
  () => {
    stopAudition()
    scrollMainToTop()
  },
)

onMounted(() => {
  if (!lastLoadedId) void ensureProject()
})

const exported = computed(() => isExported(projectId.value))
const stageInfo = computed(() => (project.value ? projectStageInfo(project.value, exported.value) : null))
const progress = computed(() => (project.value ? projectProgress(project.value, exported.value) : null))
const stems = computed(() => project.value?.stems || [])
const hasStems = computed(() => stems.value.length > 0)
const convertedCount = computed(() => stems.value.filter((s) => s.kind === 'converted').length)
const vocalCount = computed(() => stems.value.filter((s) => ['vocals', 'speaker', 'chorus'].includes(s.kind)).length)
const grad = computed(() => projectGradient(project.value?.name || 'x'))

const tabs = computed(() => [
  {
    key: 'separate' as StageKey,
    label: '分离',
    icon: 'separate',
    desc: hasStems.value ? `${stems.value.length} 条音轨` : '待分离',
    done: hasStems.value,
  },
  {
    key: 'voice' as StageKey,
    label: '音色',
    icon: 'wand',
    desc: convertedCount.value ? `${convertedCount.value} 条转换轨` : vocalCount.value ? '可转换' : '需先分离',
    done: convertedCount.value > 0,
  },
  {
    key: 'mixer' as StageKey,
    label: '混音',
    icon: 'mixer',
    desc: exported.value ? '已导出' : hasStems.value ? '待导出' : '需先分离',
    done: exported.value,
  },
])

const steps = computed(() => [
  { key: 'import' as const, label: '导入', done: true, stage: null as StageKey | null },
  { key: 'separate' as const, label: '分离', done: !!progress.value?.separated, stage: 'separate' as StageKey },
  { key: 'voice' as const, label: '音色', done: !!progress.value?.voiced, stage: 'voice' as StageKey, optional: true },
  { key: 'mixer' as const, label: '混音', done: !!progress.value?.mixed, stage: 'mixer' as StageKey },
])

function goStage(s: StageKey): void {
  if (stage.value === s) return
  setStage(s)
}

function onStepClick(s: StageKey | null): void {
  if (s) goStage(s)
}

async function onRevealProject(): Promise<void> {
  if (!project.value || revealing.value) return
  revealing.value = true
  try {
    const target = `${String(state.value.workspace || '').replace(/[\\/]+$/, '')}/projects/${project.value.id}`
    const ok = await call<boolean>('reveal', target)
    if (ok === false) toast.warning('无法在文件夹中显示', '项目目录可能已被移动：' + target)
    else toast.success('已在文件夹中显示项目目录')
  } catch {
    /* call() already toasted */
  } finally {
    revealing.value = false
  }
}

async function onDeleteProject(): Promise<void> {
  if (!project.value || deleting.value) return
  if (runningJobCount() > 0) {
    toast.warning('有后台任务正在运行，请等待完成后再删除项目')
    return
  }
  const p = project.value
  const ok = await confirmDialog({
    title: `删除项目《${p.name}》？`,
    message: `将同时删除原曲、分离结果、转换结果和项目内导出文件，且无法恢复。\n\n项目：${p.name}\n${p.source?.filename || '原曲'} · ${formatDuration(p.source?.duration)}\n${stems.value.length} 条音轨 · 更新于 ${formatTimeAgo(p.updated_at || p.created_at)}`,
    confirmText: '删除项目',
    danger: true,
  })
  if (!ok) return
  deleting.value = true
  try {
    await call('delete_project', p.id)
    await refreshState({ silent: true, force: true })
    toast.success(`已删除项目「${p.name}」`)
    navigateTo('projects')
  } catch {
    /* call() already toasted */
  } finally {
    deleting.value = false
  }
}

function goTraining(): void {
  if (!project.value) return
  navigateTo('tool-train', { query: { from: project.value.id, stems: '' } })
}

function revealStemPath(stem: { id: string; rel?: string | null }): string {
  return project.value ? stemAbsPath(state.value.workspace, project.value.id, stem) : ''
}
void revealStemPath
</script>

<template>
  <div class="page-stack project-detail">
    <!-- backend/setup hints -->
    <div v-if="needsSetup" class="callout warn">
      <AppIcon name="zap" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">运行环境尚未就绪</div>
        <div>分离、音色转换与混音导出暂不可用。请先到设置页安装/修复运行环境。</div>
        <div style="margin-top: 7px">
          <button type="button" class="btn btn-sm btn-primary" @click="navigateTo('settings')"><AppIcon name="settings" :size="13" /> 前往设置安装</button>
        </div>
      </div>
    </div>

    <!-- loading -->
    <div v-if="loading && !project" class="card card-pad loading-card">
      <div class="row"><span class="spinner" /><span class="muted">正在读取项目信息…</span></div>
    </div>

    <!-- not found -->
    <div v-else-if="!project" class="card card-pad">
      <EmptyState
        icon="folder"
        tone="warn"
        title="项目不存在或已被删除"
        :desc="`找不到项目「${projectId || '—'}」。它可能已被删除，或当前工作区不是创建它时的工作区。`"
      >
        <button type="button" class="btn btn-primary" @click="navigateTo('projects')">
          <AppIcon name="projects" :size="15" /> 返回项目列表
        </button>
        <button type="button" class="btn" @click="navigateTo('project-new')">
          <AppIcon name="plus" :size="14" /> 新建项目
        </button>
      </EmptyState>
    </div>

    <template v-else>
      <!-- project header -->
      <section class="pd-head card">
        <div class="pd-cover" :style="{ background: grad }">
          <div class="pd-cover-glow" aria-hidden="true" />
          <AppIcon name="library" :size="30" :stroke-width="1.7" />
          <span class="pd-cover-fmt">{{ sourceFormatLabel(project) }}</span>
        </div>
        <div class="pd-info">
          <div class="pd-title-row">
            <h1 class="pd-name" :title="project.name">{{ project.name }}</h1>
            <span v-if="stageInfo" class="badge" :class="stageInfo.cls">{{ stageInfo.label }}</span>
            <span v-if="project.ephemeral" class="badge badge-warn"><AppIcon name="eraser" :size="11" /> 临时项目</span>
            <span v-if="exported" class="badge badge-info"><AppIcon name="download" :size="11" /> 已导出</span>
          </div>
          <div class="pd-meta">
            <span><AppIcon name="fileAudio" :size="12" /> {{ project.source?.filename || '原曲' }}</span>
            <span><AppIcon name="clock" :size="12" /> {{ formatDuration(project.source?.duration) }}</span>
            <span v-if="project.source?.sample_rate">{{ (project.source.sample_rate / 1000).toFixed(1) }} kHz · {{ project.source.channels === 1 ? '单声道' : '立体声' }}</span>
            <span>{{ stems.length }} 条音轨</span>
            <span v-if="convertedCount">{{ convertedCount }} 条转换轨</span>
            <span :title="project.updated_at">更新于 {{ formatTimeAgo(project.updated_at || project.created_at) }}</span>
          </div>
          <div v-if="project.ephemeral" class="pd-ephemeral">
            <AppIcon name="info" :size="12" /> 这是工具页创建的临时项目（不出现在项目列表）；可在设置页统一清理。
            <button type="button" class="text-link" @click="navigateTo('settings')">去清理</button>
          </div>
        </div>
        <div class="pd-actions">
          <button type="button" class="btn btn-sm" :disabled="revealing" title="在文件夹中显示项目目录" @click="onRevealProject">
            <span v-if="revealing" class="spinner" />
            <AppIcon v-else name="folderOpen" :size="14" /> 在文件夹中显示
          </button>
          <button type="button" class="btn btn-sm btn-primary" title="进入混音阶段并导出" @click="goStage('mixer')">
            <AppIcon name="mixer" :size="14" /> 去混音台
          </button>
          <button type="button" class="btn btn-sm" title="导出混音" @click="goStage('mixer')">
            <AppIcon name="download" :size="14" /> 导出
          </button>
          <button type="button" class="icon-btn danger" :disabled="deleting" aria-label="删除项目" title="删除项目" @click="onDeleteProject">
            <span v-if="deleting" class="spinner" style="width: 12px; height: 12px" />
            <AppIcon v-else name="trash" :size="15" />
          </button>
        </div>

        <!-- phase progress -->
        <div class="pd-progress" aria-label="制作阶段进度">
          <button
            v-for="(s, i) in steps"
            :key="s.key"
            type="button"
            class="step"
            :class="{ done: s.done, current: s.stage === stage, clickable: !!s.stage, optional: s.optional }"
            :disabled="!s.stage"
            :title="s.stage ? `进入「${s.label}」阶段` : '导入已完成'"
            @click="onStepClick(s.stage)"
          >
            <span class="step-dot">
              <AppIcon v-if="s.done" name="check" :size="11" :stroke-width="2.6" />
              <span v-else class="step-num">{{ i + 1 }}</span>
            </span>
            <span class="step-label">{{ s.label }}<small v-if="s.optional">可选</small></span>
            <span v-if="i < steps.length - 1" class="step-line" :class="{ done: steps[i + 1].done || s.done }" aria-hidden="true" />
          </button>
        </div>
      </section>

      <!-- stage tabs -->
      <div class="pd-tabs" role="tablist" aria-label="项目阶段">
        <button
          v-for="t in tabs"
          :key="t.key"
          type="button"
          role="tab"
          class="pd-tab"
          :class="{ active: stage === t.key, done: t.done }"
          :aria-selected="stage === t.key"
          :title="`${t.label}阶段 · ${t.desc}`"
          @click="goStage(t.key)"
        >
          <span class="pt-icon"><AppIcon :name="t.icon" :size="16" /></span>
          <span class="pt-body">
            <span class="pt-label">{{ t.label }}</span>
            <span class="pt-desc">{{ t.desc }}</span>
          </span>
          <span class="pt-state" :class="{ done: t.done }">
            <AppIcon v-if="t.done" name="check" :size="12" :stroke-width="2.5" />
            <span v-else class="pt-dot" />
          </span>
        </button>
      </div>

      <!-- stage content -->
      <div class="pd-stage" role="tabpanel">
        <template v-if="stage === 'separate'">
          <ProjectSeparateStage :key="`sep-${project.id}`" :project="project" />
        </template>

        <template v-else-if="stage === 'voice'">
          <div v-if="!hasStems" class="card card-pad">
            <EmptyState
              icon="separate"
              title="先把这首歌分离成人声和伴奏"
              desc="音色转换需要项目里的人声轨（vocals / speaker / chorus）。先完成分离，再回来选择源人声与模型。"
            >
              <button type="button" class="btn btn-primary" @click="goStage('separate')">
                <AppIcon name="separate" :size="15" /> 去分离阶段
              </button>
            </EmptyState>
          </div>
          <VoiceWorkbench v-else :key="`voice-${project.id}`" mode="project" :project="project" />
        </template>

        <template v-else>
          <div v-if="!hasStems" class="card card-pad">
            <EmptyState
              icon="mixer"
              title="还没有可混合的音轨"
              desc="混音台需要至少一条音轨（伴奏 / 人声 / 说话人 / 合唱 / 转换轨）。先完成分离，再回来调平衡并导出。"
            >
              <button type="button" class="btn btn-primary" @click="goStage('separate')">
                <AppIcon name="separate" :size="15" /> 去分离阶段
              </button>
              <button type="button" class="btn" @click="goStage('voice')">
                <AppIcon name="wand" :size="14" /> 去音色阶段
              </button>
            </EmptyState>
          </div>
          <MixWorkbench v-else :key="`mix-${project.id}`" mode="project" :project="project" :project-id="project.id" :context-key="project.id" />
        </template>
      </div>
    </template>
  </div>
</template>

<style scoped>
.loading-card {
  padding: 24px;
}

/* header */
.pd-head {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  padding: 15px 16px 12px;
  position: relative;
  overflow: hidden;
}

.pd-cover {
  position: relative;
  width: 76px;
  height: 76px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: none;
  overflow: hidden;
}

.pd-cover-glow {
  position: absolute;
  inset: 0;
  background: transparent;
}

.pd-cover > svg {
  position: relative;
}

.pd-cover-fmt {
  position: absolute;
  right: 6px;
  bottom: 6px;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #fff;
  background: rgba(0, 0, 0, 0.48);
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: 5px;
  padding: 1px 4px;
}

.pd-info {
  flex: 1;
  min-width: 220px;
}

.pd-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.pd-name {
  font-size: 21px;
  font-weight: 740;
  color: #fff;
  letter-spacing: -0.02em;
  line-height: 1.3;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.pd-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 3px 12px;
  margin-top: 5px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.pd-meta > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.pd-ephemeral {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  margin-top: 5px;
  font-size: 11px;
  color: #ffc94d;
  line-height: 1.5;
}

.pd-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  flex: none;
}

/* phase progress */
.pd-progress {
  flex-basis: 100%;
  display: flex;
  align-items: center;
  gap: 0;
  margin-top: 4px;
  padding-top: 11px;
  border-top: 1px dashed var(--border);
  overflow-x: auto;
}

.step {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 5px;
  border: none;
  background: transparent;
  border-radius: 8px;
  color: var(--faint);
  font-family: inherit;
  flex: none;
  cursor: default;
}

.step.clickable {
  cursor: pointer;
}

.step.clickable:hover {
  background: var(--surface-2);
}

.step.clickable:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.step-dot {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  border: 1.5px solid rgba(152, 152, 157, 0.32);
  background: #1c1c1e;
  color: var(--faint);
  font-size: 11px;
  font-weight: 700;
  flex: none;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
}

.step.done .step-dot {
  border-color: transparent;
  background: #4da3ff;
  color: #fff;
  box-shadow: none;
}

.step.current .step-dot {
  border-color: #6ab4ff;
  box-shadow: none;
}

.step-label {
  font-size: 11.5px;
  font-weight: 650;
  color: var(--muted);
  white-space: nowrap;
}

.step.done .step-label {
  color: var(--text);
}

.step.current .step-label {
  color: #fff;
  font-weight: 700;
}

.step-label small {
  font-size: 11px;
  font-weight: 600;
  color: var(--faint);
  margin-left: 3px;
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 0 3px;
}

.step-line {
  width: 34px;
  height: 1.5px;
  margin: 0 7px;
  border-radius: 99px;
  background: rgba(152, 152, 157, 0.2);
  flex: 1;
  min-width: 16px;
  max-width: 60px;
}

.step-line.done {
  background: #4da3ff;
  opacity: 0.75;
}

/* stage tabs */
.pd-tabs {
  display: flex;
  align-items: stretch;
  gap: 8px;
  flex-wrap: wrap;
}

.pd-tab {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: 1;
  min-width: 170px;
  padding: 9px 11px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  color: var(--muted);
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
}

.pd-tab:hover {
  border-color: var(--border-strong);
  background: #2a2a2d;
}

.pd-tab:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.pd-tab.active {
  border-color: rgba(77, 163, 255, 0.56);
  background: #2f3034;
  box-shadow: none;
  color: #fff;
}

.pt-icon {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--muted);
}

.pd-tab.active .pt-icon {
  background: var(--accent-soft);
  border-color: rgba(77, 163, 255, 0.4);
  color: #9ecbff;
}

.pt-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.pt-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
  line-height: 1.4;
}

.pd-tab.active .pt-label {
  color: #fff;
}

.pt-desc {
  font-size: 11px;
  color: var(--faint);
  line-height: 1.45;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pt-state {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  flex: none;
  border: 1px solid var(--border);
  color: var(--faint);
}

.pt-state.done {
  border-color: transparent;
  background: var(--ok-soft);
  color: #7be387;
}

.pt-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgba(152, 152, 157, 0.5);
}

.pd-stage {
  min-width: 0;
}

@media (max-width: 1024px) {
  .pd-tab {
    min-width: 140px;
  }
}

@media (max-width: 640px) {
  .pd-actions {
    width: 100%;
  }
  .pd-tab {
    flex: 1 1 100%;
  }
  .pd-progress {
    gap: 0;
  }
  .step-line {
    min-width: 8px;
  }
}
</style>
