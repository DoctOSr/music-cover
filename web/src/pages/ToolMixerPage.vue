<script setup lang="ts">
/**
 * 独立工具 · 混音台（files 模式）：添加多个音频文件 → 实时混音预览 → export_mix(files) → reveal。
 * 文件列表用 localStorage 记住（刷新/切页后回来可继续）；移除音轨不会删除工作区原文件。
 */
import { computed, onMounted, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import DropZone from '@/components/DropZone.vue'
import MixWorkbench from '@/components/MixWorkbench.vue'
import PageHeader from '@/components/PageHeader.vue'
import { confirmDialog } from '@/lib/confirm'
import { cleanDisplayName, fileNameOf } from '@/lib/format'
import { t } from '@/lib/i18n'
import { hasBackend, navigateTo, needsSetup } from '@/lib/store'
import { toast } from '@/lib/toast'
import { loadMixerFiles, saveMixerFiles } from '@/lib/tool-session'
import { useFileIntake } from '@/lib/uploader'
import type { ToolMixerFile } from '@/lib/types'

const files = ref<ToolMixerFile[]>(loadMixerFiles())
const intake = useFileIntake({ multiple: true })
const backendOk = computed(() => hasBackend.value && !needsSetup.value)
const uploading = computed(() => intake.uploading.value || intake.upload.active)
const adding = ref(false)

let seq = 0
function nextId(): string {
  seq++
  return `f_${Date.now().toString(36)}_${seq}_${Math.random().toString(36).slice(2, 6)}`
}

function persist(): void {
  saveMixerFiles(files.value)
}

function addPaths(paths: string[]): void {
  if (!paths.length) return
  const existing = new Set(files.value.map((f) => f.path))
  const added: ToolMixerFile[] = []
  for (const p of paths) {
    if (existing.has(p)) continue
    existing.add(p)
    added.push({
      id: nextId(),
      path: p,
      name: cleanDisplayName(fileNameOf(p)) || fileNameOf(p),
      addedAt: new Date().toISOString(),
    })
  }
  if (!added.length) {
    toast.info(t('所选文件已在音轨列表中'))
    return
  }
  files.value = [...files.value, ...added].slice(0, 16)
  persist()
  toast.success(t('已添加 {n} 条音轨', { n: added.length }), added.length === 1 ? added[0].name : t('可在下方调节音量、声像并试听'))
}

async function onAdd(): Promise<void> {
  if (adding.value || uploading.value || !backendOk.value) return
  adding.value = true
  try {
    const paths = await intake.pickPaths()
    addPaths(paths)
  } finally {
    adding.value = false
  }
}

async function onDrop(dropped: File[]): Promise<void> {
  if (adding.value || uploading.value || !backendOk.value) return
  adding.value = true
  try {
    const paths = await intake.uploadFiles(dropped)
    addPaths(paths)
  } finally {
    adding.value = false
  }
}

function removeFile(id: string): void {
  files.value = files.value.filter((f) => f.id !== id)
  persist()
}

async function clearAll(): Promise<void> {
  if (!files.value.length || uploading.value) return
  const ok = await confirmDialog({
    title: t('清空混音台音轨？'),
    message: t('将移除当前 {n} 条音轨并停止播放。\n\n工作区中的原音频文件不会被删除；需要时可重新添加。', { n: files.value.length }),
    confirmText: t('清空音轨'),
    danger: true,
  })
  if (!ok) return
  files.value = []
  persist()
  toast.success(t('已清空音轨列表'), t('工作区原文件保留，可重新添加'))
}

watch(
  () => files.value.length,
  () => {
    /* persistence handled in mutations */
  },
)

onMounted(() => {
  if (files.value.length) {
    // Drop stale entries? Keep them: missing files show a per-track error + retry/remove.
  }
})
</script>

<template>
  <div class="page-stack tool-mixer" data-testid="page-tool-mixer">
    <PageHeader
      :eyebrow="t('TOOL · 独立使用')"
      :title="t('混音台')"
      :desc="t('添加多个音频文件，实时调节音量、声像、静音与独奏，点击波形跳转试听；调好后导出 WAV / MP3 到工作区 exports。不需要先建项目。')"
      :back-label="t('返回首页')"
      @back="navigateTo('home')"
    >
      <template #actions>
        <button v-if="files.length" type="button" class="btn btn-ghost" :disabled="uploading" @click="clearAll">
          <AppIcon name="eraser" :size="14" /> {{ t('清空音轨') }}
        </button>
        <button type="button" class="btn btn-primary" :disabled="adding || uploading || !backendOk" :title="t('添加音频文件到音轨列表')" @click="onAdd">
          <span v-if="adding || uploading" class="spinner" />
          <AppIcon v-else name="plus" :size="15" />
          {{ uploading ? t('上传中 {done}/{total}…', { done: intake.upload.done, total: intake.upload.total }) : t('添加音频文件') }}
        </button>
      </template>
    </PageHeader>

    <div v-if="needsSetup" class="callout warn">
      <AppIcon name="zap" :size="16" class="callout-icon" />
      <div class="callout-body">
        <div class="callout-title">{{ t('运行环境尚未就绪') }}</div>
        <div>{{ t('混音预览与导出需要本地后端。请先到设置页安装/修复运行环境。') }}</div>
      </div>
    </div>
    <div v-else-if="!hasBackend" class="callout danger">
      <AppIcon name="alert" :size="16" class="callout-icon" />
      <div class="callout-body">{{ t('本地后端尚未就绪，暂时无法加载音轨与导出。') }}</div>
    </div>

    <!-- empty state: add files -->
    <template v-if="!files.length">
      <section class="card card-pad empty-mixer">
        <DropZone
          :title="t('把音频文件拖到这里，或点击选择（可多选）')"
          :desc="t('可添加伴奏、人声、转换结果等任意音频文件组成多轨；文件会复制到工作区 uploads，原始文件不会被修改。')"
          :hint="t('支持 .wav / .mp3 / .flac / .m4a / .aac / .ogg 等常见格式；最多 16 条音轨')"
          icon="mixer"
          multiple
          :button-text="t('选择音频文件（可多选）')"
          :busy="uploading || adding"
          :disabled="!backendOk"
          :progress-text="t('正在上传 {done} / {total} · {cur}', { done: intake.upload.done + 1, total: intake.upload.total, cur: intake.upload.current })"
          :progress-pct="intake.upload.total ? Math.round((intake.upload.done / intake.upload.total) * 100) : -1"
          :formats="['WAV', 'MP3', 'FLAC', 'M4A', 'AAC', 'OGG', 'MP4']"
          @pick="onAdd"
          @drop="onDrop"
        />
        <div class="empty-mixer-hints">
          <div class="emh-item">
            <div class="emh-icon"><AppIcon name="sliders" :size="17" /></div>
            <div><b>{{ t('多轨实时预览') }}</b><span>{{ t('每轨独立音量（dB）、声像、静音、独奏；主音量与播放/暂停/停止；点击任意轨波形跳转。') }}</span></div>
          </div>
          <div class="emh-item">
            <div class="emh-icon"><AppIcon name="download" :size="17" /></div>
            <div><b>{{ t('导出到工作区 exports') }}</b><span>{{ t('所见即所得：音量、声像、静音、独奏与主音量都会进入导出；支持 WAV / MP3，完成后可在 Finder 显示。') }}</span></div>
          </div>
          <div class="emh-item">
            <div class="emh-icon"><AppIcon name="info" :size="17" /></div>
            <div><b>{{ t('会话自动记住') }}</b><span>{{ t('音轨列表保存在本机会话中，切换页面或刷新后回来可继续；移除音轨只影响列表，不删除工作区原文件。') }}</span></div>
          </div>
        </div>
      </section>
    </template>

    <!-- with tracks -->
    <template v-else>
      <div class="tm-bar">
        <div class="tm-bar-left">
          <span class="tm-count"><AppIcon name="mixer" :size="14" /> {{ t('{n} 条音轨', { n: files.length }) }}</span>
          <span class="tm-names" :title="files.map((f) => f.name).join(t('、'))">{{ files.map((f) => f.name).join(' · ') }}</span>
        </div>
        <DropZone
          compact
          :title="t('拖入更多音频文件，或点击添加')"
          icon="plus"
          :button-text="t('添加')"
          multiple
          :busy="uploading || adding"
          :disabled="!backendOk"
          :progress-text="t('上传中 {done}/{total}', { done: intake.upload.done + 1, total: intake.upload.total })"
          :progress-pct="intake.upload.total ? Math.round((intake.upload.done / intake.upload.total) * 100) : -1"
          @pick="onAdd"
          @drop="onDrop"
        />
      </div>

      <MixWorkbench
        mode="files"
        context-key="tool-mixer"
        :files="files"
        @remove-file="removeFile"
        @exported="() => {}"
      />

      <div class="tm-foot">
        <AppIcon name="info" :size="12" />
        <span>
          {{ t('音轨文件位于工作区 {up}，导出文件位于 {ex}；移除音轨不会删除原文件。如需清理上传副本，可到设置页打开工作区手动管理；临时工具项目可在设置页一键清理。', { up: 'uploads/', ex: 'exports/' }) }}
        </span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.tm-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
}

.tm-bar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.tm-count {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  flex: none;
}

.tm-names {
  font-size: 11px;
  color: var(--faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.tm-bar :deep(.dropzone) {
  flex: none;
  width: 240px;
  max-width: 100%;
}

.tm-foot {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.55;
  padding: 0 2px;
}

.tm-foot svg {
  flex: none;
  margin-top: 2px;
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

.empty-mixer {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.empty-mixer-hints {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.emh-item {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 11px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
}

.emh-icon {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  flex: none;
  background: var(--accent-soft);
  border: 1px solid rgba(77, 163, 255, 0.28);
  color: #9ecbff;
}

.emh-item b {
  display: block;
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  line-height: 1.45;
}

.emh-item span {
  display: block;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.55;
  margin-top: 1px;
}

@media (max-width: 900px) {
  .empty-mixer-hints {
    grid-template-columns: minmax(0, 1fr);
  }
  .tm-bar :deep(.dropzone) {
    width: 100%;
  }
}
</style>
