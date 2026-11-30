# -*- coding: utf-8 -*-
"""İDDA.AI için neon logo/ikon üretir."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 512
out = Path(__file__).with_name("iddaa_ai.ico")

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

# Neon arka plan (diyagonal gradyan)
grad = Image.new("RGBA", (S, S))
px = grad.load()
c1, c2 = (51, 230, 200), (124, 108, 255)
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S)
        px[x, y] = tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)) + (255,)

mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((34, 34, S - 34, S - 34), radius=110, fill=255)
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
glow.paste(grad, (0, 0), mask)
glow = glow.filter(ImageFilter.GaussianBlur(26))
img.alpha_composite(glow)
img.paste(grad, (0, 0), mask)

# Koyu iç panel
d = ImageDraw.Draw(img)
d.rounded_rectangle((78, 78, S - 78, S - 78), radius=86, fill=(9, 14, 30, 255))
d.rounded_rectangle((78, 78, S - 78, S - 78), radius=86,
                    outline=(255, 255, 255, 45), width=3)

# İçshine çizgiler
for i in range(5):
    y = 118 + i * 12
    d.rounded_rectangle((120, y, 392, y + 3), radius=2,
                        fill=(51, 230, 200, 40 - i * 6))

# Yazı
font_path = r"C:\Windows\Fonts\segoeuib.ttf"
try:
    font = ImageFont.truetype(font_path, 196)
except Exception:
    font = ImageFont.load_default()
text = "İA"
box = d.textbbox((0, 0), text, font=font)
w, h = box[2] - box[0], box[3] - box[1]
d.text(((S - w) / 2 - box[0], (S - h) / 2 - box[1] - 12), text,
       font=font, fill=(235, 250, 255, 255))

# İnce neon alt çizgi
d.rounded_rectangle((160, 388, 352, 396), radius=4, fill=(51, 230, 200, 220))

img.save(out, format="ICO",
         sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print(out, out.stat().st_size)
