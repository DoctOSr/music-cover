<script setup lang="ts">
/** Consistent page header: eyebrow + title + description + actions slot. */
import AppIcon from './AppIcon.vue'

withDefaults(
  defineProps<{
    eyebrow?: string
    title: string
    desc?: string
    icon?: string
    backLabel?: string
  }>(),
  { eyebrow: '', desc: '', icon: '', backLabel: '' },
)

const emit = defineEmits<{ (e: 'back'): void }>()
</script>

<template>
  <header class="page-header">
    <div class="ph-main">
      <button v-if="backLabel" type="button" class="ph-back" @click="emit('back')">
        <AppIcon name="arrowLeft" :size="14" /> {{ backLabel }}
      </button>
      <div v-if="eyebrow" class="eyebrow">{{ eyebrow }}</div>
      <div class="ph-title-row">
        <span v-if="icon" class="ph-icon"><AppIcon :name="icon" :size="20" /></span>
        <h1 class="ph-title">{{ title }}</h1>
      </div>
      <p v-if="desc" class="ph-desc">{{ desc }}</p>
    </div>
    <div v-if="$slots.actions" class="ph-actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding: 4px 2px 2px;
}

.ph-main {
  min-width: 0;
  flex: 1;
}

.ph-back {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 8px 0 4px;
  margin: 0 0 8px -4px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.ph-back:hover {
  background: var(--surface-2);
  color: var(--text);
}

.eyebrow {
  margin-bottom: 5px;
}

.ph-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.ph-icon {
  width: 38px;
  height: 38px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: var(--accent-soft);
  border: 1px solid rgba(77, 163, 255, 0.32);
  color: #9ecbff;
  flex: none;
}

.ph-title {
  font-size: 25px;
  font-weight: 740;
  letter-spacing: -0.025em;
  line-height: 1.25;
  color: #fff;
}

.ph-desc {
  font-size: 13px;
  color: var(--muted);
  line-height: 1.65;
  margin-top: 7px;
  max-width: 680px;
}

.ph-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex: none;
  padding-bottom: 2px;
}

@media (max-width: 640px) {
  .ph-title {
    font-size: 21px;
  }
  .ph-actions {
    width: 100%;
  }
}
</style>
