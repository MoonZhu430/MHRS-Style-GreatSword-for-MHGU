"""Build arc/forge/rise_gs_line.arc: GU's own type-1 polyline effect with a cyan
filament, for the silkbind threads and the Power Sheathe arm band.

Method from refs/.../rise_charge_blade/build_wire_line.py (line_effect): emitter
head of com.arc cm139_000, polyline generator of w07.arc cm120_070, PEL row 800
of w07_800.
    python tools/r10/gen_silk.py
"""
import struct, sys, zlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "refs/MHGU-Rise-Style-Hammer/06_tools"
sys.path[:0] = [str(REF), str(REF / "appearance_studio/vendor"), str(ROOT / "tools/r8")]
from arc_tool import read_entries, unpack_one
from texwrite import encode_tex
from pel import rows

SHELL = Path("H:/Windows-MHGUXX-Relink/data/romfs/nativeNX/arc/shell/pl")
EFX, PEL, TEX, EAN = 0x6D5AE854, 0x5A525C16, 0x241F5DEB, 0x4E397417
ATLAS = "effect\\rise_gs\\line_atlas"
BANK = "effect\\pel\\pl\\rise_gs_line"
SOFT = "effect\\rise_gs\\glow_atlas"
THREAD = "effect\\rise_gs\\thread_atlas"
RING = "effect\\rise_gs\\ring_atlas"
def rgb(r, g, b): return 0xFF000000 | b << 16 | g << 8 | r
# The hues are Rise's: threads and band of the common silk effects, 0,255,255 /
# 77,255,255 of the stance. Same order as si_paths in silk.inc; uid = 0x3F10 + index.
#          name, frames alive, points, width, strength, atlas, colour
LINES = tuple(("effect\\rise_gs\\" + name, 0x3F10 + i, *look) for i, (name, *look) in enumerate((
    # threads: "ready_line_flight" of the Charge Blade reference (build_wire_line.py), after Rise's meshes 1300 / 1321
    ("strand_a", 240, 9, 4.2, 3.5, THREAD, 0xFFFFF0C4),
    ("strand_b", 240, 9, 4.2, 3.5, THREAD, 0xFFFFF0C4),
    ("band_a", 640, 13, 4.5, 3.6, ATLAS, rgb(89, 255, 255)),
    ("band_b", 640, 13, 3.5, 3.4, ATLAS, rgb(43, 255, 255)),
    ("band_c", 640, 13, 3.5, 3.4, ATLAS, rgb(35, 242, 226)),
    ("band_glow", 640, 13, 22, 0.9, RING, rgb(26, 150, 255)),
    ("blade", 240, 5, 62, 1.3, SOFT, rgb(77, 235, 255)),
    ("blade_aura", 240, 5, 125, 0.9, SOFT, rgb(40, 150, 255)),
    ("edge_a", 240, 9, 7, 3.4, ATLAS, rgb(150, 255, 255)),
    ("edge_b", 240, 9, 7, 3.4, ATLAS, rgb(150, 255, 255)),
    # R12.1 blocked hit of the stance (element 502: lines, ring "kan0", small burst lines, centre; its colours)
    ("ring", 240, 13, 15, 3.2, RING, rgb(65, 255, 255)),
    *((f"ray_{c}", 240, 5, 11, 3.6, THREAD, rgb(133, 255, 255)) for c in "abcdef"),
    # the way of a silkbind or a wiredash (own look)
    ("trail", 240, 13, 9, 1.8, THREAD, rgb(133, 255, 255)),
    ("trail_glow", 240, 13, 46, 0.6, SOFT, rgb(40, 150, 255)))))


def get(arc, name, kind):
    raw, _, entries = read_entries(str(SHELL / arc))
    return bytes(unpack_one(raw, next(e for e in entries if e["name"] == name and e["hash"] == kind))[0])


