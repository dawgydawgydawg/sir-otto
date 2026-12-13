// Mock Mixxx engine + simulated NS7 platter, close to how Mixxx 2.5 behaves:
//   - speed is taken once per audio buffer (23 ms) and ramped across it
//   - playposition is reported 15x a second only
//   - seeks (cue_goto, cue_gotoandstop, playposition) happen at the next buffer
// Run (from controllers/numark-ns7): node test/test-mock.js mapping/Numark-NS7-Serato-style.js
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
eval(fs.readFileSync(process.argv[2], "utf8") + ";global.NS7S=NS7S;");

for (const g of [A, G]) { vals[g + "duration"] = DUR; vals[g + "rate_ratio"] = 1; vals[g + "track_samplerate"] = SR; }
vals[G + "cue_point"] = CUE * SR * 2;
vals[G + "quantize"] = 1;
NS7S.init();
const d = NS7S.decks[1];
const CPS = 2822400 / 1384.5;
let enc = 0, encFrac = 0, tick = 0;

// advance 1 ms; the platter turns at `ratio` x motor speed
function ms(ratio) {
  now += 1; tick++;
  encFrac += ratio * CPS / 1000; const c = Math.trunc(encFrac); encFrac -= c;
  if (c !== 0) {
    const lastEdgeFrac = 1 - (encFrac / (ratio * CPS / 1000));
    const edge = ((tick - 1 + Math.min(1, Math.max(0, lastEdgeFrac))) * 2822.4) % 16384;
    enc = ((enc + c) % 128 + 128) % 128; NS7S.platterEncoder(0, 2, enc, 0xB0, G);
    const k = Math.round(edge) % 16384; NS7S.platterTiming(0, k & 127, k >> 7, 0xE2, G);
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
const motorMsgs = () => sent.filter(m => m[1] >= 0x4B && m[1] <= 0x52).map(m => m[1].toString(16));
const press = (fn, note, down) => NS7S[fn](0, note, down ? 0x7f : 0, down ? 0x90 : 0x80, G);
const cueMs = () => ((pos - CUE) * 1000).toFixed(2);
const cuePointMs = () => ((getV(G, "cue_point") / SR / 2 - CUE) * 1000).toFixed(2);
let fails = 0;
function check(name, ok, detail) { console.log((ok ? "PASS " : "FAIL ") + name + "  " + detail); if (!ok) fails++; }

// 1. vinyl start, steady play
press("play", 0x32, true); press("play", 0x32, false);
run(300, i => Math.min(1, i / 100)); run(2000, 1);
check("steady play", !d.following && Math.abs(d.speed - 1) < 0.003, `following=${d.following} speed=${d.speed.toFixed(4)}`);

// 2. 12 o'clock test: 0.5 s play, backspin the same angle, hold
let mark = pos; run(500, 1); run(200, -2.5); run(400, 0);
check("backspin back to the mark", Math.abs(pos - mark) < 0.012, `error ${((pos - mark) * 1000).toFixed(1)} ms`);

// 3. 20 fast scratches, hold
mark = pos; for (let r = 0; r < 20; r++) { run(60, 4); run(60, -4); } run(500, 0);
check("20 fast scratches", Math.abs(pos - mark) < 0.012, `drift ${((pos - mark) * 1000).toFixed(1)} ms`);

// 4. let go
run(300, i => Math.min(1, i / 100)); run(600, 1);
check("let go, back to normal play", !d.following && getV(G, "play") === 1, `following=${d.following}`);

// 5. motor on, hand holds the platter, tap Cue 3x: jumps to the cue, stays parked
run(300, 0);
const parked = [];
for (let r = 0; r < 3; r++) { press("cue", 0x31, true); run(60, 0); press("cue", 0x31, false); run(400, 0); parked.push(cueMs()); }
check("hold platter + tap Cue x3", parked.every(x => Math.abs(x) < 2) && getV(G, "play") === 1 && cuePointMs() === "0.00",
  `offset from cue ${parked.join(" / ")} ms, play=${getV(G, "play")}, cue point moved ${cuePointMs()} ms`);

// 6. let go of the platter: plays from the cue point
let p0 = pos; run(200, i => Math.min(1, i / 50)); run(1000, 1);
check("let go: plays from the cue", Math.abs((pos - p0) - 1.175) < 0.03 && !d.following, `+${(pos - p0).toFixed(3)} s (expect 1.175)`);

// 6b. hand holds the platter (deck playing), tap hot cue 1 three times: lands exactly, stays parked
run(300, 0); const hp = [];
for (let r = 0; r < 3; r++) { NS7S.hotcue(0, 0x34, 0x7f, 0x90, G); run(60, 0); NS7S.hotcue(0, 0x34, 0, 0x80, G); run(300, 0); hp.push(((pos - HOT1) * 1000).toFixed(2)); }
check("hold platter + tap hot cue x3", hp.every(x => Math.abs(x) < 2) && getV(G, "play") === 1 && getV(G, "quantize") === 1,
  `offset from hot cue ${hp.join(" / ")} ms, play=${getV(G, "play")}, quantize restored=${getV(G, "quantize")}`);
// 6c. dragging the platter slowly forward, tap hot cue: lands exactly, drag continues from there
NS7S.hotcue(0, 0x34, 0x7f, 0x90, G); run(5, 0.2); NS7S.hotcue(0, 0x34, 0, 0x80, G); const dragStart = HOT1; run(300, 0.2); run(300, 0);
check("drag platter + tap hot cue", Math.abs((pos - dragStart) - 0.061) < 0.006, `moved ${((pos - dragStart) * 1000).toFixed(1)} ms from the hot cue by 305 ms of drag at 0.2x (expect ~61)`);
// 6d. deck playing freely: hot cue keeps Mixxx's beat-locked (quantized) jump
run(200, i => Math.min(1, i / 50)); run(1000, 1);
NS7S.hotcue(0, 0x34, 0x7f, 0x90, G); run(30, 1); NS7S.hotcue(0, 0x34, 0, 0x80, G); run(40, 1);
const landed = (pos - HOT1) * 1000 - 70;   // 70 ms of play after the jump (minus buffer latency)
run(200, 1);
check("free play + hot cue lands exactly", Math.abs(landed) < 25 && getV(G, "quantize") === 1, `landed ${landed.toFixed(0)} ms from the hot cue (buffer latency only), quantize back on=${getV(G, "quantize")}`);
// back to the cue point, playing
NS7S.cue(0, 0x31, 0x7f, 0x90, G); run(30, 1); NS7S.cue(0, 0x31, 0, 0x80, G); run(200, 0);
press("play", 0x32, true); press("play", 0x32, false); run(300, i => Math.min(1, i / 100)); run(1000, 1);

// 7. playing, platter free, tap Cue: back to the cue point and stop, motor brakes
sent.length = 0; press("cue", 0x31, true); run(80, 1); press("cue", 0x31, false);
run(150, i => Math.max(0, 1 - i / 100)); run(200, 0);
check("playing + tap Cue", getV(G, "play") === 0 && Math.abs(cueMs()) < 0.5 && cuePointMs() === "0.00",
  `play=${getV(G, "play")} offset ${cueMs()} ms, motor [${motorMsgs().join(" ")}], cue point moved ${cuePointMs()} ms`);

// 8. rapid Cue taps (120 ms down / 80 ms up), resting hand jiggles the platter
sent.length = 0; const audio = [];
for (let r = 0; r < 6; r++) {
  press("cue", 0x31, true); run(120, 0); audio.push(Math.round((pos - CUE) * 1000));
  press("cue", 0x31, false); run(40, 0); run(10, r % 2 ? 0.06 : -0.06); run(30, 0);
}
run(100, 0);
check("rapid Cue taps", audio.every(a => a >= 84 && a <= 121) && Math.abs(cueMs()) < 1 && cuePointMs() === "0.00" && motorMsgs().length === 0,
  `played from the cue per 120 ms tap: ${audio.join(", ")} ms, rests ${cueMs()} ms from cue, cue point moved ${cuePointMs()} ms, motor [${motorMsgs().join(" ")}]`);

// 9. hold Cue, tap Play: keeps playing, motor starts under it
sent.length = 0; press("cue", 0x31, true); run(150, 0); press("play", 0x32, true); press("play", 0x32, false);
p0 = pos; press("cue", 0x31, false); run(150, i => Math.min(1, i / 150)); run(400, 1);
check("hold Cue + Play latches", getV(G, "play") === 1 && Math.abs((pos - p0) - 0.55) < 0.03 && motorMsgs().includes("4b"),
  `play=${getV(G, "play")} audio ${Math.round((pos - p0) * 1000)} ms in 550, motor [${motorMsgs().join(" ")}]`);

// 10. vinyl stop
press("play", 0x32, true); press("play", 0x32, false); run(800, i => Math.max(0, 1 - i / 500));
check("vinyl stop", getV(G, "play") === 0 && !d.following, `play=${getV(G, "play")} following=${d.following}`);

// 11. paused away from the cue point: Cue sets the cue point there
const here = pos; press("cue", 0x31, true); run(50, 0); press("cue", 0x31, false); run(50, 0);
check("paused elsewhere + Cue sets the cue", Math.abs(getV(G, "cue_point") / SR / 2 - here) < 0.001 && getV(G, "play") === 0,
  `cue point now ${(getV(G, "cue_point") / SR / 2).toFixed(3)} s, deck at ${here.toFixed(3)} s`);

// 11b. paused, sensor flickers +1/-1 for 2 s: the track must not move
const still = pos; sent.length = 0;
for (let r = 0; r < 40; r++) { run(25, 0); run(1, 0.5); run(25, 0); run(1, -0.5); }
check("paused + sensor flicker", Math.abs(pos - still) < 0.0002 && !d.following, `moved ${((pos - still) * 1000).toFixed(2)} ms, following=${d.following}`);
// 11c. paused, slow deliberate drag still scrubs
run(400, 0.05); run(200, 0);
check("paused + slow drag scrubs", (pos - still) > 0.012, `moved ${((pos - still) * 1000).toFixed(1)} ms for 400 ms at 0.05x (expect ~20)`);

// 12. instant doubles on deck A
vals[A + "play"] = 0;
NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(200, 0); NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(500, 0);
const cloned = getV(A, "CloneFromDeck"), loaded = getV(A, "LoadSelectedTrack");
vals[A + "CloneFromDeck"] = 0; NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(300, 0);
const early = getV(A, "LoadSelectedTrack"); run(100, 0);
check("instant doubles", cloned === 2 && loaded === 0 && early === 0 && getV(A, "LoadSelectedTrack") === 1,
  `double: clone=${cloned} load=${loaded}; single: loads after 350 ms=${getV(A, "LoadSelectedTrack")}`);

// 12b. instant doubles on a PLAYING deck re-syncs it; a single press does not load over it
vals[A + "play"] = 1; vals[A + "CloneFromDeck"] = 0; vals[A + "LoadSelectedTrack"] = 0;
NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(150, 0); NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(500, 0);
const reclone = getV(A, "CloneFromDeck"); vals[A + "CloneFromDeck"] = 0;
NS7S.loadDeck(0, 0x0C, 0x7f, 0x90, A); run(500, 0);
check("instant doubles on a playing deck", reclone === 2 && getV(A, "LoadSelectedTrack") === 0,
  `double: clone=${reclone}; single on playing deck loads=${getV(A, "LoadSelectedTrack")}`);
vals[A + "play"] = 0;

// 12c. Serato cue colours: a newly set hot cue gets Serato's colour; cues that arrive with a track load keep theirs
vals[G + "hotcue_5_color"] = 0x123456; vals[G + "hotcue_5_status"] = 0; run(2000, 0);
setRaw(G, "hotcue_5_status", 1); run(600, 0);
const newColor = getV(G, "hotcue_5_color");
vals[G + "hotcue_6_color"] = 0x654321; vals[G + "hotcue_6_status"] = 0;
setRaw(G, "duration", DUR + 1); setRaw(G, "hotcue_6_status", 1); run(600, 0);
check("Serato cue colours", newColor === 0x1FAD26 && getV(G, "hotcue_6_color") === 0x654321,
  `new cue 5 -> #${newColor.toString(16)} (want 1fad26), cue 6 loaded with a track keeps #${getV(G, "hotcue_6_color").toString(16)}`);
setRaw(G, "duration", DUR);

// 13. deck whose motor runs 1.7 % slower than the script assumes (DJ Soul Rebel's deck 1):
// it must learn its own motor speed and then play at normal speed, not follow
NS7S.TICKS_PER_COUNT[1] = 1384.5 / 0.983; d.calStart = NS7S.TICKS_PER_COUNT[1]; d.calReset();
press("play", 0x32, true); press("play", 0x32, false);
run(300, i => Math.min(1, i / 100)); run(15000, 1);
const p13 = pos; run(2000, 1);
const tpcErr = (NS7S.TICKS_PER_COUNT[1] / 1384.5 - 1) * 100;
check("slow motor self-calibrates", Math.abs(tpcErr) < 0.3 && !d.following && Math.abs((pos - p13) - 2) < 0.01,
  `ticks/count off by ${tpcErr.toFixed(2)} %, following=${d.following}, 2 s of play moved ${(pos - p13).toFixed(3)} s`);

// 14. instant doubles onto the PLAYING motor deck while the other deck plays: Mixxx's clone switches
// play off and on within a few ms; the motor must keep turning and the track keep its tempo
vals[A + "play"] = 1;
const motorBefore = motorMsgs().length;
NS7S.loadDeck(0, 0x0D, 0x7f, 0x91, G); run(150, 1); NS7S.loadDeck(0, 0x0D, 0x7f, 0x91, G);
setRaw(G, "play", 0); run(6, 1); setRaw(G, "play", 1);
const p14 = pos; run(1500, 1);
check("instant doubles on a playing motor deck: no motor stop/start, no drift",
  motorMsgs().length === motorBefore && !d.following && getV(G, "play") === 1 && Math.abs((pos - p14) - 1.5) < 0.005,
  `motor msgs +${motorMsgs().length - motorBefore}, following=${d.following}, 1.5 s of play moved ${(pos - p14).toFixed(4)} s`);
vals[A + "play"] = 0;

// BLEEP / REVERSE switch: REVERSE latches and sends a release when it returns to the middle
const rv = [];
NS7S.reverse(0, 0x1D, 0x7f, 0x90, G); rv.push(getV(G, "reverse"));     // to REVERSE
NS7S.reverse(0, 0x1D, 0x00, 0x80, G); rv.push(getV(G, "reverse"));     // back to the middle
NS7S.reverse(0, 0x1D, 0x7f, 0x90, G); rv.push(getV(G, "reverse"));     // to REVERSE again
NS7S.reverse(0, 0x1D, 0x00, 0x90, G); rv.push(getV(G, "reverse"));     // middle, sent as note-on with velocity 0
check("REVERSE follows the switch: backwards while there, forwards in the middle", rv.join("") === "1010", `reverse = ${rv.join(" ")} (expect 1 0 1 0)`);

// STRIP SEARCH: a touch jumps, lifting the finger (value 0) leaves the track where it is. Deck paused, platter still.
vals[G + "play"] = 0;
const sp = [];
for (const v of [64, 0, 127, 1, 0]) { NS7S.stripSearch(0, 0x45, v, 0xB0, G); run(200, 0); sp.push(pos / DUR); }
check("strip search: touch jumps, release stays put",
  Math.abs(sp[0] - 0.5) < 0.001 && Math.abs(sp[1] - sp[0]) < 0.001 && Math.abs(sp[2] - 1) < 0.001 && sp[3] < 0.001 && sp[4] < 0.001,
  `positions ${sp.map(x => x.toFixed(3)).join(" ")} (expect 0.500 0.500 1.000 0.000 0.000)`);

// ---- Numark behaviour (12 December 2026). Every command the script gives Mixxx is logged from here on.
const calls = []; const realSet = engine.setValue;
engine.setValue = (g, k, v) => { calls.push(`${g}${k}=${v}`); realSet(g, k, v); };
const did = x => calls.includes(x);
const reset = () => { calls.length = 0; sent.length = 0; };
const lit = (cc, v) => sent.some(m => m[0] === 0xB0 && m[1] === cc && m[2] === v);
const tap = (fn, note) => { fn(0, note, 0x7f, 0x91, G); fn(0, note, 0x00, 0x81, G); };

// 16 SYNC: one tempo match, no lock
vals[G + "sync_enabled"] = 1; reset(); tap(NS7S.sync, 0x30);
check("SYNC: one tempo match, the lock goes off", did(G + "sync_enabled=0") && did(G + "beatsync_tempo=1") && getV(G, "sync_enabled") === 0,
  calls.join(" "));

// 32 / 33 TRACK
vals[G + "play"] = 0; pos = 60; run(200, 0); reset(); tap(NS7S.trackPrev, 0x40); run(200, 0);
const back1 = pos; const loaded1 = did(G + "LoadSelectedTrack=1");
reset(); tap(NS7S.trackPrev, 0x40);
check("TRACK BACK: start of the track first, the previous track on the next press",
  back1 < 0.01 && !loaded1 && did("[Library]MoveUp=1") && did(G + "LoadSelectedTrack=1"), `went to ${back1.toFixed(2)} s; then ${calls.join(" ")}`);
reset(); tap(NS7S.trackNext, 0x41);
const fwdLoaded = did("[Library]MoveDown=1") && did(G + "LoadSelectedTrack=1");
vals[G + "play"] = 1; reset(); tap(NS7S.trackNext, 0x41); const fwdWhilePlaying = did(G + "LoadSelectedTrack=1"); vals[G + "play"] = 0;
check("TRACK FORWARD: loads the next track, never over a playing one", fwdLoaded && !fwdWhilePlaying, `stopped: ${fwdLoaded}, playing: ${fwdWhilePlaying}`);

// 24 SELECT: steps through the saved loops (hot cues 9-16 of the loop kind)
d.loopAuto = false; d.loopSel = 0;
const cue = (n, type, from, to) => { vals[G + `hotcue_${n}_type`] = type; vals[G + `hotcue_${n}_position`] = from; vals[G + `hotcue_${n}_endposition`] = to; };
for (let n = 9; n <= 16; n++) cue(n, 0, -1, -1);
cue(9, 4, 1000, 5000); cue(10, 1, 2000, -1); cue(11, 4, 8000, 16000);
vals[G + "loop_start_position"] = -1; vals[G + "loop_end_position"] = -1; vals[G + "loop_enabled"] = 0;
const sel = [];
for (let i = 0; i < 3; i++) { tap(NS7S.loopButton, 0x4B); sel.push(getV(G, "loop_start_position") + "-" + getV(G, "loop_end_position")); }
check("SELECT: steps through the saved loops and wraps", sel.join(" ") === "1000-5000 8000-16000 1000-5000" && getV(G, "loop_enabled") === 0, sel.join(" "));
vals[G + "loop_start_position"] = 3000; vals[G + "loop_end_position"] = -1; reset(); tap(NS7S.loopButton, 0x4B);
check("SELECT: cancels an unfinished loop", did(G + "loop_remove=1"), calls.join(" "));

// 25 RELOOP
vals[G + "loop_start_position"] = 1000; vals[G + "loop_end_position"] = 5000; vals[G + "loop_enabled"] = 0; reset(); tap(NS7S.loopButton, 0x4C);
const re1 = did(G + "loop_in_goto=1") && did(G + "reloop_toggle=1");
vals[G + "loop_enabled"] = 1; reset(); tap(NS7S.loopButton, 0x4C);
const re2 = did(G + "loop_in_goto=1") && !did(G + "reloop_toggle=1");
check("RELOOP: to the loop's start and on; already looping it stays on", re1 && re2, `off: ${re1}, on: ${re2}`);

// 29 / 30 SHIFT: by the loop's own length
vals[G + "loop_start_position"] = 88200; vals[G + "loop_end_position"] = 88200 + 2 * SR * 2; vals[G + "file_bpm"] = 120; vals[G + "loop_enabled"] = 0;
reset(); tap(NS7S.loopShiftRight, 0x47); const sr1 = did(G + "loop_move=4");
reset(); tap(NS7S.loopShiftLeft, 0x46); const sl1 = did(G + "loop_move=-4");
vals[G + "file_bpm"] = 0; reset(); tap(NS7S.loopShiftRight, 0x47);
const sr2 = getV(G, "loop_start_position") === 88200 + 2 * SR * 2 && getV(G, "loop_end_position") === 88200 + 4 * SR * 2;
vals[G + "loop_start_position"] = -1; vals[G + "loop_end_position"] = -1; reset(); tap(NS7S.loopShiftRight, 0x47);
const sr3 = calls.length === 0;
check("SHIFT: moves the loop by its own length; nothing without a loop", sr1 && sl1 && sr2 && sr3, `right ${sr1}, left ${sl1}, no grid ${sr2}, no loop ${sr3}`);

// 40 BPM METER: tempo, not beat position
const m = [[120, 120], [120.03, 120], [120.1, 120], [121, 120], [120, 125], [0, 120]].map(x => NS7S.bpmMeterLight(x[0], x[1]));
check("BPM METER: centre when the BPMs match, leans to the faster deck", m.join(" ") === "6 6 5 2 11 0", `lights ${m.join(" ")} (expect 6 6 5 2 11 0)`);
vals[A + "bpm"] = 100; vals[G + "bpm"] = 100; NS7S.bpmMeterShown = -1; reset(); NS7S.updatePhase();
const centre = lit(0x36, 6); reset(); vals[G + "beat_distance"] = 0.7; vals[G + "play"] = 0; NS7S.updatePhase();
check("BPM METER: steady while a deck is scratched or stopped", centre && sent.length === 0, `centre ${centre}, changes while juggling: ${sent.length}`);

// 19 / 20 hot cue lights and DELETE CUE
vals[G + "hotcue_2_status"] = 0; reset(); setRaw(G, "hotcue_1_status", 1);
const red = lit(0x21, 0x01); reset(); setRaw(G, "hotcue_1_status", 2); const white = lit(0x21, 0x02); setRaw(G, "hotcue_1_status", 1);
reset(); tap(NS7S.deleteButton, 0x33); const armed = lit(0x20, 0x01) && d.deleteMode;
reset(); NS7S.hotcue(0, 0x34, 0x7f, 0x91, G); NS7S.hotcue(0, 0x34, 0x00, 0x81, G);
const erased = did(G + "hotcue_1_clear=1") && !d.deleteMode && lit(0x20, 0x00);
reset(); tap(NS7S.deleteButton, 0x33); tap(NS7S.deleteButton, 0x33); const cancelled = !d.deleteMode && calls.length === 0;
reset(); NS7S.deleteButton(0, 0x33, 0x7f, 0x91, G); NS7S.hotcue(0, 0x34, 0x7f, 0x91, G); NS7S.hotcue(0, 0x35, 0x7f, 0x91, G);
const held = did(G + "hotcue_1_clear=1") && did(G + "hotcue_2_clear=1") && d.deleteMode; NS7S.deleteButton(0, 0x33, 0x00, 0x81, G);
check("hot cues: red when stored, white while playing from one; DELETE erases one, or several while held",
  red && white && armed && erased && cancelled && held && !d.deleteMode, `red ${red}, white ${white}, armed ${armed}, erased ${erased}, cancelled ${cancelled}, held ${held}`);
reset(); NS7S.refreshLights();
check("lights are sent again after start-up", lit(0x21, 0x01) && lit(0x20, 0x00), `${sent.length} light messages`);
engine.setValue = realSet;

NS7S.shutdown();
console.log(fails ? `${fails} FAILED` : "all passed");
process.exit(fails ? 1 : 0);
