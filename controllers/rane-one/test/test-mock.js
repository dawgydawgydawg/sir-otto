// Mock Mixxx engine + simulated Rane ONE platter, close to how Mixxx 2.5 behaves:
//   - speed is taken once per audio buffer (23 ms) and ramped across it
//   - playposition is reported 15x a second only
//   - seeks (cue_goto, cue_gotoandstop, playposition) happen at the next buffer
// Run (from controllers/rane-one): node test/test-mock.js mapping/Rane-ONE-Serato-style.js
"use strict";
const fs = require("fs");
const vals = {}, sent = [], listeners = {}, oneShots = [];
let timers = [];
const G = "[Channel2]", A = "[Channel1]";
const SR = 44100, DUR = 300, CUE = 42.0, BUFFER_MS = 23, POS_MS = 1000 / 15;
let now = 1e6; Date.now = () => now;

const HOT1 = 80.0, PHASE_SHIFT = 0.137;   // quantize phase seek lands off by this
let previewHot = false;
let pos = 60, pendingSeek = null, pendingStd = false, engRate = 0, prevRate = 0, bufT = 0, posT = 0;
const getV = (g, k) => vals[g + k] ?? 0;
function setRaw(g, k, v) {
  const old = vals[g + k]; vals[g + k] = v;
  if (old !== v) (listeners[g + k] || []).slice().forEach(cb => cb(v));
}
global.engine = {
  getValue: getV,
  setValue: (g, k, v) => {
    // like Mixxx: cue_goto / hot cues use a standard seek (phase-shifted while
    // playing with quantize on); cue_gotoandstop and preview release are exact
    if (g === G && k === "cue_goto" && v) { pendingSeek = CUE; pendingStd = true; return; }
    if (g === G && k === "cue_gotoandstop" && v) { setRaw(G, "play", 0); pendingSeek = CUE; pendingStd = false; return; }
    if (g === G && k === "hotcue_1_activate") {
      if (v) {
        if (getV(G, "play") && !previewHot) { pendingSeek = HOT1; pendingStd = true; }
        else { previewHot = true; pendingSeek = HOT1; pendingStd = true; setRaw(G, "play", 1); }
      } else if (previewHot) { previewHot = false; setRaw(G, "play", 0); pendingSeek = HOT1; pendingStd = false; }
      return;
    }
    if (g === G && k === "cue_set" && v) { vals[G + "cue_point"] = Math.round(pos * SR) * 2; return; }
    if (g === G && k === "playposition") { pendingSeek = v * DUR; return; }
    setRaw(g, k, v);
  },
  setParameter: (g, k, v) => { vals[g + k + "#p"] = v; },
  getParameter: (g, k) => vals[g + k + "#p"] ?? 0,
  makeConnection: (g, k, cb) => { (listeners[g + k] = listeners[g + k] || []).push(cb); return {trigger() { cb(getV(g, k)); }, disconnect() { const l = listeners[g + k]; l.splice(l.indexOf(cb), 1); }}; },
  beginTimer: (ms, f, once) => { if (once) { oneShots.push({at: now + ms, f}); return 1000 + oneShots.length; } timers.push(f); return timers.length; },
  stopTimer: id => { if (id > 1000) oneShots[id - 1001].f = null; else if (timers[id - 1]) timers[id - 1] = () => {}; },
  softTakeover() {},
};
global.midi = {sendShortMsg: (a, b, c) => sent.push([a, b, c]), sendSysexMsg: () => {}};
global.script = {toggleControl: (g, k) => setRaw(g, k, getV(g, k) ? 0 : 1)};
global.console = console;
// the skin helper every sir-otto mapping loads first (as Mixxx does: same engine, listed first in the XML)
vals["[Skin]sirotto_fx1_beats"] = 6; vals["[Skin]sirotto_fx2_beats"] = 6;   // the skin's default: 2 beats
eval(fs.readFileSync(require("path").join(__dirname, "../../common/sir-otto-skin.js"), "utf8") + ";global.SIROTTO=SIROTTO;");
eval(fs.readFileSync(process.argv[2], "utf8") + ";global.RONE=RONE;");

for (const g of [A, G]) { vals[g + "duration"] = DUR; vals[g + "rate_ratio"] = 1; vals[g + "track_samplerate"] = SR; }
vals[G + "cue_point"] = CUE * SR * 2;
vals[G + "quantize"] = 1;
RONE.init();
const d = RONE.decks[1];
const CPS = 2822400 / 1411.2;
let enc = 0, encFrac = 0, tick = 0;

