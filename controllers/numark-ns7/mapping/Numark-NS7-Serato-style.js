// Numark NS7 (original, 15e4:0071) - Serato-style mapping for Mixxx 2.5+
// 2 decks. Needs the Ozzy driver (snd-usb-ozzy) on Linux for MIDI + audio.
// Controller testing, vinyl and turntablism: DJ Soul Rebel.
//
// Sources: djquartz "NS7 MIDI Chart v1.1", the Mixxx forum journal
// "WIP journal: detailed mapping for the Numark NS7" (input/output CSVs,
// platter timing constants). All MIDI is on channel 1 except the platter
// timing, which is pitch bend on channel 1 (deck 1) and channel 3 (deck 2).
//
// Platter model (motor ON, "vinyl" feel):
//   - The NS7 sends an encoder count (CC, wraps every 128) plus a 14-bit timing
//     counter (pitch bend, 2,822,400 Hz, wraps at 16384), about once per ms.
//   - Platter speed = counts x (ticks per count at motor speed) / ticks -> 1.0
//     when the motor turns it untouched (measured, TICKS_PER_COUNT).
//   - At motor speed the deck plays normally (tempo from the pitch fader,
//     keylock works). As soon as the platter is off motor speed (hand, nudge,
//     scratch, start, stop) the deck speed follows the platter every message
//     (scratch2 = platter speed x tempo), with a slow correction towards the
//     position the platter implies, so long scratch sessions cannot drift.
//     Both sides have the same speed at the handover, so it does not jump.
// Motor OFF: platter = jog (nudge) while playing, scrub while stopped.

var NS7S = {};
NS7S.VERSION = "0.13";
NS7S.DEBUG = true;              // diagnostic lines in Mixxx's log (mixxx.log)
NS7S.log = function(d, what) {
    if (!NS7S.DEBUG) { return; }
    var g = d.group;
    var cue = d.cueSeconds();
    console.warn("NS7S " + g + " " + what +
        " | play=" + engine.getValue(g, "play") + " follow=" + d.following +
        " spd=" + d.speed.toFixed(3) + " prev=" + d.preview + " parked=" + d.parkedAtCue +
        " pos=" + d.trackSeconds().toFixed(4) + " rep=" + d.posSec.toFixed(4) +
        " cue=" + (cue === null ? "-" : cue.toFixed(4)) + " t=" + Date.now() % 100000);
};

// ---- settings you may want to change ------------------------------------
NS7S.invertPitchFader = true;   // forum: fader down gives + in Mixxx
NS7S.pitchDeadZone = 0.006;     // fraction of fader travel snapped to 0 %
NS7S.pitchRanges = [0.08, 0.16, 0.50];
NS7S.motorOnAtStart = true;     // decks start in vinyl (motor) mode
NS7S.loadOnlyWhenStopped = true;

// New hot cues get Serato DJ Pro's colour for their number (1 red, 2 orange,
// 3 blue, 4 yellow, 5 green, 6 pink, 7 cyan, 8 purple), whatever Mixxx's
// colour preference says. Cues loaded with a track keep their own colours.
NS7S.seratoCueColors = true;
NS7S.SERATO_CUE_COLORS = [0xC02626, 0xF8821A, 0x173BA2, 0xFAC313, 0x1FAD26, 0xCE359E, 0x1DBEBD, 0x6823B6];
NS7S.CUE_LOAD_GRACE_MS = 1500;  // cue changes this close to a track load are the track's own cues

// ---- constants -----------------------------------------------------------
NS7S.ENCODER_WRAP = 128;
NS7S.CLOCK_WRAP = 16384;
NS7S.CLOCK_HZ = 2822400;
// Clock ticks per encoder count with the motor running untouched = 1.0x.
// Measured on DJ Soul Rebel's NS7 2026-12-09 (deck 2: 1384.5, sd 2.5; 2038.6
// counts/s). The forum's 3600 counts/turn gives 1411.2, 2 % off. [deck1, deck2]
// Each motor differs a little (deck 1 read 1.7 % slow on 2026-12-09), so every
// deck re-measures its own motor while it plays untouched (see calibrate()).
NS7S.TICKS_PER_COUNT = [1384.5 / 0.983, 1384.5];
NS7S.CAL_RANGE = 0.04;          // only platter speeds within 4 % of motor speed count
NS7S.CAL_WINDOW_S = 3;          // measure over 3 s of steady spinning
NS7S.CAL_BLOCK_S = 0.1;         // ... in 0.1 s blocks that must all agree
NS7S.CAL_STEADY = 0.005;        // within 0.5 % (a hand is never this steady)
NS7S.CAL_STEP = 0.5;            // move half way to the new reading each window
NS7S.CAL_LIMIT = 0.05;          // never more than 5 % from the starting value
// follow the platter when it is more than 1.5 % off motor speed for 3 ms;
// hand back when within 0.8 % for 40 ms
NS7S.FOLLOW_ENTER = 0.015;
NS7S.FOLLOW_EXIT = 0.008;
NS7S.FOLLOW_EXIT_MS = 40;
// drift correction while following: ignore < 40 ms, pull 2x the error per s
NS7S.DRIFT_DEADBAND = 0.04;
NS7S.DRIFT_GAIN = 2;
NS7S.HOLD_GAIN = 8;
NS7S.DRIFT_DEADBAND_PER_SPEED = 0.015;  // + this x |platter speed| (engine timing)
NS7S.JUMP_SETTLE_MS = 25;       // after a jump: wait for a position report this much later
NS7S.JUMP_TIMEOUT_MS = 300;     // ... or give up waiting after this
NS7S.AT_CUE_TOLERANCE = 0.03;
NS7S.SETTLE_MS = 50;
NS7S.QUANTIZE_RESTORE_MS = 120;
NS7S.SCRUB_START_COUNTS = 3;    // paused deck: platter steps (~1.5 ms of audio) before it scrubs
NS7S.SCRUB_WINDOW_MS = 150; // exact jump: quantize back on after the engine did it            // after Cue stops the deck: re-seek onto the cue point   // s: a paused deck this close to the cue point is "at" it
NS7S.JOG_COUNTS = 77;           // motor off: encoder counts per jog tick

// output (LED / motor) CC numbers, status 0xB0
NS7S.OUT = {
    faderStart: [0x00, 0x01], xfReverse: 0x02, prepare: 0x03, files: 0x04, crates: 0x05,
    vuL: 0x34, vuR: 0x35, phase: 0x36, allLights: 0x39,
    deck: [
        {sync: 0x07, cue: 0x08, play: 0x09, del: 0x0A, hot: [0x0B, 0x0C, 0x0D, 0x0E, 0x0F],
            keylock: 0x10, motorOff: 0x12, half: 0x13, dbl: 0x14, loop: 0x15, shiftL: 0x16,
            shiftR: 0x17, loopMode: 0x18, loopBtn: [0x19, 0x1A, 0x1B, 0x1C], zero: 0x37,
            motorBase: 0x41},
        {sync: 0x1D, cue: 0x1E, play: 0x1F, del: 0x20, hot: [0x21, 0x22, 0x23, 0x24, 0x25],
            keylock: 0x27, motorOff: 0x29, half: 0x2A, dbl: 0x2B, loop: 0x2C, shiftL: 0x2D,
            shiftR: 0x2E, loopMode: 0x2F, loopBtn: [0x30, 0x31, 0x32, 0x33], zero: 0x38,
            motorBase: 0x4B},
    ],
};
// motor offsets from motorBase
NS7S.MOTOR = {start: 0, stop: 1, softStart: 2, softStop: 3, rpm45: 4, reverse: 5,
    softStartTime: 6, softStopTime: 7};

NS7S.OFF = 0x00; NS7S.ON = 0x01; NS7S.RED = 0x01; NS7S.WHITE = 0x02;

NS7S.led = function(cc, value) {
    midi.sendShortMsg(0xB0, cc, value);
};

// ---- helpers ---------------------------------------------------------------
NS7S.deckIndex = function(group) {
    return group === "[Channel2]" ? 1 : 0;
};
NS7S.pressed = function(value, status) {
    return (status & 0xF0) === 0x90 && value > 0;
};

// 14-bit controls: MSB and LSB arrive as two CCs; keep both, use the newest pair.
NS7S.fourteen = {};
NS7S.fourteenBit = function(key, part, value) {
    var s = NS7S.fourteen[key] || {msb: 0, lsb: 0};
    s[part] = value;
    NS7S.fourteen[key] = s;
    return ((s.msb << 7) | s.lsb) / 16383;
};

