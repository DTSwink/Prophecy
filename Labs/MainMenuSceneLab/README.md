# Crimson water scene

Isolated Unreal 5.7 main-menu scene prototype: a crimson bed, live shallow water,
animated mannequin, physical rain streaks, volumetric cold smoke and wet-body
pearling, with a native Slate main-menu overlay matching the supplied reference.
The main project and engine assets are unchanged.

**Design handoff, November5:** SHOWTIME BABY menu artwork is still being refined;
I01–I03 are awaiting user feedback and are not integrated into this native baseline.
Read the [current UI art direction](../../Docs/WeaponWheelUI.md) before continuing.

## Showtime look (November 20)

A second look, **`Resources/showtime.json`**, relights this scene to match the
approved SHOWTIME BABY target (`Resources/Showtime/target.png`): black void, one
overhead show light with a visible cone and faint rays, a red pool with rings at
the feet, near-mirror liquid, thin floor smoke, dry gunmetal mannequin. The
original look in `Resources/scene.json` is unchanged; every new key defaults to it.

```powershell
./Open.ps1 -Visible -NoMenu -Show -Settings Resources/showtime.json
./Open.ps1 -Capture -Offscreen -NoMenu -HideControls -Settings <copy under Saved> -PoseTime 12 -Name <name>
```

The studio panel starts closed: **Tab** opens and hides it (`-Controls` opens
it at launch). Drag it by its title bar. Its tabs:

| Tab | Controls |
| --- | --- |
| Camera | distance, height, left/right, tilt, turn, field of view |
| Lights | spotlight (brightness, cone, position, tilt, reach, falloff, bulb size, tint), hot spot, hot spot glow, upper-left light and its halo, mannequin-only lights, background lights |
| Smoke | light cone haze and shafts, drifting smoke in the cone, floor smoke |
| Floor | Codex's ground and water controls, reflection cards |
| Body | wet look, metal finish |
| Menu | menu, title, build tag, selected glow and weight |
| Image | brightness (exposure), glow (bloom), vignette, lens stars |
| Weather | rain, upper smoke bank and mist of the original rain look |
| Perf | one checkbox per optimisation, the three trade-offs, Unreal scalability groups (Low to Cinematic) |
| Background | the painted backgrounds as thumbnails (click to pick), brightness, distance, size, position, mirrored in the floor, colour grading (saturation, contrast, shadows, warmth, tint) |

`-Show` opens the panel on Lights, `-Background` on Background. **Save look** writes to the settings file the lab was launched
with, so with the command above it saves `showtime.json`.

Tune by editing a copy of the JSON and re-capturing; no rebuild is needed. The
keys are applied live by `ApplyShowtimeSettings()` in `MainMenuSceneLab.cpp`:

