// lab/robotics: Options > Reaction (Nov 12). The tab lists every setting of js/reaction.js; an edit reaches the live
// settings and glows as changed; it is stored ('react') only by Save and then survives a reload; an entry's arrow reverts it
// to the last save, Reset reverts all; the body settings reach the player's sim live (arm motors, tolerance profile, damping,
// neck limits); Game values sets the game's.
//   node tests/reaction_tab.cjs <url>
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 900, height: 700 } }), errs = [];
  p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
  await p.addInitScript(() => { if (!sessionStorage.getItem('rxInit')) { sessionStorage.setItem('rxInit', '1'); localStorage.removeItem('minilab.react'); localStorage.setItem('minilab.optTab', '"react"'); localStorage.setItem('minilab.profile', '{"on":false}'); } });  // the Reaction tab in use (the Profile off)
  await p.goto(process.argv[2]);
  await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.rec.length > 5', null, { timeout: 240000 });
  await p.click('#optsBtn');  // the Options panel open
  let ok = true; const check = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) ok = false; };
  const R = () => p.evaluate(async () => { const m = await import('/js/reaction.js'); return JSON.parse(JSON.stringify(m.reaction)); });
  const set = (sel, v) => p.evaluate(([sel, v]) => { const e = document.querySelector(sel); if (e.type === 'checkbox') e.checked = v; else e.value = String(v); e.dispatchEvent(new Event('change', { bubbles: true })); }, [sel, v]);
  const info = await p.evaluate(async () => {
    const m = await import('/js/reaction.js');
    return { hidden: document.getElementById('optReact').hidden, secs: document.querySelectorAll('#rxBody details').length, keys: new Set([...document.querySelectorAll('#rxBody input[data-k]')].map((e) => e.dataset.k)).size, all: Object.keys(m.REACTION_DEFAULTS).length,
      inLab: !!document.querySelector('#optLab #optReact'), changed: document.getElementById('rxChanged').textContent, hitEv: !!document.querySelector('#optReact #atkHitEv'),
      note: !!document.querySelector('#optReact > .rxNote:not([hidden])'), top: document.querySelector('#optReact > :not([hidden])').id, arrows: document.querySelectorAll('#rxBody .rxUndo').length, hidden0: document.querySelectorAll('#rxBody .rxUndo:not(.same)').length };
  });
  check(!info.hidden && !info.inLab, 'the Reaction tab is shown (stored tab), not nested in Lab');
  check(info.secs === 6 && info.keys === info.all, `6 sections, every setting has a field (${info.keys} / ${info.all})`);
  check(info.hitEv, 'Hit event switch is in the Reaction tab');
  check(/^saved/.test(info.changed) && /game/.test(info.changed), `defaults: "${info.changed}"`);
  check(!info.note && info.top === 'rxTop' && info.arrows > info.keys && info.hidden0 === 0, `no top paragraph, Save/Reset first, ${info.arrows} revert arrows all hidden`);
  await set('#rxBody input[data-k=pushMax]', 2);
  let r = await R(), st = await p.evaluate(() => ({ s: localStorage.getItem('minilab.react'), mod: document.querySelector('#rxBody label[data-k=pushMax]').classList.contains('rxMod'), txt: document.getElementById('rxChanged').textContent, sum: document.querySelector('#rxBody details[data-sec="0"] summary b').textContent,
    arrow: !document.querySelector('#rxBody .rxUndo[data-undo=pushMax]').classList.contains('same'), hot: document.getElementById('rxSave').classList.contains('hot') }));
  check(r.pushMax === 2 && !st.s && st.mod && st.arrow && st.hot && /1 unsaved/.test(st.txt) && /1 changed/.test(st.sum), `push cap 2: live ${r.pushMax}, not stored (${st.s}), glows ${st.mod}, arrow ${st.arrow}, Save lit ${st.hot}, "${st.txt}", section "${st.sum}"`);
  await p.dblclick('#rxBody input[data-k=pushMax]'); r = await R();
  check(r.pushMax === 2, `double-click does nothing now (${r.pushMax})`);
  await p.click('#rxBody .rxUndo[data-undo=pushMax]');
  r = await R(); st = await p.evaluate(() => [document.querySelector('#rxBody .rxUndo[data-undo=pushMax]').classList.contains('same'), document.getElementById('rxChanged').textContent]);
  check(r.pushMax === 4 && st[0] && /^saved/.test(st[1]), `arrow: back to the saved ${r.pushMax}, arrow hidden, "${st[1]}"`);
  await set('#rxBody input[data-k=pushMax]', 3); await p.click('#rxSave');
  st = await p.evaluate(() => [localStorage.getItem('minilab.react'), document.getElementById('rxSave').classList.contains('hot')]);
  await set('#rxBody input[data-k=pushMax]', 5); await set('#rxBody input[data-k=stun]', 0.2); await p.click('#rxBody .rxUndo[data-undo=pushMax]'); r = await R();
  check(st[0] === '{"pushMax":3}' && !st[1] && r.pushMax === 3 && r.stun === 0.2, `Save stores ${st[0]}; arrow reverts to the saved ${r.pushMax}, not the game's`);
  await p.click('#rxRevert'); r = await R();
  check(r.pushMax === 3 && r.stun === 0.5, `Reset: all back to the save (push ${r.pushMax}, stun ${r.stun})`);
  // body settings reach the sim
  const motors = () => p.evaluate(() => (window.minilab.sim.armMotors ? window.minilab.sim.armMotors.size : 0));
  const m0 = await motors(); await set('#rxBody input[data-k=armRight]', false); const m1 = await motors(); await set('#rxBody input[data-k=armLeft]', true); const m2 = await motors();
  const dim = await p.evaluate(() => document.querySelector('#rxBody label[data-k=armForce]').classList.contains('off'));
  await set('#rxBody input[data-k=armLeft]', false); const dim2 = await p.evaluate(() => document.querySelector('#rxBody label[data-k=armForce]').classList.contains('off'));
  await set('#rxBody input[data-k=armRight]', true);
  check(m0 === 3 && m1 === 0 && m2 === 3 && !dim && dim2 && (await motors()) === 3, `arm anti-jiggle: right ${m0} motors, off ${m1}, left ${m2}; force dimmed with both off ${dim2}`);
  await set('#rxBody input[data-k=tolerances][data-i="0"][data-j="1"]', 25);
  const tol = await p.evaluate(() => { const s = window.minilab.sim, i = s.rig.names.indexOf('pelvis'); return [s.tol.snapLin[i], s.tol.lin[i]]; });
  check(tol[0] === 25 && tol[1] === 25, `tolerance below pelvis 25 cm: profile ${tol[0]}, now ${tol[1]}`);
  await p.click('#rxBody .rxUndo[data-undo=tolerances][data-i="0"]'); r = await R();
  check(JSON.stringify(r.tolerances[0]) === '["pelvis",20,30]', `tolerance row arrow: ${JSON.stringify(r.tolerances[0])}`);
  await set('#rxBody input[data-k=neckLimits]', false);
  const neck = await p.evaluate(() => { const s = window.minilab.sim, J = s.J, k = s.jointOf[s.bodyOf('head')], c = J.castObject(s.joints[k], J.SixDOFConstraint); return [s.neckOn, c.GetLimitsMax(J.SixDOFConstraintSettings_EAxis_RotationY)]; });
  await set('#rxBody input[data-k=neckLimits]', true);
  const neck2 = await p.evaluate(() => { const s = window.minilab.sim, J = s.J, k = s.jointOf[s.bodyOf('head')], c = J.castObject(s.joints[k], J.SixDOFConstraint); return [s.neckOn, c.GetLimitsMax(J.SixDOFConstraintSettings_EAxis_RotationY)]; });
  check(!neck[0] && Math.abs(neck[1] - Math.PI) < 1e-6 && neck2[0] && neck2[1] < 3, `neck limits off: head swing max ${neck[1].toFixed(3)} rad; on: ${neck2[1].toFixed(3)} rad`);
  await set('#rxBody input[data-k=balance]', false);
  const bal = await p.evaluate(() => window.minilab.agent.balanceCfg);
  await set('#rxBody input[data-k=balance]', true);
  const bal2 = await p.evaluate(() => window.minilab.agent.balanceCfg);
  check(bal === null && bal2 && bal2.frequencyHz === 2 && bal2.tolerance === 0.01, 'root balancing off: no spring; on: 2 Hz, 1 cm');
  await set('#rxBody input[data-k=lateral]', 'hookR  hookL');
  r = await R(); check(JSON.stringify(r.lateral) === '["hookR","hookL"]', `lateral attacks list: ${JSON.stringify(r.lateral)}`);
  // persistence
  await set('#rxBody input[data-k=stun]', 0.3); await p.click('#rxSave');
  await set('#rxBody input[data-k=twistMax]', 900);  // unsaved: lost on reload
  await p.reload(); await p.waitForFunction('window.minilab && window.minilab.sim && window.minilab.rec.length > 5', null, { timeout: 240000 }); await p.click('#optsBtn');
  r = await R(); const shown = await p.evaluate(() => document.querySelector('#rxBody input[data-k=stun]').value);
  check(r.stun === 0.3 && shown === '0.3' && JSON.stringify(r.lateral) === '["hookR","hookL"]' && r.twistMax === 1500, `reload: saved stun ${r.stun} (field ${shown}), lateral kept, unsaved twist cap dropped (${r.twistMax})`);
  await set('#rxBody input[data-k=feedback]', false);
  const fb = await p.evaluate(() => ['tolerances', 'hitTol'].map((k) => document.querySelector(`#rxBody div[data-k=${k}]`).classList.contains('off')));
  await set('#rxBody input[data-k=grace]', 5); r = await R();
  check(fb[0] && fb[1] && r.feedback === false && r.grace === 5, `feedback off: both tolerance blocks dimmed ${fb}; grace ${r.grace} ticks`);
  await p.click('#rxReset');
  r = await R(); st = await p.evaluate(() => [localStorage.getItem('minilab.react'), document.getElementById('rxChanged').textContent]);
  const gv = r.stun === 0.5 && r.lateral.length === 6 && st[0] !== '{}' && /unsaved/.test(st[1]);
  await p.click('#rxSave'); st = await p.evaluate(() => [localStorage.getItem('minilab.react'), document.getElementById('rxChanged').textContent]);
  check(gv && st[0] === '{}' && /^saved · the game/.test(st[1]), `Game values: stun ${r.stun}, unsaved until Save; then stored ${st[0]}, "${st[1]}"`);
  await b.close();
  for (const e of errs) console.log(e);
  check(errs.length === 0, `page errors: ${errs.length}`);
  console.log(ok ? 'PASS' : 'FAIL'); process.exitCode = ok ? 0 : 1;
})();
