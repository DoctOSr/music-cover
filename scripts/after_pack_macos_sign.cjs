'use strict'
/**
 * MusicCover Studio · electron-builder afterPack hook (macOS only)
 *
 * Why this exists (v0.2.7):
 *   The project builds without an Apple Developer ID (`mac.identity = null`,
 *   CSC_IDENTITY_AUTO_DISCOVERY=false). electron-builder then leaves the outer `.app` bundle
 *   unsigned (Electron's own binaries are only linker-signed), so `codesign --verify` reports
 *   "code has no resources but signature indicates they must be present". When a user downloads
 *   the DMG through a browser, macOS attaches `com.apple.quarantine` and Gatekeeper refuses to
 *   launch the app with the misleading message "已损坏 / is damaged" and only offers "Move to
 *   Trash" (no "Open Anyway" path).
 *
 *   Deep ad-hoc signing the bundle (`codesign --force --deep --sign -`) produces a *valid*
 *   local signature with sealed resources. Gatekeeper then treats it as an ordinary
 *   unidentified/unnotarized app: the user can allow it once via
 *   System Settings → Privacy & Security → "Open Anyway" / "仍要打开", or run the bundled
 *   "Open MusicCover Studio.command" helper (which strips the quarantine flag and opens it).
 *   A fully silent first launch would still require Developer ID signing + notarization; if
 *   CSC_LINK / CSC_NAME are configured later, this hook steps aside so electron-builder's real
 *   signing takes over.
 *
 * Runs after the app bundle is packed and before electron-builder creates zip/dmg targets.
 * Set MC_ADHOC_SIGN=0 to skip (for experiments only; the DMG step verifies the signature).
 */
const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const CODESIGN = '/usr/bin/codesign'

function run(args, label) {
  const res = spawnSync(CODESIGN, args, { encoding: 'utf8' })
  if (res.error) throw new Error(`${label}: ${res.error.message}`)
  if (res.status !== 0) {
    const detail = `${res.stderr || ''}${res.stdout || ''}`.trim()
    throw new Error(`${label} failed (exit ${res.status}): ${detail}`)
  }
  return `${res.stdout || ''}${res.stderr || ''}`.trim()
}

module.exports = async function afterPack(context) {
  if (!context || context.electronPlatformName !== 'darwin') return
  if (process.env.MC_ADHOC_SIGN === '0') {
    console.log('[adhoc-sign] skipped (MC_ADHOC_SIGN=0)')
    return
  }
  if (process.env.CSC_LINK || process.env.CSC_NAME || process.env.CSC_IDENTITY) {
    console.log('[adhoc-sign] skipped: real signing credentials detected (electron-builder will sign with Developer ID)')
    return
  }

  const appOutDir = context.appOutDir
  const productName = (context.packager && context.packager.appInfo && context.packager.appInfo.productFilename) || 'MusicCover Studio'
  let appPath = path.join(appOutDir, `${productName}.app`)
  if (!fs.existsSync(appPath)) {
    const candidates = fs.readdirSync(appOutDir).filter((n) => n.endsWith('.app'))
    if (candidates.length !== 1) {
      throw new Error(`[adhoc-sign] cannot locate packed .app in ${appOutDir} (found: ${candidates.join(', ') || 'none'})`)
    }
    appPath = path.join(appOutDir, candidates[0])
  }

  console.log(`[adhoc-sign] deep ad-hoc signing: ${appPath}`)
  const arch = (context.arch && (context.arch.name || String(context.arch))) || 'unknown'
  run(['--force', '--deep', '--sign', '-', '--timestamp=none', appPath], `[adhoc-sign] sign ${appPath}`)
  run(['--verify', '--deep', '--strict', '--verbose=2', appPath], `[adhoc-sign] verify ${appPath}`)
  const info = run(['-dv', '--verbose=2', appPath], `[adhoc-sign] inspect ${appPath}`)
  const id = (info.match(/^Identifier=(.+)$/m) || [])[1] || '?'
  const flags = (info.match(/^CodeDirectory[^\n]*flags=([^\s]+)/m) || [])[1] || '?'
  const sealed = (info.match(/^Sealed Resources[^\n]*$/m) || [])[0] || 'Sealed Resources=unknown'
  console.log(`[adhoc-sign] OK (${arch || 'darwin'}): Identifier=${id} flags=${flags} ${sealed}`)
  console.log('[adhoc-sign] Note: ad-hoc (not notarized). Users allow it once via System Settings → Privacy & Security → Open Anyway, or the bundled Open MusicCover Studio.command helper.')
}
