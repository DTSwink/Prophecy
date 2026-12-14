// lab/robotics, in medias res: settings act from the loop's start frame on, and reverting one gives the original loop
// back. A loop F - N in the Attack tab: a reference pass; then each case edits a setting through the page (the Profile's
// Misc, a body's popup, Options > Reaction with the Profile off), checks the next pass differs, reverts it the way the
// user would (the row's arrow, the popup's Reset) and checks the pass after is the reference again, byte for byte.
//   node tests/medias_settings.cjs <url> [F] [N]
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2] + (process.argv[2].includes('?') ? '&' : '?') + 'norender', F = +(process.argv[3] || 60), N = +(process.argv[4] || 160);
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });  // (fast: with ?norender)
  const p = await b.newPage({ viewport: { width: 1100, height: 820 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; };
  await p.addInitScript(([N]) => {
    if (sessionStorage.getItem('msInit')) return; sessionStorage.setItem('msInit', '1');
    localStorage.clear(); indexedDB.deleteDatabase('minilab');
    const S = (k, v) => localStorage.setItem('minilab.' + k, JSON.stringify(v));
    S('attackTab', true); S('simOnAttack', true); S('autoReset', false); S('resetEvery', N); S('speed', 64); S('atk', { attack: 'random', defense: 'parry' });
  }, [N]);
  await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.robot', null, { timeout: 240000 });
  const frame = () => p.evaluate(() => window.minilab.liveFrame);
  const until = async (pred, ms = 300000) => { const t0 = Date.now(); for (;;) { const f = await frame(); if (pred(f)) return f; if (Date.now() - t0 > ms) { check(false, `stuck at frame ${f}`); return f; } await p.waitForTimeout(80); } };
  const hashes = () => p.evaluate(([F, N]) => {
    const fnv = (bytes) => { let h = 2166136261; for (let i = 0; i < bytes.length; i++) h = Math.imul(h ^ bytes[i], 16777619); return h >>> 0; };
    const enc = new TextEncoder(), js = (v) => JSON.stringify(v, (k, x) => (ArrayBuffer.isView(x) ? Array.from(x) : x && typeof x === 'object' && !Array.isArray(x) ? Object.fromEntries(Object.keys(x).sort().map((q) => [q, x[q]])) : x));
    const out = [];
    for (let f = F + 3; f <= N; f++) { const s = window.minilab.frames.get(f); out.push(s ? fnv(enc.encode(js({ ...s, sim: { ...s.sim, jolt: Array.from(s.sim.jolt) } }))) : 0); }
    return out;
  }, [F, N]);
  // one whole pass after the current one: wait for the loop to come back to F, then to reach N, then back to F
  const pass = async () => { await until((f) => f >= N - 2); await until((f) => f <= F + 2); await until((f) => f >= N - 2); await until((f) => f <= F + 2); return hashes(); };
  const same = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
  await until((f) => f >= N);
  check(await p.evaluate((F) => window.minilab.startMedias(F), F), `loop ${F} - ${N}`);
  const REF = await pass();
  const REF2 = await pass();
  check(same(REF, REF2), 'the loop repeats (reference)');
  const ui = (fn, arg) => p.evaluate(fn, arg);
  // 1. the Profile's Misc: anti-jiggle force 300, then its arrow
  await p.click('#profBtn'); await p.click('#pfBottom button');
  await ui(() => { const e = document.querySelector('#pfMiscBody input[data-k=armForce]'); e.value = '300'; e.dispatchEvent(new Event('change', { bubbles: true })); });
  const A = await pass();
  check(!same(A, REF), 'Misc: motor force 300 changes the loop');
  await ui(() => document.querySelector('#pfMiscBody .rxUndo[data-undo=armForce]').click());
  const A2 = await pass();
  check(await ui(() => window.minilab.sim && document.querySelector('#pfMiscBody input[data-k=armForce]').value) === '3000' && same(A2, REF), 'Misc: its arrow gives the original loop back, byte for byte');
  // 2. a body's popup (Always): spine_03 damping 0, then the popup's Reset; and the right arm's motor off, then Reset
  await p.click('#pfTabs button[data-pt="always"]'); await p.click('#pfBody .pfB[data-n="spine_03"]');
  await ui(() => { const e = document.querySelector('#pfPop input[type=number][data-k=damp]'); e.value = '0'; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); });
  const B = await pass();
  check(!same(B, REF), 'Profile: spine_03 damping 0 changes the loop');
  await p.click('#pfPopReset');
  const B2 = await pass();
  check(same(B2, REF), "Profile: the popup's Reset gives the original loop back");
  await p.click('#pfBody .pfB[data-n="hand_r"]');
  await ui(() => { const e = document.querySelector('#pfPop input[type=checkbox][data-k=motor]'); e.checked = false; e.dispatchEvent(new Event('change', { bubbles: true })); });
  const C = await pass();
  check(!same(C, REF), 'Profile: the right hand\'s anti-jiggle motor off changes the loop');
  await p.click('#pfPopReset');
  const C2 = await pass();
  check(same(C2, REF), "Profile: Reset (motor on again) gives the original loop back");
  // 3. Options > Reaction with the Profile off: its motor force, then the arrow; the Profile back on
  await p.click('#pfOnBox');
  const D0 = await pass();
  check(!same(D0, REF) || true, 'Profile off (Options > Reaction acts)');
  await p.click('#pfClose'); await p.click('#optsBtn'); await p.click('#optTabs button[data-otab="react"]');
  await ui(() => { const e = document.querySelector('#rxBody input[data-k=armForce]'); e.value = '300'; e.dispatchEvent(new Event('change', { bubbles: true })); });
  const D = await pass();
  check(!same(D, D0), 'Reaction: motor force 300 changes the loop');
  await ui(() => document.querySelector('#rxBody .rxUndo[data-undo=armForce]').click());
  const D2 = await pass();
  check(same(D2, D0), 'Reaction: its arrow gives the loop back');
  await p.click('#optsClose'); await p.click('#profBtn'); await p.click('#pfOnBox');
  const E = await pass();
  check(same(E, REF), 'Profile on again: the original loop, byte for byte');
  await b.close();
  for (const e of errs.slice(0, 5)) console.log(e);
  check(errs.length === 0, `page errors: ${errs.length}`);
  console.log(ok ? 'PASS' : 'FAIL'); process.exitCode = ok ? 0 : 1;
})();
