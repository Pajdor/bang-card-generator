import importlib
import os
import random
import subprocess
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
from types import SimpleNamespace

import customtkinter as ctk
from PIL import Image

import config
from card_model import (CHARACTER, MAX_HEALTH, MAX_PRICE, MIN_HEALTH, MIN_PRICE, SHOP, SHOP_BORDER_COLORS, STANDARD,
                        SUIT_COUNT, VALUES, Card)
from card_renderer import generate_card
from rich_text_editor import RichTextEditor
from data_access.storage import CardStore

# ---------- GUI logic ----------
# README / config buttons. Hidden in the PyInstaller exe (sys.frozen), which runs from a temp
# folder without README.md or an editable config.py.
SHOW_DEV_TOOLS = not getattr(sys, "frozen", False)

KIND_LABELS = {STANDARD: "Standard", CHARACTER: "Character", SHOP: "Shop"}
PREVIEW_HEIGHT = 460  # on-screen preview height in px; exports are always full resolution
FIELD_WIDTH = 280
SETTINGS_WIDTH = 250  # fixed, so the window doesn't change width when switching card kind
SIDEBAR_WIDTH = 230
SIDEBAR_NAME_CHARS = 24  # longer collection/card names are shortened with "…" in the sidebar
AUTOSAVE_DELAY_MS = 400
MUTED_TEXT = ("gray40", "gray65")
OUTLINE_TEXT = ("gray20", "gray85")
HOVER_COLOR = ("gray80", "gray25")
DARK_TEXT = ("gray10", "gray10")
ERROR_TEXT = ("#c62828", "#ef5350")
UNSELECTED_BORDER = ("gray75", "gray30")
IMAGE_FILETYPES = [
    ("All supported files", "*.png *.jpg"),
    ("PNG files", "*.png"),
    ("JPG files", "*.jpg"),
    ("All files", "*.*"),
]
SCRATCH_CARD = Card(title="Bang!", value="A", suit=0, description="Description text goes here.")

store = CardStore()
state = SimpleNamespace(
    card_id=None,  # card being edited; None = unsaved scratch card
    collection_id=None,  # collection of the card being edited
    loading=False,  # True while a card is loaded into the editor (suppresses autosave)
    save_job=None,  # pending autosave (tk `after` id)
    expanded=set(),  # ids of expanded collections in the sidebar
    card_buttons={},  # card id -> sidebar button, to update its label after saving
)


def choose_artwork():
    file_path = filedialog.askopenfilename(title="Select artwork", filetypes=IMAGE_FILETYPES)
    if file_path:
        art_path_var.set(file_path)


def editor_card() -> Card:
    """The card as currently shown in the editor."""
    return Card(
        id=state.card_id,
        collection_id=state.collection_id,
        kind=kind_var.get(),
        title=title_entry.get(),
        value=value_var.get(),
        suit=suit_var.get(),
        health=health_var.get(),
        price=price_var.get(),
        border_color=shop_border_var.get() if kind_var.get() == SHOP else border_var.get(),
        subtitle=subtitle_entry.get(),
        description=description_editor.get_markup(),
    ).normalized()


def render_card():
    return generate_card(editor_card(), art_path_var.get(), include_back=include_back_var.get())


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
    problems = editor_card().problems()
    if problems:
        messagebox.showwarning("Card incomplete", "\n".join(problems))
        return
    file_path = filedialog.asksaveasfilename(
        defaultextension=".png",
        filetypes=[("PNG files", "*.png"), ("JPG files", "*.jpg"), ("All files", "*.*")],
    )
    if not file_path:  # dialog cancelled
        return
    render_card().save(file_path, dpi=(config.DPI, config.DPI))


def show_kind_sections(*_):
    """Standard: value & suit and border color. Character: health (fixed border). Shop: price and frame color."""
    kind_selector.set(KIND_LABELS[kind_var.get()])
    shown = {STANDARD: (value_panel, border_panel), CHARACTER: (health_panel,),
             SHOP: (price_panel, shop_border_panel)}[kind_var.get()]
    for panel in (value_panel, border_panel, health_panel, price_panel, shop_border_panel):
        if panel not in shown:
            panel.pack_forget()
    for panel in shown:  # in order, above the artwork section
        panel.pack(fill="x", pady=(0, 12), before=art_panel)


