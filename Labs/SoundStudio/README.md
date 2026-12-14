# Prophecy Sound Studio

Ready on Windows, updated November 7, 2026. Launch **Prophecy Sound Studio** from the desktop.
Native PySide6 app, independent of Unreal, browsers, training and existing labs.
All WAV processing is local; no uploads, model downloads or background services.

**November 7 — abe1–6 saved clips aligned95% in place:** user clarified soldier
variants should align corresponding first/second cries across files, retaining5%
of existing timing differences. Detected two sustained vocal regions per clip
using a common-44dBFS short-time RMS threshold. Moved each region95% toward its
group median onset (0.0935s and1.294s), rounding shifts to48kHz samples. First-cry
start spread83ms→4.146ms; second423ms→21.146ms. Split/fade joins only in the quiet
inter-cry gap; both detected cry bodies verified sample-identical after encoding.
No stretching, pitch/gain change or overlap of cry bodies. Final durations follow
the second shift, retaining tails. Kept48kHz/16-bit/mono, names, creation dates and
folder order. Six WAVs and recipes replaced; recipes include external post-process
shift provenance, updated hashes/metrics (base settings describe pre-alignment).
Original source files remain unchanged. All12 hashes/timestamps and6 backups
verified after publication. App not operated; double-click each saved clip to reload.
Audit/recovery: `Saved/Diagnostics/SoundStudio20261107/abe-sync95/completed.json`;
plain original WAVs/recipes in adjacent `originals/`, plus FileChange recovery
manifest under `recovery/`. This external batch is recoverable from those files,
not automatically added to the running app's Ctrl+Z stack. Script `sync_abe95.py`
refuses to run again after completion.

**November 7 — reverb pop follow-up: first3ms patch was insufficient.** User
still hears the pop after refreshing. The earlier two-sample and wet-only checks
did not establish perceptual removal and must not be described as a complete fix.
The source roar rises sharply across its final few milliseconds (last1ms RMS
0.487 versus0.136 around1.98s). The new reverb safety blend covers20ms before
Freeverb, preserving longer user fades and leaving reverb-off processing alone.
Cache version is `wet-reverb-edge-v3`; note text records the20ms blend. This
supersedes the3ms minimum below.

Reproduced the actual `refresh-session.json` settings. Compared previous3ms and
new20ms renders over the whole final5ms, not just the last sample. Last5ms RMS
0.19477→0.02201; original file hash unchanged. The real Player callback (fake
device, non-loop,127-frame buffers) outputs the render bit-for-bit and zero-pads
its end. A hot Refresh integration test confirms old reverb audio/cache are
replaced while settings remain. 30 focused tests pass (14 boundary/window tests,
4 engine regressions,11 transport and1 Refresh). Actual listening confirmation
is still pending; do not claim the audible artifact is eliminated from metrics.
Evidence: `Saved/Diagnostics/SoundStudio20261107/check_reverb_pop_window.py`,
`roar-reverb-window.json`, `roar-reverb-3ms.wav`, `roar-reverb-20ms.wav`.
The production app was left open for user Refresh; no source/saved mix overwritten.

**Historical first-patch measurements — not a perceptual signoff:** the full
screenshot identified `male_roaring_AAAH!,__#3-1793737422954.wav`, full 2s trim,
20ms Fade in, 0ms Fade out, 11% Reverb and unity Volume envelope. Rendering with
neutral/default hidden settings matches the old 3.45s duration and -4.7dB peak
protection. The dry-to-tail jump at2.00s measured0.577515 (-4.77dBFS), versus
0.001038 (-59.68dBFS) after the fix: a54.91dB reduction. Before final quantization,
audio preceding the final3ms is sample-identical; the wet decay remains. Tail
length changes the final seeded dither sequence. Source hash unchanged.
Follow-up isolation compares the corrected full mix against the same render with
Reverb dry_level=0, with normalization/protection/quantization disabled. Both
samples straddling2s match the wet-only render exactly: remaining dry cutoff step
is0. The earlier55dB figure compared total adjacent-sample movement, including
ordinary reverb movement; it is NOT a residual-click level measurement.
The first patch used a minimum3ms dry-end fade before Freeverb, retaining longer user
fades; Reverb-off audio stays unchanged. Wet cache key bumped. 25 checks pass
across mono/stereo, 8/44.1/48kHz, short/long fades, wet-tail retention, cache parity,
neutral export and playback transitions. Reproduction script, report and before/
after WAVs: `Saved/Diagnostics/SoundStudio20261107/check_roar_reverb.py` and
`roar-reverb-boundary.json`. No subjective listening signoff claimed. User Refresh
installs the fix; production app not refreshed/restarted and originals untouched.

**November 7 — Pitch/Volume pin wheel:** wheel hit testing now includes the full
pin outside the graph border, including first/last and minimum/maximum pins.
Mouse-wheel and high-resolution touchpad deltas shape the incoming segment;
the first pin shapes the first segment. A graph-header readout shows the segment
and curvature immediately, and explains when equal endpoint levels keep it flat.
Pin times/levels stay fixed. Reset and undo retain their existing behavior.
26 focused checks pass: boundary pins in both modes, pixel/angle wheel deltas,
immediate graph settings, flat-segment feedback, audio-render differences/cache,
reset/undo, and waveform navigation/playback. Synthetic temporary audio only.
Install with the in-app Refresh; the production app has not been restarted.

**November 6 — persistent generation title:** changing source or saved sounds
keeps the Generate/Replace name, including an intentionally cleared entry. The
first load supplies its filename only if no title was already entered. Audio
controls still reset on each load, and the clip header shows the loaded sound.
Generate continues numbering the retained title. Explicit Reset all retains its
existing full-reset behavior; Refresh/undo restore the stored title. Sequence
rebuilds no longer unconditionally replace it with `sequence`.

**November 6 — edit defaults, focus and saved names:** new loads and Reset all now
use 20 ms Fade in/out and select Voice / Clear for Clean (Clean itself remains off
until enabled). Individual fade resets also use20ms. Neutral engine Settings and
original audition keep zero fades; existing edits/recipes restored by Refresh
retain their explicit values. This supersedes earlier UI zero-fade defaults.

Clicking outside a text/numeric entry clears its focus and selection; Enter commits
and then clears focus. Enter in the output-name field still generates once.
Clicking within an editor preserves selection/caret behavior. Space remains normal
typing inside entries and returns to playback once focus is released.

Renamed32 production saved WAVs from hardness-first to motion-first with spaces:
`medium kick 1` → `kick medium 1`, plus hook/slash/light/hard variants. All42 saved
WAV hashes and creation dates verified unchanged. Recipe output names and saved
folder order were updated; source WAVs were not renamed. `saved_rename.py` retains
the complete FileChange recovery transaction and writes a pending adoption record.
Next user Refresh repairs loaded/sequence paths and output names and adopts the
batch as one Ctrl+Z action. The actual filesystem rename is already complete.
Recovery: `%LOCALAPPDATA%/ProphecySoundStudio/undo-files/86169f09d164414ab25075f257a0c6fe`;
audit: `Saved/Diagnostics/SoundStudio20261106/saved-name-standardization.json`.
27 focused checks passed: defaults/focus/Enter, bulk adoption/undo/conflicts,
transport, noise controls and hot Refresh. Production window not restarted.

**November 6 — prepared Voice / Clear cache:** `clean_source` first checks
`%LOCALAPPDATA%/ProphecySoundStudio/CleanCache/Prepared` (or the Prepared subfolder
under `PROPHECY_CLEAN_CACHE_DIR`). Prepared float32 results preserve the existing
Clear strong preset, original rate/channels/length and active-level matching.
The key uses decoded samples, rate/shape, preset version and plug-in identity;
renaming a source retains reuse, changed audio uses a different entry. Trim, EQ
and Clean amount still operate normally on the prepared full-source result.
Prepared results are persistent and exempt from the ordinary 256 MiB LRU eviction.

`prepare_clear.py SOURCE --report REPORT.json` processes WAVs recursively and
sequentially using one reusable isolated Clear instance, below normal priority.
It reuses/promotes existing caches, verifies saved samples and source SHA256,
records per-file outcomes and continues after individual failures. Rerunning
skips expensive work for prepared contents. This is an explicit batch, not a
folder watcher: new/modified files still render on demand unless prepared again.
Original WAVs and saved mixes are not rewritten. Refresh installs the prepared
lookup in the running app without restarting its window.

