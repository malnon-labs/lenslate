// Thirteen windows for the same app. Each has body(m): m is the size class: wide, side, min, strip or tiny.
// pal: [background, panel, text, quiet text, hairline, control border, action fill, text on it, action as text], light then dark.
const small = m => m === 'strip' || m === 'tiny';
const wide = m => m === 'wide';
const lineRow = (i, o={}) => S.edit === i ? `<li class="ln">${editor(i)}</li>` : `<li class="ln ${i===latest()?'new':''} ${S.sel===i?'sel':''}"><button type="button" class="lt" data-a="sel" data-v="${i}" aria-expanded="${S.sel===i}"><b>${esc(tr(i))}</b><span lang="ja">${LINES[i].ja}</span></button>${S.sel===i || o.tools ? tools(i, S.sel===i) : ''}</li>`;
const past = (o={}) => S.seen.slice().reverse().filter(i => !o.skip || i !== latest()).map(i => lineRow(i, o)).join('');
const newest = () => S.edit === latest() ? editor(latest()) : `<p class="big">${esc(tr(latest()))}</p><p class="orig" lang="ja">${LINES[latest()].ja}</p>`;
const ctl = (o={}) => !S.picked ? mainBtn() : `${mainBtn(o.label, o.c)}${sw('auto','Auto',S.auto,{words:o.words})}${sw('boxes','Boxes',S.boxes,{words:o.words})}`;
const curline = () => `<p class="cur">${ic(state()[0])}<span>${S.picked ? esc(tr(latest())) : 'Choose a game to start.'}</span></p>`;
const mini = (o={}) => `<div class="mini">${S.picked && o.top || curline()}<div class="row">${S.picked && o.pre || ''}${resume() || act('now','',{c:'sq pri',i:'refresh',name:'Translate now'})}${S.picked ? sw('auto','Auto',S.auto,{words:false}) : ''}${S.picked ? sw('boxes','Boxes',S.boxes,{words:false}) : ''}<span class="sp"></span>${o.post||''}${act('expand','',{c:'sq',i:'expand',name:'Open the whole window'})}</div></div>`;
const sheet = (k, v, title, html) => S.open[k] === v ? `<section class="sheet" aria-label="${title}"><header><h3>${title}</h3>${nav(k, v, 'Done', {c:'b'})}</header>${html}</section>` : '';
const D = [];

// 1 ------------------------------------------------------------------ the present structure, repaired
D.push({id:'classic', name:'Tidy desktop', idea:'The window lenslate has now, with its faults repaired: one filled button, real switches, words under every tab, and lines before settings.',
  from:'KDE and Windows desktop apps, Spotify', good:'Nothing to relearn. Everything has a labelled place.', bad:'Still a general window. It looks the least like something made for games.',
  l:['#f1f4f6','#ffffff','#1b232a','#525d67','#d5dce1','#737f8a','#1b67a8','#ffffff','#1b67a8'], d:['#1b2025','#252b31','#f0f3f5','#a8b3bc','#39424a','#84909b','#66b5ee','#06202f','#83c6f3'],
  init:{page:'play'}, body(m) {
    if (small(m)) return mini();
    const p = S.open.page || 'play', tabs = [['play','Play','play'],['games','Games','game'],['saved','Saved','book'],['set','Settings','gear']].map(([v,n,i]) => nav('page',v,n,{i,tab:1,c:'tab'})).join('');
    const body = p === 'play' ? (S.picked ? `<div class="bar">${status()}${act('forget','Change',{i:'area',c:'b lnk'})}</div><ul class="lines">${past()}</ul><div class="bar foot">${ctl()}${wide(m)?`<span class="sp"></span>${act('stop',S.stopped?'Start':'Stop',{i:S.stopped?'play':'stop'})}`:''}</div>` : chooser())
      : p === 'games' ? chooser('Your games and windows') : p === 'saved' ? `<h3>Saved wording</h3><ul class="lines">${past()}</ul>`
      : `<h3>Settings</h3>${rows('into','from','quality','size','opacity','style','colours','every','type','keys','remember','skip','online','theme')}${act('stop',S.stopped?'Start again':'Stop and free memory',{i:'stop'})}`;
    return `<nav class="tabs">${tabs}</nav><main>${body}</main>`; }});

