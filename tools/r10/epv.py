"""List the elements of a Rise effect provider (.pfb.17): python tools/r10/epv.py file..."""
import json, struct, sys
from pathlib import Path
META = json.loads((Path(__file__).resolve().parents[1] / "r1/rszmhrise.json").read_text(encoding="utf8"))
FMT = {"Bool": "?", "U32": "I", "S32": "i", "F32": "f", "Object": "I", "Vec3": "4f", "Vec4": "4f", "Guid": "16s", "Color": "4B"}
def parse(d):
    r = d.find(b"RSZ\0"); ic = struct.unpack_from("<I", d, r + 12)[0]; io, do = struct.unpack_from("<2Q", d, r + 24)
    p = r + do; out = []
    for i in range(ic):
        t, _ = struct.unpack_from("<2I", d, r + io + 8 * i)
        if not t: out.append(None); continue
        s = META["%x" % t]; v = {}
        def al(n):
            nonlocal p; p = (p + n - 1) // n * n
        def one(f):
            nonlocal p
            if f["type"] in ("String", "Resource"):
                al(4); n, = struct.unpack_from("<I", d, p); assert n < 4000, (i, s["name"], f["name"], hex(p), n)
                x = d[p + 4:p + 4 + 2 * n].decode("utf-16le").rstrip("\0"); p += 4 + 2 * n; return x
            al(f["align"]); n = f["size"]; x = d[p:p + n]; p += n
            if f["type"] == "Data": return x.hex()
            x = struct.unpack("<" + FMT[f["type"]], x); return x[0] if len(x) == 1 else [round(q, 3) for q in x]
        for f in s["fields"]:
            if f["array"]:
                al(4); n, = struct.unpack_from("<I", d, p); p += 4; assert n < 500, (i, s["name"], f["name"], hex(p), n); v[f["name"]] = [one(f) for _ in range(n)]
            else: v[f["name"]] = one(f)
        out.append((s["name"].split(".")[-1], v))
    return out
if __name__ == "__main__":
    for f in sys.argv[1:]:
        o = parse(open(f, "rb").read()); print("##", f)
        for e in o:
            if e and e[0] == "Element":
                v = e[1]; print(v["ID"], [x.split("/")[-1] for x in v["v0"]], "joint", v["JointName"], "rel", v["RelationType"], "off", v["Offset"][:3], "rot", v["Rotation"][:3], "scale", v["Scale"][:3], "life", v["LifeFrame"], "loop", v["LoopFrame"], "col", v["ColorEnable"], v["Color"], "unparent", v["UnparentFrame"], [o[k][1].get("GroupNameLv0") for k in v["GroupNameParameters"]])
