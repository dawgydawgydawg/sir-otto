# Serato-style skin for Mixxx 2.5 — v0.5

A classic (XML) Mixxx 2.5 skin laid out like Serato DJ Pro's **Extended** view: top bar, two deck panels side by
side (right deck mirrored), two full-width waveforms stacked, library with crates sidebar below.
No Serato logos or artwork are used; the look is rebuilt from scratch.

Reference used: Serato's own annotated main-screen chart, "Software Overview - Serato DJ Pro 4.0"
(https://support.serato.com/hc/en-us/articles/14173738028175-Software-Overview-Serato-DJ-Pro-4-0). Not stored here.

## Display modes (top-left switch, remembered between sessions)
- **VERTICAL** (DJ Soul Rebel's everyday mode, matched to his Serato screen): deck panels left and right, the two
  waveforms running top to bottom side by side in the middle, cue pads + loop rows + auto-loop grid, virtual deck
  with transport above it, gain ring and meter next to the waveforms. Colours sampled from his Serato.
- **EXTENDED**: deck panels on top, long stacked waveforms across the full width.
- **HORIZONTAL**: big virtual decks on the left and right, horizontal waveforms in the middle, pads below.
- **LIBRARY**: one slim strip per deck (title, BPM, time, key, sync, play, overview); everything else is library.
`A−` / `A+` above the track list change the library text size.

![Vertical mode](../../docs/screenshots/vertical.png)

## Also
- **Cue pads** like Serato's: a dark pad showing the cue number, with a bar in the cue's colour and a ▶ along the bottom.
- **FX** button (top bar) opens Serato-style DJ-FX: 2 FX units, each with deck 1/2 assign buttons, 3 effect slots
  (effect picker, ON, amount knob) and a WET knob. Uses Mixxx's built-in effects (echo, reverb, filter, flanger ...).

## Install
Copy `build/Serato` to `~/.mixxx/skins/Serato`, then Mixxx → Preferences → Interface → Skin → **Serato**.
Recommended Mixxx settings for the Serato feel:
- Preferences → Waveforms → type **RGB** (Serato's red/green/blue frequency colours).
- Preferences → Key Detection → key notation **Lancelot** (Camelot-style 8A, 9A ... like Serato).
- Preferences → Interface → hide the menu bar (Serato has none).

## Build / edit
`tools/gen_skin.py` writes `build/Serato` (skin.xml, style.qss, img/*.svg). Colours and sizes: the `T` dict at the top.
Do not edit the build output by hand.

## Differences from Serato that Mixxx forces
- The virtual deck (spinning disc) is OpenGL; Mixxx cannot draw text over it, so BPM / pitch / times sit beside it.
- Hot cue pads show the cue number, not its name, such as "Energy 6" (a Mixxx skin cannot show cue labels on buttons).
- No Files / Prepare / History buttons: a skin cannot switch Mixxx's library views. Use the sidebar.
- No beat-matching strip between the waveforms yet.

## Rendering without touching anyone's Mixxx
`tools/render.sh <skin> <out.png>` runs the Flathub Mixxx 2.5 on a virtual screen (Xvfb, 1920x1080) with two
generated test tracks and takes a screenshot; `tools/make-template.sh` prepares the settings/library once.
Needs: Xvfb, xwd, ImageMagick, xdotool, `flatpak install flathub org.mixxx.Mixxx`, and
`flatpak override --user --filesystem=<this repo> org.mixxx.Mixxx`.

## Credits

Testing against a working Serato rig: **DJ Soul Rebel**.
