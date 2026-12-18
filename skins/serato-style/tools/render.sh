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
# shot <out.png>: the screen, plus every open menu / pop-up pasted on top. Menus have their own 32 bit windows,
# which a grab of the 24 bit root shows as black boxes when no compositor runs.
shot() {
  DISPLAY=$D xwd -root -silent | magick xwd:- "$1"
  for id in $(DISPLAY=$D xdotool search --onlyvisible --class "ixxx" 2>/dev/null); do
    eval "$(DISPLAY=$D xdotool getwindowgeometry --shell $id 2>/dev/null)" || continue
    [ "${WIDTH:-0}" -ge "$W" ] && continue; [ "${WIDTH:-0}" -lt 8 ] && continue
    DISPLAY=$D xwd -id $id -silent 2>/dev/null | magick xwd:- -alpha off "$1.pop.png" 2>/dev/null &&
      magick "$1" "$1.pop.png" -geometry +$X+$Y -composite "$1"; rm -f "$1.pop.png"
  done
}
# NOFS=1: not full screen, so the menu bar shows. THEME=dark|light: the desktop's colour scheme (default light, as a bare X server gives)
FS=--fullScreen; [ -n "$NOFS" ] && FS=
TH=; [ "$THEME" = dark ] && TH="--env=QT_QPA_PLATFORMTHEME=gtk3 --env=GTK_THEME=Adwaita:dark"
[ "$THEME" = light ] && TH="--env=QT_QPA_PLATFORMTHEME=gtk3 --env=GTK_THEME=Adwaita"
DISPLAY=$D ${HEAVY:-} flatpak run --env=QT_SCALE_FACTOR=$SCALE $TH --command=mixxx org.mixxx.Mixxx --settingsPath "$S" $FS \
  "$HERE/render/tracks/Test Track A - 124 BPM.wav" "$HERE/render/tracks/Test Track B - 128 BPM.wav" > "$HERE/render/run.log" 2>&1 &
sleep 20; for k in Escape Return; do DISPLAY=$D xdotool key $k; sleep 2; done
for w in $(DISPLAY=$D xdotool search --onlyvisible --name "^Mixxx" 2>/dev/null | head -1); do DISPLAY=$D xdotool windowmove $w 0 0 windowsize $w $W $H; done
for w in $(DISPLAY=$D xdotool search --onlyvisible --name "." 2>/dev/null); do n=$(DISPLAY=$D xdotool getwindowname $w); case "$n" in Mixxx) ;; *) DISPLAY=$D xdotool windowunmap $w 2>/dev/null;; esac; done
sleep $(( WAIT > 24 ? WAIT - 24 : 1 ))
[ -n "$TREE" ] && for w in $(DISPLAY=$D xdotool search --onlyvisible --name "" 2>/dev/null); do echo "$w $(DISPLAY=$D xdotool getwindowname $w) $(DISPLAY=$D xdotool getwindowgeometry $w | tr "\n" " ")"; done > "$HERE/render/tree.txt"
# optional drag with the mouse before the screenshot, e.g. DRAG="1100 600 1292 290" (from x y, to x y, screen pixels)
if [ -n "$DRAG" ]; then
  # Mixxx's menu bar shows in some runs and pushes everything down: measure it and shift the drag by it
  OFF=$(DISPLAY=$D xwd -root -silent | magick xwd:- -crop 1x80+700+0 +repage -threshold 50% txt:- | grep -c white)
  set -- $DRAG; set -- $1 $(( $2 + OFF )) $3 $(( $4 + OFF ))
  DISPLAY=$D xdotool mousemove $1 $2; sleep 0.5; DISPLAY=$D xdotool click 1; sleep 0.8; DISPLAY=$D xdotool mousedown 1; sleep 0.5
  for i in 1 2 3 4 5 6; do DISPLAY=$D xdotool mousemove_relative -- 4 -3; sleep 0.2; done
  for i in $(seq 1 30); do DISPLAY=$D xdotool mousemove $(( $1 + ($3 - $1) * i / 30 )) $(( $2 + ($4 - $2) * i / 30 )); sleep 0.1; done
  DISPLAY=$D xdotool mousemove_relative -- 2 2; sleep 0.4; DISPLAY=$D xdotool mousemove_relative -- -2 -2; sleep 0.8
  [ -n "$DRAGSHOT" ] && DISPLAY=$D xwd -root -silent | magick xwd:- "$DRAGSHOT"
  DISPLAY=$D xdotool mouseup 1; sleep 3
fi
shot "$OUT"
# optional extra screenshots in the same run: SHOTS="name:xdotool commands|name2:..." -> <out>-name.png after each
if [ -n "$SHOTS" ]; then
  IFS='|' read -ra ITEMS <<< "$SHOTS"
  for it in "${ITEMS[@]}"; do n="${it%%:*}"; c="${it#*:}"; DISPLAY=$D xdotool $c; sleep 1.5
    shot "${OUT%.png}-$n.png"; done
fi
flatpak kill org.mixxx.Mixxx 2>/dev/null; sleep 2; kill $XP 2>/dev/null
grep -iE "skin.*(error|warn|fail)|could not|invalid" "$S/mixxx.log" | grep -viE "alsa|portal|dbus" | head -15
echo "$OUT"
