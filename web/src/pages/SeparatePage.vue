<script setup lang="ts">
import { computed, onMounted, reactive, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import EmptyState from '@/components/EmptyState.vue'
import JobProgress from '@/components/JobProgress.vue'
import StemCard from '@/components/StemCard.vue'
import { stopAudition } from '@/lib/audition'
import { call } from '@/lib/bridge'
import { confirmDialog } from '@/lib/confirm'
import {
  convertedChildrenOf,
  diarizationStatus,
  findCheckpoint,
  findModel,
  findStem,
  globalRunningJobs,
  UVR_MODEL_LABELS,
  UVR_MODEL_OPTIONS,
  uvrBlockers,
  uvrModelReady,
} from '@/lib/derived'
import {
  formatBytes,
  formatDateTime,
  formatDuration,
  projectGradient,
  sortStems,
  sourceFormatLabel,
} from '@/lib/format'
import { app, currentProject, navigate, projects, refreshState, setActiveProject, ui } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useStemPayloads } from '@/lib/use-stem-payloads'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, SeparationOptions, Stem } from '@/lib/types'

const project = currentProject
const pid = computed(() => project.value?.id || null)
const stems = computed<Stem[]>(() => sortStems(project.value?.stems || []))
const { entries, retry } = useStemPayloads(pid, stems)

const options = reactive<SeparationOptions>({
  vocal_model: 'hq3',
  dereverb: true,
  denoise: true,
  multi_singer: false,
})

const runner = useTaskRunner({
  task: 'separate',
  onDone(job) {
    const result = (job.result || {}) as { stem_ids?: string[] }
    const n = Array.isArray(result.stem_ids) ? result.stem_ids.length : stems.value.length
    toast.success(`分离完成，已生成 ${n} 个音频片段`, '中间文件已自动清理，只保留最终结果')
  },
})

const job = computed(() => runner.job.value)
const diar = computed(() => diarizationStatus(app.state))
const diarReady = computed(() => diar.value.ready)
const blockers = computed(() => uvrBlockers(app.state, options))
const otherRunningJobs = computed(() => globalRunningJobs(app.state))
const hasStems = computed(() => stems.value.length > 0)
const convertedCount = computed(() => stems.value.filter((s) => s.kind === 'converted').length)
const vocalCount = computed(() => stems.value.filter((s) => ['vocals', 'speaker', 'chorus'].includes(s.kind)).length)
const uvr = computed(() => app.state?.engines?.uvr)
const busy = computed(() => runner.isBusy.value || otherRunningJobs.value.length > 0)

const startBlockReason = computed(() => {
  if (!project.value) return '请先在素材库选择当前项目'
  if (runner.isBusy.value) return '分离任务进行中…'
  if (blockers.value.length > 0) return blockers.value[0]
  return ''
})
const canStart = computed(() => !startBlockReason.value)
const startLabel = computed(() => {
  if (runner.isBusy.value) return '正在分离…'
  return hasStems.value ? '重新分离' : '开始分离'
})

function modelReady(key: string): boolean {
  return uvrModelReady(app.state, key)
}

function loadOptionsFromProject(): void {
  const opts = project.value?.options || {}
  const model = opts.vocal_model
  options.vocal_model = model === 'kim' || model === 'karaoke' || model === 'hq3' ? model : 'hq3'
  options.dereverb = opts.dereverb !== false
  options.denoise = opts.denoise !== false
  options.multi_singer = !!opts.multi_singer && diarReady.value
}

watch(
  pid,
  (id, old) => {
    if (old && id !== old) {
      // Switching project: stop polling/deletion guards for the old project's job.
      runner.stop()
      runner.reset()
      stopAudition()
    }
    loadOptionsFromProject()
  },
  { immediate: true },
)

watch(diarReady, (ready) => {
  if (!ready) options.multi_singer = false
})

