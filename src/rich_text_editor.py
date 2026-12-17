"""Rich text editor for card descriptions: a CTkTextbox with a formatting toolbar.

Formatting is stored as markup (see richtext.py). This widget shows it as formatted text:
bold/italic/color are Text tags, suit and rule symbols are embedded images.
"""
import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk
from PIL import ImageTk

import config
import richtext
import symbols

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
        self._symbol_images = {}  # keep references, Tk doesn't
        self._text_width = width

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x")
        symbol_bar = ctk.CTkFrame(self, fg_color="transparent")  # second row: rule symbols
        symbol_bar.pack(fill="x", pady=(0, 2))
        extra_bar = ctk.CTkFrame(self, fg_color="transparent")  # third row: check, hand cards, cube, divider
        extra_bar.pack(fill="x", pady=(0, 4))
        # Light "paper" in both appearance modes: text colors and black line-art symbols read as on the card
        self.textbox = ctk.CTkTextbox(self, width=width, height=height, wrap="word", border_width=2, undo=True,
                                      fg_color=("#ffffff", "#f1eee6"), text_color=("gray10", "gray10"))
        self.textbox.pack(fill="x")
        self._text = self.textbox._textbox  # underlying tk.Text: needed for tag fonts, images and dump()
        self._setup_tags()

        def tool(text, command, width=24, parent=toolbar, **kwargs):
            kwargs.setdefault("fg_color", "transparent")
            kwargs.setdefault("hover_color", TOOL_HOVER)
            button = ctk.CTkButton(parent, text=text, command=command, width=width, height=26,
                                   text_color=TOOL_TEXT, **kwargs)
            button.pack(side="left", padx=(0, 2))
            return button

        def symbol_icon(name, value=None, max_width=18, height=16):
            image = symbols.symbol_image(name, value)
            size = (min(max_width, round(image.width * height / image.height)), height)
            if size[0] == max_width:  # wide symbol: fit the width instead
                size = (max_width, max(1, round(image.height * max_width / image.width)))
            return ctk.CTkImage(image, size=size)

        tool("B", lambda: self._toggle("b"), font=ctk.CTkFont(weight="bold"))
        tool("I", lambda: self._toggle("i"), font=ctk.CTkFont(slant="italic"))
        ctk.CTkFrame(toolbar, width=1, height=20, fg_color=("gray70", "gray35")).pack(side="left", padx=4)
        for name, rgb in config.TEXT_COLORS.items():
            ctk.CTkButton(toolbar, text="", width=16, height=16, corner_radius=8, fg_color=_hex(rgb),
                          hover_color=_hex(rgb), command=lambda n=name: self._set_color(n)).pack(side="left", padx=2)
        default_color = _hex(config.TEXT_COLOR["body"])  # removes the color: text uses the default (black)
        ctk.CTkButton(toolbar, text="", width=16, height=16, corner_radius=8, fg_color=default_color,
                      hover_color=default_color, border_width=1, border_color=("gray60", "gray55"),
                      command=lambda: self._set_color(None)).pack(side="left", padx=2)
        ctk.CTkFrame(toolbar, width=1, height=20, fg_color=("gray70", "gray35")).pack(side="left", padx=4)
        for suit in richtext.SUITS:
            tool("", lambda s=suit: self._insert_symbol(s), image=symbol_icon(suit, max_width=14, height=14),
                 width=22)
        symbol_buttons = [(symbol_bar, name, None, 18) for name in richtext.RULE_SYMBOLS]
        symbol_buttons.append((symbol_bar, "distance", "1", 18))
        symbol_buttons += [(extra_bar, "check", "hearts", 18), (extra_bar, "card", None, 18),
                           (extra_bar, "card", "2", 22), (extra_bar, "cube", None, 18), (extra_bar, "divider", None, 40),
                           (extra_bar, "divider", "timer", 40)]
        for parent, name, value, icon_width in symbol_buttons:
            tool("", lambda n=name, v=value: self._insert_symbol(n, v), image=symbol_icon(name, value, icon_width),
                 width=icon_width + 8, parent=parent, fg_color=("gray95", "gray82"), hover_color=("gray80", "gray68"))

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
            elif key == "image":  # image names look like "bang", "distance__3", "check__spades:2-9"; Tk may add "#2"
                name, symbol_value = self._symbol_key(value)
                segments.append(richtext.Symbol(name, symbol_value, bold="b" in active))
        return richtext.serialize(segments)

    def set_markup(self, markup: str):
        self._text.delete("1.0", "end")
        for segment in richtext.parse(markup):
            if isinstance(segment, richtext.Symbol):
                index = self._text.index("end-1c")
                self._create_symbol(index, segment)
                if segment.bold:
                    self._text.tag_add("b", index)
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
            if tag == "b":
                self._refresh_symbol_sizes(start, end)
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

    def _insert_symbol(self, name, value=None):
        if name == "distance":
            answer = ctk.CTkInputDialog(title=richtext.SYMBOL_LABELS[name], text="Distance (1–99):").get_input()
            value = answer.strip() if answer else None
        elif name == "check":
            answer = ctk.CTkInputDialog(
                title=richtext.SYMBOL_LABELS[name],
                text="Suit and/or value range, e.g.\nhearts   ·   spades 2-9   ·   10-A").get_input()
            value = richtext.check_value(answer) if answer else None
        if not richtext.valid_value(name, value):
            return  # cancelled or invalid input
        self._create_symbol("insert", richtext.Symbol(name, value))
        self._text.focus_set()
        self._changed()

    def _create_symbol(self, index, symbol):
        tk_name = f"{symbol.name}__{symbol.value}" if symbol.value is not None else symbol.name
        self._text.image_create(index, image=self._symbol_photo(symbol), name=tk_name)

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

    @staticmethod
    def _symbol_key(image_name):
        """Embedded image name -> (symbol name, value): "bang", "distance__3", "check__spades:2-9"; Tk may add "#2"."""
        name, _, value = image_name.split("#")[0].partition("__")
        return name, value or None

    def _refresh_symbol_sizes(self, start, end):
        """Show bold symbols bigger (config.BOLD_SYMBOL_SCALE): swap the image of every symbol in the range."""
        for _key, image_name, index in self._text.dump(start, end, image=True):
            name, value = self._symbol_key(image_name)
            symbol = richtext.Symbol(name, value, bold="b" in self._text.tag_names(index))
            self._text.image_configure(index, image=self._symbol_photo(symbol))

    def _symbol_photo(self, symbol):
        key = (symbol.name, symbol.value, symbol.bold)
        if key not in self._symbol_images:
            if symbol.name in richtext.BLOCK_SYMBOLS:  # dividers span most of the text box, as on the card
                height = symbols.block_height(symbol.name, symbol.value, self._text_width * 0.9)
            else:
                linespace = tkfont.Font(font=self._text.cget("font")).metrics("linespace")
                height = max(10, symbols.symbol_height(symbol.name, symbol.value,
                                                       linespace * config.EDITOR_SYMBOL_SCALE, symbol.bold))
            image = symbols.scaled_symbol(symbol.name, symbol.value, height)
            self._symbol_images[key] = ImageTk.PhotoImage(image, master=self)
        return self._symbol_images[key]

    def _changed(self):
        self._on_change()
