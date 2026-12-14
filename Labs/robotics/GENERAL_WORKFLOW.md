# General Workflow

Read this first. It applies to every agent working in this repo, whatever experiment you were spawned for.
When I say **GW**, I mean this file (General Workflow).

## What this repo is

`DTSwink/MiniLab` (private) holds the **MetaLab**: lightweight realtime browser labs for my Unreal 5.7 game
**Prophecy**. Ideas (foot IK, jumps, wall runs, sitting, …) are prototyped here first, and ported to Unreal only
when I ask. The lab runs the game's NN locomotion in the browser, with an optional sim mode (the game's physical character in
Jolt).

Several agents work here at the same time, each in its own session, each on its **own branch**. Sessions don't share
a machine or a conversation: this repo is the only thing you have in common, so everything another agent (or a
future you) needs must be in it.

## Branches

- **`main` is the shared base.** It holds the MetaLab as it was when experiments branched off, plus the main
  journal. You start from it; you **never commit or push to `main`** unless I explicitly ask you to. Only the
  **main keeper** (below) works on `main`.
- **One branch per experiment**, named `lab/<short-name>` (for example `lab/ik-jumps`, `lab/sitting`). Create it
  from the latest `main` when you start, and work only there.
- **Never push to another agent's branch** (the main keeper's merges of `main` are the only exception), never
  force-push, never rewrite history that's already pushed.
- Branches stay separate by default. **Nothing is merged unless I ask.** When I say something like "bring in the
  wall run from `lab/ik-jumps`", fetch that branch, merge it into **your** branch, resolve conflicts with care
  (understand both sides; don't just take yours), check the lab still runs, commit, and note it in your journal.
- **"Merge main" means: bring `main` into your branch** (`git fetch origin main`, then `git merge origin/main` on
  `lab/<name>`), never the other way. Resolve conflicts keeping both sides, run the tests, commit, push your branch,
  republish your page, and note it under **Merged in**. `main` itself doesn't change. Putting your branch into
  `main` happens only when I say so explicitly (e.g. "merge robotics into main").
- To see what other experiments exist: `git fetch origin` then `git branch -r`, and read
  `journal/<name>.md` on that branch (`git show origin/lab/<name>:journal/<name>.md`).

## Commit often, push your branch every time

- **Commit after every meaningful step** (a working state, a fix, a journal update) and **push your own branch
  right away**: `git push -u origin lab/<name>`. It's safe (nothing gets merged unless I ask, a mistake is undone
  with `git revert`), it keeps your work if the session ends, and it keeps the session's automatic "unpushed
  commits" check quiet. Commit messages say what changed and why, in plain words.
- **Before every push, `git pull --no-edit`**: the main keeper may have merged a new `main` into your branch. If it
  brought changes, check the lab still runs and republish your page after pushing.
- **Never push `main` or anyone else's branch** unless I name it.
- **Don't talk about pushing** in your replies: it just happens.
- Before pushing from a shallow clone, `git fetch origin` first (a stale shallow clone can be rejected).

## Journals

- **`journal/MAIN.md`** (on `main`) describes the base: what the lab is, how it's built and run, the controls, the
  code layout, and known limits of the base. Read it before you change anything. Only updated when `main` is.
- **`journal/<name>.md`** on your branch is **your** journal (`<name>` = your branch name without `lab/`). Create it
  as your first commit. Keep these sections current, and add dated log entries below them:
  - **Goal**: what this experiment is for, in my words where possible.
  - **State now**: what works, what's rough, what's next. Rewrite it as things change; don't just append.
  - **How to run / try it**: exact steps, keys, scenes, toggles.
  - **Decisions**: what you chose and why, including what you tried and dropped.
  - **Merged in**: which branches you merged and when.
  - **Log**: short dated entries, newest first.
- Write it so a fresh agent can pick up your branch with nothing else.

## Where things live

- The lab code is at the repo root (see `journal/MAIN.md` for the layout). Keep experiment-specific code in clearly
  named files or folders, and change shared core files (NN runtime, recorder, controls, HUD) only when your
  experiment needs it: it keeps later merges clean.
- **No Unreal content** in this repo, no LFS, no huge binaries, no recorded clips, logs or build output. NN weights
  the lab needs are fine.
