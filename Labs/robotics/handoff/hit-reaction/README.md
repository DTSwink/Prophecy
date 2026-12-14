# Handoff: make the Attack tab's hit reaction match Unreal (lab/robotics)

Written 2026-11-11 by the cloud session (Claude, session_01AJ4Ky7VLQSLvg2UNJwDHDi) for a **local** agent on the
user's laptop. The cloud session could not run Unreal, only read files through a bridge, and lost time on that. You
can: run captures in the editor, read the Prophecy source and docs directly, and open the lab locally.

Read first, in this order: `GENERAL_WORKFLOW.md` (GW, the rules), `journal/robotics.md` (the branch's journal: the
newest entries at the top of the Log are this work), then this file.

## What the user wants (their words, Nov 11)

- "in the attack lab ... i want to see the hit event you ported from unreal in sim mode"
- "my hit event was incomplete in unreal so i plugged it back and put a setup for you to witness what's going on with
  it, this is properly tune magnetisation profile etc on hit i want you to make sure it works the same in our attack lab"
- "it still doesnt act like unreal at all visually for the hit agent you need to go deeper than that something is
  still missing, i also see the victim limb being stuck ... ours look like chewing gum still ... you need side by side
  comparisons now"
- "there seem to be a bug in the skinning of the uefn hand ... you can ignore it" and "there's a lot of interaction
  there so bit for bit will be probably complicated but you can still verify things"
- About the root being pushed around in Unreal by the magic cube: "if that's the magic cube you can remove it for now"
  (= do not port the magic cube branch).

Goal: in the Robotics Lab's **Attack tab, sim mode on (Tab)**, the player hit by the attacker must look and measure
like the same hit in Unreal's testNN setup.

## Rules that matter here (from GW and the user)

- Work on branch `lab/robotics` only. Before every push: `git pull --no-edit`. Push only `lab/robotics`. Don't talk
  about pushing in replies.
- Commit after every meaningful step, with a dated entry in `journal/robotics.md` (newest first under the Log section
  where the others are; keep "State now" current).
- The user looks at the **artifact page** https://claude.ai/artifact/7oTwRyJuYvYUxVufHYKzbC . It must be republished
  after every commit (recipe in the journal, "How to run"). If you have no artifact tool locally, say so to the user:
  a cloud session can republish from the branch. Locally you can view the lab with `python3 server.py` ->
  http://127.0.0.1:8896/ (or copy to `Prophecy\Labs\robotics\` and run `MiniLab.cmd`).
- **Unreal is read only**: never change gameplay, Blueprints, assets or an active Play session. Never push or commit
  the Prophecy repo, never commit `Content\BodyflipLab` / `Content\FootIKLab`. Capturing is allowed: the capture
  script starts its own Play session only when none is running and ends it. If the editor must close: no Play, nothing
  unsaved, quit cleanly, relaunch `/Game/testNN -NoSplash`, never force-close. No Live Coding.
- The laptop is low on RAM and disk: stop servers and headless browsers when done.
- No videos or images unless asked. Measure with numbers. Say plainly what works, what's rough, what's uncertain.
- New options only when asked; they go at the bottom of the Options panel's **Lab** tab.
- AZERTY keyboard (Z Q S D).

## Where it stands (commits on lab/robotics, newest first)

- (after the handoff) **R / T swapped** (R = same seed, T = next seed). **Self-collision pairs, calves' filter, the
  attacker's physical feedback** from the Blueprint's setup; `tests/attacker_jiggle.cjs` (attacker hand vs Unreal).
  **The hidden bar** no longer sweeps the player in the Attack tab; `tests/sim_determinism.cjs`. See the journal.
- (local session, Nov 11) **Real Blueprint values, right-arm anti-jiggle motors, the held sword's own drive, slop 0**
  (journal: "Hit parity from the laptop"): pelvis / spine_05 / head / hand_l now within ~1-3 cm of the capture's
  per-hit means; hand_r still moves less, the lab steps more. Not ported: root self-balancing. `tests/hitreaction.cjs`
  takes `CHROME=<browser exe>` when playwright's own browser is missing.
