"""Ve hinh minh hoa assets/thread.png (tu thiet ke). Can Pillow: python tools/draw_thread.py"""
import os
from PIL import Image, ImageDraw, ImageFont

S = 3  # ve lon roi thu nho cho min
W, H = 360, 230
img = Image.new("RGB", (W * S, H * S), "white")
d = ImageDraw.Draw(img)
BLUE, BLACK = (20, 90, 180), (30, 30, 30)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", 12 * S)
except OSError:
    font = ImageFont.truetype("arial.ttf", 12 * S)


def line(*p, fill=BLACK, width=1):
    d.line([v * S for v in p], fill=fill, width=width * S)


def text(x, y, s, fill=BLACK):
    d.text((x * S, y * S), s, font=font, fill=fill, anchor="mm")


def arrow(x0, y0, x1, y1):
    """Duong kich thuoc co mui ten hai dau (ngang hoac dung)."""
    line(x0, y0, x1, y1, fill=BLUE)
    for x, y, ox, oy in ((x0, y0, x1, y1), (x1, y1, x0, y0)):
        ux = (ox > x) - (ox < x)
        uy = (oy > y) - (oy < y)
        d.polygon([(x * S, y * S), ((x + 6 * ux + 3 * uy) * S, (y + 6 * uy + 3 * ux) * S),
                   ((x + 6 * ux - 3 * uy) * S, (y + 6 * uy - 3 * ux) * S)], fill=BLUE)


# mat cat doc truc ren: dinh (major) va day (minor)
left, pitch, n = 80, 30, 6
top_major, top_minor, bot_minor, bot_major = 55, 75, 165, 185
right = left + pitch * n
top, bottom = [], []
for i in range(n):
    x = left + i * pitch
    top += [(x, top_minor), (x + pitch / 2, top_major)]
    bottom += [(x, bot_major), (x + pitch / 2, bot_minor)]
top.append((right, top_minor))
bottom.append((right, bot_major))
outline = top + bottom[::-1]
d.polygon([(x * S, y * S) for x, y in outline], fill=(215, 220, 228), outline=BLACK, width=2 * S)
for i in range(n + 1):  # suon ren noi hai phia
    x = left + i * pitch
    line(x, top_minor, x + (0 if i == n else pitch / 2), bot_minor if i < n else bot_major,
         fill=(150, 155, 165))
for x in range(30, 330, 14):  # duong tam
    line(x, 120, min(x + 9, 330), 120, fill=(120, 120, 120))

# Pitch
x0, x1 = left + pitch * 2.5, left + pitch * 3.5
line(x0, top_major - 3, x0, 25, fill=BLUE)
line(x1, top_major - 3, x1, 25, fill=BLUE)
arrow(x0, 30, x1, 30)
text((x0 + x1) / 2, 15, "Pitch", BLUE)
# Depth
line(left - 25, top_major, left + pitch / 2, top_major, fill=BLUE)
line(left - 25, top_minor, left, top_minor, fill=BLUE)
arrow(left - 18, top_major, left - 18, top_minor)
text(40, 40, "Depth", BLUE)
# Major va Minor diameter
line(right - pitch / 2, top_major, 340, top_major, fill=BLUE)
line(right - pitch / 2, bot_major, 340, bot_major, fill=BLUE)
arrow(332, top_major, 332, bot_major)
text(303, 200, "Major dia.", BLUE)
line(30, top_minor, left, top_minor, fill=BLUE)
line(30, bot_minor, left + pitch / 2, bot_minor, fill=BLUE)
arrow(38, top_minor, 38, bot_minor)
text(45, 200, "Minor dia.", BLUE)
text(180, 217, "Depth = (Major - Minor) / 2")

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "thread.png")
img.resize((W, H), Image.LANCZOS).save(out)
