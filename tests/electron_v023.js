//__COMMON__
// v0.2.3 acceptance (LOCAL candidate; unpublished) on the retained real workspace, visible window 1440x920 + 1280x800:
// 1) project progress merged: no .pd-tabs; single clickable top progress (stage-step-import|separate|voice|mixer,
//    .step-line, done/current, counts 条音轨/条转换轨/待导出|已导出); clicking switches stage; 1440/1280 single row.
// 2) mixer (v0.2.3b; v0.2.5 range): Master row ABOVE track rows (single master-row; top < first channel; master-volume -24..24/0.5 default 0 centered);
//    per-track 「EQ」 button (mixer-eq-toggle; default NO panel) -> 10-band graphic EQ dialog (mixer-eq-panel/overlay,
//    mixer-eq-band-0..9 ±12 step 0.5, 32..16k; preset 「清晰去闷」 = [0,0,-1,-2,-1.5,-0.5,1,3,2.5,2] + brightness +1.5
//    + wet 12%; mixer-eq-reset only EQ; mixer-eq-close/完成; Esc/overlay/toggle/switch-track/FX/tab close; channel-reset
//    clears volume/pan/brightness/wet/10-band EQ+closes panel); FX panel only pan/brightness/wet; live while playing;
//    export payload eq_bands_db (10 values; legacy eq_low/mid/high absent) + master_gain_db; backend log `EQ 10段`
//    (non-zero bands only) + 透亮度…干湿度… + 主增益. Shots: 06 (default) + 28 (EQ panel open, preset, playing) at 1440;
//    14 (1280x800 EQ panel open) shot in the 1280 loop below.
// 3) de_muffle controls: default checked, preset 「清晰（去闷）」/「自然（少电音）」, checkbox toggle; slim bottom bar.
// 4) slim bottom bar: Voice/Mix/New/Separate/ProjectSeparate/Train <=3 .ab-text key items, <=1 warn chip, no legacy
//    secondary text; other pages at 1440 & 1280: no overflow, bar 68/primary 42, content clear, no hscroll.
// New screenshots: 27-project-progress-merged, 28-mixer-master-eq, 30-voice-bottom-slim (29 shot by flow).
(async () => {
  const expectedShots = ['14-1280x800.png', '27-project-progress-merged.png', '28-mixer-master-eq.png', '30-voice-bottom-slim.png'];
  const api = window.musicCover.api;
  const artifacts = { progress: {}, mixer: {}, demuffle: {}, slim: {}, export: {} };
  let step = '';
  const STEP = (s) => { step = s; window.__qaStep = s; };
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st = await api.get_state();
  const proj = (st.projects || []).find((p) => !p.ephemeral && (p.stems || []).some((s) => s.kind === 'converted') && (p.stems || []).length >= 2);
  add('retained real project available (with converted stem)', !!proj, JSON.stringify((st.projects || []).map((p) => [p.id, p.ephemeral, (p.stems || []).length])));
  const pid = proj ? proj.id : null;
  if (!pid) return { checks, errors, shots, shots_expected: expectedShots, artifacts, step, fatal: 'no retained project' };
  const sleep2 = (ms) => new Promise((r) => setTimeout(r, ms));
  const resize = async (w, h) => { try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') { await window.__musicCoverQA.resize(w, h); } } catch (_) {} await sleep2(900); };
  const shotWait = async (name) => { await sleep2(500); await shot(name); };
  const abEl = () => $('[data-testid=actionbar]');
  const abInfo = () => { const a = abEl(); if (!a) return null; const r = a.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), ih: window.innerHeight }; };
  const primInfo = () => { const p = $('[data-testid=action-primary]'); if (!p) return null; const r = p.getBoundingClientRect(); return { h: Math.round(r.height), visible: visible(p), text: norm(p.innerText).slice(0, 30) }; };
  const secMinH = () => { const a = abEl(); const p = $('[data-testid=action-primary]'); if (!a) return null; return [...a.querySelectorAll('.ab-actions button')].filter((b) => b !== p && visible(b)).map((b) => Math.round(b.getBoundingClientRect().height)); };
  const summaryInfo = () => {
    const sm = $('[data-testid=actionbar-summary]'); if (!sm) return null;
    const sr = sm.getBoundingClientRect();
    const rows = [...sm.querySelectorAll('.ab-row')].filter((r) => getComputedStyle(r).display !== 'contents' && visible(r)).length;
    const texts = [...sm.querySelectorAll('.ab-text')].filter(visible);
    const chips = [...sm.querySelectorAll('.ab-chip')].filter(visible);
    const kids = [...sm.children].filter(visible);
    const overflowKids = kids.filter((k) => { const r = k.getBoundingClientRect(); return r.right > sr.right + 2 || r.bottom > sr.bottom + 2 || r.left < sr.left - 2; }).length;
    const tops = texts.map((t) => Math.round(t.getBoundingClientRect().top));
    const spread = tops.length > 1 ? Math.max(...tops) - Math.min(...tops) : 0;
    const tAll = norm(sm.innerText);
    const oldExtra = /(参数|输出|预设|修复|F0|保存间隔|模型库|已选源|结果 \d|保存位置|保存 项目|保存 工作区)/.test(tAll);
    return { h: Math.round(sr.height), w: Math.round(sr.width), rows, texts: texts.length, chips: chips.length, warnChips: chips.filter((c) => c.classList.contains('warn')).length, chipsOther: chips.filter((c) => !c.classList.contains('warn')).length, overflowKids, spread, clipped: sm.scrollHeight > sm.clientHeight + 2, sw: sm.scrollWidth, cw: sm.clientWidth, oldExtra, text: tAll.slice(0, 160), hasTransport: !!sm.querySelector('[data-testid=transport]') };
  };
  const pageWrapPad = () => { const pw = $('.page-wrap'); return pw ? Math.round(parseFloat(getComputedStyle(pw).paddingBottom) || 0) : null; };
  const contentClear = (bar) => {
    const blocks = $$('#app-main .card, #app-main .empty-state, #app-main .data-row, #app-main .task-row, #app-main .stem-card, #app-main .track-row').filter(visible);
    if (!blocks.length || !bar) return true;
    // scroll to bottom then measure (caller should have scrolled)
    return Math.max(...blocks.map((el) => Math.round(el.getBoundingClientRect().bottom))) <= bar.top + 2;
  };
  const scrollMainBottom = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = m.scrollHeight + 500; await sleep2(350); };
  const scrollMainTop = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = 0; window.scrollTo(0, 0); await sleep2(350); };
  const gotoOk = async (hash, texts, settle) => { const ok = await goto(hash, texts, settle); await sleep2(400); return ok; };

  try {
    // ============================================================ 1) PROGRESS MERGED
    STEP('progress');
    add('project page navigated (separate stage)', await gotoOk(`#/projects/${pid}?stage=separate`, ['分离'], 1700));
    await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 14000);
    await sleep2(700);
    const stepsKeys = ['import', 'separate', 'voice', 'mixer'];
    const stepEls = () => stepsKeys.map((k) => $(`[data-testid=stage-step-${k}]`));
    const pInfo = () => {
      const els = stepEls(); const prog = $('.pd-progress');
      const geom = els.map((e) => { const r = e ? e.getBoundingClientRect() : null; return r ? { left: Math.round(r.left), top: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) } : null; });
      return {
        pdTabs: !!$('.pd-tabs'), els: els.map(Boolean), lines: $$('.step-line').filter(visible).length,
        sums: els.map((e) => e ? norm((e.querySelector('.step-summary') || {}).innerText || '') : ''),
        cur: els.map((e) => e ? e.getAttribute('aria-current') : null),
        disabled: els.map((e) => e ? !!e.disabled : null),
        done: els.map((e) => e ? e.classList.contains('done') : null),
        geom, progH: prog ? Math.round(prog.getBoundingClientRect().height) : null, progSW: prog ? prog.scrollWidth : null, progCW: prog ? prog.clientWidth : null,
        stageCount: $$('[data-testid=stage-content]').length,
      };
    };
    const p0 = pInfo();
    artifacts.progress.initial = p0;
    add('progress: no duplicate .pd-tabs panel; single top progress with stage-step-import/separate/voice/mixer + .step-line x3 + .step-summary counts', !p0.pdTabs && p0.els.every(Boolean) && p0.lines >= 3 && /条音轨/.test(p0.sums[1]) && /条转换轨/.test(p0.sums[2]) && /待导出|已导出/.test(p0.sums[3]) && p0.stageCount === 1, JSON.stringify(p0));
    add('progress: state — import done+disabled; current=separate aria-current=step; voice/mixer clickable; only one aria-current', p0.disabled[0] === true && p0.done[0] === true && p0.cur[1] === 'step' && p0.cur.filter((c) => c === 'step').length === 1 && p0.disabled.slice(1).every((d) => d === false), JSON.stringify({ cur: p0.cur, disabled: p0.disabled, done: p0.done }));
    add('progress: single row, no wrap/overflow @1440 (all step nodes same row; container scrollWidth<=clientWidth+2)', p0.geom.every((g) => g) && Math.max(...p0.geom.map((g) => g.top)) - Math.min(...p0.geom.map((g) => g.top)) <= 12 && p0.geom.every((g, i) => i === 0 || g.left > p0.geom[i - 1].left) && p0.progSW <= p0.progCW + 2 && p0.progH <= 96, JSON.stringify({ geom: p0.geom, progH: p0.progH, sw: p0.progSW, cw: p0.progCW }));
    // click import (disabled) must not switch
    const impBtn = $('[data-testid=stage-step-import]');
    if (impBtn) { impBtn.click(); await sleep2(450); }
    const pImp = pInfo();
    add('progress: import node is not clickable (disabled; clicking keeps current stage & single content)', pImp.cur[1] === 'step' && pImp.cur[0] !== 'step' && pImp.stageCount === 1, JSON.stringify({ cur: pImp.cur }));
    // click voice -> stage switches; shot 27
    $('[data-testid=stage-step-voice]').click();
    await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 9000);
    await sleep2(900);
    const pV = pInfo();
    add('progress: click stage-step-voice -> aria-current=step on voice, voice panel rendered (subtab-voice-convert), only one .step current', pV.cur[2] === 'step' && pV.cur.filter((c) => c === 'step').length === 1 && !!$('[data-testid=subtab-voice-convert]') && pV.stageCount === 1, JSON.stringify({ cur: pV.cur, tabs: $$('[data-testid^=subtab-voice-]').map((e) => e.getAttribute('data-testid')) }));
    $('[data-testid=stage-step-voice]').click(); // ensure voice stage active for shot
    await sleep2(400);
    await scrollMainTop();
    await shotWait('27-project-progress-merged.png');
    // click mixer -> mixer stage
    $('[data-testid=stage-step-mixer]').click();
    await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
    await sleep2(900);
    const pM = pInfo();
    add('progress: click stage-step-mixer -> aria-current=step on mixer, mixer panel rendered ([data-testid=channel] rows + Master top), one content', pM.cur[3] === 'step' && pM.cur.filter((c) => c === 'step').length === 1 && $$('[data-testid=channel]').filter(visible).length >= 2 && pM.stageCount === 1, JSON.stringify({ cur: pM.cur, rows: $$('[data-testid=channel]').filter(visible).length }));
    $('[data-testid=stage-step-separate]').click();
    await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 10000);
    await sleep2(700);
    const pS = pInfo();
    add('progress: click stage-step-separate -> back to separate (aria-current=step, stems visible), state preserved', pS.cur[1] === 'step' && $$('.stem-card').filter(visible).length >= 2 && pS.stageCount === 1, JSON.stringify({ cur: pS.cur, stems: $$('.stem-card').filter(visible).length }));

    // ============================================================ 2) MIXER: MASTER TOP + 10-BAND EQ BUTTON/PANEL + FX + EXPORT
    STEP('mixer');
    add('project-mixer navigated', await gotoOk(`#/projects/${pid}?stage=mixer`, ['混音'], 1700));
    await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
    await sleep2(1100);
    const rows = $$('[data-testid=channel]').filter(visible);
    const masters = $$('[data-testid=master-row]');
    const master = masters[0];
    const mg = master ? (() => { const r = master.getBoundingClientRect(); return { top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height) }; })() : null;
    const rgeom = rows.map((r) => { const b = r.getBoundingClientRect(); return { top: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height) }; });
    add('mixer: Master row is ABOVE track rows (single master-row; master top < first channel; rows below)', masters.length === 1 && !!master && rgeom.length >= 2 && mg.top < rgeom[0].top && rgeom.every((g, i) => i === 0 || g.top > rgeom[i - 1].top + 20), JSON.stringify({ mg, rgeom }));
    const mvol = master ? master.querySelector('[data-testid=master-volume]') : null;
    const mvolV = master ? master.querySelector('[data-testid=master-volume-value]') : null;
    const attrs = (el) => el ? { min: el.getAttribute('min'), max: el.getAttribute('max'), step: el.getAttribute('step'), value: el.value, aria: el.getAttribute('aria-label'), type: el.getAttribute('type'), title: el.getAttribute('title') } : null;
    add('mixer master: master-volume -24..24 step 0.5 default 0 (aria 主音量), value 0.0 dB; master row has no waveform/fx-toggle/eq-toggle; export summary text present', attrs(mvol) && attrs(mvol).min === '-24' && attrs(mvol).max === '24' && attrs(mvol).step === '0.5' && Number(attrs(mvol).value) === 0 && /主音量/.test(attrs(mvol).aria || '') && !!mvolV && /0(\.0)?\s*dB/.test(norm(mvolV.innerText)) && !master.querySelector('[data-testid=mixer-fx-toggle]') && !master.querySelector('[data-testid=mixer-eq-toggle]') && !master.querySelector('[data-testid=waveform]') && /导出格式/.test(norm(master.innerText)), JSON.stringify({ mvol: attrs(mvol), mvolV: mvolV && norm(mvolV.innerText) }));
    const toneCh = rows.find((c) => /test01/.test(norm((c.querySelector('.ch-name') || {}).innerText || ''))) || rows[rows.length - 1];
    const otherCh = rows.find((r) => r !== toneCh);
    const chName = norm((toneCh.querySelector('.ch-name') || {}).innerText || '');
    add('mixer: converted row title = 音色名 test01 (no →); rows include 伴奏/人声/test01 (below Master)', /test01/.test(chName) && rows.some((r) => /伴奏/.test(norm((r.querySelector('.ch-name') || {}).innerText || ''))), JSON.stringify({ chName, names: rows.map((r) => norm((r.querySelector('.ch-name') || {}).innerText || '')) }));
    // ---- default: FX + EQ panels NOT rendered; per-row EQ button visible; left column 185-215 (192-197 spec) no overflow; eq/fx toggle compact
    const fxBtn = toneCh.querySelector('[data-testid=mixer-fx-toggle]');
    const eqBtn = toneCh.querySelector('[data-testid=mixer-eq-toggle]');
    const leftEl = toneCh.querySelector('.tr-left');
    const leftW = leftEl ? Math.round(leftEl.getBoundingClientRect().width) : null;
    const leftSW = leftEl ? leftEl.scrollWidth : null, leftCW = leftEl ? leftEl.clientWidth : null;
    const btnRects = [fxBtn, eqBtn].filter(Boolean).map((b) => { const r = b.getBoundingClientRect(); return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; });
    const eqToggles = rows.map((r) => r.querySelector('[data-testid=mixer-eq-toggle]'));
    add('mixer default: single EQ button per row + FX button; no mixer-eq-panel/overlay/band-*/preset/reset/close, no mixer-fx-panel/tone sliders in DOM; toggles aria-expanded=false; master has no EQ', eqToggles.every(Boolean) && eqToggles.length === rows.length && !!fxBtn && !!eqBtn && fxBtn.getAttribute('aria-expanded') === 'false' && eqBtn.getAttribute('aria-expanded') === 'false' && !$('[data-testid=mixer-eq-panel]') && !$('[data-testid=mixer-eq-overlay]') && !$('[data-testid=mixer-eq-band-0]') && !$('[data-testid=mixer-eq-preset]') && !$('[data-testid=mixer-eq-reset]') && !$('[data-testid=mixer-eq-close]') && !$('[data-testid=mixer-fx-panel]') && !$('[data-testid=mixer-tone-brightness]') && !$('[data-testid=mixer-tone-wet]') && !$('[data-testid=mixer-pan]') && !toneCh.querySelector('.has-eq') && !toneCh.querySelector('.eq-dot') && !toneCh.querySelector('.has-fx'), JSON.stringify({ eqToggles: eqToggles.length, rows: rows.length, eqAria: eqBtn && eqBtn.getAttribute('aria-label'), fxExpanded: fxBtn && fxBtn.getAttribute('aria-expanded') }));
    add('mixer left column compact: 185-215px (192-197 spec), buttons inside column & not overlapping, no overflow; FX/EQ buttons compact (aria expanded/title carry 10-band info)', leftW != null && leftW >= 185 && leftW <= 215 && leftSW <= leftCW + 2 && btnRects.length === 2 && btnRects[0].r <= (leftEl ? Math.round(leftEl.getBoundingClientRect().right) + 1 : 0) && btnRects[0].r <= btnRects[1].l + 1 && btnRects[0].t === btnRects[1].t && /均衡器/.test((eqBtn && eqBtn.getAttribute('aria-label')) || '') && /10 段/.test((eqBtn && eqBtn.getAttribute('aria-label')) || '') && /EQ/.test(norm(eqBtn.innerText)) && /特效/.test(norm(fxBtn.innerText)), JSON.stringify({ leftW, leftSW, leftCW, btnRects, eqAria: eqBtn && eqBtn.getAttribute('aria-label'), fxAria: fxBtn && fxBtn.getAttribute('aria-label') }));
    const rowHDefault = Math.round(toneCh.getBoundingClientRect().height);
    await scrollMainTop();
    await sleep2(800);
    await shot('06-project-mixer.png'); // default: Master on top + EQ buttons (no panels) + slim bar

    // ---- EQ panel: open, DOM/child structure, 10 vertical sliders, defaults, buttons, ruler/scale
    const setRange = (el, v) => { if (!el) return; const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
    const closeEqIfOpen = async () => { const b = $('[data-testid=mixer-eq-close]'); if (b) { b.click(); await sleep2(550); } };
    const eqPanel = () => $('[data-testid=mixer-eq-panel]');
    const bandsNow = () => { const out = []; for (let i = 0; i < 10; i++) { const el = $(`[data-testid=mixer-eq-band-${i}]`); out.push(el ? Number(el.value) : null); } return out; };
    const bandVals = () => { const out = []; for (let i = 0; i < 10; i++) { const el = $(`[data-testid=mixer-eq-band-${i}-value]`); out.push(el ? norm(el.innerText) : null); } return out; };
    if (eqBtn) eqBtn.click();
    await waitFor(() => !!eqPanel() && !!$('[data-testid=mixer-eq-band-0]'), 7000);
    await sleep2(700);
    const bandInputs = []; for (let i = 0; i < 10; i++) bandInputs.push($(`[data-testid=mixer-eq-band-${i}]`));
    const bandRects = bandInputs.map((e) => { const r = e.getBoundingClientRect(); return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; });
    const eqOverlay = $('[data-testid=mixer-eq-overlay]');
    const rowHEq = Math.round(toneCh.getBoundingClientRect().height);
    const pRect = (() => { const p = eqPanel(); if (!p) return null; const r = p.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height), sw: p.scrollWidth, cw: p.clientWidth, sh: p.scrollHeight, ch: p.clientHeight }; })();
    const freqAria = ['32 Hz', '64 Hz', '125 Hz', '250 Hz', '500 Hz', '1 kHz', '2 kHz', '4 kHz', '8 kHz', '16 kHz'];
    const freqLabels = ['32Hz', '64Hz', '125Hz', '250Hz', '500Hz', '1kHz', '2kHz', '4kHz', '8kHz', '16kHz'];
    const bandAttrs = bandInputs.map((e) => attrs(e));
    const domFreqs = bandInputs.map((e) => e ? e.getAttribute('data-freq') : null);
    const pText = eqPanel() ? norm(eqPanel().innerText) : '';
    add('EQ panel open (click mixer-eq-toggle): exactly one panel + overlay, role=dialog aria-modal=true, title 均衡器 · <音色名>, in-viewport; EQ toggle aria-expanded=true; FX panel absent', !!eqPanel() && $$('[data-testid=mixer-eq-panel]').length === 1 && !!eqOverlay && eqPanel().getAttribute('role') === 'dialog' && eqPanel().getAttribute('aria-modal') === 'true' && new RegExp('均衡器 · ' + chName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(pText) && !!pRect && pRect.l >= 0 && pRect.t >= 0 && pRect.r <= window.innerWidth && pRect.b <= window.innerHeight && eqBtn.getAttribute('aria-expanded') === 'true' && !$('[data-testid=mixer-fx-panel]'), JSON.stringify({ pRect, title: (pText.match(/均衡器 · [^\n]+/) || [''])[0], expanded: eqBtn.getAttribute('aria-expanded') }));
    add('EQ 10 bands: mixer-eq-band-0..9 input[type=range] -12..12 step 0.5 default 0; data-freq 32..16000; aria「32 Hz 频段（dB）」…「16 kHz 频段（dB）」; value labels 0.0 dB; frequency ticks 32Hz..16kHz; ruler +12/0/-12', bandInputs.every(Boolean) && bandAttrs.every((a, i) => a && a.type === 'range' && a.min === '-12' && a.max === '12' && a.step === '0.5' && Number(a.value) === 0 && a.aria === `${freqAria[i]} 频段（dB）`) && domFreqs.join(',') === '32,64,125,250,500,1000,2000,4000,8000,16000' && bandVals().every((v) => v === '0.0 dB') && freqLabels.every((f) => pText.includes(f)) && /\+12/.test(pText) && /-12/.test(pText) && /0/.test(pText), JSON.stringify({ aria: bandAttrs.map((a) => a && a.aria), vals: bandVals(), freqs: domFreqs }));
    add('EQ panel layout: 10 vertical sliders side-by-side on one row (strictly left-to-right, no overlap), panel fits viewport & no internal h/v overflow at 1440', bandRects.every((r) => r && r.h >= 60 && r.h <= 200 && r.w <= 60) && bandRects.every((r, i) => i === 0 || r.l > bandRects[i - 1].r - 4) && Math.max(...bandRects.map((r) => r.t)) - Math.min(...bandRects.map((r) => r.t)) <= 8 && !!pRect && pRect.sw <= pRect.cw + 2 && pRect.sh <= pRect.ch + 2, JSON.stringify({ bandRects, pRect }));
    const eqPresetBtn = $('[data-testid=mixer-eq-preset]'), eqResetBtn = $('[data-testid=mixer-eq-reset]'), eqCloseBtn = $('[data-testid=mixer-eq-close]');
    add('EQ panel buttons: 清晰去闷 (mixer-eq-preset) · 重置 EQ (mixer-eq-reset, disabled at default) · 完成 (mixer-eq-close); FX panel has no EQ block', !!eqPresetBtn && /清晰去闷/.test(norm(eqPresetBtn.innerText)) && !!eqResetBtn && /重置 EQ/.test(norm(eqResetBtn.innerText)) && eqResetBtn.disabled === true && !!eqCloseBtn && /完成/.test(norm(eqCloseBtn.innerText)), JSON.stringify({ preset: eqPresetBtn && norm(eqPresetBtn.innerText), reset: eqResetBtn && norm(eqResetBtn.innerText), resetDisabled: eqResetBtn && eqResetBtn.disabled, close: eqCloseBtn && norm(eqCloseBtn.innerText) }));

    // ---- close behaviors: Esc / overlay click / 完成 / toggle(re-click) / switch track / FX / tab
    try { window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); } catch (_) {}
    await sleep2(650);
    add('EQ panel closes on Esc', !eqPanel() && !$('[data-testid=mixer-eq-overlay]') && eqBtn.getAttribute('aria-expanded') === 'false');
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 5000); await sleep2(500);
    { const ov = $('[data-testid=mixer-eq-overlay]'); if (ov) { const r = ov.getBoundingClientRect(); ov.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: Math.round(r.left + 8), clientY: Math.round(r.top + 8) })); } }
    await sleep2(650);
    add('EQ panel closes on overlay (click outside panel)', !eqPanel() && eqBtn.getAttribute('aria-expanded') === 'false');
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 5000); await sleep2(500);
    const closeNow = $('[data-testid=mixer-eq-close]'); if (closeNow) closeNow.click();
    await sleep2(650);
    const closedByBtn = !eqPanel();
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 5000); await sleep2(500);
    if (eqBtn) eqBtn.click(); await sleep2(650);
    const closedByToggle = !eqPanel();
    add('EQ panel closes on 完成 (mixer-eq-close) and on re-clicking the EQ button', closedByBtn && closedByToggle, JSON.stringify({ closedByBtn, closedByToggle }));
    // single panel: open on toneCh, click other row's EQ button -> switches (only one, data-track-id = other); click other FX -> closes EQ; open FX and verify only pan/brightness/wet
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 5000); await sleep2(500);
    const otherEqBtn = otherCh ? otherCh.querySelector('[data-testid=mixer-eq-toggle]') : null;
    const otherTid = otherCh ? otherCh.getAttribute('data-track-id') : null;
    if (otherEqBtn) { otherEqBtn.click(); await sleep2(750); }
    const switchState = { count: $$('[data-testid=mixer-eq-panel]').length, tid: eqPanel() ? eqPanel().getAttribute('data-track-id') : null, otherTid, otherName: otherCh ? norm((otherCh.querySelector('.ch-name') || {}).innerText || '') : '' };
    add('EQ panel: only one at a time; clicking another track EQ button switches panel to that track (data-track-id / title)', switchState.count === 1 && !!switchState.tid && switchState.tid === otherTid && new RegExp(switchState.otherName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(eqPanel() ? norm(eqPanel().innerText) : ''), JSON.stringify(switchState));
    if (eqBtn) { eqBtn.click(); await sleep2(700); } // switch back to converted row
    // open FX (closes EQ panel); FX contains only pan/brightness/wet, no EQ controls
    if (fxBtn) fxBtn.click();
    await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 6000);
    await sleep2(750);
    const fxPanel = $('[data-testid=mixer-fx-panel]');
    const fxText = fxPanel ? norm(fxPanel.innerText) : '';
    const rowHFx = Math.round(toneCh.getBoundingClientRect().height);
    add('mixer row heights: FX panel open row=' + rowHFx + 'px (only pan/brightness/wet, no EQ block); EQ dialog is an overlay -> track row stays ' + rowHEq + 'px (default ' + rowHDefault + 'px); no page hscroll', rowHEq === rowHDefault && rowHFx >= rowHDefault && rowHFx <= 420 && (() => { try { return document.documentElement.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } })(), JSON.stringify({ rowHDefault, rowHFx, rowHEq, panelH: pRect && pRect.h }));
    add('FX panel (特效) after EQ open: EQ panel auto-closed; FX has only 声像/透亮度/干湿度 (no EQ sliders/preset/reset/低音/中音/高音 blocks)', !eqPanel() && !!fxPanel && !!$('[data-testid=mixer-tone-brightness]') && !!$('[data-testid=mixer-tone-wet]') && !!$('[data-testid=mixer-pan]') && !$('[data-testid=mixer-eq-band-0]') && !$('[data-testid=mixer-eq-preset]') && !$('[data-testid=mixer-eq-reset]') && !/低音\s*120|中音\s*1\s*kHz|高音\s*8\s*kHz|高级 EQ/.test(fxText), JSON.stringify({ fx: fxText.slice(0, 200), eqPanel: !!eqPanel() }));

    // ---- live: play; FX sets brightness +6 / wet 50% / pan -0.3; EQ panel sets 4k +3 / 125 -2 -> displays, playing, no restart; EQ-only reset; FX kept
    const tplay = $('[data-testid=transport-play]');
    const tRoot = () => $('[data-testid=transport]');
    const trPlaying = () => { const t = tRoot(); return t ? t.getAttribute('data-playing') : null; };
    const trProg = () => { const p = $('[data-testid=transport-progress]'); return p ? Number(p.getAttribute('data-progress')) : null; };
    const trTime = () => norm(($('[data-testid=transport-time]') || {}).innerText || '');
    let br = $('[data-testid=mixer-tone-brightness]'), wt = $('[data-testid=mixer-tone-wet]'), pn = $('[data-testid=mixer-pan]');
    const val = (id) => { const e = $(`[data-testid=${id}]`); return e ? norm(e.innerText) : null; };
    if (!trPlaying || trPlaying() !== 'true') { if (tplay) tplay.click(); await waitFor(() => trPlaying() === 'true', 6000); }
    await sleep2(700);
    setRange(br, 6); setRange(wt, 50); setRange(pn, -0.3); await sleep2(800);
    const liveFx = { playing: trPlaying(), br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), pnV: val('mixer-pan-value') };
    add('mixer FX live: playing; brightness +6 / wet 50% / pan -0.3 → +6.0 dB / 50% / 左 30%; playback not interrupted', liveFx.playing === 'true' && Number(liveFx.br) === 6 && Number(liveFx.wt) === 50 && Number(liveFx.pn) === -0.3 && /\+6(\.0)?\s*dB/.test(liveFx.brV || '') && /50\s*%/.test(liveFx.wtV || '') && /左\s*30%/.test(liveFx.pnV || ''), JSON.stringify(liveFx));
    if (fxBtn) { fxBtn.click(); await sleep2(650); } // close FX
    if (eqBtn) eqBtn.click();
    await waitFor(() => !!eqPanel() && !!$('[data-testid=mixer-eq-band-0]'), 7000);
    await sleep2(650);
    const tBefore = trTime(), pBefore = trProg();
    setRange($('[data-testid=mixer-eq-band-7]'), 3); setRange($('[data-testid=mixer-eq-band-2]'), -2); await sleep2(900);
    const liveEq = { playing: trPlaying(), panel: !!eqPanel(), b2: $('[data-testid=mixer-eq-band-2]').value, b7: $('[data-testid=mixer-eq-band-7]').value, v2: val('mixer-eq-band-2-value'), v7: val('mixer-eq-band-7-value'), tBefore, tAfter: trTime(), pBefore, pAfter: trProg(), playAria: tplay ? tplay.getAttribute('aria-label') : null, bands: bandsNow() };
    add('EQ 10-band live: playing; set 4 kHz +3 & 125 Hz -2 → displays +3.0 dB / -2.0 dB; panel stays open; playback continues (playing=true, progress/time advance, no restart/pause)', liveEq.playing === 'true' && liveEq.panel && Number(liveEq.b2) === -2 && Number(liveEq.b7) === 3 && liveEq.v2 === '-2.0 dB' && liveEq.v7 === '+3.0 dB' && liveEq.pAfter > liveEq.pBefore && liveEq.tAfter !== liveEq.tBefore, JSON.stringify(liveEq));
    // EQ-only reset: bands -> 0, brightness +6 / wet 50% kept, playing continues, panel stays open
    const resetIn = $('[data-testid=mixer-eq-reset]');
    if (resetIn) resetIn.click();
    await sleep2(850);
    const afterEqReset = { playing: trPlaying(), panel: !!eqPanel(), bands: bandsNow(), vals: bandVals(), resetDisabled: $('[data-testid=mixer-eq-reset]') ? $('[data-testid=mixer-eq-reset]').disabled : null, hasEq: !!toneCh.querySelector('[data-testid=mixer-eq-toggle].has-eq'), dot: !!toneCh.querySelector('.eq-dot') };
    add('EQ 重置 EQ (mixer-eq-reset): only the 10 bands back to 0 (all 0.0 dB); panel stays open; reset disabled; playing continues; 125/4k dot cleared', afterEqReset.playing === 'true' && afterEqReset.panel && afterEqReset.bands.every((v) => v === 0) && afterEqReset.vals.every((v) => v === '0.0 dB') && afterEqReset.resetDisabled === true && !afterEqReset.hasEq && !afterEqReset.dot, JSON.stringify(afterEqReset));
    if (eqCloseBtn && $('[data-testid=mixer-eq-close]')) { $('[data-testid=mixer-eq-close]').click(); await sleep2(650); }
    if (fxBtn) { fxBtn.click(); await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000); await sleep2(650); }
    br = $('[data-testid=mixer-tone-brightness]'); wt = $('[data-testid=mixer-tone-wet]'); pn = $('[data-testid=mixer-pan]');
    const afterEqResetFx = { br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), pnV: val('mixer-pan-value') };
    add('EQ-only reset kept FX: brightness +6 dB / wet 50% / pan 左 30% unchanged', Number(afterEqResetFx.br) === 6 && Number(afterEqResetFx.wt) === 50 && Number(afterEqResetFx.pn) === -0.3 && /\+6(\.0)?\s*dB/.test(afterEqResetFx.brV || '') && /50\s*%/.test(afterEqResetFx.wtV || '') && /左\s*30%/.test(afterEqResetFx.pnV || ''), JSON.stringify(afterEqResetFx));
    if (fxBtn) { fxBtn.click(); await sleep2(600); } // close FX
    // ---- whole-track reset: clears 响度/声像/透亮度/干湿度/10 段 EQ and closes an open EQ panel
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 6000); await sleep2(600);
    setRange($('[data-testid=mixer-eq-band-7]'), 2); await sleep2(500);
    const resetBtn = toneCh.querySelector('[data-testid=channel-reset]');
    const wasEnabled = !!resetBtn && resetBtn.disabled === false;
    if (resetBtn) resetBtn.click();
    await sleep2(900);
    const afterChReset = { panel: !!eqPanel(), overlay: !!$('[data-testid=mixer-eq-overlay]'), vol: (toneCh.querySelector('[data-testid=mixer-volume]') || {}).value, resetDisabled: resetBtn ? resetBtn.disabled : null, hasEq: !!toneCh.querySelector('[data-testid=mixer-eq-toggle].has-eq'), hasFx: !!toneCh.querySelector('[data-testid=mixer-fx-toggle].has-fx') };
    // panel is closed by channel-reset -> reopen EQ panel to confirm all 10 bands are 0; open FX panel to confirm pan/brightness/wet are 0
    if (eqBtn && !eqPanel()) { eqBtn.click(); await waitFor(() => !!eqPanel(), 6000); await sleep2(600); }
    const bandsReopen = bandsNow(), valsReopen = bandVals();
    if ($('[data-testid=mixer-eq-close]')) { $('[data-testid=mixer-eq-close]').click(); await sleep2(600); }
    if (fxBtn) { fxBtn.click(); await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000); await sleep2(650); }
    const afterChFx = { br: ($('[data-testid=mixer-tone-brightness]') || {}).value, wt: ($('[data-testid=mixer-tone-wet]') || {}).value, pn: ($('[data-testid=mixer-pan]') || {}).value, brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), pnV: val('mixer-pan-value') };
    if (fxBtn) { fxBtn.click(); await sleep2(600); }
    afterChReset.bandsReopen = bandsReopen; afterChReset.valsReopen = valsReopen; afterChReset.fx = afterChFx;
    add('mixer 重置 (channel-reset): closes EQ panel + clears 响度/声像/透亮度/干湿度/10 段 EQ (all 0); button returns disabled; eq/fx dots cleared', wasEnabled && !afterChReset.panel && !afterChReset.overlay && bandsReopen.length === 10 && bandsReopen.every((v) => v === 0) && valsReopen.every((v) => v === '0.0 dB') && Number(afterChFx.br) === 0 && Number(afterChFx.wt) === 0 && Number(afterChFx.pn) === 0 && Number(afterChReset.vol) === 0 && afterChReset.resetDisabled === true && !afterChReset.hasEq && !afterChReset.hasFx, JSON.stringify(afterChReset));

    // ---- 「清晰去闷」preset: 10 bands [0,0,-1,-2,-1.5,-0.5,+1,+3,+2.5,+2] + brightness +1.5 + wet 12% (pan/volume unchanged)
    if (!trPlaying || trPlaying() !== 'true') { if (tplay) tplay.click(); await waitFor(() => trPlaying() === 'true', 6000); await sleep2(500); }
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 6000); await sleep2(600);
    const presetBtn = $('[data-testid=mixer-eq-preset]');
    if (presetBtn) presetBtn.click();
    await sleep2(950);
    const presetBands = bandsNow(), presetVals = bandVals();
    const wantBands = [0, 0, -1, -2, -1.5, -0.5, 1, 3, 2.5, 2];
    const wantVals = ['0.0 dB', '0.0 dB', '-1.0 dB', '-2.0 dB', '-1.5 dB', '-0.5 dB', '+1.0 dB', '+3.0 dB', '+2.5 dB', '+2.0 dB'];
    const badge = /EQ 已调整/.test(eqPanel() ? norm(eqPanel().innerText) : '');
    const eqState = { bands: presetBands, vals: presetVals, badge, resetDisabled: $('[data-testid=mixer-eq-reset]') ? $('[data-testid=mixer-eq-reset]').disabled : null, playing: trPlaying(), panel: !!eqPanel() };
    add('EQ preset 「清晰去闷」: 10 bands = [0,0,-1,-2,-1.5,-0.5,+1,+3,+2.5,+2] (displays 0.0/0.0/-1.0/-2.0/-1.5/-0.5/+1.0/+3.0/+2.5/+2.0 dB), badge EQ 已调整, reset enabled, playing continues', presetBands.every((v, i) => Math.abs(v - wantBands[i]) < 0.001) && presetVals.every((v, i) => v === wantVals[i]) && badge && eqState.resetDisabled === false && eqState.playing === 'true' && eqState.panel, JSON.stringify(eqState));
    // close panel -> FX panel shows brightness +1.5 dB / wet 12% (preset also set them; pan/volume unchanged); then set pan -0.3; then reopen EQ panel & master -3 for shot 28
    if ($('[data-testid=mixer-eq-close]')) { $('[data-testid=mixer-eq-close]').click(); await sleep2(650); }
    if (fxBtn) { fxBtn.click(); await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 5000); await sleep2(700); }
    br = $('[data-testid=mixer-tone-brightness]'); wt = $('[data-testid=mixer-tone-wet]'); pn = $('[data-testid=mixer-pan]');
    const presetFx = { br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), vol: (toneCh.querySelector('[data-testid=mixer-volume]') || {}).value, playing: trPlaying() };
    add('preset also sets 透亮度 +1.5 dB & 干湿度 12% (FX panel displays +1.5 dB / 12%); 声像/响度 unchanged (0 / 0)', Number(presetFx.br) === 1.5 && Number(presetFx.wt) === 12 && Number(presetFx.pn) === 0 && Number(presetFx.vol) === 0 && /\+1\.5\s*dB/.test(presetFx.brV || '') && /12\s*%/.test(presetFx.wtV || '') && presetFx.playing === 'true', JSON.stringify(presetFx));
    // restart playback from 0 so the final live check cannot race the 15 s track end (stop() resets position to 0)
    { const stp = $('[data-testid=transport-stop]'); if (stp) { stp.click(); await sleep2(550); } }
    if (tplay && trPlaying() !== 'true') { tplay.click(); await waitFor(() => trPlaying() === 'true', 6000); }
    await sleep2(650);
    setRange(pn, -0.3); await sleep2(800);
    const pnValLive = pn ? pn.value : null, pnVLive = val('mixer-pan-value');
    if (fxBtn) { fxBtn.click(); await sleep2(600); } // close FX
    setRange(mvol, -3); await sleep2(800);
    if (eqBtn) eqBtn.click(); await waitFor(() => !!eqPanel(), 6000); await sleep2(700);
    const fxAria = fxBtn ? (fxBtn.getAttribute('aria-label') || '') : '', fxTitle = fxBtn ? (fxBtn.getAttribute('title') || '') : '';
    const eqAria = eqBtn ? (eqBtn.getAttribute('aria-label') || '') : '', eqTitle = eqBtn ? (eqBtn.getAttribute('title') || '') : '';
    const eqSummaryStr = 'EQ 10段 125Hz -1.0/250Hz -2.0/500Hz -1.5/1kHz -0.5/2kHz +1.0/4kHz +3.0/8kHz +2.5/16kHz +2.0 dB';
    const live2 = { playing: trPlaying(), time: trTime(), pn: pnValLive, pnV: pnVLive, mvol: mvol && mvol.value, mvolV: mvolV ? norm(mvolV.innerText) : null, eqHas: !!toneCh.querySelector('[data-testid=mixer-eq-toggle].has-eq'), eqDot: !!toneCh.querySelector('[data-testid=mixer-eq-toggle] .eq-dot'), fxHas: fxBtn.classList.contains('has-fx'), fxDot: !!fxBtn.querySelector('.fx-dot'), eqAria, eqTitle, fxAria, fxTitle, eqSummaryStr };
    add('mixer live: pan -0.3 → 左 30%; master -3 → -3.0 dB; playing; EQ button has-eq + eq-dot & aria/title carry `EQ 10段 125Hz -1.0/…/16kHz +2.0 dB`; FX button has-fx + fx-dot & aria/title include 透亮 +1.5 / 干湿 12% / EQ 10段', live2.playing === 'true' && live2.time !== '0:00.0' && Number(live2.pn) === -0.3 && /左\s*30%/.test(live2.pnV || '') && Math.abs(Number(live2.mvol) + 3) < 0.01 && /-3(\.0)?\s*dB/.test(live2.mvolV || '') && live2.eqHas && live2.eqDot && live2.fxHas && live2.fxDot && eqAria.includes(eqSummaryStr) && eqTitle.includes(eqSummaryStr) && /透亮 \+1\.5 dB/.test(fxAria) && /干湿 12%/.test(fxAria) && fxAria.includes(eqSummaryStr) && fxTitle.includes(eqSummaryStr), JSON.stringify(live2));
    // shot 28: EQ panel open with preset values while playing (Master row on top visible behind the overlay)
    await scrollMainTop();
    await sleep2(800);
    await shotWait('28-mixer-master-eq.png');
    artifacts.mixer = { master: mg, rows: rgeom, leftW, rowHDefault, rowHFx, rowHEq, panelH: pRect && pRect.h, liveFx, liveEq, afterEqReset, afterEqResetFx, afterChReset, preset: eqState, presetFx, live2 };
    // ---- export: close panel -> 导出 subtab -> primary; payload eq_bands_db (10 values, no legacy fields) + log EQ 10段 + master/brightness/wet/pan
    await closeEqIfOpen();
    $('[data-testid=subtab-mixer-export]').click(); await sleep2(1000);
    const beforeX = new Set((await api.jobs(40)).map((j) => j.id));
    const ep = $('[data-testid=action-primary]') || btnByText('导出混音');
    if (ep) { try { ep.scrollIntoView({ block: 'center' }); } catch (_) {} ep.click(); }
    let xjob = null;
    for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'export_mix' && !beforeX.has(j.id)); if (s) { xjob = await waitJob(s.id, 180000); break; } await sleep2(300); }
    add('project export job done (10-band EQ preset + half-year master -3)', !!xjob && xjob.status === 'done', xjob ? String(xjob.error || '') : 'no job');
    const lx = window.__mcLastExport || null;
    const tx = lx && lx.payload && Array.isArray(lx.payload.tracks) ? lx.payload.tracks : [];
    const tTone = tx.find((t) => Array.isArray(t.eq_bands_db) && t.eq_bands_db.some((v) => Number(v) !== 0)) || null;
    const legacyKeys = tx.some((t) => 'eq_low_db' in t || 'eq_mid_db' in t || 'eq_high_db' in t);
    add('export payload: master_gain_db=-3; converted track eq_bands_db=[0,0,-1,-2,-1.5,-0.5,1,3,2.5,2], brightness_db=1.5, wet=0.12, pan=-0.3, gain_db=0; other tracks eq_bands_db 10 zeros; legacy eq_low/mid/high fields absent', !!lx && lx.mode === 'project' && Math.abs(Number(lx.payload.master_gain_db) + 3) < 0.01 && !!tTone && Array.isArray(tTone.eq_bands_db) && tTone.eq_bands_db.length === 10 && tTone.eq_bands_db.every((v, i) => Math.abs(Number(v) - wantBands[i]) < 0.001) && Number(tTone.brightness_db) === 1.5 && Number(tTone.wet) === 0.12 && Math.abs(Number(tTone.pan) + 0.3) <= 0.051 && Number(tTone.gain_db) === 0 && tx.every((t) => Array.isArray(t.eq_bands_db) && t.eq_bands_db.length === 10) && tx.filter((t) => t !== tTone).every((t) => t.eq_bands_db.every((v) => Number(v) === 0)) && !legacyKeys, JSON.stringify({ mode: lx && lx.mode, tracks: tx.map((t) => ({ id: t.stem_id, eq: t.eq_bands_db, b: t.brightness_db, w: t.wet, pan: t.pan, g: t.gain_db })), master: lx && lx.payload && lx.payload.master_gain_db }));
    const xlog = (Array.isArray(xjob && xjob.log) ? xjob.log : []).join('\n');
    const eqLine = /EQ\s*10段\s+([^\n，]+?)\s*dB/.exec(xlog);
    const eqSegs = eqLine ? Array.from(eqLine[1].matchAll(/([0-9]+(?:\.[0-9]+)?(?:k)?Hz)\s*([+-]\d+(?:\.\d+)?)/g)).map((m) => [m[1], m[2]]) : [];
    const wantSegs = [['125Hz', '-1.0'], ['250Hz', '-2.0'], ['500Hz', '-1.5'], ['1kHz', '-0.5'], ['2kHz', '+1.0'], ['4kHz', '+3.0'], ['8kHz', '+2.5'], ['16kHz', '+2.0']];
    add('export log: EQ 10段 lists only the 8 non-zero preset bands in order + 透亮度 +1.5 dB，干湿度 12% + 主增益 -3.0 dB (+ default track +0.0 / 0%)', !!eqLine && JSON.stringify(eqSegs) === JSON.stringify(wantSegs) && /透亮度\s*\+1\.5\s*dB，干湿度\s*12%/.test(xlog) && /主增益\s*-3\.0\s*dB/.test(xlog) && /透亮度\s*\+0\.0\s*dB，干湿度\s*0%/.test(xlog), JSON.stringify({ segs: eqSegs, tail: xlog.slice(-420) }));
    add('export result {rel,path,duration} ~15s', !!xjob && xjob.result && ['rel', 'path', 'duration'].every((k) => k in xjob.result) && Math.abs(Number(xjob.result.duration) - 15.0) < 0.6, JSON.stringify(xjob && xjob.result));
    artifacts.export = { result: xjob && xjob.result, payload_tracks: tx, log_eq: eqLine ? eqLine[0] : null, last_export: lx };
    if (tplay && trPlaying() === 'true') { tplay.click(); await waitFor(() => trPlaying() === 'false', 4000); }

    // ============================================================ 3) VOICE: de_muffle controls + slim bottom bar
    STEP('voice');
    add('project-voice navigated', await gotoOk(`#/projects/${pid}?stage=voice`, ['模型'], 1600));
    await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 9000);
    $('[data-testid=subtab-voice-convert]').click(); await sleep2(900);
    await waitFor(() => /清晰人声|清晰（去闷）|自然（少电音）/.test(mainText()), 9000);
    await sleep2(500);
    const mf = $('input[aria-label="清晰人声（去闷/提亮，实验性）"]');
    const deBox = $('input[aria-label="去电音修复（S/SH 电音，实验性）"]');
    const naturalBtn = btnByText('自然（少电音）'), clarityBtn = btnByText('清晰（去闷）');
    add('voice: de_muffle checkbox default checked + de_electric default checked; presets 自然（少电音）& 清晰（去闷）present', !!mf && mf.checked === true && !!deBox && deBox.checked === true && !!naturalBtn && !!clarityBtn, JSON.stringify({ muffle: !!mf && mf.checked, de: !!deBox && deBox.checked, natural: !!naturalBtn, clarity: !!clarityBtn }));
    // preset 「清晰（去闷）」: protect 0.45 / index 0.6 / rmvpe / pitch 0 / de_electric on / de_muffle on
    const paramDump = () => $$('#subtab-panel-convert input, #subtab-panel-convert select').filter(visible).map((el) => ({ t: el.type, v: el.value, aria: el.getAttribute('aria-label') || '', testid: el.getAttribute('data-testid') || '' }));
    if (clarityBtn) clarityBtn.click(); await sleep2(900);
    const dClear = paramDump();
    const hasVal = (arr, v) => arr.some((x) => String(x.v).trim() === String(v));
    const clarityRanges = dClear.filter((x) => x.t === 'range').map((x) => String(x.v));
    add('voice preset 「清晰（去闷）」: protect 0.33 / index 0.6 / rmvpe / pitch 0 + de_electric on + de_muffle on (clarity active)', hasVal(dClear, '0.33') && hasVal(dClear, '0.6') && hasVal(dClear, 'rmvpe') && hasVal(dClear, '0') && !!mf && mf.checked === true && !!deBox && deBox.checked === true && !!clarityBtn && clarityBtn.classList.contains('btn-primary'), JSON.stringify({ ranges: clarityRanges, selects: dClear.filter((x) => x.t === 'select').map((x) => x.v), muffle: !!mf && mf.checked, de: !!deBox && deBox.checked, clarityActive: !!clarityBtn && clarityBtn.classList.contains('btn-primary') }));
    // preset 「自然（少电音）」: protect 0.5 / index 0.5 / rmvpe / de_electric on / de_muffle OFF
    if (naturalBtn) naturalBtn.click(); await sleep2(900);
    const dNat = paramDump();
    add('voice preset 「自然（少电音）」: protect 0.33 / index 0.5 / rmvpe / pitch 0 + de_electric on + de_muffle OFF (natural active)', hasVal(dNat, '0.33') && hasVal(dNat, '0.5') && hasVal(dNat, 'rmvpe') && hasVal(dNat, '0') && !!mf && mf.checked === false && !!deBox && deBox.checked === true && !!naturalBtn && naturalBtn.classList.contains('btn-primary') && !!clarityBtn && !clarityBtn.classList.contains('btn-primary'), JSON.stringify({ ranges: dNat.filter((x) => x.t === 'range').map((x) => String(x.v)), selects: dNat.filter((x) => x.t === 'select').map((x) => x.v), muffle: !!mf && mf.checked, de: !!deBox && deBox.checked, naturalActive: !!naturalBtn && naturalBtn.classList.contains('btn-primary') }));
    const hintText = mainText();
    add('voice protect hint explains 0.5 = protection OFF (lower = stronger protection)', /0\.5\s*[=＝]?\s*(关闭保护|关闭|无保护)|越低.{0,8}保护越强|0\.5[^。；]{0,20}(关闭|不保护|无保护)/.test(hintText), (hintText.match(/.{0,40}0\.5.{0,40}/) || [''])[0]);
    // toggle de_muffle by click (on) & summary text mirrors state
    if (mf) mf.click(); await sleep2(700);
    const mOn = { checked: mf.checked, text: norm(($('[data-testid=actionbar-summary]') || {}).innerText || '') };
    add('voice: de_muffle toggle by checkbox → on; actionbar summary reflects 清晰人声 开', mOn.checked === true && /清晰人声\s*开/.test(mOn.text), JSON.stringify(mOn));
    if (mf) mf.click(); await sleep2(700);
    const mOff = { checked: mf.checked, text: norm(($('[data-testid=actionbar-summary]') || {}).innerText || '') };
    add('voice: de_muffle toggle off → summary reflects 清晰人声 关 (keeps de_electric on)', mOff.checked === false && /清晰人声\s*关/.test(mOff.text) && !!deBox && deBox.checked === true, JSON.stringify(mOff));
    if (clarityBtn) clarityBtn.click(); await sleep2(800); // restore clarity preset (de_muffle on) for shot/state
    // slim summary (Voice) + shot 30
    await scrollMainTop();
    await sleep2(600);
    const sVoice = summaryInfo(), abVoice = abInfo(), prVoice = primInfo();
    const secVoice = secMinH();
    add('voice bottom bar SLIM: bar 68 + primary 42 + secondary 33-39; .ab-text<=3 (源/音色/去电音·清晰人声), <=1 warn chip, no legacy secondary items (参数/输出/预设/修复/F0/保存间隔/模型库/已选源/结果), single row & not clipped/overflowing', !!abVoice && abVoice.h >= 62 && abVoice.h <= 74 && abVoice.bottom === window.innerHeight && !!prVoice && prVoice.h >= 39.5 && prVoice.h <= 44.5 && (secVoice || []).every((h) => h >= 32.5 && h <= 39.5) && !!sVoice && sVoice.rows === 0 && sVoice.texts >= 1 && sVoice.texts <= 3 && sVoice.chipsOther === 0 && sVoice.warnChips <= 1 && !sVoice.oldExtra && sVoice.overflowKids === 0 && sVoice.spread <= 14 && !sVoice.clipped && sVoice.h >= 18 && sVoice.h <= 44 && /源/.test(sVoice.text) && /音色/.test(sVoice.text) && /去电音/.test(sVoice.text) && /清晰人声/.test(sVoice.text), JSON.stringify({ ab: abVoice, prim: prVoice, sec: secVoice, summary: sVoice }));
    await shotWait('30-voice-bottom-slim.png');
    artifacts.demuffle = { default: { muffle: true, de: true }, clarity: dClear.filter((x) => x.t !== 'range'), natural: dNat.filter((x) => x.t !== 'range'), mOn, mOff, summary: sVoice };
    // tool voice: de_muffle default checked + presets + slim summary (warn allowed: no source)
    add('tool-voice navigated', await gotoOk('#/tools/voice', ['模型'], 1500));
    await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 9000);
    $('[data-testid=subtab-voice-convert]').click(); await sleep2(900);
    await waitFor(() => /清晰人声|清晰（去闷）/.test(mainText()), 9000);
    const mf2 = $('input[aria-label="清晰人声（去闷/提亮，实验性）"]');
    const sToolVoice = summaryInfo(), abTV = abInfo();
    add('tool-voice: de_muffle default checked + presets present; bottom bar slim (.ab-text<=3: 源/音色/去电音·清晰人声; <=1 warn chip; no legacy secondary)', !!mf2 && mf2.checked === true && !!btnByText('清晰（去闷）') && !!btnByText('自然（少电音）') && !!abTV && abTV.h >= 62 && abTV.h <= 74 && !!sToolVoice && sToolVoice.texts >= 1 && sToolVoice.texts <= 3 && sToolVoice.chipsOther === 0 && sToolVoice.warnChips <= 1 && !sToolVoice.oldExtra && sToolVoice.overflowKids === 0 && !sToolVoice.clipped && /源/.test(sToolVoice.text) && /音色/.test(sToolVoice.text) && /去电音/.test(sToolVoice.text) && /清晰人声/.test(sToolVoice.text), JSON.stringify({ muffle: !!mf2 && mf2.checked, ab: abTV, summary: sToolVoice }));

    // ============================================================ 4) SLIM BOTTOM BAR ACROSS PAGES (1440 + 1280)
    STEP('slim-bars');
    const slimPages = [
      ['new-project', '#/projects/new', ['新建项目'], ['原唱', '项目', '自动分离']],
      ['tool-separate', '#/tools/separate', ['分离'], ['选项', '已有']],
      ['project-separate', `#/projects/${pid}?stage=separate`, ['分离'], ['选项', '已有', '正式项目']],
      ['tool-train', '#/tools/train', ['训练'], ['素材', '模型', '轮']],
      ['project-mixer', `#/projects/${pid}?stage=mixer`, ['混音'], ['发声', '主音量', '格式']],
    ];
    const auditSlim = async (tag, expectKeys) => {
      const a = abInfo(), pr = primInfo(), sec = secMinH();
      const s = summaryInfo();
      const pad = pageWrapPad();
      const wrapped = (() => { try { const x = $('#app') || document.body; return x.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } })();
      let clear = true;
      if (a) { await scrollMainBottom(); clear = contentClear(a); await scrollMainTop(); }
      const ok = !!a && a.h >= 62 && a.h <= 74 && a.bottom === window.innerHeight && !!pr && pr.visible && pr.h >= 39.5 && pr.h <= 44.5 && (sec || []).every((h) => h >= 32.5 && h <= 39.5) && !!s && s.rows === 0 && s.texts >= 1 && s.texts <= 3 && s.chipsOther === 0 && s.warnChips <= 1 && !s.oldExtra && s.overflowKids === 0 && s.spread <= 14 && !s.clipped && s.h >= 18 && s.h <= 44 && s.sw <= s.cw + 2 && (pad == null || (pad >= 100 && pad <= 116)) && clear && wrapped && expectKeys.every((k) => s.text.includes(k));
      artifacts.slim[tag] = { ab: a, prim: pr, sec, summary: s, pad, clear, wrapped, expectKeys };
      add(`${tag}: slim bottom bar — 68/42/36, .ab-text<=3 (${expectKeys.join('/')}), <=1 warn chip, no legacy secondary, single row no overflow, content clear, bar 68/42/36`, ok, JSON.stringify({ ab: a, prim: pr, sec, texts: s && s.texts, chips: s && s.chips, warn: s && s.warnChips, oldExtra: s && s.oldExtra, overflowKids: s && s.overflowKids, clear, pad, text: s && s.text.slice(0, 110) }));
      return { ok, s };
    };
    for (const [label, hash, texts, keys] of slimPages) {
      add(`${label} navigated`, await gotoOk(hash, texts, label === 'new-project' ? 1100 : 1500));
      if (label === 'project-separate') await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000);
      if (label === 'project-mixer') await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
      await sleep2(700);
      await auditSlim('1440-' + label, keys);
    }
    // 1280x800: progress single row + slim bars for the same pages
    STEP('slim-1280');
    await resize(1280, 800);
    const z = await zoomInfo();
    add('resized to 1280x800 @ zoom 1', z.innerW === 1280 && z.innerH === 800 && (!z.qaInfo || Number(z.qaInfo.zoomFactor) === 1), JSON.stringify({ innerW: z.innerW, innerH: z.innerH, zoom: z.qaInfo && z.qaInfo.zoomFactor }));
    for (const [label, hash, texts, keys] of slimPages) {
      add(`1280 ${label}: navigated`, await gotoOk(hash, texts, 1400));
      if (label === 'project-separate') await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000);
      if (label === 'project-mixer') await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
      await sleep2(700);
      if (label === 'project-mixer') {
        // v0.2.3b: 1280x800 EQ 10-band panel open (complete in viewport, 10 sliders same row, buttons visible) -> shot 14
        const t1280 = $$('[data-testid=channel]').find((c) => /test01/.test(norm((c.querySelector('.ch-name') || {}).innerText || ''))) || $$('[data-testid=channel]')[0];
        const eq1280 = t1280 ? t1280.querySelector('[data-testid=mixer-eq-toggle]') : null;
        if (eq1280) { eq1280.click(); await waitFor(() => !!$('[data-testid=mixer-eq-panel]') && !!$('[data-testid=mixer-eq-band-0]'), 7000); await sleep2(800); }
        const p1280 = (() => { const p = $('[data-testid=mixer-eq-panel]'); if (!p) return null; const r = p.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height), sw: p.scrollWidth, cw: p.clientWidth, sh: p.scrollHeight, ch: p.clientHeight }; })();
        const b1280 = []; for (let i = 0; i < 10; i++) { const e = $(`[data-testid=mixer-eq-band-${i}]`); b1280.push(e ? (() => { const r = e.getBoundingClientRect(); return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom) }; })() : null); }
        const act1280 = ['mixer-eq-preset', 'mixer-eq-reset', 'mixer-eq-close'].map((id) => { const e = $(`[data-testid=${id}]`); if (!e) return null; const r = e.getBoundingClientRect(); return { visible: visible(e), l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom) }; });
        const noH = (() => { try { return document.documentElement.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } })();
        add('1280x800 EQ panel: complete within viewport (no clipping/h-scroll), 10 sliders same row, preset/reset/close visible; no page hscroll', !!p1280 && p1280.l >= 0 && p1280.t >= 0 && p1280.r <= 1280 && p1280.b <= 800 && p1280.sw <= p1280.cw + 2 && p1280.sh <= p1280.ch + 2 && b1280.every((r) => r && r.l >= p1280.l && r.r <= p1280.r) && Math.max(...b1280.map((r) => r.t)) - Math.min(...b1280.map((r) => r.t)) <= 8 && act1280.every((a) => a && a.visible && a.l >= p1280.l && a.r <= p1280.r && a.t >= p1280.t && a.b <= p1280.b) && noH, JSON.stringify({ p1280, b1280, act1280, noH }));
        await sleep2(500);
        await shot('14-1280x800.png');
        const c1280 = $('[data-testid=mixer-eq-close]'); if (c1280) c1280.click();
        await sleep2(800);
        add('1280x800: EQ panel closed by 完成 before slim-bar audit', !$('[data-testid=mixer-eq-panel]'));
      }
      await auditSlim('1280-' + label, keys);
      if (label === 'project-separate') {
        const p2 = pInfo();
        add('1280 progress: single row (no wrap), container no overflow, counts kept, one aria-current=step', p2.geom.every((g) => g) && Math.max(...p2.geom.map((g) => g.top)) - Math.min(...p2.geom.map((g) => g.top)) <= 12 && p2.progSW <= p2.progCW + 2 && /条音轨/.test(p2.sums[1]) && /条转换轨/.test(p2.sums[2]) && p2.cur.filter((c) => c === 'step').length === 1, JSON.stringify({ geom: p2.geom, sw: p2.progSW, cw: p2.progCW, cur: p2.cur, sums: p2.sums }));
      }
    }
    artifacts.finalInner = { w: window.innerWidth, h: window.innerHeight };
  } catch (e) {
    return { checks, errors, shots, shots_expected: expectedShots, artifacts, step, fatal: String((e && e.stack) || e) };
  }
  add('no renderer JS errors during v0.2.3 run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
