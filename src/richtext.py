"""Rich text for card descriptions, stored as simple BBCode-style markup:

    [b]bold[/b]   [i]italic[/i]   [color=red]colored[/color]   (color names: config.TEXT_COLORS)
    [hearts] [clubs] [diamonds] [spades]                        suit symbols
    [bang] [missed] [draw] [discard] [life]                     rule symbols
    [player] [reachable] [all] [distance=2]                     target symbols (distance 1-99)
    [check=hearts] [check=spades:2-9] [check=10-A]              "draw!" check card (suit and/or value range)
    [card] [card=2]                                             any card(s) from hand (1-5)
    [cube]                                                      cube (Armed & Dangerous)
    [divider] [divider=timer]                                   divider line between two effects (own row);
                                                                "timer" has a stopwatch in the middle
    [b][bang][/b]                                               bold symbols are bigger (not [divider])
    [[                                                          a literal "["

Tags can be nested. Unknown or unmatched tags are kept as plain text. No GUI or Pillow code here.
"""
import re
from dataclasses import dataclass

SUITS = ("hearts", "clubs", "diamonds", "spades")  # index = suit number in config.SUITS
RULE_SYMBOLS = ("bang", "missed", "draw", "discard", "life", "player", "reachable", "all")
DRAWN_SYMBOLS = ("card", "cube", "divider", "check")  # drawn in code (symbols.py), no image file
VALUE_SYMBOLS = ("distance", "check", "card", "divider")  # written as [name=value]; card/divider may omit it
BLOCK_SYMBOLS = ("divider",)  # always on a row of their own
DIVIDER_STYLES = ("timer",)  # [divider=timer]; plain [divider] is the dot style
SYMBOL_NAMES = SUITS + RULE_SYMBOLS + ("distance",) + DRAWN_SYMBOLS
SYMBOL_LABELS = {  # tooltips / documentation
    "bang": "BANG!", "missed": "Missed!", "draw": "Draw a card", "discard": "Discard a card",
    "life": "Regain one life point", "player": "Any one player", "reachable": "Any one player at a reachable distance",
    "all": "All other players", "distance": "A player at distance X", "check": '"Draw!" check',
    "card": "Any card from your hand", "cube": "Cube", "divider": "Divider between two effects",
}
CARD_VALUES = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
_RANGE = re.compile(r"(10|[2-9JQKA])-(10|[2-9JQKA])")


def parse_check(value: str) -> tuple[str | None, str | None] | None:
    """'spades:2-9' -> ('spades', '2-9'); 'hearts' -> ('hearts', None); '10-A' -> (None, '10-A'); invalid -> None."""
    if ":" in value:
        suit, card_range = value.split(":", 1)
    elif value in SUITS:
        suit, card_range = value, ""
    else:
        suit, card_range = "", value
    if suit and suit not in SUITS:
        return None
    if card_range and not _RANGE.fullmatch(card_range):
        return None
    if not suit and not card_range:
        return None
    return suit or None, card_range or None


def check_value(text: str) -> str | None:
    """Loose user input ('Spades 2-9', 'h', '10-a') -> canonical [check=...] value, or None if invalid."""
    words = text.strip().replace(":", " ").split()
    suit = card_range = None
    for word in words:
        match = next((s for s in SUITS if s.startswith(word.lower())), None)
        if match and not suit:
            suit = match
        elif not card_range and _RANGE.fullmatch(word.upper()):
            card_range = word.upper()
        else:
            return None
    if not suit and not card_range:
        return None
    return ":".join(part for part in (suit, card_range) if part)


def valid_value(name: str, value: str | None) -> bool:
    if name == "distance":
        return value is not None and value.isdigit() and 1 <= int(value) <= 99 and not value.startswith("0")
    if name == "card":
        return value is None or value in ("1", "2", "3", "4", "5")
    if name == "check":
        return value is not None and parse_check(value) is not None
    if name == "divider":
        return value is None or value in DIVIDER_STYLES
    return value is None


