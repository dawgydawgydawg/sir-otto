# Recording how Serato drives a controller (Windows)

sir-otto copies Serato's behaviour without looking inside Serato. Instead, we record
the USB traffic between Serato DJ Pro and the controller while a DJ plays through a
fixed list of moves. That one recording holds:

* every message the controller sends (platter, buttons, knobs), with exact timing;
* every message Serato sends back (lights, platter motor, start-up setup);
* the audio Serato plays, which for the NS7 and other USB sound cards travels over
  the same USB link.

Played with the **position test track** (`tools/serato-capture/positrack.py make`),
the audio says exactly where Serato's deck is at every moment. So we can measure
how Serato responds to the platter, cues and buttons and copy it into the mapping.

Nothing here modifies or disassembles Serato; it only watches your own controller's
cable.

## One-time setup (Windows)

1. Install **Wireshark** from https://www.wireshark.org/download.html. In the
   installer, tick **Install USBPcap**. Restart Windows when it asks.
2. Copy the position test track (`sir-otto-position-test.wav`) into your music folder
   and add it to Serato. Let Serato analyse it. It is a pure tone, so it has no BPM;
   that's expected.

## Recording

1. Close Serato. Unplug the controller's USB cable.
2. Open Wireshark. In the interface list, click the gear next to the USBPcap entry
   that has your controller (after you plug it in, it shows as a Numark/Rane
   device in that entry's device tree). Start the capture.
3. Plug the controller in, then open Serato. This records the start-up setup.
4. Do the moves in the checklist for your controller (below), with **3 seconds hands
   off** between steps, so the steps can be told apart in the recording.
5. Stop the capture and save it as **.pcapng**. Zip it (it is big: roughly 1 GB per
   15 minutes, because the audio is in it).

## Rules during the test

* Deck 1 only, unless a step says otherwise. Pitch at 0, **keylock off**, quantize
  **off** unless a step says otherwise.
* On the mixer: deck 1's **headphone cue button on**, EQs in the middle, and then
  **don't touch gain, EQ or the deck 1 fader**. The headphone output carries the
  deck before the fader, and its level must stay the same for the measurement.
* Use the position test track except where a step asks for a real song.

## Checklist: Numark NS7 (about 15 minutes)

Position test track on deck 1:

1. Play 10 s. Press Play (vinyl stop) and wait until the platter stops.
2. Play. Hold the platter still 3 s, let go, wait 5 s.
3. Backspin test: play 0.5 s, spin back to where you started, hold 2 s, let go.
4. Slow back-and-forth scratches, 5 s. Let go.
5. Fast scratches, 5 s. Let go. Baby scratches, 5 s. Let go.
6. Nudge forward 1 s, then hold back slightly 1 s, while playing.
7. Stop. Set a cue (Cue while paused). Play 3 s, press Cue (back and stop).
8. Hold Cue 2 s, release. Hold Cue, tap Play, release Cue (keeps playing). Stop.
9. Rapid Cue taps, about 5 per second, for 3 s.
10. Set hot cues 1–4 a few seconds apart while playing.
11. While playing, tap hot cues 1, 2, 3, 4. Then hold the platter still and tap them again.
12. Paused: hold hot cue 2 for 2 s, release. Rapid taps on hot cue 1 for 3 s.
13. Motor off: play, jog forward and back, stop, scrub. Motor on again.
14. Start time knob fully up, play and stop. Stop time knob fully up, play and stop.
    Both back to where you keep them.
15. Pitch: range button through every range; pitch bend +/- while playing; pitch
    fader slowly top to bottom while playing; back to 0.
16. Loops: auto loop 4 and 1 (and the halve/double), manual loop in/out, reloop, exit.
17. Load: on deck 2 load the test track and play it. On deck 1 (stopped) double-tap
    LOAD A (instant double). Nudge deck 1 out of sync, double-tap LOAD A again.
    Single-tap LOAD A while deck 1 plays.
18. A real song with a beat grid on deck 1, **quantize on**: repeat steps 10–12.
19. Library: turn the browse knob both ways, press it, BACK, FWD, CRATES, FILES,
    PREPARE, LOAD PREPARE.
20. Anything else you use at gigs that isn't above: do it once, slowly.

Then drop the zip, plus a few words on what feels wrong in sir-otto today.

## Checklist: Rane ONE (about 15 minutes)

Same rules (deck 1, headphone cue on deck 1, don't touch gain/EQ/fader), position
test track on deck 1. Start the capture **before** plugging the Rane ONE in.

1. Steps 1–12 of the NS7 list (play/stop, hold, backspin, scratches, nudge, cue, hot
   cues), done on the Rane ONE.
2. Motor on/off (if your Serato shows the platter start/stop settings, change them
   once and play/stop).
3. Pitch: range, pitch fader top to bottom slowly while playing, back to 0.
4. Each performance pad mode once (Hot Cue, Roll, Saved Loop, Sampler, and any
   others you use): press each of the 8 pads, then each with Shift.
5. Loops, instant doubles (double-tap LOAD), library knob and buttons, as in steps
   16, 17 and 19 above.
6. The FX section: each FX button on and off, each knob end to end, the FX
   assign buttons, the beats knob.
7. On the mixer: each EQ and filter knob end to end, crossfader end to end,
   up-faders end to end (do these **last**, they change the level).
8. Anything else you use at gigs, once, slowly.
