<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import JobProgress from '@/components/JobProgress.vue'
import { call } from '@/lib/bridge'
import {
  depsForModule,
  engineIssues,
  missingDepTotalMB,
  rvcPretrainedReady,
  uvrAuxReady,
  uvrModelReady,
} from '@/lib/derived'
import { formatMB, formatTimeAgo, platformLabel } from '@/lib/format'
import { app, navigate, refreshState } from '@/lib/store'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job } from '@/lib/types'

const state = computed(() => app.state)
const engines = computed(() => app.state?.engines)
const depsList = computed(() => app.state?.deps || [])
const settings = computed(() => app.state?.settings || {})
const issues = computed(() => engineIssues(app.state))
const taskErrors = computed(() => Object.entries(app.state?.task_errors || {}).filter(([, v]) => !!v))
const totalMB = computed(() => missingDepTotalMB(depsList.value))
const downloading = computed(() => runner.isBusy.value)

const runner = useTaskRunner({
  task: 'download_deps',
  onDone(job) {
    const result = (job.result || {}) as { downloaded?: string[] }
    const n = Array.isArray(result.downloaded) ? result.downloaded.length : 0
    if (n > 0) {
      toast.success(`依赖下载完成，共 ${n} 项`, '已自动重新检测引擎与模型状态；缺失列表已更新')
    } else {
      toast.info('下载任务已完成', '没有新增下载项；若仍缺少资源，请展开日志查看原因')
    }
  },
})

const job = computed(() => runner.job.value)

/* ------------------------------------------------------------ engine cards */

interface EngineChip {
  label: string
  ok: boolean
}

interface EnginePath {
  label: string
  value: string
  placeholder: string
}

interface EngineCard {
  key: string
  icon: string
  title: string
  subtitle: string
  ok: boolean
  partial: boolean
  statusText: string
  statusClass: string
  message: string
  chips: EngineChip[]
  paths: EnginePath[]
}

function uvrChip(key: string, label: string): EngineChip {
  return { label, ok: uvrModelReady(app.state, key) }
}

const uvrCard = computed<EngineCard>(() => {
  const uvr = engines.value?.uvr
  const ok = !!uvr?.ok
  const chips: EngineChip[] = [
    uvrChip('hq3', 'HQ3'),
    uvrChip('kim', 'Kim'),
    uvrChip('karaoke', 'Karaoke'),
    uvrChip('dereverb', '去混响'),
    uvrChip('denoise', '降噪'),
    { label: '索引文件', ok: uvrAuxReady(app.state) },
  ]
  const missing = chips.filter((c) => !c.ok).length
  return {
    key: 'uvr',
    icon: 'waveform',
    title: 'UVR · 人声分离',
    subtitle: '把原曲拆成伴奏与干净人声',
    ok,
    partial: ok && missing > 0,
    statusText: !ok ? '未就绪' : missing > 0 ? `部分就绪（缺 ${missing} 项）` : '就绪',
    statusClass: !ok ? 'badge-danger' : missing > 0 ? 'badge-warn' : 'badge-ok',
    message: uvr?.message || (ok ? '' : '未找到 UVR 环境（需要安装 audio-separator）'),
    chips,
    paths: [
      { label: 'UVR Python', value: uvr?.python || '', placeholder: '未检测到 UVR Python 环境' },
      { label: 'UVR 模型目录', value: settings.value.uvr_models_dir || '', placeholder: '未设置 UVR 模型目录' },
    ],
  }
})

const rvcCard = computed<EngineCard>(() => {
  const rvc = engines.value?.rvc
  const ok = !!rvc?.ok
  const keys: Array<[string, string]> = [
    ['contentvec', 'ContentVec'],
    ['rmvpe', 'RMVPE'],
    ['fcpe', 'FCPE'],
    ['swift', 'Swift'],
    ['f0G40k', 'f0G40k'],
    ['f0D40k', 'f0D40k'],
  ]
  const chips = keys.map(([k, label]) => ({ label, ok: rvcPretrainedReady(app.state, k) }))
  const missing = chips.filter((c) => !c.ok).length
  return {
    key: 'rvc',
    icon: 'rvc',
    title: 'RVC · 音色转换 / 训练',
    subtitle: 'Applio 推理与训练引擎',
    ok,
    partial: ok && missing > 0,
    statusText: !ok ? '未就绪' : missing > 0 ? `部分就绪（缺 ${missing} 项）` : '就绪',
    statusClass: !ok ? 'badge-danger' : missing > 0 ? 'badge-warn' : 'badge-ok',
    message: rvc?.message || (ok ? '' : '未找到 RVC（Applio）环境'),
    chips,
    paths: [
      { label: 'Applio 目录', value: rvc?.dir || '', placeholder: '未检测到 Applio 目录' },
      { label: 'RVC Python', value: rvc?.python || '', placeholder: '未检测到 RVC Python 环境' },
      { label: 'RVC 模型目录', value: settings.value.rvc_models_dir || '', placeholder: '未设置 RVC 模型目录' },
    ],
  }
})

