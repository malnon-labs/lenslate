// Shared by every redesign: one fake game session, the actions, and small HTML helpers. The designs are in designs.js.
const LINES = [
  {who:'ミナ', name:'Mina', ja:'灯りが消える前に、村へ戻ろう。', rd:'akari ga kieru mae ni, mura e modorou', en:"Let's get back to the village before the lights go out.", pt:'Vamos voltar à vila antes que as luzes se apaguem.', w:[['灯り','akari','light'],['消える','kieru','go out'],['前に','mae ni','before'],['村','mura','village'],['戻ろう','modorou',"let's return"]]},
  {who:'ミナ', name:'Mina', ja:'門の鍵は、おじいさんが持っている。', rd:'mon no kagi wa, ojiisan ga motte iru', en:'Grandfather has the key to the gate.', pt:'O vovô está com a chave do portão.', w:[['門','mon','gate'],['鍵','kagi','key'],['おじいさん','ojiisan','grandfather'],['持っている','motte iru','has']]},
  {who:'トウマ', name:'Toma', ja:'北の橋は、昨日の嵐で壊れたよ。', rd:'kita no hashi wa, kinō no arashi de kowareta yo', en:"The north bridge broke in yesterday's storm.", pt:'A ponte do norte quebrou na tempestade de ontem.', w:[['北','kita','north'],['橋','hashi','bridge'],['昨日','kinō','yesterday'],['嵐','arashi','storm'],['壊れた','kowareta','broke']]},
  {who:'ミナ', name:'Mina', ja:'じゃあ、森を通るしかないね。', rd:'jā, mori o tōru shika nai ne', en:'Then we have to go through the forest.', pt:'Então só resta passar pela floresta.', w:[['森','mori','forest'],['通る','tōru','pass through'],['しかない','shika nai','no choice but']]},
  {who:'トウマ', name:'Toma', ja:'気をつけて。夜の森には何かいる。', rd:'ki o tsukete. yoru no mori ni wa nanika iru', en:"Be careful. There's something in the forest at night.", pt:'Cuidado. Há algo na floresta à noite.', w:[['気をつけて','ki o tsukete','be careful'],['夜','yoru','night'],['森','mori','forest'],['何か','nanika','something']]},
  {who:'ミナ', name:'Mina', ja:'大丈夫。このランタンがあるから。', rd:'daijōbu. kono rantan ga aru kara', en:"It's fine. I have this lantern.", pt:'Tudo bem. Eu tenho esta lanterna.', w:[['大丈夫','daijōbu','all right'],['ランタン','rantan','lantern']]},
  // told before the story on show, so the lists have a past
  {who:'ミナ', name:'Mina', ja:'もうすぐ日が暮れる。', rd:'mō sugu hi ga kureru', en:'The sun will set soon.', pt:'O sol vai se pôr em breve.', w:[]},
  {who:'トウマ', name:'Toma', ja:'薬草は見つかった？', rd:'yakusō wa mitsukatta?', en:'Did you find the herbs?', pt:'Você encontrou as ervas?', w:[]},
  {who:'ミナ', name:'Mina', ja:'うん、川のそばに咲いていたよ。', rd:'un, kawa no soba ni saite ita yo', en:'Yes, they were blooming by the river.', pt:'Sim, estavam florescendo perto do rio.', w:[]},
  {who:'トウマ', name:'Toma', ja:'よかった。これで妹も元気になる。', rd:'yokatta. kore de imōto mo genki ni naru', en:'Good. Now my sister will get better.', pt:'Que bom. Agora minha irmã vai melhorar.', w:[]},
];
const STORY = 6;              // the lines the game goes through; the others were said earlier
const MENU = [['持ち物','Items','Itens'],['装備','Equipment','Equipamento'],['セーブ','Save','Salvar']];
const QUAL = {Quick:'0.1 s a line, no graphics card', Balanced:'0.3 s a line, natural dialogue', Detailed:'0.6 s a line, best wording'};
const QSEC = {Quick:'0.1', Balanced:'0.3', Detailed:'0.6'};
const fresh = () => ({picked:true, picking:false, area:'Lantern Village', auto:true, boxes:true, stopped:false, busy:false,
  into:'English', from:'Japanese', quality:'Balanced', card:true, style:'Over the text', colours:'Game colours', size:100, opacity:90,
  got:['Japanese'], every:'1 s', type:true, remember:true, skip:true, online:false, theme:'light',
  now:3, seen:[6,7,8,9,0,1,2,3], shown:3, fixed:{}, edit:null, sel:null, open:{}, q:'', toast:null, log:[], words:[]});
