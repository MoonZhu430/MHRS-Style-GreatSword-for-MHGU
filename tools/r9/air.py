"""Full conditions, transitions and actions of nodes.  python tools/r9/air.py from to"""
import sys, struct
import chain as c
lo, hi = int(sys.argv[1]), int(sys.argv[2])
try:
    import actions as A
except Exception as e: A = None
for i in range(lo, hi):
    n = c.nodes[i]
    print("==", i, n["name"], "parent", (lambda p: (p, c.nodes[p]["name"]) if p is not None else None)(c.ids.get(n["parent"])), "kids", [c.ids.get(k) for k in n["children"][0]])
    for k, t in enumerate(n["states"][0]):
        x = c.maps.get(n["states"][2][k]); tm = struct.unpack_from("<IIfff", c.d, c.at + 36 * x)[1:] if x is not None and x < c.size else None
        print("   ->", c.ids.get(t), c.cond(n["states"][1][k])[:200], tm)
