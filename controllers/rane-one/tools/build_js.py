#!/usr/bin/env python3
"""Build mapping/Rane-ONE-Serato-style.js.

The platter engine, transport, cue logic, pitch and instant doubles are taken
from the NS7 mapping's script (one engine for both controllers: a fix there is a
fix here after a rebuild), renamed NS7S -> RONE, between the Rane ONE's own
parts in src/ (head.js: header + settings; device.js: MIDI layout, lights,
buttons, pads, FX, library).

Run: python3 tools/build_js.py
"""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
NS7 = os.path.join(ROOT, "..", "numark-ns7", "mapping", "Numark-NS7-Serato-style.js")
OUT = os.path.join(ROOT, "mapping", "Rane-ONE-Serato-style.js")

# (from marker, to marker) in the NS7 script; the "to" line is not included
SECTIONS = [
    ("// ---- constants", "// output (LED"),
    ("NS7S.deckIndex = function", "// ---- init / shutdown"),
    ("NS7S.connect = function", "// ---- Deck"),
    ("// ---- Deck", "NS7S.Deck.prototype.connectLeds = function"),
    ("NS7S.deck = function", "NS7S.sync = function"),
    ("// ---- pitch", "// ---- hot cues"),
    ("// LOAD A / B", "// ---- platter"),
    ("// ---- platter", None),
]


def section(src, a, b):
    i = src.index(a)
    j = src.index(b, i) if b else len(src)
    return src[i:j].rstrip() + "\n"


def main():
    ns7 = open(NS7).read()
    parts = [open(os.path.join(ROOT, "src", "head.js")).read()]
    engine = ["// ======== shared with the NS7 mapping (built from Numark-NS7-Serato-style.js) ========\n"]
    for a, b in SECTIONS:
        engine.append(section(ns7, a, b))
    shared = "\n".join(engine)
    shared = re.sub(r"\bNS7S\b", "RONE", shared).replace("the NS7 ", "the controller ")
    parts.append(shared)
    parts.append(open(os.path.join(ROOT, "src", "device.js")).read())
    out = "\n".join(parts)
    assert "NS7S" not in out
    open(OUT, "w").write(out)
    print(f"{OUT}: {out.count(chr(10))} lines")


if __name__ == "__main__":
    main()
