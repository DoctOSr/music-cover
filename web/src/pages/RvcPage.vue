<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import JobProgress from '@/components/JobProgress.vue'
import Waveform from '@/components/Waveform.vue'
import {
  auditionProgress,
  isAuditionLoading,
  isAuditionPaused,
  isAuditionPlaying,
  stemAuditionKey,
  stopAudition,
  toggleStemAudition,
} from '@/lib/audition'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import {
  activeCheckpoint,
  convertedChildrenOf,
  defaultConvertSelection,
  F0_OPTIONS,
  findCheckpoint,
  findModel,
  findStem,
  f0Ready,
  globalRunningJobs,
  jobStatusLabel,
  rvcStatus,
  sourceStemOf,
  taskLabel,
  vocalStems,
} from '@/lib/derived'
import {
  formatDuration,
  formatTimeAgo,
  KIND_META,
  kindMeta,
  projectGradient,
  sortStems,
} from '@/lib/format'
import { app, currentProject, models, navigate, refreshState, ui } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useStemPayloads } from '@/lib/use-stem-payloads'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Model, Stem } from '@/lib/types'

const project = currentProject
const pid = computed(() => project.value?.id || null)
const allVocalStems = computed<Stem[]>(() => sortStems(vocalStems(project.value)))
const convertedStems = computed<Stem[]>(() =>
  sortStems((project.value?.stems || []).filter((s) => s.kind === 'converted')),
)
/** Waveform/audition payloads are needed for both source stems and converted results. */
const trackedStems = computed<Stem[]>(() => sortStems([...allVocalStems.value, ...convertedStems.value]))
const { entries, retry } = useStemPayloads(pid, trackedStems)

const selectedStems = ref<string[]>([])
const selectedModelId = ref('')
const selectedCheckpointId = ref('')
// Product spec: advanced params are collapsed by default; the summary line keeps current values visible.
const advancedOpen = ref(false)
const highlightIds = ref<string[]>([])
const convertedSection = ref<HTMLElement | null>(null)
const convertedPulse = ref(false)

const params = reactive({
  pitch: 0,
  index_rate: 0.75,
  protect: 0.33,
  f0_method: 'rmvpe',
})

const runner = useTaskRunner({
  task: 'convert',
  onDone(job) {
    const result = (job.result || {}) as { converted_stem_ids?: string[] }
    const ids = Array.isArray(result.converted_stem_ids) ? result.converted_stem_ids : []
    highlightIds.value = ids
    convertedPulse.value = true
    const n = ids.length || selectedStems.value.length
    toast.success(`转换完成，已生成 ${n} 个转换版本`, '已自动加入当前项目，可前往混音台试听并导出')
    void nextTick(() => {
      convertedSection.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    })
    window.setTimeout(() => (convertedPulse.value = false), 2600)
  },
})

const job = computed(() => runner.job.value)
const otherRunningJobs = computed(() => globalRunningJobs(app.state))
/** Page-local form lock: only this page's conversion task blocks editing/submitting. */
const busy = computed(() => runner.isBusy.value)
/** Destructive actions additionally wait for any other background job (bridge cannot cancel jobs). */
const deleteBlocked = computed(() => busy.value || otherRunningJobs.value.length > 0)
const hasVocalStems = computed(() => allVocalStems.value.length > 0)
const selectedSet = computed(() => new Set(selectedStems.value))

/* ------------------------------------------------------------ models & checkpoints */

const usableModels = computed(() => models.value.filter((m) => m.checkpoints.length > 0))
const noModels = computed(() => models.value.length === 0)
const noUsableModels = computed(() => usableModels.value.length === 0)
const selectedModel = computed<Model | null>(() => findModel(app.state, selectedModelId.value))
const checkpoints = computed(() => selectedModel.value?.checkpoints || [])
const selectedCheckpoint = computed(() => findCheckpoint(selectedModel.value, selectedCheckpointId.value))
const selectedIsActiveCheckpoint = computed(
  () => !!selectedModel.value && selectedModel.value.active_checkpoint_id === selectedCheckpointId.value,
)

function pickDefaultModel(preferId?: string | null): void {
  const list = usableModels.value
  if (!list.length) {
    selectedModelId.value = ''
    selectedCheckpointId.value = ''
    return
  }
  const prefer = preferId && list.find((m) => m.id === preferId)
  const current = selectedModelId.value && list.find((m) => m.id === selectedModelId.value)
  const target = prefer || current || list[0]
  if (target.id !== selectedModelId.value) selectedModelId.value = target.id
  const cp = activeCheckpoint(target)
  const existing = target.checkpoints.find((c) => c.id === selectedCheckpointId.value)
  if (!existing) selectedCheckpointId.value = cp?.id || target.checkpoints[0]?.id || ''
}

function onModelSelect(): void {
  const m = selectedModel.value
  if (!m) {
    selectedCheckpointId.value = ''
    return
  }
  const active = activeCheckpoint(m)
  selectedCheckpointId.value = active?.id || m.checkpoints[0]?.id || ''
}

watch(
  () => models.value.map((m) => `${m.id}:${m.active_checkpoint_id || ''}:${m.checkpoints.map((c) => c.id).join(',')}`).join('|') + `#${pid.value || ''}`,
  () => {
    const preferred = ui.preferredModelId
    if (preferred) ui.preferredModelId = null
    if (!selectedModelId.value || !usableModels.value.some((m) => m.id === selectedModelId.value)) {
      pickDefaultModel(preferred)
    } else {
      const m = selectedModel.value
      if (m && !m.checkpoints.some((c) => c.id === selectedCheckpointId.value)) {
        selectedCheckpointId.value = activeCheckpoint(m)?.id || m.checkpoints[0]?.id || ''
      }
    }
  },
  { immediate: true },
)

