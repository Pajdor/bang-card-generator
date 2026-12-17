"""Images for the inline symbols in descriptions (suits and rule symbols). Pillow only, no GUI code."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

import config
import richtext


def relative_height(name: str) -> float:
    """Symbol height relative to the body font size."""
    return config.SUIT_SYMBOL_HEIGHT if name in richtext.SUITS else config.SYMBOL_HEIGHT


@lru_cache(maxsize=64)
def symbol_image(name: str, number: int | None = None) -> Image.Image:
    """Full-resolution RGBA image of a symbol; [distance=N] gets N drawn in the target. Do not modify it."""
    if name in richtext.SUITS:
        path = config.SUITS[richtext.SUITS.index(name)]
    else:
        path = config.SYMBOLS[name]
    image = Image.open(path).convert("RGBA")
    if name in richtext.NUMBERED_SYMBOLS and number is not None:
        _draw_number(image, str(number))
    return image


@lru_cache(maxsize=256)
def scaled_symbol(name: str, number: int | None, height: int) -> Image.Image:
    """Symbol image resized to `height`, keeping its aspect ratio. Do not modify it."""
    image = symbol_image(name, number)
    width = max(1, round(image.width * height / image.height))
    return image.resize((width, height), Image.LANCZOS)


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
    ImageDraw.Draw(image).text((x, y), text, font=font, fill=(0, 0, 0, 255))
