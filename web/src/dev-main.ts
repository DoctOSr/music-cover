/**
 * Dev / mock entry (dev.html). NOT referenced by the production index.html:
 * install the in-browser mock bridge first, then boot the normal app.
 *
 * Usage: `bun run dev` → /dev.html?scenario=demo|firstrun|deps|nomodel|empty
 */
import { installMockBridge } from '../mock-bridge'

const params = new URLSearchParams(window.location.search)
const scenario = params.get('scenario') || 'demo'

installMockBridge({ scenario })

// Import the app only after the mock bridge API (`window.musicCover`) is in place.
import('./main').catch((err) => {
  console.error('[mock] failed to boot app', err)
  const el = document.getElementById('app')
  if (el) {
    el.innerHTML = `<pre style="color:#fda4af;padding:24px;font-family:monospace;white-space:pre-wrap">Mock 启动失败：${String(
      err && (err as Error).stack ? (err as Error).stack : err,
    )}</pre>`
  }
})
