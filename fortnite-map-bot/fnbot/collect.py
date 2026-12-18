"""Collecte : catalogue, classements officiels par genre, puis métriques île par île."""

from __future__ import annotations

import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import store
from .api import ApiError, EpicClient, parse_daily_metrics

RECENT_DEFAULT = 8000  # dernières publications toujours relevées (≈ 2 semaines de sorties)
HISTORY_DEPTH = 1000   # rangs conservés par genre pour les jours passés (suivi des montées)
HOT_RANK = 300         # une île passée dans le top 300 de son genre cette semaine est toujours relevée


def log(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc):%H:%M:%S}] {msg}", file=sys.stderr, flush=True)


def days_ago(n: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d")


def sync_catalog(db: sqlite3.Connection, client: EpicClient) -> dict:
    """Télécharge tout le catalogue (≈1 min). Repère les nouvelles îles."""
    day = store.today_utc()
    before = db.execute("SELECT COUNT(*) FROM islands").fetchone()[0]
    total = 0
    for page in client.iter_catalog():
        store.upsert_islands(db, page, day, start_pos=total)
        total += len(page)
        if total % 50000 < len(page):
            log(f"catalogue : {total} îles…")
    db.commit()
    after = db.execute("SELECT COUNT(*) FROM islands").fetchone()[0]
    store.set_meta(db, "catalog_synced", day)
    db.commit()
    stats = {"listed": total, "known": after, "new": after - before if before else 0}
    log(f"catalogue synchronisé : {total} îles listées, {stats['new']} nouvelles")
    return stats


def ranking_depth(total: int) -> int:
    """Jusqu'à quel rang un genre est relevé et historisé.

    Au-delà du rang ~2000 d'un genre, les îles ont presque toutes moins de
    100 joueurs par jour ; les très gros genres (Shooter) descendent plus bas.
    """
    return min(total, max(2500, total // 25))


def sync_rankings(db: sqlite3.Connection, client: EpicClient, backfill_days: int = 7, workers: int = 8) -> dict:
    """Lit les classements officiels de chaque genre.

    - Dernier instantané : classement complet, pour donner à chaque île son genre et son rang.
    - Jours précédents (7 max, limite de l'API) : seulement le haut de chaque genre,
      pour suivre les montées et retrouver les îles qui étaient fortes en début de semaine.
    """
    genres = client.genres()
    if not genres:
        log("classements : aucun genre renvoyé par l'API")
        return {"genres": 0}

    def latest(genre: dict):
        meta, rows = client.genre_ranking(genre["slug"])
        return genre, meta, rows

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(latest, genres))

    newest = None
    for genre, meta, rows in results:
        slug = genre["slug"]
        snapshot = meta.get("snapshot") or ""
        day = snapshot[:10] or store.today_utc()
        newest = max(newest or snapshot, snapshot)
        total = meta.get("total") or len(rows)
        db.execute(
            "INSERT INTO genres(slug,name,total,snapshot) VALUES(?,?,?,?) "
            "ON CONFLICT(slug) DO UPDATE SET name=excluded.name,total=excluded.total,snapshot=excluded.snapshot",
            (slug, genre.get("displayName") or slug, total, snapshot),
        )
        db.execute("UPDATE islands SET genre=NULL, genre_rank=NULL WHERE genre=?", (slug,))
        db.executemany("UPDATE islands SET genre=?, genre_rank=? WHERE code=?", [(slug, rank, code) for rank, code in rows])
        depth = ranking_depth(total)
        db.executemany(
            "INSERT OR REPLACE INTO genre_ranks(slug,day,code,rank) VALUES(?,?,?,?)",
            [(slug, day, code, rank) for rank, code in rows[:depth]],
        )
        log(f"classement {slug} : {total} îles classées, haut du genre = {depth}")
    db.commit()

    # Jours passés : même heure que le dernier instantané, pour comparer ce qui est comparable.
    filled = 0
    if newest:
        base = datetime.strptime(newest[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        totals = {r["slug"]: r["total"] for r in db.execute("SELECT slug,total FROM genres")}
        for back in range(1, backfill_days + 1):
            at = base - timedelta(days=back)
            day = at.strftime("%Y-%m-%d")
            if db.execute("SELECT 1 FROM genre_ranks WHERE day=? LIMIT 1", (day,)).fetchone():
                continue
            stamp = at.strftime("%Y-%m-%dT%H:00:00.000Z")

            def past(genre: dict, stamp=stamp):
                try:
                    _, rows = client.genre_ranking(genre["slug"], at=stamp, limit=min(HISTORY_DEPTH, totals[genre["slug"]]))
                except ApiError:  # instantané trop ancien ou absent
                    rows = []
                return genre["slug"], rows

            with ThreadPoolExecutor(max_workers=workers) as pool:
                for slug, rows in pool.map(past, genres):
                    db.executemany(
                        "INSERT OR REPLACE INTO genre_ranks(slug,day,code,rank) VALUES(?,?,?,?)",
                        [(slug, day, code, rank) for rank, code in rows],
                    )
                    filled += len(rows)
            db.commit()
    store.set_meta(db, "rankings_synced", store.today_utc())
    db.commit()
    log(f"classements synchronisés : {len(genres)} genres, {filled} rangs d'historique ajoutés")
    return {"genres": len(genres), "history_rows": filled}


def select_codes(db: sqlite3.Connection, mode: str, recent: int = RECENT_DEFAULT) -> list[str]:
    """Choisit les îles à relever aujourd'hui (reprend là où il s'est arrêté).

    top  : le haut de chaque genre au dernier classement, les îles passées dans le
           top 300 de leur genre cette semaine, les dernières publications et les
           îles qui avaient des joueurs ces 10 derniers jours.
           Mesuré sur 22 000 îles relevées intégralement : cette sélection retrouve
           99 % du temps de jeu et 96 % des îles à plus de 200 joueurs par jour,
           en moins d'une heure au lieu de quatre.
    full : tout le catalogue.
    """
    today = store.today_utc()
    synced = store.get_meta(db, "catalog_synced") or today
    todo = "(last_scanned IS NULL OR last_scanned < ?)"
    if mode == "full":
        rows = db.execute(
            f"SELECT code FROM islands WHERE last_seen >= ? AND {todo} ORDER BY catalog_pos", (synced, today)
        )
        return [r[0] for r in rows]
    rows = db.execute(
        f"""
        SELECT code FROM islands
        WHERE last_seen >= ? AND {todo}
          AND (catalog_pos < ?
               OR code IN (SELECT code FROM genre_ranks WHERE day = (SELECT MAX(day) FROM genre_ranks))
               OR code IN (SELECT DISTINCT code FROM genre_ranks WHERE day >= ? AND rank <= ?)
               OR code IN (SELECT code FROM metrics_daily WHERE day >= ? GROUP BY code HAVING MAX(unique_players) >= 20))
        ORDER BY (genre_rank IS NULL), genre_rank, catalog_pos
        """,
        (synced, today, recent, days_ago(8), HOT_RANK, days_ago(10)),
    )
    return [r[0] for r in rows]


def scan_metrics(
    db: sqlite3.Connection,
    client: EpicClient,
    codes: list[str],
    workers: int = 32,
    batch: int = 1000,
    max_seconds: float | None = None,
) -> dict:
    """Relève les métriques quotidiennes. Écrit par lots : interruption sans perte."""
    today = store.today_utc()
    started = time.monotonic()
    done = with_data = failed = 0

    def fetch(code: str):
        try:
            return code, parse_daily_metrics(client.island_metrics(code)), None
        except ApiError as err:
            return code, [], err

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(codes), batch):
            chunk = codes[start : start + batch]
            for code, days, err in pool.map(fetch, chunk):
                if err is not None:
                    failed += 1
                    continue
                store.save_metrics(db, code, days, today)
                done += 1
                with_data += bool(days)
            db.commit()
            elapsed = time.monotonic() - started
            speed = (done + failed) / max(elapsed, 0.001)
            left = (len(codes) - start - len(chunk)) / max(speed, 0.001)
            log(
                f"relevé : {done + failed}/{len(codes)} "
                f"({with_data} avec données, {failed} échecs) — "
                f"{speed:.1f}/s, reste ≈{left / 60:.0f} min, débit cible {client.limiter.rate:.0f}/s"
            )
            if max_seconds and elapsed > max_seconds:
                log("limite de temps atteinte — relancez la commande pour reprendre")
                break
    remaining = len(codes) - done - failed
    return {"scanned": done, "with_data": with_data, "failed": failed, "remaining": remaining}
