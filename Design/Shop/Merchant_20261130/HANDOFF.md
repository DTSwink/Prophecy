# Merchant shop screen: handoff (approved Nov 30, 2026)

The shop screen, rebuilt from the art reference `screens/reference.png`, with the item shown as a 3D object the player can turn.
The approved look is the web prototype at https://claude.ai/artifact/MKectKYgmyqDVM9bDBPZB5. A copy is in `prototype/`; its defaults are the approved settings.

**Goal in Unreal:** match `screens/build_with_your_settings_1269x952.png` exactly, apart from the 3D object's shading, which will differ between renderers.

Everything is in place for that:
- the board, wall, selection plaque and coin textures;
- the font;
- eight meshes with Unreal-ready textures;
- every position and size, and every behaviour.

Follow the project's existing UI conventions (see the weapon wheel handoff in `Design/WeaponWheel/Lens_20261127/HANDOFF.md` for how the wheel was set up).

---

## 1. Folder

| Path | What |
|---|---|
| `ui/T_Shop_Board.png` | The whole board (2538×1904, RGBA): frame, crests, list panel with its rules, showcase border, bottom bar with buttons and price plaque. The text, coins and selection plaque have been removed (they are live), and the showcase window is cut out (alpha 0). |
| `ui/T_Shop_ShowcaseWall.png` | The sunlit wall behind the 3D object (1632×1508). The box and cloth from the reference were removed. |
| `ui/T_Shop_SelectPlaque.png` | The gold plaque behind the selected row (692×160, RGBA). |
| `ui/T_Shop_CoinSmall.png` | The coin stack beside the gold balance (104×100, RGBA, cut out). |
| `ui/T_Shop_CoinLarge.png` | The coin stack in the price plaque (100×100, RGBA). Its square edge is feathered parchment, so it must sit on the price plaque. |
| `ui/T_Shop_PrototypeBackdrop.jpg` | Prototype only: a blurred market behind the board. In game the live world sits behind it. |
| `font/CrimsonText-SemiBold.ttf` | The UI font (SIL Open Font License, `font/OFL.txt`). Latin subset: Basic Latin, Latin-1, common punctuation (’ − are included). |
| `models/<Item>/SM_<Item>.fbx` | Each item, in metres, Z up, origin at the bottom centre, front facing Blender −Y. |
| `models/<Item>/T_<Item>_BC.png` | Base colour (sRGB). |
| `models/<Item>/T_<Item>_ORM.png` | R = ambient occlusion, G = roughness, B = metallic (linear, turn sRGB off). |
| `models/<Item>/T_<Item>_N.png` | Normal map, already DirectX / Unreal green (do not flip again). |
| `prototype/` | The approved web page. To open it, run `python -m http.server` in that folder and browse to `localhost:8000` (it fetches its models, so it won't work from file://). Its Tune panel has "Show the reference on top" to compare with the reference. |
| `screens/` | `reference.png` (the art reference), `build_with_your_settings_1269x952.png` (the target), `reference_vs_build.png`, `items_textured_and_clay.png` (all eight items, textured and untextured), `build_tune_panel.png`. |
| `settings.json` | The approved settings and every layout number below, machine-readable. |
| `tools/` | Scripts that made all of this, see section 9. |

All textures are 2× the layout. One layout pixel equals two texture pixels.

---

## 2. Canvas and layers

The board is laid out on a **1269 × 952** canvas (the reference's size), scaled uniformly to fit the screen (`min(screenW/1269, screenH/952)`), centred. Every number below is in canvas pixels, origin top-left.

Layers, bottom to top:

| # | Layer | Rect (x, y, w, h) | Notes |
|---|---|---|---|
| 1 | Live world | full screen | In game, the world blurred and slightly darkened. The prototype uses `T_Shop_PrototypeBackdrop.jpg` here. |
| 2 | `T_Shop_ShowcaseWall` | 400, 103, 816, 754 | Under the showcase window. |
| 3 | 3D object | see section 5 | Rendered with transparency over the wall. |
| 4 | `T_Shop_Board` | 0, 0, 1269, 952 | Covers everything outside the showcase window, so it also clips the 3D view (including its bottom, where the bar sits). |
| 5 | `T_Shop_SelectPlaque` | x 56, w 346, h 80, y see section 3 | |
| 6 | List text, gold balance, small coin, amount, price, large coin | see section 3 | |
| 7 | Invisible buttons | see section 4 | Rows, ▼, ▲, price plaque. |

The showcase window cut into the board: rounded rect from (408.8, 111.3) to (1207.2, 848.0), corner radius 24.5. The bottom bar is not cut out.

---

## 3. Text

All text uses **Crimson Text SemiBold**, colour **#47200B**, line height 1.0.

Positions are given as the left edge and the **baseline**.
- **Unreal font size** = px × 0.75, because UMG sizes are points at 96 DPI.
- **Unreal letter spacing** is in 1/1000 em: px ÷ size_px × 1000.
- **To place a text block by its top:** top = baseline − 0.949 × size_px (the font's ascender).

Check against the reference overlay after placing; a pixel of rounding is expected.

The prototype adds a 0.24 px outline to the list names (0.12 amount, 0.2 price, 0.06 balance) to match the reference's slightly heavier lettering. In UMG, leave it off, or use outline 1 in the text colour if the names look thin next to the reference.

### List (size 33.4 px → UE 25.05)

| Row | Text | Left x | Baseline y | Letter spacing px (UE) | Notes |
|---|---|---|---|---|---|
| 0 | Longsword | 119.0 | 192.0 | −0.624 (−18.7) | |
| 1 | Round Shield | 119.5 | 257.5 | −0.180 (−5.4) | |
| 2 | Traveler’s Pack | 120.5 | 327.5 | +0.787 (+23.6) | selected at start |
| 3 | Leather Jerkin | 119.5 | 392.5 | −0.499 (−14.9) | |
| 4 | Hooded Cloak | 120.5 | 454.0 | +0.319 (+9.6) | |
| 5 | Iron Hatchet | 122.5 | 516.5 | +0.093 (+2.8) | |
| 6 | Bandages (5) | 122.0 | 577.5 | +0.646 (+19.3) | "(5)" is set separately at x 262.3, spacing +1.967 px (+58.9) |
| 7 | Rations (3) | 123.0 | 638.0 | +0.168 (+5.0) | "(3)" is set separately at x 238.8, spacing +2.584 px (+77.4) |

Row spacing is deliberately uneven: it comes from the reference, where the selected row has more room. Keep these exact baselines.

- **Hover** on an unselected row: colour #7A3410, 0.15 s.
- **Click area:** a whole row runs from x 61 to x 400; it starts 12 px above the text's top and ends 12 px below its bottom.

### Selection plaque

- **Position:** `T_Shop_SelectPlaque` at x 56, y = row baseline − 49.5 (at row 2, y = 278).
- **Motion:** it slides to the new row in 0.2 s, ease cubic-bezier(.3, .8, .3, 1).

### Gold balance (size 32.8 px → UE 24.6)

The approved layout has the **coin before the amount**, slid 7 px left of the reference position:
- **Amount:** right-aligned, right edge at x 374.5, baseline 833.5. With "1,240" its left edge is at 307.0.
- **Small coin:** image (52 × 50) left = amount left − 10 − 46 (= 251.0 for "1,240"), top 796.

The coin follows the amount's left edge as the number changes width.

### Amount (size 48.23 px → UE 36.2)

Centred in x 540 to 690, baseline 808.

### Price (size 45.64 px → UE 34.2)

The coin and the figure stay centred together in the price plaque, as "coin 95" is in the reference:
- Let w be the width of the price text, and d = (w − 45.0) ÷ 2.
- **Price text:** left = 987.0 − d, baseline 810.5.
- **Large coin:** image (50 × 50) left = 934.0 − d, top 768.

When the item is sold out, show "Sold out" centred on x 985 and hide the coin.

---

## 4. Behaviour

**Choosing an item**
- W / S or ↑ / ↓ moves the selection, wrapping at the ends. The mouse wheel over the list does the same, as does clicking a row.
- Changing the item resets the amount to 1.

**Amount**
- A / D or ← / → changes it, as do the ▼ and ▲ buttons and the mouse wheel over the amount area (x 470 to 760, y 745 to 842).
- It stays between 1 and min(stock left, floor(gold ÷ unit price)).
- ▼ is disabled at 1, and ▲ at the maximum: no hover glow, no click.

**Price**
- The price shows unit price × amount.
- It turns #9A2416 when the player can't afford it.

**Buying (E / Enter, or clicking the price plaque)**
- **If affordable and in stock:**
  - Take the gold and add the items to the inventory; reduce the stock.
  - Reset the amount to 1.
  - The balance counts down to the new value over 0.42 s (ease-out cubic).
  - A "−95"-style figure (24 px, #8A2A14) appears just above the balance, right-aligned with it, and rises 30 px while fading in and out over 1.1 s.
- **Otherwise:** the price figure shakes horizontally (−5, +4, −2 px over 0.3 s).

**Button hover** (▼, ▲, price plaque)
- A warm glow, box-shadow 0 0 10 px 3 px rgba(255, 205, 110, .8), inset 4 px. On the price plaque it is a pale fill shaped like the plaque.
- Pressed: a faint brown darkening.

**Button rects:**

| Button | x | y | w | h |
|---|---|---|---|---|
| ▼ | 482 | 763 | 72 | 62 |
| ▲ | 672 | 763 | 71 | 62 |
| Price plaque (buy) | 802 | 761 | 366 | 67 |

**Prototype only:**
- R refills the purse and stock.
- The Tune panel.

**Starting state:** "Traveler’s Pack" selected, 1,240 gold.

**Placeholder prices and stock:** all prices except the pack's 95 are placeholders, and so are all stock counts. See section 6.

---

## 5. The 3D object view

### How it is composed

The object is drawn over the wall, under the board.
- **Window:** the view is the showcase window (408.8, 111.3, 798.4 × 736.7).
- **Clipping:** the board covers everything outside the window, including under the bar, so render the object on an image larger than the window and let the board clip it.

**Suggested UE setup:**
- **Capture:** an isolated preview stage (the mesh, two lights, a shadow-catching floor) captured by a SceneCapture2D.
  - Show-only list; capture source "SceneColor (HDR) in RGB, Inv Opacity in A".
  - Render target about 1.6 × the window size on screen.
- **Display:** shown in a UMG Image whose material uses 1 − A as opacity.
  - Place that image so the point the camera looks at lands where section 5.3 says. That is a plain 2D shift of the image, which is exactly what the prototype does (`setViewOffset`).
- **If the field of view is widened** to cover the larger image: keep the scale with tan(fov′/2) = 1.6 × tan(12°).

### Model normalisation

Scale each mesh uniformly so that max(height, 0.92 × width, 0.92 × depth) = `fit`, with the size taken after `tilt` (table below).
- **Placement:** stand it on the floor, centred on its vertical axis, then raise it by `hover` if given.
- **Units:** in these normalised units, 1 unit = 440 canvas px at the object.
- **Turning:** the object turns about its vertical axis (yaw). The camera orbits only in elevation.

### Camera

| Setting | Value |
|---|---|
| Vertical field of view | 24° |
| Aim point | half the object's (normalised + hover) height, straight above its base centre |
| Distance | D = 736.7 ÷ (2 × tan 12° × 440) ÷ zoom = 3.94 ÷ zoom units |
| Elevation | `el` per item (degrees above horizontal) |

**Where the aim point appears:**
- Window position (417 + dx, 262 + dy + 79) in window px.
- In canvas px, that is (408.8 + 417 + dx, 111.3 + 262 + dy + 79).
- The approved setting moves every object down by 79 px; it is already included in the +79 above.

### Lights

The lights are fixed to the camera: they don't turn with the object. Directions are given relative to the camera, as "from" directions.

| Light | Colour | Prototype intensity | From |
|---|---|---|---|
| Key, directional | #FFDCB0 | 3.3 | 43° to the camera's left, 54° up; soft shadows |
| Rim, directional | #FFE6CC | 0.7 | behind-right: 131° round from the camera, 31° up |
| Sky / ground fill | #FFE9CF over #7A4A26 | 0.15 | hemisphere |

**Environment for reflections:** a warm plaster room, about 0.85 intensity. It is bright cream overhead, mid-tan at the horizon and dark brown below, with a bright window patch at the upper left of the camera.

**Tone mapping and matching:** the prototype uses neutral tone mapping, exposure 1. Intensities won't carry over one-to-one between three.js and Unreal: match by eye against `screens/`.

**Shadow:**
- Soft, colour #5A2C0A at 24% opacity, cast onto an invisible floor.
- Plus a soft round contact shade under the object: brown, 62% at the centre fading to 0, size 1.7 × 1.25 × the object's footprint radius.
- The contact shade's opacity is 0.8, or 0.45 for the hovering weapons.

### Interaction

**Drag**
- Horizontal drag turns the object: yaw += dx_px × (2.9 ÷ window width on screen) × 2.2 rad.
- Vertical drag tilts the view: elevation changes by dy_px × (2.9 ÷ window width) × 1.1 rad, clamped −6° to 58°.

**Release and zoom**
- **Flick:** a quick release keeps spinning, with velocity decaying by exp(−3.2 t), capped at 9 rad/s.
- **Zoom:** the mouse wheel over the view zooms by exp(−deltaY × 0.0012), clamped 0.7 to 1.6, eased in.
- **Reset:** a double-click eases yaw, elevation and zoom back to the item's defaults.

**Changing item**
- The view fades out, and 0.12 s later the new item loads.
- The new item starts turned 0.55 rad away from its default yaw, then eases in (rate 7 per second) while the view fades in over 0.18 s.

**Optional:** a slow turn when idle (0.5 rad/s), off by default.

### Per item

| Item | Mesh | Real size W×D×H m | Tris | fit | tilt (z, °) | yaw | el | hover | dx | dy | Material notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Longsword | SM_Longsword | 0.26 × 0.03 × 1.09 | 7.2k | 1.20 | −30 | −14 | 8 | 0.07 | 0 | 0 | metal; contact shade 0.45 |
| Round Shield | SM_RoundShield | 0.62 × 0.09 × 0.62 | 7.1k | 0.92 | 0 | 24 | 9 | 0 | 16 | −6 | |
| Traveler’s Pack | SM_TravelersPack | 0.61 × 0.40 × 0.59 | 97k | 1.02 | 0 | −36 | 15 | 0 | −4 | −22 | cloth sheen 0.3; normal ×1.4; reflections ×1.15; the prototype's colour tint is already baked into its BC |
| Leather Jerkin | SM_LeatherJerkin | 0.41 × 0.30 × 0.62 | 83k | 0.98 | 0 | −22 | 10 | 0 | 0 | −20 | normal ×1.3 |
| Hooded Cloak | SM_HoodedCloak | 0.69 × 0.63 × 1.44 | 59k | 1.06 | 0 | −20 | 8 | 0 | 0 | −14 | cloth sheen 0.8, sheen colour #CFE0B0 |
| Iron Hatchet | SM_IronHatchet | 0.17 × 0.04 × 0.47 | 5.0k | 0.98 | −12 | 18 | 8 | 0.06 | 0 | 0 | contact shade 0.45 |
| Bandages (5) | SM_Bandages | 0.21 × 0.18 × 0.12 | 1.8k | 0.62 | 0 | 22 | 20 | 0 | 0 | 6 | cloth sheen 0.6 |
| Rations (3) | SM_Rations | 0.31 × 0.15 × 0.15 | 7.6k | 0.70 | 0 | 24 | 18 | 0 | 6 | 4 | cloth sheen 0.4 |

How to read the table:
- **tilt** rolls the object in the view plane before it is measured (negative = top leans right).
- **yaw** is the starting turn, with 0 = the item's front facing the camera. Positive brings the item's own right side (on the camera's left) toward the camera.
- **dx and dy** shift where the object sits in the window, in canvas px (+ = right / down).
- **Sheen:** "cloth sheen" is the prototype's fabric sheen (rim brightening). In Unreal, use the Cloth shading model or Substrate fuzz, or leave it out.

The pack and jerkin are heavy for a preview (97k and 83k tris). Generate LODs or decimate if needed; the preview only ever shows one item at a time.

---

## 6. Items

| Item | Price | Stock |
|---|---|---|
| Longsword | 180 | 2 |
| Round Shield | 80 | 3 |
| Traveler’s Pack | 95 | 3 |
| Leather Jerkin | 140 | 2 |
| Hooded Cloak | 60 | 3 |
| Iron Hatchet | 45 | 4 |
| Bandages (5) | 12 | 9 |
| Rations (3) | 9 | 9 |

Only the pack's 95 and the starting 1,240 gold come from the reference. Everything else is a placeholder for the real economy data.

All eight models are procedural stand-ins made for this screen. Swap in the real assets when they exist and re-tune `fit / yaw / el / dx / dy`.

The list says "Longsword", as the reference does. The weapon wheel's sword is the Gladius; rename it if the shop should sell the wheel's weapon.

---

## 7. Approved settings (from the prototype's Tune panel)

| Setting | Value | Meaning |
|---|---|---|
| Board size | 100% | the board fills the screen as in section 2 |
| Move the object up or down | −79 px | every object sits 79 px lower than the base framing (already in section 5) |
| Slide the balance | −7 px | the balance sits 7 px left of the reference position (already in section 3) |
| Coin after the amount | off | coin first, then the amount, as in the reference |
| Shadow under the object | 100% | |
| Object brightness | 100% | |
| Clay view / turn on its own / reference overlay | off | prototype-only checks |

These are also in `settings.json`.

---

## 8. How to check it

- Put `screens/reference.png` over the screen at 50% opacity at the canvas size: everything except the showcase contents must line up.
- Compare the whole screen with `screens/build_with_your_settings_1269x952.png`.
- In the prototype, Tune → "Show the reference on top" does the same overlay live.

---

## 9. Tools (to rebuild or change anything)

| Script | What |
|---|---|
| `tools/up.py` | 2× upscale of the reference (OpenCV EDSR model) |
| `tools/plate.py` | Cuts the board, plaque and coins out of the upscaled reference, removes the lettering, cuts the showcase window |
| `tools/layers.py` | Rebuilds the wall without the box and cloth, and the extended backdrop |
| `tools/items2.py`, `tools/props_shop.py`, `tools/props_lib.py`, `tools/common.py` | Procedural models (Blender Python): longsword, pack, jerkin, cloak in `items2.py`; shield, hatchet, bandages, rations in `props_shop.py` |
| `tools/bake.py` | Bakes each model's materials to textures and exports the mesh |
| `tools/preview.py` | Quick turntable renders |
| `tools/export_ue.py` | Mesh to FBX for Unreal |
| `tools/glb2json.py` | Meshes for the web prototype |
| `tools/pack_assets.py` | Web texture encoding |
| `tools/build.py` | Writes the prototype's `index.html` from `layout.json` |
| `tools/calib.py` | Fits every line of text to the reference's lettering (position, width, size) |
| `tools/viewer.src.js` | The prototype's 3D viewer (three.js r170) |
| `tools/layout.json`, `tools/ui_meta.json` | Raw layout and cut-out numbers |