| Area | Keys |
| --- | --- |
| Old rig | `legs_gain` (low leg and shoe fill; show look only), `studio_gain`, `bounce_gain`, `backlight_gain`, `fill_gain`, `reflection_cards` (0 hides the white card streaks) |
| Show light | `spot_intensity` (cd; 0 = off), `spot_x/y/z` (cm from the body), `spot_tilt`, `spot_lean`, `spot_outer`, `spot_inner`, `spot_radius`, `spot_falloff` (0 = inverse square, else exponent), `spot_range`, `spot_g`, `spot_b` |
| Cone | `beam_haze` (fog density; 0 = original atmosphere), `beam_scatter`, `beam_rays`, `beam_ray_base` (light left in the gaps), `beam_ray_width`, `beam_ray_spread`, `beam_ray_offset`, `beam_ray_flip`, `beam_ray_irregular`, `beam_ray_comb` (1 = calibration comb), `beam_wisp`, `beam_wisp_scale`, `beam_wisp_contrast`, `beam_wisp_speed` (uneven, drifting haze), `beam_anisotropy`, `beam_reflect`, `beam_grid`, `beam_grid_z` |
| Pool painting (no effect: the restored Codex water material has no such inputs) | `pool_glow`, `pool_core`, `pool_chop`, `pool_chaos`, `glitter_*`, `ring_glint`, `floor_glow`, `floor_ripple`, `wave_speed`, `water_specular`, `water_opacity_*`, `water_tint`, `bed_lit` |
| Open floor | `backdrop_glow`, `backdrop_x`, `backdrop_z`, `backdrop_height`, `backdrop_width` (reflection-only red strip, off); `floor_light*` (low directional light, off) |
| Liquid | Codex's keys from `scene.json`: `bed_glow`, `ground_*`, `water_roughness`, `wind_strength`, `interaction_strength`, `reflection_distortion`, `collision_*`, `water_damping` |
| Lighting split | `spot_floor`, `rig_floor` (0 keeps the show light and the old rig off the liquid and bed), `pool_scatter` (pool light in the fog and smoke) |
| Analytic rings (no effect) | `ring_strength`, `ring_caustic`, `ring_split`, `ring_wavelength`, `ring_speed`, `ring_reach`; `ring_light*` (a low point light at the pool, off) |
| Body | `body_metallic`, `body_tint`, plus `body_roughness` (now live) |
| Floor smoke | `floor_smoke_amount`, `floor_smoke_glow`, `floor_smoke_height`, `floor_smoke_radius` (width, up to 30 m), `floor_smoke_fade` (0 dense to the edge, 1 thins out from the centre), `floor_smoke_depth`, `floor_smoke_scale`, `floor_smoke_sharp`, `floor_smoke_softness`, `floor_smoke_speed`, `floor_smoke_x/y` |
| Grade | `bloom_intensity`, `vignette`, `exposure_bias` (now live) |
| Pool light | `pool_intensity`, `pool_outer`, `pool_x/y/z`: the real light that makes the hot spot |
| Floor glow | `bed_glow`: light the red floor gives off evenly everywhere (Codex: .85). The Showtime look keeps it low (.06) so the floor falls off from the hot spot to near black at the edges; slider "Even floor glow" under Lights |
| Hot spot glow | `glow_light` (0 = off), `glow_radius` (reach), `glow_falloff` (exponent; higher keeps it near the hot spot), `glow_z`, `glow_g`, `glow_b` (tint), `glow_body` (1 also lights the mannequin), `glow_specular` (0 = no highlight on the mirror), `glow_scatter` (in smoke and haze): a point light above the hot spot that fades to nothing at its reach |
| Background lights | `horizon_lights` (brightness, 0 = off), `horizon_count`, `horizon_width`, `horizon_y`, `horizon_distance`, `horizon_height`, `horizon_size`, `horizon_size_var`, `horizon_spacing_var`, `horizon_gaps`, `horizon_depth_var`, `horizon_height_var`, `horizon_bright_var`, `horizon_stars` (share of much brighter lamps), `horizon_star_boost`, `horizon_twinkle`, `horizon_twinkle_speed`, `horizon_g/b` (tint), `horizon_reflect` (mirrored in the liquid), `horizon_seed` (arrangement): tiny real emissive spheres far behind the scene (`M_HorizonLamp`, one instanced mesh), lit by nothing and lighting nothing; bloom and the planar reflection treat them like any bright object |
| Lens stars | `lens_star` (1 switches bloom to convolution with the lens pattern `T_StarKernel`, built from `Tools/make_star_kernel.py`), `lens_star_intensity`, `lens_star_size`, `lens_star_threshold`, `lens_star_boost`. Like a real star filter it spikes every very bright point, so a strong setting also streaks chrome highlights |
| Camera | `camera_x` (distance, negative), `camera_y`, `camera_z`, `camera_pitch`, `camera_yaw`, `camera_fov`; all live |
| Upper-left light | `side_light` (cd, 0 = off), `side_scatter`, `side_outer`, `side_inner`, `side_x/y/z` (lamp, cm from the body), `side_aim_x/y/z`, `side_range` (reach), `side_g/b` (tint), `side_halo` (halo brightness as a share of the beam, 0 = off), `side_halo_width`, `side_halo_reach` (times `side_range`): spotlights on lighting channel 1 only, so they show in the haze and light nothing else |
| Background | `amphi_image` (1 to 6), `amphi_bright` (0 = hidden), `amphi_distance` (cm from the camera), `amphi_scale` (1 = fills the frame), `amphi_shift_x/y` (share of width/height), `amphi_reflect` (1 = mirrored in the floor), `amphi_swap`, `amphi_flip_u/v`; grading of the plate only, neutral by default: `amphi_saturation` (1), `amphi_contrast` (1, a power curve around a dark mid-tone, linear .04), `amphi_lift` (0; ±1 adds or removes .01 linear in the shadows), `amphi_warmth` (0; red ×(1+.5w), blue ×(1−.5w)), `amphi_tint` (0; green ×(1+.35t)) |
| Selected label | `menu_select_glow` (orange glow around the letters), `menu_select_bold` (optional 1 px outline in the letter colour; 0 keeps the thin strokes) |

How it works:

- **Cone and shafts.** The spotlight scatters in thin volumetric fog whose own
  colour is black, so nothing shows outside the light. Inverse-square falloff
  matches the target's fade from top to floor. `M_BeamGobo` is its light
  function: seven broad, soft shafts at angles measured on the target. They
  differ from the shadow bands between them by only 10 to 20 percent, as the
  target's do; an earlier high-contrast version read as a comb and was rejected.
  Each shaft has its own slowly changing strength and width, and the lamp's
  light is uneven by angle (`beam_ray_irregular`). `M_BeamHaze` (a Volume
  material on a large sphere, voxelized into the fog) adds drifting wisps of
  denser air, so shafts also vary along their length. The cone edge is feathered
  (`spot_inner` 6, `spot_outer` 70) so the light melts into the dark with no
  outline. Each shaft is a plane through the lamp and the camera (laid out by
  angle around the lamp-to-camera line, from true vertical), so shafts do not
  blur together. The engine maps light-function UV.x to the lamp's local Z and
  UV.y to local Y.
