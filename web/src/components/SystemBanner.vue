<script setup lang="ts">
/** Global environment banner: setup required / backend error / engine issues / missing deps. */
import { computed } from 'vue'
import { t, tm } from '@/lib/i18n'
import AppIcon from './AppIcon.vue'
import { engineIssues } from '@/lib/derived'
import {
  app,
  deps,
  hasBackend,
  needsSetup,
  navigateTo,
  retryBackend,
  setup,
  state,
} from '@/lib/store'
import { ref } from 'vue'
import { toast } from '@/lib/toast'

const issues = computed(() => engineIssues(state.value))
const depsCount = computed(() => deps.value.length)
const depsMB = computed(() => deps.value.reduce((s, d) => s + (Number(d.size_mb) || 0), 0))
const retrying = ref(false)

const kind = computed<'danger' | 'warn' | 'info'>(() => {
  if (needsSetup.value || !hasBackend.value) return 'danger'
  return 'warn'
})

const title = computed(() => {
  if (needsSetup.value) return setup.active ? t('正在安装运行环境…') : t('运行环境尚未就绪')
  if (!hasBackend.value) return t('本地后端未就绪')
  if (issues.value.length && depsCount.value) return t('运行环境尚未完全就绪')
  if (depsCount.value) return t('有 {n} 项模型 / 资源待下载', { n: depsCount.value })
  return t('部分引擎未就绪，相关功能暂不可用')
})

const text = computed(() => {
  if (needsSetup.value) {
    const rawTail = setup.tail ? setup.tail.split('\n').filter(Boolean).slice(-1)[0] : ''
    const tail = rawTail ? `: ${tm(rawTail).slice(0, 90)}` : '…'
    if (setup.active) return t('正在执行安装脚本（Python / UVR / Applio / FFmpeg）{tail}，完成后会自动重新检测。', { tail })
    return t('未检测到本地 Python 运行环境；分离、音色转换、训练与导出暂不可用。可在设置页一键安装/修复，或按安装命令手动执行。')
  }
  if (!hasBackend.value) {
    return t('{err}。可重试连接；若仍失败，请在设置页查看运行环境与安装说明。', { err: tm(app.backendError || t('无法连接 Python 后端')) })
  }
  const parts: string[] = []
  for (const i of issues.value.slice(0, 3)) parts.push(i.detail ? t('{label}（{detail}）', { label: tm(i.label), detail: tm(i.detail) }) : tm(i.label))
  if (issues.value.length > 3) parts.push(t('等 {n} 项', { n: issues.value.length }))
  if (depsCount.value) {
    const mb = depsMB.value ? t('（约 {mb} MB）', { mb: Math.round(depsMB.value) }) : ''
    parts.push(t('{n} 项依赖待下载{mb}', { n: depsCount.value, mb }))
  }
  return parts.join(t('；'))
})

const buttonText = computed(() => {
  if (needsSetup.value) return setup.active ? t('查看安装进度') : t('前往设置安装')
  if (!hasBackend.value) return t('前往设置')
  return t('前往设置')
})

const show = computed(() => app.route.name !== 'settings' && (needsSetup.value || !hasBackend.value || issues.value.length > 0 || depsCount.value > 0))

async function onRetry(): Promise<void> {
  if (retrying.value) return
  retrying.value = true
  try {
    await retryBackend()
    if (hasBackend.value) toast.success(t('已连接本地后端'))
  } finally {
    retrying.value = false
  }
}
</script>

<template>
  <div v-if="show" class="sys-banner" :class="kind" role="status" data-testid="system-banner">
    <div class="sb-icon"><AppIcon :name="needsSetup || !hasBackend ? 'zap' : 'alert'" :size="17" /></div>
    <div class="sb-body">
      <div class="sb-title">{{ title }}</div>
      <div class="sb-text" data-testid="system-banner-text" :title="text">{{ text }}</div>
    </div>
    <span v-if="hasBackend && depsCount" class="sb-deps">{{ t('{n} 项依赖待下载', { n: depsCount }) }}</span>
    <div class="sb-actions">
      <button v-if="!hasBackend && !needsSetup" type="button" class="btn btn-sm" :disabled="retrying" @click="onRetry">
        <span v-if="retrying" class="spinner" />
        <AppIcon v-else name="refresh" :size="13" /> {{ t('重试连接') }}
      </button>
      <button type="button" class="btn btn-sm" @click="navigateTo('settings')">
        <AppIcon name="settings" :size="13" /> {{ buttonText }}
        <AppIcon name="arrowRight" :size="13" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.sys-banner {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 10px 13px;
  border-radius: 8px;
  border: 1px solid rgba(255, 179, 0, 0.28);
  background: rgba(255, 179, 0, 0.08);
  box-shadow: none;
  animation: fadeUp 0.28s ease both;
}

.sys-banner.danger {
  border-color: rgba(255, 69, 58, 0.34);
  background: rgba(255, 179, 0, 0.08);
}

.sb-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  flex: none;
  background: rgba(255, 179, 0, 0.16);
  color: #ffc94d;
}

.sys-banner.danger .sb-icon {
  background: rgba(255, 69, 58, 0.16);
  color: #ff7a72;
}

.sb-body {
  min-width: 0;
  flex: 1;
}

.sb-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #ffd166;
  line-height: 1.45;
}

.sys-banner.danger .sb-title {
  color: #ff9b95;
}

.sb-text {
  font-size: 11.5px;
  color: var(--text-2);
  line-height: 1.55;
  margin-top: 1px;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.sb-deps {
  flex: none;
  font-size: 11px;
  font-weight: 700;
  color: #ffc94d;
  background: rgba(255, 179, 0, 0.14);
  border: 1px solid rgba(255, 179, 0, 0.28);
  padding: 3px 8px;
  border-radius: 99px;
  white-space: nowrap;
}

.sb-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.sb-actions .btn {
  height: 32px;
  font-size: 12px;
  border-color: rgba(255, 179, 0, 0.4);
  background: rgba(255, 179, 0, 0.14);
  color: #ffd166;
}

.sys-banner.danger .sb-actions .btn {
  border-color: rgba(255, 69, 58, 0.42);
  background: rgba(255, 69, 58, 0.14);
  color: #ff9b95;
}

.sb-actions .btn:hover:not(:disabled) {
  background: rgba(255, 179, 0, 0.22);
  border-color: rgba(255, 179, 0, 0.58);
}

.sys-banner.danger .sb-actions .btn:hover:not(:disabled) {
  background: rgba(255, 69, 58, 0.22);
  border-color: rgba(255, 69, 58, 0.6);
}

@media (max-width: 820px) {
  .sys-banner {
    flex-wrap: wrap;
  }
  .sb-actions {
    width: 100%;
    padding-left: 43px;
  }
}
</style>