const diarCard = computed<EngineCard>(() => {
  const d = engines.value?.diarization
  const ok = !!d?.ok
  const depCount = depsForModule(app.state, 'diarization').length
  const chips: EngineChip[] = [
    { label: 'sherpa-onnx 运行时', ok },
    { label: '离线说话人模型', ok: ok && depCount === 0 },
  ]
  const full = ok && depCount === 0
  return {
    key: 'diarization',
    icon: 'users',
    title: '多人声分轨',
    subtitle: '离线说话人分离（sherpa-onnx）',
    ok: full,
    partial: ok && depCount > 0,
    statusText: !ok ? '不可用' : depCount > 0 ? '模型待下载' : '就绪',
    statusClass: !full ? (ok ? 'badge-warn' : 'badge-warn') : 'badge-ok',
    message:
      d?.message ||
      (!ok
        ? '未安装 sherpa-onnx，多人声分轨不可用（仍可正常按单人声分离）'
        : depCount > 0
          ? '缺少离线说话人模型，可一键下载'
          : ''),
    chips,
    paths: [],
  }
})

const ffmpegCard = computed<EngineCard>(() => {
  const path = settings.value.ffmpeg || ''
  const ok = !!path
  return {
    key: 'ffmpeg',
    icon: 'movie',
    title: 'FFmpeg',
    subtitle: '音频解码 / 转码 / MP3 导出',
    ok,
    partial: false,
    statusText: ok ? '就绪' : '未检测到',
    statusClass: ok ? 'badge-ok' : 'badge-warn',
    message: ok ? '' : '未检测到 ffmpeg；WAV 导出不受影响，MP3 导出与部分音频处理可能不可用',
    chips: [],
    paths: [{ label: 'FFmpeg 路径', value: path, placeholder: '未检测到 ffmpeg（可安装后刷新，或在高级设置中指定）' }],
  }
})

const cards = computed<EngineCard[]>(() => [uvrCard.value, rvcCard.value, diarCard.value, ffmpegCard.value])

const engineMissing = computed(() => {
  const uvrOk = !!engines.value?.uvr?.ok
  const rvcOk = !!engines.value?.rvc?.ok
  return { uvr: !uvrOk, rvc: !rvcOk }
})

/* ------------------------------------------------------------ actions */

const refreshing = computed(() => app.refreshing)

async function onRefresh(): Promise<void> {
  if (refreshing.value) return
  const s = await refreshState({ toastOnError: true })
  if (s) toast.success('已重新检测引擎与模型状态')
}

const openingWorkspace = ref(false)
async function onOpenWorkspace(): Promise<void> {
  if (openingWorkspace.value) return
  openingWorkspace.value = true
  try {
    await call('open_workspace')
    toast.success('已打开工作区文件夹', state.value?.workspace || '')
  } catch {
    /* call() already toasted */
  } finally {
    openingWorkspace.value = false
  }
}

function onDownload(): void {
  if (downloading.value) return
  if (!depsList.value.length) {
    toast.info('没有缺失的依赖需要下载')
    return
  }
  void runner.submit({})
}

async function copyText(text: string, what = '路径'): Promise<void> {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    toast.success(`已复制${what}`)
  } catch {
    toast.warning('复制失败，请手动选择文本复制')
  }
}

/* ------------------------------------------------------------ path settings */

