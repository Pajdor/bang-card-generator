"""Local storage: card collections in SQLite, artwork files in a folder next to the database.

Created on first run, next to the script (or next to the exe when packaged with PyInstaller):

    data/
        cards.db      collections, cards and app settings
        artwork/      copies of imported artwork, referenced from cards.db by file name

No GUI code here.
"""
import re
import shutil
import sqlite3
import sys
import uuid
from dataclasses import dataclass, fields
from pathlib import Path

from card_model import Card

SCHEMA_VERSION = 1
_ARTWORK_PREFIX = re.compile(r"^[0-9a-f]{8}-")  # random prefix added to imported artwork names
CARD_COLUMNS = [f.name for f in fields(Card) if f.name != "id"]

_SCHEMA = """
BEGIN;
CREATE TABLE collections (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE cards (
    id            INTEGER PRIMARY KEY,
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    kind          TEXT NOT NULL CHECK (kind IN ('standard', 'character')),
    title         TEXT NOT NULL,
    value         TEXT,
    suit          INTEGER CHECK (suit BETWEEN 0 AND 3),
    health        INTEGER CHECK (health BETWEEN 1 AND 20),
    border_color  TEXT NOT NULL,
    art_file      TEXT,                       -- NULL = built-in default artwork
    subtitle      TEXT NOT NULL DEFAULT '',
    description   TEXT NOT NULL DEFAULT '',   -- rich text markup (richtext.py)
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((kind = 'standard' AND value IS NOT NULL AND suit IS NOT NULL AND health IS NULL)
        OR (kind = 'character' AND health IS NOT NULL AND value IS NULL AND suit IS NULL))
);
CREATE INDEX cards_collection ON cards(collection_id);
CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
PRAGMA user_version = 1;
COMMIT;
"""


def default_data_dir() -> Path:
    """`data/` next to the exe when frozen by PyInstaller, otherwise in the project root (next to src/)."""
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "data"


@dataclass
class Collection:
    id: int
    name: str


class CardStore:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.artwork_dir = self.data_dir / "artwork"
        self.artwork_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "cards.db"
        self._db = sqlite3.connect(self.db_path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        if self._db.execute("PRAGMA user_version").fetchone()[0] < 1:
            self._db.executescript(_SCHEMA)
        # Future schema changes: check user_version and migrate here.

    def close(self):
        self._db.close()

    # ----- collections -----
    def collections(self) -> list[Collection]:
        rows = self._db.execute("SELECT id, name FROM collections ORDER BY name COLLATE NOCASE, id")
        return [Collection(row["id"], row["name"]) for row in rows]

    def create_collection(self, name: str) -> Collection:
        with self._db:
            cursor = self._db.execute("INSERT INTO collections (name) VALUES (?)", (name,))
        return Collection(cursor.lastrowid, name)

    def rename_collection(self, collection_id: int, name: str):
        with self._db:
            self._db.execute("UPDATE collections SET name = ? WHERE id = ?", (name, collection_id))

    def delete_collection(self, collection_id: int):
        """Delete the collection, its cards, and artwork no other card uses."""
        rows = self._db.execute("SELECT art_file FROM cards WHERE collection_id = ?", (collection_id,))
        files = {row["art_file"] for row in rows}
        with self._db:
            self._db.execute("DELETE FROM collections WHERE id = ?", (collection_id,))
        self._remove_unused_artwork(files)

    # ----- cards -----
    def cards(self, collection_id: int) -> list[Card]:
        rows = self._db.execute("SELECT * FROM cards WHERE collection_id = ? ORDER BY id", (collection_id,))
        return [self._row_to_card(row) for row in rows]

    def get_card(self, card_id: int) -> Card | None:
        row = self._db.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
        return self._row_to_card(row) if row else None

    def create_card(self, card: Card) -> Card:
        card = card.normalized()
        placeholders = ", ".join("?" * len(CARD_COLUMNS))
        with self._db:
            cursor = self._db.execute(
                f"INSERT INTO cards ({', '.join(CARD_COLUMNS)}) VALUES ({placeholders})",
                [getattr(card, column) for column in CARD_COLUMNS],
            )
        card.id = cursor.lastrowid
        return card

    def update_card(self, card: Card):
        """Save `card`; artwork it no longer uses is deleted if no other card uses it."""
        card = card.normalized()
        old = self.get_card(card.id)
        assignments = ", ".join(f"{column} = ?" for column in CARD_COLUMNS)
        with self._db:
            self._db.execute(
                f"UPDATE cards SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                [getattr(card, column) for column in CARD_COLUMNS] + [card.id],
            )
        if old:
            self._remove_unused_artwork({old.art_file})

    def delete_card(self, card_id: int):
        old = self.get_card(card_id)
        with self._db:
            self._db.execute("DELETE FROM cards WHERE id = ?", (card_id,))
        if old:
            self._remove_unused_artwork({old.art_file})

    # ----- settings -----
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self._db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value):
        with self._db:
            self._db.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, None if value is None else str(value)),
            )

    def last_opened_card_id(self) -> int | None:
        """Card that was open when the app was last used, if it still exists."""
        value = self.get_setting("last_card_id")
        return int(value) if value and value.isdigit() and self.get_card(int(value)) else None

    # ----- artwork -----
    def import_artwork(self, source: str | Path) -> str:
        """Copy an image into artwork/ and return its stored file name."""
        source = Path(source)
        while True:
            name = f"{uuid.uuid4().hex[:8]}-{source.name}"
            if not (self.artwork_dir / name).exists():
                break
        shutil.copy2(source, self.artwork_dir / name)
        return name

    def artwork_path(self, file_name: str) -> Path:
        return self.artwork_dir / file_name

    def stored_artwork_name(self, path: str | Path) -> str | None:
        """The stored file name if `path` is already inside artwork/, otherwise None."""
        path = Path(path).resolve()
        return path.name if path.parent == self.artwork_dir.resolve() else None

    def display_name(self, path: str | Path) -> str:
        """File name for the UI, without the random prefix added to stored artwork."""
        name = Path(path).name
        return _ARTWORK_PREFIX.sub("", name) if self.stored_artwork_name(path) else name

    def _remove_unused_artwork(self, file_names):
        for name in file_names:
            if not name:
                continue
            in_use = self._db.execute("SELECT 1 FROM cards WHERE art_file = ? LIMIT 1", (name,)).fetchone()
            if not in_use:
                (self.artwork_dir / name).unlink(missing_ok=True)

    @staticmethod
    def _row_to_card(row) -> Card:
        return Card(id=row["id"], **{column: row[column] for column in CARD_COLUMNS})
