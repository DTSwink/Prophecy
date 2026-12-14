# lab/robotics

**Lab page:** [Robotics Lab](https://claude.ai/artifact/7oTwRyJuYvYUxVufHYKzbC) (artifact, republished after every commit)

## Goal
"Make a fresh scene with only the floor and a rotating cylinder hitting the player, keep the rotation speed in
option."
Then (Nov 8): "fetch the latest loco robotic checkpoints [...] all the setup we did in codex to make sure the robots
ported to jolt successfully and i want the backspace key to switch between the current loco mode to robotics and we
will work on the rules to choose between get ups and loco checkpoint, for now you can just say if the pelvis is below
50cm it's a get up".

## State now
- **Scene:** the floor and one orange cylinder, nothing else (the base's incline and wall are removed on this
  branch). The cylinder is an 8 m bar (radius 12 cm, axis 0.9 m up, hip height) spinning about the vertical axis
  through its middle, pivot 3 m in front of the start. At reset it lies across, 3 m ahead; at the default 90°/s its
  arm reaches the start after 1 s and sweeps through it every 2 s (both arms).
- **Option:** Options > **Cylinder > Rotation speed**, −360…360°/s (step 5, positive = counter-clockwise seen from
  above, 0 stops it), remembered across reloads. Changing it only changes the turn rate; the bar never jumps. The
  panel also shows the bar's surface speed where it crosses the start and the hit count.
- **Hit -> robotics (Nov 8):** the bar no longer pushes the NN (the 35 cm root circle and its kick are gone). Each
  30 Hz step the bar's whole sweep (4 cm steps at its tips) is tested against the character's own colliders, the
  Colliders display's physics asset shapes (`contract.body_shapes`) on the pose on screen, **feet excluded** (a
  foot on the bar is not a hit; self contacts aren't tested at all) (`Cylinder.hit`, `limbShapes`). A hit switches
  to the robot at once, from the pose shown, with the bar placed where it was drawn, so Jolt sweeps it into the
  limb that same step. The robot then **holds until it has been out of Get Up for 1 s** (also after a manual
  Backspace): Get Up resets the clock, so does a new hit while it is the robot; then it hands back to the NN.
  Options at the bottom of the panel (GW: newest last): **Hits > Robotics on a bar hit** (on) and **Back to NN
  after** 0.25-6 s (1 s; the right end = stay until Backspace), with the robot's countdown.
- **Sim mode (Tab):** the bar is a kinematic Jolt body moved along each frame's sweep, so it physically pushes the
  green body (it grazes the hand / forearm on the bar's side at the hit).
- **Replay / Send to Claude:** the bar's yaw is recorded per step and per drawn frame and replayed as drawn; clips
  carry `steps[].cyl` (yaw after the step), `cylSpeed`, `hit`, and `shown[].cyl`.
- **Robotics (Backspace):** switches the character between the NN locomotion and the game's physical robot, the
  MimicKit character exactly as ported to Unreal/Jolt on Oct 26 (Prophecy `Docs/RobotLocomotion.md`): 15 bodies /
  23 primitives / 14 joints / 34 velocity motors, 240 Hz physics, 30 Hz policy (`js/robot.js`, data in `data/robot/`).
  **Hand-offs are seamless both ways** (measured below):
  - NN -> robot: the robot starts from the pose on screen with its velocities and is drawn through the NN's 25 bones
    (`BoneMap` in `js/robotview.js`: anchor bones from the bodies, the other bones of a body keep their transform to
    its anchor from the hand-off pose; round trip 0.0000 cm), so the colliders and both skins work on the robot. The
    hand-off state is made to satisfy the robot's joints (`Robot.fromPose`): hinges (elbows, knees) keep only their
    rotation about the hinge axis and every body sits on its parent's joint anchor; the drawn bones ease from the NN
    pose to the robot's over 0.2 s (up to 2 cm, the head). The facing offset between the robot's pelvis and the NN's
    facing is measured at each entry and reused on exit, so idle round trips don't turn. The
    first 0.2 s (6 policy ticks) the motor targets blend from the joints' own velocities to the policy's (Get Up
    otherwise jerks the limbs: 31 cm in the first step from a walk, the NN moves 13). The camera target eases from the
    NN's to the robot's over 0.5 s.
  - Robot -> NN: the NN starts at the robot's root, facing its way, and its root inherits the whole robot's motion:
    the centre-of-mass velocity (total momentum / mass, horizontal) and the angular velocity about the vertical
    (total angular momentum through the whole-body inertia; `Robot.momentum`, checked on a rigid spin: exact). The yaw
    rate goes in through the mover's `previous_yaw` (its yaw motor reads its rate there), the facing target is where
    that spin brakes to; the mover's own brakes then take both down (a 3 rad/s spin stops in ~0.13 s, a 1.5 m/s slide
    with no stick in ~0.1 s), or the stick takes over. The drawn pose blends
    from the robot's last pose (carried along with the NN root) to the NN's, in bone-local rotations and offsets, with
    the game's switch durations (lower body 1.5 s, upper 0.39 s; smoothstep, no inertia term). R / periodic reset
    cut without a blend. The NN's history starts as the robot's last two poses (`Rig.encode`, the exact inverse of
    the NN's decode; `Agent.resetToPose`), not its seed phase. Rule: **pelvis below 50 cm = Get Up**, otherwise the loco checkpoint.
  The bar is a kinematic body in the robot's world, so it really knocks the robot over. In the Colliders display the
  colliders are **red while Get Up drives it, purple while the loco slot does** (left a shade lighter, right darker);
  `minilab.opt.robotShapes = true` also draws the robot's own 23 primitives; top bar badge "ROBOT · GET UP"; Options > Robotics shows the checkpoint in use,
  the loco checkpoint, the cost and the pelvis height. Recorded per step and per drawn frame; replay and clips
  carry it (`steps[].robot`).
  - **Get Up:** Recovery pelvismax **161960** (the accepted checkpoint, `recovery_actor.onnx`), from the handoff on
    the `codex/standalone-sim` branch of DTSwink/Prophecy. Actor parity with the handoff's recorded ONNX outputs:
    1.3e-5 rad/s (the ONNX vs PyTorch error is 1.4e-5).
  - **Loco: locomotion 329638** (`locomotion_checkpoint_0329638.zip` from the Prophecy folder, iteration 329,638,
    14.6 G samples, "uefn_omni_absolute_walk"; the same lineage as Unreal's Clanker 214358, same rig, motor gains,
    torque caps and 154-input contract). Steered like the NN: the stick's world direction (lab x, z = training x, y)
    and idle / walk / Shift run go into obs 146..148 (the native `ProphecyRobotProfile` encoding). `model.pt` is
    read without torch (`tools/ptload.py`; the loaded normalisation matches its `resume.json` exactly).
    Actions are clamped to the checkpoint's own command bounds (`velocity_command_bounds.json`, up to 21 rad/s on
    the legs). **With the Unreal Clanker export's ±2π clamp it falls when running** (run +x: Get Up 4.2 s of 10);
    with the bounds it never falls. That clamp may be why the Unreal Clanker test "falls after run starts".
  - **Facing on switch / idle:** both policies read global observations and their idle command ([1, 0]) turns the
    robot to face training +x from any start (pelvis +X heading settles at ~-165°). So the policy sees the world turned
    about Z (`Robot.frameYaw`; joint-local inputs and the actions unchanged) so that its idle facing is where the
    robot stands: anchored on entering robotics, when a controller takes over, and when the stick is released (with
    the pelvis heading averaged over ~0.5 s, as it swings ±10° per stride). Entering: idle holds within 2–3°, 1–3 cm;
    after walking and releasing it turns 0–18° while it stops, then holds.
- **Rough / unsure:**
  - Robot: the fixture's spherical limit (a custom constraint inside Jolt's solver) can't be hosted by the JS build;
    the same 32 Hz soft limit is applied as one impulse per substep before the solve. Not verified against the
    fixture's trajectories (the saved starts are on the laptop).
  - Robot at 180°/s bar: thrown ~19 m in 10 s.
  - The knock is big: at 90°/s standing at the start the root leaves at 7–9 m/s, at 180°/s at 14 m/s, at 360°/s at
    28 m/s. Above ~180°/s that is far outside the NN's run speeds: the pelvis dips to 0.53–0.6 m and the character
    skates. There is no stumble or fall: the NN only sees the mover's new speed.
  - The hit does not depend on height (the root has no capsule height): the bar always hits.
  - At 180°/s, for a frame or two, the left forearm / hip of the drawn kinematic body come within −2…8 cm of the bar
    surface (the NN pose lags a 60 cm-per-step shove); at 30–90°/s everything stays ≥ 4 cm clear.
  - In sim mode at 180°/s the flung body tracks its target less well afterwards (max 9 cm, joint gap max 8 cm);
    at 90°/s it is as tight as walking (max 2.3 cm, joint gap 0.4 cm).
- **Attack tab, sim mode, hit parity with Unreal (Nov 11):** the game's values and setup read from the editor (trunk /
  lateral lists, sword 1 kg, slop 0), the right-arm anti-jiggle motors and the held sword's own magnetisation ported.
  hookL at the head now measures like the testNN capture on pelvis, spine, head and hand_l (see "Hit parity from the
  laptop"); still off: hand_r moves less, the lab steps more. Root self balancing ported (with the attacker's kick
  exception). Not ported: root velocity limits (9 m/s, 800°/s), pelvis bounds. The testNN victim holds its sword: Right Ctrl draws it for the like-for-like comparison.
  The attacker's left hand (Nov 11): Unreal's forearm / calf roll conventions on attack poses, the wrists' +-5 cm
  stretch in attacks with its 0.3 s return, the ankles' +-2 cm calf leeway, testNN's joint limits (rotation free but
  the neck / head), the 10° left hand constraint, the floor at -0.5 cm, the attacker's sword always: forearm flips
  2 per 1500 frames (Unreal 3 per 1200), hand flips 44 (Unreal 50 per 1200); the hand still goes further off its
  target in the 20 frames after contact (median 26-33° vs 12-16°). The colliders match the game: physics.json holds
  the effective sizes (the asset's elements times its authored body scale, head 1.15, thighs / calves 1.12), the same
  as the robot's training rig.
- **One world at 240 Hz (Nov 11 night):** the robot lives in the characters' Jolt world (mirrored into the lab frame,
  the game's per-contact robot rules), everything steps at 240 Hz; Options > Physics rate: 60 Hz as testNN for
  comparing with Unreal. Ported too: root pelvis bounds (20 cm), root velocity limits (9 m/s, 800 deg/s), the defense
  forearm roll. The lab now runs the game's Jolt (Prophecy's patched 5.6.0, double precision, deterministic; Nov 12);
  the engine is ruled out for the feet / neck-hook mismatches. Still open:
  attack motion inertia, armed pose, end extension, attack loco drag, kick locomotion, kick calf return, parry-return
  flat-feet root.
