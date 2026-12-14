# MetaLab base (`main`)

Read `GENERAL_WORKFLOW.md` first. This file describes the base every `lab/<name>` branch starts from: what it is,
how to run it, its controls, its code layout and its known limits. It is only updated together with `main`.

## What it is
A lightweight realtime browser lab for the Unreal 5.7 game **Prophecy**. It runs the game's own NN locomotion
(run checkpoints: lower **Run181751** + upper **Upper82500**) in plain JavaScript, on a small scene: a flat floor,
a 20° incline (8 m wide, with a flat top) and a 4 m wall. On top of the NN, all closed form and realtime:
- **slope IK** (feet and pelvis adapted to the incline, no knee pop),
- **wall run** (run up the wall with the Foot IK lab's thrust/gravity root, free-fall slide, landing),
- the Foot IK lab's **wall slide pose** (upright body, braced feet, palms sliding with friction catches),
- **root gravity** (the root stands on the surface under it and falls to the next one),
- the game's **sword** (Right Ctrl: the upper NN's has-sword input and the sword mesh in `hand_r`),
- **sim mode** (Tab): the game's physical character (its physics asset) in Jolt, driven toward the kinematic
  pose by a port of the game's velocity servo, with the game's Magnetization Mode,
- **display**: the physics asset's colliders, or the skinned **UEFN mannequin** or **Boss**.
The kinematic NN is never fed back by any of these (no physical feedback into the NN yet).

Everything was checked against the game's C++ where it is a port (see Tests). Prototypes are ported to Unreal only
when the user asks, in the Prophecy repo (never push that one).

## How to run it
- **What the user looks at:** each branch's lab published as an artifact page (one per branch), republished after
  every commit (GENERAL_WORKFLOW.md). Publish the repo root's `index.html` with the other files (`js/`, `data/`,
  `three.min.js` and **`vendor/jolt.mjs`**, as `text/javascript`: the game's Jolt, its WebAssembly embedded as
  base64 text, so the host takes it; there is no CDN fallback any more, a page without it has no sim mode) as
  supporting files, `.bin` files as `application/wasm`, with capabilities `{assets:{}, db:{}}`: on the page, Send to Claude
  saves numbered snapshots: the clip as an asset, a row `clips/snapshot-<n>` (with its `asset` id) and the
  counter in `meta/snapshots`. When the user says "snapshot 4", read `clips/snapshot-4` with the artifact data tool
  and fetch its asset. Rows with `encoding: 'gzip+base64'` hold the clip JSON gzipped and base64-encoded as text
  (~12× smaller: a 10 s clip at 144 Hz is ~2.3 MB of JSON, ~0.2 MB stored); decode it (`base64 -d | gunzip`) or pass
  the file straight to `tests/replay_clip.mjs`, which reads both forms. The button shows `Sending…` at once, then
  `Sending… #n` once the number is reserved, then `Send to Claude · #n`.
- **On the user's laptop** (only when asked): copy the lab (the repo root, without `.git`) to
  `C:\Users\singerie\Documents\Unreal Projects\Prophecy\Labs\<name>\` and double-click `MiniLab.cmd`.
  It starts `server.py` hidden (the stepper's Python 3.10, else
  `pythonw.exe` from PATH) on the first free port from 8896 (a folder's running server is reused) and opens an
  Edge/Chrome app window. Snapshots sent with Send to Claude land in `...\Prophecy\Saved\Labs\<name>\clips\`
  as `snapshot-<n>.json` (`latest.txt` names the newest).
- **Anywhere else:** `python3 server.py [--port 8896] [--clips DIR]`, then open `http://127.0.0.1:8896/`. Outside the
  Prophecy `Labs` folder, clips go to `clips/` next to the lab (gitignored). Any static server works too, but only
  `server.py` stores clips.
- **Headless (node 18+):** the runtime, IK, wall run and sim run in node; see Tests.

