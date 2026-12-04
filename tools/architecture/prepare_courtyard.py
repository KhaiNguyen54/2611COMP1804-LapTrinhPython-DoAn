"""Combine the synchronized louvre actions; retain fallback PBR colors."""
import json
from pathlib import Path
import struct
import sys

src, dst = map(Path, sys.argv[1:])
data = src.read_bytes()
tag, version, total = struct.unpack_from("<4sII", data)
n, kind = struct.unpack_from("<I4s", data, 12)
if (tag, version, total, kind) != (b"glTF", 2, len(data), b"JSON"):
    raise ValueError("Expected standard binary glTF 2.0")
g = json.loads(data[20 : 20 + n])
palette = {
    "Pietra • limestone": "DED0B7", "Limewash": "EADFCB", "Tasmanian oak": "BB8654",
    "Timber deck": "AA794C", "Pool lining": "456759", "Garden soil": "6C6950",
    "Olive bark": "72634B", "Oat linen": "D8C6A5", "Reflecting water": "557873",
}

def srgb(h):
    x = int(h, 16) / 255
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

for material in g["materials"]:
    name = material.get("name")
    if name not in palette:
        continue
    pbr = material.setdefault("pbrMetallicRoughness", {})
    h = palette[name]
    pbr["baseColorFactor"] = [srgb(h[i:i+2]) for i in (0, 2, 4)] + [1]
    if name == "Reflecting water":
        ext = material.get("extensions", {})
        ext.pop("KHR_materials_transmission", None)
        pbr["roughnessFactor"] = 0.12
        pbr["metallicFactor"] = 0.08
merged = {"name": "Courtyard louvre tilt", "channels": [], "samplers": []}
for clip in g["animations"]:
    offset = len(merged["samplers"])
    merged["samplers"].extend(clip["samplers"])
    merged["channels"].extend(
        {**ch, "sampler": ch["sampler"] + offset} for ch in clip["channels"]
    )
nodes = g["nodes"]
channels = merged["channels"]
assert len(channels) == len({ch["target"]["node"] for ch in channels}) == 15
assert all(ch["target"]["path"] == "rotation" and nodes[ch["target"]["node"]]["name"].startswith("Operable oak fin") for ch in channels)
g["animations"] = [merged]
chunk = json.dumps(g, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
chunk += b" " * (-len(chunk) % 4)
tail = data[20 + n :]
dst.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(chunk) + len(tail), len(chunk), b"JSON") + chunk + tail)
