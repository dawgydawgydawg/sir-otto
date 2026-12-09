import base64
import plistlib

with open(__import__("sys").argv[1], "rb") as f:
    pl = plistlib.load(f)

personality = pl["IOKitPersonalities"]["Numark"]
cfg = personality["PtSpecific"]["kConfigurationData"]
if isinstance(cfg, str):
    cfg = base64.b64decode(cfg)
print("decoded", len(cfg), "bytes")
print("vendor  :", personality["idVendor"], hex(personality["idVendor"]))
print("product :", personality["idProduct"], hex(personality["idProduct"]))
for k, v in personality["PtSpecific"].items():
    if k != "kConfigurationData":
        print(f"{k} = {v}")
print("---- hexdump ----")
for off in range(0, len(cfg), 16):
    chunk = cfg[off:off + 16]
    hexpart = " ".join(f"{x:02x}" for x in chunk)
    asciipart = "".join(chr(x) if 32 <= x < 127 else "." for x in chunk)
    print(f"{off:04x}  {hexpart:<48}  {asciipart}")
