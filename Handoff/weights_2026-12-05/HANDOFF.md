# Handoff: Boss / MetaHuman skin-weight work (2026-12-05)

From the cloud Claude session to the local agent. Everything below is the state on 2026-12-05.

## 1. Where things stand

- **The weight fixes exist only as runtime code in the Dialogue Lab** (`Labs/DialogueLab/app.js`, last changed 2026-11-10). On every page load the lab takes the original weights from `data/boss.glb` and applies the fixes in memory.
- **No asset has been modified.** `Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx` and the Unreal asset still carry the original weights. The user's rule: get their OK before touching shared assets (the SKM_Boss FBX weights, the shared head material), and never overwrite the original. Write any baked result to a NEW file.
- **The next job (when the user says go)**: bake the fixes into a new FBX, and give Unreal the runtime twist distribution the shoulder / wrist fixes need (section 5).

Files in this folder:
- `HANDOFF.md`: this file.
- `weights_lab_extract.js`: the exact lab code of every weight fix (app.js lines 143-424), for porting.
- `settings_weights.json`: the switches and parameters currently in use.

## 2. Rig facts you need

- **Bind space used by the lab** = glTF space of `data/boss.glb`: metres, **+Y up, the character faces +Z, +X = character's left**. All the heights and masks below are in this space. Blender / FBX mapping (glTF exporter convention): glTF (x, y, z) = Blender (X, Z, -Y), Blender is Z-up and the character faces -Y. Check your mapping before trusting any mask: the neck_01 pivot must come out at height 1.424 m.
- **Bone pivots (bind, metres):** spine_05 y 1.312, neck_01 1.424, neck_02 1.468, head 1.52 (all x ~ 0, z ~ 0).
- **Twist bones:** upperarm_twist_01/02 are children of upperarm; lowerarm_twist_01, lowerarm_twist_02 and hand are children of lowerarm. On the forearm, **lowerarm_twist_02 sits mid-forearm (u ~ 0.42) and lowerarm_twist_01 near the wrist (u ~ 0.78)**, with u = 0 at the elbow and 1 at the wrist.
- **Head and body are separate meshes** (MetaHuman head on the UEFN-fitted body). The back smoothing treats them as ONE surface: vertices are welded by bind position, quantised to 1/4000 m, so they keep meeting at the neck seam. Do the same when porting.
- **The glb vertex order differs from the FBX** (the glTF export splits vertices at UV / normal seams). A port must work from positions and weights on the FBX mesh, not from glb indices.
- **The lab build**: `Labs/DialogueLab/build/lab_build.py` (Blender bpy) turns the FBX into `data/boss.glb`. Its FBX import is the reference for how the lab sees the mesh. The current build command is in FaceJournal.md, WORKFLOW section (no `--poses2` any more: the angry poses were removed on 2026-11-10).

## 3. The fixes that are ON (apply in this order)

Every step starts from the ORIGINAL weights. `TW.rebuild()` in app.js shows the order:

1. **Shoulder twist weights** (`reweightArm`, switch "Shoulder twist fix", `armTwistFix`).
   - Problem: the whole upper arm, shoulder included, was ~upperarm. A humerus twist (e.g. 110 deg) wrung the shoulder skin into a candy wrapper.
   - Weights: for each vertex, take the summed share S of {upperarm, upperarm_twist_01, upperarm_twist_02}. Re-spread S by u along the upper arm (u = 0 at the upperarm pivot, 1 at lowerarm), with a smoothstep between nodes:
     - u <= 0.12: upperarm;
     - u = 0.5: twist_01;
     - u >= 0.92: twist_02.
   - Other bones' weights stay. Keep the top 4 influences and renormalise.
   - **Runtime half** (`armTwist`, every frame after the animation layers): let θ = upperarm's twist about the arm axis, relative to its bind pose on the clavicle. Then:
     - upperarm keeps 12% of θ;
     - lowerarm gets the removed (1 - 0.12)θ back, so the forearm and hand stay exactly where the animation put them;
     - twist_01 gets +(0.5 - 0.12)θ and twist_02 +(0.88 - 0.12)θ about the arm axis.
   - Effective twist per weight band: shoulder 12%, mid-arm 50%, elbow 88%, forearm 100%.