// 2 ------------------------------------------------------------------ reading comes first
D.push({id:'reader', name:'Reader', idea:'Like lyrics in a music player: the line being spoken is large, earlier lines fade behind it, and a transport bar sits below.',
  from:'Apple Music lyrics, Kindle, Spotify now playing', good:'The best to read from a sofa or a second screen.', bad:'Menus and lists of short words look odd one at a time.',
  l:['#f3f3f1','#ffffff','#191918','#595955','#dadad6','#7b7b75','#191918','#ffffff','#191918'], d:['#121212','#1e1e1d','#f4f4f1','#adada6','#373735','#85857e','#f4f4f1','#121212','#f4f4f1'],
  body(m) {
    if (small(m)) return mini();
    if (!S.picked) return `<main>${chooser()}</main>`;
    return `<main class="page">${S.seen.slice(-(wide(m)?4:3)).filter(i=>i!==latest()).map(i=>`<p class="old">${esc(tr(i))}</p>`).join('')}<div class="now">${newest()}</div></main>
    ${sheet('look','on','Reading',rows('size','opacity','style','into','quality','every')+`<div class="row">${act('forget','Another game',{i:'area'})}${act('stop',S.stopped?'Start again':'Stop',{i:'stop'})}</div>`)}
    <footer>${status()}<div class="deck">${nav('look','on','Look',{i:'text'})}${mainBtn()}${act('edit',m==='min'?'':'Correct',{i:'edit',v:latest(),c:m==='min'?'sq':'b',name:m==='min'?'Correct this line':null})}</div><div class="row mid">${sw('auto','Auto',S.auto)}${sw('boxes','Boxes',S.boxes)}</div></footer>`; }});

// 3 ------------------------------------------------------------------ quick settings
const tile = (a, i, name, val, on, v, w) => `<button type="button" class="tile ${w||''}" data-a="${a}"${v!=null?` data-v="${v}"`:''}${on!=null?` aria-pressed="${on}"`:''}>${ic(i)}<strong>${name}</strong><small>${val}</small></button>`;
D.push({id:'tiles', strip:350, name:'Quick tiles', idea:'A remote control. Every action is a large tile that says its own state in words; pressing it changes the state.',
  from:'Android and Windows quick settings, Steam Deck quick access menu', good:'Fast at arm’s length, with touch, or on a handheld.', bad:'Takes room that the translated lines could use.',
  l:['#efeaf8','#ffffff','#211636','#5a4f70','#d9d0ea','#7d7196','#5a34b8','#ffffff','#5a34b8'], d:['#17112a','#251c3f','#f3effc','#b6aacf','#3c3059','#8e80ad','#bda3ff','#1c0f3d','#c9b4ff'],
  body(m) {
    if (m === 'strip' && S.picked) return `<div class="mini">${curline()}<div class="four">${resume() || tile('now','refresh','Now','Translate',null,null,'go')}${tile('auto','loop','Auto',S.auto?'On':'Off',S.auto)}${tile('boxes',S.boxes?'eye':'eyeoff','Boxes',S.boxes?'On':'Off',S.boxes)}${tile('expand','expand','More','')}</div></div>`;
    if (small(m)) return mini();
    if (!S.picked) return `<main>${chooser()}</main>`;
    const next = {Quick:'Balanced',Balanced:'Detailed',Detailed:'Quick'}[S.quality], sz = S.size >= 150 ? 80 : S.size + 10;
    return `<main><div class="tile now wide">${status()}${newest()}${S.edit==null?tools(latest(),m!=='min'):''}</div><div class="grid">
      ${resume() ? `<div class="tile go">${resume()}</div>` : tile('now','refresh','Translate','Now',null,null,'go')}${tile('auto','loop','Auto',S.auto?'On':'Off',S.auto)}${tile('boxes',S.boxes?'eye':'eyeoff','Boxes',S.boxes?'Showing':'Hidden',S.boxes)}
      ${tile('quality','bolt','Quality',S.quality,null,next)}${tile('size','text','Text size',S.size+'%',null,sz)}${tile('into','globe','Into',S.into,null,S.into==='English'?'Português':'English')}
      ${tile('forget','area','Game',S.area,null)}${tile('stop',S.stopped?'play':'stop',S.stopped?'Start':'Stop',S.stopped?'Stopped':'Running',null)}<button type="button" class="tile" data-nav="more" data-v="on" aria-expanded="${S.open.more==='on'}">${ic('gear')}<strong>More</strong><small>All settings</small></button></div>
      ${sheet('more','on','All settings',rows('from','size','opacity','style','colours','every','type','card','keys','online','theme'))}</main>`; }});

