# Slow loco policy — November 1, ten motions with signed limp-idle commands

**November 14 checkpoint export and storage cleanup COMPLETE.** User requested latest getup/loco/slowloco locally plus removal of intermediates and replay junk. Export folder Checkpoints/training_latest_20261114 contains verified full archives: loco342540 SHA9f26054f0cab4d89b615f599223e507b1fac39d8d56cb223789d706c4c7b77f5;getup170713 SHA7b4f38f990c9d4559e2a720c4cf83e71a8976efbe0e3b34c9075dd58183aba46;slowloco80843_final SHA14ce4862fb79664afb24d44c5f4429433629bebb862a652bdd2e0d0c43ebbf56. Local SHA/ZIP plus independent S3 readback verified before deletion. Removed557 intermediate persistent checkpoint archives (26,164,553,146bytes) from named loco/getup/slowloco runs datedNovember9 onward, preserving each run's first/latest/final saves and all three exports. All deleted keys confirmed absent; latest objects remain. Removed168 scoped local old replay/history and intermediate files (672,900,322bytes), retaining latest replay per run and current raw replays. TensorBoard logs retained (small); unrelated UE policies/assets/training branches untouched. C free13.81GB at completion (other activity may explain increase beyond our deletions). Shared pod2i1cmh4n0jj0hi providerEXITED and SSHrefused; no retained disk cleanup/restart attempted. Latest verified persistent saves may lag unverified inaccessible disk writes. The sole running provider pod is unrelated horse-dd-graft; untouched. Prior LIVE entries are historical. Evidence Saved/TrainingBackups/20261114/{persistent-delete-plan,persistent-cleanup-complete,local-delete-plan,local-cleanup-complete,verification}.json.

**November 11 calibrated perturbed+ pose cost LIVE and VERIFIED.** Run `20261111_000725_uefn_slowloco_physics60gamecap_posecost_2048`, PID47200, existing RTX4000Ada podd8zccivcc5kit1. Latest78801_final preserved locally and in persistent storage (SHA013a2f33d2d71cba0b0081caafb89b4d2769a098dc0279ccebeba360617a2164); optimizer/normalizer restored. Advanced78832, measured18,162transitions/s after initial replay (warm preflight19,439; previous run~19k). New78802 checkpoint independently readback-verified; until-stopped control restored, setup lease released, exit/idle guards retained. Shared loco/getup untouched; no schedules or new allocation.

Active only on rotation+/perturbed+ rows. Additional mean squared body-position excess beyond10cm and geodesic body-orientation excess beyond25degrees, same aligned targets/disabled-body exclusions as existing MSE. Costs are SUBTRACTED DIRECTLY from reward, outside the unchanged reciprocal tracking reward. Raw P and R weighted271.4090372721 and21.2698872884; displayed contributions .75*[P,R]/(53.7391108614+P+R). Fixed calibration, no dynamic batch weight tuning. Combined maximum.75/tick, approximately.5 in the screenshot's settled pose. Existing100/500failure costs andgamma.99 give no escape advantage from this bounded added cost alone: worst infinite discounted added cost75<100-1. No new time/success penalty, no altered MSE velocity weights/phase/sampling/physics/terminations. Original body loss metrics remain original reciprocal inputs; separate reward_cost/perturbed_plus_pose_{position,rotation,total} TB tags represent the new direct costs.

Full2048 two-discarded-update validation131072transitions passed, critic TD targets explicitly verified to include cost (mean reductions1.016/.798, maxima8.928/8.911), normal rows exactlyzero, numerical health/normalization/optimizer restoration and actual config migration pass. Independent production replay verifies geometric costs, rewards and retained velocityMSE weights for8rows. HTTP8021 currentstep78802 has per-frame pose_position_direct and pose_rotation_direct; ordinary rows showzero. Local replay converter excludes those columns from reciprocal sum and subtracts separately, so recorded rewards remain independently checkable. Dashboard whitelist extended for the three new tags; only slow-loco observers restarted to pick it up. TB8035 live. First production episodes are verification only, not evidence of successful relearning yet.

Evidence: `Saved/MimicKitSlowLoco/pose-direct-20261111/{calibration,spec,checkpoint,gpu-tests,validation-summary,replay-verified,local-replay-verified,source-changes}.json`; sourceSHA267f6454820edc45892a337874c97e35d9b7a0ef9d2141eff4abaad15d659590. Helpers under Labs/RoboticMotionAE: slow_pose_direct.py, calibrate_slow_pose_direct.py, prepare_slow_pose_direct.py, resume_slow_pose_direct.py, test_slow_pose_direct_remote.py, verify_slow_pose_direct.py. Exact deployed pipeline is package/source archive; generic older pipeline copies must not overwrite it.

**November 11 calibrated direct pose cost launched; production verification pending.** New run20261111_000725_uefn_slowloco_physics60gamecap_posecost_2048, trainer47200/exitguard47201 on existingd8zccivcc5kit1. Latest78801_final safely retained locally and independently in persistent storage. Full2048 validation passed131072transitions and two discarded PPO updates; critic return target reduction directly verified mean1.016/.798 and max8.928/8.911 from new rewards, normal rows zero directcost, all bounds/existing failure behavior/phase behavior intact. Warm secondupdate3.371s (~19.44ktransitions/s), finite criticloss376/416. Actual launcher migration and optimizer/normalizer restoration pass. Viewer conversion fixture verifies both new per-frame terms and exact reward. SourceSHA267f6454820edc45892a337874c97e35d9b7a0ef9d2141eff4abaad15d659590. Awaiting advancing production steps, new persistent backup and actual exported replay before releasing setup lease. Other runs remain untouched.

**November 11 calibrated direct pose cost — validation/restart underway.** User authorized calibrating additional perturbed+ position/rotation costs (10cm /25degree leeways) to overcome sitting stall. Chosen smooth bounded direct reward subtraction, not added into reciprocal denominator: raw P=mean(enabled*max(norm(position-target)-.10,0)^2)*271.4090373; raw R=mean(enabled*max(geodesic_angle-25deg,0)^2)*21.2698873; separate displayed contributions .75*[P,R]/(53.73911086+P+R). Existing aligned world targets/disabled-body masks retained. Fixed scale calibrated on exact sitting78327 last120ticks, combined cost~.5 there. Maximum combined cost<.75/tick; with gamma.99 total discounted cost<75, below smallest failure penalty100 (even allowing one perfect reward on failure). Existing reward/velocity weights and failure rules unchanged; ordinary rows get zero additional cost.

On recorded sitting states frames31-90 now mean reward-.48169 versus stuck181-300-.49230; closer moving pose is preferred. At tick285 oldreward.0077069 ->new-.4925061;10% pose interpolation reduces directcost.500213->.455987, outweighing complete loss of oldtrackingreward; this is fixed-state calibration, not evidence policy already learns. Exact boundary/mask/quaternion-sign tests passed. Latest78801_final saved locally and persistent-readback verified SHA013a2f33d2d71cba0b0081caafb89b4d2769a098dc0279ccebeba360617a2164. Existing slowGPU retained under setup lease; shared runs untouched. Full2048 two-update reward/critic validation underway. Artifacts Saved/MimicKitSlowLoco/pose-direct-20261111; no production launch claimed yet.

**November 10 sitting-stall diagnosis, read-only; trainer unchanged.** User screenshot step78327 row4 is sitting/vanilla/all motors enabled PLUS rotation+, initialization grounded_random_pose3196 (dropdown truncates the plus suffix). Exact frozen-policy checkpoint78327 locally SHA-verified e209d07f328ed849ec01680986cfef972b4d579411841661f27d08900aeed434; matching raw replay78327 recovered from next checkpoint78496 (own78327 ZIP carries preceding replay). CPU policy reconstruction matches saved next-phase predictions within9.73e-5. At tick285 weighted position81.56668+rotation47.18637, total128.75392, actual reward0.007706895 exactly1/(1+total). All target linear/angular velocities are zero throughout sitting. This is PPO reward shaping, not direct pose-MSE backprop into policy.

Frames31-90 have BETTER mean pose cost123.749 than settled181-300128.807, but higher velocity cost9.395 versus0.001626 yields WORSE mean reward0.00752979 versus0.00770364. Re-evaluating identical recorded states with pre-x10 velocity weights gives0.00797674 versus0.00770373: observed-state preference flips. This is exact reward arithmetic, not a counterfactual trained-policy experiment. First30ticks velocity cost41.376, reward0.0053393; final120ticks mean body speed0.00411m/s. At tick285 a10% pose-error improvement changes reward by only~0.000849; halving error gives~0.01530. Large weighted pose errors flatten reciprocal reward; zero-target x10 velocity cost opposes intermediate recovery movement. Strong supported reward/local-optimum explanation; not proof that every stall has identical cause or any proposed retraining change succeeds.

No disabled-motor bug in this row: all motors enabled, reconstructed settled command RMS0.742rad/s, max2.526rad/s. Normalization clipping0.604% across all entries, only channel144 marginally clipped during settled half (10.17at285); broad clipping not supported as principal cause here. Static target velocities zero, so phase settling alone does not explain this static sitting target. No physics/control/learning settings changed or GPU test added. Live trainer78570 healthy ~19.1ktransitions/s. Audit script Labs/RoboticMotionAE/audit_rotation_sitting.py; evidence Saved/MimicKitSlowLoco/sitting-stall-20261110/audit.json and exact-replay.npz. Investigate reward scaling/recovery velocity tradeoff before simply increasing LR; any actual curriculum/reward change still to be requested.

**November 10 slow-loco rotation curriculum LIVE and VERIFIED.** Run `20261110_224244_uefn_slowloco_physics60gamecap_rotation60_2048`, PID42085, existing RTX4000Ada pod `d8zccivcc5kit1`. Resumed latest77489_final, immutable local/persistent SHA8e222414cf44f2c8ed843599e5b9483af9ea4414fdacbc1f28964cc5a20d6617. Optimizer/normalizer retained; two discarded full2048 validation updates passed131072transitions, followed by production advancing77520. Actual early production throughput17269transitions/s (prior run19368; short preflight warmed18932, not a steady-state guarantee). Persistent new checkpoint77490 independently readback-verified. Until-stopped control restored and setup lease released after live verification. Shared regular loco/getup remain stopped; no other allocation or schedules changed.

Crawl/crawl_idle have ZERO sampling/task entries; library/command indices retained for checkpoint compatibility. Existing adaptive sampler continues on remaining tasks; obsolete task statistics reset at this migration. Its vanilla/perturbed task allocation remains adaptive. Rotation+ allocation targets rounded60% inside each current cohort, rebalancing only resetting rows so existing episodes never change phase mode; transient rounding/reassignment deviation can occur until those rows reset. Limp/limp-idle plus starts rotate whole body about worldZ only. Non-limp plus starts draw8000 baked random-local-pose/full3D-rotation samples (1000PHAT poses x8 axis/angle draws), uniform sphere axis and uniform0..360degree angle. Exact all-collider floor support baked offline; minimum frame0clearance1.881e-6m and actual reset FK verified. Runtime samples bank, applies transform/FK; no per-reset floor solver. Existing local joint velocities retained (disabled zeros retained); existing root velocities rotate consistently with the body. No extra random linear/joint velocities or spin.

Plus rows use prior policy phase prediction for both next input and reference/MSE phase; no new phase supervision. Frozen replay uses its own frozen-policy phase predictions. All historical failure checks bypassed on all remaining slow-loco rows. Sole failure: any non-leg COLLIDER BOTTOM on limps/limp-idles strictly below0.15m from first simulated tick. Non-leg includes pelvis/torso/head/arms/hands, excludes thighs/shins/feet. Existing100vanilla/500disabled failure penalties and10second episode timeouts remain. Physics60Hz/policy30Hz, disabled-motor rules, all linear/angularMSE x10 and remaining costs unchanged.

Independent first eight-row production replay reconstruction verified all four weighted losses/rewards, previous-prediction phase timing, and exact collider-bottom failures; normal rows remain clock-based. Viewer8021 and slowTB8035 HTTP200; current local replay synced. New labels identify rotation+; old target spheres/pelvis-box metadata removed for these rows. Evidence `Saved/MimicKitSlowLoco/rotation-curriculum-20261110/{checkpoint,gpu-tests,verified,replay-geometry-phase-verified,source-changes,curriculum-spec,random-starts-report}.json`. Helpers `prepare_slow_random_starts.py`, `prepare_slow_rotation.py`, `rotation_slow_loco.py`, `resume_slow_rotation.py`, `test_slow_rotation_remote.py`, `verify_slow_rotation_replay.py` under Labs/RoboticMotionAE. Exact deployed pipeline is saved in package and hashed source archive; do not overwrite it with older generic pipeline copies. SourceSHA 6361c03079bf1ce06f6331402e755b143d33c48843c2735e0c2385e9eabd7d2d.

**November 10 slow-loco rotation curriculum: validating latest resume.** Clean final checkpoint77489_final downloaded locally and independently verified against persistent storage, SHA8e222414cf44f2c8ed843599e5b9483af9ea4414fdacbc1f28964cc5a20d6617. Existing slow-loco allocation d8zccivcc5kit1 retained under bounded setup lease. Shared loco/getup remain stopped. New random-start bank8000 poses, no crawl sampling,60% rotation+ per cohort, autoregressive next-tick input/target phase, limp-only non-leg collider-bottom<.15m failure with existing100/500penalties. Timeouts unchanged. New remaining-task sampler statistics reset on migration because task list excludes crawl; weights, optimizer and normalizer retained. Validation running before production launch.

**November10 slow-loco rotation curriculum requested; preparation only.** User requests exclude crawl/crawl_idle, allocate60% of each vanilla and existing perturbed cohort to new perturbed+ rows, auto-phase on those rows, limp/limp-idle Z yaw and other motions uniform random3D axis with angle uniform0..360deg. User confirmed rotations ONLY, no previous velocity/spin randomization. Additional instruction: non-limp plus starts also random local pose with no collider-floor clipping at frame0; bake offline. Prepared8000 candidates from1000 existing PHAT random poses x8 new axis/angle draws against frozen slow-loco model; exact floor support, independent box-corner check, minimum clearance1.881e-6m. Saved/MimicKitSlowLoco/rotation-curriculum-20261110/nonlimp-random-starts.npz and random-starts-report.json; helper prepare_slow_random_starts.py. This is not deployed and no trainer stopped/changed for it. All-term-off interpreted as all remaining slow-loco rows, preserving timeouts, except limp non-leg-body below15cm failure. User confirmed COLLIDER BOTTOMS for15cm. No new schedule, separate crawl controller not yet launched. Must preserve10x velocity costs and motion command indices when removing crawl sampling. Existing slow-loco source uses clock phase; new autoreg phase still needs wiring/validation.

**November 10 09:02 CET: slow-loco velocity MSE x10 LIVE and VERIFIED.** Run20261110_085727_uefn_slowloco_physics60gamecap_velmse10_2048, PID30287, existing RTX4000Ada podd8zccivcc5kit1. Resumed latest63235_final (local plus independent persistent SHA6d8cdcee59e1f58c595235d02b7bb7d4184a63e4036825e93cd6b7723ab6a9fa). Both linear_velocity_mse and angular_velocity_mse multiplied10 after learned/legacy row weight selection, across all tasks/cohorts. Learned crawl weights1074.288732187655/40.26388073444957; legacy32.99295890273186/2.7135354813104584. Position/rotation weights, disabled-body exclusions, head3x/active-leg5x relative factors, dynamics, sampling and agent settings unchanged. Config field slow_loco_restored_curriculum.velocity_mse_multiplier=10; validated and migrated through existing resume path. No extra per-step computation beyond existing row multiplication.

Optimizer/normalizer restored, advanced63246 at16327transitions/s; new63236 checkpoint persistent hash independently verified. All8replay rows independently reconstructed for all four MSEs and actual rewards; row velocity weights verified10x. Local HTTP8021 publishes8current rows at63236; TB8035 shows08-57-27 disabled_curriculum_60hz scalars. Setup lease released after verification, exit/pod idle guards retained. Shared loco/getup untouched. Source archive SHA c07b6c61dc5e7d12e56c0fa726929d4c2c0e1073df403049d5558a69a127733d. Evidence Saved/MimicKitSlowLoco/velocity10-20261110/{checkpoint,source-changes,verified}.json and live-verification.json. Helper Labs/RoboticMotionAE/resume_slow_velocity10.py. No schedules.

**November 10: slow-loco velocity MSE x10 restarting.** Latest63235_final locally ZIP/SHA verified and independently read back from persistent storage, SHA6d8cdcee59e1f58c595235d02b7bb7d4184a63e4036825e93cd6b7723ab6a9fa. User requests both linear/angular velocity MSE x10 on all slow-loco rows. Added velocity_mse_multiplier=10 to restored curriculum, applied after learned/legacy row weight selection; position/rotation unchanged, existing disabled-body masks and head/active-leg relative weights preserved. Existing config migration validates the multiplier and carries it across checkpoint resume. Source archived/readback verified c07b6c61dc5e7d12e56c0fa726929d4c2c0e1073df403049d5558a69a127733d. Run20261110_085727_uefn_slowloco_physics60gamecap_velmse10_2048 launching on existingd8zccivcc5kit1; live verification pending. Shared loco/getup untouched. Bounded setup lease keeps GPU through restart; no schedules. Evidence Saved/MimicKitSlowLoco/velocity10-20261110.


**November 9 23:12 CET: slow-loco60 is VERIFIED RUNNING; only shared60 capacity remains pending.** RTX4000Ada podd8zccivcc5kit1, $0.28/hour, run20261109_225948_uefn_slowloco_physics60gamecap_2048, PID491. Reused the verified clean52725_final checkpoint; optimizer and normalizer restored. Advanced through52886 in the initial health monitor, ~20,005transitions/s, finite physical losses and no numerical/backup alerts. A second new checkpoint52904 was independently readback-verified by the uploader (SHA60aff3e50e44d0e5c307a7608cef44f0a96b43125835e26eaa465f0208a14cf4). First production checkpoint also independently read back by the launcher. Roughly ten minutes of actual training observed; no claim of indefinite stability or new Jolt transfer proof.

Independent replay reconstruction passed. Local HTTP8021 publishes eight current slow-loco rows covering the disabled-limb curriculum and correctly reports60Hz. TB8035 has the new22-59-48 disabled_curriculum_60hz run and36scalar tags. Initial remote replay verifier needed its pipeline import path corrected; trainer remained uninterrupted. Observer label corrected from misleading unperturbed to disabled_curriculum_60hz. Runtime is until-stopped, bounded setup lease released, remote pod-wide idle guard reports trainer491 live; local fallback also active. Evidence: physics60-20261109/game-cap-production-verified.json, game-cap-local-viewer-verified.json and initial-monitor.jsonl; active_run.json/live-verification.json.

The one-minute availability automation now targets ONLY one additionalRTX4000Ada≤$0.29/hour for shared locomotion/get-ups. Preserve running slow-loco d8zccivcc5kit1; never allocate a duplicate or stop it while finding the shared GPU. Shared pins339165/166633 and prepared source remain unchanged; latest shared allocation attempt still unavailable. Follow the capacity-wake shared launch procedure and verify BOTH replay feeds. Remove the availability automation after the remaining shared GPU is secured and finish setup/verification in-task.

**November 9 22:57 CET: slow-loco capacity secured, launch setup in progress.** RTX4000Ada podd8zccivcc5kit1 at$0.28/hour is now RUNNING and owned by Saved/MimicKitSlowLoco/pod.json. Reuse it; do not allocate another slow-loco GPU. Bounded setup watchdog expires at1794262648UTC. Validated source/clean52725 continuation is being staged. Shared locomotion/get-ups still have no capacity; keep the availability schedule for that one remaining allocation. No trainer launch claim yet.

**November 9 relaunch readiness: all three branches prepared; GPU capacity unavailable.** Shared60 locomotion/get-up restart from verified339165/166633. Slow-loco restarts only from clean52725_final, with native60Hz physics/30Hz policy and the frozen gameplay angular-speed ceiling. Full2048-world100-update test passed6,553,600transitions with finite physics/learning, zero disabled-motor torque and zero torque-cap excess. Exact packaged source passed another2updates/131,072transitions; CPU curriculum, actual deployment checkpoint migration and64 independent FK projection cases pass. Source ZIP285730becf7a103ad9bc39fd665141bcd92d1df4343c85f074c119c25f653aed is independently readback-verified in persistent storage. No failed diagnostic weights are used.

The body-speed ceiling is imposed at the integration boundary, not claimed as a strict post-step world-speed guarantee or bit-identical Jolt simulation: packaged check measured95.13rad/s maximum body spin after articulation coordinates advanced, versus62.83rad/s at the projection boundary. This distinction is recorded, not hidden. No additional damping, inertia, substeps, gyro cancellation or curriculum changes. The100-update test establishes finite behavior over the tested6.55Mtransitions, not a promise that future physics can never fail; nonfinite/storage guards remain active.

Both Community and Secure RTX4000Ada allocation requests still return no capacity. Both shared jobs and slow-loco are stopped; no paid GPU is running. Keep the one-minute availability schedule active for the two requested GPU allocations. Reconcile provider identities before every allocation; never delete retained disks or use stale checkpoints.

**November 9 replay recovery and slow-loco validation update.** No production GPU is running; RTX 4000 Ada Community and Secure allocation attempts still report no capacity. The one-minute availability automation remains active. Shared60 restart pins remain loco339165 and getup166633. Do not confuse the failed 21:55 launches with running jobs.

The local bridge used to exit on a failure receipt before finishing a larger replay. It now drains final chunks, with bounded corruption retries. `test_bridge_final_replay.py` passed using a real three-chunk locomotion capture and its actual converter. Restored and HTTP-verified 20-row captures for locomotion339165 (walk/run/idle) and recovery166633 in the replayer. Shared relaunch verification now requires current-run replays from both jobs, correct motion coverage and the HTTP viewer response before releasing its setup lease.

Slow-loco is testing the frozen gameplay body angular-speed ceiling, 62.831851959228516 rad/s on all 23 bodies. The original captured passive hand reached374 rad/s before exploding; native training omitted this gameplay setting. Original native bounded-motor integration is retained; the failed free-implicit candidate is removed from the prepared package. The ceiling uses a parent-first generalized-velocity projection, preserving joint axes and root COM velocity; it is not a bit-identical Jolt stepping implementation. Independent 64-case CPU-FK projection checks pass. Full2048-world100-update local validation is still underway; do not launch before its pass and the exact packaged-source check. Clean52725_final remains the only slow-loco restart pin. Helpers: prepare_slow60_game_cap.py and relaunch_slow60_game_cap.py; evidence under Saved/MimicKitSlowLoco/physics60-20261109.

**November9 requested direct native60 launch FAILED before first optimizer update; replacement stopped.** User explicitly demanded launch despite previous diagnostic. Actual production20261109_210757_uefn_slowloco_physics60native_2048 restored verified52725_final on replacementRTX4000Ada os9hq6gzihbco4 at$0.28/hr. At iteration52726, first32-tick rollout, native physics contained nonfinite values and health guard rejected the batch BEFORE PPO optimization. This is an actual NaN/Inf failure, not the finite-speed threshold (which was warning-only). No learned continuation checkpoint accepted. Replacement provider stop confirmed EXITED, retained disks preserved. Original clean52725 remains local/persistent verified; other shared60 trainers untouched. Native setup/curriculum unchanged; no gyro/damping/substep/integrator edits. Explicit launch authorization did not relabel failed preflight or disable nonfinite guard. Evidence physics60-20261109/direct-launch-failure.json and replacement-stop.json. Earlier diagnostic localizes instability to disabled-limb dynamics; other successful shared60 tasks are not proof that these passive-limb cases are stable. Root cause/fix still unresolved. Source archive backup cleanup freed463798807bytes via verified local copies of84oldsourceZIPs; no checkpoints/replays deleted.

**November9 native60 direct continuation LAUNCHED, startup verification pending.** Replacement RTX4000Ada os9hq6gzihbco4 $0.28/hr; run20261109_210757_uefn_slowloco_physics60native_2048 PID456, exitguard457. Restored clean52725_final via persistent download and SHA/ZIP verification. Local/remote source inventory verified at launch; source persistent SHA01c8c3cd1412813264470e7db6f5f291a66604d2251278043249465f501f0413 readback verified. Physics60Hz/policy30Hz,2048worlds, original curriculum/reward/agent settings and disabled-limb caps/friction. User explicitly demanded immediate production launch despite failed diagnostic; preflight stays failed, no false success receipt. Finite extreme-speed added alarm downgraded to one-time informative warning, no clipping/reset/substeps/gyro edits. Native nonfinite/storage failure guards retained. Persistent quota prevented source upload: no obsolete slow-loco replay archives or safely removable intermediate checkpoints remained. Archived84 old slow-loco source bundles locally (verified ZIP+SHA) before removing persistent copies, freeing463798807bytes; newest10sources/all checkpoints preserved. Cleanup receipts and local archives in physics60-20261109. TB8035/replayer8021 observers restarted for this run. Twenty-minute setup guard still active pending first actual updates/backup. Other trainers untouched.

**November9 direct native60 launch requested — replacement setup in progress.** User explicitly directs immediate launch with the established shared60 native setup. Retained afp0gy42twdg26 could not restart (host GPU unavailable); disk preserved. Replacement RTX4000Ada os9hq6gzihbco4 allocated SECURE at$0.28/hr. Resume remains verified52725_final, never stale52757. Preflight remains failed and is NOT relabelled passed; explicit dated launch authorization bypasses only the prelaunch requirement. Added finite high-speed diagnostic is warning-only, matching permissive request; nonfinite/storage checks remain. No physics/gyro/integrator/gain/cap/curriculum change from prepared native candidate. Twenty-minute setup guard active; launch/advancing verification pending. Other trainers and schedules untouched. Receipt physics60-20261109/direct-launch-authorization.json.

**November9 slow-loco60Hz NOT RESUMED — numerical blocker, owned pod stopped.** Latest user requires exactly the established shared60 native physics for gameplay, no gyroscopic/custom-force variant. Those experimental body-force additions were removed from prepared source/config and remote staging; no implicit-integrator backport or dependency upgrade was applied. Native contacts/PHAT-centered limits and existing bounded motor solve are prepared, with only necessary per-world cap masks/head-strength scaling and disabled-leg contact-friction adaptation. Full2048 preflight FAILED at policy tick18: limpR/world110/code7 (both arms and right leg disabled), peak generalized speed7678.10rad/s, disabled motor torque0 and cap excess0. Captured free-motion kinetic energy grew7132J->1251648J before constraints; solved result922087J. This supports a free-integration instability, not incorrect disabled torque; root cause/fix remains unresolved. Existing MJWarp3.5.0.2/Newton1.0.0 uses implicitfast but the bounded motor adapter advances the solved acceleration directly; current upstream full implicit has RNE derivatives, installed one does not. Do NOT silently substitute newer/full implicit, damping, armature, clipping, substeps or a changed curriculum under the user's same-setup constraint. The temporary original body-drag/gyro variant also failed (602rad/s by tick18) and is rejected.

Clean restart pin remains52725_final from20261109_074542_uefn_slowloco_shorttrace32_gae095_2048, SHA7f0ecedb481ab4074ea0a311396b3c04bc79e64344f8d2ab3b996fb96eb6c1da, verified localZIP/SHA and independent persistent readback. Local Saved/MimicKitSlowLoco/physics60-20261109/checkpoint_0052725_final.zip. The attempted custom60Hz branch20261109_095020_uefn_slowloco_physics60_2048 ended52757 and is stale: DO NOT resume its learned state. preflight.json now passed:false; active_run marked stopped_unstable with explicit clean checkpoint pin. Owned slow-loco podafp0gy42twdg26 stopped to prevent idle billing; retained disk preserved. Other shared60 pod/agvm1bwopoo431, trainers and schedules unchanged. No healthy60Hz launch claim. Diagnostics/source receipts and blocked.json under physics60-20261109; native-unstable-world.npz/native-model.mjb preserve exact diagnostic state, bodyforces-* names separate rejected variant. Relevant primary reference: https://mujoco.readthedocs.io/en/stable/computation/ (full implicit handles coupled Coriolis terms; not permission to change solver).

**November9 slow-loco native60Hz approved — validation underway.** User selected established native MuJoCo60Hz setup after the custom frequency-only trial spiked. Adaptation is isolated to slow-loco package: native bounded implicit motors retain per-world cap multipliers (disabled motors omit rows/produce zero torque; head-strength multiplier changes caps, not gains). Per-contact native friction is scaled once before contact constraints using min(body factors), preserving disabled-legs-only0.5 and arms1.0. Existing environment interfaces select these arrays for native or old custom engines. Same2048worlds,30Hzpolicy, no motion/reward/curriculum/noise/GAE changes. Original52725_final is the restart point, never attempted60Hz52757. Added peak-speed accumulation inside existing motor diagnostic kernel so a catastrophic finite spike cannot disappear between batch checks; no state clipping or artificial resets. Full2048 twenty-update validation tests torque caps/zero disabled forces, actual contact friction, finite/sensible velocities and curriculum; pending. Custom diagnostic stopped per selected direction. Other GPU/trainers/schedules untouched.

**November9 slow-loco60Hz initial watch caught instability — PAUSED FOR DIAGNOSIS.** Latest pre-change52725_final remains verified locally and in persistent storage. Frequency-only production20261109_095020_uefn_slowloco_physics60_2048 advanced32updates, but iteration52746 reported velocity losses in billions; next report recovered after resets. Old240Hz run55recorded points had max total11.72, linear1.385/angular1.025. Paused cleanly at52757; this attempted60Hz branch is diagnostic/stale, do not resume its weights. Ten-update finite preflight was insufficient: finite values do not imply plausible physics. Added physical-loss alarm to initial monitor; running bounded2048world reproduction from clean52725. Existing custom bounded motors, disabled-limb masks and friction retained; no solver adjustment chosen yet. Shared60 recovery/full-loco untouched; no schedule. Pod retained only under bounded active diagnostic window.

**November9 slow-loco60Hz transition — validation underway.** User authorizes latest resume and initial monitoring. Confirmed prior240Hz physics/30Hz policy, ~4997transitions/s on retainedafp0gy42twdg26. Existing slow-loco uses ContactTransferEngine bounded motors plus dynamic disabled-limb/strength masks; preserve this solver rather than replacing it with the separate shared60 native implementation. Frequency-only change sim_freq240->60, control_freq30 unchanged; allow60Hz in engine assertion and explicit resume migration, record actual replayphysics frequency. Motor/impulse and drag/contact calculations already consume timestep; no gain/cap or reward scaling. Latest52725_final safely saved, localZIP/SHA plus independent persistent readback verified: 7f0ecedb481ab4074ea0a311396b3c04bc79e64344f8d2ab3b996fb96eb6c1da. Full2048 ten-update discarded test pending, including actual disabled torque zero/caps, finite buffers/weights, exact reward and unchanged curriculum. Old source/config retained under Saved/MimicKitSlowLoco/physics60-20261109. Shared recovery/full-loco trainers untouched. No schedule created.

**November 9 long-trace reversal COMPLETE — VERIFIED RUNNING.** User requested removal of the trial and related schedules. Run `20261109_074542_uefn_slowloco_shorttrace32_gae095_2048` resumes latest checkpoint52180_final (SHA c0de529515194abcb77e85cfe65b1465573ca28ffda94cc2d3c97da94de3a7c7; independent persistent readback verified) with exact pre-trial32-step rollouts, GAE lambda .95 and gamma .99. Latest actor/critic weights, optimizers and normalizers retained; no rollback to52029. All other agent settings match pre-trial config; rewards, physics, terminations and adaptive sampling unchanged. Only agent YAML and explicit reverse resume compatibility modified. Full2048world two-update discarded preflight passed131072transitions; actual checkpoint migration passed. Production verified advancing52181->52184->52191, source inventory/model dimensions, sampler/masks, independent eight-row replay loss reconstruction and new persistent checkpoint SHA readback all pass. Until-stopped control released on retainedafp0gy42twdg26; no provider stop/newGPU. Singleton telemetry observers follow newrun; TB8035/replayer8021 HTTP200. Replay8rows/600s and2%steady-state budget retained (startup capture exempt). Pre-change52029 and latest52180 pins preserved. Review automation assess-long-trace-limp-learning deleted through app tool; no remaining schedules tied to this chat, unrelated shared60 monitor untouched. Receipts `Saved/MimicKitSlowLoco/shorttrace-20261109/{resume-checkpoint,gpu-tests,production-verified,verified}.json`.

**November 9 user-requested reversal of long-trace trial — preparing latest resume.** User rejected continuing the trial; restore exact pre-trial agent configuration (32 steps, GAE lambda .95, gamma .99), retain latest learned weights/optimizers/normalizers. Only agent config and explicit reverse migration changed. Retained owned pod afp0gy42twdg26; no allocation/provider stop. Graceful final checkpoint52180_final from longtrace run saved, persistent verification/preflight underway. Pre-trial rollback52029 remains pinned. Related automation assess-long-trace-limp-learning was deleted through app action; no other slow-loco/limp schedules found. Unrelated shared60 schedules/trainers untouched. Evidence/helpers: shorttrace-20261109, deploy_shorttrace.py, operate_shorttrace.py, test_shorttrace_remote.py. Do not claim relaunched until verification receipt exists.

**November 9 scheduled long-trace review (~two hours): recommend CONTINUE current settings and weights; hard limps remain unsolved.** Read-only review of run `20261109_053358_uefn_slowloco_longtrace128_gae098_2048`, 128 steps / GAE lambda .98 / gamma .99. Compared raw pooled episode counters in equal last-30-minute windows before the change and at review. Failure rates: vanilla limpL 25.04% -> 17.27% (1765/1587 episodes), vanilla limpR 17.82% -> 17.46% (1341/1346); dead-leg-only perturbed limpL 16.15% -> 12.72%, limpR 21.59% -> 12.64%; legless crawl 66.06% -> 59.82% (3489/3365). Hard moving limpL with one extra disabled arm remains 100% (6991/7301); both-arms-disabled limpL and limpR remain 100%. Moving limpR with one extra disabled arm improves 97.11% -> 93.22% (6091/5662), concentrated in one arm mask. All sampled hard-limp deterministic replay cases still fail (12/12); sampled limp-idles finish (20/20). These rotating captures are not matched-seed proof of change. Limp-idle failure counters improve across cohorts; no broad retention collapse detected. Zero failures in agonising motions with disabled terminations cannot establish quality.

The early overall episode-length jump is strongly affected by cumulative episode tracker startup; later interval means are broadly flat. Do not call this a breakthrough or attribute gains causally to the trace change: this is a single continuing run, with correlated episodes and changing adaptive allocations. Current recommendation is to retain the modest improvements and healthy state rather than restore 52029 or change settings again; continued training is not a guarantee of solving the hard limps. Critic loss ~471-539, finite reports through 52164, ~5.18k transitions/s, measured replay overhead 1.74%. No trainer, settings, GPU allocation, backup pin or unrelated run changed during this review. Preserve rollback 52029_final and previous source. Evidence: `Saved/MimicKitSlowLoco/longtrace-20261109/{scheduled-review,two-hour-summary,scheduled-review-replays}.json`. Scheduled assessment completed; automation pause requested separately.

