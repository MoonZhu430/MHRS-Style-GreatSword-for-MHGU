"""R2c analysis: Rise great-sword weapon banks (wpg_*) vs GU wg00_00.

Measurements only (no game files are written here):
  * every Rise weapon motion: frames, null (weapon root in hunter space) pose
    range, _j002 slide (0..1.35 m), Special _j003 scale;
  * pair it with the converted main-bank clip that shares its motion id (the
    slot the Rise main clip got in w00.lmt);
  * decode GU's own wg00_00 tracks to document its semantics: bone 1 usage 1
    is a Z-only slide 0..100 cm (sheathed offset), bone 0 is a joint-local
    pose (only slot 231 animates it).

Writes build/r2/weapon_report.json.

Usage: python tools/r2/r2c_weapon.py
"""
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/r1"))
from rise_motion import MotionList  # noqa: E402
import gu_lmt  # noqa: E402

RISE_MOT = Path(r"G:\natives\STM\player\mot")
BANKS = {
    "common": "wpg_GreatSword_Main_00_Common_000.motlist.528",
    "unique": "wpg_GreatSword_Main_00_Unique_001.motlist.528",
    "special": "wpg_GreatSword_Main_01_Special_002.motlist.528",
}
MAIN_REPORT = ROOT / "build/r2/motion_report.json"
GU_WG00 = ROOT / "build/r1_src/g00_weapon/weapon/w00/mot/wg00_00"
OUT = ROOT / "build/r2/weapon_report.json"


def range3(values):
    return {
        "min": [round(min(v[i] for v in values), 4) for i in range(len(values[0]))],
        "max": [round(max(v[i] for v in values), 4) for i in range(len(values[0]))],
    }


def analyze_rise():
    main = {c["source_motion_id"]: c for c in json.loads(MAIN_REPORT.read_text(encoding="utf-8"))["clips"]}
    out = []
    for bank, name in BANKS.items():
        ml = MotionList((RISE_MOT / name).read_bytes())
        names = {b["name"] for b in ml.bones}
        for mid in sorted(ml.motions):
            m = ml.motions[mid]
            frames = int(math.ceil(m["frames"]))
            curves = ml.curves(mid, names, kinds=(0, 1, 2), allow_scale=True)
            item = {
                "bank": bank,
                "mot": mid,
                "name": m["name"],
                "frames": frames,
                "loop": m["name"].endswith("_Loop"),
                "bones": sorted({b for (b, _k) in curves}),
                "pair_main_slot": main[mid]["slot"] if mid in main and bank != "special" else None,
                "pair_main_name": main[mid]["name"] if mid in main and bank != "special" else None,
            }
            if ("null", 0) in curves:
                pos = curves["null", 0].values
                quat = curves["null", 1].values if ("null", 1) in curves else None
                scale = curves["null", 2].values if ("null", 2) in curves else None
                item["null_pos"] = range3(pos)
                item["null_span_m"] = round(max(
                    math.dist(pos[0], p) for p in pos), 3)
                item["null_quat_first"] = [round(x, 4) for x in quat[0]] if quat else None
                item["null_scale"] = range3(scale) if scale else None
            if ("_j002", 0) in curves:
                zs = [v[2] for v in curves["_j002", 0].values]
                item["j002_z"] = [round(min(zs), 3), round(max(zs), 3)]
                item["j002_first_last"] = [round(zs[0], 3), round(zs[-1], 3)]
            if ("_j003", 2) in curves:
                sc = curves["_j003", 2].values
                item["j003_scale"] = range3(sc)
            # sparse absolute samples for R3 (null pos+quat, 9 evenly spaced frames)
            if ("null", 0) in curves:
                n = 9
                item["null_samples"] = [
                    {
                        "f": round(frames * i / (n - 1), 1),
                        "pos": [round(x, 3) for x in curves["null", 0].sample(frames * i / (n - 1))],
                        "quat": [round(x, 3) for x in curves["null", 1].sample(frames * i / (n - 1))],
                    }
                    for i in range(n)
                ]
            out.append(item)
    return out


def decode_gu_wg00():
    d = GU_WG00.read_bytes()
    offs = gu_lmt.anims(d)
    report = []
    for slot, o in enumerate(offs):
        if not o:
            continue
        tr, tc = struct.unpack_from("<II", d, o)
        frames, loop = struct.unpack_from("<II", d, o + 8)
        tracks = []
        for k in range(tc):
            t = tr + 0x24 * k
            typ, usage, _jt, bone = d[t], d[t + 1], d[t + 2], d[t + 3]
            size, ptr = struct.unpack_from("<II", d, t + 8)
            basis = struct.unpack_from("<4f", d, t + 0x10)
            bnd = struct.unpack_from("<I", d, t + 0x20)[0]
            rec = {
                "usage": usage,
                "bone": bone,
                "codec": typ,
                "static": [round(x, 4) for x in basis],
            }
            if typ == 4 and bnd:
                mult = struct.unpack_from("<4f", d, bnd)
                add = struct.unpack_from("<4f", d, bnd + 16)
                keys = []
                for i in range(size // 8):
                    rx, ry, rz, dt = struct.unpack_from("<4H", d, ptr + 8 * i)
                    vals = [round(((r - 8) / 65520.0) * mult[j] + add[j], 2) for j, r in enumerate((rx, ry, rz))]
                    keys.append([dt] + vals)
                rec["axis"] = [a for a, m in zip("xyz", mult) if abs(m) > 1e-6]
                rec["keys"] = keys[:4] + [[".."]] + keys[-2:] if len(keys) > 6 else keys
            elif typ == 5 and bnd:
                mult = struct.unpack_from("<4f", d, bnd)
                add = struct.unpack_from("<4f", d, bnd + 16)
                keys = []
                for i in range(size // 4):
                    r, g, b, dt = struct.unpack_from("<4B", d, ptr + 4 * i)
                    vals = [round(((c - 8) / 240.0) * mult[j] + add[j], 3) for j, c in enumerate((r, g, b))]
                    keys.append([dt] + vals)
                rec["keys"] = keys
            tracks.append(rec)
        report.append({"slot": slot, "frames": frames, "loop": loop if loop != 0xFFFFFFFF else None,
                       "tracks": tracks})
    return report


def main():
    rise = analyze_rise()
    gu = decode_gu_wg00()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source_dir": str(RISE_MOT),
        "rise_weapon_actions": rise,
        "gu_wg00_slots": gu,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, "rise actions", len(rise), "gu wg00 slots", len(gu))
    for a in rise:
        print(f" {a['bank']:7s} mot={a['mot']:3d} f={a['frames']:3d} loop={int(a['loop'])} "
              f"pair_slot={a['pair_main_slot']} null_span={a.get('null_span_m')} "
              f"j002={a.get('j002_first_last')} j003={a.get('j003_scale', {}).get('min')}")


if __name__ == "__main__":
    main()