// ---- init / shutdown --------------------------------------------------------
NS7S.init = function(_id, _debugging) {
    SIROTTO.start(1);        // the skin's gear and FX beats (sir-otto-skin.js)
    console.warn("NS7S version " + NS7S.VERSION + " loaded");
    NS7S.decks = [new NS7S.Deck(0), new NS7S.Deck(1)];
    NS7S.vuChannelMode = true;      // front switch: CH1-CH2 (true) or master
    NS7S.cueToMaster = false;
    NS7S.faderStart = [false, false];
    NS7S.lastXfader = 0.5;

    NS7S.connections = [];
    NS7S.lightConnections = [];
    NS7S.connect("[Master]", "VuMeterL", NS7S.updateVu);
    NS7S.connect("[Master]", "VuMeterR", NS7S.updateVu);
    NS7S.connect("[Channel1]", "VuMeter", NS7S.updateVu);
    NS7S.connect("[Channel2]", "VuMeter", NS7S.updateVu);
    NS7S.connect("[Library]", "focused_widget", function(v) {
        NS7S.led(NS7S.OUT.crates, v === 2 ? NS7S.ON : NS7S.OFF);
    });
    NS7S.connect("[Skin]", "show_maximized_library", function(v) {
        NS7S.led(NS7S.OUT.files, v ? NS7S.ON : NS7S.OFF);
    });

    NS7S.decks.forEach(function(d) {
        d.connectLeds();
    });
    NS7S.bpmMeterShown = -1;
    NS7S.phaseTimer = engine.beginTimer(60, NS7S.updatePhase);
    // pitch faders only take over once moved past the deck's current pitch
    // (after instant doubles, sync, or a track load that keeps the tempo)
    engine.softTakeover("[Channel1]", "rate", true);
    engine.softTakeover("[Channel2]", "rate", true);
    // diagnostics: what the mixer looks like once the NS7 has reported its knobs
    if (NS7S.DEBUG) {
        engine.beginTimer(3000, function() {
            ["[Channel1]", "[Channel2]"].forEach(function(g) {
                var eq = "[EqualizerRack1_" + g + "_Effect1]";
                console.warn("NS7S mixer " + g + " pregain=" + engine.getValue(g, "pregain").toFixed(3) +
                    " volume=" + engine.getValue(g, "volume").toFixed(3) +
                    " eqLowGain=" + engine.getValue(eq, "parameter1").toFixed(3) +
                    " eqMidGain=" + engine.getValue(eq, "parameter2").toFixed(3) +
                    " eqHighGain=" + engine.getValue(eq, "parameter3").toFixed(3) +
                    " eqLow=" + engine.getParameter(eq, "parameter1").toFixed(3) +
                    " eqMid=" + engine.getParameter(eq, "parameter2").toFixed(3) +
                    " eqHigh=" + engine.getParameter(eq, "parameter3").toFixed(3) +
                    " eqKills=" + engine.getValue(eq, "button_parameter1") + engine.getValue(eq, "button_parameter2") + engine.getValue(eq, "button_parameter3") +
                    " qfx=" + engine.getValue("[QuickEffectRack1_" + g + "]", "super1").toFixed(3) +
                    " qfxOn=" + engine.getValue("[QuickEffectRack1_" + g + "]", "enabled") +
                    " pfl=" + engine.getValue(g, "pfl") + " orient=" + engine.getValue(g, "orientation"));
            });
            console.warn("NS7S mixer master xfader=" + engine.getValue("[Master]", "crossfader").toFixed(3) +
                " xfMode=" + engine.getValue("[Mixer Profile]", "xFaderMode") +
                " xfCurve=" + engine.getValue("[Mixer Profile]", "xFaderCurve").toFixed(1) +
                " headMix=" + engine.getValue("[Master]", "headMix").toFixed(2) +
                " headSplit=" + engine.getValue("[Master]", "headSplit") +
                " gain=" + engine.getValue("[Master]", "gain").toFixed(3) +
                " balance=" + engine.getValue("[Master]", "balance").toFixed(2));
        }, true);
    }
    engine.beginTimer(800, NS7S.refreshLights, true);
    engine.beginTimer(2500, NS7S.refreshLights, true);
    // Serato starts with the selector in the crates; wait for the skin
    engine.beginTimer(1500, function() { NS7S.setFocus(NS7S.SIDEBAR); }, true);

    // ask the NS7 for the position of every knob and fader (Numark sysex,
    // found by the forum author with USBPcap)
    midi.sendSysexMsg([0xF0, 0x00, 0x01, 0x3F, 0x7F, 0x72, 0x60, 0x00, 0x01, 0x49,
        0x01, 0x00, 0x00, 0x00, 0x00, 0xF7], 16);
};

NS7S.shutdown = function() {
    SIROTTO.stop();
    NS7S.decks.forEach(function(d) {
        d.motor(NS7S.MOTOR.stop);
        if (d.timer) { engine.stopTimer(d.timer); }
    });
    if (NS7S.phaseTimer) { engine.stopTimer(NS7S.phaseTimer); }
    // any value on 0x39 switches every light off (and stops both platters)
    NS7S.led(NS7S.OUT.allLights, NS7S.OFF);
};

NS7S.connect = function(group, key, cb) {
    var c = engine.makeConnection(group, key, cb);
    if (c) {
        c.trigger();
        NS7S.connections.push(c);
        NS7S.lightConnections.push(c);
    }
    return c;
};

// Sends every light again. The NS7 can lose the lights sent while it is still busy starting up (it has just
// been told to switch everything off when the mapping is reloaded, and it is answering the request for all its
// knob positions), and a hot cue light is otherwise only sent when the cue changes.
NS7S.refreshLights = function() {
    NS7S.lightConnections.forEach(function(c) { c.trigger(); });
    NS7S.decks.forEach(function(d) {
        NS7S.led(d.out.del, d.deleteMode ? NS7S.ON : NS7S.OFF);
        d.updateHotLeds();
        d.updateMotorLed();
        d.updateLoopLeds();
    });
    NS7S.bpmMeterShown = -1;
};

// ---- Deck -------------------------------------------------------------------
NS7S.Deck = function(index) {
    this.index = index;
    this.group = "[Channel" + (index + 1) + "]";
    this.out = NS7S.OUT.deck[index];
    this.deleteMode = false; this.deleteDown = false; this.deleteCancel = false; this.deleteUsed = false;
    this.loopAuto = true;
    this.loopSel = 0;           // the saved loop SELECT chose last (hot cue number)
    this.rangeIndex = 0;
    this.motorOn = NS7S.motorOnAtStart;
    this.reverse = false;
    this.stopping = false;
    this.vinylStart = false;
    this.spinup = false;
    this.braking = false;
    this.jumpPending = false;   // a jump (cue, hot cue, loop) is being carried out
    this.jumpAt = 0;
    this.preview = false;       // cue / hot cue held on a paused deck
    this.cueHeld = false;       // Cue button down and previewing from the cue point
    this.parkedAtCue = false;   // paused exactly on the cue point (we put it there)
    // track position: Mixxx reports it 15x a second; in between it is
    // integrated from the speed we gave the engine
    this.posSec = 0;            // last reported position (s)
    this.posAt = 0;             // when it was reported (ms)
    this.sinceSec = 0;          // seconds moved since then
    this.rateAt = 0;            // ms time of the last speed change
    this.lastRate = 0;          // speed the engine is applying (x original)
    this.scratchValue = 0;      // last scratch2 value we sent
    this.held = 0;              // cue + hot cue buttons held down
    // platter state
    this.enc = null;            // last encoder value (0..127)
    this.pendingCounts = 0;     // counts since the last timing message
    this.clock = null;          // last timing value (0..16383)
    this.lastTickMs = 0;
    this.speed = 0;             // platter speed, 1.0 = motor speed
    this.following = false;     // deck speed driven by the platter (scratch2)
    this.dev = 0;               // consecutive readings off motor speed
    this.calm = 0;              // consecutive readings back at motor speed
    this.expected = 0;          // track seconds the platter says we are at
    this.jogCounter = 0;
    this.scrubAcc = 0;          // paused deck: steps moved, before scrubbing starts
    this.scrubAt = 0;
    var self = this;
    this.timer = engine.beginTimer(20, function() { self.platterIdle(); });
};

// a hot cue that appears while the track stays loaded was just set: colour it like Serato
NS7S.Deck.prototype.onCueStatus = function(n, v) {
    if (!NS7S.seratoCueColors || !v) { return; }
    var self = this, g = this.group;
    engine.beginTimer(400, function() {
        if (Date.now() - (self.loadAt || 0) < NS7S.CUE_LOAD_GRACE_MS) { return; }
        if (!engine.getValue(g, "hotcue_" + n + "_status")) { return; }
        engine.setValue(g, "hotcue_" + n + "_color", NS7S.SERATO_CUE_COLORS[n - 1]);
    }, true);
};

