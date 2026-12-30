<script setup lang="ts">
/**
 * Import user-provided RVC models (CONTRACT_V2 §6.5).
 * Workflow: name (optional) → pick .pth (required, multi) → pick .index (optional) → pick reference
 * audio (optional, used to auto-generate checkpoint previews) → `submit('import_model', ...)`.
 * Files are chosen with `pick_files('model')` (Electron copies them into workspace/uploads).
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import JobProgress from './JobProgress.vue'
import { call } from '@/lib/bridge'
import { isSupportedAudioFile, baseNameOf, extensionOf, fileNameOf, cleanDisplayName, formatBytes } from '@/lib/format'
import { models, state } from '@/lib/store'
import { humanizeError } from '@/lib/errors'
import { t, tm } from '@/lib/i18n'
import { toast } from '@/lib/toast'
import { useTaskRunner } from '@/lib/use-task-runner'
import type { Job, Model } from '@/lib/types'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'imported', payload: { modelId: string; referencePath: string | null }): void
}>()

const name = ref('')
const pthPaths = ref<string[]>([])
const indexPath = ref<string | null>(null)
const referencePath = ref<string | null>(null)
const picking = ref<'pth' | 'index' | 'ref' | null>(null)
const attempted = ref(false)
const nameEl = ref<HTMLInputElement | null>(null)

const runner = useTaskRunner({
  task: 'import_model',
  onDone(job) {
    const res = (job.result || {}) as { model_id?: string; name?: string }
    const modelId = String(res.model_id || res.name || effectiveName.value || '')
    toast.success(
      t('模型「{name}」已导入', { name: modelId || t('新模型') }),
      referencePath.value ? t('正在生成保存点试听…') : t('可在模型列表中试听保存点或设为当前'),
    )
    emit('imported', { modelId, referencePath: referencePath.value })
    emit('close')
  },
  onError() {
    // Keep the dialog open; JobProgress + toast show the readable error.
  },
})

const busy = computed(() => runner.isBusy.value)
const job = computed(() => runner.job.value)

/** Default model name: first .pth file name (without extension / common `_e_...s` epoch suffix). */
const autoName = computed(() => {
  const first = pthPaths.value[0]
  if (!first) return ''
  return baseNameOf(first)
    .replace(/_\d+e_\d+s$/i, '')
    .replace(/_(\d+)e_(\d+)s$/i, '')
    .trim()
})

const effectiveName = computed(() => name.value.trim() || autoName.value)

