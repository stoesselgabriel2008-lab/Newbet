"""Ligne de commande : python -m fnbot <commande>."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import collect, store
from .api import EpicClient

ROOT = Path(__file__).resolve().parent.parent


def cmd_sync(args) -> int:
    db = store.connect(args.db)
    collect.sync_catalog(db, EpicClient(rate=args.rate))
    return 0


def cmd_scan(args) -> int:
    db = store.connect(args.db)
    client = EpicClient(rate=args.rate)
    today = store.today_utc()
    if store.get_meta(db, "catalog_synced") != today or args.sync:
        collect.sync_catalog(db, client)
    if args.mode == "top" and (store.get_meta(db, "rankings_synced") != today or args.sync):
        collect.sync_rankings(db, client)
    codes = collect.select_codes(db, args.mode, args.recent)
    if args.limit:
        codes = codes[: args.limit]
    collect.log(f"{len(codes)} îles à relever (mode {args.mode})")
    stats = collect.scan_metrics(db, client, codes, max_seconds=args.max_minutes * 60 if args.max_minutes else None)
    store.set_meta(db, "scan_state", f"{today}|{args.mode}|{stats['remaining'] + stats['failed']}")
    db.commit()
    collect.log(f"terminé : {stats}")
    return 0


def cmd_report(args) -> int:
    from . import analyze, report

    db = store.connect(args.db)
    market = analyze.build_market(db, days=args.days, min_players=args.min_players)
    if not market.islands:
        print("Aucune donnée : lancez d'abord `python -m fnbot scan`.", file=sys.stderr)
        return 1
    paths = report.write_report(market, Path(args.out), top=args.top)
    for p in paths:
        print(p)
    return 0


def cmd_brief(args) -> int:
    from . import analyze, design

    db = store.connect(args.db)
    market = analyze.build_market(db, days=args.days, min_players=args.min_players)
    if not market.islands:
        print("Aucune donnée : lancez d'abord `python -m fnbot scan`.", file=sys.stderr)
        return 1
    return design.run(market, Path(args.out), genre=args.genre, count=args.count, prompt_only=args.prompt_only, model=args.model)


def cmd_island(args) -> int:
    from . import analyze

    db = store.connect(args.db)
    print(analyze.describe_island(db, args.code))
    return 0


def cmd_idea(args) -> int:
    from . import analyze

    db = store.connect(args.db)
    print(analyze.check_ideas(db, args.words, min_players=args.min_players))
    return 0


def cmd_export(args) -> int:
    from . import history

    db = store.connect(args.db)
    for p in history.export(db, Path(args.history), min_players=args.export_min_players):
        print(p)
    return 0


def cmd_restore(args) -> int:
    from . import history

    db = store.connect(args.db)
    if not store.get_meta(db, "catalog_synced"):
        collect.sync_catalog(db, EpicClient(rate=args.rate))
    history.restore(db, Path(args.history))
    return 0


def cmd_run(args) -> int:
    """Routine quotidienne : (restauration) + catalogue + classements + relevé ciblé + rapport + sauvegarde."""
    from . import history

    db = store.connect(args.db)
    hist = Path(args.history)
    empty = not db.execute("SELECT 1 FROM metrics_daily LIMIT 1").fetchone()
    db.close()
    args.sync, args.mode, args.limit = False, "top", None
    if empty and any(hist.glob("*.csv.gz")):
        cmd_restore(args)  # base vide (machine neuve) : on repart de l'historique versionné
    cmd_scan(args)
    code = cmd_report(args)
    cmd_export(args)
    return code


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fnbot", description=__doc__)
    p.add_argument("--db", default=None, help="chemin de la base SQLite (défaut : data/fnbot.sqlite)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common_scan(sp):
        sp.add_argument("--rate", type=float, default=20.0, help="requêtes par seconde (défaut 20)")
        sp.add_argument("--recent", type=int, default=collect.RECENT_DEFAULT, help="dernières publications toujours relevées")
        sp.add_argument("--max-minutes", type=float, default=None, help="arrêt propre après N minutes")

    def common_history(sp):
        sp.add_argument("--history", default=str(ROOT / "history"), help="dossier de sauvegarde versionnable")
        sp.add_argument("--export-min-players", type=int, default=20, help="îles sauvegardées : ≥ N joueurs sur un jour")

    def common_report(sp):
        sp.add_argument("--days", type=int, default=7, help="fenêtre d'analyse en jours")
        sp.add_argument("--min-players", type=int, default=200, help="joueurs/jour minimum pour compter comme île active")
        sp.add_argument("--out", default=str(ROOT / "reports"))

    sp = sub.add_parser("sync", help="synchronise le catalogue des îles")
    sp.add_argument("--rate", type=float, default=20.0)
    sp.set_defaults(fn=cmd_sync)

    sp = sub.add_parser("scan", help="relève les métriques")
    common_scan(sp)
    sp.add_argument("--mode", choices=["top", "full"], default="top",
                    help="top : haut des classements + nouveautés (≈30 min) ; full : tout le catalogue (plusieurs heures)")
    sp.add_argument("--sync", action="store_true", help="resynchronise catalogue et classements même s'ils sont du jour")
    sp.add_argument("--limit", type=int, default=None)
    sp.set_defaults(fn=cmd_scan)

    sp = sub.add_parser("report", help="génère le rapport de tendances")
    common_report(sp)
    sp.add_argument("--top", type=int, default=100)
    sp.set_defaults(fn=cmd_report)

    sp = sub.add_parser("brief", help="génère des dossiers de maps originales à partir des tendances")
    common_report(sp)
    sp.add_argument("--genre", default=None, help="forcer un genre/tag (sinon : meilleures opportunités)")
    sp.add_argument("--count", type=int, default=3)
    sp.add_argument("--prompt-only", action="store_true", help="écrit seulement le prompt (pas besoin de clé API)")
    sp.add_argument("--model", default=None)
    sp.set_defaults(fn=cmd_brief)

    sp = sub.add_parser("island", help="fiche détaillée d'une île")
    sp.add_argument("code")
    sp.set_defaults(fn=cmd_island)

    sp = sub.add_parser("idea", help="teste des mots de titre / thèmes : offre, ruée, leaders")
    sp.add_argument("words", nargs="+", help='mots ou expressions, ex. meteor "red vs blue" tycoon')
    sp.add_argument("--min-players", type=int, default=200)
    sp.set_defaults(fn=cmd_idea)

    sp = sub.add_parser("export", help="sauvegarde l'historique dans history/ (à versionner)")
    common_history(sp)
    sp.set_defaults(fn=cmd_export)

    sp = sub.add_parser("restore", help="reconstruit la base depuis history/ (machine neuve)")
    common_history(sp)
    sp.add_argument("--rate", type=float, default=20.0)
    sp.set_defaults(fn=cmd_restore)

    sp = sub.add_parser("run", help="routine quotidienne : sync + relevé ciblé + rapport + sauvegarde")
    common_scan(sp)
    common_report(sp)
    common_history(sp)
    sp.add_argument("--top", type=int, default=100)
    sp.set_defaults(fn=cmd_run)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)