Batch use exposed transient Windows sharing locks on worker request/status JSON;
both readers now retry these like temporarily missing files. Two regression
checks inject these races. Cache promotion, eviction immunity, write failure,
recursive/resumed preparation, cancellation/blending and hot Refresh are checked.
The batch report writer also retries transient Windows sharing locks.

Completed preparation of all 225 current WAVs in `C:/Users/singerie/Documents/Sounds`
(including subfolders): 225 ready, zero failures after retry. Fresh-process audit
verified all 225 original SHA256 values unchanged and all cache hits with worker
creation prohibited. 223 unique cache entries occupy 576,263,338 bytes (~550 MiB).
Lookup median 2.37 ms, p95 25.36 ms, max 46.84 ms; these measure cache lookup only,
not downstream effects or waveform drawing. 19 focused regression checks passed.
Evidence: `Saved/Diagnostics/SoundStudio20261106/clear-preparation.json`,
`clear-preparation-first-pass.json`, and `clear-verification.json`. Five initial
worker-lock failures were retried successfully after the fix. No production-window
refresh/restart was performed; click Refresh once to use prepared lookups.

**November 5 — number new generations from one:** Generate automatically adds
` 1` when the entered name has no trailing number: `medium kick` produces
`medium kick 1.wav`, then 2, 3, etc., skipping occupied WAV/recipe slots. Existing
numeric suffixes and zero padding retain their previous increment behavior.
After that first numberless generation the name field shows the actual saved
name, enabling Replace; undo restores the prior typed name. Replace and manual
rename still use exact names, including older unnumbered files. Loading a source
does not rename its file. 40 naming/undo/replace/folder/recycle checks pass.
User Refresh installs; production audio unchanged.

**November 4 — delete renumbering and Loop starts playback:** deleting a numbered
WAV from SAVED MIXES decrements every higher trailing number with the same prefix
in that directory (delete `jab 4`: `jab 5` → `jab 4`, `jab 6` → `jab 5`). Existing
gaps are shifted by one, not globally compacted; leading-zero padding is retained.
Other prefixes/subfolders and SOURCE-pane deletions are unaffected. WAV bytes are
unchanged; recipe sidecars move with them and their output names are updated.
Custom order, creation dates (including NTFS name tunneling), loaded/sequence
references and matching output names follow the rename. Only the deleted pair
goes to Recycle Bin. One Ctrl+Z restores the deletion, all original names/recipes,
dates, order and prior edit. Destination conflicts are checked before recycling;
partial failures roll back, with recovery copies retained if external files block
rollback. Undo refuses to overwrite files changed outside the app.

An explicit click turning Loop on starts processed playback if stopped, resumes
the current original/processed audition if paused, and leaves playing audio at
its current position. Turning Loop off does not pause. Programmatic restoration
on load/reset/undo/Refresh does not start audio. A pending preview starts once ready.
32 focused checks pass across numbering/recycle/recovery, hot Refresh and Loop
transport, including export from a renamed loaded clip. All test files are isolated;
production audio/window untouched. User Refresh installs both changes.

**November 4 — EQ double-click tolerance follow-up:** graph EQ now recognizes two
ordinary clicks on the same pin, even when native double-click recognition does
not fire. Uses event timestamps and the OS double-click interval, allowing up to
18 logical pixels between clicks. Release jitter uses per-axis distance (at least
12 pixels), not summed diagonal distance. Actual drags cancel the reset candidate
permanently, even when returning to the starting position. No delayed drag start.
The graph hit region includes the visible rim of pins at low/high frequency and
CUT boundaries. No OS mouse/touchpad settings changed.
41 focused checks pass: raw press/release pairs, diagonal drift, slow clicks,
drag-then-click, boundary pins, prior gestures and live creative UI. Earlier tests
only injected recognized double-click events; physical hardware remains a user
verification step after Refresh. Production window was not restarted or refreshed.

