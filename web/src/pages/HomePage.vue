<script setup lang="ts">
/** 首页：概览、主行动、最近项目、工具快捷入口、最近任务；首次运行/后端异常时显示引导。 */
import { computed, onMounted } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import { t, tm } from '@/lib/i18n'
import PageHeader from '@/components/PageHeader.vue'
import ProjectCard from '@/components/ProjectCard.vue'
import RuntimeSetupCard from '@/components/RuntimeSetupCard.vue'
import TaskList from '@/components/TaskList.vue'
import { depsForModule, engineIssues } from '@/lib/derived'
import {
  app,
  ephemeralProjects,
  hasBackend,
  isExported,
  models,
  navigateTo,
  needsSetup,
  realProjects,
  retryBackend,
  state,
  TOOL_NAV,
} from '@/lib/store'
import { bumpJobs, jobCenter, openPanel, runningJobCount } from '@/lib/job-center'
import { formatDuration } from '@/lib/format'
import { ref } from 'vue'

const retrying = ref(false)
const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 6) return t('夜深了')
  if (h < 12) return t('早上好')
  if (h < 14) return t('中午好')
  if (h < 18) return t('下午好')
  return t('晚上好')
})

const recent = computed(() => realProjects.value.slice(0, 6))
const projCount = computed(() => realProjects.value.length)
const modelCount = computed(() => models.value.length)
const tempCount = computed(() => ephemeralProjects.value.length)
const runningCount = computed(() => runningJobCount())
const convProjects = computed(() => realProjects.value.filter((p) => (p.stems || []).some((s) => s.kind === 'converted')).length)
const exportedCount = computed(() => realProjects.value.filter((p) => isExported(p.id)).length)

const engineStat = computed(() => {
  const e = state.value.engines
  const diarDeps = depsForModule(state.value, 'diarization').length
  const ok = [!!e?.uvr?.ok, !!e?.rvc?.ok, !!e?.diarization?.ok && diarDeps === 0].filter(Boolean).length
  const issues = engineIssues(state.value).length
  return { ok, total: 3, issues, deps: state.value.deps.length }
})

const toolCards = computed(() =>
  TOOL_NAV.map((tool) => ({
    ...tool,
    meta:
      tool.key === 'separate'
        ? t('临时项目 · 不进入项目列表')
        : tool.key === 'voice'
          ? t('转换任意人声文件为 WAV')
          : tool.key === 'train'
            ? t('多文件上传 · 保存点试听')
            : t('添加音频文件 · 实时混音导出'),
  })),
)

async function onRetryBackend(): Promise<void> {
  if (retrying.value) return
  retrying.value = true
  try {
    await retryBackend()
  } finally {
    retrying.value = false
  }
}

onMounted(() => {
  bumpJobs()
})
void app
void jobCenter
void formatDuration
</script>