@dataclass(frozen=True)
class Style:
    bold: bool = False
    italic: bool = False
    color: str | None = None


@dataclass
class TextRun:
    text: str
    style: Style = Style()


@dataclass(frozen=True)
class Symbol:
    name: str
    value: str | None = None  # only for VALUE_SYMBOLS, e.g. "2" for [distance=2], "spades:2-9" for [check=...]
    bold: bool = False  # bold symbols are drawn bigger (written [b][bang][/b]); block symbols ignore it

    def __post_init__(self):
        if self.bold and self.name in BLOCK_SYMBOLS:
            object.__setattr__(self, "bold", False)

    @property
    def markup(self) -> str:
        return f"[{self.name}={self.value}]" if self.value is not None else f"[{self.name}]"


_TOKEN = re.compile(
    r"\[\["
    r"|\[(/?)(b|i|color)(?:=([A-Za-z_]+))?\]"
    r"|\[(" + "|".join(SYMBOL_NAMES) + r")(?:=([A-Za-z0-9:\-]+))?\]"
)


def parse(markup: str) -> list:
    """Markup -> list of TextRun / Symbol (adjacent runs with the same style are merged)."""
    segments = []
    depth = {"b": 0, "i": 0}
    colors = []

    def add_text(text):
        if not text:
            return
        style = Style(depth["b"] > 0, depth["i"] > 0, colors[-1] if colors else None)
        if segments and isinstance(segments[-1], TextRun) and segments[-1].style == style:
            segments[-1].text += text
        else:
            segments.append(TextRun(text, style))

    pos = 0
    for match in _TOKEN.finditer(markup):
        add_text(markup[pos:match.start()])
        pos = match.end()
        token = match.group(0)
        closing, tag, value, symbol, symbol_value = match.groups()
        if token == "[[":
            add_text("[")
        elif symbol and valid_value(symbol, symbol_value):
            segments.append(Symbol(symbol, symbol_value, bold=depth["b"] > 0))
        elif symbol:
            add_text(token)  # e.g. [distance=0] or [check=nope]: keep it as text
        elif tag == "color" and not closing and value:
            colors.append(value.lower())
        elif tag == "color" and closing and not value and colors:
            colors.pop()
        elif tag in depth and not value and not closing:
            depth[tag] += 1
        elif tag in depth and not value and closing and depth[tag]:
            depth[tag] -= 1
        else:
            add_text(token)  # malformed or unmatched tag: keep it as text
    add_text(markup[pos:])
    return segments


def serialize(segments) -> str:
    """List of TextRun / Symbol -> markup."""
    parts = []  # [opening, body, closing]; neighbours with the same tags share them: "[b]Hit [bang][/b]"
    for segment in _merge(segments):
        if isinstance(segment, Symbol):
            opening, closing = ("[b]", "[/b]") if segment.bold else ("", "")
            body = segment.markup
        else:
            opening, closing = "", ""
            if segment.style.color:
                opening, closing = opening + f"[color={segment.style.color}]", "[/color]" + closing
            if segment.style.bold:
                opening, closing = opening + "[b]", "[/b]" + closing
            if segment.style.italic:
                opening, closing = opening + "[i]", "[/i]" + closing
            body = segment.text.replace("[", "[[")
        if parts and opening and parts[-1][0] == opening and parts[-1][2] == closing:
            parts[-1][1] += body
        else:
            parts.append([opening, body, closing])
    return "".join(opening + body + closing for opening, body, closing in parts)


def escape(plain_text: str) -> str:
    """Plain text -> markup that renders exactly that text."""
    return plain_text.replace("[", "[[")


def _merge(segments):
    merged = []
    for segment in segments:
        if isinstance(segment, TextRun):
            if not segment.text:
                continue
            if merged and isinstance(merged[-1], TextRun) and merged[-1].style == segment.style:
                merged[-1] = TextRun(merged[-1].text + segment.text, segment.style)
                continue
        merged.append(segment)
    return merged