const SETTING_FIELDS: Array<{ key: string; label: string; hint: string; placeholder: string }> = [
  { key: 'uvr_python', label: 'UVR Python', hint: 'audio-separator 所在虚拟环境的 python 可执行文件', placeholder: '留空 = 自动探测（例如 ../envs/uvr/bin/python）' },
  { key: 'rvc_dir', label: 'RVC（Applio）目录', hint: '包含 core.py 与 rvc/ 的 Applio 根目录', placeholder: '留空 = 自动探测（例如 ../rvc/Applio）' },
  { key: 'rvc_python', label: 'RVC Python', hint: 'Applio 使用的 python 可执行文件', placeholder: '留空 = 自动探测（Applio/.venv/bin/python）' },
  { key: 'uvr_models_dir', label: 'UVR 模型目录', hint: '存放 UVR 分离 / 去混响 / 降噪模型与索引 json', placeholder: '留空 = 自动探测（例如 ../models/uvr）' },
  { key: 'rvc_models_dir', label: 'RVC 模型目录', hint: '每个子目录一个音色模型（目录名即模型名）', placeholder: '留空 = 默认工作区 models/rvc' },
  { key: 'ffmpeg', label: 'FFmpeg 路径', hint: 'ffmpeg 可执行文件；留空时自动在 PATH 中查找', placeholder: '留空 = 自动查找（例如 /opt/homebrew/bin/ffmpeg）' },
]

const advOpen = ref(false)
const dirty = ref(false)
const saving = ref(false)
const advForm = reactive<Record<string, string>>({
  uvr_python: '',
  rvc_dir: '',
  rvc_python: '',
  uvr_models_dir: '',
  rvc_models_dir: '',
  ffmpeg: '',
})

function syncAdvForm(): void {
  const s = settings.value
  for (const f of SETTING_FIELDS) {
    advForm[f.key] = typeof s[f.key] === 'string' ? (s[f.key] as string) : ''
  }
  dirty.value = false
}

watch(
  settings,
  () => {
    if (!dirty.value) syncAdvForm()
  },
  { immediate: true, deep: true },
)

function markDirty(): void {
  dirty.value = true
}

async function saveAdv(reset = false): Promise<void> {
  if (saving.value || refreshing.value) return
  saving.value = true
  try {
    const patch: Record<string, string> = {}
    for (const f of SETTING_FIELDS) {
      patch[f.key] = reset ? '' : String(advForm[f.key] || '').trim()
    }
    await call('save_settings', patch)
    await refreshState({ silent: true, force: true })
    syncAdvForm()
    toast.success(reset ? '已清空路径设置并恢复自动探测' : '设置已保存，并已重新检测引擎状态')
  } catch {
    /* call() already toasted */
  } finally {
    saving.value = false
  }
}

/* ------------------------------------------------------------ footer facts */

const platformText = computed(() => platformLabel(state.value?.platform))
const versionText = computed(() => state.value?.version || '0.1.0')
const adoptedTasks = computed(() => state.value?.tasks || [])
const mock = computed(() => app.mock)

const OPEN_SOURCE = [
  'Applio（RVC 推理与训练，MIT）',
  'audio-separator / UVR 模型',
  'sherpa-onnx（离线说话人分离）',
  'ncmdump / FFmpeg',
  'pywebview',
  'Vue 3 · Vite · TypeScript',
]

onMounted(() => {
  syncAdvForm()
  void runner.resume()
})
</script>

