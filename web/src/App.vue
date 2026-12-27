<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch, type Component } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import ToastHost from '@/components/ToastHost.vue'
import LibraryPage from '@/pages/LibraryPage.vue'
import MixerPage from '@/pages/MixerPage.vue'
import RvcPage from '@/pages/RvcPage.vue'
import SeparatePage from '@/pages/SeparatePage.vue'
import SettingsPage from '@/pages/SettingsPage.vue'
import TrainPage from '@/pages/TrainPage.vue'
import { stopAudition } from '@/lib/audition'
import { depsForModule, engineIssues } from '@/lib/derived'
import { isSupportedAudioFile } from '@/lib/format'
import { dispatchDropFiles, dragActive, queueDropFiles } from '@/lib/importer'
import {
  app,
  bootApp,
  currentPageMeta,
  currentProject,
  models,
  navigate,
  PAGES,
  projects,
  refreshState,
  retryBoot,
  setActiveProject,
  setPageMeta,
  syncPageFromHash,
} from '@/lib/store'
import { toast } from '@/lib/toast'
import type { PageKey, Project } from '@/lib/types'

const PAGE_COMPONENTS: Record<PageKey, Component> = {
  library: LibraryPage,
  separate: SeparatePage,
  rvc: RvcPage,
  train: TrainPage,
  mixer: MixerPage,
  settings: SettingsPage,
}

const meta = computed(() => currentPageMeta())
const pageComp = computed(() => PAGE_COMPONENTS[app.page])
const pageMeta = computed(() => PAGES.find((p) => p.key === app.page) || PAGES[0])

const projectsRef = computed(() => projects.value)
const currentProjectRef = computed(() => currentProject.value)
const modelsCount = computed(() => models.value.length)

/* ------------------------------------------------------------ engine banner */

const issues = computed(() => engineIssues(app.state))
const depsCount = computed(() => app.state?.deps?.length || 0)
const depsMB = computed(() => (app.state?.deps || []).reduce((s, d) => s + (Number(d.size_mb) || 0), 0))
const showBanner = computed(() => app.page !== 'settings' && (issues.value.length > 0 || depsCount.value > 0))
const bannerTitle = computed(() => {
  if (issues.value.length && depsCount.value) return '运行环境尚未完全就绪'
  if (depsCount.value) return `有 ${depsCount.value} 项模型 / 资源待下载`
  return '部分引擎未就绪，相关功能暂不可用'
})
const bannerText = computed(() => {
  const parts: string[] = []
  for (const i of issues.value.slice(0, 3)) {
    parts.push(`${i.label}${i.detail ? `（${i.detail}）` : ''}`)
  }
  if (issues.value.length > 3) parts.push(`等 ${issues.value.length} 项`)
  if (depsCount.value) parts.push(`${depsCount.value} 项依赖待下载${depsMB.value ? `（约 ${Math.round(depsMB.value)} MB）` : ''}`)
  return parts.join('；')
})
const bannerTip = computed(() => {
  const hasDeps = depsCount.value > 0
  const uvrDown = !app.state?.engines?.uvr?.ok
  const rvcDown = !app.state?.engines?.rvc?.ok
  if (hasDeps && (uvrDown || rvcDown)) return '可在设置页一键下载模型资源；引擎本体缺失需按安装说明安装或指定已有路径。'
  if (hasDeps) return '前往设置页一键下载缺失依赖，完成后自动重新检测。'
  return '前往设置页查看各引擎路径与修复建议。'
})

/* ------------------------------------------------------------ nav */

function navRight(key: PageKey): { kind: 'count' | 'step'; text: string } | null {
  if (key === 'library') return { kind: 'count', text: String(projectsRef.value.length) }
  if (key === 'train') return { kind: 'count', text: String(modelsCount.value) }
  const p = PAGES.find((x) => x.key === key)
  if (p?.step && key !== 'settings') return { kind: 'step', text: p.step }
  return null
}

