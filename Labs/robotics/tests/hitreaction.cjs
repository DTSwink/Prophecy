// The hit reaction in the Attack tab (sim mode, defense off): per attack from its first contact, how far the simulated
// body is from the pose it is driven to (spine_05, head, hands, pelvis; cm), the peak, the time back under 3 cm, the
// rebounds (local peaks over 2 cm after the first), and how far the NN pose itself moves (pelvis, 0.5 s).
// node tests/hitreaction.cjs <url> [frames] [variant: full | nofeedback | nodamping | nobalance | none]   (REACT='{json}': Options > Reaction values; PROFILE='{json}': the Profile, else off)
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], N = +(process.argv[3] || 900), variant = process.argv[4] || 'full';
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  const r = { rate: process.env.RATE || '', servo: process.env.SERVO || '', react: process.env.REACT || '', profile: process.env.PROFILE || '' };
  await p.addInitScript(([v, r]) => {
    if (v === 'nofeedback' || v === 'none') window.__noFeedback = true;
    if (v === 'nodamping' || v === 'none') globalThis.__noDamping = true;
    if (v === 'nobalance' || v === 'none') globalThis.__noBalance = true;  // no root self balancing
    localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.attackTab', 'true');
    if (r.rate) { localStorage.setItem('minilab.robotHz', r.rate); localStorage.setItem('minilab.physics240', 'true'); }  // RATE=60|240: the physics rate
    if (r.react) localStorage.setItem('minilab.react', r.react);  // REACT='{"pushMax":0}': Options > Reaction
    localStorage.setItem('minilab.profile', r.profile || '{"on":false}');  // the Unreal chain unless PROFILE='{json}' (the Profile panel's state)
    if (r.servo) globalThis.__servoHz = +r.servo;  // SERVO=240: the servo every physics step (before Nov 12)
  }, [variant, r]);
  await p.goto(url); await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && document.body.classList.contains("attack")', null, { timeout: 240000 });
  await p.evaluate(([atkName, bone]) => {
    const e = document.getElementById('atkDefense'); e.value = 'off'; e.dispatchEvent(new Event('change'));
    if (atkName) { const a = document.getElementById('atkAttack'); a.value = atkName; a.dispatchEvent(new Event('change')); }  // ATTACK=hookL: one family only
    if (bone) { const a = document.getElementById('atkBone'); a.value = bone; a.dispatchEvent(new Event('change')); }  // BONE=head
  }, [process.env.ATTACK || '', process.env.BONE || '']);
  await p.evaluate(() => {
    const m = window.minilab, names = m.rig.names, B = ['pelvis', 'spine_05', 'head', 'hand_l', 'hand_r', 'spine_03'].map((n) => names.indexOf(n)), FT = ['foot_l', 'foot_r'].map((n) => names.indexOf(n));
    window.__log = []; let f = 0;
    const pb = m.sim.bodyOf('pelvis');
    window.__probe = (pose, sp) => { const h = m.hitEv, ev = h && h.cur ? h.events.length : 0, fo = m.sim.foe;
      let fd = null; if (fo && !fo.parked) { const o = fo.bodies[pb].GetPosition(); fd = Math.hypot(o.GetX() - sp.P[B[0]][0], o.GetZ() - sp.P[B[0]][2]) * 100; }  // attacker pelvis - player pelvis (physical, horizontal, cm)
      const cs = m.sim.foeContacts ? [...m.sim.foeContacts.values()].map((c) => `${c.p}:${c.f}`).join(' ') : '';  // touching pairs this frame (player body : attacker body)
      const g = m.sim.mag, pm = g ? [g.lin[pb], g.ang[pb]] : null;  // the pelvis' magnetization
      const rt = m.agent.curRoot, rf = Math.hypot(rt[0] - (sp.P[FT[0]][0] + sp.P[FT[1]][0]) / 2, rt[2] - (sp.P[FT[0]][2] + sp.P[FT[1]][2]) / 2) * 100;  // root to the simulated feet midpoint (cm)
      window.__log.push({ hr: [...sp.R[B[2]]], f: f++, ev, fd, cs, pm, bal: m.agent.balance ? 1 : 0, rf, d: B.map((i) => Math.hypot(...[0, 1, 2].map((k) => sp.P[i][k] - pose.P[i][k])) * 100), pel: [...pose.P[B[0]]], ppel: [...sp.P[B[0]]], feet: FT.map((i) => [...pose.P[i]]), who: h && h.cur ? `${h.cur.attacker} -> ${h.cur.victim} (${h.cur.family})` : '' }); };
  });
  if (process.env.SWORD) await p.evaluate(() => { if (!window.minilab.opt.sword) window.minilab.setSwordForTests(true); });
  await p.keyboard.press('KeyR');
  await p.waitForFunction((n) => window.__log.length >= n, N, { timeout: 1800000, polling: 500 });
  const L = await p.evaluate(() => window.__log);
  if (process.env.DUMP) require('fs').writeFileSync(process.env.DUMP, JSON.stringify(L));  // the per-frame log (JSON) for offline analysis
  const starts = []; for (let i = 1; i < L.length; i++) if (L[i].ev > L[i - 1].ev) starts.push(i);
  { // head jiggle: the simulated head's angular velocity per frame (from its rotation), reversals (> 90 deg apart, both over
    // 1 rad/s) in the 45 frames after each hit, and the mean change per frame (rad/s)
    const wOf = (A, B) => { const R = [0, 1, 2].map((r) => [0, 1, 2].map((c) => A[3 * r] * B[3 * c] + A[3 * r + 1] * B[3 * c + 1] + A[3 * r + 2] * B[3 * c + 2]));
      const ang = Math.acos(Math.max(-1, Math.min(1, (R[0][0] + R[1][1] + R[2][2] - 1) / 2))), s2 = 2 * Math.sin(ang) || 1;
      return [(R[1][2] - R[2][1]) / s2 * ang * 60, (R[2][0] - R[0][2]) / s2 * ang * 60, (R[0][1] - R[1][0]) / s2 * ang * 60]; };
    let rev = 0, chg = 0, c = 0;
    for (const s0 of starts) { let prev = null; for (let i = s0 + 1; i < Math.min(L.length, s0 + 45); i++) { const w = wOf(L[i].hr, L[i - 1].hr), n = Math.hypot(...w);
      if (prev) { const pn = Math.hypot(...prev); if (n > 1 && pn > 1 && w[0] * prev[0] + w[1] * prev[1] + w[2] * prev[2] < 0) rev++; chg += Math.hypot(w[0] - prev[0], w[1] - prev[1], w[2] - prev[2]); c++; } prev = w; } }
    console.log(`head jiggle: ${rev} angular velocity reversals in the 45 frames after ${starts.length} hits (${(rev / Math.max(1, starts.length)).toFixed(1)} per hit), mean change ${(chg / Math.max(1, c)).toFixed(2)} rad/s per frame`);
  }
  const rows = starts.map((s) => {
    const w = L.slice(s, Math.min(L.length, s + 90)), parts = [0, 1, 2, 3, 4].map((k) => {
      const d = w.map((x) => x.d[k]), pk = Math.max(...d), at = d.indexOf(pk);
      let back = d.findIndex((x, i) => i > at && x < 3); back = back < 0 ? null : back;
      let reb = 0; for (let i = at + 2; i < d.length - 1; i++) if (d[i] > 2 && d[i] > d[i - 1] && d[i] >= d[i + 1] && d[i] > d[i - 2]) reb++;
      return { pk, back, reb };
    });
    const pel = w.length > 30 ? Math.hypot(w[30].pel[0] - w[0].pel[0], w[30].pel[2] - w[0].pel[2]) * 100 : 0;
    return { s, parts, pel };
  });
  // feet over the 45 frames after each hit (the NN pose): slide = horizontal travel while the foot is within 0.5 cm of its
  // lowest height in the window, lifts = times it rises 1.5 cm above that (steps)
  const feetOf = (st) => [0, 1].map((k) => { const w = L.slice(st, st + 45).map((x) => x.feet[k]), lo = Math.min(...w.map((p) => p[1]));
    let slide = 0, lifts = 0, up = false;
    for (let i = 1; i < w.length; i++) { if (w[i][1] < lo + 0.005 && w[i - 1][1] < lo + 0.005) slide += Math.hypot(w[i][0] - w[i - 1][0], w[i][2] - w[i - 1][2]);
      if (!up && w[i][1] > lo + 0.015) { lifts++; up = true; } else if (up && w[i][1] < lo + 0.005) up = false; }
    return { slide: slide * 100, lifts }; });
  rows.forEach((r) => { r.feet = feetOf(r.s); });
  const avg = (f) => rows.length ? rows.reduce((a, r) => a + f(r), 0) / rows.length : 0;
  const nm = ['pelvis', 'spine_05', 'head', 'hand_l', 'hand_r'];
  console.log(`${variant}: ${rows.length} attacks with contact over ${L.length} frames`);
  nm.forEach((n, k) => console.log(`  ${n.padEnd(8)} peak ${avg((r) => r.parts[k].pk).toFixed(1)} cm · back under 3 cm after ${avg((r) => r.parts[k].back ?? 90).toFixed(1)} frames · rebounds ${avg((r) => r.parts[k].reb).toFixed(2)}`));
  console.log(`  NN pelvis moved ${avg((r) => r.pel).toFixed(1)} cm in 0.5 s after the hit`);
  console.log(`  feet in the 0.75 s after a hit: planted slide ${avg((r) => r.feet[0].slide + r.feet[1].slide).toFixed(1)} cm, steps ${avg((r) => r.feet[0].lifts + r.feet[1].lifts).toFixed(2)}`);
  console.log('per hit: victim body, peaks pelvis spine_03 spine_05 head hand_l hand_r (cm), head back under 5 cm (frames)');
  for (const st of starts) { const w = L.slice(st, st + 90), pk = [0, 5, 1, 2, 3, 4].map((j) => Math.max(...w.map((x) => x.d[j]))), hd = w.map((x) => x.d[2]), at = hd.indexOf(Math.max(...hd));
    let back = hd.findIndex((x, i) => i >= at && x < 5); if (back < 0) back = 90;
    console.log(`  ${String(st).padStart(5)} ${L[st].who.padEnd(34)} ${pk.map((x) => x.toFixed(1).padStart(5)).join(' ')}  head<5cm at ${back}`); }
  if (process.env.SERIES) for (const st of starts.slice(0, +process.env.SERIES)) {  // the same columns as the Unreal capture's series
    console.log(`--- hit at frame ${st}: ${L[st].who}`);
    for (let k = -2; k < 60 && st + k < L.length; k += 3) { const x = L[st + k], b = L[st - 1];
      console.log(`  ${String(k).padStart(3)}  dev ${[0, 5, 1, 2, 3, 4].map((j) => x.d[j].toFixed(1).padStart(5)).join(' ')}  phys pelvis moved ${(Math.hypot(x.ppel[0] - b.ppel[0], x.ppel[2] - b.ppel[2]) * 100).toFixed(1).padStart(5)}  vis pelvis moved ${(Math.hypot(x.pel[0] - b.pel[0], x.pel[2] - b.pel[2]) * 100).toFixed(1).padStart(5)}`); }
  }
  const balOn = L.filter((x) => x.bal).length, late = starts.flatMap((s) => L.slice(s + 60, s + 66)).map((x) => x.rf);
  console.log(`root self balancing active ${(100 * balOn / L.length).toFixed(0)}% of frames; root to the simulated feet midpoint 60-65 frames after each hit: mean ${(late.reduce((a, b) => a + b, 0) / Math.max(1, late.length)).toFixed(1)} cm`);
  const fds = L.map((x) => x.fd).filter((x) => x !== null && x !== undefined), after = starts.length ? L.slice(starts[0]).map((x) => x.fd).filter((x) => x != null) : [];
  if (fds.length) console.log(`attacker-player pelvis distance (cm): after the first hit min ${Math.min(...after).toFixed(1)} mean ${(after.reduce((a, b) => a + b, 0) / Math.max(1, after.length)).toFixed(1)} max ${Math.max(...after).toFixed(1)}; at each hit ${starts.map((s) => (L[s].fd ?? 0).toFixed(0)).join(' ')}`);
  console.log(JSON.stringify(errs.slice(0, 3)));
  await b.close();
})();
