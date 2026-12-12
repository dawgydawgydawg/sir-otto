#!/bin/bash
# sir-otto installer for Linux: makes Mixxx look and play like Serato DJ Pro.
#
#   bash install.sh              finds your controller and your Mixxx, asks before it changes anything
#   bash install.sh rane-one     Rane ONE          bash install.sh ns7     Numark NS7
#   bash install.sh skin         only the look     bash install.sh all     the look and both mappings
#   bash install.sh --yes ...    no questions (takes the answer in capitals each time)
#   bash install.sh --uninstall  puts back what it replaced
#
# Without a download: one line in a terminal does the same,
#   wget -qO- https://github.com/dawgydawgydawg/sir-otto/releases/latest/download/install.sh | bash
#
# What it does, all inside your own home folder and with no password:
#   - copies the skin and the controller mapping into Mixxx's settings folder;
#   - copies what it replaces into a backup folder first, and your Mixxx settings file too;
#   - selects the skin and the mapping in Mixxx's settings, and Serato's cue colours and key names;
#   - for a controller: installs the sir-otto launcher, which gives Mixxx the right sound setup.
# The only step that asks for your password is installing Mixxx itself, if you don't have it, and it asks first.
set -u
REPO="dawgydawgydawg/sir-otto"
BUNDLE_URL="https://github.com/$REPO/releases/latest/download/sir-otto-all.tar.gz"
PAGE="https://github.com/$REPO"

YES=0; GEAR=""; UNINSTALL=0
for a in "$@"; do
    case "$a" in
        --yes|-y) YES=1 ;;
        --uninstall) UNINSTALL=1 ;;
        rane-one|ns7|skin|all) GEAR="$a" ;;
        -h|--help) sed -n '2,19p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $a (try --help)"; exit 2 ;;
    esac
done

if [ -t 1 ]; then B=$'\033[1m'; G=$'\033[32m'; Y=$'\033[33m'; R=$'\033[31m'; N=$'\033[0m'; else B=""; G=""; Y=""; R=""; N=""; fi
say()  { printf '%s\n' "$*"; }
step() { printf '\n%s== %s ==%s\n' "$B" "$*" "$N"; }
ok()   { printf '%s  ok%s  %s\n' "$G" "$N" "$*"; }
warn() { printf '%s  !!%s  %s\n' "$Y" "$N" "$*"; }
die()  { printf '%s  stop%s  %s\n' "$R" "$N" "$*"; exit 1; }
# Questions are read from the terminal itself, so they also work when this script is piped into bash.
TTY=/dev/tty; { : < "$TTY"; } 2>/dev/null || TTY=""
ask() {   # ask "question" default(y|n): 0 = yes
    local q="$1" def="${2:-y}" hint="[Y/n]" a=""
    [ "$def" = n ] && hint="[y/N]"
    if [ "$YES" = 1 ] || [ -z "$TTY" ]; then [ "$def" = y ]; return; fi
    printf '%s %s ' "$q" "$hint"; read -r a < "$TTY" || a=""
    case "${a:-$def}" in y|Y|yes|Yes) return 0 ;; *) return 1 ;; esac
}
choose() {   # choose "question" default option...: prints the number picked
    local q="$1" def="$2" a="" i=1; shift 2
    for o in "$@"; do printf '  %d) %s\n' "$i" "$o" >&2; i=$((i + 1)); done
    if [ "$YES" = 1 ] || [ -z "$TTY" ]; then echo "$def"; return; fi
    printf '%s [%s] ' "$q" "$def" >&2; read -r a < "$TTY" || a=""
    case "$a" in ''|*[!0-9]*) echo "$def" ;; *) if [ "$a" -ge 1 ] && [ "$a" -le $# ]; then echo "$a"; else echo "$def"; fi ;; esac
}