- (after the handoff) **The push goes through the NN's root window** (magic velocity in the future roots, as
  ProphecyNNLocomotionManager): planted-foot slide after a hit 26.6 -> 3.5 cm (Unreal 3.0); the lab steps a bit more
  often (2.8 lifts per hit vs 0.9). See the journal entry of the same name.
- `313ae0b` **The attacker is a physical character** in sim mode (`js/sim.js` "Foe"), Event Hit from Jolt contacts,
  swords welded to hand_r, Unreal capture tools in `tools/unreal/`.
- `6d5d93c` **Joint damping 100** on spine_01..05, neck_01, neck_02, head; **physical feedback into the NN** with the
  game's tolerance profile; the hit zeroes the trunk's tolerances and blends them back.
- `b88b722` the open tab (Attack) is kept across reloads. `faf1d57` sim mode remembered per tab.
- `2eb5f49` an attack's strikes still count for 3 ticks after it ends (GetTicksSinceLastAttack < 3).
- `e3f52e5` Event Hit every contact every tick: torso magnetization + head twist per contact, push + stun once per
  attack (Attack Counter); magic cube branch left out.
- `dfaa6c3` Attack-tab hits no longer switch to robotics (Options > Lab > "Hits switch to robotics", off).

### The pieces, file by file

- `js/hitevent.js` `HitEvent.contact()`: the Blueprint's Event Hit chain (see "Unreal facts" below). `step()`: Root
  Magic Velocity 3 (push) and the stun clock, per 30 Hz NN step.
- `js/app.js`:
  - frame loop, sim block: `sim.setFoePose(atkShown, sword)` before the physics step; after it `atkSim =
    sim.foePose(...)` (drawn and recorded), then `hitEventFrame()`.
  - `hitEventFrame()` reads `sim.foeContacts` (player body index p, foe body index f, `rel` = player point velocity -
    attacker point velocity before the solve) and gates by attack bones + Armed (+ the 3-tick grace).
  - Before `agent.step`: `agent.physicalFeedback(lastSim, simTarget, (n) => sim.tolerance(n))`.
  - Test hooks (not UI): `window.__probe(pose, simPose)` each sim frame, `window.__noFeedback`,
    `globalThis.__noDamping`, `minilab.setSwordForTests(on)`.
- `js/sim.js`:
  - `JOINT_DAMPING`, `setJointDamping()`: Jolt SixDOF rotation motors PositionAndVelocity, MassNormalizedStiffness
    AndDamping, stiffness 0, damping d, target angular velocity 0. This is exactly ProphecyJolt's SetJointDamping.
  - `FEEDBACK_TOLERANCES`, `setTolerance()`, `blendTolerancesToSnapshot()`, `tolerance()`.
  - Per-body magnetization: `setMagnetization`, `setBodyMode`, the `blend*ToSnapshot` methods, `magAdvance`.
  - The Foe: `foeEnsure` (also installs the contact listener), `setFoePose`, `foeServo` (strength 1, global mode),
    `setFoeDamping`, `foePose`, `setSword(o, spec)` (capsule welded with a FixedConstraint, `FOE_SWORD_KG = 1.2`).
  - `build(o, gid, extra)` builds either character.
  - The old kinematic strikers (`setStrikers` / `sweepStrikers`) are no longer used in sim mode.
- `js/runtime.js` `Agent.physicalFeedback()`: ProphecyNNPhysicalFeedbackBatch `CommitPhysicalSampleSerial` with the
  lower target alignment. Deviation (physical - driven target, both encoded about the current recurrent root) is added
  to the current state, each group shortened by its tolerance; a changed state replaces prev with the last physical
  sample.
- `tests/hitreaction.cjs`: the lab measurement (headless Chromium, playwright). It prints per-hit peaks and an
  optional per-frame series in the same columns as the Unreal tools. Examples:
  `ATTACK=hookL BONE=head SERIES=2 node tests/hitreaction.cjs http://127.0.0.1:8896/index.html 1200 full`
  Variants: `full | nofeedback | nodamping | none`; `SWORD=1` draws the player's sword.
