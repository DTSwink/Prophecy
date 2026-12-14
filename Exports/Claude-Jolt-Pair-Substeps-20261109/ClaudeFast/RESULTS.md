# Faster two-fighter substeps (continues Codex's rejected candidate)

November 9, 2026. Native lab only: nothing installed in Unreal, no project Jolt
source, DLL, Blueprint, map or training touched. Built and measured on a 2-core
Linux VM (clang, Release, asserts on). **The i5-12450H numbers still have to be
measured** (see "Run it on the i5").

## Result

Same physics as the candidate, bit for bit. Much less extra cost. Extra cost here
means promoting 2 of the fighters, measured against the ordinary one-step world.
The two worlds run in one process and take turns frame by frame (`paired`), so
host noise hits both alike. Each run times 900 frames.

| 100 rigs (2,300 bodies), 2 selected | One step | Candidate extra | This version extra |
|---|---:|---:|---:|
| Single thread | 6.9–7.2 ms | +1.49 ms (+20.6%) | **+0.39 ms (+5.7%)** |
| 1 worker + caller | 5.2–6.0 ms | +2.21 ms (+42.5%) | **+0.52 ms (+8.6%)** |
| 1 worker + caller, contact listener | 6.2–6.3 ms | +2.76 ms (+43.5%) | **+0.45 ms (+7.1%)** |

Holding the selected pair fixed and varying the crowd size (single thread):

| Crowd | 25 rigs | 50 rigs | 100 rigs | 150 rigs |
|---|---:|---:|---:|---:|
| Candidate extra | +0.52 ms | +0.81 ms | +1.49 ms | +2.30 ms |
| This version extra | +0.35 ms | +0.36 ms | +0.39 ms | +0.43 ms |

Each extra microstep now costs ~0.10–0.15 ms, whatever the crowd size. The last
one can reach ~0.2 ms because it includes the end-of-update work. That is about
what simulating two 23-body rigs costs: the solver, plus collision against the
floor and each other. The candidate's extra steps cost 0.3–0.9 ms each and grew
with the crowd.

On the i5 the one-step world parallelizes over 7 workers (3.54 ms), but the
microsteps are serial. So the relative cost there will be higher than in the
single-thread column. A rough expectation, to be checked: +0.3–0.5 ms, i.e.
about +10–15% instead of +80%.

## What was slow (profiled, per extra step)

The Jolt profiler gave per-job exclusive times, single thread, crowd of 100. The
candidate's three extra steps cost 2.0 / 2.0 / 1.8 ms profiled. This version's
cost 0.19 / 0.15 / 0.15 ms. `Evidence/profile-*.jsonl` holds the per-job rows.

- **About 2,250 one-body islands of outsiders, every extra step.** Island
  building, sorting, position solve and bounds checks ran for every active body,
  then skipped them. This was the biggest item.
- **Copying the outsiders' contact cache every extra step.** The carry sorted and
  copied ~2,300 pairs, about 0.2 ms each time, three times per frame.
- Scans of all joints and all active bodies in every stage, before filtering.
- On a thread pool: waking workers for ~20 tiny jobs per extra step.

## What changed (`delta-vs-candidate.patch`, 13 files)