// 4 ------------------------------------------------------------------ no window at all
D.push({id:'hud', name:'In the game', own:1, idea:'No window. A small bar docks to the edge of the game, and its panels float over the picture you are playing.',
  from:'Discord and Steam overlays, Nvidia app', good:'Eyes stay on the game. Nothing to place on a second screen.', bad:'It covers the game, needs the mouse, and some desktops will not draw it.',
  l:['#f2f4f5','#ffffff','#12181c','#4c575e','#cfd6da','#6c7980','#0c6a70','#ffffff','#0c6a70'], d:['#0f1417','#1a2125','#f2f6f7','#aab7bd','#36424a','#809098','#5fd3d6','#04282a','#7fdfe1'],
  body(m) {
    if (small(m)) return mini();
    const w = S.open.w;
    return `${scene()}<div class="dock">${S.picked ? `${mainBtn(m==='min'?'Translate':'Translate now')}${sw('auto','Auto',S.auto,{words:false})}${sw('boxes','Boxes',S.boxes,{words:false})}${nav('w','lines',m==='min'?'':'Lines',{i:'list',name:'Lines',c:m==='min'?'sq':'b'})}${nav('w','look',m==='min'?'':'Look',{i:'text',name:'Look and settings',c:m==='min'?'sq':'b'})}` : act('pick','Translate this game',{c:'b pri',v:'Lantern Village',i:'area'})}</div>
    ${S.picked ? `<div class="chip">${status()}</div>`:''}${sheet('w','lines','Lines',`<ul class="lines">${past()}</ul>`)}${sheet('w','look','Look and settings',rows('size','opacity','style','colours','quality','into','every','theme')+`<div class="row">${act('forget','Another game')}${act('stop',S.stopped?'Start again':'Stop')}</div>`)}`; }});

// 5 ------------------------------------------------------------------ point at the thing itself
D.push({id:'studio', strip:350, name:'Point and change', own:1, idea:'The picture is the interface. Click a box on it and the panel shows that line; click nothing and it shows how all boxes look.',
  from:'Figma, photo editors, browser inspectors', good:'You see each change on the real picture while making it.', bad:'More an editor than a companion. The picture leaves little room in a small window.',
  l:['#ebebeb','#ffffff','#1c1c1f','#56565c','#d3d3d6','#77777e','#b3185a','#ffffff','#a81554'], d:['#1a1a1c','#262629','#f3f3f4','#b1b1b7','#3d3d42','#85858c','#ff8fbc','#3a0019','#ff9fc6'],
  body(m) {
    if (small(m)) return m === 'tiny' ? mini() : mini({post:act('edit','',{v:latest(),i:'edit',c:'sq',name:'Correct this line'})+act('size','',{v:Math.min(160,S.size+10),i:'text',c:'sq',name:'Bigger box text'})});
    if (!S.picked) return `<main>${chooser()}</main>`;
    const t = S.sel != null ? S.sel : null, insp = S.edit != null ? editor(S.edit) : t != null ? `<header class="bar"><h3>This line</h3>${act('sel','All boxes',{v:t,c:'b lnk',i:'back'})}</header><p class="big">${esc(tr(t))}</p><p class="orig" lang="ja">${LINES[t].ja}</p><p class="rd">${LINES[t].rd}</p>${tools(t,true)}`
      : `<header class="bar"><h3>All boxes</h3>${act('sel','This line',{v:latest(),c:'b lnk',i:'bubble'})}</header>${rows('size','opacity','style','colours','quality','into','every','theme')}<div class="row">${act('forget','Another game')}${act('stop',S.stopped?'Start again':'Stop')}</div>`;
    return `<div class="canvas">${scene(true)}</div><aside>${insp}</aside><div class="bar foot">${ctl({words:wide(m)})}${m!=='min'?status():''}</div>`; }});

// 6 ------------------------------------------------------------------ type what you want
const CMDS = () => [
  ['now','Translate now','refresh again read','refresh',null], ['auto',S.auto?'Turn Auto off':'Turn Auto on','automatic live keep','loop',null], ['boxes',S.boxes?'Hide boxes':'Show boxes','overlay cards visible','eye',null],
  ['stop',S.stopped?'Start again':'Stop and free memory','quit pause gpu resume','stop',null], ['edit','Correct the newest line','fix change wording wrong edit','edit',latest()], ['forget','Translate another game','area window choose pick','area',null],
  ...Object.keys(QUAL).filter(q=>q!==S.quality).map(q=>['quality',`Quality: ${q}`,'speed better faster model '+QUAL[q],'bolt',q]),
  ['size','Bigger box text','font size larger zoom','text',Math.min(160,S.size+10)], ['size','Smaller box text','font size','text',Math.max(70,S.size-10)],
  ['opacity','More see-through boxes','opacity background transparent','bubble',Math.max(0,S.opacity-10)],
  ['into',`Translate into ${S.into==='English'?'Português':'English'}`,'language target','globe',S.into==='English'?'Português':'English'],
  ['style',S.style==='Over the text'?'Put boxes above the text':'Put boxes over the text','position learn','bubble',S.style==='Over the text'?'Above the text':'Over the text'], ['theme',S.theme==='light'?'Dark theme':'Light theme','colour night','gear',S.theme==='light'?'dark':'light'] ];
