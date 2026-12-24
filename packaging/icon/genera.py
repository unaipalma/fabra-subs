"""Genera les propostes d'icona (A, B, C). La triada és la B: icon-1024.png, fabra-subs.ico i fabra-subs.icns en surten."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFilter, ImageChops
S = 1024

def squircle_mask(s=S, r=0.225):
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * r), fill=255)
    return m

def vgrad(c1, c2, s=S, diag=True):
    img = Image.new("RGB", (s, s))
    px = img.load()
    for y in range(s):
        for x in range(0, s):
            t = ((x + y) / (2 * s)) if diag else y / s
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return img

def bar(d, x0, y0, x1, h, fill):
    d.rounded_rectangle([x0, y0, x1, y0 + h], radius=h // 2, fill=fill)

def finish(img, name):
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(img, (0, 0), squircle_mask())
    out.save(Path(__file__).with_name(f"{name}.png"))
    return out

# A · bombolla amb subtítols
def icon_a():
    img = vgrad((40, 110, 255), (8, 40, 160))
    glow = Image.new("RGB", (S, S), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-200, -300, 800, 500], fill=(70, 140, 255))
    img = ImageChops.screen(img, glow.filter(ImageFilter.GaussianBlur(160)).point(lambda v: v // 3))
    d = ImageDraw.Draw(img)
    # bombolla
    d.rounded_rectangle([170, 230, 854, 700], radius=150, fill=(255, 255, 255))
    d.polygon([(300, 680), (300, 840), (470, 690)], fill=(255, 255, 255))
    bar(d, 280, 380, 744, 86, (20, 70, 210))
    bar(d, 280, 520, 600, 86, (90, 150, 255))
    return finish(img, "A")

# B · pantalla amb subtítols
def icon_b():
    img = vgrad((14, 18, 32), (4, 6, 14), diag=False)
    flow = Image.new("RGB", (S, S), (0, 0, 0))
    fd = ImageDraw.Draw(flow)
    for k in range(5):
        pts = [(x, 330 + 70 * math.sin(x / 170 + k * 0.6) - k * 38) for x in range(-20, S + 40, 16)]
        fd.line(pts, fill=(40 + 30 * k, 110 + 25 * k, 255), width=26 - 3 * k)
    img = ImageChops.screen(img, flow.filter(ImageFilter.GaussianBlur(30)))
    img = ImageChops.screen(img, flow.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.8)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([6, 6, S - 7, S - 7], radius=int(S * 0.22), outline=(45, 100, 220), width=14)
    bar(d, 170, 640, 854, 96, (255, 255, 255))
    bar(d, 290, 785, 734, 96, (255, 255, 255))
    return finish(img, "B")

# C · ona que es torna text
def icon_c():
    img = vgrad((30, 95, 245), (10, 30, 120))
    d = ImageDraw.Draw(img)
    y = 430
    pts = []
    for x in range(150, 520, 4):
        t = (x - 150) / 370
        amp = 150 * (1 - t) ** 1.3
        pts.append((x, y + amp * math.sin(t * 5.2 * math.pi)))
    pts = []
    for i in range(1200):
        x = 150 + 340 * i / 1199
        t = (x - 150) / 340
        amp = 140 * (1 - t) ** 1.6
        pts.append((x, y + amp * math.sin(t * 4.5 * math.pi)))
    for (px_, py_) in pts:
        d.ellipse([px_ - 34, py_ - 34, px_ + 34, py_ + 34], fill=(255, 255, 255))
    bar(d, 470, y - 34, 874, 68, (255, 255, 255))
    bar(d, 150, 620, 874, 74, (150, 190, 255))
    bar(d, 150, 760, 640, 74, (150, 190, 255))
    return finish(img, "C")

icons = {"A": icon_a(), "B": icon_b(), "C": icon_c()}
names = {"A": "A · Bombolla", "B": "B · Pantalla", "C": "C · De la veu al text"}

from PIL import ImageFont
def font(sz):
    for f in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        try: return ImageFont.truetype(f, sz)
        except OSError: pass
    return ImageFont.load_default()

W, H = 1500, 1020
sheet = Image.new("RGB", (W, H), (245, 245, 247))
dark = Image.new("RGB", (W, 300), (30, 30, 34))
sheet.paste(dark, (0, 720))
d = ImageDraw.Draw(sheet)
for i, k in enumerate("ABC"):
    x0 = 60 + i * 480
    ic = icons[k]
    big = ic.resize((360, 360), Image.LANCZOS)
    sheet.paste(big, (x0 + 30, 60), big)
    d.text((x0 + 30, 450), names[k], fill=(20, 20, 24), font=font(30))
    xs = x0 + 30
    for sz in (64, 32, 24, 16):
        sm = ic.resize((sz, sz), Image.LANCZOS)
        sheet.paste(sm, (xs, 560 + (64 - sz)), sm)
        sheet.paste(sm, (xs, 780 + (64 - sz)), sm)
        d.text((xs, 640), f"{sz}", fill=(110, 110, 120), font=font(18))
        xs += sz + 40
    # simulació barra de tasques a 16 i 24 px x2 (com es veu en pantalla)
    for j, sz in enumerate((16, 24)):
        sm = ic.resize((sz, sz), Image.LANCZOS).resize((sz * 3, sz * 3), Image.NEAREST)
        sheet.paste(sm, (x0 + 30 + j * 110, 880), sm)
d.text((60, 735), "Sobre fons fosc (barra de tasques de Windows en mode fosc)  ·  a sota: 16 i 24 px ampliats 3×", fill=(200, 200, 210), font=font(20))
sheet.save(Path(__file__).with_name("propostes.png"))