// advance 1 ms; the platter turns at `ratio` x motor speed
function ms(ratio) {
  now += 1; tick++;
  encFrac += ratio * CPS / 1000; const c = Math.trunc(encFrac); encFrac -= c;
  if (c !== 0) {
    const lastEdgeFrac = 1 - (encFrac / (ratio * CPS / 1000));
    const edge = ((tick - 1 + Math.min(1, Math.max(0, lastEdgeFrac))) * 2822.4) % 16384;
    enc = ((enc + c) % 128 + 128) % 128; RONE.platterEncoder(1, 6, enc, 0xB1, G);
    const k = Math.round(edge) % 16384; RONE.platterTiming(1, k & 127, k >> 7, 0xE1, G);
  }
  if (tick % 20 === 0) timers.forEach(f => f());
  for (const o of oneShots) if (o.f && now >= o.at) { const f = o.f; o.f = null; f(); }
  // audio engine: new buffer every 23 ms
  if (now - bufT >= BUFFER_MS) {
    bufT = now;
    if (pendingSeek !== null) {
      pos = pendingSeek + (pendingStd && getV(G, "quantize") && getV(G, "play") ? PHASE_SHIFT : 0);
      pendingSeek = null;
    }
    prevRate = engRate;
    engRate = getV(G, "scratch2_enable") ? getV(G, "scratch2") : (getV(G, "play") ? getV(G, "rate_ratio") * (getV(G, "reverse") ? -1 : 1) : 0);
  }
  const f = Math.min(1, (now - bufT) / BUFFER_MS);
  pos += (prevRate + (engRate - prevRate) * f) / 1000;
  if (now - posT >= POS_MS) { posT = now; setRaw(G, "playposition", pos / DUR); }
}
const run = (n, r) => { for (let i = 0; i < n; i++) ms(typeof r === "function" ? r(i) : r); };
const press = (fn, note, down, st) => RONE[fn](1, note, down ? 0x7f : 0, (down ? 0x90 : 0x80) + (st || 1), G);
const cueMs = () => ((pos - CUE) * 1000).toFixed(2);
const cuePointMs = () => ((getV(G, "cue_point") / SR / 2 - CUE) * 1000).toFixed(2);
const motorMsgs = () => sent.filter(m => m[0] === 0xB1 && (m[1] === 0x43 || m[1] === 0x44)).map(m => m[1].toString(16));
let fails = 0;
const check = (ok, what) => { console.log((ok ? "PASS " : "FAIL ") + what); if (!ok) fails++; };

// 1. Play: motor start (0x43), the track follows the platter as it spins up
sent.length = 0;
press("playButton", 0x00, true); press("playButton", 0x00, false);
check(motorMsgs().join() === "43", "Play sends motor start CC 0x43 on the deck's channel");
run(150, i => Math.min(1, i / 100));            // the ONE spins the platter up in ~0.1 s
run(2000, 1);
check(getV(G, "play") === 1 && !d.following, "after spin-up the deck plays normally (not following)");
const p0 = pos; run(1000, 1);
check(Math.abs(pos - p0 - 1) < 0.01, "steady play at 1.0x: " + (pos - p0).toFixed(4) + " s per s");

// 2. motor self-calibration: this motor runs 0.7 % slow
const slow = 0.993; run(9000, slow);
const p1 = pos; run(1000, slow);
check(Math.abs(pos - p1 - 1) < 0.003, "slow motor calibrated out: " + (pos - p1).toFixed(4) + " s per s, ticks/count " + RONE.TICKS_PER_COUNT[1].toFixed(1));

// 3. hold the platter, tap hot cue 1 (pad 1 = 0x14 in hot cue mode): lands exactly, stays parked
vals[G + "hotcue_1_status"] = 1;
run(60, i => Math.max(0, 1 - i / 40)); run(200, 0);
press("pad", 0x14, true, 5); run(10, 0); press("pad", 0x14, false, 5); run(300, 0);
check(Math.abs(pos - HOT1) < 0.002, "held platter + hot cue 1: " + ((pos - HOT1) * 1000).toFixed(2) + " ms from the cue");

// 4. vinyl stop: Play again -> motor stop (0x44); deck stops when the platter does
run(300, i => Math.min(1, i / 100)); run(500, 1);
sent.length = 0;
press("playButton", 0x00, true); press("playButton", 0x00, false);
check(motorMsgs().join() === "44", "Play while playing sends motor stop CC 0x44");
run(1200, i => Math.max(0, 1 - i / 1000)); run(200, 0);
check(getV(G, "play") === 0, "deck stops once the platter has braked");