**November9 early long-trace assessment (~96minutes), run unchanged.** User sees early jump then plateau. Verified episode/train_seconds maps to cumulative ReturnTracker mean since restart; ProgressAgent preserves trackers across outputs. Initial128step cohort has only short completed failures: first point2.729s/792episodes, next~9minutes5.761s/14855episodes, latest6.019s/159764episodes. Long10/20second episodes cannot be represented in first128tick point; later cumulative average becomes inert. Reconstructed interval-only mean from differences of cumulative sums/counts is mostly5.7-6.4seconds after startup (one5.04s interval), so plateau is also broadly real, not just smoothing. These aggregates additionally mix adaptive task shares and favor shorter episodes.

Raw pooled completed/failure counters, prior last30 versus trial last30: vanilla limpL25.0%->14.1% (1765/1550episodes), vanilla limpR17.8%->15.5%; limpL extra one arm100%->100% (6991/7372), limpL both arms100%->100%(7931/8399), limpR extra one arm97.1%->94.2%(6091/5845), limpR both arms100%->100%(7929/8253), leglesscrawl66.1%->58.1%(3489/3278). Smoothed per-mask-equal survival for hardlimps changes only: L2 3.18->3.27s,L3 2.88->2.95s,R2 3.61->4.02s,R3 2.84->2.96s. Counts are real episode totals but correlated/shared policy and varying starts; no causal claim for128/.98. No broad retention collapse in checked limp/idles; modest easier-task/crawl gains, no hard-limp breakthrough. First20/middle20/last30 checks show real Lvanilla/crawl gains after warmup and small gradualR2 change. Criticloss1006->482,clipfraction~.25-.28, finite advancing52140, ~5.18ktransitions/s, evaluation1.79% ofwall. Keep authorized two-hour review active; no config/GPU changes. Evidence longtrace-20261109/{early-analysis-data,early-analysis-summary,two-hour-summary}.json. Reports use smoothed survival but raw pooled failure percentages; distinguish these. Early check is not final scheduled recommendation.

**November 9 long-trace trial — VERIFIED RUNNING.** Run20261109_053358_uefn_slowloco_longtrace128_gae098_2048 on retainedafp0gy42twdg26, resumed52029_final with128steps/lambda.98/gamma.99. Three advancing completed-update reports52030->52032->52034 (minute adaptive report emitted after optimizer supplies progress between10-update status writes). Independent eight-row replay reconstruction, unchanged rewards/physical conditions/sampling/masks, actor160/critic169, optimizer/normalizer restoration, source hashes and persistent checkpoint52030 SHA readback passed. Setup deadline released until stopped; no preflight process remains. TB8035 and replayer8021 HTTP200 and newrun listed. Replay budget target remains2%; initial exempt capture showed4.44% during short startup, admission delays later captures to respect steady-state budget; do not claim startup fraction<=2%. Rollback52029/source remain immutable and independently backed up. Assessment schedule assess-long-trace-limp-learning ACTIVE, first check two hours after creation; short prompt directs this document/assessment-plan.json and must pause after first review. No decision to rollback automatically, no new GPU or unrelated training changes. Receipts Saved/MimicKitSlowLoco/longtrace-20261109/{production-verified,verified,assessment-plan}.json.

**November 9 long-trace trial — LAUNCHED, verification pending.** User authorizes latest resume with128-step rollouts and GAE lambda.98, plus a two-hour assessment (continue, revert settings, or restore pre-change checkpoint). Gamma.99, rewards/penalties/physics/sampling, actor/critic weights and architecture, optimizers/normalizers retained; no critic reset/warm-up. Rollback pin52029_final SHA9b74d408d92a7b3367b82d270bce8964ea152bd039951df7978698c49c15eb53,52,482,537bytes: podZIP/SHA and independent S3 readback verified. Previous source/config preserved in Saved/MimicKitSlowLoco/longtrace-20261109. Full2048world2-update discarded GPU preflight passed524288transitions, finite weights/rewards; criticloss893->579, advantage std33.3->27.0, PPOclip.272/.266. Resume migration and all32groups/60tasks verified. Production20261109_053358_uefn_slowloco_longtrace128_gae098_2048 on retainedafp0gy42twdg26, trainer2521/guard2522; bounded20minute verification window due longer updates. Only prepared agent config and explicit train.py resume compatibility changed. Replay8rows/600seconds/2%budget retained. Other pod/trainers untouched.

**Two-hour review:** Read Saved/MimicKitSlowLoco/longtrace-20261109/assessment-plan.json. Run Labs/RoboticMotionAE/assess_longtrace.py with Saved/Robotics/env/Scripts/python.exe: lightweight orchestration, remote statistics, no local ML. Compare equal two-hour windows, first/last30minute per-task failure/survival/tracking cost and allocations; inspect completed counts and deterministic replay. Primary hard movinglimps with extra deadarms; retention vanilla/one-dead-leg limps, limp idles and learnedcrawl. Smoothed correlated estimates, not exhaustive success rates or causal proof. Overall averages confounded by sampling. Continue if useful hard-task gains without sustained retention regression; if broad regression/instability recommend restoring52029/oldsettings; if stable/no gain distinguish reverting settings on latest weights from rollback. State inconclusive evidence. No automatic settings change on review, no new GPU; report recommendation and pause schedule. Preserve rollback checkpoint/source during cleanup. Deployment helpers deploy_longtrace.py,operate_longtrace.py,test_longtrace_remote.py.

**November 9 pre-crawl checkpoint audit — historical evidence, no run changes.** User asks whether the last main checkpoint before isolated crawl had learned the currently failing limps. Found and freshly SHA/ZIP-verified local checkpoint20414_final from20261102_192728; SHA cd4e1569da103b8ab07e2cbd265e0b21415e41e138e0402b984a74837320f99f. Its archive contains its OWN final evaluation/replay at20414 (not merely prior20340 capture). Four recorded moving-limp cases with extra disabled arm(s) all FAIL: limpL cohort2 1.433s/cohort3 3.367s, limpR cohort2 3.600s/cohort3 2.100s. Earlier saved20340 also fails allfour at1.533-3.933s. Both limp-idles complete10seconds in all16 recorded cases across these two captures. Moving vanilla/one-disabled-leg cases mixed: final limpL both10s; limpR vanilla6.4s/perturbed5.433s. Thus hard extra-arm moving limps were already failing before crawl isolation; not evidence of a previously mastered skill lost only during that branch. These are selected deterministic starts/masks, NOT exhaustive success rates or a matched-init latest-policy comparison. No GPU tests, model changes or trainer interruption needed. Compact exact evidence Saved/MimicKitSlowLoco/pre-crawl-limp-audit-20261109/report.json; original checkpoint and source remain safe.

**November 9 deeper limp audit — READ-ONLY, no production change.** Evidence directory `Saved/MimicKitSlowLoco/limp-deep-audit-20261109`. `training-snapshot.json`/`task-trends.json` contain213 reports across~3.9hours; first/last30minute figures are means of smoothed estimates, not raw pooled failures. Hard movinglimp tasks (extra disabled arms) receive~28% of worlds but remain94-100% failures; three-disabled groups remain100%. One-disabled movinglimps improve to~18%failure and vanilla to~22-26%; limp-idle groups0-14%. Sampler-only change has not solved the hard cases.

`replay-diagnostics.json` reconstructs current-run saved replay geometry/reward:24hard movinglimps all fail,16head/8pelvis, means2.56-2.88seconds by group. Valid dead-limb starts, active support leg retained. Mean total positive tracking reward before failure8.6-13.2points, versus500failure charge. The head-strength controller can aggravate recovery, but starts at full strength and declines after a20cmhead drop in23/24cases; do not call it the initial cause.

Frozen probe checkpoint51830 SHA f6c3337853591e4ec758ebc29f2334579a26623e434367b19ff88c69b343b4cd,256worlds/512ticks, no optimizer, existing retained GPU only. Raw data remains on pod in `/workspace/mimickit_trial/limp-deep-audit-20261109/frozen-diagnostic.npz`; compact `probe-summary.json`, `probe-extra.json`, `credit-audit.json` downloaded. Probe uses actual deployed source/config and training noise. Diagnostic quotas initialize from the sampler rather than restoring2048world allocations; group-specific outcomes valid, global advantages not a production-batch claim.132hard-limp failedepisodes: critic start value-204.2 versus observed discounted return-198.3; bias-5.9/RMSE35.2/correlation.746. Reward reconstruction error<=1.52e-5, zero failure bootstrap. Correct unclipped enabled flags; physical clipping concentrated in passive wrist velocities, not broad loss of posture information. Hard-limp standing hip95thpercentile torque52/71/105Nm of400Nm, knee198Nm of500Nm; knee near-cap rate<.4%. Some ankle saturation, also present in successful/easier limps. Do not mistake unused cap for a proof that every pose is feasible.

Offline credit comparison uses the SAME noisy trajectories and fixed value predictions; no training sweep. For2640first20-frame observations from132completed failedhardlimp episodes, current32steps/lambda.95 gives early-advantage correlation.398, sign agreement58.5%, RMSE34.35 against realized full-failure-return minus value.128/.95 gives.600/68.5%/30.98;128/.98 gives.793/77.0%/24.82;128/.99 gives.855/80.9%/20.86. Gamma stays.99. Current32-step targets independently reconstruct to.000458float error. Longer traces necessarily track realized returns more closely and may increase variance; these numbers justify a targeted test, not a guaranteed faster policy.32frames cover1.07seconds while failures commonly take~90frames; the initial state and its failure never shared a32frame update in this probe, although critic bootstrapping still carries failure information across updates. At90frames the untruncated direct GAE weight would be.00426 atlambda.95 versus.06771 atlambda.98. Recommend128steps/lambda.98 before any further sampling, penalty or torque escalation. Keep existing reward/termination/physics and retention floors; protect the latest checkpoint and compare matched sample/wall-time windows if later authorized. **Not implemented or launched.** Main trainer remained unchanged and advanced51830->51870; routine replay overhead1.60%, other pods untouched. One diagnostic process ended normally; an inefficient CPU summarizer was stopped and replaced by a single in-memory NumPy pass, which finished. Helpers `analyze_limp_stall_20261109.py`, `diagnose_limp_learning_remote.py`, `summarize_limp_probe.py`, `audit_limp_credit_offline.py` in Labs/RoboticMotionAE.

**November 9 retention-aware sampling — VERIFIED RUNNING.** Current candidate 20261109_004052_uefn_slowloco_retention_sampling_2048 resumes verified 50729_final on retained pod afp0gy42twdg26, RTX4000Ada $0.28/hour. Only sampling changed; full details and checkpoint SHA in TrainingJournal.md. Supersedes the November 8 harder-task gating proposal: user states all scenarios learnable, so all remain eligible regardless of failure rate.

Sampler v2 uses 60 exact (motion, cohort, disabled-mask) tasks across 32 groups. Reserve 20% vanilla (2% per motion) plus 20% perturbed (equal group floors, divided across masks); allocate remaining 60% globally by urgency. Urgency is .05 + failure + .5*(1-survival_fraction) + 2*max(failure-best_failure-.05,0) + .25*bounded_tracking_cost + 2*max(tracking_cost-best_cost-.05,0). Tracking cost is episode mean of 1-1/(1+weighted_MSE), including motions without failure termination, so no-failure agonising is not automatically considered mastered. Moving crawl with both legs disabled retains 2x urgency. Each motion/cohort group has a 15% continuous cap; ceil floors and integer quotas sum to 2048. This deliberately replaces fixed 10/30/30/30 cohort shares. Completed training episodes only; sparse evidence accumulates until 32 samples. Per-minute EMA alpha=min(.25,n/(n+128)); best metrics begin after 256 recorded episodes. Plans blend 75% previous/25% new, keep assignments where possible and switch only at reset. Replay worlds frozen; no per-reset selection bias toward short failed episodes. Sampler v1 migrates failure priors; v2 assignments, mask IDs, plans, estimates/bests and evidence persist in checkpoints. Per-task cards under sampling_tasks/ supplement existing sampling/ cards.

Latest 50729 preserved with independent persistent SHA readback; actual-checkpoint two-update full-2048-world GPU preflight and 1000 allocation cases passed. Final metadata-only motion-count fix independently tested using actual method AST. Production passed two advancing statuses (50730 -> 50740), independent eight-row replay reconstruction, model/source/optimizer/normalizer checks, sampler v2 state and persistent checkpoint SHA readback. Both watchdog deadlines released until stopped, with subsequent live advancement. Exactly one running GPU; TB8035 and replayer8021 live, gallery preserves60 variants/all32 groups. Initial actual cohort counts617/329/661/441 and208 moving-crawl/two-leg-disabled worlds; future reports adapt these. This is functional verification, not evidence of faster convergence or zero forgetting. Use deploy_retention_sampling.py audit/verify; evidence Saved/MimicKitSlowLoco/retention-sampling-20261109. Preserve all physics/rewards/termination, 8-row/600-second replay and 2% evaluation budget. No new GPU, no local ML.

**November 8 sampling audit — proposal only, live training unchanged.** Audited ~101minutes of current213558 run,93adaptive reports, last30minute outcome totals and nine current-run replay captures. Movinglimp cohort2 failed11275/11275 andcohort3 failed16876/16876; checked10cohort2/3replays fell in1.37-3.20s and crossed head tracking sphere (9/10) and/or pelvis sphere (2/10). Exact disabled body exclusions correct in these recorded boundaries. Last30movingcrawl2legs failure77.80%; one-disabled movinglimps25.74%; perturbedlimpidles12.48% with strong improvement versus first30. Vanilla limpL failure14.44%->51.36%,limpR10.57%->22.62% across first/last30windows; noise-free replay samples too sparse to attribute regression causally. Current sampler1+failure (max2), hard cohort quotas205/615/614/614, minute-local failure estimate, no per-mask aggregation or survival signal. Mean actual row shares last30: vanilla10.01%,crawl2legs8.39%,movinglimp2disabled9.40%,3disabled14.15%,movinglimp1disabled8.70%,perturbedlimpidles20.78%,otherperturbed28.57%. Agonising zero failures is by disabled termination, not mastery.

Proposed initial shares20/20/24/6/12/10/8% respectively; protect vanilla limpL7%,limpR5%,other eight1%each; prioritize one additional dead arm before both arms, keep hardest probes, preserve all eligible groups. Proposed exact-mask stats, rolling20minute failure/survival,5minute bounded reallocation, promote hardest limp sampling only after parent task completion improves. No losses/termination/physics or live allocation modified. Evidence Saved/MimicKitSlowLoco/sampling-audit-20261108/{training-window-summary,replays,limp-terminal-diagnostics,proposal}.json andlast30.csv. Robotics reference: leggedrobotics/legged_gym terrain curriculum increases/decreases difficulty according to progress; proposed percentages/thresholds are our untested choices.

**November 8 cleanup and limp relaunch — VERIFIED RUNNING.** User requested preserving latest progress, removing intermediates and retrying. Independently downloaded/SHA/ZIP-verified49920_final locally (783c219b3dc6b8b2562f880192191b078d88af7661daa182fc7380581f13bdd8);49915 remains protected. Persistent cleanup removed one eligible archive35,151,100bytes, retaining the last two distinct steps per run, finals and pinned rollback checkpoints. No corresponding intermediates existed on the new replacement; old stopped disks untouched. Prior failure was setup deadline accounting, not a reported storage error. Retained25gk01p17tsx3w lacked host capacity; reconciled and allocated exactly one RTX4000Ada Secure afp0gy42twdg26 at$0.28/h. Provider confirmed all other pods EXITED. Recovered49920 to GPU and verified SHA/ZIP; CPU/migration plus actual2048world two-update preflight passed131072samples,32eligible replay groups, finite PPO, restored optimizer/normalizer, support-leg protection and perturbed-only random dead-limb starts. No policy/physics change beyond previously requested limp perturbation flag false.

Production20261108_213558_uefn_slowloco_limp_retry_2048 verified49921->49931, independent eight-row replay loss/reward reconstruction, actor160/critic169 metadata, adaptive cohort state and persistent checkpoint SHA readback. Fixed orchestration: bounded20minute setup, then one fresh10minute verification window after preflight, accounting for165second trainer shutdown reserve. Both local/remote deadlines released until stopped only after production verification. TB8035 contains21-35-58; singleton bridge/dashboard active. Fixed local replay ancestry traversal to skip a parent that saved before producing any replay, while preserving actual incompatible-curriculum boundaries; current gallery60variants/all32eligible groups, source labels preserved. Only local replayer restarted. Eight-row/600second cadence and2%evaluation budget retained. No automation remains. Training journal/topic only; no Unreal changes. Evidence Saved/MimicKitSlowLoco/limp-relaunch-20261108 including cleanup,production-verified,verified,final-provider-status,replayer-gallery; helpers deploy/operate/test/replace_limp_retry and cleanup_limp_retry.

**November 8 capacity attempt ended; NOT RUNNING, timer DELETED.** Candidate25gk01p17tsx3w ($0.28/h RTX4000Ada Secure) reached verified actual49915/full2048world/two-update preflight after cold image pull. All32curriculum groups and correct vanilla/reference versus perturbed/random starts passed. Production203226 launched but the trainer's165second shutdown reserve exhausted the remaining setup window: saved49920_final then stopped before second telemetry/replay verification. Watchdog stopped candidate and provider EXITED confirmed19:37:58UTC. Original6rizfvjruhfird remains stopped and preserved. Full detail/evidence in current TrainingJournal.md. Admission gate now requires480seconds remaining, not180. Approved resume remains49915; do not silently use49920. Automation `resume-limp-perturbations-on-rtx-4000-ada` deleted under unresolved-setup-failure rule. No repeated allocation/retry currently scheduled. Prepared candidate retains source/checkpoint; reconcile it before any future allocation. This supersedes the active timer paragraph below.

**November 8 one-minute capacity check authorization.** User explicitly requested one-minute checks and automatic resumption of checkpoint49915 with restored limp perturbations when an RTX4000Ada becomes available. Follow the prepared restoration entry below and TrainingJournal.md. Reconcile provider pods and local receipts every attempt; preserve stopped pod6rizfvjruhfird and disk, restart it if available or book exactly one replacement RTX4000Ada at <=$0.28/hour across Community/Secure, never duplicates or unrelated pods. Until availability, stay quiet and leave the schedule active. On allocation, enforce bounded20minute setup/watchdog and run the documented actual2048world checkpoint preflight and production verification; no local ML. Restore49915, not newer unrelated checkpoints. Require SHA/ZIP recovery validation, two advancing finite training statuses, correct vanilla-versus-perturbed initialization and limp support-leg/disabled masks, persistent checkpoint readback and working telemetry before releasing deadline until stopped. Pause the schedule after verified launch, cancellation, or unresolved setup failure; on setup failure stop only the owned candidate and confirm billing stopped. Notify only verified launch or meaningful failure/action needed. Follow later user changes. Existing old-task allocation helper refuses duplicate replacement names: reconcile an existing candidate rather than bypassing that guard.

**November 8 restore limp perturbations — PREPARED, CAPACITY BLOCKED.** User requested resume latest and re-enable perturbations now that vanilla limps learned. Prepared config changes only `slow_loco_vanilla_limps` to false. All four limps regain original disabled-count cohorts with supporting leg always enabled; only effective perturbed rows receive randomized dead-joint starts. Vanilla rows retain full reference pose/velocity. Existing adaptive weights, crawl2 bonus, pure MSE,100/500 failure penalties, dead-leg-only half friction and replay settings remain. Retained pod6rizfvjruhfird already EXITED; host restart and Community/Secure replacement attempts all failed for no capacity. No new GPU allocated. Latest persistent checkpoint49915 size35,066,150, recorded SHA1b7eb79b3338dd228b331e087c577538c358264f55a83a595f72ce3f51436ec0; listing/HEAD checked, no local download. Source c2356216a2bca24db6e43b4cdc50c410f8d82ba8b19f031f7b8cd101abf2ba99 uploaded and readback verified. Helpers deploy_limp_perturbations.py/operate_limp_perturbations.py/test_limp_perturbations_remote.py/replace_limp_perturbations_pod.py; receipts Saved/MimicKitSlowLoco/limp-perturbations-restored-20261108. GPU preflight and launch NOT DONE. Resume procedure and required replacement staging/recovery details are in the current TrainingJournal.md entry. No timer created.

**November 8 vanilla initialization correction — VERIFIED RUNNING.** All four limp motions currently map to vanilla and must NEVER use randomized dead-limb initialization, including after adaptive reassignment. All vanilla joints retain reference pose and reference velocity, even the mandatory passive leg. Random dead-limb poses/zero dead-joint velocities apply only to effective perturbed rows: `slow_loco_vanilla_limps:true`, `slow_loco_random_all_dead_limbs:false`, `slow_loco_random_perturbed_dead_limbs:true`. This supersedes the erroneous ALL-dead-limbs initialization described below. Disabled motor/MSE/termination exclusions and friction stay unchanged. GPU preflight passed2048worlds/two updates/131072samples with repeated vanilla pose/velocity equality and adaptive-rebind checks. Production `20261108_082119_uefn_slowloco_vanilla_reference_init_2048` resumes47205_final (SHA81c6f5d555870f46e62bd369f0c0b17e461bfb5ecc083f7efb43ef4245c8cd00) on retainedpod6rizfvjruhfird, verified47206->47216, independent replay/reward reconstruction and persistent backup readback; optimizer/normalizer restored, watchdog released until stopped. Replayer filters inherited incompatible initialization examples and inactive limp perturbations. Helpers `deploy_vanilla_reference_init.py`, `operate_vanilla_reference_init.py`, `test_vanilla_reference_init_remote.py`; receipts `Saved/MimicKitSlowLoco/vanilla-reference-init-20261108`. Other curriculum/physics/loss/termination/cadence settings unchanged.

**November 8 temporary vanilla limp consolidation — VERIFIED RUNNING.** Replace every perturbed limpL/limpR/limpL_idle/limpR_idle task with its vanilla counterpart: mandatory original dead leg only, both arms and support leg enabled; vanilla MSE weights,10second horizon,ordinary limp54cm/limp-idle hand20cm boundaries,pelvis40cm/70tickrecenter,100failure penalty. Disabled leg still excluded from motors/MSE/termination and half friction. Restore randomized dead-joint starts for ALL dead limbs, including vanilla limps and learned legless crawl; enabled DOFs/root remain reference, disabled DOF velocities zero. New reversible slow_loco_vanilla_limps:true and slow_loco_random_all_dead_limbs:true; later disable only first flag to restore extra limp deactivations. Original10/30/30/30 allocation slots retained for adaptive weighting, but effective limb/task cohorts map all limps tovanilla; effective vanilla share consequently increases. Motion/cohort metadata/replay selection use effective tasks (20eligible groups), allocation counters separately preserve slots; no inactive perturbed limp examples inherited in gallery. State keeps assignments and task_override; old failure statistics reset on changed task semantics. Restore vanilla cached geometry/weights/horizons dynamically when sampler changes motion; both forward and reverse reassignment tested. Latest46966_final SHAab6d85a4ab39ee3825c6430bde097646f97e407ae7d000bc4f5d679cb0d07392 saved with independent persistent readback. CPU/migration and2048world2update actualcheckpoint test passed131072samples, finite PPO, random-bank/active-joint checks, masks,friction,boundaries,penalties and sampler/replay invariants. Production20261108_072912_uefn_slowloco_vanilla_limps_2048 on retainedpod6rizfvjruhfird verified advancing46967->46977; independent8row replay loss/reward reconstruction,actual task flags,model/optimizer/normalizer metadata,sampler state and persistentcheckpoint SHA readback passed. Watchdog released until stopped. First live effective cohorts1192vanilla/308one-disabled/342two-disabled/206three-disabled; all limp entries onlycohort0. Local replay verified35variants/all20activegroups; exactlyfour limp entries, allvanilla, proper mandatory dead-leg codes. Parent examples retain original checkpoint/time; inactive perturbed limp entries filtered. No newGPU/laptopcheckpoint transfer;8row600sec replay and2%budget preserved. Helpers deploy_vanilla_limps.py,operate_vanilla_limps.py,test_vanilla_limps_remote.py; evidence Saved/MimicKitSlowLoco/vanilla-limps-20261108.

**November 8 replay continuity across resume — fixed and verified.** The adaptive run had a new local archive, so the scenario selector only contained its first captures. Add explicit replay_parent.json checkpoint lineage, emitted by deploy_slow_policy._observe on future resumes. Scenario gallery inherits missing eligible examples from saved parent captures, prefers current-run examples, stops at unsupported curricula, rejects unrelated/path-traversal capture requests, and retains original labels/ticks plus vanilla-first order. Virtual capture IDs load the original parent payload without copying recordings; existing capture selector/time and overlay show its actual source run/checkpoint. Fixed terminationDiagnostics assuming every row has a pelvis boundary (static/agonising rows do not), which previously left a stale overlay; row selection refreshes overlay even when animation is suspended. Verified 51 variants/all32eligible groups, first10vanilla, inherited agonising_idle at46740 with matching parent-run label and300tick timeline. Only local singleton replayer restarted; training/bridges/cadence/network unchanged. Evidence Saved/MimicKitSlowLoco/replay-lineage-20261108; viewer scenario_gallery.py/server.py/viewer.html and deployment lineage hook.

**November 8 adaptive scenario sampling — VERIFIED RUNNING.** User requested vanilla-first replay ordering, up to2x sampling for terminated scenarios and a stacking2x bonus for moving crawl with both legs disabled. Vanilla rows now sort first in the existing selector; original names/tick counts/arrows retained. New adaptive_slow_rows.py preserves205/615/614/614 cohort sizes, computes1+recent training failure fraction per motion/cohort every60seconds (minimum16completed episodes), and doubles moving-crawl/cohort2 weight to2..4. Normal timeouts and frozen replay episodes do not count as failures. Largest-remainder quotas preserve every eligible group; pending assignments apply only at normal episode reset with all cached motion-specific masks/weights/horizons/boundaries rebound. No active episode retargeting, no reset-frequency probability bias. Sampler counters/weights/assignments/pending plan persist in checkpoints; per-group weight, failure rate, current and target rows log under sampling/. Existing physics, losses, disabled-limb rules,8row/600sec replay and2%evaluation budget retained.
Latest46765_final SHA819d56363a50abc9c77f41b16bce49e1f0fdfb4baaa815939d165c0c6562f1d2 saved and persistent readback verified. CPU allocation/rules and actual-checkpoint2048world2update GPU preflight passed131072samples, finite PPO, sampler roundtrip, replay exclusion and reset-only rebinding. Production20261108_064232_uefn_slowloco_adaptive_crawl2_2048 on retainedpod6rizfvjruhfird verified advancing46766->46786. Independent8row mixed-motion replay reconstruction, source/model/optimizer/normalizer metadata, sampler checkpoint state, live bounded weights/fixed cohort quotas and persistent checkpoint SHA readback all passed. Initial moving-crawl/cohort2 allocation137 versus77 before its bonus; first failure-based report at46769 requested189, applied only as episodes reset. Setup watchdog released until stopped. TB8035 and replayer8021 returned HTTP200. Production receipt production-verified.json. No new GPU or laptop checkpoint transfer. Helpers deploy_adaptive_slow.py, operate_adaptive_slow.py, test_adaptive_slow_remote.py; evidence Saved/MimicKitSlowLoco/adaptive-rows-20261108.

**November 8 replayer layout correction — verified.** User rejected the extra scenario dropdown and changed labels. Removed All scenarios dropdown/count badge; the existing row selector and up/down arrows now browse all saved scenarios. Preserve exact original clip labels and `· N ticks`, original sorting, checkpoint selector, capture time and full loss overlays. Cross-capture selection loads the original payload; explicitly selected historical capture rows override their latest gallery counterparts. No combined synthetic rollout or extra controls. Index v2 retains effective_k; browser verified 49 available variants, learned crawl 78-tick capture and arrow transition to 300-tick vanilla with matching checkpoint and timeline. Training and replay cadence untouched; only local viewer restarted. Supersedes the extra-control UI described below.

**November 8 replayer scenario gallery — verified.** Eight frozen replay worlds per capture remain intentional for the existing 2% evaluation budget, with 600-second requests and rotation across 32 eligible motion/cohort groups. Previously the viewer exposed only the selected capture's eight rows. Added All scenarios selector spanning immutable local captures, retaining the latest received example per motion/cohort/disabled-limb-code; currently all 32 groups and 47 distinct limb variants. Each option explicitly shows its own checkpoint and timestamp; selecting it loads its original capture and row, with original losses/geometry. This is a mixed-checkpoint browsing index, not a simultaneous evaluation or a guarantee that every possible limb combination has already been sampled. New combinations appear when received. Local incremental metadata cache (~43 KB) avoids repeated frame parsing; only one capture resides in the viewer. No cloud downloads, checkpoint transfer, trainer restart or sampling/replay-budget changes. Only singleton local replayer server restarted. Browser navigation/provenance and incremental-cache/add/delete/unsupported-run tests passed. Source: stepper/training/rollout_debug_viewer/{scenario_gallery.py,server.py,viewer.html}. Evidence and backups: Saved/MimicKitSlowLoco/replay-scenarios-20261108.

**November 8 full disabled-limb curriculum restoration - VERIFIED RUNNING.** User clarified perturbations mean dead limbs and requested the prior mix with simple MSE. All10motions restored:205vanilla,615one-disabled,614two-disabled,614three-disabled rows. No arms disabled on either crawl variant; no3-disabled crawls; lying/sitting vanilla-only; limp supporting leg protected. Learned moving-crawl/code12 retains75%hand-reference blend,25cm hands,40x40x200cm no-recenter pelvis box,40%playback,20second horizon, balanced MSE and reference starts. Other rows restore pre-isolation four MSE weights,10second episodes, random dead-limb pose bank, previous limb radii and pelvis spheres/recenters130crawl/70others. Crawl-idle two-disabled-leg playback restored50%. No forward/COM/jiggle/phase auxiliary rewards; retain reciprocal four-MSE reward and100vanilla/500perturbed failure charge, agonising variants remain exempt. Disabled legs only half friction; disabled/enabled arms retain1x. Mixed sphere/box critic uses proper row scales and horizons. Restored fixed motion IDs explicitly survive resets; replay selection rotates across all32eligible motion/cohort groups,8rows/600s with existing2%evaluation budget target.
Latest45164_final SHA00bb9a209a3d3bd6cec82afa5f732bced59b0b3b9d221a3f0722784702a5543a saved and persistent readback verified. CPU rules/boundaries and actualcheckpoint2048world2-update GPU preflight passed131072samples; all10motion/cohort masks, random-dead-limb vs reference starts, nonstacking radii, leg-only friction, finite rewards/parameters and optimizer/normalizer restore verified. Production20261108_000848_uefn_slowloco_restored_mse_2048 on retainedpod6rizfvjruhfird verified advancing45165->45175. Independent8row mixed-motion replay reconstruction passed MSE/rewards/termination metadata; source/model/persistentcheckpoint readback passed. Setupwatchdog released untilstopped; TB8035/replayer8021 returnedHTTP200. No provider stop/allocation or laptopcheckpoint download. Helpers prepare_restored_curriculum.py,deploy_restored_curriculum.py,operate_restored_curriculum.py,test_restored_curriculum_remote.py; evidence Saved/MimicKitSlowLoco/restored-curriculum-20261108.

**November 7 hand radius25cm - VERIFIED RUNNING.** Increased only slow_loco_legless_hand_radius_m from0.20 to0.25m for moving crawls with both legs disabled. Training and replayer share actual row radii; other cohorts unchanged. Keep75% hand-reference blend, hands-air cutoff disabled, balanced pure MSE,500 failure penalty and other terminations/physics. Latest44678_final SHA f960f680738b9fffafa563e92961a7084c4b36eb1316fa8409d6a06d0045ce2d saved and persistent readback verified on retained pod6rizfvjruhfird. Actual-checkpoint2048-world2-update preflight passed131072samples, optimizer/normalizer restored. Production20261107_222048_uefn_slowloco_crawl_hands25_2048 verified advancing44679->44689->44699. All8 replay rows independently reconstructed and both hand radii25cm verified, blended reference/angular targets preserved. Source/model/persistent checkpoint checks passed; setupwatchdog released until stopped. Existing8-row600second replay and2% evaluation budget target unchanged (initial capture remains existing startup exemption). No new GPU/provider stop or laptop checkpoint download. Evidence Saved/MimicKitSlowLoco/hands25-20261107; helpers deploy_hands25.py,operate_hands25.py,test_hands25_remote.py.

**November 7 crawl hand-reference blend75 + hands-air termination removal — VERIFIED RUNNING.** User approved existing preview and requested amount0.75 only for crawls with both legs disabled. New cached pipeline/crawl_hand_blend.py precomputes wrist-local rotations from shortest world-space swing toward authored crawl travel direction, preserving remaining twist. Applies to crawl/crawl_idle when both leg flags disabled; other motions/cohorts remain original. Static crawl_idle retains existing heading-invariant reward alignment. Root/other joints and wrist pivots unchanged; rebuild wrist angular-velocity tables and interpolation-motion masks. Reset poses, MSE rotation/angular targets,50degree reference-hand cutoff and replay reference share blended state. Base motion files unchanged. slow_loco_hands_air_termination:null removes both-hands>2cm cutoff after20; retain balanced four MSEs,500 failure penalty and other rules.
Independent SciPy checks across both reference clips: max quaternion discrepancy1.4173e-6rad, velocities and scope masks passed. Latest41619_final SHA62fc946bd2281f85129ffa02dc5e066640bb51d88c4e29369fc262bf447129d3 saved and persistent readback verified; GPU2048world2-update preflight passed131072samples, restored optimizer/normalizer. Run20261107_075535_uefn_slowloco_crawl_handblend75_2048 on retainedpod6rizfvjruhfird verified advancing41620->41630->41640. All8 replay rows independently reconstructed: blended reference quaternions, wrist angular targets and fixed body origins agree; hands-air flags disabled. Verification normalizes quaternion signs/norms and accepts only the two exact native tiny-angle slerp derivatives within0.0002 of its0.001 threshold (3 CPU/GPU boundary samples; remaining error<0.000064rad/s). Source/model/normalizer and persistent checkpoint SHA readback verified. Setupwatchdog released; until-stopped control confirmed. Preserve600sec8row capture and2%evaluation budget. No GPU allocation/provider stop or laptop checkpoint download. Helpers deploy_hand_blend75.py,operate_hand_blend75.py,test_hand_blend75_remote.py; evidence Saved/MimicKitSlowLoco/hand-blend75-20261107.

**November 7 crawl hand-forward blend preview.** User requested interactive reference crawl/crawl_idle inspection with a0..1 hand-rotation blend. Preview at Saved/MimicKitSlowLoco/crawl-hand-blend-20261107 (localhost8863), generated by Labs/RoboticMotionAE/build_crawl_hand_preview.py from current package motions with SHA provenance. Lightweight NumPy/SciPy FK matches MimicKit grouped spherical-joint convention; no Torch or simulator loaded. Shortest quaternion swing aligns right-hand -X/left-hand +X finger axes with authored world crawl travel direction, preserving remaining twist; idle uses same authored heading rather than tilted pelvis axis. Wrist pivots/body transforms unchanged, geometry rotates about actual wrist. Original/blended views, motion selector, frame scrubber, 0.4/0.5/1x speeds, Space play/pause and looping. Browser verified endpoints0degrees both hands,0.5 half angles, idle end-to-start looping and Space pause. Starts paused and suspends animation when hidden. Reused port if present; otherwise one localhost-only stdlib static server19940, no ML imports. Training/package/pod unchanged.