NS7S.Deck.prototype.connectLeds = function() {
    var self = this, o = this.out, g = this.group;
    NS7S.connect(g, "play_indicator", function(v) { NS7S.led(o.play, v ? NS7S.ON : NS7S.OFF); });
    var c = engine.makeConnection(g, "play", function(v) { self.integrate(); self.onPlay(v); self.integrate(); });
    if (c) { NS7S.connections.push(c); }
    c = engine.makeConnection(g, "playposition", function(v) { self.onPosition(v); });
    if (c) { NS7S.connections.push(c); }
    ["rate_ratio", "reverse", "scratch2_enable"].forEach(function(k) {
        var rc = engine.makeConnection(g, k, function() { self.integrate(); });
        if (rc) { NS7S.connections.push(rc); }
    });
    c = engine.makeConnection(g, "duration", function() { self.parkedAtCue = false; self.loadAt = Date.now(); });
    if (c) { NS7S.connections.push(c); }
    c = engine.makeConnection(g, "track_loaded", function() { self.loadAt = Date.now(); });
    if (c) { NS7S.connections.push(c); }
    [1, 2, 3, 4, 5, 6, 7, 8].forEach(function(n) {
        var hc = engine.makeConnection(g, "hotcue_" + n + "_status", function(v) { self.onCueStatus(n, v); });
        if (hc) { NS7S.connections.push(hc); }
    });
    NS7S.connect(g, "cue_indicator", function(v) { NS7S.led(o.cue, v ? NS7S.ON : NS7S.OFF); });
    NS7S.connect(g, "sync_enabled", function(v) { NS7S.led(o.sync, v ? NS7S.ON : NS7S.OFF); });
    NS7S.connect(g, "keylock", function(v) { NS7S.led(o.keylock, v ? NS7S.ON : NS7S.OFF); });
    NS7S.connect(g, "loop_enabled", function(v) {
        NS7S.led(o.loop, v ? NS7S.ON : NS7S.OFF);
        self.updateLoopLeds();
    });
    NS7S.connect(g, "loop_start_position", function() { self.updateLoopLeds(); });
    NS7S.connect(g, "loop_end_position", function() { self.updateLoopLeds(); });
    NS7S.connect(g, "beatloop_size", function() { self.updateLoopLeds(); });
    NS7S.connect(g, "rate", function(v) {
        NS7S.led(o.zero, Math.abs(v) < 0.0001 ? NS7S.ON : NS7S.OFF);
    });
    for (var i = 0; i < 5; i++) {
        NS7S.connect(g, "hotcue_" + (i + 1) + "_status", function() { self.updateHotLeds(); });
    }
    NS7S.led(o.del, NS7S.OFF);
    this.updateMotorLed();
    this.updateLoopLeds();
};

// Hot cue lights, as the owner knows them from Serato: dark = empty, red = a cue is stored, white = playing
// from it while the button is held on a paused deck. (Numark's manual says white for stored and red only while
// DELETE CUE is armed; the owner prefers red.) The DELETE CUE button's own light shows that it is armed.
NS7S.Deck.prototype.updateHotLeds = function() {
    for (var i = 0; i < 5; i++) {
        var v = engine.getValue(this.group, "hotcue_" + (i + 1) + "_status");   // 0 empty, 1 stored, 2 playing from it
        NS7S.led(this.out.hot[i], v === 2 ? NS7S.WHITE : (v > 0 ? NS7S.RED : NS7S.OFF));
    }
};

NS7S.Deck.prototype.motor = function(what, value) {
    NS7S.led(this.out.motorBase + what, value === undefined ? 0x00 : value);
};

NS7S.Deck.prototype.updateMotorLed = function() {
    NS7S.led(this.out.motorOff, this.motorOn ? NS7S.OFF : NS7S.ON);
};

NS7S.Deck.prototype.updateLoopLeds = function() {
    var o = this.out, g = this.group;
    NS7S.led(o.loopMode, this.loopAuto ? NS7S.WHITE : NS7S.RED);
    if (this.loopAuto) {
        var size = engine.getValue(g, "beatloop_size");
        var on = engine.getValue(g, "loop_enabled");
        [1, 2, 4, 8].forEach(function(s, i) {
            NS7S.led(o.loopBtn[i], Math.abs(size - s) < 0.001 ? (on ? NS7S.WHITE : NS7S.RED) : NS7S.OFF);
        });
    } else {
        var hasIn = engine.getValue(g, "loop_start_position") >= 0;
        var hasOut = engine.getValue(g, "loop_end_position") >= 0;
        NS7S.led(o.loopBtn[0], hasIn ? NS7S.RED : NS7S.OFF);
        NS7S.led(o.loopBtn[1], hasOut ? NS7S.RED : NS7S.OFF);
        NS7S.led(o.loopBtn[2], NS7S.OFF);
        NS7S.led(o.loopBtn[3], engine.getValue(g, "loop_enabled") ? NS7S.WHITE : NS7S.OFF);
    }
};

NS7S.deck = function(group) {
    return NS7S.decks[NS7S.deckIndex(group)];
};

// ---- transport -------------------------------------------------------------
NS7S.play = function(_ch, _ctl, value, status, group) {
    if (!NS7S.pressed(value, status)) { return; }
    var d = NS7S.deck(group);
    var playing = engine.getValue(group, "play");
    d.endScratch();
    d.parkedAtCue = false;
    if (d.preview) {
        // Play while holding Cue / a hot cue: keep playing after the button
        // is let go, and start the motor (audio already runs at tempo)
        d.preview = false;
        engine.setValue(group, "play", 1);
        if (d.motorOn) { d.startMotorUnderAudio(); }
        return;
    }
    if (!d.motorOn) {
        engine.setValue(group, "play", playing ? 0 : 1);
        return;
    }
    if (playing && !d.stopping) {
        // vinyl stop: the platter slows down with the start/stop knob, the
        // track follows it, and play turns off once the platter is still
        d.stopping = true;
        d.motor(NS7S.MOTOR.softStop);
    } else {
        // vinyl start: the track follows the platter as it speeds up
        d.stopping = false;
        d.vinylStart = true;
        engine.setValue(group, "play", 1);
        if (d.vinylStart) { d.onPlay(1); }  // not handled by the connection yet
    }
};

// Cue, Serato style (Mixxx's own cue button is not used: it treats a deck
// the platter is steering as "set a new cue point", and needs the paused
// deck to sit on the cue point to the sample, which a resting hand upsets).
//   playing, platter free  -> back to the cue point and stop
//   playing, platter held  -> jump to the cue point, stay parked under the hand
//   paused at the cue      -> play from it while held, platter standing still;
//                             let go = back to it exactly; Play while held = keep playing
//   paused elsewhere       -> set the cue point here
NS7S.cue = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    var down = NS7S.pressed(value, status);
    var playing = engine.getValue(group, "play");
    NS7S.log(d, down ? "CUE down" : "CUE up");
    if (!down) {
        if (d.cueHeld && d.preview) {
            engine.setValue(group, "cue_gotoandstop", 1);  // preview: no motor stop
            d.preview = false;
            d.jumped();
            d.parkedAtCue = true;
            d.settleOnCue();
        }
        d.cueHeld = false;
        return;
    }
    if (playing && !d.preview) {
        if (d.platterHeld()) {
            d.exactly(function() { engine.setValue(group, "cue_goto", 1); });
            d.jumped();
        } else {
            d.endScratch();
            d.stopping = false;
            engine.setValue(group, "cue_gotoandstop", 1);
            d.jumped();
            d.parkedAtCue = true;
            d.settleOnCue();
        }
        return;
    }
    if (playing) { return; }               // previewing a hot cue
    if (d.atCue()) {
        if (d.settleTimer) { engine.stopTimer(d.settleTimer); d.settleTimer = 0; }
        d.endScratch();
        d.braking = false;
        d.preview = true;
        d.cueHeld = true;
        d.exactly(function() {
            engine.setValue(group, "cue_goto", 1);
            engine.setValue(group, "play", 1);
        });
        d.jumped();
    } else {
        engine.setValue(group, "cue_set", 1);
        if (engine.getValue(group, "quantize")) {
            d.exactly(function() { engine.setValue(group, "cue_goto", 1); });
            d.jumped();
        }
        d.parkedAtCue = true;
    }
};

// after a stop the engine may coast part of an audio buffer past the cue
// point: once it is paused, put it back exactly
NS7S.Deck.prototype.settleOnCue = function() {
    var self = this;
    if (this.settleTimer) { engine.stopTimer(this.settleTimer); }
    this.settleTimer = engine.beginTimer(NS7S.SETTLE_MS, function() {
        self.settleTimer = 0;
        if (self.parkedAtCue && !self.preview && !engine.getValue(self.group, "play")) {
            self.exactly(function() { engine.setValue(self.group, "cue_goto", 1); });
            self.jumped();
            self.parkedAtCue = true;
        }
    }, true);
};

