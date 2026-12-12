# How the NS7 works (what the hardware taught us)

Findings from the real controller, newest first. The clickable map of every control is
[`ns7-map.html`](ns7-map.html) (made by `tools/gen_map.py`); it uses the numbers of Numark's reference manual.

## 12 December 2026

- **BLEEP / REVERSE switch (18).** The REVERSE side latches. It sends note-on when it reaches REVERSE and a
  release when it returns to the middle. Reverse therefore follows the switch position; it is not a toggle.
  BLEEP is momentary and already worked.
- **STRIP SEARCH (31).** A finger sends its position; no finger is value 0. The NS7 sends that 0 when the
  finger lifts and again in the state report it gives when the mapping starts. 0 must be ignored, or the track
  jumps to its start on every release and both decks rewind on every start-up.
- **State report.** When the mapping starts, the NS7 reports every button (as note-off) and every control,
  the strips included. Handlers must tolerate being called with idle values.
- **BPM METER (40).** Numark: compares the tempo of the decks, white centre light = BPMs match, leans towards
  the faster deck. The mapping drives it from the beat position instead (centre = beats land together). Open
  question which one to build; the loop helper Numark describes is not built.

## Earlier

- Platter speed comes from the NS7's own clock (2,822,400 Hz) per encoder step: 1384.5 ticks per step at motor
  speed. Every motor runs a little differently, so each deck measures its own while it spins untouched.
- The knob's push is assumed to be note 0x08; it is not in the published tables.