const engineMini = computed(() => {
  const e = app.state?.engines
  const diarDeps = depsForModule(app.state, 'diarization').length
  const diarOk = !!e?.diarization?.ok && diarDeps === 0
  return [
    { key: 'uvr', label: 'UVR 分离', ok: !!e?.uvr?.ok, state: e?.uvr?.ok ? '就绪' : '未就绪' },
    { key: 'rvc', label: 'RVC 音色', ok: !!e?.rvc?.ok, state: e?.rvc?.ok ? '就绪' : '未就绪' },
    { key: 'diar', label: '多人声', ok: diarOk, state: diarOk ? '就绪' : e?.diarization?.ok ? '缺模型' : '未就绪' },
  ]
})

/* ------------------------------------------------------------ topbar actions */

const switching = ref(false)

async function onProjectSelect(e: Event): Promise<void> {
  const el = e.target as HTMLSelectElement
  const id = el.value
  if (!id || id === currentProjectRef.value?.id || switching.value) {
    el.value = currentProjectRef.value?.id || ''
    return
  }
  switching.value = true
  stopAudition()
  try {
    const ok = await setActiveProject(id)
    if (!ok) el.value = currentProjectRef.value?.id || ''
  } finally {
    switching.value = false
  }
}

async function onManualRefresh(): Promise<void> {
  if (app.refreshing) return
  const s = await refreshState({ silent: true })
  if (s) toast.success('已刷新工作区状态')
  else toast.error(`刷新失败：${app.refreshError || '请稍后重试'}`)
}

const reconnecting = ref(false)
const retrying = ref(false)

async function onReconnect(): Promise<void> {
  if (reconnecting.value) return
  reconnecting.value = true
  try {
    await bootApp()
  } finally {
    reconnecting.value = false
  }
}

async function onRetryBoot(): Promise<void> {
  if (retrying.value) return
  retrying.value = true
  try {
    await retryBoot()
  } finally {
    retrying.value = false
  }
}

/* ------------------------------------------------------------ routing */

function onHashChange(): void {
  syncPageFromHash()
}

function bootIfNeeded(): void {
  if (!location.hash) {
    try {
      history.replaceState(null, '', '#/library')
    } catch {
      /* ignore */
    }
  }
  syncPageFromHash()
  setPageMeta(app.page)
}

watch(
  () => app.page,
  (p) => {
    setPageMeta(p)
    stopAudition()
    dragActive.value = false
    try {
      window.scrollTo({ top: 0, behavior: 'auto' })
    } catch {
      /* ignore */
    }
  },
)

/* ------------------------------------------------------------ drag & drop */

let dragDepth = 0

function hasFiles(e: DragEvent): boolean {
  const types = e.dataTransfer?.types
  if (!types) return false
  for (let i = 0; i < types.length; i++) {
    if (types[i] === 'Files') return true
  }
  return false
}

function onDragEnter(e: DragEvent): void {
  if (!hasFiles(e)) return
  e.preventDefault()
  dragDepth++
  dragActive.value = true
}

function onDragOver(e: DragEvent): void {
  if (!hasFiles(e)) return
  e.preventDefault()
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
  if (!dragActive.value) dragActive.value = true
}

function onDragLeave(e: DragEvent): void {
  if (!hasFiles(e)) return
  dragDepth = Math.max(0, dragDepth - 1)
  if (dragDepth === 0) dragActive.value = false
}

function onDrop(e: DragEvent): void {
  const files = Array.from(e.dataTransfer?.files || [])
  if (!files.length && !hasFiles(e)) return
  e.preventDefault()
  dragDepth = 0
  dragActive.value = false
  if (!files.length) return
  const audio = files.filter((f) => isSupportedAudioFile(f.name))
  const skipped = files.length - audio.length
  if (!audio.length) {
    toast.warning('未检测到支持的音频文件', '支持 .ncm / .mp3 / .wav / .flac / .m4a 等常见格式')
    return
  }
  if (skipped > 0) {
    toast.warning(`已忽略 ${skipped} 个不支持的文件`, '支持 .ncm / .mp3 / .wav / .flac / .m4a 等常见格式')
  }
  if (!dispatchDropFiles(audio)) {
    queueDropFiles(audio)
    if (app.page !== 'library') {
      navigate('library')
      toast.info('已切换到素材库，正在导入音频…')
    }
  }
}

