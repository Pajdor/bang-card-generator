import importlib
import random
import subprocess
import sys
import textwrap
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import (
    Image,
    ImageDraw,
    ImageFont,
    ImageFilter,
    ImageTk,
)

import config

def generate_card(card_type, art, cardValue, cardSuit, title, subtitle, author, description, backCardFlag, expansionArt, return_pil):
    ### 1. SETUP - fonts, sizes, positions, paths
    fontTitle = ImageFont.truetype(config.FONTS["title"], config.FONT_SIZES["title"])
    fontSub = ImageFont.truetype(config.FONTS["subtitle"], config.FONT_SIZES["subtitle"])
    fontBody = ImageFont.truetype(config.FONTS["body"], config.FONT_SIZES["body"])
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

    if card_type in [0, 1, 2]:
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
    
    expArt_x, expArt_y = int(0.79 * cardWidth), int(0.021 * cardHeight)
    expansionArtSize = (int(0.15 * cardWidth), int(0.15 * cardWidth))
    artSize = (cardWidth - 2 * art_x, cardWidth - 2 * art_x)
    textStart_y= int(art_y + artSize[0] + 0.02 * cardHeight)
    textWidthPixels = cardWidth - (2 * art_x)

    ### 2. CREATE FACE CARD
    # Import template
    faceCard = Image.open(config.TEMPLATES[card_type]).convert("RGBA")
    faceCard = faceCard.resize((cardWidth, cardHeight), Image.LANCZOS)
    draw = ImageDraw.Draw(faceCard)

    # Add title
    draw.text(titlePosition, title, fill=config.TEXT_COLOR["title"], font=fontTitle, anchor="mm")

    # Add subtitle if provided
    if subtitleFlag:
        draw.text(subtitlePosition, subtitle.upper(), fill=config.TEXT_COLOR["subtitle"], font=fontSub, anchor="mm")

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

    # Add expansion art if provided
    if expansionArt:
        expArtImg = Image.open(expansionArt).convert("RGBA")
        expArtImg = expArtImg.resize((expansionArtSize), Image.LANCZOS)
        faceCard.paste(expArtImg, (expArt_x, expArt_y), expArtImg)


    # Add card value and suit (if applicable)
    if cardValueSuitFlag:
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
    
    ## Add border
    borderImg = Image.open(config.BORDER_PATH).convert("RGBA")
    borderImg = borderImg.resize((cardWidth, cardHeight), Image.LANCZOS)
    faceCard.paste(borderImg, (0,0), mask=borderImg)
    ## Add description text

    # Guess max chars per line based on average character width
    avgCharWidth = fontBody.getlength("x")
    max_chars = int(textWidthPixels / avgCharWidth)
    current_y = textStart_y
    lineHeight = fontBody.getbbox("Ay")[3] + 3
    
    # Add description with word wrapping
    paragraphs = description.splitlines()

    for para in paragraphs:
        if para.strip() == "":
            # Empty line → vertical spacing
            current_y += lineHeight
            continue

        wrapped_lines = textwrap.wrap(para, width=max_chars)

        for line in wrapped_lines:
            line_w = fontBody.getlength(line)
            line_x = (cardWidth - line_w) / 2
            draw.text((line_x, current_y), line, font=fontBody, fill=config.TEXT_COLOR["body"])
            current_y += lineHeight

    ### 3. CREATE BACK CARD (if requested)
    if backCardFlag:
        if cardValueSuitFlag:
            backCard = Image.open(config.BACK_PLAYING_PATH).convert("RGBA")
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
# README / config buttons. Hidden in the PyInstaller exe (sys.frozen), which runs from a temp
# folder without README.md or an editable config.py.
SHOW_DEV_TOOLS = not getattr(sys, "frozen", False)

