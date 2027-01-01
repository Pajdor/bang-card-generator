### CONFIG FILE ###
# Edit the parameters below to customize card generation.
# 1) Save changes to config file.
# 2) Click "Reload config" in the app to apply changes.

import sys
from pathlib import Path

# Project root (resources/, README.md). The code lives in src/; in the PyInstaller exe the
# bundled files are unpacked to sys._MEIPASS instead.
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

# Size and resolution
DPI = 300
CARD_WIDTH_MM = 56
CARD_HEIGHT_MM = 87

# Fonts
FONTS = {
    "title": BASE_DIR / "resources" / "fonts" / "title.ttf",
    "subtitle": BASE_DIR / "resources" / "fonts" / "subtitle.ttf",
    # Description (rich text). subtitle.ttf is Palatino Linotype Regular, body.ttf is Palatino Linotype Italic.
    "body": BASE_DIR / "resources" / "fonts" / "subtitle.ttf",
    "body_italic": BASE_DIR / "resources" / "fonts" / "body.ttf",
    # Optional bold font files. None = fake bold by outlining the regular/italic font.
    "body_bold": None,
    "body_bold_italic": None,
}

FONT_SIZES = {
    "title": 77,
    "subtitle": 32,
    "body": 36,
    "value": 50,
}

TEXT_COLOR = {
    "title": (0, 0, 0, 255),
    "subtitle": (0, 0, 0, 255),
    "body": (0, 0, 0, 255),
    "value": (0, 0, 0, 255),
}

# Colors available in descriptions: [color=red]...[/color]
TEXT_COLORS = {
    "red": (178, 34, 34),
    "blue": (33, 82, 160),
    "green": (46, 125, 50),
    "brown": (121, 85, 46),
}

# Card border: the flat border color of BORDER_TEMPLATE is replaced by the card's border color
BORDER_TEMPLATE = BASE_DIR / "resources" / "templates" / "1_blue_item.png"
BORDER_TEMPLATE_COLOR = (107, 140, 202)  # border color used in BORDER_TEMPLATE
BORDER_COLORS = {  # presets for standard cards
    "brown": (204, 163, 81),
    "blue": (107, 140, 202),
    "green": (165, 186, 26),
    "olive": (163, 155, 104),  # color of the character templates; character cards always use it
    "red": (190, 74, 60),
    "purple": (132, 98, 166),
}
DEFAULT_BORDER_COLOR = "brown"  # for new standard cards

# Suit icons (value & suit corner, and [hearts] etc. in descriptions)
SUITS = {
    0: BASE_DIR / "resources" / "suits" / "hearts.png",
    1: BASE_DIR / "resources" / "suits" / "clubs.png",
    2: BASE_DIR / "resources" / "suits" / "diamonds.png",
    3: BASE_DIR / "resources" / "suits" / "spades.png",
}

# Rule symbol images for descriptions: [bang], [missed], ..., [distance=2] (see richtext.py);
# [check], [card], [cube] and [divider] are drawn in symbols.py
SYMBOLS = {
    name: BASE_DIR / "resources" / "symbols" / f"{name}.png"
    for name in ("distance", "reachable", "all", "player", "discard", "draw", "life", "missed", "bang")
}
SYMBOL_HEIGHT = 1.9  # height of a square rule symbol, relative to the body font size (others: same area)
SUIT_SYMBOL_HEIGHT = 1.0  # suit symbol height in descriptions, relative to the body font size
CUBE_SYMBOL_HEIGHT = 1.0  # [cube] is used inside sentences ("add 3 [cube]"), so it stays text-sized
DIVIDER_WIDTH = 0.78  # dividers span this fraction of the card width, wider than the text (height follows)
TIMER_DIVIDER_PATH = BASE_DIR / "resources" / "symbols" / "divider_timer.png"  # [divider=timer]: with a stopwatch
SYMBOL_LINE_PADDING = 6  # px of space kept around symbols when a line grows to fit them
BOLD_SYMBOL_SCALE = 1.5  # bold symbols ([b][bang][/b]) are this much bigger; [divider] ignores bold
EDITOR_SYMBOL_SCALE = 0.7  # the editor shows symbols smaller than the card so lines stay readable

# Character health: one bullet per point on the right border, wrapping into extra columns.
# Positions and sizes are fractions of the card width (X, WIDTH, COLUMN_STEP) or height (TOP, STEP, BOTTOM).
HEALTH_BULLET_PATH = BASE_DIR / "resources" / "misc" / "bullet.png"
HEALTH_BULLET_WIDTH = 0.167
HEALTH_X = 0.807
HEALTH_TOP = 0.078  # first column (on the border, next to the title)
HEALTH_EXTRA_COLUMN_TOP = 0.2  # further columns start below the title
HEALTH_BOTTOM = 0.57  # bullets end above the description; rows squeeze together to fit
HEALTH_STEP = 0.0487  # preferred distance between bullets
HEALTH_PER_COLUMN = 10
HEALTH_COLUMN_STEP = 0.18

# Shop cards: background images per frame color and an empty gold nugget for the price.
# Made by tools/make_shop_assets.py; you can replace the PNGs with your own artwork.
SHOP_FRAME_PATHS = {
    "brown": BASE_DIR / "resources" / "templates" / "shop_brown.png",
    "black": BASE_DIR / "resources" / "templates" / "shop_black.png",
}  # keys: card_model.SHOP_BORDER_COLORS
SHOP_FRAME_COLORS = {"brown": (139, 92, 42), "black": (28, 26, 24)}  # swatches in the app, ink in the generator
SHOP_TEXT_MARGIN = 0.12  # left/right margin of the (left-aligned) description, relative to the card width
PRICE_BADGE_PATH = BASE_DIR / "resources" / "misc" / "price_badge.png"
PRICE_BADGE_CENTER = (0.89, 0.925)  # relative to card width / height
PRICE_BADGE_SIZE = 0.125  # badge width relative to the card width

# Vignette
VIGNETTE_FLAG = True
VIGNETTE_COLOR = (255, 255, 255, 255)
VIGNETTE_MARGIN = 30
VALUE_OUTLINE_WIDTH = 3

# Other paths
BORDER_PATH = BASE_DIR / "resources" / "misc" / "border.png"
BACK_PLAYING_PATH = BASE_DIR / "resources" / "misc" / "back-playing.png"
BACK_CHARACTER_PATH = BASE_DIR / "resources" / "misc" / "back-character.png"
BACK_SHOP_PATH = BASE_DIR / "resources" / "misc" / "back-shop.png"  # from a scan of a Gold Rush card back
DEFAULT_ART_PATH = BASE_DIR / "resources" / "misc" / "default-art.png"

# README file path
README_PATH = BASE_DIR / "README.md"
# Config file path
CONFIG_PATH = Path(__file__).resolve()
