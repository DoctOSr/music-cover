<script setup lang="ts">
/**
 * 新建项目（必须有「上传原唱」）：
 *   上传/选择原唱 → 项目名称（可选）→ 默认分离选项（可折叠）→ 创建后自动开始分离（默认开）
 * 提交链：save_upload（拖拽上传）或 pick_files 路径 → import（单文件可带 name）→ set_active_project
 *        → 可选 submit('separate') → 跳转 #/projects/<id>（项目页继续显示进度）。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import BottomActionBar from '@/components/BottomActionBar.vue'
import DropZone from '@/components/DropZone.vue'
import JobProgress from '@/components/JobProgress.vue'
import PageHeader from '@/components/PageHeader.vue'
import SeparateOptions from '@/components/SeparateOptions.vue'
import { call, callSilent } from '@/lib/bridge'
import { t, tm } from '@/lib/i18n'
import { routePath } from '@/lib/router'
import { uvrBlockers, UVR_MODEL_OPTIONS, diarizationStatus } from '@/lib/derived'
import { baseNameOf, fileNameOf, formatBytes, isSupportedAudioFile } from '@/lib/format'
import {
  hasBackend,
  navigateTo,
  needsSetup,
  refreshState,
  state,
} from '@/lib/store'
import { toast } from '@/lib/toast'
import { DEFAULT_SEPARATE_OPTIONS } from '@/lib/tool-session'
import { useFileIntake } from '@/lib/uploader'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, SeparationOptions } from '@/lib/types'
import { navigate } from '@/lib/store'

type SourceState =
  | { kind: 'file'; file: File; name: string; size: number; url: string }
  | { kind: 'path'; path: string; name: string; size?: number }

const intake = useFileIntake({ multiple: false })
const source = ref<SourceState | null>(null)
const projectName = ref('')
const options = ref<SeparationOptions>({ ...DEFAULT_SEPARATE_OPTIONS })
const autoSeparate = ref(true)
const optionsOpen = ref(false)
const attempted = ref(false)
const pendingAutoSeparate = ref(false)
const pendingOptions = ref<SeparationOptions>({ ...DEFAULT_SEPARATE_OPTIONS })

const backendOk = computed(() => hasBackend.value && !needsSetup.value)
const blockers = computed(() => uvrBlockers(state.value, options.value))
const canAutoSeparate = computed(() => blockers.value.length === 0)
const effectiveAuto = computed(() => autoSeparate.value && canAutoSeparate.value)
const diarReady = computed(() => diarizationStatus(state.value).ready)

const defaultName = computed(() => {
  if (!source.value) return ''
  return baseNameOf(source.value.name) || t('未命名歌曲')
})

const optionsSummary = computed(() => {
  const m = UVR_MODEL_OPTIONS.find((o) => o.value === options.value.vocal_model)
  const parts = [m?.name || options.value.vocal_model]
  if (options.value.dereverb) parts.push(t('去混响'))
  if (options.value.denoise) parts.push(t('降噪'))
  parts.push(options.value.multi_singer && diarReady.value ? t('多人声分轨') : t('单人声'))
  return parts.join(' · ')
})

watch(canAutoSeparate, (ok) => {
  if (!ok) {
    // keep user's preference but effectiveAuto becomes false; UI shows why
  }
})

const importRunner = useTaskRunner({
  task: 'import',
  async onDone(job: Job) {
    const res = (job.result || {}) as { project_ids?: string[]; active_project_id?: string }
    const ids = Array.isArray(res.project_ids) ? res.project_ids.filter((x) => typeof x === 'string') : []
    if (!ids.length) {
      toast.error(t('导入完成但没有生成项目'), t('请展开任务日志查看失败原因'))
      return
    }
    const pid = ids[ids.length - 1]
    // Contract chain: ensure the new project is the active one (best effort).
    try {
      await callSilent('set_active_project', [pid], { timeoutMs: 10000 })
    } catch {
      /* import already sets active for normal projects */
    }
    let autoStarted = false
    if (pendingAutoSeparate.value) {
      try {
        const r = await call<unknown>('submit', 'separate', { project_id: pid, options: { ...pendingOptions.value } })
        autoStarted = !!r
      } catch {
        autoStarted = false
        toast.warning(t('项目已创建，但自动分离未能启动'), t('可在项目页的「分离」阶段手动开始分离'))
      }
    }
    if (autoStarted) toast.success(t('项目已创建，正在自动分离…'), t('已进入项目页，分离进度会在页面中显示'))
    else toast.success(t('项目已创建'), t('可进入项目页继续分离、转换音色与混音'))
    navigate(routePath('project-detail', { id: pid }))
  },
  onError() {
    pendingAutoSeparate.value = false
  },
})

