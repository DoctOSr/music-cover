// Visible-window desktop capture helper: keep window open, report window/screen bounds for cropping.
(async () => {
  await new Promise((r) => setTimeout(r, __WAIT_MS__));
  let info = null;
  try { if (window.__musicCoverQA && typeof window.__musicCoverQA.info === 'function') info = await window.__musicCoverQA.info(); } catch (_) {}
  return {
    title: document.title, hash: location.hash,
    hasBridge: !!(window.musicCover && window.musicCover.api),
    info,
    screen: { w: screen.width, h: screen.height, dpr: window.devicePixelRatio },
  };
})()
