"""Rich text editor for card descriptions: a CTkTextbox with a formatting toolbar.

Formatting is stored as markup (see richtext.py). This widget shows it as formatted text:
bold/italic/color are Text tags, suit symbols are embedded images.
"""
import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk
from PIL import Image, ImageTk

import config
import richtext

TOOL_TEXT = ("gray20", "gray85")
TOOL_HOVER = ("gray80", "gray25")
COLOR_TAG_PREFIX = "color:"


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb[:3])


class RichTextEditor(ctk.CTkFrame):
    """Call get_markup()/set_markup(); `on_change` is called after every edit."""

    def __init__(self, master, on_change, width=260, height=150):
        super().__init__(master, fg_color="transparent")
        self._on_change = on_change
        self._suit_images = {}  # keep references, Tk doesn't

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", pady=(0, 4))
        self.textbox = ctk.CTkTextbox(self, width=width, height=height, wrap="word", border_width=2, undo=True)
        self.textbox.pack(fill="x")
        self._text = self.textbox._textbox  # underlying tk.Text: needed for tag fonts, images and dump()
        self._setup_tags()

        def tool(text, command, width=24, **kwargs):
            button = ctk.CTkButton(toolbar, text=text, command=command, width=width, height=26,
                                   fg_color="transparent", text_color=TOOL_TEXT, hover_color=TOOL_HOVER, **kwargs)
            button.pack(side="left", padx=(0, 2))
            return button

        tool("B", lambda: self._toggle("b"), font=ctk.CTkFont(weight="bold"))
        tool("I", lambda: self._toggle("i"), font=ctk.CTkFont(slant="italic"))
        ctk.CTkFrame(toolbar, width=1, height=20, fg_color=("gray70", "gray35")).pack(side="left", padx=4)
        for name, rgb in config.TEXT_COLORS.items():
            ctk.CTkButton(toolbar, text="", width=16, height=16, corner_radius=8, fg_color=_hex(rgb),
                          hover_color=_hex(rgb), command=lambda n=name: self._set_color(n)).pack(side="left", padx=2)
        tool("A", lambda: self._set_color(None))  # back to the default text color
        ctk.CTkFrame(toolbar, width=1, height=20, fg_color=("gray70", "gray35")).pack(side="left", padx=4)
        for index, suit in enumerate(richtext.SUITS):
            with Image.open(config.SUITS[index]) as image:
                icon = ctk.CTkImage(image.convert("RGBA"), size=(14, 14))
            tool("", lambda s=suit: self._insert_suit(s), image=icon, width=22)

        self._text.bind("<KeyRelease>", lambda e: self._changed(), add=True)
        self._text.bind("<Control-b>", lambda e: self._toggle("b"))
        self._text.bind("<Control-i>", lambda e: self._toggle("i"))  # also stops Tk inserting a tab

    # ----- public -----
    def get_markup(self) -> str:
        segments, active = [], set()
        for key, value, _index in self._text.dump("1.0", "end-1c", text=True, tag=True, image=True):
            if key == "tagon":
                active.add(value)
            elif key == "tagoff":
                active.discard(value)
            elif key == "text":
                color = next((t[len(COLOR_TAG_PREFIX):] for t in active if t.startswith(COLOR_TAG_PREFIX)), None)
                segments.append(richtext.TextRun(value, richtext.Style("b" in active, "i" in active, color)))
            elif key == "image":
                segments.append(richtext.SuitSymbol(value.split("#")[0]))
        return richtext.serialize(segments)

    def set_markup(self, markup: str):
        self._text.delete("1.0", "end")
        for segment in richtext.parse(markup):
            if isinstance(segment, richtext.SuitSymbol):
                self._text.image_create("end", image=self._suit_image(segment.suit), name=segment.suit)
                continue
            tags = [tag for flag, tag in ((segment.style.bold, "b"), (segment.style.italic, "i")) if flag]
            if segment.style.color in config.TEXT_COLORS:
                tags.append(COLOR_TAG_PREFIX + segment.style.color)
            self._text.insert("end", segment.text, tuple(tags))
        self._refresh_bold_italic()
        self._text.edit_reset()  # loading a card is not an undoable edit

    # ----- formatting -----
    def _setup_tags(self):
        base = tkfont.Font(font=self._text.cget("font"))
        self._fonts = {}
        for tag, weight, slant in (("b", "bold", "roman"), ("i", "normal", "italic"), ("bi", "bold", "italic")):
            font = base.copy()
            font.configure(weight=weight, slant=slant)
            self._fonts[tag] = font
            self._text.tag_configure(tag, font=font)
        self._text.tag_raise("bi")
        for name, rgb in config.TEXT_COLORS.items():
            self._text.tag_configure(COLOR_TAG_PREFIX + name, foreground=_hex(rgb))

    def _selection(self):
        try:
            return self._text.index("sel.first"), self._text.index("sel.last")
        except tk.TclError:
            return None  # nothing selected

    def _toggle(self, tag):
        selection = self._selection()
        if selection:
            start, end = selection
            if self._fully_tagged(tag, start, end):
                self._text.tag_remove(tag, start, end)
            else:
                self._text.tag_add(tag, start, end)
            self._refresh_bold_italic()
            self._changed()
        return "break"

    def _set_color(self, name):
        selection = self._selection()
        if not selection:
            return
        for color in config.TEXT_COLORS:
            self._text.tag_remove(COLOR_TAG_PREFIX + color, *selection)
        if name:
            self._text.tag_add(COLOR_TAG_PREFIX + name, *selection)
        self._changed()

    def _insert_suit(self, suit):
        self._text.image_create("insert", image=self._suit_image(suit), name=suit)
        self._text.focus_set()
        self._changed()

    def _fully_tagged(self, tag, start, end):
        index = start
        while self._text.compare(index, "<", end):
            if tag not in self._text.tag_names(index):
                return False
            index = self._text.index(f"{index}+1c")
        return True

    def _refresh_bold_italic(self):
        """Tk shows only one tag font per character, so bold+italic text gets a combined 'bi' tag."""
        self._text.tag_remove("bi", "1.0", "end")
        bold, italic = self._ranges("b"), self._ranges("i")
        for b_start, b_end in bold:
            for i_start, i_end in italic:
                start = b_start if self._text.compare(b_start, ">", i_start) else i_start
                end = b_end if self._text.compare(b_end, "<", i_end) else i_end
                if self._text.compare(start, "<", end):
                    self._text.tag_add("bi", start, end)

    def _ranges(self, tag):
        flat = self._text.tag_ranges(tag)
        return [(str(flat[i]), str(flat[i + 1])) for i in range(0, len(flat), 2)]

    def _suit_image(self, suit):
        if suit not in self._suit_images:
            size = max(12, int(tkfont.Font(font=self._text.cget("font")).metrics("linespace") * 0.8))
            with Image.open(config.SUITS[richtext.SUITS.index(suit)]) as image:
                self._suit_images[suit] = ImageTk.PhotoImage(image.convert("RGBA").resize((size, size)), master=self)
        return self._suit_images[suit]

    def _changed(self):
        self._on_change()
