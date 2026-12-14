# Shared 60 Hz locomotion and recovery training
**November10 stopped shared-run recovery complete.** User requested leave pod stopped. Downloaded latest persistent loco361166 SHA469e6735da460866cc63520c03fa72a5ee592ec0a3cca8fa430efb237ab33981 and getup184130 SHAb83b52910253eb11da13cc66b2d93ef1f89f18b7742538d344f6ee2f1c522116 to Saved/TrainingBackups/20261110-stopped; SHA/ZIP verified. Restored45loco and37getup missing checkpoint replay captures plus genuine saved episode/test_seconds and reward/test evaluation points into local run event streams. HTTP8021 verifies latest361166/184130 with20rows each. Full training loss/failure-rate event gap remains: checkpoint archives do not contain those events. No fabricated metrics, no pod restart. Per-branch stopped-history-recovered.json and stopped-recovery-latest.json receipts.

**November 10: standing-pose cost x5 LIVE and VERIFIED.** Recovery20261110_015714_getup60_standing_pose_x5_1024 (PID10139) resumed latest168829_final, SHA3ad743c2d5fd9e8dd01b9d322856c48be410d67fc8a9604dbb24916b14735a5b, preserved locally and independently read back from persistent storage. User confirmed perturbed/perturbed+ standing-pose MSE weight10->50; this is the sole environment setting change. Normal rows, AE/foot/pelvis/thigh costs, terminal rewards, speed caps, proportions and physics unchanged. Their percentage of combined cost can decrease because pose cost increased; no recalibration requested.

Full1024 two-update validation passes: exact5x pose cost and corresponding reward subtraction, normal rewards and other costs unchanged. Initial comparison mistakenly advanced AE history between evaluations; corrected test freezes history for identical-state comparison, no production-code change. Production restored optimizer/normalizer, advanced168840 at9802transitions/s; new168830 checkpoint independently readback-verified SHA23321600337778270d2f705fc706022c6e2a8958db96122821cace5eb2771870. All18perturbed published rows independently reconstruct weight50cost from recorded body/target positions; full20-row replay verified viaHTTP8021. TB8041 updated to new recovery and unchanged loco. Setup lease released; pod idle guards preserved. Locomotion and slow-loco untouched. Evidence standing-pose-x5-{config,validation,replayer-verified}.json, production-verified.json, resume-backup.json. No schedules.

**November 10: standing-pose cost x5 prepared; validation/restart pending.** User explicitly selected perturbed standing-pose cost weight10->50, not a new delay penalty. Latest168829_final locally and persistent-readback verified SHA3ad743c2d5fd9e8dd01b9d322856c48be410d67fc8a9604dbb24916b14735a5b. Only perturbed_motion.getup_position_mse_weight changes; normal rows, auxiliary cost weights, success/failure payouts, speed caps and physics remain unchanged. Full-batch check will verify exact fivefold cost and reward subtraction. Other trainers preserved.

**November 10 01:03 CET: head-relative angular-speed termination LIVE and VERIFIED.** Recovery20261110_005920_getup60_head_relative_speed_1024 (PID6598, shared podwdjs6cwagulurd) resumed latest167986_final, preserved locally and independently readback-verified in persistent storage (SHA6b8bd6bc29c20facf672db404d0084defdf87b6d863c0b12a561616ffbfbb671). Measured norm(omega_head_world-omega_torso_world); common whole-body spin cancels. Front/back reference maxima247.079987/177.732415deg/s, one shared cap271.787986deg/s (4.743595223rad/s), +10%. Applies to every normal/perturbed/perturbed+ recovery from tick1. FAIL takes priority over success; existing100penalty exactly once even when EE speed also fails. Reasons6=head,7=head+EE,5=EE. No physics, loss, sampling or learning setting changes.

Full1024 two-discarded-update validation passes65,536transitions, all-cohort forced head-only and combined-EE failures, exact penalty and tick0 exemption. Production optimizer/normalizer restored, advanced167997 at9686transitions/s; first167987 checkpoint independently read back SHA74bc5db1d051e85a5ce97bb656afb3707456d3948fa58f911a33f4ca6c2dc3bc. All20 published replay rows independently reconstruct head-minus-torso speed from original world angular velocities and match failure masks;9head failures and7EE failures in first capture. Viewer8021 exposes head relative speed and cap in deg/s per frame. Uses existing world_velocities recording, no added recorder buffer. Obsolete uninitialized EE auxiliary recorder removed from package. TB8041 refreshed to new getup and unchanged full loco. Loco341266 still active/no failure; slow-loco untouched. Setup lease released; pod idle guards retained.

Evidence: Saved/MimicKitShared60/getup/head-speed-{limits,tests,validation,replayer-verified}.json, ee-speed-replayer-verified.json, production-verified.json and resume-backup.json. Helpers prepare_getup_head_speed.py/getup_head_speed.py/verify_getup_head_speed.py; saved package contains deployed configuration. No schedules created.

**November 10: head-minus-torso angular-speed failure in validation.** Latest recovery167986_final locally ZIP/SHA256 verified and independently read back from persistent storage:6b8bd6bc29c20facf672db404d0084defdf87b6d863c0b12a561616ffbfbb671. User requests same rule as EE speed: all recovery cohorts, first simulated tick, common maximum across both base animations plus10%, existing failure penalty once. Metric norm(omega_head_world-omega_torso_world), so shared body spin cancels. Explicit model torso is direct head parent. Reference peaks front247.079987deg/s, back177.732415deg/s; shared cap271.787986deg/s (4.743595223rad/s). Quaternion interval calculation independently checked;128frame-invariance cases and threshold tests pass. Source deployed for full1024 validation; restart not yet claimed. Other trainers untouched. Evidence getup/head-speed-{limits,tests}.json.


