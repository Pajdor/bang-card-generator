"""Card rendering: builds the print-ready card image with Pillow. No GUI code here."""
import re
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config
import richtext
import symbols
from card_model import CHARACTER, SHOP, STANDARD, Card


def card_size() -> tuple[int, int]:
    """Card size in pixels at config.DPI."""
    return int(config.CARD_WIDTH_MM * config.DPI / 25.4), int(config.CARD_HEIGHT_MM * config.DPI / 25.4)


def generate_card(card: Card, art_path, include_back: bool = False) -> Image.Image:
    """Render `card` (front, plus its back on the right if `include_back`) as an RGB image."""
    card = card.normalized()
    width, height = card_size()
    is_standard = card.kind == STANDARD
    is_character = card.kind == CHARACTER
    is_shop = card.kind == SHOP
    # Titles shrink to fit: inside the border, and left of the health bullets on character cards
    title_room = 2 * (config.HEALTH_X - 0.5) * width - 0.04 * width if is_character else 0.8 * width
    title_font = _fitted_font(config.FONTS["title"], config.FONT_SIZES["title"], card.title, title_room)
    subtitle_font = _fitted_font(config.FONTS["subtitle"], config.FONT_SIZES["subtitle"], card.subtitle.upper(),
                                 title_room)
    has_subtitle = bool(card.subtitle.strip())

    art_x = int((0.2 if is_character else 0.17) * width)
    art_y = int((0.20 if has_subtitle else 0.175) * height)
    art_size = (width - 2 * art_x, width - 2 * art_x)

    if is_shop:
        face = _shop_face(card.border_color, (width, height)).copy()
    else:
        face = _border_face(card.border_color, (width, height))
    draw = ImageDraw.Draw(face)
    draw.text((width // 2, int(0.12 * height)), card.title, fill=config.TEXT_COLOR["title"], font=title_font,
              anchor="mm")
    if has_subtitle:
        draw.text((width / 2, int(0.175 * height)), card.subtitle.upper(), fill=config.TEXT_COLOR["subtitle"],
                  font=subtitle_font, anchor="mm")

    art = _artwork(str(art_path), art_size)
    face.paste(art, (art_x, art_y), art)

    if is_standard:
        _draw_value_and_suit(face, draw, card.value, card.suit, (int(0.11 * width), int(0.94 * height)))

    border = Image.open(config.BORDER_PATH).convert("RGBA").resize((width, height), Image.LANCZOS)
    face.paste(border, (0, 0), mask=border)

    description_top = int(art_y + art_size[1] + 0.02 * height)
    if is_shop:  # left-aligned text, like the printed shop cards
        margin = int(config.SHOP_TEXT_MARGIN * width)
        _draw_description(face, draw, card.description, top=description_top, max_width=width - 2 * margin,
                          left=margin)
        badge = _price_badge(card.price, int(config.PRICE_BADGE_SIZE * width))
        center_x, center_y = config.PRICE_BADGE_CENTER
        face.alpha_composite(badge, (int(center_x * width - badge.width / 2), int(center_y * height - badge.height / 2)))
    else:
        _draw_description(face, draw, card.description, top=description_top, max_width=width - 2 * art_x)
    if is_character:
        _draw_health(face, card.health)

    if include_back:
        backs = {CHARACTER: config.BACK_CHARACTER_PATH, SHOP: config.BACK_SHOP_PATH}
        back_path = backs.get(card.kind, config.BACK_PLAYING_PATH)
        back = Image.open(back_path).convert("RGBA").resize((width, height), Image.LANCZOS)
        back.paste(border, (0, 0), mask=border)
        result = Image.new("RGBA", (width * 2, height), (255, 255, 255, 255))
        result.paste(face, (0, 0), mask=face)
        result.paste(back, (width, 0), mask=back)
    else:
        result = Image.new("RGBA", (width, height), (255, 255, 255, 255))
        result.paste(face, (0, 0), mask=face)
    return result.convert("RGB")


# ----- border -----
def _border_face(color_name, size):
    """Blank card face: the border template with its border recolored."""
    template, mask = _border_template(str(config.BORDER_TEMPLATE), tuple(config.BORDER_TEMPLATE_COLOR), size)
    color = config.BORDER_COLORS.get(color_name) or next(iter(config.BORDER_COLORS.values()))
    solid = Image.new("RGBA", size, tuple(color) + (255,))
    solid.putalpha(template.getchannel("A"))
    return Image.composite(solid, template, mask)


@lru_cache(maxsize=4)
def _border_template(path, template_color, size):
    """Resized template plus a mask of how strongly each pixel is border (0 = white, 255 = border)."""
    template = Image.open(path).convert("RGBA").resize(size, Image.LANCZOS)
    channel = min(range(3), key=lambda c: template_color[c])  # channel with the most contrast to white
    span = max(1, 255 - template_color[channel])
    mask = template.getchannel(channel).point(lambda v: max(0, min(255, (255 - v) * 255 // span)))
    return template, mask


# ----- shop cards -----
@lru_cache(maxsize=4)
def _shop_face(color_name, size):
    """Blank shop card face: the background image for the frame color (config.SHOP_FRAME_PATHS)."""
    path = config.SHOP_FRAME_PATHS.get(color_name) or next(iter(config.SHOP_FRAME_PATHS.values()))
    return Image.open(path).convert("RGBA").resize(size, Image.LANCZOS)


@lru_cache(maxsize=16)
def _price_badge(price, width):
    """The gold nugget (config.PRICE_BADGE_PATH) with the price drawn on it in bold black."""
    badge = Image.open(config.PRICE_BADGE_PATH).convert("RGBA")
    badge = badge.resize((width, round(badge.height * width / badge.width)), Image.LANCZOS)
    text = str(price)
    font_path = config.FONTS["subtitle"]
    left, top, right, bottom = _font(font_path, 100).getbbox("8")
    font = _font(font_path, max(8, round(100 * badge.height * 0.5 / (bottom - top))))
    if font.getlength(text) > badge.width * 0.62:  # two digits: keep them on the nugget
        font = _font(font_path, max(8, round(font.size * badge.width * 0.62 / font.getlength(text))))
    ImageDraw.Draw(badge).text((badge.width / 2, badge.height * 0.52), text, font=font, fill=(0, 0, 0, 255),
                               anchor="mm", stroke_width=max(1, round(badge.width * 0.02)),
                               stroke_fill=(0, 0, 0, 255))
    return badge


# ----- artwork, value & suit, health -----
def _artwork(path, size):
    art = Image.open(path).convert("RGBA").resize(size, Image.LANCZOS)
    if config.VIGNETTE_FLAG:
        white_bg = Image.new("RGBA", size, config.VIGNETTE_COLOR)
        mask = Image.new("L", size, 255)
        margin = config.VIGNETTE_MARGIN
        ImageDraw.Draw(mask).rectangle([margin, margin, size[0] - margin, size[1] - margin], fill=0)
        art = Image.composite(white_bg, art, mask.filter(ImageFilter.GaussianBlur(radius=30)))
    return art


def _draw_value_and_suit(face, draw, value, suit, position):
    value_font = _font(config.FONTS["subtitle"], config.FONT_SIZES["value"])
    spacing_font = _font(config.FONTS["subtitle"], config.FONT_SIZES["subtitle"])
    icon_size = int(config.FONT_SIZES["value"] / 1.3)
    icon = _suit_icon(suit, icon_size)
    offset = 14 if value == "10" else 8
    face.paste(icon, (int(position[0] + spacing_font.getlength(value) / 2 + offset),
                      int(position[1] - config.FONT_SIZES["value"] / 2)), mask=icon)
    outline = config.VALUE_OUTLINE_WIDTH
    for dx in range(-outline, outline + 1):
        for dy in range(-outline, outline + 1):
            if dx or dy:
                draw.text((position[0] + dx, position[1] + dy), value.upper(), fill=(255, 255, 255, 255),
                          font=value_font, anchor="mm")
    draw.text(position, value.upper(), fill=config.TEXT_COLOR["value"], font=value_font, anchor="mm")


def _draw_health(face, health):
    width, height = face.size
    bullet = _bullet(int(config.HEALTH_BULLET_WIDTH * width))
    per_column = config.HEALTH_PER_COLUMN
    for index in range(health):
        column, row = divmod(index, per_column)
        rows = min(per_column, health - column * per_column)  # bullets in this column
        top = (config.HEALTH_TOP if column == 0 else config.HEALTH_EXTRA_COLUMN_TOP) * height
        room = config.HEALTH_BOTTOM * height - top - bullet.height
        step = min(config.HEALTH_STEP * height, room / (rows - 1)) if rows > 1 else 0
        x = config.HEALTH_X * width - column * config.HEALTH_COLUMN_STEP * width
        face.alpha_composite(bullet, (int(x), int(top + row * step)))  # later bullets overlap earlier ones


@lru_cache(maxsize=8)
def _bullet(width):
    bullet = Image.open(config.HEALTH_BULLET_PATH).convert("RGBA")
    return bullet.resize((width, round(bullet.height * width / bullet.width)), Image.LANCZOS)


@lru_cache(maxsize=16)
def _suit_icon(suit, size):
    return Image.open(config.SUITS[suit]).convert("RGBA").resize((size, size), Image.LANCZOS)


# ----- rich text description -----
@lru_cache(maxsize=32)
def _font(path, size):
    return ImageFont.truetype(str(path), size)


def _fitted_font(path, size, text, max_width, min_scale=0.5):
    """The font at `size`, or smaller (down to min_scale) until `text` fits in `max_width`."""
    font, min_size = _font(path, size), int(size * min_scale)
    while size > min_size and text and font.getlength(text) > max_width:
        size -= 2
        font = _font(path, size)
    return font


def _body_font(style):
    """(font, fake_bold) for a rich text style."""
    key = {(False, False): "body", (False, True): "body_italic",
           (True, False): "body_bold", (True, True): "body_bold_italic"}[(style.bold, style.italic)]
    path = config.FONTS.get(key)
    if path:
        return _font(path, config.FONT_SIZES["body"]), False
    # No bold font file configured: outline the regular/italic font instead
    return _font(config.FONTS["body_italic" if style.italic else "body"], config.FONT_SIZES["body"]), style.bold


def _layout(markup, max_width, block_width=None):
    """Wrap rich text into lines of (kind, content, style, width) items; words never split across lines.

    kind is "text" (content = string), "symbol" (content = RGBA image already scaled for the card),
    or "block" (an image on a row of its own, e.g. [divider]).
    """
    items = []  # "word" groups (glued pieces without spaces between), "space", "newline" or "block"
    for segment in richtext.parse(markup):
        if isinstance(segment, richtext.Symbol):
            if segment.name in richtext.BLOCK_SYMBOLS:
                height = symbols.block_height(segment.name, segment.value, block_width or max_width)
            else:
                height = symbols.symbol_height(segment.name, segment.value, config.FONT_SIZES["body"], segment.bold)
            image = symbols.scaled_symbol(segment.name, segment.value, height)
            if segment.name in richtext.BLOCK_SYMBOLS:
                items.append(["block", [("block", image, None, image.width)]])
                continue
            piece = ("symbol", image, None, image.width)
            if items and items[-1][0] == "word":
                items[-1][1].append(piece)
            else:
                items.append(["word", [piece]])
            continue
        for line_index, line in enumerate(segment.text.split("\n")):
            if line_index:
                items.append(["newline"])
            for text in re.findall(r"\S+|\s+", line):
                font, fake_bold = _body_font(segment.style)
                piece = ("text", text, segment.style, font.getlength(text) + (2 if fake_bold else 0))
                if text.isspace():
                    items.append(["space", [piece]])
                elif items and items[-1][0] == "word":
                    items[-1][1].append(piece)
                else:
                    items.append(["word", [piece]])

    lines, width = [[]], 0
    after_block = False
    for item in items:
        if item[0] == "newline":
            if not after_block:  # a line break typed right after a block row is already implied
                lines.append([])
                width = 0
            after_block = False
            continue
        if item[0] == "block":  # e.g. [divider]: a row of its own
            if any(piece[0] != "text" or not piece[1].isspace() for piece in lines[-1]):
                lines.append([])
            lines[-1] = list(item[1])
            lines.append([])
            width = 0
            after_block = True
            continue
        after_block = False
        item_width = sum(piece[3] for piece in item[1])
        if item[0] == "space" and not lines[-1]:
            continue  # no leading spaces
        if item[0] == "word" and lines[-1] and width + item_width > max_width:
            lines.append([])
            width = 0
        lines[-1].extend(item[1])
        width += item_width
    if after_block and not lines[-1]:
        lines.pop()  # nothing follows the block row
    for line in lines:  # drop trailing spaces
        while line and line[-1][0] == "text" and line[-1][1].isspace():
            line.pop()
    return lines


def _draw_description(face, draw, markup, top, max_width, left=None):
    """Draw the description from `top`; lines are centered, or start at x = `left` (block rows stay centered)."""
    base_font, _ = _body_font(richtext.Style())
    text_height = base_font.getbbox("Ay")[3] + 3
    y = top
    for line in _layout(markup, max_width, block_width=face.width * config.DIVIDER_WIDTH):
        # Lines holding large symbols grow so the symbols never overlap neighbouring lines
        symbol_heights = [piece[1].height + config.SYMBOL_LINE_PADDING for piece in line if piece[0] != "text"]
        line_height = max([text_height, *symbol_heights])
        text_offset = (line_height - text_height) / 2
        is_block = any(piece[0] == "block" for piece in line)
        x = (face.width - sum(piece[3] for piece in line)) / 2 if left is None or is_block else left
        for kind, content, style, piece_width in line:
            if kind != "text":  # symbols are centered on the line
                face.paste(content, (int(x), int(y + (line_height - content.height) / 2)), mask=content)
            else:
                font, fake_bold = _body_font(style)
                color = config.TEXT_COLORS.get(style.color, config.TEXT_COLOR["body"])
                draw.text((x, y + text_offset), content, font=font, fill=tuple(color),
                          stroke_width=1 if fake_bold else 0, stroke_fill=tuple(color))
            x += piece_width
        y += line_height
