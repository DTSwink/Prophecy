# Pee

A fun, no-nudity feature for male characters. The man brings his hand to his fly and a clear yellow stream arcs out
from the right spot. The stream breaks into drops, splashes where it lands, and leaves a temporary wet stain that
dries from its edges.

It is built on the same principle as the oil bottles (Docs/OilStains.md):
* ballistic drops that trace their own path through the Jolt world;
* body-local stains drawn by decals per wet area, which hold, then fade away.

Source: `Source/GameAnimationSample3/{Public/ProphecyPee.h, Private/ProphecyPee*.{h,cpp}}`.
Assets: `/Game/Prophecy/Pee`.

## Use
* Every Prophecy agent gets a **Prophecy Pee** component at runtime.
  * The possessed player toggles peeing with **P**.
  * `Prophecy.Pee.AutoAttach 0` turns the automatic component off.
  * Add the component to a Blueprint to tune it per character. A Blueprint's own component is kept.
* Blueprint nodes (category *Prophecy | Pee*): **Start Peeing**, **Stop Peeing**, **Toggle Peeing**, **Is Peeing**,
  **Can Pee**, **Is Male**, **Get Pee Phase**, **Get Flow**, and **Get Pee Component** on any actor.
* Only men can pee. **Body** = Auto (the default) treats a character as male unless one of its skeletal meshes has
  *girl*, *female*, *woman*, *women* or *Quinn* in its asset path. Set **Body** to Male or Female to decide explicitly.
* Nothing runs while nobody pees:
  * the component ticks only while active;
  * the stain subsystem ticks only while a stain exists.

## What happens
1. **Reach (0 to 0.9 s).** An authored NN animation layer (`A_Pee_Start`) brings the hands to the fly along a forward
   arc, fumbles briefly and settles:
   * right hand holding, left hand on the waistband;
   * head tilted down, upper body leaning back slightly.

   It blends from `spine_03` down (upper spine, neck, head, both arms). The pelvis and legs stay with the NN, so the
   character can still be steered.
2. **Flow.** `A_Pee_Hold` loops (4 s: a small hand sway, a glance aside, breathing).
   * The stream starts weak and low and strengthens over 0.4 s.
   * It then flows for **Duration** (7 s, randomised ±20 %), with small pulses in flow and aim.
3. **Finish.** The flow decays and three weaker spurts land closer and closer. A few drops then dribble straight down.
4. **Shake and zip.** `A_Pee_End` plays three shakes and the hands pull up along the fly. The layer then blends back
   to the NN.

Pressing the key again (or **Stop Peeing**) ends the flow early; it still tails off and shakes. If another action
takes the upper body (attack, defense, reset), the stream is cut short and there is no shake.

## Armed characters
While the right hand holds a sword (`Get Held Sword`), the left-hand set (`A_Pee_Start_L`, `A_Pee_Hold_L`,
`A_Pee_End_L`) is used.
* Only the left arm is layered (`clavicle_l` down), and the left hand holds.
* The sword arm, spine and head stay with the NN, on guard.
* The held sword is tagged `ProphecyPeeSelf` too, so it never catches the stream.

## The stream
* **Emission.**
  * One drop is emitted per authored tick (60/s) at the exit. The exit is a fixed point in the pelvis bone frame
    (**Origin Offset**), between the fingers, aimed by **Direction** in the same frame.
  * The stream therefore follows hip sway and turns, and inherits the body's velocity.
  * **Exit Speed** 245 cm/s, **Aim Pitch**, **Aim Wander** 3.5°, **Stream Radius** 0.34 cm, **Flow Ml Per Second** 22.
* **Flight.**
  * Every drop flies ballistically and traces its own path each tick with a Jolt ray, as the oil bottle's droplets do.
  * The peeing agent is tagged `ProphecyPeeSelf` while active, so the rays ignore his own body.
  * Without a Jolt world the rays fall back to UE line traces.
* **Break-up.** The rope stays coherent for **Coherent Seconds** (0.46 s; less when the flow is weak), so at full flow the rope reaches the
  ground nearly unbroken, while the weak start and the end spurts arrive as drops.. It then pinches
  into drops that drift apart slightly, as a real stream does.
* **Rendering.** One procedural mesh with fixed topology and two sections, both using `MI_PeeLiquid` (master
  `M_PeeLiquid`):
  * the coherent rope: a 6-sided tube through the drops with Catmull-Rom smoothing, thinning as it falls faster, a
    slight swell before the break and a rounded neck where it breaks;
  * the drops: small stretched octahedra (the broken stream, the dribble and the splash).
