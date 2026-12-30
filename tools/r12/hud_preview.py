"""Draw what the plugin's HUD code asks ImGui for, over a flat green, at 1080p.
    python tools/r12/hud_preview.py out.png"""
import sys, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r4"))
import sim_driver as d
s = d.Sim(); d.wr_hud(s)
W, H = d.HUD_WH; sheet = Image.frombytes("RGBA", (W, H), bytes(s.u.mem_read(d.HUD_PIX, W * H * 4)))
rgba = lambda c: (c & 255, c >> 8 & 255, c >> 16 & 255, c >> 24)
shots = list(s.shots.items()); out = Image.new("RGBA", (1000, 330 * len(shots)))
for i, (name, gfx) in enumerate(shots):
    im = Image.new("RGBA", (1920, 1080), (110, 140, 60, 255))
    for kind, f, c, t in gfx:
        lay = Image.new("RGBA", im.size); q = ImageDraw.Draw(lay)
        if kind == "image":
            art = sheet.crop((round(f[4] * W), round(f[5] * H), round(f[6] * W), round(f[7] * H))).resize((max(1, round(f[2] - f[0])), max(1, round(f[3] - f[1]))), Image.BILINEAR)
            tint = Image.new("RGBA", art.size, rgba(c)); art = __import__("PIL.ImageChops", fromlist=["x"]).multiply(art, tint); lay.paste(art, (round(f[0]), round(f[1])))
        elif kind == "rect": q.rounded_rectangle(f[:4], f[4], fill=rgba(c))
        elif kind == "text": q.text((f[1], f[2]), t, font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", round(f[0] * .82)), fill=rgba(c))
        elif kind == "disc": q.ellipse((f[0] - f[2], f[1] - f[2], f[0] + f[2], f[1] + f[2]), fill=rgba(c))
        else: q.polygon([(f[0], f[1]), (f[2], f[3]), (f[4], f[5])], fill=rgba(c))
        im.alpha_composite(lay)
    out.paste(im.crop((460, 750, 1460, 1080)), (0, 330 * i))
out.convert("RGB").save(sys.argv[1])