**November 10 00:32 CET: root-relative EE speed termination LIVE and VERIFIED.** Recovery `20261110_002630_getup60_ee_relative_speed_1024`, PID4423, resumes latest167555_final (local and persistent SHA4e7f42fcf5142fd7696a25e08c15c1e2de1b6e7533215b031eda37f7433bb932). Observed167586 advancing at10,726transitions/s; optimizer/normalizer restored. New167556 backup independently read back, SHA37d2c291b5f894c043b5aaf585545294f0a9cc68d6d093be0ed0f30bbdcd64e1. Shared loco and separate slow-loco untouched; setup lease released after verification.

User confirmed FAIL with existing penalty. All normal/perturbed/perturbed+ recovery rows, first simulated tick (>=1), any hand >5.917695817531122m/s or any foot >4.925053372082168m/s. One shared cap per group across both sides and both authored get-ups. Full3D wrist/ankle BODY ORIGIN speeds, not COM: norm(R_pelvis^-1*(v_EE_origin-v_pelvis_origin-omega_pelvis cross(p_EE-p_pelvis))). Engine COM velocity converted to origin first. Rigid whole-body translation/spin cancels. No changed losses/physics/proportions/LR or grace beyond tick0. Failure beats success, existing100penalty applied exactly once through the established collector path.

Reference analytic per-joint shortest-arc SLERP/FK across authored front47/back43frames at30fps: hands peak5.379723470482838m/s (back right at22), feet4.477321247347425m/s (front left at14), then x1.10.128samples/interval search agrees with32; derivative validated independently via finite differences and training FK.128rigid-frame/COM/invariance cases and threshold sides/tick0/1 tests pass. Full1024 two-discarded-update validation (65,536transitions) passes with all-cohort forced failure and exact penalty assertions; diagnostic updates not resumed.

Replayer exposes four speeds and both caps per frame plus reason5. IMPORTANT: optimized observe_many bypasses the newly added optional Recorder.ee_speed_values buffer; raw frame_ee_root_relative_speed_m_s in this run's NPZ metadata is not authoritative. Local replay.py now independently reconstructs and overwrites it using the existing exact world_velocities arrays and poses, then asserts every threshold crossing matches the trainer's reason5/FAIL. Thus rendered values are faithful with no extra GPU calculation or training restart. Do not read that obsolete auxiliary field directly for analyses. All20published rows independently verified;18terminate on this new condition in first capture167556. Canonical converter + formatter served byHTTP8021 verified; getup bridge restarted only (PID2624). TB8041 has current getup and unchanged loco; startup guard released, pod-wide idle protection stays active.

Evidence: Saved/MimicKitShared60/getup/ee-speed-{limits,tests,validation,replayer-verified}.json; production-verified.json/resume-backup.json. Helpers getup_ee_speed.py, calibrate_getup_ee_speed.py, prepare_getup_ee_speed.py, test_getup_ee_speed.py, verify_getup_ee_speed.py. Scoped resume helper repaired to use the restored venv for boto3 instead of bare system Python. No schedules created.

**November 10: recovery root-relative EE speed termination in preparation.** User requests shared hand/foot maximum speeds from both vanilla get-ups plus10% and confirms FAIL with existing penalty, all recovery cohorts from first simulated tick. Pelvis translating/rotating frame derivative removes v_root and omega_root cross (p_EE-p_root), with COM-to-origin correction. Reference analytic SLERP/FK peaks hands5.3797234705m/s, feet4.4773212473m/s; caps5.9176958175/4.9250533721m/s shared front/back and left/right.128rigid-motion/COM/invariance cases and threshold/tick masks pass; analytic reference derivative independently checked by finite differences and training FK. Recovery clean stop requested to preserve latest; locomotion and slow-loco remain uninterrupted. Package prepared; full-batch validation, new launch and replay verification pending. No claim of deployment yet. Evidence getup/ee-speed-limits.json, ee-speed-tests.json.

**November 9 23:35 CET: shared full locomotion and recovery relaunched and VERIFIED; all three branches now running.** Shared RTX 4000 Ada pod `wdjs6cwagulurd` ($0.28/hour) hosts `20261109_232901_loco60_full_footcontact_2048` (PID773, clean339165 resume) and `20261109_232913_getup60_thightwist45_1024` (PID868, clean166633 resume). Both restored optimizer/normalizer and advanced through339216/166674, approximately26,042/10,947transitions/s respectively; observed losses finite and no failure receipts. No training configuration changes in this capacity wake. First checkpoints339166/166634 independently read back from persistent storage: SHA4b03fa53088996c0a02d0c9fb1996efc59ba71d285c00244ff94ec4d6f7b1aad / b89f6427b8374bdf1847351bb07063745416fcf6c02880dcb8162b44af38649e.

Both current20-row replays verified locally AND through HTTP8021. Locomotion includes idle/walk/run and normal/perturbed variants; recovery includes front/back normal/perturbed/perturbed+. TensorBoard8041 reconciled to the two new runs with scalar tags present. Old dashboards and separate slow-loco remain untouched. First larger locomotion replay required several30-second bridge chunks; it completed correctly. The previous missing runtime-freeze manifest is present and the first checkpoint writes succeeded.

