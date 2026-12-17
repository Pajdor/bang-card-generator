"""Images for the inline symbols in descriptions (suits and rule symbols). Pillow only, no GUI code.

Most rule symbols are image files (config.SYMBOLS); the "draw!" check card, hand cards, cube and divider
are drawn here so they stay sharp at any size.
"""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

import config
import richtext

DRAW_HEIGHT = 240  # px: drawn symbols are made at this height, then scaled down
CARD_ASPECT = 0.72  # width / height of the small card in [check] and [card]
DIVIDER_ASPECT = 25  # width / height of [divider]
INK = (0, 0, 0, 255)


FIXED_HEIGHTS = {"cube": "CUBE_SYMBOL_HEIGHT"}  # config names
MAX_TALL_FACTOR = 1.25  # tall symbols (e.g. [draw]) grow at most this much taller than a square one


def block_height(name: str, value: str | None, width: float) -> int:
    """Pixel height for a block symbol (e.g. [divider]) that should be `width` px wide."""
    image = symbol_image(name, value)
    return max(1, round(width * image.height / image.width))


def symbol_height(name: str, value: str | None, font_size: float, bold: bool = False) -> int:
    """Pixel height for an inline symbol next to text of `font_size` (block symbols: see block_height).

    Rule symbols are sized by area, not height, so a wide hat and a round target look about equally big:
    a square symbol is config.SYMBOL_HEIGHT x font size tall, wider ones are lower, taller ones are higher.
    Bold symbols are config.BOLD_SYMBOL_SCALE times bigger.
    """
    if bold:
        font_size *= config.BOLD_SYMBOL_SCALE
    if name in richtext.SUITS:
        return max(1, round(font_size * config.SUIT_SYMBOL_HEIGHT))
    if name in FIXED_HEIGHTS:
        return max(1, round(font_size * getattr(config, FIXED_HEIGHTS[name])))
    if name in ("check", "card"):
        aspect = CARD_ASPECT  # a fan of cards keeps the size of a single card
    else:
        image = symbol_image(name, value)
        aspect = image.width / image.height
    # Exponent 0.5 would keep areas equal; wide symbols still looked bigger, so they shrink a little more
    factor = min(MAX_TALL_FACTOR, 1 / aspect ** (0.5 if aspect < 1 else 0.75))
    return max(1, round(font_size * config.SYMBOL_HEIGHT * factor))


@lru_cache(maxsize=64)
def symbol_image(name: str, value: str | None = None) -> Image.Image:
    """Full-resolution RGBA image of a symbol (value as in richtext.Symbol). Do not modify it."""
    if name in richtext.SUITS:
        return _suit(name)
    if name == "check":
        suit, card_range = richtext.parse_check(value or "hearts")
        return _check_card(suit, card_range)
    if name == "card":
        return _hand_cards(int(value or 1))
    if name == "cube":
        return _cube()
    if name == "divider":
        if value == "timer":  # extracted from a printed card, see config.TIMER_DIVIDER_PATH
            return Image.open(config.TIMER_DIVIDER_PATH).convert("RGBA")
        return _divider()
    image = Image.open(config.SYMBOLS[name]).convert("RGBA")
    if name == "distance" and value is not None:
        _draw_number(image, value)
    return image


@lru_cache(maxsize=256)
def scaled_symbol(name: str, value: str | None, height: int) -> Image.Image:
    """Symbol image resized to `height`, keeping its aspect ratio. Do not modify it."""
    image = symbol_image(name, value)
    width = max(1, round(image.width * height / image.height))
    return image.resize((width, height), Image.LANCZOS)


def _suit(name):
    return Image.open(config.SUITS[richtext.SUITS.index(name)]).convert("RGBA")


def _draw_number(image, text):
    """Draw `text` centered in the target, about as tall as the original "1" artwork."""
    target_height = image.height * 0.58
    probe = ImageFont.truetype(str(config.FONTS["subtitle"]), 100)
    left, top, right, bottom = probe.getbbox(text)
    size = max(8, round(100 * target_height / (bottom - top)))
    if len(text) > 1:  # two digits: keep them inside the circle
        size = round(size * 0.75)
    font = ImageFont.truetype(str(config.FONTS["subtitle"]), size)
    left, top, right, bottom = font.getbbox(text)
    x = image.width / 2 - (left + right) / 2
    y = image.height / 2 - (top + bottom) / 2
    ImageDraw.Draw(image).text((x, y), text, font=font, fill=INK)