const job = computed(() => importRunner.job.value)
const importing = computed(() => importRunner.isBusy.value || intake.uploading.value || intake.upload.active)
const submitting = computed(() => importing.value)

function revokeSource(): void {
  if (source.value?.kind === 'file' && source.value.url) {
    try {
      URL.revokeObjectURL(source.value.url)
    } catch {
      /* ignore */
    }
  }
}

async function onPick(): Promise<void> {
  if (importing.value || !backendOk.value) return
  const paths = await intake.pickPaths()
  if (!paths.length) return
  revokeSource()
  const p = paths[0]
  source.value = { kind: 'path', path: p, name: fileNameOf(p) }
  attempted.value = false
}

async function onDrop(files: File[]): Promise<void> {
  if (importing.value || !backendOk.value) return
  const file = files[0]
  if (!file) return
  if (!isSupportedAudioFile(file.name)) {
    toast.warning(t('不支持的文件格式'), t('支持 .ncm / mp3 / wav / flac / m4a / aac / ogg 等音频，以及常见视频文件'))
    return
  }
  revokeSource()
  const url = URL.createObjectURL(file)
  source.value = { kind: 'file', file, name: file.name, size: file.size, url }
  attempted.value = false
}

function clearSource(): void {
  if (importing.value) return
  revokeSource()
  source.value = null
  intake.clearFailed()
}

const sourceError = computed(() => {
  if (!attempted.value) return ''
  if (!source.value) return t('请先上传或选择原唱文件（必填）')
  return ''
})

const submitBlockReason = computed(() => {
  if (needsSetup.value) return t('运行环境尚未就绪，请先到设置页安装/修复')
  if (!hasBackend.value) return t('本地后端未就绪，请先到设置 / 首页重试连接')
  if (!source.value) return t('请先上传或选择原唱文件')
  if (importing.value) return t('正在创建项目…')
  return ''
})
const canSubmit = computed(() => !submitBlockReason.value)

const primaryLabel = computed(() => {
  if (intake.upload.active) return t('正在上传原唱（{done}/{total}）…', { done: intake.upload.done + 1, total: intake.upload.total })
  if (importRunner.isBusy.value) return t('正在导入原唱…')
  return effectiveAuto.value ? t('创建项目并开始分离') : t('创建项目')
})

/* bottom bar (68px single row): target project name + compact option summary */
const displayName = computed(() => projectName.value.trim() || defaultName.value || t('未命名歌曲'))
const barOptionsSummary = computed(() => {
  const m = UVR_MODEL_OPTIONS.find((o) => o.value === options.value.vocal_model)
  const parts = [m?.name || options.value.vocal_model]
  if (options.value.dereverb) parts.push(t('去混响'))
  if (options.value.denoise) parts.push(t('降噪'))
  if (options.value.multi_singer && diarReady.value) parts.push(t('多人声分轨'))
  return parts.join(' · ')
})

/* v0.2.3 slim bar: `自动分离 开/关` keeps full meaning + default options in its title */
const autoTitle = computed(() => {
  const base = effectiveAuto.value
    ? t('创建后自动分离：开（创建后立即执行分离 → 去混响 → 降噪，并跳转项目页查看进度）')
    : t('创建后自动分离：关（仅导入原唱）')
  return t('{base}；默认选项：{opts}', { base, opts: barOptionsSummary.value })
})

async function onSubmit(): Promise<void> {
  attempted.value = true
  if (submitBlockReason.value) {
    toast.warning(submitBlockReason.value)
    return
  }
  if (!source.value) return
  let path = ''
  if (source.value.kind === 'file') {
    const paths = await intake.uploadFiles([source.value.file])
    if (!paths.length) {
      toast.error(t('原唱文件上传失败，未创建项目'), t('可检查文件权限或改用「选择文件」'))
      return
    }
    path = paths[0]
  } else {
    path = source.value.path
  }
  pendingAutoSeparate.value = effectiveAuto.value
  pendingOptions.value = { ...options.value }
  const params: Record<string, unknown> = { paths: [path] }
  const customName = projectName.value.trim()
  if (customName) params.name = customName
  await importRunner.submit(params)
}

