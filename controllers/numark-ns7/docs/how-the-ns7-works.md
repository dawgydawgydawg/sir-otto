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
  the faster deck. The mapping first drove it from the beat position, which wandered during beat juggling. It now
  compares the tempo (light 6 of 11 is the centre, light 1 is on deck 1's side). Numark's loop helper is not built.
- **Hot cue lights (20).** Red = a cue is stored, white = playing from it while held: the owner's choice, as he
  knows it from Serato on Windows. (Numark's manual says white for stored and red while DELETE CUE is armed; this
  is the one place the mapping does not follow the manual.) Light value 1 is red, 2 is white. They stayed dark after the mapping was reloaded with tracks loaded: a hot cue light is only sent
  when the cue changes, and the lights sent right at start-up did not show. All lights are now sent again 0.8 s
  and 2.5 s after start-up. (Not yet known which of the two swallowed them: the "all lights off" the mapping
  sends when it stops, or the NS7 answering the request for its knob positions.)
- **Owner's rule: Numark behaviour.** Where the mapping had its own idea (SYNC as a lock, SELECT, SHIFT, TRACK
  as fast-forward and rewind, DELETE CUE only while held) it now does what Numark's reference manual describes.

## Earlier

- Platter speed comes from the NS7's own clock (2,822,400 Hz) per encoder step: 1384.5 ticks per step at motor
  speed. Every motor runs a little differently, so each deck measures its own while it spins untouched.
- The knob's push is assumed to be note 0x08; it is not in the published tables.
