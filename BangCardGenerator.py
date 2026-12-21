import base64
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import unicodedata
import webbrowser
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk, Canvas
from PIL import (
    Image,
    ImageChops,
    ImageDraw,
    ImageFont,
    ImageFilter,
    ImageGrab,
    ImageOps,
    ImageTk,
)
from PIL.PngImagePlugin import PngInfo

import borders
import config
import i18n

EVENT_CARD_TYPE = getattr(config, "EVENT_CARD_TYPE", 7)

_INLINE_TOKEN_RE = re.compile(
    r"♠|♥|♦|♣|♤|♡|♢|♧|📖|\{(?:s|h|d|c|b|spades|hearts|diamonds|clubs|book|heal|bullet|draw|everyone)\}|\{range:[+-]?\d{1,2}\}",
    re.IGNORECASE,
)
_SUIT_TOKEN_TO_KEY = {
    "♠": 3, "♤": 3, "{s}": 3, "{spades}": 3,
    "♥": 0, "♡": 0, "{h}": 0, "{hearts}": 0,
    "♦": 2, "♢": 2, "{d}": 2, "{diamonds}": 2,
    "♣": 1, "♧": 1, "{c}": 1, "{clubs}": 1,
}
_ICON_TOKENS = {
    "📖": "book",
    "{b}": "book",
    "{book}": "book",
    "{heal}": "heal",
    "{bullet}": "heal",
    "{draw}": "draw",
    "{everyone}": "everyone",
}


def _inline_suit_images(size):
    images = {}
    for key, path in config.SUITS.items():
        img = Image.open(path).convert("RGBA")
        images[key] = img.resize((size, size), Image.LANCZOS)
    return images


_INLINE_ICONS = {"heal", "draw", "everyone"}  # icons that sit in the text line like a suit


def _is_inline_icon(name):
    return name in _INLINE_ICONS or name.startswith("range:")