function onDragEnd(): void {
  dragDepth = 0
  dragActive.value = false
}

function onWindowBlur(): void {
  dragDepth = 0
  dragActive.value = false
}

/* ------------------------------------------------------------ lifecycle */

onMounted(() => {
  window.addEventListener('hashchange', onHashChange)
  window.addEventListener('dragenter', onDragEnter)
  window.addEventListener('dragover', onDragOver)
  window.addEventListener('dragleave', onDragLeave)
  window.addEventListener('drop', onDrop)
  window.addEventListener('dragend', onDragEnd)
  window.addEventListener('blur', onWindowBlur)
  bootIfNeeded()
  void bootApp()
})

onBeforeUnmount(() => {
  window.removeEventListener('hashchange', onHashChange)
  window.removeEventListener('dragenter', onDragEnter)
  window.removeEventListener('dragover', onDragOver)
  window.removeEventListener('dragleave', onDragLeave)
  window.removeEventListener('drop', onDrop)
  window.removeEventListener('dragend', onDragEnd)
  window.removeEventListener('blur', onWindowBlur)
  stopAudition()
})

function goProjects(p: Project | null): void {
  if (p) {
    void setActiveProject(p.id, { silent: true })
  }
  navigate('library')
}
</script>

<template>
  <div class="app-root">
    <div class="app-bg" aria-hidden="true" />

    <!-- connecting / splash -->
    <div v-if="app.phase === 'connecting'" class="splash">
      <div class="splash-card">
        <div class="splash-logo">
          <AppIcon name="logo" :size="34" :stroke-width="0" />
        </div>
        <div class="splash-brand">MusicCover <span>Studio</span></div>
        <div class="splash-tag">本地 AI 翻唱工作台</div>
        <div class="splash-loading">
          <span class="spinner" />
          <span>正在连接本地引擎，读取工作区状态…</span>
        </div>
        <div class="splash-hint">首次启动需要探测 UVR / RVC 环境，可能需要 10–20 秒，请稍候。</div>
        <div class="splash-steps">
          <span>导入歌曲</span><i />
          <span>分离人声</span><i />
          <span>RVC 换声</span><i />
          <span>混音导出</span>
        </div>
      </div>
    </div>

    <!-- opened in a plain browser (no pywebview) -->
    <div v-else-if="app.phase === 'no-bridge'" class="splash">
      <div class="splash-card no-bridge">
        <div class="splash-logo warn">
          <AppIcon name="alert" :size="32" />
        </div>
        <div class="splash-brand">未连接到桌面应用</div>
        <div class="splash-tag">MusicCover Studio 需要通过桌面端启动（Python 桥接）</div>
        <div class="no-bridge-help">
          <div class="nb-row">
            <span class="nb-num">1</span>
            <div>
              <b>正常使用</b>：在仓库根目录运行 <code class="inline-code">python backend/main.py</code> 启动桌面窗口，本页面会自动连接本地桥接。
            </div>
          </div>
          <div class="nb-row">
            <span class="nb-num">2</span>
            <div>
              <b>界面预览 / 开发调试</b>：在 <code class="inline-code">web/</code> 目录执行 <code class="inline-code">bun run dev</code>，使用 Mock 演示数据在浏览器中查看交互（不会进行真实音频处理）。
            </div>
          </div>
          <div class="nb-row">
            <span class="nb-num">3</span>
            <div>
              <b>刚启动桌面端？</b>桥接可能还在注入，点击下方按钮重试即可。
            </div>
          </div>
        </div>
        <div class="splash-actions">
          <button type="button" class="btn btn-primary btn-lg" :disabled="reconnecting" @click="onReconnect">
            <span v-if="reconnecting" class="spinner" />
            <AppIcon v-else name="refresh" :size="16" />
            {{ reconnecting ? '正在重新连接…' : '重新连接桌面桥接' }}
          </button>
        </div>
      </div>
    </div>

    <!-- ready but state failed -->
    <div v-else-if="!app.state && app.bootError" class="splash">
      <div class="splash-card no-bridge">
        <div class="splash-logo warn">
          <AppIcon name="alert" :size="32" />
        </div>
        <div class="splash-brand">无法读取工作区状态</div>
        <div class="splash-tag">桌面桥接已连接，但读取工作区状态失败</div>
        <div class="boot-error">{{ app.bootError }}</div>
        <div class="no-bridge-help">
          <div class="nb-row">
            <span class="nb-num">1</span>
            <div>确认工作目录可读写，并检查本机是否安装了引擎依赖；可先重试，仍失败请重启应用。</div>
          </div>
          <div class="nb-row">
            <span class="nb-num">2</span>
            <div>启动日志中的错误信息可在终端查看；设置页也会展示引擎与模块检测结果。</div>
          </div>
        </div>
        <div class="splash-actions">
          <button type="button" class="btn btn-primary btn-lg" :disabled="retrying" @click="onRetryBoot">
            <span v-if="retrying" class="spinner" />
            <AppIcon v-else name="refresh" :size="16" />
            {{ retrying ? '正在重试…' : '重试读取' }}
          </button>
        </div>
      </div>
    </div>

    <!-- ready but state not loaded yet -->
    <div v-else-if="!app.state" class="splash">
      <div class="splash-card">
        <div class="splash-logo">
          <AppIcon name="logo" :size="34" :stroke-width="0" />
        </div>
        <div class="splash-brand">MusicCover <span>Studio</span></div>
        <div class="splash-loading"><span class="spinner" /><span>正在读取工作区与引擎状态…</span></div>
        <div class="splash-hint">正在检测 UVR / RVC / 多人声环境，请稍候。</div>
      </div>
    </div>

    <!-- main shell -->
    <div v-else class="app-shell">
      <aside class="sidebar">
        <button type="button" class="brand" aria-label="MusicCover Studio 首页" @click="navigate('library')">
          <span class="brand-mark"><AppIcon name="logo" :size="24" :stroke-width="0" /></span>
          <span class="brand-text">
            <span class="brand-name">MusicCover</span>
            <span class="brand-sub">Studio · 本地翻唱工作台</span>
          </span>
        </button>

        <nav class="nav" aria-label="主导航">
          <div class="nav-label">工作流</div>
          <a
            v-for="p in PAGES"
            :key="p.key"
            class="nav-item"
            :class="{ active: app.page === p.key }"
            :href="`#/${p.key}`"
            :aria-current="app.page === p.key ? 'page' : undefined"
            @click.prevent="navigate(p.key)"
          >
            <span class="nav-icon"><AppIcon :name="p.icon" :size="18" /></span>
            <span>{{ p.label }}</span>
            <template v-if="navRight(p.key)">
              <span v-if="navRight(p.key)?.kind === 'count'" class="nav-count">{{ navRight(p.key)?.text }}</span>
              <span v-else class="nav-step">{{ navRight(p.key)?.text }}</span>
            </template>
          </a>
        </nav>

        <div class="sidebar-spacer" />

        <div class="sidebar-card">
          <div class="sidebar-card-head">
            <span class="sidebar-card-title">运行环境</span>
            <button type="button" class="sidebar-card-link" @click="navigate('settings')">设置</button>
          </div>
          <div class="engine-mini">
            <div v-for="e in engineMini" :key="e.key" class="engine-mini-row">
              <span class="dot" :class="e.ok ? 'dot-ok' : e.key === 'diar' ? 'dot-warn' : 'dot-danger'" />
              <span>{{ e.label }}</span>
              <span class="engine-mini-state">{{ e.state }}</span>
            </div>
          </div>
        </div>

        <div class="sidebar-foot">
          <span class="foot-version">v{{ app.state.version || '0.1.0' }} · 本地处理</span>
          <span v-if="app.mock" class="mock-pill" title="当前为浏览器 Mock 演示，未连接真实 Python 后端">演示模式</span>
        </div>
      </aside>

      <div class="main">
        <header class="topbar">
          <div class="topbar-title">
            <div class="topbar-eyebrow">
              <span class="step-dot" />
              {{ app.page === 'settings' ? 'SETTINGS · 环境与路径' : `WORKFLOW · ${meta.step || '01'} / 06` }}
              <span v-if="app.mock" class="mock-pill" style="margin-left: 2px">Mock 演示</span>
            </div>
            <h1>{{ meta.title }}</h1>
            <div class="topbar-sub">{{ meta.subtitle }}</div>
          </div>

          <div class="topbar-actions">
            <div v-if="app.page !== 'settings'" class="project-switch" :class="{ empty: !currentProjectRef }">
              <span class="ps-icon"><AppIcon name="library" :size="15" /></span>
              <span class="ps-label">当前项目</span>
              <select
                :value="currentProjectRef?.id || ''"
                :disabled="switching || projectsRef.length === 0"
                aria-label="切换当前项目"
                title="切换当前项目（分离台 / RVC 音色 / 混音台会同步切换）"
                @change="onProjectSelect"
              >
                <option v-if="projectsRef.length === 0" value="" disabled>尚未导入项目</option>
                <option v-else-if="!currentProjectRef" value="" disabled>选择当前项目…</option>
                <option v-for="p in projectsRef" :key="p.id" :value="p.id">{{ p.name }}</option>
              </select>
              <span v-if="switching" class="spinner" style="width: 12px; height: 12px" />
            </div>
            <button
              type="button"
              class="icon-btn"
              :disabled="app.refreshing"
              :aria-label="app.refreshing ? '正在刷新工作区状态' : '刷新工作区状态'"
              :title="app.refreshing ? '正在刷新…' : '刷新工作区状态'"
              @click="onManualRefresh"
            >
              <AppIcon name="refresh" :size="16" :class="{ 'btn-spin': app.refreshing }" />
            </button>
          </div>
        </header>

        <!-- global engine / deps banner -->
        <div v-if="showBanner" class="engine-banner" role="status">
          <div class="banner-icon"><AppIcon name="alert" :size="17" /></div>
          <div class="banner-body">
            <div class="banner-title">{{ bannerTitle }}</div>
            <div class="banner-text">{{ bannerText }}。{{ bannerTip }}</div>
          </div>
          <span v-if="depsCount" class="banner-deps">{{ depsCount }} 项依赖待下载</span>
          <button type="button" class="btn btn-sm" @click="navigate('settings')">
            <AppIcon name="settings" :size="13" /> 前往设置
            <AppIcon name="arrowRight" :size="13" />
          </button>
        </div>

        <main class="content" id="main-content">
          <!-- Pages mount synchronously. A Vue <Transition mode="out-in"> relies on rAF to finish the
               leave phase; in an occluded/hidden WKWebView window rAF is paused, which would leave the
               old page stuck and the new page never mounted. The entry animation is CSS-only. -->
          <component :is="pageComp" :key="app.page" />
        </main>
      </div>
    </div>

    <!-- global drag overlay -->
    <Teleport to="body">
      <div v-if="dragActive" class="drop-overlay" aria-hidden="true">
        <div class="drop-panel">
          <div class="drop-icon"><AppIcon name="upload" :size="34" :stroke-width="1.6" /></div>
          <div class="drop-title">松开以导入音频</div>
          <div class="drop-desc">
            支持 <code class="inline-code">.ncm</code>（自动解密）/ mp3 / wav / flac / m4a / aac / ogg 等格式，可一次拖入多个文件
          </div>
          <div class="drop-hint">将自动切换到素材库并开始导入 · 当前页面：{{ pageMeta.label }}</div>
        </div>
      </div>
    </Teleport>

    <ToastHost />
    <ConfirmDialog />
  </div>
