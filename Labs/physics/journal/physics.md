# lab/physics

Branch of the MetaLab for the realtime physical-character work. Start from `journal/MAIN.md` (the base) and
`GENERAL_WORKFLOW.md` (the rules). This journal is the branch's own state.

## Goal
In the user's words: "a lightweight from scratch realtime minilab, without physics, to iterate on foot IK and
bodyflips", ported to Unreal at the end, with "AAA feel above all". Current goals on this branch:
- **IK**: foot IK that holds up everywhere (incline, wall, landings): no knee pop, no foot slide, no penetration.
- **Jumps**: jumping (take-off, flight, landing) on the NN, with the feet and pelvis handled like the slope IK.
- **Bodyflips**: the Bodyflip lab's flips in realtime, driven toward by the sim mode where it helps.
The sim mode (the game's physical character in Jolt) is the physics side of this: it should follow the kinematic
target without jiggle and react to contacts like the game.

## State now
Same as `main` at 2356975 (nothing branch-specific yet; main's periodic reset option is merged in):
- Works: the game's NN (run policy), slope IK on the 20° incline, wall run + Foot IK lab slide pose + landing,
  root gravity, sword, sim mode (game physics asset in Jolt, the game's velocity servo, magnetization mode
  slider, default 1 absolute), skinned UEFN mannequin / Boss, movie replay with clips and Send to Claude.
- Rough (measured):
  - **sim jiggle at 60 Hz displays**: frames alternating 1 and 2 physics steps (frame time near 16.7 ms) build up
    through Jolt's warm starting against the servo's velocity overwrite; node at 60 fps ± 2%: head 31 cm / 172°
    off; constant step counts or warm starting off are clean. The user said to leave it for now.
  - wall-run phase: pelvis acceleration ~94 m/s², knee spike ~37 deg/frame² on a 30° approach; the wall-run pelvis
    pull toward the wall (Foot IK lab) is missing, so the slide enters ~0.75 m out.
  - slope IK running down: knee acceleration p99 ~11 deg/frame² (NN on flat: 9).
  - the kinematic root has no capsule (only the wall front is solid); the sword has no collision.
- Next: jumps and bodyflips (not started); the sim step-count jiggle when the user asks.

## How to run / try it
- Laptop: this branch's lab is kept in `C:\Users\singerie\Documents\Unreal Projects\Prophecy\Labs\physics\`,
  copied there after every commit (GENERAL_WORKFLOW.md), so it always matches the latest commit; run its
  `MiniLab.cmd` (clips in `Saved\Labs\physics\clips\`). Elsewhere: `python3 server.py`, open
  `http://127.0.0.1:8896/`.
- Keys as in `journal/MAIN.md`: Z Q S D + Shift, Tab sim mode, H kinematic target, Right Ctrl sword, ← replay,
  < back to live, ⚙ Options (top right) for the display and the magnetization mode.
- Scenes: the wall is ahead-right of the start (x 2..8, z 9), the incline to the left (x -12..-4, z 2..10).
  Run (Shift) straight at the wall for the wall run.
- Measurements: `node tests/slope.mjs`, `node tests/wall.mjs`, `node tests/sim.mjs`.

## Decisions
(Made while building the base in the Prophecy session, Nov 7–8; they carry over to this branch.)
- The NN is the authority; IK, wall run and sim never feed back into it (the game's physical feedback is not ported).
- Slope IK is closed form per frame on the NN's own leg chain; knee pop was removed with soft reach, 8 Hz knee
  damping near extension, an asymmetric pelvis spring (4 Hz down / 0.7 Hz up) and the knee pole carried from the NN
  leg. Look-ahead on the wall corner made things worse and was dropped.
- Wall run uses the Foot IK lab's root model and the user's bodyflip-wall tuning; the slide is a free fall (the
  lab: no thrust, no attraction). The slide pose is the Foot IK lab's, closed form; its entry corridor planner was
  not ported (an outward knee swivel replaces the knee-clearance foot lowering during the entry, which popped).
- Replays are movies of the drawn frames; "continue from here" was removed as hard to maintain.
- Sim mode follows the game exactly where it can: physics asset from AgentSim's capture, SixDOF limits as
  ProphecyJolt, the velocity servo law, 60 Hz `ceil` step rule, frictionless PhysicalMesh material (with friction a
  foot box pressed 1 cm into the floor caught and flipped). Magnetization mode is the game's Set Magnetization
  Mode (0 local, 1 absolute); the "angular" mode the user remembered does not exist in the game code.
- Boss skin: the 20260908_Stitched keeper (the one imported in the game); its feet take the NN's motion relative to
  the mannequin rest on top of their own rest roll (the MetaHumans session's left-ankle fix, applied to both feet
  and toes).

## Merged in
- **2026-11-08**: `main` at 2356975 (periodic reset option in the options panel; the rule that the laptop copy is
  updated after every commit). Clean merge, no conflicts.

## Log
- **2026-11-08**: merged `main` (reset option); the laptop copy `Labs\physics` is now kept current after every commit.
- **2026-11-08**: branch created from `main` 6b043a2 (the MetaLab base). Journal written.