def _make_range_icon(number, diameter):
    """Original-style range marker (circle + crosshair + Computer Modern number), drawn crisp at 4x."""
    S = 4
    H = int(round(diameter / 0.80)) * S     # circle is 80% of the full icon (crosshair overhangs)
    pad = int(H * 0.10)
    D = H - 2 * pad
    im = Image.new("RGBA", (H, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (25, 25, 25, 255)
    cross = (120, 120, 120, 255)
    c = H // 2
    ring = max(2, int(H * 0.028))
    d.ellipse([pad, pad, pad + D, pad + D], fill=(255, 255, 255, 255))
    thin = max(1, int(H * 0.010))
    d.line([0, c, H, c], fill=cross, width=thin)
    d.line([c, 0, c, H], fill=cross, width=thin)
    d.ellipse([pad, pad, pad + D, pad + D], outline=ink, width=ring)
    label = str(number).lstrip("+")
    negative = label.startswith("-")
    digits = label.lstrip("-")
    size = int(D * (0.80 if len(label) == 1 else 0.64))
    font = ImageFont.truetype(str(config.RANGE_DIGIT_FONT), size)
    stroke = max(1, int(size * 0.010))      # original is a touch heavier than plain CMR
    ref = d.textbbox((0, 0), "5", font=font, stroke_width=stroke)
    digit_h = ref[3] - ref[1]
    box = d.textbbox((0, 0), digits, font=font, stroke_width=stroke)
    tw = box[2] - box[0]
    bar_w = int(size * 0.50) if negative else 0   # CMR has no usable minus glyph: draw the bar
    gap = int(size * 0.10) if negative else 0
    x0 = c - (bar_w + gap + tw) / 2
    ty = c - digit_h / 2 - ref[1]
    d.text((x0 + bar_w + gap - box[0], ty), digits, font=font, fill=ink, stroke_width=stroke, stroke_fill=ink)
    if negative:
        thick = max(2, int(size * 0.06))
        d.rectangle([x0, c - thick / 2, x0 + bar_w, c + thick / 2], fill=ink)
    out = H // S
    return im.resize((out, out), Image.LANCZOS)


class _IconDict(dict):
    def __init__(self, data, range_diameter):
        super().__init__(data)
        self.range_diameter = range_diameter

    def __missing__(self, key):
        if key.startswith("range:"):
            img = _make_range_icon(int(key[6:]), self.range_diameter)
            self[key] = img
            return img
        raise KeyError(key)


def _fit_icon(path, width=None, height=None):
    icon = Image.open(path).convert("RGBA")
    if width is not None:
        height = width * icon.height / icon.width
    else:
        width = height * icon.width / icon.height
    return icon.resize((max(1, int(round(width))), max(1, int(round(height)))), Image.LANCZOS)


def _inline_icon_images(max_height, card_width, card_height):
    """Icons sized relative to the card, measured from the original cards."""
    img = Image.open(config.BOOK_ICON_PATH).convert("RGBA")
    if img.height > max_height:
        width = max(1, int(round(img.width * (max_height / img.height))))
        img = img.resize((width, max_height), Image.LANCZOS)
    r = config.ICON_RATIOS
    return _IconDict({
        "book": img,
        "heal": _fit_icon(config.HEAL_ICON_PATH, width=card_width * r["heal_w"]),
        "draw": _fit_icon(config.DRAW_ICON_PATH, height=card_height * r["draw_h"]),
        "everyone": _fit_icon(config.EVERYONE_ICON_PATH, width=card_width * r["everyone_w"]),
    }, card_width * r["range_d"])


def _tokenize_inline_suits(text):
    tokens = []
    pos = 0
    for match in _INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            tokens.append(("text", text[pos:match.start()]))
        raw = match.group().lower()
        if raw in _SUIT_TOKEN_TO_KEY:
            tokens.append(("suit", _SUIT_TOKEN_TO_KEY[raw]))
        else:
            if raw.startswith("{range:"):
                tokens.append(("icon", "range:" + str(int(raw[7:-1]))))
            else:
                tokens.append(("icon", _ICON_TOKENS[raw]))
        pos = match.end()
    if pos < len(text):
        tokens.append(("text", text[pos:]))
    return tokens or [("text", text)]


def _pieces_from_tokens(tokens, font, suit_size, icon_images=None):
    pieces = []
    suit_width = suit_size + 4
    icon_images = icon_images or {}
    for kind, value in tokens:
        if kind == "suit":
            pieces.append(("suit", value, suit_width))
            continue
        if kind == "icon":
            width = icon_images[value].size[0] + 4
            pieces.append(("icon", value, width))
            continue
        for part in re.split(r"(\s+)", value):
            if part:
                pieces.append(("text", part, font.getlength(part)))
    return pieces


def _wrap_inline_pieces(pieces, max_width):
    lines = []
    current = []
    current_width = 0
    for piece in pieces:
        if piece[0] == "icon" and not _is_inline_icon(piece[1]):
            if current:
                lines.append(current)
                current = []
                current_width = 0
            lines.append([piece])
            continue
        width = piece[2]
        is_space = piece[0] == "text" and piece[1].isspace()
        if is_space and not current:
            continue
        if current and current_width + width > max_width:
            lines.append(current)
            current = []
            current_width = 0
            if is_space:
                continue
        current.append(piece)
        current_width += width
    if current:
        lines.append(current)
    return lines


def _line_advance(pieces, default_h, icon_images=None):
    height = default_h
    icon_images = icon_images or {}
    for kind, value, _width in pieces:
        if kind == "icon" and not _is_inline_icon(value):
            height = max(height, icon_images[value].size[1] + 10)
        elif kind == "icon":
            height = max(height, icon_images[value].size[1] + 4)
    return height


def _draw_inline_line(face, draw, pieces, x, y, font, fill, suit_images, stroke=False, icon_images=None):
    icon_images = icon_images or {}
    # tall icons: centre the text/suits vertically against them
    tallest = max([icon_images[v].size[1] for k, v, _w in pieces if k == "icon"] or [0])
    text_h = font.size * 1.25
    offset = max(0, (tallest - text_h) / 2)
    for kind, value, width in pieces:
        if kind == "suit":
            face.paste(suit_images[value], (int(round(x + 2)), int(y + offset)), suit_images[value])
        elif kind == "icon":
            img = icon_images[value]
            iy = y + max(0, (tallest - img.size[1]) / 2)
            face.paste(img, (int(round(x + 2)), int(iy)), img)
        else:
            ty = y + offset
            if stroke:
                for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    draw.text((x + dx, ty + dy), value, font=font, fill=fill)
            else:
                draw.text((x, ty), value, font=font, fill=fill)
        x += width


def _fit_font(font_path, text, start_size, max_width, min_size=16):
    size = max(int(start_size), min_size)
    font = ImageFont.truetype(font_path, size)
    if not text:
        return font
    while size > min_size and font.getlength(text) > max_width:
        size -= 1
        font = ImageFont.truetype(font_path, size)
    return font


# Perdido (title) has no Czech glyphs. Draw the Latin letter and add the accent.
_DIACRITICS = {
    "Á": ("A", "acute"), "á": ("a", "acute"),
    "Č": ("C", "caron"), "č": ("c", "caron"),
    "Ď": ("D", "caron"), "ď": ("d", "caron"),
    "É": ("E", "acute"), "é": ("e", "acute"),
    "Ě": ("E", "caron"), "ě": ("e", "caron"),
    "Í": ("I", "acute"), "í": ("i", "acute"),
    "Ň": ("N", "caron"), "ň": ("n", "caron"),
    "Ó": ("O", "acute"), "ó": ("o", "acute"),
    "Ř": ("R", "caron"), "ř": ("r", "caron"),
    "Š": ("S", "caron"), "š": ("s", "caron"),
    "Ť": ("T", "caron"), "ť": ("t", "caron"),
    "Ú": ("U", "acute"), "ú": ("u", "acute"),
    "Ů": ("U", "ring"),  "ů": ("u", "ring"),
    "Ý": ("Y", "acute"), "ý": ("y", "acute"),
    "Ž": ("Z", "caron"), "ž": ("z", "caron"),
}
_missing_glyph_cache = {}


def _has_glyph(font, char):
    if not char or char.isspace():
        return True
    try:
        mask = font.getmask(char)
    except Exception:
        return False
    if min(mask.size) <= 1:
        return False
    key = (font.path, font.size)
    missing = _missing_glyph_cache.get(key)
    if missing is None:
        missing = bytes(font.getmask("\uFFFE"))
        _missing_glyph_cache[key] = missing
    return bytes(mask) != missing


def _title_units(text, font, fallback_font):
    units = []
    for char in unicodedata.normalize("NFC", text):
        if _has_glyph(font, char):
            units.append((char, font, None, font.getlength(char)))
            continue
        decomposed = _DIACRITICS.get(char)
        if decomposed and _has_glyph(font, decomposed[0]):
            base, accent = decomposed
            units.append((base, font, accent, font.getlength(base)))
            continue
        units.append((char, fallback_font, None, fallback_font.getlength(char)))
    return units


def _measure_title(units):
    return sum(advance for _ch, _font, _accent, advance in units)


_ACCENT_SOURCE = {
    "caron": ("Ř", "R"),
    "acute": ("Í", "I"),
    "ring": ("Ů", "U"),
}
_accent_stamp_cache = {}


def _accent_stamp(kind):
    cached = _accent_stamp_cache.get(kind)
    if cached is not None:
        return cached
    accented, base = _ACCENT_SOURCE[kind]
    font = ImageFont.truetype(config.FONTS["subtitle"], 220)
    box_a = font.getbbox(accented)
    box_b = font.getbbox(base)
    left = min(box_a[0], box_b[0])
    top = min(box_a[1], box_b[1])
    size = (
        max(box_a[2], box_b[2]) - left + 8,
        max(box_a[3], box_b[3]) - top + 8,
    )

    def _render(char):
        im = Image.new("L", size, 0)
        ImageDraw.Draw(im).text((4 - left, 4 - top), char, font=font, fill=255)
        return im

    stamp = ImageChops.subtract(_render(accented), _render(base))
    stamp = stamp.filter(ImageFilter.MaxFilter(5))
    stamp = stamp.filter(ImageFilter.MaxFilter(3))
    stamp = stamp.point(lambda p: 255 if p > 30 else 0)
    ink = stamp.getbbox()
    stamp = stamp.crop(ink) if ink else stamp
    _accent_stamp_cache[kind] = stamp
    return stamp


def _draw_title_accent(face, kind, bbox, font_size, fill):
    left, top, right, _bottom = bbox
    glyph_w = max(right - left, 1)
    stamp = _accent_stamp(kind)
    width_ratio = {"caron": 0.58, "acute": 0.50, "ring": 0.40}[kind]
    height_ratio = {"caron": 1.25, "acute": 1.15, "ring": 1.10}[kind]
    target_w = max(6, int(glyph_w * width_ratio))
    target_h = max(4, int(stamp.height * (target_w / stamp.width) * height_ratio))
    stamp = stamp.resize((target_w, target_h), Image.LANCZOS)
    overlay = Image.new("RGBA", stamp.size, tuple(fill[:3]) + (0,))
    overlay.putalpha(stamp)
    cx = (left + right) / 2
    if kind == "acute":
        cx += glyph_w * 0.12
    x = int(round(cx - overlay.width / 2))
    y = int(round(top - overlay.height - font_size * 0.05))
    face.paste(overlay, (x, y), overlay)


def _draw_title_text(face, draw, text, center, font, fallback_font, fill):
    units = _title_units(text, font, fallback_font)
    x = center[0] - _measure_title(units) / 2
    y = center[1]
    for char, used_font, accent, advance in units:
        draw.text((x, y), char, font=used_font, fill=fill, anchor="lm")
        if accent:
            left, top, right, bottom = used_font.getbbox(char, anchor="lm")
            _draw_title_accent(
                face, accent,
                (x + left, y + top, x + right, y + bottom),
                used_font.size, fill,
            )
        x += advance
    return units


def _fit_title_font(font_path, fallback_path, text, start_size, max_width, min_size=24):
    size = max(int(start_size), min_size)
    font = ImageFont.truetype(font_path, size)
    fallback = ImageFont.truetype(fallback_path, size)
    if not text:
        return font, fallback
    while size > min_size and _measure_title(_title_units(text, font, fallback)) > max_width:
        size -= 1
        font = ImageFont.truetype(font_path, size)
        fallback = ImageFont.truetype(fallback_path, size)
    return font, fallback


def generate_card(card_type, art, cardValue, cardSuit, title, subtitle, author, description, backCardFlag, expansionArt, return_pil, ability_title="", border_color=None, border_style="painted_thick", custom_border="", show_value_suit=True, back_logo=""):
    ### 1. SETUP - fonts, sizes, positions, paths
    fontSub = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["subtitle"])
    fontBody = ImageFont.truetype(config.FONTS["body"], config.FONT_SIZES["body"])
    fontAbility = ImageFont.truetype(config.FONTS["ability"], config.FONT_SIZES["ability"])
    valueSub = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["value"])
    fontAuthor = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["author"])
    cardWidth  = int(config.CARD_WIDTH_MM * config.DPI / 25.4)
    cardHeight = int(config.CARD_HEIGHT_MM * config.DPI / 25.4)
    titlePosition = (cardWidth // 2, int(0.12 * cardHeight))
    subtitlePosition = (cardWidth / 2, int(0.175 * cardHeight))
    valueSuitPosition = (int(0.11 * cardWidth), int(0.94 * cardHeight))
    authorPosition = (int(0.87 * cardWidth), int(0.92 * cardHeight))
    subtitleFlag = bool(subtitle)
    authorFlag = bool(author)

    # Event cards are action cards. Only the face frame and back panel differ.
    is_event = card_type == EVENT_CARD_TYPE
    layout_type = 0 if is_event else card_type
    if layout_type in [0, 1, 2]:
        cardValueSuitFlag = True
        if subtitleFlag:
            art_x, art_y = int(0.17 * cardWidth), int(0.20 * cardHeight)
        else:
            art_x, art_y = int(0.17 * cardWidth), int(0.175 * cardHeight)
    else:
        cardValueSuitFlag = False
        if subtitleFlag:
            art_x, art_y = int(0.2 * cardWidth), int(0.20 * cardHeight)
        else:
            art_x, art_y = int(0.2 * cardWidth), int(0.175 * cardHeight)
    
    draw_value_suit = cardValueSuitFlag and bool(show_value_suit)

    expArt_x = int(config.EXPANSION_X_RATIO * cardWidth)
    expArt_y = int(config.EXPANSION_Y_RATIO * cardHeight)
    expansionArtSize = (
        int(config.EXPANSION_SIZE_RATIO * cardWidth),
        int(config.EXPANSION_SIZE_RATIO * cardWidth),
    )
    artSize = (cardWidth - 2 * art_x, cardWidth - 2 * art_x)
    textStart_y= int(art_y + artSize[0] + 0.02 * cardHeight)
    textWidthPixels = cardWidth - 2 * int(config.DESCRIPTION_MARGIN_RATIO * cardWidth)
    ### 2. CREATE FACE CARD
    if is_event:
        faceCard = borders.make_face_template(
            (cardWidth, cardHeight),
            border_color or config.DEFAULT_EVENT_BORDER,
            style=border_style or "painted_thick",
            custom_path=custom_border,
        )
    else:
        faceCard = Image.open(config.TEMPLATES[card_type]).convert("RGBA")
        faceCard = faceCard.resize((cardWidth, cardHeight), Image.LANCZOS)
    draw = ImageDraw.Draw(faceCard)

    # Add title (Perdido + composed Czech accents)
    fontTitleFit, fontTitleFallback = _fit_title_font(
        config.FONTS["title"], config.FONTS["subtitle"], title,
        config.FONT_SIZES["title"], textWidthPixels, min_size=24,
    )
    _draw_title_text(
        faceCard, draw, title, titlePosition, fontTitleFit, fontTitleFallback,
        config.TEXT_COLOR["title"],
    )

    # Add subtitle if provided
    if subtitleFlag:
        subtitle_text = subtitle.upper()
        fontSubFit = _fit_font(
            config.FONTS["subtitle"], subtitle_text, config.FONT_SIZES["subtitle"], textWidthPixels, min_size=16
        )
        draw.text(subtitlePosition, subtitle_text, fill=config.TEXT_COLOR["subtitle"], font=fontSubFit, anchor="mm")

    # Add author if provided
    if authorFlag:
        draw.text(authorPosition, author.upper(), fill=config.TEXT_COLOR["author"], font=fontAuthor, anchor="rm")

    # Add artwork    
    artImg = Image.open(art).convert("RGBA")
    artImg = artImg.resize(artSize, Image.LANCZOS)

    # Add vignette (if enabled in config file)
    if config.VIGNETTE_FLAG:
        white_bg = Image.new("RGBA", artImg.size, config.VIGNETTE_COLOR)
        mask = Image.new("L", artImg.size, 255)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.rectangle(
            [config.VIGNETTE_MARGIN, config.VIGNETTE_MARGIN, artSize[0] - config.VIGNETTE_MARGIN, artSize[1] - config.VIGNETTE_MARGIN],
            fill=0
        )
        mask = mask.filter(ImageFilter.GaussianBlur(radius=30))
        artImg = Image.composite(white_bg, artImg, mask)
    faceCard.paste(artImg, (int(art_x), int(art_y)), artImg)

    # Add card value and suit (if applicable)
    if draw_value_suit:
        if cardValue == "Random":
            cardValue = random.choice(["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"])
        if cardValue == "10":
            modificator = 14
        else:
            modificator = 8

        # Paste suit image next to value
        suitImg = Image.open(config.SUITS[cardSuit]).convert("RGBA")
        suitImg = suitImg.resize((int(config.FONT_SIZES["value"]/1.3), int(config.FONT_SIZES["value"]/1.3)), Image.LANCZOS)
        faceCard.paste(suitImg, 
                       (int(valueSuitPosition[0] + fontSub.getlength(cardValue) / 2 + modificator), int(valueSuitPosition[1] - config.FONT_SIZES["value"] / 2)),
                       mask=suitImg
                       )

        # Draw outline for value text
        for adj_x in range(-config.VALUE_OUTLINE_WIDTH, config.VALUE_OUTLINE_WIDTH + 1):
            for adj_y in range(-config.VALUE_OUTLINE_WIDTH, config.VALUE_OUTLINE_WIDTH + 1):
                if adj_x != 0 or adj_y != 0:
                    draw.text((valueSuitPosition[0] + adj_x, valueSuitPosition[1] + adj_y), 
                    cardValue.upper(), fill=(255, 255, 255, 255), font=valueSub, anchor="mm")

        # Add value text
        draw.text(valueSuitPosition, cardValue.upper(), fill=config.TEXT_COLOR["value"], font=valueSub, anchor="mm")
    
    ## Thin black outline (same as action cards)
    borderImg = Image.open(config.BORDER_PATH).convert("RGBA")
    borderImg = borderImg.resize((cardWidth, cardHeight), Image.LANCZOS)
    faceCard.paste(borderImg, (0,0), mask=borderImg)

    # Expansion symbol goes on last so it sits in the top-right on every card type
    if expansionArt:
        expArtImg = Image.open(expansionArt).convert("RGBA")
        expArtImg = expArtImg.resize(expansionArtSize, Image.LANCZOS)
        faceCard.paste(expArtImg, (expArt_x, expArt_y), expArtImg)
    ## Add description text
    # Auto-shrink description + ability fonts if the laid-out block overflows the text box
    box_bottom = int(config.TEXT_BOX_BOTTOM_RATIO * cardHeight)
    max_text_h = max(box_bottom - textStart_y, 1)
    ability_title = (ability_title or "").strip()
    base_body_size = config.FONT_SIZES["body"]
    base_ability_size = config.FONT_SIZES["ability"]
    body_size = base_body_size
    ability_suits = {}

    while True:
        fontBody = ImageFont.truetype(config.FONTS["body"], body_size)
        scale = body_size / base_body_size
        ability_size = max(18, int(round(base_ability_size * scale)))
        fontAbility = ImageFont.truetype(config.FONTS["ability"], ability_size)

        lineHeight = fontBody.getbbox("Ay")[3] + 3
        suit_size = max(int(fontBody.getbbox("A")[3] - fontBody.getbbox("A")[1]), 1)
        suit_images = _inline_suit_images(suit_size)
        icon_images = _inline_icon_images(max(int(suit_size * 2.8), 1), cardWidth, cardHeight)

        text_items = []  # (kind, pieces, advance)
        if ability_title:
            ability_line_h = fontAbility.getbbox("Ay")[3] + 4
            ability_suit_size = max(int(fontAbility.getbbox("A")[3] - fontAbility.getbbox("A")[1]), 1)
            ability_suits = _inline_suit_images(ability_suit_size)
            ability_pieces = _pieces_from_tokens(
                _tokenize_inline_suits(ability_title), fontAbility, ability_suit_size, icon_images
            )
            for line_pieces in _wrap_inline_pieces(ability_pieces, textWidthPixels):
                text_items.append(("ability", line_pieces, ability_line_h + 6))
            text_items.append(("gap", None, max(6, int(round(config.ABILITY_TITLE_MARGIN_BOTTOM * scale)))))

        for para in description.splitlines():
            if para.strip() == "":
                text_items.append(("gap", None, lineHeight))
                continue
            pieces = _pieces_from_tokens(_tokenize_inline_suits(para), fontBody, suit_size, icon_images)
            for line_pieces in _wrap_inline_pieces(pieces, textWidthPixels):
                text_items.append(("body", line_pieces, _line_advance(line_pieces, lineHeight, icon_images)))

        # Text box: from just under the art to the bottom of the frame
        text_total = sum(advance for _kind, _pieces, advance in text_items)
        if text_items and text_items[-1][0] == "gap":
            text_total -= text_items[-1][2]
        if text_total <= max_text_h or body_size <= 20:
            break
        body_size -= 2

    current_y = textStart_y
    if config.TEXT_VERTICAL_CENTER:
        free_space = box_bottom - textStart_y - text_total
        if free_space > 0:
            current_y += free_space / 2

    for kind, line_pieces, advance in text_items:
        if kind == "gap":
            current_y += advance
            continue
        line_w = sum(piece[2] for piece in line_pieces)
        line_x = (cardWidth - line_w) / 2
        if kind == "ability":
            _draw_inline_line(
                faceCard, draw, line_pieces, line_x, current_y,
                fontAbility, config.TEXT_COLOR["body"], ability_suits, stroke=True,
                icon_images=icon_images,
            )
            underline_y = current_y + fontAbility.getbbox("Ay")[3] + 2
            draw.line((line_x, underline_y, line_x + line_w, underline_y), fill=config.TEXT_COLOR["body"], width=3)
        else:
            _draw_inline_line(
                faceCard, draw, line_pieces, line_x, current_y,
                fontBody, config.TEXT_COLOR["body"], suit_images,
                stroke=config.BODY_BOLDEN, icon_images=icon_images,
            )
        current_y += advance

    ### 3. CREATE BACK CARD (if requested)
    if backCardFlag:
        if cardValueSuitFlag:
            backCard = Image.open(config.BACK_PLAYING_PATH).convert("RGBA")
            backCard = backCard.resize((cardWidth, cardHeight), Image.LANCZOS)
            if is_event and back_logo:
                backCard = borders.fill_panel_with_image(backCard, back_logo)
            backCard.paste(borderImg, (0, 0), mask=borderImg)
        else:
            backCard = Image.open(config.BACK_CHARACTER_PATH).convert("RGBA")
            backCard = backCard.resize((cardWidth, cardHeight), Image.LANCZOS)
            backCard.paste(borderImg, (0,0), mask=borderImg)
        
        combinedCard = Image.new("RGBA", (cardWidth * 2, cardHeight), (255, 255, 255, 255))
        combinedCard.paste(faceCard, (0, 0), mask=faceCard)
        combinedCard.paste(backCard, (cardWidth, 0), mask=backCard)
    else:
        combinedCard = Image.new("RGBA", (cardWidth, cardHeight), (255, 255, 255, 255))
        combinedCard.paste(faceCard, (0, 0), mask=faceCard)

    ### 4. RETURN RESULT
    # Convert RGBA to RGB for PhotoImage compatibility
    if combinedCard.mode == 'RGBA':
        combinedCard = combinedCard.convert('RGB')
    photoimage = ImageTk.PhotoImage(combinedCard)
    return combinedCard if return_pil else photoimage

# ---------- GUI logic ----------
_current_lang = i18n.normalize_lang(getattr(config, "LANGUAGE", "en"))


def _tr(key, **kwargs):
    return i18n.t(key, _current_lang, **kwargs)


def _canonical_card_value(display_val):
    if display_val in ("Random", i18n.t("val_random", "en"), i18n.t("val_random", "cs")):
        return "Random"
    return display_val


def _display_card_value(canonical_val):
    return _tr("val_random") if canonical_val == "Random" else canonical_val


def choose_file(selectedPath):
    file_path = filedialog.askopenfilename(
        title=_tr("dlg_select_file"),
        filetypes=[
            (_tr("ft_all_supported"), "*.png *.jpg"),
            (_tr("ft_png"), "*.png"),
            (_tr("ft_jpg"), "*.jpg"),
            (_tr("ft_all"), "*.*"),
        ],
    )
    if file_path:
        selectedPath.set(file_path)

_last_pil = None
_last_preview_box = (0, 0)


def card_kwargs():
    return dict(
        card_type=cardTypeGUI.get(),
        art=selectedArtPath.get(),
        cardValue=_canonical_card_value(cardValueGUI.get()),
        cardSuit=cardSuitGUI.get(),
        title=titleGUI.get(),
        subtitle=subtitleGUI.get(),
        author=authorGUI.get(),
        description=descripGUI.get("1.0", "end-1c"),
        backCardFlag=backCardFlagGUI.get(),
        expansionArt=selectedExpansionArtPath.get(),
        return_pil=True,
        ability_title=abilityTitleGUI.get(),
        border_color=borderColorGUI.get(),
        border_style=borderStyleGUI.get(),
        custom_border=selectedBorderPath.get(),
        show_value_suit=showValueSuitGUI.get(),
        back_logo=selectedBackLogoPath.get(),
    )


def regenerate_card():
    global _last_pil
    _last_pil = generate_card(**card_kwargs())
    refresh_preview()


def refresh_preview(event=None):
    global _last_preview_box
    if _last_pil is None:
        return

    avail_w = max(preview_frame.winfo_width() - 32, 1)
    avail_h = max(preview_frame.winfo_height() - 32, 1)
    if avail_w < 120 or avail_h < 180:
        return

    box = (avail_w, avail_h)
    if event is not None and abs(box[0] - _last_preview_box[0]) < 6 and abs(box[1] - _last_preview_box[1]) < 6:
        return
    _last_preview_box = box

    scale = min(avail_w / _last_pil.width, avail_h / _last_pil.height)
    scale = max(min(scale, 1.0), 0.05)
    preview_size = (
        max(1, int(_last_pil.width * scale)),
        max(1, int(_last_pil.height * scale)),
    )
    preview_img = _last_pil.resize(preview_size, Image.LANCZOS)
    tk_img = ImageTk.PhotoImage(preview_img)
    image.config(image=tk_img)
    image.image = tk_img


_loading_card = False


def update_image():
    if _loading_card:
        return
    regenerate_card()


# ---------- Card state embedded in exported PNGs ----------
CARD_META_KEY = "bangcard"
LOADED_ASSETS_DIR = config.BASE_DIR / ".loaded_assets"


def _encode_asset(path, max_side=2000):
    """Embed an image file as base64 PNG so a card carries its own artwork."""
    if not path:
        return ""
    try:
        img = Image.open(path).convert("RGBA")
    except Exception:
        return ""
    if max(img.size) > max_side:
        scale = max_side / max(img.size)
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _decode_asset(data):
    if not data:
        return ""
    raw = base64.b64decode(data)
    LOADED_ASSETS_DIR.mkdir(exist_ok=True)
    target = LOADED_ASSETS_DIR / (hashlib.sha1(raw).hexdigest()[:16] + ".png")
    if not target.exists():
        target.write_bytes(raw)
    return str(target)


def _card_state(kwargs):
    return {
        "version": 1,
        "card_type": kwargs["card_type"],
        "card_value": kwargs["cardValue"],
        "card_suit": kwargs["cardSuit"],
        "title": kwargs["title"],
        "subtitle": kwargs["subtitle"],
        "author": kwargs["author"],
        "ability_title": kwargs["ability_title"],
        "description": kwargs["description"],
        "back": bool(kwargs["backCardFlag"]),
        "border_color": kwargs["border_color"],
        "border_style": kwargs["border_style"],
        "show_value_suit": bool(kwargs.get("show_value_suit", True)),
        "assets": {
            "art": _encode_asset(kwargs["art"]),
            "expansion": _encode_asset(kwargs["expansionArt"]),
            "border": _encode_asset(kwargs["custom_border"]),
            "back_logo": _encode_asset(kwargs.get("back_logo", "")),
        },
    }


def _read_card_state(file_path):
    with Image.open(file_path) as img:
        raw = img.info.get(CARD_META_KEY) or getattr(img, "text", {}).get(CARD_META_KEY)
    if not raw:
        return None
    return json.loads(raw)


def save_image():
    file_path = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[(_tr("ft_png"), "*.png"), (_tr("ft_jpg"), "*.jpg"), (_tr("ft_all"), "*.*")],
    )
    if not file_path:
        return
    kwargs = card_kwargs()
    if kwargs["cardValue"] == "Random":
        # Fix the random value so reloading the card gives the same card
        kwargs["cardValue"] = random.choice(["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"])
    card = generate_card(**kwargs)
    if file_path.lower().endswith(".png"):
        info = PngInfo()
        info.add_text(CARD_META_KEY, json.dumps(_card_state(kwargs), ensure_ascii=False))
        card.save(file_path, dpi=(config.DPI, config.DPI), pnginfo=info)
    else:
        card.save(file_path, dpi=(config.DPI, config.DPI))
        messagebox.showinfo(_tr("msg_exported_title"), _tr("msg_exported_jpg"))


