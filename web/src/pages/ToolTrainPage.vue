<script setup lang="ts">
/**
 * 独立工具 · 人声训练：多文件上传（train files）+ 可选从项目添加人声（?from=&stems= 预载入）
 * → 一键训练 → 进度/日志/自动刷新 → 模型库（保存点试听 / 生成试听 / 设为当前 / 删除 / 导入模型）。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import BottomActionBar from '@/components/BottomActionBar.vue'
import DropZone from '@/components/DropZone.vue'
import JobProgress from '@/components/JobProgress.vue'
import ModelLibrary from '@/components/ModelLibrary.vue'
import PageHeader from '@/components/PageHeader.vue'
import SubTabs from '@/components/SubTabs.vue'
import {
  fileAuditionKey,
  isAuditionLoading,
  isAuditionPaused,
  isAuditionPlaying,
  stemAuditionKey,
  stopAudition,
  toggleFileAudition,
  toggleStemAudition,
} from '@/lib/audition'
import { call } from '@/lib/bridge'
import { t, tm } from '@/lib/i18n'
import { F0_OPTIONS, f0Ready, rvcStatus, vocalStems } from '@/lib/derived'
import { cleanDisplayName, fileNameOf, formatDuration, kindMeta } from '@/lib/format'
import {
  app,
  hasBackend,
  models,
  navigateTo,
  needsSetup,
  projectById,
  state,
} from '@/lib/store'
import { toast } from '@/lib/toast'
import { useFileIntake } from '@/lib/uploader'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Model, Project, Stem } from '@/lib/types'

const intake = useFileIntake({ multiple: true })
const fromProjectId = computed(() => (typeof app.route.query.from === 'string' ? app.route.query.from : ''))
const fromProject = computed(() => (fromProjectId.value ? projectById(fromProjectId.value) : null))

/* ------------------------------------------------------------ sources: files + project stems */

const files = ref<Array<{ path: string; name: string }>>([])
const selectedStems = ref<string[]>([]) // `${projectId}:${stemId}`
const pickerOpen = ref(false)
const alive = ref(true)

interface SourceItem {
  key: string
  projectId: string
  projectName: string
  ephemeral: boolean
  stem: Stem
}

const allVocalSources = computed<SourceItem[]>(() =>
  state.value.projects
    .flatMap((p: Project) =>
      vocalStems(p).map((stem) => ({
        key: `${p.id}:${stem.id}`,
        projectId: p.id,
        projectName: p.name,
        ephemeral: !!p.ephemeral,
        stem,
      })),
    )
    .sort((a, b) => {
      if (a.ephemeral !== b.ephemeral) return a.ephemeral ? 1 : -1
      return 0
    }),
)

const selectedSourceItems = computed(() => allVocalSources.value.filter((s) => selectedStems.value.includes(s.key)))
const selectedSet = computed(() => new Set(selectedStems.value))

const knownDuration = computed(() => selectedSourceItems.value.reduce((sum, s) => sum + (s.stem.duration || 0), 0))
const selectedCount = computed(() => files.value.length + selectedSourceItems.value.length)
const durationHint = computed<{ text: string; tone: 'ok' | 'warn' | 'info' }>(() => {
  if (!selectedCount.value) return { text: t('尚未选择训练素材'), tone: 'info' }
  const parts: string[] = []
  if (files.value.length) parts.push(t('上传文件 {n} 个', { n: files.value.length }))
  if (selectedSourceItems.value.length) {
    parts.push(t('项目人声 {n} 条（{dur}）', { n: selectedSourceItems.value.length, dur: formatDuration(knownDuration.value) }))
  }
  const partsText = parts.join(' + ')
  if (!selectedSourceItems.value.length) return { text: t('已选 {parts}：建议 10–30 分钟、尽量无伴奏/无混响的单人演唱素材', { parts: partsText }), tone: 'info' }
  const d = knownDuration.value
  if (d < 180) return { text: t('已选 {parts}：项目人声偏少（不足 3 分钟），仅建议试跑', { parts: partsText }), tone: 'warn' }
  if (d < 600) return { text: t('已选 {parts}：可试训，建议补充到 10–30 分钟', { parts: partsText }), tone: 'info' }
  if (d <= 1800) return { text: t('已选 {parts}：推荐范围（10–30 分钟）', { parts: partsText }), tone: 'ok' }
  if (d <= 3600) return { text: t('已选 {parts}：素材充足，训练时间会相应变长', { parts: partsText }), tone: 'ok' }
  return { text: t('已选 {parts}：超过 60 分钟，训练更久且收益递减', { parts: partsText }), tone: 'warn' }
})

function addFiles(paths: string[]): void {
  const existing = new Set(files.value.map((f) => f.path))
  const added: Array<{ path: string; name: string }> = []
  for (const p of paths) {
    if (existing.has(p)) continue
    existing.add(p)
    added.push({ path: p, name: cleanDisplayName(fileNameOf(p)) || fileNameOf(p) })
  }
  if (!added.length) return
  files.value = [...files.value, ...added]
}

async function onPickFiles(): Promise<void> {
  if (training.value || intake.uploading.value) return
  const paths = await intake.pickPaths()
  addFiles(paths)
}
async function onDropFiles(dropped: File[]): Promise<void> {
  if (training.value || intake.uploading.value) return
  const paths = await intake.uploadFiles(dropped)
  addFiles(paths)
}
function removeFile(path: string): void {
  if (training.value) return
  if (fileAuditionKey(path) === auditionKey.value) stopAudition()
  files.value = files.value.filter((f) => f.path !== path)
}

