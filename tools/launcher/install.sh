#!/bin/sh
# Install the sir-otto Mixxx launcher for the current user (no password needed):
#   ~/.local/bin/sir-otto-mixxx                  the launcher (a link to this folder)
#   ~/.local/share/sir-otto/sound-defaults       starting sound setups per controller (a link to defaults/)
#   ~/.local/share/applications/org.mixxx.Mixxx.desktop
#                                                makes the Mixxx menu entry / panel icon use the launcher
# Undo: sh install.sh --uninstall
set -e
here=$(cd "$(dirname "$0")" && pwd)
bin="$HOME/.local/bin/sir-otto-mixxx"
share="$HOME/.local/share/sir-otto/sound-defaults"
desk="$HOME/.local/share/applications/org.mixxx.Mixxx.desktop"

if [ "${1:-}" = "--uninstall" ]; then
    rm -f "$bin" "$desk"; rm -rf "$share"
    echo "Removed the launcher. Your saved sound setups stay in ~/.config/sir-otto/sound."
    exit 0
fi

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/sir-otto" "$HOME/.local/share/applications"
# links, not copies: updating this folder (git pull) updates the launcher; don't move the folder
ln -sfn "$here/sir-otto-mixxx" "$bin"
rm -rf "$share"; ln -sfn "$here/defaults" "$share"

src=/usr/share/applications/org.mixxx.Mixxx.desktop
[ -r "$src" ] || src=$(ls /var/lib/flatpak/exports/share/applications/org.mixxx.Mixxx.desktop 2>/dev/null || true)
if [ -r "$src" ]; then
    # same file name as the system entry, so menus and pinned panel icons pick this one
    sed -e "s|^Exec=.*|Exec=$bin|" -e '/^TryExec=/d' "$src" > "$desk"
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
    echo "Mixxx's menu entry now starts it through sir-otto."
else
    echo "Mixxx's menu entry not found; start Mixxx with: $bin"
fi
echo "Installed. Check with: $bin --status"