Availability automation `find-rtx-4000-ada-capacity` deleted immediately after acquisition; no duplicate allocations. Setup took a few minutes for provider image extraction, followed by verified cached runtime restoration. Setup lease released after BOTH backup/replay verifications. Pod-wide remote idle guard sees both773/868; local fallback active. Runtime until-stopped; preserve a healthy co-resident trainer. Slow-loco `d8zccivcc5kit1` still running at$0.28/hour, last live check53096 ~19,272transitions/s, fresh backup and no alerts. Total two GPUs $0.56/hour. Initial launch checks do not establish indefinite numerical stability. Evidence: `Saved/MimicKitShared60/storage-relaunch-20261109/launch-complete.json`, per-branch production-verified/replayer-verified receipts.

**November 9 23:21 CET: remaining shared GPU secured; setup in progress.** RTX 4000 Ada pod `wdjs6cwagulurd` at $0.28/hour reserved for full locomotion/get-ups from verified checkpoints339165/166633. Availability automation deleted after acquisition. Bounded20-minute setup watchdog armed; proceeding through runtime restoration, isolated staging and launch/replay/backup verification. Slow-loco pod `d8zccivcc5kit1` preserved untouched. This is an allocation/setup update, not a verified training launch.

**November 9 23:12 CET: slow-loco60 is VERIFIED RUNNING; only shared60 capacity remains pending.** RTX4000Ada podd8zccivcc5kit1, $0.28/hour, run20261109_225948_uefn_slowloco_physics60gamecap_2048, PID491. Reused the verified clean52725_final checkpoint; optimizer and normalizer restored. Advanced through52886 in the initial health monitor, ~20,005transitions/s, finite physical losses and no numerical/backup alerts. A second new checkpoint52904 was independently readback-verified by the uploader (SHA60aff3e50e44d0e5c307a7608cef44f0a96b43125835e26eaa465f0208a14cf4). First production checkpoint also independently read back by the launcher. Roughly ten minutes of actual training observed; no claim of indefinite stability or new Jolt transfer proof.

Independent replay reconstruction passed. Local HTTP8021 publishes eight current slow-loco rows covering the disabled-limb curriculum and correctly reports60Hz. TB8035 has the new22-59-48 disabled_curriculum_60hz run and36scalar tags. Initial remote replay verifier needed its pipeline import path corrected; trainer remained uninterrupted. Observer label corrected from misleading unperturbed to disabled_curriculum_60hz. Runtime is until-stopped, bounded setup lease released, remote pod-wide idle guard reports trainer491 live; local fallback also active. Evidence: physics60-20261109/game-cap-production-verified.json, game-cap-local-viewer-verified.json and initial-monitor.jsonl; active_run.json/live-verification.json.

The one-minute availability automation now targets ONLY one additionalRTX4000Ada≤$0.29/hour for shared locomotion/get-ups. Preserve running slow-loco d8zccivcc5kit1; never allocate a duplicate or stop it while finding the shared GPU. Shared pins339165/166633 and prepared source remain unchanged; latest shared allocation attempt still unavailable. Follow the capacity-wake shared launch procedure and verify BOTH replay feeds. Remove the availability automation after the remaining shared GPU is secured and finish setup/verification in-task.

**November 9 22:57 CET: slow-loco capacity secured, launch setup in progress.** RTX4000Ada podd8zccivcc5kit1 at$0.28/hour is now RUNNING and owned by Saved/MimicKitSlowLoco/pod.json. Reuse it; do not allocate another slow-loco GPU. Bounded setup watchdog expires at1794262648UTC. Validated source/clean52725 continuation is being staged. Shared locomotion/get-ups still have no capacity; keep the availability schedule for that one remaining allocation. No trainer launch claim yet.

**November 9 relaunch readiness: all three branches prepared; GPU capacity unavailable.** Shared60 locomotion/get-up restart from verified339165/166633. Slow-loco restarts only from clean52725_final, with native60Hz physics/30Hz policy and the frozen gameplay angular-speed ceiling. Full2048-world100-update test passed6,553,600transitions with finite physics/learning, zero disabled-motor torque and zero torque-cap excess. Exact packaged source passed another2updates/131,072transitions; CPU curriculum, actual deployment checkpoint migration and64 independent FK projection cases pass. Source ZIP285730becf7a103ad9bc39fd665141bcd92d1df4343c85f074c119c25f653aed is independently readback-verified in persistent storage. No failed diagnostic weights are used.

The body-speed ceiling is imposed at the integration boundary, not claimed as a strict post-step world-speed guarantee or bit-identical Jolt simulation: packaged check measured95.13rad/s maximum body spin after articulation coordinates advanced, versus62.83rad/s at the projection boundary. This distinction is recorded, not hidden. No additional damping, inertia, substeps, gyro cancellation or curriculum changes. The100-update test establishes finite behavior over the tested6.55Mtransitions, not a promise that future physics can never fail; nonfinite/storage guards remain active.

Both Community and Secure RTX4000Ada allocation requests still return no capacity. Both shared jobs and slow-loco are stopped; no paid GPU is running. Keep the one-minute availability schedule active for the two requested GPU allocations. Reconcile provider identities before every allocation; never delete retained disks or use stale checkpoints.

## Capacity wake: concrete restart procedure

Use `Saved/Robotics/env/Scripts/python.exe`, workspace root Prophecy. Do not import shared and slow deployment modules in the same interpreter: they set different state-directory environment variables. Production remains stopped until the following verification succeeds.

