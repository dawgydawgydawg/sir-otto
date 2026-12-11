
// ======== Rane ONE ========

// motor: 3600 counts per platter turn at 33 1/3 = 1411.2 clock ticks per count
// (measured on DJ Soul Rebel's ONE 2026-12-10: 1410). Each deck re-measures its
// own motor while it plays untouched (calibrate()).
RONE.TICKS_PER_COUNT = [1411.2, 1411.2];

// lights: deck buttons glow dim (1) when off, bright (0x7F) when on, as in Serato
RONE.DIM = 0x01;
RONE.BRIGHT = 0x7F;
RONE.OUT = {
    deck: [0, 1].map(function(i) {
        return {
            btn: 0x90 + i, pad: 0x94 + i, cc: 0xB0 + i,
            play: 0x00, cue: 0x01, sync: 0x02, bendDown: 0x0B, bendUp: 0x0C,
            censor: 0x10, pfl: 0x1B, range: 0x2B,
            slip: 0x09, loop: 0x3F, half: 0x34, dbl: 0x35, paramL: 0x28, paramR: 0x29,
            vu: 0x35, stopTime: 0x48, needleLeds: 0x6E,
        };
    }),
};
RONE.MOTOR = {start: 0x43, stop: 0x44, softStart: 0x43, softStop: 0x44};

// pad modes: button note (pad channel) -> name, light colours (dim, bright) as Serato sends them
RONE.PAD_MODES = {
    0x00: {name: "hotcue", dim: 21, bright: 63},
    0x0D: {name: "loop", dim: 4, bright: 28},
    0x07: {name: "roll", dim: 5, bright: 15},
    0x0B: {name: "sampler", dim: 17, bright: 18},
    0x0C: {name: "jump", dim: 16, bright: 48},
};
RONE.PAD_FIRST = 0x14;          // pads 1-8: 0x14-0x1B; with SHIFT the ONE sends 0x1C-0x23
RONE.LOOP_SIZES = [0.25, 0.5, 1, 2, 4, 8, 16, 32];
RONE.ROLL_SIZES = [0.03125, 0.0625, 0.125, 0.25, 0.5, 1, 2, 4];
RONE.JUMP_SIZES = [1, 2, 4, 8];  // top row jumps forward, bottom row back

RONE.ledBtn = function(i, note, on) {
    midi.sendShortMsg(0x90 + i, note, on ? RONE.BRIGHT : RONE.DIM);
};
RONE.ledPad = function(i, note, value) {
    midi.sendShortMsg(0x94 + i, note, value);
};
// pad colour: 2 bits each of red, green, blue (0bRRGGBB), from Mixxx's 0xRRGGBB
RONE.padColor = function(rgb) {
    var q = function(c) { return c >> 6; };
    return (q((rgb >> 16) & 0xFF) << 4) | (q((rgb >> 8) & 0xFF) << 2) | q(rgb & 0xFF);
};

RONE.shift = false;

// ---- init / shutdown --------------------------------------------------------
RONE.init = function(_id, _debugging) {
    SIROTTO.start(2);        // the skin's gear and FX beats (sir-otto-skin.js)
    console.warn("RONE version " + RONE.VERSION + " loaded");
    RONE.connections = [];
    RONE.decks = [new RONE.Deck(0), new RONE.Deck(1)];
    RONE.decks.forEach(function(d) {
        d.padMode = 0x00;
        d.sizeShift = 0;
        d.connectLeds();
        d.updatePads();
    });
    // headphones: the cued decks, or the main mix when no CUE button is lit (as on
    // Rane mixers and in Serato); the ONE's CUE MIX knob blends in the main mix
    RONE.connect("[Channel1]", "pfl", RONE.updateHeadMix);
    RONE.connect("[Channel2]", "pfl", RONE.updateHeadMix);
    for (var fx = 0; fx < 6; fx++) { RONE.connect(RONE.fxSlot(fx), "enabled", RONE.fxLeds); }
    engine.softTakeover("[Channel1]", "rate", true);
    engine.softTakeover("[Channel2]", "rate", true);
    // what Serato sends when it connects: start, then "report every control"
    // (the ONE answers with the position of every knob, fader and switch)
    midi.sendSysexMsg([0xF0, 0x00, 0x20, 0x7F, 0x03, 0xF7], 6);
    midi.sendSysexMsg([0xF0, 0x00, 0x20, 0x7F, 0x00, 0xF7], 6);
    // ... and this keep-alive about 4 times a second
    RONE.keepAlive = engine.beginTimer(260, function() {
        midi.sendSysexMsg([0xF0, 0x00, 0x20, 0x7F, 0x05, 0xF7], 6);
    });
    engine.beginTimer(1500, function() { RONE.setFocus(RONE.SIDEBAR); }, true);
};

