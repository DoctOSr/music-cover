<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(
  defineProps<{
    icon?: string
    title: string
    desc?: string
    tone?: 'default' | 'warn'
  }>(),
  { icon: 'sparkles', desc: '', tone: 'default' },
)
</script>

<template>
  <div class="empty">
    <div class="empty-icon" :class="{ warn: tone === 'warn' }">
      <AppIcon :name="icon" :size="26" :stroke-width="1.7" />
    </div>
    <div class="empty-title">{{ title }}</div>
    <div v-if="desc" class="empty-desc">{{ desc }}</div>
    <div v-if="$slots.default" class="empty-actions">
      <slot />
    </div>
  </div>
</template>
