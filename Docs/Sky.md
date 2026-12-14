# Sky, clouds and god rays

The Prophecy sky replaces the engine's default sky look with an RDR2-style one:
* big sunlit cumulus with flat, dark bases and rounded tops, over a deep blue sky;
* crepuscular rays where the sun comes through the clouds, cloud shadows drifting over the land;
* god rays through the canopy;
* aerial haze that gives distance.

It is built for a **fixed sun** (no day/night cycle), and it costs less GPU time than the engine's default clouds.

## What the literature says, and what we kept
* **Clouds are a density field shaped in three steps** (Schneider & Vos 2015; Schneider 2017, *Nubis*, Horizon Zero Dawn):
  1. A low-frequency **weather field** says where clouds are (coverage) and what kind (type).
  2. A **height profile** per type gives flat bases and the cloud's height.
  3. A Perlin-Worley **base shape** is eroded by Worley **detail**: wispy at the base, billowy higher up.

  Ray marching with a *conservative density* lets the tracer skip empty sky in large steps. Nubis ran in about 2 ms on a PS4.
* **Lighting is the engine's** (Hillaire 2016 / 2020, the UE sky atmosphere and volumetric cloud model):
  * dual-lobe phase function, for the silver lining and the back glow;
  * multiple-scattering octaves, which brighten cloud interiors;
  * a cloud shadow map, used for shadows on the ground, crepuscular rays in the atmosphere and occlusion of the sky light;
  * atmosphere LUTs that only rebuild when something changes (a fixed sun never changes them).
* **RDR2** (Bauer 2019) unified sky, clouds and volumetrics. It traced clouds at low resolution and reconstructed them over time, which UE does too (`r.VolumetricRenderTarget.Mode` 0).
* **God rays** have two cheap sources, used together here:
  * **Screen-space light shafts** (Mitchell 2007, GPU Gems 3 ch. 13): a radial blur of the bright sky behind occluders. They only exist while the sun is on screen. This is the directional light's *Light Shaft Bloom / Occlusion*, which the tutorial uses.
  * **Volumetric fog** (Wronski 2014): a froxel grid lit by the shadowed sun. It gives real shafts in 3D, also with the sun off screen, and the cloud shadows show in it as crepuscular rays.

## How it is built
**`AProphecySky`** (C++ actor, `Source/ProphecyAmbient`):
* Place one in a level. It tunes the level's own sun, sky atmosphere, volumetric clouds, height fog and sky light, or creates any that are missing.
* It applies on BeginPlay and, in the editor, whenever a property changes.
* Every setting is a property on the actor (categories *Sky|…*).
* What it sets:

| Component | Settings |
|---|---|
| Directional light (atmosphere sun) | Cloud shadows (extent 35 km, resolution 0.5, ray samples × 0.25), cast shadows on clouds and atmosphere, per-pixel atmosphere transmittance, light shaft bloom (scale 0.3, threshold 0.5, warm tint), light shaft occlusion, volumetric scattering 1.6 |
| Sky atmosphere | Aerosol haze: Mie scattering 0.0048, anisotropy 0.8, height 1.3 km; aerial perspective × 1.25 |
| Volumetric cloud | Layer 1.4 km to 6 km; view samples × 1.5, shadow samples × 0.5, reflection samples × 0.25; per-sample atmosphere transmittance; the Prophecy cloud material |
| Height fog | Density 0.012, falloff 0.12; volumetric fog on, scattering 0.85 (forward, toward the sun), extinction × 1, range 120 m |
| Sky light | Captured once instead of every frame (fixed sun); cloud ambient occlusion over 40 km at resolution 0.25 |
| Old sky domes | Any *SkySphere / SkyDome* mesh is hidden |
| Console variables | Empty-space step 4, reflection samples 40, cloud shadow map ≤ 1024², cloud AO ≤ 512², volumetric fog grid 12 px × 64 slices with history 0.92 |

* The cloud material is only assigned once its shaders have compiled. A volume material that is still compiling falls back to the default *surface* material, and the cloud renderer asserts on that.

