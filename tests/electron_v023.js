//__COMMON__
// v0.2.3 acceptance (LOCAL candidate; unpublished) on the retained real workspace, visible window 1440x920 + 1280x800:
// 1) project progress merged: no .pd-tabs; single clickable top progress (stage-step-import|separate|voice|mixer,
//    .step-line, done/current, counts 条音轨/条转换轨/待导出|已导出); clicking switches stage; 1440/1280 single row.
// 2) mixer: Master row ABOVE track rows (single master-row; top < first channel; master-volume -60..6/0.5);
//    advanced 3-band EQ inside FX panel (default folded -> mixer-eq-low/mid/high ±12 step 0.5, mixer-eq-preset
//    「清晰去闷」= low -1 / mid -2 / high +3 / brightness +1.5 / wet 12%, mixer-eq-reset only EQ, channel-reset clears
//    4+EQ); live while playing; export payload eq_low_db/eq_mid_db/eq_high_db + brightness_db/wet/pan/master_gain_db
//    and backend log EQ 低/中/高 + 透亮度…干湿度… + 主增益.
// 3) de_muffle controls: default checked, preset 「清晰（去闷）」/「自然（少电音）」, checkbox toggle; slim bottom bar.
// 4) slim bottom bar: Voice/Mix/New/Separate/ProjectSeparate/Train <=3 .ab-text key items, <=1 warn chip, no legacy
//    secondary text; other pages at 1440 & 1280: no overflow, bar 68/primary 42, content clear, no hscroll.
// New screenshots: 27-project-progress-merged, 28-mixer-master-eq, 30-voice-bottom-slim (29 shot by flow).
(async () => {
  const expectedShots = ['27-project-progress-merged.png', '28-mixer-master-eq.png', '30-voice-bottom-slim.png'];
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

    // ============================================================ 2) MIXER: MASTER TOP + ADVANCED EQ + EXPORT
    STEP('mixer');
    add('project-mixer navigated', await gotoOk(`#/projects/${pid}?stage=mixer`, ['混音'], 1700));
    await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
    await sleep2(1100);
    const rows = $$('[data-testid=channel]').filter(visible);
    const masters = $$('[data-testid=master-row]');
    const master = masters[0];
    const mg = master ? (() => { const r = master.getBoundingClientRect(); return { top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height) }; })() : null;
    const rgeom = rows.map((r) => { const b = r.getBoundingClientRect(); return { top: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height) }; });
    add('mixer: Master row is ABOVE track rows (single master-row; master top < first channel; rows below)', masters.length === 1 && !!master && rgeom.length >= 2 && mg.top < rgeom[0].top && rgeom.every((g, i) => i === 0 || g.top > rgeom[i - 1].top + 20), JSON.stringify({ masters: masters.length, master: mg, rows: rgeom }));
    const mvol = master ? master.querySelector('[data-testid=master-volume]') : null;
    const mvolV = master ? master.querySelector('[data-testid=master-volume-value]') : null;
    const attrs = (el) => el ? { min: el.getAttribute('min'), max: el.getAttribute('max'), step: el.getAttribute('step'), value: el.value, aria: el.getAttribute('aria-label'), type: el.getAttribute('type') } : null;
    add('mixer master: master-volume -60..6 step 0.5 default 0 (aria 主音量), value 0.0 dB; master row has no waveform/fx-toggle; export summary text present', attrs(mvol) && attrs(mvol).min === '-60' && attrs(mvol).max === '6' && attrs(mvol).step === '0.5' && Number(attrs(mvol).value) === 0 && /主音量/.test(attrs(mvol).aria || '') && !!mvolV && /0(\.0)?\s*dB/.test(norm(mvolV.innerText)) && !master.querySelector('[data-testid=waveform]') && !master.querySelector('[data-testid=mixer-fx-toggle]') && /导出格式|参与导出|保存至/.test(norm(master.innerText)), JSON.stringify({ vol: attrs(mvol), v: mvolV && norm(mvolV.innerText), text: norm(master.innerText).slice(0, 100) }));
    const toneCh = rows.find((c) => /test01/.test(norm((c.querySelector('.ch-name') || {}).innerText || ''))) || rows[rows.length - 1];
    const chName = norm((toneCh.querySelector('.ch-name') || {}).innerText || '');
    add('mixer: converted row title = 音色名 test01 (no →); rows include 伴奏/人声/test01 (below Master)', /test01/.test(chName) && rows.some((r) => /伴奏/.test(norm((r.querySelector('.ch-name') || {}).innerText || ''))), JSON.stringify({ chName, names: rows.map((r) => norm((r.querySelector('.ch-name') || {}).innerText || '')) }));
    // default EQ/FX collapsed
    const fxBtn = toneCh.querySelector('[data-testid=mixer-fx-toggle]');
    add('mixer default: FX + advanced EQ collapsed — no mixer-fx-panel / mixer-eq-low/mid/high/preset/reset in DOM; toggle aria-expanded=false', !!fxBtn && fxBtn.getAttribute('aria-expanded') === 'false' && !$('[data-testid=mixer-fx-panel]') && !$('[data-testid=mixer-eq-low]') && !$('[data-testid=mixer-eq-mid]') && !$('[data-testid=mixer-eq-high]') && !$('[data-testid=mixer-eq-preset]') && !$('[data-testid=mixer-eq-reset]'), JSON.stringify({ toggle: !!fxBtn, expanded: fxBtn && fxBtn.getAttribute('aria-expanded'), eq: $$('[data-testid^=mixer-eq-]').map((e) => e.getAttribute('data-testid')) }));
    await scrollMainTop();
    await sleep2(800);
    await shot('06-project-mixer.png'); // default collapsed state with Master on top + slim bar (updated)
    // open FX -> EQ controls
    if (fxBtn) fxBtn.click();
    await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-eq-low]'), 6000);
    await sleep2(750);
    const br = $('[data-testid=mixer-tone-brightness]'), wt = $('[data-testid=mixer-tone-wet]'), pn = $('[data-testid=mixer-pan]');
    const eql = $('[data-testid=mixer-eq-low]'), eqm = $('[data-testid=mixer-eq-mid]'), eqh = $('[data-testid=mixer-eq-high]');
    const eqPreset = $('[data-testid=mixer-eq-preset]'), eqReset = $('[data-testid=mixer-eq-reset]');
    const val = (id) => { const e = $(`[data-testid=${id}]`); return e ? norm(e.innerText) : null; };
    add('mixer EQ open: mixer-eq-low/mid/high in mixer-fx-panel — range -12..12 step 0.5 default 0, aria 低音/中音/高音; values 0.0 dB', !!eql && !!eqm && !!eqh && [eql, eqm, eqh].every((e) => attrs(e).min === '-12' && attrs(e).max === '12' && attrs(e).step === '0.5' && Number(attrs(e).value) === 0) && /低音/.test(attrs(eql).aria || '') && /中音/.test(attrs(eqm).aria || '') && /高音/.test(attrs(eqh).aria || '') && /0(\.0)?\s*dB/.test(val('mixer-eq-low-value') || '') && /0(\.0)?\s*dB/.test(val('mixer-eq-mid-value') || '') && /0(\.0)?\s*dB/.test(val('mixer-eq-high-value') || ''), JSON.stringify({ low: attrs(eql), mid: attrs(eqm), high: attrs(eqh), vals: [val('mixer-eq-low-value'), val('mixer-eq-mid-value'), val('mixer-eq-high-value')] }));
    add('mixer EQ: 「清晰去闷」preset button (mixer-eq-preset) + EQ-only reset (mixer-eq-reset) present in FX panel', !!eqPreset && !!eqReset && /清晰去闷/.test(norm(eqPreset.innerText)), JSON.stringify({ preset: eqPreset ? norm(eqPreset.innerText) : null, reset: eqReset ? norm(eqReset.innerText) : null }));
    // live: play; set brightness/wet/pan + EQ changes; no restart
    const tplay = $('[data-testid=transport-play]');
    const tRoot = () => $('[data-testid=transport]');
    const trPlaying = () => { const t = tRoot(); return t ? t.getAttribute('data-playing') : null; };
    if (tplay) tplay.click();
    await waitFor(() => trPlaying() === 'true', 6000);
    await sleep2(700);
    const setRange = (el, v) => { if (!el) return; const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
    setRange(br, 6); setRange(wt, 50); setRange(pn, -0.3); setRange(eql, -2); setRange(eqh, 4); await sleep2(800);
    const live1 = { playing: trPlaying(), br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, eql: eql && eql.value, eqh: eqh && eqh.value, brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), pnV: val('mixer-pan-value'), eqlV: val('mixer-eq-low-value'), eqhV: val('mixer-eq-high-value') };
    add('mixer EQ live: playing; set brightness +6/50%/pan -0.3 + EQ low -2/high +4 → displays +6.0 dB / 50% / 左 30% / -2.0 dB / +4.0 dB; playback not interrupted', live1.playing === 'true' && Number(live1.eql) === -2 && Number(live1.eqh) === 4 && /\+6(\.0)?\s*dB/.test(live1.brV || '') && /50\s*%/.test(live1.wtV || '') && /左\s?30/.test(live1.pnV || '') && /-2(\.0)?\s*dB/.test(live1.eqlV || '') && /\+4(\.0)?\s*dB/.test(live1.eqhV || ''), JSON.stringify(live1));
    // EQ-only reset: EQ -> 0, brightness/wet stay; playing continues
    if (eqReset) eqReset.click();
    await sleep2(800);
    const afterEqReset = { playing: trPlaying(), eql: eql && eql.value, eqm: eqm && eqm.value, eqh: eqh && eqh.value, br: br && br.value, wt: wt && wt.value, eqlV: val('mixer-eq-low-value'), brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value') };
    add('mixer EQ reset (mixer-eq-reset): only EQ back to 0 (0/0/0); brightness +6 & wet 50% kept; playback continues', afterEqReset.playing === 'true' && Number(afterEqReset.eql) === 0 && Number(afterEqReset.eqm) === 0 && Number(afterEqReset.eqh) === 0 && Number(afterEqReset.br) === 6 && Number(afterEqReset.wt) === 50 && /0(\.0)?\s*dB/.test(afterEqReset.eqlV || '') && /\+6(\.0)?\s*dB/.test(afterEqReset.brV || '') && /50\s*%/.test(afterEqReset.wtV || ''), JSON.stringify(afterEqReset));
    // channel-reset clears volume/pan/brightness/wet AND EQ
    const resetBtn = toneCh.querySelector('[data-testid=channel-reset]');
    const wasEnabled = !!resetBtn && resetBtn.disabled === false;
    if (resetBtn) resetBtn.click();
    await sleep2(850);
    const afterChReset = { br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, eql: eql && eql.value, eqm: eqm && eqm.value, eqh: eqh && eqh.value, vol: (toneCh.querySelector('[data-testid=mixer-volume]') || {}).value, resetDisabled: resetBtn ? resetBtn.disabled : null };
    add('mixer 重置 (channel-reset): clears volume + pan + brightness + wet + EQ (all 0); button returns disabled', wasEnabled && Number(afterChReset.br) === 0 && Number(afterChReset.wt) === 0 && Number(afterChReset.pn) === 0 && Number(afterChReset.eql) === 0 && Number(afterChReset.eqm) === 0 && Number(afterChReset.eqh) === 0 && Number(afterChReset.vol) === 0 && afterChReset.resetDisabled === true, JSON.stringify(afterChReset));
    // 「清晰去闷」preset: low -1 / mid -2 / high +3 / brightness +1.5 / wet 12%; then pan -0.3 + extra EQ? keep preset; master -3
    if (!trPlaying || trPlaying() !== 'true') { if (tplay) tplay.click(); await waitFor(() => trPlaying() === 'true', 5000); }
    if (eqPreset) eqPreset.click();
    await sleep2(900);
    const presetState = { eql: eql && eql.value, eqm: eqm && eqm.value, eqh: eqh && eqh.value, br: br && br.value, wt: wt && wt.value, pn: pn && pn.value, eqlV: val('mixer-eq-low-value'), eqmV: val('mixer-eq-mid-value'), eqhV: val('mixer-eq-high-value'), brV: val('mixer-tone-brightness-value'), wtV: val('mixer-tone-wet-value'), playing: trPlaying() };
    add('mixer EQ preset 「清晰去闷」: low -1.0 / mid -2.0 / high +3.0 / brightness +1.5 dB / wet 12% (displays -1.0 / -2.0 / +3.0 / +1.5 dB / 12%); playback continues', Number(presetState.eql) === -1 && Number(presetState.eqm) === -2 && Number(presetState.eqh) === 3 && Number(presetState.br) === 1.5 && Number(presetState.wt) === 12 && /-1(\.0)?\s*dB/.test(presetState.eqlV || '') && /-2(\.0)?\s*dB/.test(presetState.eqmV || '') && /\+3(\.0)?\s*dB/.test(presetState.eqhV || '') && /\+1\.5\s*dB/.test(presetState.brV || '') && /12\s*%/.test(presetState.wtV || '') && presetState.playing === 'true', JSON.stringify(presetState));
    // pan -0.3, master -3; FX toggle summary/aria/title now includes EQ; still playing
    setRange(pn, -0.3); setRange(mvol, -3); await sleep2(850);
    const live2 = { playing: trPlaying(), pn: pn && pn.value, pnV: val('mixer-pan-value'), mvol: mvol && mvol.value, mvolV: mvolV ? norm(mvolV.innerText) : null, fxText: fxBtn ? norm(fxBtn.innerText) : null, fxAria: fxBtn ? fxBtn.getAttribute('aria-label') : null, fxTitle: fxBtn ? fxBtn.getAttribute('title') : null, hasFx: !!fxBtn && fxBtn.classList.contains('has-fx'), dot: !!(fxBtn && fxBtn.querySelector('.fx-dot')) };
    const fxMeta = (live2.fxAria || '') + ' ' + (live2.fxTitle || '');
    add('mixer live: pan -0.3 → 左 30%; master-volume -3 → -3.0 dB; transport still playing; FX button has-fx+dot, aria/title include EQ 低 -1.0/中 -2.0/高 +3.0 + 透亮 +1.5 + 干湿 12%', live2.playing === 'true' && Math.abs(Number(live2.mvol) + 3) < 0.01 && /-3(\.0)?\s*dB/.test(live2.mvolV || '') && /左\s?30/.test(live2.pnV || '') && live2.hasFx && live2.dot && /EQ/.test(fxMeta) && /低\s*-1(\.0)?/.test(fxMeta) && /中\s*-2(\.0)?/.test(fxMeta) && /高\s*\+3(\.0)?/.test(fxMeta) && /透亮\s*\+1\.5/.test(fxMeta) && /干湿\s*12%/.test(fxMeta), JSON.stringify(live2));
    // shot 28: scroll so Master top + expanded FX/EQ panel visible while playing
    await sleep2(700);
    try { const m = $('#app-main') || mainEl(); if (master) { m.style.scrollBehavior = 'auto'; const d = master.getBoundingClientRect().top - 74; m.scrollTop = Math.max(0, m.scrollTop + d); } } catch (_) {}
    await sleep2(700);
    await shotWait('28-mixer-master-eq.png');
    artifacts.mixer = { master: mg, rows: rgeom, live1, afterEqReset, afterChReset, preset: presetState, live2 };
    // export: 导出 subtab -> primary; payload eq/master/brightness/wet/pan; backend log
    $('[data-testid=subtab-mixer-export]').click(); await sleep2(1000);
    const beforeX = new Set((await api.jobs(40)).map((j) => j.id));
    const ep = $('[data-testid=action-primary]') || btnByText('导出混音');
    if (ep) { try { ep.scrollIntoView({ block: 'center' }); } catch (_) {} ep.click(); }
    let xjob = null;
    for (let i = 0; i < 90; i++) { const l = await api.jobs(40); const s = l.find((j) => j.task === 'export_mix' && !beforeX.has(j.id)); if (s) { xjob = await waitJob(s.id, 180000); break; } await sleep2(300); }
    add('project export job done (EQ preset + master -3)', !!xjob && xjob.status === 'done', xjob ? String(xjob.error || '') : 'no job');
    const lx = window.__mcLastExport || null;
    const tx = lx && lx.payload && Array.isArray(lx.payload.tracks) ? lx.payload.tracks : [];
    const tTone = tx.find((t) => Number(t.eq_high_db) === 3 || Number(t.brightness_db) === 1.5) || null;
    add('export payload: master_gain_db=-3; converted track eq_low_db=-1, eq_mid_db=-2, eq_high_db=3, brightness_db=1.5, wet=0.12, pan=-0.3, gain_db=0', !!lx && lx.mode === 'project' && Math.abs(Number(lx.payload.master_gain_db) + 3) < 0.01 && !!tTone && Number(tTone.eq_low_db) === -1 && Number(tTone.eq_mid_db) === -2 && Number(tTone.eq_high_db) === 3 && Number(tTone.brightness_db) === 1.5 && Math.abs(Number(tTone.wet) - 0.12) < 0.001 && Math.abs(Number(tTone.pan) + 0.3) <= 0.051 && Number(tTone.gain_db) === 0, JSON.stringify({ master: lx && lx.payload && lx.payload.master_gain_db, tracks: tx.map((t) => ({ s: t.stem_id, g: t.gain_db, pan: t.pan, b: t.brightness_db, w: t.wet, el: t.eq_low_db, em: t.eq_mid_db, eh: t.eq_high_db })) }));
    const xlog = (Array.isArray(xjob && xjob.log) ? xjob.log : []).join('\n');
    const eqM = /EQ\s*低\s*([+-]?\d+(?:\.\d+)?)\s*\/\s*中\s*([+-]?\d+(?:\.\d+)?)\s*\/\s*高\s*([+-]?\d+(?:\.\d+)?)\s*dB/.exec(xlog);
    add('export log: EQ 低 -1.0/中 -2.0/高 +3.0 dB + 透亮度 +1.5 dB，干湿度 12% + 主增益 -3.0 dB (+ default track 0/0)', !!eqM && Math.abs(Number(eqM[1]) + 1) < 0.06 && Math.abs(Number(eqM[2]) + 2) < 0.06 && Math.abs(Number(eqM[3]) - 3) < 0.06 && /透亮度\s*\+1\.5\s*dB，干湿度\s*12%/.test(xlog) && /主增益\s*-3\.0\s*dB/.test(xlog) && /透亮度\s*\+0\.0\s*dB，干湿度\s*0%/.test(xlog), xlog.slice(-520));
    add('export result {rel,path,duration} ~15s', !!xjob && xjob.result && ['rel', 'path', 'duration'].every((k) => k in xjob.result) && Math.abs(Number(xjob.result.duration) - 15.0) < 0.6, JSON.stringify(xjob && xjob.result));
    artifacts.export = { result: xjob && xjob.result, payload_tracks: tx, log_eq: eqM ? eqM[0] : null, last_export: lx };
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
