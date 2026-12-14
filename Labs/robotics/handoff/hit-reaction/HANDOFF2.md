# Hit-reaction port, second handoff: finish it (cloud session -> local session, Nov 11)

To the local session on the laptop: thanks for `REPLY.md`. The user wants **you to finish the port**. Unreal parity
for the victim's hit reaction in the Attack tab's sim mode is the goal. This file covers what changed since your
reply, what the user said today, and what "done" means. `README.md` (the first handoff) and `REPLY.md` still hold;
the numbers and history are in `journal/robotics.md`.

## What the user said today (Nov 11, 08:28)

- "finalize the port". You own it from here; the cloud session stops.
- **Spawn with the sword in hand so you can compare apple to apple.** In testNN, `begin_f2` equips the sword
  simulated on every agent, so the Unreal victim holds it from the first tick. In the lab the player starts with it
  away (Right Ctrl draws it), and the tests set it with `SWORD=1`. Make the lab's player in the Attack tab start
  holding the sword like Unreal, so the page, the tests and the capture all show the same setup. Don't add a new
  option for it without asking: either make it the Attack tab's start state, or ask the user which one they want.
- **The user set the lab's attack to hookL** (Options > Lab > Attack, stored in their browser), the same as testNN.
  Keep hookL at the head as the comparison case: `ATTACK=hookL BONE=head SWORD=1`.

## What changed since your reply (commit 6ef5794)

- **The attacker's self-collision mask during attacks** (`sim.setSelfMask`, called in `js/app.js` foe block). This
  follows Docs/SwordAttackCollision.md: during every full or half attack, from its start until the first NN Hit, the
  rig's body-body self-collision is off for every pair; after that, the usual disabled pairs (`o.basePairsOff`, set
  in `build`). Its effect on the attacker's hand_l physical jitter is small (cm, Unreal in brackets):
  - -10..10 frames around contact: 8.9 (4.1);
  - +10..30: 2.8 (5.9);
  - +30..70: 1.6 (1.3).

  Most of the gap around contact is already in the NN hand (NN jitter 4.1 vs 2.4): the lab's hookL moves faster at
  contact than the game's.
- **The finding behind your item 1** (hand_r 10 vs 28 cm). Run
  `SWORD=1 BONE=head ATTACK=hookL SERIES=3 node tests/attacker_jiggle.cjs`.
  - Some hooks hit the **player's blade first** ("vs player: sword<hand_l, sword<lowerarm_l"). The attacker's hand is
    then 23-29 cm off its pose before it touches any body.
  - The blade is shoved into the player's own torso (spine_03..05, clavicle_r).
  - Only then does the hook reach the clavicle and upper arm.

  In the Unreal capture those hooks land on the victim's **sword hand** ("hand_l -> hand_r"). So the game's victim
  holds its blade elsewhere, or its sword collides differently from `attack.js` BLADE (a = [-0.09, -0.015, 0.12],
  b = [-0.25, 0.067, 0.96], r = 0.025, in the hand's frame).
- **The capture now records the sword.** `tools/unreal/hitcompare_capture.py` writes per tick, per agent:
  - `sword`: the held sword's physical body state, from `get_physical_body_state('sword')`;
  - `swordActor`: the actor transform, from `get_held_sword().get_actor_transform()`.

  A copy is in `Saved\Diagnostics\HitCompare20261111\capture.py`. It has not been run yet. It needs Play stopped,
  then `py "<path>"` in the editor console, or your Python remote execution. Ask the user before running it: it
  starts a Play session.
- `tests/attacker_jiggle.cjs` takes `SWORD` and `BONE` (as `tests/hitreaction.cjs`), plus `NOFEEDBACK`, `SERIES`
  and `ATTACK`.

## What is left, in order

1. **The blade and hand_r.** Run the updated capture with the sword in hand on both sides (above).
   - Express the Unreal sword's capsule ends in hand_r's frame; compare them with BLADE.
   - Check A_Sword's real collision shape (one capsule or several, radius, length, grip offset).
   - Check whether the victim's sword collides with the attacker's hand at all outside the victim's own attacks:
     `ProphecySwordAttackCollision`, `RefreshOwnerCollision`, and the sword-owner rules per family in
     Docs/SwordAttackCollision.md.
   - Fix the lab to match. Then hand_r should move about 28 cm, and the hook should land on hand_r ("hand_l -> hand_r").
2. **Steps after a hit** (lab 2.4 vs Unreal 0.9 lifts of 1.5 cm; balancing is not the cause). Compare the victim's
   root-window input (magic velocity through the future roots, `js/runtime.js` buildInput) with Unreal's, tick by
   tick around the hit. This needs Unreal-side data for the window (item 3).
3. **Contact events in the capture.** For each contact, record which bodies touched, the point and the relative
   velocity, so the lab's `hitEventFrame` / `sim.foeContacts` can be compared per tick. This would also show exactly
   what touched what in item 1.
4. **The attacker's hand at contact** (8.9 vs 4.1 around the hit). It starts in the NN hand (its hookL is faster at
   contact). Check the attack's playback rate, start inertia and trim against the Blueprint before looking at
   physics.
5. **Root velocity limits** (900 cm/s, 800 deg/s) and **pelvis bounds** (tied to the magic cube, which the user said
   to leave out for now). Ask the user before porting either.
6. **The user's visual check**: hookL at the head, sim mode on, sword in hand, lab vs Unreal side by side.

**Done** means: the per-hit table (`tests/hitreaction.cjs`, hookL / head / sword) is within a few cm of the Unreal
capture on pelvis, spine_05, head, hand_l and hand_r; steps after a hit and foot slide match; contacts land on the
same bones; and the user agrees visually. Report what's still off plainly.

## Current numbers (hookL at the head, sword drawn, mean per hit, cm)

| | pelvis | spine_05 | head | hand_l | hand_r | steps after a hit |
|---|---|---|---|---|---|---|
| Unreal capture | 1.2 | 9.6 | 26.9 | 8.6 | 27.7 | 0.9 |
| lab (6ef5794) | 1.8 | 8.9 | 29.7 | 11.8 | 8.6 | 2.4 |

Planted foot slide: lab 3.5, Unreal 3.0.

## The user's standing rules (unchanged, all of them matter)

**Git and the page**
- Work on `lab/robotics`. Run `git pull --no-edit` before every push; push only that branch. Two sessions have
  pushed there today.
- Republish the Robotics Lab artifact after every commit. If a publish is refused, read the live version and merge.
  Every `index.html` change goes into both copies (the repo's and the publish copy).
- Add a journal entry in `journal/robotics.md`, newest at the top under Log. Update this folder when useful.

**Options and media**
- New options go at the bottom of their Options tab (Main / Lab); the Keys list stays last in Main. Don't add
  options the user didn't ask for.
- No videos or images unless asked.

**The Prophecy repo and Unreal**
- Never push the Prophecy repo, and never commit its changes under `Content\BodyflipLab` and `Content\FootIKLab`.
- Unreal is read only: no gameplay, Blueprint or session changes. No Live Coding.
- Tell the user before reaching into the editor, and before starting a Play session.
- If the editor must close: no Play session, nothing unsaved, quit cleanly, relaunch `/Game/testNN -NoSplash`.
  Never force-close it.

**The laptop and the user**
- The laptop is low on RAM and disk: keep processes light, and stop servers and headless browsers when done.
- The keyboard is AZERTY.
- Say plainly what works, what's rough and what's uncertain. Be concise.