**November 7 balanced MSE + pelvis-height cutoff removal — VERIFIED RUNNING.** User requested removal of pelvis-above-head termination and pure MSE with comparable terms. Set slow_loco_crawl_posture_termination:null, keeping head-floor null. Remove independent crawl-forward bonus/cap and phase auxiliary (weight0); retain established500 failure penalty and all other termination geometry. Reward now1/(1+sum four weighted MSE)-500*FAIL. Preserve disabled-limb exclusions, head velocity3 and active-limp-leg velocity5 MSE factors, physics and curriculum. Allow explicit-null and fixed calibration migration, and allow phase auxiliary weight0 in OmniPPOAgent.
Calibration on latest replay41347:8equal-weight rows,2041noninitialframes. Old weighted means position4.99180, linearvelocity.071616, rotation4.10701, angularvelocity.157155. Fixed new weights position380.362069, linearvelocity107.428873, rotation54.345209, angularvelocity4.026388 yield2.331894each on calibration data; old total mean9.327577 preserved. Weights stay fixed during training. Source evidence Saved/MimicKitSlowLoco/balanced-mse-20261107/calibration.json.
Latest41365_final SHA5d61a075e11957ecec7cb76811271755064b6d6132473863b83c0d3ea4bd969a saved and persistent readback verified. First preflight caught old positive-only phaseweight assertion; repaired to allow0, repeated full2048world2-update actualcheckpoint preflight passed131072reward samples. Run20261107_053822_uefn_slowloco_crawl_balancedmse_2048 on retainedpod6rizfvjruhfird verified advancing41366->41376->41386 with optimizer/normalizer restore and phaseweighted0. No provider stop/allocation or laptop checkpoint download. All8 replay rows independently reconstructed; fixed MSE weights and zero phase/forward contributions verified, both height-cutoff flags disabled. Source/model/normalizer metadata and persistent checkpoint SHA readback passed. Setup watchdog released; until-stopped control confirmed. Production receipt Saved/MimicKitSlowLoco/balanced-mse-20261107/production-verified.json. Helpers deploy_balanced_mse.py,operate_balanced_mse.py,test_balanced_mse_remote.py. Training journals only.

**November 7 head-floor termination removed — VERIFIED RUNNING.** User explicitly requested removing head touching floor cutoff. It had been active at tick>=20 with head capsule bottom<=2mm. Set slow_loco_head_floor_termination:null and permit explicit-null migration in both resume-validation branches. Existing disabled path clears runtime failure flags; replayer automatically hides disabled condition. Preserve pelvis-above-head posture rule, head tracking sphere,40x40x200cm world pelvis box, all hand/wrist conditions, rewards and single500 other-failure penalty.
Trainer was alive at41235 during preceding status check, not stopped. Latest41242_final gracefully saved and SHA/ZIP+persistent readback verified on retainedpod6rizfvjruhfird. Full2048world2-update actual-checkpoint GPU preflight passed131072reward samples with head-floor spec disabled and failure flags always false. Production20261107_042745_uefn_slowloco_crawl_headflooroff_2048 verified41243->41253, optimizer/normalizer restored, source/model verified, all8replay rows independently reconstructed and explicitly head-floor disabled/no head-floor flags, persistentbackup verified, watchdog released untilstopped. Existing replay cadence8rows/600seconds and2%budget retained. No new GPU/provider stop or laptop checkpoint download. Evidence Saved/MimicKitSlowLoco/head-floor-off-20261107; deploy_head_floor_off.py,operate_head_floor_off.py,test_head_floor_off_remote.py. Training journals only.

**November 6 pelvis world box — VERIFIED RUNNING.** Replaced the absolute pelvis sphere with a world-axis box of full size40x40x200cm (half-extents20cm XY,100cm Z), following the existing slowed reference trajectory with no crawl recentering. Inclusive edges plus existing10-micrometre numerical tolerance. Shared FAIL path preserves one500 penalty; other terminations/rewards unchanged. Critic context now normalizes each axis by its corresponding half-extent, retaining160actor/169critic dimensions and optimizer/normalizer restore.
Latest40664_final saved, ZIP/SHA checked and persistent SHA readback verified on retainedpod6rizfvjruhfird. No checkpoint download, GPU allocation or provider stop. CPU boundary/corner/translation/no-recenter tests passed; full2048world2-update actualcheckpoint preflight passed131072reward samples. Production20261106_235450_uefn_slowloco_crawl_pelvisbox40x200_2048 verified advancing40665->40675; independent8row replay reconstruction, sourceinventory/model and persistentbackup all passed, setupwatchdog released untilstopped. Replayer8021 visually checked: tall cyan box40x40x200cm, per-axis20/20/100cm readout and no-recenter label agree with training. Old replays retain their spheres. Existing600sec/8row replay and2%evaluation budget preserved. Evidence Saved/MimicKitSlowLoco/pelvis-box-20261106; helpers deploy_pelvis_box.py,operate_pelvis_box.py,test_pelvis_box_remote.py. No Unreal changes.

**November 6 extra hand-direction loss removed — VERIFIED RUNNING.** User requested removal of any hand-rotation reward/loss beyond MSE. Set slow_loco_hand_forward_loss:null (entire hand_forward term absent, not zero-weight logging); allowed explicit null in both checkpoint config-migration paths. Other extra hand-jiggle reward and actor regularizer were already disabled. Preserve rotation/angular-velocity MSE,50deg reference rotation termination after20ticks, all other terminations and single500 failure charge, forwardprogress reward and remaining settings.
Latest40043_final SHA60783f0735f3944d0bac6c6352d0489f59bb9509d8e62692084d33511148ba89 saved and persistent SHA/ZIP readback verified on retainedpod6rizfvjruhfird. No laptop checkpoint download. Full2048world2update GPU preflight passed131072reward samples with exactly4bodyMSEterms/no hand_forward, no jiggle reward, correct50deg cutoff and restored optimizer/normalizer. Current20261106_202349_uefn_slowloco_crawl_handmseonly_2048 verified40044->40054; all8replayrows independently reconstruct reward/MSE/termination, sourceinventory/model and persistentbackup verified. Fixed independent verifier's conditional SciPy Rotation import, previously supplied by hand_forward branch; no runtime change needed. Until-stopped released. Replayer and TB20-23-49 current, disabled hand-direction overlay hidden. Evidence Saved/MimicKitSlowLoco/hand-mse-only-20261106; deploy_hand_mse_only.py,test_hand_mse_only_remote.py. No Unreal/game-journal changes.

**November 6 hand rotation50 cutoff — VERIFIED RUNNING.** Replaced100deg WORLD-forward hand-direction termination with either enabled hand full3D shortest quaternion error >50deg against the SAME slowed reference orientation as rotation MSE. Scope remains movingcrawl/bothlegsdisabled; preserves20tickgrace (firstactive21), disabledhand exclusions, soft60deg directionloss and all otherconditions. No Euler subtraction; q/-q invariant, normalized rotations. New crawl_hand_rotation.py, preparedconfig/migration, recorder and replayer angle/cutoff readout (v16-handrotation50).
CPU SciPy256pair/boundary/grace/mask tests passed. Latest39937_final saved and persistent SHA/ZIP readback verified on same retainedpod6rizfvjruhfird; no laptop checkpoint download. Full2048world2update actualcheckpoint GPU preflight passed131072reward samples, masks, oldcone disabled and single500 FAILcharge. Production20261106_200501_uefn_slowloco_crawl_handrotation50_2048 verified39938->39948, optimizer/normalizer restored, sourceinventory/model dimensions verified, persistentbackup and all8 independent replay reconstructions passed. Initial8rows all fail at21ticks on newrotationlimit; strictness explicitly reported, no claim of improvement. Verifier compares halfanglecosine nearzero to avoid float32 acos ill-conditioning (~.04deg at referenceidenticalinit); exact50deg FAILflags still independently required. Setupwatchdog released untilstopped. TB8035/replayer8021 current,600sec8rowcapture/2%budget unchanged. Evidence Saved/MimicKitSlowLoco/hand-rotation50-20261106; helpers deploy_hand_rotation50.py,test_hand_rotation50_remote.py. Gamejournal untouched.

**November 6 evening bridges restored.** Cloud training remained running at39877. Singleton sync bridge/dashboard restored, TB8035 and replayer8021 returned HTTP200 with current run and replay39859. Kept incremental transfers,30sec polls, normal replay cadence and single-thread local numerical libraries. No trainer restart/checkpoint download. Receipt Saved/MimicKitSlowLoco/bridges-revived-20261106-evening.json.

**November 6 requested intermediate checkpoint cleanup — complete.** Deleted2 intermediate persistent archives (64,692,672bytes) and1 matching archive on the owned pod (32,410,024bytes). Latest two distinct steps per run, finals, initial and pinned main/rollback checkpoints retained. Active37778 and37817 SHA/ZIP verified against persistent readback on pod; no checkpoint transfer to laptop under low-data preference. Trainer2923 remained alive at37817, no restart. Receipts Saved/MimicKitSlowLoco/checkpoint-cleanup-20261106/{plan,apply}.json.

**November 6 hand-target timing audit.** Read-only check of deployed source and replay37377: all8rows measured reference playback0.400000 within floating-point error (1.8s source cycle becomes4.5s). Hand termination centers use the same slowed reference poses/rotations as MSE;20cm radii confirmed. Targets follow actual pelvis XY translation, retain reference world height/orientation; predicted phase feedback is off. Training unchanged. Evidence: Saved/MimicKitSlowLoco/hands20-reference-init-20261106/hand-target-speed-audit.json.

**November 6 bridges revived.** Local TB/replayer services were absent; cloud
training remained running (iteration37367). Restarted singleton bridge/dashboard,
TensorBoard8035 and exclusive replayer8021; HTTP200, current run and fresh
replay37333 verified. Incremental transfer cursors preserved,30sec telemetry polls,
normal replay cadence, no checkpoints downloaded and no trainer restart.
Receipt Saved/MimicKitSlowLoco/bridges-revived-20261106.json.

**November 6 hands20cm + reference-motion starts — VERIFIED RUNNING.**
User requested small20cm hand termination radii and removal of fake initializations,
returning to the reference motion as vanilla. Legless-crawl hand spheres now have
absolute radius.20m (not a multiplier), still pelvis-relative. Other spheres and
all recent cutoff/reward settings remain. Both legs remain disabled with their
MSE/torque/termination exclusions. Init changes: no rollout-end bank; no randomized
dead-joint pose or zeroed dead-joint velocity; complete reference pose and velocities
at a randomly sampled motion phase, with existing.4 playback scaling. No forced
frame-zero start. Metadata labels reference_motion, no end-state source/bank.

Changes in slow_loco_disabled.py, train.py resume validation, prepared env_config.
Latest36576_final safely saved and verified on retainedpod6rizfvjruhfird, persistent
backup receipt retained. No provider stop/allocation or large laptop download.
Actual resume configuration migration passed. Full2048world2update GPU test PASSED,131072reward samples, checking exact initial DOF pose/velocity against reference, sampled phase spread,
passive leg motors still disabled, hand radii across resets, all existing reward/
termination invariants and finite critic context. Prepared helpers deploy_hands20.py,
test_hands20_remote.py; evidence Saved/MimicKitSlowLoco/hands20-reference-init-20261106.
Currentrun `20261106_061319_uefn_slowloco_crawl_hands20_refinit_2048` resumed36576_final
on the same GPU. SourceSHA046f0395fead6deecc9faa27296625a6fa46ed68cd1a06592ad5e55d8350ef66
persistently archived/readback and installed with complete inventory match.
Production VERIFIED advancing36587 ->36617, finite training, actor160/critic169,
restored optimizer/normalizer, independent8row reward/termination reconstruction,
and persistent checkpoint36577 SHA readback on pod. Setup watchdog released;
run until stopped. TB8035 run06-13-19 and replayer8021 current. First8replays
all reference_motion/no random bank, handradii.20m, episode lengths5-14ticks.
Independent hand-clearance verifier now preserves recorded quaternion norm
(SciPy normalizes by default); matrix reconstruction matches raw simulator
rotation to<1e-16m here, exact termination flags retained. No training geometry
or cutoff tolerance changed by that verifier repair.

**November 6 continuous pelvis target + both-hands-air cutoff — VERIFIED RUNNING.**
User requested no periodic pelvis-sphere resets and FAIL when both hand colliders
are more than2cm above floor after20frames. Current experiment scope remains
moving crawl with both legs disabled; all other motions/settings unchanged.
Crawl sphere retains55cm radius and target advancement, anchors only at episode
reset, and never forgives accumulated drift during that episode (window0).
Other motions retain their existing recenter intervals. Critic sphere clock is0
for nonperiodic target, with clamped denominator to avoid NaN/modulozero.
New crawl_hands_air.py precomputes8corners of each actual oriented hand box
from collision geometry; GPU lowest-corner worldZ, both >.02m, tick>20. Same
single500 failure charge through shared FAIL union; existing wrist, posture,
headfloor and100deg conditions unchanged. Forwardbonus cap5 remains.
Replayer shows both hand clearances, grace/cutoff, and no-recenter label; v15assets.

CPU tests on POD passed128random rotated box comparisons against SciPy,
2cm boundary,20frame grace, inactive rows,1200tick no-recenter trajectory,
unchanged200tick other-row behavior and episode reanchor. JSsyntax checked.
Gracefully saved latest35942_final on original retained running pod6rizfvjruhfird;
persistent uploader succeeded and local-on-pod SHA verified. No laptop checkpoint
or runtime download, no local Torch/sim, no GPU allocation or provider stop.
Actual resume-config migration passed. Full2048world2update GPU preflight PASSED,131072reward samples checked, finite
updates, both-hands FAIL mask, single500 penalty, critic clock0, forwardcap5.
Current run `20261106_034920_uefn_slowloco_crawl_handsair_fixedsphere_2048` resumed35942_final
on same retained pod. SourceSHAc42efa6c550117986ff2fdf2d3fe89391b1ab9e0e0f703097e3aff7afa7a0b74
verified against every local file, persistently archived/readback on pod.
Evidence Saved/MimicKitSlowLoco/hands-air-no-recenter-20261106;
helpers deploy_hands_air.py and test_hands_air_remote.py. Production verification PASSED:35943 ->35953, source/model/optimizer/normalizer
checks, independent reconstruction of all8replayrows and persistent checkpoint
35943 SHA readback on pod. Both-hand termination fired in1of8firstcapture rows;
all8 have recenterwindow0. SciPy-normalized float32 quaternion cross-check
clearance error<=0.353micrometres; verifier allows1micrometre and still requires
exactly identical FAIL flags. Setup watchdog released; run until stopped.
TB8035/replayer8021 current. No checkpoint deletions or unrelated changes.

**November 6 hand100 termination + speed cap — VERIFIED RUNNING.**
Current run `20261106_022004_uefn_slowloco_crawl_hand100_speedcap5_2048`
on replacement RTX 4000 Ada `6rizfvjruhfird` at $0.28/hour. Original pod
`9snbu59mla2xcd` remains EXITED with disk retained: its host had no free GPU
when the user said go. Exactly one replacement was allocated. Initial resume
used latest checkpoint35483, SHA4ccd2f1709e8ade504f005aafecda3a712d303aebbece9f5277188d29863b8b6,
restored S3 directly to pod. Full2048-world two-update GPU preflight passed,
checking131072 reward samples, finite updates, masks, grace, single500 FAIL charge
and signed forward cap. CPU and actual checkpoint migration checks also passed.

For moving crawl with both legs disabled, either enabled hand >=100deg from
WORLD target travel direction terminates after20frames (first active tick21).
Existing60deg soft loss, rolling-wrist reset and other failures remain; simultaneous
failures receive one500 charge. Replay displays cutoff, grace and termination.
Speed audit found .2343-.2353m/s over full600tickrollouts against .18701m/s target.
Sphere movement .1842-.1893m/s was correct. Unbounded forward reward reached34.88
versus5 at target; cap positive progress bonus at5, preserve signed negative
progress. This removes extra reward for overspeed; it does not physically cap speed.
Sphere .55m/200tickrecenter and .4 motion playback unchanged.

Production verification caught observer metadata still reconstructing uncapped
bonus although training correctly applied cap. Independent reconstruction after
correcting only derived metadata passed. Fixed observe.py, gracefully saved first
continuation at35497_final (SHA35abfc52ba1ed8999ea43fde063ec6f05ecc051bf4ca57aae4f790ff78bb12a2),
then resumed that progress on SAME GPU with corrected recorder. Current source
SHAab6637739ba81ef35a4beb5132fc4b006ecb3c5f62e4744973afed37fa33befb;
persistent source receipt and full inventory verified. The initial setup deadline save reserve triggered a clean save at35509_final
after source/model/replay checks passed; resumed that checkpoint with identical
verified code on the same GPU and a bounded10minute production-confirmation
window. Receipt verified-code-deadline-restart.json records this handover.
`deploy_hand_cone100.py verify` PASSED: advancing35510 ->35520, finite training,
actor160/critic169 inputs, restored optimizers/normalizers, exact installed source,
all8replayrows independently reconstructed including capped reward/cone failure,
and persistent checkpoint35510 SHA readback on pod. Setup watchdog released;
run continues until stopped. Latest verification receipts production-verified.json
and verified.json. TensorBoard8035 and replayer8021 serve current run;
viewer asset cache key v14-hand100-speedcap5. Pending.json marked complete.
Replayer8concurrent rows,600sec cadence,2% evaluation budget; low-data bridges
retain incremental cursors. No checkpoint/runtime archive downloaded to laptop;
no local simulation/Torch, no unrelated pod touched. Evidence and helpers:
`Saved/MimicKitSlowLoco/hand-cone100-20261106/`,
`Labs/RoboticMotionAE/deploy_hand_cone100.py`, `test_hand_cone100_remote.py`.
Never use deploy_hand_fix.preserve() here; it deliberately selects older34872.

**November 6 hand-orientation incentive audit — diagnosis only, run unchanged.**
Exact screenshot checkpoint35440,row4,frame64 verified by root(.696397,.218797,.056208).
Hands159.041/166.800degrees from WORLD target forward; weighted hand loss125.3605,
body four-MSE28.2418. Independently reconstructed angles from viewer basis and
all8rows' recorded rewards: maxangleerror.000894deg, losserror.000331,
rewarderror.0000172 including single500 termination charge. Hand loss IS included
in actual training; not a missing-mask or wrong-direction failure.
Root cause: reward = signed forward + .1/(1+bodyMSE+handloss). Exact frame earns
3.7432417forward + .00064682tracking. Eliminating hand error with body/progress
held fixed gives .00341976tracking: gain only.00277294 (0.0741% of forward reward,
equivalent .104mm/s extra forward speed). Earlier raw-MSE calibration did NOT
make effective reward pressure comparable; reciprocal saturation + poseweight.1
makes it negligible. Raising the same coefficient will not solve that scale issue.
Wrist reset intentionally limits motion/accumulated twist, not absolute direction:
frame64 spans71.44/50.95deg are within93.44/91.30deg budgets, so wrong static
orientation can survive. Screenshot's displayed tracking.003420 is stale frontend
formula omitting hand; current assets already include it. Actual recorded reward
includes hand and matches .00064682. Reload page to load current diagnostics.
Recommendation for approval: preserve free60deg cone, move hand penalty outside
reciprocal tracking and subtract directly from final reward, calibrated against
forward reward rather than raw MSE. No training/reward/restart performed by audit.
Evidence Saved/MimicKitSlowLoco/hand-reward-audit-20261106/audit.json;
stdlib-only reproducible Labs/RoboticMotionAE/audit_hand_reward_20261106.py.
No GPU experiments, downloads or local heavy numerical work.

**November 5 bridge cadence correction — no hourly cap.** User clarified that
normal replay cadence must stay; the goal is eliminating wasted transfers, not
throttling useful telemetry. This supersedes the earlier 5 MiB/hour / 30–60 minute
replay restriction. `Saved/MimicKitSlowLoco/bridge-network.json` now has
metered=false, poll_seconds=30, replay_seconds=0, and uses the original compressed
`/workspace/mimickit_trial/pipeline/telemetry.py`. Every newly generated replay
is fetched; trainer capture interval remains600seconds (10minutes). No trainer,
GPU, reward, checkpoint or source-package changes.
Durable per-run cursors and usage accounting remain in bridge_meter.py: incremental
events, unchanged replays skipped, partial downloads survive restarts. SSH timeout
15seconds, keepalive30seconds x2; singleton observers, no checkpoint transfers.
Local TB8035 and replayer8021 serve local cached data. The optional metered helper
and tests remain available but are NOT active. Earlier capped-mode receipt is
historical only: Saved/MimicKitSlowLoco/metered-bridges-20261105.json.

**November 5 absolute hand direction + accumulated wrist roll — VERIFIED RUNNING.**
User rejected194154run and explicitly confirmed target crawl WORLD travel direction,
independent of pelvis rotation (supersedes earlier pelvis-heading selection).
Restart from that run's INITIALIZATION34872_final, never its later weights.
Rejected35157_final safely archived separately; retained pod9snbu59mla2xcd.
Hand60deg cone now uses fixed targetcycle travelXY; no pelvis input. Same hand
physical finger axes right-X/left+X and squared excess radians, enabled-hand mean.
Recalibrated coefficient38.79580695994729 against same original1664frame capture:
raw.7867558746 -> weighted30.5228290, equal four-term bodyMSE mean. Existing
.1/(1+physical_loss_total) tracking branch and signed forward5 reward unchanged.
Exact screenshot34981row0: old projected pelvis-X heading was -63.64deg while
head/pelvis displacement indicated -24.27deg; worldtarget approximately+X.
Wrist audit: screen-left/anatomical-right wrist accumulates1249.6deg over167ticks,
yet max15ticktravel136deg stays below150.4 budget. Other20srows reach~4200deg.
Existing15tick110%angulartravel retained; ADD non-forgetting episode twist range
about forearm localX. Continuous signed swing-twist unwrapping; near180deg swing
singularity use local axial rotation increment instead of clearing history.
Quaternion sign aligned before extraction; min/max range retained until reset.
Reference dense32769phase samples ranges84.94764/83.00180deg,110%budgets
93.44243/91.30198deg. Same20tickgrace+3consecutive; FAIL500 once via existingunion.
CPU streaming matches independent SciPy exact8badrollouts; allfail22..28. Base
crawl64phase starts x1200ticks passes, including cycle seams. Slow1deg/tick spins
that evade oldwindow fail96/94ticks; sign flips and reset pass. Actualenvhook
proves arbitrary pelvisyaw/tilt leaves handloss unchanged; deadhand masks retained.
Evidence Saved/MimicKitSlowLoco/hand-fix-20261105/; helper
Labs/RoboticMotionAE/deploy_hand_fix.py. No new GPU or checkpoint deletion.
Verified actual34872 checkpoint full2048-world preflight2finiteupdates and131072
reward samples; testupdates discarded. Production34873->34883 advanced. All8first
replay rows independently reconstruct world handloss, rolling+accumulatedtwist
termination and single500FAIL; wrist failures22..33ticks. Actor160/critic169,
optimizer+normalizer restored. Same retained pod, new trainer30984/guard30985.
Current run 20261105_210756_uefn_slowloco_crawl_worldhands_rollstop_2048. Restartcheckpoint34872 SHA
e92117f904140d74b0635719257aaf61ecc494ba5cb205fae33ca689d337020a remains safe.
Source SHA3b065a78cdafcdf68c609ff1ecd6e1a8f5a56b76b1aa0ca92955aa71fcdfc837; persistentcheckpoint readback verified,
watchdog released untilstopped. Firstcapturecost2.467s;
600s target and2%costgovernor unchanged. LocalTB/replayer HTTPdata verifies all8rows
worldtarget and bothhands accumulatedrollrange/budget overlays. Refresh an already
open replayer page to load updated JS diagnostics (server serves no-store assets).
TB http://127.0.0.1:8035/?tagFilter=%5Eloss%2Fhand_forward%24&smoothing=0&runFilter=21-07-56#timeseries
Replayer http://127.0.0.1:8021/


**November 5 crossed-leg audit — read only, no training change.**
Exact screenshot rollout34974 row0 frame5 (root .044707,.305847,.010880 in viewer).
The active XML explicitly excludes left_thigh/right_thigh collision, inherited
from source PHAT exclusions by Labs/MimicKitUEFN/build.py. Self collision defaults
on; dead-limb flags disable torque/MSE/termination, not geometry/contact. Exact
capsule-to-capsule signed clearance from recorded basis and XML geometry: frame0
-17.129cm, frame5 -16.002cm. This rollout_end initialization already contains the
crossed/interpenetrating thighs; original-startrow7 is clear (+2.596/+2.205cm).
Evidence Saved/MimicKitSlowLoco/leg-collision-audit-20261105/audit.json. Proposed
repair: enable thigh pair and sanitize late-state/random initializations before
restarting, to avoid explosive contact correction. No run/settings changed.

**November 5 hand-forward 60-degree loss — VERIFIED RUNNING.**
User selected pelvis heading. Current legless moving-crawl rows only. Physical
finger axes right hand -X / left hand +X, compared in 3D to horizontal pelvis
heading (-X projected onto XY; existing AE +Y fallback below .25 projection).
Normalize simulation quaternions before rotation. Average squared angular excess
above60deg over enabled hands; no cost inside cone, finger-axis roll unconstrained.
Fixed coefficient70.03784824175938: latest saved eight-row replay1664post-init
frames had mean four-term weighted bodyMSE30.5228290 and raw angular cost.43580478;
new weighted mean matches30.5228290. SHA of calibration replay
0efee6df4c075ed757f575d20685018306d35a9b4fc078d85ff683bba9039952.
Loss is appended to physical loss inside existing .1/(1+physical_loss_total),
not a separate subtraction from forward reward. Signed progress5 and FAIL500,
rolling-wrist/head-floor/posture/jiggle/sphere termination all unchanged.
No added termination, physics, network/input, sampling or replay-budget changes.
CPU independent SciPy reconstruction all8rows,60deg boundary, yaw/sign/axialroll
invariance, near-vertical heading, dead-hand mask and row scope passed. Full2048
actual-checkpoint GPU test2finiteupdates,131072reward samples match full formula.
Testupdates discarded. Latest34872_final preserved locally and persistent;
SHAe92117f904140d74b0635719257aaf61ecc494ba5cb205fae33ca689d337020a.
Helper Labs/RoboticMotionAE/deploy_hand_forward.py; evidence
Saved/MimicKitSlowLoco/hand-forward-20261105/. Current launch 20261105_194154_uefn_slowloco_crawl_hand_forward60_2048
on same pod9snbu59mla2xcd, trainer30162/guard30163; bounded watchdog
released after advancing statuses, independent replay and backup readback.
TB loss/hand_forward; replayer weighted loss plus right/left angle and60deg cone.
Production34873->34903 verified advancing with finite parameters; all8replay
rows independently reconstruct MSE, newhandloss, reward andtermination. Actor160/
critic169 and optimizer/normalizer restored. Persistentcheckpoint readback verified;
setupwatchdog released untilstopped. Source SHA2234acb18f43b4eddda2f3de38aede16e75dfb2855f638b06aff10ff2aba9239.
LocalTB loss/hand_forward card and eight-row replayer loss/angle metadata verified.
Initial concurrent600tick capture cost17.284s;
600s target interval retains reserve-next-capture2%budget governor, so expensive
captures can delay the next one. No GPUs allocated or checkpoints deleted.
TB http://127.0.0.1:8035/?tagFilter=%5Eloss%2Fhand_forward%24&smoothing=0&runFilter=19-41-54#timeseries
Replayer http://127.0.0.1:8021/

**November 5 rolling wrist-rotation budget110% — VERIFIED RUNNING.**
User chose angular-travel budget instead of reference-pose-envelope restriction.
Current legless moving-crawl scope; sum shortest hand-relative-forearm quaternion
increments over15ticks (0.5s at30Hz), per-hand maximum over basecrawl at40% speed
multiplied1.1. Fullcycle32768phase-start samples/hand, including wraparound:
right reference136.7289658deg => budget150.4018623deg; left118.1869178deg =>130.0056096deg.
Grace20ticks, same hand must exceed for3consecutive eligible ticks (earliest22).
No reference-phase matching or airborne exemption. Existing head-floor, posture,
jiggle and sphere rules retained; FAIL500 exactly once. History+previous relative
rotation reset from actual initialization; global body rotation does not count.
Motion SHA7b1e3f15843521a6495906629582f50ae2ac5e24841f329f7b62cc274aa3698a,
playbackrate.4 and30Hz checked at startup to prevent stale calibration reuse.
CPU tests: independent SciPy streaming reconstruction all8savedrollouts, all8
rolling exploits caught (original-startrow7tick56), independent4096phase reference
check passes, reset/commonrotation/quaternionsign/grace/persistence/singleFAIL pass.
Helper Labs/RoboticMotionAE/deploy_wrist_budget.py; evidence
Saved/MimicKitSlowLoco/wrist-budget-20261105/. Same retained GPU; no allocation.
Actual34613 checkpoint2048-world preflight passed2finite updates,3171 wrist-budget
failures checked; testupdates discarded. Resume34613_final SHA95d3d516e7fb574a22c188c53ac368caeebdde980eed014b69ee7ed5da5b8ce0
preserved locally and persistent. Production34614->34624;
independent8-row geometry/MSE/reward/termination reconstruction passes,
8rows end at wrist-budget cutoff. Existing500FAIL chargedonce.
Current run 20261105_183054_uefn_slowloco_crawl_wrist_budget110_2048 on retained pod9snbu59mla2xcd,
trainer29338/guard29339; actor160/critic169 unchanged.
Source SHA3d3ba563a85509555173dba8be834df60b1c82a4fc8a13907a5f63bfa2158b93. Persistent checkpoint readback verified;
setupwatchdog released untilstopped. No GPUallocation or checkpointdeletion.
First capturecost2.435s;600s/2%budget unchanged.
TB http://127.0.0.1:8035/?smoothing=0&runFilter=18-30-54#timeseries
Replayer http://127.0.0.1:8021/ shows perhand travel/budget,grace,streak,termination.

**November 5 wrist-roll exploit audit — READ ONLY; no training change.**
Latest saved rollout34433 from170423 run,8 rows. Remote single-thread CPU only,
no simulator/GPU experiments or restart. Evidence Saved/MimicKitSlowLoco/
wrist-roll-audit-20261105/{audit.py,report.json,options.json,axial-check.json,wrist-roll-options.png}.
Snapshot replay SHA bf0bc1efa2d2db9f5600c354cde474ec3cac8fa927f4526c6b5b23a4a0c6843e.
Both wrists have three unlimited XML axes. Existing jiggle termination needs
reversals, permitting steady wrist rolling. Hand-relative-to-forearm quaternion
measurement removes shoulder/elbow/global rotation. Right wrist maximum nearest
reference-pose distance109..127deg across8rows. In original-start row7, axial
swing/twist unwrapping around forearm localX accumulates4423.9deg fromtick20to600,
~12.3turns; projection norm>=.644 avoids twist singularity. Left net-10deg,
range99.2deg. Right row7 max15tick angular travel223.1deg vs fullreferencecycle
max136.7deg at40%; fullspeedreference313.8deg, so fixed180 cap is rate-specific.
Proposals only: nearest ANY reference wrist rotation >60deg for3consecutive ticks
after20grace (phase independent), or >180deg travel over15ticks at40% with same
persistence. Both flag all8currentrows; row7first26vs59. Base sampled reference
passes: nearest deviation<=3.87deg due interpolation; travel<=136.73deg.
Contact-gated variant (hand box lowestZ<=1cm) retains first60deg detections in
currentcapture, but leaves airborne rolling possible. Recommend60deg envelope
first; allows any reference phase plus margin and catches slowrolling as well.
Protection established for sampled reference, not all possible good recovery gaits.
No conditions/rewards/settings deployed; user asked for proposals.

**November 5 head-floor termination — VERIFIED RUNNING.**
User requested head touching floor to fail after20frames. New crawl_head_floor.py
uses the actual XML head_shape0 capsule (not head origin or neck colliders): rotate
its two local segment endpoints into world space, take lowerZ minus radius8.625cm.
Current legless moving-crawl rows only; frame0..19 exempt, frame20+ fails at
clearance<=2mm (contact tolerance). Existing posture cutoff15frames and all other
conditions stay; simultaneous failures charged500 once. Adds replay clearance/grace/
termination overlay and reward/crawl_head_floor_* TB diagnostics.
CPU tests passed exact XML shape,100random orientations against SciPy oracle,
frame19/20 boundary, excluded motion, actual done hook and no double500.
Checked saved reference poses minimum clearance30.46cm. Latest34248_final preserved
locally+persistent before retained-GPU preflight; SHA
08cf5783ba363803bef594a8ff08614755a81f3b71c2a8705bd495a6ea6c94b2.
Helper Labs/RoboticMotionAE/deploy_head_floor.py; evidence
Saved/MimicKitSlowLoco/head-floor-20261105/. No new GPU or checkpoint deletion.
Verified2048-world actual34248 preflight:2 finite updates,4210 head-floor
failures checked. Production34249->34259; independent8-row geometry/MSE/reward/
termination reconstruction passed, all8 end at head-floor cutoff. Persistent
checkpoint readback and source hashes verified; watchdog released until stopped.
Current run 20261105_170423_uefn_slowloco_crawl_head_floor_2048 on retained pod9snbu59mla2xcd,
trainer28314/guard28315; actor160/critic169 unchanged.
Source SHA8965b8583b23b9e28e1902ea5e1fc939dd40922174a21d80b72e9c2c6700e41d.
First replay overhead2.33s; existing600s target/2% governor unchanged.
TB http://127.0.0.1:8035/?smoothing=0&runFilter=17-04-23#timeseries
Replayer http://127.0.0.1:8021/ serves34249 with per-row head-floor overlay metadata.

**November 5 local bridges revived.** After local services were absent, restarted
slow-loco bridge/dashboard via singleton observe(), TensorBoard supervisor8035
and replayer8021. Fresh telemetry confirms training iteration 34165;
replayer capture34082 synced. Both pages HTTP200; latest ten TB runs retained.
One worker per service (venv launcher/child pairs are not duplicates). No remote
training restart or settings changes. Receipt: Saved/MimicKitSlowLoco/bridges-revived-20261105.json.

