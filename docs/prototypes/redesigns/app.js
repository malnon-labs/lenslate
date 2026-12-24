// Runs the page: the chosen design, the window size, drawing, the tasks.
const $ = s => document.querySelector(s), win = $('#win'), frame = $('#frame'), key = 'lenslate-redesigns-1';
const SIZES = {wide:[1040,660,'Whole window'], side:[420,680,'Beside a game'], min:[340,420,'Smallest window'], strip:[360,110,'Compact strip'], tiny:[300,60,'Smallest strip']};
const TASKS = [['size','Make the box text bigger'],['fix','Correct a wrong translation'],['undo','Undo that'],['hide','Hide the boxes'],['show','Bring them back'],['quality','Pick another quality'],['stop','Stop lenslate'],['start','Start it again']];
let cur = D.find(d => d.id === location.hash.slice(1)) || D.find(d => d.best), mode = 'side', size = 'side', done = {}, clicks = 0, t0 = 0;
let keep = {}; try { keep = JSON.parse(localStorage.getItem(key)) || {}; } catch {}
const store = () => { try { localStorage.setItem(key, JSON.stringify(keep)); } catch {} };
const cls = (w, h) => h < 90 || h < 220 && w < (cur.strip || 0) ? 'tiny' : h < 220 ? 'strip' : w >= 860 && h >= 400 ? 'wide' : w >= 380 && h >= 520 ? 'side' : 'min';
function draw() {
  const a = document.activeElement, inside = win.contains(a), id = inside && (a.id ? '#'+a.id : a.dataset.a ? `[data-a="${a.dataset.a}"]${a.dataset.v!=null?`[data-v="${CSS.escape(a.dataset.v)}"]`:''}` : a.dataset.nav ? `[data-nav="${a.dataset.nav}"][data-v="${a.dataset.v}"]` : ''), loose = inside && a.dataset.a && `[data-a="${a.dataset.a}"]`;
  const pos = inside && a.selectionStart, tops = [...win.querySelectorAll('main,aside,.chat,.cmds,.sheet')].map(e => e.scrollTop);
  const p = cur[S.theme === 'dark' ? 'd' : 'l'];
  ['bg','pan','ink','mut','line','bd','ac','on','at'].forEach((n,i) => win.style.setProperty('--'+n, p[i]));
  win.className = `win d-${cur.id} m-${mode}`; win.dataset.th = S.theme;
  win.innerHTML = cur.body(mode) + (cur.id === 'log' && !small(mode) ? '' : toast());
  [...win.querySelectorAll('main,aside,.chat,.cmds,.sheet')].forEach((e,i) => { e.scrollTop = tops[i] || 0; });
  const end = win.querySelector('[data-end]'); if (end) end.scrollTop = 1e6;
  if (S.edit != null && win.querySelector('#fix') && a?.id !== 'fix') { const f = win.querySelector('#fix'); f.focus({preventScroll:true}); f.select(); f.closest('.ed').scrollIntoView({block:'nearest'}); }
  else if (id) { const f = win.querySelector(id) || (loose && win.querySelector(loose)); f?.focus({preventScroll:true}); if (pos != null && f?.setSelectionRange && f.type !== 'range') f.setSelectionRange(pos, pos); }
  $('#game').hidden = !!cur.own && !small(mode); $('#game').innerHTML = $('#game').hidden ? '' : scene();
}
function setSize(k) { size = k; const [w,h] = SIZES[k]; frame.style.width = w+'px'; frame.style.height = h+'px'; document.querySelectorAll('[data-size]').forEach(b => b.setAttribute('aria-pressed', b.dataset.size === k)); }
window.onTask = k => { if (!TASKS.some(t => t[0] === k) || done[k]) return; done[k] = 1; tasksDraw(); if (Object.keys(done).length === TASKS.length) { keep[cur.id] = {...keep[cur.id], clicks, s:Math.round((Date.now()-t0)/1000)}; store(); tasksDraw(); picks(); } };
function tasksDraw() {
  const n = Object.keys(done).length, r = keep[cur.id];
  $('#tasks').innerHTML = TASKS.map(([k,t]) => `<li class="${done[k]?'y':''}">${ic(done[k]?'check':'more')}<span>${t}</span></li>`).join('');
  $('#score').textContent = n === TASKS.length ? `All done: ${r.clicks} presses, ${r.s} seconds.` : `${n} of ${TASKS.length} done, ${clicks} presses`;
}
function picks() { $('#picks').innerHTML = D.map((d,i) => `<button type="button" data-pick="${d.id}" aria-pressed="${d===cur}" style="--a:${d.l[6]};--b:${d.l[0]}"><i></i><span>${d.name}</span>${keep[d.id]?.like?ic('star'):''}</button>`).join(''); }
function choose(id, scroll) {
  const th = S.theme; cur = D.find(d => d.id === id) || cur; S = fresh(); S.theme = th; Object.assign(S.open, cur.init || (cur.best ? {page:'play'} : cur.id === 'shelf' ? {tab:'lines'} : cur.id === 'drawer' ? {d:'lines'} : {}));
  done = {}; clicks = 0; t0 = Date.now(); clearTimeout(timer);
  $('#name').textContent = cur.name; $('#idea').textContent = cur.idea; $('#from').textContent = cur.from; $('#good').textContent = cur.good; $('#bad').textContent = cur.bad;
  $('#like').setAttribute('aria-pressed', !!keep[cur.id]?.like); $('#like span').textContent = keep[cur.id]?.like ? 'On my shortlist' : 'Add to my shortlist';
  mode = cls(frame.clientWidth, frame.clientHeight); win.innerHTML = ''; picks(); tasksDraw(); draw();
}
const TOGGLE = {page:'play', tab:'lines', d:'lines'};
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (d.pick) { if (location.hash !== '#'+d.pick) location.hash = d.pick; else choose(d.pick); return; }
  if (d.size) return setSize(d.size);
  if (b.id === 'like') { keep[cur.id] = {...keep[cur.id], like:!keep[cur.id]?.like}; store(); $('#like').setAttribute('aria-pressed', keep[cur.id].like); $('#like span').textContent = keep[cur.id].like ? 'On my shortlist' : 'Add to my shortlist'; return picks(); }
  if (b.id === 'again') return choose(cur.id);
  if (b.id === 'next') { run('next'); return draw(); }
  if (b.id === 'first') { run('forget'); return draw(); }
  if (win.contains(b)) clicks++;
  if (d.nav) { S.open[d.nav] = S.open[d.nav] === d.v && !TOGGLE[d.nav] ? null : d.v; S.sel = S.sel; S.q = ''; draw(); tasksDraw(); return; }
  if (d.a && b.type !== 'submit') { run(d.a, d.v); if (cur.id === 'command') S.q = ''; draw(); tasksDraw(); }
});
document.addEventListener('submit', e => { e.preventDefault(); if (e.target.dataset.f === 'fix') { run('save'); draw(); tasksDraw(); } });
document.addEventListener('input', e => { if (e.target.id === 'q') { S.q = e.target.value; draw(); } if (e.target.dataset.r) { S[e.target.dataset.r] = +e.target.value; e.target.parentElement.querySelector('output').textContent = e.target.value + '%'; if (!$('#game').hidden) $('#game').innerHTML = scene(); win.querySelectorAll('.game,.prev').forEach(g => { g.style.setProperty('--bz', S.size/100); g.style.setProperty('--bo', S.opacity+'%'); }); } });
document.addEventListener('change', e => { const k = e.target.dataset.r; if (k) { S.toast = {t:`${set[k]()[0]}: ${S[k]}%.`}; did(k); draw(); } });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && win.contains(document.activeElement)) { if (S.edit != null) S.edit = null; else if (S.q) S.q = ''; else { for (const k in S.open) if (!TOGGLE[k]) S.open[k] = null; S.toast = null; } draw(); }
  if (e.target.id === 'q' && e.key === 'Enter' && cur.id === 'command' && S.q) { const c = find(S.q)[0]; if (c) { clicks++; S.q = ''; run(c[0], c[4]); draw(); } }
  if (e.ctrlKey && e.altKey && !e.metaKey) { const k = {KeyX:'now',KeyC:'auto',KeyV:'boxes',KeyZ:'choose'}[e.code]; if (k) { e.preventDefault(); clicks++; run(k); draw(); } }
});
addEventListener('hashchange', () => { if (D.some(d => d.id === location.hash.slice(1))) choose(location.hash.slice(1)); });
const ro = new ResizeObserver(([e]) => { const m = cls(frame.clientWidth, frame.clientHeight); $('#px').textContent = `${Math.round(frame.offsetWidth)} × ${Math.round(frame.offsetHeight)}`; if (m !== mode) { mode = m; draw(); } });
