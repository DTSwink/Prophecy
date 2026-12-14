// lab/robotics: sim mode survives robotics (Nov 12: "when i die/revive i lose sim mode"). Lab tab, sim mode on (Tab),
// Backspace (dead), Backspace (revive): Get Up, back to the NN, sim mode on again with the character simulated; the
// same after Space (robotics and back). Sim mode off stays off.   node tests/deadrevive_sim.cjs <url>
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.addInitScript(() => { localStorage.setItem('minilab.attackTab', 'false'); localStorage.setItem('minilab.simOn', 'false'); localStorage.setItem('minilab.cylSpeed', '0'); });
  await p.goto(process.argv[2]);
  await p.waitForFunction('window.minilab && window.minilab.robot && window.minilab.sim && window.minilab.rec.length > 5', null, { timeout: 240000 });
  const frames = (n) => p.evaluate((n) => new Promise((res) => { let k = 0; const f = () => (++k >= n ? res() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  const st = () => p.evaluate(() => ({ simOn: window.minilab.simOn, robotOn: window.minilab.robotOn, active: !!window.minilab.sim.active }));
  await p.evaluate(() => { window.minilab.cyl.speed = 0; });
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; };
  await p.focus('#gl'); await p.keyboard.press('Tab'); await frames(60);
  let s = await st(); check(s.simOn && !s.robotOn, 'Tab: sim mode on');
  await p.keyboard.press('Backspace'); await frames(90);
  s = await st(); check(s.robotOn && !s.simOn, 'Backspace: dead (robotics, sim mode paused)');
  await p.keyboard.press('Backspace');
  await p.waitForFunction(() => !window.minilab.robotOn, null, { timeout: 120000, polling: 200 }); await frames(60);
  s = await st(); check(!s.robotOn && s.simOn && s.active, `Backspace: revived, Get Up, back to the NN: sim mode ${s.simOn ? 'on' : 'off'}, character simulated ${s.active}`);
  await p.keyboard.down('Space'); await frames(20); await p.keyboard.up('Space'); await frames(10);
  if ((await st()).robotOn) { await p.keyboard.press('Space'); }
  await p.waitForFunction(() => !window.minilab.robotOn, null, { timeout: 120000, polling: 200 }); await frames(60);
  s = await st(); check(!s.robotOn && s.simOn, 'Space: robotics and back: sim mode on');
  await p.keyboard.press('Tab'); await frames(30); await p.keyboard.press('Backspace'); await frames(60); await p.keyboard.press('Backspace');
  await p.waitForFunction(() => !window.minilab.robotOn, null, { timeout: 120000, polling: 200 }); await frames(60);
  s = await st(); check(!s.simOn, 'sim mode off before: still off after dead / revive');
  await b.close();
  for (const e of errs) console.log(e);
  check(errs.length === 0, `page errors: ${errs.length}`);
  console.log(ok ? 'PASS' : 'FAIL'); process.exitCode = ok ? 0 : 1;
})();
