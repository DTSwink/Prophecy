# lab/throw — thrown sword and spear piercing

## Goal
In the user's words (2026-11-12): "port the throw experiments in Unreal for piercing with sword and spear; since our
physics is now 240 Hz there might be some adjustment; put the lab so I can choose piercing hard, soft and flesh
surface."

Read as: bring the game's thrown-weapon piercing — A_Sword / A_Spear's "Optimised" pike cuts (Unreal, Oct 21–30) and
the Throw Lab's Big Throw flight — into the MetaLab's Jolt world (the game's Jolt, 240 Hz), with the target's surface
(the game's `typematter`) selectable: hard / soft / flesh. Nothing was changed in Unreal (GENERAL_WORKFLOW: Unreal
ports only when asked).

## State now (2026-11-12)
Works, live and headless:
- **T** throws the weapon picked in Options › Lab (spear or sword) from just ahead of the camera, tip first, on a
  ballistic line to the aim point, with the Big Throw's launch (18.34 m/s, 14°/frame axial twist, Throw Lab air
  model). Aim: the target slab (12 m ahead of the start), the physical character's torso (sim mode), or the camera's
  direction. Speed 3–35 m/s, twist and air can be turned off.
- **The target**: a 2 m × 2 m slab, 15 cm thick (A_Spear's `Pike Target Thickness`), at (-1, 1, 12), coloured by its
  surface: hard grey, soft clay, flesh red. The scene's floor, incline, wall and the B cubes are hard (as the game:
  anything not a bone is matter 0). The physical character (sim mode, Tab) is flesh.
- **The game's pike, ported** (js/pierce.js, header comment lists every rule and its source line): tip gate, cut
  joint at the hilt plane, damping 100 / 10 / 1 per matter, directional friction (free withdrawal), the sword's hilt
  stop, the 5-frame hard cap (sword), the spear's pass-through and forward exit (-150.817 cm, exact against Unreal's
  log), withdrawal release, flesh cuts ignoring the whole skeleton.
- Recorded: weapons are in the drawn frames (`shown[].weapons`: k 0 sword / 1 spear, p, q, s 0 flying / 1 in a cut /
  2 resting), replays draw them, Send to Claude includes them.
- Readout: Options › Lab › Last throw (live depth, friction, cap countdown, stain for flesh) plus a toast per event.

Measured (`node tests/throw.mjs`, 8 m throw at the slab, 18.3 m/s):

| | 240 Hz (labs) | 60 Hz (Unreal today) |
|---|---|---|
| sword · hard | in 11.4 cm → capped & stuck **29.8 cm** | in 49.0 → 67.0 cm |
| sword · soft | to the hilt (85.0 cm), stop overshoot 2 mm | to the hilt, overshoot 14 mm |
| sword · flesh | to the hilt, 0 mm | to the hilt, 25 mm |
| spear · hard | stuck **29.8 cm** after 0.12 s | 53.0 cm |
| spear · soft | **through** (barely: out at 0.9 m/s, 0.31 s) | through at 3.0 m/s |
| spear · flesh | through at 16.5 m/s (0.10 s) | through at 16.6 m/s |

Joint error in the cut: sideways ≤ 0.1 mm, blade turn ≤ 0.1° at 240 Hz. Cost: ≤ 0.3 ms a frame with a weapon in
flight or in a cut (node); the contact listener adds ~16 calls / 0.03 ms of JS a frame with the character simulated.
Against the physical character (headless page, sim mode): the sword pierces the torso and stops on its hilt; the spear
goes through it at ~17 m/s. Base regression `tests/sim.mjs`: identical to main (walk/run p50 0.07 cm, rot p99 7.8°).

Rough / unsure:
- The sword's hilt stop is a stock Jolt limit with 10 position iterations on the cut joint (not the game's FPikeJoint
  block solver); on the physical character it keeps the default 2 (to leave the character island alone), so the stop
  can overshoot ~1 cm there.
- Against the character the servo (strength 1) holds the body, so a spear barely moves it; the game has the same servo.
- Not done: slashes (a sword landing flat bounces), wound / blood effects, blade stain drawn on the mesh (the number is
  in the readout), a thrown weapon picked back up.
- Checked headless (Playwright, SwiftShader, ~10 fps so the frame-locked lab ran in slow motion); not yet looked at by
  the user at 60 fps.

