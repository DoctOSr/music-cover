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
import { call, callSilent, getProjectCover } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import { t } from '@/lib/i18n'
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
/** v0.2.4: album cover is fetched on demand from `project_cover` (never stored in state/project JSON). */
const coverData = ref<string | null>(null)
let coverReqToken = 0
let lastLoadedId = ''

/** Load the embedded cover only when `source.cover` is present; failures simply hide the cover (no placeholder). */
async function loadCover(): Promise<void> {
  const p = project.value
  const token = ++coverReqToken
  coverData.value = null
  if (!p || !p.source?.cover) return
  const res = await getProjectCover(p.id)
  if (token !== coverReqToken) return
  if (res && res.data_url && res.data_url.startsWith('data:image/')) coverData.value = res.data_url
}

function onCoverError(): void {
  // Broken data URL / decode failure → hide the cover element entirely (no broken image, no placeholder).
  coverData.value = null
}

watch(
  () => [project.value?.id || '', project.value?.source?.cover || ''] as const,
  () => {
    void loadCover()
  },
  { immediate: true },
)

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

const steps = computed(() => [
  { key: 'import' as const, label: t('导入'), summary: t('已完成'), done: true, stage: null as StageKey | null },
  {
    key: 'separate' as const,
    label: t('分离'),
    summary: hasStems.value ? t('{n} 条音轨', { n: stems.value.length }) : t('待分离'),
    done: !!progress.value?.separated,
    stage: 'separate' as StageKey,
  },
  {
    key: 'voice' as const,
    label: t('音色'),
    summary: convertedCount.value ? t('{n} 条转换轨', { n: convertedCount.value }) : vocalCount.value ? t('可转换') : t('需先分离'),
    done: !!progress.value?.voiced,
    stage: 'voice' as StageKey,
    optional: true,
  },
  {
    key: 'mixer' as const,
    label: t('混音'),
    summary: exported.value ? t('已导出') : hasStems.value ? t('待导出') : t('需先分离'),
    done: !!progress.value?.mixed,
    stage: 'mixer' as StageKey,
  },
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
    if (ok === false) toast.warning(t('无法在文件夹中显示'), t('项目目录可能已被移动：{path}', { path: target }))
    else toast.success(t('已在文件夹中显示项目目录'))
  } catch {
    /* call() already toasted */
  } finally {
    revealing.value = false
  }
}