* **`M_PeeLiquid`.** Translucent and forward-shaded (sharp highlights), clear yellow, with Fresnel edges.
  * World-position offset keeps every part at least `MinPixelRadius` (1.25 px) wide and fades it by the coverage it
    would have had, so the stream never flickers or vanishes at distance.
  * Tuning on the instance: `LiquidColor`, `BodyOpacity` 0.74, `EdgeOpacity` 0.40, `Glow`.
* **Splash.** Each landing throws 0 to 3 tiny drops up and outward, mostly along the stream's direction. About half
  of them leave a small damp speckle where they fall back.

## The stain
The stain follows the same principle as the oil coverage (`ProphecyOilCoverage`):
* stains are stored in the receiver's local frame, so they follow moving bodies;
* each wet area has its own mask and decals, held wet and then faded;
* nothing ticks when no stain is left.

It is a separate, softer implementation (`UProphecyPeeStainSubsystem`), because a soak needs gradients that the oil's
binary union mask cannot hold.

**Groups and mask.**
* There is one **group** per receiver plane: a 1.6 m square with a 512² BGRA mask (3.1 mm texels).
* At most 12 groups exist per world; the oldest goes first.
* Mask channels: **R** damp soak, **G** standing puddle, **B** foam.

**Spots.**
* Each landing adds its volume to the nearest spot.
* The spot's radius grows like a soak: `Spread × (3 + 2·√ml)` cm (about 28 cm for a full 7 s).
* A puddle about half that radius appears after 4 ml.
* Every landing also wets its exact impact point (a trail when the aim wanders) and adds a little foam that pops
  within about 2 s.
* Each stamp is an irregular soft disc, max-blended. Only the changed rectangle of the mask is uploaded (every 3 ticks).

**Two DBuffer decals per group, both translucent.**
* `MI_PeeWetTint2` (`M_PeeWetTint2`, colour only):
  * the damp soak darkens the ground (`DampColor` near-black, `DampDarken` 0.55);
  * the puddle lays a dark amber over it (`PuddleColor`, `PuddleOpacity` 0.5);
  * while drying, a faint darker ring forms (`RimColor`, `RimDarken`);
  * opacity is the wet coverage, so the ground outside the stain is untouched.
* `MI_PeeWetGloss` (`M_PeeWetGloss`, roughness and specular only):
  * the damp soak is slightly glossy (`DampGloss` 0.35, `DampRoughness` 0.42), so it does not turn milky at
    grazing angles;
  * the puddle is nearly mirror-smooth (`PuddleRoughness` 0.03);
  * foam makes matte specks.
* Both decals use a 9-tap blur to hide texels, and world-space noise to break the soak edge.

**Timing.**
* The stain stays fully wet for **Stain Hold Seconds** (20 s) after the last drop landed in it.
* It then dries over **Stain Dry Seconds** (40 s):
  1. the puddle soaks in first;
  2. the damp patch then recedes from its edges until nothing is left.
* **Stain Spread** scales every stain.

> Do not use **Modulate** for these decals. A DBuffer decal applies Modulate as a plain colour replace: in v6, its
> "neutral" 1.0 painted the whole 1.6 m box white. A darkening multiply by k is exact as black at opacity 1-k,
> which is what `M_PeeWetTint2` does.

## Testing
`-PeeTest=main -PeeTestOut=<dir> [-PeeParams=<file>]` on a `-game` run of `/Game/testNN` spawns
`AProphecyPeeTestDirector`. It does the following:
1. Waits for shaders.
2. Picks the stillest male agent and applies `Property=Value` lines from the params file to his component.
3. Records frames from a side view, a low view and a front three-quarter view.
4. Logs `PEEPERF` each second.
5. Writes stain stills (wet, grazing, 25/50/75 % dried, gone) and then quits.

Measured (testNN, 3 agents):
* Component tick: 0.19 to 0.23 ms while flowing, about 22 rays per tick, nothing when idle.
* Stain raster: about 2.6 ms per second of peeing in total.
* Mask uploads: about 0.5 MB/s.

## Limits
* Female detection is by mesh path only (or the explicit **Body** setting).
* Stains need a surface hit. Drops that fall out of the world are simply dropped.
* Stains do not wrap around edges; each receiver plane gets its own group.
* The first stain on a fresh run can show the default decal material for a moment while its shader compiles.
* Unused earlier iterations remain in `/Game/Prophecy/Pee`: `M_PeeStream`, `M_PeeStain`, `M_PeeWetStain`,
  `MI_PeeWetStain`, `M_PeeWetTint`, `MI_PeeWetTint`. Nothing references them. They can go to the Recycle Bin after a
  check in the editor.