**November 5 pelvis/head posture cutoff — VERIFIED RUNNING.**
User identified rollout31602 frame50, row0/late bank7,230ticks, run064519.
Exact recorded body origins: pelvisZ .359935462474823m, headZ .13451993465423584m.
Reset when pelvis_world_z-head_world_z >= .22541552782058716m, from tick15
(0.5s at30Hz); ticks0..14 exempt. Applies to moving crawl with both legs disabled,
matching the active experiment. Other motions/cohorts unchanged. World vertical,
no pelvis-rotated frame or absolute height threshold. Same500 FAIL charge once,
including simultaneous sphere/jiggle/posture failures. Existing critic already
observes body heights and episode age; actor160/critic169 contracts unchanged.
Reference-crawl poses in that full capture never cross (max gap .0017501116m).
Exact bad replay first crosses at tick50. CPU actual done-hook tests cover equality,
grace boundary, excluded motion and no double penalty. Actual latest31704 checkpoint
2048-world GPU preflight:2 finite PPO updates,1188 posture failures checked before
reset. Preflight updates discarded; production resumes saved31704, not preflight.
New metadata and replayer overlay show height gap/threshold, grace and termination;
TB reward/crawl_posture_termination_per_1000_ticks and new_failure variant enabled.
Initial080451 launch was rejected before training by the separate Run-LR config
validation branch. Corrected both validation paths; executed the actual launcher
block against31704 successfully. GPU remained allocated; no training progress lost.
Signed forward reward, disabled-action PPO, critic context, physics,90% recovery
bank,20s episodes, existing spheres and replay600s/2% budget remain intact.
Verified 31705->31715; independent eight-row MSE/reward/FAIL
reconstruction passes, 8 replay rows end at the posture cutoff.
Persistent checkpoint SHA readback verified; setup watchdog released until stopped.
Current run 20261105_081017_uefn_slowloco_crawl_posture_cutoff_2048 on retained pod9snbu59mla2xcd,
trainer27557/guard27558. No extra GPU or checkpoint deletion.
Latest31704_final preserved locally+persistent SHA50bea1a2c66037f5bd972dcd9d33a8868a7a9a63088314c618a6aadbba11e863.
Source SHA8aa775d3575b8ad644cd0c731f2f90004ef9e9175d1eef4bd1d7a6afeb6fb5c9.
Helper Labs/RoboticMotionAE/deploy_crawl_posture.py; tests test_crawl_posture_remote.py;
rule crawl_posture_termination.py. Exact training wrapper stays in
Saved/MimicKitSlowLoco/package/pipeline/train.py; do not overwrite with generic.
Calibration, CPU/GPU, resume and verification receipts:
Saved/MimicKitSlowLoco/head-below-pelvis-20261105/ .
TB http://127.0.0.1:8035/?smoothing=0&runFilter=08-10-17#timeseries
Replayer http://127.0.0.1:8021/ .

**November 5 attribution of the post-fix episode-length rise — read-only.**
Current run064519 remains unchanged/running. Remote single-thread CPU inspection,
no GPU allocation, physics rollouts, restart or learning ablation. Evidence in
Saved/MimicKitSlowLoco/progress-attribution-20261105 (collect/probe/summarize plusJSON).
Logged speed old last10 mean8.23cm/s -> new last5 mean10.35cm/s (~26%).
Current cumulative train length6.07->7.37s is partly a reporting change: tracker
now persists across outputs. Reconstructing non-overlapping completed cohorts
still shows6.07s initially then7.31,7.24,7.48,7.60,7.63,7.93,7.81s. Not solely
a smoothing artifact, but startup completion censoring prevents a clean causal ratio.
New small frozen test captures7.03,7.88,7.73s; not yet a monotonic test trend.
Old episode/test_seconds is not populated for new runs; new equivalent is
evaluation/sampled_seconds, eight episodes versus previous full2048 evaluation.
Same seven OLD late-state trajectories rescored: discounted forward contribution
1.2407 ->127.6686, no behavioral change. New objective rewards net pull/pause and
gives progress meaningful weight againstFAIL500; leading explanation for movement.
Critic probe of18 identical bank physical observations with changed sphere-only
context (target49.5cm ahead vs centered, radius55cm) reduces predicted return by
54.74 on average at model31469. Old160-input critic cannot distinguish these.
This demonstrates learned context use, not calibrated value accuracy or a causal
learning ablation. PPO clip fraction22.53%->14.59%, consistent with removing14dead
dimensions but not proof of its separate causal share. Useful recent throughput
~5.1k/s vs prior audit~2.7k/s. Global output resets also no longer truncate episodes.
Saved replay bank IDs overlap but initial velocity/phase differ; rejected as a
matched-initial-state comparison. All fixes landed together: no exact single-factor
attribution is established. Do not interrupt the successful run to test speculation.

**November 5 progress/critic/evaluation fixes — VERIFIED RUNNING.**
User approved the four deep-audit fixes, including critic context, with replay
target600s and evaluation budget2%. No further physics/curriculum changes.
Crawl/code12 reward:5*dot(delta_pelvis_xy/dt,target_xy)/||target_xy||² +
.1/(1+weighted physical MSE). Signed/unclipped net progress: backward subtracts;
equal displacement earns equal undiscounted progress despite pull/pause.
FAIL500 once, existing jiggle/sphere termination,90%18-state recovery bank and
all physics remain. Other motions retain reciprocal tracking reward.
PPO rollout/optimization log probabilities both exclude disabled motor DOFs.
Actor160inputs/34commands unchanged. Critic169inputs adds sphere offset/radius,
clock,radius,enabled,remaining horizon,jiggle streak/warmup. Initial new columns
and SGD momentum zero; old actor/value predictions preserved by migration.
Jiggle counters summarize rather than encode the complete15-frame detector history.
Full actual2048-world checkpoint preflight passed four finite PPO updates,
masked actor/critic sample exclusion, frozen replay policy and independent reward
reconstruction. These tests establish correctness, not improved learned gait.
Full-batch serial evaluation removed. Eight frozen-policy replay worlds share
physics with2040 learning worlds; all eight are excluded from both optimizers and
phase auxiliary loss. Checkpoint output no longer resets the whole training batch.
Replay target600s is subordinate to the2% budget. Admission reserves the complete
next capture: max(15s,1.15*largest measured capture), in addition to all spent cost.
One startup capture is allowed to measure cost; its startup cumulative fraction
can exceed2%, and its debt is paid before another capture. CPU dispatch, GPU events
and reserved-world capacity are conservatively charged separately. This is a
measured-cost governor, not a guarantee against arbitrary future runtime spikes.
Preflight capture10.13s/600=1.69%; first production11.65s=1.94%; second production
12.99s=2.16% at exact600s, so the latter did NOT pass a fixed ten-minute2% claim.
The scheduler was corrected to reserve future cost rather than only repay old
cost. A32-capture variable-cost scheduling test passed <=2% after bootstrap.
Throughput subtracts resumed lifetime samples. TB includes budget and sampled
eight-row metrics; sampled evaluation is not a full-population evaluation score.
Production advanced 31378 -> 31388; independent eight-row
reward/FAIL reconstruction, source hashes, actor160/critic169/normalizer160,
optimizer restoration, learned critic context weights and persistent checkpoint
SHA readback passed. Setup deadline released to until-stopped.
This continuation's complete startup capture cost 12.146s
(nominal 2.024% at exactly600s).
Its next capture reserves 15.000s and cannot start
before elapsed 1357.3s, plus the output cadence gate.
Current run 20261105_064519_uefn_slowloco_progress_critic_masked_2048, retained pod9snbu59mla2xcd,
trainer26459/guard26460.
Resumed checkpoint_0031377_final.zip; local+persistent SHAb3949668c0da1758cd99ce65e93f45badcc4eb44ff188e1191e43889218033eb.
Source SHAafc713eb4210261702e89bb42e6ba6296aeb9da04eb7a8b7dc6ba5bcbbe0a70d.
Original31303_final,31336_final and31377_final preserved; pre-experiment main untouched.
No new GPU, checkpoint deletion, or local Torch/physics workloads.
Helpers: Labs/RoboticMotionAE/deploy_progress_learning.py and deploy_progress_budget.py.
Source ProgressAgent: Labs/RoboticMotionAE/progress_policy.py. Exact deployed wrapper:
Saved/MimicKitSlowLoco/package/pipeline/train.py (do not replace with generic wrapper).
Receipts: Saved/MimicKitSlowLoco/progress-fixes-20261105, cadence and budget-reserve.
TB http://127.0.0.1:8035/?smoothing=0&runFilter=06-45-19#timeseries
Replayer http://127.0.0.1:8021/ . Training bridge/dashboard are singleton services.
Learning improvement still requires a matched-checkpoint comparison.

**November 5 forward-learning deep audit — READ ONLY, production unchanged.**
User asks why progress is extremely slow. Source-verified retained run advanced
31216->31236. Analyzed76reward logs/130PPO logs and32saved episodes (24recent),
using one low-priority remote CPU thread, no GPU allocation or physics sweeps.
First/last10 logged speed6.90->8.20cm/s (~19%), forward reward.02055->.02059.
Confirmed instantaneous target-speed matching penalizes pull/pause motion:
half time2x target/half stopped has target-average progress but zero extra reward.
21recent late episodes discounted forward+1.17 vs terminal-103.96; full dense+3.67.
Actual sphere class counterexample proves identical physical observations with
different hidden anchors can have opposite next-tick failure outcomes. PPO still
includes14dead leg outputs in its34D likelihood, adding avoidable variance.
Latest full evaluation152s per300s cadence; ~5449training vs2680wall transitions/s.
Upstream Samples_Per_Second incorrectly includes pre-resume samples in numerator.
Recent causes21pelvis/3head,zerojiggle; independent reward error<1.47e-5; engine
bank observation reconstruction validated<1.16e-5, no broad normalizer failure.
Recommendation, NOT DEPLOYED: signed net-forward progress dominant over pose,
consistent dead-action likelihood mask, critic sphere error/age, small replay
cohort instead of frequent full2048 evaluations. No claim of proven causal shares
or sustained mechanical gait capacity. Full evidence and limitations:
Saved/MimicKitSlowLoco/progress-audit-20261105/REPORT.md. Live run/config/checkpoints
remain the reciprocal2048 run below; do not treat proposals as current settings.

**November 5 global reciprocal reward — VERIFIED RUNNING.**
User approved fixing reward saturation for all slow-loco motions/cohorts and
resuming latest. Shared tracking reward1/(1+sum weighted physical MSE), replacing
exp(-sum); same targets, weights, body masks. All10motions inherit this shared
transform, including temporarily disabled motions; crawl-only selection retained.
Forward reward remains legless-crawl-only maximum.07531281706484844, fixed calibration
on30427/30439 using1843/205 start proportions. FAIL500 retained once; all physics,
termination,optimizer/normalizer,90% late starts,20s horizon and300s replay unchanged.
CPU actual shared reward method400synthetic rows,strict migration,old/new independent
replay reconstruction passed. Production8-row replay matches reciprocal+forward
minusFAIL500; late-start pose rewards.0199–.0408,forward.0190–.0340 on first capture.
Latest30465_final preserved locally+persistent SHA
3d559b9b7c82a88bd6ea4a4f33747a2871edbe283d3fecba4e96beb70dda1c24.
Resumed on retained pod9snbu59mla2xcd, trainer24108/guard24109; no new GPU.
Run20261105_002134_uefn_slowloco_disabled_curriculum_reciprocal_2048.
Verified30466->30476,1,997,340,672samples;160inputs and optimizer/normalizer restored.
Persistent new checkpoint SHA readback verified; watchdog released to until-stopped.
TB8035 new00-21-34 run plus9previous, replayer8021 HTTP200/current mirror verified.
Laptop interruption reconciled before retry: old trainer finished cleanly, no duplicate;
remaining inference checks performed remotely. Observer/server singleton controls used.
Source6e5474c0113d0d1af7b156fa595f8d5d6346d76123ca2d584cf4495cc9354808.
Helper Labs/RoboticMotionAE/deploy_slowloco_reward_fix.py; evidence
Saved/MimicKitSlowLoco/reciprocal-reward-20261105. Critic inputs unchanged; no learning
improvement claim yet. Original main pre-experiment rollback remains untouched.

**November 4 late-start stall investigation — READ ONLY.**
48 deterministic saved episodes (30306–30374):42 tail starts average4.06cm/s,
3.30s;6 original starts9.77cm/s. Latest tail examples4.92cm/s;original11.54cm/s.
43 pelvis sphere failures,5 head,zero hand/jiggle; first crossing matches final.
All retain FAIL500. Eleven identical bank-state comparisons:8 improve speed,
3 decline; not evidence of broad collapse. Confirmed pose-reward saturation:
tail mean exp(-MSE)=1.636e-9 versus forward.004135; old forward calibration used
initial near-reference frames and is unrepresentative of current90% tail starts.
Code audit confirms FAIL return/bootstrap path and active finite PPO; no missing
penalty bug. Critic lacks sphere displacement (existing observation aliasing).
CPU bank inference using actual30305 resume model: finite actor/critic, correct
limb flags;15/2880 features clip, only torso/head orientation channels18/24.
No catastrophic normalization failure. Critic start values -101..-229.
Source hashes match running provider. No run/config/physics changes or new GPU.
Recommend restoring dense reward sensitivity on actual late-state errors before
another training change; critic-only sphere-error input is a separate proposal.
Evidence Saved/MimicKitSlowLoco/late-start-stall-audit-20261104/REPORT.md.


**November 4 rollout-end starts90% — VERIFIED RUNNING.**
User increased late-rollout initialization60->90% and explicitly retained FAIL penalty.
Fixed1843/2048 late-state rows (89.9902%),205 original rows. Same18-state bank SHA
286864237d82e12171391e939526ea2dde889eb7dc050e95089268b9231d7453;
pose/velocity/phase restoration, physics, rewards,20sec horizon and all termination
rules unchanged. FAIL subtracts500 once for both start types; normal TIME uncharged.
Replayer now guarantees7 rollout_end and1 original example each capture, rotating
world selection. This display sampling does not change training allocation.
Actual bank loader/replay selector CPU checks passed at60/90% over400 capture rounds;
prior full2048-world reset/velocity/phase/GPU preflight reused for unchanged restore.
Resumed newest30305_final on retained pod9snbu59mla2xcd, no additional GPU;
run20261104_230424_uefn_slowloco_disabled_curriculum_crawl_endstarts90_2048,
trainer23177/guard23178. Verified30306->30316,1,986,854,912samples;
optimizer/normalizer restored. Eight-row replay independently verifies rewards,
FAIL500,1843/205 allocation,7/1 examples and exact saved initial poses/velocities.
Persistent backup SHA readback verified and until-stopped released; TB8035 and
replayer8021 HTTP200. Latest30305_final is safe locally+persistent, SHA256
501181fce7e9bc92692b7df8d8adc45c6e3d24764e8c54bf99fd1db294547198.
Source096e034216ef3448d3de9b9595226264a4aecfc3bcddccd796775903001b875f.
Evidence Saved/MimicKitSlowLoco/crawl-endstarts90-20261104; helper
Labs/RoboticMotionAE/deploy_crawl_endstarts90.py. No learning-improvement claim.

**November 4 rollout-end starts60% — VERIFIED RUNNING.**
User requested practicing continuation from poses reached near rollout ends.
Resumed latest30213_final on retained RTX4000Ada pod9snbu59mla2xcd;
run20261104_222217_uefn_slowloco_disabled_curriculum_crawl_endstarts60_2048.
Fixed stratified1229/2048 rows (60.0098%) sample18 late states from8 checkpoint30195
rollouts;819 rows retain original reference/dead-leg random initialization.
Late states selected in final second with5cm enabled head/hand sphere clearance.
Preserve actual body pose, reference phase and linear/angular/joint velocities;
only common XY translation removed. Native Newton inverse kinematics precomputed
joint/root state; runtime bank loading SHA-verified. Fresh episode clock, jiggle
history and pelvis XY anchor; authored height and existing sphere rules retained.
No reward/physics/loss/termination/horizon changes:20sec,forward.021102850361916548,
FAIL500,hands162cm,head54cm,pelvis55cm/200ticks,40% crawl,half dead friction.
Both replay start types labelled original/rollout_end with bank/source provenance.
Full2048-world preflight passed exact pose/velocity/phase restoration, no initial
termination, isolated partial resets and3 resumed finite PPO updates. Production
30214->30224,1,980,825,600samples, optimizer/normalizer restored;8-row replay
independently reconstructs rewards and matches saved start poses/velocities.
Persistent backup SHA readback verified; until-stopped control released. TB8035
and replayer8021 HTTP200. Initial new mixture eval4.276s; original replay starts
9.43–12.73s,late starts1–4.4s. No learning-improvement claim; aggregate lengths now
mix different starting distributions, so not directly comparable to previous run.
30213_final protected locally+persistent, SHA256
6994546ee0659585b8126cd97651e524eaf3f91543e09b742d2fb93a6df5040b.
Bank SHA286864237d82e12171391e939526ea2dde889eb7dc050e95089268b9231d7453;
source57a31f67d0a3d311e66bdf46b7a2129dc5a93928d97644cef99947f096649353.
Evidence Saved/MimicKitSlowLoco/crawl-endstarts60-20261104/README.md and receipts;
helpers deploy_crawl_endstarts.py,preflight_crawl_endstarts.py,crawl_end_states.py.
Packaged train.py was patched against the exact prior live package; preserve its
other differences from canonical Labs/MimicKitTraining/train.py on future updates.

**November 4 episode-length investigation — READ ONLY, run left active.**
128 saved deterministic episodes:121 pelvis failures (all behind target),7 head;
no hand/jiggle failures in this sample. First sphere crossing matches final frame
in all128. Speed flat ~10.8cm/s vs18.7cm/s target. Early/late32 replay means10.46->
9.94s, but seven identical initial poses10.188->10.138s: mostly plateau; modest
population decline, no evidence of broad collapse from that small paired sample.
Train graph sawtooth is completed-episode reporting bias after each evaluation
resets all worlds/statistics (e.g.80 short completions vs~2150 later). Latest full
Eval30146 is10.007s;20s horizon remains intact. Reward audit: exp(-MSE) saturates;
after60ticks newest replay mean pose reward3.76e-8 versus forward.00932. Aggregate
calibration parity is dominated by initial low-error frames. No fix/restart applied.
Status advanced30137->30157. Evidence/report:
Saved/MimicKitSlowLoco/episode-trend-audit-20261104/REPORT.md.

**November 4 forward reward /20s — VERIFIED RUNNING.**
User requested restoring forward reward, weighted comparably to total MSE, and
doubling episode horizon10->20seconds (300->600ticks).
Measured latest8-row replay,2118 nonterminal/noninitial ticks: mean four-MSE sum
27.03377118, mean exp(-MSE) reward0.01116334221, signed unit forward mean0.51460328,
mean absolute unit forward0.52899688994. Fixed coefficient0.021102850361916548
matches mean absolute forward contribution to mean MSE-derived reward on that sample.
Old coefficient5 would yield mean forward2.5730164, far larger. Fixed calibration
prevents reward scaling being manipulated by changing current pose loss; not an
adaptive weight or guarantee of equal future contributions. Signed shape unchanged.
Retain MSE+phaseMSE, FAIL500, sphere/body-jiggle conditions, hands162cm, pelvis55cm/
200ticks, playback40%, half dead friction,300sec replay cadence. COM, actor jiggle,
action-bound shaping remain off. Existing mse_only config flag now means MSE base;
explicit slow_loco_crawl_forward_reward adds calibrated reward and row metadata
reports mse_only=False,mse_base_only=True. Exact checkpoint migrations tested.
Latest29946_final saved locally+persistent, SHA256
393c16daf73e1948c55a808997a6cde601c8dcdd99c48667a586910b66a70f74.
Launched20261104_202641_uefn_slowloco_disabled_curriculum_crawl_forward20s_2048,
retained pod9snbu59mla2xcd, trainer20611/guard20612. Verified29947->29957,
1,963,327,488samples; optimizer/normalizer restored. All8 replays independently
reconstruct weighted signed forward + exp(-four MSE) - FAIL500. Recorded maximum
0.021102850361916548 and horizon20sec; initial lengths281,196,342,298,342,298,346,365
(failure remains able to end episodes before600). Hands1.62m, pelvis.55m/200ticks,
rate.4 confirmed. Persistent checkpoint SHA readback verified; until-stopped released.
Replayer8021 HTTP200 with dynamic reward maximum and TB20-26-41 served.
No improvement claim; weight calibrated to prior replay, not guaranteed future parity.
Sourceaaa5d405a3799822c33638d957f506843f50aecedb9d29694801ab28410f0877.
Replayer assets/mimickit_losses.js now displays metadata maximum instead of hardcoded5;
viewer.html cache key13-forward-calibration (standalone stepper rollout_debug_viewer).
Evidence Saved/MimicKitSlowLoco/crawl-forward20s-20261104; deploy_crawl_forward20s.py.

**November 4 crawl MSE-only / hands162 — VERIFIED RUNNING.**
User requested removing non-MSE losses and doubling current hand spheres; explicitly
confirmed KEEP termination penalty. Isolated two-dead-leg crawl continues at40%.
Four weighted body MSE terms and auxiliary phase MSE retained, with existing head
velocity weighting and dead-limb exclusions. Removed flat COM band loss, independent
forward reward, direct actor command-jiggle regularizer and action-bound regularizer.
PPO/critic optimization retained. Sphere/body-jiggle termination and FAIL500 unchanged.
Hand spheres81->162cm for moving crawls with both legs disabled; pelvis55cm/200ticks,
head54cm, friction0.5 and300sec replays unchanged. New explicit env flag
slow_loco_crawl_mse_only permits only these exact checkpoint-config migrations.
Actual-method CPU tests passed: pure exp(-four_MSE_sum) reward, four loss columns,
exact config migration,160 motion/code radius cases, repeated/reset-to-base checks.
Latest29289_final saved locally+persistently, SHA256
f3ef058a3e993eb336e5de5b297a3cece3b210bbd2df3ef214cc86bd340cd4b9.
Launched20261104_170100_uefn_slowloco_disabled_curriculum_crawl_mse_only_2048
on retained pod9snbu59mla2xcd, trainer19570/guard19571. Verified29290->29300,
1,920,270,336samples, optimizer/normalizer restored. All8 replays independently
reconstruct four-MSE reward plus FAIL500; no forward bonus/COM/action-jiggle.
Phase MSE retained. Actual hand radii1.62m, disabled feet excluded,40% rate.
Persistent checkpoint readback SHA verified, until-stopped released. TB17-01-00
and replayer8021 HTTP200. Source SHA256
b91fe9a95c96e4d99b30dbe731a03fa731e4d81efd59aa650a86cc8c3fd49506.
No learning or quality improvement claim.
Evidence crawl-mse-only-20261104 under
Saved/MimicKitSlowLoco; helper Labs/RoboticMotionAE/deploy_crawl_mse_only.py.

**November 4 legless crawl hand tolerance — VERIFIED RUNNING.**
User requested hand spheres x1.5 for legless moving crawls:54->81cm.
Applied at disabled-code reset from an immutable base; other motions/one-leg
crawls and pelvis55cm/200tick recenter unchanged. Actual method tested on all160
motion/code combinations, repeated resets, changed codes and subset resets.
40% playback, half dead-limb friction, rewards/penalties and300sec replays retained.
Resumed latest27730_final (local+persistent SHA/ZIP verified) on retained pod
9snbu59mla2xcd, run20261104_082233_uefn_slowloco_disabled_curriculum_crawl_hands81_2048,
trainer18500/guard18501. Verified27731->27741,1,818,099,712samples; optimizer and
normalizer restored. Independent8-row replay reconstruction passed; all hands81cm,
head54cm,pelvis55cm and disabled feet excluded. Persistent backup readback verified;
setup watchdog released to until-stopped. Replayer8021 HTTP200 and TB8035 current
08-22-33 run confirmed. No learning/improvement claim.
Evidence Saved/MimicKitSlowLoco/crawl-hands81-20261104/; helper deploy_crawl_hands81.py.
Source8b7bc3670368bd5dec8249648b3577eaabcb6312222d19b90d901ee2bba00ca2.
Checkpoint clarification: the300sec replay schedule overrides the default100-update
output schedule; saves follow evaluation roughly every5minutes. Background backup.py
already prunes after verified readback, retaining initial + latest3 within a run.
Manual cleanup retains newest TWO distinct steps plus explicitly protected saves.

**November 4 crawl40 — VERIFIED RUNNING.** User requested 50% ->40% target
playback for two-disabled-leg crawl. Changed only disabled_limb_rules.crawl_rate
(two-leg factor .5->.4); both reference timing/velocities and cycle-average forward
reward target follow this rate. All16 masks checked;0/1-leg and arm-only factors
unchanged, mixed injuries still take slower factor. Physics, friction0.5, actor
jiggle200, FAIL500,55cm pelvis/200tick recenter and300sec replays preserved.
Latest27690_final downloaded/hash+ZIP verified, resumed on same pod9snbu59mla2xcd:
20261104_080457_uefn_slowloco_disabled_curriculum_crawl40_2048,
trainer17442/guard17443. Verified27691->27701,1,815,478,272samples; optimizers and
normalizer restored. Eight replays independently reconstruct loss/reward and show
40%, forward target X .18701092m/s; persistent checkpoint readback verified,
until-stopped released. TB08-04-57/replayer current run served. No learning claim.
Source SHA256478dcea396e0750ab93ad4a8ac8b1e7c6520d2ee05228a7665c9ed223a49d19f.
Cleanup ran after verification and retained newest TWO distinct steps per run,
plus protected finals/main/rollback/local pins. No eligible intermediate archives
remained (0 deleted). Old20261031_175934 skipped on receipt timeout. Latest27691
saved locally SHA2569c9d213eafce4119a10992cc2b5a118c020d41324db6e2c7a30f5b4f77bada7b.
Evidence Saved/MimicKitSlowLoco/crawl40-20261104/; helper deploy_crawl40.py.

**Standing checkpoint-retention rule (November 4):** When the user asks to
delete intermediate checkpoints, always retain the latest TWO distinct checkpoint
steps per run, in addition to explicitly protected rollback/main checkpoints and
finals. Download and hash/ZIP-verify the active latest before removal; skip runs
whose latest cannot be verified. Cleanup must not stop training.

**November 4 capture27644 reset audit (row0/world115,235ticks).** User saw
smooth crawl and questioned reset. Reconstructed displayed collider-centre
sphere distances from stored positions/bases and target positions/bases.
Left hand first exceeds54cm at terminal235:54.07023cm (234:50.94673cm).
Head31.79956cm, right hand32.37817cm, pelvis25.87082cm remain within bounds.
Body-jiggle streak0 throughout final10ticks; no jiggle termination. Screenshot
frame146 is earlier, pelvis42.01107cm/55cm, left hand49.19185cm/54cm.
No training/settings changes. Evidence: Saved/MimicKitSlowLoco/
reset-audit-27644-20261104/{capture,result}.json.

**November 4 checkpoint cleanup completed.** Latest26826 downloaded locally,
SHA2564690c307a0cc8f73cad4c1fe3ca031a8886cf49b87c2d5b4088bbf7ff53e454f
and ZIP integrity verified. Removed2 eligible intermediate archives,63,693,454
bytes from persistent storage and the matching2 pod archives. Finals, per-run
latest saves, active latest3, local pins and original main20414 retained.
Historical20261031_175934 run skipped because its latest receipt timed out.
Post-cleanup trainer alive; no restart. Receipts: Saved/MimicKitSlowLoco/
checkpoint-cleanup-20261104/. Helper now accepts explicit verification/receipt
paths so it works across resumed experiments.

**November 4, 02:47 Warsaw — internet-outage bridge check.**
Existing bridge reconnected automatically; no restart or duplicate service needed.
Fresh bridge heartbeat, TB8035 scalar at1,747,255,296samples (iteration26660),
and replayer8021 capture26653 at02:43:45 Warsaw verified. One worker per service;
venv launcher/worker pairs are expected. Training untouched. Receipt:
Saved/MimicKitSlowLoco/bridge-check-20261104.json.

**November 3 disabled-friction half rule — VERIFIED RUNNING.**
Resumed latest25579_final on retained pod9snbu59mla2xcd as
20261103_215952_uefn_slowloco_disabled_curriculum_dead_friction_half_2048,
trainer16389/guard16390. Checkpoint saved locally+persistent, SHA256
1ecaa990cb6657ce2233e98c53e55f5b9c47288480cd24e03d0ed969c869b090.
Preflight passed2048worlds, all16 disabled masks, production friction kernel
pair checks,36864 boundaries,3 resumed finite updates and8-row replay export.
Two mapping attempts failed safely before deployment (MuJoCo body-name prefix);
final mapping uses the existing contact runtime's unique suffix convention.
Live25580->25590,1,677,131,776samples, optimizer/normalizer restored. Eight live
replays independently reconstruct losses/rewards and carry friction0.5 metadata.
Persistent checkpoint readback verified; watchdog released until stopped.
Forward reward, actor command-jiggle loss200, FAIL500/body-jiggle termination,
physics except the friction rule,55cm/200tick sphere and300sec replays retained.
Source SHA256 1d154067a40448eec0fcaf3de3923fc499030bd1530db6b841714bf37b140b2e.
Helper Labs/RoboticMotionAE/deploy_dead_friction.py; evidence
Saved/MimicKitSlowLoco/dead-friction-half-20261103/. No improvement claim yet.

**Standing rule: disabled-limb friction is half baseline.**
Apply 0.5 to every segment of a disabled arm or leg, across all slow-loco motions
and row types, including vanilla limps. Active segments retain 1.0. A contact
involving two disabled segments is halved once, not quartered. This covers ground
and self contacts; mass, inertia, collisions and motor strength are unchanged.
Per-world material factors follow disabled flags at reset. Friction is scaled
before manifold assembly each substep from freshly rebuilt coefficients.
Preserve the pinned training adapter hook when rebuilding packages; the separate
shared/native lab adapter has diverged and must not be overwritten blindly.

**November 3, 21:40 Warsaw — local bridges revived.**
The slow-loco bridge/dashboard and TensorBoard were absent; existing replayer
8021 remained alive. Restarted observers through deploy_slow_policy.observe()
and the singleton serve_tensorboard.py supervisor. One worker per service;
thread-pool memory limits retained. Bridge download counter advanced
2,750,885 -> 2,754,982 bytes. TB8035 serves the current 18-05-09 run alongside
nine earlier runs; latest scalar sample 1,671,823,360 (training iteration25509).
Replayer8021 serves current capture25504, recorded21:36:43 Warsaw. Both APIs
HTTP200. Remote training untouched. Receipt:
Saved/MimicKitSlowLoco/bridges-revived-20261103.json.

**November 3 direct policy-command anti-jiggle loss — VERIFIED RUNNING.**
User approved a loss on the NN outputs. A deterministic 64-world, 300-tick audit
of checkpoint 24630 confirmed repeated reversals in noise-free motor commands
in all 64 worlds (45 also reached the body-jiggle termination). This is a command
regularizer added directly to the actor objective, not an environment reward cost.

Opt-in agent_config.action_jiggle v1: 13-frame window; at least 3 reversals per
motor, ignoring changes <=0.02 in normalized action units and carrying direction
through brief plateaus. For gated motor samples, penalize squared excess of
abs(mu[t+1]-2*mu[t]+mu[t-1]) above 0.04. Full gradients pass through the current
policy at all three states. Gate construction uses detached noise-free means;
exploration samples are never used in this loss. Windows crossing a done/reset
or rollout-buffer boundary are excluded. Enabled-motor masks and scope limit the
loss to moving crawl with both legs disabled; phase outputs and disabled motors
are excluded. Formula averages over all batch/motor slots, including zero masks.

Coefficient 200: coefficient 1 measured only ~0.1% of actor gradient. At final
coefficient, sampled raw loss .00191946, unweighted gradient norm .01606,
weighted gradient 3.212 versus combined actor gradient 15.8217 (~20%). This is
not a fixed percentage of total reward/loss. No dynamic reward renormalization.
CPU tests: constant/ramp/smooth 0.5Hz and 2Hz strokes/single shock/tiny chatter
have zero loss; 5Hz and alternating commands are detected. Gradient step reduces
the synthetic loss; disabled channels and reset/buffer boundaries are checked.
Final GPU preflight: actual checkpoint 24699, 2048 worlds, 36,864 boundary cases,
3 finite resumed updates, completed 8-row replay export, 244 seconds. Earlier
preflight failures were test-only (frozen parameter in gradient audit, then a
60-frame partial-replay limit); live trainer remained unchanged during testing.

Latest 24718_final saved locally + persistently, SHA256
ff24c011e4a8712797c4218bdb946e972a38717081a2b1b2f6d3ecb5abba2db6.
Resumed on same pod 9snbu59mla2xcd, trainer 14868 / guard 14869, run
20261103_180509_uefn_slowloco_disabled_curriculum_action_jiggle_2048.
Verified 24719 -> 24729, 1,620,705,280 samples, optimizers/normalizer restored,
160 observations/34 motors unchanged. Eight live rows independently reconstruct
reward, MSE, body-jiggle resets and command-jiggle diagnostic values. Live TB
weighted loss .0915779, raw .000457890, detected fraction .2061615. Persistent
checkpoint readback verified; deadline released to until-stopped. These checks
verify implementation and stable updates, not learned removal of vibration.

Forward signed reward maximum 5, existing body-jiggle reset/FAIL500, physics,
55cm pelvis sphere/200-tick recenter and 300-second replay cadence are unchanged.
Replayer records full mean-command traces and displays “Policy command jiggle
(actor loss)” separately from reward. TB run 18-05-09 cards:
policy/action_jiggle_raw, policy/action_jiggle_weighted,
policy/action_jiggle_detected_fraction. No new GPU or local service duplication.
Source archive SHA256 28bb40dd53d83566c9aac18faae9c6becd1949093e6a5578c2c97d2da62b32a5.
Helpers: action_jiggle.py, test_action_jiggle.py, deploy_action_jiggle.py.
Evidence: Saved/MimicKitSlowLoco/action-jiggle-20261103/.
User-requested cleanup completed: latest 24774 downloaded and SHA/ZIP verified
locally (6c10682ac2cc59d9675dd2777e7e059e6b7cc74835d7cded89f3d913e781d2b3).
Deleted 18 intermediate archives from persistent storage and the owned pod,
572,421,181 bytes on each. Finals, latest saves, local pins, rollback 24718_final
and original main 20414_final retained; event/replay history untouched. Old run
20261031_175934_uefn_slowloco_unperturbed_2048 retained entirely because its latest
receipt timed out. Cleanup helper now lists only checkpoint prefixes, parallelizes
independent reads, and uses bounded requests; unverifiable runs are skipped.
Evidence: action-jiggle-20261103/checkpoint-cleanup/{preserved,plan,complete}.json.

**November 3 body-vibration coverage fix — VERIFIED RUNNING.**
The user’s capture 24524, row 0 lasted 122 ticks with the v1 hand-only jiggle
counter at zero throughout. Its final pelvis gap was 0.553415 m, exceeding the
0.55 m sphere; that reset was not caused by jiggle. Pelvis angular cancellation
was 1.08 rad/s with 7 reversals at frame 60 and 2.56 rad/s with 14 at frame 70,
while the hands remained below threshold.

Detector v2 retains the 15-tick window, 30-tick startup grace, 6 consecutive
hits, thresholds, and hand translation checks. It adds world angular reversal
checks for pelvis, torso, head, upper arms, forearms and hands (9 bodies), excluding
passive legs. Scope remains moving crawl with both legs disabled. Rescoring the
same old capture triggers at frame 64 instead of its actual sphere reset at 122;
this is an offline counterfactual, not a claim about a new policy trajectory.
Archived calibration detects 75/80 recent vibrating rows and all 4 known bad
examples, with no detections on 12 normal crawl/idle rollouts, 6 one-leg crawl
rollouts, or 98 reference sequences. Independent NumPy/Torch flags and streaks
match. Smooth gait, constant motion, a single shock and tiny jitter pass;
pelvis-only alternating rotation is detected. Scope and partial resets pass.

