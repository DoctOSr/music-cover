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
    <!-- Minimal v0.2.1 mark fallback: graphite squircle + 5 symmetric silver bars, center bar Logic blue (no ring/glow). -->
    <svg v-else viewBox="0 0 64 64" width="100%" height="100%" aria-hidden="true">
      <rect x="1.5" y="1.5" width="61" height="61" rx="14" fill="#2a2a2d" stroke="#4a4a4e" stroke-width="1.5" />
      <g>
        <rect x="15" y="27" width="5" height="10" rx="2.5" fill="#e5e5e7" />
        <rect x="23.5" y="21" width="5" height="22" rx="2.5" fill="#e5e5e7" />
        <rect x="32" y="14" width="5" height="36" rx="2.5" fill="#4da3ff" />
        <rect x="40.5" y="21" width="5" height="22" rx="2.5" fill="#e5e5e7" />
        <rect x="49" y="27" width="5" height="10" rx="2.5" fill="#e5e5e7" />
      </g>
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