async function onStart(): Promise<void> {
  if (!project.value) return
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
  const params = {
    project_id: project.value.id,
    options: {
      vocal_model: options.vocal_model,
      dereverb: options.dereverb,
      denoise: options.denoise,
      // If the diarization models are unavailable the backend falls back to single-vocal output.
      multi_singer: options.multi_singer && diarReady.value,
    },
  }
  await runner.submit(params)
}

function sourceLabelOf(stem: Stem): string {
  const src = findStem(project.value, stem.source_stem_id)
  return src?.label || ''
}

function modelLabelOf(stem: Stem): string {
  const model = findModel(app.state, stem.model_id)
  const cp = findCheckpoint(model, stem.checkpoint_id)
  return [stem.model_label || model?.name || '', cp?.label || ''].filter(Boolean).join(' · ')
}

function childrenOf(stem: Stem): Stem[] {
  return convertedChildrenOf(project.value, stem.id)
}

async function onDeleteStem(stem: Stem): Promise<void> {
  if (!project.value) return
  if (busy.value) {
    toast.warning('任务运行中，暂不能删除音频片段')
    return
  }
  const children = childrenOf(stem)
  let msg = '该音频文件会从项目与磁盘移除，且无法恢复。'
  if (children.length > 0) {
    msg = `删除后，由它转换出的 ${children.length} 个版本也会一并删除，且无法恢复。`
  } else if (stem.kind === 'converted') {
    msg = '该转换版本会从项目中移除，且无法恢复；源人声不受影响。'
  }
  const ok = await confirmDialog({
    title: `删除音频片段「${stem.label}」？`,
    message: msg,
    confirmText: '删除片段',
    danger: true,
  })
  if (!ok) return
  const wasPlayingKey = `stem:${project.value.id}:${stem.id}`
  stopAudition()
  try {
    await call('delete_stem', project.value.id, stem.id)
    await refreshState({ silent: true, force: true })
    toast.success(`已删除「${stem.label}」`)
    void wasPlayingKey
  } catch {
    /* call() already toasted */
  }
}

async function goRvc(stem?: Stem): Promise<void> {
  if (!project.value) return
  if (stem) ui.preferredRvcStemId = stem.id
  navigate('rvc')
}

function goMixer(): void {
  navigate('mixer')
}

async function chooseOtherProject(event: Event): Promise<void> {
  const id = (event.target as HTMLSelectElement).value
  if (id && id !== project.value?.id) await setActiveProject(id)
}

onMounted(() => {
  void runner.resume()
})
</script>

