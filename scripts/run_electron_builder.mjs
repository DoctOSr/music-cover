#!/usr/bin/env node
/**
 * MusicCover Studio · electron-builder 启动包装器
 *
 * 背景：electron-builder 的 CLI 使用 yargs；当 Node 进程本身是 Electron-as-Node
 * （process.versions.electron 存在且 process.defaultApp 未设置，例如某些 IDE/DSH 集成）时，
 * yargs 会少剥离一个 argv，导致 "Unknown argument: .../electron-builder" 错误。
 * 本包装器检测到这种环境时，自动改用机器上的真实 Node.js（或 bun）来运行 electron-builder；
 * 普通环境（真实 Node，含 CI）下直接使用当前 Node。
 *
 * 用法（package.json 的 dist:* 脚本及 CI 使用）：
 *   node scripts/run_electron_builder.mjs --mac --arm64 --publish never
 *   MUSIC_COVER_NODE=/path/to/node node scripts/run_electron_builder.mjs --win --x64
 */
import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const CLI = path.join(ROOT, 'node_modules', 'electron-builder', 'out', 'cli', 'cli.js')
const args = process.argv.slice(2)

if (!fs.existsSync(CLI)) {
  console.error(`[builder] 找不到 electron-builder（${CLI}）。请先在仓库根执行 npm install。`)
  process.exit(2)
}

function isRealNode(bin) {
  if (!bin) return false
  try {
    const res = spawnSync(bin, ['-e', 'console.log(process.versions.electron ? "electron" : "node")'], {
      encoding: 'utf8',
      timeout: 8000,
    })
    return res.status === 0 && String(res.stdout || '').trim() === 'node'
  } catch (_err) {
    return false
  }
}

let runner = ''
const why = []
if (!process.versions.electron) {
  runner = process.execPath
  why.push('当前 Node 为真实 Node')
} else {
  why.push('当前进程是 Electron-as-Node')
  const candidates = [
    process.env.MUSIC_COVER_NODE,
    '/usr/local/bin/node',
    '/opt/homebrew/bin/node',
    '/usr/bin/node',
    '/usr/local/bin/nodejs',
  ].filter(Boolean)
  for (const cand of candidates) {
    if (isRealNode(cand)) {
      runner = cand
      break
    }
  }
  if (!runner) {
    // 兜底：bun 可作为 Node 运行时执行 electron-builder CLI（process.versions.electron 为空）
    try {
      const res = spawnSync('bun', ['--version'], { encoding: 'utf8', timeout: 8000 })
      if (res.status === 0) {
        runner = 'bun'
        why.push('未找到真实 Node，使用 bun')
      }
    } catch (_err) {
      /* ignore */
    }
  }
}
if (!runner) {
  console.error('[builder] 找不到真实 Node.js 来运行 electron-builder。')
  console.error('          请安装 Node.js 22+，或设置 MUSIC_COVER_NODE=/path/to/node 后重试。')
  process.exit(2)
}

const env = { ...process.env }
delete env.ELECTRON_RUN_AS_NODE
console.log(`[builder] 使用 ${runner}${runner === process.execPath ? '' : `（${why.join('；')}）`}`)

const child = spawn(runner, [CLI, ...args], { cwd: ROOT, stdio: 'inherit', env, windowsHide: false })
child.on('error', (err) => {
  console.error(`[builder] 启动失败：${err && err.message ? err.message : err}`)
  process.exit(1)
})
child.on('exit', (code, signal) => {
  if (signal) {
    console.error(`[builder] 被信号终止：${signal}`)
    process.exit(1)
  }
  process.exit(code == null ? 0 : code)
})
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
  process.on(sig, () => {
    try {
      child.kill(sig)
    } catch (_err) {
      /* ignore */
    }
  })
}
