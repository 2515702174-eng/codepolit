// Observe the root scroller after two frames. Do not modify nested containers.
async (requestedScrollY) => {
  if (!window.__codepilotScrollObservation) {
    const state = {mutationVersion:0, containers:new Map(), ids:new WeakMap(), nextId:1};
    new MutationObserver(() => state.mutationVersion++).observe(document.documentElement,
      {subtree:true, childList:true, attributes:true, characterData:true});
    window.__codepilotScrollObservation = state;
  }
  const before = window.scrollY;
  window.scrollTo(0, requestedScrollY);
  const root = document.scrollingElement || document.documentElement;
  root.scrollTop = requestedScrollY;
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const actualScrollY = window.scrollY;
  const maxScrollY = Math.max(0, root.scrollHeight - root.clientHeight);
  const containers = [];
  const state = window.__codepilotScrollObservation;
  const identify = el => {
    if (!state.ids.has(el)) {
      const id = 'C' + state.nextId++;
      state.ids.set(el, id); state.containers.set(id, el);
    }
    return state.ids.get(el);
  };
  for (const el of document.querySelectorAll('body *')) {
    if (el === root || (el.scrollHeight <= el.clientHeight + 2 && el.scrollWidth <= el.clientWidth + 2)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom <= 0 || r.top >= document.documentElement.clientHeight
        || r.right <= 0 || r.left >= document.documentElement.clientWidth
        || !el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) continue;
    const s = getComputedStyle(el);
    let visibleLeft=Math.max(0,r.left), visibleRight=Math.min(document.documentElement.clientWidth,r.right);
    let visibleTop=Math.max(0,r.top), visibleBottom=Math.min(document.documentElement.clientHeight,r.bottom);
    for (let p=el.parentElement; p && p !== root; p=p.parentElement) {
      const ps=getComputedStyle(p), pr=p.getBoundingClientRect();
      if (['auto','scroll','hidden','clip'].includes(ps.overflowX)) {
        visibleLeft=Math.max(visibleLeft,pr.left+p.clientLeft); visibleRight=Math.min(visibleRight,pr.left+p.clientLeft+p.clientWidth);
      }
      if (['auto','scroll','hidden','clip'].includes(ps.overflowY)) {
        visibleTop=Math.max(visibleTop,pr.top+p.clientTop); visibleBottom=Math.min(visibleBottom,pr.top+p.clientTop+p.clientHeight);
      }
    }
    if (visibleRight-visibleLeft <= 1 || visibleBottom-visibleTop <= 1) continue;
    const vertical = el.scrollHeight > el.clientHeight + 2 && ['auto', 'scroll'].includes(s.overflowY);
    const horizontal = el.scrollWidth > el.clientWidth + 2 && ['auto', 'scroll'].includes(s.overflowX);
    if (vertical || horizontal) {
      const ancestors = [];
      for (let p = el.parentElement; p && p !== root; p = p.parentElement) {
        if (p.scrollHeight > p.clientHeight + 2 || p.scrollWidth > p.clientWidth + 2)
          ancestors.unshift({containerId:identify(p), x:p.scrollLeft, y:p.scrollTop});
      }
      containers.push({containerId:identify(el), rootScrollY:window.scrollY, ancestors,
      target: el.id ? '#' + CSS.escape(el.id) : null, tag: el.tagName.toLowerCase(),
      rect: {left:r.left, top:r.top, width:r.width, height:r.height},
      scrollTop:el.scrollTop, scrollLeft:el.scrollLeft,
      clientHeight:el.clientHeight, scrollHeight:el.scrollHeight,
      clientWidth:el.clientWidth, scrollWidth:el.scrollWidth,
      vertical, horizontal, coverageStatus:'not-sampled'
      });
    }
  }
  const scrollSucceeded = Math.abs(actualScrollY - requestedScrollY) <= 4;
  const noScrollNeeded = maxScrollY <= 4;
  return {requestedScrollY, actualScrollY, maxScrollY, scrollSucceeded,
    documentHeight:root.scrollHeight, documentWidth:root.scrollWidth,
    mutationVersion:window.__codepilotScrollObservation.mutationVersion,
    moved:Math.abs(actualScrollY - before) > 1, noScrollNeeded,
    coverageStatus:(!scrollSucceeded && !noScrollNeeded) || containers.length ? 'insufficient' : 'sampled-position',
    failureReason:scrollSucceeded ? null : noScrollNeeded ? 'insufficient-root-scroll-height'
      : requestedScrollY > maxScrollY + 4 ? 'requested-position-outside-scroll-range'
      : 'root-scroll-not-reached-cause-undetermined',
    internalScrollContainers:containers};
}