let S = fresh();
const esc = t => String(t).replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';');
const tr = i => S.fixed[i] ?? (S.into === 'English' ? LINES[i].en : LINES[i].pt);
const latest = () => S.shown;

// ------------------------------------------------------------------ icons (24 px grid, 2 px stroke)
const P = {
  refresh:'M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6', loop:'M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3',
  eye:'M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z', eyeoff:'M3 3l18 18M10 5.2A10 10 0 0 1 22 12a17 17 0 0 1-3 3.7M6 7.4A16 16 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 4-.9',
  stop:'M6 6h12v12H6z', play:'M7 4l13 8-13 8z', edit:'M4 20h4L19 9l-4-4L4 16zM13 7l4 4', copy:'M9 9h11v11H9zM5 15H4V4h11v1', sound:'M4 9v6h4l5 4V5L8 9zM17 9a4 4 0 0 1 0 6',
  gear:'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4', search:'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4', area:'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5',
  book:'M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 2h13v-4', game:'M7 8h10a5 5 0 0 1 5 5v1a3 3 0 0 1-5.5 1.7L15 14H9l-1.500 1.700A3 3 0 0 1 2 14v-1a5 5 0 0 1 5-5zM7 10.500v3M5.500 12h3M16.500 11.500v.1',
  list:'M9 6h11M9 12h11M9 18h11M4 6h.1M4 12h.1M4 18h.1', more:'M5 12h.1M12 12h.1M19 12h.1', expand:'M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7', undo:'M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3',
  check:'M4 12l5 5L20 6', x:'M6 6l12 12M18 6L6 18', down:'M6 9l6 6 6-6', load:'M12 4v11M7 10l5 5 5-5M4 20h16', pic:'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4', text:'M3 19l5-14 5 14M5 14h6M15 19l3-8 3 8M16 16h4', globe:'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18',
  bolt:'M13 2L4 14h7l-1 8 9-12h-7z', key:'M3 7h18v10H3zM7 11h.1M11 11h.1M15 11h.1M8 14h8', back:'M15 5l-7 7 7 7', star:'M12 3l2.800 6 6.200.700-4.600 4.300 1.300 6.300L12 17l-5.700 3.300L7.600 14 3 9.700 9.200 9z', bubble:'M4 5h16v11H10l-5 4v-4H4z' };
const ic = n => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n]}"/></svg>`;

// ------------------------------------------------------------------ helpers (they return HTML)
const KEYS = {now:'Ctrl+Alt+X', auto:'Ctrl+Alt+C', boxes:'Ctrl+Alt+V', choose:'Ctrl+Alt+Z'};
const act = (a, label, o={}) => `<button type="button" class="${o.c||'b'}" data-a="${a}"${o.v!=null?` data-v="${esc(o.v)}"`:''}${o.on!=null?` aria-pressed="${!!o.on}"`:''}${o.name?` aria-label="${esc(o.name)}" title="${esc(o.name)}${KEYS[a]?' ('+KEYS[a]+')':''}"`:KEYS[a]?` title="${KEYS[a]}"`:''}>${o.i?ic(o.i):''}${label?`<span>${label}</span>`:''}${o.x||''}</button>`;
const nav = (k, v, label, o={}) => { const on = o.on ?? S.open[k] === v; return `<button type="button" class="${o.c||'b'}" data-nav="${k}" data-v="${v}" ${o.tab?`aria-current="${on?'page':'false'}"`:`aria-expanded="${on}"`}${o.name?` aria-label="${esc(o.name)}" title="${esc(o.name)}"`:''}>${o.i?ic(o.i):''}${label?`<span>${label}</span>`:''}${o.x||''}</button>`; };
const sw = (a, label, on, o={}) => `<button type="button" role="switch" class="sw ${o.c||''}" data-a="${a}" aria-checked="${!!on}"${KEYS[a]?` title="${KEYS[a]}"`:''}${o.name?` aria-label="${esc(o.name)}"`:''}><i></i><span>${label}</span>${o.words===false?'':`<b>${on?'On':'Off'}</b>`}</button>`;
const seg = (a, opts, val, name) => `<div class="seg" role="group" aria-label="${name}">${opts.map(o => `<button type="button" data-a="${a}" data-v="${esc(o)}" aria-pressed="${o===val}">${o===val?ic('check'):''}<span>${o}</span></button>`).join('')}</div>`;
const rng = (k, lo, hi, step, unit='%') => `<span class="rng"><button type="button" class="sq" data-a="${k}" data-v="${Math.max(lo,S[k]-step)}" aria-label="Smaller"${S[k]<=lo?' disabled':''}>−</button><input type="range" id="r-${k}" data-r="${k}" min="${lo}" max="${hi}" step="${step}" value="${S[k]}" aria-label="${k==='size'?'Box text size':'Box background'}"><button type="button" class="sq" data-a="${k}" data-v="${Math.min(hi,S[k]+step)}" aria-label="Bigger"${S[k]>=hi?' disabled':''}>+</button><output>${S[k]}${unit}</output></span>`;

