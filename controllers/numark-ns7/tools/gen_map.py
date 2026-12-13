#!/usr/bin/env python3
"""gen_map.py: draws docs/ns7-map.html, a clickable map of the Numark NS7.

One self-contained page (no network): the top, front and rear panels, every control with the number Numark's
reference manual gives it, its name, and what the sir-otto mapping does with it today. It exists so that
"the lights over the master" and "number 40" mean the same thing to everyone. Update the table below with
every hardware finding, then run this script.
"""
import html
import json
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "ns7-map.html")

# state: ok = built, as Numark describes it | diff = built, but not the way Numark / Serato does it
#        gap = not built | hw = inside the NS7, nothing for the mapping to do | fixed = changed on the date given
# (id, name, what Numark's manual says, what sir-otto does today, state)
INFO = [
    ("1", "GAIN", "Level of the channel before the fader and EQ.", "Mixxx channel gain, full resolution.", "ok"),
    ("2", "TREBLE", "High frequencies of the channel.", "Mixxx high EQ.", "ok"),
    ("3", "MID", "Middle frequencies of the channel.", "Mixxx mid EQ.", "ok"),
    ("4", "BASS", "Low frequencies of the channel.", "Mixxx low EQ.", "ok"),
    ("5", "CHANNEL FADER", "Volume of the channel.", "Mixxx channel volume, full resolution.", "ok"),
    ("6", "CROSSFADER", "Blends the two channels.",
     "Mixxx crossfader. Follows the CONTOUR knob (F9), the REVERSE switch (F10) and fader start (F7).", "ok"),
    ("7", "MASTER", "Volume of the main output.", "Mixxx main gain.", "ok"),
    ("8", "BOOTH", "Volume of the booth output.", "Mixxx booth gain.", "ok"),
    ("9", "HEADPHONE MIX (CH1 / CH2)", "Slide left to hear channel 1 in the headphones, right for channel 2.",
     "Left = deck 1 in the headphones, middle = both, right = deck 2.", "ok"),
    ("10", "HEADPHONE MODE", "MASTER = hear the main mix; CH1 CH2 = hear the cue channels.",
     "Switches the headphones between the main mix and the cue channels.", "ok"),
    ("11", "METER MODE", "MASTER = the meters show the main mix; CH1-CH2 = one channel per meter.",
     "Same: main mix left/right, or deck 1 in the left meter and deck 2 in the right.", "ok"),
    ("12", "LED METERS", "Level of the main mix or of the two channels.", "Driven by Mixxx's level meters.", "ok"),
    ("13", "PLATTER", "Motorised platter with slipmat and vinyl; moves the track.",
     "The track follows the platter: scratch, backspin, nudge, hold. Each motor calibrates itself.", "ok"),
    ("14", "PLAY / PAUSE", "Starts and pauses; START TIME and STOP TIME set how fast.",
     "Vinyl start and vinyl stop with the motor.", "ok"),
    ("15", "CUE", "Paused: sets the temporary cue. Playing: back to the cue and pause. Hold: play from the cue.",
     "The same, plus: with a hand on the platter the track parks on the cue under your hand.", "ok"),
    ('16', 'SYNC',
     "Matches this deck's tempo to the other deck, once.",
     'One press matches the tempo once. It does not lock the decks together and does not move the beats.', 'fixed'),
    ("17", "START TIME / STOP TIME", "How quickly the platter gets up to speed and how slowly it stops.",
     "Sent to the motor as its soft start and soft stop time.", "ok"),
    ("18", "BLEEP / REVERSE", "REVERSE: plays backwards while the switch sits there. BLEEP (held): backwards, then "
     "carries on where the track would have been.",
     "Both. REVERSE returns to forwards as soon as the switch is back in the middle.", "fixed"),
    ('19', 'DELETE CUE',
     'A press arms it (lit): the next hot cue pressed is erased. Held: erases every hot cue pressed.',
     'The same. A second press without erasing anything disarms it.', 'fixed'),
    ("20", "HOT CUES 1-5",
     "Unlit: sets a cue. Lit: jumps to it. Paused and held: plays from it while held. (The manual says white when "
     "stored and red while DELETE is armed.)",
     "Red when a cue is stored, white while you play from it with the button held: the owner's choice, as he knows "
     "it from Serato. New cues get Serato's colour on screen.", "fixed"),
    ("21", "LOOP ON / OFF", "Turns the selected loop on or off.", "Turns the loop on or off (Mixxx reloop toggle).", "ok"),
    ("22", "IN  (auto: 1 beat)", "Sets the loop's start. In AUTOLOOP mode: a 1-beat loop.", "The same.", "ok"),
    ("23", "OUT  (auto: 2 beats)", "Sets the loop's end. In AUTOLOOP mode: a 2-beat loop.", "The same.", "ok"),
    ('24', 'SELECT  (auto: 4 beats)',
     'Steps through the loops saved in the track. In AUTOLOOP mode: a 4-beat loop.',
     "Manual mode: steps through the track's saved loops (the skin's loop slots 1-8) and makes the next one the current loop without switching it on; it also cancels a loop that only has its IN point. Autoloop mode: a 4-beat loop.", 'fixed'),
    ('25', 'RELOOP  (auto: 8 beats)',
     "Jumps to the loop's start and turns it on; already looping, it jumps back to the start. In AUTOLOOP mode: an 8-beat loop.",
     'The same.', 'fixed'),
    ("26", "MODE (MANUAL / AUTOLOOP)", "Switches the four loop buttons between manual and autoloop.", "The same.", "ok"),
    ("27", "1/2 X", "Halves the loop.", "Halves the loop.", "ok"),
    ("28", "2 X", "Doubles the loop.", "Doubles the loop.", "ok"),
    ('29', 'SHIFT LEFT',
     'Moves the loop left by its own length.',
     'The same, whether the loop is on or not. Nothing without a loop.', 'fixed'),
    ('30', 'SHIFT RIGHT',
     'Moves the loop right by its own length.',
     'The same, whether the loop is on or not. Nothing without a loop.', 'fixed'),
    ("31", "STRIP SEARCH", "The strip is the whole track: touch a spot to jump there.",
     "A touch jumps there and the track stays there when the finger lifts.", "fixed"),
    ('32', 'TRACK FORWARD',
     'Skips to the next track.',
     'Loads the next track of the list (counted from the track selected in the library). Never over a playing track.', 'fixed'),
    ('33', 'TRACK BACK',
     'Back to the start of the track; pressed again, the previous track.',
     'Back to the start of the track; pressed again within its first 3 seconds, loads the previous track of the list. Never loads over a playing track.', 'fixed'),
    ("34", "TAP", "Tap the beat to give the software a better BPM.", "Mixxx BPM tap.", "ok"),
    ("35", "SCRATCH OFF", "Stops the platter's motor.",
     "Motor off: the platter nudges a playing track and scrubs a stopped one, like a CDJ.", "ok"),
    ("36", "KEYLOCK", "Keeps the key when the tempo changes.", "Mixxx keylock.", "ok"),
    ("37", "PITCH RANGE", "Pitch fader range: 8, 16 or 50 %.", "The same three ranges.", "ok"),
    ("38", "PITCH FADER and 0 % light", "Playback speed. The light next to it is on at 0 %.",
     "Full-resolution tempo with a small dead zone at 0 %; the light shows 0 %.", "ok"),
    ("39", "PITCH BEND - / +", "Slows down or speeds up while held.", "The same.", "ok"),
    ('40', 'BPM METER',
     'Compares the TEMPO of the two decks. The white centre light means the BPMs match; otherwise the lit light leans towards the faster deck, further out for a bigger difference. While you adjust a loop with the platter it also shows when the loop has exactly doubled or halved.',
     'The same tempo comparison; scratching or juggling does not move it. One light off centre is a difference of 0.05 BPM or more, the outermost 2 BPM or more. Dark unless both decks have a track with a BPM. The loop helper is not built.', 'fixed'),
    ("41", "SCROLL KNOB", "Turn to scroll; press to move between the panels.",
     "Turn: scrolls the crates or the tracks. Press: switches between crates and tracks.", "ok"),
    ("42", "FWD / BACK", "Move the selector between the panels.",
     "FWD: to the track list. BACK: to the crates; in the crates it closes a sub-crate. (The drawing does not say "
     "which of the two buttons is which.)", "ok"),
    ("43", "CRATES", "Selector to the crates.", "Selector to the crates.", "ok"),
    ("44", "PREPARE", "Opens the Prepare panel.",
     "Selector to the sidebar only: Mixxx has no control that opens its Auto DJ list.", "gap"),
    ("45", "FILES", "Opens the Files panel.",
     "Makes the library fill the screen; press again to go back. Mixxx has no control that opens its "
     "Computer view.", "gap"),
    ("46", "LOAD A / LOAD B", "Loads the selected track. Twice quickly: instant doubles.",
     "The same. A single press never replaces a playing track.", "ok"),
    ("47", "LOAD PREPARE", "Adds the selected track to the Prepare list.", "Adds it to Mixxx's Auto DJ list.", "ok"),
    ("F1", "MIC INPUT", "Microphone jack.", "Inside the NS7. The mapping does nothing with it.", "hw"),
    ("F2", "AUX INPUT", "Line input.", "Inside the NS7. The mapping does nothing with it.", "hw"),
    ("F3", "MIC / AUX SWITCH", "Turns the mic and aux inputs on or off.", "Inside the NS7.", "hw"),
    ("F4", "MIC / AUX GAIN", "Level of the mic and aux inputs.", "Inside the NS7.", "hw"),
    ("F5", "MIC / AUX BASS", "Low frequencies of the mic and aux inputs.", "Inside the NS7.", "hw"),
    ("F6", "MIC / AUX TREBLE", "High frequencies of the mic and aux inputs.", "Inside the NS7.", "hw"),
    ("F7", "FADER START (left and right)", "Moving the crossfader towards a side starts that deck; moving it away "
     "stops the deck and returns it to its start.", "Built, with its lights.", "ok"),
    ("F8", "MOTOR TORQUE", "High = heavy modern turntable, low = light classic turntable.",
     "Inside the NS7. The mapping does nothing with it.", "hw"),
    ("F9", "CROSSFADER CONTOUR", "Left = smooth blend, right = sharp cut.", "Sets Mixxx's crossfader curve.", "ok"),
    ("F10", "CROSSFADER REVERSE", "Swaps the two sides of the crossfader.", "Built, with its light.", "ok"),
    ("F11", "HEADPHONES", "Headphone jacks.", "Sound output 3-4 of the NS7.", "hw"),
    ("F12", "HEADPHONE VOLUME", "Headphone level.", "Mixxx headphone gain.", "ok"),
    ("R1", "USB", "To the computer: sound and control.", "", "hw"),
    ("R2", "MASTER OUTPUT (XLR)", "To the PA. Level: MASTER knob (7).", "Sound output 1-2 of the NS7.", "hw"),
    ("R3", "MASTER OUTPUT (RCA)", "To an amplifier. Level: MASTER knob (7).", "Sound output 1-2 of the NS7.", "hw"),
    ("R4", "BOOTH OUTPUT (RCA)", "To the booth monitors. Level: BOOTH knob (8).", "", "hw"),
    ("R5", "POWER IN", "", "", "hw"),
    ("R6", "POWER SWITCH", "", "", "hw"),
]
FIXED_ON = {i: "12 December 2026" for i in ("16", "18", "19", "20", "24", "25", "29", "30", "31", "32", "33", "40")}

