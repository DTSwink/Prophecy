// node tests/attacker_twist.cjs [frames]  (CHROME / NODE_PATH as tests/hitreaction.cjs; the lab served on 8896)
// The attacker's left arm rotation in the Attack tab (sim mode, hookL at the head, defense off): per window after each
// hit's first contact, the NN target's angular speed, the physical body's angular speed and its angle to the target, and
// ticks where the physical body turns more than 60 deg in one frame (flips). Same columns as
// tools/unreal/hitcompare_attacker_twist.py. ATKSWORD=always|never|auto sets Options > Attack > Sword.
const { chromium } = require('playwright');
(async () => {
  const N = +(process.argv[2] || 1200);
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } });
  p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await p.addInitScript(() => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); });
  await p.goto('http://127.0.0.1:8896/index.html');
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate((sw) => {
    const set = [['atkDefense', 'off'], ['atkAttack', 'hookL'], ['atkBone', 'head']]; if (sw) set.push(['atkSword', sw]);
    for (const [id, v] of set) { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }
    const m = window.minilab; window.__log = [];
    window.__probe = () => { try {
      const s = m.sim, f = s.foe; if (!f || f.parked || !f.goal) { window.__log.push(null); return; }
      const out = { ev: m.hitEv && m.hitEv.cur ? m.hitEv.events.length : 0, sword: !!f.blade };
      for (const n of ['hand_l', 'lowerarm_l']) { const i = s.bodyOf(n), r = f.bodies[i].GetRotation(), w = f.bodies[i].GetAngularVelocity();
        out[n] = { q: [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], t: f.goal[i].q.slice(), w: Math.hypot(w.GetX(), w.GetY(), w.GetZ()) * 57.2958 }; }
      window.__log.push(out);
    } catch (e) { window.__log.push(null); } };
  }, process.env.ATKSWORD || '');
  await p.keyboard.press('KeyR');
  await p.waitForFunction((n) => window.__log.length >= n, N, { timeout: 1500000, polling: 1000 });
  const L = await p.evaluate(() => window.__log); await b.close();
  const qang = (a, c) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * c[0] + a[1] * c[1] + a[2] * c[2] + a[3] * c[3]))) * 57.2958;
  const hits = []; for (let i = 1; i < L.length; i++) if (L[i] && L[i - 1] && L[i].ev > L[i - 1].ev) hits.push(i);
  const W = [[-10, 0], [0, 10], [10, 20], [20, 40], [40, 60]], pct = (v, q) => { const s = [...v].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
  console.log(`attacker sword in hand: ${L.filter((x) => x && x.sword).length} of ${L.filter(Boolean).length} frames; ${hits.length} hits`);
  for (const bone of ['hand_l', 'lowerarm_l']) {
    const acc = W.map(() => [[], [], []]); let flips = 0; const ft = [];
    for (let i = 1; i < L.length; i++) if (L[i] && L[i - 1] && qang(L[i][bone].q, L[i - 1][bone].q) > 60) { flips++; ft.push(i); }
    for (const h of hits) W.forEach(([a, c], j) => { for (let k = a; k < c; k++) { const x = L[h + k], y = L[h + k - 1]; if (!x || !y) continue;
      acc[j][0].push(qang(x[bone].t, y[bone].t) * 60); acc[j][1].push(x[bone].w); acc[j][2].push(qang(x[bone].q, x[bone].t)); } });
    console.log(`lab attacker ${bone}: windows (frames from the hit) ` + W.map(([a, c]) => `${a}..${c}`).join('  '));
    ['NN angular speed deg/s', 'physical angular speed', 'physical vs NN angle deg'].forEach((n, j) => {
      console.log(`  ${(n + ' (median)').padEnd(36)}` + acc.map((v) => pct(v[j], 0.5).toFixed(0).padStart(7)).join('  '));
      console.log(`  ${(n + ' (p95)').padEnd(36)}` + acc.map((v) => pct(v[j], 0.95).toFixed(0).padStart(7)).join('  '));
    });
    console.log(`  frames with a >60 deg physical turn: ${flips} of ${L.length} ${JSON.stringify(ft.slice(0, 10))}`);
  }
})();
