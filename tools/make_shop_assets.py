"""One-off generator for the shop card images in resources/: the hand-inked frames and the empty gold nugget.

The app only loads these PNGs (see config.SHOP_FRAME_PATHS and config.PRICE_BADGE_PATH), so you can also
replace them with your own artwork. Re-run this script only to regenerate them:

    .venv/Scripts/python tools/make_shop_assets.py

The frames are made at ASSET_DPI (higher than the export DPI, so they stay sharp when scaled) and drawn at
SUPERSAMPLE x that size first for smooth edges.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config  # noqa: E402  (needs the src/ path above)

ASSET_DPI = 600
SUPERSAMPLE = 2

# Frame look
PAPER_COLOR = (251, 248, 240)
FRAME_INSET = 0.045  # frame distance from the card edge, relative to the card width
FRAME_RADIUS = 0.08  # frame corner radius, relative to the card width
FRAME_WIDTH = 0.013  # average ink stroke width, relative to the card width
FRAME_SEED = 7  # change for a differently shaped (but still hand-drawn looking) frame

# Gold nugget
BADGE_SIZE = 512  # px
BADGE_GOLD = ((255, 218, 96), (214, 148, 28))  # top and bottom of the gold gradient
BADGE_OUTLINE = (66, 42, 10)
BADGE_SEED = 3


def main():
    size = (round(config.CARD_WIDTH_MM * ASSET_DPI / 25.4), round(config.CARD_HEIGHT_MM * ASSET_DPI / 25.4))
    for name, path in config.SHOP_FRAME_PATHS.items():
        shop_face(config.SHOP_FRAME_COLORS[name], size).save(path, dpi=(ASSET_DPI, ASSET_DPI))
        print("wrote", path)
    price_badge().save(config.PRICE_BADGE_PATH)
    print("wrote", config.PRICE_BADGE_PATH)


def shop_face(color, size):
    """Blank shop card face: cream paper inside a rough ink frame, white outside it."""
    big = (size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE)
    face = Image.new("RGBA", big, (255, 255, 255, 255))

    # Paper: cream, with a faint grain
    inset = FRAME_INSET * big[0]
    radius = FRAME_RADIUS * big[0]
    paper = Image.new("RGBA", big, PAPER_COLOR + (255,))
    grain = Image.effect_noise((big[0] // 4, big[1] // 4), 22).resize(big, Image.BICUBIC)
    paper = Image.blend(paper, Image.merge("RGBA", (grain, grain, grain, Image.new("L", big, 255))), 0.035)
    paper_mask = Image.new("L", big, 0)
    ImageDraw.Draw(paper_mask).rounded_rectangle((inset, inset, big[0] - inset, big[1] - inset), radius=radius,
                                                 fill=255)
    face.paste(paper, (0, 0), paper_mask)

    # Ink frame: a brush stroke of varying width that wobbles around the rounded rectangle
    ink = Image.new("L", big, 0)
    draw = ImageDraw.Draw(ink)
    rng = random.Random(FRAME_SEED)
    stroke = FRAME_WIDTH * big[0]
    step = max(1, big[0] // 1000)
    thickness, wobble, sketch = _noise(rng), _noise(rng), _noise(rng)
    path = list(_rounded_rect_path(inset, inset, big[0] - inset, big[1] - inset, radius, step))
    for i, (x, y, nx, ny) in enumerate(path):
        t = i / len(path)
        r = stroke / 2 * max(0.3, 1 + 0.7 * thickness(t))
        offset = stroke * 0.45 * wobble(t)
        cx, cy = x + nx * offset, y + ny * offset
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        if sketch(t) > 0.35:  # a thinner second line in places, as if the frame was sketched twice
            r2 = stroke * 0.18
            sx, sy = cx - nx * stroke * 0.95, cy - ny * stroke * 0.95
            draw.ellipse((sx - r2, sy - r2, sx + r2, sy + r2), fill=200)
    for _ in range(len(path) // 6):  # dry-brush speckles just outside the stroke
        x, y, nx, ny = path[rng.randrange(len(path))]
        distance = stroke * (0.6 + rng.random() * 0.9)
        r = stroke * rng.uniform(0.06, 0.2)
        sx, sy = x + nx * distance, y + ny * distance
        draw.ellipse((sx - r, sy - r, sx + r, sy + r), fill=rng.randrange(120, 256))
    ink = ink.filter(ImageFilter.GaussianBlur(SUPERSAMPLE * 0.5))
    face.paste(Image.new("RGBA", big, tuple(color) + (255,)), (0, 0), ink)
    return face.resize(size, Image.LANCZOS).convert("RGB")


def price_badge():
    """Empty gold nugget (transparent background); the app draws the price on it."""
    size = BADGE_SIZE * SUPERSAMPLE
    half = size / 2
    outline = size * 0.055
    radius = half - outline

    # Nugget outline: a squarish blob with lumpy edges
    rng = random.Random(BADGE_SEED)
    phases = [rng.uniform(0, math.tau) for _ in range(3)]
    points = []
    for i in range(240):
        angle = math.tau * i / 240
        square = (abs(math.cos(angle)) ** 3 + abs(math.sin(angle)) ** 3) ** (-1 / 3)  # superellipse
        lump = 1 + 0.045 * math.sin(3 * angle + phases[0]) + 0.03 * math.sin(5 * angle + phases[1]) \
            + 0.02 * math.sin(8 * angle + phases[2])
        r = radius * 0.86 * square * lump
        points.append((half + r * math.cos(angle), half + r * math.sin(angle)))

    badge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    shape = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shape).polygon(points, fill=255)
    top, bottom = BADGE_GOLD
    gradient = Image.new("RGBA", (1, size))
    for y in range(size):
        k = y / (size - 1)
        gradient.putpixel((0, y), tuple(round(a + (b - a) * k) for a, b in zip(top, bottom)) + (255,))
    badge.paste(gradient.resize((size, size)), (0, 0), shape)

    # Shine in the upper left
    shine = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shine).ellipse((size * 0.2, size * 0.16, size * 0.5, size * 0.34), fill=120)
    shine = Image.composite(shine.filter(ImageFilter.GaussianBlur(size * 0.04)), Image.new("L", (size, size), 0),
                            shape)
    badge.paste(Image.new("RGBA", (size, size), (255, 250, 225, 255)), (0, 0), shine)
    ImageDraw.Draw(badge).line(points + [points[0]], fill=BADGE_OUTLINE + (255,), width=round(outline),
                               joint="curve")
    return badge.resize((BADGE_SIZE, BADGE_SIZE), Image.LANCZOS)


def _noise(rng):
    """Smooth 1D noise on [0, 1) that wraps around (so the frame closes seamlessly), roughly in [-1, 1]."""
    waves = [(f, rng.uniform(0, math.tau), a) for f, a in ((3, 0.5), (7, 0.3), (17, 0.2), (41, 0.12), (89, 0.08))]
    total = sum(a for _, _, a in waves)
    return lambda t: sum(a * math.sin(math.tau * f * t + phase) for f, phase, a in waves) / total


def _rounded_rect_path(x0, y0, x1, y1, r, step):
    """Points (x, y, outward normal x, normal y) every ~`step` px around a rounded rectangle, clockwise."""
    corners = ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180))
    edges = (((x0 + r, y0), (x1 - r, y0), (0, -1)), ((x1, y0 + r), (x1, y1 - r), (1, 0)),
             ((x1 - r, y1), (x0 + r, y1), (0, 1)), ((x0, y1 - r), (x0, y0 + r), (-1, 0)))
    for (start, end, normal), (cx, cy, start_angle) in zip(edges, corners):
        length = math.dist(start, end)
        for i in range(max(1, int(length / step))):
            k = i * step / length
            yield start[0] + (end[0] - start[0]) * k, start[1] + (end[1] - start[1]) * k, normal[0], normal[1]
        arc_steps = max(1, int(math.pi / 2 * r / step))
        for i in range(arc_steps):
            angle = math.radians(start_angle + 90 * i / arc_steps)
            yield cx + r * math.cos(angle), cy + r * math.sin(angle), math.cos(angle), math.sin(angle)


if __name__ == "__main__":
    main()