def load_card(file_path=None):
    """Load a PNG exported by this app and restore every field."""
    global _loading_card
    if not file_path:
        file_path = filedialog.askopenfilename(
            title=_tr("dlg_load_card"),
            filetypes=[(_tr("ft_png"), "*.png"), (_tr("ft_all"), "*.*")],
        )
    if not file_path:
        return False
    try:
        state = _read_card_state(file_path)
    except Exception as exc:
        messagebox.showerror(_tr("msg_load_title"), _tr("msg_load_error", exc=exc))
        return False
    if not state:
        messagebox.showwarning(_tr("msg_load_title"), _tr("msg_load_no_meta"))
        return False

    assets = state.get("assets", {})
    _loading_card = True
    try:
        cardTypeGUI.set(state.get("card_type", 0))
        loaded_val = _display_card_value(state.get("card_value", "Random"))
        cardValueGUI.set(loaded_val)
        card_value.set(loaded_val)
        cardSuitGUI.set(state.get("card_suit", 0))
        for entry, key in (
            (titleGUI, "title"),
            (subtitleGUI, "subtitle"),
            (authorGUI, "author"),
            (abilityTitleGUI, "ability_title"),
        ):
            entry.delete(0, tk.END)
            entry.insert(0, state.get(key, ""))
        descripGUI.delete("1.0", tk.END)
        descripGUI.insert("1.0", state.get("description", ""))
        backCardFlagGUI.set(bool(state.get("back", True)))

        borderColorGUI.set(state.get("border_color") or config.DEFAULT_EVENT_BORDER)
        style_key = state.get("border_style") or "painted_thick"
        borderStyleGUI.set(style_key)
        border_style.set(style_label_by_key.get(style_key, style_label_by_key["painted_thick"]))

        art_path = _decode_asset(assets.get("art"))
        selectedArtPath.set(art_path or str(config.DEFAULT_ART_PATH))
        selectedExpansionArtPath.set(_decode_asset(assets.get("expansion")))
        selectedBorderPath.set(_decode_asset(assets.get("border")))
        selectedBackLogoPath.set(_decode_asset(assets.get("back_logo")))
        showValueSuitGUI.set(bool(state.get("show_value_suit", True)))
    finally:
        _loading_card = False

    toggle_type_controls()
    regenerate_card()
    return True


