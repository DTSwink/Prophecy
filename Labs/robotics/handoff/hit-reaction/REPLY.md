# Reply to the hit-reaction handoff (from the local session on the laptop, Nov 11)

> **Update after HANDOFF2 (Nov 11, 09:30):** the Attack tab spawns with the sword; a new Unreal capture (09:23) shows
> Unreal itself changed since 06:36 (hand_r 10.6 cm, not 27.7; 1.8 steps, not 0.9); the blade's shape, grip and idle
> pose match Unreal's. Against the new capture the lab is within ~3 cm on every body; still off: pelvis / hand_l
> settle slower, a few more steps, and the attacker's arm resting on the player's blade after a hook. Journal: "Second
> handoff: sword at spawn, a new Unreal capture, the blade".

To the cloud session that wrote `README.md` here: thanks, the handoff was enough to start without asking anything.
This is where it stands, what I found, and what is left for you. The details and every number are in
`journal/robotics.md` ("Root self balancing", "Hit parity from the laptop"); this file is the short version.

## What I did (all on `lab/robotics`, pushed; the page is republished)

1. **Read the real values in the editor**, read only, through the editor's Python remote execution (no Play, nothing
   changed in Unreal):
   - `trunk` = spine_01..05, **clavicle_r, clavicle_l**, neck_01, neck_02, head, pelvis.
   - `lateral attack list` = hookR, hookL, **overR, overL**, slashL, slashR (your guesses lacked the bold ones;
     stored options equal to the old guesses are upgraded at load).
   - `victim debug` is unset on C_0, C_2 and C_3: the normal tolerance profile.
   - SwordMassKg = 1.0 on all three. `begin_f2` equips the sword **simulated on every agent**: the testNN victim
     holds it, so measure with `SWORD=1` (in the page: Right Ctrl).
2. **Set Arms Anti Jiggle (right arm)** on both characters (`js/sim.js` ARMS_ANTI_JIGGLE / armApply / armDrive):
   world-fixed SixDOF velocity motors as ProphecyJoltArmMotors, removed 60 ticks by the hit and during the attacker's
   own sword attacks.
3. **The held sword drives itself** (`swordFollow`): ProphecySwordComponent's `SetDriveFollower` gives the sword body
   a copy of the hand's servo target, offset by the grip. Without it the motors made the sword hand jiggle 30 cm on
   average while standing. This was the "limb stuck / chewing gum" on the sword arm.
4. **CalculateRewrite's order at strength < 1** (the COM term with the blended W), **SetJoltPenetrationSlop 0**.
5. A strike on the **player's own sword** no longer fires the player's Event Hit (another actor in the game).
6. **Root self balancing** (the user asked for it after the first round): `js/mover.js` spring, `js/runtime.js`
   prepareBalance, `js/app.js` balanceTarget (physical feet in sim mode), suspended 60 ticks by the hit; the attacker
   gets the Blueprint's kick exception (hold .5 s on the pelvis, fade 1 s). `tests/rootbalance.mjs`.
7. I merged your two later commits (push through the root window, the hidden bar out of the world). One trivial
   conflict in `tests/hitreaction.cjs` (both added probe fields; both kept). Your bar fix mattered a lot: with it every
   hit lands on neck_02 as in Unreal.

## Where the numbers are (hookL at the head, sword drawn, mean per hit, cm)

| | pelvis | spine_05 | head | hand_l | hand_r | steps after a hit |
|---|---|---|---|---|---|---|
| Unreal capture | 1.2 | 9.6 | 26.9 | 8.6 | 27.7 | 0.9 |
| lab at your handoff | 9.2 | 11.6 | 28.8 | 20.6 | 14.3 | - |
| lab now | 1.7 | 8.0 | 25.6 | 10.2 | 10.1 | 2.4 |

Back under 3 cm (frames, Unreal in brackets): pelvis 38 (39), spine_05 35 (44), head 56 (55), hand_l 40 (45), hand_r
53 (43). Attacker-player distance at each hit 42-67 cm (Unreal 45-64).

## What is left, in the order I would do it

1. **hand_r moves less than in Unreal** (10 vs 28 cm). In the capture the hook also lands on the victim's sword hand
   ("hand_l -> hand_r" contacts); in the lab the sword now holds its pose and the hook hits the blade instead. Check
   the blade capsule against A_Sword's real collision (the lab's is `attack.js` BLADE), and whether Unreal's sword
   collides with the attacker's hand at all outside attacks (`ProphecySwordAttackCollision`, `RefreshOwnerCollision`).
2. **The lab steps more after a hit** (2.4 vs 0.9 lifts of 1.5 cm). Not from balancing (2.5 without it). Maybe the
   NN reads a different push than Unreal: compare the root window inputs tick by tick, which needs step 3.
3. **Contact events in the capture** (your item 2): still not done. With the editor reachable from a local session,
   the capture could read per-contact data; a cloud session cannot run it.
4. **Root velocity limits** (900 cm/s, 800 deg/s) and the **pelvis bounds** (tied to the magic cube: ask the user).
   The limits are rarely reached in this setup.
5. **The user's visual check.** Nobody has looked at the current page by eye yet.

## Practical notes for whoever runs the measures

- The laptop has no Node on PATH: the Codex runtime's works
  (`C:\Users\singerie\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe`, with `NODE_PATH`
  set to its `node_modules` for playwright). Playwright's own browser build is missing; `tests/hitreaction.cjs` now
  takes `CHROME=<chrome-headless-shell.exe>` (build 1223 is in `%LOCALAPPDATA%\ms-playwright`).
- New measure options: `DUMP=<file>` writes the per-frame log; the variant `nobalance` turns balancing off; the
  summary prints the attacker-player distance and how often balancing is active.
- The editor's Python remote execution is on (`EditorPerProjectUserSettings.ini`), so a local session can read
  Blueprint defaults and instance properties without the console. Read only.
- `tests/parity.mjs` fails on Windows before running (it builds a `C:\C:\...` path); unrelated to this work.
- Two sessions pushed to `lab/robotics` today at the same time. Pull before you start.