NS7S.Deck.prototype.cueSeconds = function() {
    var samples = engine.getValue(this.group, "cue_point");
    var sr = engine.getValue(this.group, "track_samplerate");
    if (samples < 0 || !sr) { return null; }
    return samples / (2 * sr);
};

NS7S.Deck.prototype.atCue = function() {
    if (this.parkedAtCue) { return true; }
    var c = this.cueSeconds();
    return c !== null && Math.abs(this.trackSeconds() - c) < NS7S.AT_CUE_TOLERANCE;
};

NS7S.Deck.prototype.platterHeld = function() {
    return this.motorOn && this.following && !this.stopping && Math.abs(this.speed) < 0.1;
};

// the track position was moved on purpose (cue, hot cue, loop, beat jump):
// once Mixxx reports the new position, the platter counts from there
// With Quantize on, Mixxx shifts any jump on a "playing" deck to keep the beat
// phase. A hand on the platter (or a preview) must land exactly on the cue:
// switch quantize off for this one jump, back on once the engine has done it.
NS7S.Deck.prototype.exactly = function(fn) {
    var g = this.group, self = this;
    if (this.quantizeTimer) {
        engine.stopTimer(this.quantizeTimer);
    } else {
        this.quantizeWas = engine.getValue(g, "quantize");
    }
    if (this.quantizeWas) { engine.setValue(g, "quantize", 0); }
    fn();
    this.quantizeTimer = engine.beginTimer(NS7S.QUANTIZE_RESTORE_MS, function() {
        self.quantizeTimer = 0;
        if (self.quantizeWas) { engine.setValue(g, "quantize", 1); }
    }, true);
};

// the deck plays on its own (not steered by a hand, not a preview)
NS7S.Deck.prototype.freelyPlaying = function() {
    return engine.getValue(this.group, "play") && !this.preview && !this.following;
};

NS7S.Deck.prototype.jumped = function() {
    this.parkedAtCue = false;
    this.jumpPending = true;
    this.jumpAt = Date.now();
};

NS7S.Deck.prototype.hold = function(down) {
    if (down) {
        this.held++;
        this.parkedAtCue = false;
        if (!engine.getValue(this.group, "play")) {
            this.endScratch();
            this.braking = false;
            this.preview = true;
        }
    } else {
        this.held = Math.max(0, this.held - 1);
    }
};

// The motor follows the deck: any start (Cue preview, hot cue, keyboard, Play)
// spins it up, any stop brakes it. Only the Play button gives the vinyl
// soft start (audio follows the platter); the rest start the audio at once
// and ignore the platter while it catches up, unless a hand slows it.
NS7S.CLONE_GRACE_MS = 250;
NS7S.Deck.prototype.onPlay = function(v) {
    NS7S.log(this, "play -> " + v);
    if (!this.motorOn) { return; }
    // instant doubles onto a playing deck: ignore the clone's play off/on, the motor keeps turning
    if (this.cloneKeepsPlaying && Date.now() - (this.cloneAt || 0) < NS7S.CLONE_GRACE_MS) {
        if (v) { this.cloneKeepsPlaying = false; }
        return;
    }
    if (v && this.preview) { return; }      // cue / hot cue preview: no motor
    if (!v && this.preview) { this.preview = false; return; }
    if (v) {
        this.parkedAtCue = false;
        this.braking = false;
        if (this.vinylStart) {
            this.vinylStart = false;
            this.spinup = false;
            this.motor(NS7S.MOTOR.softStart);
        } else if (!this.stopping) {
            this.startMotorUnderAudio();
        }
    } else if (!this.stopping) {
        this.spinup = false;
        this.braking = true;
        this.endScratch();
        this.motor(NS7S.MOTOR.stop);
    }
};

// SYNC, as on the NS7 with Serato: one press matches this deck's tempo to the other deck, once. It does not
// lock the decks together and it does not move the beats. (Mixxx's sync lock, when switched on from the screen,
// is switched off first: a locked deck ignores a one-time match.) The light is on while the button is down,
// and shows the lock if someone switches that on from the screen.
NS7S.sync = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    if (!NS7S.pressed(value, status)) {
        NS7S.led(d.out.sync, engine.getValue(group, "sync_enabled") ? NS7S.ON : NS7S.OFF);
        return;
    }
    if (engine.getValue(group, "sync_enabled")) { engine.setValue(group, "sync_enabled", 0); }
    engine.setValue(group, "beatsync_tempo", 1);
    engine.setValue(group, "beatsync_tempo", 0);
    NS7S.led(d.out.sync, NS7S.ON);
};

NS7S.keylock = function(_ch, _ctl, value, status, group) {
    if (NS7S.pressed(value, status)) { script.toggleControl(group, "keylock"); }
};

NS7S.bpmTap = function(_ch, _ctl, value, status, group) {
    engine.setValue(group, "bpm_tap", NS7S.pressed(value, status) ? 1 : 0);
};

// TRACK FORWARD / TRACK BACK, as on the NS7 with Serato. FORWARD loads the next track of the list. BACK goes to
// the start of the track; pressed again within its first seconds it loads the previous track of the list.
// "Next" and "previous" are counted from the track selected in the library. Like LOAD, loading never replaces a
// playing track (loadOnlyWhenStopped); going back to the start of a playing track is allowed.
NS7S.TRACK_BACK_RESTART_S = 3;
NS7S.trackSkip = function(dir) {
    return function(_ch, _ctl, value, status, group) {
        if (!NS7S.pressed(value, status)) { return; }
        var d = NS7S.deck(group);
        if (dir < 0) {
            var secs = engine.getValue(group, "playposition") * engine.getValue(group, "duration");
            if (secs > NS7S.TRACK_BACK_RESTART_S) {
                d.jumped();
                engine.setValue(group, "playposition", 0);
                return;
            }
        }
        if (NS7S.loadOnlyWhenStopped && engine.getValue(group, "play")) { return; }
        NS7S.setFocus(NS7S.TRACKS);
        var move = dir < 0 ? "MoveUp" : "MoveDown";
        engine.setValue("[Library]", move, 1);
        engine.setValue("[Library]", move, 0);
        d.loadAt = Date.now();
        engine.setValue(group, "LoadSelectedTrack", 1);
    };
};
NS7S.trackPrev = NS7S.trackSkip(-1);
NS7S.trackNext = NS7S.trackSkip(1);

NS7S.bleep = function(_ch, _ctl, value, status, group) {
    engine.setValue(group, "reverseroll", NS7S.pressed(value, status) ? 1 : 0);
};

// The REVERSE side of the switch latches: the deck plays backwards for as long as the switch sits there and
// forwards again the moment it returns to the middle (it sends a release then).
NS7S.reverse = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    var on = NS7S.pressed(value, status);
    if (d.reverse === on) { return; }
    d.reverse = on;
    engine.setValue(group, "reverse", d.reverse ? 1 : 0);
    if (d.motorOn) { d.motor(NS7S.MOTOR.reverse, d.reverse ? 0x01 : 0x00); }
};

NS7S.motorButton = function(_ch, _ctl, value, status, group) {
    if (!NS7S.pressed(value, status)) { return; }
    var d = NS7S.deck(group);
    d.motorOn = !d.motorOn;
    d.endScratch();
    d.spinup = false;
    d.braking = false;
    if (d.motorOn) {
        if (engine.getValue(group, "play")) { d.motor(NS7S.MOTOR.softStart); }
    } else {
        d.motor(NS7S.MOTOR.stop);
    }
    d.updateMotorLed();
};

// start/stop time knobs set the platter's soft start/stop speed
NS7S.startTime = function(_ch, _ctl, value, _status, group) {
    NS7S.deck(group).motor(NS7S.MOTOR.softStartTime, value);
};
NS7S.stopTime = function(_ch, _ctl, value, _status, group) {
    NS7S.deck(group).motor(NS7S.MOTOR.softStopTime, value);
};

// STRIP SEARCH: a finger sends 1..127 (left end = start of the track, right end = its end). 0 means no finger:
// the NS7 sends it when the finger lifts and when it reports its state at start-up, so it must not move the track.
NS7S.stripSearch = function(_ch, _ctl, value, _status, group) {
    if (value === 0) { return; }
    NS7S.deck(group).jumped();
    engine.setValue(group, "playposition", (value - 1) / 126);
};

