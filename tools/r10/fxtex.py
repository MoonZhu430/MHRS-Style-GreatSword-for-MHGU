"""Rise effect files, read directly: names, textures, and a contact sheet of the textures.
    python tools/r10/fxtex.py out.png name...      (name below vfx/editor, without .efx)"""
import re, struct, sys
from pathlib import Path
from PIL import Image, ImageDraw
STM = Path("G:/natives/STM")
BC = {0x47: ("bcn", 1, 8), 0x48: ("bcn", 1, 8), 0x4D: ("bcn", 3, 16), 0x4E: ("bcn", 3, 16), 0x50: ("bcn", 4, 8), 0x53: ("bcn", 5, 16), 0x62: ("bcn", 7, 16), 0x63: ("bcn", 7, 16)}
def wide(d): return list(dict.fromkeys(m[0].decode("utf-16le") for m in re.finditer(rb"(?:[\x20-\x7e]\x00){6,}", d)))
def tex(path):
    big = STM / "streaming" / (path + ".28"); f = big if big.exists() else STM / (path + ".28"); r = f.read_bytes()
    w, h = struct.unpack_from("<2H", r, 8); fmt, = struct.unpack_from("<I", r, 16); off, pitch, size = struct.unpack_from("<QII", r, 40)
    if fmt not in BC: return None, (w, h, hex(fmt))
    n, v, b = BC[fmt]; row = (w + 3) // 4 * b
    im = Image.frombytes("L" if v == 4 else "RGB" if v == 5 else "RGBA", (w, h), b"".join(r[off + pitch * y:off + pitch * y + row] for y in range((h + 3) // 4)), n, v)
    return im, (w, h, hex(fmt))
if __name__ == "__main__":
    tiles, seen = [], set()
    for n in sys.argv[2:]:
        d = (STM / "vfx/editor" / (n + ".efx.2818730")).read_bytes()
        names = [m[0].decode("utf8", "ignore") for m in re.finditer(rb"(?:[\x20-\x7e]|[\xe3-\xe9][\x80-\xbf]{2}){3,}", d[:400])]
        s = wide(d); print("##", n, len(d), names[:14]); print("    ", [x.split("/")[-1] for x in s if "/" in x])
        for u in s:
            if not u.endswith(".uvs") or u in seen: continue
            seen.add(u); f = STM / (u + ".7")
            if not f.exists(): print("     no", u); continue
            for t in wide(f.read_bytes()):
                if t.endswith(".tex"):
                    try: im, info = tex(t)
                    except Exception as e: print("     ", t, "ERR", e); continue
                    print("     ", u.split("/")[-1], "->", t.split("/")[-1], info)
                    if im: im.thumbnail((250, 250)); tiles.append((u.split("/")[-1], im))
    W = 6; sheet = Image.new("RGB", (260 * W, 280 * ((len(tiles) + W - 1) // W or 1)), (40, 40, 40)); q = ImageDraw.Draw(sheet)
    for i, (n, im) in enumerate(tiles):
        x, y = 260 * (i % W), 280 * (i // W); q.text((x + 4, y + 2), n, fill=(255, 255, 0)); sheet.paste(im.convert("RGB"), (x + 4, y + 18))
    sheet.save(sys.argv[1])
