// lab/throw, the page side: the Lab tab (weapon, target surface, launch), the target slab, the weapon meshes, T to
// throw, the readout. Physics and the game's pike rules are in js/pierce.js.
import * as M from './math.js';
import { Pierce, MATTERS, DAMPINGS, TARGET, BIG_THROW, aim } from './pierce.js';

const SURFACE_COLORS = [0x8d939b, 0xb08a5a, 0xb0545c];   // hard: stone grey, soft: clay / wood, flesh: red
const SURFACE_INFO = [
  'hard (matter 0): damping 100/s; the sword\'s depth is capped after 5 frames; the spear keeps sliding',
  'soft (matter 1): damping 10/s; in the game only the damping table has it (A_Sword never picks it)',
  'flesh (matter 2): damping 1/s, blade stain; what the game gives a hit on a bone (here: the target, or the physical character in sim mode)',
];

export function createThrowLab({ THREE, scene, camera, store, toast, $ }) {
  const opt = {
    weapon: store.get('throw.weapon', 'spear'), surface: store.get('throw.surface', 0), speed: store.get('throw.speed', BIG_THROW.speed),
    twist: store.get('throw.twist', true), air: store.get('throw.air', true), aimAt: store.get('throw.aim', 'target'),
  };
  let pierce = null, weapons = null, bin = null, pending = null, lastLog = null;
  const ready = Promise.all([fetch('data/weapons.json').then((r) => r.json()), fetch('data/weapons.bin').then((r) => r.arrayBuffer())])
    .then(([w, b]) => { weapons = w; bin = b; buildMeshes(); }).catch((e) => toast('weapons: ' + e.message));

  // ---- the target slab
  const target = new THREE.Mesh(new THREE.BoxGeometry(...TARGET.half.map((h) => 2 * h)), new THREE.MeshLambertMaterial({ color: SURFACE_COLORS[opt.surface] }));
  target.position.set(...TARGET.center); target.castShadow = true; target.receiveShadow = true; scene.add(target);
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.06, 0.08, 32), new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide }));
  ring.position.set(TARGET.center[0], 1.2, TARGET.center[2] - TARGET.half[2] - 0.002); scene.add(ring);
  function paintTarget(m) { target.material.color.setHex(SURFACE_COLORS[m]); }

  // ---- weapon meshes (pooled, drawn from pierce.states() live and from the recorded frames in replay)
  const geos = {}, pools = { 0: [], 1: [] };
  function buildMeshes() {
    for (const [k, key] of [[0, 'sword'], [1, 'spear']]) {
      const m = weapons[key].mesh, g = new THREE.BufferGeometry();
      const pos = new Float32Array(bin, m.positions, m.vertices * 3), idx = new Uint32Array(bin, m.indices, m.triangles * 3);
      if (m.colors !== undefined) {  // per-triangle colours: unindexed, one colour per corner
        const col = new Uint8Array(bin, m.colors, m.triangles * 3), P = new Float32Array(m.triangles * 9), C = new Float32Array(m.triangles * 9);
        for (let t = 0; t < m.triangles; t++) for (let c = 0; c < 3; c++) {
          const v = idx[3 * t + c]; P.set(pos.subarray(3 * v, 3 * v + 3), 9 * t + 3 * c);
          for (let j = 0; j < 3; j++) C[9 * t + 3 * c + j] = (col[3 * t + j] / 255) ** 2.2 * 1.6;
        }
        g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('color', new THREE.BufferAttribute(C, 3));
        g.computeVertexNormals();
        geos[k] = { g, mat: new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }) };
      } else {
        g.setAttribute('position', new THREE.BufferAttribute(pos.slice(), 3)); g.setIndex(new THREE.BufferAttribute(idx.slice(), 1)); g.computeVertexNormals();
        geos[k] = { g, mat: new THREE.MeshLambertMaterial({ color: new THREE.Color(...m.color), side: THREE.DoubleSide }) };
      }
    }
  }
  function draw(list) {
    for (const k of [0, 1]) {
      const want = (list || []).filter((w) => w.k === k), pool = pools[k];
      while (geos[k] && pool.length < want.length) { const m = new THREE.Mesh(geos[k].g, geos[k].mat); m.castShadow = true; scene.add(m); pool.push(m); }
      pool.forEach((m, i) => { const w = want[i]; m.visible = !!w; if (w) { m.position.set(w.p[0], w.p[1], w.p[2]); m.quaternion.set(w.q[0], w.q[1], w.q[2], w.q[3]); } });
    }
  }

  // ---- physics
  async function attach(sim) {
    await ready; if (!weapons) return;
    pierce = new Pierce(sim, weapons); pierce.surface = opt.surface; pierce.air = opt.air; pierce.twist = opt.twist;
    panel();
  }
  // T: the picked weapon from just ahead of the camera, tip first, on a ballistic line to the aim point
  function request() {
    if (!pierce) { toast('physics / weapons still loading'); return; }
    pending = true;
  }
  // live, before the frame's physics: a pending throw
  function beforePhysics(ctx) {
    if (!pending || !pierce) return; pending = false;
    const cam = [camera.position.x, camera.position.y, camera.position.z], fwd = camera.getWorldDirection(new THREE.Vector3());
    let to;
    if (opt.aimAt === 'character' && ctx.simOn && ctx.torso) to = ctx.torso;
    else if (opt.aimAt === 'camera') to = M.add(cam, M.scale([fwd.x, fwd.y, fwd.z], 15));
    else to = [TARGET.center[0], 1.2, TARGET.center[2] - TARGET.half[2]];
    if (opt.aimAt === 'character' && !(ctx.simOn && ctx.torso)) toast('aim: character needs sim mode (Tab); aiming at the target');
    const start = M.add(cam, M.scale(M.sub(to, cam), 1.0 / Math.max(1, M.len(M.sub(to, cam)))));   // 1 m toward the aim
    const vel = aim(start, to, opt.speed), w = weapons[opt.weapon], tip = w.cut.hilt + w.cut.bladeLength;
    const from = M.sub(start, M.scale(vel, tip / opt.speed));   // the tip at start, the pivot behind it
    pierce.air = opt.air; pierce.twist = opt.twist;
    const wpn = pierce.throw(opt.weapon, from, vel);
    lastLog = wpn.log;
    toast(`${opt.weapon} thrown at ${opt.speed.toFixed(1)} m/s${opt.twist ? ', twist 14°/frame' : ''}${opt.air ? ', air' : ''} → ${opt.aimAt}`);
  }
  // live, after the frame's physics (once per frame): the hard cap's frame count, the event toasts
  function afterPhysics() {
    if (!pierce) return null;
    pierce.endFrame();
    for (const e of pierce.events.splice(0)) toast(describe(e));
    return pierce.states();
  }
  function describe(e) {
    const W = e.kind;
    if (e.pierce) return `${W} pierced ${e.victim} (${e.pierce}, damping ${e.damping}/s) at ${e.speed} m/s, ${e.angle}° off the blade, ${e.depthCm} cm in`;
    if (e.capped !== undefined) return `${W}: hard cap after 5 frames at ${e.capped} cm`;
    if (e.stopped !== undefined) return `${W} stopped ${e.stopped} cm in, ${(e.afterS * 1000).toFixed(0)} ms after the hit`;
    if (e.release === 'through') return `${W} went through (${(e.afterS * 1000).toFixed(0)} ms), out at ${Math.abs(e.axialSpeed).toFixed(1)} m/s`;
    if (e.release === 'withdrawn') return `${W} came out (${(e.afterS * 1000).toFixed(0)} ms in the cut, ${e.maxDepthCm} cm deepest)`;
    return `${W}: ${e.release || 'event'}`;
  }
  function clear() { if (pierce) pierce.clear(); pending = null; }
  const busy = () => !!(pending || (pierce && pierce.busy()));

  // ---- the Lab tab
  function panel() {
    const box = $('optLab');
    box.innerHTML = `
      <h3>Throw <kbd>T</kbd></h3>
      <label for="thWeapon">Weapon</label>
      <select id="thWeapon"><option value="spear">Spear (A_Spear, 1.2 kg, passes through)</option><option value="sword">Sword (A_Sword, 1 kg, hilt stops it)</option></select>
      <label for="thSurface" style="display:block;margin-top:8px">Target surface</label>
      <select id="thSurface">${MATTERS.map((m, i) => `<option value="${i}">${m[0].toUpperCase() + m.slice(1)} — damping ${DAMPINGS[i]}/s</option>`).join('')}</select>
      <div id="thSurfInfo" class="otabNone" style="margin-top:4px;font-size:11px"></div>
      <label for="thAim" style="display:block;margin-top:8px">Aim at</label>
      <select id="thAim"><option value="target">The target (12 m ahead of the start)</option><option value="character">The character's torso (sim mode: flesh)</option><option value="camera">Where the camera looks</option></select>
      <label for="thSpeed" style="display:block;margin-top:8px" title="Launch speed; the Big Throw's release is 18.34 m/s">Speed <output id="thSpeedOut"></output> m/s</label>
      <input type="range" id="thSpeed" min="3" max="35" step="0.1">
      <div class="scale"><span>3</span><span>Big Throw 18.3</span><span>35</span></div>
      <label class="row" for="thTwist" title="The Big Throw's axial spin: 14° per frame about the blade"><span>Twist (14°/frame)</span><input type="checkbox" id="thTwist"></label>
      <label class="row" for="thAir" title="The Throw Lab's reduced air model (keeps the weapon flying tip first)"><span>Air (Throw Lab model)</span><input type="checkbox" id="thAir"></label>
      <h3>Last throw</h3>
      <div id="thLive" class="otabNone" style="font-variant-numeric:tabular-nums;line-height:1.5">—</div>
      <div class="otabNone" style="margin-top:8px;font-size:11px;line-height:1.45">The game's pike rules (A_Sword / A_Spear Optimised cuts): tip hit, &gt; 50 cm/s along the blade, &lt; 80° off it. In the cut: sideways and turning locked, sliding along the blade damped while going in, free coming out. R clears the weapons. Physics rate (Main tab): 240 Hz, or 60 Hz to compare with Unreal today.</div>`;
    const sel = (id, k, conv, after) => { const el = $(id); el.value = String(opt[k]); el.onchange = () => { opt[k] = conv(el.value); store.set('throw.' + (k === 'aimAt' ? 'aim' : k), opt[k]); if (after) after(); el.blur(); }; };
    sel('thWeapon', 'weapon', String);
    sel('thSurface', 'surface', Number, () => { if (pierce) pierce.surface = opt.surface; paintTarget(opt.surface); info(); toast('target surface: ' + MATTERS[opt.surface]); });
    sel('thAim', 'aimAt', String);
    const sp = $('thSpeed'); sp.value = String(opt.speed); $('thSpeedOut').textContent = opt.speed.toFixed(1);
    sp.oninput = () => { opt.speed = +sp.value; $('thSpeedOut').textContent = opt.speed.toFixed(1); store.set('throw.speed', opt.speed); };
    sp.onchange = () => sp.blur();
    for (const [id, k] of [['thTwist', 'twist'], ['thAir', 'air']]) { const el = $(id); el.checked = opt[k]; el.onchange = () => { opt[k] = el.checked; store.set('throw.' + k, opt[k]); el.blur(); }; }
    const info = () => { $('thSurfInfo').textContent = SURFACE_INFO[opt.surface]; }; info();
  }
  // the Lab tab's live lines (called by the HUD)
  function hud() {
    const el = $('thLive'); if (!el || !pierce) return;
    const r = pierce.readout();
    if (!r) { el.innerHTML = lastLog ? summary(lastLog) : 'Nothing thrown yet: press <b>T</b>.'; return; }
    const head = `${r.kind}, ${r.t.toFixed(2)} s, ${r.speed.toFixed(1)} m/s`;
    const now = r.cut ? `in ${r.cut.matter}: <b>${r.cut.depthCm.toFixed(1)} cm</b> (deepest ${r.cut.maxCm.toFixed(1)}), friction ${r.cut.friction ? 'on' : 'off'}${r.cut.capIn > 0 ? `, cap in ${r.cut.capIn} frames` : ''}${r.cut.matter === 'flesh' ? `, blade stain ${Math.min(100, r.cut.maxCm / (weapons[r.kind].cut.bladeLength) ).toFixed(0)}%` : ''}`
      : r.cuts ? 'free again' : 'flying';
    el.innerHTML = `${head}<br>${now}<br>${summary(lastLog)}`;
  }
  function summary(log) {
    if (!log) return '';
    return log.events.filter((e) => e.pierce || e.release || e.stopped !== undefined || e.capped !== undefined || e.hit === 'bounce').slice(-4)
      .map((e) => e.hit === 'bounce' ? `bounced (tip ${e.depth}, ${e.along} m/s along, ${e.angle}°)` : describe({ kind: log.kind, ...e })).join('<br>');
  }
  return { attach, request, beforePhysics, afterPhysics, draw, clear, busy, hud, opt, get pierce() { return pierce; }, paintTarget };
}
