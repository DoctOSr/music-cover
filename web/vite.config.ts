import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Production build: `vite build`  -> web/dist (index.html, real pywebview bridge only).
// Mock build:        `VITE_MOCK=1 vite build --mode mock` -> web/dist-mock (dev.html + mock bridge, for browser demos/QA).
// The `__MOCK_MODE__` compile-time flag is `false` for the production build so Rollup removes every
// mock-only branch (and the mock bridge module itself is only in the dev.html entry graph).

export default defineConfig(({ mode }) => {
  const mock = mode === 'mock' || process.env.VITE_MOCK === '1'
  return {
    base: './',
    plugins: [vue()],
    define: {
      __MOCK_MODE__: JSON.stringify(mock),
    },
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '127.0.0.1',
      port: 5173,
      strictPort: false,
    },
    preview: {
      host: '127.0.0.1',
      port: 4173,
    },
    build: {
      outDir: mock ? 'dist-mock' : 'dist',
      emptyOutDir: true,
      target: 'es2020',
      cssCodeSplit: false,
      sourcemap: false,
      chunkSizeWarningLimit: 900,
      rollupOptions: {
        input: mock
          ? fileURLToPath(new URL('./dev.html', import.meta.url))
          : fileURLToPath(new URL('./index.html', import.meta.url)),
      },
    },
  }
})
