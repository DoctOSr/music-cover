<script setup lang="ts">
/** Project card used on Home (recent) and Projects list. */
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import { projectProgress, projectStageInfo, vocalStems } from '@/lib/derived'
import { formatDuration, formatTimeAgo, projectGradient, sourceFormatLabel } from '@/lib/format'
import type { Project } from '@/lib/types'

const props = withDefaults(
  defineProps<{
    project: Project
    exported?: boolean
    showActions?: boolean
    compact?: boolean
  }>(),
  { exported: false, showActions: false, compact: false },
)
const emit = defineEmits<{ (e: 'open'): void; (e: 'delete'): void }>()

const stage = computed(() => projectStageInfo(props.project, props.exported))
const progress = computed(() => projectProgress(props.project, props.exported))
const grad = computed(() => projectGradient(props.project.name || 'x'))
const vocalCount = computed(() => vocalStems(props.project).length)
const convCount = computed(() => (props.project.stems || []).filter((s) => s.kind === 'converted').length)

function onOpen(): void {
  emit('open')
}
</script>

<template>
  <article
    class="pcard card card-hover"
    :class="{ compact, active: false }"
    role="button"
    tabindex="0"
    :aria-label="`打开项目 ${project.name}`"
    @click="onOpen"
    @keydown.enter.prevent="onOpen"
    @keydown.space.prevent="onOpen"
  >
    <div class="pc-cover" :style="{ background: grad }">
      <div class="pc-cover-glow" aria-hidden="true" />
      <span class="pc-cover-icon"><AppIcon name="library" :size="22" /></span>
      <span class="pc-cover-fmt">{{ sourceFormatLabel(project) }}</span>
      <button
        v-if="showActions"
        type="button"
        class="pc-del"
        :aria-label="`删除项目 ${project.name}`"
        title="删除项目"
        @click.stop="emit('delete')"
      >
        <AppIcon name="trash" :size="14" />
      </button>
    </div>

    <div class="pc-body">
      <div class="pc-title-row">
        <h3 class="pc-title" :title="project.name">{{ project.name }}</h3>
        <span class="badge" :class="stage.cls">{{ stage.label }}</span>
      </div>
      <div class="pc-src">
        <AppIcon name="fileAudio" :size="12" />
        <span class="pc-file" :title="project.source?.filename">{{ project.source?.filename || '原曲文件' }}</span>
        <span class="pc-dot">·</span>
        <span>{{ formatDuration(project.source?.duration) }}</span>
      </div>

      <div class="pc-track-row">
        <span v-if="(project.stems || []).length" class="pc-chip"><AppIcon name="waveform" :size="11" /> {{ (project.stems || []).length }} 条音轨</span>
        <span v-if="vocalCount" class="pc-chip"><AppIcon name="rvc" :size="11" /> {{ vocalCount }} 条人声</span>
        <span v-if="convCount" class="pc-chip conv"><AppIcon name="wand" :size="11" /> {{ convCount }} 条转换轨</span>
        <span v-if="!(project.stems || []).length" class="pc-chip muted"><AppIcon name="info" :size="11" /> 尚未分离</span>
        <span class="pc-updated" :title="project.updated_at">{{ formatTimeAgo(project.updated_at || project.created_at) }}</span>
      </div>

      <div class="pc-progress" aria-hidden="true">
        <div class="pc-steps">
          <span class="pc-step done"><i /><em>导入</em></span>
          <span class="pc-line" :class="{ done: progress.separated }" />
          <span class="pc-step" :class="{ done: progress.separated }"><i /><em>分离</em></span>
          <span class="pc-line" :class="{ done: progress.voiced }" />
          <span class="pc-step" :class="{ done: progress.voiced }"><i /><em>音色</em></span>
          <span class="pc-line" :class="{ done: progress.mixed }" />
          <span class="pc-step" :class="{ done: progress.mixed }"><i /><em>混音</em></span>
        </div>
      </div>

      <div v-if="showActions" class="pc-actions" @click.stop>
        <button type="button" class="btn btn-sm btn-primary" @click="emit('open')">
          <AppIcon name="arrowRight" :size="13" /> 打开项目
        </button>
        <button type="button" class="btn btn-sm btn-ghost" title="删除项目" @click="emit('delete')">
          <AppIcon name="trash" :size="13" /> 删除
        </button>
        <span class="pc-next"><AppIcon name="sparkles" :size="11" /> 下一步：{{ progress.nextLabel }}</span>
      </div>
    </div>
  </article>
