<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import JobProgress from '@/components/JobProgress.vue'
import { call, callSilent } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import { globalRunningJobs } from '@/lib/derived'
import { humanizeError } from '@/lib/errors'
import {
  formatBytes,
  formatDuration,
  formatTimeAgo,
  isSupportedAudioFile,
  KIND_META,
  projectGradient,
  projectSummary,
  sourceFormatLabel,
} from '@/lib/format'
import {
  dispatchDropFiles,
  fileToBase64,
  pendingDropFiles,
  registerDropHandler,
  takePendingDropFiles,
} from '@/lib/importer'
import { app, currentProject, navigate, projects, refreshState, setActiveProject } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Project, StemKind } from '@/lib/types'

const runner = useTaskRunner({
  task: 'import',
  onDone(job) {
    const result = (job.result || {}) as { project_ids?: string[]; active_project_id?: string }
    const count = Array.isArray(result.project_ids) ? result.project_ids.length : 0
    if (count > 0) {
      toast.success(`导入完成，已新增 ${count} 个项目`, '已自动设为当前项目，可前往分离台开始分离')
    } else {
      toast.info('导入任务已完成，但没有生成项目', '请展开任务日志查看各文件的处理结果')
    }
  },
})

const upload = reactive({
  active: false,
  done: 0,
  total: 0,
  current: '',
})
const failedUploads = ref<Array<{ name: string; error: string }>>([])
const ranOnce = ref(false)
const importing = computed(() => upload.active || runner.isBusy.value)
const uploadPct = computed(() => (upload.total > 0 ? Math.round((upload.done / upload.total) * 100) : 0))
const runningJobs = computed(() => globalRunningJobs(app.state))
const deleteBlocked = computed(() => runningJobs.value.length > 0 || importing.value)
const activeId = computed(() => currentProject.value?.id || null)
const job = computed(() => runner.job.value)

const STEPS = [
  { icon: 'library', title: '导入歌曲', desc: '拖入 .ncm 或常见音频' },
  { icon: 'separate', title: '分离人声', desc: '一键出伴奏与干净人声' },
  { icon: 'rvc', title: '转换音色', desc: '选择模型与保存点换声' },
  { icon: 'mixer', title: '混音导出', desc: '多轨预览后导出 WAV/MP3' },
]

interface Chip {
  label: string
  color: string
  count: number
}

function chipsOf(p: Project): Chip[] {
  const groups: Record<string, { label: string; color: string; count: number }> = {}
  const order: StemKind[] = ['instrumental', 'vocals', 'speaker', 'chorus', 'converted']
  for (const kind of order) {
    const count = (p.stems || []).filter((s) => s.kind === kind).length
    if (!count) continue
    const meta = KIND_META[kind]
    groups[kind] = {
      label: kind === 'speaker' ? `说话人 ×${count}` : kind === 'converted' ? `转换轨 ×${count}` : meta.label,
      color: meta.color,
      count,
    }
  }
  return Object.values(groups)
}

function stateBadge(p: Project): { text: string; cls: string } {
  if (p.state === 'separated') return { text: '已分离', cls: 'badge-ok' }
  return { text: '待分离', cls: 'badge-warn' }
}

function onCardClick(p: Project): void {
  if (p.id !== activeId.value) void onSetActive(p)
}

async function onSetActive(p: Project): Promise<void> {
  if (p.id === activeId.value) return
  await setActiveProject(p.id)
}

async function goSeparate(p: Project): Promise<void> {
  if (p.id !== activeId.value) await setActiveProject(p.id, { silent: true })
  navigate('separate')
}

async function goMixer(p: Project): Promise<void> {
  if (p.id !== activeId.value) await setActiveProject(p.id, { silent: true })
  navigate('mixer')
}

async function goRvc(p: Project): Promise<void> {
  if (p.id !== activeId.value) await setActiveProject(p.id, { silent: true })
  navigate('rvc')
}