RONE.shutdown = function() {
    SIROTTO.stop();
    if (RONE.keepAlive) { engine.stopTimer(RONE.keepAlive); }
    RONE.decks.forEach(function(d) {
        d.motor(RONE.MOTOR.stop);
        if (d.timer) { engine.stopTimer(d.timer); }
        var o = d.out;
        [o.play, o.cue, o.sync, o.bendDown, o.bendUp, o.censor, o.range].forEach(function(n) {
            midi.sendShortMsg(o.btn, n, 0x00);
        });
        for (var p = 0; p < 16; p++) { RONE.ledPad(d.index, RONE.PAD_FIRST + p, 0x00); }
        Object.keys(RONE.PAD_MODES).forEach(function(n) { RONE.ledPad(d.index, Number(n), 0x00); });
        [o.slip, o.loop, o.half, o.dbl, o.paramL, o.paramR].forEach(function(n) { RONE.ledPad(d.index, n, 0x00); });
        midi.sendShortMsg(o.cc, o.vu, 0x00);
    });
};

// ---- lights -------------------------------------------------------------------
RONE.Deck.prototype.connectLeds = function() {
    var self = this, o = this.out, g = this.group, i = this.index;
    this.leds = [];
    var led = function(group, key, cb) {
        var lc = RONE.connect(group, key, cb);
        if (lc) { self.leds.push(lc); }
    };
    led(g, "play_indicator", function(v) { RONE.ledBtn(i, o.play, v); });
    var c = engine.makeConnection(g, "play", function(v) { self.integrate(); self.onPlay(v); self.integrate(); });
    if (c) { RONE.connections.push(c); }
    c = engine.makeConnection(g, "playposition", function(v) { self.onPosition(v); });
    if (c) { RONE.connections.push(c); }
    ["rate_ratio", "reverse", "scratch2_enable"].forEach(function(k) {
        var rc = engine.makeConnection(g, k, function() { self.integrate(); });
        if (rc) { RONE.connections.push(rc); }
    });
    c = engine.makeConnection(g, "duration", function() { self.parkedAtCue = false; self.loadAt = Date.now(); });
    if (c) { RONE.connections.push(c); }
    c = engine.makeConnection(g, "track_loaded", function() { self.loadAt = Date.now(); });
    if (c) { RONE.connections.push(c); }
    led(g, "cue_indicator", function(v) { RONE.ledBtn(i, o.cue, v); });
    led(g, "sync_enabled", function(v) { RONE.ledBtn(i, o.sync, v); });
    led(g, "keylock", function(v) { RONE.ledBtn(i, o.range, v); });
    led(g, "reverse", function(v) { RONE.ledBtn(i, o.censor, v); });
    led(g, "pfl", function(v) { RONE.ledBtn(i, o.pfl, v); });
    led(g, "slip_enabled", function(v) { RONE.ledPad(i, o.slip, v ? RONE.BRIGHT : RONE.DIM); });
    led(g, "loop_enabled", function(v) {
        RONE.ledPad(i, o.loop, v ? RONE.BRIGHT : RONE.DIM);
        self.updatePads();
    });
    led(g, "beatloop_size", function() { self.updatePads(); });
    led(g, "beatjump_size", function() { self.updatePads(); });
    led(g, "VuMeter", function(v) { midi.sendShortMsg(o.cc, o.vu, Math.round(v * 7)); });
    // the 8 lights above the NEEDLE strip: a bar showing how far into the track you are
    led(g, "playposition", function() { self.needleLeds(); });
    led(g, "track_loaded", function() { self.needleLeds(); });
    [1, 2, 3, 4, 5, 6, 7, 8].forEach(function(n) {
        var hc = engine.makeConnection(g, "hotcue_" + n + "_status", function(v) {
            self.onCueStatus(n, v);
            self.updatePads();
        });
        if (hc) { RONE.connections.push(hc); }
        hc = engine.makeConnection(g, "hotcue_" + n + "_color", function() { self.updatePads(); });
        if (hc) { RONE.connections.push(hc); }
        hc = engine.makeConnection("[Sampler" + n + "]", "track_loaded", function() { self.updatePads(); });
        if (hc) { RONE.connections.push(hc); }
        hc = engine.makeConnection("[Sampler" + n + "]", "play_indicator", function() { self.updatePads(); });
        if (hc) { RONE.connections.push(hc); }
    });
    [o.half, o.dbl, o.paramL, o.paramR].forEach(function(n) { RONE.ledPad(i, n, RONE.DIM); });
    RONE.ledBtn(i, o.bendDown, false);
    RONE.ledBtn(i, o.bendUp, false);
};

