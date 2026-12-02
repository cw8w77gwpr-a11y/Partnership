"""Datenbank-Zugriff für Partnership (SQLite)."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATENBANK_PFAD = Path(os.environ.get("PARTNERSHIP_DB", "/var/lib/partnership/partnership.db"))

SCHEMA_1 = """
CREATE TABLE IF NOT EXISTS konten (
    id               TEXT PRIMARY KEY,
    benutzername     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    emoji            TEXT NOT NULL,
    rolle            TEXT NOT NULL UNIQUE CHECK (rolle IN ('besitzerin', 'partner')),
    passwort_hash    TEXT NOT NULL,
    sitzungs_version INTEGER NOT NULL DEFAULT 1,
    fehlversuche     INTEGER NOT NULL DEFAULT 0,
    gesperrt_bis     TEXT,
    erstellt_am      TEXT NOT NULL,
    geaendert_am     TEXT NOT NULL
);
"""
SCHEMA_2 = """
CREATE TABLE IF NOT EXISTS eintraege (
    id            TEXT PRIMARY KEY,
    art           TEXT NOT NULL,
    inhalt        BLOB NOT NULL,
    geaendert_am  TEXT NOT NULL,
    geaendert_von TEXT NOT NULL REFERENCES konten(id),
    geloescht     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS schluessel_pruefung (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    pruefwert BLOB NOT NULL
);
"""

SCHEMA_3 = """
CREATE TABLE IF NOT EXISTS push_abos (
    id          TEXT PRIMARY KEY,
    konto_id    TEXT NOT NULL REFERENCES konten(id) ON DELETE CASCADE,
    abo         BLOB NOT NULL,
    erstellt_am TEXT NOT NULL
);
"""

SCHEMA_4 = """
CREATE TABLE IF NOT EXISTS push_protokoll (
    id          TEXT PRIMARY KEY,
    gesendet_am TEXT NOT NULL
);
"""

SCHEMA_5 = """
CREATE TABLE IF NOT EXISTS einstellungen (
    name TEXT PRIMARY KEY,
    wert TEXT NOT NULL
);
"""

SCHEMA_6 = """
CREATE TABLE IF NOT EXISTS fragen (
    id               INTEGER PRIMARY KEY,
    inhalt           BLOB NOT NULL,
    wiederkehrend    INTEGER NOT NULL DEFAULT 0,
    faktor           INTEGER NOT NULL DEFAULT 5 CHECK (faktor BETWEEN 1 AND 10),
    von_konto        TEXT REFERENCES konten(id) ON DELETE SET NULL,
    erstellt_am      TEXT NOT NULL,
    gestellt_anzahl  INTEGER NOT NULL DEFAULT 0,
    zuletzt_gestellt TEXT,
    geloescht        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS tagesfragen (
    datum    TEXT PRIMARY KEY,
    frage_id INTEGER NOT NULL REFERENCES fragen(id)
);

CREATE TABLE IF NOT EXISTS frage_antworten (
    datum          TEXT NOT NULL,
    konto_id       TEXT NOT NULL REFERENCES konten(id) ON DELETE CASCADE,
    inhalt         BLOB NOT NULL,
    beantwortet_am TEXT NOT NULL,
    PRIMARY KEY (datum, konto_id)
);
"""

@contextmanager
def verbindung():
    v = sqlite3.connect(DATENBANK_PFAD, timeout=10)
    v.row_factory = sqlite3.Row
    v.execute("PRAGMA foreign_keys = ON")
    try:
        yield v
        v.commit()
    except Exception:
        v.rollback()
        raise
    finally:
        v.close()


def einrichten():
    with verbindung() as v:
        version = v.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            v.executescript(SCHEMA_1)
            v.execute("PRAGMA user_version = 1")
        if version < 2:
            v.executescript(SCHEMA_2)
            v.execute("PRAGMA user_version = 2")
        if version < 3:
            v.executescript(SCHEMA_3)
            v.execute("PRAGMA user_version = 3")
        if version < 4:
            v.executescript(SCHEMA_4)
            v.execute("PRAGMA user_version = 4")
        if version < 5:
            v.executescript(SCHEMA_5)
            v.execute("PRAGMA user_version = 5")
        if version < 6:
            v.executescript(SCHEMA_6)
            v.execute("PRAGMA user_version = 6")
