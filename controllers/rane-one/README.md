# Rane ONE (planned)

2-channel Serato controller with 7.2" motorized platters, 16 velocity pads per deck, FX paddles, MAG FOUR crossfader.
Class-compliant audio (24-bit/48 kHz) and MIDI, so no driver is needed on Linux. No Mixxx mapping exists anywhere (checked 2026-12-09).
Plan: `lsusb -v` (MK1 or MK2), record every control with `aseqdump`, sweep the light addresses, then reuse the NS7's
platter engine (scratch2 follower + drift correction) with the ONE's own encoder resolution.