const nameError = computed(() => {
  const n = effectiveName.value
  if (!n) return ''
  if (n.length > 60) return t('模型名称过长（最多 60 个字符）')
  if (/[\\/:*?"<>|]/.test(n)) return t('模型名称不能包含 / \\ : * ? " < > | 等字符')
  if (n.startsWith('.') || n.endsWith('.') || n.endsWith(' ')) return t('名称不能以点开头/结尾，也不能以空格结尾')
  if (models.value.some((m) => m.id === n || m.name === n)) return t('已存在同名模型「{name}」，请改名或先在模型列表中删除旧模型', { name: n })
  return ''
})

const pthError = computed(() => {
  if (!attempted.value || pthPaths.value.length) return ''
  return t('请至少选择一个 .pth 模型文件')
})

const canSubmit = computed(() => !!pthPaths.value.length && !nameError.value && !busy.value)

const suggestedExists = computed(() => !!autoName.value && models.value.some((m) => m.id === autoName.value || m.name === autoName.value))

function reset(): void {
  name.value = ''
  pthPaths.value = []
  indexPath.value = null
  referencePath.value = null
  attempted.value = false
  runner.reset()
}

watch(
  () => props.open,
  async (open) => {
    if (open) {
      reset()
      await nextTick()
      nameEl.value?.focus()
    }
  },
)

async function pick(kind: 'pth' | 'index' | 'ref'): Promise<void> {
  if (picking.value || busy.value) return
  picking.value = kind
  let paths: string[] = []
  try {
    const res = await call<unknown>('pick_files', 'model')
    paths = Array.isArray(res) ? res.filter((p): p is string => typeof p === 'string' && !!p.trim()) : []
  } catch {
    picking.value = null
    return
  }
  picking.value = null
  if (!paths.length) return
  if (kind === 'pth') {
    const pths = paths.filter((p) => extensionOf(p) === 'pth')
    const skipped = paths.length - pths.length
    if (!pths.length) {
      toast.warning(t('所选文件中没有 .pth 模型文件'), t('请选择 RVC 推理模型文件（.pth）'))
      return
    }
    const usable = pths.filter((p) => !/^[GD]_/i.test(fileNameOf(p)))
    if (usable.length < pths.length) {
      toast.warning(t('已忽略 G_ / D_ 断点文件'), t('G_ / D_ 是续训断点，不用于推理；请选择普通推理权重或 *_e_*s.pth 保存点'))
    }
    if (usable.length) pthPaths.value = usable
    if (skipped > 0 && usable.length) toast.info(t('已忽略 {n} 个非 .pth 文件', { n: skipped }))
  } else if (kind === 'index') {
    const idx = paths.find((p) => extensionOf(p) === 'index')
    if (!idx) {
      toast.warning(t('所选文件中没有 .index 索引文件'), t('索引文件为可选，可跳过'))
      return
    }
    indexPath.value = idx
  } else {
    const audio = paths.find((p) => isSupportedAudioFile(p))
    if (!audio) {
      toast.warning(t('所选文件不是支持的音频格式'), t('参考音频用于生成保存点试听，可选'))
      return
    }
    referencePath.value = audio
  }
}

function removePth(p: string): void {
  pthPaths.value = pthPaths.value.filter((x) => x !== p)
}

function onKeydown(e: KeyboardEvent): void {
  if (e.key === 'Escape' && props.open && !busy.value) {
    e.preventDefault()
    e.stopPropagation()
    emit('close')
  }
}

watch(
  () => props.open,
  (open) => {
    if (typeof window === 'undefined') return
    if (open) window.addEventListener('keydown', onKeydown, true)
    else window.removeEventListener('keydown', onKeydown, true)
  },
)

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') window.removeEventListener('keydown', onKeydown, true)
})

function onBackdrop(): void {
  if (!busy.value) emit('close')
}

async function onSubmit(): Promise<void> {
  attempted.value = true
  if (busy.value) return
  if (!pthPaths.value.length) {
    toast.warning(t('请先选择至少一个 .pth 模型文件'))
    return
  }
  if (nameError.value) {
    toast.warning(nameError.value)
    return
  }
  await runner.submit({
    paths: [...pthPaths.value],
    index_path: indexPath.value || null,
    name: name.value.trim(),
    reference_path: referencePath.value || null,
  })
}

function shortName(p: string): string {
  return cleanDisplayName(fileNameOf(p))
}

