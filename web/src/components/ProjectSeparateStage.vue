<script setup lang="ts">
/** Project detail "分离" stage: options + (re)separate + job progress/log + stem cards. */
import { computed, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import JobProgress from './JobProgress.vue'
import SeparateOptions from './SeparateOptions.vue'
import StemCard from './StemCard.vue'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import {
  convertedCheckpointName,
  convertedChildrenOf,
  convertedSourceIds,
  convertedToneName,
  diarizationStatus,
  findStem,
  uvrBlockers,
} from '@/lib/derived'
import { formatDuration, sortStems, stemAbsPath } from '@/lib/format'
import { stopAudition } from '@/lib/audition'
import { runningJobCount } from '@/lib/job-center'
import {
  hasBackend,
  navigateTo,
  refreshState,
  setStage,
  state,
} from '@/lib/store'
import { toast } from '@/lib/toast'
import { useStemPayloads } from '@/lib/use-stem-payloads'
import { useTaskRunner } from '@/lib/use-task-runner'
import { DEFAULT_SEPARATE_OPTIONS } from '@/lib/tool-session'
import type { Job, Project, SeparationOptions, Stem } from '@/lib/types'

const props = defineProps<{ project: Project }>()

const pid = computed(() => props.project.id)
const stems = computed<Stem[]>(() => sortStems(props.project.stems || []))
const { entries, retry } = useStemPayloads(pid, stems)

const options = ref<SeparationOptions>({ ...DEFAULT_SEPARATE_OPTIONS })
const diar = computed(() => diarizationStatus(state.value))
const diarReady = computed(() => diar.value.ready)
const blockers = computed(() => uvrBlockers(state.value, options.value))
const hasStems = computed(() => stems.value.length > 0)
const convertedCount = computed(() => stems.value.filter((s) => s.kind === 'converted').length)
const vocalCount = computed(() => stems.value.filter((s) => ['vocals', 'speaker', 'chorus'].includes(s.kind)).length)
const otherJobs = computed(() => runningJobCount())

function loadOptions(): void {
  const o = props.project.options || {}
  const model = o.vocal_model
  options.value = {
    vocal_model: model === 'kim' || model === 'karaoke' || model === 'hq3' ? model : 'hq3',
    dereverb: o.dereverb !== false,
    denoise: o.denoise !== false,
    multi_singer: !!o.multi_singer && diarReady.value,
  }
}

watch(
  () => props.project.id,
  () => loadOptions(),
  { immediate: true },
)

watch(diarReady, (ready) => {
  if (!ready && options.value.multi_singer) options.value = { ...options.value, multi_singer: false }
})

const runner = useTaskRunner({
  task: 'separate',
  onDone(job) {
    const res = (job.result || {}) as { stem_ids?: string[] }
    const n = Array.isArray(res.stem_ids) ? res.stem_ids.length : stems.value.length
    toast.success(`分离完成，已生成 ${n} 个音频片段`, '中间文件已自动清理，只保留最终结果')
  },
})

const job = computed(() => runner.job.value)
const busy = computed(() => runner.isBusy.value)
const actionsLocked = computed(() => busy.value || otherJobs.value > 0)

const startBlockReason = computed(() => {
  if (!hasBackend.value) return '本地后端未就绪'
  if (busy.value) return '分离任务进行中…'
  if (blockers.value.length) return blockers.value[0]
  return ''
})
const canStart = computed(() => !startBlockReason.value)
const startLabel = computed(() => {
  if (busy.value) return '正在分离…'
  return hasStems.value ? '重新分离' : '开始分离'
})

async function onStart(): Promise<void> {
  if (startBlockReason.value) {
    toast.warning(startBlockReason.value, blockers.value.length ? '可在设置页一键下载缺失模型' : undefined)
    return
  }
  if (hasStems.value) {
    const ok = await confirmDialog({
      title: '重新分离会清空当前结果',
      message: `当前项目已有 ${stems.value.length} 个音频片段${convertedCount.value ? `（含 ${convertedCount.value} 个转换版本）` : ''}。\n\n重新分离会删除全部旧片段并重新生成伴奏与人声；原曲会保留，但当前分离结果与转换版本无法恢复。\n\n确定继续？`,
      confirmText: '重新分离',
      danger: true,
    })
    if (!ok) return
  }
  stopAudition()
  await runner.submit({
    project_id: props.project.id,
    options: { ...options.value, multi_singer: options.value.multi_singer && diarReady.value },
  })
}

function sourceLabelOf(stem: Stem): string {
  return findStem(props.project, stem.source_stem_id)?.label || ''
}
function modelLabelOf(stem: Stem): string {
  // Converted title already shows the tone name; the secondary line only carries the checkpoint.
  return convertedCheckpointName(stem, state.value)
}
function childrenOf(stem: Stem): Stem[] {
  return convertedChildrenOf(props.project, stem.id)
}

async function onDeleteStem(stem: Stem): Promise<void> {
  if (actionsLocked.value) {
    toast.warning('任务运行中或音频加载中，暂不能删除音频片段')
    return
  }
  const kids = childrenOf(stem)
  const titleName = stem.kind === 'converted' ? convertedToneName(stem) : stem.label
  let msg = '该音频文件会从项目与磁盘移除，且无法恢复。'
  if (kids.length > 0) msg = `删除后，由它转换出的 ${kids.length} 个版本也会一并删除，且无法恢复。`
  else if (stem.kind === 'converted') msg = '该转换版本会从项目中移除，且无法恢复；源人声不受影响。'
  const ok = await confirmDialog({ title: `删除音频片段「${titleName}」？`, message: msg, confirmText: '删除片段', danger: true })
  if (!ok) return
  stopAudition()
  try {
    await call('delete_stem', props.project.id, stem.id)
    await refreshState({ silent: true, force: true })
    toast.success(`已删除「${titleName}」`)
  } catch {
    /* call() already toasted */
  }
}

async function onReveal(stem: Stem): Promise<void> {
  const abs = stemAbsPath(state.value.workspace, props.project.id, stem)
  try {
    const ok = await call<boolean>('reveal', abs)
    if (ok === false) toast.warning('无法在文件夹中显示', '文件可能已被移动：' + abs)
    else toast.success('已在文件夹中显示', abs)
  } catch {
    /* call() already toasted */
  }
}

function goVoice(stem?: Stem): void {
  void stem
  setStage('voice')
}
function goMixer(): void {
  setStage('mixer')
}

onMounted(() => {
  void runner.resume()
})
</script>

<template>
  <div class="sep-stage">
    <JobProgress v-if="job" :job="job" title="分离任务" />

    <div class="ss-grid">
      <section class="card card-pad options">
        <div class="page-section-head">
          <div>
            <div class="eyebrow">SEPARATE · 分离选项</div>
            <div class="page-section-title"><AppIcon name="sliders" :size="16" /> 选择分离方式</div>
          </div>
          <span class="badge badge-accent"><AppIcon name="sparkles" :size="11" /> 默认即可开始</span>
        </div>

        <SeparateOptions v-model="options" :disabled="busy" :show-blockers="true" />

        <div class="start-area">
          <button type="button" class="btn btn-primary btn-lg btn-block" :disabled="!canStart" :title="startBlockReason || '开始分离'" @click="onStart">
            <span v-if="busy" class="spinner" />
            <AppIcon v-else :name="hasStems ? 'refresh' : 'separate'" :size="17" />
            {{ startLabel }}
          </button>
          <div class="start-hint">
            <template v-if="busy">
              <span class="spinner" style="width: 11px; height: 11px" /> 正在分离，可切换页面，任务会在后台继续
            </template>
            <template v-else-if="startBlockReason">
              <AppIcon name="alert" :size="12" /> {{ startBlockReason }}
            </template>
            <template v-else-if="hasStems">
              <AppIcon name="alert" :size="12" /> 重新分离会清空当前 {{ stems.length }} 个片段（含转换版本），操作前会再次确认
            </template>
            <template v-else>
              <AppIcon name="info" :size="12" /> 一键完成 UVR 分离 → 去混响 → 降噪 → 多人声分轨 → 清理中间文件
            </template>
          </div>
        </div>
      </section>

      <div class="ss-side">
        <div v-if="hasStems && !busy" class="callout ok">
          <AppIcon name="check" :size="16" class="callout-icon" />
          <div class="callout-body">
            <div class="callout-title">分离完成，中间文件已自动清理</div>
            <div>保留 {{ stems.length }} 个最终片段：{{ stems.map((s) => s.label).join('、') }}。</div>
            <div class="next-actions">
              <button type="button" class="btn btn-sm btn-primary" @click="goVoice()">
                <AppIcon name="wand" :size="13" /> 下一步：转换音色
              </button>
              <button type="button" class="btn btn-sm" @click="goMixer">
                <AppIcon name="mixer" :size="13" /> 直接去混音
              </button>
            </div>
          </div>
        </div>

        <div v-else-if="!hasStems && !job" class="card card-pad guidance">
          <div class="guidance-art" aria-hidden="true">
            <div class="ga-bar" v-for="i in 20" :key="i" :style="{ height: `${10 + Math.abs(Math.sin(i * 0.7)) * 40}px` }" />
          </div>
          <div class="page-section-title"><AppIcon name="sparkles" :size="16" /> 分离后会得到什么</div>
          <ul class="guidance-list">
            <li><span class="kind-dot" style="background: #4da3ff" /> <b>伴奏</b>：去掉人声的纯音乐轨</li>
            <li><span class="kind-dot" style="background: #4cd964" /> <b>人声</b>：已去混响 / 降噪的干净人声</li>
            <li v-if="options.multi_singer">
              <span class="kind-dot" style="background: #ffb300" /> <b>人声 A / B…</b> + <span class="kind-dot" style="background: #6ab4ff" /> <b>合唱/重叠</b>
            </li>
          </ul>
          <div class="guidance-note">所有中间文件（原始人声、去混响/降噪中间产物）都会自动清理，只保留最终结果。分离完成后可直接在本页继续转换音色与混音。</div>
        </div>

        <div v-if="!hasStems && job && job.status === 'done'" class="callout info">
          <AppIcon name="info" :size="16" class="callout-icon" />
          <div class="callout-body">任务已完成，正在等待结果刷新；若列表未更新，可点击右上角刷新按钮。</div>
        </div>

        <div class="card card-pad env-card">
          <div class="page-section-head" style="margin-bottom: 0">
            <div class="page-section-title" style="font-size: 13px"><AppIcon name="cpu" :size="15" /> 当前引擎与项目</div>
            <button type="button" class="link-text" @click="navigateTo('settings')">设置</button>
          </div>
          <div class="env-line">
            <span class="dot" :class="state.engines?.uvr?.ok ? 'dot-ok' : 'dot-danger'" />
            <span>UVR 人声分离</span>
            <span class="env-state" :class="state.engines?.uvr?.ok ? 'text-ok' : 'text-danger'">{{ state.engines?.uvr?.ok ? '就绪' : '未就绪' }}</span>
          </div>
          <div class="env-line">
            <span class="dot" :class="diarReady ? 'dot-ok' : 'dot-warn'" />
            <span>多人声离线模型</span>
            <span class="env-state" :class="diarReady ? 'text-ok' : 'text-warn'">{{ diarReady ? '就绪' : '未就绪' }}</span>
          </div>
          <div class="env-facts">
            <span><AppIcon name="clock" :size="11" /> 原曲 {{ formatDuration(project.source?.duration) }}</span>
            <span v-if="project.source?.sample_rate">{{ (project.source.sample_rate / 1000).toFixed(1) }} kHz</span>
            <span v-if="project.source?.channels">{{ project.source.channels === 1 ? '单声道' : '立体声' }}</span>
            <span>{{ stems.length }} 条音轨 · {{ vocalCount }} 条人声</span>
          </div>
        </div>
      </div>
    </div>

    <section v-if="hasStems" class="stems-section">
      <div class="page-section-head">
        <div class="page-section-title">
          <AppIcon name="waveform" :size="17" /> 分轨结果
          <span class="badge badge-neutral">{{ stems.length }} 条</span>
        </div>
        <div class="row-wrap">
          <span class="page-section-sub"><AppIcon name="info" :size="12" /> 仅保留最终片段，中间文件已清理</span>
          <button type="button" class="btn btn-sm btn-ghost" @click="goVoice()">
            <AppIcon name="wand" :size="13" /> 去转换音色
          </button>
          <button type="button" class="btn btn-sm btn-primary" @click="goMixer">
            <AppIcon name="mixer" :size="13" /> 去混音台
          </button>
        </div>
      </div>
      <div class="stem-grid">
        <StemCard
          v-for="s in stems"
          :key="s.id"
          :stem="s"
          :project-id="project.id"
          :entry="entries[s.id]"
          :busy="actionsLocked"
          :source-label="sourceLabelOf(s)"
          :model-label="modelLabelOf(s)"
          :converted-children="childrenOf(s)"
          revealable
          @delete="onDeleteStem"
          @retry="retry"
          @go-voice="goVoice"
          @reveal="onReveal"
        />
      </div>
    </section>
  </div>
</template>

<style scoped>
.sep-stage {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.ss-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr);
  gap: 14px;
  align-items: start;
}