// 5. SHIFT + pad 1 (the ONE sends 0x1C) clears hot cue 1
press("pad", 0x1C, true, 5);
check(getV(G, "hotcue_1_clear") === 1, "SHIFT + pad 1 clears hot cue 1");

// 6. pad lights: hot cue colours as 0bRRGGBB
check(RONE.padColor(0xC02626) === 48 && RONE.padColor(0xF8821A) === 56 && RONE.padColor(0xFAC313) === 60,
  "Serato red / orange / yellow -> the ONE's colour codes 48 / 56 / 60");

// 7. instant doubles: scroll knob pushed twice quickly on deck 1
vals["[Library]focused_widget"] = 3;
RONE.scrollPush(0, 0x07, 0x7f, 0x90, A); now += 100; RONE.scrollPush(0, 0x07, 0x7f, 0x90, A);
check(getV(A, "CloneFromDeck") === 2, "SCROLL/LOAD pushed twice: deck 1 clones deck 2");

// 8. stop time knob goes back to the ONE on CC 0x48
sent.length = 0; RONE.stopTime(1, 0x48, 77, 0xB1, G);
check(sent.some(m => m[0] === 0xB1 && m[1] === 0x48 && m[2] === 77), "STOP TIME echoed to the ONE (CC 0x48)");

// 9. mixer: Mixxx mixes, the ONE only reports positions
const X = "[Master]", MP = "[Mixer Profile]", P = (g, k) => vals[g + k + "#p"];
RONE.crossfader(15, 0x04, 127); const xR = getV(X, "crossfader");
RONE.crossfader(15, 0x04, 125); const xLag = getV(X, "crossfader");
RONE.crossfader(15, 0x04, 1); const xL = getV(X, "crossfader");
check(xR === 1 && xLag === 1 && xL === -1, "crossfader: ends (with 2 steps of cut lag) = full left / right");
RONE.xfaderContourKnob(15, 0x1E, 127);
check(getV(MP, "xFaderMode") === 0 && getV(MP, "xFaderCurve") > 900, "crossfader contour right = scratch cut");
RONE.xfaderContourKnob(15, 0x1E, 0);
check(getV(MP, "xFaderMode") === 1 && getV(MP, "xFaderCurve") === 1, "crossfader contour left = smooth blend");
RONE.xfaderReverseSwitch(15, 0x4A, 127);
check(getV(MP, "xFaderReverse") === 1, "crossfader reverse (hamster) switch");
RONE.channelFader(0, 0x1C, 127, 0xB0, A); const fUp = P(A, "volume");
RONE.faderReverseSwitch(15, 0x48, 127); const fRev = P(A, "volume");
RONE.faderReverseSwitch(15, 0x48, 0); RONE.faderContourKnob(15, 0x1D, 127); RONE.channelFader(0, 0x1C, 20, 0xB0, A);
check(fUp === 1 && fRev === 0 && P(A, "volume") > 0.9, "channel fader: up = full, reverse switch flips it, sharp contour opens early");
RONE.eqLow(0, 0x19, 0, 0xB0, A); RONE.eqHigh(0, 0x17, 64, 0xB0, A); RONE.filter(0, 0x1A, 64, 0xB0, A);
check(P("[EqualizerRack1_[Channel1]_Effect1]", "parameter1") === 0 && P("[EqualizerRack1_[Channel1]_Effect1]", "parameter3") === 0.5
  && P("[QuickEffectRack1_[Channel1]]", "super1") === 0.5, "EQ low kill, high and filter centred");
check(getV(X, "headMix") === -1, "Rane style: headphone cue output carries only cued channels (CUE MIX knob blends in the main)");
// the ONE sends both buttons' states, twice, on each press
const cuePress = (on1, on2) => { for (let k = 0; k < 2; k++) {
  RONE.pflButton(0, 0x1B, on1 ? 0x7f : 0, on1 ? 0x90 : 0x80, A); RONE.pflButton(1, 0x1B, on2 ? 0x7f : 0, on2 ? 0x91 : 0x81, G); } };
cuePress(true, false);
check(getV(X, "headMix") === -1 && getV(A, "pfl") === 1 && getV(G, "pfl") === 0, "CUE 1 press (state sent twice): Mixxx cues channel 1 only");
cuePress(false, false);
check(getV(A, "pfl") === 0, "CUE 1 pressed again: cue off");
sent.length = 0; RONE.decks[1].refreshLeds();
check(sent.filter(m => m[0] === 0x95 && m[1] >= 0x14 && m[1] <= 0x1B).length >= 8, "lights re-sent for deck 2's pads");