// NEEDLE strip lights: CC 0x6E = how many of the 8 lights are lit, from the left (Test 4, 2026-12-11).
// As Serato: 0 with no track (the ONE still lights the first), then 1 to 8 through the track.
RONE.NEEDLE_LEDS = 8;
RONE.Deck.prototype.needleLeds = function(force) {
    var g = this.group, n = 0;
    if (engine.getValue(g, "track_loaded")) {
        var pos = engine.getValue(g, "playposition");
        n = Math.max(1, Math.min(RONE.NEEDLE_LEDS, Math.floor(pos * RONE.NEEDLE_LEDS) + 1));
    }
    if (n === this.needleLit && !force) { return; }
    this.needleLit = n;
    midi.sendShortMsg(this.out.cc, this.out.needleLeds, n);
};

// re-send every light of this deck (the ONE blanks a deck's lights when its
// source switch moves to another computer and back)
RONE.Deck.prototype.refreshLeds = function() {
    var o = this.out, i = this.index;
    this.leds.forEach(function(c) { c.trigger(); });
    this.needleLeds(true);
    [o.half, o.dbl, o.paramL, o.paramR].forEach(function(n) { RONE.ledPad(i, n, RONE.DIM); });
    RONE.ledBtn(i, o.bendDown, false);
    RONE.ledBtn(i, o.bendUp, false);
    this.updatePads();
};

RONE.Deck.prototype.motor = function(cc) {
    midi.sendShortMsg(this.out.cc, cc, 0x7F);
};

RONE.Deck.prototype.updateMotorLed = function() {};

// pad lights for the current mode
RONE.Deck.prototype.updatePads = function() {
    if (this.padMode === undefined) { return; }
    var i = this.index, g = this.group, mode = RONE.PAD_MODES[this.padMode];
    Object.keys(RONE.PAD_MODES).forEach(function(n) {
        var m = RONE.PAD_MODES[n];
        RONE.ledPad(i, Number(n), m === mode ? m.bright : m.dim);
    });
    for (var p = 0; p < 8; p++) {
        var v = 0;
        if (mode.name === "hotcue") {
            if (engine.getValue(g, "hotcue_" + (p + 1) + "_status")) {
                v = RONE.padColor(engine.getValue(g, "hotcue_" + (p + 1) + "_color"));
                if (!v) { v = 63; }
            }
        } else if (mode.name === "loop") {
            var size = this.padSize(RONE.LOOP_SIZES, p);
            var on = engine.getValue(g, "loop_enabled") && Math.abs(engine.getValue(g, "beatloop_size") - size) < 1e-6;
            v = on ? mode.bright : mode.dim;
        } else if (mode.name === "roll") {
            v = mode.dim;
        } else if (mode.name === "sampler") {
            var s = "[Sampler" + (p + 1) + "]";
            v = engine.getValue(s, "play_indicator") ? mode.bright : (engine.getValue(s, "track_loaded") ? mode.dim : 0);
        } else if (mode.name === "jump") {
            v = mode.dim;
        }
        RONE.ledPad(i, RONE.PAD_FIRST + p, v);
        RONE.ledPad(i, RONE.PAD_FIRST + 8 + p, v);
    }
};

// PARAMETER < > move loop / roll sizes and beat-jump sizes by factors of 2
RONE.Deck.prototype.padSize = function(list, p) {
    return list[p] * Math.pow(2, this.sizeShift);
};

// ---- buttons ----------------------------------------------------------------
RONE.shiftButton = function(_ch, _ctl, value, status) {
    RONE.shift = RONE.pressed(value, status);
};

// SHIFT + PLAY: stutter (back to the cue point and keep playing)
RONE.playButton = function(ch, ctl, value, status, group) {
    if (RONE.shift) {
        if (RONE.pressed(value, status)) {
            var d = RONE.deck(group);
            d.exactly(function() { engine.setValue(group, "cue_gotoandplay", 1); });
            d.jumped();
        }
        return;
    }
    RONE.play(ch, ctl, value, status, group);
};

// SHIFT + CUE: back to the start of the track
RONE.cueButton = function(ch, ctl, value, status, group) {
    if (RONE.shift) {
        if (RONE.pressed(value, status)) {
            RONE.deck(group).jumped();
            engine.setValue(group, "start", 1);
        }
        return;
    }
    RONE.cue(ch, ctl, value, status, group);
};

// SYNC; SHIFT + SYNC: sync off and tempo back to the track's own
RONE.sync = function(_ch, _ctl, value, status, group) {
    if (!RONE.pressed(value, status)) { return; }
    if (RONE.shift) {
        engine.setValue(group, "sync_enabled", 0);
        engine.setValue(group, "rate_set_zero", 1);
    } else {
        script.toggleControl(group, "sync_enabled");
    }
};