async function onDeleteProject(p: Project): Promise<void> {
  if (deleteBlocked.value) {
    toast.warning('有后台任务正在运行，请等待完成后再删除项目')
    return
  }
  const ok = await confirmDialog({
    title: `删除项目《${p.name}》？`,
    message: `将同时删除原曲、分离结果、转换结果和导出文件，且无法恢复。\n\n项目：${p.name}\n${projectSummary(p)} · ${formatDuration(p.source?.duration)}\n原始文件：${p.source?.filename || '未知'}`,
    confirmText: '删除项目',
    danger: true,
  })
  if (!ok) return
  try {
    await call('delete_project', p.id)
    await refreshState({ silent: true, force: true })
    toast.success(`已删除项目「${p.name}」`)
  } catch {
    /* call() already toasted */
  }
}

async function handleFiles(files: File[]): Promise<void> {
  if (importing.value) {
    toast.info('正在导入中，请等待本次导入完成')
    return
  }
  if (!files.length) return
  const supported = files.filter((f) => isSupportedAudioFile(f.name))
  const skipped = files.length - supported.length
  if (!supported.length) {
    toast.warning('未检测到支持的音频文件', '支持 .ncm / .mp3 / .wav / .flac / .m4a 等常见格式')
    return
  }
  if (skipped > 0) {
    toast.warning(`已忽略 ${skipped} 个不支持的文件`, '支持 .ncm / .mp3 / .wav / .flac / .m4a 等常见格式')
  }
  upload.active = true
  upload.done = 0
  upload.total = supported.length
  upload.current = supported[0]?.name || ''
  failedUploads.value = []
  const paths: string[] = []
  const failed: Array<{ name: string; error: string }> = []
  for (let i = 0; i < supported.length; i++) {
    const file = supported[i]
    upload.current = file.name
    try {
      const b64 = await fileToBase64(file)
      const res = await callSilent<{ path?: string }>('save_upload', [file.name, b64], { timeoutMs: 240_000 })
      if (!res || typeof res.path !== 'string' || !res.path) {
        throw new Error('上传后未返回文件路径')
      }
      paths.push(res.path)
    } catch (err) {
      failed.push({ name: file.name, error: humanizeError(err) })
    }
    upload.done = i + 1
  }
  upload.active = false
  upload.current = ''
  failedUploads.value = failed
  if (failed.length) {
    toast.warning(`${failed.length} 个文件上传失败`, failed.map((f) => `${f.name}：${f.error}`).join('；'))
  }
  if (!paths.length) {
    toast.error('文件上传失败，未导入任何歌曲', '可尝试改用「选择文件」直接读取本地路径，或检查文件权限')
    return
  }
  await runner.submit({ paths })
}

async function pickFiles(): Promise<void> {
  if (importing.value) return
  let paths: string[] = []
  try {
    const res = await call<string[]>('pick_files')
    paths = Array.isArray(res) ? res.filter((p) => typeof p === 'string' && p.trim()) : []
  } catch {
    return
  }
  if (!paths.length) return
  failedUploads.value = []
  await runner.submit({ paths })
}

function consumePendingDrops(): void {
  const pending = takePendingDropFiles()
  if (pending.length) void handleFiles(pending)
}

watch(
  () => pendingDropFiles.value.length,
  (len) => {
    if (len > 0) consumePendingDrops()
  },
)

onMounted(() => {
  registerDropHandler((files) => void handleFiles(files))
  consumePendingDrops()
  void runner.resume()
})

onBeforeUnmount(() => {
  registerDropHandler(null)
})
</script>

