"""The card data structure, shared by the renderer, storage and GUI.

Every card:      title, artwork                           (mandatory)
                 subtitle, description (rich text)        (optional)
Standard card:   + value and suit, border color preset    (mandatory)
Character card:  + health 1-20                            (mandatory)
                 border is always the character-template color
"""
from dataclasses import dataclass

STANDARD = "standard"
CHARACTER = "character"
KINDS = (STANDARD, CHARACTER)

VALUES = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
SUIT_COUNT = 4  # 0 hearts, 1 clubs, 2 diamonds, 3 spades (see config.SUITS)
MIN_HEALTH, MAX_HEALTH = 1, 20
DEFAULT_HEALTH = 4
CHARACTER_BORDER_COLOR = "olive"  # key of config.BORDER_COLORS; fixed for character cards


@dataclass
class Card:
    id: int | None = None
    collection_id: int | None = None
    kind: str = STANDARD
    title: str = "New card"
    value: str | None = "A"  # standard cards only
    suit: int | None = 0  # standard cards only
    health: int | None = None  # character cards only
    border_color: str = "brown"  # key of config.BORDER_COLORS
    art_file: str | None = None  # stored artwork file name; None = the built-in default artwork
    subtitle: str = ""
    description: str = ""  # rich text markup, see richtext.py

    def normalized(self) -> "Card":
        """Copy with only the fields that belong to this kind of card set (and in range)."""
        values = dict(self.__dict__)
        if self.kind == CHARACTER:
            values.update(value=None, suit=None, border_color=CHARACTER_BORDER_COLOR)
            values["health"] = min(MAX_HEALTH, max(MIN_HEALTH, self.health or DEFAULT_HEALTH))
        else:
            values.update(kind=STANDARD, health=None)
            values["value"] = self.value if self.value in VALUES else VALUES[-1]
            values["suit"] = self.suit if self.suit in range(SUIT_COUNT) else 0
        return Card(**values)

    def problems(self) -> list[str]:
        """Human-readable reasons the card is incomplete (empty list = valid)."""
        return ["Title is required."] if not self.title.strip() else []