<template>
  <div class="settings-page">
    <!-- task errors -->
    <div v-if="taskErrors.length || engines?.error" class="callout danger">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">部分后端模块加载失败，相关功能可能不可用</div>
        <div v-if="engines?.error" class="err-line"><b>引擎检测：</b>{{ engines.error }}</div>
        <div v-for="[mod, err] in taskErrors" :key="mod" class="err-line">
          <b>{{ mod }}：</b><span class="mono">{{ err }}</span>
        </div>
        <div class="err-hint">通常是缺少 Python 依赖、模块文件未落盘或路径不正确。请检查安装是否完整，或查看 docs/INSTALL.md。</div>
      </div>
    </div>

    <!-- header actions -->
    <div class="settings-top">
      <div class="row-wrap">
        <button type="button" class="btn" :disabled="refreshing" @click="onRefresh">
          <span v-if="refreshing" class="spinner" />
          <AppIcon v-else name="refresh" :size="15" />
          {{ refreshing ? '正在检测引擎…' : '刷新引擎检测' }}
        </button>
        <button type="button" class="btn" :disabled="openingWorkspace" @click="onOpenWorkspace">
          <span v-if="openingWorkspace" class="spinner" />
          <AppIcon v-else name="folderOpen" :size="15" />
          打开工作目录
        </button>
      </div>
      <div v-if="app.lastRefreshAt" class="top-meta">
        <AppIcon name="clock" :size="12" /> 上次检测：{{ formatTimeAgo(new Date(app.lastRefreshAt).toISOString()) }}
        <span v-if="refreshing" class="text-accent">· 检测中，首次探测可能需要 10–30 秒</span>
      </div>
    </div>

    <!-- engine cards -->
    <section class="engine-grid">
      <article v-for="c in cards" :key="c.key" class="engine-card card" :class="{ ok: c.ok && !c.partial, warn: !c.ok || c.partial }">
        <div class="ec-head">
          <div class="ec-icon" :class="{ ok: c.ok && !c.partial }">
            <AppIcon :name="c.icon" :size="20" />
          </div>
          <div class="ec-title-wrap">
            <div class="ec-title">{{ c.title }}</div>
            <div class="ec-sub">{{ c.subtitle }}</div>
          </div>
          <span class="badge" :class="c.statusClass">
            <span class="dot" :class="c.ok && !c.partial ? 'dot-ok' : c.ok ? 'dot-warn' : 'dot-danger'" />
            {{ c.statusText }}
          </span>
        </div>
        <div v-if="c.message" class="ec-msg" :class="{ bad: !c.ok }">
          <AppIcon name="info" :size="13" /> {{ c.message }}
        </div>
        <div v-if="c.chips.length" class="ec-chips">
          <span v-for="chip in c.chips" :key="chip.label" class="ec-chip" :class="{ ok: chip.ok }" :title="chip.ok ? `${chip.label} 已就绪` : `${chip.label} 缺失`">
            <span class="dot" :class="chip.ok ? 'dot-ok' : 'dot-idle'" /> {{ chip.label }}
          </span>
        </div>
        <div v-if="c.paths.length" class="ec-paths">
          <div v-for="p in c.paths" :key="p.label" class="ec-path">
            <div class="ec-path-label">{{ p.label }}</div>
            <div class="path-box">
              <div class="path-text" :class="{ empty: !p.value }">{{ p.value || p.placeholder }}</div>
              <button
                v-if="p.value"
                type="button"
                class="icon-btn btn-sm"
                :aria-label="`复制 ${p.label}`"
                title="复制路径"
                @click="copyText(p.value, p.label)"
              >
                <AppIcon name="copy" :size="12" />
              </button>
            </div>
          </div>
        </div>
      </article>
    </section>

    <!-- deps -->
    <section class="card card-pad deps-card">
      <div class="section-head">
        <div>
          <div class="eyebrow">DEPENDENCIES · 模型与资源</div>
          <div class="panel-title">
            <AppIcon name="download" :size="17" />
            {{ depsList.length ? `缺失依赖（${depsList.length} 项）` : '依赖检查' }}
            <span v-if="depsList.length" class="count">约 {{ formatMB(totalMB) }}</span>
          </div>
        </div>
        <div class="row-wrap">
          <button
            v-if="depsList.length"
            type="button"
            class="btn btn-primary"
            :disabled="downloading || refreshing"
            :title="downloading ? '正在下载依赖…' : '一键下载全部缺失的模型与资源'"
            @click="onDownload"
          >
            <span v-if="downloading" class="spinner" />
            <AppIcon v-else name="download" :size="15" />
            {{ downloading ? '正在下载…' : `一键下载全部（${depsList.length} 项）` }}
          </button>
          <span v-else class="badge badge-ok"><AppIcon name="check" :size="12" /> 全部就绪</span>
        </div>
      </div>

      <template v-if="depsList.length">
        <div class="deps-list">
          <div v-for="d in depsList" :key="d.id" class="dep-row">
            <div class="dep-icon"><AppIcon name="download" :size="14" /></div>
            <div class="dep-main">
              <div class="dep-label">{{ d.label || d.id }}</div>
              <div class="dep-id mono">{{ d.id }}{{ d.filename ? ` · ${d.filename}` : '' }}</div>
            </div>
            <span class="badge badge-neutral dep-mod">{{ d.module || 'other' }}</span>
            <span class="dep-size num">{{ formatMB(d.size_mb) }}</span>
          </div>
        </div>
        <div class="deps-notes">
          <div class="dep-note">
            <AppIcon name="info" :size="13" />
            <span>
              下载源会依次尝试镜像与备用地址；已存在的文件会自动跳过。模型较大（合计约 {{ formatMB(totalMB) }}），请保持网络稳定。
              下载期间可切换页签，任务在后台继续；完成后会自动重新检测。
            </span>
          </div>
          <div v-if="engineMissing.uvr || engineMissing.rvc" class="dep-note warn">
            <AppIcon name="alert" :size="13" />
            <span>
              检测到{{ engineMissing.uvr ? ' UVR ' : '' }}{{ engineMissing.uvr && engineMissing.rvc ? '与' : '' }}{{ engineMissing.rvc ? ' RVC ' : '' }}引擎环境未安装：
              一键下载只补齐模型与预训练资源，引擎本体（UVR / Applio / FFmpeg）需按 <code class="inline-code">docs/INSTALL.md</code> 或安装脚本安装；
              也可在上方「高级设置 · 路径配置」中手动指定已有环境路径。
            </span>
          </div>
          <div class="dep-note">
            <AppIcon name="shield" :size="13" />
            <span>网络受限时可在终端设置代理后重试，或参考 <code class="inline-code">docs/INSTALL.md</code> 手动下载模型放到对应目录，再点击「刷新引擎检测」。</span>
          </div>
        </div>
      </template>
      <div v-else class="deps-ready">
        <div class="dr-icon"><AppIcon name="check" :size="20" :stroke-width="2.4" /></div>
        <div>
          <div class="dr-title">所有依赖已就绪，可以开始制作</div>
          <div class="dr-desc">UVR 分离模型、RVC 预训练资源与多人声离线模型均已就位；若引擎状态仍显示未就绪，请检查上方路径或安装环境。</div>
        </div>
        <button type="button" class="btn btn-sm" @click="navigate('library')">
          <AppIcon name="library" :size="13" /> 去素材库
        </button>
      </div>

      <JobProgress v-if="job" :job="job" title="下载缺失依赖" />
    </section>

    <!-- workspace & paths -->
    <div class="settings-grid">
      <section class="card card-pad ws-card">
        <div class="eyebrow">WORKSPACE · 工作目录</div>
        <div class="panel-title"><AppIcon name="folderOpen" :size="17" /> 本机文件位置</div>
        <div class="panel-sub" style="margin-top: 4px">
          歌曲、模型、导出文件都保存在本机工作目录；不会上传到云端，也没有账号与遥测。
        </div>
        <div class="path-box ws-path">
          <div class="path-text">{{ state?.workspace || '尚未读取到工作目录' }}</div>
          <button type="button" class="icon-btn btn-sm" aria-label="复制工作目录路径" title="复制路径" @click="copyText(state?.workspace || '', '工作目录路径')">
            <AppIcon name="copy" :size="13" />
          </button>
        </div>
        <div class="ws-actions">
          <button type="button" class="btn btn-primary" :disabled="openingWorkspace" @click="onOpenWorkspace">
            <span v-if="openingWorkspace" class="spinner" />
            <AppIcon v-else name="folderOpen" :size="15" /> 打开工作目录
          </button>
          <button type="button" class="btn" :disabled="refreshing" @click="onRefresh">
            <span v-if="refreshing" class="spinner" />
            <AppIcon v-else name="refresh" :size="14" /> 刷新引擎检测
          </button>
        </div>
        <div class="ws-tree">
          <div class="ws-tree-row"><span class="mono">projects/&lt;项目&gt;/</span><span>原曲、<code class="inline-code">stems/</code>、<code class="inline-code">exports/</code>（导出文件在项目内 exports）</span></div>
          <div class="ws-tree-row"><span class="mono">models/rvc/&lt;模型名&gt;/</span><span>RVC 保存点、索引与试听（或使用上方自定义的 RVC 模型目录）</span></div>
          <div class="ws-tree-row"><span class="mono">models/diarization/</span><span>多人声离线模型</span></div>
          <div class="ws-tree-row"><span class="mono">uploads/ · logs/ · settings.json</span><span>拖拽上传缓存、日志、路径设置</span></div>
        </div>
        <div class="ws-warn">
          <AppIcon name="alert" :size="13" />
          <span>删除项目会同时删除该项目的原曲、stems、转换轨与项目内导出文件；删除模型会删除保存点与试听。均不可恢复，请谨慎操作。建议为工作目录预留充足磁盘空间。</span>
        </div>
      </section>

      <section class="card card-pad adv-card">
        <div class="section-head">
          <div>
            <div class="eyebrow">ADVANCED · 路径配置</div>
            <div class="panel-title"><AppIcon name="sliders" :size="17" /> 高级设置</div>
          </div>
          <button type="button" class="btn btn-sm" :aria-expanded="advOpen" @click="advOpen = !advOpen">
            {{ advOpen ? '收起' : '展开' }}
            <AppIcon name="chevronDown" :size="13" :class="{ rot: advOpen }" />
          </button>
        </div>
        <div class="panel-sub">
          默认自动探测引擎与模型目录，一般无需修改。若你把 UVR / Applio / 模型放在自定义位置，可在此手动指定；留空表示自动探测。
        </div>

        <div v-if="advOpen" class="adv-form">
          <div v-for="f in SETTING_FIELDS" :key="f.key" class="field">
            <label class="field-label" :for="`set-${f.key}`">{{ f.label }}</label>
            <input
              :id="`set-${f.key}`"
              v-model="advForm[f.key]"
              class="input input-sm mono"
              type="text"
              :placeholder="f.placeholder"
              :disabled="saving"
              autocomplete="off"
              spellcheck="false"
              @input="markDirty"
            />
            <div class="field-hint">{{ f.hint }}</div>
          </div>
          <div class="adv-actions">
            <button type="button" class="btn btn-primary btn-sm" :disabled="saving || refreshing" @click="saveAdv(false)">
              <span v-if="saving" class="spinner" />
              <AppIcon v-else name="check" :size="13" /> 保存并重新检测
            </button>
            <button type="button" class="btn btn-sm" :disabled="saving || refreshing" @click="saveAdv(true)">
              <AppIcon name="refresh" :size="13" /> 清空并恢复自动探测
            </button>
            <span v-if="dirty" class="dirty-dot"><span class="dot dot-warn" /> 有未保存的修改</span>
          </div>
          <div class="field-hint adv-hint">
            修改会写入 <code class="inline-code">workspace/settings.json</code>，保存后立即重新检测引擎（可能需要几秒）；正在运行的任务不受影响。
          </div>
        </div>
        <div v-else class="adv-collapsed">
          <span class="faint small">已配置路径：</span>
          <span class="badge badge-neutral">UVR Python {{ settings.uvr_python ? '已设置' : '自动' }}</span>
          <span class="badge badge-neutral">Applio {{ settings.rvc_dir ? '已设置' : '自动' }}</span>
          <span class="badge badge-neutral">FFmpeg {{ settings.ffmpeg ? '已设置' : '自动' }}</span>
          <span v-if="dirty" class="dirty-dot"><span class="dot dot-warn" /> 有未保存的修改</span>
        </div>
      </section>
    </div>

    <!-- about & compliance -->
    <section class="card card-pad about-card">
      <div class="about-grid">
        <div class="about-main">
          <div class="eyebrow">ABOUT · 关于与合规</div>
          <div class="panel-title"><AppIcon name="shield" :size="17" /> 本地处理 · 隐私与版权提示</div>
          <div class="compliance">
            <div class="comp-item">
              <AppIcon name="lock" :size="15" />
              <div>
                <b>全本地处理</b>：音频分离、音色转换、训练与混音导出都在本机完成；音频不会上传到任何云端服务，应用不收集使用数据、无账号、无遥测。
                仅「一键下载依赖」会访问模型资源地址。
              </div>
            </div>
            <div class="comp-item">
              <AppIcon name="shield" :size="15" />
              <div>
                <b>版权与声音授权</b>：请仅处理你拥有合法授权的音乐素材；<code class="inline-code">.ncm</code> 解密仅限个人合法获得的文件；
                请仅使用本人或已获明确授权的声音训练 / 转换音色。翻唱作品的公开发布请遵守著作权法与各平台规则。
              </div>
            </div>
            <div class="comp-item">
              <AppIcon name="info" :size="15" />
              <div>
                <b>免责声明</b>：本软件按「现状」提供，不保证分离 / 转换 / 训练效果满足特定用途，也不保证不中断或无错误；因违反法律法规、侵犯他人权利或不当使用造成的后果由用户自行承担。应用内提示不构成法律意见。
              </div>
            </div>
          </div>
        </div>
        <div class="about-side">
          <div class="about-facts">
            <div class="af-row"><span>版本</span><span class="mono">{{ versionText }}</span></div>
            <div class="af-row"><span>平台</span><span>{{ platformText }}</span></div>
            <div class="af-row"><span>运行模式</span><span>{{ mock ? '浏览器 Mock 演示（非真实处理）' : '桌面端 · Python 桥接' }}</span></div>
            <div class="af-row"><span>已注册任务</span><span class="mono tasks">{{ adoptedTasks.length ? adoptedTasks.join(' / ') : '—' }}</span></div>
          </div>
          <div class="oss">
            <div class="oss-title">开源组件与许可</div>
            <div class="oss-list">
              <span v-for="o in OPEN_SOURCE" :key="o" class="oss-chip">{{ o }}</span>
            </div>
            <div class="oss-note">Applio 遵循 MIT 及其使用条款；各组件版权归原作者所有。详见 docs/INSTALL.md 与 LICENSE。</div>
          </div>
        </div>
      </div>
    </section>

    <div v-if="issues.length" class="callout warn issues-note">
      <AppIcon name="alert" :size="15" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">当前仍有 {{ issues.length }} 项环境提示未解决</div>
        <div v-for="i in issues" :key="i.key" class="issue-line">· <b>{{ i.label }}</b>：{{ i.detail }}</div>
        <div class="issue-hint">多数情况可通过上方「一键下载全部」补齐；引擎本体缺失请参考 docs/INSTALL.md 安装，或在上方高级设置中指定已有路径。</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings-page {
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

.err-line {
  font-size: 12px;
  line-height: 1.65;
  word-break: break-word;
}

.err-hint {
  font-size: 11.5px;
  color: var(--muted);
  margin-top: 5px;
  line-height: 1.6;
}

.settings-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.top-meta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
}