<template>
  <div class="library-page">
    <!-- Import hero / bar -->
    <section v-if="projects.length === 0" class="hero card">
      <div class="hero-glow" aria-hidden="true" />
      <div class="hero-main">
        <div class="hero-icon">
          <AppIcon name="upload" :size="28" :stroke-width="1.7" />
        </div>
        <div class="hero-copy">
          <div class="eyebrow">START HERE · 第一步</div>
          <h2 class="hero-title">导入一首歌，开始制作你的第一首翻唱</h2>
          <p class="hero-desc">
            把音频文件拖到窗口任意位置，或点击下方按钮选择文件。支持网易云 <code class="inline-code">.ncm</code>
            加密文件自动解密，也支持 mp3 / wav / flac / m4a 等常见格式。
          </p>
          <div class="hero-actions">
            <button type="button" class="btn btn-primary btn-lg" :disabled="importing" @click="pickFiles">
              <span v-if="importing" class="spinner" />
              <AppIcon v-else name="folderOpen" :size="17" />
              {{ importing ? '正在导入…' : '选择文件并导入' }}
            </button>
            <span class="hero-hint"><AppIcon name="info" :size="13" /> 可一次多选；每个文件会生成一个项目</span>
          </div>
          <div class="format-chips" aria-label="支持的格式">
            <span v-for="ext in ['NCM', 'MP3', 'WAV', 'FLAC', 'M4A', 'AAC', 'OGG']" :key="ext" class="format-chip">
              .{{ ext.toLowerCase() }}
            </span>
            <span class="format-note">拖拽上传受浏览器内存限制，超大无损文件建议用「选择文件」</span>
          </div>
        </div>
      </div>
      <div class="hero-steps">
        <div v-for="(s, i) in STEPS" :key="s.title" class="hero-step">
          <div class="step-num">{{ String(i + 1).padStart(2, '0') }}</div>
          <div class="step-icon"><AppIcon :name="s.icon" :size="16" /></div>
          <div class="step-copy">
            <div class="step-title">{{ s.title }}</div>
            <div class="step-desc">{{ s.desc }}</div>
          </div>
          <AppIcon v-if="i < STEPS.length - 1" name="chevronRight" :size="14" class="step-arrow" />
        </div>
      </div>
    </section>

    <section v-else class="import-bar card">
      <div class="import-bar-left">
        <div class="import-bar-icon"><AppIcon name="upload" :size="18" /></div>
        <div class="import-bar-copy">
          <div class="import-bar-title">导入更多歌曲</div>
          <div class="import-bar-desc">
            拖音频到窗口任意位置，或选择文件；支持 <code class="inline-code">.ncm</code> / mp3 / wav / flac / m4a
          </div>
        </div>
      </div>
      <div class="import-bar-actions">
        <button type="button" class="btn btn-primary" :disabled="importing" @click="pickFiles">
          <span v-if="importing" class="spinner" />
          <AppIcon v-else name="plus" :size="15" />
          {{ importing ? '导入中…' : '选择文件导入' }}
        </button>
      </div>
    </section>

    <!-- Upload progress (base64 → save_upload) -->
    <div v-if="upload.active" class="upload-progress card">
      <div class="up-head">
        <div class="row">
          <span class="spinner" />
          <span class="up-title">正在上传 {{ upload.done + 1 }} / {{ upload.total }}</span>
          <span class="up-file">{{ upload.current }}</span>
        </div>
        <span class="up-pct num">{{ uploadPct }}%</span>
      </div>
      <div class="progress"><div class="progress-bar running" :style="{ width: `${Math.max(uploadPct, 4)}%` }" /></div>
      <div class="up-hint">上传完成后会自动开始导入与解析；大文件请耐心等待。</div>
    </div>

    <!-- Import job progress -->
    <JobProgress v-if="job" :job="job" title="导入歌曲" />

    <!-- Failed uploads -->
    <div v-if="failedUploads.length" class="callout danger">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">{{ failedUploads.length }} 个文件未能上传</div>
        <div v-for="f in failedUploads" :key="f.name" class="upload-fail-row">
          <span class="fail-name">{{ f.name }}</span>
          <span class="fail-msg">{{ f.error }}</span>
        </div>
      </div>
      <button type="button" class="icon-btn btn-sm" aria-label="关闭上传失败提示" @click="failedUploads = []">
        <AppIcon name="x" :size="13" />
      </button>
    </div>

    <!-- Project list -->
    <template v-if="projects.length > 0">
      <div class="section-head lib-head">
        <div class="section-title">
          <AppIcon name="library" :size="17" />
          我的项目
          <span class="count">{{ projects.length }}</span>
        </div>
        <div class="lib-head-right">
          <span v-if="runningJobs.length" class="badge badge-info"><span class="spinner" /> {{ runningJobs.length }} 个任务运行中</span>
          <span class="lib-hint">点击卡片即可设为当前项目</span>
        </div>
      </div>

      <div class="project-grid">
        <article
          v-for="p in projects"
          :key="p.id"
          class="project-card card card-hover"
          :class="{ active: p.id === activeId }"
          @click="onCardClick(p)"
        >
          <div class="pc-top">
            <div class="pc-thumb" :style="{ background: projectGradient(p.name) }">
              <AppIcon name="library" :size="22" :stroke-width="1.8" />
            </div>
            <div class="pc-title-wrap">
              <div class="pc-title-row">
                <h3 class="pc-title" :title="p.name">{{ p.name }}</h3>
                <span v-if="p.id === activeId" class="badge badge-accent"><span class="dot dot-ok" />当前项目</span>
              </div>
              <div class="pc-source">
                <span class="fmt-tag">{{ sourceFormatLabel(p) }}</span>
                <span class="pc-filename" :title="p.source?.filename">{{ p.source?.filename || '未知来源' }}</span>
              </div>
            </div>
            <div class="pc-top-right">
              <span class="badge" :class="stateBadge(p).cls">{{ stateBadge(p).text }}</span>
              <button
                type="button"
                class="icon-btn danger btn-sm"
                :disabled="deleteBlocked"
                :title="deleteBlocked ? '任务运行中，暂不能删除' : '删除项目'"
                :aria-label="`删除项目 ${p.name}`"
                @click.stop="onDeleteProject(p)"
              >
                <AppIcon name="trash" :size="13" />
              </button>
            </div>
          </div>

          <div class="pc-meta">
            <span class="pc-meta-item"><AppIcon name="clock" :size="12" /> {{ formatDuration(p.source?.duration) }}</span>
            <span v-if="p.source?.sample_rate" class="pc-meta-item">
              {{ (p.source.sample_rate / 1000).toFixed(1) }} kHz · {{ p.source.channels === 1 ? '单声道' : '立体声' }}
            </span>
            <span v-if="p.source?.size" class="pc-meta-item">{{ formatBytes(p.source.size) }}</span>
            <span class="pc-meta-item pc-time">{{ formatTimeAgo(p.updated_at || p.created_at) }}</span>
          </div>

          <div class="pc-summary">
            <template v-if="chipsOf(p).length">
              <span
                v-for="c in chipsOf(p)"
                :key="c.label"
                class="pc-chip"
                :style="{ color: c.color, background: `${c.color}18`, borderColor: `${c.color}3d` }"
              >
                {{ c.label }}
              </span>
            </template>
            <span v-else class="pc-empty-summary">
              <AppIcon name="info" :size="12" /> 尚未分离，下一步：到分离台拆出伴奏与人声
            </span>
          </div>

          <div class="pc-actions" @click.stop>
            <template v-if="p.state === 'imported'">
              <button type="button" class="btn btn-primary btn-sm" @click="goSeparate(p)">
                <AppIcon name="separate" :size="13" /> 开始分离
              </button>
            </template>
            <template v-else>
              <!-- No converted track yet → RVC is the natural next step; once converted → mixer leads. -->
              <template v-if="(p.stems || []).some((s) => s.kind === 'converted')">
                <button type="button" class="btn btn-primary btn-sm" @click="goMixer(p)">
                  <AppIcon name="mixer" :size="13" /> 去混音台
                </button>
                <button type="button" class="btn btn-sm" @click="goRvc(p)">
                  <AppIcon name="rvc" :size="13" /> 转换音色
                </button>
              </template>
              <template v-else>
                <button type="button" class="btn btn-primary btn-sm" @click="goRvc(p)">
                  <AppIcon name="rvc" :size="13" /> 转换音色
                </button>
                <button type="button" class="btn btn-sm" @click="goMixer(p)">
                  <AppIcon name="mixer" :size="13" /> 去混音台
                </button>
              </template>
              <button type="button" class="btn btn-sm" @click="goSeparate(p)">
                <AppIcon name="refresh" :size="13" /> 重新分离
              </button>
            </template>
            <span class="spacer" />
            <button
              v-if="p.id !== activeId"
              type="button"
              class="btn btn-sm btn-ghost"
              title="设为当前项目"
              @click="onSetActive(p)"
            >
              设为当前
            </button>
          </div>
          <div v-if="p.state === 'separated'" class="pc-next">
            <AppIcon name="sparkles" :size="12" />
            下一步：{{ (p.stems || []).some((s) => s.kind === 'converted') ? '到混音台试听并导出' : '到 RVC 音色换声，或直接去混音台' }}
          </div>
        </article>
      </div>
    </template>

    <EmptyState
      v-else-if="!importing && !job"
      icon="library"
      title="还没有歌曲"
      desc="导入一首歌开始制作你的第一首翻唱吧。也可以直接把音频文件拖到窗口里。"
    />

    <div class="lib-foot">
      <AppIcon name="shield" :size="13" />
      <span>请仅导入你合法拥有的音频；.ncm 解密仅限个人合法获得的文件。所有处理均在本机完成。</span>
    </div>
  </div>