**The cloud material** `/Game/Prophecy/Ambient/Sky/M_ProphecyClouds`, instance `MI_ProphecyClouds_RDR`, built by `Exports/Sky/setup_sky.py`:
* One custom node computes the density:
  * the weather field (coverage, type);
  * the height in the cloud: a flat base and a top that depends on the type;
  * the Perlin-Worley base shape;
  * coverage that **shrinks with height**, so only the noise peaks reach the top. This makes rounded domes and cauliflower towers instead of walls. It also narrows slightly at the very bottom, and each cloud has its own base height, so bases are not a row of flat boxes;
  * Worley erosion, inverted with height;
  * thinner bases;
  * a drift along the global wind direction.
* It uses the engine's own cloud noise volume textures (`VT_PerlinWorley_Balanced`, `T_VolumeNoiseErosion32`).
* It outputs a **conservative density** for empty-space skipping.
* Volumetric advanced output: phase g 0.78 / −0.22 (blend 0.28), 2 multiple-scattering octaves, ground contribution.
* The material has the **Used with Volumetric Cloud** usage. Without it, a game build has no cloud shaders and crashes.
* Main parameters:

| Parameter | Default | What it does |
|---|---|---|
| Coverage | 0.38 | Fraction of the sky covered (also the actor's `CloudCoverage`) |
| Extinction | 0.045 | 1/m at full density; higher gives darker, more solid clouds (also the actor's `CloudExtinction`) |
| Rounding | 1.2 | How much the cloud narrows toward its top: 0 gives walls, 1.2 gives domes |
| TopMin / TopMax | 0.28 / 0.95 | Cloud height for the smallest and tallest type, as a fraction of the layer |
| ShapeKm / DetailKm | 6.5 / 3.0 | Size of the base shape and of the erosion detail |
| DetailStrength / Wisp | 0.32 / 4 | Erosion amount, and how fast it turns from wispy (base) to billowy (top) |
| FieldKm | 24 | Size of the weather pattern (cloud groups and gaps) |
| DriftKmps | 0.004 | Drift speed, along `MPC_GlobalWind.WindMean` |
| BaseVar | 0.06 | Per-cloud base height variation, as a fraction of the layer (about 280 m): bases are not one perfect plane |
| BottomPinch / BottomRound | 0.7 / 0.25 | Narrows the very bottom of each cloud, so the base corners round off instead of forming boxes |
| VertScale | 2 | How fast the shape noise changes with height: 1 gives straight sides (blocks), 3 gives lumpy sides |
| EvolveKmps | 0.0006 | Shape evolution: the shape noise rises slowly through the clouds (convection) |
| FieldEvolve | 0.00006 | Weather evolution: clouds form and dissolve over tens of minutes |
| TimeOffset | 0 | Seconds added to the cloud clock (for tests: the same sky N seconds later) |

* **Evolution stays well formed.** The noise only moves through itself: it rises slowly, and the weather field changes slowly. The height profile, rounding and coverage are applied after the noise every frame, so every moment is a valid cumulus sky. The noise tiles, so it never drifts into garbage. It costs nothing extra: the texture reads are the same, only their coordinates move.
* To rebuild the material: run `Exports/Sky/setup_sky.py` in the editor with `Tools/RunUnrealRemote.py`, or headless with `UnrealEditor-Cmd <project> -run=pythonscript -script=<file>`. It recreates both assets from scratch.

## Cloud rays (crepuscular rays)
The volumetric fog does receive the cloud shadow map (checked in the engine source, `VolumetricFog.usf`). But near the ground and with clear air, the shafts it makes from clouds are too faint to read. Two things now draw cloud rays:
* **The atmosphere itself.** From a high viewpoint looking toward the sun, the cloud shadows cast into the sky atmosphere already show as faint beams. This is free.
* **Screen-space cloud rays** (`M_ProphecyCloudRays`, built by `Exports/Sky/setup_rays.py`), a post-process on the actor's own unbound post-process component:
  * Every pixel marches toward the sun's screen position and adds up how bright the **sky** is along the way (Mitchell 2007, with the sky as the source).
  * Gaps and silver linings become rays; cloud bodies and solid objects become the dark gaps between them.
  * It runs at render resolution before the temporal upscaler, with 16 jittered samples per pixel.
  * Each sample's brightness is capped (`CloudRayCap`), so the bare sun disc does not turn into a starburst.
  * **Open-sky gate:** five depth taps around the sun decide whether the sun is seen through open sky. Under a canopy or behind a hill the cloud rays switch off, and the engine's light shafts (on the sun) draw the canopy rays instead. So the two kinds never stack.
  * Cost: **0.35–0.4 ms** with the sun on screen in open sky at 1080p (RTX 4060 laptop); 0.06–0.07 ms otherwise (the gate and off-screen early-out).
  * Settings: `bCloudRays`, `CloudRayIntensity`, `CloudRayLength`, `CloudRayDecay`, `CloudRayThreshold`, `CloudRayRadius`, `CloudRaySamples`, `CloudRayCap`, `CloudRayTint`.
  * The sun's screen position comes from the player camera in game / Play-in-Editor, and from the active perspective viewport in the editor (the viewport must be in real-time mode to update).

## Cost
Measured in `-BirdTest=sky` at 1920 × 1080 on the RTX 4060 laptop GPU, with the same sun for both. The numbers are GPU time of the sky passes from ProfileGPU: clouds, cloud shadow map and AO, atmosphere, height fog, volumetric fog, light shafts and cloud rays.

| Camera | Default UE sky | Prophecy sky | of which clouds (default → Prophecy) |
|---|---|---|---|
| Into the sun | 3.7 ms | 2.9 ms | 2.8 → 0.9 ms |
| Sunlit clouds | 3.7 ms | 2.0 ms | 3.1 → 0.9 ms |
| Overhead | 3.4 ms | 2.4 ms | 2.6 → 0.8 ms |
| Grove (god rays) | 2.3 ms | 2.7 ms | 1.8 → 0.9 ms |

The Prophecy figures include what the default sky does not have:
* cloud shadow map (0.3 ms);
* volumetric fog (0.25–0.3 ms);
* engine light shafts (0.45 ms, only with the sun on screen);
* cloud rays (0.35 ms in open sky with the sun on screen, 0.07 ms otherwise).

Where the time goes:
* The default clouds spend 1.8–3.1 ms tracing, because their material gives no conservative density, so every ray marches the full layer.
* The Prophecy clouds trace in 0.8–0.9 ms. Their conservative density lets the tracer skip empty sky.
* The cloud shadow map plus cloud AO went from 4.0 ms (engine extents of 150 km at full resolution) to 0.3 ms.

### Grain and still-camera flicker on thin cloud (fixed 2026-12-08)
Thin cloud edges, worst beside the sun, showed a dithered, halftone grain that also flickered with the camera still.

How it was found: the user froze a view in the editor (camera 3.3 km up, inside the layer). Each setting was changed alone, with 6 frames captured from that viewport (HighResShot 1x) and scored. Flicker is the per-pixel standard deviation across the frames; grain is the fine-detail energy of single frames. Scripts: `Saved/ClaudeJobs/bakelab/user_sweep.py`, `user_hrs_burst.py`.

What did not help:
* cloud render-target mode 1/2/3, full-res cinematic included;
* the upsampling modes;
* TSR vs TAA vs no AA;
* the history box clamp and disocclusion distance;
* `StepSizeOnZeroConservativeDensity` 1;
* cloud rays off;
* Epic scalability, which the user checked by hand.

The cause: `r.VolumetricCloud.DistanceToSampleMaxCount` (engine default 15 km). A ray only gets its full sample budget once its trace is 15 km long. Short traces, such as a camera in or near the layer or a thin edge, got a fraction of the samples.

The fix is the `CloudFullSampleDistanceKm` knob, default 3:

| Setting | Flicker | Grain | Clouds GPU (user view / ground) |
|---|---|---|---|
| 15 km (engine default) | 1.67 | 1.15 | 0.30 / 0.48–0.58 ms |
| 3 km, view sample scale 1.5 | 0.33 | 0.35 | 0.77 / 0.91 ms |
| 3 km, view sample scale 1.0 | 0.44 | 0.41 | 0.51 / 0.61 ms |
| 6 km, view sample scale 1.0 | 0.91 | 0.71 | — |

GPU times are from the lab game at 854 × 810, Medium.

### Optimisation pass
Each change was measured on its own against the previous build, at the same cameras:

| Change | Gain | Kept |
|---|---|---|
| View samples × 2 → × 1.5 (no visible grain at 1.5) | −0.6 ms | yes |
| Empty-space step 2 → 4 | −0.25 ms | yes |
| Cloud shadow ray samples 0.5 → 0.25, cloud AO resolution 0.5 → 0.25 | −0.15 ms | yes |
| Volumetric fog 96 → 64 depth slices | −0.1 ms | yes |
| Cloud rays 24 → 16 samples | −0.1 ms | yes |
| Early-outs in the density shader (skip detail where the base is empty) | slower: the branches cost more than the reads they skip | no |
| Shorter cloud trace distance (25 km) | none measurable | no |
| Engine light shafts off | −0.45 ms with the sun on screen, but the canopy rays become a flat glare | no |

Things that cost nothing and were left as they are:
* the atmosphere LUTs, which do not rebuild with a fixed sun;
* the sky light, captured once;
* the reconstruction and compose passes (about 0.15 ms together).

## Cloud size and height (2026-12-08)
Reference: fair-weather cumulus is about 1 km wide and wider than tall, with bases at 0.4–2 km (Met Office: 1,200–6,500 ft; UCAR). The old layer, 1.4–6.0 km with 6.5 km noise cells, made a few clouds of about 6.5 km. Those were too big and too high, so sun rays showed only at grazing angles.

How it was measured: a straight-down shot from 12 km, with the cloud pixels segmented and labelled. Cover was 21 % in every variant.

| Variant | Layer | Cells | Clouds in ~20 km | Size holding most of the cloud area |
|---|---|---|---|---|
| Old | 1.4–6.0 km | 6.5 km | 18 | 6.5 km |
| A | 0.8–3.0 km | 2.5 km | 90 | 3.2 km |
| **New default** | **0.8–3.0 km** | **2.0 km** | **92** | **2.6 km** |
| B | 0.8–3.0 km | 1.6 km | 109 | 2.3 km |

New defaults: CloudBottomKm 0.8, CloudHeightKm 2.2, CloudShapeKm 2.0, CloudFieldKm 9, CloudDetailKm 0.85. Scripts: `Saved/ClaudeJobs/bakelab/skylab.py`, poses `top` / `sunside` / `horizon`; the test game runs the copy `/Game/ClaudeLab/mybasic_lab`, so it never locks `mybasic.umap`.

## Knobs (ProphecySky › Sky)
Every knob applies live in the editor. A change runs Apply, which rebuilds the cloud material instance.

**Clouds**
* **CloudBottomKm**: altitude of the cloud bases.
* **CloudHeightKm**: thickness of the layer.
* **CloudCoverage**: fraction of the sky covered.
* **CloudExtinction**: higher gives darker, more solid clouds.

**Clouds › Shape**
* **CloudShapeKm**: the main cloud-size knob.
* **CloudFieldKm**: size of the clusters and the clear gaps between them.
* **CloudDetailKm** and **CloudDetailStrength**: scale and depth of the erosion.
* **CloudWisp**: the height at which wispy bases turn billowy.
* **CloudTopMin** / **CloudTopMax**: tops of the flat and tall cloud types, as a fraction of CloudHeightKm.
* **CloudBaseVariation**: spread of base altitudes between clouds.
* **CloudBaseSharpness** and **CloudBaseDensity**: flat, dark bases versus soft bases.
* **CloudRounding** and **CloudRoundExp**: the dome shape.
* **CloudBottomPinch** and **CloudBottomRound**: rounded base corners.
* **CloudVerticalScale**: lumpiness of the towers.
* **CloudSwirl**: swirl of the detail.
* **CloudAlbedo**: colour of the clouds' scattered light.

**Clouds › Motion**
* **bFreezeClouds**: stops all motion.
* **CloudDriftKmps**: drift along the wind.
* **CloudEvolveKmps**: boiling.
* **CloudFieldEvolve**: clouds forming and dissolving.
* **CloudDetailRise**: rise of the detail. It used to be hard-coded at 0.002.
* **CloudTimeOffset**: another arrangement of the same clouds.

**Clouds › Lighting**
* **CloudPhaseForward**, **CloudPhaseBack** and **CloudPhaseBlend**: the silver lining and the back glow.
* **CloudMultiScatter**, **CloudMultiScatterOcclusion** and **CloudMultiScatterEccentricity**: brightness and softness inside the clouds.

**Clouds › Cost**
* **CloudFullSampleDistanceKm**: the grain and flicker fix described above.
* **CloudViewSampleScale**, **CloudShadowSampleScale** and **CloudReflectionSampleScale**.
* The cloud shadow and occlusion extents and resolutions.

## Use in a level
1. Place a **Prophecy Sky** actor. The level's existing sun / atmosphere / clouds / fog / sky light are tuned in place.
2. Exposure: the comparison shots use the same exposure for both skies. If a dense grove looking at the sun washes out, lower the auto exposure bias in that area's post-process volume.
3. Where you want stronger forest god rays, raise the fog in that area rather than everywhere. A *Local Fog Volume* in the grove, or a higher `FogDensity`, both feed the volumetric fog.
4. Optional, if you move the sun: re-capture the sky light (`SkyLightRecaptureSeconds`, or call `Apply`).

## Test
`-BirdTest=sky` (on `/Engine/Maps/Entry`, so mybasic is not loaded) builds a stage:
* the engine's default sky, as in mybasic;
* a meadow of the forest's grass, a hornbeam grove and tree clumps out to 7 km.

It shoots six cameras with the default sky (`old_*`), then with the Prophecy sky (`new_*`):
* sun: looking into the light;
* away: sunlit clouds;
* side: horizon panorama;
* up: clouds overhead;
* forest: inside the grove, toward the sun;
* high: 120 m up.

It logs `BIRDPERF` and ProfileGPU per camera. `-SkyParams=<file>` changes any setting or adds variant shots without a rebuild (syntax in `BirdTestDirector_Sky.cpp`).

## Later (5.8 / 5.9)
Nothing here depends on a new engine feature. When moving to a new version:
* check its release notes for volumetric cloud, sky atmosphere and volumetric fog changes, especially any way to update the cloud shadow map less often with a fixed sun;
* re-run `-BirdTest=sky` to compare.

## References
* Schneider, A. & Vos, N. 2015. *The Real-time Volumetric Cloudscapes of Horizon Zero Dawn.* SIGGRAPH Advances in Real-Time Rendering.
* Schneider, A. 2017. *Nubis: Authoring Real-Time Volumetric Cloudscapes with the Decima Engine.* SIGGRAPH Advances.
* Schneider, A. 2022–2023. *Nubis, Evolved* / *Nubis³: Methods (and madness) to model and render immersive real-time voxel-based clouds.* SIGGRAPH Advances.
* Hillaire, S. 2016. *Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite.* SIGGRAPH Physically Based Shading course.
* Hillaire, S. 2020. *A Scalable and Production Ready Sky and Atmosphere Rendering Technique.* Computer Graphics Forum (EGSR).
* Bauer, F. 2019. *Creating the Atmospheric World of Red Dead Redemption 2: A Complete and Integrated Solution.* SIGGRAPH Advances.
* Mitchell, K. 2007. *Volumetric Light Scattering as a Post-Process.* GPU Gems 3, chapter 13.
* Wronski, B. 2014. *Volumetric Fog: Unified compute shader based solution to atmospheric scattering.* SIGGRAPH Advances.
