# Swim Lab (swim / grab edge / let go / climb) — handoff

Browser lab (three.js 0.170, bundled to one HTML with the GLB inlined) for the UEFN
mannequin swimming, grabbing a boat's edge, hanging, letting go and climbing out.
Prototype only: no Unreal assets, Blueprints or builds were touched.

- **Live page:** https://claude.ai/artifact/1XVrsUnycjZeLJ1SSxAmRj (v36 page; version 37
  of the artifact also carries the source under `src/`).
- **Files on this machine:** `Saved/ClaudeJobs/swimlab/` — `swim_lab_v24.html` … `swim_lab_v36.html`
  (latest = v36) and `src/` (`main.js`, `template.html`, test scripts). `Saved/` is not in git;
  move to e.g. `Tools/swimlab/` before committing. GitHub push from the cloud session was
  refused (Claude GitHub app has no write access to DTSwink/Prophecy).
- **Settings persist** per user (page storage); "Copy settings" exports them. Options panel has a search box.

## Accepted behaviour (Nov 7–8, v24–v36)

| Area | Behaviour |
| --- | --- |
| Let go (arms) | Joint-by-joint crossfade from the hang pose (coasting at its angular velocity) to the live swim pose; one smooth hand offset off the rail (out far enough for the hooked fingers, a little up); exact straight-out hull push measured on the arm. Wrist leaves the grip angle in 0.4 s. Arm angular velocities are one smooth hump, then on the treading curve. |
| Let go (body) | Hips drop on an ease curve: `Let go: body drops over (s)` (1.2), ease-in / ease-out shares (0.5 / 0.5). Hold hands over to free hips over a fixed 0.5 s. |
| Let go + move | Input slides the body first (`slide speed`, 0.45 × swim) plus a small push off the boat; turning and the swim pose blend in during the let-go (turn first). `Let go + move: goes down how much faster` (2×). Steering into the boat treads until the let-go ends. |
| Body levelling | Free placement uses a sampled Tread→Swim levelling table (hips rise only as the pose actually levels); hang upright lean yields as the swim pose blends in. Fixes the hips/head rising while still upright. |
| Turning | Swimmer keeps stroking through turns: `Speed kept in a sharp turn` (0.75). |
| Regrab during let-go | Let-go fades under the new reach (no snap; was up to 39 cm/frame² in v23). |
| Replays | Bottom-right bar: note + **Send replay** → saves the whole input log (dt, wave clock, held dirs, camera heading, Space/B, setting changes) to the page's storage; re-run exactly in the harness (`replaylog.js`, `logtrace.js`, `logjerk.js`). Determinism verified (identical end pose). |

## Verification method

`diag.js` (4 boat spots × swim-in/standstill: approach → grab → hang → let go → regrab → climb;
pops, kinks, pelvis back-and-forth, clipping, head gap, wrist bend, climb checks) must be ALL PASS
before every publish. Plus `armvel.js` (arm angular velocity vs treading), `turnchk.js` (turns and
steering during let-go, limb clipping), `midregrab.js`, `dropchk.js`, `logtest.js` (log determinism).

## Next

Procedural sitting research (ranked techniques, recommended sit-lab plan):
https://claude.ai/artifact/9HzUUJTveYahjqtGqJm7Ew — the mannequin GLB has no sitting clip yet.