def paste_card(_event=None):
    """Ctrl+V: paste a copied PNG file from Explorer and load its card data."""
    widget = root.focus_get()
    if widget is not None and widget.winfo_class() in ("Entry", "Text", "TCombobox"):
        return
    try:
        clip = ImageGrab.grabclipboard()
    except Exception:
        clip = None
    if isinstance(clip, list) and clip:
        load_card(clip[0])
    elif clip is not None:
        messagebox.showinfo(_tr("msg_paste_title"), _tr("msg_paste_no_meta"))

def toggle_type_controls():
    if cardTypeGUI.get() in [0, 1, 2, EVENT_CARD_TYPE]:
        show_check.config(state="normal")
        value_state = "readonly" if showValueSuitGUI.get() else "disabled"
        child_state = "normal" if showValueSuitGUI.get() else "disabled"
        card_value.config(state=value_state)
        for child in suits_frame.winfo_children():
            child.config(state=child_state)
    else:
        show_check.config(state="disabled")
        card_value.config(state="disabled")
        for child in suits_frame.winfo_children():
            child.config(state="disabled")

    is_event = cardTypeGUI.get() == EVENT_CARD_TYPE
    if is_event:
        if not event_options_card.winfo_ismapped():
            event_options_card.pack(fill=tk.X, padx=12, pady=(0, 10))
    else:
        event_options_card.pack_forget()
    _update_scrollregion()


