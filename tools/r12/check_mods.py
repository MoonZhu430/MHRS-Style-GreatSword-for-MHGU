"""What each installed mod changes inside the files that several mods ship.
    python tools/r12/check_mods.py"""
import sys, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "refs/MHGU-Rise-Style-Hammer/06_tools"))
import arc_pack
GAME = Path("H:/Windows-MHGUXX-Relink"); BASE = GAME / "data/romfs/nativeNX"
def members(p): return {(e["name"], e["hash"]): zlib.decompress(e["blob"]) for e in arc_pack.parse(p)[1]}
owners = {}
for mod in (GAME / "mods").iterdir():
    root = mod / "romfs/nativeNX"
    for f in root.rglob("*") if root.exists() else ():
        if f.is_file(): owners.setdefault(f.relative_to(root).as_posix().lower(), []).append((mod.name, f))
clash = 0
for rel, who in sorted(owners.items()):
    if len(who) < 2: continue
    if not rel.endswith(".arc"): print(rel, [m for m, _ in who], "not an arc"); clash += 1; continue
    base = members(BASE / rel) if (BASE / rel).exists() else {}
    diff = {}
    for m, f in who:
        new = members(f)
        for k in new.keys() | base.keys():
            if new.get(k) != base.get(k): diff.setdefault(k[0], {})[m] = new.get(k)
    for name, per in diff.items():
        same = len(set(per.values())) == 1; clash += not same
        print(rel, "|", name, "|", "only one mod changes it" if len(per) == 1 else "the same change in each" if same else "DIFFERENT", {m: v and len(v) for m, v in per.items()})
print("files shared:", sum(len(w) > 1 for w in owners.values()), "real clashes:", clash)