def _blank_card(fill, outline, height=DRAW_HEIGHT):
    """A small rounded playing card with a margin so rotation and outline are not clipped."""
    width = round(height * CARD_ASPECT)
    line = max(2, height // 28)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(image).rounded_rectangle((line, line, width - 1 - line, height - 1 - line),
                                            radius=width // 8, fill=fill, outline=outline, width=line)
    return image


def _check_card(suit, card_range):
    """The "draw!" check: a white card showing a suit and/or a value range like 2→9."""
    image = _blank_card(fill=(255, 255, 255, 255), outline=(150, 150, 150, 255))
    draw = ImageDraw.Draw(image)
    w, h = image.size
    if suit:
        icon_height = round(h * (0.3 if card_range else 0.42))
        icon = _suit(suit)
        icon = icon.resize((max(1, round(icon.width * icon_height / icon.height)), icon_height), Image.LANCZOS)
        center_y = h * (0.3 if card_range else 0.5)
        image.alpha_composite(icon, (round((w - icon.width) / 2), round(center_y - icon_height / 2)))
        if card_range:  # 2 → 9 on one line under the suit
            _draw_range(draw, card_range, center=(w / 2, h * 0.7), max_width=w * 0.86, text_height=h * 0.2)
    elif card_range:  # no suit: big, stacked like the printed cards (low / ↓ / high)
        _draw_range_stacked(draw, card_range, w, h)
    return image


def _range_font(text_height):
    """Card-value font whose digits are about `text_height` px tall."""
    font_path = str(config.FONTS["subtitle"])
    left, top, right, bottom = ImageFont.truetype(font_path, 100).getbbox("0")
    return ImageFont.truetype(font_path, max(8, round(100 * text_height / (bottom - top))))


def _draw_range(draw, card_range, center, max_width, text_height):
    """Draw '2-9' as 2 → 9 on one line (the arrow is drawn, the font has none)."""
    low, high = card_range.split("-")
    while True:
        font = _range_font(text_height)
        arrow, gap = font.size * 0.55, font.size * 0.06
        total = font.getlength(low) + gap + arrow + gap + font.getlength(high)
        if total <= max_width or font.size <= 8:
            break
        text_height *= 0.92
    stroke = max(1, font.size // 16)  # a little weight, like the printed cards
    x, y = center[0] - total / 2, center[1]
    draw.text((x, y), low, font=font, fill=INK, anchor="lm", stroke_width=stroke, stroke_fill=INK)
    x += font.getlength(low) + gap
    head = arrow * 0.45
    draw.line((x, y, x + arrow - head * 0.5, y), fill=INK, width=max(3, font.size // 7))
    draw.polygon([(x + arrow, y), (x + arrow - head, y - head * 0.65), (x + arrow - head, y + head * 0.65)], fill=INK)
    x += arrow + gap
    draw.text((x, y), high, font=font, fill=INK, anchor="lm", stroke_width=stroke, stroke_fill=INK)


def _draw_range_stacked(draw, card_range, w, h):
    """Draw '10-A' as 10 / ↓ / A, filling the card."""
    low, high = card_range.split("-")
    text_height = h * 0.22
    font = _range_font(text_height)
    while max(font.getlength(low), font.getlength(high)) > w * 0.78 and font.size > 8:
        text_height *= 0.92
        font = _range_font(text_height)
    stroke = max(1, font.size // 16)
    for text, y in ((low, h * 0.24), (high, h * 0.76)):
        draw.text((w / 2, y), text, font=font, fill=INK, anchor="mm", stroke_width=stroke, stroke_fill=INK)
    top, bottom, head = h * 0.4, h * 0.6, h * 0.08
    draw.line((w / 2, top, w / 2, bottom - head * 0.5), fill=INK, width=max(3, font.size // 7))
    draw.polygon([(w / 2, bottom), (w / 2 - head * 0.65, bottom - head), (w / 2 + head * 0.65, bottom - head)],
                 fill=INK)


def _hand_cards(count):
    """Grey blank card(s): 'any card from your hand'. Several cards are fanned out."""
    count = max(1, min(5, count))
    card = _blank_card(fill=(236, 236, 236, 255), outline=(160, 160, 160, 255))
    if count == 1:
        return card
    step = card.width * 0.55
    angles = [(i - (count - 1) / 2) * -9 for i in range(count)]
    rotated = [card.rotate(angle, resample=Image.BICUBIC, expand=True) for angle in angles]
    width = round(step * (count - 1) + max(r.width for r in rotated))
    height = max(r.height for r in rotated)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for i, r in enumerate(rotated):
        image.alpha_composite(r, (round(i * step), round((height - r.height) / 2)))
    return image


def _cube():
    """Isometric grey cube with a black outline (Armed & Dangerous)."""
    h = DRAW_HEIGHT
    line = max(3, h // 22)
    side = (h - 2 * line) / 2  # edge length: the cube is two edges tall
    half_width = side * 0.866
    cx, top = line + half_width, line
    width = round(2 * half_width + 2 * line)
    p = {
        "top": (cx, top), "ur": (cx + half_width, top + side / 2), "lr": (cx + half_width, top + side * 1.5),
        "bottom": (cx, top + 2 * side), "ll": (cx - half_width, top + side * 1.5),
        "ul": (cx - half_width, top + side / 2), "center": (cx, top + side),
    }
    image = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    faces = ((("top", "ur", "center", "ul"), (238, 238, 238, 255)),
             (("ul", "center", "bottom", "ll"), (196, 196, 196, 255)),
             (("center", "ur", "lr", "bottom"), (150, 150, 150, 255)))
    for corners, color in faces:
        draw.polygon([p[c] for c in corners], fill=color, outline=INK, width=line)
    return image


def _divider():
    """Two tapered strokes with a dot between them, separating two effects."""
    h = 40
    w = h * DIVIDER_ASPECT
    cy = h / 2
    thickness = h * 0.22
    dot = h * 0.2
    gap = h * 0.6
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    left_end = w / 2 - gap
    right_start = w / 2 + gap
    # Each stroke is thin at the outer end and thickest near the dot
    draw.polygon([(0, cy), (left_end - h * 0.6, cy - thickness), (left_end, cy), (left_end - h * 0.6, cy + thickness)],
                 fill=INK)
    draw.polygon([(w, cy), (right_start + h * 0.6, cy - thickness), (right_start, cy),
                  (right_start + h * 0.6, cy + thickness)], fill=INK)
    draw.ellipse((w / 2 - dot, cy - dot, w / 2 + dot, cy + dot), fill=INK)
    return image