// 10. FX, against a model of the ONE (as found on the hardware): it holds six
// states; a note from the computer sets one and, while a paddle is engaged, is
// answered; a press turns that button on and the others off (the only lit one:
// off) and is sent only while a paddle is engaged; paddle moves send all six
// (paddle to the middle: all off)
const wait = n => { now += n; for (const o of oneShots) if (o.f && now >= o.at) { const f = o.f; o.f = null; f(); } };
const FXS = n => getV("[EffectRack1_EffectUnit" + (n < 3 ? 1 : 2) + "_Effect" + (n % 3 + 1) + "]", "enabled");
const one = {st: [0, 0, 0, 0, 0, 0], paddle: false, seen: 0};
const toHost = (n, on) => RONE.fxArm(n < 3 ? 8 : 9, n, on ? 127 : 0, (on ? 0x90 : 0x80) + (n < 3 ? 8 : 9), "[Master]");
const oneHears = () => {   // notes the script sent since last time
  for (; one.seen < sent.length; one.seen++) {
    const [st, n, v] = sent[one.seen];
    if ((st === 0x98 || st === 0x99) && n < 6) { one.st[n] = v ? 1 : 0; if (one.paddle) toHost(n, v); }
  }
};
const step = ms => { for (let t = 0; t < ms; t++) { wait(1); oneHears(); } };
const fxPress = (n, held) => {   // held: buttons already held down (lights several)
  const sole = one.st[n] && one.st.filter(x => x).length === 1 && !held;
  const next = one.st.map((x, k) => sole ? 0 : (k === n || (held || []).includes(k) ? 1 : 0));
  const changed = [];
  next.forEach((x, k) => { if (x !== one.st[k]) changed.push(k); });
  one.st = next;
  if (one.paddle) changed.forEach(k => toHost(k, one.st[k]));
  step(60);
};
const paddleMove = on => {
  if (on) { one.paddle = true; one.st.forEach((x, k) => toHost(k, x)); RONE.fxPaddle(8, 0x10, 127, 0x98, A); }
  else { one.paddle = false; RONE.fxPaddle(8, 0x10, 0, 0x88, A); one.st.forEach((x, k) => toHost(k, 0)); }
  step(60);
};
const lit = () => one.st.map((x, k) => x ? "FX" + (k + 1) : "").filter(x => x).join(" ") || "none";
const fxOn = () => [0, 1, 2, 3, 4, 5].filter(n => FXS(n)).map(n => "FX" + (n + 1)).join(" ") || "none";
one.seen = sent.length; RONE.fxHw = null; RONE.fxLeds(); step(5);
one.st.forEach((x, k) => toHost(k, 0)); step(60);           // start-up report
fxPress(0); fxPress(2, [0]);                                // paddle in the middle: hold FX1, press FX3
check(lit() === "FX1 FX3" && fxOn() === "none", "middle: hold FX1 + press FX3 lights both, nothing on yet");
paddleMove(true);
check(fxOn() === "FX1 FX3" && getV("[EffectRack1_EffectUnit1]", "group_[Channel1]_enable") === 1,
  "flip the paddle: FX1 and FX3 come in together on deck 1 (on: " + fxOn() + ")");
fxPress(0);
check(fxOn() === "FX3" && lit() === "FX3", "paddle up, press FX1: only FX1 off, its light off (on: " + fxOn() + ", lit: " + lit() + ")");
fxPress(1);
check(fxOn() === "FX2 FX3" && lit() === "FX2 FX3", "paddle up, press FX2: on, lit, FX3 stays (lit: " + lit() + ")");
fxPress(1);
check(fxOn() === "FX3" && lit() === "FX3", "press FX2 again: off (lit: " + lit() + ")");
fxPress(2);
check(fxOn() === "none" && lit() === "none", "press FX3, the only one on: off (lit: " + lit() + ")");
fxPress(0); fxPress(1);
paddleMove(false);
check(fxOn() === "FX1 FX2" && lit() === "FX1 FX2" && getV("[EffectRack1_EffectUnit1]", "group_[Channel1]_enable") === 0,
  "paddle to the middle: unit off the deck, FX1 + FX2 stay ready and lit (lit: " + lit() + ")");
