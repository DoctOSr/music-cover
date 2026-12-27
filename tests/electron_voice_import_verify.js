//__COMMON__
// Verify an imported model is selectable/auditionable/settable on the standalone voice tool page
// (ToolTrainPage's ModelLibrary is management-only by design: no checkpoint radio/selection there).
(async () => {
  const api = window.musicCover.api;
  const shots = [];
  const ready = await waitFor(() => !!(window.musicCover && window.musicCover.api && document.body.innerText.length > 80), 25000);
  add('voice page ready', !!ready);
  add('voice page navigated', await goto('#/tools/voice', ['模型与保存点'], 1500));
  await waitText(['qa_ui_imported'], 15000);
  await sleep(900);
  const m = (await api.get_state()).models.find((x) => x.id === 'qa_ui_imported');
  add('imported model present in state (imported + preview)', !!m && m.source === 'imported' && m.checkpoints.some((c) => c.preview_rel), m ? JSON.stringify({ source: m.source, cks: m.checkpoints.map((c) => [c.label, c.preview_rel]) }) : 'missing');
  const lb = $$('.ml-cp-label-btn').find((b) => (b.getAttribute('title') || '').includes('选择 qa_ui_imported'));
  add('imported model checkpoint row is selectable (label button)', !!lb, lb ? lb.getAttribute('title') : 'no label button');
  let selected = false, audition = false, setActive = false;
  if (lb) {
    lb.scrollIntoView({ block: 'center' });
    lb.click();
    await sleep(800);
    const sel = $$('.ml-cp.selected')[0];
    const selTitle = sel ? ((sel.querySelector('.ml-cp-label-btn') || {}).getAttribute ? sel.querySelector('.ml-cp-label-btn').getAttribute('title') || '' : '') : '';
    selected = !!sel && /qa_ui_imported/.test(selTitle + ' ' + norm(sel.innerText));
    add('imported model checkpoint selected (已选)', selected, selTitle || (sel ? norm(sel.innerText).slice(0, 80) : 'nothing selected'));
    const pb = $$('button').find((b) => visible(b) && /^试听 qa_ui_imported/.test(b.getAttribute('aria-label') || ''));
    if (pb) {
      pb.click();
      audition = !!(await waitFor(() => !!$$('button').find((x) => visible(x) && /^(暂停|加载中) qa_ui_imported/.test(x.getAttribute('aria-label') || '')), 6000));
      const sb = $$('button').find((x) => visible(x) && /^暂停 qa_ui_imported/.test(x.getAttribute('aria-label') || ''));
      if (sb) sb.click();
      await sleep(400);
    }
    add('imported checkpoint audition starts (试听 -> 暂停/加载中)', audition, '');
    // 设为当前 on this row -> persisted active checkpoint
    const cpEl = $$('.ml-cp').find((el) => norm(el.innerText).includes('imported_voice') || (el.querySelector('.ml-cp-label-btn') || {}).getAttribute && (el.querySelector('.ml-cp-label-btn').getAttribute('title') || '').includes('qa_ui_imported'));
    const expectedCk = m ? (m.checkpoints[0] || {}) : {};
    let setBtn = cpEl ? $$('button', cpEl).find((b) => /设为当前/.test(norm(b.innerText)) && !b.disabled) : null;
    if (setBtn) {
      setBtn.click();
      setActive = !!(await waitFor(async () => { const st = await api.get_state(); const mm = st.models.find((x) => x.id === 'qa_ui_imported'); return mm && mm.active_checkpoint_id === expectedCk.id; }, 8000));
    } else {
      // already active: treat as satisfied if state already points at the imported checkpoint
      setActive = !!(m && m.active_checkpoint_id === expectedCk.id);
    }
    add('imported model checkpoint can be set active (设为当前 persisted)', setActive, 'ck=' + (expectedCk.id || '?'));
    await sleep(700);
    await shot('18-import-model-result');
    add('screenshot 18-import-model-result.png (voice page, imported model selected)', true);
  }
  add('no renderer JS errors during voice import verification', errors.length === 0, JSON.stringify(errors.slice(0, 6)));
  return { checks, errors, shots, shot: shots[0] || null, shots_expected: ['18-import-model-result.png'],
    artifacts: { model_id: 'qa_ui_imported', selected, audition, setActive } };
})()
