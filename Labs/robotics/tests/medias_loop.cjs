// In medias res (js/medias.js, GENERAL_WORKFLOW.md), every lab: a loop F - N repeats every frame exactly.
// The first pass runs 0 .. N (after a reset once every model is loaded, as a user runs it); the loop restores F and
// runs F+1 .. N twice; then a reload, which must start at F at once and run the same frames.
//   loop pass 1 vs the first pass, loop pass 2 vs loop pass 1, after the reload vs loop pass 1
// Fail-fast: a page hook hashes every kept frame as the lab stores it (per part); each is compared as soon as it
// arrives and the first frame that differs stops the test with the fields that differ. The Jolt world is compared by
// its motion hash where the sim keeps one (lab/robotics): Jolt's bytes also hold its cache
// of overlapping but not touching body pairs (no contact), which depends on its broadphase's history (neither saved
// nor restored by Jolt), so a restored world can cache fewer of them (the count is printed).
// Fast: the page with ?norender (no drawing; RENDER=1 draws), Chrome's frame cap and vsync off, the game's fps cap at
// x64 (the cap only, the game's dt is fixed): a case is seconds, cases can run side by side.
//   node tests/medias_loop.cjs <url> [attack|lab] [F] [N]   (attack: lab/robotics' Attack tab; a lab without it runs its own)
//   SETUP='{"atk":{"defense":"dodge"}}': stored options over the defaults; KEYS='[[80,"Space"]]': keys pressed in the
//   first pass at those frames (recorded, then replayed by the loop: Play keys); IDBGONE=1: IndexedDB emptied at each
//   reload (the kept frame from its localStorage copy, as an embedded page that keeps only localStorage)
const { chromium } = require('playwright');
(async () => {
  const url = process.env.RENDER ? process.argv[2] : process.argv[2] + (process.argv[2].includes('?') ? '&' : '?') + 'norender', tab = process.argv[3] || 'attack', F = +(process.argv[4] || 60), N = +(process.argv[5] || 240);
  const SOFTFIRST = !!process.env.SOFTFIRST;  // (robot hand-off cases: the first pass may part from the loops, see robot.js reapply)
  const SETUP = JSON.parse(process.env.SETUP || '{}'), KEYS = JSON.parse(process.env.KEYS || '[]'), STALL = 90000;
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });  // (uncapped frames)
  const p = await b.newPage({ viewport: { width: 240, height: 180 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message + ' @ ' + (e.stack || '').split(String.fromCharCode(10)).slice(1, 3).join(' | ')));
  p.on('console', (m) => { if (m.type() === 'error' || /in medias res/.test(m.text())) errs.push('CONSOLE ' + m.text().slice(0, 300)); });
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; return c; };
  const end = async (msg) => {
    if (msg) check(false, msg);
    for (const e of errs.slice(0, 5)) console.log('     ' + e);
    if (errs.length) check(false, `page errors: ${errs.length}`); else console.log('ok   page errors: 0');
    console.log(ok ? 'PASS' : 'FAIL'); await b.close(); process.exit(ok ? 0 : 1);
  };
  setTimeout(() => end('timed out (20 min)'), 20 * 60000);  // (closes its browser: a killed test leaves it running)
  await p.addInitScript(([tab, N, SETUP, IDBGONE, INIT]) => {
    if (INIT) (0, eval)(INIT);  // INIT='...': code run before the page's own (experiments: globals the lab reads)
    if (IDBGONE && sessionStorage.getItem('mlInit')) indexedDB.deleteDatabase('minilab');  // IDBGONE=1: the page's IndexedDB gone at each reload (only localStorage kept)
    if (!sessionStorage.getItem('mlInit')) {
      sessionStorage.setItem('mlInit', '1'); localStorage.clear(); indexedDB.deleteDatabase('minilab'); indexedDB.deleteDatabase('mltest');
      const S = (k, v) => localStorage.setItem('minilab.' + k, JSON.stringify(v));
      S('attackTab', tab === 'attack'); S('simOnAttack', true); S('simOn', true); S('autoReset', false); S('resetEvery', N); S('loopFrom', null); S('playKeys', false); S('speed', 64);
      S('atk', { attack: 'random', defense: 'parry' });
      for (const [k, v] of Object.entries(SETUP)) S(k, k === 'atk' ? { attack: 'random', defense: 'parry', ...v } : v);
    }
    // the hook: every kept frame, as stored: [pass, frame, per-part hashes]; the frames themselves per pass (a pass
    // starts where the frame number goes down)
    const fnv = (bytes, h = 2166136261) => { for (let i = 0; i < bytes.length; i++) h = Math.imul(h ^ bytes[i], 16777619); return h >>> 0; };
    const enc = new TextEncoder();
    const js = (v) => JSON.stringify(v, (k, x) => (ArrayBuffer.isView(x) ? Array.from(x) : x && typeof x === 'object' && !Array.isArray(x) ? Object.fromEntries(Object.keys(x).sort().map((q) => [q, x[q]])) : x));  // (key order and a key holding undefined are not state)
    const parts = (s) => { const h = {}; for (const [k, v] of Object.entries(s || {})) {
      if (k === 'sim' && v && v.jolt) { const { jolt, js: sj, motion, ...rest } = v; h['sim.jolt'] = fnv(jolt); if (motion !== undefined) h['sim.motion'] = motion; h['sim.js'] = fnv(enc.encode(js(sj))); h['sim.rest'] = fnv(enc.encode(js(rest))); }
      else h[k] = fnv(enc.encode(js(v))); } return h; };
    window.__ml = { log: [], passes: {}, pass: 0, last: -1 };
    const hook = () => {
      const m = window.minilab; if (!m || !m.frames) { setTimeout(hook, 5); return; }  // (a timer: the fast loop of ?norender can starve animation frames)
      const fr = m.frames, set = fr.set.bind(fr), M = window.__ml;
      fr.set = (k, v) => {
        if (k < M.last) { M.pass++; delete M.passes[M.pass - 4]; }
        M.last = k; (M.passes[M.pass] = M.passes[M.pass] || new Map()).set(k, v); M.log.push([M.pass, k, parts(v)]);
        return set(k, v);
      };
    };
    setTimeout(hook, 0);
    // a pass's frames kept across the reload (IndexedDB, structured clone): read only when the reloaded run differs
    const db = (fn) => new Promise((res, rej) => { const r = indexedDB.open('mltest', 1); r.onupgradeneeded = () => r.result.createObjectStore('f'); r.onerror = () => rej(r.error);
      r.onsuccess = () => { const d = r.result; fn(d, (v) => { d.close(); res(v); }, rej); }; });
    window.__mlStore = (pass) => db((d, ok, no) => { const tx = d.transaction('f', 'readwrite'); tx.objectStore('f').put([...window.__ml.passes[pass]], 'L1'); tx.oncomplete = () => ok(true); tx.onerror = () => no(tx.error); });
    window.__mlLoad = () => db((d, ok, no) => { const q = d.transaction('f').objectStore('f').get('L1'); q.onsuccess = () => ok(new Map(q.result)); q.onerror = () => no(q.error); });
    // the fields that differ between two kept frames (typed arrays: the first index)
    window.__mlDiff = (a, b, lim = 8) => { const out = []; const walk = (a, b, path) => { if (out.length >= lim || a === b) return; if (typeof a === 'number' && typeof b === 'number' && Number.isNaN(a) && Number.isNaN(b)) return;
      if (typeof a !== 'object' || typeof b !== 'object' || !a || !b) { out.push(path + ': ' + String(JSON.stringify(a)).slice(0, 100) + ' vs ' + String(JSON.stringify(b)).slice(0, 100)); return; }
      if (ArrayBuffer.isView(a) || ArrayBuffer.isView(b)) { const n = Math.max(a.length, b.length); for (let i = 0; i < n; i++) if (a[i] !== b[i] && !(Number.isNaN(a[i]) && Number.isNaN(b[i]))) { out.push(path + '[' + i + '] ' + a[i] + ' vs ' + b[i] + ' (len ' + a.length + ' / ' + b.length + ')'); return; } return; }
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) walk(a[k], b[k], path + '.' + k); }; walk(a, b, ''); return out; };
  }, [tab, N, SETUP, !!process.env.IDBGONE, process.env.INIT || '']);
  const take = () => p.evaluate(() => (window.__ml ? window.__ml.log.splice(0) : []));
  // a part differs? (motion: Jolt's bytes may differ when its motion hash is the same: the no-contact pair cache)
  let cache = 0;
  const differs = (A, B, motion) => { for (const k of new Set([...Object.keys(A), ...Object.keys(B)])) {
    if (A[k] === B[k]) continue;
    if (motion && k === 'sim.jolt' && A['sim.motion'] !== undefined && A['sim.motion'] === B['sim.motion']) { cache++; continue; }
    return k; } return null; };
  // follow the log until done(entry) says so; onEntry may return a failure message (stops at once)
  const follow = async (onEntry, done, what, stall = STALL) => {
    let t = Date.now();
    for (;;) {
      const L = await take();
      if (L.length) t = Date.now();
      for (const e of L) { const bad = await onEntry(e); if (bad) await end(`${what}: ${bad}`); if (done(e)) return e; }
      if (Date.now() - t > stall) await end(`${what}: no frame stored for ${stall / 1000} s (stuck)`);
      await p.waitForTimeout(120);
    }
  };
  const ready = () => p.waitForFunction('window.minilab && window.minilab.sim && (window.minilab.robot === undefined || window.minilab.robot) && !window.minilab.loading', null, { timeout: 300000 });
  await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 180000 }); await ready();  // (the models load after: ready())
  await p.keyboard.press('KeyR');  // a reset once every model is loaded: the run as the user has it
  await take();
  // pass 1: 0 .. N, the keys at their frames
  const keys = KEYS.slice(), ref0 = {}; let p0 = null, reset = false;
  await follow(async ([ps, k, h]) => {
    if (!reset && k > 5) return null; reset = true;  // (frames from before the reset: the run went on while loading)
    while (keys.length && k >= keys[0][0]) { const [, code] = keys.shift(); await p.keyboard.press(code); console.log(`  key ${code} at frame ${k}`); }
    if (k > F && k <= N) ref0[k] = h; p0 = ps; return null;
  }, ([, k]) => reset && k >= N, 'the first pass');
  for (let f = F + 1; f <= N; f++) if (!ref0[f]) await end(`the first pass: frame ${f} not stored`);
  const info = await p.evaluate(() => { const s = window.minilab.frames.get(window.minilab.liveFrame) || {}; return { parts: Object.keys(s), kb: s.sim && s.sim.jolt ? s.sim.jolt.length / 1024 : 0, robot: !!window.minilab.robotOn }; });
  console.log(`pass 1: frames 0-${N}, parts ${info.parts.join(' ')}, Jolt ${info.kb.toFixed(0)} KB a frame, robot on at N: ${info.robot}`);
  // the loop: two passes, each frame checked as it comes
  await p.evaluate(() => { window.minilab.opt.autoReset = false; });
  check(await p.evaluate((F) => window.minilab.startMedias(F), F), `loop ${F} - ${N} started`);
  const deepIn = (pa, pb, k) => p.evaluate(([pa, pb, k]) => { const P = window.__ml.passes; return P[pa] && P[pb] ? window.__mlDiff(P[pa].get(k), P[pb].get(k)) : ['(pass gone)']; }, [pa, pb, k]);
  const ref1 = {}; let L1 = null, L2 = null, firstNote = null; cache = 0;
  await follow(async ([ps, k, h]) => {
    if (k <= F || k > N) return null;
    if (L1 === null) L1 = ps;
    if (ps === L1) { ref1[k] = h; const d = differs(ref0[k], h, true); if (!d) return null;
      if (SOFTFIRST) { if (!firstNote) firstNote = `note loop pass 1 vs the first pass: from frame ${k} (${d}): the live run is never written back into, and Jolt's joint history is not in its state (SOFTFIRST)`; return null; }
      return `loop pass 1 vs the first pass: frame ${k} differs (${d})\n     ` + (await deepIn(p0, ps, k)).join('\n     '); }
    if (L2 === null && firstNote) { L2 = ps; console.log(firstNote); cache = 0; }
    if (L2 === null) { L2 = ps; check(true, `loop pass 1 vs the first pass: frames ${F + 1}-${N} identical (every part${cache ? `; Jolt's no-contact pair cache differs in ${cache} frames` : ''})`); cache = 0; }
    const d = differs(ref1[k], h, true); return d && `loop pass 2 vs loop pass 1: frame ${k} differs (${d})\n     ` + (await deepIn(L1, ps, k)).join('\n     ');
  }, ([ps, k]) => ps === L2 && k >= N, 'the loop');
  check(true, `loop pass 2 vs loop pass 1: frames ${F + 1}-${N} identical (every part${cache ? `; Jolt's no-contact pair cache differs in ${cache} frames` : ''})`);
  // loop pass 1's frames kept in the page's IndexedDB (a reload empties the page): only read if the reloaded run differs
  await p.evaluate((L1) => window.__mlStore(L1), L1);
  // a reload: the kept frame F, at once
  console.log('reloading'); cache = 0;
  await p.reload({ waitUntil: 'domcontentloaded', timeout: 180000 });
  let first = null;
  await follow(async ([ps, k, h]) => {
    if (first === null && k === 0) return null;  // (the page's frame 0 at load, before the kept frame is restored)
    if (first === null) { first = k; if (!check(k >= F && k <= F + 1, `after a reload the run starts at the kept frame: first frame stored ${k} (F ${F})`)) return 'replayed from the start'; }
    if (k <= F || k > N) return null;
    const d = differs(ref1[k], h, true); if (!d) return null;
    return `after the reload vs loop pass 1: frame ${k} differs (${d})\n     ` + (await p.evaluate(async ([ps, k]) => window.__mlDiff((await window.__mlLoad()).get(k), window.__ml.passes[ps].get(k)), [ps, k])).join('\n     ');
  }, ([, k]) => k >= N, 'the reloaded run', 300000);  // (the models load again first)
  check(true, `after the reload vs loop pass 1: frames ${F + 1}-${N} identical (every part${cache ? `; Jolt's no-contact pair cache differs in ${cache} frames` : ''})`);
  await end();
})();