CARD_TYPES = [
    ("Action", 0),
    ("Blue item", 1),
    ("Green item", 2),
    ("Character (3 lives)", 3),
    ("Character (4 lives)", 4),
    ("Character (5 lives)", 5),
    ("Character (6 lives)", 6),
]
CARD_VALUES = ["Random", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
PLAYING_CARD_TYPES = (0, 1, 2)  # card types that show a value and suit
PREVIEW_HEIGHT = 500  # on-screen preview height in px; exports are always full resolution
FIELD_WIDTH = 260
MUTED_TEXT = ("gray40", "gray65")
OUTLINE_TEXT = ("gray20", "gray85")
IMAGE_FILETYPES = [
    ("All supported files", "*.png *.jpg"),
    ("PNG files", "*.png"),
    ("JPG files", "*.jpg"),
    ("All files", "*.*"),
]


def choose_file(selectedPath):
    file_path = filedialog.askopenfilename(title="Select a file", filetypes=IMAGE_FILETYPES)
    if file_path:
        selectedPath.set(file_path)


def render_card():
    return generate_card(
        cardTypeGUI.get(), selectedArtPath.get(), cardValueGUI.get(), cardSuitGUI.get(),
        titleGUI.get(), subtitleGUI.get(), authorGUI.get(), descripGUI.get("1.0", "end-1c"),
        backCardFlagGUI.get(), selectedExpansionArtPath.get(),
        return_pil=True,
    )


def update_image():
    pil_img = render_card()
    scale = PREVIEW_HEIGHT / pil_img.height
    preview = ctk.CTkImage(
        light_image=pil_img, dark_image=pil_img,
        size=(round(pil_img.width * scale), PREVIEW_HEIGHT),
    )
    preview_label.configure(image=preview)
    preview_info.configure(text=f"{config.CARD_WIDTH_MM} × {config.CARD_HEIGHT_MM} mm · {config.DPI} DPI")


def save_image():
    file_path = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[("PNG files", "*.png"), ("JPG files", "*.jpg"), ("All files", "*.*")],
    )
    if not file_path:  # dialog cancelled
        return
    render_card().save(file_path, dpi=(config.DPI, config.DPI))


def toggle_value_suit_visibility(*_):
    state = "normal" if cardTypeGUI.get() in PLAYING_CARD_TYPES else "disabled"
    card_value.configure(state=state)
    for button in suit_buttons:
        button.configure(state=state)


def highlight_selected_suit(*_):
    selected_color = ctk.ThemeManager.theme["CTkButton"]["fg_color"]
    for index, button in enumerate(suit_buttons):
        button.configure(border_color=selected_color if index == cardSuitGUI.get() else ("gray75", "gray30"))


def show_file_name(path_var, label, empty_text):
    path = path_var.get()
    label.configure(text=Path(path).name if path else empty_text)


def open_readme():
    webbrowser.open(config.README_PATH.as_uri())


def edit_config():
    editor = "notepad" if sys.platform == "win32" else "gedit"
    subprocess.Popen([editor, str(config.CONFIG_PATH)])


def reload_config():
    importlib.reload(config)
    update_image()