- **Body.** The show light sits slightly behind the mannequin (`spot_x`), so the
  lit haze is behind the body and does not wash it out. The body itself is lit
  by the original studio rect lights (`studio_gain`), which do not scatter.
- **Floor and liquid.** Exactly Codex's last floor and water: every floor and
  water value (`bed_glow` .85, `ground_*`, `water_roughness`, `wind_strength`,
  `interaction_strength`, `reflection_distortion`, `collision_*`,
  `water_damping`) is copied from `scene.json`, and `M_Ground`/`M_Water` are
  built by Codex's committed material code, unchanged. Three things differ
  from the rain look, on purpose: the old studio rig no longer lights the floor
  (`rig_floor` 0), the white reflection cards are off (`reflection_cards` 0;
  they mirror those old lights), and rain is off (`rain_amount` 0). Ripples
  come only from the simulation itself, where the feet move in the water.
- **Pool.** Nothing is painted. The hot spot is a real spotlight, the pool
  light, aimed straight down slightly behind and left of the feet (`pool_x/y`);
  it lights the red bed only (channel 0; the mannequin and its lights are on
  channel 2). Its aim is set explicitly: a spawn rotation stacks on the
  spot-light actor's built-in downward default.
- **Removed (November 21).** A hidden ring of pulsing colliders that drove
  rings into the water, bed caustics with a hand-set gain, and a raised foot
  contact threshold were all taken out at the user's request: they made rings
  with no visible cause.
- **Floor smoke.** `M_VolumetricSmoke` on the heterogeneous volume in
  `SceneVolume.h`: billows from Perlin-Worley noise with an uneven, feathered
  top, lying just behind the pool. It churns in place (`floor_smoke_speed`).
  It is lit by the show light and the pool light (`pool_scatter`), so it is
  brightest near the beam and the mannequin shadows it.
  Rejected versions: thin ridged strands, a pattern drifting sideways, and a
  self-lit band. `gas_floor` runs Epic's real gas simulation low on the floor
  instead (`FSceneGasSmoke::ApplyFloor`); it fills its grid into a flat block
  because the template exposes no dissipation, so it is left at 0.
- **Camera.** `camera_z` 46 and `camera_pitch` 3.3 match the target's lower,
  more upward view. With the beam on, fog is left out of the planar reflection.

Known gaps against the target: it has bright concentric rings around the
feet, which this honest floor does not make by itself.
`Saved/Showtime/` holds local tuning helpers: `cap.ps1` (offscreen capture),
`set.py` (edit `work.json`), `regions.py` (mean colour of key regions against
the target), `zoom.py` (2x crops), `grid.py` (whole-frame comparison),
`fine.py` (shaft profile), `field.py` (simulated water field), `motion.py`
(difference of two captures at different `-PoseTime`, to prove an effect
moves). The first, painted version of the look is kept at
`Saved/Showtime/showtime-v1-painted.json`.

### Showtime title and menu

`showtime.json` also turns on the Showtime menu (`menu_style` 1) and title
(`title_enabled` 1, `build_tag` 0: the C17 tag is hidden); the Menu tab's last section, SHOWTIME STYLE,
holds their sliders. The old framed panel is unchanged at `menu_style` 0.

- **Menu** (`PaintShowtime` in `SceneMenu.h`, all Slate, no images except the
  shell): a faint dark column with gold side hairlines, gold rules with a
  shell and two beads above and below the list, Cormorant SC labels, and a
  glowing copper frame with stepped Art Deco ends, an inner line, warm light
  spilling below it and a pearl on its bottom edge around the selected row.
  The selected label glows warm and is a little heavier (`menu_select_glow`,
  `menu_select_bold`).
  The frame cross-fades between rows as the selection moves and breathes
  slightly (`menu_motion`). Row layout: `menu_x` 88, `menu_y` 200,
  `menu_width` 380, `menu_height` 430, `menu_top` 102.5, `menu_row_spacing`
  77.8, `menu_font_size` 35.5, `menu_frame_width` (half width) 146.
