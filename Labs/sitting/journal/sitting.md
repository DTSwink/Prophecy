# lab/sitting

Read `GENERAL_WORKFLOW.md` and `journal/MAIN.md` first.

## Goal
Characters procedurally sitting on chairs and benches. User's words (Nov 8): "start an empty lab with just a chair
and use the controls to make the character auto go to the sitting point and blend to sitting. We'll start simple
and refine it on the way." Space teleports the chair to a random spot on a 3 m circle around the character with a
random orientation; Enter sits / unsits; unsit is a hard switch back to base locomotion for now.

## State now
**v1 works** (commit after 00f3f70): empty floor with one chair; Enter walks the NN character to the chair, turns it
to face away from the backrest, and blends procedurally into a seated pose; Enter again snaps back to the NN.
Measured over 8 random chair placements (`node tests/sit.mjs 8 1`):

| Metric | Result |
| --- | --- |
| approach: time once within 40 cm, arrival error, facing error | 0.83–0.97 s, 1.9–2.8 cm, 0° |
| root clearance from the seat footprint while walking (goes round the chair) | ≥ 12 cm |
| feet during the sit-down: travel / sliding while on the floor | 9–17 cm (a lifted step) / ≤ 0.4 cm |
| pelvis acceleration during the sit-down | ≤ 5.1 m/s² (smooth, no pops) |
| seated: thigh capsules vs seat top / torso vs backrest | 0.3–0.9 cm into the seat / 0.5 cm clear |
| bone lengths vs the NN pose | unchanged (0 mm) |
| cost of the sit blend | ~70–100 µs per frame in node, ~25–145 µs in the page (swiftshader) |

Rough / not done yet:
- Stand-up is a hard switch (as asked). The NN keeps idling underneath at the approach spot, so it reappears there.
- One chair size; no bench, no armrests, no other seat heights yet.
- Hands rest on the thighs by IK with the hand bone inheriting the forearm (palms not explicitly turned down).
- Arms/legs vs chair are not collision-checked beyond the thighs/torso numbers above (the chair legs are thin).
- No root capsule in the lab: the approach goes round the chair by a waypoint rule, not by collision.
- While sitting, movement keys are ignored (Enter stands).
- `tests/slope.mjs` / `tests/wall.mjs` are not meaningful on this branch: the incline and wall are moved away.

Next (to agree with the user): stand-up blend into locomotion, seat-height variety (low stool / bar stool / bench),
armrests, approach from the side, better hand placement.

## How to run / try it
- Laptop: `Labs\sitting\MiniLab.cmd` (clips go to `Saved\Labs\sitting\clips\`). Elsewhere: `python3 server.py`.
- **Space** (live): the chair jumps to a random spot 3 m from the character, random orientation.
- **Enter** (live): walk to the chair and sit; **Enter** again: stand (hard switch).
- Replays and Send to Claude record the chair and the sit state per step (`steps[].sit` in clips).
- Console: `minilab.sitter` (mode, chair), `minilab.setChair({x, z, yaw})`.
- Test: `node tests/sit.mjs [runs] [seed]`.

## Decisions
- **Code**: everything sitting is in `js/sit.js` (pure functions + `Sitter` state machine, runs in node). Shared files
  touched minimally: `scene.js` (`EMPTY`: incline/wall moved 10 km away and not drawn, so root gravity, wall run and
  sim statics need no changes), `app.js` (chair mesh, keys, steering hook, sit blend at the end of `finalPose`, chair
  in the recorder), `index.html` (key list).
- **Approach**: the lab drives the NN through its normal input (stick + facing), walking, arrive-slowdown within
  0.9 m, facing the chair's direction in the last metre; behind/beside the chair it first aims at a point beside
  it. Hands over to the sit-down within 7 cm, 10° and 0.3 m/s (or after 3 s within 40 cm).
- **Seated pose** built each frame from the NN pose: pelvis from the NN pelvis rotation at sit start, turned to the
  chair and reclined 6°, 15 cm above the seat; slid forward automatically until the torso capsules (contract
  radii) clear the backrest by 5 mm; spine/neck/head/arms keep the live NN local rotations (idle breathing stays);
  legs by two-bone IK on the NN's own lengths.
- **Feet**: the NN often stops mid-stride (feet 15–30 cm apart fore-aft), so the seated ankles are the start feet
  clamped into a comfort zone (24–42 cm in front of the seat centre, 7–22 cm to each side): a well-placed foot does
  not move. Feet are frozen at sit start (the NN may still finish a step underneath), and each foot that must move
  takes a small lifted step (3–6 cm lift, travel only in the middle 70% of its window), farther foot first.
  Tried and dropped: sliding the feet (25 cm of floor slide), lift equal to the travel profile (still 5 cm slide).
- **Blend**: local rotations slerped NN → seated (smootherstep, 1.1 s), pelvis on a straight line with a 24° forward
  hip hinge peaking halfway, legs re-solved after.

## Merged in
(none)

## Log
- 2026-11-08: v1: chair, Space/Enter, approach, procedural sit-down, tests/sit.mjs. Not pushed.
- 2026-11-08: branch created from `main` (6b043a2).
