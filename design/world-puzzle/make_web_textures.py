"""Textures for the live World Puzzle map (apps/web/public/map/).

camo.webp  dark mottled land, same recipe as make_puzzle.py, sized to the
           map's 1000x525 coordinate space at 2x. The SVG clips it to land.
grain.png  small tileable noise, laid over the whole map at low opacity.

Run from the repo root:  python design/world-puzzle/make_web_textures.py
"""

import random
from pathlib import Path

from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parents[2] / "apps" / "web" / "public" / "map"
W, H = 2000, 1050  # 2x the map's coordinate space
LAND = [(22, 27, 20), (32, 39, 28), (44, 52, 36)]


def noise(w: int, h: int, cell: int, seed: int, blur: float) -> Image.Image:
    rnd = random.Random(seed)
    small = Image.new("L", (w // cell + 2, h // cell + 2))
    small.putdata([rnd.randint(0, 255) for _ in range(small.width * small.height)])
    return small.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))


def camo() -> Image.Image:
    img = Image.new("RGB", (W, H), LAND[0])
    blobs1 = noise(W, H, 22, 11, 6).point(lambda v: 255 if v > 140 else 0)
    blobs2 = noise(W, H, 14, 12, 4).point(lambda v: 255 if v > 165 else 0)
    img = Image.composite(Image.new("RGB", (W, H), LAND[1]), img, blobs1)
    return Image.composite(Image.new("RGB", (W, H), LAND[2]), img, blobs2)


def grain(size: int = 256) -> Image.Image:
    rnd = random.Random(3)
    img = Image.new("L", (size, size))
    img.putdata([128 + rnd.randint(-40, 40) for _ in range(size * size)])
    return img


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    camo().save(OUT / "camo.webp", quality=70, method=6)
    grain().save(OUT / "grain.png", optimize=True)
    for f in sorted(OUT.iterdir()):
        print(f.name, f.stat().st_size)
