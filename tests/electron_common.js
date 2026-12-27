// Shared QA helpers for electron_display.js / electron_flow.js (injected at //__COMMON__ by ui_electron.py).
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
const checks = [];
const errors = [];
const shots = [];
function add(name, ok, detail) { checks.push([name, !!ok, detail == null ? '' : String(detail).slice(0, 600)]); return !!ok; }
window.addEventListener('error', (e) => errors.push('error: ' + (e.message || e.type)));
window.addEventListener('unhandledrejection', (e) => errors.push('unhandledrejection: ' + String((e.reason && (e.reason.message || e.reason)) || e.reason)));
const __oe = console.error;
console.error = function (...a) { try { errors.push('console.error: ' + a.map((x) => (typeof x === 'string' ? x : (() => { try { return JSON.stringify(x); } catch (_) { return String(x); } })())).join(' ')); } catch (_) {} __oe.apply(console, a); };
const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => [...(root || document).querySelectorAll(sel)];
const visible = (el) => !!(el && (el.offsetParent !== null || el.getClientRects().length > 0));
const mainEl = () => $('#app-main') || document.body;
const mainText = () => norm(mainEl().innerText);
const waitFor = async (fn, timeout = 15000, interval = 150) => {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    try { const v = await fn(); if (v) return v; } catch (_) {}
    await sleep(interval);
  }
  return null;
};
const waitText = async (texts, timeout = 15000, root) => {
  const list = Array.isArray(texts) ? texts : [texts];
  return await waitFor(() => { const t = root ? norm(root().innerText) : mainText(); return list.every((x) => t.includes(x)); }, timeout);
};
const btnByText = (text, root, exact) => $$('button, a, [role="button"], .sb-item', root || document).find((b) => {
  if (!visible(b)) return false;
  const t = norm(b.innerText);
  return exact ? t === text : t.includes(text);
});
const clickText = async (text, opts) => {
  opts = opts || {};
  const b = btnByText(text, opts.root || document, opts.exact);
  if (!b) return false;
  const disabled = !!b.disabled || b.getAttribute('aria-disabled') === 'true';
  if (disabled) return false;
  try { b.scrollIntoView({ block: 'center' }); } catch (_) {}
  b.click();
  await sleep(opts.wait == null ? 350 : opts.wait);
  return true;
};
const setInput = (el, value) => {
  if (!el) return false;
  const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
  setter.call(el, String(value));
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
};
const setSelect = (el, value) => {
  if (!el) return false;
  const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set;
  setter.call(el, String(value));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  return true;
};
const b64ToFile = (b64, name, type) => {
  const bin = atob(b64);
  const u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new File([u8], name, { type: type || 'application/octet-stream' });
};
const dropFiles = async (target, files) => {
  if (!target) return false;
  const dt = new DataTransfer();
  for (const f of files) dt.items.add(f);
  for (const type of ['dragenter', 'dragover']) target.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }));
  target.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
  await sleep(500);
  return true;
};
const dropOnDropzone = async (files, index = 0) => {
  const zones = $$('.dropzone').filter(visible);
  if (!zones[index || 0]) return false;
  return await dropFiles(zones[index || 0], files);
};
const shot = async (name) => { const p = await window.__musicCoverQA.shot(name); shots.push(p); return p; };
const waitJob = async (jobId, timeout = 300000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const j = await window.musicCover.api.job(jobId);
    if (j && (j.status === 'done' || j.status === 'error')) return j;
    await sleep(400);
  }
  return null;
};
const waitState = async (pred, timeout = 20000, interval = 300) => {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    try { const st = await window.musicCover.api.get_state(); const v = pred(st); if (v) return st; } catch (_) {}
    await sleep(interval);
  }
  return null;
};
const goto = async (hash, texts, settle) => {
  if (location.hash !== hash) location.hash = hash;
  let ok = true;
  if (texts && texts.length) ok = !!(await waitText(texts, 16000));
  await sleep(settle == null ? 800 : settle);
  return ok;
};
const crumbs = () => norm(($('.tb-crumbs') || {}).innerText || '');
const topbarText = () => norm(($('.topbar') || {}).innerText || '');
// Style audit for the Logic Pro skin: min font size, no gradients/backdrop-filter/optimizeLegibility/antialiased, root scale/zoom.
const auditStyle = () => {
  const out = { minFont: 99, minFontExamples: [], gradients: [], backdrop: [], blur: [], textRendering: [], fontSmoothing: [], rootTransform: '', rootZoom: '', imageRendering: [], fixedCount: 0 };
  const rootStyle = getComputedStyle(document.documentElement);
  out.rootTransform = (getComputedStyle(document.body).transform || 'none') + ' | ' + (rootStyle.transform || 'none');
  out.rootZoom = String(rootStyle.zoom || '1');
  const all = $$('body *');
  for (const el of all) {
    if (!visible(el)) continue;
    const cs = getComputedStyle(el);
    const bg = cs.backgroundImage || '';
    if (bg && bg !== 'none' && /gradient\(/i.test(bg)) {
      if (out.gradients.length < 12) out.gradients.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 60), bg: bg.slice(0, 90) });
    }
    if (cs.backdropFilter && cs.backdropFilter !== 'none') {
      if (out.backdrop.length < 8) out.backdrop.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 50), v: cs.backdropFilter });
    }
    if (cs.filter && /blur\(/i.test(cs.filter)) {
      if (out.blur.length < 8) out.blur.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 50), v: cs.filter });
    }
    if (cs.textRendering === 'optimizeLegibility') { if (out.textRendering.length < 6) out.textRendering.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 50) }); }
    if (cs.webkitFontSmoothing === 'antialiased') { if (out.fontSmoothing.length < 6) out.fontSmoothing.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 50) }); }
    if (cs.imageRendering && cs.imageRendering !== 'auto' && cs.imageRendering !== '') { if (out.imageRendering.length < 4) out.imageRendering.push({ tag: el.tagName.toLowerCase(), v: cs.imageRendering }); }
    const direct = [...el.childNodes].some((n) => n.nodeType === 3 && norm(n.textContent).length > 0);
    if (direct) {
      const fs = parseFloat(cs.fontSize || '0');
      if (fs > 0 && fs < out.minFont) { out.minFont = fs; out.minFontExamples = [{ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 60), fs, text: norm(el.innerText).slice(0, 30) }]; }
      else if (fs > 0 && Math.abs(fs - out.minFont) < 0.01 && out.minFontExamples.length < 8) out.minFontExamples.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 60), fs, text: norm(el.innerText).slice(0, 30) });
    }
  }
  return out;
};
const zoomInfo = async () => {
  const base = { innerW: window.innerWidth, innerH: window.innerHeight, outerW: window.outerWidth, outerH: window.outerHeight, dpr: window.devicePixelRatio, visualScale: window.visualViewport ? window.visualViewport.scale : null, qaInfo: null };
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.info === 'function') base.qaInfo = await window.__musicCoverQA.info(); } catch (_) {}
  return base;
};
const styleSummary = (label, audit) => {
  add(label + ': no CSS gradients on page elements', audit.gradients.length === 0, JSON.stringify(audit.gradients));
  add(label + ': no backdrop-filter', audit.backdrop.length === 0, JSON.stringify(audit.backdrop));
  add(label + ': no blur() filters', audit.blur.length === 0, JSON.stringify(audit.blur));
  add(label + ': no text-rendering: optimizeLegibility', audit.textRendering.length === 0, JSON.stringify(audit.textRendering));
  add(label + ': no -webkit-font-smoothing: antialiased', audit.fontSmoothing.length === 0, JSON.stringify(audit.fontSmoothing));
  add(label + ': min text font-size >= 11px', audit.minFont >= 11, 'min=' + audit.minFont + 'px ' + JSON.stringify(audit.minFontExamples));
  add(label + ': root has no transform/scale', /^none \| none$/.test(audit.rootTransform) || audit.rootTransform.replace(/\s+/g, ' ') === 'none | none', audit.rootTransform);
  add(label + ': root CSS zoom == 1', audit.rootZoom === '1', audit.rootZoom);
  add(label + ': no pixelated image-rendering', audit.imageRendering.length === 0, JSON.stringify(audit.imageRendering));
};
