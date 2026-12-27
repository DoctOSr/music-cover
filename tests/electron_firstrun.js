// First-run without Python: app must still open, runtime_info.python_found=false, guidance visible, readable errors.
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const checks = [];
  const add = (name, ok, detail) => { checks.push([name, !!ok, detail == null ? '' : String(detail).slice(0, 500)]); return !!ok; };
  const errors = [];
  window.addEventListener('error', (e) => errors.push('error: ' + (e.message || e.type)));
  window.addEventListener('unhandledrejection', (e) => errors.push('unhandledrejection: ' + String((e.reason && (e.reason.message || e.reason)) || e.reason)));
  const t0 = Date.now();
  while (Date.now() - t0 < 20000) {
    if (window.musicCover && window.musicCover.api && document.body.innerText.length > 40) break;
    await sleep(200);
  }
  await sleep(900);
  const mc = window.musicCover || {};
  const api = mc.api || {};
  add('window opens & bridge present without Python', !!api && document.body.innerText.length > 40, document.body.innerText.slice(0, 200));
  let rt = null;
  try { rt = await api.runtime_info(); } catch (e) { add('runtime_info() still resolves without Python', false, String(e.message || e)); }
  if (rt) {
    add('runtime_info.python_found === false', rt.python_found === false, JSON.stringify(rt).slice(0, 300));
    add('runtime_info.python empty/null', !rt.python || rt.python === '', rt.python);
    add('runtime_info.platform darwin', rt.platform === 'darwin', rt.platform);
    add('runtime_info.app_dir present', !!rt.app_dir, rt.app_dir);
    add('runtime_info.setup_script present', !!rt.setup_script, rt.setup_script);
  }
  let stErr = null;
  try { await api.get_state(); } catch (e) { stErr = String((e && e.message) || e); }
  add('get_state() rejects readably without Python', !!stErr && /Python|运行环境|未找到|安装|环境|引擎|启动/.test(stErr), stErr || '(resolved unexpectedly)');
  let afErr = null;
  try { await api.audio_file('/etc/passwd'); } catch (e) { afErr = String((e && e.message) || e); }
  add('audio_file() rejects readably without Python', !!afErr && /Python|运行环境|未找到|安装|环境|路径|无效/.test(afErr), afErr || '(resolved unexpectedly)');
  const txt = norm(document.body.innerText);
  add('guidance text visible (Python/安装/运行环境/引导)', /Python|运行环境|安装|未找到|初始化|环境|引导|设置/.test(txt), txt.slice(0, 400));
  try {
    const ss = await api.setup_status();
    add('setup_status() returns {state, tail} (idle, tail string)', !!ss && ['idle', 'running', 'done', 'error'].includes(ss.state) && (typeof ss.tail === 'string' || Array.isArray(ss.tail)), JSON.stringify(ss).slice(0, 200));
  } catch (e) { add('setup_status() resolves', false, String(e.message || e)); }
  // zoom / window baseline without Python
  let zi = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.info === 'function') zi = await window.__musicCoverQA.info(); } catch (_) {}
  add('firstrun: window is 1440x920 @ zoom 1', !!zi && zi.inner && zi.inner.width === 1440 && zi.inner.height === 920 && Number(zi.zoomFactor) === 1, JSON.stringify(zi || {}).slice(0, 260));
  let shot = null;
  try { if (window.__musicCoverQA && window.__musicCoverQA.shot) shot = await window.__musicCoverQA.shot('12-setup-firstrun'); } catch (e) { add('screenshot helper', false, String(e.message || e)); }
  add('screenshot 12-setup-firstrun captured', !!shot, String(shot));
  add('no renderer JS errors without Python', errors.length === 0, JSON.stringify(errors.slice(0, 6)));
  return { checks, errors, runtime_info: rt, get_state_error: stErr, body: txt.slice(0, 700), shot, zoom_info: zi, shots_expected: ['12-setup-firstrun.png'] };
})()
