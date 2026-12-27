// DOM discovery helper: dumps nav/topbar/routes structure so the QA driver can be written against the real DOM.
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const errors = [];
  window.addEventListener('error', (e) => errors.push('error: ' + (e.message || e.type)));
  window.addEventListener('unhandledrejection', (e) => errors.push('unhandled: ' + String(e.reason && (e.reason.message || e.reason))));
  const waitReady = async (timeout = 20000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      if (window.musicCover && window.musicCover.api && document.body.innerText.length > 60) return true;
      await sleep(200);
    }
    return false;
  };
  await waitReady();
  await sleep(800);
  const clickable = (root) => [...root.querySelectorAll('button, a, [role="tab"], [role="button"], label')].map((e) => ({
    tag: e.tagName.toLowerCase(), text: norm(e.innerText).slice(0, 60), cls: (e.className || '').toString().slice(0, 50),
    href: e.getAttribute('href') || '', aria: e.getAttribute('aria-label') || '', disabled: !!e.disabled,
  })).filter((x) => x.text || x.aria);
  const inputs = (root) => [...root.querySelectorAll('input, select, textarea')].map((e) => ({
    tag: e.tagName.toLowerCase(), type: e.getAttribute('type') || '', id: e.id || '', placeholder: e.getAttribute('placeholder') || '',
    aria: e.getAttribute('aria-label') || '', accept: e.getAttribute('accept') || '', value: e.value || '',
    opts: e.tagName === 'SELECT' ? [...e.options].map((o) => o.value) : undefined,
  }));
  const navLinks = [...document.querySelectorAll('aside a, nav a, .sidebar a, [class*="nav"] a, [class*="side"] a')].map((e) => ({
    text: norm(e.innerText).slice(0, 40), href: e.getAttribute('href') || '', cls: (e.className || '').toString().slice(0, 40),
  }));
  const topbarEl = document.querySelector('header, .topbar, [class*="topbar"], [class*="titlebar"]');
  const topbar = topbarEl ? { cls: topbarEl.className, text: norm(topbarEl.innerText).slice(0, 300), html: topbarEl.outerHTML.slice(0, 1200) } : null;
  const pages = {};
  const routes = ['#/', '#/projects', '#/projects/new', '#/tools/separate', '#/tools/voice', '#/tools/train', '#/tools/mixer', '#/settings'];
  for (const r of routes) {
    location.hash = r;
    await sleep(1100);
    const main = document.querySelector('main') || document.body;
    pages[r] = {
      hash: location.hash,
      heading: norm((document.querySelector('main h1, main h2, h1, h2') || {}).innerText || '').slice(0, 80),
      breadcrumb: topbarEl ? norm(topbarEl.innerText).slice(0, 160) : '',
      text: norm(main.innerText).slice(0, 900),
      buttons: clickable(main).slice(0, 30),
      inputs: inputs(main),
      canvases: main.querySelectorAll('canvas').length,
      cls: (main.className || '').toString().slice(0, 60),
    };
  }
  return {
    title: document.title, hash: location.hash, navLinks: navLinks.slice(0, 20), topbar,
    pages,
    bridgeKeys: window.musicCover ? Object.keys(window.musicCover) : null,
    apiKeys: window.musicCover ? Object.keys(window.musicCover.api) : null,
    qa: !!(window.__musicCoverQA && window.__musicCoverQA.shot),
    errors,
  };
})()