# ------------------------------------------------------------------------------------------ settings file
cfg_get() {   # cfg_get file [Section] Key
    [ -f "$1" ] || return 0
    awk -v s="$2" -v k="$3" '/^\[/ {sec = $0; next} sec == s && index($0, k " ") == 1 {print substr($0, length(k) + 2); exit}' "$1"
}
cfg_set() {   # cfg_set file [Section] Key value   (adds the section or the key when missing)
    local f="$1" tmp; tmp=$(mktemp "$f.XXXXXX") || return 1
    [ -f "$f" ] || : > "$f"
    awk -v s="$2" -v k="$3" -v v="$4" '
        function put() { print k " " v; done = 1 }
        /^\[/ { if (sec == s && !done) put(); sec = $0; print; next }
        sec == s && (index($0, k " ") == 1 || $0 == k) { if (!done) put(); next }
        { print }
        END { if (!done) { if (sec != s) { print ""; print s }; put() } }' "$f" > "$tmp" && cat "$tmp" > "$f"
    rm -f "$tmp"
}

# ------------------------------------------------------------------------------------------ find Mixxx
KIND=""; MIXXX_DIR=""; MIXXX_HOME_SEEN=""; VERSION=""
pkg_version() {
    { dpkg-query -W -f='${Version}' mixxx 2>/dev/null || rpm -q --qf '%{VERSION}' mixxx 2>/dev/null ||
      pacman -Q mixxx 2>/dev/null | awk '{print $2}'; } | grep -o '^[0-9]*:\{0,1\}[0-9]\+\.[0-9]\+\(\.[0-9]\+\)\{0,1\}' | sed 's/^[0-9]*://' | head -1
}
at_least_25() { [ -z "$1" ] && return 0; awk -v v="$1" 'BEGIN { split(v, a, "."); exit !(a[1] > 2 || (a[1] == 2 && a[2] >= 5)) }'; }
find_mixxx() {
    KIND=""; local fv=""
    if command -v flatpak >/dev/null 2>&1 && flatpak info org.mixxx.Mixxx >/dev/null 2>&1; then
        fv=$(flatpak info org.mixxx.Mixxx 2>/dev/null | awk '/Version:/ {print $2; exit}')
    fi
    if command -v mixxx >/dev/null 2>&1; then
        VERSION=$(pkg_version)
        if at_least_25 "$VERSION" || [ -z "$fv" ]; then KIND=native; fi
    fi
    if [ -z "$KIND" ] && [ -n "$fv" ]; then KIND=flatpak; VERSION="$fv"; fi
    case "$KIND" in
        native)  MIXXX_DIR="$HOME/.mixxx"; MIXXX_HOME_SEEN="$HOME/.mixxx" ;;
        flatpak) MIXXX_DIR="$HOME/.var/app/org.mixxx.Mixxx/.mixxx"; MIXXX_HOME_SEEN="$HOME/.mixxx" ;;
    esac
    [ -n "$KIND" ]
}
mixxx_running() {
    pgrep -x mixxx >/dev/null 2>&1 && return 0
    command -v flatpak >/dev/null 2>&1 && flatpak ps 2>/dev/null | grep -q org.mixxx.Mixxx
}
ubuntu_like() { ( . /etc/os-release 2>/dev/null; case " ${ID:-} ${ID_LIKE:-} " in *" ubuntu "*) exit 0 ;; esac; exit 1 ); }

# ------------------------------------------------------------------------------------------ uninstall
if [ "$UNINSTALL" = 1 ]; then
    step "Removing sir-otto"
    find_mixxx || die "No Mixxx found, so nothing to remove."
    state="$MIXXX_DIR/sir-otto-installed"
    [ -f "$state" ] || die "sir-otto was not installed by this installer ($state is missing)."
    mixxx_running && die "Please close Mixxx first, then run this again."
    bk="$MIXXX_DIR/sir-otto-backup/removed-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$bk"
    while IFS= read -r f; do [ -e "$MIXXX_DIR/$f" ] && mv "$MIXXX_DIR/$f" "$bk/" && ok "moved $f to the backup folder"; done < <(sed -n 's/^file=//p' "$state")
    old=$(sed -n 's/^previous_skin=//p' "$state")
    if [ "$(cfg_get "$MIXXX_DIR/mixxx.cfg" "[Config]" ResizableSkin)" = "Serato" ]; then
        cfg_set "$MIXXX_DIR/mixxx.cfg" "[Config]" ResizableSkin "${old:-LateNight}"; ok "skin set back to ${old:-LateNight}"
    fi
    [ -f "$HOME/.local/share/sir-otto/launcher/install.sh" ] && sh "$HOME/.local/share/sir-otto/launcher/install.sh" --uninstall
    mv "$state" "$bk/"
    say; say "Done. What was removed is in $bk"
    exit 0