Full actual-checkpoint GPU preflight passed 2048 worlds, 36,864 boundary cases
and 3 finite resumed updates. Latest checkpoint 24567_final was saved locally
and persistently, SHA256 705dc53315bd2e5feb41039ea35e10dedeb5272bf0c84fb1144907b5632069df.
Resumed on retained pod 9snbu59mla2xcd, trainer 13212 / exit guard 13213, run
20261103_171810_uefn_slowloco_disabled_curriculum_body_jiggle_termination_2048.
Verified progress 24568 -> 24578, reaching 1,610,809,344 samples; actor/critic
optimizers and normalizer restored, 160 observations unchanged. All 8 first live
replay rows independently reconstruct MSE, signed forward reward, temporal jiggle
flags and terminal reward. All 8 terminate exactly on their first sustained
jiggle flag (frames 35, 88, 46, 43, 35, 90, 78, 35), charging FAIL500 once.
This verifies detection, not learned suppression; the resumed policy still jiggles.

Signed forward reward maximum 5 remains enabled; jiggle reward deduction stays
zero. Physics, strength, observations, 55 cm pelvis sphere, 200-tick recenter and
300-second replay cadence are unchanged. Persistent checkpoint 24568 readback
SHA256 e1ecfd636ea067bdcb2c5cd60ba193d2e92350e848b98304414dcd0b2164a157 verified;
setup deadline released to until-stopped. Local replayer serves capture 24568
with “Body jiggle reset counter / 6” overlay; TB run 17-18-10 publishes forward
reward and jiggle termination cards. Source archive SHA256
be1982b849b08f95377c7f43d66a9e9e1b0def4a4c8107551b145f6b4a288e86.
Helper: Labs/RoboticMotionAE/deploy_body_jiggle_termination.py. Evidence and plot:
Saved/MimicKitSlowLoco/body-jiggle-audit-20261103/. No GPU allocation or damping.

**November 3 local telemetry memory fix.** Local bridge/dashboard/TensorBoard and
replayer entrypoints limit numerical thread pools to1 before imports. Measured
live private commit across four workers fell~2250->390MB after restart and replay
requests; physical residency is a different metric. Same10 TensorBoard directories,
current jiggle card, history and live downloads verified. Singleton observer refresh
only; cloud training/main-chat preflight unchanged. Keep these local limits when
relaunching observers. Evidence: Saved/MimicKitTraining/local-memory-20261103/;
details in TrainingJournal.md. No training-package physics/settings changes.

**November 3 sustained jiggle termination + restored forward reward - VERIFIED RUNNING.**
User cancelled upper-body damping before deployment. The08:12:46 trainer
was left unchanged during tests; local physics restored to its exact inventory. Damping receipts
are explicitly cancelled under upperbody-damping-20261103; do not deploy that helper.
Replacement candidate applies only to moving crawl with both legs disabled.15-tick
hand window, cancellation >.08m/s or .8rad/s AND >=4 reversals around the window
mean (cosine<-.25; residual gates .04m/s/.4rad/s); require6 consecutive detections
after30-tick startup grace. Reuse FAIL500 exactly once, even with simultaneous sphere
failure. Later user instruction: remove the jiggle reward cost and restore the previous
signed displacement forward reward (maximum5, no lower clipping). Physics unchanged.
Full termination preflight passed2048 worlds,36864 boundaries,3 finite updates and
8 independent replay reconstructions; focused restored-reward preflight also passed
2048 worlds/36864 boundaries/3 resumed finite updates from24478. New run
20261103_164528_uefn_slowloco_disabled_curriculum_jiggle_termination_2048,
same pod9snbu59mla2xcd, trainer11973/guard11974, from latest24493_final.
Checkpoint downloaded locally and persistent SHA338ebe6f92ef5e97e13b2a84372b06e0c59d37cb60b43fdf3f54bdfaccf5b53a
verified. Advancing24494->24504,1,605,959,680samples, optimizer/normalizer restored,
160inputs unchanged. Eight live replay rewards independently reconstructed: jiggle
cost exactly0, signed forward reward enabled,500 failure charged exactly once;
3/8 end exactly on jiggle detector frame,2/8 reach300ticks. Persistent checkpoint
readback SHA verified; setup deadline released to until-stopped. Replay remains
every300seconds. TB16-45-28 publishes forward/jiggle-termination diagnostic tags;
8021 replayer publishes24494 with Jiggle reset counter/TERMINATED overlay.
Physics source unchanged, no damping/new GPU. Final source archive SHA
852ef899c3c208839981d59de1da0670875070cc04869d916629961481c57b3f.
Offline:68/80 recent
rows detected,0/12 normal crawl/idle,0/6 one-leg crawl,0/98 references;4/4 known
vibration clips detected. Latest held-out capture24459 detected6/8. Independent
NumPy/Torch flags/streaks match; normal smooth gait/constant motion/single impact/
tiny jitter pass, repeated chatter fails, partial resets and disabled scope pass.
Helper deploy_jiggle_termination.py; receipts jiggle-termination-20261103.

**November 3 jiggle coefficient9 / episode-scale500 — VERIFIED RUNNING.**
User clarified matching the500-point termination cost over a full episode.
Capture22905 has7 complete300tick rows. Old coefficient2 scores107–208 total;
new coefficient9 (4.5x), same5/tick cap, scores mean502.37/median505.01 on exactly
those rows. Fixed coefficient, not an adaptive normalization forcing cost500.
Tolerances,6frame window, physics, losses, termination, sphere and cadence unchanged.
Recorded reference still0; CPU independent reconstruction/isometry/reset checks pass.
Only pipeline/crawl_jiggle.py differs from previous source inventory.
Resumed retained pod9snbu59mla2xcd from latest22938_final (local/persistent SHA
148985e78765711b00f0f9b57dc59db57cc76fdfdcbdd397bfab43bccf7bc267).
Run20261103_081246_uefn_slowloco_disabled_curriculum_crawl_jiggle_2048,
trainer10346/guard10347; optimizer/normalizer restored. Verified22939->22949,
1,504,051,200samples;8 live replay rewards independently reconstructed with
coefficient9, zero forward bonus, unchanged500 failure penalty/.55m/200ticks.
New persistent checkpoint readback SHA verified; setup deadline released to
until-stopped. TB08-12-46 has fresh penalty1.535/tick, replayer publishes22939.
Helper deploy_crawl_jiggle_episode500.py; receipts
Saved/MimicKitSlowLoco/crawl-jiggle-episode500-20261103/.

**November 3 crawl forward bonus replaced with temporal jiggle cost — VERIFIED RUNNING.**
User explicitly requested LATEST, superseding the earlier21779 restart preference.
Retained pod9snbu59mla2xcd; current continuation
20261103_074137_uefn_slowloco_disabled_curriculum_crawl_jiggle_2048,
trainer9488/exitguard9489, from checkpoint22802_final (locally downloaded and
persistent SHA80049e3abd635959a65017bff71f45111bbb654443636168c3b92da6208cec6a).
Same2048 all-two-passive-leg crawl worlds, physics/motors, .55m pelvis sphere,
200tick recenter, -500 failure,160observations and300s replay cadence.
Forward bonus now disabled. Six-frame/0.2s per-hand velocity cancellation on
pelvis-relative translation in world axes and world angular motion; tolerances
.05m/s and1rad/s, scales .1m/s and2rad/s, coefficient2, maximum5/tick.
Cost is subtracted AFTER exp(-pose_loss), first5samples warm up, reset clears
only the relevant world's history. Zero for constant-direction movement.
Four recorded bad clips:3.62–4.19 mean cost at150–230; recorded references0;
full twice-looped reference also0. Independent CPU NumPy/Torch agrees within
1.26e-5; partial resets and rigid world translation/yaw checks passed.
2048-world stress preflight at preliminary cap10 passed36864 boundaries, dead
motor/loss exclusions,3 finite resumed updates and8 independent replay checks.
Final cap reduced to5: worst discounted nonterminal cost <=500 at gamma .99;
final CPU checks passed. Actual cap5 continuation advanced22803->22813 with
finite updates and8 independently reconstructed replay rewards; forward bonus0.
Persistent checkpoint readback SHA verified, both guards alive, deadline released
to until-stopped. TB card receives fresh4.479 at1,495,138,304samples. Local8021
replayer publishes22803 with penalty/total reward overlay; local bridge converter
and dashboard mapping updated, singleton observers refreshed without duplicates.
TB reward/crawl_jiggle_penalty plus linear/angular cancellation metrics; replayer
shows per-frame Hand jiggle penalty (6 frames) and Total reward.
Source module Labs/RoboticMotionAE/crawl_jiggle.py; deploy helper
Labs/RoboticMotionAE/deploy_crawl_jiggle.py; receipts
Saved/MimicKitSlowLoco/crawl-jiggle-20261103/.

**November 3 passive wrist damping probe — not deployed.**
Frozen checkpoint22054 in installed Jolt, four matched frame150 starts,80ticks.
Separate passive wrist/forearm relative-angular damper, no stiffness, same50Nm
wrist motors; analytical two-inertia decay verified to1.12e-8rad/s.
Row0 damping0/1/5/20/100Nm*s/rad: forward50.34/50.59/49.47/46.06/54.65cm.
Damping20 lowers wrist angular-velocity-change RMS57–66% across four starts but
retains88–92% of travel. Damping100 lowers it79% on row0, while hand translation
reversal persists and travel rises9%. This is NOT a solution to vibration-driven
travel: shoulder/arm motion still moves the hands. No claim about retraining.
No live source/settings/trainer changes or GPU allocation. Eleven bounded local
single-threaded probes exited. Repro scripts: test_crawl_wrist_damping.py and
summarize_crawl_wrist_damping.py; receipts/plot/traces:
Saved/MimicKitSlowLoco/wrist-damping-20261103/.

**November 3 TensorBoard revived:** Local8035 server and slow-loco bridge/publisher
were absent; restarted through the existing singleton-managed helpers. Latest ten
historical comparisons retained; current03-55-35 run displays fresh data through
1,473,314,816samples (update22480). Remote reports training; no trainer/pod change.
Replayer8021 also restored (single server PID56124); API shows rollout22488,
captured06:35:44 Warsaw. Existing bridge supplies new rollouts.

**November 3 Jolt crawl transfer probe and overlay (diagnostic only).**
Frozen checkpoint22054 was evaluated in an isolated executable linked to the
installed project Jolt DLL (SHA e1081ed46c3ccdd398685ffa8a2909866870c734f0e9b7e538df2e71576668ac).
Current crawl geometry/mass/inertia/limits/gains/caps; both leg motors OFF,
240Hz physics/30Hz policy,100 velocity/20 position iterations. Four recorded
starts at frame1 and150, with/without speculative-contact gap filtering,16tests.
Observed-state inference phase reconstruction max error9.14e-5. Frame0 excluded:
its stored first phase prediction did not reconstruct, unlike all checked later
frames. No claim of full gameplay equivalence or episode success; tests do not reset.
Vibration propulsion DOES reproduce in Jolt: row0 warm start150, next80ticks,
standard contacts50.3cm forward versus recorded58.4cm, hand velocity reversals
45/62 versus62/57. Other three warm starts advance45.0/48.6/47.1cm with standard
contacts. Earlier-state full trajectories differ more; not trajectory parity.
No motor activation filter, physics fix, retraining, restart or extra GPU applied.
All16 local bounded-size diagnostics completed; Unreal/editor/gameplay untouched.
Interactive overlay: http://127.0.0.1:8863/Saved/MimicKitSlowLoco/jolt-vibration-20261103/
Orange Jolt/cyan recorded training; same coordinates and common30Hz timeline,
no frame-by-frame realignment/interpolation. Default150–230 loop, Space pause,
case/start/contact selection; reused existing8863server, no new background server.
Scripts: Labs/RoboticMotionAE/build_crawl_jolt_audit.py and test_crawl_jolt_audit.py.
Data/results/build hashes: Saved/MimicKitSlowLoco/jolt-vibration-20261103/.

**November 3 upstream physics audit — INVESTIGATION ONLY, NOT DEPLOYED.**
Instrumented the custom contact/motor solve and post-solve position projections in
an isolated remote source copy; production source hashes remained unchanged.
Checkpoint22054, eight exact recorded starts,300 control ticks at30Hz; compared
240/480/960Hz physics with fixed commands and then actual policy feedback. All
bounded diagnostic processes exited. Production status advanced22240->22280.
The valid row0 feedback window150–230 survives at every timestep: forward travel
56.89/58.79/58.36cm; signed position-projection contribution -0.001/-0.066/-0.180cm.
At240Hz motors supplied350.75J and contact impulses dissipated308.13J. These are
velocity-solve impulse-work measurements, NOT a full potential-energy audit.
Hand geometric-contact transitions60/59 at240Hz and84/78 at960Hz; cancellation
remains substantial. Finer physics did not eliminate vibration propulsion.
Evidence supports motor-powered oscillatory locomotion, not forward teleportation
from position projection or net energy creation by the contact velocity solve.
Hard contacts already use zero bounce; ordinary MuJoCo solref/solimp tuning does
not replace this custom solver. Current bounded velocity motors have no finite
activation/torque-rise state; passive joint damping and added armature are zero.
Recommended next physical candidate: finite motor torque buildup/reversal while
retaining sustained torque, integrated into the coupled motor/contact solve and
mirrored in deployment physics. NOT implemented or demonstrated effective yet.
Prior command-filter tests suppressed chatter but lost progress; do not claim
successful retraining from these frozen-policy probes. No training/reward changes,
no restart, no extra GPU allocated. Any eventual approved restart stays21779_final.
Receipts: Saved/MimicKitSlowLoco/physics-origin-20261103/summary.json; policy240,
policy480,policy960 traces/results. Fixed-command long trajectories diverge and
some diagnostics continue after failure; do not conflate these with valid episodes.

**November 3 arm bandwidth trial — TESTED, NOT DEPLOYED.**
User requested a physical arm-response constraint, then explicitly required testing
that it prevents bad motion before deployment. Restart source is now21779_final,
the initialization of the current pelvis55 run, NOT its latest checkpoint.
That locally preserved checkpoint SHA was reverified; see authorized-restart.json.
Ran three bounded scratch-only paired physics tests on the retained GPU, each16
worlds/eight identical recorded starts, deterministic checkpoint22054,300ticks.
Production trainer remained running; no optimizer updates or live source changes.
80ms smoothing plus reference-derived command slew limits reduced translation/
rotation cancellation76%/89% over common pre-failure windows in baseline-success
rows, but0/8 candidate episodes reached300ticks (baseline5/8). 35ms:0/8; slew-only:
1/8, with substantial residual chatter. Reference-only slew pass is not proof of
closed-loop capability. These frozen-policy tests cannot establish retraining's
outcome, but do not satisfy the requested demonstrated prevention, so NO controller,
observation, reward or termination changes deployed and NO restart performed.
All three diagnostic processes exited; current pelvis55 trainer still running.
Receipts/plots: Saved/MimicKitSlowLoco/arm-bandwidth-20261103/summary.json.

**November 3 hand vibration investigation — OFFLINE ONLY, NOT DEPLOYED.**
Exact screenshot matched checkpoint22054, row0 of the current pelvis55 run.
Frames150–230: hand velocity direction reverses62/57 times versus0/0 for the
recorded reference; acceleration RMS is14.95/13.77m/s² versus2.23/2.20.
Hand speed itself is lower than reference, so increasing velocity magnitude
penalties alone would not specifically distinguish the chatter. Replay noise is0.
At frame187, pose reward is approximately2.8e-8 while the additive forward reward
is3.545: the exp(-pose loss) component is effectively saturated. Additional MSE
inside that exponential would have negligible influence at this rollout state.
Offline candidate: six-tick per-hand translation/angular velocity cancellation
(mean speed minus magnitude of mean velocity), with recorded-reference tolerances,
subtracted directly from final reward. A fixed coefficient gives1.65–2.00 mean
cost on four complete recorded rows while leaving their forward-minus-cost means
positive; sampled reference cost is0 by construction. This is detection/calibration,
not evidence of improved learning. No physics/contact-solver fault established:
30Hz replay lacks substep forces/actions. No GPU, training, reward, termination or
physics settings changed. Artifacts: Saved/MimicKitSlowLoco/hand-vibration-audit-20261103/.

**November 3 crawl pelvis sphere — 55 CM / 200 TICKS, VERIFIED RUNNING.**
Confirmed old80cm was the actual live radius. User requested55cm and latest resume.
Only perturbed moving-crawl pelvis radius changed: both physical failure check and
recorded target-sphere radius now0.55m. Other limb/motion radii,200tick crawl recenter,
reward/physics/curriculum and five-minute replay cadence are unchanged. Prepared
configs are byte-unchanged; source delta is only pipeline/slow_loco_disabled.py.
Resumed21779_final, downloaded locally and persistent SHA verified:
6f9a073b8afc3c77054d7aa3b30252a44e9d610a27508f09a9fda7e611bb413f.
Run `20261103_035535_uefn_slowloco_disabled_curriculum_crawl_pelvis55_2048`; same pod9snbu59mla2xcd, trainer6529/guard6530.
CPU checks cover55cm sphere boundary,200/400tick recenters and unaffected row/limb
radii. Optimizer/normalizer restored;21780->21790 /1428094976samples verified.
Eight independent replay loss reconstructions pass; all8 local replayer rows and
sphere points report55cm and200ticks. TB8035/replayer8021 HTTP200. Persistent backup
readback verified; setup guards released to until-stopped. Protected main20414 intact.
Receipts: Saved/MimicKitSlowLoco/pelvis55-20261103/.


**November 3 crawl pelvis sphere — 200 TICKS, VERIFIED RUNNING.**
User requested200 instead of the remembered150; live source/replay was actually130.
Crawl/crawl_idle recenter interval is now200ticks (6.667seconds at30Hz). Current
isolated run still uses only two-dead-leg crawl rows. Radius stays80cm for these
perturbed rows; other motion intervals, physics, rewards and curriculum are unchanged.
Resumed latest21435_final, saved locally and independently SHA-verified from persistent
storage (2540bb698a82f672e429ff4d2bb4a0d4fafc30b82cec3b94cf1e7fd78d78ba8a). Run `20261103_023246_uefn_slowloco_disabled_curriculum_crawl_pelvis200_2048` on retained pod9snbu59mla2xcd, trainer5605/guard5606.
Only pipeline/slow_loco_env.py changed (interval and descriptive metadata); prepared
configs match checkpoint exactly. CPU boundary checks cover400ticks, no early reset,
200/400 recenters, preserved70tick other-motion behavior and80cm radius boundary.
Restored optimizer/normalizer;21436->21446 /1405550592samples verified. Eight replay
rows independently reconstructed and local replayer metadata all report200ticks.
Persistent backup readback passed; both setup deadlines released to until-stopped.
Five-minute replay cadence retained; TB8035 and replayer8021 HTTP200. Exactly one
current bridge/dashboard via the fixed observer lifecycle. Main20414 remains protected.
Receipts: Saved/MimicKitSlowLoco/pelvis200-20261103/.


**November 3 local service memory cleanup — VERIFIED.**
39 slow-loco dashboard publishers had accumulated across resumptions since October31;
observe() launched a new publisher without retiring earlier ones. Each retained roughly
400MiB and reread historical events. Removed38 obsolete workers plus their38 Windows
venv launchers (15.22GiB private committed allocations), one obsolete reconnecting bridge
(~0.74GiB), and the October31 pose editor (~1.52GiB; saved poses retained).
Current dashboard/bridge and TensorBoard were replaced locally with lifecycle fixes;
remote trainer/pod/settings/checkpoints and game servers/billing guards were untouched.
observe() now serializes launches and identity-checks scoped observer process trees
before replacement. OS-released service locks reject duplicate workers (including
manual launches). Publishers exit when sources finish or their owner run is superseded;
bridges exit on supersession and close SSH children. TensorBoard replacement kills its
whole owned process tree, not just the Windows Python launcher. Pose editor now exits
after30minutes without requests; start it on demand when authoring again.
Three subprocess/lifecycle tests passed, including grandchild shutdown and crash-release
of locks. Two successive observe() calls left exactly one bridge and one publisher.
Live bridge/dashboard/TB ownership locks verified. TB8035 and replayer8021 HTTP200;
all10 previously visible TB runs still listed. Latest received training status21197 /
1389232128samples is training; bridge transfer timestamp is fresh. No GPU restart.
Receipts: Saved/MimicKitSlowLoco/dashboard-cleanup-20261103/.


**Journal routing:** [Standalone training journal](../../TrainingJournal.md) owns training status and experiment history.
Do not append training-only updates to ProjectJournal.md; reserve it for actual
Unreal integration and native compatibility notes. This topic keeps technical details.

**November 2 user cancellation — PRE-GRIP CRAWL RESTORED AND VERIFIED RUNNING.**
User cancelled grip3/elbow150 branch and requested the previous learner back,
keeping five-minute replays. Restore PRE-CHANGE20726_final (not new branch weights),
SHA49dd4d875e5c9b17dee0d0a4b233c8ade3a232fc9b19012b8ea4f6b3d45165b9.
Run `20261102_232738_uefn_slowloco_disabled_curriculum_crawl_signed5_restored_2048`, trainer4979/guard4980.
Retained same pod9snbu59mla2xcd ($0.28/hour). Source is byte-identical to previous220414
package except train.py/base_agent.py replay cadence hooks. All three configs
match20726 checkpoint exactly. Ground friction returns to1; elbows return to70Nm.
No new GPU/sweeps. Main20414 remains protected and paused. Source inventory,
exact previous engine/env/agent configs,160obs,restored optimizers/normalizer,
8 independent replay reconstructions and persistent checkpoint SHA readback pass.
20727->20737 verified; both setup controls released to until-stopped, then live
training log advances to20741/1359347712samples. TB8035 run23-27-38 and replayer8021
serve the restored run. Five-minute output flag verified; cadence implementation
is unchanged from the preceding observed5m13s interval. Cancelled branch final
checkpoint retained persistently for possible later use; none of its weights used.
Source SHAfcd3f0fc8369004cf633677d2d672703e2d6addab459ffa6e7f73006c5123650.
Receipts: Saved/MimicKitSlowLoco/restore-crawl-baseline-20261102/.

**November 2 grip/elbow experiment — CANCELLED BY USER; historical verification below.**
Run `20261102_231246_uefn_slowloco_disabled_curriculum_crawl_grip3_elbow150_2048` on retained RTX4000Ada
pod9snbu59mla2xcd ($0.28/hour), trainer4313/guard4314.
Resumed latest20726_final; actor/critic optimizer/normalizer continuation checked
by training resume path. Advancing20727->20737/1359085568samples verified.
Hands AND forearms ground friction x3; elbows70->150Nm. Shoulders, wrists,
dead-limb mass, reward, curriculum and all other settings unchanged.
Output evaluation/checkpoint cadence now300wall-clock seconds at PPO boundaries;
publication includes evaluation time and bridge polling. This is not an iteration
approximation. Source SHAd2fa7aeeefd8cf49dfb0f89e1f6828a6797e28701c76c3e2a91709cec7d85b3d.
32-world/32tick actual-checkpoint smoke checked finite simulation, exact solver
manifold friction on all four intended bodies, unchanged self/other contacts and
150Nm elbow envelopes. No sweeps/new GPUs. First launch failed a strict resume
config comparison before updates; bounded setup guard retained GPU. Added exact
named x3 allowance and relaunched from same20726. Source inventory,160-observation model, optimizer/normalizer restore,8 independent
replay loss reconstructions and persistent checkpoint SHA readback all pass.
Both setup controls released to until-stopped. Post-release20737->20747 and
1359740928samples verified. Replay20727->20743 generated312.892seconds apart
(5m13s); both captures are served by replayer8021. TB8035 lists23-12-46 run.
Only the retained GPU is used; no improvement in learned crawling is claimed.
Latest20726 downloaded and SHA verified: 49dd4d875e5c9b17dee0d0a4b233c8ade3a232fc9b19012b8ea4f6b3d45165b9.
Main20414 remains separately preserved and SHA reverified; never resume main
from experimental weights. Receipts: Saved/MimicKitSlowLoco/grip3-elbow150-20261102/.

**November 2 crawl traction investigation — EXTRA TRIALS CANCELLED; ANALYSIS ONLY.**
User explicitly rejected further trial launches and requested simple mechanical
analysis. Sent SIGTERM ONLY to owned queue2839/2840 and trial2841/2842;
confirmed nvidia-smi shows ONLY original trainer1276, live20576/1348534272samples.
No new GPU allocated; no production physics/reward/source/settings changed.
Do not restart this queue or launch further tests without a new user instruction.
Remote cancelled.json and local cancelled-and-analysis.json supersede any old
adaptation-current.json/runner instructions. The four-way adaptation comparison
was NOT completed; do not claim adapted-policy results or a winning setup.

Recorded evidence retained under Saved/MimicKitSlowLoco/crawl-traction-20261102
and the same directory on /workspace/mimickit_trial. Pinned20426 replay includes
row3/227ticks. Initial positions match exactly; matched rerun trajectories are
not bit-identical (up to2.8cm first30frames). Frozen-policy probes measure slip
response ONLY, not learnability; fixed IK pulls are short strokes, not gait proof.

Simple conservative static estimate for matched row3, frames150–210:
hands support262.8N (right236.7,left26.1), legs304.2N, forearms200.3N.
If palms anchor while other surfaces resist at mu1, break-even palm mu is
(304.2+200.3)/262.8=1.92. Using proportional hand load allocation and frame169
joint lever arms plus arm gravity gives right elbow~97Nm versus current70Nm;
shoulder local components peak~65Nm versus100Nm, wrist~26Nm versus50Nm.
This excludes helpful forearm contact moments and is NOT an exact capacity
certificate or globally minimal modification. Targeted candidate, NOT DEPLOYED:
palm friction2.0, elbow cap100Nm, keep dead-leg mass, shoulder100 and wrist50.
A20% dead-leg mass reduction removes only4.9kg/~48N; it is less targeted than
fixing palm grip and the loaded elbow. Recommendation must not be described as
proven to generate sustained crawling. Helpers and raw probe traces retained.

**November 2 isolated crawl experiment — resumed after setup-deadline shutdown.**
Current run `20261102_220414_uefn_slowloco_disabled_curriculum_crawl_only_signed5_2048`
on the SAME Secure RTX4000Ada pod `9snbu59mla2xcd` at $0.28/hour;
trainer1276/exitguard1277, bridge58068/dashboard29400. No extra GPU allocated.
Resumed experiment20425_final with actor/critic optimizers and160-observation
normalizer restored. Exact experimental source/settings retained: all2048 rows
moving crawl, both legs passive/code12, both arms enabled,50% target playback;
signed displacement bonus5 outside exp(-loss), failure penalty500, pelvis sphere
0.8m resetting130ticks. Source SHA
f81a30bc10656a74b80da46222455a847decddc70902b4d85254b7973f6c0299.

The previous21-39-50 run stopped gracefully at20425 because the bounded setup
deadline reached its165-second shutdown reserve before verification released it.
It was NOT a storage-full crash. The old verification accepted a process during
final shutdown; that did not prove continuing training. The pod remained paid.
Verification now rejects finished.json and final-checkpoint backup receipts;
require advancing statuses AFTER releasing both setup controls, not just before.
Post-release advancing status verified at20516 /1344602112samples.
Current source hashes,160obs,8 independent replay loss reconstructions and new
persistent checkpoint SHA readback pass. Both controls now until-stopped.
TB8035 run22-04-14 has the four crawl reward/speed cards; replayer8021 serves8 rows.
This proves run health, NOT learned improvement.

MAIN REMAINS PAUSED at20414. Resume the main run later from MAIN20414 and archived
main-source.zip/configs, NEVER experimental weights. Main checkpoint SHA
cd4e1569da103b8ab07e2cbd265e0b21415e41e138e0402b984a74837320f99f.
Main source SHA5f07346b7b396477ff80d2b312732caf7a2a5e5551f111110248310022429032.
Main20414 was downloaded AGAIN and hash/ZIP verified before deleting anything;
it exists both in preserved-latest and crawl-relaunch-20261102 locally.
Experiment20425_final also downloaded/hash/ZIP verified, SHA
b2ac50804f77cc9422908145543cdca3648382fb9192d963f48713858d2d77dd.
Removed82 intermediate persistent checkpoint archives,2775938677bytes(2.59GiB),
and2 matching local pod intermediates(61504182bytes). Retained all final archives,
each run's latest_verified checkpoint, local preserved pins, MAIN20414 and
experiment20425_final; verified protected keys still exist after cleanup.
Receipts/downloads: Saved/MimicKitSlowLoco/crawl-relaunch-20261102/.
Main rollback package: Saved/MimicKitSlowLoco/crawl-only-experiment-20261102/.
Preserve stopped5xs589fdlcb7nr andvpv6saq7zyooak/disks; no restart alongside this pod.
Capacity automation was deleted after the earlier launch; no allocation required.

**November 2 crawl bonus follow-up — stall persists; ANALYSIS ONLY.**
User still sees no attempt to crawl with two passive legs. After~240updates/
49minutes, training speed remains~3–4cm/s; bonus is active, not a delivery bug.
Pinned20240 (973e279b62430cee495f2a52cde510f168e73d2143845ee7697b2a6a72ceb639).
Actual latest replay:119ticks then FAIL;17.7cm forward total, pelvis45.2->15.3cm.
After first30ticks, forward speed1.38cm/s; first-second displacement includes
inherited initial velocity and falling, not proof of a deliberate pulling stroke.
Read-only full2048-world/128tick PPO probe, normal mix/noise/reset path, no updates:
77worlds (3.76%) eligible. At age>=30, both-passive mean2.16cm/s, pelvis22.3cm,
upper command RMS1.035rad/s vs2.17–2.19 for one-leg cases moving27.3–29.2cm/s.
Bonus mean0.472 vs pose0.000240, but bonus zero for51% of late transitions.
Bonus reaches actual PPO TD-lambda targets. Its within-buffer contribution std
~6–8, vs direct failure-cost contribution std51/77/149 in the three batches
with failures (critic also carries future-failure estimates). This is signal
scale evidence, not a causal proof that reducing the failure penalty solves it.
Actual torque samples do not show continuously maxed shoulders; only final
physics substep sampled, so do not infer sustained mechanical capability.
Reward-design defect: clipping at zero rewards forward/back rocking with no
net travel (equal +/-10cm/s earns mean1.069). This loophole is mathematical;
the observed stall is not proven to be deliberate exploitation of it.
Recommended next controlled test, NOT deployed: signed net forward progress
(backward displacement cancels forward credit; cap positive overspeed), focused
two-passive-leg training from verified stable starts, then restore random dead
poses. Do not promise another weight increase alone will discover a new gait.
Current run unchanged and advancing20310; all412 source hashes unchanged;
probe exited. Evidence Saved/MimicKitSlowLoco/crawl-forward-followup-20261102/
{analysis.json,trace.npz,ppo-signal.json,training-trends.json,latest-crawl.png,
final-verification.json}; helper probe_crawl_forward_signal.py.

**November 2 crawl forward reward — VERIFIED RUNNING.**
User approved a separate movement reward that outweighs pose imitation, then
resume latest. Only moving `crawl`, perturbed and code12 (both legs passive):
add `5*clamp(1 - ||pelvis_origin_velocity_xy-target_xy||/||target_xy||,0,1)`
outside the existing exp(-loss). Target is precomputed full-cycle root travel
divided by duration, scaled by row rate (50%:23.376cm/s forward). Zero at rest,
5 at target, decreases for overspeed/lateral velocity; no vertical reward.
Original pose reward remains0..1; failure penalty500 and all other rows/settings
unchanged. New diagnostics reward/crawl_forward,crawl_pose,
crawl_forward_speed_m_s,crawl_target_speed_m_s average only eligible rows.
Replay stores per-row specification and reconstructed frame bonus; viewer shows
the separate bonus and exact total reward. Independent replay checker verifies it.
Source/helper: slow_loco_disabled.py, deploy_crawl_forward.py; receipts in
Saved/MimicKitSlowLoco/crawl-forward-deploy-20261102/. Full2048 preflight uses
checkpoint19986:36,864 boundaries, three finite PPO updates and33 independently
reconstructed replays passed. Latest20039_final preserved locally and persistent
with matching SHA, then SAME retained podvpv6saq7zyooak resumed into
20261102_192728_uefn_slowloco_disabled_curriculum_crawl_forward5_2048.
Trainer20260/guard20261; bridge55172/dashboard62772. Live20040->20050,
1314062336samples verified; actor/critic optimizers and normalizer restored,
160 observations retained, full production source hash matches. Independent33
live replay reconstructions pass; exactly one eligible replay row, bonus up to
3.501; other32 rows zero bonus. Persistent checkpoint readback SHA passed,
until-stopped released. TB8035 serves all four new reward cards for19-27-28.
Initial diagnostic mean bonus0.6166 versus pose0.0641, not evidence of learned
improvement. Source SHA5f07346b7b396477ff80d2b312732caf7a2a5e5551f111110248310022429032.
Receipt deployment-verified.json and bonus-live-verified.json in the directory above.
Original20039_final SHA e2b58bfe83ae77792f4ad54fee2467559ca380fc3dd2d8218e9a24c2a7e9296d.

**November 2 two-passive-leg crawl stall audit — ANALYSIS ONLY.**
Pinned actual checkpoint19886 (SHA aa06a9f844cca00d0daa4b14d62450b0d0868ffd967cc80f56b294f52aea6c28).
96 isolated GPU worlds,32 per leg mask,256 ticks with actual training noise,
random disabled-init bank and resets; no optimizer/normalizer updates.
One-right/one-left/both legs disabled mean forward speed28.48/30.47/3.84cm/s;
targets42.15/42.01/23.38cm/s. Both-passive pose position+rotation contributes
97.6% of mean loss. Dense reward is exp(-summed loss), median2.09e-6;
81.3% of transitions below0.001. Algebraically correcting uniform translation
velocity gives median absolute reward gain9.72e-8 (not a physical intervention).
COM full-cycle band accepts forward2.45–38.95cm/s for both passive; standing
still costs only0.000203 in this term. Body position targets follow actual
pelvis XY, so they do not provide dense world-progress correction.
80cm/130tick pelvis sphere admits approximately4.4–6.0cm/s constant forward
motion depending phase (assuming correct reference height/no lateral error),
far below23.38cm/s target. Of57 observed both-passive failures,53 hit pelvis;
two each hit hands. Counts are events with censored episodes, not failure rates.
Latest actual replay19886 differs: both-passive terminates57ticks/1.9s at right
hand54.39cm>54cm, pelvis still50.4cm<80cm; only4.97cm forward travel.
Failure penalty500/zero bootstrap confirmed; critic median value-261.6 for
both-passive, so punishment is present and represented. Arms receive nonzero
commands (~1.18rad/s RMS), correct enabled flags; passive legs zero torque,
excluded MSE/spheres;50% reference phase advances. No accidental arm disabling.
Secondary observability issue: actor/critic lack world-target lag/window age;
shifting scratch sphere target2m changes failure predicate but obs by0.0.
Do not add timing context automatically: user previously opposed it.
Recommended isolated next experiment, NOT deployed: separate dense forward
speed/progress reward for two-passive-leg moving crawl, outside the exponential
pose reward, retaining a bounded imitation component and existing failure cost.
Evidence establishes signal imbalance, not that this change will learn a gait
or that current torque suffices for sustained crawling. Do not increase caps or
failure cost on this evidence alone. Current run/source/settings unchanged;
412 production hashes match, training19986/1309868032samples, no audit processes.
Evidence Saved/MimicKitSlowLoco/crawl-stall-audit-20261102/{analysis.json,
signal-comparison.png,rollout.npz,ppo.json,final-verification.json}; helpers
audit_crawl_stall_remote.py and summarize_crawl_stall.py. Existing capacity
audit below remains limited to a short arm-driven stroke, not sustained gait.