2. **Wrist twist weights** (`reweightFore`, switch "Wrist twist fix", `wristTwistFix`).
   - Problem: the forearm skin was ~93% lowerarm, and the wrist jumped to 100% hand within ~2 cm. A ~150 deg palm-up hand turn pinched the wrist.
   - Weights: re-spread the share of {lowerarm, lowerarm_twist_02, lowerarm_twist_01} by u along the forearm:
     - u <= 0.12: lowerarm;
     - u = 0.45: twist_02;
     - u >= 0.85: twist_01.
   - The hand's own weight is untouched.
   - **Runtime half** (`foreTwist`): let θ = the hand's twist about the forearm axis, relative to its bind pose. Set lowerarm_twist_02's twist to 0.35θ and lowerarm_twist_01's to 0.7θ. These replace whatever twist the animation gave them; the swing parts are kept. The hand is not changed.
3. **Back smoothing** (`smoothBack`, switch "Back smoothing", `backSmooth`).
   - Problem: seated / slumped, the upper back jumped from spine_04 0.94 to clavicle 0.6 between neighbouring vertices, which made corners at the shoulder blades.
   - Method:
     - Only the shares among the 10 torso / neck bones are touched (list in settings_weights.json). Each vertex keeps its total torso weight, so the arm and twist weights stay as step 1-2 made them.
     - The shares are smoothed by neighbour averaging on the welded body + head surface: 16 iterations, step 0.5 x mask.
     - Mask (bind space, ss = smoothstep):
       - `neck = ss(1.35,1.39,y) * (1-ss(0.075,0.105,|x|))`
       - `back = (1-ss(0.03,0.07,z)) * ss(1.1,1.15,y) * (1-ss(1.44,1.48,y)) * (1-ss(0.22,0.27,|x|)) * (1-neck)`
       - `keep = ss(1.44,1.47,y) * ss(-0.03,-0.01,z)`
       - `mask = back * (1-keep)`, and 0 for every vertex that is 100% head in the original rig.
   - The nape part of smoothBack is OFF (`BW.nape = false`, `napeDiff = 0`), see section 4.
   - Result: on the welded back, creases over 45 deg in the seated pose went from 34 to 0. On the laptop, 30 vertices at the top of the trapezius where it meets the neck base (y 1.39-1.42, |x| 0.06-0.10) are the only neck-area vertices this step changes.
4. **Nape spike softening** (`softenNape`, Layers slider "Nape spike", `napeSoft`, **currently 0.2**).
   - Problem: seated looking up, the original's 84%-neck_01 row ~7 cm under the skull (midline vertex at bind (0, 1.451, -0.06)) stays behind while the rows above fold with the head. Seen from behind it makes a pointed tent.
   - Method:
     - Band: behind the neck (z < -0.01), y 1.425 → 1.445 plateau → 1.46 → 1.48, |x| fading from 0.03 to 0.065.
     - Each vertex moves share f = s x mask of every chain bone one step up the chain: spine_05 → neck_01 → neck_02 → head.
     - Skip any vertex that is 100% head.

