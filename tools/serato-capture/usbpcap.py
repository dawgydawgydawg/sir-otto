#!/usr/bin/env python3
"""Streaming reader for Wireshark/USBPcap .pcapng captures (Windows).

Reads the file once, front to back (works on a pipe), and yields USB transfers:
  (t_seconds, bus, device, endpoint, transfer_type, irp_info, function, data, iso_packets)
transfer_type: 0 iso, 1 interrupt, 2 control, 3 bulk.  endpoint bit 0x80 = IN.
irp_info bit 0 = 1: completion (device -> host data for IN), 0: submission.

  usbpcap.py inventory < capture.pcapng   list devices (VID:PID from descriptors) and traffic
"""
import struct, sys
from collections import defaultdict

LINKTYPE_USBPCAP = 249


def blocks(f):
    endian = "<"
    while True:
        hdr = f.read(8)
        if len(hdr) < 8:
            return
        btype, blen = struct.unpack(endian + "II", hdr)
        if btype == 0x0A0D0D0A:  # section header: check byte order
            bom = f.read(4)
            endian = "<" if bom == b"\x4d\x3c\x2b\x1a" else ">"
            btype, blen = struct.unpack(endian + "II", hdr)
            body = bom + f.read(blen - 12)
        else:
            body = f.read(blen - 8)
        if len(body) < blen - 8 - (0 if btype != 0x0A0D0D0A else 0):
            return
        yield btype, body[:-4], endian


def transfers(f):
    ifaces = []          # (linktype, ts_divisor)
    for btype, body, e in blocks(f):
        if btype == 0x0A0D0D0A:
            ifaces = []
        elif btype == 1:  # interface description
            linktype = struct.unpack(e + "H", body[:2])[0]
            div = 1e6
            # options: look for if_tsresol (9)
            p = 8
            while p + 4 <= len(body):
                code, ln = struct.unpack(e + "HH", body[p:p + 4])
                if code == 0:
                    break
                if code == 9 and ln >= 1:
                    v = body[p + 4]
                    div = (2 ** (v & 0x7f)) if v & 0x80 else 10 ** v
                p += 4 + ((ln + 3) & ~3)
            ifaces.append((linktype, div))
        elif btype == 6:  # enhanced packet
            iid, th, tl, caplen, _ = struct.unpack(e + "IIIII", body[:20])
            if iid >= len(ifaces) or ifaces[iid][0] != LINKTYPE_USBPCAP:
                continue
            t = ((th << 32) | tl) / ifaces[iid][1]
            pkt = body[20:20 + caplen]
            if len(pkt) < 27:
                continue
            hlen, irp, status, func, info, bus, dev, ep, ttype, dlen = struct.unpack("<HQIHBHHBBI", pkt[:27])
            iso = None
            if ttype == 0 and hlen >= 39:
                start, npk, errs = struct.unpack("<III", pkt[27:39])
                iso = [struct.unpack("<III", pkt[39 + 12 * i:51 + 12 * i]) for i in range(npk)
                       if 51 + 12 * i <= hlen]
            yield t, (iid, bus), dev, ep, ttype, info, func, pkt[hlen:], iso


def inventory(f, limit_bytes=None):
    stats = defaultdict(lambda: [0, 0, None, None])   # (bus,dev,ep,ttype,dir) -> count, bytes, t0, t1
    ids = {}
    for t, bus, dev, ep, ttype, info, func, data, iso in transfers(f):
        k = (bus, dev, ep, ttype, info & 1)
        s = stats[k]; s[0] += 1; s[1] += len(data)
        s[2] = t if s[2] is None else s[2]; s[3] = t
        if ttype == 2 and len(data) >= 18 and data[0] == 18 and data[1] == 1:
            vid, pid = struct.unpack("<HH", data[8:12])
            ids[(bus, dev)] = f"{vid:04x}:{pid:04x}"
    for (bus, dev, ep, ttype, comp), (n, b, t0, t1) in sorted(stats.items()):
        print(f"bus {bus} dev {dev:3d} {ids.get((bus, dev), '?'):9s} ep 0x{ep:02x} "
              f"{('iso int ctl blk'.split()[ttype] if ttype < 4 else hex(ttype)):4s} "
              f"{'done' if comp else 'subm'} {n:8d} xfers {b / 1e6:9.1f} MB  {t0:.1f}..{t1:.1f}s")


if __name__ == "__main__":
    if sys.argv[1:] == ["inventory"]:
        inventory(sys.stdin.buffer)
    else:
        print(__doc__); sys.exit(1)
