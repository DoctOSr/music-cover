<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import JobProgress from '@/components/JobProgress.vue'
import {
  checkpointAuditionKey,
  isAuditionLoading,
  isAuditionPaused,
  isAuditionPlaying,
  stemAuditionKey,
  stopAudition,
  toggleCheckpointAudition,
  toggleStemAudition,
} from '@/lib/audition'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import {
  activeCheckpoint,
  F0_OPTIONS,
  findCheckpoint,
  f0Ready,
  globalRunningJobs,
  rvcStatus,
  vocalStems,
} from '@/lib/derived'
import { formatDateTime, formatDuration, formatTimeAgo, kindMeta } from '@/lib/format'
import { app, currentProject, models, navigate, projects, refreshState, ui } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Checkpoint, Job, Model, Project, Stem } from '@/lib/types'

interface SourceItem {
  key: string
  projectId: string
  projectName: string
  stem: Stem
}

interface SourceGroup {
  project: Project
  stems: Stem[]
}

/* ------------------------------------------------------------ sources */

const sourceGroups = computed<SourceGroup[]>(() => {
  const activeId = app.state?.active_project_id
  const sorted = [...projects.value].sort((a, b) => {
    const av = a.id === activeId ? 0 : 1
    const bv = b.id === activeId ? 0 : 1
    if (av !== bv) return av - bv
    return (b.updated_at || '').localeCompare(a.updated_at || '')
  })
  return sorted
    .map((p) => ({ project: p, stems: vocalStems(p) }))
    .filter((g) => g.stems.length > 0)
})

const allSources = computed<SourceItem[]>(() =>
  sourceGroups.value.flatMap((g) =>
    g.stems.map((stem) => ({
      key: `${g.project.id}:${stem.id}`,
      projectId: g.project.id,
      projectName: g.project.name,
      stem,
    })),
  ),
)

const selectedKeys = ref<string[]>([])
const selectedSet = computed(() => new Set(selectedKeys.value))
const selectedSources = computed(() => allSources.value.filter((s) => selectedSet.value.has(s.key)))
const hasAnySources = computed(() => allSources.value.length > 0)

function sourceByKey(key: string): SourceItem | undefined {
  return allSources.value.find((s) => s.key === key)
}

function initSelection(): void {
  const active = currentProject.value
  const available = new Set(allSources.value.map((s) => s.key))
  const kept = selectedKeys.value.filter((k) => available.has(k))
  if (kept.length) {
    selectedKeys.value = kept
    return
  }
  if (active) {
    const main = vocalStems(active)
      .filter((s) => s.kind !== 'chorus')
      .map((s) => `${active.id}:${s.id}`)
    if (main.length) {
      selectedKeys.value = main
      return
    }
  }
  selectedKeys.value = []
}

function toggleSource(item: SourceItem): void {
  if (busy.value) return
  if (selectedSet.value.has(item.key)) {
    selectedKeys.value = selectedKeys.value.filter((k) => k !== item.key)
  } else {
    selectedKeys.value = [...selectedKeys.value, item.key]
  }
}

function groupKeys(g: SourceGroup): string[] {
  return g.stems.map((s) => `${g.project.id}:${s.id}`)
}
function isGroupAll(g: SourceGroup): boolean {
  const keys = groupKeys(g)
  return keys.length > 0 && keys.every((k) => selectedSet.value.has(k))
}
function isGroupPartial(g: SourceGroup): boolean {
  const keys = groupKeys(g)
  const n = keys.filter((k) => selectedSet.value.has(k)).length
  return n > 0 && n < keys.length
}
function toggleGroup(g: SourceGroup): void {
  if (busy.value) return
  const keys = groupKeys(g)
  const all = isGroupAll(g)
  if (all) {
    selectedKeys.value = selectedKeys.value.filter((k) => !keys.includes(k))
  } else {
    selectedKeys.value = Array.from(new Set([...selectedKeys.value, ...keys]))
  }
}

function selectAllSources(): void {
  if (busy.value) return
  selectedKeys.value = allSources.value.map((s) => s.key)
}

function clearSources(): void {
  if (busy.value) return
  selectedKeys.value = []
}

const selectedDuration = computed(() => selectedSources.value.reduce((sum, s) => sum + (s.stem.duration || 0), 0))
const durationHint = computed<{ text: string; tone: 'ok' | 'warn' | 'info' }>(() => {
  if (!selectedSources.value.length) return { text: '尚未选择素材', tone: 'info' }
  const d = selectedDuration.value
  const fmt = formatDuration(d)
  if (d < 180) return { text: `已选 ${selectedSources.value.length} 段 · 合计 ${fmt}：素材偏少，效果可能不稳定（仅建议试跑）`, tone: 'warn' }
  if (d < 600) return { text: `已选 ${selectedSources.value.length} 段 · 合计 ${fmt}：可试训，建议补充到 10–30 分钟`, tone: 'info' }
  if (d <= 1800) return { text: `已选 ${selectedSources.value.length} 段 · 合计 ${fmt}：推荐范围（10–30 分钟）`, tone: 'ok' }
  if (d <= 3600) return { text: `已选 ${selectedSources.value.length} 段 · 合计 ${fmt}：素材充足，训练时间会相应变长`, tone: 'ok' }
  return { text: `已选 ${selectedSources.value.length} 段 · 合计 ${fmt}：超过 60 分钟，训练更久且收益递减`, tone: 'warn' }
})

