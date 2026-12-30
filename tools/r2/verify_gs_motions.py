"""R2 offline checks: decode every inserted w00 clip and probe Rise weapon clips."""
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/r1"))
sys.path.insert(0, str(ROOT / "refs/MHGU-Rise-Style-Hammer/06_tools"))
import gu_lmt  # noqa: E402
import arc_pack  # noqa: E402
from rise_motion import MotionList  # noqa: E402


def unpack_quat(raw):
    word = struct.unpack("<Q", raw)[0]
    vals = []
    for shift in (42, 28, 14, 0):
        v = (word >> shift) & 16383
        if v >= 8192:
            v -= 16384
        vals.append(v / 4096.0)
    return vals, (word >> 56) & 0xFF


def check_w00():
    arc = ROOT / "build/R2/romfs/nativeNX/arc/player/quest/w00.arc"
    _, entries = arc_pack.parse(arc)
    bank = zlib.decompress(next(e for e in entries if e["name"] == r"player\mot\w00\w00")["blob"])
    offsets = gu_lmt.anims(bank)
    used = [i for i, o in enumerate(offsets) if o]
    report = json.loads((ROOT / "build/R2/motion_report.json").read_text(encoding="utf8"))
    ours = {c["slot"] for c in report["clips"]}
    print("slots", len(offsets), "non-empty", len(used), "extended", sum(1 for i in used if i >= 256),
          "ours", len(ours))
    bad = 0
    for slot in sorted(ours):
        off = offsets[slot]
        table, count, frames, loop = struct.unpack_from("<IIII", bank, off)
        if count not in (21, 22):
            print("unexpected track count", slot, count)
            bad += 1
            continue
        for k in range(count):
            t = table + 36 * k
            typ, usage, _, bone = struct.unpack_from("<4B", bank, t)
            size, ptr, bnd = struct.unpack_from("<III", bank, t + 8)
            ref = struct.unpack_from("<4f", bank, t + 16)
            if typ in (3, 6):
                stride = 16 if typ == 3 else 8
                if size != stride * frames:
                    print("size mismatch", slot, k, size, frames, stride)
                    bad += 1
                last = ptr + size - stride
                if typ == 6:
                    v0, d0 = unpack_quat(bank[ptr:ptr + 8])
                    v1, d1 = unpack_quat(bank[last:last + 8])
                    err = max(abs(a - b) for a, b in zip(ref, v0))
                    if err > 0.01 or d0 != 1 or d1 != 0:
                        print("quat mismatch", slot, k, err, d0, d1)
                        bad += 1
                else:
                    v0 = struct.unpack_from("<3fI", bank, ptr)
                    if max(abs(a - b) for a, b in zip(ref[:3], v0[:3])) > 0.01 or v0[3] != 1:
                        print("pos mismatch", slot, k, ref, v0)
                        bad += 1
    print("decode mismatches:", bad)


def probe_weapon():
    root = Path(r"G:\natives\STM\player\mot")
    for name in ["wpg_GreatSword_Main_00_Common_000.motlist.528",
                 "wpg_GreatSword_Main_00_Unique_001.motlist.528",
                 "wpg_GreatSword_Main_01_Special_002.motlist.528"]:
        ml = MotionList((root / name).read_bytes())
        names = {b["name"] for b in ml.bones}
        print("==", name, "bones", sorted(names))
        for mid in sorted(ml.motions):
            m = ml.motions[mid]
            curves = ml.curves(mid, names, kinds=(0, 1, 2), allow_scale=True)
            moved = []
            for (bn, kind), cv in sorted(curves.items()):
                v0, v1 = cv.values[0], cv.values[-1]
                if max(abs(a - b) for a, b in zip(v0, v1)) > 0.01:
                    moved.append(f"{bn}:k{kind}")
            print(f"  {mid:3d} f={m['frames']:.0f} moved={','.join(moved) or '-'}")


if __name__ == "__main__":
    check_w00()
    probe_weapon()