</template>

<style scoped>
.pcard {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  cursor: pointer;
  transition: border-color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
  text-align: left;
}

.pcard:hover {
  border-color: rgba(77, 163, 255, 0.42);

  box-shadow: none;
}

.pcard:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.pc-cover {
  position: relative;
  height: 86px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 13px;
  overflow: hidden;
}

.compact .pc-cover {
  height: 72px;
}

.pc-cover-glow {
  position: absolute;
  inset: 0;
  background: transparent;
  pointer-events: none;
}

.pc-cover-icon {
  position: relative;
  width: 42px;
  height: 42px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #fff;
  background: rgba(0, 0, 0, 0.32);
  border: 1px solid rgba(255, 255, 255, 0.28);
  flex: none;
}

.pc-cover-fmt {
  position: relative;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: #fff;
  background: rgba(0, 0, 0, 0.42);
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: 6px;
  padding: 2px 6px;
}

.pc-del {
  position: absolute;
  top: 9px;
  right: 9px;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.24);
  background: rgba(0, 0, 0, 0.45);
  color: #fff;
  display: grid;
  place-items: center;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
  z-index: 2;
}

.pc-del:hover {
  background: #e11d48;
  border-color: rgba(255, 255, 255, 0.35);
}

.pc-body {
  padding: 11px 13px 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.pc-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.pc-title {
  font-size: 14.5px;
  font-weight: 720;
  color: #fff;
  letter-spacing: -0.012em;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
  flex: 1;
  min-width: 0;
}

.pc-src {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--muted);
  min-width: 0;
  flex-wrap: wrap;
}

.pc-file {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 180px;
  color: var(--text-2);
}

.pc-dot {
  color: var(--faint);
}

.pc-track-row {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  min-height: 22px;
}

.pc-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 21px;
  padding: 0 6px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  font-size: 11px;
  color: var(--text-2);
  white-space: nowrap;
}

.pc-chip.conv {
  color: var(--accent);
  border-color: rgba(77, 163, 255, 0.28);
  background: rgba(77, 163, 255, 0.07);
}

.pc-chip.muted {
  color: var(--faint);
}

.pc-updated {
  margin-left: auto;
  font-size: 11px;
  color: var(--faint);
  white-space: nowrap;
}

.pc-progress {
  padding-top: 3px;
}

.pc-steps {
  display: flex;
  align-items: center;
  gap: 4px;
}

.pc-step {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11px;
  color: var(--faint);
  white-space: nowrap;
}

.pc-step i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: rgba(152, 152, 157, 0.3);
  display: inline-block;
}

.pc-step.done {
  color: var(--text-2);
}

.pc-step.done i {
  background: #4da3ff;
  box-shadow: none;
}

.pc-step em {
  font-style: normal;
}

.pc-line {
  flex: 1;
  height: 1px;
  background: rgba(152, 152, 157, 0.18);
  min-width: 8px;
}

.pc-line.done {
  background: rgba(77, 163, 255, 0.5);
}

.pc-actions {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  margin-top: 3px;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
  cursor: default;
}

.pc-next {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  font-size: 11px;
  color: #6ab4ff;
  white-space: nowrap;
}

.compact .pc-actions {
  display: none;
}

@media (max-width: 640px) {
  .pc-next {
    display: none;
  }
}
</style>
