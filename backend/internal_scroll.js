// Only scroll the identified element. Restore discovery ancestors first so a
// scroller discovered near the top is still reachable after root bottom sampling.
async ({container, position = 'middle'}) => {
  const state = window.__codepilotScrollObservation;
  const el = state?.containers.get(container.containerId);
  const failure = reason => ({requestedScrollY:container.rootScrollY, actualScrollY:window.scrollY,
    scrollSucceeded:false, moved:false, coverageStatus:'insufficient', failureReason:reason,
    internalScrollContainers:[], sampleScope:{kind:'internal', containerId:container.containerId, target:container.target}});
  if (!el || !el.isConnected) return failure('container-detached');
  window.scrollTo(0, container.rootScrollY);
  for (const ancestor of container.ancestors || []) {
    const p = state.containers.get(ancestor.containerId);
    if (!p || !p.isConnected) return failure('scroll-ancestor-detached');
    p.scrollLeft = ancestor.x; p.scrollTop = ancestor.y;
  }
  const originalBehavior = el.style.getPropertyValue('scroll-behavior');
  const originalPriority = el.style.getPropertyPriority('scroll-behavior');
  const before = {x:el.scrollLeft, y:el.scrollTop};
  const maxX = Math.max(0, el.scrollWidth - el.clientWidth);
  const maxY = Math.max(0, el.scrollHeight - el.clientHeight);
  const fraction = position === 'start' ? 0 : position === 'end' ? 1 : .5;
  const xDirection = getComputedStyle(el).direction === 'rtl' ? -1 : 1;
  const x = container.horizontal ? xDirection * Math.round(maxX * fraction) : el.scrollLeft;
  const y = container.vertical ? Math.round(maxY * fraction) : el.scrollTop;
  try {
    el.style.setProperty('scroll-behavior', 'auto', 'important');
    el.scrollLeft = x; el.scrollTop = y;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  } finally {
    if (originalBehavior) el.style.setProperty('scroll-behavior', originalBehavior, originalPriority);
    else el.style.removeProperty('scroll-behavior');
  }
  const actual = {x:el.scrollLeft, y:el.scrollTop};
  const rootReached = Math.abs(window.scrollY - container.rootScrollY) <= 4;
  const reached = rootReached && Math.abs(actual.x-x) <= 4 && Math.abs(actual.y-y) <= 4;
  return {requestedScrollY:container.rootScrollY, actualScrollY:window.scrollY,
    documentHeight:(document.scrollingElement || document.documentElement).scrollHeight,
    documentWidth:(document.scrollingElement || document.documentElement).scrollWidth,
    mutationVersion:state.mutationVersion,
    scrollSucceeded:reached, moved:Math.abs(actual.x-before.x)>1 || Math.abs(actual.y-before.y)>1,
    coverageStatus:'insufficient', failureReason:reached ? null : 'internal-scroll-position-not-reached',
    internalScrollContainers:[], sampleScope:{kind:'internal', containerId:container.containerId,
      target:container.target, requested:{x,y}, actual, max:{x:maxX,y:maxY}, position,
      coverageStatus:reached ? 'sampled-position' : 'insufficient'}};
}