const find = q => CMDS().filter(c => q.toLowerCase().split(/\s+/).every(w => (c[1]+' '+c[2]).toLowerCase().includes(w)));
D.push({id:'command', name:'Ask for it', idea:'One field. Type what you want in your own words and press Enter; with nothing typed it lists everything it can do.',
  from:'Raycast, VS Code, Superhuman', good:'Quickest once known, and nothing is ever more than one word away.', bad:'New players do not know what to type, and typing means leaving the game.',
  l:['#f7f7f5','#ffffff','#171816','#575a52','#dcddd6','#797c72','#2f5d12','#ffffff','#2f5d12'], d:['#131411','#1e201b','#f3f4ee','#adb1a4','#383b32','#858a7a','#b9e986','#172b05','#c6ee9c'],
  body(m) {
    if (m === 'strip' && S.picked) return `<div class="mini">${curline()}<div class="row"><div class="ask"><input id="q" value="${esc(S.q)}" placeholder="auto, hide, bigger…" aria-label="What do you want to do?" autocomplete="off"></div>${S.q ? (find(S.q)[0] ? act(find(S.q)[0][0], find(S.q)[0][1], {v:find(S.q)[0][4], c:'b pri'}) : '<small>Nothing found</small>') : resume() || act('now','',{c:'sq pri',i:'refresh',name:'Translate now'})}${act('expand','',{c:'sq',i:'expand',name:'Open the whole window'})}</div></div>`;
    if (small(m)) return mini();
    if (!S.picked) return `<main>${chooser()}</main>`;
    const r = find(S.q), li = S.q ? S.seen.filter(i => (tr(i)+LINES[i].ja).toLowerCase().includes(S.q.toLowerCase())) : [];
    return `<div class="ask">${ic('search')}<input id="q" value="${esc(S.q)}" placeholder="Bigger text, auto, correct…" aria-label="What do you want to do?" autocomplete="off"></div>
    ${S.edit!=null ? editor(S.edit) : `<div class="cur2">${status()}${newest()}</div><ul class="cmds">${r.map((c,k)=>`<li><button type="button" class="cmd ${S.q&&!k?'top':''}" data-a="${c[0]}"${c[4]!=null?` data-v="${c[4]}"`:''}>${ic(c[3])}<span>${c[1]}</span>${KEYS[c[0]]?`<kbd>${KEYS[c[0]]}</kbd>`:S.q&&!k?'<kbd>Enter</kbd>':''}</button></li>`).join('')}${li.map(i=>`<li><button type="button" class="cmd" data-a="edit" data-v="${i}">${ic('bubble')}<span>${esc(tr(i))}</span></button></li>`).join('')}${!r.length&&!li.length?`<li class="none">Nothing called “${esc(S.q)}”. Try size, language or auto.</li>`:''}</ul>`}`; }});

// 7 ------------------------------------------------------------------ the story as a conversation
D.push({id:'log', name:'Story log', idea:'The whole conversation as messages, with who said what. What lenslate did stands between the messages, each with its Undo.',
  from:'Visual novel backlogs, WhatsApp, Slack', good:'Catch up after a break, and see what changed and when.', bad:'Menus, items and signs are not a conversation.',
  l:['#e6f1ee','#ffffff','#10231f','#48605a','#c6dad4','#66807a','#0a685c','#ffffff','#0a685c'], d:['#0e1b18','#192a26','#eaf6f3','#a3bdb6','#2d433d','#7a958d','#6fd9c6','#04261f','#86e2d2'],
  body(m) {
    if (small(m)) return m === 'tiny' ? mini() : mini({top:`<p class="cur"><small>${LINES[latest()].name}</small> <span>${esc(tr(latest()))}</span></p>`});
    if (!S.picked) return `<main>${chooser()}</main>`;
    let h = ''; S.seen.forEach((i,k) => { const L = LINES[i], me = L.name === 'Toma', first = !k || LINES[S.seen[k-1]].name !== L.name;
      h += S.edit===i ? `<li class="msg">${editor(i)}</li>` : `<li class="msg ${me?'r':''}">${first?`<span class="who">${L.name}</span>`:''}<button type="button" class="blob" data-a="sel" data-v="${i}" aria-expanded="${S.sel===i}"><b>${esc(tr(i))}</b><span lang="ja">${L.ja}</span></button>${S.sel===i?tools(i,true):''}</li>`;
      h += S.log.filter(e=>e.at===k+1).slice(-2).map(e=>`<li class="evt">${esc(e.t)}${S.toast&&S.toast.t===e.t&&S.toast.u?act('undo','Undo',{c:'b lnk'}):''}</li>`).join(''); });
    return `<div class="bar">${status(wide(m))}<span class="sp"></span>${nav('w','set',m==='min'?'':'Settings',{i:'gear',name:'Settings',c:m==='min'?'sq':'b'})}</div>${sheet('w','set','Settings',rows('size','opacity','style','quality','into','every','type','keys','theme')+`<div class="row">${act('forget','Another game')}${act('stop',S.stopped?'Start again':'Stop')}</div>`)}<ul class="chat" data-end>${h}</ul><div class="bar foot">${ctl({words:wide(m)})}</div>`; }});