<template>
  <div class="separate-page">
    <!-- No project -->
    <div v-if="!project" class="card">
      <EmptyState
        icon="separate"
        title="还没有当前项目"
        desc="分离台会作用于「当前项目」。先到素材库导入一首歌，或从已有项目里选一首作为当前项目。"
      >
        <button type="button" class="btn btn-primary" @click="navigate('library')">
          <AppIcon name="library" :size="15" /> 去素材库
        </button>
        <div v-if="projects.length" class="proj-pick">
          <select class="select select-sm" aria-label="选择当前项目" @change="chooseOtherProject">
            <option value="" selected disabled>或直接选择已有项目…</option>
            <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
        </div>
      </EmptyState>
    </div>

    <template v-else>
      <!-- project context -->
      <section class="proj-card card">
        <div class="proj-thumb" :style="{ background: projectGradient(project.name) }">
          <AppIcon name="separate" :size="22" />
        </div>
        <div class="proj-info">
          <div class="proj-title-row">
            <h2 class="proj-name">{{ project.name }}</h2>
            <span class="badge" :class="project.state === 'separated' ? 'badge-ok' : 'badge-warn'">
              {{ project.state === 'separated' ? '已分离' : '待分离' }}
            </span>
            <span class="badge badge-neutral">{{ sourceFormatLabel(project) }}</span>
          </div>
          <div class="proj-meta">
            <span><AppIcon name="clock" :size="12" /> {{ formatDuration(project.source?.duration) }}</span>
            <span v-if="project.source?.filename" class="proj-file">{{ project.source.filename }}</span>
            <span v-if="project.source?.sample_rate">
              {{ (project.source.sample_rate / 1000).toFixed(1) }} kHz · {{ project.source.channels === 1 ? '单声道' : '立体声' }}
            </span>
            <span v-if="project.source?.size">{{ formatBytes(project.source.size) }}</span>
            <span v-if="project.updated_at">更新于 {{ formatDateTime(project.updated_at) }}</span>
          </div>
        </div>
        <div class="proj-actions">
          <button v-if="hasStems" type="button" class="btn btn-sm" @click="goRvc()">
            <AppIcon name="rvc" :size="14" /> 去 RVC 音色
          </button>
          <button v-if="hasStems" type="button" class="btn btn-sm btn-primary" @click="goMixer">
            <AppIcon name="mixer" :size="14" /> 去混音台
          </button>
        </div>
      </section>

      <div class="sep-grid">
        <!-- options -->
        <section class="card card-pad options-card">
          <div class="section-head">
            <div>
              <div class="eyebrow">SEPARATE · 分离选项</div>
              <div class="panel-title"><AppIcon name="sliders" :size="17" /> 选择分离方式</div>
            </div>
            <span class="badge badge-accent"><AppIcon name="sparkles" :size="12" /> 默认即可直接开始</span>
          </div>

          <div class="field-block">
            <div class="field-label">人声 / 伴奏模型</div>
            <div class="model-list" role="radiogroup" aria-label="人声/伴奏模型">
              <label
                v-for="m in UVR_MODEL_OPTIONS"
                :key="m.value"
                class="model-option"
                :class="{ selected: options.vocal_model === m.value }"
              >
                <input v-model="options.vocal_model" class="sr-only" type="radio" name="vocal_model" :value="m.value" />
                <span class="mo-radio" aria-hidden="true" />
                <span class="mo-body">
                  <span class="mo-title-row">
                    <span class="mo-title">{{ m.title }}</span>
                    <span v-if="m.badge" class="badge badge-accent">{{ m.badge }}</span>
                    <span v-if="!modelReady(m.value)" class="badge badge-danger">模型待下载</span>
                  </span>
                  <span class="mo-desc">{{ m.desc }}</span>
                </span>
              </label>
            </div>
          </div>

          <div class="field-block">
            <div class="field-label">人声后处理</div>
            <div class="toggle-list">
              <label class="toggle-row" :class="{ active: options.dereverb, warn: options.dereverb && !modelReady('dereverb') }">
                <input v-model="options.dereverb" type="checkbox" />
                <span class="tr-body">
                  <span class="tr-title-row">
                    <span class="tr-title">去混响 <span class="tr-en">Dereverb</span></span>
                    <span v-if="!modelReady('dereverb')" class="badge badge-danger">模型待下载</span>
                  </span>
                  <span class="tr-desc">去除人声里的房间混响与回声，让声音更「干」，RVC 转换与训练更干净。</span>
                </span>
              </label>
              <label class="toggle-row" :class="{ active: options.denoise, warn: options.denoise && !modelReady('denoise') }">
                <input v-model="options.denoise" type="checkbox" />
                <span class="tr-body">
                  <span class="tr-title-row">
                    <span class="tr-title">降噪 <span class="tr-en">Denoise</span></span>
                    <span v-if="!modelReady('denoise')" class="badge badge-danger">模型待下载</span>
                  </span>
                  <span class="tr-desc">压低人声轨里的底噪与电流声；如果原曲本身很干净，也可以关闭。</span>
                </span>
              </label>
              <label
                class="toggle-row"
                :class="{ active: options.multi_singer, disabled: !diarReady }"
              >
                <input v-model="options.multi_singer" type="checkbox" :disabled="!diarReady" />
                <span class="tr-body">
                  <span class="tr-title-row">
                    <span class="tr-title">多人声分轨 <span class="tr-en">Multi-singer</span></span>
                    <span v-if="!diarReady" class="badge badge-warn">模型未就绪</span>
                    <span v-else class="badge badge-ok">可用</span>
                  </span>
                  <span class="tr-desc">
                    按「谁在唱」把对唱/多人歌拆成 人声 A / 人声 B…，同时发声的重叠段落到「合唱/重叠」轨。
                    <template v-if="!diarReady">
                      当前不可用（{{ diar.reason }}）。可先按单人声分离，或
                      <button type="button" class="inline-link" @click="navigate('settings')">去设置下载模型</button>。
                    </template>
                    <template v-else>只检测到 1 人时会自动退回单人声；同时发声的合唱无法完全拆成独立声部。</template>
                  </span>
                </span>
              </label>
            </div>
          </div>

          <div v-if="blockers.length" class="callout warn blockers">
            <AppIcon name="alert" :size="16" class="callout-icon" />
            <div class="callout-body">
              <div class="callout-title">当前选项缺少必要资源，暂时无法开始</div>
              <div v-for="b in blockers" :key="b" class="blocker-line">· {{ b }}</div>
              <div class="blocker-actions">
                <button type="button" class="btn btn-sm" @click="navigate('settings')">
                  <AppIcon name="download" :size="13" /> 前往设置下载
                </button>
                <span class="faint tiny">也可先关闭缺少模型的选项（如去混响/降噪）</span>
              </div>
            </div>
          </div>

          <div class="start-area">
            <button
              type="button"
              class="btn btn-primary btn-lg btn-block"
              :disabled="!canStart"
              :title="startBlockReason || '开始分离'"
              @click="onStart"
            >
              <span v-if="runner.isBusy.value" class="spinner" />
              <AppIcon v-else :name="hasStems ? 'refresh' : 'separate'" :size="17" />
              {{ startLabel }}
            </button>
            <div class="start-hint">
              <template v-if="runner.isBusy.value">
                <span class="spinner" style="width: 11px; height: 11px" /> 正在分离，可切换页签，任务会在后台继续
              </template>
              <template v-else-if="startBlockReason">
                <AppIcon name="alert" :size="12" /> {{ startBlockReason }}
              </template>
              <template v-else-if="otherRunningJobs.length">
                <AppIcon name="info" :size="12" /> 有 {{ otherRunningJobs.length }} 个后台任务运行中，同时运行可能变慢；若当前项目已有任务，提交会被后端拒绝并提示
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

        <!-- right column: job / next steps -->
        <div class="sep-side">
          <JobProgress v-if="job" :job="job" title="分离任务" />
          <div v-else-if="runner.isBusy.value" class="card card-pad">
            <div class="row"><span class="spinner" /><span class="muted small">正在读取分离任务状态…</span></div>
          </div>

          <div v-if="hasStems && !runner.isBusy.value" class="callout ok">
            <AppIcon name="check" :size="16" class="callout-icon" />
            <div class="callout-body">
              <div class="callout-title">分离完成，中间文件已自动清理</div>
              <div>
                保留 {{ stems.length }} 个最终片段：
                {{ stems.map((s) => s.label).join('、') }}。
              </div>
              <div class="next-actions">
                <button type="button" class="btn btn-sm btn-primary" @click="goRvc()">
                  <AppIcon name="rvc" :size="13" /> 去 RVC 音色换声
                </button>
                <button type="button" class="btn btn-sm" @click="goMixer">
                  <AppIcon name="mixer" :size="13" /> 去混音台试听 / 导出
                </button>
              </div>
            </div>
          </div>

          <div v-if="!hasStems && !job" class="card guidance-card">
            <div class="guidance-art" aria-hidden="true">
              <div class="ga-bar" v-for="i in 18" :key="i" :style="{ height: `${10 + Math.abs(Math.sin(i * 0.7)) * 42}px` }" />
            </div>
            <div class="panel-title"><AppIcon name="sparkles" :size="16" /> 分离后会得到什么</div>
            <ul class="guidance-list">
              <li><span class="kind-dot" style="background: #60a5fa" /> <b>伴奏</b>：去掉人声的纯音乐轨</li>
              <li><span class="kind-dot" style="background: #34d399" /> <b>人声</b>：已去混响 / 降噪的干净人声</li>
              <li v-if="options.multi_singer">
                <span class="kind-dot" style="background: #fbbf24" /> <b>人声 A / B…</b> + <span class="kind-dot" style="background: #e879f9" /> <b>合唱/重叠</b>
              </li>
            </ul>
            <div class="guidance-note">所有中间文件（原始人声、去混响/降噪中间产物）都会自动清理，只保留最终结果。</div>
          </div>

          <div v-if="!hasStems && job && job.status === 'done'" class="callout info">
            <AppIcon name="info" :size="16" class="callout-icon" />
            <div class="callout-body">任务已完成，正在等待结果刷新；若列表未更新，可点击右上角刷新按钮。</div>
          </div>

          <div class="card card-pad engine-card">
            <div class="section-head" style="margin-bottom: 8px">
              <div class="panel-title"><AppIcon name="cpu" :size="16" /> 当前引擎</div>
              <button type="button" class="btn btn-sm btn-ghost" @click="navigate('settings')">设置</button>
            </div>
            <div class="engine-line">
              <span class="dot" :class="uvr?.ok ? 'dot-ok' : 'dot-danger'" />
              <span class="el-name">UVR 人声分离</span>
              <span class="el-state" :class="uvr?.ok ? 'text-ok' : 'text-danger'">{{ uvr?.ok ? '就绪' : '未就绪' }}</span>
            </div>
            <div class="engine-line">
              <span class="dot" :class="diarReady ? 'dot-ok' : 'dot-warn'" />
              <span class="el-name">多人声离线模型</span>
              <span class="el-state" :class="diarReady ? 'text-ok' : 'text-warn'">{{ diarReady ? '就绪' : '未就绪' }}</span>
            </div>
            <div class="engine-models">
              <span
                v-for="key in ['hq3', 'kim', 'karaoke', 'dereverb', 'denoise']"
                :key="key"
                class="mini-model"
                :class="{ ok: modelReady(key) }"
                :title="UVR_MODEL_LABELS[key]"
              >
                <span class="dot" :class="modelReady(key) ? 'dot-ok' : 'dot-idle'" />
                {{ key === 'hq3' ? 'HQ3' : key === 'kim' ? 'Kim' : key === 'karaoke' ? 'Karaoke' : key === 'dereverb' ? '去混响' : '降噪' }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- results -->
      <section v-if="hasStems" class="stems-section">
        <div class="section-head">
          <div class="section-title">
            <AppIcon name="waveform" :size="17" />
            分离结果
            <span class="count">{{ stems.length }}</span>
          </div>
          <div class="row-wrap">
            <span class="stems-note"><AppIcon name="info" :size="12" /> 仅保留最终片段，中间文件已清理</span>
          </div>
        </div>
        <div class="stem-grid">
          <StemCard
            v-for="s in stems"
            :key="s.id"
            :stem="s"
            :project-id="project.id"
            :entry="entries[s.id]"
            :busy="busy"
            :source-label="sourceLabelOf(s)"
            :model-label="modelLabelOf(s)"
            :converted-children="childrenOf(s)"
            @delete="onDeleteStem"
            @retry="retry"
            @go-rvc="goRvc"
          />
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.separate-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.proj-pick {
  width: 230px;
  max-width: 100%;
}

/* project context */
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

/* layout */
.sep-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) minmax(0, 0.82fr);
  gap: 14px;
  align-items: start;
}

