#!/usr/bin/env python3
"""Genera le immagini di Celestite OS per l'installer e per il menu di avvio.

Uso: make_installer_assets.py CARTELLA_includes.installer CARTELLA_bootloaders
  - scrive usr/share/graphics/logo_installer.png nell'installer
  - sostituisce ogni splash.png / background.png dei bootloader con lo sfondo Celestite
Serve Pillow (python3-pil).
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
FONTS_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def gradient_text(img, xy, text, fnt, c1=(79, 231, 255), c2=(155, 92, 255), glow=True):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=fnt, fill=255)
    x0, y0, x1, y1 = mask.getbbox()
    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gp = grad.load()
    for x in range(x0, x1):
        t = (x - x0) / max(1, x1 - x0)
        col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)) + (255,)
        for y in range(y0, y1):
            gp[x, y] = col
    if glow:
        halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
        halo.paste((90, 120, 255, 255), mask=mask.filter(ImageFilter.GaussianBlur(max(3, (y1 - y0) // 6))))
        img.alpha_composite(halo)
    img.alpha_composite(Image.composite(grad, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask))


def make_logo(path):
    img = Image.new("RGBA", (520, 120), (0, 0, 0, 0))
    gradient_text(img, (10, 22), "Celestite OS", font(FONTS, 62))
    ImageDraw.Draw(img).text((14, 92), "by Vistrix", font=font(FONTS_REG, 18), fill=(190, 200, 255, 255))
    img.save(path)


def make_background(path, size):
    w, h = size
    img = Image.new("RGBA", size, (2, 2, 12, 255))
    px = img.load()
    for y in range(h):
        for x in range(w):
            d1 = math.hypot((x - w * 0.9) / w, (y - h * 0.8) / h)
            d2 = math.hypot((x - w * 0.05) / w, (y - h * 1.0) / h)
            a = max(0.0, 1 - d1 / 0.7) ** 2
            b = max(0.0, 1 - d2 / 0.6) ** 2
            base = (4 + 6 * y / h, 5 + 8 * y / h, 30 + 30 * y / h)
            r = base[0] + 20 * a + 55 * b
            g = base[1] + 50 * a + 10 * b
            bl = base[2] + 190 * a + 120 * b
            px[x, y] = (min(255, int(r)), min(255, int(g)), min(255, int(bl)), 255)
    big = max(18, h // 9)
    f = font(FONTS, big)
    tw = ImageDraw.Draw(img).textlength("Celestite OS", font=f)
    gradient_text(img, (int((w - tw) / 2), int(h * 0.22)), "Celestite OS", f)
    f2 = font(FONTS_REG, max(10, h // 32))
    tw2 = ImageDraw.Draw(img).textlength("by Vistrix", font=f2)
    ImageDraw.Draw(img).text((int((w - tw2) / 2), int(h * 0.22 + big * 1.35)), "by Vistrix", font=f2, fill=(190, 200, 255, 255))
    img.convert("RGB").save(path)


def main():
    inst, boot = sys.argv[1], sys.argv[2]
    gdir = os.path.join(inst, "usr", "share", "graphics")
    os.makedirs(gdir, exist_ok=True)
    make_logo(os.path.join(gdir, "logo_installer.png"))
    n = 0
    for root, _dirs, files in os.walk(boot):
        for name in files:
            if name in ("splash.png", "background.png"):
                p = os.path.join(root, name)
                try:
                    with Image.open(p) as im:
                        size = im.size
                except OSError:
                    continue
                make_background(p, size)
                n += 1
    print("immagini del menu di avvio sostituite:", n)


if __name__ == "__main__":
    main()