// RANGE: pitch range; SHIFT + RANGE: key lock
RONE.range = function(_ch, _ctl, value, status, group) {
    if (!RONE.pressed(value, status)) { return; }
    if (RONE.shift) {
        script.toggleControl(group, "keylock");
    } else {
        RONE.pitchRange(_ch, _ctl, value, status, group);
    }
};

// PITCH BEND - / +; SHIFT: key down / up
RONE.bend = function(dir) {
    return function(_ch, _ctl, value, status, group) {
        var d = RONE.deck(group), down = RONE.pressed(value, status);
        RONE.ledBtn(d.index, dir < 0 ? d.out.bendDown : d.out.bendUp, down);
        if (RONE.shift) {
            if (down) { engine.setValue(group, dir < 0 ? "pitch_down" : "pitch_up", 1); }
            return;
        }
        engine.setValue(group, dir < 0 ? "rate_temp_down" : "rate_temp_up", down ? 1 : 0);
    };
};
RONE.bendDownButton = RONE.bend(-1);
RONE.bendUpButton = RONE.bend(1);

// CENSOR: plays backwards while held, then carries on where it would have been;
// SHIFT + CENSOR: reverse on/off
RONE.censor = function(_ch, _ctl, value, status, group) {
    var down = RONE.pressed(value, status);
    var d = RONE.deck(group);
    if (RONE.shift) {
        if (!down) { return; }
        d.reverse = !d.reverse;
        engine.setValue(group, "reverse", d.reverse ? 1 : 0);
        return;
    }
    engine.setValue(group, "reverseroll", down ? 1 : 0);
};

// SLIP; SHIFT + SLIP: motor on/off (vinyl / CDJ-style platter)
RONE.slip = function(_ch, _ctl, value, status, group) {
    if (!RONE.pressed(value, status)) { return; }
    var d = RONE.deck(group);
    if (!RONE.shift) {
        script.toggleControl(group, "slip_enabled");
        return;
    }
    d.motorOn = !d.motorOn;
    d.endScratch();
    d.spinup = false;
    d.braking = false;
    if (d.motorOn) {
        if (engine.getValue(group, "play")) { d.motor(RONE.MOTOR.softStart); }
    } else {
        d.motor(RONE.MOTOR.stop);
    }
};

// STOP TIME: the ONE brakes the platter itself; Serato sends it the knob value
RONE.stopTime = function(_ch, _ctl, value, _status, group) {
    var d = RONE.deck(group);
    midi.sendShortMsg(d.out.cc, d.out.stopTime, value);
};

// ---- mixer --------------------------------------------------------------------
// The ONE does not mix the decks itself: like Serato, Mixxx mixes, and sends the
// main mix to USB outputs 1-2 and the headphone cue to 3-4. Faders, EQ, filter,
// gain, crossfader and the headphone CUE buttons only send MIDI. In hardware:
// MAIN, BOOTH, CUE LEVEL, and CUE MIX (which blends outputs 3-4 with 1-2 in the
// headphones, so Mixxx's own cue/main blend stays at "cue only").
RONE.knob = function(v) { return v <= 64 ? v / 128 : 0.5 + (v - 64) / 126; };  // 64 = centre
RONE.faderContour = 0;              // CH FADER CONTOUR on the front, 0 (slow) - 1 (sharp)
RONE.faderReverse = [false, false];
RONE.faderValue = [127, 127];
RONE.xfaderCutLag = 2;              // crossfader steps at each end that count as fully closed / open

RONE.applyFader = function(i) {
    var x = RONE.faderValue[i] / 127;
    if (RONE.faderReverse[i]) { x = 1 - x; }
    var k = 1 + 15 * RONE.faderContour;   // sharp: reaches full level within the first part of the throw
    engine.setParameter("[Channel" + (i + 1) + "]", "volume", 1 - Math.pow(1 - x, k));
};
RONE.channelFader = function(_ch, _ctl, value, _status, group) {
    var i = RONE.deckIndex(group);
    RONE.faderValue[i] = value;
    RONE.applyFader(i);
};
RONE.faderContourKnob = function(_ch, _ctl, value) {
    RONE.faderContour = value / 127;
    RONE.applyFader(0);
    RONE.applyFader(1);
};
RONE.faderReverseSwitch = function(_ch, ctl, value) {
    var i = ctl - 0x48;
    RONE.faderReverse[i] = value > 0;
    RONE.applyFader(i);
};

