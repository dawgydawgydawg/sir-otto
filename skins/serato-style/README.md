# Serato-style skin for Mixxx 2.5 — v0.10

A classic (XML) Mixxx 2.5 skin laid out like Serato DJ Pro's **Extended** view: top bar, two deck panels side by
side (right deck mirrored), two full-width waveforms stacked, library with crates sidebar below.
No Serato logos or artwork are used; the look is rebuilt from scratch.

Reference used: Serato's own annotated main-screen chart, "Software Overview - Serato DJ Pro 4.0"
(https://support.serato.com/hc/en-us/articles/14173738028175-Software-Overview-Serato-DJ-Pro-4-0). Not stored here.

## The name and the signature in the top bar
Where Serato shows its logo: the name **sir-otto** as a plain white wordmark with Sir Otto (DJ Soul Rebel's
caricature) beside it, over the middle of the window, and
**by DJ SouL RebeL**, small, half way between the name and the controls at the right, as a graffiti piece in the style of the New York subway pieces of the 1970s and 80s
(leaning block letters that overlap, a yellow-to-red fade, black outline, blue block 3D, halo, drips, arrows, stars).
- `art/tag-title.svg` and `art/tag-signature.svg` are the finished artwork; the skin build copies them as they are.
- `tools/gen_tag.py` draws them again (needs Python with `fonttools` and `shapely`):
  `gen_tag.py title <Poppins-ExtraBold.ttf> art/tag-title.svg --picture <the guy.png>` and
  `gen_tag.py signature <Slackey.ttf> art/tag-signature.svg --by <PermanentMarker.ttf>`.
  `--style wild`, `--style piece` or `--style 3d` (with the [Bangers](https://fonts.google.com/specimen/Bangers) font, OFL)
  draws the signature as a wildstyle, a piece or a 3D piece instead.
  `--style burner` is the one the skin uses: "SouL ReBeL" as one packed piece, built by hand in
  `tools/tag_burner.py` from heavy tapered bars that cross, overlap the next letter and run out into blades and
  arrows, with striped block 3D, a red second outline and a cloud; "by DJ" is the tag beside it. No font is used
  for the letters (the font argument is ignored). `--style burner-brave` and `--style burner-plum` are other
  colours; `--style bars` is the earlier, thinner hand-built version (`tools/tag_bars.py`).
  The name is set in [Poppins](https://fonts.google.com/specimen/Poppins) (OFL). The piece's letter skeletons start
  from [Slackey](https://fonts.google.com/specimen/Slackey) and "by" from
  [Permanent Marker](https://fonts.google.com/specimen/Permanent+Marker) (both Apache 2.0); the rest is drawn by the script.
- **Your own picture next to the name:** `gen_tag.py title <Poppins-ExtraBold.ttf> <repo>/local/art/tag-title.svg --picture <file.png>`
  (a PNG with a transparent background, about 164 px high), then `SIROTTO_LOCAL=1 python3 tools/gen_skin.py`.
  That builds your own copy in `build-local/`, which is not in git: artwork in `local/art/` replaces the file of the
  same name in `art/`. Install the skin from `build-local/Serato`.

## Display modes (top-left switch, remembered between sessions)
- **VERTICAL** (DJ Soul Rebel's everyday mode, matched to his Serato screen): deck panels left and right, the two
  waveforms running top to bottom side by side in the middle. Per deck, as in Serato: header (title, artist, key,
  BPM, length), cue pads, two **saved loop** rows, the auto-loop grid with the selected size outlined, and the
  platter: a white disc with the BPM, pitch, range and elapsed / remaining time on it and key lock, slip, censor and
  eject in its corners. Gain ring and meter next to the waveforms. Colours sampled from his Serato.
- **EXTENDED**: deck panels on top, long stacked waveforms across the full width.
- **HORIZONTAL**: big virtual decks on the left and right, horizontal waveforms in the middle, pads below.
- **LIBRARY**: one slim strip per deck (title, BPM, time, key, sync, play, overview); everything else is library.
`A−` / `A+` above the track list change the text size of the track list and the crates menu (so does Preferences → Library → Library font).

![Vertical mode](../../docs/screenshots/vertical.png)

## Also
- **Settings gear** (top right, like Serato's): opens Mixxx's Preferences. Mixxx has no control for that, so the gear
  works through the sir-otto controller mappings (NS7, Rane ONE) and the sir-otto launcher
  (`tools/launcher`), which presses Ctrl+P for it. Without them, use Ctrl+P.
- **Saved loops** (Vertical): the two rows are Serato's saved loops 1 and 2 (Mixxx hot cues 9 and 10, where Mixxx puts
  loops imported from Serato). Click an empty row to save the current loop (or an auto loop of the selected size),
  click a saved one to turn it on / off, right-click to clear it.
- **Vertical is laid out to Serato's own measurements** (taken from a 1920 x 1080 Serato DJ Pro screenshot): deck
  number box, header with the key in its Camelot colour, pad / loop tabs, 4 x 2 cue pads, saved loops, loop sizes,
  transport, platter, ring gain knob and twin level meters, then the FX bar under the decks.
- **Platter** (Vertical): BPM (big whole number, small decimal), pitch %, range and both times are written over the
  red needle, as in Serato. The needle is a rotating image turned by `controllers/common/sir-otto-skin.js`
  (33 1/3 rpm of track time, so it follows scratches). With no sir-otto controller connected it stays at the top
  and the BPM is shown in one size.
- **Pad tabs** (Vertical, outer edge of each deck): cue pads, or loops (In / Out / Reloop / Loop and all 8 saved loops).
- **Header tools** (Vertical): the pencil moves the beat grid to where you are; the keys match the other deck's key.
  "Repeat" turns track repeat on / off.
- **Cue pads** like Serato's: a dark pad showing the cue number, with a bar in the cue's colour and a ▶ along the bottom.
- **FX** button (top bar) opens Serato's FX bar: 2 FX units, each with CHANNEL 1 / 2 / M (deck 1, deck 2, main mix),
  3 effect slots (picker; ON and amount knob with a value arc), the unit's **beats** `‹ 2 ›` (1/16 to 32) and WET.
  Every time-based effect in the unit follows its beats (Echo, Glitch, Flanger, Phaser, Tremolo, Autopan):
  Mixxx has no such value, so `controllers/common/sir-otto-skin.js` (loaded by the NS7 and Rane ONE mappings)
  sets each effect's own beat setting. The Rane ONE's FX BEATS knob steps both units. Uses Mixxx's built-in effects.
- **Track overviews** (Vertical): the whole track as a thin strip down the outside of each waveform, with its cues and
  where you are, as in Serato.
- **Light or dark desktop theme**: the menu bar, every menu and pop-up, and the library's own buttons and fields use
  the skin's dark colours. (Before, they took the desktop theme's background while the skin's text stayed light: on a
  light theme the menu bar was white on white.)

## Vinyl control (DVS): ABS / REL / INT
Serato's three mode buttons, in the row above each platter (Vertical) or under the deck number (Extended, Horizontal).
The mode in use is lit; press another one to switch.

| Button | Serato | Mixxx setting it writes |
|---|---|---|
| **ABS** | absolute: the needle's place on the record is the place in the track | vinyl control on, mode absolute |
| **REL** | relative: speed and direction only, needle drops ignored | vinyl control on, mode relative |
| **INT** | internal: no vinyl control | vinyl control off |

- **They show by themselves** on a deck that has a *Vinyl Control* input in Preferences > Sound Hardware > Input, as
  Serato shows them once DVS hardware is connected. **View > Show Vinyl Control Section** (Ctrl+3) shows them on
  every deck. With neither, the Extended and Horizontal views keep the single INT badge; a click on it opens the section.
- Pressing ABS or REL on a deck with no vinyl input brings up Mixxx's own message, which offers to open the sound
  settings.
- The rest of Mixxx's vinyl settings are in **Preferences > Vinyl Control** (timecode type: Serato, Traktor or
  MixVibes records and CDs; turntable speed; lead-in; signal quality scope) and **Options > Vinyl Control**.
- Mixxx's third mode, *constant*, has no button; if it is set from the menu, no button is lit (the closed badge says CON).
- **Tested**: every button and lit state, in a real Mixxx, with a stand-in for the vinyl input
  (`SIROTTO_VC_TEST=1 python3 tools/gen_skin.py`). **Not tested: timecode records.** The decoding is Mixxx's own;
  nobody on the project has DVS hardware yet, so reports are welcome.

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
- The times show Mixxx's format (`0:07.26` and `-9:17.82`), not Serato's `00:07.2` / `09:17.8`; the pitch shows no `+`
  at zero.
- No FX banks, TAP or channel FX column in the FX bar; Serato's Stems tab has no Mixxx 2.5 equivalent.
- Hot cue pads show the cue number, not its name, such as "Energy 6" (a Mixxx skin cannot show cue labels on buttons).
- No Files / Prepare / History buttons: a skin cannot switch Mixxx's library views. Use the sidebar.
- No beat-matching strip between the waveforms yet.

## Rendering without touching anyone's Mixxx
`tools/render.sh <skin> <out.png>` runs the Flathub Mixxx 2.5 on a virtual screen (Xvfb, 1920x1080) with two
generated test tracks and takes a screenshot; `tools/make-template.sh` prepares the settings/library once.
Needs: Xvfb, xwd, ImageMagick, xdotool, `flatpak install flathub org.mixxx.Mixxx`, and
`flatpak override --user --filesystem=<this repo> org.mixxx.Mixxx`.
`THEME=light` or `dark` picks the desktop's colour scheme, `NOFS=1` leaves full screen so the menu bar shows, and
`SHOTS="name:xdotool commands|..."` takes more screenshots in the same run (open menus are pasted into the picture).
Check both themes after any change to the style sheet.
`DRAG="x1 y1 x2 y2"` drags with the mouse before the screenshot (screen pixels): that is how dropping a library
track on a deck is tested. Every deck's platter and header are `TrackWidgetGroup`s so a dropped track loads there.

## Credits

Testing against a working Serato rig: **DJ Soul Rebel**.