- **Title** (`STitleArt`): `Resources/Showtime/ui/title.png`, drawn at
  `title_x/y/width` (337, 4, 551 reference pixels). It and the shell
  (`ui/shell.png`) were isolated from the approved target by Codex on pure
  black (`ui/*-source.png`, briefs in the repo's `scripts/logo_briefs.json`)
  and keyed to straight alpha by `Tools/key_ui_art.py` (alpha from the
  brightest channel, colour unpremultiplied, stored at 2x display size).
- Slate gradients: `Orient_Vertical` varies colour left to right (stops on
  X), `Orient_Horizontal` top to bottom (stops on Y).

Evidence: `Resources/Showtime/unreal-2026-11-21.png`.

### Reference 25 refinements (November 22)

From the user's refined reference `Resources/Showtime/refs/ref-25-amphitheatre.png`:

- **Upper-left light.** A real spotlight about 7 m from the camera, just out
  of frame at the top left, aimed across the screen (`side_*`). A 5° cone with
  a soft edge (`side_inner` 0) and a short reach (`side_range` 600) gives a band
  that fades out before the title. A second, wider (22°) and dimmer (30%) cone
  from the same lamp (`side_halo*`) is its soft spill: the fuzzy glow of lit haze
  around the ray. Path, width, core and halo brightness were matched column by
  column against the reference (`Saved/Showtime/band.py`: core within about 10
  levels, halo within 5). A longer reach lets the beam enter the denser haze
  sphere around the mannequin, where it ends in a bright lump.
- **Background.** Plates live in `Resources/Showtime/backgrounds/bg-1.png` to
  `bg-9.png` and are read from disk at startup (`FImageUtils`, uncompressed): drop
  a 16:9 PNG there and it appears in the Background tab, no rebuild or import.
  A missing file falls back to its imported `T_Background_N` (`Tools/amphi_material.py`
  imports 1 to 6 as BC7). `bg-1` to `bg-6` are the user's first six; `bg-7` is
  solved from reference 27 (below) and is the default. The plate is fitted to
  the frame of the saved camera (`camera_*`, not the live camera), at
  `amphi_distance` 45 m, so an image shows exactly as composed. The fitted plane's
  V runs bottom to top, so the runtime flips it once: until November 23 every
  background was shown upside down. The floor in front hides the plate below the
  horizon; with `amphi_reflect` on, the far strip of floor mirrors the auditorium.
- **Selected label.** Seven outline-only passes (10 to 2 px, alpha .03 to .08)
  draw an orange glow under the letters; no weight outline, and the drop shadow
  fades out on the selected row, so the strokes stay as thin as the reference.
  Slate gotchas: `FSlateDrawElement::MakeText` drops text whose tint alpha is 0,
  outline included, so the passes use alpha .002; the outline glyph is placed at
  the fill's origin, so each pass is shifted back by its outline size; and Slate
  converts colours to sRGB, so the earlier (1, .6, .34) showed as pale peach.
  (1, .42, .14) shows as orange, about (255, 174, 105).
- C17 build tag hidden (`build_tag` 0).

### Reference 27: background solved from the reference (November 23)

Target: `Resources/Showtime/refs/ref-27-target.png` (the user's composite; its C17 tag
and older white menu glow are ignored).

- **Plate solver** (`Saved/Showtime/plate.py`). Per pixel, in display-linear light:
  render = base + V × plate, with *base* a capture without a plate and V measured
  from a capture with a flat grey plate (`Saved/Showtime/calib-grey.png`, used as a
  temporary `bg-8.png`). Where the plate clearly dominates, it is solved directly
  and corrected from fresh captures (`plate.py step`; 1.1 levels mean error there
  after four steps). Everywhere else it is only filled, smoothly and no brighter
  than the trusted background at the same height. "Everywhere else" means the
  menu column, the title, the mannequin, the show light's cone (a wedge around
  the lamp, apex 982,-39 on screen) and wherever our own scene adds most of the
  light. Fine detail is copied only well away from all of these. This keeps the
  reference's cone rays, beam and letter glow out of the backdrop; an earlier
  pass that allowed them painted faint rays into it and was discarded.
  Re-solve after a lighting change: capture base and grey with the new look,
  `plate.py init <ref> <base> <grey>`, then capture and `plate.py step` two or
  three times.
- **Show light shafts.** `M_BeamGobo` takes up to eight shafts from
  `beam_shaft<i>_angle/_width/_amp` (defaults: the first target's seven). Fitted
  to the reference's fan with `Saved/Showtime/fan.py` (angular profile around the
  lamp) and `fanplot.py`: correlation 0.52 with the honest plate. Measured
  mapping: a shaft shows on screen several degrees left of its pattern angle and
  the offset is not constant, so single-shaft probes mislead; tune the full set.
  The 10° calibration comb cannot reveal the offset (it is close to one tooth).
  Captures are reproducible (two runs: correlation 1.00), but the shafts' slow
  randomness (`beam_ray_irregular`) is kept low (.08) so a still frame matches.
- **Look changes.** `spot_intensity` 37, `spot_outer` 60, `beam_ray_base` .3,
  `beam_wisp` 10, `beam_anisotropy` .45 (forward scattering brightens the cone near
  the lamp more than lower down), `side_halo` .2, floor smoke `amount` .22,
  `height` 30, `radius` 800, `scale` 100, `y` 120, `fade` .85, `pool_scatter` 2.6.
