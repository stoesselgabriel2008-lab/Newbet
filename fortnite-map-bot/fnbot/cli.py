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
    if not store.get_meta(db, "catalog_synced") or args.sync:
        collect.sync_catalog(db, client)
    codes = collect.select_codes(db, args.mode, args.dormant_budget)
    if args.limit:
        codes = codes[: args.limit]
    collect.log(f"{len(codes)} îles à relever (mode {args.mode})")
    stats = collect.scan_metrics(db, client, codes, max_seconds=args.max_minutes * 60 if args.max_minutes else None)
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


def cmd_run(args) -> int:
    """Routine quotidienne : catalogue + îles actives + rapport."""
    args.sync, args.mode, args.limit = True, "active", None
    cmd_scan(args)
    return cmd_report(args)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fnbot", description=__doc__)
    p.add_argument("--db", default=None, help="chemin de la base SQLite (défaut : data/fnbot.sqlite)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common_scan(sp):
        sp.add_argument("--rate", type=float, default=20.0, help="requêtes par seconde (défaut 20)")
        sp.add_argument("--dormant-budget", type=int, default=30000, help="îles dormantes re-vérifiées par passage")
        sp.add_argument("--max-minutes", type=float, default=None, help="arrêt propre après N minutes")

    def common_report(sp):
        sp.add_argument("--days", type=int, default=7, help="fenêtre d'analyse en jours")
        sp.add_argument("--min-players", type=int, default=200, help="joueurs/jour minimum pour compter comme île active")
        sp.add_argument("--out", default=str(ROOT / "reports"))

    sp = sub.add_parser("sync", help="synchronise le catalogue des îles")
    sp.add_argument("--rate", type=float, default=20.0)
    sp.set_defaults(fn=cmd_sync)

    sp = sub.add_parser("scan", help="relève les métriques")
    common_scan(sp)
    sp.add_argument("--mode", choices=["full", "active"], default="active")
    sp.add_argument("--sync", action="store_true", help="resynchronise le catalogue avant")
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

    sp = sub.add_parser("run", help="routine quotidienne : sync + scan actif + rapport")
    common_scan(sp)
    common_report(sp)
    sp.add_argument("--top", type=int, default=100)
    sp.set_defaults(fn=cmd_run)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)
