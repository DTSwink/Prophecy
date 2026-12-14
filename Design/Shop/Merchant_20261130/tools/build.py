"""Assemble ui/index.html (the font is inlined so the page needs nothing from outside)."""
import base64, json
font = base64.b64encode(open('fonts/node_modules/@fontsource/crimson-text/files/crimson-text-latin-600-normal.woff2', 'rb').read()).decode()
meta = json.load(open('ui/assets/meta.json'))
HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prophecy shop screen</title>
<link rel="icon" href="data:,">
<style>
/* VOICE a merchant's board in a game: quiet, warm, nothing on it that is not in the reference
   IDEA the reference painting itself, taken apart into layers: world, board, selection plaque, coins; live lettering on top
   PICTURE the item for sale as a real 3D object on the bare sunlit wall, turned by dragging
   COLOUR all from the reference: lacquer red, gilt, parchment, ink brown #47200b
   TYPE Crimson Text Semibold, the closest face to the reference's lettering, set on the reference's own baselines
   LAYOUT a fixed 1269 x 952 stage (the reference's size) scaled to the window; Tune sits outside the board */
@font-face{font-family:"Shop Serif";src:url(data:font/woff2;base64,__FONT__) format("woff2");font-weight:600;font-display:block;ascent-override:94.921875%;descent-override:35.05859375%;line-gap-override:0%}
:root{--k:1;--ink:#47200b}
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{background:#17100b;overflow:hidden;font-family:"Shop Serif",Garamond,Georgia,serif;color:var(--ink);user-select:none;-webkit-user-select:none}
#stage{position:fixed;left:50%;top:50%;width:1269px;height:952px;margin:-476px 0 0 -634.5px;transform:scale(var(--k));transform-origin:50% 50%}
#world{position:absolute;left:-50%;top:-50%;width:200%;height:200%;background:#17100b url(world.jpg) center/100% 100% no-repeat}
#wall{position:absolute;left:400px;top:103px;width:816px;height:754px;background:#f3d9b3 url(wall.webp) 0 0/100% 100% no-repeat}
#view{position:absolute;left:408.8px;top:111.3px;width:798.4px;height:736.7px;display:block;cursor:grab;touch-action:none;outline:none;opacity:0;transition:opacity .18s ease}
#view.on{opacity:1}
#view.drag{cursor:grabbing}
#plate,#ref{position:absolute;left:0;top:0;width:1269px;height:952px;display:block;pointer-events:none}
#ref{opacity:0}
.spr{position:absolute;display:block;pointer-events:none}
#cart{left:__CTX__px;top:0;width:__CTW__px;height:__CTH__px;transform:translateY(__CTY__px);transition:transform .2s cubic-bezier(.3,.8,.3,1)}
/* lettering: every line is placed by its baseline (the script sets top from the font's own metrics) */
.t{position:absolute;margin:0;line-height:1;white-space:nowrap;font-weight:__WT__;-webkit-text-stroke:__STK__px currentColor;font-kerning:normal;font-variant-numeric:lining-nums;-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
#rows{position:absolute;left:0;top:0;margin:0;padding:0;list-style:none}
#rows li{cursor:pointer;font-size:__FS__px;transition:color .15s}
#rows li::before{content:"";position:absolute;left:-58px;right:-40px;top:-12px;bottom:-12px}   /* a whole-row click area */
#rows li:hover:not(.sel){color:#7a3410}
#qty{font-size:__QFS__px;-webkit-text-stroke-width:.12px;width:150px;text-align:center}
#price{font-size:__PFS__px;-webkit-text-stroke-width:.2px}
#gold{font-size:__GFS__px;-webkit-text-stroke-width:.06px}
.hit{position:absolute;border:0;padding:0;margin:0;background:none;cursor:pointer;font:inherit;color:inherit;-webkit-tap-highlight-color:transparent}
.hit::after{content:"";position:absolute;inset:4px;border-radius:5px;box-shadow:0 0 10px 3px rgba(255,205,110,.8);opacity:0;transition:opacity .12s}
.hit:hover::after{opacity:1}
.hit:active::after{background:rgba(110,54,10,.16);box-shadow:none;opacity:1}
#dn{left:482px;top:763px;width:72px;height:62px}#up{left:672px;top:763px;width:71px;height:62px}
#buy{left:802px;top:761px;width:366px;height:67px}
#buy::after{inset:5px 4px;border-radius:0;box-shadow:none;background:rgba(255,236,190,.26);clip-path:polygon(0 50%,7% 0,93% 0,100% 50%,93% 100%,7% 100%)}
#buy:active::after{background:rgba(110,54,10,.14)}
#buy.no #price{animation:no .3s}
#price.poor{color:#9a2416}
@keyframes no{25%{transform:translateX(-5px)}50%{transform:translateX(4px)}75%{transform:translateX(-2px)}}
#delta{font-size:24px;color:#8a2a14;opacity:0;pointer-events:none}
#delta.go{animation:rise 1.1s ease-out}
@keyframes rise{0%{opacity:0;transform:translateY(6px)}15%{opacity:1}100%{opacity:0;transform:translateY(-30px)}}
:focus-visible{outline:2px solid #fff3c4;outline-offset:3px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
/* prototype controls, outside the board */
#tune{position:fixed;z-index:5;right:10px;top:10px;width:286px;font:14px/1.35 system-ui,-apple-system,"Segoe UI",sans-serif;color:#efe6d6;background:rgba(14,10,8,.9);border:1px solid rgba(255,230,190,.16);border-radius:10px;user-select:auto}
#tune:not([open]){width:auto;opacity:.55;background:rgba(14,10,8,.6)}#tune:not([open]):hover{opacity:1}
#tune summary{cursor:pointer;padding:6px 12px;font-weight:600;font-size:13px;list-style:none;text-align:right}
#tune summary::-webkit-details-marker{display:none}
#tune .rows{padding:2px 14px 14px;display:grid;gap:9px;max-height:calc(100vh - 60px);overflow:auto}
#tune label{display:grid;grid-template-columns:1fr auto;gap:2px 8px;align-items:center}
#tune label input[type=range]{grid-column:1/-1;width:100%;accent-color:#d7a84a}
#tune output{color:#d9c9a8;font-variant-numeric:tabular-nums}
#tune label.chk{grid-template-columns:auto 1fr;justify-content:start}
#tune .pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#tune button{font:inherit;color:#efe6d6;background:#2a211a;border:1px solid rgba(255,255,255,.2);border-radius:6px;padding:6px 10px;cursor:pointer}
#tune button:hover{background:#3a2e24}#tune button:disabled{opacity:.45;cursor:default}
#tune .note{font-size:12.5px;color:#b8a88c}
@media (prefers-reduced-motion:reduce){#cart,#view{transition:none}}
</style>
</head>
<body>
<main id="stage" aria-label="Merchant">
  <div id="world" aria-hidden="true"></div>
  <div id="wall" aria-hidden="true"></div>
  <canvas id="view" role="img" aria-label="The selected item. Drag to turn it."></canvas>
  <img id="plate" src="plate.webp" alt="" draggable="false">
  <img id="cart" class="spr" src="cartouche.webp" alt="" draggable="false">
  <ul id="rows" role="listbox" aria-label="Items for sale"></ul>
  <img id="coinS" class="spr" src="coin_s.webp" alt="" draggable="false" style="width:__CSW__px;height:__CSH__px;top:__CSY__px">
  <p id="gold" class="t" aria-live="polite"><span class="sr">Gold </span><span id="goldv">1,240</span></p>
  <p id="delta" class="t" aria-hidden="true"></p>
  <button id="dn" class="hit" aria-label="Less"></button>
  <p id="qty" class="t" aria-live="polite">1</p>
  <button id="up" class="hit" aria-label="More"></button>
  <button id="buy" class="hit" aria-label="Buy"></button>
  <img id="coinL" class="spr" src="coin_l.webp" alt="" draggable="false" style="width:__CLW__px;height:__CLH__px;top:__CLY__px">
  <p id="price" class="t" style="pointer-events:none">95</p>
  <img id="ref" src="ref.webp" alt="" draggable="false">
</main>

<details id="tune">
  <summary>Tune</summary>
  <div class="rows">
    <label for="t-scale">Board size <output id="o-scale"></output><input id="t-scale" type="range" min=".5" max="1.6" step=".01"></label>
    <label for="t-ref">Show the reference on top <output id="o-ref"></output><input id="t-ref" type="range" min="0" max="1" step=".01"></label>
    <label class="chk" for="t-clay"><input id="t-clay" type="checkbox"> Clay view (no textures)</label>
    <label class="chk" for="t-spin"><input id="t-spin" type="checkbox"> Turn slowly on its own</label>
    <label for="t-shadow">Shadow under the object <output id="o-shadow"></output><input id="t-shadow" type="range" min="0" max="2" step=".01"></label>
    <label for="t-expo">Object brightness <output id="o-expo"></output><input id="t-expo" type="range" min=".5" max="1.8" step=".01"></label>
    <label for="t-objY">Move the object up or down <output id="o-objY"></output><input id="t-objY" type="range" min="-200" max="200" step="1"></label>
    <label for="t-goldX">Slide the balance left or right <output id="o-goldX"></output><input id="t-goldX" type="range" min="-200" max="0" step="1"></label>
    <label class="chk" for="t-goldSwap"><input id="t-goldSwap" type="checkbox"> Coin after the amount</label>
    <div class="note">Drag the object to turn it, scroll over it to zoom, double-click to put it back. ↑ ↓ or W S choose · ← → or A D amount · Enter or E buys · R refills the purse.</div>
    <div class="pair"><button id="t-save" type="button">Save</button><button id="t-back" type="button">Reset to save</button></div>
    <div class="note" id="t-savednote"></div>
    <button id="t-reset" type="button">Reset to defaults</button>
  </div>
</details>

<script src="viewer.js"></script>
<script>
{
const $ = s => document.querySelector(s);
const root = document.documentElement.style;
/* x = where the line starts, y = its baseline, ls = letter spacing; all measured on the reference */
const ITEMS = __ITEMS__;
const START_GOLD = 1240;
let sel = 2, qty = 1, gold = START_GOLD;
const left = Object.fromEntries(ITEMS.map(i => [i.id, i.stock]));
const owned = Object.fromEntries(ITEMS.map(i => [i.id, 0]));
const DEF = {v: 1, scale: 1, ref: 0, clay: false, spin: false, shadow: 1, expo: 1, objY: -79, goldX: -7, goldSwap: false};   // the approved look (Nov 30)
let S = {...DEF};
try { Object.assign(S, JSON.parse(localStorage.getItem('prophecy-shop2') || '{}')); } catch (e) {}
function clean(o) { const out = {...DEF}; for (const k in DEF) if (o && typeof o[k] === typeof DEF[k] && (typeof DEF[k] !== 'number' || isFinite(o[k]))) out[k] = o[k]; return out; }
S = clean(S); S.ref = 0;

const rowsEl = $('#rows'), fmt = n => n.toLocaleString('en-US');
rowsEl.innerHTML = ITEMS.map((it, i) => `<li class="t" role="option" id="opt-${i}" data-i="${i}" style="left:${it.x}px;letter-spacing:${it.ls}px;word-spacing:${it.ws || 0}px">${it.name.replace(/(\(.+\))$/, `<span style="letter-spacing:${it.ls2 || 0}px">$1</span>`)}</li>`).join('');
const rowEls = [...rowsEl.children];

/* baseline placement: find where this font's baseline falls inside a line box of height 1em */
/* baseline inside a 1em line box, fixed by the metrics pinned in @font-face (it used to be measured on the page,
   which reads 0 when the page loads while its frame is hidden and dropped every line of text) */
const BASE = 0.79;
const mctx = document.createElement('canvas').getContext('2d');
function width(text, px, ls) { mctx.font = `__WT__ ${px}px "Shop Serif"`; return mctx.measureText(text).width + ls * text.length; }
const GEO = __GEO__;
const COIN = {l: 9, r: 46};   // where the coins sit inside the coin picture (px from its left edge)
function place() {
  rowEls.forEach((li, i) => { li.style.top = (ITEMS[i].y - BASE * __FS__) + 'px'; });
  $('#qty').style.top = (GEO.qtyY - BASE * GEO.qfs) + 'px'; $('#qty').style.left = (540 + (GEO.qtyDx || 0)) + 'px';
  $('#price').style.top = (GEO.priceY - BASE * GEO.pfs) + 'px';
  $('#gold').style.top = (GEO.goldY - BASE * GEO.gfs) + 'px';
}
function layout() {
  const k = Math.min(innerWidth / 1269, innerHeight / 952) * S.scale;
  root.setProperty('--k', k.toFixed(4));
  $('#ref').style.opacity = S.ref;
  if (GEO.goldW) setGold(gold);
  if (viewer) { viewer.resize(798.4 * k, 736.7 * k, Math.min(window.devicePixelRatio || 1, 2400 / (798.4 * k))); viewer.setClay(S.clay); viewer.setSpin(S.spin ? 0.5 : 0); viewer.setLook({exposure: S.expo, shadow: S.shadow, shiftY: S.objY}); }
}
function maxQty() { const it = ITEMS[sel]; return Math.max(1, Math.min(left[it.id], Math.floor(gold / it.price))); }
function render() {
  const it = ITEMS[sel];
  rowEls.forEach((li, i) => { li.classList.toggle('sel', i === sel); li.setAttribute('aria-selected', i === sel); });
  rowsEl.setAttribute('aria-activedescendant', 'opt-' + sel);
  $('#cart').style.transform = `translateY(${it.y - GEO.cartBase}px)`;
  qty = Math.max(1, Math.min(qty, maxQty()));
  $('#qty').textContent = qty;
  const out = left[it.id] <= 0, total = it.price * qty, poor = total > gold;
  const ptxt = out ? 'Sold out' : fmt(total), pEl = $('#price'); pEl.textContent = ptxt; pEl.classList.toggle('poor', poor && !out);
  /* the coin and the figure stay centred together in the price plaque, as "coin 95" is in the reference */
  const w = width(ptxt, GEO.pfs, 0), d = (w - GEO.priceW) / 2;
  pEl.style.left = ((out ? GEO.priceMid - w / 2 : GEO.priceX - d)) + 'px';
  $('#coinL').style.left = (GEO.coinLX - d) + 'px'; $('#coinL').style.visibility = out ? 'hidden' : 'visible';
  setGold(gold);
  $('#buy').setAttribute('aria-label', out ? `${it.name}, sold out` : `Buy ${qty} ${it.name} for ${fmt(total)} gold` + (poor ? ', not enough gold' : ''));
}
function setGold(v) {
  const t = fmt(v), w = width(t, GEO.gfs, 0);
  /* the balance group ends at goldR (+ the slide); the coin goes before or after the amount, same gap either way */
  const gap = (GEO.goldR - GEO.goldW) - (GEO.coinSX + COIN.r), span = (COIN.r - COIN.l) + gap + w;
  const R = Math.max(GEO.goldR + S.goldX, 70 + span);   // never past the panel's left edge
  let tr;
  if (S.goldSwap) { $('#coinS').style.left = (R - COIN.r) + 'px'; tr = R - (COIN.r - COIN.l) - gap; }
  else { tr = R; $('#coinS').style.left = (R - w - gap - COIN.r) + 'px'; }
  $('#goldv').textContent = t; $('#gold').style.left = (tr - w) + 'px'; GEO.goldTR = tr;
}
function select(i) { i = (i + ITEMS.length) % ITEMS.length; if (i === sel) return; sel = i; qty = 1; render(); showItem(); snap(); }
function setQty(q) { qty = q; render(); }
function nope() { const b = $('#buy'); b.classList.remove('no'); void b.offsetWidth; b.classList.add('no'); }
function buy() {
  const it = ITEMS[sel], total = it.price * qty;
  if (total > gold || left[it.id] <= 0) { nope(); return; }
  const from = gold; gold -= total; owned[it.id] += qty; left[it.id] -= qty;
  const d = $('#delta'); d.textContent = '−' + fmt(total); d.style.left = (GEO.goldTR - width('−' + fmt(total), 24, 0)) + 'px'; d.style.top = (GEO.goldY - 50) + 'px';
  d.classList.remove('go'); void d.offsetWidth; d.classList.add('go');
  qty = 1; render(); setGold(from);
  const t0 = performance.now(), tick = t => { const p = Math.min(1, (t - t0) / 420); setGold(Math.round(from + (gold - from) * (1 - Math.pow(1 - p, 3)))); if (p < 1) requestAnimationFrame(tick); };
  requestAnimationFrame(tick); snap();
}

/* ---------- the 3D view ---------- */
let viewer = null; const view = $('#view');
try { viewer = ShopViewer.create(view, {base: 'models/', onState(s) { if (s === 'ready') view.classList.add('on'); }}); } catch (e) { viewer = null; }
let showT = 0;
function showItem() {
  if (!viewer) return; const it = ITEMS[sel];
  view.classList.remove('on'); clearTimeout(showT);
  showT = setTimeout(() => viewer.show(it.id, it.view), 120);
}

/* ---------- input ---------- */
rowsEl.addEventListener('click', e => { const li = e.target.closest('li'); if (li) select(+li.dataset.i); });
$('#dn').addEventListener('click', () => setQty(qty - 1));
$('#up').addEventListener('click', () => setQty(qty + 1));
$('#buy').addEventListener('click', buy);
addEventListener('wheel', e => {
  const r = $('#stage').getBoundingClientRect(), k = r.width / 1269, x = (e.clientX - r.left) / k, y = (e.clientY - r.top) / k;
  if (x > 52 && x < 402 && y > 100 && y < 860) { e.preventDefault(); select(sel + Math.sign(e.deltaY)); }
  else if (x > 470 && x < 760 && y > 745 && y < 842) { e.preventDefault(); setQty(qty - Math.sign(e.deltaY)); }
}, {passive: false});
addEventListener('keydown', e => {
  if (e.target.closest && e.target.closest('#tune')) return;
  const k = e.code;
  if (k === 'ArrowUp' || k === 'KeyW') { e.preventDefault(); select(sel - 1); }
  else if (k === 'ArrowDown' || k === 'KeyS') { e.preventDefault(); select(sel + 1); }
  else if (k === 'ArrowLeft' || k === 'KeyA') { e.preventDefault(); setQty(qty - 1); }
  else if (k === 'ArrowRight' || k === 'KeyD') { e.preventDefault(); setQty(qty + 1); }
  else if (k === 'Enter' || k === 'KeyE') { e.preventDefault(); buy(); }
  else if (k === 'KeyR') { gold = START_GOLD; ITEMS.forEach(i => { owned[i.id] = 0; left[i.id] = i.stock; }); render(); snap(); }
});
addEventListener('pointerdown', e => { if (!e.target.closest('#tune')) $('#tune').open = false; });
addEventListener('resize', layout);

/* ---------- tune panel ---------- */
const pct = v => Math.round(v * 100) + '%';
const FMT = {scale: pct, ref: pct, shadow: pct, expo: pct, objY: v => (v > 0 ? '+' : '') + Math.round(v) + ' px', goldX: v => (v > 0 ? '+' : '') + Math.round(v) + ' px'}, CHK = ['clay', 'spin', 'goldSwap'];
function save() { try { localStorage.setItem('prophecy-shop2', JSON.stringify(S)); } catch (e) {} pushDb(); }
function sync() { for (const k in FMT) { $('#t-' + k).value = S[k]; $('#o-' + k).textContent = FMT[k](S[k]); } for (const k of CHK) $('#t-' + k).checked = S[k]; }
for (const k in FMT) $('#t-' + k).addEventListener('input', e => { S[k] = +e.target.value; $('#o-' + k).textContent = FMT[k](S[k]); layout(); if (k !== 'ref') save(); });
for (const k of CHK) $('#t-' + k).addEventListener('change', e => { S[k] = e.target.checked; layout(); save(); });
$('#t-reset').addEventListener('click', () => { S = {...DEF}; sync(); layout(); save(); });
let SAVED = null;
try { const o = JSON.parse(localStorage.getItem('prophecy-shop2-saved') || 'null'); if (o && typeof o === 'object') SAVED = o; } catch (e) {}
function savedNote() {
  $('#t-back').disabled = !SAVED;
  $('#t-savednote').textContent = SAVED && SAVED.at ? 'Saved ' + new Date(SAVED.at).toLocaleString([], {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}) : 'Nothing saved yet';
}
$('#t-save').addEventListener('click', () => {
  SAVED = {...S, ref: 0, at: new Date().toISOString()};
  try { localStorage.setItem('prophecy-shop2-saved', JSON.stringify(SAVED)); } catch (e) {}
  if (dbRef) dbBusy = dbBusy.then(() => dbRef.doc('settings/saved').set({...SAVED, look: 2})).catch(() => {});
  savedNote(); const b = $('#t-save'); b.textContent = 'Saved ✓'; clearTimeout(b._t); b._t = setTimeout(() => { b.textContent = 'Save'; }, 1200);
});
$('#t-back').addEventListener('click', () => { if (!SAVED) return; S = clean(SAVED); sync(); layout(); save(); });
let dbRef = null, dbT = 0, dbBusy = Promise.resolve(), dbLast = '';
function pushDb() {
  if (!dbRef) return; clearTimeout(dbT);
  dbT = setTimeout(() => { const b = JSON.stringify(S); if (b === dbLast) return; dbLast = b; dbBusy = dbBusy.then(() => dbRef.doc('settings/current').set({...S, look: 2, savedAt: new Date().toISOString()})).catch(() => {}); }, 600);
}
(async () => { try { const db = await window.claude?.use?.('db'); if (!db) return; dbRef = db; pushDb(); } catch (e) {} })();

function snap() { window.claude?.hot?.snapshot?.({sel, gold, owned, left}); }
function start(data) {
  if (data && typeof data.gold === 'number') { sel = Math.max(0, Math.min(ITEMS.length - 1, data.sel | 0)); gold = data.gold; Object.assign(owned, data.owned || {}); Object.assign(left, data.left || {}); }
  GEO.goldW = 67.515; GEO.priceW = 45.0; place(); sync(); savedNote(); layout(); render(); showItem();
  if (viewer) setTimeout(() => ITEMS.forEach((it, i) => setTimeout(() => viewer.preload(it.id, it.view), 400 * i)), 1500);
}
const go = d => (document.fonts && document.fonts.load ? document.fonts.load('__WT__ 34px "Shop Serif"').catch(() => {}) : Promise.resolve()).then(() => start(d));
if (window.claude?.hot?.ready) window.claude.hot.ready(go); else go(null);
/* widths come from the font: redraw once it is surely in, and whenever the page becomes visible */
const redo = () => { try { place(); render(); } catch (e) {} };
if (document.fonts) { document.fonts.ready.then(redo); document.fonts.addEventListener?.('loadingdone', redo); }
document.addEventListener('visibilitychange', redo);
window.__shop = {ITEMS, GEO, viewer, select};
}
</script>
</body>
</html>
'''
CFG = json.load(open('layout.json')); CFG['geo']['cartBase'] = CFG['items'][2]['y'] - meta['cartouche'][1]
ct = meta['cartouche']; cs = meta['coin_s']; cl = meta['coin_l']
rep = {'__FONT__': font, '__WT__': str(CFG['wt']), '__FS__': str(CFG['fs']), '__ITEMS__': json.dumps(CFG['items']), '__GEO__': json.dumps(CFG['geo']),
       '__STK__': str(CFG.get('stroke', 0)), '__QFS__': str(CFG['geo']['qfs']), '__PFS__': str(CFG['geo']['pfs']), '__GFS__': str(CFG['geo']['gfs']), '__CTX__': str(ct[0]), '__CTW__': str(ct[2] - ct[0]), '__CTH__': str(ct[3] - ct[1]), '__CTY__': str(ct[1]),
       '__CSW__': str(cs[2] - cs[0]), '__CSH__': str(cs[3] - cs[1]), '__CSY__': str(cs[1]), '__CLW__': str(cl[2] - cl[0]), '__CLH__': str(cl[3] - cl[1]), '__CLY__': str(cl[1])}
for k, v in rep.items(): HTML = HTML.replace(k, v)
open('ui/index.html', 'w').write(HTML); print('index.html', len(HTML) // 1024, 'KB')
