//__COMMON__
// Re-shoot 06-project-mixer at scroll-top on the v0.2.1 flow workspace: channel strips (incl. converted voice
// title + Master) fully visible; verifies titles and no 1280/1440 clipping.
(async () => {
  const api = window.musicCover.api;
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st = await api.get_state();
  const proj = (st.projects || []).find((p) => !p.ephemeral && (p.stems || []).some((s) => s.kind === 'converted'));
  add('project with converted stem found', !!proj, JSON.stringify((st.projects || []).map((p) => [p.id, p.ephemeral, (p.stems || []).map((s) => s.kind)])));
  if (!proj) return { checks, errors, shots, shots_expected: ['06-project-mixer.png'] };
  add('project-mixer navigated', await goto(`#/projects/${proj.id}?stage=mixer`, ['导出混音'], 1400));
  await waitFor(() => /导出混音/.test(mainText()) && /参与导出/.test(mainText()) && !/正在加载音频/.test(mainText()), 18000);
  await sleep(1400);
  try { const m = $('#app-main'); if (m) m.scrollTop = 0; window.scrollTo(0, 0); } catch (_) {}
  await sleep(900);
  const names = $$('.ch-name').map((e) => norm(e.innerText));
  add('mixer channel titles include voice name "test01" and no "→"', names.includes('test01') && !names.some((t) => t.includes('→')), JSON.stringify(names));
  const master = $$('.channel-strip, .master').find((el) => el.classList.contains('master') || /master/i.test(String(el.className || ''))) || $('.master');
  let mOk = false, mDetail = 'no master';
  if (master) { const r = master.getBoundingClientRect(); mOk = r.left >= 0 && r.right <= window.innerWidth + 1 && r.width >= 80 && r.top >= 0; mDetail = JSON.stringify({ left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), w: Math.round(r.width), innerW: window.innerWidth }); }
  add('Master strip fully visible (not clipped)', mOk, mDetail);
  const heads = $$('.ch-name').filter(visible).map((e) => { const r = e.getBoundingClientRect(); return { top: Math.round(r.top), h: Math.round(r.height) }; });
  add('channel title text fully visible (top within viewport)', heads.length > 0 && heads.every((h) => h.top >= 0 && h.h >= 10), JSON.stringify(heads));
  await shot('06-project-mixer');
  // ---- 16-tool-voice-result: persisted tool result (same QA session): scroll the result list into view
  add('tool-voice navigated (persisted session)', await goto('#/tools/voice', ['模型与保存点'], 1500));
  const hasList = await waitFor(() => !!($('.rc-list') || $('.rc-row')), 12000);
  add('tool-voice: persisted result list present', !!hasList, 'rc-list=' + !!$('.rc-list'));
  await waitFor(() => /test01/.test(mainText()) && /去电音/.test(mainText()), 10000);
  try {
    const rc = $('.rc-list') || $('.rc-row');
    if (rc) rc.scrollIntoView({ block: 'start' });
    const m = $('#app-main'); if (m) m.scrollTop = Math.max(0, m.scrollTop - 70);
  } catch (_) {}
  await sleep(1200);
  const tt = mainText();
  add('tool-voice result: 音色名 test01 + 去电音状态 visible in result area', /test01/.test(tt) && /去电音/.test(tt) && /(未检测到|已修复|已关闭|失败)/.test(tt), tt.slice(0, 0));
  await shot('16-tool-voice-result');
  add('no renderer JS errors', errors.length === 0, JSON.stringify(errors.slice(0, 6)));
  return { checks, errors, shots, shots_expected: ['06-project-mixer.png', '16-tool-voice-result.png'], ch_names: names };
})()