// 8 ------------------------------------------------------------------ every game remembers itself
D.push({id:'shelf', name:'Game shelf', idea:'Starts from your games, not from settings. Each game keeps its own area, languages, look and names; press Play and all of it returns.',
  from:'Steam library, Playnite, GOG Galaxy', good:'Set a game up once. Returning takes one press.', bad:'One more step for a quick look at a comic or a video.',
  l:['#fbf1ed','#ffffff','#2a1512','#6d504a','#ead3cb','#93746d','#a72a17','#ffffff','#a02513'], d:['#1f1210','#2e1d1a','#fbeeea','#c9aca5','#4b322d','#9d7e77','#ff9d87','#3d0a02','#ffab98'],
  body(m) {
    if (small(m)) return m === 'tiny' ? mini() : mini({top:`<div class="cv"><span class="th">${scene()}</span>${curline()}</div>`});
    const cov = (n,c,s,last) => `<button type="button" class="cover ${c}" data-a="pick" data-v="${n}"><span class="art">${c==='a'?scene():''}</span><strong>${n}</strong><small>${s}</small><em>${last}</em></button>`;
    if (!S.picked) return `<main><h3>Play</h3><div class="shelf">${cov('Lantern Village','a','Japanese to English','Yesterday')}${cov('Iron Orchard','b','Chinese to English','Last week')}${cov('Comic reader','c','Japanese to English','In June')}</div>${act('choose','Something else on the screen',{i:'area'})}</main>`;
    const p = S.open.tab || 'lines';
    return `<header class="hero"><div class="art">${scene()}</div><div class="hx">${act('forget','Shelf',{i:'back',c:'b'})}<h3>${S.area}</h3>${status()}</div></header>
      <nav class="tabs">${nav('tab','lines','Lines',{tab:1,c:'tab',i:'list'})}${nav('tab','look','Look',{tab:1,c:'tab',i:'text'})}${nav('tab','lang','Language',{tab:1,c:'tab',i:'globe'})}</nav>
      <main>${p==='lines'?`<ul class="lines">${past()}</ul>`:p==='look'?rows('size','opacity','style','colours','theme'):rows('from','into','quality','every','type')+act('stop',S.stopped?'Start again':'Stop',{i:S.stopped?'play':'stop'})}</main><div class="bar foot">${ctl({words:wide(m)})}${wide(m)?act('stop',S.stopped?'Start':'Stop',{i:'stop'}):''}</div>`; }});

