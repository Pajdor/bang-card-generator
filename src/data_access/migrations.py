"""Database schema and migrations for data/cards.db (used by storage.py). No GUI code here.

The schema version is stored in SQLite's `PRAGMA user_version`:
    1  collections, cards (standard/character), settings
    2  shop cards: `price` column and the 'shop' kind

To change the schema: bump SCHEMA_VERSION, update _SCHEMA (used for new databases) and add a
_MIGRATE_<old>_TO_<new> script plus a step in migrate().
"""
import sqlite3

SCHEMA_VERSION = 2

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
    kind          TEXT NOT NULL CHECK (kind IN ('standard', 'character', 'shop')),
    title         TEXT NOT NULL,
    value         TEXT,
    suit          INTEGER CHECK (suit BETWEEN 0 AND 3),
    health        INTEGER CHECK (health BETWEEN 1 AND 20),
    price         INTEGER CHECK (price BETWEEN 1 AND 10),
    border_color  TEXT NOT NULL,
    art_file      TEXT,                       -- NULL = built-in default artwork
    subtitle      TEXT NOT NULL DEFAULT '',
    description   TEXT NOT NULL DEFAULT '',   -- rich text markup (richtext.py)
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((kind = 'standard' AND value IS NOT NULL AND suit IS NOT NULL AND health IS NULL AND price IS NULL)
        OR (kind = 'character' AND health IS NOT NULL AND value IS NULL AND suit IS NULL AND price IS NULL)
        OR (kind = 'shop' AND price IS NOT NULL AND value IS NULL AND suit IS NULL AND health IS NULL))
);
CREATE INDEX cards_collection ON cards(collection_id);
CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
PRAGMA user_version = 2;
COMMIT;
"""


# v1 -> v2: shop cards (price column, new kind). SQLite can't change CHECK constraints, so the table is rebuilt.
_CARDS_TABLE_V2 = _SCHEMA[_SCHEMA.index("CREATE TABLE cards ("):_SCHEMA.index("CREATE INDEX cards_collection")]
_MIGRATE_1_TO_2 = f"""
BEGIN;
ALTER TABLE cards RENAME TO cards_v1;
{_CARDS_TABLE_V2}
INSERT INTO cards (id, collection_id, kind, title, value, suit, health, border_color, art_file, subtitle,
                   description, created_at, updated_at)
    SELECT id, collection_id, kind, title, value, suit, health, border_color, art_file, subtitle,
           description, created_at, updated_at FROM cards_v1;
DROP TABLE cards_v1;
CREATE INDEX cards_collection ON cards(collection_id);
PRAGMA user_version = 2;
COMMIT;
"""


def migrate(db: sqlite3.Connection):
    """Create the schema in a new database, or upgrade an older one to SCHEMA_VERSION."""
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version < 1:
        db.executescript(_SCHEMA)  # a new database gets the current schema directly
        return
    if version < 2:
        db.execute("PRAGMA foreign_keys = OFF")  # the table rebuild must not cascade-delete anything
        db.executescript(_MIGRATE_1_TO_2)