function state() {            // the state in words, one place: every design shows these
  if (S.picking) return ['area', 'Click the game to translate it', 'warn'];
  if (!S.picked) return ['area', 'Nothing chosen yet', 'warn'];
  if (S.stopped) return ['stop', 'Stopped, memory freed', 'off'];
  if (S.busy) return ['refresh', 'Translating…', 'on'];
  if (!S.boxes) return ['eyeoff', 'Paused: boxes hidden', 'warn'];
  if (!S.auto) return S.shown === S.now ? ['bubble', 'Auto off, up to date', 'off'] : ['bubble', 'Auto off, new text waiting', 'warn'];
  return ['loop', 'Auto on, up to date', 'on'];
}
const status = (long) => { const [i,t,k] = state(); return `<span class="st ${k}" role="status">${ic(i)}<span>${t}${long && S.picked && !S.picking ? ` <em>${S.area}</em>`:''}</span></span>`; };
const resume = c => !S.picked ? act('choose','Choose game',{c:c||'b pri',i:'area'}) : S.stopped ? act('stop','Start again',{c:c||'b pri',i:'play'}) : !S.boxes ? act('boxes','Show boxes',{c:c||'b pri',i:'eye'}) : '';
const mainBtn = (label='Translate now', c='b pri') => resume(c) || act('now', label, {c, i:'refresh'});
const toast = () => S.toast ? `<div class="toast" role="status"><span>${esc(S.toast.t)}</span>${S.toast.u?act('undo','Undo',{c:'b lnk',i:'undo'}):''}${act('hush','',{c:'sq',i:'x',name:'Close message'})}</div>` : '';
const editor = i => `<form class="ed" data-f="fix"><label for="fix">Your wording for <q lang="ja">${LINES[i].ja}</q></label><input id="fix" value="${esc(tr(i))}" autocomplete="off"><div class="row"><button class="b pri" type="submit" data-a="save">Save wording</button>${act('cancel','Cancel')}</div><small>Used every time this line appears. You can undo it.</small></form>`;
const tools = (i, words) => `<span class="tools">${act('edit',words?'Correct':'',{v:i,i:'edit',c:words?'b':'sq',name:words?null:'Correct this line'})}${act('copy',words?'Copy':'',{v:i,i:'copy',c:words?'b':'sq',name:words?null:'Copy'})}${act('say',words?'Read aloud':'',{v:i,i:'sound',c:words?'b':'sq',name:words?null:'Read aloud'})}</span>`;
const chooser = (h='What do you want to translate?') => `<div class="choose"><h3>${h}</h3><p>Open windows</p>${[['Lantern Village','Game, 1280×720'],['Comic reader','Window, 900×1200'],['Browser','Window, 1600×900']].map(([n,d]) => act('pick',`<strong>${n}</strong><small>${d}</small>`,{c:'pick',v:n,i:n==='Browser'?'globe':n==='Comic reader'?'book':'game'})).join('')}${act('choose','Pick it on the screen instead',{i:'area'})}</div>`;
const pictures = () => `<h3>Pictures</h3><p>Pick a folder of screenshots or comic pages. Translated copies go in a new folder. Your pictures stay as they are.</p><div class="row">${act('folder','Choose a folder',{c:'b pri',i:'pic'})}</div>`;
const downloads = () => `<h3>Downloads</h3><p>Nothing is downloaded until you press a button here.</p><ul class="lines">${['Japanese','Chinese','Korean'].map(l => `<li class="ln"><b>${l} to English</b><div class="bar"><small>0.4 GB</small>${S.got.includes(l) ? `<span class="st">${ic('check')}Installed</span>` : act('fetch',`Download ${l}`,{v:l})}</div></li>`).join('')}</ul>`;
const set = {                 // every setting once; the designs group them their own way
  from:()=>['Game language',seg('from',['Japanese','Chinese','Korean'],S.from,'Game language')],
  into:()=>['Translate into',seg('into',['English','Português'],S.into,'Translate into')],
  quality:()=>['Quality',seg('quality',Object.keys(QUAL),S.quality,'Quality'),QUAL[S.quality]],
  card:()=>['Use the graphics card',sw('card','Use the graphics card',S.card),'More natural dialogue; uses 1.2 GB of its 8 GB'],
  size:()=>['Box text size',rng('size',70,160,10)], opacity:()=>['Box background',rng('opacity',0,100,10)],
  style:()=>['Box position',seg('style',['Over the text','Above the text'],S.style,'Box position')],
  colours:()=>['Box colours',seg('colours',['Game colours','High contrast'],S.colours,'Box colours')],
  every:()=>['Look again every',seg('every',['0.5 s','1 s','2 s'],S.every,'Look again every')],
  type:()=>['Wait for typed-out text',sw('type','Wait for typed-out text',S.type),'Reads a line once it has stopped growing'],
  remember:()=>['Remember this game',sw('remember','Remember this game',S.remember)],
  skip:()=>['Skip desktop notifications',sw('skip','Skip desktop notifications',S.skip)],
  online:()=>['Online help for failed lines',sw('online','Online help for failed lines',S.online),'Off: nothing leaves this PC'],
  theme:()=>['Theme',seg('theme',['light','dark'],S.theme,'Theme')],
  keys:()=>['Keys while playing',`<dl class="keys">${[['Choose','choose'],['Translate now','now'],['Auto','auto'],['Boxes','boxes']].map(([n,k])=>`<div><dt>${n}</dt><dd><kbd>${KEYS[k]}</kbd></dd></div>`).join('')}</dl>`],
};
const rows = (...ks) => `<div class="sets">${ks.map(k => { const [n,c,h] = set[k](); const own = c.includes('role="switch"'); return `<div class="set${own?' own':''}">${own?'':`<span class="l">${n}</span>`}${c}${h?`<small>${h}</small>`:''}</div>`; }).join('')}</div>`;

