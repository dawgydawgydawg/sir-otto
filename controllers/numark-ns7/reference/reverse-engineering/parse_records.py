import plistlib

with open(__import__("sys").argv[1], "rb") as f:
    pl = plistlib.load(f)
cfg = pl["IOKitPersonalities"]["Numark"]["PtSpecific"]["kConfigurationData"]

REC = 76
n = len(cfg) // REC
print(f"{len(cfg)} bytes = {n} records of {REC}")
for i in range(n):
    off = i * REC
    rec = cfg[off:off + REC]
    nonzero = [(j, b) for j, b in enumerate(rec) if b != 0]
    print(f"record {i} @ 0x{off:04x}: nonzero:", [(j, f"0x{b:02x}") for j, b in nonzero])