1. Shared GPU: `Labs/MimicKitTraining/relaunch_shared60_after_storage.py allocate`, then `setup`. Wait for `/workspace/mimickit_trial/runtime-cache-restored.json`, then `stage`, `launch`, and `verify`. The verified fallback pins are339165/166633; setup now copies the required runtime-freeze manifest into both isolated roots. Both bridges and fresh20-row walk/run/idle plus front/back replay coverage, including HTTP8021, are mandatory verification gates. Reconcile/restart the owned TensorBoard8041 process for the new two run directories; do not stop other dashboards.
2. Separate slow-loco GPU: `Labs/RoboticMotionAE/relaunch_slow60_game_cap.py allocate`, `setup`; wait for runtime cache restoration, then `restore`, `launch`, and `verify`. Prepared source/preflight are already verified; do not repeat the long local test or resume failed52757. Preserve eight rotating replay rows and600-second cadence. Verify actual advancing steps, new checkpoint readback and local replayer/TB after launch.
3. Allocation helpers preserve old pod identities/disks, reconcile matching live allocations and enforce≤$0.29/hour RTX4000Ada only. Do not substitute L4. Acquire only the two needed GPUs; a running allocation must be reused. Setup/repair has a bounded20minute watchdog lease. Do useful setup/repair while retaining it; do not release a GPU after a recoverable startup error. After verified launch release the lease; pod-wide idle shutdown remains active. Never leave an abandoned setup billing indefinitely.
4. Pause the availability schedule after both allocations are secured and proceed to finish their launches in the current task. Keep initial live checks in-task; do not create new monitoring automations. Report successful launches or actionable failures, not unchanged capacity misses.

**November 9 replay recovery and slow-loco validation update.** No production GPU is running; RTX 4000 Ada Community and Secure allocation attempts still report no capacity. The one-minute availability automation remains active. Shared60 restart pins remain loco339165 and getup166633. Do not confuse the failed 21:55 launches with running jobs.

The local bridge used to exit on a failure receipt before finishing a larger replay. It now drains final chunks, with bounded corruption retries. `test_bridge_final_replay.py` passed using a real three-chunk locomotion capture and its actual converter. Restored and HTTP-verified 20-row captures for locomotion339165 (walk/run/idle) and recovery166633 in the replayer. Shared relaunch verification now requires current-run replays from both jobs, correct motion coverage and the HTTP viewer response before releasing its setup lease.

Slow-loco is testing the frozen gameplay body angular-speed ceiling, 62.831851959228516 rad/s on all 23 bodies. The original captured passive hand reached374 rad/s before exploding; native training omitted this gameplay setting. Original native bounded-motor integration is retained; the failed free-implicit candidate is removed from the prepared package. The ceiling uses a parent-first generalized-velocity projection, preserving joint axes and root COM velocity; it is not a bit-identical Jolt stepping implementation. Independent 64-case CPU-FK projection checks pass. Full2048-world100-update local validation is still underway; do not launch before its pass and the exact packaged-source check. Clean52725_final remains the only slow-loco restart pin. Helpers: prepare_slow60_game_cap.py and relaunch_slow60_game_cap.py; evidence under Saved/MimicKitSlowLoco/physics60-20261109.

**November9 latest direction: retain capacity through active repair; capacity schedule enabled.** User requests one-minute RTX4000Ada retries, rejects higher-cost L4 alternative, and asks continued local testing. Automation find-rtx-4000-ada-capacity ACTIVE, one minute, cap$0.29/hour. Shared relaunch now holds a bounded20minute watchdog lease through startup/verification instead of releasing immediately after spawn; verified launch releases lease, pod-wide idle stop remains afterward. No production GPUs currently running. Provisioning manifest omission corrected. User also requires locomotion replays: failure evidence showed bridge exited on failure receipt with replay.part2097152/5312021bytes, while smaller get-up replay completed. Bridge now drains pending final chunks promptly before exiting; final conversion retries bounded3. Latest slow-loco packaged free-implicit candidate still rejected: full2048 test captured535.8rad/s at tick411 despite preliminary30update pass with another reset sequence. Testing converged smooth implicit equation locally; not deployed.


**November 9 storage recovery and billing protection — in progress.** User explicitly approves resuming verified persistent loco339165/getup166633 backups, each100updates before the inaccessible disk saves. Three current branches copied and SHA256/ZIP-verified locally under Saved/TrainingBackups/20261109; slow-loco clean52725_final retained. Deleted579redundant persistent intermediate checkpoint archives, freeing27,218,258,490bytes; every final, first/newesttwo distinct steps per run and locally referenced archives preserved. Receipts verified.json/cleanup-plan.json/cleanup-complete.json. UE5 checkpoints untouched.

Canonical shared60, slow-loco and generic launchers now install a pod-wide remote idle guard plus independent local fallback. Last live trainer exit stops its pod regardless of retain_allocation; one healthy co-resident trainer keeps its GPU. Startup leases bounded20minutes, no S3 dependency, full-disk receipt errors cannot suppress stop. Five guard tests pass. Replacement743uqk3aukg0z5($0.28/hour) actually exercised this: both resumed trainers failed their first checkpoint because the new provisioning helper omitted runtime-freeze.txt; idle guard stopped billing automatically. No continuation checkpoint accepted. Provisioning and prelaunch manifest assertion corrected; replacement now unavailable to restart, another RTX4000Ada attempt unavailable. Both approved runs still need successful relaunch. Original agvm1bwopoo431 retained with339265/166733 inaccessible; do not delete disk. No app schedules created.

