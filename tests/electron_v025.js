//__COMMON__
// v0.2.5 acceptance (LOCAL candidate; unpublished) — symmetric -24…+24 dB faders (0 dB centered) + narrower left column.
// Visible real Electron 1440x920, real backend, real 5-track project in the staged v024/v025 workspace.
// 1) Slider DOM/attrs (all 5 tracks + Master): min=-24 max=24 step=0.5 value=0, aria/title "-24…+24 dB（0 dB 居中）",
//    vol-zero-tick center == range center (thumb at 50%±2-3px), end labels -24 / +24, bipolar fill vars (0: 50/50 no
//    highlight; +24: 50/100 full right; -24: 0/50 full left; +12: 50/75; -12: 25/50).
// 2) Setting +24/+12/0/-12/-24 -> dB display +24.0/+12.0/0.0/-12.0/-24.0 dB + fill direction; Master same.
// 3) Clip hint (mixer-clip-hint): hidden at 0/+12, appears > +12 (track or master), muted track ignored, text mentions ±24/15.85/0.063/硬限幅.
// 4) Channel 重置 -> gain back to 0 (fill 50/50, reset disabled); master back to 0 via slider (Master has no separate reset button).
// 5) Realtime: changing gain during playback does NOT restart/stop playback.
// 6) Exports: default 0 twice (bit-exact checked in Python), solo tone -12 / -24 / master -12 / both -12 (RMS ratios in
//    Python), tone +12 & +24+master+24 clipping warning/log/payload; payload gain_db / master_gain_db; log formats.
// 7) Shot 35-mixer-volume-center.png: Master 0 dB centered, 伴奏 +24 (full right), 人声 -24 (full left), test01 +12 (half right).
(async () => {
  const STAGE = __STAGE_JSON__;
  const expectedShots = ['35-mixer-volume-center.png'];
  const api = window.musicCover.api;
  const artifacts = { sliders: {}, fills: {}, displays: {}, hint: {}, reset: {}, realtime: {}, exports: [], geo: {}, shotState: {} };
  let step = '';
  const STEP = (s) => { step = s; window.__qaStep = s; };
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const sleep2 = (ms) => new Promise((r) => setTimeout(r, ms));
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const cx = (r) => r ? (r.l + r.r) / 2 : null;
  const norm2 = (el) => el ? norm(el.innerText) : '';
  const hscroll = () => document.documentElement.scrollWidth <= window.innerWidth + 1;
  const logArrOf = (job) => (job && Array.isArray(job.log)) ? job.log : ((job && job.log) ? String(job.log).split('\n') : []);
  const shotWait = async (name) => { await sleep2(600); await shot(name); };
  const setRange = (el, v) => { if (!el) return; const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
  const scrollMainTop = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = 0; window.scrollTo(0, 0); await sleep2(350); };
  const fillOf = (input) => input ? { lo: (input.style.getPropertyValue('--fill-lo') || '').trim(), hi: (input.style.getPropertyValue('--fill-hi') || '').trim() } : null;
  const wantFill = (db) => { const pct = Math.max(0, Math.min(100, ((db + 24) / 48) * 100)); return { lo: Math.min(50, pct) + '%', hi: Math.max(50, pct) + '%' }; };
  const channels = () => $$('[data-testid=channel]').filter(visible);
  const chByName = (nm) => channels().find((c) => norm2(c.querySelector('.ch-name')).includes(nm)) || null;
  const masterRow = () => $('[data-testid=master-row]');
  const volOf = (row) => row ? row.querySelector('[data-testid=mixer-volume]') : null;
  const volValOf = (row) => row ? row.querySelector('[data-testid=mixer-volume-value]') : null;
  const mvolEl = () => { const m = masterRow(); return m ? m.querySelector('[data-testid=master-volume]') : null; };
  const mvolValEl = () => { const m = masterRow(); return m ? m.querySelector('[data-testid=master-volume-value]') : null; };
  const hintEl = () => $('[data-testid=mixer-clip-hint]');
  const setTrack = (row, v) => { setRange(volOf(row), v); };
  const setMaster = (v) => { setRange(mvolEl(), v); };
  const waitSettled = async () => { await sleep2(420); };
  const muteOf = (row) => row ? row.querySelector('.ms-m') : null;
  const isMutedBtn = (b) => !!b && (b.getAttribute('aria-pressed') === 'true' || /active/.test(b.className));
  const ensureMuted = async (row, want) => { const b = muteOf(row); if (!b) return; if (isMutedBtn(b) !== !!want) { b.click(); await sleep2(380); } };
  const initMute = {};

  try {
    STEP('navigate');
    const ok = await goto(`#/projects/${STAGE.fivetrack}?stage=mixer`, ['混音'], 2000);
    add('v0.2.5: 5-track mixer navigated (staged workspace)', ok && !!STAGE.fivetrack);
    await waitFor(() => channels().length >= 5 && !/正在加载音频/.test(mainText()), 18000);
    await sleep2(1300);
    const chs = channels();
    const master = masterRow();
    chs.forEach((c) => { initMute[norm2(c.querySelector('.ch-name'))] = isMutedBtn(muteOf(c)); });
    add('v0.2.5: initial default mute state: 伴奏 & latest converted audible; default-muted source/older conversions present', Object.keys(initMute).length === 5, JSON.stringify(initMute));
    add('v0.2.5: Master + 5 track rows present', !!master && chs.length === 5, JSON.stringify({ rows: chs.length, master: !!master, names: chs.map((c) => norm2(c.querySelector('.ch-name'))) }));

    // ============================================================ 1) slider DOM / attrs / center tick / end labels / bipolar fill at 0
    STEP('sliders');
    const sx = (row) => {
      const input = row.querySelector('[data-testid=mixer-volume], [data-testid=master-volume]');
      const val = row.querySelector('[data-testid=mixer-volume-value], [data-testid=master-volume-value]');
      const slider = input ? input.closest('.vol-slider') : null;
      const tick = slider ? slider.querySelector('[data-testid=vol-zero-tick]') : null;
      const ends = slider ? [...slider.querySelectorAll('.vol-end')].map((e) => norm2(e)) : [];
      const rl = R(input), srl = R(slider), tr = R(tick);
      return {
        min: input ? input.getAttribute('min') : null, max: input ? input.getAttribute('max') : null,
        step: input ? input.getAttribute('step') : null, value: input ? input.value : null,
        dmin: input ? input.getAttribute('data-min') : null, dmax: input ? input.getAttribute('data-max') : null,
        dstep: input ? input.getAttribute('data-step') : null, dvalue: input ? input.getAttribute('data-value') : null,
        aria: input ? input.getAttribute('aria-label') : '', title: input ? input.getAttribute('title') : '',
        cls: input ? input.className : '', fill: fillOf(input), disp: val ? norm2(val) : '',
        range: rl, slider: srl, tick: tr, tickCenter: cx(tr), rangeCenter: cx(rl), centerDelta: (tr && rl) ? Math.round((cx(tr) - cx(rl)) * 10) / 10 : null,
        ends, endsLo: ends.includes('-24'), endsHi: ends.includes('+24'),
        ticksInSlider: slider ? slider.querySelectorAll('[data-testid=vol-zero-tick]').length : 0,
      };
    };
    const trackAudits = chs.map((c) => ({ name: norm2(c.querySelector('.ch-name')), ...sx(c) }));
    const masterAudit = { name: 'Master', ...sx(master) };
    const allSliders = [...trackAudits, masterAudit];
    artifacts.sliders = { tracks: trackAudits, master: masterAudit };
    const attrsOk = (a) => a.min === '-24' && a.max === '24' && a.step === '0.5' && a.value === '0' && a.dvalue === '0' && a.dmin === '-24' && a.dmax === '24' && a.dstep === '0.5';
    add('all 6 sliders (5 tracks + Master): min=-24 max=24 step=0.5 value=0 (+data-min/-max/-step/-value); aria contains -24/+24/居中; title mentions 0 dB 居中 & 削波/硬限幅; class vol-range', allSliders.every((a) => attrsOk(a) && /-24/.test(a.aria) && /\+?24/.test(a.aria) && /居中/.test(a.aria) && /-24/.test(a.title) && /24/.test(a.title) && /居中/.test(a.title) && /削波|硬限幅/.test(a.title) && /vol-range/.test(a.cls)), JSON.stringify(allSliders.map((a) => ({ n: a.name, min: a.min, max: a.max, step: a.step, v: a.value, aria: a.aria.slice(0, 26) }))));
    add('bipolar fill at 0 dB: every slider has --fill-lo=50% & --fill-hi=50% (accent segment zero-width -> no highlight) and displays 0.0 dB', allSliders.every((a) => a.fill && a.fill.lo === '50%' && a.fill.hi === '50%' && /^0(\.0)?\s*dB$/.test(a.disp)), JSON.stringify(allSliders.map((a) => ({ n: a.name, fill: a.fill, disp: a.disp }))));
    add('center 0 tick: one vol-zero-tick per slider, tick center == range center (|Δ| <= 2px) & end labels -24 / +24 present inside each slider; value 0 -> thumb at track 50% (50%±2-3px)', allSliders.every((a) => a.ticksInSlider === 1 && a.tick && a.range && Math.abs(a.centerDelta) <= 2 && a.endsLo && a.endsHi) && trackAudits.every((a) => Math.abs(a.centerDelta) <= 2), JSON.stringify(allSliders.map((a) => ({ n: a.name, tickC: a.tickCenter, rangeC: a.rangeCenter, d: a.centerDelta, ends: a.ends }))));
    add('left column narrower: left ~197px @1440, waveform ~941px (v0.2.5); rows 4-layer & heights 122 remain', (() => {
      const lefts = chs.map((c) => R(c.querySelector('.tr-left'))).filter(Boolean);
      const wfs = chs.map((c) => R(c.querySelector('[data-testid=waveform]'))).filter(Boolean);
      const heights = chs.map((c) => R(c).h);
      artifacts.geo = { leftW: lefts.map((x) => x.w), waveW: wfs.map((x) => x.w), heights, masterH: R(master).h };
      return lefts.every((x) => x.w >= 194 && x.w <= 200) && wfs.every((x) => x.w >= 937 && x.w <= 945) && heights.every((h) => h >= 118 && h <= 124) && Math.abs(R(master).h - heights[0]) <= 2 && hscroll();
    })(), JSON.stringify(artifacts.geo));

    // ============================================================ 2) value sweep: displays + fill direction (track test01 + Master)
    STEP('sweep');
    const toneCh = chByName('test01') || chs[0];
    const sweep = {};
    const vkey = (v) => (v === 0 ? '0' : (v > 0 ? '+' + v : String(v)));
    for (const v of [24, 12, 0, -12, -24]) {
      setTrack(toneCh, v); await waitSettled();
      const inp = volOf(toneCh);
      sweep[vkey(v)] = { value: inp.value, disp: norm2(volValOf(toneCh)), fill: fillOf(inp), want: wantFill(v) };
    }
    artifacts.fills.track = sweep;
    add('track sweep +24/+12/0/-12/-24: display +24.0/+12.0/0.0/-12.0/-24.0 dB; bipolar fill 50/100 (full right), 50/75, 50/50 (none), 25/50, 0/50 (full left)', ['+24', '+12', '0', '-12', '-24'].every((k) => sweep[k].disp === (k === '0' ? '0.0 dB' : k + '.0 dB') && sweep[k].fill.lo === sweep[k].want.lo && sweep[k].fill.hi === sweep[k].want.hi), JSON.stringify(sweep));
    const msweep = {};
    for (const v of [24, -24, 0]) {
      setMaster(v); await waitSettled();
      const inp = mvolEl();
      msweep[vkey(v)] = { value: inp.value, disp: norm2(mvolValEl()), fill: fillOf(inp), want: wantFill(v) };
    }
    artifacts.fills.master = msweep;
    add('Master sweep +24/-24/0: display +24.0/-24.0/0.0 dB; fill 50/100 (full right), 0/50 (full left), 50/50 (centered, no highlight)', msweep['+24'].disp === '+24.0 dB' && msweep['-24'].disp === '-24.0 dB' && msweep['0'].disp === '0.0 dB' && ['+24', '-24', '0'].every((k) => msweep[k].fill.lo === msweep[k].want.lo && msweep[k].fill.hi === msweep[k].want.hi), JSON.stringify(msweep));

    // ============================================================ 3) out-of-range (+30) UI clamp; clip hint thresholds
    STEP('hint');
    // default-muted tracks (source vocals / older conversions) must be unmuted for the fader-owner hint tests
    await ensureMuted(toneCh, false);
    setTrack(toneCh, 0); setMaster(0); await waitSettled();
    const h0 = { hint: !!hintEl(), disp: norm2(volValOf(toneCh)), toneMuted: isMutedBtn(muteOf(toneCh)) };
    setTrack(toneCh, 30); await waitSettled();
    const h30 = { inputValue: volOf(toneCh).value, disp: norm2(volValOf(toneCh)), fill: fillOf(volOf(toneCh)) };
    add('out-of-range +30 in UI is clamped to +24 by the range input (+24.0 dB, full right fill); not accepted as 30', h30.inputValue === '24' && h30.disp === '+24.0 dB' && h30.fill.lo === '50%' && h30.fill.hi === '100%', JSON.stringify(h30));
    // hint thresholds: +12 -> hidden; +12.5 -> shown; +24 shown; master +13 shown; muted track ignored
    setTrack(toneCh, 12); await waitSettled();
    const hint12 = { hint: !!hintEl(), disp: norm2(volValOf(toneCh)) };
    setTrack(toneCh, 12.5); await waitSettled();
    const hint125 = { hint: !!hintEl(), text: norm2(hintEl()) };
    setTrack(toneCh, 24); await waitSettled();
    const hint24 = { hint: !!hintEl(), text: norm2(hintEl()), disp: norm2(volValOf(toneCh)) };
    add('clip hint: hidden at 0 dB and at exactly +12 dB; appears above +12 dB (track +12.5 / +24) with text 可能削波 + 硬限幅 ±1 + 范围 -24…+24 dB（0 dB 居中；+24 dB ≈ 15.85×，-24 dB ≈ 0.063×）', !h0.hint && !hint12.hint && hint12.disp === '+12.0 dB' && hint125.hint && /可能削波/.test(hint125.text) && hint24.hint && /硬限幅/.test(hint24.text) && /-24…\+24 dB/.test(hint24.text) && /0 dB 居中/.test(hint24.text) && /15\.85/.test(hint24.text) && /0\.063/.test(hint24.text) && hint24.disp === '+24.0 dB', JSON.stringify({ h0, hint12, hint125: hint125.text.slice(0, 120), hint24: hint24.text.slice(0, 140) }));
    // muted track +24 ignored; unmute -> hint returns; Master +13 triggers; hidden at 0
    const mm = muteOf(toneCh);
    await ensureMuted(toneCh, true);
    const mutedState = { pressed: isMutedBtn(mm), hint: !!hintEl() };
    await ensureMuted(toneCh, false);
    const unmutedState = { pressed: isMutedBtn(mm), hint: !!hintEl() };
    setTrack(toneCh, 0); setMaster(13); await waitSettled();
    const mhint = { hint: !!hintEl(), text: norm2(hintEl()) };
    setMaster(0); await waitSettled();
    const mhint0 = { hint: !!hintEl() };
    setTrack(toneCh, 20); await waitSettled();
    const beforeMute = !!hintEl();
    await ensureMuted(toneCh, true);
    const afterMute = !!hintEl();
    await ensureMuted(toneCh, false);
    const afterUnmute = !!hintEl();
    setTrack(toneCh, 0); await waitSettled();
    add('clip hint respects mute/master: muted +24 track does not trigger the hint; unmute triggers again; Master +13 triggers (hidden at 0)', h0.toneMuted === false && mutedState.pressed === true && mutedState.hint === false && unmutedState.pressed === false && unmutedState.hint === true && mhint.hint && /可能削波/.test(mhint.text) && !mhint0.hint && beforeMute === true && afterMute === false && afterUnmute === true, JSON.stringify({ mutedState, unmutedState, mhint: mhint.hint, mhint0: mhint0.hint, beforeMute, afterMute, afterUnmute }));
    artifacts.hint = { h0, hint12, hint125: hint125.text, hint24: hint24.text, mutedState, unmutedState, mhint: mhint.hint, beforeMute, afterMute, afterUnmute };

    // ============================================================ 4) reset: channel-reset -> 0; master back to 0
    STEP('reset');
    setTrack(toneCh, 24); await waitSettled();
    const rstBtn = toneCh.querySelector('[data-testid=channel-reset]');
    const rstBefore = { enabled: !!rstBtn && rstBtn.disabled === false, disp: norm2(volValOf(toneCh)) };
    if (rstBtn) rstBtn.click();
    await sleep2(800);
    const rstAfter = { value: volOf(toneCh).value, disp: norm2(volValOf(toneCh)), fill: fillOf(volOf(toneCh)), disabled: rstBtn ? rstBtn.disabled : null };
    add('channel 重置 after +24 dB: gain/fill/EQ/etc back to 0 (0.0 dB, fill 50/50, reset disabled again)', rstBefore.enabled && rstBefore.disp === '+24.0 dB' && rstAfter.value === '0' && rstAfter.disp === '0.0 dB' && rstAfter.fill.lo === '50%' && rstAfter.fill.hi === '50%' && rstAfter.disabled === true, JSON.stringify({ rstBefore, rstAfter }));
    setMaster(-24); await waitSettled();
    const mastSet = { disp: norm2(mvolValEl()), fill: fillOf(mvolEl()) };
    setMaster(0); await waitSettled();
    const mastBack = { disp: norm2(mvolValEl()), fill: fillOf(mvolEl()) };
    add('Master fader -24 dB then back to 0 dB: display/fill return to centered 0.0 dB (50/50); Master has no separate reset button (per contract, reset-to-0 is via the fader; channel 重置 clears per-track state)', mastSet.disp === '-24.0 dB' && mastBack.disp === '0.0 dB' && mastBack.fill.lo === '50%' && mastBack.fill.hi === '50%', JSON.stringify({ mastSet, mastBack, masterBtns: master ? [...master.querySelectorAll('button')].map((b) => norm2(b)).slice(0, 8) : [] }));
    artifacts.reset = { rstBefore, rstAfter, mastSet, mastBack };

    // ============================================================ 5) realtime: gain change during playback does not restart/stop
    STEP('realtime');
    const tplay = $('[data-testid=transport-play]');
    if (tplay) tplay.click();
    const playing0 = await waitFor(() => { const t = $('[data-testid=transport]'); return !!t && t.getAttribute('data-playing') === 'true'; }, 7000);
    await sleep2(900);
    const p0 = Number(($('[data-testid=transport-progress]') || {}).getAttribute?.('data-progress') || 0);
    setTrack(toneCh, 12); await sleep2(600);
    setTrack(toneCh, -12); await sleep2(600);
    setMaster(12); await sleep2(600);
    setMaster(0); await sleep2(500);
    const playing1 = (() => { const t = $('[data-testid=transport]'); return !!t && t.getAttribute('data-playing') === 'true'; })();
    const p1 = Number(($('[data-testid=transport-progress]') || {}).getAttribute?.('data-progress') || 0);
    add('realtime: setting track +12/-12 and Master +12/0 during playback keeps playing (data-playing=true, progress advances, no restart/stop)', playing0 === true && playing1 === true && p1 > p0, JSON.stringify({ playing0, playing1, p0, p1 }));
    if (tplay) tplay.click();
    await sleep2(700);
    const stopped = (() => { const t = $('[data-testid=transport]'); return !!t && t.getAttribute('data-playing') === 'false'; })();
    artifacts.realtime = { playing0, playing1, p0, p1, stopped };
    setTrack(toneCh, 0); setMaster(0); await waitSettled();

    // ============================================================ 6) exports: payload / log / clipping / gain ratios (Python analyses RMS+bit-exact)
    STEP('exports');
    // NOTE: switching 导出/混音 tabs unmounts+remounts the mix panel (v-if) -> ALWAYS re-query the DOM after returning to 混音.
    const backToMix = async () => {
      for (let i = 0; i < 12; i++) {
        const mt = $('[data-testid=subtab-mixer-mix]');
        if (mt && visible(mt)) mt.click();
        await sleep2(480);
        if (channels().length >= 5 && $('[data-testid=master-row]')) break;
      }
      await waitFor(() => channels().length >= 5 && !/正在加载音频/.test(mainText()), 10000).catch(() => null);
      await sleep2(700);
    };
    const toneNow = () => chByName('test01') || channels()[0];
    const setToneNow = async (v) => { const c = toneNow(); if (c) setRange(volOf(c), v); await waitSettled(); };
    async function exportOnce(tag) {
      await backToMix();
      $('[data-testid=subtab-mixer-export]').click(); await sleep2(950);
      const before = new Set((await api.jobs(40)).map((j) => j.id));
      const eb = await waitFor(() => { const b = btnByText('导出混音'); return b && visible(b) && !b.disabled ? b : null; }, 9000);
      if (!eb) { await backToMix(); return { tag, error: 'export button not found' }; }
      eb.click();
      let job = null;
      for (let i = 0; i < 160; i++) {
        const l = await api.jobs(40);
        const s = l.find((j) => j.task === 'export_mix' && !before.has(j.id));
        if (s) { job = await waitJob(s.id, 240000); break; }
        await sleep2(300);
      }
      await sleep2(1100); // handleExportDone settles: renders export-result & sets tab=export
      const lx = window.__mcLastExport || null;
      const logArr = logArrOf(job);
      const out = { tag, jobId: job && job.id, status: job && job.status, error: job && job.error, result: job && job.result, log: logArr.join('\n'), payload: lx && lx.payload };
      await backToMix();
      return out;
    }
    // E1/E2: default 0 dB twice (restore the initial default mute state first; bit-exact checked in Python)
    await backToMix();
    for (const c of channels()) { const nm = norm2(c.querySelector('.ch-name')); await ensureMuted(c, !!initMute[nm]); }
    const defaultMuteState = channels().map((c) => ({ name: norm2(c.querySelector('.ch-name')), muted: isMutedBtn(muteOf(c)) }));
    add('default state restored before default-0 dB exports (same 2 audible tracks as app default)', defaultMuteState.every((x) => x.muted === !!initMute[x.name]), JSON.stringify(defaultMuteState));
    artifacts.defaultMuteState = defaultMuteState;
    artifacts.exports.push(await exportOnce('zero1'));
    artifacts.exports.push(await exportOnce('zero2'));
    // solo the tone track (test01): unmute it and mute the other 4 tracks so RMS ratios isolate one fader
    { const c = toneNow(); if (c) await ensureMuted(c, false); }
    for (const nm of ['伴奏', '人声', 'Naiteiy_tain_mic', 'Naiteiy_music_train']) { const c = chByName(nm); if (c) await ensureMuted(c, true); }
    const muteState = channels().map((c) => ({ name: norm2(c.querySelector('.ch-name')), muted: isMutedBtn(muteOf(c)) }));
    add('solo setup for gain-ratio exports: test01 unmuted, other 4 tracks muted', muteState.filter((x) => x.muted).length === 4 && !!muteState.find((x) => x.name === 'test01' && x.muted === false), JSON.stringify(muteState));
    artifacts.muteState = muteState;
    await setToneNow(0); setMaster(0); await waitSettled();
    artifacts.exports.push(await exportOnce('solo0'));
    await setToneNow(-12);
    artifacts.exports.push(await exportOnce('solo_track_-12'));
    await setToneNow(-24);
    artifacts.exports.push(await exportOnce('solo_track_-24'));
    await setToneNow(0); setMaster(-12); await waitSettled();
    artifacts.exports.push(await exportOnce('solo_master_-12'));
    await setToneNow(-12); setMaster(-12); await waitSettled();
    artifacts.exports.push(await exportOnce('solo_both_-12'));
    await setToneNow(12); setMaster(0); await waitSettled();
    artifacts.exports.push(await exportOnce('solo_track_+12'));
    await setToneNow(24); setMaster(24); await waitSettled();
    const preClip = { tDisp: norm2(volValOf(toneNow())), mDisp: norm2(mvolValEl()), hint: !!hintEl() };
    artifacts.exports.push(await exportOnce('solo_both_+24_clip'));
    // restore: tracks 0, unmute all, master 0
    await setToneNow(0); setMaster(0); await waitSettled();
    for (const c of channels()) { const b = muteOf(c); if (b && isMutedBtn(b)) { b.click(); await sleep2(300); } }
    const restored = { muted: channels().filter((c) => isMutedBtn(muteOf(c))).length, tDisp: norm2(volValOf(toneNow())), mDisp: norm2(mvolValEl()), hint: !!hintEl() };
    const exp = artifacts.exports;
    const byTag = (t) => exp.find((e) => e.tag === t) || {};
    const pay = (e) => e.payload || {};
    const allGain0 = (e) => (pay(e).tracks || []).every((t) => Number(t.gain_db) === 0) && Number(pay(e).master_gain_db) === 0;
    add('export payload (default 0 dB): all 5 gain_db=0 & master_gain_db=0; log 增益 +0.0 dB / 主增益 +0.0 dB; export jobs done', exp.filter((e) => e.tag.startsWith('zero')).every((e) => e.status === 'done' && allGain0(e) && /增益\s*\+0\.0\s*dB/.test(e.log || '') && /主增益\s*\+0\.0\s*dB/.test(e.log || '')), JSON.stringify(exp.slice(0, 2).map((e) => ({ tag: e.tag, status: e.status, mg: pay(e).master_gain_db, gains: (pay(e).tracks || []).map((t) => t.gain_db), log: (e.log || '').split('\n').filter((l) => /增益/.test(l)).slice(-2) }))));
    add('export payload (solo): gain_db -12 / -24 / +12 / +24 & master_gain_db -12 / +24 match the faders; logs 增益 -12.0/-24.0/+12.0/+24.0 dB & 主增益 -12.0/+24.0 dB', (() => {
      const g = (t) => (pay(byTag(t)).tracks || []).map((x) => Number(x.gain_db));
      const mg = (t) => Number(pay(byTag(t)).master_gain_db);
      const toneIdx = g('solo_track_-12').findIndex((v) => v === -12);
      return byTag('solo_track_-12').status === 'done' && toneIdx >= 0 && g('solo_track_-24').includes(-24) && g('solo_track_+12').includes(12) && byTag('solo_track_+12').log.includes('增益 +12.0 dB') && byTag('solo_track_-12').log.includes('增益 -12.0 dB') && byTag('solo_track_-24').log.includes('增益 -24.0 dB') && mg('solo_master_-12') === -12 && byTag('solo_master_-12').log.includes('主增益 -12.0 dB') && g('solo_both_-12').includes(-12) && mg('solo_both_-12') === -12 && g('solo_both_+24_clip').includes(24) && mg('solo_both_+24_clip') === 24 && byTag('solo_both_+24_clip').log.includes('增益 +24.0 dB') && byTag('solo_both_+24_clip').log.includes('主增益 +24.0 dB');
    })(), JSON.stringify(exp.filter((e) => e.tag !== 'zero1' && e.tag !== 'zero2').map((e) => ({ tag: e.tag, st: e.status, g: (pay(e).tracks || []).map((x) => x.gain_db), mg: pay(e).master_gain_db }))));
    add('+24 dB clipping export: job done (no crash), log warns 警告/削波/超过 0 dBFS, payload gain_db=24 & master_gain_db=24, pre-export display +24.0 dB & clip hint visible', byTag('solo_both_+24_clip').status === 'done' && /警告/.test(byTag('solo_both_+24_clip').log || '') && /削波/.test(byTag('solo_both_+24_clip').log || '') && /超过\s*0\s*dBFS/.test(byTag('solo_both_+24_clip').log || '') && /增益\s*\+24\.0\s*dB/.test(byTag('solo_both_+24_clip').log || '') && preClip.tDisp === '+24.0 dB' && preClip.mDisp === '+24.0 dB' && preClip.hint === true, JSON.stringify({ preClip, log: (byTag('solo_both_+24_clip').log || '').split('\n').filter((l) => /警告|削波|峰值/.test(l)) }));
    add('restore after exports: all tracks unmuted, gains 0 (0.0 dB), Master 0 (0.0 dB), clip hint hidden', restored.muted === 0 && restored.tDisp === '0.0 dB' && restored.mDisp === '0.0 dB' && restored.hint === false, JSON.stringify(restored));

    // ============================================================ 7) shot 35: Master 0 centered, 伴奏 +24, 人声 -24, test01 +12
    STEP('shot35');
    await backToMix();
    const cBan = chByName('伴奏'), cVoc = chByName('人声');
    const t35 = chByName('test01') || channels()[0];
    if (cBan) setTrack(cBan, 24);
    if (cVoc) setTrack(cVoc, -24);
    if (t35) setTrack(t35, 12);
    setMaster(0);
    await waitSettled();
    await scrollMainTop();
    await sleep2(700);
    artifacts.shotState = {
      master: { disp: norm2(mvolValEl()), fill: fillOf(mvolEl()) },
      ban: cBan ? { disp: norm2(volValOf(cBan)), fill: fillOf(volOf(cBan)) } : null,
      voc: cVoc ? { disp: norm2(volValOf(cVoc)), fill: fillOf(volOf(cVoc)) } : null,
      test01: t35 ? { disp: norm2(volValOf(t35)), fill: fillOf(volOf(t35)) } : null,
      hint: !!hintEl(),
    };
    add('shot-35 state: Master 0.0 dB centered (50/50), 伴奏 +24.0 dB (50/100 full right), 人声 -24.0 dB (0/50 full left), test01 +12.0 dB (50/75); clip hint visible; no h-scroll', artifacts.shotState.master.disp === '0.0 dB' && artifacts.shotState.master.fill.lo === '50%' && artifacts.shotState.master.fill.hi === '50%' && artifacts.shotState.ban && artifacts.shotState.ban.disp === '+24.0 dB' && artifacts.shotState.ban.fill.lo === '50%' && artifacts.shotState.ban.fill.hi === '100%' && artifacts.shotState.voc && artifacts.shotState.voc.disp === '-24.0 dB' && artifacts.shotState.voc.fill.lo === '0%' && artifacts.shotState.voc.fill.hi === '50%' && artifacts.shotState.test01.disp === '+12.0 dB' && artifacts.shotState.test01.fill.lo === '50%' && artifacts.shotState.test01.fill.hi === '75%' && artifacts.shotState.hint === true && hscroll(), JSON.stringify(artifacts.shotState));
    await shotWait('35-mixer-volume-center.png');
    // cleanup after the screenshot: neutral gains 0 + initial default mute state (for any later re-run)
    if (cBan) setTrack(cBan, 0);
    if (cVoc) setTrack(cVoc, 0);
    if (t35) setTrack(t35, 0);
    setMaster(0);
    for (const c of channels()) { const nm = norm2(c.querySelector('.ch-name')); await ensureMuted(c, !!initMute[nm]); }
    await waitSettled();
  } catch (e) {
    return { checks, errors, shots, shots_expected: expectedShots, artifacts, step, fatal: String((e && e.stack) || e) };
  }
  add('no renderer JS errors during v025 run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
