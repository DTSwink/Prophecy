# Weapon wheel UI — isolated workstream

## November 20: scene relit in Unreal

The scene, title and menu now have a native look matching the approved target
image: see [Showtime look](../Labs/MainMenuSceneLab/README.md#showtime-look-november-20)
and its "Showtime title and menu" section (`menu_style` 1). The concept notes below
are the history that led there.

## Current art direction — November 5: SHOWTIME BABY menu

**Resume here.** We are refining concept images for the LEFT main menu. The title
and scene in the latest supplied reference are approved. No final new menu has
been chosen or implemented. The user is refreshing context to continue this work.

The durable source is [latest reference](../Labs/MainMenuSceneLab/Concepts/ShowtimeBaby20261105-Nuanced-UI-I/reference.png),
copied from `codex-clipboard-e390ccbd-e8e3-407a-8595-c5484ec79d12.png`.
Use this project copy instead of depending on the clipboard temp file.
Keep SHOWTIME large / BABY small and centered above, including the title's approved
gold fans/pearls and shading. Keep mannequin, pose, water, smoke, reflections,
camera and grading fixed. Redesign only the menu, approximately x90–475/y200–635
in the1280×720 reference. Five labels stay Continue / New Game / Load Game /
Settings / Quit, in that order, Continue selected. The old C17 stamp in images
is inherited from the source; it does not identify a new variant.

### Latest review — three corrections, not yet accepted

All are in `Labs/MainMenuSceneLab/Concepts/ShowtimeBaby20261105-Nuanced-UI-I/`:

| ID | File | Direction |
| --- | --- | --- |
| I01 | [I01-smoked-platinum.png](../Labs/MainMenuSceneLab/Concepts/ShowtimeBaby20261105-Nuanced-UI-I/I01-smoked-platinum.png) | Charcoal glass, subdued warm-silver double edge, fine serif type, dark selected row. |
| I02 | [I02-warm-smoked-bronze.png](../Labs/MainMenuSceneLab/Concepts/ShowtimeBaby20261105-Nuanced-UI-I/I02-warm-smoked-bronze.png) | Warmer smoky depth, hairline bronze border, concentrated Continue highlight. |
| I03 | [I03-glass-and-ivory.png](../Labs/MainMenuSceneLab/Concepts/ShowtimeBaby20261105-Nuanced-UI-I/I03-glass-and-ivory.png) | More transparent, open corner brackets, ivory lettering and thin selection underline. |

Exact prompts/method are in that folder's `prompts.json`. All three were generated,
visually inspected, saved and shown inline. **I01 is only the assistant's stated
preference; the user has not approved I01, I02 or I03.** Next step is to take the
user's feedback on these, then refine the chosen visual language. Do not treat the
context refresh as approval or begin a runtime port automatically.

### Taste corrections that must survive the refresh

- The user liked the reference's grading and placement, but disliked the menu's
  fan corners and four outer pearl balls. Those objections do not apply to the
  approved title. The latest I studies also remove the pearls under Continue.
- F01–F20 changed mostly outlines: user said this was too limited. Variation can
  include selection, transparency, material, typography, hierarchy and detailing.
- G01–G20 exaggerated machined/gilded ornament, thick buttons and decorative
  construction: rejected as **too fancy and too similar to the title**.
- H attempted diverse colors, sans-serif/app layouts and pale blocks. User stopped
  it after H09: **“ugly and looks alien compared to the rest”**, asking for nuance.
  H has only9 actual variants; its20-entry prompt manifest is a plan, not20 outputs.
  Do not complete the remaining H prompts or revive that direction unasked.
- The working correction is subtle finish within the scene's visual language:
  fine serif lettering, smoke, translucent black, restrained warm silver/champagne
  and controlled highlights. Avoid swinging between bare outline swaps and ornate
  jewelry, or equating variety with unrelated app design. This correction is still
  awaiting user evaluation; it is not a newly approved final style.

### Saved concept trail and workflow

All folders below are under `Labs/MainMenuSceneLab/Concepts/` and are local artwork.
Earlier rounds are reference history, not instructions to resume them.

| Folder | Useful context |
| --- | --- |
| `ShowtimeBaby20261104`, `ShowtimeBaby20261104-Nouveau`, `ShowtimeBaby20261104-Nouveau-B`, `ShowtimeBaby20261104-B18-Refined` | Title exploration; initial12 and later B18 informed the selected family. |
| `ShowtimeBaby20261105-Neutral-C` |20 reduced-red palettes; C17 smoked amber selected. |
| `ShowtimeBaby20261105-Title-Luminosity-D` |10 title-brightness trials; user set this approach aside. |
| `ShowtimeBaby20261105-Scene-Integration-E` |20 title-lighting/material trials; use latest supplied reference for the chosen result, not a guessed E number. |
| `ShowtimeBaby20261105-Menu-Frames-F` |20 frame-only studies; insufficient scope. |
| `ShowtimeBaby20261105-Crafted-UI-G` |20 complete but over-ornate redesigns; rejected. G18's accidental floor reflection was corrected. |
| `ShowtimeBaby20261105-Reframed-UI-H` |9 generated before rejection; stop here. |
| `ShowtimeBaby20261105-Nuanced-UI-I` |Current3 corrections plus durable reference and prompt manifest. |

Use built-in ImageGen through the imagegen skill, one image at a time. User
explicitly preferred continued image generation over pixel-based brightness edits.
Save outputs/prompts in the project. Show full images directly in chat, with clear
variant labels; HTML-gallery-only delivery failed for the user. Generated concepts
are visual approximations, not pixel-identical preservation, runtime assets or
working controls. Inspect the background too: no invented menu reflection on water.

The laptop previously became unresponsive under load. No parallel generation,
unnecessary Unreal builds, local renders or desktop takeover for concept work.
These rounds did not change native code, scene tuning, Blueprints, assets or run
builds/pushes. Preserve unrelated dirty work. For a later authorized implementation,
read the native baseline below and lab README; use SaveLive rather than repeatedly
asking the user to save. Existing lab rebuild authorization remains, but does not
mean a build is needed for image exploration.

## Main-menu scene — October30: native reference menu

Historical implementation baseline; the November5 artwork above is not integrated.
Process IDs and open-window statements in dated sections are historical evidence.

Native Slate menu added to the isolated MainMenuSceneLab, over the approved live
background. Reference-space frame112/66,400×544; vector triple rules, curved
corners, double diamonds, translucent crimson glass, small-caps serif typography
and selected-row glow. Cormorant SC Regular is bundled with OFL/source attribution;
no generated/raster menu image or runtime download. Explicit per-glyph tracking
avoids Slate simple-text letter-spacing inconsistency. Cached composite font
uses the current font API. Defaults font34/tracking3/selected1.25/line1.5.

Scene studio moves to the right and uses two rows of tabs. Menu(index5) is default
on Tab, with18 numeric fields/sliders plus Show menu and menu-only reset. All
menu_* values use native Save/Revert/250ms recovery. New launch shows clean menu;
Open.ps1 -Menu opens tuning, -NoMenu hides artwork. Uniform1280×720 layout scales
with viewport; frame movement/scale and long labels fit their available bounds.
The existing ground, water, rain, smoke, wet body, gizmo and card controls remain.

Mouse hover/click and Up/Down/Enter/D-pad operate rows. Continue enters scene
preview; Escape returns. New Game confirms mannequin reset/water clear without
changing saved look. Load Game is an honest empty-save state (no game backend).
Settings opens Menu tuning. Quit confirms Save and exit. Modal keyboard routing
and focus prevent menu activation or mannequin movement underneath; focus returns
to viewport after closing. Main project Blueprints/gameplay are not integrated.

Native normal build, isolated interaction/save/revert checks and actual rendered
UI review cover the reference1280×720,960×540 drawer,1920×1080 alternate selection,
a modal, and extreme panel/font settings. Evidence Saved/MenuUI20261030 and
Saved/Captures/menu-*.png; Validation/menu-controls.json uses native event handlers
and shared callbacks without OS input. Default scene values are retained from the
SaveLive backup; new menu defaults are appended on save. Scene materials are not
regenerated. User approved background checkpoint remains d195d6d0; this UI work
has not been pushed. Review44168 was saved/closed and clean review55888 reopened.
See lab README for controls and prototype action meanings.

## Main-menu scene — October30: approved finite-card reflection checkpoint

User approved this iteration and requested a push. SaveLive captured the current
look without closing review44168: rain_amount0.58208954 (14.55% on the density
slider), impact1, ripple size2, card depth80m and width1x. This saved look
supersedes the heavy-rain diagnostic settings described below.

The user rejected the distant procedural wave LOD as a visible wavy/flat/wavy
transition and explicitly requested no such workaround. That layer is removed,
as is footprint broadening/attenuation of the original analytic impact normals.
`rain_surface.ush` shares the exact seeded ring field between water shading and
reflection samples; its neighborhood covers the full38*size support, including
large Ripple size settings. `rain_far_detail` is obsolete and has no effect.

The remaining projection error was separate: UE's planar reflection used the
saved NormalDistortionStrength200 as a 200cm virtual intersection sphere while
the emitters are80m away. `reflection_cards.ush` now intersects reflected view
rays with the seven finite cards at their actual X plane, Y positions, Z0–3000cm
and current widths. It uses the original UV profile, mask and emitted radiance,
with UE's EnvBRDFApprox at F0=.0204 and saved roughness. Native card actors retain
their transforms for controls but are hidden from planar capture to avoid double
counting. Native planar reflection remains for the mannequin.

Fixed2x2 pixel-area quadrature evaluates the same rain impacts and source rays
at every depth, then averages alpha-weighted radiance. It does not average normals
or invent coarse waves. Unreal TSR remains enabled. This costs more shader work;
no frame-rate guarantee is made. Known-emitter tracing does not test mannequin
occlusion of a source or convolve a full GGX lobe. Because the original sources
meet the water, calm-water endpoint geometry remains pointed. Maximum rain still
has fine far-highlight shimmer; this is a corrected geometric prototype, not a
claim of a completed reference match or fully converged antialiasing.

Ground → Reflection lights contains synchronized numeric entries and sliders:
Card depth(m), -200…200, default80; Card width(x), .1…4, default1. Both update the
actual actor transforms and shader uniforms immediately and use Save/Revert,
SaveLive and recovery. Width scales the original180/220/260cm source widths;
height, relative sizes and emitted radiance are retained. Editable-text focus
suppresses scene hotkeys, allowing normal typing and Ctrl+A.

SaveLive preserved review29884 before graceful close. Normal build and focused
M_Water/M_Softbox preparation passed. Native checks verify negative/zero/positive
depth, narrow/wide widths, shader uniforms, all seven transforms, save/reload and
existing weather controls. UI capture inspected. Flat-water calibration measured
mean source-pixel RGB .65226 versus .65219 for the original capture, with mean
absolute difference .00512; source locations agree. Two16-frame final sequences
check moving rain(t3.0167–6.55) and paused rain(t3.0167). They remove the broad
wavy/flat/wavy band but expose remaining sampling noise: paused far-highlight
mean RGB frame difference .0804 on a0–1 scale. A separate-translucency-off probe
did not materially improve this and was not retained. The200% screen-percentage
comparison was diagnostic only. Do not describe still-image agreement as proof
of temporal convergence.

Evidence is local under `Saved/RainFilter20261029/`: final-review.json, build-final.log,
prepare-quadrature.log and quad-moving/paused/controls logs. Captures are
`Saved/Captures/rain-filter-quad-*`; control receipts are in Saved/Validation.
At implementation completion, scene.json matched the heavy-rain live-saved.json
(rain4, impact1, ripple size2, card depth80, width1). The approved save above is
now current. Review44168 remains open on Ground. No desktop input or main-project/
engine changes. Scene checkpoint prepared for the authorized push. Earlier distant
wave captures and the prior overhead/fade experiments remain rejected history.
`-SceneLegacyCardProjection` is only a diagnostic comparison switch.

## Main-menu scene — October29: lighting reverted / explanatory schematic

Both lighting revisions were rejected. Restore is complete: original seven
upright emissive reflection cards, original UV profile, mask threshold.025 and
constant water specular.255. No distance fade or fuzzy overhead strips remain.
Native MainMenuSceneLab.cpp matches pushed HEAD. Water normals, roughness,
opacity, camera and all user tuning are preserved. Former reflection_light_*
and reflection_fade_* options have no effect.

Cards: centers X8000/Z1500cm, Y[-3870,-3055,-1070,142,886,2935,3869]cm;
height3000cm, widths180/220/260cm repeated. Reflection-only emissive geometry,
not the rect lights illuminating the mannequin. Mannequin base(0,140,0)cm.
Actual rect light positions: crown(80,270,380), left(-120,-70,200),
front(-310,160,280), red bounce(70,80,30), low silver(-120,310,75),
smoke backlight(500,-650,1000). Directional fill rotation(-72,20,0), no
meaningful source distance. Camera(-465,35,64), pitch1.3, horizontal FOV51.

SaveLive preserved the current look before closing38648. Normal build and
focused M_Water/M_Softbox preparation pass; no errors. Review19976 reopened on
Ground, responding, scene/smoke ready05:17:33 Warsaw. Resources/scene.json hash
matches Saved/ReflectionRevert20261029/live-saved.json. No desktop input or push.
Prior overhead and distance-fade captures/receipts are rejected history.
The requested separate rotatable schematic uses these positions/dimensions,
with an approximate mannequin silhouette, native orbit/zoom/pan and selectors.
It does not control the Unreal scene. Verified in an isolated headless browser.

## Main-menu scene — October29: horizontal smoke width

Air → Horizontal width now scales the actual native smoke source0.25–8x along
world Y using Grid3D_Gas_SphereSource's Non Uniform Scale input. The old Spread
mostly enlarged empty domain space while its sphere radius capped at240cm.
New smoke_horizontal_width defaults1 to preserve the saved plume; legacy
haze_spread still supplies the original domain/radius baseline. Height, depth,
position, crop and vertical flow stay independent. Domain grows only to fit the
source plus450cm at each end; adaptive maximum-axis resolution preserves old
cell size up to512. Resize is delayed300ms after the last size change; it restarts
the field once, so allow a few seconds for gas to reform. Changes fitting the
existing domain affect emission without clearing the field.

Normal build and native Niagara CPU/GPU preparation pass. Typed source scaling,
source radius, domain bounds, save/reload and existing controls pass. At8x the
source scale is(1,8,1), radius remains227.87cm, domain1000×4545.916×650cm.
1x/4x/8x12s renders inspected;4x visibly spans the upper frame. Evidence under
Saved/SmokeWidth20261029/ and Saved/Captures/smoke-width{1,4,8}.png;
small curated receipts are included in Verification/. User tuning saved with
SaveLive before closing28136: rain4, smoke shift7.4628cm, existing water settings
preserved byte-for-byte against Saved/SmokeWidth20261029/live-saved.json.
User authorizes push of this scene checkpoint. Generated outputs and unrelated
workstreams are excluded. The lab README documents rebuilding from checkout.
Previous review PID20344 opened on Air, responding; scene and smoke ready
03:57:58 Warsaw. It was later saved and closed for the lighting update above.
Horizontal width starts at1x to preserve the current look.

## Main-menu scene — October29: water collision controls

Water tab exposes five live sliders: Push strength, Motion threshold (cm/s),
Contact softness (cm), Damping, Wave relief. Existing background and rain sliders
stay independent. Try calmer contact sets0.6x/5cm/s/4cm/30%, resting contact off,
and clears old waves. Clear existing waves resets only water, including displayed
normals while paused; it retains position and all settings.34 sliders total.
All tuning uses the established automatic recovery/SaveLive workflow.

The old provider remains active even at zero measured bone movement. Frozen
native comparison: always-present contact normal XY energy0.000397816 versus
exact0 with the new gate. Raising only the native speed threshold barely changed
the old footprint. The attempted KeepWaterDepthInsideColliders branch increased
it and is rejected; the final system explicitly retains original false. No engine
modules edited. Its unused experimental duplicate is archived in Saved.
Final gate measures PHAT body transforms whose bounds reach the3.5cm surface,
including angular motion via center and six extent points. It admits the actual
whole-mannequin provider when measured horizontal speed exceeds the slider and
holds80ms after motion to avoid sampling flicker. Resting contact (legacy) bypasses
this gate. Nonmoving shapes are absent as fluid obstacles; vertical-only forcing
still has the stock horizontal-speed limitation. This is a prototype wake driver.

The five slider bindings change actual native module inputs (velocity multiplier,
minimum speed, soft falloff, friction/dissipation) except Wave relief, which adjusts
the existing InteractionStrength material uniform. Damping uses a square curve,
friction0.00025→0.01 and dissipation0.0003→0.05. Zero push blocks new forcing.
Previous1x/1cm/s/4cm/zero-damping defaults retained; gate defaults enabled.
Animated idle at1cm/s gives faint waves; calmer5cm/s gives exact0 over the8s test.
A90cm movement at the same calmer settings still produces0.000135745 normal energy.

Normal build and lab-only Niagara preparation pass. Shared native control/save/
revert/recovery checks and finite GPU normal readbacks pass. Evidence:
Saved/Validation/collision-controls.json, collision-response.json,
weather-controls.json; Saved/Captures/contact-gated-studio.png visually inspected.
SaveLive saved exact live state before closing26304. Resources/scene.json remains
byte-identical to Saved/CollisionControls20261029/live-saved.json. No desktop
input, main-project assets, engine changes or push.
Previous visible review PID28136 reopened on Water; responding and scene/smoke
ready03:38:01 Warsaw. User rain0/background30.597%/wave relief0.8 retained.

## Main-menu scene — October29: mannequin translation gizmo

Click the mannequin to select it; drag redX/depth, greenY/sideways or blueZ/height
handles. Selection uses the live copied PHAT with QueryOnly collision; movement
updates the actual mesh/colliders, including while paused. UI overlay uses world
projection and continuous subpixel deprojection to avoid depth-axis stepping.
Esc cancels a drag or deselects; empty click deselects; Tab hides controls/gizmo.
Reset position is above Save/Revert on every tab, restoring original position
and heading. R additionally clears water as before. Position is body_offset_x/y/z,
included in Save/Revert/automatic recovery; WASD preserves height. Limits:450cm
horizontal offset, Z-30…400cm. Close-up camera waits until drag ends before following.
Normal build passes. Native shared-handler checks verify actual collider picking,
40cm XYZ drags, scaled geometry, paused lift, cancellation, save/reload, reset and
empty-space deselection. Weather/recovery checks also pass. Evidence:
Saved/Validation/mannequin-gizmo.json, Saved/Captures/mannequin-gizmo.png and
Saved/MannequinGizmo20261029/validation.log. No desktop input or asset preparation.
SaveLive.ps1 preserved user rain0/background30.597% before closing PID30320;
original scene.json remains byte-identical to Saved/MannequinGizmo20261029/live-saved.json.
Previous visible review: PID26304, Ground tab; saved/closed for collision tuning.
Rain remains off and Background ripple remains30.597%.

Latest addition: Ground → Background ripple (`wind_strength`,0–100%, existing16%)
controls ambient normals only; zero retains rain/contact waves.29 sliders total.
User requires automatic preservation, no repeated Save prompts. Run SaveLive.ps1
before authorized rebuilds: exact native settings save via Saved/save-look.request,
acknowledged and disk write checked. Live edits also checkpoint after250ms idle
to scene.json.recovery; startup restores only if its exact saved-file baseline
still matches. Save/Revert synchronize recovery; normal shutdown checkpoints.
Initial implementation-only Live Coding patch installed the save IPC without
native layout changes; current rain-off tuning was saved exactly before closing
PID12136. Subsequent new storage uses a normal build. Backup:
Saved/AmbientRipple20261029/live-saved.json. No desktop input used.
Normal build and native controls pass: ambient zero/live readback, save/reload,
recovery.81 versus saved.37 and explicit Revert. Ground tab visually checked in
Saved/Captures/background-ripple-control.png. Previous review PID30320 opened on
Ground with rain0/background16%; scene/smoke ready01:56:41 Warsaw. SaveLive.ps1
ack/disk-write verification passed. That review was later saved/closed for the gizmo update.

Density now offers four times the old maximum: old80%=new20%, old100%=new25%.
98,532 seeds across four independently jittered layers, with paired surface
impacts. Stored rain_amount remains in original units, now0–4; no saved-look
migration. User explicitly saved before rebuild; scene.json is backed up at
Saved/DenseRain20261029/prior-saved.json. Fine-storm button/preset uses new95%.
The source now emits downward near the center; native density buoyancy
turns the gas upward and vorticity rolls it. Drift controls downward speed and
return acceleration, zero pauses; Rolling motion remains independent. Current
12% drift gives source(0,0,-64)cm/s, density coefficient-.016 and gravity-980Z.
Source is20cm above center, radius~228cm at saved spread, leaving return space.
Height/lower-edge/left-right and all other tuning remain unchanged.
Final normal build and material/Niagara preparation pass (0 preparation errors/
warnings). Native controls pass persistence at raw rain3.27 and both material
readbacks.20%/100% captures have19,718/98,532 active seeds with identical fall
speed, width, length and impact strength. Actual user scene.json is byte-identical
to the saved backup.8s/18s smoke renders show evolving density in frame; typed
bindings confirm downward source and upward density force. No direct GPU velocity
measurement. Receipts: Saved/Validation/dense-rain.json, downward-smoke.json and
weather-controls.json. Current preview: Saved/Captures/dense-roll-studio.png.
Earlier review: PID12136 reopened visibly on Air with saved settings;
SCENE_READY/SMOKE_GAS_READY and responding window verified01:17:13 Warsaw.
It was later saved automatically and closed for the ripple/recovery update.

Latest revision replaces the patchy bed with one warped phase field: long curves
and finer strands following the same flow. Saved scale0.75 and independent dark
areas remain. Background water normals are reduced50 times; rain/contact now
dominate. Rain rings last1.05s and expand28cm/s, with directional antialiasing and
shallow refraction so they bend both the reflected lights and submerged pattern.
Rain remains cheap analytical material animation paired to actual3D streaks.
Mannequin disturbances remain actual Epic shallow-water simulation. In the lab
copy, SDFSoftCollisionFalloff30→4cm fixes weak coupling in the3.5cm puddle;
friction0.00025 and velocity dissipation0.0003 reduce wake loss. Stock two substeps
and engine solver retained. Purely vertical contact remains limited by the stock
horizontal-velocity gate. No repeating artificial foot rings were added.

Current isolated project: `Labs/MainMenuSceneLab`. The rejected noise-volume mist
is replaced by Epic NiagaraFluids `Grid3D_Gas_Smoke`, duplicated as
`NS_UpperGasSmoke` with the native Volume Renderer. The GPU gas field rolls and
advects, with zero temperature and art-directed upward density buoyancy. The
engine template stays unchanged.
The stock plume pivot is centered; runtime bounds match the actual grid, and
unused ambient-smoke collision branches are disabled. Mannequin collision still
drives the independent live shallow-water solver.

Air has Density, Bank height, Lower edge, Edge softness, Spread, Drift speed,
Rolling motion, new Left / right and optional Middle mist. Left / right moves
container and source together ±1000cm without resetting the field; current200cm.
Lower edge is a fraction down from the
camera top; smaller keeps more black. Its world-space extinction/emission mask
is independent of bank height. Middle mist0 leaves the center clear. The Cold
smoke / black center button sets density65%, height350cm, lower edge28%, softness6%,
spread1, drift12%, roll65%, shift200cm, mist0. This is a preset, not the current
user look. All43 live user settings, including unsaved edits, were captured via
native F12 report and preserved exactly in scene.json; only new shift200 was
added. Current smoke height394.03cm/spread1.6026/roll27.985%/lower-edge30.075%.
Backups: `Saved/PuddleRevision/prior-live.json` and `prior-saved.json`. Earlier
smoke backup/preset remain available; do not restore them over current tuning.

The studio now has29 sliders across Ground/Rain/Air/Body. Physical rain widths,
depth fading, dense-fine preset, connected ground undulations, UV-attached
clearcoat beads and bounded gravity-tangent runoff are retained. No rain screen
width clamp, no smoke sheets and no old panning-noise volume in the active scene.
Body close-up remains available; runoff does not transport fluid across UV seams.

Normal build-puddle-3 and preparation pass; latest preparation has0 errors/0
warnings. The helper checks actual Niagara CPU/GPU compilation before saving.
Native control bindings, cloud translation, enable/disable and Save/Revert pass.
Current renders: `Saved/Captures/puddle-studio-final.png`, `puddle-rain-final.png`,
`puddle-rain-after.png`, `puddle-contact-final/disabled/after.png`. Exact settings
and controlled raw GPU normal fields are alongside. At3.2167s, moving collision
on produces XY energy0.000369499; disabled gives exactly0. At4.5s, outer250–350cm
energy is3.25times higher, supporting outward propagation after root movement
stops. Rain frames3.2167/3.5167s visibly change ring/reflection shapes.
Receipts: `Saved/Validation/puddle-collision.json`, `puddle-rain-motion.json`,
`weather-controls.json`. Earlier cold-smoke tests retain evidence for evolving
gas,125x224x82 grid at Spread1 and an upper boundary clearing the tested region
to RGB0. `depth-rain-final.png`/`pearling-closeup.png` document retained body/rain
work. No VDB/cache bake yet. These are native renders/shared callback checks,
not desktop mouse-drag tests. Visual fidelity remains an art-review checkpoint.

User explicitly authorizes automatic closing/rebuilding/reopening this scene lab
without asking each time. Latest instruction is "without using my computer,
resume": no further desktop input; use files/CLI/offscreen rendering. Prior
review PID23860 and later29744 are closed. October29 user saved before this
automatic rebuild. Subsequent verification used only offscreen renders and
native callbacks; saved tuning preserved. See current review status below.
Preserve saved tuning and unrelated sessions. Never
prepare materials while the lab is open: Windows locks loaded assets. Use a
normal build for retained native layout changes. See journal for current review.
User can launch `Open.ps1 -Visible -Air`. Tab panel, WASD movement, Space demo, P pause,
R body/water reset, F12 capture. Save look retains the last file as .previous;
Revert reloads. No main-project/Blueprint/engine/other-lab edits or cleanup.

### Retained live water implementation

New isolated project: `Labs/MainMenuSceneLab/MainMenuSceneLab.uproject`.
User requested the ground, water and lighting first, with unscripted mannequin
collision and later inexpensive rain. Current reference is copied exactly from
`codex-clipboard-2b655c08-1b69-43d0-9c92-2f686e3b9bab.png` to the lab's
`Resources/reference.png`. Earlier concept galleries remain unchanged.

The initial custom CPU water prototype looked poor and is superseded. Current
solver reuses installed UE5.7 WaterAdvanced/NiagaraFluids `Grid2D_SW_WaterBody`.
Lab-only duplicate `NS_CrimsonShallowWater` lowers the module's collision speed
threshold from30 to1 cm/s; engine assets/solver remain unchanged.512² GPU field,
ten-metre patch,3.5cm surface,negative bottom contour. PhysicsAsset shapes drive
collision, registered explicitly on the Niagara collision data interface after
compilation. RGBA16f output is signed world-normal XYZ plus foam A, not height.

Water combines live normals and layered Epic water textures (background reduced
50times in the current revision). The crimson bed,
metallic mannequin, studio sources and planar reflection are native geometry /
materials. Correct clip-plane setting is `r.AllowGlobalClipPlane=True`; an early
incorrect `r.SupportGlobalClipPlane` setting meant those older streaks were only
direct light specular. A later emissive-body probe confirms real reflected body
and capture-only cards with the far rect lights removed.

Earlier baseline before the current puddle revision: paired native GPU
readbacks at3.2167s with identical10cm unscripted root translation: collision on
XY-normal energy0.000165581; collision off exactly0. No scripted ripple spawning.
Evidence: `Saved/Captures/gentle-contact-on/off.*`, `reflection-confirmed.png` and
`Saved/Validation/verified-water.json`. These test the actual GPU output.

Earlier water-only preview: `Saved/Captures/crimson-water-final.png` with GPU
readback JSON. Depth-limited bed refraction, tapered reflected sources and
filtered reflection glints remain. Current matching is an art-review checkpoint,
not a claim of pixel identity. The UEFN mannequin is still a placeholder; the
decorative main-menu panel is a separate later pass.
The main project, existing UI labs, Blueprint wiring and source animation assets
were not edited. No main editor restart, push or storage cleanup performed.
Full build/run/architecture notes: `Labs/MainMenuSceneLab/README.md`.

## Main menu concepts - October 27, 2026: twenty larger ruby-and-gold refinements

Historical review gallery: `Labs/MainMenuConcepts/2026-10-27-ruby-refinements/index.html`.
User selected the ruby-and-gold framed menu and requested 20 more sophisticated
versions, each longer/taller and wider. Exact supplied attachment
`codex-clipboard-896cceb5-e77b-4f25-b8e1-dbd60686d2c7.png` is copied losslessly
to `reference-selected.png`. Keep the enclosing rectangular shape, translucent
ruby/black interior, bright ivory text and vertically stacked actions. This round
refines that selected family rather than exploring unrelated layouts.

Every generated panel is visibly wider and taller than the supplied reference.
Prompts target roughly 475 x 732 pixels from the reference's roughly 347 x 555;
these are design targets, not measured runtime bounds. More interior spacing,
frame joins, typography, selection treatment and ornament provide the variation.
The approved crimson water, reflections, black void and mannequin remain the
scene reference. No title/logo or additional menu actions.

01-05 Frame: Quiet atelier, Architectural rebate, Jeweller's setting, Floating
inner rail, Stepped classic. 06-10 Typography: Roman inscription, Editorial
ivory, Humanist classic, Bookplate prestige, Ceremonial spacing. 11-15 Material:
Polished ruby, Smoked champagne, Satin garnet, Enamel and gilt, Crystal bevel.
16-20 Detail: Deco fan, Engraved laurel, Long lozenge, Corner compass,
Atelier synthesis. All retain CONTINUE, NEW GAME, LOAD GAME, SETTINGS, QUIT in
that order, with Continue selected.

All 20 generated with built-in imagegen and individually visually reviewed for
size increase, text, enclosure, visible water and unobstructed mannequin.
Twenty unique decoded 1672 x 941 PNGs, 33,481,486 bytes (31.93 MiB); reference
copy hash verified. Exact prompts/source paths are in `manifest.json`, dimensions
and SHA256 in `validation.json`. Gallery links and script syntax checked.
Arrow keys browse; B compares the reference; D enables scrolling 2x inspection.
Selected concepts now have a #concept-NN URL for easier identification.
No live browser interaction used for validation. User selection pending.

These are bitmap concepts with baked translucency, not runtime materials or
working menu controls. Scene preservation is visual, not pixel-identical.
No Unreal/native UI/preset/build/push changes.

Previous enclosed-panel gallery remains intact at
`Labs/MainMenuConcepts/2026-10-27-enclosed-panels/index.html`: 20 typography,
craft, glass and geometry studies (31.97 MiB), original reference and prompts.
The current ruby-and-gold selection supersedes its unrestricted style search.

Previous broad UI gallery remains intact at
`Labs/MainMenuConcepts/2026-10-27-ui-directions/index.html`:20 typography,
layout, material and graphic directions,32.34MiB, with its reference/prompts.
The latest enclosed-panel requirements supersede that round's unrestricted layout.

Previous lighting gallery remains intact at
`Labs/MainMenuConcepts/2026-10-27-reflected-lights/index.html`:20 intensity,
arrangement, source-shape and colour studies,32.87MiB, with its original reference,
prompts and validation. Lighting is now selected via the user's new attachment.
The scene still has no new scenery, celestial ornament, visible light fixtures
or beam above the water.

Previous ground-only review remains intact at
`Labs/MainMenuConcepts/2026-10-27-crimson-fine/index.html`:20 slight colour,
pattern, reflection and water refinements,33.40MiB, with their original selected
reference and exact prompts. Parent review:
`Labs/MainMenuConcepts/2026-10-27-checker-crimson/index.html`; earlier diverse
grounds: `Labs/MainMenuConcepts/2026-10-27-ground-art/index.html`.
Preserve all selected references; original rippled red was chosen over the
prior smoothed lacquer replacement.

## Current checkpoint — October 24, 2026

**Accepted checkpoint:** user approved and saved the pause menu, then requested
this UI work pushed. Latest saved unselected opacity is0.8032181263, selected
whiteness0 and right extension200. Both isolated UI labs, their assets/fonts/
presets, the font study and pause concept galleries are included in this push.
Build/cache/capture folders and other chats' work are excluded. User cancelled
the separate disaster-recovery audit; do not perform or claim that audit here.

**Underline and hover controls:** R panel includes **Underline left crop**
with range0–0.05 (up to5% of line length),20× finer than its original full-length
range, displayed to four decimals. Saved as `underline_left_crop`, default0.
Right star stays fixed; line start and line glow shorten together.
**Text-to-line spacing** (0–30, default16) persists as `underline_gap`.
**Selection color…** is the live color picker. Save settings retains all.
**Selected text whiteness** blends selected label RGB from original(.96,.95,.93)
at0 to pure white at1, default0 (`selected_text_whiteness`). **Unselected text
opacity** controls the other labels' opacity0-1, default.90
(`unselected_text_opacity`); selected opacity remains1. Both persist via Save.
Controls now follow creation order top-to-bottom. Original controls first,
then hairline, line gap, crop, top/bottom padding, right extension, whiteness,
opacity. User explicitly requires new controls appended at bottom before Save,
not inserted among earlier controls. Fonts, underline, colliders and saved
user tuning untouched by this addition.
User reauthorized ONLY right-collider extension after the morning rollback.
Restored **Hover right extension** (0-200, default0, `hover_padding_right`),
with zero using the longest label's common horizontal span for all rows.
Fixed visual underline length is intentional and unchanged; do not make it
label-relative. Rendering source and saved JSON hashes unchanged by this task.
Earlier fixed hairline advances and separate top/bottom padding are retained.
Unpadded bottom is the underline;
upper edge mirrors around glyph center. **Hover top padding** and **Hover bottom
padding** independently extend those edges (0–20, defaults0); saved as
`hover_padding_top`/`hover_padding_bottom`. Old `hover_padding` initializes both
if separate values are absent. Overlap still resolves to the glyph center,
not the asymmetrically padded rectangle center. Cached, no recurring tick.
October24: fixed hairline-driven letter spacing. Drawing and hit bounds now
advance characters using fixed Medium (optical10) metrics at the selected text
size, plus user tracking. Optical strength changes glyph contours only; no
accumulated letter-position drift. Current Medium appearance preserved.
Four-action build18.55s;351/351 input/bounds checks pass, including independent
padding. Native optical0/Medium/1 comparisons change4152/4864 menu pixels and
zero outside menu in that earlier comparison. Latest opacity/control-order
build passed12.31s (four actions; prior partial edit build22.77s also passed).
351/351 input checks passed, fresh native checkpoint captured. Owned pause
lab14944 open; saved settings preserved, including right extension200. No
main-game integration. Painter tint now intentionally differs from the old
collider-only source hash; underline remains fixed and unchanged.

**Approved font correction now loaded:** user approved the isolated optical-size
study and requested it as an option. **R → Menu hairline strength** replaces the
rejected translucent outline. It selects19 authored Bodoni Moda optical sizes
24→6 at constant weight400 (0original,1strong); initial B Medium is size10.
Actual single-fill glyphs, no outline, no faux bold. PAUSED/footer/decorations
are unchanged. Designer optical adjustments affect curves; advances now stay fixed;
do not claim every heavy contour is mathematically identical.
Save settings persists `menu_hairline_strength`; all13 earlier layout/tuning
values preserved, backed up in `Resources/pre-optical-user-preset.json`.
The study remains at `Labs/PauseMenuLab/FontStudies/Hairlines/index.html`.
Static fonts total~1.1MB, reproducible with Resources/Fonts/build_optical.py.
Four-action incremental build passed21.67s;21/21 input checks passed.
VerifyOptical.py:6304/7184 changed menu pixels for medium/strong and ZERO
changed outside menu. Actual native review inspected; no embossed coloring.
Review instance25084 left open. Only owned pause lab restarted; wheel4296
and main project untouched. No production hookup yet.

User selected **10 — Silent Type** from the first pause-menu set. Ten close
variations are ready in `Labs/PauseMenuConcepts/2026-10-23/silent-type-variations/`
(about19MiB), with numbered gallery and exact prompts in `manifest.json`.
They preserve the left menu, oversized serif title, forest scene and violet
selection while varying typography, spacing, blur and selection ornaments.
User chose **02 — Fine Underline**. Native checkpoint01 is now available in
`Labs/PauseMenuLab`, a separate UE5.7 project. See its README for controls
and modular source. Final4-action build passed16.62s; actual1672×941 render
reviewed and21/21 handler checks passed (three hover scales, keyboard wrap,
resume/Escape and tuning close). Review instance11072 left open.
Title uses Antic Didone, menu Bodoni Moda; OFL licenses included. The background
is a clean imagegen extraction; UI itself is live Slate with separate blur,
gradient, typography, underline, star and glow. R opens tuning, F5 reloads,
F12 snapshots, P hides hints. Save persists `Resources/pause.json`.
Approximately43MiB including build outputs; no large PCH. Wheel4296 and
its settings remain untouched. One isolated font-loading assertion was fixed
by using LazyLoad for file-backed composite fonts; final launch passed.
User approved checkpoint01; its subsequent outline trial was rejected and
replaced by the approved optical-size control described above.

User accepted the latest wheel controls and moved to pause-menu exploration.
Twenty numbered, separate concepts generated with built-in imagegen are in
`Labs/PauseMenuConcepts/2026-10-23/` (about42MiB). `index.html` is the review
gallery; `manifest.json` stores all exact prompts, references and original paths.
English labels, translucent forest gameplay backdrops, white celestial linework
and violet selection tie the concepts to the wheel. Await user selection before
pause-menu implementation. Main game and wheel source unchanged by this artwork.
Requested Blueprint push was checked: no saved Blueprint changes, no ignored
custom Blueprint candidates; fetch/push confirmed branch already current at
16d490e0. The modified TestNN map and unrelated work were not staged.

The user approved the constellation layout with **local shadows** and requested
incremental, modular implementation, isolated from the main game. **All UI and
communication must be in English** (explicit correction on October 22).

The independent UE 5.7 project is `Labs/WeaponWheelLab/WeaponWheelLab.uproject`.
It runs its own native Slate viewport over the original forest screenshot. No
Prophecy maps, Blueprint wiring, physics, main C++ modules or plugins were edited.
No managed Git worktree or full content copy is needed for this small project.

Checkpoint 03 adds eight distinct orbit profiles: different tilts, gaps and inner
curves replace repeated dashed rings. Stars and pearls are evaluated on their
carrying curves, including the concentric connecting arcs. All eight weapon
centers still share one radius. Neutral white engraved icons and antialiased
ornaments remain; the selected crescent and star now have localized soft glow.
The name backing is a continuously fading Gaussian veil without a flat oval
center. Whole-wheel size, selection glow and a native live color picker are
available in Settings. No inventory or
production gameplay hookup yet. Stop for the next visual rating before extending
scope or moving it into the main project.

October 23: replaced the shared Ornament brightness slider with **Center
brightness**, **Circle line brightness** and **Connecting line brightness**.
Each is independent, ranges 0–1 and persists with Save settings. Center owns the
name, two stars, diamonds and horizontal strokes; circles own their orbit lines,
stars/pearls/pinpoints and bomb spark; connectors own their arcs/stars/pearls.
Selection color/glow, weapon drawings and dark backings retain separate controls.
Center starts at 1; circles/connectors inherit the user's saved 0.3777549863.
Legacy `ornament_opacity` remains only a fallback for old presets.

**Center font size** changes only the label (12–36, whole steps, default22).
**Center decoration size** scales all surrounding stars, diamonds and lateral
lines together about the wheel center (0–1.5, default1; zero hides them).
The two sliders are fully independent: the decoration layout measures the
original 22-point label, so changing text size cannot move or resize decorations.
Their scale controls positions, line lengths/thicknesses and symbol dimensions.
The name backing remains separate. `center_font_size` and
`center_decoration_size` persist with Save settings.
The latest pre-font user preset is preserved in
`Resources/pre-font-size-user-preset.json`; only the two new size fields were added.

October 22 validation passed: incremental native build; 45/45 checks across 100%, 65% and
106.10% sizes using actual scaled canvas geometry, all eight hover sectors,
center dead zone, keyboard wraparound and wheel/settings visibility. Independent
rendered comparisons changed 232,644 pixels (weapon backing), 58,926 (arcs),
55,271 (name) and 15,221 (selection glow). The native color picker opened and
rendered; changing the color through its shared callback changed 12,719 pixels.
All temporary test values were restored without saving. Picker mouse dragging
and Cancel were not separately automated. Native DPI awareness remains verified
on the 125% display. Clean capture:
`Labs/WeaponWheelLab/Saved/Captures/checkpoint-03.png` (1024×949 physical pixels).
Small-size, settings and picker captures are beside it. The review window was
left open then (PID3248). These are handler/render checks, not production gameplay
or controller integration tests.

## Open and change

Run `Labs/WeaponWheelLab/Open.ps1`. Mouse hover or arrow keys select weapons;
Tab toggles the wheel and blur. R opens **Settings**, P hides the review footer,
F12 saves a screenshot. Settings can be saved to `Resources/wheel.json` and
reloaded with F5. That JSON is the persistent, agent-readable tuning state.
The independent darkness controls are **Weapon circle darkness** (`shadow`),
**Connecting arc darkness** (`arc_shadow`), and **Name backdrop darkness**
(`label_shadow`). Always read `Resources/wheel.json` for current user tuning.
At the font-size change, latest tuning included blur3.979, radius332.918,
icon size134.184, overall size0.982, center/circle/connector brightness
0.998/0.881/0.385, revised purple and DAGGER selected. Every existing field was
preserved. `Resources/checkpoint-03-user-preset.json` retains the earlier
pre-brightness preset; do not restore it over later user tuning.

**Overall UI size** scales icons, geometry, text, shadows and hit testing around
the wheel center. Its upper limit keeps the current radius inside the canvas.
**Selection color…** opens Unreal's picker with RGB/HSV and hex controls, live
preview and Cancel restoration. **Selection glow** changes halo intensity
independently of the crisp strokes. Save settings persists all three; moving
controls alone does not overwrite the preset.

Layer ownership and build instructions are in the [lab README](../Labs/WeaponWheelLab/README.md).
Only the weapon atlas was image-generated. The background is the user's original
screenshot. The approved concept remains an unchanged reference, including its
original baked text. Runtime icons, soft shadow quads, orbit geometry, label and
selection are independent, not a single baked wheel image. Weapon shadows use a
16 KB radial alpha texture; the name has a separate 256×128 Gaussian veil. Local
selection glow uses a 256×256 crescent and a 128×128 star spot, generated once.
No scene bloom pass is enabled. The connecting shadow has a separate 1 MB curved
mask which excludes weapon interiors and rebuilds only on radius changes.
The replacement monochrome atlas is filtered at load into an 11-level trilinear
mip chain using alpha-weighted linear-space filtering. Source art stays unchanged
by this runtime sampling. Geometry is cached after invalidation, with no new
per-frame UI tick. The prompt and asset provenance are retained in
`Resources/provenance.json`.

For native changes close only the isolated lab, build its one module with
`Build.ps1`, then reopen. The main editor must remain untouched. The existing
remote Python helper selects its first discovered editor, so do not use it
blindly when more than one editor is running. This lab does not need it.

## Build/storage notes

Shared UnrealEd PCHs are disabled for this one-file module. The initial generated
2.49 GB PCH/object pair was sent to the Recycle Bin; it will not be recreated by
the current configuration. The whole lab, including current binaries and small
build metadata and retained review captures, is approximately 48 MiB.
Builds use the existing dynamic-memory worker scheduler. The latest incremental
compile/link was four actions in 14.14 seconds for the independent text/decoration
sizes; review window4296 reopened. Existing preset fields compared unchanged.
Only the standalone lab was
restarted for these native changes; no main-editor restart was performed.

The user's disk was nearly full during early launches. Zen DDC returned HTTP 507
and could not retain shader results, causing repeated compilation. The user freed
space before resumption (about 23.9 GB then available). Do not diagnose those long
startups as wheel rendering cost. Production GPU performance is not measured yet.

Georgia is read from Windows for this local checkpoint; no font is redistributed.
Select a redistributable typeface before packaging the UI.
