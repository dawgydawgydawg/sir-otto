# Numark NS7 (Serato style) for Mixxx 2.5 — v0.12

Original Numark NS7 (USB 15e4:0071), 2 decks. Linux needs the Ozzy driver: [`docs/linux-setup.md`](../../docs/linux-setup.md).

- `mapping/` — the mapping: `Numark NS7 (Serato style).midi.xml` + `Numark-NS7-Serato-style.js` (prefix `NS7S`). Copy both, and `../common/sir-otto-skin.js`, to `~/.mixxx/controllers/`.
- `tools/gen_xml.py` — generates the XML from the button tables (edit there, not in the XML).
- `test/test-mock.js` — fake Mixxx engine that behaves like 2.5 (speed per 23 ms buffer, position 15x/s, seeks a buffer late) + simulated platter: backspin/scratch accuracy, vinyl stop, every cue case, instant doubles. Exits 1 on failure.
- `test/replay.js` — feeds a real recording through the script.
- `reference/` — links to the MIDI tables and manuals it was built from, plus our own recordings ([`SOURCES.md`](reference/SOURCES.md)).

## What it does

**Platter, vinyl mode (default)** — the motor turns the platter at 33⅓; the track plays at its own tempo.
As soon as the platter is off motor speed (hand, nudge, scratch, backspin, start, stop) the track follows the
platter's measured speed every millisecond, with a slow correction towards the position the platter implies,
so scratching does not drift; held still, it settles exactly. Handovers are seamless (same speed both sides).
Mixxx reports the track position only 15x a second, so the script integrates it in between from the speed
it gave the engine, and after any jump (cue, hot cue, loop) waits for Mixxx to report the new position.
Speed comes from the NS7's own timing clock (2,822,400 Hz) per encoder step, calibrated on a real NS7:
1384.5 clock ticks per step at motor speed (the forum's 3600 steps/turn is 2 % off).

**Motor button** — off: CDJ style (platter nudges while playing, scrubs when stopped).

**Transport, Serato style**
- Play: vinyl start / vinyl stop (the start and stop time knobs set the motor's soft start/stop).
- Cue is the script's own (Mixxx's cue button would set a new cue point whenever the platter steers the deck):
  - playing, platter free: back to the cue point and stop (motor brakes);
  - playing, hand holding the platter: jump to the cue point and stay parked under the hand; let go = play from it;
  - paused at the cue (within 30 ms): play from it exactly while held, platter standing still; let go = back exactly;
    Play while holding = keeps playing and starts the motor;
  - paused elsewhere: sets the cue point there.
- Hot cues held on a paused deck: same preview as Cue.
- DELETE CUE: a press arms it for one hot cue, held it erases every hot cue pressed. Hot cue lights: white = stored, red while DELETE is armed.
- New hot cues get Serato DJ Pro's colour for their number (1 red, 2 orange, 3 blue, 4 yellow, 5 green, 6 pink,
  7 cyan, 8 purple); cues that come with a track keep their own colours. Turn off with `seratoCueColors`.
- Loops: mode button switches auto (1/2/4/8 beats) and manual (in / out / select / reloop); ½×, 2×, shift (moves the loop by its own length). SELECT steps through the track's saved loops.
- Pitch fader 14-bit with a small dead zone at 0 (light shows 0 %), range button 8/16/50 %, bend buttons. Keylock, sync (one tempo match per press), tap, reverse, bleep. TRACK buttons: next track / start of track, then previous track.

**Mixer** — 14-bit gain/EQ/faders/crossfader, cue fader (left deck 1, middle both, right deck 2), cue/master switch, master/booth/phones, VU meters (channel or master by the front switch), fader start, crossfader reverse, BPM meter (tempo of the two decks, as Numark describes it).

**Library, Serato style** — the selector starts in the crates; the knob scrolls the selected panel; pressing it
switches between crates and tracks; FWD = tracks, BACK = crates (in the crates: close sub-crate / go up);
CRATES jumps to the crates; LOAD A/B (twice quickly = instant doubles: copy the other deck's track and position);
LOAD PREPARE adds to the Auto DJ queue (Mixxx's Prepare). A single LOAD never replaces a playing track;
a double LOAD re-syncs a playing double.

## The map
[`docs/ns7-map.html`](docs/ns7-map.html) is a clickable drawing of the NS7: every control with the number Numark's manual
gives it, its name, and what this mapping does with it today. Download it and open it in a browser. What the
hardware taught us is in [`docs/how-the-ns7-works.md`](docs/how-the-ns7-works.md).

## Settings (top of the script)
`seratoCueColors`, `invertPitchFader`, `pitchDeadZone`, `pitchRanges`, `motorOnAtStart`, `loadOnlyWhenStopped`,
`TICKS_PER_COUNT` (per deck motor calibration), `FOLLOW_*`, `DRIFT_*`, `HOLD_GAIN`.

## Known gaps
- FILES and PREPARE: Mixxx has no control to open its "Computer" or Auto DJ view, so FILES enlarges the
  library and PREPARE moves the selector to the sidebar.
- The knob's push is assumed to be note 0x08 (not in the published tables) — confirm with a recording.
- 45 rpm is not used.

**Motor calibration** — every NS7 motor runs a little differently (one test deck was 1.7 % slow). Each deck
re-measures its own motor while the platter spins untouched (steady within 0.5 % for 3 s), so no setup is needed.

**Crossfader contour** — the contour knob sets Mixxx's crossfader curve: left = smooth blend, right = hard scratch cut.

## Test

    cd controllers/numark-ns7
    node test/test-mock.js mapping/Numark-NS7-Serato-style.js
    node test/replay.js mapping/Numark-NS7-Serato-style.js reference/captures/capture-2026-12-09-platter.txt

## Credits

Controller testing, vinyl and turntablism: **DJ Soul Rebel**.
