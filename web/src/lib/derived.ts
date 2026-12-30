import { t, tm } from './i18n'
import type {
  AppState,
  Checkpoint,
  DepItem,
  Model,
  Project,
  SeparationOptions,
  Stem,
} from './types'

/* ------------------------------------------------------------------ project helpers */

export function findProject(state: AppState | null | undefined, projectId: string | null | undefined): Project | null {
  if (!state || !projectId) return null
  return state.projects.find((p) => p.id === projectId) ?? null
}

export function projectStems(project: Project | null | undefined): Stem[] {
  return project?.stems ?? []
}

export function findStem(project: Project | null | undefined, stemId: string | null | undefined): Stem | null {
  if (!project || !stemId) return null
  return (project.stems || []).find((s) => s.id === stemId) ?? null
}

export function sourceStemOf(project: Project | null | undefined, stem: Stem): Stem | null {
  if (!project || !stem.source_stem_id) return null
  return findStem(project, stem.source_stem_id)
}

export function convertedChildrenOf(project: Project | null | undefined, stemId: string): Stem[] {
  if (!project) return []
  return (project.stems || []).filter((s) => s.kind === 'converted' && s.source_stem_id === stemId)
}

export function convertedSourceIds(project: Project | null | undefined): Set<string> {
  const set = new Set<string>()
  for (const s of project?.stems || []) {
    if (s.kind === 'converted' && s.source_stem_id) set.add(s.source_stem_id)
  }
  return set
}

/** Stems that can be used as RVC source / training material. */
export function vocalStems(project: Project | null | undefined): Stem[] {
  return (project?.stems || []).filter((s) => s.kind === 'vocals' || s.kind === 'speaker' || s.kind === 'chorus')
}

export function convertedStems(project: Project | null | undefined): Stem[] {
  return (project?.stems || []).filter((s) => s.kind === 'converted')
}

/** v0.2.1: main title for a converted track = tone name (model_label first; old labels with "源 → 音色" are stripped). */
export function convertedToneName(
  stem: { kind?: string | null; label?: string | null; model_label?: string | null; model_id?: string | null } | null | undefined,
): string {
  if (!stem) return t('转换轨')
  const clean = (v: string | null | undefined): string => {
    let t = String(v || '').trim()
    const arrow = t.lastIndexOf('→')
    if (arrow >= 0) t = t.slice(arrow + 1).trim()
    return t
  }
  return clean(stem.model_label) || clean(stem.label) || clean(stem.model_id) || t('转换轨')
}

/** Checkpoint label for a stem (from model/checkpoint lookup; falls back to nothing for deleted models). */
export function convertedCheckpointName(
  stem: { model_id?: string | null; checkpoint_id?: string | null } | null | undefined,
  state: AppState | null | undefined,
): string {
  const m = findModel(state, stem?.model_id)
  return findCheckpoint(m, stem?.checkpoint_id)?.label || ''
}

/** Display title for any stem: converted tracks use the tone name, others keep their own label. */
export function stemDisplayName(stem: Stem | null | undefined): string {
  if (!stem) return ''
  return stem.kind === 'converted' ? convertedToneName(stem) : stem.label || ''
}

/** All stems that can appear in the mixer. */
export function mixableStems(project: Project | null | undefined): Stem[] {
  return (project?.stems || []).filter((s) =>
    ['instrumental', 'vocals', 'speaker', 'chorus', 'converted'].includes(s.kind),
  )
}

/** Default selection for RVC: main vocals + speakers (chorus optional). */
export function defaultConvertSelection(project: Project | null | undefined): string[] {
  return vocalStems(project)
    .filter((s) => s.kind !== 'chorus')
    .map((s) => s.id)
}

export interface ProjectStageInfo {
  key: 'imported' | 'separated' | 'converted' | 'exported'
  label: string
  cls: string
  desc: string
}

/** Primary lifecycle badge for a project card. */
export function projectStageInfo(project: Project, exported = false): ProjectStageInfo {
  const stems = project.stems || []
  const conv = stems.filter((s) => s.kind === 'converted').length
  if (exported) {
    return { key: 'exported', label: t('已导出'), cls: 'badge-info', desc: t('已导出混音成品') }
  }
  if (conv > 0) {
    return { key: 'converted', label: t('已转换'), cls: 'badge-accent', desc: t('已生成 {n} 条转换轨', { n: conv }) }
  }
  if (stems.length > 0 || project.state === 'separated') {
    return { key: 'separated', label: t('已分离'), cls: 'badge-ok', desc: t('已分离出伴奏与人声') }
  }
  return { key: 'imported', label: t('待分离'), cls: 'badge-warn', desc: t('已导入，等待分离') }
}