paddleMove(true);
check(fxOn() === "FX1 FX2", "flip again untouched: same two come in");
paddleMove(false);
fxPress(2);                                                 // middle: a single press lights only FX3
paddleMove(true);
check(fxOn() === "FX3" && lit() === "FX3", "middle: single press FX3, flip: what is lit is what is on (on: " + fxOn() + ")");
const before = sent.length; step(200);
check(sent.length === before, "no message loop with the ONE's answers");
paddleMove(false);

// 11. NEEDLE strip (deck 1): 14-bit position, CC 0x2B then 0x4B, no touch/release message
vals[A + "track_loaded"] = 1;
const seeks = [], realSet = engine.setValue;
engine.setValue = (g, k, v) => { if (g === A && k === "playposition") seeks.push(v); realSet(g, k, v); };
const strip = p => { RONE.needleCoarse(0, 0x2B, p >> 7, 0xB0, A); RONE.needleFine(0, 0x4B, p & 127, 0xB0, A); };
wait(500);
// a tap in the middle, as recorded: wobbles, one spike to 9765
[8331, 8281, 8336, 9765, 8625, 8536, 8482, 8524].forEach(p => { strip(p); wait(2); });
wait(100);
const last = seeks[seeks.length - 1];
check(seeks.length >= 1 && seeks.length <= 2 && Math.abs(last - 8500 / 16383) < 0.01 && seeks.every(v => v < 9000 / 16383),
  "tap in the middle: lands at ~52 %, the spike never wins (" + seeks.map(v => (v * 100).toFixed(1) + "%").join(" ") + ")");
// a slide, left end to right end in 2.66 s, ~470 messages a second
seeks.length = 0; wait(300);
for (let i = 0; i <= 1250; i++) { strip(Math.round(16383 * i / 1250)); wait(i % 2 ? 2 : 3); }
wait(100);
check(seeks.length > 80 && seeks.length < 120, "slide (3.1 s): follows the finger at ~33 jumps a second, not 470 (" + seeks.length + " jumps)");
check(seeks[seeks.length - 1] >= 0.99 && seeks[seeks.length - 1] < 1, "slide to the right end: just before the end, not past it");
// while playing, with the lock on: ignored unless SHIFT
seeks.length = 0; wait(300); RONE.needleWhilePlaying = false; vals[A + "play"] = 1;
strip(4000); wait(100);
check(seeks.length === 0, "lock on, deck playing: a touch is ignored");
RONE.shift = true; wait(300); strip(4000); wait(100); RONE.shift = false;
check(seeks.length === 1, "lock on, deck playing, SHIFT held: it jumps");
RONE.needleWhilePlaying = true; wait(300); strip(2000); wait(100);
check(seeks.length === 2, "lock off (default): a touch jumps a playing deck");
vals[A + "play"] = 0; engine.setValue = realSet;

// 12. the skin's settings gear: one log line per click, for the launcher
const warned = [], realWarn = console.warn;
console.warn = m => { warned.push(String(m)); };
setRaw("[Skin]", "sirotto_prefs", 1); setRaw("[Skin]", "sirotto_prefs", 0);
console.warn = realWarn;
check(warned.filter(m => m === SIROTTO.PREFS_LINE).length === 1, "settings gear: one 'open preferences' line per click");
check((listeners["[Skin]sirotto_prefs"] || []).length === 1, "settings gear: connected once, the retry timer stopped");

// 13. FX beats: one value per unit (the skin's < 2 >), each time-based effect follows it
const S1 = "[EffectRack1_EffectUnit1_Effect1]", S2 = "[EffectRack1_EffectUnit1_Effect2]", S3 = "[EffectRack1_EffectUnit1_Effect3]";
const fx = (g, k, b, p1v, p1p, p2v, p2p) => { Object.assign(vals, {[g + "loaded"]: 1, [g + "num_parameters"]: k,
  [g + "num_button_parameters"]: b, [g + "parameter1"]: p1v, [g + "parameter1#p"]: p1p, [g + "parameter2"]: p2v, [g + "parameter2#p"]: p2p}); };