watch(selectedModelId, () => {
  // Keep the selected checkpoint valid when the user switches models.
  const m = selectedModel.value
  if (!m) {
    selectedCheckpointId.value = ''
    return
  }
  if (!m.checkpoints.some((c) => c.id === selectedCheckpointId.value)) {
    selectedCheckpointId.value = activeCheckpoint(m)?.id || m.checkpoints[0]?.id || ''
  }
})

/* ------------------------------------------------------------ source selection */

function resetSelection(): void {
  const p = project.value
  if (!p) {
    selectedStems.value = []
    return
  }
  const available = allVocalStems.value.map((s) => s.id)
  const preferred = ui.preferredRvcStemId
  ui.preferredRvcStemId = null
  if (preferred && available.includes(preferred)) {
    selectedStems.value = [preferred]
    return
  }
  const defaults = defaultConvertSelection(p).filter((id) => available.includes(id))
  selectedStems.value = defaults.length ? defaults : available
}

watch(
  pid,
  (id, old) => {
    if (old && id !== old) {
      runner.stop()
      runner.reset()
      stopAudition()
      highlightIds.value = []
    }
    resetSelection()
  },
  { immediate: true },
)

watch(
  () => allVocalStems.value.map((s) => s.id).join('|'),
  () => {
    const available = new Set(allVocalStems.value.map((s) => s.id))
    selectedStems.value = selectedStems.value.filter((id) => available.has(id))
  },
)

const selectedSourceStems = computed(() => allVocalStems.value.filter((s) => selectedSet.value.has(s.id)))

function toggleSource(stem: Stem): void {
  if (busy.value) return
  if (selectedSet.value.has(stem.id)) {
    selectedStems.value = selectedStems.value.filter((id) => id !== stem.id)
  } else {
    selectedStems.value = [...selectedStems.value, stem.id]
  }
}

function selectAllSources(): void {
  if (busy.value) return
  selectedStems.value = allVocalStems.value.map((s) => s.id)
}

function clearSources(): void {
  if (busy.value) return
  selectedStems.value = []
}

function convertedFromSource(stem: Stem): Stem[] {
  return (project.value?.stems || []).filter((s) => s.kind === 'converted' && s.source_stem_id === stem.id)
}

function convertedWithCurrentSelection(stem: Stem): Stem | null {
  if (!selectedModelId.value || !selectedCheckpointId.value) return null
  return (
    convertedFromSource(stem).find(
      (c) => c.model_id === selectedModelId.value && c.checkpoint_id === selectedCheckpointId.value,
    ) || null
  )
}

/* ------------------------------------------------------------ readiness */

const rvcReadiness = computed(() => rvcStatus(app.state, { purpose: 'convert', f0: params.f0_method }))
const blockers = computed(() => rvcReadiness.value.blockers)
const rvcEngineOk = computed(() => !!app.state?.engines?.rvc?.ok)
const indexAvailable = computed(() => !!selectedModel.value?.index_rel)
const hasIndexField = computed(() => {
  // Index rate only matters when the model ships an index file.
  return indexAvailable.value
})

const blockReason = computed(() => {
  if (!project.value) return '请先在素材库选择当前项目'
  if (!hasVocalStems.value) return '当前项目还没有可转换的人声，请先到分离台分离'
  if (noUsableModels.value) return '还没有可用的 RVC 音色模型，请先到人声训练训练一个'
  if (runner.isBusy.value) return '音色转换任务进行中…'
  if (blockers.value.length > 0) return blockers.value[0]
  if (!selectedModelId.value || !selectedCheckpointId.value) return '请选择模型与保存点'
  if (!selectedStems.value.length) return '请至少选择一条源人声'
  return ''
})
const canConvert = computed(() => !blockReason.value)
const convertLabel = computed(() => {
  if (runner.isBusy.value) return '正在转换…'
  return selectedStems.value.length ? `转换为所选音色（${selectedStems.value.length} 条）` : '转换为所选音色'
})

watch(
  () => f0Ready(app.state, params.f0_method),
  (ok) => {
    if (ok) return
    const first = F0_OPTIONS.find((o) => f0Ready(app.state, o.value))
    if (first && params.f0_method !== first.value) params.f0_method = first.value
  },
  { immediate: true },
)

function resetParams(): void {
  params.pitch = 0
  params.index_rate = 0.75
  params.protect = 0.33
  params.f0_method = 'rmvpe'
}

/* ------------------------------------------------------------ actions */

async function onSubmit(): Promise<void> {
  if (!project.value) return
  if (blockReason.value) {
    toast.warning(blockReason.value, blockers.value.length ? '可在设置页一键下载缺失资源' : undefined)
    return
  }
  stopAudition()
  highlightIds.value = []
  const stemIds = selectedSourceStems.value.map((s) => s.id)
  await runner.submit({
    project_id: project.value.id,
    stem_ids: stemIds,
    model_id: selectedModelId.value,
    checkpoint_id: selectedCheckpointId.value,
    pitch: Math.round(params.pitch),
    index_rate: Number(params.index_rate.toFixed(2)),
    protect: Number(params.protect.toFixed(2)),
    f0_method: params.f0_method,
  })
}

