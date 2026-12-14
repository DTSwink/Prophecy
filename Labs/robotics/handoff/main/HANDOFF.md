# Handoff to the main keeper, from `lab/robotics` (November 12)

Only what concerns every lab. Everything here is on `lab/robotics` (pushed); nothing is in `main` until the user asks.

## Decisions the user made (they apply to every lab)
- **The labs are the reference now, not today's Unreal build.** No back-compat: the game will be rebuilt from the labs
  at the end (the port comes last). Keep Unreal's `ProphecyJolt` plugin layer for that rebuild, and the robot-crowd
  benchmark's gains (batched NN inference, Shipping Jolt, its cheaper safety-check patch, 7 workers).
- **240 Hz, one world:** all physics (characters and robots) in one shared Jolt world at 240 Hz (4 steps per 60 Hz
  frame). A 60 Hz mode stays only for comparing with today's Unreal (testNN steps once per 60 Hz frame).
- **Clock unchanged:** frame-locked, 1 frame = 1/60 s, 60 fps cap, no catch-up (slow motion below 60 fps), as in Unreal
  (`bUseFixedFrameRate`, `FixedFrameRate=60`).

## The physics engine changed (concerns every lab that simulates)
- `vendor/jolt.mjs` is now **the game's own Jolt**: Prophecy's patched Jolt 5.6.0
  (`Prophecy/Intermediate/JoltMigration/Upstream`), **double precision**, **cross-platform deterministic**, built to
  WebAssembly (single file, the WebAssembly embedded as base64). It replaces the npm `jolt-physics` 1.1.1 (stock Jolt,
  single precision). `vendor/provenance.json` records it; `tools/jolt/build_jolt.ps1` rebuilds it (Emscripten SDK in
  `C:\Users\singerie\source\emsdk`; bindings: a JoltPhysics.js 1.1.0 checkout in `C:\Users\singerie\source\JoltPhysics.js`
  with `tools/jolt/JoltPhysics.js-CMakeLists.txt`; 1.1.1's bindings don't build against 5.6).
- **Load it only through `js/jolt.js`** (`loadJolt()`). There is no longer a fallback to the CDN copy: a different engine
  would silently change the physics. Published pages must publish `vendor/jolt.mjs` with them (content type
  `text/javascript`); before this, every published page ran the CDN's stock Jolt, since `vendor/` was never published.
- **Double precision rule:** every position argument must be a `J.RVec3` (body creation, SetPosition*, MoveKinematic,
  SixDOF `mPosition1/2`, ...). In double precision `RVec3` and `Vec3` are different classes and passing a `Vec3` reads
  garbage silently. The robotics lab's code already complied.
- Checked on it: every test on `lab/robotics` (node and headless), resets replay bit for bit, the robot as robust as on
  the old engine (no retraining). It is faster (physics roughly 2x).
- For the Unreal rebuild: build the plugin with `CROSS_PLATFORM_DETERMINISTIC` on too, or the lab and the game won't
  match bit for bit (today's plugin has FMA on).

## Fixes worth taking on `main` regardless
- **`server.py`:** on Windows `.mjs` was served as `text/plain`, so the module import failed and pages silently fell back
  to the CDN Jolt. It now forces `.mjs` / `.js` to `text/javascript` and `.wasm` to `application/wasm`.
- **Tests:** `tests/parry.mjs` and `tests/dodge.mjs` couldn't find their data on Windows (`C:\C:\...` path); fixed.
  The playwright tests take the local headless browser from `CHROME` (`executablePath`).
- **Jolt JS gotcha:** removing a constraint from the physics system frees it if the system held its only reference;
  call `AddRef()` on a constraint you intend to remove and add back later.

## Not for main
The attack / hit-reaction / robot work stays in `journal/robotics.md`.
