//__COMMON__
// v0.2.6 acceptance (LOCAL candidate, unpublished until release) — English UI option.
// Phases are launched as separate Electron runs because switching language reloads the renderer
// (and restart persistence needs a fresh process):
//   zh_default  : fresh userdata -> default zh; Settings language card; shot 36-settings-language.
//   switch_en   : Settings select -> English; expects the renderer to reload (JS context ends on navigation).
//   en_main     : relaunch -> still EN (restart); full EN traversal/scans/interactions/shots 37-41; layout 1440+1280.
//   switch_zh   : Settings select -> 简体中文; expects reload.
//   zh_after    : relaunch -> zh restored.
//   empty_en    : fresh profile (no localStorage) + backend language=en -> EN reconcile; empty states (Projects/Jobs/Model library).
//   setup_en    : same profile (mc.uiLang=en cache) + --no-python -> Setup onboarding / no-bridge screens in EN.
// EN scan allowlist: native language name 简体中文, data prefix "临时 · ", brand/technical names (ASCII), English fixtures,
// raw job.log lines inside log containers (counted, not treated as page residue). macOS native app menu stays Chinese (out of scope).
(async () => {
  const STAGE = __STAGE_JSON__;
  const PHASE = __PHASE__;
  const EN_NAME = __EN_NAME__;
  const EN_B64 = __EN_B64__;
  const expectedShots = PHASE === 'zh_default' ? ['36-settings-language.png']
    : (PHASE === 'en_main' ? ['37-settings-en.png', '38-home-en.png', '39-project-en.png', '40-mixer-en.png', '41-tools-en.png'] : []);
  const api = window.musicCover && window.musicCover.api;
  const artifacts = { phase: PHASE, scans: {}, geo: {}, jobs: {}, exports: {}, layout: {} };
  let step = '';
  const STEP = (s) => { step = s; window.__qaStep = s; };
  const sleep2 = (ms) => new Promise((r) => setTimeout(r, ms));
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const norm2 = (el) => el ? norm(el.innerText) : '';
  const hscroll = () => { try { return document.documentElement.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } };
  const inter = (a, b) => !!a && !!b && a.l < b.r - 1 && a.r > b.l + 1 && a.t < b.b - 1 && a.b > b.t + 1;
  const inside = (a, b, pad = 2) => !!a && !!b && a.l >= b.l - pad && a.r <= b.r + pad && a.t >= b.t - pad && a.b <= b.b + pad;
  const btnRe = (re, root) => $$('button, a, [role="button"], .sb-item', root || document).find((b) => visible(b) && re.test(norm2(b))) || null;
  const shotWait = async (name) => { await sleep2(650); await shot(name); };
  const scrollMainTop = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = 0; window.scrollTo(0, 0); await sleep2(380); };
  const scrollInto = async (el, block = 'center') => { if (!el) return; try { el.scrollIntoView({ block, behavior: 'instant' }); } catch (_) { try { el.scrollIntoView({ block }); } catch (_2) {} } await sleep2(450); };
  const resize = async (w, h) => { try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') { await window.__musicCoverQA.resize(w, h); } } catch (_) {} await sleep2(1000); };
  const go = async (hash, ready, settle = 750) => {
    try { if (location.hash !== hash) location.hash = hash; } catch (_) {}
    await sleep2(150);
    await waitFor(() => (location.hash === hash || location.hash.startsWith(hash)) && (!ready || ready()), 16000).catch(() => null);
    await sleep2(settle);
  };
  const appReady = async (needApi = true) => {
    await waitFor(() => !!(window.musicCover && (!needApi || window.musicCover.api) && !$('.splash') && !$('.app-boot') && document.body.innerText.length > 80), 32000).catch(() => null);
    await sleep2(1100);
  };

  // ---------------------------------------------------------------- CJK scan (visible text + attributes + options; raw logs counted separately)
  const ALLOW_TOKENS = ['简体中文', '临时 · ', 'MusicCover Studio', 'MusicCover', 'EN Mix QA', 'EN QA Flow', 'EN Delete Me',
    'EN Long Project Name For Header Layout Check At 1280 And 1440', 'Night_Breeze.mp3', 'Night_Breeze_flow.mp3', 'QA Singer',
    'Naiteiy_tain_mic', 'Naiteiy_music_train', 'test01'];
  const CJK_RE = /[\u4e00-\u9fff]/;
  const stripAllow = (s) => { let x = String(s == null ? '' : s); for (const t of ALLOW_TOKENS) x = x.split(t).join(''); return x; };
  const hasCjk = (s) => CJK_RE.test(stripAllow(s));
  const isVisible = (el) => {
    if (!el || !el.getBoundingClientRect) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || Number(cs.opacity) === 0) return false;
    return true;
  };
  const SKIP_SEL = '.jp-log, .tl-log, .setup-log, pre, code, .manual-cmd, textarea, [data-qa-log]';
  const skipEl = (el) => { try { return !!el.closest(SKIP_SEL); } catch (_) { return false; } };
  const logStats = () => {
    const nodes = $$('.jp-log, .tl-log, .setup-log, pre').filter(isVisible);
    let lines = 0; const samples = [];
    for (const n of nodes) {
      const ls = String(n.innerText || '').split('\n').filter((l) => hasCjk(l));
      lines += ls.length;
      if (ls.length && samples.length < 3) samples.push({ cls: String(n.className || '').slice(0, 40), sample: ls[0].slice(0, 90) });
    }
    return { containers: nodes.length, cjkLines: lines, samples };
  };
  const scanRaw = (label, root) => {
    const hits = [];
    const scope = root || document.body;
    const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) {
      const txt = String(node.nodeValue || '').trim();
      if (!txt || !hasCjk(txt)) continue;
      const el = node.parentElement;
      if (!el || skipEl(el) || !isVisible(el)) continue;
      if (/^(SCRIPT|STYLE|NOSCRIPT|TEXTAREA|OPTION|TITLE)$/.test(el.tagName)) continue;
      hits.push({ kind: 'text', tag: el.tagName, cls: String(el.className || '').slice(0, 44), text: txt.slice(0, 110) });
    }
    for (const el of $$('[title], [aria-label], [placeholder], [alt]', scope)) {
      if (skipEl(el)) continue;
      const vis = isVisible(el) || (el.tagName === 'OPTION' && el.closest('select') && isVisible(el.closest('select')));
      if (!vis) continue;
      for (const a of ['title', 'aria-label', 'placeholder', 'alt']) {
        const v = el.getAttribute(a);
        if (v && hasCjk(v)) hits.push({ kind: a, tag: el.tagName, cls: String(el.className || '').slice(0, 44), text: String(v).slice(0, 110) });
      }
    }
    for (const sel of $$('select', scope)) {
      if (!isVisible(sel)) continue;
      for (const o of $$('option', sel)) { const t = String(o.textContent || '').trim(); if (hasCjk(t)) hits.push({ kind: 'option', tag: 'OPTION', text: t.slice(0, 60) }); }
    }
    const seen = new Set(); const uniq = [];
    for (const h of hits) { const k = h.kind + '|' + h.text; if (!seen.has(k)) { seen.add(k); uniq.push(h); } }
    return uniq;
  };
  const scan = (label, opts = {}) => {
    const root = opts.root || document.body;
    const hits = scanRaw(label, root);
    const logs = logStats();
    artifacts.scans[label] = { hits: hits.slice(0, 30), hitsCount: hits.length, logs };
    add(`i18n[${PHASE}]: no CJK residue on ${label} (visible text + title/placeholder/aria-label/alt + options; raw logs excluded)`, hits.length === 0,
      JSON.stringify({ hits: hits.slice(0, 8), logCjkLines: logs.cjkLines, logSamples: logs.samples }).slice(0, 580));
    return hits;
  };
  the_scan_hook: {
    // scan helper needs `add`/`artifacts` from outer scope; nothing else here.
  }
  const cjkIn = (s) => hasCjk(s);
  const titleCheck = (label, re, extra) => {
    const t = String(document.title || '');
    add(`i18n[${PHASE}]: document.title ${label} is English (${JSON.stringify(t)})`, re.test(t) && !hasCjk(t), JSON.stringify({ title: t, extra: extra || null }));
  };
  const zhTitleCheck = (label, re) => {
    const t = String(document.title || '');
    add(`i18n[${PHASE}]: document.title ${label} is Chinese (${JSON.stringify(t)})`, re.test(t) && hasCjk(t), JSON.stringify({ title: t }));
  };
  const htmlLangCheck = (label, want) => {
    const v = String(document.documentElement.lang || '');
    add(`i18n[${PHASE}]: <html lang> = ${want} ${label}`, v === want, JSON.stringify({ lang: v, title: document.title }));
  };
  const asideNav = () => $$('.sb-item').filter(visible).map((b) => norm2(b));
  const navBase = () => asideNav().map((x) => x.replace(/\s+\d+$/, '').trim());
  const cardByName = (nm) => $$('.pcard, .project-card, .pc').filter(visible).find((c) => norm2(c).includes(nm)) || null;
  const hScrollCheck = (label) => add(`i18n[${PHASE}]: no horizontal scroll at ${label} (${window.innerWidth}px)`, hscroll(), JSON.stringify({ scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth }));

  try {
    if (PHASE === 'zh_default') {
      STEP('zh-default'); await appReady(true);
      const st = await api.get_state();
      add('zh default: settings.language = zh on fresh profile', st.settings && st.settings.language === 'zh', JSON.stringify({ lang: st.settings && st.settings.language, localStorage: localStorage.getItem('mc.uiLang') }));
      htmlLangCheck('(default zh)', 'zh-CN');
      add('zh default: navigation is Chinese (首页/项目/设置) and topbar job button 任务', ['首页', '项目', '设置'].every((x) => navBase().includes(x)) && !!$('.tc-btn') && /任务/.test(norm2($('.tc-btn'))), JSON.stringify({ nav: navBase(), tc: norm2($('.tc-btn')) }));
      add('zh default: Home shows 新建项目 / Chinese help text (no English nav leakage)', /新建项目/.test(mainText()) && !/^Home$/m.test(norm($('.sidebar, nav') && $('.sidebar, nav').innerText)), JSON.stringify({ nav: asideNav() }));
      zhTitleCheck('(Home, zh)', /首页/);
      // Settings: language card
      await go('#/settings', () => !!$('[data-testid=settings-language-card]'), 1100);
      const card = $('[data-testid=settings-language-card]');
      const sel = $('[data-testid=settings-language]');
      add('zh: Settings language card + select present', !!card && !!sel, JSON.stringify({ card: !!card, sel: !!sel }));
      const opts = sel ? $$('option', sel).map((o) => ({ v: o.value, t: norm(o.textContent) })) : [];
      add('zh: language options are native names 简体中文 / English; current value zh', JSON.stringify(opts) === JSON.stringify([{ v: 'zh', t: '简体中文' }, { v: 'en', t: 'English' }]) && sel && sel.value === 'zh', JSON.stringify(opts));
      add('zh: language card copy is Chinese (界面语言 / 应用界面语言 / 切换后页面会刷新…默认简体中文)', /界面语言/.test(norm2(card)) && /应用界面语言/.test(norm2(card)) && /简体中文/.test(norm2(card)), norm2(card).slice(0, 200));
      await scrollInto(card, 'center'); await sleep2(500);
      add('zh: language card in viewport & no h-scroll before shot 36', inside(R(card), R($('#app-main')) || R(document.body), 4) && hscroll(), JSON.stringify({ card: R(card), main: R($('#app-main')), scrollW: document.documentElement.scrollWidth }));
      zhTitleCheck('(Settings, zh)', /设置/);
      await shotWait('36-settings-language.png');
      artifacts.card = { rect: R(card), text: norm2(card).slice(0, 300) };
    }

    if (PHASE === 'switch_en') {
      STEP('switch-en'); await appReady(true);
      htmlLangCheck('(before switch)', 'zh-CN');
      await go('#/settings', () => !!$('[data-testid=settings-language-card]') && !!$('[data-testid=settings-language]'), 1100);
      const sel = $('[data-testid=settings-language]');
      add('switch_en: Settings select is zh before switching', !!sel && sel.value === 'zh', JSON.stringify({ value: sel && sel.value }));
      try { localStorage.removeItem('qa.reloadSeen'); } catch (_) {}
      window.addEventListener('pagehide', () => { try { localStorage.setItem('qa.reloadSeen', '1'); } catch (_) {} });
      if (sel) { try { setSelect(sel, 'en'); } catch (_) {} }
      let saved = false;
      for (let i = 0; i < 40; i++) {
        await sleep2(70);
        try { const s = await api.get_state(); if (s && s.settings && s.settings.language === 'en') { saved = true; break; } } catch (_) {}
      }
      const snap = { saved, select: sel ? sel.value : null, cache: (() => { try { return localStorage.getItem('mc.uiLang'); } catch (_) { return null; } })(), htmlLang: document.documentElement.lang, toast: (() => { try { return norm2($('.toast-host') || $('body')); } catch (_) { return ''; } })().slice(0, 300) };
      artifacts.switch = snap;
      add('switch_en: Settings select -> English saves language=en via backend', saved, JSON.stringify(snap).slice(0, 400));
      add('switch_en: renderer cache mc.uiLang=en and html lang=en set immediately', snap.cache === 'en' && snap.htmlLang === 'en', JSON.stringify(snap).slice(0, 300));
      add('switch_en: EN switch toast shown (Language switched — reloading the interface…)', /Language switched/.test(snap.toast), snap.toast.slice(0, 160));
      await sleep2(1400); // the app reloads the renderer ~120 ms after saving; this context is expected to end on navigation.
    }

    if (PHASE === 'en_main') {
      STEP('en-restart'); await appReady(true);
      const st = await api.get_state();
      const cache = (() => { try { return localStorage.getItem('mc.uiLang'); } catch (_) { return null; } })();
      const reloadSeen = (() => { try { return localStorage.getItem('qa.reloadSeen'); } catch (_) { return null; } })();
      add('en after restart: backend settings.language=en, renderer cache=en, html lang=en', st.settings && st.settings.language === 'en' && cache === 'en' && document.documentElement.lang === 'en', JSON.stringify({ be: st.settings && st.settings.language, cache, htmlLang: document.documentElement.lang }));
      add('en after switch: renderer reloaded during the Settings switch (pagehide marker from switch_en)', reloadSeen === '1', JSON.stringify({ reloadSeen }));
      htmlLangCheck('(after restart)', 'en');
      const nav = asideNav();
      add('en: navigation is English (Home / Projects / Separator / Voice conversion / Voice training / Mixer / Settings; topbar Jobs)', ['Home', 'Projects', 'Settings'].every((x) => navBase().includes(x)) && navBase().some((x) => /Separator|Voice conversion|Voice training|Mixer/.test(x)) && !!$('.tc-btn') && /Jobs/.test(norm2($('.tc-btn'))), JSON.stringify({ nav: navBase(), tc: norm2($('.tc-btn')) }));
      titleCheck('(Home, en)', /^Home · MusicCover Studio$/);

      // ---------------- Home
      STEP('en-home');
      await go('#/', () => /New project|Projects/.test(mainText()), 900);
      await scrollMainTop();
      scan('home');
      const homeTxt = mainText();
      add('en home: heading/CTA English (New project / Projects) & no Chinese nav', /New project|Projects/.test(homeTxt) && nav.length >= 6, homeTxt.slice(0, 140));
      titleCheck('(Home, en)', /^Home · MusicCover Studio$/);
      await scrollMainTop(); await shotWait('38-home-en.png');
      hScrollCheck('home 1440');

      // ---------------- Projects
      STEP('en-projects');
      await go('#/projects', () => !!$('[data-testid=projects-grid]') && $$('.pcard').length >= 2, 1200);
      scan('projects');
      const names = $$('.pcard').map((c) => norm2(c).split(' ').slice(0, 4).join(' '));
      const cards = $$('.pcard').filter(visible);
      const delBtn = cards.length ? btnRe(/^Delete$/i, cards[0]) : null;
      add('en projects: English fixture projects listed; card actions English (Open project / Delete / Next: …)', cards.length >= 3 && cards.some((c) => norm2(c).includes(STAGE.mix_name)) && cards.some((c) => norm2(c).includes(STAGE.delete_name)) && !!btnRe(/Open project/i, cards[0]) && !!delBtn, JSON.stringify({ cards: cards.length, names: names.slice(0, 4), del: !!delBtn }));
      titleCheck('(Projects, en)', /^Projects · MusicCover Studio$/);
      const cardGeo = cards.map((c) => ({ r: R(c), box: R(c.querySelector('.pc-actions')) }));
      add('en projects: bottom card actions inside card, buttons not clipped, no h-scroll (1440)', cardGeo.every((x) => !x.box || inside(x.box, x.r, 3)) && cards.every((c) => { const bs = $$('.pc-actions button', c); return bs.every((b) => inside(R(b), R(c), 4) && b.scrollWidth <= b.clientWidth + 2); }) && hscroll(), JSON.stringify(cardGeo.slice(0, 2)));
      hScrollCheck('projects 1440');

      // ---------------- New project
      STEP('en-new');
      await go('#/projects/new', () => !!$('[data-testid=new-upload]') && !!$('.dropzone'), 1000);
      scan('new-project');
      add('en new project: English title/help/dropzone/actionbar (Create project & start separation)', /New project/.test(mainText()) && /Create project & start separation|Create project/.test(norm2($('[data-testid=actionbar]') || document.body)) && !!$('.dropzone'), mainText().slice(0, 180));
      titleCheck('(New project, en)', /^New project · MusicCover Studio$/);
      hScrollCheck('new-project 1440');

      // ---------------- Project · Separate (staged EN Mix QA)
      STEP('en-project-separate');
      await go(`#/projects/${STAGE.mix_pid}?stage=separate`, () => !!$('.pd-head') && !!$('.pd-name') && !/Loading/.test(mainText()), 1800);
      await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000).catch(() => null);
      await sleep2(700);
      scan('project-separate');
      const pdName = norm2($('.pd-name'));
      const cov = $('[data-testid=project-cover]');
      const coverAlt = cov ? (cov.getAttribute('alt') || '') : '';
      add('en project separate: English fixture project name/cover loaded with English alt (Album cover), stage nav English (Separate/Voice/Mixer)', pdName.includes(STAGE.mix_name) && !!cov && cov.complete && cov.naturalWidth > 0 && !hasCjk(coverAlt) && /Album cover/i.test(coverAlt) && /Separate/.test(norm2($('.pd-steps') || document.body)) && /Voice/.test(norm2($('.pd-steps') || document.body)), JSON.stringify({ pdName, cover: !!cov, alt: coverAlt, steps: norm2($('.pd-steps') || document.body).slice(0, 120) }));
      add('en project separate: stem cards show English labels & subtabs (Separation results / settings)', $$('.stem-card').filter(visible).length >= 2 && !hasCjk(mainText()), mainText().slice(0, 160));
      const headBtns = $$('.pd-head button, .pd-actions button').filter(visible).map((b) => ({ t: norm2(b), r: R(b), clip: b.scrollWidth > b.clientWidth + 2 }));
      let overlap = false;
      for (let i = 0; i < headBtns.length; i++) for (let j = i + 1; j < headBtns.length; j++) if (inter(headBtns[i].r, headBtns[j].r)) overlap = true;
      add('en project header: actions English, no overlap/clipping at 1440 & no h-scroll', headBtns.length >= 3 && !overlap && headBtns.every((b) => !b.clip) && hscroll(), JSON.stringify(headBtns.slice(0, 6)).slice(0, 480));
      titleCheck('(Project separate, en)', /^EN Mix QA · Separate · MusicCover Studio$/);
      await scrollMainTop(); await shotWait('39-project-en.png');
      hScrollCheck('project-separate 1440');

      // ---------------- Project · Voice (convert tab + model library + import modal + results)
      STEP('en-project-voice');
      await go(`#/projects/${STAGE.mix_pid}?stage=voice`, () => !!$('[data-testid=subtab-voice-convert]'), 1600);
      await sleep2(900);
      scan('project-voice');
      const tabsV = $$('[role=tab][data-testid^=subtab-voice-]').map((x) => norm2(x));
      add('en project voice: 3 subtabs English (Convert / Model library / Converted results), presets Natural (less robotic) / Clear (de-muffle)', tabsV.length === 3 && !!btnRe(/Natural \(less robotic\)/i) && !!btnRe(/Clear \(de-muffle\)/i), JSON.stringify({ tabsV, text: mainText().slice(0, 140) }));
      $('[data-testid=subtab-voice-models]').click(); await sleep2(1000);
      await waitFor(() => /test01/.test(mainText()), 10000).catch(() => null);
      scan('model-library');
      add('en model library: models/checkpoints listed in EN (test01 etc.), Import model button present', /test01/.test(mainText()) && !!btnRe(/Import model/i), mainText().slice(0, 140));
      const impBtn = btnRe(/Import model/i);
      let modalScanned = false;
      if (impBtn) {
        try { impBtn.scrollIntoView({ block: 'center' }); } catch (_) {}
        impBtn.click();
        const modal = await waitFor(() => $('.import-modal'), 8000);
        await sleep2(700);
        if (modal) {
          modalScanned = true;
          scan('import-model-modal', { root: modal });
          add('en import model modal: English title/labels/placeholders/buttons (RVC model, Cancel)', /Import RVC model|Import model/i.test(norm2(modal)) && !!btnRe(/^Cancel$/i, modal), norm2(modal).slice(0, 180));
          const cancelBtn = btnRe(/^Cancel$/i, modal);
          if (cancelBtn) { cancelBtn.click(); await sleep2(700); }
        }
      }
      add('en import model modal opened & cancelled', modalScanned, JSON.stringify({ opened: modalScanned }));
      await go(`#/projects/${STAGE.mix_pid}?stage=voice`, () => !!$('[data-testid=subtab-voice-convert]'), 1000);
      $('[data-testid=subtab-voice-results]').click(); await sleep2(1000);
      scan('voice-results');
      add('en voice results subtab rendered (converted tracks for test01/Naiteiy_*)', $$('[data-testid=subtab-panel-results]').length >= 1 && /test01|Naiteiy_tain_mic|Naiteiy_music_train/.test(mainText()), mainText().slice(0, 140));
      hScrollCheck('project-voice 1440');

      // ---------------- Project · Mixer (+24 clip hint EN, export panel, layout 1440/1280, shot 40)
      STEP('en-project-mixer');
      const channels = () => $$('[data-testid=channel]').filter(visible);
      const masterRow = () => $('[data-testid=master-row]');
      const volOf = (row) => row ? row.querySelector('[data-testid=mixer-volume]') : null;
      const volValOf = (row) => row ? row.querySelector('[data-testid=mixer-volume-value]') : null;
      const mvolEl = () => { const m = masterRow(); return m ? m.querySelector('[data-testid=master-volume]') : null; };
      const hintEl = () => $('[data-testid=mixer-clip-hint]');
      const setRange = (el, v) => { if (!el) return; const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
      const goMixer = async () => { await go(`#/projects/${STAGE.mix_pid}?stage=mixer`, () => !!$('[data-testid=master-row]') || !!$('[data-testid=subtab-mixer-mix]'), 1500); if (channels().length < 5) { const mt = $('[data-testid=subtab-mixer-mix]'); if (mt) mt.click(); } await waitFor(() => channels().length >= 5 && !!masterRow(), 18000).catch(() => null); await sleep2(1100); };
      await goMixer();
      scan('project-mixer');
      const chs = channels();
      const master = masterRow();
      const opsEls = (c) => ['mixer-fx-toggle', 'mixer-eq-toggle', 'channel-reset'].map((id) => c.querySelector(`[data-testid=${id}]`)).filter(Boolean);
      const opsTexts = chs.map((c) => opsEls(c).map((b) => norm2(b)));
      const masterTxt = norm2(master);
      const summaryEl = master ? master.querySelector('.master-summary') : null;
      const summaryTxt = norm2(summaryEl);
      add('en mixer: Master row + 5 rows; labels Volume / Master volume / FX / EQ / Reset; master-summary English (Export WAV · n / total; Saved to Project exports)', !!master && chs.length === 5 && /Volume/.test(masterTxt) && /Master volume/.test(masterTxt) && opsTexts.every((a) => a.length === 3 && a.includes('FX') && a.includes('EQ') && a.includes('Reset')) && /Export WAV/.test(summaryTxt) && /Saved to/.test(summaryTxt), JSON.stringify({ chs: chs.length, master: masterTxt.slice(0, 110), ops: opsTexts[0], summary: summaryTxt }));
      // +24 on the first track -> clip hint EN; master stays 0 centered
      setRange(volOf(chs[0]), 24); await sleep2(650);
      const hint = hintEl();
      const hintTxt = norm2(hint);
      add('en mixer: +24 dB on a track shows English clip hint (clipping risk, hard-limits to ±1, range -24…+24 dB) & displays +24.0 dB', !!hint && /clipping risk/i.test(hintTxt) && /hard-limits? to ±1/i.test(hintTxt) && /-24…\+24 dB/.test(hintTxt) && /\+24\.0 dB/.test(norm2(volValOf(chs[0]))), JSON.stringify({ hint: hintTxt.slice(0, 160), disp: norm2(volValOf(chs[0])) }));
      scan('project-mixer-with-hint');
      await scrollMainTop(); await sleep2(300);
      await shotWait('40-mixer-en.png');
      hScrollCheck('mixer 1440');
      // geometry 1440
      const geo = () => {
        const lefts = channels().map((c) => R(c.querySelector('.tr-left'))).filter(Boolean);
        const wfs = channels().map((c) => R(c.querySelector('[data-testid=waveform]'))).filter(Boolean);
        const hs = channels().map((c) => R(c).h);
        const ops = channels().map((c) => opsEls(c).filter(visible).map((b) => ({ r: R(b), clip: b.scrollWidth > b.clientWidth + 2, t: norm2(b) })));
        let opOverlap = false;
        for (const row of ops) for (let i = 0; i < row.length; i++) for (let j = i + 1; j < row.length; j++) if (inter(row[i].r, row[j].r)) opOverlap = true;
        const sm = masterRow() ? masterRow().querySelector('.master-summary') : null;
        return { leftW: lefts.map((x) => x.w), waveW: wfs.map((x) => x.w), heights: hs, masterH: masterRow() ? R(masterRow()).h : null, opOverlap, opsClip: ops.some((row) => row.some((b) => b.clip)), ops: ops[0], summary: sm ? { text: norm2(sm), rect: R(sm), clip: sm.scrollWidth > sm.clientWidth + 2, parent: R(masterRow()) } : null, hscroll: hscroll() };
      };
      const g1440 = geo(); artifacts.geo.mixer1440 = g1440;
      add('en mixer 1440: left column ~197, waveform ~941, rows 122, Master same height, FX/EQ/Reset not overlapping or clipped, no h-scroll', g1440.leftW.length === 5 && g1440.leftW.every((w) => w >= 194 && w <= 200) && g1440.waveW.every((w) => w >= 937 && w <= 945) && g1440.heights.every((h) => h >= 118 && h <= 124) && Math.abs(g1440.masterH - g1440.heights[0]) <= 2 && !g1440.opOverlap && !g1440.opsClip && g1440.hscroll, JSON.stringify(g1440).slice(0, 520));
      add('en mixer 1440: master-summary fits its row (not clipped, inside Master row)', !!g1440.summary && !g1440.summary.clip && inside(g1440.summary.rect, g1440.summary.parent, 4), JSON.stringify(g1440.summary).slice(0, 320));
      const mOps = masterRow() ? $$('[data-testid=mixer-fx-toggle], [data-testid=mixer-eq-toggle], [data-testid=channel-reset]', masterRow()) : [];
      add('en mixer: Master row has no per-track Reset button (reset-to-0 via fader) as per v0.2.5 contract', mOps.length === 0, JSON.stringify({ masterOps: mOps.map((b) => norm2(b)) }));
      // reset track -> hint gone
      const resetBtn = $('[data-testid=channel-reset]', chs[0]) || btnRe(/^Reset$/i, chs[0]);
      if (resetBtn) { resetBtn.click(); await sleep2(700); }
      add('en mixer: Reset clears +24 -> 0.0 dB and hides the clip hint', norm2(volValOf(chs[0])) === '0.0 dB' && !hintEl(), JSON.stringify({ disp: norm2(volValOf(chs[0])), hint: !!hintEl() }));
      // export panel (EN)
      $('[data-testid=subtab-mixer-export]').click(); await sleep2(1100);
      scan('mixer-export-panel');
      const expTxt = mainText();
      add('en mixer export panel: English export settings/result empty state & Export mix button', /Export format|Export settings|Export mix/i.test(expTxt) && !!btnRe(/Export mix/i), expTxt.slice(0, 160));
      $('[data-testid=subtab-mixer-mix]').click(); await sleep2(900);
      // 1280 layout
      await resize(1280, 800); await sleep2(900);
      if (channels().length < 5) { const mt = $('[data-testid=subtab-mixer-mix]'); if (mt) mt.click(); await sleep2(900); }
      await waitFor(() => channels().length >= 5, 12000).catch(() => null);
      await sleep2(900);
      const g1280 = geo(); artifacts.geo.mixer1280 = g1280;
      add('en mixer 1280: left column ~192, waveform ~786, rows 122, FX/EQ/Reset not overlapping/clipped, no h-scroll', g1280.leftW.length === 5 && g1280.leftW.every((w) => w >= 189 && w <= 195) && g1280.waveW.every((w) => w >= 782 && w <= 790) && g1280.heights.every((h) => h >= 118 && h <= 124) && Math.abs(g1280.masterH - g1280.heights[0]) <= 2 && !g1280.opOverlap && !g1280.opsClip && g1280.hscroll, JSON.stringify(g1280).slice(0, 520));
      add('en mixer 1280: master-summary fits its row (not clipped, inside Master row)', !!g1280.summary && !g1280.summary.clip && inside(g1280.summary.rect, g1280.summary.parent, 4), JSON.stringify(g1280.summary).slice(0, 320));
      scan('project-mixer-1280');
      await resize(1440, 920); await sleep2(900);

      // ---------------- EN critical flow: new project import -> auto separate -> convert -> mixer +24 -> export
      STEP('en-flow');
      const stBefore = await api.get_state();
      await go('#/projects/new', () => !!$('[data-testid=new-upload]') && !!$('.dropzone'), 1000);
      const dropped = await dropOnDropzone([b64ToFile(EN_B64, EN_NAME, 'audio/mpeg')]);
      add('en flow: English song dropped on New project dropzone', dropped, JSON.stringify({ dropped }));
      await waitFor(() => /Night_Breeze|Night Breeze/.test(mainText()) || !!$('.np-file, .up-file, .file-row'), 12000).catch(() => null);
      await sleep2(700);
      const nameInp = $('#np-name') || $('input#np-name') || $$('input[type=text]').find(visible);
      if (nameInp) { setInput(nameInp, 'EN QA Flow'); await sleep2(500); }
      const prim = $('[data-testid=action-primary]');
      add('en flow: primary action English "Create project & start separation" enabled after selecting file', !!prim && /Create project/.test(norm2(prim)) && !prim.disabled, prim ? norm2(prim) : 'no primary');
      scan('new-project-selected');
      if (prim) { try { prim.scrollIntoView({ block: 'center' }); } catch (_) {} prim.click(); }
      const navOk = await waitFor(() => /^#\/projects\/p_[0-9a-f]+/.test(location.hash), 30000).catch(() => false);
      const pid = (location.hash.match(/p_[0-9a-f]+/) || [null])[0];
      add('en flow: created project & redirected to detail', !!navOk && !!pid, location.hash);
      const sepOk = await waitFor(async () => { try { const s = await api.get_state(); const p = (s.projects || []).find((x) => x.id === pid); return p && (p.stems || []).length >= 2 ? p : null; } catch (_) { return null; } }, 120000).catch(() => null);
      add('en flow: real auto-separation finished (>=2 stems)', !!sepOk && (sepOk.stems || []).length >= 2, sepOk ? JSON.stringify(sepOk.stems.map((x) => x.kind)) : 'timeout');
      await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 15000).catch(() => null);
      await sleep2(900);
      scan('flow-project-separate');
      // voice stage: default test01 + actionbar primary
      await go(`#/projects/${pid}?stage=voice`, () => !!$('[data-testid=subtab-voice-convert]'), 1500);
      await waitFor(() => /test01/.test(mainText()), 12000).catch(() => null);
      await sleep2(800);
      scan('flow-project-voice');
      const jobsBefore = new Set((await api.jobs(50)).map((j) => j.id));
      const vPrim = $('[data-testid=action-primary]');
      add('en flow: voice primary action English "Convert to selected voice" enabled (test01)', !!vPrim && /Convert to selected voice/i.test(norm2(vPrim)) && !vPrim.disabled, vPrim ? norm2(vPrim) : 'no primary');
      if (vPrim) { try { vPrim.scrollIntoView({ block: 'center' }); } catch (_) {} vPrim.click(); }
      let cjob = null;
      for (let i = 0; i < 120; i++) { const l = await api.jobs(50); const s = l.find((j) => j.task === 'convert' && !jobsBefore.has(j.id)); if (s) { cjob = await waitJob(s.id, 180000); break; } await sleep2(350); }
      add('en flow: real conversion (test01) done', !!cjob && cjob.status === 'done', cjob ? JSON.stringify({ status: cjob.status, error: cjob.error, stage: cjob.stage }) : 'no job');
      const vocDone = await waitFor(async () => { try { const s = await api.get_state(); const p = (s.projects || []).find((x) => x.id === pid); return p && (p.stems || []).some((x) => x.kind === 'converted') ? p : null; } catch (_) { return null; } }, 30000).catch(() => null);
      add('en flow: converted track added to project', !!vocDone, vocDone ? JSON.stringify((vocDone.stems || []).map((x) => [x.kind, x.label])) : 'timeout');
      // Let the Voice page finish its job-done refresh and show the converted result before switching to Mixer
      // (matches a real user: they see the converted result, then open Mixer; avoids a sub-second refresh race).
      await sleep2(1300);
      { const rtab = $('[data-testid=subtab-voice-results]'); if (rtab) rtab.click(); await sleep2(1000); }
      await waitFor(() => /test01/.test(mainText()) || /Converted|converted/.test(mainText()), 10000).catch(() => null);
      await sleep2(1100);
      scan('flow-voice-results');
      await go(`#/projects/${pid}?stage=mixer`, () => !!$('[data-testid=master-row]') || !!$('[data-testid=subtab-mixer-mix]'), 1700);
      if (channels().length < 3) { const mt = $('[data-testid=subtab-mixer-mix]'); if (mt) mt.click(); await sleep2(700); }
      await waitFor(() => channels().length >= 3 && !!masterRow(), 16000).catch(() => null);
      await sleep2(1400);
      scan('flow-project-mixer');
      const fchs = channels();
      add('en flow mixer: >=3 tracks (accompaniment + vocals/converted), labels English', fchs.length >= 3 && /Volume/.test(norm2(masterRow())), JSON.stringify({ n: fchs.length, text: mainText().slice(0, 120) }));
      setRange(volOf(fchs[0]), 24); await sleep2(700);
      add('en flow mixer: +24 dB shows English clip hint', !!hintEl() && /clipping risk/i.test(norm2(hintEl())), norm2(hintEl()).slice(0, 140));
      // export (real)
      $('[data-testid=subtab-mixer-export]').click(); await sleep2(1100);
      scan('flow-export-panel');
      const beforeExp = new Set((await api.jobs(50)).map((j) => j.id));
      const expBtn = btnRe(/Export mix/i);
      add('en flow: Export mix button English & enabled', !!expBtn && !expBtn.disabled, expBtn ? norm2(expBtn) : 'not found');
      if (expBtn) { try { expBtn.scrollIntoView({ block: 'center' }); } catch (_) {} expBtn.click(); }
      let ejob = null;
      for (let i = 0; i < 140; i++) { const l = await api.jobs(50); const s = l.find((j) => j.task === 'export_mix' && !beforeExp.has(j.id)); if (s) { ejob = await waitJob(s.id, 120000); break; } await sleep2(350); }
      await sleep2(1300);
      const lx = window.__mcLastExport || null;
      artifacts.exports.flow = { jobId: ejob && ejob.id, status: ejob && ejob.status, error: ejob && ejob.error, result: ejob && ejob.result, payload: lx && lx.payload, mode: lx && lx.mode, stage: ejob && ejob.stage, message: ejob && ejob.message };
      add('en flow: real export done with payload matching +24 dB / master 0', !!ejob && ejob.status === 'done' && !!lx && lx.payload && lx.payload.master_gain_db === 0 && Array.isArray(lx.payload.tracks) && lx.payload.tracks.some((t) => Number(t.gain_db) === 24), JSON.stringify(artifacts.exports.flow).slice(0, 420));
      const expPanelTxt = mainText();
      add('en flow export result: English export-complete/result UI (Export complete / Mix exported / Copy export path / Show in folder)', /Export complete|Mix exported|Export mix/i.test(expPanelTxt) && /Copy|Show in folder|Back to mixer/i.test(expPanelTxt), expPanelTxt.slice(0, 180));
      scan('flow-export-result');
      hScrollCheck('flow export 1440');
      // job stage/message rendered via tm() (raw backend job fields stay Chinese by design; raw job.log lines excluded)
      try {
        const allJobs = await api.jobs(60);
        const mine = allJobs.filter((j) => j.task && ['import', 'separate', 'convert', 'export_mix'].includes(j.task) && j.created_at && (Date.now() - Date.parse(j.created_at) < 10 * 60 * 1000));
        artifacts.jobs.raw = mine.map((j) => ({ task: j.task, stage: j.stage, message: j.message, status: j.status }));
        // UI-rendered stage/message: JobProgress on New project page / Job center popover
        const uiMsgEls = $$('.tl-msg, .jp-stage, .jp-msg, .jp-title, .tl-title').filter(visible);
        const uiMsgs = uiMsgEls.map((e) => norm2(e)).filter(Boolean);
        const badUi = uiMsgs.filter((x) => hasCjk(x));
        artifacts.jobs.rendered = uiMsgs.slice(0, 20);
        add('en: job stage/message rendered in UI are English via tm() (raw API job fields stay Chinese; raw job.log lines excluded)', mine.length >= 3 && badUi.length === 0, JSON.stringify({ rawJobs: mine.length, renderedSample: uiMsgs.slice(0, 6), bad: badUi.slice(0, 6) }).slice(0, 520));
      } catch (e) { add('en: job metadata scan', false, String(e).slice(0, 200)); }
      // raw log container CJK count (allowed residual)
      $('[data-testid=subtab-mixer-mix]').click(); await sleep2(800);
      { const c0 = channels()[0]; const rb = c0 ? ($('[data-testid=channel-reset]', c0) || btnRe(/^Reset$/i, c0)) : null; if (rb) { rb.click(); await sleep2(700); } }

      // ---------------- Delete confirm dialog (cancel then confirm) on EN Delete Me
      STEP('en-delete-confirm');
      await go('#/projects', () => !!$('[data-testid=projects-grid]'), 1400);
      const delCard = () => $$('.pcard').filter(visible).find((c) => norm2(c).includes(STAGE.delete_name)) || null;
      const del1 = delCard() ? btnRe(/^Delete$/i, delCard()) : null;
      add('en delete: temp project card + Delete button found', !!delCard() && !!del1, JSON.stringify({ card: !!delCard(), btn: !!del1 }));
      if (del1) { try { del1.scrollIntoView({ block: 'center' }); } catch (_) {} del1.click(); }
      const dlg = await waitFor(() => $('.modal-backdrop .modal'), 8000).catch(() => null);
      await sleep2(700);
      if (dlg) {
        scan('delete-confirm-dialog', { root: dlg });
        const dt = norm2(dlg);
        add('en delete confirm: English title/body/buttons (Delete project "EN Delete Me"? / cannot be undone or recovered / Cancel / Delete project)', /Delete project/i.test(dt) && /EN Delete Me/.test(dt) && /Cancel/.test(dt) && /cannot be (recovered|undone)/i.test(dt), dt.slice(0, 220));
        const cancelB = btnRe(/^Cancel$/i, dlg);
        add('en delete confirm: Cancel button present', !!cancelB, dt.slice(0, 120));
        if (cancelB) { cancelB.click(); await sleep2(700); }
        const stillThere = (await api.get_state()).projects.some((p) => p.id === STAGE.delete_pid);
        add('en delete: cancel keeps the project', stillThere && !$('.modal-backdrop .modal'), JSON.stringify({ stillThere }));
      } else { add('en delete confirm: dialog opened', false, 'no modal'); }
      const del2 = delCard() ? btnRe(/^Delete$/i, delCard()) : null;
      if (del2) { try { del2.scrollIntoView({ block: 'center' }); } catch (_) {} del2.click(); }
      const dlg2 = await waitFor(() => $('.modal-backdrop .modal'), 8000).catch(() => null);
      await sleep2(650);
      if (dlg2) {
        const okB = btnRe(/^Delete project$/i, dlg2) || btnRe(/^Delete$/i, dlg2);
        if (okB) { okB.click(); await sleep2(400); }
      }
      const gone = await waitFor(async () => { try { const s = await api.get_state(); return !(s.projects || []).some((p) => p.id === STAGE.delete_pid); } catch (_) { return false; } }, 15000).catch(() => false);
      await sleep2(900);
      scan('delete-toast');
      const toastTxt = (() => { try { return norm2($('.toast-host') || document.body); } catch (_) { return ''; } })();
      add('en delete: confirm removes the project & English toast shown', !!gone && /Deleted project/i.test(toastTxt) && /EN Delete Me/.test(toastTxt), JSON.stringify({ gone, toast: toastTxt.slice(0, 160) }).slice(0, 380));
      hScrollCheck('projects after delete 1440');

      // ---------------- Job center (popover, jobs list, expand, logs allowed)
      STEP('en-job-center');
      const tcBtn = $('.tc-btn') || $('.tb-tool.tc-btn');
      if (tcBtn) { tcBtn.click(); }
      const pop = await waitFor(() => $('.tc-popover'), 8000).catch(() => null);
      await sleep2(900);
      if (pop) {
        scan('job-center', { root: pop });
        const pt = norm2(pop);
        add('en job center: English title/list/status (Job center; task names; Done/Failed/Running)', /Job center/.test(pt) && /(Done|Running|Failed|Queued)/i.test(pt), pt.slice(0, 200));
        const row = $('.tl-row', pop);
        if (row) { row.click(); await sleep2(1200); }
        scan('job-center-expanded', { root: pop });
        const logs = logStats();
        add('en job center expanded: detail renders in EN (raw job.log lines may remain Chinese inside log container)', !!$('.tl-log', pop) || !!$('.tl-detail', pop) || !!row, JSON.stringify({ logContainers: logs.containers, logCjkLines: logs.cjkLines, logSamples: logs.samples }).slice(0, 320));
        if (tcBtn) { tcBtn.click(); await sleep2(500); }
      } else { add('en job center: popover opened', false, 'no popover'); }

      // ---------------- 404 page
      STEP('en-404');
      await go('#/no-such-page-xyz', () => !!$('.not-found'), 900);
      scan('not-found');
      add('en 404: English not-found page (Page not found / Back to Home / View projects)', /Page not found/.test(mainText()) && !!btnRe(/Back to Home/i), mainText().slice(0, 160));
      titleCheck('(Not found, en)', /^Page not found · MusicCover Studio$/);

      // ---------------- Settings EN (+ shot 37) + layout 1280
      STEP('en-settings');
      await go('#/settings', () => !!$('[data-testid=settings-language-card]'), 1200);
      scan('settings');
      const card = $('[data-testid=settings-language-card]');
      const sel = $('[data-testid=settings-language]');
      add('en settings: language card English (Language / Interface language / English selected / hint), options native names', !!sel && sel.value === 'en' && /Interface language/.test(norm2(card)) && /English/.test(norm2(card)) && /Default: Simplified Chinese/i.test(norm2(card)), norm2(card).slice(0, 200));
      titleCheck('(Settings, en)', /^Settings · MusicCover Studio$/);
      await scrollInto(card, 'center'); await sleep2(500);
      const cR = R(card); const mainR = R($('#app-main'));
      add('en settings: language card visible in viewport, fits, no h-scroll (1440) before shot 37', inside(cR, mainR, 4) && hscroll(), JSON.stringify({ card: cR, main: mainR }));
      await shotWait('37-settings-en.png');
      await resize(1280, 800); await sleep2(900);
      await scrollInto($('[data-testid=settings-language-card]'), 'center'); await sleep2(500);
      scan('settings-1280');
      const cR2 = R($('[data-testid=settings-language-card]')); const mainR2 = R($('#app-main'));
      const langRow = $('.lang-row');
      const rowKids = langRow ? $$('.lang-label, .lang-select, .lang-hint', langRow).map((e) => ({ r: R(e), txt: norm2(e), clip: e.scrollWidth > e.clientWidth + 2 })) : [];
      let rowOverlap = false;
      for (let i = 0; i < rowKids.length; i++) for (let j = i + 1; j < rowKids.length; j++) if (inter(rowKids[i].r, rowKids[j].r)) rowOverlap = true;
      add('en settings 1280: language row (label/select/hint) fits card without overlap/clipping; card inside main; no h-scroll', !!langRow && inside(cR2, mainR2, 4) && !rowOverlap && rowKids.every((k) => inside(k.r, cR2, 6) && !k.clip) && hscroll(), JSON.stringify({ card: cR2, kids: rowKids.map((k) => ({ t: k.txt.slice(0, 18), r: k.r, clip: k.clip })) }).slice(0, 480));
      await resize(1440, 920); await sleep2(900);

      // ---------------- Tools 4 pages EN (+ shot 41 = ToolSeparate)
      STEP('en-tools');
      await go('#/tools/separate', () => !!$('[data-testid=page-tool-separate]') || /Separator/.test(mainText()), 1300);
      await sleep2(700);
      scan('tool-separate');
      add('en tool separate: English title/upload/options/actionbar (Separator; Upload or choose an original song; Start separation)', /Separator/.test(mainText()) && /Upload|Drop the original song|Start separation/i.test(mainText()), mainText().slice(0, 180));
      titleCheck('(ToolSeparate, en)', /^Separator · MusicCover Studio$/);
      await scrollMainTop(); await shotWait('41-tools-en.png');
      hScrollCheck('tool-separate 1440');
      await go('#/tools/voice', () => !!$('[data-testid=subtab-panel-convert]') || !!$('[data-testid=subtab-voice-convert]'), 1300);
      scan('tool-voice');
      const tvTabs = $$('[role=tab]').filter(visible).map((x) => norm2(x));
      add('en tool voice: English tabs (Convert / Model library / Converted results) + models available', tvTabs.some((x) => /Convert/.test(x)) && tvTabs.some((x) => /Model library/.test(x)) && /test01/.test(mainText()), JSON.stringify({ tabs: tvTabs, text: mainText().slice(0, 120) }));
      const mtab = $$('[role=tab]').filter(visible).find((x) => /Model library/.test(norm2(x)));
      if (mtab) { mtab.click(); await sleep2(1000); scan('tool-voice-models'); }
      await go('#/tools/train', () => !!$('#tt-name'), 1300);
      await sleep2(700);
      scan('tool-train');
      add('en tool train: English form (Model name / Epochs / Start training / Models & checkpoints)', /Model name/.test(mainText()) && /Epochs/.test(mainText()) && !!$('#tt-name') && !!btnRe(/Start training/i), mainText().slice(0, 180));
      titleCheck('(ToolTrain, en)', /^Voice training · MusicCover Studio$/);
      // validation error toast (invalid model name)
      const nameEl = $('#tt-name');
      if (nameEl) { setInput(nameEl, 'bad/name'); await sleep2(500); const stBtn = $('[data-testid=action-primary]') || btnRe(/Start training/i); if (stBtn) { try { stBtn.scrollIntoView({ block: 'center' }); } catch (_) {} stBtn.click(); } await sleep2(1300); }
      scan('tool-train-validation-toast');
      add('en tool train: invalid model name produces English validation toast (Name cannot contain / …)', /Name cannot contain|Enter a model name|Name is too long/i.test(mainText()), mainText().slice(0, 200));
      await go('#/tools/mixer', () => !!$('[data-testid=page-tool-mixer]') || /Mixer/.test(mainText()), 1300);
      await sleep2(700);
      scan('tool-mixer');
      add('en tool mixer: English empty state/upload (Add audio files / Drop audio files here) & no CJK', /Add audio files|Drop audio files|Mixer/i.test(mainText()) && !hasCjk(mainText()), mainText().slice(0, 180));
      titleCheck('(ToolMixer, en)', /^Mixer · MusicCover Studio$/);
      hScrollCheck('tool-mixer 1440');

      // ---------------- Long-name project header at 1440 & 1280 (+ separate-stage initial state)
      STEP('en-long-name');
      await go(`#/projects/${STAGE.long_pid}?stage=separate`, () => !!$('.pd-head') && !!$('.pd-name'), 1700);
      await sleep2(900);
      scan('project-long-name');
      const longCheck = (label) => {
        const head = $('.pd-head'); if (!head) return { ok: false, err: 'no head' };
        const title = $('.pd-name'); const btns = $$('.pd-actions button, .pd-head button').filter(visible).map((b) => ({ t: norm2(b), r: R(b), clip: b.scrollWidth > b.clientWidth + 2 }));
        let ov = false;
        for (let i = 0; i < btns.length; i++) for (let j = i + 1; j < btns.length; j++) if (inter(btns[i].r, btns[j].r)) ov = true;
        const titleR = R(title);
        const titleOverlap = btns.some((b) => inter(b.r, titleR));
        return { ok: btns.length >= 3 && !ov && !titleOverlap && btns.every((b) => !b.clip) && hscroll() && inside(R(head), R($('#app-main')), 4), n: btns.length, ov, titleOverlap, clip: btns.filter((b) => b.clip).length, hscroll: hscroll() };
      };
      const lc1440 = longCheck('1440'); artifacts.layout.long1440 = lc1440;
      add('en long-name header 1440: title + 4 action buttons (+delete) no overlap, no clipping, no h-scroll', lc1440.ok, JSON.stringify(lc1440));
      add('en long-name project (not separated): separate-stage initial state English (Start separation / Runtime banner / no CJK outside allowlist)', /Start separation|Separate again|Runtime is not fully ready/i.test(mainText()), mainText().slice(0, 180));
      await resize(1280, 800); await sleep2(1000);
      if (location.hash.indexOf(STAGE.long_pid) < 0) { await go(`#/projects/${STAGE.long_pid}?stage=separate`, () => !!$('.pd-head'), 1200); }
      await sleep2(600);
      const lc1280 = longCheck('1280'); artifacts.layout.long1280 = lc1280;
      add('en long-name header 1280: title + action buttons no overlap, no clipping, no h-scroll', lc1280.ok, JSON.stringify(lc1280));
      scan('project-long-name-1280');
      await resize(1440, 920); await sleep2(900);

      // ---------------- Projects page cards at 1280
      await go('#/projects', () => !!$('[data-testid=projects-grid]'), 1200);
      await resize(1280, 800); await sleep2(900);
      scan('projects-1280');
      const cards1280 = $$('.pcard').filter(visible);
      add('en projects 1280: cards fit, bottom actions inside cards & not clipped, no h-scroll', cards1280.length >= 2 && cards1280.every((c) => { const bs = $$('.pc-actions button', c); return bs.every((b) => inside(R(b), R(c), 4) && b.scrollWidth <= b.clientWidth + 2); }) && hscroll(), JSON.stringify({ n: cards1280.length, hscroll: hscroll() }));
      await resize(1440, 920); await sleep2(800);
    }

    if (PHASE === 'switch_zh') {
      STEP('switch-zh'); await appReady(true);
      htmlLangCheck('(before switching back)', 'en');
      await go('#/settings', () => !!$('[data-testid=settings-language-card]') && !!$('[data-testid=settings-language]'), 1100);
      const sel = $('[data-testid=settings-language]');
      add('switch_zh: Settings select is en before switching back', !!sel && sel.value === 'en', JSON.stringify({ value: sel && sel.value }));
      try { localStorage.removeItem('qa.reloadSeenZh'); } catch (_) {}
      window.addEventListener('pagehide', () => { try { localStorage.setItem('qa.reloadSeenZh', '1'); } catch (_) {} });
      const zhOpt = sel ? $$('option', sel).find((o) => o.value === 'zh') : null;
      const zhLabel = zhOpt ? norm(zhOpt.textContent) : '';
      add('switch_zh: 简体中文 option present natively in the EN UI', zhLabel === '简体中文', JSON.stringify({ zhLabel }));
      if (sel && zhOpt) { try { setSelect(sel, 'zh'); } catch (_) {} }
      let saved = false;
      for (let i = 0; i < 40; i++) { await sleep2(70); try { const s = await api.get_state(); if (s && s.settings && s.settings.language === 'zh') { saved = true; break; } } catch (_) {} }
      const snap = { saved, cache: (() => { try { return localStorage.getItem('mc.uiLang'); } catch (_) { return null; } })(), htmlLang: document.documentElement.lang };
      artifacts.switchZh = snap;
      add('switch_zh: selecting 简体中文 saves language=zh and sets cache/html lang zh', saved && snap.cache === 'zh' && snap.htmlLang === 'zh-CN', JSON.stringify(snap));
      await sleep2(1400);
    }

    if (PHASE === 'zh_after') {
      STEP('zh-after'); await appReady(true);
      const st = await api.get_state();
      const cache = (() => { try { return localStorage.getItem('mc.uiLang'); } catch (_) { return null; } })();
      const reloadSeen = (() => { try { return localStorage.getItem('qa.reloadSeenZh'); } catch (_) { return null; } })();
      add('zh restored after switching back + restart: backend settings.language=zh, cache=zh, html lang=zh-CN', st.settings && st.settings.language === 'zh' && cache === 'zh' && document.documentElement.lang === 'zh-CN', JSON.stringify({ be: st.settings && st.settings.language, cache, htmlLang: document.documentElement.lang }));
      add('zh restore: renderer reloaded on the switch back (pagehide marker from switch_zh)', reloadSeen === '1', JSON.stringify({ reloadSeen }));
      const nav = asideNav();
      add('zh restored: navigation back to Chinese (首页/项目/设置), no English nav items', navBase().includes('首页') && navBase().includes('项目') && navBase().includes('设置') && !navBase().includes('Home') && !navBase().includes('Settings'), JSON.stringify(navBase()));
      zhTitleCheck('(Home, zh restored)', /首页/);
      await go('#/', () => /新建项目/.test(mainText()), 900);
      add('zh restored: Home shows Chinese content again (新建项目)', /新建项目/.test(mainText()) && hasCjk(mainText()), mainText().slice(0, 140));
      await go('#/settings', () => !!$('[data-testid=settings-language]'), 1100);
      const sel = $('[data-testid=settings-language]');
      add('zh restored: Settings language select is 简体中文 (value zh) and card copy Chinese', !!sel && sel.value === 'zh' && /界面语言/.test(norm2($('[data-testid=settings-language-card]'))), JSON.stringify({ value: sel && sel.value, card: norm2($('[data-testid=settings-language-card]')).slice(0, 120) }));
      zhTitleCheck('(Settings, zh restored)', /设置/);
    }

    if (PHASE === 'empty_en') {
      STEP('empty-en'); await appReady(true);
      const st = await api.get_state();
      const cache = (() => { try { return localStorage.getItem('mc.uiLang'); } catch (_) { return null; } })();
      add('new profile + backend language=en: app boots in EN (backend reconcile; no pre-existing localStorage cache)', st.settings && st.settings.language === 'en' && document.documentElement.lang === 'en' && cache === 'en' && (!st.projects || st.projects.length === 0), JSON.stringify({ be: st.settings && st.settings.language, cache, htmlLang: document.documentElement.lang, projects: (st.projects || []).length }));
      htmlLangCheck('(fresh profile, backend en)', 'en');
      const nav = asideNav();
      add('empty_en: navigation English', ['Home', 'Projects', 'Settings'].every((x) => nav.includes(x)), JSON.stringify(nav));
      await go('#/', () => /New project|Projects/.test(mainText()), 1000);
      await scrollMainTop();
      scan('empty-home');
      await go('#/projects', () => !!$('.empty'), 1100);
      scan('empty-projects');
      add('empty_en projects: English empty state (No projects yet — start with your first song)', /No projects yet/i.test(mainText()) && !!$('.empty'), mainText().slice(0, 200));
      titleCheck('(Projects empty, en)', /^Projects · MusicCover Studio$/);
      hScrollCheck('empty projects 1440');
      // jobs empty
      const tcBtn = $('.tc-btn');
      if (tcBtn) tcBtn.click();
      const pop = await waitFor(() => $('.tc-popover'), 8000).catch(() => null);
      await sleep2(800);
      if (pop) {
        scan('empty-jobs', { root: pop });
        add('empty_en jobs: English empty state (No jobs yet / description)', /No jobs yet/i.test(norm2(pop)), norm2(pop).slice(0, 180));
        if (tcBtn) { tcBtn.click(); await sleep2(450); }
      } else { add('empty_en jobs: popover opened', false, 'no popover'); }
      // model library empty
      await go('#/tools/voice', () => !!$('[role=tab]'), 1300);
      const mtab = $$('[role=tab]').filter(visible).find((x) => /Model library/.test(norm2(x)));
      if (mtab) { mtab.click(); await sleep2(1100); }
      scan('empty-model-library');
      const mlTxt = mainText();
      add('empty_en model library: English empty state (No RVC voice models available yet) with Import model action', /No RVC voice models|No models|No trained models/i.test(mlTxt) && !!btnRe(/Import model/i), mlTxt.slice(200, 420));
      hScrollCheck('empty tool-voice 1440');
      // settings empty workspace (deps/banner states if any)
      await go('#/settings', () => !!$('[data-testid=settings-language-card]'), 1200);
      scan('empty-settings');
      add('empty_en settings: language card shows English selected', (() => { const s = $('[data-testid=settings-language]'); return !!s && s.value === 'en' && /Interface language/.test(norm2($('[data-testid=settings-language-card]'))); })(), '');
    }

    if (PHASE === 'setup_en') {
      STEP('setup-en');
      await appReady(false);
      htmlLangCheck('(setup onboarding, en cache)', 'en');
      await waitFor(() => /#app-main|app-body/.test(document.body.innerHTML) && document.body.innerText.length > 80, 25000).catch(() => null);
      await sleep2(1200);
      scan('setup-onboarding');
      const txt = document.body.innerText;
      add('setup_en: Setup onboarding renders English copy (runtime / install / repair / download guidance)', /Runtime|Install|Repair|runtime/i.test(txt) && !hasCjk(txt), txt.slice(0, 260));
      titleCheck('(Setup onboarding, en)', /MusicCover Studio$/);
      hScrollCheck('setup onboarding 1440');
      // no-bridge Settings & Projects
      await go('#/settings', () => !!$('[data-testid=settings-language-card]') || /Settings/.test(mainText()), 1200);
      await sleep2(900);
      scan('setup-settings');
      await go('#/projects', () => !!$('#app-main'), 1000);
      await sleep2(800);
      scan('setup-projects');
      await go('#/', () => !!$('#app-main'), 1000);
      await sleep2(800);
      scan('setup-home');
    }
  } catch (e) {
    add(`fatal@${PHASE}:${step}`, false, `${e && e.name}: ${e && e.message}`.slice(0, 500));
    return { fatal: `${e && e.name}: ${e && e.message}`, step, checks, errors, artifacts, shots, shots_expected: expectedShots };
  }
  return { checks, errors, artifacts, shots, shots_expected: expectedShots };
})();
