"""Collecte : synchro du catalogue puis relevé des métriques île par île."""

from __future__ import annotations

import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import store
from .api import ApiError, EpicClient, parse_daily_metrics


def log(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc):%H:%M:%S}] {msg}", file=sys.stderr, flush=True)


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


def select_codes(db: sqlite3.Connection, mode: str, dormant_budget: int = 30000) -> list[str]:
    """Choisit les îles à relever aujourd'hui.

    full   : tout le catalogue (reprend là où il s'est arrêté).
    active : îles vivantes (données sur les 10 derniers jours) + nouvelles îles
             + un lot tournant d'îles dormantes, pour repérer celles qui se réveillent.
    """
    today = store.today_utc()
    synced = store.get_meta(db, "catalog_synced") or today
    todo = "(last_scanned IS NULL OR last_scanned < ?)"
    if mode == "full":
        rows = db.execute(
            f"SELECT code FROM islands WHERE last_seen >= ? AND {todo} ORDER BY catalog_pos", (synced, today)
        )
        return [r[0] for r in rows]

    since = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
    fresh = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
    live = db.execute(
        f"""
        SELECT code FROM islands
        WHERE last_seen >= ? AND {todo}
          AND (last_scanned IS NULL OR first_seen >= ?
               OR code IN (SELECT DISTINCT code FROM metrics_daily WHERE day >= ?))
        """,
        (synced, today, fresh, since),
    ).fetchall()
    codes = [r[0] for r in live]
    seen = set(codes)
    dormant = db.execute(
        f"SELECT code FROM islands WHERE last_seen >= ? AND {todo} ORDER BY last_scanned ASC LIMIT ?",
        (synced, today, dormant_budget + len(codes)),
    )
    extra = [r[0] for r in dormant if r[0] not in seen][:dormant_budget]
    return codes + extra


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
    return {"scanned": done, "with_data": with_data, "failed": failed}