# ---------- GUI ----------
BG_APP = "#F3F4F6"
BG_CARD = "#FFFFFF"
BG_STAGE = "#E5E7EB"
BORDER_COLOR = "#D8DCE3"
TEXT_PRIMARY = "#1F2937"
TEXT_MUTED = "#6B7280"
ACCENT = "#B93829"
ACCENT_HOVER = "#992B1E"
BTN_BG = "#F3F4F6"
BTN_HOVER = "#E5E7EB"
FONT_UI = ("Segoe UI", 9)
FONT_LABEL = ("Segoe UI", 9)
FONT_SECTION = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 11, "bold")
FONT_SMALL = ("Segoe UI", 8)

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BangCardGenerator.App")
    except Exception:
        pass

root = tk.Tk()
root.title(_tr("app_title"))
_app_icon_path = getattr(config, "APP_ICON_PATH", config.BASE_DIR / "bang.ico")
if Path(_app_icon_path).exists():
    try:
        if sys.platform == "win32":
            root.iconbitmap(default=str(_app_icon_path))
        _app_icon_photo = ImageTk.PhotoImage(Image.open(_app_icon_path))
        root.iconphoto(True, _app_icon_photo)
    except Exception:
        pass
root.configure(bg=BG_APP)
root.resizable(True, True)
screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()
root.geometry(f"{min(1280, screen_w - 60)}x{min(860, screen_h - 60)}")
root.minsize(980, 640)

style = ttk.Style(root)
try:
    style.theme_use("clam")
except tk.TclError:
    pass
style.configure("TCombobox", fieldbackground="#FFFFFF", background="#F3F4F6", foreground=TEXT_PRIMARY, padding=4)
style.configure("Vertical.TScrollbar", background="#D1D5DB", troughcolor=BG_APP, bordercolor=BG_APP, arrowcolor=TEXT_MUTED)

_localized_widgets = []
_lang_listeners = []


def _loc(widget, key):
    _localized_widgets.append((widget, key))
    return widget


def _open_config_file():
    path = str(config.CONFIG_PATH)
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def _reload_config():
    importlib.reload(config)
    borders._color_cache.clear()
    new_lang = i18n.normalize_lang(getattr(config, "LANGUAGE", _current_lang))
    if new_lang != _current_lang:
        apply_language(new_lang)
    update_image()


# Create menu bar
menubar = tk.Menu(root, tearoff=0)
root.config(menu=menubar)

help_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label=_tr("menu_help"), menu=help_menu)
help_menu.add_command(label=_tr("menu_open_readme"), command=lambda: webbrowser.open(config.README_PATH.as_uri()))

config_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label=_tr("menu_config"), menu=config_menu)
config_menu.add_command(label=_tr("menu_edit_config"), command=_open_config_file)
config_menu.add_command(label=_tr("menu_reload_config"), command=_reload_config)

languageGUI = tk.StringVar(value=_current_lang)
language_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label=_tr("menu_language"), menu=language_menu)
for lang_code, lang_name in i18n.LANGUAGES:
    language_menu.add_radiobutton(
        label=lang_name,
        variable=languageGUI,
        value=lang_code,
        command=lambda c=lang_code: apply_language(c),
    )