def atlas(soft, ends=True, tips=False):
    """V runs along the strip. A filament that fades across U only, or a glow that
    can fade towards the ends too (not for a closed ring)."""
    size = 64
    image = Image.new("RGBA", (size, size))
    for x in range(size):
        width = 2 * (x + .5) / size - 1
        light = max(0.0, 1 - width * width) ** 2
        core = light ** 4
        pixel = (round(255 * min(1, light * .25 + core * .75)), round(255 * light * .95), round(255 * light), round(255 * light))
        for y in range(size):
            if soft:
                end = min(1, min(y + .5, size - y - .5) / (size * .16))
                light = max(0.0, 1 - width * width) ** 2 * (end * end * (3 - 2 * end) if ends else 1)
                pixel = (round(255 * light),) * 4
            if tips:                                    # opacity 128 at both tips, 255 from a quarter on
                light = round(255 * max(0, 1 - width * width) ** 2 * min(1, .5 + 2 * min(y, size - 1 - y) / (size - 1)))
                pixel = (light,) * 4
            image.putpixel((x, y), pixel)
    dims = size | size << 16
    payload = struct.pack("<10I4f", 32, 1, size // 2, size // 2, 0, 0, 0x10001, dims, 0, dims, 0, 0, 1, 1)
    return encode_tex(image, "DXT5", mip_count=1), struct.pack("<4s3I", b"EAN\0", 0x20120224, len(payload), 0x01000001) + payload


def line_effect(flash, template, lifetime, vertices, width, strength, atlas_name, colour):
    marker, = struct.unpack_from("<I", template, 84)
    assert marker & 0xFF == 1, "no polyline generator"
    offset = 48 + (marker >> 8)
    unit = bytearray(template[offset:offset + 512]) + bytearray(64)
    head, emitter = bytearray(flash[:80]), bytearray(flash[80:272])
    struct.pack_into("<H", emitter, 12, 1)                      # additive
    struct.pack_into("<2f4I2f", emitter, 64, 1, 0, 1, 1, 1, 0, 0, 0)
    struct.pack_into("<6f", emitter, 96, 0, 0, 0, 0, 0, 0)
    struct.pack_into("<6f", emitter, 136, 1, 0, 1, 0, 1, 0)
    struct.pack_into("<6f", unit, 32, strength, 0, 1, 0, 0, 0)
    struct.pack_into("<2I", unit, 72, colour, colour)
    struct.pack_into("<2I", unit, 96, 64, 64)
    for at in (0x70, 0x130):
        unit[at:at + 64] = atlas_name.encode().ljust(64, b"\0")
    unit[0x170], unit[0x171] = 1, vertices
    struct.pack_into("<2I2f", unit, 0x178, colour, colour, width, 0)
    unit[432:] = bytes(len(unit) - 432)
    struct.pack_into("<6f", unit, 432, 1, 0, 1, 0, 1, 0)
    struct.pack_into("<If", unit, 528, 0x644, 1)
    struct.pack_into("<f", unit, 560, 220)
    data = head + emitter + unit + struct.pack("<4I", 0, lifetime, 0, 0) + flash[752:]
    struct.pack_into("<I", data, 64, struct.unpack_from("<I", flash, 64)[0] + 112)
    for index, (at, kind) in enumerate(((80, 0), (272, 1), (848, 18), (864, 0))):
        struct.pack_into("<I", data, 48 + 4 * index, (at - 48) << 8 | kind)
    struct.pack_into("<I", data, 8, len(data) - 48)
    return bytes(data)


flash = get("com.arc", "effect\\cm\\cm139_000", EFX)
template = get("w07.arc", "effect\\cm\\cm120_070", EFX)
pel = get("w07.arc", "effect\\pel\\pl\\w07_800", PEL)
row = next(r for r in rows(pel) if r[2][0] == 800)
start = row[3]
payload = bytearray(pel[start:start + 52 + len(row[5])])
struct.pack_into("<3f", payload, 0, 0, 0, 0)
struct.pack_into("<3f", payload, 16, 0, 0, 0)
struct.pack_into("<3f", payload, 32, 1, 1, 1)

files = {}
for name, *kind in ((ATLAS, False), (THREAD, False, True, True), (SOFT, True), (RING, True, False)):
    files[name, TEX], files[name, EAN] = atlas(*kind)
bank = bytearray(pel[:8] + struct.pack("<3I", 0, 0, len(LINES)))
for path, uid, *shape in LINES:
    files[path, EFX] = line_effect(flash, template, *shape)
    struct.pack_into("<H", payload, 48, uid)
    bank += bytes([len(path)]) + path.encode() + b"\x01\0" + payload
files[BANK, PEL] = bytes(bank)

offset, records, blobs = 12 + 80 * len(files), [], []
for (name, kind), data in files.items():
    packed = zlib.compress(data, 9)
    records.append(struct.pack("<64s4I", name.encode(), kind, len(packed), len(data) | 0x40000000, offset))
    blobs.append(packed)
    offset += len(packed)
out = ROOT / "build/RiseGreatSword/romfs/nativeNX/arc/forge/rise_gs_line.arc"
out.write_bytes(struct.pack("<4sHHI", b"ARC\0", 17, len(records), 0) + b"".join(records) + b"".join(blobs))
raw, _, entries = read_entries(str(out))
assert {(e["name"], e["hash"]): bytes(unpack_one(raw, e)[0]) for e in entries} == files
print("silk line arc:", len(files), "members", out.stat().st_size, "bytes; row", len(payload))