fx(S1, 4, 2, 0.5, 0.25, 0.7, 0.7);         // echo: delay 0.5 beats
fx(S2, 5, 2, 0.6, 0.6, 1, 0.4);            // tremolo: depth 0.6 (0..1), rate 1
fx(S3, 5, 2, 1, 0.25, 0.5, 0.5);           // phaser: period 1 beat (0..4)
setRaw(S1, "loaded_effect", 3); wait(150);
check(getV(S1, "parameter1") === 2, "FX beats: a newly loaded echo gets the unit's 2 beats");
const bt = () => SIROTTO.BEATS[getV("[Skin]", "sirotto_fx1_beats")];
setRaw("[Skin]", "sirotto_fx1_beats_up", 1); setRaw("[Skin]", "sirotto_fx1_beats_up", 0);
check(bt() === 4 && getV(S1, "parameter1") === 2 && getV(S2, "parameter2") === 0.25 && getV(S3, "parameter1") === 4,
  "FX beats > : 4 beats; echo 2 (its longest), tremolo rate 1/4, phaser 4 (" + [getV(S1, "parameter1"), getV(S2, "parameter2"), getV(S3, "parameter1")] + ")");
check(getV(S2, "parameter1") === 0.6, "FX beats: tremolo's depth untouched");
for (let i = 0; i < 3; i++) RONE.fxBeats(15, 0x03, 0x3F, 0xBF, "[Master]");      // FX BEATS knob: 3 ticks left = 3 steps
check(bt() === 3 / 4 && getV(S1, "parameter1") === 0.75 && getV("[Skin]", "sirotto_fx2_beats") === 3,
  "FX BEATS knob: 3 steps left on both units (unit 1: " + bt() + ", unit 2 index " + getV("[Skin]", "sirotto_fx2_beats") + ")");
for (let i = 0; i < 20; i++) { setRaw("[Skin]", "sirotto_fx1_beats_up", 1); setRaw("[Skin]", "sirotto_fx1_beats_up", 0); }
check(bt() === 32, "FX beats > at the top: stops at 32, no wrap to 1/16");
vals[S1 + "loaded"] = 0;

// 14. NEEDLE strip lights follow the track position (CC 0x6E = lights lit from the left)
const nl = () => sent.filter(m => m[0] === 0xB0 && m[1] === 0x6E).map(m => m[2]);
setRaw("[Channel1]", "playposition", 0); setRaw("[Channel1]", "track_loaded", 0);
sent.length = 0;
setRaw("[Channel1]", "track_loaded", 1);
[0, 0.05, 0.1, 0.13, 0.5, 0.874, 0.876, 0.99, 1].forEach(p => setRaw("[Channel1]", "playposition", p));
check(JSON.stringify(nl()) === "[1,2,5,7,8]", "NEEDLE lights: 1 at the start, 8 at the end, sent only on change (" + nl() + ")");
sent.length = 0; setRaw("[Channel1]", "track_loaded", 0);
check(JSON.stringify(nl()) === "[0]", "NEEDLE lights: 0 when the track is ejected (" + nl() + ")");

// 15. Platter for the skin: needle angle from the track position (33 1/3 rpm), BPM split into whole + decimal
Object.assign(vals, {"[Channel1]track_samplerate": 44100, "[Channel1]track_samples": 44100 * 2 * 180});   // a 3-minute track
const ang = () => getV("[Skin]", "sirotto_d1_angle");
check(SIROTTO.platterTimer > 0, "platter: the needle timer runs once the skin is connected");
setRaw("[Channel1]", "playposition", 0.45 / 180); SIROTTO.turnPlatters();          // 0.45 s = a quarter turn
check(Math.abs(ang() - 0.25) < 0.001, "platter: 0.45 s into the track = a quarter turn (" + ang() + ")");
setRaw("[Channel1]", "playposition", 1.8 / 180); SIROTTO.turnPlatters();           // exactly one turn
check(ang() === 0, "platter: one full turn is back at the top (" + ang() + ")");
setRaw("[Channel1]", "playposition", -0.45 / 180); SIROTTO.turnPlatters();         // before the start (lead-in)
check(Math.abs(ang() - 0.75) < 0.001, "platter: before the track start turns backwards (" + ang() + ")");
setRaw("[Channel1]", "visual_bpm", 66.96);
check(getV("[Skin]", "sirotto_d1_bpm_int") === 67 && getV("[Skin]", "sirotto_d1_bpm_dec") === 0, "BPM 66.96 shows 67 .0");
setRaw("[Channel1]", "visual_bpm", 127.94);
check(getV("[Skin]", "sirotto_d1_bpm_int") === 127 && getV("[Skin]", "sirotto_d1_bpm_dec") === 9, "BPM 127.94 shows 127 .9");

RONE.shutdown();
console.log(fails ? fails + " FAILED" : "all passed");
process.exit(fails ? 1 : 0);
