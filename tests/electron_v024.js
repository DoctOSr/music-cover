//__COMMON__
// v0.2.4 acceptance (LOCAL candidate; unpublished) — album cover + project page buttons + mixer left column (4 rows).
// Windows: 1440x920 then 1280x800 (visible real Electron, real backend, real v024 workspace staged by v024_stage.py).
// 1) Home compact cards: no floating delete, no action row; cover icon vs format badge do not overlap.
// 2) Projects page cards: no floating delete (.pc-del), icon/fmt non-overlap, bottom .pc-actions (打开项目/删除/下一步)
//    gap >= 6, no overlap, inside card; shot 02-projects.png.
// 3) Project detail header: real cover from imported mp3/flac/m4a/NCM -> project-cover (84x84, alt=专辑封面, format badge,
//    loaded) across separate/voice/mixer stages, no overlap with title/actions/progress; no-cover / NCM-nocover -> NO
//    project-cover/.pd-cover/no broken img; bad-cover (corrupted stored cover) -> hidden, no crash; long-name project
//    header actions (4 buttons + delete with separator) no overlap w/ title or progress at 1440 + 1280; shot 33.
// 4) Mixer 5-track project: left column 4 rows (head/meta/volume row/ops row), 特效/EQ/重置 rects non-overlap gap>=6,
//    重置 right aligned, heights 24-30, text not clipped; left ~197/192 (v0.2.5); waveform ~941/786; row height 118-124; master
//    equal height; FX expand delta ~+100; EQ panel 880x389 without changing row height; 5 tracks scroll; no h-scroll;
//    volume/reset/play sanity; shot 34-mixer-left-spacious.png.
(async () => {
  const STAGE = __STAGE_JSON__;
  const expectedShots = ['02-projects.png', '33-project-cover.png', '34-mixer-left-spacious.png'];
  const api = window.musicCover.api;
  const artifacts = { home: {}, cards: {}, cover: {}, nocover: {}, badcover: {}, longname: {}, mixer: {}, mixer1280: {}, cover1280: {} };
  let step = '';
  const STEP = (s) => { step = s; window.__qaStep = s; };
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st = await api.get_state();
  add('v024 workspace staged: 5-track project has 5 stems; cover/no-cover/NCM/bad-cover/long-name projects present', (() => {
    const ft = (st.projects || []).find((p) => p.id === STAGE.fivetrack);
    const ids = new Set((st.projects || []).map((p) => p.id));
    return !!ft && (ft.stems || []).length === 5 && ['cover_mp3', 'cover_flac', 'cover_m4a', 'cover_ncm', 'nocover', 'badcover', 'longname'].every((k) => ids.has(STAGE[k].pid));
  })(), JSON.stringify({ ft: (st.projects || []).find((p) => p.id === STAGE.fivetrack)?.stems?.length, n: (st.projects || []).length }));
  const sleep2 = (ms) => new Promise((r) => setTimeout(r, ms));
  const resize = async (w, h) => { try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') { await window.__musicCoverQA.resize(w, h); } } catch (_) {} await sleep2(950); };
  const shotWait = async (name) => { await sleep2(500); await shot(name); };
  const scrollMainTop = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = 0; window.scrollTo(0, 0); await sleep2(350); };
  const gotoOk = async (hash, texts, settle) => { const ok = await goto(hash, texts, settle); await sleep2(500); return ok; };
  const hscroll = () => { try { return document.documentElement.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } };
  const R = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const inter = (a, b) => !!a && !!b && a.l < b.r - 1 && a.r > b.l + 1 && a.t < b.b - 1 && a.b > b.t + 1;
  const inside = (a, b, pad = 2) => !!a && !!b && a.l >= b.l - pad && a.r <= b.r + pad && a.t >= b.t - pad && a.b <= b.b + pad;
  const norm2 = (el) => el ? norm(el.innerText) : '';
  const btnByText2 = (root, re) => [...(root || document).querySelectorAll('button')].find((b) => re.test(norm2(b)) && visible(b)) || null;
  const textOf = (el) => norm2(el);
  const waitProject = async (pid, stage, extraRe) => {
    const ok = await gotoOk(`#/projects/${pid}?stage=${stage}`, ['项目'], 1800);
    await waitFor(() => !!$('.pd-head') && !!$('.pd-name') && !/正在加载/.test(mainText()), 12000);
    if (extraRe) { try { await waitFor(() => extraRe.test(mainText()), 8000); } catch (_) {} }
    await sleep2(900);
    return ok;
  };

  try {
    // ============================================================ 1) HOME compact cards: no floating delete / no actions
    STEP('home');
    add('home navigated', await gotoOk('#/', ['新建项目'], 1500));
    await waitFor(() => $$('.pcard').length >= 1, 9000);
    await sleep2(700);
    const homeCards = $$('.pcard');
    const compactCards = $$('.pcard.compact');
    const anyFloatDel = $$('.pc-del').length + $$('.pcard .pc-cover button').length;
    const c0 = compactCards[0];
    const c0Cover = c0 ? c0.querySelector('.pc-cover') : null;
    const c0Icon = c0 ? c0.querySelector('.pc-cover-icon') : null;
    const c0Fmt = c0 ? c0.querySelector('.pc-cover-fmt') : null;
    const c0Acts = c0 ? c0.querySelector('.pc-actions') : null;
    const c0ActsVisible = c0Acts ? visible(c0Acts) : false;
    const c0Geom = { cover: R(c0Cover), icon: R(c0Icon), fmt: R(c0Fmt) };
    add('home compact cards: NO floating delete (.pc-del / button inside .pc-cover) and NO visible action row', compactCards.length >= 1 && anyFloatDel === 0 && !c0ActsVisible && hscroll(), JSON.stringify({ compact: compactCards.length, anyFloatDel, actsVisible: c0ActsVisible }));
    add('home compact card cover area: icon left / format badge right, non-overlapping, both inside .pc-cover', !!c0Cover && !!c0Icon && !!c0Fmt && !inter(c0Geom.icon, c0Geom.fmt) && c0Geom.icon.r <= c0Geom.fmt.l && inside(c0Geom.icon, c0Geom.cover) && inside(c0Geom.fmt, c0Geom.cover), JSON.stringify(c0Geom));
    artifacts.home = { cards: homeCards.length, compact: compactCards.length, anyFloatDel, c0Geom };

    // ============================================================ 2) PROJECTS page cards
    STEP('projects');
    add('projects navigated', await gotoOk('#/projects', ['项目'], 1800));
    await waitFor(() => $$('.pcard').length >= 6, 10000);
    await sleep2(900);
    const cards = $$('.pcard').filter(visible);
    const delCount = $$('.pc-del').length + $$('.pcard .pc-cover button').length;
    const cardAudit = cards.map((c) => {
      const cover = c.querySelector('.pc-cover');
      const icon = c.querySelector('.pc-cover-icon');
      const fmt = c.querySelector('.pc-cover-fmt');
      const acts = c.querySelector('.pc-actions');
      const btns = acts ? [...acts.querySelectorAll('button')].filter(visible) : [];
      const next = acts ? acts.querySelector('.pc-next') : null;
      const bRects = btns.map(R);
      const gaps = [];
      for (let i = 1; i < bRects.length; i++) gaps.push(bRects[i].l - bRects[i - 1].r);
      const prog = c.querySelector('.pc-progress');
      return {
        name: norm2(c.querySelector('.pc-title')),
        hasActions: !!acts && visible(acts),
        actTexts: btns.map((b) => norm2(b).slice(0, 12)),
        hasNext: !!next && visible(next),
        nextText: next ? norm2(next).slice(0, 24) : '',
        cover: R(cover), icon: R(icon), fmt: R(fmt), acts: R(acts), btns: bRects, nextR: R(next), prog: R(prog), card: R(c),
        iconFmtOk: !inter(R(icon), R(fmt)) && R(icon) && R(fmt) && R(icon).r <= R(fmt).l,
        noOverlap: bRects.every((b, i) => bRects.every((b2, j) => i === j || !inter(b, b2))),
        gaps,
      };
    });
    const allHaveActions = cardAudit.length >= 6 && cardAudit.every((c) => c.hasActions);
    const allBtns = cardAudit.every((c) => c.actTexts.some((t) => /打开项目/.test(t)) && c.actTexts.some((t) => /删除/.test(t)) && c.hasNext && /下一步/.test(c.nextText));
    const gapOk = cardAudit.every((c) => c.gaps.every((g) => g >= 6) && c.hasActions && c.btns.length >= 2);
    const noOverlapOk = cardAudit.every((c) => c.noOverlap && c.iconFmtOk && c.btns.every((b) => inside(b, c.card, 2)) && c.nextR && c.nextR.r <= c.card.r + 1 && c.acts && c.acts.t >= c.prog.b - 2);
    add('projects cards: NO floating delete (.pc-del / button in .pc-cover); every card has bottom .pc-actions (打开项目 / 删除 / 下一步：…)', delCount === 0 && allHaveActions && allBtns, JSON.stringify({ cards: cards.length, delCount, sample: cardAudit.slice(0, 3).map((c) => ({ n: c.name.slice(0, 14), acts: c.actTexts, next: c.nextText })) }));
    add('projects cards: icon/fmt non-overlap inside cover; action-row buttons non-overlap gap >= 6, inside card, below progress, not overflowing', noOverlapOk && gapOk && hscroll(), JSON.stringify({ gaps: cardAudit.map((c) => c.gaps), bad: cardAudit.filter((c) => !(c.noOverlap && c.iconFmtOk)).map((c) => c.name.slice(0, 12)) }));
    artifacts.cards = { count: cards.length, delCount, gaps: cardAudit.map((c) => c.gaps), sample: cardAudit.slice(0, 2) };
    await scrollMainTop();
    await shotWait('02-projects.png');

    // ============================================================ 3) PROJECT DETAIL: real cover (mp3) across stages + header actions + shot 33
    STEP('cover');
    const mp3 = STAGE.cover_mp3;
    const stageInfo = {};
    let coverSrc0 = '';
    for (const stg of ['separate', 'voice', 'mixer']) {
      await waitProject(mp3.pid, stg);
      await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
      await sleep2(500);
      const img = $('[data-testid=project-cover]');
      const cov = img ? img.closest('.pd-cover') : null;
      const fmtEl = cov ? cov.querySelector('.pd-cover-fmt') : null;
      const head = $('.pd-head'), info = $('.pd-info'), name = $('.pd-name'), acts = $('.pd-actions'), prog = $('.pd-progress');
      const loaded = !!img && img.complete === true && img.naturalWidth > 0;
      const src = img ? String(img.getAttribute('src') || '') : '';
      if (stg === 'separate') coverSrc0 = src;
      stageInfo[stg] = { found: !!img, count: $$('[data-testid=project-cover]').length, alt: img ? img.getAttribute('alt') : null, loaded, w: R(cov) ? R(cov).w : null, h: R(cov) ? R(cov).h : null, fmt: fmtEl ? norm2(fmtEl) : '', srcSame: stg !== 'separate' ? src === coverSrc0 : null, srcHead: src.slice(0, 26), cov: R(cov), info: R(info), name: R(name), acts: R(acts), prog: R(prog), head: R(head), radius: cov ? getComputedStyle(cov).borderRadius : '', objFit: img ? getComputedStyle(img).objectFit : '' };
    }
    const cS = stageInfo.separate, cV = stageInfo.voice, cM = stageInfo.mixer;
    const coverGeomOk = (s) => !!s && s.found && s.count === 1 && s.alt === '专辑封面' && s.loaded && s.w === 84 && s.h === 84 && /^data:image\/(png|jpeg|webp);base64,/.test(s.srcHead) && s.fmt === 'MP3' && /^8px|^10px/.test(s.radius) && (s.objFit === 'cover' || s.objFit === 'fill');
    add('project detail (mp3 cover) separate/voice/mixer: ONE project-cover per stage, alt=专辑封面, loaded, 84×84 rounded (10px), format badge MP3, data:image/png', coverGeomOk(cS) && coverGeomOk(cV) && coverGeomOk(cM), JSON.stringify({ s: [cS, cV, cM].map((s) => ({ found: s.found, w: s.w, h: s.h, alt: s.alt, fmt: s.fmt, loaded: s.loaded, radius: s.radius, fit: s.objFit })) }));
    add('cover persists across all 3 stages without re-fetch/flicker (same data URL) and never overlaps title / actions / progress; inside head, info to its right', cV.srcSame === true && cM.srcSame === true && (() => { for (const s of [cS, cV, cM]) { if (inter(s.cov, s.name) || inter(s.cov, s.acts) || inter(s.cov, s.prog) || !inside(s.cov, s.head) || !s.info || s.info.l < s.cov.r - 1) return false; } return true; })(), JSON.stringify({ same: [cV.srcSame, cM.srcSame], g: [cS, cV, cM].map((s) => ({ cov: s.cov, name: s.name, acts: s.acts })) }));
    artifacts.cover = { stages: stageInfo };

    // header pd-actions on mp3 cover project (voice stage): 4 buttons + delete separated, gaps >= 6, no overlap, inside head/viewport
    await waitProject(mp3.pid, 'voice');
    await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
    await sleep2(600);
    const actAudit = (tagLabel) => {
      const head = $('.pd-head'), acts = $('.pd-actions'), name = $('.pd-name'), titleRow = $('.pd-title-row'), prog = $('.pd-progress');
      const btns = [...acts.querySelectorAll('button')].filter(visible);
      const sep = acts.querySelector('.pd-actions-sep');
      const br = btns.map(R);
      const order = btns.map((b) => ({ t: norm2(b).slice(0, 14), aria: b.getAttribute('aria-label') || '', title: b.getAttribute('title') || '', r: R(b) }));
      // sort by visual position (row, then left) for gap check (wrapping allowed at narrow widths)
      const rows = [];
      order.forEach((o) => { const row = rows.find((rr) => Math.abs(rr[0].r.t - o.r.t) <= 4); if (row) row.push(o); else rows.push([o]); });
      rows.forEach((rr) => rr.sort((a, b) => a.r.l - b.r.l));
      const gaps = [];
      rows.forEach((rr) => { for (let i = 1; i < rr.length; i++) gaps.push(rr[i].r.l - rr[i - 1].r.r); });
      const textsOk = order.some((o) => /在文件夹中显示/.test(o.t)) && order.some((o) => /去混音台/.test(o.t)) && order.some((o) => /导出/.test(o.t)) && order.some((o) => o.aria === '删除项目' || o.title === '删除项目' || /pd-del/.test((o.aria || '') + (o.title || '')));
      const rectsNoOverlap = br.every((b, i) => br.every((b2, j) => i === j || !inter(b, b2)));
      const insideHead = br.every((b) => inside(b, R(head), 2));
      const insideVp = br.every((b) => b.l >= 0 && b.r <= window.innerWidth && b.t >= 0 && b.b <= window.innerHeight);
      const noNameOverlap = br.every((b) => !inter(b, R(name)) && !inter(b, R(titleRow)));
      const noProgOverlap = br.every((b) => !inter(b, R(prog)));
      const sepOk = !!sep && visible(sep);
      const sepBetween = !sep || (() => { const sr = R(sep); return br.some((b) => b.r <= sr.l + 2) && br.some((b) => b.l >= sr.r - 2); })();
      const headNoH = !!head && head.scrollWidth <= head.clientWidth + 2;
      return { n: btns.length, order, gaps, rows: rows.length, textsOk, rectsNoOverlap, insideHead, insideVp, noNameOverlap, noProgOverlap, sepOk, sepBetween, headNoH, head: R(head), acts: R(acts), name: R(name), prog: R(prog), hscroll: hscroll() };
    };
    const A = actAudit('1440');
    const actOk = (a, label) => a.n === 4 && a.textsOk && a.rectsNoOverlap && a.insideHead && a.insideVp && a.noNameOverlap && a.noProgOverlap && a.sepOk && a.sepBetween && a.gaps.every((g) => g >= 6) && a.headNoH && a.hscroll;
    add('detail header @1440: 4 buttons (在文件夹中显示/去混音台/导出/删除项目), delete separated by .pd-actions-sep, gaps >= 6, non-overlap, inside head & viewport, not over title/progress, no h-scroll', actOk(A, '1440'), JSON.stringify({ n: A.n, gaps: A.gaps, order: A.order.map((o) => o.t), sep: A.sepOk, noName: A.noNameOverlap, noProg: A.noProgOverlap, headNoH: A.headNoH }));
    artifacts.cover.actions1440 = A;
    await scrollMainTop();
    await sleep2(500);
    await shotWait('33-project-cover.png');

    // FLAC / M4A / NCM cover projects: project-cover shown with own mime + format badge
    const fmtChecks = {};
    for (const [key, wantFmt, wantMime] of [['cover_flac', 'FLAC', 'image/jpeg'], ['cover_m4a', 'M4A', 'image/png'], ['cover_ncm', 'MP3', 'image/jpeg']]) {
      const spec = STAGE[key];
      await waitProject(spec.pid, 'separate');
      await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
      await sleep2(600);
      const img = $('[data-testid=project-cover]');
      const cov = img ? img.closest('.pd-cover') : null;
      const fmtEl = cov ? cov.querySelector('.pd-cover-fmt') : null;
      const src = img ? String(img.getAttribute('src') || '') : '';
      fmtChecks[key] = { found: !!img, loaded: !!img && img.complete === true && img.naturalWidth > 0, w: R(cov) ? R(cov).w : null, h: R(cov) ? R(cov).h : null, fmt: fmtEl ? norm2(fmtEl) : '', mimeOk: src.startsWith('data:' + wantMime + ';base64,'), wantFmt, wantMime };
    }
    add('real cover imports FLAC(JPEG)/M4A(PNG)/NCM(JPEG -> cover.jpg): project-cover shown, 84×84, loaded, correct data mime, format badge FLAC / M4A / MP3', ['cover_flac', 'cover_m4a', 'cover_ncm'].every((k) => fmtChecks[k].found && fmtChecks[k].loaded && fmtChecks[k].w === 84 && fmtChecks[k].h === 84 && fmtChecks[k].fmt === fmtChecks[k].wantFmt && fmtChecks[k].mimeOk), JSON.stringify(fmtChecks));
    artifacts.cover.formats = fmtChecks;

    // no-cover project (plain mp3) + NCM without cover: NO project-cover / NO .pd-cover / NO broken img; pd-info starts left
    const ncAudit = {};
    for (const [key, label] of [['nocover', 'mp3-no-cover'], ['ncm_nocover', 'ncm-no-cover']]) {
      const spec = STAGE[key];
      if (!spec) continue;
      await waitProject(spec.pid, 'voice');
      await sleep2(1300);
      const head = $('.pd-head'), info = $('.pd-info'), name = $('.pd-name');
      ncAudit[key] = { cover: $$('[data-testid=project-cover]').length, pdCover: $$('.pd-cover').length, headImgs: $$('.pd-head img').length, name: norm2(name), info: R(info), head: R(head), gapLeft: info && head ? R(info).l - R(head).l : null, hscroll: hscroll() };
    }
    add('no-cover projects (plain mp3 & 庐州月.ncm): NO project-cover / NO .pd-cover / NO broken <img> in header; header normal, pd-info starts from the left; no h-scroll', Object.values(ncAudit).every((a) => a.cover === 0 && a.pdCover === 0 && a.headImgs === 0 && a.name && a.gapLeft != null && a.gapLeft <= 40 && a.hscroll), JSON.stringify(ncAudit));
    artifacts.nocover = ncAudit;

    // bad cover project (source.cover present, stored cover bytes corrupted -> project_cover null): hidden, no crash
    STEP('badcover');
    await waitProject(STAGE.badcover.pid, 'voice');
    await sleep2(1600);
    const bc = { cover: $$('[data-testid=project-cover]').length, pdCover: $$('.pd-cover').length, headImgs: $$('.pd-head img').length, name: norm2($('.pd-name')), head: !!$('.pd-head'), hscroll: hscroll(), errors: errors.length };
    add('bad cover (corrupted stored cover.png, source.cover kept): project-cover/.pd-cover hidden, no broken <img>, no JS error, page renders normally', bc.cover === 0 && bc.pdCover === 0 && bc.headImgs === 0 && bc.head && !!(bc.name || '').length && bc.hscroll && bc.errors === 0, JSON.stringify(bc));
    artifacts.badcover = bc;

    // long-name cover project: header buttons/title/progress no overlap at 1440
    STEP('longname');
    await waitProject(STAGE.longname.pid, 'voice');
    await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
    await sleep2(700);
    const L1440 = actAudit('long-1440');
    const lnName = { text: norm2($('.pd-name')).slice(0, 40), rect: R($('.pd-name')), sw: $('.pd-name') ? $('.pd-name').scrollWidth : null, cw: $('.pd-name') ? $('.pd-name').clientWidth : null };
    add('long project name @1440: cover + 4 buttons + delete separated; title (ellipsis allowed) never overlaps buttons/progress; buttons inside head/viewport; gaps >= 6; no h-scroll', actOk(L1440, 'long-1440') && /非常非常长/.test(lnName.text) && !inter(L1440.name, L1440.acts) && hscroll(), JSON.stringify({ n: L1440.n, gaps: L1440.gaps, rows: L1440.rows, name: lnName, noName: L1440.noNameOverlap, noProg: L1440.noProgOverlap, headNoH: L1440.headNoH }));
    artifacts.longname.actions1440 = L1440;
    artifacts.longname.name = lnName;

    // ============================================================ 4) MIXER 5-track: left column 4 rows, buttons, heights, FX, EQ, scroll; shot 34
    STEP('mixer');
    add('5-track mixer navigated', await waitProject(STAGE.fivetrack, 'mixer', /混音/));
    await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 5 && !/正在加载音频/.test(mainText()), 18000);
    await sleep2(1200);
    const mixerAudit = (label) => {
      const rows = $$('[data-testid=channel]').filter(visible);
      const master = $('[data-testid=master-row]');
      const main = $('#app-main') || mainEl();
      const primary = $('[data-testid=subtab-panel-mix]') || main;
      const geom = rows.map((r) => R(r));
      const mg = R(master);
      const lefts = rows.map((r) => R(r.querySelector('.tr-left')));
      const wfs = rows.map((r) => R(r.querySelector('[data-testid=waveform]')));
      const mL = master ? R(master.querySelector('.tr-left')) : null;
      const mWf = master ? master.querySelector('[data-testid=waveform]') : null;
      const rowAudits = rows.map((r) => {
        const left = r.querySelector('.tr-left');
        const lr = R(left);
        const head = r.querySelector('.tr-head'), meta = r.querySelector('.tr-meta'), vol = r.querySelector('.tr-vol-row'), ops = r.querySelector('.tr-ops-row');
        const rr = { head: R(head), meta: R(meta), vol: R(vol), ops: R(ops) };
        const volBtns = vol ? [...vol.querySelectorAll('button')].length : -1;
        const volInput = vol ? vol.querySelector('[data-testid=mixer-volume]') : null;
        const volVal = vol ? vol.querySelector('[data-testid=mixer-volume-value]') : null;
        const volLabel = vol ? norm2(vol.querySelector('.ch-mini-label')) : '';
        const fx = ops ? ops.querySelector('[data-testid=mixer-fx-toggle]') : null;
        const eq = ops ? ops.querySelector('[data-testid=mixer-eq-toggle]') : null;
        const rst = ops ? ops.querySelector('[data-testid=channel-reset]') : null;
        const fr = R(fx), er = R(eq), rsr = R(rst);
        const gaps = { fx_eq: fr && er ? er.l - fr.r : null, eq_reset: er && rsr ? rsr.l - er.r : null };
        const opsBtns = [fx, eq, rst].filter(Boolean);
        return {
          lr, rr, volBtns, hasVolInput: !!volInput, hasVolVal: !!volVal, volLabel,
          opsCount: ops ? ops.querySelectorAll('button').length : 0,
          fx: fr, eq: er, reset: rsr, gaps,
          sameRow: !!fr && !!er && !!rsr && Math.abs(fr.t - er.t) <= 3 && Math.abs(er.t - rsr.t) <= 3,
          noOverlap: !!fr && !!er && !!rsr && !inter(fr, er) && !inter(er, rsr) && !inter(fr, rsr),
          inLeft: !!fr && !!er && !!rsr && inside(fr, lr, 3) && inside(er, lr, 3) && inside(rsr, lr, 3),
          resetRight: !!rsr && !!lr ? (lr.r - rsr.r) <= 14 : false,
          btnH: [fr, er, rsr].map((b) => b ? b.h : null),
          clip: opsBtns.some((b) => b.scrollWidth > b.clientWidth + 2 || b.scrollHeight > b.clientHeight + 2),
          rowsStacked: rr.head && rr.meta && rr.vol && rr.ops && rr.head.b <= rr.meta.t + 1 && rr.meta.b <= rr.vol.t + 1 && rr.vol.b <= rr.ops.t + 1 && inside(rr.head, lr, 3) && inside(rr.meta, lr, 3) && inside(rr.vol, lr, 3) && inside(rr.ops, lr, 3),
          leftOverflow: left ? left.scrollWidth > left.clientWidth + 2 : true,
          opsOverflow: ops ? ops.scrollWidth > ops.clientWidth + 2 : true,
          rowOverflow: r.scrollWidth > r.clientWidth + 2,
        };
      });
      let mAudit = null;
      if (master) {
        const l = master.querySelector('.tr-left');
        const lr = R(l);
        const head = master.querySelector('.tr-head'), meta = master.querySelector('.tr-meta'), vol = master.querySelector('.tr-vol-row'), ops = master.querySelector('.tr-ops-row');
        const summ = master.querySelector('.master-summary');
        mAudit = { lr, head: R(head), meta: R(meta), volRow: R(vol), ops: R(ops), summText: norm2(summ), opsBtns: ops ? ops.querySelectorAll('button').length : -1, hasWave: !!master.querySelector('[data-testid=waveform]'), fxCount: master.querySelectorAll('[data-testid=mixer-fx-toggle]').length, mvol: (() => { const mv = master.querySelector('[data-testid=master-volume]'); return mv ? { min: mv.min, max: mv.max, step: mv.step, value: mv.value, aria: mv.getAttribute('aria-label') } : null; })() };
      }
      const heights = geom.map((g) => g.h);
      const rowStacked = geom.every((g, i) => i === 0 || g.t > geom[i - 1].b - 2);
      return {
        rows: rows.length, geom, mg, heights, mgH: mg ? mg.h : null, rowStacked,
        masterTop: mg && geom[0] ? mg.t < geom[0].t : false,
        leftW: lefts.map((l) => l && l.w), waveW: wfs.map((w) => w && w.w), mL, mWf: R(mWf),
        rowAudits, mAudit,
        mainScrollable: main ? main.scrollHeight > main.clientHeight + 20 : false, mainSH: main ? main.scrollHeight : null, mainCH: main ? main.clientHeight : null,
        hscroll: hscroll(), pageOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        wOverH3: geom.every((g) => g.w > g.h * 3),
        rowsW: geom.map((g) => g.w), mainW: main ? Math.round(main.getBoundingClientRect().width) : null,
      };
    };
    const M = mixerAudit('1440');
    const mRows = M.rowAudits;
    const hOk = (M2) => M2.rows === 5 && M2.heights.every((h) => h >= 118 && h <= 124) && M2.mgH != null && Math.abs(M2.mgH - M2.heights[0]) <= 2 && M2.masterTop && M2.rowStacked && M2.wOverH3;
    add('mixer 5-track @1440: Master + 5 rows; row heights 118–124; Master equal height (±2); rows stacked; w > h*3; 5 tracks scrollable; no horizontal scroll', hOk(M) && M.mainScrollable && M.hscroll && !M.pageOverflow, JSON.stringify({ rows: M.rows, heights: M.heights, mgH: M.mgH, mainSH: M.mainSH, mainCH: M.mainCH, hscroll: M.hscroll }));
    add('mixer @1440: left column 192–212 (expect ~197, v0.2.5), waveform ~941 (937–945); rows within main width; no row overflow', M.leftW.every((w) => w >= 194 && w <= 200) && M.waveW.every((w) => w >= 937 && w <= 945) && Math.abs(M.leftW[0] - 197) <= 3 && mRows.every((r) => !r.rowOverflow), JSON.stringify({ leftW: M.leftW, waveW: M.waveW, mWf: M.mWf, mainW: M.mainW }));
    add('mixer left column 4 rows: head → meta → volume row (响度 + range + dB, NO buttons) → ops row; stacked, inside left col, no overflow/clipping', mRows.every((r) => r.rowsStacked && r.volBtns === 0 && r.hasVolInput && r.hasVolVal && r.volLabel === '响度' && !r.leftOverflow && !r.opsOverflow), JSON.stringify(mRows.map((r) => ({ stack: r.rowsStacked, volBtns: r.volBtns, label: r.volLabel, leftOverflow: r.leftOverflow, opsOverflow: r.opsOverflow }))));
    add('mixer ops row: 特效 + EQ + 重置 same row, heights 24–30, rects non-overlap, 特效↔EQ gap >= 6, EQ↔重置 gap >= 6, 重置 right-aligned, all inside left column, text not clipped', mRows.every((r) => r.opsCount === 3 && r.sameRow && r.noOverlap && r.gaps.fx_eq >= 6 && r.gaps.eq_reset >= 6 && r.inLeft && r.resetRight && r.btnH.every((h) => h >= 24 && h <= 30) && !r.clip), JSON.stringify({ gaps: mRows.map((r) => r.gaps), btnH: mRows[0].btnH, resetRight: mRows.map((r) => r.resetRight) }));
    add('Master row: same 4-row height; 4th row shows export summary (导出格式 WAV / 参与导出 / 保存至), no buttons in master ops, no waveform, master-volume -24..24 step 0.5 default 0', !!M.mAudit && M.mAudit.opsBtns === 0 && !M.mAudit.hasWave && M.mAudit.fxCount === 0 && /导出格式\s*WAV/.test(M.mAudit.summText) && /参与导出/.test(M.mAudit.summText) && /保存至/.test(M.mAudit.summText) && !!M.mAudit.mvol && M.mAudit.mvol.min === '-24' && M.mAudit.mvol.max === '24' && M.mAudit.mvol.step === '0.5' && Number(M.mAudit.mvol.value) === 0 && M.mAudit.head.b <= M.mAudit.meta.t + 1 && M.mAudit.meta.b <= M.mAudit.volRow.t + 1 && M.mAudit.volRow.b <= M.mAudit.ops.t + 1, JSON.stringify({ summ: M.mAudit?.summText?.slice(0, 80), mvol: M.mAudit?.mvol, volRow: M.mAudit?.volRow, ops: M.mAudit?.ops, opsBtns: M.mAudit?.opsBtns }));
    artifacts.mixer = M;

    // ---- interactions: FX expand delta ~ +100; EQ panel 880x389 without changing row height; volume + reset + play sanity
    const toneCh = $$('[data-testid=channel]').find((c) => /test01/.test(norm2(c.querySelector('.ch-name')))) || $$('[data-testid=channel]')[0];
    const fxBtn = toneCh.querySelector('[data-testid=mixer-fx-toggle]');
    const eqBtn = toneCh.querySelector('[data-testid=mixer-eq-toggle]');
    const rstBtn = toneCh.querySelector('[data-testid=channel-reset]');
    const h0 = R(toneCh).h;
    const otherH0 = $$('[data-testid=channel]').filter((c) => c !== toneCh).map((c) => R(c).h);
    if (fxBtn) fxBtn.click();
    await waitFor(() => !!$('[data-testid=mixer-fx-panel]') && !!$('[data-testid=mixer-tone-brightness]'), 7000);
    await sleep2(800);
    const h1 = R(toneCh).h;
    const otherH1 = $$('[data-testid=channel]').filter((c) => c !== toneCh).map((c) => R(c).h);
    const fxPanel = $('[data-testid=mixer-fx-panel]');
    const fxDelta = h1 - h0;
    add('FX expand: row grows by ~+100px (92–114); fx panel holds only 声像/透亮度/干湿度 (no EQ controls); other rows unchanged; still no h-scroll', fxDelta >= 92 && fxDelta <= 114 && !!fxPanel && $$('[data-testid=mixer-tone-brightness]').length === 1 && $$('[data-testid=mixer-tone-wet]').length === 1 && $$('[data-testid=mixer-pan]').length === 1 && !$('[data-testid=mixer-eq-band-0]') && otherH1.every((h, i) => Math.abs(h - otherH0[i]) <= 2) && hscroll(), JSON.stringify({ h0, h1, fxDelta, otherH0, otherH1 }));
    if (fxBtn) { fxBtn.click(); await sleep2(700); }
    const hAfterFx = R(toneCh).h;
    if (eqBtn) eqBtn.click();
    await waitFor(() => !!$('[data-testid=mixer-eq-panel]') && !!$('[data-testid=mixer-eq-band-0]'), 8000);
    await sleep2(800);
    const eqRect = R($('[data-testid=mixer-eq-panel]'));
    const hEq = R(toneCh).h;
    add('EQ panel opens as overlay 880×389 and does NOT change row height; row returns to base height after FX closed', !!eqRect && Math.abs(eqRect.w - 880) <= 2 && Math.abs(eqRect.h - 389) <= 4 && Math.abs(hEq - h0) <= 2 && Math.abs(hAfterFx - h0) <= 3, JSON.stringify({ eqRect, h0, hAfterFx, hEq }));
    if ($('[data-testid=mixer-eq-close]')) { $('[data-testid=mixer-eq-close]').click(); await sleep2(700); }
    // volume + reset + play sanity on the new 4-row control layout
    const setRange = (el, v) => { if (!el) return; const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; setter.call(el, String(v)); el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); };
    const volEl = toneCh.querySelector('[data-testid=mixer-volume]');
    setRange(volEl, 6); await sleep2(600);
    const volVal1 = norm2(toneCh.querySelector('[data-testid=mixer-volume-value]'));
    const resetEnabled = rstBtn && rstBtn.disabled === false;
    if (rstBtn) rstBtn.click();
    await sleep2(800);
    const volVal2 = norm2(toneCh.querySelector('[data-testid=mixer-volume-value]'));
    const resetDisabled = rstBtn ? rstBtn.disabled === true : false;
    const tplay = $('[data-testid=transport-play]');
    if (tplay) tplay.click();
    const playing = await waitFor(() => { const t = $('[data-testid=transport]'); return !!t && t.getAttribute('data-playing') === 'true'; }, 6000);
    const p0 = Number(($('[data-testid=transport-progress]') || {}).getAttribute?.('data-progress') || 0);
    await sleep2(800);
    const p1 = Number(($('[data-testid=transport-progress]') || {}).getAttribute?.('data-progress') || 0);
    if (tplay && playing) tplay.click();
    add('new left controls still function: 响度 +6 → +6.0 dB, channel-reset clears it (0.0 dB, button disabled again); transport plays with progress advancing', volVal1 === '+6.0 dB' && resetEnabled && volVal2 === '0.0 dB' && resetDisabled && playing === true && p1 > p0, JSON.stringify({ volVal1, resetEnabled, volVal2, resetDisabled, playing, p0, p1 }));
    await scrollMainTop();
    await sleep2(700);
    await shotWait('34-mixer-left-spacious.png');

    // ============================================================ 1280x800 checks
    STEP('1280');
    await resize(1280, 800);
    await sleep2(700);
    // projects cards @1280
    add('1280 projects navigated', await gotoOk('#/projects', ['项目'], 1700));
    await waitFor(() => $$('.pcard').length >= 6, 10000);
    await sleep2(800);
    const cards1280 = $$('.pcard').filter(visible);
    const cardAudit1280 = cards1280.map((c) => {
      const cover = c.querySelector('.pc-cover'), icon = c.querySelector('.pc-cover-icon'), fmt = c.querySelector('.pc-cover-fmt'), acts = c.querySelector('.pc-actions'), prog = c.querySelector('.pc-progress');
      const btns = acts ? [...acts.querySelectorAll('button')].filter(visible) : [];
      const br = btns.map(R);
      const rows = []; br.forEach((b) => { const row = rows.find((rr) => Math.abs(rr[0].t - b.t) <= 4); if (row) row.push(b); else rows.push([b]); }); rows.forEach((rr) => rr.sort((a, b2) => a.l - b2.l));
      const gaps = []; rows.forEach((rr) => { for (let i = 1; i < rr.length; i++) gaps.push(rr[i].l - rr[i - 1].r); });
      return { card: R(c), icon: R(icon), fmt: R(fmt), acts: R(acts), btns: br, gaps, prog: R(prog), name: norm2(c.querySelector('.pc-title')).slice(0, 12), ok: !inter(R(icon), R(fmt)) && br.every((b, i) => br.every((b2, j) => i === j || !inter(b, b2))) && br.every((b) => inside(b, R(c), 2)) && gaps.every((g) => g >= 6) && R(acts) && R(prog) && R(acts).t >= R(prog).b - 2 && R(icon).r <= R(fmt).l };
    });
    add('1280 projects cards: icon/fmt non-overlap; action buttons non-overlap gap >= 6, inside card, below progress; no h-scroll', cardAudit1280.length >= 6 && cardAudit1280.every((c) => c.ok) && hscroll(), JSON.stringify({ n: cardAudit1280.length, gaps: cardAudit1280.map((c) => c.gaps), bad: cardAudit1280.filter((c) => !c.ok).map((c) => c.name) }));
    // cover + header actions @1280 (mp3 project)
    await waitProject(STAGE.cover_mp3.pid, 'voice');
    await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
    await sleep2(700);
    const c1280 = { img: !!$('[data-testid=project-cover]'), cov: R($('[data-testid=project-cover]') ? $('[data-testid=project-cover]').closest('.pd-cover') : null), info: R($('.pd-info')), name: R($('.pd-name')), head: R($('.pd-head')), prog: R($('.pd-progress')) };
    const A1280 = actAudit('1280');
    add('1280 cover project: project-cover 84×84 shown; inside head, not overlapping title/actions/progress; info starts right of cover; no h-scroll', c1280.img && c1280.cov && c1280.cov.w === 84 && c1280.cov.h === 84 && inside(c1280.cov, c1280.head) && !inter(c1280.cov, c1280.name) && !inter(c1280.cov, A1280.acts) && !inter(c1280.cov, c1280.prog) && c1280.info.l >= c1280.cov.r - 1 && hscroll(), JSON.stringify(c1280));
    add('1280 detail header: 4 buttons + delete separated, gaps >= 6, non-overlap (wrapping allowed), inside head/viewport, not over title/progress, no h-scroll', actOk(A1280, '1280'), JSON.stringify({ n: A1280.n, gaps: A1280.gaps, rows: A1280.rows, noName: A1280.noNameOverlap, noProg: A1280.noProgOverlap, headNoH: A1280.headNoH, sep: A1280.sepOk }));
    artifacts.cover1280 = { cover: c1280, actions: A1280 };
    // long name @1280
    await waitProject(STAGE.longname.pid, 'voice');
    await waitFor(() => !!$('[data-testid=project-cover]'), 9000);
    await sleep2(700);
    const L1280 = actAudit('long-1280');
    add('1280 long project name: 4 buttons + delete separated, gaps >= 6, non-overlap (wrap allowed), inside head/viewport, not over title/progress; no h-scroll', actOk(L1280, 'long-1280') && !inter(L1280.name, L1280.acts) && hscroll(), JSON.stringify({ n: L1280.n, gaps: L1280.gaps, rows: L1280.rows, noName: L1280.noNameOverlap, noProg: L1280.noProgOverlap, headNoH: L1280.headNoH }));
    artifacts.longname.actions1280 = L1280;
    // mixer 5-track @1280
    await waitProject(STAGE.fivetrack, 'mixer', /混音/);
    await waitFor(() => $$('[data-testid=channel]').filter(visible).length >= 5 && !/正在加载音频/.test(mainText()), 18000);
    await sleep2(1100);
    const M1280 = mixerAudit('1280');
    add('1280 mixer 5-track: rows 118–124, Master equal, stacked; left 189–195 (expect ~192), waveform ~786 (782–790); weights/w>h*3; 5 tracks scroll; no h-scroll', hOk(M1280) && M1280.leftW.every((w) => w >= 189 && w <= 195) && Math.abs(M1280.leftW[0] - 192) <= 3 && M1280.waveW.every((w) => w >= 782 && w <= 790) && M1280.mainScrollable && M1280.hscroll && !M1280.pageOverflow, JSON.stringify({ rows: M1280.rows, heights: M1280.heights, mgH: M1280.mgH, leftW: M1280.leftW, waveW: M1280.waveW, hscroll: M1280.hscroll }));
    add('1280 mixer ops row: 特效/EQ/重置 same row, gaps >= 6, non-overlap, heights 24–30, 重置 right-aligned, inside left col, no clipping/overflow', M1280.rowAudits.every((r) => r.opsCount === 3 && r.sameRow && r.noOverlap && r.gaps.fx_eq >= 6 && r.gaps.eq_reset >= 6 && r.inLeft && r.resetRight && r.btnH.every((h) => h >= 24 && h <= 30) && !r.clip && r.rowsStacked && r.volBtns === 0 && !r.leftOverflow && !r.opsOverflow), JSON.stringify({ gaps: M1280.rowAudits.map((r) => r.gaps), btnH: M1280.rowAudits[0].btnH, resetRight: M1280.rowAudits.map((r) => r.resetRight) }));
    artifacts.mixer1280 = M1280;
    await resize(1440, 920);
    await sleep2(600);
  } catch (e) {
    return { checks, errors, shots, shots_expected: expectedShots, artifacts, step, fatal: String((e && e.stack) || e) };
  }
  add('no renderer JS errors during v024 run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