**November 4 — consecutive pin drags:** double-click handling previously reset a
pin without arming its drag, swallowing rapid second drags from mouse or touchpad.
EQ/Volume/Pitch now start dragging on double-press; reset runs only on release
without movement beyond the platform drag distance. Another drag starts immediately.
EQ selects the pin under the second press. Right-button double-clicks do not edit.
Waveform/trim double-presses use normal scrubbing. No OS input settings changed.
31 focused checks pass: ten pin-event cases, twenty waveform/trim cases and live
creative UI playback. These test application events, not physical touchpad hardware.
User Refresh installs. [Qt event contract](https://doc.qt.io/qt-6.8/qwidget.html#mouseDoubleClickEvent).

**November 4 — adjustable Clean threshold and stable excluded waveform:** Clean's
**Hiss + gaps** mode now reveals a compact **Threshold** row directly beneath
the Use auto / amount controls on the right: slider, numeric control and reset.
It offsets the learned threshold by −24 to +24 dB in 0.5 dB steps: lower keeps
quieter sounds, higher removes more; zero restores the learned threshold. It is
included in edit undo, recipes, Refresh and Reset all. Hiss only / Voice hide it.
Changing threshold reuses the cached spectral denoise pass, recomputing the gate
and downstream processing rather than rerunning FFmpeg's noise reduction.

The previous 10 ms RMS-only gate missed short impacts in `light hook.wav`:
its threshold exceeded every RMS block, muting the entire recording. The gate
now uses linked RMS and sample-peak detectors learned separately from the noise
reference. It retains 15 ms look-ahead, 100 ms hold and 80 ms smooth release.
If no event exceeds either threshold, gating is bypassed with a top-bar warning;
spectral hiss reduction remains active. A cleaner noise-only reference is still
needed if the selection contains wanted audio. Sources: [FabFilter timing](https://prod.fabfilter.com/help/pro-g/using/timecontrols)
and [OBS threshold guidance](https://obsproject.com/kb/noise-gate-filter).

The main waveform keeps a bounded source-time min/max overview of processed
regions. Moving either trim bound, including wrapped selections, no longer fills
excluded sections with the original waveform. Excluded regions keep their last
processed appearance under the grey mask; they are not newly processed audio.
The overview survives Refresh and clears on source changes. Original audition
still leaves this editing display unchanged. Export/audio data is unaffected.

Validation: 50 focused checks pass (noise DSP/cache/UI, source timeline and hot
Refresh). Four sample rates cover quiet transients; threshold changes reuse one
FFT denoise pass; normal/wrapped/zero-end trims preserve cleaned shapes. The real
30.912 s `light hook.wav`, learned from its first second, now has finite audible
peaks (~−37.8 dBFS) and a silent first second, rather than an all-zero render.
The original file's hash is unchanged. Layout inspected at 1280×800; evidence in
`Saved/Diagnostics/SoundStudio20261104/noise-transients/`. User Refresh installs;
the production window was not refreshed or restarted.

**November 4 — right-click delete and retained Loop:** right-click a WAV in
SOURCE or SAVED MIXES and choose **Delete → Recycle Bin**. The clicked WAV and
its `.recipe.json`, if present, are recycled through Qt's native Windows API;
there is no permanent-delete fallback. Ctrl+Z restores exact file contents,
creation date, list position and the previous edit. Undo restores from the session
backup; the recycled copy remains in Windows Recycle Bin. A partial failure
restores any already-moved partner; externally recreated files block undo.
Deleting the loaded sound clears its playback/editor; unrelated playback continues.
Cached sequence entries referencing the deleted source are removed, also undoable.

Opening/double-clicking another sound now **preserves the current Loop state**.
Double-click still starts processed playback; Loop off plays once and stops, Loop
on repeats. New processing controls reset as before. A fresh launch and explicit
Reset all retain their existing default of Loop on. User Refresh installs without
restarting the running app. Native API: [QFile.moveToTrash](https://doc.qt.io/qt-6/qfile.html#moveToTrash).
The installed PySide signature advertises a tuple but Windows returns a bool;
the adapter handles both. Native worker-thread recycling and undo were checked
with a uniquely named tiny synthetic WAV, never production audio.
31 checks passed: recycle/undo and failure recovery, hot refresh, folder gestures,
and playback with Loop both on/off across source and saved-sound switches.

**November 4 — stable ordering, looping audition and forgiving drag:** Replace
and file undo retain the WAV's Windows creation date, preserving oldest-first
ordering. Both folder lists now select on single click and load/play on double
click. Double-click starts processed playback with fresh controls and keeps Loop,
including when another original/processed sound was playing or paused.

Drag rows to reorder. Custom order is stored per folder in app-state
`folder-order.json`, survives Refresh/reopening, preserves filtered-out positions,
tracks renames and supports Ctrl+Z. Newly discovered files follow saved entries.
The drag now uses mouse capture instead of a narrow native drop target: it stays
active above/below the list and outside the window, ignores horizontal overshoot,
and uses each row's upper/lower half as a generous insertion zone. A bright line
marks insertion. Beyond top/bottom means first/last; inside the edge scrolls the
list. Escape, hiding or losing focus cancels and releases capture. Reordering
never moves/renames the WAV files themselves and does not start playback.
Production app is untouched; user Refresh installs.
11 folder-workflow checks pass, including outside-window releases, horizontal
overshoot, edge scrolling, Escape cancellation, persisted order, undo and looping
autoplay. Gesture tests use isolated Qt events; no production UI was manipulated.

**November 4 — first-refresh Replace fix:** the first update from the pre-undo
app still executed its old hot-refresh function. That function installed the new
Replace button/class but never initialized `history`; Replace/Generate then raised
`AttributeError` before saving, leaving files unchanged. Layout now schedules service
initialization after restoration, and save/rename/undo entry points initialize it
if missing. Success explicitly says **Replaced filename · Ctrl+Z to undo**.
Regression checks reproduce the absent-history failure, execute a legacy refresh
function, replace with two distinct pitch envelopes immediately during preview,
verify decoded saved samples/recipe hashes, then reload. User Refresh installs;
the production WAVs and running window were not changed during investigation.
21 focused undo/replacement/hot-refresh checks pass (20-suite + legacy-upgrade check).

**November 4 — Replace, undo and finer envelopes:** Generate keeps collision-safe
numbering; **Replace** directly beneath it is enabled only when the exact entered
name already exists as a WAV in the target folder. It replaces that WAV and its
recipe together. Loading a source or saved sound now uses its exact filename stem,
without adding `_mix`. Repeated replacements of a loaded mix retain the loaded
samples as the editing source, avoiding accidental cumulative processing.

**Ctrl+Z** undoes settings, names, source/workspace changes, sequence edits, resets,
renames, generations and replacements. Undoing Generate removes its new WAV and
recipe; undoing Replace restores the previous pair byte-for-byte. A slider gesture
is grouped into one edit. While a file job runs, undo waits until it finishes.
Search/rename-dialog text editors retain normal text undo. History survives
**Refresh app**, but is session-only across full exits: at most100 actions, with
512MiB source-memory and backup budgets (one oversized last action may remain).
Recovery copies live in the app state folder under `undo-files`. Externally changed
files block undo instead of being overwritten. A failed write restores the prior
pair; source files are changed only by explicitly requested rename/replace.

Pitch-envelope sliders and graph now span **±24/7 = ±3.43 semitones**, with
one-seventh the prior slider and drag sensitivity. Existing wider numeric values
are preserved rather than silently altered. Mouse wheel over any volume/pitch
slider or graph point bends the segment entering that point; positive bends arrive
later, negative earlier. The first point shapes the first segment. EQ slider wheels
adjust Q/band width. Curvature changes the displayed curve and rendered audio;
point reset, Reset view and Reset all restore neutral curvature. Neutral envelopes
still bypass processing exactly. Production app stays running; user Refresh installs.

Validation:65 focused checks passed across undo/replace, curved-envelope DSP/cache,
creative UI, transport keys, simplified controls, hot refresh, numbered exports,
source integrity and native Windows end-to-end playback/export/icon behavior.
One icon assertion requires the real Windows platform (offscreen has no native
icon handle); it passed on the native platform. Failure injection covers recipe
publication, undo-journal publication and UI-restore rollback. Isolated UI captures
at1520×970 and1280×800: `Saved/Diagnostics/SoundStudio20261104/undo-curves/`.

The current interface is the user's requested spectrum-first redesign. The older
small waveform / tabbed EQ layout is superseded. A large audio canvas dominates
the centre. **EQ / Volume / Pitch** select its editing view, with exactly five
sliders and five draggable points in each view. EQ is the default. Global pitch
stays beside the canvas and compact effects below. Grain and sequence controls
move into the right sidebar on shorter windows, keeping the canvas usable.
Direct **Granular** and **Crossfade** buttons are in the header, along with one
central status/warning area and the red **Reset all** button. The old footer,
preview-message row, Live Preview badge, Folders/Guide buttons, format selectors
and Multiple takes controls are removed. **Refresh app** is inside the source
panel at the bottom left.

The current theme is **dark silver / gunmetal**: charcoal surroundings, a visibly
lighter neutral-grey spectrum and waveform surface, silver controls and clear
selected states. The bright silver-panel draft was rejected and is superseded.
Frequency colours, purple Play original and red Reset all retain their roles.
Shared control styling is in `studio_theme.py`; both painted envelope views use
the same neutral canvas colours. The user's Refresh app loads this appearance.
Visual checks cover EQ, volume, pitch, Clean controls, granular/crossfade panels
and the details dialog at 1520×970 and 1280×800. Eleven existing UI/integration
checks passed after the theme change; no DSP or playback behavior changed.
Captures: `Saved/Diagnostics/SoundStudio20261103/silver/`.

**Clean** sits in the centre of the sound title bar. It enables the user's selected
**Clear strong** cleanup and reveals an Amount slider, initially **100%**. Click
Clean again to bypass it. Zero percent is unchanged audio; 100% is the complete
cleanup; intermediate values blend the time-aligned original and cleaned sound.
The slider's reset arrow restores 100%. New sounds and Reset all turn Clean off
and restore 100%; Refresh app preserves both its enabled state and amount.

**November 4 — Clean feedback and speed:** Clean is raised gunmetal when off and
visibly recessed with **Clean ON** when enabled. A small animated ring immediately
beside it indicates active processing; it stops on completion, cancellation and
failure without changing the enabled state. The centre title layout stays fixed.
The top bar reports the Clear stage and elapsed seconds during a cold run. The
user clarified that the apparent stall was confusing UI, not a confirmed freeze.

The same Clear strong preset (Eco off) now uses an isolated reusable plugin worker,
reset between clips. It exits after 90 seconds idle; cancellation terminates the
Windows venv launcher AND its actual interpreter before releasing temporary files.
In-place Refresh also retires the old idle worker. Completed float cleanup is
cached across source reloads/app refreshes in `%LOCALAPPDATA%/ProphecySoundStudio/CleanCache`
(up to 256 MiB), keyed by source samples/rate/channels, preset and plugin identity.
Corrupt/unavailable cache entries fall back to processing; sources stay untouched.

Measured on two three-second sections of `whistle follow.wav`: first run 12.718s,
next different section with the loaded plugin 0.641s, identical cached section
0.016s. Cold startup varies (earlier runs 34–96s); no instant first-run promise.
Cached samples are bit-identical. Fresh-versus-reused-plugin correlation was
0.9999996, relative RMS difference 0.090%; two fresh runs varied more (0.239%).
21 focused Clean/cache/cancel/hot-refresh/transport checks pass, plus a real-worker
cancel/temporary-file cleanup in 0.657s. UI off/loading/ready captures and numerical
receipts: `Saved/Diagnostics/SoundStudio20261104/clean-speed/`. Production app was
not refreshed or restarted; user clicks Refresh app to install.

**November 4 — transport correction (supersedes the earlier full-source action):**
Both playback buttons now show only a large play/pause symbol. Play is a drawn triangle and pause is two solid vertical bars, not a Roman-numeral/font glyph; both use sharp 2x icons. Six transport checks pass after the icon correction. Silver is edited
playback; purple is original. Clicking the active button pauses, clicking it again
resumes, and clicking the other switches audition and plays. Original bypasses
processing but now obeys the current IN/OUT trim, including wrapped and equal
endpoints. Moving bounds during original audition updates its buffer smoothly;
its source-time playhead and scrubbing use that same trim mapping. The processed
waveform stays unchanged when switching auditions. Space still controls whichever
version is active. User Refresh installs the changes without restarting the app.

**November 4 — hiss cleanup (current default):** Clean now defaults to
**Hiss + gaps**, a noise-profile FFT denoiser followed by a stereo-linked gate.
It learns from a quiet half-second of the full source, removes up to24dB of hiss
without makeup gain, then mutes confident quiet gaps with15ms look-ahead,
100ms hold and80ms release. Native FFmpeg's25ms overlap-add delay and endings are
explicitly compensated. At100%, deliberately zero gaps stay zero through final
PCM dither; lower Amount values blend original noise back in. **Hiss only** skips
the gate for ambience/quiet tails; **Voice / Clear** retains the previous preset
and its reusable worker/cache. Clean is still OFF and Amount100 on a new sound.

For difficult material, set IN/OUT around at least0.1s of noise alone and click
**Learn noise**, then restore the trim you want to export. The learned range stays
attached to that source/edit; **Use auto** clears it. Wrapped noise selections
work too. New source / Reset all clears the profile and restores Hiss + gaps;
Refresh and recipes preserve the method/profile. Auto requires >=10dB level
contrast: sustained tones/ambience with no credible quiet region are left alone,
with a message to learn noise manually. No automatic classifier can know which
quiet material the user intends to keep; Hiss only avoids gating desired tails.

On the supplied `whistle follow.wav`, the3.1–3.9s quiet interval changed from
about-63.87dBFS to exact digital zero; Clear strong previously reduced it only
0.57dB. The2.1–2.4s whistle RMS changed-0.00184dB. Whole-file render measured
0.406s after warm-up (first prototype3.641s),19.678s/944555frames retained.
Saved mono48kHz/16-bit audition: `Documents/Sounds Mixed/whistle follow_clean_hiss.wav`.
32 focused checks across noise cleanup, Clear, transport and hot refresh pass;
known-tone/impulse tests cover8/44.1/48/96kHz, stereo linking, cancel, exact gap
silence, strength blending, wrap and profile reset/restore. Evidence and UI
captures: `Saved/Diagnostics/SoundStudio20261104/noise-clean/`.

Research: [Audacity profiling](https://www.audacityteam.org/manual/effects/noise-removal-and-repair/noise-reduction/),
[Audacity gating](https://manual.audacityteam.org/man/noise_gate.html),
[FFmpeg afftdn](https://ffmpeg.org/ffmpeg-filters.html#afftdn),
[iZotope spectral noise profiling](https://downloads.izotope.com/docs/rx6/34-spectral-de-noise/index.html),
and [Clear's voice-separation scope](https://antinodeaudio.com/clear).
No speech-model download, licensing change or original-file mutation.

**November 4 — loop seam de-click:** the saved whistle edit (IN1.695s,
OUT4.028s, Hiss only, polish100%, compression22%) had a0.0015564 full-scale
sample jump when its end reconnected to its beginning. The callback copied the
selection exactly, including this hard seam; it did not drop/repeat frames.
Loop monitoring now blends at most3ms on each side into a shared endpoint with
smoothstep weights. The exact sample count, loop period, trim/source mapping and
unmodified middle remain intact. The bridge is stereo-linked and cannot increase
peaks. It is only in playback: source/render/export arrays and fade controls are
unchanged; non-loop playback remains exact. Very short clips use a proportionally
smaller bridge, and constant/matching edges are unchanged. Internal wrapped-source
joins remain part of the rendered sound; this fix targets OUT→IN repetition.

17 callback/transport checks passed (including arbitrary callback sizes and tiny
clips); the real saved clip's repeat jump becomes0, source bytes remain equal,
and a muted10-second device run stayed active with no underflow. This establishes
a seam-click mechanism, not proof that every intermittent pop has the same cause.
Evidence: `Saved/Diagnostics/SoundStudio20261104/loop-pop/`. User Refresh installs;
the running user app was not restarted or modified during diagnosis.

**November 4 — local Beautify:** an always-visible **Beautify** slider sits directly
to the right of Gain, with its own reset arrow. Off/0% bypasses its processing
exactly; new clips and Reset all restore Off. Its amount is saved in recipes and
survives in-place Refresh. The current waveform, preview and generated WAV all use
the same result. Editing it keeps the device stream and transport position; original
audition still bypasses the edit. Click the user's Refresh app to load the change.

This is an original conventional DSP chain, not sonible smart:chain or its AI:

- Adaptive spectral resonance smoothing: a shared, phase-preserving spectral mask
  reduces prominent narrow peaks by at most 3 dB, focused on 1–16 kHz. Dominantly
  tonal frames are protected from being mistaken for harsh broadband material.
- Gentle warmth: 18% saturation residual at 8x oversampling, using linked-channel
  drive to retain stereo balance. Only the harmonic residual is resampled.
- Body: 35% parallel compression, 1.6:1 ratio, 18 ms attack/120 ms release, with a
  maximum 4 dB reduction in the compressed branch.
- Definition: at most 0.75 dB of transient emphasis, followed by active-signal RMS
  compensation (up to ±3 dB). A 2 dB peak-increase cap takes priority over exact
  matching on extreme material; existing final peak protection still applies.

The amount blends a cached full-strength target with the time-aligned dry signal.
Gain and the volume envelope run afterward, so level compensation does not undo
them. Cache keys include upstream effects; source changes clear the cache. This
adds no dependency, paid plugin, upload or model download. Clean remains the tool
for removing noise; Beautify is deliberately restrained finishing, not guaranteed
restoration of a poor recording. Level compensation uses RMS, not a LUFS meter.

On `whistle follow.wav` (19.678 s), mono48kHz/16-bit renders took 0.805 s for the
first target and 0.178–0.188 s for subsequent amount changes, including export
preparation/metrics but excluding the UI scheduler and graph analysis. Full-strength
RMS changed by less than 0.001 dB and peak by +0.257 dB. Off matched the previous
render exactly; source bytes were unchanged. All487,937 zero frames from the
float Hiss + gaps result stayed zero after Beautify and PCM export. Initial imports,
longer clips and upstream changes can cost more; cached targets fit within the
existing128MiB render-cache budget.

35 focused checks pass across Beautify, hot refresh, transport keys and playback
transitions. Signal tests cover8/24/44.1/48/96kHz, exact gaps/timing, stereo balance,
reduced saturation aliasing, cancellation, cache invalidation and a neutral bypass.
An isolated UI test covers live playback, original audition, export/recipe parity,
Refresh, individual/global reset and source reload. Both1280×800 and1520×970 layouts
were inspected; all eight effect labels remain readable. Evidence and screenshots:
`Saved/Diagnostics/SoundStudio20261104/beautify/`. The production window was not
refreshed, restarted or otherwise operated during this work.

Research covered ordinary/automatic tonal EQ, dynamic EQ and resonance suppression,
compression/parallel compression, saturation/excitation, transient shaping, noise
reduction and gating, level riding, limiting and automatic output compensation.
The four bounded stages above suit varied mono game SFX without imposing a music
mastering curve. Existing Clean/EQ/compression/peak controls cover the related
tasks; spatial widening and automatic reverb are not part of Beautify.

Primary references:
[sonible's chain modules](https://www.sonible.com/smartchain/),
[soothe resonance processing](https://oeksound.com/manuals/soothe3/),
[Voxengo spectral balancing](https://www.voxengo.com/product/teote/),
[FabFilter dynamic EQ](https://www.fabfilter.com/help/pro-q/using/dynamic-eq),
[parallel compression](https://www.fabfilter.com/help/pro-c/using/timecontrols),
[Saturn oversampling](https://www.fabfilter.com/downloads/pdf/help/ffsaturn-manual.pdf),
[transient shaping](https://ww2.image-line.com/fl-studio-learning/fl-studio-online-manual/html/plugins/Transmitter.htm)
and [output-level compensation](https://www.fabfilter.com/help/pro-q/using/output).
These inform the techniques, not a claim of algorithmic equivalence to those products.

**November 4 — typing shortcut exception:** while an editable text or numeric
field has focus (including filenames, folder searches and owned rename dialogs),
Space types normally and Left/Right move the caret. Native QWindow dispatch has
the same exception. On buttons, sliders and other non-text controls, Space still
exclusively plays/pauses and arrows seek0.25s; focused Clean/Generate/Reset buttons
cannot steal it. This supersedes the earlier unconditional text-field interception.
User Refresh installs the change.

## Workflow

1. Default source: `C:/Users/singerie/Documents/Sounds`. Subfolders are included.
   Choose a different folder, filter names, or drag one WAV into the app.
   Both source and saved-mix lists sort by file creation date, oldest first;
   equal timestamps use the relative filename as a stable tie-breaker.
2. Select a source WAV. The main canvas shows a logarithmic frequency spectrum
   and the actual processed waveform. Frequencies follow a continuous colour map
   from warm bass colours through green, cyan and violet highs. The waveform is
   coloured by local spectral centroid. The dashed spectrum is the original.
   Click/drag a point on the spectrum to choose a band, frequency and gain;
   mouse wheel adjusts its Q width. Double-click resets that band. The white EQ
   response uses the right-hand gain scale; spectral levels use the left scale.
   The **L** handle holds its gain at every frequency to its left; **H** does
   the same to its right. Their curves never climb back toward neutral outside
   the handles. Every band now reaches **CUT** by dragging its point to the bottom
   or its slider fully left; numeric gain also supports CUT. For L/H this zeros
   the outer range; for middle bands 2–4 it places a full cut at the selected
   centre frequency, with attenuation around it controlled by Q. Middle bands
   support the full negative range, removing the old −12 dB limit. Near the
   neutral line, dragging snaps to exactly **0 dB**. Double-click restores neutral.
   Outer Q controls the smooth transition toward the centre, without resonance.
3. The EQ curve updates immediately as sliders move. Audio rendering starts
   within a 25 ms scheduling window and continues during dragging, including
   gain, normalization and peak protection. A completed intermediate
   preview may play while the newest setting renders, but controls and the EQ
   curve always show your latest edit. Source changes discard obsolete work.
   Playback continues without stopping or resetting the device. **Play original**
   is a purple action button: it starts/resumes the untouched source immediately,
   including its full length, rate and channels. It has no checked/toggled state;
   repeated clicks keep original audio playing. The main button reads **Play edit**
   during original audition and returns to processed playback when clicked.
   Space pauses/resumes whichever version is playing. Switching versions preserves
   the source position and uses the existing stream when already playing. The
   waveform always displays the current edit: auditioning original never changes
   its samples, channel layout or scale. The spectrum follows the audible version.
   Your settings and exports are unchanged. During playback the spectrum
   measures a short window at the audible position. The waveform initially shows
   the whole clip. Play, Pause and Stop preserve its current zoom and position;
   only mouse-wheel zoom changes the scale. When zoomed in, playback follows at
   the right edge once the playhead reaches the visible window. Waveform timestamps
   and the trim bar stay on the full source timeline: moving IN/OUT never rebases
   or shrinks the waveform. The trim bar has a red playback line for both original
   and processed audio, with speed/reverse/wrap mapping. Retained samples stay
   bright; excluded sections are greyed out on both waveform and trim strip.
   Click and drag the
   waveform to scrub; holding near either edge scrolls the time window, including
   while paused. The time mapping stays fixed during a drag except for this edge
   scrolling. Mouse wheel over the waveform stretches/compresses the time view
   around the pointer (20 ms to the whole clip); it never changes sound duration,
   pitch or the fixed64x amplitude scale. These gestures work in all three views
   and with original bypass. Playing seeks use the existing device callback;
   paused seeks remain paused. Loading a new sound or Reset all restores the
   whole-clip view. Preview and export share
   the rendered samples; bypassed
   source-rate changes are resampled only for monitoring on the running device.
4. Edit **Save as**, then press Enter in that field or click **Generate WAV**. Default target:
   `C:/Users/singerie/Documents/Sounds Mixed`. Both folders have Choose, Refresh
   and Show in Explorer controls. Existing filenames receive `_002`, `_003`, etc.
5. Double-click a target WAV to remix it. Every successfully loaded sound resets
   processing, trim, filename and bypass to defaults, preserving the current Loop setting.
   Folder choices persist. Failed loads leave the existing edit intact.

Drag IN / OUT on the small source strip to trim. They can cross: playback starts
at IN, reaches the source end, wraps to its beginning and finishes at OUT.
The bounds are now 1.5x thicker (9px grips). Only a direct grab near a bound
changes it; clicking/dragging elsewhere on the trim bar seeks playback through
the full source timeline. Crossing a bound during a seek never turns into a
trim edit. This uses the same original/processed/wrapped mapping as waveform
scrubbing and preserves paused/playing state. Excluded positions seek to the
nearest retained boundary when effects/trim are active.
OUT can be exactly zero. Equal handles mean one full revolution starting at IN.
For ordinary trims, both outer sections are greyed out. For wrapped trims, the
middle section between OUT and IN is greyed out; equal endpoints retain the whole
source. The red playhead wraps at the source end, then reaches OUT. Trim edits
retain the current source playback position if it is still included; otherwise
playback snaps to the nearest selection boundary without moving the viewport.
Reverb tails hold the source marker at the endpoint. Granular audio is explicitly
shown as selection progress, since scattered grains have no single source position.
Rendered amplitude remains visible at source coordinates; excluded audio remains
visible as a dim source waveform. No fade or crossfade is added to exported samples at the internal source wrap;
the original samples retain their order. Playback-only repeat seam smoothing is
described above; exporting a seamless loop still requires suitable boundaries
or an explicit fade/crossfade.
The **Trim / extra effects**
dialog contains numeric trims, low cut, noise reduction, room size, reverse,
formant preservation and precise EQ widths. Fade, speed, reverb, polish, compression and gain
sliders remain beneath the audio canvas. Pitch is always at its side.

### Volume and pitch envelopes

Switch between **EQ / Volume / Pitch** above the viewport. Switching views keeps
all three curves active and preserves their settings. Each has five sliders and
five points. Volume ranges from silence to 200%, with **100% neutral**; pitch
sliders and graph span **−3.43 to +3.43 semitones**, with **0 st neutral**.
Numeric fields retain the wider ±24st range for existing edits. The time fields locate
points as a percentage of the finished clip. Drag a point horizontally for time
and vertically for value; the first and last points stay at the endpoints.
Smooth interpolation avoids overshoot between points.

Use the **↺** button beside each slider, or double-click a slider/point, to reset
its value and incoming curvature. EQ reset arrows also restore that band's frequency and Q.
Mouse wheel on envelope sliders/points bends the incoming segment; EQ wheels change Q.
**Reset view** resets only the selected curve, including its point positions.
The red **Reset all** clears all processing, envelope positions, grains/pattern,
trim, output name, loop/bypass options, stored sequence and join settings,
returning to the loaded source and EQ view. Folder locations and source files
are retained. Loading another sound also resets its processing.
Volume and pitch envelopes cover the
whole processed output, including any reverb tail. Pitch automation retains its
duration and stereo relationship using the local Rubber Band Finer R3 engine.
Neutral envelopes bypass processing exactly. The curves update immediately;
audio swaps in when rendering finishes, retaining playing/paused state and time.
Pitch automation and dense grains can need a few seconds; they do not interrupt
the existing playback stream while rendering.

### Clean: the selected Clear strong preset

Recovered from the chat **Clean latest Bandicam audio**
(`01a1942d-495c-7842-9427-adc5faf0ee25`) and its retained processing scripts in
`C:/Users/singerie/Documents/Bandicam/Audio Cleanup 2026-10-31/`.
The user chose `08_Clear_strong.wav`: Antinode Clear, ambience **−24 dB**, voice
reverb **−12 dB**, voice **0 dB**, Eco off, default linked/mono processing.
This uses that installed VST3 processor, not the separate FFmpeg noise-reduction
effect. Clean targets voice noise and room reverb; audition it carefully on other
game sounds and nonverbal textures.

As in the comparison, input is temporarily levelled to −3 dBFS for Clear, and the
result is matched over source-active 10 ms blocks with a −1.5 dBFS matching ceiling.
The temporary input gain is then undone: the studio does **not** add the old
comparison's +18.58 dB listening boost. The existing final mono/48 kHz/16-bit
conversion, chosen effects and peak safety remain in place.

Clear processes the complete source before trims, reverse, grains and other
effects. A full-strength result is cached within the existing 128 MiB limit;
changing Amount, trim or EQ reuses it while cached. Playback continues during
processing. Turning Clean off or using Reset all cancels an unfinished pass.
The plugin runs in a hidden isolated child process so cancellation and plugin
failures cannot take down the studio. Missing/failed plugin errors appear in the
top bar; there is no silent substitution with another cleaner.

The previous installation was the **Clear trial**. Its licensing is unchanged:
[Antinode states that unactivated trials add noise every 60 seconds](https://antinodeaudio.com/clear-download).
The app does not activate, purchase, suppress trial noise or reset the plugin
between audio chunks. One continuous pass covers the full source, including any
trial behavior. Activate the plugin normally for unrestricted exports.

### Granular synthesis

The top **Granular** button enables the effect and reveals its controls. Clicking
it while its controls are visible disables it. If Crossfade covers an active
grain panel, clicking Granular reopens it; a second click disables it.
It is off by default. **New pattern** changes the random seed; the same settings
and seed recreate the same grain pattern in preview and export.

| Control | Meaning |
| --- | --- |
| Size, 10–250 ms | Grain duration: short for fine texture, longer for recognizable fragments. |
| Density, 1–12× | Number of overlapping grains; higher values make a fuller cloud and take more work. |
| Position, 0–100% | Starting position in the trimmed source; the scan wraps. |
| Scatter, 0–100% | Random source-position spread around that scan. |
| Freeze position | Hold the scan at Position while Scatter can still explore around it. |
| Pitch spread, 0–12 st | Random up/down pitch range per grain. |
| Reverse chance, 0–100% | Probability that an individual grain plays backwards. |
| Length, 25–400% | Output duration relative to the trimmed source. |

Grains use Hann windows, overlap normalization, linked source channels and
band-limited interpolation. The default scan uses an 8× polyphase lookup;
upward pitch shifts use a rate-dependent sinc filter to reduce aliasing. These
choices improve continuity but cannot make every grain size/pitch combination
transparent. The controls are for texture design. Output is bounded to 256 MiB
and 60,000 grains per render. Volume envelopes, EQ and the other effects remain
available for shaping the result.

### Stitch clips and crossfade

Click **Crossfade** in the header. **Add source / Add mix** inserts the selected
WAV, or opens a file chooser when its browser is hidden. **Add current edit** adds
a snapshot of the sound you were editing, including its effects. Select a
sequence item, use the arrows to reorder it, or Remove it. Each item after the
first has an incoming crossfade, adjustable from zero to 10,000 ms.

**Equal gain** keeps identical overlapping material at its original level.
**Equal power** better maintains energy for unrelated clips, but correlated
material can rise in level. Automatic overload protection prevents clipping.
Effective overlap is capped at half of each neighbour, preserving short middle
clips and preventing three-way overlaps. Markers show the resulting joins on an
untrimmed sequence. The first clip sets the working sample rate; other clips are
resampled locally, and mono clips are duplicated if the sequence needs stereo.

The combined sequence becomes one editable sound: EQ, envelopes, grains and
normal export controls apply to it. Sequence edits rebuild without stopping
playback. Clicking **Crossfade** again while its panel is visible restores the
single-sound edit; switching again keeps the sequence. If grains cover the panel,
the first click reopens it. Up to 32 clips are supported within the memory limit.
Sequence generation checks every constituent source hash and records the clip
settings and joins in its recipe. Refresh app preserves the sequence and edit.

### Repeated generation and renaming

Generate repeatedly from one loaded sound after changing its settings; the
loaded source stays in place and filenames are numbered to prevent overwrites. If a name already ends in a number, collisions increment that number: `whistle follow 2` tries `whistle follow 3`, `4`, and so on until the first free WAV/recipe slot. Leading zero padding is preserved. Unnumbered names retain the existing `_002` convention.
Each Generate click saves one clip, without stopping ongoing playback. Change
settings or click New pattern to create another variation, then Generate again.
Repeated clicks with unchanged settings make identical copies with unique names.
The previous automatic batch/variation controls are removed at the user's request.

**Rename selected** works in both source and mix browsers. It renames the WAV and
its accompanying recipe without changing the audio samples, rejects collisions,
and updates loaded/sequence references. Generation itself never renames sources.

**Compression** runs from **Off** (0%) to 100%. Dragging updates the sound and
waveform during playback, without stopping, seeking or waiting for release.
It reduces loud/quiet differences with a shared stereo gain envelope. The threshold
follows the clip's peak, so quiet assets respond too. No automatic makeup gain is
added; use Gain to adjust the final level. Off bypasses the compressor entirely,
preserving the original samples. New sounds and Reset restore Off; app refresh
retains the current amount. Play original bypasses compression along with the
other effects. Saved WAVs and recipes include the chosen amount.

The view is fixed at **64×**, and playback volume is **100%**. The View and Listen
controls and all hover popups are removed. Waveforms exceeding the magnified
view are visually cropped; this does not imply clipping in the audio itself.

Defaults are neutral: zero fades, flat EQ, unchanged pitch/speed/channels,
flat neutral volume/pitch envelopes, and granular synthesis off.
No reverb, polish, compression, denoise or normalization is enabled by default.
The studio now always prepares **48 kHz, mono, 16-bit PCM WAV**, with high-precision
resampling and TPDF dither at final quantization. These fixed output choices
supersede the old source-format default. Stereo is averaged to mono; compare the
original when phase cancellation matters. There is no universal "AAA" format;
this profile targets direct Unreal import using Epic's recommended bit depth.

Automatic overload protection is always enabled in the studio. When the
estimated true peak reaches full scale, it lowers the whole clip to approximately
−1 dBTP, preserving its dynamics. The header reports the reduction. Below full
scale it leaves level alone. **Protect peaks** remains an optional stricter
−1 dBTP ceiling even for signals that have not reached full scale. The old
integer-clipping popup and blocked preview are gone: both playback and export
use the protected samples. Other errors appear in the header, without a modal
warning popup. Source files are never processed in place.

**Loop is on by default. Space pauses/resumes; Left/Right seek by 0.25 seconds.**
These keys take precedence everywhere in the studio, including text fields,
sliders, lists, Clean/Generate/Reset buttons and the details dialog. Native-window
and widget key events are both intercepted, including shortcut overrides and
key releases. Holding Space toggles only once; it never activates the focused
effect/button. To put spaces into a filename, paste the
name. Seek preserves paused/playing state. The single Play button starts, pauses
or resumes the edit; when listening to original, it returns to the edit. The
purple Play original button directly starts/resumes original audio. Stop returns to the start.
Changing a setting while paused updates the buffer and retains the position.
Every effect slider has a reset arrow; double-click also resets it.
Ctrl+Enter generates a WAV.

**Refresh app** at the bottom left now reloads local Python code and rebuilds
controls **inside the same native window/process**, preserving the taskbar entry.
It keeps the loaded WAV, settings, envelope view, grain pattern, in-memory stitched
sequence, filename, folder filters/selection, splitter layout, waveform zoom,
playback position and paused/playing state. Playing audio briefly pauses during
the UI swap and resumes at the saved position. Completed previews are reused
unless DSP code/settings changed; new DSP code invalidates the render cache.
Disposable previews are cancelled; file jobs finish before the swap. Syntax/load
errors leave the old UI active, and failed UI rebuilds roll back. A small recovery
snapshot is saved; normal Refresh does not relaunch the executable or release
the single-instance lock. One final old-style refresh is needed to install this
handler into versions that are already running. Normal launches and selecting
another sound still use fresh defaults; the recovery snapshot is not automatically
applied on an ordinary launch.

Files are never overwritten. A `.recipe.json` records settings, UTC creation time,
source and output SHA-256, export format and measured levels beside each WAV.
The recipe is a provenance record; selecting a saved WAV deliberately starts fresh
instead of reapplying its previous processing. Source changes after loading are
detected before saving. WAV publication is atomic, with collision-safe naming.

## Audio decisions and research

The following sources were consulted before implementation and during verification.
Defaults are deliberately modest, suitable for editing game assets without forcing
everything to the same loudness. These are design choices, not a claim that one
preset improves every recording.

| Topic | Research and implementation |
| --- | --- |
| Unreal delivery | [Epic's audio-import documentation](https://dev.epicgames.com/documentation/unreal-engine/importing-audio-files?lang=en-US), checked November 3, documents internal 16-bit conversion and recommends 16-bit import because its 24-bit conversion does not dither. The studio fixes output at 48 kHz mono, dithered 16-bit PCM. The page describes import, not every platform's final runtime codec. |
| Working precision | Processing is floating point; quantization happens once at final output. Processed integer export adds TPDF dither; a neutral same-format copy does not add noise. [Audacity's quality guidance](https://manual.audacityteam.org/man/quality_preferences.html) describes dither for reduced-bit-depth conversion. Upsampling does not invent detail missing from the source. |
| Pitch and speed | [Rubber Band integration guidance](https://breakfastquay.com/rubberband/integration.html) recommends offline processing, the Finer engine, linked channels and high-quality pitch mode. Implemented through [Pedalboard time_stretch](https://spotify.github.io/pedalboard/reference/pedalboard.html#pedalboard.time_stretch): two-pass offline R3, stereo together, independent pitch/speed, optional vocal formant preservation. |
| Pitch automation | The official [Rubber Band R3 CLI](https://github.com/breakfastquay/rubberband/blob/default/main/main.cpp) supports sample-position pitch maps. The studio supplies a smoothed map every 256 input frames, linked stereo and optional formant preservation, with silence padding and exact duration cropping. Neutral automation bypasses it. |
| Granular synthesis | [Csound's partikkel reference](https://csound.com/docs/manual/partikkel.html) describes grain envelopes, duration/density, source positions, pitch and channel distribution. The studio implements its own seeded Hann overlap-add engine with these controls, gain normalization and band-limited sampling. It does not embed Csound. |
| Crossfades | [Audacity's crossfade guidance](https://manual.audacityteam.org/man/crossfade_tracks.html) explains equal-gain and equal-power curves and their level differences. Both are available; equal gain is the conservative default, with overlap bounded by the adjacent clip lengths. |
| Dynamics and peaks | No automatic loudness boosting or compression by default. Optional peak normalization is explicitly different from perceived-loudness normalization; [Audacity explains that distinction](https://www.audacityteam.org/manual/effects/volume-and-compression/loudness-normalisation/). 4× polyphase estimated true-peak protection lowers the entire clip if necessary, preserving dynamics. The target is −1 dBTP with a 0.05 dB quantization margin. This is an estimate, not a certified BS.1770 meter or a final-game loudness specification. Mix and audition assets in the game as well. |
| Edits and tails | Optional smooth fades reduce edge discontinuities; both default to zero at the user’s request. Fade times are output milliseconds, after pitch/speed. They shape the dry clip before reverb; a rendered reverb tail is retained and its final edge tapered. Reverb defaults off because the game may add environmental reverb itself. |
| Noise reduction | [Audacity's noise-reduction guidance](https://www.audacityteam.org/manual/effects/noise-removal-and-repair/noise-reduction/) describes steady-noise reduction and the artifacts caused by excessive filtering. The app uses optional [FFmpeg afftdn](https://ffmpeg.org/ffmpeg-filters.html#afftdn), a manual noise-floor estimate, modest 0–12 dB range and smoothing. It defaults off. Its overlap-add latency and tail are explicitly compensated; tests include 1 ms clips. This is not a learned noise-profile or voice-isolation tool. |
| A local “beauty filter” | [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) offers local 48 kHz **speech** enhancement. Applying a speech model to arbitrary impacts, monsters or ambience risks removing wanted material, so no speech model is installed. **Gentle polish** provides a local, optional low-mid reduction, slight air shelf and gentle slow-attack compression. It does not reconstruct missing detail. |
| Resampling | High-precision SoX resampling through FFmpeg (`soxr`, 28-bit precision). Native source rate is kept during effects and converted once if needed. |
| Channels | Mono output is fixed at the user's request. Stereo sources are averaged and can cancel out-of-phase material; Play original retains the untouched source for comparison. Choose spatialization and final game compression settings in Unreal separately. |

Signal path: optional cached Clear strong cleanup/blend → wrapped trim → optional reverse/channel conversion → optional granular synthesis → offline pitch/speed →
optional noise reduction → high-pass/EQ → optional polish → smooth dry fades →
optional reverb with tail → optional pitch envelope → optional compression →
volume envelope → gain → resample → optional peak normalization →
peak protection → optional integer dither/quantization → WAV.

The compression control uses the existing local
[Pedalboard compressor](https://spotify.github.io/pedalboard/reference/pedalboard.html#pedalboard.Compressor)
on a mono detector formed from the maximum absolute channel level, applying its
gain reduction equally to both channels. Amount maps the threshold from 0 to
30 dB below the clip peak and ratio from 1:1 to 8:1, with 10 ms attack and
120 ms release. These are studio design choices. Only the detector is normalized;
the audio receives downward gain only. Compression follows the cached wet effects,
so moving its slider reuses existing pitch, EQ, polish and reverb processing.

Peak normalization boosts by at most 24 dB, leaves digital silence alone and is off
by default. Studio output automatically reduces overloads. The reusable engine
still supports source/float/stereo formats and explicit rejection of unsafe
integer exports for callers that do not enable automatic protection.
Listening volume does not alter exports. Strong pitch shifts and denoising can
still introduce audible artifacts; compare them with the original.

## Installation and identity

Source: `Labs/SoundStudio`. `studio_layout.py` builds the compact native UI;
`visual_audio.py` calculates measured audio views and the matching EQ response.
`creative_tools.py` manages envelope controls, grains, renaming and
sequences; `envelope_display.py` draws the five-point automation views.
`creative_audio.py` contains their audio processing and file operations.
`clean_audio.py` hosts the exact Clear preset in an isolated process, restores
input level and supports the cached dry/clean blend. Pedalboard compensates the
plugin's reported latency; half a second of trailing silence flushes clip endings.
Unsupported Clear rates are converted locally to 48 kHz and back before blending,
retaining the source frame count.
Outer ranges use a shared smooth frequency mask and padded, channel-wise
[SciPy real FFT processing](https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.rfft.html).
The response is zero-phase, preserves duration/sample alignment and uses two
seconds of silence on each side to avoid joining the clip boundaries. Like other
zero-phase filters it can introduce pre-ringing on sharp transients. CUT sets
stopband mask coefficients to exactly zero; finite-clip/window leakage and
integer-export dither can still produce a residual spectrum noise floor.
The middle three bands and low cut now run in-process through
[SciPy second-order sections](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html),
using the same RBJ coefficients with float64 filter state. Tests compare against
FFmpeg’s explicit float64 reference. No temporary WAVs or FFmpeg startup are
needed for EQ; FFmpeg remains in use for denoise and SoX resampling.
Middle-band CUT uses notch zeros at the selected centre and keeps the deepest
finite bell's poles, avoiding a sudden width change on the last slider step.
Both graph and audio share these coefficients; the graph samples exact band
centres so deep cuts are visible. This extends the bell/notch forms in the
[W3C Audio EQ Cookbook](https://www.w3.org/TR/audio-eq-cookbook/).

A worker-owned 128 MiB cache reuses unchanged pitch/speed/denoise preparation and
wet audio before final gain/output processing. Cached arrays are copied before
mutation; source identity changes invalidate the cache. Pitch automation has an
additional cache stage, so volume/compression edits reuse the completed pitch
curve. Compression and volume automation run before output gain. Preview and export still
use the same DSP and final samples. Rubber Band stays in its high-quality offline
mode: a new pitch/speed value or a long file can still require a substantial render.
Audio is published before whole-file visualization analysis finishes. Spectrum
analysis uses batched FFTs with half-window overlap, and waveform envelopes use
vectorized reductions. The playback stream requests the device’s low-latency mode.

Live buffer publication is handled in `audio_player.py`. Trim changes map the
callback's next source sample into the new selection at the moment of publication,
not from an older GUI/DAC position. A10ms smooth equal-gain preview crossfade
prevents discontinuous buffer changes from clicking. Incoming drag updates coalesce
until the current fade finishes; they cannot restart it halfway through. This
affects monitoring only: source files, rendered/exported samples, trim boundaries
and zero-default fades remain unchanged. Paused remaps stay paused; source/render
timelines travel with callback buffers and audible-position anchors.

November4 original-action/trim-transition verification:67 targeted checks pass.
They cover unchanged waveform arrays during original audition, direct play/resume,
Space priority, callback-accurate delayed/wrapped trim remapping, bounded smooth
buffer transitions, resampling while paused, export integrity and in-place refresh.
A muted real-device stress run applied16 rapid bounds changes to a20s clip using
the same stream, with no reported underrun and the latest trim applied. Receipt:
`Saved/Diagnostics/SoundStudio20261104/trim-transitions/device-stress.json`.

Measured on the 6.08-second fireplace WAV: repeated EQ changes with pitch already
set fell from roughly 1.3–1.4 seconds of audio processing to 76–80 ms. The tested
slider-to-audible updates were about 0.19–0.29 seconds including UI/device latency,
with pitch and reverb combinations. Curve settings changed in 0.3 ms; screen
painting follows the Qt event loop. The actual device buffer was 91 ms and reported
no underruns during the benchmark. These are local measurements, not latency
promises for other devices or clip lengths. Receipts: `performance-before.json`,
`performance-after.json`, and `performance-ui.json` in the diagnostics directory.
October 24 compression check on the same WAV: slider-to-device updates took
0.21–0.28 seconds, including with pitch/reverb already enabled; no underruns.
The audio path was exercised at zero monitor gain. Layouts at 1280 and 1520 pixels
were inspected. Receipts: `Saved/Diagnostics/SoundStudio20261024/compression-*`.
Dedicated Python environment:
`Saved/SoundStudio/env`; other Python environments are not modified.

Run `Labs/SoundStudio/install.ps1` to repair/install. It uses the existing Stepper
Python 3.10 to create a separate venv, installs pinned requirements, records the
existing system FFmpeg path in ignored `runtime.json`, installs the official
Rubber Band 4.0 Windows CLI privately under `Saved/SoundStudio/tools`, renders the SVG icon into
multi-resolution ICO and creates the desktop shortcut. Internet is needed for a
fresh dependency installation; normal operation is offline.

`install_audio_tools.py` also installs/repairs just the private pitch-map CLI,
without changing the desktop shortcut. Its official archive is pinned by SHA-256;
the extracted release retains its upstream license. `runtime.json` records its
`rubberband` executable path alongside `ffmpeg`. No global PATH changes are made.

Clean uses the existing `%CommonProgramFiles%/VST3/Clear.vst3` installation.
An optional `clear_plugin` path in `runtime.json` overrides that location.
Clear is a separate proprietary dependency with its own activation; the studio
installer does not download, activate or bundle it. All other editing works
without Clear installed.

The desktop shortcut and running process share AppUserModelID
`Prophecy.SoundStudio.Desktop.1`; Qt sets both small and large window icons.
This follows [Microsoft's AppUserModelID guidance](https://learn.microsoft.com/en-us/windows/win32/shell/appids).
A per-user lock prevents duplicate studio instances; a second launch raises the
existing window. No persistent taskbar helper is used.

User preferences, logs and the current window/identity receipt are in
`%LOCALAPPDATA%/ProphecySoundStudio`. Only the source/target folder selections are
persisted. Editing settings are intentionally not restored across sounds/sessions.

The app has no web server, listener, cloud dependency or runtime telemetry. The
playback redraw timer stops when playback pauses or stops. Closing during work requests
cancellation and waits for the current DSP stage to return before closing safely.

## Verification and limits

Run with the dedicated environment:

```powershell
& Saved/SoundStudio/env/Scripts/python.exe -m pip install pytest
& Saved/SoundStudio/env/Scripts/python.exe -m pytest Labs/SoundStudio -q
```

**84 tests passed on November 3, 2026 (200.63 seconds).** The original 51 checks cover neutral sample equality in the engine,
exact trim, independently measured pitch/speed and duration, fades and reverb
tails, EQ/noise/resampling, short-transient latency, mono/stereo conversion,
16/24/float export, preview/export equality, dither/peak safety, unique filenames,
source hashes, source-change rejection, invalid input, cancellation, and the actual
Qt selection → edit → renamed export → double-click remix → reset workflow,
mouse-targeted EQ agreement with the actual filter, automatic normalization and
peak-protection displays, final latest-edit ordering during rapid edits, sample-exact
neutral defaults, local FFT/waveform movement, tooltip suppression, keyboard focus
priority, pause/seek/loop, continuous stream identity during EQ/rate/channel edits,
monotonic outer cuts, measured stopband/passband gain, true-zero combined cuts,
mouse access to CUT and exact neutral, refresh restoration with pending processing,
and single-button playback with original bypass, retained edits and uninterrupted
switching while playing or paused. New checks verify EQ against a float64 reference,
cached/uncached sample equality, pitch reuse and invalidation, bounded cache memory,
and delivered audio updates while a slider remains held down. Middle-band checks
measure −24 dB, deepest finite gain and CUT against the graph and rendered tones,
check the smooth last step, and drag all five sliders/graph handles to CUT and
back to neutral. Compression checks cover reduced dynamic range, quiet-asset response,
linked stereo, silence/short clips, exact Off bypass, cached/fresh equality, export
samples/recipe, input validation, updates during dragging, waveform changes, paused
position retention, original bypass, refresh persistence and reset on another sound.
The creative-feature checks add exact wrapped trims including zero/equal handles,
neutral and zero volume automation, measured pitch-map frequency/duration and
short clips, seeded grains and alias suppression, both crossfade laws, mixed-rate
sequences, complete source provenance, collision-safe rename, repeated/manual
generation, five sliders per envelope view, graph/reset synchronization,
playback continuity and refresh restoration of envelopes/grains/sequences.
The simplification checks cover all reset arrows, complete workspace reset,
overload playback/export equality, fixed mono/48 kHz/16-bit output, repeated
generation without stopping playback, header-only messages and direct mode buttons.
The visual regression covers the fixed 64× source trim strip:
loud source peaks are clipped to that strip and cannot paint over the spectrum
or other controls. The pixel comparison accounts for Windows display scaling.
The running production app is left for the user's Refresh app button.
The earlier restart-based refresh smoke check confirmed a new PID, consumed session,
responsive window, matching taskbar identity and no startup errors.
Playback was exercised on the Windows output device at zero monitor gain; this is
device-path verification, not a claim of subjective listening evaluation.

November4 in-place refresh supersedes that restart path:58 targeted trim/navigation,
keyboard and refresh checks pass. Refresh covers repeated same-PID/same-HWND swaps,
stopped/paused/playing state, pending edits, sequences, legacy recovery snapshots,
file-job completion, actual changed source code, syntax failure and UI rollback.
Trim tests cover both playback modes and all three envelope views, crossing handles
during seeks, equal handles and direct bound dragging. A separate native visual
smoke check retained the same PID/HWND and0.400s paused position, completing in
1.719s on this machine. Before/after images and receipt:
`Saved/Diagnostics/SoundStudio20261104/hot-refresh/`.

Visual and identity receipts: `Saved/Diagnostics/SoundStudio20261022/`.
`redesign-fireplace*.png` and `redesign-verification.json` cover the user's actual
fireplace WAV: automatic normalization increased measured peak from 0.029602 to
0.469635, while its source SHA-256 stayed identical. The default +24 dB boost cap
explains why this very quiet source does not reach the requested −3 dBFS target.
The 1 ms through 100 ms denoise tests preserve the position of the last transient
to within one source sample. Pitch-only tests retain exact clip frame counts;
speed tests remain within one sample of intended duration.

November 3 captures and measurements: `Saved/Diagnostics/SoundStudio20261103/`.
EQ, volume, pitch, grains, stitching and batch layouts were inspected at 1520×970
and 1280×800. On a wrapped 4.08-second portion of the fireplace WAV, default grain
rendering improved from about 6.1 seconds to 0.8–1.3 seconds after the polyphase
lookup optimization. A pitch-envelope render including UI work took about 3.2
seconds under concurrent load. These are local observations, not real-time
latency guarantees. Playback continues on its previous buffer while those
expensive edits render. The original WAV's SHA-256 remained unchanged.

The later simplified interface is captured in the `simplified/` subdirectory:
all five envelope knobs, reset arrows, direct mode buttons, header warnings and
compact layouts. The standard canvas grew from 519 to 572 pixels high at
1520×970 after removing the footer/message rows. Playback and repeated generation
of an overloaded edit were verified on a muted Windows device; output was mono,
48 kHz, PCM16 and sample-identical to its protected preview. The source hash
remained unchanged.

Clean receipts: `Saved/Diagnostics/SoundStudio20261103/clean/`. Reprocessing the
selected Bandicam source matched the chosen Clear strong reference (after undoing
its listening boost) with correlation **0.999999982**, zero measured sample lag
and RMS error **1.08e−6**. The initial 12.77-second stereo cleanup took about
33–34 seconds including plugin startup on this machine; a cached 50% amount
change took 1.06 seconds in the real UI test. Both retained the playback stream.
Tests additionally cover exact zero/Off bypass, blend endpoints,
source-cache reuse across trims/EQ, reset/refresh, cancelled/missing processing,
continuous playback and preview/export equality. Original comparison files were
read only.

Supports mono/stereo WAVs at 8–192 kHz, up to 256 MB of decoded float32 samples.
Very short cuts may be too short for a meaningful pitch transform; processing
reports an error if Rubber Band produces no audio. Large folder scans run locally
and may take time; Refresh picks up external file additions. Recipes are metadata,
not reloadable project sessions. Stitch mode assembles an ordered sequence into
one editable sound; it is not a multitrack mixing DAW.

Dependencies keep their respective upstream licenses. Runtime wheels and FFmpeg
are installed locally, not vendored into the repository. The source and small
SVG/ICO assets are the maintainable deliverable; generated audio and test receipts
are outside the tracked application source.
