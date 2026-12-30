"""Where Rise's sword sits in the hand joints of GU's skeleton: fit  pos = p + R(q) g  to the weapon motions.
    python tools/r10/palm.py"""
import bisect, math, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / d) for d in ("r8", "r1", "r2")]
from arcs import Clip, d, slot, frm, qrotate, qmul, qnorm, dot
from rise_motion import MotionList
from r2c_weapon import RISE_MOT, BANKS
def smp(cv, f):
    t = list(cv.times); i = max(0, min(len(t) - 2, bisect.bisect_right(t, f) - 1)); u = min(1, max(0, (f - t[i]) / ((t[i + 1] - t[i]) or 1))); a, b = cv.values[i], cv.values[i + 1]
    if len(a) == 4 and dot(a, b) < 0: b = [-x for x in b]
    return [x + u * (y - x) for x, y in zip(a, b)]
def local(bank, m, joint, frames):
    """null of motion m in the joint's frame"""
    ml = MotionList((RISE_MOT / BANKS[bank]).read_bytes()); k = ml.curves(m, {b["name"] for b in ml.bones}, kinds=(0, 1, 2), allow_scale=True); c = Clip(d, slot[m]); out = []
    for f in frames:
        jp, jq = c.joint(joint, f); iq = (-jq[0], -jq[1], -jq[2], jq[3]); n = [100 * x for x in smp(k["null", 0], f)]
        out.append((f, np.array(qrotate(iq, tuple(x - y for x, y in zip(n, jp)))), qnorm(qmul(iq, qnorm(tuple(smp(k["null", 1], f)))))))
    return out
def fit(sets):
    A, y = [], []
    for s in sets:
        for _, p, q in s:
            R = np.array([qrotate(q, e) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]).T
            A.append(np.hstack([np.eye(3), R])); y.append(p)
    A, y = np.vstack(A), np.hstack(y); w = 0.05                      # small ridge: identity poses alone leave p and g open
    x = np.linalg.solve(A.T @ A + w * np.eye(6), A.T @ y); e = np.linalg.norm((A @ x - y).reshape(-1, 3), axis=1)
    return x, e
if __name__ == "__main__":
    right = [("common", 2, range(16, 45, 2)), ("unique", 126, range(10, 32, 2)), ("unique", 366, range(0, 34, 2))]
    left = [("common", 1, (0,)), ("common", 3, range(0, 36, 4)), ("unique", 126, range(32, 41)), ("unique", 366, range(44, 99, 5))]
    for name, j, sets in (("right", 12, right), ("left", 8, left)):
        S = [local(b, m, j, f) for b, m, f in sets]
        x, e = fit(S); print(name, "p", np.round(x[:3], 1), "g", np.round(x[3:], 1), "error mean %.1f max %.1f" % (e.mean(), e.max()))
        i = 0
        for (b, m, f), s in zip(sets, S): print("   mot", m, "error", np.round(e[i:i + len(s)], 0).astype(int).tolist(), "first", np.round(s[0][1]), np.round(s[0][2], 2), "last", np.round(s[-1][1]), np.round(s[-1][2], 2)); i += len(s)