Slow-loco diagnostic now reproduces the exact7678rad/s spike in CPU MuJoCo (~0.2% difference), confirming it is not merely the Warp motor-mask implementation. Official MuJoCo full-implicit Coriolis derivative integration backported in isolated diagnostic directory; four CPU/GPU parity cases pass (<2.6e-6relative acceleration error). Full2048-world local clean52725 test underway. No candidate deployed and no change to physicsfrequency, forces, caps, friction or curriculum. All paid slow-loco GPUs remain stopped pending corrected validation.


**November9 user stop — shared GPU found idle and stopped.** User screenshot identified agvm1bwopoo431, still named mimickit-runlr60-20261109-secure. Live audit found NO trainers and NO GPU compute jobs. Full-loco063318 failed339267 and getup084532 failed166735 on checkpoint backup errors about11.5hours earlier; retained-allocation/shared guard left pod RUNNING. Provider stop now confirmed EXITED; disks preserved. Slow-loco replacement os9hq6gzihbco4 already EXITED. Investigation halted at user request; no restart/schedule. Detailed failures/backups/checkpoint inventory in Saved/MimicKitShared60/idle-pod-stop-20261109.json. Prior journal entries claiming running are superseded.

**November 9 thigh-twist loss LIVE and verified.** Recovery `20261109_084532_getup60_thightwist45_1024` resumed latest165232_final (3,776,200,704samples), local plus independent persistent SHA5654500321985089e98b4bacd17c39b62d56b0a10a637e6a88e070ae3a2d83dd. Same1024worlds, optimizer/normalizer restored; both locomotion and GPU retained. Both thighs, all normal/perturbed/plus recovery rows: mean squared axial swing-twist excess above45deg from anatomical model qpos0 neutral, measured pelvis-relative about each hip-to-knee axis. Fixed coefficient31.847506251391177, calibrated from65,536 full-batch transitions; independent repeat measured30.141% of combined physical loss. This is a calibration average, not a forced per-frame fraction; terminal payouts/phase loss excluded. Twenty-one synthetic swing/global-rotation/quaternion-sign boundary cases and exact screenshot165001/row9/frame26 pass (R58.8568deg,L26.4062deg). Full1024 two-update final validation finite with exact per-step loss checks. Actual production advances; latest backup independently readback; all20published replay rows independently reconstruct weighted loss from angles. Replayer8021 shows R/L axial degrees and weighted Thigh twist excess per frame; TB8041 includes loss/thigh_twist_excess. No new termination, physics, proportions, exploration or learning settings. Schedules remain PAUSED per user. Evidence getup/thigh-twist-{spec,example,tests,calibration,batch-calibration,validation,replayer-verified}.json; production-verified.json.

**November 9 thigh axial twist regularizer — checkpoint pinned, validation underway.** User requests loss beyond45degrees from neutral, calibrated to30% combined physical loss, per-frame replay values, latest resume. Exact165001/row9/frame26: right58.8568deg,left26.4062deg using pelvis-relative swing/twist decomposition about each hip-to-knee local axis, anatomical model qpos0 neutral (not lateral spread or global Euler angle). Apply both thighs to all recovery cohorts; squared excess in radians averaged over sides; fixed weight27.59676708779052 from10 recent replay sets/5630 post-initial frames, cohort weighted307/1024 normal and717/1024 perturbed. Calibration excludes terminal payments and phase supervision;30% is calibration mean, not forced per-frame ratio. Recovery stopped cleanly at165232_final, local and independent persistent SHA5654500321985089e98b4bacd17c39b62d56b0a10a637e6a88e070ae3a2d83dd verified; loco/GPU retained.21 synthetic angle/swing/global-rotation/sign tests plus exact screenshot comparison pass. New replay conversion independently verifies recorded weighted penalty from stored orientations and shows R/L angles. Full1024 two-update validation pending; no launch claim yet. User paused all schedules; monitor stays PAUSED. Evidence Saved/MimicKitShared60/getup/thigh-twist-{spec,example,tests,calibration}.json.

## Exact normal-back replay support check (November9)

User screenshot: recovery162801,world23,normalback,frame38.4 of42. This episode
resets on authored completion at42 (1.4seconds), NOT after a standing-balance
hold. Only~0.12seconds remain in the screenshot. Actual mass/COM transforms:
COM projection3.37cm inside projected feet footprint at38,2.87cm at42. At42,
inside convex hull of penetrating foot corners by2.02cm. This geometric test
is not a measured centre of pressure or proof of continued stability.
Right foot bottom is2.59cm below floor at38 and2.75cm at42: real compliant
contact penetration; do not claim perfect rigid-floor behavior.

Exact recorded42pose reconstructs against native model within4.0e-7m.
Physics isolation (zero starting velocities, not NN-policy continuation):
motors disabled head1.388->0.583m in0.5s,0.144m at1s; zero motor velocity
targets head0.370m at1s (topples). Removing contacts produces the expected
semi-implicit gravity trajectory, COM residual6.8e-7m at1s. Motor constraints
only act onDOF6..39, never the six free-root DOFs. No hidden root anchor or
suppressed gravity found. No training settings changed for this check.
Evidence in getup/tail-physics-report.json and tail-support-analysis.json;
check_getup_tail_physics.py, tail-physics-input.json reproduce the diagnostic.

Local replayer fix: foot-foot failure adds no reward penalty, but old captures
can also have a coincident existing COM2 cost. Validator accepts only the two
exact permitted rewards on reason4/tick>=6 terminal samples; all other samples
retain existing checks. Usefloat64 while applying terminal costs to avoid
losing tiny base rewards through subtract/add100. Full20-row archive validated;
deliberately altering a terminal reward by1 still rejects it. Bridge-only
restart, no trainer interruption. Shared bridge geometry now declares60Hz,
instead of the converter's legacy240Hz fallback. Unrelated bridge untouched.

