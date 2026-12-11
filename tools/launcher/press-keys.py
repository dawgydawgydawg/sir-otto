#!/usr/bin/env python3
"""press-keys.py ctrl+p: press a key combination in the focused window (X11, through the XTest extension).

The sir-otto launcher uses it for the skin's settings gear: Mixxx has no control that opens Preferences,
so the gear makes the controller mapping log a line and the launcher answers it with Ctrl+P.
Standard library only (ctypes); needs libX11 and libXtst, which every X11 desktop has.
"""
import ctypes
import ctypes.util
import sys

NAMES = {"ctrl": "Control_L", "alt": "Alt_L", "shift": "Shift_L", "super": "Super_L"}


def main(combo):
    x11 = ctypes.cdll.LoadLibrary(ctypes.util.find_library("X11") or "libX11.so.6")
    xtst = ctypes.cdll.LoadLibrary(ctypes.util.find_library("Xtst") or "libXtst.so.6")
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XStringToKeysym.restype = ctypes.c_ulong
    x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
    x11.XKeysymToKeycode.restype = ctypes.c_ubyte
    x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    x11.XFlush.argtypes = [ctypes.c_void_p]
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]

    display = x11.XOpenDisplay(None)
    if not display:
        sys.exit("press-keys: no X display (is DISPLAY set?)")
    codes = []
    for key in combo.lower().split("+"):
        sym = x11.XStringToKeysym(NAMES.get(key, key).encode())
        code = x11.XKeysymToKeycode(display, sym) if sym else 0
        if not code:
            sys.exit(f"press-keys: unknown key {key!r}")
        codes.append(code)
    for code in codes:
        xtst.XTestFakeKeyEvent(display, code, 1, 0)
    for code in reversed(codes):
        xtst.XTestFakeKeyEvent(display, code, 0, 0)
    x11.XFlush(display)
    x11.XCloseDisplay(display)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ctrl+p")