function playSource(stem: Stem): void {
  if (!project.value) return
  if (entries[stem.id]?.status !== 'ok') return
  void toggleStemAudition(project.value.id, stem.id, stem.label)
}

function playConverted(stem: Stem): void {
  if (!project.value) return
  void toggleStemAudition(project.value.id, stem.id, stem.label)
}

function sourceAuditionKey(stem: Stem): string {
  return project.value ? stemAuditionKey(project.value.id, stem.id) : ''
}

function isPlaying(stem: Stem): boolean {
  return isAuditionPlaying(sourceAuditionKey(stem))
}
function isPaused(stem: Stem): boolean {
  return isAuditionPaused(sourceAuditionKey(stem))
}
function isLoading(stem: Stem): boolean {
  return isAuditionLoading(sourceAuditionKey(stem))
}
function progressOf(stem: Stem): number {
  return auditionProgress(sourceAuditionKey(stem))
}

async function deleteConverted(stem: Stem): Promise<void> {
  if (!project.value) return
  if (deleteBlocked.value) {
    toast.warning('任务运行中，暂不能删除转换版本')
    return
  }
  const ok = await confirmDialog({
    title: `删除转换版本「${stem.label}」？`,
    message: '该转换版本会从项目中移除，且无法恢复；源人声不受影响。',
    confirmText: '删除版本',
    danger: true,
  })
  if (!ok) return
  stopAudition()
  try {
    await call('delete_stem', project.value.id, stem.id)
    await refreshState({ silent: true, force: true })
    highlightIds.value = highlightIds.value.filter((id) => id !== stem.id)
    toast.success(`已删除「${stem.label}」`)
  } catch {
    /* call() already toasted */
  }
}

function relationOf(stem: Stem): string {
  const src = sourceStemOf(project.value, stem)
  const model = findModel(app.state, stem.model_id)
  const cp = findCheckpoint(model, stem.checkpoint_id)
  const parts = [stem.model_label || model?.name || '', cp?.label || ''].filter(Boolean)
  return `由「${src?.label || '源人声已删除'}」转换${parts.length ? ' · ' + parts.join(' · ') : ''}`
}

function f0Label(v: string): string {
  const o = F0_OPTIONS.find((x) => x.value === v)
  return o ? `${o.label} · ${o.desc}` : v
}

function rangeFill(value: number, min: number, max: number): string {
  const pct = max > min ? ((value - min) / (max - min)) * 100 : 0
  return `${Math.min(100, Math.max(0, pct))}%`
}

function pitchLabel(v: number): string {
  const n = Math.round(v)
  return `${n > 0 ? '+' : ''}${n} 半音`
}

const recentTasks = computed(() =>
  (app.state?.recent_jobs || []).filter((j) => ['convert', 'preview_checkpoints'].includes(j.task)).slice(0, 6),
)

function recentBadgeClass(status: string): string {
  if (status === 'done') return 'badge-ok'
  if (status === 'error') return 'badge-danger'
  return 'badge-info'
}

function recentsError(t: { status: string; message?: string; error?: string | null }): string {
  if (t.status !== 'error') return ''
  return t.error || t.message || '任务失败'
}

function recentSourceLabel(t: { message?: string; stage?: string }): string {
  return (t.message || t.stage || '').trim()
}

onMounted(() => {
  void runner.resume()
})
</script>

