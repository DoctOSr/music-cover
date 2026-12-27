/// <reference types="vite/client" />

/** Compile-time flag injected by vite.config.ts: true only for mock dev / mock build. */
declare const __MOCK_MODE__: boolean

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
  export default component
}

/** Electron preload bridge (contextBridge.exposeInMainWorld('musicCover', ...)). */
interface MusicCoverRoot {
  isElectron?: boolean
  platform?: string
  versions?: Record<string, string>
  api?: Record<string, (...args: unknown[]) => unknown>
}

interface Window {
  musicCover?: MusicCoverRoot
  __MUSICCOVER_MOCK__?: boolean
}