// ------------------------------------------------------------------ actions
const tasks = {};             // filled by the page: what has been done in the design on show
const did = k => window.onTask?.(k);
let bye = 0;
function leave() { const el = document.querySelector('.toast'); if (el && (el.matches(':hover') || el.contains(document.activeElement))) { bye = setTimeout(leave, 2000); return; } if (S.toast) { S.toast = null; draw(); } }
function say(t, back) { clearTimeout(bye); bye = setTimeout(leave, back ? 10000 : 5000); S.toast = {t, u:back}; S.log.push({t, at:S.seen.length}); }
function change(k, v, words) { const old = S[k]; if (old === v) return; S[k] = v; say(words, () => { S[k] = old; }); }
let timer = 0;
function translate() { if (!S.picked || S.stopped || !S.boxes) return; S.busy = true; clearTimeout(timer); timer = setTimeout(() => { S.busy = false; S.shown = S.now; S.seen = S.seen.filter(i => i !== S.now).concat(S.now); draw(); }, S.quality==='Quick'?150:S.quality==='Balanced'?450:800); }
function run(a, v) {
  switch (a) {
    case 'now': translate(); S.toast = null; did('now'); break;
    case 'auto': change('auto', !S.auto, S.auto ? 'Auto is off. Press Translate now for new text.' : 'Auto is on.'); if (S.auto) translate(); did('auto'); break;
    case 'boxes': change('boxes', !S.boxes, S.boxes ? 'Boxes hidden. Translating is paused.' : 'Boxes are back.'); if (S.boxes && S.auto) translate(); did(S.boxes ? 'show' : 'hide'); break;
    case 'stop': change('stopped', !S.stopped, S.stopped ? 'Started again.' : 'Stopped. Memory freed.'); if (!S.stopped) translate(); did(S.stopped ? 'stop' : 'start'); break;
    case 'choose': S.picking = !S.picking; break;
    case 'forget': S.picked = false; S.open = {}; S.toast = null; break;
    case 'pick': S.picked = true; S.picking = false; S.stopped = false; S.area = v; say(`Translating ${v}.`); translate(); did('pick'); break;
    case 'edit': S.edit = +v; S.sel = +v; break;
    case 'cancel': S.edit = null; break;
    case 'save': { const i = S.edit, val = document.getElementById('fix').value.trim(), old = S.fixed[i]; S.edit = null; if (!val || val === tr(i)) break; S.fixed[i] = val; say('Your wording is saved.', () => { if (old == null) delete S.fixed[i]; else S.fixed[i] = old; }); did('fix'); break; }
    case 'copy': say('Copied.'); break;
    case 'folder': say('In the app this opens your folders.'); break;
    case 'fetch': S.got.push(v); say(`${v} to English is downloaded.`); break;
    case 'say': say('Reading aloud…'); break;
    case 'word': { const w = v; if (S.words.includes(w)) S.words = S.words.filter(x => x !== w); else { S.words.push(w); say(`${w} saved to your words.`, () => { S.words = S.words.filter(x => x !== w); }); } break; }
    case 'undo': { const u = S.toast?.u; S.toast = null; u?.(); say('Undone.'); did('undo'); break; }
    case 'hush': S.toast = null; break;
    case 'sel': S.sel = S.sel === +v ? null : +v; break;
    case 'next': S.now = (S.now + 1) % STORY; if (S.auto) translate(); break;
    case 'expand': setSize('side'); break;
    case 'shrink': setSize('strip'); break;
    case 'size': case 'opacity': change(a, +v, a === 'size' ? `Box text size: ${v}%.` : `Box background: ${v}%.`); did(a); break;
    case 'card': case 'type': case 'remember': case 'skip': case 'online': change(a, !S[a], `${set[a]()[0]}: ${S[a] ? 'off' : 'on'}.`); break;
    default: change(a, v, `${set[a]()[0]}: ${v}.`); did(a);
  }
}

