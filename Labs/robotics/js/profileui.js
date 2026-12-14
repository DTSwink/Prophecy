// lab/robotics: the Profile panel (top bar: Profile), the editor of js/profile.js. Hit / Always: a 2D front view of the
// colliders (a symmetric schematic, the colliders apart); a click selects a body, a double-click it and every body below
// it, and opens the body's sliders (the clicked body's values; an edit sets every selected body, and a limb's mirror). Misc (bottom): the other settings.
// Edits apply live; Save stores them ('profile'), Reset goes back to the last save (the popup's: its bodies only). The
// big checkbox (stored at once): the Profile on, superseding Options > Reaction.
import * as M from './math.js';
import { profile, setProfile, profileState, profileBodies, unrealAlways, bodiesBelow, hasJoint, BODY_FIELDS, MISC_UI, MISC_DEFAULTS } from './profile.js';
import { PROFILE_POSE } from './profilepose.js';

export function initProfileUI(ctx) {
  const { $, store, physics, rig, apply } = ctx;  // apply(): the sim and the root settings follow the profile
  const P = profile, U = unrealAlways(), names = profileBodies();
  const clone = (o) => JSON.parse(JSON.stringify(o)), same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const fmt = (v) => String(Math.round(v * 1000) / 1000), esc = (s) => String(s).replace(/"/g, '&quot;');
  const show = (v) => (typeof v === 'boolean' ? (v ? 'on' : 'off') : Array.isArray(v) ? v.join(' ') : fmt(v));
  let saved = profileState(), tab = ['hit', 'always', 'misc'].includes(store.get('pfTab', 'always')) ? store.get('pfTab', 'always') : 'always';
  let sel = [], root = null;  // the selected bodies, the clicked one

  // ---- the 2D body: a symmetric front-view schematic, the colliders apart. Every body keeps its collider's size seen
  // from the front (its extent along its bone and across it, from the physics asset on the idle pose); the trunk is a
  // stack of bands at its real heights, the clavicles beside the chest, the arms down at 40 degrees, the legs below the
  // pelvis; the left side is laid out, the right side is its mirror. cm, y down; the character's left on the right.
  const GAP = 2.2;
  const shapes = (() => {
    const PP = PROFILE_POSE.P, RR = PROFILE_POSE.R, ix = (n) => rig.names.indexOf(n), pos = (n) => PP[ix(n)];
    let L = M.sub(pos('upperarm_l'), pos('upperarm_r')); L = M.safeNormal([L[0], 0, L[2]]);
    const UP = [0, 1, 0], F = M.safeNormal(M.cross(L, UP));
    // a body's extents (cm) along u and across v (both unit), from its bone's position
    const ext = (n, u, v) => {
      const b = physics.bodies[names.indexOf(n)], o = PP[b.bone], W = (loc) => M.add(o, M.tr(loc, RR[b.bone]));
      let al = [1e9, -1e9], ac = [1e9, -1e9]; const add = (p, r) => { const d = M.sub(p, o), a = M.dot(d, u) * 100, c = M.dot(d, v) * 100; al = [Math.min(al[0], a - r), Math.max(al[1], a + r)]; ac = [Math.min(ac[0], c - r), Math.max(ac[1], c + r)]; };
      for (const s of b.shapes) {
        if (s.kind === 'capsule') { const ax = M.tr(M.quatRotate(s.q, [0, 0, 1]), RR[b.bone]), c = W(s.p); add(M.add(c, M.scale(ax, s.halfLength)), s.radius * 100); add(M.sub(c, M.scale(ax, s.halfLength)), s.radius * 100); }
        else if (s.kind === 'box') { for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) add(W(M.add(s.p, M.quatRotate(s.q, [x * s.half[0], y * s.half[1], z * s.half[2]]))), 0); }
        else add(W(s.p), s.radius * 100);
      }
      return { len: al[1] - al[0], th: ac[1] - ac[0], mid: (al[0] + al[1]) / 2 };
    };
    const limb = (n, to) => { const u = M.safeNormal(M.sub(to, pos(n))), v = M.safeNormal(M.cross(F, u)); return ext(n, u, v); };
    const out = {};
    // the trunk: bands at the colliders' heights, halfway to their neighbours less a gap
    const trunk = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head'].filter((n) => names.includes(n))
      .map((n) => { const e = ext(n, UP, L); return { n, y: pos(n)[1] * 100 + e.mid, h: e.len / 2, w: e.th }; }).sort((a, b) => a.y - b.y);
    trunk.forEach((t, k) => {
      const lo = Math.max(t.y - t.h, k > 0 ? (trunk[k - 1].y + t.y) / 2 + GAP / 2 : -1e9), hi = Math.min(t.y + t.h, k < trunk.length - 1 ? (t.y + trunk[k + 1].y) / 2 - GAP / 2 : 1e9);
      t.lo = lo; t.hi = hi; out[t.n] = rrect([0, (lo + hi) / 2], [1, 0], t.w, hi - lo, t.n === 'head' ? 99 : Math.min(7, (hi - lo) / 2));
    });
    const T = Object.fromEntries(trunk.map((t) => [t.n, t]));
    // the left side: the clavicle beside the chest, the arm from its end at 40 degrees, the leg under the pelvis
    const chest = T.spine_05, cl = limb('clavicle_l', pos('upperarm_l')), clY = Math.min(chest.hi - cl.th / 2, Math.max(chest.lo + cl.th / 2, pos('clavicle_l')[1] * 100));
    const x0 = chest.w / 2 + GAP;
    out.clavicle_l = rrect([x0 + cl.len / 2, clY], [1, 0], cl.len, cl.th, cl.th / 2);
    const chain = (start, ang, parts) => {  // ang: from straight down toward +x; parts: [name, extents]
      const d = [Math.sin(ang), -Math.cos(ang)]; let s = 0;
      for (const [n, e] of parts) { out[n] = rrect([start[0] + d[0] * (s + e.len / 2), start[1] + d[1] * (s + e.len / 2)], d, e.th, e.len, /^(hand|foot)/.test(n) ? 3 : e.th / 2, true); s += e.len + GAP; }
    };
    chain([x0 + cl.len + GAP, clY], 40 * Math.PI / 180, [['upperarm_l', limb('upperarm_l', pos('lowerarm_l'))], ['lowerarm_l', limb('lowerarm_l', pos('hand_l'))],
      ['hand_l', limb('hand_l', M.add(pos('hand_l'), M.sub(pos('hand_l'), pos('lowerarm_l'))))]]);
    const th = limb('thigh_l', pos('calf_l')), hip = Math.max(Math.abs(M.dot(M.sub(pos('thigh_l'), pos('pelvis')), L)) * 100, th.th / 2 + GAP / 2);
    chain([hip, T.pelvis.lo - GAP], 3 * Math.PI / 180, [['thigh_l', th], ['calf_l', limb('calf_l', pos('foot_l'))], ['foot_l', limb('foot_l', M.add(pos('foot_l'), M.sub(pos('foot_l'), pos('calf_l'))))]]);
    for (const n of Object.keys(out)) if (n.endsWith('_l')) out[n.slice(0, -2) + '_r'] = out[n].map((p) => [-p[0], p[1]]);
    return names.map((n) => (out[n] || []).map((p) => [p[0], -p[1]]));  // y down
  })();
  // a rounded rectangle centred on c: width w across the direction d, length h along it (d: [1, 0] = a horizontal
  // band of width w, height h); r: corner radius
  function rrect(c, d, w, h, r, along = false) {
    let ux = d, vx = [-d[1], d[0]], W = w, H = h;
    if (!along) { ux = [0, 1]; vx = [1, 0]; }  // the bands: w across x, h along y
    r = Math.max(0, Math.min(r, W / 2, H / 2));
    const pts = [], q = (a, b) => [c[0] + vx[0] * a + ux[0] * b, c[1] + vx[1] * a + ux[1] * b];
    const corners = [[W / 2 - r, H / 2 - r, 0], [-W / 2 + r, H / 2 - r, 90], [-W / 2 + r, -H / 2 + r, 180], [W / 2 - r, -H / 2 + r, 270]];
    for (const [a, b, t0] of corners) for (let k = 0; k <= 6; k++) { const t = (t0 + 15 * k) * Math.PI / 180; pts.push(q(a + r * Math.cos(t), b + r * Math.sin(t))); }
    return pts;
  }
  const group = (n) => (/^(upperarm|lowerarm|hand)/.test(n) ? 2 : /^(thigh|calf|foot)/.test(n) ? 1 : 0);
  {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    shapes.forEach((ss) => ss.forEach((q) => { x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); }));
    const xm = Math.max(-x0, x1), m = 5; x0 = -xm; x1 = xm;  // centred
    const order = names.map((n, i) => i).sort((a, b) => group(names[a]) - group(names[b]));
    const svg = order.map((i) => `<g class="pfB" data-n="${names[i]}"><title>${names[i]}</title><polygon points="${shapes[i].map((q) => q[0].toFixed(2) + ',' + q[1].toFixed(2)).join(' ')}"/></g>`).join('');
    $('pfBody').setAttribute('viewBox', `${(x0 - m).toFixed(1)} ${(y0 - m).toFixed(1)} ${(x1 - x0 + 2 * m).toFixed(1)} ${(y1 - y0 + 2 * m).toFixed(1)}`);
    $('pfBody').innerHTML = svg + `<text class="pfSide" x="${(x0 - m + 2).toFixed(1)}" y="${(y0 + 4).toFixed(1)}">R</text><text class="pfSide" x="${(x1 + m - 2).toFixed(1)}" y="${(y0 + 4).toFixed(1)}" text-anchor="end">L</text>`;
  }

  // ---- state
  const base = (n) => (tab === 'hit' ? P.always[n] : U[n]);  // what a body's values are compared with (glow)
  function paint() {
    for (const b of document.querySelectorAll('#pfTabs button, #pfBottom button')) b.classList.toggle('on', b.dataset.pt === tab);
    $('pfBodyView').hidden = tab === 'misc'; $('pfMisc').hidden = tab !== 'misc';
    $('pfOn').checked = P.on; $('prof').classList.toggle('pfIdle', !P.on);
    let changed = 0, unsaved = 0;
    if (tab !== 'misc') {
      for (const g of $('pfBody').querySelectorAll('.pfB')) {
        const n = g.dataset.n, chg = !same(P[tab][n], base(n)), uns = !same(P[tab][n], saved[tab][n]);
        g.classList.toggle('chg', chg); g.classList.toggle('uns', uns); g.classList.toggle('sel', sel.includes(n)); changed += chg; unsaved += uns;
      }
      $('pfStatus').textContent = (changed ? `${changed} bod${changed > 1 ? 'ies' : 'y'} changed from ${tab === 'hit' ? 'Always' : 'Unreal'}` : tab === 'hit' ? 'Hit = Always: a hit changes nothing on the body' : 'all at the Unreal setup') + (unsaved ? ` · ${unsaved} unsaved` : '');
    } else {
      for (const k of Object.keys(MISC_DEFAULTS)) { changed += !same(P.misc[k], MISC_DEFAULTS[k]); unsaved += !same(P.misc[k], saved.misc[k]); }
      $('pfStatus').textContent = (changed ? `${changed} changed from Unreal` : 'all at the Unreal values') + (unsaved ? ` · ${unsaved} unsaved` : '');
      paintMisc();
    }
    const any = ['hit', 'always'].some((t) => !same(P[t], saved[t])) || !same(P.misc, saved.misc);
    $('pfSave').classList.toggle('hot', any);
    paintPop();
  }
  const changedNow = () => { apply(); paint(); };

  // ---- the body's values (a fixed-height box under the body: the body never moves between the clicks of a double-click)
  const EMPTY = '<div class="pfEmpty"><span><b>Click</b> a body to see and edit its values<br><b>Double-click</b>: it and every body below it</span></div>';
  // left / right: a limb's edit always sets its mirror too (both are selected)
  const mirror = (n) => { const m = n.endsWith('_l') ? n.slice(0, -2) + '_r' : n.endsWith('_r') ? n.slice(0, -2) + '_l' : null; return m && names.includes(m) ? m : null; };
  function openPop(n, all) {
    root = n; sel = all ? bodiesBelow(n) : [n];
    for (const x of [...sel]) { const m = mirror(x); if (m && !sel.includes(m)) sel.push(m); }
    const joint = sel.some(hasJoint);
    const rows = BODY_FIELDS.filter((f) => !f[7] || joint).map(([k, label, unit, min, max, step]) => unit === 'bool'
      ? `<label class="pfRow pfBool" data-k="${k}"><span class="pfL">${label}</span><input type="checkbox" data-k="${k}"></label>`
      : `<div class="pfRow" data-k="${k}"><span class="pfL">${label.replace('Magnetisation', 'Magnet.')}</span><input type="range" min="${min}" max="${max}" step="${step}" data-k="${k}"><input type="number" min="${min}" step="${step}" data-k="${k}"><span class="u">${unit}</span></div>`).join('');
    const pop = $('pfPop');
    pop.innerHTML = `<div class="pfPopHead"><b>${n}</b><span>${(() => { const own = all ? bodiesBelow(n).length : 1, m = mirror(n); return (own > 1 ? ` + ${own - 1} below` : '') + (m ? ` · ↔ ${all ? 'mirrored' : m}` : ''); })()}</span><button id="pfPopReset" title="These bodies' values on this tab back to the last Save">Reset</button><button id="pfPopX" title="Close">✕</button></div>${rows}`
      + `<div class="pfPopNote">${tab === 'hit' ? 'Hit: applied to the whole body at each hit, then back to Always' : 'Always: the body at rest'}${sel.length > 1 ? ' · an edit sets all ' + sel.length : ''}</div>`;
    paint();
  }
  function paintPop() {
    const pop = $('pfPop'); if (tab === 'misc') return;
    if (!root) { if (!pop.querySelector('.pfEmpty')) pop.innerHTML = EMPTY; return; }
    const v = P[tab][root];
    for (const el of pop.querySelectorAll('input[data-k]')) {
      const k = el.dataset.k; if (el.type === 'checkbox') el.checked = !!v[k]; else if (document.activeElement !== el) el.value = String(v[k]);
    }
    for (const row of pop.querySelectorAll('.pfRow')) {
      const k = row.dataset.k, f = BODY_FIELDS.find((x) => x[0] === k);
      row.classList.toggle('chg', !same(v[k], base(root)[k]));
      row.title = `${f[6]}\n${root}: ${tab === 'hit' ? 'Always ' + show(P.always[root][k]) + ' · ' : ''}Unreal ${show(U[root][k])} · saved ${show(saved[tab][root][k])}`;
    }
  }
  function setVal(k, v) {
    const joint = BODY_FIELDS.find((f) => f[0] === k)[7];
    for (const n of sel) if (!joint || hasJoint(n)) P[tab][n][k] = v;
    if (tab === 'always') changedNow(); else paint();
  }
  $('pfPop').addEventListener('input', (e) => {
    const el = e.target, k = el.dataset && el.dataset.k; if (!k || el.type === 'checkbox') return;
    const v = parseFloat(el.value); if (!Number.isFinite(v)) return;
    for (const o of $('pfPop').querySelectorAll(`input[data-k="${k}"]`)) if (o !== el) o.value = String(v);
    setVal(k, v);
  });
  $('pfPop').addEventListener('change', (e) => { const el = e.target, k = el.dataset && el.dataset.k; if (!k) return; if (el.type === 'checkbox') setVal(k, el.checked); el.blur(); });
  $('pfPop').addEventListener('keydown', (e) => { if (e.key === 'Enter') e.target.blur(); });
  $('pfPop').addEventListener('click', (e) => {
    if (e.target.id === 'pfPopX') { sel = []; root = null; paint(); }
    if (e.target.id === 'pfPopReset') { for (const n of sel) P[tab][n] = clone(saved[tab][n]); changedNow(); }
  });
  $('pfBody').addEventListener('click', (e) => { const g = e.target.closest('.pfB'); if (g) openPop(g.dataset.n, false); });
  $('pfBody').addEventListener('dblclick', (e) => { const g = e.target.closest('.pfB'); if (g) openPop(g.dataset.n, true); });
  $('pfBody').addEventListener('mouseover', (e) => { const g = e.target.closest('.pfB'); $('pfHover').textContent = g ? g.dataset.n : ''; });

  // ---- Misc: the Reaction-style rows
  {
    const row = ([k, label, unit, step, tip]) => {
      const t = esc(`${tip ? tip + '. ' : ''}Unreal: ${show(MISC_DEFAULTS[k])}${unit && unit !== 'bool' && unit !== 'list' ? ' ' + unit : ''}`), u = `<button type="button" class="rxUndo same" data-undo="${k}" tabindex="-1">↶</button>`;
      if (Array.isArray(MISC_DEFAULTS[k])) return `<div class="rxList" data-k="${k}" title="${t}"><span>${label}</span><div class="rxLine"><input type="text" data-k="${k}">${u}</div></div>`;
      if (typeof MISC_DEFAULTS[k] === 'boolean') return `<label class="rxRow" data-k="${k}" title="${t}"><span>${label}</span><span></span><input type="checkbox" data-k="${k}">${u}</label>`;
      return `<label class="rxRow" data-k="${k}" title="${t}"><span>${label}</span><input type="number" step="${step}" data-k="${k}"><span class="u">${unit}</span>${u}</label>`;
    };
    $('pfMiscBody').innerHTML = MISC_UI.map((s) => `<div class="rxSec pfSec"><div class="pfSecT">${s.title}</div><div class="rxNote">${s.note}</div>${s.f.map(row).join('')}</div>`).join('');
  }
  const gate = { balance: /^balance(?!Off)/, bounds: /^boundsCm$/, limits: /^limit(Speed|Turn)$/ };
  function paintMisc() {
    for (const el of $('pfMiscBody').querySelectorAll('input[data-k]')) {
      const v = P.misc[el.dataset.k];
      if (el.type === 'checkbox') el.checked = !!v; else if (document.activeElement !== el) el.value = Array.isArray(v) ? v.join(' ') : fmt(v);
    }
    for (const box of $('pfMiscBody').querySelectorAll('[data-k]:not(input)')) {
      const k = box.dataset.k; box.classList.toggle('rxMod', !same(P.misc[k], MISC_DEFAULTS[k]));
      const g = Object.keys(gate).find((s) => gate[s].test(k)); box.classList.toggle('off', !!(g && !P.misc[g]));
    }
    for (const u of $('pfMiscBody').querySelectorAll('.rxUndo')) { const k = u.dataset.undo; u.classList.toggle('same', same(P.misc[k], saved.misc[k])); u.title = 'Back to the saved value: ' + show(saved.misc[k]); }
    $('pfHitEv').checked = $('atkHitEv').checked;
  }
  $('pfMiscBody').addEventListener('change', (e) => {
    const el = e.target, k = el.dataset && el.dataset.k; if (!k) return;
    if (el.type === 'checkbox') P.misc[k] = el.checked;
    else if (el.type === 'text') P.misc[k] = el.value.split(/[\s,]+/).filter(Boolean);
    else { const v = parseFloat(el.value); if (!Number.isFinite(v)) return; P.misc[k] = v; }
    el.blur(); changedNow();
  });
  $('pfMiscBody').addEventListener('keydown', (e) => { if (e.key === 'Enter') e.target.blur(); });
  $('pfMiscBody').addEventListener('click', (e) => { const u = e.target.closest && e.target.closest('.rxUndo'); if (!u) return; e.preventDefault(); P.misc[u.dataset.undo] = clone(saved.misc[u.dataset.undo]); changedNow(); });
  $('pfHitEv').addEventListener('change', () => { $('atkHitEv').checked = $('pfHitEv').checked; $('atkHitEv').dispatchEvent(new Event('change')); $('pfHitEv').blur(); });

  // ---- the header, tabs, open / close
  const flash = (t) => { $('pfStatus').textContent = t; clearTimeout(flash.t); flash.t = setTimeout(paint, 1500); };
  $('pfOn').addEventListener('change', () => { P.on = $('pfOn').checked; saved.on = P.on; store.set('profile', { ...saved, on: P.on }); $('pfOn').blur(); changedNow(); });
  $('pfSave').addEventListener('click', () => { saved = profileState(); store.set('profile', saved); $('pfSave').blur(); paint(); flash('Profile saved'); });
  $('pfRevert').addEventListener('click', () => { setProfile({ ...saved, on: P.on }); $('pfRevert').blur(); changedNow(); flash('Back to the last save'); });
  for (const b of document.querySelectorAll('#pfTabs button, #pfBottom button')) b.addEventListener('click', () => { tab = b.dataset.pt; store.set('pfTab', tab); if (root) openPop(root, sel.length > 1); else paint(); b.blur(); });
  ctx.setOpen = (open) => { $('prof').classList.toggle('open', open); $('profBtn').classList.toggle('on', open); if (open) paint(); };
  $('profBtn').addEventListener('click', () => { const open = !$('prof').classList.contains('open'); if (open && ctx.closeOthers) ctx.closeOthers(); ctx.setOpen(open); $('profBtn').blur(); });
  $('pfClose').addEventListener('click', () => ctx.setOpen(false));
  ctx.paint = paint;
  paint();
  return ctx;
}