// 9 ------------------------------------------------------------------ show the machine
D.push({id:'flow', strip:350, name:'Four steps', idea:'Shows how it works: See, Read, Translate, Show. Each step holds its live result and its own settings, so a fault is easy to place.',
  from:'Audio signal chains, Apple Shortcuts, build pipelines', good:'“Why is this wrong?” has an answer you can see.', bad:'Explains the machine to people who only want to play.',
  l:['#e8eefa','#ffffff','#0f1e3d','#475678','#c5d1ea','#6a7a9d','#1c4bb5','#ffffff','#1c4bb5'], d:['#0d1629','#182340','#edf2fd','#a9b7d6','#2e3d61','#7f8fb4','#8fb4ff','#061a45','#a1c0ff'],
  body(m) {
    if (small(m)) return m === 'tiny' ? mini() : mini({top:curline(), pre:`<span class="dots" role="img" aria-label="See, read, translate, show">${['area','eye','globe',S.boxes?'bubble':'eyeoff'].map(ic).join('')}</span>`});
    const i = latest(), dead = !S.picked || S.stopped, hid = !S.boxes, st = [
      ['see','See','area',S.picked?S.area:'Nothing chosen',S.picked?'1280×720':'Choose a game',S.picked?rows('every','skip')+act('forget','Another game',{i:'area'})+act('stop',S.stopped?'Start again':'Stop',{i:S.stopped?'play':'stop'}):chooser('Which window?'),S.picked],
      ['read','Read','eye',S.picked?`<span lang="ja">${LINES[i].ja}</span>`:'—','Japanese, 0.05 s',rows('from','type'),!dead],
      ['turn','Translate','globe',S.picked?esc(tr(i)):'—',`${S.quality}, ${QSEC[S.quality]} s`,rows('into','quality','card','online'),!dead],
      ['show','Show','bubble',hid?'Boxes hidden':S.style,`${S.size}% text`,rows('size','opacity','style','colours'),!dead&&!hid] ];
    return `<main><div class="bar">${status()}</div><ol class="flow">${st.map(([k,n,ico,v,d,s,ok])=>`<li class="${ok?'ok':'off'}"><button type="button" class="step" data-nav="step" data-v="${k}" aria-expanded="${S.open.step===k}">${ic(ico)}<strong>${n}</strong><span class="v">${v}</span><small>${d}</small><i class="tick">${ic(ok?'check':'x')}</i></button>${k==='turn'&&S.picked?(S.edit===i?editor(i):act('edit','Correct this',{v:i,i:'edit',c:'b lnk'})):''}${S.open.step===k||(k==='see'&&!S.picked)?`<div class="more">${s}</div>`:''}</li>`).join('')}</ol></main><div class="bar foot">${ctl({words:wide(m)})}${wide(m)?act('stop',S.stopped?'Start':'Stop',{i:'stop'}):''}</div>`; }});

// 10 ----------------------------------------------------------------- one sentence says it all
const word = (a, v, t) => `<button type="button" class="wd" data-a="${a}"${v!=null?` data-v="${esc(v)}"`:''}>${t}</button>`;
D.push({id:'say', name:'One sentence', idea:'All that matters, written as a sentence you can read aloud. Press an underlined word and it changes to the next choice.',
  from:'Shortcuts, IFTTT, natural-language forms', good:'Understood at once by someone who has never seen it.', bad:'Hard to translate: word order differs in lenslate’s six window languages.',
  l:['#ffd84f','#fff3c4','#1d1800','#4f4300','#d9b429','#75640a','#1d1800','#ffe88f','#1d1800'], d:['#221c00','#352c05','#ffeca3','#d3be6c','#584a10','#a08a35','#ffdf6b','#221c00','#ffe58a'],
  body(m) {
    if (m === 'strip' && S.picked) return `<div class="mini"><p class="cur">${esc(tr(latest()))}</p><p class="sent">${word('now',null,'Translate')} ${word('auto',null,S.auto?'by itself':'when I ask')} and ${word('boxes',null,S.boxes?'show':'hide')} boxes ${word('expand',null,'…more')}</p></div>`;
    if (small(m)) return mini();
    if (!S.picked) return `<main><p class="sent">Translate ${word('choose',null,'which window?')}</p>${chooser('These are open')}</main>`;
    const nq = {Quick:'Balanced',Balanced:'Detailed',Detailed:'Quick'}[S.quality], q = {Quick:'quickly',Balanced:'naturally',Detailed:'as well as it can'}[S.quality];
    return `<main><p class="sent">Translate ${word('forget',null,S.area)} into ${word('into',S.into==='English'?'Português':'English',S.into)}, ${word('quality',nq,q)}, ${word('auto',null,S.auto?'by itself':'only when I ask')}, and ${word('boxes',null,S.boxes?'show':'hide')} the boxes ${word('style',S.style==='Over the text'?'Above the text':'Over the text',S.style.toLowerCase())} with ${word('size',S.size>=130?80:S.size+20,S.size<100?'small':S.size>100?'large':'normal')} letters.</p>
      <div class="cur2">${status()}${newest()}${S.edit==null?tools(latest(),m!=='min'):''}</div><div class="row">${mainBtn()}${act('stop',S.stopped?'Start':'Stop',{i:'stop'})}${nav('w','all','Everything else',{i:'gear'})}</div>${sheet('w','all','Everything else',rows('from','size','opacity','colours','every','type','card','keys','online','theme')+`<ul class="lines">${past()}</ul>`)}</main>`; }});

