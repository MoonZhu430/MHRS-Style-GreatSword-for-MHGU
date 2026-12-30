"""Bounds of every great sword model, in the weapon model's own axes.
    python tools/r10/blades.py"""
import struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "refs/MHGU-Rise-Style-Hammer/06_tools")]
from arc_tool import read_entries, unpack_one
D = Path("H:/Windows-MHGUXX-Relink/data/romfs/nativeNX/arc/weapon/w00")
out = []
for p in sorted(D.rglob("*.arc")):
    raw, _, es = read_entries(str(p))
    for e in es:
        d = None
        try: d = bytes(unpack_one(raw, e)[0])
        except Exception: continue
        if d[:4] != b"MOD\0": continue
        if len(sys.argv) > 1: print(p.name, e["name"], d[:0xa0].hex(" ", 4))
        out.append((p.name, e["name"], struct.unpack_from("<3f", d, 0x50), struct.unpack_from("<3f", d, 0x60)))
        break
    if len(sys.argv) > 1 and len(out) > 2: break
for o in out[:12]: print(o[0], o[1], *[[round(x, 1) for x in v] for v in o[2:]])
print(len(out))
import statistics as st
for name, f in (("tip z", lambda o: o[3][2]), ("pommel z", lambda o: o[2][2]), ("+x", lambda o: o[3][0]), ("-x", lambda o: o[2][0]), ("+y", lambda o: o[3][1])):
    v = sorted(map(f, out)); print(name, [round(v[int(k * (len(v) - 1))], 1) for k in (0, .1, .25, .5, .75, .9, 1)])
