//__COMMON__
// v0.2.2 fresh real E2E flow (final dist, real UVR/RVC engines): new project (15 s song) → auto separate →
// project voice (subtab 模型库 → 转换: preset + de_electric default on → actionbar primary → results subtab 音色名) →
// mixer (subtab 混音: tone sliders +6 dB / 50%, transport play → 导出 subtab export, payload/log) →
// tool voice (subtab convert: ref upload, de_electric, actionbar primary → results) — screenshots 05/06/16.
(async () => {
  const expectedShots = ['05-project-voice.png', '06-project-mixer.png', '16-tool-voice-result.png'];
  const artifacts = { jobs: {}, files: {} };
  const _logArr = (j) => Array.isArray(j && j.log) ? j.log : (j && typeof j.log === 'string' && j.log ? [j.log] : []);
  const api = window.musicCover.api;
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st0 = await api.get_state();
  add('fresh workspace: 0 projects, test01 model', (st0.projects || []).length === 0 && (st0.models || []).some((m) => m.id === 'test01'), JSON.stringify({ p: (st0.projects || []).length, m: (st0.models || []).map((m) => m.id), v: st0.version }));
  const ab = () => $('[data-testid=actionbar]');
  const abOk = async () => { await waitFor(() => { const a = ab(); if (!a) return false; const r = a.getBoundingClientRect(); return r.bottom === innerHeight && r.height >= 62 && r.height <= 74; }, 2500); await sleep(260); const r = ab() ? ab().getBoundingClientRect() : null; return r ? { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), ih: innerHeight } : null; };

  // ---- new project -> auto separate (actionbar primary)
  add('new-project navigated', await goto('#/projects/new', ['新建项目'], 900));
  add('song dropped', await dropOnDropzone([b64ToFile(__SONG_B64__, __SONG_NAME__, 'audio/mpeg')]));
  await waitFor(() => /已选择/.test(mainText()) || mainText().includes(String(__SONG_NAME__).replace('.mp3', '')), 12000);
  const nameInput = $('input[placeholder*="默认使用"]') || $$('input.input').find((i) => i.type === 'text');
  setInput(nameInput, 'v0.2.2 验收 · 夏夜最后的烟火');
  await sleep(450);
  const abNew = await abOk();
  add('new-project: actionbar fixed at bottom + primary enabled', !!abNew && $('[data-testid=action-primary]') && !$('[data-testid=action-primary]').disabled, JSON.stringify(abNew));
  const createBtn = $('[data-testid=action-primary]') || btnByText('创建项目并开始分离');
  if (createBtn) { try { createBtn.scrollIntoView({ block: 'center' }); } catch (_) {} createBtn.click(); }
  const navOk = await waitFor(() => /^#\/projects\/p_[0-9a-f]+/.test(location.hash), 25000);
  const pid = (location.hash.match(/p_[0-9a-f]+/) || [null])[0];
  add('redirected to project detail', !!navOk && !!pid, location.hash);
  artifacts.project_id = pid;
  const sep = await waitFor(async () => { const s = await api.get_state(); const p = (s.projects || []).find((x) => x.id === pid); return p && p.stems && p.stems.length >= 2 ? p : null; }, 180000);
  add('auto separate done (stems>=2)', !!sep, sep ? JSON.stringify(sep.stems.map((s) => [s.kind, s.label])) : 'timeout');
  await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000);
  add('project separate: results subtab shows stem cards (subtab-separate-results default with stems)', $$('.stem-card').filter(visible).length >= 2 && !!$('[data-testid=subtab-separate-results]') && $('[data-testid=subtab-separate-results]').getAttribute('aria-selected') === 'true', JSON.stringify($$('[role=tab][data-testid^=subtab-]').map((t) => [t.getAttribute('data-testid'), t.getAttribute('aria-selected')])));

  // ---- project voice: models subtab -> convert tab (preset + de_electric default on) -> actionbar primary
  add('project-voice navigated', await goto(`#/projects/${pid}?stage=voice`, ['模型'], 1600));
  await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 9000);
  const tabsV = $$('[role=tab][data-testid^=subtab-]').map((t) => t.getAttribute('data-testid'));
  add('project-voice: 3 subtabs (转换/模型库/转换结果)', tabsV.length === 3 && tabsV.includes('subtab-voice-convert') && tabsV.includes('subtab-voice-models') && tabsV.includes('subtab-voice-results'), JSON.stringify(tabsV));
  $('[data-testid=subtab-voice-models]').click(); await sleep(900);
  await waitFor(() => /test01/.test(mainText()), 12000);
  await waitFor(() => $$('.ml-cp.selected').length >= 1, 10000);
  add('voice 模型库 subtab: ModelLibrary visible with test01 selected checkpoint', !!$('[data-testid=subtab-panel-models]') && !$('[data-testid=subtab-panel-convert]') && /test01/.test(mainText()) && $$('.ml-cp.selected').length >= 1, JSON.stringify({ panels: $$('[data-testid^=subtab-panel-]').map((p) => p.getAttribute('data-testid')), sel: $$('.ml-cp.selected').length }));
  $('[data-testid=subtab-voice-convert]').click(); await sleep(800);
  const deBox = $('input[aria-label="去电音修复（S/SH 电音，实验性）"]');
  add('voice 转换 subtab: de_electric checkbox default checked + preset button', !!deBox && deBox.checked === true && !!btnByText('自然（少电音）'), deBox ? 'checked=' + deBox.checked : 'not found');
  const mfBox = $('input[aria-label="清晰人声（去闷/提亮，实验性）"]');
  add('voice 转换 subtab: de_muffle（清晰人声）default checked + 自然（少电音）/清晰（去闷）presets', !!mfBox && mfBox.checked === true && !!btnByText('自然（少电音）') && !!btnByText('清晰（去闷）'), JSON.stringify({ muffle: !!mfBox && mfBox.checked, natural: !!btnByText('自然（少电音）'), clarity: !!btnByText('清晰（去闷）') }));
  const presetBtn = btnByText('自然（少电音）');
  if (presetBtn) { try { presetBtn.scrollIntoView({ block: 'center' }); } catch (_) {} presetBtn.click(); }
  await sleep(900);
  const vals = { pitch: $('#vw-pitch') ? $('#vw-pitch').value : null, index: $('#vw-index') ? $('#vw-index').value : null, protect: $('#vw-protect') ? $('#vw-protect').value : null, f0: $('#vw-f0') ? $('#vw-f0').value : null };
  add('preset 自然（少电音）applied: protect=0.33, index_rate=0.5, rmvpe, pitch=0, de_electric on, de_muffle OFF', vals.protect === '0.33' && vals.index === '0.5' && vals.f0 === 'rmvpe' && String(vals.pitch) === '0' && !!deBox && deBox.checked === true && !!mfBox && mfBox.checked === false, JSON.stringify({ ...vals, muffle: !!mfBox && mfBox.checked }));
  // clarity preset: protect 0.33 / index 0.6 / rmvpe / pitch 0 / de_electric on / de_muffle on -> then convert (de_muffle default on path)
  const clarityBtn = btnByText('清晰（去闷）');
  if (clarityBtn) { try { clarityBtn.scrollIntoView({ block: 'center' }); } catch (_) {} clarityBtn.click(); }
  await sleep(900);
  const vals2 = { pitch: $('#vw-pitch') ? $('#vw-pitch').value : null, index: $('#vw-index') ? $('#vw-index').value : null, protect: $('#vw-protect') ? $('#vw-protect').value : null, f0: $('#vw-f0') ? $('#vw-f0').value : null };
  add('preset 清晰（去闷）applied: protect=0.33, index_rate=0.6, rmvpe, pitch=0, de_electric on, de_muffle on', vals2.protect === '0.33' && vals2.index === '0.6' && vals2.f0 === 'rmvpe' && String(vals2.pitch) === '0' && !!deBox && deBox.checked === true && !!mfBox && mfBox.checked === true, JSON.stringify({ ...vals2, muffle: !!mfBox && mfBox.checked }));
  const abV = await abOk();
  const primV = $('[data-testid=action-primary]');
  add('voice: actionbar fixed + primary 转换为所选音色 enabled', !!abV && !!primV && /转换为所选音色/.test(norm(primV.innerText)) && !primV.disabled, JSON.stringify({ ab: abV, primary: primV ? norm(primV.innerText) : null }));
  const before = new Set((await api.jobs(40)).map((j) => j.id));
  if (primV) { try { primV.scrollIntoView({ block: 'center' }); } catch (_) {} primV.click(); }
  let cjob = null;
  for (let i = 0; i < 80; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'convert' && !before.has(j.id)); if (s) { cjob = await waitJob(s.id, 240000); break; } await sleep(300); }
  add('convert (de_electric on, actionbar primary) done', !!cjob && cjob.status === 'done', cjob ? String(cjob.error || '') : 'no job');
  const cres = cjob ? (cjob.result || {}) : {};
  add('convert result: de_electric=true & segments>0', cres.de_electric === true && Number(cres.de_electric_segments || 0) > 0, JSON.stringify({ de: cres.de_electric, segs: cres.de_electric_segments, err: cres.de_electric_error || null }));
  add('convert result: de_muffle=true (clarity preset / default-on path) & de_muffle_chain present', cres.de_muffle === true && Array.isArray(cres.de_muffle_chain) && cres.de_muffle_chain.length === 4, JSON.stringify({ de_muffle: cres.de_muffle, chain: cres.de_muffle_chain ? cres.de_muffle_chain.length : null, err: cres.de_muffle_error || null }));
  artifacts.jobs.convert = { id: cjob && cjob.id, result: { de: cres.de_electric, segs: cres.de_electric_segments, ids: cres.converted_stem_ids } };
  const pst = await waitState((s) => { const p = (s.projects || []).find((x) => x.id === pid); return !!(p && p.stems.some((st) => st.kind === 'converted')); }, 15000);
  const convStem = pst ? pst.projects.find((x) => x.id === pid).stems.find((st) => st.kind === 'converted') : null;
  add('converted stem label == 音色名 test01 (no 源→模型), model_label/source_stem_id kept', !!convStem && convStem.label === 'test01' && convStem.model_label === 'test01' && !!convStem.source_stem_id && !String(convStem.label).includes('→'), convStem ? JSON.stringify({ label: convStem.label, model_label: convStem.model_label, source_stem_id: convStem.source_stem_id }) : 'none');
  await waitFor(() => /去电音/.test(mainText()), 10000);
  await sleep(800);
  // results subtab shows the converted track as 音色名 + de-electric status
  $('[data-testid=subtab-voice-results]').click(); await sleep(1100);
  const rtext = mainText();
  add('voice 转换结果 subtab: converted card 音色名=test01 + 去电音 status (已修复 N 个 S/SH…)', $('[data-testid=subtab-voice-results]').getAttribute('aria-selected') === 'true' && !!$('[data-testid=subtab-panel-results]') && /test01/.test(rtext) && /去电音/.test(rtext) && !/人声\s*→\s*test01/.test(rtext), rtext.slice(0, 0));
  $('[data-testid=subtab-voice-convert]').click(); await sleep(900);
  await waitFor(() => /自然（少电音）/.test(mainText()) && (!!$('.source-card') || !!$('#vw-protect')), 9000);
  await sleep(900);
  await shot('05-project-voice');

  // ---- project mixer (horizontal rows + collapsible FX + volumes): default collapsed → open FX → +6/50 → transport → 导出
  add('project-mixer navigated', await goto(`#/projects/${pid}?stage=mixer`, ['混音'], 1700));
  await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 18000);
  await sleep(1200);
  const chs = $$('[data-testid=channel]').filter(visible);
  const mrow = $('[data-testid=master-row]');
  const mainW = mainEl().getBoundingClientRect().width;
  const geom = chs.map((r) => { const b = r.getBoundingClientRect(); return { w: Math.round(b.width), h: Math.round(b.height), top: Math.round(b.top) }; });
  const toneCh = chs.find((c) => /test01/.test(norm((c.querySelector('.ch-name') || {}).innerText || ''))) || chs[chs.length - 1];
  const names = chs.map((c) => norm((c.querySelector('.ch-name') || {}).innerText || ''));
  add('mixer: subtabs 混音/导出 + horizontal rows (width>=70% main, w>h*3, stacked) incl converted 音色名 test01 + separate master-row', !!$('[data-testid=subtab-mixer-mix]') && !!$('[data-testid=subtab-mixer-export]') && names.includes('test01') && !names.some((t) => t.includes('→')) && !!mrow && geom.every((g) => g.w >= mainW * 0.7 && g.w > g.h * 3) && geom.every((g, i) => i === 0 || g.top > geom[i - 1].top + 20), JSON.stringify({ names, main: Math.round(mainW), geom, master: !!mrow }));
  const fxBtn = toneCh.querySelector('[data-testid=mixer-fx-toggle]');
  add('mixer default: FX + EQ panels collapsed (no mixer-fx-panel/tone sliders, no mixer-eq-panel/band-0; toggles aria-expanded=false; EQ button present) + per-row 响度 mixer-volume + Master master-volume', !!fxBtn && fxBtn.getAttribute('aria-expanded') === 'false' && !$('[data-testid=mixer-fx-panel]') && !$('[data-testid=mixer-tone-brightness]') && !$('[data-testid=mixer-tone-wet]') && !!toneCh.querySelector('[data-testid=mixer-eq-toggle]') && !$('[data-testid=mixer-eq-panel]') && !$('[data-testid=mixer-eq-band-0]') && !!toneCh.querySelector('[data-testid=mixer-volume]') && !!mrow && !!mrow.querySelector('[data-testid=master-volume]'), JSON.stringify({ toggle: !!fxBtn, panels: $$('[data-testid=mixer-fx-panel]').length, br: $$('[data-testid=mixer-tone-brightness]').length, wet: $$('[data-testid=mixer-tone-wet]').length }));
  try { const m = $('#app-main'); if (m) { m.style.scrollBehavior = 'auto'; m.scrollTop = 0; } window.scrollTo(0, 0); } catch (_) {}
  await sleep(900);
  await shot('06-project-mixer');
  if (fxBtn) fxBtn.click();
  await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000);
  await sleep(700);
  const setRange = (el, v) => { const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
  const br = $('[data-testid=mixer-tone-brightness]'), wt = $('[data-testid=mixer-tone-wet]');
  add('mixer: FX opened → pan/brightness/wet in mixer-fx-panel (defaults 0; no EQ block)', !!br && !!wt && !!$('[data-testid=mixer-pan]') && Number(br.value) === 0 && Number(wt.value) === 0 && !$('[data-testid=mixer-eq-band-0]') && !$('[data-testid=mixer-eq-preset]'), JSON.stringify({ br: br && br.value, wt: wt && wt.value, pan: ($('[data-testid=mixer-pan]') || {}).value }));
  setRange(br, 6); setRange(wt, 50); await sleep(700);
  add('mixer: set brightness +6 dB / wet 50% → displays +6.0 dB / 50%', /\+6(\.0)?\s*dB/.test(norm(($('[data-testid=mixer-tone-brightness-value]') || {}).innerText || '')) && /50\s*%/.test(norm(($('[data-testid=mixer-tone-wet-value]') || {}).innerText || '')), JSON.stringify({ b: ($('[data-testid=mixer-tone-brightness-value]') || {}).innerText, w: ($('[data-testid=mixer-tone-wet-value]') || {}).innerText }));
  const tplay = $('[data-testid=transport-play]');
  if (tplay) tplay.click();
  const playing = await waitFor(() => ($('[data-testid=transport]') || {}).getAttribute && $('[data-testid=transport]').getAttribute('data-playing') === 'true', 6000);
  await sleep(800);
  add('mixer: transport plays (data-playing=true) with horizontal rows + FX panel visible', !!playing, JSON.stringify({ playing: $('[data-testid=transport]') ? $('[data-testid=transport]').getAttribute('data-playing') : null, time: norm(($('[data-testid=transport-time]') || {}).innerText || '') }));
  if (tplay) { tplay.click(); await waitFor(() => $('[data-testid=transport]').getAttribute('data-playing') === 'false', 4000); }
  $('[data-testid=subtab-mixer-export]').click(); await sleep(1000);
  add('mixer 导出 subtab: only export panel shown + primary 导出混音', $('[data-testid=subtab-mixer-export]').getAttribute('aria-selected') === 'true' && !!$('[data-testid=subtab-panel-export]') && !$('[data-testid=subtab-panel-mix]') && !!$('[data-testid=action-primary]') && /导出混音/.test(norm($('[data-testid=action-primary]').innerText)), JSON.stringify({ panels: $$('[data-testid^=subtab-panel-]').map((p) => p.getAttribute('data-testid')), primary: $('[data-testid=action-primary]') ? norm($('[data-testid=action-primary]').innerText) : null }));
  const beforeX = new Set((await api.jobs(40)).map((j) => j.id));
  const ep = $('[data-testid=action-primary]') || btnByText('导出混音');
  if (ep) { try { ep.scrollIntoView({ block: 'center' }); } catch (_) {} ep.click(); }
  let xjob = null;
  for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'export_mix' && !beforeX.has(j.id)); if (s) { xjob = await waitJob(s.id, 180000); break; } await sleep(300); }
  add('project export job done', !!xjob && xjob.status === 'done', xjob ? String(xjob.error || '') : 'no job');
  const lx = window.__mcLastExport || null;
  const tx = lx && lx.payload && Array.isArray(lx.payload.tracks) ? lx.payload.tracks : [];
  const tTone = tx.find((t) => Number(t.brightness_db) === 6 || Number(t.wet) === 0.5) || null;
  add('export payload tracks[]: converted row brightness_db=6, wet=0.5 (0..1), pan=0, gain_db=0', !!lx && lx.mode === 'project' && tx.length >= 2 && !!tTone && Number(tTone.brightness_db) === 6 && Number(tTone.wet) === 0.5 && Number(tTone.pan) === 0 && Number(tTone.gain_db) === 0, JSON.stringify({ mode: lx && lx.mode, tracks: tx.map((t) => ({ s: t.stem_id, b: t.brightness_db, w: t.wet, pan: t.pan, g: t.gain_db })) }));
  const xlog = _logArr(xjob).join('\n');
  add('export log: 透亮度 +6.0 dB，干湿度 50% (+ default tracks 0/0)', /透亮度\s*\+6\.0\s*dB，干湿度\s*50%/.test(xlog) && /透亮度\s*\+0\.0\s*dB，干湿度\s*0%/.test(xlog), xlog.slice(-420));
  add('export result {rel,path,duration} ~15s', !!xjob && xjob.result && ['rel', 'path', 'duration'].every((k) => k in xjob.result) && Math.abs(Number(xjob.result.duration) - 15.0) < 0.6, JSON.stringify(xjob && xjob.result));
  artifacts.jobs.project_export = { id: xjob && xjob.id, result: xjob && xjob.result, log_tone: _logArr(xjob).filter((l) => /透亮度/.test(l)) };
  artifacts.files.project_mix = xjob && xjob.result;
  artifacts.last_export_project = lx;

  // ---- tool voice: convert subtab, ref upload, de_electric, actionbar primary -> results subtab (16)
  add('tool-voice navigated', await goto('#/tools/voice', ['模型'], 1500));
  await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 9000);
  add('tool-voice: ref dropped', await dropOnDropzone([b64ToFile(__REF_B64__, __REF_NAME__, 'audio/wav')]));
  await waitFor(() => /已选择|__REF_NAME__|v022|v02_ref/.test(mainText()), 10000);
  await waitFor(() => $$('.ml-cp.selected').length >= 1, 12000);
  await sleep(700);
  const deBox2 = $('input[aria-label="去电音修复（S/SH 电音，实验性）"]');
  add('tool-voice: de_electric default checked + actionbar primary 转换为新文件', !!deBox2 && deBox2.checked === true && !!$('[data-testid=action-primary]') && /转换为新文件|转换为所选|转换/.test(norm($('[data-testid=action-primary]').innerText)), JSON.stringify({ checked: deBox2 && deBox2.checked, primary: $('[data-testid=action-primary]') ? norm($('[data-testid=action-primary]').innerText) : null }));
  const mfBox2 = $('input[aria-label="清晰人声（去闷/提亮，实验性）"]');
  add('tool-voice: de_muffle（清晰人声）default checked', !!mfBox2 && mfBox2.checked === true, JSON.stringify({ muffle: !!mfBox2 && mfBox2.checked }));
  const beforeCf = new Set((await api.jobs(40)).map((j) => j.id));
  const cfBtn = $('[data-testid=action-primary]') || btnByText('转换为新文件');
  if (cfBtn) { try { cfBtn.scrollIntoView({ block: 'center' }); } catch (_) {} cfBtn.click(); }
  let cfjob = null;
  for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'convert_file' && !beforeCf.has(j.id)); if (s) { cfjob = await waitJob(s.id, 240000); break; } await sleep(300); }
  add('tool-voice convert_file done', !!cfjob && cfjob.status === 'done', cfjob ? String(cfjob.error || '') : 'no job');
  const cfres = cfjob ? (cfjob.result || {}) : {};
  add('convert_file: label=test01, de_electric=true, segments>=0', cfres.label === 'test01' && cfres.de_electric === true && Number(cfres.de_electric_segments || 0) >= 0, JSON.stringify({ label: cfres.label, de: cfres.de_electric, segs: cfres.de_electric_segments, dur: cfres.duration }));
  add('convert_file: de_muffle=true (default on) & chain 4 stages', cfres.de_muffle === true && Array.isArray(cfres.de_muffle_chain) && cfres.de_muffle_chain.length === 4, JSON.stringify({ de_muffle: cfres.de_muffle, chain: cfres.de_muffle_chain ? cfres.de_muffle_chain.length : null, err: cfres.de_muffle_error || null }));
  artifacts.jobs.tool_convert = { id: cfjob && cfjob.id, result: { label: cfres.label, de: cfres.de_electric, segs: cfres.de_electric_segments, rel: cfres.rel, dur: cfres.duration } };
  artifacts.files.tool_convert = { path: cfres.path, rel: cfres.rel, duration: cfres.duration, label: cfres.label, de_electric: cfres.de_electric, de_electric_segments: cfres.de_electric_segments };
  $('[data-testid=subtab-voice-results]').click(); await sleep(1100);
  const ttext = mainText();
  add('tool-voice results subtab: 音色名 test01 + 去电音 status (已修复/未检测到)', $('[data-testid=subtab-voice-results]').getAttribute('aria-selected') === 'true' && /test01/.test(ttext) && /去电音/.test(ttext) && /(已修复|未检测到|关闭|失败)/.test(ttext), ttext.slice(0, 0));
  add('tool-voice results: 清晰人声（去闷/提亮）status shown (已应用/失败回退)', /清晰人声/.test(mainText()) && /(已应用|失败)/.test(mainText()), mainText().replace(/\s+/g, ' ').slice(0, 240));
  await sleep(1000);
  await shot('16-tool-voice-result');

  add('no renderer JS errors during v0.2.2 fresh flow', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  const fs = await api.get_state();
  artifacts.final = { projects: fs.projects.map((p) => ({ id: p.id, name: p.name, stems: p.stems.map((s) => [s.kind, s.label, s.model_label || null]) })), models: fs.models.map((m) => m.id) };
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