- `tests/hitevent.mjs` (node): unit checks of the hit event.
- `tools/unreal/hitcompare_capture.py`: run in the Unreal editor console with Play stopped:
  `py "C:/Users/singerie/Documents/Unreal Projects/Prophecy/Saved/Diagnostics/HitCompare20261111/capture.py"`
  (a copy is already there). It starts Play, records 1200 ticks of every ProphecyAgent (the NN pose shown
  `read_nn_future_world_pose` visible, the physical bodies with linear / angular velocity, the hit variables), ends
  Play, and writes `capture.json` (16 MB) next to it.
- `tools/unreal/hitcompare_summary.py` / `hitcompare_series.py <capture.json> <first hit> <last hit>`: the same
  measures as the lab test. Units: Unreal cm and cm/s; the lab prints cm.
- `tools/unreal/bp/`: readers for the Blueprint graph dump. Make the dump with the console command
  `Prophecy.Sword.AuditCollisionGraph`. It writes `Saved/Diagnostics/SwordThigh/BlueprintGraph.txt` (UTF-16) from
  the editor's in-memory graphs, unsaved edits included as far as we could tell. Convert it first:
  `iconv -f UTF-16 -t UTF-8 BlueprintGraph.txt > g.txt`
  - `python3 bpg.py g.txt` lists the graphs.
  - `python3 bpg.py g.txt "BP_ProphecyManualPoseAgent:EventGraph" K2Node_Event_4` traces the exec flow from Event Hit.
  - `python3 up.py g.txt "<graph>" <node>...` walks the data inputs.
  - `raw.py` prints raw nodes; `callers.py` finds what triggers a node; `find.py g.txt "<regex>"` finds nodes by title
    (CONN = exec connected).
  - The node ids change between dumps; the graph names don't.
- Data from the Nov 11 capture is in this folder: `unreal_summary_20261111.txt`, `unreal_series_20261111.txt`. The
  lab run before the physical attacker is in `lab_before_physical_attacker_hookL_head.txt`.

## Unreal facts found (BP_ProphecyManualPoseAgent, Nov 11 dump)

**Event Hit chain** (EventGraph, K2Node_Event_4):
1. not player-possessed-debug, not dead, Other not Static.
2. Other != self and != own held sword.
3. **MyComp == magic cube** -> Root Magic Velocity 2 from the cube contact. This is the magic cube branch: **not
   ported**, per the user.
4. Otherwise: aggressor body = Hit_HitBoneName (or `sword` when Other is the sword actor), victim body = Hit_BoneName.
5. Gate: (aggressor body in GetAttackBones(attack) AND bArmed) OR (aggressor body in GetAttackBones(previous attack)
   AND GetTicksSinceLastAttack < 3).
6. Sequence:
   - **then_0**, once per attack (`last attack #` != Attack Counter):
     - attack diff velocity = GetPhysicalBodyState(aggressor body).linear - GetPhysicalBodyState(victim body).linear.
     - Set Root Magic Velocity 3: clamp(flatten(-RelativeVelocity of Get Hit Impact Speed), 400 cm/s), add to current,
       spread 6, delay 0.03, braking 1800.
     - SuspendRootSelfBalancing 1 s; StartStunned 0.5 s; Disable Arms Anti Jiggle 1 s.
   - **then_1**, every contact, if the victim body is in the `trunk` array:
     - mode below spine_01 = debug float 1.
     - magnetization below spine_01 = debug float 2, with Set Physical Feedback Tolerance Below spine_01 0 / 0.
     - upper arms below 0.2.
     - modes upperarm_r (twice), lowerarm_r, lowerarm_l = 0.5.
     - pelvis 0.2 linear / 1 angular, with Set Physical Feedback Tolerance pelvis 0 / 0.
     - thighs: mode below 0.5.
     - spine_01..03: 0.5.
     - BlendMagnetizationModeToSnapshot("1", over df3, hold df3).
     - BlendAllPhysicalFeedbackTolerancesToSnapshot("1", over df4, hold df3).
     - BlendAllBodyMagnetizationToSnapshot("1", over df4, hold df3).
     - clavicles 1.
     - If the attack is in the `lateral attack list` and the victim body is `head`: head angular velocity Z +=
       min(|attack diff velocity| x 5.5, 1500) deg/s x sign. The sign comes from `bool to +/-`(b = CallFunction_256,
       inv = attack name contains "slash").
     - (then: die if Down is held; debug only.)