fi

# ------------------------------------------------------------------------------------------ the files
step "sir-otto: Mixxx with the Serato feel"
[ -z "$TTY" ] && [ "$YES" = 0 ] && die "There is no terminal to ask you anything. Run it in a terminal, or add --yes to accept every default."
HERE=""; [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ] && HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SRC=""; TMP=""
if [ -n "$HERE" ] && [ -f "$HERE/skins/serato-style/build/Serato/skin.xml" ]; then
    SRC="$HERE"
else
    say "Downloading sir-otto ..."
    TMP=$(mktemp -d) || die "Could not make a temporary folder."
    trap 'rm -rf "$TMP"' EXIT
    if command -v wget >/dev/null 2>&1; then wget -q -O "$TMP/s.tar.gz" "$BUNDLE_URL"
    elif command -v curl >/dev/null 2>&1; then curl -fsSL -o "$TMP/s.tar.gz" "$BUNDLE_URL"
    else die "Neither wget nor curl is installed. Download a bundle from $PAGE/releases instead."; fi
    tar -xzf "$TMP/s.tar.gz" -C "$TMP" 2>/dev/null || die "The download failed. Check your internet connection, or get a bundle from $PAGE/releases"
    SRC=$(dirname "$(find "$TMP" -path '*/skins/serato-style/build/Serato/skin.xml' | head -1)")/../../../..
    SRC=$(cd "$SRC" && pwd)
fi
[ -f "$SRC/skins/serato-style/build/Serato/skin.xml" ] || die "The sir-otto files are incomplete."
[ -z "$GEAR" ] && [ -f "$SRC/.gear" ] && GEAR=$(head -1 "$SRC/.gear")

