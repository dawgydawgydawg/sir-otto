# sir-otto

**Get off Windows without giving up your Serato feel.** sir-otto makes [Mixxx](https://mixxx.org) (free and
open source DJ software) on Linux look and play like Serato DJ Pro. It also maps real DJ gear so it behaves the
way your hands expect: motorized platters, Serato-style cues, instant doubles, and the rest of the muscle memory.

Built for, and tested on paid-gig gear by, **DJ Soul Rebel**.

![sir-otto in Vertical mode: two decks, Serato-coloured cue pads, vertical waveforms in the middle](docs/screenshots/vertical.png)

## What works today

| Part | Folder | Status |
|---|---|---|
| **Numark NS7** (original, 2 decks, motorized platters) | [`controllers/numark-ns7`](controllers/numark-ns7) | **working** (v0.11): vinyl mode with drift-free scratching, Serato cue / hot cue behaviour, Serato cue colours, instant doubles, per-deck motor calibration, lights, Serato-style library buttons |
| **Serato-style skin** | [`skins/serato-style`](skins/serato-style) | **working** (v0.5): Serato's Vertical / Horizontal / Extended / Library display modes, Serato cue pads, virtual decks, DJ-FX panel |
| Numark NSFX (the NS7's effects add-on) | [`controllers/numark-nsfx`](controllers/numark-nsfx) | planned |
| Rane ONE | [`controllers/rane-one`](controllers/rane-one) | v0.2, in testing: platters (shared engine with the NS7), Serato cue logic, pad modes, loops, FX paddles, mixer with scratch crossfader |

Tested on **Mixxx 2.5.6** under **Linux Mint 22**. The mappings and the skin are ordinary Mixxx files, so they should
also work with Mixxx 2.5 on macOS and Windows (there the NS7 needs Numark's own driver).

## What's in this repo

```
controllers/              one folder per piece of gear
  numark-ns7/
    mapping/              the files you install: the .midi.xml + the .js script
    tools/gen_xml.py      generates the .midi.xml from button tables (edit here, not the XML)
    test/test-mock.js     a fake Mixxx 2.5 engine + simulated NS7 platter; checks scratching, cues, doubles ...
    test/replay.js        replays real recordings of an NS7 through the script
    reference/            links to the MIDI tables it was built from, our own MIDI recordings
  numark-nsfx/            plan for the NSFX effects unit
  rane-one/               Rane ONE mapping (built from the NS7 platter engine)
skins/
  serato-style/
    build/Serato/         the finished skin you install (skin.xml, style.qss, images)
    tools/gen_skin.py     generates the skin; colours and sizes live at the top of this file
    tools/render.sh       screenshots the skin in a real Mixxx on a virtual screen (for development)
tools/
  launcher/               starts Mixxx with the right sound setup for the controller that is plugged in
  serato-capture/         tools for recording what Serato sends a controller (USB captures)
docs/
  linux-setup.md          Mixxx 2.5 + the NS7 driver on Linux, step by step
  history.md              how the project came about
  screenshots/
```

**How the NS7 mapping works, in one paragraph.** The NS7's platters report their position about once per
millisecond, with a hardware clock. The script works out the platter's real speed from that clock. While the
motor turns the platter on its own, the track plays at its normal tempo. The moment a hand changes the speed
(scratch, nudge, backspin, vinyl start or stop), the track follows the platter exactly, with a slow correction
so it never drifts away from where the record "is". Cue, hot cue, Play and Load are rewritten to behave like
Serato rather than Mixxx's defaults. All of this is checked by `test/test-mock.js` before anything ships. Details:
[`controllers/numark-ns7/README.md`](controllers/numark-ns7/README.md).

## Quick start

1. **Mixxx 2.5**: on Ubuntu or Mint, use the Mixxx PPA (the distro package is older). See [`docs/linux-setup.md`](docs/linux-setup.md).
2. **Numark NS7 on Linux**: install the [Ozzy](https://github.com/mischa85/Ozzy) driver with DKMS, so it survives
   kernel updates. The steps are in the same doc.
3. **Mapping**: copy `controllers/numark-ns7/mapping/*` into `~/.mixxx/controllers/`. Then in Mixxx: Preferences →
   Controllers → your NS7 → Load Mapping → **Numark NS7 (Serato style)** → tick Enabled → Apply.
4. **Skin**: copy the folder `skins/serato-style/build/Serato` to `~/.mixxx/skins/Serato`, then Preferences →
   Interface → Skin → **Serato**. Use the buttons at the top left to switch display mode.

5. **More than one controller?** Each needs its own sound setup (the Rane ONE mixes the audio itself, the NS7
   doesn't). `sh tools/launcher/install.sh` makes the Mixxx icon pick the right one by what is plugged in and
   remember your changes per controller. See [`tools/launcher`](tools/launcher).

## Make Mixxx feel like Serato (Preferences)

- **Colors**: Hotcue palette **Serato DJ Pro Hotcue Colors**, Hotcue default color **By hotcue number**,
  Track palette **Serato DJ Pro Track Colors**. (The NS7 mapping gives new cues Serato's colours either way.)
- **Waveforms**: type **RGB**, for Serato's red/green/blue frequency colours.
- **Key Detection**: notation **Lancelot** (8A, 9A ... the same as Serato and Camelot).
- **Interface**: hide the menu bar.
- **Your Serato library**: Mixxx reads your Serato crates directly (sidebar → **Serato**) from the `_Serato_` folder
  on each drive. Serato cue points and their colours stored in your files are picked up automatically.

![Extended mode with the DJ-FX panel open](docs/screenshots/extended-fx.png)

## Contributing

Got gear that should work this way? Open an issue with the controller model and a MIDI recording of it:
`aseqdump -p <port> > controls.txt` while you press every control once. Bug reports from real sets are gold.

## Credits

- **DJ Soul Rebel**: controller testing, vinyl and turntablism. Every platter, cue and scratch behaviour in the
  NS7 mapping was tuned against his hands-on testing on real hardware.
- NS7 MIDI tables: DJ QUARTZ ("NS7 MIDI Chart v1.1") and the Mixxx forum's NS7 mapping journal
  (links in [`controllers/numark-ns7/reference/SOURCES.md`](controllers/numark-ns7/reference/SOURCES.md)).
- Linux NS7 audio and MIDI: the [Ozzy](https://github.com/mischa85/Ozzy) driver.
- [Mixxx](https://mixxx.org) and its community.

## License and trademarks

GPL-2.0 (the same as Mixxx); see [`LICENSE`](LICENSE). Not affiliated with or endorsed by Serato, Numark, Rane or
inMusic. Their names are used only to say what this works with and what it is modelled on. No Serato logos or
artwork are included.