async function onDeleteProject(): Promise<void> {
  if (!project.value || deleting.value) return
  if (runningJobCount() > 0) {
    toast.warning(t('有后台任务正在运行，请等待完成后再删除项目'))
    return
  }
  const p = project.value
  const ok = await confirmDialog({
    title: t('删除项目《{name}》？', { name: p.name }),
    message: t('将同时删除原曲、分离结果、转换结果和项目内导出文件，且无法恢复。\n\n项目：{name}\n{file} · {duration}\n{count} 条音轨 · 更新于 {time}', {
      name: p.name,
      file: p.source?.filename || t('原曲'),
      duration: formatDuration(p.source?.duration),
      count: stems.value.length,
      time: formatTimeAgo(p.updated_at || p.created_at),
    }),
    confirmText: t('删除项目'),
    danger: true,
  })
  if (!ok) return
  deleting.value = true
  try {
    await call('delete_project', p.id)
    await refreshState({ silent: true, force: true })
    toast.success(t('已删除项目「{name}」', { name: p.name }))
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
        <div class="callout-title">{{ t('运行环境尚未就绪') }}</div>
        <div>{{ t('分离、音色转换与混音导出暂不可用。请先到设置页安装/修复运行环境。') }}</div>
        <div style="margin-top: 7px">
          <button type="button" class="btn btn-sm btn-primary" @click="navigateTo('settings')"><AppIcon name="settings" :size="13" /> {{ t('前往设置安装') }}</button>
        </div>
      </div>
    </div>

    <!-- loading -->
    <div v-if="loading && !project" class="card card-pad loading-card">
      <div class="row"><span class="spinner" /><span class="muted">{{ t('正在读取项目信息…') }}</span></div>
    </div>

    <!-- not found -->
    <div v-else-if="!project" class="card card-pad">
      <EmptyState
        icon="folder"
        tone="warn"
        :title="t('项目不存在或已被删除')"
        :desc="t('找不到项目「{id}」。它可能已被删除，或当前工作区不是创建它时的工作区。', { id: projectId || '—' })"
      >
        <button type="button" class="btn btn-primary" @click="navigateTo('projects')">
          <AppIcon name="projects" :size="15" /> {{ t('返回项目列表') }}
        </button>
        <button type="button" class="btn" @click="navigateTo('project-new')">
          <AppIcon name="plus" :size="14" /> {{ t('新建项目') }}
        </button>
      </EmptyState>
    </div>

    <template v-else>
      <!-- project header -->
      <section class="pd-head card">
        <!-- v0.2.4: show the embedded album cover only when it loaded; no cover/failure → no placeholder at all -->
        <div v-if="coverData" class="pd-cover pd-cover-art" :style="{ background: grad }">
          <img class="pd-cover-img" :src="coverData" :alt="t('专辑封面')" data-testid="project-cover" draggable="false" @error="onCoverError" />
          <span class="pd-cover-fmt">{{ sourceFormatLabel(project) }}</span>
        </div>
        <div class="pd-info">
          <div class="pd-title-row">
            <h1 class="pd-name" :title="project.name">{{ project.name }}</h1>
            <span v-if="stageInfo" class="badge" :class="stageInfo.cls">{{ stageInfo.label }}</span>
            <span v-if="project.ephemeral" class="badge badge-warn"><AppIcon name="eraser" :size="11" /> {{ t('临时项目') }}</span>
          </div>
          <div class="pd-meta">
            <span><AppIcon name="fileAudio" :size="12" /> {{ project.source?.filename || t('原曲') }}</span>
            <span><AppIcon name="clock" :size="12" /> {{ formatDuration(project.source?.duration) }}</span>
            <span v-if="project.source?.sample_rate">{{ (project.source.sample_rate / 1000).toFixed(1) }} kHz · {{ project.source.channels === 1 ? t('单声道') : t('立体声') }}</span>
            <span>{{ t('{n} 条音轨', { n: stems.length }) }}</span>
            <span v-if="convertedCount">{{ t('{n} 条转换轨', { n: convertedCount }) }}</span>
            <span :title="project.updated_at">{{ t('更新于 {time}', { time: formatTimeAgo(project.updated_at || project.created_at) }) }}</span>
          </div>
          <div v-if="project.ephemeral" class="pd-ephemeral">
            <AppIcon name="info" :size="12" /> {{ t('这是工具页创建的临时项目（不出现在项目列表）；可在设置页统一清理。') }}
            <button type="button" class="text-link" @click="navigateTo('settings')">{{ t('去清理') }}</button>
          </div>
        </div>
        <div class="pd-actions">
          <button type="button" class="btn btn-sm" :disabled="revealing" :title="t('在文件夹中显示项目目录')" @click="onRevealProject">
            <span v-if="revealing" class="spinner" />
            <AppIcon v-else name="folderOpen" :size="14" /> {{ t('在文件夹中显示') }}
          </button>
          <button type="button" class="btn btn-sm btn-primary" :title="t('进入混音阶段并导出')" @click="goStage('mixer')">
            <AppIcon name="mixer" :size="14" /> {{ t('去混音台') }}
          </button>
          <button type="button" class="btn btn-sm" :title="t('导出混音')" @click="goStage('mixer')">
            <AppIcon name="download" :size="14" /> {{ t('导出') }}
          </button>
          <span class="pd-actions-sep" aria-hidden="true" />
          <button type="button" class="icon-btn danger pd-del-btn" :disabled="deleting" :aria-label="t('删除项目')" :title="t('删除项目')" @click="onDeleteProject">
            <span v-if="deleting" class="spinner" style="width: 12px; height: 12px" />
            <AppIcon v-else name="trash" :size="15" />
          </button>
        </div>

        <!-- phase progress: single clickable stage navigation (v0.2.3 merged; no separate .pd-tabs cards) -->
        <div class="pd-progress" role="navigation" :aria-label="t('制作阶段导航')">
          <button
            v-for="(s, i) in steps"
            :key="s.key"
            type="button"
            class="step"
            :class="{ done: s.done, current: s.stage === stage, clickable: !!s.stage, optional: s.optional }"
            :disabled="!s.stage"
            :data-testid="`stage-step-${s.key}`"
            :aria-current="s.stage === stage ? 'step' : undefined"
            :aria-label="s.stage ? t('{label}阶段：{summary}（点击切换）', { label: s.label, summary: s.summary }) : t('导入阶段：{summary}', { summary: s.summary })"
            :title="s.stage ? t('进入「{label}」阶段（{summary}）', { label: s.label, summary: s.summary }) : t('导入已完成')"
            @click="onStepClick(s.stage)"
          >
            <span class="step-dot">
              <AppIcon v-if="s.done" name="check" :size="11" :stroke-width="2.6" />
              <span v-else class="step-num">{{ i + 1 }}</span>
            </span>
            <span class="step-body">
              <span class="step-label-row">
                <span class="step-label">{{ s.label }}</span>
                <small v-if="s.optional" class="step-opt">{{ t('可选') }}</small>
              </span>
              <span class="step-summary">{{ s.summary }}</span>
            </span>
            <span v-if="i < steps.length - 1" class="step-line" :class="{ done: steps[i + 1].done || s.done }" aria-hidden="true" />
          </button>
        </div>
      </section>

      <!-- stage content -->
      <div class="pd-stage" role="tabpanel" data-testid="stage-content">
        <template v-if="stage === 'separate'">
          <ProjectSeparateStage :key="`sep-${project.id}`" :project="project" />
        </template>

        <template v-else-if="stage === 'voice'">
          <div v-if="!hasStems" class="card card-pad">
            <EmptyState
              icon="separate"
              :title="t('先把这首歌分离成人声和伴奏')"
              :desc="t('音色转换需要项目里的人声轨（vocals / speaker / chorus）。先完成分离，再回来选择源人声与模型。')"
            >
              <button type="button" class="btn btn-primary" @click="goStage('separate')">
                <AppIcon name="separate" :size="15" /> {{ t('去分离阶段') }}
              </button>
            </EmptyState>
          </div>
          <VoiceWorkbench v-else :key="`voice-${project.id}`" mode="project" :project="project" />
        </template>

        <template v-else>
          <div v-if="!hasStems" class="card card-pad">
            <EmptyState
              icon="mixer"
              :title="t('还没有可混合的音轨')"
              :desc="t('混音台需要至少一条音轨（伴奏 / 人声 / 说话人 / 合唱 / 转换轨）。先完成分离，再回来调平衡并导出。')"
            >
              <button type="button" class="btn btn-primary" @click="goStage('separate')">
                <AppIcon name="separate" :size="15" /> {{ t('去分离阶段') }}
              </button>
              <button type="button" class="btn" @click="goStage('voice')">
                <AppIcon name="wand" :size="14" /> {{ t('去音色阶段') }}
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
  width: 84px;
  height: 84px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: none;
  overflow: hidden;
}

/* v0.2.4 embedded album cover: fills the 84×84 rounded box; format badge overlays bottom-right. */
.pd-cover.pd-cover-art {
  background: #1c1c1e;
  /* inset ring instead of a border so the <img> fills the full 84×84 rounded box. */
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.12);
}

