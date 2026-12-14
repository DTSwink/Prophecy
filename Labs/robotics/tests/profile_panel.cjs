// lab/robotics: the Profile panel (Nov 12). Defaults: on, Always = the Unreal setup (the sim's body equals the Reaction
// path's), Hit = Always. A click opens a body's values, a double-click selects it and every body below; an Always edit
// reaches the sim live, a Hit edit acts at a hit (then blends back to Always; switches hold switchBack); the popup's
// Reset and the panel's Save / Reset; the big checkbox (off: Options > Reaction again); Misc; a real hit in the Attack
// tab goes through the Hit tab.   node tests/profile_panel.cjs <url>
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1100, height: 820 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message + ' @ ' + (e.stack || '').split(String.fromCharCode(10)).slice(1, 3).join(' | ')));
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; };
  await p.addInitScript(() => { if (!sessionStorage.getItem('pfInit')) { sessionStorage.setItem('pfInit', '1'); for (const k of ['profile', 'pfTab', 'react']) localStorage.removeItem('minilab.' + k); localStorage.setItem('minilab.attackTab', 'false'); localStorage.setItem('minilab.simOn', 'true'); } });
  const ready = () => p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.simOn && window.minilab.rec.length > 5', null, { timeout: 240000 });
  await p.goto(process.argv[2]); await ready();
  const PF = () => p.evaluate(async () => { const m = await import('/js/profile.js'); return JSON.parse(JSON.stringify(m.profile)); });
  const body = () => p.evaluate(() => { const s = window.minilab.sim, n = s.phys.bodies.length, nm = (i) => s.rig.names[s.phys.bodies[i].bone];
    return { motors: [...(s.armMotors || new Map()).keys()].map(nm).sort(), limOn: [...Array(n).keys()].filter((i) => s.limOn[i]).map(nm).sort(), tol: Array.from(s.tol.lin).concat(Array.from(s.tol.ang)), lin: Array.from(s.mag.lin), snap: !!s.mag.snap, damp: s.damp ? s.damp.slice() : null }; });
  let pf = await PF(); const on0 = await body();
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  check(pf.on && Object.keys(pf.always).length === 23 && same(pf.hit, pf.always) && pf.always.spine_03.damp === 100 && pf.always.thigh_l.tolL === 7 && pf.always.hand_r.motor && !pf.always.hand_l.motor && pf.always.head.limits, 'defaults: on, Always = Unreal setup, Hit = Always');
  // the same body as the Unreal (Reaction) path
  await p.evaluate(async () => { const m = await import('/js/profile.js'); m.profile.on = false; window.minilab.sim.applyProfile(); });
  const off0 = await body();
  await p.evaluate(async () => { const m = await import('/js/profile.js'); m.profile.on = true; window.minilab.sim.applyProfile(); });
  check(same(on0.motors, off0.motors) && same(on0.limOn, off0.limOn) && same(on0.tol, off0.tol) && same(on0.lin, off0.lin) && on0.snap && !off0.snap, `the Profile's defaults = the Unreal body: motors ${on0.motors}, limits ${on0.limOn}, tolerances and strengths equal`);
  // the panel
  await p.click('#profBtn');
  await p.click('#pfTabs button[data-pt="always"]');
  await p.click('#pfBody .pfB[data-n="spine_03"]');
  let pop = await p.evaluate(() => ({ t: document.querySelector('#pfPop b').textContent, below: document.querySelector('#pfPop .pfPopHead span').textContent, damp: document.querySelector('#pfPop input[type=number][data-k=damp]').value, tol: document.querySelector('#pfPop input[type=number][data-k=tolL]').value, sel: [...document.querySelectorAll('#pfBody .pfB.sel')].map((g) => g.dataset.n) }));
  check(pop.t === 'spine_03' && !pop.below && pop.damp === '100' && pop.tol === '10' && same(pop.sel, ['spine_03']), `click spine_03: its values (damping ${pop.damp}, tolerance ${pop.tol} cm), selected ${pop.sel}`);
  const setNum = (k, v) => p.evaluate(([k, v]) => { const e = document.querySelector(`#pfPop input[type=number][data-k=${k}]`); e.value = String(v); e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }, [k, v]);
  await setNum('damp', 40);
  let st = await p.evaluate(() => { const s = window.minilab.sim; return { d: s.damp[s.bodyOf('spine_03')], d2: s.damp[s.bodyOf('spine_02')], chg: document.querySelector('#pfBody .pfB[data-n="spine_03"]').classList.contains('chg'), uns: document.querySelector('#pfBody .pfB[data-n="spine_03"]').classList.contains('uns'), hot: document.getElementById('pfSave').classList.contains('hot'), status: document.getElementById('pfStatus').textContent }; });
  check(st.d === 40 && st.d2 === 100 && st.chg && st.uns && st.hot, `Always damping 40 on spine_03: sim ${st.d} (spine_02 ${st.d2}), gold ${st.chg}, dashed ${st.uns}, Save lit; "${st.status}"`);
  // left / right: an edit on a limb sets its mirror too
  await p.click('#pfBody .pfB[data-n="hand_l"]'); await setNum('tolL', 9);
  pf = await PF(); const msel = await p.evaluate(() => [...document.querySelectorAll('#pfBody .pfB.sel')].map((g) => g.dataset.n).sort());
  check(pf.always.hand_l.tolL === 9 && pf.always.hand_r.tolL === 9 && same(msel, ['hand_l', 'hand_r']), `hand_l tolerance 9 cm: hand_r too (${pf.always.hand_r.tolL}), both selected`);
  await p.click('#pfPopReset'); pf = await PF();
  check(pf.always.hand_l.tolL === 5 && pf.always.hand_r.tolL === 5, 'its Reset: both back to 5');
  // Hit tab: double-click the pelvis = every body; magnetisation .2, the right arm's motors off
  await p.click('#pfTabs button[data-pt="hit"]');
  await p.dblclick('#pfBody .pfB[data-n="pelvis"]');
  pop = await p.evaluate(() => ({ below: document.querySelector('#pfPop .pfPopHead span').textContent, n: document.querySelectorAll('#pfBody .pfB.sel').length }));
  await setNum('lin', 0.2); await setNum('ang', 0.2);
  await p.click('#pfBody .pfB[data-n="upperarm_r"]'); await p.dblclick('#pfBody .pfB[data-n="upperarm_r"]');
  await p.evaluate(() => { const e = document.querySelector('#pfPop input[type=checkbox][data-k=motor]'); e.checked = false; e.dispatchEvent(new Event('change', { bubbles: true })); });
  pf = await PF();
  check(pop.n === 23 && /22 below/.test(pop.below) && pf.hit.thigh_l.lin === 0.2 && pf.always.thigh_l.lin === 1 && !pf.hit.hand_r.motor && pf.always.hand_r.motor, `double-click pelvis: ${pop.n} bodies (${pop.below}); Hit magnetisation .2 everywhere, Always untouched; Hit motors off on the right arm`);
  // a hit through the sim: Hit values, then back to Always; the motors come back after switchBack (60 ticks)
  const hit = await p.evaluate(async () => {
    const m = await import('/js/profile.js'), s = window.minilab.sim, i = s.bodyOf('thigh_l'), out = {};
    window.minilab.pausedForTest = true;
    s.profileHit(m.rx()); out.at = s.mag.lin[i]; out.motors = s.armMotors.size; out.sw = s.profSwitch;
    for (let k = 0; k < 240 * 1.5; k++) s.magAdvance(1 / 240); out.mid = s.mag.lin[i];
    for (let k = 0; k < 240 * 2; k++) s.magAdvance(1 / 240); out.end = s.mag.lin[i];
    for (let k = 0; k < 60; k++) s.armTick(s); out.motors2 = s.armMotors.size;
    return out;
  });
  check(hit.at === 0.2 && hit.mid > 0.2 && hit.mid < 1 && hit.end === 1 && hit.motors === 0 && hit.sw === 60 && hit.motors2 === 3, `a hit: thigh .2 -> ${hit.mid.toFixed(2)} at 1.5 s -> ${hit.end} (Always); right-arm motors ${hit.motors} for ${hit.sw} ticks, then ${hit.motors2}`);
  // the popup's Reset: these bodies back to the save (Hit: = Always)
  await p.click('#pfPopReset'); pf = await PF();
  check(pf.hit.hand_r.motor && pf.hit.upperarm_r.lin === 1 && pf.hit.thigh_l.lin === 0.2, 'popup Reset: the right arm back to the save (motor on, magnetisation 1); the rest keeps .2');
  // Save, reload, Reset
  await p.click('#pfSave');
  const saved = await p.evaluate(() => JSON.parse(localStorage.getItem('minilab.profile')));
  await p.click('#pfBottom button');  // Misc
  await p.evaluate(() => { const e = document.querySelector('#pfMiscBody input[data-k=stun]'); e.value = '0.2'; e.dispatchEvent(new Event('change', { bubbles: true })); });
  const misc = await p.evaluate(async () => { const m = await import('/js/profile.js'); return { stun: m.rx().stun, arrow: !document.querySelector('#pfMiscBody .rxUndo[data-undo=stun]').classList.contains('same'), body: document.getElementById('pfBodyView').hidden, mod: document.querySelector('#pfMiscBody [data-k=stun]:not(input)').classList.contains('rxMod') }; });
  check(misc.stun === 0.2 && misc.arrow && misc.body && misc.mod, `Misc: stun .2 live (rx ${misc.stun}), revert arrow, gold, the body hidden`);
  await p.reload(); await ready(); pf = await PF();
  check(saved.always.spine_03.damp === 40 && pf.always.spine_03.damp === 40 && pf.hit.thigh_l.lin === 0.2 && pf.misc.stun === 0.5, `reload: the saved values (damping ${pf.always.spine_03.damp}, Hit .2), the unsaved stun dropped (${pf.misc.stun})`);
  await p.click('#profBtn'); await p.click('#pfTabs button[data-pt="always"]'); await p.click('#pfBody .pfB[data-n="spine_03"]'); await setNum('damp', 70);
  await p.click('#pfRevert'); pf = await PF();
  check(pf.always.spine_03.damp === 40, `Reset: back to the save (${pf.always.spine_03.damp})`);
  // the big checkbox: off = Options > Reaction
  await p.click('#pfOnBox');
  const off = await p.evaluate(async () => { const m = await import('/js/profile.js'), s = window.minilab.sim; return { on: m.profile.on, stored: JSON.parse(localStorage.getItem('minilab.profile')).on, note: !document.getElementById('rxProfNote').hidden, snap: !!s.mag.snap, motors: s.armMotors.size, stun: m.rx().stun }; });
  check(!off.on && off.stored === false && !off.note && !off.snap && off.motors === 3, 'big checkbox off: stored at once, the Reaction tab no longer says it is replaced, the sim on the Unreal path');
  await p.click('#pfOnBox');
  // a real hit in the Attack tab goes through the Hit tab (Hit magnetisation .2 everywhere, saved above)
  await p.evaluate(() => { localStorage.setItem('minilab.attackTab', 'true'); localStorage.setItem('minilab.simOnAttack', 'true'); localStorage.setItem('minilab.atk', JSON.stringify({ attack: 'jabR', defense: 'off' })); });
  await p.reload(); await ready();
  const live = await p.evaluate(() => new Promise((res) => { let n = 0, min = 1, hits = 0; window.__probe = () => { const s = window.minilab.sim; min = Math.min(min, ...s.mag.lin); hits = window.minilab.hitEv ? window.minilab.hitEv.events.length : 0; if (++n > 900 || (hits > 0 && min < 0.3)) { window.__probe = null; res({ min, hits, n }); } }; }));
  check(live.hits > 0 && live.min <= 0.21, `Attack tab, jabR: ${live.hits} hit(s), the body's magnetisation down to ${live.min.toFixed(2)} (Hit tab) within ${live.n} frames`);
  await b.close();
  for (const e of errs) console.log(e);
  check(errs.length === 0, `page errors: ${errs.length}`);
  console.log(ok ? 'PASS' : 'FAIL'); process.exitCode = ok ? 0 : 1;
})();