/* engine cards */
.engine-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.engine-card {
  padding: 15px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: border-color 0.18s ease;
}

.engine-card.ok {
  border-color: rgba(52, 211, 153, 0.22);
}

.engine-card.warn {
  border-color: rgba(251, 191, 36, 0.26);
}

.ec-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ec-icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--warn-soft);
  border: 1px solid rgba(251, 191, 36, 0.28);
  color: #fcd34d;
}

.ec-icon.ok {
  background: var(--ok-soft);
  border-color: rgba(52, 211, 153, 0.3);
  color: #6ee7b7;
}

.ec-title-wrap {
  flex: 1;
  min-width: 0;
}

.ec-title {
  font-size: 14px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.01em;
  line-height: 1.4;
}

.ec-sub {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.45;
  margin-top: 1px;
}

.ec-msg {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
  padding: 7px 9px;
  border-radius: 9px;
  background: var(--surface-2);
  border: 1px solid var(--border);
}

.ec-msg.bad {
  color: #fde68a;
  background: rgba(251, 191, 36, 0.07);
  border-color: rgba(251, 191, 36, 0.24);
}

.ec-msg svg {
  flex: none;
  margin-top: 2px;
}

.ec-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.ec-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 23px;
  padding: 0 7px;
  border-radius: 7px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.36);
  font-size: 10.5px;
  color: var(--faint);
}