RONE.crossfader = function(_ch, _ctl, value) {
    var lag = RONE.xfaderCutLag;
    var x = Math.min(1, Math.max(0, (value - lag) / (127 - 2 * lag)));
    engine.setValue("[Master]", "crossfader", 2 * x - 1);
    if (RONE.DEBUG) { console.warn("RONE crossfader " + value + " -> " + engine.getValue("[Master]", "crossfader").toFixed(3)); }
};
// CROSSFADER CONTOUR: left = smooth blend (constant power), right = scratch cut
RONE.xfaderContourKnob = function(_ch, _ctl, value) {
    var c = value / 127;
    if (c < 0.08) {
        engine.setValue("[Mixer Profile]", "xFaderMode", 1);
        engine.setValue("[Mixer Profile]", "xFaderCurve", 1);
    } else {
        engine.setValue("[Mixer Profile]", "xFaderMode", 0);
        engine.setValue("[Mixer Profile]", "xFaderCurve", 1 / (1 - c * (1 - 1 / 1000)));
    }
};
RONE.xfaderReverseSwitch = function(_ch, _ctl, value) {
    engine.setValue("[Mixer Profile]", "xFaderReverse", value > 0 ? 1 : 0);
};

RONE.level = function(_ch, _ctl, value, _status, group) {
    engine.setParameter(group, "pregain", RONE.knob(value));
};
RONE.eq = function(param) {
    return function(_ch, _ctl, value, _status, group) {
        engine.setParameter("[EqualizerRack1_" + group + "_Effect1]", param, RONE.knob(value));
    };
};
RONE.eqHigh = RONE.eq("parameter3");
RONE.eqMid = RONE.eq("parameter2");
RONE.eqLow = RONE.eq("parameter1");
RONE.filter = function(_ch, _ctl, value, _status, group) {
    engine.setParameter("[QuickEffectRack1_" + group + "]", "super1", RONE.knob(value));
};

// Mixxx's headphone output (USB 3-4)
RONE.updateHeadMix = function() {
    // Rane mixer style (owner's choice): the headphone cue (outputs 3-4) carries
    // only the channels with CUE lit, silence if none; the ONE's CUE MIX knob
    // blends it with the main mix (outputs 1-2)
    engine.setValue("[Master]", "headMix", -1);
    if (RONE.DEBUG) {
        console.warn("RONE headphones pfl1=" + engine.getValue("[Channel1]", "pfl") +
            " pfl2=" + engine.getValue("[Channel2]", "pfl") + " headMix=" + engine.getValue("[Master]", "headMix"));
    }
};

// headphone CUE buttons: Mixxx's headphone cue (sent to outputs 3-4). The ONE
// keeps their on/off state (and light) itself: each press sends the state of BOTH
// buttons, twice, so Mixxx copies the state (toggling would undo every press).
RONE.pflButton = function(_ch, _ctl, value, status, group) {
    if (RONE.DEBUG) { console.warn("RONE headphone CUE " + group + " in: status 0x" + status.toString(16) + " value " + value); }
    engine.setValue(group, "pfl", RONE.pressed(value, status) ? 1 : 0);
};
// SPLIT CUE: cue on the left ear, main on the right
RONE.splitCue = function(_ch, _ctl, value) {
    engine.setValue("[Master]", "headSplit", value > 0 ? 1 : 0);
};
// the source switches (and the start-up report): lights back on
RONE.sourceSwitch = function() {
    engine.beginTimer(150, function() {
        RONE.decks.forEach(function(d) { d.refreshLeds(); });
        RONE.fxHw = null;
        RONE.fxLeds();
    }, true);
};

// ---- NEEDLE strip -------------------------------------------------------------
// Touch a spot to jump there, slide to scrub through the track. The strip sends a
// 14-bit position (CC 0x2B coarse, then CC 0x4B fine; 0 = left end, 16383 = right)
// up to ~470 times a second, and nothing on touch or release. A tap wobbles for
// a few messages, so: median of the last 3 values, at most one jump per 30 ms,
// and the last value always lands (recorded 2026-12-11, test bench Test 3).
RONE.NEEDLE_MS = 30;
RONE.NEEDLE_NEW_TOUCH_MS = 120;
RONE.needle = [{}, {}];
RONE.needleCoarse = function(_ch, _ctl, value, _status, group) {
    RONE.needle[RONE.deckIndex(group)].msb = value;
};
RONE.needleFine = function(_ch, _ctl, value, _status, group) {
    var n = RONE.needle[RONE.deckIndex(group)], now = Date.now();
    if (!n.at || now - n.at > RONE.NEEDLE_NEW_TOUCH_MS) {
        n.vals = [];
        // a touch while the deck plays: only if allowed, or with SHIFT
        n.ignore = !RONE.needleWhilePlaying && !RONE.shift && engine.getValue(group, "play") > 0;
    }
    n.at = now;
    if (n.ignore || !engine.getValue(group, "track_loaded")) { return; }
    n.vals.push(((n.msb || 0) * 128 + value) / 16383);
    if (n.vals.length > 3) { n.vals.shift(); }
    var v = n.vals.slice().sort(function(a, b) { return a - b; })[Math.floor((n.vals.length - 1) / 2)];
    n.pending = Math.min(v, 0.998);       // the far right end: just before the end, not past it
    if (!n.timer) { RONE.needleApply(group); }
};
RONE.needleApply = function(group) {
    var n = RONE.needle[RONE.deckIndex(group)];
    n.timer = 0;
    if (n.pending === undefined) { return; }
    RONE.deck(group).jumped();
    engine.setValue(group, "playposition", n.pending);
    n.pending = undefined;
    n.timer = engine.beginTimer(RONE.NEEDLE_MS, function() { RONE.needleApply(group); }, true);
};

