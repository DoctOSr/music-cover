/** Build mixer-track inputs for project stems and workspace files (shared by project & tool mixers). */
import { dropFilePayload, dropStemPayload, loadFilePayload, loadStemPayload } from './audio'
import { convertedSourceIds, findCheckpoint, findModel, findStem, mixableStems } from './derived'
import { fileNameOf, kindMeta, sortStems } from './format'
import type { MixerTrackInput } from './mixer-engine'
import type { AppState, Model, Project, ToolMixerFile } from './types'

function modelInfo(stem: { model_id: string | null; checkpoint_id: string | null; model_label: string | null }, state: AppState | null | undefined): string {
  const model: Model | null = findModel(state, stem.model_id)
  const cp = findCheckpoint(model, stem.checkpoint_id)
  return [stem.model_label || model?.name || '', cp?.label || ''].filter(Boolean).join(' · ')
}

/**
 * Project mixer inputs:
 * - converted tracks: "由「源」转换 · 模型 · 保存点"
 * - source stems with converted children: muted by default + note
 * - only the newest converted version per source is enabled by default; older conversions are muted
 *   (mirrors v0.1 default mutual-exclusion policy; users can un-mute/solo to compare).
 */
export function buildProjectTrackInputs(project: Project, state: AppState | null | undefined): MixerTrackInput[] {
  const stems = sortStems(mixableStems(project))
  const sources = convertedSourceIds(project)
  const newestBySource = new Map<string, string>()
  const converted = stems
    .filter((s) => s.kind === 'converted' && s.source_stem_id)
    .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
  for (const c of converted) {
    const srcId = c.source_stem_id as string
    if (!newestBySource.has(srcId)) newestBySource.set(srcId, c.id)
  }
  return stems.map((stem) => {
    const hasConv = sources.has(stem.id)
    const olderConverted = stem.kind === 'converted' && !!stem.source_stem_id && newestBySource.get(stem.source_stem_id) !== stem.id
    const defaultMuted = hasConv || olderConverted
    let subtitle = kindMeta(stem.kind).desc
    if (stem.kind === 'converted') {
      const src = findStem(project, stem.source_stem_id)
      const info = modelInfo(stem, state)
      subtitle = `由「${src?.label || '源人声已删除'}」转换${info ? ' · ' + info : ''}`
    } else if (hasConv) {
      const kids = stems.filter((s) => s.kind === 'converted' && s.source_stem_id === stem.id)
      subtitle = `源音轨 · 已生成 ${kids.length} 个转换版本（${kids.map((k) => k.model_label || k.label).join('、')}）`
    } else if (stem.kind === 'speaker') {
      subtitle = '说话人轨 · 非本人片段已静音，时间轴与原曲对齐'
    } else if (stem.kind === 'chorus') {
      subtitle = '多人同时发声的重叠片段，保留它可避免重叠段漏音'
    }
    return {
      id: stem.id,
      label: stem.label,
      kind: stem.kind,
      subtitle,
      duration: stem.duration || 0,
      defaultMuted,
      hasConverted: hasConv,
      load: () => loadStemPayload(project.id, stem.id),
      onLoaded: () => dropStemPayload(project.id, stem.id),
    }
  })
}

/** Standalone mixer tool inputs (uploaded/picked workspace files). */
export function buildFileTrackInputs(files: ToolMixerFile[]): MixerTrackInput[] {
  return files.map((f) => ({
    id: f.id,
    label: f.name || fileNameOf(f.path),
    kind: 'file' as const,
    subtitle: f.path,
    defaultMuted: false,
    load: () => loadFilePayload(f.path),
    onLoaded: () => dropFilePayload(f.path),
  }))
}