.options {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.options .page-section-head {
  margin-bottom: 0;
}

.options .eyebrow {
  margin-bottom: 3px;
}

.ss-side {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
}

.next-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.guidance {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.guidance-art {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  height: 60px;
  border-radius: 8px;
  background: #2f3034;
  border: 1px solid var(--border);
  overflow: hidden;
  padding: 0 10px;
}

.ga-bar {
  width: 4px;
  border-radius: 99px;
  background: #2a2a2d;
  opacity: 0.6;
  flex: none;
}

.guidance-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-2);
}

.guidance-list li {
  display: flex;
  align-items: center;
  gap: 7px;
  line-height: 1.5;
}

.kind-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex: none;
}

.guidance-note {
  font-size: 11px;
  color: var(--faint);
  line-height: 1.6;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.env-card {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.env-line {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--text-2);
}

.env-line .dot {
  width: 7px;
  height: 7px;
}

.env-state {
  margin-left: auto;
  font-size: 11px;
  font-weight: 700;
}

.env-facts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 2px;
  padding-top: 7px;
  border-top: 1px dashed var(--border);
  font-size: 11px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.env-facts > span {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.row-wrap {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.stems-section .page-section-head {
  margin-bottom: 9px;
}

.stem-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 11px;
}

@media (max-width: 1024px) {
  .ss-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .stem-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