// ---- loops ------------------------------------------------------------------
// LOOP: auto loop on / off; SHIFT: reloop
RONE.loopButton = function(_ch, _ctl, value, status, group) {
    if (!RONE.pressed(value, status)) { return; }
    var d = RONE.deck(group);
    if (RONE.shift || engine.getValue(group, "loop_enabled")) {
        engine.setValue(group, "reloop_toggle", 1);
    } else {
        engine.setValue(group, "beatloop_activate", 1);
    }
    d.jumped();
};
// 1/2 X; SHIFT: loop in
RONE.loopHalfButton = function(_ch, _ctl, value, status, group) {
    var d = RONE.deck(group), down = RONE.pressed(value, status);
    RONE.ledPad(d.index, d.out.half, down ? RONE.BRIGHT : RONE.DIM);
    if (RONE.shift) { engine.setValue(group, "loop_in", down ? 1 : 0); return; }
    if (down) { engine.setValue(group, "loop_halve", 1); }
};
// 2X; SHIFT: loop out
RONE.loopDoubleButton = function(_ch, _ctl, value, status, group) {
    var d = RONE.deck(group), down = RONE.pressed(value, status);
    RONE.ledPad(d.index, d.out.dbl, down ? RONE.BRIGHT : RONE.DIM);
    if (RONE.shift) { engine.setValue(group, "loop_out", down ? 1 : 0); return; }
    if (down) { engine.setValue(group, "loop_double", 1); }
};

// ---- pads ---------------------------------------------------------------------
RONE.padModeButton = function(_ch, ctl, value, status, group) {
    if (!RONE.pressed(value, status)) { return; }
    var d = RONE.deck(group);
    d.padMode = ctl;
    d.updatePads();
};

RONE.parameter = function(dir) {
    return function(_ch, _ctl, value, status, group) {
        var d = RONE.deck(group), down = RONE.pressed(value, status);
        RONE.ledPad(d.index, dir < 0 ? d.out.paramL : d.out.paramR, down ? RONE.BRIGHT : RONE.DIM);
        if (!down) { return; }
        d.sizeShift = Math.max(-3, Math.min(3, d.sizeShift + dir));
        d.updatePads();
    };
};
RONE.parameterLeft = RONE.parameter(-1);
RONE.parameterRight = RONE.parameter(1);

RONE.pad = function(_ch, ctl, value, status, group) {
    var d = RONE.deck(group);
    var idx = ctl - RONE.PAD_FIRST;
    var shifted = idx >= 8 || RONE.shift;
    var p = idx % 8, n = p + 1;
    var down = RONE.pressed(value, status);
    var mode = RONE.PAD_MODES[d.padMode].name;
    if (mode === "hotcue") {
        if (shifted) {
            if (down) { engine.setValue(group, "hotcue_" + n + "_clear", 1); }
            return;
        }
        RONE.log(d, "HOT " + n + (down ? " down" : " up"));
        d.hold(down);
        var key = "hotcue_" + n + "_activate";
        d.exactly(function() { engine.setValue(group, key, down ? 1 : 0); });
        d.jumped();
    } else if (mode === "loop") {
        if (!down) { return; }
        var size = d.padSize(RONE.LOOP_SIZES, p);
        engine.setValue(group, "beatloop_size", size);
        engine.setValue(group, shifted ? "beatlooproll_activate" : "beatloop_" + size + "_toggle", 1);
        d.jumped();
    } else if (mode === "roll") {
        engine.setValue(group, "beatlooproll_" + d.padSize(RONE.ROLL_SIZES, p) + "_activate", down ? 1 : 0);
        d.jumped();
        RONE.ledPad(d.index, ctl, down ? RONE.PAD_MODES[d.padMode].bright : RONE.PAD_MODES[d.padMode].dim);
    } else if (mode === "sampler") {
        if (!down) { return; }
        var s = "[Sampler" + n + "]";
        if (shifted) {
            engine.setValue(s, engine.getValue(s, "play") ? "stop" : "eject", 1);
        } else if (engine.getValue(s, "track_loaded")) {
            engine.setValue(s, "cue_gotoandplay", 1);
        } else {
            engine.setValue(s, "LoadSelectedTrack", 1);
        }
    } else if (mode === "jump") {
        RONE.ledPad(d.index, ctl, down ? RONE.PAD_MODES[d.padMode].bright : RONE.PAD_MODES[d.padMode].dim);
        if (!down) { return; }
        var beats = RONE.JUMP_SIZES[p % 4] * Math.pow(2, d.sizeShift);
        d.jumped();
        engine.setValue(group, "beatjump", p < 4 ? beats : -beats);
    }
};

