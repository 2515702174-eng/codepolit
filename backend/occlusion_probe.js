// Read-only corroboration. Repeated point hits cannot establish layout intent.
async ({selectors, frames = 3}) => {
  const results = {};
  const tokens = new WeakMap(); let nextToken = 1;
  const tokenOf = node => {
    if (!node) return null;
    if (!tokens.has(node)) tokens.set(node,nextToken++);
    return tokens.get(node);
  };
  for (const selector of selectors) results[selector] = {frames:[], reliability:'suspected'};
  for (let frame=0; frame<frames; frame++) {
    if (frame) await new Promise(resolve => setTimeout(resolve, 80));
    await new Promise(resolve => requestAnimationFrame(resolve));
    for (const selector of selectors) {
      const el=document.querySelector(selector);
      if (!el || !el.isConnected) {
        results[selector].frames.push({available:false, reason:'target-detached'}); continue;
      }
      const r=el.getBoundingClientRect();
      let left=Math.max(0,r.left), right=Math.min(document.documentElement.clientWidth,r.right);
      let top=Math.max(0,r.top), bottom=Math.min(document.documentElement.clientHeight,r.bottom);
      for (let p=el.parentElement; p && p !== document.scrollingElement; p=p.parentElement) {
        const ps=getComputedStyle(p), pr=p.getBoundingClientRect();
        if (['auto','scroll','hidden','clip'].includes(ps.overflowX)) {
          left=Math.max(left,pr.left+p.clientLeft); right=Math.min(right,pr.left+p.clientLeft+p.clientWidth);
        }
        if (['auto','scroll','hidden','clip'].includes(ps.overflowY)) {
          top=Math.max(top,pr.top+p.clientTop); bottom=Math.min(bottom,pr.top+p.clientTop+p.clientHeight);
        }
      }
      if (right-left<=1 || bottom-top<=1) {
        results[selector].frames.push({available:false,reason:'outside-visible-clip'}); continue;
      }
      const identity = node => node ? (node.id ? '#'+CSS.escape(node.id) : node.tagName.toLowerCase()) : null;
      const points=[[.5,.25],[.25,.5],[.75,.5],[.5,.75],[.5,.5]].map(([x,y]) => {
        const px=left+(right-left)*x, py=top+(bottom-top)*y, hit=document.elementFromPoint(px,py);
        const overlay=hit?.closest('dialog[open],[aria-modal="true"],[role="dialog"],[role="menu"]');
        return {x:px,y:py,hit:identity(hit), hitToken:tokenOf(hit), reachable:!!hit && (hit===el || el.contains(hit)),
          overlayContext:identity(overlay), overlayRole:overlay?.getAttribute('role') || null};
      });
      results[selector].frames.push({available:true, points, targetToken:tokenOf(el),
        targetPointerEvents:getComputedStyle(el).pointerEvents, disabled:!!el.disabled,
        inert:!!el.closest('[inert]'), rect:{left:r.left,top:r.top,width:r.width,height:r.height}});
    }
  }
  for (const result of Object.values(results)) {
    const available=result.frames.filter(f=>f.available);
    const signatures=available.map(f=>JSON.stringify([f.targetToken,f.points.map(p=>[p.hit,p.hitToken,p.reachable])]));
    result.consistentAcrossFrames=available.length===frames && new Set(signatures).size===1;
    result.allSamplePointsBlocked=available.length===frames && available.every(f=>f.points.every(p=>!p.reachable));
    result.overlayIntentNeedsReview=available.some(f=>f.points.some(p=>p.overlayContext));
    result.verdict=result.consistentAcrossFrames && result.allSamplePointsBlocked ? 'repeatable-occlusion-clue' : 'inconsistent-or-unavailable';
    result.limitations='Pointer hit testing is not keyboard or assistive-technology testing; overlay intent is unverified.';
  }
  return results;
}
