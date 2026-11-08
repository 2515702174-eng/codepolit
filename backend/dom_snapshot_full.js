// Executed in the isolated inspected page. Geometry is evidence, not a visual verdict.
// Phase A: richer evidence (identity, visibility context, occlusion details, viewport meta)
// while keeping every field consumed by rules.py backward compatible.
() => {
  const started = performance.now();
  // innerWidth may expand on touch emulation; clientWidth is the layout viewport width.
  const innerWidth = window.innerWidth;
  const clientWidth = document.documentElement.clientWidth;
  const innerHeight = document.documentElement.clientHeight;
  const scrollY0 = window.scrollY;
  const viewportMetaEl = document.querySelector('meta[name=viewport]');
  const visibleRectOf = el => {
    const r = el.getBoundingClientRect();
    let left=Math.max(0,r.left), right=Math.min(clientWidth,r.right), top=Math.max(0,r.top), bottom=Math.min(innerHeight,r.bottom);
    for (let p=el.parentElement; p && p !== document.scrollingElement; p=p.parentElement) {
      const s=getComputedStyle(p), pr=p.getBoundingClientRect();
      if (['auto','scroll','hidden','clip'].includes(s.overflowX)) {
        left=Math.max(left,pr.left+p.clientLeft); right=Math.min(right,pr.left+p.clientLeft+p.clientWidth);
      }
      if (['auto','scroll','hidden','clip'].includes(s.overflowY)) {
        top=Math.max(top,pr.top+p.clientTop); bottom=Math.min(bottom,pr.top+p.clientTop+p.clientHeight);
      }
    }
    return {left,right,top,bottom,width:Math.max(0,right-left),height:Math.max(0,bottom-top)};
  };
  const selector = el => {
    if (el.id && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1) return '#' + CSS.escape(el.id);
    const parts = [];
    while (el && el.nodeType === 1 && parts.length < 12) {
      const tag = el.tagName.toLowerCase();
      const peers = el.parentElement ? [...el.parentElement.children].filter(x => x.tagName === el.tagName) : [el];
      parts.unshift(tag + (peers.length > 1 ? ':nth-of-type(' + (peers.indexOf(el) + 1) + ')' : ''));
      el = el.parentElement;
    }
    return parts.join(' > ');
  };
  const rectOf = el => {
    const r = el.getBoundingClientRect();
    return {left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height};
  };
  const scrollContainerOf = el => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const ps = getComputedStyle(p);
      if (['auto', 'scroll', 'hidden', 'clip'].includes(ps.overflowX) || ['auto', 'scroll', 'hidden', 'clip'].includes(ps.overflowY)) {
        return p;
      }
    }
    return null;
  };
  const viewportIntersection = r => {
    const w = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
    const h = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
    const area = r.width * r.height;
    return area > 0 ? (w * h) / area : 0;
  };
  const all = [...document.querySelectorAll('body *')];
  const nodes = [];
  let brokenImages = 0, images = 0;
  const aesthetic = {cards:0, pills:0, gradients:0, shadows:0, uppercaseLabels:0, repeatedGroups:0, centeredHeadings:0,
    headings:0, eyebrowHeadings:0, accentedHeadings:0, patternExamples:[]};
  const deepStarted = performance.now();
  let deepSampleCount = 0;
  for (const el of all.slice(0, 3000)) {
    if (['SCRIPT', 'STYLE', 'LINK', 'META', 'NOSCRIPT', 'PATH'].includes(el.tagName)) continue;
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    deepSampleCount++;
    if (!el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) continue;
    if (s.display === 'none' || s.visibility !== 'visible' || Number(s.opacity) < 0.1 || r.width < 2 || r.height < 2) continue;
    const ariaHidden = el.closest('[hidden],[inert],[aria-hidden="true"]') !== null;
    const visibleRect = visibleRectOf(el);
    const within = visibleRect.width > 1 && visibleRect.height > 1;
    if (within) {
      const radius = parseFloat(s.borderTopLeftRadius) || 0;
      const text = (el.innerText || '').trim();
      const surface = s.backgroundColor !== 'rgba(0, 0, 0, 0)' || (s.backgroundImage !== 'none' && s.backgroundImage.includes('gradient('));
      const framed = surface && (s.borderTopWidth !== '0px' || s.boxShadow !== 'none');
      if (['DIV','SECTION','ARTICLE','LI'].includes(el.tagName) && r.width > 160 && r.height > 72 && radius >= 12 && framed) aesthetic.cards++;
      if (r.height <= 52 && radius >= Math.min(999, r.height * .45) && (el.matches('button,a,[role=button]') || text.length < 32)) aesthetic.pills++;
      if (s.backgroundImage.includes('gradient(')) aesthetic.gradients++;
      if (s.boxShadow !== 'none' && r.width > 80 && r.height > 40) aesthetic.shadows++;
      if (text && text.length < 40 && s.textTransform === 'uppercase' && parseFloat(s.letterSpacing) >= 1) aesthetic.uppercaseLabels++;
      if (el.matches('h1,h2,h3') && s.textAlign === 'center') aesthetic.centeredHeadings++;
      // Measure repeated treatments, never infer author or intent. Only main-content
      // headings count; menus, tables and repeated list entries are normal UI.
      if (el.matches('h1,h2,h3') && !ariaHidden &&
          !el.closest('nav,header,footer,aside,table,ul,ol,[role=navigation],[role=menu],[role=list],[role=grid]')) {
        aesthetic.headings++;
        const previous = el.previousElementSibling;
        let eyebrow = false;
        if (previous && previous.children.length === 0 && previous.matches('p,span,div,small') &&
            !previous.closest('[hidden],[inert],[aria-hidden="true"]') &&
            previous.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) {
          const label = (previous.innerText || '').trim();
          const ps = getComputedStyle(previous), pr = previous.getBoundingClientRect();
          const gap = r.top - pr.bottom;
          eyebrow = label.length >= 2 && label.length <= 32 && pr.width > 1 && pr.height > 1 &&
            gap >= -2 && gap <= 32 && parseFloat(ps.fontSize) <= parseFloat(s.fontSize) * .75;
        }
        // Only a single plain inline fragment with an actual style contrast:
        // semantic markup with identical styling is not a visual accent.
        const fragments = [...el.children];
        const fragment = fragments.length === 1 ? fragments[0] : null;
        let accented = false;
        if (fragment && fragment.children.length === 0 && fragment.matches('span,em,strong,b,i')) {
          const part = (fragment.innerText || '').trim();
          const fs = getComputedStyle(fragment);
          const share = part.length / Math.max(1, text.length);
          accented = part.length > 0 && share >= .1 && share <= .5 &&
            (fs.color !== s.color || fs.fontStyle !== s.fontStyle || fs.fontWeight !== s.fontWeight);
        }
        if (eyebrow) aesthetic.eyebrowHeadings++;
        if (accented) aesthetic.accentedHeadings++;
        if ((eyebrow || accented) && aesthetic.patternExamples.length < 6)
          aesthetic.patternExamples.push({selector:selector(el), text:text.slice(0,120), eyebrow, accented});
      }
      if (el.children.length >= 3) {
        const sig = [...el.children].map(x => x.tagName + ':' + x.className).filter(Boolean);
        if (sig.length >= 3 && new Set(sig).size === 1) aesthetic.repeatedGroups++;
      }
    }
    if (el.tagName === 'IMG') {
      images++;
      if (!(el.complete && el.naturalWidth > 0)) brokenImages++;
    }

    // Occlusion sampling. Points stay at the real element positions; off-screen
    // parts are not clamped to the viewport edge (they simply are not sampled).
    let covered = null;
    let hitPoints = null;
    const important = el.matches('a[href],button,input,select,textarea,h1,h2,[role=button]');
    if (within && important && s.pointerEvents !== 'none') {
      const {left:cl,right:cr,top:ct,bottom:cb} = visibleRect;
      const points = [[.5,.25],[.25,.5],[.75,.5],[.5,.75],[.5,.5]].map(([x, y]) => [
        cl + (cr - cl) * x,
        ct + (cb - ct) * y,
        true
      ]);
      const hits = points.map(([x, y]) => {
        const top = document.elementFromPoint(x, y);
        return top ? {x, y, el: top} : {x, y, el: null};
      });
      if (hits.every(h => h.el && h.el !== el && !el.contains(h.el) && !h.el.contains(el))) {
        const cover = hits[0].el;
        const associatedLabel = cover.tagName === 'LABEL' && el.id && cover.htmlFor === el.id;
        if (!associatedLabel && hits.every(h => h.el === cover || cover.contains(h.el))) covered = selector(cover);
      }
      let seen = new Map();
      hitPoints = hits.map(h => {
        if (!h.el) return {x: Math.round(h.x), y: Math.round(h.y), hit: null, rect: null};
        if (!seen.has(h.el)) seen.set(h.el, selector(h.el));
        return {x: Math.round(h.x), y: Math.round(h.y), hit: seen.get(h.el), rect: rectOf(h.el)};
      });
    }

    // Distinct from "clipped": a clipping/scroll ancestor chain is recorded even
    // when the element itself currently fits, so later rules can reason about it.
    let clipped = false;
    let clippingAncestor = null;
    let scrollContainer = null;
    for (let parent = el.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
      const ps = getComputedStyle(parent), pr = parent.getBoundingClientRect();
      const scrollable = ['auto', 'scroll', 'hidden', 'clip'].includes(ps.overflowX);
      if (scrollable && !clippingAncestor) {
        scrollContainer = scrollContainer || {selector: selector(parent), rect: rectOf(parent), overflowX: ps.overflowX};
      }
      if (['hidden','clip','auto','scroll'].includes(ps.overflowX) && (r.right > pr.right+2 || r.left < pr.left-2)) {
        clipped = true;
        if (!clippingAncestor) clippingAncestor = {selector: selector(parent), rect: rectOf(parent), overflowX: ps.overflowX};
      }
    }
    const ancestors = [];
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) ancestors.push(selector(p));
    const text = (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 100);
    const parentRect = el.parentElement ? rectOf(el.parentElement) : null;
    const parentStyle = el.parentElement ? getComputedStyle(el.parentElement) : null;
    const rawText = (el.innerText || '').trim();
    const longestToken = rawText.split(/\s+/).reduce((best, token) => token.length > best.length ? token : best, '').slice(0, 160);
    const isInteractive = el.matches('a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link],[tabindex]:not([tabindex="-1"])');
    const media = el.matches('img,svg') ? {
      kind: el.tagName.toLowerCase(), complete: el.tagName === 'IMG' ? el.complete : true,
      naturalWidth: el.tagName === 'IMG' ? el.naturalWidth : null,
      naturalHeight: el.tagName === 'IMG' ? el.naturalHeight : null,
      src: el.tagName === 'IMG' ? (el.currentSrc || el.src || '') : null
    } : null;
    let contentX=r.x+window.scrollX, contentY=r.y+scrollY0;
    for (let p=el.parentElement; p && p !== document.scrollingElement; p=p.parentElement) {
      contentX+=p.scrollLeft; contentY+=p.scrollTop;
    }
    nodes.push({
      selector: selector(el), ancestors, stableId: el.id || null, tag: el.tagName.toLowerCase(),
      text,
      role: el.getAttribute('role') || null,
      ariaName: el.getAttribute('aria-label') || el.getAttribute('alt') || el.getAttribute('title') || null,
      rect: {x:r.x, y:r.y+scrollY0, width:r.width, height:r.height, left:r.left, right:r.right, top:r.top, bottom:r.bottom},
      visibleRect, contentRect:{x:contentX,y:contentY,left:contentX,right:contentX+r.width,width:r.width,height:r.height},
      position: s.position, zIndex: Number.isFinite(parseFloat(s.zIndex)) ? parseFloat(s.zIndex) : null,
      transform: s.transform !== 'none' ? s.transform : null,
      overflowX: s.overflowX, overflowY: s.overflowY,
      clientWidth: el.clientWidth, scrollWidth: el.scrollWidth,
      clientHeight: el.clientHeight, scrollHeight: el.scrollHeight,
      whiteSpace: s.whiteSpace, textOverflow: s.textOverflow,
      lineClamp: s.webkitLineClamp || s.getPropertyValue('-webkit-line-clamp') || 'none',
      lineHeight: s.lineHeight, boxSizing: s.boxSizing,
      paddingX: (parseFloat(s.paddingLeft)||0) + (parseFloat(s.paddingRight)||0),
      borderX: (parseFloat(s.borderLeftWidth)||0) + (parseFloat(s.borderRightWidth)||0),
      parentRect, parentOverflowX: parentStyle ? parentStyle.overflowX : null,
      hasText: rawText.length > 0 && el.children.length === 0,
      textLength: rawText.length, longestTokenLength: longestToken.length,
      isInteractive, media, isTable: el.tagName === 'TABLE',
      inViewport: within, visibleAreaRatio: within ? (visibleRect.width*visibleRect.height)/(r.width*r.height) : 0,
      important, coveredBy: covered, occlusionPoints: hitPoints,
      clipped, clippingAncestor, scrollContainer,
      ariaHidden,
      fontSize: parseFloat(s.fontSize)
    });
  }
  // The root scroller defines page overflow. A body's or an internal container's
  // overflowing children do not necessarily enlarge the page scroll range.
  const docWidth = (document.scrollingElement || document.documentElement).scrollWidth;
  const docHeight = Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0);
  const visual = window.visualViewport;
  return {
    url: location.href, title: document.title,
    width: clientWidth, innerWidth, clientWidth, height: innerHeight,
    rootScrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body ? document.body.scrollWidth : 0,
    scrollX: window.scrollX, scrollY: scrollY0,
    rootScrollTop: document.documentElement.scrollTop,
    bodyScrollTop: document.body ? document.body.scrollTop : 0,
    visualViewport: visual ? {width: visual.width, height: visual.height, scale: visual.scale, pageTop: visual.pageTop} : null,
    dpr: window.devicePixelRatio,
    ua: navigator.userAgent,
    viewportMeta: viewportMetaEl ? viewportMetaEl.getAttribute('content') : null,
    aesthetic, brokenImages, images,
    layoutShift: window.__codepilotLayoutShift || {score:0,sources:[]},
    documentWidth: docWidth, documentHeight: docHeight,
    totalElements: all.length, truncated: all.length > 3000, nodes,
    sampling:{mode:'full', totalElements:all.length, deepSampleCount,
      deepSampleRatio:all.length ? deepSampleCount/all.length : 0,
      deepCssMs:performance.now()-deepStarted, totalMs:performance.now()-started,
      coverageStatus:all.length > 3000 ? 'insufficient-deep-sampling-limit' : 'full'}
  };
}