## Controls (AZERTY)
| Key | Action |
|---|---|
| Z Q S D | move (camera relative); Shift runs |
| Right Ctrl | sword: draw / put away (live only) |
| Tab | sim mode on / off (live only) |
| H | show / hide the kinematic target (in sim mode) |
| * | next display: Colliders → UEFN mannequin → Boss (the * next to Enter on AZERTY, or the numpad's; live and replay) |
| B | throw a 20 kg cube (0.3 m) from the camera at the middle torso (`spine_03`), 20 m/s, aimed ahead of the character; a Jolt body in the sim world: in sim mode it hits the physical character, with sim mode off it flies against the scene alone (the character's bodies are parked). The base only sends the cube; each lab handles the reaction. Up to 6 at a time; R clears them. Recorded in the frames (`shown[].cubes`) |
| P / ❚❚ (top left) | pause / resume: live time stops (no NN steps, no physics, nothing recorded; the camera, free cam and drawing go on), the mode pill says PAUSED; resume continues exactly where it stopped. Replay is unaffected |
| right-drag | pan: following, the offset of the camera's focus from the character stays (kept in this browser) until the free cam is left |
| C | free cam (the viewer's own: a reset, the loop and replayed keys never move it or switch it off; it flies with the keys physically held, also during a replay, and C works during a replay): the camera stops following and starts from the current view, pan included (drag orbits, wheel zooms, right-drag pans; Z Q S D move it level and camera relative at 5 m/s, Space lifts it, Shift lowers it, and the character gets no keyboard input meanwhile; Space then never plays / jumps), live and in replay; C again follows. Otherwise a replay shows the camera exactly as it was live (each frame stores the follow camera's focus, `foc`, also in STC clips), stepping and rewinding included; back to following clears the pan |
| R | reset to the start |
| ← | open the replay (hold to rewind) |
| → | step forward (hold to play) |
| Space | play the clip (loops between its handles) |
| [ / ] | clip start / end at the shown frame |
| ⟳ Loop (replay bar) | on by default (remembered): Play repeats the clip start…end; off: Play stops at the clip end. The clip handles grab within 16 px and 10 px above / below the track (the drawing is unchanged) |
| A / E (replay) | clip start / end at the shown frame (the letters A and E, whatever the layout) |
| ! (replay) | Send to Claude (STC) |
| < (or Esc) | close the replay, back to live |
| mouse | drag: orbit; wheel: zoom |

- **Top bar:** mode badge (LIVE / PLAYBACK), speed (the fps cap: 60 / 30 / 15 / 6 fps), Reset, the loop
  (**start – end** frame entries, room for 3 digits and wider for more, the end with ▲▼ arrows, Shift: ±10, then the
  loop's on/off box: at the end frame the run goes back to the start frame, or with no start to the reset; frames are
  the frame counter's, 60 a second; the recording keeps going and the camera keeps its orientation and zoom; all
  remembered), **Play keys** (off: the run's keys are recorded, ● seconds; on: resets and loops replay the stored
  run's keys, ▶) and the fps at the right end. **In medias res**: a start frame typed in (Enter) that the run has
  reached starts the loop from it, the whole lab as it was at that frame (js/medias.js), with the loop and Play keys
  switched on, out of replay; one not reached yet only shows a 1 s note under the entry. The start frame's state is
  kept in IndexedDB: after a reload (a code change, the page coming back) the run waits for it and starts at F at
  once (no frame from 0 played first; a part that cannot restore it: from frame 0 with a note).
- **Viewport:** top left, only the frame counter (bigger, white): the live frames (1/60 s of game time each) since the last reset or
  periodic reset, paused frames not counted (replay: the replayed moment's count, stored as each recorded frame's
  `n`); plus `step N / M` in replay (the recording's 30 Hz step; sent clips use the same
  numbers in `steps[].i`). The fps is at the top bar's right end. **⚙ Options** at its top right opens the options panel; a click outside it or its ✕
  closes it. Two tabs at its top: **Main** (the MetaLab's options below, the same in every lab) and **Lab** (a lab's
  own options; empty on `main`); the last tab opened comes back. The Main tab holds: Display (Colliders / UEFN mannequin / Boss), Simulation (sim state, Magnetization
  mode slider 0 local … 1 absolute, default 1; kinematic target state; physics cost), Character (sword), NN root (Draw the root: a
  dot and facing arrow at the NN's root; Whole window (rainbow): the 10 roots the lower NN's input saw, previous,
  current, 8 future, red to violet, joined by a line; both remembered; the window comes from `Agent.pubWin` /
  `prevPubWin`, kept in each snapshot, so replay draws it too), Physics rate (240 Hz, the labs' one world; 60 Hz, today's Unreal, to compare), the key list, and the messages (what used to be toasts).
- **Replay bar** (bottom, only in replay): the timeline (green: running, blue: walking; yellow handles: clip start /
  end, draggable; until set the clip is the last 10 s; each moves on its own: setting one pins the other, and
  neither can pass the other; when they touch, the side clicked picks which), ◀, Play, ▶|, Live, [ Start, End ] and
  **Send to Claude** (the user says **STC**): one press saves the clip (agent snapshots and the frames that were
  drawn) as the next numbered snapshot; the button then reads `Send to Claude · #n`, and the user refers to it by
  that number ("STC 4", "snapshot 4").
- **Replays are movies:** every live frame (kinematic pose, simulated pose, sword) is stored in the recorder and
  replayed as drawn; nothing is recomputed, and a replay never changes the simulation (there is no "continue
  from here"). The simulation pauses during a replay and continues from where it paused. The recorder keeps 120 s.
- Always on, no checkboxes: slope IK, wall run, root gravity, the game player's calf clamp (2 cm leeway) and upper
  root horizon 0.2. `window.minilab.opt` can still change them from the console; `opt.boxes = true` shows the IK
  debug dots (sole corners, ground normals); `minilab.hudFull(...)` builds the old HUD text.
- **Automation** (`window.minilab`): `agent`, `rec` (recorder), `rig`, `opt`, `stats`, `place(x, z, yawDeg)`,
  `drive = {x, z, run}` (overrides the keyboard, world axes), `mode`, `cursor`, `enterPlayback(i)`,
  `exitPlayback()`, `clipData()`, `orbit`, `skins`, `sim`, `simOn`, `toggleSim()`.

## Code layout
| Path | What |
|---|---|
| `index.html` | page, styles, top bar, options panel, replay bar |
| `js/app.js` | the app: scene and drawing (three.js r128), input, camera (follows the root, not the pelvis: no side sway; on the wall it eases to the pelvis), frame-locked live loop (1/60 s of game time per frame, 60 fps cap, NN every other frame, render interpolated), recorder/replay, options, clips, sim and skin hookup |
| `js/math.js` | the game runtime's math: row-matrix convention (`world = local · M`), Unreal quaternion semantics |
| `js/mlp.js` | MLP forward (LayerNorm, erf-GELU), float32 weights |
| `js/mover.js` | port of the game's `sim_core` locomotion mover |
| `js/runtime.js` | `Rig` and `Agent`: the game's NN step (`ProphecyNNLocomotionManager.cpp`): inputs, both MLPs, residual, foot pins, foot roll, ground clamp, rebase, `DecodeLocomotionPose`; snapshot/restore |
| `js/scene.js` | the analytic scene (floor, incline, wall) and its meshes |
| `js/footik.js` | foot geometry (physics-asset foot box split at the ball) and the slope IK |
| `js/wallrun.js` | wall run: unfolded surface frame, root controller (`Agent.rootCtl`), slide/land states |
| `js/wallslide.js` | the Foot IK lab's wall slide pose and friction particles |
| `js/sim.js` | sim mode: Jolt rig from the physics asset, the game's velocity servo, magnetization mode, physics rate (240 / 60 Hz) |
| `js/jolt.js` | `loadJolt()`: the only way to load Jolt (`vendor/jolt.mjs`, no fallback) |
| `js/skin.js` | skinned UEFN mannequin / Boss (three.js SkinnedMesh) |
| `js/recorder.js` | the always-on recording (snapshots + drawn frames), clip range |
| `js/medias.js` | in medias res: the registry of state parts kept every frame (`medias.part`), Jolt save / restore (the engine's state recorder), bodies with chosen IDs, the kept start frame (IndexedDB) |
| `js/capture.js` | in medias res: a generic part (a set of objects copied field by field, class instances restored in place, Jolt / three.js / functions left alone, seeded streams through getState / setState) |
| `data/` | NN weights (`lower.bin`, `upper.bin`, float32), `contract.json` (runtime contract fields, rig, collision shapes), `physics.json` (physics asset), `sword.json`, `skin_uefn.*`, `skin_boss.*` |
| `vendor/jolt.mjs` | **the game's Jolt**: Prophecy's patched Jolt 5.6.0 (`Intermediate/JoltMigration/Upstream`), double precision, cross-platform deterministic, WebAssembly embedded as base64, JoltPhysics.js 1.1.0 bindings (`vendor/provenance.json`; MIT). Rebuilt by `tools/jolt/build_jolt.ps1` on the user's laptop (Emscripten SDK, JoltPhysics.js 1.1.0 checkout). From `lab/robotics`, 2026-11-11; it replaced npm `jolt-physics` 1.1.1 (stock Jolt 6f8bc72, single precision) |
| `three.min.js` | three.js r128 (as in AgentSim) |
| `server.py`, `launch.ps1`, `MiniLab.cmd` | local server (static + clip storage) and the laptop launcher |
| `tools/` | regenerate `data/` from the Prophecy project (`PROPHECY=<path to Prophecy> python3 tools/export_*.py`): `export_nn.py` (weights + contract from `Content/locomotion/NN`), `export_physics.py` (from `AgentSim/data/native-rig.json` + `phat-disabled-pairs.txt`), `export_sword.py`, `export_skins.py [boss.fbx]` (mannequin from AgentSim; the Boss keeper `Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx` is on the user's laptop), `fbx_binary.py` (small FBX reader) |
| `tests/` | node tests (below) |

Frames and units: world Y up, metres, the character starts at the origin facing +Z. Bone rotations are row
matrices whose rows are the bone's local axes in world. Bone-local frames are Unreal's with Y negated (the
contract's "policy-local" frame), which is also what Unreal's FBX export produces; an Unreal quaternion
(x, y, z, w) becomes (-x, y, -z, w). The 25 NN bones are `contract.json` `body_names`.

## Jolt pair substeps (ready, not triggered)

`tools/jolt-pair-substeps/`: two selected fighters at N collision steps in the shared world, everyone else once per
frame (from `Prophecy/Exports/Jolt-Pair-Substeps-Ready`), rebased onto the lab's Jolt of the time (6f8bc72, inside
jolt-physics 1.1.1) and extended to work with world sleeping on (option B, 2026-11-09). Tested natively (its
README); nothing selects anything, so the physics is stock. Not in `vendor/jolt.mjs`. **Since 2026-11-11 the labs
run the game's own Jolt (5.6.0 patched, the base the export was written against)**: the export's patch fits it as
it is, but the option B sleeping work was done on 6f8bc72 and must be redone on 5.6.0, then built with
`tools/jolt/build_jolt.ps1` (the laptop's Emscripten). For attacks later: the helper only takes discrete bodies
(every moving body is Discrete since 2026-11-10).

## What runs each frame
The lab is frame-locked (GENERAL_WORKFLOW.md, Frame-locked time): each presented frame is exactly 1/60 s of game time
at every speed, at most 60 x speed frames a second (the speed select is the fps cap); a slow frame slows the game,
nothing catches up. The free cam moves in real time.
1. Every other frame (30 Hz): `WallRun.preStep` (wall run state machine; may own the root), `Agent.step` (the
   game's NN step), on the ground the wall's root collision and root gravity, then the recorder stores the snapshot.
2. Every frame: the previous and current NN publications are blended by the step fraction (0.5 or 1, as the game),
   then the wall run pose (wall / slide / landing) or the slope IK, then sim mode takes one 1/60 s step toward that
   pose, then the frame (kinematic + simulated) is stored and drawn (colliders or skin, sword).

## Feature notes
- **Slope IK** (`footik.js`): each foot keeps its NN horizontal position and clearance on its heel/ball corners;
  a least-squares ground plane under the sole; the pelvis drops just enough that no planted/landing leg is longer
  than in the NN (4 Hz down, 0.7 Hz up); two-bone IK on the NN's own chain, knee side carried from the NN leg,
  soft reach and 8 Hz knee damping near full extension; a toe tip that would enter the ground bends up. Identity
  on flat ground.
- **Wall run** (`wallrun.js`): run at the wall (Shift, ≥ 3 m/s, within 40° of straight on). The NN keeps running
  on its own ground, bent up into the wall (0.6 m rounded corner); the root follows the Foot IK lab's root model
  (gravity, bounded foot drive: gain 10/s, cap 18 m/s², fullGravity 70% from 80°, 120 Hz). The slide starts at
  ≤ 2 m/s upward and is a free fall; near the floor the fall stops over 35 cm and the NN takes over (0.3 s
  crossfade). On the ground the wall is solid for the root (35 cm, a 2D check, not a capsule).
- **Wall slide pose** (`wallslide.js`): the Foot IK lab's slide (`surface.js createSlidePose`, `slide-arms.js`)
  with its tuning (`bodyflip-wall-scene.json`): pelvis upright 0.40 m from the wall, top leaning 9° in, feet
  braced 0.76 leg reach below the hips, knees ≥ 8.6 cm off the wall, palms flat 16 cm outside / 7 cm above the
  shoulders, hand and foot shift with speed, stick-slip friction particles; entry over 0.25 / 0.5 / 0.8 s
  (torso / pelvis / legs) from the last wall frame drawn. With the sword drawn the right hand keeps the NN arm.
- **Sim mode** (`sim.js`): PA_UEFN_Mannequin as AgentSim captured it: 23 bodies (masses, capsule/box shapes), 22
  SixDOF joints at the authored frames and limits (as ProphecyJolt's `BuildHardJointSettings`), the asset's
  disabled pairs plus every jointed pair, frictionless and without restitution (the game's PhysicalMesh material
  `bouncelessAndFrictionless`). Drive: `ProphecyJoltVelocityServo` `CalculateRewrite` at strength 1 before every
  step (target interpolated along the frame, gravity cancelled, COM correction), at **240 Hz**: four 1/240 s steps
  per frame (`ceil(dt · hz)` equal steps of the frame-locked 1/60 s frame; Options > Main > Physics rate: 60 Hz is
  one step per frame, the game's `StepTiming` today, only to compare with Unreal). On `tests/sim.mjs` 240 Hz tracks
  the target about 4× closer (walk / run: body to target p50 0.07 vs 0.33 cm, rotation p99 7.8° vs 14.7°) for about
  3× the cost (0.9 vs 0.3 ms a frame). The game's Jolt at 60 Hz gives the same numbers as the old stock Jolt did. Every body is Discrete. Magnetization mode 1 = absolute world targets, 0 = each body's target relative
  to its authored parent, carried by the parent's commanded endpoint (`PredictCommandFrame`), parents first; the
  pelvis stays world. Drawn dark green; the kinematic target becomes translucent (H hides it). Floor, incline
  (ramp + top) and wall are static bodies. The NN does not see the sim.
- **Skins** (`skin.js`): linear blend skinning, 4 influences per vertex. The NN's 25 bones are placed as shown;
  the other UEFN bones (fingers, twist, IK bones) keep their bind offset from their parent. Like the game, the
  Boss's fitted mesh is skinned onto the bones the NN places; its feet and toes keep their own rest roll (the
  fitted `foot_l` rest frame is rolled ~33° against the mannequin's), else its sole tilts. Flat colours (the Boss's
  textures exist only in its .uasset); its eye shell/edge overlays are hidden. Both skins load at startup.
- **Sword** (`data/sword.json`): Sword_GL01 in `hand_r` with BP_ProphecyManualPoseAgent's `SwordGripTransform`.
  Recorded per step. No collision.

## Tests (node, from the repo root)
- `node tests/parity.mjs`: stage by stage against a dump of the game runtime (`tests/ref_agentsim.jsonl.gz`):
  MLPs 1e-6, residual / pins / foot roll / ground clamp / rebase exact, decode < 0.01 cm (walk-policy steps
  skipped: the base runs the run policy only).
- `tests/mover_parity.mjs` + `mover_parity_driver.cpp`: the JS mover against the C++ `sim_core`: 1e-15.
- `node tests/rollout.mjs`: closed-loop walk/run/strafe smoke test, speeds and cost (~1.5 ms per NN step).
- `node tests/slope.mjs [off]`: slope IK scenarios (planted sole 0.2–0.7 cm above the ground, knee acceleration).
- `node tests/wall.mjs`: wall run and slide (heights, wall clearance, palms on the wall, knee/wrist smoothness, cost).
- `node tests/sim.mjs`: sim tracking (body to target p50 0.3–0.7 cm, p99 1.8–6.3 cm), joint anchors, cost (~0.35 ms/frame).
- `node tests/replay_clip.mjs [clip.json]` (or `CLIPS=<dir>`): a sent clip re-simulates from its start snapshot.
- `node tests/medias_loop.cjs <url> [lab] [F] [N]` (headless, the page served): a loop F - N repeats every frame bit
  for bit (every part's kept state, Jolt's bytes included) twice, and after a reload the run starts at F at once and
  repeats it again.

## Known limits of the base
- **Frame-locked:** below 60 fps the whole lab runs in slow motion (as the game with its fixed 60 Hz clock). The
  old sim jiggle (frames alternating one and two physics steps) is gone: a frame is always one step.
- No physical feedback: the NN never sees the sim; the sim cannot push the kinematic root.
- The kinematic root has no capsule: only the wall front is solid (35 cm), nothing stops it entering the side of
  the incline; root gravity is a height lookup.
- Sword: no collision (it goes through the wall), no physics body in sim mode.
- Wall run: no wall-run pelvis pull toward the wall (the Foot IK lab has one), so the slide enters ~0.75 m out
  and travels 35 cm in; the slide is short on the 4 m wall (~0.8 s), so its leg blend barely completes; the lab's
  entry corridor planner, Jolt joint limits and side/back free-arm balance circle are not ported.
- Slope IK knee acceleration p99 on a 20° incline is up to ~11 deg/frame² running down (NN on flat: 9).
- Wall slide pose costs ~145 µs per frame in node; the wall-phase pelvis acceleration reaches ~94 m/s²; a 30°
  approach shows a knee spike (~37 deg/frame²) on the wall.
- Skins: flat colours, Boss eyes without iris; only the 25 NN bones move (fingers stay at bind).
- Only the run policy (`Run181751`) is loaded; walking uses it at low speed (the game's walk checkpoint is absent),
  as are the player Blueprint add-ons (root magic, speed limits, pelvis/hand inertia).
- The recorder holds the last 120 s; at most 40 drawn frames per NN step are stored (slower displays are fine).