## How to run / try it
- Laptop: `Prophecy\Labs\throw\MiniLab.cmd` (copied after every commit), or `python server.py` from the repo root.
- Options (⚙, top right) › **Lab**: weapon, target surface, aim, speed, twist, air. Press **T** to throw.
- Default camera looks down +Z at the slab from the start. For close looks: walk toward it (Z), or C (free cam).
- Flesh on a body: Tab (sim mode), Aim at "The character's torso", T.
- 60 Hz comparison: Options › Main › Physics rate.
- Headless: `node tests/throw.mjs [speed] [distance]` (the table above).

## Decisions
- **Acceptance before the solve.** The game accepts a pike in Event Hit after the step, then rewinds the sword with
  Accept Pike Hit (clean continuation). That continuation refuses more than one collision substep
  (`ProphecyJoltHitContinuation.inl`: `Substeps != 1`), so **at 240 Hz in Unreal the pike would keep its contact
  impulse (recoil)**: that path needs substep support when Unreal moves to 240 Hz. Here the contact listener decides
  in OnContactValidate and rejects the pair: the weapon keeps its motion exactly as the continuation intends.
- **Dampings unchanged (100 / 10 / 1).** Jolt's damper is implicit, v' = v / (1 + c·h), so a pike at v0 stops v0/c
  deep at any step rate: rescaling for 240 Hz would have made it 50% deeper. I first considered rate-matching and
  dropped it for that reason.
- **The biggest 240 Hz difference is the admission depth, not the damping**: contacts are found up to v·h deep and the
  accepted step runs free, so the wound starts ~11 cm in at 240 Hz vs ~49 cm at 60 Hz (18 m/s). Hard pikes stop ~30 cm
  in at 240 Hz vs ~67 cm at 60 Hz. Not compensated (it is the physics doing what the game would do at 240 Hz); say if
  the 60 Hz depths are the ones wanted.
- **The hard cap counts game frames** (GFrameCounter), 5 frames = 20 physics steps. Counting steps would cap at 14.8
  instead of 18 cm.
- **Tip gate at 240 Hz**: the game measures the hit along the blade from the hilt of the pose *before* the step; that
  pose is 4× closer at 240 Hz. The sword's cut tip (hilt 15 + blade 85 cm) sits 1.15 cm past its collider tip, so a
  sword needs ≥ ~0.7 m/s along the blade to pass 0.99 (≈ 0.2 m/s at 60 Hz). The spear's cut tip is its collider tip.
- **Friction switch and release checks every physics step** (the game: once a frame).
- **Hilt stop**: 10 position iterations on the cut joint (overshoot at 18 m/s 14.6 → 2 mm), not on character victims.
- **Flesh cuts in the character ignore the whole skeleton from the admission step** (the game's SLIDED_SKEL switch).
  Without it the neighbouring bones pushed the blade back out (withdrawn after 33 ms) and cost a spear ~5 m/s.
- **Discrete weapons** (the labs' rule). At 60 Hz the spear can tunnel a 15 cm slab (31 cm a step); Unreal's A_Spear
  asks for CCD.
- Flight: Throw Lab air model and gyroscopic force on (its tumbling fix), though A_Spear's body has gyroscopic off.
- Weapons: A_Sword = Sword_GL01 with its 6 authored convex colliders at component scale (0.8377, 0.7662, 1.3119), 1 kg,
  blade 85.0009 / hilt 15 / half width 2.7797 cm (its defaults); A_Spear = the Throw Lab's Imperial Spear (17 hulls) at
  the Big Throw scale, 1.2 kg, blade 35.784 / hilt 52.797 / half width 4.687 cm. `tools/export_weapons.py`.
- Physical materials approximate: sword bounceless (friction 0.7, restitution 0), spear metal (0.6, 0.1).

## Merged in
Nothing.

## Log
- 2026-11-12: pierce.js / throwlab.js / tests/throw.mjs; fixed the start orientation (matrixToQuat takes a flat
  matrix: throws not along +Z flew tail first) and flesh cuts in the character (whole skeleton ignored). Checked in a
  headless page: every surface on both weapons, both weapons into the physical character, screenshots.
- 2026-11-12: weapons exported (data/weapons.json/.bin).
- 2026-11-12: branch created from `main` (aba3f8a).