</template>

<style scoped>
.app-root {
  position: relative;
  min-height: 100vh;
}

/* ------------------------------------------------------------ splash */

.splash {
  position: relative;
  z-index: 2;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 32px 20px;
}

.splash-card {
  width: min(560px, 100%);
  border-radius: 26px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, rgba(22, 29, 52, 0.86), rgba(10, 14, 26, 0.92));
  box-shadow: 0 40px 100px -32px rgba(0, 0, 0, 0.95), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  padding: 36px 34px 30px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
  animation: fadeUp 0.35s ease both;
}

.splash-card.no-bridge {
  width: min(620px, 100%);
  align-items: stretch;
  text-align: left;
  padding: 32px 32px 26px;
}

.splash-logo {
  width: 68px;
  height: 68px;
  border-radius: 21px;
  display: grid;
  place-items: center;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 24px 52px -18px rgba(124, 108, 255, 0.95), inset 0 1px 0 rgba(255, 255, 255, 0.32);
  margin-bottom: 8px;
}

.splash-logo.warn {
  background: linear-gradient(135deg, #fb7185, #f59e0b);
  box-shadow: 0 24px 52px -18px rgba(251, 113, 133, 0.8), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.splash-brand {
  font-size: 24px;
  font-weight: 760;
  letter-spacing: -0.02em;
  color: #fff;
  line-height: 1.3;
}

.splash-brand span {
  background: var(--accent-grad);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.splash-tag {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.6;
}

.splash-loading {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 16px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-2);
}

.splash-hint {
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.6;
}

.splash-steps {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px dashed var(--border);
  width: 100%;
  font-size: 11px;
  color: var(--faint);
}

.splash-steps i {
  width: 14px;
  height: 1px;
  background: var(--border-strong);
}

.splash-actions {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
  margin-top: 18px;
}

.no-bridge-help {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 16px;
  padding: 13px 14px;
  border-radius: 14px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.42);
}

.nb-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.65;
  text-align: left;
}