/* ------------------------------------------------------------ form */

function defaultModelName(): string {
  const d = new Date()
  const base = `我的音色 ${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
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
  if (!name) return '请填写模型名称'
  if (name.length > 40) return '名称过长（最多 40 个字符）'
  if (INVALID_NAME.test(name)) return '名称不能包含 / \\ : * ? " < > | 等字符'
  if (name.startsWith('.') || name.endsWith('.') || name.endsWith(' ')) return '名称不能以点开头/结尾，也不能以空格结尾'
  if (models.value.some((m) => m.id === name || m.name === name)) return '已存在同名模型，请换一个名称'
  return ''
})

const epochsError = computed(() => {
  const v = Number(form.epochs)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 10000) return '训练轮数需为 1–10000 的整数'
  return ''
})

const batchError = computed(() => {
  const v = Number(form.batch_size)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 50) return '批大小需为 1–50 的整数'
  return ''
})

const saveEveryError = computed(() => {
  const v = Number(form.save_every_epoch)
  if (!Number.isFinite(v) || !Number.isInteger(v) || v < 1 || v > 100) return '保存间隔需为 1–100 的整数'
  if (!epochsError.value && v > Number(form.epochs)) return '保存间隔不能大于训练轮数'
  return ''
})

const estimatedCheckpoints = computed(() => {
  const e = Number(form.epochs)
  const s = Number(form.save_every_epoch)
  if (!Number.isFinite(e) || !Number.isFinite(s) || e < 1 || s < 1) return 0
  return Math.max(1, Math.ceil(e / s))
})

const sourcesError = computed(() => (selectedSources.value.length ? '' : '请至少选择一段人声素材'))

watch(
  () => allSources.value.map((s) => s.key).join('|'),
  () => {
    const available = new Set(allSources.value.map((s) => s.key))
    selectedKeys.value = selectedKeys.value.filter((k) => available.has(k))
    if (form.previewKey && !available.has(form.previewKey)) form.previewKey = ''
  },
)

watch(
  () => selectedKeys.value.join('|'),
  () => {
    if (form.previewKey && !selectedSet.value.has(form.previewKey)) form.previewKey = ''
  },
)

/* ------------------------------------------------------------ runners */

const trainingEpochs = ref(60)
const trainingName = ref('')
const highlightModelId = ref('')
const modelsSection = ref<HTMLElement | null>(null)
const activeBusyKey = ref<string | null>(null)
const previewTargetModel = ref<string | null>(null)

const trainRunner = useTaskRunner({
  task: 'train',
  autoRefreshMs: 4000,
  onDone(job) {
    const result = (job.result || {}) as { model_id?: string }
    const modelId = typeof result.model_id === 'string' ? result.model_id : ''
    highlightModelId.value = modelId
    const name = trainingName.value || modelId || '新模型'
    // The trained name now exists in state.models; reset the form to a fresh unique default so the
    // duplicate-name validation does not flag the just-finished run (and the next run is ready).
    if (form.name.trim() === name) {
      form.name = defaultModelName()
    }
    toast.success(`训练完成，模型「${name}」已就绪`, '已为保存点生成试听；逐条试听并挑一个设为当前，然后去 RVC 音色转换')
    void nextTick(() => {
      modelsSection.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  },
})

const previewRunner = useTaskRunner({
  task: 'preview_checkpoints',
  onDone() {
    previewTargetModel.value = null
    toast.success('试听已生成', '现在可以逐个试听保存点，挑一个最满意的设为当前')
  },
  onError() {
    previewTargetModel.value = null
  },
})

const trainJob = computed(() => trainRunner.job.value)
const previewJob = computed(() => previewRunner.job.value)
const training = computed(() => trainRunner.isBusy.value)
const previewing = computed(() => previewRunner.isBusy.value)
const otherRunningJobs = computed(() => globalRunningJobs(app.state))
/** Page-local form lock: only this page's training / preview task blocks editing. */
const busy = computed(() => training.value || previewing.value)
/** Destructive actions additionally wait for any other background job (bridge cannot cancel jobs). */
const deleteBlocked = computed(() => busy.value || otherRunningJobs.value.length > 0)

const trainEpochInfo = computed(() => {
  const j = trainJob.value
  if (!j) return { current: 0, total: trainingEpochs.value, text: '' }
  let total = trainingEpochs.value
  const m = /(\d+)\s*\/\s*(\d+)/.exec(`${j.stage || ''} ${j.message || ''}`)
  if (m && Number(m[2]) > 0) total = Number(m[2])
  if (j.status === 'done') return { current: total, total, text: `第 ${total} / ${total} 轮` }
  if (j.status === 'error') return { current: 0, total, text: '' }
  const cur = Math.min(total, Math.max(0, Math.round(((j.progress || 0) / 100) * total)))
  const label = j.stage && /轮|epoch/i.test(j.stage) ? j.stage : `第 ${cur} / ${total} 轮`
  return { current: cur, total, text: label }
})

const rvcReadiness = computed(() => rvcStatus(app.state, { purpose: 'train', f0: form.f0_method }))
const blockers = computed(() => rvcReadiness.value.blockers)

const blockReason = computed(() => {
  if (training.value) return '训练任务进行中，请等待完成'
  if (!selectedSources.value.length) return '请至少选择一段人声素材'
  if (blockers.value.length > 0) return blockers.value[0]
  if (nameError.value) return nameError.value
  if (epochsError.value) return epochsError.value
  if (saveEveryError.value) return saveEveryError.value
  if (batchError.value) return batchError.value
  return ''
})
const canStart = computed(() => !blockReason.value)
const startLabel = computed(() => {
  if (training.value) return `训练中… 第 ${trainEpochInfo.value.current} / ${trainEpochInfo.value.total} 轮`
  return `一键训练 · ${Number(form.epochs) || 0} 轮`
})

watch(
  () => f0Ready(app.state, form.f0_method),
  (ok) => {
    if (ok) return
    const first = F0_OPTIONS.find((o) => f0Ready(app.state, o.value))
    if (first && form.f0_method !== first.value) form.f0_method = first.value
  },
  { immediate: true },
)

watch(
  () => models.value.length,
  () => {
    if (!form.name.trim()) form.name = defaultModelName()
  },
)

function pickPreviewReference(): { project_id: string; stem_id: string } | null {
  if (form.previewKey) {
    const src = sourceByKey(form.previewKey)
    if (src) return { project_id: src.projectId, stem_id: src.stem.id }
  }
  const active = currentProject.value
  if (active) {
    const v = vocalStems(active)[0]
    if (v) return { project_id: active.id, stem_id: v.id }
  }
  const first = selectedSources.value[0]
  if (first) return { project_id: first.projectId, stem_id: first.stem.id }
  return null
}

async function onTrain(): Promise<void> {
  if (!canStart.value) {
    if (blockReason.value) toast.warning(blockReason.value, blockers.value.length ? '可在设置页一键下载缺失的 RVC 预训练资源' : undefined)
    return
  }
  stopAudition()
  highlightModelId.value = ''
  trainingEpochs.value = Number(form.epochs)
  trainingName.value = form.name.trim()
  const preview = pickPreviewReference()
  const params: Record<string, unknown> = {
    name: trainingName.value,
    sources: selectedSources.value.map((s) => ({ project_id: s.projectId, stem_id: s.stem.id })),
    epochs: Number(form.epochs),
    batch_size: Number(form.batch_size),
    save_every_epoch: Number(form.save_every_epoch),
    sample_rate: Number(form.sample_rate),
    f0_method: form.f0_method,
  }
  if (preview) params.preview = preview
  await trainRunner.submit(params)
}

/* ------------------------------------------------------------ checkpoint actions */

function cpKey(model: Model, cp: Checkpoint): string {
  return checkpointAuditionKey(model.id, cp.id)
}

function sourceKey(item: SourceItem): string {
  return stemAuditionKey(item.projectId, item.stem.id)
}

function isSourcePlaying(item: SourceItem): boolean {
  return isAuditionPlaying(sourceKey(item))
}
function isSourceLoading(item: SourceItem): boolean {
  return isAuditionLoading(sourceKey(item))
}
function isSourcePaused(item: SourceItem): boolean {
  return isAuditionPaused(sourceKey(item))
}

function playSource(item: SourceItem): void {
  void toggleStemAudition(item.projectId, item.stem.id, `${item.projectName} · ${item.stem.label}`)
}

function isCpPlaying(model: Model, cp: Checkpoint): boolean {
  return isAuditionPlaying(cpKey(model, cp))
}
function isCpLoading(model: Model, cp: Checkpoint): boolean {
  return isAuditionLoading(cpKey(model, cp))
}
function isCpPaused(model: Model, cp: Checkpoint): boolean {
  return isAuditionPaused(cpKey(model, cp))
}

function playCheckpoint(model: Model, cp: Checkpoint): void {
  if (isCpPlaying(model, cp)) {
    void toggleCheckpointAudition(model.id, cp.id, `${model.name} · ${cp.label}`)
    return
  }
  void toggleCheckpointAudition(model.id, cp.id, `${model.name} · ${cp.label}`)
}

async function generatePreviews(model: Model): Promise<void> {
  if (training.value) {
    toast.warning('训练任务进行中，请等待完成后再生成试听')
    return
  }
  if (previewing.value) {
    toast.info('正在生成试听，请稍候')
    return
  }
  stopAudition()
  previewTargetModel.value = model.id
  const preview = pickPreviewReference()
  const params: Record<string, unknown> = { model_id: model.id }
  if (preview) {
    params.project_id = preview.project_id
    params.stem_id = preview.stem_id
  }
  const id = await previewRunner.submit(params)
  if (!id) previewTargetModel.value = null
}

async function setActive(model: Model, cp: Checkpoint): Promise<void> {
  if (training.value) {
    toast.warning('训练任务进行中，请等待完成后再切换保存点')
    return
  }
  if (model.active_checkpoint_id === cp.id) return
  const key = `${model.id}:${cp.id}`
  if (activeBusyKey.value) return
  activeBusyKey.value = key
  try {
    await call('set_active_checkpoint', model.id, cp.id)
    await refreshState({ silent: true, force: true })
    toast.success(`已将「${cp.label}」设为当前保存点`, `RVC 音色页选择「${model.name}」时会默认使用它`)
  } catch {
    /* call() already toasted */
  } finally {
    activeBusyKey.value = null
  }
}

function useForConvert(model: Model): void {
  ui.preferredModelId = model.id
  navigate('rvc')
}

async function deleteModel(model: Model): Promise<void> {
  if (deleteBlocked.value) {
    toast.warning('任务运行中，暂不能删除模型')
    return
  }
  const ok = await confirmDialog({
    title: `删除模型《${model.name}》？`,
    message: `将删除该模型目录下的全部保存点、索引与试听音频，且无法恢复。\n\n已转换到项目里的转换轨不受影响，仍可播放与导出。\n\n保存点：${model.checkpoints.length} 个`,
    confirmText: '删除模型',
    danger: true,
  })
  if (!ok) return
  stopAudition()
  try {
    await call('delete_model', model.id)
    await refreshState({ silent: true, force: true })
    if (highlightModelId.value === model.id) highlightModelId.value = ''
    toast.success(`已删除模型「${model.name}」`)
  } catch {
    /* call() already toasted */
  }
}

function activeOf(model: Model): Checkpoint | null {
  return activeCheckpoint(model)
}

function f0Label(v: string): string {
  const o = F0_OPTIONS.find((x) => x.value === v)
  return o ? `${o.label} · ${o.desc}` : v
}

/* ------------------------------------------------------------ lifecycle */

watch(
  () => app.state?.active_project_id,
  () => {
    // Preselect the active project's vocals on first arrival only.
    if (!selectedKeys.value.length) initSelection()
  },
)

onMounted(() => {
  if (!form.name.trim()) form.name = defaultModelName()
  initSelection()
  void trainRunner.resume()
  void previewRunner.resume()
})
</script>

<template>
  <div class="train-page">
    <!-- training progress -->
    <JobProgress v-if="trainJob" :job="trainJob" title="训练任务" />

    <!-- no sources at all -->
    <div v-if="!hasAnySources" class="card">
      <EmptyState
        icon="separate"
        title="还没有可用的人声素材"
        desc="训练需要先用分离台把歌曲拆出干净人声（vocals / speaker / chorus）。先去分离 1–2 首歌，再回来选择素材开始训练。"
      >
        <button type="button" class="btn btn-primary" @click="navigate('separate')">
          <AppIcon name="separate" :size="15" /> 去分离台
        </button>
        <button type="button" class="btn" @click="navigate('library')">
          <AppIcon name="library" :size="14" /> 去素材库
        </button>
      </EmptyState>
    </div>

    <div v-else class="train-grid">
      <!-- sources -->
      <section class="card card-pad sources-card">
        <div class="section-head">
          <div>
            <div class="eyebrow">STEP 1 · 素材</div>
            <div class="panel-title"><AppIcon name="waveform" :size="17" /> 选择训练素材</div>
          </div>
          <div class="row-wrap">
            <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="selectAllSources">全选</button>
            <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="clearSources">清空</button>
          </div>
        </div>
        <div class="panel-sub" style="margin-bottom: 9px">
          可跨项目多选人声轨（<code class="inline-code">vocals</code> / <code class="inline-code">speaker</code>；合唱轨可试但效果有限，转换轨不能用于训练）。
          建议准备 10–30 分钟、尽量无伴奏 / 无混响 / 单人演唱的素材；训练完成后每个保存点会自动生成 12 秒试听。
        </div>

        <div class="src-scroll">
          <div v-for="g in sourceGroups" :key="g.project.id" class="src-group">
            <div class="src-group-head">
              <label class="check group-check">
                <input
                  type="checkbox"
                  :checked="isGroupAll(g)"
                  :indeterminate.prop="isGroupPartial(g)"
                  :disabled="busy"
                  :aria-label="`全选 ${g.project.name} 的人声`"
                  @change="toggleGroup(g)"
                />
                <span class="sg-name" :title="g.project.name">{{ g.project.name }}</span>
                <span v-if="g.project.id === app.state?.active_project_id" class="badge badge-accent">当前项目</span>
                <span class="sg-count">{{ g.stems.length }} 条人声</span>
              </label>
            </div>
            <div class="src-rows">
              <div
                v-for="stem in g.stems"
                :key="stem.id"
                class="src-row"
                :class="{ selected: selectedSet.has(`${g.project.id}:${stem.id}`), busy }"
                @click="toggleSource({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem })"
              >
                <input
                  type="checkbox"
                  class="src-check"
                  :checked="selectedSet.has(`${g.project.id}:${stem.id}`)"
                  :disabled="busy"
                  :aria-label="`选择 ${g.project.name} · ${stem.label}`"
                  @click.stop
                  @change="toggleSource({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem })"
                />
                <span
                  class="kind-badge"
                  :style="{
                    color: kindMeta(stem.kind).color,
                    background: `${kindMeta(stem.kind).color}1f`,
                    borderColor: `${kindMeta(stem.kind).color}45`,
                  }"
                >
                  <span class="kd-dot" />{{ kindMeta(stem.kind).label }}
                </span>
                <span class="sr-label" :title="stem.label">{{ stem.label }}</span>
                <span v-if="stem.kind === 'chorus'" class="badge badge-warn">不推荐</span>
                <span class="sr-dur"><AppIcon name="clock" :size="11" /> {{ formatDuration(stem.duration) }}</span>
                <button
                  type="button"
                  class="icon-btn btn-sm play-btn"
                  :class="{ accent: isSourcePlaying({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem }) || isSourcePaused({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem }) }"
                  :aria-label="`试听 ${g.project.name} 的 ${stem.label}`"
                  title="试听素材"
                  @click.stop="playSource({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem })"
                >
                  <span
                    v-if="isSourceLoading({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem })"
                    class="spinner"
                    style="width: 11px; height: 11px"
                  />
                  <AppIcon
                    v-else
                    :name="isSourcePlaying({ key: `${g.project.id}:${stem.id}`, projectId: g.project.id, projectName: g.project.name, stem }) ? 'pause' : 'play'"
                    :size="12"
                  />
                </button>
              </div>
            </div>
          </div>
        </div>

        <div class="src-summary" :class="durationHint.tone">
          <AppIcon :name="durationHint.tone === 'warn' ? 'alert' : 'info'" :size="14" />
          <span>{{ durationHint.text }}</span>
        </div>
      </section>

      <!-- config -->
      <section class="card card-pad config-card">
        <div class="section-head">
          <div>
            <div class="eyebrow">STEP 2 · 训练设置</div>
            <div class="panel-title"><AppIcon name="sliders" :size="17" /> 一键训练配置</div>
          </div>
          <span class="badge badge-accent"><AppIcon name="sparkles" :size="12" /> 默认值即可开始</span>
        </div>

        <div class="field">
          <label class="field-label" for="train-name">模型名称 <span class="opt">必填 · 将作为模型目录名</span></label>
          <input
            id="train-name"
            v-model.trim="form.name"
            class="input"
            :class="{ invalid: !!nameError }"
            type="text"
            maxlength="40"
            placeholder="例如：星野 · 温柔女声"
            :disabled="training"
            autocomplete="off"
            spellcheck="false"
          />
          <div v-if="nameError" class="field-error"><AppIcon name="alert" :size="11" /> {{ nameError }}</div>
          <div v-else class="field-hint">支持中文；不能包含路径分隔符；重名会被阻止。训练完成后可在 RVC 音色页直接选用。</div>
        </div>

        <div class="form-grid">
          <div class="field">
            <label class="field-label" for="train-epochs">训练轮数 <span class="opt">epochs · 1–10000</span></label>
            <input
              id="train-epochs"
              v-model.number="form.epochs"
              class="input"
              :class="{ invalid: !!epochsError }"
              type="number"
              min="1"
              max="10000"
              step="1"
              :disabled="training"
            />
            <div class="quick-row">
              <button
                v-for="n in [20, 60, 100, 200]"
                :key="n"
                type="button"
                class="chip-btn"
                :class="{ active: Number(form.epochs) === n }"
                :disabled="training"
                @click="form.epochs = n"
              >
                {{ n }} 轮
              </button>
            </div>
            <div v-if="epochsError" class="field-error"><AppIcon name="alert" :size="11" /> {{ epochsError }}</div>
            <div v-else class="field-hint">默认 60（快速试训）；正式训练建议 100–300。</div>
          </div>

          <div class="field">
            <label class="field-label" for="train-save">保存间隔 <span class="opt">每 N 轮保存</span></label>
            <input
              id="train-save"
              v-model.number="form.save_every_epoch"
              class="input"
              :class="{ invalid: !!saveEveryError }"
              type="number"
              min="1"
              max="100"
              step="1"
              :disabled="training"
            />
            <div v-if="saveEveryError" class="field-error"><AppIcon name="alert" :size="11" /> {{ saveEveryError }}</div>
            <div v-else class="field-hint">
              每 N 轮保存一个可推理的保存点并生成试听；预计生成约
              <b class="text-accent">{{ estimatedCheckpoints }}</b> 个保存点（含最后一轮）。
            </div>
          </div>

          <div class="field">
            <label class="field-label" for="train-batch">批大小 <span class="opt">batch size · 1–50</span></label>
            <select id="train-batch" v-model.number="form.batch_size" class="select" :disabled="training">
              <option :value="1">1 · 最省内存</option>
              <option :value="2">2 · 省内存</option>
              <option :value="4">4 · 默认</option>
              <option :value="8">8 · 更快，需更多内存</option>
              <option :value="16">16 · 大内存 / 独显</option>
            </select>
            <div class="field-hint">16G 内存若报内存不足，降到 2 或 1 后重试。</div>
          </div>

          <div class="field">
            <label class="field-label" for="train-sr">采样率 <span class="opt">sample rate</span></label>
            <select id="train-sr" v-model.number="form.sample_rate" class="select" :disabled="training">
              <option :value="40000">40000 Hz · 40k（推荐）</option>
            </select>
            <div class="field-hint">当前版本使用 40k 预训练模型，固定 40000 Hz（与 RVC 转换一致）。</div>
          </div>

          <div class="field">
            <label class="field-label" for="train-f0">音高提取 <span class="opt">F0 method</span></label>
            <select id="train-f0" v-model="form.f0_method" class="select" :disabled="training">
              <option v-for="o in F0_OPTIONS" :key="o.value" :value="o.value" :disabled="!f0Ready(app.state, o.value)">
                {{ f0Label(o.value) }}{{ f0Ready(app.state, o.value) ? '' : '（未下载）' }}
              </option>
            </select>
            <div class="field-hint">rmvpe 最稳、推荐；fcpe 更快、占用低。当前版本仅支持 rmvpe / fcpe。</div>
          </div>

          <div class="field">
            <label class="field-label" for="train-ref">试听参考音频 <span class="opt">可选</span></label>
            <select id="train-ref" v-model="form.previewKey" class="select" :disabled="training">
              <option value="">自动 · 取训练素材中最长的前 12 秒</option>
              <option v-for="s in selectedSources" :key="s.key" :value="s.key">{{ s.projectName }} · {{ s.stem.label }}</option>
            </select>
            <div class="field-hint">用于生成每个保存点的 12 秒试听；推荐用未参与训练的另一首歌，对比更客观。</div>
          </div>
        </div>

        <div v-if="blockers.length" class="callout warn">
          <AppIcon name="alert" :size="16" class="callout-icon" />
          <div class="callout-body">
            <div class="callout-title">RVC 训练环境未就绪，暂时无法开始训练</div>
            <div v-for="b in blockers" :key="b" class="blocker-line">· {{ b }}</div>
            <div class="blocker-actions">
              <button type="button" class="btn btn-sm" @click="navigate('settings')">
                <AppIcon name="download" :size="13" /> 前往设置下载
              </button>
            </div>
          </div>
        </div>

        <div class="callout accent consent">
          <AppIcon name="shield" :size="15" class="callout-icon" />
          <div class="callout-body">
            请仅使用<b>本人</b>或已获明确授权的声音训练音色；训练期间可切换页签，但请不要关闭应用或让电脑休眠（任务会中断）。
          </div>
        </div>

        <div class="start-area">
          <button
            type="button"
            class="btn btn-primary btn-lg btn-block"
            :disabled="!canStart"
            :title="blockReason || '开始训练'"
            @click="onTrain"
          >
            <span v-if="training" class="spinner" />
            <AppIcon v-else name="train" :size="17" />
            {{ startLabel }}
          </button>
          <div class="start-hint">
            <template v-if="training">
              <span class="spinner" style="width: 11px; height: 11px" /> 预处理 → 特征提取 → 训练 → 索引 → 生成试听，全程自动完成
            </template>
            <template v-else-if="blockReason">
              <AppIcon name="alert" :size="12" /> {{ blockReason }}
            </template>
            <template v-else-if="otherRunningJobs.length">
              <AppIcon name="info" :size="12" /> 有 {{ otherRunningJobs.length }} 个后台任务运行中，同时运行可能变慢；若素材所属项目已有任务，提交会被后端拒绝并提示
            </template>
            <template v-else>
              <AppIcon name="info" :size="12" /> 训练期间会每 4 秒自动刷新保存点与模型列表
            </template>
          </div>
        </div>
      </section>
    </div>

    <!-- models -->
    <section ref="modelsSection" class="models-section">
      <div class="section-head">
        <div class="section-title">
          <AppIcon name="disc" :size="17" />
          我的模型
          <span class="count">{{ models.length }}</span>
        </div>
        <div class="row-wrap">
          <span v-if="previewing" class="badge badge-info"><span class="spinner" /> 正在生成试听…</span>
          <span class="faint tiny">每个保存点都可试听并设为当前；当前保存点会被 RVC 音色页默认选用</span>
        </div>
      </div>

      <JobProgress v-if="previewJob && previewJob.status !== 'done'" :job="previewJob" title="生成试听" compact />

      <div v-if="models.length" class="models-list">
        <article
          v-for="m in models"
          :key="m.id"
          class="model-card card"
          :class="{ highlighted: highlightModelId === m.id }"
        >
          <div class="mc-head">
            <div class="mc-avatar" :class="{ external: m.source !== 'trained' }">
              <AppIcon :name="m.source === 'trained' ? 'train' : 'disc'" :size="19" />
            </div>
            <div class="mc-info">
              <div class="mc-title-row">
                <h3 class="mc-name" :title="m.name">{{ m.name }}</h3>
                <span class="badge" :class="m.source === 'trained' ? 'badge-accent' : 'badge-neutral'">
                  {{ m.source === 'trained' ? '自训练' : '外部导入' }}
                </span>
                <span v-if="highlightModelId === m.id" class="badge badge-ok"><AppIcon name="sparkles" :size="11" /> 刚刚训练完成</span>
              </div>
              <div class="mc-meta">
                <span><AppIcon name="sparkles" :size="11" /> {{ m.checkpoints.length }} 个保存点</span>
                <span v-if="activeOf(m)"><AppIcon name="check" :size="11" /> 当前：{{ activeOf(m)?.label }}</span>
                <span v-if="m.params?.sample_rate">{{ m.params.sample_rate }} Hz</span>
                <span v-if="m.params?.f0_method">F0 {{ m.params.f0_method }}</span>
                <span>{{ formatTimeAgo(m.created_at) }}</span>
                <span v-if="m.created_at" class="faint">{{ formatDateTime(m.created_at) }}</span>
              </div>
            </div>
            <div class="mc-actions">
              <button type="button" class="btn btn-sm btn-primary" :disabled="busy" @click="useForConvert(m)">
                <AppIcon name="rvc" :size="13" /> 用它去转换
              </button>
              <button
                type="button"
                class="icon-btn danger btn-sm"
                :disabled="deleteBlocked"
                :aria-label="`删除模型 ${m.name}`"
                :title="deleteBlocked ? '任务运行中，暂不能删除模型' : '删除模型'"
                @click="deleteModel(m)"
              >
                <AppIcon name="trash" :size="14" />
              </button>
            </div>
          </div>

          <div v-if="m.checkpoints.length" class="cp-list">
            <div
              v-for="cp in m.checkpoints"
              :key="cp.id"
              class="cp-row"
              :class="{ active: cp.id === m.active_checkpoint_id }"
            >
              <div class="cp-left">
                <span class="cp-radio" :class="{ on: cp.id === m.active_checkpoint_id }" aria-hidden="true" />
                <div class="cp-info">
                  <div class="cp-label-row">
                    <span class="cp-label">{{ cp.label }}</span>
                    <span v-if="cp.id === m.active_checkpoint_id" class="badge badge-accent">当前</span>
                    <span v-if="!cp.preview_rel" class="badge badge-neutral">暂无试听</span>
                  </div>
                  <div class="cp-sub">
                    <span v-if="cp.filename" class="mono cp-file">{{ cp.filename }}</span>
                    <span v-if="cp.preview_duration" class="cp-prev-dur">试听约 {{ Math.round(cp.preview_duration) }} 秒</span>
                  </div>
                </div>
              </div>
              <div class="cp-actions">
                <button
                  v-if="cp.preview_rel"
                  type="button"
                  class="btn btn-sm"
                  :class="{ 'btn-primary': isCpPlaying(m, cp) }"
                  :aria-label="`${isCpPlaying(m, cp) ? '暂停' : '试听'} ${m.name} ${cp.label}`"
                  :title="'试听该保存点的 12 秒效果'"
                  @click="playCheckpoint(m, cp)"
                >
                  <span v-if="isCpLoading(m, cp)" class="spinner" />
                  <AppIcon v-else :name="isCpPlaying(m, cp) ? 'pause' : 'play'" :size="12" />
                  {{ isCpLoading(m, cp) ? '加载中' : isCpPlaying(m, cp) ? '暂停' : isCpPaused(m, cp) ? '继续' : '试听' }}
                </button>
                <button
                  v-else
                  type="button"
                  class="btn btn-sm"
                  :disabled="busy"
                  :title="'为该保存点生成 12 秒试听'"
                  @click="generatePreviews(m)"
                >
                  <span v-if="previewTargetModel === m.id && previewing" class="spinner" />
                  <AppIcon v-else name="sparkles" :size="12" />
                  {{ previewTargetModel === m.id && previewing ? '生成中…' : '生成试听' }}
                </button>
                <button
                  type="button"
                  class="btn btn-sm"
                  :class="cp.id === m.active_checkpoint_id ? 'btn-outline' : 'btn-primary'"
                  :disabled="busy || cp.id === m.active_checkpoint_id || activeBusyKey === `${m.id}:${cp.id}`"
                  :title="cp.id === m.active_checkpoint_id ? '已是当前保存点' : '设为当前保存点（RVC 音色页默认使用）'"
                  @click="setActive(m, cp)"
                >
                  <span v-if="activeBusyKey === `${m.id}:${cp.id}`" class="spinner" />
                  <AppIcon v-else-if="cp.id === m.active_checkpoint_id" name="check" :size="12" />
                  {{ cp.id === m.active_checkpoint_id ? '已设为当前' : '设为当前' }}
                </button>
              </div>
            </div>
          </div>
          <div v-else class="cp-empty">
            <AppIcon name="info" :size="14" />
            该模型没有可推理的保存点（G_ / D_ 是续训断点，不会被列出）。可重新训练，或把包含
            <code class="inline-code">*_e_*s.pth</code> 的模型文件夹放入模型目录后刷新。
          </div>
        </article>
      </div>

      <div v-else class="card">
        <EmptyState
          icon="sparkles"
          title="还没有训练好的模型"
          desc="完成左侧首次训练后，模型会出现在这里；每个保存点都可以试听并设为当前，然后去 RVC 音色页转换。已有模型？把模型文件夹放入模型目录后刷新即可自动扫描。"
        >
          <button type="button" class="btn" @click="navigate('settings')">
            <AppIcon name="folderOpen" :size="14" /> 查看模型目录
          </button>
        </EmptyState>
      </div>
    </section>
  </div>
</template>

<style scoped>
.train-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.inline-code {
  font-family: var(--mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(139, 125, 255, 0.14);
  color: #c4b5fd;
  border: 1px solid rgba(139, 125, 255, 0.24);
}

.intro {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 15px;
  flex-wrap: wrap;
}

.intro-icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  background: var(--accent-soft);
  border: 1px solid rgba(139, 125, 255, 0.32);
  color: #c4b5fd;
  flex: none;
}

.intro-body {
  flex: 1;
  min-width: 240px;
}

.intro-title {
  font-size: 13.5px;
  font-weight: 700;
  color: #fff;
}

.intro-desc {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.65;
  margin-top: 2px;
}

.intro-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
}

.train-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(360px, 0.95fr);
  gap: 14px;
  align-items: start;
}

/* sources */
.sources-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sources-card .section-head {
  margin-bottom: 6px;
}

.sources-card .eyebrow {
  margin-bottom: 3px;
}

.src-scroll {
  max-height: 400px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 4px;
  margin-right: -4px;
}

.src-group {
  border-radius: 12px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.32);
  overflow: hidden;
}

.src-group-head {
  padding: 8px 10px;
  border-bottom: 1px dashed var(--border);
  background: rgba(255, 255, 255, 0.022);
}

.group-check {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  font-size: 12.5px;
  font-weight: 650;
  color: var(--text);
}

.sg-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
  flex: 1;
}

.sg-count {
  font-size: 10.5px;
  color: var(--faint);
  font-weight: 500;
  white-space: nowrap;
}

.src-rows {
  display: flex;
  flex-direction: column;
}

.src-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 7px 10px;
  cursor: pointer;
  transition: background 0.14s ease;
  min-width: 0;
}

.src-row + .src-row {
  border-top: 1px solid rgba(148, 163, 184, 0.07);
}

.src-row:hover {
  background: rgba(255, 255, 255, 0.035);
}

.src-row.selected {
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.13), rgba(34, 211, 238, 0.02));
}

.src-row.busy {
  cursor: default;
}

.src-check {
  accent-color: #8b7dff;
  width: 15px;
  height: 15px;
  flex: none;
  cursor: pointer;
  margin: 0;
}

.sr-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
  flex: 1;
}

.src-row.selected .sr-label {
  color: #fff;
}

.sr-dur {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  flex: none;
}

.play-btn {
  color: #a5b4fc;
  border-color: rgba(139, 125, 255, 0.3);
  background: var(--accent-soft);
}

.src-summary {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 9px;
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
  border-color: rgba(52, 211, 153, 0.28);
  background: rgba(52, 211, 153, 0.07);
  color: #a7f3d0;
}

.src-summary.warn {
  border-color: rgba(251, 191, 36, 0.3);
  background: rgba(251, 191, 36, 0.07);
  color: #fde68a;
}

.src-summary.info {
  border-color: rgba(96, 165, 250, 0.26);
  background: rgba(96, 165, 250, 0.06);
  color: #bfdbfe;
}

/* config */
.config-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 16px 18px;
}

.config-card .section-head {
  margin-bottom: 0;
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

.config-card .eyebrow {
  margin-bottom: 3px;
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
  font-size: 10.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.chip-btn:hover:not(:disabled) {
  background: var(--accent-soft);
  border-color: rgba(139, 125, 255, 0.4);
  color: #c4b5fd;
}

.chip-btn.active {
  background: var(--accent-soft);
  border-color: rgba(139, 125, 255, 0.5);
  color: #c4b5fd;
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

.start-area {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-top: 0;
}

.start-hint {
  display: flex;
  align-items: center;
  gap: 5px;
  justify-content: center;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.5;
  text-align: center;
}

/* models */
.models-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.models-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.model-card {
  padding: 15px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
  scroll-margin-top: 90px;
}

.model-card.highlighted {
  border-color: rgba(52, 211, 153, 0.5);
  box-shadow: 0 22px 52px -30px rgba(52, 211, 153, 0.75), var(--shadow);
}

.mc-head {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.mc-avatar {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex: none;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 12px 26px -14px rgba(124, 108, 255, 0.9), inset 0 1px 0 rgba(255, 255, 255, 0.26);
}

.mc-avatar.external {
  background: linear-gradient(135deg, #334155, #1e293b);
  color: #cbd5e1;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.mc-info {
  flex: 1;
  min-width: 0;
}

.mc-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.mc-name {
  font-size: 15px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.01em;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.mc-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 3px 11px;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.mc-meta > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.mc-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.cp-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 340px;
  overflow-y: auto;
  padding-right: 3px;
}

.cp-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 11px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.34);
  transition: border-color 0.16s ease, background 0.16s ease;
  flex-wrap: wrap;
}

.cp-row:hover {
  border-color: var(--border-strong);
}

.cp-row.active {
  border-color: rgba(139, 125, 255, 0.5);
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.12), rgba(34, 211, 238, 0.03));
}

.cp-left {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
  flex: 1;
}

.cp-radio {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  border: 2px solid var(--border-strong);
  flex: none;
  position: relative;
}

.cp-radio.on {
  border-color: #a5b4fc;
}

.cp-radio.on::after {
  content: '';
  position: absolute;
  inset: 2px;
  border-radius: 50%;
  background: var(--accent-grad);
}

.cp-info {
  min-width: 0;
  flex: 1;
}

.cp-label-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.cp-label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.cp-row.active .cp-label {
  color: #fff;
}

.cp-sub {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--faint);
}

.cp-file {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 230px;
}

.cp-prev-dur {
  color: var(--faint);
}

.cp-actions {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  flex: none;
}

.cp-empty {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 11px 12px;
  border-radius: 11px;
  border: 1px dashed var(--border);
  background: rgba(7, 10, 18, 0.3);
  font-size: 12px;
  color: var(--muted);
  line-height: 1.6;
}

.cp-empty svg {
  flex: none;
  margin-top: 2px;
}

@media (max-width: 1120px) {
  .train-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .mc-head {
    flex-wrap: wrap;
  }
  .mc-actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