7. Debug floats (set once at tick 5): 0.19 / 0.12 / 0.08 / 2.97.
8. The `trunk` and `lateral attack list` arrays are Blueprint **variable defaults, not in the graph dump**. The lab
   guesses them in `js/hitevent.js` HIT_TRUNK / HIT_LATERAL. **Read the real values in the editor** (the Blueprint's
   variable defaults panel; read only).

**Setup chain** ("tick debugging" function, runs once early; then SavePhysicalProfileSnapshot "1"):
- Set Physical Feedback Tolerance Below: pelvis 20 cm / 30 deg; thigh_r and thigh_l 7 / 20; spine_01 10 / 30;
  upperarm_r and upperarm_l 5 / 35.
  - begin_f2 first sets everything to 10000 / 360. If `victim debug` is set on that agent instance, it instead sets
    all to 0 / 0 and magnetization below spine_01 (excluding spine_01) to **0.02**. Which agents have `victim debug`
    set is an instance property in testNN: **check it**, it changes the profile.
- Set Jolt Joint Locomotion Damping 100 (all four walk/run x sheathed/drawn) on spine_01..05, neck_01, neck_02, head.
  - The arm nodes (124 on upperarm_r, lowerarm_r, lowerarm_l) exist but are **not connected**.
  - EventGraph also has unconnected constant Set Jolt Joint Angular Damping nodes.
  - Docs: `Docs/JointAngularDamping.md`. Full and half attacks force the added damping to 0.
- Set Arms Anti Jiggle (LeftArm false, **RightArm true**): ProphecyJolt `ProphecyJoltArmMotors.inl`. The right arm is
  driven by a world-fixed SixDOF velocity motor (force limit 3000, torque limit 500) instead of the velocity rewrite;
  the hit disables it for 1 s. **Not ported.** Read `Docs/ArmsAntiJiggle.md`.
- SetJoltPenetrationSlop 0. Not ported; the lab's Jolt uses its default 0.02 m. Read `Docs/JoltPenetrationSlop.md`.
- SetRootPelvisBounds enabled, 20 cm, with the magic cube: the root is pulled to within 20 cm of the physical pelvis.
  Not ported (tied to the magic cube the user asked to leave out). Ask the user before porting the bounds alone.
- SetRootSelfBalancing (60 cm/s, 0.05, 2 Hz, 1, ...): not in the lab.
- SetJoltCCDMode (Select Discrete / Continuous), self-collision pairs off, PHAT sweeps on, SetRootVelocityLimits
  900 cm/s / 800 deg/s.
- Global SetMagnetizationMode 0 only on "Event Start Realistic" (not used here). The lab's global mode is 1.

**Velocity servo** (`Plugins/ProphecyJolt/.../ProphecyJoltVelocityServo.cpp` CalculateRewrite) = the lab's, with
two small differences that could matter at low strengths:
- Unreal adds `Angular x COM offset x LinearStrength` *after* blending (using the blended angular velocity); the lab
  uses the target angular velocity before blending.
- Optional per-body follow weights (SetBodyFollow) exist; not used by this setup as far as we saw.

**The testNN setup** (from the capture):
- Three agents: C_0 attacker, C_2 elsewhere, C_3 victim.
- The attacker repeats **hookL** (tick debugging: Make Literal Name hookL -> Select_9), about one attack per second.
- Victim bodies hit: neck_02 and hand_r early, later foot_l -> foot_r contacts.
- Everything is simulated (Jolt, physical).

## Measured so far (cm from a physical body to the pose it is driven to)