.ec-chip .dot {
  width: 5px;
  height: 5px;
}

.ec-chip.ok {
  color: var(--text-2);
  border-color: rgba(52, 211, 153, 0.22);
  background: rgba(52, 211, 153, 0.06);
}

.ec-paths {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ec-path-label {
  font-size: 10.5px;
  font-weight: 650;
  color: var(--faint);
  margin-bottom: 2px;
  letter-spacing: 0.02em;
}

.ec-path .path-box {
  padding: 6px 8px;
}

/* deps */
.deps-card {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.deps-card .section-head {
  margin-bottom: 0;
}

.deps-card .eyebrow {
  margin-bottom: 3px;
}

.deps-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 3px;
}

.dep-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: rgba(7, 10, 18, 0.34);
}

.dep-icon {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: rgba(251, 191, 36, 0.12);
  color: #fcd34d;
  flex: none;
}

.dep-main {
  flex: 1;
  min-width: 0;
}

.dep-label {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--text);
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dep-id {
  font-size: 10.5px;
  color: var(--faint);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dep-mod {
  flex: none;
}

.dep-size {
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 650;
  color: var(--muted);
  width: 54px;
  text-align: right;
  flex: none;
}

.deps-notes {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding-top: 9px;
  border-top: 1px dashed var(--border);
}

.dep-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.6;
}

