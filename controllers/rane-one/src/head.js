// Rane ONE (MK1, USB 1cc5:0022) - Serato-style mapping for Mixxx 2.5+
// 2 decks. Class-compliant USB audio + MIDI: no driver needed on Linux.
// Controller testing, vinyl and turntablism: DJ Soul Rebel.
//
// Sources: recordings of DJ Soul Rebel's Rane ONE (every control on Linux, and
// Serato DJ Pro's messages to it on Windows, 2026-12-10). No third-party code.
//
// MIDI layout (status byte per deck i = 0/1):
//   0x90+i deck buttons, 0xB0+i deck knobs/faders/platter, 0xE0+i platter clock,
//   0x94+i pads + pad-mode/loop/slip buttons, 0x98+i FX paddle + FX1-6 arm states,
//   0x9F/0xBF global (Shift, FX tap/depth/beats, front panel), 0xBE front panel.
// Mixxx mixes, as Serato does: gain, EQ, filter, faders and crossfader only send
// MIDI (crossfader = 0xBF CC 0x08, FX DEPTH = 0xBF CC 0x04). Main mix -> USB
// outputs 1-2, headphone cue -> 3-4; the ONE's CUE MIX knob blends the two.
//
// Platter: same format as the NS7's (encoder count CC 0x06, wraps at 128, plus a
// 14-bit 2,822,400 Hz clock in pitch bend), about 3600 counts per turn. Serato
// starts the motor with CC 0x43 and stops it with CC 0x44 (the ONE ramps it);
// the STOP TIME knob's value goes back to the ONE on CC 0x48 (its brake time).
// The platter engine (vinyl start/stop, drift-free scratching, held-platter cues,
// motor self-calibration) is the NS7 mapping's, unchanged.

var RONE = {};
RONE.VERSION = "0.2";
RONE.DEBUG = true;              // diagnostic lines in Mixxx's log (mixxx.log)
RONE.log = function(d, what) {
    if (!RONE.DEBUG) { return; }
    var g = d.group;
    var cue = d.cueSeconds();
    console.warn("RONE " + g + " " + what +
        " | play=" + engine.getValue(g, "play") + " follow=" + d.following +
        " spd=" + d.speed.toFixed(3) + " prev=" + d.preview + " parked=" + d.parkedAtCue +
        " pos=" + d.trackSeconds().toFixed(4) + " rep=" + d.posSec.toFixed(4) +
        " cue=" + (cue === null ? "-" : cue.toFixed(4)) + " t=" + Date.now() % 100000);
};

// ---- settings you may want to change ------------------------------------
RONE.invertPitchFader = true;   // fader towards you = faster (Serato default)
RONE.pitchDeadZone = 0.006;     // fraction of fader travel snapped to 0 %
RONE.pitchRanges = [0.08, 0.16, 0.50];
RONE.motorOnAtStart = true;     // decks start in vinyl (motor) mode
RONE.loadOnlyWhenStopped = true;
RONE.needleWhilePlaying = true;  // NEEDLE strip jumps a playing track too (Serato's default); false = only when stopped or with SHIFT
RONE.seratoCueColors = true;    // new hot cues get Serato DJ Pro's colour for their number
RONE.SERATO_CUE_COLORS = [0xC02626, 0xF8821A, 0x173BA2, 0xFAC313, 0x1FAD26, 0xCE359E, 0x1DBEBD, 0x6823B6];
RONE.CUE_LOAD_GRACE_MS = 1500;