Clean hookL hits on the neck; Unreal ticks 114 / 198 vs lab frames 103 / 181 (lab: `ATTACK=hookL BONE=head`):

| frames after contact | 1 | 4 | 7 | 10 | 13 | 16 | 19 | 22 |
|---|---|---|---|---|---|---|---|---|
| Unreal head | 14 / 11 | 39 / 29 | 29 / 17 | 9 / 10 | 6 / 6 | 4 / 3 | 4 / 4 | 4 / 4 |
| Lab head, kinematic attacker (before) | 18 | 46 | 23 | 16 | 14 | 12 | 8 | 6 |
| Lab head, physical attacker (now) | 12 / 13 | 17 / 32 | 9 / 17 | 9 / 9 | 7 / 8 | 7 / 7 | 6 / 6 | 3 / 4 |
| Unreal spine_05 | 2 / 2 | 10 / 7 | 9 / 3 | 5 / 2 | 2 / 2 | 1 / 1 | 1 / 1 | 0 / 0 |
| Lab spine_05 (now) | 2 / 1 | 6 / 9 | 2 / 6 | 3 / 4 | 1 / 2 | 2 / 2 | 1 / 1 | 0 / 0 |

Other measures:
- Unreal attacker's hand_l at contact: 10.8 -> 4.4 m/s, 18-29 cm off its NN pose (it gives way).
- The victim's head spins at the 62.8 rad/s cap (3600 deg/s) for a few ticks.
- Both push the victim's pelvis about 25 cm.

## What's left (in the order I'd do it)

1. **Run the capture again and compare the current lab** (both sides with hookL). Fix the open differences, checking
   each with numbers:
   - **Victim's right hand:** 15-40 cm in Unreal vs about 10 in the lab. Likely the right-arm anti-jiggle motors
     (port `ProphecyJoltArmMotors` for hand_r's arm and disable them 1 s on hit) and/or the victim's sword.
     - Does the victim hold a simulated sword in the setup (begin_f2 EquipSword bSimulated true)? Then the lab's
       player should have it drawn in the Attack tab.
     - Read the sword's real mass (sword actor / physics asset) and replace `FOE_SWORD_KG = 1.2`.
   - **Head settling:** the last few cm are slower in the lab (about 7 vs 4 cm at 16 frames). Check:
     - the real `trunk` / `lateral attack list` defaults;
     - `victim debug` on C_3;
     - penetration slop 0;
     - the COM-term order in the servo (above).
   - **Later hits land lower in the lab** (lowerarm on spine_05) as the two get closer. In Unreal they stay on the
     neck / hand. Compare the attacker-victim root distance per tick between the capture (`physical.pelvis` of
     C_0 / C_3) and the lab. Maybe add root self-balancing, the root velocity limits, or pelvis bounds without the
     magic cube (ask the user first).
2. **Add contact events to the capture.** Record which bodies touch each tick (Unreal prints `root hit`,
   `<aggressor>-><victim>`, `head twisted` to the log; or add `Get Hit Impact Speed` / per-contact data if reachable
   from Python). Then the lab's per-contact hit event can be checked tick by tick: twists per attack, which bodies.
3. **Frame cost:** the Attack tab now simulates two characters. Measure `stats.sim` / fps with a few attackers.
4. **Visual check by the user** on the page. They judge by eye ("chewing gum", "limb stuck"). Ask what still looks
   off and capture that case.
5. Keep `tests/hitevent.mjs` passing. `tests/hitreaction.cjs` is the regression measure; put its numbers in the
   journal after each change.

## Known rough edges

- The test hooks in `js/app.js` / `js/sim.js` (`__probe`, `__noFeedback`, `__noDamping`) are cheap globals for the
  tests; keep or move them.
- The "Old lab" checkbox (Options > Lab) is temporary, from the frame-locked overhaul. Remove it when the user says so.
- Options > Attack "Strikers" now switches the physical attacker in sim mode; its label still says strikers.
- `tests/hitreaction.cjs` measures from the first contact of each attack. Windows overlap when attacks come faster
  than 90 frames, so later peaks can repeat a previous hit's.