function fmtSize(_p: string): string {
  return ''
}
void fmtSize
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-backdrop" role="presentation" @mousedown.self="onBackdrop">
      <div class="modal import-modal" role="dialog" aria-modal="true" aria-labelledby="import-model-title">
        <div class="modal-head">
          <div class="modal-icon"><AppIcon name="fileAudio" :size="19" /></div>
          <div class="im-head-main">
            <div id="import-model-title" class="modal-title">{{ t('导入 RVC 模型') }}</div>
            <div class="im-head-desc">{{ t('选择你自己的 RVC 模型文件（.pth 可多个保存点，.index 与参考音频可选）。文件会被复制到工作区模型目录，不会修改原文件。') }}</div>
          </div>
          <button type="button" class="icon-btn btn-sm" :disabled="busy" :aria-label="t('关闭导入模型弹窗')" @click="emit('close')">
            <AppIcon name="x" :size="14" />
          </button>
        </div>

        <div class="im-body">
          <div class="field">
            <label class="field-label" for="im-name">{{ t('模型名称') }} <span class="opt">{{ t('可选') }}</span></label>
            <input
              id="im-name"
              ref="nameEl"
              v-model.trim="name"
              class="input"
              :class="{ invalid: !!nameError }"
              type="text"
              maxlength="60"
              :placeholder="autoName ? t('留空则使用：{name}', { name: autoName }) : t('例如：我的音色 · 温柔女声（留空则取 pth 文件名）')"
              :disabled="busy"
              autocomplete="off"
              spellcheck="false"
            />
            <div v-if="nameError" class="field-error"><AppIcon name="alert" :size="11" /> {{ nameError }}</div>
            <div v-else class="field-hint">
              {{ t('默认取第一个 .pth 文件名（自动去掉') }} <code class="inline-code">_e_...s</code>{{ t('轮次后缀）；同名模型不会被覆盖，请改名或先删除旧模型。') }}
              <span v-if="suggestedExists" class="text-warn">{{ t('（默认名与已有模型重名）') }}</span>
            </div>
          </div>

          <div class="im-file-block" :class="{ invalid: !!pthError }">
            <div class="im-file-head">
              <div class="im-file-title"><AppIcon name="fileAudio" :size="14" /> {{ t('模型权重') }} <span class="req">{{ t('必选') }}</span> <span class="opt">{{ t('.pth，可多选（多个保存点）') }}</span></div>
              <button type="button" class="btn btn-sm" :disabled="busy || picking !== null" @click="pick('pth')">
                <span v-if="picking === 'pth'" class="spinner" />
                <AppIcon v-else name="folderOpen" :size="13" />
                {{ picking === 'pth' ? t('选择中…') : t('选择 .pth 文件') }}
              </button>
            </div>
            <div v-if="pthPaths.length" class="im-file-list">
              <div v-for="p in pthPaths" :key="p" class="im-file-row">
                <AppIcon name="fileAudio" :size="13" />
                <span class="im-file-name" :title="p">{{ shortName(p) }}</span>
                <span class="im-file-path mono" :title="p">{{ p }}</span>
                <button type="button" class="icon-btn btn-sm" :disabled="busy" :aria-label="t('移除 {name}', { name: shortName(p) })" :title="t('移除')" @click="removePth(p)">
                  <AppIcon name="x" :size="12" />
                </button>
              </div>
            </div>
            <div v-else class="im-file-empty">
              <AppIcon name="info" :size="13" /> {{ t('还没有选择模型权重；支持普通推理权重或') }} <code class="inline-code">*_e_*s.pth</code>{{ t('保存点，G_ / D_ 断点会被忽略。') }}
            </div>
            <div v-if="pthError" class="field-error"><AppIcon name="alert" :size="11" /> {{ pthError }}</div>
          </div>

          <div class="im-file-block">
            <div class="im-file-head">
              <div class="im-file-title"><AppIcon name="layers" :size="14" /> {{ t('索引文件') }} <span class="opt">{{ t('可选 · .index，用于提高音色相似度') }}</span></div>
              <button type="button" class="btn btn-sm" :disabled="busy || picking !== null" @click="pick('index')">
                <span v-if="picking === 'index'" class="spinner" />
                <AppIcon v-else name="folderOpen" :size="13" />
                {{ picking === 'index' ? t('选择中…') : t('选择 .index') }}
              </button>
            </div>
            <div v-if="indexPath" class="im-file-list">
              <div class="im-file-row">
                <AppIcon name="layers" :size="13" />
                <span class="im-file-name" :title="indexPath">{{ shortName(indexPath) }}</span>
                <span class="im-file-path mono" :title="indexPath">{{ indexPath }}</span>
                <button type="button" class="icon-btn btn-sm" :disabled="busy" :aria-label="t('移除索引文件')" :title="t('移除')" @click="indexPath = null">
                  <AppIcon name="x" :size="12" />
                </button>
              </div>
            </div>
            <div v-else class="im-file-empty"><AppIcon name="info" :size="13" /> {{ t('无索引文件时，转换时「索引相似度」不会生效，保持默认即可。') }}</div>
          </div>

          <div class="im-file-block">
            <div class="im-file-head">
              <div class="im-file-title"><AppIcon name="headphones" :size="14" /> {{ t('参考音频') }} <span class="opt">{{ t('可选 · 用于导入后生成保存点试听') }}</span></div>
              <button type="button" class="btn btn-sm" :disabled="busy || picking !== null" @click="pick('ref')">
                <span v-if="picking === 'ref'" class="spinner" />
                <AppIcon v-else name="folderOpen" :size="13" />
                {{ picking === 'ref' ? t('选择中…') : t('选择参考音频') }}
              </button>
            </div>
            <div v-if="referencePath" class="im-file-list">
              <div class="im-file-row">
                <AppIcon name="headphones" :size="13" />
                <span class="im-file-name" :title="referencePath">{{ shortName(referencePath) }}</span>
                <span class="im-file-path mono" :title="referencePath">{{ referencePath }}</span>
                <button type="button" class="icon-btn btn-sm" :disabled="busy" :aria-label="t('移除参考音频')" :title="t('移除')" @click="referencePath = null">
                  <AppIcon name="x" :size="12" />
                </button>
              </div>
            </div>
            <div v-else class="im-file-empty">
              <AppIcon name="info" :size="13" /> {{ t('不选也可以：导入后可在模型列表里用当前人声或已有试听生成保存点试听。') }}
            </div>
          </div>

          <JobProgress v-if="job" :job="job" :title="t('导入 RVC 模型')" compact />
          <div v-if="job && job.status === 'error'" class="field-error" style="margin-top: -2px">
            <AppIcon name="alert" :size="12" /> {{ tm(humanizeError(job.error || job.message || t('导入失败'))) }}{{ t('——请检查 .pth 是否为有效的 RVC 模型、模型名是否已存在。') }}
          </div>

          <div class="im-note">
            <AppIcon name="shield" :size="13" />
            <span>{{ t('请仅导入你拥有合法授权的 RVC 模型；导入的模型仅保存在本机工作区，可用于当前应用的音色转换与训练管理。') }}</span>
          </div>
        </div>

        <div class="modal-actions im-actions">
          <span class="im-summary">
            <template v-if="pthPaths.length">
              {{ t('已选 {n} 个权重', { n: pthPaths.length }) }}{{ indexPath ? t(' · 1 个索引') : '' }}{{ referencePath ? t(' · 1 个参考音频') : '' }}
            </template>
            <template v-else>{{ t('请选择 .pth 模型文件') }}</template>
          </span>
          <button type="button" class="btn" :disabled="busy" @click="emit('close')">{{ t('取消') }}</button>
          <button type="button" class="btn btn-primary" :disabled="!canSubmit" :title="canSubmit ? t('导入模型') : pthError || nameError || t('请选择 .pth 模型文件')" @click="onSubmit">
            <span v-if="busy" class="spinner" />
            <AppIcon v-else name="upload" :size="14" />
            {{ busy ? t('正在导入…') : t('导入模型') }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.import-modal {
  width: min(640px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
}

.im-head-main {
  flex: 1;
  min-width: 0;
}

.im-head-desc {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.6;
  margin-top: 3px;
}

.im-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-left: 50px;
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

.im-file-block {
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #1c1c1e;
  padding: 9px 10px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.im-file-block.invalid {
  border-color: rgba(255, 69, 58, 0.45);
}

.im-file-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.im-file-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  flex-wrap: wrap;
}

.im-file-title .req {
  font-size: 11px;
  font-weight: 700;
  color: #ff7a72;
  background: var(--danger-soft);
  border: 1px solid rgba(255, 69, 58, 0.3);
  border-radius: 5px;
  padding: 0 5px;
  line-height: 16px;
}

.im-file-title .opt {
  font-weight: 500;
  font-size: 11px;
  color: var(--faint);
}

.im-file-empty {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11.5px;
  color: var(--faint);
  line-height: 1.55;
}

.im-file-empty svg {
  flex: none;
  margin-top: 2px;
}

.im-file-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.im-file-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 5px 7px;
  border-radius: 8px;
  background: #2a2a2d;
  border: 1px solid var(--border);
  min-width: 0;
}

.im-file-row > svg {
  color: #6ab4ff;
  flex: none;
}

.im-file-name {
  font-size: 12px;
  font-weight: 650;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 200px;
  flex: none;
}

.im-file-path {
  flex: 1;
  min-width: 0;
  font-size: 11px;
  color: var(--faint);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.im-note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  font-size: 11px;
  color: var(--faint);
  line-height: 1.55;
}

.im-note svg {
  flex: none;
  margin-top: 2px;
}

.im-actions {
  align-items: center;
  flex-wrap: wrap;
}

.im-summary {
  margin-right: auto;
  font-size: 11.5px;
  color: var(--muted);
}

@media (max-width: 640px) {
  .im-body {
    padding-left: 0;
  }
}
</style>
