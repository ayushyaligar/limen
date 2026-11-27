"""Jigsaw world map for the Limen 'Puzzle' theme (1200x760).

Real land shapes (world-atlas), dark mottled 'camo' land on a grainy sage ground,
jigsaw piece lines over the land, and highlighted pieces:
orange = shortlisted countries, cream = home, sage gaps = missing pieces (skill gaps).
"""
import json
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

random.seed(21)
SS = 2
W, H = 1200, 760
LON0, LON1, LAT0, LAT1 = -132.0, 180.0, 75.0, -46.0
MAP_TOP = 40
CELL = 62  # puzzle cell size (1x px)


def miller(lat):
    return 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(max(-80, min(80, lat)))))


MY0, MY1 = miller(LAT0), miller(LAT1)
MAP_H = W * (MY0 - MY1) / math.radians(LON1 - LON0)

BG = (154, 160, 140)
LAND = [(22, 27, 20), (32, 39, 28), (44, 52, 36)]
LINE = (140, 134, 80)
ORANGE = (201, 122, 58)
CREAM = (232, 224, 204)


def proj(lon, lat, ss=1):
    x = (lon - LON0) / (LON1 - LON0) * W
    y = MAP_TOP + (MY0 - miller(lat)) / (MY0 - MY1) * MAP_H
    return (x * ss, y * ss)


def noise(w, h, cell, seed, blur):
    rnd = random.Random(seed)
    small = Image.new("L", (w // cell + 2, h // cell + 2))
    small.putdata([rnd.randint(0, 255) for _ in range(small.width * small.height)])
    return small.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))


def unwrap(ring):
    out, prev = [], None
    for lon, lat in ring:
        if prev is not None:
            while lon - prev > 180:
                lon -= 360
            while lon - prev < -180:
                lon += 360
        out.append((lon, lat))
        prev = lon
    return out


def rings(g):
    if g["type"] == "Polygon":
        yield from g["coordinates"]
    else:
        for poly in g["coordinates"]:
            yield from poly


# ---------------------------------------------------------------- land mask
land = json.load(open("land.geojson"))
geoms = [f["geometry"] for f in land["features"]] if "features" in land else [land["geometry"]]
mask = Image.new("L", (W * SS, H * SS), 0)
md = ImageDraw.Draw(mask)
for g in geoms:
    for ring in rings(g):
        ring = unwrap(ring)
        for shift in (-360, 0, 360):
            pts = [proj(lon + shift, lat, SS) for lon, lat in ring]
            xs = [p[0] for p in pts]
            if len(pts) > 2 and max(xs) >= 0 and min(xs) <= W * SS:
                md.polygon(pts, fill=255)
band = Image.new("L", mask.size, 0)
ImageDraw.Draw(band).rectangle([0, MAP_TOP * SS, W * SS, (MAP_TOP + MAP_H) * SS], fill=255)
mask = ImageChops.multiply(mask, band)
# distressed print: eat small specks out of the land edges
erode = noise(W * SS, H * SS, 6, 4, 1).point(lambda v: 255 if v > 168 else 0)
edge_zone = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(7)))
mask = ImageChops.subtract(mask, ImageChops.multiply(edge_zone, erode))

# ---------------------------------------------------------------- ground + camo land
img = Image.new("RGB", mask.size, BG)
blot = noise(W * SS, H * SS, 50, 7, 30)
img = Image.composite(Image.new("RGB", mask.size, (142, 148, 128)), img, blot.point(lambda v: max(0, v - 140) * 2))
camo = Image.new("RGB", mask.size, LAND[0])
n1 = noise(W * SS, H * SS, 22, 11, 6).point(lambda v: 255 if v > 140 else 0)
n2 = noise(W * SS, H * SS, 14, 12, 4).point(lambda v: 255 if v > 165 else 0)
camo = Image.composite(Image.new("RGB", mask.size, LAND[1]), camo, n1)
camo = Image.composite(Image.new("RGB", mask.size, LAND[2]), camo, n2)
img = Image.composite(camo, img, mask)


# ---------------------------------------------------------------- jigsaw edges
KNOB = [(0, 0), (0.36, 0), (0.41, 0.05), (0.37, 0.15), (0.38, 0.25), (0.45, 0.31), (0.55, 0.31),
        (0.62, 0.25), (0.63, 0.15), (0.59, 0.05), (0.64, 0), (1, 0)]


def chaikin(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]),
                    (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1])
        pts = out
    return pts


def edge(a, b, sign):
    ax, ay = a
    bx, by = b
    ux, uy = bx - ax, by - ay
    L = math.hypot(ux, uy)
    nx, ny = -uy / L, ux / L
    return chaikin([(ax + ux * u + nx * v * L * sign, ay + uy * u + ny * v * L * sign) for u, v in KNOB])