- **In medias res in this lab (Nov 12):** main's loop (top bar start – end, js/medias.js) restores the whole robotics
  lab: the `sim` part (js/sim.js saveState / restoreState) also keeps the world's structure and rebuilds it before
  Jolt's restore: the attacker, both swords, the strikers and the hosted robot's bodies / strikers / cubes have
  chosen body IDs (FOE_ID0 9100, BLADE_ID 9130 / 9131, STRIKER_ID0 9140, ROBOT_ID0 9300, robot strikers 9170, robot
  cubes 9190: a chosen ID pushes lower indices onto Jolt's free list, so anything made after one must have one too);
  the constraint list is mirrored as Jolt orders it (addC / remC: Remove moves the last into the hole) and rebuilt in
  the kept order; what Jolt does not keep (joint damping springs, joint limits, wrist / ankle leeways, layers,
  self-collision masks, sword owner pairs; the robot's limit blend and dead springs) is put back where it differs
  (re-setting an equal limit or layer is not neutral). Every JS field of the sim and the robot, and the `robotics`
  part (the attacker and its seeded stream, hit events, grace, parry / dodge, tempering, sword gate, robot hand-off and
  cruise state, the bar), go through js/capture.js (generic, Jolt objects left out by J.WrapperObject: this build
  minifies the pointer field, and a captured one got the old world's pointer written back). A reload starts at the
  kept frame at once (main). `tests/medias_loop.cjs`: Attack 60-300 (3 hits) and Lab (bar, the robot taking over)
  60-400: every looped frame, the loops' and the reloaded pass's, byte for byte as the first pass (Jolt's bytes
  included); the sim keeps a motion hash too. Wall-clock timings (the robot's lastPolicyMs / lastPhysicsMs, the drawn
  poses' t) are not state and left out; the robot's hingeObs (a function) is made again while a limit blend runs.
  Settings are never rewound: after a kept frame the page's current settings act from F on (sim.settingsNow: the
  Profile's / Options > Reaction's body settings and the anti-jiggle motors' force / torque set in place, motorLimits;
  a motor the settings add or remove waits for Jolt's restore, settingsMotors), so an edit changes the next pass and
  its revert arrow gives the original loop back (tests/medias_settings.cjs). How each motor was made is kept in the
  constraint list's entries (never on Jolt's wrapper: the binding hands an old wrapper, properties and all, to a new
  object at a freed address). The kept frame is copied before a restore and before IndexedDB stores it; the robotics
  part waits for the Attack tab's set-up before a reload restores, and a frame kept before a model loaded never takes
  the loaded one away.
  Jolt calls contacts back in its broadphase's pair order, which depends on the world's history (not in its saved
  state): the attacker-player contacts (sim.foeContacts, read in order by the hit events) are sorted (player body,
  attacker body) after each step. A reload restores only once the late loads are in (app.js pendingLoads: the cruise
  model, the root offsets, lazy robot policies), not only the worlds and the Attack tab.
- **Profile (Nov 12, top bar):** the victim's reaction from scratch, per collider (js/profile.js, js/profileui.js).
  Big checkbox (default on, stored at once): it replaces Options > Reaction's Unreal chain; off, that chain runs as
  before (bit-identical: hitevent, sim, joint limits, rootbalance, rootbounds, replay 240 / 60). Tabs Hit / Always: a
  2D front schematic of the 23 colliders: symmetric (the left side laid out from its colliders' sizes on the idle
  pose, js/profilepose.js, the right mirrored), the colliders apart (trunk bands at their heights, clavicles beside
  the chest, arms at 40 deg, legs under the pelvis, 2.2 cm gaps); click = a body, double-click = it and all below,
  a limb always with its left / right mirror (edits and Reset set both); the box under it shows the clicked body's magnetisation (position, rotation),
  tolerance (cm, deg), joint damping, magnetisation mode, joint limits, anti-jiggle motor; an edit sets every selected
  body; Reset (the box): its bodies back to the save. Always = the body at rest (defaults = the Unreal setup) and the
  blend target; Hit = applied to every body at each counted contact (any body), then blended back (Misc: hold, mode /
  strength blends, switches back after 1 s); it starts equal to Always (a hit changes nothing on the body). Misc: push,
  stun, root balancing off, grace, head twist, feedback switch, motor force / torque, root balancing / bounds / limits
  (Unreal values). Save / Reset (top right) like the Reaction tab. The Main tab's Magnetization mode is dimmed while on
  (per body). sim.js: per-joint asset limits (setJointLimits), snapshot = Always, damping blend, profileHit.
- **Options > Reaction (Nov 12):** every setting that shapes the player's reaction to a strike, in one tab, in the
  order it happens: 1 on contact (push cap / delay / ramp / braking, stun, root balancing off, arm anti-jiggle off),
  2 trunk hit (the loosened modes and strengths per body group, the feedback tolerances a hit sets: spine_01 and up,
  pelvis alone, 0 / 0), 3 recovery (hold, mode and strength blends), 4 head
  twist (lateral attacks, gain, cap), 5 the body always (spine / neck damping, arm anti-jiggle sides / force / torque,
  neck & head limits, feedback tolerances), 6 the root always (self balancing, pelvis bounds, velocity limits). Also
  the Hit event and "hits switch to robotics" switches (moved from Lab; the old Hit event values box is gone, its
  stored values migrate). Defaults = testNN (`js/reaction.js`, `REACTION_DEFAULTS`); edits apply live (no reset)
  and glow when changed from the game; Save (top) stores them (`react`, only the changes), unsaved edits are lost on
  reload; an entry differing from the save shows a ↶ arrow that reverts it, Reset reverts all to the save, Game values
  sets the game's (Save to keep). No double-click, no intro paragraph. Sections 5-6 act on the player only (the attacker keeps the setup's). Tooltips name the Blueprint node.
- **Next (ideas, not started):** a hit reaction (stumble / fall, physical feedback into the NN), height-aware hits
  (jump / duck), options for bar height, length and knock strength.

## How to run / try it
- Cruise hand-off: Options > Cruise hand-off > Thresholds per group shows each group's live score / threshold
  while it is the robot (red when over); a limb under its thresholds turns from purple to the NN's colours; the
  pelvis checks that fail are listed bottom left. In replay (pause, scrub) the same readouts show the shown step's
  recorded scores judged with the thresholds as set now, so moving a slider re-judges that frame. Refit: `node tools/cruise_data.mjs <dir> 40 60` (~7 min), then
  `python3 tools/fit_cruise.py <dir>`.
- Open the lab page (link above). To republish: `index.html` (wrapper tags stripped, `<title>Robotics Lab</title>`,
  three.js r128 from cdnjs) with `js/`, `data/*.json` and each `.bin` as a base64 copy `<name>.bin.b64.txt`
  (`fetchBin` in `js/recorder.js` falls back to it), capabilities `{assets:{}, db:{}}`. Main's recipe (`.bin` as
  `application/wasm`) works too.
- Locally, as the base (`journal/MAIN.md`): `python3 server.py`, open `http://127.0.0.1:8896/`; on the laptop copy the lab to
  `Prophecy\Labs\robotics\` and run `MiniLab.cmd`.
- Stand still (the bar hits you after 1 s), or walk / run into its path (Z Q S D, Shift). R resets the character
  and the bar. ⚙ Options > Cylinder sets the speed. Tab for sim mode. ← to replay.
- Space: robotics (hold: it stays the robot; tap while it is the robot: back to the NN), live only. Backspace: dead /
  revive. Numpad 0: gravity off / on (robot and sim physics). The bar hits the robot after ~1 s at 90°/s.
- Attack tab (top left of the viewport): the attacker hunts the player; Options > Attack.
- Headless: `node tests/cylinder.mjs`, `node tests/robot.mjs`, `node tests/dead.mjs`, `node tests/rootinertia.mjs`,
  `node tests/slash.mjs`, `node tests/attack.mjs [family]`, `node tests/parry.mjs`, `node tests/parry_live.mjs [family]`,
  `node tests/dodge.mjs`, `node tests/dodge_live.mjs [family]`, `node tests/hitevent.mjs`.
- Attack tab in sim mode (Tab): the strikes push the simulated player and run the pre-robotics Event Hit.
- Re-export the robot: `HANDOFF=<Prophecy>/Exports/MimicKitEquipment/Recovery_Pelvismax161960_Unreal_20261026
  python3 tools/export_robot.py` (needs `onnx`).

## Decisions
- **Bar spinning about its middle, no post:** "only the floor and a rotating cylinder", so no hub or post; two arms
  sweep, so one hit every half turn. Its config is `SHAPES.cylinder` in `js/scene.js` (pivot, height, radius,
  length, start yaw, default speed); all its logic is in `js/cylinder.js`.
- **The yaw steps with the NN (30 Hz), drawn frames blend it** like the NN publications: the hit test, the
  recording and the replay all use the same yaws, and the simulation speed (1×, ½×…) slows the bar too.
- (superseded Nov 8: the bar no longer pushes the NN, see Hit -> robotics) **Swept test, not overlap only:** a fast bar moves up to 1 m per step at the start radius (360°/s); testing the
  sign change across the bar between the previous and the new yaw catches every crossing.
- (superseded Nov 8: the bar no longer pushes the NN, see Hit -> robotics) **Push before the NN step:** first done after it (like the base's wall), but the NN publishes the root it starts
  from, so the drawn body lagged a step and the bar went through the pelvis; in sim mode that pulled the hand 60 cm
  off and opened joints by 36 cm at 180°/s. Before the step: the drawn root is always clear of the bar at its yaw.
- (superseded Nov 8: the bar no longer pushes the NN, see Hit -> robotics) **Kick 1.5× the surface speed along the normal:** between a dead stop (1×, the bar would just carry the root) and
  an elastic bounce (2×). Not an option yet (only the speed was asked for).
- (superseded Nov 8: the bar no longer pushes the NN, see Hit -> robotics) **Hit counted once per contact:** a slow bar keeps catching up with the braking root (at 30°/s: 41 contacts in
  6 s); a new hit needs 10 steps (1/3 s) without contact.
- **Robot frames:** the robot world is the training frame (Z up). Lab = W·training with W = swap Y/Z, a reflection,
  because the lab's bone frames are the training bone frames with local Y negated (fitted on the 24 bone offsets:
  max error 3 mm). Any reflection that maps up to up works (the policies see a global frame but were trained over
  all yaws). Handoff: body origin = its anchor bone, body rotation = bone rotation × the rest bone→body offset;
  checked: joints well inside their limits, right side on the right.
- **Robot contact rule:** the fixture ignores separated manifolds of the robot; its own self-test shows this equals a
  zero speculative distance, which the robot-only world uses. Self contacts frictionless, floor friction 1.
- **Robot in its own Jolt world** (not the sim mode's): its iterations (40/8), contact rule and Z up are its own.
- **Jolt JS pitfalls found:** getters return shared temporaries (read each value before the next call), struct
  members (motor/spring settings) come back as copies (build and assign), and matrix products share their result
  (inertia is built in JS). Each one froze or exploded the robot until fixed.
- **Hand-off state satisfies the robot's joints (Nov 8, from "whole body jumps when going to robotic" / "weird
  steps" in repeated idle switches):** the NN skeleton bends elbows 2-3° off the robot's hinge axes and puts the
  torso / shoulders 2-3 cm off its joint anchors. Jolt snapped those back on the first substep, and the policy saw
  off-axis hinge rotations it never had in training (always exactly 0): its first command was |76| rad/s against
  ~2 in a settled idle (a 15 cm hop without the motor ramp; with it, a 1-2 cm bob and a 3-4 cm foot shuffle). Now
  hinges are projected on their axis (clamped to the limit) and positions rebuilt down the tree: first command 4
  rad/s, feet stay put (0.2 cm), pelvis 0.5 cm. Entry phase does not matter (any phase: same command).
- **Facing offset per hand-off, not a constant:** the robot's pelvis +X vs the NN's facing is 163° in the NN's idle
  pose, not the fixed 173° (3.019 rad) used on exit: each idle round trip turned the character 11.5° clockwise
  (9.7° offset + 1.8° the robot's shuffle). Measured at entry, reused on exit: 0.2° per round trip (the robot's own
  idle turn, `IDLE_PELVIS_HEADING` -165° vs where this checkpoint settles).
- **Robot -> NN: the NN starts from the robot's pose (Nov 8, clip snapshot 1: "R -> NN still does stepping and
  also rotates the body forward"):** `agent.reset` restarted the NN from its seed phase, a stride with the right foot
  54 cm up and the torso 12° forward; the NN spent ~1 s putting the foot down (feet 33 / 57 cm) and the lean showed
  through the 1.5 s blend (6° forward at 0.3 s in the clip). `Rig.encode` builds the NN's lower / upper states from a
  25-bone pose (decode(encode(pose)) = pose to 0.000 mm over walk / turn / run / stop), and leaving encodes the robot's
  last two poses (the previous one about the root a step back along the inherited velocity and yaw rate). After:
  feet 1-3 cm, lean within ~1°. Facing from the feet as well as the pelvis was tried and dropped: the foot bodies'
  +X yaw swings 6-19° on planted feet. Left: ~0.4° per idle round trip, the robot's pelvis settling 0.2-0.5° after
  each entry (it holds within 0.2° over 20 s after that).
- **Robot -> NN drawn blend: fade the difference, don't carry the robot's pose (Nov 8, clip snapshot 2: "the R ->
  NN when walking totally foot slides"):** the NN itself walked cleanly (its planted foot fixed for 10 steps), but the
  drawn pose blended from the robot's last pose carried along with the NN root over 1.5 s (lower body), so the
  planted foot slid with the root: 5-6 cm per step (median 5.1, max 12.6 cm; NN walking: 0.2). Since the NN now
  starts as the robot's pose (legs within 0.2 cm, arms ~4 cm off: the NN's spine / arm lengths), the first frame
  after the switch is the robot's last pose and only the bone-local difference fades out, over 0.39 s for all bones
  (`fadeOffset`). After: median 0.3 cm, p90 2.0-2.7 (foot roll), as the NN's own walk. The carried blend stays as the
  fallback when there is no robot pose.
- **NN -> robot: joint limit blend, 1 s by default (Nov 8: "slight popping in the elbow for N -> R ... blend the
  jolt limits from free to where they should be over a period of time ... keep the blend time in options"):** the
  robot's elbows / knees are 1-axis hinges, the NN's are free; fitting the pose to the joints at the switch moved
  hands / forearms 3.6 cm at once (eased over 0.2 s when drawn). Ported the game's `BlendToAuthoredAngularLimits`
  (`ProphecyAngularLimitBlendLibrary.cpp`: per axis, smoothstep from the start limit to the authored one, locked
  axes limited with a 0.5° floor and locked at the end, default 1 s) as `Robot.blendLimits`: the robot starts as
  the NN pose exactly and the limits close. Differences: the start is the joint's current deviation (+50 %, +1°),
  not free 180°, because the hinges' off-axis directions have no motor and a free start lets forearms / shins
  flop; the joint anchors (2-3 cm torso / shoulders) close the same way through linear limits; ball joints' 32 Hz
  sphere radius too. The policy sees hinges projected on their axis meanwhile (the off-axis input never occurred
  in training). Measured: 0.0 cm at the switch, off-axis 3.3° -> 0.7° at 1 s -> 0, gaps 3.2 cm -> 0.05 cm at 1 s,
  first command 4.7 rad/s, feet 0.4 cm, walking / running in unchanged. Options > Robotics > Joint limit blend
  0-2 s (0 = the fit at once, as before). Left: the loco policy's own idle elbow bend is ~5° straighter than the
  NN's (-44° -> -39° in 0.2 s), a quick arm settle in both modes (hands 1-1.8 cm per step for ~0.2 s).
  User, Nov 8: leave it (the physical robot settling into its own pose; no drawn ease, no slower arm takeover).
- **Hit -> robotics, hold rule (Nov 8: "remove [the capsule push] and auto switch to robotic when the character takes a
  hit on any limb that's not a self hit or that is not the foot hitting and i want it to last 1 sec from the last
  time he was in non get-up ... even when manually triggered"):** read as: the hold clock starts when the robot
  last became non-Get-Up (rule: pelvis >= 50 cm), and after 1 s of that it hands back. My addition: a new bar hit on
  a limb while it is the robot restarts the clock (otherwise it could hand back mid-stagger). Hit test on the NN's
  colliders (not the robot's primitives) in both modes: the same shapes the Colliders display shows, through
  BoneMap on the robot. The hit is checked against the pose on screen before the NN step, so the robot starts
  from exactly what was drawn and the NN step for that tick is skipped. Swept at 4 cm per sample at the tips: the
  first contact is within 1-4 cm of tip travel of a 1 mm reference, depth 0.4-8 cm when detected, 1-19 µs/step.
  The calf capsules reach ~3 cm from the floor, so a bar at shin height counts (not a foot).
- **Cube hits -> robotics (Nov 8: "in sim mode a hit is supposed to turn into robots, here i send a cube and nothing
  happens"):** main's B cube lives in the sim world; nothing tested it against the character, and the robot is in
  its own world. Now each frame the sim world's cubes are tested along their path (4 cm samples) against the
  character colliders (feet excluded; the physical body in sim mode, else the pose shown; `js/hits.js cubeHit`),
  only cubes faster than 2 m/s (one lying on the character is not a hit: a 20 kg cube resting on the fallen robot
  kept restarting the hold). A hit starts the robot and hands all cubes to its world (`Robot.addCube`), the one
  that hit from just before the contact at its incoming speed, so it strikes the robot; B while it is the robot
  throws into its world; leaving the robot hands them back to the sim world. Measured (bar stopped): 20.3 m/s cube
  on spine_01 (sim mode) / spine_04 (sim off) -> robot knocked 2.7-3.8 m, Get Up, back to NN at ~3 s.
- **Two physics worlds, and the "Robot in the sim world" check (Nov 8: "both sim and robotics are physic they
  shouldnt live in different world ?" ... "make a checkbox for me to check robot behaviour in sim world"):** the
  robot's world is its training setup (240 Hz, 40/8 iterations, speculative distance 0, floor friction 1, training
  frame Z up, which the lab maps by a mirror); sim mode's is the lab's (60 Hz, Jolt defaults 10/2, speculative 2 cm,
  floor 0.7). One world needs no retraining (the policy reads training-frame observations; the frame mapping is
  exact and physics is mirror / rotation symmetric), so the robot's behaviour there is its own world with the
  other's settings: Options > Physics world > Robot in the sim world (`Robot.usePhysics`, every world-wide Jolt
  setting copied live from the sim world, its step rate and floor friction). Measured (6 lying Get Ups, 10 s idle /
  walk / run): own 6/6, walk 1.51, run 3.06 m/s; sim world 0/6, falls in all three; only 60 Hz 0/6, falls; only
  10/2 iterations 5/6, walk / run fall; only speculative 2 cm 6/6, fine; only floor 0.7 5/6, fine; 240 Hz + own
  iterations with the sim's contacts and floor 6/6, fine. So a shared world must step at 240 Hz while the robot is
  on and keep the robot's 40/8 (Jolt per-body / per-constraint overrides); the user decides.
- **Cruise hand-off, robot -> NN (Nov 9: "a score per limb so we can have different thresholds ... for the pelvis
  separated too ... height vel angvel rotation"; PCA chosen over a small autoencoder and over comparing with the NN's
  own step):** one whole-body PCA on cruising loco (`js/cruise.js`, `tools/cruise_data.mjs`, `tools/fit_cruise.py`,
  `data/robot/cruise.json`, 85 KB). Features: 144, heading-free (pelvis heading frame, no command): pelvis height /
  rotation (up axis + forward pitch) / COM velocity / angular velocity, then per group (torso + head, each arm,
  each leg) the rest-relative joint rotations (6D), joint angular velocities and the head / hand / foot offset.
  Standardised with floors per kind (hinge off-axis rotation components never move while cruising), 51 of 144
  components (95 % of the variance). A group's score: its share of the reconstruction error plus how far its
  features pass their cruising range (99.9th percentile), normalised so 1 = the 99th percentile of held-out
  cruising. One whole-body model rather than one per limb so coordination counts (a leg in a normal pose but out of
  step shows as that leg). Data: 40 x 60 s cruising (random idle / walk / run, turns; entries from the NN with the
  app's limit blend; 66 k samples) + 60 bar / cube hits (15 k). Scores: cruising median 0.1-0.3; after a hit
  2-4 at 0.3-1.5 s, 0.3-0.7 at 1.5-3 s, 0.1-0.2 after 3 s. Hand-off with every threshold 1 and 0.2 s clean vs the
  1 s rule (from the contact): bar falls 3.2 vs 3.3 s, cube falls 2.3 vs 2.5 s, bar staggers 1.5 vs 1.0 s (it waits
  for the stagger to settle), cube staggers 1.05 vs 1.0 s. Cost 21 µs per tick (JS = Python to 4 decimals).
  Defaults: pelvis and legs 1, torso 1.2, arms 1.5 (they settle last; the NN's upper body blends in 0.39 s).
  Nov 9, later ("the duration rule for R -> N ... back but on top of the PCA ... after 0.5 sec ... of continuous PCA
  clearance"): one duration, Hits > Back to NN after (0-6 s, default 0.5 s, right end stay). With the cruise
  hand-off on it is how long every group must stay under its threshold continuously (Get Up or a new hit restarts
  it); off, it counts from the end of Get Up as before. The separate 0.2 s "Clean for" slider is merged into it.
- **Root inertia, robot -> NN (Nov 9: "3 values in unreal i was setting to give root motion more weight more
  inertia ... all 3 to 1 ... back to be triggered at R -> N with a blend to whatever value there is now"):** the
  three values are the game's **Set Locomotion Root Window Smoothing** factors (Distance, Direction, Orientation;
  Distance Deceleration -1 inherits Distance; `Docs/LocomotionRootWindowSmoothing.md`, `ProphecyNNRootWindowSmoothing.h`
  `FSample::Filter`, applied in `ProphecyNNLocomotionManager.cpp`). Ported as an `Agent.rootCtl` (no change to the
  NN runtime): each NN step the mover's 8 future roots are filtered in root0's frame (distance / travel heading /
  facing, fraction per step toward the new prediction), the NN reads the filtered window and the mover advances to
  the encoded root1 (velocity = that step / dt), exactly as the game. At the hand-off the factors start at the
  options (defaults Distance 0.15, braking = Distance, Direction 0.2, Orientation 0.2) and blend (smoothstep) to 1,
  the game's current values, over 1 s; then the filter removes itself (the game's all-one bypass). History seed: the
  robot's motion coasting (the game seeds from the last window the NN saw). Node: walking 1.4 m/s with the stick
  released, the plain mover stops the root in 2 NN steps (0.8 then 0 m/s), with the filter 1.31 / 1.02 / 0.63 /
  0.22 / 0 m/s over 0.5 s; from rest with run held, 0.27 -> 2.67 m/s in 9 steps plain vs 0.04 -> 0.60; factors at
  1 match the plain mover exactly; no speed step when it removes itself.
- **Keys (Nov 9: "backspace ... kill/revive the agent", "spacebar ... the robotic key ... if continuously pressed it
  stays in robotic mode"):** Space in live mode: from the NN, the robot; held, no hand-back until released (then the
  usual rule); a tap (< 0.3 s) while it is already the robot: back to the NN. Replay keeps Space = play. Backspace:
  dead / revive (from the NN it enters the robot first). Space while dead does nothing (toast).
- **Dead body (Nov 9: "limbs in space aren't actually free floating but get pulled toward some neutral position ...
  joint motors ... as cheaply as possible ... damping + tensions in a toggable dropdown ... reviving leaves the
  framerate free of that overhead ... Jolt making an articulated body sleep"):** research: the weightless "neutral
  body posture" (NASA Man-Systems Integration Standards / Skylab measurements; https://en.wikipedia.org/wiki/Neutral_body_posture,
  https://ntrs.nasa.gov/citations/20040200967): hips and knees flexed, ankles plantar-flexed, arms raised forward
  with elbows bent, head and trunk tilted forward, from the balance of the muscles' passive tension. The exact
  angles were not reachable from here, so `DEAD_POSTURE` (`js/robot.js`) is approximate: torso -8°, head -18°,
  upper arms 35° forward / 15° out, elbows 70°, thighs 40° forward / 8° out, knees 55°, feet 20°. Mechanism, the
  cheapest: Jolt's own SixDOF motors (already there for the policy) switched from velocity-damping to position
  springs (`FrequencyAndDamping`, Tension Hz / Damping ratio, torque capped at Strength x the trained caps) with
  each joint's target orientation = the posture x Posture (0 rest .. 1 full), built top-down from the rest pose,
  hinges on their own axis, within 0.95 x the limits. No script per step: the solver does it. Sleeping: the bodies
  allow sleeping only while dead, and the per-substep drag / spherical limits act on the `Body` directly
  (BodyInterface `AddForceAndTorque` / `AddAngularImpulse` with Activate restart Jolt's sleep timer: it never slept),
  skipping sleeping bodies; all asleep, the substep is just `world.Step`. Node (`tests/dead.mjs`): from a walk, the
  body rests at pelvis 0.15 m and all 15 bodies sleep after 1.6 s; physics per 30 Hz tick 4.0 ms awake, 0.11 ms
  asleep. Revive: `setDead(null)` puts back the trained motors (zero stiffness, trained damping, trained caps),
  disallows sleeping, wakes all; Get Up stands it up (pelvis 0.8 m in 2.1 s); the only thing left on the live path
  is an `if (this.dead)`. Zero-g check: joints converge to their targets (mean ~3°). Options > Dead body >
  Tension & damping (a dropdown): Limb tension on / off (off = limp, the trained joint damping x Damping), Tension
  1.2 Hz, Damping 0.7, Strength 20%, Posture 0.7; changed while dead, applied at once (bodies woken). Drawn gray.
- **Attack tab (Nov 9, overnight request: "a tab ... called attack where the agent i normally control will not react to
  my controls ... a predetermined sequence ... attack a player with an attack i will be able to choose ... targetting a
  bone ... random ... wait 0.75s (option) and start another ... port [the Unreal pipeline]"):** sources read: the
  PoseAgent Blueprint graph dump (`Saved/Diagnostics/SwordThigh/BlueprintGraph.txt`, Nov 5, the editor's own audit
  dump; NewFunction, tick debugging, EventGraph rendered to pseudo-code by a scratch parser), the C++
  (`ProphecyNNSlashRuntime.inl`, `ProphecySlashNative.inl`, `ProphecySlashFastGeometry.inl`, `ProphecyAttackTrim*`,
  `ProphecyNNLocomotionManager.cpp` StepSimulation), the docs (AttackControls, AttackTargetReach, ComputeCatchUp...).
  - The attack model (`js/slash.js`, `tools/export_attack.py`, `data/attack/`): checkpoint PredictivePin184064
    (`Content/locomotion/NN/Attack184064`: the Blueprint's tick-5 SetAttackCheckpoint), the game's native path
    (SlashFastGeometry::Use: learned lower 51 -> 43, native cone, learned pins, calf band, upper neural 217 -> 90 + 2
    sigmoid gates, native hand clamp, Finish's phase latches and FK). `tests/slash.mjs`: the game's own startup
    parity check (seed_input -> startup_expected) max error 1.8e-6 (the game requires 1e-3); 3.8 ms a step.
  - The attacker (`js/attack.js`): its own NN locomotion; NewFunction's distant attack (Compute Catch Up from the flat
    pelvis at root speed, Get Valid Attack Target's distance to limit with the GT radii + the Blueprint's extra
    reach; trigger when catch-up < 0.35 s or the target is > 40 cm inside, else run along the optimal pursuit
    velocity; Set NN Attack Target every tick); the trigger (seed input, labels, the two published poses encoded in
    the start carrier with root-relative hands); the end at Hit + post-hit tail - trim / 2 (odd trims hand off from
    the half-step pose: the lab has no 60 Hz tick); the return (root on the flat feet midpoint facing the target, the
    NN restarted from the attack's last two poses). `tests/attack.mjs`: all 16 families at head / spine_03 from 3 m:
    all hunt, trigger, arm, hit and finish; the striking body passes 7-25 cm from the target bone for fists / kicks /
    headbutt; the strike contacts the player's colliders in 31 of 32 cases (slashLU at the head misses).
  - The lab: the character becomes the player (stands, or walks / runs back facing the attacker: the Blueprint's
    victim loco debug); a contact after Armed is the Blueprint's Event Hit -> robotic; the attacking bodies push the
    robot as kinematic capsules in its world (`Robot.setStrikers`). Random attack / bone from a seeded stream (the
    Blueprint's Random Stream debug), so a reset replays the same fight. The bar is parked in the tab.
  - Half attacks (`Attacker.halfStep`): NewFunction's rule (the player moving away faster than 70 cm/s along the
    attack direction; kicks never half). The ghost attacks from its start carrier, seeded like a full attack (the
    current half-attack contract, HalfAttackGTInitialization.md); the legs and pelvis stay the running NN's (the
    attacker keeps running at the target); the spine_01 subtree is mounted on the real pelvis with the Blueprint's
    distributed compensation (ProphecyHalfAttackMount MountDistributed: the pelvis difference spread over the five
    spines, 20% each); the ghost aims at the target as seen from the mounted spine_05 (ReachTarget, 30 cm minimum
    horizontal reach); the visible upper body is fed back as the NN's upper history. The lab has no pawn
    collision, so the attacker's root keeps 60 cm from the player's (without it a half attack ran through the
    player). `tests/attack.mjs`: 5 families against a player walking back: all half, all finish, all touch.
  - The FK return (`js/fkreturn.js`): ProphecyFKReturnMath.h FCurve + PrepareForAttack + Begin + Apply with the
    accepted profiles (ProphecyFKReturnData.h) and the Blueprint's per-attack Hold / Trim (tick 5); world inertia,
    upper-arm twist removal (slashLD), slash winding (sign of the horizontal sweep flipped: the lab frame is the
    mirror of Unreal's), the 60 Hz tick clock (first sample at 2/60 after a natural exit). The accepted mixture is
    re-encoded as the upper NN's history (published and current). Hand-off spike (fastest wrist / head speed on
    the step after the end): kickR 12.3 -> 3.5 m/s, slashLD 10.0 -> 5.0, slashR 7.1 -> 2.8, jabR 5.8 -> 3.4.
  - Attack-start inertia (`js/startinertia.js`, Nov 9; Options > Attack-start inertia): the Blueprint's tick-5
    Start Pelvis Inertia (linear 15 ticks / 1, angular 10 / 1: ProphecyAttackStartInertia's pelvis velocity
    carried and decayed, the authored pelvis motion added on top, the hips re-solved), Start FK Core Inertia and
    Hand Inertia (hold 0, blend .1, response .25 core / 1 hands, momentum 1: the spine-to-head chain and the hands
    keep the walk's velocity and spring onto the attack, the hands re-solved by the arm chain). Feet inertia is off
    in the Blueprint (not ported). Full attacks: the layers feed back into the attack model's state (core rows,
    arm effectors) like the game's presentation feedback; half attacks: core and hands only, presentation only (the
    pelvis is the running NN's). Pelvis speed at the start of a jabR from a walk: 4.7 -> 0.6 m/s in one step
    without, 4.4 -> 2.3 -> 0.4 with.
  - Lower-body tempering at the return (`js/tempering.js`, Nov 9; Options > Lower-body tempering): the Blueprint's
    Lower Special Ended profiles (standing: feet follow 0, pelvis .2; moving: feet 1, pelvis .8; .5 s smoothstep
    back to 1; kicks: kicking foot .65 / Z .75 / rot .65, other foot .01 / .63 / .01, pelvis .8 / .5 / .4, .4 s),
    applied as ProphecyLowerTempering's TemperLowerPose against the previous published lower state inside the
    policy correction, before the foot pinning. The thighs are then re-solved to the pinned feet with both
    lengths kept, in the NN's own knee plane (simpler than the game's ResolveTemperedLeg transported hinge and its
    knee pole recovery). Full attacks only (half attacks keep the NN's legs). Fastest foot speed on the steps after
    the hand-off: jabR 1.1 -> 0.2 m/s, hookL 1.3 -> 0.0, overR 2.0 -> 0.1, kickR 23.3 -> 11.9, kickL 23.9 -> 11.1;
    the pelvis no longer lurches (hookL 2.2 -> 0.4 m/s peak, then a gentler 0.8 as the blend returns).
  - Not ported yet: motion inertia, forearm stretch, armed pose, end extension, the Run / Walk recovery checkpoint
    blend (the lab has only the run policy), the full attack's ghost loco drag.
- **The Blueprint as read (Nov 9):** the graph dump `Saved/Diagnostics/SwordThigh/BlueprintGraph.txt` was written
  Nov 5 by the editor's own audit command; `BP_ProphecyManualPoseAgent.uasset` was last saved Oct 27, so the dump
  holds the saved Blueprint (unsaved edits in an open editor would not be in it). Rendered to readable pseudo-code
  (scratch parser: exec flow from each entry, pure nodes inlined). What the lab takes from it:
  - NewFunction (the distant attack) and the attack loop: ported (js/attack.js).
  - Event Hit -> Set Locomotion Type (robotic): the strike -> robot.
  - Tick 5 ("tick debugging", is tick 5): SetAttackCheckpoint(PredictivePin184064), Set Trim Attack, Set Attack
    Target Extra Reach, Set Attack FK Return (per-attack Hold / Trim), Enable Spine01 Compensation Half Attack
    (distributed, position), SetNNInterpolationMode(AttackViewer): adopted. Physical-only settings (tolerances,
    Jolt self-collision pairs, joint damping, CCD, penetration slop, PHAT sweeps, foot trim, anti-jiggle, limb
    collision responses, physical hit events): not applicable to the lab's kinematic characters. Not yet: start
    pelvis inertia (15 / 1, 10 / 1), FK core / hand start inertia, motion inertia .03, end extension 50.69°,
    attack / ghost loco drag and inertia, kick locomotion, forearm stretch return .3 s, the defense settings
    (Dodge Inertia151341, Parry Step1216457, start delays, 2 frames after Hit, dodge upper inertia, parry FK return).
  - Upper / Lower Special Ended: the FK return (ported); lower tempering (feet follow 0 / 1 by input, pelvis .2 /
    .8, back to normal over .5 s), Set Attack To Locomotion Blend (Walk / Run, 1.5 s), foot tolerances / clamps
    (physical): not ported.
  - Stale or dead wiring found: the tick-5 Branch(false) leaves the (1, .8, 1, .7) root window smoothing branch
    dead (the lab's root inertia uses those factors at R -> N); Set Attack Forearm Stretch Return is called twice
    (.7 then .3 s: the first is overwritten); go attack's Select(Index = true) always gives slashLD and the bone
    Select(Index = false) always head (the random melee list and spine_03 / clavicle_l are unreachable); Set Left
    Hand Constraint (10°, all attacks) while Set Attack NN Feedback has LeftWristConstraint = false (the attack
    model never applies it); NewFunction calls SetNNHalfAttackEnabled(true) every tick; two Set Agent Time
    Dilatation nodes in NewFunction are disconnected; Event Tick's Branch(true) means KinematicAttackDefenseDemo
    never runs.
- **Parry (Nov 9): ported** (`js/parry.js`, `tools/export_defense.py`, `data/defense/`; Options > Player defense,
  Parry FK return, at the bottom). The game's upper-only parry network, checkpoint Parry1216457 (the Blueprint's
  SetParryCheckpoint at tick 5; `Content/locomotion/NN/defense/pickers/Parry1216457`), MLP 258 -> 512 -> 512 -> 90
  on its own saved training skeleton (`parry_skeleton.json`) and the six-box training attacker catalog
  (`attacker_colliders.json`). Ported: ProphecyDefenseFeatures (rebases, carry, the 50-float conditioning: attacker
  pelvis + one attack box, previous and current, Hit-window event, root command, fixed target, labels),
  ProphecyDefenseGeometry (LowerPose, EncodeUpper, RawPose, Finish, the exact-forearm clamp the checkpoint
  requires), ProphecyParryRuntime (Initialize / Prepare / Complete) and the parry half of
  ProphecyNNDefenseRuntime (start from the victim's two completed poses, each step after the victim's locomotion:
  frozen = training skeleton + the accepted locomotion pelvis and legs, the parry's upper written back into the
  locomotion upper's history, the drawn pose = Finish). Lifecycle as the Blueprint drives it: NewFunction asks
  Start NN Parry while the attacker attacks; the request waits for the attack's Armed latch (parry start delays all
  0); the parry ends 2 attack frames after Hit (SetDefenseFramesAfterHit 2), with the attack, or after 3 s; then
  the parry FK return (Set Parry FK Return: .28 s, inertia .7, easing 0, hold / trim .1 / .34, bone inertia spine 0
  / clavicle .19 / upper arm 1 / lower arm .63 / neck, head 1, hold .05, decay .8, world, spine angle .29).
  Half attacks: the attacker's root motion is taken out of its previous samples (SetDefenseHalfAttackHorizontal
  Velocity(remove, root)). The player holds no sword (Drawn 0). Robotics cuts a running parry.
  - Parity: the JS network vs ONNX Runtime on the exported file, 9.4e-7; the original trainer's three-step
    recurrence (`parry_recurrence_reference.json`): every input 258, decoded bone and next upper state within
    1e-6 (its network outputs fed back: the fixture's network is an older checkpoint, itself matched at 3e-7 by the
    JS MLP); the exact-forearm clamp on the Oct 6 install's 12 trainer cases, 2.4e-7 m (a hand built exactly on its
    elbow takes the fallback direction under 1e-6 m here, 1e-8 in the game's float32).
  - Live (`tests/parry_live.mjs`, standing player, every family): starts on the Armed frame, 5-10 steps, ends on
    Hit + 2 (pike and headbutt: with the attack, whose trimmed tail is shorter). First contact moves to a forearm on
    hookL, hookR, overR; none on slashRD; other attacks still reach the head or trunk (as the game's notes say, a
    parry is not a guaranteed block). Hand speed on the first parry step 2-7 m/s; on the hand-back 1-5 m/s.
  - Not ported: the forearm roll at the UE boundary (ProphecySpecialRoll::Forearms, a per-agent opt-in), the
    flat-feet root window at the return (ProphecyRootBalance), the defense collision pairs (physical).
- **Dodge (Nov 9): ported** (`js/dodge.js`, `js/upperinertia.js`; Options > Player defense: dodge, Dodge return).
  The game's full-body dodge, upper checkpoint Dodge151341 (SetDodgeCheckpoint(Inertia151341):
  `pickers/Dodge151341`), MLP 362 -> 512 -> 512 -> 112 (90 upper deltas + 22 raw movement controls) on its own
  signed-hinge training skeleton (`dodge_skeleton.json`). Its frozen walk / run lower networks are bit-identical to
  the lab's locomotion lower (`data/lower.bin`; checked by `tools/export_defense.py`), so they are not exported.
  Ported: ProphecyDodgeRuntime (Initialize / Prepare / Complete, the planned root + the learned correction once),
  ProphecyDodgeBanks (six path budgets: pelvis XY .6 m, each foot .6 m, pelvis rotation 10°, root XY .6 m, root yaw
  30°; drop above 30 cm), ProphecyDodgeLower (the 152 input from the dodge's own recurrence + the live mover's eight
  future roots, the 43-output cleanup: pins, sole contact integration, floor), FGeometry::SolveDodgeLower (pelvis
  and feet moves, legs re-solved on the transported hinge, feet above the floor) and the live boundary of
  ProphecyNNDodgeRuntime (episode origin at the start root, published root at the pose's root, the mover / current
  root moved by the correction, the locomotion lower / upper / heading buffers handed the dodge's states each
  step). Lifecycle as the parry, with the Blueprint's dodge start delays (game ticks after Armed: slashL 6, the
  other slashes 4, the rest 0) and 2 frames after Hit. The return: the dodge upper-body inertia
  (ProphecyUpperBodyInertia BeginDodge / ApplyDodge with Begin, Spring, BlendRotation, Apply, ApplyArms; tick 5's
  Set Dodge Upper Body Inertia: response .25 s, hold 0, blend .3 s, momentum 1, root-local hands; the EventGraph's
  .5 s copy is disconnected) and the Lower Special Ended dodge tempering (feet 1, pelvis .1, pelvis back over .5 s)
  on the player's own `LowerTempering`.
  - Parity: the JS network vs ONNX Runtime on the exported file, 8e-7; the native trace the original comparator
    matched (`dodge_trace_inputs.json` + `ue_dodge_trace_flat.json`, `tests/fixtures/dodge_trace.json`): every lower
    input, cleaned lower and pins, upper input, decoded bone, next lower / upper state, root and budget over the
    14-frame episode within 1e-5 (lower input 9.9e-6: velocity features divided by small scales; the rest <= 2e-6),
    padding frames not advancing it (6 steps). The trace's networks are older checkpoints: their recorded outputs
    stand in for them (the old upper is matched at 5.7e-7 by the JS MLP on `neural_reference.json`).
  - Live (`tests/dodge_live.mjs`, standing player): starts on Armed + the delay, ends on Hit + 2 (pike, headbutt:
    with the attack). No contact at all on slashL, slashR, slashRD (head / spine_05 without the dodge); contact
    delayed 1-3 frames on jabL, kickL, kickR, overR, jabR; the others still land. The root moves 0-5 cm (the
    dodge leans and shifts the pelvis more than it steps). Pelvis / hand speed 1-3 m/s at the start, 1.5-3.6 at
    the hand-back; thigh lengths within 1 mm.
  - Rough / not ported: in the lab the player's locomotion step still runs before the dodge on the stop step, so
    the return starts one NN step later than in the game (the game publishes the dodge's handed-back states on
    that step); the dodge return is presentation only (not fed back to the upper NN), as in the game. Not ported:
    the forearm roll, the flat-feet root window at the return, the root window smoothing reset, the wrist clamp
    inside ApplyArms (the lab's player has no locomotion wrist clamp), the defense collision pairs.
- **The pre-robotics Event Hit in sim mode (Nov 9)** (`js/hitevent.js`, `js/sim.js` per-body magnetization;
  Options > Hit event (sim mode), Hit event values). The disconnected Event Hit chain of the Nov 5 graph dump,
  which the user tuned in sim mode before the robotics. Sim mode is now allowed in the Attack tab: the attacker's
  strikes are kinematic capsules in the sim world (swept over each frame, from Armed), and a strike on the
  simulated pose fires the event once per attack (Attack Counter):
  - Set Root Magic Velocity 3: -RelativeVelocity (Jolt hit sample, body 1 relative to body 2, flipped to the
    receiver: = attacking body - victim body), flattened, clamped to 4 m/s, added over 6 ticks after .03 s,
    braking 18 m/s^2 (on the lab's NN root and mover). StartStunned .5 s: the lab holds the player's locomotion
    input at zero (the stun is only a flag in C++; what the Blueprint does with it elsewhere is not ported).
    SuspendRootSelfBalancing 1 s, Disable Arms Anti Jiggle 1 s: no lab counterpart.
  - a `trunk` victim body: Set Body Magnetization Mode Below(spine_01) = debug float 1; SetBodyMagnetizationBelow
    (spine_01) = debug float 2 (linear and angular; tolerance 0); upper arm chains .2; modes .5 on upperarm_r (twice:
    upperarm_l is never set, as in the graph), lowerarm_r, lowerarm_l; pelvis .2 linear / 1 angular; thigh chains
    mode .5; spine_01..03 .5. Then BlendMagnetizationModeToSnapshot(1, hold debug float 3, over debug float 3),
    BlendAllBodyMagnetizationToSnapshot(1, hold debug float 3, over debug float 4) (and the tolerances, not
    ported); clavicles 1. The "victim body == head" branch runs the same chain either way (stale).
  - a lateral attack (`lateral attack list`) on the head: the head's angular velocity about up += min(|attack diff
    velocity| x 5.5 (cm/s -> deg/s), 1500), signed + for attacks with an R, inverted for slashes (bool to +/-);
    about -Y in the lab (the mirrored frame).
  - The servo strength on this lab's sim: velocity += strength (target - velocity) per body, 0 leaves the body free;
    a per-body mode over the global one; snapshot 1 = strength 1 and the global mode; a body set during a blend
    restarts its own way back from the new value.
  - Values: debug floats default to the Blueprint's set debug float once at tick 5 (.19 / .12 / .08 / 2.97); the
    `trunk` (pelvis, spine_01..05, neck_01, neck_02, head) and `lateral attack list` (hookL, hookR, slashL, slashR)
    arrays are not in the dump: guesses, editable in Options until the user gives them.
  - Not ported: the physical feedback tolerances (the lab's NN gets no physical feedback), the Down-key die.
    `tests/hitevent.mjs`: fires once per attack, the torso servo values and their blend back on the Blueprint's
    clock, the root push (25 cm, settled by .27 s), the head twist, joint anchors within 1 cm.
  Robotics on a hit stays the behaviour with sim mode off.
- **Base shapes set to `null`, not deleted from the code:** `scene.js`, `sim.js` and `wallrun.js` skip missing shapes
  (the wall run is off: `opt.wall = !!SHAPES.wall`), so a later merge from `main` stays small.

## Tests (this branch)
- In medias res (`node tests/medias_loop.cjs <url> [attack|lab] [F] [N]`, SETUP / KEYS env; fail-fast, ~3 min a case;
  run cases one at a time: parallel headless browsers are slower than serial): Nov 12 matrix PASS, 12 cases: Attack
  defaults 60-300, dodge, walk back + half attacks, run back, sword for slashes only, Profile off, sim off + hits to
  robotics 60-300, 60 Hz (60-260); Lab bar + robot 60-400, robot in control at F (Space at 76, 100-320), robot dead
  (Space, Backspace), thrown cube (80-300). `node tests/medias_settings.cjs <url>` (edit / revert through the UI) PASS.
- Profile (`node tests/profile_panel.cjs <url>`): defaults = the Unreal body (motors, limits, tolerances, strengths),
  click / double-click selection, an Always edit reaches the sim, a Hit edit acts at a hit and blends back (switches
  60 ticks), popup Reset, Save / reload / Reset, the big checkbox, Misc, a real jabR hit goes through the Hit tab.
  reaction_tab.cjs and hitreaction.cjs run with the Profile off (PROFILE='{json}' to test it).
- Options > Reaction (`node tests/reaction_tab.cjs <url>`): every setting has a field, edits reach the live settings and
  the player's sim (arm motors, tolerance profile, neck limits, root balancing), are stored by Save only and
  survive a reload (unsaved edits don't), the ↶ arrows and Reset revert to the save, Game values + Save, no page errors.
- Bar hits (`node tests/cylinder.mjs`): standing / walking / running at 0-360°/s and -90°/s, first hit on the
  forearm / hand / pelvis, never missed against the 1 mm sweep; a bar topping at 4 cm touches the feet only and
  is not a hit. Browser (90°/s, standing): hit at 0.90 s on lowerarm_l (4.5 m/s) -> robot -> knocked down, Get Up
  -> standing at 3.87 s -> NN at 4.90 s (1.03 s), knocked 6.7 m out of reach; manual Backspace in idle -> back to
  NN 1.03 s later.
- Leaving the robot in idle (`tests/robot_roundtrip.mjs`, NN 1.5 s after): from the seed, feet 33 / 57 cm, a foot
  54 cm up, lean 0.7..12.1°; from the robot's pose, feet 1-3 cm, highest foot 9-10 cm (standing), lean 0.1..1.3°.
  Browser (headless): idle exit feet 3 / 2 cm, lean -1.2..2.8°, 0.0 cm pop; leaving a 1.8 m/s walk brakes in 22 cm,
  lean up to 6°. NN parity (`tests/parity.mjs`) unchanged.
- Repeated idle round trips (`node tests/robot_roundtrip.mjs [cycles] [robot ticks] [NN ticks]`, 2 s robot / 1.5 s
  NN): before, per cycle -11.5° facing, pelvis +1.2 cm at 0.37 m/s, feet 3/7 cm, foot lift 4.4 cm; now -0.2°,
  0.0 cm / 0.04 m/s, 0/0 cm, 0.0 cm. Browser (headless, 6 round trips, bar stopped): NN facing within 0.3°, largest
  frame-to-frame move at a switch 0.6 cm (feet) / 0.5 cm (head), feet at most 0.4 cm per frame while robot idles.
- `tests/robot.mjs` loco runs now anchor the facing like the app and reset the bar's velocity: idle 0.0 m in 10 s,
  walk +x / -x 1.5 m/s, run +x 3.1 m/s, run -y 2.7 m/s, walk/run/stop/turn fine, Get Up never needed (walk +y
  stumbled to 0.51 m, 0.36 m/s, in this run; a separate check from the same pose walks all four directions at
  ~1.5 m/s).
- Loco 329638 in the lab's Jolt (`node tests/robot.mjs`, from the NN standing pose, 10 s each, rule pelvis < 50 cm =
  Get Up): idle stays (pelvis 0.85–0.88 m, drifts 0.2 m); walk +x / +y / −x 1.9 / 1.6 / 1.4 m/s, never below 0.75 m;
  run +x 4.5 m/s, run −y 3.2 m/s, never below 0.64 m; walk → run → stop → turn 90° fine; Get Up never needed;
  ~4.3 ms per step. In the browser the stick drives it (walk, Shift run), badge "ROBOT · LOCO", purple.
- Hand-offs in the browser (headless, ~11 fps, walking, bar stopped): largest bone move from the frame before to the
  frame after the switch: NN -> robot 2.3–3.1 cm, robot -> NN 0.6 cm, against 1.5–2.9 cm median per frame for the NN
  walking (before the fixes: 16–22 cm entering, 17–24 cm leaving).
- `node tests/robot.mjs` (2026-11-08): actor parity 1.3e-5 rad/s (32 recorded vectors), ~3–5 ms per inference;
  handoff from the NN standing pose: all 14 joints inside their limits (largest 55° of 85°); Get Up from lying on
  the back / front / sides, several yaws: **6/6 stand within 6 s** (first standing at 0.8–3.6 s; some fall again and
  stand again, as the notes describe for long Get Up holds); standing under Get Up: falls at 0.9 s, 2.7 s of 10 below
  50 cm, travels 4 m; bar at 90°/s: knocked down at 1.2 s, back up, 1.1 s below 50 cm; ~6–7 ms per 30 Hz step
  (policy + 8 physics substeps).
- `node tests/cylinder.mjs` (2026-11-08): over 6 s, speeds 0/30/90/180/360/−90°/s × stand / walk into it / run
  across: the drawn root never comes closer than 47.0 cm to the bar's axis (contact distance 47.0); all poses finite;
  ~3–5 µs per step. Knock: 3.1 (30°/s), 9.0 (90), 14 (180), 28 m/s (360) standing. Pinned-foot slide p99 while
  standing and hit: 11–18 mm/step (6 mm without the bar). Sim mode standing: 90°/s body to target max 2.3 cm, joint
  gap max 0.4 cm; 180°/s max 9.1 cm, joint gap max 7.8 cm; 0.3–0.5 ms/frame.
- `node tests/parity.mjs`: same as on `main`. `node tests/rollout.mjs`: fine.
- `node tests/sim.mjs`: "run up the incline" and "wall run" now run on the flat floor; "walk then run" walks from
  z = −8 into the bar (its Jolt body stays at its start yaw there), hence max 66 cm / joint gap 40 cm. Expected.
- `tests/slope.mjs` and `tests/wall.mjs` need the incline / wall: not applicable on this branch.
- In the browser (headless Chrome): loads without errors (only the missing favicon), the bar hits the standing
  character after 1 s, the option and its storage work, sim mode runs, replay draws the recorded yaw.

## Frame-locked robotics and the 60 Hz robots (November 10)

GW's frame-locked time in this lab: one presented frame = 1/60 s of game time, 60 fps cap, no catch-up (main). Here
on top: the robot's policy runs at each 30 Hz tick (stepLive: the last tick's state is read, hits / cruise / hand-back
evaluated, then the next policy), and its physics substeps are spread over the frames by game time (`robotFrame`:
the substeps due by the end of the frame; whatever is left at the start of the next tick, `robotFinishTick`).
`Robot.policy` / `Robot.step(actions, n, u0, u1)` / `tickCubes` / `headingTick` split `act` (still there for node).
The robot is drawn as it was at the end of the previous frame (one frame behind, like the NN's interpolated poses).
The bar is a heavy (2000 kg) Discrete dynamic body without gravity in both worlds, driven every substep to its pose
on the drawn sweep (velocities from the pose error / h), no longer kinematic; robot and sim cubes are Discrete.

**Options > Robot physics** (bottom, default 60 Hz): 60 Hz = one physics step per frame with the shared 60 Hz
checkpoints (loco 361166 `20261109_232901_loco60_full_footcontact_2048`, Get Up 184130
`20261110_015714_getup60_standing_pose_x5_1024`, from `Saved/TrainingBackups/20261110-stopped`,
`tools/export_robot60.py`, `data/robot/loco60.bin` / `getup60.bin`); 240 Hz = 4 steps per frame with the original
checkpoints (loco 329638, Get Up pelvismax 161960). `Robot.setRate`: below the trained 240 Hz the robot's own solver
gets proportionally more iterations: with the trained 40 / 8 at 60 Hz the 60 Hz checkpoints sink and fall within 3 s
(the 240 Hz checkpoints too); with 80 / 16 they stand, walk, run and turn like the 240 Hz ones (node: idle 87-90 cm,
walk 1.4 m/s, run 3.8 m/s, turn-run min 60 cm; physics 1.3 ms per tick instead of 2.7, policy 2.2 ms either way).
The 60 Hz checkpoints also hold at 120 and 240 Hz. Robot in the sim world keeps the sim world's 60 Hz and settings.

## The 60 Hz robots analysed; Old lab switch (November 11)

**Old lab (temporary)**, Options > Lab, bottom: this lab as before frame-locked time, for comparing: real frame time
with catch-up steps, the robot's whole tick at once at 240 Hz with the original checkpoints (Robot physics ignored),
drawn interpolated, the bar kinematic, the character and cubes LinearCast (`Robot.setOld` / `Sim.setOld`, the old
tick branch in `stepLive`). Remove it with its code (marked OLD LAB) once compared.

**Why the 60 Hz robots fail** (node: `tests/robot.mjs` with `ROBOT_HZ=60`; 24 lying starts = 6 poses x 4 yaws):

| Get Up | stood |
|---|---|
| 240 Hz, original Get Up 161960 | 24/24 |
| 240 Hz, Get Up 60 Hz 184130 | 22/24 |
| 60 Hz, Get Up 60 Hz, 80/16 iterations | 7/24 |
| same, speculative ball limits (now on at 60 Hz) | 12/24 |
| same, 160/32 iterations | 13/24 |
| same, 2 Jolt collision steps per step (120 Hz inside) | 20/24 (physics 2.6 ms/tick, 240 Hz: 2.8) |

The 60 Hz Get Up checkpoint is fine (22/24 in the 240 Hz world): what fails is this Jolt rig taking 1/60 s steps.
More solver iterations barely help; smaller steps do. The ball limits matter most: they are the rig's own soft
32 Hz impulses (RecoverySphericalLimit), applied once per step outside Jolt's solver; without them Get Up fails
everywhere, and applied only every 4th step at 240 Hz it drops to 4/6. At 60 Hz they are now speculative
(`Robot.specLimits`: a joint about to cross its limit within the step is stopped at it), 7 -> 12/24. The 60 Hz
checkpoints were trained in MuJoCo's implicit 60 Hz solver (native limits inside the solve, soft contacts), which
Jolt's impulse solver at 1/60 s does not reproduce. Loco 60 Hz itself is robust here: 0/24 falls handed off
mid-stride (walk / run, 4 directions) and 0/24 with a 1.5 m/s shove (240 Hz loco: 0 and 1). In the lab it fails
mostly through Get Up: after a fall (the bar) it often doesn't stand again, so loco never comes back.

## Old lab vs new at 240 Hz (November 11)

- **Freeze when switching Old lab back off**, fixed: in old mode the 60 fps cap's due time kept advancing 16.7 ms
  per frame while frames came faster (a 144 Hz display: 14 s ahead after 10 s), so back in frame-locked mode
  every frame waited for it. Old mode now keeps it on the clock.
- **At 240 Hz the new robot stepping is the old one, bit for bit**: the policy every tick with its 8 substeps split
  4 + 4 over two frames gives exactly the same states as `act` (node, 150 ticks with bar hits). The only physics
  difference is the bar (heavy dynamic driven vs kinematic): trajectories diverge after a hit (it's chaotic), but
  over 16 bar hits each (90 / 180 deg/s, 8 bar angles) knock-downs, stand-ups and Get Up time are the same within
  the trial-to-trial spread (knocked down 10-12/16, all stand again, median 1.4-1.9 s, for kinematic and for
  2 000 / 20 000 / 100 000 kg). `Robot.setBar(cfg, mass)` and `barTau` (a soft pull back onto the sweep instead of
  the hard per-substep drive, default off) stay for later tests.
- What does differ: below 60 fps the frame-locked lab runs in slow motion (the old lab caught up to real time), so
  getting up looks slower; and the Robot physics option defaults to 60 Hz, whose Get Up stands far less often.

## Deterministic resets (November 11)

Every reset (R, the periodic reset, switching Old lab) now replays the same motion for the same input:
`freshWorlds()` builds the robot and sim Jolt worlds anew (`Robot.fresh`, `Sim.fresh`: Jolt keeps contact caches,
warm starts and sleep timers from one run to the next, and the robot its heading average), and clears the hand-off
state (yaw offset, last command, drawn frames used for the entry velocity, root inertia, tempering). Old lab now runs
on the frame-locked clock too (real frame time can't replay a run), so it only switches the robot side: whole tick
at 240 Hz with the original checkpoints, interpolated drawing, kinematic bar, LinearCast bodies. Checked headless:
R twice, 300 ticks with no input (the bar hits, Get Up, hand-back), identical tick for tick in new 240 Hz, old lab
and new 60 Hz. That run: robot 76 ticks / Get Up 18 (new 240), 77 / 28 (old), 101 / 31 (new 60).

## Why old and new differ at 240 Hz (November 11)

With the deterministic resets, the same run (no input, the bar hits the idle character) compared tick for tick:
with the bar made kinematic again, the new lab reproduces the old one exactly: every robot state (recorded one tick
later, since the new lab records the state a tick starts from), the hand-back tick and the NN after it. So at
240 Hz the only cause of different motion is the bar: the heavy (2000 kg) dynamic bar driven every substep vs the
kinematic bar (infinite mass); they differ from the first contact. Fixed on the way: the new tick order handed back
to the NN one tick later than before (the hand-back reads the last tick's physics at the start of the next tick);
the NN now steps in that same tick, as it did.

## Seed, and the dynamic bar in both modes (November 11)

The bar is dynamic in the old lab too (it was the only physics difference), so at 240 Hz the old and the new lab now
give the same robot motion (checked: identical robot states, one tick apart in the recording). **Seed** (Options >
Lab, bottom): a seeded stream restarted at every reset gives the bar its start angle; R replays the same run, double
R (twice within 0.4 s) resets with the next seed; editing the number resets with it. Checked headless: R twice
identical; double R seed 1 -> 2 (another run), R again keeps seed 2 and replays it.

## Old lab checked against the pre-overhaul code (November 11)

`tests/old_vs_new.cjs` (playwright): the lab at a98bdbe (the last commit before frame-locked time, served from a
worktree) and the current lab with Old lab on, side by side, under the same fake 60 fps clock and the same scripted
input from a reset; every tick (NN root, all 15 robot bodies) and every drawn frame compared. Three runs of 450
ticks: the bar hits the idle character (robot, Get Up, back to the NN); running then Space (robot loco, back);
sim mode, walking, two cubes thrown (sim character hit, robotics). With the old real-time clock (Options > Lab >
Old lab: real-time clock) and the old kinematic bar (test only), all three are **identical tick for tick** (77 /
48 / 224 robot ticks, Get Up 28 / 0 / 101 in both). Nothing of the robot, the NN, the hand-offs or sim mode was lost.
The only drawn-frame differences: a few ticks where the real-time loop's summed frame times round to the other
side of the step (each page's own clock), so it draws alpha 0 / 0.5 instead of 0.5 / 1 there, and sim-mode poses
following those frame times; the old code does the same from one run to the next.

So the Old lab differs from the old lab only by what was asked since: the dynamic bar, and the frame-locked clock
(replayable resets), now optional (Old lab: real-time clock). Seed 0 (the default) is the original bar start angle.

## Seed in the top bar, T / R (November 11)

The seed moved to the top bar (after the periodic reset), with a ◀ arrow back through the seeds used before (kept in
the browser, last 50). **T** resets with the same seed (the same run again), **R** resets with the next seed, typing
a number resets with it (double R is gone). The seed also drives the Attack tab's random stream (the attack tab's
own Seed slider is gone: one seed for both). Checked headless (240 Hz): T vs T identical in the lab and the Attack
tab; the reset of a tab switch vs a T right after: identical in both tabs; R gives another run, ◀ comes back to the
previous seed and replays it exactly; the periodic reset replays the same period every time, in both tabs.

## Key recording and replay (November 11)

Top bar, after the seed: **Play keys**. Off (recording, red ● and seconds): from each reset, the keys that drive the
simulation (Z Q S D, Shift, Space, Backspace, Right Ctrl, Tab, B, C, Numpad 0) are logged by frame since the reset,
with the camera (orbit yaw / pitch / distance, the free cam's focus: it turns Z Q S D into a direction and aims the
cubes) and the switches they toggle as they were at the start (sword, sim mode, free cam, gravity); at the next
reset that run is stored (this browser, the last run). On (green ▶): every reset (T, R, ◀, a tab, the periodic
reset, Old lab) replays the stored run's keys and camera from frame 0, the keyboard's simulation keys and the camera
wait until it ends; ticking it saves the run so far and replays it, on the seed it was recorded with. The Space tap
(robot -> NN under 0.3 s) counts game frames now, not real time. `tests/keys_replay.cjs`: a run played with real
key presses (walk, camera drag, run, Space hold for the robot, a cube, sim mode, strafe), then Play keys: identical
tick for tick to the played run, and replay vs replay identical, in the Lab and the Attack tab.

## Sim mode comes back after robotics (November 12, local session)

The user: "when i die/revive i lose sim mode fix it". Entering robotics turns sim mode off (the robot replaces the
simulated character); leaving it never turned it back on. Now `leaveRobot` restores sim mode when it was chosen (Tab,
stored per tab: `simWanted()`): after dead / revive, a bar hit, Space. Sim mode off before stays off. A robotics-lab
feature (the robot exists only here), so on this branch only. `tests/deadrevive_sim.cjs`: Tab on, dead, revive, Get Up,
back to the NN with the character simulated; Space and back; off stays off; no page errors (it failed before the fix).

## The hit reaction at 240 Hz: the servo kept at 60 Hz (November 12, local session)

The user: "the physic reaction from hit is now a lot different at 240hz ... head jiggles rapidly back and forth like
chewing gum". Cause: the servo (the velocity rewrite toward the pose, CalculateRewrite) ran every physics step. At strength
s < 1 (a hit weakens the torso / head) a per-step rewrite is a spring-damper whose stiffness grows with the step rate
squared: at 240 Hz the weakened head oscillated about 4x faster. Fix (`js/sim.js` SERVO_HZ = 60): the servo runs once
per 60 Hz frame, aiming at the frame's end, and the 4 physics steps resolve joints and contacts; the gravity
compensation over a block of k steps is G (k h + h) / 2 (exact). At 60 Hz physics it is the previous servo bit for bit.
Same for the attacker's servo and the held sword's follower.

| | head reversals after hits | head turn change per tick / frame | head off its target after a hit (cm, 0-5 / 5-10 / 10-20 / 20-30 ticks) |
|---|---|---|---|
| Unreal replay: 60 Hz | 2 | 4.8 rad/s | 9.3 / 8.7 / 10.4 / 6.8 |
| replay: 240 Hz, servo every step (before) | 74 | 15.9 | 10.4 / 9.4 / 7.0 / 3.4 |
| replay: 240 Hz, servo at 60 Hz (now) | 6 | 5.1 | 11.6 / 12.7 / 10.4 / 8.9 |
| Unreal itself | 4 | 3.2 | 10.2 / 9.4 / 7.9 / 5.2 |
| live hookL to the head, 12 hits: 60 Hz | 0 per hit | 3.1 rad/s | head peak 20.5 cm, back under 3 cm in 47 frames |
| live: 240 Hz before | 15.8 per hit | 38.9 | 26.5 cm, 69 frames |
| live: 240 Hz now | 0.1 per hit | 3.1 | 21.9 cm, 50 frames |

Tried and not kept: re-aiming full-strength bodies every step over the time left (stiffer against contacts: the
walk-into-the-bar case p99 9 cm instead of 43) made the attacker's hand push through the head harder than at 60 Hz (head
17.6 cm off vs Unreal 10.2 right after a hit). Left as is: a body pushed by the heavy bar in sim mode (Lab tab, only with
"Robotics on a bar hit" off) yields more than at 60 Hz (`tests/sim.mjs` walk then run: p99 43 cm vs 16; the robot
takes bar hits by default). Measures: `tests/replay_unreal.mjs` prints the head jiggle (SIMHZ=240 for the lab's rate);
`tests/hitreaction.cjs` prints it too, RATE=60|240 and SERVO=240 (the old per-step servo) switches. Checked: `sim`,
`hitevent`, `rootbalance`, `rootbounds`, `attack`, `robot_oneworld`, `oneworld_park`, live `oneworld_live`,
`sim_determinism` (identical).

## The lab runs the game's Jolt (November 12, local session)

The user approved the Emscripten download ("Yes, download it"), then: "feel free to finish the job as you think fit".
- **vendor/jolt.mjs is now the game's engine:** Prophecy's patched Jolt 5.6.0 (`Intermediate/JoltMigration/Upstream`:
  release v5.6.0 + the numerical safety containment and the contact impulse observer), **double precision,
  cross-platform deterministic** (no FMA, `-ffp-contract=off`), built to a single-file WebAssembly ES module with the
  JoltPhysics.js **1.1.0** bindings (the ones made for v5.6.0; 1.1.1's only addition, a collision estimate helper,
  needs a newer Jolt and the lab doesn't use it), the WebAssembly embedded as base64 (plain text, so the published page
  can carry it). `vendor/provenance.json` records it; `tools/jolt/build_jolt.ps1`
  rebuilds it (Emscripten SDK in `C:\Users\singerie\source\emsdk`, bindings in `C:\Users\singerie\source\JoltPhysics.js`
  with `tools/jolt/JoltPhysics.js-CMakeLists.txt`: Jolt from the local source, no typings step, the glue compiled with
  the library's defines and NDEBUG). `js/jolt.js` is the only loader: no fallback to the CDN's stock jolt-physics (a
  different engine would silently change the physics; the published page used to run that CDN copy, as `vendor/` was
  never published: it is now). Every lab position argument already used RVec3, so the double build needed no change.
- Checked: RVec3 holds doubles (1,000,000.123456789 kept; the old build rounded it to .125); every node test passes
  (`sim`, `hitevent`, `rootbalance`, `rootbounds`, `attack`, `slash`, `parry`, `dodge`, `robot` own / hosted, `robot_oneworld`,
  `oneworld_park`, `dead`, `robot_roundtrip`); live `oneworld_live`, `sim_determinism` (resets identical), `keys_replay` (identical). It is faster: robot physics 4-5 ms per tick (was
  7-11), the characters 1.3 ms per frame at 240 Hz (was ~3).
- **The robot on it** (`tests/robot_falls.mjs`, 16 runs of 20 s in the shared world, a random idle / walk / run command
  every 3 s): 8 / 16 runs fell on both engines (Get Up 1.1% of the time on the new one, 2.3% on the old). Get Up stands
  from 6 / 6 lying starts; walk 1.53, run 3.03 m/s. Same robustness: no retraining needed. (Random commands are the
  checkpoint's known weak spot, as in the robot benchmark.)
- **What it says about the remaining mismatches:** the Unreal replay at 60 Hz gives the same numbers as on the old
  engine (calm foot angle 2.3 / 2.0 deg vs Unreal 0.5 / 0.7; the lab's feet on the floor, Unreal's 0.2-0.65 cm into it;
  hit 114's head 52 cm off at +5). The engine (version, precision, patches) is ruled out. Left to look at: how Unreal
  drives the feet (its physical foot targets and the ankle range in its own build) and its contact solve; Unreal's
  plugin is double precision but not built deterministic (FMA on), so bit-for-bit lab = game also needs the game's
  plugin rebuilt with CROSS_PLATFORM_DETERMINISTIC (part of the Unreal rebuild).

## One world at 240 Hz (November 11 night, local session)

The user's decisions (no back-compat with today's Unreal: the lab is the reference and Unreal gets rebuilt from it
later): "we're gonna do 240hz for everything for now so we share 1 unique world, you can keep it 60hz for comparison
purposes with unreal". Also: only the run policy is used (no walk/run recovery blend), and the clock stays frame-locked
(1 frame = 1/60 s, 60 fps cap, no catch-up) as in Unreal (`bUseFixedFrameRate`, `FixedFrameRate=60`).
- **One world:** the robot now lives in the characters' Jolt world (`js/robot.js` `host`, `hostRobot` in
  `js/app.js`). Its training frame (Z up) is mirrored into the lab's Y-up frame (W, det -1): positions / forces W,
  rotations (-W qv, qw), angular quantities -W, inertia W I W, shapes W R S0, joint frames (W x, W y) so constraint-space
  motor targets are (-x, -y, z). Every Jolt read / write goes through that adapter. The game's robot rules move from
  world settings to per body / contact, as in Unreal's one world (`ProphecyJoltRobotState.inl` RobotContact): 40 / 8
  iterations on its bodies and joints (x2 at 60 Hz), separated manifolds ignored (touching points only), self contacts
  frictionless, robot vs static friction 1 / restitution 0. The bar, the floor and the cubes are the shared world's.
  While the NN has the character the robot's bodies and joints are out of the world (left in, even inactive, they made
  the Attack tab's resets differ from step 44); the NN character's bodies leave it while the robot has it.
- **240 Hz:** the characters' world steps 4 times per frame (`Sim.setHz`); Options > Physics rate (was "Robot
  physics"): 240 Hz everything (default; a stored 60 moves to 240 once) or 60 Hz as testNN, for comparing with Unreal
  (the robot then uses its 60 Hz checkpoints). Old lab (temporary) keeps the robot's own world, the characters at 60 Hz.
  "Robot in the sim world" is gone (it is always so now). Disable Arms Anti Jiggle counts game ticks (60 / s), not
  physics steps. `tests/replay_unreal.mjs` runs at 60 Hz (SIMHZ to change it).
- Checked: `tests/robot_oneworld.mjs` (one tick in the air, own world vs hosted: max 3.6e-6, float rounding; on the floor
  a flat foot's contacts are solved in mirrored order, so the walk is compared by outcome: walk 1.59 / 1.58 / 1.55 m/s,
  run 2.94 / 3.00 / 2.99 m/s, no fall, own world / hosted with its settings / hosted as the lab runs it);
  `tests/robot.mjs` HOSTED=1 (Get Up 6 / 6 lying starts, idle, walk 1.52, run 3.11 m/s); `tests/oneworld_live.cjs`
  (the page: hosted at 240 Hz, robotics stands and walks 4.9 m, back to the NN, the bar's hits, the Attack tab at
  240 Hz with hit events, no page errors); `sim.mjs` at 240 Hz (body to target p99 6.1 cm vs 16.5 at 60 Hz, joint gap
  p99 1.8 vs 7.4 cm); `hitevent`, `rootbalance`, `attack`, `dead`, `robot_roundtrip`, `keys_replay` (identical);
  `tests/sim_determinism.cjs` (Attack tab, sim mode, every reset replays identically; the test now waits for the
  robot: hosted mid-run, it joined the world during the first run), `parry.mjs` / `dodge.mjs` (their Windows path fixed),
  `oneworld_park.mjs` (park / unpark across world resets: a joint removed from the world was freed, so the robot holds a
  reference to its joints).
- Not done: the unified Jolt build (the lab's WebAssembly from Prophecy's patched Jolt 5.6, double precision,
  deterministic): needs the Emscripten SDK and the JoltPhysics.js bindings (not on this machine, a 1-2 GB download on
  a disk with 5.7 GB free: waiting for the user's OK). `server.py` now serves `.mjs` as JavaScript (Windows mapped it to
  text/plain, so the page fell back to the CDN copy of Jolt).
- **Rules the lab still lacked, ported (testNN's Blueprint values):** Set Root Pelvis Bounds (on, 20 cm): with the
  pelvis simulated, a root more than 20 cm from it (horizontally) moves onto that circle by a pose-preserving
  translation (`Agent.translateRoot`: every root, the mover and the windows by one offset, every recurrent / published /
  feedback state rebased so world poses stay; not in full attacks, defense, robotics or wall run). Set Root Velocity
  Limits (900 cm/s, 800 deg/s, on): every segment of the NN's root window (magic included) within the caps, one linear
  and one angular scale about root0; when they bind the mover takes exactly the encoded root1. The forearm roll
  convention on parry / dodge poses too (DefenseForearmRoll: the idle roll carried by the upper arm, the hands on their
  fixed attachment). `tests/rootbounds.mjs`: translation keeps poses to 8e-16, the root lands 20.0 cm from the pelvis,
  a 20 m/s / 30 rad/s push is capped at 9.00 m/s / 800 deg/s, ordinary running never binds (identical to no limits).
- **Dropped from the mismatch list:** the walk / run recovery blend (the lab only uses the run policy, by decision).
- **Still open (each needs reading the C++ and its own check):** attack motion inertia (.03), the armed pose, the end
  extension (50.69 deg), the attack's locomotion drag, kick locomotion, the kick's calf length return, the flat-feet
  root at the parry return. The feet's 0.2-0.65 cm sink in Unreal and the few neck hooks whose head kicks differ are
  still unexplained: the unified Jolt build is the next suspect.
- At 240 Hz the hit reactions are stiffer than at 60 Hz (headless `tests/hitreaction.cjs`, random attacks: pelvis peak
  2.3 cm vs 6.1, head 16.8 vs 8.7 cm, NN pelvis 21 cm in 0.5 s vs 24): comparisons with Unreal stay in the 60 Hz mode.

## The attacker's left hand: the Unreal rules it was missing (November 11, local session)

The user: "i'm looking at the left hand after the attack for the attacker and i see it violently twisting flipping,
in unreal it has a sword and seem to behave a lot better ... don't stop until you're confident everything is
correct". Everything below was read from the C++ and the Blueprint graph, not tuned.
- **The forearm's roll in attacks** (the main cause). Unreal rebuilds every attack pose's forearm at the output
  ("UE boundary", `ProphecyNNSlashRuntime` SetForearmRollFromUpperArm; Set Special Forearm / Calf Roll Correction, on
  by default): the idle local roll carried by the upper arm, then the shortest swing to the wrist, as locomotion does.
  The lab kept the attack decoder's projected-pole rule, which flips when the pole lines up with the forearm. Full
  attacks also get the locomotion calf hinge (SetCalfRollFromThigh). Shown pose, physics and strikes only; the
  decoder's state keeps the trained rule (`Attacker.rollFix`, `js/attack.js`).
- **The wrists slide during attacks** (`ProphecyForearmStretch.cpp`, the Blueprint's Set Attack Forearm Stretch
  Return): from an attack's start each physical wrist slides +-5 cm along the forearm (a second SixDOF on the joint,
  `SetWristRange`), as the decoder stretches the hand up to 5 cm; the lab's wrist was locked, so the servo yanked the
  hand against it. At the end the stretch returns over **0.3 s** (the 0.7 s call runs earlier in the same Sequence):
  the hand shown at Rest + Delta·w, the physical wrist locked at its captured stretch · w, the hand's drive target at
  that length. `js/limbrange.js` ForearmStretch, `sim.setLimbRange`.
- **The ankles slide too** (`ProphecyKickFootLeeway` / `ProphecyPhysicalFootTarget`, Set Locomotion Calf Clamp 2 cm):
  +-2 cm along the calf in locomotion and half attacks, 0 in full attacks and parry / dodge (tightening over a 0.25 s
  smoothstep, opening at once), kicks 7 cm (back over 1 s). `AnkleLeeway`.
- **Joint limits**: testNN's BeginPlay frees every joint's rotation (Set Use Authored Angular Limits false), then
  restores the asset's on neck_01, neck_02 and head only (`AUTHORED_LIMIT_BONES`). **Left hand constraint**: 10°
  (Set Left Hand Constraint, Attack mode) in the attack decoder (recurrent state included) and on every published
  pose. **The floor**: testNN's Floor_0 collision top is at z -0.5 cm (SIM_FLOOR_TOP).
- **The attacker holds its sword** by default (Options > Attack > Sword: always; begin_f2 equips every agent; a stored
  "auto" moves to "always" once).
Measured live (`tests/attacker_twist.cjs`, Attack tab, sim mode, hookL at the head, sword in hand, 1500 frames) vs
Unreal's capture (`tools/unreal/hitcompare_attacker_twist.py`), windows -10..0 / 0..10 / 10..20 / 20..40 / 40..60
frames from the hit:

| | lab before | lab now | Unreal |
|---|---|---|---|
| lowerarm_l target speed p95 (°/s) | 5057 / 8097 / 1112 / 789 / 1185 | 2074 / 1955 / 1077 / 510 / 1273 | 1795 / 1757 / 1734 / 1027 / 1712 |
| lowerarm_l physical flips (>60° in a frame) | 15 / 1513 | 2 / 1519 | 3 / 1200 |
| hand_l physical flips | 71 / 1513 | 44 / 1519 | 50 / 1200 |
| hand_l off its target, median (°) | 12 / 26 / 34 / 2 / 0 | 4 / 26 / 33 / 0 / 0 | 2 / 16 / 12 / 2 / 3 |
| hand_l off its target, p95 (°) | 59 / 98 / 103 / 62 / 55 | 17 / 117 / 60 / 19 / 4 | 38 / 136 / 95 / 34 / 39 |

("Before" already had the 10° wrist clamp and the joint limits.) What's left is the 20 frames after contact, where the
lab's hand is pushed further off its target than Unreal's (median 26-33° vs 12-16°). The replay of Unreal's own poses
(`tests/replay_unreal.mjs`, now with the same wrist / ankle rules) gives 18 / 19° there, so it comes from how the
lab's hook meets the head, not from a missing rule. Feet: Unreal's foot boxes sit 0.2-0.65 cm into the floor
(median; p10 0.7-1.4 cm), the lab's on it; the floor and the ankle leeway brought the lab's calm foot angle from
3-5° to 1.3-2.6° (Unreal 0.3-0.7°); the cause of the remaining sink isn't found (same slop 0, steps, materials,
restitution, no soft contacts in the native listener). Colliders: the asset's raw thigh / calf / head elements read
12-15% thinner than `data/physics.json`, but its bodies carry an authored scale (head 1.15, thighs / calves 1.12;
Prophecy `Docs/JoltIntegrationStatus.md`), so the effective shapes are physics.json's, and the robot's training rig
(`data/robot/rig.json`) has the same sizes. No mismatch.
Checked: `tests/hitevent.mjs`, `rootbalance.mjs`, `attack.mjs`, `slash.mjs` pass; `sim.mjs` as before;
headless `tests/hitreaction.cjs` (random attacks, 10 hits, no page errors).

## Replaying Unreal through the lab's physics (November 11, local session)

The user asked why it can't be 1:1 when both use Jolt (different builds: Unreal double precision + FMA + a thread
pool, the lab the single-precision WASM build; the NN on the GPU vs JavaScript; a ported, not shared, Blueprint / C++
layer; and a chaotic fight), then: "your plan on getting it closer sounds good go ahead". The plan: take the lab's NN
and the fight's own history out, and compare the physics port alone.
- `tests/replay_unreal.mjs <capture.json>`: both lab characters start on Unreal's recorded physical bodies and are
  driven every tick to Unreal's recorded NN poses (the victim and the attacker, both with their swords); the lab's hit
  event runs from the lab's own contacts, gated from Unreal's hit tick (Armed is not recorded). Frames: p_lab =
  (x, z, y)_ue / 100, the bone axes the same map with the local Y negated, angular velocity -W w. Check: Unreal's bodies
  placed in the lab's rig join to 0.05 cm on average (0.55 max). Knobs: GATE, PRE / POST, NOTWIST, DF, GLOBALS
  (e.g. `__noDamping,__linearBlend,__fullGravityPredict`).
- What matches: between hits the lab follows Unreal's bodies to ~1 cm (head error before a hit 0.2-1.9 cm, pelvis
  0.35 cm mean all run); the attacker's hand speed around contact (lab / UE m/s, ticks -4 -2 0 +2: 11.7/11.0,
  11.1/11.5, 4.3/4.1, 9.6/8.6); hits land on the same bodies at the same tick; head twists 122 vs Unreal's 103 (the
  editor log's "head twisted" prints; Unreal's log stamps UTC).
- What doesn't: on about half the neck hooks (378, 618, 678, 978) the lab's head keeps accelerating 2-3 ticks after
  contact (e.g. 4.2 -> 6.8 -> 9.2 m/s) where Unreal's slows at once (3.6 -> 3.0 -> 2.1): the lab's hook pushes through,
  Unreal's attacker yields more (its hand 9.2 cm off its pose at +2, the lab's 5.0). The other hooks (198, 438, 558,
  1098) are within ~10%. The head ends 10-50 cm from Unreal's for ~10 ticks, then back to 2-6 cm by +30.
- Ruled out with the replay: the head twist (off: no change), the joint damping (off: small change), the hit chain's
  values (a fresh graph dump is identical to the 05:48 one; its literals are wired from the debug floats; the "victim is
  head" branch continues either way; the mode Select picks spine_01), the masses (physics.json = the asset's,
  neck 0.597 kg), substeps (Unreal also 1 per tick: substepping max 0.016667 s, dt exactly 1/60, no override), CCD
  (Discrete on both), solver iterations (Jolt defaults on both).
- Fixed in the port (Unreal's code, each small here): the magnetization / tolerance / mode blends back to the snapshot
  are a smoothstep T^2 (3 - 2T) (ProphecyPhysicalContext FCell::Sample; the lab blended linearly); the parent's
  predicted endpoint for local-mode children drops the gravity compensation at the parent's strength
  (PredictCommandFrame); the bodies' damping is the asset's (linear 0.01, the pelvis 0, angular 0; Jolt's 0.05 / 0.05
  before). Also: Unreal's attacker holds its sword during hooks too (begin_f2 equips every agent; its blade touched the
  victim's thigh at tick 101); the lab's attacker only draws it for slashes (Options > Attack > Sword, "auto").
- Next lead: why Unreal's attacker yields more at contact with the same targets (its arm's servo / magnetization during
  its own attack, or how its contact is solved).

## Hit for hit, the lab matches Unreal (November 11, local session)

The "pelvis and hand_l settle slower" and "more steps" of the previous entries were measuring artefacts:
- "Back under 3 cm" on a body whose peak is under 3 cm (the pelvis, 1.6-1.7 cm) only times the peak.
- Unreal's per-hit averages mix 9 neck hits with 4 on the sword hand, 4 foot-on-foot and 1 on hand_l, which barely
  move the head or make the victim step; every lab hook lands on the neck.
Like for like (neck_02 hits; `tools/unreal/hitcompare_curves.py <capture> <lab DUMP> neck_02`), mean deviation in
windows after the hit (frames 0-5 / 5-10 / 10-20 / 20-30 / 30-45 / 45-60, cm, Unreal / lab):

| | 0-5 | 5-10 | 10-20 | 20-30 | 30-45 | 45-60 |
|---|---|---|---|---|---|---|
| head | 16.6 / 16.4 | 14.7 / 12.1 | 4.5 / 6.5 | 2.5 / 3.0 | 1.0 / 1.4 | 0.5 / 0.8 |
| spine_05 | 3.9 / 3.8 | 4.1 / 3.7 | 1.1 / 1.3 | 0.3 / 0.4 | 0.3 / 0.2 | 0.2 / 0.2 |
| pelvis | 0.5 / 0.6 | 1.3 / 1.1 | 0.5 / 0.7 | 0.3 / 0.4 | 0.3 / 0.3 | 0.2 / 0.3 |
| hand_l | 2.5 / 2.9 | 8.1 / 6.3 | 3.6 / 4.1 | 1.3 / 1.9 | 0.9 / 1.1 | 0.6 / 0.7 |
| hand_r | 3.4 / 2.2 | 7.6 / 5.0 | 4.1 / 3.8 | 3.3 / 1.6 | 2.9 / 0.8 | 2.9 / 0.7 |

Steps after a neck hit: Unreal 2.2, lab 2.35; planted slide 4.2 / 4.5 cm (`hitcompare_steps_by_body.py`). The head's
speed after contact (median, neck hits): Unreal 6.4 / 4.6 / 3.7 m/s at +2 / +4 / +6 frames, lab 5.0 / 3.7 / 2.7
(`hitcompare_impact.py`, `tests/impact.cjs`). The attack plays the same: the attacker's NN hand_l speed around contact
is 9.0 / 10.8 / 8.5 / 8.0 / 6.1 m/s in Unreal (frames -4..+4), 10.7 / 10.7 / 8.8 / 8.4 / 6.0 in the lab. The hook's
path past the player's blade before contact matches hook by hook (`tests/prehook.cjs`: on neck hits the hand pulls
away from the blade line, 7 -> 76 cm over the last 8 frames, Unreal 8 -> 72).
Still different:
- The sword hand (hand_r) stays ~3 cm off its pose for a second after a hit in Unreal; the lab's settles under 1 cm.
- The kinds of hits: Unreal's hook sometimes lands on the sword hand (4/18) and, late, the attacker steps on the
  victim's foot (4/18); the lab's always lands on the neck (one hook slid along the blade into the back).
- The attacker's physical hand_l during the swing: 4-10 cm off its NN pose on some frames before contact (Unreal
  under 1.3 cm), so its physical speed is spikier (12-15 m/s vs 11). The player's reaction above is not affected.

## The attacker's arm after the hook: not a difference after all (November 11, local session)

The previous entry flagged the lab attacker's forearm resting on the player's blade after a hook. Measured the same
way on both sides (Unreal: capture_0923; lab: `tests/blade_contact.cjs`, hookL at the head, sword in hand, 1200
frames), it matches:
- Attacker limb segments within 6 cm of the player's blade (guard to tip): forearm 10 frames (Unreal 11), hand
  (+10 cm) 44 (31), thigh 0 (0); under 3 cm 1 / 6 (0 / 5).
- The blade also rests against the attacker's pelvis in Unreal: its pelvis is 14-18 cm from the blade axis (the pelvis
  capsule's touching distance, never closer) on 165 ticks; the lab has 120 frames of pelvis-on-sword contact
  (`tools/unreal/hitcompare_blade_torso.py`).
- The attacker's hand after a hook: Unreal drops to ~77 cm above its feet (~87 cm off the floor) and stays 45-49 cm
  from the victim's pelvis, as the lab's ~85 cm (`hitcompare_attacker_hand.py`).
- The attacker circles the victim in both: the direction from victim to attacker sweeps -93 -> 176 -> -37 deg over the
  run in Unreal, -90 -> 177 -> -6 in the lab; the victim itself does not turn (Unreal pelvis heading -56..-84 all run)
  (`hitcompare_orbit.py`). The long rest on the blade seen in `tests/attacker_jiggle.cjs` was one case, not the norm.
Nothing changed in the lab for this. Still off (previous entry): the pelvis and hand_l settle slower, a few more steps.
Note for probes: the lab rebuilds the sim world at every reset (`sim.fresh()`); read `minilab.sim` each frame, a kept
reference reads freed memory.

## Second handoff: sword at spawn, a new Unreal capture, the blade (November 11, local session)

From `handoff/hit-reaction/HANDOFF2.md`:
- **The Attack tab spawns with the sword in hand** (entering the tab and every reset; `attackSpawnSword` in
  `js/app.js`), as testNN's begin_f2 equips it on every agent. Right Ctrl still puts it away until the next reset. No
  new option. The measure gives the same numbers with and without `SWORD=1`.
- **A new Unreal capture** (09:23, the user's go-ahead; Play started and ended by the script; kept as
  `Saved/Diagnostics/HitCompare20261111/capture_0923.json`, summary and series in `handoff/hit-reaction/*_0923.txt`).
  The capture now records each row's engine frame (to match the editor log's Event Hit prints) and the held sword.
  Python cannot bind the agents' hit delegates in this editor (`add_callable` fails on them), so no per-contact list.
  **Unreal moved since the 06:36 capture**: hand_r now peaks 10.6 cm (was 27.7), steps after a hit 1.8 (was 0.9),
  hand_l 12.3 (8.6), pelvis 1.6, spine_05 9.3, head 28.1, planted slide 4.2. The comparison below uses this one.
- **The blade is not the difference.** A_Sword's collision at equip is `Sword_GL01_Training`: one convex hull,
  -10..76 along its z (x 1.31 grip scale: pommel to tip 113 cm, at most 5 x 6 cm across); its axis in hand_r's frame
  is the lab's BLADE axis within 0.4 deg, tip 0.976 vs 0.96 m. The grip never moves in Unreal (the sword actor sits at
  -7.1, 2.7, -0.1 cm in hand_r's body frame all run). The idle sword pose matches: blade to forearm 88 (lab 93) deg,
  elevation 6 (4) deg, hand 34 (32) cm from the pelvis (`tools/unreal/hitcompare_blade_pose.py`).
- **Where the lab still differs**: after a hook the lab attacker's left forearm and hand drop to ~85 cm and rest on
  the player's blade for 30+ frames, and its thigh presses on it; the next hook can meet the blade 23-29 cm before
  the body (`tests/attacker_jiggle.cjs` SERIES). In Unreal the attacker's forearm comes within 6 cm of the victim's
  blade on only 11 ticks of 1200 (closest 4.2 cm), and on neck hits the hook passes 30-90 cm from it
  (`hitcompare_blade_contact.py`, `hitcompare_blade_hits.py`). So it is the attacker's arm after the hook (handoff
  item 4), not the victim's sword.

hookL at the head, sword in hand, mean per hit (cm); back under 3 cm in frames / ticks:

| | pelvis | spine_05 | head | hand_l | hand_r | steps | slide |
|---|---|---|---|---|---|---|---|
| Unreal 09:23 | 1.6 / 36 | 9.3 / 47 | 28.1 / 52 | 12.3 / 34 | 10.6 / 47 | 1.8 | 4.2 |
| lab now | 1.7 / 53 | 7.5 / 47 | 24.9 / 55 | 10.9 / 49 | 8.6 / 54 | 2.4 | 4.5 |

Hits land on neck_02 in both (lab: every hook; Unreal: mostly, plus some hand_r and, late, foot on foot). Still off:
the pelvis and hand_l settle slower in the lab (53 vs 36, 49 vs 34 frames), slightly more steps, the head peak 3 cm
lower, and the attacker's arm on the blade after a hook.

## Root self balancing (November 11)

The user: "port self balancing". The PoseAgent setup's SetRootSelfBalancing (60 cm/s, input .05, 2 Hz, damping 1, max
30 cm/s, tolerance 1 cm; magic thresholds 10000, never gating) and the hit's SuspendRootSelfBalancing 1 s, as the
game runs them (StandaloneSim `locomotion.cpp` StepLocomotion / IsRootBalanceActive, ProphecyRootPhysicsLibrary
Prepare, ProphecyNNLocomotionManager BuildInput / AdvanceAgentMover):
- `js/mover.js`: `stepLocomotion(..., balance)` / `predictFutureRoots(..., balance)`: while the stick is at most .05 and
  the root at most 60 cm/s, the planar motor is replaced by an implicit spring toward the target (no correction inside
  the 1 cm circle; capped at 30 cm/s); yaw steering unchanged.
- `js/runtime.js` Agent: `balanceCfg` (ROOT_BALANCE) and `balanceTarget(agent)`; `prepareBalance()` once per step
  (gates first, then the feet), the spring in the 8 future roots, and the mover advanced to the encoded root1 (less the
  magic velocity) like the game. Root window smoothing (js/rootinertia.js) gets it too.
- `js/app.js` balanceTarget: the flat feet midpoint, the simulated feet in sim mode, else the NN pose's; none in
  robotics, during a dodge or the 60 ticks after a hit (`HitEvent.balanceSuspended`). Both characters, both tabs (it is
  the agent's setup). The attacker: none during full attacks (half attacks allowed), and the Blueprint's kick exception
  (Set Kick Self Balancing Exception Durations .5 / 1): after kickL / kickR its root is placed under the pelvis, the
  target holds on the pelvis .5 s, then smoothstep back to the feet over 1 s (`js/attack.js` KICK_BALANCE).
Checked: `node tests/rootbalance.mjs` PASS (cap 30 cm/s, settles on the 1 cm edge, within 2 cm at 1.7 s from 50 cm,
stick or speed over the gates = the ordinary motor; a standing NN agent's root reaches a target 20 cm aside to 1.0 cm in
2 s, the future window carries it, pose finite). `node tests/hitevent.mjs` PASS. In the page (hookL, sword drawn, 600
frames) the spring is active 26% of frames (standing between hits); hit measures with / without it: pelvis 1.7 / 1.7,
spine_05 8.0 / 7.9, head 25.6 / 27.2, back under 3 cm (frames) pelvis 38 / 42 (Unreal 39), spine_05 35 / 40 (44), head
56 / 54 (55); steps after a hit 2.4 / 2.5 (Unreal 0.9): the extra stepping is not from balancing. Small on the hit
itself, as expected (suspended for 1 s, hooks every ~1.1 s); its job is the standing root between hits. Not checked:
the Lab tab's idle feel by eye (balancing now runs there too). `tests/parity.mjs` does not run on Windows (a
`C:\C:\` path), unrelated.
After merging the cloud session's 3f53ca9 (self-collision pairs, calf filters, the attacker's feedback; next entry),
same measure, 1200 frames, no page errors: pelvis 1.7, spine_05 7.5, head 24.9, hand_l 10.9, hand_r 8.6 cm; back under
3 cm pelvis 53 (Unreal 39), spine_05 47 (44), head 55 (55), hand_l 49 (45), hand_r 54 (43); steps 2.35; balancing
active 18% of frames.

## Cruise thresholds: Save and Return to save (November 11)

- Options > Lab > Cruise hand-off > Thresholds per group: **Save** stores the current thresholds (`cruiseThSaved`,
  kept across sessions), **Return to save** puts them back (disabled until something is saved); Defaults unchanged.
  Checked in a headless page, including across a reload.

## Robot checkpoint pickers; loco 337639 and Get Up 166990 (November 11)

- Options > Lab, bottom: **Loco checkpoint** and **Get Up checkpoint**. They list the checkpoints trained at the
  robot's current physics rate (Robot physics / Robot in the sim world; a checkpoint runs only at its own rate) and
  are stored per rate (`robotCkpt`). Defaults unchanged: 329638 / pelvismax 161960 at 240 Hz, 361166 / 184130 at 60 Hz.
  Old lab ignores them (original checkpoints). `js/robot.js`: `policyKey` takes the pick, `checkpoints(role, hz)`,
  `ensurePolicy` fetches a lazy checkpoint the first time it is picked (the page doesn't download the new ones unless
  picked); the pick survives resets (`fresh`).
- Added the user's Nov 11 checkpoints (`Checkpoints/loco_getup_20261111_131508`): **loco 337639** and **Get Up
  166990**, both **240 Hz** (sim_freq 240, control 30; same rig, torque caps, 154-input observation and normalization
  as 329638). `tools/export_robot_ckpt.py <folder> loco|getup [label]` writes `data/robot/<role>_<iteration>.bin` and a
  lazy `rig.policies` entry. To use them: Robot physics 240 Hz, then pick them.
- `node tests/robot.mjs` takes `CKPT_GETUP` / `CKPT_LOCO` (rig.policies keys) and `RULE=1` (lying starts with the
  lab's rule: Get Up below 50 cm, loco idle above). Measured (240 Hz):
  - Get Up + loco idle (RULE=1): new pair 6/6 lying starts standing, at 1.2-2.4 s (old 0.8-1.5 s); end heights alike.
  - Get Up alone, held 6 s: the new Get Up stands in 1-2.4 s but does not hold it (falls back down in 5 of 6; its
    training episodes end once up, mean length 25 steps); the old one holds 6/6. In the lab the rule hands over to
    loco above 50 cm, so this only shows when Get Up keeps the slot.
  - Loco 337639: idle, walk, run and turns like 329638 (walk 1.56 vs 1.52 m/s, run 3.09 vs 3.09, no Get Up).
- Checked in a headless page: the pickers list, switch, persist across reload, and the robot runs on the picked pair.

## Second hit-reaction handoff to the laptop (November 11)

- The user hands the rest of the port to the local session: `handoff/hit-reaction/HANDOFF2.md` (what changed since
  its REPLY.md, the blade finding, the sword in the capture, the remaining list and what done means). The user asks
  that the lab's player spawn with the sword in hand for an apple-to-apple comparison, and has set the lab's attack
  to hookL as in testNN.

## The attacker's self-collision mask in its attacks; the hook meets the player's blade (November 11)

- Docs/SwordAttackCollision.md: during every full or half attack, from its start until the first NN Hit output, the
  rig's body-body self-collision is off (every pair), then the configured pairs again. Ported for the attacker
  (`sim.setSelfMask`). Small effect on its hand: physical jitter +10..30 frames after contact 3.2 -> 2.8 (Unreal 5.9);
  around the contact the lab stays about twice Unreal's (8.9 vs 4.1), most of it in the attacker's NN hand already
  (NN jitter 4.1 vs 2.4): the lab's hookL moves faster at the contact than the game's.
- The player's right hand moving less than in Unreal (the laptop's item 1): with the sword drawn and hookL at the
  head (`SWORD=1 BONE=head ATTACK=hookL SERIES=3 node tests/attacker_jiggle.cjs`), some hooks first hit the player's
  blade (the attacker's hand 23-29 cm off its pose before touching a body), the blade is pushed into the player's
  own torso (spine_03..05, clavicle_r), then the hook reaches the clavicle / upper arm; in Unreal those hooks land on
  the sword hand. The capture has no sword, so whether the game's victim holds its blade differently (or its
  collision differs from attack.js BLADE) is open: `tools/unreal/hitcompare_capture.py` now also records the held
  sword's body and actor pose per tick (copied to the laptop's Saved/Diagnostics/HitCompare20261111).
- Checked: `node tests/hitevent.mjs` PASS.

## R / T swapped; the attacker's left hand after an attack (November 11, cloud session; merged with the laptop's work)

- **R** = reset with the same seed, **T** = reset with the next seed (the user's request; Keys list, seed tooltip,
  tests updated).
- "the left hands seem to jiggle after the attack": `tests/attacker_jiggle.cjs` (Attack tab, sim mode, hookL) records
  the attacker's NN pose and simulated pose per frame. Findings, with the Unreal capture measured the same way
  (attacker hand_l, jitter = |second difference| of position, cm per frame^2):
  - The NN pose is smooth after an attack; the jiggle is the simulated hand: at contact it is held back by the player
    (up to 25 cm off its pose, Unreal 29), then catches up with an overshoot and a second bump 14-16 frames after
    contact. Unreal's hand does the same (17.8, 28.8, 16.3, 7.5, 8.0, 6.4, 4.9, 10.9, 13.1 cm off).
  - On its way back the forearm and hand scrape the attacker's own spine / pelvis, and then catch on the player's
    right arm (contact lists in the test's SERIES output).
  - Ported from the Blueprint's setup, for both characters: the disabled self-collision pairs (feet / calves /
    pelvis / opposite thigh; hand_l and lowerarm_l with thigh_l and pelvis), the calves ignoring physics bodies in
    locomotion (their own Jolt object layer; the attacker's calves collide normally during its attacks, as the game's
    original filters), and the physical feedback into the attacker's locomotion NN (the setup's tolerance profile;
    its history restarts at each attack end).
  - Result, lab vs Unreal, hand_l physical jitter: around contact (-10..+10 frames) 8.4 vs 4.1, +10..30 3.2 vs 5.9,
    +30..70 1.6 vs 1.3. The jiggle after the attack is in Unreal too, at least as strong; around the contact itself
    the lab is twice as jerky, its NN hand also moving faster there (NN jitter 4.1 vs 2.4: the lab's hookL is not
    timed like the game's). The tangle with the player's right arm lasts longer in the lab: in Unreal that arm swings
    15-40 cm off its pose after a hit (lab ~10), likely the right arm's anti-jiggle motors (ported in parallel by the
    local session, next entry; these numbers were measured before the merge).
  - The player's hit numbers moved closer too (`tests/hitreaction.cjs`, hookL at the head; Unreal in brackets):
    pelvis peak 1.7 (1.2), spine_05 9.4 (9.6), head 29.9 (26.9), hand_l 12.3 (8.6), hand_r 9.6 (27.7) cm.
  - `tests/sim_determinism.cjs` (seed 54): still identical across R, R and Lab -> Attack -> R.

## Hit parity from the laptop: real Blueprint values, arm anti-jiggle, the sword's own drive (November 11)

Local session on the laptop (the handoff's step 1). The editor was reached read only through its Python remote
execution (no Play, nothing changed). What was found and ported:
- **Blueprint variable defaults** (BP_ProphecyManualPoseAgent CDO; the three testNN instances keep them): `trunk` =
  spine_01..05, **clavicle_r, clavicle_l**, neck_01, neck_02, head, pelvis; `lateral attack list` = hookR, hookL,
  **overR, overL**, slashL, slashR. The lab's guesses lacked the bold ones (`js/hitevent.js`; stored options still equal
  to the old guesses are upgraded at load). `victim debug` is unset on all three agents: the normal tolerance profile.
- **Sword**: SwordMassKg 1.0 on all three (was a 1.2 guess); `begin_f2` equips it simulated on every agent, a Fixed
  Jolt joint to hand_r, as the lab already had.
- **Set Arms Anti Jiggle (right arm)** on both characters (`js/sim.js` ARMS_ANTI_JIGGLE, armApply / armDrive): the
  servo's rewrite for upperarm_r, lowerarm_r and hand_r becomes the target of a world-fixed SixDOF velocity motor
  (3000 N / 500 Nm per axis; gravity compensation on the body directly), as ProphecyJoltArmMotors. A hit removes them
  for 60 ticks (Disable Arms Anti Jiggle 1 s); the attacker's own sword attacks remove its motors from Armed to the end.
- **The held sword's own magnetisation** (ProphecySwordComponent FinishJoltGrip -> SetDriveFollower): each step the
  sword body gets a copy of its hand's servo target shifted by the grip, with the hand's strengths and gravity
  compensation (`swordFollow`). Without it the 1 kg sword hung on the hand: with the motors the standing player's sword
  hand jiggled 30 cm on average (160 peak); with it 0.00 cm (Unreal: 0.0-0.8 cm before the first hit).
- **CalculateRewrite at strength < 1** in Unreal's order: COM velocity blended toward the desired origin velocity, then
  strength x (blended W x COM offset) (the lab used the target W). Same at strength 1.
- **SetJoltPenetrationSlop 0** (tick debugging; shared world setting) on the sim world.
- A strike on the **player's own sword** no longer fires the player's Event Hit (the sword is another actor). With the
  sword holding its pose, the hook often lands on it first.
Not ported (each needs a choice or is bigger): **root self-balancing** (SetRootSelfBalancing 60 cm/s, 0.05, 2 Hz,
damping 1, max 30 cm/s, tolerance 1 cm; suspended 1 s by the hit): the victim's root is sprung to its physical feet
midpoint when it stands; the root velocity limits; the pelvis bounds (tied to the magic cube).
Checked: `node tests/hitevent.mjs` PASS (3 motors, removed for 60 ticks, back at 0.97 s); `node tests/sim.mjs`
unchanged except "walk then run" running into the bar (max 44 -> 62 cm: a force-limited motor yields where a velocity
write never does); free walk / run p50 0.35 cm as before.

Measured on the merge with the two commits above (`tests/hitreaction.cjs`, ATTACK=hookL BONE=head, SWORD=1 as the
testNN victim holds its sword, 1200 frames, 17 hits; Unreal: the Nov 11 capture, 18 hits):

| per hit (mean) | pelvis | spine_05 | head | hand_l | hand_r | head back < 3 cm | hits land on |
|---|---|---|---|---|---|---|---|
| Unreal | 1.2 | 9.6 | 26.9 | 8.6 | 27.7 | 54.7 ticks | neck_02, hand_r, later feet |
| lab before (handoff) | 9.2 | 11.6 | 28.8 | 20.6 | 14.3 | 49.5 frames | neck_01, later lowerarm on spine_05 |
| lab now, sword drawn | 1.7 | 7.9 | 27.2 | 11.5 | 11.2 | 54.4 frames | neck_02 every hit |
| lab now, no sword | 1.8 | 8.3 | 27.0 | 11.6 | 8.9 | 55.9 frames | neck_02 every hit |

Back under 3 cm (frames): pelvis 42 (Unreal 39), spine_05 40 (44), hand_l 41 (45), hand_r 45 (43); pelvis rebounds 0
(0). Attacker-player pelvis distance at each hit 41-70 cm (Unreal 45-64; before: down to 31). First clean neck hit,
head / spine_05 (cm) at frames 1 4 7 10 13 16 19 22 after contact: lab 12 19 9 8 5 4 5 3 / 2 6 2 2 0 1 1 0, second
hit 13 34 17 12 9 6 6 4 / 2 10 5 3 2 1 1 0; Unreal 14 39 29 9 6 4 4 4 / 2 10 9 5 2 1 1 0 and 11 29 17 10 6 3 4 4 /
2 7 3 2 2 1 1 0. Feet 0.75 s after a hit: planted slide 4.1 cm (Unreal 3.0), steps 2.5 (Unreal 0.9).
Still different: **hand_r moves less** (11 vs 28 cm; in Unreal the hook also lands on the victim's sword hand), the
lab **steps more often**, and the head's second swing (7 frames) is smaller than Unreal's on the first hit.

## Attack tab: the hidden bar no longer sweeps the player in sim mode; sim resets clean (November 11)

STC 7 (seed 54, Attack tab, sim mode): standing still, the simulated pelvis and right thigh sat 13-15 cm sideways off
their targets from step 1 on (feet and head on target): a "warped" pose. Cause: the Attack tab hides the Lab tab's
bar, but its dynamic body stayed in the sim world and, at some seeds' start angles, through the player's hips (the
robot's world already moved its bar away in the Attack tab). Now `sim.setBarActive(!attackMode)` takes it out of the
world (and back for the Lab tab). Also a reset now clears the last world's simulated pose and target (`lastSim`,
`simTarget`, the attacker's, the hit grace): the first NN step after a reset could otherwise feed the old world's
deviation into the physical feedback. `tests/sim_determinism.cjs` (Attack tab, sim mode, 150 steps, every recorded
frame: NN root, simulated pelvis / hands / head, the simulated attacker): T vs T and T vs Lab -> Attack -> T identical
before and after; seed 54, the pelvis's mean distance to its target 13.84 cm before, 0.19 cm now.

## The hit's push goes through the NN's root window: the player steps instead of sliding (November 11)

The user: "the character just slides on the floor in unreal it nicely steps the lower NN". The lab moved the root by
Root Magic Velocity 3 after the NN step, behind its back: the NN's state was carried along with the root and the feet
slid. The game (ProphecyNNLocomotionManager, BuildInput and AdvanceAgentMover) adds the magic velocity into **every
future root of the NN's input window** (velocity x horizon, after the mover's prediction and smoothing), so the root
the next state is rebased by includes it, and adds the displacement once to the mover's position (not its momentum).
Ported: `js/hitevent.js` step() now only runs the velocity's schedule and hands it to the agent (`agent.magic`);
`js/runtime.js` buildInput / step use it as the game does (yaw term too, unused by the hit). Measured
(`tests/hitreaction.cjs`, hookL at the head, 0.75 s after each hit, the NN pose's feet: travel while within 0.5 cm of
the lowest height / lifts over 1.5 cm): planted slide 26.6 -> 3.5 cm (Unreal capture: 3.0 cm), steps 1.7 -> 2.8 per
hit (Unreal 0.9: the lab steps more often, small lifts). The same measure is in `tools/unreal/hitcompare_summary.py`.

## Handoff for a local agent (November 11)

The user asked for a full handoff so an agent on the laptop (Unreal access) can finish the hit-reaction parity:
`handoff/hit-reaction/README.md` (the user's words, rules, state by commit, file map, the Unreal facts from the
Blueprint dump, the measures, what's left in order), with the Nov 11 capture's numbers next to it and the Blueprint
dump readers in `tools/unreal/bp/`.

## Hit reaction side by side with Unreal: the attacker is physical (November 11)

Unreal capture (the user's testNN setup: the attacker repeats hookL on the player; `tools/unreal/hitcompare_capture.py`
run in the editor, 1200 game ticks, `tools/unreal/hitcompare_summary.py` / `hitcompare_series.py`) against the lab
(`tests/hitreaction.cjs`, ATTACK=hookL BONE=head). The capture showed what the lab got wrong: **the game's attacker
is a simulated character too**. At contact its hand_l drops from 10.8 to 4.4 m/s and ends 18-29 cm off its NN pose:
the blow gives way. The lab's strikes were kinematic capsules (infinite mass) that kept their speed through the head.
Now in sim mode the attacker is a second physical character in the same Jolt world (`js/sim.js` Foe: the same rig,
group 1, servo at strength 1 in the global mode toward the attacker's pose drawn that frame, joint damping 0 in its
attacks and 100 otherwise, its sword a capsule welded to hand_r, 1.2 kg as a guess). Event Hit now comes from Jolt's
own contacts between the two characters (contact callbacks, every pair every step, with the relative point velocity
before the solve = Get Hit Impact Speed's, which drives the root push). The attacker is drawn and recorded as
simulated. The player's drawn sword is welded to its hand_r the same way.

Clean hookL hits on the neck (cm from the physical body to its target; Unreal ticks 114 / 198 vs lab frames 103 / 181):

| frames after contact | 1 | 4 | 7 | 10 | 13 | 16 | 19 | 22 |
|---|---|---|---|---|---|---|---|---|
| Unreal head | 14 / 11 | 39 / 29 | 29 / 17 | 9 / 10 | 6 / 6 | 4 / 3 | 4 / 4 | 4 / 4 |
| Lab head (before: kinematic strikes) | 18 | 46 | 23 | 16 | 14 | 12 | 8 | 6 |
| Lab head (now) | 12 / 13 | 17 / 32 | 9 / 17 | 9 / 9 | 7 / 8 | 7 / 7 | 6 / 6 | 3 / 4 |
| Unreal spine_05 | 2 / 2 | 10 / 7 | 9 / 3 | 5 / 2 | 2 / 2 | 1 / 1 | 1 / 1 | 0 / 0 |
| Lab spine_05 (now) | 2 / 1 | 6 / 9 | 2 / 6 | 3 / 4 | 1 / 2 | 2 / 2 | 1 / 1 | 0 / 0 |

Peaks per clean neck hit: Unreal pelvis 1.5-2.0, spine_05 7-10, head 28-39, hand_l 10-11; lab pelvis 2.7, spine_05
8-9, head 25-32, hand_l 14-15. Both push the pelvis about 25 cm. Still different: the player's right hand moves much
more in Unreal (15-40 cm; there the right arm has the anti-jiggle motors and its sword), the lab's head settles the last
few cm a little slower (6-7 cm vs 3-4 at 16-19 frames), and later lab hits land lower (lowerarm on spine_05) as the
two get closer, where Unreal's stay on the neck / hand.

## Hit reaction: joint damping and physical feedback (November 11)

The user: the hit agent still does not look like Unreal ("chewing gum", a limb stuck). The Blueprint's setup chain
(tick debugging, Nov 11 dump) has two things the lab's sim mode lacked:
- **Set Jolt Joint Locomotion Damping 100** on the inbound joints of spine_01..05, neck_01, neck_02, head (the arm
  damping nodes in the graph are not connected). Ported in `js/sim.js` (JOINT_DAMPING, setJointDamping) as the plugin
  does it (ProphecyJolt SetJointDamping): the three rotation motors PositionAndVelocity, MassNormalizedStiffnessAnd
  Damping, stiffness 0, damping 100, target angular velocity 0.
- **Physical feedback into the NN** (Set Physical Feedback Tolerance: below pelvis 20 cm / 30 deg, below each thigh
  7 / 20, below spine_01 10 / 30, below each upper arm 5 / 35; the hit sets spine_01 and below and the pelvis to 0 / 0
  and blends all back with the magnetization). Ported in `js/runtime.js` Agent.physicalFeedback (CommitPhysicalSample
  Serial with the lower target alignment): before each NN step in sim mode, the simulated body's deviation from the pose
  it was driven to is added to the recurrent state, each bone's deviation shortened by its tolerance; a changed state
  replaces the history (previous = the last physical sample). In both tabs, as the game does.
Measured (`tests/hitreaction.cjs`, Attack tab, sim mode, defense off, 1200 frames, 14 hits; deviation of the simulated
body from its target after the first contact): head peak 41.2 -> 29.1 cm, back under 3 cm after 64 -> 48 frames;
spine_05 30.6 -> 26.5 cm, 48 -> 32 frames; pelvis rebounds 1.6 -> 1.0. Waiting on an Unreal capture of the same
setup (Saved/Diagnostics/HitCompare20261111/capture.py, read only) for the side-by-side numbers.

## Attack tab kept across reloads (November 11)

The open tab (Lab / Attack) is stored and reopened at load, so a reload or a republish of the page comes back to the
Attack tab with its own sim mode. Checked headless: Attack + Tab, reload -> Attack, sim on; Lab, reload -> Lab.

## Event Hit: the 3 ticks after an attack (November 11)

The Blueprint's gate also takes the previous attack's bones while GetTicksSinceLastAttack < 3. Ported: for 3 frames
after an attack ends, its strikes (the attacker's pose as drawn, the same striker capsules) still make contacts, as that
attack (the torso values, a head twist; no second push or stun). Headless Attack tab, sim mode, 900 frames: 7 of 20
attacks had 1 to 5 contacts in those frames (jabs, hooks, overs, a kick), slashes none.

## The Event Hit as wired again in Unreal (November 11)

The user reconnected the Blueprint's Event Hit (it was disconnected when it was first ported on Nov 9). The new graph
dump (`Prophecy.Sword.AuditCollisionGraph`, Saved/Diagnostics/SwordThigh/BlueprintGraph.txt) differs from Nov 5 only in
that wiring: Event Hit -> not possessed, not dead, Other not static / not self / not its own sword -> "MyComp is the
magic cube" branch (the root pushed through Root Magic Velocity 2 by the magic cube's own contacts: **not ported**, the
user asked to leave it out) -> otherwise the hit chain already ported. What changed in the lab (`js/hitevent.js`
`contact`, `js/app.js` `hitEventFrame`, `js/attack.js` `strikeContacts`):
- Event Hit fires for every touching pair every physics tick, so the lab now tests every frame (60 Hz) in sim mode,
  the attacker's strikes as drawn that frame against the simulated player's colliders, one call per touching pair
  (was: once per attack, on the 30 Hz attack step).
- Once per attack (Attack Counter): the root push (Root Magic Velocity 3, add to current, 4 m/s max, .03 s, 6 ticks,
  braking 18 m/s^2) and the .5 s stun, as before.
- Every contact on a trunk body: the torso magnetization values and their blend back (restarted by each contact), and
  on a lateral attack touching the head the head twist again (up to 1500 deg/s per contact tick: they add up, as the
  Unreal log of Nov 11 shows "head twisted 1500" on consecutive ticks).
- The attacking body's velocity is its strike capsule's centre over the frame (Unreal: the body's own velocity).
Checked: `node tests/hitevent.mjs` (two contacts twist twice, one push / stun); headless Attack tab, sim mode, defense
off, 900 frames: 20 attacks, 1 to 24 contacts each (trunk contacts 0 to 17), one push per attack, no robotics, no page
errors. No head contact by a lateral attack happened in that run, so the twist is only checked by the node test.

## Sim mode per tab (November 11)

Sim mode is remembered per tab: Tab stores it for the tab it is pressed in (Lab `simOn`, Attack `simOnAttack`, which
starts from the Lab's value), and switching tabs or reloading puts that tab's choice back. So sim mode on in the
Attack tab stays on after a visit to the Lab tab, even when robotics there turned it off. Checked headless: Attack Tab
on -> Lab (off) -> Space (robot) -> Attack: on; Lab: off; reload then Attack: on.

## Attack tab: no robotics on hits for now; sim mode kept (November 11)

Options > Lab, bottom, **Hits switch to robotics** (default off): with it off a strike on the player no longer starts
the robot (sim mode off: the hit is only logged; sim mode on: the hit event, as before). Sim mode is kept across
sessions: Tab stores it, the page turns it back on once the physics is loaded (robotics switching it off is not
stored). Checked headless in the Attack tab: sim mode off, 6 hits and no robot tick; sim mode on, hit events
(sword -> hand_l 11.5 m/s, push 4.0 m/s; sword -> spine_05 13.9 m/s, trunk; ...) and no robot tick; after a reload
sim mode is on.

## Merged in
- 2026-11-08: `main` at 23e6d88 (top-bar reset every N frames, camera follows the root, workflow updates). One
  conflict in `js/app.js` (reset functions, stored frame, automation): both sides kept, the cylinder also resets.
- 2026-11-08 (main keeper): `main` at 72d208f (Send to Claude saves numbered snapshots with no note field; workflow:
  main keeper, pull before every push). No conflicts; `tests/cylinder.mjs` unchanged, page loads headless with no
  errors.
- 2026-11-08 (main keeper): `main` at 19ebf0a (Send to Claude answers at once and stores the clip gzip+base64, ~12×
  smaller; `replay_clip.mjs` reads both forms). No conflicts; send checked headless (clip with `cyl` fields decodes).
- 2026-11-08 (main keeper): `main` at 7c7b609 (`*` cycles the display: Colliders, UEFN mannequin, Boss). Clean merge.
  `*` checked headless (live, numpad, replay).
- 2026-11-08 (main keeper): `main` at 31efaff (trim handles move independently: setting one pins the other, neither
  passes the other; GW: STC = Send to Claude). No conflicts; handles checked headless (drag end, drag start, end past
  start, touching handles).
- 2026-11-08 (main keeper): `main` at 733fe80 (GW: new options are appended at the bottom of the Options panel, in
  the order asked). Docs only; no conflicts.
- 2026-11-08 (main keeper): `main` at 3fa4100 (B throws a 20 kg cube from the camera at the middle torso, a Jolt body
  in the sim world). Conflicts in `js/app.js` (clipData shown, storeFrame, replay and live drawing, automation) and
  the key list: both kept; storeFrame takes the cubes after the robot state; B while the robot drives says the cube
  only hits the sim character (the robot's Jolt world has no cubes). Checked headless: standing torso pushed 1.1 cm,
  running 6.0 cm.
- 2026-11-08 (main keeper): `main` at 1c6e6f0 (B only sends the cube: no sim mode switch, it flies with sim mode off
  too; reactions are each lab's). Conflicts in `js/app.js` (reset, the throw) and the key list: both kept; the 'not
  the robot' block is gone (the base only sends the cube). The bar now sweeps in the free physics step too
  (`stepFree`, `setCylinder` before it), so free cubes meet it where it is drawn. Checked headless: sim off, sim on
  (0.9 cm), R, replay, B while the robot drives.
- 2026-11-09 (main keeper): `main` at db5d942 (tools/jolt-pair-substeps: pair substeps with sleeping, ready but not
  triggered; nothing in the pages changed). No conflicts.
- 2026-11-09 (main keeper): `main` at 8403fbb (replay camera = the live camera: each frame stores the focus the live
  camera had, replay and rewind show it; C toggles free cam, right-drag pans). Conflicts in `js/app.js` (storeFrame,
  the catch-up frame, the replay and live tails, window.minilab) and the key list: robot drawing kept, `storeFrame`
  takes `foc` as 8th argument, the replay calls `replayCamera`. Checked headless: rewind follows (camera = recorded
  focus), free cam stays in rewind and live, right-drag pans.
- 2026-11-09 (main keeper): `main` at 330a430 (GW: ephemeral lab "<name>" = a temporary top-left tab spawning its own
  scene and setup, removed once the feature is done). Clean merge; only GENERAL_WORKFLOW.md changed, the page needs no
  republish.
- 2026-11-09 (main keeper): `main` at 6f3c9d4 (GW: randomness = a seeded stream restarted on reset, the same values
  every reset unless told otherwise). Clean merge; only GENERAL_WORKFLOW.md changed, the page needs no republish.
- 2026-11-09 (main keeper): `main` at d3d0b43 (GW: TDD = toggleable dropdown). Clean merge; only GENERAL_WORKFLOW.md
  changed, the page needs no republish.
- 2026-11-09 (main keeper): `main` at 8ba4748 (GW: ephemeral lab tabs go on the 3D viewport's top left corner, drawn
  over the view, never in the top bar). Clean merge; only GENERAL_WORKFLOW.md changed, the page needs no republish.
- 2026-11-09 (main keeper): `main` at 3d5b2e4 (GW: EL = ephemeral lab). Clean merge; only GENERAL_WORKFLOW.md changed,
  the page needs no republish.
- 2026-11-10 (main keeper): `main` at 88dc32c (GW: options asked for in an EL stay in that EL, shown only while it is
  open, never added to main or the other labs). Clean merge; only GENERAL_WORKFLOW.md changed, the page needs no
  republish.
- 2026-11-10 (main keeper): `main` at 3964af5 (Options > NN root: Draw the root, a dot + facing arrow; Whole window
  (rainbow), the 10 roots the lower NN's input saw, previous / current / 8 future, red to violet; `Agent.pubWin` /
  `prevPubWin` in snapshots). Conflicts in the options (NN root after the Attack section, before Keys), `opt`, the
  replay and live tails (not drawn while the robot drives), window.minilab, `runtime.js` snapshot / restore (with
  `shown`). Checked headless: as on main, and hidden while the robot drives, back with the NN.
- 2026-11-10 (main keeper): `main` at 5c5639d (replay: A / E place the clip start / end, ! sends to Claude; typing in
  any text / number field never triggers a shortcut). Conflicts in the key list / titles (A / E / ! added) and the
  field guard (main's covers the number fields and the Attack tab's text fields). Checked headless: A / E / ! in
  replay.
- 2026-11-10 (main keeper, from this session): `main` at bbcb605 (frame-locked time, GW: one frame = 1/60 s of game
  time, 60 fps cap, no catch-up; every moving body Discrete). Conflict in `js/sim.js` (the header: both kept). The
  robotics-specific frame-locked work follows in its own commits (robot physics per frame, the bar as a heavy
  dynamic body).
- 2026-11-11 (main keeper, from this session): `main` at 36209e9 (Options panel: Main and Lab tabs). Conflict in
  `index.html` (the panel): rebuilt as the tabs, Main = main's sections (Display, Simulation, Character, NN root,
  Keys with every key), Lab = this lab's sections in their order (Cylinder ... Attack), then the two options that had
  gone under main's NN root (Robot → NN root from animations, Robot physics). Checked headless: both tabs, no errors.
- 2026-11-11 (main keeper): `main` at aba3f8a (the game's Jolt for every lab, from lab/robotics: Prophecy's patched
  5.6.0, double precision, deterministic, loaded only through `js/jolt.js`; sim mode at 240 Hz, Options > Main >
  Physics rate for 60 Hz; `server.py` serves `.mjs` as JavaScript; GW: the decisions of Nov 11). This branch's engine
  work, now on main. Conflicts: `js/sim.js` and `opt` / `createSim` in `js/app.js` kept as this branch has them (its
  own rate, `opt.robotHz`, already 240 Hz); `js/jolt.js` takes main's header (same code). Main's Options > Main >
  Physics rate select drives this branch's `robotHz` (the two selects stay in step). Checked headless: Jolt from
  `vendor/jolt.mjs`, sim ready, the selects in step both ways, no errors.
- 2026-11-12 (main keeper): `main` at 1e6f02c (free cam: Z Q S D move the camera, Space / Shift lift / lower it, the
  character gets no keys; replay: ⟳ Loop toggle, on by default; the clip handles grab within 16 px and 10 px above /
  below the track). Conflicts in the key list, `opt` (`loop` added) and the frame clock (the Old lab's real clock
  kept). In free cam Space lifts the camera instead of switching to the robot; the robot's steering reads `stick()`,
  so it gets no keys either. Checked headless as on physics.
- 2026-11-12 (main keeper): `main` at e7526a9 (pause / resume: the ❚❚ button at the top bar's far left and P; live
  time stops, the camera and drawing go on). Conflicts in the key list, the frame clock (the robotics `keylogFrame`
  line kept) and the frame body (`livePose`, the stretch return, both ankle leeways and the robot's frame substeps are
  frozen too). Checked headless as on physics; Z walks after resuming.
- 2026-11-12 (main keeper): `main` at 4c69c47 (speed = the fps cap: 60 / 30 / 15 / 6 fps, every frame still 1/60 s of
  game time, the free cam in real time; the HUD's frame counter since the last reset, right of the fps). Conflicts in
  the speed select, `reset()`, `storeFrame` (the attacker and robot fields kept), the frame clock and the frame body.
  The keys' own frame counter (`liveFrame`, keylog) is the HUD's counter, and it now stops while paused (a pause no
  longer shifts recorded keys). The robot's frame substeps and drawn-velocity dt: 1/60 s per frame. Old lab real
  clock: no cap, the speed scales its measured time as before. Checked headless as on physics.
- 2026-11-12 (main keeper): `main` at 31516cb (right-drag pans the follow camera and the offset stays; C starts the
  free cam from the current view; back to following clears the pan). Conflict in the key list only. Checked headless
  as on physics (the camera's own drift at the start comes from the bar pushing the robot, not from the pan).
- 2026-11-12 (main keeper): `main` at df3b13e (the viewport's top left shows the frame counter alone; the fps at the
  top bar's right end). Conflicts in the CSS (the viewport tabs and the HUD's `top:90px` kept) and the bar (the seed
  and Play keys kept, the fps after them at the right end). Checked headless as on physics.
- 2026-11-12 (main keeper): `main` at 3397d24 (in medias res: the loop's start – end in the top bar, a reached start
  frame loops from the whole lab's state there, js/medias.js, kept across reloads; Play keys in main; the frame number
  alone, bigger and white; speed in fps only; compact frame entries). Conflicts resolved keeping this branch's key log
  (seed, Backspace, Numpad 0, Space hold); main's additions to it: keylogStore, keyplayFrom, the replayed keys held in
  live only. One Play keys handler (this branch's, now restarting the loop from its start frame when there is one).
  The periodic reset moved from the steps to the frame's end (loopEnd); the bar's sim.js cubes take chosen IDs (Old
  lab's LinearCast kept). The base part restores the player's opts (playerOpts). Checked headless: the NN agent loops
  bit for bit, the Jolt world does not: this branch's state is not registered yet (the bar's angle, the robot and its
  world, the attacker, hit events, the seeded stream, the fresh worlds at reset). Register them with medias.part
  (GENERAL_WORKFLOW.md, In medias res).
- 2026-11-12 (main keeper): `main` at 576a65f (the free cam is the viewer's: resets, loops and replayed keys never
  move it or switch it off; it flies with the physical keys during a replay; the replayed run steers with its recorded
  camera). Conflicts in keylogKey (C passes to the viewer during a replay; Backspace kept) and the cube launch
  (cubeLaunch now starts from launchFrom: the replayed run's camera when the viewer flies the free cam); the key log's
  reset no longer switches the free cam. Checked headless: R and the loop leave the free cam where it is.

## Log
- 2026-11-13: Fast checks (the user: no more 50-minute checks). `?norender` (app.js): the view is not drawn and the game
  loop runs on a message channel instead of animation frames (headless Chrome paced them to ~18 a second in software);
  the fps cap sleeps on a timer. Tests add ?norender, Chrome's frame cap and vsync off, speed x64, load on
  domcontentloaded: a loop case 35 s instead of ~3 min. Matrix: 2 workers (a page peaks ~1 GB; 4 at once filled the
  16 GB laptop and it had to be restarted), each case waiting for 2.5 GB free, test servers with a deep accept queue
  (the lab's server.py refused connections under parallel loads): 19 cases in 4 min (was ~50); settings and old-kept
  tests ~3 min side by side. Rule: a change gets the cases it touches; the whole matrix before a publish. Found on the
  way: with the Profile off a restore left the attacker's motor marker unset (settingsNow now re-applies the attacker).
- 2026-11-13: The Profile's Always now acts on the attacker too (a game's characters share it), Profile on only:
  magnetisation (position / rotation) and mode per body (sim.js foeServo, the player's servo per body), joint damping
  (still 0 during its attacks: setFoeDamping / foeDampApply), joint limits, anti-jiggle motors and their force (Misc;
  its attack holds / gates first), feedback tolerances (foeTolerance). Not the Hit tab (the attacker's own hits are
  not modelled). Profile off: the Unreal setup's attacker, unchanged (its old servo path kept as it was). Checked: at
  the Profile's defaults the old and new code give the same run to the bit (player and attacker, 400 frames, hits
  alike); Always + Hit magnetisation 0: the attacker goes limp from frame 7 (old code: only from frame 31, through
  contacts); Always damping 200: attacker joints 0 during its attacks, 200 otherwise. The cached Always arrays
  (foeA, foeTolA) are settings: left out of in medias res (a restore takes the page's).
- 2026-11-13 (main keeper): Play keys no longer hold the follow cam to the recorded camera (it could not be turned
  during a loop); the replayed keys still read the recorded camera (runYaw / runFree). main 7aeb78f, robotics too.
- 2026-11-13: Replay must not change the game's physics (it will not ship). Measured: v102's live self-restore (after
  each kept frame: robot.reapply, then the world reloaded from its own bytes) changed the robot during a hand-off
  (Space at 75 / 85: 0.1 mm the frame after, 1.5 m a second later; player / attacker untouched); the bytes reload
  alone and the springs alone changed nothing; restoreLimits then the blend's limits did (Prophecy's Jolt resets a
  six-axis joint's solver blocks when an axis turns locked / limited: the joint's state depends on the history of its
  limit calls, which Jolt's state does not hold). Removed: saving now only reads (app.js simSave); a run with in
  medias res saving every frame and one with it off (__noKeep) are identical to the bit over 400 frames (Attack with
  hits; Lab, robot hand-off at 75, at 85 then dead at 200). The restore keeps the canonical reapply, so every loop pass
  and reload repeats exactly; during a hand-off's limit blend the first live pass can part from the loops from F + 1
  (tests: SOFTFIRST=1 reports it as a note for the robot cases). Other replay work that touches live behaviour: the
  attacker-player contacts sorted per step (hit events in a fixed order; keep it in the game), chosen body IDs (Jolt's
  body order; the game has its own), settings edits applied in place (only when editing).
- 2026-11-13: v102 on the published page: a black view (no frame counter). v103 shows any error in a red box over
  the view and a frame that throws no longer stops the loop (index.html __showErr; app.js frame wraps frameBody;
  resumeKept drops a kept frame it cannot restore). It showed `hitEv.step is not a function` (and `B.ret.at`): after
  a reload, a class instance the page had not made yet (the hit-event tracker: made at the first hit) came back as
  plain data, since js/capture.js only knew the classes it had saved in this page. Now every module whose instances
  are kept calls registerClasses (attack, cylinder, dodge, fkreturn, hitevent, limbrange, parry, robot, robotview,
  rootinertia, runtime, sim, startinertia, tempering, upperinertia: 20 classes, the ones found in kept frames of the
  Attack tab with hits, dodge, and the Lab with the robot, cube and dead); an unregistered class fails loudly. New
  cases a_afterhits (Attack 200-320: a kept frame after hits; the old code fails it with that same error) and
  a_seed76 (the user's seed, 81-200). Page v104.
- 2026-11-13: Tabbing out and back in to the published page replayed from frame 0: the kept start frame was only in
  IndexedDB, which the embedded page does not keep across that reload (localStorage it keeps). js/medias.js keeps it
  in both (localStorage: lossless JSON, typed arrays base64, undefined / NaN / -0; the newer copy wins); a note if
  neither store works. And a loop from an odd start frame (81: mid NN tick) drifted from F+1: the base part dropped
  lastSim (the last physics pose, the next tick's physical feedback); lastSim and simTarget are kept now (format
  'robotics 2026-11-13b': an older kept frame is played to once). Matrix now 15 cases (+ Attack F 81, Lab robot on
  at F 101, Lab cube at F 81); IDBGONE=1 (IndexedDB emptied at reload) Attack 81-260 PASS. Page v101.
  Then the robot on at F 100 / 101 drifted from F + 1 for some Space frames (75, 85: during its hand-off): JS state,
  Jolt bytes and every setting Jolt does not keep identical at F (diag dumps: masses, damping, layers, groups, motor
  settings, limits), the next step not. Bisected (a full restore of F at F in the run, then each step of it): the
  robot's reapply (its joints' limits and springs set again, same values) is what makes the run go as the loop:
  Jolt's six-axis joints keep hidden state from the calls that configured them. Now the live world goes on as a loop
  from each frame would (app.js simSave: robot.reapply, then the world reloaded from its own saved bytes; ~1 ms a
  frame headless). Jolt's body pair cache stays on (it was not the cause: turning it off only moved which frames
  failed).
- 2026-11-13: The loop on the published page: the victim went back to F, the attacker did not. The start frame kept
  across reloads had been kept by an older version (no robotics part: the attacker's state); restore skips a missing
  part and the sim part takes an old frame as the world only, so every pass put the victim and the world back and left
  the attacker where the last pass ended. Now medias.version ('robotics 2026-11-13') stamps kept frames and
  medias.fits drops an unfit one with a note: the run plays to F once, then loops, F kept anew.
  tests/medias_oldkept.cjs PASS (old kept frame planted, reload, loop passes match the run from the reset, the next
  reload starts at F); medias_loop a_defaults / l_roboton PASS. Send to Claude now also carries the stored options,
  the loop (start, end, keys, the kept start frame) and a frame-by-frame log of the last three passes. Page v100.
- 2026-11-12: In medias res, settings: reverting an edit (a row's arrow, the popup's Reset) gave the value back but not
  the behaviour (the anti-jiggle motors' force was compared with a stale kept copy and not set again). Now the
  page's settings are applied after every restore (settingsNow / settingsMotors) and the motors' force / torque is set
  in place (motorLimits, the motors are no longer remade). Also: a motor's making kept in the constraint list, not on
  Jolt's wrapper (a reload restored stale ones: sim off, hits to robotics); the kept frame copied before a restore and
  before IndexedDB stores it; a frame kept before a model loaded keeps the loaded one (boneMap null at toggleRobot).
  tests/medias_settings.cjs (edit, check the loop changes, revert, check it is the original byte for byte) PASS;
  medias_loop.cjs matrix (Attack: defaults, dodge, walk back + half attacks, run back, sword for slashes only, Profile
  off, sim off + hits to robotics, 60 Hz; Lab: bar + robot, robot in control at F, robot dead, thrown cube): see
  Tests. medias_loop.cjs is fail-fast now: a page hook hashes every kept frame as it is stored, each is compared as it
  arrives and the first that differs stops the test with the fields that differ (a case is ~2-3 min, uncapped, small
  viewport); it resets once every model is loaded (as a user runs it). Found with it: the contact order above, the
  late loads above.
- 2026-11-12: In medias res for the robotics lab (see State now): structure rebuild, chosen IDs, constraint order,
  settings put back, generic capture; the Attack tab and the Lab tab with the robot loop exactly, also after a reload.
  Main (as main keeper, asked): a reload starts at the kept frame (no replay from 0), js/capture.js, GW notes, merged
  into every lab (loop test PASS in physics, sitting, swim, throw, village; pages physics v79, sitting v47, village
  v29 republished). Node regressions identical except replay_unreal 240 Hz (the attacker's chosen IDs reorder Jolt's
  bodies: 0.1-0.2 cm). Sword vs hand: tests/hand_vs_sword.cjs (variants by globals __bladeFollow, __limbInertia,
  __bladeKg), first results in the closing notes; nothing changed by default.
- 2026-11-12: Profile: the body view symmetric and its colliders apart (no overlap, min gap 0.9 cm, left / right exact
  mirrors); limb edits always mirrored left / right. profile_panel.cjs PASS.
- 2026-11-12: Profile panel (top bar): see State now. Tests: profile_panel.cjs PASS, reaction_tab.cjs PASS (Profile off);
  node regressions bit-identical with it off (hitevent, sim, joint_limits_unreal, rootbalance, rootbounds, replay 240/60).
- 2026-11-12: The attacker's sword in its attacks: the game's native attack-phase rule (ProphecySwordAttackCollision,
  Docs/SwordAttackCollision.md; testNN keeps the defaults, its Set Sword Collision Enabled false node is not wired) was
  not ported. Now (app.js swordGateStep, sim.js setBladeGate, object layer 3 = meets nothing): a gap attack (> 2 ticks
  since the last ended: always with the lab's waits) has no sword collision until the first NN Hit; right punches none
  from Armed to the end; short gaps: slash / pike skip only their owner until Armed, other melee nothing until Hit; 4
  ticks cooldown after an armed slash. 900 frames: hookR attack-time contacts sword / own body 65 -> 0, sword / player
  -> 0; slashR own body 179 -> 0, the player still hit after Hit. Between attacks the sword still rests on its own
  thigh and can touch the player (no gate then, as in the game). __noSwordGate: tests.
- 2026-11-12: Lab options, bottom: Attack start: Start distance (moved there, 1-12 m) and First attack after (s, default
  0.5 = the old hard-coded wait; the attacker stands still that long after a reset, then picks its first attack). Both
  restart the fight. Checked: 3 s / 8 m waits ~3 s then hunts; defaults unchanged.
- 2026-11-12: Reaction tab: Save / Reset at the top (Reset = back to the last save), a ↶ arrow per entry (per tolerance
  row) reverts it to the save; double-click and the intro paragraph removed; Game defaults renamed Game values (unsaved
  until Save). reaction_tab.cjs passes.
- 2026-11-12: Reaction audit against the Blueprint (Nov 11 dump, exec-reachability of tick debugging and the Event
  Hit chain): everything live is in the tab. Added: strikes count 3 ticks after the attack (the gate's grace), Physical
  feedback on / off. Fixed: damping is Set Jolt Joint Locomotion Damping. Dead in the game, so left out: per-arm
  magnetization and arm damping, Set Magnetization Mode .25, spine 0/0 chain, hand joint limits. Left out on purpose:
  the physics asset (masses, shapes, frictionless material, body damping), world settings (rate, servo, slop), the
  attack side (sword 1 kg, strike bodies, defense), Slash Sword No Reaction (off in the game, not ported).
- 2026-11-12: Reaction: the hit's feedback tolerances (spine_01 & up, pelvis alone; 0 cm / 0 deg) editable too, and the
  tolerance rows explained (each covers the bone and below, later rows override). Defaults identical (hitevent, replays).
- 2026-11-12: Options > Reaction: the hit reaction's 42 settings in one tab (js/reaction.js), live, stored, game
  defaults. At the defaults everything is bit-identical to before (hitevent, sim, rootbounds, rootbalance,
  joint_limits_unreal, replay_unreal at 240 and 60 Hz); a stiff no-push setting cuts the pelvis peak 9 -> 2.5 cm and
  the NN push 28 -> 0.8 cm (hitreaction.cjs REACT=...). tests/reaction_tab.cjs.
- 2026-11-12: sim mode comes back after robotics (dead / revive, bar hit, Space).
- 2026-11-12: the servo kept at 60 Hz at any physics rate: no more head jiggle at 240 Hz; hits as at 60 Hz.
- 2026-11-12: handoff to the main keeper (`handoff/main/HANDOFF.md`): what concerns every lab (the decisions, the
  engine change, server.py and test fixes).
- 2026-11-12: the lab runs the game's Jolt (Prophecy's patched 5.6.0, double, deterministic, WebAssembly; js/jolt.js,
  tools/jolt/build_jolt.ps1); the robot as robust on it; the engine ruled out for the feet / neck-hook mismatches.
- 2026-11-11 (night): one world at 240 Hz (the robot hosted in the characters' world, 60 Hz option for Unreal);
  root pelvis bounds and velocity limits; the defense forearm roll; server.py serves .mjs as JavaScript.
- 2026-11-11: the attacker's left hand: Unreal's forearm / calf roll conventions on attack poses, wrist stretch +-5 cm
  in attacks with the 0.3 s return, ankle calf leeway, testNN joint limits, the 10° left hand constraint, floor at
  -0.5 cm, attacker sword always.
- 2026-11-11: Unreal replay through the lab physics (tests/replay_unreal.mjs); smoothstep profile blends, strength-scaled
  gravity in the parent prediction, the asset's body damping.
- 2026-11-11: like for like (neck hits) the lab's hit reaction matches Unreal within ~2 cm, steps and slide too; the
  earlier "slower settling / more steps" were metric artefacts and the hit-type mix.
- 2026-11-11: the attacker's arm on the blade after a hook measured on both sides: the same as Unreal (no change).
- 2026-11-11: Attack tab spawns with the sword; new Unreal capture (09:23); the blade matches Unreal's, the gap is the
  attacker's arm after the hook.
- 2026-11-11: root self balancing (both characters, both tabs), suspended 1 s by a hit; the attacker's kick exception.
- 2026-11-11: hit parity from the laptop: Blueprint trunk / lateral defaults, sword 1 kg, right-arm anti-jiggle
  motors, the held sword's drive follower, CalculateRewrite order, slop 0, sword strikes not the player's hit.
- 2026-11-10: the attack-style robot -> NN option removed (the user rated it bad).
- 2026-11-10: robot -> NN root: tried a speed-based lead (option) and then a per-hand-back solve (run the NN ahead,
  match the pelvis velocity); neither fixed the pelvis speeding up after the switch for the user, and the solve cost
  ~30 ms per hand-back. Both reverted: the root is under the robot's pelvis again. Findings kept for later: the NN
  pulls its pelvis toward a speed-dependent lag behind the root (~1 cm walking, ~14 cm running), closing ~20% of a
  gap per step; the robot hands back with its pelvis lower than the NN's (~0.71 vs 0.88 m).
- 2026-11-10: Options > Get Up below (head) / (hands): Get Up also when the head or either hand is below its threshold (off by default).
- 2026-11-10: Options > Get Up below (pelvis): the Get Up / loco threshold, 50 cm default (was a constant).
- 2026-11-09: the pre-robotics Event Hit in sim mode (Attack tab): strikes in the sim world, root push, stun,
  torso servo weakened and blended back, head twist.
- 2026-11-09: the player's NN dodge (checkpoint Dodge151341) in the Attack tab, with the dodge return.
- 2026-11-09: the player's NN parry (checkpoint Parry1216457) in the Attack tab, with the parry FK return.
- 2026-11-09: attack-start inertias (pelvis, core, hands) and lower-body tempering at the return, both options.
- 2026-11-09: Numpad 0 toggles gravity in the robot and sim worlds (bodies woken; session only).
- 2026-11-09: Attack tab: half attacks (ghost mount on the running legs) and the attack FK return.
- 2026-11-09: Attack tab: the game's attack model (checkpoint 184064, startup parity 1.8e-6) and the Blueprint's
  attacker sequence (distant attack, trims, reach, return to the NN); hits make the player the robot and the strikes
  push it (`js/slash.js`, `js/attack.js`, `tests/slash.mjs`, `tests/attack.mjs`).
- 2026-11-09: Space = robot (held: it stays; tap: back to the NN), Backspace = dead / revive; dead body with joint-motor
  limb tension toward a weightless posture, sleeps once still (Options > Dead body; `tests/dead.mjs`).
- 2026-11-09: root inertia at robot -> NN (`js/rootinertia.js`, `tests/rootinertia.mjs`): the game's Locomotion Root
  Window Smoothing (the three factors the user had set to 1), entry factors and blend time in Options > Root inertia.
- 2026-11-09: clean groups drawn orange instead of the NN's colours (all orange = every group under its threshold).
- 2026-11-09: R -> NN duration rule back on top of the cruise PCA: Back to NN after = continuous cruise clearance
  (default 0.5 s, a hit restarts it); the "Clean for" slider merged into it.
- 2026-11-09: cruise readouts in replay too (bottom-left line, threshold rows, colours), judged with the current
  thresholds.
- 2026-11-09: cruise hand-off: per-group PCA scores (pelvis height / rotation / velocity / angular velocity, torso,
  arms, legs), robot -> NN when all are under their thresholds for 0.2 s; clean limbs drawn in the NN's colours;
  failing pelvis checks on screen; Options > Cruise hand-off (thresholds tab with live scores).
- 2026-11-08: cube hits switch to the robot (cubes handed to its world); Physics world > Robot in the sim world
  check: the robot fails with the sim world's 60 Hz / 10-2 iterations, fine at 240 Hz with its own iterations.
- 2026-11-08: the bar no longer pushes the NN; a hit on a limb (feet excluded) switches to the robot, which hands
  back 1 s after it last became non-Get-Up (manual entries too); Hits options at the bottom of the panel.
- 2026-11-08: NN -> robot joint limit blend (the game's Blend To Authored Angular Limits, 1 s, option): no elbow /
  shoulder snap at the switch.
- 2026-11-08: robot -> NN while walking: no foot slide (snapshot 2); the drawn pose fades the robot-vs-NN bone
  difference out over 0.39 s instead of blending from the robot's pose carried with the root for 1.5 s.
- 2026-11-08: robot -> NN starts the NN from the robot's last two poses (`Rig.encode`, `Agent.resetToPose`) instead of
  the seed stride: no step, no forward lean after leaving (snapshot 1). Round-trip test measures the NN after leaving.
- 2026-11-08: repeated idle switches: no entry hop / foot shuffle (hand-off state satisfies the robot's hinges and
  joint anchors), no clockwise drift (facing offset measured per entry, was 3.019 rad fixed: -11.5° per round
  trip); drawn bones ease in over 0.2 s; parked bar no longer keeps spinning (`placeBar` zeroes its velocity: it
  knocked the robot over in `tests/robot.mjs`'s loco runs); new `tests/robot_roundtrip.mjs`.
- 2026-11-08: robot idle keeps the facing it has when switched to (policy world turned to the robot's facing).
- 2026-11-08: loco checkpoint 329638 in the robot's loco slot, steered by the stick; actions clamped to its
  command bounds (±2π falls when running).
- 2026-11-08: robot -> NN: the root inherits the whole robot's COM velocity and yaw rate (was the pelvis' averaged
  ground speed).
- 2026-11-08: seamless NN <-> robot hand-offs (bone mapping, 0.2 s motor ramp, 0.5 s camera ease, robot -> NN blend
  1.5 s / 0.39 s, averaged exit speed); robot colours now on the colliders.
- 2026-11-08: robot colliders red for Get Up, purple for loco (the rule's slot; Get Up still runs the loco slot).
- 2026-11-08: robotics mode (Backspace): the Oct 26 Jolt robot port with Get Up 161960 (`js/robot.js`,
  `js/robotview.js`, `tools/export_robot.py`, `data/robot/`, `tests/robot.mjs`); pelvis < 50 cm = Get Up; loco
  checkpoint missing (laptop access refused), Get Up stands in.
- 2026-11-08: merged `main` (top-bar reset, root camera); cylinder test and browser check pass after it.
- 2026-11-08: lab published as the "Robotics Lab" artifact page; binary data loads from a base64 `.txt` copy when
  the `.bin` is not served.
- 2026-11-08: floor-only scene, rotating cylinder (`js/cylinder.js`), rotation speed option, sim-mode kinematic bar,
  recorded yaw, `tests/cylinder.mjs`. Push moved before the NN step after measuring the one-step lag.
- 2026-11-08: branch `lab/robotics` from `main`.

## Robot to NN root from the base animations (November 10)

Options > "Robot to NN root from animations" (default on). At the hand-back the NN root goes at pelvis minus the base
animations' average pelvis-from-root offset for the robot's velocity direction relative to its facing, blended idle ->
walk -> run by speed (each gait at its own speed for that direction). Table `data/robot/rootoffset.json` from
`tools/export_rootoffset.py`: the 26 UE omni loops in Labs/OmniLocomotionViewer/data.json (M_Neutral_Walk/Run_Loop_*,
loop cuts), 16 directions per gait; idle (no clip there) from the lab NN's own steady idle (-1.9 cm fwd, +3.1 cm left).
Runtime is one table lookup (`js/rootoffset.js`). Off = the old root under the pelvis.

The animations keep the pelvis ahead of the root along travel (walk F +5.1 cm, run F +2.5, run B -6.7, run L +8.3
left), and the NN reproduces it (walk F 5.9, run F 2.3), so the root now starts 3-4 cm behind the pelvis. Harness
(first NN steps' pelvis speed, m/s): run F 4.18 -> 4.02, walk F 1.82 -> 1.66, walk B 1.70 -> 1.56: the first steps
are a little slower, not faster. The later rise in the harness run (to 5.4) is the NN reaching its 5 m/s run from
the robot's 4.6, in both modes.
