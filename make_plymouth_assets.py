#!/usr/bin/env python3
"""Genera le immagini dello splash di avvio (orbita neon e barra di avanzamento).

Uso: make_plymouth_assets.py CARTELLA_DI_DESTINAZIONE
Serve Pillow (python3-pil).
"""
import math
import os
import sys

from PIL import Image, ImageDraw


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_orb(path, size=360):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    c = size / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d >= 1:
                continue
            if d < 0.2:
                t = d / 0.2
                r, g, b = lerp((191, 244, 255), (58, 91, 255), t)
                a = 255
            else:
                r, g, b = lerp((58, 91, 255), (154, 61, 255), min((d - 0.2) / 0.5, 1))
                a = int(255 * 0.85 * max(0.0, 1 - (d - 0.2) / 0.8) ** 2.4)
            # anello sottile
            ring = abs(d - 0.82)
            if ring < 0.014:
                k = 1 - ring / 0.014
                r = int(r * (1 - k) + 49 * k)
                g = int(g * (1 - k) + 214 * k)
                b = int(b * (1 - k) + 255 * k)
                a = max(a, int(210 * k))
            px[x, y] = (r, g, b, a)
    img.save(path)


def make_bars(out, width=320, height=6):
    bg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(bg).rounded_rectangle(
        (0, 0, width - 1, height - 1), radius=height // 2, fill=(255, 255, 255, 40)
    )
    bg.save(os.path.join(out, "bar-bg.png"))

    fill = Image.new("RGBA", (width, height))
    px = fill.load()
    for x in range(width):
        r, g, b = lerp((49, 214, 255), (154, 61, 255), x / (width - 1))
        for y in range(height):
            px[x, y] = (r, g, b, 255)
    fill.save(os.path.join(out, "bar-fill.png"))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    make_orb(os.path.join(out, "orb.png"))
    make_bars(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