function goBack(): void {
  navigateTo('projects')
}

onMounted(() => {
  // If a previous import job is still running, let the runner resume it.
  void importRunner.resume()
})

onBeforeUnmount(() => {
  revokeSource()
})
</script>

<template>
  <div class="page-stack new-project-page">
    <PageHeader
      :eyebrow="t('PROJECT · 新建')"
      :title="t('新建项目')"
      :desc="t('上传原唱（必填），可选填项目名称与默认分离选项。创建后自动进入项目页，按「分离 → 音色 → 混音」一步步完成翻唱。')"
      :back-label="t('返回项目列表')"
      @back="goBack"
    />

    <div v-if="needsSetup" class="callout warn">
      <AppIcon name="zap" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">{{ t('运行环境尚未就绪，暂时无法创建项目') }}</div>
        <div>{{ t('需要先安装 Python / UVR / Applio / FFmpeg 运行环境。安装完成后回到本页即可上传原唱并创建项目。') }}</div>
        <div style="margin-top: 7px">
          <button type="button" class="btn btn-sm btn-primary" @click="navigateTo('settings')">
            <AppIcon name="settings" :size="13" /> {{ t('前往设置安装') }}
          </button>
        </div>
      </div>
    </div>
    <div v-else-if="!hasBackend" class="callout danger">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">{{ t('本地后端尚未就绪，无法导入原唱。请先到设置页查看运行环境，或回首页重试连接。') }}</div>
    </div>

    <!-- single-column groups: upload original → project settings (no side-by-side unequal columns) -->
    <section class="card card-pad upload-card" data-testid="new-upload">
      <div class="page-section-head">
        <div>
          <div class="eyebrow">{{ t('STEP 1 · 原唱文件') }}</div>
          <div class="page-section-title">
            <AppIcon name="upload" :size="17" /> {{ t('上传原唱') }}
            <span class="badge badge-danger">{{ t('必填') }}</span>
          </div>
        </div>
        <span class="page-section-sub">{{ t('支持 .ncm 自动解密') }}</span>
      </div>

      <DropZone
        v-if="!source"
        :title="t('把原唱音频拖到这里，或点击选择文件')"
        :desc="t('支持网易云 .ncm 加密文件（自动解密为 mp3），也支持 mp3 / wav / flac / m4a / aac / ogg 等常见格式；视频文件（mp4 / mkv / mov）会自动提取音轨。')"
        :hint="t('拖拽上传经浏览器 base64 传输，超大无损文件建议用「选择文件」直接读取本地路径')"
        icon="fileAudio"
        :button-text="t('选择原唱文件')"
        :busy="intake.uploading.value || importRunner.isBusy.value"
        :disabled="!backendOk || importing"
        :progress-text="t('正在上传 {done} / {total} · {current}', { done: intake.upload.done + 1, total: intake.upload.total, current: intake.upload.current })"
        :progress-pct="intake.upload.total ? Math.round((intake.upload.done / intake.upload.total) * 100) : -1"
        :formats="['NCM', 'MP3', 'WAV', 'FLAC', 'M4A', 'AAC', 'OGG', 'MP4', 'MKV']"
        @pick="onPick"
        @drop="onDrop"
      />

      <div v-else class="picked card-inner">
        <div class="picked-cover" :style="{ background: '#3a3f46' }">
          <AppIcon name="fileAudio" :size="22" />
        </div>
        <div class="picked-body">
          <div class="picked-title-row">
            <span class="picked-name" :title="source.name">{{ source.name }}</span>
            <span class="badge badge-ok"><AppIcon name="check" :size="11" /> {{ t('已选择') }}</span>
            <span v-if="source.kind === 'file'" class="badge badge-neutral">{{ formatBytes(source.size) }}</span>
            <span v-else class="badge badge-neutral">{{ t('本地路径') }}</span>
          </div>
          <div class="picked-sub">
            <template v-if="source.kind === 'file'">{{ t('拖拽文件将在创建项目时上传到工作区（原始文件不会被修改）。') }}</template>
            <template v-else>
              <span class="mono picked-path" :title="source.path">{{ source.path }}</span>
              <span class="faint">{{ t('· 已复制到工作区 uploads') }}</span>
            </template>
          </div>
          <div v-if="source.kind === 'file'" class="picked-preview">
            <AppIcon name="headphones" :size="13" />
            <audio :src="source.url" controls preload="metadata" class="audio-preview" :aria-label="t('试听原唱预览')"></audio>
          </div>
          <div v-else class="picked-preview hint">
            <AppIcon name="info" :size="12" /> {{ t('创建项目后可在项目页试听原曲；如需先试听，可将文件直接拖入本页。') }}
          </div>
        </div>
        <div class="picked-actions">
          <button type="button" class="btn btn-sm" :disabled="importing || !backendOk" @click="onPick">
            <AppIcon name="refresh" :size="13" /> {{ t('更换原唱') }}
          </button>
          <button type="button" class="icon-btn danger btn-sm" :disabled="importing" :aria-label="t('移除已选原唱')" :title="t('移除')" @click="clearSource">
            <AppIcon name="trash" :size="14" />
          </button>
        </div>
      </div>

      <div v-if="sourceError" class="field-error"><AppIcon name="alert" :size="12" /> {{ sourceError }}</div>

      <!-- upload failure details -->
      <div v-if="intake.failed.value.length" class="callout danger" style="margin-top: 2px">
        <AppIcon name="alert" :size="15" class="callout-icon" />
        <div class="callout-body">
          <div class="callout-title">{{ t('原唱上传失败') }}</div>
          <div v-for="f in intake.failed.value" :key="f.name" style="font-size: 11.5px">· {{ t('{name}：{err}', { name: f.name, err: tm(f.error) }) }}</div>
        </div>
      </div>

      <JobProgress v-if="job" :job="job" :title="t('导入原唱')" />

      <div class="np-tips">
        <div class="np-tip"><AppIcon name="shield" :size="14" /><span>{{ t('请仅导入你合法拥有的音频；.ncm 解密仅限个人合法获得的文件。') }}</span></div>
        <div class="np-tip"><AppIcon name="info" :size="14" /><span>{{ t('导入只做解密、复制与读取元数据，不做音质转换；原曲保留在项目内，方便随时重新分离。') }}</span></div>
      </div>
    </section>

    <section class="card card-pad settings-card" data-testid="new-settings">
      <div class="page-section-head">
        <div>
          <div class="eyebrow">{{ t('STEP 2 · 项目设置') }}</div>
          <div class="page-section-title"><AppIcon name="edit" :size="17" /> {{ t('名称与分离选项') }}</div>
        </div>
        <span class="badge badge-accent"><AppIcon name="sparkles" :size="11" /> {{ t('默认值即可开始') }}</span>
      </div>

      <div class="field">
        <label class="field-label" for="np-name">{{ t('项目名称') }} <span class="opt">{{ t('可选') }}</span></label>
        <input
          id="np-name"
          v-model.trim="projectName"
          class="input"
          type="text"
          maxlength="60"
          :placeholder="defaultName ? t('默认使用：{name}', { name: defaultName }) : t('默认使用原唱文件名')"
          :disabled="importing"
          autocomplete="off"
          spellcheck="false"
        />
        <div class="field-hint">
          {{ t('留空则使用原唱文件名；') }}<code class="inline-code">.ncm</code>{{ t(' 导入后会自动使用歌曲元数据（歌名/歌手）回填项目名；填写自定义名称时优先使用你填写的名称（最多 60 字）。') }}
        </div>
      </div>

      <div class="np-block">
        <button type="button" class="np-collapse-head" :aria-expanded="optionsOpen" @click="optionsOpen = !optionsOpen">
          <span class="np-collapse-title"><AppIcon name="separate" :size="15" /> {{ t('默认分离选项') }}</span>
          <span class="np-collapse-summary">{{ optionsSummary }}</span>
          <AppIcon :name="optionsOpen ? 'chevronDown' : 'chevronRight'" :size="14" class="np-chevron" />
        </button>
        <div v-if="optionsOpen" class="np-options">
          <SeparateOptions v-model="options" :disabled="importing" :show-blockers="true" compact />
        </div>
        <div v-else class="field-hint" style="padding: 0 2px">
          {{ t('默认使用 ') }}<b class="text-accent">HQ3 + {{ t('去混响') }} + {{ t('降噪') }}</b>{{ t('（单人声），可直接开始；展开可切换 Kim / Karaoke、多人声分轨等选项。') }}
        </div>
      </div>

      <div class="np-block">
        <label class="auto-sep" :class="{ disabled: !canAutoSeparate || importing }">
          <input v-model="autoSeparate" type="checkbox" :disabled="!canAutoSeparate || importing" />
          <span class="auto-sep-body">
            <span class="auto-sep-title">{{ t('创建后自动开始分离') }}</span>
            <span class="auto-sep-desc">{{ t('创建项目后立即执行「分离 → 去混响 → 降噪（→ 多人声分轨）」，并自动跳到项目页查看进度。') }}</span>
          </span>
        </label>
        <div v-if="!canAutoSeparate" class="callout warn" style="margin-top: 7px">
          <AppIcon name="alert" :size="15" class="callout-icon" />
          <div class="callout-body">
            <div class="callout-title">{{ t('当前缺少分离所需资源，将只导入不自动分离') }}</div>
            <div v-for="b in blockers" :key="b" style="font-size: 11.5px; line-height: 1.6">· {{ b }}</div>
            <div style="margin-top: 5px; font-size: 11.5px">
              {{ t('可展开上方选项关闭缺少模型的开关（如去混响 / 降噪），或') }}
              <button type="button" class="text-link" @click="navigateTo('settings')">{{ t('前往设置下载') }}</button>{{ t('后再开始分离。') }}
            </div>
          </div>
        </div>
        <div v-else-if="effectiveAuto" class="auto-sep-note">
          <AppIcon name="info" :size="12" /> {{ t('将使用当前选项：{opts}；分离期间可随时离开，任务在后台继续。', { opts: optionsSummary }) }}
        </div>
      </div>

      <div class="np-flow">
        <div class="np-flow-title">{{ t('创建后会发生什么') }}</div>
        <div class="np-flow-steps">
          <span class="nf-step"><b>1</b> {{ t('导入原唱') }}<span v-if="effectiveAuto" class="nf-auto">{{ t('自动') }}</span></span>
          <AppIcon name="chevronRight" :size="12" />
          <span class="nf-step" :class="{ muted: !effectiveAuto }"><b>2</b> {{ t('分离人声与伴奏') }}<span v-if="effectiveAuto" class="nf-auto">{{ t('自动') }}</span></span>
          <AppIcon name="chevronRight" :size="12" />
          <span class="nf-step muted"><b>3</b> {{ t('音色转换（可选）') }}</span>
          <AppIcon name="chevronRight" :size="12" />
          <span class="nf-step muted"><b>4</b> {{ t('混音导出') }}</span>
        </div>
      </div>
    </section>

    <!-- fixed bottom action bar: summary + primary action (always visible) -->
    <BottomActionBar
      :primary-label="primaryLabel"
      :primary-icon="effectiveAuto ? 'zap' : 'plus'"
      :primary-loading="importing"
      :primary-loading-label="primaryLabel"
      :primary-disabled="!canSubmit"
      :primary-title="submitBlockReason || t('创建项目')"
      :aria-label="t('新建项目操作栏')"
      @primary="onSubmit"
    >
      <template #summary>
        <span class="ab-text" :title="source ? t('原唱：{name}', { name: source.name }) : t('原唱：未选择')"><b>{{ t('原唱') }}</b> <span class="ab-ell" :title="source ? source.name : t('未选择')">{{ source ? source.name : t('未选择') }}</span></span>
        <span class="ab-dot" aria-hidden="true">·</span>
        <span class="ab-text" :title="t('项目名称：{name}', { name: displayName })"><b>{{ t('项目名') }}</b> <span class="ab-ell" :title="projectName.trim() || defaultName || t('默认名称')">{{ projectName.trim() || defaultName || t('默认名称') }}</span></span>
        <span class="ab-dot" aria-hidden="true">·</span>
        <span class="ab-text" :title="autoTitle"><b>{{ t('自动分离') }}</b> <span class="ab-ell">{{ effectiveAuto ? t('开') : t('关') }}</span></span>
        <template v-if="submitBlockReason">
          <span class="ab-dot" aria-hidden="true">·</span>
          <span class="ab-chip warn" :title="submitBlockReason"><AppIcon name="alert" :size="12" /> <b>{{ submitBlockReason }}</b></span>
        </template>
        <template v-else-if="!canAutoSeparate">
          <span class="ab-dot" aria-hidden="true">·</span>
          <span class="ab-chip warn" :title="t('缺少分离所需资源，仅导入不自动分离（可展开默认分离选项调整）')"><AppIcon name="alert" :size="12" /> <b>{{ t('缺少分离所需资源，仅导入不自动分离') }}</b></span>
        </template>
      </template>

      <template #actions>
        <button type="button" class="btn" :disabled="importing" @click="goBack">{{ t('取消') }}</button>
      </template>
    </BottomActionBar>
  </div>