The **neck itself is the ORIGINAL** (user's decision on 2026-11-09, after several attempts). `fixNeckWeights()` is old and reverted; it only runs with `?neckfix=1`.

## 4. Hard constraints and history (read before changing anything)

User rules:
- **The skull stays 100% rigid.** Every vertex that is 100% head in the original rig keeps exactly 100% head (2908 vertices in the lab's meshes). Define "skull" from the rig's own weights, NOT from a height. A height threshold (y > 1.53) once missed the skull's lowest row at y 1.516, and the user saw the cut-in.
- **The jaw / front of the neck / face are never changed.**
- **Neck: original weights.** Don't re-propose the attempts below without a new idea.
- Don't overwrite the original FBX or the Unreal asset; ask before importing anything into Unreal ("I'll tell you when to push and when to wire in Unreal").
- Verify visually AND numerically, in the stress pose, before claiming a fix. The user asked for professional, strict self-rating: "check visually, this is a regression".

Attempts on the neck that the user rejected (2026-11-09):
- **Diffusion on the nape (v1):** leaked head weight down to the neck base, so the base swung back with the skull.
- **Height gradient on the nape (v2):** smeared the jawline and deformed the back of the skull, because the mask reached the neck front and the skull.
- **v3:** v2 restricted (neck tube out, keep mask). Smooth from behind, but in the user's seated profile view it made a sharp angle between skull and neck. It also let 11 skull-bottom vertices lose head weight (~9 mm move).
- **v4 variants:** keeping the original weights under the skull (straight profile) brought back the corner from behind. ~250 weight variants were swept: every one traded the profile angle for the corner from behind.
- **"Neck bend spread":** a pose change that moved part of the head's tilt onto neck_01 / neck_02. The user found it worse.
- What was left: original neck + the nape spike slider (step 4). The user tunes it by eye.

Other notes:
- The lab also has a **head roll cut** (`GZ.rollCut`, the user's anti-tilt setting ~0.81). It is a pose layer, not weights. Since 2026-11-09 a gesture pose's own head tilt is excluded from the cut (`C.poseRoll`).
- The **angry poses / goat script were removed** from the lab on 2026-11-10, but `angry poses.fbx` is still in `C:\Users\singerie\Documents\Cursor\stepper\ue5\slashes\misc\`. They were the stress tests for the twist fixes:
  - Angry 1 max: ~110 deg humerus twist (shoulder).
  - Angry 7 max: ~150 deg palm-up hand (wrist).

## 5. Next steps (only when the user says go)

**A. Bake into a new FBX.**
1. Port steps 1-4 to Blender Python. Write to a new file, e.g. `Saved/BossUEFNCompatible/<date>_weightfix/SKM_Boss_UEFN_Fitted_weightfix.fbx`.
2. Keep max 4 influences per vertex, as the lab does, unless the Unreal import uses more.
3. Weld head + body by position for step 3.
4. **Check the bake against the lab.** Build a lab glb from the new FBX with all lab fixes switched off, then compare skinned positions with the lab's runtime fixes on, for the same poses (seated t = 0, and Angry 1 / Angry 7 max loaded from angry poses.fbx for testing only). They should match to well under 1 mm, apart from the twist runtime, see B.
5. Also re-check the skull rule: 0 of the original 100%-head vertices changed.

**B. The twist fixes need their runtime half in Unreal.** The baked shoulder / forearm weights put skin on the twist bones. In this rig's animations the twist bones stay at rest, so without the runtime half those bands would not twist at all. That looks wrong in the other direction. Two ways to get the runtime half:
- A Control Rig, or AnimBP post-process, that reproduces `armTwist` and `foreTwist` exactly:
  - upperarm keeps 12% of its twist, lowerarm gets the rest back, upperarm_twist_01/02 get 50% / 88%;
  - lowerarm_twist_02/01 get 35% / 70% of the hand's twist about the forearm.
  Read the two functions in the extract: the quaternion math is short.
- Or bake only steps 3-4 (back + nape: no runtime needed) and leave the arms original in Unreal until the Control Rig exists.

Ask the user which they want before wiring anything in Unreal.

## 6. How to see the fixes in the lab

- Start: `Labs/DialogueLab/launch.ps1`, then open http://127.0.0.1:8842/. The lab reloads itself when its files change.
- A/B switches: Layers section, "Shoulder twist fix", "Wrist twist fix", "Back smoothing", plus the "Nape spike" slider.
- Console access: `window.lab.TW / WT / BW / NSOFT`. `TW.geo[i].SI0 / SW0` hold the original skin indices / weights, the live ones are in the geometry attributes. `TW.rebuild()` re-applies everything after you change a parameter.
- The user's stress view for the neck: Sit scenario, t = 0, camera (-1.054, 0.4006, 1.2735) → target (0.055, 0.4322, 0.3517), fov 30, canvas 1022 x 873.
- Review pictures from November: `Labs/DialogueLab/review/`. Includes `wrist.jpg`, `napesoft.jpg`, `nape4_pov.jpg`, `nape4_back.jpg`, the shoulder / back pages and `pov.html`.
- Backups of each step: `Labs/DialogueLab/build/backup_20261109_*` and `backup_20261110_*`.
- Full history: `FaceJournal.md` (entries of Nov 8-10).