function toggleStem(item: SourceItem): void {
  if (training.value) return
  if (selectedSet.value.has(item.key)) selectedStems.value = selectedStems.value.filter((k) => k !== item.key)
  else selectedStems.value = [...selectedStems.value, item.key]
}
function removeStem(key: string): void {
  if (training.value) return
  if (stemAuditionKey(...(key.split(':') as [string, string])) === auditionKey.value) stopAudition()
  selectedStems.value = selectedStems.value.filter((k) => k !== key)
}

function selectAllProjectStems(): void {
  if (training.value) return
  selectedStems.value = allVocalSources.value.map((s) => s.key)
}
function clearAll(): void {
  if (training.value) return
  stopAudition()
  files.value = []
  selectedStems.value = []
}

/* ------------------------------------------------------------ audition helpers */

const auditionKey = ref<string | null>(null)
function currentKey(): string | null {
  return auditionKey.value
}
function toggleFile(path: string, name: string): void {
  const k = fileAuditionKey(path)
  auditionKey.value = k
  void toggleFileAudition(path, name)
}
function toggleStemSource(item: SourceItem): void {
  const k = stemAuditionKey(item.projectId, item.stem.id)
  auditionKey.value = k
  void toggleStemAudition(item.projectId, item.stem.id, `${item.projectName} · ${item.stem.label}`)
}
function isPlayingKey(k: string): boolean {
  return isAuditionPlaying(k)
}
function isLoadingKey(k: string): boolean {
  return isAuditionLoading(k)
}
function isPausedKey(k: string): boolean {
  return isAuditionPaused(k)
}

/* ------------------------------------------------------------ form */

