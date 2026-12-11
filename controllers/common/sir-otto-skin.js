// sir-otto-skin.js: what the sir-otto skin needs from a controller script (loaded by every sir-otto mapping).
// Controller testing, vinyl and turntablism: DJ Soul Rebel.
//
// 1. Settings gear: Serato opens its setup from a gear, Mixxx has no control for Preferences. The skin's gear
//    sets [Skin],sirotto_prefs, this logs a line, and the sir-otto launcher (watching Mixxx's log) presses Ctrl+P.
// 2. FX beats: Serato shows one beat value per FX unit (< 2 >) that every time-based effect in the unit
//    follows. Mixxx has no such value: each effect has its own beat setting. The skin keeps the unit's value
//    ([Skin],sirotto_fx<N>_beats = an index into SIROTTO.BEATS, shown by a page stack) and this sets each
//    loaded effect's own beat setting from it. Arrows (and controller knobs) step it here, stopping at the ends.
// 3. Platter (Vertical view): Serato writes the BPM and times over its spinning needle. Mixxx's own platter is an
//    OpenGL window that hides anything written over it, so the skin's needle is a plain rotating image and this
//    turns it ([Skin],sirotto_d<N>_angle = part of a turn, 33 1/3 rpm of track time, so it follows scratches).
//    It also splits the BPM into the big whole number and the small decimal ([Skin],sirotto_d<N>_bpm_int / _dec).
//
// The skin creates its controls after the controllers start, so connecting retries for a minute. With two sir-otto
// controllers plugged in, only the first one to connect does this (so the gear does not press Ctrl+P twice).
//
// Use: SIROTTO.start(id) from the mapping's init (id: any number > 0, unique per mapping), SIROTTO.stop() from
// its shutdown, SIROTTO.stepBeats(unit, steps) for a beats knob.

var SIROTTO = {};
SIROTTO.PREFS_LINE = "sir-otto: open preferences";
SIROTTO.BEATS = [1 / 16, 1 / 8, 1 / 4, 1 / 2, 3 / 4, 1, 2, 4, 8, 16, 32];
SIROTTO.UNITS = [1, 2];
SIROTTO.id = 0;
SIROTTO.active = false;
SIROTTO.timer = 0;
SIROTTO.conns = [];
SIROTTO.DECKS = [1, 2];
SIROTTO.RPM = 100 / 3;
SIROTTO.PLATTER_MS = 20;          // needle redraw: 50 times a second
SIROTTO.platterTimer = 0;
SIROTTO.turn = {};

SIROTTO.start = function(id) {
    SIROTTO.id = id;
    var tries = 0;
    SIROTTO.timer = engine.beginTimer(1000, function() {
        tries++;
        if (SIROTTO.connect() || tries >= 60) {
            engine.stopTimer(SIROTTO.timer);
            SIROTTO.timer = 0;
        }
    });
};

SIROTTO.stop = function() {
    if (SIROTTO.timer) { engine.stopTimer(SIROTTO.timer); SIROTTO.timer = 0; }
    if (SIROTTO.platterTimer) { engine.stopTimer(SIROTTO.platterTimer); SIROTTO.platterTimer = 0; }
    if (SIROTTO.active) {
        SIROTTO.conns.forEach(function(c) { c.disconnect(); });
        SIROTTO.conns = [];
        SIROTTO.active = false;
        engine.setValue("[Skin]", "sirotto_owner", 0);
    }
};

// true when done (connected, or another sir-otto controller already handles it)
SIROTTO.connect = function() {
    var owner;
    try {
        owner = engine.getValue("[Skin]", "sirotto_owner");
    } catch (e) { return false; }
    if (owner === undefined || owner === null || isNaN(owner)) { return false; }
    if (owner && owner !== SIROTTO.id) { return true; }
    var c = SIROTTO.makeConnection("[Skin]", "sirotto_prefs", function(v) {
        if (v > 0) { console.warn(SIROTTO.PREFS_LINE); }
    });
    if (!c) { return false; }                 // the skin's controls are not there yet
    engine.setValue("[Skin]", "sirotto_owner", SIROTTO.id);
    SIROTTO.active = true;
    console.warn("sir-otto: skin connected (gear, FX beats) by controller " + SIROTTO.id);
    SIROTTO.UNITS.forEach(function(u) {
        var k = "sirotto_fx" + u + "_beats";
        SIROTTO.makeConnection("[Skin]", k, function() { SIROTTO.applyBeats(u); });
        SIROTTO.makeConnection("[Skin]", k + "_up", function(v) { if (v > 0) { SIROTTO.stepBeats(u, 1); } });
        SIROTTO.makeConnection("[Skin]", k + "_down", function(v) { if (v > 0) { SIROTTO.stepBeats(u, -1); } });
        [1, 2, 3].forEach(function(e) {
            // a newly loaded effect gets the unit's beats (its parameters are in place a moment later)
            SIROTTO.makeConnection(SIROTTO.slot(u, e), "loaded_effect", function() {
                engine.beginTimer(100, function() { SIROTTO.applySlot(SIROTTO.slot(u, e), SIROTTO.beats(u)); }, true);
            });
        });
        SIROTTO.applyBeats(u);
    });
    SIROTTO.DECKS.forEach(function(n) {
        SIROTTO.makeConnection("[Channel" + n + "]", "visual_bpm", function() { SIROTTO.showBpm(n); });
        SIROTTO.showBpm(n);
    });
    SIROTTO.platterTimer = engine.beginTimer(SIROTTO.PLATTER_MS, SIROTTO.turnPlatters);
    return true;
};

