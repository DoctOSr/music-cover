//__COMMON__
// v0.2.2 interaction acceptance on the retained real project workspace (final dist):
// ① waveform drag (StemCard / Voice source / converted track / Mix channel / transport) with real pointer
//    event sequences (pointerdown → multiple pointermove → pointerup), pointer/time/playing semantics, keyboard+aria;
// ② mixer per-track brightness (dB) & wet (%) sliders: ranges/defaults/values/reset/live-while-playing;
// ③ export payload contains brightness_db & wet (project tracks mode + tool files mode), backend job log echoes
//    「透亮度 … dB，干湿度 …%」; ④ screenshots 22/23/06/10/16/24/25.
(async () => {
  const STEP = (s) => { window.__qaStep = s; };
  const expectedShots = ['22-mixer-tone-brightness-wet.png', '23-waveform-drag.png', '06-project-mixer.png', '24-subtabs-actionbar.png', '25-voice-subtabs.png', '10-tool-mixer.png'];
  const artifacts = { jobs: {}, files: {}, drags: {} };
  const _logArr = (j) => Array.isArray(j && j.log) ? j.log : (j && typeof j.log === 'string' && j.log ? [j.log] : []);
  try {
  const REF_B64 = __REF_B64__, REF_NAME = __REF_NAME__;
  const SONG_B64 = __SONG_B64__, SONG_NAME = __SONG_NAME__;
  const api = window.musicCover.api;

  // synthetic pointer events do not create an OS pointer: swallow setPointerCapture NotFoundError but keep the
  // component's pointermove/up handling (events are dispatched to the same element, so capture is not needed).
  const _spc = Element.prototype.setPointerCapture, _rpc = Element.prototype.releasePointerCapture;
  Element.prototype.setPointerCapture = function (id) { try { _spc.call(this, id); } catch (_) {} };
  Element.prototype.releasePointerCapture = function (id) { try { _rpc.call(this, id); } catch (_) {} };
  const PTR = { pointerId: 7, pointerType: 'mouse', isPrimary: true, bubbles: true, cancelable: true, composed: true };
  const ptOf = (el, f) => { const r = el.getBoundingClientRect(); return { x: r.left + r.width * f, y: r.top + Math.max(6, r.height * 0.5) }; };
  const pdown = (el, f) => { const p = ptOf(el, f); el.dispatchEvent(new PointerEvent('pointerdown', { ...PTR, clientX: p.x, clientY: p.y, button: 0, buttons: 1 })); };
  const pmove = (el, f) => { const p = ptOf(el, f); el.dispatchEvent(new PointerEvent('pointermove', { ...PTR, clientX: p.x, clientY: p.y, button: -1, buttons: 1 })); };
  const pup = (el, f) => { const p = ptOf(el, f); el.dispatchEvent(new PointerEvent('pointerup', { ...PTR, clientX: p.x, clientY: p.y, button: 0, buttons: 0 })); };
  const dragWave = async (el, from, to, mid, steps = 5) => {
    pdown(el, from); await sleep(90);
    for (let i = 1; i <= steps; i++) {
      pmove(el, from + (to - from) * i / steps); await sleep(65);
      if (i === 2 && mid) {
        // pointermove is rAF-throttled by Waveform (rAF also pauses in hidden/headless windows) → wait for the pointer
        // position to converge before sampling the mid-drag state
        const target = from + (to - from) * i / steps;
        await waitFor(() => Math.abs(Number(el.getAttribute('data-progress')) - target) <= 0.07, 1200);
        await mid();
      }
    }
    return { release: async () => { pup(el, to); await sleep(160); } };
  };
  const wf = (el) => ({
    progress: Number(el.getAttribute('data-progress')), now: Number(el.getAttribute('aria-valuenow')),
    vt: el.getAttribute('aria-valuetext'), role: el.getAttribute('role'), tabindex: el.getAttribute('tabindex'),
    playing: el.getAttribute('data-playing'), dragging: el.getAttribute('data-dragging'),
    seekable: el.getAttribute('data-seekable'), kind: el.getAttribute('data-kind'), trackId: el.getAttribute('data-track-id'),
  });
  const cardOf = (el) => el && el.closest('.stem-card, .source-card, .conv-card');
  // preview state: containers may expose data-playing/data-paused + audition-time; fall back to the waveform itself
  // (data-playing / aria-valuetext "0:03 / 0:14") so Voice cards work even if only Waveform carries the state.
  const wfOf = (x) => (x && x.getAttribute && x.hasAttribute('data-progress')) ? x : (x ? x.querySelector('[data-testid=waveform]') : null);
  const cardState = (x) => {
    const card = x && x.getAttribute && x.hasAttribute('data-progress') ? cardOf(x) : x;
    const w = wfOf(x);
    const cp = card ? card.getAttribute('data-playing') : null;
    const wp = w ? w.getAttribute('data-playing') : null;
    return { playing: cp != null ? cp : wp, paused: card ? card.getAttribute('data-paused') : null, cls: card ? String(card.className || '').slice(0, 50) : '' };
  };
  const cardTime = (x) => {
    const card = x && x.getAttribute && x.hasAttribute('data-progress') ? cardOf(x) : x;
    const w = wfOf(x);
    const t = card ? (card.querySelector('[data-testid=audition-time]') || {}).innerText : '';
    if (t && norm(t)) return norm(t);
    return w ? norm(w.getAttribute('aria-valuetext') || '') : '';
  };
  const playBtn = (card) => card ? $$('button', card).find((b) => /^试听/.test(norm(b.getAttribute('aria-label') || '')) || /^试听/.test(norm(b.innerText))) : null;
  const pauseBtn = (card) => card ? $$('button', card).find((b) => /^暂停/.test(norm(b.getAttribute('aria-label') || '')) || /^暂停/.test(norm(b.innerText)) || /^停止/.test(norm(b.getAttribute('aria-label') || ''))) : null;
  const tr = () => $('[data-testid=transport]');
  const trPlaying = () => { const t = tr(); return t ? t.getAttribute('data-playing') : null; };
  const trTime = () => norm(($('[data-testid=transport-time]') || {}).innerText || '');
  const trProg = () => $('[data-testid=transport-progress]');

  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st0 = await api.get_state();
  const proj = (st0.projects || []).find((p) => !p.ephemeral && (p.stems || []).some((s) => s.kind === 'converted'));
  add('retained real project found (instrumental+vocals+converted)', !!proj, JSON.stringify((st0.projects || []).map((p) => [p.id, p.ephemeral, (p.stems || []).map((s) => s.kind)])));
  if (!proj) return { checks, errors, shots, shots_expected: expectedShots, artifacts };
  const pid = proj.id;
  artifacts.project_id = pid;

  // ============================================================ A. project voice: subtabs + actionbar + preset toast
  STEP('voice');
  add('project-voice navigated', await goto(`#/projects/${pid}?stage=voice`, ['模型'], 1500));
  const tabsVoice = $$('[role=tab][data-testid^=subtab-]');
  add('voice: 3 subtabs present (转换/模型库/转换结果)', tabsVoice.length === 3 && ['subtab-voice-convert', 'subtab-voice-models', 'subtab-voice-results'].every((t) => !!$(`[data-testid=${t}]`)), JSON.stringify(tabsVoice.map((t) => t.getAttribute('data-testid'))));
  const ab = $('[data-testid=actionbar]');
  const abRect = () => { const r = ab ? ab.getBoundingClientRect() : null; return r ? { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), ih: window.innerHeight } : null; };
  const ab0 = abRect();
  add('voice: actionbar fixed at viewport bottom, 68px-class height (62-74, bottom==innerHeight)', !!ab0 && ab0.bottom === window.innerHeight && ab0.h >= 62 && ab0.h <= 74, JSON.stringify(ab0));
  const prim0 = $('[data-testid=action-primary]');
  const prim0r = prim0 ? prim0.getBoundingClientRect() : null;
  add('voice: action-primary present (转换为所选音色) & height 40-44px (42px spec)', !!prim0 && /转换为/.test(norm(prim0.innerText)) && !!prim0r && prim0r.height >= 39.5 && prim0r.height <= 44.5, JSON.stringify({ text: prim0 ? norm(prim0.innerText) : null, h: prim0r ? Math.round(prim0r.height) : null }));
  const sum0 = $('[data-testid=actionbar-summary]');
  const sum0i = sum0 ? (() => { const sr = sum0.getBoundingClientRect(); const rows = [...sum0.querySelectorAll('.ab-row')]; const realRows = rows.filter((r) => getComputedStyle(r).display !== 'contents' && visible(r)).length; const chips = [...sum0.querySelectorAll('.ab-chip')].filter(visible); const chipsOver = chips.filter((c) => { const r = c.getBoundingClientRect(); return r.right > sr.right + 2 || r.bottom > sr.bottom + 2; }).length; const texts = [...sum0.querySelectorAll('.ab-text')].filter(visible); const textAll = norm(sum0.innerText); const oldExtra = /(参数|输出|预设|修复|F0|保存间隔|模型库|已选源|结果 \d|保存位置|保存 项目|保存 工作区)/.test(textAll); return { h: Math.round(sr.height), realRows, row2testid: !!sum0.querySelector('[data-testid=actionbar-summary-2]'), chips: chips.length, chipsOver, texts: texts.length, textAll, oldExtra, clipped: sum0.scrollHeight > sum0.clientHeight + 2, text: textAll.slice(0, 100) }; })() : null;
  add('voice: actionbar summary slim SINGLE row: .ab-text<=3 (源/音色/去电音·清晰人声), <=1 warn chip, no legacy secondary text, not clipped/overflowing', !!sum0i && sum0i.realRows === 0 && sum0i.texts >= 1 && sum0i.texts <= 3 && sum0i.chipsOver === 0 && !sum0i.oldExtra && !sum0i.clipped && sum0i.h >= 18 && sum0i.h <= 44 && sum0i.h <= ab0.h - 14, JSON.stringify(sum0i));
  add('voice: actionbar has summary (source/model/checkpoint/de-electric/clarity)', !!$('[data-testid=actionbar-summary]') && /test01|去电音|源|模型|清晰人声/.test(norm($('[data-testid=actionbar-summary]').innerText)), $('[data-testid=actionbar-summary]') ? norm($('[data-testid=actionbar-summary]').innerText).slice(0, 120) : 'missing');
  add('voice: default subtab = 转换 (aria-selected=true, only convert panel rendered)', $('[data-testid=subtab-voice-convert]').getAttribute('aria-selected') === 'true' && !!$('[data-testid=subtab-panel-convert]') && !$('[data-testid=subtab-panel-models]') && !$('[data-testid=subtab-panel-results]'), JSON.stringify({ sel: $('[data-testid=subtab-voice-convert]').getAttribute('aria-selected'), panels: $$('[data-testid^=subtab-panel-]').map((p) => p.getAttribute('data-testid')) }));
  // models tab: only models panel; switch back: actionbar fixed continuous
  $('[data-testid=subtab-voice-models]').click(); await sleep(750);
  add('voice: switching to 模型库 shows only models panel (ModelLibrary visible)', $('[data-testid=subtab-voice-models]').getAttribute('aria-selected') === 'true' && !!$('[data-testid=subtab-panel-models]') && !$('[data-testid=subtab-panel-convert]') && /模型与保存点/.test(mainText()) && /test01/.test(mainText()), JSON.stringify($$('[data-testid^=subtab-panel-]').map((p) => p.getAttribute('data-testid'))));
  add('voice: actionbar rect unchanged after tab switch', JSON.stringify(abRect()) === JSON.stringify(ab0), JSON.stringify({ before: ab0, after: abRect() }));
  $('[data-testid=subtab-voice-convert]').click(); await sleep(700);
  // Toast must not overlap actionbar (trigger preset toast)
  const pbtn = btnByText('自然（少电音）');
  if (pbtn) { try { pbtn.scrollIntoView({ block: 'center' }); } catch (_) {} pbtn.click(); }
  const toast = await waitFor(() => { const t = $$('.toast').filter(visible).pop(); return t && norm(t.innerText).length > 4 ? t : null; }, 4000);
  await sleep(350);
  const toastInfo = toast ? (() => { const r = toast.getBoundingClientRect(); const host = toast.closest('.toast-host'); const hr = host ? host.getBoundingClientRect() : null; return { toastBottom: Math.round(r.bottom), actionbarTop: Math.round(ab.getBoundingClientRect().top), hostBottom: hr ? Math.round(hr.bottom) : null, text: norm(toast.innerText).slice(0, 40) }; })() : null;
  add('voice: Toast does not overlap bottom actionbar (toast.bottom <= actionbar.top)', !!toastInfo && toastInfo.toastBottom <= toastInfo.actionbarTop - 2, JSON.stringify(toastInfo));
  // 24-subtabs-actionbar: voice convert tab with subtabs + bottom actionbar + summary
  await sleep(900);
  await shot('24-subtabs-actionbar');

  STEP('voice-source');
  // ============================================================ B. Voice source-card waveform drag
  const srcWf = await waitFor(() => { const c = $$('.source-card').filter(visible).find((x) => x.querySelector('[data-testid=waveform]')); return c ? c.querySelector('[data-testid=waveform]') : null; }, 10000);
  add('voice: source waveform found with slider/aria/data attributes', !!srcWf && srcWf.getAttribute('role') === 'slider' && srcWf.getAttribute('tabindex') === '0' && srcWf.hasAttribute('aria-valuenow') && !!srcWf.getAttribute('aria-valuetext') && !!srcWf.getAttribute('data-progress') && srcWf.getAttribute('data-kind'), srcWf ? JSON.stringify(wf(srcWf)) : 'not found');
  if (srcWf) {
    const card = cardOf(srcWf);
    const pb = playBtn(card);
    add('voice: source play button (aria-label 试听 …) present', !!pb, pb ? norm(pb.getAttribute('aria-label') || pb.innerText) : 'no play button');
    if (pb) pb.click();
    const playing0 = await waitFor(() => cardState(srcWf).playing === 'true', 6000);
    add('voice: source preview playing (data-playing=true, pause button shown)', !!playing0 && !!pauseBtn(card), JSON.stringify({ card: cardState(card), time: cardTime(card) }));
    await sleep(800);
    const before = { wf: wf(srcWf), time: cardTime(srcWf) };
    let mid = null;
    const d = await dragWave(srcWf, 0.12, 0.72, async () => { mid = { wf: wf(srcWf), card: cardState(srcWf), time: cardTime(srcWf) }; });
    add('voice drag: during move pointer follows to mid target 0.36 (data-dragging=true, progress≈0.36, time updates)', !!mid && mid.wf.dragging === 'true' && Math.abs(mid.wf.progress - 0.36) <= 0.07 && mid.time !== before.time, JSON.stringify({ mid, before: before.time }));
    add('voice drag: preview paused while dragging (data-playing=false)', !!mid && mid.card.playing === 'false', JSON.stringify(mid && mid.card));
    await d.release();
    const resumed = await waitFor(() => cardState(srcWf).playing === 'true', 6000);
    await sleep(900);
    const after = { wf: wf(srcWf), card: cardState(srcWf), time: cardTime(srcWf) };
    add('voice drag: release resumes playback from drop point (playing=true, progress ≥0.7 and advancing)', !!resumed && after.wf.playing === 'true' && after.wf.progress >= 0.68 && after.wf.progress !== mid.wf.progress, JSON.stringify(after));
    artifacts.drags.voice_source = { before, mid, after };
    if (pauseBtn(card)) { pauseBtn(card).click(); await sleep(350); }
    // keyboard + aria on waveform (paused): focus → Home / ArrowRight / End
    srcWf.focus(); await sleep(120);
    const kbd = async (key, code) => { srcWf.dispatchEvent(new KeyboardEvent('keydown', { key, code, bubbles: true, cancelable: true })); await sleep(280); return wf(srcWf); };
    const kHome = await kbd('Home', 'Home');
    const kRight = await kbd('ArrowRight', 'ArrowRight');
    const kEnd = await kbd('End', 'End');
    add('voice waveform keyboard: Home→~0, ArrowRight→increases, End→~1 (aria-valuenow updates)', kHome.progress <= 0.06 && kRight.progress > kHome.progress && kEnd.progress >= 0.94 && String(kEnd.now) !== '', JSON.stringify({ home: kHome.progress, right: kRight.progress, end: kEnd.progress, aria: kEnd.now, vt: kEnd.vt }));
    artifacts.drags.voice_keyboard = { home: kHome.progress, right: kRight.progress, end: kEnd.progress };
  } else {
    add('voice: source waveform found', false, 'no waveform in .source-card');
  }

  STEP('voice-conv');
  // ============================================================ C. Voice converted track (results subtab) drag
  $('[data-testid=subtab-voice-results]').click(); await sleep(900);
  const convWf = await waitFor(() => { const c = $$('.conv-card, .result-card').filter(visible).map((x) => x.querySelector('[data-testid=waveform]')).find(Boolean); return c || null; }, 8000);
  add('voice result tab: converted track waveform present (data-kind=converted or track)', !!convWf, convWf ? JSON.stringify(wf(convWf)) : 'no conv waveform');
  if (convWf) {
    const card = cardOf(convWf) || convWf.closest('.conv-card, .result-card');
    const pb = playBtn(card);
    if (pb) { pb.click(); await waitFor(() => cardState(convWf).playing === 'true', 6000); await sleep(600); }
    const before = wf(convWf);
    let mid = null;
    const d = await dragWave(convWf, 0.15, 0.62, async () => { mid = { wf: wf(convWf), card: cardState(convWf) }; });
    add('voice converted drag: pointer follows to mid target 0.338 (dragging=true)', !!mid && mid.wf.dragging === 'true' && Math.abs(mid.wf.progress - 0.338) <= 0.07, JSON.stringify(mid));
    await d.release();
    const resumed = await waitFor(() => cardState(convWf).playing === 'true', 6000);
    await sleep(800);
    const after = { wf: wf(convWf), card: cardState(convWf) };
    add('voice converted drag: release plays from drop point (progress ≥0.6, playing)', !!resumed && after.wf.progress >= 0.58, JSON.stringify({ before, mid: mid && mid.wf, after }));
    artifacts.drags.voice_converted = { before, mid: mid && mid.wf, after: after.wf };
    if (card) { const pz = pauseBtn(card); if (pz) { pz.click(); await sleep(300); } }
  }

  STEP('shot25');
  // 25-voice-subtabs: results subtab active with subtab bar + actionbar summary
  await sleep(700);
  await shot('25-voice-subtabs');

  STEP('separate');
  // ============================================================ D. StemCard drag (project separate stage)
  add('project-separate navigated', await goto(`#/projects/${pid}?stage=separate`, ['分离'], 1600));
  await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000);
  await waitFor(() => $$('.stem-card [data-testid=waveform]').length >= 2, 8000);
  const stemCards = $$('.stem-card').filter(visible);
  const stemWf = stemCards.map((c) => c.querySelector('[data-testid=waveform]')).filter(Boolean)[0];
  add('separate: stem cards with waveform (>=2) + subtabs 分离设置/分离结果', stemCards.length >= 2 && !!$('[data-testid=subtab-separate-settings]') && !!$('[data-testid=subtab-separate-results]'), JSON.stringify({ cards: stemCards.length, tabs: $$('[role=tab][data-testid^=subtab-]').map((t) => t.getAttribute('data-testid')) }));
  if (stemWf) {
    const card = cardOf(stemWf);
    let pb = playBtn(card);
    if (!pb) pb = $$('button', card).find((b) => /试听|播放/.test(norm(b.getAttribute('aria-label') || b.innerText)));
    if (pb) { pb.click(); await waitFor(() => cardState(stemWf).playing === 'true', 6000); }
    await sleep(600);
    const before = { wf: wf(stemWf), time: cardTime(stemWf) };
    let midShot = false;
    const d = await dragWave(stemWf, 0.2, 0.68, async () => {
      const m = { wf: wf(stemWf), card: cardState(stemWf), time: cardTime(stemWf) };
      artifacts.drags.stem_mid = m;
      if (!midShot) { midShot = true; await shot('23-waveform-drag'); }
    });
    const m = artifacts.drags.stem_mid || {};
    add('stemcard drag: pointer follows to mid target 0.392 (dragging=true, time display follows, paused during drag)', m.wf && m.wf.dragging === 'true' && Math.abs(m.wf.progress - 0.392) <= 0.07 && m.card && m.card.playing === 'false' && m.time !== before.time, JSON.stringify({ mid: m, before: before.time }));
    await d.release();
    const resumed = await waitFor(() => cardState(stemWf).playing === 'true', 6000);
    await sleep(850);
    const after = { wf: wf(stemWf), card: cardState(stemWf), time: cardTime(stemWf) };
    add('stemcard drag: release plays from drop point (playing=true, progress ≥0.65)', !!resumed && after.wf.progress >= 0.64 && after.card.playing === 'true', JSON.stringify(after));
    artifacts.drags.stem = { before, mid: m, after };
    const pz = pauseBtn(card); if (pz) { pz.click(); await sleep(300); }
    // keyboard on stem waveform (final dist): End → pointer stays at the end (no auto-play, no snap-back to 0);
    // Home → pointer at 0 (may start playing from 0; paused again right after the check).
    stemWf.focus(); await sleep(150);
    stemWf.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', code: 'End', bubbles: true, cancelable: true })); await sleep(320);
    const kEnd = wf(stemWf);
    const kEndCard = cardState(stemWf);
    add('stemcard waveform keyboard: End → pointer at end (progress ≥0.9, aria-valuenow≈100) and stays paused', kEnd.progress >= 0.9 && kEnd.now >= 90 && kEndCard.playing === 'false', JSON.stringify({ end: kEnd.progress, now: kEnd.now, vt: kEnd.vt, playing: kEndCard.playing }));
    stemWf.focus(); await sleep(100);
    stemWf.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home', code: 'Home', bubbles: true, cancelable: true })); await sleep(140);
    const kHome = wf(stemWf);
    add('stemcard waveform keyboard: Home → pointer at ~0 (aria updates)', kHome.progress <= 0.1 && kHome.now <= 12, JSON.stringify({ home: kHome.progress, now: kHome.now, vt: kHome.vt, playing: cardState(stemWf).playing }));
    if (cardState(stemWf).playing === 'true') { const pz3 = pauseBtn(card); if (pz3) { pz3.click(); await sleep(260); } }
  }

  STEP('mixer');
  // ============================================================ E. Mixer (final: horizontal track rows + collapsible FX + volumes)
  add('project-mixer navigated', await goto(`#/projects/${pid}?stage=mixer`, ['混音'], 1600));
  await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
  await sleep(1200);
  const rows = $$('[data-testid=channel]').filter(visible);
  const masterRow = $('[data-testid=master-row]');
  const attrs = (el) => el ? { min: el.getAttribute('min'), max: el.getAttribute('max'), step: el.getAttribute('step'), value: el.value, aria: el.getAttribute('aria-label'), type: el.getAttribute('type'), trackId: el.getAttribute('data-track-id') } : null;
  add('mixer: 2 subtabs + actionbar + horizontal rows (channel>=2, master-row separate; master is not a channel)', !!$('[data-testid=subtab-mixer-mix]') && !!$('[data-testid=subtab-mixer-export]') && !!$('[data-testid=actionbar]') && rows.length >= 2 && !!masterRow && !rows.some((r) => r === masterRow), JSON.stringify({ rows: rows.map((r) => norm((r.querySelector('.ch-name') || {}).innerText || '')), master: !!masterRow }));
  const mainRect = $('#app-main').getBoundingClientRect();
  const rowGeom = rows.map((r) => { const b = r.getBoundingClientRect(); return { w: Math.round(b.width), h: Math.round(b.height), top: Math.round(b.top) }; });
  const mg = masterRow ? (() => { const b = masterRow.getBoundingClientRect(); return { w: Math.round(b.width), h: Math.round(b.height), top: Math.round(b.top) }; })() : null;
  add('mixer rows horizontal: each row width >= 70% main content & width > height*3; master-row too', rowGeom.every((g) => g.w >= mainRect.width * 0.7 && g.w > g.h * 3) && !!mg && mg.w >= mainRect.width * 0.7 && mg.w > mg.h * 3, JSON.stringify({ main: Math.round(mainRect.width), rows: rowGeom, master: mg }));
  add('mixer rows stacked vertically (no side-by-side rows) & no horizontal scroll', rowGeom.every((g, i) => i === 0 || g.top > rowGeom[i - 1].top + 20) && (!!mg ? mg.top < rowGeom[0].top : true) && $$('[data-testid=master-row]').length === 1 && document.documentElement.scrollWidth <= innerWidth + 1, JSON.stringify({ tops: [...rowGeom.map((g) => g.top), mg && mg.top], sw: document.documentElement.scrollWidth, iw: innerWidth }));
  add('mixer: actionbar 68px-class (62-74, bottom==innerHeight) + action-primary 40-44px on mixer page', (() => { const a = $('[data-testid=actionbar]'); const p = $('[data-testid=action-primary]'); if (!a || !p) return false; const ar = a.getBoundingClientRect(), pr = p.getBoundingClientRect(); return ar.height >= 62 && ar.height <= 74 && ar.bottom === innerHeight && pr.height >= 39.5 && pr.height <= 44.5; })(), JSON.stringify({ ab: abRect(), prim: $('[data-testid=action-primary]') ? Math.round($('[data-testid=action-primary]').getBoundingClientRect().height) : null }));
  const toneCh = rows.find((c) => /test01|Naiteiy|声音|音色/.test(norm((c.querySelector('.ch-name') || {}).innerText || ''))) || rows[rows.length - 1];
  const chName = norm((toneCh.querySelector('.ch-name') || {}).innerText || '');
  const lw0 = toneCh.querySelector('.tr-left') ? Math.round(toneCh.querySelector('.tr-left').getBoundingClientRect().width) : null;
  const wf0 = toneCh.querySelector('[data-testid=waveform]') ? Math.round(toneCh.querySelector('[data-testid=waveform]').getBoundingClientRect().width) : null;
  add('mixer row columns (compact left): left control column 185-215px (192-197 spec) + waveform >= 920px @1440 (≈941)', lw0 != null && lw0 >= 185 && lw0 <= 215 && wf0 != null && wf0 >= 920 && wf0 <= 960, JSON.stringify({ leftW: lw0, wfW: wf0 }));
  add('mixer: converted row title = 音色名 test01 (no →); rows include 伴奏/人声/test01', /test01/.test(chName) && rows.some((r) => /伴奏/.test(norm((r.querySelector('.ch-name') || {}).innerText || ''))), JSON.stringify({ chName, names: rows.map((r) => norm((r.querySelector('.ch-name') || {}).innerText || '')) }));
  const fxBtn = toneCh.querySelector('[data-testid=mixer-fx-toggle]');
  add('mixer default: FX collapsed — no mixer-fx-panel/tone sliders; EQ button present but EQ panel not rendered (no mixer-eq-panel/overlay/band-0/preset/reset); toggles aria-expanded=false', !!fxBtn && fxBtn.getAttribute('aria-expanded') === 'false' && !$('[data-testid=mixer-fx-panel]') && !$('[data-testid=mixer-tone-brightness]') && !$('[data-testid=mixer-tone-wet]') && !$('[data-testid=mixer-pan]') && !!toneCh.querySelector('[data-testid=mixer-eq-toggle]') && toneCh.querySelector('[data-testid=mixer-eq-toggle]').getAttribute('aria-expanded') === 'false' && !$('[data-testid=mixer-eq-panel]') && !$('[data-testid=mixer-eq-overlay]') && !$('[data-testid=mixer-eq-band-0]') && !$('[data-testid=mixer-eq-preset]') && !$('[data-testid=mixer-eq-reset]') && !$('[data-testid=mixer-eq-close]'), JSON.stringify({ toggle: !!fxBtn, expanded: fxBtn && fxBtn.getAttribute('aria-expanded'), panels: $$('[data-testid=mixer-fx-panel]').length, br: $$('[data-testid=mixer-tone-brightness]').length, wet: $$('[data-testid=mixer-tone-wet]').length, pan: $$('[data-testid=mixer-pan]').length }));
  const vol = toneCh.querySelector('[data-testid=mixer-volume]'); const volV = toneCh.querySelector('[data-testid=mixer-volume-value]');
  const mvol = masterRow ? masterRow.querySelector('[data-testid=master-volume]') : null;
  add('mixer volumes: per-row 响度 mixer-volume (min -24 max 24 step 0.5 default 0 centered, aria 响度) + value; Master master-volume -24..24; Master row has no fx-toggle', attrs(vol) && attrs(vol).min === '-24' && attrs(vol).max === '24' && attrs(vol).step === '0.5' && Number(attrs(vol).value) === 0 && /响度/.test(attrs(vol).aria || '') && !!volV && /0(\.0)?\s*dB/.test(norm(volV.innerText)) && !!mvol && attrs(mvol).min === '-24' && attrs(mvol).max === '24' && Number(attrs(mvol).value) === 0 && !!masterRow && !masterRow.querySelector('[data-testid=mixer-fx-toggle]'), JSON.stringify({ vol: attrs(vol), volV: volV && norm(volV.innerText), mvol: attrs(mvol), masterHasToggle: !!(masterRow && masterRow.querySelector('[data-testid=mixer-fx-toggle]')) }));
  const reset0 = toneCh.querySelector('[data-testid=channel-reset]');
  add('mixer: per-row 重置 (channel-reset) present; default state disabled', !!reset0 && reset0.disabled === true, reset0 ? 'disabled=' + reset0.disabled : 'missing');
  try { const m = $('#app-main'); if (m) { m.style.scrollBehavior = 'auto'; m.scrollTop = 0; } window.scrollTo(0, 0); } catch (_) {}
  await sleep(900);
  await shot('06-project-mixer');

  let br, wt, pn, brV, wtV, pnV;
  const q = () => { br = $('[data-testid=mixer-tone-brightness]'); wt = $('[data-testid=mixer-tone-wet]'); pn = $('[data-testid=mixer-pan]'); brV = $('[data-testid=mixer-tone-brightness-value]'); wtV = $('[data-testid=mixer-tone-wet-value]'); pnV = $('[data-testid=mixer-pan-value]'); };
  if (fxBtn) fxBtn.click();
  await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000);
  await sleep(700); q();
  add('mixer FX open: mixer-fx-panel + pan(-1..1 step .05)/brightness(-12..12 step .5)/wet(0..100 step 1), defaults 0, aria labels', !!$('[data-testid=mixer-fx-panel]') && !!br && !!wt && !!pn && attrs(br).min === '-12' && attrs(br).max === '12' && attrs(br).step === '0.5' && Number(attrs(br).value) === 0 && attrs(wt).min === '0' && attrs(wt).max === '100' && attrs(wt).step === '1' && Number(attrs(wt).value) === 0 && attrs(pn).min === '-1' && attrs(pn).max === '1' && attrs(pn).step === '0.05' && Number(attrs(pn).value) === 0 && /透亮度/.test(attrs(br).aria || '') && /干湿度/.test(attrs(wt).aria || '') && /声像/.test(attrs(pn).aria || '') && !$('[data-testid=mixer-eq-band-0]') && !$('[data-testid=mixer-eq-preset]') && !/低音\s*120|中音\s*1\s*kHz|高音\s*8\s*kHz|高级 EQ/.test(norm(($('[data-testid=mixer-fx-panel]') || {}).innerText || '')), JSON.stringify({ br: attrs(br), wt: attrs(wt), pn: attrs(pn), brV: brV && norm(brV.innerText), wtV: wtV && norm(wtV.innerText), pnV: pnV && norm(pnV.innerText) }));
  add('mixer FX open: toggle aria-expanded=true; displays 0.0 dB / 0% / 居中', !!fxBtn && fxBtn.getAttribute('aria-expanded') === 'true' && !!brV && /0(\.0)?\s*dB/.test(norm(brV.innerText)) && !!wtV && /^0\s*%$/.test(norm(wtV.innerText)) && !!pnV && /居中/.test(norm(pnV.innerText)), JSON.stringify({ expanded: fxBtn && fxBtn.getAttribute('aria-expanded'), brV: brV && norm(brV.innerText), wtV: wtV && norm(wtV.innerText), pnV: pnV && norm(pnV.innerText) }));
  const otherCh = rows.find((r) => r !== toneCh);
  const otherFx = otherCh ? otherCh.querySelector('[data-testid=mixer-fx-toggle]') : null;
  let singleOpen = false, panelsAfterOther = null, otherId = otherCh ? otherCh.getAttribute('data-track-id') : null;
  if (otherFx) { otherFx.click(); await sleep(800); panelsAfterOther = $$('[data-testid=mixer-fx-panel]'); singleOpen = panelsAfterOther.length === 1 && !!otherId && panelsAfterOther[0].getAttribute('id') === `fx-panel-${otherId}`; }
  add('mixer FX: only one panel open at a time (opening another row closes previous; panel id=fx-panel-<track-id>)', !!otherFx && singleOpen, JSON.stringify({ count: panelsAfterOther ? panelsAfterOther.length : -1, ids: panelsAfterOther ? panelsAfterOther.map((p) => p.getAttribute('id')) : [], otherId }));
  if (fxBtn) { fxBtn.click(); await sleep(800); }
  q();
  add('mixer FX: reopening converted row restores its panel (one panel, toggle aria-expanded=true)', !!$('[data-testid=mixer-fx-panel]') && $$('[data-testid=mixer-fx-panel]').length === 1 && !!br && !!fxBtn && fxBtn.getAttribute('aria-expanded') === 'true', JSON.stringify({ panels: $$('[data-testid=mixer-fx-panel]').map((p) => p.getAttribute('id')), expanded: fxBtn && fxBtn.getAttribute('aria-expanded') }));

  const tplay = $('[data-testid=transport-play]');
  add('mixer transport: play/stop/time/progress present (bottom bar row1)', !!tplay && !!$('[data-testid=transport-stop]') && !!$('[data-testid=transport-time]') && !!trProg() && trProg().getAttribute('role') === 'slider', JSON.stringify({ play: !!tplay, stop: !!$('[data-testid=transport-stop]'), time: trTime(), prog: trProg() ? { role: trProg().getAttribute('role'), now: trProg().getAttribute('aria-valuenow'), p: trProg().getAttribute('data-progress') } : null }));
  if (tplay) tplay.click();
  const tp0 = await waitFor(() => trPlaying() === 'true', 6000);
  await sleep(800);
  const setRange = (el, v) => { const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
  setRange(br, 6); setRange(wt, 50); setRange(pn, -0.3); await sleep(750);
  const live = { br: br.value, wt: wt.value, pn: pn.value, brText: brV && norm(brV.innerText), wtText: wtV && norm(wtV.innerText), pnText: pnV && norm(pnV.innerText), playing: trPlaying(), time: trTime() };
  add('mixer live: set brightness +6 dB / wet 50% / pan -0.3 during playback → displays +6.0 dB / 50% / 左 30%, playback not interrupted', !!tp0 && Number(live.br) === 6 && Number(live.wt) === 50 && Number(live.pn) === -0.3 && /\+6(\.0)?\s*dB/.test(live.brText || '') && /50\s*%/.test(live.wtText || '') && /左\s?30\s*%?/.test(live.pnText || '') && live.playing === 'true', JSON.stringify(live));
  const t1 = { playing: trPlaying(), time: trTime(), p: Number(trProg().getAttribute('data-progress')) };
  add('mixer transport: playing (data-playing=true, time/progress advance)', t1.playing === 'true' && t1.p > 0.01, JSON.stringify(t1));
  const fxInfo = fxBtn ? { text: norm(fxBtn.innerText), aria: fxBtn.getAttribute('aria-label'), title: fxBtn.getAttribute('title'), hasFx: fxBtn.classList.contains('has-fx'), dot: !!fxBtn.querySelector('.fx-dot') } : null;
  const fxMeta = ((fxInfo && fxInfo.aria) || '') + ' ' + ((fxInfo && fxInfo.title) || '');
  add('mixer FX toggle (compact): shows 特效+caret only (no inline summary, text<=14 chars), has-fx + fx-dot; aria/title carry 声像 左 30% / 透亮 +6.0 dB / 干湿 50%', !!fxInfo && /特效/.test(fxInfo.text) && fxInfo.text.length <= 14 && fxInfo.hasFx && fxInfo.dot && /声像/.test(fxMeta) && /左\s?30/.test(fxMeta) && /透亮\s*\+6\.0\s*dB/.test(fxMeta) && /干湿\s*50%/.test(fxMeta), JSON.stringify(fxInfo));

  const chWf = toneCh.querySelector('[data-testid=waveform]');
  add('mixer channel row: waveform with data-track-id/data-playing + seekable (horizontal right column)', !!chWf && !!chWf.getAttribute('data-track-id') && chWf.getAttribute('data-playing') !== null && chWf.getAttribute('data-seekable') === 'true', chWf ? JSON.stringify(wf(chWf)) : 'no channel waveform');
  let chMid = null;
  if (chWf) {
    const d = await dragWave(chWf, 0.15, 0.72, async () => { chMid = { wf: wf(chWf), playing: trPlaying(), time: trTime(), chPlaying: chWf.getAttribute('data-playing') }; });
    add('mixer channel drag while playing: drag does NOT stop playback (transport/channel data-playing stays true), pointer follows to mid 0.378', !!chMid && chMid.playing === 'true' && chMid.wf.dragging === 'true' && Math.abs(chMid.wf.progress - 0.378) <= 0.07, JSON.stringify(chMid));
    await d.release(); await sleep(700);
    const after = { wf: wf(chWf), playing: trPlaying(), time: trTime() };
    add('mixer channel drag: after release keeps playing from new position (progress ≥0.70, transport time consistent)', after.playing === 'true' && after.wf.progress >= 0.68, JSON.stringify(after));
    artifacts.drags.mixer_channel = { mid: chMid, after };
    if (tplay) tplay.click();
    await waitFor(() => trPlaying() === 'false', 4000);
    await sleep(300);
    let pMid = null;
    const d2 = await dragWave(chWf, 0.8, 0.32, async () => { pMid = { wf: wf(chWf), playing: trPlaying(), time: trTime() }; });
    await d2.release(); await sleep(500);
    const pAfter = { wf: wf(chWf), playing: trPlaying(), time: trTime() };
    add('mixer channel drag while paused: pointer follows to mid 0.608, release at 0.32, remains paused (no restart)', !!pMid && pMid.playing === 'false' && pMid.wf.dragging === 'true' && Math.abs(pMid.wf.progress - 0.608) <= 0.07 && pAfter.playing === 'false' && Math.abs(pAfter.wf.progress - 0.32) <= 0.06, JSON.stringify({ mid: pMid, after: pAfter }));
    artifacts.drags.mixer_paused = { mid: pMid, after: pAfter };
  }
  const tpEl = trProg();
  const pdownTr = (frac) => { const r = tpEl.getBoundingClientRect(); const x = r.left + r.width * frac, y = r.top + r.height / 2; tpEl.dispatchEvent(new PointerEvent('pointerdown', { ...PTR, clientX: x, clientY: y, button: 0, buttons: 1 })); };
  const pmoveTr = (frac) => { const r = tpEl.getBoundingClientRect(); const x = r.left + r.width * frac, y = r.top + r.height / 2; tpEl.dispatchEvent(new PointerEvent('pointermove', { ...PTR, clientX: x, clientY: y, button: -1, buttons: 1 })); };
  const pupTr = (frac) => { const r = tpEl.getBoundingClientRect(); const x = r.left + r.width * frac, y = r.top + r.height / 2; tpEl.dispatchEvent(new PointerEvent('pointerup', { ...PTR, clientX: x, clientY: y, button: 0, buttons: 0 })); };
  if (tplay) tplay.click();
  await waitFor(() => trPlaying() === 'true', 5000);
  await sleep(450);
  pdownTr(0.15); await sleep(80);
  for (let i = 1; i <= 4; i++) { pmoveTr(0.15 + 0.5 * i / 4); await sleep(70); }
  const trMid = { playing: trPlaying(), time: trTime(), p: Number(tpEl.getAttribute('data-progress')), dragging: tpEl.getAttribute('data-dragging'), aria: tpEl.getAttribute('aria-valuenow') };
  add('transport drag while playing: dragging=true, pointer follows (~0.65), playing stays true', trMid.playing === 'true' && trMid.dragging === 'true' && trMid.p >= 0.55 && trMid.p <= 0.78, JSON.stringify(trMid));
  pupTr(0.65); await sleep(700);
  const trAfter = { playing: trPlaying(), time: trTime(), p: Number(tpEl.getAttribute('data-progress')) };
  add('transport drag release: continues playing from drop point (progress ≥0.65, time consistent)', trAfter.playing === 'true' && trAfter.p >= 0.64, JSON.stringify(trAfter));
  if (tplay) tplay.click(); await waitFor(() => trPlaying() === 'false', 4000); await sleep(300);
  pdownTr(0.85); await sleep(70); pmoveTr(0.22); await sleep(80); pupTr(0.22); await sleep(500);
  const trPaused = { playing: trPlaying(), p: Number(tpEl.getAttribute('data-progress')), time: trTime() };
  add('transport drag while paused: pointer moves to ~0.22, remains paused after release', trPaused.playing === 'false' && trPaused.p <= 0.28, JSON.stringify(trPaused));
  artifacts.drags.transport = { mid: trMid, after: trAfter, paused: trPaused };
  if (chWf) {
    chWf.focus(); await sleep(120);
    chWf.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', code: 'End', bubbles: true, cancelable: true })); await sleep(300);
    const ckEnd = wf(chWf);
    chWf.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home', code: 'Home', bubbles: true, cancelable: true })); await sleep(300);
    const ckHome = wf(chWf);
    add('mixer channel waveform keyboard (paused): End→~1, Home→~0, stays paused', ckEnd.progress >= 0.9 && ckHome.progress <= 0.08 && trPlaying() === 'false', JSON.stringify({ end: ckEnd.progress, home: ckHome.progress, playing: trPlaying() }));
  }
  tpEl.focus(); await sleep(120);
  tpEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', code: 'End', bubbles: true, cancelable: true })); await sleep(300);
  const tkEnd = { p: Number(tpEl.getAttribute('data-progress')), aria: tpEl.getAttribute('aria-valuenow'), time: trTime() };
  tpEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home', code: 'Home', bubbles: true, cancelable: true })); await sleep(300);
  const tkHome = { p: Number(tpEl.getAttribute('data-progress')), aria: tpEl.getAttribute('aria-valuenow'), time: trTime() };
  add('transport keyboard: End→~1, Home→~0 (aria-valuenow/time updates, stays paused)', tkEnd.p >= 0.92 && tkHome.p <= 0.06 && trPlaying() === 'false', JSON.stringify({ end: tkEnd, home: tkHome }));

  const resetBtn = toneCh.querySelector('[data-testid=channel-reset]');
  add('mixer: reset button enabled after changes', !!resetBtn && resetBtn.disabled === false, resetBtn ? 'disabled=' + resetBtn.disabled : 'missing');
  if (resetBtn) { resetBtn.click(); await sleep(700); }
  q();
  const volAfterReset = toneCh.querySelector('[data-testid=mixer-volume]');
  const resetState = { br: br ? br.value : null, wt: wt ? wt.value : null, pn: pn ? pn.value : null, vol: volAfterReset ? volAfterReset.value : null, brText: brV && norm(brV.innerText), wtText: wtV && norm(wtV.innerText), pnText: pnV && norm(pnV.innerText), resetDisabled: resetBtn ? resetBtn.disabled : null };
  add('mixer reset: volume/pan/brightness/wet all back to 0 (0.0 dB / 0% / 居中); reset disabled again', Number(resetState.br) === 0 && Number(resetState.wt) === 0 && Number(resetState.pn) === 0 && Number(resetState.vol) === 0 && /0(\.0)?\s*dB/.test(resetState.brText || '') && /^0\s*%$/.test(resetState.wtText || '') && /居中/.test(resetState.pnText || '') && resetState.resetDisabled === true, JSON.stringify(resetState));
  setRange(br, 6); setRange(wt, 50); setRange(pn, -0.3); await sleep(500);
  if (tplay) tplay.click();
  await waitFor(() => trPlaying() === 'true', 5000);
  await sleep(1100);
  try { const m = $('#app-main'); if (m) { m.style.scrollBehavior = 'auto'; m.scrollTop = 0; } window.scrollTo(0, 0); } catch (_) {}
  await sleep(500);
  await shot('22-mixer-tone-brightness-wet');
  if (tplay) tplay.click(); await waitFor(() => trPlaying() === 'false', 4000);

  STEP('mixer-export');
  // ---- export from 导出 subtab: payload + backend log + result
  $('[data-testid=subtab-mixer-export]').click(); await sleep(900);
  add('mixer export tab: only export panel shown; export button/primary present', $('[data-testid=subtab-mixer-export]').getAttribute('aria-selected') === 'true' && !!$('[data-testid=subtab-panel-export]') && !$('[data-testid=subtab-panel-mix]') && !!btnByText('导出混音') && !!$('[data-testid=action-primary]'), JSON.stringify({ panels: $$('[data-testid^=subtab-panel-]').map((p) => p.getAttribute('data-testid')), primary: $('[data-testid=action-primary]') ? norm($('[data-testid=action-primary]').innerText) : 'none' }));
  // 24-subtabs-actionbar on mixer export tab overwritten? keep 24 from voice; capture export tab as extra evidence in 22? no.
  const beforeJobs = new Set((await api.jobs(40)).map((j) => j.id));
  const exportBtn = btnByText('导出混音');
  if (exportBtn) { try { exportBtn.scrollIntoView({ block: 'center' }); } catch (_) {} exportBtn.click(); }
  let xjob = null;
  for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'export_mix' && !beforeJobs.has(j.id)); if (s) { xjob = await waitJob(s.id, 180000); break; } await sleep(300); }
  add('mixer export: export_mix job done', !!xjob && xjob.status === 'done', xjob ? String(xjob.error || '') : 'no job');
  const lx = window.__mcLastExport || null;
  const tx = lx && lx.payload && Array.isArray(lx.payload.tracks) ? lx.payload.tracks : [];
  const tTone = tx.find((t) => Number(t.brightness_db) === 6 || Number(t.wet) === 0.5) || null;
  add('export payload (project tracks): converted row brightness_db=6, wet=0.5 (0..1), pan=-0.3, gain_db=0; other rows 0/0/0', !!lx && lx.mode === 'project' && tx.length >= 2 && !!tTone && Number(tTone.brightness_db) === 6 && Number(tTone.wet) === 0.5 && Math.abs(Number(tTone.pan) + 0.3) <= 0.051 && Number(tTone.gain_db) === 0 && Array.isArray(tTone.eq_bands_db) && tTone.eq_bands_db.length === 10 && tTone.eq_bands_db.every((v) => Number(v) === 0) && !('eq_low_db' in tTone) && !('eq_mid_db' in tTone) && !('eq_high_db' in tTone), JSON.stringify({ mode: lx && lx.mode, tracks: tx.map((t) => ({ stem_id: t.stem_id, g: t.gain_db, pan: t.pan, muted: t.muted, b: t.brightness_db, w: t.wet, eq: t.eq_bands_db })) }));
  const xlog = _logArr(xjob).join('\n');
  add('export backend log echoes 透亮度 +6.0 dB，干湿度 50% (and default tracks +0.0 / 0%)', /透亮度\s*\+6\.0\s*dB，干湿度\s*50%/.test(xlog) && /透亮度\s*\+0\.0\s*dB，干湿度\s*0%/.test(xlog), xlog.slice(-500));
  add('export result structure {rel,path,duration} + file exists', !!xjob && xjob.result && ['rel', 'path', 'duration'].every((k) => k in xjob.result) && Number(xjob.result.duration) > 10, JSON.stringify(xjob && xjob.result));
  artifacts.jobs.project_export = { id: xjob && xjob.id, result: xjob && xjob.result, log_tone: (xjob && xjob.log || []).filter((l) => /透亮度|干湿度/.test(l)) };
  artifacts.files.project_mix = xjob && xjob.result;
  artifacts.last_export_project = lx;
  await waitFor(() => /导出完成|已导出|export-result/.test(mainText()), 10000).catch(() => null);
  await sleep(900);

  STEP('tool-mixer');
  // ============================================================ F. Tool mixer (files mode, horizontal rows + collapsible FX)
  // QA v0.2.4: clear any STALE persisted tool-mixer file list (old abs paths to uploads removed by a fresh flow workspace)
  // so this section always starts from an empty list and adds exactly the two dropped fixtures (test isolation only).
  try { window.localStorage.removeItem('mc.v02.toolMixer.files'); } catch (_) {}
  add('tool-mixer navigated', await goto('#/tools/mixer', ['混音'], 1500));
  await sleep(700);
  const dropped = await dropOnDropzone([b64ToFile(REF_B64, REF_NAME, 'audio/wav'), b64ToFile(SONG_B64, SONG_NAME, 'audio/mpeg')]);
  add('tool-mixer: 2 files dropped (added as rows)', !!dropped, 'drop=' + dropped);
  await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 18000);
  await waitFor(() => $$('[data-testid=channel] [data-testid=waveform]').length >= 2, 12000).catch(() => null);
  await sleep(1300);
  const tch = $$('[data-testid=channel]').filter(visible);
  add('tool-mixer: exactly 2 rows from the 2 dropped files (stale persisted session cleared)', tch.length === 2, 'rows=' + tch.length + ' names=' + JSON.stringify($$('.ch-name').map((e) => norm(e.innerText))));
  const tmaster = $('[data-testid=master-row]');
  const tMain = $('#app-main').getBoundingClientRect();
  const tGeom = tch.map((r) => { const b = r.getBoundingClientRect(); return { w: Math.round(b.width), h: Math.round(b.height), top: Math.round(b.top) }; });
  add('tool-mixer: horizontal track rows (>=2, width>=70% main & w>h*3) + separate master-row, stacked; no hscroll', tch.length >= 2 && tGeom.every((g) => g.w >= tMain.width * 0.7 && g.w > g.h * 3) && tGeom.every((g, i) => i === 0 || g.top > tGeom[i - 1].top + 20) && !!tmaster && document.documentElement.scrollWidth <= innerWidth + 1, JSON.stringify({ main: Math.round(tMain.width), rows: tGeom, master: !!tmaster }));
  add('tool-mixer: file titles (v022_*) + default FX collapsed + volumes + 68px actionbar + single-row summary', $$('.ch-name').some((e) => /test01|v022|v02_/.test(norm(e.innerText))) && !$('[data-testid=mixer-fx-panel]') && !$('[data-testid=mixer-tone-brightness]') && !!tch[0].querySelector('[data-testid=mixer-volume]') && !!tmaster.querySelector('[data-testid=master-volume]') && (() => { const a = $('[data-testid=actionbar]'); const sm = $('[data-testid=actionbar-summary]'); if (!a || !sm) return false; const ar = a.getBoundingClientRect(); const realRows = [...sm.querySelectorAll('.ab-row')].filter((r) => getComputedStyle(r).display !== 'contents' && visible(r)).length; return ar.height >= 62 && ar.height <= 74 && ar.bottom === innerHeight && realRows === 0; })(), JSON.stringify({ names: $$('.ch-name').map((e) => norm(e.innerText)), panels: $$('[data-testid=mixer-fx-panel]').length, ab: abRect() }));
  const tlw = tch[0].querySelector('.tr-left') ? Math.round(tch[0].querySelector('.tr-left').getBoundingClientRect().width) : null;
  const twf = tch[0].querySelector('[data-testid=waveform]') ? Math.round(tch[0].querySelector('[data-testid=waveform]').getBoundingClientRect().width) : null;
  add('tool-mixer row columns (compact left): left 185-215px (192-197 spec) + waveform >= 920px @1440 (≈941); fx toggle shows 特效 only (no inline summary)', tlw != null && tlw >= 185 && tlw <= 215 && twf != null && twf >= 920 && twf <= 960 && (() => { const t = tch[0].querySelector('[data-testid=mixer-fx-toggle]'); return !!t && norm(t.innerText).length <= 14 && /特效/.test(norm(t.innerText)); })(), JSON.stringify({ leftW: tlw, wfW: twf, toggle: tch[0].querySelector('[data-testid=mixer-fx-toggle]') ? norm(tch[0].querySelector('[data-testid=mixer-fx-toggle]').innerText) : null }));
  try { const m = $('#app-main'); if (m) { m.style.scrollBehavior = 'auto'; m.scrollTop = 0; } window.scrollTo(0, 0); } catch (_) {}
  await sleep(900);
  await shot('10-tool-mixer');
  const c0 = tch[0];
  const fx0 = c0.querySelector('[data-testid=mixer-fx-toggle]');
  if (fx0) fx0.click();
  await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000);
  await sleep(650);
  const b0 = $('[data-testid=mixer-tone-brightness]'), w0 = $('[data-testid=mixer-tone-wet]'), p0 = $('[data-testid=mixer-pan]');
  if (b0) setRange(b0, -3.5); if (w0) setRange(w0, 25); if (p0) setRange(p0, 0.2);
  await sleep(700);
  add('tool-mixer FX: brightness -3.5 dB / wet 25% / pan 0.2 set (displays -3.5 dB / 25% / 右 20%)', !!b0 && !!w0 && !!p0 && /-3\.5\s*dB/.test(norm(($('[data-testid=mixer-tone-brightness-value]') || {}).innerText || '')) && /25\s*%/.test(norm(($('[data-testid=mixer-tone-wet-value]') || {}).innerText || '')) && /右\s?20\s*%?/.test(norm(($('[data-testid=mixer-pan-value]') || {}).innerText || '')), JSON.stringify({ b: ($('[data-testid=mixer-tone-brightness-value]') || {}).innerText, w: ($('[data-testid=mixer-tone-wet-value]') || {}).innerText, p: ($('[data-testid=mixer-pan-value]') || {}).innerText }));
  $('[data-testid=subtab-mixer-export]').click(); await sleep(1000);
  const beforeJobs2 = new Set((await api.jobs(40)).map((j) => j.id));
  const eb2 = await waitFor(() => { const b = btnByText('导出混音'); return b && visible(b) && !b.disabled ? b : null; }, 6000);
  add('tool-mixer: export button visible in export tab', !!eb2, eb2 ? norm(eb2.innerText) : 'missing');
  if (eb2) { try { eb2.scrollIntoView({ block: 'center' }); } catch (_) {} eb2.click(); }
  let fj = null;
  for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s2 = l.find((j) => j.task === 'export_mix' && !beforeJobs2.has(j.id)); if (s2) { fj = await waitJob(s2.id, 180000); break; } await sleep(300); }
  add('tool-mixer export (files mode): job done', !!fj && fj.status === 'done', fj ? String(fj.error || '') : 'no job');
  const lf = window.__mcLastExport || null;
  const ff = lf && lf.payload && Array.isArray(lf.payload.files) ? lf.payload.files : [];
  const fTone = ff.find((f) => Number(f.brightness_db) === -3.5 || Number(f.wet) === 0.25) || null;
  add('tool-mixer export payload (files): brightness_db=-3.5, wet=0.25 (0..1), pan≈0.2; path under workspace', !!lf && lf.mode === 'files' && ff.length >= 2 && !!fTone && Number(fTone.brightness_db) === -3.5 && Number(fTone.wet) === 0.25 && Math.abs(Number(fTone.pan) - 0.2) <= 0.051, JSON.stringify({ mode: lf && lf.mode, files: ff.map((f) => ({ p: String(f.path || '').split('/').pop(), g: f.gain_db, pan: f.pan, b: f.brightness_db, w: f.wet })) }));
  const flog = _logArr(fj).join('\n');
  add('tool-mixer backend log echoes 透亮度 -3.5 dB，干湿度 25%', /透亮度\s*-3\.5\s*dB，干湿度\s*25%/.test(flog), flog.slice(-400));
  artifacts.jobs.files_export = { id: fj && fj.id, result: fj && fj.result, log_tone: _logArr(fj).filter((l) => /透亮度|干湿度/.test(l)) };
  artifacts.files.tool_mix = fj && fj.result;
  artifacts.last_export_files = lf;

  STEP('tool-voice-16');
  // 16-tool-voice-result re-shoot: tool voice results subtab (persisted tool session) — if results exist
  add('tool-voice navigated', await goto('#/tools/voice', ['模型'], 1400));
  await sleep(500);
  const rtab = $('[data-testid=subtab-voice-results]');
  if (rtab) {
    rtab.click(); await sleep(1100);
    const rcText = mainText();
    const hasPersisted = /test01/.test(rcText) && /去电音/.test(rcText) && /清晰人声/.test(rcText);
    add('tool-voice results subtab rendered: ' + (hasPersisted ? 'persisted tool result (音色名 test01 + 去电音 status)' : 'empty state (no persisted tool result in this userData)'),
        /转换结果/.test(rcText) && (hasPersisted || /暂无|还没有|尚未|无转换|空|上传|转换新文件/.test(rcText)), rcText.slice(0, 160));
    await shot('16-tool-voice-result');
  }
  else { add('tool-voice results subtab present', false, 'no subtab-voice-results'); }

  add('no renderer JS errors during v0.2.2 interaction run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
  } catch (e) {
    return { checks, errors, shots, shots_expected: expectedShots, artifacts, step: window.__qaStep || null, fatal: String((e && e.stack) || e) };
  }
})()