function defaultModelName(): string {
  const d = new Date()
  const base = `${t('我的音色')} ${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  const used = new Set(models.value.flatMap((m) => [m.id, m.name]))
  if (!used.has(base)) return base
  for (let i = 2; i < 100; i++) {
    const cand = `${base} ${i}`
    if (!used.has(cand)) return cand
  }
  return `${base} ${Date.now() % 1000}`
}

const form = reactive({
  name: '',
  epochs: 60,
  batch_size: 4,
  save_every_epoch: 10,
  sample_rate: 40000,
  f0_method: 'rmvpe',
  previewKey: '',
})
const INVALID_NAME = /[\\/:*?"<>|]/

const nameError = computed(() => {
  const name = form.name.trim()
  if (!name) return t('请填写模型名称')
  if (name.length > 40) return t('名称过长（最多 40 个字符）')
  if (INVALID_NAME.test(name)) return t('名称不能包含 / \\ : * ? " < > | 等字符')
  if (name.startsWith('.') || name.endsWith('.') || name.endsWith(' ')) return t('名称不能以点开头/结尾，也不能以空格结尾')
  if (models.value.some((m) => m.id === name || m.name === name)) return t('已存在同名模型，请换一个名称')
  return ''
})
const epochsError = computed(() => {
  const v = Number(form.epochs)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 10000) return t('训练轮数需为 1–10000 的整数')
  return ''
})
const batchError = computed(() => {
  const v = Number(form.batch_size)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 50) return t('批大小需为 1–50 的整数')
  return ''
})
const saveEveryError = computed(() => {
  const v = Number(form.save_every_epoch)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 100) return t('保存间隔需为 1–100 的整数')
  if (!epochsError.value && v > Number(form.epochs)) return t('保存间隔不能大于训练轮数')
  return ''
})
const estimatedCheckpoints = computed(() => {
  const e = Number(form.epochs)
  const s = Number(form.save_every_epoch)
  if (!Number.isFinite(e) || !Number.isFinite(s) || e < 1 || s < 1) return 0
  return Math.max(1, Math.ceil(e / s))
})

const trainingEpochs = ref(60)
const trainingName = ref('')
const highlightModelId = ref('')
const modelsRef = ref<HTMLElement | null>(null)
const attemptSubmit = ref(false)

/* ------------------------------------------------------------ sub-tabs (训练设置 | 模型与保存点) */

type TabKey = 'settings' | 'models'
const tab = ref<TabKey>('settings')
const tabs = computed(() => [
  { key: 'settings', label: t('训练设置'), icon: 'sliders' },
  { key: 'models', label: t('模型与保存点'), icon: 'disc', count: models.value.length },
])

function scrollMainTop(): void {
  const el = document.getElementById('app-main')
  if (el) el.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior })
}

function setTab(key: string): void {
  const k = key === 'models' ? 'models' : 'settings'
  if (tab.value === k) return
  tab.value = k
  scrollMainTop()
}

const trainRunner = useTaskRunner({
  task: 'train',
  autoRefreshMs: 4000,
  onDone(job) {
    const res = (job.result || {}) as { model_id?: string }
    const modelId = typeof res.model_id === 'string' ? res.model_id : ''
    highlightModelId.value = modelId
    const name = trainingName.value || modelId || t('新模型')
    if (form.name.trim() === name) form.name = defaultModelName()
    toast.success(t('训练完成，模型「{name}」已就绪', { name }), t('已为保存点生成试听；可在「模型与保存点 · 模型库」逐个试听并设为当前，然后去转换音色'))
    setTab('models')
    void nextTick(() => scrollMainTop())
  },
})

const trainJob = computed(() => trainRunner.job.value)
const training = computed(() => trainRunner.isBusy.value)
const uploading = computed(() => intake.uploading.value || intake.upload.active)
const busy = computed(() => training.value || uploading.value)

// A newly imported / externally refreshed model should be visible immediately: when the model count grows
// while we are idle (e.g. import_model submitted from another entry point), reveal the 模型与保存点 tab.
watch(
  () => models.value.length,
  (n, prev) => {
    if (n > prev && !training.value) setTab('models')
  },
)

const trainEpochInfo = computed(() => {
  const j = trainJob.value
  if (!j) return { current: 0, total: trainingEpochs.value, text: '' }
  let total = trainingEpochs.value
  const m = /(\d+)\s*\/\s*(\d+)/.exec(`${j.stage || ''} ${j.message || ''}`)
  if (m && Number(m[2]) > 0) total = Number(m[2])
  if (j.status === 'done') return { current: total, total, text: t('第 {cur} / {total} 轮', { cur: total, total }) }
  if (j.status === 'error') return { current: 0, total, text: '' }
  const cur = Math.min(total, Math.max(0, Math.round(((j.progress || 0) / 100) * total)))
  return { current: cur, total, text: t('第 {cur} / {total} 轮', { cur, total }) }
})

const rvcReadiness = computed(() => rvcStatus(state.value, { purpose: 'train', f0: form.f0_method }))
const blockers = computed(() => rvcReadiness.value.blockers)

const sourcesError = computed(() => (selectedCount.value ? '' : t('请至少上传一个人声文件，或从项目添加一条人声素材')))
const formError = computed(() => sourcesError.value || nameError.value || epochsError.value || saveEveryError.value || batchError.value || blockers.value[0] || '')
const blockReason = computed(() => {
  if (needsSetup.value) return t('运行环境尚未就绪，请先到设置页安装/修复')
  if (!hasBackend.value) return t('本地后端未就绪')
  if (training.value) return t('训练任务进行中，请等待完成')
  if (uploading.value) return t('文件上传中，请稍候')
  if (blockers.value.length) return tm(blockers.value[0])
  if (!selectedCount.value) return t('请至少上传一个人声文件，或从项目添加一条人声素材')
  if (nameError.value) return nameError.value
  if (epochsError.value) return epochsError.value
  if (saveEveryError.value) return saveEveryError.value
  if (batchError.value) return batchError.value
  return ''
})
const canStart = computed(() => !blockReason.value)
const startLabel = computed(() => {
  if (training.value) return t('训练中… {cur} / {total} 轮', { cur: trainEpochInfo.value.current, total: trainEpochInfo.value.total })
  return t('一键训练 · {n} 轮', { n: Number(form.epochs) || 0 })
})

watch(
  () => f0Ready(state.value, form.f0_method),
  (ok) => {
    if (ok) return
    const first = F0_OPTIONS.find((o) => f0Ready(state.value, o.value))
    if (first && form.f0_method !== first.value) form.f0_method = first.value
  },
  { immediate: true },
)

watch(
  () => selectedStems.value.join('|'),
  () => {
    if (form.previewKey && !selectedSet.value.has(form.previewKey)) form.previewKey = ''
  },
)

watch(
  () => allVocalSources.value.map((s) => s.key).join('|'),
  () => {
    const avail = new Set(allVocalSources.value.map((s) => s.key))
    const kept = selectedStems.value.filter((k) => avail.has(k))
    if (kept.length !== selectedStems.value.length) selectedStems.value = kept
  },
)

let lastPreloadKey = ''
function preloadFromQuery(): void {
  const from = fromProjectId.value
  if (!from) return
  const p = projectById(from)
  if (!p) return
  const vocals = vocalStems(p)
  if (!vocals.length) return
  const wantRaw = typeof app.route.query.stems === 'string' ? app.route.query.stems : ''
  // Key includes project stems + all vocal source ids so the preload runs once state has loaded (and on query change),
  // but never re-adds stems the user removed during the same visit.
  const key = `${p.id}|${wantRaw}|${p.stems.map((x) => x.id).join(',')}|${allVocalSources.value.length}`
  if (key === lastPreloadKey) return
  lastPreloadKey = key
  const want = wantRaw ? wantRaw.split(',').filter(Boolean) : []
  const keys = want.length
    ? want.filter((sid) => vocals.some((v) => v.id === sid)).map((sid) => `${p.id}:${sid}`)
    : vocals.filter((v) => v.kind !== 'chorus').map((v) => `${p.id}:${v.id}`)
  const base = keys.length ? keys : vocals.map((v) => `${p.id}:${v.id}`)
  selectedStems.value = Array.from(new Set([...selectedStems.value, ...base]))
  toast.info(t('已从项目「{name}」预载入 {n} 条人声素材', { name: p.name, n: base.length }), t('可在当前页调整选择；训练完成后可返回项目页转换音色'))
}

// Re-run when the route query changes while staying on this page (e.g. #/tools/train → #/tools/train?from=...)
// or when project data arrives after boot.
watch(
  () => [fromProjectId.value, String(app.route.query.stems || ''), allVocalSources.value.map((s) => s.key).join(',')].join('#'),
  () => preloadFromQuery(),
  { immediate: true },
)

function pickPreviewReference(): { project_id: string; stem_id: string } | null {
  if (form.previewKey) {
    const item = selectedSourceItems.value.find((s) => s.key === form.previewKey)
    if (item) return { project_id: item.projectId, stem_id: item.stem.id }
  }
  const first = selectedSourceItems.value[0]
  return first ? { project_id: first.projectId, stem_id: first.stem.id } : null
}

async function onTrain(): Promise<void> {
  attemptSubmit.value = true
  if (blockReason.value) {
    toast.warning(blockReason.value, blockers.value.length ? t('可在设置页一键下载缺失的 RVC 预训练资源') : undefined)
    return
  }
  stopAudition()
  highlightModelId.value = ''
  trainingEpochs.value = Number(form.epochs)
  trainingName.value = form.name.trim()
  const preview = pickPreviewReference()
  const params: Record<string, unknown> = {
    name: trainingName.value,
    epochs: Number(form.epochs),
    batch_size: Number(form.batch_size),
    save_every_epoch: Number(form.save_every_epoch),
    sample_rate: 40000,
    f0_method: form.f0_method,
  }
  if (files.value.length) params.files = files.value.map((f) => f.path)
  if (selectedSourceItems.value.length) {
    params.sources = selectedSourceItems.value.map((s) => ({ project_id: s.projectId, stem_id: s.stem.id }))
  }
  if (preview) params.preview = preview
  await trainRunner.submit(params)
}

function f0Label(v: string): string {
  const o = F0_OPTIONS.find((x) => x.value === v)
  return o ? t('{label} · {desc}', { label: o.label, desc: t(o.desc) }) : v
}

function onUseModel(m: Model): void {
  navigateTo('tool-voice', { query: { model: m.id } })
}

function goBack(): void {
  const p = fromProject.value
  if (p) navigateTo('project-detail', { id: p.id, stage: 'voice' })
  else navigateTo('home')
}

/* ------------------------------------------------------------ lifecycle */

onMounted(() => {
  if (!form.name.trim()) form.name = defaultModelName()
  void trainRunner.resume()
})

onBeforeUnmount(() => {
  alive.value = false
  stopAudition()
})
void alive
void call
void kindMeta
void attemptSubmit
void formError
</script>

<template>
  <div class="page-stack train-page">
    <PageHeader
      :eyebrow="t('TOOL · 独立使用')"
      :title="t('人声训练')"
      :desc="fromProject ? t('从项目《{name}》进入：已预载入该项目的人声素材。训练完成后可返回项目页选择新模型进行转换；模型会进入「模型与保存点」模型库。', { name: fromProject.name }) : t('用干净人声训练专属 RVC 音色：上传多个人声文件（或从已有项目添加人声），一键训练，每个保存点自动生成试听并设为当前；训练完成后模型进入「模型与保存点」模型库。')"
      :back-label="fromProject ? t('返回项目《{name}》', { name: fromProject.name }) : t('返回首页')"
      @back="goBack"
    >
      <template #actions>
        <button v-if="fromProject" type="button" class="btn" @click="goBack">
          <AppIcon name="arrowLeft" :size="14" /> {{ t('返回项目') }}
        </button>
        <button type="button" class="btn" @click="navigateTo('tool-voice')">
          <AppIcon name="wand" :size="14" /> {{ t('音色转换') }}
        </button>
      </template>
    </PageHeader>

    <div v-if="needsSetup" class="callout warn">
      <AppIcon name="zap" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">{{ t('运行环境尚未就绪') }}</div>
        <div>{{ t('训练需要 Applio (RVC) 环境与预训练资源。请先到设置页安装/修复运行环境并下载缺失依赖。') }}</div>
        <div style="margin-top: 7px">
          <button type="button" class="btn btn-sm btn-primary" @click="navigateTo('settings')"><AppIcon name="settings" :size="13" /> {{ t('前往设置') }}</button>
        </div>
      </div>
    </div>
    <div v-else-if="!hasBackend" class="callout danger">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">{{ t('本地后端尚未就绪，暂时无法训练模型。') }}</div>
    </div>

    <!-- task progress pinned on top (always visible while a training job exists) -->
    <JobProgress v-if="trainJob" :job="trainJob" :title="t('训练任务')" />

    <SubTabs :tabs="tabs" :model-value="tab" testid-prefix="train" :aria-label="t('人声训练子页签')" @update:model-value="setTab" />

    <!-- ============================ tab: 训练设置 ============================ -->
    <section
      v-if="tab === 'settings'"
      id="subtab-panel-settings"
      class="subtab-panel"
      role="tabpanel"
      aria-labelledby="subtab-settings"
      data-testid="subtab-panel-settings"
    >
        <section class="card card-pad sources-card" data-testid="train-sources">
          <div class="page-section-head">
            <div>
              <div class="eyebrow">{{ t('STEP 1 · 训练素材') }}</div>
              <div class="page-section-title">
                <AppIcon name="waveform" :size="16" /> {{ t('选择训练素材') }}
                <span class="badge badge-neutral">{{ t('{n} 项', { n: selectedCount }) }}</span>
              </div>
            </div>
            <div class="row-wrap">
              <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="pickerOpen = !pickerOpen">
                <AppIcon name="projects" :size="13" /> {{ pickerOpen ? t('收起项目人声') : t('从项目添加人声') }}
              </button>
              <button v-if="selectedCount" type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="clearAll">{{ t('清空') }}</button>
            </div>
          </div>
          <div class="panel-sub" style="margin-bottom: 2px">
            {{ t('建议准备 10–30 分钟、尽量无伴奏 / 无混响 / 单人演唱的素材。支持直接上传多个人声文件，也可从已有项目（含工具页临时项目）添加已分离的人声轨。') }}
          </div>

          <DropZone
            :title="t('把人声文件拖到这里，或点击选择（可多选）')"
            :desc="t('支持 wav / mp3 / flac / m4a / aac / ogg 等；文件会复制到工作区，用于训练素材。')"
            icon="fileAudio"
            multiple
            :button-text="t('上传人声文件（可多选）')"
            :busy="uploading"
            :disabled="training || !hasBackend"
            :progress-text="t('正在上传 {done} / {total} · {name}', { done: intake.upload.done + 1, total: intake.upload.total, name: intake.upload.current })"
            :progress-pct="intake.upload.total ? Math.round((intake.upload.done / intake.upload.total) * 100) : -1"
            :formats="['WAV', 'MP3', 'FLAC', 'M4A', 'AAC', 'OGG']"
            @pick="onPickFiles"
            @drop="onDropFiles"
          />

          <!-- selected files -->
          <div v-if="files.length" class="sel-block">
            <div class="sel-head"><AppIcon name="fileAudio" :size="13" /> {{ t('已上传文件') }} <span class="badge badge-neutral">{{ files.length }}</span></div>
            <div class="sel-list">
              <div v-for="f in files" :key="f.path" class="sel-row">
                <AppIcon name="fileAudio" :size="13" class="sel-ico" />
                <span class="sel-name" :title="f.path">{{ f.name }}</span>
                <span class="sel-path mono" :title="f.path">{{ f.path }}</span>
                <button
                  type="button"
                  class="icon-btn btn-sm"
                  :class="{ accent: isPlayingKey(fileAuditionKey(f.path)) }"
                  :disabled="training"
                  :aria-label="`${isPlayingKey(fileAuditionKey(f.path)) ? t('暂停') : t('试听')} ${f.name}`"
                  :title="t('试听素材')"
                  @click="toggleFile(f.path, f.name)"
                >
                  <span v-if="isLoadingKey(fileAuditionKey(f.path))" class="spinner" style="width: 11px; height: 11px" />
                  <AppIcon v-else :name="isPlayingKey(fileAuditionKey(f.path)) ? 'pause' : 'play'" :size="12" />
                </button>
                <button type="button" class="icon-btn danger btn-sm" :disabled="training" :aria-label="t('移除文件')" :title="t('移除')" @click="removeFile(f.path)">
                  <AppIcon name="x" :size="12" />
                </button>
              </div>
            </div>
          </div>

          <!-- project picker -->
          <div v-if="pickerOpen" class="sel-block picker">
            <div class="sel-head">
              <AppIcon name="projects" :size="13" /> {{ t('从项目添加人声') }}
              <span class="spacer" />
              <button type="button" class="link-text" :disabled="training || !allVocalSources.length" @click="selectAllProjectStems">{{ t('全选') }}</button>
            </div>
            <div v-if="allVocalSources.length" class="picker-list">
              <div
                v-for="s in allVocalSources"
                :key="s.key"
                class="picker-row"
                :class="{ selected: selectedSet.has(s.key) }"
                role="button"
                tabindex="0"
                @click="toggleStem(s)"
                @keydown.enter.prevent="toggleStem(s)"
              >
                <input type="checkbox" class="src-check" :checked="selectedSet.has(s.key)" :disabled="training" :aria-label="t('选择 {project} · {stem}', { project: s.projectName, stem: s.stem.label })" @click.stop @change="toggleStem(s)" />
                <span
                  class="kind-badge"
                  :style="{ color: kindMeta(s.stem.kind).color, background: `${kindMeta(s.stem.kind).color}1f`, borderColor: `${kindMeta(s.stem.kind).color}45` }"
                >
                  <span class="kd-dot" />{{ t(kindMeta(s.stem.kind).label) }}
                </span>
                <span class="sel-name" :title="`${s.projectName} · ${s.stem.label}`">{{ s.stem.label }}</span>
                <span class="pk-project" :title="s.projectName">{{ s.projectName }}<span v-if="s.ephemeral" class="faint">{{ t('（临时）') }}</span></span>
                <span class="sel-dur"><AppIcon name="clock" :size="11" /> {{ formatDuration(s.stem.duration) }}</span>
                <button
                  type="button"
                  class="icon-btn btn-sm"
                  :class="{ accent: isPlayingKey(stemAuditionKey(s.projectId, s.stem.id)) }"
                  :aria-label="t('试听 {project} 的 {stem}', { project: s.projectName, stem: s.stem.label })"
                  :title="t('试听素材')"
                  @click.stop="toggleStemSource(s)"
                >
                  <span v-if="isLoadingKey(stemAuditionKey(s.projectId, s.stem.id))" class="spinner" style="width: 11px; height: 11px" />
                  <AppIcon v-else :name="isPlayingKey(stemAuditionKey(s.projectId, s.stem.id)) ? 'pause' : 'play'" :size="12" />
                </button>
              </div>
            </div>
            <div v-else class="field-hint">{{ t('还没有已分离的人声轨。可先上传人声文件，或到分离台/项目中完成分离后再来这里添加。') }}</div>
          </div>

          <!-- selected stems summary -->
          <div v-if="selectedSourceItems.length" class="sel-block">
            <div class="sel-head"><AppIcon name="check" :size="13" /> {{ t('已选项目人声') }} <span class="badge badge-neutral">{{ selectedSourceItems.length }}</span></div>
            <div class="sel-chips">
              <span v-for="s in selectedSourceItems" :key="s.key" class="sel-chip">
                <AppIcon name="rvc" :size="11" />
                <span class="chip-text" :title="`${s.projectName} · ${s.stem.label}`">{{ s.projectName }} · {{ s.stem.label }}</span>
                <button type="button" class="chip-x" :disabled="training" :aria-label="t('移除 {name}', { name: s.stem.label })" @click="removeStem(s.key)">
                  <AppIcon name="x" :size="10" />
                </button>
              </span>
            </div>
          </div>

          <div class="src-summary" :class="durationHint.tone">
            <AppIcon :name="durationHint.tone === 'warn' ? 'alert' : 'info'" :size="14" />
            <span>{{ durationHint.text }}</span>
          </div>
        </section>

        <section class="card card-pad config-card">
          <div class="page-section-head">
            <div>
              <div class="eyebrow">{{ t('STEP 2 · 训练设置') }}</div>
              <div class="page-section-title"><AppIcon name="sliders" :size="16" /> {{ t('一键训练配置') }}</div>
            </div>
            <span class="badge badge-accent"><AppIcon name="sparkles" :size="11" /> {{ t('默认值即可开始') }}</span>
          </div>

          <div class="field">
            <label class="field-label" for="tt-name">{{ t('模型名称') }} <span class="opt">{{ t('必填 · 将作为模型目录名') }}</span></label>
            <input
              id="tt-name"
              v-model.trim="form.name"
              class="input"
              :class="{ invalid: !!nameError }"
              type="text"
              maxlength="40"
              :placeholder="t('例如：星野 · 温柔女声')"
              :disabled="training"
              autocomplete="off"
              spellcheck="false"
            />
            <div v-if="nameError" class="field-error"><AppIcon name="alert" :size="11" /> {{ nameError }}</div>
            <div v-else class="field-hint">{{ t('支持中文；不能包含路径分隔符；重名会被阻止。训练完成后会自动出现在「模型与保存点」模型库。') }}</div>
          </div>

          <div class="form-grid">
            <div class="field">
              <label class="field-label" for="tt-epochs">{{ t('训练轮数') }} <span class="opt">epochs · 1–10000</span></label>
              <input id="tt-epochs" v-model.number="form.epochs" class="input" :class="{ invalid: !!epochsError }" type="number" min="1" max="10000" step="1" :disabled="training" />
              <div class="quick-row">
                <button v-for="n in [20, 60, 100, 200]" :key="n" type="button" class="chip-btn" :class="{ active: Number(form.epochs) === n }" :disabled="training" @click="form.epochs = n">{{ t('{n} 轮', { n }) }}</button>
              </div>
              <div v-if="epochsError" class="field-error"><AppIcon name="alert" :size="11" /> {{ epochsError }}</div>
              <div v-else class="field-hint">{{ t('默认 60（快速试训）；正式训练建议 100–300。') }}</div>
            </div>

            <div class="field">
              <label class="field-label" for="tt-save">{{ t('保存间隔') }} <span class="opt">{{ t('每 N 轮保存') }}</span></label>
              <input id="tt-save" v-model.number="form.save_every_epoch" class="input" :class="{ invalid: !!saveEveryError }" type="number" min="1" max="100" step="1" :disabled="training" />
              <div v-if="saveEveryError" class="field-error"><AppIcon name="alert" :size="11" /> {{ saveEveryError }}</div>
              <div v-else class="field-hint">{{ t('每 N 轮保存一个可推理保存点并生成试听；预计约') }} <b class="text-accent">{{ estimatedCheckpoints }}</b> {{ t('个保存点（含最后一轮）。') }}</div>
            </div>

            <div class="field">
              <label class="field-label" for="tt-batch">{{ t('批大小') }} <span class="opt">batch size · 1–50</span></label>
              <select id="tt-batch" v-model.number="form.batch_size" class="select" :disabled="training">
                <option :value="2">{{ t('2 · 省内存') }}</option>
                <option :value="4">{{ t('4 · 默认') }}</option>
                <option :value="8">{{ t('8 · 更快，需更多内存') }}</option>
                <option :value="16">{{ t('16 · 大内存 / 独显') }}</option>
              </select>
              <div class="field-hint">{{ t('16G 内存若报内存不足，降到 2 后重试。') }}</div>
            </div>

            <div class="field">
              <label class="field-label" for="tt-sr">{{ t('采样率') }} <span class="opt">sample rate</span></label>
              <select id="tt-sr" v-model.number="form.sample_rate" class="select" :disabled="training">
                <option :value="40000">{{ t('40000 Hz · 40k（推荐）') }}</option>
              </select>
              <div class="field-hint">{{ t('当前版本使用 40k 预训练模型，固定 40000 Hz（与转换一致）。') }}</div>
            </div>

            <div class="field">
              <label class="field-label" for="tt-f0">{{ t('音高提取') }} <span class="opt">F0 method</span></label>
              <select id="tt-f0" v-model="form.f0_method" class="select" :disabled="training">
                <option v-for="o in F0_OPTIONS" :key="o.value" :value="o.value" :disabled="!f0Ready(state, o.value)">
                  {{ f0Label(o.value) }}{{ f0Ready(state, o.value) ? '' : t('（未下载）') }}
                </option>
              </select>
              <div class="field-hint">{{ t('rmvpe 最稳、推荐；fcpe 更快、占用低。当前版本仅支持 rmvpe / fcpe。') }}</div>
            </div>

            <div class="field">
              <label class="field-label" for="tt-ref">{{ t('试听参考音频') }} <span class="opt">{{ t('可选 · 仅项目人声') }}</span></label>
              <select id="tt-ref" v-model="form.previewKey" class="select" :disabled="training">
                <option value="">{{ t('自动 · 取训练素材中最长的前 12 秒') }}</option>
                <option v-for="s in selectedSourceItems" :key="s.key" :value="s.key">{{ s.projectName }} · {{ s.stem.label }}</option>
              </select>
              <div class="field-hint">{{ t('用于生成每个保存点的 12 秒试听；推荐用未参与训练的另一首歌，对比更客观。仅上传文件时可留自动。') }}</div>
            </div>
          </div>

          <div v-if="blockers.length" class="callout warn">
            <AppIcon name="alert" :size="16" class="callout-icon" />
            <div class="callout-body">
              <div class="callout-title">{{ t('RVC 训练环境未就绪，暂时无法开始训练') }}</div>
              <div v-for="b in blockers" :key="b" class="blocker-line">· {{ tm(b) }}</div>
              <div class="blocker-actions">
                <button type="button" class="btn btn-sm" @click="navigateTo('settings')"><AppIcon name="download" :size="13" /> {{ t('前往设置下载') }}</button>
              </div>
            </div>
          </div>

          <div class="callout accent consent">
            <AppIcon name="shield" :size="15" class="callout-icon" />
            <div class="callout-body">
              {{ t('请仅使用') }}<b>{{ t('本人') }}</b>{{ t('或已获明确授权的声音训练音色；训练期间可切换页面，但请不要关闭应用或让电脑休眠（任务会中断）。训练为重型任务，建议一次只跑一个。') }}
            </div>
          </div>

          <div class="start-note">
            <AppIcon name="info" :size="12" />
            <span>
              {{ t('点击底部「{action}」开始：预处理 → 特征提取 → 训练 → 索引 → 生成试听，全程自动完成；训练期间可切换到其他页面，任务在后台继续，完成后会在任务中心提示，模型自动进入「模型与保存点」模型库。', { action: startLabel }) }}
            </span>
          </div>
        </section>
    </section>

    <!-- ============================ tab: 模型与保存点 ============================ -->
    <section
      v-else
      id="subtab-panel-models"
      class="subtab-panel"
      role="tabpanel"
      aria-labelledby="subtab-models"
      data-testid="subtab-panel-models"
    >
      <div ref="modelsRef" class="train-models">
        <section class="card card-pad models-card" data-testid="train-models">
          <div class="page-section-head">
            <div>
              <div class="eyebrow">{{ t('STEP 3 · 模型与保存点') }}</div>
              <div class="page-section-title"><AppIcon name="disc" :size="16" /> {{ t('我的模型') }}</div>
            </div>
            <button type="button" class="btn btn-sm btn-ghost" :title="t('去音色转换页')" @click="navigateTo('tool-voice')">
              <AppIcon name="wand" :size="13" /> {{ t('去转换音色') }}
            </button>
          </div>

          <ModelLibrary
            :selectable="false"
            :highlight-model-id="highlightModelId"
            :allow-delete="true"
            :allow-use="true"
            :allow-import="true"
            :busy="training"
            :title="t('模型库')"
            @use-model="onUseModel"
          >
            <template #empty="{ openImport }">
              <div class="ml-empty-icon"><AppIcon name="train" :size="22" /></div>
              <div class="ml-empty-title">{{ t('还没有训练好的模型') }}</div>
              <div class="ml-empty-desc">
                {{ t('完成一次训练后，模型会出现在这里；每个保存点都可以试听并设为当前，然后去音色转换页使用。\n已有自己的 RVC 模型？也可以直接导入（.pth 可多个 + 可选 .index 与参考音频）。') }}
              </div>
              <div class="ml-empty-actions">
                <button type="button" class="btn btn-primary" @click="openImport">
                  <AppIcon name="upload" :size="14" /> {{ t('导入已有模型') }}
                </button>
                <button type="button" class="btn" @click="navigateTo('settings')">
                  <AppIcon name="folderOpen" :size="14" /> {{ t('查看模型目录') }}
                </button>
              </div>
            </template>
          </ModelLibrary>
        </section>

        <div v-if="fromProject && highlightModelId" class="callout ok">
          <AppIcon name="check" :size="16" class="callout-icon" />
          <div class="callout-body">
            <div class="callout-title">{{ t('训练完成，可以回到项目继续换声') }}</div>
            <div>{{ t('返回项目《{name}》的「音色」阶段，选择新模型与保存点进行转换；也可以在「模型与保存点」逐个试听保存点并设为当前。', { name: fromProject.name }) }}</div>
            <div style="margin-top: 7px; display: flex; gap: 6px; flex-wrap: wrap">
              <button type="button" class="btn btn-sm btn-primary" @click="goBack">
                <AppIcon name="arrowLeft" :size="13" /> {{ t('返回项目《{name}》', { name: fromProject.name }) }}
              </button>
              <button type="button" class="btn btn-sm" @click="navigateTo('tool-voice', { query: { model: highlightModelId } })">
                <AppIcon name="wand" :size="13" /> {{ t('去音色转换使用') }}
              </button>
            </div>
          </div>
        </div>

        <div class="card card-pad tip-card">
          <div class="page-section-title" style="font-size: 13px"><AppIcon name="info" :size="15" /> {{ t('训练小贴士') }}</div>
          <ul class="tip-list">
            <li><b>{{ t('素材质量') }}</b>{{ t('：干净、单人、无伴奏/无混响的 10–30 分钟人声效果最好；合唱/重叠轨可试但不推荐。') }}</li>
            <li><b>{{ t('保存点') }}</b>{{ t('：每 N 轮保存一个可推理保存点并自动生成 12 秒试听；训练完成后逐个试听，挑最像的设为当前。') }}</li>
            <li><b>{{ t('导入模型') }}</b>{{ t('：已有 RVC 模型（.pth / .index）可直接导入模型库，立即用于音色转换；同名模型不会覆盖。') }}</li>
            <li><b>{{ t('耗时') }}</b>{{ t('：训练是重任务（M4 上 60 轮小数据集约数分钟到十几分钟）；可切页，但不要关闭应用或休眠。') }}</li>
          </ul>
        </div>
      </div>
    </section>

    <!-- fixed bottom action bar: summary + primary "开始训练" (same on both tabs) -->
    <BottomActionBar
      :primary-label="startLabel"
      primary-icon="train"
      :primary-loading="training"
      :primary-loading-label="startLabel"
      :primary-disabled="!canStart"
      :primary-title="blockReason || t('开始训练')"
      :aria-label="t('训练操作栏')"
      @primary="onTrain"
    >
      <template #summary>
        <span class="ab-text" :title="t('已选源 {n} 个：文件 {files} · 项目人声 {stems}{dur}', { n: selectedCount, files: files.length, stems: selectedSourceItems.length, dur: knownDuration ? ` · ${formatDuration(knownDuration)}` : '' })"><b>{{ t('素材') }}</b> <span class="ab-ell">{{ t('{n} 项', { n: selectedCount }) }}</span></span>
        <span class="ab-dot" aria-hidden="true">·</span>
        <span class="ab-text" :title="t('模型名称：{name}；模型库 {count} 个模型 · 保存至 RVC 音色库', { name: form.name.trim() || t('未命名'), count: models.length })"><b>{{ t('模型') }}</b> <span class="ab-ell" :title="form.name.trim() || t('未命名')">{{ form.name.trim() || t('未命名') }}</span></span>
        <span class="ab-dot" aria-hidden="true">·</span>
        <span class="ab-text" :title="t('训练参数：{epochs} 轮 · 每 {save} 轮保存 · F0 {f0}；模型库 {count} 个模型 · 保存至 RVC 音色库', { epochs: Number(form.epochs) || 0, save: form.save_every_epoch, f0: String(form.f0_method || '').toUpperCase(), count: models.length })"><span class="ab-ell">{{ t('{n} 轮', { n: Number(form.epochs) || 0 }) }}</span></span>
        <template v-if="blockReason">
          <span class="ab-dot" aria-hidden="true">·</span>
          <span class="ab-chip warn" :title="blockReason"><AppIcon name="alert" :size="12" /> <b>{{ blockReason }}</b></span>
        </template>
      </template>

    </BottomActionBar>
  </div>
</template>

<style scoped>

/* single-column tab panels (no side-by-side unequal columns) */
.train-page .card-pad {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.train-page .page-section-head {
  margin-bottom: 0;
}

.train-page .eyebrow {
  margin-bottom: 3px;
}

.train-models {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.row-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.sel-block {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
}

.sel-head {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-2);
}

.sel-head svg {
  color: #6ab4ff;
}

.sel-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
  max-height: 190px;
  overflow-y: auto;
}

.sel-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 5px;
  border-radius: 8px;
  background: #2a2a2d;
  min-width: 0;
}

.sel-ico {
  color: #6ab4ff;
  flex: none;
}

.sel-name {
  font-size: 12px;
  font-weight: 650;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 190px;
  flex: none;
}

.sel-path {
  flex: 1;
  min-width: 0;
  font-size: 11px;
  color: var(--faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sel-dur {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  flex: none;
}

.picker-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
  max-height: 230px;
  overflow-y: auto;
}

.picker-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 6px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  min-width: 0;
}

.picker-row:hover {
  background: #2a2a2d;
}

.picker-row.selected {
  border-color: rgba(77, 163, 255, 0.42);
  background: #2f3034;
}

.picker-row:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -1px;
}

.src-check {
  accent-color: #4da3ff;
  width: 14px;
  height: 14px;
  flex: none;
  cursor: pointer;
  margin: 0;
}

.pk-project {
  font-size: 11px;
  color: var(--faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
  flex: 1;
}

.sel-chips {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.sel-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 4px 0 7px;
  border-radius: 7px;
  border: 1px solid rgba(77, 163, 255, 0.32);
  background: rgba(77, 163, 255, 0.1);
  color: #9ecbff;
  font-size: 11px;
  font-weight: 600;
  max-width: 100%;
}

.chip-text {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chip-x {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: #6ab4ff;
  display: grid;
  place-items: center;
  cursor: pointer;
  flex: none;
}

.chip-x:hover:not(:disabled) {
  background: rgba(255, 69, 58, 0.18);
  color: #ff7a72;
}

.src-summary {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 10px;
  font-size: 11.5px;
  line-height: 1.55;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--muted);
}

.src-summary svg {
  flex: none;
  margin-top: 2px;
}

.src-summary.ok {
  border-color: rgba(76, 217, 100, 0.28);
  background: rgba(76, 217, 100, 0.07);
  color: #8bea95;
}

.src-summary.warn {
  border-color: rgba(255, 179, 0, 0.3);
  background: rgba(255, 179, 0, 0.07);
  color: #ffd166;
}

.src-summary.info {
  border-color: rgba(77, 163, 255, 0.26);
  background: rgba(77, 163, 255, 0.06);
  color: #9ecbff;
}

.config-card .field {
  gap: 4px;
}

.config-card .field-hint {
  font-size: 11px;
  line-height: 1.45;
}

.config-card .form-grid {
  gap: 10px 12px;
}

.quick-row {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.chip-btn {
  height: 24px;
  padding: 0 8px;
  border-radius: 7px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--muted);
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.chip-btn:hover:not(:disabled),
.chip-btn.active {
  background: var(--accent-soft);
  border-color: rgba(77, 163, 255, 0.45);
  color: #9ecbff;
}

.chip-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.blocker-line {
  font-size: 12px;
  line-height: 1.65;
}

.blocker-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.consent {
  font-size: 11.5px;
  padding: 8px 10px;
}

.start-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.55;
}

.start-note svg {
  flex: none;
  margin-top: 2px;
}

.models-card {
  min-height: 260px;
}

.ml-empty-icon {
  width: 50px;
  height: 50px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #9ecbff;
  background: #2f3237;
  border: 1px solid rgba(77, 163, 255, 0.28);
  margin-bottom: 4px;
}

.ml-empty-title {
  font-size: 14px;
  font-weight: 700;
  color: #fff;
}

.ml-empty-desc {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.65;
  max-width: 400px;
}

.ml-empty-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 6px;
}

.tip-card {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.tip-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
}

.tip-list li {
  position: relative;
  padding-left: 11px;
}

.tip-list li::before {
  content: '';
  position: absolute;
  left: 1px;
  top: 7px;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #4da3ff;
}

.tip-list b {
  color: var(--text-2);
  font-weight: 700;
}

@media (max-width: 640px) {
  .sel-path,
  .pk-project {
    display: none;
  }
  .sel-name {
    max-width: 140px;
    flex: 1;
  }
}
</style>