export interface ProjectProgress {
  imported: boolean
  separated: boolean
  voiced: boolean
  mixed: boolean
  /** Next suggested stage. */
  nextStage: 'separate' | 'voice' | 'mixer'
  nextLabel: string
}

/** Phase progress for the project detail header (导入 → 分离 → 音色 → 混音). */
export function projectProgress(project: Project, exported = false): ProjectProgress {
  const stems = project.stems || []
  const separated = stems.length > 0
  const voiced = stems.some((s) => s.kind === 'converted')
  return {
    imported: true,
    separated,
    voiced,
    mixed: exported,
    nextStage: !separated ? 'separate' : !voiced ? 'voice' : 'mixer',
    nextLabel: !separated ? t('开始分离') : !voiced ? t('去转换音色') : exported ? t('继续混音') : t('去混音导出'),
  }
}

/* ------------------------------------------------------------------ model helpers */

export function findModel(state: AppState | null | undefined, modelId: string | null | undefined): Model | null {
  if (!state || !modelId) return null
  return state.models.find((m) => m.id === modelId) ?? null
}

export function findCheckpoint(model: Model | null | undefined, checkpointId: string | null | undefined): Checkpoint | null {
  if (!model || !checkpointId) return null
  return model.checkpoints.find((c) => c.id === checkpointId) ?? null
}

export function activeCheckpoint(model: Model | null | undefined): Checkpoint | null {
  if (!model) return null
  return findCheckpoint(model, model.active_checkpoint_id) ?? model.checkpoints[0] ?? null
}

export function checkpointLabel(model: Model | null | undefined, checkpointId: string | null | undefined): string {
  const cp = findCheckpoint(model, checkpointId)
  if (cp) return cp.label
  return checkpointId || t('未知保存点')
}

export function modelHasUsableCheckpoint(model: Model | null | undefined): boolean {
  return !!model && Array.isArray(model.checkpoints) && model.checkpoints.length > 0
}

export function usableModels(state: AppState | null | undefined): Model[] {
  return (state?.models || []).filter((m) => modelHasUsableCheckpoint(m))
}

export function incompleteModels(state: AppState | null | undefined): Model[] {
  return (state?.models || []).filter((m) => !modelHasUsableCheckpoint(m))
}

/* ------------------------------------------------------------------ engine / deps readiness */

export function depModule(dep: DepItem): string {
  if (dep.module) return dep.module
  const id = dep.id || ''
  return id.split('.')[0] || 'other'
}

export function depsForModule(state: AppState | null | undefined, module: string): DepItem[] {
  return (state?.deps || []).filter((d) => depModule(d) === module)
}

function depPresent(state: AppState | null | undefined, ids: string[]): boolean {
  return (state?.deps || []).some((d) => ids.includes(d.id))
}

function flagReady(
  state: AppState | null | undefined,
  flags: Record<string, boolean> | undefined,
  key: string,
  depIds: string[],
): boolean {
  if (flags && typeof flags[key] === 'boolean') return flags[key]
  return !depPresent(state, depIds)
}

export const UVR_MODEL_OPTIONS: Array<{
  value: SeparationOptions['vocal_model']
  name: string
  title: string
  desc: string
  badge?: string
}> = [
  {
    value: 'hq3',
    name: 'HQ3',
    title: 'MDX HQ3',
    desc: t('通用均衡，速度快、稳定，大多数歌曲的稳妥选择。'),
    badge: t('推荐'),
  },
  {
    value: 'kim',
    name: 'Kim',
    title: 'Kim Vocal 2',
    desc: t('人声更干净，流行/欧美曲目常更好；伴奏可能略逊。'),
  },
  {
    value: 'karaoke',
    name: 'Karaoke',
    title: 'HP-Karaoke',
    desc: t('偏卡拉 OK / 伴奏优先，适合想要更完整伴奏时。'),
  },
]

export const UVR_MODEL_LABELS: Record<string, string> = {
  hq3: t('MDX HQ3 人声模型'),
  kim: t('Kim Vocal 2 人声模型'),
  karaoke: t('HP-Karaoke 人声模型'),
  dereverb: t('去混响模型（UVR-DeEcho-DeReverb）'),
  denoise: t('降噪模型（UVR-DeNoise）'),
}

export function uvrModelReady(state: AppState | null | undefined, key: string): boolean {
  const flags = state?.engines?.uvr?.models
  return flagReady(state, flags, key, [`uvr.${key}`])
}