// ------------------------------------------------------------------ the game, drawn; its boxes follow the session
function scene(live) {
  const L = LINES[S.now], on = S.picked && S.boxes && !S.stopped, T = S.shown === S.now && !S.busy, m = S.into === 'English' ? 1 : 2;
  const box = (html, c, i) => !on ? '' : live && i != null ? `<button type="button" class="bx ${c}" data-a="sel" data-v="${i}" aria-pressed="${S.sel===i}">${html}</button>` : `<span class="bx ${c}">${html}</span>`;
  return `<div class="game ${S.style==='Above the text'?'above':''} ${S.colours==='High contrast'?'hc':''} ${on?'boxed':''}" style="--bz:${S.size/100};--bo:${S.opacity}%">
  <svg viewBox="0 0 640 360" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#2d1b52"/><stop offset=".55" stop-color="#a5426d"/><stop offset="1" stop-color="#f2996b"/></linearGradient></defs>
  <path fill="url(#sky)" d="M0 0h640v360H0z"/><circle cx="470" cy="150" r="46" fill="#ffe3b0"/><path fill="#7d3566" d="M0 210C90 150 150 190 230 160s130-40 210 10 130 10 200-20v210H0z"/><path fill="#54264f" d="M0 250c80-40 180-20 260-30s150 0 220 10 100-10 160-10v140H0z"/>
  <g fill="#2f1838"><path d="M70 262v-52l44-34 44 34v52zM196 266v-40l34-28 34 28v40zM500 262v-58l48-36 48 36v58z"/><path d="M0 262h640v98H0z"/></g><g fill="#ffd37a"><path d="M88 222h18v20H88zM122 222h18v20h-18zM222 236h16v16h-16zM522 216h20v22h-20zM556 216h20v22h-20z"/></g>
  <g><path fill="#1d1029" d="M352 330c-4-40 2-62 24-62s28 22 24 62z"/><circle cx="376" cy="250" r="17" fill="#f3c3a4"/><path fill="#c8472f" d="M357 252c-3-26 41-28 38 0-8-10-30-12-38 0z"/><path stroke="#1d1029" stroke-width="4" d="M396 284l22 6"/><circle cx="424" cy="300" r="26" fill="#ffd37a" opacity=".28"/><rect x="417" y="291" width="14" height="18" rx="4" fill="#ffe9a8"/></g></svg>
  <ul class="gm">${MENU.map(x => `<li><span lang="ja">${x[0]}</span>${box(x[m],'m')}</li>`).join('')}</ul>
  <div class="gd"><div class="gn"><span lang="ja">${L.who}</span>${box(L.name,'n')}</div><p><span lang="ja">${L.ja}</span>${box(T ? esc(tr(S.now)) : S.auto || S.busy ? '…' : 'New text. Press Translate now.','t',S.now)}</p></div>
  ${S.picking ? `<button type="button" class="gp" data-a="pick" data-v="Lantern Village"><span>Click to translate Lantern Village</span></button>` : ''}</div>`;
}