- **Result.** Mean difference from the reference over the frame (above the C17
  row): 9.0 levels, from 11.0 with yesterday's background 1. Background regions
  are within 1 to 4 levels. What remains: the cone's top near the lamp is dimmer
  than the reference (its shafts are crisper there), the smoke's wisps differ in
  shape, and the floor's right edge is a little lighter.

Background colour grading (`M_Amphitheatre`, Background tab, COLOUR) touches the
plate only. At neutral it reproduces the matched render to 0.9 levels; warmth +1
with saturation 2 turns the tiers from 41/31/27 to 56/30/18.

Evidence: `Resources/Showtime/unreal-2026-11-23-ref27.png`.

### Performance (November 21–22)

Measured offscreen at 1280×720 on the RTX 4060 laptop with Unreal's CSV profiler
(`Saved/Showtime/profile.ps1`). The A/B harness `Saved/Showtime/abtest.py` captures an image at the same
pose, profiles 900 frames, diffs the image and logs GPU temperature; `reread.py` re-reads
every capture. Under load the GPU sits at 85–88 °C and throttles to about half its clock, so
identical runs differ by up to 3–4 ms; decisions use bracketing baselines and side-by-side crops.
The CPU is not the limit (about 5 ms of real work); frame time is GPU time plus about 3 ms.

The **Perf** tab holds every optimisation as its own checkbox (keys `opt_*`). The **Optimised**
checkbox above the tabs (key `perf_optimised`, on in `showtime.json`) ticks or unticks all eight; an
`opt_*` key that was never set follows it. Together they take the look from about 31 ms (32 fps) to
about 20.5 ms (49 fps) with no visible change in side-by-side crops. A `perf_*` key, when present,
overrides its knob directly for A/B tests.

| Perf tab checkbox (`opt_*` key) | Engine knob (optimised value) | Measured saving |
| --- | --- | --- |
| Floor smoke at 1/3 resolution (`opt_smoke_res`) | `perf_smoke_screen_ds` 3 | smoke 15 → 1.6 ms (with the next row) |
| Fewer floor smoke samples (`opt_smoke_steps`): voxel depth 96 → 48 | `perf_smoke_res_x` 48 | |
| Fog: 112 slices over 10 m (`opt_fog_slices`), same spacing at the cone | `perf_fog_grid_z` 112, `perf_fog_distance` 1000 | about 3–4 ms |
| Render at 70% with a finer fog grid (`opt_render70`): TSR upscales, fog grid 3 → 2 px | `perf_screen_pct` 70, `perf_fog_grid` 2 | about 5 ms |
| Shadows on the key studio lights only (`opt_rig_shadows`): pearl rim, silver edge | `perf_rig_shadow_mask` 3 | about 3 ms |
| Smaller haze sphere (`opt_haze`) | `perf_haze_scale` 0.6 | about 1 ms |
| TSR history at 100% (`opt_tsr`) | `perf_tsr_history` 100 | about 0.8 ms |
| Occlusion queries off (`opt_occlusion`): nothing to cull, removes CPU–GPU waits | `perf_occlusion` 0 | about 0.7 ms |
| Rig lights at zero brightness switched off (always) | — | shadow maps for nothing |

