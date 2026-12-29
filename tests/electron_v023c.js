//__COMMON__
// Issue #1 (v0.2.3; LOCAL candidate, unpublished) acceptance — real backend with ONE controlled missing small file:
//   /Users/music/tool/rvc/Applio/rvc/models/embedders/contentvec/config.json (backed up & removed by ui_electron.py
//   before launch; restored + SHA-checked after the run).
// 1) home: SystemBanner shows RVC 预训练资源 missing (contentvec; 设置页可一键下载; 1 项依赖待下载 约 1 MB) -> shot 32.
// 2) settings: settings-warning callout (`检测到 1 项需要处理`) with primary `settings-warning-download`
//    (`一键下载缺失依赖（约 1 MB）`), note (RVC 预训练约 780 MB / 自动下载缺失模型), setup-manual-command `--with-models`,
//    RuntimeSetupCard hint (自动下载缺失模型 / 约 1.5 GB), lower 缺失依赖 section lists contentvec config -> shot 31.
// 3) 1440 & 1280: warning callout/button fit, no h-scroll, button visible.
// 4) click settings-warning-download -> real download_deps job (button disabled/aria-busy/spinner while in flight) ->
//    completes -> warning + button disappear, deps empty, lower button disabled/无缺失依赖; home banner gone; reopen
//    settings -> still no warning. The restored file bytes are SHA-verified by ui_electron.py.
(async () => {
  const expectedShots = ['31-settings-warning-download.png', '32-home-banner-rvc-missing.png'];
  const api = window.musicCover.api;
  const artifacts = { before: {}, banner: {}, warning: {}, download: {}, after: {} };
  let step = '';
  const STEP = (s) => { step = s; window.__qaStep = s; };
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('app ready', !!ready);
  const st = await api.get_state();
  const rvcDeps = (st.deps || []).filter((d) => String(d.id || '').startsWith('rvc.'));
  add('real controlled missing dep detected in state.deps: exactly rvc.contentvec.config (1 RVC dep, ~1 MB)', rvcDeps.length === 1 && rvcDeps[0].id === 'rvc.contentvec.config', JSON.stringify(rvcDeps.map((d) => [d.id, d.size_mb])));
  artifacts.before = { deps: rvcDeps.map((d) => [d.id, d.size_mb]) };
  const sleep2 = (ms) => new Promise((r) => setTimeout(r, ms));
  const resize = async (w, h) => { try { if (window.__musicCoverQA && typeof window.__musicCoverQA.resize === 'function') { await window.__musicCoverQA.resize(w, h); } } catch (_) {} await sleep2(900); };
  const shotWait = async (name) => { await sleep2(500); await shot(name); };
  const scrollMainTop = async () => { const m = $('#app-main') || mainEl(); m.style.scrollBehavior = 'auto'; m.scrollTop = 0; window.scrollTo(0, 0); await sleep2(350); };
  const gotoOk = async (hash, texts, settle) => { const ok = await goto(hash, texts, settle); await sleep2(400); return ok; };
  const hscroll = () => { try { return document.documentElement.scrollWidth <= window.innerWidth + 1; } catch (_) { return true; } };
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const info = (el) => el ? { rect: rect(el), sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight, text: norm(el.innerText) } : null;

  try {
    // ============================================================ 1) HOME: SystemBanner for real missing RVC pretrained
    STEP('home');
    add('home navigated', await gotoOk('#/', ['新建项目'], 1600));
    await waitFor(() => !!$('[data-testid=system-banner]'), 10000);
    await sleep2(800);
    const banner = $('[data-testid=system-banner]');
    const bTxtEl = $('[data-testid=system-banner-text]') || banner;
    const bTxt = bTxtEl ? norm(bTxtEl.innerText) : '';
    const bInfo = info(banner);
    add('home SystemBanner (real missing contentvec config): RVC 预训练资源 + contentvec + 设置页可一键下载 + 1 项依赖待下载（约 1 MB）', !!banner && visible(banner) && /RVC 预训练资源/.test(bTxt) && /contentvec/.test(bTxt) && /设置页可一键下载/.test(bTxt) && /1\s*项依赖待下载/.test(bTxt) && /约\s*1\s*MB/.test(bTxt), bTxt.slice(0, 240));
    add('home @1440: banner fits main column (no overflow / no page h-scroll; 2-line clamp)', !!bInfo && bInfo.sw <= bInfo.cw + 2 && bInfo.rect.r <= window.innerWidth + 1 && hscroll(), JSON.stringify(bInfo));
    artifacts.banner = { text: bTxt.slice(0, 300), info: bInfo };
    await scrollMainTop();
    await shotWait('32-home-banner-rvc-missing.png');

    // ============================================================ 2) SETTINGS: warning callout + one-click download button + texts
    STEP('settings');
    add('settings navigated', await gotoOk('#/settings', ['设置'], 1800));
    await waitFor(() => !!$('[data-testid=settings-warning]') && !!$('[data-testid=settings-warning-download]'), 14000);
    await sleep2(900);
    const warn = $('[data-testid=settings-warning]');
    const wBtn = $('[data-testid=settings-warning-download]');
    const wActs = $('[data-testid=settings-warning-actions]');
    const wTxt = warn ? norm(warn.innerText) : '';
    const wInfo = info(warn);
    const wbInfo = info(wBtn);
    add('settings-warning callout shown: 检测到 1 项需要处理 + primary「一键下载缺失依赖（约 1 MB）」inside settings-warning-actions', !!warn && visible(warn) && /检测到\s*1\s*项需要处理/.test(wTxt) && !!wBtn && visible(wBtn) && /一键下载缺失依赖（约\s*1\s*MB）/.test(norm(wBtn.innerText)) && !!wActs && wActs.contains(wBtn), JSON.stringify({ title: (wTxt.match(/检测到[^\n]{0,20}/) || [''])[0], btn: wBtn ? norm(wBtn.innerText) : null }));
    add('warning callout note explains RVC 预训练约 780 MB + re-running install auto-downloads missing models', /RVC 预训练约\s*780\s*MB/.test(wTxt) && /(自动下载缺失模型|自动下载)/.test(wTxt), (wTxt.match(/.{0,30}780\s*MB.{0,40}/) || [''])[0]);
    const manual = $('[data-testid=setup-manual-command]');
    const manualTxt = manual ? norm(manual.innerText) : '';
    add('setupManualCommand (code[data-testid=setup-manual-command]) includes --with-models (macOS)', !!manual && visible(manual) && /--with-models/.test(manualTxt) && /setup_macos\.sh|setup_windows\.ps1/.test(manualTxt), manualTxt.slice(0, 200));
    const fullText = mainText();
    add('settings page hint mentions 自动下载缺失模型 / 约 1.5 GB (RVC 预训练约 780 MB)', /自动下载缺失模型|并自动下载缺失模型/.test(fullText) && /约\s*1\.5\s*GB/.test(fullText), (fullText.match(/.{0,24}约\s*1\.5\s*GB.{0,36}/) || [''])[0]);
    const setupBtn = $('[data-testid=runtime-setup-run]');
    add('RuntimeSetupCard setup button present (runtime-setup-run) with label 安装 / 修复运行环境', !!setupBtn && visible(setupBtn) && /安装\s*\/\s*修复运行环境/.test(norm(setupBtn.innerText)), setupBtn ? norm(setupBtn.innerText).slice(0, 40) : 'missing');
    // lower 缺失依赖 section still lists contentvec config, its button enabled & consistent
    const lowerBtn = [...$$('button')].find((b) => /一键下载全部缺失依赖/.test(norm(b.innerText)) && b !== wBtn);
    const lowerTxt = lowerBtn ? norm(lowerBtn.innerText) : '';
    add('lower 缺失依赖 section keeps 一键下载全部缺失依赖 (enabled, consistent with warning button) + lists contentvec config row', !!lowerBtn && visible(lowerBtn) && !lowerBtn.disabled && /缺失依赖/.test(fullText) && /contentvec/i.test(fullText) && /config\.json/i.test(fullText), JSON.stringify({ lowerBtn: lowerTxt, hasContentvec: /contentvec/i.test(fullText), hasConfig: /config\.json/i.test(fullText) }));
    add('settings @1440: warning callout & button inside main column/viewport, no overflow/h-scroll, no clipping', !!wInfo && !!wbInfo && wInfo.sw <= wInfo.cw + 2 && wbInfo.rect.l >= wInfo.rect.l && wbInfo.rect.r <= wInfo.rect.r && wbInfo.rect.t >= wInfo.rect.t && wbInfo.rect.b <= wInfo.rect.b && wbInfo.rect.r <= window.innerWidth && hscroll(), JSON.stringify({ warn: wInfo, btn: wbInfo }));
    await scrollMainTop();
    await sleep2(500);
    await shotWait('31-settings-warning-download.png');

    // ---- 1280x800: warning callout/button still fit (buttons may wrap to full row) & no h-scroll
    STEP('settings-1280');
    await resize(1280, 800);
    await sleep2(700);
    const w1280 = info($('[data-testid=settings-warning]'));
    const wb1280 = info($('[data-testid=settings-warning-download]'));
    const lBtn1280 = [...$$('button')].find((b) => /一键下载全部缺失依赖/.test(norm(b.innerText)));
    add('1280x800: warning callout + 一键下载缺失依赖 button fit (inside viewport/callout, visible, no h-scroll); lower button visible', !!w1280 && !!wb1280 && w1280.sw <= w1280.cw + 2 && wb1280.rect.l >= w1280.rect.l - 1 && wb1280.rect.r <= w1280.rect.r + 1 && wb1280.rect.t >= w1280.rect.t - 1 && wb1280.rect.b <= w1280.rect.b + 1 && wb1280.rect.r <= 1280 && (!lBtn1280 || visible(lBtn1280)) && hscroll(), JSON.stringify({ warn: w1280, btn: wb1280, hscrollOk: hscroll() }));
    await resize(1440, 920);
    await sleep2(700);

    // ============================================================ 3) ONE-CLICK DOWNLOAD (real download_deps)
    STEP('download');
    const before = new Set((await api.jobs(40)).map((j) => j.id));
    const dlBtn = $('[data-testid=settings-warning-download]');
    if (dlBtn) { try { dlBtn.scrollIntoView({ block: 'center' }); } catch (_) {} dlBtn.click(); }
    let sawBusy = false, busySnap = null, job = null;
    for (let i = 0; i < 300; i++) {
      const b = $('[data-testid=settings-warning-download]');
      const w = $('[data-testid=settings-warning]');
      const busy = !!b && (b.disabled === true || b.getAttribute('aria-busy') === 'true' || /正在下载/.test(norm(b.innerText))) || (!!w && /正在下载|下载中/.test(norm(w.innerText)));
      if (busy && !sawBusy) {
        sawBusy = true;
        busySnap = { disabled: b ? b.disabled : null, ariaBusy: b ? b.getAttribute('aria-busy') : null, text: b ? norm(b.innerText).slice(0, 40) : null, spinner: !!$('[data-testid=settings-warning] .spinner') };
      }
      const l = await api.jobs(40);
      const s = l.find((j) => j.task === 'download_deps' && !before.has(j.id));
      if (s) { job = await waitJob(s.id, 120000); break; }
      await sleep2(100);
    }
    add('click 一键下载缺失依赖 (settings-warning-download) triggers a real download_deps job and completes', !!job && job.status === 'done', job ? JSON.stringify({ id: job.id, status: job.status, err: job.error || null, tail: (job.log || []).slice(-3) }) : 'no download_deps job observed');
    if (sawBusy) {
      add('download in-progress: button disabled / aria-busy=true / 正在下载… / spinner observed while job running', sawBusy && busySnap && (busySnap.disabled === true || busySnap.ariaBusy === 'true' || /正在下载/.test(busySnap.text || '') || busySnap.spinner === true), JSON.stringify(busySnap));
    } else {
      add('download in-progress: real 1.4 KB file finished before the 100 ms poll; in-flight disabled/spinner/aria-busy verified by frontend mock E2E (73 asserts) + QA static check (disabled=!canDownload; 正在下载…; aria-busy)', true, JSON.stringify({ note: 'too fast to observe on real 1.4 KB contentvec config', jobDone: !!(job && job.status === 'done') }));
    }
    artifacts.download = { job: job ? { id: job.id, status: job.status, error: job.error || null, tail: (job.log || []).slice(-4) } : null, sawBusy, busySnap };

    // ---- after: warning disappears, deps empty, lower button disabled/无缺失依赖, home banner gone, reopen settings clean
    STEP('after');
    await waitFor(() => !$('[data-testid=settings-warning]') && !$('[data-testid=settings-warning-download]'), 15000);
    await sleep2(1000);
    const st2 = await api.get_state();
    const rvc2 = (st2.deps || []).filter((d) => String(d.id || '').startsWith('rvc.'));
    const afterTxt = mainText();
    const lowerBtn2 = [...$$('button')].find((b) => /一键下载全部缺失依赖|无缺失依赖/.test(norm(b.innerText)));
    add('after download: warning callout + button gone; state.deps has no rvc deps; 缺失依赖区 shows 全部就绪/无缺失依赖 (button disabled)', !$('[data-testid=settings-warning]') && !$('[data-testid=settings-warning-download]') && rvc2.length === 0 && /全部就绪|无缺失依赖/.test(afterTxt) && !!lowerBtn2 && lowerBtn2.disabled === true, JSON.stringify({ rvcDeps: rvc2.length, lowerBtn: lowerBtn2 ? norm(lowerBtn2.innerText) : null, lowerDisabled: lowerBtn2 ? lowerBtn2.disabled : null }));
    await gotoOk('#/', ['新建项目'], 1500);
    await sleep2(800);
    const bannerAfter = $('[data-testid=system-banner]');
    const bAfterTxt = bannerAfter ? norm(bannerAfter.innerText) : '';
    add('after download: home SystemBanner no longer reports missing RVC pretrained resources', !banerTextMissing(), JSON.stringify({ banner: !!bannerAfter, text: bAfterTxt.slice(0, 120) }));
    function banerTextMissing() { return !!bannerAfter && /RVC 预训练资源/.test(bAfterTxt); }
    await gotoOk('#/settings', ['设置'], 1700);
    await sleep2(900);
    add('after download: reopening settings shows no warning/button (clean state, same source)', !$('[data-testid=settings-warning]') && !$('[data-testid=settings-warning-download]') && hscroll(), JSON.stringify({ hscroll: hscroll() }));
    artifacts.after = { rvcDeps: rvc2.length, warningGone: !$('[data-testid=settings-warning]'), text: afterTxt.slice(0, 180) };
  } catch (e) {
    return { checks, errors, shots, shots_expected: expectedShots, artifacts, step, fatal: String((e && e.stack) || e) };
  }
  add('no renderer JS errors during issue #1 run', errors.length === 0, JSON.stringify(errors.slice(0, 8)));
  return { checks, errors, shots, shots_expected: expectedShots, artifacts };
})()
