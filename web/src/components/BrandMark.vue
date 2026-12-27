<script setup lang="ts">
/**
 * Brand mark: uses `web/public/brand-icon.svg` (graphite + silver waveform mark shared with the
 * Electron app icon). Falls back to an inline graphite glyph if the asset fails to load.
 */
import { ref } from 'vue'

withDefaults(defineProps<{ size?: number; alt?: string }>(), { size: 24, alt: 'MusicCover Studio' })

const failed = ref(false)
const logoSrc = './brand-icon.svg'
</script>

<template>
  <span class="brand-mark" :style="{ width: `${size}px`, height: `${size}px` }">
    <img v-if="!failed" class="brand-img" :src="logoSrc" :alt="alt" draggable="false" @error="failed = true" />
    <svg v-else viewBox="0 0 64 64" width="100%" height="100%" aria-hidden="true">
      <rect x="2" y="2" width="60" height="60" rx="14" fill="#232326" stroke="#4a4a4e" stroke-width="1.5" />
      <g fill="#e5e5e7">
        <rect x="14" y="28" width="4" height="8" rx="2" />
        <rect x="21" y="20" width="4" height="24" rx="2" />
        <rect x="28" y="14" width="4" height="36" rx="2" />
        <rect x="35" y="22" width="4" height="20" rx="2" />
        <rect x="42" y="27" width="4" height="10" rx="2" />
      </g>
      <rect x="14" y="49" width="32" height="2" rx="1" fill="#4da3ff" />
    </svg>
  </span>
</template>

<style scoped>
.brand-mark {
  display: inline-grid;
  place-items: center;
  flex: none;
  border-radius: 6px;
  overflow: hidden;
}

.brand-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
  user-select: none;
  -webkit-user-drag: none;
}

.brand-mark svg {
  display: block;
}
</style>
