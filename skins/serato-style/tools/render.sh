#!/bin/bash
# render.sh <skin name> <out.png> [seconds]: screenshot Mixxx (Flathub 2.5) with a skin on a virtual 1920x1080 screen,
# two test tracks loaded. Skins come from skin/build/<name> (or Mixxx's own). Settings: copy of render/settings-template.
HERE=$(cd "$(dirname "$0")/.." && pwd)
SKIN="$1"; OUT="$2"; WAIT="${3:-40}"
S=$HERE/render/settings; rm -rf "$S"; cp -r "$HERE/render/settings-template" "$S"; mkdir -p "$S/skins"
B="${BUILD:-build}"; [ -d "$HERE/$B/$SKIN" ] && cp -r "$HERE/$B/$SKIN" "$S/skins/"   # BUILD=build-local: your own copy
sed -i "s|^ResizableSkin .*|ResizableSkin $SKIN|" "$S/mixxx.cfg"
# optional extra settings, e.g. CFG="[Skin] sirotto_mode 1" (group, key, value)
if [ -n "$CFG" ]; then set -- $CFG; while [ $# -ge 3 ]; do printf "\n%s\n%s %s\n" "$1" "$2" "$3" >> "$S/mixxx.cfg"; shift 3; done; fi
SCALE="${SCALE:-1}"; W=$((1920*SCALE)); H=$((1080*SCALE))
D=:93; Xvfb $D -screen 0 ${W}x${H}x24 -nolisten tcp >/dev/null 2>&1 & XP=$!; sleep 1
DISPLAY=$D ${HEAVY:-} flatpak run --env=QT_SCALE_FACTOR=$SCALE --command=mixxx org.mixxx.Mixxx --settingsPath "$S" --fullScreen \
  "$HERE/render/tracks/Test Track A - 124 BPM.wav" "$HERE/render/tracks/Test Track B - 128 BPM.wav" > "$HERE/render/run.log" 2>&1 &
sleep 20; for k in Escape Return; do DISPLAY=$D xdotool key $k; sleep 2; done
for w in $(DISPLAY=$D xdotool search --onlyvisible --name "^Mixxx" 2>/dev/null | head -1); do DISPLAY=$D xdotool windowmove $w 0 0 windowsize $w $W $H; done
for w in $(DISPLAY=$D xdotool search --onlyvisible --name "." 2>/dev/null); do n=$(DISPLAY=$D xdotool getwindowname $w); case "$n" in Mixxx) ;; *) DISPLAY=$D xdotool windowunmap $w 2>/dev/null;; esac; done
sleep $(( WAIT > 24 ? WAIT - 24 : 1 ))
[ -n "$TREE" ] && for w in $(DISPLAY=$D xdotool search --onlyvisible --name "" 2>/dev/null); do echo "$w $(DISPLAY=$D xdotool getwindowname $w) $(DISPLAY=$D xdotool getwindowgeometry $w | tr "\n" " ")"; done > "$HERE/render/tree.txt"
DISPLAY=$D xwd -root -silent | magick xwd:- "$OUT"
flatpak kill org.mixxx.Mixxx 2>/dev/null; sleep 2; kill $XP 2>/dev/null
grep -iE "skin.*(error|warn|fail)|could not|invalid" "$S/mixxx.log" | grep -viE "alsa|portal|dbus" | head -15
echo "$OUT"