cols, rows = W // CELL + 2, int(H // CELL) + 2
jit = {(i, j): (i * CELL + random.uniform(-4, 4), j * CELL + random.uniform(-4, 4))
       for i in range(cols + 1) for j in range(rows + 1)}
h_sign = {(i, j): random.choice((-1, 1)) for i in range(cols) for j in range(rows + 1)}
v_sign = {(i, j): random.choice((-1, 1)) for i in range(cols + 1) for j in range(rows)}


def h_edge(i, j):  # top edge of cell (i, j), left -> right
    return edge(jit[(i, j)], jit[(i + 1, j)], h_sign[(i, j)])


def v_edge(i, j):  # left edge of cell (i, j), top -> bottom
    return edge(jit[(i, j)], jit[(i, j + 1)], v_sign[(i, j)])


def piece(i, j):
    top = h_edge(i, j)
    right = v_edge(i + 1, j)
    bottom = list(reversed(h_edge(i, j + 1)))
    left = list(reversed(v_edge(i, j)))
    return [(x * SS, y * SS) for x, y in top + right + bottom + left]


lines = Image.new("L", mask.size, 0)
ld = ImageDraw.Draw(lines)
for i in range(cols):
    for j in range(rows + 1):
        ld.line([(x * SS, y * SS) for x, y in h_edge(i, j)], fill=255, width=int(1.6 * SS))
for i in range(cols + 1):
    for j in range(rows):
        ld.line([(x * SS, y * SS) for x, y in v_edge(i, j)], fill=255, width=int(1.6 * SS))
lines = ImageChops.multiply(lines, mask.filter(ImageFilter.MinFilter(5)))
img = Image.composite(Image.new("RGB", mask.size, LINE), img, lines.point(lambda v: int(v * 0.75)))


# ---------------------------------------------------------------- highlighted pieces
def cell_of(lon, lat):
    x, y = proj(lon, lat)
    return int(x // CELL), int(y // CELL)


places = {
    "germany": (11, 50.5), "canada": (-98, 56), "australia": (140, -28), "uk": (-2, 53.5),
    "india": (78.5, 21.5), "brazil": (-52, -10), "china": (100, 36),
}
cells = {k: cell_of(*v) for k, v in places.items()}
fills = {"germany": ORANGE, "canada": ORANGE, "australia": ORANGE, "india": CREAM}
gaps = ["brazil", "china"]

d = ImageDraw.Draw(img, "RGBA")
for k in gaps:  # missing pieces: ground colour with an inner shadow line
    poly = piece(*cells[k])
    d.polygon([(x + 3 * SS, y + 4 * SS) for x, y in poly], fill=(10, 12, 8, 120))
    d.polygon(poly, fill=BG + (255,))
for k, col in fills.items():
    poly = piece(*cells[k])
    d.polygon([(x + 3 * SS, y + 4 * SS) for x, y in poly], fill=(10, 12, 8, 110))
    d.polygon(poly, fill=col + (255,))

# arch (the Limen doorway) inside the destination piece
ci, cj = cells["germany"]
cx, cy = ((ci + 0.5) * CELL + 2) * SS, ((cj + 0.5) * CELL + 3) * SS
aw, ah = 11 * SS, 18 * SS
d.rectangle([cx - aw, cy - ah + aw, cx + aw, cy + ah], fill=(22, 27, 20, 255))
d.ellipse([cx - aw, cy - ah, cx + aw, cy - ah + 2 * aw], fill=(22, 27, 20, 255))
d.rectangle([cx - 2 * SS, cy + ah - 6 * SS, cx + 2 * SS, cy + ah], fill=ORANGE + (255,))

# ---------------------------------------------------------------- grain + output
img = img.resize((W, H), Image.LANCZOS)
px = img.load()
for y in range(H):
    for x in range(W):
        n = random.randint(-9, 9)
        r, g, b = px[x, y]
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
img.save("/home/claude/mapgen/puzzle.jpg", quality=88)

labels = {
    "north_america": (-104, 47), "south_america": (-62, -4), "europe": (16, 57), "africa": (19, 6),
    "asia": (92, 54), "australia_l": (133, -22), "atlantic": (-38, 30), "pacific_e": (-128, 8),
    "indian": (78, -22), "arctic": (5, 76), "pacific_w": (160, 16),
}
out = {k: [round(v) for v in proj(*p)] for k, p in labels.items()}
out.update({"cell_" + k: [c[0] * CELL, c[1] * CELL] for k, c in cells.items()})
print(json.dumps(out))