</template>

<style scoped>
.library-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.inline-code {
  font-family: var(--mono);
  font-size: 11.5px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(139, 125, 255, 0.14);
  color: #c4b5fd;
  border: 1px solid rgba(139, 125, 255, 0.24);
}

/* hero */
.hero {
  position: relative;
  overflow: hidden;
  padding: 28px 28px 22px;
}

.hero-glow {
  position: absolute;
  top: -120px;
  right: -80px;
  width: 420px;
  height: 320px;
  background: radial-gradient(closest-side, rgba(139, 125, 255, 0.24), transparent);
  pointer-events: none;
}

.hero-main {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 18px;
}

.hero-icon {
  width: 64px;
  height: 64px;
  border-radius: 19px;
  display: grid;
  place-items: center;
  flex: none;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 20px 44px -18px rgba(124, 108, 255, 0.9), inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

.hero-copy {
  min-width: 0;
  flex: 1;
}

.hero-title {
  font-size: 23px;
  font-weight: 730;
  letter-spacing: -0.02em;
  color: #fff;
  line-height: 1.32;
  margin: 4px 0 8px;
}

.hero-desc {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.7;
  max-width: 640px;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.hero-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
}

.format-chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 16px;
}

.format-chip {
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-2);
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.5);
}

.format-note {
  font-size: 11px;
  color: var(--faint);
  margin-left: 4px;
}

