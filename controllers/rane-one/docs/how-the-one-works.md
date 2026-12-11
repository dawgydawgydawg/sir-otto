# How the Rane ONE works (a map)

What we found out about the Rane ONE (MK1) by testing it on Linux with Mixxx, written so you can follow it
without reading code. Every fact here was checked on the hardware unless it says *assumed* or *open*.
Controller testing, vinyl and turntablism: **DJ Soul Rebel**.

Contents: [1. Sound: who mixes](#1-sound-who-mixes) · [2. Every control, and where it goes](#2-every-control-and-where-it-goes)
· [3. The FX buttons](#3-the-fx-buttons) · [4. Lights and the motor](#4-lights-and-the-motor-from-the-computer)
· [5. Start-up](#5-start-up) · [6. Open questions](#6-open-questions) · [7. How to check things yourself](#7-how-to-check-things-yourself)

## 1. Sound: who mixes

The ONE is a sound card with knobs on it. **Mixxx does the mixing**, the same way Serato does. The faders, EQ,
filter, gain, crossfader and headphone CUE buttons only send MIDI messages, and Mixxx applies them. Only the
level knobs and the headphone blend are real hardware.

```mermaid
flowchart LR
    subgraph Mixxx
        D1[Deck 1] --> MIX[Faders, EQ, filter,<br/>crossfader]
        D2[Deck 2] --> MIX
        MIX --> MAINBUS[Main mix]
        D1 -. headphone CUE .-> CUEBUS[Headphone cue]
        D2 -. headphone CUE .-> CUEBUS
    end
    MAINBUS -->|USB outputs 1-2| MAINOUT[MAIN and BOOTH<br/>outputs]
    MAINBUS -->|USB outputs 1-2| BLEND
    CUEBUS -->|USB outputs 3-4| BLEND[CUE MIX knob<br/>left = cue, right = main]
    BLEND --> PHONES[Headphones<br/>CUE LEVEL knob]
    MICAUX[Mic and aux] --> MAINOUT
```

| Part | Done by | Notes |
|---|---|---|
| Channel faders, EQ, filter, gain (LEVEL), crossfader | Mixxx | The ONE only reports where they are |
| Fader and crossfader contour knobs, reverse switches | Mixxx | The mapping turns them into Mixxx's fader curves |
| Headphone CUE buttons, SPLIT CUE | Mixxx | Which channels go to the headphone cue |
| CUE MIX knob | ONE hardware | Blends USB outputs 3-4 (cue) and 1-2 (main) in the headphones |
| MAIN, BOOTH, CUE LEVEL knobs | ONE hardware | Plain volume |
| Mic and aux | ONE hardware | Straight to the main output; Mixxx never sees them |

Mixxx's sound settings (Preferences → Sound Hardware): 48000 Hz; **Main** → Rane ONE outputs 1-2;
**Headphones** → Rane ONE outputs 3-4.

The two source switches (USB A / USB B) select the **USB port** each side listens to (for two computers). They are
not deck A and deck B, so both must be on the port your laptop uses.

Linux needs **kernel 6.12 or newer** for the sound. The MIDI works on older kernels too.

## 2. Every control, and where it goes

MIDI channel numbers here count from 1 (aseqdump counts from 0). "Deck" means channel 1 for the left side,
channel 2 for the right side.

### Deck buttons: notes on channel 1 / 2

| Button | Note | Does in Mixxx |
|---|---|---|
| PLAY | 0x00 | Play / vinyl stop |
| CUE (by the platter) | 0x01 | Serato cue logic |
| SYNC | 0x02 | Sync |
| BACK | 0x06 | Library: to the crates |
| SCROLL/LOAD push | 0x07 | Load deck (twice = instant doubles) |
| PITCH BEND − / + | 0x0B / 0x0C | Temporary slow down / speed up |
| CENSOR | 0x10 | Reverse while held |
| Headphone CUE | 0x1B | Headphone cue for this channel. The ONE keeps the on/off state and light itself; each press sends the state of **both** CUE buttons, twice, so Mixxx copies the state |
| RANGE | 0x2B | Pitch range 8 / 16 / 50 % |

### Pads and the pad section: notes on channel 5 / 6

| Button | Note |
|---|---|
| Pad mode buttons: HOT CUE, SAVED LOOP, ROLL, SAMPLER, SLICER (*order assumed*) | 0x00, 0x0D, 0x07, 0x0B, 0x0C |
| SLIP | 0x09 |
| LOOP, ½X, 2X | 0x3F, 0x34, 0x35 |
| PARAMETER ‹ › | 0x28 / 0x29 and 0x2A / 0x2B |
| Pads 1–8 | 0x14–0x1B |
| Pads 1–8 with SHIFT (the ONE changes the note itself) | 0x1C–0x23 |

### Deck knobs, faders, platter: control changes on channel 1 / 2

| Control | CC |
|---|---|
| SCROLL/LOAD knob (relative, 0x40 = no move) | 0x00 |
| Platter encoder (plus a fine clock in pitch bend) | 0x06 |
| Pitch fader (14-bit: 0x09 + 0x29) | 0x09 / 0x29 |
| NEEDLE strip (14-bit: 0x2B coarse, then 0x4B fine; 0 = left end, 16383 = right; up to ~470 a second while sliding; **no** touch or release message) | 0x2B / 0x4B |
| STOP TIME knob | 0x48 |
| LEVEL (gain) | 0x16 |
| EQ high / mid / low | 0x17 / 0x18 / 0x19 |
| FILTER | 0x1A |
| Channel fader | 0x1C |

### Mixer, centre section: control changes on channel 16

| Control | CC |
|---|---|
| Crossfader | 0x08 |
| FX DEPTH | 0x04 |
| FX BEATS (relative: 0x41 = one step right, 0x3F = one step left; from the Serato recording) | 0x03 |
| FX TAP (from the Serato recording; not mapped: Mixxx's effects follow the deck's tempo) | note 0x04 |
| CH FADER CONTOUR | 0x1D |
| CROSSFADER CONTOUR | 0x1E |
| SPLIT CUE switch | 0x2D |
| Channel fader reverse switches (*which is which: assumed*) | 0x48 / 0x49 |
| Crossfader reverse (hamster) switch | 0x4A |
| Sent at start-up, one of them is probably the source switches | 0x57, 0x5A, 0x5B, 0x60 (also 0x60 on channel 15) |
| SHIFT | note 0x32 |

### Hardware knobs that still report: control changes on channel 15

The ONE does these itself, but it tells the computer where they are (found with the test bench, 2026-12-10).

| Control | CC |
|---|---|
| CUE MIX | 0x2D |
| CUE LEVEL | 0x2F |
| MAIN | 0x23 |
| BOOTH (*probably*: turned in the same test, being confirmed) | 0x24 |
| Also in the start-up report, probably the mic knobs | 0x4B, 0x4C, 0x4D, 0x5B, 0x5C, 0x5D |

### FX: notes on channel 9 (left) / 10 (right)

| Control | Note |
|---|---|
| FX paddle | 0x10 (on = up or held down, off = middle) |
| FX 1, 2, 3 (left) | 0x00, 0x01, 0x02 on channel 9 |
| FX 4, 5, 6 (right) | 0x03, 0x04, 0x05 on channel 10 |

Not mapped: FX TAP (Mixxx's effects follow the deck's tempo). FX BEATS steps the skin's beats on both units;
how many encoder steps one click is still to be checked (`RONE.FX_BEATS_TICKS = 3`).

## 3. The FX buttons

This took several recordings to work out. The ONE does more on its own here than anywhere else.

* **The ONE keeps the FX buttons' state itself.** One press lights only that button and turns the others off.
  Hold one and press others to light several (this is in Rane's user guide). Pressing the only lit one turns it off.
* **It tells the computer nothing while both paddles are in the middle.** Only when a paddle is up or held down
  does it send the button changes. Every paddle move also sends all six states (going back to the middle always
  says "all off", whatever is lit).
* **A message from the computer sets a button** (light and state), and while a paddle is engaged the ONE answers it.
  Re-sending lights blindly makes a loop, so the mapping keeps its own copy of what the ONE has lit and ignores
  those answers.
* Serato's start-up greeting (a challenge the ONE answers) does not change any of this. We tried it.

So in Mixxx:

1. **Paddle in the middle:** light the effects you want (hold one, press the others). Mixxx can't see this yet.
2. **Flip the paddle:** whatever is lit turns on, all together, on that deck (left paddle = FX unit 1 on deck 1,
   right paddle = unit 2 on deck 2).
3. **Paddle engaged:** each press turns just its own effect on or off; the lights follow.
4. **Back to the middle:** the effects leave the deck but stay lit and ready for the next flip.

Pick which effects sit on FX 1–6 in Mixxx: click **FX** at the top left of the skin.

## 4. Lights and the motor (from the computer)

| What | Message |
|---|---|
| Deck button lights | Note on channel 1 / 2, same note as the button; velocity = brightness |
| Pad lights | Note on channel 5 / 6, notes 0x14–0x23; velocity = colour 0bRRGGBB (2 bits each) |
| FX button lights | Note on channel 9 / 10, notes 0x00–0x05; 0x7F = on, 0x00 = off |
| Platter motor | CC 0x43 = 0x7F start, CC 0x44 = 0x7F stop (deck channel) |
| STOP TIME echo | CC 0x48 (deck channel) |
| Level meter | CC 0x35 (deck channel) |
| NEEDLE strip lights: how many of the 8 lights above the strip are lit, from the left (1 = first, 4 = first four, 8 or more = all; 0 = first only). Serato sends 0 with no track, then 1 to 8 through the track, one step about every 30 s in a 4-minute track. Test 4, 2026-12-11 | CC 0x6E (deck channel) |

Serato also sends CC 0x42, 0x45, 0x46, 0x47 and a 14-bit pair 0x4A / 0x6A on the deck channels. We don't
know what they do yet, so the mapping doesn't send them.

* **0x4A / 0x6A** runs through its whole range several times a second while a deck plays: it looks like a platter
  angle, not a track position.

## 5. Start-up

* The ONE needs no driver and no login on Linux.
* The mapping sends `F0 00 20 7F 03 F7` (start) and `F0 00 20 7F 00 F7` (report everything). The ONE answers with
  the position of every fader, knob and switch, so Mixxx starts in step with the hardware. A keep-alive
  `F0 00 20 7F 05 F7` follows about 4 times a second.
* Moving a source switch makes the ONE forget its lights; the mapping sends them all again.

## 6. Open questions

| Question | Status |
|---|---|
| Headphone CUE after the fix (Mixxx copies the ONE's state) | Being confirmed: test 2 on the test bench |
| Is the cue leaking into the main output? | Open, to check with speakers |
| Which fader reverse switch is channel 1 and which is channel 2 (CC 0x48 / 0x49) | Open |
| Pitch fader direction | Open |
| Order of the pad mode buttons; what SHIFT does to the deck buttons | Open |
| 5.3 ms audio buffer without crackle | Open |
| NEEDLE strip: jump and slide | Done: test 4 (tap lands where touched, slide follows smoothly, works while playing) |
| NEEDLE strip lights (CC 0x6E) | Done: test 4 (a bar of 8, value = lights lit) |
| FX BEATS: encoder steps per click (`RONE.FX_BEATS_TICKS`) | Open: next test |
| What Serato's extra outputs (CC 0x42, 0x45–0x47, 0x4A/0x6A) do | Open |

Settled so far: the crossfader is CC 0x08, not 0x04 (was swapped); pad colours come back after a source switch; FX
buttons, lights and paddles (section 3); speakers on MAIN play normally with no CUE lit (test 1); CUE MIX is Rane
mixer style (owner's choice: left = only cued channels, silence if none; right = main); the headphone CUE trouble
was the mapping flipping the state on each of the ONE's two reports per press (test 1); the NEEDLE strip's messages
(test 3, 2026-12-11).

## 7. How to check things yourself

* **Test together:** the [test bench](../../../tools/testbench) shows the ONE from above, moving live, with the
  questions and answer buttons next to it.
* **See what the ONE sends:** `aconnect -l` shows the ONE's client number (for example 20), then
  `aseqdump -p 20:0` prints every message. Mixxx can keep running.
* **See what the mapping did:** with `RONE.DEBUG = true` (the default while testing) the mapping writes lines
  starting with `RONE` to `~/.mixxx/mixxx.log`, for example `RONE fx in: +1 +2 -3 -> paddle engaged, lit = on`.
* **Run the tests:** `node test/test-mock.js mapping/Rane-ONE-Serato-style.js` (the FX tests include a model of
  how the ONE behaves, section 3).
