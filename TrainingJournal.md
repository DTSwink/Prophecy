# Standalone training journal

**December 8 Shared240 overnight campaign ARCHIVED TO RUNPOD S3, pod terminated, and `MiniLab-blendft` upgraded with per-policy `Legacy / Old ft / New ft` UI.** Both live runs (Get-Up V6 `20261208_023120_getup240_v6_nostartstuck_1024`, Loco V8 `20261208_052720_loco240_v8_cooldown_polish_2048`) stopped cleanly at 09:30 CET; all **312 intermediate + final checkpoints (`13.74 GB`)** across all 14 Dec 7–8 runs (Get-Up V1–V6 up to `checkpoint_0183410.zip` SHA `16ca7858cf4e...`, Loco V1–V8 up to `checkpoint_0357106.zip` SHA `82afd1cc65f2...`) verified present and stream-SHA256-checked on RunPod persistent S3 (`aj7d2jzwuq`, prefix `mimickit/pipeline_20261014/runs/20261207_*` & `20261208_*`). Terminated RTX 3090 pod `rgzufna70912kj` (`Active pods: 0`) and stopped both local telemetry bridges + idle guard. Exported a space-conscious 14-checkpoint sparse `newft` ladder (`7` Get-Up: `175760, 177041, 178009, 180010, 181510, 182910, 183410`; `7` Loco: `343874, 345954, 349999, 353605, 355006, 356606, 357106`; `7.01 MB` each, finite-weight verified, all temp `.zip` files deleted; `C:` free `11.54 GB`) into `C:\Users\singerie\source\MiniLab-blendft` (HTTP `8965`), replacing the global legacy/finetune switch with per-policy `Legacy | Old ft | New ft` segmented selectors + per-source checkpoint pickers for `Get Up`, `Loco · perturbed`, and `Loco · calm + unstable` (plus `All new ft`, `Best old ft`, and `All legacy` quick buttons; `node --check` exit `0`, HTTP `200` on all 14 `.bin` endpoints).

**December 8 Loco V8 fine-convergence LR cooldown LIVE AND VERIFIED (Get-Up V6 uninterrupted at 180340, 98.9% `perturbed` / 90.1% overall deterministic success, 0.00 median freeze, 1.16s p90).** Overnight 05:20 CET audit confirmed Get-Up V6 is climbing cleanly (`getup_freeze_failures` down `-49%` to `364`, `loss/freeze_stall_excess` down to `0.00325`, `Test_Return +43.10`, `perturbed` `93/94 = 98.9%` with `0.87s` med / `1.16s` p90, `foot_above 0.30%`, `pelvis_up 0.48%`, `vz_max 2.23 m/s`), while Loco V7 (`350000 -> 353605_final`, SHA `c68e1c9f52ce...`) hit new records (`Test_Return -0.422` peak, `Train_Return -9.34`, `loco_vel_cap_failures -35%` to `704`, `loco_idle_stomp_failures -32%` to `785` under `7.5cm/1.0m/s` caps) before Adaptive KL bumped `Actor_LR` up to `9.47e-6` (`KL=0.034`), causing non-idle `loco_failures` to drift up `1,360 (39.2%) -> 1,547 (42.6%)` alongside 2/10 `r00` ballistic-lift kills at `dt_kick=4` (`maxDown=0.09 m/s`).
- **Loco V8 (`20261208_052720_loco240_v8_cooldown_polish_2048`, PID `222897`, 2048 worlds)**: Cleanly resumed V7 `checkpoint_0353605_final.zip` (while Get-Up V6 stayed live uninterrupted) with `--actor-lr 3.0e-6`, source S3 `mimickit/shared240_20261208/loco_v8_6a9dc0838ff7.zip`. Surgical polish: (1) fine-convergence LR cooldown in `kl_guard.py` (`init 3.0e-6`, Adaptive KL band `[0.010, 0.022]`, `max_lr 4.5e-6`, `grad_clip 0.7`) to eliminate late-stage bounce and lock in positive `Test_Return`; (2) `loco_hard_idle_stomp_termination.kick_exempt_ticks: 4 -> 5` (`0.17 s`, eliminating pure ballistic `dt=4` lift kills while retaining strict `7.5cm/1.0m/s` recovery and `3.0cm/0.45m/s` settled caps + 6-tick `r14` kick settling). Full 2048-world GPU preflight passed (`1.05 GB` VRAM, crisp `Policy_Kl=0.008-0.011`, `clip_frac=0.09`, `0` rejected steps). Live verified at iter `353,626` (`~16,999/s`, S3 `checkpoint_0353606.zip`, HTTP `8021` 20-row replay bit-for-bit verified); auto-cleaned all 4 temporary local V8 staging zips (and cleaned 37 earlier Dec 7-8 staging zips = `954.6 MB` freed after S3 HEAD verification). Helper `Labs/MimicKitTraining/upgrade_loco_v8_20261208.py`.
- **Guards & Hygiene**: Updated `active-pair.json` (`222897` + `215094`), released both temporary leases (`pod_idle_guard` + `pair_guard` active), killed old TensorBoard before launching refreshed `8042` (`Getups240_V6/V5/V1`, `Locomotion240_V8/V7/V6/V1`), verified exact 5 local Python services and HTTP `200` on `8021` and `8042`.

**December 8 Get-Up V6 surgical start-stuck elimination LIVE AND VERIFIED (Loco V7 uninterrupted at 351080, 21.9k/s, Test_Return -3.91, vel_cap -25%, peak EE med 4.58 m/s).** User caught a brief getting-stuck-at-the-start pattern in Get-Up V5 (`step 177842 r15`, `getUp_back_quick_robotic | perturbed+ · 38 ticks`, Frame `14/38 = 0.47 s`). Exact tick-by-tick trace proved V5's policy learned to surf just under the `5.50` ceiling (`acc` peaked at `4.16` on `177842 r15`, up to `5.37` on `177742 r13` and `5.30` on `177842 r02`), draining on brief `raw=0.18-0.20` wobbles before rising cleanly in `0.43 s`. Calibration across all `155` V5 OK rollouts proved exact razor separation at `min_raw=0.18, decay=0.25, hard_thresh=3.20`: **`0/99` (`0.0%`)** false positives on fast `<= 1.0 s` get-ups, catches `18/56` (`32.1%`) of slow `> 1.0 s` start-stuck rows (`11.6%` overall), and catches `177842 r15` right at frame `15` (`0.50 s`).
- **Get-Up V6 (`20261208_023120_getup240_v6_nostartstuck_1024`, PID `215094`, 1024 worlds)**: Cleanly stopped V5 (`checkpoint_0178009_final.zip`, SHA `de2e9457df2a...`, where `getup_freeze_failures` and `loss/freeze_stall_excess` had already dropped `-24%`) while Loco V7 stayed live uninterrupted; resumed warm with `--actor-lr 4.5e-6`, source S3 `mimickit/shared240_20261208/getup_v6_c99af89fbb48.zip`. Single surgical curriculum change: `getup_freeze_stall` hard `-100` (`reason 16`) tightened `hard_thresh: 5.50 -> 3.20`, `hard_min_raw: 0.25 -> 0.18`, `hard_decay: 0.50 -> 0.25` (all other V5 urgency, swift limits `42/50/66`, `0.0 m` foot-above, `2.29372 m/s` pelvis-up, Adaptive KL `[0.020, 0.050]` unchanged). Full 1024-world preflight passed (`0.54 GB` VRAM, mean return jumped `+4.34` on the first discarded update). Live verified at iter `178,020` (`~6,839/s`, S3 `checkpoint_0178010.zip`, HTTP `8021` 20-row replay bit-for-bit verified). Helper `Labs/MimicKitTraining/upgrade_getup_v6_20261208.py`.
- **Guards & Hygiene**: Updated `active-pair.json` (`211679` + `215094`), released both temporary leases (`pod_idle_guard` + `pair_guard` active), killed old TensorBoard before launching refreshed `8042` (`Getups240_V6/V5/V4/V1`, `Locomotion240_V7/V6/V5/V1`), verified exact 5 local Python services and HTTP `200` on `8021` and `8042`.

**December 8 Get-Up V5 (HARD `-100` proactive anti-freeze `reason 16` + restored urgency) AND Loco V7 (clean external-kick rebound + `7.5 cm / 1.0 m/s` idle stomp polish) BOTH LIVE AND VERIFIED.** Overnight 01:05 CET empirical audit exposed one exact ceiling on each trainer: (a) Get-Up V4 (`175761 -> 177041_final`, SHA `3015b42a07f5...`, `93.5%` early replay success, `0.29%` foot-above, `0.45%` pelvis-up) flatlined at `12.1%` training failure and slowed `0.82s -> 0.93s` because cutting `running_cost_cap: 0.99 -> 0.69` made floor ticks 23% cheaper than V1 while soft `-0.30/tick` freeze costs (`-3..-5` total) couldn't beat `-100` risk aversion (`176761 r09` froze `1.13 s`, `176861 r11` froze `1.40 s`); (b) Loco V6 (`345955 -> 349999_final`, SHA `dcd7abafe8d0...`, `loco_idle_stomp_failures` down `-69%` to `~800`, `Test_Return -40.42 -> -4.61`, perturbed peak EE speed `med 4.76 m/s`) plateaued at `~1,045` `loco_vel_cap_failures` because `47%` (`9/19`) of `r14` kills occurred at exact `k = 64/84/124/184` (`dt_kick = 4`), where `ArticulatedKicks`'s 5-body impulse spun low-inertia feet at `51-123 rad/s` and ankle contact rebound still ticked `16.4 rad/s > 16.0` even on calm `1.3 cm` / `stomp=0.0008` recoveries (`349355 r00`), whereas `8/8` recent `r15` stomp catches were 100% genuine stomps (`12-16 cm` lift or `1.22-2.04 m/s` slams).
- **Get-Up V5 (`20261208_011555_getup240_v5_hard_antifreeze_1024`, PID `210908`, 1024 worlds)**: Cleanly resumed V4 `checkpoint_0177041_final.zip` (while Loco stayed live) with `--actor-lr 4.5e-6`, source S3 `mimickit/shared240_20261208/getup_v5_25aac4d73ae5.zip`. Upgrades: (1) **HARD `-100` proactive anti-freeze termination (`reason 16`, `getup_freeze_failures` in TB `dashboard.py`, bit-for-bit verified in `replay.py`)**: per-world leaky freeze accumulator (`raw > 0.25` adds `raw`, active tick decays `-0.50`, hard FAIL `-100` at `acc >= 5.50`; empirically `0/199 = 0.0%` false positives on fast get-ups `<= 1.20 s`, catches user's V1 frozen `175614 r02` at `0.60 s` and every `1.1-1.4 s` floor freeze); (2) **Restored strong floor urgency**: `bounded_negative_cost(base, cap=0.84, scale=6.5) - 0.15 * raw_freeze` (`-0.52/tick` on floor, `36%` stronger urgency than V4 and stronger than V1 `-0.495/tick`, strictly `> -0.99/tick` zero suicide loophole); (3) retains `42/50/66` tick limits, `0.0 m` hard foot-above, `2.29372 m/s` hard pelvis-up (`soft 1.65 m/s`), Adaptive KL `[0.020, 0.050]`. Full 1024-world preflight passed (`0.54 GB` VRAM, leaky-integrator GPU trigger/decay/reset assertions green). Live verified at iter `177,162` (`~7,191/s`, S3 `checkpoint_0177142.zip`, HTTP `8021` 20-row replay bit-for-bit verified). Helper `Labs/MimicKitTraining/upgrade_getup_v5_20261208.py`.
- **Loco V7 (`20261208_012007_loco240_v7_cleanrebound_stomp75_2048`, PID `211679`, 2048 worlds)**: Cleanly resumed V6 `checkpoint_0349999_final.zip` (while Get-Up V5 stayed live) with `--actor-lr 7.5e-6`, source S3 `mimickit/shared240_20261208/loco_v7_6e7c79d4141d.zip`. Upgrades: (1) `loco_hard_velocity_termination.kick_exempt_ticks: 4 -> 6` (`0.20 s` external kick rebound settling) + idle foot angular cap ONLY (`right_foot`/`left_foot`) `16.0 -> 24.0 rad/s` (keeping all 11 major body angular caps at `16.0 rad/s` and all 5 EE linear speed caps strictly enforced); (2) sharpened `loco_hard_idle_stomp_termination` (`reason 15`, `kick_exempt=4` unchanged): recovery `9.0 -> 7.5 cm` lift / `1.20 -> 1.00 m/s` downward slam, settled `3.5 -> 3.0 cm` lift / `0.55 -> 0.45 m/s` downward & horizontal; (3) retains sqrt zero-sat direct costs, `0.5x` calm perturbed-idle noise, Adaptive KL `[0.022, 0.055]`. Full 2048-world preflight + CUDA `reference_done_graphs` audit passed (`1.05 GB` VRAM, idle foot 18 vs torso 18 + 7.5cm stomp + tick-65 kick-exempt GPU assertions green). Live verified at iter `350,030` (`~17,569/s`, S3 `checkpoint_0350000.zip`, HTTP `8021` 20-row replay bit-for-bit verified). Helper `Labs/MimicKitTraining/upgrade_loco_v7_20261208.py`.
- **Guards & Hygiene**: Updated `active-pair.json` (`211679` + `210908`), released BOTH temporary leases (`pod_idle_guard` + `pair_guard` active), killed old TensorBoard before launching refreshed `8042` (`Getups240_V5/V4/V3/V1`, `Locomotion240_V7/V6/V5/V4/V1`), confirmed exact 5 local Python services and HTTP `200` on `8021` and `8042`.

**December 7 Get-Up V4 un-saturated direct anti-freeze + calibrated swift timing LIVE AND VERIFIED (Loco V6 uninterrupted at 348485, Eval Return -7.51, idle stomp failures down -67% to 858).** Overnight 45-minute audit of Get-Up V3 (`175837 -> 176662_final`, archived to S3 SHA `cb2530d23530...`) caught a flat `22.1%` perturbed failure plateau (`Test_Return` stuck at `~32` vs V1 `54.7`, normal failure rising `0.24% -> 0.96%`, EE speed failures `4.5%`) caused by three root bottlenecks: (1) `low_head` cutoffs `30/36` ticks murdered `25%` of valid spinning `perturbed+` get-ups mid-rise (`tailVz = +1.35..+1.62 m/s`), confirmed against V1's 251 real successes (`perturbed` reaches `98.7%` by tick 40 / `100%` by tick 42; `perturbed+` reaches `88.5%` by tick 48 and `95.8%` standing by tick 66); (2) `getup_running_cost_scale = 3.0` completely saturated the reward on the floor (`pos_mse = 10.5 -> -0.770` vs `-0.820` frozen, leaving only `-0.05/tick` gradient for freezing); (3) V3's squared `(1 - activity)^2` over all 14 bodies (including jittery hands/feet) at `rel_ang_ref = 2.2` crushed frozen rows down to `raw = 0.01..0.03`.
- **Get-Up V4 (`20261207_233416_getup240_v4_proactive_direct_1024`, PID `206165`, 1024 worlds)**: Cleanly stopped V3 while Loco V6 stayed live uninterrupted; resumed cleanly from V1 final (`checkpoint_0175760_final.zip`, SHA `e1944f3a32af...`, `92.73%` perturbed / `99.76%` normal / `+54.66` return) with `--actor-lr 4.5e-6`. Source S3 `mimickit/shared240_20261207/getup_v4_8a30e4529efa.zip` (SHA `8a30e4529efa...`). Upgrades: (1) **Un-saturated direct anti-freeze channel** (`getup_freeze_stall_cost_v2` in `getup_freeze_stall.py`, weight `0.30`, `post_gate_direct_reward_cost_terms`): linear `(1 - activity)+` over ONLY the 10 major core/limb bodies (`torso, head, upper/lower arms, thighs, shins` — hands/feet excluded so jitter cannot cheat it) with `head_vz_ref=0.80, pelvis_vz_ref=0.55, rel_ang_ref=4.00`, subtracted directly outside `bounded_negative_cost(base, cap=0.69, scale=8.0)` so total per-tick reward stays strictly in `(-0.99, 0.0]` (zero suicide loophole, zero floor saturation, `-12.94` return penalty on user's V1 frozen `175614 r02` vs `-0.01` median on 43 snappy OK rollouts!); (2) **Physically calibrated swift cutoffs**: `low_head` `42` ticks (`1.40 s`) / `plus 50` ticks (`1.67 s`), `getup_ticks = 66` (`2.20 s`, `timeout_is_failure = true`); (3) **Smooth rise cushion**: `pelvis_upward_speed soft_limit: 1.65 m/s` (`weight 25.0`, hard cap `2.29372 m/s`), `foot_above_pelvis 0.0 m` hard / `-0.15 m` soft unchanged, Adaptive KL `[0.020, 0.050]` (`max 1.2e-5`, `grad_clip = 1.0`). Full 1024-world GPU preflight passed (`0.54 GB` VRAM, initial mean return `+49.0`, all 6 anti-freeze v2 GPU assertions including hands/feet-jitter proof green). Live verified at iter `175771` (`~6,925 transitions/s`, S3 readback `checkpoint_0175761.zip`, HTTP `8021` 20-row replay verified bit-for-bit to `1e-6` in updated `replay.py`).
- **Loco V6 (`20261207_204747_loco240_v6_hardstomp_cap_2048`, PID `198620`, uninterrupted)**: Verified live at iter `348485` (`~20,588 transitions/s`, S3 `checkpoint_0348455.zip`, `Test_Return` climbed to `-7.51`, `loco_idle_stomp_failures` down `-67%` to `858`, `Test_Episode_Length = 110.9`).
- **Guards & Hygiene**: Updated `active-pair.json` (`198620` + `206165`), released both temporary leases, killed old TensorBoard before starting refreshed `8042` (`Getups240_V4/V3/V1`, `Locomotion240_V6..V1`), verified exact 5 local Python services and HTTP 200 on `8021` and `8042`. Helper `Labs/MimicKitTraining/upgrade_getup_v4_20261207.py`.

**December 7 Get-Up V3 swift + proactive anti-freeze upgrade LIVE AND VERIFIED (Loco V6 uninterrupted at 347535, Eval Return -8.37, +32.1 pts since launch).** User caught a face-down stalled episode (`step 175614 r02`, frozen for 2.0 s until tick-60 kill) and noted the robot occasionally pauses passively waiting to tumble instead of getting up swiftly for a player. Audit of 180 perturbed get-up rollouts showed 93.9% success (median `0.93 s`, `p90 = 1.54 s`, `max = 2.53 s`), with sluggishness driven by generous `60/75`-tick low-head & `120`-tick max timeouts (gamma^60 made freezing cheaper than risking early fail), over-tight `1.50 m/s` upward soft braking, weak `scale = 10.0` per-tick urgency, and frozen `1.13e-6` LR.
- **Get-Up V3 (`20261207_222856_getup240_v3_proactive_antifreeze_1024`, PID `203317`, 1024 worlds)**: Cleanly stopped V1 (`checkpoint_0175760_final.zip`, SHA `e1944f3a32af...`) -> brief V2 (`checkpoint_0175836_final.zip`, SHA `53181689a9cc...`) -> V3 while Loco V6 stayed live uninterrupted; resumed with warm optimizer/normalizer and `--actor-lr 4.5e-6`. Source S3 `mimickit/shared240_20261207/getup_v3_ea45b217b301.zip` (SHA `ea45b217b301...`). Upgrades (retaining exact `0.0 m` hard foot-above-pelvis ban and `2.29372 m/s` hard pelvis upward launch cap): (1) **Proactive anti-freeze term `freeze_stall_excess`** (`getup_freeze_stall.py`, weight `25.0` inside bounded cost): active on perturbed/perturbed+ from tick 1 whenever `head_z < 85%` standing height; measures `activity = max(head_vz+/0.50, pelvis_vz+/0.35, mean(||omega_body - omega_pelvis||)/2.20)` and penalizes `(1 - activity)+^2` — catches BOTH freezing on the floor AND holding a rigid pose while passively tumbling; (2) **Anti-stall cutoff halved:** `getup_low_head_failure_tick: 60 -> 30` (`1.0 s`), `plus: 75 -> 36` (`1.2 s`); (3) **Hard max get-up time halved:** `getup_ticks: 120 -> 54` (`1.8 s`, `timeout_is_failure = true`); (4) **~2x stronger per-tick urgency:** `getup_running_cost_scale: 10.0 -> 3.0` (`cap = 0.99`, strictly `< 0.99/tick`, zero suicide loophole); (5) **Brisk rise allowance:** `pelvis_upward_speed soft_limit: 1.50 -> 1.85 m/s` (`weight 25 -> 20`); (6) **Adaptive KL LR `[0.020, 0.050]`** (`max 1.2e-5`, `grad_clip = 1.0`). Full 1024-world preflight passed (`0.54 GB` VRAM, all 5 anti-freeze GPU assertions green). Live verified at iter `175877` (`~7,162 transitions/s`, S3 readback `checkpoint_0175837.zip`, HTTP `8021` 20-row replay bit-for-bit verified including `freeze_stall_excess` in `replay.py` + HUD `mimickit_losses.js` + `dashboard.py`, `eval mean_ep_len = 25.8` = `0.86 s`, `Test_Return = +30.44`).
- **Loco V6 (`20261207_204747_loco240_v6_hardstomp_cap_2048`, PID `198620`, uninterrupted)**: Verified live at iter `347535` (`~17,275 transitions/s`, S3 `checkpoint_0347455.zip`, `Test_Return` climbed to `-8.37` from `-40.42`, `mean_ep_len = 109.6`).
- **Guards & Hygiene**: Updated `active-pair.json` (`198620` + `203317`), released both temporary leases, killed old TensorBoard before launching refreshed `8042` (`Getups240_V3/V1`, `Locomotion240_V6..V1`), confirmed exact 5 local Python services. Helper `Labs/MimicKitTraining/upgrade_getup_v3_20261207.py`.

**December 7 Loco V6 HARD -100 idle stomp & mini-step termination (`reason 15`) LIVE AND VERIFIED (Get-Up uninterrupted at 174624, 91.5% 3D ragdoll success, Eval Return +53.1 to +54.9).** Formula-independent 3D physical replay audit across V1..V5 revealed that while hard `-100` terminations crushed Get-Up forbidden poses (`5.2% -> 0.2%`), Get-Up upward speed (`2.93 -> 2.13 m/s`), and Loco peak limb whip speeds (`12.7 -> 6.4 m/s`), soft idle-stomp penalties (`~-3.6` per kick vs `-100` fall, 28x weaker) left physical idle stomping flat around `~25%` frames / `20 cm` foot lift.
- **Loco V6 (`20261207_204747_loco240_v6_hardstomp_cap_2048`, PID `198620`, 2048 worlds)**: Cleanly stopped V5 at `checkpoint_0345954_final.zip` (SHA `5c9cebedf185...`) while Get-Up stayed live; resumed with warm optimizer/normalizer and `--actor-lr 7.5e-6`. Source S3 `mimickit/shared240_20261207/loco_v6_7b9985e7194c.zip` (SHA `7b9985e7194c...`). Added `loco_hard_idle_stomp_failure` (`reason 15`, exact `-100` once, zero double-counting) calibrated on V5's 21 real kicks (`29%` pass / `71%` stomp): recovery window (`0.13s..1.0s` post-kick/push/landing) allows one calm low balance step and hard-FAILs above `9 cm` foot-box lift or `1.20 m/s` downward slam; settled window (`normal`, pre-kick, or `>= 1.0s` post-kick/push/landing) hard-FAILs above `3.5 cm` lift, `0.55 m/s` downward slam, or `0.55 m/s` horizontal foot speed; fair exemptions on tick 0, 4-tick kick/push impulses, pushed spawn `<= 8`, and `plus_idle` airborne/landing `<= first_foot+10`. Retains all V5 wins (sqrt zero-saturation direct costs, downward-slam `idle_stomp_raw_v3`, calm `0.5x` perturbed-idle noise `sigma=0.0375`, hard velocity cap `reason 14` with wrist spin excluded, Adaptive KL `[0.022, 0.055]`). Full 2048-world preflight + CUDA `reference_done_graphs` audit passed (`1.05 GB` VRAM, all 5 hard-stomp assertions green). Live verified at iter `345985` (`~17,516 transitions/s`, independent S3 readback `checkpoint_0345955.zip` SHA `cb668bdb65a1...`, HTTP `8021` 20-row replay at `345955` verified bit-for-bit including `reason 15` in `replay.py` & HUD `mimickit_losses.js`, `r01 normal` `0` false positives, `r00` caught Kick #2 stomp at `t=130`, `loco_idle_stomp_failures` already dropping `2731 -> 2630 -> 2592`, `Train_Return` rising `-47.76 -> -44.89`, `Policy_Kl=0.028`).
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, uninterrupted)**: Verified live at iter `174624` (`~7,765 transitions/s`, S3 readback `checkpoint_0174614.zip` SHA `72c8f723b27b...`, 20-row replay `174614`, `91.5%` perturbed 3D ragdoll success, `0.2%` foot-above, `0.5%` pelvis-up, `0` timeouts).
- **Guards & Hygiene**: Updated `active-pair.json` (`198620` + `185048`), released both temporary leases, killed old TensorBoard before launching refreshed `8042` (`V6..V1/Getups` with new `loco_idle_stomp_failures` tag in `dashboard.py`), confirmed exact 5 local Python services (zero pile-up, user ports untouched). Helper `Labs/MimicKitTraining/upgrade_loco_v6_20261207.py`.

**December 7 Loco V5 zero-saturation + calm perturbed-idle noise upgrade LIVE AND VERIFIED (Get-Up uninterrupted at 173984, Eval Return +52.40, 91.56% perturbed 3D ragdoll success).** 20-minute audit of Loco V4 (`344828 -> 345326_final`, SHA `18542fe3f95f...`) confirmed `Eval Return` doubled `+4.98 -> +10.55` and settled between-kick `idle perturbed-` hit `0.000`, while isolating two exact mathematical bottlenecks preventing kick-recovery stomping from dropping: (1) `83.1%` of active stomp ticks (`raw p50=10.6, p75=44.0, p90=140.7`) and `45.3%` of active speed ticks were saturated into the flat ceiling of `scale=0.12` (leaving only `0.006/tick` difference between a gentle slide and an 18 cm `2.17 m/s` double-stomp); (2) `sigma=0.075` exploration noise on the `365` perturbed-idle worlds pushed `train idle_stomp_direct` (`0.106`) `2.77x` above deterministic `eval` (`0.038`).
- **Loco V5 (`20261207_200131_loco240_v5_zerosat_calmnoise_2048`, PID `196043`, 2048 worlds)**: Cleanly stopped V4 at `checkpoint_0345326_final.zip` while Get-Up stayed live; resumed with warm optimizer/normalizer and `--actor-lr 7.5e-6`. Source S3 `mimickit/shared240_20261207/loco_v5_81c723a02475.zip` (SHA `81c723a02475...`). Fixes: (1) `bounded_direct_pair_sqrt` in `loco_speed_stomp.py` (`u = sqrt(raw + 0.01) - 0.1`, `speed_half=1.2`, `stomp_half=3.0`, strictly `< 0.85/tick` zero suicide); (2) `idle_stomp_raw_v3` (`1.5x` downward slam weighting for `vz < 0`, recovery `vxy_dz 0.65 -> 0.80 m/s` for low calm balance glides); (3) `perturbed_idle_action_noise_multiplier = 0.5` (`sigma = 0.0375`, 4x lower noise variance on `365` perturbed-idle worlds via `cohort_noise.py` + `omni_policy.py`, leaving normal idle at `0.025` and non-idle loco at `0.075`); (4) Adaptive KL lower threshold `0.015 -> 0.022` (`grad_clip=1.0`, `lr_max=1.5e-5`). Full 2048-world preflight + CUDA `reference_done_graphs` audit passed (`1.05 GB` VRAM, `sqrt_stomp_curve=[0.0, 0.197, 0.436, 0.583, 0.686]`, exact per-cohort noise offsets). Live verified at iter `345347` (`~17,153 transitions/s`, independent S3 readback `checkpoint_0345327.zip` SHA `2375719feb13...`, HTTP `8021` 20-row replay at `345327` verified: stomp saturation plunged `83.1% -> 25.5%`, speed saturation `45.3% -> 0.0%`, train/eval stomp ratio `2.77x -> 1.14x` (`0.0231` vs `0.0203`), `r00 idle perturbed-` survived all `300` ticks / all 4 kicks at `15.7%` active ticks, `r14` kills down to `1/20`, `Eval Return +15.17`, `Train Return +0.97`, `Policy_Kl=0.0267`, `Actor_LR=8.05e-6`).
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, uninterrupted)**: Verified live at iter `173984` (`~7,709 transitions/s`, S3 readback `checkpoint_0173914.zip` SHA `1acf49569cb6...`, 20-row replay `173914`, `Test_Return +52.40`, perturbed 3D ragdoll failure `8.44%` = `91.56%` success, normal failure `0.29%`, `foot_above_pelvis_excess 0.0226`, `0` timeouts).
- **Guards & Hygiene**: Updated `active-pair.json` (`196043` + `185048`), released both temporary leases, killed old TensorBoard before launching refreshed `8042` (`V5..V1/Getups`), confirmed exact 5 local Python services (zero pile-up, user ports untouched). Helper `Labs/MimicKitTraining/upgrade_loco_v5_20261207.py`.

**December 7 Loco V4 clean-signal upgrade LIVE AND VERIFIED (Get-Up uninterrupted at 173424, Eval Return +51.73, ~91% perturbed 3D ragdoll success).** 20-minute audit of Loco V3 (`344350 -> 344827_final`, SHA `523c8077a95c...`) confirmed Adaptive KL worked cleanly (`Policy_Kl 0.025–0.033`, `0` rejected steps), post-landing whip speeds collapsed (`54–91 rad/s -> 10–17 rad/s`), and settled post-kick idle mini-stepping hit `0.000`, while isolating 3 irreducible noise floors: (1) `ArticulatedKicks` injects `60–80 rad/s` spin onto low-inertia wrists (`right_hand`/`left_hand`) that physically cannot brake in 3 ticks, unfairly executing `idle perturbed-` at `t=63/123/183`; (2) `plus_idle` airborne drops (`first_foot < 0`) were charged `-0.85/tick` idle stomp while falling mid-air; (3) `0.32 m/s` `head` soft EE cap saturated `excess_speed_direct` on normal drop/push head bobs.
- **Loco V4 (`20261207_192251_loco240_v4_cleansignal_adaptkl_2048`, PID `193659`, 2048 worlds)**: Cleanly stopped V3 at `checkpoint_0344827_final.zip` while Get-Up stayed live; resumed with warm optimizer/normalizer and `--actor-lr 6.5e-6` under Adaptive KL (`[0.015, 0.045]`, `grad_clip=1.0`). Source S3 `mimickit/shared240_20261207/loco_v4_c7fd008e8fcb.zip` (SHA `c7fd008e8fcb...`). Fixes: (1) excluded `right_hand`/`left_hand` from `hard_ang_caps` (keeping hand linear speed strictly capped + all 13 major bodies angular-capped + `kick_exempt_ticks=4`); (2) gated `idle_stomp_raw_v2` OFF while `plus_idle` is airborne (`first_foot < 0`) and gated mid-air drop ticks (`<=12`) off `excess_speed_direct`; (3) floored `head` soft EE cap at `1.20 m/s` in `prepared/loco_speed_caps.json`. Full 2048-world preflight + CUDA `reference_done_graphs` audit passed (`1.05 GB` VRAM, `airborne_plus_idle_stomp_zero=True`, `wrist_ang_exempt=True`, `major_body_hard_vel_exact_minus100=True`). Live verified at iter `344848` (`~17,028 transitions/s`, independent S3 readback `checkpoint_0344828.zip` SHA `5d60ea3b896c...`, HTTP `8021` 20-row replay at `344828` verified: `r14` kills down to `2/20`, `r00 idle perturbed-` survived Kick #1 with `0/28` post-kick settled stomp ticks, eval `excess_speed_direct=0.0478`, eval `idle_stomp_direct=0.0395`, `Test_Return=+4.98`, `Policy_Kl=0.0360`).
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, uninterrupted)**: Verified live at iter `173424` (`~8,621 transitions/s`, S3 readback `checkpoint_0173414.zip` SHA `e9f9092bcbbe...`, 20-row replay `173414`, `Test_Return +51.73`, `Train_Return +50.60`, `foot_above_pelvis_excess 0.0231`, `pelvis_upward_speed_excess 0.3524`, perturbed failure `9.2%`, normal failure `0.3%`, `0` timeouts).
- **Guards & Hygiene**: Updated `active-pair.json` (`193659` + `185048`), released both temporary leases, killed old TensorBoard before launching refreshed `8042` (`V4/V3/V2/V1/Getups`), confirmed exact 5 local Python services (zero pile-up, user ports untouched). Helper `Labs/MimicKitTraining/upgrade_loco_v4_20261207.py`.

**December 7 Loco V3 adaptive-KL upgrade LIVE AND VERIFIED (Get-Up uninterrupted at 172894, Test_Return +53.0, 90.5% perturbed 3D ragdoll success).** 15-minute audit of Loco V2 (`343875 -> 344349`) exposed two root bottlenecks: (1) a single outlier KL spike (`0.2319 > 0.18`) at iteration 10 triggered `kl_guard.py`'s one-way ratchet and permanently locked `actor_lr` back at `1.125e-6` (`Policy_Kl = 0.0075`), stalling learning; (2) external kicks (`t=60/80/180`) take 3 ticks (`0.10 s`) to rebound, so the 2-tick exemption unfairly killed `idle perturbed-` at `t=62/182`.
- **Loco V3 (`20261207_184511_loco240_v3_adaptkl_antistomp_hardvel_2048`, PID `191201`, 2048 worlds)**: Cleanly stopped V2 at `checkpoint_0344349_final.zip` (S3 + local SHA `466b2d7a7ce5...`) while Get-Up stayed live; resumed with warm optimizer/normalizer. Source S3 `mimickit/shared240_20261207/loco_v3_10d4065c1a7e.zip`. Fixes: (1) **Adaptive KL LR control** in `kl_guard.py` (scales LR `*1.06` when `full_kl < 0.015` up to `1.5e-5`, `*0.85` when `full_kl > 0.055`, retains transactional `0.18` rollback ceiling); (2) **`actor_optimizer.grad_clip = 1.0`** to prevent outlier spikes; (3) **`kick_exempt_ticks = 3`** (`0.10 s` kick rebound window). Full 2048-world preflight + CUDA `reference_done_graphs` audit passed (`1.05 GB` VRAM, LR ramping smoothly `4.5e-6 -> 5.68e-6`, `0` rejected steps). Live verified at iter `344380` (`~17,213 transitions/s`, S3 readback `checkpoint_0344350.zip`, 20-row replay at `344350` verified via `replay.py` + HTTP `8021`, `r14` fails down to `3/20`).
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, uninterrupted)**: Verified live at iter `172894` (`~7,174 transitions/s`, S3 `checkpoint_0172814.zip`, `Test_Return +53.0`, normal fail `0.30%`, perturbed fail `9.50%`, foot-above `0.46%`, pelvis-up `0.52%`, `0` timeouts).
- **Guards & Viewers**: Updated `active-pair.json` (PIDs `191201` + `185048`), released both temporary leases, kept exact 5 local services (`8021`, `8042` with `V3/V2/V1/Getups`, Get-Up bridge, Loco V3 bridge, local pod idle guard). Helper `Labs/MimicKitTraining/upgrade_loco_v3_20261207.py`.

**December 7 Loco V2 proactive upgrade LIVE AND VERIFIED (Get-Up stayed live uninterrupted, crossing 90.4% perturbed 3D ragdoll success).** User reported persistent stomping/mini-stepping on `idle perturbed-` at step `343441` and asked for proactive optimization plus visual progress graphs. Diagnosis of Loco V1 (`342641 -> 343874`): `idle_stomp_direct` flatlined at `0.020` and `excess_speed_direct` crawled `0.104 -> 0.093` because `actor_lr` was frozen at `1.125e-6` (`Policy_Kl = 0.0067` vs `0.18` guard limit), `idle perturbed-` was only `3.0%` of worlds, `position_mse_leeway.leg_horizontal_radius_m = 0.10 m` pulled feet back into extra mini-steps after kicks, V1's `0.2` post-kick gate weakened stomp costs during the worst stomps, and there was no hard velocity termination cap.
- **Loco V2 (`20261207_180749_loco240_v2_antistomp_hardvel_lr45_2048`, PID `189264`, 2048 worlds, 240 Hz physics / 30 Hz policy)**: Cleanly stopped V1 at `checkpoint_0343874_final.zip` (S3 + local SHA `1156fb35834c...`) under temporary pair/idle leases while Get-Up stayed live, and resumed with optimizer/normalizer intact + `--actor-lr 4.5e-6` (4× faster under `kl_guard.py`). Source S3 key `mimickit/shared240_20261207/loco_v2_457c14ec5a1d.zip`. Upgrades: (1) `idle_stomp_raw_v2` in `loco_speed_stomp.py` (dual-mode recovery -> settled deadzones summed over BOTH feet, adding foot angular velocity `|omega_foot|`, removing the `0.2` post-kick loophole, exact `0.0` on authored idle); (2) `leg_horizontal_radius_m: 0.10 -> 0.25 m` (keeping `leg_vertical_half_height_m: 0.015 m`) so one calm balance step stops fighting `position_mse`; (3) idle batch share boosted `9.9% -> 20.8%` (`idle_row_fraction: 0.14`, `idle_minus_min_fraction: 0.08` -> `164` `idle perturbed-` worlds, `427` total idle); (4) `bounded_direct_pair` sharpened `scale: 0.25 -> 0.12` (still strictly `< 0.85/tick`, zero suicide loophole) plus calibrated hard `FAIL` (`-100`, reason `14`, `loco_hard_velocity_failure`) calibrated from 2048-world noisy percentiles (`non_idle_ang: max(2.2x, 22 rad/s)`, `non_idle_ee: max(1.9x, 5.5 m/s)`, `idle_ang: 16 rad/s`, `idle_ee: [4,4,4,4,2.5] m/s`, exempting tick 0, kick/kick+1, pushed `<=8`, plus airborne/landing `<= first_foot+3` capped at tick 18). Full 2048-world GPU preflight + `reference_done_graphs` CUDA-graph audit passed (`1.05 GB` VRAM, exact `-100` once across all cohorts). Live verified at iter `343955` (`~16,862 transitions/s`, `Policy_Kl = 0.0128`, `0` rejected steps, `mean_ep_len = 110.5`, `excess_speed_direct` already dropping `0.0998 -> 0.0901` in first 70 iters), S3 readback verified `checkpoint_0343875.zip` (SHA `9564d7c2...`), 20-row replay at `343875` independently verified via `replay.py` and served by HTTP `8021`.
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, uninterrupted)**: Advanced to iter `172384` (`~7,186 transitions/s`), S3 verified `checkpoint_0172314.zip` (SHA `fedca409...`), perturbed 3D ragdoll success `90.40%` (`6778/7498`), normal failure `0.62%`, `foot_above` failures `0.65%`, `pelvis_up` failures `0.68%`, `0` timeouts.
- **Guards & Viewers**: Updated `active-pair.json` to PIDs `189264` + `185048`, released both setup/pair leases, refreshed TensorBoard `8042` (`Locomotion240_V2`, `Locomotion240_V1`, `Getups240`) and Replayer `8021` (including new HUD readouts in `mimickit_losses.js`). Helper `Labs/MimicKitTraining/upgrade_loco_v2_20261207.py`.

**December 7 vanilla 240 Hz full-robotic pair LIVE AND VERIFIED (supersedes abandoned blend-finetune `MiniLab-blendft` arc).** User abandoned blended-lab finetuning and resumed vanilla 240 Hz MimicKit training (`Shared240`) on existing RTX 3090 pod `rgzufna70912kj` ($0.22/hour total, 24 GB VRAM; 5,389 MiB used combined, 100% GPU util, 64°C; old blendft `server.py` stopped).
- **Get-Up (`20261207_162708_getup240_nofootabove_smoothup_1024`, PID `185048`, 1024 worlds, 240 Hz physics / 30 Hz policy)**: Resumed latest verified `getup_checkpoint_0170713.zip` (SHA `7b4f38f990c9d4559e2a720c4cf83e71a8976efbe0e3b34c9075dd58183aba46`, optimizer/normalizer restored). Source SHA `2d76bdf1b77fc8675d9c7ca43b0c0976dd7a29881d6db48f5e9933836f6be0fc`. New rules: (1) hard `FAIL` (`-100`, `getup_foot_above_pelvis.py`) whenever either foot origin exceeds pelvis-local `z = 0.0 m` (`+Z` toward torso/head) from tick 1 on all starts below `0.0 m`, and forbids upward growth from tick 1 with unconditional `<= 0.0 m` by tick 12 (`0.40 s`) for folded ragdoll spawns, plus smooth pre-threshold cost `foot_above_pelvis_excess` (`soft_limit_m: -0.15`, `weight: 200.0`, exact `0.0` on both authored clips); (2) hard `FAIL` (`-100`, `getup_pelvis_upward.py`) from tick 1 above pelvis world `+Z` origin speed `2.29372 m/s` (`1.10x` authored back peak `2.0852 m/s`), plus perturbed soft cost `pelvis_upward_speed_excess` (`soft_limit_m_s: 1.50`, `weight: 25.0`); (3) anti-stuck weird rotations (`getup_upper_half_probability: 0.5 -> 0.7`, low-head fail ticks `80 -> 60` / `100 -> 75`, `getup_ticks: 180 -> 120` = `4.0 s` with `getup_timeout_is_failure: true`). Full 1024-world GPU preflight passed (`0.54 GB` VRAM, forced failure/shaping tests). Live advanced `170713 -> 171114` (`~7,230 transitions/s`), independent S3 readback verified `checkpoint_0171014.zip` (SHA `706d5b3b040c5cea0fa43af3748e5ae47666a80ce784f83833f3a46d82bf7702`), early `mean_return -49.05 -> +41.07`, perturbed `getup_head_resets 6544/7632` (85.7%, `0` timeouts), `foot_above_pelvis_excess 0.068 -> 0.032`, `pelvis_upward_speed_excess 0.640 -> 0.358`; 20-row replay at `171014` independently reconstructed (`max_fz <= -0.041 m` on 20/20 rows, `max_vz <= 2.20 m/s` on 19/20 rows).
- **Locomotion (`20261207_162657_loco240_harshspeed_idlestomp_2048`, PID `184997`, 2048 worlds, 240 Hz physics / 30 Hz policy)**: Resumed latest verified `loco240_checkpoint_0342640.zip` (SHA `78c94bc5abab3c1b60be363be9e5d73e327cd3a99d33ef42f27f80344e6ca636`, optimizer/normalizer restored). Source SHA `5d0dd8956f09ae531e9a6aa0b2a36e98d5ffa5cf5cea731f8563816d6c206b06`. New rules (`loco_speed_stomp.py` + `prepared/loco_speed_caps.json`): bounded post-COM2-gate direct reward subtraction (`cap: 0.85, scale: 0.25`, strictly `< 0.85/tick` so discounted `< 85 < 100` failure penalty, zero early-suicide loophole) combining (1) `excess_speed_direct` across all 50 motions/cohorts (EE pelvis-relative speed `1.25x` authored clip peak, all-15-body angular speed `max(1.30x peak, 3.5 rad/s)`, pelvis speed `max(1.25x, 1.2 m/s)`, exact `0.0` on all 50 authored clips and normal replay rows, skips `ticks == 0` and kick ticks) and (2) `idle_stomp_direct` on all idle rows (foot collider bottom `> 0.008 m`, `|v_z| > 0.08 m/s`, `|v_xy| > 0.12 m/s`, smooth recovery gate `0.2 -> 1.0` after kicks/drops so balance steps stay allowed) plus `leg_vertical_half_height_m: 0.05 -> 0.015`. Full 2048-world GPU preflight + CUDA-graph/done-graph audit passed (`1.04 GB` VRAM). Live advanced `342640 -> 343101` (`~17,471 transitions/s`), independent S3 readback verified `checkpoint_0343041.zip` (SHA `a71cdfcf837109072e185d0808539517e08f7dff55e6d5e28e60fba1718ee32f`), `excess_speed_direct 0.1117 -> 0.1003` (eval `0.0842 -> 0.0758`), `idle_stomp_direct 0.0213 -> 0.0196`; 20-row replay at `342641` independently reconstructed and verified via `replay.py`.
- **Viewers & Billing Protection**: Replayer HTTP `8021` (serving both 20-row runs) and TensorBoard HTTP `8042` (`Locomotion240` 60 tags, `Getups240` 59 tags) live; remote `pod_idle_guard.py` (PID `184178`), `shared_pair_guard.py` (PID `185127`), and local fallback `local_pod_idle_guard.py` active; temporary setup lease released (`lease: null`). Operator script `Labs/MimicKitTraining/operate_shared240_20261207.py`; pristine Nov 11 backups under `Saved/MimicKitShared240/{getup,loco}/package-20261111-backup`. Initial metrics verify live operation and early adaptation, not final convergence.

**December 6 blend finetune run `ft3` LIVE on RunPod (supersedes the local `ft1` entry below).** One pod ($0.22/h), extended with no end by the user on Dec 5 night: 16 headless pages of the MiniLab-blendft lab, three trainees (Get Up 166990, the perturbed loco `loco`, the calm loco 213757), holistic harness (lab=1, holi=1). The laptop's `tools/ft/podsync.sh ft3 0` pulls every 10 min, the pod keeps a checkpoint copy every 10 min (`Saved/ft/ft3/ckpts/`), `peek.sh` replays the user's rating loop about every 13 min (`peek.jsonl`, PI, legacy 14.6). Overnight fixes (Dec 6): the foot-speed cost had taxed every running stride (calm's reward went negative); the kneeling Get Up -> loco hand-over is the loop's worst moment (28% of hand-overs fell within 2 s), so a fall now keeps 0.65 of a typical value and the motor jump at the hand-over is charged. Held-out evals: every policy calmer than the original on the training distribution. Every change, its numbers and backups: `MiniLab-blendft/journal/finetune.md`.

**December 5 blend finetune (Get Up 166990 + calm loco 213757) LIVE locally, run `ft1`.** User asked (overnight, autonomous) to finetune both robots *inside the blend configuration* they are used in (lower 0.89 / upper 1, the lab's saved options such as body friction 1.1), locally rather than RunPod. Separate lab copy `C:/Users/singerie/source/MiniLab-blendft` (port 8965, copied from MiniLab-blend; Options > Lab > Robot: legacy / finetune swaps getup_166990 -> getup_ft and loco_213757 -> loco_ft wherever picked). Training = PPO server `tools/ft/trainer.py` (torch CUDA, port 8977) answering every 30 Hz policy tick of 2 headless lab pages (`tools/ft/pages.cjs`, `?norender&nosave&train=<env>`: the real lab code, Jolt 240 Hz, L3 snap, kinematic blend - exact conditions; at most 2 pages per the user's memory rule). Get Up gets 3 new root-motion inputs (mover velocity in the facing frame + yaw rate, zero-initialised weights). Rewards: Get Up = costs only (time, falling short of the mover velocity, action rate, pelvis jerk/acceleration, body angular jerk, core angular acceleration, **contact-point slip: each shape touching the floor must keep its contact point still - roll, never slide**) + height-potential shaping + hand-over bonus scaled by a calm arrival; loco = track + base-animation pose + upright + height + alive minus harsh costs (fast parasitic joint speed beyond the animation's own, action rate, jerks, foot slip), falls -5. Fixed sigma 0.06, actor anchored to the original (beta 0.05 -> 0.005 over 300 updates). Throughput ~70 ticks/s (~0.25 M samples/hour). Run folder `MiniLab-blendft/Saved/ft/ft1` (cfg.json live-tunable, log.jsonl); restart loops `tools/ft/keep_trainer.sh`, `keep_pages.sh`. Details: `MiniLab-blendft/journal/finetune.md`.

**November 26 read-only check: deleted intermediate checkpoints are unrecoverable.** User asked to retrieve loco/getup checkpoints between runs. Training pods d8zccivcc5kit1 and 2i1cmh4n0jj0hi no longer exist in the Runpod account (131 pods listed; only horse-dd pods are from November). Volume aj7d2jzwuq has no bucket versioning, and the four largest Nov 9+ run folders hold only first/latest/final saves (loco60 339166/361166, getup60 168830/184130, loco240 337640/342540/342640, getup240 167013/170713), matching Saved/TrainingBackups/20261114. The 557 intermediates deleted Nov 14 are gone. Surviving per-run end checkpoints are all local (Saved/MimicKit*/preserved-latest, Saved/MimicKitShared60|240, Checkpoints/). Nothing started, stopped or changed.

**November 14 checkpoint export and storage cleanup COMPLETE.** User requested latest getup/loco/slowloco locally plus removal of intermediates and replay junk. Export folder Checkpoints/training_latest_20261114 contains verified full archives: loco342540 SHA9f26054f0cab4d89b615f599223e507b1fac39d8d56cb223789d706c4c7b77f5;getup170713 SHA7b4f38f990c9d4559e2a720c4cf83e71a8976efbe0e3b34c9075dd58183aba46;slowloco80843_final SHA14ce4862fb79664afb24d44c5f4429433629bebb862a652bdd2e0d0c43ebbf56. Local SHA/ZIP plus independent S3 readback verified before deletion. Removed557 intermediate persistent checkpoint archives (26,164,553,146bytes) from named loco/getup/slowloco runs datedNovember9 onward, preserving each run's first/latest/final saves and all three exports. All deleted keys confirmed absent; latest objects remain. Removed168 scoped local old replay/history and intermediate files (672,900,322bytes), retaining latest replay per run and current raw replays. TensorBoard logs retained (small); unrelated UE policies/assets/training branches untouched. C free13.81GB at completion (other activity may explain increase beyond our deletions). Shared pod2i1cmh4n0jj0hi providerEXITED and SSHrefused; no retained disk cleanup/restart attempted. Latest verified persistent saves may lag unverified inaccessible disk writes. The sole running provider pod is unrelated horse-dd-graft; untouched. Prior LIVE entries are historical. Evidence Saved/TrainingBackups/20261114/{persistent-delete-plan,persistent-cleanup-complete,local-delete-plan,local-cleanup-complete,verification}.json.

**November 11 bounded get-up reward LIVE AND VERIFIED; intentionally restarted from this stage's init.** Get-up `20261111_151829_getup240_bounded_cost_init_1024`, PID6056, on shared Secure RTX4000Ada pod `2i1cmh4n0jj0hi` ($0.28/hour total), explicitly resumed stage-init `167012_final` SHA `3f23e47e28b528c669e44a935a3c3df001ae96c17b58466a10c166e4e42f52c1`, not the interrupted latest. The prior run stopped cleanly at `167526_final`; it is retained as fallback SHA `21c6ff2a2dc733b74bc16544761273d1911ce93da357f11b7414e67155d0fd20` but was not resumed. Sole objective change: perturbed/perturbed+ dense running reward is now `-0.99*cost/(10+cost)`, strictly in `(-0.99,0]`, replacing unbounded `1-cost`. With gamma.99/failure100, worst one-tick delay advantage is +0.0199; with standing terminal99, worst earlier-success advantage is +1.98. Thus ending a frame early no longer improves the calibrated return, while every extra pre-success frame remains costly and the cost gradient stays monotone. Standing-position weight50, thigh cost, no head-speed failure, relaxed root-relative EE caps hands6.80535019016079m/s/feet5.6638113778944925m/s, all starts/other rules,240Hz physics/30Hz policy/1024 worlds remain unchanged. Full1024 two-discarded-update preflight passed65,536 transitions and explicit reward-bound/incentive assertions. Production restored optimizer/normalizer, advanced `167012->167073`; checkpoint167013 independent persistent readback SHA `900bb7a7216c22a817a8087202e6415d177c86a380b3ba5bbd0ecb910aba5933`. Independent20-row replay at167013 exactly reconstructs bounded rewards and terminal adjustments across normal/perturbed/perturbed+ front/back cohorts. Locomotion stayed live and verified at338530. Pair/idle guards and until-stopped controls retained; setup lease released after both streams verified. Evidence `Saved/MimicKitShared240/getup/bounded-reward-20261111`; helper `restart_getup_bounded_reward.py`. Initial operation is not evidence that standing has already been learned.

**November 11 BOTH RUNS LIVE AND VERIFIED after cleanup/capacity recovery and final user correction.** One Secure RTX4000Ada pod2i1cmh4n0jj0hi,$0.28/hour total. Loco20261111_142005_loco240_current_objectives_2048 PID1667 resumed337639 and advanced337810; full50motion/idle/perturbed setup unchanged. Getup20261111_142808_getup240_nohead_ee15_1024 PID2803 resumed latest final167012 (local/persistent SHA3f23e47e28b528c669e44a935a3c3df001ae96c17b58466a10c166e4e42f52c1), advanced167033. Final objective change: head-relative angular-speed termination REMOVED; existing root-relative hand/foot speed caps multiplied1.15 -> hands6.80535019016079m/s,feet5.6638113778944925m/s. Standing-position cost50 (x5 of prior10) and all other previously restored rules retained. Physics240Hz/policy30Hz, original1024/2048 layouts, optimizer/normalizer retained. Two discarded fullgetup updates passed65,536transitions including exact standing-costx5/EE failure accounting; independent20row replay reconstruction confirms newcaps/speeds/terminal markers. Loco4discardedupdates passed. New backups independently S3readback verified: loco337740 SHA648f4875315f74a5c96f3d7c7569f0f087854935e0e84319ea57d2eea5cf3965;getup167013 SHAb6bba6d202b4c8c8f91a7e7d9eddfe7e50bb12bd028ca15a698d274d1037a319. Both20row HTTP8021 replays and TB8042 verified. Pair exit guard PID1830 tracks both currentPIDs; local/remote billing guards retained, startup lease released only after verification, until-stopped controls restored. Old retained disk preserved; no availability schedule necessary after capacity secured. Cleanup deleted98 intermediate archives from the two prioractive run prefixes only, freed4.841GB, latest/first/final protected. Original all-steps launch was promptly stopped for user's head/cap correction; its final167012 was used, not discarded. Evidence under Saved/MimicKitShared240/all-steps-resume and getup/nohead-ee15-20261111 plus production/replayer receipts. No claim that initial verification establishes learned success.

**November 11 user correction: remove head-speed failure; increase existing EE caps15%.** Locomotion20261111_142005_loco240_current_objectives_2048 remains live on pod2i1cmh4n0jj0hi. Newly launched all-steps getup stopped cleanly for this correction; final167012 preserved locally/S3 verified SHA3f23e47e28b528c669e44a935a3c3df001ae96c17b58466a10c166e4e42f52c1. New getup preparation removes head-relative speed failure entirely; hand cap5.917695817531122->6.80535019016079m/s, feet4.925053372082168->5.6638113778944925m/s (current caps x1.15, hence authored peaks x1.265). Shared front/back and sides, root-translation/spin removal, tick1 and failure100 unchanged. Standing-position weight50, thigh and remaining rules retained. Deploy/preflight/relaunch underway, not yet verified. Helper Saved/MimicKitShared240/change_velocity_caps.py; evidence getup/nohead-ee15-20261111. Earlier all-steps head-enabled entries superseded.

**November 11 capacity secured; setup in progress (supersedes capacity-blocked entry).** New Secure RTX4000Ada pod2i1cmh4n0jj0hi at$0.28/hour total for both jobs. Retained old disk preserved. Verified runtime restored successfully on new GPU. Both all-steps source archives uploaded with independent persistent readback; provisioning and preflight underway under bounded20minute local/remote setup guards. Not yet a verified production launch. Helper Saved/MimicKitShared240/resume_all_steps.py owns this replacement; no availability timer needed now.

**November 11 all remaining recovery steps prepared; BOTH TRAINERS STOPPED, capacity blocked.** Provider reports retained pod d8zccivcc5kit1 EXITED; old SSH refuses connections. It was already stopped when the next-stage request was investigated; cause is not established. Existing-host restart fails for lack of GPUs; repeated RTX4000Ada Community/Secure allocation attempts at <=$0.29/hour also fail for capacity. No replacement allocation or verified launch. Latest verified persistent/local resume pins: loco337639 (SHA fbb8a492f4ddcb721605f78e2585a17b05cb319d1a2df7f86055251e36f3117c), getup166990 (SHA 54fdfe6984046a8e7b02aa1376b6a2b40109120939af153d0bea6c29bcb428db). Retained disk may have newer writes and is preserved. User explicitly requests all remaining steps: prepared getup adds head-minus-torso angular-speed failure cap4.7435952225654345rad/s from tick1 with existing penalty, and standing-position cost10->50; existing thigh/EE/lateral rules and all other settings unchanged, physics240Hz/policy30Hz. Source/plan/contracts prepared under Saved/MimicKitShared240/all-steps-resume and branch packages. Full-batch GPU preflight and production verification still required. Cleanup completed ONLY in the two current run prefixes: 80 loco +18 getup intermediate archives, 4,841,345,369bytes freed; latest verified, first and final saves protected. Local SHA/ZIP and independent S3 readback passed before deletion. No minute automation installed: current app instructions disallow task-completion tracking automations; capacity retries were performed in the active task. Do not claim overnight unattended launch. Prior LIVE entries below are historical, not present status.

**November11 local checkpoint export complete (13:15 CET).** Latest persistent verified loco337639 and getup166990 downloaded to `Checkpoints/loco_getup_20261111_131508/` under Prophecy. Both SHA256 and full ZIP integrity checks passed; manifest.json records source runs/keys/checksums. Training and GPU allocation unchanged.


**November11 get-up STEP3 LIVE and VERIFIED.** `20261111_095723_getup240_step3_ee_speed_1024` PID79547 resumes latest stage2 final165089 (3,771,514,880samples), locally/persistently verified SHA628f2e1a24d350335eb399547007fbf42497f6a504b0fc659c8e53f720bdf3a6. Sole configuration change: root-relative EE-speed failure, hands5.9176958175m/s/feet4.9250533721m/s, common front/back and both sides, all normal/perturbed/plus rows from first simulated tick, existing100penalty once. Root translation/spin cancelled; hand/foot body origins used. Thigh cost and positionweight10 retained; head-relative-speed failure remains OFF. Original240Hz physics/30Hz policy,1024agents, starts and all other objectives/settings unchanged. Two discarded full-batch updates passed65,536transitions including forced all-cohort failure/penalty/tick0 tests and actual trajectory masks. Production restored optimizers/normalizer and advanced165100 at early6085transitions/s. New165090 independently persistent-readback verified SHA88a7cbc4cfd780ef67ab179d67e7deda81f843859412b5be35b34d3501a9fa9b. All20replay rows independently reconstructed from world-origin velocities/poses; displayed speeds and failure reasons match (19/20selected replay rows fail this new cap initially, not an unbiased training-rate estimate or a claim of learned avoidance). Both TB8042/replayer8021 streams verified; locomotion unchanged on retainedsharedRTX4000Ada,$0.28/hour total. Pair guard tracks newPID; setup lease released after both backups/replays verified. No new schedule/automatic stage4. Evidence Saved/MimicKitShared240/getup/step3-ee-20261111; helper advance_getup240_step3.py.


**November11 get-up STEP3 launched; production verification pending.** `20261111_095723_getup240_step3_ee_speed_1024` PID79547 resumes latest stage2 final165089, locally and independently persistent verified SHA628f2e1a24d350335eb399547007fbf42497f6a504b0fc659c8e53f720bdf3a6. Sole change: restored historical root-relative wrist/ankle speed failure (hands5.9176958175m/s,feet4.9250533721m/s), any side, common front/back limits, first simulated tick, existing100failure penalty once. Rigid root translation/spin cancels via v_EE-v_root-omega_root cross offset. Thigh-twist cost retained, positioncost10, head-speed check deferred, original240Hz physics/30Hz policy and all other settings unchanged. Two discarded1024-world updates passed65,536transitions, actual forced terminal/penalty and per-frame mask checks. Test returns~ -99/-98 show the newly restored rule is difficult; finite operation is not evidence it has learned this stage. Locomotion and singleRTX4000Ada preserved. Pair guard updated; bounded setup lease pending production/backup/replay verification. Helper advance_getup240_step3.py, evidence getup/step3-ee-20261111.


**November11 step3 requested; recovery restart in progress.** User authorized next historical stage: root-relative hand/foot speed failure, common caps across both get-ups and both sides (hands5.9176958175m/s, feet4.9250533721m/s), first simulated tick, existing failure penalty once. Resume latest stage2 final after local and independent persistent verification. Thigh-twist cost retained; standing cost10; head-speed failure remains deferred;240Hz/30Hz and all other settings unchanged. Locomotion and retainedGPU preserved under bounded setup lease. Helper advance_getup240_step3.py; evidence Saved/MimicKitShared240/getup/step3-ee-20261111. Launch not yet verified.


**November11 get-up STEP2 LIVE and VERIFIED.** `20261111_082536_getup240_step2_thightwist45_1024` PID74588 resumes latest stage1 final164127 (3,739,992,064samples), locally ZIP/SHA checked and independently persistent-readback verified SHA8cbb9518cc65f2f78b4a87efed0de4656a4190106c1888629d23f79cbb469266. Sole objective change: historical thigh-twist cost restored, both thighs/all recovery cohorts,45degree free range, fixedweight31.847506251391177. Standingcost10 and deferred EE/head-speed failures retained; original240Hz physics/30Hz policy,1024agents, all other settings unchanged. Optimizers/normalizer restored; two discarded full-batch validation updates passed65,536transitions with analytic per-frame loss checks. Measured23.42% of combined physical loss in this short check; historical coefficient retained rather than forcing30% dynamically. Production advanced164138 at early~6327transitions/s, new164128 backup independently readback verified SHA6b074a2226fbadfe54f0d6814a0fdef8c1db70eb0753b7f0a1850edb296be7ed. All20replay rows independently verify thigh angles/cost per frame; TB8042 includes loss/thigh_twist_excess. Locomotion unchanged on retainedsharedRTX4000Ada,$0.28/hour total. Pair guard manifest updated; both streams verified before releasing bounded setup lease. No new schedule or automatic next stage. Evidence Saved/MimicKitShared240/getup/step2-thigh-20261111; helper advance_getup240_step2.py.


**November11 step2 requested; scoped recovery restart in progress.** User authorized next reenactment stage: restore historical thigh-twist regularizer only (45degree free range, fixed31.847506251391177 coefficient), resume latest final stage1 checkpoint. Standing cost10, speed terminations still deferred,240Hz/30Hz, all proportions/settings retained. Existing sharedGPU and locomotion preserved. Latest save/download/persistent readback and full-batch validation required before verified launch. Helper advance_getup240_step2.py; evidence Saved/MimicKitShared240/getup/step2-thigh-20261111.

**November11 recovery reenactment LIVE and VERIFIED.** `20261111_051650_getup240_relearn_initial_spread_1024` PID64755 resumes ORIGINAL accepted161960_final (not degraded163860) with exact earlier successful initial-spread environment and agent settings, retaining240Hz physics/30Hz policy. Standing cost10; later thigh-twist cost and EE/head speed terminations deferred. Four discarded full1024 updates passed131072transitions. Production advanced161971 with optimizer/normalizer restored; early throughput6413/s. New161961 independently persistent-readback verified SHA1c5450083f2250dc15c9f11d0ffb5dc52c6be1eeae9cab1b844fcf02e731ca7d;20-row replayer and both TB8042 streams verified. Prior163860_final locally/persistently preserved. Regular locomotion remains unchanged and running on sameRTX4000Ada,$0.28/hour total. Existing pair/idle guards retained; manifest follows newPID. No new schedule or automatic stage escalation. Later objectives/configs retained for sequential review after relearning; current evidence confirms operation, not successful relearning yet. [Details](Docs/Shared240Training.md).

**November11 recovery reenactment launched; verification pending.** Run `20261111_051650_getup240_relearn_initial_spread_1024`, PID64755, original161960_final checkpoint on existing sharedRTX4000Ada. Exact earlier successful initial-spread objectives at240Hz: positionweight10, later thigh/EE/head rules deferred. Four discarded1024-world updates passed131072transitions; optimizer/normalizer restored and lateral tests pass. Locomotion uninterrupted. Pair manifest updated to newPID; setup lease retained until advancing production/backup/replay checks finish. No claim of learned recovery yet.

**November 11 successful-stage reenactment requested; recovery restart in progress.** User chose to repeat the earlier successful 60Hz learning setup instead of redesigning rewards. Restoring its exact initial-spread environment/agent configuration from checkpoint165232_final, using original accepted161960_final weights and existing240Hz physics. Standing cost10; later thigh-twist cost and EE/head-speed failures deferred. All other losses, lateral rules, starts, proportions, success/failure handling unchanged. Saving current recovery final checkpoint first. Locomotion/GPU preserved. No automatic stage escalation or new schedule; later settings archived for sequential reintroduction after recovery is learned. See Docs/Shared240Training.md and Saved/MimicKitShared240/getup/reenact-20261111. Launch not yet verified.

**November11 read-only learning investigation complete; production unchanged.** Current240Hz perturbed failure~99%, ordinary~75%, mean episode1.65ticks. Most recorded perturbed failures occur immediately; head speed is dominant. Fixed128-start original-policy test with current rules fails90/90perturbed at240Hz and89/90at60Hz, normal30/38both. Current163461 improves normal14/38 but perturbed89/90 and87tick1failures versus53original. Standing cost50 produces mean first-tick total10.445 versus failure100; delaying an eventual failure can cost more than ending immediately. This supports constraint/cost calibration, not a blocked KL guard or simply an incorrect physics frequency. Full evidence and limitations in [Shared240Training](Docs/Shared240Training.md), learning-audit directory. No settings, checkpoints, schedules or running trainers changed.

**November 11: both 240 Hz runs LIVE and VERIFIED.** Regular locomotion `20261111_022239_loco240_current_objectives_2048` PID54749 and recovery `20261111_022252_getup240_current_objectives_1024` PID54846 share the retained RTX4000Ada `d8zccivcc5kit1`, $0.28/hour total. User explicitly selected original240Hz checkpoints329638 and161960_final, preserving latest losses/terminations. Original native240Hz actuator/constraint path and archived skeleton assets restored; policy remains30Hz. No game/native integration edit. Slow-loco cleanly stopped and final80843 locally/persistently verified. Both new trainers restore optimizer/normalizer, advance, and independently verify new persistent saves; both20-row replays served byHTTP8021. TB8042 has both streams (58loco/53getup scalar tags). Full-batch four discarded updates passed per branch. Initial observed production~14.5kloco +6.6kgetup transitions/s, short windows not a long-run guarantee. Until-stopped controls active, setup lease released after verification, remote/local idle guards plus pair-exit guard54911 protect billing if either trainer exits. No capacity schedule needed: existing GPU reused. Current handoff: [Shared240Training](Docs/Shared240Training.md).

**November 11: original 240 Hz locomotion/get-up production launched; verification pending.** Both full-batch four-update checks passed (2048 loco,1024 getup), including current losses/failure rules. New runs20261111_022239_loco240_current_objectives_2048 PID54749 and20261111_022252_getup240_current_objectives_1024 PID54846 share retained RTX4000Ada d8zccivcc5kit1. Starting original329638/161960_final as explicitly selected; test updates discarded. Pair-exit guard54911 and independent idle guards active. Waiting for advancing steps, persistent backups and both published replays before declaring verified. See [Shared240Training](Docs/Shared240Training.md).

**November 11: return to original 240 Hz robots requested; validation underway.** User confirmed regular locomotion + get-ups, original 240 Hz starting checkpoints, latest losses/terminations retained. Slow-loco stopped cleanly at80843_final; local SHA and independent persistent readback verified. Reusing owned RTX4000Ada d8zccivcc5kit1 for both, no new allocation. Isolated packages restore original native actuator integration and exact archived assets, retain current objectives. No production launch claimed yet. Current handoff: [Shared240Training](Docs/Shared240Training.md).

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

**November10 stopped shared-run recovery complete.** User requested leave pod stopped. Downloaded latest persistent loco361166 SHA469e6735da460866cc63520c03fa72a5ee592ec0a3cca8fa430efb237ab33981 and getup184130 SHAb83b52910253eb11da13cc66b2d93ef1f89f18b7742538d344f6ee2f1c522116 to Saved/TrainingBackups/20261110-stopped; SHA/ZIP verified. Restored45loco and37getup missing checkpoint replay captures plus genuine saved episode/test_seconds and reward/test evaluation points into local run event streams. HTTP8021 verifies latest361166/184130 with20rows each. Full training loss/failure-rate event gap remains: checkpoint archives do not contain those events. No fabricated metrics, no pod restart. Per-branch stopped-history-recovered.json and stopped-recovery-latest.json receipts.

**November 10 09:02 CET: slow-loco velocity MSE x10 LIVE and VERIFIED.** Run20261110_085727_uefn_slowloco_physics60gamecap_velmse10_2048, PID30287, existing RTX4000Ada podd8zccivcc5kit1. Resumed latest63235_final (local plus independent persistent SHA6d8cdcee59e1f58c595235d02b7bb7d4184a63e4036825e93cd6b7723ab6a9fa). Both linear_velocity_mse and angular_velocity_mse multiplied10 after learned/legacy row weight selection, across all tasks/cohorts. Learned crawl weights1074.288732187655/40.26388073444957; legacy32.99295890273186/2.7135354813104584. Position/rotation weights, disabled-body exclusions, head3x/active-leg5x relative factors, dynamics, sampling and agent settings unchanged. Config field slow_loco_restored_curriculum.velocity_mse_multiplier=10; validated and migrated through existing resume path. No extra per-step computation beyond existing row multiplication.

Optimizer/normalizer restored, advanced63246 at16327transitions/s; new63236 checkpoint persistent hash independently verified. All8replay rows independently reconstructed for all four MSEs and actual rewards; row velocity weights verified10x. Local HTTP8021 publishes8current rows at63236; TB8035 shows08-57-27 disabled_curriculum_60hz scalars. Setup lease released after verification, exit/pod idle guards retained. Shared loco/getup untouched. Source archive SHA c07b6c61dc5e7d12e56c0fa726929d4c2c0e1073df403049d5558a69a127733d. Evidence Saved/MimicKitSlowLoco/velocity10-20261110/{checkpoint,source-changes,verified}.json and live-verification.json. Helper Labs/RoboticMotionAE/resume_slow_velocity10.py. No schedules.

**November 10: slow-loco velocity MSE x10 restarting.** Latest63235_final locally ZIP/SHA verified and independently read back from persistent storage, SHA6d8cdcee59e1f58c595235d02b7bb7d4184a63e4036825e93cd6b7723ab6a9fa. User requests both linear/angular velocity MSE x10 on all slow-loco rows. Added velocity_mse_multiplier=10 to restored curriculum, applied after learned/legacy row weight selection; position/rotation unchanged, existing disabled-body masks and head/active-leg relative weights preserved. Existing config migration validates the multiplier and carries it across checkpoint resume. Source archived/readback verified c07b6c61dc5e7d12e56c0fa726929d4c2c0e1073df403049d5558a69a127733d. Run20261110_085727_uefn_slowloco_physics60gamecap_velmse10_2048 launching on existingd8zccivcc5kit1; live verification pending. Shared loco/getup untouched. Bounded setup lease keeps GPU through restart; no schedules. Evidence Saved/MimicKitSlowLoco/velocity10-20261110.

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

**November 9 replay recovery and slow-loco validation update.** No production GPU is running; RTX 4000 Ada Community and Secure allocation attempts still report no capacity. The one-minute availability automation remains active. Shared60 restart pins remain loco339165 and getup166633. Do not confuse the failed 21:55 launches with running jobs.

The local bridge used to exit on a failure receipt before finishing a larger replay. It now drains final chunks, with bounded corruption retries. `test_bridge_final_replay.py` passed using a real three-chunk locomotion capture and its actual converter. Restored and HTTP-verified 20-row captures for locomotion339165 (walk/run/idle) and recovery166633 in the replayer. Shared relaunch verification now requires current-run replays from both jobs, correct motion coverage and the HTTP viewer response before releasing its setup lease.

Slow-loco is testing the frozen gameplay body angular-speed ceiling, 62.831851959228516 rad/s on all 23 bodies. The original captured passive hand reached374 rad/s before exploding; native training omitted this gameplay setting. Original native bounded-motor integration is retained; the failed free-implicit candidate is removed from the prepared package. The ceiling uses a parent-first generalized-velocity projection, preserving joint axes and root COM velocity; it is not a bit-identical Jolt stepping implementation. Independent 64-case CPU-FK projection checks pass. Full2048-world100-update local validation is still underway; do not launch before its pass and the exact packaged-source check. Clean52725_final remains the only slow-loco restart pin. Helpers: prepare_slow60_game_cap.py and relaunch_slow60_game_cap.py; evidence under Saved/MimicKitSlowLoco/physics60-20261109.

**November9 latest direction: retain capacity through active repair; capacity schedule enabled.** User requests one-minute RTX4000Ada retries, rejects higher-cost L4 alternative, and asks continued local testing. Automation find-rtx-4000-ada-capacity ACTIVE, one minute, cap$0.29/hour. Shared relaunch now holds a bounded20minute watchdog lease through startup/verification instead of releasing immediately after spawn; verified launch releases lease, pod-wide idle stop remains afterward. No production GPUs currently running. Provisioning manifest omission corrected. User also requires locomotion replays: failure evidence showed bridge exited on failure receipt with replay.part2097152/5312021bytes, while smaller get-up replay completed. Bridge now drains pending final chunks promptly before exiting; final conversion retries bounded3. Latest slow-loco packaged free-implicit candidate still rejected: full2048 test captured535.8rad/s at tick411 despite preliminary30update pass with another reset sequence. Testing converged smooth implicit equation locally; not deployed.


**November 9 storage recovery and billing protection — in progress.** User explicitly approves resuming verified persistent loco339165/getup166633 backups, each100updates before the inaccessible disk saves. Three current branches copied and SHA256/ZIP-verified locally under Saved/TrainingBackups/20261109; slow-loco clean52725_final retained. Deleted579redundant persistent intermediate checkpoint archives, freeing27,218,258,490bytes; every final, first/newesttwo distinct steps per run and locally referenced archives preserved. Receipts verified.json/cleanup-plan.json/cleanup-complete.json. UE5 checkpoints untouched.

Canonical shared60, slow-loco and generic launchers now install a pod-wide remote idle guard plus independent local fallback. Last live trainer exit stops its pod regardless of retain_allocation; one healthy co-resident trainer keeps its GPU. Startup leases bounded20minutes, no S3 dependency, full-disk receipt errors cannot suppress stop. Five guard tests pass. Replacement743uqk3aukg0z5($0.28/hour) actually exercised this: both resumed trainers failed their first checkpoint because the new provisioning helper omitted runtime-freeze.txt; idle guard stopped billing automatically. No continuation checkpoint accepted. Provisioning and prelaunch manifest assertion corrected; replacement now unavailable to restart, another RTX4000Ada attempt unavailable. Both approved runs still need successful relaunch. Original agvm1bwopoo431 retained with339265/166733 inaccessible; do not delete disk. No app schedules created.

Slow-loco diagnostic now reproduces the exact7678rad/s spike in CPU MuJoCo (~0.2% difference), confirming it is not merely the Warp motor-mask implementation. Official MuJoCo full-implicit Coriolis derivative integration backported in isolated diagnostic directory; four CPU/GPU parity cases pass (<2.6e-6relative acceleration error). Full2048-world local clean52725 test underway. No candidate deployed and no change to physicsfrequency, forces, caps, friction or curriculum. All paid slow-loco GPUs remain stopped pending corrected validation.


**November9 user stop — shared GPU found idle and stopped.** User screenshot identified agvm1bwopoo431, still named mimickit-runlr60-20261109-secure. Live audit found NO trainers and NO GPU compute jobs. Full-loco063318 failed339267 and getup084532 failed166735 on checkpoint backup errors about11.5hours earlier; retained-allocation/shared guard left pod RUNNING. Provider stop now confirmed EXITED; disks preserved. Slow-loco replacement os9hq6gzihbco4 already EXITED. Investigation halted at user request; no restart/schedule. Detailed failures/backups/checkpoint inventory in Saved/MimicKitShared60/idle-pod-stop-20261109.json. Prior journal entries claiming running are superseded.

**November9 requested direct native60 launch FAILED before first optimizer update; replacement stopped.** User explicitly demanded launch despite previous diagnostic. Actual production20261109_210757_uefn_slowloco_physics60native_2048 restored verified52725_final on replacementRTX4000Ada os9hq6gzihbco4 at$0.28/hr. At iteration52726, first32-tick rollout, native physics contained nonfinite values and health guard rejected the batch BEFORE PPO optimization. This is an actual NaN/Inf failure, not the finite-speed threshold (which was warning-only). No learned continuation checkpoint accepted. Replacement provider stop confirmed EXITED, retained disks preserved. Original clean52725 remains local/persistent verified; other shared60 trainers untouched. Native setup/curriculum unchanged; no gyro/damping/substep/integrator edits. Explicit launch authorization did not relabel failed preflight or disable nonfinite guard. Evidence physics60-20261109/direct-launch-failure.json and replacement-stop.json. Earlier diagnostic localizes instability to disabled-limb dynamics; other successful shared60 tasks are not proof that these passive-limb cases are stable. Root cause/fix still unresolved. Source archive backup cleanup freed463798807bytes via verified local copies of84oldsourceZIPs; no checkpoints/replays deleted.

**November9 native60 direct continuation LAUNCHED, startup verification pending.** Replacement RTX4000Ada os9hq6gzihbco4 $0.28/hr; run20261109_210757_uefn_slowloco_physics60native_2048 PID456, exitguard457. Restored clean52725_final via persistent download and SHA/ZIP verification. Local/remote source inventory verified at launch; source persistent SHA01c8c3cd1412813264470e7db6f5f291a66604d2251278043249465f501f0413 readback verified. Physics60Hz/policy30Hz,2048worlds, original curriculum/reward/agent settings and disabled-limb caps/friction. User explicitly demanded immediate production launch despite failed diagnostic; preflight stays failed, no false success receipt. Finite extreme-speed added alarm downgraded to one-time informative warning, no clipping/reset/substeps/gyro edits. Native nonfinite/storage failure guards retained. Persistent quota prevented source upload: no obsolete slow-loco replay archives or safely removable intermediate checkpoints remained. Archived84 old slow-loco source bundles locally (verified ZIP+SHA) before removing persistent copies, freeing463798807bytes; newest10sources/all checkpoints preserved. Cleanup receipts and local archives in physics60-20261109. TB8035/replayer8021 observers restarted for this run. Twenty-minute setup guard still active pending first actual updates/backup. Other trainers untouched.

**November9 direct native60 launch requested — replacement setup in progress.** User explicitly directs immediate launch with the established shared60 native setup. Retained afp0gy42twdg26 could not restart (host GPU unavailable); disk preserved. Replacement RTX4000Ada os9hq6gzihbco4 allocated SECURE at$0.28/hr. Resume remains verified52725_final, never stale52757. Preflight remains failed and is NOT relabelled passed; explicit dated launch authorization bypasses only the prelaunch requirement. Added finite high-speed diagnostic is warning-only, matching permissive request; nonfinite/storage checks remain. No physics/gyro/integrator/gain/cap/curriculum change from prepared native candidate. Twenty-minute setup guard active; launch/advancing verification pending. Other trainers and schedules untouched. Receipt physics60-20261109/direct-launch-authorization.json.

**November9 slow-loco60Hz NOT RESUMED — numerical blocker, owned pod stopped.** Latest user requires exactly the established shared60 native physics for gameplay, no gyroscopic/custom-force variant. Those experimental body-force additions were removed from prepared source/config and remote staging; no implicit-integrator backport or dependency upgrade was applied. Native contacts/PHAT-centered limits and existing bounded motor solve are prepared, with only necessary per-world cap masks/head-strength scaling and disabled-leg contact-friction adaptation. Full2048 preflight FAILED at policy tick18: limpR/world110/code7 (both arms and right leg disabled), peak generalized speed7678.10rad/s, disabled motor torque0 and cap excess0. Captured free-motion kinetic energy grew7132J->1251648J before constraints; solved result922087J. This supports a free-integration instability, not incorrect disabled torque; root cause/fix remains unresolved. Existing MJWarp3.5.0.2/Newton1.0.0 uses implicitfast but the bounded motor adapter advances the solved acceleration directly; current upstream full implicit has RNE derivatives, installed one does not. Do NOT silently substitute newer/full implicit, damping, armature, clipping, substeps or a changed curriculum under the user's same-setup constraint. The temporary original body-drag/gyro variant also failed (602rad/s by tick18) and is rejected.

Clean restart pin remains52725_final from20261109_074542_uefn_slowloco_shorttrace32_gae095_2048, SHA7f0ecedb481ab4074ea0a311396b3c04bc79e64344f8d2ab3b996fb96eb6c1da, verified localZIP/SHA and independent persistent readback. Local Saved/MimicKitSlowLoco/physics60-20261109/checkpoint_0052725_final.zip. The attempted custom60Hz branch20261109_095020_uefn_slowloco_physics60_2048 ended52757 and is stale: DO NOT resume its learned state. preflight.json now passed:false; active_run marked stopped_unstable with explicit clean checkpoint pin. Owned slow-loco podafp0gy42twdg26 stopped to prevent idle billing; retained disk preserved. Other shared60 pod/agvm1bwopoo431, trainers and schedules unchanged. No healthy60Hz launch claim. Diagnostics/source receipts and blocked.json under physics60-20261109; native-unstable-world.npz/native-model.mjb preserve exact diagnostic state, bodyforces-* names separate rejected variant. Relevant primary reference: https://mujoco.readthedocs.io/en/stable/computation/ (full implicit handles coupled Coriolis terms; not permission to change solver).

**November9 slow-loco native60Hz approved — validation underway.** User selected established native MuJoCo60Hz setup after the custom frequency-only trial spiked. Adaptation is isolated to slow-loco package: native bounded implicit motors retain per-world cap multipliers (disabled motors omit rows/produce zero torque; head-strength multiplier changes caps, not gains). Per-contact native friction is scaled once before contact constraints using min(body factors), preserving disabled-legs-only0.5 and arms1.0. Existing environment interfaces select these arrays for native or old custom engines. Same2048worlds,30Hzpolicy, no motion/reward/curriculum/noise/GAE changes. Original52725_final is the restart point, never attempted60Hz52757. Added peak-speed accumulation inside existing motor diagnostic kernel so a catastrophic finite spike cannot disappear between batch checks; no state clipping or artificial resets. Full2048 twenty-update validation tests torque caps/zero disabled forces, actual contact friction, finite/sensible velocities and curriculum; pending. Custom diagnostic stopped per selected direction. Other GPU/trainers/schedules untouched.

**November9 slow-loco60Hz initial watch caught instability — PAUSED FOR DIAGNOSIS.** Latest pre-change52725_final remains verified locally and in persistent storage. Frequency-only production20261109_095020_uefn_slowloco_physics60_2048 advanced32updates, but iteration52746 reported velocity losses in billions; next report recovered after resets. Old240Hz run55recorded points had max total11.72, linear1.385/angular1.025. Paused cleanly at52757; this attempted60Hz branch is diagnostic/stale, do not resume its weights. Ten-update finite preflight was insufficient: finite values do not imply plausible physics. Added physical-loss alarm to initial monitor; running bounded2048world reproduction from clean52725. Existing custom bounded motors, disabled-limb masks and friction retained; no solver adjustment chosen yet. Shared60 recovery/full-loco untouched; no schedule. Pod retained only under bounded active diagnostic window.

**November9 slow-loco60Hz transition — validation underway.** User authorizes latest resume and initial monitoring. Confirmed prior240Hz physics/30Hz policy, ~4997transitions/s on retainedafp0gy42twdg26. Existing slow-loco uses ContactTransferEngine bounded motors plus dynamic disabled-limb/strength masks; preserve this solver rather than replacing it with the separate shared60 native implementation. Frequency-only change sim_freq240->60, control_freq30 unchanged; allow60Hz in engine assertion and explicit resume migration, record actual replayphysics frequency. Motor/impulse and drag/contact calculations already consume timestep; no gain/cap or reward scaling. Latest52725_final safely saved, localZIP/SHA plus independent persistent readback verified: 7f0ecedb481ab4074ea0a311396b3c04bc79e64344f8d2ab3b996fb96eb6c1da. Full2048 ten-update discarded test pending, including actual disabled torque zero/caps, finite buffers/weights, exact reward and unchanged curriculum. Old source/config retained under Saved/MimicKitSlowLoco/physics60-20261109. Shared recovery/full-loco trainers untouched. No schedule created.

**November 9 thigh-twist loss LIVE and verified.** Recovery `20261109_084532_getup60_thightwist45_1024` resumed latest165232_final (3,776,200,704samples), local plus independent persistent SHA5654500321985089e98b4bacd17c39b62d56b0a10a637e6a88e070ae3a2d83dd. Same1024worlds, optimizer/normalizer restored; both locomotion and GPU retained. Both thighs, all normal/perturbed/plus recovery rows: mean squared axial swing-twist excess above45deg from anatomical model qpos0 neutral, measured pelvis-relative about each hip-to-knee axis. Fixed coefficient31.847506251391177, calibrated from65,536 full-batch transitions; independent repeat measured30.141% of combined physical loss. This is a calibration average, not a forced per-frame fraction; terminal payouts/phase loss excluded. Twenty-one synthetic swing/global-rotation/quaternion-sign boundary cases and exact screenshot165001/row9/frame26 pass (R58.8568deg,L26.4062deg). Full1024 two-update final validation finite with exact per-step loss checks. Actual production advances; latest backup independently readback; all20published replay rows independently reconstruct weighted loss from angles. Replayer8021 shows R/L axial degrees and weighted Thigh twist excess per frame; TB8041 includes loss/thigh_twist_excess. No new termination, physics, proportions, exploration or learning settings. Schedules remain PAUSED per user. Evidence getup/thigh-twist-{spec,example,tests,calibration,batch-calibration,validation,replayer-verified}.json; production-verified.json.

**November 9 thigh axial twist regularizer — checkpoint pinned, validation underway.** User requests loss beyond45degrees from neutral, calibrated to30% combined physical loss, per-frame replay values, latest resume. Exact165001/row9/frame26: right58.8568deg,left26.4062deg using pelvis-relative swing/twist decomposition about each hip-to-knee local axis, anatomical model qpos0 neutral (not lateral spread or global Euler angle). Apply both thighs to all recovery cohorts; squared excess in radians averaged over sides; fixed weight27.59676708779052 from10 recent replay sets/5630 post-initial frames, cohort weighted307/1024 normal and717/1024 perturbed. Calibration excludes terminal payments and phase supervision;30% is calibration mean, not forced per-frame ratio. Recovery stopped cleanly at165232_final, local and independent persistent SHA5654500321985089e98b4bacd17c39b62d56b0a10a637e6a88e070ae3a2d83dd verified; loco/GPU retained.21 synthetic angle/swing/global-rotation/sign tests plus exact screenshot comparison pass. New replay conversion independently verifies recorded weighted penalty from stored orientations and shows R/L angles. Full1024 two-update validation pending; no launch claim yet. User paused all schedules; monitor stays PAUSED. Evidence Saved/MimicKitShared60/getup/thigh-twist-{spec,example,tests,calibration}.json.

**November 9 long-trace reversal COMPLETE — VERIFIED RUNNING.** User requested removal of the trial and related schedules. Run `20261109_074542_uefn_slowloco_shorttrace32_gae095_2048` resumes latest checkpoint52180_final (SHA c0de529515194abcb77e85cfe65b1465573ca28ffda94cc2d3c97da94de3a7c7; independent persistent readback verified) with exact pre-trial32-step rollouts, GAE lambda .95 and gamma .99. Latest actor/critic weights, optimizers and normalizers retained; no rollback to52029. All other agent settings match pre-trial config; rewards, physics, terminations and adaptive sampling unchanged. Only agent YAML and explicit reverse resume compatibility modified. Full2048world two-update discarded preflight passed131072transitions; actual checkpoint migration passed. Production verified advancing52181->52184->52191, source inventory/model dimensions, sampler/masks, independent eight-row replay loss reconstruction and new persistent checkpoint SHA readback all pass. Until-stopped control released on retainedafp0gy42twdg26; no provider stop/newGPU. Singleton telemetry observers follow newrun; TB8035/replayer8021 HTTP200. Replay8rows/600s and2%steady-state budget retained (startup capture exempt). Pre-change52029 and latest52180 pins preserved. Review automation assess-long-trace-limp-learning deleted through app tool; no remaining schedules tied to this chat, unrelated shared60 monitor untouched. Receipts `Saved/MimicKitSlowLoco/shorttrace-20261109/{resume-checkpoint,gpu-tests,production-verified,verified}.json`.

**November 9 user-requested reversal of long-trace trial — preparing latest resume.** User rejected continuing the trial; restore exact pre-trial agent configuration (32 steps, GAE lambda .95, gamma .99), retain latest learned weights/optimizers/normalizers. Only agent config and explicit reverse migration changed. Retained owned pod afp0gy42twdg26; no allocation/provider stop. Graceful final checkpoint52180_final from longtrace run saved, persistent verification/preflight underway. Pre-trial rollback52029 remains pinned. Related automation assess-long-trace-limp-learning was deleted through app action; no other slow-loco/limp schedules found. Unrelated shared60 schedules/trainers untouched. Evidence/helpers: shorttrace-20261109, deploy_shorttrace.py, operate_shorttrace.py, test_shorttrace_remote.py. Do not claim relaunched until verification receipt exists.

**November 9 scheduled long-trace review (~two hours): recommend CONTINUE current settings and weights; hard limps remain unsolved.** Read-only review of run `20261109_053358_uefn_slowloco_longtrace128_gae098_2048`, 128 steps / GAE lambda .98 / gamma .99. Compared raw pooled episode counters in equal last-30-minute windows before the change and at review. Failure rates: vanilla limpL 25.04% -> 17.27% (1765/1587 episodes), vanilla limpR 17.82% -> 17.46% (1341/1346); dead-leg-only perturbed limpL 16.15% -> 12.72%, limpR 21.59% -> 12.64%; legless crawl 66.06% -> 59.82% (3489/3365). Hard moving limpL with one extra disabled arm remains 100% (6991/7301); both-arms-disabled limpL and limpR remain 100%. Moving limpR with one extra disabled arm improves 97.11% -> 93.22% (6091/5662), concentrated in one arm mask. All sampled hard-limp deterministic replay cases still fail (12/12); sampled limp-idles finish (20/20). These rotating captures are not matched-seed proof of change. Limp-idle failure counters improve across cohorts; no broad retention collapse detected. Zero failures in agonising motions with disabled terminations cannot establish quality.

The early overall episode-length jump is strongly affected by cumulative episode tracker startup; later interval means are broadly flat. Do not call this a breakthrough or attribute gains causally to the trace change: this is a single continuing run, with correlated episodes and changing adaptive allocations. Current recommendation is to retain the modest improvements and healthy state rather than restore 52029 or change settings again; continued training is not a guarantee of solving the hard limps. Critic loss ~471-539, finite reports through 52164, ~5.18k transitions/s, measured replay overhead 1.74%. No trainer, settings, GPU allocation, backup pin or unrelated run changed during this review. Preserve rollback 52029_final and previous source. Evidence: `Saved/MimicKitSlowLoco/longtrace-20261109/{scheduled-review,two-hour-summary,scheduled-review-replays}.json`. Scheduled assessment completed; automation pause requested separately.

**November9 early long-trace assessment (~96minutes), run unchanged.** User sees early jump then plateau. Verified episode/train_seconds maps to cumulative ReturnTracker mean since restart; ProgressAgent preserves trackers across outputs. Initial128step cohort has only short completed failures: first point2.729s/792episodes, next~9minutes5.761s/14855episodes, latest6.019s/159764episodes. Long10/20second episodes cannot be represented in first128tick point; later cumulative average becomes inert. Reconstructed interval-only mean from differences of cumulative sums/counts is mostly5.7-6.4seconds after startup (one5.04s interval), so plateau is also broadly real, not just smoothing. These aggregates additionally mix adaptive task shares and favor shorter episodes.

Raw pooled completed/failure counters, prior last30 versus trial last30: vanilla limpL25.0%->14.1% (1765/1550episodes), vanilla limpR17.8%->15.5%; limpL extra one arm100%->100% (6991/7372), limpL both arms100%->100%(7931/8399), limpR extra one arm97.1%->94.2%(6091/5845), limpR both arms100%->100%(7929/8253), leglesscrawl66.1%->58.1%(3489/3278). Smoothed per-mask-equal survival for hardlimps changes only: L2 3.18->3.27s,L3 2.88->2.95s,R2 3.61->4.02s,R3 2.84->2.96s. Counts are real episode totals but correlated/shared policy and varying starts; no causal claim for128/.98. No broad retention collapse in checked limp/idles; modest easier-task/crawl gains, no hard-limp breakthrough. First20/middle20/last30 checks show real Lvanilla/crawl gains after warmup and small gradualR2 change. Criticloss1006->482,clipfraction~.25-.28, finite advancing52140, ~5.18ktransitions/s, evaluation1.79% ofwall. Keep authorized two-hour review active; no config/GPU changes. Evidence longtrace-20261109/{early-analysis-data,early-analysis-summary,two-hour-summary}.json. Reports use smoothed survival but raw pooled failure percentages; distinguish these. Early check is not final scheduled recommendation.

**November9 exact replay physics check (no trainer stopped).** User questions tilted normal-back get-up at162801/world23/frame38.4. Recorded normal episode ends at42 (1.4s), leaving only0.12s after screenshot; completion is authored-clock success, NOT sustained standing. Mass-weighted COM projection within projected foot footprint by3.37cm at38 and2.87cm at42; at42 it is inside penetrating-corner support hull by2.02cm. Right-foot collider bottom -2.59cm at38/-2.75cm at42: real soft-contact penetration, not hidden pose projection. Reconstructed exact42pose in current native geometry to0.4micrometres. Same60Hz bounded-motor physics, intentionally zero initial velocities: motor-disabled head1.388->.583m in0.5s; zero-velocity targets topple within1s; no-floor COM matches semi-implicit gravity to0.7micrometres after1s. Motors onlyDOF6..39, free root untouched. This rules out freezing/gravity suppression in this diagnostic; DOES NOT test continued policy balance after clip end. Evidence getup/{tail-physics-report,tail-support-analysis}.json, helper check_getup_tail_physics.py. Both trainers remain advancing, monitor noalerts. Also fixed local replay reward validation for foot-contact failures with no extra cost (including coincident old failure costs), preserving strict rejection of altered rewards; full20loco rows published. Corrected current shared bridge geometry metadata to60Hz; no training physics/reward change from viewer fix.

**November9 shared60 correction COMPLETE — both production trainers verified.** Full locomotion `20261109_063318_loco60_full_footcontact_2048` resumes latest334564_final (local/S3 verified), all50 walk/run/idle motions, original perturbation and pushed-idle setup. Actual2048allocation:554normal moving,1291perturbed moving,103normal idle including pushed-minus,100perturbed idle. Foot-foot failure stays firsttick6; counters include it without adding a reward penalty. Full60Hz perturbations exposed nonfinite native direct-motor physics by tick3 (also without dispatch and with safe solref). Same recovery-proven original-gain bounded implicit motor integration plus safe solref passed20full2048discarded updates/1,310,720transitions and graph/eager done parity. Native contacts/limits, caps,60Hz/30Hz retained; no added damping/inertia/substeps/clipping. Recovery `20261109_062458_getup60_initial_spread_1024` resumes latest162500_final; from tick1 lateral angle/ankle separation above BOTH init and authored+5% fails; tick15 absolute cap remains. Both advancing with restored optimizers/normalizers and independent S3 backup readback. Replayer8021 now20rows each; full-loco walk/run/idle coverage HTTP-verified. TB8041 contains both current runs;8040 is the obsolete RunLR test dashboard. Five-minute monitor remains active; sharedagvm1bwopoo431 retained, unrelated slow-loco untouched. No new Jolt transfer claim. [Details](Docs/Shared60Training.md).

**November9 shared60 transition — get-up guard LIVE; full locomotion validation pending.** Recovery20261109_062458_getup60_initial_spread_1024 (PID7073) resumed latest162500_final, local/S3 SHA b98fedb8cb37f5376ddc688cbaf09b05752c5cec37e651f30199ea19838dd346. From tick1, either lateral measure above BOTH initialization and its authored+5% cap fails; tick15 absolute cap retained. Ten boundary tests, actual done-method failure/success/penalty test and2full1024updates pass. Production162501->162601 advancing; first new backup independently readback,20replays verified. Full-loco RunLR334564_final locally/S3 preserved. Full2048perturbed workload fails native direct motor integration at tick3, with/without optional dispatch optimizations and with/without safe solref. Testing recovery-proven bounded implicit motors with original gains on full locomotion; do NOT restart old RunLR test. SharedGPU retained; unrelated slow-loco untouched. Current handoff remains Docs/Shared60Training.md.

**November9 shared60 scope correction IN PROGRESS.** User explicitly requests full original locomotion, not the RunLR-only test. Old RunLR trainer stopped cleanly at334564_final; preserving latest checkpoint and sharedGPU. Restore original walk/run/idle and perturbation config from original329638 snapshot, retain60Hz/30Hz and tick6 foot-foot failure. Recovery remains running while preparing additional early lateral-spread failure: from first tick, either measure above BOTH its initialization value and authored+5% cap fails; existing tick15 absolute cap remains. No unrelated slow-loco changes. Do not restart the superseded RunLR-only run.

**November9 shared60 — RECOVERY FIX DEPLOYED, BOTH TRAINERS VERIFIED RUNNING.**
Recovery20261109_060325_getup60_implicit_motors_lateral5_1024, PID6148, resumes
latest verified162061 (local/S3 immutable). Restores original gains; native
positive timestep-safe solref and34 bounded implicit motor rows in native solve.
No custom PHAT projection/drag, added inertia, passive damping, substeps or
velocity clipping. Existing caps, 60Hz/30Hz, objectives, lateral limits and
cohort proportions retained. Exact captured divergent start677rad/s becomes
13.6rad/s withsame controls.250 discarded full1024world PPOupdates (8.192M
transitions) passed finite state/reward/weights, torque caps and motor-equation
checks; median2.750s/update, return-86.97->-55.23. This establishes tested
numerical behavior, NOT an indefinite stability guarantee or Jolt transfer.
Production162062->162092 verified, ~12.5ktransitions/s, normalizers/optimizers
restored. First new checkpoint162062 S3 independently readback SHA
5ae0d7eca5b27d37330f61a72b55cb524d76fe111a333ff3fdec6a66e5bf9d2d.
Latest sampled motor equation error0.000307Nm,88/450constraintrows, no direct
command leakage, maxjoint speed28rad/s. First measured normal failure2.85%,
perturbed85.93%; these are early windows, not final performance. Loco continues
uninterrupted334470/~26.6ktransitions/s on sameGPU, still vanilla RunLR-only.
Replayer8021 HTTP verified20 get-up rows (2normal,18perturbed/plus) at162062;
user screenshot was selected loco experiment. Edge auto-selection was blocked
because computer-use could not verify URL; no browser manipulation continued.
TB8041 has both current runs. Five-minute heartbeat monitor-shared-60-hz-training
ACTIVE; read-only monitor helper and history under Saved/MimicKitShared60.
No new allocation; retain sharedGPU. [Handoff](Docs/Shared60Training.md).

**November9 shared60 root-cause fix — VALIDATING, not relaunched yet.** Gain0.125
was only a mitigation. Captured a new fault from verified162061: CPU reproduces
GPU wrist divergence39->153->277->677rad/s; clearing warmstart does not fix it.
Direct solref bypasses timestep safety; stiff constraint kicks interact with
capped motors losing implicit damping. Candidate restores original gains,
timestep-safe constraints and bounded implicit motors within native solve.
No old PHAT projection/drag solver, added inertia, substeps or velocity clipping.
Analytic capped-motor oracle passes;64frozenstarts finite3seconds; matched
captured fault stays below13.6rad/s with same commands instead of677rad/s.
Full1024world250-update discarded validation underway, earlyupdates2.7-2.8s.
Latest162061 now locally SHA/ZIP verified as well as S3 verified. Locomotion
uninterrupted; no new recovery production launch yet. Five-minute surveillance
requested after fix. [Details](Docs/Shared60Training.md).

**November 9 long-trace trial — VERIFIED RUNNING.** Run20261109_053358_uefn_slowloco_longtrace128_gae098_2048 on retainedafp0gy42twdg26, resumed52029_final with128steps/lambda.98/gamma.99. Three advancing completed-update reports52030->52032->52034 (minute adaptive report emitted after optimizer supplies progress between10-update status writes). Independent eight-row replay reconstruction, unchanged rewards/physical conditions/sampling/masks, actor160/critic169, optimizer/normalizer restoration, source hashes and persistent checkpoint52030 SHA readback passed. Setup deadline released until stopped; no preflight process remains. TB8035 and replayer8021 HTTP200 and newrun listed. Replay budget target remains2%; initial exempt capture showed4.44% during short startup, admission delays later captures to respect steady-state budget; do not claim startup fraction<=2%. Rollback52029/source remain immutable and independently backed up. Assessment schedule assess-long-trace-limp-learning ACTIVE, first check two hours after creation; short prompt directs this document/assessment-plan.json and must pause after first review. No decision to rollback automatically, no new GPU or unrelated training changes. Receipts Saved/MimicKitSlowLoco/longtrace-20261109/{production-verified,verified,assessment-plan}.json.

**November 9 long-trace trial — LAUNCHED, verification pending.** User authorizes latest resume with128-step rollouts and GAE lambda.98, plus a two-hour assessment (continue, revert settings, or restore pre-change checkpoint). Gamma.99, rewards/penalties/physics/sampling, actor/critic weights and architecture, optimizers/normalizers retained; no critic reset/warm-up. Rollback pin52029_final SHA9b74d408d92a7b3367b82d270bce8964ea152bd039951df7978698c49c15eb53,52,482,537bytes: podZIP/SHA and independent S3 readback verified. Previous source/config preserved in Saved/MimicKitSlowLoco/longtrace-20261109. Full2048world2-update discarded GPU preflight passed524288transitions, finite weights/rewards; criticloss893->579, advantage std33.3->27.0, PPOclip.272/.266. Resume migration and all32groups/60tasks verified. Production20261109_053358_uefn_slowloco_longtrace128_gae098_2048 on retainedafp0gy42twdg26, trainer2521/guard2522; bounded20minute verification window due longer updates. Only prepared agent config and explicit train.py resume compatibility changed. Replay8rows/600seconds/2%budget retained. Other pod/trainers untouched.

**Two-hour review:** Read Saved/MimicKitSlowLoco/longtrace-20261109/assessment-plan.json. Run Labs/RoboticMotionAE/assess_longtrace.py with Saved/Robotics/env/Scripts/python.exe: lightweight orchestration, remote statistics, no local ML. Compare equal two-hour windows, first/last30minute per-task failure/survival/tracking cost and allocations; inspect completed counts and deterministic replay. Primary hard movinglimps with extra deadarms; retention vanilla/one-dead-leg limps, limp idles and learnedcrawl. Smoothed correlated estimates, not exhaustive success rates or causal proof. Overall averages confounded by sampling. Continue if useful hard-task gains without sustained retention regression; if broad regression/instability recommend restoring52029/oldsettings; if stable/no gain distinguish reverting settings on latest weights from rollback. State inconclusive evidence. No automatic settings change on review, no new GPU; report recommendation and pause schedule. Preserve rollback checkpoint/source during cleanup. Deployment helpers deploy_longtrace.py,operate_longtrace.py,test_longtrace_remote.py.

**November9 shared60 status correction — GET-UPS FAILED; LOCO STILL RUNNING.**
User asks whether it is behaving. Recovery gain0.125 production failed at162156
(195completed updates after161961 start) on nonfinite next_obs/reward in world330
at rollout index27, then obs/actions at28-31. Health guard rejected the batch
BEFORE PPO; no checkpoint promoted from it. Last backup162061 independent S3
readback reverified SHA983680ee5ce81d7c557e5f65543cdf9072a809f53b52868aa1f5f523a6445a86.
Evidence Saved/MimicKitShared60/getup/production-failure-162156.json. Eight-update
preflight was insufficient; do not claim gain0.125 solved stability. Recovery
failure curves were also poor: perturbed99.8-99.9%, normal around72% (initial75%).
Locomotion continued to333400 at38.2ktransitions/s; latest three fixed-suite
unarmed/drawn completion evaluations100% each. Same retainedGPU, no restart,
allocation or parameter change during this status check. Previous both-running
entry records launch verification only; this entry supersedes its current status.

**November 9 shared60 — BOTH TRAINERS VERIFIED RUNNING.** User authorized reducing
native velocity-servo gains until recovery training launches. Distal-only gain
reductions still failed CPU screening. All34 gains x0.25 passed64 frozen starts
but full1024-world PPO found one nonfinite trajectory on update2. All34 gains
**x0.125** passed8 discarded full-batch PPO updates (262144transitions), finite
observations/rewards/weights, tick14/15 lateral boundary and exact checks that
torque caps, inertia/masses, damping and contact/limit solref did not change.
No custom motor integration or added armature. Both physics60Hz/policy30Hz.

Recovery20261109_050957_getup60_gain0125_lateral5_1024 launched from immutable
accepted161960_final, optimizer/normalizers restored. Verified161961->161981;
about11.5ktransitions/s while loco shares GPU.1024rows:307normal/717perturbed,
154normal mid-motion starts; remaining870frame0. Front/back50/50, existing limp,
perturbed+, losses and penalties retained; lateral5% limits active tick15.
First production checkpoint161961 independently read back from S3 SHA
5c2680890aa0e61ee727afc1f1c645e01fd2e23d0b3f6ed7982532106370f845.
Loco20261109_045327_runLR60_footcontact_2048 remained uninterrupted and advanced
332980->332990, about28.9ktransitions/s at paired check, unchanged gains and
tick6 actual foot-contact failure. Its latest backup also independently verified.
Same retained agvm1bwopoo431 RTX4000Ada $0.28/h total, until stopped;
4979/20475MiB used, instantaneous GPU97%. Other slow-loco pod untouched.
TB8041 shows both runs and expected completion/failure cards, scoped bridges
and recovery replay verified. Original8040 retained. No Unreal/Jolt changes or
claim that the new gain profile has already transferred to gameplay.
Source base+verified gain overlays, preflight/production receipts and gain
screen saved under Saved/MimicKitShared60; [handoff](Docs/Shared60Training.md).

**November 9 pre-crawl checkpoint audit — historical evidence, no run changes.** User asks whether the last main checkpoint before isolated crawl had learned the currently failing limps. Found and freshly SHA/ZIP-verified local checkpoint20414_final from20261102_192728; SHA cd4e1569da103b8ab07e2cbd265e0b21415e41e138e0402b984a74837320f99f. Its archive contains its OWN final evaluation/replay at20414 (not merely prior20340 capture). Four recorded moving-limp cases with extra disabled arm(s) all FAIL: limpL cohort2 1.433s/cohort3 3.367s, limpR cohort2 3.600s/cohort3 2.100s. Earlier saved20340 also fails allfour at1.533-3.933s. Both limp-idles complete10seconds in all16 recorded cases across these two captures. Moving vanilla/one-disabled-leg cases mixed: final limpL both10s; limpR vanilla6.4s/perturbed5.433s. Thus hard extra-arm moving limps were already failing before crawl isolation; not evidence of a previously mastered skill lost only during that branch. These are selected deterministic starts/masks, NOT exhaustive success rates or a matched-init latest-policy comparison. No GPU tests, model changes or trainer interruption needed. Compact exact evidence Saved/MimicKitSlowLoco/pre-crawl-limp-audit-20261109/report.json; original checkpoint and source remain safe.

**November 9 shared60 — LOCO RUNNING, GET-UPS NOT LAUNCHED.** User confirmed60Hz
physics/30Hz policy for both on retained RTX4000Ada agvm1bwopoo431 ($0.28/h).
Run20261109_045327_runLR60_footcontact_2048 resumes locally/S3-verified332459_final,
SHA f3a7fe3390f18fb6c279cba9b99cbb17812c4db74f0e4a075bc0bb151f7155c6.
Actual foot-foot contacts cause failure from tick6, OR across two substeps,
no extra penalty. Full2048-world preflight passed; production332470->332610,
about37.7ktransitions/s, optimizer/normalizers restored, independent S3 readback.
TB8041/bridge live; original8040 and unrelated slow-loco8035/pod untouched.
Recovery161960_final with lateral limits prepared at1024worlds but60Hz test
becomes nonfinite bytick4. CPU reproduces GPU; saturated ankle/wrist motors
overshoot on tiny inertias. Four frozen starts finite0.5s at240Hz, allfour
diverge60Hz. Standard solref/full implicit/removing limits do not fix allfour;
disabling motors does. No gain/inertia/custom-solver changes deployed.
User now asks simpler method; gain retuning is untested. Keep get-ups stopped
until stabilization is validated; no discarded test checkpoint promoted.
[Shared60 handoff](Docs/Shared60Training.md); Saved/MimicKitShared60 contains
plans/checkpoints/receipts, getup/diagnosis contains model/states/traces/ablations.

**November 9 deeper limp audit — investigation only; trainer unchanged.** Current retention-sampling run still trains on afp0gy42twdg26. Approximately3.9hours/213 sampling reports show the persistent block is moving limps with one or both arms additionally disabled: failure94-100%, survival roughly28-40% of10seconds, despite about28% of all worlds. Vanilla and one-dead-leg limps improve modestly; limp idles are much better. All24 saved current-run hard-moving-limp replays failed in about2.6-2.9seconds on average:16head-sphere and8pelvis-sphere failures, no dead-limb floor penetration at initialization. These are real falls, not dead-limb termination masking errors.

One frozen checkpoint51830 diagnostic on the existing GPU (256worlds,512ticks,187.7seconds after imports, no optimizer steps; main trainer uninterrupted) produced132 completed hard-limp failures. Reward reconstructs as reciprocal four-MSE minus500 on failure to1.52e-5; failure bootstrap0. Critic predicts discounted start returns-204.2 versus observed-198.3 (bias-5.9, RMSE35.2); it has learned that these scenarios fail, so no evidence of the previous missing-critic-context problem. Limb flags arrive correctly and are not clipped. Passive wrist velocity channels clip relatively often, but root/torso observations are mostly intact; this is secondary, not an established root cause. Standing hard-limp support hip torque95thpercentiles52/71/105Nm versus400Nm caps, knee198Nm versus500Nm; knee cap reached<0.4% by hard group. One ankle axis does saturate, also in easier limps. These traces do not justify another hip/knee cap increase or constitute a general feasibility proof. Head-conditioned strength starts essentially100% and decreases after the head has already dropped20cm in23/24failed replays: possible recovery aggravator, not initial trigger.

Identified measurable credit-assignment weakness: production uses32-step(1.07s) rollouts, GAE lambda.95/gamma.99; hard failures typically occur around90ticks. Offline recomputation of the SAME trajectories,132failedepisodes/2640earlyframes, gives correlation of early advantage with realized complete-episode advantage .398 and sign agreement58.5% at32/.95;128/.98 gives.793/77.0% and lowers RMSE34.35->24.82. This is an estimator diagnostic, NOT a training improvement or causal proof; completed failed episodes only, correlated frames,256world mixture differs from production quotas. Bootstrap still propagates failures at32steps; it is not missing altogether. Recommend testing128steps/lambda.98 first, keeping gamma, rewards/penalties, physical settings and retention floors fixed. No such change/relaunch is authorized by this investigation request or applied. Main advanced51830->51870 during audit; routine replay overhead1.60%. No new GPU, local simulation/Torch or changes to other runs. Evidence Saved/MimicKitSlowLoco/limp-deep-audit-20261109; details in SlowLocoPolicy.md. Diagnostic and its CPU summarizer finished; no background audit remains.

**November 9 runLR60 — checkpoint330139 Jolt check, trainer uninterrupted.**
Latest verified save at test start downloaded/SHA+ZIP verified. Installed
production Jolt DLL at60Hz/30Hz policy passes63/64 ten-second authored-clock
tracking starts; paired CPU MuJoCo62/64. Jolt's miss is left foot27.1029cm at
tick14 against27cm, unarmedphase0.53125; MuJoCo fails different starts. Predicted
phase feedback separately runs19/19 starts for10seconds without falling (16fixed
plus3difficult), a running criterion rather than authored-sphere fidelity. Native
harness, not actual Unreal/NNE-world integration. Prepared matching ONNX locally;
old fixed2*pi export cap would clip this newer checkpoint's larger per-axis
commands. Saved bounds preserved. No gameplay changes, trainer/allocation
interruption; trainer330199→330639,36.7ktransitions/s at final check. Evidence
Saved/MimicKitRunLR60/jolt60/report.json;
[contract and reproduction](Docs/RunLR60FineTune.md).

**November 9 original runLR60 fine-tune — VERIFIED RUNNING.**
User confirmed60Hz physics/30Hz policy, latest original locomotion329638, vanilla
runLR only, no perturbations; assess zero-shot adjustments and demonstrate failure
before training. Separate RTX4000Ada agvm1bwopoo431 secured at$0.28/hour and must
remain allocated across tests/training. Slow-loco afp0gy42twdg26 untouched. Original
checkpoint local/persistent/pod SHA/ZIP verified. Frozen240Hz control passes64/64
ten-second episodes across32phases per equipment stance;naive60Hz fails64/64,
mean1.643s. Equivalent negative solref preserves original contact/limit stiffness
instead of refsafe softening at2dt:24/64 complete,mean5.219s. Motor gains/caps,
damping, action units and policy timing unchanged. Full2048world baseline34.7168%
/5.1067s; two finite discarded PPO updates, restored optimizers/normalizers, no
perturbed/idle/recovery rows or AE. Production20261109_032214_runLR_60hz_vanilla_2048
launched from untouched329638; verified329659->329689, about37.8ktransitions/s,
independent persistent readback of329639
SHA85ac2df89f1faecbb518ea42d11871866dafcad6489a4aa40e4f924b39285f3e.
Dedicated TB8040 has verified unarmed/drawn deterministic10s completion curves,
step0 frozen full-batch baseline, X=samples since this fine-tune;eval100updates,
training counters10updates. First100-update evaluation329739 reaches87.5% for
both stances, mean8.7604s versus full-batch frozen34.7168%/5.1067s. This is real
fixed-suite improvement, not full mastery. Latest329759 at37.86ktransitions/s.
Existing TB8035/slow-loco untouched. Scoped bridge live;
no automatic GPU shutdown/exit guard, retain until user stops. Capacity timer
unnecessary after allocation. Evidence Saved/MimicKitRunLR60;
[contract and next steps](Docs/RunLR60FineTune.md). No Unreal/Jolt60Hz transfer
claim or production integration.

**November 9 retention-aware sampling — VERIFIED RUNNING.** User confirms all scenarios are learnable and authorizes rethinking allocation for speed without forgetting, then latest-checkpoint resume. Supersedes the November 8 proposal to gate the hardest limps behind easier tasks. New sampler reserves 20% of worlds equally across the ten vanilla motions and 20% across all 22 perturbed motion/cohort groups, divided among their exact disabled-limb masks. The remaining 60% follows smoothed failure, survival deficit, bounded MSE tracking cost and regression from each scenario's historical best. No task is postponed at 100% failure. Preserve the moving-crawl/two-dead-leg priority multiplier of 2. Group allocation capped at 15%; integer rounding retains at least one world per exact scenario. All 60 exact scenarios/32 groups remain represented. Global quotas replace the rigid 10/30/30/30 split, updated each minute with 25% smoothing and applied only at natural resets; frozen replay worlds and incomplete/evaluation episodes excluded from evidence. Regression boosts and retention floors reduce forgetting risk but do not guarantee zero regression.

Only sampler/settings and its telemetry changed. All losses, termination, physics, limb rules, reference versus randomized starts, replay cadence (8 rows/600 seconds), and 2% evaluation budget remain unchanged. Latest 50729_final from 20261108_213558 saved and ZIP/SHA verified, including independent persistent readback: 5b525c16e6d89bb374881712e49738e70d512689a731a9af86ce04e6cc32328a. Pure-NumPy allocation tests passed 1,000 cases; actual-checkpoint 2048-world two-update GPU preflight passed 131072 samples, restored actor/critic optimizers and normalizer, unchanged rewards, all masks/boundaries/start types, reset-only reassignment and sampler state roundtrip. A final metadata-only correction makes motion totals reflect actual assignments; actual-method AST test passed. Run 20261109_004052_uefn_slowloco_retention_sampling_2048 launched on the same afp0gy42twdg26 RTX4000Ada at $0.28/hour. Do not allocate or stop the provider pod. Production verified 50730 -> 50740 with finite updates, independent eight-row replay loss/reward reconstruction, actor160/critic169 metadata, source hashes, sampler v2 state and independent persistent checkpoint SHA readback. Both deadlines released until stopped; subsequent live log advanced to update17 (absolute50747). Provider reconciliation confirms exactly one running GPU and all older pods EXITED. TB8035/replayer8021 HTTP200 contain the new run; replay gallery retains all60 variants/32 groups with original labels and historical provenance. Initial quotas617 vanilla/329 one-disabled/661 two-disabled/441 three-disabled, including208 moving-legless-crawl worlds; these change adaptively. Sampling speed/retention gains are not yet established by this short verification. Helpers deploy_retention_sampling.py, operate_retention_sampling.py and test_retention_sampling_remote.py; receipts Saved/MimicKitSlowLoco/retention-sampling-20261109. No Unreal changes or laptop ML.

**November 8 recovery lateral-limit fine-tune — PREPARED, NOT RUNNING (capacity).** User requested5% leeway on lateral thigh spread/foot separation, failure from episode tick15, accepted recovery checkpoint fine-tune on RTX4000Ada; explicitly answered duration "ad vitam" (until stopped). Exact shared maxima across both original clips give76.609805281deg signed outward thigh-angle sum and0.541700851m absolute ankle lateral separation. Both measured in pelvis frame (+Xforward,+Yleft,+Zup), independent of world orientation; first active tick15, strictly greater fails. Applies all normal/perturbed/perturbed+ recovery rows. Existing100 failure cost applied once, suppresses simultaneous success bonus; all other checkpoint settings/1024worlds/native MJ preserved. Geometry/SciPy parity, rotated-world invariance, grace/scope and actual done-method penalty/success precedence tests pass; originals remain valid. The demonstrated17tick sample exceeds only before15 and is consequently allowed, explicitly told user.

Accepted161960_final remains local/unchanged SHA0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b; persistent key present. Separate frozen package/state Saved/MimicKitRecoveryLateral; source uploaded with full SHA readback. Two allocation rounds across Community/Secure returned no RTX4000Ada capacity at<=0.28USD/hour. Provider reconciliation confirms NO recovery pod created or billing; separate slow-loco afp0gy42twdg26 remains RUNNING untouched. No schedule created. Helpers prepare_getup_lateral.py/getup_lateral.py/test_getup_lateral.py/deploy_getup_lateral.py in Labs/MimicKitTraining. Deployment is NOT GPU-tested yet. Next authorized retry: allocate/connect/provision/runtime/poll/launch with existing bounded local+remote guards, actual-checkpoint verification twice for advancing training, persistent readback and replay failure flags, observers, then release until stopped and verify advancement again. On setup failure stop only owned recovery candidate. Do not use slow-loco checkpoints or stale custom recovery finetunes. See Docs/MimicKitTraining.md.

**November 8 sampling audit — proposal only, live training unchanged.** Audited ~101minutes of current213558 run,93adaptive reports, last30minute outcome totals and nine current-run replay captures. Movinglimp cohort2 failed11275/11275 andcohort3 failed16876/16876; checked10cohort2/3replays fell in1.37-3.20s and crossed head tracking sphere (9/10) and/or pelvis sphere (2/10). Exact disabled body exclusions correct in these recorded boundaries. Last30movingcrawl2legs failure77.80%; one-disabled movinglimps25.74%; perturbedlimpidles12.48% with strong improvement versus first30. Vanilla limpL failure14.44%->51.36%,limpR10.57%->22.62% across first/last30windows; noise-free replay samples too sparse to attribute regression causally. Current sampler1+failure (max2), hard cohort quotas205/615/614/614, minute-local failure estimate, no per-mask aggregation or survival signal. Mean actual row shares last30: vanilla10.01%,crawl2legs8.39%,movinglimp2disabled9.40%,3disabled14.15%,movinglimp1disabled8.70%,perturbedlimpidles20.78%,otherperturbed28.57%. Agonising zero failures is by disabled termination, not mastery.

Proposed initial shares20/20/24/6/12/10/8% respectively; protect vanilla limpL7%,limpR5%,other eight1%each; prioritize one additional dead arm before both arms, keep hardest probes, preserve all eligible groups. Proposed exact-mask stats, rolling20minute failure/survival,5minute bounded reallocation, promote hardest limp sampling only after parent task completion improves. No losses/termination/physics or live allocation modified. Evidence Saved/MimicKitSlowLoco/sampling-audit-20261108/{training-window-summary,replays,limp-terminal-diagnostics,proposal}.json andlast30.csv. Robotics reference: leggedrobotics/legged_gym terrain curriculum increases/decreases difficulty according to progress; proposed percentages/thresholds are our untested choices.

**November 8 recovery comparison demo:** generated original front/back animation playback alongside one fresh randomized back-start rollout using accepted recovery pelvismax161960_final (3,668,983,808 samples), separate from original locomotion329638. Seed20261108 selected limp pose31 and uniform blend0.146152; back-frame0 pelvis orientation, zero starting velocities, exact collider floor correction at reset only. Configured native MuJoCo CPU240Hz/policy30Hz; first attempt reached the existing success reset at tick17 (0.567s), not a sustained-standing validation. Original animation targets unchanged. Viewer verified at frame0 and17 with working playback: http://127.0.0.1:8843/Saved/MimicKitIdleLive/getup-comparison-20261108/ . Helper Labs/MimicKitIdleLive/build_getup_demo.py; report/data/rollout saved beside viewer. No training, GPU allocation or Unreal change. See Labs/MimicKitIdleLive/README.md.

**November 8 cleanup and limp relaunch — VERIFIED RUNNING.** User requested preserving latest progress, removing intermediates and retrying. Independently downloaded/SHA/ZIP-verified49920_final locally (783c219b3dc6b8b2562f880192191b078d88af7661daa182fc7380581f13bdd8);49915 remains protected. Persistent cleanup removed one eligible archive35,151,100bytes, retaining the last two distinct steps per run, finals and pinned rollback checkpoints. No corresponding intermediates existed on the new replacement; old stopped disks untouched. Prior failure was setup deadline accounting, not a reported storage error. Retained25gk01p17tsx3w lacked host capacity; reconciled and allocated exactly one RTX4000Ada Secure afp0gy42twdg26 at$0.28/h. Provider confirmed all other pods EXITED. Recovered49920 to GPU and verified SHA/ZIP; CPU/migration plus actual2048world two-update preflight passed131072samples,32eligible replay groups, finite PPO, restored optimizer/normalizer, support-leg protection and perturbed-only random dead-limb starts. No policy/physics change beyond previously requested limp perturbation flag false.

Production20261108_213558_uefn_slowloco_limp_retry_2048 verified49921->49931, independent eight-row replay loss/reward reconstruction, actor160/critic169 metadata, adaptive cohort state and persistent checkpoint SHA readback. Fixed orchestration: bounded20minute setup, then one fresh10minute verification window after preflight, accounting for165second trainer shutdown reserve. Both local/remote deadlines released until stopped only after production verification. TB8035 contains21-35-58; singleton bridge/dashboard active. Fixed local replay ancestry traversal to skip a parent that saved before producing any replay, while preserving actual incompatible-curriculum boundaries; current gallery60variants/all32eligible groups, source labels preserved. Only local replayer restarted. Eight-row/600second cadence and2%evaluation budget retained. No automation remains. Training journal/topic only; no Unreal changes. Evidence Saved/MimicKitSlowLoco/limp-relaunch-20261108 including cleanup,production-verified,verified,final-provider-status,replayer-gallery; helpers deploy/operate/test/replace_limp_retry and cleanup_limp_retry.

**November 8 limp restart attempt — STOPPED, NOT VERIFIED RUNNING; timer deleted.** Secured one RTX4000Ada `25gk01p17tsx3w` at $0.28/hour (Secure), preserving original6rizfvjruhfird EXITED. Provider cold image pull consumed about9minutes. Recovered49915 directly from persistent storage and verified SHA/ZIP; runtime cache restored. CPU/migration passed. First full2048world GPU test exposed only a test assertion subtracting a disabled hand's null radius; corrected to require null for disabled hands, reran full two-update test successfully (131072samples; all32groups, support-leg protection, vanilla reference pose/velocity and perturbed dead-limb randomization, finite PPO). Production20261108_203226_uefn_slowloco_limp_perturbations_2048 launched from49915. Setup window was explicitly extended once for bounded six-minute verification after preflight success (receipt verification-deadline-extension.json). That launch accounting was still wrong: trainer reserves165seconds before the pod deadline; it exited normally at49921 after saving49920_final, before the second status/replay verification. No NaN/crash was observed. Local watchdog subsequently stopped the pod; provider EXITED and GPU billing stop confirmed19:37:58UTC.49915 remains the approved safe resume.49920_final backup reported SHA783c219b3dc6b8b2562f880192191b078d88af7661daa182fc7380581f13bdd8, not independently re-read after stop; do not substitute it without user direction. Fixed deployment admission gate from180seconds to480seconds to account for trainer reserve plus startup/advancement/verification. Deleted capacity automation as an unresolved setup failure; no automatic retries remain. Next retry should reconcile/restart this prepared retained candidate, use a fresh bounded setup window, same approved49915 and source, reuse only valid verified receipts, and complete production verification before releasing deadline. Evidence Saved/MimicKitSlowLoco/limp-perturbations-restored-20261108/{gpu-tests,setup-outcome,verification-deadline-extension}.json. Source/settings unchanged except requested vanilla-limps flag false. No Unreal changes.

**November8 idle push lab updated to latest original locomotion:** user explicitly
selected original walk/run/idle, excluding newer slow-loco/disabled-limb branch.
Persistent run listing and latest manifest identify329638,14,561,116,160samples,
saved October31 00:35Warsaw from20261030_190537. Existing local checkpoint matches
persistent SHA92db8d1861390fe1dcbbe018ba055c4b56dfdcfe7ce04765417b2a0fe1e84f6a;
no checkpoint download/GPU allocation. Immutable snapshot under
Saved/MimicKitIdleLive/snapshots/20261031_003531_loco329638 selected by active.json;
old122776 retained. Matching source4bd92ddaaa7b, checkpoint configs/normalizers,
motor caps and native physics retained; one-agent allocation/inference adapter
avoids training-only cohort/optimizer hooks. Added production body-velocity
reconstruction; independent MuJoCo COM Jacobians agree within1.553e-6 for both
equipment stances.90-tick push smoke and both stance checks pass. Live8850 API
confirms329638,15bodies, paused tick0 with no ticking while paused. Training/cloud
and Unreal unchanged. [Lab handoff](Labs/MimicKitIdleLive/README.md); evidence
Saved/MimicKitIdleLive/latest-audit-20261108.

**November 8 capacity timer ACTIVE.** User explicitly requested one-minute GPU checks and automatic resume49915 with limp perturbations. Created thread heartbeat `resume-limp-perturbations-on-rtx-4000-ada`, every minute. Concise prompt delegates to SlowLocoPolicy.md, which records exact checkpoint/config, one RTX4000Ada <=$0.28/hour, duplicate reconciliation, bounded setup/preflight/backup/telemetry requirements and pause after verified launch or unresolved setup failure. Supersedes “no timer created” in the preparation entry below. Stay quiet while capacity unavailable; notify verified launch or actionable failure.

**November 8 limp perturbations restored in prepared package — NOT RUNNING, GPU capacity unavailable.** User says vanilla limps learned and requests perturbations again and resume latest. Only runtime configuration change is `slow_loco_vanilla_limps:false`; retain `slow_loco_random_perturbed_dead_limbs:true` and legacy random-all flag false. This restores all four limp motions to the original vanilla/one/two/three-disabled cohorts, protecting their supporting leg, with prior perturbed losses/termination/500 failure penalty and random dead-joint starts. Vanilla starts remain complete reference pose/velocity. Adaptive sampling, crawl rules and bonus, friction, other settings unchanged. Provider showed retained pod6rizfvjruhfird EXITED; restart failed with no host GPU capacity. One replacement attempt at <=$0.28/hour failed in both Community and Secure; no replacement allocated, old pod/disk preserved. Persistent listing confirms latest49915 (35,066,150bytes), SHA from previously verified backup1b7eb79b3338dd228b331e087c577538c358264f55a83a595f72ce3f51436ec0; HEAD size rechecked, no local checkpoint download. Corrected package uploaded/readback SHA c2356216a2bca24db6e43b4cdc50c410f8d82ba8b19f031f7b8cd101abf2ba99. New helpers deploy_limp_perturbations.py, operate_limp_perturbations.py, test_limp_perturbations_remote.py and replace_limp_perturbations_pod.py prepared; Python compilation passed, actual GPU preflight remains REQUIRED before production. Evidence Saved/MimicKitSlowLoco/limp-perturbations-restored-20261108. No new automation created. Next: reconcile pods, restart retained pod or allocate exactly one matching replacement; bounded20minute setup watchdog, recover49915 directly from persistent storage to GPU and SHA/ZIP verify, stage package and run full2048world actual-checkpoint two-update preflight; then launch/verify advancing statuses, production replay, persistent backup and release watchdog. Replacement starts with no progress-preflight/package: seed it from source archive before operate stage. Do not invoke graceful-save helper on the already stopped old run; use the recorded49915 receipt after independent recovery verification.

**November 8 correction: vanilla starts must remain reference — VERIFIED RUNNING.** Supersedes the random-ALL-dead-limbs initialization in the preceding consolidation entry. All four limp motions are temporarily vanilla, so none may receive randomized dead-limb poses or zeroed reference velocities, including after adaptive reassignment. Every vanilla row initializes its complete joint pose and velocity from the reference motion; its mandatory disabled limb remains unpowered and excluded from MSE/termination with existing friction. Only effective perturbed rows use randomized dead-limb starts. Configuration: `slow_loco_vanilla_limps:true`, `slow_loco_random_all_dead_limbs:false`, `slow_loco_random_perturbed_dead_limbs:true`. Sampler override includes `perturbed_only` and resets stale failure statistics. Full actual-checkpoint 2048-world, two-update preflight passed 131072 samples, repeated reference-pose/velocity comparisons, adaptive reassignment, perturbation masks and checkpoint state checks. Saved checkpoint47205_final, SHA81c6f5d555870f46e62bd369f0c0b17e461bfb5ecc083f7efb43ef4245c8cd00, with independent persistent readback. Resumed `20261108_082119_uefn_slowloco_vanilla_reference_init_2048` on retained pod6rizfvjruhfird; verified47206->47216, finite training, independent production replay reconstruction, optimizer/normalizer restore and persistent backup. Setup watchdog released until stopped. Replayer inheritance now rejects incompatible randomized vanilla captures; current scenario menu also excludes inactive perturbed limps. No new GPU or local checkpoint download. Existing eight-row/600-second replay, 2% evaluation budget and all other settings retained. Helpers `deploy_vanilla_reference_init.py`, `operate_vanilla_reference_init.py`, `test_vanilla_reference_init_remote.py`; evidence `Saved/MimicKitSlowLoco/vanilla-reference-init-20261108`.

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

This is the handoff for standalone policy/AE training, datasets, loss experiments,
Runpod/Kaggle jobs, checkpoint storage, TensorBoard and training replayers.
It is separate from [the Unreal/game journal](ProjectJournal.md). Established
Unreal-linked game labs, native integration, PHAT saves and Blueprint/runtime
contracts remain there. Training-only work must not append to ProjectJournal.md.

## Current handoff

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

**November 4 — local locomotion transport cleanup only:** recycled141,478,318
bytes from `leg-losses-20261028/transfer/` and `source.zlib`. Concatenated
checkpoint chunks exactly match preserved-latest's0269465_final.zip; source
chunks/decompressed zlib exactly match the retained source.zip. Both complete
archives passed ZIP CRC verification. All checkpoints, source packages, datasets,
replays, performance evidence and handoffs remain. Learner/cloud/TensorBoard/
observers untouched. All bin hashes verified; bin not emptied. Exact retained
paths/hashes/receipt: `Saved/StorageCleanup20261104/`.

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

**November 3 local observer memory reduction (side chat).**
Local bridge/dashboard/TensorBoard supervisor and Stepper replayer now set
OPENBLAS_NUM_THREADS/OMP_NUM_THREADS/MKL_NUM_THREADS/NUMEXPR_NUM_THREADS=1 before
numerical imports. Fresh import A/B: bridge private commit758->51MB, dashboard
390->37MB. After local service restart and real replay/telemetry requests:
bridge937->165MB, dashboard471->112MB, TensorBoard435->76MB, replayer407->37MB.
These are private committed memory, not physical RAM freed; live totals fluctuate.
Existing singleton observer launcher used; one worker per service. GPU trainer,
source package, rewards, current main-chat preflight and provider untouched.
TB still selects the same newest10 directories (8 currently contain scalar tags),
jiggle card works; replayer serves24459 and44 historical captures; bridge download
counter advanced3.08->8.50MB. Rules live in local entrypoints so future launches
inherit them. Bodyflip/Throw and Claude jobs untouched. Evidence/backups:
Saved/MimicKitTraining/local-memory-20261103/. Replayer entrypoint is
C:/Users/singerie/Documents/Cursor/stepper/training/rollout_debug_viewer/server.py.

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

**November 3 jiggle weight matched to an episode termination cost — VERIFIED RUNNING.**
User clarified comparable to500 termination points OVER AN EPISODE, not per tick.
Latest available capture22905: seven complete300tick rows cost107–208 total at
coefficient2. Increasing coefficient to9 (4.5x), retaining cap5, scores mean502.37,
median505.01 on those same rows. This is a fixed calibration, not automatic cost
normalization: better movement should cost less. Six-frame detector/tolerances,
all other reward/physics/termination/settings unchanged. Reference scores remain0;
independent CPU reconstruction, rigid-transform and partial-reset checks passed.
Only package pipeline/crawl_jiggle.py changed. Resumed latest22938_final, locally
downloaded/persistent SHA148985e78765711b00f0f9b57dc59db57cc76fdfdcbdd397bfab43bccf7bc267,
on retained pod9snbu59mla2xcd. Run20261103_081246_uefn_slowloco_disabled_curriculum_crawl_jiggle_2048,
trainer10346/guard10347. Verified22939->22949,1,504,051,200samples, optimizer/normalizer
restored, coefficient9 in8 independently reconstructed live replays, persistent
checkpoint readback hash verified and setup deadline released to until-stopped.
TB new08-12-46 penalty card live (1.535 mean/tick at22949); replayer22939 published.
No extra GPU/physics/other reward changes. Helper deploy_crawl_jiggle_episode500.py; receipts
Saved/MimicKitSlowLoco/crawl-jiggle-episode500-20261103/.

**November 3 crawl jiggle replacement — VERIFIED RUNNING.**
Latest user instruction explicitly supersedes the earlier21779 restart preference:
resume LATEST after replacing the additive forward bonus with a harsh multiframe
hand-jiggle cost. Current isolated both-passive-leg crawl scope retained.
Candidate uses6ticks/0.2s velocity cancellation on both hands: pelvis-relative
translation in world axes plus world angular motion, constant motion unpenalized.
Tolerance .05m/s and1rad/s; normalized squared excess, coefficient2, cap5 per tick,
subtracted outside exp(-pose_loss). First5samples warm up, per-world reset clears
history; no cross-episode leakage. Four known bad clips score3.62–4.19 mean cost;
their recorded references score0. CPU independent NumPy/Torch, partial reset,
translation and yaw checks pass. Full2048 GPU preflight passed36864 boundaries,
three resumed finite updates and independent eight-row reward reconstruction at
the initial stronger cap10. Final cap5 passes the same CPU reconstruction and
keeps worst discounted nonterminal cost <=500 (gamma .99). Actual final-cap5 run
verified advancing22803->22813,1,495,138,304samples; eight live replay rewards
independently reconstruct, forward bonus0, new cost active. Persistent checkpoint
readback hash verified and setup deadline released to until-stopped.
Run20261103_074137_uefn_slowloco_disabled_curriculum_crawl_jiggle_2048,
same retained pod9snbu59mla2xcd; trainer9488/guard9489. Resumed latest22802_final,
downloaded locally and SHA verified80049e3abd635959a65017bff71f45111bbb654443636168c3b92da6208cec6a;
optimizer and normalizer restored,160inputs unchanged. No new GPU allocated.
TB reward/crawl_jiggle_penalty displays fresh4.479 at1,495,138,304samples. Replayer
8021 publishes22803 and displays six-frame penalty/total reward; local converter
and dashboard mapping updated. Singleton observer refresh, no duplicate services.
Receipts: Saved/MimicKitSlowLoco/crawl-jiggle-20261103/; helper
Labs/RoboticMotionAE/deploy_crawl_jiggle.py. Physics, termination,55cm pelvis
sphere/200tick recenter and5-minute replay cadence remain unchanged.

**November 3 passive wrist damping probe — not deployed.**
Installed-Jolt diagnostic, frozen checkpoint22054, same recorded frame150 starts,
80ticks at30Hz/240Hz physics, both leg motors off, current motor caps unchanged.
Added separate implicit isotropic wrist/forearm viscous coupling tau=-c*relative
omega (no pose spring/world drag); independent two-inertia decay selftest error
1.12e-8rad/s. Row0 c=0/1/5/20/100Nm*s/rad travels50.34/50.59/49.47/46.06/54.65cm.
At c20 across rows0/2/5/7 wrist angular-velocity-change RMS falls57–66%, but
88–92% of forward travel remains and shoulder changes scarcely decrease.
At c100 row0 wrist changes fall79%, while hand translation cancellation increases
and forward travel increases9%. Wrist damping alone does NOT eliminate vibration
propulsion; the hand still oscillates through the rest of the arm. Ordinary
viscous damping also resists legitimate wrist motion; no retraining benefit claimed.
Eleven small single-threaded local probes completed; no extra GPU, production
source/settings, trainer or checkpoint changes. Scripts test_crawl_wrist_damping.py
and summarize_crawl_wrist_damping.py under Labs/RoboticMotionAE; complete traces,
results, physical selftest and comparison.png under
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

The following state was last verified on November 2, 2026. This documentation
move on November 3 did not poll, stop, restart or modify training. Check live
receipts/provider state before operational actions; old PIDs are not proof of life.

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

## Routing and maintenance

- Start here for training work, then read the relevant current topic:
  [MimicKit training](Docs/MimicKitTraining.md),
  [slow loco](Labs/RoboticMotionAE/SlowLocoPolicy.md),
  [motion AE](Labs/RoboticMotionAE/README.md), or
  [crawl training](Labs/CrawlTraining/README.md).
- Keep this current handoff concise. Put detailed procedures and evidence in
  topic docs/receipts; preserve superseded work as explicitly historical entries.
- Only add an Unreal-journal note when actual Unreal integration, assets,
  Blueprint wiring, runtime/build state or a native compatibility contract changes.
  Link the training evidence rather than copying operational logs.
- Preserve the latest user instructions, protected checkpoints and unrelated
  workloads. Historical launches, approvals, timers and RUNNING labels below
  are evidence, not current authorization or proof that a process is still active.

## Historical entries moved from ProjectJournal.md

Moved intact on November 3, 2026, retaining their original order and wording.
The current handoff above supersedes their old status/authorization claims.
Original root-relative links still resolve because this journal is at repository root.

<a id="training-entry-0020"></a>

**November 2 user HOLD — KEEP CURRENT TRAINING RUNNING UNCHANGED.**
User withdrew the pending restart: "wait maybe it's learning ... dont do it".
No stop command was issued and no requested friction3x, elbow150Nm or five-minute
replay changes were applied. Read-only check confirms trainer1276 running,
iteration20616 /1351155712samples; no stop.request or finished.json.
Leave current220414 run/source/settings unchanged. Those requested changes are
ON HOLD, not authorized to deploy while the user watches learning. Extra trial
queue remains cancelled. Receipt: crawl-traction-20261102/user-hold-status.json.

<a id="training-entry-0021"></a>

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

<a id="training-entry-0022"></a>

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

<a id="training-entry-0023"></a>

**Slow-loco forward-bonus follow-up, November 2 — analysis only, stall persists.**
Checkpoint20240 full2048-world128tick no-update probe confirms bonus reaches PPO.
Two-passive crawl after first second:2.16cm/s, pelvis22.3cm, upper commands about
half the working one-leg cases. Only77/2048worlds target this task. Current bonus
dominates pose reward but not the scale of failure-related learning signals.
Zero-clipped bonus has a rocking loophole: +/-10cm/s equal-time motion can earn
positive reward with no net displacement. This is not proof of exploitation.
Recommend isolated signed-net-progress/focused stable-start crawl test; no new
reward/curriculum change deployed. Main20310,412 production hashes unchanged,
probe complete. See current SlowLocoPolicy.md and crawl-forward-followup-20261102.

<a id="training-entry-0024"></a>

**Slow-loco separate crawl-speed reward, November 2 — VERIFIED RUNNING.**
User approved dominant movement reward only for perturbed moving crawl with
both legs disabled. Add0..5 speed-matching bonus outside exp(-pose/tracking loss),
target cycle-average23.376cm/s; zero at rest, lower for lateral/overspeed. Existing
0..1 imitation reward and500 failure penalty retained. Other rows unchanged.
Full2048 preflight:36,864 boundaries, three finite resumed PPO updates and33
independent replay reconstructions pass. Latest20039_final preserved locally
and persistent, then SAME retained RTX4000Ada podvpv6saq7zyooak resumed run
20261102_192728_uefn_slowloco_disabled_curriculum_crawl_forward5_2048.
Live20040->20050 verified, optimizer/normalizer restored, persistent readback
passed; until-stopped released. TB19-27-28 now has reward/crawl_forward,
crawl_pose and actual/target speed cards; replayer includes separate bonus.
Details and receipts: Labs/RoboticMotionAE/SlowLocoPolicy.md and
Saved/MimicKitSlowLoco/crawl-forward-deploy-20261102/. Previous stall/capacity
audits below are historical evidence; reward change is now active.

<a id="training-entry-0025"></a>

**Slow-loco two-passive-leg stall audit, November 2 — analysis only.**
Checkpoint19886,96 isolated worlds/256 ticks, training noise/reset path, no
learning updates. One-leg-disabled crawl moves28.5–30.5cm/s; both-disabled3.84
against23.38cm/s target. Position+rotation is97.6% of both-disabled mean loss;
exp(-loss) median reward2.09e-6,81.3% of transitions below0.001. Forward-speed
correction barely improves reward. COM permits2.45cm/s;80cm/130tick sphere
can admit ~4.4–6cm/s. Penalty500/zero bootstrap is applied; critic predicts
large failure cost. Arms enabled/commanded, passive legs zero torque and
excluded loss/termination, reference clock correct. No production changes.
Recommend testing separate dense progress reward outside pose exponential,
scoped to both-passive moving crawl; not deployed or proven learning fix.
Main advanced19986/1309868032samples;412 production hashes unchanged; probes
finished. Detailed evidence/limitations in Labs/RoboticMotionAE/SlowLocoPolicy.md
and Saved/MimicKitSlowLoco/crawl-stall-audit-20261102/analysis.json.

<a id="training-entry-0026"></a>

**Slow-loco upper-body capacity audit, November 2 — analysis only.**
Current upper-body caps can support and perform an arm-driven pull with both
legs at zero torque: one isolated matched-start test moved COM17.15cm/pelvis24.61cm
without torso/head/pelvis floor contact. Doubling shoulders gave17.73cm COM;
doubling all upper-body caps destabilized that controller. This does NOT prove
sustained target-speed legless crawl or arbitrary passive-leg initialization.
Rear-biased loading/contact coordination is a stronger current suspect than
a blanket torque shortage. Source/settings unchanged (412 remote hashes), no
GPU allocated; all scratch probes exited, main2048 run verified advancing19816.
Details, limitations and full trial evidence in the current
[SlowLocoPolicy](Labs/RoboticMotionAE/SlowLocoPolicy.md) capacity-audit section.

<a id="training-entry-0027"></a>

**Slow-loco moving-crawl legs-only, November 2 — VERIFIED RUNNING.**
Latest18485_final locally/persistently preserved. Same retained RTX4000Ada now
runs20261102_140858_uefn_slowloco_disabled_curriculum_crawl_legs_only_2048;
18486->18496 verified, optimizer/normalizer restored, persistent backup read back.
Moving crawl always keeps both arms enabled: perturbed one leg at90% speed or
both legs at50%; vanilla unchanged. Crawl-idle/other motion masks unchanged.
Global10/30/30/30 quotas retained; crawl's cohort3 redistributed to other7motions.
33live replay cases verified.130tick crawl spheres and500/100 penalties retained.
Until-stopped released. TB14-08-58. See current
[SlowLocoPolicy](Labs/RoboticMotionAE/SlowLocoPolicy.md) and crawl-legs-only receipts.

<a id="training-entry-0033"></a>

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

<a id="training-entry-0034"></a>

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



<a id="training-entry-0067"></a>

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

<a id="training-entry-0068"></a>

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

<a id="training-entry-0069"></a>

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

<a id="training-entry-0070"></a>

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

<a id="training-entry-0071"></a>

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

<a id="training-entry-0072"></a>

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

<a id="training-entry-0073"></a>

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

<a id="training-entry-0074"></a>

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

<a id="training-entry-0075"></a>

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

<a id="training-entry-0076"></a>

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

<a id="training-entry-0077"></a>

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

<a id="training-entry-0078"></a>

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

<a id="training-entry-0079"></a>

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

<a id="training-entry-0080"></a>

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

<a id="training-entry-0081"></a>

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

<a id="training-entry-0082"></a>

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

<a id="training-entry-0083"></a>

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

<a id="training-entry-0084"></a>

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

<a id="training-entry-0085"></a>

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

<a id="training-entry-0086"></a>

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

<a id="training-entry-0087"></a>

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

<a id="training-entry-0088"></a>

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

<a id="training-entry-0089"></a>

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

<a id="training-entry-0090"></a>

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

<a id="training-entry-0091"></a>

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

<a id="training-entry-0092"></a>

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

<a id="training-entry-0093"></a>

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

<a id="training-entry-0094"></a>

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

<a id="training-entry-0095"></a>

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

<a id="training-entry-0096"></a>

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

<a id="training-entry-0097"></a>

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

<a id="training-entry-0098"></a>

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

<a id="training-entry-0099"></a>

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

<a id="training-entry-0100"></a>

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

<a id="training-entry-0101"></a>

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

<a id="training-entry-0102"></a>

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

<a id="training-entry-0103"></a>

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

<a id="training-entry-0104"></a>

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

<a id="training-entry-0105"></a>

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

<a id="training-entry-0106"></a>

**October31 contact-viewer playback freeze fixed.**
First RAF timestamp could precede performance.now() recorded by the Play handler,
producing a negative time/frame index and aborting draw. Clock now initializes
from the first RAF callback, elapsed time and sample indices are nonnegative,
and looping uses positive modulo. Clip changes/scrubbing reset the clock. Space
is captured once (no key-repeat toggling); button and Space verified in browser,
including pause/resume with button focus and last-frame wrap to frame0.6.
Source contact_viewer and served contact-cleanup-20261031 assets synchronized;
view.js?v=playback2 invalidates the old script cache. No motion/training changes.

<a id="training-entry-0107"></a>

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

<a id="training-entry-0108"></a>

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

<a id="training-entry-0109"></a>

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

<a id="training-entry-0110"></a>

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

<a id="training-entry-0111"></a>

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

<a id="training-entry-0112"></a>

**October31 hip-twist wording clarified:** Identify legs by pose, not screen side.
The raised-knee leg is internally left_thigh: saved twist6.89deg, knee height40.3cm.
The folded-flat leg is internally right_thigh: saved twist-112.27deg, knee height7.3cm.
Its twist axis is aligned with hip-to-knee within0.000005deg, so this is longitudinal
hip roll relative to the parent constraint frame, not an arbitrary transverse axis
and not visible torsion along a rigid capsule. Original sitting already had
-102.39deg on that folded-flat leg; arm-only draft identical. User editing did not
originate this large value. Raised-knee leg has a swing-limit issue, not112deg twist.
No live changes; pending choice about pose/limits remains unresolved.

<a id="training-entry-0113"></a>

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

<a id="training-entry-0114"></a>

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

<a id="training-entry-0115"></a>

**October31 user-approved sitting pose deployment in progress:** User saved the
chosen pose at17:53:22UTC and explicitly requested updating training now.
Apply exact saved40 coordinates as a static50-frame WRAP sitting target; restore
all seven other motions byte-for-byte from before/motions. Resume preserved
1436_final before rejected full-body targets, on the same allocated4000Ada pod.
Receipt Saved/MimicKitSlowLoco/user-pose-20261031/application.json.
Pelvis editor rotation now compensates both legs and preserves foot transforms;
108rotation cases,61drag samples and6unreachable cases pass. Current user save
supersedes earlier unchanged verification save; do not reset or re-optimize it.

<a id="training-entry-0116"></a>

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

<a id="training-entry-0117"></a>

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

<a id="training-entry-0118"></a>

**Locomotion October31 - previous-run storage cleanup complete:** Removed63
persistent intermediate checkpoints from19-05-37, freeing3,223,710,635bytes
(3.22GB). Kept first323238 and latest329638. Latest independently SHA/ZIP
verified locally and SHA readback verified in persistent storage before deletion.
Other runs, telemetry and active slow-loco training untouched. Receipt:
Saved/MimicKitLocomotion/checkpoint-cleanup-20261031-previous-run/complete.json.

<a id="training-entry-0119"></a>

**Slow loco policy October31 - RUNNING, verified:** Eight native clips,
fresh2048worlds, equal256/clip;160inputs with8motion one-hot and4limb flags.
limpL/limpR have respective hip/knee/ankle motors disabled in actual solver;
physical leg state/contact retained. Unperturbed original crawl MSE/flat-COM
objective, no AE.64-world CUDA/PPO/replay checks pass; all8rows captured,
disabled torque zero in final stress test. Source backed up/readback verified.
Current run `20261031_171941_uefn_slowloco_unperturbed_2048` on Community RTX4000Ada
`5xs589fdlcb7nr` at $0.20/hour. Trainer1066, exit guard1067. Resumed latest1197_final,
preserved/hash/CRC verified locally/persistent. All eight training clips nowWRAP
like loco, with original frames/fps and stock horizontal cycle displacement.
No clip-end resets;10s limit/27cm checks retained. limpL left foot and limpR right
foot remain exempt.64-world threshold, multi-cycle wrap and timeout tests pass.
Live1198/78,577,664samples; checkpoint1198 independently verified. Until-stopped
control restored; TB17-19-41/8-row replay confirm wrapping and10s timeouts.
Source/settings and current continuation details in linked handoff.
TB8035/replayer8021 restored and new run visible. Capacity heartbeat deleted
after successful launch. Old locomotion pods remain stopped.
[Launch handoff](Labs/RoboticMotionAE/SlowLocoPolicy.md).

<a id="training-entry-0120"></a>

**Slow loco AE October31 - complete, offline only:** Added six selected FBXs
(agonising, agonising_idle, limpL, limpR, lying, sitting) to the user's slowloco
Cutter dataset; original four cuts byte-identical, ten clips total. Separate
2x512/latent128 AE trained12,000updates locally in49.2s; selected best3000,
validation.032804/test.036992. Export/CPU/input-gradient/invariance checks pass.
Bundle Saved/RoboticMotionAE/20261031_slowloco/bundle; current policy and normal
AE untouched. Reopen saved dataset in Cutter to see additions; active draft
preserved. [AE preparation and limitations](Labs/RoboticMotionAE/README.md).

<a id="training-entry-0121"></a>

**Locomotion October31 - latest backed-up checkpoint downloaded:** Owned pod
jvf465ue7ydr0a already EXITED; SSH refused, no stop/restart performed this turn.
Latest available persistent checkpoint329638 from19-05-37 saved locally under
Saved/MimicKitLocomotion/preserved-latest; full SHA readback and ZIP CRC verified.
Training is stopped; cause not investigated in this download-only request.
[Checkpoint receipt/status](Docs/MimicKitTraining.md).

<a id="training-entry-0122"></a>

**Locomotion October30 - idle stepping and leg reversal restored:** All idle
(normal/P/P+/P-minus) retain original four MSEs plus COM2 and now restore only
excessive stepping and thigh/shin translation/angular reversal at prior fixed
weights (historical15%/7% calibration). Both active all episode; no prior fade.
Other idle losses/boosts/multiplier/phase supervision remain off. Normal idle
noise.025 and41/2048 rows, P-minus62, other idle100, locomotion1845 unchanged.
Locomotion, termination/penalties and original position allowances unchanged.
128-world150-tick checks pass, including restored costs, MSE/COM2, zero forbidden
extras, graph parity and bit-exact non-idle reward. Latest323237 safe locally/cloud.
Run19-05-37 launched on same RTX4000Ada jvf465ue7ydr0a,$0.20/hour,2048 until stopped.
Verified323248 /14,142,341,120samples,~20.8ktransitions/s; checkpoint323238
persistent readback,20 finite replay rows/config/source checks pass. Setup guard
released. TB cards publishing; prior/wobble and separate foot-jiggle stay off.
[Current training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0128"></a>

**Locomotion October30 - whole-body velocity/angular-velocity MSE x5 live:**
Replaces leg-only x5 on all rows, including custom MSE alongside prior; no leg
stacking. Position/rotation unchanged; existing pelvis relative emphasis retained.
Latest302476 preserved locally/cloud, resumed same$0.28/hour RTX4000Ada2048,
run01-09-28 until stopped. Verified302487,~23.7ktransitions/s,20 replay rows and
new persistent backup. Immutable source1c2d2b9; no rejected idle objective.
[Current training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0131"></a>

**Locomotion October29 evening - leg velocity MSE x5 extended to all rows:**
User clarified velocity/angular velocity only, legs only, including custom MSE
alongside prior. Replaces idle-only x5 without stacking; position/rotation and all
other settings unchanged. Resumed latest294801 on same$0.28/hour RTX4000Ada,
2048worlds,run18-54-46. Advancing294812 at~24ktransitions/s; backup/replay verified.
Immutable source4b3d171. [Current training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0132"></a>

**Locomotion October29 - idle leg velocity MSE x5 live:** all idle cohorts now
weight both thighs/shins/feet linear and angular velocity MSE x5, with existing
handoff and other losses unchanged. Resumed latest291954 on same$0.28/hour
RTX4000Ada,2048worlds,run16-34-13. Advancing291965 at~23.9ktransitions/s;
new backup/configs/replay verified. Immutable sourceba917fd; bounded idle reward
remains rejected. [Current training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0133"></a>

**Locomotion October29 afternoon - cheaper GPU migration live:** resumed latest
checkpoint288354 unchanged on Secure RTX4000Ada7rpazo6vljk1yp at$0.28/hour,
2048worlds, run13-37-26, until stopped. Advancing288365 at~23ktransitions/s;
new persistent checkpoint, configs and20 replay rows verified. Old L4 remains
stopped. One-minute booking schedule completed; rejected idle reward stays excluded.
[Training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0134"></a>

**Locomotion October29 - rejected idle reward experiment rolled back:** user
requested restoration of the previous setup. Resumed preserved pre-change final
checkpoint274953 (10.977B samples) with exact leg7/idle3 sourcea757d51, original
reciprocal reward and all previous settings. Same L4dt94w83iq0waci,2048worlds,
run00-41-10 until stopped. Advancing274974 at~24k transitions/s; new checkpoint
backup/configs/20 replay rows verified. Idle-comparison plan cancelled; rejected
idle-recovery checkpoints must not be used for future resumes.
[Current training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0153"></a>

**Locomotion October28 — resumed after funds interruption:** user selected latest
2048-agent foot-loss experiment. Preserved/verified checkpoint266159 at10.401B
samples; resumed unchanged on same L4 f0454mznhwpt34 ($0.59/hour), run13-01-24,
until stopped. Verified advancing266170, ~23.5k transitions/s, exact configs/source,
20 replay rows and new persistent checkpoint readback. Bridges restored; recovery
untouched. [Training handoff](Docs/MimicKitTraining.md).

<a id="training-entry-0336"></a>

## October 25 - intermediate backup cleanup and latest resume

User explicitly authorized deleting intermediates and resuming (supersedes
conditional storage-only cleanup). Latest checkpoint0203311 /6,282,149,888 samples
was SHA/ZIP checked locally and independently read back from S3. Updated the
run's latest_verified.json to this verified newest checkpoint BEFORE deleting49
older numbered checkpoints from that exact run prefix; freed2,397,767,986bytes.
Latest checkpoint, source, previous-run final/initialization and unrelated runs
remain. Old pod-volume copies cannot be reached; do not claim those were removed.

Original L4 w754z82j94t55a restart again rejected for host GPU availability;
retained pod remains EXITED, state archived under storage-resume-20261025/retained-pod.
Replacement L4 ghd13y3edq7ruw at$0.59/hour uses a fresh20GB volume and restored
verified runtime/source. New run20261025_165654_uefn_locomotion_idle_prior_2048,
trainer465/failure guard466,2048worlds, until stopped. Same sourcef83f9855bce3,
settings/30+30 repeated-push prior/COM2/no-extra-early-MSE unchanged.
Verified iteration203322 /6,282,870,784samples, recent2.707s/update. Both optimizer
and normalization restored. New checkpoint0203312 persistently verified;
all production dispatch counts8/8/16/16 retained. TensorBoard8035 serves fresh
16-56-54 points, replayer8021 serves20rows at203312. Setup guard released after
verification; trainer failure/billing guard remains active. Receipts: Saved/MimicKitLocomotion/storage-resume-20261025.

<a id="training-entry-0337"></a>

## October 25 - stop-cause investigation blocked by retained-host capacity

Read-only provider check: pod still EXITED; balance about$7.49, so account is
not currently empty. Generic provider stop reason does not identify the original
cause. No locally received failure/backup-error or uploaded exit-evidence archive.
Latest203311 checkpoint revalidated locally (SHA/ZIP) and persistent readback
was already verified. User authorizes removing intermediate checkpoints IF storage
caused the stop. Do not infer that condition from the gap in telemetry alone.
Bounded diagnostic start of the same pod was rejected for no free host GPU;
explicit GraphQL gpuCount0 also rejected with the same capacity error. Diagnostic
guards cancelled; no new pod or training launch, no checkpoint deletion.
Remote disk/log inspection remains unavailable. Evidence directory:
Saved/MimicKitLocomotion/storage-audit-20261025.

<a id="training-entry-0338"></a>

## October 25 - viewers recovered; GPU already stopped

Provider confirms locomotion pod w754z82j94t55a EXITED at14:33:44UTC /15:33:44
Warsaw. Provider reason is generic "Exited by user"; precise cause not established.
Do not mistake the last local status.json (training) for live status. No GPU
restart performed for the viewer-only request. Stopped the disconnected local
bridge and removed its stale training.active marker; other observers preserved.
TensorBoard8035 already served the last real training points through6,282,149,888
samples at15:33:22Warsaw. Actual replayer8021 is healthy. Recovered the newer
203311 capture (20rows) from S3 checkpoint0203311 and verified through its HTTP API.
The separate impulse viewer8850 is unrelated and remains stopped.
Checkpoint0203311 downloaded locally, full ZIP CRC and independent S3 readback
verified SHA8e993cd93b44629919e1be62a06aadf8045c3752206bcec4558b55ef8c568d91;
it was uploaded just before pod exit, newer than the remote latest_verified
manifest203211. No invented scalar history. Receipt and preserved-checkpoint path:
Saved/MimicKitLocomotion/viewer-recovery-20261025.json.

<a id="training-entry-0339"></a>

## October 25 - pushed-idle prior handoff resumed

User approved restarting the 30-tick full-prior + 30-tick linear MSE fade
on EVERY P-minus idle push. Before its first push P-minus remains full MSE.
P/P+ retain their episode-start 30/30 handoff. All handoffs now have
`ae_mse_weight=0`: remove only the additional calibrated early tracking MSE;
ordinary MSE returns through the fade. COM2 remains active throughout at
56.41750205477203. Cohorts, termination, optimizer, physics and other losses
are unchanged; the source retains every production dispatch optimization.

Cleanly stopped 20261025_020410_uefn_locomotion_dispatch_2048 at5,960,957,952
samples. Latest checkpoint0198410_final.zip is verified locally and by S3
readback, SHA bd3a0af93206b6ffbb9d21438938b52d5a6218dc2cabfe54df1ea021467526fd.
Local: Saved/MimicKitLocomotion/preserved-latest/
20261025_020410_uefn_locomotion_dispatch_2048/checkpoint_0198410_final.zip.
New run20261025_113940_uefn_locomotion_idle_prior_2048, trainer10777/guard10778,
same L4 w754z82j94t55a,2048 worlds,$0.59/hour until stopped. Verified advancing
at iteration198431 /5,962,334,208 samples; recent updates about2.7s. Both optimizers
and observation normalization restored. New checkpoint0198411 is persistently
verified (SHA32fa5edd4cb0cac1e621802bd89b8ebe2dd8cd5de39042671d5db286ad89e692).
Replay P-minus rows advertise the repeated-push prior timing; TensorBoard8035
has fresh motion_prior and com2_velocity points under11-39-40. Handoff guard
released after verification; normal failure/billing guard remains active.

Candidate source f83f9855bce340e4ce33a8c71103c3d61491316fce5f71ac017069a889b67d72
and receipts: Saved/MimicKitLocomotion/idle-prior-handoff-20261025.
Actual reward-method CPU checks18cases passed; GPU repeated-push checks10cases
match eager/captured rewards exactly after lazy engine state is materialized.
Shared recovery environment files were deliberately preserved; edited production
files live in the pinned source/candidate. Reproduce via
Labs/MimicKitTraining/resume_idle_prior_20261025.py and prior_handoff.py.

<a id="training-entry-0340"></a>

## October 25 - local TensorBoard writer restored after disk full

The download bridge stayed alive, but the dashboard event writer exited with
ENOSPC and the COM2 chart stalled for about 12 minutes. Freed 3,154,976,492 bytes
by removing 97 old local rollout_step JSON snapshots only from the October23
000133 locomotion run; kept its newest three, all checkpoints and scalar files.
Restarted the current 020410 dashboard writer. Bridge re-downloaded the event
file, and TensorBoard8035 now has 959 COM2 points through 5,717,753,856 samples,
including the missing 25 points (latest about40s old at verification). Remote
training continued unchanged, no errors. Receipt:
Saved/MimicKitLocomotion/tb-writer-recovered-20261025.json.


<a id="training-entry-0341"></a>

## October 25 - proposed hardware comparison cancelled by user

User said "forget about it" after the overnight recap. The proposed RTX4090
comparison is cancelled; do not allocate it or treat the older pending approval
question as active. Main training remains unchanged and running on L4
w754z82j94t55a at $0.59/hour, 2048 worlds. Verified iteration194529 /
5,706,612,736 samples; 2.5781s recent update mean, no errors. Persistent
checkpoint0194519 verified SHA
aa65de60a7537d7b22957628d302b14f6d9b24814b9e0909c6e21d19221830d5.
No clean cumulative speedup or net dollar-savings measurement exists; do not
present individual probe improvements as a measured total.


<a id="training-entry-0342"></a>

## October 25 - isolated hardware comparison prepared; budget approval pending

Production remains 20261025_020410_uefn_locomotion_dispatch_2048, L4 w754z82j94t55a,
trainer8043/guard8044. Verified iteration186059 /
5,151,522,816 samples after the baseline; both processes alive,
no error or remaining benchmark process. COM2 stays56.41750205477203.
Persistent checkpoint0186019 SHA
e528b5c738de86b111740f8db32bea85253c7bbe22161199951acf0a13737cf2 verified.

One same-checkpoint L4 hardware baseline completed:8 warm complete PPO updates,
mean2.533971850s, median2.537114984s.
All current8/8/16/16 dispatches, Newton convergence, highestFP32/TF32off,2048
worlds and optimizer/normalizer state retained. Isolated timing pause20.697s
resumed normally under an independent60s guard. Includes simulation/resets/
rewards/actor/critic; periodic evaluation and backup excluded. This is a hardware
comparison baseline, not a cumulative improvement or learning-quality claim.
Frozen checkpoint185919 SHA3902ddf8094b1a61259e0eadeb0e9673fa8eb52cccd21c3c87affc0990eb2a5d
is preserved/readback-verified under the hardware-trial S3 prefix. Source remains
450a177a000a6ed5d8a4523cfac3fcd3a422e57e861e5d55f6c205bb272221a5.

Prepared one RTX4090 comparison, <=$0.89/hour and20minutes including setup
(<= $0.30 GPU charge), keeping main training running. Actual account price
verified0.89 withHighstock; availability is not an allocation guarantee.
Existing0.59/hour ceiling requires explicit approval. Async question sent;
NO approval, allocation, migration or paid trial yet. Never interpret silence
or the older COM2 "go" as this approval. Controller requires human-approval.json;
do not create it until the user explicitly agrees to this specific test.

Helpers hardware_trial_20261025.py and benchmark_hardware_20261025.py; artifacts
Saved/MimicKitLocomotion/perf-lossless-20261024/hardware-options/rtx4090-trial.
Review.txt contains concrete plan/price/spec sources; plan.json pins checkpoint,
source, seed and settings. Local ownership/approval/budget checks passed.
Separate trial state forbids main/recovery IDs; absolute local billing guard,
remote guard and completion/failure evidence-upload+stop are prepared. Trial
collects from persistent storage after billing stops. No automatic migration.
At current rates throughput must exceed1.5085x to improve GPU cost/sample.
Optimization goal marked BLOCKED after the same missing budget approval
persisted across three consecutive goal turns.10x remains unproven.
The main run is NOT blocked or stopped: providerRUNNING at0.59/hour,
trainer8043/guard8044 alive, iteration186199 /5,160,697,856 samples,
COM2=56.41750205477203, no error or probe. Latest persistent backup0186119
SHA5d1bacf5d543e30baa59f1ddbf4112dcde6aadb8b1da49af9d1e28601a195167.
4090 price rechecked0.89/hour. No approval receipt, allocation attempt or
trial pod exists. Await the existing explicit20-minute/0.30GPU-cost request.
Receipt: hardware-options/rtx4090-trial/blocked-audit.json.


Periodic-work audit completed without pausing/restarting training or allocating
compute. Recent clean10-update log windows average2.671065s/update. Latest
evaluation16.558959s and local checkpoint creation0.616106s occur every100
updates; estimated periodic fraction6.04%. Even eliminating these entirely
would yield only1.0643x throughput, not a large gain. Upload/readback runs in
an existing background worker. Preserve evaluation/replay and verified backups.
Evidence: perf-lossless-20261024/periodic-overhead/{cycle-evidence,analysis}.json.
The upstream Samples_Per_Second metric divides lifetime resumed samples by
this run's elapsed time and is invalid after resume (currently~1.60million/s).
Use delta samples/delta wall time: clean windows24.3-24.7k/s, including ordinary
per-update logging/health overhead. Hardware benchmark2.534s excludes periodic
work and is not itself full-production throughput. Do not claim a cumulative
speedup from different checkpoints or this erroneous upstream metric.
The RTX4090 approval remains pending; no allocation or code deployment.



<a id="training-entry-0343"></a>

## October 25 - COM2 x10 confirmed active; zero-product probe rejected

The requested COM2 multiplication is already deployed: 5.641750205477203 ->
56.41750205477203. Do not multiply it again. Current run remains
20261025_020410_uefn_locomotion_dispatch_2048 on L4 w754z82j94t55a,
trainer 8043 / guard 8044, 2048 agents, until stopped at <=$0.59/hour.
Live check: iteration 185899, 5,141,037,056 samples; both processes alive,
no failure/backup error and no probe running. Verified persistent checkpoint
0185819 SHA 9b599a6e1651d5c7b7ddedf2dd2520b503973a099c8f81e34edbd15bd1ed7847.
TensorBoard8035 serves loss/com2_velocity for 02-04-10, through 5,140,381,696
samples at verification. No restart or additional coefficient multiplication
was needed for the latest confirmation. Receipt: com2-x10/current-status-confirmation.json.

The all-zero quadratic-product fast path is now ruled out: ten edge cases pass,
2,472,397,056 live values match exactly, and 36.55% of tiles skip the product,
but complete updates average 2.588874s versus 2.570774s current (0.7% slower).
Rejected; no production change. All 8/8/16/16 graph dispatch counts retained;
the guarded timing pause resumed successfully. Receipt: perf-lossless-20261024/
zero-quadratic-tiles/complete.json. Supersedes the earlier suggestion to test it.
No hardware trial allocated or approved; read-only price inventory is evidence only.


<a id="training-entry-0344"></a>

## October 25 - further solver-cache and compiler audit; training unchanged

Production remains20261025_020410_uefn_locomotion_dispatch_2048, trainer8043 /
guard8044, L4w754z82j94t55a,2048 worlds, COM2=56.41750205477203, until stopped.
Verified185609 /5,122,031,616 samples. Latest persistent checkpoint0185519 SHA
2ac6c40f82bb309b953437dfe503169cd1178949e5dedfa0737c720ce85f4238.
Both production processes are alive; no failure/backup error or probe remains.
Source450a177a remains deployed; no production or physics/learning change this round.

A within-solve quadratic-Hessian cache reused47% of active matrices and matched
4,934,361,600 values exactly. Complete-update ABBA2.569626s current versus2.855392s
cache:11.1% slower, rejected. Fused tile reuse with coalesced state checks matched
2,457,234,432 values exactly across eight distinct solver contexts, but was also
slower:2.566487s current versus2.645301s (3.1%). Rejected, not deployed.
An earlier fused probe retained only3 contexts because temporary output memory
could be recycled. Its timings/parity are INVALID; v2 retains every H buffer and
asserts8 distinct contexts before measuring. Retain this regression guard.
All valid graph variants preserved existing velocity8/derivative8/factor16/cached48=16.
Timing pauses had independent60s resume guards; production resumed successfully.
Receipts: perf-lossless-20261024/cached-base-hessian, cached-tiled-hessian (invalid),
cached-tiled-hessian-v2; live check cache-compiler-live-after.json.

Generic torch.compile/Inductor at highest FP32 (TF32 disabled, no autotune/padding)
changed checkpoint feature-network results on synthetic inputs. Actor-gradient
relative L2 deviations reached6.87e-4; critic features relative L2=2.89e-7. This is
not proof of a learning-quality regression, but does not establish lossless updates;
no full-PPO speed/quality claim or deployment. The bounded probe did not pause
production. Evidence: perf-lossless-20261024/compiled-network. Compiler behavior
reference: https://pytorch.org/blog/training-production-ai-models/ (section3.1).

Goal remains ACTIVE;10x is unproven. Do not repeat the rejected cache variants or
promote compiled arithmetic as lossless without stronger evidence. A distinct
remaining idea is a native all-zero quadratic-tile fast path, with unchanged
FP32/finite/nonfinite semantics and equations; inspect its value before any probe.

<a id="training-entry-0345"></a>

## October 25 02:04 Warsaw - cached Cholesky optimization RUNNING

Run20261025_020410_uefn_locomotion_dispatch_2048 is verified on the same L4
w754z82j94t55a, trainer8043/failure guard8044. Handoff watchdog7921 has exited
after verification.2048 agents, until stopped, <=$0.59/hour; COM2 coefficient
stays56.41750205477203. Verified185149 /5,091,885,056 samples, recent mean
2.56160s/update (~25,584 transitions/s). This live rate is observational; the
controlled comparison below is the speed evidence. No probe remains.

New checkpoint0185119 has verified persistent backup, SHA
d32a449ee0c4a908902284f2f2cc8ce213583f790e2239b5b2e175f06ad04fe0.
Local replay parses with20 rows; TensorBoard8035 serves loss/com2_velocity
under the02-04-10 run. Old bridge finished sync; old dashboard26844 was stopped.

Old run20261025_005749_uefn_locomotion_dispatch_2048 stopped cleanly at
5,089,853,440 samples, iteration185119. Final checkpoint0185118_final is safe
locally and in verified persistent storage, SHA
b6b5aa90986430781e3050b87338510dc7675dfe477494b4761a2573d506889b.
Local: Saved/MimicKitLocomotion/preserved-latest/
20261025_005749_uefn_locomotion_dispatch_2048/checkpoint_0185118_final.zip.

Change retains all native48 padded rows and16-column block arithmetic, keeping
tiles resident between uses.77,112,816 live output values matched exactly.
Controlled complete updates2.630825 ->2.572510s, about2.27% throughput gain;
all three ABBA blocks improved. No cumulative percentage or10x claim.
Source450a177a000a6ed5d8a4523cfac3fcd3a422e57e861e5d55f6c205bb272221a5
is locally/persistently verified. Only lossless_runtime.py changed; added
cholesky_cached48_runtime.py. All configurations/assets remain byte-identical.
Packaged preflight passed27 reward comparisons,2 optimizer/weight comparisons,
9 nonfinite motor checks,3 training updates and160 evaluation ticks.
Existing dispatches remain velocity8/derivative8/factor16; cached Cholesky16.

Edge40 was about30% faster in isolation but failed full-solve force/acceleration
fidelity; excluded. Full reference caching changed quaternion rounding by
5.96e-8 and failed exact target parity; excluded. All evidence and source are
under perf-lossless-20261024/cached48-deployment, cached48-full, edge-full and
reference-cache. Do not deploy discarded candidates.

The corrected contact-launch geometry screen is now complete. All five variants
retained velocity8/derivative8/factor16/cached48=16/contact16. Current complete
updates averaged2.584663s; best (grid24/block256)2.566270s, only about0.7% faster
in this short screen, below the1.5% progression gate. No candidate deployed;
no repeat timing or extra GPU. Probe8270 exited; its one31.35s timing pause
resumed normally under an independent60s resume guard. Evidence:
perf-lossless-20261024/contact-launch-corrected. Older invalid timings superseded.

After this screen trainer8043/guard8044 are alive and training advanced to185289 /
5,101,060,096 samples. Latest verified backup0185219 SHA
752861035cf2d5da6ab4353817ed22ee8f7cdbe9adcd6f33400faad09bb228c5.
COM2 remains56.41750205477203; local TB8035 has its current02-04-10 card.
No failure or backup error. Recent rolling speed includes probe contention/pause
and is not an uncontended performance result. No probe remains.

Future graph probes must retain every installed context. Use
 dispatch_probe_common.build_variant_graph and its8/8/16/16 checks. Do not repeat
tested candidates without new evidence. Goal remains ACTIVE;10x not achieved.

<a id="training-entry-0346"></a>

## October 25 - corrected comparison complete; production unchanged

Current run20261025_005749_uefn_locomotion_dispatch_2048 remains RUNNING on
L4 w754z82j94t55a, trainer4265/guard4266. COM2 coefficient56.41750205477203
is the requested x10; it was not multiplied again. Verified184717 /
5,063,573,504 samples. Latest checkpoint0184717 persistent readback verified,
SHA54df171f58c724253092e5e4fbaffa9a518764a95f6c4fbc3038532df7993b5b.
Local TensorBoard8035 serves the current run's loss/com2_velocity card.

The corrected shared-environment comparison retained velocity8/derivative8/
factor16 dispatches in every candidate, with explicit source-identity checks.
Complete-update screen: current2.59709s, deferred FK2.59212s, cached cone2.60551s,
static cone2.48681s. Deferred FK and cached cone show no material gain. Static
cone is about4.44% faster in this small screen, but fails full-solve fidelity:
qacc max relative0.01015 vs0.000208 native repeat; constraint-force0.01524 vs
0.000827; iteration mismatches166 vs18 across49,152 world states. Rejected.
No candidate deployed; original physics, precision and training math remain.

Probe6549 ended normally. The one31.19s timing pause resumed via finally with
an independent60s resume guard. No probe remains; no new GPU. Rolling live speed
immediately afterward includes probe contention/pause and is not steady throughput.
First corrected attempt6250 exited at the capture-count gate before timing,
because an old pipeline probe shadowed the uploaded file; isolated imports fixed
this. Receipts: perf-lossless-20261024/composition-corrected-v2.
The Cholesky-edge prototype is still unvalidated and is not in production.
Speed goal remains active; no10x gain has been established.

<a id="training-entry-0347"></a>

## October 25 00:57 Warsaw - dispatch optimization RUNNING

Post-deployment audit: current run advanced to184187 /5,028,839,424 samples;
trainer4265 and guard4266 alive, no probe or failure remains. Latest verified
persistent checkpoint0184117 SHA9f385122696904ec921ec659b0aaea281484f0ee5aad01de7f5a1125e4ffd1bc.
COM2 remains56.41750205477203 and its local TB card is present.
Fresh profile: physics57.2%, actor+critic27.8%, resets7.0%; nested timings are
attribution, not a promise of attainable speedup. Isolated normal updates2.53-2.62s.
A candidate omitting six unread intermediate FK passes matched31,948,800 body
transform/velocity values, including TRAIN/TEST transitions, but full-update ABBA
was2.60604s current versus2.61291s candidate. Rejected; production unchanged.
Two timing windows used independent60s resume guards; both resumed normally.
The live rolling throughput immediately after probes includes contention/pause
and must not be compared with uncontended speed. Evidence: perf-lossless-20261024/
dispatch-baseline and deferred-fk. Speed goal remains active; no10x claim.

Run20261025_005749_uefn_locomotion_dispatch_2048 is verified on the same L4
w754z82j94t55a, trainer4265, failure/billing guard4266. Handoff watchdog4129
was released after advancing updates, persistent backup and replay/TB verification.
2048 worlds, until stopped, <=$0.59/hour. COM2 stays56.41750205477203 (x10).

Verified183957 /5,013,766,144 samples. New checkpoint0183917 SHA
368d00adb6a565ae474de07cfed69c3ed45058571b51c53649fb587fc81ae0fc
has verified persistent backup. Local replay parses with20 rows and correct run;
local TensorBoard8035 serves loss/com2_velocity under the00-57-49 run. No probe
process remains. Uncontended recent30-update mean2.61191s,25091 transitions/s.
This live number is observational; the controlled Newton comparison is below.

Previous run20261024_235427_uefn_locomotion_dispatch_2048 stopped cleanly at
5,011,079,168 samples, iteration183917. Final checkpoint0183916_final is
preserved locally and through verified persistent S3 readback, SHA
bc3b9e9eead781f0847e879b106c773cd54ac4e7732d8206fbc29980a290ea94.
Local: Saved/MimicKitLocomotion/preserved-latest/
20261024_235427_uefn_locomotion_dispatch_2048/checkpoint_0183916_final.zip.

Source96e22df97e00225bb35c553f813640329dc621e528ed19973b5a734a70befa94
is locally and persistently verified. Plan: Saved/MimicKitLocomotion/
perf-lossless-20261024/converged-deployment/prepared.json.
Only lossless_runtime.py changed; three runtime modules were added. All prepared
configuration bytes, training/physics settings, losses, sampling, Adam/KL and
FP32 precision are unchanged. Source is assembled from the pinned production
archive; unrelated shared-tree modifications were not deployed.

Newton now performs the original cost/gradient convergence test before building
a search direction that would never be used for a converged world. No tolerance,
iteration cap or contact setting changed. Across65,536 live world states, errors
matched native repeat variation; active constraint states matched. Controlled
full updates2.73958 ->2.63245s (about4.1% throughput gain). TRAIN reference/done
CUDA graphs were also included after exact parity at boundary ticks; separately
their combined timing2.72499 ->2.70089s was a small0.9% difference. Do not add
these percentages; a precise combined A/B percentage has not been measured.

Packaged preflight passed27 reward checks, exact actor/critic weights+Adam
checks, nine nonfinite motor checks, three training updates and160 evaluation
ticks including TRAIN/TEST transitions. New deployment retains existing sparse
motor/factor/reward/kick optimizations. New GPUs: none.

Rejected this round: cached cone coefficients (exact2.57billion contributions,
but0.7% slower); actor/critic overlap (exact losses, weights, Adam, RNG and sample
order, but no speed gain). Earlier rejected direct solves, blocked64 and selective
minibatches remain excluded. GPU is at its default/max72W limit without thermal
throttling; clocks unchanged. The speed audit goal is ACTIVE; no10x result.
Receipts are under perf-lossless-20261024: early-done-full-complete.json,
next-runtime-preflight-complete.json, next-package-diff.json, progress.json.

<a id="training-entry-0348"></a>

## October 24 - dispatch restart configuration gate fix

The first dispatch launch (20261024_234318_uefn_locomotion_dispatch_2048)
exited before training because the checkpoint compatibility gate rejected the new
lossless_dispatch config flag. The failure guard stopped pod w754z82j94t55a at
21:44:52 UTC; API confirmed EXITED. Latest checkpoint 0182844_final remains safe
locally and in verified persistent storage; no trained state was lost.

The isolated candidate train.py now permits that explicit dispatch flag while
keeping the existing objective/physics config checks. The actual resume-check
AST passes with this checkpoint and still rejects a changed episode length.
Updated source upload/readback and guarded restart on the same L4 are in progress.
Do not treat the earlier launch receipt as proof that training is running.


<a id="training-entry-0349"></a>

## October 24 - lossless dispatch handoff IN PROGRESS

Old locomotion run 20261024_214841_uefn_locomotion_com2x10_2048 stopped cleanly.
Latest checkpoint0182844_final, 4,940,824,576 samples, is locally preserved under
Saved/MimicKitLocomotion/preserved-latest/20261024_214841_uefn_locomotion_com2x10_2048.
SHA94f16e52aa35158875b15c4d1d7a64714c130ecdfdecac9e8a0e6375d270583b,
ZIP checked and persistent S3 readback verified. Existing L4 w754z82j94t55a only.
Remote handoff watchdog6070 stops billing if launch is not verified within10min.

Candidate source SHA813432a21c3e8864b082bfb3e065b2c2874552d47b4b4549039c57f4563ad5a4.
Saved/MimicKitLocomotion/perf-lossless-20261024/prepared.json is the prepared plan;
source-stored.zip is isolated from unrelated shared runtime changes. Source and
persistent readback verified. Helpers prepare_lossless_dispatch_20261024.py and
resume_lossless_dispatch_20261024.py; the latter reuses the existing guarded handoff.

Sparse motor work matched exactly on307,200 live-policy physics states. Fused LDL
uses identical sparse update schedule/FP32 math; atomic reduction ordering retains
native numerical nondeterminism. Matrix differences match native repeat variation;
full trajectories are NOT bitwise deterministic. Graph reward buffers matched
exactly at nine timeline points through TRAIN/TEST/TRAIN. Nonfinite motor velocity
classification verified. Staged training and evaluation smoke checks passed.

Controlled combined timing2.86168 ->2.70603sec/update (~1.0575x), not10x.
PPO graph experiment had exact loss/weights/Adam but <1% overall gain; lazy capture
had a stream-order failure in isolated preflight. PPO graphs were excluded from
this deployment and preflight rerun successfully. Adam/KL remain unchanged.
CuBLASLt FP32 alternatives were slower for training and were excluded. Candidate
contains sparse motor kernels, fused sparse factor dispatch, device-only alignment,
empty get-up no-ops removed, train-only reward graph, kick Jacobian/backsolve graph.
Physics240Hz, policy30Hz, solver convergence, FP32 precision, all losses/sampling,
2048 worlds and COM2 coefficient56.41750205477203 remain unchanged.

User optimization goal remains active. Verify new launch, advancing updates,
checkpoint backups, replay and TensorBoard before releasing handoff guard. Do not
claim measured live improvement until verified. No other GPU or experiment active.


<a id="training-entry-0350"></a>

## October 24 - lossless locomotion performance audit IN PROGRESS

Production remains 20261024_214841_uefn_locomotion_com2x10_2048 on L4
w754z82j94t55a, trainer2180, 2048 worlds, COM2 coefficient56.41750205477203.
No optimization or physics/learning change deployed. User's speed-optimization
goal remains active. Current source is still com2-x10/source-stored.zip.
Latest post-probe verification182183 /4,897,505,280samples; backup182163 verified,
SHA472d0b938e9a6553ca28e47ea78a3688feccf575bf76f79979f0191245a25c51.

Isolated probes shared the same GPU sequentially; no GPU allocation. They are
all finished. One controlled comparison paused only trainer2180 for22.73seconds,
with an independent60second SIGCONT guard; trainer resumed and advanced. Recent
smoothed throughput includes probe contention/pause, so is not steady speed.

Profile: physics roughly half update; PPO and reset/reward work make up the rest.
CPU copy timings include waiting for asynchronous physics, not pure copy cost.
Device-only alignment matched bitwise but noisy overall A/B gain inconclusive.
Reward graph + removing empty get-up work passed bitwise checks on every loss,
reward/target, diagnostic and AE-history buffer at ticks1,29,30,31,45,60,80,130,150.
Reward-only mean3.105ms ->1.578ms. Kick Jacobian/ten-backsolve graph mean3.615ms
->2.133ms; Jacobian exact, inverse deviations <=3.10e-6 (same unmodified-call
atomic variation), resulting requested-body velocity difference <=2.49e-6m/s.
Mass preparation stays outside this graph to preserve the original path.

Controlled full-update ABBA (four samples each): original2.82050s, both candidates
2.77458s, apparent1.01655x throughput. Small preliminary difference, not a robust
large speedup; graphs remain experimental. No claim of2x or10x overall speed.
205 enabled collision pairs; conservative all-pair bound exceeds current contact
and constraint capacity. Buffer reduction not justified without stronger proof.
Prior precision/dense-layout experiments are in dated journal: altered gradients
or no speed/learning benefit, so do not repeat or promote as lossless casually.

Evidence Saved/MimicKitLocomotion/perf-lossless-20261024; progress.json,
controlled-dispatch-complete.json, live-after-probes.json, reward-graph-complete.json,
kick-graph-complete.json, profile_0.json and python_calls.txt. Scripts
Labs/MimicKitTraining/probe_{reward_graph,kick_graph,dispatch_pair}_20261024.py.
Remaining: investigate larger structural costs and validate any meaningful gain
before guarded latest-checkpoint deployment. No background probe is pending.


<a id="training-entry-0352"></a>

## October 24 21:48 Warsaw - COM2 loss x10 RUNNING

User requested multiplying the existing COM2 loss by10 and resume from latest.
Only config coefficient changed: 5.64175020548 -> 56.4175020548.
Same constant per-motion COM2 targets, forward/sideways leeway, all-row/all-tick
scope, termination, sampling, optimizer and physics. No recalibration.
Run 20261024_214841_uefn_locomotion_com2x10_2048 on existing L4 w754z82j94t55a,
2048 worlds at <=$0.59/hour until stopped. Latest source checkpoint
checkpoint_0180862_final.zip, 4,810,932,224 samples,
downloaded locally to C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\MimicKitLocomotion\preserved-latest\20261024_130124_uefn_locomotion_com2_2048\checkpoint_0180862_final.zip
and SHA256/ZIP plus persistent-readback verified. SHA 2fa2a4737498b7ea81bfc8c805d71177f245dc8cf58f6e222408ad578b17e86e.
Advancing iteration180873, 4,811,653,120 samples;
first new backup verified, handoff guard released. loss/com2_velocity recorded
with new weight in actual replay and TB. Source diff is env_config.yaml only.
Helper Labs/MimicKitTraining/resume_com2_x10.py;
receipts Saved/MimicKitLocomotion/com2-x10. Current prepared plan updated.


<a id="training-entry-0383"></a>

## October24 13:01 Warsaw - continuous COM2 loss RUNNING

User approved the discussed continuous COM2 loss and latest-checkpoint resume.
Run 20261024_130124_uefn_locomotion_com2_2048 on existing L4 w754z82j94t55a,
2048 worlds, <=$0.59/hour until stopped. Latest checkpoint171151_final,
4,174,512,128 samples preserved locally at C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\MimicKitLocomotion\preserved-latest\20261024_122025_uefn_locomotion_idle_speed40_2048\checkpoint_0171151_final.zip
and verified by SHA256/ZIP plus persistent readback. SHA 81ca9a7f441c99170e67bb2f2ef14521ba907964877acf848eb7ed14f68ad67f.
Advancing iteration171162 at ~22,506 transitions/s;
first new checkpoint171152 persistent readback verified; handoff guard released.

New loss/com2_velocity: mass-weighted pelvis/torso/head body-COM world XY velocity,
constant target equal to existing per-motion time average. Separate forward/sideways
symmetric leeway encloses reference deviations, sampled at240Hz midpoints AND grid
endpoints; all50 animations have exactly zero sampled authored loss. Idle target0,
world XY basis. Cost is mean squared excess beyond these two allowances.
Applied all rows, every tick, independently of AE/MSE fade or termination grace.
Fixed coefficient 5.64175020548, calibrated to10% of combined body loss
on120 recorded episodes across6 current-run evaluations, stratified by actual cohort
proportions. Calibration mean base 137.864, rawCOM2 2.71516.
This is a fixed offline calibration, NOT dynamically10% at every tick. Auto-phase
and discrete terminal penalties excluded. Termination rules, all existing loss
terms including legacy flat_com_velocity, optimizer, observations, and sampling unchanged.

Only pinned perturbed_omni.py, env_config.yaml and new com2_loss_reference.json
changed. Shared runtime received scoped optional patch, preserving unrelated recovery
work. Exact-method CPU checks: envelope zero, vertical ignored, idle zero target,
existing terms preserved, no timing/cohort gate. New loss reaches physical reward
through ordinary summed-loss path, full-batch statistics, and recorded replay terms.
TB card loss/com2_velocity verified remotely; local dashboard allowlist extended
and only this run's local dashboard restarted. TB filter13-01-24.
Helper Labs/MimicKitTraining/resume_com2_loss.py;
receipts/calibration/precomputed references: Saved/MimicKitLocomotion/com2-loss.


<a id="training-entry-0385"></a>

## October24 12:20 Warsaw - perturbed idle speed-only termination RUNNING

User requested idle perturbed/perturbed+ horizontal trunk COM2 speed cutoff above40%
of matching WalkF mean COM2 speed; no direction/minimum-speed check. Limits0.813071m/s
Unarmed,0.800485m/s Drawn, precomputed once. Existing velocity gates retained: regular
perturbed ticks9-79 and130onward; perturbed+ first foot below1cm plus50ticks. Same
100 one-time failure cost, zero FAIL bootstrap; no penalty at timeout. Idle perturbed-
unchanged: non-foot ground contact failure100, no pose/spheres. No timing inputs added.
Run20261024_122025_uefn_locomotion_idle_speed40_2048 on existing L4w754z82j94t55a,
$0.59/hour until stopped. Resumed latest170458_final /4,129,095,680samples, saved
locally under preserved-latest/20261024_105104_uefn_locomotion_paired_2048 and
persistent-readback verified; SHA17f180d99533ecdd9f1efbd03dd4787a46073cbbe2c1f1302e486e6d7ec16ad9.
Advancing170509 /4,132,438,016samples,~22,155transitions/s; firstbackup170459 verified.
Handoff watchdog released. TBfilter12-20-25. Initial replay selected ordinary idle
and idle perturbed-; new perturbed-idle example pending normal evaluation rotation.
Changed only pinned perturbed_omni.py,replay.py,env_config idle_speed_walk_f_ratio=.4.
CPU exact-method tests cover timing boundaries,strict threshold,amplitude-only,
vertical ignored,minus/normal/loco unchanged,penalty once,and timeout; replay cost test passes.
No loss weight or sampling change. Helper:Labs/MimicKitTraining/resume_idle_speed_gate.py;
evidence and prepared plan:Saved/MimicKitLocomotion/idle-speed-gate.
Clarified COM2 is termination-only,not a continuous loss. Legacy flat_com_velocity
uses trunk+legs excluding arms; weight0.677104,original one-point10%calibration,not
a constant percentage. It is zeroed for all perturbed rows at all ticks, active on
normal/idle-minus only outside reference XYbands. Pelvis linear MSE multiplier10
is separate: perturbed MSE weight0.010628 through30,linear ramp to1at60; full weight
normal/idle-minus throughout. No direct COM2 shaping enabled by this request.
User rejects timing context; objective is correct velocity regardless of time. Explained
omitting context does not enforce that preference; rewards would need to encode it.


<a id="training-entry-0388"></a>

## October24 - read-only pushed-idle / perturbed+ failure investigation

Main2048 left training unchanged. Audit pinned checkpoint169460 /4,063,690,752samples
and its matching deterministic replay, locally downloaded to Saved/MimicKitLocomotion/failure-investigation.
All20 reward formulas match recorded data; terminal penalty100 is present for pushed idle
and perturbed loco. Pinned PPO zeroes FAIL bootstrap and records reward before reset.
CPU critic reconstruction validated against recorded phase output (max error0.000546).
Idle-minus row0: kick60, contact FAIL108, reward-99.994; critic already-20.68 at70
and-46.27 at90. Only22/2048worlds are pushed idle (7%idle *30%normal *50%pushed).
Perturbed+ examples: row2 FAIL51 at46.84degrees/74.29%speed; row5 FAIL57 at69.82%speed
and20.35degrees, critic+54.09 one tick before-99.535. Both improved velocity but missed
sharp thresholds. Another drawn run remains132.52degrees off, so not all are near misses.
Confirmed missing critic/actor context: cohort, elapsed/grace/push countdown and reward blend.
Exact pinned done+gate CPU test: same physical state/command/phase,49vs50ticks since foot
contact => reward+0.465vs-99.535. Hidden schedule is real; causal learning-speed gain
from context still requires an ablation. Early pelvis MSE shares0.010628weight through30,
full weight only60; plus grace may end51. Perturbed+ IDLE has no failure/100 penalty,
only150tick timeout. These are existing semantics, not changed during investigation.
KL guard not blocking:40accepted/0rejected,KL0.00747 at capture. No GPU allocated.
Evidence: findings.json,offline-analysis.json,hidden-clock-test.json,training-log-context.json
and reproducible audit.py/test_hidden_clock.py in failure-investigation.
Interpret deterministic rollout values as diagnostics, not actual noisy training advantages.
Candidate next tests: critic-only schedule context; explicit COM2 shaping during grace;
more pushed-idle exposure. No reward,termination,proportion,optimizer change authorized here.


<a id="training-entry-0390"></a>

## October24 - 4096 trial cancelled by user; main2048 continues

User requested removing the4096 trial and leaving2048 running. Clean stop completed;
owned trial pod24u69pod1xot9c confirmed EXITED (GPU billing stopped). Final checkpoint
checkpoint_0169227_final.zip preserved locally in Saved/MimicKitLocomotionSweeps/20261024_batch4096,
with SHA256/ZIP verification against persistent latest_verified metadata.
Final trial:4,065,984,512samples, completed iteration169227; receipt169228.
Trial ended early after1662.97seconds; planned35-minute comparison cancelled.
Comparison heartbeat compare-2048-agent-trial PAUSED. No automatic restart.
Main20261024_105104_uefn_locomotion_paired_2048 on w754z82j94t55a remains unchanged,
verified training at iteration169500,4,066,312,192samples,2048worlds.
TB main-only filter:10-51-04.*2048. Trial records retained; no checkpoint deletion.


<a id="training-entry-0391"></a>

## October24 10:58 Warsaw - main2048 and synchronized4096 trial RUNNING

Latest1024 run cleanly stopped; final checkpoint168959 preserved locally and S3
readback verified:4,030,857,216samples, SHA7ef78e39def67087d161edf317f0e26fbfdf58076b0ae941c1a00a8f94353634.
Local:C:\Users\singerie\Documents\Unreal Projects\Prophecy\Saved\MimicKitLocomotion\preserved-latest\20261024_094745_uefn_locomotion_idle_contact_only_1024\checkpoint_0168959_final.zip
Main now20261024_105104_uefn_locomotion_paired_2048 on L4w754z82j94t55a,
$0.59/hour until stopped. Separate4096 trial20261024_105104_uefn_locomotion_paired_4096
reuses L4 24u69pod1xot9c at$0.59/hour. Both loaded identical latest1024 checkpoint.
Both training loops released10:56:11.319 Warsaw; recorded start difference
0.000559seconds. Trial35minutes ends11:31:11; hard billing
stop11:33:56 includes final evaluation/save/upload reserve. Main continues.
Verified main iteration168990 at22129transitions/s;
trial iteration168970 at23717transitions/s.
Each first checkpoint verified in persistent storage; handoff/setup guards released.
Trial remote deadline guard, exit watcher and local fallback guard remain active.
TB8035 both curves:regex10-51-04. Observers isolated by pod/state directory.

Source SHA7ccff24f0591b5b05ad96ce134690e64ca4bbca1b9054707892c9a2b85eaa57f. All config files byte-identical to prior1024 run.
Only train.py changes: allow2048/4096 in launcher assertion, optional one-time
--paired-start-file barrier before the training-loop clock. No physics/loss changes.
Current main authority: Saved/MimicKitLocomotion/getup-success-prepared.json and
final-phase-prepared.json. Trial/evidence: Saved/MimicKitLocomotionSweeps/20261024_batch4096.
Helper Labs/MimicKitTraining/loco_paired4096.py takes ROLE(main|trial) then ACTION.
At trial completion: trial collect_finished confirms EXITED, downloads/hash-checks
final checkpoint and complete persistent exit-evidence/events; main fetch retrieves
continuing baseline events without stopping it; trial analyze compares2100seconds.
Timing source timing-armed.json overrides scheduled assumptions; obey extensions.
Report wall-clock throughput and full-batch episode failure rates, not tiny replays;
single-run results are provisional. Pause comparison heartbeat after reporting.
No new GPU allocation required. Recovery/Unreal untouched. Old automation superseded.

Previous35minute2048 trial ended cleanly, final167846 at4,015,390,720samples retained
under Saved/MimicKitLocomotionSweeps/20261024_batch2048. Its throughput20161/s vs
1024baseline15602/s (+29.2%), but final3minute failure64.03% vs62.81% (not a learning
win). User nevertheless requested2048 main and next4096 test; followed explicitly.


<a id="training-entry-0392"></a>

## October24 10:22 Warsaw - separate2048 locomotion trial extended to35minutes

Main1024 run20261024_094745_uefn_locomotion_idle_contact_only_1024 remains running
unchanged on L4w754z82j94t55a. Trial2048 run20261024_100809_uefn_locomotion_batch2048_trial
on separate L4 24u69pod1xot9c ($0.59/hour), from same verified167205 checkpoint.
User added20minutes: training ends10:44:27 Warsaw; hard billing stop10:47:12,
including165seconds reserve for final evaluation/save/upload. Runtime controls and
remote/local guards updated. Trial source differs only by allowing2048 in train.py
world-count assertion; configs/learning settings unchanged. Trial source SHA
b5e68679482f8d1a25473356d0e387eb3c6499e8acb688880b8ce178146d8ae5.
TB8035 has both09-47-45 and10-08-09 curves. Trial data/backups isolated in
Saved/MimicKitLocomotionSweeps/20261024_batch2048. Main stays until stopped.
At completion use Labs/MimicKitTraining/loco_batch2048_trial.py collect_finished
(after pod EXITED) to fetch verified final checkpoint and complete event history
from persistent exit evidence; fetch_baseline collects main history without stopping it.
Then run analyze_batch2048_trial.py, which reads2100seconds from comparison.json.
Compare equal35minute windows; initial15minute baseline remains within full history.
Full-batch episode counters are primary; tiny replay samples and repeated stale
Test_Return scalars are not independent evaluations. One run is provisional evidence.
Setup attempts: qyurz46dryi7xk stalled and was stopped; trial initially hit old world
assertion, then setup watchdog during uncached warmup. Those attempts had no learning.
Complete runtime cache restored (remove only stale known venv symlink before restore).
First trial backup167206 and advancing167216 verified; setup guard released.


<a id="training-entry-0393"></a>

## October 24 09:47 Warsaw - locomotion resumed, isolated batch trial requested

Main run20261024_094745_uefn_locomotion_idle_contact_only_1024 is running on L4
w754z82j94t55a at $0.59/hour until stopped, from verified checkpoint167205
(3,973,382,144 samples). Source/settings unchanged. Advancing167216 at17277
transitions/s and persistent backup167206 verified; setup watchdog released.
Latest source checkpoint is safe locally under Saved/MimicKitLocomotion/preserved-latest.
User-authorized persistent cleanup removed690 old locomotion checkpoint archives,
freeing33,431,109,720 bytes;24 latest/verified archives retained. Old podtt2565dylarg7p
remains EXITED with retained disk; restart unavailable. Original stop cause unconfirmed.
TB8035 restarted; missing historical events on old disk are not yet recovered.
Evidence: Saved/MimicKitLocomotion/checkpoint-cleanup-complete.json and
storage-resume-live-verification.json. Recovery/Unreal untouched.
User requested separate15minute L4 trial2048 worlds versus continuing1024 main,
same checkpoint/settings. State: Saved/MimicKitLocomotionSweeps/20261024_batch2048.
Older RUNNING entries below are historical.

<a id="training-entry-0394"></a>

## October 24 00:50 Warsaw - pushed idle pose-distance termination removed RUNNING

User clarified that disabling sphere termination also means disabling the older
1m body-origin pose-distance check for `idle perturbed-`. Both are now disabled
for that cohort only. Added a cached per-row pose mask (~final.minus), passed to
stock compute_done via optional argument; other callers default to original rules.
Floor/contact failures,300tick timeout and pushed-idle failure penalty100 retained.
Other cohorts, velocity gate timings, optimizer, physics, proportions and losses
unchanged. Replay explicitly reports stock_pose_termination=false and empty target
termination body list for pushed idle, with contact_termination=true.

Run 20261024_005020_uefn_locomotion_idle_contact_only_1024 on existing L4tt2565dylarg7p,
$0.59/hour until stopped. Latest162004_final at3,802,955,776samples retained locally
and persistent-readback verified, SHA d31142e0377c270a93e577572323155877750be571adff60d266e15e24b554ae.
Local checkpoint: Saved/MimicKitLocomotion/preserved-latest/20261024_001155_uefn_locomotion_pre_push_velocity_1024/checkpoint_0162004_final.zip.
Verified advancing 162015 / 3803316224samples at
15995 transitions/s; first backup162005 verified.
Live replay confirms both pose checks off, contacts and penalty100 on. Handoff
watchdog released after verification. Recovery/Unreal untouched. TB run00-50-20.

Pinned source changes limited to deepmimic_env.py optional pose mask and
final_locomotion.py mask initialization/replay metadata; unrelated shared edits
not imported. Source SHA 80ac6342f95ff595682ed77e9f11581cd8a6b1d815b574b0aa46d1d5d801da77.
Authority Saved/MimicKitLocomotion/final-phase-prepared.json and getup-success-prepared.json.
Evidence under Saved/MimicKitLocomotion/idle-contact-only/verification.json and
live-verification.json. CPU TorchScript tests cover masked/unmasked pose failure,
non-foot contact, allowed foot contact, timeout, completion, first tick; recorded
step161378 frames129/130 reproduce old [NULL,FAIL], now [NULL,NULL] for pose-only
termination with zero contact forces. Helper Labs/MimicKitTraining/resume_idle_contact_only.py.
Older RUNNING entries below are historical.


<a id="training-entry-0395"></a>

## October 24 00:11 Warsaw - regular perturbed velocity checks before push RUNNING

User clarified that regular perturbed rows preserve initial target COM velocity,
so the check must also run before the push. Now active ticks9-79 and130 onward;
initial8-tick grace and push recovery ticks80-129 excluded. Perturbed+ retains
its50-tick first-foot-contact grace. No new fall/sphere checks, no reward changes;
all existing failure penalties (including pushed-idle100), proportions and losses
remain intact. Only final_locomotion.py gate and replay description changed in
pinned source; shared unrelated recovery work was not imported.

Run 20261024_001155_uefn_locomotion_pre_push_velocity_1024 on existing L4tt2565dylarg7p,
$0.59/hour until stopped. Resumed latest161077_final at3,772,579,840samples,
retained locally and in persistent storage with SHA 08927b603ac751091c2bf18736b86279d6c228696429d51401fcd9082d2b7624.
Local checkpoint: Saved/MimicKitLocomotion/preserved-latest/20261023_225715_uefn_locomotion_idle_failure100_1024/checkpoint_0161077_final.zip.
Verified advancing 161088 / 3772940288samples at
15554 transitions/s; first backup161078 readback verified.
First live evaluation includes a regular perturbed failure at tick9, confirming
the restored early check. Replay metadata identifies both active windows.
Handoff guard released after checks. Recovery/Unreal untouched. TB run00-11-55.

Authority Saved/MimicKitLocomotion/final-phase-prepared.json and getup-success-prepared.json;
source SHA 01569d443ef33c17b4c5ded91a53f4ef9afaeac69f944d6c112c3f1af724600f. Evidence under
Saved/MimicKitLocomotion/pre-push-velocity/verification.json and live-verification.json.
Boundary tests cover0,8,9,79,80,129,130,149; perturbed+ expression unchanged across151ticks.
Helper Labs/MimicKitTraining/resume_pre_push_velocity.py. Older RUNNING entries
below are historical.


<a id="training-entry-0396"></a>

## October 23 22:57 Warsaw - pushed-idle failure penalty100 RUNNING

User approved -100 once on actual `idle perturbed-` failure. Previous masks excluded
these normal pushed-idle rows. Added `_final.minus & done==FAIL`; success/timeouts,
other rows, proportions, physics, optimizer and other losses remain unchanged.
Critic production-return test verifies the negative reward reaches value targets;
failure future value remains zero. Replay metadata/validation include the new cost.

Run 20261023_225715_uefn_locomotion_idle_failure100_1024 on L4tt2565dylarg7p,
$0.59/hour until stopped. Resumed latest159187_final at3,710,648,320samples,
verified locally and in persistent storage (SHA 3d6eb7fedc4c2805d839f030b961dfd9f9106feab283531002571d6fa17ee416).
Local checkpoint: Saved/MimicKitLocomotion/preserved-latest/20261023_205457_uefn_locomotion_idlepush60_pelvis10_1024/checkpoint_0159187_final.zip.
Verified advancing 159198 / 3711008768samples,
16186 transitions/s; first backup159188 verified.
Live pushed-idle replay has FAIL and penalty100. Handoff guard released after checks.
Recovery/Unreal untouched. TensorBoard run22-57-15.

Authority Saved/MimicKitLocomotion/final-phase-prepared.json and getup-success-prepared.json;
source SHA 5a9806de9c0f57cab419e950792e8157e3f846a40cf4ae609cb361cc6f5a5864. Built from pinned old locomotion source,
only3 runtime/replay edits and1config field; unrelated recovery edits not imported.
Evidence Saved/MimicKitLocomotion/pushed-idle-penalty/verification.json,
critic-verification.json and live-verification.json. Helpers in Labs/MimicKitTraining:
prepare_pushed_idle_penalty.py and resume_pushed_idle_penalty.py.
Older RUNNING entries below are historical.



<a id="training-entry-0397"></a>

## October 23 20:54 Warsaw â€” idle pushes60 and pelvis velocity MSE10 RUNNING

User asked to RESUME LATEST, superseding the prior restart-from-init instruction
for this change. Latest checkpoint156086_final from19:54run retained locally and
in persistent storage, SHA9ec2cc720a52dd3529c4a6338025e101f469e5ee0a2649a50bb8ea0c92b206f7,
3,609,034,752samples. New run20261023_205457_uefn_locomotion_idlepush60_pelvis10_1024
on same L4tt2565dylarg7p, $0.59/hour until stopped. Verified advancing156097 /
3,609,395,200samples at16.1k transitions/s, first new backup readback verified.
Handoff watchdog released only after that verification. Recovery untouched.

Only two configuration changes: normal pushed-idle kicks every60frames (2s),
previously30; all-rows pelvis LINEAR velocity MSE multiplier5->10 (double current
pelvis contribution). The multiplier applies before early/handoff MSE weighting,
so both stages and normal rows are covered. Other body velocity terms, angular
velocity MSE, trunk COM loss/termination and perturbation settings unchanged.
Runtime kick timing and precomputed kick-plan indexing now use configured interval.
Timing test: idle60/120/180/240/300; perturbed locomotion kick80 unchanged.
Uniform perturbed+ pose/joint-velocity blends and50frame foot-contact grace retained.

Authority Saved/MimicKitLocomotion/final-phase-prepared.json; source SHA
76eb59ffa9385f5e8d6b1ba07e516d42f79c015ec5f5c485e12d9660c2b15519.
Local and remote archive checksums match; persistent source readback verified.
Evidence idle-push60-pelvis10/change-verification.json and live-verification.json;
timing test idle-push60/timing-test.json under Saved/MimicKitLocomotion.
The idle60-only package was superseded before deployment. TensorBoard run20-54-57.
Older RUNNING entries below are historical.

<a id="training-entry-0398"></a>

## October 23 19:54 Warsaw â€” locomotion uniform-blend RESTART

User supersedes19:31run as stale: restart from its INITIAL checkpoint154586_final
(3,559,882,752samples), NOT stale final155049.155049 is separately retained in
persistent storage; stop receipt Saved/MimicKitLocomotion/final-phase-blended/stale-run-stop.json.
New run20261023_195413_uefn_locomotion_final_blend50_1024 on existing L4tt2565dylarg7p,
$0.59/hour until stopped. Verified RUNNING at154597 /3,560,243,200samples,15.8k training transitions/s.
First new backup154587 verified in persistent storage; handoff watchdog released
only after advancing updates. TensorBoard publishing. Evidence live-verification.json
in the blended state directory. No recovery/Unreal edits.

Perturbed+ now blends full authored start pose (root position/orientation and
child joint orientations) toward the prior full random perturbed+ pose, using
one uniform alpha[0,1] per initialization. SAME alpha blends authored joint
velocities toward random joint velocities. Root linear/angular velocities keep
the previous random-dataset rule. Original authored frame is sampled uniformly
within the assigned motion; phase/reference offset matches it. Quaternion
interpolation follows shortest arcs; any intermediate floor penetration gets
only its minimum upward clearance correction, baked offline.

51,200 precomputed starts (1024 per motion), all1000limp source poses represented;
alpha mean0.499936,50.15% below0.5. First-foot contact grace is50frames (was40),
then existing COM2 termination activates. Other cohorts, pushes,150frame horizon,
losses/penalties/proportions/optimizer remain unchanged. No per-reset grounding.
Frozen1024-world160-tick GPU check passed;22.97k rollout transitions/s.
Builder Labs/MimicKitTraining/prepare_final_loco_blend.py; authoritative plan
Saved/MimicKitLocomotion/final-phase-prepared.json, source SHA
c17b263f77387e1cb1841b2ddf0ae55a850e957c57199c3fb2d8227b50ecbfb3.
Evidence Saved/MimicKitLocomotion/final-phase-blended/verification.json and preflight.json.
Use this builder for this variant; original prepare_final_locomotion.py builds
unblended starts. Prior19:31status below is superseded.

<a id="training-entry-0399"></a>

## October 23 19:31 Warsaw â€” final locomotion perturbations RUNNING

Run `20261023_193108_uefn_locomotion_final_push_plus_1024`, replacement L4
`tt2565dylarg7p` at $0.59/hour, until stopped (standing user authorization).
Old locomotion L4 `leuh8va7hfcevy` could not restart; retained disk untouched.
Recovery training/Unreal work untouched. Resume checkpoint154586_final,
3,559,882,752 samples, SHA e31bd4bf87600a4daa8cf638972b01a146df0e6deaee57cc7e7a5f0f8e9e98f8,
remains verified locally and in persistent storage.

1024 worlds retain7% idle/93% locomotion,30% normal/70% perturbed,
walk/run50/50. Integer allocation:307 normal (including10 pushed idle),
215 perturbed,502 perturbed+. Perturbed episodes150 ticks.
- Perturbed: random locomotion limb poses/velocities, old yawÂ±180deg,
  original target trunk COM velocity preserved. Independent horizontal0â€“3m/s
  kicks to both hands, both feet and pelvis at tick80. COM2 termination only
  ticks130 onward; all other existing perturbed objectives retained.
- Perturbed+: all1000 recovery limp poses retained,16 baked upright-cone
  variants each (pelvis tiltâ‰¤45deg). IMPORTANT latest user correction:
  height = lowest non-clipping pelvis height + uniform0â€“60cm, NOT absolute60cm.
  Random dataset root linear/angular velocity; independently sampled dataset
  joint velocities. First foot bottom<1cm latches timer; COM2 termination
  enables40 ticks later. No new termination before this gate.
- Half of normal idle rows receive independent five-body kicks every30ticks;
  only their sphere termination is disabled. Normal idle objective/phase remain.

Offline banks:25,600 pushed starts,16,000 plus starts,8192 kick sequences.
Bank SHA3745ab99104021e2a63481482bfa24fbb7e3d79ccf3ca0bcd6e531b2dc52dbb5.
No online pose search/IK/grounding. Event-only GPU articulated impulse solve
produces mass-independent requested horizontal COM speed increments. Frozen
1024-world test verified baked states, kick/frame boundaries and160 rollout
steps; actual kick errorâ‰¤0.00112m/s,22.4k rollout transitions/s. Production
154597 reached3,560,243,200 samples at15.4k training transitions/s; backup154587
verified by persistent readback. Setup guard released only after that verification.
Existing AE/MSE handoff, penalties, loss weights, optimizer/noise and native
240Hz physics/30Hz control unchanged. Large airborne loss at floating starts
is expected under the retained walking airborne penalty; no silent rescaling.
Replayer keeps two idle examples and covers all three locomotion cohorts,
including idle perturbed- and perturbed+ labels.

Prepared/source authority: Saved/MimicKitLocomotion/final-phase-prepared.json,
source SHA 2371185f4ddb945614c215c9c10ddea8194e4e7ce4fd53c2696869a6ff4711c1. The source archive is based on the
stopped locomotion package, not concurrent recovery files. Runtime opt-in patches
are applied by Labs/MimicKitTraining/prepare_final_locomotion.py; do not rebuild
from the unrelated working-tree recovery trainer. Evidence: final-phase-preflight.json,
final-phase-live-verification.json, final-phase-inits/feasibility.json in that state dir.
Builder: precompute_loco_final_inits.py; runtime: final_locomotion.py;
deploy: deploy_final_locomotion.py. Current setup/status files under locomotion only.

<a id="training-entry-0403"></a>

## October 23 16:24 Warsaw â€” corrected recovery restart RUNNING

Resumed directly from accepted native pelvismax13-11-28 checkpoint161960_final,
SHA0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b.
Run20261023_162429_uefn_getup_bounded_jolt40_native161960_1024, Secure L4
uks8hn8yeqnpxf,$0.59/hour, until stopped. Tested warning-fixed custom source
753129e55c65 and bounded_jolt_40_20,1024agents,240Hz/30Hz; learning settings unchanged.
This supersedes the capacity-blocked status below. No stale custom continuation.

Verified advancing161981 /3,669,671,936samples,2.42s/update (~13.2k transitions/s).
New backup SHA/persistent readback verified; resume.zip exact native SHA checked
on pod. TB curve live; local replay downloaded. Setup guard released only after
successful verification. Audit native-restart-20261023/live-verified.json.
Trainer452/exit guard453; bridge20768/dashboard780. No locomotion changes.
Unrelated TensorBoard history restored; only four stale custom attempts hidden.

<a id="training-entry-0404"></a>

## October 23 â€” corrected restart pending GPU; TensorBoard cleaned

User explicitly rejected all custom-solver continuations as stale. Resume ONLY
native pelvismax run20261022_131128_uefn_getup_pelvismax7_1024, checkpoint161960_final,
SHA0dc58150f87f1cb25816235f9e565638e9972d262b9203c5da0d14c0ea736a2b.
Local ZIP and persistent readback verified again. Main getup-success-prepared.json
and unexpected-stop-20261023/prepared.json now pin that original checkpoint with
warning-fixed source753129e55c65, bounded_jolt_40_20,1024 worlds, same settings.
Do not use prepare() in resume_contact_warnings.py: the stale162261 route is disabled.
Its stage/launch/verify now support the corrected native restart. Evidence and
superseded plan: Saved/MimicKitTransfer/getup-transfer-20261023/native-restart-20261023/.

Run155033 stopped15:56:48 Warsaw: checkpoint upload QuotaExceeded at162364,
not a solver error. Podl4fcl20i2n04u9 EXITED; restart GPU unavailable. Replacement
Secure L4/RTX4000Ada and Community4090/5000Ada/A6000 unavailable at<=0.59/hour.
No new pod allocated or billing. Until-stopped restart remains authorized, pending
capacity. Earlier RUNNING entries below are historical and superseded.

Freed7,392,990,078bytes by deleting170 redundant intermediate backups from the
original pelvismax run under the standing intermediate-cleanup authorization;
first and final161960 preserved. Old replay archives were already absent.
Other branch checkpoints untouched. Cleanup inventory/receipt in audit directory.

TensorBoard cleanup corrected after user objected to overreach: unrelated historical
runs restored to normal newest-ten selection. Only four October23 custom-solver
attempts (09-00-57,11-35-22,11-50-10,15-50-33) remain hidden. No event logs deleted.
The earlier storage deletion of170 intermediate pelvismax checkpoints was outside
this TensorBoard cleanup request; first/final retained. Do not infer authorization
for future checkpoint deletion from a request to hide TensorBoard runs.


<a id="training-entry-0405"></a>

**October23 recovery â€” warning fix RUNNING on equivalent GPU:**
User authorized retry, then equivalent GPU. L4 still unavailable;4090/5000Ada
also unavailable. Resumed162261 as20261023_155033_uefn_getup_bounded_jolt40_warnings_1024
on Secure RTX4000Ada podl4fcl20i2n04u9,$0.28/hour, until stopped. At162292,
last30 updates2.604s /12,583 transitions/s vs L4's2.315s:12.5% more time/update
at less than half the hourly price. New162262 backup SHA/readback verified;
TB32tags and20-row replay live. Setup guard released after verification.
The previous run stopped on an obsolete four-point assertion. Larger patches
now retain every point with an informative warning; differing normals have
separate friction patches. Actual failed equations give identical velocities;
NaN/capacity failures remain fatal. Source753129e55c65 unchanged from tested fix.
Initial162261 is locally safe; stale162044 and native161960 remain preserved.
Helper Labs/MimicKitTraining/resume_contact_warnings.py; evidence in
Saved/MimicKitTransfer/getup-transfer-20261023/unexpected-stop-20261023/.
No locomotion, Blueprint, physics tuning or unrelated Play changes.

<a id="training-entry-0408"></a>

**October23 recovery transfer/speed investigation â€” corrected fine-tune RUNNING:**
Native161960/custom162044 preserved. Four difficult native-MJ successes fail in
headless Unreal/Jolt feedback tests; one custom perturbed get-up succeeds at18
ticks in custom and19 in Unreal. Other custom successes do not all transfer.
Old RunLR acceptance used a separate patched DLL, never installed in gameplay;
its map was a recorded preview. Fixed custom reset body-velocity cache refresh.
User authorized fine-tuning from native161960, explicitly rejecting
custom162044 as the restart point. Fixed-budget40-pass custom profile passes
all16 old RunLR starts and six selected custom get-ups; packaged reset refresh
passes. Resumed native161960 as20261023_115010_uefn_getup_bounded_jolt40_1024
on replacement L4 grxkeijwtwvrkp at$0.59/hour, until stopped. At162011, last30
updates average2.407s /13,614 transitions/s versus previous custom25.72s:
10.69x faster, about14% more time per update than nativeMJ2.118s.
New checkpoint161961 persistent SHA/readback verified; TB and20-row replay live.
Setup guard released after verification; failure/billing guards remain. Original
and failed-attempt pods are stopped with disks retained. Current evidence:
Docs/MimicKitTransfer.md and Saved/MimicKitTransfer/getup-transfer-20261023.
No asset, Blueprint or WeaponWheelLab changes; separate locomotion stays stopped.

<a id="training-entry-0409"></a>

**October23 recovery â€” STOPPED, final custom-solver checkpoint downloaded:** user ended this experiment. Saved162044_final locally in `Saved/MimicKitEquipment/preserved-latest/20261023_090057_uefn_getup_custom_final_1024/`, verified SHA256 and ZIP against persistent backup. Recovery pod0to3wg3r3n926h confirmed EXITED; GPU billing stopped. Final replay available, prior native161960_final retained. Restart handoff points to custom162044 but no restart authorized. Receipts under `Saved/MimicKitEquipment/custom-solver-final-pass/`. The earlier RUNNING entry below is superseded.

<a id="training-entry-0410"></a>

**October23 recovery â€” custom solver final pass RUNNING:** saved native161960_final locally and verified persistent SHA256/ZIP, then resumed as `20261023_090057_uefn_getup_custom_final_1024` on recovery L4. Earlier Jolt-style contact/motor/limit solver plus floor guard restored;1,024 agents,240Hz physics/30Hz policy, learning settings unchanged. Advanced161971; new checkpoint161961 backup verified; TB/replayer live. First11 updates average~25.72s (~1.27k transitions/s) versus native~2.12s (~15.47k/s), about12x slower. Existing until-stopped duration retained. Audit `Saved/MimicKitEquipment/custom-solver-final-pass/verified.json`; see MimicKitTraining. Independent locomotion state below is owned by its other chat.

<a id="training-entry-0411"></a>

**October23 locomotion â€” STOPPED for final phase:** user requested latest download
and stop. Final154586 (3,559,882,752samples) preserved locally under
Saved/MimicKitLocomotion/preserved-latest/20261023_000133_uefn_locomotion_translation_speed_head_1024/.
Persistent readback, local SHA256 and ZIP verified. Loco pod leuh8va7hfcevy
confirmed EXITED; GPU billing stopped. Final TB/replayer sync finished.
Recovery untouched. Latest checkpoint/restart handoff updated; no new run started.

<a id="training-entry-0412"></a>

**October23 locomotion speed loss â€” RUNNING:** resumed latest140173_final as
20261023_000133_uefn_locomotion_translation_speed_head_1024. Extremity speed
subtracts only pelvis translation; rigid body rotation now counts. Added head;
all five reference limits recomputed at150% peak, idle uses backward walk.
Same soft-loss weight, perturbed idle/loco only. Other settings unchanged.
Latest CP preserved locally/S3; new backup and actual replay rewards verified.
Advanced140184 at~15.3k transitions/s. Recovery untouched. See MimicKitTraining.

<a id="training-entry-0413"></a>

**October 22 checkpoint cleanup:** downloaded and SHA256/ZIP-verified recovery145097 and locomotion137705 into each branch's `preserved-latest/<run>/`. Removed178 intermediate checkpoints from today's two active runs in persistent storage (7.92GB), plus corresponding pod copies; first/latest/newer checkpoints preserved. Both trainers remain running. Audit: `Saved/MimicKitEquipment/checkpoint-cleanup-20261022/completed.json`; details in `Docs/MimicKitTraining.md`. No retention-policy change.

<a id="training-entry-0414"></a>

**October22 locomotion checkpoint downloaded:** latest verified137705 saved in
Saved/MimicKitLocomotion/preserved-latest/20261022_203036_uefn_locomotion_walk_height2_1024/.
SHA256 and ZIP integrity checked; training left running. Receipt latest-local-checkpoint.json.

<a id="training-entry-0417"></a>

**October22 evening TensorBoard revived:** restarted missing local8035 server
and both bridge/dashboard pairs. Current recovery13-11-28/loco20-30-36 graphs
caught up; trainers untouched. Receipt Saved/MimicKit/tb-revive-20261022.json.

<a id="training-entry-0418"></a>

**October22 recovery checkpoint downloaded:** latest verified142097 saved locally
in MimicKitEquipment/preserved-latest; SHA256/ZIP checked. Both training runs
left unchanged. Receipt latest-local-checkpoint.json; see training journal.

<a id="training-entry-0419"></a>

**October22 walking height envelope â€” RUNNING:** locomotion resumed latest134504
as20261022_203036_uefn_locomotion_walk_height2_1024 on existing L4,1,024agents.
Walking rows also penalize the higher foot bottom exceeding the assigned walk's
reference maximum (24walks,1.88--6.26cm). Fixed weight calibrated2% of existing
loss using57,344noisy samples; existing8% airborne penalty unchanged. Reuses
foot detector; added math~0.047ms/batch. Actual replay losses/rewards, backup,
advancing134515 (~15.9k transitions/s) and newTBcard verified. Latest resume CP
preserved locally and S3. Recovery/idle viewer unchanged; see MimicKitTraining.

<a id="training-entry-0420"></a>

**October22 walking jump penalty â€” RUNNING:** locomotion resumed latest133578
on existing L4 leuh8va7hfcevy,1,024agents until stopped. New run
20261022_194959_uefn_locomotion_walk_ground8_1024. Only walking inputs, normal and
perturbed: squared excess when BOTH exact foot-box bottoms exceed1cm. Fixed
weight calibrated8% of existing live training loss; percentage varies afterward.
Analytic two-box detector~0.29ms/1,024worlds. Actual reward/masks, backup, advancing
133589 (~15.1k transitions/s), replay and loss/walking_airborne TB card verified.
Pre-change/latest saves preserved locally and S3. Recovery/idle viewer unchanged.
See MimicKitTraining opening and walking-airborne receipts.


<a id="training-entry-0421"></a>

**October23 isolated free experiments -- investigation active:**
STOPPED by explicit user request on October23,2026. Investigation closed as
unsuccessful overall: no verified faster learned policy. Do not resume, retry,
launch experiments or schedules unless the user explicitly requests new work.
Kaggle teacher-consistency v2 completed naturally during shutdown; API COMPLETE
and browser Active Events=none verified. No experiment compute remains active.
All14 local schedules are PAUSED, including check-kaggle-comparison-results.
Production locomotion/recovery/Unreal are outside this stop request and untouched.

Cleanup inventory:311 disposable files /625,497,379bytes under ONLY
Saved/MimicKitSuperMimic. Original96009/119475 checkpoints and source archive
outside this directory verified by SHA256 before proposing duplicate removal.
Preserve code, research source/provenance, reports, receipts and production data.
User subsequently explicitly requested the Recycle Bin. All311 inventoried files
(625,497,379bytes) successfully moved to Windows Recycle Bin; source absence
verified, zero errors. Production checkpoints/code/reports preserved.
Space is NOT reclaimed until the bin is emptied; no permanent deletion performed.
Exact inventory cleanup-manifest-20261023.json and successful receipt
recycle-receipt-20261023.json retained in Saved/MimicKitSuperMimic.
Earlier blocked deletion receipt cleanup-receipt-20261023.json is historical.

Historical pre-stop state follows; it must not trigger more work:

Previously active Kaggle madmad74100/prophecy-teacher-consistency v2. v1 ERROR after
repeat-zero-score assertion at42s planning, bothworkers stopped; exactv1logs
archived prophecy-teacher-consistency-v1-failed. Initialobs identical, but
zero32tick score changed~.02â€“.04 cohortmean, oneFAILoutcome. New assertion was
too strict for nondeterministic GPUphysics; do not claim production bug.
Official MJWarp FAQ confirms nondeterministic GPU atomics. V2 explicitly records
three identical zero repeats with per-tick observation/action drift and score
variation before repeated CEM searches. Initialobs2e-4 assertion unchanged.
No activev1job/duplicate. V2 sourceSHA
4b00ff56304b5eaceffb56049a26b245a00128829e7378521383f864f3d6c628;
workerSHA e1745fb80ed20f1b922ead27257b6368b9733ce83e18f9aca083e3d9d37c996e.
Exactv2receipt/source archived. Parent500s/Kaggle750s; all v1/v2 costs count.
V1 procedure below retained for method context; monitor VERSION2 only.

Teacher consistency procedure:  Submitted, verifying
startup now. Bootstrap verifiedoriginalcheckpoint at41.57s and both workers
started41.57s. Two workers984220/984221, each repeats native16candidate CEM twice
from identical initial states with independent candidate RNGs. Compare zero,
winnerA/winnerB and their mean in unchanged real MuJoCo120ticks, deterministic
and sigma.075. All weights frozen; no production changes. Parent500s bound,
Kaggle900s. Retain candidate choice scores and residuals this time.
Receipt/source teacher-consistency-v1-* underSaved/MimicKitSuperMimic.
SourceSHA f6f95147f26604af9111f2cee2810212f1fa98da4c82a8f686e068a28bb48e7f.
Gate before more distillation: mean improves noisy real return with paired95%CI
above0 and >=1pp fewer failures on BOTH cohorts. No speedup claim; both searches,
all setup/evaluation and prior209.731s teacher collection accounted.

CPU retained-teacher audit COMPLETE in0.782s, localteacher-data SHA verified
7451c44bbff5ee8dc608218a33eee8ecdd5ae3b72fb714adaa9a6edd812e1b40.
19040teacher rows=2380distinct starts x8taperedframes; validation2272=284x8.
Taper verifiedexact. Initialheldout nearest-state residual MSE is2.082x zero;
32neighbor mean1.033x zero; meanlabel energy.0455%, topSVDdirection3.66%.
This indicates poor local label predictability, NOT proof no nonlinear policy
can fit it. No candidate scores retained in prior dataset, so cannot audit
benefit-weighted imitation there. Audit teacher-audit/teacher-audit.json.
Primary references POPLIN arxiv1906.08649 sections4.4/5.2 actiondistillation
collapse; PMLR32/levine14 trajectory/policy compatibility. New probe diagnoses
independent search target variability and physical effect of averaging.

Native-fidelity-probe v1 COMPLETE, fetched/analyzed and
archived in prophecy-native-fidelity-probe-v1-reports/verified-native-fidelity.json.
Workers original176.97s/cap4 161.08s; notebook289.57s. No actorupdates;
policy exactzerochanges. First measured result rejects candidate: warmed
original98.363s/cap4 83.806s=1.174x, below1.5x gate. Noisy normal loco
18/572 original versus474/572 cap4; perturbed323/1332 versus537/1332.
Original240Hz/30Hz unchanged; only solver caps differ. No production promotion.
Exactreceipt/source archived native-fidelity-v1-* underSaved/MimicKitSuperMimic.
Next: inspect why native planner corrections fail policy transfer using retained
teacher data and heldout states before spending another GPU run. Check teacher
coverage/action residual ambiguity and phase/observation conditioning; do not
repeat already failed fullstudent/frozenfeature fit/LR variants unchanged.
Free Kaggle only. No verified faster learner. Preserve active production.

Conditional multi-fidelity probe v1 COMPLETE/analyzed.
Both workers finished in91s (225s notebook including bootstrap/cleanup). Original
policy/world unchanged exactly; real reward maxerror.000225 and0FAILmismatches.
Heldout32tick projected-gradient variance ratios by branch0/24/56/80:
1.0031,1.0132,.9942,1.0015; all95%world-bootstrap intervals include1.
Measured diagnostic variance-times-cost1.40â€“1.46; no followup-training gate passes.
8tick best observed ratio.9498 also hasCI[.737,1.076]. Coefficient calibration
849200 and heldout984200 are separate;64motor-head projections, not fullactor.
Reject this learned-model CV, not all MFPG. No actortraining or speedup claim.
Exactv1 source/receipt and verified-multifidelity.json archived in v1 reports.
Next discrepancy: published MFPG uses reduced-accuracy native physics rather
than an inaccurate neural world. Check solver iteration caps at unchanged
240Hz/30Hz, original geometry/friction/motors, then compare fidelity and actual
cost before any training. Original solver100iterations/50line-search,1e-8tol;
these are caps, not proof that100iterations are actually executed. Production
settings remain unchanged. Free only; bounded screening before any learner.

Transfer-head-race v1 COMPLETE, analyzed and archived.
Full79/head-only83updates used148.58/147.20s actual learning; both ended
328/1332 noisy failures (24.625%), above starting22.973/23.048%.
Head-only return29.905 versus full28.016; paired difference CI[-1.054,4.525],
not reliable; head-only also regressed its own baseline31.992. Prospective gate
FALSE. Hidden features stayed exactly unchanged, motor heads genuinely updated;
median KL .00000279 versus .000507 full. Frozen transfer preserved ordinary
locomotion better but did not improve perturbed locomotion. No promotion.
Exact v1 source/receipt and verified-transfer.json archived; normalized source
SHA2a1aa4e3908b8b35d56b6195bd55f0c6526a3d204ccbc07b7bfd7d0a4e4147ed.
Original96009/task/noise retained; prior326.301s model preparation remains charged.

Next: bounded multi-fidelity control-variate feasibility screen, then training
only if measured gradient-variance reduction justifies its extra compute.
Primary source arxiv2610.02505 (MFPG-PPO, Oct1 2026) uses real trajectories,
noise-coupled low-fidelity twins and an independent low-fidelity mean; warns
about resynchronization bias and monitors empirical variance. Q-Prop's claimed
unbiased gains require caution: arxiv1802.10031 identifies asymmetric advantage
normalization in its public implementation. Do not repeat that mistake.
Our proposed screen keeps all weights frozen, uses original sigma.075 and exact
reward/FAIL checks, and estimates heldout motor-head gradient variance at8/32
steps. Independent model trajectories start from the same real state to avoid
an uncontrolled distribution difference. This is a conditional control-variate
screen, not a faithful MFPG-PPO reproduction or a learning-speed result.
Free Kaggle only; production, checkpoints and Unreal unchanged.

Uncertainty planner v1 COMPLETE/analyzed/archived-v1, rejected.1332newstarts:
noisy control307failures23.048%,raw334/25.075%,penalized333/25.000%.
Penalized return29.239 versuscontrol32.110,paired95%CI[-5.328,-.440].
Det control19.895%,penalized20.796%. Model ranking21.35/21.39s versus
native16candidate pool40.83s, but worse real outcomes; no teacher/learning gain.
Fitted lambda1.55678; uncertainty/relative-score-optimism correlation train.015,
heldout-.148. Penalized heldout optimismMAE14.000 versusraw13.923; state-error
correlation did not translate into useful reward-error calibration. This is a
measured failure of this shared-trunk ensemble metric, not proof all uncertainty
methods fail. Scorer maxerror.00006032,0FAILmismatches; recurrentmean parity and
policy/world exactzerochanges verified. Workers213.35/213.62s plus~165s
bootstrap; calibration65.47s, prior531.200s model preparation remains charged.
Reports prophecy-uncertain-planner-v1-reports/verified-uncertainty.json;
receipt/source uncertain-planner-v1-launch.json and uncertain-planner-v1-source.py.
Do not repeat this ranking/penalty unchanged.

Latest result: feature head fits in0.940s, alpha.1 chosen on heldout worlds,
original base/phase/critic exactly unchanged. Teacher energy explained only3.02%
versus rawstudent9.90%. Existing cohort noisy24.249% versusPPO24.850%; fresh
cohort22.748% versusPPO22.222%. Pooled2664episodes626candidate/627control
failures (23.498/23.536%), return31.251/31.206, difference95%CI[-1.279,1.443].
Prospective gateFALSE; no physical improvement established. Charged collection
plus fit210.671s; previous complete data-producing worker586.822s plus new
workers265.46/275.68s and setup must not be omitted from total investigation cost.
Reports prophecy-frozen-feature-student-v1-reports/verified-features.json;
receipt feature-student-v1-launch.json and exact source feature-student-v1-source.py.
Kaggle title-derived slug was pinned before monitoring; no duplicate launch.

Planning-student fit v1 also COMPLETE/analyzed/archived-v1. Student28325fits
in300.000s (209.731collection/90.269other), selected5000 byheldoutloss;
PPO79updates301.679s. Noisy25.000% vsPPO25.150%, return28.606/28.890,
differenceCI[-2.540,1.826]; studentstart25.000%. Gatefalse. Energy explained
train/heldout12.5/5.7% at1000,27.7/9.9% at5000,36.8/7.7% at10000,
46.0/1.9% at20000. More fitting initially helps then overfits; neither extra
fit nor a frozen-feature linear student demonstrates generalization of the
native planner's gains. Do not repeat these fit/LR variations unchanged.
Exact65,027,219-byte teacher dataset is retained remotely, SHA
7451c44bbff5ee8dc608218a33eee8ecdd5ae3b72fb714adaa9a6edd812e1b40.

Previous discrepancy tested/rejected above: model uncertainty had not been
used when selecting actions. Review MOPO/PETS primary code before a bounded uncertainty-aware
model-planning screen. First establish whether uncertainty predicts reward/
FAIL optimism for candidate actions, not merely physical state error. Then
compare unpenalized and uncertainty-adjusted candidate rankings in real MuJoCo
with original exploration, fresh heldout reset seeds, and zero-residual control.
No actor/world refitting in that screen. If it yields useful real corrections
much faster than the native planner (~43s per1024starts), use that to collect
more training examples within the same student budget and compare learned
policies. This is a route to a learning-speed test, not a planning-only win.
The completed uncertainty screen above tested this discrepancy; production PPO
is unchanged. Retain free-only and short bounded regression screens.

Available reusable model: madmad74100/prophecy-rwm-history-calibration v1,
recurrent/world_model.pt SHA
0f0c6ca2bc1b53b410350db0b2f8cdd468ae52f3e3bc98fedb9e4c14ee2e0bb9.
Its temporary shared data was removed by the original launcher after completion;
do not rely on it being retained. Published RWM GRU256x2/5heads with31past
steps+current, episode-boundary padding. Read supermimic_rwm_history.py and
supermimic_rollout_calibration.py. State-error/uncertainty correlation .475 at8
and.624 at32 is evidence ONLY about state error, not return-error calibration.
Prior326.301s warm fitting +24.322s collection +180.577s recurrent fitting
(extra diagnostics/setup separate) must be charged if this model is reused.

MOPO official source re-read/pinned e5efe3eaa548850af109c920bfc2c1ec96bf2285,
research/mopo/fake_env.py and MITlicense. Default penalty is maximum ensemble
next-state distance from ensemble mean, subtracted from imagined reward;
alternative learned variance is optional. Our RWM diagnostic's mean increment
spread is NOT the same quantity. Any adapted penalty requires units/calibration
checks and heldout evaluation; no faithful MOPO reproduction or gain claimed.
Sources https://arxiv.org/abs/2005.13239 and
https://github.com/tianheyu927/mopo and PETS https://arxiv.org/abs/1805.12114.
Heartbeat remainsACTIVE3minutes. Preserve production/checkpoints/Unreal.

CN-PPO longer confirmation v1 COMPLETE16:12UTC, analyzed/archived-v1.
Both900s seed pairs complete, actual noise/update checks pass; no regression
stop. Seed849150 white236/colored238updates,901.877/901.051s; noisy23.048/
22.673%. Seed849151 both237updates,902.793/903.589s; noisy24.399/24.700%.
Pooled2664episodes:632whitefailures versus631colored (23.724/23.686%);
difference-.0375pp, motion-cluster95%CI[-1.158,1.016]. Return31.542/31.700,
differenceCI[-1.406,1.776]. Candidate better firstseed, worse second; prospective
gateFALSE. Slightly lower curve area is insufficient to claim faster learning.
Worker elapsed includes setup/checks/saving, mean interpolated gap-.337pp;
common notebook bootstrap reported separately, secondseedcache reuse explicit.
Reports prophecy-colored-ppo-confirmation-v1-reports/verified-confirmation.json
and learning-comparison.png. Original900s gate not changed after results.
Two trainingseeds limit precision; this does not reject every noise setting.
Source/receipt archived with both normalized-text and Windows-file hashes;
launcher hashes normalized UTF-8 text, explaining CRLF bytehash difference.

SHAC target-critic v1 COMPLETE/analyzed/archived-v1; no gain. Online/target89/107
actorupdates over191.930/193.616s actual learning (310.584/309.662inclchecks).
Noisy failures27.102/27.778%, return24.039/22.801; diffreturnCI[-3.122,.564].
Det21.471/23.048%, targetworse+1.577pp CI[.303,2.849]. Both regressed initial
~24.0%noisy. TargetEMA actually updated107times, L2delta15.463/gap.580; finite,
no KL rejection. Initial warmup gate differed before intervention; no causal
precision claimed. Original code/target-critic tests passed, not a wiring failure.
Workers456.22/454.41s plus bootstrap; prior326.30s model preparation additional.
Online stopped at thirdcheck for normal noisy regression; target reached cap.
Reports prophecy-target-critic-race-v1-reports/verified-comparison.json.
Not promotion; model accuracy remains an unresolved limitation.

CN-PPO v1 COMPLETE/analyzed/archived-v1, no perturbed learning-speed advantage.
White/colored78/80actual outerupdates;303.628/302.447s learning,
323.453/321.907s with check; worker588.73/584.93s,parent705s+finalization.
Noisy failures23.423/23.649%, delta+.225pp CI[-1.205,1.432]; return31.505/31.661,
deltaCI[-1.595,2.171]. Det18.393/19.069%. Both improved slightly over initial
24.474/24.550%noisy. Normal noisy5.944/3.147% favors correlation, but this is one
short training seed and is not a perturbed-speed result. Noise audit passes:
RMS~1, lag1white.00012 versus correlated0.36035,2496/2560sampler calls;
actor deltas0.1276/0.1558. Gatefalse, not proof all correlated-noise settings fail.
Reports prophecy-colored-ppo-race-v1-reports/verified-student.json; source/receipt
archived. Original checkpoints, production and Unreal untouched.

Planning student v1 COMPLETE/analyzed/archived-v1. Genuine1000residual updates,
deltaL2=10.1207; original actor/phase/critic exactly unchanged. Four fresh planning
batches, each16candidates,19,040training teacher samples plus59,042anchors;
2,272heldout teacher samples, whole worlds. Selected1000 by heldout BC MSE.001698.
All planning/collection/fit215.576s (235.363including check); PPO76updates in
302.357s (322.614including check), actor delta.1241. Noisy failure24.024% student
versus23.123%PPO; return30.977/32.494, candidate-minusPPO CI[-3.458,.437].
Det failure19.369/19.820%; no convincing benefit. Starting student failure23.048%
noisy, so no learned speedup demonstrated. Normal300tick outcomes checked.
Workers518.20/610.10s plus bootstrap,parent729.51s. No model fitting reused.
Student reject; native planning itself succeeded on individual starts, but this
small residual BC adaptation did not generalize its gains. That distinction is
measured; multimodality/limited dataset are hypotheses, not diagnosed causes.
Reports prophecy-planning-student-race-v1-reports/verified-student.json.
Planning probe v1 COMPLETE/analyzed/archived-v1. Original policy exactly frozen,
reset errors0. Two seeds/1332perturbed episodes: noisy failure23.498->21.321%,
paired delta-2.177pp CI[-3.684,-.676]; return31.599->35.593, deltaCI[1.825,6.346].
Deterministic19.520->11.787% failures; return46.669->61.427. Both seedsnonworse.
Post32noisy failures73/73; post32meanreturn29.161->30.634, so gain does persist
beyond planning horizon. Selected residualRMS.0674;43s planning/seed, total
workers159.17/157.94s plus bootstrap,parent230s. No reused fitting.
Passes teacher-feasibility gate. This is per-state planning, NOT learned-policy
speedup; it justifies the new generalization/time comparison above.
Primary source RAI Judo CEM/SMPC-to-RL arxiv2608.12063 (read again October23).
Pinned96d6f451f482d68c903e17b223577b752319b4d1/license under research/judo.
Reports prophecy-native-planning-probe-v1-reports/verified-planning.json.
Smooth-actor v1 COMPLETE/analyzed/archived-v1. ReLU/smooth90/90actual updates
in159.97/160.59s learning (240.15/240.61with checks). Parameter deltas.0691/.0679.
Noisy failures28.153/28.228%;det23.649/23.273%. Noisy return difference95%CI
[-1.355,2.323],det[-.608,2.611]; no convincing advantage, neither improved
starting checkpoint. Reject this near-ReLU smoothing; no nativePPO promotion.
Workers434.83/434.73s,parent508s, prior326.30s preparation extra. Beta256 was
needed to preserve starting behavior; not a test of retrained fullSiLU networks.
Existing3min heartbeat ACTIVE. Fetch only COMPLETE/exact version; do not duplicate.

Failure-replay v1 COMPLETE/analyzed/archived-v1.
Frozen policies exactly unchanged;515/511 real model steps in180.49/180.50s.
Eight-tick noisy return MAE1.486->1.061;det1.133->.850. Missed imminent
failures fell46%->17% noisy, but32tick return MAE worsened6.808->8.060 noisy
and6.398->7.872det. State8NSE.03116->.03457. Fails its prospective gate;
no actor promotion. Worker355.13/357.47s,parent423s; prior326.30s fit extra.
Next: smooth actor activation ablation. Public reproductions use SiLU/ELU;
our trained actor uses ReLU. Test beta-SiLU calibrated for checkpoint output
closeness, retaining all parameters, normalizers, exploration and critic.
This adaptation is not exact public architecture reproduction. Three local
checks pass: true smooth derivative, parameter/critic preservation, beta
selection with heldout rejection. No production/checkpoint changes.

COM2 v2 COMPLETE/analyzed/archived-v2. Frozen actor delta0; shared-data/hash and
exact native reward/termination checks pass.482/273fit steps in180.63/180.42s.
8tick return MAE1.759->1.412 noisy(-19.8%),1.029->.804det(-21.9%);
32tick7.309->6.942 noisy,5.855->5.829det. State8NSE.06164->.06281.
Failed predeclared25%short-horizon improvement threshold; no actor promotion.
Aux gradient calibration worked (.5x state); full workers376.51/378.35s plus
bootstrap,parent~507s. COM2 loss computation also reduces fitting throughput.
Minor floating divergence remains (up to2real failures between frozen arms).
A rare-boundary sampling test now targets missed failures without extra FK loss.

Research update: official SuperDyno link on theknight-z.github.io points to
https://dynamics-humanoid.github.io/dynamics-humanoid/, still404. OpenReview
requires human verification; no bypass. Search-indexed paper reports harder
recovery/stepping discovery than model-free RL, but full paper remains unread.
Public SuperMimic reproductions use smooth policy activations (SiLU orELU);
our actor is ReLU. This is an untested discrepancy, not a diagnosed cause.

V1 COMPLETE/analyzed/archived under *-v1-reports and com2-model-v1-launch.json.
Same frozen policy and shared-data hashes; actual fit490/300steps in180.34/180.55s.
COM2 calculation agrees with simulator within1.08e-5m/s. Extra COM2 loss cut
8tick closed-loop return MAE1.724->.815 noisy,1.586->.930 deterministic. However
32tick error rose7.320->7.614 and5.915->6.465; state8NSE.03239->.03699 (14%worse).
V1 fails its original gate; no actor test or policy improvement claimed.
Initial auxiliary gradient was4.495x state despite scalar loss being only0.5x.

V2 changes only coefficient calibration: auxiliary gradient norm initially0.5x
state, fixed afterward, on training-only data. Same warm model/data/Adam2e-4,
8tick fitting,180s/arm; two new evaluation seeds984103/984104, det/noisy.
Prospective gate for a SHORT8tick actor trial:8tick return MAE>=25% lower in both
modes,32tick MAE<=105% of control,8tick stateNSE<=110%. This new test does not
retroactively pass v1. Five CPU checks pass; original/production untouched.
Primary rationale: GradNorm, https://proceedings.mlr.press/v80/chen18a.html,
shows gradient magnitude matters for multi-loss balance. Our fixed initial
calibration is NOT the adaptive GradNorm algorithm. Prior326.30s fitting extra.
Two free T4s,950s parent/1200s Kaggle cap. Verify actual startup after submission.

Audit exclusions: public CuboiLeo state_spec.py integrates velocities AND free
pose residuals, as our earlier IntegratedWorld did; strict integration is not a
missed fidelity discrepancy. Pinned task has no detected domain randomization
or action delay; equipment command does not alter the inspected fixed physics.
Windows download naming corrected: remote com2/* maps to local com2_model/*
because COM2 and COM2.log are reserved device names. Existing3min heartbeat active.

Termination calibration v1 COMPLETE/analyzed/archived: frozen policy/world deltas0.
Learned versus analytic32tick failure Brier score ratio.815noisy/.734det, but
expected-return MAE ratio.974/.939: fails the predeclared15%both-metrics gate.
Sampled learned failures do not improve; no actor test/promotion. Actual worlds
have minor floating reset divergence (1/3failure difference).149.75/149.31s
workers,230.66s parent; hashes verified, prior fitting extra.
Next preparation: task-aware dynamics fit targeting actual trunk COM2 velocity,
whose direction/speed defines perturbed termination. Same shared fresh replay
and warm model; compare state-only fit with additional COM2-vector prediction
loss. Weight calibrated once on training worlds; policy reward/termination and
production stay unchanged. Previous critic-gradient VaGraM ablation failed;
this uses measured physical targets, not an estimated value gradient.
The COM2 comparison above is now submitted; existing3min heartbeat ACTIVE.

RWM history v1 COMPLETE/analyzed/archived. Same shared-data hashes and frozen
policy delta0;494/442model steps over180.31/180.58s,control/recurrent. Heldout8tick
NSE.04327/.05146;32tick.02366/.02314. Recurrent uncertainty/error correlation.62
at32ticks, but real-outcome calibration worse: pooled noisy32tick return MAE
6.487/6.733,det5.163/5.579; missed failures36.4/39.4%noisy,30.9/37.1%det.
No actor promotion. Small floating-point divergence causes up to4different real
failures between frozen arms; report comparison is descriptive, not an exact
paired CI. Totalworkers325.8/328.6s; parent454.5s; prior326.30s fit extra.
Source rsl_rl_rwm pinned18eebcdd7145284c8d5eed5d8ed1a4b96c649693;32history
GRU256x2 and5bootstrapped residual heads, physicalFK retained. This adaptation's
mean prediction did not solve optimism; not a rejection of full published RWM.

Short-world v2 COMPLETE/analyzed/archived-v2: PPO/candidate49/49actual actor
updates in185.98/185.16s learning; noisy failures23.649/25.300%,det19.745/19.444%.
Noisy returns31.340/28.407; paired return difference95%CI[-5.181,-.619]. No gain,
no promotion. Setup107/108s,checks116/117s,final39s; prior326.30s fitting extra.
Matching the gate increased actor updates but did not improve real outcomes.
Fetch now requires current COMPLETE and requests its exact version; Kaggle can
otherwise return older completed outputs during a newer RUNNING version.
Subsequent RWM history/ensemble calibration is complete; outcomes are above.
Official rsl_rl_rwm pinned18eebcdd7145284c8d5eed5d8ed1a4b96c649693,
read-only sources/license/provenance under research/rsl-rl-rwm. Production intact.
v1 COMPLETE/analyzed/archived: noisy24.174/24.474%real/short,det20.345/19.970%,
45/36actualupdates,178/181s learning; intervals span0, no gain. Its32tick model
gate paused44outeriterations; v2 tests that separate limitation. No promotion.
Calibration COMPLETE: exact frozen weights; final-policy first32noisyticks
real20.12%fail versusmodel12.84%,143missed/268actual failures. Across branch
cohorts8tick return MAE1.18 versus32tick7.07. Concrete model optimism supports
short-rollout test; no speed gain claimed. Primary MBPO source reread.
Completed prophecy-model-rollout-calibration v1: frozen initial96009/finalPPO-WM
policies, same completed fitted world, real versus predicted1/4/8/16/32tick
failure/return calibration. Two new seeds, matched noise, no learning/refitting.
600s parent bound; receipt rollout-calibration-launch.json. Verify startup.
PPO-WM v1 COMPLETE/analyzed/archived: matched183/184s actual learning,
PPO/model noisy23.724/23.574%,det19.970/19.970%, returns slightly worse for model;
intervals include0, no gain. Both actor updates/deltas verified. Prior326.30s
model preparation extra. Next action depends on measured rollout calibration.
PPO-WM control prophecy-ppo-world-race v1 submitted11:59UTC; bootstrap/source
and checkpoint hashes/both actual GPU workers verified54.22s.
Both actual actor update paths verified; candidate first204.71s, native40
minibatch steps, L2delta.011207, KL.006186. Completed outcomes above.
Native PPO on real versus learned32tick rollouts, two free T4s,300s/arm with75s
real checks; parent1000s bound. Same96009/task/Adam/noise/phase/KLguard. All
imagined transitions detached; no dynamics derivative reaches actor. Three CPU
boundary checks pass; original files/production preserved. No paid compute.
Policy-direction v1 COMPLETE/archived: actual signed updates restored exactly;
model KL.05 positive noisy22.072->22.297%,det18.769->18.318%, intervals include0.
No reversed-gradient conclusion or verified gain. Earlier-policy comparison also
failed: PPO/model noisy23.574/24.099%; model returns worse after~237--241s learning.
Existing3min heartbeat ACTIVE. See topic for authoritative job and accounting.
Completed frozen audit proves earlier headroom: noisy first-episode23.12%
versus6.46% mature; continuous26.19/7.20%. Both model deltas0. No catastrophic
hidden reset effect. Normal120tick screens truncate300tick episodes; full noisy
normal failure~4.1--4.4%, versus1.57% short. See topic for exact accounting.
AWRv2 complete/archived, no gain (equal241s PPO/AWR noisy6.156/6.682%).
v4 C51+TD3BC COMPLETE/rejected, archived/analyzed:115actorsteps after51.46s
warmup, noisy failures6.306->66.366% by71.54s; PPO6.306% at62.39s.
Normal rows collapsed too; phase-only explanation insufficient. No promotion.
Existing3min heartbeat active. v3 COMPLETE/rejected,
archived: matched180s noisy failures99.399%C51 versus6.306%PPO, det98.423/4.054%.
Actual793actorsteps verified; no promotion. Qfit quality did not imply policygain.
Sources audited; original checkpoints/production untouched. No paid compute.
Direct tracking-gradient test COMPLETE/rejected:53/55updates,197.4/192.8s
actual learning; PPO/candidate noisy failures6.231/7.658%, det4.204/4.805%,
returns also worse. Capacity/full-phase/stochastic-full also rejected.
Existing3min monitor active. Free only, production/originals preserved.
See Labs/MimicKitTraining/SuperMimicExperiment.md for authoritative job,
recipe deviations, timing accounting and next action.

Previous completed confirmation:
Final phase confirmation v1 COMPLETE about01:28UTC; four workers and downloaded
reports verified. At~486--488seconds actual learning per arm, fixed phase/PPO
noisy failures6.68/7.66% for seed92719 but6.23/6.23% for38147; deterministic
3.75/4.05% then4.35/3.98%. Initial promising result did not replicate reliably.
All actors actually updated128--132times; no failure-rate interval excludes zero.
Tested model-based refinements and advantage-cap change also gave no repeatable
policy-learning advantage. Retain production PPO; no experimental promotion.
Source/CP119475 preserved; production trainers untouched. No paid compute.
No active experiment or new job queued; monitoring heartbeat PAUSED via app.
See Labs/MimicKitTraining/SuperMimicExperiment.md for outcomes, timing and limits.

Previous comparisons:
Free Kaggle H4/H16 accepted70/41updates in184/181seconds including checks.
Matched noisy failures6.53->8.48/7.06%; both seeded initial observations match.
Real forward error0 and actor deltas verified. Exact-reward audit v2 now passed:
local action directions improved actual reward85â€“100% of matched test rows.
H32 exact pilots complete: small step noisy failures6.456->6.306% (not significant),
large step13.063% (rejected). Short-exact H1/H4 at large LR also regressed and
stopped at first check. Small-LR learned/analytic failure variants also regressed
to7.43/6.91% noisy failures; refitted/frozen dynamics8.26/10.36%, no win.
Phase derivative ablation also failed; it was not a sufficient cause. Completed
free exact-critic-race v1,21:57UTC: unchanged PPO versus H16 exact-score method
with real-transition/EMA critic,300s incl90s checks. Startup and both actor
update paths VERIFIED; critic is fitting real transitions. Actual reward and
termination unchanged. No learning
improvement established in that earlier comparison. Heartbeat is now paused;
production untouched. See SuperMimicExperiment current.

Previous noisy PPO/model race: free Kaggle
prophecy-supermimic-noisy-race v1,20:23UTC, startup and both workers verified.
180seconds each, native PPO versus stochastic H1/real-critic model training;
matched real-MuJoCo checks with and without exploration. Prior one-step v2
finished160updates each but4.58/4.95% failures versus original4.20%, no win.
User authorized continued overnight free testing and primary-source research;
heartbeat active, no production changes. See SuperMimicExperiment current section.

Previous one-step pilots v2: retry20:01UTC
returned BOOTSTRAP_STARTED at0.8s. Stalled v1 canceled after authenticated browser
inspection; v2 session361242531 uses compact verified warm-model input. Same
short tests; monitor actual logs, never treat RUNNING alone as startup proof.
Cautious3minute tests still regressed. Direct simulator audit found H1 action directions more
accurate than H4, but improvements mainly raise critic estimates, not immediate
reward. Free Kaggle prophecy-supermimic-one-step-pilots v1 compares imagined
critic fitting versus real-transition fitting plus slow target critic,180s each.
Original119475 policy and saved world model; early regression stops/live logs.
Follow-up heartbeat active every10min; production untouched. See experiment
topic for current job, audit limitations and source receipts.
See Labs/MimicKitTraining/SuperMimicExperiment.md current section.

<a id="training-entry-0422"></a>

**October22 first SuperMimic comparison â€” COMPLETE, adaptation failed:** isolated
free Kaggle two-T4 comparison from locomotion init119475,30min per worker.
Real-MuJoCo final perturbed-loco failures4.17% PPO versus62.99% adaptation;
normal-loco0.087% versus80.16%. Both finished with finite metrics, identical
checkpoint/reset observations and real experimental actor updates. Large
pre-clip gradients accompanied regression. This is our adaptation, not official
SuperMimic code. Do not promote experimental weights. Production untouched;
no further run launched. Reports/curve retained under Saved/MimicKitSuperMimic/.
See MimicKitTraining and Labs/MimicKitTraining/SuperMimicExperiment.md.

<a id="training-entry-0425"></a>

**October22 shared pelvis speed threshold corrected â€” RUNNING:** user requires
max of both get-up peaks for all perturbed rows, since front can roll into back.
Shared149.516cm/s replaces per-motion limits. Resumed latest130296 as
20261022_131128_uefn_getup_pelvismax7_1024, same L4/1,024agents until stopped.
Fixed loss weight recalibrated7%; all18perturbed replay rows share threshold.
New backup/reward/progress verified130307,~15.15k transitions/s. See training
journal opening and getup-pelvis-max receipts. Other settings/loco unchanged.

<a id="training-entry-0426"></a>

**October22 local idle push viewer â€” ready/paused:** http://127.0.0.1:8850/ .
Frozen latest-at-capture locomotion checkpoint0122776, one local CPU agent with
real idle inputs, native240Hz physics/30Hz policy. Limb selection, directional
mass-independent velocity kicks, strength control, reset and pause. Pause/hide
stops simulation and continuous drawing. Verified30.18updates/s and equal1m/s
kicks across hand/foot/pelvis. No cloud/training/Unreal changes. Restart with
Labs/MimicKitIdleLive/start.ps1; see its README and MimicKitTraining opening.


<a id="training-entry-0428"></a>

**October22 recovery horizontal pelvis speed cost â€” RUNNING:** resumed latest
129835 on same L4,1,024agents until stopped. Run20261022_124925_uefn_getup_pelvis7_1024.
Perturbed/perturbed+ only: squared excess above front0.473/back1.495m/s reference
peaks, fixed weight calibrated7%. Verified XY horizontal/Z vertical and pelvis
origin vs COM; pure vertical speed contributes zero. New backup/replay/TB and
129846progress verified (~15.1k transitions/s). Existing foot/AE weights and
normal/loco/physics unchanged. See MimicKitTraining opening and pelvis receipts.

<a id="training-entry-0429"></a>

**October22 recovery foot penalties â€” RUNNING:** resumed latest129347 on existing
L4 0to3wg3r3n926h,1,024 agents until stopped. New run
20261022_122519_uefn_getup_feet7_1024 adds ankle target-velocity and idle-relative
foot rotation costs to perturbed/perturbed+ only, fixed weights calibrated to
7% EACH. Normal/loco/physics unchanged. Latest checkpoint locally/S3 preserved;
new backup, advancing129358 and replay/TB terms verified (~15.2k transitions/s).
See MimicKitTraining opening and getup-foot calibration/verification receipts.

<a id="training-entry-0436"></a>

**October22 recovery resumed after funds outage:** latest127054 locally verified;
replacement L4 0to3wg3r3n926h, $0.59/hour until stopped, exact existing1024-agent
settings. Run20261022_104951_uefn_getup_perturbed_plus_1024 advanced127055->127065,
15.49k transitions/s; new persistent backup/replay/TB verified. Old retained pod
upszb03gy35fzj remains stopped. Locomotion independently resumed by its own chat;
both current TB streams verified. See MimicKitTraining opening and recovery
funds-resume-verification.json. Supersedes prior recovery running-pod status.

<a id="training-entry-0437"></a>

**October22 locomotion resumed after funds shutdown â€” RUNNING:** latest119475
(2,409,365,504samples) locally/persistently verified, optimizer/normalizer restored.
Old L4q764mqd40pabiq unavailable after Runpod shutdown; retained disk preserved.
Replacement L4leuh8va7hfcevy,$0.59/hour,1,024agents until stopped, exact previous
settings/source. Run20261022_104557_uefn_locomotion_pelvis_velocity5_1024,
verified119476->119486 and first backup. TB10-45-57, bridge/dashboard publishing.
Recovery unchanged. See MimicKitTraining opening and funds-resume-* receipts.
Supersedes locomotion status below.

<a id="training-entry-0440"></a>

**October22 locomotion TB refreshed:** local observers restarted; missing event
history restored through2.324B samples, live cards verified17seconds old. Current
run23-17-29 selected. L4 training remained uninterrupted at~19.25ktransitions/s.
Dashboard skips unnecessary replay scans when full-batch counters are available;
bridge polling30seconds,TB cap10unchanged. See MimicKitTraining opening and
Saved/MimicKitLocomotion/tb-refresh-20261022.json.

<a id="training-entry-0441"></a>

**October22 scheduled perturbed+ switch â€” RUNNING:** resumed latest recovery
113353_final (2,076,229,632 samples), locally SHA256-verified and persistent,
as 20261022_013025_uefn_getup_perturbed_plus_1024 on same L4 upszb03gy35fzj,
$0.59/hour until stopped. 307 normal /359 ordinary perturbed /358 perturbed+;
plus179 front and179 back. Root linear and local joint velocities use two
different random locomotion frames; independent isotropic spin magnitude uniform
0â€“700deg/s. Plus head50% failure begins tick100; ordinary stays80. Other settings
unchanged. GPU reset checks passed, advancing113354->113364 at early14.96k
transitions/s; first backup readback verified. Replayer20rows includes9 correctly
labelled perturbed+; TB/bridge publishing. Schedule paused after completion.
See Docs/MimicKitTraining.md and getup-plus-verification.json. Supersedes scheduled
entry below. Locomotion branch untouched.

<a id="training-entry-0442"></a>

**October21 pelvis velocity MSE x5 â€” RUNNING:** pelvis-only 3D linear velocity
contribution multiplied by5 on every locomotion-branch row (normal/perturbed,
idle/loco), retaining body mean and AE/MSE handoff. Latest99574_final
(1,757,249,536samples) locally/persistently verified and resumed as
20261021_231729_uefn_locomotion_pelvis_velocity5_1024, sameL4q764mqd40pabiq,
1,024agents,$0.59/hour until stopped. Verified99575->99585 at18.56ktransitions/s,
first backup verified, actual20row replay confirms new weighting. Other losses
and recovery branch unchanged. TB23-17-29; see MimicKitTraining opening and
Saved/MimicKitLocomotion/pelvis5-* receipts. Supersedes loco status below.

<a id="training-entry-0443"></a>

**October21 recovery perturbed+ switch scheduled:** in two hours, approximately
October22 01:16 Europe/Warsaw, resume latest with half the perturbed rows assigned
new initial velocities. Root linear velocity and local joint velocities come
from two different random locomotion frames; independent random 3D spin has
uniform magnitude 0â€“700 deg/s. Only these rows delay the 50% head-height failure
check from tick80 to100. Other settings unchanged. Implementation is scheduled,
not yet deployed. Plan Saved/MimicKitEquipment/perturbed-plus-switch.json;
heartbeat switch-half-of-perturbed-get-ups-to-perturbed. Preserve loco branch.

<a id="training-entry-0444"></a>

**October21 speed-loss TB card fixed:** dashboard whitelist omitted the already
logged loss/extremity_speed_excess. Added mapping, backfilled31points exactly,
restarted local dashboard only(PID2912), ongoing updates enabled. Trainer/GPU
uninterrupted. TB22-48-04 filtered to new card; see MimicKitTraining opening.

<a id="training-entry-0445"></a>

**October21 locomotion soft speed loss â€” RUNNING:** both hard speed-limit tries
stale. Restored pre-change98733_final(1,729,691,648samples), optimizer/normalizer
included. Keep150%foot/hand thresholds; idle uses walk backward. Speed no longer
terminates: squared excess cost with fixed3.20399479weight, calibrated to15%of
existing loss on violating frames. COM2 conditions unchanged. New run
20261021_224804_uefn_locomotion_speed_loss_1024 on sameL4q764mqd40pabiq,
1,024agents,$0.59/hour until stopped. Verified98734->98754,18.53ktransitions/s,
new backup verified; replay15overspeed frames continue and reward matches cost.
TB22-48-04. Recovery untouched. See MimicKitTraining opening and speed-loss receipts.
Supersedes hard speed termination entries below.

<a id="training-entry-0446"></a>

**October21 locomotion speed limits both150% â€” RUNNING:** feet raised135->150%,
hands unchanged150%, idle still uses matching walk backward. Latest99151_final
(1.743B) locally/persistently preserved, resumed20261021_221827_uefn_locomotion_extremity150_1024
on same L4q764mqd40pabiq,1,024agents,$0.59/hour until stopped. Verified99152->99172
at18.47ktransitions/s, first backup verified. TB22-18-27. Only speed-reference
artifact changed; recovery unchanged. See MimicKitTraining opening and speed150 receipts.
Supersedes earlier locomotion135%foot limit below.

<a id="training-entry-0447"></a>

**October21 persistent replay/checkpoint cleanup completed:** user approved deleting
the 468 intermediate physical UEFN checkpoint archives containing old replays.
Deleted exactly that list: 21,375,033,969 bytes (21.38 GB). Verified every deleted
key absent and all 14 protected latest/final saves present, including newer saves
found during execution. Training was not interrupted; local files, datasets,
source packages and TensorBoard logs untouched. Receipt:
Saved/MimicKitEquipment/replay-cleanup-20261021/completed.json.
This was a one-time cleanup, not a change to automatic retention.

<a id="training-entry-0448"></a>

**October21 locomotion extremity-speed limits â€” RUNNING:** perturbed rows fail
above135%foot/150%hand reference maximum in moving pelvis frame; idle uses
matching walk backward. Latest98733_final locally/persistently preserved;
resumed20261021_220225_uefn_locomotion_extremity_speed_1024 on replacement
L4q764mqd40pabiq,$0.59/hour,1,024agents until stopped. Verified98734->98754,
18.44k transitions/s, first backup readback verified. Replay5speed crossings
all terminate at first eligible tick. TB22-02-25. Initial startup table-shadowing
bug fixed/tested; old A40 stopped and unavailable. Recovery unchanged.
See MimicKitTraining opening. Supersedes loco status below.

<a id="training-entry-0449"></a>

**October21 locomotion perturbed idle pose MSE x5 â€” RUNNING:** position and
rotation only, perturbed ordinary idle only, across early MSE/handoff/full MSE.
Existing early coefficient0.01062843 retained; AE/velocities/normals/loco and
recovery untouched. Resumed preserved97272_final (1.682B samples) as
20261021_205453_uefn_locomotion_perturbed_idle_pose5_1024, same A40,$0.59/hour,
1,024agents until stopped. Advancing97273->97283,early14.0k transitions/s;
new backup persistent-verified. TB20-54-53. Scope tests and receipt details in
MimicKitTraining opening; Saved/MimicKitLocomotion/idle-pose5-*.
Supersedes earlier locomotion status below.

<a id="training-entry-0450"></a>

**October21 perturbed get-up jump termination â€” running:** pelvis worldZ
>=93.457782cm fails from tick6; first5ticks exempt, normals untouched. Existing
100failure cost/no success bonus. Latest104663_final locally/persistently
preserved, resumed20261021_200623_uefn_getup_pelvis_ceiling_1024 on sameL4,
1,024agents/until stopped. Verified104674 at~15.31ktransitions/s,backup and
11actual replay jumps terminated on first eligible crossing with penalty.
Previous success gates/all other settings retained; locomotion untouched.
See MimicKitTraining opening and pelvis-ceiling-verification.json.


<a id="training-entry-0451"></a>

**October21 locomotion early MSE+AE RUNNING:** user-requested added MSE
shares the AE fade: (1-mix)*AE + [mix+0.01062843*(1-mix)]*bodyMSE,
30ticks early/30ticks handoff. Calibration matches mean early costs~0.299 each;
late MSE, normals, physics/optimizers unchanged. Resumed preserved96009_final
(1.640B samples) on same A40wjxv6qigq3dy9o,$0.59/hour until stopped,1,024agents.
Run20261021_200213_uefn_locomotion_ae_earlymse_yaw180_1024, TB20-02-13.
Advancing96010->96020,early14.3k transitions/s,new backup persistent-verified.
Recovery untouched. See MimicKitTraining opening and early-mse verification
receipts in Saved/MimicKitLocomotion. Supersedes earlier locomotion status.

<a id="training-entry-0453"></a>

**October21 perturbed recovery success tightened / running:** exact screenshot
rollout103985 gives feet threshold13.034895cm and |head vertical speed|<2.103453m/s,
in addition to head>90%idle height. Both feet must pass; body-origin worldZ.
Latest104197_final saved locally/persistently before same-L4 restart as
20261021_194738_uefn_getup_success_gates_1024,1,024agents,until stopped.
Verified104208 at~15.85ktransitions/s, new persistent backup, all6recorded
successes satisfy new gates. Other settings unchanged; locomotion untouched.
See MimicKitTraining opening and success-gates-verification.json.


<a id="training-entry-0456"></a>

**October21 locomotion RUNNING with1,024 agents:** user-selected resume from
preserved production91895_final (1.506B samples), not sweep weights. New A40
wjxv6qigq3dy9o at$0.59/hour until stopped; L4 unavailable. Run
20261021_171453_uefn_locomotion_ae30_mse30_yaw180_1024. Settings unchanged except
agent count; pinned512-only startup gate corrected. First attempt failed before
training and stopped billing automatically; corrected run advances91896->91906,
early13.6k transitions/s. First checkpoint persistent-readback verified. Both
optimizer states/normalization restored. Recovery stays stopped. TB17-14-53;
Saved/MimicKitLocomotion/worlds1024-live-verification.json; topic opening has
source/backup/setup details. Supersedes stopped-production statements below.

<a id="training-entry-0457"></a>

**October21 recovery resumed with1,024 agents:** latest99984_final retained;
new20261021_171139_uefn_getup_ae10_1024 on L4upszb03gy35fzj/$0.59hour,
until stopped. Optimizer/normalizer restored; other training settings unchanged.
Verified99985â†’99995 (~15.15k transitions/s early), persistent backup and replay.
Removed obsolete equipment512-agent launch restriction after first attempt
stopped automatically before training. Original/replacement retained pods
unavailable; both stopped. Locomotion untouched. See MimicKitTraining opening
and Saved/MimicKitEquipment/getup1024-verification.json.


<a id="training-entry-0458"></a>

**October 21 isolated locomotion sweeps â€” finished; GPU stopped:** ten
configurations screened from protected checkpoint91895_final. No verified
learning-speed winner: rollout64+LRx2 gave27.40% failures versus baseline27.67%,
within evaluation uncertainty. 1,024 worlds processed transitions1.68x faster,
but evaluation velocity/observation hashes differed; learning result excluded.
User requested wrapping up; longer confirmation cancelled without a completed
comparison. Separate A40a9y7igarhig19j confirmed EXITED, estimated GPU cost$1.14.
All seven production checkpoint/source/control files rehashed unchanged. Both
production branches stay stopped; no settings promoted. Evidence and stop/
backup receipts: Saved/MimicKitLocomotionSweeps/20261021. Final research/report:
Saved/MimicKitLocomotion/research-20261021/results.md. See topic opening.

<a id="training-entry-0460"></a>

**October21 recovery stopped / latest preserved:** user requested download then
stop. Final99984 at1,638,154,240samples verified locally and in persistent storage;
L4w9aq90rzkg1d0g confirmed EXITED. Prepared recovery resume pointer updated.
Final TB/replay synced; recovery bridge stopped. Locomotion untouched (its pod
independently reported EXITED). See Docs/MimicKitTraining opening and
Saved/MimicKitEquipment/stopped-latest-20261021.json. Supersedes running entry.


<a id="training-entry-0461"></a>

**October21 locomotion STOPPED by user:** final91895 checkpoint downloaded
and SHA/ZIP verified locally, preserved in persistent storage. L4rjsan0uitu03qd
confirmed EXITED; GPU billing stopped, local observers/active marker cleared.
Saved/MimicKitLocomotion/preserved-latest/20261021_091005_uefn_locomotion_ae30_mse30_yaw180_512/checkpoint_0091895_final.zip.
Recovery branch untouched. See MimicKitTraining opening and user-stop receipts.

<a id="training-entry-0472"></a>

**October21 recovery AE regularizer running:** user restores frozen AE on
perturbed get-ups only, additive to full position MSE. Fixed weight.2752568
calibrated for10% combined pose+AE cost on latest88363_final's evaluation.
Latest saved locally/S3 before resume; normal rows/settings unchanged. Live
20261021_091317_uefn_getup_ae10_512 on L4w9aq90rzkg1d0g until stopped, $.59/hr;
trainer696/guard697,bridge13512/dashboard1724. Verified88384 at~9.29ktransitions/s,
new checkpoint readback and actual18perturbed AE/2normal zero-AE replay rows.
See MimicKitTraining opening and getup-ae calibration/verification receipts.

<a id="training-entry-0473"></a>

**October21 locomotion AE30/MSE30 â€” running/verified:** latest78988_final
(1.294B) preserved locally/persistently, resumed sameL4rjsan0uitu03qd until-stopped.
Perturbed only:AE through30ticks,linear blend toMSE at60;originalAEweight6.94265826.
Normal rows/settings unchanged. Live20261021_091005_uefn_locomotion_ae30_mse30_yaw180_512,
trainer701/guard702;78989â†’79009 verified,~11.65k transitions/s,newbackup verified.
Replay confirms0/.5/1tracking weights at30/45/60. Recovery branch untouched.
See MimicKitTraining opening and Saved/MimicKitLocomotion/ae30-verification.json.

<a id="training-entry-0477"></a>

**October21 recovery resumed:** verified85149(1.395B) after storage cleanup,
same settings, replacement L4w9aq90rzkg1d0g at$0.59/hour until-stopped.
Old recovery GPU unavailable; retained disk preserved. Locomotion managed in
separate chat. Run20261021_074429_uefn_limp_floor_512,trainer479/exitguard480;
verified85150â†’85170 at~10.63k transitions/s and new85150 persistent readback.
Bridge18464/dashboard7392; TB and20-row replay available. Exact saved recovery
source retained via SHA-pinned launcher verification. See MimicKitTraining.

<a id="training-entry-0478"></a>

**October21 locomotion resumed:** latest75533 (1.238B samples), unchanged
settings and until-stopped authorization. Old L4 could not restart; replacement
L4rjsan0uitu03qd at$0.59/hour, live20261021_074500_uefn_locomotion_mse_yaw180_512.
Trainer481/exitguard482,bridge4900/dashboard22724. First75534 checkpoint
backup verified after fresh checkpoint-sized storage write/readback. Recovery
branch untouched. See MimicKitTraining opening and locomotion resume receipt.

<a id="training-entry-0479"></a>

**October21 authorized checkpoint cleanup:** latest recovery85149(1.395B) and
locomotion75533(1.238B) downloaded, SHA256/ZIP verified, preserved locally in
each branch's preserved-latest folder and in persistent storage. User-authorized
older physical loco/get-up checkpoints/replays removed:46.58GB persistent,
5.26GB local. Datasets, code, TB history, crawl/other Unreal models untouched.
No training restart. See MimicKitTraining opening and cleanup-20261021 receipts.

<a id="training-entry-0480"></a>

**October21 training status correction:** both Runpod pods are now EXITED.
Follow-up confirms shared persistent storage quota exhausted: even18-byte
PutObject fails QuotaExceeded. Failed-backup shutdown is the strong common
explanation; exact exit logs still unavailable. Free safe storage and verify
checkpoint-sized backup before any paid restart; no user files deleted here.
Locomotion stopped October20 22:01:00 Warsaw; recovery stopped22:01:37.
Runpod labels both `Exited by user`, but the caller/cause remains unidentified;
do not infer a user instruction or a training crash from that label. Recovery
control still says until-stopped. No restart performed. Recovery replay and
saved evaluation metrics recovered through85149 (1.395B samples); missing raw
training events remain unavailable. See MimicKitTraining opening for evidence.

<a id="training-entry-0481"></a>

**Independent locomotion branch â€” October20, running and verified:**
User resumes preserved pre-split73832_final(1.210B samples) on a NEW L4,
cb2i8leh2qpjdf at.59/hour until user stops it ("ad vitam" supersedes8hours).
All controls in Saved/MimicKitLocomotion, separate from recovery
Saved/MimicKitEquipment/new5546ihvxeax; recovery training untouched.
7%idle/93%loco, each30%normal/70%perturbed; no get-ups or AE.
Pure tracking MSE fromtick0; perturbation yaw[-180,+180],initialCOM2 velocity
preserved;120tick perturbed horizon,300normal. Existing termination rules/
penalties,50/50walk/run and split-checkpoint optimizer settings retained.
Live run 20261020_211208_uefn_locomotion_mse_yaw180_512, trainer435/exitguard436.
Verified advancing73833â†’73913, persistent checkpoint73833 readback, actual AE
not loaded, correct row allocation and120tick replay horizon; ~11.4â€“11.6k
training transitions/s. Bridge25868/dashboard27124; setup watchdog released
only after progress/backup verification. Recovery pod/control hashes unchanged.
See MimicKitTraining opening and deploy_locomotion_branch.py.

<a id="training-entry-0484"></a>

**Limp blend floor correction â€” October20 19:34, verified running:**
Resumed latest79848_final, preserved locally and persistent readback verified,
as20261020_193455_uefn_limp_floor_512. Perturbed starts now receive minimum
upward root shift to clear every collider AFTER blending; joints/orientation/
XY/velocities unchanged. GPU batched FK/support only at reset, no physics-step
projection.42,020offline cases and18actual new replay starts clear floor.
Same L4new5546ihvxeax,trainer849/exitguard850;bridge12596/dashboard22876.
Verified79869advancing/79849backup; handoff watchdog released.
Early throughput10.69k transitions/s versus10.41k before: no observed slowdown
in this short comparison. All other curriculum/reward settings unchanged.
See MimicKitTraining opening and limp-floor verification receipts.

<a id="training-entry-0485"></a>

**Limp blend floor defect â€” October20, diagnosis preceding correction:**
Exact screenshot step79324 row11 reconstructed within1.42micrometres.
79.1% whole-pose blend to limp index31 places right hand44.5cm underground,
head25.8cm; saved limp endpoint only0.9cm penetration. Intermediate blended
pelvis height fails to clear the rotated/articulated body.16/18 replay starts
exceed5cm. Needs floor support recomputation after blending, at reset only.
Diagnostic turn did not modify or stop training; subsequently corrected above.

<a id="training-entry-0486"></a>

**Recovery limp curriculum â€” October20 19:09, verified running:**
User marks183047 stale; restart its initial79023_final, restore noise.075/
GAE.98/previous MSE leeway, retain50/50front/back.154normal/358perturbed,
normal77frame0/77random. Perturbed poses uniformly blend vanilla frame0 to
saved limp whole pose INCLUDING pelvis position/rotation; velocities unchanged.
Failure low-head check tick80 instead60. No AE or new physics changes.
Current20261020_190959_uefn_limp_blend_balanced_512 on same L4new5546ihvxeax,
trainer600/exitguard601,until stopped. Verified79044 advancing at~10.5k
transitions/s and79024 persistent backup. Handoff watchdog released.
Bridge11944/dashboard21884. See MimicKitTraining opening for details.

<a id="training-entry-0487"></a>

**Recovery settings restored â€” October20 18:30, verified running:**
Current20261020_183047_uefn_normal_balanced_no_leeway_512 resumes latest
79023_final preserved locally and in S3. Noise.05,GAE lambda.95,no position-MSE
leeway;front/back50/50,each128frame0+128random-frame. Fixed correlated motion/
start selectors by stratifying starts within each motion. No stiff/limp deployment.
Two startup-only errors on removed leeway compatibility/metadata fixed;
failure guards stopped billing, no checkpoint updates/loss in failed starts.
Old L4 unavailable after stop; replacement L4new5546ihvxeax at.59/hour,
trainer422/exitguard423,until stopped. Verified79034 advancing and79024 backup;
setup watchdog released. Bridge17828/dashboard15268. See topic opening.

<a id="training-entry-0488"></a>

**Recovery start split â€” October20 17:14, verified running:**
Current run20261020_171428_uefn_normal_back80_half_random_512 resumes latest
77390_final (1,267,974,144 samples), preserved locally and persistent readback
verified. User changed only start distribution:256normal frame0 +256normal
random-frame rows;410back/102front retained. No stiff/limp/perturbed rows.
Same L4rovwuwstkm0s7r,trainer729/exitguard730,until-stopped authorization.
Verified iteration77521 advancing; checkpoint77491 backup verified.
Bridge448/dashboard8920 publishing; handoff watchdog released after verification.
See MimicKitTraining opening; supersedes frame0-only setup below.

<a id="training-entry-0489"></a>

**Stiff / limp initialization datasets â€” October20, prepared only:**
User names the rotated/grounded1,000 poses "stiff inits". Derived "limp inits"
by simulating each independently for10policy frames (80physics steps,1/3second)
with all actuators disabled, gravity and training contacts active. Native
configured MuJoCo CPU, same model construction/profile as training.
Saved/MimicKitEquipment/limp-inits/corpus.npz includes actual final poses and
velocities, with source index mapping. No warnings. Soft contacts leave median
0.94cm / maximum3.14cm floor penetration; retained exact snapshots, no correction.
Preview http://127.0.0.1:8843/Saved/MimicKitEquipment/limp-inits/.
Training untouched. See MimicKitTraining opening.

<a id="training-entry-0491"></a>

**Random recovery poses â€” October20, whole-body rotations baked:**
The1,000 retained poses now also have a separate rotated/grounded dataset at
Saved/MimicKitEquipment/random-phat-poses-grounded/corpus.npz. Uniform SO(3)
root orientations, exact same local DOFs, zero velocities; minimal root height
against Z=0 using every collider. All1,000 nonpenetrating; lowering any pose
1micrometre causes penetration. Preview opened at
http://127.0.0.1:8843/Saved/MimicKitEquipment/random-phat-poses-grounded/.
Upright source preserved. Not deployed to training. See MimicKitTraining opening.

<a id="training-entry-0492"></a>

**Random recovery initialization corpus â€” October20, awaiting visual approval:**
Retained the exact first1,000 independent PHAT-admissible poses, pelvis fixed upright at
Z0.931191m, zero velocities. First10 shown in
http://127.0.0.1:8843/Saved/MimicKitEquipment/random-phat-poses/.
All14,000 retained joint cases accepted by the project Jolt limit probe; current saved
PHAT fingerprint verified. No floor/self-collision filtering (133 floor overlaps).
Poses1,001â€“1,500 archived into Windows Recycle Bin at user's request; preview
and generator now retain1,000, preserving the original sampled prefix.
Not deployed to training; current normal-back80 run left untouched. User must
vet before initialization changes. See MimicKitTraining opening.

<a id="training-entry-0494"></a>

**MimicKit temporary normal/back focus â€” October20 15:50, verified running:** user
requested100% normal get-ups,100% frame0,80% back. Latest recovery74681_final
downloaded and S3 SHA verified. First154538 startup caught a body-name variable
shadowing error; guard stopped billing. Fixed/tested, runtime restored on same
L4. New155034_uefn_normal_back80_frame0_512,trainer483/guard484 until stopped. Fixed410back/
102front rows;0perturbed/random-frame. No reward change: suggested normal
completion bonus has not been authorized/applied. Prior recovery50/50 plan
saved normal-back80-previous-plan.json; no automatic switch-back scheduled.
Live batch verified512normal frame0,410back/102front,0perturbed/random/prior.
First74682 backup verified; replayer20normal rows and failure card working.
Mixed73832 checkpoint remains preserved for loco.

<a id="training-entry-0497"></a>

**MimicKit recovery/locomotion split â€” October20 15:14, verified running:** user now
wants separate policies. Latest mixed checkpoint73832_final downloaded locally
and verified against S3 SHA221ed14975999aab1846e53758113bb228418827acd4edbf8403ca1b05ba3699.
Preserve it for the user's locomotion fork; receipt
Saved/MimicKitEquipment/recovery-split-loco-fork-checkpoint.json. This chat owns
recovery-only run20261020_151434_uefn_recoveries_only_512 on existing L4
rovwuwstkm0s7r, trainer2478/guard2479. Requested512 rows:128 normal frame0,
128 normal random frames,256 perturbed with existing2:1 upper-half skew.
Live cohorts verified exactly; first73833 backup verified,73843 advancing at
~8ktransitions/s. Mixed starting checkpoint has1,209,679,872samples; preserve it.
Replayer20 get-up rows and both failure cards verified. **Locomotion fork must use separate run/control
state and must not stop or repurpose this recovery pod.** See topic opening.

<a id="training-entry-0499"></a>

**MimicKit settings adopted â€” October20 14:10:** user approved noise0.075 and
GAE lambda0.98 from the completed comparison. Active
20261020_141039_uefn_getup_success_value_512 resumes latest72108_final/
1,181,433,856 samples, preserved locally and verified in S3. Same L4, until
stopped; trainer2154/guard2155, bridge25552/dashboard21856. Actual post-restore
noise verified0.075 and GAE0.98. Normal get-up failure card now counts all
completed normal get-up episodes every10updates, same cadence as perturbed
cards. Normal/perturbedâˆ’100 failure costs and success fix retained. First72109
backup verified;72119 advancing at~7.9ktransitions/s. See topic opening.

<a id="training-entry-0500"></a>

**Focused comparison complete â€” October20 13:55:** noise.075/GAE.98 modestly
better than current.05/.95 with success fix: failures30vs36 at64updates,
23vs32 at128,928 identical get-up starts; training411vs408seconds. No normal
loco regression. One training seed, short horizon; both test configs predate
normal-get-upâˆ’100 change. No alternative applied. Queue1224 exited.
Main133905 continues with normal-get-upâˆ’100,71741/1.175B,~8.3ktransitions/s,
backup71641 verified. See MimicKitTraining opening.

<a id="training-entry-0501"></a>

**MimicKit normal-get-up penalty â€” October20 13:39:** user requested sameâˆ’100
failure penalty for normal get-ups. Active133905_uefn_getup_success_value_512
resumes latest71440_final/1,170,489,344, locally/S3 verified. Trainer1587/guard1588,
same L4 and until-stopped budget. First71441 backup verified. Normal completion/
timeout unchanged, perturbed success fix retained. Focused comparison1224 was
paused during handoff and is resumed; both copies retain the frozen pre-change
objective for a fair comparison. Details in MimicKitTraining opening.

<a id="training-entry-0502"></a>

**MimicKit focused comparison requested â€” October20:** user now explicitly asks
to retry noise.075/GAE.98 against current.05/.95 with success fix. Bounded two-way
comparison queue1224,128updates each from70639, held-out evaluation at64/128.
No broader sweep or automatic live setting change. Main130053 continues unchanged.
See focused-success-launch.json and MimicKitTraining opening.

<a id="training-entry-0503"></a>

**MimicKit sweeps stopped â€” October20 13:15:** user objects to repeated sweeps.
Queue551 and its process group stopped, cancel.request set; do not restart
comparisons automatically. Main130053 remains training,70890/1.161B samples,
no failure. Earlier completed sweeps showed only modest improvement; no major
learning-speed gain established. Latest70639 baseline894/928 successes versus
current settings895/928 after64updates; other latest variants incomplete.
Keep live settings unchanged. See MimicKitTraining opening.

<a id="training-entry-0504"></a>

**MimicKit corrected resume â€” October20 13:01:** active
20261020_130053_uefn_getup_success_value_512, from70639/1,157,365,760 samples,
with known success value100. Same L4rovwuwstkm0s7r,.59/hour until stopped;
trainer444/exit guard445, bridge21024/dashboard29160. First70640 S3 readback
verified. Isolated corrected-success sweeps queue551 now starts from70639 too,
not the superseded67931. Results pending. See MimicKitTraining opening.

<a id="training-entry-0505"></a>

**MimicKit stopped by user â€” October20 12:55:** rollback67931 was too early.
Trainer saved68077; local download matches verified S3 SHA. Sweeps cancelled;
owned L4rovwuwstkm0s7r confirmed EXITED, billing stopped. User points to the
failure-curve trough immediately before its rise around1.159B. Selected retained
70639/1,157,365,760 samples (6.20% reported failure), last saved checkpoint before
the trough/rise; downloaded and ZIP checked. Do not reuse67931 or resume sweeps
from it. Training remains stopped. See latest MimicKitTraining opening.

<a id="training-entry-0506"></a>

**MimicKit resumed â€” October20 12:46:** active
20261020_124643_uefn_getup_success_value_512 on L4 rovwuwstkm0s7r,
.59/hour until stopped, trainer484/exit guard485. Rolled back to verified67931;
head success value100 enabled. First new67932 checkpoint S3 readback verified;
steps advanced to67952/1.11334B, ~8.1k transitions/s before sweep load.
Deleted69 old local replay JSONs,1.97GB; checkpoints/TB retained. No eligible
standalone old rollouts on persistent volume, no persistent deletion.
Storage API access recovered across datacenters without persistent cleanup;
underlying provider cause unknown. All temporary CPU helpers stopped, no relay.
Corrected-success learning sweeps resumed (queue577), results pending.
See opening of Docs/MimicKitTraining.md.

<a id="training-entry-0507"></a>

**MimicKit storage investigation â€” October20 12:31:** no trainer running;
latest L4 9r63p3vlvogqz5 and temporary CPU helper both confirmed stopped.
Full runtime SHA-verified locally with AWS downloader; pod S3 requests still
time out. Sudden underlying cause unproven. CPU direct mount listed files,
but full reads/relay not yet verified. Additional.06/hour relay approval pending;
user asks for root cause instead. See opening of Docs/MimicKitTraining.md.

<a id="training-entry-0509"></a>

**MimicKit rollback authorized â€” October20:** user now requests resume before
stalling, then continue sweeps.67931_final/1.113B selected with buffer before
known-good69138, local+fresh S3 verified. Explicit head-reset success value100
implemented/tested (99 bonus once, zero bootstrap, perturbed get-ups only).
Old L4 unavailable; replacement iiprikebnm51jl setup blocked by persistent-storage
timeouts, finally HTTP524. Replacement confirmed stopped12:09 before10minute
cutoff; both GPUs off. No trainer or new sweeps started. Code/checkpoint prepared
and tested, locally and S3 verified before allocation; no disk-full evidence or
deletion. Resume remains pending storage access. See
[MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0510"></a>

**MimicKit held â€” October20 11:38:** user asked to investigate head-reset avoidance
before restarting. Owned L4 ka68jrougesuit confirmed stopped. Latest70939/1.162B
checkpoint downloaded locally, SHA matched retained disk; S3 readback timeout
stopped previous trainer at71039 (not saved).70939 persistent verification pending.
Offline replay confirms get-ups hovering85â€“87% and timing out while earning~.85/tick.
Success has no explicit credit; TIME reset bootstraps poorly anchored final-state
critic estimates. Proposed known success value, no reward changes deployed.
All learning ablations/confirmation finished; candidate noise.075/lambda.98 offers
modest gain and better normal-get-up retention; not deployed. Details and resume
constraints in [MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0511"></a>

**MimicKit harder get-up sampling â€” October20 09:46:** resumed verified latest
69138_final with2/3 of perturbed get-up starts above50% strength,1/3 below.
Active094614_uefn_getup_skew_linear_512, trainer8547/guard8548 on existing L4,
until stopped; other training settings retained. Sequential disposable learning
ablations running; no candidate deployed. See [MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0513"></a>

**MimicKit LR comparison â€” October20:** isolated10-full-update2x/4x/8x tests
finished. On928matched get-up starts: baseline794successes,2x792,4x792,fixed8x787.
8x hits guard8of10updates; no demonstrated gain over current2x. Live7410 unchanged.
Single training seed/short horizon; do not claim a long-run winner.
Details: [MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0514"></a>

**MimicKit continuation â€” October20 08:57:** user authorized double actual actor
LR and the verified observation optimization. Latest67931_final/1.113B samples
preserved locally and S3 before resume. Active085731_uefn_lr2_graphed_linear_512,
L4ka68jrougesuit, trainer7410/guard7411, until stopped. LR5.625e-7â†’1.125e-6;
Adam state/KLguard retained. Observation graph/device quaternion optimization and
replay fixes deployed; reward/physics/distribution unchanged. First new backup
verified; details in [MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0515"></a>

**MimicKit get-up learning audit â€” October20:** live run unchanged. Failure rate
still improves slowly (~18.3â†’17.8%); remaining failures concentrate in strongly
perturbed front starts. Actual restored actor LR is5.625e-7 (1/8 YAML), inherited
from earlier guard reductions, not a new slowdown. Isolated matched update favors
a2x LR trial;8x worsened getup surrogate. No tuning deployed. See
[MimicKitTraining](Docs/MimicKitTraining.md) for measured counts and limitations.

<a id="training-entry-0516"></a>

**MimicKit replayer repair â€” October20:** valid recordings from the new locomotion
failure-penalty run were rejected because the replay reward check omitted that
penalty. A second downloader retry bug then replaced the archive with its last
chunk. Both repaired locally; cloud trainer4368 unchanged and still advancing.
Failed downloads now restart from byte0 and preserve existing valid rollouts.
Details and verification: [MimicKitTraining](Docs/MimicKitTraining.md).

<a id="training-entry-0525"></a>

**Motion AE size comparison â€” October 19 complete:** fresh 2x512/latent128 trial
on the identical corrected 64-motion features, splits, normalization, sampling and
12,000-update protocol. Best validation checkpoint: step 12,000. Train/validation/
test MSE .001244/.014059/.012319 versus 3x1024 .000997/.030460/.029142.
Smaller model improves validation 53.84%, test 57.73%; validation/train ratio drops
30.56x to 11.30x, so a gap remains. Single-seed comparison, not independent-motion
validation. Recommended smaller portable bundle: Saved/MotionRegularizer-2x512;
prior larger bundle remains Saved/MotionRegularizer. No controller changes.
Evidence: Saved/RoboticMotionAE/20261019_mse_fullbody/architecture-comparison.json
and run_2x512. Full topic: Labs/RoboticMotionAE/README.md.

<a id="training-entry-0526"></a>

**Motion AE correction â€” October 19 complete:** replaced the rejected 474-clip
model with a fresh AE on 64 motions: 12 existing trimmed retargets and the exact
full-body Physical Loco (2) MSE targets (48 omni, 2 idle, 2 front/back get-ups).
Drawn/unarmed variants included. All 52 MSE PKLs are byte-identical to the stopped
47039 deployment; no added projection, foot displacement or upper-body freezing.
Verified both arms articulate in every omni. Fresh 3x1024/latent128 trained 12,000
updates; selected step 12,000, train/validation/test MSE .000997/.030460/.029142.
The train/holdout gap remains a documented limitation. Portable export, standalone
loading, input gradients and heading invariance passed. Active bundle and neutral
integration instructions: Saved/MotionRegularizer. Rejected bundle archived under
Saved/RoboticMotionAE/20261019_loco/rejected-bundle. Viewer 8875 shows 64 motions.
Evidence: Saved/RoboticMotionAE/20261019_mse_fullbody. Policy remains stopped;
no Unreal/PHAT changes. Full topic: Labs/RoboticMotionAE/README.md.

<a id="training-entry-0543"></a>

**Crawl stopped at user request â€” October17:** user cancelled the additional
hour. Stop request reached run20261017_135639_uefn_crawl_velocity_512;
checkpoint1628 was saved and checksum-verified locally (SHAb2d38e957d29).
Owned pod o6qhah385ykhhx explicitly stopped; API confirms EXITED. Active run
marked stopped, latest verified pointer updated. No further training restart
authorized. Receipts: Saved/MimicKitCrawl/user-stop-confirmed.json and
local-backup-status.json. The previously planned14:58 finish is cancelled.

<a id="training-entry-0544"></a>

**Additional crawl hour startup (now stopped) â€” October17:** previous35-minute run
20261017_130908_uefn_crawl_velocity_512 finished cleanly and pod stopped.
Final checkpoint1612_final is locally checksum-verified (SHAaafec06143b4),
26,427,392 samples. User requested one additional hour; continuation startup
uses that final checkpoint and identical current PHAT/motions/configuration.
New run20261017_135639_uefn_crawl_velocity_512 started at13:58:10 Warsaw,
resuming at iteration1613 with optimizer/normalizers restored. First new
checkpoint1613 is checksum-verified locally. Training stops14:58:10; saving/hard shutdown by
15:00:55. Runtime deadline is updated locally/remotely and local checkpoint
helper reloads it. Startup connection timeout and integer-duration argument
bug were corrected before the successful learner launch. Receipt:
Saved/MimicKitCrawl/updated-training-20261017/added-hour-receipt.json.
No AE retraining in this extension; previous times below are historical.

<a id="training-entry-0545"></a>

**Updated-source AE completed /35-minute policy continuation running â€” October17:**
current AE run20261017_123736_updated_crawl_idle_2x512 uses edited native crawl
and current idle plus unchanged two LAFAN clips. Same2x512/latent128; best1500,
validation0.0612601, stopped3500/75.1seconds; scorer/export checks pass.
No AE policy reward. User authorized latest crawl checkpoint finetuning with
new PHAT for35minutes. Latest verified local archive1311 contains21,495,808
samples and saved actor/critic optimizers/normalizers. Updated planted crawl
reference installed (SHA02bcdbbf559e); idle unchanged. Full5% upper-body margin
passes103,456 Jolt checks; current-PHAT physics/PPO preflight and final saved
checkpoint rollout pass. Dynamic hand penetration still reaches2.69cm; no
perfect-contact claim. Run20261017_130908_uefn_crawl_velocity_512 is advancing
on owned L4 o6qhah385ykhhx with exact current PHAT/reference hashes. First new
checkpoint1312 is checksum-verified locally and in cloud; optimizer/normalizers
restored. Latest live verification reached1332 with no fatal failure.
Training runs35minutes from actual start13:10:51 Warsaw, stopping13:45:51;
saving and hard shutdown by13:48:36. Local/remote guards and backup helper use
the revised deadline, excluding startup retries (missing ephemeral runtime,
then upload timeout; fixed by restoring cache and reusing identical retained CP).
User-requested checkpoint cleanup kept1311 and the new run; removed9 local,
7 retained-pod and10 cloud archives, freeing300/237/312MB respectively.
Removed stale cloud pointers; current local verified receipt points to1312.
See current crawl topic and updated-training-20261017 receipts for evidence.

<a id="training-entry-0549"></a>

**Planted-hand arm IK candidate â€” October17:** user requested fixing excessive
upper-arm rotation while keeping hands planted and seeing the difference.
Review-only candidate in Saved/MimicKitCrawl/constrained-ik/crawl.pkl; existing
policy clip, AE, PHAT and training unchanged. Opened animated comparison at
http://127.0.0.1:8843/Saved/MimicKitCrawl/constrained-ik/ (before/IK, overlay,
source comparison, synchronized orbit, scrub/play, old worst frame280).
`constrained_contact.py` preserves both hand transforms exactly at240Hz keys,
pelvis/legs/travel, and loop closure; solves torso/shoulder/elbow IK with both
shoulders/elbows/wrists constrained to current PHAT,0.25deg interior margin.
Continuity weight20 removes a rejected first-candidate elbow jump. Verification
at1920Hz:20,742 arm poses accepted by project Jolt, zero arm violations;
right/left max twist88.55/64.59 ->38.50/33.21deg. Hand target interpolation
deviation<=0.091mm, planted floor error<=0.749mm, penetration<=0.176mm;
loop seam<0.0001mm, max adjacent world rotation4.924deg (authored hand motion).
Torso/head/left-ankle conflicts remain; head rejection samples increase from346
to675/3457 as absolute head orientation is preserved through changed torso.
Not a whole-body limit-valid training reference. Full-limit torso/head probe
did not converge with pelvis/legs and hand transforms fixed; not a proof of
infeasibility. `verify_constrained_contact.py`, verification.json and screenshot
record results. Candidate SHA a76798221b7d204a0a215f70c23ad77f0bc46871fccaac4656f31eeb3dd7fa1c.

<a id="training-entry-0550"></a>

**Worst upper-arm pose viewer â€” October17:** read-only comparison opened at
http://127.0.0.1:8843/Saved/MimicKitCrawl/upperarm-pose-audit/ . Magenta cleaned
target versus cyan nearest admissible selected shoulder rotation, synchronized
cameras, overlay, close-up and right/left selector. Worst means largest minimum
quaternion angular correction over433 cleaned crawl keys. Right frame280
(1.1667s):38.2449deg correction, elbow10.75cm/hand21.00cm displacement. Left
frame80(.3333s):26.0757deg, elbow6.68cm/hand16.31cm. Only selected shoulder
rotation changes; remaining local joints are fixed, not a fully limit-valid or
floor-corrected pose. Constrained multistart nearest-rotation optimization,
both resulting poses accepted by exact project Jolt. Script
Labs/CrawlTraining/upperarm_pose_audit.py; data.json and comparison.png under
Saved/MimicKitCrawl/upperarm-pose-audit. Browser rendering, close-up and selection
verified. No animation/PHAT/training changes.

<a id="training-entry-0553"></a>

**Crawl contact cleanup and one-hour resume â€” October17, authorized:** user
requested cleaning crawl hands then resuming for1h. `crawl_contact.py` restores
authored hand XY/orientation (with existing seam correction), raises intersecting
hand boxes to ground and retains positive authored box clearance. Fits torso/arms
at240Hz (433frames, same1.8s duration), preserving pelvis/legs/travel. Dense
interpolation check: planted hand gaps <=0.754/0.221mm, deepest reference
intersection0.142mm, loop seam<0.2micrometers. Idle unchanged; AE/originals unchanged.
New policy crawl hash `eca10a3b85d3d6dba9c11850c6cef5c4abc8b1788850aa55ea048891b1ac2190`.
Latest checkpoint701 verified (SHA168efb206c68ccb9dd683c2f709a9fd5b6be1e90fe8ccf0bacc482b51cda445e).
16-world local saved-policy checks:301 deterministic+160 noisy ticks, finite
and solver checks passed, optimizer/normalizers/11,501,568 samples restored.
Residual physical hand penetration up to4cm disclosed; reference cleanup does
not certify perfect dynamic contact. Original solver and current wrist limits
unchanged; joint-limit conflicts remain audited, no silent limit expansion.
Replay selector fixed to1idle/11crawl, auto-phase capture attached and verified.
Evidence contact-cleanup-validation.json, resume-validation.json, and local
replayer entry mimickit_crawl_cleaned_contacts_preview. Prior run assets/receipts
archived in stopped-run-20261017_065646. New3600s allocation pod
`o6qhah385ykhhx`, hard stop09:13:50 Warsaw (Unix1792221230.1971967), $0.59/h.
Run `20261017_081535_uefn_crawl_velocity_512` launched with resume701, trainer393,
exit guard394 and local deadline guard11832. Source71c0a2a02cc1a67d59cebf95395f7ba77cae8920c3bf505f2e1730b6dfb1477f
verified. Resume702 confirmed (optimizer/normalizer restored), training advancing;
first live replay702 verifies1idle/11crawl and phase metadata. No solver errors.
IMPORTANT: shared cloud store returned QuotaExceeded on checkpoint702 upload.
No deletion/volume-size change. Checkpoint702 independently checksum-verified
LOCAL backup at Saved/MimicKitCrawl/local-checkpoints/20261017_081535_uefn_crawl_velocity_512,
SHA b1e95b9ba4b5d2ea67cc0c20aa0a2f37269de4feecfde7ef5dfa8d0532a3c024.
Hidden local backup helper18260 (child28876) polls latest immutable checkpoint;
latest pointer local-backup-status.json. Use that local checkpoint for future
resume, NOT the previous run's S3 pointer. Source local_backup.py; exit watcher
replaced394 with572 to wait up to120s for local checksum acknowledgement before
stopping, bounded by original09:13:50 hard stop; remote deadline guard198 and
local11832 unchanged. Cloud backup error remains visible, not falsely cleared.
Training will hit its existing uploader error at shutdown; local copy and retained
pod volume preserve the completed checkpoint. No new training failure inferred
from that known backup exception. Other loco untouched.

<a id="training-entry-0554"></a>

**Crawl STOPPED at user request â€” October17, hovering crawl hands:** pod
`g525r7hbc356yo` confirmed EXITED at Unix1792216522. User correctly flagged
that only crawl_idle received hand-contact fitting; crawl received ONLY an
eight-frame loop-seam correction. Crawl stance contacts were not cleaned or
validated before training. Do not describe both references as contact-corrected.
Receipt `Saved/MimicKitCrawl/hovering-hands-user-stop.json`; active_run marked
stopped_by_user_hovering_hands. Local crawl observers/deadline guard retired;
other locomotion run untouched. No automatic resume. Existing assets/checkpoints
preserved. Separate replay-selection bug also remains: first-agent fill yields
11idle/1crawl previews despite actual20idle/492crawl training allocation.

<a id="training-entry-0555"></a>

**Crawl TensorBoard auto-phase display fixed â€” October17:** phase head/MSE were
already trained and logged. Local dashboard omitted `uefn_crawl_idle_mse` from
its tracking-loss/auto-phase mapping. Added that objective and backfilled all
three crawl histories from raw events; exact step/value equality verified.
Charts `auto_phase/mse`, `auto_phase/weighted_loss` and `loss/auto_phase` now
publish, along with body-loss components. Restarted ONLY current crawl dashboard
(PID17188), no trainer/optimizer/run changes. Receipt
`Saved/MimicKitCrawl/autophase-dashboard-fix.json`.

<a id="training-entry-0556"></a>

**Crawl continuation authorized â€” October17:** user requested resuming latest
for two hours after wrist correction. Latest verified checkpoint is iteration100
from `20261017_061639_uefn_crawl_velocity_512`, SHA256
`fb4890b3dac1217ad146e6bbfaa9e7c4d894f7e57b61f8d1bd054898f12d1457`.
Local16-world saved-policy test restored optimizer/normalizers and1,654,784
samples, without weight updates.160ticks each noiseless/noisy across both clips
passed finite/solver checks. Residual hand depth reaches26.74/30.74mm respectively;
0.51%/0.88% hand samples exceed20mm. Disclosed to user while proceeding with
requested continuation; do NOT label ground penetration fully resolved.
`resume-validation.json` preserves measurements; `resume-contact-acceptance.json`
records explicit continuation scope. Experimental ground recovery remains OUT.
Separate Secure L4 pod `g525r7hbc356yo` allocated at$0.59/hour, hard stop
08:53:55 Warsaw (Unix1792220035.647861). Continuation
`20261017_065646_uefn_crawl_velocity_512` launched with `--resume`, trainer412
and exit guard413; local deadline guard13676. Source bundle SHA256
`ba33e3ab14a075fbe43d4fdaf4dc81bd9c8b4e6c005d5433607e1e1a2f40ce04`
verified in storage and on the trainer. Resume and first completed update verified:
checkpoint101 independently read back/hash checked from storage (SHA256
`2b9ebac76b99b46cbb4358ecf81c22e81b3647f59c736b0b0c9d6707d4fc2c4b`).
Already advanced through five resumed updates; both wrists confirmed60/45/90
on trainer, no failure/solver-warning files. See resume-start-verification.json. Prior allocation
confirmed EXITED and launch records archived in stopped-run-20261017_061639.
No loco changes. Read active receipts for launch/verification state.

<a id="training-entry-0557"></a>

**Crawl wrist correction â€” October17, supersedes the diagnosis below:** user
flagged their newer PHAT wrist edits. Crawl preparation incorrectly restored
both wrists to30/20/50deg along with pre-running profiles, overriding the saved
user60/45/90deg (twist/swing2/swing1). Live Unreal PHAT was never changed.
`prepare.py` now preserves latest saved wrist profiles from source-rig.json;
local package corrected with only two wrist profiles changed, XML byte-identical.
Prior limits/audit preserved in hand-penetration/before-wrist-correction.
Controlled idle test with ORIGINAL solver and angular projection ON now reaches
only1.07mm/15.77mm hand penetration, versus50.70mm/59.08mm with old wrists.
This is within the existing20mm contact slop in this bounded test; do NOT
install experimental ground recovery based on the obsolete wrist experiment.
The all-motion/random-action dynamic check is still outstanding, deployment
remains blocked, and the paid crawl run stays stopped. Reference limit audit
refreshed: crawl wrist violations20/23 of55frames; idle0/48 of48frames.
Evidence: hand-penetration/corrected-wrists-ablation.json. No loco changes.

<a id="training-entry-0558"></a>

**Crawl stopped again â€” October17, confirmed hand penetration:** user observed
hands below floor. Measured exact physical hand boxes in the local preview
(4.6/5.8cm depth) and restarted run iteration100 (~5.0/5.6cm). This is dynamic
penetration, not target overlay; prior startup-contact/numerical checks missed it.
Pod `i2nng9pcr65ldu` confirmed EXITED at Unix1792211809; receipt
`Saved/MimicKitCrawl/penetration-stop-receipt.json`. No automatic restart.
Controlled local zero-command ablation confirms causality: angular position
projection ON -> hand depths5.07/5.91cm, OFF ->0.025/0.040cm. One projection
pushes hands down3.58/4.35cm after contacts. Earlier transfer notes explicitly
omitted floor position recovery because recorded loco stayed within2cm slop.
Experimental local GPU ground-position recovery tested: policy-tick hand
depths2.13/2.11cm with the existing Jolt2cm slop; first-substep worst2.64/2.95cm.
Generalized velocities unchanged. Prototype is NOT installed/deployed or ready
for training: coupled joint/contact residuals, random actions, all-body coverage
and captured throughput still need validation. See hand-penetration/diagnosis.json. `launch.py` now blocks paid deployment until dynamic penetration
validation passes. Evidence under `Saved/MimicKitCrawl/hand-penetration`.
No loco changes.

<a id="training-entry-0559"></a>

**Crawl restart â€” October17, approved after corrected replay review:** fresh
run `20261017_061639_uefn_crawl_velocity_512` launched on Secure L4 pod
`i2nng9pcr65ldu` ($0.59/hour), 512 worlds, only `crawl`/`crawl_idle`,
20 idle and492 crawl rows, no AE reward/injuries/adaptive sampling. Both clips
loop; original limits and27cm-only failure plus10s timeout preserved. Two-hour
allocation deadline08:14:56 Warsaw (Unix1792217696); local/remote stop guards
and trainer-exit watcher active. First PPO update complete; checkpoint0000000 backup independently verified
from object storage (SHA256 cb69204a0f6a44a61fc7a66737d2792dfb1de92df044f52648019d61d896ee8c).
Trainer, remote deadline guard and exit watcher confirmed alive; no reported
solver/failure/backup errors.
Current receipts `Saved/MimicKitCrawl/{active_run,pod,runtime_control}.json`.
Prior stopped run preserved under `stopped-run-20261017_054944`; loco unchanged.

<a id="training-entry-0560"></a>

**Crawl correction â€” October17, after user stopped the run:** policy dataset
must contain ONLY UEFN `crawl` and `crawl_idle`; LAFAN is only for the offline AE
used later for perturbations. Initial policy package incorrectly included LAFAN.
Screenshot idle terminated at clip end (flag2), 20 ticks from a58% start; max
collider error8.38cm, so the27cm failure was not responsible. Reduced rigid
torso/clavicles raised hands~6cm and left hand boxes~4cm above ground. Local
policy-only corrected idle fits hand contact with unchanged pelvis/legs and
hand orientation. Both policy clips now WRAP; crawl tail gets an8-frame small
seam correction (<=4.124deg and0.48mm Z, root XY unchanged). Original datasets
and four-clip AE are unchanged. Prior package archived under
`Saved/MimicKitCrawl/stopped-run-20261017_054944`; new package has2clips.
Corrected16-world CUDA/PPO/replay validation PASSED; runtime initial hand floor
gap<0.0041mm. Real done-path checks confirm no clip-end reset, failure at27.1cm,
and10-second timeout. Preview `mimickit_crawl_contact_fix_preview` in policy
replayer8021. Original limit conflicts remain audited. User approved the corrected
preview and requested a fresh two-hour run. Deployment in progress on separate
Secure L4 pod `i2nng9pcr65ldu`, hard stop Unix1792217696 (08:14:56 Warsaw).
Inspect current `Saved/MimicKitCrawl` receipts for launch/verification status.

<a id="training-entry-0561"></a>

**Crawl policy STOPPED at user request â€” October17:** user authorized a
separate crawl/idle run using the current loco MSE pipeline, original pre-running
angular limits, no angle or drawn/sheathed inputs, and 4% idle / 96% crawl.
Clarifications: NO limb disabling yet (four enabled placeholders for arms/legs),
NO AE reward (reserved for later perturbations), NO adaptive motion sampling,
and ONLY the existing 27cm collider-target deviation failure. Ordinary clip-end
and timeout resets remain. `crawl_idle.fbx` (48frames/30Hz) appended to both
saved crawl datasets; existing cut hashes unchanged. Four-clip AE complete at
`Saved/RoboticCrawlAE/runs/20261017_053724_crawl_idle_2x512`, best update1000,
validation0.063653. No existing AE checkpoints overwritten.

Isolated source `Labs/CrawlTraining`, package/state `Saved/MimicKitCrawl`; copied
the deployed loco source53e01c707017 without modifying it or the live PHAT.
153 policy inputs /34 motors, same actor/critic1024/1024/512, fresh learning state;
fixed20/512 idle rows and492 crawl rows. Original angular profiles restored only
inside this package from before-omni-limits/live-rig.json. Source motions exceed
some original bounds; retain audit, no clamp or silent expansion. Isolated runtime
adds bilateral locked ankle twist support and permits >4 same-shape contact points
using existing all-point manifold equations.129 locked-twist cases and1/2/4/5/8/16
point grouping checks pass.16-world actual CUDA/PPO/replay preflight passed42.3s.
Run `20261017_054944_uefn_crawl_velocity_512` launched and completed its first PPO
update with a hash-verified checkpoint backup. User then requested immediate stop
because of an issue. Owned pod `pfsx6089r481q1` is confirmed EXITED; receipt
`Saved/MimicKitCrawl/user-stop-receipt.json` (Unix1792209348). Do not restart
until the issue is identified and user authorizes continuation. Existing loco run untouched.
[Contract, checks and launch workflow](Labs/CrawlTraining/README.md).

<a id="training-entry-0562"></a>

**Smaller crawl AE1 â€” October17:** user requested **2 x 512 hidden neurons per
side, latent 128 unchanged**, after discussing overfitting. New local run
`Saved/RoboticCrawlAE/runs/20261017_045107_crawl_ae1_2x512` is COMPLETE;
`Saved/RoboticCrawlAE/current-run.json` now points here. It reuses the exact
prepared baseline data/normalization/splits, with 1,076,757 parameters versus
5,304,853. Early stopped at 3,750 updates (43 seconds), selected update 1,750:
validation MSE 0.062789 versus 0.099568 baseline (36.9% lower). Test MSE improved
on all three clips; jitter/body-jump checks passed, but timing-shuffle sensitivity
remains 2/5 for clip 2. Export parity/input gradients/hash verified. See
`completed.json`, `score-validation.json`, `baseline-comparison.json`. Same test
blocks were reused; this is not independent generalization evidence. Old run and source snapshot
preserved; no policy, locomotion, viewer or original dataset change.
[Contract and artifacts](Labs/RoboticCrawlAE/README.md).

<a id="training-entry-0563"></a>

**Initial crawl-only robotic AE1 baseline â€” October17:** user clarified a separate crawling agent,
with ONLY the three curated crawls and no locomotion/idle additions. Authorized
local AE training, now COMPLETE separately in
`Saved/RoboticCrawlAE/runs/20261017_044043_crawl_only_ae1`; `completed.json`
records 12,000 updates in 382 seconds, best checkpoint at update 1,000 (balanced
validation MSE 0.099568). Exported `scorer.pt` passed parity and input-gradient
checks. Root-jitter costs increased in all test windows; body-jump costs in
94.7â€“100%; heading/XY score drift <=9.27e-5. Timing-shuffle check increased cost
in only 2/5 windows of the second short clip. Overfitting and tiny within-source
holdouts remain limitations: first integration candidate, not a validated policy
reward. Full diagnostics in its `score-validation.json`. The current-run pointer
now selects the smaller run above. Initial source snapshot is under this run's
`source/`: fresh AE1 architecture1024x3 each side/latent128,405 inputs,
three actual15-body poses at30Hz in the fixed initial flat-pelvis frame; preserves
height/pitch/roll/displacement, removes global yaw/XY. Full12000-update local
recipe with equal clip sampling, separated temporal holdouts and best validation
checkpoint. Original two robot exports reused; third UEFN crawl converted only
inside the AE run. No viewer, original dataset, PHAT, locomotion policy/job or
cloud change. No crawling policy launch yet. [Contract and artifacts](Labs/RoboticCrawlAE/README.md).

<a id="training-entry-0564"></a>

**Lafan Cutter / crawls â€” October17:** native curator at `Labs/LafanCutter`,
desktop shortcut **Lafan Cutter**, user data in `Documents/Lafan Cutter`.
The user's saved `crawls` collection now has three clips: original two Re-solved
cuts (6084 and132 frames, unchanged hashes) plus full recovery `crawl.fbx`
(55 frames at30Hz). Original FBX archived, new BVH/revision and provenance saved;
source rig and timing retained, no robotic retarget or training. SDK/BVH round-trip
position error<.000037cm, orientation<9e-12rad. Read-only all-clips gallery at
`http://127.0.0.1:8874/`; source `Labs/LafanCutter/gallery.py`, generated buffers/logs
`Saved/LafanCrawlViewer`. Existing live Cutter draft/session was preserved; reopen
the updated dataset there before saving it again.

<a id="training-entry-0565"></a>

**October17 requested LAFAN retarget:** separate `crawls_uefn` collection now has
the two LAFAN cuts mapped to UEFN and projected through the current locomotion
15-body/34-DOF pipeline (wrists included); third FBX-derived cut byte-identical.
Original `crawls` unchanged. Gallery8874 now displays the retargeted collection
with a blue source-overlay toggle. `Saved/LafanCrawlRetarget` has robot PKLs,
BVHs, before/after NPZs and reports. Same existing locomotion export reproduced
with zero channel difference; FK round-trip<1e-6m/rad, all4536 foot lifts succeed.
Review candidates: hand displacement from reduction reaches26.82/19.43cm and
some poses exceed current locomotion limits. No contact fit, limit expansion,
training change or Unreal edit. [Workflow, mapping and limitations](Labs/LafanCutter/README.md).



## November 6 — desktop bridge launcher

Created `C:/Users/singerie/Desktop/Revive Training Bridges.lnk`, calling `Labs/MimicKitTraining/revive_bridges.py`. Double-click starts missing local bridge/dashboard, TensorBoard8035 and replayer8021, waits for HTTP readiness, then opens both pages in the default browser. Uses current active_run.json, existing singleton locks and incremental network settings. Healthy services are retained; no cloud trainer, checkpoint, provider or billing mutations. Numerical worker pools limited to1. Repeat-click launcher lock prevents concurrent launchers; errors remain visible and log to Saved/MimicKitSlowLoco/desktop-revive-error.log. Two --no-open checks passed against current services, started={} on both (no duplicates or restart). Last receipt desktop-bridges-last.json.