.nb-row b {
  color: var(--text);
  font-weight: 700;
}

.nb-num {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--accent-soft);
  border: 1px solid rgba(139, 125, 255, 0.34);
  color: #c4b5fd;
  font-size: 10.5px;
  font-weight: 700;
  display: grid;
  place-items: center;
  flex: none;
  margin-top: 1px;
}

.boot-error {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 11px;
  border: 1px solid rgba(251, 113, 133, 0.34);
  background: rgba(251, 113, 133, 0.08);
  font-size: 12.5px;
  color: #fecdd3;
  line-height: 1.65;
  word-break: break-word;
  text-align: left;
}

.inline-code {
  font-family: var(--mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(139, 125, 255, 0.14);
  color: #c4b5fd;
  border: 1px solid rgba(139, 125, 255, 0.24);
  white-space: nowrap;
}

/* sidebar brand as button */
button.brand {
  background: transparent;
  border: none;
  cursor: pointer;
  text-align: left;
  color: inherit;
  border-radius: 12px;
  padding: 4px 6px;
  margin: -4px -6px 0;
  transition: background 0.16s ease;
}

button.brand:hover {
  background: var(--surface-2);
}

/* drag overlay */
.drop-overlay {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: grid;
  place-items: center;
  padding: 28px;
  background: rgba(5, 8, 16, 0.78);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  animation: fadeIn 0.14s ease both;
}

.drop-panel {
  width: min(560px, 100%);
  border-radius: 26px;
  border: 2px dashed rgba(139, 125, 255, 0.7);
  background: linear-gradient(180deg, rgba(26, 32, 62, 0.92), rgba(12, 17, 32, 0.94));
  box-shadow: 0 40px 100px -30px rgba(0, 0, 0, 0.95), 0 0 0 8px rgba(139, 125, 255, 0.08);
  padding: 36px 28px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
  animation: modalIn 0.2s cubic-bezier(0.22, 0.9, 0.3, 1) both;
}

.drop-icon {
  width: 72px;
  height: 72px;
  border-radius: 22px;
  display: grid;
  place-items: center;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 22px 48px -18px rgba(124, 108, 255, 0.95), inset 0 1px 0 rgba(255, 255, 255, 0.3);
  margin-bottom: 8px;
  animation: pulse-soft 1.8s ease-in-out infinite;
}

.drop-title {
  font-size: 20px;
  font-weight: 740;
  color: #fff;
  letter-spacing: -0.015em;
}

.drop-desc {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.65;
  max-width: 420px;
}

.drop-hint {
  font-size: 11.5px;
  color: var(--faint);
  margin-top: 4px;
}

@media (max-width: 1024px) {
  button.brand:hover {
    background: transparent;
  }
}

@media (max-width: 560px) {
  .splash-card {
    padding: 28px 20px 24px;
  }
  .splash-card.no-bridge {
    padding: 24px 18px 20px;
  }
}
</style>