// 11 ----------------------------------------------------------------- small first
D.push({id:'drawer', name:'Growing strip', idea:'Designed from the smallest size up. The strip is the app; the more room you give it, the more drawers stand open beside it.',
  from:'Winamp, the iPhone’s Dynamic Island, Spotify miniplayer', good:'Never loses the line or the controls, at any size.', bad:'At full size it is a row of panels without a clear main one.',
  l:['#e9eef0','#ffffff','#142026','#4d5c64','#ccd6da','#6e7f88','#005f73','#ffffff','#005f73'], d:['#10181c','#1b262b','#edf4f6','#a7b8bf','#33424a','#80929b','#6fcfe3','#00252e','#8adaea'],
  body(m) {
    if (small(m)) return mini();
    const k = S.open.d || 'lines', cols = {lines:['Lines','list',`<ul class="lines">${past({skip:1})||'<li class="none">Earlier lines collect here.</li>'}</ul>`], look:['Look','text',rows('size','opacity','style','colours','theme')], lang:['Language','globe',rows('from','into','quality','every','type')+`<div class="row">${act('forget','Another game')}${act('stop',S.stopped?'Start again':'Stop')}</div>`]};
    return `<div class="head"><div class="bar">${status()}<span class="sp"></span>${S.picked&&S.edit==null?act('edit','',{v:latest(),i:'edit',c:'sq',name:'Correct this line'}):''}${act('shrink','',{i:'down',c:'sq',name:'Shrink to the strip'})}</div>${S.picked?newest():chooser()}${S.picked&&S.edit==null?`<div class="row">${ctl({words:false})}</div>`:''}</div>
    ${!S.picked?'':wide(m)?`<div class="cols">${Object.values(cols).map(c=>`<section><h3>${c[0]}</h3>${c[2]}</section>`).join('')}</div>`:`<nav class="tabs">${Object.entries(cols).map(([v,c])=>nav('d',v,c[0],{tab:1,c:'tab',i:c[1]})).join('')}</nav><main>${cols[k][2]}</main>`}`; }});

// 12 ----------------------------------------------------------------- learn from it
D.push({id:'study', name:'Study desk', idea:'For players who are learning. The line is cut into words with their reading and meaning; press a word to keep it.',
  from:'Yomitan, Duolingo, Language Reactor', good:'Turns play time into vocabulary.', bad:'Too much for someone who only wants the story.',
  l:['#faf0f5','#ffffff','#2b1021','#6b4c5f','#ebd3e0','#91708a','#86205c','#ffffff','#86205c'], d:['#1e1018','#2c1b25','#fbeef5','#c8a9ba','#4a3040','#9c7b8e','#ff9fd0','#3d0525','#ffb1d9'],
  body(m) {
    if (small(m)) return m === 'tiny' ? mini() : mini({top:`<div class="gl">${LINES[latest()].w.map(([w,r,e])=>`<span><b lang="ja">${w}</b><small>${e}</small></span>`).join('')||curline()}</div>`});
    if (!S.picked) return `<main>${chooser()}</main>`;
    const i = latest();
    return `<main><section class="card"><div class="bar">${status()}</div><div class="words">${LINES[i].w.map(([w,r,e])=>`<button type="button" class="w" data-a="word" data-v="${w}" aria-pressed="${S.words.includes(w)}"><small>${r}</small><strong lang="ja">${w}</strong><span>${e}</span>${S.words.includes(w)?ic('star'):''}</button>`).join('')}</div>${newest()}${S.edit==null?tools(i,m!=='min'):''}</section>
      <aside>${nav('w','words',`My words (${S.words.length})`,{i:'star'})}${nav('w','set','Settings',{i:'gear'})}${sheet('w','words','My words',S.words.length?`<ul class="lines">${S.words.map(w=>`<li class="ln"><b lang="ja">${w}</b></li>`).join('')}</ul>`:'<p class="none">Press a word above to keep it here.</p>')}${sheet('w','set','Settings',rows('style','size','opacity','into','quality','every','theme')+`<div class="row">${act('forget','Another game')}${act('stop',S.stopped?'Start again':'Stop')}</div>`)}${!S.open.w&&wide(m)?`<h3>Earlier</h3><ul class="lines">${past({skip:1})}</ul>`:''}</aside></main><div class="bar foot">${ctl({words:wide(m)})}</div>`; }});

