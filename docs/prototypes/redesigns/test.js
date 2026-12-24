// Walks every design at every size, and while its corner is dragged, and prints what it finds:  node test.js [out.json]
// It is a script, not a person: it finds hidden lines, clipped or small controls, words broken in two, weak contrast, lost keyboard focus
// and the fewest steps to each task. It cannot tell whether someone understands a design.
const {chromium} = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const out = {}, errs = [], open = [];
  async function start() {                    // a browser of its own for each worker: they need the keyboard focus
  const b = await chromium.launch(), p = await b.newPage({viewport:{width:1300,height:2400}}); open.push(b);
  p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.join(__dirname, 'index.html'));
  await p.addScriptTag({content: `
    const nap = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 0))));
    const F = () => frame.getBoundingClientRect();
    function box(el) { let r = el.getBoundingClientRect(), x0=r.left,y0=r.top,x1=r.right,y1=r.bottom, scroll=false;
      for (let e = el.parentElement; e && e !== frame.parentElement; e = e.parentElement) { const o = getComputedStyle(e); if (o.overflowY !== 'visible' || o.overflowX !== 'visible') { const q = e.getBoundingClientRect(); const cut = r.top < q.top-1 || r.bottom > q.bottom+1 || r.left < q.left-1 || r.right > q.right+1; if (cut && /auto|scroll/.test(o.overflowY+o.overflowX)) scroll = true; x0=Math.max(x0,q.left);y0=Math.max(y0,q.top);x1=Math.min(x1,q.right);y1=Math.min(y1,q.bottom); } }
      const a = Math.max(0,x1-x0)*Math.max(0,y1-y0), A = r.width*r.height; return {part: A ? a/A : 0, scroll, w:r.width, h:r.height, x0,y0,x1,y1}; }
    const seenAt = el => { const r = box(el); if (r.part < .95) return false; const t = document.elementFromPoint((r.x0+r.x1)/2, (r.y0+r.y1)/2); return !!t && (el.contains(t) || t.contains(el)); };
    const cv = document.createElement('canvas').getContext('2d', {willReadFrequently:true});
    const rgba = c => { cv.clearRect(0,0,1,1); cv.fillStyle = c; cv.fillRect(0,0,1,1); const d = cv.getImageData(0,0,1,1).data; return [d[0],d[1],d[2],d[3]/255]; };
    const lum = c => { const f = c.map(v => { v/=255; return v<=.04045?v/12.92:((v+.055)/1.055)**2.4; }); return .2126*f[0]+.7152*f[1]+.0722*f[2]; };
    function back(el) { const st = []; for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.backgroundImage !== 'none') return null; const c = rgba(s.backgroundColor); if (c[3] > 0) st.push(c); if (c[3] > .99) break; } let o = [255,255,255]; for (const c of st.reverse()) o = o.map((v,i) => v*(1-c[3])+c[i]*c[3]); return o; }
    function look() {
      const btn = [...win.querySelectorAll('button,input')].filter(e => !e.closest('.game') && e.getClientRects().length), r = {};
      const now = esc(tr(latest())), hit = [...win.querySelectorAll('.big,.cur,.sent,.lt b,.blob b,.bx.t,.v')].filter(e => e.textContent.includes(tr(latest())));
      r.newest = hit.some(seenAt); r.glosses = [...win.querySelectorAll('.gl')].some(seenAt);
      r.lines = [...new Set([...win.querySelectorAll('.big,.old,.cur,.lt b,.blob b,.bx.t,.v')].filter(seenAt).map(e => e.textContent.trim()).filter(t => LINES.some((L,i) => t.includes(tr(i)))))].length;
      r.cut = btn.filter(e => { const q = box(e); return (q.part < .95 && !q.scroll) || (e.tagName === 'BUTTON' && e.scrollWidth > e.clientWidth + 1); }).map(e => (e.textContent||e.ariaLabel||'').trim().slice(0,24));
      r.little = btn.filter(e => e.type !== 'range' && (e.offsetWidth < 24 || e.offsetHeight < 24)).map(e => e.textContent.trim().slice(0,24)+' '+e.offsetWidth+'x'+e.offsetHeight);
      r.weak = []; for (const e of win.querySelectorAll('*')) { if (e.closest('.game,.hx,.th,svg') || e.closest(':disabled') || ![...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) || !e.getClientRects().length) continue; const g = back(e); if (!g) continue; const f = rgba(getComputedStyle(e).color), k = [f[0],f[1],f[2]], a = lum(k), z = lum(g), c = (Math.max(a,z)+.05)/(Math.min(a,z)+.05), s = getComputedStyle(e), big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && s.fontWeight >= 700); if (c < (big?3:4.5)) r.weak.push(e.textContent.trim().slice(0,20)+' '+c.toFixed(2)); }
      r.split = []; const tw = document.createTreeWalker(win, 4), rg = document.createRange();
      for (let n; n = tw.nextNode();) { if (n.parentElement.closest('.game') || !n.parentElement.getClientRects().length) continue; for (const m of n.data.matchAll(/[A-Za-zÀ-ÿ]{3,}/g)) { rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length); if (new Set([...rg.getClientRects()].map(q => Math.round(q.top))).size > 1) r.split.push(m[0]); } }
      r.noname = btn.filter(e => !(e.textContent.trim() || e.ariaLabel || e.labels?.length)).length; return r; }
    const tag = e => e.dataset.nav ? '[data-nav="'+e.dataset.nav+'"][data-v="'+e.dataset.v+'"]' : '[data-a="'+e.dataset.a+'"]'+(e.dataset.v!=null?'[data-v="'+CSS.escape(e.dataset.v)+'"]':'');
    async function press(sel) { const m = [...win.querySelectorAll(sel)], e = m.find(seenAt) || m.find(x => x.getClientRects().length); if (!e || !e.getClientRects().length) return null; let n = 1; if (!seenAt(e)) { if (!box(e).scroll) return null; e.scrollIntoView({block:'center'}); n = 2; if (!seenAt(e)) return null; } e.click(); if (sel.includes('expand')) { await nap(); await nap(); } return n; }
    const GOAL = {size:'size', fix:'edit', undo:'undo', hide:'boxes', show:'boxes', quality:'quality', stop:'stop', start:'stop'};
    async function steps(id, sz, task) {
      const reset = async path => { choose(id); setSize(sz); await nap(); if (task === 'undo') change('size', 110, 'Bigger.'); if (task === 'show') S.boxes = false; if (task === 'start') S.stopped = true; done = {}; draw(); let n = 0; for (const s of path) { const k = await press(s); if (k == null) return null; n += k; } return n; };
      let level = [[]], best = null, tried = new Set();
      for (let d = 0; d < 4 && level.length; d++) { const nextL = [];
        for (const path of level) { let base = await reset(path); if (base == null) continue;
          const all = [...win.querySelectorAll('button')].filter(e => e.dataset.a || e.dataset.nav);
          const cand = [...new Set(all.filter(e => e.dataset.a === GOAL[task] && !(e.disabled)).map(tag))];
          for (const s of cand) { base = await reset(path); let n = await press(s); if (n == null) continue; if (task === 'fix') { const f = win.querySelector('#fix'); if (!f) continue; f.value = 'My words'; const m = await press('[data-a="save"]'); if (m == null) continue; n += m; } if (done[task]) best = Math.min(best ?? 99, base + n); }
          await reset(path); for (const e of win.querySelectorAll('button')) { const a = e.dataset; if (a.nav || a.a === 'expand' || (a.a === 'sel' && +a.v === latest())) { const s = tag(e); const key = path.at(-1)+s; if (!tried.has(key) && !path.includes(s)) { tried.add(key); nextL.push([...path, s]); } } } }
        if (best != null) break; level = nextL; }
      return best; }
  `});
  return p; }
  const pages = await Promise.all(Array.from({length: Math.max(1, Math.min(4, require('os').cpus().length))}, start)), p0 = pages[0];
  const ids = await p0.evaluate(() => D.map(d => d.id)), todo = [...ids];
  await Promise.all(pages.map(async p => { for (let id; id = todo.shift();) { out[id] = {};
    for (const sz of ['wide','side','min','strip','tiny']) for (const th of ['light','dark']) {
      const pages = await p.evaluate(async ([id,sz,th]) => { choose(id); setSize(sz); S.theme = th; await nap(); draw(); await nap(); const res = {rest: look(), weak: [], little: [], cut: [], split: []};
        const seen = r => { res.weak.push(...r.weak); res.little.push(...r.little); res.cut.push(...r.cut); res.split.push(...r.split); }; seen(res.rest);
        const navs = [...win.querySelectorAll('[data-nav]')].map(tag); for (const n of navs) { choose(id); S.theme = th; draw(); win.querySelector(n)?.click(); seen(look()); for (const n2 of [...win.querySelectorAll('[data-nav]')].map(tag).filter(x => !navs.includes(x))) { choose(id); S.theme = th; draw(); win.querySelector(n)?.click(); win.querySelector(n2)?.click(); seen(look()); } }     // every panel
        choose(id); S.theme = th; S.edit = latest(); draw(); seen(look()); choose(id); S.theme = th; S.picked = false; draw(); seen(look());                                      // correcting; first start
        for (const k of ['weak','little','cut','split']) res[k] = [...new Set(res[k])]; S.theme = 'light'; return res; }, [id,sz,th]);
      out[id][sz+'-'+th] = pages; }
    out[id].steps = {}; for (const sz of ['side','min','strip']) { out[id].steps[sz] = {}; for (const t of ['size','fix','undo','hide','show','quality','stop','start']) out[id].steps[sz][t] = await p.evaluate(a => steps(...a), [id,sz,t]); }
    out[id].longer = await p.evaluate(async id => { const r = {}; for (const sz of ['side','min']) { choose(id); setSize(sz); await nap(); draw(); for (const e of win.querySelectorAll('button span,button strong,.st span,.l')) if (!e.closest('.game,.lt,.blob') && !e.children.length && e.textContent.trim()) e.textContent += 'm'.repeat(Math.ceil(e.textContent.trim().length*.4)); r[sz] = look().cut; } return r; }, id);
    // dragging the corner: sizes between the five named ones
    out[id].drag = await p.evaluate(async id => { const bad = []; choose(id); setSize('side'); await nap();
      for (const w of [300,320,340,360,380,420,480,560,640,720,800,860,900,1000,1200]) for (const h of [60,76,90,110,150,200,220,260,320,420,520,600,800]) { if (w < 340 && h >= 220) continue;      // (smaller than the app's window can be)
        frame.style.width = w+'px'; frame.style.height = h+'px'; await nap(); await nap(); const r = look(), n = w+'x'+h; if (!r.newest && !r.glosses) bad.push(n+' no line'); if (r.cut.length) bad.push(n+' cut: '+r.cut.join(',')); if (r.split.length) bad.push(n+' split: '+r.split.join(',')); }
      return bad; }, id);
    // keyboard: Tab reaches every control, and Enter on Auto and Boxes keeps the focus in the window
    out[id].keys = {}; for (const sz of ['side','min']) { await p.evaluate(async ([id,sz]) => { choose(id); setSize(sz); await nap(); document.querySelector('#first').focus(); }, [id,sz]);
      const want = await p.evaluate(() => win.querySelectorAll('button:not(:disabled),input').length); let got = 0, lost = []; for (let i = 0; i < want + 3; i++) { await p.keyboard.press('Tab'); if (await p.evaluate(() => win.contains(document.activeElement) && document.activeElement !== win)) got++; }
      for (const a of ['auto','boxes']) { const ok = await p.evaluate(a => { const e = win.querySelector(`[data-a="${a}"]`); e?.focus(); return !!e; }, a); if (ok) { await p.keyboard.press('Enter'); if (!await p.evaluate(() => win.contains(document.activeElement))) lost.push(a); } }
      out[id].keys[sz] = {want, got, lost}; } } }));
  // the page itself at a phone's width
  for (const w of [360, 720]) { await p0.setViewportSize({width:w,height:900}); const o = await p0.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (o > 0) errs.push(`page ${w}px wide scrolls sideways by ${o}`); }
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
  for (const id of ids) { const o = out[id], all = Object.entries(o).filter(([k]) => /-(light|dark)$/.test(k)), u = k => [...new Set(all.flatMap(([n,r]) => r[k].map(x => n.replace(/-light$/,'')+': '+x)))];
    console.log(`\n${id}  lines ${['wide','side','min','strip','tiny'].map(s => o[s+'-light'].rest.lines).join('/')}  newest ${['wide','side','min','strip','tiny'].map(s => o[s+'-light'].rest.newest?'y':'N').join('')}`);
    for (const s in o.steps) { const v = Object.values(o.steps[s]); console.log('  steps', s, JSON.stringify(o.steps[s]), 'sum', v.includes(null) ? 'n/a' : v.reduce((a,b)=>a+b)); }
    for (const k of ['cut','split','little','weak']) if (u(k).length) console.log('  '+k, u(k).slice(0,14).join(' | '));
    if (o.longer.side.length || o.longer.min.length) console.log('  longer labels', JSON.stringify(o.longer)); for (const s in o.keys) if (o.keys[s].got < o.keys[s].want || o.keys[s].lost.length) console.log('  keys', s, JSON.stringify(o.keys[s])); }
  for (const id of ids) if (out[id].drag.length) console.log('drag', id, out[id].drag.length, out[id].drag.slice(0,12).join(' | '));
  console.log('\nerrors', errs); await Promise.all(open.map(b => b.close()));
})();
