//__COMMON__
// v0.2.2 layout acceptance (final dist, retained real workspace):
// - every page at 1440x920 & 1280x800: no horizontal scroll; no side-by-side unequal-height cards;
// - subtabs: one panel rendered at a time, aria-selected, actionbar rect stable, scroll reset;
// - bottom actionbar fixed at viewport bottom (height 56-70, primary visible), content not hidden behind it;
// - new-layout screenshots: 01/02/03/04/05/06/07/08/09/11/14/17 + 26 (1280 voice).
(async () => {
  const expectedShots = ['01-home.png', '02-projects.png', '03-new-project.png', '04-project-separate.png', '05-project-voice.png', '06-project-mixer.png', '07-tool-separate.png', '08-tool-voice.png', '09-tool-train.png', '11-settings.png', '14-1280x800.png', '17-import-model-dialog.png', '26-1280x800-voice.png'];
  const api = window.musicCover.api;
  const artifacts = { pages: {}, layout: {}, subtabs: {} };
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st = await api.get_state();
  const proj = (st.projects || []).find((p) => !p.ephemeral && (p.stems || []).some((s) => s.kind === 'converted'));
  add('retained real project available (with converted stem)', !!proj, JSON.stringify((st.projects || []).map((p) => [p.id, p.ephemeral])));
  const pid = proj ? proj.id : null;
  artifacts.project_id = pid;

  const tabs = () => $$('[role=tab][data-testid^=subtab-]').filter(visible);
  const panels = () => $$('[data-testid^=subtab-panel-]').filter(visible);
  const ab = () => $('[data-testid=actionbar]');
  const abRect = () => { const a = ab(); if (!a) return null; const r = a.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), ih: window.innerHeight }; };
  const noHScroll = () => document.documentElement.scrollWidth <= window.innerWidth + 1;
  // side-by-side unequal card detection: any two visible .card elements that sit next to each other (horizontally
  // disjoint, same row) must have equal heights (within 3px); row grids should also share top.
  const cardAudit = () => {
    const m = mainEl().getBoundingClientRect();
    const cards = $$('#app-main .card, #app-main .stat-card, #app-main .engine-card, #app-main .project-card, #app-main .tool-card').filter((el) => visible(el) && el.getBoundingClientRect().width > 80 && el.getBoundingClientRect().height > 30);
    const items = cards.map((el) => { const r = el.getBoundingClientRect(); return { el, top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height), cls: String(el.className || '').slice(0, 46), text: norm(el.innerText).slice(0, 28) }; });
    const pairs = [], violations = [];
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      const a = items[i], b = items[j];
      const disjointX = a.right <= b.left + 2 || b.right <= a.left + 2;
      if (!disjointX) continue;
      const ov = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ov < 0.35 * Math.min(a.h, b.h)) continue; // not in the same row
      const dh = Math.abs(a.h - b.h), dt = Math.abs(a.top - b.top);
      pairs.push({ a: a.cls + ':' + a.text, b: b.cls + ':' + b.text, ah: a.h, bh: b.h, dh, dt });
      if (dh > 3) violations.push({ a: a.cls + ':' + a.text, b: b.cls + ':' + b.text, ah: a.h, bh: b.h, dh, dt });
    }
    // grid child equality (stats/tools/engines/projects)
    const grids = {};
    for (const sel of ['.stat-grid', '.tool-grid', '.engine-grid', '.project-grid']) {
      for (const g of $$('#app-main ' + sel).filter(visible)) {
        const kids = [...g.children].filter(visible).map((c) => c.getBoundingClientRect()).filter((r) => r.width > 40);
        if (kids.length >= 2) {
          const hs = kids.map((r) => Math.round(r.height));
          grids[sel] = { n: kids.length, hs, spread: Math.max(...hs) - Math.min(...hs) };
        }
      }
    }
    return { n: items.length, pairs, violations, grids };
  };
  const layoutAudit = async (label, opts) => {
    opts = opts || {};
    const main = mainEl();
    if (opts.actionbar !== 'none') {
      await waitFor(() => { const r = abRect(); return r && r.bottom === innerHeight && r.top === innerHeight - r.h; }, 2200);
      await sleep(260);
    }
    const out = { label, innerW: innerWidth, innerH: innerHeight, noHScroll: noHScroll(), docSW: document.documentElement.scrollWidth, ab: abRect(), cards: cardAudit() };
    const expectAb = opts.actionbar !== 'none';
    if (expectAb) {
      out.abOk = !!out.ab && out.ab.bottom === innerHeight && out.ab.h >= 56 && out.ab.h <= 72;
      const prim = $('[data-testid=action-primary]');
      out.primary = prim ? { text: norm(prim.innerText).slice(0, 40), visible: visible(prim), disabled: !!prim.disabled } : null;
      // content bottom must not be hidden behind the fixed actionbar (scroll to bottom, inspect last content block)
      const prev = main.scrollTop;
      const prevSB = main.style.scrollBehavior;
      main.style.scrollBehavior = 'auto';  // .app-main has scroll-behavior: smooth -> force instant for the audit
      main.scrollTop = main.scrollHeight + 500;
      await sleep(340);
      const blocks = $$('#app-main .card, #app-main .empty-state, #app-main .data-row, #app-main .task-row, #app-main .stem-card').filter(visible);
      const maxBottom = blocks.length ? Math.max(...blocks.map((el) => Math.round(el.getBoundingClientRect().bottom))) : null;
      out.lastContentBottom = maxBottom;
      out.contentClearOfBar = maxBottom == null ? true : maxBottom <= (out.ab ? out.ab.top + 2 : innerHeight);
      main.scrollTop = prev; await sleep(260); main.style.scrollBehavior = prevSB || '';
    } else {
      out.abOk = !ab();
      out.primary = null;
    }
    artifacts.pages[label] = out;
    const tag = `${label} (${out.innerW}x${out.innerH})`;
    add(`${tag}: no horizontal scroll`, out.noHScroll, `${out.docSW} vs ${out.innerW}`);
    add(`${tag}: no side-by-side unequal-height cards (${out.cards.pairs.length} side-by-side pair(s) checked)`, out.cards.violations.length === 0, JSON.stringify(out.cards.violations.slice(0, 4)));
    const badGrids = Object.entries(out.cards.grids).filter(([, g]) => g.spread > 3);
    add(`${tag}: equal-height card grids (${Object.keys(out.cards.grids).join(',') || 'none'})`, badGrids.length === 0, JSON.stringify(out.cards.grids));
    if (expectAb) {
      add(`${tag}: actionbar fixed at bottom (h 56-72, bottom==innerHeight)`, !!out.abOk, JSON.stringify(out.ab));
      add(`${tag}: action-primary visible`, !!out.primary && out.primary.visible, JSON.stringify(out.primary));
      add(`${tag}: content not hidden behind actionbar (bottom padding), last block bottom=${out.lastContentBottom} <= bar top ${out.ab ? out.ab.top : '-'}`, out.contentClearOfBar, JSON.stringify({ last: out.lastContentBottom, barTop: out.ab && out.ab.top }));
    } else {
      add(`${tag}: no bottom actionbar on this page (as designed)`, out.abOk, JSON.stringify(out.ab));
    }
    return out;
  };
  const subtabAudit = async (label, keys) => {
    const out = { label, keys, steps: [] };
    const abBefore = abRect();
    let okAll = true;
    for (const k of keys) {
      const t = $(`[data-testid=subtab-${k}]`);
      if (!t) { out.steps.push({ k, error: 'tab missing' }); okAll = false; continue; }
      t.click(); await sleep(820);
      await waitFor(() => Math.round(mainEl().scrollTop) <= 2, 800);
      const ps = panels().map((p) => p.getAttribute('data-testid'));
      const expectPanel = k.startsWith('voice-') ? 'subtab-panel-' + k.replace('voice-', '') : k.startsWith('mixer-') ? 'subtab-panel-' + k.replace('mixer-', '') : k.startsWith('separate-') ? 'subtab-panel-' + k.replace('separate-', '') : k.startsWith('train-') ? 'subtab-panel-' + k.replace('train-', '') : 'subtab-panel-' + k;
      const step = { k, selected: t.getAttribute('aria-selected'), active: t.classList.contains('active'), panels: ps, expectPanel, scrollTop: Math.round(mainEl().scrollTop), ab: abRect(), noHScroll: noHScroll() };
      step.ok = step.selected === 'true' && step.active && ps.length === 1 && ps[0] === expectPanel && step.noHScroll && JSON.stringify(step.ab) === JSON.stringify(abBefore);
      if (!step.ok) okAll = false;
      out.steps.push(step);
    }
    artifacts.subtabs[label] = out;
    const bad = out.steps.filter((s) => !s.ok);
    add(`${label}: subtabs ${keys.join('/')} — one panel at a time, aria-selected, actionbar fixed, no scroll jump`, okAll, JSON.stringify(bad.slice(0, 3)));
    return out;
  };
  const resize = async (w, h) => { try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') await window.__musicCoverQA.resize(w, h); } catch (_) {} await sleep(1000); };
  // capturePage can grab a stale frame right after navigation/resize/tab switch (v0.2.1 PM-V2-03): wait two animation
  // frames + settle, capture, then capture again ~260 ms later (overwrites with the fresh frame).
  const raf2 = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
  const shoot = async (name) => { await raf2(); await sleep(750); await raf2(); await shot(name); await sleep(260); await raf2(); await shot(name); await sleep(160); };

  // ---------------- HOME (1440)
  add('home navigated', await goto('#/', ['新建项目'], 1300));
  const home = await layoutAudit('home', { actionbar: 'none' });
  add('home: stat grid 4 equal cards + tool grid 4 equal cards', home.cards.grids['.stat-grid'] && home.cards.grids['.stat-grid'].n === 4 && home.cards.grids['.tool-grid'] && home.cards.grids['.tool-grid'].n === 4, JSON.stringify(home.cards.grids));
  await shoot('01-home');

  // ---------------- PROJECTS
  add('projects navigated', await goto('#/projects', ['项目'], 1200));
  await layoutAudit('projects', { actionbar: 'none' });
  await shoot('02-projects');

  // ---------------- NEW PROJECT (actionbar)
  add('new-project navigated', await goto('#/projects/new', ['新建项目'], 1300));
  await layoutAudit('new-project', { actionbar: 'expected' });
  await shoot('03-new-project');

  // ---------------- PROJECT DETAIL: separate (results default when stems exist) / voice / mixer
  add('project-separate navigated', await goto(`#/projects/${pid}?stage=separate`, ['分离'], 1700));
  await waitFor(() => $$('.stem-card').filter(visible).length >= 2, 12000);
  await layoutAudit('project-separate', { actionbar: 'expected' });
  await subtabAudit('project-separate', ['separate-settings', 'separate-results']);
  $(`[data-testid=subtab-separate-results]`).click(); await sleep(600);
  await shoot('04-project-separate');

  add('project-voice navigated', await goto(`#/projects/${pid}?stage=voice`, ['模型'], 1600));
  await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 8000);
  await layoutAudit('project-voice', { actionbar: 'expected' });
  await subtabAudit('project-voice', ['voice-convert', 'voice-models', 'voice-results']);
  $('[data-testid=subtab-voice-convert]').click();
  await waitFor(() => (!!$('.source-card') && visible($('.source-card'))) || /自然（少电音）/.test(mainText()), 10000);
  await sleep(900);
  await shoot('05-project-voice');

  add('project-mixer navigated', await goto(`#/projects/${pid}?stage=mixer`, ['混音'], 1700));
  await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 16000);
  await sleep(900);
  await layoutAudit('project-mixer', { actionbar: 'expected' });
  await subtabAudit('project-mixer', ['mixer-mix', 'mixer-export']);
  $('[data-testid=subtab-mixer-mix]').click(); await sleep(750);
  await shoot('06-project-mixer');

  // ---------------- TOOLS: separate / voice / train / mixer
  add('tool-separate navigated', await goto('#/tools/separate', ['分离'], 1500));
  await waitFor(() => !!$('[data-testid=subtab-separate-settings]'), 8000);
  await layoutAudit('tool-separate', { actionbar: 'expected' });
  await subtabAudit('tool-separate', ['separate-settings', 'separate-results']);
  $('[data-testid=subtab-separate-settings]').click(); await sleep(650);
  await shoot('07-tool-separate');

  add('tool-voice navigated', await goto('#/tools/voice', ['模型'], 1500));
  await waitFor(() => !!$('[data-testid=subtab-voice-convert]'), 8000);
  await layoutAudit('tool-voice', { actionbar: 'expected' });
  await subtabAudit('tool-voice', ['voice-convert', 'voice-models', 'voice-results']);
  $('[data-testid=subtab-voice-convert]').click();
  await waitFor(() => /上传一段要换声的人声|自然（少电音）/.test(mainText()) && (!!$('.dropzone') || !!$('.source-card')), 10000);
  await sleep(900);
  await shoot('08-tool-voice');

  add('tool-train navigated', await goto('#/tools/train', ['训练'], 1500));
  await waitFor(() => !!$('[data-testid=subtab-train-settings]'), 8000);
  await layoutAudit('tool-train', { actionbar: 'expected' });
  await subtabAudit('tool-train', ['train-settings', 'train-models']);
  add('tool-train: models subtab shows ModelLibrary (test01 visible)', /test01/.test(mainText()) && /模型与保存点|模型库/.test(mainText()), mainText().slice(0, 80));
  $('[data-testid=subtab-train-settings]').click();
  await waitFor(() => /训练设置|一键训练|训练轮数|数据集/.test(mainText()) && $$('#app-main .card').filter(visible).length >= 1, 10000);
  await sleep(900);
  await shoot('09-tool-train');

  add('tool-mixer navigated', await goto('#/tools/mixer', ['混音'], 1500));
  await sleep(800);
  // empty tool mixer = DropZone empty state only; subtabs/actionbar mount when tracks exist (v022_interact verifies with tracks)
  add('tool-mixer (empty): dropzone empty state shown, no subtabs/actionbar yet (by design; interact covers with tracks)', !!$('.dropzone') && !$('[data-testid=actionbar]') && !$('[data-testid=subtab-mixer-mix]'), JSON.stringify({ dropzone: !!$('.dropzone'), tabs: tabs().length, ab: !!ab() }));
  await layoutAudit('tool-mixer', { actionbar: 'none' });

  // ---------------- SETTINGS
  add('settings navigated', await goto('#/settings', ['设置'], 1400));
  await waitFor(() => /运行环境|引擎|工作区|外观/.test(mainText()) && $$('#app-main .card, #app-main .engine-grid').filter(visible).length >= 2, 10000);
  await sleep(1100);
  const settings = await layoutAudit('settings', { actionbar: 'none' });
  add('settings: engine grid equal-height (2x2)', !settings.cards.grids['.engine-grid'] || settings.cards.grids['.engine-grid'].spread <= 3, JSON.stringify(settings.cards.grids));
  await shoot('11-settings');

  // ---------------- IMPORT DIALOG (17) via voice 模型库 subtab
  add('tool-voice (models) for dialog', await goto('#/tools/voice', ['模型'], 1400));
  await waitFor(() => !!$('[data-testid=subtab-voice-models]'), 7000);
  $('[data-testid=subtab-voice-models]').click(); await sleep(900);
  const ib = btnByText('导入模型');
  add('voice models subtab: 导入模型 entry present', !!ib);
  if (ib) { try { ib.scrollIntoView({ block: 'center' }); } catch (_) {} ib.click(); }
  const modal = await waitFor(() => { const m = $('.modal.import-modal'); return m && /导入 RVC 模型/.test(norm(m.innerText)) && visible(m) ? m : null; }, 8000);
  add('import dialog opens (real modal, unchanged legacy selector)', !!modal);
  if (modal) {
    await waitFor(() => { const m = $('.modal.import-modal'); const cs = m ? getComputedStyle(m) : null; return !!m && cs && cs.opacity === '1' && m.getBoundingClientRect().height > 100; }, 4000);
    await sleep(1200);
    await shoot('17-import-model-dialog');
    await clickText('取消', { root: modal, wait: 500 });
  }

  // ================================================================ 1280x800 pass
  await resize(1280, 800);
  const z = await zoomInfo();
  add('resized to 1280x800 @ zoom 1', z.innerW === 1280 && z.innerH === 800 && (!z.qaInfo || Number(z.qaInfo.zoomFactor) === 1), JSON.stringify(z));
  const small = {};
  const pages1280 = [
    ['home', '#/', ['新建项目'], false],
    ['projects', '#/projects', ['项目'], false],
    ['new-project', '#/projects/new', ['新建项目'], true],
    ['project-separate', `#/projects/${pid}?stage=separate`, ['分离'], true],
    ['project-voice', `#/projects/${pid}?stage=voice`, ['模型'], true],
    ['project-mixer', `#/projects/${pid}?stage=mixer`, ['混音'], true],
    ['tool-separate', '#/tools/separate', ['分离'], true],
    ['tool-voice', '#/tools/voice', ['模型'], true],
    ['tool-train', '#/tools/train', ['训练'], true],
    ['tool-mixer', '#/tools/mixer', ['混音'], false],
    ['settings', '#/settings', ['设置'], false],
  ];
  for (const [label, hash, texts, expectAb] of pages1280) {
    add(`1280 ${label}: navigated`, await goto(hash, texts, label.startsWith('project-mixer') ? 1800 : 1200));
    if (label === 'project-mixer') await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 2 && !/正在加载音频/.test(mainText()), 15000);
    const a = await layoutAudit('1280-' + label, { actionbar: expectAb ? 'expected' : 'none' });
    small[label] = a;
    if (label === 'project-mixer') {
      await sleep(700);
      await shoot('14-1280x800');
    }
    if (label === 'project-voice') {
      await waitFor(() => (!!$('.source-card') && visible($('.source-card'))) || /自然（少电音）/.test(mainText()), 9000);
      await sleep(800);
      await shoot('26-1280x800-voice');
    }
  }
  add('1280x800: all pages no horizontal scroll', Object.values(small).every((a) => a.noHScroll), JSON.stringify(Object.entries(small).filter(([, a]) => !a.noHScroll).map(([k]) => k)));
  add('1280x800: all pages with actionbar have it fixed & primary visible', Object.values(small).every((a) => !a.ab || (a.abOk && a.primary && a.primary.visible)), JSON.stringify(Object.entries(small).filter(([, a]) => a.ab && !(a.abOk && a.primary && a.primary.visible)).map(([k, a]) => [k, a.ab, a.primary])));
  add('1280x800: no side-by-side unequal cards on any page', Object.values(small).every((a) => a.cards.violations.length === 0), JSON.stringify(Object.entries(small).filter(([, a]) => a.cards.violations.length).flatMap(([k, a]) => a.cards.violations.map((v) => k + ':' + JSON.stringify(v))).slice(0, 5)));

  add('no renderer JS errors during v0.2.2 layout run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
