//__COMMON__
// v0.2 real end-to-end flow in a fresh isolated workspace (real Electron window + real Python RPC + real engines).
// new project (drag-drop upload -> auto separate) -> project 3 stages (separate / voice preview+set-active+convert / mixer export)
// -> 4 standalone tools (separate ephemeral / voice convert_file / train files / mixer files export) -> import_model -> settings cleanup -> task center.
(async () => {
  const SONG_B64 = __SONG_B64__, SONG_NAME = __SONG_NAME__;
  const REF_B64 = __REF_B64__, REF_NAME = __REF_NAME__;
  const PTH_PATH = __PTH_PATH__, INDEX_PATH = __INDEX_PATH__, REF_PATH = __REF_PATH__;
  const expectedShots = ['03-new-project.png', '04-project-separate.png', '05-project-voice.png', '06-project-mixer.png',
    '07-tool-separate.png', '08-tool-voice.png', '09-tool-train.png', '10-tool-mixer.png', '11-settings.png',
    '15-task-center.png', '16-tool-voice-result.png', '18-import-model-result.png'];
  const api = window.musicCover.api;
  const artifacts = { jobs: {}, files: {}, timings: {} };
  const progress = [];
  const step = (name) => { progress.push(name); };
  try {
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready (fresh workspace)', !!ready);
  const zInit = await zoomInfo();
  add('flow: initial window 1440x920 @ zoom 1', zInit.innerW === 1440 && zInit.innerH === 920 && (!zInit.qaInfo || Number(zInit.qaInfo.zoomFactor) === 1), JSON.stringify(zInit));
  artifacts.dpr = zInit.qaInfo && zInit.qaInfo.dpr ? zInit.qaInfo.dpr : zInit.dpr;
  const st0 = await api.get_state();
  add('fresh workspace: 0 projects, test01 model, deps empty', st0.projects.length === 0 && st0.models.some((m) => m.id === 'test01') && st0.deps.length === 0,
    JSON.stringify({ projects: st0.projects.length, models: st0.models.map((m) => m.id), deps: st0.deps.map((d) => d.id) }));

  const jobList = async (n) => { const v = await api.jobs(n); return Array.isArray(v) ? v : []; };
  const latestJob = async (task) => {
    const list = await jobList(60);
    const sum = list.find((j) => j.task === task);
    return sum ? await api.job(sum.id) : null;
  };
  const clickAndWaitJob = async (text, task, timeout = 300000, opts) => {
    opts = opts || {};
    const before = new Set((await jobList(60)).map((j) => j.id));
    const clicked = await clickText(text, opts);
    if (!clicked) return { ok: false, error: 'button not clickable: ' + text };
    let found = null;
    for (let i = 0; i < 60; i++) { const list = await jobList(60); found = list.find((j) => j.task === task && !before.has(j.id)); if (found) break; await sleep(300); }
    if (!found) return { ok: false, error: 'no new ' + task + ' job after click' };
    const job = await waitJob(found.id, timeout);
    if (job) artifacts.jobs[task] = { id: job.id, status: job.status, elapsed_s: job._elapsed == null ? null : job._elapsed, result: job.result, error: job.error || null };
    return { ok: !!job && job.status === 'done', job, id: found.id };
  };
  const findEphemeral = async (sourceName) => {
    const st = await api.get_state();
    return st.projects.find((p) => p.ephemeral && p.stems && p.stems.length >= 2 && String((p.source || {}).filename || '').includes(sourceName) && (p.state === 'separated' || p.state === 'converted')) || null;
  };

  step('new-project');
  // ============================================================ 1) new project: upload original -> auto separate
  add('new-project navigated', await goto('#/projects/new', ['新建项目', '原唱'], 900));
  const drop1 = await dropOnDropzone([b64ToFile(SONG_B64, SONG_NAME, 'audio/mpeg')]);
  add('new-project: original song dropped (upload)', drop1);
  const selected = await waitFor(() => /已选择/.test(mainText()) || mainText().includes(SONG_NAME.replace('.mp3', '')), 10000);
  add('new-project: picked state shows selected original', !!selected, mainText().slice(0, 160));
  const nameInput = $('input[placeholder*="默认使用"]') || $$('input.input').find((i) => i.type === 'text');
  setInput(nameInput, '夏夜最后的烟火（QA 流程）');
  await sleep(400);
  const createBtn = await waitFor(() => { const b = btnByText('创建项目并开始分离'); return b && !b.disabled ? b : null; }, 6000);
  add('new-project: create button enabled ("创建项目并开始分离")', !!createBtn, createBtn ? norm(createBtn.innerText) : 'not enabled');
  await shot('03-new-project');
  const tCreate = Date.now();
  const clickCreate = createBtn ? (createBtn.click(), true) : false;
  add('new-project: clicked create+auto-separate', clickCreate);
  const navOk = await waitFor(() => /^#\/projects\/p_[0-9a-f]+/.test(location.hash), 25000);
  const pid = (location.hash.match(/p_[0-9a-f]+/) || [null])[0];
  add('new-project: redirected to project detail', !!navOk && !!pid, location.hash);
  artifacts.project_id = pid;
  const sepState = await waitFor(async () => { const st = await api.get_state(); const p = st.projects.find((x) => x.id === pid); return p && p.stems && p.stems.length >= 2 ? p : null; }, 180000);
  const sepJob = await latestJob('separate');
  artifacts.timings.separate_s = sepState ? null : null;
  artifacts.jobs.separate = sepJob ? { id: sepJob.id, status: sepJob.status, elapsed_s: sepJob._elapsed == null ? null : sepJob._elapsed } : null;
  add('project: auto separate completed (stems >= 2, state separated)', !!sepState && sepState.state === 'separated', sepState ? JSON.stringify({ state: sepState.state, stems: sepState.stems.map((s) => s.kind), name: sepState.name }) : 'timeout');
  add('project: custom name applied', !!sepState && sepState.name === '夏夜最后的烟火（QA 流程）', sepState ? sepState.name : '');
  add('project: original source duration ~15s', !!sepState && Math.abs((sepState.source || {}).duration - 15) < 0.6, sepState ? String((sepState.source || {}).duration) : '');
  await waitFor(() => /人声/.test(mainText()) && /伴奏/.test(mainText()), 15000);
  await sleep(1200);
  add('project-separate: breadcrumb 项目 / 歌名 / 分离', /项目/.test(crumbs()) && /夏夜最后的烟火/.test(crumbs()) && /分离/.test(crumbs()), crumbs());
  await shot('04-project-separate');

  step('project-voice');
  // ============================================================ 2) project voice stage: preview, set-active, convert
  add('project-voice navigated', await goto(`#/projects/${pid}?stage=voice`, ['模型', '音色'], 1500));
  await waitText(['test01'], 15000);
  await waitFor(() => $$('.ml-cp').length >= 2 && $$('.ml-cp.selected').length >= 1, 12000);
  await sleep(700);
  const m0 = (await api.get_state()).models.find((m) => m.id === 'test01');
  add('project-voice: 2 checkpoints listed with previews', m0.checkpoints.length === 2 && m0.checkpoints.every((c) => c.preview_rel), JSON.stringify(m0.checkpoints.map((c) => [c.label, c.preview_rel])));
  add('project-voice: default selection chosen automatically', $$('.ml-cp.selected').length >= 1, 'selected=' + $$('.ml-cp.selected').length);
  // (a) checkpoint preview audition: click "试听" -> playing/loading state, then stop
  const playBtn = $$('button').find((b) => visible(b) && /^试听 test01/.test(b.getAttribute('aria-label') || ''));
  let previewPlay = false;
  if (playBtn) {
    playBtn.click();
    previewPlay = !!(await waitFor(() => { const b = $$('button').find((x) => visible(x) && /^(暂停|加载中) test01/.test(x.getAttribute('aria-label') || '')); return !!b; }, 6000));
    const stopBtn = $$('button').find((x) => visible(x) && /^暂停 test01/.test(x.getAttribute('aria-label') || ''));
    if (stopBtn) stopBtn.click();
    await sleep(500);
  }
  add('project-voice: checkpoint audition starts (试听 -> 暂停/加载中)', previewPlay, playBtn ? 'button found' : 'no 试听 button');
  // (b) set active checkpoint (choose a non-active checkpoint, click 设为当前, verify state + persistence)
  const targetCk = m0.checkpoints.find((c) => c.id !== m0.active_checkpoint_id);
  let setActiveOk = false;
  if (targetCk) {
    const labelBtn = $$('.ml-cp-label-btn').find((b) => (b.getAttribute('title') || '').includes('选择 test01 · ' + targetCk.label));
    if (labelBtn) { labelBtn.click(); await sleep(450); }
    const cpEl = $$('.ml-cp').find((el) => norm(el.innerText).includes(targetCk.label));
    const setBtn = cpEl ? $$('button', cpEl).find((b) => /设为当前/.test(norm(b.innerText)) && !b.disabled) : null;
    if (setBtn) { setBtn.click(); setActiveOk = !!(await waitFor(async () => { const s = await api.get_state(); const m = s.models.find((x) => x.id === 'test01'); return m && m.active_checkpoint_id === targetCk.id; }, 10000)); }
    // select the original active checkpoint again (known-good for conversion) and verify selection state
    const firstCk = m0.checkpoints.find((c) => c.id === m0.active_checkpoint_id);
    const lb2 = $$('.ml-cp-label-btn').find((b) => (b.getAttribute('title') || '').includes('选择 test01 · ' + firstCk.label));
    if (lb2) { lb2.click(); await sleep(450); }
    add('project-voice: 设为当前 switched active checkpoint and persisted', setActiveOk, 'target=' + targetCk.label);
    add('project-voice: selecting a checkpoint updates selection (已选)', $$('.ml-cp.selected').length === 1, 'selected=' + $$('.ml-cp.selected').length);
  }
  // (c) convert project vocal with selected model/checkpoint -> new stem in project
  const conv = await clickAndWaitJob('转换为所选音色', 'convert', 240000);
  add('project-voice: convert task done', conv.ok, conv.ok ? '' : conv.error);
  // NOTE: waitState() resolves to the full get_state() snapshot when the predicate matches (not the predicate value)
  const convState = conv.ok ? await waitState((s) => { const p = s.projects.find((x) => x.id === pid); return !!(p && p.stems.some((st) => st.kind === 'converted')); }, 15000) : null;
  const convProject = convState ? convState.projects.find((x) => x.id === pid) : null;
  const convertedStem = convProject ? convProject.stems.find((st) => st.kind === 'converted') : null;
  add('project-voice: converted stem added to project', !!convertedStem, convertedStem ? JSON.stringify({ kind: convertedStem.kind, label: convertedStem.label, model: convertedStem.model_id, ck: convertedStem.checkpoint_id }) : 'no converted stem');
  artifacts.convert = conv.job ? { id: conv.job.id, elapsed_s: conv.job._elapsed, result: conv.job.result } : null;
  await waitFor(() => /转换|已转换|版本/.test(mainText()) && document.body.innerText.length > 100, 12000);
  await sleep(1400);
  await shot('05-project-voice');

  step('project-mixer');
  // ============================================================ 3) project mixer stage: export WAV
  add('project-mixer navigated', await goto(`#/projects/${pid}?stage=mixer`, ['导出混音'], 1200));
  await waitFor(() => /导出混音/.test(mainText()) && /参与导出/.test(mainText()) && !/正在加载音频/.test(mainText()), 18000);
  await sleep(1200);
  const mixExport = await clickAndWaitJob('导出混音（WAV）', 'export_mix', 180000);
  add('project-mixer: export_mix (tracks mode) done', mixExport.ok, mixExport.ok ? '' : mixExport.error);
  const expOk = await waitFor(() => /导出完成/.test(mainText()), 12000);
  add('project-mixer: export result shown ("导出完成")', !!expOk, mainText().slice(-300));
  artifacts.files.project_mix = mixExport.job ? mixExport.job.result : null;
  artifacts.export_mix = mixExport.job ? { id: mixExport.job.id, elapsed_s: mixExport.job._elapsed, result: mixExport.job.result } : null;
  await sleep(900);
  await shot('06-project-mixer');

  step('tool-separate');
  // ============================================================ 4) tool separate: ephemeral project (not in project list)
  add('tool-separate navigated', await goto('#/tools/separate', ['分离'], 1200));
  const drop2 = await dropOnDropzone([b64ToFile(REF_B64, REF_NAME, 'audio/wav')]);
  add('tool-separate: source file dropped', drop2);
  await waitFor(() => /已选择|v02_ref_12/.test(mainText()), 10000);
  await sleep(600);
  const beforeSep = new Set((await jobList(60)).map((j) => j.id));
  const startClicked = await clickText('开始分离', { wait: 500 });
  add('tool-separate: 开始分离 clicked', startClicked);
  const eph = await waitFor(async () => await findEphemeral(REF_NAME.replace('.wav', '')), 180000);
  const ephJob = await waitFor(async () => { const list = await jobList(60); const s = list.find((j) => j.task === 'separate' && !beforeSep.has(j.id) && (j.status === 'done' || j.status === 'error')); return s || null; }, 15000);
  const ephFull = ephJob ? await waitJob(ephJob.id, 180000) : null;
  add('tool-separate: ephemeral project created + separated', !!eph, eph ? JSON.stringify({ id: eph.id, name: eph.name, ephemeral: !!eph.ephemeral, stems: eph.stems.map((s) => s.kind) }) : 'timeout');
  add('tool-separate: ephemeral name prefixed 临时 · ', !!eph && /^临时 · /.test(eph.name), eph ? eph.name : '');
  add('tool-separate: ephemeral project did NOT steal active project', !!eph && (await api.get_state()).active_project_id === pid, (await api.get_state()).active_project_id + ' vs ' + pid);
  artifacts.ephemeral_pid = eph ? eph.id : null;
  artifacts.jobs.tool_separate = ephFull ? { id: ephFull.id, elapsed_s: ephFull._elapsed, status: ephFull.status } : null;
  await waitText(['人声', '伴奏'], 15000);
  await sleep(1400);
  await shot('07-tool-separate');
  // projects list must NOT show the ephemeral project
  await goto('#/projects', ['项目'], 900);
  const plText = mainText();
  add('projects list filters out ephemeral tool project', !plText.includes('临时 ·') && !plText.includes('v02_ref_12') && plText.includes('夏夜最后的烟火'), plText.slice(0, 220));

  step('tool-voice');
  // ============================================================ 5) tool voice: convert_file
  add('tool-voice navigated', await goto('#/tools/voice', ['模型与保存点'], 1400));
  const drop3 = await dropOnDropzone([b64ToFile(REF_B64, REF_NAME, 'audio/wav')]);
  add('tool-voice: vocal file dropped', drop3);
  await waitFor(() => /已选择|v02_ref_12/.test(mainText()), 10000);
  await waitFor(() => $$('.ml-cp.selected').length >= 1, 12000);
  await waitFor(() => { const b = btnByText('转换为新文件'); return b && !b.disabled ? b : null; }, 12000);
  await sleep(700);
  await shot('08-tool-voice');
  const beforeCf = await api.get_state();
  const cf = await clickAndWaitJob('转换为新文件', 'convert_file', 240000);
  add('tool-voice: convert_file done', cf.ok, cf.ok ? '' : cf.error);
  const cfResult = cf.job ? cf.job.result : null;
  artifacts.files.tool_convert = cfResult;
  artifacts.convert_file = cf.job ? { id: cf.job.id, elapsed_s: cf.job._elapsed, result: cfResult } : null;
  if (cfResult) add('tool-voice: result path under workspace/tools/convert', String(cfResult.rel || '').startsWith('tools/convert/') && Math.abs((cfResult.duration || 0) - 12) < 0.4, JSON.stringify(cfResult));
  await waitFor(() => /转换结果|已转换|tools\/convert|转换完成/.test(mainText()) || $$('[class*="result"], [class*="converted"]').length > 0, 12000);
  await sleep(1500);
  const afterCf = await api.get_state();
  add('tool-voice: no project created by convert_file', afterCf.projects.length === beforeCf.projects.length, beforeCf.projects.length + ' -> ' + afterCf.projects.length);
  await shot('16-tool-voice-result');

  step('tool-train');
  // ============================================================ 6) tool train: files-only small training (1 epoch)
  add('tool-train navigated', await goto('#/tools/train', ['训练'], 1300));
  const drop4 = await dropOnDropzone([b64ToFile(SONG_B64, SONG_NAME, 'audio/mpeg'), b64ToFile(REF_B64, REF_NAME, 'audio/wav')]);
  add('tool-train: 2 vocal files dropped', drop4);
  await waitFor(() => mainText().includes('v02_short_15') && mainText().includes('v02_ref_12') && /已上传文件/.test(mainText()), 12000);
  const nameEl = $('input[placeholder*="星野"]') || $$('input.input').find((i) => i.type === 'text' && !i.id);
  setInput(nameEl, 'qa_ui_voice');
  setInput($('#tt-epochs'), '1');
  setInput($('#tt-save'), '1');
  setSelect($('#tt-batch'), '2');
  await sleep(500);
  const trainBtn = await waitFor(() => { const b = btnByText('一键训练'); return b && !b.disabled ? b : null; }, 8000);
  add('tool-train: form valid -> 一键训练 enabled', !!trainBtn, trainBtn ? norm(trainBtn.innerText) : (mainText().match(/请[^。\n]{0,40}/) || [''])[0]);
  if (trainBtn) trainBtn.click();
  let trainJobId = null;
  for (let i = 0; i < 80; i++) { const list = await jobList(60); const j = list.find((x) => x.task === 'train' && (x.status === 'running' || x.status === 'queued' || x.status === 'done')); if (j) { trainJobId = j.id; break; } await sleep(300); }
  const trainJob = trainJobId ? await waitJob(trainJobId, 360000) : null;
  add('tool-train: train (files-only, 1 epoch) done', !!trainJob && trainJob.status === 'done', trainJob ? String(trainJob.error || '') : 'no job');
  artifacts.jobs.train = trainJob ? { id: trainJob.id, elapsed_s: trainJob._elapsed, status: trainJob.status, result: trainJob.result } : null;
  const trainState = await waitState((s) => s.models.find((m) => m.id === 'qa_ui_voice') || null, 30000);
  const uiModel = trainState ? trainState.models.find((m) => m.id === 'qa_ui_voice') : null;
  add('tool-train: model qa_ui_voice in state with preview', !!uiModel && uiModel.checkpoints.length >= 1 && !!uiModel.checkpoints[uiModel.checkpoints.length - 1].preview_rel,
    uiModel ? JSON.stringify(uiModel.checkpoints.map((c) => [c.label, c.filename, c.preview_rel])) : 'not in state');
  await waitFor(() => mainText().includes('qa_ui_voice'), 20000);
  await sleep(1400);
  await shot('09-tool-train');

  step('import-model');
  // ============================================================ 7) import_model (submit task; decision A auto previews) + 3 entry points
  // (a) entry-point dialogs still reachable on train page / voice tool / project voice
  const dialogs = [];
  const tryDialog = async (label) => {
    await clickText('导入模型', { wait: 700 });
    const modal = await waitFor(() => $('.modal.import-modal'), 6000);
    const ok = !!modal && /导入 RVC 模型/.test(norm(modal.innerText));
    dialogs.push([label, ok]);
    add('import-dialog@' + label + ': opens', ok, modal ? norm(modal.innerText).slice(0, 120) : 'no modal');
    if (modal) { await clickText('取消', { root: modal, wait: 450 }); }
  };
  await tryDialog('train');
  await goto('#/tools/voice', ['模型与保存点'], 1300);
  await tryDialog('tool-voice');
  await goto(`#/projects/${pid}?stage=voice`, ['模型'], 1400);
  await tryDialog('project-voice');
  // (b) real import via submit('import_model', ...) (native picker dialog cannot be automated; PM manual covers picker)
  await goto('#/tools/train', ['训练'], 1300);
  const impRes = await api.submit('import_model', { paths: [PTH_PATH], index_path: INDEX_PATH, reference_path: REF_PATH, name: 'qa_ui_imported' });
  const impJob = await waitJob(impRes.id, 300000);
  add('import_model (submit): done', !!impJob && impJob.status === 'done', impJob ? String(impJob.error || '') : 'no job');
  artifacts.jobs.import_model = impJob ? { id: impJob.id, elapsed_s: impJob._elapsed, status: impJob.status, result: impJob.result } : null;
  if (impJob && impJob.result) {
    artifacts.files.imported_model = { model_id: impJob.result.model_id, checkpoints: impJob.result.checkpoints.map((c) => ({ label: c.label, filename: c.filename, preview: c.preview_rel })) };
    add('import_model: auto preview for imported checkpoint (decision A)', (impJob.result.checkpoints || []).every((c) => !!c.preview_rel), JSON.stringify((impJob.result.checkpoints || []).map((c) => c.preview_rel)));
  }
  // UI refresh via job-center polling -> imported model appears in model library
  const shown = await waitFor(() => mainText().includes('qa_ui_imported'), 25000);
  add('import_model: imported model appears in model library (UI refresh)', !!shown, mainText().slice(0, 260));
  // Train page ModelLibrary is management-only by design (试听/设为当前/删除/导入; no checkpoint radio).
  // So here we verify management actions + audition; "selectable" is verified on the voice page (mode voice_verify).
  let impAudition = false, impManage = false;
  if (shown) {
    const pb = $$('button').find((b) => visible(b) && /^试听 qa_ui_imported/.test(b.getAttribute('aria-label') || ''));
    if (pb) { pb.click(); impAudition = !!(await waitFor(() => !!$$('button').find((x) => visible(x) && /^(暂停|加载中) qa_ui_imported/.test(x.getAttribute('aria-label') || '')), 6000)); const sb = $$('button').find((x) => visible(x) && /^暂停 qa_ui_imported/.test(x.getAttribute('aria-label') || '')); if (sb) sb.click(); await sleep(400); }
    const row = $$('.ml-cp').find((el) => norm(el.innerText).includes('imported_voice'));
    impManage = !!row && $$('button', row).some((b) => /设为当前/.test(norm(b.innerText))) && !!btnByText('导入模型');
  }
  add('import_model: train-page model library offers audition/set-active/import for imported model', impManage, '');
  add('import_model: imported checkpoint audition starts (train page)', impAudition, '');
  await sleep(900);
  await shot('18-import-model-result');
  const impState = await api.get_state();
  const impModel = impState.models.find((m) => m.id === 'qa_ui_imported');
  add('import_model: state source=imported, index_rel + previews present', !!impModel && impModel.source === 'imported' && !!impModel.index_rel && impModel.checkpoints.every((c) => !!c.preview_rel),
    impModel ? JSON.stringify({ source: impModel.source, index: impModel.index_rel, cks: impModel.checkpoints.map((c) => [c.label, c.preview_rel]) }) : 'missing');

  step('tool-mixer');
  // ============================================================ 8) tool mixer: files-mode export (WAV)
  add('tool-mixer navigated', await goto('#/tools/mixer', ['混音'], 1200));
  const drop5 = await dropOnDropzone([b64ToFile(SONG_B64, SONG_NAME, 'audio/mpeg'), b64ToFile(REF_B64, REF_NAME, 'audio/wav')]);
  add('tool-mixer: 2 audio files dropped', drop5);
  await waitFor(() => /2 条音轨/.test(mainText()) && /参与导出/.test(mainText()) && !/正在加载音频/.test(mainText()), 18000);
  await sleep(1200);
  const tMix = await clickAndWaitJob('导出混音（WAV）', 'export_mix', 180000);
  add('tool-mixer: export_mix (files mode) done', tMix.ok, tMix.ok ? '' : tMix.error);
  const tMixRes = tMix.job ? tMix.job.result : null;
  artifacts.files.tool_mix = tMixRes;
  artifacts.jobs.tool_export_mix = tMix.job ? { id: tMix.job.id, elapsed_s: tMix.job._elapsed, result: tMixRes } : null;
  if (tMixRes) add('tool-mixer: output under workspace/exports, rel relative workspace', String(tMixRes.rel || '').startsWith('exports/') && !!tMixRes.path, JSON.stringify(tMixRes));
  await waitFor(() => /导出完成/.test(mainText()), 12000);
  await sleep(1000);
  await shot('10-tool-mixer');

  step('settings');
  // ============================================================ 9) settings: temp cleanup
  add('settings navigated', await goto('#/settings', ['临时工具项目'], 1400));
  await sleep(600);
  const row = $$('.data-row').find((r) => /临时工具项目/.test(norm(r.innerText)));
  add('settings: temp project row shows 1 temp project', !!row && /1 个/.test(norm(row.innerText)), row ? norm(row.innerText).slice(0, 100) : 'no row');
  await sleep(700);
  await shot('11-settings');
  let cclick = false;
  if (row) { const b = $$('button', row).find((x) => /清理/.test(norm(x.innerText)) && visible(x)); if (b && !b.disabled) { b.click(); cclick = true; } }
  add('settings: cleanup button clicked', cclick);
  const cdlg = await waitFor(() => $$('.modal[role="alertdialog"]').find(visible), 6000);
  add('settings: confirm dialog opens', !!cdlg && /清理全部/.test(norm(cdlg.innerText)), cdlg ? norm(cdlg.innerText).slice(0, 100) : '');
  if (cdlg) { const cb = btnByText('清理临时项目', cdlg, true) || btnByText('清理临时项目', cdlg); if (cb) cb.click(); }
  const cleaned = await waitState((s) => !s.projects.some((p) => p.ephemeral), 12000);
  add('settings: cleanup removed the ephemeral project', !!cleaned, cleaned ? JSON.stringify(cleaned.projects.map((p) => [p.id, p.name, !!p.ephemeral])) : 'timeout');
  await sleep(700);
  const rowAfter = $$('.data-row').find((r) => /临时工具项目/.test(norm(r.innerText)));
  add('settings: temp count back to 0', !!rowAfter && /0 个/.test(norm(rowAfter.innerText)), rowAfter ? norm(rowAfter.innerText).slice(0, 80) : '');

  step('task-center');
  // ============================================================ 10) task center popover (real jobs list)
  await goto('#/', ['首页'], 1100);
  const taskBtn = $('.tc-btn') || $('button[aria-label*="任务中心"]');
  add('task center button present', !!taskBtn);
  if (taskBtn) { try { taskBtn.click(); } catch (_) {} }
  const pop = await waitFor(() => $('.tc-popover') || $('[role="dialog"][aria-label="任务中心"]'), 6000);
  await sleep(1200);
  add('task center popover opens with job list', !!pop && /任务中心/.test(norm(pop.innerText)) && /(分离|转换|训练|导入|导出)/.test(norm(pop.innerText)), pop ? norm(pop.innerText).slice(0, 240) : 'no popover');
  await shot('15-task-center');
  const closeBtn = $('button[aria-label="关闭任务中心"]');
  if (closeBtn) closeBtn.click();
  await sleep(500);
  add('task center popover closes', !$('.tc-popover'), '');

  step('final');
  // ============================================================ final consistency
  const finalState = await api.get_state();
  add('final: only the real project remains (ephemeral cleaned, no tool projects)', finalState.projects.length === 1 && finalState.projects[0].id === pid && !finalState.projects[0].ephemeral,
    JSON.stringify(finalState.projects.map((p) => [p.id, p.name, !!p.ephemeral])));
  add('final: models = test01 + qa_ui_voice + qa_ui_imported', ['test01', 'qa_ui_voice', 'qa_ui_imported'].every((id) => finalState.models.some((m) => m.id === id)), JSON.stringify(finalState.models.map((m) => [m.id, m.source])));
  add('final: no renderer JS errors during E2E flow', errors.length === 0, JSON.stringify(errors.slice(0, 10)));
  const allJobs = await jobList(60);
  artifacts.final_projects = finalState.projects.map((p) => ({ id: p.id, name: p.name, ephemeral: !!p.ephemeral, state: p.state, stems: p.stems.map((s) => s.kind) }));
  artifacts.final_models = finalState.models.map((m) => ({ id: m.id, source: m.source, cks: m.checkpoints.length }));
  artifacts.job_tasks = allJobs.map((j) => [j.task, j.status]);
  artifacts.dialogs = dialogs;
  return { checks, errors, shots, shots_expected: expectedShots, artifacts, progress };
  } catch (e) {
    return { error: String((e && e.stack) || e), checks, errors, shots, shots_expected: expectedShots, artifacts, progress };
  }
})()
