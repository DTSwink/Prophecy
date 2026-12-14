// lab/robotics: the one shared world in the page (Nov 11). node tests/oneworld_live.cjs <url>
// Lab tab: the robot is hosted in the characters' world at 240 Hz; sim mode on (the character simulated), then
// robotics (Backspace) for 6 s idle / walking (the robot stands and moves), back to the NN, sim mode again; the bar's
// hit -> robotics -> NN; then the Attack tab in sim mode (the fighters at 240 Hz) with hits. No page errors.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  p.on('console', (m) => { if (m.type() === 'error') errs.push('CONSOLE ' + m.text()); });
  await p.addInitScript(() => { localStorage.setItem('minilab.attackTab', 'false'); localStorage.setItem('minilab.simOnLab', 'false'); });
  await p.goto(process.argv[2]);
  await p.waitForFunction('window.minilab && window.minilab.robot && window.minilab.sim && window.minilab.rec.length > 5', null, { timeout: 240000 });
  const frames = (n) => p.evaluate((n) => new Promise((res) => { let k = 0; const f = () => (++k >= n ? res() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  const info = () => p.evaluate(() => { const m = window.minilab, r = m.robot; return { hosted: r.host === m.sim, hz: m.sim.hz, robotHz: r.hz, it: r.iterations, on: m.robotOn, simOn: m.simOn, pelvis: m.robotCur ? m.robotCur[0].p : null, parked: r.parked, nnPelvis: m.agent.published()[1].P[0] }; });
  let ok = true; const check = (c, msg) => { console.log((c ? 'ok   ' : 'FAIL ') + msg); if (!c) ok = false; };
  const barSpeed = await p.evaluate(() => { const m = window.minilab, c = m.cyl, v = c.speed; c.speed = 0; m.opt.robotHold = 6; return v; });  // the bar still, robotics held (6 = stay)  // the bar still for the idle / walk part
  let s = await info();
  check(s.hosted && s.hz === 240 && s.robotHz === 240 && s.parked, `robot hosted in the characters' world: sim ${s.hz} Hz, robot ${s.robotHz} Hz, iterations ${s.it}, parked ${s.parked}`);
  await p.evaluate(() => window.minilab.toggleSim()); await frames(120);
  s = await info(); check(s.simOn, 'sim mode on (the character simulated at 240 Hz)');
  await p.evaluate(() => window.minilab.toggleRobot()); await frames(60);
  s = await info(); check(s.on && !s.simOn && s.pelvis && s.pelvis[2] > 0.7, `robotics: pelvis ${s.pelvis && s.pelvis[2].toFixed(2)} m after 1 s idle`);
  const p0 = s.pelvis;
  await p.keyboard.down('KeyD'); await frames(180); await p.keyboard.up('KeyD'); await frames(60);
  s = await info(); const moved = Math.hypot(s.pelvis[0] - p0[0], s.pelvis[1] - p0[1]);
  check(s.on && s.pelvis[2] > 0.7, `robotics after 3 s walking sideways (D, away from the bar) + 1 s: pelvis ${s.pelvis[2].toFixed(2)} m, moved ${moved.toFixed(2)} m`);
  await p.evaluate(() => window.minilab.toggleRobot()); await frames(90);
  s = await info(); check(!s.on && s.parked && s.nnPelvis[1] > 0.7, `back to the NN: robot parked ${s.parked}, NN pelvis ${s.nnPelvis[1].toFixed(2)} m`);
  await p.evaluate(() => window.minilab.toggleSim()); await frames(120);
  s = await info(); check(s.simOn, 'sim mode on again after robotics');
  await p.evaluate(() => window.minilab.toggleSim()); await frames(30);
  // the bar: hit -> robotics -> back (Options default: robotics on a bar hit)
  await p.evaluate((v) => { const m = window.minilab; m.cyl.speed = v; m.opt.robotHold = 0.5; }, barSpeed); await p.keyboard.press('KeyT'); await frames(600);
  const hits = await p.evaluate(() => window.minilab.stats.hits);
  check(hits > 0, `the bar hit the character ${hits} times in 10 s (robotics, then the NN)`);
  // the Attack tab, sim mode
  await p.click('#tabAttack'); await frames(30);
  await p.evaluate(() => { if (!window.minilab.simOn) window.minilab.toggleSim(); }); await frames(900);
  const at = await p.evaluate(() => ({ simOn: window.minilab.simOn, hz: window.minilab.sim.hz, foe: !!(window.minilab.sim.foe && !window.minilab.sim.foe.parked), ev: window.minilab.hitEv ? window.minilab.hitEv.events.length : 0 }));
  check(at.simOn && at.hz === 240 && at.foe, `Attack tab, sim mode at ${at.hz} Hz, the attacker simulated; hit events ${at.ev}`);
  await b.close();
  for (const e of errs) console.log(e);
  check(errs.length === 0, `page errors: ${errs.length}`);
  console.log(ok ? 'PASS' : 'FAIL'); process.exitCode = ok ? 0 : 1;
})();