.dep-note svg {
  flex: none;
  margin-top: 2px;
  color: var(--faint);
}

.dep-note.warn {
  color: #fde68a;
}

.dep-note.warn svg {
  color: #fcd34d;
}

.deps-ready {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 13px;
  border: 1px solid rgba(52, 211, 153, 0.28);
  background: linear-gradient(90deg, rgba(52, 211, 153, 0.09), rgba(255, 255, 255, 0.015));
  flex-wrap: wrap;
}

.dr-icon {
  width: 38px;
  height: 38px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  background: var(--ok-soft);
  color: #6ee7b7;
  flex: none;
}

.dr-title {
  font-size: 13px;
  font-weight: 700;
  color: #fff;
  line-height: 1.4;
}

.dr-desc {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
  margin-top: 1px;
}

.deps-ready > div:nth-child(2) {
  flex: 1;
  min-width: 200px;
}

/* workspace + advanced */
.settings-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}

.ws-card,
.adv-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.ws-card .eyebrow,
.adv-card .eyebrow {
  margin-bottom: -3px;
}

.adv-card .section-head {
  margin-bottom: 0;
}

.adv-card .rot {
  transform: rotate(180deg);
  transition: transform 0.16s ease;
}

.ws-path {
  margin-top: 2px;
}

.ws-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.ws-tree {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 9px 10px;
  border-radius: 10px;
  background: rgba(7, 10, 18, 0.36);
  border: 1px solid var(--border);
}