**November 2 upper-body capacity audit — ANALYSIS ONLY, training unchanged.**
User asked whether moving crawl can propel itself with both legs passive.
Pinned checkpoint18486; isolated scratch source on the retained GPU, no new GPU.
Actual mass78.255kg, passive legs24.476kg; shoulder100Nm/axis, elbow70Nm,
wrist50Nm/axis, torso200Nm/axis. Existing head-height strength blend changes legs,
not these upper-body caps. All14 passive leg DOFs verified zero torque.
128 matched authored-start12s tests (policy1/2/4x caps, independent reference
servos, hold/off/powered-leg controls) did not establish sustained legless crawl.
This is not evidence of mechanical impossibility: even the generic powered-leg
reference servo failed. Random-passive follow-up hit the bounded900s audit timer
before output; no result is claimed for that campaign.
Independent64-world2.5s arm-pull tests and64-world selective-cap tests record
actual240Hz motor/ground impulses. Example at reference phase3/8: current caps
move COM17.15cm and pelvis24.61cm, with minimum pelvis35.8cm/head38.1cm and no
pelvis/torso/head floor contact. No initial velocity, external force or leg torque.
Same controller/target with shoulders2x gives COM17.73cm (only0.58cm improvement).
Whole upper body2x instead loses balance. This is a short-stroke capacity witness,
NOT proof of a repeatable gait, arbitrary random-leg recovery, or the23.4cm/s
reference-speed requirement. Starts vary strongly; repeated larger pulls can
tip sideways. More torque without retuning is not a trained-policy comparison.
Static holds carry269–323N on arms versus445–499N on passive legs. Equal friction
and rear-biased support make load transfer/hand placement strong suspects;
torque-only explanation is unsupported. One shoulder does reach its100Nm cap
during the selected stroke, so do not claim unlimited reserve or no saturation.
Stock ground sensor exposes normals only here; audit reconstructs ground-only
normal AND manifold tangential impulses (not self-contact). Selected force
integration agrees with measured horizontal COM displacement within~6mm.
Evidence Saved/MimicKitSlowLoco/crawl-capacity-20261102/analysis.json and
capacity-comparison.png; all selective starts retained, not only the example.
Helpers audit_crawl_capacity_remote.py, probe_crawl_pull_remote.py,
probe_crawl_selective_remote.py, summarize_crawl_capacity.py. All probe processes
exited.412 production file hashes unchanged; main2048 trainer advanced to19816,
1298726912samples. No live source/config/gain/reward/motion/deployment edits.

**November 2 moving-crawl legs-only — VERIFIED RUNNING.**
Moving crawl (`crawl`, not `crawl_idle`) now always has both arms enabled.
Perturbed choices: right or left leg disabled (uniform selection,90% reference
speed), or both legs disabled (50%). No three-disabled moving-crawl rows.
Vanilla crawl unchanged. Crawl-idle/all other motions retain prior mask choices.
Global cohort quotas205/615/614/614 retained. Cohort3 redistributed equally over
7eligible motions (87/88each); cohorts1/2 remain76/77each over8motions. Lying and
sitting vanilla-only. Replayer33cases, including three moving-crawl cases.
130tick crawl sphere windows, radii,500/100 perturbed/vanilla failure penalties,
agonising exemptions, passive-limb torque/MSE/sphere exclusions unchanged.
Pure exhaustive rules comparison confirms all9other motions unchanged. Full2048
GPU preflight from SHA-verified18421 passed36864 boundaries, three finite resumed
updates, partial-reset masks/flags, reference speed consistency and33 independent
MSE/reward reconstructions. Unreachable crawl/cohort3 combination asserted absent.
Latest18485_final downloaded and SHA verified against persistent backup. Resumed
on SAME retained RTX4000Ada podvpv6saq7zyooak into
20261102_140858_uefn_slowloco_disabled_curriculum_crawl_legs_only_2048,
trainer5088/guard5089,bridge62948/dashboard9664. Live18486->18496,
1212219392samples verified. Optimizers/normalizer restored;33live replay cases
independently verified, moving-crawl arms enabled, persistent checkpoint readback
passed. Until-stopped released. TB8035 run14-08-58; local8021 replay verified33cases with both crawl arms enabled.
Helper Labs/RoboticMotionAE/deploy_crawl_legs_only.py; receipts in
Saved/MimicKitSlowLoco/crawl-legs-only-deploy-20261102. Source SHA 7b75073bb8269bb840f688dd52c0be8c8c9bfd582e9f5fd77bf20af34dd3b0d8.
Following sections are historical and superseded by this section where changed.

**November 2 crawl130 / perturbed penalty500 — VERIFIED RUNNING.**
User requested130tick crawl pelvis recenter and fivefold failure penalties on
all perturbed rows. Crawl/crawl_idle windows130, other motions70; sphere radii
unchanged. Precomputed per-world penalties500 for cohorts1/2/3,100 forvanilla.
Applied once on FAIL with zero bootstrap; no TIME penalty. Agonising variants
retain failure exemptions. Lying/sitting stay vanilla-only and34replays retained.
Row-specific penalty metadata is preserved through shared replay metadata, so
reward reconstruction and replayer reflect actual500/100 values correctly.
Full2048 preflight from SHA-verified18118 passed36864 boundary cases, three
finite resumed updates, disabled torque/MSE exclusions and34 independent reward
reconstructions. Actual periodic target class tested through130/260 recenter.
Resumed latest18220_final, locally/persistently SHA verified, on SAME retained
RTX4000Ada podvpv6saq7zyooak ($0.28/h). Run
20261102_131201_uefn_slowloco_disabled_curriculum_crawl130_penalty500_2048,
trainer4168/guard4169; bridge38704/dashboard48040. Live18221->18231,
1194852352samples verified; actor/critic optimizers and normalizer restored.
Live34rows independently reconstruct losses/rewards, correct penalty by cohort,
130/70 metadata, moving world target and exact recorded recenter positions.
Persistent checkpoint readback verified. Until-stopped released; TB8035 run
13-12-01. Local8021 replay verified34rows with130/70 windows and500/100 penalties.
Helper Labs/RoboticMotionAE/deploy_crawl130_penalty500.py; receipts under
Saved/MimicKitSlowLoco/crawl130-penalty500-deploy-20261102. Source SHA 3c6393fa9a6d97d643291a4ee9070fad2b3456892b661e7e29513f07bd54045a.
Following sections are historical and superseded where changed above.

**November 2 crawl100 / relaxed-pose sampling — VERIFIED RUNNING.**
Resumed latest17817_final, locally/persistently SHA verified, on SAME retained
RTX4000Ada podvpv6saq7zyooak ($0.28/h). New run
20261102_114802_uefn_slowloco_disabled_curriculum_crawl100_2048;
trainer3023/guard3024, bridge16144/dashboard7508. Live17818->17828,
1168441344samples, optimizer/normalizer restored. Persistent checkpoint readback
verified; setup watchdog released to until-stopped. No extra GPU allocated.
Lying/sitting now vanilla only. Global cohort counts205/615/614/614 retained;
perturbed slots evenly redistributed across8eligible motions (76/77 per group).
Crawl/crawl_idle world pelvis sphere reanchors every100ticks; other motions70.
Radii unchanged: pelvis40cm vanilla/80cm perturbed. Target follows the scaled
reference in world space, resets horizontal anchor only, and preserves target Z.
Per-row replay metadata now explicitly includes actual100/70 reset interval;
old screenshot150 label was not actual old physics70. Replayer34cases:
10vanilla +8each perturbed group. Local8021 converted replay and TB8035 run
11-48-02 verified. No motion/loss/strength/config changes. All previous passive
limb exclusions, agonising failure exemptions and -100 failure penalty retained.
Full2048 GPU preflight passed36864 termination boundaries, three finite resumed
updates and independent34-row MSE/reward reconstruction. Live checks also verify
crawl target movement and exact XY reanchor at recorded100tick boundaries.
At50% crawl speed, authored travel before reset is76.5cm, less than80cm radius:
standing still can still pass that case. At60% travel90.8cm exceeds radius. User
informed; exact requested radius/timing retained without tightening.
Helper Labs/RoboticMotionAE/deploy_crawl100.py; all receipts in
Saved/MimicKitSlowLoco/crawl100-deploy-20261102. Source SHA 4cd9f83407df2e004f7332f766299864a74b1e675725c55c3f35a4196742217d.
Following dated sections are historical run state, superseded by this section.

**November 2 agonising exemption / perturbed radii — VERIFIED RUNNING.**
User requested no failure termination for agonising and agonising_idle (all cohorts)
and double all sphere radii for perturbed rows. Normal10s TIME reset retained;
no failure penalty on exempt rows, other failures still-100. All enabled spheres
including head and pelvis doubled once forcohorts1/2/3; vanilla unchanged except
agonising exemption. Passive limbs remain excluded. Pelvis40->80cm, recenter70
unchanged; limb27->54cm, limp54->108cm, limp-idle hands20->40cm. Row metadata
removes exempt spheres and carries actual radii/readiness into replayer.
Full2048 GPU preflight passed36864 boundaries,3 resumed finite updates,40 replay
rows and independent MSE/rewards; no loss/strength/motion/settings changes.
Latest15026_final locally/persistently verified. Same retained podvpv6saq7zyooak;
new20261102_033522_uefn_slowloco_disabled_curriculum_agonising_free_2048,
trainer1688/guard1689,bridge49672/dashboard50748. Live15027->15037 verified,
985530368samples; optimizer/normalizer restored.40 live replay rows checked,
agonising variants never FAIL and have no sphere points; all other per-row radii
match requested multiplier. Independent MSE/reward and persistent backup readback
passed. Until-stopped released.8021 local replay and8035 new run verified. Source9934febb95bc62346c63a9d832df9cf5c16980effe9a4aea03e3014884f15e49.
Helper Labs/RoboticMotionAE/deploy_agonising_radii.py; receipts under
Saved/MimicKitSlowLoco/agonising-radii-deploy-20261102. Previous curriculum section
is historical run state; current source/settings above take precedence.

**November 2 disabled-limb curriculum — VERIFIED RUNNING.**
Replacement vpv6saq7zyooak, Secure RTX4000Ada at$0.28/h. Original5xs589fdlcb7nr
remains EXITED with disk preserved. No duplicate GPU. Resumed14765_final into
20261102_024758_uefn_slowloco_disabled_curriculum_2048, trainer775/guard776.
Full2048 resumed preflight passed3 finite PPO updates,30720 termination boundary
cases, dead torque0, vanilla equivalence and independent40-row replay reconstruction.
Live14766->14776 /968425472 samples verified; optimizer restored, arm flag scales1,
critic grad_clip100. Live independent raw MSE/reward reconstruction passed all40rows;
persistent checkpoint readback SHA verified. Setup deadline released to until-stopped.
Source87706a8ef5d045c4a3dee85dc000e8534bce1bc54dfbd89cdbe8ac1132c8f8dc.
Bridge61248/dashboard59276;8021 and8035 HTTP200; TensorBoard includes02-47-58;
local replay40rows has vanilla/1/2/3 labels, disabled limbs and speed percentages.
Mixed crawl speeds60%/50% confirmed. Availability heartbeat completed and removed.
Latest pre-change14765_final remains local+persistently SHA verified
(6a958d83df400cdce0c06a7d8df9f1a6b922424e2b2f23e829aba871aa76a957).

First attempt20261102_015009 failed on update14766 with nonfinite parameters;
existing failure_stop guard stopped the original pod. No corrupted checkpoint
promoted. Old fresh-agent200-world preflight missed restored optimization.
CPU restored-critic stress test on new initial poses reproduced overflow with
unclipped SGD; gradient norm clipping100 kept32 updates finite. Prepared repair:
critic grad_clip100, all optimizer state/LR retained; only previously constant
arm-enabled observation channels154/155 std raised to1 (mean1 unchanged), keeping
all vanilla inputs bit-identical. This repair is now validated by resumed preflight and advancing live updates.
New preflight requires actual14765, full2048 worlds,3 finite resumed PPO updates,
physics/masks/termination checks and independent40-row replay reconstruction.
Setup failure guards defer stopping only inside the bounded20-minute setup
window; deadline guard remains active. Four actual exit-guard branch tests passed.

Approved curriculum:10% vanilla and30% each total1/2/3 disabled limbs (limp's
original passive leg counts). Preserve active limp leg and >=1 crawl arm. Random
joint-limit-valid disabled-chain initial poses; no torque, four-MSE loss or limb
sphere termination on dead chains. Preserve mass/collisions. Failure-100 applies
to all perturbed failures. Crawl speed uses slower factor: oneleg.9, onearm.6,
bothlegs.5; arm+leg.6 and arm+bothlegs.5. Scale clocks/reference velocities/phase
and COM bands together.160 observations with actual four enabled flags. Replayer
40 rows =10motions x vanilla/1/2/3, labels include disabled limbs and playback rate.
Other losses/strength/motion assets retained. Initializer bank6016 states passed
joint/floor/collision checks; original fresh-agent masks/replay checks passed.

Helpers: Labs/RoboticMotionAE/replace_disabled_pod.py allocate (reconciles original,
Community then Secure, no duplicates, immediate20min watchdog); deploy_slow_policy.py
setup; replace_disabled_pod.py upload_resume; deploy_disabled_curriculum.py
preflight,stage,launch,audit,verify. Deployment receipts and CPU audits under
Saved/MimicKitSlowLoco/disabled-curriculum-deploy-20261102. Full resumed GPU
preflight must pass before production launch. Verify2 advancing statuses, correct
model/normalizer/replay, independent persistent backup before until-stopped release.
Do not use failed launch or old200-world report as verification. No desktop control.



**November 2 limp-idle hand spheres20cm — VERIFIED RUNNING.**
User requested both hand termination radii20cm only forlimpL_idle/limpR_idle.
Runtime per-row squared radii and per-motion replay metadata updated. Other
spheres, all losses/reward, targets, physics, observations, sampling and passive-leg
exclusion unchanged. Movinglimps retain54cm hands, other motions27cm. Existing
heading alignment applies; either hand beyond20cm triggers failure with existing
-100 penalty. Actual _update_done boundary test passed40cases (both hands/all10
motions at radius+/-1mm), row isolation and reset observations. Only packaged
pipeline/slow_loco_env.py changed; no motion/config/train changes.
Resumed latest final13964, locally/persistently preserved and SHA verified, into
20261102_001108_uefn_slowloco_unperturbed_2048 on SAME retained RTX4000Ada
pod5xs589fdlcb7nr. Optimizer/normalizer restored;13965→13975,915931136 samples
verified. All10 live replay rows, radii/passive masks, reconstructed MSE/rewards,
checkpoint source/controller hashes and independent persistent readback verified.
Setup deadline released to until-stopped. Trainer17691/guard17692;
bridge58812/dashboard14952. Replayer8021 serves both20cm hand spheres on the two
limp idles; TB8035 shows00-11-08 alongside previous runs. Source SHA
 ee27e07fb85701e9e193aafc08872725e1c524ca961a49c2040d162ba39e3e65.
Helper Labs/RoboticMotionAE/deploy_idle_hand20.py; receipts
Saved/MimicKitSlowLoco/idle-hand20-deploy-20261102. No desktop interaction or newGPU.

**November 1 limp idle asymmetry audit — READ ONLY, training unchanged.**
Pinned latest-at-start checkpoint13788 (persistent SHA verified) of230938.
Deterministic replay: L idle hands~4-6cm error, R~27cm; R arms account for87% of
pose loss. R pelvis~6.1cm height error/15.1deg orientation error versusL~2.4cm/
2.9deg. Eight matched starting breathing phases reproduce this: hand errorL~5.5cm,
R~26.6cm; both survive10s. Correct passive masks/205rows each/full head-strength;
zero passive torque and no sampled enabled motor saturation. Authored targets both
COM-centred with5.75cm minimum active-sole support margin and no sampled limits
violations. Instantaneously restoring arms leaves R geometric COM support margin
positive (~3.6cm), BUT dynamic arm-only target servo starting2s caused R8/8 failures
(ticks135-292), L0/8. Thus current R learned controller relies on its arm strategy;
static COM projection alone was insufficient. This does NOT prove R target is
infeasible: intervention changes momentum/proprioception and learned leg response.
A full-enabled-joint target servo from reset failed BOTH (L40-47ticks,R64-100), so
that controller cannot establish target feasibility either. Optimistic static
contact-force LP found passive-joint residuals for both targets, slightly smaller
onR, omitting joint-limit reactions; no R-specific strength shortfall established.
Confirmed learning concern: exp(-sumloss) settled reward averages0.3776 L versus
2.85e-5 R, with mean loss~1 vs11. R's arm pose error dominates this saturation.
Interpretation: coupled learned balance compensation plus very weak imitation
reward contrast; target-specific instability remains unproven. Avoid merely
raising arm MSE. Next test should address dynamically settled passive-leg/stance
reference and/or reward contrast, isolated before changing training. No source,
settings, targets, optimizer, trainer, pod or desktop changes. CPU geometry/LP
and three bounded80-world evaluation probes on SAME retained GPU only.
Artifacts/checkpoint/probe arrays/reports/plot: Saved/MimicKitSlowLoco/
idle-asymmetry-audit-20261101. Scripts audit_limp_idle_balance.py,
audit_limp_idle_statics.py,plot_limp_idle_audit.py in Labs/RoboticMotionAE.

**November 1 approved limp idles — VERIFIED RUNNING.**
User approved v2 pelvis/COM/arms preview and authorized heading-invariant idles in
training. limpL_idle/limpR_idle appended after the original eight motion IDs.
160 inputs preserved: original eight command slots remain; limpL/limpR slot +1
is hopping, -1 is corresponding idle, all other command slots zero. Limb flags
still identify the passive leg. Matching motor mask, all-four-MSE exclusion and
disabled-foot sphere exemption carry over. Active-leg velocity5x, head velocity3x,
head-height strength, failure-100 and zero pose leeways retained. New idles use
world-Z-yaw-invariant pose/articulation losses and aligned limb spheres; no
reference XY travel velocity or flat-COM loss. Their pelvis40cm world sphere
keeps XY anchor fixed between70tick recenters; authored absolute Z retained.
Ten looping motions approximately equally sampled (204/205 rows per motion,
2048 total; idle_row_fraction0.6). Original eight motion files unchanged.
80-world remote preflight passed physics, passive torque0, signed commands,
subset resets, seven yaw rotations (max loss discrepancy2.98e-7), height/tilt
sensitivity, one PPO update, failure penalty and ten replay conversions.
Resumed latest final13487 from220301, safely preserved locally and persistent,
into20261101_230938_uefn_slowloco_unperturbed_2048 on SAME retained RTX4000Ada
pod5xs589fdlcb7nr ($0.20/h). Actor/critic optimizer and normalizer restored;
prior samples883949568; advancing13488→13498 /884670464 samples verified.
Live ten-row masks, spheres, sampling, commands and all four MSEs independently
checked against actual replay values; terminal rewards reconstructed. Checkpoint
source/controller hashes and independent persistent readback SHA passed. Setup
deadline released: runs until stopped. No new GPU, user desktop or AE changes.
Trainer16310/guard16311; bridge9464/dashboard60224. Local replayer8021 serves all
10 rows and TensorBoard8035 lists23-09-38 alongside previous runs. Source SHA
3d10b0c9aa5808a87b2488a14c251489b25d719ecdea808b7a0bc617045abafc.
Helper Labs/RoboticMotionAE/deploy_limp_idles.py; complete receipts including
preflight, latest-checkpoint, live-loss/metadata, deployment and telemetry checks:
Saved/MimicKitSlowLoco/limp-idles-deploy-20261101. Approved v2 motion provenance
remains in limp-idles-preview-20261101/report.json. Older NOT DEPLOYED preview
entries below describe their historical state and are superseded by this entry.

**November 1 limp idle preview v2 — pelvis motion, centred COM, relaxed arms; NOT DEPLOYED.**
User rejected fixed pelvis/subtle movement and requested pelvis sway, centre-of-mass
alignment over active foot, and arms down like normal idle. Same frame26 limp base.
Arms now use normal unarmed idle mean joint rotations, plus its full slow movement.
Transfer normal idle's slow0.1-0.6Hz components at original amplitude, including
pelvis orientation/height, torso, head and arms. Ten-second120Hz seamless loop.
Analytic two-bone IK preserves BOTH complete foot world transforms while pelvis
moves. Solve pelvisXY each frame so physical mass-weighted COM projection is at
active sole centre. Base pelvis shifts ~4.15cm sideways forlimpL and4.24cm opposite
forlimpR, with only0.34/0.10cm forward adjustment; no lowering was needed.
Pelvis range ~1cm XY,0.36cm height, up to3.55deg angular excursion from source idle.
Active-foot centre error<1e-6mm numerically; foot FK position/rotation errors~1e-15.
No floor penetration or sampled collider overlap; joint limits checked every frame.
Largest joint step0.0477deg at120Hz, loop adjacent-velocity mismatch0.00051deg/step.
Headless software-browser Play/Space/pause/loop checks passed; front/side/3-4
screenshots visually inspected. Viewer uses proper UTF8 and versioned script URL.
Same preview URL /Saved/MimicKitSlowLoco/limp-idles-preview-20261101/; refresh toload.
v1 files preserved under v1-before-pelvis. New draft PKLs/report/continuity-check/
viewer-check and screenshots are in main preview directory. No dynamic balance
claim: this remains a kinematic authoring preview. Existing training/source/motion
package and GPU untouched; await user's approval before adding these motions.

**November 1 limpL_idle / limpR_idle — DRAFT PREVIEW, NOT DEPLOYED.**
User requested quiet one-foot idle targets derived from limp frames with breathing,
and explicitly wants to see them first. Offline drafts select frame26 (zero-based)
from each currently deployed limp: lowest COM-to-active-foot offset among quiet
support frames. Active right foot forlimpL, left forlimpR. Flatten only active
ankle (~1deg), ground full sole at1.5mm; preserve authored body/leg pose. Passive
ankle corrected minimally into real limits/floor clearance (2.61deg L,0.43deg R).
Disabled foot is not counted in support-area checks, even though its toe rests
near the floor. Pelvis and both legs remain exactly fixed across the new clips.
Breathing extracted from M_Neutral_Stand_Idle_Loop_Unarmed.pkl in final-phase-source:
dominant0.3Hz torso motion plus its second harmonic, quaternion-local upper-body
deltas,75% torso/50% head+arms, excluding root/leg sway. Seamless3.333s/120Hz loops.
Minimum COM margins inside active sole2.014cm L/1.957cm R over breathing cycle;
minimum collider floor clearance>=1mm, no collision or joint-limit violations
at sampled checks. Upper-joint frame steps<0.019deg; exact loop closure. These
are kinematic checks, not a dynamic balance/policy test.
Preview http://127.0.0.1:8863/Saved/MimicKitSlowLoco/limp-idles-preview-20261101/
shows both idles side by side, active/disabled-leg colors, support polygon and
COM marker, breathing toggle, synchronized orbit and front/side views. Play,
Space pause/resume and loop wrapping tested in a separate headless software-rendered
browser; no user's desktop/browser interaction. Paused views render on changes.
Builder Labs/RoboticMotionAE/build_limp_idles.py; viewer Labs/RoboticMotionAE/limp_idle_viewer;
QA Labs/RoboticMotionAE/check_limp_idle_preview.py. Draft PKLs, report.json,
viewer-check.json and screenshots in Saved/MimicKitSlowLoco/limp-idles-preview-20261101.
No live package, dataset, AE, one-hot, masks, run or GPU changes; existing eight-
motion run remains the current configuration. Await user review before deployment.

**November 1 remove limp pose leeways, rollback12968 — VERIFIED RUNNING.**
User reported limpR regression and requested removal of leeways plus rollback to
13000. Exact13000 unavailable; user explicitly chose nearest preserved earlier
12968 over13368. Both10cm active-leg position and15deg rotation dead zones are
removed: ordinary position and rotation-matrix MSE restored. Active thigh/shin/
foot linear and angular velocity MSE remain5x throughout both limp episodes.
Passive leg remains excluded, head velocity3x and all other motion/motor/
termination settings preserved. Precomputed powered-leg mask is now used only
for velocity weighting; obsolete rotation-leeway helper removed. Metadata records
position/rotation leeways disabled, radius0m/angle0deg.
Selected12968 validated ZIP/resume state and SHA matched local/persistent/remote.
Outgoing13662 final separately preserved locally and persistently as fallback.
Remote64-world physics/PPO/eight-replay preflight passed, including independent
position/rotation/velocity cost checks and passive masks. New run
20261101_220301_uefn_slowloco_unperturbed_2048 resumes12968 (optimizer and normalizer
restored), trainer15231/guard15232, bridge2304/dashboard14188. Verified12969->12979,
850,657,280samples,2048worlds/160inputs/eight motions256rows each. All eight live
raw replay MSE components independently reconstructed with zero allowances and
active-leg5x. Checkpoint source and live metadata verified; fresh persistent
checkpoint independently read/hash verified; until-stopped deadline restored.
Same RTX4000Ada pod5xs589fdlcb7nr retained; no allocation, desktop control or
local GPU workload. Checkpoint SCP initially timed out while old trainer ran;
resolved using matching retained pod copy, independently hash verified.
Source SHA e54a0da5bdd96fd41b9e9818dc8d6503ec549f013db8813b707b0dce9a45753f.
Helper Labs/RoboticMotionAE/deploy_activeleg_no_leeway.py; receipts
Saved/MimicKitSlowLoco/activeleg-no-leeway-deploy-20261101.

**November 1 limp active-leg velocity MSE x5 — VERIFIED RUNNING.**
User chose constant whole-active-leg weighting instead of the proposed stance-only
foot rule. Both limps: linear and angular velocity MSE x5 on active thigh, shin
and foot, at every frame (right leg onlimpL, left onlimpR). Four extra copies
of those errors plus original, preserving the15-body/component denominator.
Precomputed row/body mask; no contact/phase gating. Passive leg remains excluded;
10cm position and15deg rotation allowances, head velocity3x, all other motions,
strength and termination settings unchanged.
Remote64-world physics/PPO/eight-replay preflight passed, with independent
per-body velocity weighting, passive exclusion, static yaw and existing leeway
checks. Latest13461 final checkpoint preserved locally and on persistent storage
with SHA verification. Same retained RTX4000Ada pod5xs589fdlcb7nr; no allocation,
desktop control or local GPU workload. Resumed optimizer/normalizer into
20261101_213102_uefn_slowloco_unperturbed_2048, trainer14010/guard14011;
bridge60336/dashboard53008. Verified13462->13472,882,966,528samples,
2048worlds/160inputs/eight motions256rows each. Live raw replay position,
rotation, linear and angular losses independently reconstructed for all eight
motions; live multiplier metadata and checkpoint source hashes verified.
Persistent checkpoint independently read/hash verified; deadline released to
until-stopped. Source SHA
e1c632a1806a62803bdf703ea119ca0f691c568eba19b44ff448c68c64b922ea.
Helper Labs/RoboticMotionAE/deploy_activeleg_velocity5.py; receipts
Saved/MimicKitSlowLoco/activeleg-velocity5-deploy-20261101.
Mini-hop improvement remains to be evaluated after training; launch verification
is not evidence of learned behavioral improvement.

**November 1 limpR post-landing mini-hop audit — read-only; training unchanged.**
User requested detection from latest foot speeds. Latest complete capture13268
shows active left foot inlimpR stops at133-134 after touchdown132, then reaches
0.517m/s at135 and0.301m/s at137 before pinning at138. Reference135 is0.0174m/s.
Seven settled-cycle peak speeds: median0.505m/s forlimpR versus0.041m/s forlimpL;
limpR moves roughly4.4-5.8cm horizontally after landing versus<0.06cm in most
limpL cycles. Measured collider-centre velocity from recorded body-origin velocity
plus angular cross offset. Lowest box corner remains near floor: rocking/sliding
readjustment, not a second clearly airborne hop at30Hz. Same asymmetric grounded
centre-bounce pattern in12968/13068/13168; different reset phases, not a matched-seed
learning comparison. Active/passive sides and equal leeway masks are correct.
Current foot velocity/angular MSE is active: frame135 contributes0.1208 out of
1.2649 total loss. Foot position cost0.0020 (11.05cm error with10cm allowance),
rotation cost0 (9.20deg within15deg). No claim that new leeway caused its onset.
Reward-only held-foot counterfactual already favors pinning for that foot alone;
it is not a physically feasible rollout or proof of whole-body causal incentives.
Suggested next experiment, NOT implemented: stance-only active-foot linear/angular
velocity MSE multiplier (start5x), using a precomputed reference planted/slow-foot
mask with smooth landing/toe-off fades. Keep10cm/15deg leeway and ordinary hop
phase unchanged. Track post-landing speed bursts, slip and hop success together.
Evidence/script: Saved/MimicKitSlowLoco/minihop-audit-20261101; speed-audit.json,
latest-replay.npz, settling-speed.png; Labs/RoboticMotionAE/audit_limp_minihop.py.
No GPU workload, desktop control, trainer restart, or training-source edit.

**November 1 limp active-leg rotation allowance — VERIFIED RUNNING.**
User requests15deg rotation leeway in addition to10cm position leeway. Same
active thigh/shin/foot: right onlimpL, left onlimpR. Remove15deg from the
shortest3D orientation mismatch, retain its relative axis, then evaluate the
original rotation-matrix MSE with the existing body/component denominator and
weight. At20deg, penalize5deg; within15deg zero. Quaternion-sign invariant,
not a separate15deg allowance on each Euler axis. Passive legs still excluded;
velocity/angular MSE, other bodies/motions, termination and motors unchanged.
Remote64-world physics/PPO/eight-replay preflight passed, including6912 known
shortest-angle/sign cases and2304 position cases. Static yaw invariance retained.
Helper Labs/RoboticMotionAE/deploy_activeleg_rotation15.py; receipts
Saved/MimicKitSlowLoco/activeleg-rotation15-deploy-20261101. Same retained GPU,
no desktop interaction/localGPU workload. Resumed12967 final, independently
preserved locally and on persistent storage with SHA verification. New run
20261101_202450_uefn_slowloco_unperturbed_2048, trainer13157/guard13158;
bridge31648/dashboard37932. Source SHA
72a60dedfc8ec1fb456613b9978dd3e62fa92b676d002575e459efcbfccbcf6b.
Verified12968->12978,850,591,744samples; optimizer/normalizer restored,
2048worlds/160inputs/eight motions256rows each. Live metadata and checkpoint
source hashes verified. Independently reconstructed position and shortest-angle
rotation MSE agree with recorded losses on all eight replays, including both
active-leg allowances and passive masks. Fresh persistent checkpoint independently
SHA verified; setup deadline released to until-stopped on retained GPU5xs589fdlcb7nr.

**November 1 limp active-leg position allowance — VERIFIED RUNNING.**
User requests10cm position-MSE leeway on the active leg in limps. Precomputed
row/body mask selects right thigh/shin/foot forlimpL and left thigh/shin/foot
forlimpR. Each selected body contributes max(norm(position-target)-0.10m,0)^2,
retaining the original15-body/3-coordinate denominator and calibrated weight.
This is radial XYZ distance, not10cm independently per axis. Disabled-leg MSE
exclusions remain. Velocity/angular/rotation losses, other bodies/motions,
termination spheres,70tick/40cm pelvis rule and static yaw alignment unchanged.
Helper Labs/RoboticMotionAE/deploy_activeleg_position10.py; receipts
Saved/MimicKitSlowLoco/activeleg-position10-deploy-20261101. Retain GPU5xs589fdlcb7nr;
64-world remote physics/PPO/eight-replay preflight passed, including2304 known
position-distance cases, diagonal boundaries, passive exclusions and unchanged
velocity/rotation terms. Source SHA
1d4e7249f8ba41607490c2ebab48869b9bc10220adeb73e3fe3cffa225996900.
Resumed12838 final, local+persistent SHA verified. New run
20261101_200631_uefn_slowloco_unperturbed_2048, trainer12266/guard12267;
bridge53720/dashboard15584. Verified12839->12859,842,792,960samples;
optimizer/normalizer restored,2048worlds/160inputs, all eight motions256rows each.
Live metadata/source hashes and independently reconstructed position MSE passed
for all eight captures, including the active-leg dead zone and passive masks.
All initial captures had no failure; verification accepts that rather than
requiring an incidental failure (-100fail behavior tested in remote preflight).
Fresh persistent checkpoint independently SHA verified; until-stopped restored.
No desktop/localGPU use.

**November 1 static yaw invariance + pelvis40cm/70ticks — VERIFIED RUNNING.**
User changed the fixed pelvis world sphere to40cm and XY recenter interval70ticks.
Reference absolute height, other limb/head spheres, passive-foot exemptions,
head velocity MSE3x and head-height strength remain unchanged. All eight motions.
64-world remote physics/PPO/eight-replay preflight passed;210tick sphere-kernel
checks cover three recenters, inside/outside boundary and isolated partial reset.
Recorded limpL12429 counterfactual: max gap19.31cm over125frames; this does not
prove indefinite survival. Viewer reads recorded reset interval (old captures150,
new70); syntax checked without desktop interaction. Source SHA
a1981c89cec0c213c1d49dc98070b06df01eed703b35e953848e8fcc76b68955.
Retained pod5xs589fdlcb7nr; resumed12629 final, preserved locally and persistent
with SHA verification. New run20261101_194151_uefn_slowloco_unperturbed_2048,
trainer11436/guard11437; bridge56300/dashboard15752. Verified12630->12640,
828,440,576samples,2048worlds/160inputs and optimizer/normalizer restoration.
All eight live replays and checkpoint source hashes verified; static flat-COM
term exactly zero on all five affected motions. Fresh persistent checkpoint
independently SHA verified; setup deadline released until stopped. No desktop
control or local GPU use. Helper
Labs/RoboticMotionAE/deploy_pelvis70_radius40.py and Saved/MimicKitSlowLoco/pelvis70-radius40-deploy-20261101.
User clarified affected motions are static. Static crawl_idle,agonising,agonising_idle,
lying,sitting now align reference pelvis heading by a world-Z-only quaternion;
position/rotation and articulation velocity targets, plus limb spheres, follow
that yaw. Tilt, height and joint errors remain. Remove static flat-COM axis-band
loss and reference pelvis XY travel velocity; retain body velocity/angular MSE
(including head3x) against aligned articulation targets. Moving crawl/limpL/limpR
remain numerically unchanged. Seven heading tests on64-world production loss:
max difference3.58e-7; collider-centre errors invariant; height/tilt retained.
512 arbitrary-tilt pairs x5 yaw angles: max rotation-matrix error2.36e-14.
Remote physics/PPO/eight-replay preflight passed for the combined patch.