</template>

<style scoped>

/* single-column groups (full-width cards, stacked — no side-by-side unequal columns) */
.upload-card,
.settings-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.upload-card .page-section-head,
.settings-card .page-section-head {
  margin-bottom: 0;
}

.upload-card .eyebrow,
.settings-card .eyebrow {
  margin-bottom: 3px;
}

.settings-card .field {
  max-width: 720px;
}



.card-inner {
  background: #1c1c1e;
}

.picked {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 11px 12px;
  border-radius: 8px;
  border: 1px solid rgba(77, 163, 255, 0.38);
  background: #2f3034;
  flex-wrap: wrap;
}

.picked-cover {
  width: 46px;
  height: 46px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #fff;
  flex: none;
  box-shadow: none;
}

.picked-body {
  flex: 1;
  min-width: 190px;
}

.picked-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.picked-name {
  font-size: 14px;
  font-weight: 720;
  color: #fff;
  word-break: break-all;
  line-height: 1.4;
}

.picked-sub {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
  margin-top: 3px;
}

.picked-path {
  font-size: 11px;
  color: var(--text-2);
  word-break: break-all;
}

.picked-preview {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 8px;
  font-size: 11.5px;
  color: var(--muted);
}

.picked-preview.hint {
  align-items: flex-start;
  color: var(--faint);
  font-size: 11px;
  line-height: 1.55;
}