- **What I see is always up to date:** I look at your branch's lab as an **artifact page** in the Claude app. Keep
  one page per branch (title it after the lab, e.g. "Sitting Lab"), put its link at the top of your journal, and
  **republish it after every commit**, so it always matches your latest commit. How to publish it (files, Jolt,
  clip storage): `journal/MAIN.md`, How to run it. The repo is the source of truth: change code in the repo,
  commit, then republish. Pushing only updates GitHub; it does not change what I see. Don't copy the lab onto my
  computer unless I ask.
- The Prophecy project has its own git repo: **never push it**, and never commit the existing changes under
  `Content\BodyflipLab` and `Content\FootIKLab`. Porting to Unreal happens there, only when I ask.

## How I work and what I expect

- **AAA feel above all.** Performance numbers I mention (like "50 µs") are guides, not hard caps.
- **Detect problems before fixing them**: measure and monitor (hitches, pops, foot slide, penetrations, frame
  cost), and show the numbers. Don't rely on still images to judge motion; stills can't approve motion.
- **No videos unless I ask**, and **don't open or send images unless I ask**: they open on top of my lab page in the
  app. Check things with numbers and page text instead.
- **Replay works like a movie**: it replays exactly the frames drawn live, nothing recalculated. Keep the recorder,
  rewind, trim handles and Send to Claude working in your branch. The trim handles move independently: moving one
  never moves the other.
- **STC** means **Send to Claude**, the button in replay mode. "STC 4" or "snapshot 4" is the clip I sent as
  snapshot #4 (how to read it: `journal/MAIN.md`, Send to Claude).
