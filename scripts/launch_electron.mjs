#!/usr/bin/env node
/**
 * MusicCover Studio · Electron 开发启动器（npm run electron:dev 的实际入口）
 *
 * 作用：
 *  1) 用 require('electron') 找到已安装的 Electron 可执行文件；
 *  2) 清除 ELECTRON_RUN_AS_NODE（某些 Node 环境/DSH/iTerm 集成会设置它，导致 Electron 以 Node 模式运行）；
 *  3) 以仓库根为应用目录启动 Electron，并把多余参数透传给主进程（--test-js/--debug/--headless/--print-runtime...）。
 *     注意：Electron/Node 会把 `--debug` 当作已废弃的 node --debug 而拒绝（DEP0062）；这里自动映射为 `--mc-debug`。
 *
 * 用法：
 *   npm run electron:dev
 *   npm run electron:dev -- --debug
 *   npm run electron:dev -- --headless --test-js /tmp/check.js --screenshot /tmp/shots
 *   npm run electron:dev -- --print-runtime
 */
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

let electronPath = ''
try {
  electronPath = require('electron')
} catch (err) {
  console.error('[electron] 未安装 Electron，请先在仓库根执行：npm install')
  console.error(`        详情：${err && err.message ? err.message : err}`)
  process.exit(2)
}
if (typeof electronPath !== 'string' || !electronPath) {
  console.error('[electron] 无法解析 Electron 可执行文件路径；请重新执行 npm install。')
  process.exit(2)
}

const env = { ...process.env }
delete env.ELECTRON_RUN_AS_NODE
// Electron/Node 自身会拒绝 `--debug`（DEP0062，exit 9）；映射为应用层开关 `--mc-debug`。
const rawArgs = process.argv.slice(2).map((a) => (a === '--debug' ? '--mc-debug' : a))
const args = [ROOT, ...rawArgs]

const child = spawn(electronPath, args, { stdio: 'inherit', env, windowsHide: false })
child.on('error', (err) => {
  console.error(`[electron] 启动失败：${err && err.message ? err.message : err}`)
  process.exit(1)
})
child.on('exit', (code, signal) => {
  if (signal) {
    console.error(`[electron] 被信号终止：${signal}`)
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
