#!/usr/bin/env node
/**
 * MusicCover Studio · 应用图标生成脚本
 *
 * 输入（矢量源，提交入库）：
 *   build/icon.svg          应用图标（1024×1024，macOS squircle 留白；透明外缘）
 *   build/brand-icon.svg    品牌小图标（顶栏/侧边栏，128×128；极简符号版，透明底）
 *   build/favicon.svg       浏览器/标签页 favicon（128×128；App 图标同款 squircle + 符号）
 *
 * 输出（提交入库）：
 *   build/icon.png          1024×1024 RGBA（electron-builder / Linux / 文档）
 *   build/icon.icns         macOS 图标（需在 macOS 上运行 iconutil；Windows/Linux 会跳过并保留已提交的 icns）
 *   build/icon.ico          Windows 图标（PNG 压缩条目：16/24/32/48/64/128/256）
 *   web/public/brand-icon.svg  品牌图标（由 build/brand-icon.svg 复制，供前端顶栏使用）
 *   web/public/favicon.svg     favicon（由 build/favicon.svg 复制）
 *
 * 用法：
 *   npm run build:icons
 *   node scripts/build_icons.mjs [--check]   # --check 只校验输出是否存在/尺寸，不重新生成
 *
 * 依赖：sharp（devDependency，跨平台预编译二进制）；macOS 额外使用系统自带的 iconutil。
 */
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const BUILD = path.join(ROOT, 'build')
const ICON_SVG = path.join(BUILD, 'icon.svg')
const BRAND_SVG = path.join(BUILD, 'brand-icon.svg')
const FAVICON_SVG = path.join(BUILD, 'favicon.svg')
const OUT_PNG = path.join(BUILD, 'icon.png')
const OUT_ICNS = path.join(BUILD, 'icon.icns')
const OUT_ICO = path.join(BUILD, 'icon.ico')
const WEB_BRAND = path.join(ROOT, 'web', 'public', 'brand-icon.svg')
const WEB_FAVICON = path.join(ROOT, 'web', 'public', 'favicon.svg')

const ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
const ICNS_FILES = [
  ['icon_16x16.png', 16],
  ['icon_16x16@2x.png', 32],
  ['icon_32x32.png', 32],
  ['icon_32x32@2x.png', 64],
  ['icon_128x128.png', 128],
  ['icon_128x128@2x.png', 256],
  ['icon_256x256.png', 256],
  ['icon_256x256@2x.png', 512],
  ['icon_512x512.png', 512],
  ['icon_512x512@2x.png', 1024],
]

const checkOnly = process.argv.includes('--check')

function log(msg) {
  console.log(`[icons] ${msg}`)
}

function rgbSize(buf) {
  // PNG IHDR: width at bytes 16..19, height at 20..23
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) }
}

/** Build a PNG-compressed ICO from already-rendered PNG buffers. */
function buildIco(entries) {
  const header = Buffer.alloc(6)
  header.writeUInt16LE(0, 0) // reserved
  header.writeUInt16LE(1, 2) // type: icon
  header.writeUInt16LE(entries.length, 4)
  const dir = Buffer.alloc(16 * entries.length)
  let offset = 6 + dir.length
  entries.forEach(({ size, png }, i) => {
    const o = i * 16
    dir.writeUInt8(size >= 256 ? 0 : size, o + 0) // width (0 = 256)
    dir.writeUInt8(size >= 256 ? 0 : size, o + 1) // height (0 = 256)
    dir.writeUInt8(0, o + 2) // palette size
    dir.writeUInt8(0, o + 3) // reserved
    dir.writeUInt16LE(1, o + 4) // color planes
    dir.writeUInt16LE(32, o + 6) // bits per pixel
    dir.writeUInt32LE(png.length, o + 8)
    dir.writeUInt32LE(offset, o + 12)
    offset += png.length
  })
  return Buffer.concat([header, dir, ...entries.map((e) => e.png)])
}

async function renderPng(svg, size) {
  return sharp(svg, { density: 144 })
    .resize(size, size, { fit: 'contain', background: { r: 0, g: 0, b: 0, alpha: 0 }, kernel: 'lanczos3' })
    .png({ compressionLevel: 9 })
    .toBuffer()
}