P = []   # svg pieces


def badge(i, x, y, r=13):
    P.append(f'<g class="c" data-id="{i}" tabindex="0" role="button" aria-label="{i}">'
             f'<circle class="hit" cx="{x}" cy="{y}" r="{r + 9}"/>'
             f'<circle class="b" cx="{x}" cy="{y}" r="{r}"/>'
             f'<text x="{x}" y="{y + 4.5}">{i}</text></g>')


def rect(x, y, w, h, rx=3, cls="part"):
    P.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')


def circ(x, y, r, cls="part"):
    P.append(f'<circle class="{cls}" cx="{x}" cy="{y}" r="{r}"/>')


def label(x, y, t, cls="lbl", anchor="middle"):
    P.append(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{html.escape(t)}</text>')


def btn(i, x, y, w=40, h=26, text=None, dy=None):
    rect(x - w / 2, y - h / 2, w, h)
    if text:
        label(x, y + (dy if dy is not None else h / 2 + 12), text)
    badge(i, x, y)


def knob(i, x, y, text, r=17):
    circ(x, y, r)
    label(x, y + r + 13, text)
    badge(i, x, y)


def deck(side):
    """side 0 = left deck, 1 = right deck. Coordinates follow the drawing in Numark's manual."""
    m = (lambda x: x) if side == 0 else (lambda x: 1650 - x)          # mirrored parts
    o = 0 if side == 0 else 980                                         # parts that keep their order
    rect(4 if side == 0 else 1004, 4, 642, 822, 6, "panel")
    sx = 30 if side == 0 else 1400
    rect(sx, 35, 218, 40, 4, "strip"); label(sx + 109, 28, "STRIP SEARCH"); badge("31", sx + 109, 55)
    label(m(58), 96, "TRACK"); btn("32", (32 if side == 0 else 1562), 112); btn("33", (32 if side == 0 else 1562) + 51, 112)
    label(335 + o - (0 if side == 0 else 3), 44, "LOOP CONTROL"); btn("21", 335 + o - (0 if side == 0 else 3), 64)
    lx = [220, 277, 335, 392, 450]
    lx = [x + o - (0 if side == 0 else 2) for x in lx]
    btn("27", lx[0], 110); btn("28", lx[1], 110); label((lx[3] + lx[4]) / 2, 92, "SHIFT"); btn("29", lx[3], 110); btn("30", lx[4], 110)
    for i, x, top, bot in (("26", lx[0], "MANUAL", "AUTOLOOP"), ("22", lx[1], "IN", "1"), ("23", lx[2], "OUT", "2"),
                           ("24", lx[3], "SELECT", "4"), ("25", lx[4], "RELOOP", "8")):
        btn(i, x, 153); label(x, 136, top, "lbl s"); label(x, 181, bot, "lbl s")
    circ(m(58), 178, 15); label(m(58), 205, "TAP"); badge("34", m(58), 178)
    circ(m(127), 218, 13); label(m(127), 198, "SCRATCH OFF", "lbl s"); badge("35", m(127), 218)
    circ(m(175), 235, 15); circ(m(138), 262, 15); label(m(196), 214, "START", "lbl s"); label(m(112), 286, "STOP", "lbl s")
    badge("17", m(157), 248)
    rect(m(58) - 20, 240, 40, 62, 4); label(m(58), 232, "BLEEP", "lbl s"); label(m(58), 316, "REVERSE", "lbl s"); badge("18", m(58), 271)
    circ(m(58), 363, 13); label(m(58), 344, "KEYLOCK", "lbl s"); badge("36", m(58), 363)
    circ(m(58), 406, 13); label(m(58), 387, "RANGE", "lbl s"); badge("37", m(58), 406)
    rect(m(58) - 4, 450, 8, 250, 2, "slot")
    for k in range(13):
        yy = 455 + k * 20
        P.append(f'<line class="tick" x1="{m(58) - 24}" y1="{yy}" x2="{m(58) + 24}" y2="{yy}"/>')
    rect(m(58) - 22, 668, 44, 22, 3); badge("38", m(58), 550)
    circ(m(98), 575, 4, "led"); label(m(98) + (22 if side == 0 else -22), 579, "0%", "lbl s")
    label(m(58), 727, "PITCH BEND", "lbl s"); rect(m(58) - 46, 734, 92, 28, 3)
    label(m(58) - 32, 753, "-", "lbl"); label(m(58) + 32, 753, "+", "lbl"); badge("39", m(58), 748)
    cx = 335 + o
    circ(cx, 430, 222, "platter"); circ(cx, 430, 203, "ring"); circ(cx, 430, 88, "ring"); circ(cx, 430, 30, "ring")
    badge("13", cx + (100 if side == 0 else -100), 340)
    hx = [182, 256, 313, 371, 428, 486]
    hx = [x + o for x in hx]
    btn("19", hx[0], 701); label((hx[0] + hx[1]) / 2, 705, "HOT", "lbl s")
    for n, x in enumerate(hx[1:]):
        btn("20", x, 701); label(x, 728, str(n + 1), "lbl s")
    for i, x, t in (("16", 245, "SYNC"), ("15", 332, "CUE"), ("14", 420, "PLAY")):
        btn(i, x + o, 778, 72, 50, t, dy=-32)


def mixer():
    rect(652, 4, 346, 822, 6, "panel")
    circ(825, 53, 21); badge("41", 825, 53)
    btn("42", 737, 64); btn("42", 912, 64)
    for i, x, y, t in (("43", 737, 108, "CRATES"), ("44", 825, 108, "PREPARE"), ("45", 912, 108, "FILES"),
                       ("46", 737, 156, "LOAD A"), ("47", 825, 156, "LOAD PREP"), ("46", 912, 156, "LOAD B")):
        btn(i, x, y); label(x, y - 17, t, "lbl s")
    rect(744, 196, 162, 30, 5, "meterbox")
    for k in range(11):
        P.append(f'<rect class="{"led w" if k == 5 else "led"}" x="{752 + k * 13.4:.1f}" y="205" width="9" height="12" rx="1"/>')
    badge("40", 931, 211)
    P.append('<path class="call" d="M931 232 L931 240 L719 240 L719 232"/>')
    label(825, 254, "BPM METER: the lights over MASTER", "lbl hi")
    for x in (715, 933):
        knob("1", x, 290, "GAIN"); knob("2", x, 358, "TREBLE"); knob("3", x, 425, "MID"); knob("4", x, 492, "BASS")
        rect(x - 4, 560, 8, 130, 2, "slot"); rect(x - 22, 612, 44, 20, 3); badge("5", x, 660)
    knob("7", 825, 290, "MASTER"); knob("8", 825, 358, "BOOTH")
    rect(785, 421, 80, 8, 2, "slot"); rect(836, 412, 18, 26, 3); badge("9", 812, 425); label(770, 429, "CH1", "lbl s"); label(881, 429, "CH2", "lbl s")
    label(825, 462, "HEADPHONE MODE", "lbl s"); rect(805, 468, 40, 18, 3); badge("10", 825, 477)
    rect(778, 506, 94, 206, 4, "meterbox"); label(825, 522, "METER MODE", "lbl s"); rect(805, 528, 40, 18, 3); badge("11", 825, 537)
    for x in (803, 838):
        for k in range(10):
            P.append(f'<rect class="led" x="{x}" y="{560 + k * 12}" width="9" height="8" rx="1"/>')
    badge("12", 825, 622)
    label(825, 705, "FSTART A · REVERSE · FSTART B", "lbl t")
    rect(770, 763, 110, 8, 2, "slot"); rect(858, 752, 20, 30, 3); badge("6", 812, 767); label(825, 800, "CROSSFADER", "lbl s")


def strip_panel(y, title, items, width_frac):
    """front or rear panel: a row of numbered parts. items: (id, x fraction, short label)"""
    rect(4, y, 1642, 86, 6, "panel"); label(18, y + 20, title, "lbl hd", "start")
    for i, fx, t in items:
        x = 60 + fx * 1530
        circ(x, y + 46, 15); badge(i, x, y + 46); label(x, y + 79, t, "lbl s")


deck(0); mixer(); deck(1)
strip_panel(846, "FRONT", [
    ("F1", .04, "MIC"), ("F2", .10, "AUX"), ("F3", .16, "MIC/AUX ON"), ("F4", .22, "GAIN"), ("F5", .28, "BASS"),
    ("F6", .34, "TREBLE"), ("F7", .42, "FADER START"), ("F8", .49, "MOTOR TORQUE"), ("F9", .56, "XF CONTOUR"),
    ("F10", .63, "XF REVERSE"), ("F7", .70, "FADER START"), ("F11", .86, "HEADPHONES"), ("F12", .95, "PHONES VOL")], 1)
strip_panel(946, "REAR", [
    ("R1", .08, "USB"), ("R2", .18, "MASTER XLR"), ("R3", .28, "MASTER RCA"), ("R4", .38, "BOOTH RCA"),
    ("R5", .84, "POWER IN"), ("R6", .93, "POWER SWITCH")], 1)

data = {i: {"name": n, "numark": a, "ours": b, "state": s, "date": FIXED_ON.get(i, "")} for i, n, a, b, s in INFO}
order = [i for i, *_ in INFO]

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Numark NS7 map: sir-otto</title>
<style>
:root { --bg:#17181a; --panel:#222427; --line:#5b6068; --ink:#e9eaec; --dim:#9aa0a8; --ok:#3f7fd1; --diff:#e0a020;
        --gap:#6b7078; --hw:#3a3d42; --fixed:#35a860; --hi:#ffd54a; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:15px/1.45 system-ui, "Liberation Sans", Arial, sans-serif; }
header { padding:14px 20px 4px; }
h1 { font-size:21px; margin:0 0 4px; } h2 { font-size:16px; margin:22px 0 8px; }
p { margin:4px 0; max-width:1100px; } .dim { color:var(--dim); }
.wrap { display:grid; grid-template-columns:minmax(0,1fr) 340px; gap:14px; padding:8px 20px 20px; align-items:start; }
@media (max-width:1250px) { .wrap { grid-template-columns:1fr; } #info { position:static; } }
svg { width:100%; height:auto; display:block; background:#111214; border-radius:8px; }
.panel { fill:var(--panel); stroke:#3a3d42; } .part { fill:#2d3034; stroke:var(--line); }
.strip { fill:#101113; stroke:var(--line); } .slot { fill:#0c0d0e; stroke:var(--line); } .tick { stroke:#44484e; }
.platter { fill:#1a1b1d; stroke:var(--line); stroke-width:2; } .ring { fill:none; stroke:#43474d; }
.meterbox { fill:#15161a; stroke:var(--line); } .led { fill:#4a4e55; } .led.w { fill:#f4f4f4; }
.call { fill:none; stroke:var(--hi); stroke-width:1.5; }
.lbl { fill:var(--dim); font-size:11px; font-weight:600; letter-spacing:.3px; } .lbl.s { font-size:9.5px; }
.lbl.t { font-size:7.5px; } .lbl.hd { font-size:13px; fill:var(--ink); } .lbl.hi { fill:var(--hi); font-size:12px; }
.c { cursor:pointer; outline:none; } .c .hit { fill:transparent; } .c text { fill:#fff; font-size:12px; font-weight:700; text-anchor:middle; pointer-events:none; }
.c .b { stroke:#0b0b0c; stroke-width:1.5; }
.c[data-s=ok] .b { fill:var(--ok); } .c[data-s=diff] .b { fill:var(--diff); } .c[data-s=gap] .b { fill:var(--gap); }
.c[data-s=hw] .b { fill:var(--hw); stroke:#6b7078; } .c[data-s=fixed] .b { fill:var(--fixed); }
.c[data-s=diff] text { fill:#111; }
.c:hover .b, .c:focus .b { stroke:#fff; stroke-width:2.5; } .c.sel .b { stroke:var(--hi); stroke-width:4; }
#info { position:sticky; top:10px; background:var(--panel); border:1px solid #3a3d42; border-radius:8px; padding:14px 16px; }
#info h3 { margin:0 0 2px; font-size:18px; } #info .num { color:var(--hi); margin-right:6px; }
#info h4 { margin:12px 0 2px; font-size:11px; letter-spacing:.6px; text-transform:uppercase; color:var(--dim); }
.tag { display:inline-block; padding:1px 8px; border-radius:10px; font-size:12px; font-weight:600; color:#fff; }
.tag.ok { background:var(--ok); } .tag.diff { background:var(--diff); color:#111; } .tag.gap { background:var(--gap); }
.tag.hw { background:var(--hw); border:1px solid #6b7078; } .tag.fixed { background:var(--fixed); }
.legend { display:flex; flex-wrap:wrap; gap:6px 14px; margin:8px 0 0; font-size:13px; }
table { border-collapse:collapse; width:100%; font-size:13.5px; } td, th { text-align:left; vertical-align:top; padding:5px 8px; border-top:1px solid #303338; }
th { color:var(--dim); font-size:11px; letter-spacing:.6px; text-transform:uppercase; } tr:hover td { background:#202226; cursor:pointer; }
td:first-child { white-space:nowrap; font-weight:700; color:var(--hi); }
main { padding:0 20px 30px; }
</style></head><body>
<header>
<h1>Numark NS7: the map</h1>
<p>Every control has the number Numark's own manual gives it. Click a number to see its name, what Numark says it
does, and what sir-otto does with it today. When something is wrong, say the number: "40 does this, should do that".</p>
<div class="legend">
<span><span class="tag ok">built</span> works the way Numark describes</span>
<span><span class="tag diff">differs</span> built, but not the way Numark / Serato does it</span>
<span><span class="tag fixed">just fixed</span> changed after a report, please retest</span>
<span><span class="tag gap">not built</span></span>
<span><span class="tag hw">inside the NS7</span> nothing for the mapping to do</span>
</div>
<p class="dim">"Built" means the mapping has it. It does not mean it has been checked on the hardware: the whole NS7 is being retested.</p>
</header>
<div class="wrap">
<svg viewBox="0 0 1650 1040" role="img" aria-label="Numark NS7 top, front and rear panel">__SVG__</svg>
<aside id="info" aria-live="polite"></aside>
</div>
<main><h2>All controls</h2><table id="list"><thead><tr><th>No.</th><th>Name</th><th>Numark says</th><th>sir-otto today</th><th></th></tr></thead><tbody></tbody></table>
<p class="dim" style="margin-top:14px">The drawing is sir-otto's own, laid out after the top-panel overview in Numark's NS7 reference manual (v1.1), whose numbers it uses.
Not to scale. Numark and NS7 are trademarks of their owner; this project is not affiliated with Numark.</p></main>
<script>
const DATA = __DATA__, ORDER = __ORDER__;
const TAG = {ok:"built", diff:"differs", gap:"not built", hw:"inside the NS7", fixed:"just fixed"};
const info = document.getElementById("info");
function el(tag, text, cls) { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
function show(id) {
  const d = DATA[id]; if (!d) return;
  document.querySelectorAll(".c").forEach(c => c.classList.toggle("sel", c.dataset.id === id));
  info.replaceChildren();
  const h = el("h3"); h.append(el("span", id, "num"), document.createTextNode(d.name)); info.append(h);
  info.append(el("span", TAG[d.state] + (d.date ? " " + d.date : ""), "tag " + d.state));
  if (d.numark) { info.append(el("h4", "Numark says")); info.append(el("p", d.numark)); }
  if (d.ours) { info.append(el("h4", "sir-otto today")); info.append(el("p", d.ours)); }
  if (location.hash !== "#" + id) history.replaceState(null, "", "#" + id);
}
document.querySelectorAll(".c").forEach(c => {
  const d = DATA[c.dataset.id]; if (d) c.dataset.s = d.state;
  c.addEventListener("click", () => show(c.dataset.id));
  c.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); show(c.dataset.id); } });
});
const tb = document.querySelector("#list tbody");
for (const id of ORDER) {
  const d = DATA[id], tr = document.createElement("tr");
  tr.append(el("td", id), el("td", d.name), el("td", d.numark), el("td", d.ours));
  const t = el("td"); t.append(el("span", TAG[d.state], "tag " + d.state)); tr.append(t);
  tr.addEventListener("click", () => { show(id); window.scrollTo({top: 0, behavior: "smooth"}); });
  tb.append(tr);
}
show(DATA[location.hash.slice(1)] ? location.hash.slice(1) : "40");
</script></body></html>
"""

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as f:
    f.write(PAGE.replace("__SVG__", "\n".join(P)).replace("__DATA__", json.dumps(data)).replace("__ORDER__", json.dumps(order)))
print("wrote", os.path.normpath(OUT), f"({len(INFO)} controls)")
