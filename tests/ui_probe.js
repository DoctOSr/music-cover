// Synchronous DOM probe for `python backend/main.py --test-js tests/ui_probe.js`.
// evaluate_js does not await Promises, so this script only inspects the DOM and presence
// of the pywebview bridge; async API calls are exercised by tests/ui_smoke.py.
(() => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const body = norm(document.body ? document.body.innerText : '');
  const nav = [...document.querySelectorAll('nav .nav-item')].map((e) => norm(e.innerText));
  const app = document.getElementById('app');
  const splash = !!document.querySelector('.splash');
  const hasBridge = !!(window.pywebview && window.pywebview.api);
  const hasGetState = !!(window.pywebview && window.pywebview.api && typeof window.pywebview.api.get_state === 'function');
  const isMock = !!window.__MUSICCOVER_MOCK__;
  const expected = ['素材库', '分离台', 'RVC 音色', '人声训练', '混音台', '设置'];
  const missing = expected.filter((x) => !body.includes(x));
  const ok = hasBridge && hasGetState && !isMock && !splash && app && app.children.length > 0
    && missing.length === 0 && body.length > 120;
  return JSON.stringify({
    ok: ok,
    title: document.title,
    url: location.href,
    hash: location.hash,
    hasBridge: hasBridge,
    hasGetState: hasGetState,
    isMock: isMock,
    splash: splash,
    appChildren: app ? app.children.length : -1,
    nav: nav,
    missingTabs: missing,
    bodyLen: body.length,
    bodyHead: body.slice(0, 500),
    externalRequests: performance.getEntriesByType('resource')
      .map((r) => r.name)
      .filter((u) => /^https?:\/\//.test(u) && !/^http:\/\/(127\.0\.0\.1|localhost)/.test(u))
      .slice(0, 10),
  });
})()