async function main() {
  if (checkOnly) {
    let bad = 0
    for (const f of [OUT_PNG, OUT_ICNS, OUT_ICO, WEB_BRAND, WEB_FAVICON, ICON_SVG, BRAND_SVG, FAVICON_SVG]) {
      if (!fs.existsSync(f)) {
        console.error(`[icons] 缺少 ${path.relative(ROOT, f)}`)
        bad++
      }
    }
    if (fs.existsSync(OUT_PNG)) {
      const { width, height } = rgbSize(fs.readFileSync(OUT_PNG))
      if (width !== 1024 || height !== 1024) {
        console.error(`[icons] build/icon.png 尺寸异常：${width}x${height}（期望 1024x1024）`)
        bad++
      }
    }
    if (bad) process.exit(1)
    log('输出齐全：icon.png / icon.icns / icon.ico / web/public/{brand-icon,favicon}.svg')
    return
  }

  if (!fs.existsSync(ICON_SVG)) throw new Error(`找不到 ${ICON_SVG}`)
  if (!fs.existsSync(BRAND_SVG)) throw new Error(`找不到 ${BRAND_SVG}`)
  if (!fs.existsSync(FAVICON_SVG)) throw new Error(`找不到 ${FAVICON_SVG}`)
  const iconSvg = fs.readFileSync(ICON_SVG)

  // 1) 1024 master PNG (transparent outside the squircle)
  const master = await renderPng(iconSvg, 1024)
  fs.writeFileSync(OUT_PNG, master)
  const { width, height } = rgbSize(master)
  log(`build/icon.png  ${width}x${height}  ${(master.length / 1024).toFixed(0)} KB`)

  // 2) Windows .ico (PNG entries)
  const icoEntries = []
  for (const size of ICO_SIZES) {
    icoEntries.push({ size, png: size === 1024 ? master : await renderPng(iconSvg, size) })
  }
  fs.writeFileSync(OUT_ICO, buildIco(icoEntries))
  log(`build/icon.ico  ${ICO_SIZES.join('/')}  ${(fs.statSync(OUT_ICO).size / 1024).toFixed(0)} KB`)

  // 3) macOS .icns via iconutil (macOS only; committed icns is reused elsewhere)
  if (process.platform === 'darwin') {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'mc-iconset-'))
    const iconset = path.join(tmp, 'icon.iconset')
    fs.mkdirSync(iconset, { recursive: true })
    try {
      for (const [name, size] of ICNS_FILES) {
        const buf = size === 1024 ? master : await renderPng(iconSvg, size)
        fs.writeFileSync(path.join(iconset, name), buf)
      }
      execFileSync('iconutil', ['-c', 'icns', iconset, '-o', OUT_ICNS], { stdio: 'pipe' })
      log(`build/icon.icns  ${(fs.statSync(OUT_ICNS).size / 1024).toFixed(0)} KB`)
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true })
    }
  } else {
    log('非 macOS：跳过 icon.icns 生成（使用已提交的 build/icon.icns；需在 macOS 上重新生成）')
  }

  // 4) web brand icon + favicon（同一极简 mark；brand 仅符号，favicon 含 squircle）
  fs.mkdirSync(path.dirname(WEB_BRAND), { recursive: true })
  fs.copyFileSync(BRAND_SVG, WEB_BRAND)
  fs.copyFileSync(FAVICON_SVG, WEB_FAVICON)
  log(`web/public/brand-icon.svg  ${(fs.statSync(WEB_BRAND).size / 1024).toFixed(1)} KB`)
  log(`web/public/favicon.svg     ${(fs.statSync(WEB_FAVICON).size / 1024).toFixed(1)} KB`)

  // 5) quick sanity
  const { width: w2, height: h2 } = rgbSize(fs.readFileSync(OUT_PNG))
  if (w2 !== 1024 || h2 !== 1024) throw new Error('icon.png 尺寸不是 1024x1024')
  if (!fs.existsSync(OUT_ICO) || fs.statSync(OUT_ICO).size < 1024) throw new Error('icon.ico 生成失败')
  if (process.platform === 'darwin' && (!fs.existsSync(OUT_ICNS) || fs.statSync(OUT_ICNS).size < 1024)) {
    throw new Error('icon.icns 生成失败')
  }
  log('完成。')
}

main().catch((err) => {
  console.error(`[icons] 失败：${err?.stack || err}`)
  process.exit(1)
})
