# Weapon wheel, "lens" direction — Unreal handoff

Written November 27, 2026; updated the same day after the user approved the look
("I'm happy with this"). All UI text, labels and conversation stay **English**.

## What this is

A browser prototype of the in-game weapon wheel, built over two sessions with the
user and iterated until they were happy with it. It follows a Far Cry 3 reference
(`screens/reference_farcry3.png`): a dark swirling lens over the world, a clear hole
in the middle, the selection shown as a pale arc on the inner circle. It is a **new
visual direction** for the wheel. The earlier constellation wheel (Checkpoint 03 in
`Labs/WeaponWheelLab`, see `Docs/WeaponWheelUI.md`) is the previous direction.

Nothing in the Unreal project was changed. This folder only adds files.

**The approved look** (`settings.json`, `screens/user_1280x720.png`): a small wheel (size 0.47)
in the lower-left corner (centre at 15 % across, 84 % down); a near-white ring (#EDEDED at full
darkness) with a faint pale-yellow haze (#F0FFB8) and an almost perfectly round outer edge
(roundness 0.94); a thin pale-gold arc (#FFF3B8, 3.5 wide, 65°); unselected weapons at 58 %
brightness, hover zoom 108 %, a slight 6 % world dim while open; swirl, dead zone, open speed and
count position at their defaults. The defaults below describe the dark starting look; where they
differ, **settings.json wins**.

| Path | What it is |
| --- | --- |
| `prototype/index.html` | The working prototype. Open it in Chrome or Edge; it runs offline. The **Tune wheel** panel (top right) shows every setting. To see the approved look, paste `settings.json`'s values into the panel (or into the page's `localStorage` key `prophecy-wheel`). |
| `settings.json` | **The user's approved settings.** Build to these values; the defaults in the tables below are only the starting point. |
| `screens/user_1280x720.png`, `user_819x735.png` | The approved look, full screen, at 1280×720 and at the 819×735 view it was tuned in. |
| `screens/*_wheel_closeup.png` | The approved wheel up close (bomb hovered). |
| `screens/user_tune_panel.png` | The panel with every control in its current order. |
| `screens/reference_farcry3.png` | The original reference. `screens/default_look/` holds captures of the starting (dark) look. |
| `tex/` | The ring baked **with the approved settings** (see below). |
| `tex_default/` | The same textures baked with the default (dark) settings, for comparison. |
| `tex/reference_gain_map.json` | The measured darkening map the ring is built from, for rebaking. |
| `icons/T_WeaponIcon_*.png` | Full-colour weapon renders, transparent. |
| `tools/render_icon.py` | Blender (bpy 5.3) script that rendered the icons from the real assets. |
| `tools/refmap.py` | Script that measured the reference's asymmetry into the gain map. |

Textures in `tex/` (approved settings: ring #EDEDED, haze #F0FFB8, darkness 1, roundness 0.94, arc 3.5 × 65°):

| File | Size | Use |
| --- | --- | --- |
| `T_WheelRing_Overlay.png` | 1024², RGBA straight alpha | The ring, ready to draw. Hole already cut. |
| `T_WheelRing_Shape.png` | 1024², RGB | **R = opacity, G = haze share.** Recolour live: colour = lerp(ringCol, hazeCol, G), alpha = R. Use this rather than the Overlay so the colours stay settings. Import as linear (no sRGB). |
| `T_WheelRing_SwirlMask.png` | 1024², alpha | Where the swirled world shows. |
| `T_WheelRing_Lines.png` | 2048², RGBA | Inner circle + rim arcs, white. |
| `T_WheelArc.png` | 2048², RGBA | Selection arc pointing up, white with its opacity ramp; tint with `arcCol`. |

All `tex/` images share one frame: the square covers **2.6 × the rim radius** (1.3 Ro
each side of the centre). So at rim radius Ro the textures are drawn 2.6 Ro wide.

## Where to build it

Follow the existing lab rules (`Labs/WeaponWheelLab/README.md`, `Docs/WeaponWheelUI.md`):

1. Build it as **Checkpoint 04 in the isolated `Labs/WeaponWheelLab`** (UE 5.7, native
   Slate, `SWeaponWheel`), not in the main project. Keep Checkpoint 03's code; add the
   lens wheel beside it behind a setting (for example `"style": "lens"` in
   `Resources/wheel.json`) so the user can compare.
2. Build with `Build.ps1`, open with `Open.ps1`, capture with `Open.ps1 -Capture`.
   No Live Coding, no main-editor restart, no main-project changes.
3. Persist all new settings in `Resources/wheel.json` (Save settings / F5), as the
   lab already does. **Every new control goes at the bottom of the panel, just above
   Save** (the user's standing rule, restated on November 27: they don't want to hunt
   for new options). Don't reorder existing controls.
4. Load `settings.json` into the lab's `wheel.json` as the starting preset. Compare the
   capture against `screens/user_1280x720.png` (and the close-up) and stop for the
   user's rating before any gameplay hookup.

## Layout (all sizes scale with the wheel)

`Ro` = rim radius. `U = Ro / 216` (the reference's rim is 216 px at 720p, so every
pixel number below is "reference pixels" and gets multiplied by U).

- `Ro = min(viewportW × 0.36, viewportH × 0.30) × size`; size range 0.18–1.8.
- Wheel centre = `(cx × viewportW, cy × viewportH)`; cx, cy are 0–1 and default 0.5.
  The centre is kept on screen.
- Inner circle radius `Ri = 0.458 Ro`.
- Eight slots, clockwise from the top, 45° apart, centred at `0.765 Ro`.
- `nudge` (approved **3°**): the four diagonal slots (1, 3, 5, 7) move that many degrees toward the side slot next to them
  (slots 1 and 5 by +nudge, 3 and 7 by −nudge), because the long spear icons at the sides leave a wider visible gap.
  The selection arc centres on the nudged angle; which slot the aim picks (section on aim) is unchanged.
  The two side slots (90° and 270°) with a long weapon are pushed out to
  `max(0.765 Ro, Ri + (6 + longWidth / 2) U)` so they clear the inner circle.
- Icon sizes: sword width 140 U, spear width 150 U, bomb height 42 U, oil bottle height 52 U.
  Long weapons lie horizontal, point to the right.
- Count: font about 15.5 U, regular weight, white at 92 % (82 % when zero). **Every
  count is placed the same way**, off its own icon's bottom-right corner: the number's
  bottom-left corner sits `cntX` U to the right and `cntY` U below that corner
  (defaults 8 and 3; negative moves left / up). The user asked for this to be uniform
  and adjustable; there is no left/right flip any more. It scales with the hover zoom.
- Lock: white padlock 22 U wide, centred on the icon, soft dark shadow.
- **No text in the centre.** The user removed it.
- The R panel sits **top right** and folds away on any click outside it.

Slots (mockup data; 5–8 are duplicates shown locked or empty):

| # | Weapon | Count | State |
| --- | --- | --- | --- |
| 1 (top) | Sword | — | normal |
| 2 | Bomb | 3 | normal |
| 3 | Spear | — | normal |
| 4 | Oil bottle | 2 | normal |
| 5 (bottom) | Sword | — | locked |
| 6 | Bomb | 0 | empty |
| 7 | Spear | — | locked |
| 8 | Oil bottle | 0 | empty |

## Layers, back to front

### 1. World swirl (inside the swirl mask)
The world behind the wheel, spun and zoomed around a point slightly off centre,
then softly blurred. Prototype recipe, with `blur` the "Lens swirl and blur" value (default 16):

- Pivot: wheel centre offset by (−1.6 %, +1.2 %) of the 2.6 Ro square.
- Average 20 copies of the world, copy t ∈ [−1, 1]: rotate by `t × blur × 0.56°`,
  scale by `1 + t × blur × 0.0019`.
- Then a Gaussian blur of `blur × 0.03 × U` px.
- Multiply its alpha by `T_WheelRing_SwirlMask`. The hole (r < 0.458 Ro) is always
  cut out exactly: the world is untouched there.

In the lab the world is the static `forest.png`, so compute the swirl on the CPU once
per size or position change and cache it as a texture. Never per frame.

In the real game the world moves, and Slate cannot rotate the scene behind it. Two options:
- **Simple:** `SBackgroundBlur` clipped to the ring (the lab already uses it), plus
  the overlay. You lose the swirl streaks but keep the look.
- **Faithful:** a post-process material, enabled only while the wheel is open, that
  does the rotate-and-average above on `SceneTexture:PostProcessInput0`, with the wheel
  centre, Ro and blur in a Material Parameter Collection the widget writes. About 12–20
  taps is enough at game resolution.

### 2. The ring — `T_WheelRing_Shape` (or `T_WheelRing_Overlay`)
Not a symmetric gradient. It was measured from the reference: blackest across the
top and upper left, half as dark lower right, a pale glow round the hole that is
strongest low and to the left, an outer edge that dissolves at a different radius
all the way round. Draw it over the swirl. Darkness and roundness are baked into
`tex/` at the approved values (darkness 1, roundness 0.94). For live sliders, rebuild the
shape from `reference_gain_map.json` with the formulas below (the prototype does this
on the CPU in about 0.1 s whenever darkness or roundness changes; colours are free):

- The map gives `G(r, θ)` (rows: r = 0.46 → 1.30 Ro in steps of 0.02; 36 columns,
  10° each, clockwise from the top). Below 1 darkens, above 1 lightens.
- `core = smoothstep(0.68, 0.75, r) × (1 − smoothstep(0.90, 0.95, r))`
- `body = 1 − smoothstep(0.92, 1.07, r)`, `kd = 1 − min(1, 0.56 × dark) × body`
- `G' = min(G, 1.35 − 0.79 × core) × kd`
- Dark layer alpha `1 − G'` in the **Ring colour** (`ringCol`, default #030605) where G' < 1; fog alpha
  `min(0.3, (G − 1) × 0.28)` in the **Rim haze colour** (`hazeCol`, default #CEDECC) where G > 1.
- **Recolouring technique:** composite those two layers once into total opacity
  `A = fog + dark × (1 − fog)` and haze share `k = fog / A`. That is exactly `T_WheelRing_Shape`
  (R = A, G = k). The colour is then `lerp(ringCol, hazeCol, k)` with alpha A: a two-line
  material, so both colour pickers are instant and never need a rebake.

**Outer edge roundness** (`round`, 0–1, default 0) evens out the outer edge only. With
`e = round × smoothstep(0.74, 0.86, r)`: G is lerped towards the ring's average over all angles
at that radius (`G = lerp(G(r, θ), mean_θ G(r), e)`), the small radial wander and the haze wisps are
scaled by `1 − e`, the swirl mask's uneven start/end radii are scaled by `1 − round`, and the broken
rim lines are pulled onto radius 1.0 by `round`. At 1 the ring's outer edge is a perfect circle
(measured: half-opacity radius 0.96–0.97 Ro at every angle); the inner glow stays uneven.
`tex/` is baked at 0.94 (approved), `tex_default/` at 0.

### 3. Lines — `T_WheelRing_Lines`
- Inner circle: 1 px white, opacity varying 0.44–0.58 round the ring (it is deliberately faint).
- Broken rim: separate thin arcs at slightly different radii that fade in and out
  along their length. Strongest along the bottom, another a little further out top left,
  **nothing on the right**. The user explicitly asked for this to be uneven and subtle.

### 4. Selection arc
Hugs the inside of the inner circle, centred on the hovered slot's angle, **snaps**
to the slot (it does not follow the mouse smoothly). Shape, built pointing up:

- Outer edge on radius `Ri − 0.9 U`, from −len/2 to +len/2 degrees.
- Thickness at angle a: `T × min(1, (a − a0) / F, (a1 − a) / F)^0.75`, with
  `T = arcW × U`, `F = 0.37 × len`. So it is thickest in the middle and **fades to zero at
  both ends** (the user asked for this; no hard end).
- Opacity across it: 0.35 at both ends, 0.86 in the middle. Colour from settings.
- Soft glow: 3 px drop shadow in the same colour at 45 % opacity.
- Defaults: width 11, length 70°, colour #7FB4DA. All three are user settings.
- Hidden when nothing is hovered (pointer inside the dead zone).

In Slate either tessellate it as a triangle strip (the lab already draws tapered
ribbons), or draw `T_WheelArc` (baked at the approved 3.5 × 65°) rotated and tinted. The strip is better because
width and length are live settings.

### 5. Weapons
- Unselected: brightness × `idle` (default 0.5) with a soft dark drop shadow (0, 2 px, 3 px blur, 75 %),
  and the whole slot (icon, count, padlock) at opacity `idleOp` (default 1). The hovered weapon is always fully opaque.
- Hovered: brightness × 1.15, warm glow (9 px, rgba 255,244,220 at 45 %), scaled by
  `zoom` (default 1.15) **about the icon's own centre**. The icon must not move.
  (A bug once made icons jump instead of zooming; keep scale and placement independent.)
- Locked: icon at 55 % opacity, grey (saturation × 0.1) and brightness × 0.5, padlock on top.
- Empty (count 0): saturation × 0.3, brightness × 0.55; when hovered × 0.5 / × 0.75.
- Clicking a locked or empty weapon shakes that slot (0.3 s: −5, +4, −2 px horizontally).
  No message.
- Transitions: 110 ms ease-out on scale and filters.

### 6. Open / close animation
Opacity 0 → 1 and scale 0.9 → 1 over `dur` ms (default 140), cubic-bezier(0.2, 0.9, 0.3, 1.12).
Optional world dim while open (`dim`, default 0).

## Behaviour

- **Aim:** hovered slot = `round(atan2(dx, −dy) / 45°) mod 8` from the wheel centre.
  Nothing is hovered inside the dead zone (`dz × Ro`, default 0.22). Direction works from
  anywhere on screen, not only over the wheel.
- **Left click on a weapon:** equips it. **The wheel stays open.** Left click never
  closes the wheel (user's request). Clicking the hole does nothing. When the wheel is
  closed, a left click opens it.
- **Q, Tab, right mouse:** open; in "hold" mode releasing them equips the hovered
  weapon and closes; in "toggle" mode pressing again does that. Esc closes without
  equipping. Keys 1–8 equip a slot directly (and close if open). F uses the equipped
  throwable (decrements its count).
- **Move and resize (prototype review feature):** drag inside the wheel to move it;
  drag the rim band (0.90–1.14 Ro) or scroll to resize, around the centre; a press that
  doesn't move more than 6 px is a normal click. R puts it back in the middle at full
  size. Position and size are saved. The user wants to try a small wheel in a corner.
- Nothing else is on screen: no hint text and no equipped-weapon box (the user removed
  them). Only the R panel remains.
- R panel buttons, in this order at the bottom: **Save** (stores a snapshot of every
  setting) beside **Reset to save** (restores that snapshot; disabled until something is
  saved), with a small "Saved <date>" line under them; then Put the wheel back in the
  middle; then Reset to defaults. Live tuning persists on its own as before. In the lab,
  Save maps to the existing Save settings → `wheel.json`, and Reset to save is the F5 reload.

For gameplay (after the visual rating, not now): the cursor is hidden in play, so feed a
virtual pointer from mouse delta clamped to Ro, and the right stick direction for gamepad
(stick magnitude below the dead zone = no selection). Add Enhanced Input actions next to
`Content/Input/IMC_Sandbox` rather than editing existing ones.

## Settings (`wheel.json` keys), in panel order

Rows are in the exact order of the R panel, top to bottom. Keep this order; new controls go at
the bottom, above Save.

| Key | Panel label | Range | Default | **Approved** |
| --- | --- | --- | --- | --- |
| `size` | Wheel size | 0.18–1.8 | 1 | **0.472** |
| `blur` | Lens swirl and blur | 0–30 (shown as % of 16) | 16 | 16 |
| `dark` | Ring darkness | 0–1 | 0.86 | **1** |
| `ringCol` | Ring colour (picker) | hex | #030605 | **#EDEDED** |
| `hazeCol` | Rim haze colour (picker) | hex | #CEDECC | **#F0FFB8** |
| `dim` | World dim while open | 0–0.8 | 0 | **0.06** |
| `idle` | Unselected weapon brightness | 0.1–1 | 0.5 | **0.58** |
| `zoom` | Hovered weapon zoom | 1–1.6 | 1.15 | **1.08** |
| `cntX` | Count position, sideways | −60–40 | 8 | 8 |
| `cntY` | Count position, up and down | −60–40 | 3 | 3 |
| `arcW` | Arc thickness | 2–30 | 11 | **3.5** |
| `arcLen` | Arc length (degrees) | 20–180 | 70 | **65** |
| `arcCol` | Arc colour (picker) | hex | #7FB4DA | **#FFF3B8** |
| `dz` | Dead zone | 0.05–0.45 | 0.22 | 0.22 |
| `dur` | Open speed (ms) | 40–400 | 140 | 140 |
| `mode` | Q, Tab, right mouse: hold / toggle | — | hold | hold |
| `round` | Outer edge roundness | 0–1 | 0 | **0.94** |
| `idleOp` | Unselected weapon opacity | 0–1 | 1 | **0.33** |
| `nudge` | Nudge diagonal items toward the sides (degrees) | 0–20 | 0 | **3** |
| `cx`, `cy` | (drag the wheel; not in the panel) | 0–1 | 0.5, 0.5 | **0.154, 0.837** |

Then the buttons: Save | Reset to save, the "Saved <date>" line, Put the wheel back in the
middle (R), Reset to defaults.

Use Unreal's native colour picker for `arcCol`, as the lab does for its selection colour.

## Icons

Rendered in Blender from the real assets (`tools/render_icon.py`): spear =
`Exports/ImperialSpear/SM_ImperialSpear.glb`; bomb = `Fab/CC0_-_Bomb` mesh and textures
(iron lightened, it was pure black on the dark ring); oil bottle = the
`Tools/Oil/BottleSource.py` mesh with the `BottleMaterials.py` values.
**The sword is a stand-in** modelled from the `Sword_GL01` thumbnail: its source
(`Downloads\roman-sword-gladius`) was outside the folder Claude could read. Re-render
it from the real FBX before shipping.

## Known gaps

- The ring's measured pattern includes a little of the reference's own scene (one
  screenshot can't fully separate overlay from scene); the lower-right edge was hidden by
  the player's gun there and is interpolated.
- Your scene is much brighter than the reference's jungle; the ring body gets extra even
  darkening for that (`kd` above). Check it over darker levels too.
- Font: the prototype uses Barlow Semi Condensed (SIL Open Font License, redistributable)
  for the counts.
- No production GPU cost measured. The swirl must stay cached in the lab and be
  open-only in game.
