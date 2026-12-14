// record a played run (keys pressed by playwright at whatever frames), then Play keys: the replay must match it
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 240, height: 160 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.goto(process.argv[2]); await p.waitForFunction('window.minilab && window.minilab.robot && window.minilab.sim && window.minilab.rec.length > 5', null, { timeout: 180000 });
  const N = 260;
  const grab = async () => { await p.waitForFunction((n) => window.minilab.rec.length >= n, N, { timeout: 900000, polling: 300 });
    return p.evaluate((n) => window.minilab.rec.items.slice(0, n).map((it) => JSON.stringify([it.s.pubRoot.map((x) => +x.toFixed(6)), it.robot ? Array.from(it.robot.st.slice(0, 7), (x) => +x.toFixed(6)) : 0, it.cubes ? it.cubes.length : 0])), N); };
  const cmp = (A, B) => { const i = A.findIndex((x, k) => x !== B[k]); return i < 0 ? 'IDENTICAL' : 'differs at tick ' + i; };
  const waitT = (n) => p.waitForFunction((n) => window.minilab.rec.length >= n, n, { timeout: 900000, polling: 100 });
  await p.evaluate(() => { const s = document.getElementById('robotHz'); s.value = '240'; s.dispatchEvent(new Event('change')); });
  if (process.env.ATTACK) { await p.click('#tabAttack'); await p.waitForFunction(() => document.body.classList.contains('attack') && window.minilab.rec.length < 5, null, { timeout: 120000 }); }
  await p.keyboard.press('KeyR');
  // a played run: walk, turn the camera, run, Space (robot), release, throw a cube, sim mode
  await waitT(10); await p.keyboard.down('KeyW');
  await waitT(30); await p.mouse.move(120, 80); await p.mouse.down(); await p.mouse.move(160, 80, { steps: 5 }); await p.mouse.up();
  await waitT(45); await p.keyboard.down('ShiftLeft');
  await waitT(80); await p.keyboard.down('Space'); await waitT(140); await p.keyboard.up('Space');
  await waitT(150); await p.keyboard.up('ShiftLeft'); await p.keyboard.press('KeyB');
  await waitT(190); await p.keyboard.press('Tab'); await waitT(200); await p.keyboard.up('KeyW'); await p.keyboard.down('KeyD');
  await waitT(230); await p.keyboard.up('KeyD');
  const A = await grab();
  await p.click('#playKeys'); await p.waitForTimeout(50);
  const B = await grab();
  await p.keyboard.press('KeyR'); await p.waitForTimeout(50);
  const C = await grab();
  const st = await p.evaluate(() => ({ s: document.getElementById('keysState').textContent, ev: JSON.parse(localStorage.getItem('minilab.keylog')).ev.length }));
  console.log('recorded run vs Play keys replay:', cmp(A, B), '· replay vs replay (T):', cmp(B, C), '· events', st.ev, '· state', st.s, '· robot ticks', A.filter((x) => JSON.parse(x)[1] !== 0).length, 'cubes max', Math.max(...A.map((x) => JSON.parse(x)[2])));
  console.log(JSON.stringify(errs.slice(0, 3)));
  await b.close();
})();
