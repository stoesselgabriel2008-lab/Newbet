"""Sauvegarde compacte de l'historique, versionnable dans git.

La base SQLite (data/) n'est pas versionnée : sur une machine jetable (session
cloud, CI) elle disparaît, et l'API ne garde que 7 jours. `export` écrit donc un
petit fichier CSV compressé par jour de données dans history/ ; `restore`
reconstruit la base à partir de ces fichiers, sans refaire le scan complet.

On ne sauvegarde que les îles qui comptent (≥ N joueurs sur la période) : le
catalogue, lui, se re-télécharge en une minute.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import sqlite3
from pathlib import Path

from . import store
from .collect import HISTORY_DEPTH, log

COLUMNS = ("code", "day", *store.METRIC_COLS)
RANK_COLUMNS = ("slug", "code", "rank")


def _write_gz(path: Path, header: tuple, rows) -> None:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for r in rows:
        writer.writerow(["" if v is None else (int(v) if isinstance(v, float) and v.is_integer() else v) for v in r])
    # mtime=0 : même contenu => même fichier, donc pas de faux changement dans git
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode("utf-8"))


def export(db: sqlite3.Connection, out_dir: Path, min_players: int = 20) -> list[Path]:
    """Écrit un fichier par jour complet présent en base (réécrit les 2 derniers, qui peuvent encore bouger)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    days = [
        r[0]
        for r in db.execute(
            "SELECT DISTINCT m.day FROM metrics_daily m JOIN islands i USING(code) WHERE m.day < i.last_scanned ORDER BY m.day"
        )
    ]
    written = []
    for day in days:
        path = out_dir / f"{day}.csv.gz"
        if path.exists() and day not in days[-2:]:
            continue
        rows = db.execute(
            f"""
            SELECT m.{", m.".join(COLUMNS)} FROM metrics_daily m JOIN islands i USING(code)
            WHERE m.day = ? AND m.day < i.last_scanned
              AND m.code IN (SELECT code FROM metrics_daily GROUP BY code HAVING MAX(unique_players) >= ?)
            ORDER BY m.code
            """,
            (day, min_players),
        ).fetchall()
        if not rows:
            continue
        _write_gz(path, COLUMNS, rows)
        written.append(path)
    # Classements officiels : le haut de chaque genre, un fichier par jour.
    rank_days = [r[0] for r in db.execute("SELECT DISTINCT day FROM genre_ranks ORDER BY day")]
    for day in rank_days:
        path = out_dir / f"ranks-{day}.csv.gz"
        if path.exists() and day != rank_days[-1]:
            continue
        rows = db.execute(
            "SELECT slug, code, rank FROM genre_ranks WHERE day = ? AND rank <= ? ORDER BY slug, rank", (day, HISTORY_DEPTH)
        ).fetchall()
        if rows:
            _write_gz(path, RANK_COLUMNS, rows)
            written.append(path)
    newest = db.execute("SELECT code FROM islands WHERE catalog_pos IS NOT NULL ORDER BY catalog_pos LIMIT 1").fetchone()
    state = {
        "exported_on": store.today_utc(),
        # Île la plus récente du catalogue au moment de l'export : tout ce qui est
        # plus ancien était déjà connu, tout ce qui est plus récent est nouveau.
        "newest_code": newest[0] if newest else None,
        "scanned": db.execute("SELECT COUNT(*) FROM islands WHERE last_scanned IS NOT NULL").fetchone()[0],
        "catalog": db.execute("SELECT COUNT(*) FROM islands").fetchone()[0],
    }
    (out_dir / "state.json").write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    return written


def restore(db: sqlite3.Connection, in_dir: Path) -> dict:
    """Recharge l'historique dans la base. Le catalogue doit déjà être synchronisé."""
    files = sorted(f for f in in_dir.glob("*.csv.gz") if not f.name.startswith("ranks-"))
    n_rows = 0
    placeholders = ",".join("?" * len(COLUMNS))
    updates = ",".join(f"{c}=COALESCE({c},excluded.{c})" for c in store.METRIC_COLS)  # la base, plus fraîche, prime
    for path in files:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if tuple(header or ()) != COLUMNS:
                log(f"historique : {path.name} ignoré (colonnes inattendues)")
                continue
            batch = [[None if v == "" else v for v in row[:2]] + [None if v == "" else float(v) for v in row[2:]] for row in reader]
        db.executemany(
            f"INSERT INTO metrics_daily({','.join(COLUMNS)}) VALUES({placeholders}) ON CONFLICT(code,day) DO UPDATE SET {updates}",
            batch,
        )
        n_rows += len(batch)
    for path in sorted(in_dir.glob("ranks-*.csv.gz")):
        day = path.name[len("ranks-") : -len(".csv.gz")]
        with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            if tuple(next(reader, None) or ()) != RANK_COLUMNS:
                continue
            db.executemany(
                "INSERT OR IGNORE INTO genre_ranks(slug,day,code,rank) VALUES(?,?,?,?)",
                [(slug, day, code, int(rank)) for slug, code, rank in reader],
            )
    marked = 0
    state_path = in_dir / "state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        pos = db.execute("SELECT catalog_pos FROM islands WHERE code=?", (state.get("newest_code"),)).fetchone()
        if pos and pos[0] is not None and state.get("exported_on"):
            # Les îles déjà connues à l'export sont marquées « relevées ce jour-là » :
            # seules les îles publiées depuis, et les îles vivantes, seront re-relevées.
            cur = db.execute(
                "UPDATE islands SET last_scanned=? WHERE catalog_pos >= ? AND last_scanned IS NULL",
                (state["exported_on"], pos[0]),
            )
            marked = cur.rowcount
    db.commit()
    log(f"historique restauré : {len(files)} jours, {n_rows} lignes, {marked} îles déjà connues")
    return {"files": len(files), "rows": n_rows, "known": marked}
