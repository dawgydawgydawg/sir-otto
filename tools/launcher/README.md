# sir-otto launcher: one Mixxx, the right sound setup for each controller

Mixxx keeps a single sound setup (Preferences → Sound Hardware), but the controllers need different ones:

| Controller | Sample rate | Mixxx outputs | Why |
|---|---|---|---|
| Numark NS7 | 44.1 kHz | Main → channels 1-2, Booth → 3-4 | Mixxx mixes; the NS7 is a sound card |
| Rane ONE | 48 kHz | Main → channels 1-2, Headphones → 3-4 | the ONE's CUE MIX knob blends the two in the headphones |

`sir-otto-mixxx` starts Mixxx for you:

1. it sees which controller is plugged in (by USB id);
2. it puts that controller's sound setup in place and starts Mixxx;
3. when you close Mixxx it saves the sound setup back for that controller.

So anything you change under Sound Hardware is remembered per controller. Library, crates, cue points, skin
and the controller mappings are shared anyway (Mixxx already remembers a mapping per device).
With two controllers plugged in it asks which one you are playing on.

Each laptop keeps its own setups in `~/.config/sir-otto/sound/`, because sound devices differ between
machines. On a new laptop: install, start once per controller, check Sound Hardware, close Mixxx. Done.

## The skin's settings gear

The sir-otto skin has Serato's ⚙ gear (top right). Mixxx has no control that opens Preferences, so: the gear sets
`[Skin],sirotto_prefs`, the NS7 / Rane ONE mapping logs `sir-otto: open preferences`, and the launcher, which
watches Mixxx's log while Mixxx runs, presses Ctrl+P (`press-keys.py`: X11 only, standard Python, no installs).
The launcher starts Mixxx with `--log-flush-level warning` so the line arrives at once.

## Install (per laptop, no password needed)

```sh
sh tools/launcher/install.sh
```

It links `~/.local/bin/sir-otto-mixxx` and the starting setups to this folder (so a `git pull` updates them;
don't move the folder), and a Mixxx menu entry that uses the
launcher (same file name as the system one, so the menu and pinned panel icons pick it up).
The first time, your current Mixxx sound setup is kept for whichever controller it names.

```sh
sir-otto-mixxx --status              # what is plugged in, what is saved, what Mixxx uses now
sir-otto-mixxx --controller ns7      # pick one by hand (ids: ns7, rane-one)
sh tools/launcher/install.sh --uninstall
```

Delete `~/.config/sir-otto/sound/<id>.xml` to go back to the default for that controller.
When a new version changes a controller's default, a saved setup that is just the older default is replaced
(the old defaults are kept in `defaults/superseded/`); setups you changed yourself are kept.

Adding a controller: one line in the `CONTROLLERS` table at the top of `sir-otto-mixxx`, plus an optional
default in `defaults/`.

## Library text size
The first time it starts Mixxx, the launcher sets the library font to Serato's size (about 17 px text, 30 px rows):
Mixxx starts with the small system font. After that it keeps whatever is saved in Preferences → Library.
The skin's `A−` / `A+` change the size until Mixxx closes; to keep a size, set it in Preferences → Library.