## Current verified runs after the scope correction

- Locomotion: `20261109_063318_loco60_full_footcontact_2048`,2048worlds, latest334564_final pinned locally and on S3.
- Recovery: `20261109_062458_getup60_initial_spread_1024`,1024worlds, latest162500_final pinned locally and on S3.
- Both train at60Hz physics/30Hz policy on retainedagvm1bwopoo431 ($0.28/hour total).
- Full locomotion is50clips, NOT RunLR-only. Actual allocation:554normal moving,
  1291perturbed moving,103normal idle (includes61pushed-minus),100perturbed idle.
  Original config idle_row_fraction=.07 and idle cohort minimums are preserved;
  actual idle total203 due those existing minimums. Moving walk/run weights50/50.
- Native direct-motor full perturbation fails by tick3 with or without optional
  dispatch, including safe solref. Full batch uses the same bounded implicit
  motor integration as recovery, original gains/caps, positive safe solref.
  Native contacts and spherical limits retained; no added damping/inertia,
  extra physics steps, velocity clipping or invalid-row masking.
-20full2048discarded PPOupdates passed finite states/rewards/weights and exact
  eager-versus-graphed done outputs.2full1024guard updates and10boundary cases
  passed. Actual recovery done-method test checks single100penalty, failure over
  success bonus, early baseline equality/narrowing, nonrecovery exclusion.
- Production optimizers/normalizers restored; advancing iterations, independent
  S3 readback and20-row local replays each verified. Both appear inTB8041.
  Old8040 is RunLR-only history; retained, not the active training dashboard.
- Foot-foot failure tick6 retains no new reward penalty; full-batch episode and
  failure counters count newly added failures once. Recovery new early rule is
  additive to existing tick15 caps and uses existing failure cost/success priority.
- Monitoring remains the same five-minute automation and current active_run files.
  Diagnostics are informative except truly nonfinite physics/learning or storage
  overflow; such failures are not discarded to keep a bad run superficially alive.
  No new Jolt compatibility evidence has been claimed.

Receipts under Saved/MimicKitShared60/{loco,getup}: plan.json,
production-verified.json, preflight.json, replayer-verified.json. All source
overlays retained by SHA filename and independent persistent readback. Helpers:
prepare_shared60_scope_fix.py, prepare_loco60_bounded_motors.py,
deploy_shared60_scope.py, test_initial_spread_terminal.py.

## Live transition: November9 scope correction and early spread guard

Get-up run `20261109_062458_getup60_initial_spread_1024`, PID7073, is live
from latest162500_final. Local and independent S3 SHA verification passed:
`b98fedb8cb37f5376ddc688cbaf09b05752c5cec37e651f30199ea19838dd346`.
From first simulated tick, each lateral metric fails if strictly above BOTH
its reset-time value and the authored+5% limit (76.60980528117342degrees thigh
sum;0.5417008512396402m ankle separation). No extra5% on initialization.
Out-of-range initial poses can narrow; from tick15 the existing absolute
limits still apply. Applies all recovery cohorts, adds existing100 failure
cost once, suppresses simultaneous success. Actual done-method test passed;
10guard boundaries and2full1024discarded updates passed; production advances,
first backup independently readback and20replayer rows verified. Initial
measures included in per-row replay metadata. Other recovery settings unchanged.

Locomotion RunLR-only trainer intentionally stopped at334564_final; local/S3
SHA `a5a8dd13483d474f62e35e4b8869a721bc21bbbcd532bb5bff95d16508b041c1`.
Restore full original329638 config: idle7%, locomotion93%, walk/run50/50,
original perturbation/pushed-idle distribution. Keep tick6 foot-foot failure.
Full2048workload exposed nonfinite physics by tick3. Reproduces without
optional dispatch and with native timestep-safe solref; not just graph cache.
Candidate uses recovery-proven original-gain bounded implicit motors and safe
solref, retaining native contacts/ball limits, frequencies and torque caps.
Full-batch validation pending; do not launch the superseded RunLR-only run.
Shared allocation retained, recovery trains during locomotion checks.

**November9 shared60 scope correction IN PROGRESS.** User explicitly requests full original locomotion, not the RunLR-only test. Old RunLR trainer stopped cleanly at334564_final; preserving latest checkpoint and sharedGPU. Restore original walk/run/idle and perturbation config from original329638 snapshot, retain60Hz/30Hz and tick6 foot-foot failure. Recovery remains running while preparing additional early lateral-spread failure: from first tick, either measure above BOTH its initialization value and authored+5% cap fails; existing tick15 absolute cap remains. No unrelated slow-loco changes. Do not restart the superseded RunLR-only run.

November 9, 2026. User authorizes two independent trainers on the retained RTX
4000 Ada `agvm1bwopoo431`, $0.28/hour total, until stopped. Both use 60 Hz physics
and 30 Hz policy. Never stop/release this allocation for a trainer restart.
Separate slow-locomotion pod `afp0gy42twdg26` is unrelated and untouched.

## Current status: both running with recovery integration fix