def on_kind_selected(label):
    kind = next(k for k, text in KIND_LABELS.items() if text == label)
    if kind != kind_var.get():
        kind_var.set(kind)


def highlight_selected_suit(*_):
    selected_color = ctk.ThemeManager.theme["CTkButton"]["fg_color"]
    for index, button in enumerate(suit_buttons):
        button.configure(border_color=selected_color if index == suit_var.get() else UNSELECTED_BORDER)


def highlight_selected_border(*_):
    for name, button in border_buttons.items():
        button.configure(border_color=OUTLINE_TEXT if name == border_var.get() else UNSELECTED_BORDER)
    border_name.configure(text=border_var.get().capitalize())


def show_health(*_):
    health_label.configure(text=str(health_var.get()))


def show_price(*_):
    price_label.configure(text=str(price_var.get()))


def highlight_selected_shop_border(*_):
    for name, button in shop_border_buttons.items():
        button.configure(border_color=OUTLINE_TEXT if name == shop_border_var.get() else UNSELECTED_BORDER)
    shop_border_name.configure(text=shop_border_var.get().capitalize())


def show_art_name(*_):
    path = art_path_var.get()
    is_default = Path(path).resolve() == Path(config.DEFAULT_ART_PATH).resolve()
    art_name.configure(text="Default artwork" if is_default else store.display_name(path))


def show_title_problem(*_):
    missing = not title_entry.get().strip()
    title_entry.configure(border_color=ERROR_TEXT if missing else ctk.ThemeManager.theme["CTkEntry"]["border_color"])
    title_hint.configure(text="Title is required" if missing else "")


def open_readme():
    webbrowser.open(config.README_PATH.as_uri())


def edit_config():
    editor = "notepad" if sys.platform == "win32" else "gedit"
    subprocess.Popen([editor, str(config.CONFIG_PATH)])


def reload_config():
    importlib.reload(config)
    update_image()


def open_data_folder():
    if sys.platform == "win32":
        os.startfile(store.data_dir)
    else:
        subprocess.Popen(["xdg-open", str(store.data_dir)])


# ----- saving: editor <-> database -----
def set_status(text):
    status_label.configure(text=text)


def on_edit(*_):
    """Any change in the editor: refresh the preview and autosave the selected card."""
    if state.loading:
        return
    show_title_problem()
    update_image()
    if state.card_id is not None:
        cancel_autosave()
        state.save_job = root.after(AUTOSAVE_DELAY_MS, save_now)
        set_status("Saving…")


def cancel_autosave():
    if state.save_job is not None:
        root.after_cancel(state.save_job)
        state.save_job = None


def stored_art_file():
    """Stored artwork file name for the editor's artwork, copying new images into the data folder."""
    path = art_path_var.get()
    if Path(path).resolve() == Path(config.DEFAULT_ART_PATH).resolve():
        return None
    stored = store.stored_artwork_name(path)
    if stored:
        return stored
    name = store.import_artwork(path)
    state.loading = True  # point the editor at the copy without triggering another save
    try:
        art_path_var.set(str(store.artwork_path(name)))
    finally:
        state.loading = False
    return name


def save_now():
    """Write the editor's contents to the selected card (if any)."""
    cancel_autosave()
    if state.card_id is None or store.get_card(state.card_id) is None:
        return
    card = editor_card()
    card.art_file = stored_art_file()
    store.update_card(card)
    if card.id in state.card_buttons:
        state.card_buttons[card.id].configure(text=card_label(card))
    set_status("Not complete: " + " ".join(card.problems()) if card.problems()
               else f"All changes saved to {store.db_path.name}")


def load_into_editor(card):
    card = card.normalized()
    state.loading = True
    try:
        kind_var.set(card.kind)
        if card.kind == STANDARD:  # keep the other kind's last values in the editor
            border_var.set(card.border_color)
            value_var.set(card.value)
            suit_var.set(card.suit)
        elif card.kind == SHOP:
            shop_border_var.set(card.border_color)
        if card.health is not None:
            health_var.set(card.health)
        if card.price is not None:
            price_var.set(card.price)
        for entry, text in ((title_entry, card.title), (subtitle_entry, card.subtitle)):
            entry.delete(0, "end")
            entry.insert(0, text)
        description_editor.set_markup(card.description)
        art = store.artwork_path(card.art_file) if card.art_file else None
        art_path_var.set(str(art if art and art.exists() else config.DEFAULT_ART_PATH))
    finally:
        state.loading = False
    show_title_problem()
    update_image()


