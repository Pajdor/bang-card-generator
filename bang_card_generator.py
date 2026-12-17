import importlib
import os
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
from card_renderer import generate_card
from storage import Card, CardStore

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
PREVIEW_HEIGHT = 460  # on-screen preview height in px; exports are always full resolution
FIELD_WIDTH = 260
SIDEBAR_WIDTH = 230
SIDEBAR_NAME_CHARS = 24  # longer collection/card names are shortened with "…" in the sidebar
AUTOSAVE_DELAY_MS = 400
MUTED_TEXT = ("gray40", "gray65")
OUTLINE_TEXT = ("gray20", "gray85")
HOVER_COLOR = ("gray80", "gray25")
DARK_TEXT = ("gray10", "gray10")
IMAGE_FILETYPES = [
    ("All supported files", "*.png *.jpg"),
    ("PNG files", "*.png"),
    ("JPG files", "*.jpg"),
    ("All files", "*.*"),
]
NO_ART_TEXT = "No artwork selected"
NO_EXPANSION_TEXT = "No expansion art (optional)"

store = CardStore()
state = SimpleNamespace(
    card_id=None,  # card being edited; None = unsaved scratch card
    loading=False,  # True while a card is loaded into the editor (suppresses autosave)
    save_job=None,  # pending autosave (tk `after` id)
    expanded=set(),  # ids of expanded collections in the sidebar
    card_buttons={},  # card id -> sidebar button, to update its label after saving
)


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
    state_name = "normal" if cardTypeGUI.get() in PLAYING_CARD_TYPES else "disabled"
    card_value.configure(state=state_name)
    for button in suit_buttons:
        button.configure(state=state_name)


def highlight_selected_suit(*_):
    selected_color = ctk.ThemeManager.theme["CTkButton"]["fg_color"]
    for index, button in enumerate(suit_buttons):
        button.configure(border_color=selected_color if index == cardSuitGUI.get() else ("gray75", "gray30"))


def show_file_name(path_var, label, empty_text):
    path = path_var.get()
    label.configure(text=store.display_name(path) if path else empty_text)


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
    update_image()
    if state.card_id is not None:
        cancel_autosave()
        state.save_job = root.after(AUTOSAVE_DELAY_MS, save_now)
        set_status("Saving…")


def cancel_autosave():
    if state.save_job is not None:
        root.after_cancel(state.save_job)
        state.save_job = None


def artwork_file_for(path_var, default_path):
    """Stored artwork file name for the path in `path_var`, copying new images into the data folder."""
    path = path_var.get()
    if not path or (default_path and Path(path).resolve() == Path(default_path).resolve()):
        return None
    stored = store.stored_artwork_name(path)
    if stored:
        return stored
    name = store.import_artwork(path)
    state.loading = True  # point the editor at the copy without triggering another save
    try:
        path_var.set(str(store.artwork_path(name)))
    finally:
        state.loading = False
    return name


def save_now():
    """Write the editor's contents to the selected card (if any)."""
    cancel_autosave()
    if state.card_id is None:
        return
    card = store.get_card(state.card_id)
    if card is None:
        return
    card.card_type = cardTypeGUI.get()
    card.value = cardValueGUI.get()
    card.suit = cardSuitGUI.get()
    card.title = titleGUI.get()
    card.subtitle = subtitleGUI.get()
    card.author = authorGUI.get()
    card.description = descripGUI.get("1.0", "end-1c")
    card.back_card = backCardFlagGUI.get()
    card.art_file = artwork_file_for(selectedArtPath, config.DEFAULT_ART_PATH)
    card.expansion_art_file = artwork_file_for(selectedExpansionArtPath, None)
    store.update_card(card)
    if card.id in state.card_buttons:
        state.card_buttons[card.id].configure(text=card_label(card))
    set_status(f"All changes saved to {store.db_path.name}")


def load_into_editor(card):
    state.loading = True
    try:
        cardTypeGUI.set(card.card_type)
        cardValueGUI.set(card.value)
        cardSuitGUI.set(card.suit)
        for entry, text in ((titleGUI, card.title), (subtitleGUI, card.subtitle), (authorGUI, card.author)):
            entry.delete(0, "end")
            entry.insert(0, text)
        descripGUI.delete("1.0", "end")
        descripGUI.insert("1.0", card.description)
        backCardFlagGUI.set(card.back_card)
        art = store.artwork_path(card.art_file) if card.art_file else None
        selectedArtPath.set(str(art if art and art.exists() else config.DEFAULT_ART_PATH))
        expansion = store.artwork_path(card.expansion_art_file) if card.expansion_art_file else None
        selectedExpansionArtPath.set(str(expansion) if expansion and expansion.exists() else "")
    finally:
        state.loading = False
    update_image()


# ----- collections & cards -----
def shorten(text):
    return text if len(text) <= SIDEBAR_NAME_CHARS else text[: SIDEBAR_NAME_CHARS - 1] + "…"


