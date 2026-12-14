# General Workflow

Read this first. It applies to every agent working in this repo, whatever experiment you were spawned for.

## What this repo is

`DTSwink/MiniLab` (private) holds the **MetaLab**: lightweight realtime browser labs for my Unreal 5.7 game
**Prophecy**. Ideas (foot IK, jumps, wall runs, sitting, …) are prototyped here first, and ported to Unreal only
when I ask. The lab runs the game's NN locomotion in the browser with no physics engine.

Several agents work here at the same time, each in its own session, each on its **own branch**. Sessions don't share
a machine or a conversation: this repo is the only thing you have in common, so everything another agent (or a
future you) needs must be in it.

## Branches

- **`main` is the shared base.** It holds the MetaLab as it was when experiments branched off, plus the main
  journal. You start from it; you **never commit or push to `main`** unless I explicitly ask you to.
- **One branch per experiment**, named `lab/<short-name>` (for example `lab/ik-jumps`, `lab/sitting`). Create it
  from the latest `main` when you start, and work only there.
- **Never push to another agent's branch**, never force-push, never rewrite history that's already pushed.
- Branches stay separate by default. **Nothing is merged unless I ask.** When I say something like "bring in the
  wall run from `lab/ik-jumps`", fetch that branch, merge it into **your** branch, resolve conflicts with care
  (understand both sides; don't just take yours), check the lab still runs, commit, and note it in your journal.
- To see what other experiments exist: `git fetch origin` then `git branch -r`, and read
  `journal/<name>.md` on that branch (`git show origin/lab/<name>:journal/<name>.md`).

## Commit often, push only when I tell you

- **Commit locally after every meaningful step**: a working state, a fix, a journal update. Commit messages say
  what changed and why, in plain words.
- **Push only when I tell you to**, and only your own branch (or `main` when I explicitly say so).
- Keep in mind, and remind me when a lot is unpushed: your session's machine is temporary and can be reclaimed when
  the session idles or ends, and anything not pushed is lost with it. A merge I ask for in another branch also only
  sees what has been pushed.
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
- **What I see on my laptop is always up to date:** if your session can reach my computer, copy your branch's lab
  to `C:\Users\singerie\Documents\Unreal Projects\Prophecy\Labs\<name>\` (your own folder; `main` is
  `Labs\MiniLab`) **after every commit**, so the lab I open always matches your latest commit. Never overwrite
  another branch's folder. Its clips go under `Saved\Labs\<name>\clips\`. The repo, not that folder, is the
  source of truth: always change code in the repo first, commit, then copy. Pushing only updates GitHub; it does
  not change what I see.
- The Prophecy project has its own git repo: **never push it**, and never commit the existing changes under
  `Content\BodyflipLab` and `Content\FootIKLab`. Porting to Unreal happens there, only when I ask.

## How I work and what I expect

- **AAA feel above all.** Performance numbers I mention (like "50 µs") are guides, not hard caps.
- **Detect problems before fixing them**: measure and monitor (hitches, pops, foot slide, penetrations, frame
  cost), and show the numbers. Don't rely on still images to judge motion; stills can't approve motion.
- **No videos unless I ask.**
- **Replay works like a movie**: it replays exactly the frames drawn live, nothing recalculated. Keep the recorder,
  rewind, trim handles and Send to Claude working in your branch.
- I use an **AZERTY keyboard**: Z Q S D to move, Shift to run. Keep the existing controls unless I agree to a change.
- My laptop is **low on RAM and on space on C:**. Keep processes light; don't leave servers or duplicates running.
- If the Unreal editor must be closed for something: check no Play session is running and nothing is unsaved, quit
  cleanly, then relaunch `/Game/testNN -NoSplash`. Never force-close it.
- Tell me plainly what works, what's rough, and what you're unsure about.

## Starting a new experiment (checklist)

1. Clone this repo, read this file and `journal/MAIN.md`.
2. `git switch -c lab/<name> origin/main`.
3. Create `journal/<name>.md` with the goal I gave you, and commit it.
4. Work in small steps; commit after each one, keeping your journal's **State now** current. Push when I tell you.