Recovery run20261109_060325_getup60_implicit_motors_lateral5_1024 (PID6148)
resumes latest locally/S3-verified162061, no diagnostic weights promoted.
250 discarded1024-world updates/8.192M transitions passed finite outputs,
weights, caps and motor residual checks; median2.750s/update. Production
162062->162092 verified, ~12.5ktransitions/s; optimizers/normalizers restored.
New162062 persistent SHA5ae0d7eca5b27d37330f61a72b55cb524d76fe111a333ff3fdec6a66e5bf9d2d
independently readback. Latestsample motor residual0.000307Nm,88/450rows,
no direct-torque leakage and peakfinaljoint speed28rad/s. Early normalfailure
2.85%, perturbed85.93%; not final mastery. Numerical stability needs continued
observation; no new Jolt-transfer validation has been performed.

Loco PID3101 remains uninterrupted,334470/~26.6ktransitions/s, vanillaRunLR-only.
Separate recovery experiment now has20 replays:1normalfront,1normalback,
4perturbedfront+5plusfront,5perturbedback+4plusback. HTTP8021 verified162062.
TB8041 displays both current runs. Previous failed run data retained on disk.
Edge UI selection blocked by computer-use URL verification, so user must choose
newgetup experiment from replayer sidebar. Its row dropdown only lists motions
within the selected experiment; loco selection naturally only listsRunLR.

Five-minute heartbeat **monitor-shared-60-hz-training** ACTIVE. Run
`python Labs/MimicKitTraining/monitor_shared60.py` from project root. It reads
processes/status, verified-backup freshness, solver diagnostics, get-up outcome
counts and workspace free space; stores monitor-latest.json/history.jsonl.
Filesystem free-space on Runpod can be host-wide, not actual account quota;
backup_errors/verified-upload health is authoritative for storage failures.
Compare outcome rates and throughput across windows, not single replay rows.
Investigate new invalid states, stalled iterations, missing backups or sustained
learning/speed regression. Do not silently change parameters, discard failed
rollouts, restart loco, stop/release sharedGPU, or touch unrelated slow-loco.
Pause this schedule when the user stops recovery training.

Source overlay and checkpoint are pinned in getup/plan.json; all source hashes
and persistent archive readback verified before launch. Native constraints use
positive safe solref; all34 motors solve bounded end-step velocity jointly with
those constraints. Original gains restored, original masses/caps retained.
Receipts: integration-validation.json, production-verified.json,
replayer-verified.json, root-cause/{failure-trace-analysis,motor-oracle,
captured-fix-comparison}.json. Priorlaunch receipts archived under getup/history.

## Root-cause investigation and validation history (November9)

User requests a real fix and ongoing five-minute checks. Recovery is stopped;
locomotion remains running. Diagnostic from162061 captures wrist velocities
39,153,277,203,677rad/s over five ticks. CPU reproduces GPU to0.012rad/s;
clearing warmstart gives the same result. Direct solref bypassed MuJoCo's
timestep safety; constraint kicks interact with saturated motors losing their
implicit damping. Full implicit CPU also fails to reliably fix this sequence.

Candidate restores original gains and positive timestep-safe solref;34 bounded
implicit motor rows join the native solve. Motor law:
tau=clip(K*(target-v_next),-cap,cap), jointly solved with contacts and ball limits.
No old PHAT projection/drag solver, added armature, passive damping, extra
substeps, velocity clipping, action changes or pose projection. Native contact
and limit kernels remain upstream. Only the registered recovery model uses
the process-local hook; site-packages and locomotion are unchanged.

Analytic hinge oracle includes saturated/unsaturated motors in both directions:
maximum equation defect0.000071Nm. All64frozenstarts finite3seconds atfullgains;
safe solref peak24.965rad/s versus58.487 withdirect solref. Matched captured
fault withsame commands: baseline677peak, safe-only32.3, bounded-only93.4,
both withoriginalgains13.6. Full1024world250-update learning validation underway.
Do not infer long-term stability or production launch from these short tests.

Latest162061 locally retained in Saved/MimicKitShared60/getup/checkpoint_0162061.zip,
SHA983680ee5ce81d7c557e5f65543cdf9072a809f53b52868aa1f5f523a6445a86.
Originalaccepted161960 remains immutable. Helpers in Labs/MimicKitTraining:
capture_getup60_failure.py, analyze_getup60_trace.py, native_bounded_motors.py,
test_bounded_motor_oracle.py, test_captured_getup60_fix.py,
test_getup60_integration.py, deploy_getup60_motor_fix.py, monitor_shared60.py.
Prepared getup package is staged; inventory/plan only change after validation.
Do not launch the old gain0.125 plan against the staged source.

## Previous status: locomotion running, recovery failed

Subsequent user-requested status check found recovery stopped at162156 after
195completed updates. World330 first produced nonfinite next observation/reward
at rollout index27; invalid data rejected before PPO. Last checkpoint162061
independently read back again, SHA
`983680ee5ce81d7c557e5f65543cdf9072a809f53b52868aa1f5f523a6445a86`.
Receipt `getup/production-failure-162156.json`. Gain0.125 did NOT establish
long-run stability; eight discarded updates were insufficient. No restart or
gain change made during status inspection. Prior failure curves: roughly99.9%
perturbed,72%normal. Loco remains live333400/~38.2ktransitions/s, latest three
fixed-suite unarmed/drawn completion evaluations100% each.

## Launch verification (before the later failure)

Recovery `20261109_050957_getup60_gain0125_lateral5_1024`, PID4307, resumes
accepted161960_final with all34 native velocity-servo gains multiplied by0.125.
Torque caps, body masses/inertias, passive damping, contacts, joint limits,
losses, noise and optimizer settings remain unchanged. No custom integration.
User explicitly authorized gain retuning until launch. This supersedes the
stopped-recovery status in the initial investigation below.

