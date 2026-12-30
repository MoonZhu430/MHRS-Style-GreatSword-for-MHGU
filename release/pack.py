"""Zip for players and a source archive.  python plugin/build.py && python release/pack.py"""
import zipfile, hashlib
from pathlib import Path
H = Path(__file__).resolve().parent; R = H.parent; V = "v1.0.0"
NAME = "MHRS-Style-GreatSword"
rom = R / "build/RiseGreatSword/romfs"
def write(out, items):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src, dst in items: z.write(src, dst)
    with zipfile.ZipFile(out) as z: assert z.testzip() is None; n = z.namelist()
    print(out.name, len(n), "files", out.stat().st_size // 1024, "KB", hashlib.sha256(out.read_bytes()).hexdigest()[:16])
files = [(p, f"{NAME}/romfs/{p.relative_to(rom).as_posix()}") for p in sorted(rom.rglob("*")) if p.is_file()]
assert len(files) == 11
write(H / f"{NAME}-{V}-Relink.zip", files + [(p, f"{NAME}/{p.name}") for p in (R / "说明.txt", R / "NOTICE.md", R / "LICENSE-MulanPSL-2.0.txt")])
src = [(p, p.relative_to(R).as_posix()) for d in ("plugin", "tools", "notes", "docs") for p in sorted((R / d).rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
src += [(R / n, n) for n in ("README.md", "PLAN-v2.md", "release/pack.py", "NOTICE.md", "说明.txt", "LICENSE-MulanPSL-2.0.txt")] + [(p, "build/" + p.relative_to(R / "build").as_posix()) for p in rom.rglob("*") if p.is_file()]
write(H / f"{NAME}-{V}-project-archive.zip", src)