def section(parent, title):
    """Rounded panel with a heading; returns the frame that holds the section's widgets."""
    panel = ctk.CTkFrame(parent, corner_radius=12)
    panel.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(panel, text=title, font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(
        fill="x", padx=14, pady=(10, 4)
    )
    body = ctk.CTkFrame(panel, fg_color="transparent")
    body.pack(fill="x", padx=14, pady=(0, 12))
    return body


def labeled_entry(parent, label, default):
    ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", pady=(4, 0))
    entry = ctk.CTkEntry(parent, width=FIELD_WIDTH)
    entry.insert(0, default)
    entry.pack(fill="x")
    return entry


def outline_button(parent, text, command, **kwargs):
    return ctk.CTkButton(
        parent, text=text, command=command, fg_color="transparent", border_width=1,
        text_color=OUTLINE_TEXT, hover_color=("gray80", "gray25"), **kwargs
    )


# ---------- GUI ----------
ctk.set_appearance_mode("system")
ctk.set_default_color_theme("gold")
# The gold theme's light text is hard to read on gold buttons; use dark text instead.
for themed_widget in ("CTkButton", "CTkOptionMenu"):
    ctk.ThemeManager.theme[themed_widget]["text_color"] = ["gray10", "gray10"]

root = ctk.CTk()
root.title("Bang! Card Generator")
root.resizable(False, False)
icon_path = config.BASE_DIR / "bang.ico"
if sys.platform == "win32" and icon_path.exists():
    root.iconbitmap(str(icon_path))

settings_column = ctk.CTkFrame(root, fg_color="transparent")
settings_column.grid(row=0, column=0, sticky="n", padx=(16, 8), pady=16)
text_column = ctk.CTkFrame(root, fg_color="transparent")
text_column.grid(row=0, column=1, sticky="n", padx=8, pady=16)

# Card type
type_section = section(settings_column, "Card type")
cardTypeGUI = tk.IntVar(value=0)
for label, value in CARD_TYPES:
    ctk.CTkRadioButton(type_section, text=label, variable=cardTypeGUI, value=value).pack(anchor="w", pady=3)

# Value & suit
value_section = section(settings_column, "Value & suit")
cardValueGUI = tk.StringVar(value="Random")
card_value = ctk.CTkOptionMenu(
    value_section, values=CARD_VALUES, variable=cardValueGUI, command=lambda _: update_image()
)
card_value.pack(fill="x")
suits_row = ctk.CTkFrame(value_section, fg_color="transparent")
suits_row.pack(anchor="w", pady=(10, 0))
cardSuitGUI = tk.IntVar(value=0)
suit_buttons = []
for index in sorted(config.SUITS):  # 0 hearts, 1 clubs, 2 diamonds, 3 spades
    with Image.open(config.SUITS[index]) as suit_img:
        icon = ctk.CTkImage(suit_img.convert("RGBA"), size=(26, 26))
    button = ctk.CTkButton(
        suits_row, image=icon, text="", width=46, height=46, corner_radius=8, border_width=2,
        fg_color="transparent", hover_color=("gray80", "gray25"),
        command=lambda i=index: cardSuitGUI.set(i),
    )
    button.pack(side="left", padx=(0, 8))
    suit_buttons.append(button)

# Artwork
art_section = section(settings_column, "Artwork")
selectedArtPath = tk.StringVar(value=str(config.DEFAULT_ART_PATH))
ctk.CTkButton(art_section, text="Import artwork…", command=lambda: choose_file(selectedArtPath)).pack(fill="x")
art_name = ctk.CTkLabel(art_section, text="", text_color=MUTED_TEXT, anchor="w", wraplength=220, justify="left")
art_name.pack(fill="x", pady=(2, 8))

selectedExpansionArtPath = tk.StringVar(value="")
expansion_row = ctk.CTkFrame(art_section, fg_color="transparent")
expansion_row.pack(fill="x")
ctk.CTkButton(
    expansion_row, text="Import expansion art…", command=lambda: choose_file(selectedExpansionArtPath)
).pack(side="left", fill="x", expand=True)
outline_button(expansion_row, "✕", lambda: selectedExpansionArtPath.set(""), width=32).pack(side="left", padx=(6, 0))
expansion_name = ctk.CTkLabel(art_section, text="", text_color=MUTED_TEXT, anchor="w", wraplength=220, justify="left")
expansion_name.pack(fill="x", pady=(2, 0))

# Text
text_section = section(text_column, "Text")
titleGUI = labeled_entry(text_section, "Title", "Bang")
subtitleGUI = labeled_entry(text_section, "Subtitle (optional)", "Subtitle")
authorGUI = labeled_entry(text_section, "Author (optional)", "Author")
ctk.CTkLabel(text_section, text="Description", anchor="w").pack(fill="x", pady=(4, 0))
descripGUI = ctk.CTkTextbox(text_section, width=FIELD_WIDTH, height=130, wrap="word", border_width=2)
descripGUI.insert("1.0", "Description text goes here.")
descripGUI.pack(fill="x")

# Export
export_section = section(text_column, "Export")
backCardFlagGUI = tk.BooleanVar(value=True)
ctk.CTkSwitch(
    export_section, text="Include card back", variable=backCardFlagGUI, onvalue=True, offvalue=False
).pack(anchor="w")
ctk.CTkButton(
    export_section, text="Export card…", height=40, font=ctk.CTkFont(size=14, weight="bold"), command=save_image
).pack(fill="x", pady=(12, 0))

# Config tools + theme switcher
if SHOW_DEV_TOOLS:
    tools_row = ctk.CTkFrame(text_column, fg_color="transparent")
    tools_row.pack(fill="x", pady=(0, 8))
    for text, command in (("README", open_readme), ("Edit config", edit_config), ("Reload config", reload_config)):
        outline_button(tools_row, text, command, width=80, height=28).pack(side="left", expand=True, fill="x", padx=2)
appearance_row = ctk.CTkFrame(text_column, fg_color="transparent")
appearance_row.pack(fill="x")
ctk.CTkLabel(appearance_row, text="Appearance", text_color=MUTED_TEXT).pack(side="left", padx=(2, 0))
ctk.CTkOptionMenu(appearance_row, values=["System", "Light", "Dark"], width=110, command=ctk.set_appearance_mode).pack(
    side="right", padx=(0, 2)
)

# Preview (fixed size, so the window doesn't jump when the card back is toggled)
preview_card_width = round(PREVIEW_HEIGHT * config.CARD_WIDTH_MM / config.CARD_HEIGHT_MM)
preview_frame = ctk.CTkFrame(root, corner_radius=12, width=2 * preview_card_width + 40, height=PREVIEW_HEIGHT + 70)
preview_frame.grid(row=0, column=2, sticky="n", padx=(8, 16), pady=16)
preview_frame.pack_propagate(False)
preview_header = ctk.CTkFrame(preview_frame, fg_color="transparent")
preview_header.pack(fill="x", padx=14, pady=(10, 6))
ctk.CTkLabel(preview_header, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
preview_info = ctk.CTkLabel(preview_header, text="", text_color=MUTED_TEXT)
preview_info.pack(side="right")
preview_label = ctk.CTkLabel(preview_frame, text="")
preview_label.pack(expand=True)

# Initial state
show_file_name(selectedArtPath, art_name, "No artwork selected")
show_file_name(selectedExpansionArtPath, expansion_name, "No expansion art (optional)")
highlight_selected_suit()
toggle_value_suit_visibility()
update_image()

# Bind events to update image automatically
titleGUI.bind("<KeyRelease>", lambda e: update_image())
subtitleGUI.bind("<KeyRelease>", lambda e: update_image())
authorGUI.bind("<KeyRelease>", lambda e: update_image())
descripGUI.bind("<KeyRelease>", lambda e: update_image())
cardSuitGUI.trace_add("write", lambda *args: update_image())
cardSuitGUI.trace_add("write", highlight_selected_suit)
cardTypeGUI.trace_add("write", lambda *args: update_image())
cardTypeGUI.trace_add("write", toggle_value_suit_visibility)
backCardFlagGUI.trace_add("write", lambda *args: update_image())
selectedArtPath.trace_add("write", lambda *args: update_image())
selectedArtPath.trace_add("write", lambda *args: show_file_name(selectedArtPath, art_name, "No artwork selected"))
selectedExpansionArtPath.trace_add("write", lambda *args: update_image())
selectedExpansionArtPath.trace_add(
    "write", lambda *args: show_file_name(selectedExpansionArtPath, expansion_name, "No expansion art (optional)")
)

root.mainloop()
