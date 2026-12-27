// Minimal probe used by the single-instance lock test (second instance should be rejected before this runs).
(async () => {
  const api = window.musicCover && window.musicCover.api;
  let projects = null, err = null;
  try { const st = await api.get_state(); projects = st.projects.length; } catch (e) { err = String(e && e.message || e); }
  return { hasBridge: !!api, title: document.title, hash: location.hash, projects, err };
})()
