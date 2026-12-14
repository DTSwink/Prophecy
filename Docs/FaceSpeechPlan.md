# Speaking faces: lipsync + micro-expressions + subtle emotions (plan, Nov 4)

Mockup line set: apple scene, Occitan, eleven_v4, French voices Marcel_FR/Sarah_FR, `[French accent]` tag
(`Saved/Speech/ab_apples_occ_fv_tag/v4/`, user choice Nov 4). Everything below is computed offline (cloud,
numpy RigLogic + Blender); Unreal only receives morph targets + curves at the very end, when the user says so.

## Key idea
We already evaluate Epic's MetaHuman face rig (Ada.dna, RigLogic incl. corrective shapes) in numpy and transfer it
to the Boss. So instead of mixing a few hand-made morphs at runtime, we **animate the full MetaHuman face offline,
frame by frame, at full rig quality**, then compress each line into curves for a compact morph basis.
Runtime = one audio clip + one curve track per line driving ~40-60 morphs on the head (GPU, cheap).

## Layers (all in MetaHuman raw-control space, summed with rules, evaluated by RigLogic per frame)
1. **Speech articulation (JALI-style, Edwards et al. SIGGRAPH 2016)**
   - Phoneme timeline: rule-based Occitan grapheme->phoneme (espeak-ng has no Occitan; Occitan spelling is regular:
     o->u, ò->ɔ, final -a->ɔ, lh->ʎ, nh->ɲ...) + ElevenLabs character timestamps (already in every take's JSON).
   - ~15 visemes as MetaHuman mouth/jaw/tongue control targets; two independent axes like JALI: Jaw (JA) and Lip (LI).
   - Coarticulation rules from JALI: onset 120 ms before apex, hold to 75 % of the phoneme, decay 120 ms; lip-heavy
     sounds (ou, o, ch/j, w) start/end 150 ms early/late and override neighbours' lip shape; bilabials m/b/p must close
     the lips, f/v lower lip to teeth; tongue-only sounds (t d n l k g) don't move the lips; duplicate visemes merge;
     unstressed words get weak visemes; pauses leave the mouth slightly open.
   - Amplitude from the audio (Praat): per stressed vowel, jaw/lip strength from intensity (and pitch for lips)
     relative to the line mean +- 1 SD (0.1-0.2 / 0.3-0.6 / 0.7-0.9); fricatives from 8-20 kHz energy.
2. **Speech-linked micro-expressions (upper face)**
   - Brow raises on pitch accents: start ~270 ms before the brow peak, last 300-600 ms, scaled by accent strength
     (Gast 2023, eyebrow/pitch alignment); not on every accent (variety), stronger on questions/emphasis.
   - Blinks timed to speech: at phrase boundaries/pauses and after long words, ~15-25/min, never closer than ~1.5 s;
     asymmetric shape (close ~100 ms, open ~150-200 ms). Speech-synced blinks are rated more natural than random.
   - Small life: lip press / inhale before a line, nostril flare on breaths, cheek raise + eye squint whenever lip
     corners pull (Duchenne), low-amplitude slow noise on brows/cheeks/lids (0.02-0.05) so the face never freezes.
3. **Mood / emotion (from the line's tags + scene energy)**
   - warmly -> faint smile + cheek raise 0.15-0.3; amused -> asymmetric smile; sighs -> inner brows up, lids lower,
     exhale; chuckles -> smile pulse + squint at the non-verbal lead-in. Ease in/out over 300-800 ms, hold, release.
   - The mouth part of an emotion is blended UNDER the visemes (lip corners keep the smile, visemes own jaw/lip
     rounding), the upper part stays fully on.

## Subtler emotions (answer to "can we interpolate the emotion morphs")
- Yes. Morph weights are linear, so 0.2-0.4 of an expression already reads as a subtle version, and curves can ease
  instead of snapping. But real faces aren't a linear fade: combinations need the rig's correctives, and subtle
  expressions are often one-sided or only upper/lower face.
- Plan: the 14 existing morphs become *presets in control space*. Mixing (e.g. 30 % Pain + 20 % Anger, left-heavy
  smirk, brows only) is evaluated by RigLogic offline, so combinations look like the real rig, not a sum of morphs.
- Timing curves: onset/apex/offset per expression (ease-in-out or critically-damped spring), genuine expressions
  ~0.5-1 s onset; optional micro-expression flashes (40-200 ms) for tells.

## Compression to runtime morphs
- Basis option A (recommended): ~50 named shapes baked from the rig (jaw, lip funnel/purse/press/stretch/corners L/R,
  tongue, cheeks, brows L/R inner/outer, lids, squint, nose) = ARKit/FACS-like, reusable later with Live Link or
  Audio2Face. Each frame solved by non-negative least squares; residual error reported in mm.
- Option B: add a few PCA "corrective" shapes trained on all mockup frames if the residual is visible.
- Curves at 30 fps per line; files stay small (50 curves x ~100 frames per line).
- Cost check for Unreal: morphs only on the Boss head (LOD3-size mesh), 0-weight morphs are skipped.

## Validation outside Unreal (so the user only checks finished things)
- Numbers per line: lips closed on every m/b/p frame, jaw vs loudness correlation, blink count/rate, brow peaks
  vs pitch peaks, fit error of the morph basis.
- Preview video (Blender, cloud render): Boss head close-up + audio, mp4, side by side with/without micro-layer.
  Claude inspects frames itself before sending.

## Plan B (comparison only)
- NVIDIA Audio2Face-3D is open source since 2025 (networks, SDK, training framework). It is audio-driven
  (language-independent in principle), but needs an NVIDIA GPU -> would run as a laptop job; its blendshape output
  would be retargeted to MetaHuman controls. Worth one comparison take; not the main path (laptop load, Windows build).

## Steps
1. Phoneme timeline for the 8 mockup lines (Occitan rules + timestamps) + Praat features.  (cloud, free)
2. Viseme table in MetaHuman controls; verify each viseme on Ada and on the Boss (still images).
3. Coarticulation + JALI amplitude -> mouth-only preview video  **<- first user check**
4. Micro-expression + mood layers -> full preview video          **<- second user check**
5. Morph basis bake + per-line curve fit + error report; Boss FBX with the new morphs (not imported).
6. On user go: Unreal import (morphs + curves), runtime player picks a line, plays audio + curves.