.ws-tree-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.55;
}

.ws-tree-row .mono {
  color: #c4b5fd;
  font-size: 10.5px;
  flex: none;
}

.ws-warn {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11px;
  color: var(--warn);
  line-height: 1.6;
  padding: 8px 10px;
  border-radius: 9px;
  background: rgba(251, 191, 36, 0.06);
  border: 1px solid rgba(251, 191, 36, 0.22);
}

.ws-warn svg {
  flex: none;
  margin-top: 2px;
}

.adv-form {
  display: flex;
  flex-direction: column;
  gap: 11px;
  margin-top: 2px;
  animation: fadeUp 0.2s ease both;
}

.adv-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.dirty-dot {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--warn);
}

.dirty-dot .dot {
  width: 6px;
  height: 6px;
}

.adv-hint {
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.adv-collapsed {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 2px;
}

/* about */
.about-card {
  display: flex;
  flex-direction: column;
}

.about-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.75fr);
  gap: 18px;
}

.about-main .eyebrow {
  margin-bottom: 3px;
}

.compliance {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.comp-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  color: var(--muted);
  line-height: 1.7;
}

.comp-item > svg {
  flex: none;
  margin-top: 3px;
  color: #a5b4fc;
}

.comp-item b {
  color: var(--text);
  font-weight: 700;
}

.about-side {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
}

.about-facts {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 10px 11px;
  border-radius: 11px;
  background: rgba(7, 10, 18, 0.36);
  border: 1px solid var(--border);
}

.af-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.55;
}

.af-row > span:first-child {
  flex: none;
  color: var(--faint);
}

.af-row > span:last-child {
  text-align: right;
  min-width: 0;
  color: var(--text-2);
  word-break: break-word;
}

.af-row .tasks {
  font-size: 10.5px;
  color: #a5b4fc;
}

.oss {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.oss-title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--muted);
  text-transform: uppercase;
}

.oss-list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.oss-chip {
  font-size: 10.5px;
  color: var(--text-2);
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  line-height: 1.5;
}

.oss-note {
  font-size: 10.5px;
  color: var(--faint);
  line-height: 1.6;
}

.issues-note {
  margin-top: -2px;
}

.issue-line {
  font-size: 12px;
  line-height: 1.65;
}

.issue-hint {
  font-size: 11.5px;
  color: var(--muted);
  margin-top: 5px;
  line-height: 1.6;
}

@media (max-width: 1120px) {
  .engine-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .settings-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .about-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .dep-mod {
    display: none;
  }
  .dep-size {
    width: 46px;
  }
}
</style>