// 13 ----------------------------------------------------------------- the merge
D.push({id:'best', name:'Line first', best:1, idea:'The recommended merge. The newest line is always on top, the same three controls always at the bottom, and all six pages keep the names they have now.',
  from:'Growing strip, Tidy desktop, Story log, Point and change, Ask for it', good:'Reads at every size, keeps today’s habits, and undoes any change.', bad:'Less striking than Reader or One sentence. That is deliberate.',
  l:['#f2f4f7','#ffffff','#18202a','#525d6b','#d7dde4','#727e8c','#1d5fae','#ffffff','#1d5fae'], d:['#171b21','#22282f','#f1f4f7','#aab4c0','#38414c','#828e9c','#7db7f5','#04203f','#93c4f8'],
  body(m) {
    if (small(m)) return `<div class="mini">${S.picked?`<p class="cur">${ic(state()[0])}<span>${S.toast?esc(S.toast.t):esc(tr(latest()))}</span></p>`:`<p class="cur"><span>Choose a game to start.</span></p>`}<div class="row">${resume()||act('now','',{c:'sq pri',i:'refresh',name:'Translate now'})}${S.picked?sw('auto','Auto',S.auto,{words:false})+sw('boxes','Boxes',S.boxes,{words:false}):''}<span class="sp"></span>${S.toast?.u&&m==='strip'?act('undo','',{c:'sq',i:'undo',name:'Undo'}):''}${act('expand','',{c:'sq',i:'expand',name:'Open the whole window'})}</div></div>`;
    const all = {play:['Play','play'],pics:['Pictures','pic'],games:['Games','game'],saved:['Saved','book'],down:['Downloads','load'],set:['Settings','gear'],more:['More','more']};
    const p = wide(m) && S.open.page === 'more' ? 'play' : S.open.page || 'play', few = ['play','games','saved','set','more'];    // all six pages when wide; Pictures and Downloads under More when narrow
    const tabs = (wide(m) ? Object.keys(all).slice(0,6) : few).map(v=>nav('page',v,all[v][0],{i:all[v][1],tab:1,c:'tab',on:v===p||v==='more'&&!few.includes(p)})).join('');
    const more = `<div class="choose">${[['pics','Translate a folder of screenshots or comics'],['down','Languages, models and voices']].map(([v,t])=>nav('page',v,`<strong>${all[v][0]}</strong><small>${t}</small>`,{i:all[v][1],tab:1,c:'pick'})).join('')}</div>`;
    const i = latest(), q = S.q.toLowerCase(), hit = k => !q || q.split(/\s+/).every(w => (set[k]()[0]+' '+(set[k]()[2]||'')+' '+({size:'font bigger smaller letters',opacity:'transparent see-through',quality:'speed model better',into:'language target',every:'auto timing interval',type:'typewriter',keys:'shortcuts hotkeys',theme:'dark night light',style:'above over learn',card:'gpu memory'}[k]||'')).toLowerCase().includes(w));
    const grp = [['The boxes in your game',['size','opacity','style','colours']],['Language and quality',['from','into','quality','card']],['While you play',['every','type','remember','skip','keys']],['This window and privacy',['theme','online']]];
    const settings = `<div class="ask">${ic('search')}<input id="q" value="${esc(S.q)}" placeholder="Find a setting" aria-label="Find a setting" autocomplete="off"></div>${grp.map(([n,ks])=>{const r=ks.filter(hit);return r.length?`<h4>${n}</h4>${n.startsWith('The boxes')&&!wide(m)?`<p class="prev" style="--bz:${S.size/100};--bo:${S.opacity}%"><span class="${S.colours==='High contrast'?'hc':''}">${esc(tr(i))}</span></p>`:''}${rows(...r)}`:''}).join('')||''}${grp.every(([,ks])=>!ks.some(hit))?`<p class="none">No setting called “${esc(S.q)}”. Try size, language or auto.</p>`:''}<div class="row">${act('stop',S.stopped?'Start again':'Stop and free memory',{i:S.stopped?'play':'stop'})}</div>`;
    const adj = `<div class="row">${act('stop',S.stopped?'Start again':'Stop',{i:S.stopped?'play':'stop'})}${act('forget','Another game',{i:'area'})}</div>${rows('size','quality','opacity','into')}`;
    const play = !S.picked ? chooser() : `<section class="card"><div class="bar">${status()}${wide(m)?'':nav('w','adj','Adjust',{i:'gear',c:'b lnk'})}</div>${newest()}${S.edit==null?tools(i,m!=='min'):''}</section>${!wide(m)&&S.open.w==='adj'?`<section class="sheet" aria-label="Adjust">${adj}</section>`:`<ul class="lines">${past({skip:1})}</ul>`}`;
    const now = `<aside><h3>${S.area}</h3>${adj}</aside>`;
    return `<nav class="tabs">${tabs}</nav><main>${p==='play'?play:p==='games'?chooser('Your games and windows'):p==='saved'?`<h3>Saved wording</h3><ul class="lines">${past()}</ul>`:p==='pics'?pictures():p==='down'?downloads():p==='more'?more:settings}</main>${wide(m)&&p==='play'&&S.picked?now:''}<div class="bar foot">${ctl({words:m!=='min'})}</div>`; }});
