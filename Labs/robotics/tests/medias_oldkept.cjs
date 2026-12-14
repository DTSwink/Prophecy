// In medias res: a start frame kept by an older version (here: without the robotics part, the attacker's state, and
// without a format stamp) must not be restored after a reload: it would put the victim and the world back but leave
// the attacker where the last pass left it, every pass. Expected: a note, the run plays from the reset to F, every
// loop pass then matches that run (the world's motion and the attack state, frame by frame), F is kept anew, and the
// next reload starts at F at once.
//   node tests/medias_oldkept.cjs <url> [F] [N]
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2] + (process.argv[2].includes('?') ? '&' : '?') + 'norender', F = +(process.argv[3] || 60), N = +(process.argv[4] || 160);
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });  // (fast: with ?norender)
  const p = await b.newPage({ viewport: { width: 240, height: 180 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; return c; };
  const end = async () => { for (const e of errs.slice(0, 5)) console.log('     ' + e); check(errs.length === 0, `page errors: ${errs.length}`); console.log(ok ? 'PASS' : 'FAIL'); await b.close(); process.exit(ok ? 0 : 1); };
  setTimeout(() => { check(false, 'timed out (15 min)'); end(); }, 15 * 60000);
  await p.addInitScript(([N]) => {
    if (sessionStorage.getItem('okInit')) return; sessionStorage.setItem('okInit', '1'); localStorage.clear(); indexedDB.deleteDatabase('minilab');
    const S = (k, v) => localStorage.setItem('minilab.' + k, JSON.stringify(v));
    S('attackTab', true); S('simOnAttack', true); S('autoReset', false); S('resetEvery', N); S('loopFrom', null); S('playKeys', false); S('speed', 8); S('atk', { attack: 'random', defense: 'parry' });
  }, [N]);
  const ready = () => p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.robot && !window.minilab.loading', null, { timeout: 300000 });
  const frame = () => p.evaluate(() => window.minilab.liveFrame);
  const waitFor = (expr) => p.waitForFunction(expr, null, { timeout: 300000 });
  await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 180000 }); await ready(); await p.keyboard.press('KeyR');
  await waitFor(`window.minilab.liveFrame >= ${F + 20} && window.minilab.liveFrame < ${N}`);
  check(await p.evaluate((F) => window.minilab.startMedias(F), F), `loop ${F} - ${N} started`);
  await p.waitForTimeout(1500);
  // the kept frame as an older version kept it: no robotics part, no format stamp
  check(await p.evaluate(async () => { const m = await import('./js/medias.js'); const k = await m.kept('medias'); if (!k || !k.snap) return false;
    delete k.snap.robotics; delete k.snap.__v; await m.keep('medias', k); return true; }), 'the kept frame made old (no attacker state)');
  await p.reload({ waitUntil: 'domcontentloaded', timeout: 180000 }); await ready();
  check(/older version/.test(await p.evaluate(() => document.getElementById('msg').textContent)), 'a note says the kept frame is from an older version');
  // the run to N, then two loop passes: each matches the run from the reset, frame by frame
  await waitFor(`(() => { const P = window.minilab.clipData().loop.passes, lo = (x) => Math.min(...Object.keys(x).map(Number)); return P.length >= 3 && lo(P[P.length - 1]) === ${F + 1} && lo(P[P.length - 2]) === ${F + 1}; })()`);  // two loop passes (each starts at F + 1)
  const r = await p.evaluate(([F, N]) => { const P = window.minilab.clipData().loop.passes, n = P.length, run = P[n - 3], l1 = P[n - 2];
    const bad = []; for (let f = F + 1; f <= N; f++) if (JSON.stringify(run[f]) !== JSON.stringify(l1[f])) bad.push(f); return { bad, have: Object.keys(l1).length, fromReset: run[1] !== undefined, ranges: P.map((x) => { const k = Object.keys(x).map(Number); return [Math.min(...k), Math.max(...k), k.length]; }) }; }, [F, N]);
  console.log('     passes:', JSON.stringify(r.ranges));
  check(r.fromReset, 'after the reload the run played from the reset, not from the old kept frame');
  check(r.bad.length === 0 && r.have >= N - F, `loop pass 1 vs the run from the reset: frames ${F + 1}-${N} ${r.bad.length ? 'differ from ' + r.bad[0] : 'identical (motion, attack state)'}`);
  // F was kept anew: the next reload starts there
  await p.reload({ waitUntil: 'domcontentloaded', timeout: 180000 }); await ready();
  const first = await p.evaluate(() => new Promise((res) => { const go = () => { const m = window.minilab; if (m && m.liveFrame > 0) res(m.liveFrame); else requestAnimationFrame(go); }; go(); }));
  check(first >= F, `the next reload starts at the kept frame (first frame ${first}, F ${F})`);
  await end();
})();