def card_label(card):
    return shorten(card.title.strip() or "(untitled)")


def ask_name(title, prompt):
    name = ctk.CTkInputDialog(title=title, text=prompt).get_input()
    return name.strip() if name and name.strip() else None


def select_card(card_id):
    save_now()
    card = store.get_card(card_id)
    if card is None:
        return
    state.card_id = card.id
    store.set_last_opened_card_id(card.id)
    state.expanded.add(card.collection_id)
    load_into_editor(card)
    refresh_sidebar()
    set_status(f"Editing · changes save automatically to {store.db_path.name}")


def deselect_card(message):
    cancel_autosave()
    state.card_id = None
    set_status(message)


def new_card(collection_id):
    save_now()
    card = store.create_card(Card(collection_id=collection_id))
    select_card(card.id)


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
    for collection in collections:
        is_open = collection.id in state.expanded
        row = ctk.CTkFrame(collections_list, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))
        ctk.CTkButton(
            row, text=f"{'▾' if is_open else '▸'}  {shorten(collection.name)}", anchor="w", height=30,
            font=ctk.CTkFont(weight="bold"), fg_color="transparent", text_color=OUTLINE_TEXT,
            hover_color=HOVER_COLOR, command=lambda c=collection: toggle_collection(c.id),
        ).pack(side="left", fill="x", expand=True)
        icon_font = ctk.CTkFont(size=17, weight="bold")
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


def labeled_entry(parent, label, default):
    ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", pady=(4, 0))
    entry = ctk.CTkEntry(parent, width=FIELD_WIDTH)
    entry.insert(0, default)
    entry.pack(fill="x")
    return entry


def outline_button(parent, text, command, **kwargs):
    return ctk.CTkButton(
        parent, text=text, command=command, fg_color="transparent", border_width=1,
        text_color=OUTLINE_TEXT, hover_color=HOVER_COLOR, **kwargs
    )


# ---------- GUI ----------
ctk.set_appearance_mode("system")
ctk.set_default_color_theme("gold")
# The gold theme's light text is hard to read on gold buttons; use dark text instead.
for themed_widget in ("CTkButton", "CTkOptionMenu"):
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
text_column = ctk.CTkFrame(root, fg_color="transparent")
text_column.grid(row=0, column=2, sticky="n", padx=8, pady=16)

# Card type
type_section = section(settings_column, "Card type")
cardTypeGUI = tk.IntVar(value=0)
for label, value in CARD_TYPES:
    ctk.CTkRadioButton(type_section, text=label, variable=cardTypeGUI, value=value).pack(anchor="w", pady=3)

# Value & suit
value_section = section(settings_column, "Value & suit")
cardValueGUI = tk.StringVar(value="Random")
card_value = ctk.CTkOptionMenu(value_section, values=CARD_VALUES, variable=cardValueGUI, command=on_edit)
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
        fg_color="transparent", hover_color=HOVER_COLOR,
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
preview_frame.grid(row=0, column=3, sticky="n", padx=(8, 16), pady=16)
preview_frame.pack_propagate(False)
preview_header = ctk.CTkFrame(preview_frame, fg_color="transparent")
preview_header.pack(fill="x", padx=14, pady=(10, 6))
ctk.CTkLabel(preview_header, text="Preview", font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
preview_info = ctk.CTkLabel(preview_header, text="", text_color=MUTED_TEXT)
preview_info.pack(side="right")
preview_label = ctk.CTkLabel(preview_frame, text="")
preview_label.pack(expand=True)

# Initial state
show_file_name(selectedArtPath, art_name, NO_ART_TEXT)
show_file_name(selectedExpansionArtPath, expansion_name, NO_EXPANSION_TEXT)
highlight_selected_suit()
toggle_value_suit_visibility()
update_image()
set_status("Unsaved scratch card. Create or select a card to save your work.")
refresh_sidebar()

# Editor changes -> preview + autosave
for entry in (titleGUI, subtitleGUI, authorGUI, descripGUI):
    entry.bind("<KeyRelease>", on_edit)
for variable in (cardSuitGUI, cardTypeGUI, backCardFlagGUI, selectedArtPath, selectedExpansionArtPath):
    variable.trace_add("write", on_edit)
cardSuitGUI.trace_add("write", highlight_selected_suit)
cardTypeGUI.trace_add("write", toggle_value_suit_visibility)
selectedArtPath.trace_add("write", lambda *args: show_file_name(selectedArtPath, art_name, NO_ART_TEXT))
selectedExpansionArtPath.trace_add(
    "write", lambda *args: show_file_name(selectedExpansionArtPath, expansion_name, NO_EXPANSION_TEXT)
)

last_card_id = store.last_opened_card_id()
if last_card_id is not None:
    select_card(last_card_id)  # reopen the card that was open last time

root.protocol("WM_DELETE_WINDOW", on_close)
root.mainloop()
