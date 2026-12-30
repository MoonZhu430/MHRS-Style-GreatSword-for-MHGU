"""R1: summarize Rise MOTLIST528 motion lists (frames, loop, root motion).

Writes tools/r1/data/*.json for later manifest assembly.
"""
from pathlib import Path
import json
import math
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rise_motion import MotionList  # noqa: E402

RISE = Path(r"G:\natives\STM\player\mot")
OUT = HERE / "data"
OUT.mkdir(exist_ok=True)


def quat_yaw(q):
    x, y, z, w = q
    return math.degrees(math.atan2(2 * (w * y + x * z), 1 - 2 * (y * y + x * x)))


def summarize(path: Path):
    ml = MotionList(path.read_bytes())
    bones = [b["name"] for b in ml.bones]
    out = {}
    for mid, meta in sorted(ml.motions.items()):
        name = meta["name"]
        rec = dict(id=mid, name=name, frames=meta["frames"], fps=meta["fps"],
                   loop=name.endswith("_Loop"))
        try:
            c = ml.curves(mid, {"Root"}, kinds=(0, 1))
        except Exception as exc:  # keep going, flag the row
            rec["error"] = f"{type(exc).__name__}: {exc}"
            out[mid] = rec
            continue
        pos = c.get(("Root", 0))
        rot = c.get(("Root", 1))
        if pos:
            v0, v1 = pos.values[0], pos.values[-1]
            span = max(math.hypot(v[0] - v0[0], v[1] - v0[1]) for v in pos.values)
            rec.update(root_keys=len(pos.times), root_start=[round(v, 3) for v in v0],
                       root_end=[round(v, 3) for v in v1],
                       root_dx=round(v1[0] - v0[0], 3), root_dy=round(v1[1] - v0[1], 3),
                       root_dz=round(v1[2] - v0[2], 3),
                       root_span=round(span, 3),
                       root_static=len(pos.times) == 1)
        if rot:
            y0, y1 = quat_yaw(rot.values[0]), quat_yaw(rot.values[-1])
            dyaw = (y1 - y0 + 180) % 360 - 180
            rec.update(rot_keys=len(rot.times), yaw_start=round(y0, 1),
                       yaw_end=round(y1, 1), yaw_delta=round(dyaw, 1))
        out[mid] = rec
    return dict(file=path.name, size=path.stat().st_size, bones=bones, motions=out)


def main():
    targets = {
        "plw_main": "plw_GreatSword_100.motlist.528",
        "plw_tree": "plw_GreatSword_Tree_51.motlist.528",
        "wpg_common": "wpg_GreatSword_Main_00_Common_000.motlist.528",
        "wpg_unique": "wpg_GreatSword_Main_00_Unique_001.motlist.528",
        "wpg_special": "wpg_GreatSword_Main_01_Special_002.motlist.528",
        "plc_field": "plc_Field_000.motlist.528",
        "plc_wire": "plc_Wire_004.motlist.528",
    }
    for key, fname in targets.items():
        try:
            data = summarize(RISE / fname)
        except Exception as exc:
            print(key, "SKIP", type(exc).__name__, exc)
            continue
        (OUT / f"{key}.json").write_text(json.dumps(data), encoding="utf8")
        ms = data["motions"]
        looping = sum(1 for m in ms.values() if m.get("loop"))
        moving = sum(1 for m in ms.values() if not m.get("root_static", True))
        turning = sum(1 for m in ms.values() if abs(m.get("yaw_delta", 0)) > 1)
        print(f"{key}: motions={len(ms)} loop={looping} root_moving={moving} yaw_changing={turning} bones={len(data['bones'])}")


if __name__ == "__main__":
    main()
