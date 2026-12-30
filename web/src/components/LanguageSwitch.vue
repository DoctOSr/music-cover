<script setup lang="ts">
/**
 * v0.2.6 — Settings language card: 简体中文 (default) / English.
 * Saves `settings.language` via the backend, updates the renderer cache, then reloads the renderer so
 * module-level t() labels rebuild in the selected language.
 */
import { computed, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import { call } from '@/lib/bridge'
import { LANG_OPTIONS, normalizeUiLang, setUiLang, t, uiLang } from '@/lib/i18n'
import { refreshState, state } from '@/lib/store'
import { toast } from '@/lib/toast'

const saving = ref(false)
const current = computed(() => normalizeUiLang(state.value.settings?.language ?? uiLang.value))

async function onChange(e: Event): Promise<void> {
  const el = e.target as HTMLSelectElement
  const next = normalizeUiLang(el.value)
  if (saving.value || next === current.value) return
  saving.value = true
  try {
    await call('save_settings', { language: next })
    setUiLang(next)
    toast.info(t('语言已切换，正在刷新界面…'))
    await refreshState({ silent: true, force: true })
    window.setTimeout(() => location.reload(), 120)
  } catch {
    el.value = current.value
    saving.value = false
  }
}
</script>

<template>
  <section class="card card-pad lang-card" data-testid="settings-language-card">
    <div class="page-section-head">
      <div>
        <div class="eyebrow">LANGUAGE</div>
        <div class="page-section-title"><AppIcon name="globe" :size="16" /> {{ t('界面语言') }}</div>
      </div>
    </div>
    <div class="lang-row">
      <label class="lang-label" for="settings-language">{{ t('应用界面语言') }}</label>
      <select
        id="settings-language"
        class="input lang-select"
        data-testid="settings-language"
        :value="current"
        :disabled="saving"
        :aria-label="t('应用界面语言')"
        @change="onChange"
      >
        <option v-for="o in LANG_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
      </select>
      <span class="lang-hint">{{ t('切换后页面会刷新，并保存到设置；默认简体中文。') }}</span>
    </div>
  </section>
</template>

<style scoped>
.lang-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 12px;
}
.lang-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
  flex: none;
}
.lang-select {
  width: auto;
  min-width: 150px;
  max-width: 220px;
  flex: none;
}
.lang-hint {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.5;
}
</style>
