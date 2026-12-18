"""Stockage SQLite : catalogue des îles + historique quotidien des métriques."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "fnbot.sqlite"

METRIC_COLS = (
    "unique_players",
    "plays",
    "minutes_played",
    "avg_minutes",
    "peak_ccu",
    "favorites",
    "recommendations",
    "d1",
    "d7",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS islands (
    code         TEXT PRIMARY KEY,
    title        TEXT,
    creator      TEXT,
    created_in   TEXT,
    category     TEXT,
    tags         TEXT,            -- JSON
    earns_payout INTEGER,
    first_seen   TEXT,            -- 1re fois vue dans le catalogue (date UTC)
    last_seen    TEXT,            -- dernière synchro du catalogue où elle était présente
    last_scanned TEXT,            -- dernier relevé de métriques (date UTC)
    catalog_pos  INTEGER,         -- rang dans le catalogue : 0 = île la plus récente
    genre        TEXT,            -- genre officiel (slug) d'après les classements d'Epic
    genre_rank   INTEGER          -- rang dans ce genre au dernier instantané
);
CREATE TABLE IF NOT EXISTS genres (
    slug     TEXT PRIMARY KEY,
    name     TEXT,
    total    INTEGER,             -- îles classées dans le genre
    snapshot TEXT                 -- instantané du dernier classement lu
);
-- Historique des classements : un instantané par jour, limité au haut de chaque genre.
CREATE TABLE IF NOT EXISTS genre_ranks (
    slug TEXT NOT NULL,
    day  TEXT NOT NULL,
    code TEXT NOT NULL,
    rank INTEGER NOT NULL,
    PRIMARY KEY (slug, day, code)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_genre_ranks_code ON genre_ranks(code);
CREATE TABLE IF NOT EXISTS metrics_daily (
    code            TEXT NOT NULL,
    day             TEXT NOT NULL,
    unique_players  REAL,
    plays           REAL,
    minutes_played  REAL,
    avg_minutes     REAL,
    peak_ccu        REAL,
    favorites       REAL,
    recommendations REAL,
    d1              REAL,
    d7              REAL,
    PRIMARY KEY (code, day)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_metrics_day ON metrics_daily(day);
CREATE INDEX IF NOT EXISTS idx_islands_scanned ON islands(last_scanned);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(path) if path else DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.executescript(SCHEMA)
    # Bases créées avant l'ajout des genres : on complète la table.
    have = {r[1] for r in db.execute("PRAGMA table_info(islands)")}
    for col, kind in (("genre", "TEXT"), ("genre_rank", "INTEGER")):
        if col not in have:
            db.execute(f"ALTER TABLE islands ADD COLUMN {col} {kind}")
    return db


def get_meta(db: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute(
        "INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def upsert_islands(db: sqlite3.Connection, rows: list[dict], day: str, start_pos: int = 0) -> None:
    """Insère ou met à jour une page du catalogue (l'API liste les îles de la plus récente à la plus ancienne)."""
    db.executemany(
        """
        INSERT INTO islands(code,title,creator,created_in,category,tags,earns_payout,first_seen,last_seen,catalog_pos)
        VALUES(?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(code) DO UPDATE SET
            title=excluded.title, creator=excluded.creator, created_in=excluded.created_in,
            category=excluded.category, tags=excluded.tags, earns_payout=excluded.earns_payout,
            last_seen=excluded.last_seen, catalog_pos=excluded.catalog_pos
        """,
        [
            (
                r["code"],
                r.get("title") or "",
                r.get("creatorCode") or "",
                r.get("createdIn") or "",
                (r.get("category") or "").strip(),
                json.dumps(r.get("tags") or [], ensure_ascii=False),
                1 if r.get("earnsPayout") else 0,
                day,
                day,
                start_pos + i,
            )
            for i, r in enumerate(rows)
        ],
    )


def save_metrics(db: sqlite3.Connection, code: str, days: list[dict], scanned_on: str) -> None:
    if days:
        db.executemany(
            f"""
            INSERT INTO metrics_daily(code,day,{",".join(METRIC_COLS)})
            VALUES(?,?,{",".join("?" * len(METRIC_COLS))})
            ON CONFLICT(code,day) DO UPDATE SET
            {",".join(f"{c}=COALESCE(excluded.{c},{c})" for c in METRIC_COLS)}
            """,
            [(code, d["day"], *[d.get(c) for c in METRIC_COLS]) for d in days],
        )
    db.execute("UPDATE islands SET last_scanned=? WHERE code=?", (scanned_on, code))