// ---- platter ----
SIROTTO.turnPlatters = function() {
    SIROTTO.DECKS.forEach(function(n) {
        var g = "[Channel" + n + "]", rate = engine.getValue(g, "track_samplerate");
        // track_samples counts both stereo channels
        var secs = rate > 0 ? engine.getValue(g, "playposition") * engine.getValue(g, "track_samples") / 2 / rate : 0;
        var turn = secs * SIROTTO.RPM / 60;
        turn = Math.round((turn - Math.floor(turn)) * 3600) / 3600;      // 0..1, in steps of 0.1 degree
        if (turn === 1) { turn = 0; }
        if (turn !== SIROTTO.turn[n]) {
            SIROTTO.turn[n] = turn;
            engine.setValue("[Skin]", "sirotto_d" + n + "_angle", turn);
        }
    });
};

SIROTTO.showBpm = function(n) {
    var tenths = Math.round(engine.getValue("[Channel" + n + "]", "visual_bpm") * 10);
    if (isNaN(tenths) || tenths < 0) { tenths = 0; }
    engine.setValue("[Skin]", "sirotto_d" + n + "_bpm_int", Math.floor(tenths / 10));
    engine.setValue("[Skin]", "sirotto_d" + n + "_bpm_dec", tenths % 10);
};

SIROTTO.makeConnection = function(group, key, fn) {
    var c;
    try { c = engine.makeConnection(group, key, fn); } catch (e) { c = undefined; }
    if (c) { SIROTTO.conns.push(c); }
    return c;
};

SIROTTO.slot = function(u, e) { return "[EffectRack1_EffectUnit" + u + "_Effect" + e + "]"; };

SIROTTO.index = function(u) {
    var i = Math.round(engine.getValue("[Skin]", "sirotto_fx" + u + "_beats"));
    return Math.max(0, Math.min(SIROTTO.BEATS.length - 1, isNaN(i) ? 6 : i));
};
SIROTTO.beats = function(u) { return SIROTTO.BEATS[SIROTTO.index(u)]; };

SIROTTO.stepBeats = function(u, steps) {
    var i = Math.max(0, Math.min(SIROTTO.BEATS.length - 1, SIROTTO.index(u) + steps));
    engine.setValue("[Skin]", "sirotto_fx" + u + "_beats", i);   // the connection applies it
};

SIROTTO.applyBeats = function(u) {
    var b = SIROTTO.beats(u);
    [1, 2, 3].forEach(function(e) { SIROTTO.applySlot(SIROTTO.slot(u, e), b); });
};

SIROTTO.clamp = function(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); };

// Which built-in effect is loaded, from its number of knob / button parameters (Mixxx 2.5.6), and where its
// beat setting is. Two pairs share a count: Phaser / Tremolo (5 knobs, 2 buttons) and Autopan / Balance /
// Filter / Graphic EQ / Moog filter (3 knobs): told apart by their first knobs' ranges (value = min + p x span).
SIROTTO.isLinear = function(g, n, min, span) {
    var p = engine.getParameter(g, "parameter" + n), v = engine.getValue(g, "parameter" + n);
    return p > 0 && Math.abs(v - (min + p * span)) < 1e-4;
};
SIROTTO.beatSetting = function(g) {
    if (!engine.getValue(g, "loaded")) { return null; }
    var k = engine.getValue(g, "num_parameters"), b = engine.getValue(g, "num_button_parameters");
    if (k === 4 && b === 2) { return {name: "echo", n: 1, v: function(x) { return SIROTTO.clamp(x, 1 / 32, 2); }}; }
    if (k === 1 && b === 2) { return {name: "glitch", n: 1, v: function(x) { return SIROTTO.clamp(x, 1 / 32, 2); }}; }
    if (k === 5 && b === 1) { return {name: "flanger", n: 1, v: function(x) { return SIROTTO.clamp(x, 1 / 4, 32); }}; }
    if (k === 5 && b === 2) {
        if (SIROTTO.isLinear(g, 1, 0, 4)) { return {name: "phaser", n: 1, v: function(x) { return SIROTTO.clamp(x, 1 / 16, 4); }}; }
        return {name: "tremolo", n: 2, v: function(x) { return SIROTTO.clamp(1 / x, 1 / 4, 8); }};   // a rate: 1 / beats
    }
    if (k === 3 && b === 0 && SIROTTO.isLinear(g, 1, 0, 4) && SIROTTO.isLinear(g, 2, 0.25, 0.25)) {
        return {name: "autopan", n: 1, v: function(x) { return SIROTTO.clamp(x, 1 / 16, 4); }};
    }
    return null;                              // not time-based: reverb, filter, bitcrusher ...
};

SIROTTO.applySlot = function(g, beats) {
    var s = SIROTTO.beatSetting(g);
    if (s) { engine.setValue(g, "parameter" + s.n, s.v(beats)); }
};
