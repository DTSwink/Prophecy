// node tests/impact.cjs (CHROME / NODE_PATH as tests/hitreaction.cjs; the lab served on 8896)
// lab: the same as impact_ue.py: attacker hand_l speed and player head speed by frame from each hit's first contact,
// and the hit event's speed (attacker - victim body velocity at the first contact)
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } });
  p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await p.addInitScript(() => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); });
  await p.goto('http://127.0.0.1:8896/index.html');
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate(() => {
    for (const [id, v] of [['atkDefense', 'off'], ['atkAttack', 'hookL'], ['atkBone', 'head']]) { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }
    const m = window.minilab; window.__log = [];
    window.__probe = () => { try {
      const s = m.sim, f = s.foe; if (!f || f.parked) { window.__log.push(null); return; }
      const V = (bd) => { const v = bd.GetLinearVelocity(); return Math.hypot(v.GetX(), v.GetY(), v.GetZ()); };
      window.__log.push({ ev: m.hitEv && m.hitEv.cur ? m.hitEv.events.length : 0, hand: V(f.bodies[s.bodyOf('hand_l')]), head: V(s.bodies[s.bodyOf('head')]), goal: f.goal ? f.goal[s.bodyOf('hand_l')].p.slice() : null, off: f.goal ? ['upperarm_l', 'lowerarm_l', 'hand_l', 'spine_05', 'pelvis'].map((n) => { const i = s.bodyOf(n), o = f.bodies[i].GetPosition(), g = f.goal[i].p; return Math.hypot(o.GetX() - g[0], o.GetY() - g[1], o.GetZ() - g[2]) * 100; }) : null });
    } catch (e) { window.__log.push(null); } };
  });
  await p.keyboard.press('KeyR');
  await p.waitForFunction(() => window.__log.length >= 1200, null, { timeout: 1500000, polling: 1000 });
  const L = await p.evaluate(() => window.__log), ev = await p.evaluate(() => window.minilab.hitEv ? window.minilab.hitEv.events.map((e) => e.speed) : []); await b.close();
  const starts = []; for (let i = 1; i < L.length; i++) if (L[i] && L[i - 1] && L[i].ev > L[i - 1].ev) starts.push(i);
  const by = (key) => { const o = {}; for (let k = -6; k <= 6; k += 2) { const v = starts.map((s) => L[s + k] && L[s + k][key]).filter((x) => x != null).sort((a, c) => a - c); o[k] = +v[Math.floor(v.length / 2)].toFixed(2); } return o; };
  console.log('lab attacker hand_l speed (m/s) by frame from contact:', JSON.stringify(by('hand')));
  const nn = {}; for (let k = -10; k <= 8; k += 2) { const v = starts.map((s) => L[s + k] && L[s + k - 1] && L[s + k].goal && L[s + k - 1].goal ? Math.hypot(...L[s + k].goal.map((x, i) => x - L[s + k - 1].goal[i])) * 60 : null).filter((x) => x != null).sort((a, c) => a - c); nn[k] = +v[Math.floor(v.length / 2)].toFixed(2); }
  console.log('lab attacker hand_l NN (goal) speed m/s, median:', JSON.stringify(nn));
  const offs = {}; for (let k = -12; k <= 4; k += 2) { const rows = starts.map((s) => L[s + k] && L[s + k].off).filter(Boolean); offs[k] = rows[0].map((_, j) => { const v = rows.map((r) => r[j]).sort((a, c) => a - c); return +v[Math.floor(v.length / 2)].toFixed(1); }); }
  console.log('lab attacker off its NN target (cm, median) upperarm_l lowerarm_l hand_l spine_05 pelvis:', JSON.stringify(offs));
  console.log('lab player head speed (m/s):', JSON.stringify(by('head')));
  console.log('hit event speed at the first contact (m/s): mean', (ev.reduce((a, c) => a + c, 0) / ev.length).toFixed(2), 'per hit', ev.map((x) => x.toFixed(1)).join(' '));
})();