// ---- pitch -----------------------------------------------------------------
NS7S.pitch = function(_ch, ctl, value, _status, group) {
    var part = ctl >= 0x20 ? "lsb" : "msb";
    var v = NS7S.fourteenBit(group + "pitch", part, value);
    if (NS7S.invertPitchFader) { v = 1 - v; }
    if (Math.abs(v - 0.5) < NS7S.pitchDeadZone) { v = 0.5; }
    engine.setParameter(group, "rate", v);
};

NS7S.pitchRange = function(_ch, _ctl, value, status, group) {
    if (!NS7S.pressed(value, status)) { return; }
    var d = NS7S.deck(group);
    d.rangeIndex = (d.rangeIndex + 1) % NS7S.pitchRanges.length;
    engine.setValue(group, "rateRange", NS7S.pitchRanges[d.rangeIndex]);
};

NS7S.bendDown = function(_ch, _ctl, value, status, group) {
    engine.setValue(group, "rate_temp_down", NS7S.pressed(value, status) ? 1 : 0);
};
NS7S.bendUp = function(_ch, _ctl, value, status, group) {
    engine.setValue(group, "rate_temp_up", NS7S.pressed(value, status) ? 1 : 0);
};

// ---- hot cues --------------------------------------------------------------
// DELETE CUE, as on the NS7 with Serato. A press arms it (the button lights) and the next hot cue pressed is
// erased. Held down, it erases every hot cue pressed until it is let go. A second
// press without erasing anything disarms it.
NS7S.deleteButton = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    if (NS7S.pressed(value, status)) {
        d.deleteDown = true;
        d.deleteCancel = d.deleteMode;          // already armed: this press is the "never mind"
        d.deleteUsed = false;
        d.deleteMode = true;
    } else {
        d.deleteDown = false;
        if (d.deleteCancel || d.deleteUsed) { d.deleteMode = false; }
    }
    NS7S.led(d.out.del, d.deleteMode ? NS7S.ON : NS7S.OFF);
    d.updateHotLeds();
};

NS7S.hotcue = function(_ch, ctl, value, status, group) {
    var d = NS7S.deck(group);
    var base = d.index === 0 ? 0x13 : 0x34;
    var n = ctl - base + 1;
    var down = NS7S.pressed(value, status);
    if (d.deleteMode) {
        if (!down) { return; }
        engine.setValue(group, "hotcue_" + n + "_clear", 1);
        engine.setValue(group, "hotcue_" + n + "_clear", 0);
        d.deleteUsed = true;
        if (!d.deleteDown) { d.deleteMode = false; }
        NS7S.led(d.out.del, d.deleteMode ? NS7S.ON : NS7S.OFF);
        d.updateHotLeds();
        return;
    }
    NS7S.log(d, "HOT " + n + (down ? " down" : " up"));
    d.hold(down);
    // Serato: a hot cue always lands exactly on its point (Mixxx with Quantize
    // on would shift it to keep the beat phase, a different spot every time)
    var key = "hotcue_" + n + "_activate";
    d.exactly(function() { engine.setValue(group, key, down ? 1 : 0); });
    d.jumped();
};

// ---- loops -----------------------------------------------------------------
NS7S.loopMode = function(_ch, _ctl, value, status, group) {
    if (!NS7S.pressed(value, status)) { return; }
    var d = NS7S.deck(group);
    d.loopAuto = !d.loopAuto;
    d.updateLoopLeds();
};

// SELECT, as on the NS7 with Serato: steps through the loops saved in the track and makes the next one the
// current loop without switching it on; ON / OFF and RELOOP then work on it. Serato's saved loops 1-8 are Mixxx's
// hot cues 9-16 (that is where Mixxx's Serato import puts them, and where the skin's loop slots save them).
// With a loop in point but no out point yet, SELECT cancels that unfinished loop.
NS7S.SAVED_LOOP_SLOTS = [9, 10, 11, 12, 13, 14, 15, 16];
NS7S.LOOP_CUE = 4;                  // Mixxx's hotcue_N_type for a saved loop
NS7S.selectLoop = function(d) {
    var g = d.group;
    var start = engine.getValue(g, "loop_start_position"), end = engine.getValue(g, "loop_end_position");
    if (start >= 0 && end < 0) {
        engine.setValue(g, "loop_remove", 1);
        engine.setValue(g, "loop_remove", 0);
        return;
    }
    var saved = NS7S.SAVED_LOOP_SLOTS.filter(function(n) {
        var from = engine.getValue(g, "hotcue_" + n + "_position"), to = engine.getValue(g, "hotcue_" + n + "_endposition");
        return engine.getValue(g, "hotcue_" + n + "_type") === NS7S.LOOP_CUE && from >= 0 && to > from;
    });
    if (!saved.length) { return; }
    var next = saved.filter(function(n) { return n > d.loopSel; })[0] || saved[0];
    d.loopSel = next;
    if (engine.getValue(g, "loop_enabled")) {           // leave the loop that is playing before changing it
        engine.setValue(g, "reloop_toggle", 1);
        engine.setValue(g, "reloop_toggle", 0);
    }
    var from = engine.getValue(g, "hotcue_" + next + "_position"), to = engine.getValue(g, "hotcue_" + next + "_endposition");
    // Mixxx drops a loop whose start is not before its end, so set the two in the order that never crosses
    if (end >= 0 && from >= end) {
        engine.setValue(g, "loop_end_position", to); engine.setValue(g, "loop_start_position", from);
    } else {
        engine.setValue(g, "loop_start_position", from); engine.setValue(g, "loop_end_position", to);
    }
};

// RELOOP, as on the NS7 with Serato: jumps to the start of the loop and switches it on; already looping, it
// jumps to the start and keeps looping. Without a loop it does nothing.
NS7S.reloop = function(d) {
    var g = d.group;
    var start = engine.getValue(g, "loop_start_position"), end = engine.getValue(g, "loop_end_position");
    if (start < 0 || end <= start) { return; }
    d.jumped();
    engine.setValue(g, "loop_in_goto", 1);
    engine.setValue(g, "loop_in_goto", 0);
    if (!engine.getValue(g, "loop_enabled")) {
        engine.setValue(g, "reloop_toggle", 1);
        engine.setValue(g, "reloop_toggle", 0);
    }
};

// four buttons: auto = 1/2/4/8-beat loops; manual = in / out / select / reloop
NS7S.loopButton = function(_ch, ctl, value, status, group) {
    var d = NS7S.deck(group);
    var n = ctl - (d.index === 0 ? 0x28 : 0x49);
    var down = NS7S.pressed(value, status);
    if (d.loopAuto) {
        if (down) { engine.setValue(group, "beatloop_" + [1, 2, 4, 8][n] + "_toggle", 1); }
        return;
    }
    if (n === 2) {
        if (down) { NS7S.selectLoop(d); }
    } else if (n === 3) {
        if (down) { NS7S.reloop(d); }
    } else {
        engine.setValue(group, n === 0 ? "loop_in" : "loop_out", down ? 1 : 0);
        d.jumped();
    }
    d.updateLoopLeds();
};

NS7S.loopOnOff = function(_ch, _ctl, value, status, group) {
    if (NS7S.pressed(value, status)) {
        engine.setValue(group, "reloop_toggle", 1);
        NS7S.deck(group).jumped();
    }
};

NS7S.loopHalf = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    var down = NS7S.pressed(value, status);
    NS7S.led(d.out.half, down ? NS7S.ON : NS7S.OFF);
    if (down) { engine.setValue(group, "loop_halve", 1); }
};

NS7S.loopDouble = function(_ch, _ctl, value, status, group) {
    var d = NS7S.deck(group);
    var down = NS7S.pressed(value, status);
    NS7S.led(d.out.dbl, down ? NS7S.ON : NS7S.OFF);
    if (down) { engine.setValue(group, "loop_double", 1); }
};

// SHIFT, as on the NS7 with Serato: moves the current loop left or right by its own length, whether it is
// switched on or not. Without a loop it does nothing. With a beat grid Mixxx moves it (a playing loop keeps
// playing, moved along); without one the two loop points are moved directly.
NS7S.loopShift = function(dir) {
    return function(_ch, _ctl, value, status, group) {
        var d = NS7S.deck(group);
        var down = NS7S.pressed(value, status);
        NS7S.led(dir < 0 ? d.out.shiftL : d.out.shiftR, down ? NS7S.ON : NS7S.OFF);
        if (!down) { return; }
        var start = engine.getValue(group, "loop_start_position"), end = engine.getValue(group, "loop_end_position");
        if (start < 0 || end <= start) { return; }
        var len = end - start;                                  // in samples: two per frame
        var bpm = engine.getValue(group, "file_bpm"), rate = engine.getValue(group, "track_samplerate");
        if (engine.getValue(group, "loop_enabled")) { d.jumped(); }
        if (bpm > 0 && rate > 0) {
            engine.setValue(group, "loop_move", dir * (len / 2 / rate) * bpm / 60);
        } else if (dir > 0) {
            engine.setValue(group, "loop_end_position", end + len); engine.setValue(group, "loop_start_position", end);
        } else if (start - len >= 0) {
            engine.setValue(group, "loop_start_position", start - len); engine.setValue(group, "loop_end_position", start);
        }
    };
};
NS7S.loopShiftLeft = NS7S.loopShift(-1);
NS7S.loopShiftRight = NS7S.loopShift(1);