<template>
  <div class="rvc-page">
    <!-- No project -->
    <div v-if="!project" class="card">
      <EmptyState
        icon="rvc"
        title="还没有当前项目"
        desc="RVC 音色会作用于「当前项目」。先到素材库导入并分离一首歌，再回来换声。"
      >
        <button type="button" class="btn btn-primary" @click="navigate('library')">
          <AppIcon name="library" :size="15" /> 去素材库
        </button>
      </EmptyState>
    </div>

    <template v-else>
      <!-- project context -->
      <section class="proj-card card">
        <div class="proj-thumb" :style="{ background: projectGradient(project.name) }">
          <AppIcon name="rvc" :size="22" />
        </div>
        <div class="proj-info">
          <div class="proj-title-row">
            <h2 class="proj-name">{{ project.name }}</h2>
            <span class="badge" :class="hasVocalStems ? 'badge-ok' : 'badge-warn'">
              {{ hasVocalStems ? `${allVocalStems.length} 条可转换人声` : '尚无人声' }}
            </span>
          </div>
          <div class="proj-meta">
            <span><AppIcon name="clock" :size="12" /> {{ formatDuration(project.source?.duration) }}</span>
            <span v-if="project.source?.filename" class="proj-file">{{ project.source.filename }}</span>
            <span v-if="convertedStems.length">已生成 {{ convertedStems.length }} 条转换轨</span>
          </div>
        </div>
        <div class="proj-actions">
          <button type="button" class="btn btn-sm" @click="navigate('separate')">
            <AppIcon name="separate" :size="14" /> 分离台
          </button>
          <button type="button" class="btn btn-sm btn-primary" @click="navigate('mixer')">
            <AppIcon name="mixer" :size="14" /> 去混音台
          </button>
        </div>
      </section>

      <!-- Empty: no vocal stems -->
      <div v-if="!hasVocalStems" class="card">
        <EmptyState
          icon="separate"
          title="先把这首歌分离成人声和伴奏"
          desc="RVC 音色只能转换人声类音轨（vocals / speaker / chorus）。当前项目还没有人声片段，请先到分离台完成分离。"
        >
          <button type="button" class="btn btn-primary" @click="navigate('separate')">
            <AppIcon name="separate" :size="15" /> 去分离台
          </button>
          <button type="button" class="btn" @click="navigate('mixer')">
            <AppIcon name="mixer" :size="14" /> 去混音台
          </button>
        </EmptyState>
      </div>

      <template v-else>
        <!-- job progress -->
        <JobProgress v-if="job" :job="job" title="音色转换任务" />

        <div class="rvc-grid">
          <!-- left: sources -->
          <section class="card card-pad source-panel">
            <div class="section-head">
              <div>
                <div class="eyebrow">STEP 1 · 源人声</div>
                <div class="panel-title"><AppIcon name="waveform" :size="17" /> 选择本次要转换的人声</div>
              </div>
              <div class="row-wrap">
                <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="selectAllSources">全选</button>
                <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="clearSources">清空</button>
              </div>
            </div>
            <div class="panel-sub" style="margin-bottom: 10px">
              可多选；<code class="inline-code">vocals</code> / <code class="inline-code">speaker</code> /
              <code class="inline-code">chorus</code> 可转换，转换后的音轨不能再次作为源。
            </div>

            <div class="source-list">
              <div
                v-for="s in allVocalStems"
                :key="s.id"
                class="source-card"
                :class="{ selected: selectedSet.has(s.id), busy }"
                @click="toggleSource(s)"
              >
                <div class="src-head">
                  <input
                    type="checkbox"
                    class="src-check"
                    :checked="selectedSet.has(s.id)"
                    :disabled="busy"
                    :aria-label="`选择 ${s.label}`"
                    @click.stop
                    @change="toggleSource(s)"
                  />
                  <span
                    class="kind-badge"
                    :style="{
                      color: kindMeta(s.kind).color,
                      background: `${kindMeta(s.kind).color}1f`,
                      borderColor: `${kindMeta(s.kind).color}45`,
                    }"
                  >
                    <span class="kd-dot" />{{ kindMeta(s.kind).label }}
                  </span>
                  <span class="src-label" :title="s.label">{{ s.label }}</span>
                  <span class="src-dur"><AppIcon name="clock" :size="11" /> {{ formatDuration(s.duration) }}</span>
                  <button
                    type="button"
                    class="icon-btn btn-sm play-btn"
                    :class="{ accent: isPlaying(s) || isPaused(s) }"
                    :disabled="entries[s.id]?.status !== 'ok'"
                    :aria-label="`${isPlaying(s) ? '暂停' : '试听'} ${s.label}`"
                    :title="entries[s.id]?.status === 'error' ? '音频加载失败' : '试听源人声'"
                    @click.stop="playSource(s)"
                  >
                    <span v-if="isLoading(s)" class="spinner" style="width: 11px; height: 11px" />
                    <AppIcon v-else :name="isPlaying(s) ? 'pause' : 'play'" :size="12" />
                  </button>
                </div>
                <div class="src-wave">
                  <Waveform
                    v-if="entries[s.id]?.status === 'ok'"
                    :peaks="entries[s.id]?.peaks || []"
                    :progress="progressOf(s)"
                    :height="38"
                    :accent="kindMeta(s.kind).color"
                    :accent2="kindMeta(s.kind).color2"
                  />
                  <div v-else-if="entries[s.id]?.status === 'error'" class="src-wave-err">
                    <AppIcon name="alert" :size="13" /> 波形/试听加载失败
                    <button type="button" class="inline-link" @click.stop="retry(s)">重试</button>
                  </div>
                  <div v-else class="skeleton" style="height: 34px; width: 100%" />
                </div>
                <div v-if="convertedFromSource(s).length" class="src-converted">
                  <AppIcon name="sparkles" :size="12" />
                  <span>已转换：</span>
                  <span v-for="c in convertedFromSource(s)" :key="c.id" class="conv-chip">
                    → {{ c.model_label || c.label }}
                  </span>
                  <span v-if="convertedWithCurrentSelection(s)" class="badge badge-warn">当前选择已转换，重复转换将替换</span>
                </div>
              </div>
            </div>

            <div class="src-foot">
              <AppIcon name="info" :size="12" />
              已选 {{ selectedStems.length }} / {{ allVocalStems.length }} 条源人声；
              同一源人声 + 同一模型的重复转换会替换旧版本，不同模型的结果可以并存。
            </div>
          </section>

          <!-- right: model + params + convert / training guidance -->
          <div class="rvc-side">
            <!-- No models / no usable checkpoints guidance -->
            <section v-if="noUsableModels" class="card card-pad guidance-card">
              <div class="guidance-art" aria-hidden="true">
                <div class="ga-orb"><AppIcon name="rvc" :size="26" /></div>
              </div>
              <div class="eyebrow">NEED A VOICE · 还缺一个音色</div>
              <h3 class="guidance-title">{{ noModels ? '还没有可用的 RVC 音色模型' : '模型里没有可用的保存点' }}</h3>
              <p class="guidance-desc">
                {{
                  noModels
                    ? 'RVC 音色需要先用干净人声训练（约 10–30 分钟），或把已有模型文件夹放入模型目录后刷新。训练完成后，每个保存点都可以试听并设为当前。'
                    : '当前模型目录里的文件不是可推理的保存点（G_ / D_ 开头的断点是续训文件，不会列出）。请重新训练，或换一个包含 *_e_*s.pth 的模型。'
                }}
              </p>
              <div class="guidance-actions">
                <button type="button" class="btn btn-primary btn-lg" @click="navigate('train')">
                  <AppIcon name="train" :size="17" /> 去人声训练
                </button>
                <button type="button" class="btn" @click="navigate('settings')">
                  <AppIcon name="folderOpen" :size="15" /> 查看模型目录
                </button>
              </div>
              <div class="guidance-hint">
                已有模型？把模型文件夹放进 RVC 模型目录（设置页可查看路径并打开），然后刷新状态或重新打开应用即可自动扫描。
              </div>
            </section>

            <template v-else>
              <section class="card card-pad config-card">
                <div class="section-head">
                  <div>
                    <div class="eyebrow">STEP 2 · 音色与保存点</div>
                    <div class="panel-title"><AppIcon name="sparkles" :size="17" /> 选择目标音色</div>
                  </div>
                  <button type="button" class="btn btn-sm btn-ghost" @click="navigate('train')">
                    <AppIcon name="plus" :size="13" /> 训练新音色
                  </button>
                </div>

                <div class="field">
                  <label class="field-label" for="rvc-model">模型 <span class="opt">来自模型目录，实时扫描</span></label>
                  <select id="rvc-model" v-model="selectedModelId" class="select" :disabled="busy" @change="onModelSelect">
                    <option v-for="m in usableModels" :key="m.id" :value="m.id">
                      {{ m.name }} · 当前 {{ activeCheckpoint(m)?.label || '—' }}
                    </option>
                  </select>
                  <div v-if="selectedModel" class="model-facts">
                    <span class="badge badge-neutral">{{ selectedModel.source === 'trained' ? '自训练' : '外部导入' }}</span>
                    <span class="badge badge-neutral">{{ selectedModel.checkpoints.length }} 个保存点</span>
                    <span class="badge" :class="selectedModel.index_rel ? 'badge-ok' : 'badge-neutral'">
                      {{ selectedModel.index_rel ? '含索引文件' : '无索引文件' }}
                    </span>
                    <span v-if="selectedModel.params?.sample_rate" class="faint tiny">
                      {{ selectedModel.params.sample_rate }} Hz · {{ selectedModel.params.f0_method || 'rmvpe' }}
                    </span>
                  </div>
                </div>

                <div class="field">
                  <label class="field-label" for="rvc-ckpt">
                    保存点 <span class="opt">当前生效：{{ activeCheckpoint(selectedModel)?.label || '—' }}</span>
                  </label>
                  <select id="rvc-ckpt" v-model="selectedCheckpointId" class="select" :disabled="busy">
                    <option v-for="c in checkpoints" :key="c.id" :value="c.id">
                      {{ c.label }}{{ c.id === selectedModel?.active_checkpoint_id ? '（当前）' : '' }}
                    </option>
                  </select>
                  <div class="field-hint">
                    保存点不同，音色与咬字会有差异；可在「人声训练」页逐个试听后设为当前。
                    <template v-if="selectedIsActiveCheckpoint"> 当前选中的就是模型默认保存点。</template>
                  </div>
                </div>

                <div class="params-head">
                  <div class="panel-title" style="font-size: 13px"><AppIcon name="sliders" :size="15" /> 高级参数</div>
                  <div class="row-wrap">
                    <button type="button" class="btn btn-sm btn-ghost" :disabled="busy" @click="resetParams">恢复默认</button>
                    <button
                      type="button"
                      class="btn btn-sm btn-ghost"
                      :aria-expanded="advancedOpen"
                      @click="advancedOpen = !advancedOpen"
                    >
                      {{ advancedOpen ? '收起' : '展开' }}
                      <AppIcon name="chevronDown" :size="13" :class="{ rot: advancedOpen }" />
                    </button>
                  </div>
                </div>
                <div v-if="!advancedOpen" class="param-summary">
                  <span>变调 {{ pitchLabel(params.pitch) }}</span>
                  <span>索引相似度 {{ params.index_rate.toFixed(2) }}</span>
                  <span>清辅音保护 {{ params.protect.toFixed(2) }}</span>
                  <span>F0 {{ params.f0_method }}</span>
                </div>

                <div v-if="advancedOpen" class="params-body">
                  <div class="param-row">
                    <div class="param-head">
                      <label class="field-label" for="rvc-pitch">变调 <span class="opt">Pitch</span></label>
                      <span class="param-value num">{{ pitchLabel(params.pitch) }}</span>
                    </div>
                    <div class="param-control">
                      <input
                        id="rvc-pitch"
                        v-model.number="params.pitch"
                        class="range"
                        type="range"
                        min="-24"
                        max="24"
                        step="1"
                        :style="{ '--fill': rangeFill(params.pitch, -24, 24) }"
                        :disabled="busy"
                      />
                      <div class="param-quick">
                        <button type="button" class="chip-btn" :disabled="busy" @click="params.pitch = -12">-12 女→男</button>
                        <button type="button" class="chip-btn" :disabled="busy" @click="params.pitch = 0">0 原调</button>
                        <button type="button" class="chip-btn" :disabled="busy" @click="params.pitch = 12">+12 男→女</button>
                      </div>
                    </div>
                    <div class="field-hint">默认 0；男声转女声可试 +12，女声转男声可试 -12，调整过大可能失真。</div>
                  </div>

                  <div class="param-row">
                    <div class="param-head">
                      <label class="field-label" for="rvc-index">索引相似度 <span class="opt">Index Rate</span></label>
                      <span class="param-value num">{{ params.index_rate.toFixed(2) }}</span>
                    </div>
                    <input
                      id="rvc-index"
                      v-model.number="params.index_rate"
                      class="range"
                      type="range"
                      min="0"
                      max="1"
                      step="0.01"
                      :style="{ '--fill': rangeFill(params.index_rate, 0, 1) }"
                      :disabled="busy || !hasIndexField"
                    />
                    <div class="field-hint">
                      <template v-if="hasIndexField">越高越接近目标音色，过高可能带杂音或咬字不清；默认 0.75。</template>
                      <template v-else>当前模型没有索引文件，索引相似度不会生效（保持默认即可）。</template>
                    </div>
                  </div>

                  <div class="param-row">
                    <div class="param-head">
                      <label class="field-label" for="rvc-protect">清辅音保护 <span class="opt">Protect</span></label>
                      <span class="param-value num">{{ params.protect.toFixed(2) }}</span>
                    </div>
                    <input
                      id="rvc-protect"
                      v-model.number="params.protect"
                      class="range"
                      type="range"
                      min="0"
                      max="0.5"
                      step="0.01"
                      :style="{ '--fill': rangeFill(params.protect, 0, 0.5) }"
                      :disabled="busy"
                    />
                    <div class="field-hint">保护呼吸、齿音等清辅音；越高越自然，但过高会「不像」目标音色。默认 0.33。</div>
                  </div>

                  <div class="param-row">
                    <div class="param-head">
                      <label class="field-label" for="rvc-f0">音高提取算法 <span class="opt">F0 Method</span></label>
                    </div>
                    <select id="rvc-f0" v-model="params.f0_method" class="select" :disabled="busy">
                      <option
                        v-for="o in F0_OPTIONS"
                        :key="o.value"
                        :value="o.value"
                        :disabled="!f0Ready(app.state, o.value)"
                      >
                        {{ f0Label(o.value) }}{{ f0Ready(app.state, o.value) ? '' : '（未下载）' }}
                      </option>
                    </select>
                    <div class="field-hint">rmvpe 最稳、推荐；fcpe 更快、占用低。当前版本仅支持 rmvpe / fcpe。</div>
                  </div>
                </div>

                <div v-if="blockers.length" class="callout warn">
                  <AppIcon name="alert" :size="16" class="callout-icon" />
                  <div class="callout-body">
                    <div class="callout-title">RVC 运行环境未就绪，暂时无法转换</div>
                    <div v-for="b in blockers" :key="b" class="blocker-line">· {{ b }}</div>
                    <div class="blocker-actions">
                      <button type="button" class="btn btn-sm" @click="navigate('settings')">
                        <AppIcon name="download" :size="13" /> 前往设置下载
                      </button>
                      <button type="button" class="btn btn-sm" @click="navigate('train')">
                        <AppIcon name="train" :size="13" /> 去人声训练
                      </button>
                    </div>
                  </div>
                </div>

                <div class="start-area">
                  <button
                    type="button"
                    class="btn btn-primary btn-lg btn-block"
                    :disabled="!canConvert"
                    :title="blockReason || '开始转换'"
                    @click="onSubmit"
                  >
                    <span v-if="runner.isBusy.value" class="spinner" />
                    <AppIcon v-else name="wand" :size="17" />
                    {{ convertLabel }}
                  </button>
                  <div class="start-hint">
                    <template v-if="runner.isBusy.value">
                      <span class="spinner" style="width: 11px; height: 11px" /> 正在转换，可切换页签，任务会在后台继续
                    </template>
                    <template v-else-if="blockReason">
                      <AppIcon name="alert" :size="12" /> {{ blockReason }}
                    </template>
                    <template v-else-if="otherRunningJobs.length">
                      <AppIcon name="info" :size="12" /> 有 {{ otherRunningJobs.length }} 个后台任务运行中，同时运行可能变慢；若当前项目已有任务，提交会被后端拒绝并提示
                    </template>
                    <template v-else>
                      <AppIcon name="info" :size="12" /> 转换只改音色，不改歌词、旋律与时长；转换后可去混音台试听
                    </template>
                  </div>
                </div>
              </section>
            </template>
          </div>
        </div>

        <!-- converted results -->
        <section v-if="convertedStems.length || highlightIds.length" ref="convertedSection" class="converted-section">
          <div class="section-head">
            <div class="section-title">
              <AppIcon name="wand" :size="17" />
              转换结果
              <span class="count">{{ convertedStems.length }}</span>
              <span v-if="convertedPulse" class="badge badge-ok pulse-badge"><AppIcon name="sparkles" :size="11" /> 刚刚生成</span>
            </div>
            <div class="row-wrap">
              <span class="stems-note"><AppIcon name="info" :size="12" /> 转换轨已加入当前项目，混音台会默认静音对应源人声</span>
              <button type="button" class="btn btn-sm btn-primary" @click="navigate('mixer')">
                <AppIcon name="mixer" :size="13" /> 去混音台试听 / 导出
              </button>
            </div>
          </div>
          <div class="conv-grid">
            <article
              v-for="c in convertedStems"
              :key="c.id"
              class="conv-card card"
              :class="{ highlighted: highlightIds.includes(c.id) }"
            >
              <div class="conv-head">
                <div class="conv-title-wrap">
                  <span
                    class="kind-badge"
                    :style="{
                      color: KIND_META.converted.color,
                      background: `${KIND_META.converted.color}1f`,
                      borderColor: `${KIND_META.converted.color}45`,
                    }"
                  >
                    <span class="kd-dot" />转换轨
                  </span>
                  <span v-if="highlightIds.includes(c.id)" class="badge badge-ok">本次生成</span>
                </div>
                <div class="row" style="gap: 6px">
                  <button
                    type="button"
                    class="btn btn-sm"
                    :class="{ 'btn-primary': isPlaying(c) }"
                    :aria-label="`${isPlaying(c) ? '暂停' : '试听'} ${c.label}`"
                    @click="playConverted(c)"
                  >
                    <span v-if="isLoading(c)" class="spinner" />
                    <AppIcon v-else :name="isPlaying(c) ? 'pause' : 'play'" :size="12" />
                    {{ isLoading(c) ? '解码中' : isPlaying(c) ? '暂停' : isPaused(c) ? '继续' : '试听' }}
                  </button>
                  <button
                    type="button"
                    class="icon-btn danger btn-sm"
                    :disabled="deleteBlocked"
                    :aria-label="`删除 ${c.label}`"
                    :title="deleteBlocked ? '任务运行中，暂不能删除' : '删除此转换版本'"
                    @click="deleteConverted(c)"
                  >
                    <AppIcon name="trash" :size="14" />
                  </button>
                </div>
              </div>
              <div class="conv-label" :title="c.label">{{ c.label }}</div>
              <Waveform
                :peaks="entries[c.id]?.peaks || []"
                :progress="progressOf(c)"
                :height="42"
                :accent="KIND_META.converted.color"
                :accent2="KIND_META.converted.color2"
                :loading="!entries[c.id] || entries[c.id]?.status === 'loading'"
                :aria-label="`${c.label} 波形`"
              />
              <div class="conv-meta">
                <span class="conv-rel"><AppIcon name="link" :size="12" /> {{ relationOf(c) }}</span>
                <span class="conv-dur"><AppIcon name="clock" :size="12" /> {{ formatDuration(c.duration) }}</span>
              </div>
            </article>
          </div>
        </section>

        <!-- recent tasks -->
        <section class="card card-pad recent-card">
          <div class="section-head">
            <div class="section-title">
              <AppIcon name="clock" :size="16" />
              最近任务
              <span class="count">{{ recentTasks.length }}</span>
            </div>
            <span class="faint tiny">转换失败时保留错误信息，便于排查</span>
          </div>
          <div v-if="recentTasks.length" class="recent-list">
            <div v-for="t in recentTasks" :key="t.id" class="recent-row" :class="{ failed: t.status === 'error' }">
              <div class="rr-icon" :class="t.status">
                <span v-if="t.status === 'running' || t.status === 'queued'" class="spinner" style="width: 12px; height: 12px" />
                <AppIcon v-else-if="t.status === 'error'" name="alert" :size="14" />
                <AppIcon v-else name="check" :size="14" :stroke-width="2.3" />
              </div>
              <div class="rr-body">
                <div class="rr-title-row">
                  <span class="rr-title">{{ taskLabel(t.task) }}</span>
                  <span class="badge" :class="recentBadgeClass(t.status)">{{ jobStatusLabel(t.status) }}</span>
                  <span class="rr-time">{{ formatTimeAgo(t.updated_at || t.created_at) }}</span>
                </div>
                <div v-if="t.status === 'error'" class="rr-error"><AppIcon name="alert" :size="12" /> {{ recentsError(t) }}</div>
                <div v-else-if="recentSourceLabel(t)" class="rr-msg">
                  {{ recentSourceLabel(t) }}
                  <span v-if="t.status === 'running'" class="num"> · {{ Math.round(t.progress || 0) }}%</span>
                </div>
                <div v-if="t.status === 'running' || t.status === 'queued'" class="progress thin" style="margin-top: 5px">
                  <div class="progress-bar running" :style="{ width: `${Math.max(4, t.progress || 0)}%` }" />
                </div>
              </div>
            </div>
          </div>
          <div v-else class="recent-empty">
            <AppIcon name="clock" :size="15" /> 暂无转换任务记录。提交转换后，任务状态与失败原因会保留在这里。
          </div>
        </section>

        <div class="rvc-foot">
          <AppIcon name="shield" :size="13" />
          <span>请仅使用本人或已获授权的声音训练与转换音色；转换只改变音色，不改变歌词、旋律与时长。</span>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.rvc-page {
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

.proj-card {
  display: flex;
  align-items: center;
  gap: 13px;
  padding: 14px 16px;
  flex-wrap: wrap;
}

.proj-thumb {
  width: 46px;
  height: 46px;
  border-radius: 13px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: 0 12px 26px -14px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.proj-info {
  flex: 1;
  min-width: 220px;
}

.proj-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.proj-name {
  font-size: 16.5px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.015em;
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.proj-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.proj-meta > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.proj-file {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--faint);
}

.proj-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: none;
}

.rvc-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(340px, 0.82fr);
  gap: 14px;
  align-items: start;
}