<template>
  <div class="page-stack home-page">
    <template v-if="needsSetup">
      <PageHeader :eyebrow="t('WELCOME · 首次启动')" :title="t('欢迎使用 MusicCover Studio')" :desc="t('本地 AI 翻唱工作台：上传原唱 → 分离人声 → 换声 → 混音导出，全部在本机完成。先完成运行环境安装即可开始制作。')" />
      <RuntimeSetupCard variant="onboarding" />
      <section>
        <div class="page-section-head">
          <div class="page-section-title"><AppIcon name="briefcase" :size="16" /> {{ t('安装完成后可以做什么') }}</div>
        </div>
        <div class="tool-grid">
          <button v-for="tool in toolCards" :key="tool.key" type="button" class="tool-card card card-hover" @click="navigateTo('settings')">
            <span class="tool-icon"><AppIcon :name="tool.icon" :size="20" /></span>
            <span class="tool-body">
              <span class="tool-title">{{ tool.label }}</span>
              <span class="tool-desc">{{ tool.desc }}</span>
            </span>
          </button>
        </div>
      </section>
    </template>

    <template v-else-if="!hasBackend">
      <PageHeader :eyebrow="t('BACKEND · 后端连接')" :title="t('本地后端尚未就绪')" :desc="t('桌面桥接已连接，但 Python 后端还没有返回工作区状态。')" />
      <div class="card card-pad boot-error-card">
        <div class="bec-icon"><AppIcon name="alert" :size="24" /></div>
        <div class="bec-body">
          <div class="bec-title">{{ t('无法连接本地 Python 后端') }}</div>
          <div class="bec-msg">{{ app.backendError ? tm(app.backendError) : t('后端未启动或未返回状态') }}</div>
          <div class="bec-hint">
            {{ t('可能原因：Python 运行环境未安装、后端进程启动失败、或运行环境路径不正确。可先重试；若仍失败，请前往设置查看运行环境与安装说明。') }}
          </div>
          <div class="bec-actions">
            <button type="button" class="btn btn-primary" :disabled="retrying" @click="onRetryBackend">
              <span v-if="retrying" class="spinner" />
              <AppIcon v-else name="refresh" :size="15" /> {{ retrying ? t('正在重试…') : t('重试连接后端') }}
            </button>
            <button type="button" class="btn" @click="navigateTo('settings')">
              <AppIcon name="settings" :size="14" /> {{ t('前往设置查看运行环境') }}
            </button>
          </div>
        </div>
      </div>
    </template>

    <template v-else>
      <!-- dashboard header (Logic-style: plain title + primary actions, no gradient hero) -->
      <section class="dash-head">
        <div class="dash-main">
          <div class="eyebrow">{{ t('WORKSPACE · 工作台') }}</div>
          <h1 class="dash-title">{{ t('{greeting}，开始你的下一首翻唱', { greeting }) }}</h1>
          <p class="dash-desc">
            {{ t('从新建项目开始：上传原唱（支持 .ncm 自动解密）→ 分离人声与伴奏 → 挑选音色与保存点换声 → 混音台调平衡并导出 WAV / MP3。') }}
            {{ t('也可以直接使用独立工具快速完成单项处理。') }}
          </p>
          <div class="dash-actions">
            <button type="button" class="btn btn-primary" @click="navigateTo('project-new')">
              <AppIcon name="plus" :size="15" /> {{ t('新建项目') }}
            </button>
            <button type="button" class="btn" @click="navigateTo('tool-separate')">
              <AppIcon name="separate" :size="15" /> {{ t('快速分离') }}
            </button>
            <span class="dash-hint"><AppIcon name="shield" :size="12" /> {{ t('全本地处理 · 音频不上传云端') }}</span>
          </div>
        </div>
      </section>

      <!-- stats -->
      <section class="stat-grid" data-testid="home-stats">
        <button type="button" class="stat-card card card-hover" @click="navigateTo('projects')">
          <span class="stat-icon"><AppIcon name="projects" :size="18" /></span>
          <span class="stat-body">
            <span class="stat-num">{{ projCount }}</span>
            <span class="stat-label">{{ t('项目') }}</span>
            <span class="stat-sub">{{ t('{c} 个已转换 · {e} 个已导出', { c: convProjects, e: exportedCount }) }}</span>
          </span>
        </button>
        <button type="button" class="stat-card card card-hover" @click="navigateTo('tool-train')">
          <span class="stat-icon"><AppIcon name="disc" :size="18" /></span>
          <span class="stat-body">
            <span class="stat-num">{{ modelCount }}</span>
            <span class="stat-label">{{ t('RVC 音色模型') }}</span>
            <span class="stat-sub">{{ t('可在音色转换页试听保存点') }}</span>
          </span>
        </button>
        <button type="button" class="stat-card card card-hover" :class="{ warn: engineStat.issues || engineStat.deps }" @click="navigateTo('settings')">
          <span class="stat-icon"><AppIcon name="cpu" :size="18" /></span>
          <span class="stat-body">
            <span class="stat-num">{{ engineStat.ok }}<small>/{{ engineStat.total }}</small></span>
            <span class="stat-label">{{ t('引擎就绪') }}</span>
            <span class="stat-sub">{{ engineStat.deps ? t('缺 {n} 项依赖', { n: engineStat.deps }) : engineStat.issues ? t('{n} 项待处理', { n: engineStat.issues }) : t('UVR · RVC · 多人声均就绪') }}</span>
          </span>
        </button>
        <button type="button" class="stat-card card card-hover" @click="openPanel">
          <span class="stat-icon"><AppIcon name="list" :size="18" /></span>
          <span class="stat-body">
            <span class="stat-num">{{ runningCount || jobCenter.jobs.length }}</span>
            <span class="stat-label">{{ runningCount ? t('任务运行中') : t('最近任务') }}</span>
            <span class="stat-sub">{{ tempCount ? t('{n} 个临时工具项目', { n: tempCount }) : t('点击查看任务中心') }}</span>
          </span>
        </button>
      </section>

      <!-- recent projects -->
      <section class="home-section" data-testid="home-recent">
        <div class="page-section-head">
          <div class="page-section-title">
            <AppIcon name="projects" :size="17" /> {{ t('最近项目') }}
            <span v-if="recent.length" class="badge badge-neutral">{{ t('{n} 个项目', { n: projCount }) }}</span>
          </div>
          <button type="button" class="link-text" @click="navigateTo('projects')">
            {{ t('全部项目') }} <AppIcon name="arrowRight" :size="13" />
          </button>
        </div>
        <div v-if="recent.length" class="project-grid">
          <ProjectCard v-for="p in recent" :key="p.id" :project="p" :exported="isExported(p.id)" compact @open="navigateTo('project-detail', { id: p.id })" />
        </div>
        <div v-else class="card empty-card">
          <div class="empty">
            <div class="empty-icon"><AppIcon name="library" :size="26" /></div>
            <div class="empty-title">{{ t('还没有项目') }}</div>
            <div class="empty-desc">{{ t('新建项目并上传原唱（.ncm / mp3 / wav / flac 等），即可开始分离、换声与混音导出。也可以先试试独立工具。') }}</div>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary" @click="navigateTo('project-new')">
                <AppIcon name="plus" :size="15" /> {{ t('新建项目') }}
              </button>
              <button type="button" class="btn" @click="navigateTo('tool-separate')">
                <AppIcon name="separate" :size="14" /> {{ t('快速分离') }}
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- tools (full-width, 4 equal cards) -->
      <section class="home-section" data-testid="home-tools">
        <div class="page-section-head">
          <div class="page-section-title"><AppIcon name="briefcase" :size="17" /> {{ t('独立工具') }}</div>
          <span class="page-section-sub">{{ t('不依赖当前项目，随用随走') }}</span>
        </div>
        <div class="tool-grid">
          <button v-for="tool in toolCards" :key="tool.key" type="button" class="tool-card card card-hover" @click="navigateTo(tool.route)">
            <span class="tool-icon"><AppIcon :name="tool.icon" :size="19" /></span>
            <span class="tool-body">
              <span class="tool-title">{{ tool.label }} <AppIcon name="arrowRight" :size="12" class="tool-arrow" /></span>
              <span class="tool-desc">{{ tool.meta }}</span>
            </span>
          </button>
        </div>
      </section>

      <!-- recent tasks (full-width card, no side-by-side column) -->
      <section class="home-section" data-testid="home-tasks">
        <div class="page-section-head">
          <div class="page-section-title"><AppIcon name="history" :size="17" /> {{ t('最近任务') }}</div>
          <button type="button" class="link-text" @click="openPanel">
            {{ t('打开任务中心') }} <AppIcon name="arrowRight" :size="13" />
          </button>
        </div>
        <div class="card card-pad tasks-card">
          <TaskList :limit="5" />
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.home-page {
  gap: 16px;
}