.pd-cover-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  user-select: none;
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
  flex: 1 1 260px;
  min-width: 200px;
  max-width: 100%;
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
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
  flex: 0 1 auto;
  max-width: 100%;
  min-width: 0;
}

/* v0.2.4: separate the destructive delete action from the primary group (gap 8 + 1px divider + extra 2px). */
.pd-actions-sep {
  width: 1px;
  height: 18px;
  background: var(--border);
  flex: none;
  margin: 0 2px;
}

.pd-actions .pd-del-btn {
  margin-left: 2px;
  flex: none;
}

/* phase progress: single clickable stage nav (v0.2.3; merged with the old .pd-tabs cards) */
.pd-progress {
  flex-basis: 100%;
  display: flex;
  align-items: center;
  gap: 0;
  margin-top: 4px;
  padding-top: 11px;
  border-top: 1px dashed var(--border);
  flex-wrap: nowrap;
  min-width: 0;
  overflow: hidden;
}

.step {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 7px;
  border: none;
  background: transparent;
  border-radius: 8px;
  color: var(--faint);
  font-family: inherit;
  flex: 0 1 auto;
  min-width: 0;
  cursor: default;
  text-align: left;
  transition: background 0.14s ease;
}

.step.clickable {
  cursor: pointer;
}

.step.clickable:hover {
  background: var(--surface-2);
}

.step.clickable:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

.step.current {
  background: rgba(77, 163, 255, 0.12);
}

.step.current.clickable:hover {
  background: rgba(77, 163, 255, 0.18);
}

.step-dot {
  width: 22px;
  height: 22px;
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
  box-shadow: 0 0 0 2px rgba(77, 163, 255, 0.22);
}

.step-body {
  display: flex;
  flex-direction: column;
  gap: 0;
  min-width: 0;
}

.step-label-row {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  min-width: 0;
}

.step-label {
  font-size: 12px;
  font-weight: 650;
  color: var(--muted);
  white-space: nowrap;
  line-height: 1.35;
}

.step.done .step-label {
  color: var(--text);
}

.step.current .step-label {
  color: #fff;
  font-weight: 700;
}

.step-opt {
  font-size: 10px;
  font-weight: 600;
  color: var(--faint);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 0 3px;
  line-height: 14px;
  flex: none;
}

.step-summary {
  font-size: 10.5px;
  color: var(--faint);
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 118px;
}

.step.done .step-summary {
  color: var(--muted);
}

.step.current .step-summary {
  color: #9ecbff;
}

.step-line {
  width: 34px;
  height: 1.5px;
  margin: 0 6px;
  border-radius: 99px;
  background: rgba(152, 152, 157, 0.2);
  flex: 1 1 18px;
  min-width: 12px;
  max-width: 64px;
}

.step-line.done {
  background: #4da3ff;
  opacity: 0.75;
}

.pd-stage {
  min-width: 0;
}

@media (max-width: 1024px) {
  .pd-head {
    gap: 10px 12px;
  }
  .pd-actions {
    gap: 7px;
  }
  .step {
    padding: 4px 5px;
  }
  .step-line {
    margin: 0 4px;
    min-width: 8px;
  }
  .step-summary {
    max-width: 96px;
  }
}

@media (max-width: 640px) {
  .pd-actions {
    width: 100%;
  }
  .pd-progress {
    gap: 0;
    overflow-x: auto;
  }
  .step-line {
    min-width: 8px;
  }
}
</style>