.audio-preview {
  height: 32px;
  flex: 1;
  min-width: 180px;
  max-width: 340px;
}

.picked-actions {
  display: flex;
  align-items: center;
  gap: 5px;
  flex: none;
}

.np-tips {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding-top: 9px;
  border-top: 1px dashed var(--border);
}

.np-tip {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.6;
}

.np-tip svg {
  flex: none;
  margin-top: 2px;
  color: #6ab4ff;
}

.inline-code {
  font-family: var(--mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(77, 163, 255, 0.14);
  color: #9ecbff;
  border: 1px solid rgba(77, 163, 255, 0.24);
}

.np-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
}

.np-collapse-head {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  color: var(--text);
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.np-collapse-head:hover {
  border-color: var(--border-strong);
  background: #2a2a2d;
}

.np-collapse-head:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.np-collapse-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
  flex: none;
}

.np-collapse-summary {
  flex: 1;
  min-width: 0;
  text-align: right;
  font-size: 11.5px;
  color: #9ecbff;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.np-chevron {
  color: var(--faint);
  flex: none;
}

.np-options {
  padding: 10px 11px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  animation: fadeUp 0.18s ease both;
}

.auto-sep {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.auto-sep:hover:not(.disabled) {
  border-color: var(--border-strong);
}

.auto-sep:focus-within {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.auto-sep.disabled {
  opacity: 0.68;
  cursor: not-allowed;
}

.auto-sep input {
  accent-color: #4da3ff;
  width: 16px;
  height: 16px;
  margin: 2px 0 0;
  flex: none;
  cursor: pointer;
}

.auto-sep-title {
  display: block;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--text);
}

.auto-sep-desc {
  display: block;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
  margin-top: 1px;
}

.auto-sep-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.55;
  padding: 0 2px;
}

.auto-sep-note svg {
  flex: none;
  margin-top: 2px;
}

.np-flow {
  margin-top: 2px;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
}

.np-flow-title {
  font-size: 11px;
  font-weight: 700;
  color: var(--muted);
  margin-bottom: 6px;
}

.np-flow-steps {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--text-2);
}

.nf-step {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.nf-step b {
  width: 16px;
  height: 16px;
  border-radius: 5px;
  display: inline-grid;
  place-items: center;
  background: var(--accent-soft);
  color: #9ecbff;
  font-size: 11px;
  font-weight: 700;
}

.nf-step.muted {
  color: var(--faint);
}

.nf-auto {
  font-size: 11px;
  font-weight: 700;
  color: #7be387;
  background: var(--ok-soft);
  border: 1px solid rgba(76, 217, 100, 0.28);
  border-radius: 5px;
  padding: 0 4px;
  line-height: 15px;
}

@media (max-width: 640px) {
  .settings-card .field {
    max-width: none;
  }
}
</style>