export function uvrAuxReady(state: AppState | null | undefined): boolean {
  const uvr = state?.engines?.uvr
  if (uvr && typeof uvr.aux === 'boolean') return uvr.aux
  return !(state?.deps || []).some((d) => d.id.startsWith('uvr.aux') || d.id.startsWith('uvr.json'))
}

/** Reasons the selected separation options cannot run. Empty array = ready. */
export function uvrBlockers(state: AppState | null | undefined, options: SeparationOptions): string[] {
  if (!state) return [t('尚未读取到工作区状态，请点击右上角刷新')]
  const out: string[] = []
  const uvr = state.engines?.uvr
  if (!uvr || uvr.ok === false || !uvr.ok) {
    out.push(uvr?.message ? t('UVR 引擎未就绪：{msg}', { msg: tm(uvr.message) }) : t('UVR 引擎未就绪'))
  }
  if (!uvrAuxReady(state)) out.push(t('UVR 模型索引文件缺失'))
  const modelKey = options.vocal_model
  if (!uvrModelReady(state, modelKey)) {
    out.push(t('缺少{model}', { model: UVR_MODEL_LABELS[modelKey] || t('人声/伴奏模型') }))
  }
  if (options.dereverb && !uvrModelReady(state, 'dereverb')) out.push(t('缺少{model}', { model: UVR_MODEL_LABELS.dereverb }))
  if (options.denoise && !uvrModelReady(state, 'denoise')) out.push(t('缺少{model}', { model: UVR_MODEL_LABELS.denoise }))
  return out
}

export interface DiarizationStatus {
  ready: boolean
  reason: string
  deps: DepItem[]
}

export function diarizationStatus(state: AppState | null | undefined): DiarizationStatus {
  const d = state?.engines?.diarization
  const diarDeps = depsForModule(state, 'diarization')
  if (!d || d.ok === false || !d.ok) {
    return {
      ready: false,
      reason: d?.message ? tm(d.message) : t('未安装 sherpa-onnx 或缺少离线多人声模型'),
      deps: diarDeps,
    }
  }
  if (diarDeps.length > 0) {
    return { ready: false, reason: t('缺少离线多人声模型'), deps: diarDeps }
  }
  return { ready: true, reason: '', deps: [] }
}

export const F0_OPTIONS: Array<{ value: string; label: string; desc: string; key: string }> = [
  { value: 'rmvpe', label: 'rmvpe', desc: t('稳、准（推荐）'), key: 'rmvpe' },
  { value: 'fcpe', label: 'fcpe', desc: t('更快，占用低'), key: 'fcpe' },
]

export function f0Ready(state: AppState | null | undefined, f0: string): boolean {
  const pre = state?.engines?.rvc?.pretraineds
  const key = F0_OPTIONS.find((o) => o.value === f0)?.key || f0
  return flagReady(state, pre, key, [`rvc.${key}`])
}

/** Readiness of an RVC pretrained resource (contentvec / rmvpe / fcpe / swift / f0G40k / f0D40k). */
export function rvcPretrainedReady(state: AppState | null | undefined, key: string): boolean {
  const pre = state?.engines?.rvc?.pretraineds
  return flagReady(state, pre, key, [`rvc.${key}`])
}

export interface RvcStatus {
  blockers: string[]
  f0Available: string[]
}

/**
 * Check whether RVC conversion / training can run.
 * Swift / optional pretraineds never block unless selected as f0 method.
 */
export function rvcStatus(
  state: AppState | null | undefined,
  opts: { purpose: 'convert' | 'train'; f0?: string },
): RvcStatus {
  const blockers: string[] = []
  if (!state) return { blockers: [t('尚未读取到工作区状态，请点击右上角刷新')], f0Available: [] }
  const rvc = state.engines?.rvc
  const pre = rvc?.pretraineds || {}
  const f0Available = F0_OPTIONS.map((o) => o.value).filter((v) => f0Ready(state, v))
  if (!rvc || rvc.ok === false || !rvc.ok) {
    blockers.push(rvc?.message ? t('RVC 引擎（Applio）未就绪：{msg}', { msg: tm(rvc.message) }) : t('RVC 引擎（Applio）未就绪'))
    return { blockers, f0Available }
  }
  if (!flagReady(state, pre, 'contentvec', ['rvc.contentvec'])) {
    blockers.push(t('缺少 ContentVec 编码器（RVC 预训练资源）'))
  }
  const f0 = opts.f0 || 'rmvpe'
  if (!f0Ready(state, f0)) {
    const meta = F0_OPTIONS.find((o) => o.value === f0)
    blockers.push(t('缺少 F0 提取模型：{model}', { model: meta?.label || f0 }))
  }
  if (opts.purpose === 'train') {
    if (!flagReady(state, pre, 'f0G40k', ['rvc.f0G40k'])) blockers.push(t('缺少训练用预训练模型：f0G40k'))
    if (!flagReady(state, pre, 'f0D40k', ['rvc.f0D40k'])) blockers.push(t('缺少训练用预训练模型：f0D40k'))
  }
  return { blockers, f0Available }
}

