// The attacker's limbs in the Attack tab, sim mode: per frame its NN pose (atkShown) and its simulated pose (atkSim);
// for hand_l / hand_r / lowerarm_l: the distance between them and the jitter (|second difference| of the position,
// cm per frame^2, and the sign flips of the acceleration along its main axis), during attacks, in the 1 s after one
// ends, and otherwise.   node tests/attacker_jiggle.cjs <url> [frames]  (ATTACK=hookL to pick one family)
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], N = +(process.argv[3] || 900);
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.addInitScript((nf) => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); localStorage.setItem('minilab.playKeys', 'false'); if (nf) window.__noFeedback = true; }, process.env.NOFEEDBACK || '');
  await p.goto(url); await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate(([atkName, bone]) => { const e = document.getElementById('atkDefense'); e.value = 'off'; e.dispatchEvent(new Event('change'));
    if (atkName) { const a = document.getElementById('atkAttack'); a.value = atkName; a.dispatchEvent(new Event('change')); }
    if (bone) { const a = document.getElementById('atkBone'); a.value = bone; a.dispatchEvent(new Event('change')); } }, [process.env.ATTACK || '', process.env.BONE || '']);
  await p.evaluate(() => { const names = window.minilab.rig.names, B = ['hand_l', 'hand_r', 'lowerarm_l', 'head'].map((n) => names.indexOf(n));
    window.__L = []; let since = 999, was = false; globalThis.__selfContacts = new Set(); const bn = (w, i) => (i >= window.minilab.sim.phys.bodies.length ? 'sword' : names[window.minilab.sim.phys.bodies[i].bone]);
    window.__probe = (pose, sp, nn, phys, atk) => { const on = !!(atk && atk.slash); if (was && !on) since = 0; else since++; was = on;
      window.__L.push({ on, since, ev: window.minilab.hitEv ? window.minilab.hitEv.events.length : 0, self: [...globalThis.__selfContacts].map((k) => { const [w, a, b] = k.split(':'); return w + ' ' + bn(w, +a) + '-' + bn(w, +b); }).join(','), vs: [...window.minilab.sim.foeContacts.values()].map((c) => bn('p', c.p) + '<' + bn('f', c.f)).join(','), nn: nn ? B.map((i) => [...nn.P[i]]) : null, ph: phys ? B.map((i) => [...phys.P[i]]) : null, fam: atk && atk.slash ? atk.slash.family : '' }); }; });
  if (process.env.SWORD) await p.evaluate(() => { if (!window.minilab.opt.sword) window.minilab.setSwordForTests(true); });
  await p.keyboard.press('KeyR');
  await p.waitForFunction((n) => window.__L.length >= n, N, { timeout: 1800000, polling: 500 });
  const L = await p.evaluate(() => window.__L);
  const names = ['hand_l', 'hand_r', 'lowerarm_l', 'head'];
  const stats = (sel, key) => names.map((n, k) => { let acc = 0, cnt = 0, dev = 0, dn = 0, flips = 0, prevA = null;
    for (let i = 2; i < L.length; i++) { const x = L[i], a = L[i - 1], c = L[i - 2]; if (!sel(x) || !x[key] || !a[key] || !c[key]) continue;
      const A = [0, 1, 2].map((j) => x[key][k][j] - 2 * a[key][k][j] + c[key][k][j]); acc += Math.hypot(...A) * 100; cnt++;
      if (prevA && A[0] * prevA[0] + A[1] * prevA[1] + A[2] * prevA[2] < 0 && Math.hypot(...A) * 100 > 0.3) flips++; prevA = A;
      if (x.nn && x.ph) { dev += Math.hypot(...[0, 1, 2].map((j) => x.ph[k][j] - x.nn[k][j])) * 100; dn++; } }
    return `${n} jitter ${(acc / Math.max(1, cnt)).toFixed(2)} flips ${(flips / Math.max(1, cnt) * 60).toFixed(1)}/s${key === 'ph' ? ` off its pose ${(dev / Math.max(1, dn)).toFixed(1)} cm` : ''}`; }).join(' Â· ');
  let lastHit = -999; L.forEach((x, i) => { if (i > 0 && x.ev > L[i - 1].ev) lastHit = i; x.fromHit = i - lastHit; });
  let nextHit = 1e9; for (let i = L.length - 1; i >= 0; i--) { if (i > 0 && L[i].ev > L[i - 1].ev) nextHit = i; L[i].toHit = nextHit - i; }
  for (const [label, sel] of [['attacking', (x) => x.on], ['1 s after', (x) => !x.on && x.since < 60], ['waiting', (x) => !x.on && x.since >= 60], ['hit -10..10', (x) => x.fromHit < 10 || x.toHit < 10], ['hit +10..30', (x) => x.fromHit >= 10 && x.fromHit < 30], ['hit +30..70', (x) => x.fromHit >= 30 && x.fromHit < 70]]) {
    console.log(`${label.padEnd(11)} NN       ${stats(sel, 'nn')}`);
    console.log(`${''.padEnd(11)} physical ${stats(sel, 'ph')}`);
  }
  if (process.env.SERIES) for (const st of L.map((x, i) => (i > 0 && x.ev > L[i - 1].ev ? i : -1)).filter((i) => i > 0).slice(0, +process.env.SERIES)) {
    console.log(`--- attacker hand_l around a hit (${L[st].fam}): frame from the first contact, NN height, physical height, physical off NN (cm), attack still on`);
    for (let i = st - 4; i < st + 50 && i < L.length; i += 2) { const x = L[i]; console.log(`  ${String(i - st).padStart(3)} ${(x.nn[0][1] * 100).toFixed(1)} ${(x.ph[0][1] * 100).toFixed(1)} ${(Math.hypot(...[0, 1, 2].map((j) => x.ph[0][j] - x.nn[0][j])) * 100).toFixed(1)} ${x.on ? 'on' : ''} ${x.self ? 'self: ' + x.self : ''} ${x.vs ? 'vs player: ' + x.vs : ''}`); } }
  console.log(JSON.stringify(errs.slice(0, 3)));
  await b.close();
})();