def _make_button(parent, text, command, primary=False, width=None, padx=10, pady=5, font=None, key=None):
    bg = ACCENT if primary else BTN_BG
    hover = ACCENT_HOVER if primary else BTN_HOVER
    fg = "#FFFFFF" if primary else TEXT_PRIMARY
    btn = tk.Button(
        parent,
        text=_tr(key) if key else text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover,
        activeforeground=fg,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=ACCENT if primary else BORDER_COLOR,
        highlightcolor=ACCENT if primary else BORDER_COLOR,
        cursor="hand2",
        font=font or (("Segoe UI", 9, "bold") if primary else FONT_UI),
        padx=padx,
        pady=pady,
        **({"width": width} if width is not None else {}),
    )
    btn.bind("<Enter>", lambda _e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
    if key:
        _loc(btn, key)
    return btn


def _make_section(parent, title_key):
    outer = tk.Frame(
        parent,
        bg=BG_CARD,
        highlightthickness=1,
        highlightbackground=BORDER_COLOR,
        highlightcolor=BORDER_COLOR,
    )
    outer.pack(fill=tk.X, padx=12, pady=(0, 10))
    header = _loc(
        tk.Label(outer, text=_tr(title_key), bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_SECTION, anchor="w"),
        title_key,
    )
    header.pack(fill=tk.X, padx=12, pady=(10, 6))
    body = tk.Frame(outer, bg=BG_CARD)
    body.pack(fill=tk.X, padx=12, pady=(0, 12))
    return outer, body


def _make_entry(parent, textvariable=None, width=None):
    kw = {"textvariable": textvariable} if textvariable is not None else {}
    if width is not None:
        kw["width"] = width
    return tk.Entry(
        parent,
        bg="#FFFFFF",
        fg=TEXT_PRIMARY,
        insertbackground=TEXT_PRIMARY,
        relief="flat",
        highlightthickness=1,
        highlightbackground=BORDER_COLOR,
        highlightcolor=ACCENT,
        font=FONT_UI,
        **kw,
    )


def _bind_filename_label(path_var, empty_key="empty_none"):
    display_var = tk.StringVar()

    def _sync(*_args):
        raw = (path_var.get() or "").strip()
        if not raw:
            display_var.set(_tr(empty_key))
        else:
            name = Path(raw).name
            display_var.set(name if len(name) <= 34 else name[:31] + "...")

    path_var.trace_add("write", _sync)
    _lang_listeners.append(_sync)
    _sync()
    return display_var


# ---------- Main two-column workspace ----------
workspace = tk.Frame(root, bg=BG_APP)
workspace.pack(fill=tk.BOTH, expand=True)

# Left sidebar: scrollable form + pinned footer
sidebar = tk.Frame(workspace, bg=BG_APP, width=480)
sidebar.pack(side=tk.LEFT, fill=tk.Y)
sidebar.pack_propagate(False)

sidebar_sep = tk.Frame(workspace, bg=BORDER_COLOR, width=1)
sidebar_sep.pack(side=tk.LEFT, fill=tk.Y)

# Pinned bottom action bar (packed BEFORE scroll_host so it never gets squeezed off-screen)
footer = tk.Frame(sidebar, bg=BG_CARD, padx=12, pady=10)
footer.pack(side=tk.BOTTOM, fill=tk.X)
footer_sep = tk.Frame(sidebar, bg=BORDER_COLOR, height=1)
footer_sep.pack(side=tk.BOTTOM, fill=tk.X)

# Scrollable area inside sidebar
scroll_host = tk.Frame(sidebar, bg=BG_APP)
scroll_host.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

form_canvas = Canvas(scroll_host, bg=BG_APP, highlightthickness=0, bd=0)
form_scrollbar = ttk.Scrollbar(scroll_host, orient="vertical", command=form_canvas.yview)
form_inner = tk.Frame(form_canvas, bg=BG_APP)

form_window = form_canvas.create_window((0, 0), window=form_inner, anchor="nw")
form_canvas.configure(yscrollcommand=form_scrollbar.set)

form_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
form_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)


def _update_scrollregion(_event=None):
    form_canvas.update_idletasks()
    bbox = form_canvas.bbox("all")
    if bbox:
        form_canvas.configure(scrollregion=bbox)


def _on_canvas_configure(event):
    form_canvas.itemconfigure(form_window, width=event.width)
    _update_scrollregion()


form_inner.bind("<Configure>", _update_scrollregion)
form_canvas.bind("<Configure>", _on_canvas_configure)


def _on_mousewheel(event):
    # Only scroll sidebar when cursor is over the sidebar (and not inside the description Text)
    widget = root.winfo_containing(event.x_root, event.y_root)
    if widget is None or widget == descripGUI:
        return
    # Check if widget is inside sidebar
    cur = widget
    in_sidebar = False
    while cur is not None:
        if cur == sidebar:
            in_sidebar = True
            break
        cur = getattr(cur, "master", None)
    if in_sidebar:
        if getattr(event, "num", None) == 4:
            form_canvas.yview_scroll(-1, "units")
        elif getattr(event, "num", None) == 5:
            form_canvas.yview_scroll(1, "units")
        elif event.delta:
            form_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


root.bind_all("<MouseWheel>", _on_mousewheel)
root.bind_all("<Button-4>", _on_mousewheel)
root.bind_all("<Button-5>", _on_mousewheel)

# Top spacer inside scrollable form
tk.Frame(form_inner, bg=BG_APP, height=10).pack(fill=tk.X)

# ---- Section 1: Card Type & Suit ----
_, type_body = _make_section(form_inner, "sec_type_suit")

cardTypeGUI = tk.IntVar(value=0)
type_grid = tk.Frame(type_body, bg=BG_CARD)
type_grid.pack(fill=tk.X)
type_grid.columnconfigure(0, weight=1)
type_grid.columnconfigure(1, weight=1)

left_types = [
    ("type_action", 0),
    ("type_blue", 1),
    ("type_green", 2),
    ("type_event", EVENT_CARD_TYPE),
]
right_types = [
    ("type_char_3", 3),
    ("type_char_4", 4),
    ("type_char_5", 5),
    ("type_char_6", 6),
]
for idx, (label_key, val) in enumerate(left_types):
    _loc(
        tk.Radiobutton(
            type_grid, text=_tr(label_key), variable=cardTypeGUI, value=val,
            bg=BG_CARD, fg=TEXT_PRIMARY, activebackground=BG_CARD, selectcolor="#FFFFFF",
            font=FONT_UI, anchor="w", cursor="hand2",
        ),
        label_key,
    ).grid(row=idx, column=0, sticky="w", pady=1)
for idx, (label_key, val) in enumerate(right_types):
    _loc(
        tk.Radiobutton(
            type_grid, text=_tr(label_key), variable=cardTypeGUI, value=val,
            bg=BG_CARD, fg=TEXT_PRIMARY, activebackground=BG_CARD, selectcolor="#FFFFFF",
            font=FONT_UI, anchor="w", cursor="hand2",
        ),
        label_key,
    ).grid(row=idx, column=1, sticky="w", padx=(10, 0), pady=1)

tk.Frame(type_body, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=(8, 8))

showValueSuitGUI = tk.BooleanVar(value=True)
show_check = _loc(
    tk.Checkbutton(
        type_body, text=_tr("chk_show_value_suit"), variable=showValueSuitGUI,
        bg=BG_CARD, fg=TEXT_PRIMARY, activebackground=BG_CARD, selectcolor="#FFFFFF",
        font=FONT_UI, cursor="hand2",
    ),
    "chk_show_value_suit",
)
show_check.pack(anchor=tk.W, pady=(0, 6))

vs_row = tk.Frame(type_body, bg=BG_CARD)
vs_row.pack(fill=tk.X)

