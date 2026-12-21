### CONFIG FILE ###
# Edit the parameters below to customize card generation.
# 1) Save changes to config file.
# 2) Menu -> Config -> Reload config to apply changes.

from pathlib import Path

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Size and resolution
DPI = 300
CARD_WIDTH_MM = 56
CARD_HEIGHT_MM = 87

SCREEN_SIZE = (800, 600)  # Width, Height in pixels

# Fonts
FONTS = {
    "title": BASE_DIR / "resources" / "fonts" / "title.ttf",
    "subtitle": BASE_DIR / "resources" / "fonts" / "subtitle.ttf",
    # Description text: upright Palatino, like the printed cards
    "body": BASE_DIR / "resources" / "fonts" / "subtitle.ttf",
    # Passive/ability title (the previous italic body font)
    "ability": BASE_DIR / "resources" / "fonts" / "body.ttf",
}

FONT_SIZES = {
    "title": 77,
    "subtitle": 32,
    "body": 36,
    "ability": 38,
    "value": 50,
    "author": 20,
}

TEXT_COLOR = {
    "title": (0, 0, 0, 255),
    "subtitle": (0, 0, 0, 255),
    "body": (0, 0, 0, 255),
    "value": (0, 0, 0, 255),
    "author": (0, 0, 0, 255),
}

# Paths to templates and suits
TEMPLATES = {
    0: BASE_DIR / "resources" / "templates" / "0_action.png",
    1: BASE_DIR / "resources" / "templates" / "1_blue_item.png",
    2: BASE_DIR / "resources" / "templates" / "2_green_item.png",
    3: BASE_DIR / "resources" / "templates" / "3_character3.png",
    4: BASE_DIR / "resources" / "templates" / "4_character4.png",
    5: BASE_DIR / "resources" / "templates" / "5_character5.png",
    6: BASE_DIR / "resources" / "templates" / "6_character6.png",
}

SUITS = {
    0: BASE_DIR / "resources" / "suits" / "hearts.png",
    1: BASE_DIR / "resources" / "suits" / "clubs.png",
    2: BASE_DIR / "resources" / "suits" / "diamonds.png",
    3: BASE_DIR / "resources" / "suits" / "spades.png",
}

# Vignette
VIGNETTE_FLAG = True
VIGNETTE_COLOR = (255, 255, 255, 255) 
VIGNETTE_MARGIN = 30
VALUE_OUTLINE_WIDTH = 3

# Other paths
APP_ICON_PATH = BASE_DIR / "bang.ico"
BORDER_PATH = BASE_DIR / "resources" / "misc" / "border.png"
BACK_PLAYING_PATH = BASE_DIR / "resources" / "misc" / "back-playing.png"
BACK_CHARACTER_PATH = BASE_DIR / "resources" / "misc" / "back-character.png"
DEFAULT_ART_PATH = BASE_DIR / "resources" / "misc" / "default-art.png"
DEFAULT_EXP_ART_PATH = BASE_DIR / "resources" / "misc" / "krtek.png"
BOOK_ICON_PATH = BASE_DIR / "resources" / "misc" / "book.png"
RANGE_DIGIT_FONT = BASE_DIR / "resources" / "fonts" / "range_digit.ttf"
DRAW_ICON_PATH = BASE_DIR / "resources" / "misc" / "draw.png"
EVERYONE_ICON_PATH = BASE_DIR / "resources" / "misc" / "everyone.png"
HEAL_ICON_PATH = BASE_DIR / "resources" / "misc" / "heal.png"

# Event / "black" cards (High Noon, Fistful of Cards, etc.)
EVENT_CARD_TYPE = 7
DEFAULT_EVENT_BORDER = "#C23B2C"
DEFAULT_EVENT_BORDER_STYLE = "painted_thick"

# Expansion symbol (top-right, overlapping the frame like official cards)
EXPANSION_SIZE_RATIO = 0.16
EXPANSION_X_RATIO = 0.834
EXPANSION_Y_RATIO = 0.012

# Center the text block vertically between the art and the bottom of the frame
TEXT_VERTICAL_CENTER = True
TEXT_BOX_BOTTOM_RATIO = 0.925
# Gap (px) under the passive/ability title before the description starts
ABILITY_TITLE_MARGIN_BOTTOM = 16
# Slightly heavier description text, closer to the printed cards
BODY_BOLDEN = True

# Description side inset as a fraction of card width (smaller = more text per line)
DESCRIPTION_MARGIN_RATIO = 0.15

# UI language ("en" or "cs")
LANGUAGE = "en"

# README file path
README_PATH = BASE_DIR / "README.md"
# Config file path
CONFIG_PATH = BASE_DIR / "config.py"





# Inline icon sizes as a fraction of the card (measured from the original GATLING / REMINGTON cards):
#   heal_w     healing bullet width / card width
#   draw_h     draw-card hand height / card height
#   everyone_w hats width / card width
#   range_d    range circle diameter / card width
ICON_RATIOS = {"heal_w": 0.19, "draw_h": 0.137, "everyone_w": 0.30, "range_d": 0.207}

