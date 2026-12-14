// node tests/blade_contact.cjs (CHROME / NODE_PATH as tests/hitreaction.cjs; server on 8896). The lab, same measures as hitcompare_blade_contact.py / heading_ue.py: attacker limb segments vs the player's blade (guard
// to tip), real sword contact frames, and the direction to the attacker vs the player's heading over time. 1200 frames.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } });
  p.on('pageerror', (e) => console.log('PAGEERROR', e.message));
  await p.addInitScript(() => { localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true'); });
  await p.goto('http://127.0.0.1:8896/index.html');
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate(() => {
    for (const [id, v] of [['atkDefense', 'off'], ['atkAttack', 'hookL'], ['atkBone', 'head']]) { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }
    const m = window.minilab, names = m.rig.names; window.__log = [];
    window.__probe = (pose, sp) => { try {
      const s = m.sim, f = s.foe; if (!f || f.parked || !s.blade) { window.__log.push(null); return; }
      const P = (bd) => { const o = bd.GetPosition(); return [o.GetX(), o.GetY(), o.GetZ()]; };
      const r = s.blade.GetRotation(), q = [r.GetX(), r.GetY(), r.GetZ(), r.GetW()], nb = s.phys.bodies.length;
      const fb = (n) => P(f.bodies[s.bodyOf(n)]);
      const sw = s.foeContacts ? [...s.foeContacts.values()].filter((c) => c.p >= nb).map((c) => c.f >= nb ? 'sword' : names[s.phys.bodies[c.f].bone]) : [];
      window.__log.push({ vp: sp.P[names.indexOf('pelvis')], vhr: sp.P[names.indexOf('hand_r')], vhl: sp.P[names.indexOf('hand_l')], bc: P(s.blade), bq: q,
        ap: fb('pelvis'), la: fb('lowerarm_l'), hl: fb('hand_l'), th: fb('thigh_l'), ca: fb('calf_l'), sw });
    } catch (e) { window.__err = String(e); window.__log.push(null); } };
  });
  await p.keyboard.press('KeyR');
  await p.waitForFunction(() => window.__log.length >= 1200, null, { timeout: 1500000, polling: 1000 });
  const L = (await p.evaluate(() => window.__log)).filter(Boolean); await b.close();
  const sub = (a, c) => a.map((x, i) => x - c[i]), add = (a, c) => a.map((x, i) => x + c[i]), sc = (a, k) => a.map((x) => x * k), dot = (a, c) => a.reduce((s, x, i) => s + x * c[i], 0), len = (a) => Math.hypot(...a);
  const qrot = (q, v) => { const [x, y, z, w] = q, u = [x, y, z], cr = (a, c) => [a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2], a[0] * c[1] - a[1] * c[0]];
    const t = cr(u, v).map((k, i) => k + w * v[i]), t2 = cr(u, t); return v.map((k, i) => k + 2 * t2[i]); };
  const segseg = (p1, q1, p2, q2) => { let best = 1e9; for (let i = 0; i <= 20; i++) { const a = add(p1, sc(sub(q1, p1), i / 20)), ab = sub(q2, p2), s = Math.max(0, Math.min(1, dot(sub(a, p2), ab) / dot(ab, ab))); best = Math.min(best, len(sub(a, add(p2, sc(ab, s))))); } return best; };
  const res = { forearm_l: [], 'hand_l(+10cm)': [], thigh_l: [] }, contact = {}; let cf = 0; const head = [];
  L.forEach((x, i) => {
    let bd = qrot(x.bq, [0, 1, 0]); if (dot(bd, sub(x.bc, x.vhr)) < 0) bd = sc(bd, -1);
    const tip = add(x.bc, sc(bd, 0.43)), b0 = add(x.bc, sc(bd, -0.43));  // the lab blade: its 86 cm capsule (guard to tip)
    const fa = sub(x.hl, x.la), e = add(x.hl, sc(fa, 0.1 / len(fa)));
    res.forearm_l.push(segseg(x.la, x.hl, b0, tip) * 100); res['hand_l(+10cm)'].push(segseg(x.hl, e, b0, tip) * 100); res.thigh_l.push(segseg(x.th, x.ca, b0, tip) * 100);
    if (x.sw.length) { cf++; for (const n of x.sw) contact[n] = (contact[n] || 0) + 1; }
    if (i % 30 === 0) { const toA = sub(x.ap, x.vp), hands = sub(sc(add(x.vhl, x.vhr), 0.5), x.vp);
      head.push(`${i}:${(Math.atan2(toA[2], toA[0]) * 57.3).toFixed(0)}/${(Math.atan2(hands[2], hands[0]) * 57.3).toFixed(0)}/${(Math.hypot(toA[0], toA[2]) * 100).toFixed(0)}`); }
  });
  for (const [k, v] of Object.entries(res)) console.log(`${k.padEnd(14)} min ${Math.min(...v).toFixed(1)} cm Â· frames under 3 cm ${v.filter((d) => d < 3).length} Â· under 6 cm ${v.filter((d) => d < 6).length} (of ${v.length})`);
  console.log(`frames with any attacker body on the player's sword: ${cf}; by attacker body: ${JSON.stringify(contact)}`);
  console.log('frame: direction to the attacker / the player\'s hands direction (deg) / distance (cm)');
  for (let k = 0; k < head.length; k += 8) console.log('  ' + head.slice(k, k + 8).join('  '));
})();
