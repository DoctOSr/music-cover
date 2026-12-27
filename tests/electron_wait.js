// Wait helper for desktop/lock modes: keep the window alive for a while, then report state.
(async () => {
  await new Promise((r) => setTimeout(r, __WAIT_MS__));
  return {
    title: document.title,
    hash: location.hash,
    hasBridge: !!(window.musicCover && window.musicCover.api),
    visibleText: (document.body.innerText || '').slice(0, 120),
  };
})()
