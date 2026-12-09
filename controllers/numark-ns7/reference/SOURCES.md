# Sources

Third-party material this mapping was built from. It is linked, not copied (it is not covered by this repo's license):

- **NS7 MIDI input/output tables** (two CSV files) and the platter timing constants: first post of the Mixxx forum
  thread "WIP journal: detailed mapping for the Numark NS7",
  https://mixxx.discourse.group/t/wip-journal-detailed-mapping-for-the-numark-ns7/33063
- **DJ QUARTZ "NS7 MIDI Chart v1.1"** (PDF), linked from https://mixxx.discourse.group/t/numark-ns7-iii-mapping/29183
- **Numark NS7 quickstart guide and reference manual**: Numark's support pages for the NS7 (https://www.numark.com).
- **Ozzy**, the Linux driver for the NS7's audio and MIDI: https://github.com/mischa85/Ozzy

Ours (same license as the repo):

- `captures/`: MIDI recordings of a real NS7 made with `aseqdump`; `test/replay.js` replays them through the script.
- `reverse-engineering/`: scripts that decode `kConfigurationData` from Numark's macOS driver `Info.plist`
  (pass the plist path; the driver itself is not included).
