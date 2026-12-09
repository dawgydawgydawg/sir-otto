#!/bin/bash
# One-time: Mixxx settings template with the test tracks in the library (answers the first-run folder dialog).
HERE=$(cd "$(dirname "$0")/.." && pwd); S=$HERE/render/settings-template
rm -rf "$S"; mkdir -p "$S"; printf '[Config]\nResizableSkin LateNight\n' > "$S/mixxx.cfg"
D=:94; Xvfb $D -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 & XP=$!; sleep 1
DISPLAY=$D flatpak run --command=mixxx org.mixxx.Mixxx --settingsPath "$S" > "$HERE/render/first.log" 2>&1 &
sleep 14
DISPLAY=$D xdotool type --delay 20 "$HERE/render/tracks"; DISPLAY=$D xdotool key Return
sleep 10
DISPLAY=$D xwd -root -silent | magick xwd:- "$HERE/render/first.png"
flatpak kill org.mixxx.Mixxx; sleep 3; kill $XP
ls "$S"
