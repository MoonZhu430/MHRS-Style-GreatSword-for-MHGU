"""The blade's slide (_j002, metres) and the socket per frame, for the clips that have a weapon motion.
    python tools/r10/slide.py [mot...]"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/r1"), str(ROOT / "tools/r2")]
from rise_motion import MotionList
from r2c_weapon import RISE_MOT, BANKS
hold = json.loads((ROOT / "build/r2/hold_tracks.json").read_text())
want = [int(a) for a in sys.argv[1:]]
for bank in ("common", "unique"):
    ml = MotionList((RISE_MOT / BANKS[bank]).read_bytes())
    for mid in sorted(ml.motions):
        if want and mid not in want: continue
        c = ml.curves(mid, {b["name"] for b in ml.bones}, kinds=(0, 1, 2), allow_scale=True)
        k = c.get(("_j002", 0)); print(mid, "hold", hold.get(str(mid)))
        if k: print("   slide", [(round(float(t), 1), round(float(v[2]), 3)) for t, v in zip(k.times, k.values)][:40])