// ---- FX -----------------------------------------------------------------------
// left paddle -> FX unit 1 on deck 1, right paddle -> FX unit 2 on deck 2;
// FX1-FX3 turn effects 1-3 of unit 1 on/off, FX4-FX6 those of unit 2, several
// at once, as in Serato.
// How the ONE behaves (found on the hardware, with timings and Mixxx's log;
// the user guide agrees):
//  - each FX button is a light + an on/off state held in the ONE; a note from
//    the computer sets it (light included).
//  - a press lights that button only; hold one and press others to light
//    several; pressing the only lit one turns it off.
//  - it sends anything only while a paddle is engaged: the states that changed,
//    plus an answer to every note the computer sends, and all six at each paddle
//    move (paddle back to the middle: always "all off", whatever is lit). Serato's
//    start-up greeting does not change this.
// So: what is lit when a paddle goes up is exactly what turns on (prepare 1-3
// effects with the paddle in the middle, flip, all of them come in). With the
// paddle engaged each press turns just its own effect on or off. The script keeps
// its own copy of the ONE's states (fxHw), reads presses from what changed,
// ignores the answers to its own notes, and keeps the lights = the effects.
RONE.FX_GATHER_MS = 20;
RONE.fxHw = null;            // what the ONE holds now, as far as the script knows
RONE.fxBurst = null;
RONE.fxReleasedAt = -1e9;    // when a paddle last went back to the middle
RONE.fxPaddles = [false, false];
RONE.fxEngagedAt = -1e9;     // when a paddle last left the middle
RONE.fxSlot = function(n) {
    return "[EffectRack1_EffectUnit" + (n < 3 ? 1 : 2) + "_Effect" + (n % 3 + 1) + "]";
};
RONE.fxOn = function(n) { return engine.getValue(RONE.fxSlot(n), "enabled") ? true : false; };
// set the ONE's lights/states to the effects' on/off states (only what differs)
RONE.fxLeds = function() {
    if (RONE.fxQuiet) { return; }
    var force = RONE.fxHw === null;
    if (force) { RONE.fxHw = [false, false, false, false, false, false]; }
    for (var n = 0; n < 6; n++) {
        var want = RONE.fxOn(n);
        if (force || RONE.fxHw[n] !== want) {
            midi.sendShortMsg(n < 3 ? 0x98 : 0x99, n, want ? 0x7F : 0x00);
            RONE.fxHw[n] = want;
        }
    }
};
RONE.fxPaddle = function(_ch, _ctl, value, status, group) {
    var i = RONE.deckIndex(group), on = RONE.pressed(value, status);
    if (on && !RONE.fxPaddles[0] && !RONE.fxPaddles[1]) { RONE.fxEngagedAt = Date.now(); }
    RONE.fxPaddles[i] = on;
    if (!on) { RONE.fxReleasedAt = Date.now(); }
    engine.setValue("[EffectRack1_EffectUnit" + (i + 1) + "]", "group_" + group + "_enable", on ? 1 : 0);
};
RONE.fxArm = function(_ch, ctl, value, status, _group) {
    if (!RONE.fxBurst) {
        RONE.fxBurst = [];
        engine.beginTimer(RONE.FX_GATHER_MS, RONE.fxBurstEnd, true);
    }
    RONE.fxBurst.push({n: ctl, on: RONE.pressed(value, status)});
};
RONE.fxBurstEnd = function() {
    var b = RONE.fxBurst;
    RONE.fxBurst = null;
    if (!b || b.length === 0) { return; }
    var what = RONE.fxRead(b);
    if (RONE.DEBUG) {
        console.warn("RONE fx in: " + b.map(function(m) { return (m.on ? "+" : "-") + (m.n + 1); }).join(" ") +
            " -> " + what);
    }
    RONE.fxLeds();
};
RONE.fxQuiet = false;       // lights wait while the script switches several effects
RONE.fxSet = function(n, on) {
    RONE.fxQuiet = true;
    engine.setValue(RONE.fxSlot(n), "enabled", on ? 1 : 0);
    RONE.fxQuiet = false;
};
// act on the messages of one moment; says what it did (for the log)
RONE.fxRead = function(b) {
    var now = Date.now(), k, n;
    if (RONE.fxHw === null) { return "not ready"; }
    // with no paddle engaged (start-up report, paddle back to the middle) the ONE
    // says "all off" whatever is lit: that means nothing
    if (!RONE.fxPaddles[0] && !RONE.fxPaddles[1]) { return "ignored (paddles in the middle)"; }
    if (now - RONE.fxReleasedAt < 3 * RONE.FX_GATHER_MS) { return "ignored (paddle released)"; }
    var before = RONE.fxHw.slice(), after = RONE.fxHw.slice();
    for (k = 0; k < b.length; k++) { after[b[k].n] = b[k].on; }
    RONE.fxHw = after;
    // a paddle just left the middle: what the ONE has lit is what turns on
    if (now - RONE.fxEngagedAt < 3 * RONE.FX_GATHER_MS) {
        RONE.fxEngagedAt = -1e9;
        for (n = 0; n < 6; n++) { RONE.fxSet(n, after[n]); }
        return "paddle engaged, lit = on";
    }
    var turnedOn = [], lit = [], litBefore = [];
    for (n = 0; n < 6; n++) {
        if (after[n] && !before[n]) { turnedOn.push(n); }
        if (after[n]) { lit.push(n); }
        if (before[n]) { litBefore.push(n); }
    }
    if (turnedOn.length > 0) {
        // pressed an unlit button: it comes on (several if held together)
        turnedOn.forEach(function(t) { RONE.fxSet(t, true); });
        return "on FX" + turnedOn.map(function(t) { return t + 1; }).join(" FX");
    }
    if (lit.length === litBefore.length) { return "answer, nothing new"; }
    var pressed = -1;
    if (lit.length === 1) { pressed = lit[0]; }                                      // a lit one among several
    else if (lit.length === 0 && litBefore.length === 1) { pressed = litBefore[0]; } // the only lit one
    if (pressed < 0) { return "not understood"; }
    RONE.fxSet(pressed, false);
    return "off FX" + (pressed + 1);
};
// FX BEATS: a relative encoder (0x41 = one step right, 0x3F = one step left; Serato recording 2026-12-10).
// Like DEPTH it works on both FX units; RONE.FX_BEATS_TICKS encoder steps = one beat value (3 was too slow).
RONE.FX_BEATS_TICKS = 1;
RONE.fxBeatsAcc = 0;
RONE.fxBeats = function(_ch, _ctl, value) {
    RONE.fxBeatsAcc += value - 0x40;
    var steps = (RONE.fxBeatsAcc / RONE.FX_BEATS_TICKS) | 0;
    if (!steps) { return; }
    RONE.fxBeatsAcc -= steps * RONE.FX_BEATS_TICKS;
    SIROTTO.UNITS.forEach(function(u) { SIROTTO.stepBeats(u, steps); });
};