**November 1 head velocity MSE x3 — VERIFIED RUNNING.**
Verified12229->12239 /802,160,640samples; all eight live replays report
head linear/angular MSE3x, position/rotation1x. Head-height controller unchanged
and present in checkpoint; exact environment/controller source hashes checked.
Latest checkpoint independently persistent-hash verified; setup deadline released
until stopped. Same GPU, no desktop/local GPU interaction.
Run20261101_185254_uefn_slowloco_unperturbed_2048,trainer10095/guard10096;bridge33916/dashboard17512.
Resumed12228 final, independently preserved/downloaded/hash-verified; retained
pod5xs589fdlcb7nr,$0.20h. Source SHA 733756c1d3da0947feffff2b7d7cb3a05daa9fc06a5a2e5a4e23819a0df2b03e.
User requests stronger head linear/angular velocity tracking against wobble.
Add2x original head-only squared error to the existing linear/angular MSE,
using original15-body/component denominator and original calibrated scales:
head contribution3x, all other bodies1x. Head position/rotation, COM, passive
leg masking, head-height strength controller and150tick pelvis rule unchanged.
All eight motions,256rows each/2048;160inputs. Remote-only production-loss and
physics/PPO/replay validation PASSED: exacthead3x, all other contributions
unchanged, zero passive torque, finite PPO and eight replay rows. Source staged;
graceful latest-checkpoint handover, advancement and persistent backup verified. No desktop/local GPU interaction.
Helper Labs/RoboticMotionAE/deploy_head_vel3.py; receipts
Saved/MimicKitSlowLoco/head-vel3-deploy-20261101. Resume latest on retained GPU.

**November 1 physical head-height strength — VERIFIED RUNNING.**
Live12143->12153,796,524,544samples; eight motions256rows each,160inputs,
optimizer/normalizer restored. Actual replay masks, strengths,150tick pelvis
rule and -100failure charge checked. Checkpoint actuation_controller.json and
embedded controller/environment sources verified against deployed hashes.
Independent persistent backup hash verified; setup deadline released until
stopped. Same RTX4000Ada/$0.20h retained; desktop untouched.
Run20261101_184222_uefn_slowloco_unperturbed_2048, trainer9218/guard9219 on retained5xs589fdlcb7nr.
Resumed12142 final, downloaded/hash-verified from persistent storage; bridge9648,
dashboard35156. Source SHA bfbbad98231e214706573ff04be672d8e94a30d884a8af3c8de65d6291a3622a.
User requests strength by actual head height, all eight native motions restored.
Calibrated collider-centre head height from both limps and crawl/crawl_idle:
vanilla at0.4194127769m (highest crawl family), max at1.1672050694m
(0.9 times lowest limp1.2968945216m). Linear alpha clamped0..1.
Both enabled legs, every motion: hip200->400Nm/axis, knee150->500Nm,
ankle90->180Nm/axis. Passive leg stays0; other body caps and motor velocity
gains unchanged. Update before every30Hz action and after resets; no new
observations (160 preserved), no motion identity in strength rule.
Precomputed DOF ratios and offsets; head collision centre matches reference
and physical-state measurement. Runtime dense FK corroborates bounds within
0.07mm. New checkpoint ZIP carries actuation_controller.json plus
head_strength.py and slow_loco_env.py; raw NN weights alone do not change
Unreal motor limits. Runtime must read this contract and apply the same ramp.
Same retained GPU; remote-only64-world physics/PPO preflight PASSED in isolated
head-strength-preflight directory. No desktop or local GPU interaction.
Helper Labs/RoboticMotionAE/deploy_head_strength.py; receipts
Saved/MimicKitSlowLoco/head-strength-deploy-20261101. Other losses and150tick
pelvis sphere re-anchor unchanged. Restored256 rows per motion,2048 total. Full eight-row replay conversion,
controller endpoints/midpoints, actual solver bounds, zero passive torque and
finite PPO update verified; no local GPU used.

**November 1 pelvis sphere reset150 — VERIFIED RUNNING.**
Advancement11607->11617,761,397,248samples. Actual replay verifies30cm sphere,
150tick metadata, passive exclusions and -100terminal penalty. Independent
persistent checkpoint download/hash verified; setup deadline released until
stopped. User requested no desktop interaction while using PC; UI verification
was stopped on Escape and all remaining checks used remote CLI only. Viewer
code updated/syntax-checked, but final visible desktop state not verified.
Run 20261101_174831_uefn_slowloco_unperturbed_2048 resumed checkpoint11606 final, independently preserved locally
and on persistent storage. Same retained5xs589fdlcb7nr, trainer8409/guard8410;
bridge10968/dashboard2120. Source SHA cbd6402cb7ac2559773d73aa343262387e989cf9e6a766c38902802cb48cacca.
Latest user instruction supersedes the rolling/percentage rules below. Keep a
constant30cm XYZ sphere, following original reference displacement in world
space between horizontal re-anchors to actual pelvis at ticks150,300,... .
Absolute reference height is retained on re-anchor; sphere active from first
control tick, including reset ticks. No10% allowance and no rolling window.
Other head/hand/enabled-foot54cm limp spheres and passive-foot exemption remain.
2048 limp-only agents,160inputs, motor strengths/losses/-100FAIL unchanged.
Production-kernel450-tick tests and real64-world termination tests passed;
full64-world PPO/replay preflight passed. Live backup/advancement verification passed. Viewer new rows show sphere and next recenter
countdown; old recorded rules retain their historical visualization.
Helper Labs/RoboticMotionAE/deploy_pelvis_reset150.py; receipts
Saved/MimicKitSlowLoco/pelvis-reset150-deploy-20261101. Retain same GPU.

**November 1 pelvis radius correction — SUPERSEDED, never deployed.**
User rejected removing the spatial radius, approved base radius plus10% travel,
then specified30cm. New pelvis rule is a true XYZ sphere with effective radius
0.30m + 0.10 * norm(reference XY displacement over the rolling two-cycle window).
Centre remains actual(t-W) XY + reference displacement XY, with absolute reference
Z. Limp window70ticks; full XYZ sphere applies after warmup, height-only against
the same effective radius during warmup. This intentionally adds30cm leeway on
top of the10% allowance; it is not a strict90%-speed floor. Other spheres54cm on
limp rows and passive-foot exclusions unchanged. Viewer preserves historical
cylinders but draws the new sphere and recorded radius for new rollouts.
Helper Labs/RoboticMotionAE/deploy_pelvis_radius30.py; receipts
Saved/MimicKitSlowLoco/pelvis-radius30-deploy-20261101. No GPU release/allocation.

**November 1 rolling pelvis displacement — VERIFIED RUNNING.** Verified advancing to iteration 11461 / 751,173,632 samples; persistent checkpoint independently verified and setup deadline released to run until stopped. Desktop visual verification was interrupted by the user pressing Escape; no further computer control attempted.
Resumed11430 final local+persistent hash-verified on retained5xs589fdlcb7nr.
Run20261101_173113_uefn_slowloco_unperturbed_2048,trainer7918/guard7919,
bridge49668/dashboard58496. Source SHA
 ddcb1058b844e86f8e36bef89950e4936e7bb0a955de3c0fe6f119069601d42f.
Full64-world PPO/replay preflight passed, including passive torque zero,
160inputs and reset subsets. Live checks passed and setup deadline was released.
User clarified require90% target progress (allow10% less), accepted rolling two
hop-cycle check and resume latest. Replaces permanent pelvis trajectory error
with horizontal vector displacement error over two authored cycles: rolling
centre=actual(t-W)+reference(t)-reference(t-W). Radius=max5cm,10% norm(reference
XY displacement). Limp W=70ticks/2.333s. Full-window warmup gates horizontal
check only; absolute reference height remains immediate54cm on limp rows.
Direction remains in vector error; overspeed beyond tolerance is also an error.
Histories reset per row and use a bounded preallocated GPU ring. Other spheres,
passive-leg exclusions,-100FAIL charge,2048 limp-only worlds and160inputs unchanged.
Synthetic95%/90% pass,85%/stationary/sideways fail; old drift expires,partial reset
isolated. Real64-world done/other spheres/height/timeout tests passed. Full PPO
preflight caught stripped slow-loco replay metadata; restored exact deployed
recorder specializations before continuing; corrected preflight passed before deployment.
Helper Labs/RoboticMotionAE/deploy_pelvis_rolling.py; receipts
Saved/MimicKitSlowLoco/pelvis-rolling-deploy-20261101.

**November 1 pelvis replayer reset audit (display only).**
User reported stationary sphere/reset despite limbs inside. Audited actual replay
10809: limpL frame62 pelvis error54.693092cm>54cm; head9.02cm,hands8.98/2.20cm,
enabled foot12.76cm all inside. limpR frame52 pelvis54.254018cm>54cm; other active
points inside. Raw world target advances; converter uses identical XYZ->[X,Z,-Y]
for target and actual. No numeric training/display position mismatch found for
these captures; user-specific rollout identification was requested.
Viewer now shows fixed floor trajectory/start, target travel and gap, red outside
sphere, exact world target/actual XYZ, and RESET: pelvis at terminal frame.
Browser10809 frame62 agrees54.69cm with raw physics audit. Earlier static screenshot
alone did not establish playback correctness; no claim that this resolves a
different capture. Trainer unchanged/running. Evidence under
Saved/MimicKitSlowLoco/pelvis-world-deploy-20261101, terminal-world-pelvis.png.

**November 1 world-space pelvis termination — RUNNING and verified.**
Verified10709->10719,702,545,920samples; optimizer/normalizer restored,160inputs,
1024rows per limp. Live replay validates world target starts at actual pelvis,
finite per-frame XYZ trajectory,54cm threshold and exact -100 terminal charge.
Independent persistent backup verified; setup deadline released until stopped.
Browser8021 verified cyan Pelvis target sphere with target skeleton hidden at
frame25 of10709. Screenshot: pelvis-world-deploy-20261101/replayer-world-pelvis.png.
User requested a pelvis radius against the world trajectory to prevent staying
in place. Added pelvis body-origin point with raw `_ref_body_pos` target,
including animation loop displacement; full XYZ distance, 54cm on limp rows
(27cm on other motions if restored). Other spheres retain their prior alignment.
The existing -100 FAIL charge applies; timeout remains free. No MSE, motor,
passive-leg exclusion, sampling or observation changes. Real64-world threshold
and PPO/replay preflight passed, including raw-target/aligned-target independence.
Recorder exports `frame_world_pelvis_target`; replayer draws the cyan world
sphere, connector and Pelvis target label. Target spheres work independently
of the target-skeleton toggle; label now shows the actual radii.
Resumed checkpoint10708 final, independently downloaded/hash-verified from
persistent storage, on retained pod5xs589fdlcb7nr ($0.20/h RTX4000Ada).
Run20261101_162157_uefn_slowloco_unperturbed_2048, trainer7474/guard7475,
bridge30628/dashboard3760. Source SHA
80e9b5ad99cb1bded17318bb4c4c9975539abb193c1c8cb0b477c1275cca3fae.
Helper Labs/RoboticMotionAE/deploy_pelvis_world.py; receipts
Saved/MimicKitSlowLoco/pelvis-world-deploy-20261101.

**November 1 slow-loco failure penalty100 — RUNNING and verified.**
Verified10427->10437 (684,064,768samples), optimizer/normalizer restored,160inputs,
1024rows per limp, strength/masks/54cm targets preserved. Actual live replay
shows exactly one failure charge on each limp; reward accounting agrees within
2.81e-6 (exclude supervised auto_phase from environment reward). Both recorded
terminal rewards round to-100. Independent persistent backup hash verified;
setup deadline released to until-stopped. TB8035 lists15-51-41 run.
User requested the same termination penalty as locomotion. Consulted October20
loco_failure_penalty journal: fixed100 reward subtraction once on FAIL, no TIME
charge, zero FAIL critic continuation. Implemented slow_loco_failure_penalty100
in prepared config, subtracted in SlowLocoEnv._update_done after reward rebuild
and failure classification, before PPO records it. Applies to slow-loco failures;
currently only limpL/limpR are sampled. It would also apply to the other slow-loco
motions if sampling restored. No charge on TIME/SUCC and no loss-exponent change.
Replay uses existing loco_failure_penalty metadata/accounting; new config's
resume allowance changes only that key. Tests exercise all target thresholds,
normal/timeout zero cost, passive exemption and real PPO buffer/terminal targets:
failed rewards<=-99 and terminal critic target equals terminal reward exactly.
Full64-world PPO/replay conversion passed.54cm active limp spheres, disabled-leg
MSE/motor exclusions,1024/1024 rows and hip400/knee500/ankle180Nm retained.
Run20261101_155141_uefn_slowloco_unperturbed_2048 on retainedGPU5xs589fdlcb7nr,
trainer6800/guard6801, resumed10426 final local+persistent hash-verified.
Source SHA4ec75c24c4fd0a6172ed3471841d06a11ad400e864106544978dcb4a0c763ad5.
Bridge47876/dashboard60172. Helper Labs/RoboticMotionAE/deploy_failure100.py;
receipts Saved/MimicKitSlowLoco/failure100-deploy-20261101.
Reward curves across this boundary are not comparable without adding back the
terminal cost. Use survival/failure outcomes and unchanged tracking losses.

**November 1 all limp termination targets54cm including head — RUNNING and verified.**
Verified10111->10121 (663,355,392samples), optimizer/normalizer restored,160inputs,
1024rows per limp and both live replay rules:head/hands/enabled foot54cm, passive
foot excluded. Independent persistent backup hash verified; until-stopped released.
TB8035 lists2026-11-01_15-21-50_slow_loco_unperturbed_2048.
User clarified head must also receive doubled radius. All active head/hand/foot
termination spheres now54cm for limpL/limpR; disabled foot remains excluded.
Other six motion thresholds remain27cm if restored. This supersedes previous
head27cm exception. Only package slow_loco_env.py changed. Actual done-path test
across all eight motions passes26/28/53/55cm and5m checks, passive exemption,
combined failure, wrap and timeout.64-world PPO/replay preflight passes.
Continue1024rows each limp,160inputs, hip400/knee500/ankle180Nm, existing losses.
Run20261101_152150_uefn_slowloco_unperturbed_2048 on retained GPU5xs589fdlcb7nr,
trainer6357/guard6358, resumed10110 final preserved local+persistent/hash checked.
Source SHA9b6026343e7d642be9052efcc28e8bca90698948b27f13e238d7d2613295ae0c.
Bridge60016/dashboard49460. Helper Labs/RoboticMotionAE/deploy_all_radius.py;
receipts Saved/MimicKitSlowLoco/all-radius-deploy-20261101.

**November 1 doubled limp limb radii — verified; head correction requested.**
Verified10055->10065, live model/replays and independent persistent backup;
setup deadline released. User clarified the head must also use54cm. Preparing
all-target correction below; earlier head27cm behavior is superseded.
User extended doubled termination radii from feet to all limbs. On limpL/limpR,
both hands and enabled foot now54cm; disabled foot excluded; head remains27cm.
Foot radius is not doubled again. Other six motions retain27cm if restored.
Only slow_loco_env.py changed in package; replay metadata mirrors actual thresholds.
All-eight motion/target tests pass at26/28/53/55cm and5m, including passive-foot
exclusion, another target's failure, cycle wrap and timeout.64-world PPO/replay
preflight passes. Continue1024 limpL+1024 limpR with160inputs and hip400/knee500/
ankle180Nm; losses and disabled-body MSE exclusions unchanged.
New run20261101_151537_uefn_slowloco_unperturbed_2048 on retained RTX4000Ada
5xs589fdlcb7nr, trainer6005/guard6006, resumed latest10054 final saved locally and
persistent with matching hash. Bridge15136/dashboard48008.
Source SHA1a35dfc137000f5e8f4012d4cc1a44b2c8007b56e63c69f5dcee6cd5568d91a6.
Helper Labs/RoboticMotionAE/deploy_limb_radius.py; receipts
Saved/MimicKitSlowLoco/limb-radius-deploy-20261101.

**November 1 temporary limp-only training — RUNNING and verified.**
Verified advancing9989->9999 (655,360,000samples), restored optimizer/normalizer,
160-input actor/critic, live1024/1024 allocation and two limp replays. Persistent
checkpoint independently downloaded/hash verified; setup deadline released to
until-stopped. TB8035 lists2026-11-01_15-08-42_slow_loco_unperturbed_2048.
User requested removing other six motions temporarily to focus training on limps.
2048 fixed rows now1024 limpL +1024 limpR, with identical selection after every
reset. Eight-motion one-hot order and160 inputs retained; all eight assets and
reference caches preserved. Other six motions receive zero training rows.
Restore full equal-eight sampling by removing slow_loco_motion_subset from BOTH
Saved/MimicKitSlowLoco/prepared/env_config.yaml and package/prepared/env_config.yaml,
then perform normal verified continuation. The narrow resume allowance accepts
only null or [limpL,limpR], with every other saved setting still matched.
Motor caps hip400/knee500/ankle180Nm, passive-leg MSE/motor exclusions and limp
foot termination radius remain unchanged. Recorder emits only two active clips.
64-world PPO/replay preflight passed:32/32 rows, fixed IDs across resets,160inputs,
passive torque0, two actual-physics replays and working conversion.
Run20261101_150842_uefn_slowloco_unperturbed_2048 launched on retained
RTX4000Ada5xs589fdlcb7nr, trainer5603/guard5604, from final9988 checkpoint,
preserved locally and persistent with matching hash. Bridge55812/dashboard59400.
Source SHA220f583ba93cee94caa5526f2cf1d3f0ed4f601ea07c508b5e0f401ce7b9a1e0.
Helper Labs/RoboticMotionAE/deploy_limps_only.py and receipts
Saved/MimicKitSlowLoco/limps-only-deploy-20261101.

**November 1 enabled limp thighs doubled — verified, superseded by pending limp-only curriculum.**
Training advanced9948->9958 (652,673,024samples), all8 live replay rows and
160-input model verified; independent persistent backup hash matched and setup
deadline released. User then requested temporarily training only limpL/limpR.
Preparing that sampling-only continuation; keep400Nm hips,500Nm knees,180Nm ankles.
User requested double thighs after knee500. Enabled support hip torque limits are
now400Nm per axis (was200) on limpL/right and limpR/left only. Knees500Nm and
ankles180Nm retained; passive legs remain unpowered and all four passive-leg MSE
terms excluded. Other motions unchanged. Actual96tick/64world test verifies all
hip caps400 and reaches400 on both support hips; passive torque roundoff<1e-7Nm.
Full PPO/replay preflight passes. Same retained RTX4000Ada5xs589fdlcb7nr;
run20261101_145743_uefn_slowloco_unperturbed_2048, trainer5058/guard5059,
2048worlds/160inputs, resumed latest9947 final (local+persistent hash verified).
Source SHA0a41c0d93290ca03039a1b32516f2c501b893181cf4bc786ae28f219f8e285cd.
Helper Labs/RoboticMotionAE/deploy_hip400.py; receipts
Saved/MimicKitSlowLoco/hip400-deploy-20261101. Bridge14412/dashboard47956.

**November 1 enabled limp knee500 — RUNNING and verified.**
Verified advancing training9898->9908 (649,396,224 samples), restored optimizer and
normalizer, actor/critic160 inputs and all8 actual replay rows with knee500 metadata
and preserved disabled-leg MSE masks. Fresh persistent checkpoint independently
downloaded/hash verified; setup deadline released to until-stopped. TB8035 lists
2026-11-01_14-47-34_slow_loco_unperturbed_2048. Same GPU retained throughout.
User explicitly requested500Nm. Sole package change is limp_support_strength
knee_nm300->500 in slow_loco_env.py; right support knee on limpL and left support
knee on limpR only. Hip200Nm/axis, ankle180Nm/axis, passive motor masks and all
four disabled-leg MSE exclusions preserved. Normal motions unchanged.64-world
96tick actual-torque test reaches500Nm with passive numerical residual6.24e-16Nm;
zero assertion uses existing PPO preflight1e-7Nm tolerance. Full PPO/replay
preflight passes. Bundle978bb924096a5ef25e0f0e89cdb025273a62b4e4d87948b769c5370ef00f536b.
Run20261101_144734_uefn_slowloco_unperturbed_2048 launched on same retained
RTX4000Ada5xs589fdlcb7nr,trainer4675/guard4676,2048worlds/160inputs, from latest9897
(648,675,328samples), local+persistent SHA
434727d9b1c12b4b97b0faa3c59e01fea3de62ade7f2a7bf451e2d7d051882d0.
Helper Labs/RoboticMotionAE/deploy_knee500.py; receipts
Saved/MimicKitSlowLoco/knee500-deploy-20261101. Bridge59444/dashboard60048 launched.

**November 1 passive-leg MSE exclusion — RUNNING and verified.**
Verified training9840->9850 (645,595,136samples), optimizer+normalizer restored,
2048worlds/160inputs, all8 actual-physics replay rows carry the expected exclusion.
Fresh persistent checkpoint independently downloaded/hash verified; bounded setup
deadline released to until-stopped. Same GPU retained. TB8035/data/runs confirms
2026-11-01_14-36-35_slow_loco_unperturbed_2048; bridge20576/dashboard57176 publishing.
User authorized removing disabled-leg MSE. New run20261101_143635_uefn_slowloco_unperturbed_2048
launched on retained RTX4000Ada pod5xs589fdlcb7nr, trainer4170/exitguard4171,
from latest9839 final (644,874,240samples), local+persistent SHA
27be823d0ea5e3ca4a5c6929c17823d82869b19ced716b7547ab042680350af3.
Precomputed per-row body mask zeros position,linear-velocity,rotation,angular-
velocity MSE for left thigh/shin/foot on limpL and right thigh/shin/foot on limpR.
Original15-body denominator retained: other body contributions unchanged; flat
COM objective, motor masks/caps, motions, observation160,2048worlds and termination
unchanged. Metadata disabled_leg_mse exposed in actual replay. Canonical and
package slow_loco_env.py synchronized; sole package change. Targeted64-world
mask/real-step tests and full disposable PPO/replay preflight passed. Bundle SHA
e3b3ff75f46dc88c651e6b46f405943567db637656d8e18042a87c87306aa840.
Knee-specific policy-free test: current300Nm knee supplies42-54% of support-leg
positive work in first200ms (~175-177J), hits cap83-96ms. Same direct controller:
150Nm peak COM up0.846/1.021m/s;300Nm1.485/1.626;450Nm1.530/1.705;
600Nm1.537/1.703. Original150 restrictive;450 improves only3-5% for this controller.
Not reoptimized per cap, not a maximum-capacity bound. Keep current300Nm knee,
200Nm/axis hip and180Nm/axis ankle for this reward-only continuation.
Receipts Saved/MimicKitSlowLoco/passive-leg-mse-deploy-20261101; helper
Labs/RoboticMotionAE/deploy_passive_leg_mse.py. Knee evidence
Saved/MimicKitSlowLoco/knee-capacity-20261101/comparison.json.

**November 1 limp tracking deep audit — target/actuation conflict, live unchanged.**
User rejected generic hop proof as insufficient for the observed training failure.
Downloaded/hash verified checkpoint9597 (ea12501deb36775ecb6dd7dd6d1148bb25cb88813807778abc324558c5c52791).
Compared9189 vs9597 under identical current physics on32 seeded random starts per
limp motion; initial observations bit-identical. Added26,738,688 training samples
but requested good-foot swing frames (>2cm target, <1cm actual) remain missed
97.95% L /97.55% R (previous97.97%/97.84%). Mean first-failure duration combined
1.142->1.144s; no starts survive90ticks. Average reward rises, so reward progress
is not hop progress. Disabled leg still contributes20-25% of measured tracking
loss; only its foot termination is masked. Latest saved live replay limp episodes
0.367/0.500s. Current run advancing9757/639,500,288samples, no failure/backup errors.
Critical reference issue: good foot swings while disabled foot stays at~1.5mm;
COM trajectory is supported, not ballistic. Smoothed Newton COM estimate needs
~0.827/0.825 bodyweights ground support at sourceframes3-5, when only disabled
foot can supply it. Reference thus expects load-bearing controlled behavior from
fully passive hip/knee/ankle. Optimistic inverse dynamics using actual exported
MJ model, zero armature, generous all-eight-corner friction force choices:
critical swing remains inconsistent even with huge enabled torque and freely
allowed passive ankle moments; those frames have no joint-limit violations.
Finite-difference demand/omitted drag mean this is strong diagnostic evidence,
not an exact trajectory-feasibility theorem. Many small double-support residuals
can disappear with ankle constraint moments; do not overclaim all frames impossible.
Six local-only matched cases also include direct reference servos15/40, hip3x,
and powered-disabled-leg diagnostic. Triple good-hip caps barely changes servo
failure timing; powering disabled leg improves servo reward3-4x, still not stable.
No deployment, reward/target/actuator changes or provider allocation/stop. Next
recommended direction for user's fully passive leg: physically feasible hop/support
reference and tracking terms that allow passive motion, validated on a full cycle
before long training. Generic takeoff proof below remains valid but does not prove
this reference is achievable. Evidence Saved/MimicKitSlowLoco/limp-deep-audit-20261101/
{diagnosis,tracking-summary,reference-dynamics}.json and target-support-and-policy.png;
traces, checkpoint, actual-model.mjb retained. Scripts fetch_limp_deep_audit.py,
probe_limp_tracking.py,audit_limp_reference_dynamics.py,summarize_limp_tracking.py.
Initial phase metadata corrected from recorded input phase; starts were random,
not uniform phase grid, and all measured traces remain unchanged.

**November 1 mechanical hop-capacity proof — independent of neural policy.**
User correctly rejected frozen-policy cap ablations as an answer to physical
capability. Local-only direct bounded-velocity servo search (1,024 limp candidates)
found takeoff witnesses at CURRENT support caps: hip200Nm/axis, knee300Nm,
ankle180Nm/axis. Independently reran at240Hz with zero initial velocity, two
repetitions/condition, authored starts and stricter single-foot starts. For strict
starts, passive knee flexed+0.9rad and passive ankle neutral at initialization;
these poses are collision-free, within every joint limit, and passive foot starts
clear of floor. No motor enabled in passive leg, no external impulses. limpL/right
support: peak COM upward speed1.485m/s, both feet>1cm continuously0.0958s, max
simultaneous clearance3.50cm. limpR/left support:1.626m/s,0.2458s,10.38cm.
Passive foot ground impulse over first200ms exactly0; support impulse214.85/226.44Ns.
Momentum balance discrepancy0.37%/0.13%; all actuator caps respected; motors-off
controls never ascend or become airborne. Thus current thigh/leg strength permits
physical takeoff; no additional hip power is necessary merely to make a hop
possible. This does NOT establish stable repeated hopping, exact reference
tracking, or minimum sufficient caps. COM rise22.4/25.1cm is measured from crouch,
not ballistic jump height. Authored starts also hopped, with<1% push-off impulse
from passive foot; original passive ankle has an initial limit violation, which
is absent in strict tests. No live training/source/settings/GPU changes.
Evidence: Saved/MimicKitSlowLoco/limp-mechanical-capacity-20261101/
{conclusion,verification,report}.json, verification-trajectories.npz,capacity-proof.png.
Repro: Labs/RoboticMotionAE/{probe,verify,summarize}_limp_hop_capacity.py.

**November 1 hip/thigh strength follow-up — live settings unchanged.**
User asked whether more thigh power is needed. Downloaded/hash verified latest
checkpoint9397 (only100updates after stronger-knee/ankle continuation) into
Saved/MimicKitSlowLoco/limp-hip-audit-20261101. Four local frozen-policy cases,
256worlds/64 matched limp starts each,120tick horizon; all initial obs bit-identical.
Existing knee300/ankle180 support-only preserved; passive motors stay0. Hip200Nm:
35.859 mean first-failure ticks;400Nm33.813;600Nm34.531;200Nm with doubled hip
velocity gain35.266. Mean per-start peak pelvis up speed0.3872/0.3765/0.3831/0.4003m/s.
Baseline hip saturation only third axis0.80% L,2.75% R; other axes0. Hip velocity
commands near bounds<2.1%; existing bounds~6.28-9.05rad/s,gain50Nm/(rad/s).
600Nm trial actually produced up to409.3Nm; capacity was available. No demonstrated
benefit of higher hip torque or gain, so no live source/config/GPU changes made.
This tests the current frozen policy, not physical feasibility of every possible
learned hop. No airborne-success metric: upward pelvis speed is only a proxy.
Scripts sweep_limp_hips.py; raw reports/initial_obs and comparison.json in above
folder. Current live hip200,knee300,ankle180 per axis as previously verified.

**November 1 limp support strength RUNNING and verified (latest).**
Run20261101_131243_uefn_slowloco_unperturbed_2048 resumed latest checkpoint9296
from prior00-35-44, optimizer+normalizer restored,2048worlds/160inputs. Same retained
RTX4000Ada pod5xs589fdlcb7nr,$0.20/h; advancing9297->9307 /610,009,088samples,
fresh independent persistent backup verified, until-stopped restored. Local final
9296 SHA4e065eba2b49e55e363e6ecc88a1e3dfa94579e945866365f0e4a450d153023b.
Support knee300Nm and ankle180Nm/axis ONLY on enabled leg of limpL/right,limpR/left.
Implemented once at init with existing per-world motor torque-bound multiplier;
disabled leg remains0Nm, binary limb flags unchanged. Hips,other motions,gains,
losses,termination and motion files unchanged. Existing limp enabled-foot radius
54cm and disabled-foot exemption preserved. Metadata records actual intended scope.
Analysis: six frozen-policy cases,checkpoint9189,256worlds/64 matched limp starts,
120ticks; starting observations bit-identical. Mean first-failure ticks baseline
27.906,knee-only30.109,ankle-only29.859,both1.5x33.125,both2x33.781,both3x33.469.
Selected2x gives+21.05%,near-cap knee/ankle~0-2%;3x no observed added survival benefit.
All still fail in short frozen-policy test; NOT a claim of learned hopping success.
Actual64-world96tick bounds/reset/solver test passes; knee reaches300Nm,disabled0;
full disposable PPO/preflight and converted replay pass. Live eight-row strength
and termination metadata verified. Source SHA
40bc5bac0619fb843ee7a86b31226692ee2fc7882d88141001dd4f9494e4e2c7;
only package diff pipeline/slow_loco_env.py; config files/motions unchanged.
Evidence in Saved/MimicKitSlowLoco/limp-strength-update-20261101/{comparison,selection}.json
and limp-strength-deploy-20261101/{deployment-verified,strength-test,
live-strength-metadata,live-termination-metadata,resume-checkpoint}.json.
Canonical Labs/RoboticMotionAE/slow_loco_env.py updated; helper deploy_limp_strength.py.
TB8035 and replay8021 new run bridge/dashboard launched. Never release/reallocate GPU
for an ordinary continuation. Previous source snapshots retained for rollback.

**November 1 limp strength audit (read-only live run; local experiment only):**
Latest persistent checkpoint9189 downloaded/hash verified into limp-strength-20261101.
Actual64-world local physics,300 ticks,8 limpL+8 limpR rows, noiseless policy, fixed
seed20261101. Live mass78.255kg; hip caps200Nm/axis,knee150Nm,ankle90Nm/axis.
Disabled leg torque stays0. Baseline any enabled leg motor >=95% cap on51.75% L /
71.375% R sampled control ticks (last physics substep); knee31%/27.875%, dominant
ankle22.5%/41.375%. Disposable knee300/ankle180Nm, same policy/seed, reduces leg
saturation to3.25%/3.29%. Matched first-episode duration means28.75->33.5 ticks L,
26->36.375 R; combined+27.6% (16 starts), still failures. All-reset episode means
30.12->35.12 and26.93->32.94 ticks; later resets are not paired. This supports a
knee/ankle strength bottleneck, not proof that stronger motors solve hopping.
Reference enabled foot lifts~5.1cm; passive foot remains~1.5mm above floor throughout
(dragging support, not fully airborne one-legged hop). Conditional Newton-Euler
single-support inverse demand suggests knee~206Nm peak, but passive foot can bear
load and drag/contact impulses are omitted, so do NOT present that as exact required
torque or use large ankle estimates as tuning prescriptions. No live strength,
source, training or GPU changes. Scripts probe_limp_strength.py/audit_limp_demand.py;
reports/probes in Saved/MimicKitSlowLoco/limp-strength-20261101. Small single-seed
experiment; longer learned-policy comparison needed before claiming a fix.

**November 1 slow-loco correction RUNNING and verified on retained RTX4000 Ada.**
Run `20261101_003544_uefn_slowloco_unperturbed_2048` resumed latest checkpoint3988
(261,423,104 samples, final SHA85a19ef040d73c37bd1902516d224f8c5ac96808b98e9d2754120f5cd59e4d83)
with optimizer+normalizer restored,2048worlds/160inputs/eight looped motions.
Same pod5xs589fdlcb7nr,$0.20/h retained throughout; until-stopped deadline restored
after advancing statuses3989->3999 and independent persistent checkpoint readback.
Live replay verifies enabled foot radius54cm on limpL/limpR ONLY; disabled foot
excluded; all other spheres remain27cm. User explicitly clarified 'limp', not limb.
`crawl_reference_upper.py` restores original world hand rotations (dense error
<0.024deg) and head orientation. Torso compensation reduces visible head height
range11.89->1.54cm while preserving compensated leg world paths and14.8776deg
pelvis lean. Head stabilized near a reachable lower height, not exact original
absolute height; source retarget floated palms. Swing wrist height independent
of hand rotation. Stance palm centre XY drift<0.034mm; minimum elbow bend28.54deg;
no arm-leg intersection at480Hz, floor min0.5mm. Right/left elbow acceleration
peaks27.39/48.49m/s^2; left higher than rejected flattened-palm pass but below
original popping78.7. Existing left-foot limit and0.792mm foot/thigh overlap unchanged.
All8 dense contact/loop checks,64-start reset physics (zero tick1/3 failures),
disposable PPO,160-input contract and termination boundary/replay tests passed.
These are target/deployment checks, not proof the trained policy has learned them.
Source6a22e122043ce22440539605d8b06d4567265418c347e2778115f8c914972bda.
Only deployed changes: crawl.pkl,manifest,slow_loco_env.py,observe.py. Viewer8021
and TB8035 respond; bridge/dashboard new run active. Contact review8863 rebuilt,
Space/loop checked, shows verified deployment. Before reference remains immutable.
Latest new checkpoint3989 downloaded/hash+ZIP verified locally before cleanup;
14 older intermediate archives removed from persistent and owned pod,418,554,107
bytes freed in each. Final/latest/local-preserved archives and all histories kept.
Evidence: Saved/MimicKitSlowLoco/reference-upper-deploy-20261101/{deployment-verified,
live-termination-metadata,resume-checkpoint}.json; checkpoint-cleanup-20261101/complete.json;
contact-cleanup-20261031/reference-upper.json. Screenshot viewer-deployed.png in
reference-upper-deploy-20261101. Do not rerun older correction passes or release GPU.

