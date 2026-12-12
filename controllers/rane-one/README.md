# Rane ONE (Serato style) for Mixxx 2.5

Rane ONE (MK1, USB `1cc5:0022`): 2 decks with 7.2" motorized platters, performance pads, FX paddles and a
built-in mixer. Class-compliant audio (UAC2, 4 out / 6 in, 48 kHz) and USB-MIDI, so **no driver is needed on Linux**.

**Status (12 December 2026): v0.2, the essentials for a vinyl DJ all work on the hardware.** Not finished: the
SAMPLER and SLICER pad modes. Not tested yet: some front and rear panel controls and parts of the SCROLL/LOAD
knob. Controller testing, vinyl and turntablism: **DJ Soul Rebel**.

**[How the Rane ONE works (a map)](docs/how-the-one-works.md)**: sound routing, every control's MIDI address,
the FX buttons' quirks, start-up, and what is still open.

## Setup

1. Copy `mapping/Rane-ONE-Serato-style.js`, `mapping/Rane ONE (Serato style).midi.xml` and
   `../common/sir-otto-skin.js` into your Mixxx controllers folder (`~/.mixxx/controllers`).
2. Mixxx → Preferences → **Controllers** → *Rane ONE MIDI 1* → load **Rane ONE (Serato style)**, tick Enabled.
3. Preferences → **Sound Hardware**:
   - Sample rate **48000 Hz**, audio buffer **10.7 ms** (try 5.3 ms for even tighter cuts, if it doesn't crackle)
   - Output **Main** → *Rane ONE*, channels 1-2; **Headphones** → *Rane ONE*, channels 3-4
4. On the ONE, set **both** source switches to the USB port your computer is plugged into (USB A and USB B are
   two ports for two computers, not deck A and deck B).

**Who mixes:** like with Serato, the software does. The ONE's channel faders, EQ, filter, gain, crossfader (with its
contour and reverse switches) and headphone CUE buttons only send MIDI, and Mixxx applies them. MAIN, BOOTH,
CUE LEVEL and the CUE MIX knob are in the ONE's hardware: CUE MIX blends Mixxx's headphone cue (outputs 3-4)
with the main mix (outputs 1-2). Mic and aux go straight to the ONE's main output.

Using the NS7 too? Its sound setup is different (44.1 kHz, Main + Booth). The
[sir-otto launcher](../../tools/launcher) switches between them for you, by what is plugged in.

**Linux kernel 6.12 or newer is needed for the sound** (the MIDI works on any kernel). The ONE describes its
audio in two separate parts, and older kernels skip the audio (`bogus bTerminalLink` in the kernel log).
Ubuntu 24.04 / Mint 22: install `linux-generic-hwe-24.04`.

## What it does

| Control | Plain | With SHIFT |
|---|---|---|
| Platter | Motor on: vinyl. Play = motor start, the track follows the platter up to speed; Play again = vinyl stop at the STOP TIME knob's brake. Hold, drag, scratch, backspin: the track follows the platter exactly (no drift). Motor off: jog / scrub | |
| PLAY / CUE / SYNC | Serato cue logic (hold Cue to preview, Play while holding keeps playing; held platter + Cue parks on the cue) | stutter / track start / tempo reset |
| SCROLL/LOAD knob | browse (in the crates, push opens the crate); push = load this deck, push twice quickly = instant doubles | 10 at a time |
| NEEDLE strip | touch a spot to jump there, slide to scrub through the track (also while playing, as Serato does; `RONE.needleWhilePlaying = false` makes it work only when stopped); its 8 lights fill up as the track plays | jumps a playing track even when that setting is off |
| BACK | to the crates; in the crates: close / up a level | add to Auto DJ (Prepare) |
| SLIP / CENSOR | slip; reverse while held | motor on/off; reverse on/off |
| RANGE | pitch range 8 / 16 / 50 % | key lock |
| PITCH BEND − / + | temporary slow down / speed up | key down / up |
| Mixer | channel faders, EQ (full left = kill), filter, gain; CH FADER CONTOUR and the fader reverse switches on the front | |
| Crossfader | CROSSFADER CONTOUR: left = smooth blend, right = scratch cut (the last 2 of 128 steps at each end count as fully closed / open); reverse switch = hamster | |
| Headphone CUE | Mixxx's headphone cue; SPLIT CUE = cue on the left ear, main on the right | |
| LOOP / ½X / 2X | auto loop on/off; halve; double | reloop; loop in; loop out |
| Pad modes | HOT CUE, LOOP (Serato's Saved Loop button: auto loops 1/4–32), ROLL (1/32–4), SAMPLER (samplers 1–8), BEAT JUMP (Slicer button: top row forward 1/2/4/8, bottom row back) | pads with SHIFT: clear hot cue / loop roll / stop or eject sample |
| PARAMETER ‹ › | loop, roll and jump sizes ÷2 / ×2 | |
| FX paddles | left = FX unit 1 on deck 1, right = FX unit 2 on deck 2 | |
| FX1–FX6 | effects 1–3 of unit 1 / 1–3 of unit 2 | paddle in the middle: press one to get it ready, or hold one and press others to ready several; flip the paddle and everything lit comes in. Paddle engaged: each press turns its own effect on or off; the lights follow ([how the ONE's FX buttons work](https://support.serato.com/hc/en-us/articles/10173643861007)) |
| FX DEPTH | both units' meta knob | |
| FX BEATS | both units' beats (the skin's `‹ 2 ›`, 1/16 to 32); every time-based effect follows it | |

New hot cues get Serato DJ Pro's colours, and the pads show each cue's colour.


## How it was made

* Every control recorded on Linux (`aseqdump`), the start-up dump and motor commands recorded from Serato DJ Pro on
  Windows with Wireshark/USBPcap (`tools/serato-capture/` and `docs/capture-serato.md` at the top of the repo). No
  Serato or Rane code or documents are used.
* The ONE answers Serato's start-up messages without any check: `F0 00 20 7F 03 F7` (start), `F0 00 20 7F 00 F7`
  (report every control), then `F0 00 20 7F 05 F7` about 4 times a second (keep-alive).
* The platter speaks the same format as the Numark NS7 (encoder CC 0x06 + 2,822,400 Hz clock in pitch bend,
  3600 counts per turn), so the script is **built from the NS7 mapping's platter engine**:
  `python3 tools/build_js.py` (engine from `../numark-ns7`, Rane parts in `src/`), then `python3 tools/gen_xml.py`.
* Tests: `node test/test-mock.js mapping/Rane-ONE-Serato-style.js`.

## Still to check on the hardware

Pitch fader direction, the order of the pad mode buttons (from left to right: Hot Cue, Saved Loop, Roll, Sampler,
Slicer is assumed), what SHIFT does to the deck buttons (the ONE shifts the pad notes itself; other buttons are
assumed to keep their notes), FX TAP (not mapped: Mixxx's effects follow the deck's tempo).