.hero-steps {
  position: relative;
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 22px;
  padding-top: 18px;
  border-top: 1px dashed var(--border);
  flex-wrap: wrap;
}

.hero-step {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.step-num {
  font-family: var(--mono);
  font-size: 10px;
  font-weight: 700;
  color: var(--faint);
}

.step-icon {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: #a5b4fc;
  flex: none;
}

.step-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  line-height: 1.35;
}

.step-desc {
  font-size: 10.5px;
  color: var(--faint);
  white-space: nowrap;
}

.step-arrow {
  color: var(--faint);
  margin: 0 7px 0 9px;
  flex: none;
}

/* import bar */
.import-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  flex-wrap: wrap;
}

.import-bar-left {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}

.import-bar-icon {
  width: 38px;
  height: 38px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  background: var(--accent-soft);
  border: 1px solid rgba(139, 125, 255, 0.3);
  color: #c4b5fd;
  flex: none;
}

.import-bar-title {
  font-size: 13.5px;
  font-weight: 700;
  color: #fff;
  line-height: 1.4;
}

.import-bar-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}

.import-bar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
}

/* upload progress */
.upload-progress {
  padding: 13px 15px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.up-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.up-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.up-file {
  font-size: 12px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 320px;
}

.up-pct {
  font-family: var(--mono);
  font-size: 12.5px;
  font-weight: 700;
  color: #c4b5fd;
}

.up-hint {
  font-size: 11px;
  color: var(--faint);
}

.upload-fail-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11.5px;
  padding: 2px 0;
}

