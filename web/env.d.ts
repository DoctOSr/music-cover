/// <reference types="vite/client" />

/** Compile-time flag injected by vite.config.ts: true only for mock dev / mock build. */
declare const __MOCK_MODE__: boolean

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
  export default component
}

interface PywebviewApi {
  [method: string]: (...args: unknown[]) => unknown
}

interface Window {
  pywebview?: {
    api?: PywebviewApi
    token?: string
  }
  __MUSICCOVER_MOCK__?: boolean
  webkitAudioContext?: typeof AudioContext
}
