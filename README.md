# Bang! Card Generator

A desktop GUI application for creating **custom Bang! card game cards** with accurate physical dimensions and print-ready output. Design standard, character and shop cards with your own artwork, titles and rich-text descriptions, organize them in collections, and export print-ready images at a fixed DPI.

Built with **Python**, **CustomTkinter**, **Pillow (PIL)** and **SQLite**.

---

## Features

- Three kinds of cards:
  - **Standard cards**: value & suit
  - **Character cards**: health from 1 to 20, shown as bullets
  - **Shop cards**: a price from 1 to 10 on a gold nugget, brown or black hand-inked frame
- Every card has a title and artwork; subtitle and description are optional
- Standard cards choose a border color (brown, blue, green, olive, red, purple);
  character cards always use the olive border of the character templates;
  shop cards have their own cream, hand-inked frame (a background image) and left-aligned text
- Rich-text descriptions: bold, italic, colored text and inline suit symbols
- Cards are saved in collections (SQLite) and autosaved while editing
- Optional vignette effect on artwork
- Automatic live preview while editing
- Print-ready export at configurable DPI (default: 300 DPI), optionally with the card back
- Centralized configuration via `src/config.py`

---

## Card Structure

| Field | Standard card | Character card | Shop card |
|---|---|---|---|
| Title | required | required | required |
| Artwork | required (built-in default until you import one) | required | required |
| Border color | required (preset) | fixed: olive (character template color) | frame: brown or black |
| Value & suit | required | — | — |
| Health (1–20) | — | required | — |
| Price (1–10) | — | — | required |
| Subtitle | optional | optional | optional |
| Description (rich text) | optional | optional | optional |

"Include card back" is an export option for all cards, not part of a card.

Descriptions are stored as simple markup, which you can also type directly:
`[b]bold[/b]`, `[i]italic[/i]`, `[color=red]red[/color]`, and `[[` for a literal `[`.
Text colors are defined in `config.TEXT_COLORS`.

Inline symbols (also available as toolbar buttons in the description editor):

| Markup | Symbol |
|---|---|
| `[hearts]` `[diamonds]` `[clubs]` `[spades]` | Suits |
| `[bang]` | BANG! |
| `[missed]` | Missed! |
| `[draw]` | Draw a card |
| `[discard]` | Discard a card |
| `[life]` | Regain one life point |
| `[player]` | Any one player |
| `[reachable]` | Any one player at a reachable distance |
| `[all]` | All other players |
| `[distance=2]` | A player at distance 2 (any number 1–99) |
| `[check=hearts]` `[check=spades:2-9]` `[check=10-A]` | "Draw!" check card: a suit and/or a value range |
| `[card]` `[card=2]` | Any card(s) from your hand (1–5) |
| `[cube]` | Cube (Armed & Dangerous) |
| `[divider]` | Divider line between two effects (always on its own row) |
| `[divider=timer]` | Divider with a stopwatch in the middle (own row) |

Rule symbol images live in `resources/symbols/` (from the Bang! rules on rules.dized.com).
`distance.png` is a blank target; the number is drawn on it when rendering.
Bold symbols (`[b][bang][/b]`, or select a symbol and press **B** / Ctrl+B) are drawn 1.5× bigger (`BOLD_SYMBOL_SCALE` in `config.py`); the divider ignores bold.
The check card, hand cards, cube and divider are drawn in code (`symbols.py`), so they stay sharp at any size.
Symbol sizes are set in `config.py` (`SYMBOL_HEIGHT` and friends).

---

## Requirements

- Python **3.10+**
- Required Python packages (install into a virtual environment):

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

Tkinter is included with most standard Python installations.

---

## Running the Application

Clone or download the project, then run:

```bash
python src/bang_card_generator.py
```

---

## How It Works

1. Create a **collection** and add a card (standard, character or shop) to it
2. Choose **Standard**, **Character** or **Shop**
3. Set **value & suit** (standard), **health** (character) or **price** and frame color (shop)
4. Pick a **border color** and import **artwork** (PNG or JPG)
5. Enter the **title**, and optionally a **subtitle** and a formatted **description**
6. Preview updates automatically and every change is saved
7. Export the final card as **PNG or JPG**, with or without the **card back**

Exported images are saved with the configured DPI for printing.

---

## DPI & Physical Size

Card dimensions are defined in **millimeters** and converted to pixels using:

```
pixels = mm × DPI / 25.4
```

This guarantees correct physical size when printing.

You can change:
- Card size (mm)
- DPI
- Font sizes
- Colors

inside `config.py`.

---

## Configuration (`src/config.py`)

All visual and layout settings are centralized:

- Card dimensions (mm)
- DPI
- Font paths & sizes (including optional bold fonts for descriptions)
- Text colors, and the colors available in descriptions (`TEXT_COLORS`)
- Border template and border color presets (`BORDER_COLORS`)
- Health bullet image, position and column wrapping
- Suit icons
- Card backs
- Vignette settings
- Default artwork path

You can edit the config with the **Edit config** button and apply changes live with **Reload config**
(both only when running the script, not the exe).

---

## Collections & Saved Cards

Cards are saved in **collections**, shown in the left sidebar:

- **+ New** creates a collection; **+** next to a collection adds a card to it
- **⋯** next to a collection: add card, add character card, add shop card, rename, delete
- Right-click a card: duplicate, delete
- Selecting a card loads it into the editor; every change is **saved automatically**
- The last opened card is reopened on the next start

On first run the app creates a `data/` folder next to the script (or next to the `.exe`):

```
data/
├── cards.db     SQLite database with collections and cards
└── artwork/     copies of imported artwork, referenced from cards.db
```

Imported images are copied into `data/artwork/`, so cards keep working if the original file is moved or deleted.
Artwork no longer used by any card is removed automatically. Use **Open data folder** in the sidebar to find it;
back up the whole `data/` folder to back up your cards. `data/` is ignored by git.

---

## Project Structure

```
src/
├── bang_card_generator.py   app window (CustomTkinter)
├── rich_text_editor.py      description editor widget
├── card_model.py            card data structure
├── card_renderer.py         draws cards with Pillow (no GUI code)
├── richtext.py              description markup format
├── symbols.py               inline symbol images (suits, rule symbols, drawn symbols)
├── data_access/
│   ├── storage.py           SQLite collections/cards + artwork files
│   └── migrations.py        database schema and upgrades of older databases
└── config.py                visual and layout settings
tools/
└── make_shop_assets.py      generates the shop frame backgrounds and the gold nugget (run once)
resources/
├── templates/   card border templates (1_blue_item.png is recolored for every border color),
│                shop_brown.png / shop_black.png shop card backgrounds
├── suits/       hearts, clubs, diamonds, spades
├── fonts/       title.ttf, subtitle.ttf, body.ttf
└── misc/        border, card backs (back-shop.png: cleaned-up scan of a Gold Rush back), default artwork,
                 health bullet, price_badge.png (empty gold nugget)
```

---

## Notes & Tips

- The preview is **scaled down** for screen display; exports are full resolution
- Use high-resolution artwork for best print quality
- Text wrapping is calculated dynamically based on font metrics
- Card back type is selected automatically: playing back for standard cards, character back for character cards, Gold Rush back for shop cards
- Long titles shrink automatically to fit the card

---

## Disclaimer

This is a **fan-made tool** for personal and creative use. Bang! is a trademark of its respective owners.

---

## Possible Future Improvements

- Zoom slider for preview
- Drag & drop artwork import
- Batch card generation
- PDF export with crop marks
- Localization support

---

Enjoy creating your custom Bang! cards

