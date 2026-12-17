"""Rich text for card descriptions, stored as simple BBCode-style markup:

    [b]bold[/b]   [i]italic[/i]   [color=red]colored[/color]   (color names: config.TEXT_COLORS)
    [hearts] [clubs] [diamonds] [spades]                        suit symbols
    [bang] [missed] [draw] [discard] [life]                     rule symbols
    [player] [reachable] [all] [distance=2]                     target symbols (distance 1-99)
    [[                                                          a literal "["

Tags can be nested. Unknown or unmatched tags are kept as plain text. No GUI or Pillow code here.
"""
import re
from dataclasses import dataclass

SUITS = ("hearts", "clubs", "diamonds", "spades")  # index = suit number in config.SUITS
RULE_SYMBOLS = ("bang", "missed", "draw", "discard", "life", "player", "reachable", "all")
NUMBERED_SYMBOLS = ("distance",)  # written as [distance=N]
SYMBOL_NAMES = SUITS + RULE_SYMBOLS + NUMBERED_SYMBOLS
SYMBOL_LABELS = {  # tooltips / documentation
    "bang": "BANG!", "missed": "Missed!", "draw": "Draw a card", "discard": "Discard a card",
    "life": "Regain one life point", "player": "Any one player", "reachable": "Any one player at a reachable distance",
    "all": "All other players", "distance": "A player at distance X",
}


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
    number: int | None = None  # only for NUMBERED_SYMBOLS

    @property
    def markup(self) -> str:
        return f"[{self.name}={self.number}]" if self.name in NUMBERED_SYMBOLS else f"[{self.name}]"


_TOKEN = re.compile(
    r"\[\["
    r"|\[(/?)(b|i|color)(?:=([A-Za-z_]+))?\]"
    r"|\[(" + "|".join(SUITS + RULE_SYMBOLS) + r")\]"
    r"|\[(" + "|".join(NUMBERED_SYMBOLS) + r")=([1-9][0-9]?)\]"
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
        closing, tag, value, symbol, numbered, number = match.groups()
        if token == "[[":
            add_text("[")
        elif symbol:
            segments.append(Symbol(symbol))
        elif numbered:
            segments.append(Symbol(numbered, int(number)))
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
    parts = []
    for segment in _merge(segments):
        if isinstance(segment, Symbol):
            parts.append(segment.markup)
            continue
        opening, closing = "", ""
        if segment.style.color:
            opening, closing = opening + f"[color={segment.style.color}]", "[/color]" + closing
        if segment.style.bold:
            opening, closing = opening + "[b]", "[/b]" + closing
        if segment.style.italic:
            opening, closing = opening + "[i]", "[/i]" + closing
        parts.append(opening + segment.text.replace("[", "[[") + closing)
    return "".join(parts)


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
