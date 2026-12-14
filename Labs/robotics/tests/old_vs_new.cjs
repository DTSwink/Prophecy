// The pre-overhaul lab (a98bdbe) vs the current lab with Old lab on: same fake 60 fps clock, same scripted input from
// a reset; compare every tick (NN root, robot bodies) and every drawn frame (pose). usage: node oldcmp.cjs OLDURL NEWURL SCEN [kin]
const { chromium } = require('playwright');
const SCEN = process.argv[4] || 'hit', KIN = process.argv[5] === 'kin';
const init = ({ scen, isNew, kin, real }) => {
  window.__real = real;
  try { localStorage.setItem('minilab.oldLab', 'true'); localStorage.setItem('minilab.seed', '0'); localStorage.setItem('minilab.robotHz', '240'); } catch (e) {}
  let T = 0, f = 0, go = -1;
  performance.now = () => T;
  const key = (code, type = 'keydown') => window.dispatchEvent(new KeyboardEvent(type, { code, key: code === 'Space' ? ' ' : code.replace('Key', '').toLowerCase(), bubbles: true }));
  const plans = {
    hit: {},  // no input: the bar hits the idle character -> robot, Get Up, back to the NN
    run: { 30: (m) => { m.drive = { x: 0, z: 1, run: true }; }, 150: (m) => m.toggleRobot(), 500: (m) => { m.drive = { x: 1, z: 0, run: false }; } },
    cube: { 10: (m) => m.toggleSim(), 40: (m) => { m.drive = { x: 0, z: 1, run: false }; }, 120: () => key('KeyB'), 300: () => key('KeyB') },
  };
  const plan = plans[scen];
  window.requestAnimationFrame = (cb) => setTimeout(() => {
    T += 1000 / 60; f++;
    const m = window.minilab;
    if (go < 0 && m && m.robot && m.sim && m.rec && m.rec.length > 3) {
      m.opt.robotOnHit = false; if (isNew && window.__real) m.opt.realClock = true;
      if (!window.__wait) window.__wait = f;
      if (f - window.__wait > 30) {  // everything loaded and settled: reset, then the plan
        m.opt.robotOnHit = true; key('KeyR'); go = f; window.__go = go;
        if (isNew && kin) window.__kin = true;
      }
    }
    if (go >= 0 && window.__kin && m.robot && !m.robot.__kin && m.robot.bar) {  // test only: the bar kinematic, as before the overhaul
      const r = m.robot, J = r.J; r.bi.SetMotionType(r.bar.GetID(), J.EMotionType_Kinematic, J.EActivation_Activate); r.__kin = true;
      r.moveBar = function (u, h) { const [a, b] = this.barPath, t = this.barPose(a + (b - a) * u); this.rv.Set(...t.p); this.q.Set(...t.q); this.bi.MoveKinematic(this.bar.GetID(), this.rv, this.q, h); };
      const s = m.sim; if (s && s.cyl && !s.__kin) { s.bi.SetMotionType(s.cyl.GetID(), J.EMotionType_Kinematic, J.EActivation_Activate); s.__kin = true;
        s.driveBar = function (yaw, h) { const t = this.cylPose.pose(yaw); this.tp.Set(...t.p); this.tq.Set(...t.q); this.bi.MoveKinematic(this.cyl.GetID(), this.tp, this.tq, h); }; }
    }
    if (go >= 0 && plan[f - go] && m) plan[f - go](m);
    cb(T);
  }, 0);
};
async function capture(url, isNew, frames) {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 200, height: 140 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.addInitScript(init, { scen: SCEN, isNew, kin: KIN, real: process.argv[6] === 'real' });
  await p.goto(url);
  await p.waitForFunction((n) => window.__go && window.minilab.rec.length >= n, Math.ceil(frames / 2), { timeout: 900000, polling: 1000 });
  const r = await p.evaluate((n) => window.minilab.rec.items.slice(0, n).map((it) => ({ root: it.s.pubRoot.map((x) => +x.toFixed(6)), robot: it.robot ? Array.from(it.robot.st, (x) => +x.toFixed(6)) : null, ctl: it.robot ? it.robot.ctl : null,
    frames: it.frames.map((fr) => ({ a: +fr.a.toFixed(4), P: Array.from(fr.P || [], (x) => +x.toFixed(5)), sim: fr.sim ? Array.from(fr.sim.P || [], (x) => +x.toFixed(5)) : null, cubes: fr.cubes ? fr.cubes.map((c) => c.p.map((x) => +x.toFixed(5))) : null })) })), Math.ceil(frames / 2));
  await b.close();
  return { r, errs };
}
(async () => {
  const FR = +(process.env.FRAMES || 900);
  const [O, N] = await Promise.all([capture(process.argv[2], false, FR), capture(process.argv[3], true, FR)]);
  const A = O.r, B = N.r;
  let tick = -1, frame = -1, what = '';
  for (let i = 0; i < Math.min(A.length, B.length); i++) {
    if (tick < 0 && (JSON.stringify(A[i].root) !== JSON.stringify(B[i].root) || JSON.stringify(A[i].robot) !== JSON.stringify(B[i].robot))) { tick = i; what = JSON.stringify(A[i].root) !== JSON.stringify(B[i].root) ? 'NN root' : 'robot'; }
    if (JSON.stringify(A[i].frames) !== JSON.stringify(B[i].frames)) { if (frame < 0) frame = i; (globalThis.fd = globalThis.fd || []).push(i); }
  }
  for (const fr2 of (globalThis.fd || []).slice(1, 4)) { const frame = fr2; const fa = A[frame].frames, fb = B[frame].frames; console.log('tick', frame, 'frames old', fa.map((x) => x.a), 'new', fb.map((x) => x.a));
    for (let j = 0; j < Math.min(fa.length, fb.length); j++) for (const k of ['P', 'sim', 'cubes']) if (JSON.stringify(fa[j][k]) !== JSON.stringify(fb[j][k])) { const x = fa[j][k] || [], y = fb[j][k] || []; let mx = 0, at = -1; for (let q = 0; q < Math.min(x.length, y.length); q++) { const d = Math.abs(x[q] - y[q]); if (d > mx) { mx = d; at = q; } } console.log(' frame', j, k, 'len', x.length, y.length, 'max diff', mx, 'at', at); } }
  const fdd = (globalThis.fd || []), sameA = fdd.filter((i) => JSON.stringify(A[i].frames.map((x) => x.a)) === JSON.stringify(B[i].frames.map((x) => x.a)));
  console.log('differing ticks whose frames were drawn at the same alphas:', sameA.length, 'of', fdd.length, sameA.slice(0, 5));
  const rob = (R) => R.filter((x) => x.robot).length, gu = (R) => R.filter((x) => x.ctl === 'getup').length;
  console.log(`${SCEN}${KIN ? ' (kinematic bar in the new one)' : ''}: ${A.length} ticks · old robot ${rob(A)} ticks (Get Up ${gu(A)}), new ${rob(B)} (Get Up ${gu(B)}) · states ${tick < 0 ? 'IDENTICAL' : 'differ from tick ' + tick + ' (' + what + ')'} · drawn frames ${frame < 0 ? 'IDENTICAL' : 'differ at ticks ' + globalThis.fd.slice(0, 8).join(',') + (globalThis.fd.length > 8 ? ' … (' + globalThis.fd.length + ')' : '')}`);
  if (O.errs.length || N.errs.length) console.log('errors', O.errs.slice(0, 2), N.errs.slice(0, 2));
})();
