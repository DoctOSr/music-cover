// v0.2 Electron probe: real Electron window + real Python RPC.
// API surface, renderer hardening, RPC security/error readability, runtime_info, get_state, topbar, routes, screenshot.
(async () => {
  const DEMO_PID = __DEMO_PID__;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const checks = [];
  const add = (name, ok, detail) => { checks.push([name, !!ok, detail == null ? '' : String(detail).slice(0, 500)]); return !!ok; };
  const errors = [];
  window.addEventListener('error', (e) => errors.push('error: ' + (e.message || e.type)));
  window.addEventListener('unhandledrejection', (e) => errors.push('unhandledrejection: ' + String((e.reason && (e.reason.message || e.reason)) || e.reason)));
  const oe = console.error;
  console.error = function (...a) { try { errors.push('console.error: ' + a.map((x) => (typeof x === 'string' ? x : (() => { try { return JSON.stringify(x); } catch (_) { return String(x); } })())).join(' ')); } catch (_) {} oe.apply(console, a); };

  const ready = async (timeout = 25000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      if (window.musicCover && window.musicCover.api && document.body.innerText.length > 60) return true;
      await sleep(200);
    }
    return false;
  };
  const isReady = await ready();
  add('app rendered & window.musicCover.api present', isReady, document.body.innerText.slice(0, 160));

  const mc = window.musicCover || {};
  const api = mc.api || {};
  add('window.musicCover.isElectron === true', mc.isElectron === true);
  add('platform darwin', mc.platform === 'darwin', mc.platform);
  add('versions present (electron/chrome/node/app)', !!(mc.versions && mc.versions.electron && mc.versions.chrome && mc.versions.node && mc.versions.app), JSON.stringify(mc.versions));
  add('versions.app is 0.2.x', /^0\.2\./.test(String((mc.versions || {}).app || '')), (mc.versions || {}).app);
  add('window.musicCover frozen', Object.isFrozen(mc));
  add('window.musicCover.api frozen', Object.isFrozen(api));
  add('window.musicCover.versions frozen', Object.isFrozen(mc.versions));
  add('renderer has no require/process/ipcRenderer/module/Buffer',
    [typeof require, typeof process, typeof ipcRenderer, typeof module, typeof Buffer].every((t) => t === 'undefined'),
    JSON.stringify({ require: typeof require, process: typeof process, ipcRenderer: typeof ipcRenderer, module: typeof module, Buffer: typeof Buffer }));
  add('renderer has no window.electron / window.node', !('electron' in window) && !('node' in window));
  add('contextIsolation: no process.env leak', !(window.process && window.process.env));
  const apiKeys = Object.keys(api).sort();
  // v0.2.4: 18 backend methods (+ project_cover) + 11 native Electron methods = 29 (import_model is a submit task, not an api method)
  const required = ['audio', 'audio_file', 'checkpoint_audio', 'cleanup_tool_projects', 'delete_model', 'delete_project', 'delete_stem',
    'get_project', 'get_state', 'job', 'jobs', 'open_workspace', 'pick_files', 'pick_folder', 'ping', 'project_cover', 'reveal',
    'run_setup', 'runtime_info', 'save_settings', 'save_upload', 'set_active_checkpoint', 'set_active_project', 'setup_status',
    'submit', 'window_close', 'window_is_maximized', 'window_minimize', 'window_toggle_maximize'];
  const missing = required.filter((k) => !apiKeys.includes(k));
  const extra = apiKeys.filter((k) => !required.includes(k));
  add('api exposes all 29 contract methods (18 backend + 11 native; + project_cover v0.2.4)', missing.length === 0, 'missing=' + JSON.stringify(missing));
  add('api exposes no unexpected/unsafe keys', extra.length === 0, 'extra=' + JSON.stringify(extra));
  add('import_model is a submit task (not an api method)', !apiKeys.includes('import_model'), 'api has import_model=' + apiKeys.includes('import_model'));
  let writeBlocked = false;
  try { api.get_state = () => 'hacked'; writeBlocked = typeof api.get_state === 'function' && Object.isFrozen(api); } catch (_) { writeBlocked = true; }
  add('api methods are read-only (freeze)', writeBlocked);
  add('no ipcRenderer/require/send/invoke keys on api', !apiKeys.some((k) => ['ipcRenderer', 'require', 'send', 'invoke', 'on'].includes(k)));

  let rt = null;
  try { rt = await api.runtime_info(); } catch (e) { add('runtime_info() resolves', false, String(e.message || e)); }
  if (rt) {
    add('runtime_info.python_found true', rt.python_found === true, JSON.stringify(rt).slice(0, 300));
    add('runtime_info.python is an existing executable path', !!rt.python && /^\//.test(String(rt.python)), rt.python);
    add('runtime_info.python matches --python (bridge python)', String(rt.python || '').includes('envs/uvr/bin/python') || String(rt.python || '').includes('engines/app-venv'), rt.python);
    add('runtime_info.data_dir is isolated QA dir', String(rt.data_dir || '').includes('/tmp/music-cover-qa/ui_electron/'), rt.data_dir);
    add('runtime_info.engines_dir is isolated QA dir', String(rt.engines_dir || '').includes('/tmp/music-cover-qa/ui_electron/'), rt.engines_dir);
    add('runtime_info.platform darwin', rt.platform === 'darwin', rt.platform);
    add('runtime_info.app_dir / setup_script present', !!rt.app_dir && !!rt.setup_script, JSON.stringify({ app_dir: rt.app_dir, setup_script: rt.setup_script }));
  }

  let st = null;
  try { st = await api.get_state(); } catch (e) { add('get_state() resolves via RPC', false, String(e.message || e)); }
  const stateSummary = {};
  if (st) {
    stateSummary.workspace = st.workspace;
    stateSummary.version = st.version;
    stateSummary.tasks = st.tasks;
    stateSummary.projects = st.projects.map((p) => ({ id: p.id, name: p.name, state: p.state, ephemeral: !!p.ephemeral, stems: (p.stems || []).map((s) => s.kind) }));
    stateSummary.models = st.models.map((m) => ({ id: m.id, source: m.source, cks: (m.checkpoints || []).length }));
    stateSummary.engines = Object.fromEntries(Object.entries(st.engines).map(([k, v]) => [k, v && v.ok]));
    stateSummary.deps = st.deps.map((d) => d.id);
    stateSummary.active_project_id = st.active_project_id;
    add('get_state.workspace == runtime_info.data_dir', st.workspace === (rt && rt.data_dir), st.workspace);
    add('get_state.version is 0.2.x', /^0\.2\./.test(String(st.version || '')), st.version);
    add('get_state.tasks == 9 contract tasks incl import_model', ['import', 'separate', 'convert', 'convert_file', 'import_model', 'preview_checkpoints', 'train', 'export_mix', 'download_deps'].every((k) => (st.tasks || []).includes(k)), JSON.stringify(st.tasks));
    add('engines uvr/rvc ok', !!(st.engines && st.engines.uvr && st.engines.uvr.ok && st.engines.rvc && st.engines.rvc.ok), JSON.stringify(stateSummary.engines));
    add('deps empty (all models ready)', (st.deps || []).length === 0, JSON.stringify((st.deps || []).map((d) => d.id)));
    add('test01 model listed', (st.models || []).some((m) => m.id === 'test01'), JSON.stringify(stateSummary.models));
    if (DEMO_PID) add('demo project listed with stems', (st.projects || []).some((p) => p.id === DEMO_PID && (p.stems || []).length >= 2), JSON.stringify(stateSummary.projects));
  }

  try { await api.audio_file('/etc/passwd'); add('audio_file(/etc/passwd) rejected', false); }
  catch (e) { add('audio_file(/etc/passwd) rejected with 路径无效', /路径无效/.test(String(e.message || e)), String(e.message || e).slice(0, 160)); }
  const external = '/tmp/music-cover-qa/ui_electron/outside_probe.mp3';
  try { await api.audio_file(external); add('audio_file(outside /tmp) rejected', false); }
  catch (e) { add('audio_file(outside /tmp) rejected with 路径无效', /路径无效/.test(String(e.message || e)), String(e.message || e).slice(0, 160)); }
  try { const gp = await api.get_project('../../etc/passwd'); add('get_project traversal returns null (safe)', gp === null, String(gp)); }
  catch (e) { add('get_project traversal safe (readable reject)', /无效|不存在|invalid/i.test(String(e.message || e)), String(e.message || e).slice(0, 120)); }
  try { await api.submit('__evil_task__', {}); add('submit(unknown task) rejected', false); }
  catch (e) { add('submit(unknown task) rejected with readable error', /任务|task|unknown|未知/i.test(String(e.message || e)), String(e.message || e).slice(0, 160)); }
  try {
    const jr = await api.submit('import', { paths: ['/etc/passwd'] });
    let j = null;
    for (let i = 0; i < 40; i++) { j = await api.job(jr.id); if (j && (j.status === 'done' || j.status === 'error')) break; await sleep(120); }
    add('import(/etc/passwd) job errors readably', !!j && j.status === 'error' && /不存在|不支持|路径|无效/.test(String(j.error || '')), JSON.stringify({ status: j && j.status, error: j && String(j.error || '').slice(0, 120) }));
  } catch (e) { add('import(/etc/passwd) rejected readably', /不存在|不支持|路径|无效/.test(String(e.message || e)), String(e.message || e).slice(0, 120)); }

  // NOTE: main.js allows http(s) links via shell.openExternal (by design) -- use non-http URLs here
  // to verify new-window denial without launching the user's browser.
  try {
    const w = window.open('file:///etc/passwd', '_blank');
    await sleep(400);
    const blocked = w === null || w === undefined;
    if (w && typeof w.close === 'function') { try { w.close(); } catch (_) {} }
    add('window.open(file://) denied (no new window)', blocked, String(w));
  } catch (e) { add('window.open(file://) denied (throws)', true, String(e.message || e).slice(0, 100)); }
  try {
    const w2 = window.open('data:text/html,<h1>evil</h1>', '_blank');
    await sleep(300);
    const blocked2 = w2 === null || w2 === undefined;
    if (w2 && typeof w2.close === 'function') { try { w2.close(); } catch (_) {} }
    add('window.open(data:) denied (no new window)', blocked2, String(w2));
  } catch (e) { add('window.open(data:) denied (throws)', true, String(e.message || e).slice(0, 100)); }
  // will-navigate to a non-app URL must be blocked (page stays on the app)
  try {
    const hashBefore = location.hash;
    location.href = 'file:///etc/passwd';
    await sleep(700);
    add('external will-navigate blocked (still in app)', location.protocol === 'file:' && location.pathname.endsWith('index.html') && document.body.innerText.length > 30,
      location.href);
    location.hash = hashBefore || '#/';
    await sleep(500);
  } catch (e) { add('external will-navigate blocked (throws)', true, String(e.message || e).slice(0, 100)); }

  // ---- zoom lock + Logic Pro style objective checks (user requirement: no blur / no gradients / crisp text)
  let zi = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.info === 'function') zi = await window.__musicCoverQA.info(); } catch (e) { add('__musicCoverQA.info() available', false, String(e.message || e)); }
  add('__musicCoverQA.info() available', !!zi, JSON.stringify(zi || {}).slice(0, 300));
  if (zi) {
    add('initial webContents zoomFactor === 1', Number(zi.zoomFactor) === 1, String(zi.zoomFactor));
    add('initial CSS viewport is 1440x920', zi.inner && zi.inner.width === 1440 && zi.inner.height === 920, JSON.stringify(zi.inner));
    add('initial visualViewport.scale === 1', zi.visualScale === 1 || zi.visualScale === null || zi.visualScale === undefined, String(zi.visualScale));
    const dpr = zi.dpr || window.devicePixelRatio;
    add('devicePixelRatio consistent with display scale (dpr = displayScaleFactor or 2x retina)', dpr === zi.displayScaleFactor || dpr === 2 * (zi.displayScaleFactor || 1), 'dpr=' + dpr + ' dsf=' + zi.displayScaleFactor);
    if (typeof window.__musicCoverQA.triggerZoom === 'function') {
      try {
        const z1 = await window.__musicCoverQA.triggerZoom('in');
        const z2 = await window.__musicCoverQA.triggerZoom('out');
        const z3 = await window.__musicCoverQA.triggerZoom('reset');
        const allKeep = [z1, z2, z3].every((z) => z && z.after && Number(z.after.zoomFactor) === 1);
        add('Cmd/Ctrl + / - / 0 shortcuts do NOT change zoom (zoomFactor stays 1)', allKeep, JSON.stringify([z1 && z1.after, z2 && z2.after, z3 && z3.after]).slice(0, 300));
        add('zoom shortcut inputs were blocked & counted (blockedCount 0 -> 3)', z3 && z3.after && z3.after.zoomBlockedCount >= 3, JSON.stringify(z3 && z3.after));
        const after = await window.__musicCoverQA.info();
        add('viewport unchanged after zoom shortcuts (1440x920, zoom 1)', after && after.zoomFactor === 1 && after.inner && after.inner.width === 1440 && after.inner.height === 920, JSON.stringify({ z: after && after.zoomFactor, inner: after && after.inner }));
      } catch (e) { add('triggerZoom(in/out/reset) works', false, String(e.message || e)); }
    } else {
      add('__musicCoverQA.triggerZoom available (zoom shortcut blocking testable)', false, 'triggerZoom not exposed');
    }
  }
  // computed style audit on the current page (home)
  const styleAudit = { minFont: 99, minExamples: [], gradients: [], backdrop: [], blur: [], optimizeLegibility: [], antialiased: [], willChange: [], root: {} };
  try {
    for (const sel of ['html', 'body', '#app', '#app-main', '.app-root']) {
      const el = document.querySelector(sel);
      if (!el) continue;
      const cs = getComputedStyle(el);
      styleAudit.root[sel] = { transform: cs.transform, zoom: cs.zoom, filter: cs.filter, backdropFilter: cs.backdropFilter, willChange: cs.willChange };
    }
    for (const el of document.querySelectorAll('body *')) {
      if (el.offsetParent === null && el.getClientRects().length === 0) continue;
      const cs = getComputedStyle(el);
      const bg = cs.backgroundImage || '';
      if (/gradient\(/i.test(bg) && styleAudit.gradients.length < 8) styleAudit.gradients.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || '').slice(0, 50), bg: bg.slice(0, 80) });
      if (cs.backdropFilter && cs.backdropFilter !== 'none' && styleAudit.backdrop.length < 6) styleAudit.backdrop.push(String(el.className || el.tagName).slice(0, 50));
      if (cs.filter && /blur\(/i.test(cs.filter) && styleAudit.blur.length < 6) styleAudit.blur.push(String(el.className || el.tagName).slice(0, 50));
      if (cs.textRendering === 'optimizeLegibility' && styleAudit.optimizeLegibility.length < 6) styleAudit.optimizeLegibility.push(String(el.className || el.tagName).slice(0, 50));
      if (cs.webkitFontSmoothing === 'antialiased' && styleAudit.antialiased.length < 6) styleAudit.antialiased.push(String(el.className || el.tagName).slice(0, 50));
      if (cs.willChange && !['auto', 'none', ''].includes(cs.willChange) && styleAudit.willChange.length < 8) styleAudit.willChange.push({ cls: String(el.className || el.tagName).slice(0, 50), v: cs.willChange });
      const direct = [...el.childNodes].some((n) => n.nodeType === 3 && norm(n.textContent).length > 0);
      if (direct) { const fs = parseFloat(cs.fontSize || '0'); if (fs > 0 && fs < styleAudit.minFont) { styleAudit.minFont = fs; styleAudit.minExamples = [{ cls: String(el.className || el.tagName).slice(0, 50), fs, text: norm(el.innerText).slice(0, 24) }]; } }
    }
  } catch (e) { add('computed style audit ran', false, String(e.message || e)); }
  const rootOk = Object.values(styleAudit.root).every((r) => (!r.transform || r.transform === 'none') && (!r.zoom || r.zoom === '1') && (!r.filter || r.filter === 'none') && (!r.backdropFilter || r.backdropFilter === 'none'));
  add('Logic: root elements (html/body/#app/main) have no transform/zoom/filter/backdrop-filter', rootOk, JSON.stringify(styleAudit.root));
  add('Logic: no gradients on page elements', styleAudit.gradients.length === 0, JSON.stringify(styleAudit.gradients));
  add('Logic: no backdrop-filter', styleAudit.backdrop.length === 0, JSON.stringify(styleAudit.backdrop));
  add('Logic: no blur() filters', styleAudit.blur.length === 0, JSON.stringify(styleAudit.blur));
  add('Logic: no text-rendering: optimizeLegibility', styleAudit.optimizeLegibility.length === 0, JSON.stringify(styleAudit.optimizeLegibility));
  add('Logic: no -webkit-font-smoothing: antialiased', styleAudit.antialiased.length === 0, JSON.stringify(styleAudit.antialiased));
  add('Logic: min visible font-size >= 11px (got ' + styleAudit.minFont + 'px)', styleAudit.minFont >= 11, JSON.stringify(styleAudit.minExamples));
  add('Logic: no excessive will-change on visible elements', styleAudit.willChange.length === 0, JSON.stringify(styleAudit.willChange));
  add('home: no horizontal scroll at 1440x920', document.documentElement.scrollWidth <= window.innerWidth + 1, document.documentElement.scrollWidth + ' vs ' + window.innerWidth);

  const bodyText = norm(document.body.innerText);
  for (const label of ['首页', '项目', '分离台', '音色转换', '人声训练', '混音台', '设置']) add('nav item: ' + label, bodyText.includes(label), bodyText.slice(0, 200));
  const topbarEl = document.querySelector('header, .topbar, [class*="topbar"], [class*="titlebar"]');
  const topbarText = topbarEl ? norm(topbarEl.innerText) : '';
  add('topbar exists', !!topbarEl, topbarEl ? topbarEl.className : 'no header/topbar element');
  add('topbar brand visible', /MusicCover/i.test(topbarText + ' ' + norm((document.querySelector('aside, .sidebar, [class*="sidebar"]') || {}).innerText || '')), topbarText.slice(0, 120));
  add('topbar has task center entry', /任务/.test(topbarText), topbarText.slice(0, 160));
  add('topbar has engine status pill', /引擎|就绪|依赖|环境/.test(topbarText), topbarText.slice(0, 160));
  add('topbar has 新建项目 button on home/list', /新建项目/.test(topbarText + ' ' + bodyText), topbarText.slice(0, 160));
  const winBtns = [...document.querySelectorAll('[data-window-control], .window-controls button, button[aria-label*="最小化"], button[aria-label*="最大化"], button[aria-label*="关闭窗口"], button[aria-label*="关闭"]')].filter((el) => el.offsetParent !== null);
  add('macOS: custom window buttons hidden (native traffic lights)', winBtns.length === 0, JSON.stringify(winBtns.map((b) => b.getAttribute('aria-label') || b.className)));
  let macSpaceW = 0, brandX = 0, leftPad = 0;
  try {
    const sp = document.querySelector('.tb-mac-space');
    if (sp && sp.getBoundingClientRect) macSpaceW = sp.getBoundingClientRect().width || 0;
    const br = document.querySelector('.tb-brand');
    if (br && br.getBoundingClientRect) brandX = br.getBoundingClientRect().left || 0;
    const cand = topbarEl || document.body;
    leftPad = parseFloat(getComputedStyle(cand).paddingLeft || '0') || 0;
  } catch (_) {}
  add('macOS traffic-light safe area (78px spacer / brand x >= 60px)', macSpaceW >= 60 || brandX >= 60 || leftPad >= 48, 'spacer=' + macSpaceW + ' brandX=' + brandX + ' paddingLeft=' + leftPad);
  let drag = 0;
  try { for (const el of document.querySelectorAll('header *, header, .topbar, [class*="topbar"]')) { const v = getComputedStyle(el).webkitAppRegion || getComputedStyle(el).getPropertyValue('-webkit-app-region'); if (v === 'drag') drag++; } } catch (_) {}
  add('topbar drag region (-webkit-app-region: drag) present', drag > 0, 'drag nodes=' + drag);

  const pages = {};
  const routes = [
    ['#/', 'home', ['新建项目', '翻唱']],
    ['#/projects', 'projects', ['项目']],
    ['#/projects/new', 'new-project', ['新建项目']],
    ['#/tools/separate', 'tool-separate', ['分离']],
    ['#/tools/voice', 'tool-voice', ['音色']],
    ['#/tools/train', 'tool-train', ['训练']],
    ['#/tools/mixer', 'tool-mixer', ['混音']],
    ['#/settings', 'settings', ['设置', '运行环境']],
  ];
  if (DEMO_PID) {
    routes.push(['#/projects/' + DEMO_PID, 'project-separate', ['分离']]);
    routes.push(['#/projects/' + DEMO_PID + '?stage=voice', 'project-voice', ['音色']]);
    routes.push(['#/projects/' + DEMO_PID + '?stage=mixer', 'project-mixer', ['混音']]);
  }
  for (const [hash, name, keywords] of routes) {
    location.hash = hash;
    let okPage = false;
    for (let i = 0; i < 30; i++) {
      await sleep(150);
      const main = document.querySelector('main') || document.body;
      if (keywords.every((k) => norm(main.innerText).includes(k))) { okPage = true; break; }
    }
    await sleep(250);
    const main = document.querySelector('main') || document.body;
    const txt = norm(main.innerText);
    const top = topbarEl ? norm(topbarEl.innerText) : '';
    pages[name] = { hash: location.hash, len: txt.length, heading: norm((document.querySelector('main h1, main h2, h1, h2') || {}).innerText || '').slice(0, 80), topbar: top.slice(0, 160), text: txt.slice(0, 300) };
    add('route ' + name + ' (' + hash + ') renders', okPage, JSON.stringify(pages[name]));
    if (name.startsWith('project-') || name === 'home' || name === 'projects') add('breadcrumb on ' + name + ' contains 项目/工作区', /项目|工作区/.test(top), top.slice(0, 160));
    else if (name.startsWith('tool-')) add('breadcrumb on ' + name + ' contains 工具', /工具/.test(top), top.slice(0, 160));
  }

  let shot = null;
  try {
    location.hash = '#/';
    await sleep(900);
    if (window.__musicCoverQA && typeof window.__musicCoverQA.shot === 'function') shot = await window.__musicCoverQA.shot('probe-window');
    add('QA screenshot helper available (__musicCoverQA.shot)', !!shot, String(shot));
  } catch (e) { add('QA screenshot helper available', false, String(e.message || e)); }

  add('no renderer JS errors during probe', errors.length === 0, JSON.stringify(errors.slice(0, 6)));
  return { checks, errors, runtime_info: rt, state_summary: stateSummary, api_keys: apiKeys, pages, topbar: topbarText.slice(0, 300), shot, body_len: bodyText.length,
    zoom_info: zi, style_audit: styleAudit, topbar_height: topbarEl ? getComputedStyle(topbarEl).height : null };
})()