export interface EngineIssue {
  key: string
  label: string
  detail: string
}

/** Short list of unavailable engines / partial resources for the global banner. */
export function engineIssues(state: AppState | null | undefined): EngineIssue[] {
  if (!state) return []
  const out: EngineIssue[] = []
  const enginesAny = state.engines as { error?: string } | undefined
  if (enginesAny?.error) {
    out.push({ key: 'engines', label: t('引擎检测'), detail: tm(enginesAny.error) })
  }
  const uvr = state.engines?.uvr
  const rvc = state.engines?.rvc
  const diar = state.engines?.diarization
  if (!uvr || !uvr.ok) {
    out.push({ key: 'uvr', label: t('UVR 人声分离'), detail: uvr?.message ? tm(uvr.message) : t('环境未就绪') })
  } else {
    const flags = uvr.models || {}
    const listed = Object.keys(flags).filter((k) => flags[k] === false)
    if (listed.length) out.push({ key: 'uvr-models', label: t('UVR 模型'), detail: t('缺少 {list}', { list: listed.join(' / ') }) })
  }
  if (!rvc || !rvc.ok) {
    out.push({ key: 'rvc', label: t('RVC 音色转换 / 训练'), detail: rvc?.message ? tm(rvc.message) : t('环境未就绪') })
  } else {
    const pre = rvc.pretraineds || {}
    const listed = Object.keys(pre).filter((k) => pre[k] === false && k !== 'swift')
    if (listed.length) out.push({ key: 'rvc-pretraineds', label: t('RVC 预训练资源'), detail: t('缺少 {list}（设置页可一键下载）', { list: listed.join(' / ') }) })
  }
  if (!diar || !diar.ok) {
    out.push({ key: 'diarization', label: t('多人声分轨'), detail: diar?.message ? tm(diar.message) : t('未安装 sherpa-onnx') })
  } else {
    const diarDeps = depsForModule(state, 'diarization')
    if (diarDeps.length) {
      out.push({ key: 'diarization-models', label: t('多人声离线模型'), detail: t('模型缺失，可一键下载') })
    }
  }
  const ffmpeg = state.settings?.ffmpeg
  if (ffmpeg === '') {
    out.push({ key: 'ffmpeg', label: 'FFmpeg', detail: t('未检测到 ffmpeg，MP3 导出与部分音频处理可能不可用') })
  }
  const taskErrors = state.task_errors || {}
  for (const [mod, err] of Object.entries(taskErrors)) {
    if (!err) continue
    const names: Record<string, string> = {
      separation: t('音频流水线（separation）'),
      mixer: t('混音导出（mixer）'),
      rvc: t('RVC 音色（rvc）'),
      training: t('人声训练（training）'),
      downloads: t('依赖下载（downloads）'),
    }
    out.push({ key: `task-${mod}`, label: names[mod] || t('后端模块 {mod}', { mod }), detail: tm(err) })
  }
  return out
}

/** Running/queued jobs according to `recent_jobs` / job center snapshot. */
export function globalRunningJobs(state: AppState | null | undefined) {
  return (state?.recent_jobs || []).filter((j) => j.status === 'queued' || j.status === 'running')
}

export function missingDepTotalMB(deps: DepItem[] | null | undefined): number {
  return (deps || []).reduce((sum, d) => sum + (Number(d.size_mb) || 0), 0)
}

/* ------------------------------------------------------------------ labels */

export function taskLabel(task: string): string {
  const map: Record<string, string> = {
    import: t('导入音频'),
    separate: t('分离人声'),
    convert: t('音色转换'),
    convert_file: t('音色转换'),
    train: t('训练音色'),
    preview_checkpoints: t('生成试听'),
    export_mix: t('导出混音'),
    download_deps: t('下载依赖'),
  }
  return map[task] || task
}

export function jobStatusLabel(status: string): string {
  switch (status) {
    case 'queued':
      return t('排队中')
    case 'running':
      return t('进行中')
    case 'done':
      return t('已完成')
    case 'error':
      return t('失败')
    default:
      return status || t('未知')
  }
}

export function projectDisplayName(project: Project): string {
  return project.name || project.source?.filename || project.id
}

export function projectVocalStemCount(project: Project): number {
  return vocalStems(project).length
}
