// Bounded page-stability evaluation. Returns evidence about what made it wait,
// so the scanner can mark incomplete sampling as "unknown" instead of "stable".
async ({budget, minimum, mode = 'legacy', quietMs = 500, phase = 'initial'}) => {
  const started = performance.now();
  let changed = started, previous = '', stable = false;
  let fontsStatus = document.fonts && document.fonts.status;
  // Preserve the former observation floor for script-driven pages. Script-free
  // pages can exit early only when every independent readiness gate agrees.
  const scripted = !!document.querySelector('script,[onload],[onerror]');
  const effectiveMinimum = mode === 'adaptive' && scripted && phase === 'initial' ? Math.max(1500, minimum) : minimum;
  let network = {pending:0, quietForMs:0}, sampledElements = 0;
  const observer = new MutationObserver(() => { changed = performance.now(); });
  observer.observe(document.documentElement, {subtree:true, childList:true, attributes:true, characterData:true});
  const visibleElements = () => [...document.querySelectorAll('body *')].slice(0, 3000).filter(el => {
    const r = el.getBoundingClientRect();
    return r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
  });
  try {
    while (performance.now() - started < budget) {
      const now = performance.now();
      const visible = visibleElements();
      sampledElements = visible.length;
      network = typeof window.__codepilotNetworkState === 'function'
        ? await window.__codepilotNetworkState() : {pending:null, quietForMs:null};
      const geometry = JSON.stringify([document.documentElement.scrollHeight,
        document.documentElement.scrollWidth, visible.map(el => {
          const r = el.getBoundingClientRect();
          return [r.x, r.y, r.width, r.height].map(Math.round);
        })]);
      if (geometry !== previous) { previous = geometry; changed = now; }
      // "complete" is true for failed images too, so a zero naturalWidth must block readiness.
      const brokenImages = visible.filter(el => el.tagName === 'IMG' && !(el.complete && el.naturalWidth > 0)).length;
      const running = document.getAnimations().filter(a => a.playState === 'running');
      const finiteRunning = running.some(a => Number.isFinite(a.effect?.getComputedTiming().endTime));
      fontsStatus = document.fonts && document.fonts.status;
      const networkReady = mode === 'legacy' || (network.pending === 0 && network.quietForMs >= quietMs);
      if (now - started >= effectiveMinimum && now - changed >= quietMs && document.readyState === 'complete'
          && (!document.fonts || fontsStatus === 'loaded') && brokenImages === 0 && !finiteRunning && networkReady) {
        stable = true;
        break;
      }
      await new Promise(resolve => setTimeout(resolve, 100));
    }
  } finally { observer.disconnect(); }
  // Finish finite animations before measuring; pause infinite animations at their
  // current frame and report them, so callers can downgrade confidence.
  let settled = 0;
  const frozen = [];
  for (const animation of document.getAnimations()) {
    try {
      if (Number.isFinite(animation.effect?.getComputedTiming().endTime)) {
        animation.finish();
        settled++;
      } else {
        animation.pause();
        frozen.push(animation.animationName || animation.id || 'animation');
      }
    } catch (_) { /* Detached effects cannot be settled. */ }
  }
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  return {
    stable,
    mode, minimumMs:effectiveMinimum, quietMs, network,
    completionReason:stable ? (performance.now() - started < 1500 ? 'evidence-early-exit' : 'evidence-stable') : 'budget-exhausted',
    budgetExhausted:!stable, scripted, sampledElements,
    geometryCoverageTruncated:document.querySelectorAll('body *').length > 3000,
    waitedMs: Math.round(performance.now() - started),
    settledAnimations: settled,
    frozenAnimations: frozen.length,
    infiniteAnimations: frozen.slice(0, 5),
    reasons: {
      readyState: document.readyState,
      fonts: fontsStatus,
      viewportImagesReady: visibleElements().filter(el => el.tagName === 'IMG').every(el => el.complete && el.naturalWidth > 0)
    }
  };
}