# ------------------------------------------------------------------------------------------ which gear
usb_has() { local d; for d in /sys/bus/usb/devices/*; do [ -r "$d/idVendor" ] && [ "$(cat "$d/idVendor"):$(cat "$d/idProduct")" = "$1" ] && return 0; done; return 1; }
have() { [ -d "$SRC/controllers/$1/mapping" ]; }
if [ -z "$GEAR" ]; then
    one=0; ns7=0; usb_has 1cc5:0022 && one=1; usb_has 15e4:0071 && ns7=1
    if [ $one = 1 ] && [ $ns7 = 1 ]; then GEAR=all; say "Found a Rane ONE and a Numark NS7 plugged in."
    elif [ $one = 1 ]; then GEAR=rane-one; say "Found a Rane ONE plugged in."
    elif [ $ns7 = 1 ]; then GEAR=ns7; say "Found a Numark NS7 plugged in."
    else
        say "No Rane ONE or Numark NS7 is plugged in. What do you want to set up?"
        case $(choose "Number:" 1 "Only the Serato look (no controller, or another controller)" "Rane ONE" "Numark NS7" "Everything") in
            2) GEAR=rane-one ;; 3) GEAR=ns7 ;; 4) GEAR=all ;; *) GEAR=skin ;;
        esac
    fi
fi
WANT=""
case "$GEAR" in rane-one) WANT="rane-one" ;; ns7) WANT="numark-ns7" ;; all) WANT="rane-one numark-ns7" ;; esac
for w in $WANT; do have "$w" || die "This download does not contain the $w mapping. Get the right bundle from $PAGE/releases"; done

# ------------------------------------------------------------------------------------------ Mixxx itself
step "Mixxx"
if ! find_mixxx || ! at_least_25 "$VERSION"; then
    if [ -n "$KIND" ]; then warn "Your Mixxx is version $VERSION. sir-otto needs Mixxx 2.5 or newer."; else say "Mixxx is not installed yet."; fi
    if ubuntu_like && command -v apt >/dev/null 2>&1; then
        say "I can install Mixxx 2.5 from the Mixxx team's own package source (PPA). This asks for your password:"
        say "    sudo add-apt-repository -y ppa:mixxx/mixxx && sudo apt update && sudo apt install -y mixxx"
        if ask "Install Mixxx now?" y; then
            sudo add-apt-repository -y ppa:mixxx/mixxx && sudo apt update && sudo apt install -y mixxx || die "Installing Mixxx failed. See $PAGE/blob/main/docs/linux-setup.md"
        else die "Install Mixxx 2.5 first, then run this again."; fi
    elif command -v flatpak >/dev/null 2>&1; then
        say "I can install Mixxx from Flathub, for your user only (no password)."
        if ask "Install Mixxx now?" y; then
            flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo &&
                flatpak install -y --user flathub org.mixxx.Mixxx || die "Installing Mixxx failed. See https://mixxx.org/download/"
        else die "Install Mixxx 2.5 first, then run this again."; fi
    else
        die "Please install Mixxx 2.5 or newer first (https://mixxx.org/download/), then run this again."
    fi
    find_mixxx || die "Mixxx still cannot be found. Install it, then run this again."
fi
ok "Mixxx ${VERSION:-(version unknown)} ($KIND), settings in $MIXXX_DIR"
if mixxx_running; then
    warn "Mixxx is running. It would overwrite the settings when it closes."
    [ "$YES" = 1 ] || [ -z "$TTY" ] && die "Close Mixxx, then run this again."
    while mixxx_running; do printf 'Close Mixxx, then press Enter. '; read -r _ < "$TTY"; done
fi

# ------------------------------------------------------------------------------------------ plan and go
step "This is what will happen"
say "  - the Serato-style skin goes into $MIXXX_DIR/skins/Serato"
for w in $WANT; do say "  - the $w mapping goes into $MIXXX_DIR/controllers"; done
say "  - Mixxx is set to use them, with Serato's cue colours and key names (8A, 9A ...)"
[ -n "$WANT" ] && [ "$KIND" = native ] && say "  - the sir-otto launcher is installed: your Mixxx icon then picks the right sound setup for the controller"
say "  - anything replaced is copied to $MIXXX_DIR/sir-otto-backup first"
ask "Go ahead?" y || die "Nothing was changed."

STAMP=$(date +%Y%m%d-%H%M%S); BK="$MIXXX_DIR/sir-otto-backup/$STAMP"
CFG="$MIXXX_DIR/mixxx.cfg"; STATE="$MIXXX_DIR/sir-otto-installed"
mkdir -p "$MIXXX_DIR/skins" "$MIXXX_DIR/controllers" "$BK" || die "Cannot write to $MIXXX_DIR"
[ -f "$CFG" ] && cp -p "$CFG" "$BK/mixxx.cfg"
PREV_SKIN=$(cfg_get "$CFG" "[Config]" ResizableSkin)
[ -f "$STATE" ] && PREV_SKIN=$(sed -n 's/^previous_skin=//p' "$STATE")     # a second run keeps the first answer
{ echo "installed=$STAMP"; echo "previous_skin=$PREV_SKIN"; echo "file=skins/Serato"; } > "$STATE.new"

step "Copying"
[ -e "$MIXXX_DIR/skins/Serato" ] && mv "$MIXXX_DIR/skins/Serato" "$BK/skin-Serato"
cp -r "$SRC/skins/serato-style/build/Serato" "$MIXXX_DIR/skins/Serato" || die "Could not copy the skin."
ok "skin"
put_ctl() {   # copy one controller file, keeping a copy of the one it replaces
    local n; n=$(basename "$1")
    [ -e "$MIXXX_DIR/controllers/$n" ] && cp -p "$MIXXX_DIR/controllers/$n" "$BK/$n"
    cp "$1" "$MIXXX_DIR/controllers/$n" || die "Could not copy $n"
    echo "file=controllers/$n" >> "$STATE.new"
}
if [ -n "$WANT" ]; then
    put_ctl "$SRC/controllers/common/sir-otto-skin.js"
    for w in $WANT; do for f in "$SRC/controllers/$w/mapping/"*; do put_ctl "$f"; done; ok "$w mapping"; done
fi
mv "$STATE.new" "$STATE"

step "Mixxx settings"
cfg_set "$CFG" "[Config]" ResizableSkin Serato
cfg_set "$CFG" "[Config]" HotcueColorPalette "Serato DJ Pro Hotcue Colors"
cfg_set "$CFG" "[Config]" TrackColorPalette "Serato DJ Pro Track Colors"
cfg_set "$CFG" "[Key]" KeyNotation Lancelot
if [ -z "$(cfg_get "$CFG" "[Library]" Font)" ]; then      # Serato's library text size, unless you chose one already
    cfg_set "$CFG" "[Library]" Font "Liberation Sans,13,-1,5,50,0,0,0,0,0"; cfg_set "$CFG" "[Library]" RowHeight 30
fi
ok "skin, cue colours, key names, library text size"
enable_ctl() {   # Mixxx remembers a mapping per device name
    cfg_set "$CFG" "[ControllerPreset]" "$1" "$MIXXX_HOME_SEEN/controllers/$2"
    cfg_set "$CFG" "[Controller]" "$1" 1
}
for w in $WANT; do
    case "$w" in
        rane-one)   enable_ctl Rane_ONE_MIDI_1 "Rane ONE (Serato style).midi.xml"; ok "Rane ONE mapping switched on" ;;
        numark-ns7) enable_ctl Numark_USB_Audio_Device "Numark NS7 (Serato style).midi.xml"; ok "Numark NS7 mapping switched on" ;;
    esac
done

LAUNCHER=0
if [ -n "$WANT" ] && [ "$KIND" = native ] && [ -d "$SRC/tools/launcher" ]; then
    step "Launcher (the right sound setup for your controller)"
    L="$HOME/.local/share/sir-otto/launcher"
    mkdir -p "$HOME/.local/share/sir-otto" && rm -rf "$L.new" && cp -r "$SRC/tools/launcher" "$L.new" &&
        { [ -d "$L" ] && mv "$L" "$BK/launcher"; mv "$L.new" "$L"; } && chmod +x "$L/sir-otto-mixxx" && sh "$L/install.sh" >/dev/null && LAUNCHER=1
    [ $LAUNCHER = 1 ] && ok "installed: start Mixxx from its normal icon" || warn "the launcher could not be installed; set the sound up by hand (see below)"
fi

# ------------------------------------------------------------------------------------------ gear checks
NOTES=()
for w in $WANT; do
    case "$w" in
        rane-one)
            if ! awk -v v="$(uname -r)" 'BEGIN { split(v, a, /[.-]/); exit !(a[1] > 6 || (a[1] == 6 && a[2] >= 12)) }'; then
                n="Rane ONE: its sound needs Linux kernel 6.12 or newer; yours is $(uname -r). The controls work, the sound will not."
                ubuntu_like && n="$n Fix: sudo apt install linux-generic-hwe-24.04, then restart the computer."
                NOTES+=("$n")
            fi
            NOTES+=("Rane ONE: set both source switches on the mixer to the USB port your computer is plugged into.") ;;
        numark-ns7)
            if ! { [ -d /sys/module/snd_usb_ozzy ] || modinfo snd-usb-ozzy >/dev/null 2>&1; }; then
                NOTES+=("Numark NS7: Linux needs the Ozzy driver before it sees the NS7 at all. Four commands, in $PAGE/blob/main/docs/linux-setup.md")
            fi ;;
    esac
done
if [ -n "$WANT" ] && [ $LAUNCHER = 0 ]; then
    NOTES+=("Sound: in Mixxx, Preferences > Sound Hardware, pick your controller as the output. The settings per controller are in $PAGE#quick-start")
fi

step "Done"
say "Start Mixxx. It opens with the Serato look; the buttons at the top left switch between Vertical, Horizontal,"
say "Extended and Library view. The first time, Mixxx asks where your music is."
if [ -n "$WANT" ]; then
    say "Plug the controller in before you start Mixxx. If it does nothing: Preferences > Controllers > your controller >"
    say "Load Mapping > the one that ends in \"(Serato style)\" > tick Enabled."
fi
for n in "${NOTES[@]:-}"; do [ -n "$n" ] && warn "$n"; done
say
say "Your old files and settings: $BK"
say "To undo all of this: bash install.sh --uninstall   (or the one-line command with:  | bash -s -- --uninstall)"