.dash-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  padding: 2px 2px 12px;
  border-bottom: 1px solid var(--border);
}

.dash-main {
  min-width: 0;
  flex: 1;
}

.dash-main .eyebrow {
  margin-bottom: 4px;
}

.dash-title {
  font-size: 24px;
  font-weight: 600;
  letter-spacing: -0.015em;
  line-height: 1.3;
  color: var(--text);
}

.dash-desc {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.6;
  max-width: 720px;
  margin-top: 6px;
}

.dash-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 12px;
}

.dash-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--muted);
  margin-left: 4px;
}

.home-section {
  min-width: 0;
}

/* 4 equal-width, equal-height stat cards (single row, stretch) */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-auto-rows: 1fr;
  align-items: stretch;
  gap: 10px;
}

.stat-card {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 12px;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
  color: inherit;
  height: 100%;
  min-height: 72px;
}

.stat-card.warn {
  border-color: rgba(255, 179, 0, 0.36);
}

.stat-icon {
  width: 30px;
  height: 30px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text-2);
}

.stat-card.warn .stat-icon {
  background: var(--warn-soft);
  border-color: rgba(255, 179, 0, 0.32);
  color: var(--warn);
}

.stat-body {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.stat-num {
  font-family: var(--mono);
  font-size: 20px;
  font-weight: 600;
  color: var(--text);
  line-height: 1.2;
  letter-spacing: -0.01em;
}

.stat-num small {
  font-size: 12px;
  font-weight: 400;
  color: var(--muted);
  margin-left: 1px;
}

.stat-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-2);
  line-height: 1.4;
}

.stat-sub {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* full-width equal-height grid: every row shares the same track height */
.project-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(272px, 1fr));
  grid-auto-rows: 1fr;
  align-items: stretch;
  gap: 10px;
}

.project-grid > * {
  min-width: 0;
}

.project-grid :deep(.pcard) {
  height: 100%;
}

.empty-card {
  padding: 8px;
}

/* full-width 4 equal-width, equal-height tool cards */
.tool-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  grid-auto-rows: 1fr;
  align-items: stretch;
  gap: 10px;
}

.tool-grid > * {
  min-width: 0;
}

.tool-card {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 12px;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
  color: inherit;
  height: 100%;
  min-height: 62px;
}

.tool-icon {
  width: 30px;
  height: 30px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text-2);
}

.tool-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tool-title {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text);
  line-height: 1.4;
}

.tool-arrow {
  color: var(--faint);
}

.tool-card:hover .tool-arrow {
  color: var(--accent);
}

.tool-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}

.tasks-card {
  padding: 10px 12px;
}

.boot-error-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 18px;
}

.bec-icon {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--danger-soft);
  border: 1px solid rgba(255, 69, 58, 0.34);
  color: #ff7a72;
}

.bec-body {
  flex: 1;
  min-width: 0;
}

.bec-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}

.bec-msg {
  margin-top: 5px;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid rgba(255, 69, 58, 0.32);
  background: rgba(255, 69, 58, 0.07);
  font-size: 12px;
  color: #ff9b95;
  line-height: 1.6;
  word-break: break-word;
}

.bec-hint {
  margin-top: 7px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.6;
}

.bec-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 11px;
}

@media (max-width: 1120px) {
  .stat-grid,
  .tool-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .stat-grid,
  .tool-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .dash-title {
    font-size: 20px;
  }
}
</style>
