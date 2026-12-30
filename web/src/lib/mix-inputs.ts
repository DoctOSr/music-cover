/** Build mixer-track inputs for project stems and workspace files (shared by project & tool mixers). */
import { dropFilePayload, dropStemPayload, loadFilePayload, loadStemPayload } from './audio'
import { convertedCheckpointName, convertedSourceIds, convertedToneName, findStem, mixableStems } from './derived'
import { fileNameOf, kindMeta, sortStems } from './format'
import { t } from './i18n'
import type { MixerTrackInput } from './mixer-engine'
import type { AppState, Model, Project, ToolMixerFile } from './types'

/**
 * Project mixer inputs:
 * - converted tracks: title = tone name (v0.2.1; old "源 → 音色" labels stripped); subtitle = "由「源」转换 · 保存点"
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
      const cpLabel = convertedCheckpointName(stem, state)
      subtitle = t('由「{src}」转换{cp}', { src: src?.label || t('源人声已删除'), cp: cpLabel ? ' · ' + cpLabel : '' })
    } else if (hasConv) {
      const kids = stems.filter((s) => s.kind === 'converted' && s.source_stem_id === stem.id)
      subtitle = t('源音轨 · 已生成 {n} 个转换版本（{names}）', { n: kids.length, names: kids.map((k) => convertedToneName(k)).join(t('、')) })
    } else if (stem.kind === 'speaker') {
      subtitle = t('说话人轨 · 非本人片段已静音，时间轴与原曲对齐')
    } else if (stem.kind === 'chorus') {
      subtitle = t('多人同时发声的重叠片段，保留它可避免重叠段漏音')
    }
    return {
      id: stem.id,
      label: stem.kind === 'converted' ? convertedToneName(stem) : stem.label,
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