Quarter gains passed64 frozen CPU starts but failed on a rare trajectory in
the full batch. Eighth gains passed8 actual1024-world discarded PPO updates,
262144transitions, finite state/reward/weights, unchanged physical-parameter
checks and lateral tick14/15 boundary checks. Production verified161961->161981
with restored optimizers/normalizers. Checkpoint161961 independent S3 readback:
`5c2680890aa0e61ee727afc1f1c645e01fd2e23d0b3f6ed7982532106370f845`.
Initialization remains307normal/717perturbed;154normal mid-motion,870frame0 in
total; half front/back, accepted perturbed+ rules retained.

Locomotion `20261109_045327_runLR60_footcontact_2048`, PID3101, continued without
interruption during this gain tuning. Paired live checks give approximately
11.5kgetup +28.9kloco transitions/s; these are recent windows, not a long-run
speed guarantee. Same GPU,$0.28/h total,4,979/20,475MiB used,97% instantaneous
utilization. Preserve allocation until the user stops it.

TensorBoard http://127.0.0.1:8041/ now displays both independent runs. Relevant
tags: `runLR_eval/{unarmed,drawn}_completion_percent`,
`{normal,perturbed}_termination/Get-up_failure_percent`. Both scoped bridges
run; recovery replay downloaded/converted successfully. Older8040 remains.
No Unreal/Jolt modifications or transfer claim for the new gain profile.

Deployable source is the plan's base source archive followed IN ORDER by its
`source_overlays`; each has persistent SHA readback. `provision` handles these
overlays before checking the final source inventory. Evidence and helpers:
`getup/{gain-screen,preflight,production-verified,gain-overlay}.json`,
`apply_getup60_gains.py`, `revise_getup60_gain.py`, `tune_getup60_gains.py`.
The accepted checkpoint and discarded-test source history remain preserved.

## Requested setup

- Locomotion: latest continuation of `20261109_032214_runLR_60hz_vanilla_2048`,
  2,048 worlds, vanilla runLR, drawn/unarmed 50/50, no perturbations. New failure
  on actual left-foot/right-foot collider contact after five frames: tick 6
  onward. Ignore floor, other-body and positive-distance speculative contacts.
  OR contacts across the two physics substeps. No additional reward penalty.
- Recovery: accepted pelvismax `0161960_final`, 1,024 worlds, front/back 50/50,
  normal/perturbed 30/70, half normal starts at frame 0 and half mid-animation.
  Existing limp and perturbed+ initialization, AE, foot/pelvis objectives,
  success/failure accounting retained. New lateral failure from tick 15:
  signed outward thigh-angle sum >76.60980528117342 degrees or absolute ankle
  lateral separation >0.5417008512396402 metres, measured in pelvis coordinates.
  Existing failure cost applies once; no duplicate penalty.

Recovery immutable source SHA256:
`0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b`.
Original archive remains in `Saved/MimicKitEquipment/preserved-latest/`.

## Isolation and evidence

Local state/package/receipts: `Saved/MimicKitShared60/{loco,getup}`.
Remote roots `/workspace/mimickit_loco60` and `/workspace/mimickit_getup60`.
Shared existing virtual environment; independent source, models, optimizer
state, checkpoints, logs, runtime controls and telemetry. Production launch
requires successful preflight. Source archives and checkpoints undergo SHA256
and ZIP verification; persistent checkpoint readback is independent.

Helpers in `Labs/MimicKitTraining`: `prepare_shared60.py`,
`operate_shared60.py`, `preflight_shared60.py`, `observe_shared60.py`,
`foot_contact_termination.py`. No provider shutdown guard is installed on the
shared pod. Runtime controls keep allocation/training until user stops it.

## Initial preflight finding

Locomotion production verified: `20261109_045327_runLR60_footcontact_2048`,
PID3101, resumed332459_final; advanced332470->332610 at about37.7ktransitions/s.
Checkpoint332560 independently read back from S3, SHA
`faa8cc19cd3c65019eec916016c65ee573b72a5eccc262d0d912e635b4789e15`.
Bridge and TB http://127.0.0.1:8041/ live; older8040 preserved.
At this initial stage get-ups remained stopped, before the authorized native
gain reduction documented above.

Copying the locomotion 60 Hz direct-solref stiffness preservation into get-ups
produced non-finite physical states at tick 4 in the discarded full-batch test.
No production recovery launch or checkpoint promotion occurred. Original
locomotion remained running. Testing standard MuJoCo positive solref with its
timestep safety clamp as the bounded diagnostic; do not infer a successful
launch from package preparation alone.

Standard positive solref subsequently also fails. CPU/GPU single-step comparison
agrees: row9 ankle reaches roughly-521rad/s in one60Hz step, actuation-239.516Nm,
zero constraint force on that DOF. Four frozen-control starts remain finite0.5s
at240Hz, allfour diverge60Hz. Motor-off control finite; removing limits/full
implicit CPU integration does not resolve allfour. These are numerical tests,
not policy-success evaluations. Local evidence: getup/diagnosis, initial
model/states, traces and ablation JSON. Lower velocity-servo gains are a simpler
candidate to test; no successful gain candidate established yet. MuJoCo
documents that saturated force clamps contribute no implicit damping:
https://mujoco.readthedocs.io/en/stable/modeling.html#force-limits

MuJoCo documents that constraint time constants below twice the timestep can
be unstable; positive solref is normally clamped, while negative direct-format
stiffness bypasses that protection:
https://mujoco.readthedocs.io/en/stable/modeling.html#solver-parameters
