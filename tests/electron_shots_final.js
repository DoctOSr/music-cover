//__COMMON__
// Final-dist light screenshots: 01-home, 02-projects (ephemeral filtered), 17-import-model-dialog (real modal),
// 14-1280x800 (project mixer at 1280x800) + Logic style / zoom audit. Flow screenshots (03-10,15,16,18) untouched.
(async () => {
  const DEMO_PID = __DEMO_PID__;
  const EPHEMERAL_PID = __EPHEMERAL_PID__;
  const expectedShots = ['01-home.png', '02-projects.png', '14-1280x800.png', '17-import-model-dialog.png'];
  const api = window.musicCover.api;
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const z0 = await zoomInfo();
  add('initial window 1440x920 @ zoom 1', z0.innerW === 1440 && z0.innerH === 920 && (!z0.qaInfo || Number(z0.qaInfo.zoomFactor) === 1), JSON.stringify(z0));
  const st = await api.get_state();
  add('state: demo + ephemeral seeded', !!st.projects.find((p) => p.id === DEMO_PID && !p.ephemeral) && !!st.projects.find((p) => p.id === EPHEMERAL_PID && p.ephemeral), JSON.stringify(st.projects.map((p) => [p.id, p.name, !!p.ephemeral])));
  add('home navigated', await goto('#/', ['新建项目', '翻唱'], 1200));
  add('home: breadcrumb 工作区 / 首页', /工作区/.test(crumbs()) && /首页/.test(crumbs()), crumbs());
  const bImg = $$('img').find((i) => /brand-icon/.test(i.getAttribute('src') || ''));
  add('new minimal brand icon loaded (brand-icon.svg in shell)', !!bImg && bImg.naturalWidth > 0, bImg ? bImg.getAttribute('src') + ' ' + bImg.naturalWidth + 'x' + bImg.naturalHeight : 'brand img not found');
  let qi = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.info === 'function') qi = await window.__musicCoverQA.info(); } catch (_) {}
  add('appName/menuFirstLabel = MusicCover Studio (info())', !!qi && qi.appName === 'MusicCover Studio' && qi.menuFirstLabel === 'MusicCover Studio', qi ? JSON.stringify({ appName: qi.appName, first: qi.menuFirstLabel, labels: qi.menuLabels, ver: qi.appVersion }) : 'info() unavailable');
  const aHome = auditStyle();
  styleSummary('final-home', aHome);
  add('home: no horizontal scroll at 1440x920', document.documentElement.scrollWidth <= window.innerWidth + 1, document.documentElement.scrollWidth + ' vs ' + window.innerWidth);
  await shot('01-home');
  add('projects navigated', await goto('#/projects', ['项目'], 1100));
  const pt = mainText();
  add('projects: demo listed, ephemeral filtered out', pt.includes('夏夜最后的烟火（演示）') && !pt.includes('快速分离素材') && !pt.includes('临时 ·'), pt.slice(0, 200));
  await shot('02-projects');
  add('tool-voice navigated', await goto('#/tools/voice', ['模型与保存点'], 1600));
  await waitText(['test01'], 12000);
  await sleep(900);
  const ib = btnByText('导入模型');
  add('import-model entry present on voice page', !!ib);
  if (ib) { try { ib.scrollIntoView({ block: 'center' }); } catch (_) {} ib.click(); }
  const modal = await waitFor(() => { const m = $('.modal.import-modal'); return m && /导入 RVC 模型/.test(norm(m.innerText)) && visible(m) ? m : null; }, 8000);
  add('import dialog opens (real modal visible)', !!modal, modal ? norm(modal.innerText).slice(0, 120) : 'no modal');
  if (modal) {
    await waitFor(() => { const m = $('.modal.import-modal'); const cs = m ? getComputedStyle(m) : null; return !!m && cs && cs.opacity === '1' && m.getBoundingClientRect().height > 100; }, 4000);
    await sleep(900);
    const mt = norm(modal.innerText);
    add('dialog fields: name/.pth/.index/reference + disabled submit', /模型名|模型名称/.test(mt) && /\.pth/.test(mt) && /\.index/.test(mt) && /参考音频/.test(mt) && !!btnByText('导入模型', modal) && btnByText('导入模型', modal).disabled === true, mt.slice(0, 220));
    await shot('17-import-model-dialog');
    await clickText('取消', { root: modal, wait: 500 });
  }
  let r = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') r = await window.__musicCoverQA.resize(1280, 800); } catch (_) {}
  await sleep(1100);
  add('resized to 1280x800', (await zoomInfo()).innerW === 1280 && (await zoomInfo()).innerH === 800, JSON.stringify(r));
  add('project-mixer navigated', await goto(`#/projects/${DEMO_PID}?stage=mixer`, ['混音'], 1500));
  await waitFor(() => /导出混音/.test(mainText()) && /参与导出/.test(mainText()) && !/正在加载音频/.test(mainText()), 15000);
  await sleep(1400);
  const z1 = await zoomInfo();
  add('1280x800: window 1280x800 @ zoom 1', z1.innerW === 1280 && z1.innerH === 800 && (!z1.qaInfo || Number(z1.qaInfo.zoomFactor) === 1), JSON.stringify(z1));
  // legacy workspace data (demo project converted label rewritten to old "人声 → test01", model_label kept):
  // the mixer must still show the voice name only.
  const legacyNames = $$('.ch-name').map((e) => norm(e.innerText));
  add('legacy old-data compat: mixer channel title shows voice name (test01), not "人声 → test01"', legacyNames.includes('test01') && !legacyNames.some((t) => t.includes('→')), JSON.stringify(legacyNames));
  add('1280x800: no horizontal scroll', document.documentElement.scrollWidth <= window.innerWidth + 1, document.documentElement.scrollWidth + ' vs ' + window.innerWidth);
  // v0.2.1: channel strips (incl. Master) must fit fully inside the 1280 viewport (no right-edge clipping)
  const strips = $$('.channel-strip').filter(visible);
  const stripRects = strips.map((el) => { const r = el.getBoundingClientRect(); return { cls: String(el.className || ''), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), master: el.classList.contains('master') || /master/i.test(String(el.className || '')) }; });
  const masterEl = strips.find((el) => el.classList.contains('master') || /master/i.test(String(el.className || ''))) || $('.master');
  let masterOk = false, masterDetail = 'no master element';
  if (masterEl) { const mr = masterEl.getBoundingClientRect(); masterOk = mr.right <= window.innerWidth + 1 && mr.left >= 0 && mr.width >= 80; masterDetail = JSON.stringify({ left: Math.round(mr.left), right: Math.round(mr.right), width: Math.round(mr.width), innerW: window.innerWidth }); }
  add('1280x800: Master channel strip fully visible (not clipped at right edge)', masterOk, masterDetail);
  add('1280x800: all channel strips within viewport', stripRects.length >= 2 && stripRects.every((r) => r.right <= window.innerWidth + 1 && r.left >= 0), JSON.stringify(stripRects));
  add('1280x800: sidebar + topbar visible', visible($('.sidebar')) && visible($('.topbar')));
  const a1280 = auditStyle();
  styleSummary('final-1280x800', a1280);
  await shot('14-1280x800');
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') await window.__musicCoverQA.resize(1440, 920); } catch (_) {}
  await sleep(400);
  add('no renderer JS errors during final shots', errors.length === 0, JSON.stringify(errors.slice(0, 6)));
  return { checks, errors, shots, shots_expected: expectedShots, zoom: z0, zoom1280: z1, style_home: aHome, style_1280: a1280 };
})()
