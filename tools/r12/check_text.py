"""Every Chinese string of the style menu: letters in GU's own font, and the
descriptions inside the panel (5 lines, 586 px at 22 px a letter)."""
import re, struct
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
src = (ROOT / "plugin/src/style.inc").read_text(encoding="utf-8")
src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
font = Path("H:/Windows-MHGUXX-Relink/data/romfs/nativeNX/chS/GUI/02_common/font/font_festa.gfd").read_bytes()
n, = struct.unpack_from("<I", font, 28)
cells = {chr(c): (d & 4095, w) for c, _, d, w, _ in struct.iter_unpack("<5I", font[len(font) - 20 * n:])}
bad = seen = 0
for m in re.finditer(r'"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*', src):
    text = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m[0])).replace("\\n", "\n")
    if not re.search("[\u4e00-\u9fff]", text): continue
    seen += 1; lines = text.split("\n")
    lost = {c for c in text if c not in cells and c not in "\n "}
    wide = max(sum(22 if ord(c) > 255 else 12 for c in l) for l in lines)
    if lost or len(lines) > 5 or wide > 586: bad += 1; print("BAD", lost, len(lines), wide, repr(text))
print("strings", seen, "bad", bad); raise SystemExit(bool(bad))