- **TDD** means **toggleable dropdown**: a section that opens and closes when clicked (like "Thresholds per group"
  in the Robotics Lab's Options).
- I use an **AZERTY keyboard**: Z Q S D to move, Shift to run. Keep the existing controls unless I agree to a change.
- **The Options panel has two tabs at its top: Main and Lab.** **Main** holds the MetaLab's own options, the ones
  that exist on `main` (the same in every lab); **Lab** holds the options of this lab's own features. Every option
  a specialised lab adds goes in its Lab tab, never in Main (only the main keeper adds to Main, when `main` gets a
  new option). On `main` the Lab tab is empty.
- **New options go at the bottom of their tab.** When I ask for a new option, append it after everything already
  in that tab, so it stays in the order I asked for things (oldest at the top, newest at the bottom). Don't slot it
  into an earlier section or reorder existing ones. The Keys list stays last in the Main tab and lists every key,
  the lab's included.
- **Ephemeral lab "<name>"** (**EL**, e.g. "EL wall test"): when I ask for an ephemeral lab with a name, add a new tab
  named that in the **top left corner of the 3D viewport**, drawn over the view itself. **Not in the top bar** (the
  strip with Reset, speed, etc.): the tab always sits on the viewport's top left corner, with the HUD text moved below
  it so both stay readable. Clicking it spawns one particular scene and setup, built to work out one specific thing.
  It's temporary: once that feature is done, remove the tab and its scene.
  Options I ask for in an EL stay in that EL: they show only while it is open, they are never added to main or
  to the other labs (so they don't clutter them), and they go away with the EL.
- **Randomness is a seeded stream.** When I ask for something random, draw it from a seeded random stream (not
  `Math.random`), and restart that stream on reset: every reset replays the same sequence of random values, unless
  I say otherwise.
- My laptop is **low on RAM and on space on C:**. Keep processes light; don't leave servers or duplicates running.
- If the Unreal editor must be closed for something: check no Play session is running and nothing is unsaved, quit
  cleanly, then relaunch `/Game/testNN -NoSplash`. Never force-close it.
- Tell me plainly what works, what's rough, and what you're unsure about.

## Frame-locked time (every lab, every simulation)

The labs keep time like Prophecy in Unreal (`DefaultEngine.ini`: `bUseFixedFrameRate=True`, `FixedFrameRate=60`):
- **One presented frame = exactly 1/60 s of game time**, at every speed. Nothing that simulates
  (NN, sim mode, robots, cubes, the bar, root gravity, wall run, IK smoothing, the camera) advances by measured real
  time.
- **Capped at 60 fps**: on a faster display a frame waits for its due time.
- **Speed = the fps cap** (the top bar's speed select: 60, 30, 15 or 6 fps); the
  game slows down because fewer 1/60 s frames are presented, never by shrinking a frame's time step. Only the
  viewer's own tools (the free cam's movement, a mouse-driven editor) run in real time.
- **No catch-up**: a frame that takes longer than 16.7 ms makes the game run slower (slow motion). Never keep a bank
  of real time (an accumulator) to run extra steps and stay real time: under load that stacks several steps into
  one frame and the frame rate collapses (benchmark 2026-11-10: with 8 or more agents, frame-locked kept 2 to 5
  times the fps).
- **30 Hz things tick every other frame** (the NN, robot policies); the frame in between interpolates.
- **Physics: 240 Hz in one shared world**: every frame's 1/60 s is split into four 1/240 s Jolt steps. A robot runs
  its policy every other frame and spreads its physics substeps evenly over the frames. A 60 Hz mode (one step per
  frame) exists only to compare with today's Unreal.
- **Every moving Jolt body is Discrete** (no LinearCast / CCD, as Unreal's character admission requires), and
  dynamic rather than kinematic where it can be (the bar is a heavy body driven to a target angular velocity).
  Static scenery stays static. This keeps islands eligible for pair substeps (more steps for one island only).
- **Replay** shows one recorded frame per presented frame (so it slows with the fps cap too).
- Node tests and benchmarks advance by 1/60 s per frame too.

## In medias res (every lab)

The top bar's loop, **start – end** and its box: at the end frame (the frame counter's, top left, 60 a second since
the last reset) the run goes back to the start frame. Typing a start frame F the run has reached starts the loop from
F: **the whole lab as it was at the end of frame F**, the run's keys replayed from there (Play keys), out of replay,
playing. A frame not reached yet does nothing (a 1 s note). F is kept across reloads, so after a code change the
loop starts again from F's kept state: work on F80-F90 without anything before F80 changing.
- **Register every piece of state your lab adds** with `medias.part(name, save, restore, ready)` (`js/medias.js`):
  everything a later frame reads (springs, timers, phases, flags, seeded random streams, a second agent, ...).
  `save()` returns plain data (numbers, arrays, typed arrays, plain objects); `restore(d)` puts it back. What is not
  registered is not restored, and the loop drifts from F on.
- **Jolt worlds**: `joltSave` / `joltRestore` (the engine's own state recorder: bodies, joints, contacts, bit exact).
  A body or constraint created while the lab runs must exist again before restoring: give bodies a chosen ID
  (`createBodyWithID`) and recreate them from your saved part first (`js/sim.js` does it for the cubes).
- **Your own simulation keys** go into `SIM_KEYS` (recorded and replayed with Play keys); what they toggle (a mode, a
  switch) into your part, and into `keyInit` for replays from frame 0.
- Check it: loop a stretch where your lab does its thing and compare every looped frame with the first pass (the
  base's own check: each looped frame bit-identical to the run, also after a reload).
- A reload (or the page coming back) waits for the kept frame and starts the run at F: no frame from 0 is played
  first. If a part cannot restore it (it throws), the run starts from frame 0 with a note: register what is missing.
- What Jolt's state recorder does **not** keep, and what a restore must rebuild first (learnt on lab/robotics):
  - **bodies**: only bodies in the world are saved, and a restore needs each one to exist under the same ID. A chosen
    ID (`createBodyWithID`) also pushes every lower unused index onto Jolt's free list, so any body made *after* one
    (even one made by an asynchronously loaded part) gets a history-dependent ID: give those chosen IDs too.
  - **constraints** are restored by their place in the list, and `RemoveConstraint` moves the last one into the hole:
    a lab that adds / removes constraints while it runs must rebuild that exact order before restoring (lab/robotics:
    `Sim.addC / remC` mirror the list; `restoreState` removes all and adds them back in the kept order).
  - **settings**: motor settings (springs, force limits), joint limits, translation limits, object layers, collision
    groups, shapes. Keep them in your JS state and put them back before `joltRestore`.
  - `js/capture.js` (generic part data): it copies a set of objects field by field (class instances restored in place,
    shared references kept, Jolt / three.js objects and functions left alone, a seeded stream through its
    `getState / setState`), so a part is `capture.save({ ... })` / `capture.restore(d, { ... })` instead of a list of
    fields; name what is configuration, not state (options, models) in its skip test, and pass the Jolt module
    (`makeCapture(skip, J)`): a Jolt object captured as data gets the old world's pointer written back into it.

## Decisions that apply to every lab (2026-11-11)

- **The labs are the reference, not today's Unreal build.** No back-compat with the current game: the game will be
  rebuilt from the labs at the end (the port comes last). That rebuild keeps Unreal's `ProphecyJolt` plugin layer
  and the robot-crowd benchmark's gains (batched NN inference, Shipping Jolt, its cheaper safety-check patch, 7
  workers), and builds the plugin with `CROSS_PLATFORM_DETERMINISTIC` on, so the game matches the labs bit for bit.
- **One world at 240 Hz**: all physics, characters and robots, in one shared Jolt world at 240 Hz (Frame-locked
  time above). 60 Hz stays only as a mode to compare with today's Unreal.
- **The clock doesn't change**: frame-locked, 1 frame = 1/60 s, 60 fps cap, no catch-up (Frame-locked time above).
- **One engine: the game's own Jolt.** `vendor/jolt.mjs` is Prophecy's patched Jolt 5.6.0, double precision,
  cross-platform deterministic, in WebAssembly (`vendor/provenance.json`; `tools/jolt/build_jolt.ps1` rebuilds it).
  Load it only through `js/jolt.js` (`loadJolt()`): no fallback to any other build, since a different engine would
  silently change the physics. Every position argument is a `J.RVec3` (body creation, `SetPosition*`,
  `MoveKinematic`, SixDOF `mPosition1/2`...): in double precision a `Vec3` there reads garbage silently. A
  constraint removed from the system is freed unless you `AddRef()` it first. Published pages publish
  `vendor/jolt.mjs` with them (`journal/MAIN.md`, How to run it).

## The main keeper

One agent, in its own session, is the **main keeper**: it changes `main` (only what I ask) and keeps every
experiment branch up to date with it, so I never have to prompt the experiment agents one by one.

When `main` changes:
1. Commit on `main`, update `journal/MAIN.md` if the base changed, and push `main`.
2. For each experiment branch (`git fetch origin` then `git branch -r`, every `origin/lab/*`, listed again every
   time: labs are added along the way): check it out, merge
   `origin/main` into it (`git merge --no-edit origin/main`), check the lab still loads with no errors (headless),
   add a line to that branch's journal under **Merged in**, commit and push the branch.
3. Republish that branch's lab page from the merged branch: its link is at the top of the branch's journal (or in
   the list below). Read the page with the artifact tool first, then publish the branch's `index.html` with the
   changed files to that page's link (published files you don't send are kept). Never create a second page for a
   branch.
4. Conflicts: resolve them the way the branch's agent would (read its journal; keep its experiment's behaviour and
   take `main`'s fix). If you can't tell which side is right, don't push that branch: tell me which branch, which
   files and why.
5. Tell me in a few lines what changed on `main` and which branches and pages are updated.

The main keeper never changes experiment code beyond resolving a merge, and never touches the Prophecy repo.

Lab pages (each branch's agent keeps its own link at the top of its journal; add new ones here when you see them):
- `lab/physics` (IK, jumps, bodyflips): MiniLab, https://claude.ai/artifact/5UKFVKuYcbb54SWpPXfXJv
- `lab/sitting`: Sitting Lab, https://claude.ai/artifact/CXs8GC3zm9mPye83zRnZHZ
- `lab/swim`: Swim Lab (archived), https://claude.ai/artifact/1XVrsUnycjZeLJ1SSxAmRj
- `lab/robotics`: Robotics Lab, https://claude.ai/artifact/7oTwRyJuYvYUxVufHYKzbC
- `lab/village`: Village Lab, https://claude.ai/artifact/YFb94njXNEascoXsd6GPS5
- `lab/throw` (thrown sword and spear piercing): no page yet

## Starting a new experiment (checklist)

1. Clone this repo, then run `git config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'` once (session
   clones only follow `main`; without this your pushed branch keeps looking unpushed). Read this file and
   `journal/MAIN.md`.
2. `git switch -c lab/<name> origin/main`.
3. Create `journal/<name>.md` with the goal I gave you, commit it and push the branch.
4. Publish the lab as your artifact page and put its link at the top of your journal.
5. Work in small steps: after each one commit, `git pull --no-edit`, push your branch and republish the page,
   keeping your journal's **State now** current.