// ---- mixer -----------------------------------------------------------------
// one handler for every 14-bit mixer control; the CC number says which
NS7S.MIXER = {
    0x0C: ["[Channel1]", "pregain"], 0x11: ["[Channel2]", "pregain"],
    0x0B: ["[EqualizerRack1_[Channel1]_Effect1]", "parameter3"],
    0x10: ["[EqualizerRack1_[Channel2]_Effect1]", "parameter3"],
    0x0A: ["[EqualizerRack1_[Channel1]_Effect1]", "parameter2"],
    0x0F: ["[EqualizerRack1_[Channel2]_Effect1]", "parameter2"],
    0x09: ["[EqualizerRack1_[Channel1]_Effect1]", "parameter1"],
    0x0E: ["[EqualizerRack1_[Channel2]_Effect1]", "parameter1"],
    0x08: ["[Channel1]", "volume"], 0x0D: ["[Channel2]", "volume"],
    0x07: ["[Master]", "crossfader"],
};

NS7S.mixer14 = function(_ch, ctl, value, _status, _group) {
    var msb = ctl >= 0x20 ? ctl - 0x20 : ctl;
    var target = NS7S.MIXER[msb];
    if (!target) { return; }
    var v = NS7S.fourteenBit("mix" + msb, ctl >= 0x20 ? "lsb" : "msb", value);
    engine.setParameter(target[0], target[1], v);
    if (msb === 0x07) { NS7S.faderStartCheck(v); }
};

// headphone cue fader: left = deck 1, middle = both, right = deck 2
NS7S.cueFader = function(_ch, ctl, value, _status, _group) {
    var v = NS7S.fourteenBit("cuefader", ctl >= 0x20 ? "lsb" : "msb", value);
    engine.setValue("[Channel1]", "pfl", v < 0.6 ? 1 : 0);
    engine.setValue("[Channel2]", "pfl", v > 0.4 ? 1 : 0);
};

NS7S.cueSwitch = function(_ch, _ctl, value, status, _group) {
    // switch ON = headphones hear CH1-CH2 cue, OFF = master
    NS7S.cueToMaster = !NS7S.pressed(value, status);
    engine.setParameter("[Master]", "headMix", NS7S.cueToMaster ? 1 : 0);
};

NS7S.masterVolume = function(_ch, _ctl, value) { engine.setParameter("[Master]", "gain", value / 127); };
NS7S.boothVolume = function(_ch, _ctl, value) { engine.setParameter("[Master]", "booth_gain", value / 127); };
NS7S.headVolume = function(_ch, _ctl, value) { engine.setParameter("[Master]", "headGain", value / 127); };

NS7S.vuSwitch = function(_ch, _ctl, value, status, _group) {
    NS7S.vuChannelMode = NS7S.pressed(value, status);
    NS7S.updateVu();
};

NS7S.updateVu = function() {
    var l, r;
    if (NS7S.vuChannelMode) {
        l = engine.getValue("[Channel1]", "VuMeter");
        r = engine.getValue("[Channel2]", "VuMeter");
    } else {
        l = engine.getValue("[Master]", "VuMeterL");
        r = engine.getValue("[Master]", "VuMeterR");
    }
    NS7S.led(NS7S.OUT.vuL, Math.round(l * 0x14));
    NS7S.led(NS7S.OUT.vuR, Math.round(r * 0x14));
};

// crossfader contour knob (front): left = smooth blend, right = sharp scratch
// cut (the other deck is fully in within a hair of the edge). Mixxx curve:
// gain = 1 - x^curve on the side being faded out; additive mode.
NS7S.CONTOUR_SMOOTH_BELOW = 0.08;   // knob fully left: constant-power blend
NS7S.xfContour = function(_ch, _ctl, value, _status, _group) {
    var v = value / 127;
    var curve, mode;
    if (v < NS7S.CONTOUR_SMOOTH_BELOW) {
        mode = 1;                    // constant power
        curve = 1;
    } else {
        mode = 0;                    // additive: both full in the middle
        curve = Math.pow(1000, (v - NS7S.CONTOUR_SMOOTH_BELOW) / (1 - NS7S.CONTOUR_SMOOTH_BELOW));
        curve = Math.max(1, Math.min(1000, curve));
    }
    engine.setValue("[Mixer Profile]", "xFaderMode", mode);
    engine.setValue("[Mixer Profile]", "xFaderCurve", curve);
    engine.setValue("[Mixer Profile]", "xFaderCalibration", Math.pow(0.5, 1 / curve));
};

NS7S.xfReverse = function(_ch, _ctl, value, status, _group) {
    if (!NS7S.pressed(value, status)) { return; }
    script.toggleControl("[Mixer Profile]", "xFaderReverse");
    NS7S.led(NS7S.OUT.xfReverse, engine.getValue("[Mixer Profile]", "xFaderReverse") ? NS7S.ON : NS7S.OFF);
};

// fader start: opening the crossfader towards a deck starts it; closing it
// fully sends it back to its cue point
NS7S.faderStartButton = function(_ch, ctl, value, status, _group) {
    if (!NS7S.pressed(value, status)) { return; }
    var i = ctl - 0x02;
    NS7S.faderStart[i] = !NS7S.faderStart[i];
    NS7S.led(NS7S.OUT.faderStart[i], NS7S.faderStart[i] ? NS7S.ON : NS7S.OFF);
};

NS7S.faderStartCheck = function(v) {
    var prev = NS7S.lastXfader;
    NS7S.lastXfader = v;
    var closed = [function(x) { return x > 0.98; }, function(x) { return x < 0.02; }];
    for (var i = 0; i < 2; i++) {
        if (!NS7S.faderStart[i]) { continue; }
        var g = "[Channel" + (i + 1) + "]";
        if (closed[i](prev) && !closed[i](v)) { engine.setValue(g, "play", 1); }
        if (!closed[i](prev) && closed[i](v)) { engine.setValue(g, "cue_gotoandstop", 1); }
    }
};

// BPM METER (the row of lights above MASTER), as Numark describes it: it compares the tempo of the two decks.
// The white centre light (6 of 11) means the BPMs match; otherwise the lit light leans towards the faster deck,
// further out for a bigger difference. Dark unless both decks have a track with a BPM.
// The steps are in BPM: the first one off centre is already a difference you can hear drift within a few bars.
NS7S.BPM_METER_STEPS = [0.05, 0.2, 0.5, 1, 2];      // up to this difference: centre, 1, 2, 3, 4 lights out; beyond: 5
NS7S.bpmMeterLight = function(bpm1, bpm2) {
    if (!(bpm1 > 0) || !(bpm2 > 0)) { return 0; }
    var diff = Math.abs(bpm1 - bpm2), out = 0;
    while (out < NS7S.BPM_METER_STEPS.length && diff >= NS7S.BPM_METER_STEPS[out]) { out++; }
    return 6 + (bpm1 > bpm2 ? -out : out);              // deck 1 is on the left
};
NS7S.updatePhase = function() {
    var light = NS7S.bpmMeterLight(engine.getValue("[Channel1]", "bpm"), engine.getValue("[Channel2]", "bpm"));
    if (light === NS7S.bpmMeterShown) { return; }
    NS7S.bpmMeterShown = light;
    NS7S.led(NS7S.OUT.phase, light);
};

// ---- library ---------------------------------------------------------------
// Serato's selector: one panel has it (Crates or the track list); the scroll
// knob moves in that panel, pressing it switches panel, FWD/BACK move between
// panels, CRATES jumps to the crates. Mixxx: focused_widget 2 = sidebar
// (crates, playlists, Auto DJ ...), 3 = track table, 1 = search box.
NS7S.SIDEBAR = 2;
NS7S.TRACKS = 3;
NS7S.focus = function() { return engine.getValue("[Library]", "focused_widget"); };
NS7S.setFocus = function(w) { engine.setValue("[Library]", "focused_widget", w); };