To reach 60 fps one visible trade-off is still needed (not applied, the user's call):

| Option | Frame | What changes |
| --- | --- | --- |
| Screen-space reflections (`trade_ssr`, live; swaps in `M_WaterSSR`, a duplicate of Codex's water with SSR on, and hides the planar reflection) | 16.8 ms, about 60 fps | leg reflections grainier and dimmer |
| Floor smoke out of the reflection (`trade_reflect_smoke`) + coarser fog (`trade_fog96`, 96 slices) | about 17–17.5 ms, 57–60 fps | the mist reflected under the shoes goes; gaps between shafts slightly softer |

**Scalability.** The lab runs every group at Epic. The Perf tab's sliders (`scal_*`) apply Unreal's
presets through its scalability API; for variables an optimisation also sets (TSR history, lens-star
bloom resolution), "optimisation off" follows the current preset. The lab's config pins render
resolution, shadow-map size, the fog grid and the smoke step cap, so presets cannot change those.
Measured on the optimised look (about 20.5 ms): Effects at High (32-bit scene colour) and Post-process
at High within noise (about −1 ms each), Anti-aliasing and Shadows at High no gain, every group at High
or at Medium no gain; no visible change (no banding). Presets are not a lever in this scene.

Rejected (visible): smoke height layers 16–32, step cap 128, fog grid 4 px at full resolution,
render scale 67–90% with the 3 px fog grid, reflection at 50–60% (no gain), all rig shadows off,
no spot shadow in the fog, haze sphere 45%, TAA (unreliable). No gain: lens stars (at the preset's
50% they cost almost nothing), light-function slot 256, smoke lighting cache, smoke shadows, fog range
alone. 80 fps is not reachable on this laptop without replacing the volumetric cone. `max_fps`
(default 120) replaces the engine config's 60 cap.

## First checkout and launch

The repository includes the curated mannequin dependencies, prepared materials
and lab Niagara systems. With Unreal 5.7 installed at the launch scripts' engine
path, run from this directory:

```powershell
./Build.ps1
./Open.ps1 -Visible
```

Use `./Prepare.ps1 -Wait` after changing material or Niagara preparation code.
It regenerates lab assets through Unreal Python and the native preparation
helpers, with project-identity guards and CPU/GPU compilation checks. The scripts
currently target `C:/Program Files/Epic Games/UE_5.7`; adjust that engine path if
installed elsewhere. Generated binaries, caches and recovery snapshots stay local.

The curated source-copy hashes are in `Resources/asset-provenance.json`.
`Tools/copy_assets.py` records the original main-project dependency selection;
it is not required on a checkout containing the copied Content assets.

## Main menu and tuning

Launch normally for the clean menu. Press **Tab** for the right-hand Scene studio;
its **Menu** tab opens by default. `./Open.ps1 -Visible -Menu` opens directly with
that drawer; `-NoMenu` hides the artwork for scene-only diagnostics.

The frame uses vector rules, quarter-circle corners and double diamonds, a
translucent crimson panel, bundled Cormorant SC lettering and a glowing selected
row. Mouse hover/click, Up/Down/Enter and gamepad D-pad/accept select and activate
rows. Selection crossfades; Glow motion adjusts the subtle breathing underline.
Tab shows/hides studio without hiding the artwork. Layout scales uniformly from
the1280×720 reference, and oversized panels/labels fit within their available area.

The **Menu** tab offers18 numeric entries with matching sliders:

- Position, panel width/height, overall scale, first-row height and row spacing.
- Panel opacity, border opacity/thickness, ornament size, selection glow and crimson richness.
- Letter size, actual pixel letter spacing, selected-label size, text brightness and glow motion.

Show menu toggles the artwork. **Reset menu to reference** resets only its style
and layout. **Save look**, **Revert** and automatic recovery include all menu
settings together with the scene. Defaults: position112/66,400×544, font34,
tracking3, selected scale1.25, line thickness1.5. Scroll the drawer to reach all
controls. The background is not retuned by menu controls.

This remains a scene prototype, with explicit local preview actions:
Continue enters the live scene; **Escape** returns to the menu. New Game asks
before restarting mannequin/clearing water, preserving the look. Load Game shows
an empty-save state; no gameplay save backend is connected. Settings opens Menu
tuning. Quit asks before saving the look and exiting. Confirmation dialogs keep
keyboard input within their buttons; Tab/Left/Right changes button, Enter accepts,
Escape backs out. Gameplay Blueprint wiring in the main project is untouched.

Cormorant SC is bundled under the SIL Open Font License in `Resources/Fonts/`;
its source attribution and license accompany the font. No font installation or
network request is required at runtime.

## Scene interaction and saving

- Tab hides/shows the panel and gizmo.
- Click the mannequin to reveal red X/depth, green Y/sideways, blue Z/height
  handles. Drag an arrow to move the actual mesh and water colliders.
- Escape cancels a drag or deselects. Empty-space click deselects.
- WASD moves the mannequin while retaining the chosen height.
- Space toggles the authored side-step demonstration. P pauses the scene.
- Reset position, above Save/Revert on every tab, restores the starting location
  and heading. R additionally resets the water and animation time.
- F12 captures the viewport to `Saved/Captures/latest.png`.

Gizmo movement works while paused. Position limits are 450 cm horizontally from
the start and -30 to 400 cm vertically. Close-up camera follow waits until a drag
ends. Placement persists as `body_offset_x/y/z`.

Save look writes `Resources/scene.json` atomically and retains a local `.previous`
copy. Revert reloads the saved look. Live edits checkpoint after 250 ms idle and
on normal shutdown to `.recovery`; startup restores them only if the exact saved
file baseline still matches. A launcher `-Settings` path uses that file instead.

Before an authorized rebuild, run `./SaveLive.ps1`. It requests a save from the
exact running lab through `Saved/save-look.request`, waits for acknowledgement,
and checks the disk write. Do not ask the user to save repeatedly. The user
authorizes automatic save/close/normal-build/reopen of this isolated lab. Retained
native layout changes require a normal build, not Live Coding.

## Controls

There are54 sliders across six tabs, including the18 Menu numeric controls,
plus card-depth/width numeric fields, actions and visibility/contact switches.

| Ground | Water | Rain | Air | Body |
| --- | --- | --- | --- | --- |
| Pattern size | Push strength | Density | Density | Wetness |
| Broad forms | Motion threshold | Drop width | Bank height | Bead density |
| Dark areas | Contact softness | Streak length | Lower edge | Bead size |
| Contrast | Damping | Brightness | Edge softness | Bead relief |
| Background ripple | Wave relief | Turbulence | Horizontal width | Trails |
| Card depth (m) | | | | |
| Card width (x) | | | | |
| | | Fall speed | Drift speed | Runoff speed |
| | | Slant | Rolling motion | |
| | | Surface impact | Left / right | |
| | | Ripple size | Middle mist | |

The launcher accepts `-Ground`, `-Water`, `-Air`, and `-BodyCloseup`.
Body's close-up button returns to the whole scene on its next press.

## Ground and water

Ground uses a warped phase field with long curves and finer following strands.
Pattern size changes its world scale. Broad forms blends from fine grain to the
flowing pattern; Dark areas preserves the deeper black option. This is material
relief rather than coarse-mesh displacement. Background ripple controls only the
small ambient water normals; zero retains rain and contact waves.

The mannequin drives Epic WaterAdvanced/NiagaraFluids shallow water in the lab's
`NS_CrimsonShallowWater`: a 512-square grid over 10 m and a 3.5 cm puddle. The
engine solver and modules are unchanged; preparation links lab call inputs to
the live controls:

- Push strength, 0â€“3x, controls collision velocity transfer. Zero blocks new input.
- Motion threshold, 0â€“20 cm/s, rejects small horizontal contact movements.
- Contact softness, 0.5â€“20 cm, changes the collision coupling falloff distance.
- Damping, 0â€“100%, increases friction and velocity dissipation on a square curve.
  Zero retains friction 0.00025 and dissipation 0.0003; maximum is 0.01 and 0.05.
- Wave relief, 0â€“3x, changes visible collision-wave slopes, independently of rain
  and simulation energy.

By default, actual submerged PHAT-body motion gates the collision provider.
Center and six extent samples account for rotation; an 80 ms release hold avoids
sampling flicker. **Allow resting contact (legacy)** keeps stationary shapes in
the solver and reproduces the older resting disturbance. Inactive shapes do not
remain solid fluid boundaries. Pure vertical forcing retains the stock solver's
horizontal-velocity limitation.

**Try calmer contact** sets push 0.6x, threshold 5 cm/s, softness 4 cm, damping
30%, resting contact off, and clears waves. **Clear existing waves** resets only
water, including its displayed field while paused; position and settings remain.
Clear old waves when comparing settings because raising a threshold cannot
instantly remove an existing wake.

## Reflected lighting

Seven finite studio cards provide the white water highlights. The fuzzy overhead
strips, distance fade and additional distant wave bands were rejected and removed.
The water now intersects its reflected view ray with the actual card plane and
evaluates the original finite source profiles. This replaces the planar renderer's
2 m virtual intersection sphere for these sources. Source radiance, water specular
.255, opacity and saved roughness are retained. Native planar reflection still
renders the mannequin; the card actors are hidden from that capture to avoid
counting their light twice.

The card shader integrates four subpixel samples of the same rain field, averaging
reflected radiance after shading rather than averaging normals. The sample count
is fixed across depth; there are no distance waves, amplitude gains or fades.
This costs additional material work. It is a known-emitter reflection, not a full
scene ray tracer: it does not trace mannequin occlusion of a card or convolve the
finite source with a full GGX lobe. The original cards span Z=0â€“3000 cm, so their
lower ends still meet the water. Calm water consequently retains pointed sources.

Ground â†’ Reflection lights exposes **Card depth (m)** as a synced numeric field
and slider, from -200 to +200 m. Enter or leave the field to apply typed values;
dragging updates live. All seven cards move along world X. Positive is behind
the starting mannequin; negative moves toward and past the camera. Original is
80 m. The `reflection_card_depth` setting uses metres and participates in Save
look, Revert and automatic recovery. Typing in the field suppresses scene hotkeys.

**Card width (x)** adds a numeric field and synced slider from 0.1â€“4x. It changes
all seven source widths while retaining their relative sizes, height, depth and
emission brightness. Default 1x preserves the original widths. It persists as
`reflection_card_width` through the same save/recovery system.

Cards are initially vertical at X=8000 cm, centered at Z=1500 cm, with height 3000 cm and
widths 180â€“260 cm. Their Y positions are -3870, -3055, -1070, 142, 886, 2935 and
3869 cm. The mannequin starts at (0,140,0). These are emissive reflection cards,
separate from the rect lights illuminating the mannequin. The former
`reflection_light_*` and `reflection_fade_*` settings have no effect.
`Tools/prepare_reflections.py` rebuilds only `M_Water` and `M_Softbox` through
Unreal Python; full preparation uses the same definitions. No engine edits.

## Rain and wet mannequin

Rain uses 98,532 instanced streak seeds in four independent jittered layers.
Density spans four times the original capacity: old 80% is now 20%; old 100% is
now 25%. Stored `rain_amount` remains in original units, 0â€“4. Width stays in
world units, so near and distant drops project differently. No screen overlay or
minimum screen-width clamp is used. Brightness and length help subpixel drops read.

Each seed has a paired analytical surface impact using the same position/clock.
At speed 1, the 1.6 s clock has a 1 s fall; impacts last 1.05 s and expand at
28 cm/s. Surface impact and Ripple size are independent. Shallow refraction
keeps the rings visible in the bed as well as reflected light.
These are inexpensive material rings, separate from the real collision solver.

`Tools/rain_surface.ush` evaluates the original impact slope without widening or
attenuating rings by pixel footprint. The neighborhood covers the full physical
support, including large Ripple size values. Card reflection uses fixed pixel-area
samples plus Unreal TSR to filter shaded light. The ordinary water normal and
collision field remain independent. Both rain density and Surface impact zero
disable the analytic rain slope. The rejected `rain_far_detail` option has no
effect; no coarse wave layer replaces distant impacts.

Try fine storm applies a dense narrow-drop preset. Density zero disables the
rain renderer and clock. Presets live in `Resources/presets/`.

The wet mannequin uses UV-attached clearcoat beads and bounded runoff along the
surface's gravity tangent. Wetness zero restores the dry coating; Runoff speed
zero holds droplets still. Runoff does not transport fluid across UV seams.

## Smoke and horizontal width

Smoke uses Epic NiagaraFluids `Grid3D_Gas_Smoke`, duplicated as `NS_UpperGasSmoke`,
with the native heterogeneous volume renderer. It is a real GPU gas field.
The source emits downward; density buoyancy returns it upward and vorticity
curls the flow. Temperature is zero. Drift speed changes the downward/return
pace, while Rolling motion controls curl. Zero drift pauses the gas.

**Horizontal width**, 0.25â€“8x, widens the actual source along world Y (left/right
on screen) through Epic's **Non Uniform Scale** input `(1,width,1)`. Height,
depth, center and vertical flow settings remain independent. Width 1 preserves
the earlier source shape. The old `haze_spread` remains as a compatibility
baseline; it mostly enlarged the container while the spherical radius capped
at 240 cm. The new control persists as `smoke_horizontal_width`.

The domain grows when necessary to fit the source plus 450 cm of return space
at either end. Resolution follows the previous cell size, capped at 512 along
the longest axis. A required resize waits 300 ms after the last size change and
restarts the gas once; let it reform for a few seconds. Width changes within the
existing domain affect the source without clearing it. Wider grids cost more GPU
memory. The volume is not a stretched 2D image.

Bank height moves the gas container. Lower edge and Edge softness control the
independent world-space crop that keeps the center black. Left / right moves
source and container together by up to 1,000 cm. Middle mist is separate and can
fill the center; leave it zero for black. Density zero disables smoke rendering
and pauses its simulation. Cold smoke / black center applies the corresponding
preset and resets horizontal width to 1x. Nothing has been baked yet.

## Verification

Normal build and native Niagara CPU/GPU preparation are checked before reopening.
`Open.ps1 -Capture -Offscreen -Settings <saved-test-file> -PoseTime 12 -Name <name>`
renders an isolated capture without desktop input. `-ValidateControls` and
`-ValidateGizmo` run shared native callbacks only with a settings file under Saved.
`-MoveTest` exercises translation; `-FreezeBody` isolates a stationary pose.
Never point diagnostic settings at the user's live look.

Direct launches can append `-SceneSequenceFrames=16` to capture a frame sequence
every four rendered frames, and `-SceneSequenceFreeze` to keep the simulation
clock fixed. `-SceneLegacyCardProjection` is a comparison-only launch flag that
restores native card capture and disables the analytic contribution.

`-SceneValidateMenu` on a direct native launch exercises all five hit targets,
mouse selection/activation, keyboard wrap, modal routing, size extremes and
style save/revert, with isolated settings under Saved. `-SceneCaptureMenuDialog`
captures the empty-save modal. Current UI evidence: `Saved/MenuUI20261030/` and
`Saved/Captures/menu-final.png`, `menu-studio-small.png`, `menu-selected-wide.png`,
`menu-dialog.png`, `menu-extreme.png`.

Local receipts include `Saved/Validation/weather-controls.json`,
`collision-controls.json`, `collision-response.json`, `mannequin-gizmo.json`, and
`smoke-width.json`. Captures and logs remain local rather than in Git.

The frozen-pose collision comparison measured mean squared XY normals 0.000397816
with the legacy provider versus exactly zero with the movement gate. The calmer
preset gave zero over an 8 s animated idle and a nonzero wake after 90 cm travel.
These are scene-specific behavior checks, not a general fluid-accuracy benchmark.
Gizmo checks cover actual picking, XYZ translation, scaled viewport geometry,
paused lifting, cancel, save/reload, reset and empty-space deselection.

The current handoff and dated visual evidence are in `Docs/WeaponWheelUI.md` at
the repository root. Refer to that document before restoring older test settings.