# ----- collections & cards -----
def shorten(text):
    return text if len(text) <= SIDEBAR_NAME_CHARS else text[: SIDEBAR_NAME_CHARS - 1] + "…"


def card_label(card):
    prefix = {CHARACTER: "♟ ", SHOP: "$ "}.get(card.kind, "")  # kind marker in the sidebar
    return prefix + shorten(card.title.strip() or "(untitled)")


def ask_name(title, prompt):
    name = ctk.CTkInputDialog(title=title, text=prompt).get_input()
    return name.strip() if name and name.strip() else None


def select_card(card_id):
    save_now()
    card = store.get_card(card_id)
    if card is None:
        return
    state.card_id, state.collection_id = card.id, card.collection_id
    store.set_setting("last_card_id", card.id)
    state.expanded.add(card.collection_id)
    load_into_editor(card)
    refresh_sidebar()
    set_status(f"Editing · changes save automatically to {store.db_path.name}")


def deselect_card(message):
    cancel_autosave()
    state.card_id = state.collection_id = None
    set_status(message)


def new_card(collection_id, kind=STANDARD):
    save_now()
    card = Card(collection_id=collection_id, kind=kind, value=random.choice(VALUES),
                suit=random.randrange(SUIT_COUNT), border_color=config.DEFAULT_BORDER_COLOR)
    select_card(store.create_card(card).id)


def duplicate_card(card_id):
    save_now()
    card = store.get_card(card_id)
    card.id = None
    card.title = f"{card.title} (copy)"
    select_card(store.create_card(card).id)  # artwork files are shared, not copied


def delete_card(card_id):
    card = store.get_card(card_id)
    if not messagebox.askyesno("Delete card", f'Delete card "{card.title or "(untitled)"}"?\nThis cannot be undone.'):
        return
    if state.card_id == card_id:
        deselect_card("Card deleted. The editor is now an unsaved scratch card.")
    store.delete_card(card_id)
    refresh_sidebar()


def new_collection():
    name = ask_name("New collection", "Collection name:")
    if name:
        collection = store.create_collection(name)
        state.expanded.add(collection.id)
        refresh_sidebar()


def rename_collection(collection):
    name = ask_name("Rename collection", f'New name for "{collection.name}":')
    if name:
        store.rename_collection(collection.id, name)
        refresh_sidebar()


def delete_collection(collection):
    cards = store.cards(collection.id)
    if not messagebox.askyesno(
        "Delete collection",
        f'Delete collection "{collection.name}" and its {len(cards)} card(s)?\nThis cannot be undone.',
    ):
        return
    if any(card.id == state.card_id for card in cards):
        deselect_card("Collection deleted. The editor is now an unsaved scratch card.")
    store.delete_collection(collection.id)
    state.expanded.discard(collection.id)
    refresh_sidebar()


def toggle_collection(collection_id):
    state.expanded.symmetric_difference_update({collection_id})
    refresh_sidebar()


def popup_menu(items, x, y):
    menu = tk.Menu(root, tearoff=0)
    for label, command in items:
        menu.add_command(label=label, command=command)
    menu.tk_popup(x, y)


def collection_menu_items(collection):
    return [
        ("Add card", lambda: new_card(collection.id)),
        ("Add character card", lambda: new_card(collection.id, CHARACTER)),
        ("Add shop card", lambda: new_card(collection.id, SHOP)),
        ("Rename…", lambda: rename_collection(collection)),
        ("Delete collection…", lambda: delete_collection(collection)),
    ]