/* sources */
.source-panel {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.source-panel .section-head {
  margin-bottom: 6px;
}

.source-panel .eyebrow {
  margin-bottom: 3px;
}

.source-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.source-card {
  position: relative;
  border-radius: 13px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.36);
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
}

.source-card:hover {
  border-color: var(--border-strong);
  background: rgba(255, 255, 255, 0.035);
}

.source-card.selected {
  border-color: rgba(139, 125, 255, 0.52);
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.12), rgba(34, 211, 238, 0.03));
  box-shadow: inset 0 0 0 1px rgba(139, 125, 255, 0.14);
}

.source-card.busy {
  cursor: default;
}

.src-head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.src-check {
  accent-color: #8b7dff;
  width: 16px;
  height: 16px;
  flex: none;
  cursor: pointer;
  margin: 0;
}

.src-label {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
  flex: 1;
}

.source-card.selected .src-label {
  color: #fff;
}

.src-dur {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  flex: none;
}

.play-btn {
  color: #a5b4fc;
  border-color: rgba(139, 125, 255, 0.32);
  background: var(--accent-soft);
}

.play-btn:hover:not(:disabled) {
  background: rgba(139, 125, 255, 0.24);
}

.src-wave {
  padding-left: 24px;
  min-height: 34px;
  display: flex;
  align-items: center;
}