1. **Selected bodies first.** Before the first extra step, the selected bodies
   are swapped to the front of Jolt's active body list (`BodyManager::
   SelectiveBeginFront`). Every per-body stage of an extra step only goes through
   that block: gravity, collision queries, islands, integration, position solve
   and bounds.
   - A selected body that wakes during an extra step joins the block.
   - The original order is restored at the end of the update.
   - The outsiders' force buffers are cleared there too, as the candidate cleared
     them at the last step.
2. **Selected joints listed once.** The first step records the joints that touch
   a selected body. The extra steps use that list instead of scanning every joint.
   Enabled state is still re-checked each step.
3. **Contact cache without copies.**
   - The first step's cache stays as it is, holding the deferred outsider pairs.
   - The extra steps pass only the selected pairs between two other caches.
   - At the end of the update, the last extra step's pairs replace the selected
     pairs in the first step's cache. That costs O(selected pairs), once.
   - Contact-removed callbacks only walk selected pairs.
   - `WereBodiesInContact` still sees the outsider pairs during the extra steps.
4. **Extra steps as one serial chain.** `MicrostepJobSystem` runs the extra steps'
   jobs one after another, in the thread that finished the previous step. They
   don't go through the pool. Each job runs after the previous job returns, not
   nested inside it, so Jolt's body-access asserts stay valid.
5. The extra steps no longer depend on there being any joints. That case used to
   fall back to the slow path.

`pair-substeps-fast.patch` is the whole feature against `BaselineSource`
(candidate + this), with line endings ignored. `JoltOverlay/` holds the full
changed files.

## Physics checks: all identical to the candidate

- Codex's accepted evidence is reproduced exactly:
  - all 17 lines of `interaction-accepted.jsonl`, including selected pair =
    global four-step and the boundary rollout digest;
  - all 36 lines of `impacts-accepted.jsonl`;
  - the crowd probes.
- Every output of the old candidate and of this version is byte-identical, on 0,
  1 and 3 worker threads.
- New checks:
  - **Late activation.** A sleeping selected box is hit during an extra step, and
    another during a first step. Both equal global four-step exactly. An outsider
    variant also runs clean.
  - **Contact events.** Added / persisted / removed events, compared as a sorted
    set per frame, with and without outsiders. They are identical to the
    candidate, and identical to global four-step when everything is selected.
  - **Determinism across threads.** Trace digests are identical on 0, 1 and 3
    worker threads.

There are no new physics tradeoffs. Outsiders get the same real-mass, one-tick
deferred contact as before: no infinite mass, no third-actor promotion, no
contacts removed.

## Costs and limits added

- **Memory:** one more contact cache, the same size as each of Jolt's two existing
  ones. That is about 4.5 MB at the harness's 32,768 pairs / 16,384 contacts, and
  it scales with the limits the game passes to `PhysicsSystem::Init`. It is
  allocated the first time a pair is promoted.
- **Joints enabled mid-update:** a selected joint that a step listener enables
  *during* an update is picked up from the next update (the candidate re-scanned
  every step). Disabling one still takes effect immediately.
- **Serial extra steps:** game step listeners also run serially during the extra
  steps.
- **Same supported domain as `PairPromotion`:** discrete rigid bodies, sleeping
  off, no soft bodies, no CCD.
- **Not tested on MSVC.** Jolt builds with `/Wall /WX` there; the code compiled
  cleanly with clang and asserts on.

## Run it on the i5

From the export folder, with VS2022 + CMake:

```powershell
./ClaudeFast/Build.ps1 -BuildDirectory C:/somewhere/new-empty-dir
$exe = 'C:/somewhere/new-empty-dir/cmake/Release/PairSubstepLab.exe'
& $exe interaction   # correctness; compare with Candidate/Evidence/interaction-accepted.jsonl
& $exe               # impacts; compare with Candidate/Evidence/impacts-accepted.jsonl
& $exe paired 7      # the main number: one step vs pair, interleaved, 7 workers
& $exe crowd 7       # Codex's original six-trial format
```

`Build.ps1` copies `Candidate/JoltSource` into the build folder and overlays
`JoltOverlay`. It never deletes anything. Options for `paired`:
`$env:PAIRLAB_LISTENER=1` adds a contact listener, and `$env:PAIRLAB_RIGS=50`
changes the crowd size (the pair stays 2). Run one benchmark at a time.

## Not done

- No Unreal port. That needs the repository's current `ProjectJournal.md` and
  `AGENTS.md`, a normal dependency rebuild (no Live Coding) and the integration
  contract in `Candidate/HANDOFF.md`, which is unchanged.
- No robot-policy or gameplay-visual sign-off. The boundary rollout still
  diverges from uniform stepping exactly as before.