.options-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px;
}

.options-card .section-head {
  margin-bottom: 0;
}

.options-card .eyebrow {
  margin-bottom: 3px;
}

.field-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.model-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.model-option {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 11px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.38);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
}

.model-option:hover {
  border-color: var(--border-strong);
  background: rgba(255, 255, 255, 0.045);
}

.model-option:focus-within {
  outline: 2px solid #67e8f9;
  outline-offset: 2px;
}

.model-option.selected {
  border-color: rgba(139, 125, 255, 0.58);
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.14), rgba(34, 211, 238, 0.05));
  box-shadow: inset 0 0 0 1px rgba(139, 125, 255, 0.16);
}

.mo-radio {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid var(--border-strong);
  flex: none;
  margin-top: 1px;
  position: relative;
  transition: border-color 0.16s ease;
}

.model-option.selected .mo-radio {
  border-color: #a5b4fc;
}

.model-option.selected .mo-radio::after {
  content: '';
  position: absolute;
  inset: 2px;
  border-radius: 50%;
  background: var(--accent-grad);
}

.mo-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mo-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.mo-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}

.model-option.selected .mo-title {
  color: #fff;
}

.mo-desc {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
}

.toggle-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.toggle-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 7px 10px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.32);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.toggle-row:hover {
  border-color: var(--border-strong);
}