**October31 crawl pelvis lean / both elbow jiggle repair — preview only.**
User requested forward pelvis rotation with thigh compensation to preserve legs.
`crawl_lean_arms.py` supersedes separate hand passes: 14.8776deg pelvis lean about
hip axis/pivot plus2.4026deg torso lean. Thigh local rotations compensate; all
leg world origins/orientations preserved (dense max0.0000203cm /1.25e-13deg).
Coupled smooth arm solve keeps constant stance palm transforms, allows small
reference-like tilt (~13deg each), smooth swing wrist adjustment, and20mm reach
reserve. Minimum geometric elbow bends42.1deg right /57.8deg left. Actual elbow
acceleration cost and smooth periodic elbow-plane guide replace hand-only checks.
Peak elbow acceleration right104.1->30.4m/s^2 (-71%), left78.7->36.5 (-54%).
Upper-arm angular acceleration22463->7191 and14850->7299deg/s^2. Hand rotation
peaks588->49deg/s right,484->64 left. Dense plant position range<0.021mm,
rotation<0.0027deg. Head world orientation matches reference; its height changes
with the user's requested forward lean (not the old hard head-height constraint).
No arm-leg intersections at480Hz; floor min1.449mm; no new joint-limit violations
beyond numerical1e-6 tolerance. Existing left-foot limit and0.792mm foot/thigh
overlap unchanged. All8 dense floor/seam checks pass; crawl seam0.64cm. Backup
before-pelvis-arm-repair, report pelvis-arms.json, parameters pelvis-arms-probe.npz.
Preview rebuilt/reloaded. Live run22-13-06, package, GPU untouched. Do not rerun
older arm/head passes over this candidate. Current changes are NOT deployed.

**October 31 pink crawl hand sliding repair — preview only.**
User identified sliding from source frame35, then clarified the PINK hand in
new colored markers (anatomical right). Rendered box corners moved11.20cm over
35..43 before this repair; the cyan/left plant was stationary over that range.
`crawl_right_hand_plant.py` now anchors right palm world pose on0..12 and36..54,
with a periodic lifted swing, independent swing wrist adjustment, and explicit
hand/thigh separation. Contact tilt capped35deg; lifting2frames earlier allows
reach without changing the head/torso/root/legs or the accepted left-arm fix.
Swing lift26.20cm is a deliberate reach/clearance tradeoff, not exact source motion.
No arm-leg intersections at480Hz; right-arm limits pass within1e-6 tolerance.
All8 dense floor/seam checks pass (crawl min1.418mm; seam0.64cm). Hand angular
peak1754.9 ->588.4deg/s (original reference1186.3); angular acceleration269552
->5294deg/s^2. Fixed hand markers at source35 and cyan/pink coloring now expose
sliding in the viewer, with world-fixed camera by default. Space/play still loops.
Candidate and preview updated; package/live22-13-06 run/GPU untouched. No deploy
or restart performed. Backup before-right-hand-plant; right-hand-plant.json/probe
and pink-hand-plant-fixed.jpg. This pass runs AFTER the left-hand/head passes.
Earlier rejected solve variants were not staged; final --stage-probe reruns
constraints, floor, intersections, temporal checks and unchanged-DOF assertion.

**October 31 left crawl hand plant/snap repair — preview only.**
User reported left-hand snap/sliding after head-height correction. Measured old
left-hand peak797.6deg/s near source9; planted11..43 XY path14.12cm. New
`crawl_hand_plant.py` fixes left palm world position/orientation during stance,
uses quintic XY swing between translated cycle anchors, smooth lift, and filtered
reference-relative swing rotation faded to zero at contact. Anatomical arm IK
with periodic pole curve and actual joint limits; only left-arm DOFs modified.
Dense stance drift ranges max0.0418mm, rotation0.00347deg. Hand angular peak
484.0deg/s; angular acceleration86,316 ->5,038deg/s^2. Head/root/rightarm/legs
unchanged. Dense floor min1.449mm, no arm-leg intersections at480Hz, no new joint
limit violations (left upper numerical margin~-1e-6). Existing tinyfoot/thigh
0.792mm overlap and leftfootlimit issues unchanged. All8 dense floor/seam checks
pass; moving-crawl seam position0.75cm. Candidate and viewer updated, live run
22-13-06 and package untouched/running. Backup before-left-hand-plant; report
left-hand-plant.json. This pass comes LAST after crawl_head_height.py; do not
rerun earlier upperbody passes over it. GUI Space/play loop available.

**October 31 crawl head-height correction — preview only.**
User reported head still dropping. Measured prior candidate head origin8.419cm
below original at source frame34 despite exact reference orientation. New
`crawl_head_height.py` solves periodic torso correction, hand XY placement and
arm poles together, holding head world rotation to reference and head height
within[-1mm,+15mm] of reference. Dense32x validation: rotation error0.000727deg,
floor minimum1.435mm, torso/head/arm limits pass. Head angular peak84.8deg/s equals
reference, torso115.2 vs111.8ref. Arms adapt to maintain contact; right lowerarm
peak531.1deg/s vs445.1previous/402.8ref, smooth periodic IK, no branch flipping.
Added right-hand/thigh separation after first solve revealed5.6mm overlap; final
has zero arm-leg overlap at keys. Root/legs bitwise unchanged. Existing tiny
foot/thigh overlap0.792mm and pre-existing left-foot limit findings unchanged.
All8 dense floor/seam checks pass. Candidates/crawl.pkl and viewer updated;
package and live22-13-06 trainer remain unchanged/running. Previous candidate
backed up under before-head-height-fix. Report crawl-head-height.json. This coupled
pass supersedes older head-only/torso passes; do not rerun them over this candidate.

**October 31 head amplitude revision — preview only, live trainer unchanged.**
User rejected the deployed head motion as exaggerated. Peak-speed-only validation
missed up to18.21deg orientation error vs reference. New final pass
`preserve_crawl_head_orientation.py` counter-rotates only neck DOFs9:12 to preserve
reference world head orientation: key error<1e-12deg, dense error0.000483deg,
head joint margin0.18997. All other DOFs and all body-origin positions unchanged;
hand/leg contacts and floor1.437mm preserved. Head positional excursion remains
larger because torso contact correction remains; do not claim identical trajectory.
Candidate crawl and preview updated, NOT package/live run22-13-06. Training/GPU
left running. Viewer deployed badge now depends on candidate hashes matching
actual deployed hashes. Backup before-head-reference-fix, report
head-reference-orientation.json. Constant-torso experiment crawl_head_reference.py
failed arm-limit validation and was NOT staged. This neck-only pass must come LAST
if building the preview again; it supersedes the earlier unchanged-head-joint claim.

**October 31 crawl head repair deployed; training resumed and verified.**
The contact IK's per-frame torso twists caused the head jerk; the head joint
animation itself matched the reference. `crawl_upper_cycle.py` now solves a smooth,
periodic torso/hand-placement trajectory and stable arm IK within actual limits.
Head peak rotation 365.7 -> 95.4 deg/s (reference 84.8); angular acceleration
24,436 -> 3,520 deg/s^2 (reference 3,153). Root and approved leg trajectories are
bitwise unchanged. Hand contact heights/orientations retained; XY changes <=1.99cm.
Dense crawl floor minimum 1.437mm, no new self-overlaps above1mm, all torso/arm
joint margins pass; pre-existing left-foot joint-limit finding remains.
All eight dense floor/seam/hash checks pass. Actual 64-start physics reset check:
reset minimum+0.073cm, first tick-0.297cm, zero failures on ticks1/3 (zero commands;
not a policy-quality test). Viewer regenerated with final head correction.
Old trainer20-07-23 gracefully finished; latest2652_final /173,867,008samples is
preserved locally and persistent (SHA7a060729474b6716ee3faa18def7eb12eb9a9eec8353c28f662f811248198a42).
Run `20261031_221306_uefn_slowloco_unperturbed_2048` is running on retained
RTX4000 Ada pod5xs589fdlcb7nr at$0.20/h,2048worlds, until stopped. Resumed2652_final
with both optimizers and normalizer restored; source/settings changes limited to
all8 corrected motion PKLs and prepared manifest. Corrected crawl SHA11acfe044497d98bab3312e94fbbf5b8a0490df395a79a391f529b919adc8c9f.
Source ZIP002b130e1c943536c8ef481edb9c4a01b70f020a09e158b705bafa69f16ae622
verified locally, remote and persistent. Disposable actual physics/PPO preflight
passed with160inputs, exact one-hot/limb flags and disabled torque0.
Live model actor/critic[1024,160]; replay all8 motions with WRAP and correct limp
flags; observed iterations2653 ->2663 ->2673 (175,243,264samples). First new
checkpoint2653 independently read back from persistent and SHA verified. New
bridge/dashboard running; TB8035 lists22-13-06 and earlier runs; replayer8021 up
and local replay2653 published. Both persistent backup and advancing-training
verification recorded in contact-cleanup-deploy-20261031/deployment-verified.json.
GPU never released/reallocated. Runtime remains until-stopped after verification.
Keep `crawl_upper_cycle.py --stage-only` LAST after the coupled leg correction.
Receipts/reports: contact-cleanup-20261031/crawl-upper-cycle.json and
contact-cleanup-deploy-20261031/{head-repair-hold,resume-checkpoint}.json.

**October31 crawl knee continuity repair — REVIEW candidates only.**
The foot-only repair left the per-frame solver's knee/pole flips in place. Measured
right/left shin peaks were2072.9/2250.5deg/s and knee speed9.60/9.96m/s. Replaced
that leg trajectory with `crawl_cycle_ik.py`: both legs solved jointly over the
entire cycle, eight periodic cubic control points per leg for footXY/bend pole,
reference bend directions and HARD original world foot rotations. Exact capsule
floor and inter-leg clearance, foot-box separation and temporal regression checks.
New moving-crawl shin peaks125.87/141.15deg/s; thighs223.70/161.98deg/s (reference
224.17/163.39), knee speeds~1.93/1.55m/s, foot rotations unchanged. FootXY adjustment
at most~2.3cm; upper body/root keys bitwise unchanged. Crawl idle also rebuilt on a
continuous collision-free branch. No detected self-overlap over0.1cm in either
crawl candidate. Existing arm/left-ankle joint-limit findings remain in reports.
All8 dense floor/seam/source-hash checks pass; crawl min1.443mm, idle1.500mm,
crawl seam1.93cm.64-phase local reset check rerun: reset min+0.073cm, firsttick
min-0.223cm, zero first/thirdtick failures (zero commands, not policy evaluation).
`before-knee-continuity-fix` preserves input candidates; `crawl-cycle-ik.json` and
`crawl_idle-cycle-ik.json` contain before/after/reference temporal metrics.
Viewer rebuilt, loaded at former snap frames4.7/26.5; Space/playback verified.
This whole-cycle pass SUPERSEDES earlier independent/cyclic/polish/foot-only
passes as the FINAL crawl step; do not rerun those over the staged crawls.
Reproduce: `crawl_cycle_ik.py --stage`, `validate_slow_contacts.py`,
`check_contact_resets.py`, `contact_review.py`. Live PKLs/source hashes unchanged;
no trainer/pod/limits/settings changes or GPU stop/release in this turn.

**October31 crawl foot rotation snaps corrected in REVIEW candidates only.**
User identified violent foot snaps introduced by contact cleanup. Confirmed moving
crawl peaks1309/1837deg/s vs reference~64/88deg/s; the per-frame floor solver had
used ankle rotation as a free variable. New preserve_crawl_foot_rotations.py makes
both world foot orientations hard reference targets and solves hip/knee placement
for clearance, with ankle counterrotation. Fixed peaks64.546/88.615deg/s exactly
match reference resampled at120fps; crawl_idle also matches its reference. Keyframe
orientation error <5e-14deg. All8 dense floor/seam checks rerun successfully; crawl
minimum clearance0.5mm. Backup before-foot-rotation-fix retains previous candidates.
Viewer data rebuilt/reloaded, playing corrected crawl. Existing joint-limit and
self-overlap findings remain reported separately; no live package/trainer/pod edit.
This orientation-preservation pass must remain LAST in the candidate pipeline;
rerunning older free-rotation IK/polish afterward would reintroduce the defect.

**October31 contact-viewer playback freeze fixed.**
First RAF timestamp could precede performance.now() recorded by the Play handler,
producing a negative time/frame index and aborting draw. Clock now initializes
from the first RAF callback, elapsed time and sample indices are nonnegative,
and looping uses positive modulo. Clip changes/scrubbing reset the clock. Space
is captured once (no key-repeat toggling); button and Space verified in browser,
including pause/resume with button focus and last-frame wrap to frame0.6.
Source contact_viewer and served contact-cleanup-20261031 assets synchronized;
view.js?v=playback2 invalidates the old script cache. No motion/training changes.

**October31 motion-aware contact cleanup READY FOR REVIEW; NOT DEPLOYED.**
User requested intelligent support cleanup and before/after for all eight motions.
Viewer: http://127.0.0.1:8863/Saved/MimicKitSlowLoco/contact-cleanup-20261031/.
Exact opaque PHAT geometry, synchronized cameras/time, contact heights, eight-motion
selector/table, Space play/pause and looping; paused view is event-driven.
Crawl idle palms corrected from ~4cm floating to1.5mm clearance; knees/toes also
cleared. A modest spine inclination makes palm reach feasible without a wide-knee
pose. Moving crawl keeps alternating hand lifts; 120fps corrected keys preserve
its1.8s duration, and cyclic knee solve avoids a new loop discontinuity. Limps
retain passive-leg roles, active stance/swing clearance and unchanged upper body.
Supine motions use back/pelvis, arm and foot supports as appropriate; agonising
hands remain over abdomen. Sitting keeps user torso lean/crossed-leg arrangement,
with2.27cm pelvis lift, feet grounded and hands following the same leg contacts.
Small coupled-leg polish avoids increasing leg overlap after independent IK.
All8 full cycles pass exact FK floor checks at32subsamples/key interval; minimum
clearance0.5mm. Sources/live PKLs unchanged, originals saved under before/.
64 local physics resets (8 phases/motion): lowest +0.073cm vs original -9.548cm;
firsttick min -0.162cm, no first/thirdtick terminations with zero velocity commands.
This is NOT a learned-policy survival comparison or a guarantee of full physical
feasibility: authored self-overlaps and joint-limit violations remain documented;
original limpL loop seam (~10.61cm/~25.9deg) also remains. No asset limit changes.
Validated candidate hashes match physics input receipts. Run20-07-23 remains on
pod5xs589fdlcb7nr; last verified2296/150,536,192samples, alive/no failure/backup error.
No pod/trainer/source/settings switch or GPU release in this turn. Candidate PKLs,
report.json, validation.json, physics-reset-check-before/after.json and before/ are
in Saved/MimicKitSlowLoco/contact-cleanup-20261031. Repro helpers: clean_slow_contacts,
close_crawl_contact_cycle, polish_contact_overlaps, validate_slow_contacts,
check_contact_resets, contact_review in Labs/RoboticMotionAE. Base cleaner alone
is not the final accepted candidate: cyclic solve and coupled polish are required.

**October31 all-motion foot-floor audit: source penetration confirmed, NOT fixed yet.**
User's limpL1876 replay initializes supporting right foot -5.044cm, disabled left
foot -1.411cm. Supporting foot stays about -5cm across ticks0..3; its collider-target
error rises0->2.98->18.07->36.83cm, causing27cm reset at tick3. Disabled left foot
error only1.30cm and remains exempt. Reference and actual tick0 FK match, so this
is baked into target data rather than introduced by reset placement. Do not claim
foot cleaning made these targets floor feasible. RetargetFootLift.lift_feet only
removes additional reduction penetration: max(0,min(original_bottom,0)-before).
It deliberately preserves original source penetration. Native limpL conversion
reports41 corrections, max.206cm, while actual feet still penetrate5.17cm.
Across actual8training PKLs: agonising worst2.65cm, agonising_idle.593cm,
crawl4.07cm, crawl_idle3.78cm, limpL5.17cm, limpR5.17cm, lying none,
sitting .091cm (under1mm, user-approved pose intact). Many other joint-limit
violations also remain; fixing floor alone is not proof of full physical feasibility.
Needs absolute collider-floor cleanup of references, interpolated phases and
reset states, minimal leg-only IK, no whole-body pose replacement. Must verify
same-policy/same-init behavior before claiming this explains all early resets.
No source/package/pod/trainer changes in this audit-only turn. Evidence:
Saved/MimicKitSlowLoco/floor-audit-20261031/source-audit.json and limpL-replay.json.

**October31 hip limits corrected; RUNNING and verified:**
Run20261031_200723_uefn_slowloco_unperturbed_2048 on retained RTX4000Ada
pod5xs589fdlcb7nr ($0.20/h),2048worlds. Latest1875_final restored with optimizer/
normalizer; verified1876->1886,123,666,432samples, no failure/backup errors.
New checkpoint1876 independently SHA readback verified; until-stopped restored.
Training-only right hip twist +/-117.88deg, left swing1 101.89deg (5% pose margin);
all other bodies/axes retained. Eight target PKLs byte-identical, saved pose intact.
Existing floor-aware projection guard enabled. Unreal assets not edited; carry
these ranges into Unreal before deploying this policy there. Editor server14164
now serves the same expanded ranges (reload page to refresh cached metadata).
Actual first live sitting replay: tick1 foot bottoms +.026cm/right,-.011cm/left,
maximum target error.619cm; no first-tick reset. Lasted15ticks, then left-hand
error28.98cm caused ordinary27cm target reset. Both feet remained at floor level.
Thus floor plunge is fixed; policy still needs to learn the corrected pose.
First10-update mean8.18s; no speedup claim. TB8035 contains20-07-23 with earlier
runs;8-row replay synced/replayer8021. Source/first-tick/PPO/live evidence and
checkpoint receipts in Saved/MimicKitSlowLoco/hip-limits-20261031.

**October31 corrected hip-limit run launched, verification underway:**
20261031_200723_uefn_slowloco_unperturbed_2048, same pod5xs589fdlcb7nr,
trainer2176/guard2177. Latest1875_final preserved locally/persistent, SHA
9c2a01b6ad29f1d49a7a65b532e3e37bbb073f24b545d2140c68d9c670ecf371.
Restored122,945,536samples, actor/critic optimizer and normalizer; first1876
123,011,072samples. Source8ec4b97c254f50e4340ebadeefda13b1a07403f0abb1567dfd45ee4d6a684efd
backed up/readback verified.64-world first-tick test: all8sitting worlds survive,
max zero-command target error.345cm, feet within.084cm of floor;30ticks zero-command
survive. Motors-disabled firsttick also passes; later passive fall is expected.
Disposable PPO update finite, solver validated, one-hot/flags/reset checks pass.
Bridge25828/dashboard56668. Need two advancing statuses + new backup readback +
actual sitting replay before deploy_slow_policy.verify releases1200s setup deadline.
Editor server14164 reloads corrected hip ranges; saved pose unchanged.

**October31 hip-range correction authorized, preparing continuation:** User
explicitly asked to give legs sufficient limits and resume. Saved pose unchanged;
training right hip twist38.78->117.88deg, left hip swing1 80->101.89deg,5% pose
margin and coupled-ellipse fit. Other axes/bodies unchanged. Enable existing
floor-aware split-projection guard; config migration scoped to slow_loco_task.
Local64-world first-tick and PPO preflight underway; old run still running.
Deploy helper Labs/RoboticMotionAE/deploy_hip_limits.py preserves latest FINAL
checkpoint locally/persistent, switches trainer on same pod without releasing GPU.
Training limits are an isolated override; Unreal PHAT asset not edited. Future
Unreal deployment must apply these matching ranges. Receipts hip-limits-20261031.

**October31 hip-twist wording clarified:** Identify legs by pose, not screen side.
The raised-knee leg is internally left_thigh: saved twist6.89deg, knee height40.3cm.
The folded-flat leg is internally right_thigh: saved twist-112.27deg, knee height7.3cm.
Its twist axis is aligned with hip-to-knee within0.000005deg, so this is longitudinal
hip roll relative to the parent constraint frame, not an arbitrary transverse axis
and not visible torsion along a rigid capsule. Original sitting already had
-102.39deg on that folded-flat leg; arm-only draft identical. User editing did not
originate this large value. Raised-knee leg has a swing-limit issue, not112deg twist.
No live changes; pending choice about pose/limits remains unresolved.

**October31 sitting first-tick failure diagnosed, live run unchanged:** User
reported sitting reset after1tick. Replay1537 confirms right foot (character side)
lowest collider -26.91cm and collider-target error29.219cm >27cm, triggeringFAIL.
Saved pose starts with right foot -0.09cm, left foot0cm, pelvis -2.12cm; root/reference
FK matches at tick0. Exact isolated64-world ablations reproduce with zero commands
and with all motors disabled (-27.02cm,29.31cm error). Disabling split joint-limit
position projection removes the plunge; enabling existing FloorProjectionGuard
also removes it while retaining contact/limit solver (first-tick foot -.08cm,
.01cm target error; no reset through3ticks). Current slow-loco engine has no
transfer_floor_aware_projection flag, unlike later normal-loco profiles.
Separate feasibility issue: chosen right-hip twist -112.27deg vs +/-38.78deg;
left hip and torso also exceed PHAT bounds. Floor guard alone does not make target
joint-limit feasible. Asked user whether preserve pose and expand necessary
physical limits or keep limits and adjust editor pose. Do not silently change
saved pose/PHAT/training. GPU and trainer retained while awaiting this choice.
Evidence: Labs/RoboticMotionAE/diagnose_saved_sitting.py and
Saved/MimicKitSlowLoco/user-pose-20261031/first-tick-diagnosis.json/log.
Previous finite preflight did not establish first-tick target stability; corrected
claim here. Proposed guard is only locally tested, NOT deployed yet.

**October31 saved sitting pose APPLIED, continuation verified:** Run
20261031_185810_uefn_slowloco_unperturbed_2048 on retained pod5xs589fdlcb7nr,
trainer1831/exit guard1832. No GPU stop or allocation. Resumed safe1436_final
(94,175,232samples), actor/critic optimizers and normalizers restored. Verified
1437 ->1447 (94,896,128samples), no failures or backup errors. Checkpoint1437
SHA ad554e21dfcfab3ac84a726fef761fc13daa97f2cfd8d149c0fc3e81aef2efc3
independently readback verified in persistent storage; until-stopped restored.
User's17:53:22UTC saved40-coordinate sitting pose repeated exactly over50frames,
WRAP/30fps. All seven other motions byte-identical to original before/motions.
No re-optimization/automatic pose edits: saved floor/overlap/joint-limit findings
are retained in application.json; finite actual64-world physics/PPO test passed.
Source SHA b6ebbb3d4392158624428d0e0d3b998be23d6ad60595e3ab55e6e647202cb192,
persistently verified. Bridge6376/dashboard43064;8-row replay synced, TB8035
lists18-58-10 alongside previous runs; replayer8021 available. Details/receipts:
Saved/MimicKitSlowLoco/user-pose-20261031. Rejected17-59-34 trainer ended normally
and its exit guard was removed only for the handover; do not resume those targets.

**October31 user-approved sitting pose deployment in progress:** User saved the
chosen pose at17:53:22UTC and explicitly requested updating training now.
Apply exact saved40 coordinates as a static50-frame WRAP sitting target; restore
all seven other motions byte-for-byte from before/motions. Resume preserved
1436_final before rejected full-body targets, on the same allocated4000Ada pod.
Receipt Saved/MimicKitSlowLoco/user-pose-20261031/application.json.
Pelvis editor rotation now compensates both legs and preserves foot transforms;
108rotation cases,61drag samples and6unreachable cases pass. Current user save
supersedes earlier unchanged verification save; do not reset or re-optimize it.

**October31 manual sitting pose editor ready:** User accepts the arm-only draft
appearance, wants more forward torso lean, and now requests direct manual pose
editing before the training update. This supersedes the pending question about
which hand-contact alternative to choose. Editor: http://127.0.0.1:8871/.
Local server31456, Labs/RoboticMotionAE/pose_editor_server.py (loopback only).
Starts from arm-only sitting frame20; click/select any body, rotate with gizmo,
move hands/feet with exact two-bone IK, elbows/knees control bend direction.
Torso forward/back2deg buttons optionally keep hands planted. Undo/redo/reset,
local draft restoration, PHAT checks and optional limits, saved pose + PNG.
Edits remain local: no automatic training/package writes. Save path
Saved/MimicKitSlowLoco/pose-editor/current.json; versioned saves retained.
Current saved file is the unchanged starting pose saved during verification,
NOT a user-authored final choice. Wait for user's edited pose / go before updating.
FK agrees with actual model within2.3e-16m; four-chain IK and6deg torso lean
with pinned hands pass, legs exact. UI gizmo drag/lean/undo/save readback pass.
The misleading Matplotlib renderer is retired for pose/overlap decisions; old
review URL redirects to an opaque WebGL view. The full-body trial still runs
per explicit user instruction to retain training/GPU during preparation:
17-59-34 on5xs589fdlcb7nr, verified1737 /113,901,568samples, no failure.
No provider/trainer stop, allocation, model change or training update this turn.
When applying the chosen pose, restore seven other motions from before/motions,
exclude rejected full-body targets, and use the preserved pre-replacement1436_final
checkpoint unless user explicitly chooses otherwise. Keep the GPU allocated.

**October31 retarget correction in progress:** The full-body target replacement was
rejected by the user because it changed the authored pose. It was already deployed
as run `20261031_175934_uefn_slowloco_unperturbed_2048`, trainer1513/guard1514,
on retained pod5xs589fdlcb7nr at$0.20/h. User explicitly requires keeping this GPU
and training running while preparing the arm-only correction. Do not stop or
allocate pods. Restore original targets except arm IK for sitting: preserve root,
trunk/head and both legs exactly; map hands to source-relative leg contact points.
Safe pre-replacement checkpoint1436_final from17-19-41 is preserved locally and
persistent (SHA e0a48a00df0be0a18b4e53a5fb4795c25eebdd6fcff0e8f1908cc6176c635e24).
The old retarget-repair/accepted.json is explicitly rejected, not user-approved.
Do not automatically reuse its full-body candidates. Arm-only work is isolated in
Saved/MimicKitSlowLoco/arm-ik-20261031; no live changes made yet for that correction.

## Current continuation: all eight animations loop

User requested locomotion-style looping for every native motion. All eight
training PKLs now use stock WRAP (1), with original frame arrays/fps unchanged.
The source Cutter dataset and AE data remain unchanged. MotionLib repeats phase
and accumulates horizontal cycle displacement; no clip-end reset.10s episode
timeout and27cm enabled-target checks remain, including disabled-foot exemptions.
64-world test verifies every target at26/28cm, no end-of-clip reset across multiple
cycles, cycle reference/velocity parity and retained timeout. Report loop-termination-test.json.
Run20261031_171941_uefn_slowloco_unperturbed_2048,trainer1066/exit guard1067,
same2048world RTX4000Ada pod/rate. Resumed latest1197_final,28,668,284bytes,
SHAb45b90c1f412025bfefe288f6b3f291df8d299cddca2624290eb1b92b377f7a1,
downloaded/hash/CRC verified. Source5413cb0aa8befb45efc8784f580b03f98837492ce6deba1c97b96fb894b5b5b0
persistently readback verified. Bridge55212/dashboard8040. Remote eight modes verified.
Live continuation verified at1198/78,577,664samples, optimizers/normalizers
restored from78,512,128samples. New checkpoint1198 (30,164,030bytes), SHA
e9db29c4dc080906cf4e755d81d2dea93481893775aa304f8673998fdeaf2f4f,
independently readback verified. Until-stopped control restored after checks.
Actual replay has all8WRAP modes, no clip-end flag2; crawl_idle,agonising,
agonising_idle,lying reach10s timeout over repeated cycles. Other rows can still
fail27cm checks. Disabled-foot exemption retained. TB17-19-41 and replay verified;
receipt loop-replay-verification.json. No learning-improvement claim.
Earlier continuation and initial launch details below are historical.

## Previous continuation: disabled-foot termination exemption

Run `20261031_143146_uefn_slowloco_unperturbed_2048`, same pod/rate2048worlds,
trainer816/exit guard817, resumed latest checkpoint278_final (18,284,544samples).
SHA498468a9da7d24e1ff96859a0255edc2ebc8672445e4a4f0094b42c6fc702273,
28,504,183bytes, preserved locally and verified persistent. Actor/critic optimizer
and normalization restored. Only termination changes: limpL ignores left-foot
target deviation; limpR ignores right-foot deviation. All other target points,
clip-end/timeouts, limb motors, observations and reward terms unchanged.
SlowLocoEnv owns the exemption; original OmniWalkEnv remains unchanged.
Actual64-world test covers each point at26/28cm across all8motions, preserves
head failure alongside exempt feet, clip-end and timeout. Test report:
Saved/MimicKitSlowLoco/disabled-foot-termination-test.json.
New source SHA6294179fa20cb03a6e3fb176543531175504baeb18c15659ff22d6bdbee76f84,
persistently readback verified. First new checkpoint279 and8-motion replay
confirm the exemption metadata. Bridge6556/dashboard47364.
Independent persistent readback of checkpoint279 passed; resumed samples18,350,080.
Until-stopped deadline restored after verification; TB14-31-46 and local8-row
replay verified. Training advancement receipt: disabled-foot-training-after.json.
Prior launch history follows; do not treat prior trainer/observer IDs as current.

User approved eight native targets only (LAFAN stays AE-only), RTX4000Ada up to
$0.28/hour until stopped. After earlier capacity failures, the heartbeat allocated
Community RTX4000Ada pod `5xs589fdlcb7nr` at $0.20/hour, October31 12:43UTC.
Run `20261031_134805_uefn_slowloco_unperturbed_2048`, trainer435/exit guard436,
started fresh. Verified update0->10 and65,536->720,896samples;160-input actor and
critic, zero prior samples/offset, finite8-motion replay with correct limp flags.
Checkpoint0 SHA25692f4006201aab6e49dbed61d7ea4e4c44ea9c2af94b6e96945d23755bb855b97,
28,320,638bytes, independently verified in persistent storage. Initial recent
mean8.15s/update (~8,041transitions/s), no numerical or backup failures.
Setup deadline released to until-stopped after verification. Local guard3620,
remote guard148 and trainer exit guard436 retained. Runtime cache restored19.24s.
Deployment helper explicitly detaches/reconciles guard subprocess; fixed initial
shell background-list SSH hang. Source package/settings were not changed.
Bridge50092/dashboard23340, TB supervisor56448/replayer13956. Both services
restored and current-run data verified. TB runFilter=13-48-05, port8035; replay8021.
Receipts live-verification.json, launch-contract-verification.json,
telemetry-verification.json, local-servers.json under Saved/MimicKitSlowLoco.
Heartbeat `launch-slow-loco-on-rtx-4000-ada` deleted after verified launch.
Old locomotion pods remain stopped. Do not repeat allocation/setup/launch.

## Prepared contract

Fresh actor/critic,2048worlds,256 per clip: crawl, crawl_idle, agonising,
agonising_idle, limpL, limpR, lying, sitting, in exactly that one-hot order.
160 observations:146physical +8one-hot +4limb-enabled (right arm,left arm,right
leg,left leg) +2circular phase. limpL disables left leg; limpR disables right.
All other limbs enabled. Hip/knee/ankle7DOFs have zero motor force bounds, in
the actual coupled solver and residual checks. This is passive, not a zero-speed
servo. Mass, collisions, joint limits and full physical observations remain.
World assignments stay fixed through resets, so limb flags/motor masks agree.

Unperturbed random reference-frame starts. Policy PKL frame arrays/fps match the
eight native robotic exports; only loop_mode changed toWRAP. No seam blending.
Clips repeat with standard horizontal cycle displacement;10s episode cap. Same original
crawl27cm head/hand/enabled-foot collider-target failure, four calibrated world-body
MSEs plus old flat-COM band term, exp(-sum)reward and auxiliary phase supervision.
No AE/inference, no new jiggle losses, no limb tracking masks or failure penalties.
Original crawl PPO settings:gamma.99,lambda.95,noise.05,SGD1e-4 actor/critic,
1024/1024/512 layers,32steps per update. Both networks see160 inputs.

Current normal-locomotion source archive was copied into an isolated package,
with the original crawl policy class for ordinary action noise and phase training.
Retained optimized physics, actual PHAT assets and backup/error guards. Restored
the previously tested crawl contact-capacity fix (all normal rows retained,
no change in friction/tolerances). New per-world motor mask multiplies bounds
in scalar/block/coupled solver and residuals; ordinary caps are unchanged.

## Evidence and launch

State/package: Saved/MimicKitSlowLoco. Source archive SHA256:
80c50218958386685cbdfda98efdb983e8d3be717685b9aeb9eb21b8005391b0.
Persistent readback verified at key
mimickit/pipeline_20261014/slowloco/source_80c502189583.zip.
source-inventory.json is authoritative for all exact package bytes, including
recorder changes (one replay per clip, limb metadata) and backup retention.
Initial checkpoint plus latest three verified backups retained, scoped only
to this new run; pruning happens after successful independent readback.

64world local CUDA preflight passed twice after fixes.90ticks of alternating
forceful commands: disabled torque max0 on final test (previous test7.5e-21Nm),
enabled peak200Nm. Exact one-hot/limb flags and subset/full reset checks;
finite physics, one disposable PPO update, finite parameters, phase head loss;
all8deterministic replay clips captured and local replay conversion passed.
Reports preflight.json, preflight-replay.log, replay.npz/replay.json.
This preflight is wiring verification; remote2048-world startup is verified above.

Use Saved/Robotics/env/Scripts/python.exe with
Labs/RoboticMotionAE/deploy_slow_policy.py:
1. allocate — reconcile pod.json/provider identity before any retry; never duplicate.
2. setup —1200s local setup watchdog; remote guard before runtime restore.
3. status —inspect runtime-cache-restored.json and setup errors.
4. launch —fresh2048; verified source inventory; trainer exit billing guard.
5. observe —isolated bridge/dashboard into existing all-history TB and replayer.
6. verify —requires fresh advancing status>=10updates, trainer/exit guard alive,
   no failures, independent persistent checkpoint hash; only then remove setup
   deadline and retain until-stopped authorization. Check two advancing statuses,
   actual remote observation/model/replay metadata and all8 motion labels as well.

No old checkpoint load: new motion-conditioning architecture requires fresh policy.
If setup/launch fails, use the owned pod's billing_stop helper and confirm EXITED;
do not leave an idle paid GPU. Verified running trainer retains its exit billing guard.
Source builders/preflight are beside this document. Dataset/AE remain separate
under Saved/RoboticMotionAE/20261031_slowloco and the user's Cutter directory.

## November 6 — desktop bridge launcher

Created `C:/Users/singerie/Desktop/Revive Training Bridges.lnk`, calling `Labs/MimicKitTraining/revive_bridges.py`. Double-click starts missing local bridge/dashboard, TensorBoard8035 and replayer8021, waits for HTTP readiness, then opens both pages in the default browser. Uses current active_run.json, existing singleton locks and incremental network settings. Healthy services are retained; no cloud trainer, checkpoint, provider or billing mutations. Numerical worker pools limited to1. Repeat-click launcher lock prevents concurrent launchers; errors remain visible and log to Saved/MimicKitSlowLoco/desktop-revive-error.log. Two --no-open checks passed against current services, started={} on both (no duplicates or restart). Last receipt desktop-bridges-last.json.