.fail-name {
  color: #fecdd3;
  font-weight: 600;
  word-break: break-all;
}

.fail-msg {
  color: var(--muted);
}

/* list header */
.lib-head {
  margin: 6px 2px 0;
}

.lib-head-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.lib-hint {
  font-size: 11.5px;
  color: var(--faint);
}

/* project grid */
.project-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
}

.project-card {
  padding: 15px 15px 13px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  cursor: pointer;
  overflow: hidden;
}

.project-card::before {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 2px;
  background: var(--accent-grad);
  opacity: 0;
  transition: opacity 0.18s ease;
}

.project-card.active {
  border-color: rgba(139, 125, 255, 0.5);
  background: linear-gradient(180deg, rgba(139, 125, 255, 0.1), rgba(255, 255, 255, 0.02));
  box-shadow: 0 24px 56px -34px rgba(124, 108, 255, 0.85), var(--shadow);
}

.project-card.active::before {
  opacity: 1;
}

.pc-top {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.pc-top-right {
  display: flex;
  align-items: center;
  gap: 5px;
  flex: none;
  margin-left: auto;
}

.pc-thumb {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: 0 12px 26px -14px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.28);
  position: relative;
  overflow: hidden;
}

.pc-thumb::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 80% 10%, rgba(255, 255, 255, 0.36), transparent 55%);
}

.pc-title-wrap {
  flex: 1;
  min-width: 0;
}

.pc-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.pc-title {
  font-size: 15px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.01em;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.pc-source {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 3px;
  min-width: 0;
}

.fmt-tag {
  font-family: var(--mono);
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #c4b5fd;
  background: rgba(139, 125, 255, 0.14);
  border: 1px solid rgba(139, 125, 255, 0.26);
  border-radius: 5px;
  padding: 1px 5px;
  flex: none;
}

.pc-filename {
  font-size: 11.5px;
  color: var(--faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.pc-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 11px;
  font-size: 11.5px;
  color: var(--muted);
}

.pc-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-variant-numeric: tabular-nums;
}

.pc-time {
  margin-left: auto;
  color: var(--faint);
}

.pc-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  min-height: 22px;
}

.pc-chip {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 7px;
  border: 1px solid transparent;
  font-size: 11px;
  font-weight: 650;
  white-space: nowrap;
}

.pc-empty-summary {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
}

.pc-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
  cursor: default;
}

.pc-next {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #a5b4fc;
  line-height: 1.5;
  margin-top: -4px;
}

.lib-foot {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 4px;
  padding: 0 4px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.6;
}

.lib-foot svg {
  flex: none;
  margin-top: 2px;
}

@media (max-width: 820px) {
  .hero {
    padding: 20px;
  }
  .hero-main {
    flex-direction: column;
    gap: 12px;
  }
  .hero-title {
    font-size: 20px;
  }
  .step-arrow {
    display: none;
  }
  .hero-steps {
    gap: 12px;
  }
}

@media (max-width: 560px) {
  .project-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