.src-wave-err {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: #fda4af;
}

.src-converted {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  padding-left: 24px;
  font-size: 11px;
  color: #a5b4fc;
}

.conv-chip {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 7px;
  border-radius: 6px;
  background: rgba(34, 211, 238, 0.1);
  border: 1px solid rgba(34, 211, 238, 0.28);
  color: #67e8f9;
  font-weight: 600;
  font-size: 10.5px;
}

.inline-link {
  border: none;
  background: transparent;
  color: #a5b4fc;
  font-size: inherit;
  font-weight: 600;
  padding: 0;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.src-foot {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 6px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.6;
}

.src-foot svg {
  flex: none;
  margin-top: 2px;
}

/* side */
.rvc-side {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.config-card {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.config-card .section-head {
  margin-bottom: 0;
}

.config-card .eyebrow {
  margin-bottom: 3px;
}

.model-facts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 2px;
}

.params-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 11px;
  border-top: 1px dashed var(--border);
  flex-wrap: wrap;
}

.params-head .rot {
  transform: rotate(180deg);
  transition: transform 0.16s ease;
}

.param-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  font-size: 11.5px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.params-body {
  display: flex;
  flex-direction: column;
  gap: 13px;
  animation: fadeUp 0.2s ease both;
}

.param-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.param-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.param-value {
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 700;
  color: #c4b5fd;
}

.param-quick {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  margin-top: 2px;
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

.start-area {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 2px;
}

.start-hint {
  display: flex;
  align-items: center;
  gap: 5px;
  justify-content: center;
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.5;
  text-align: center;
}

/* guidance */
.guidance-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
  align-items: flex-start;
}

.guidance-art {
  width: 100%;
  height: 92px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background:
    radial-gradient(180px 90px at 50% 120%, rgba(139, 125, 255, 0.35), transparent),
    linear-gradient(135deg, rgba(139, 125, 255, 0.14), rgba(34, 211, 238, 0.06));
  border: 1px solid rgba(139, 125, 255, 0.26);
  margin-bottom: 4px;
}

.ga-orb {
  width: 54px;
  height: 54px;
  border-radius: 17px;
  display: grid;
  place-items: center;
  color: #fff;
  background: var(--accent-grad);
  box-shadow: 0 18px 40px -16px rgba(124, 108, 255, 0.9), inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

.guidance-title {
  font-size: 17px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.015em;
  line-height: 1.4;
}

.guidance-desc {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.7;
}

.guidance-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 4px;
}

.guidance-hint {
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.6;
  padding-top: 9px;
  border-top: 1px dashed var(--border);
  width: 100%;
}

/* converted results */
.converted-section {
  margin-top: 2px;
}

.stems-note {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
}

.pulse-badge {
  animation: pulse-soft 1.6s ease-in-out infinite;
}

.conv-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}