NS7S.browse = function(_ch, _ctl, value) {
    var f = NS7S.focus();
    // nothing (or the search box) selected: start in the track list, as the
    // knob does in Serato after a search
    if (f !== NS7S.SIDEBAR && f !== NS7S.TRACKS) { NS7S.setFocus(NS7S.TRACKS); }
    engine.setValue("[Library]", "MoveVertical", value > 0x40 ? value - 0x80 : value);
};
// knob push: crates -> into that crate's tracks; tracks -> back to the crates
NS7S.browsePush = function(_ch, _ctl, value, status) {
    if (!NS7S.pressed(value, status)) { return; }
    NS7S.setFocus(NS7S.focus() === NS7S.TRACKS ? NS7S.SIDEBAR : NS7S.TRACKS);
};
// FWD: selector to the track list
NS7S.selectForward = function(_ch, _ctl, value, status) {
    if (NS7S.pressed(value, status)) { NS7S.setFocus(NS7S.TRACKS); }
};
// BACK: tracks -> crates; in the crates it closes a sub-crate / goes to parent
NS7S.selectBack = function(_ch, _ctl, value, status) {
    if (!NS7S.pressed(value, status)) { return; }
    if (NS7S.focus() === NS7S.SIDEBAR) {
        engine.setValue("[Library]", "MoveLeft", 1);
    } else {
        NS7S.setFocus(NS7S.SIDEBAR);
    }
};
NS7S.crates = function(_ch, _ctl, value, status) {
    if (NS7S.pressed(value, status)) { NS7S.setFocus(NS7S.SIDEBAR); }
};
// FILES: Serato's file browser. Mixxx has no control to open its "Computer"
// view, so this gives the library the whole screen (press again to go back)
NS7S.files = function(_ch, _ctl, value, status) {
    if (NS7S.pressed(value, status)) { script.toggleControl("[Skin]", "show_maximized_library"); }
};
// PREPARE: Serato's Prepare panel = Mixxx's Auto DJ queue. Mixxx has no
// control to open that view, so: selector to the sidebar (Auto DJ is at the
// top of it); the light shows the queue has tracks waiting
NS7S.prepare = function(_ch, _ctl, value, status) {
    if (NS7S.pressed(value, status)) { NS7S.setFocus(NS7S.SIDEBAR); }
};
// LOAD PREPARE: add the selected track to the Prepare (Auto DJ) queue
NS7S.loadPreview = function(_ch, _ctl, value, status) {
    var down = NS7S.pressed(value, status);
    NS7S.led(NS7S.OUT.prepare, down ? NS7S.ON : NS7S.OFF);
    if (down) { engine.setValue("[Library]", "AutoDjAddBottom", 1); }
};
// LOAD A / B; pressed twice quickly = Serato "instant doubles": the deck gets
// the other deck's track, position, play state, tempo, pitch and loop (Mixxx's
// CloneFromDeck). A single press waits out the double-press window before it
// loads, so a double press never races a normal load.
NS7S.DOUBLE_PRESS_MS = 350;
NS7S.loadTimer = [0, 0];
NS7S.loadDeck = function(_ch, _ctl, value, status, group) {
    if (!NS7S.pressed(value, status)) { return; }
    var i = NS7S.deckIndex(group);
    // double press = instant doubles, also on a playing deck (Serato: re-sync a
    // double that drifted); a single press never replaces a playing track
    if (NS7S.loadTimer[i]) {
        engine.stopTimer(NS7S.loadTimer[i]);
        NS7S.loadTimer[i] = 0;
        var d = NS7S.deck(group);
        NS7S.log(d, "instant double");
        d.loadAt = Date.now();
        // Mixxx's clone switches play off and straight back on (a few ms). On a deck that keeps
        // playing, that must not stop and restart the motor: the jerk made the track follow the
        // platter for half a second and land up to ~0.15 s off the other deck.
        var src = i === 0 ? "[Channel2]" : "[Channel1]";
        d.cloneKeepsPlaying = engine.getValue(group, "play") > 0 && engine.getValue(src, "play") > 0;
        d.cloneAt = Date.now();
        engine.setValue(group, "CloneFromDeck", i === 0 ? 2 : 1);
        d.jumped();
        return;
    }
    NS7S.loadTimer[i] = engine.beginTimer(NS7S.DOUBLE_PRESS_MS, function() {
        NS7S.loadTimer[i] = 0;
        if (NS7S.loadOnlyWhenStopped && engine.getValue(group, "play")) { return; }
        NS7S.deck(group).loadAt = Date.now();
        engine.setValue(group, "LoadSelectedTrack", 1);
    }, true);
};

// ---- platter -----------------------------------------------------------------
// CC: encoder position. It arrives together with a pitch-bend timing value
// (1 pair per ms while turning); the work happens when the timing value comes in.
NS7S.platterEncoder = function(_ch, _ctl, value, _status, group) {
    var d = NS7S.deck(group);
    if (d.enc !== null) {
        var delta = value - d.enc;
        if (delta > NS7S.ENCODER_WRAP / 2) { delta -= NS7S.ENCODER_WRAP; }
        if (delta < -NS7S.ENCODER_WRAP / 2) { delta += NS7S.ENCODER_WRAP; }
        d.pendingCounts += delta;
    }
    d.enc = value;
};

NS7S.platterTiming = function(_ch, lsb, msb, _status, group) {
    NS7S.deck(group).platterTick((msb << 7) | lsb);
};

// Motor calibration: while the motor spins the platter on its own (any play
// state, steady within 0.5 % for 3 s, within 4 % of the current figure) the
// average speed is this deck's real motor speed.
NS7S.Deck.prototype.calReset = function() {
    this.calCounts = 0; this.calTicks = 0;
    this.blkCounts = 0; this.blkTicks = 0;
    this.calMin = Infinity; this.calMax = -Infinity;
};

NS7S.Deck.prototype.calibrate = function(counts, ticks) {
    if (this.calTicks === undefined) { this.calReset(); this.calStart = NS7S.TICKS_PER_COUNT[this.index]; }
    var tpc = NS7S.TICKS_PER_COUNT[this.index];
    if (!this.motorOn || this.spinup || this.braking || this.stopping || counts <= 0) { this.calReset(); return; }
    this.blkCounts += counts; this.blkTicks += ticks;
    if (this.blkTicks < NS7S.CAL_BLOCK_S * NS7S.CLOCK_HZ) { return; }
    var b = this.blkCounts * tpc / this.blkTicks;
    this.blkCounts = 0; this.blkTicks = 0;
    if (Math.abs(b - 1) > NS7S.CAL_RANGE) { this.calReset(); return; }
    this.calMin = Math.min(this.calMin, b); this.calMax = Math.max(this.calMax, b);
    if (this.calMax - this.calMin > NS7S.CAL_STEADY) { this.calReset(); return; }
    this.calCounts += b * NS7S.CAL_BLOCK_S * NS7S.CLOCK_HZ / tpc; this.calTicks += NS7S.CAL_BLOCK_S * NS7S.CLOCK_HZ;
    if (this.calTicks < NS7S.CAL_WINDOW_S * NS7S.CLOCK_HZ) { return; }
    var r = this.calCounts * tpc / this.calTicks;          // motor speed in current units
    var next = tpc / Math.pow(r, NS7S.CAL_STEP);
    var lo = this.calStart * (1 - NS7S.CAL_LIMIT), hi = this.calStart * (1 + NS7S.CAL_LIMIT);
    next = Math.min(hi, Math.max(lo, next));
    if (Math.abs(r - 1) > 0.0005) {
        NS7S.TICKS_PER_COUNT[this.index] = next;
        this.speed /= Math.pow(r, NS7S.CAL_STEP);
        NS7S.log(this, "motor cal " + r.toFixed(4) + " -> ticks/count " + next.toFixed(1));
    }
    this.calReset();
};

NS7S.Deck.prototype.nominalCps = function() {
    return NS7S.CLOCK_HZ / NS7S.TICKS_PER_COUNT[this.index];
};

NS7S.Deck.prototype.platterTick = function(clock) {
    var counts = this.pendingCounts;
    this.pendingCounts = 0;
    var now = Date.now();
    var elapsedMs = now - this.lastTickMs;
    this.lastTickMs = now;
    var oldClock = this.clock;
    this.clock = clock;
    if (oldClock === null || counts === 0) { return; }

    // Hardware clock (exact to about 0.15 %) wraps every 5.8 ms. Above ~0.1x
    // the NS7 sends a step at least every 5 ms, so it cannot wrap between two
    // messages: trust it even when delivery stalls (seen: 7 ms stall + burst
    // every 5 s). Only when the platter was nearly still can a wrap hide in
    // the gap; then the wall clock says how many.
    var ticks = clock - oldClock;
    if (ticks <= 0) { ticks += NS7S.CLOCK_WRAP; }
    if (Math.abs(this.speed) < 0.15) {
        var wallTicks = elapsedMs * NS7S.CLOCK_HZ / 1000;
        if (elapsedMs > 200) {
            ticks = wallTicks;           // long pause: rough estimate is enough
        } else if (wallTicks - ticks > NS7S.CLOCK_WRAP / 2) {
            ticks += Math.round((wallTicks - ticks) / NS7S.CLOCK_WRAP) * NS7S.CLOCK_WRAP;
        }
    }
    var raw = counts * NS7S.TICKS_PER_COUNT[this.index] / ticks;
    this.speed += 0.5 * (raw - this.speed);
    this.calibrate(counts, ticks);
    this.update(counts);
};

