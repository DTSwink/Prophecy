// Attack tab, sim mode: every reset replays the same run, simulated bodies included. Runs a stretch after T, after T
// again, after Lab -> Attack (a tab switch resets) and T, and compares every recorded frame (the NN root, the
// simulated pelvis / head / hands, the attacker as simulated) bit for bit; also the simulated pelvis's distance to its
// target over the stretch (the warp of STC 7: the hidden bar's body sweeping the player).   node tests/sim_determinism.cjs <url> [steps]
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], N = +(process.argv[3] || 150);
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.addInitScript((seed) => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); localStorage.setItem('minilab.playKeys', 'false'); if (seed) localStorage.setItem('minilab.seed', seed); }, process.env.SEED || '');
  await p.goto(url); await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack") && window.minilab.rec.length > 3 && window.minilab.robot && (window.minilab.robot.host || window.minilab.opt.oldLab)', null, { timeout: 240000 });
  const grab = async () => {
    await p.waitForFunction((n) => window.minilab.rec.length >= n, N, { timeout: 1800000, polling: 300 });
    return p.evaluate((n) => { const B = [0, 9, 13, 16]; return window.minilab.rec.items.slice(0, n).map((it) => { const f = it.frames[it.frames.length - 1];
      if (!f || !f.sim) return JSON.stringify([it.s.pubRoot, 'nosim']);
      const sp = f.sim.P, P = f.P, atk = f.atk ? Array.from(f.atk.P.slice(0, 3)) : null;
      return JSON.stringify([it.s.pubRoot.map((x) => +x.toFixed(9)), B.map((k) => [0, 1, 2].map((j) => +sp[3 * k + j].toFixed(9))), atk && atk.map((x) => +x.toFixed(9)), +(Math.hypot(sp[0] - P[0], sp[1] - P[1], sp[2] - P[2]) * 100).toFixed(2)]); }); }, N); };
  const cmp = (A, B) => { const i = A.findIndex((x, k) => x !== B[k]); return i < 0 ? 'IDENTICAL' : `differs from step ${i}`; };
  const pelvis = (A) => { const d = A.map((x) => JSON.parse(x)[3]).filter((x) => typeof x === 'number'); return `pelvis to target: mean ${(d.reduce((a, x) => a + x, 0) / d.length).toFixed(2)} cm, max ${Math.max(...d).toFixed(2)} cm`; };
  await p.keyboard.press('KeyR'); await p.waitForTimeout(50); const A = await grab();
  await p.keyboard.press('KeyR'); await p.waitForTimeout(50); const B = await grab();
  await p.click('#tabLab'); await p.waitForTimeout(1500); await p.click('#tabAttack'); await p.waitForFunction(() => document.body.classList.contains('attack') && window.minilab.simOn, null, { timeout: 60000 });
  await p.waitForTimeout(800); await p.keyboard.press('KeyR'); await p.waitForTimeout(50); const C = await grab();
  console.log(`T vs T: ${cmp(A, B)} · T vs (Lab -> Attack, T): ${cmp(A, C)} · ${pelvis(A)} · hits ${await p.evaluate(() => (window.minilab.hitEv ? window.minilab.hitEv.events.length : 0))}`);
  console.log(JSON.stringify(errs.slice(0, 3)));
  await b.close();
})();