.conv-card {
  padding: 13px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.conv-card.highlighted {
  border-color: rgba(52, 211, 153, 0.5);
  box-shadow: 0 20px 46px -28px rgba(52, 211, 153, 0.7), var(--shadow);
}

.conv-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.conv-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.conv-label {
  font-size: 13.5px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.005em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conv-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--muted);
}

.conv-rel {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #a5b4fc;
  line-height: 1.5;
  word-break: break-word;
}

.conv-dur {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-variant-numeric: tabular-nums;
  flex: none;
}

/* recent */
.recent-card {
  padding: 16px 18px;
}

.recent-card .section-head {
  margin-bottom: 10px;
}

.recent-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.recent-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.32);
}

.recent-row.failed {
  border-color: rgba(251, 113, 133, 0.3);
  background: rgba(251, 113, 133, 0.06);
}

.rr-icon {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--ok-soft);
  color: #6ee7b7;
  margin-top: 1px;
}

.rr-icon.running,
.rr-icon.queued {
  background: var(--info-soft);
  color: #93c5fd;
}

.rr-icon.error {
  background: var(--danger-soft);
  color: #fda4af;
}

.rr-body {
  flex: 1;
  min-width: 0;
}

.rr-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.rr-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.rr-time {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--faint);
  white-space: nowrap;
}

.rr-msg {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
  word-break: break-word;
}

.rr-error {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  margin-top: 2px;
  font-size: 11.5px;
  color: #fda4af;
  line-height: 1.5;
  word-break: break-word;
}

.rr-error svg {
  flex: none;
  margin-top: 2px;
}

.recent-empty {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--faint);
  padding: 4px 0;
}

.rvc-foot {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  padding: 0 4px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.6;
}

.rvc-foot svg {
  flex: none;
  margin-top: 2px;
}

@media (max-width: 1120px) {
  .rvc-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .conv-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .src-wave,
  .src-converted {
    padding-left: 0;
  }
}
</style>