RONE.fxDepth = function(_ch, _ctl, value) {
    engine.setParameter("[EffectRack1_EffectUnit1]", "super1", value / 127);
    engine.setParameter("[EffectRack1_EffectUnit2]", "super1", value / 127);
};

// ---- library ------------------------------------------------------------------
// Each deck's SCROLL/LOAD knob browses (SHIFT: 10 at a time); pushing it loads
// that deck (pushed twice quickly: instant doubles); BACK goes to the crates.
RONE.SIDEBAR = 2;
RONE.TRACKS = 3;
RONE.focus = function() { return engine.getValue("[Library]", "focused_widget"); };
RONE.setFocus = function(w) { engine.setValue("[Library]", "focused_widget", w); };

RONE.scroll = function(_ch, _ctl, value) {
    var f = RONE.focus();
    if (f !== RONE.SIDEBAR && f !== RONE.TRACKS) { RONE.setFocus(RONE.TRACKS); }
    var steps = value - 0x40;
    engine.setValue("[Library]", "MoveVertical", steps * (RONE.shift ? 10 : 1));
};
RONE.scrollPush = function(ch, ctl, value, status, group) {
    if (RONE.focus() === RONE.SIDEBAR) {
        if (RONE.pressed(value, status)) { RONE.setFocus(RONE.TRACKS); }
        return;
    }
    RONE.loadDeck(ch, ctl, value, status, group);
};
RONE.back = function(_ch, _ctl, value, status) {
    if (!RONE.pressed(value, status)) { return; }
    if (RONE.shift) {
        engine.setValue("[Library]", "AutoDjAddBottom", 1);
    } else if (RONE.focus() === RONE.SIDEBAR) {
        engine.setValue("[Library]", "MoveLeft", 1);
    } else {
        RONE.setFocus(RONE.SIDEBAR);
    }
};
