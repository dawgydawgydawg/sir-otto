# sir-otto

**Get off Windows without giving up your Serato feel.** sir-otto turns [Mixxx](https://mixxx.org) (free,
open source) on Linux into something that looks and plays like Serato DJ Pro, with mappings that make real
DJ gear work the way your hands expect: motorized platters, Serato-style cues, instant doubles and all.

Built and tested on paid-gig gear by **DJ Soul Rebel**.

| Project | Folder | Status |
|---|---|---|
| Numark NS7 (original, 2 decks, motorized platters) | [`controllers/numark-ns7`](controllers/numark-ns7) | **working**, v0.10: vinyl mode with drift-free scratching, Serato cue / hot cue behaviour, instant doubles, per-deck motor calibration, lights, library |
| Serato-style skin | [`skins/serato-style`](skins/serato-style) | **working**, v0.5: Serato's Vertical / Horizontal / Extended / Library display modes, cue pads, DJ-FX panel |
| Numark NSFX (NS7 effects add-on) | [`controllers/numark-nsfx`](controllers/numark-nsfx) | planned |
| Rane ONE | [`controllers/rane-one`](controllers/rane-one) | planned (no Mixxx mapping exists anywhere yet) |

Target: **Mixxx 2.5** (2.5.6 tested) on Linux (Linux Mint 22 tested). The mappings and skin are plain Mixxx files,
so they should also work on Mixxx 2.5 for macOS/Windows (the NS7 needs Numark's driver there).

## Quick start

1. **Mixxx 2.5**: on Ubuntu/Mint use the Mixxx PPA (the distro package is older). Details: [`docs/linux-setup.md`](docs/linux-setup.md).
2. **Numark NS7 on Linux**: install the [Ozzy](https://github.com/mischa85/Ozzy) driver (DKMS, survives kernel updates):
   same doc.
3. **Mapping**: copy `controllers/numark-ns7/mapping/*` into `~/.mixxx/controllers/`, then Mixxx → Preferences →
   Controllers → your NS7 → Load Mapping → **Numark NS7 (Serato style)** → Enabled → Apply.
4. **Skin**: copy `skins/serato-style/build/Serato` to `~/.mixxx/skins/Serato`, then Preferences → Interface → Skin → **Serato**.

## Make Mixxx feel like Serato (Preferences)

- **Colors** → Hotcue palette **Serato DJ Pro Hotcue Colors**, Hotcue default color **By hotcue number**,
  Track palette **Serato DJ Pro Track Colors**.
- **Waveforms** → type **RGB** (Serato's red/green/blue frequency colours).
- **Key Detection** → notation **Lancelot** (8A, 9A ... like Serato / Camelot).
- **Interface** → hide the menu bar.
- **Library**: Mixxx can read your Serato crates directly (sidebar → **Serato**) from the `_Serato_` folder on
  each drive, and Serato cue points and colours stored in your files are picked up automatically.

## Contributing

Got gear that should work this way? Open an issue with the controller model and a MIDI recording
(`aseqdump -p <port> > controls.txt` while you press every control once). Bug reports from real sets are gold.

## Credits

- **DJ Soul Rebel**: controller testing, vinyl and turntablism. Every platter, cue and scratch behaviour in the
  NS7 mapping was tuned against his hands-on testing on real hardware.
- NS7 MIDI tables: DJ QUARTZ ("NS7 MIDI Chart v1.1") and the Mixxx forum's NS7 mapping journal
  (links in [`controllers/numark-ns7/reference/SOURCES.md`](controllers/numark-ns7/reference/SOURCES.md)).
- Linux NS7 audio/MIDI: the [Ozzy](https://github.com/mischa85/Ozzy) driver.
- [Mixxx](https://mixxx.org) and its community.

## License and trademarks

GPL-2.0 (same as Mixxx), see [`LICENSE`](LICENSE). Not affiliated with or endorsed by Serato, Numark, Rane or
inMusic; their names are used only to say what this works with and what it is modelled on. No Serato logos or
artwork are included.
