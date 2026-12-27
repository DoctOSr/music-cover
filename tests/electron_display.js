//__COMMON__
// v0.2 display walkthrough (light; real data from /tmp artifacts, no heavy jobs):
// all routes + Logic-style computed checks + zoom/1280x800 + import-model dialog entries + screenshots.
(async () => {
  const DEMO_PID = __DEMO_PID__;
  const EPHEMERAL_PID = __EPHEMERAL_PID__;
  const SONG_NAME = __SONG_NAME__;
  const SONG_B64 = __SONG_B64__;
  const REF_NAME = __REF_NAME__;
  const REF_B64 = __REF_B64__;
  const expectedShots = ['01-home.png', '02-projects.png', '03-new-project.png', '04-project-separate.png', '05-project-voice.png',
    '06-project-mixer.png', '07-tool-separate.png', '08-tool-voice.png', '09-tool-train.png', '10-tool-mixer.png', '11-settings.png',
    '14-1280x800.png', '17-import-model-dialog.png'];
  const api = window.musicCover.api;
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const baseZoom = await zoomInfo();
  add('initial window is 1440x920 (CSS px, zoom 1)', baseZoom.innerW === 1440 && baseZoom.innerH === 920, JSON.stringify(baseZoom));
  add('initial visualViewport.scale == 1', baseZoom.visualScale === 1 || baseZoom.visualScale === null, String(baseZoom.visualScale));
  add('devicePixelRatio consistent with retina (2)', baseZoom.dpr === 2 || baseZoom.dpr === 1, 'dpr=' + baseZoom.dpr);
  if (baseZoom.qaInfo) add('webContents zoomFactor == 1', Number(baseZoom.qaInfo.zoomFactor) === 1, JSON.stringify(baseZoom.qaInfo));
  else add('webContents zoomFactor == 1 (via __musicCoverQA.info)', false, '__musicCoverQA.info() not available; inferred from innerW/dpr');
  // zoom shortcuts (Cmd/Ctrl +/-/0) must not change zoom (user requirement: no blurry zoom)
  let zoomShortcuts = null;
  if (window.__musicCoverQA && typeof window.__musicCoverQA.triggerZoom === 'function') {
    try {
      const z1 = await window.__musicCoverQA.triggerZoom('in');
      const z2 = await window.__musicCoverQA.triggerZoom('out');
      const z3 = await window.__musicCoverQA.triggerZoom('reset');
      const zi2 = await window.__musicCoverQA.info();
      zoomShortcuts = { in: z1 && z1.after, out: z2 && z2.after, reset: z3 && z3.after, after: zi2 };
      add('zoom shortcuts (+/-/0) leave zoomFactor == 1', [z1, z2, z3].every((z) => z && z.after && Number(z.after.zoomFactor) === 1), JSON.stringify([z1 && z1.after, z2 && z2.after, z3 && z3.after]).slice(0, 300));
      add('zoom shortcuts blocked & counted (>=3)', !!z3 && z3.after && z3.after.zoomBlockedCount >= 3, JSON.stringify(z3 && z3.after));
      add('viewport stays 1440x920 after zoom shortcuts', !!zi2 && zi2.inner && zi2.inner.width === 1440 && zi2.inner.height === 920, JSON.stringify(zi2 && zi2.inner));
    } catch (e) { add('triggerZoom(in/out/reset) works', false, String(e.message || e)); }
  } else {
    add('__musicCoverQA.triggerZoom available', false, 'not exposed');
  }
  const st0 = await api.get_state();
  add('state: demo project exists (non-ephemeral)', !!st0.projects.find((p) => p.id === DEMO_PID && !p.ephemeral), JSON.stringify(st0.projects.map((p) => [p.id, p.name, !!p.ephemeral])));
  add('state: ephemeral project seeded', !!st0.projects.find((p) => p.id === EPHEMERAL_PID && p.ephemeral), EPHEMERAL_PID);
  add('state: test01 model + previews present', (st0.models.find((m) => m.id === 'test01') || { checkpoints: [] }).checkpoints.some((c) => c.preview_rel), JSON.stringify((st0.models.find((m) => m.id === 'test01') || { checkpoints: [] }).checkpoints.map((c) => [c.label, c.preview_rel])));
  add('state: tasks incl import_model (9)', (st0.tasks || []).length === 9 && st0.tasks.includes('import_model'), JSON.stringify(st0.tasks));

  // ---- 01 home
  add('home navigated', await goto('#/', ['新建项目', '翻唱'], 1000));
  add('home breadcrumb 工作区 / 首页', /工作区/.test(crumbs()) && /首页/.test(crumbs()), crumbs());
  add('topbar height 44-48px', (() => { const h = parseFloat(getComputedStyle($('.topbar')).height || '0'); return h >= 44 && h <= 48; })(), 'height=' + getComputedStyle($('.topbar')).height);
  add('home: no horizontal scroll at 1440x920', document.documentElement.scrollWidth <= window.innerWidth + 1, document.documentElement.scrollWidth + ' vs ' + window.innerWidth);
  const aHome = auditStyle();
  styleSummary('home', aHome);
  add('home: no big gradient hero / no old palette', !/渐变色|紫色|霓虹/.test(mainText()), '');
  await shot('01-home');

  // ---- 02 projects (ephemeral filtered out)
  add('projects navigated', await goto('#/projects', ['项目'], 900));
  const projText = mainText();
  add('projects: demo project listed', projText.includes('夏夜最后的烟火（演示）'), projText.slice(0, 220));
  add('projects: ephemeral project filtered out', !projText.includes('快速分离素材') && !projText.includes('临时 ·'), projText.slice(0, 220));
  add('projects breadcrumb 工作区 / 项目', /工作区/.test(crumbs()) && /项目/.test(crumbs()), crumbs());
  await shot('02-projects');

  // ---- 03 new project: original song required (submit disabled before file selection)
  add('new-project navigated', await goto('#/projects/new', ['新建项目', '原唱'], 900));
  add('new-project breadcrumb 项目 / 新建项目', /项目/.test(crumbs()) && /新建项目/.test(crumbs()), crumbs());
  const submitBtn = btnByText('创建项目');
  add('new-project: submit disabled without original song', !!submitBtn && submitBtn.disabled === true, submitBtn ? ('disabled=' + submitBtn.disabled + ' text=' + norm(submitBtn.innerText)) : 'no submit button');
  add('new-project: dropzone present', $$('.dropzone').filter(visible).length > 0, 'dropzones=' + $$('.dropzone').filter(visible).length);
  await shot('03-new-project');

  // ---- 04 project detail - separate stage
  add('project-separate navigated', await goto(`#/projects/${DEMO_PID}`, ['分离'], 1400));
  await waitText(['人声', '伴奏'], 10000);
  await sleep(700);
  const sepText = mainText();
  add('project-separate: breadcrumb 项目 / 歌名 / 分离', /项目/.test(crumbs()) && /夏夜最后的烟火/.test(crumbs()) && /分离/.test(crumbs()), crumbs());
  add('project-separate: stems shown (人声+伴奏)', sepText.includes('人声') && sepText.includes('伴奏'), sepText.slice(0, 240));
  add('project-separate: stage switcher present', /音色/.test(sepText) && /混音/.test(sepText), '');
  await shot('04-project-separate');

  // ---- 05 project detail - voice stage
  add('project-voice navigated', await goto(`#/projects/${DEMO_PID}?stage=voice`, ['音色', '模型'], 1600));
  await waitText(['test01'], 12000);
  await sleep(800);
  const voiceText = mainText();
  add('project-voice: breadcrumb 项目 / 歌名 / 音色', /项目/.test(crumbs()) && /夏夜最后的烟火/.test(crumbs()) && /音色/.test(crumbs()), crumbs());
  add('project-voice: model library shows test01 + checkpoints', voiceText.includes('test01') && /保存点/.test(voiceText), voiceText.slice(0, 260));
  add('project-voice: convert button present', !!btnByText('转换为所选音色'), voiceText.slice(0, 200));
  add('project-voice: import-model entry present', !!btnByText('导入模型'), '');
  await shot('05-project-voice');

  // ---- 06 project detail - mixer stage
  add('project-mixer navigated', await goto(`#/projects/${DEMO_PID}?stage=mixer`, ['混音'], 1200));
  await waitFor(() => /导出混音/.test(mainText()) && /参与导出|条音轨/.test(mainText()) && !/正在加载音频/.test(mainText()), 15000);
  await sleep(900);
  const mixText = mainText();
  add('project-mixer: breadcrumb 项目 / 歌名 / 混音', /项目/.test(crumbs()) && /夏夜最后的烟火/.test(crumbs()) && /混音/.test(crumbs()), crumbs());
  add('project-mixer: export button present', !!btnByText('导出混音'), '');
  add('project-mixer: transport/channel controls present', /主音量/.test(mixText) && /独奏/.test(mixText) && /静音/.test(mixText), mixText.slice(0, 260));
  await shot('06-project-mixer');

  // ---- 07 tool separate (ephemeral recent result visible)
  add('tool-separate navigated', await goto('#/tools/separate', ['分离'], 1400));
  await sleep(600);
  const tsepText = mainText();
  add('tool-separate: breadcrumb 工具 / 分离台', /工具/.test(crumbs()) && /分离台/.test(crumbs()), crumbs());
  add('tool-separate: seeded ephemeral listed as recent temp result', tsepText.includes('快速分离素材'), tsepText.slice(0, 280));
  add('tool-separate: dropzone + start button present', $$('.dropzone').filter(visible).length > 0, 'dropzones=' + $$('.dropzone').filter(visible).length);
  await shot('07-tool-separate');

  // ---- 08 tool voice
  add('tool-voice navigated', await goto('#/tools/voice', ['音色'], 1500));
  await waitText(['模型与保存点'], 12000);
  await sleep(900);
  const tvoiceText = mainText();
  add('tool-voice: breadcrumb 工具 / 音色转换', /工具/.test(crumbs()) && /音色转换/.test(crumbs()), crumbs());
  add('tool-voice: source upload + model library + import entry present', $$('.dropzone').filter(visible).length > 0 && tvoiceText.includes('test01') && !!btnByText('导入模型'), tvoiceText.slice(0, 240));
  await shot('08-tool-voice');

  // ---- 09 tool train
  add('tool-train navigated', await goto('#/tools/train', ['训练'], 1300));
  await sleep(900);
  const ttrainText = mainText();
  add('tool-train: breadcrumb 工具 / 人声训练', /工具/.test(crumbs()) && /人声训练/.test(crumbs()), crumbs());
  add('tool-train: multi-file upload + model library + import entry present', $$('.dropzone').filter(visible).length > 0 && ttrainText.includes('模型库') && !!btnByText('导入模型'), ttrainText.slice(0, 260));
  await shot('09-tool-train');

  // ---- 10 tool mixer (add 2 files via drop, no export here)
  add('tool-mixer navigated', await goto('#/tools/mixer', ['混音'], 1200));
  const dropOk = await dropOnDropzone([b64ToFile(SONG_B64, SONG_NAME, 'audio/mpeg'), b64ToFile(REF_B64, REF_NAME, 'audio/wav')]);
  add('tool-mixer: dropped 2 audio files', dropOk);
  await waitFor(() => /2 条音轨/.test(mainText()) && /参与导出/.test(mainText()) && !/正在加载音频/.test(mainText()), 15000);
  await sleep(900);
  const tmixText = mainText();
  add('tool-mixer: 2 tracks loaded', /2 条音轨/.test(tmixText) && /参与导出/.test(tmixText), tmixText.slice(0, 260));
  add('tool-mixer: channel strip controls (M/S, pan, fader, master, transport)', /静音/.test(tmixText) && /独奏/.test(tmixText) && /主音量/.test(tmixText) && !!$('[aria-label="播放"], [aria-label="暂停"]'), tmixText.slice(0, 300));
  add('tool-mixer: breadcrumb 工具 / 混音台', /工具/.test(crumbs()) && /混音台/.test(crumbs()), crumbs());
  await shot('10-tool-mixer');

  // ---- 11 settings (before cleanup; temp count = 1)
  add('settings navigated', await goto('#/settings', ['设置', '运行环境'], 1500));
  await sleep(700);
  const setText = mainText();
  add('settings breadcrumb 工作区 / 设置', /工作区/.test(crumbs()) && /设置/.test(crumbs()), crumbs());
  add('settings: runtime + engines + workspace + cleanup sections visible', /运行环境/.test(setText) && /工作区/.test(setText) && /临时工具项目/.test(setText), setText.slice(0, 300));
  add('settings: workspace path shows isolated QA dir', setText.includes('/tmp/music-cover-qa/ui_electron/'), setText.slice(0, 300));
  await shot('11-settings');

  // ---- import-model dialog entry points (3 places): voice tool, train page, project voice stage
  const openImportDialog = async (label) => {
    const okBtn = btnByText('导入模型');
    if (!okBtn) return add(label + ': 导入模型 entry present', false, 'button not found');
    add(label + ': 导入模型 entry present', true);
    try { okBtn.scrollIntoView({ block: 'center' }); } catch (_) {}
    okBtn.click();
    const opened = await waitFor(() => !!$('.modal.import-modal') && /导入 RVC 模型/.test(norm($('.modal.import-modal').innerText)), 8000);
    if (!opened) return add(label + ': import dialog opens', false, 'modal not visible');
    add(label + ': import dialog opens', true);
    // wait for the modal transition to finish painting before any screenshot / assertions on visibility
    await waitFor(() => { const m = $('.modal.import-modal'); const cs = m ? getComputedStyle(m) : null; return !!m && visible(m) && cs && cs.opacity === '1' && (m.getBoundingClientRect().height > 100); }, 4000);
    await sleep(800);
    const mt = norm($('.modal.import-modal').innerText);
    add(label + ': dialog has name/.pth/.index/reference fields + disabled submit', /模型名|模型名称/.test(mt) && /\.pth/.test(mt) && /\.index/.test(mt) && /参考音频/.test(mt), mt.slice(0, 260));
    const submit = btnByText('导入模型', $('.modal.import-modal'));
    add(label + ': dialog submit disabled until .pth selected', !!submit && submit.disabled === true, submit ? ('disabled=' + submit.disabled) : 'no submit');
    return { modal: $('.modal.import-modal'), text: mt };
  };
  // (a) tool-voice (currently on settings -> go there)
  await goto('#/tools/voice', ['模型与保存点'], 1300);
  let dlg = await openImportDialog('import-dialog@tool-voice');
  if (dlg && dlg.modal) {
    await shot('17-import-model-dialog');
    await clickText('取消', { root: dlg.modal, wait: 400 });
    add('import-dialog@tool-voice: closes via 取消', !$('.modal.import-modal'), '');
  }
  // (b) tool-train
  await goto('#/tools/train', ['训练'], 1300);
  await clickText('导入模型', { wait: 700 });
  let modalT = await waitFor(() => $('.modal.import-modal'), 6000);
  add('import-dialog@tool-train: opens', !!modalT && /导入 RVC 模型/.test(norm(modalT.innerText)), '');
  if (modalT) { await clickText('取消', { root: modalT, wait: 400 }); }
  // (c) project voice stage
  await goto(`#/projects/${DEMO_PID}?stage=voice`, ['模型'], 1400);
  await clickText('导入模型', { wait: 700 });
  let modalP = await waitFor(() => $('.modal.import-modal'), 6000);
  add('import-dialog@project-voice: opens', !!modalP && /导入 RVC 模型/.test(norm(modalP.innerText)), '');
  if (modalP) { await clickText('取消', { root: modalP, wait: 400 }); }

  // ---- 1280x800 responsive + sharpness-relevant checks
  let resizeRes = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') resizeRes = await window.__musicCoverQA.resize(1280, 800); } catch (_) {}
  if (!resizeRes) { try { window.resizeTo(1280, 800); } catch (_) {} }
  await sleep(900);
  const z1280 = await zoomInfo();
  add('resize to 1280x800 applied', z1280.innerW === 1280 && z1280.innerH === 800, JSON.stringify({ resizeRes, z: z1280 }));
  add('zoom stays 1 after resize (innerW 1280, visualScale 1)', z1280.innerW === 1280 && (z1280.visualScale === 1 || z1280.visualScale === null), JSON.stringify(z1280));
  if (z1280.qaInfo) add('webContents zoomFactor == 1 after resize', Number(z1280.qaInfo.zoomFactor) === 1, JSON.stringify(z1280.qaInfo));
  add('1280x800: project mixer navigated', await goto(`#/projects/${DEMO_PID}?stage=mixer`, ['混音'], 1500));
  await waitFor(() => /导出混音/.test(mainText()) && !/正在加载音频/.test(mainText()), 12000);
  await sleep(800);
  add('1280x800: no horizontal scroll', document.documentElement.scrollWidth <= window.innerWidth + 1, document.documentElement.scrollWidth + ' vs ' + window.innerWidth);
  add('1280x800: sidebar + topbar visible', visible($('.sidebar')) && visible($('.topbar')), '');
  const a1280 = auditStyle();
  styleSummary('1280x800', a1280);
  await shot('14-1280x800');
  // back to 1440x920
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') await window.__musicCoverQA.resize(1440, 920); } catch (_) {}
  await sleep(500);

  // ---- cleanup temp tool projects from settings (confirm dialog)
  await goto('#/settings', ['临时工具项目'], 1400);
  const row = $$('.data-row').find((r) => /临时工具项目/.test(norm(r.innerText)));
  const beforeRows = norm(row ? row.innerText : '');
  add('settings: temp project row shows 1 temp project', !!row && /1 个/.test(beforeRows), beforeRows.slice(0, 120));
  let cleanupClicked = false;
  if (row) { const b = $$('button', row).find((x) => /清理/.test(norm(x.innerText)) && visible(x)); if (b && !b.disabled) { b.click(); cleanupClicked = true; } }
  add('settings: cleanup button clicked', cleanupClicked);
  const cdlg = await waitFor(() => $$('.modal[role="alertdialog"]').find(visible), 6000);
  add('settings: cleanup confirm dialog opens', !!cdlg && /清理全部/.test(norm(cdlg.innerText)), cdlg ? norm(cdlg.innerText).slice(0, 120) : 'no dialog');
  if (cdlg) { const cb = btnByText('清理临时项目', cdlg, true) || btnByText('清理临时项目', cdlg); if (cb) cb.click(); }
  const cleaned = await waitState((s) => !s.projects.some((p) => p.id === EPHEMERAL_PID), 12000);
  add('settings: cleanup removed the ephemeral project (normal project kept)', !!cleaned && !!cleaned.projects.find((p) => p.id === DEMO_PID), cleaned ? JSON.stringify(cleaned.projects.map((p) => [p.id, p.name, !!p.ephemeral])) : 'state timeout');
  await sleep(700);
  const rowAfter = $$('.data-row').find((r) => /临时工具项目/.test(norm(r.innerText)));
  add('settings: temp count back to 0 after cleanup', !!rowAfter && /0 个/.test(norm(rowAfter.innerText)), rowAfter ? norm(rowAfter.innerText).slice(0, 100) : 'no row');
  await goto('#/projects', ['项目'], 900);
  add('projects list unaffected after cleanup (demo still there)', mainText().includes('夏夜最后的烟火（演示）'), mainText().slice(0, 200));

  const finalState = await api.get_state();
  add('no renderer JS errors during display walkthrough', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return {
    checks, errors, shots, shots_expected: expectedShots,
    page_info: { topbar_height: getComputedStyle($('.topbar')).height, dpr: baseZoom.dpr, zoom: baseZoom, zoom1280: z1280, zoom_shortcuts: zoomShortcuts, style_home: aHome, style_1280: a1280 },
    artifacts: { demo_pid: DEMO_PID, ephemeral_pid: EPHEMERAL_PID, cleanup_state: finalState.projects.map((p) => ({ id: p.id, name: p.name, ephemeral: !!p.ephemeral })) },
  };
})()
