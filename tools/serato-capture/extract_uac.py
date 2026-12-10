#!/usr/bin/env python3
"""Split a USBPcap capture of a USB-audio-class controller into MIDI + audio.

  extract_uac.py OUTDIR VID:PID OUT_CH IN_CH  < capture.pcapng

Writes, for the device with VID:PID:
  midi.tsv        t, dir (in = controller->PC, out = PC->controller), MIDI bytes (hex)
  out.raw         audio PC->controller, S32LE interleaved OUT_CH channels
  out.idx         t, first frame number of each URB (to place audio samples in time)
  in.raw / in.idx  audio controller->PC, S32LE interleaved IN_CH channels
                  (only with IN_WINDOWS="t0-t1,t2-t3": seconds from the first packet)
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import usbpcap

MIDI_LEN = {0x2: 2, 0x3: 3, 0x4: 3, 0x5: 1, 0x6: 2, 0x7: 3, 0x8: 3, 0x9: 3, 0xA: 3, 0xB: 3,
            0xC: 2, 0xD: 2, 0xE: 3, 0xF: 1}


def main(outdir, vidpid, out_ch, in_ch):
    out_ch = int(out_ch)
    want = tuple(int(x, 16) for x in vidpid.split(":"))
    dev_of = {}
    midi = open(os.path.join(outdir, "midi.tsv"), "w")
    raw = open(os.path.join(outdir, "out.raw"), "wb")
    idx = open(os.path.join(outdir, "out.idx"), "w")
    frames = 0
    t0 = None
    in_ch = int(in_ch)
    windows = [tuple(map(float, w.split("-"))) for w in os.environ.get("IN_WINDOWS", "").split(",") if w]
    raw_in = open(os.path.join(outdir, "in.raw"), "wb") if windows else None
    idx_in = open(os.path.join(outdir, "in.idx"), "w") if windows else None
    frames_in = 0
    for t, bus, dev, ep, tt, info, func, data, iso in usbpcap.transfers(sys.stdin.buffer):
        if tt == 2 and info & 1 and len(data) >= 18 and data[0] == 18 and data[1] == 1:
            dev_of[(bus, dev)] = struct.unpack("<HH", data[8:12])
        if dev_of.get((bus, dev)) != want:
            continue
        if t0 is None:
            t0 = t
            midi.write(f"# t0 {t0:.6f}\n")
        rt = t - t0
        if tt == 3 and data:
            d = "in" if ep & 0x80 else "out"
            if (d == "in") != bool(info & 1):
                continue           # IN data arrives on completion, OUT data on submission
            for i in range(0, len(data) - 3, 4):
                cin = data[i] & 0x0F
                n = MIDI_LEN.get(cin, 0)
                if n and any(data[i:i + 4]):
                    midi.write(f"{rt:.6f}\t{d}\t{data[i + 1:i + 1 + n].hex()}\n")
        elif tt == 0 and ep == 0x02 and not (info & 1) and iso:
            idx.write(f"{rt:.6f}\t{frames}\n")
            for off, ln, st in iso:
                chunk = data[off:off + ln]
                raw.write(chunk)
                frames += len(chunk) // (4 * out_ch)
        elif tt == 0 and ep == 0x82 and info & 1 and iso and raw_in and \
                any(a <= rt <= b for a, b in windows):
            idx_in.write(f"{rt:.6f}\t{frames_in}\n")
            for off, ln, st in iso:
                chunk = data[off:off + ln]
                raw_in.write(chunk)
                frames_in += len(chunk) // (4 * in_ch)
    for f in (midi, raw, idx, raw_in, idx_in):
        if f is None:
            continue
        f.close()
    print(f"{frames} audio frames ({frames / 48000:.1f} s at 48 kHz)")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print(__doc__); sys.exit(1)
    main(*sys.argv[1:])