def refresh_sidebar():
    for child in collections_list.winfo_children():
        child.destroy()
    state.card_buttons.clear()
    collections = store.collections()
    if not collections:
        ctk.CTkLabel(
            collections_list, text="No collections yet.\nClick “+ New” to create one.",
            text_color=MUTED_TEXT, justify="left", anchor="w",
        ).pack(fill="x", padx=4, pady=8)
    icon_font = ctk.CTkFont(size=17, weight="bold")
    for collection in collections:
        is_open = collection.id in state.expanded
        row = ctk.CTkFrame(collections_list, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        ctk.CTkButton(
            row, text=f"{'▾' if is_open else '▸'}  {shorten(collection.name)}", anchor="w", height=30,
            font=ctk.CTkFont(weight="bold"), fg_color="transparent", text_color=OUTLINE_TEXT,
            hover_color=HOVER_COLOR, command=lambda c=collection: toggle_collection(c.id),
        ).pack(side="left", fill="x", expand=True)
        more = ctk.CTkButton(row, text="⋯", width=28, height=28, font=icon_font, fg_color="transparent",
                             text_color=OUTLINE_TEXT, hover_color=HOVER_COLOR)
        more.configure(command=lambda c=collection, b=more: popup_menu(
            collection_menu_items(c), b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
        more.pack(side="left")
        ctk.CTkButton(row, text="+", width=28, height=28, font=icon_font, fg_color="transparent",
                      text_color=OUTLINE_TEXT, hover_color=HOVER_COLOR,
                      command=lambda c=collection: new_card(c.id)).pack(side="left")
        if not is_open:
            continue
        cards = store.cards(collection.id)
        if not cards:
            ctk.CTkLabel(collections_list, text="No cards yet. Click + to add one.", text_color=MUTED_TEXT,
                         anchor="w").pack(fill="x", padx=(26, 0))
        for card in cards:
            selected = card.id == state.card_id
            button = ctk.CTkButton(
                collections_list, text=card_label(card), anchor="w", height=28,
                fg_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"] if selected else "transparent",
                text_color=DARK_TEXT if selected else OUTLINE_TEXT, hover_color=None if selected else HOVER_COLOR,
                command=lambda i=card.id: select_card(i),
            )
            button.pack(fill="x", padx=(20, 0), pady=1)
            button.bind("<Button-3>", lambda e, i=card.id: popup_menu(
                [("Duplicate", lambda: duplicate_card(i)), ("Delete card…", lambda: delete_card(i))],
                e.x_root, e.y_root))
            state.card_buttons[card.id] = button


def on_close():
    try:
        save_now()
    finally:
        store.close()
        root.destroy()


# ----- widget helpers -----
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


def labeled_entry(parent, label):
    ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", pady=(4, 0))
    entry = ctk.CTkEntry(parent, width=FIELD_WIDTH)
    entry.pack(fill="x")
    return entry


def outline_button(parent, text, command, **kwargs):
    return ctk.CTkButton(
        parent, text=text, command=command, fg_color="transparent", border_width=1,
        text_color=OUTLINE_TEXT, hover_color=HOVER_COLOR, **kwargs
    )


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(rgb[:3])


# ---------- GUI ----------
ctk.set_appearance_mode("system")
ctk.set_default_color_theme("gold")
# The gold theme's light text is hard to read on gold buttons; use dark text instead.
for themed_widget in ("CTkButton", "CTkOptionMenu", "CTkSegmentedButton"):
    ctk.ThemeManager.theme[themed_widget]["text_color"] = list(DARK_TEXT)

root = ctk.CTk()
root.title("Bang! Card Generator")
root.resizable(False, False)
root.grid_rowconfigure(0, weight=1)
icon_path = config.BASE_DIR / "bang.ico"
if sys.platform == "win32" and icon_path.exists():
    root.iconbitmap(str(icon_path))

# Collections sidebar
sidebar = ctk.CTkFrame(root, corner_radius=12, width=SIDEBAR_WIDTH)
sidebar.grid(row=0, column=0, sticky="ns", padx=(16, 8), pady=16)
sidebar_header = ctk.CTkFrame(sidebar, fg_color="transparent")
sidebar_header.pack(fill="x", padx=14, pady=(10, 4))
ctk.CTkLabel(sidebar_header, text="Collections", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
ctk.CTkButton(sidebar_header, text="+ New", width=64, height=28, command=new_collection).pack(side="right")
collections_list = ctk.CTkScrollableFrame(sidebar, fg_color="transparent", width=SIDEBAR_WIDTH - 20)
collections_list.pack(fill="both", expand=True, padx=(6, 4))
status_label = ctk.CTkLabel(sidebar, text="", text_color=MUTED_TEXT, anchor="w", justify="left",
                            wraplength=SIDEBAR_WIDTH - 20)
status_label.pack(fill="x", padx=14, pady=(6, 0))
outline_button(sidebar, "Open data folder", open_data_folder, height=28).pack(fill="x", padx=14, pady=(6, 14))

settings_column = ctk.CTkFrame(root, fg_color="transparent")
settings_column.grid(row=0, column=1, sticky="n", padx=8, pady=16)
ctk.CTkFrame(settings_column, width=SETTINGS_WIDTH, height=0, fg_color="transparent").pack()  # width strut
text_column = ctk.CTkFrame(root, fg_color="transparent")
text_column.grid(row=0, column=2, sticky="n", padx=8, pady=16)

# Card kind
kind_section = section(settings_column, "Card")
kind_var = tk.StringVar(value=STANDARD)
kind_selector = ctk.CTkSegmentedButton(kind_section, values=list(KIND_LABELS.values()), command=on_kind_selected)
kind_selector.pack(fill="x")

# Value & suit (standard cards)
value_section = section(settings_column, "Value & suit")
value_panel = value_section.master
value_row = ctk.CTkFrame(value_section, fg_color="transparent")
value_row.pack(fill="x")
value_var = tk.StringVar(value="A")
ctk.CTkOptionMenu(value_row, values=list(VALUES), variable=value_var, width=150).pack(side="left")
outline_button(value_row, "Random", lambda: value_var.set(random.choice(VALUES)), width=70).pack(side="right")
suits_row = ctk.CTkFrame(value_section, fg_color="transparent")
suits_row.pack(anchor="w", pady=(10, 0))
suit_var = tk.IntVar(value=0)
suit_buttons = []
for index in sorted(config.SUITS):  # 0 hearts, 1 clubs, 2 diamonds, 3 spades
    with Image.open(config.SUITS[index]) as suit_img:
        icon = ctk.CTkImage(suit_img.convert("RGBA"), size=(26, 26))
    button = ctk.CTkButton(
        suits_row, image=icon, text="", width=46, height=46, corner_radius=8, border_width=2,
        fg_color="transparent", hover_color=HOVER_COLOR, command=lambda i=index: suit_var.set(i),
    )
    button.pack(side="left", padx=(0, 8))
    suit_buttons.append(button)

# Health (character cards)
health_section = section(settings_column, "Health")
health_panel = health_section.master
health_var = tk.IntVar(value=4)
health_row = ctk.CTkFrame(health_section, fg_color="transparent")
health_row.pack(fill="x")
ctk.CTkSlider(health_row, from_=MIN_HEALTH, to=MAX_HEALTH, number_of_steps=MAX_HEALTH - MIN_HEALTH,
              variable=health_var, width=170).pack(side="left", pady=8)
health_label = ctk.CTkLabel(health_row, text="", font=ctk.CTkFont(size=15, weight="bold"), width=30)
health_label.pack(side="right")

# Price (shop cards)
price_section = section(settings_column, "Price")
price_panel = price_section.master
price_var = tk.IntVar(value=2)
price_row = ctk.CTkFrame(price_section, fg_color="transparent")
price_row.pack(fill="x")
ctk.CTkSlider(price_row, from_=MIN_PRICE, to=MAX_PRICE, number_of_steps=MAX_PRICE - MIN_PRICE,
              variable=price_var, width=170).pack(side="left", pady=8)
price_label = ctk.CTkLabel(price_row, text="", font=ctk.CTkFont(size=15, weight="bold"), width=30)
price_label.pack(side="right")

# Frame color (shop cards)
shop_border_section = section(settings_column, "Frame color")
shop_border_panel = shop_border_section.master
shop_border_var = tk.StringVar(value=SHOP_BORDER_COLORS[0])
shop_border_row = ctk.CTkFrame(shop_border_section, fg_color="transparent")
shop_border_row.pack(anchor="w")
shop_border_buttons = {}
for name in SHOP_BORDER_COLORS:
    rgb = config.SHOP_FRAME_COLORS[name]
    swatch = ctk.CTkButton(shop_border_row, text="", width=30, height=30, corner_radius=8, border_width=3,
                           fg_color=hex_color(rgb), hover_color=hex_color(rgb),
                           command=lambda n=name: shop_border_var.set(n))
    swatch.pack(side="left", padx=(0, 6))
    shop_border_buttons[name] = swatch
shop_border_name = ctk.CTkLabel(shop_border_section, text="", text_color=MUTED_TEXT, anchor="w")
shop_border_name.pack(fill="x", pady=(4, 0))

# Border color
border_section = section(settings_column, "Border color")
border_panel = border_section.master
border_var = tk.StringVar(value=config.DEFAULT_BORDER_COLOR)
border_row = ctk.CTkFrame(border_section, fg_color="transparent")
border_row.pack(anchor="w")
border_buttons = {}
for name, rgb in config.BORDER_COLORS.items():
    swatch = ctk.CTkButton(border_row, text="", width=30, height=30, corner_radius=8, border_width=3,
                           fg_color=hex_color(rgb), hover_color=hex_color(rgb),
                           command=lambda n=name: border_var.set(n))
    swatch.pack(side="left", padx=(0, 6))
    border_buttons[name] = swatch
border_name = ctk.CTkLabel(border_section, text="", text_color=MUTED_TEXT, anchor="w")
border_name.pack(fill="x", pady=(4, 0))

# Artwork
art_section = section(settings_column, "Artwork")
art_panel = art_section.master
art_path_var = tk.StringVar(value=str(config.DEFAULT_ART_PATH))
art_row = ctk.CTkFrame(art_section, fg_color="transparent")
art_row.pack(fill="x")
ctk.CTkButton(art_row, text="Import artwork…", command=choose_artwork).pack(side="left", fill="x", expand=True)
outline_button(art_row, "↺", lambda: art_path_var.set(str(config.DEFAULT_ART_PATH)), width=32).pack(
    side="left", padx=(6, 0))
art_name = ctk.CTkLabel(art_section, text="", text_color=MUTED_TEXT, anchor="w", wraplength=220, justify="left")
art_name.pack(fill="x", pady=(2, 0))

# Text
text_section = section(text_column, "Text")
title_entry = labeled_entry(text_section, "Title")
title_hint = ctk.CTkLabel(text_section, text="", text_color=ERROR_TEXT, anchor="w", height=14,
                          font=ctk.CTkFont(size=11))
title_hint.pack(fill="x")
subtitle_entry = labeled_entry(text_section, "Subtitle (optional)")
ctk.CTkLabel(text_section, text="Description (optional)", anchor="w").pack(fill="x", pady=(8, 0))
description_editor = RichTextEditor(text_section, on_change=on_edit, width=FIELD_WIDTH, height=150)
description_editor.pack(fill="x")

# Export
export_section = section(text_column, "Export")
include_back_var = tk.BooleanVar(value=store.get_setting("include_back", "1") == "1")
ctk.CTkSwitch(
    export_section, text="Include card back", variable=include_back_var, onvalue=True, offvalue=False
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
preview_frame.grid(row=0, column=3, sticky="n", padx=(8, 16), pady=16)
preview_frame.pack_propagate(False)
preview_header = ctk.CTkFrame(preview_frame, fg_color="transparent")
preview_header.pack(fill="x", padx=14, pady=(10, 6))
ctk.CTkLabel(preview_header, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
preview_info = ctk.CTkLabel(preview_header, text="", text_color=MUTED_TEXT)
preview_info.pack(side="right")
preview_label = ctk.CTkLabel(preview_frame, text="")
preview_label.pack(expand=True)

# Display-only reactions (run even while a card is loading)
kind_var.trace_add("write", show_kind_sections)
suit_var.trace_add("write", highlight_selected_suit)
border_var.trace_add("write", highlight_selected_border)
health_var.trace_add("write", show_health)
price_var.trace_add("write", show_price)
shop_border_var.trace_add("write", highlight_selected_shop_border)
art_path_var.trace_add("write", show_art_name)
# Editor changes -> preview + autosave
for entry in (title_entry, subtitle_entry):
    entry.bind("<KeyRelease>", on_edit)
for variable in (kind_var, value_var, suit_var, health_var, price_var, border_var, shop_border_var, art_path_var):
    variable.trace_add("write", on_edit)
include_back_var.trace_add("write", lambda *_: (store.set_setting("include_back", int(include_back_var.get())),
                                                 update_image()))

# Initial state: reopen the last card, or start with an unsaved scratch card
refresh_sidebar()
load_into_editor(SCRATCH_CARD)
show_kind_sections()
highlight_selected_suit()
highlight_selected_border()
show_health()
show_price()
highlight_selected_shop_border()
show_art_name()
set_status("Unsaved scratch card. Create or select a card to save your work.")
last_card_id = store.last_opened_card_id()
if last_card_id is not None:
    select_card(last_card_id)

root.protocol("WM_DELETE_WINDOW", on_close)
root.mainloop()