// called every 20 ms: when the messages stop, the platter is slowing or held
NS7S.Deck.prototype.platterIdle = function() {
    var quiet = Date.now() - this.lastTickMs;
    if (quiet < 10) { return; }
    // at most one count since the last message
    var bound = 1000 / quiet / this.nominalCps();
    if (quiet > 60) { bound = 0; }
    if (Math.abs(this.speed) > bound) {
        this.speed = this.speed < 0 ? -bound : bound;
    }
    this.update(0);
};

// Track position in seconds, and the position the platter says we should be at.
NS7S.Deck.prototype.trackSeconds = function() {
    return this.posSec + this.sinceSec + (Date.now() - this.rateAt) / 1000 * this.lastRate;
};

NS7S.Deck.prototype.onPosition = function(v) {
    if (this.jumpPending) { NS7S.log(this, "pos report " + (v * engine.getValue(this.group, "duration")).toFixed(4)); }
    this.integrate();
    this.posSec = v * engine.getValue(this.group, "duration");
    this.posAt = Date.now();
    this.sinceSec = 0;
};

// the speed the engine applies right now (x original, signed)
NS7S.Deck.prototype.appliedRate = function() {
    var g = this.group;
    if (engine.getValue(g, "scratch2_enable")) { return this.scratchValue; }
    if (!engine.getValue(g, "play")) { return 0; }
    return this.baseRate() * (engine.getValue(g, "reverse") ? -1 : 1);
};

// close the current constant-speed stretch of the position estimate
NS7S.Deck.prototype.integrate = function() {
    var now = Date.now();
    this.sinceSec += (now - this.rateAt) / 1000 * this.lastRate;
    this.rateAt = now;
    this.lastRate = this.appliedRate();
};

NS7S.Deck.prototype.setScratch = function(v) {
    this.integrate();
    this.scratchValue = v;
    engine.setValue(this.group, "scratch2", v);
    this.integrate();
};

NS7S.Deck.prototype.follow = function() {
    if (this.following) { return; }
    NS7S.log(this, "follow");
    this.following = true;
    this.calm = 0;
    this.parkedAtCue = false;
    this.expected = this.trackSeconds();
    this.setScratch(this.speed * this.baseRate() * (this.reverse ? -1 : 1));
    engine.setValue(this.group, "scratch2_enable", 1);
    this.integrate();
};

NS7S.Deck.prototype.endScratch = function() {
    if (!this.following) { return; }
    NS7S.log(this, "release");
    this.following = false;
    engine.setValue(this.group, "scratch2_enable", 0);
    this.setScratch(0);
};

// motor starts at full power while the audio already plays at tempo; the
// platter is ignored while it catches up (unless a hand slows it)
NS7S.Deck.prototype.startMotorUnderAudio = function() {
    this.braking = false;
    this.spinup = true;
    this.spinupPeak = Math.max(0, this.speed);
    this.spinupSince = Date.now();
    this.motor(NS7S.MOTOR.start);
};

// the deck's tempo as a ratio (1.0 = original speed)
NS7S.Deck.prototype.baseRate = function() {
    return engine.getValue(this.group, "rate_ratio") || 1;
};

NS7S.Deck.prototype.update = function(counts) {
    var g = this.group;
    var playing = engine.getValue(g, "play");
    var dir = this.reverse ? -1 : 1;
    var s = this.speed * dir;

    if (this.preview) { return; }           // platter stands still in a preview

    if (this.motorOn && playing) {
        if (this.stopping && Math.abs(s) < 0.02 && counts === 0) {
            // vinyl stop finished
            this.stopping = false;
            this.endScratch();
            engine.setValue(g, "play", 0);
            return;
        }
        var off = Math.abs(s - 1);
        if (this.spinup) {
            // motor catching up after an instant start: audio already runs at
            // tempo; only a hand slowing the platter takes over
            this.spinupPeak = Math.max(this.spinupPeak, s);
            if (off < NS7S.FOLLOW_ENTER || Date.now() - this.spinupSince > 1500) {
                this.spinup = false;
                this.dev = 0;
            } else if (s < 0 || s < this.spinupPeak - 0.15) {
                this.spinup = false;
                this.follow();
            } else {
                return;
            }
        }
        if (!this.following) {
            // platter at motor speed: normal playback (keylock works).
            // Anything else for 3 ms in a row -> the deck follows the platter.
            this.dev = off > NS7S.FOLLOW_ENTER ? (this.dev || 0) + 1 : 0;
            if (this.dev >= 3 || this.stopping || off > 0.2) { this.follow(); }
        } else if (!this.stopping) {
            // back at motor speed for a while -> hand back to normal playback
            this.calm = off < NS7S.FOLLOW_EXIT ? this.calm + 1 : 0;
            if (this.calm > NS7S.FOLLOW_EXIT_MS) { this.endScratch(); this.dev = 0; return; }
        }
        if (this.following) { this.drive(counts * dir, this.baseRate()); }
        return;
    }

    if (playing) {
        // motor off while playing: nudge like a CDJ jog
        this.endScratch();
        this.jogCounter += counts;
        var t = 0;
        while (this.jogCounter >= NS7S.JOG_COUNTS) { t++; this.jogCounter -= NS7S.JOG_COUNTS; }
        while (this.jogCounter <= -NS7S.JOG_COUNTS) { t--; this.jogCounter += NS7S.JOG_COUNTS; }
        if (t) { engine.setValue(g, "jog", t); this.integrate(); }
        return;
    }

    // stopped: the platter scrubs the track; let go after it has been still.
    // While the motor brakes after a stop, the coasting platter is ignored.
    if (this.braking) {
        if (this.speed === 0 && Date.now() - this.lastTickMs > 60) { this.braking = false; }
        return;
    }
    if (!this.following) {
        // sensor flicker (+1/-1 back and forth) on a resting platter must not
        // scrub: start only once the platter has really moved a few steps
        var now = Date.now();
        if (now - this.scrubAt > NS7S.SCRUB_WINDOW_MS) { this.scrubAcc = 0; }
        if (counts !== 0) { this.scrubAcc += counts; this.scrubAt = now; }
        if (Math.abs(this.scrubAcc) < NS7S.SCRUB_START_COUNTS) { return; }
        this.scrubAcc = 0;
        this.follow();
    }
    this.drive(counts * dir, 1);
    if (this.speed === 0 && Date.now() - this.lastTickMs > 60) { this.endScratch(); }
};

// speed = platter speed x tempo, plus a slow pull towards where the platter
// says the track should be (stops drift over many scratches)
NS7S.Deck.prototype.drive = function(counts, rate) {
    var dir = this.reverse ? -1 : 1;
    var now = Date.now();
    if (this.jumpPending) {
        // a jump is being carried out: wait until Mixxx reports the new
        // position, then count from there; no correction meanwhile
        if (this.posAt - this.jumpAt >= NS7S.JUMP_SETTLE_MS || now - this.jumpAt > NS7S.JUMP_TIMEOUT_MS) {
            this.jumpPending = false;
        }
        this.setScratch(this.speed * rate * dir);
        this.expected = this.trackSeconds();
        return;
    }
    this.expected += counts * rate / this.nominalCps();
    var err = this.expected - this.trackSeconds();
    if (Math.abs(err) > 0.3) {          // seek from elsewhere (mouse, skin): count again
        this.expected = this.trackSeconds();
        err = 0;
    }
    // Moving: the engine applies speed once per audio buffer, so small errors
    // are noise; correct only real drift. Held still: settle onto the spot.
    var held = this.speed === 0;
    var corr = 0;
    if (held) {
        corr = Math.abs(err) < 0.002 ? 0 : err * NS7S.HOLD_GAIN;
    } else if (Math.abs(err) > NS7S.DRIFT_DEADBAND + NS7S.DRIFT_DEADBAND_PER_SPEED * Math.abs(this.speed)) {
        corr = err * NS7S.DRIFT_GAIN;
    }
    corr = Math.max(-0.25, Math.min(0.25, corr));
    this.setScratch(this.speed * rate * dir + corr);
};