_loc(tk.Label(vs_row, text=_tr("lbl_value"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_LABEL), "lbl_value").pack(side=tk.LEFT, padx=(0, 6))
_BASE_CARD_VALUES = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
cardValueGUI = tk.StringVar(value=_tr("val_random"))
card_value = ttk.Combobox(
    vs_row,
    values=[_tr("val_random")] + _BASE_CARD_VALUES,
    textvariable=cardValueGUI,
    state="readonly",
    width=9,
)
card_value.pack(side=tk.LEFT, padx=(0, 14))
card_value.set(_tr("val_random"))

_loc(tk.Label(vs_row, text=_tr("lbl_suit"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_LABEL), "lbl_suit").pack(side=tk.LEFT, padx=(0, 4))
suits = {
    'hearts': tk.PhotoImage(file=config.SUITS[0]).subsample(6, 6),
    'clubs': tk.PhotoImage(file=config.SUITS[1]).subsample(6, 6),
    'diamonds': tk.PhotoImage(file=config.SUITS[2]).subsample(6, 6),
    'spades': tk.PhotoImage(file=config.SUITS[3]).subsample(6, 6),
}
suits_frame = tk.Frame(vs_row, bg=BG_CARD)
suits_frame.pack(side=tk.LEFT)
cardSuitGUI = tk.IntVar(value=0)
for suit_key, suit_val in (("hearts", 0), ("clubs", 1), ("diamonds", 2), ("spades", 3)):
    tk.Radiobutton(
        suits_frame, image=suits[suit_key], variable=cardSuitGUI, value=suit_val,
        bg=BG_CARD, activebackground=BG_CARD, selectcolor="#FFFFFF", cursor="hand2",
    ).pack(side=tk.LEFT, padx=2)

# ---- Section 2: Text & Description ----
_, text_body = _make_section(form_inner, "sec_text_desc")

fields_grid = tk.Frame(text_body, bg=BG_CARD)
fields_grid.pack(fill=tk.X)
fields_grid.columnconfigure(0, weight=1)
fields_grid.columnconfigure(1, weight=1)

_loc(tk.Label(fields_grid, text=_tr("lbl_card_title"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_card_title").grid(row=0, column=0, sticky="w")
_loc(tk.Label(fields_grid, text=_tr("lbl_subtitle"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_subtitle").grid(row=0, column=1, sticky="w", padx=(10, 0))

titleGUI = _make_entry(fields_grid)
titleGUI.insert(0, "Bang")
titleGUI.grid(row=1, column=0, sticky="ew", ipady=3, pady=(2, 8))

subtitleGUI = _make_entry(fields_grid)
subtitleGUI.insert(0, "Subtitle")
subtitleGUI.grid(row=1, column=1, sticky="ew", ipady=3, padx=(10, 0), pady=(2, 8))

_loc(tk.Label(fields_grid, text=_tr("lbl_ability_title"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_ability_title").grid(row=2, column=0, sticky="w")
_loc(tk.Label(fields_grid, text=_tr("lbl_author"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_author").grid(row=2, column=1, sticky="w", padx=(10, 0))

abilityTitleGUI = _make_entry(fields_grid)
abilityTitleGUI.grid(row=3, column=0, sticky="ew", ipady=3, pady=(2, 8))

authorGUI = _make_entry(fields_grid)
authorGUI.insert(0, "Author")
authorGUI.grid(row=3, column=1, sticky="ew", ipady=3, padx=(10, 0), pady=(2, 8))

_loc(tk.Label(text_body, text=_tr("lbl_description"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_description").pack(anchor=tk.W)

# Quick-insert symbol bar
sym_bar = tk.Frame(text_body, bg=BG_CARD)
sym_bar.pack(fill=tk.X, pady=(3, 5))


def _insert_desc_token(token):
    descripGUI.insert(tk.INSERT, token)
    descripGUI.focus_set()
    _on_text_edit()


_quick_tokens = [
    ("♠", None, "♠"),
    ("♥", None, "♥"),
    ("♦", None, "♦"),
    ("♣", None, "♣"),
    (None, "tok_book", "{book}"),
    (None, "tok_heal", "{heal}"),
    (None, "tok_draw", "{draw}"),
    (None, "tok_all", "{everyone}"),
    (None, "tok_range", "{range:1}"),
]
for sym_label, sym_key, sym_tok in _quick_tokens:
    _make_button(
        sym_bar, sym_label or "", lambda t=sym_tok: _insert_desc_token(t),
        padx=5, pady=1, font=FONT_SMALL, key=sym_key,
    ).pack(side=tk.LEFT, padx=(0, 3))

desc_wrap = tk.Frame(
    text_body, bg="#FFFFFF",
    highlightthickness=1, highlightbackground=BORDER_COLOR, highlightcolor=ACCENT,
)
desc_wrap.pack(fill=tk.X)
descripGUI = tk.Text(
    desc_wrap, height=5, wrap="word",
    bg="#FFFFFF", fg=TEXT_PRIMARY, insertbackground=TEXT_PRIMARY,
    relief="flat", bd=4, font=FONT_UI,
)
descripGUI.insert("1.0", "Description text goes here.")
descripGUI.pack(fill=tk.BOTH, expand=True)

_loc(
    tk.Label(
        text_body,
        text=_tr("tip_range"),
        bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL,
    ),
    "tip_range",
).pack(anchor=tk.W, pady=(4, 0))

liveTextUpdatesGUI = tk.BooleanVar(value=True)
text_live_row = tk.Frame(text_body, bg=BG_CARD)
text_live_row.pack(fill=tk.X, pady=(8, 0))

_loc(
    tk.Checkbutton(
        text_live_row, text=_tr("chk_live_updates"), variable=liveTextUpdatesGUI,
        bg=BG_CARD, fg=TEXT_PRIMARY, activebackground=BG_CARD, selectcolor="#FFFFFF",
        font=FONT_UI, cursor="hand2",
    ),
    "chk_live_updates",
).pack(side=tk.LEFT)

text_update_button = _make_button(text_live_row, "", update_image, primary=True, padx=14, pady=4, key="btn_update")


def _on_text_edit(_event=None):
    if liveTextUpdatesGUI.get():
        update_image()


def _toggle_live_text_updates(*_args):
    if liveTextUpdatesGUI.get():
        text_update_button.pack_forget()
        update_image()
    else:
        if not text_update_button.winfo_ismapped():
            text_update_button.pack(side=tk.RIGHT)
    _update_scrollregion()


liveTextUpdatesGUI.trace_add("write", _toggle_live_text_updates)

# ---- Section 3: Artwork & Back ----
_, art_body = _make_section(form_inner, "sec_art_back")

selectedArtPath = tk.StringVar(value=str(config.DEFAULT_ART_PATH))
art_display = _bind_filename_label(selectedArtPath, "empty_default")

_loc(tk.Label(art_body, text=_tr("lbl_artwork"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_artwork").pack(anchor=tk.W)
art_row = tk.Frame(art_body, bg=BG_CARD)
art_row.pack(fill=tk.X, pady=(3, 8))
_make_button(art_row, "", lambda: choose_file(selectedArtPath), key="btn_import_artwork").pack(side=tk.LEFT)
_make_button(art_row, "", lambda: selectedArtPath.set(str(config.DEFAULT_ART_PATH)), key="btn_reset").pack(side=tk.LEFT, padx=(6, 8))
tk.Label(art_row, textvariable=art_display, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

selectedExpansionArtPath = tk.StringVar(value="")
exp_display = _bind_filename_label(selectedExpansionArtPath, "empty_none")

_loc(tk.Label(art_body, text=_tr("lbl_expansion"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_expansion").pack(anchor=tk.W)
exp_row = tk.Frame(art_body, bg=BG_CARD)
exp_row.pack(fill=tk.X, pady=(3, 8))
_make_button(exp_row, "", lambda: choose_file(selectedExpansionArtPath), key="btn_import_symbol").pack(side=tk.LEFT)
_make_button(exp_row, "", lambda: selectedExpansionArtPath.set(""), key="btn_clear").pack(side=tk.LEFT, padx=(6, 8))
tk.Label(exp_row, textvariable=exp_display, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

tk.Frame(art_body, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=(2, 8))

backCardFlagGUI = tk.BooleanVar(value=True)
_loc(
    tk.Checkbutton(
        art_body, text=_tr("chk_include_back"), variable=backCardFlagGUI,
        bg=BG_CARD, fg=TEXT_PRIMARY, activebackground=BG_CARD, selectcolor="#FFFFFF",
        font=FONT_UI, cursor="hand2",
    ),
    "chk_include_back",
).pack(anchor=tk.W)

# ---- Section 4: Event Card Options (shown only for Event Card) ----
event_options_card, event_body = _make_section(form_inner, "sec_event_opts")

borderColorGUI = tk.StringVar(value=config.DEFAULT_EVENT_BORDER)
borderStyleGUI = tk.StringVar(value="painted_thick")
selectedBorderPath = tk.StringVar(value="")
border_display = _bind_filename_label(selectedBorderPath, "empty_no_custom_png")

_loc(tk.Label(event_body, text=_tr("lbl_border_style"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_border_style").pack(anchor=tk.W)
style_key_by_label = {}
style_label_by_key = {}
border_style = ttk.Combobox(event_body, state="readonly")


def _refresh_style_combobox():
    style_key_by_label.clear()
    style_label_by_key.clear()
    labels = []
    for key, _fallback in borders.STYLES:
        lbl = _tr(f"style_{key}")
        style_key_by_label[lbl] = key
        style_label_by_key[key] = lbl
        labels.append(lbl)
    border_style["values"] = labels
    cur_key = borderStyleGUI.get() or "painted_thick"
    border_style.set(style_label_by_key.get(cur_key, style_label_by_key["painted_thick"]))


_refresh_style_combobox()


def on_border_style_selected(_event=None):
    label = border_style.get()
    key = style_key_by_label.get(label, "painted_thick")
    borderStyleGUI.set(key)
    update_image()


border_style.bind("<<ComboboxSelected>>", on_border_style_selected)
border_style.pack(fill=tk.X, pady=(3, 8))


def import_custom_border():
    choose_file(selectedBorderPath)
    if selectedBorderPath.get():
        borderStyleGUI.set("custom")
        border_style.set(style_label_by_key["custom"])


cb_row = tk.Frame(event_body, bg=BG_CARD)
cb_row.pack(fill=tk.X, pady=(0, 8))
_make_button(cb_row, "", import_custom_border, key="btn_import_border").pack(side=tk.LEFT)
tk.Label(cb_row, textvariable=border_display, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(side=tk.LEFT, padx=(8, 0), fill=tk.X, expand=True)

_loc(tk.Label(event_body, text=_tr("lbl_border_color"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_border_color").pack(anchor=tk.W)
color_row = tk.Frame(event_body, bg=BG_CARD)
color_row.pack(fill=tk.X, pady=(3, 10))
color_swatch = tk.Label(color_row, width=4, height=1, relief="solid", bd=1, bg=borderColorGUI.get())
color_swatch.pack(side=tk.LEFT, ipady=2)
border_color_entry = _make_entry(color_row, textvariable=borderColorGUI, width=10)
border_color_entry.pack(side=tk.LEFT, padx=8, ipady=3)


def pick_border_color():
    picked = colorchooser.askcolor(color=borderColorGUI.get(), title=_tr("dlg_border_color"))
    if picked and picked[1]:
        borderColorGUI.set(picked[1])


_make_button(color_row, "", pick_border_color, key="btn_pick_color").pack(side=tk.LEFT)


def refresh_color_swatch(*_args):
    color = borderColorGUI.get().strip()
    if len(color) == 7 and color.startswith("#"):
        try:
            color_swatch.config(bg=color)
        except tk.TclError:
            pass


borderColorGUI.trace_add("write", refresh_color_swatch)

tk.Frame(event_body, bg=BORDER_COLOR, height=1).pack(fill=tk.X, pady=(0, 8))

selectedBackLogoPath = tk.StringVar(value="")
back_logo_display = _bind_filename_label(selectedBackLogoPath, "empty_default_back")

_loc(tk.Label(event_body, text=_tr("lbl_back_image"), bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL), "lbl_back_image").pack(anchor=tk.W)
back_logo_row = tk.Frame(event_body, bg=BG_CARD)
back_logo_row.pack(fill=tk.X, pady=(3, 0))
_make_button(back_logo_row, "", lambda: choose_file(selectedBackLogoPath), key="btn_import_back").pack(side=tk.LEFT)
_make_button(back_logo_row, "", lambda: selectedBackLogoPath.set(""), key="btn_clear").pack(side=tk.LEFT, padx=(6, 8))
tk.Label(back_logo_row, textvariable=back_logo_display, bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL, anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

# ---- Populate pinned bottom action bar in sidebar ----
footer.columnconfigure(0, weight=1)
footer.columnconfigure(1, weight=1)
load_button = _make_button(footer, "", load_card, primary=False, pady=8, key="btn_load_card")
load_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
save_button = _make_button(footer, "", save_image, primary=True, pady=8, key="btn_export_card")
save_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

# ---------- Right Column: Live Card Preview ----------
stage = tk.Frame(workspace, bg=BG_STAGE)
stage.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

stage_header = tk.Frame(stage, bg=BG_CARD, height=40)
stage_header.pack(side=tk.TOP, fill=tk.X)
stage_header.pack_propagate(False)
_loc(tk.Label(stage_header, text=_tr("stage_preview"), bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_TITLE), "stage_preview").pack(side=tk.LEFT, padx=16)
_loc(
    tk.Label(
        stage_header, text=_tr("stage_tip"),
        bg=BG_CARD, fg=TEXT_MUTED, font=FONT_SMALL,
    ),
    "stage_tip",
).pack(side=tk.RIGHT, padx=16)
tk.Frame(stage, bg=BORDER_COLOR, height=1).pack(side=tk.TOP, fill=tk.X)

preview_frame = tk.Frame(stage, bg=BG_STAGE)
preview_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
image = tk.Label(preview_frame, bg=BG_STAGE)
image.pack(expand=True)


def apply_language(lang_code):
    global _current_lang
    _current_lang = i18n.normalize_lang(lang_code)
    languageGUI.set(_current_lang)
    root.title(_tr("app_title"))

    menubar.entryconfig(0, label=_tr("menu_help"))
    help_menu.entryconfig(0, label=_tr("menu_open_readme"))
    menubar.entryconfig(1, label=_tr("menu_config"))
    config_menu.entryconfig(0, label=_tr("menu_edit_config"))
    config_menu.entryconfig(1, label=_tr("menu_reload_config"))
    menubar.entryconfig(2, label=_tr("menu_language"))

    for widget, key in _localized_widgets:
        widget.config(text=_tr(key))

    cur_canonical_val = _canonical_card_value(cardValueGUI.get())
    card_value["values"] = [_tr("val_random")] + _BASE_CARD_VALUES
    disp_val = _display_card_value(cur_canonical_val)
    cardValueGUI.set(disp_val)
    card_value.set(disp_val)

    _refresh_style_combobox()
    for cb in _lang_listeners:
        cb()
    _update_scrollregion()


# Keyboard shortcuts
root.bind("<Control-o>", lambda e: load_card())
root.bind("<Control-s>", lambda e: save_image())
root.bind_all("<Control-v>", paste_card)

# Initial render
preview_frame.bind("<Configure>", refresh_preview)

# Bind events to update image automatically
titleGUI.bind("<KeyRelease>", _on_text_edit)
subtitleGUI.bind("<KeyRelease>", _on_text_edit)
authorGUI.bind("<KeyRelease>", _on_text_edit)
abilityTitleGUI.bind("<KeyRelease>", _on_text_edit)
descripGUI.bind("<KeyRelease>", _on_text_edit)
card_value.bind("<<ComboboxSelected>>", lambda e: update_image())
cardSuitGUI.trace_add("write", lambda *args: update_image())


def _on_card_type_change(*_args):
    if _loading_card:
        return
    desired_show = cardTypeGUI.get() != EVENT_CARD_TYPE
    if showValueSuitGUI.get() != desired_show:
        showValueSuitGUI.set(desired_show)
    else:
        toggle_type_controls()
        update_image()


cardTypeGUI.trace_add("write", _on_card_type_change)
showValueSuitGUI.trace_add("write", lambda *args: (toggle_type_controls(), update_image()))
selectedBackLogoPath.trace_add("write", lambda *args: update_image())
backCardFlagGUI.trace_add("write", lambda *args: update_image())
selectedArtPath.trace_add("write", lambda *args: update_image())
selectedExpansionArtPath.trace_add("write", lambda *args: update_image())
selectedBorderPath.trace_add("write", lambda *args: update_image())


def on_border_color_change(*_args):
    color = borderColorGUI.get().strip()
    if len(color) == 7 and color.startswith("#"):
        update_image()


borderColorGUI.trace_add("write", on_border_color_change)

toggle_type_controls()
update_image()
root.after(120, lambda: (refresh_preview(), _update_scrollregion()))

root.mainloop()