.toggle-row:focus-within {
  outline: 2px solid #67e8f9;
  outline-offset: 2px;
}

.toggle-row.active {
  border-color: rgba(139, 125, 255, 0.4);
  background: linear-gradient(90deg, rgba(139, 125, 255, 0.1), rgba(34, 211, 238, 0.03));
}

.toggle-row.warn {
  border-color: rgba(251, 113, 133, 0.36);
}

.toggle-row.disabled {
  opacity: 0.72;
  cursor: not-allowed;
}

.toggle-row input[type='checkbox'] {
  accent-color: #8b7dff;
  width: 16px;
  height: 16px;
  margin: 2px 0 0;
  flex: none;
  cursor: pointer;
}

.toggle-row.disabled input {
  cursor: not-allowed;
}

.tr-body {
  min-width: 0;
  flex: 1;
}

.tr-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.tr-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.tr-en {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--faint);
  margin-left: 2px;
}

.tr-desc {
  display: block;
  margin-top: 1px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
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

.inline-link:hover {
  color: #c4b5fd;
}

.blockers {
  margin-top: -2px;
}

.blocker-line {
  font-size: 12px;
  line-height: 1.65;
}

.blocker-actions {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
  margin-top: 8px;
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

.start-hint svg {
  flex: none;
}

/* right column */
.sep-side {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.next-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  margin-top: 9px;
}

.guidance-card {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.guidance-art {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  height: 64px;
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(139, 125, 255, 0.1), rgba(34, 211, 238, 0.04));
  border: 1px solid var(--border);
  overflow: hidden;
  padding: 0 10px;
}

.ga-bar {
  width: 4px;
  border-radius: 99px;
  background: linear-gradient(180deg, #a5b4fc, #22d3ee);
  opacity: 0.6;
  flex: none;
}

.guidance-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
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
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.6;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.engine-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.engine-line {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
}

.el-name {
  color: var(--text-2);
}

.el-state {
  margin-left: auto;
  font-size: 11px;
  font-weight: 700;
}

.engine-models {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 2px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.mini-model {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 22px;
  padding: 0 7px;
  border-radius: 7px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  font-size: 10.5px;
  color: var(--faint);
}

.mini-model.ok {
  color: var(--text-2);
}

.mini-model .dot {
  width: 5px;
  height: 5px;
}

/* stems */
.stems-section {
  margin-top: 4px;
}

.stems-note {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
}

.stem-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 12px;
}

@media (max-width: 1120px) {
  .sep-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .sep-side {
    order: 2;
  }
}

@media (max-width: 640px) {
  .stem-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .proj-actions {
    width: 100%;
  }
}
</style>
