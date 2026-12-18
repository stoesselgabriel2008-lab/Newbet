"""Analyse du marché des îles Fortnite : qui gagne, ce qui monte, quels genres sont ouverts.

Toutes les grandeurs « par jour » sont des moyennes sur les jours complets de la
fenêtre (le jour en cours, partiel, est toujours ignoré).

Le proxy de revenu est le temps de jeu (minutes jouées) : les paiements
d'engagement d'Epic reposent d'abord sur le temps de jeu actif des joueurs
payeurs, plus l'acquisition de joueurs nouveaux ou revenants.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import statistics
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

CODE_RE = re.compile(r"^\d{4}-\d{4}-\d{4}$")
TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\U0001F1E6-\U0001F1FF]")

# Mots sans valeur « mécanique » dans un titre d'île.
STOPWORDS = frozenset(
    """
    a an and the of in on to for by with at from or is it my your our no not all any vs
    new update updated v1 v2 v3 v4 v5 beta alpha version edition remake remastered official
    map maps island mode game games fortnite fn creative uefn play player players
    de la le les el los en du des un une et y da do
    best good better ultimate super mega ultra pro max plus real only just
    free now out here this that ft
    """.split()
)


def tokenize(title: str) -> list[str]:
    """Titre -> mots en minuscules (les polices fantaisie Unicode sont ramenées en ASCII)."""
    flat = unicodedata.normalize("NFKD", title or "").lower().replace("\u2019", "'")
    return TOKEN_RE.findall(flat)


# Tags trop vagues pour décrire un genre à eux seuls.
GENERIC_TAGS = frozenset({"just for fun", "casual", "pvp", "practice", "competitive", "action", "solo", "team", "difficulty: easy"})

MIN_GROUP = 10  # îles actives minimum pour qu'un genre soit noté (il faut une 10e île)


def tag_pairs_of(tags: list[str]) -> list[str]:
    """Combinaisons de deux tags d'une île, sous forme « a + b » (ordre alphabétique)."""
    uniq = sorted(set(tags))
    return [f"{a} + {b}" for k, a in enumerate(uniq) for b in uniq[k + 1 :]]


def terms_of(title: str) -> set[str]:
    """Mots et paires de mots significatifs d'un titre."""
    toks = tokenize(title)
    keep = [t for t in toks if t not in STOPWORDS and len(t) > 1 and not t.isdigit()]
    out = set(keep)
    for a, b in zip(toks, toks[1:]):
        if a in STOPWORDS and a != "vs" or b in STOPWORDS and b != "vs":
            continue
        if len(a) > 1 and len(b) > 1 and not (a.isdigit() and b.isdigit()):
            out.add(f"{a} {b}")
    for a, b, c in zip(toks, toks[1:], toks[2:]):  # « red vs blue », « 1 vs 1 »
        if b == "vs" and a not in STOPWORDS and c not in STOPWORDS:
            out.add(f"{a} vs {c}")
    return out


@dataclass
class Island:
    code: str
    title: str
    creator: str
    created_in: str
    category: str
    tags: list[str]
    catalog_pos: int
    genre: str = ""  # genre officiel (slug)
    genre_rank: int | None = None  # rang dans le genre au dernier classement
    rank_then: int | None = None  # rang dans le genre au début de la fenêtre (None = hors du haut du classement)
    series: dict[str, dict] = field(default_factory=dict)  # jour -> métriques
    first_day: str | None = None  # 1er jour avec des données (toutes dates confondues)
    # agrégats sur la fenêtre
    active_days: int = 0
    players: float = 0.0  # joueurs uniques / jour
    minutes: float = 0.0  # minutes jouées / jour
    minutes_total: float = 0.0
    plays: float = 0.0
    peak_ccu: float = 0.0
    avg_minutes: float = 0.0  # minutes par joueur
    d1: float | None = None
    d7: float | None = None
    fav_rate: float = 0.0  # favoris pour 1000 joueurs
    reco_rate: float = 0.0  # recommandations pour 1000 joueurs
    growth: float | None = None  # évolution de la part de marché, fin de fenêtre vs début
    is_new: bool = False  # lancée pendant la fenêtre
    last_players: float = 0.0  # joueurs le dernier jour complet
    last_minutes: float = 0.0
    rank: int = 0

    @property
    def is_epic(self) -> bool:
        return self.creator == "epic" or not CODE_RE.match(self.code)

    def brief(self) -> dict:
        return {
            "code": self.code,
            "titre": self.title,
            "createur": self.creator,
            "tags": self.tags,
            "genre": self.genre,
            "rang_dans_le_genre": self.genre_rank,
            "rang": self.rank,
            "joueurs_jour": round(self.players),
            "minutes_jour": round(self.minutes),
            "minutes_par_joueur": round(self.avg_minutes, 1),
            "pic_ccu": round(self.peak_ccu),
            "retention_j1": self.d1,
            "retention_j7": self.d7,
            "favoris_pour_1000": round(self.fav_rate, 1),
            "croissance_part_marche": None if self.growth is None else round(self.growth, 2),
            "lancee_cette_semaine": self.is_new,
        }


@dataclass
class GroupStat:
    """Statistiques d'un groupe d'îles (un tag ou un mot-clé de titre)."""

    name: str
    kind: str = "tag"  # genre | tag | pair | mot
    key: str = ""  # identifiant technique (slug du genre, sinon = name)
    supply: int = 0  # îles du catalogue entier portant ce tag / mot
    recent_supply: int = 0  # dont publiées récemment
    pub_lift: float = 0.0  # sur-représentation dans les publications récentes
    n_active: int = 0
    minutes: float = 0.0
    players: float = 0.0
    share: float = 0.0
    top1_share: float = 0.0
    top5_share: float = 0.0
    depth10: float = 0.0  # minutes/jour de la 10e île du groupe
    depth100: float = 0.0  # minutes/jour de la 100e île du groupe
    median_minutes: float = 0.0
    d1: float | None = None
    d7: float | None = None
    avg_minutes: float = 0.0
    growth: float | None = None
    n_new: int = 0
    new_share: float = 0.0  # part des minutes captée par les îles lancées dans la fenêtre
    top: list[Island] = field(default_factory=list)
    score: float = 0.0
    parts: dict[str, float] = field(default_factory=dict)


def belongs(isl: Island, group: GroupStat) -> bool:
    """L'île fait-elle partie de ce groupe (genre officiel, tag, paire de tags ou mot de titre) ?"""
    if group.kind == "genre":
        return isl.genre == group.key
    if group.kind == "mot":
        return group.name in terms_of(isl.title)
    return set(group.name.split(" + ")) <= set(isl.tags)


@dataclass
class Market:
    window: list[str]
    scanned: int
    catalog_size: int
    islands: list[Island]  # îles actives de créateurs, triées par minutes/jour
    epic: list[Island]
    total_minutes: float
    total_players: float
    genres: list[GroupStat]  # genres officiels d'Epic
    genre_names: dict[str, str]
    tags: list[GroupStat]
    tag_pairs: list[GroupStat]
    keywords: list[GroupStat]
    recent_n: int
    title_style: dict
    benchmarks: dict
    min_players: int = 200
    cohort: dict = field(default_factory=dict)  # taux de réussite des îles publiées pendant la fenêtre
    scan_note: str = ""  # avertissement si le relevé du jour est incomplet

    @property
    def climbers(self) -> list[Island]:
        """Îles installées qui ont le plus grimpé dans le classement officiel de leur genre."""
        pool = [
            i for i in self.islands
            if not i.is_new and i.players >= 1000 and i.genre_rank and i.genre_rank <= 150
            and (i.rank_then or 1001) >= 2 * i.genre_rank + 20
        ]
        return sorted(pool, key=lambda i: -((i.rank_then or 1001) / i.genre_rank))

    @property
    def newcomers(self) -> list[Island]:
        return sorted((i for i in self.islands if i.is_new), key=lambda i: -i.last_minutes)

    @property
    def risers(self) -> list[Island]:
        pool = [i for i in self.islands if i.growth is not None and not i.is_new and i.active_days >= 5]
        return sorted(pool, key=lambda i: -(i.growth or 0))


def _mean(vals) -> float | None:
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _round(v: float | None, digits: int = 3) -> float | None:
    return None if v is None else round(v, digits)


def _pct_rank(values: list[float]) -> dict[int, float]:
    """Indice -> rang percentile (0..1)."""
    order = sorted(range(len(values)), key=lambda k: values[k])
    n = max(len(values) - 1, 1)
    return {idx: pos / n for pos, idx in enumerate(order)}


def _complete_days(db: sqlite3.Connection, days: int) -> list[str]:
    rows = db.execute(
        """
        SELECT DISTINCT m.day FROM metrics_daily m JOIN islands i USING(code)
        WHERE m.day < i.last_scanned ORDER BY m.day DESC LIMIT ?
        """,
        (days,),
    ).fetchall()
    return sorted(r[0] for r in rows)


def load_islands(db: sqlite3.Connection, window: list[str]) -> dict[str, Island]:
    islands: dict[str, Island] = {}
    if not window:
        return islands
    rows = db.execute(
        """
        SELECT i.code, i.title, i.creator, i.created_in, i.category, i.tags, i.catalog_pos, i.genre, i.genre_rank, m.*
        FROM metrics_daily m JOIN islands i USING(code)
        WHERE m.day BETWEEN ? AND ? AND m.day < i.last_scanned
        """,
        (window[0], window[-1]),
    )
    for r in rows:
        isl = islands.get(r["code"])
        if isl is None:
            isl = islands[r["code"]] = Island(
                code=r["code"],
                title=r["title"] or "",
                creator=r["creator"] or "",
                created_in=r["created_in"] or "",
                category=r["category"] or "",
                tags=json.loads(r["tags"] or "[]"),
                catalog_pos=r["catalog_pos"] if r["catalog_pos"] is not None else 10**9,
                genre=r["genre"] or "",
                genre_rank=r["genre_rank"],
            )
        isl.series[r["day"]] = dict(r)
    for r in db.execute("SELECT code, MIN(day) FROM metrics_daily GROUP BY code"):
        if r[0] in islands:
            islands[r[0]].first_day = r[1]
    # Rang dans le genre au début de la fenêtre (classements historisés).
    oldest = db.execute("SELECT MIN(day) FROM genre_ranks WHERE day >= ?", (window[0],)).fetchone()[0]
    newest = db.execute("SELECT MAX(day) FROM genre_ranks").fetchone()[0]
    if oldest and newest and oldest < newest:
        for r in db.execute("SELECT code, slug, rank FROM genre_ranks WHERE day = ?", (oldest,)):
            isl = islands.get(r["code"])
            if isl and isl.genre == r["slug"]:
                isl.rank_then = r["rank"]
    return islands


def _aggregate(isl: Island, window: list[str], market_minutes: dict[str, float], new_pos_limit: int) -> None:
    days = [isl.series[d] for d in window if d in isl.series and isl.series[d].get("unique_players")]
    isl.active_days = len(days)
    if not days:
        return
    players = sum(d["unique_players"] or 0 for d in days)
    minutes = sum(d["minutes_played"] or 0 for d in days)
    isl.players = players / len(days)
    isl.minutes = minutes / len(days)
    isl.minutes_total = minutes
    isl.plays = sum(d["plays"] or 0 for d in days) / len(days)
    isl.peak_ccu = max(d["peak_ccu"] or 0 for d in days)
    isl.avg_minutes = minutes / players if players else 0.0
    isl.d1 = _mean(d["d1"] for d in days)
    isl.d7 = _mean(d["d7"] for d in days)
    isl.fav_rate = 1000 * sum(d["favorites"] or 0 for d in days) / players if players else 0.0
    isl.reco_rate = 1000 * sum(d["recommendations"] or 0 for d in days) / players if players else 0.0
    last = isl.series.get(window[-1]) or {}
    isl.last_players = last.get("unique_players") or 0
    isl.last_minutes = last.get("minutes_played") or 0
    # Lancée pendant la fenêtre : aucune donnée au début de la fenêtre ET placée
    # parmi les publications récentes du catalogue (sinon c'est une vieille île qui se réveille).
    isl.is_new = bool(
        len(window) >= 3
        and isl.first_day
        and isl.first_day > window[0]
        and isl.catalog_pos < new_pos_limit
    )
    # Croissance = part de marché en fin de fenêtre / en début de fenêtre.
    # Raisonner en part de marché gomme l'effet week-end, commun à toutes les îles.
    half = len(window) // 2
    if half >= 2:
        def share(ds):
            got = [(isl.series[d]["minutes_played"] or 0) / market_minutes[d] for d in ds if d in isl.series and market_minutes.get(d)]
            return sum(got) / len(ds) if len(got) == len(ds) else None  # il faut tous les jours de la demi-fenêtre

        early, late = share(window[:half]), share(window[-half:])
        if early and late is not None:
            isl.growth = late / early


def _group_stats(
    name: str,
    members: list[Island],
    total_minutes: float,
    window: list[str],
    market_minutes: dict[str, float],
) -> GroupStat:
    members = sorted(members, key=lambda i: -i.minutes)
    g = GroupStat(name=name, n_active=len(members), top=members[:8])
    g.minutes = sum(i.minutes for i in members)
    g.players = sum(i.players for i in members)
    g.share = g.minutes / total_minutes if total_minutes else 0.0
    if g.minutes:
        g.top1_share = members[0].minutes / g.minutes
        g.top5_share = sum(i.minutes for i in members[:5]) / g.minutes
        g.avg_minutes = g.minutes / g.players if g.players else 0.0
    g.depth10 = members[9].minutes if len(members) >= 10 else 0.0
    g.depth100 = members[99].minutes if len(members) >= 100 else 0.0
    g.median_minutes = statistics.median(i.minutes for i in members) if members else 0.0

    def weighted(attr):
        pairs = [(getattr(i, attr), i.players) for i in members if getattr(i, attr) is not None]
        w = sum(p for _, p in pairs)
        return sum(v * p for v, p in pairs) / w if w else None

    g.d1, g.d7 = weighted("d1"), weighted("d7")
    new = [i for i in members if i.is_new]
    g.n_new = len(new)
    last_total = sum(i.last_minutes for i in members)
    g.new_share = sum(i.last_minutes for i in new) / last_total if last_total else 0.0
    half = len(window) // 2
    if half >= 2:
        def share(ds):
            vals = []
            for d in ds:
                if market_minutes.get(d):
                    vals.append(sum((i.series.get(d) or {}).get("minutes_played") or 0 for i in members) / market_minutes[d])
            return sum(vals) / len(vals) if vals else None

        early, late = share(window[:half]), share(window[-half:])
        if early and late is not None:
            g.growth = late / early
    return g


def _score_groups(groups: list[GroupStat]) -> None:
    """Score d'opportunité 0-100 pour quelqu'un qui LANCE une nouvelle île dans ce groupe.

    profondeur (30) : ce que gagne la 10e île du groupe -> « même sans être n°1, ça paie »
    ouverture  (20) : le n°1 n'écrase pas tout (1 - part du n°1)
    nouveaux   (20) : les îles lancées cette semaine captent déjà une part du temps de jeu
    croissance (15) : le groupe gagne des parts de marché
    rétention  (15) : les joueurs reviennent (J1, J7)
    """
    if not groups:
        return
    depth = _pct_rank([math.log10(g.depth10 + 1) for g in groups])
    newc = _pct_rank([g.new_share for g in groups])
    grow = _pct_rank([g.growth if g.growth is not None else 1.0 for g in groups])
    ret = _pct_rank([(g.d1 or 0) + (g.d7 or 0) for g in groups])
    for k, g in enumerate(groups):
        g.parts = {
            "profondeur": depth[k],
            "ouverture": 1 - g.top1_share,
            "nouveaux": newc[k],
            "croissance": grow[k],
            "retention": ret[k],
        }
        g.score = 100 * (
            0.30 * g.parts["profondeur"]
            + 0.20 * g.parts["ouverture"]
            + 0.20 * g.parts["nouveaux"]
            + 0.15 * g.parts["croissance"]
            + 0.15 * g.parts["retention"]
        )


def _title_style(top: list[Island], rest: list[Island]) -> dict:
    def stats(group: list[Island]) -> dict:
        titles = [i.title for i in group if i.title]
        if not titles:
            return {}
        letters = lambda t: [c for c in t if c.isalpha()]
        return {
            "n": len(titles),
            "longueur_mediane": statistics.median(len(t) for t in titles),
            "avec_emoji": sum(bool(EMOJI_RE.search(t)) for t in titles) / len(titles),
            "tout_en_majuscules": sum(
                bool(letters(t)) and sum(c.isupper() for c in letters(t)) / len(letters(t)) > 0.8 for t in titles
            ) / len(titles),
            "avec_chiffre": sum(any(c.isdigit() for c in t) for t in titles) / len(titles),
            "mots_medians": statistics.median(len(tokenize(t)) for t in titles),
        }

    return {"top": stats(top), "reste": stats(rest)}


def build_market(
    db: sqlite3.Connection,
    days: int = 7,
    min_players: int = 200,
    recent_n: int | None = None,
) -> Market:
    window = _complete_days(db, days)
    catalog_size = db.execute("SELECT COUNT(*) FROM islands").fetchone()[0]
    scanned = db.execute("SELECT COUNT(*) FROM islands WHERE last_scanned IS NOT NULL").fetchone()[0]
    loaded = load_islands(db, window)

    market_minutes: dict[str, float] = defaultdict(float)
    for isl in loaded.values():
        if isl.is_epic:
            continue
        for d, row in isl.series.items():
            market_minutes[d] += row.get("minutes_played") or 0

    # « Récent » = les N dernières publications du catalogue. Par défaut : autant
    # d'îles qu'il s'en publie pendant la fenêtre, estimé sur les îles apparues hier.
    if recent_n is None:
        recent_n = estimate_recent_n(db, window)
    for isl in loaded.values():
        _aggregate(isl, window, market_minutes, recent_n)

    everyone = [i for i in loaded.values() if i.active_days and i.players >= min_players]
    epic = sorted((i for i in everyone if i.is_epic), key=lambda i: -i.minutes)
    islands = sorted((i for i in everyone if not i.is_epic), key=lambda i: -i.minutes)
    for rank, isl in enumerate(islands, 1):
        isl.rank = rank
    total_minutes = sum(i.minutes for i in islands)
    total_players = sum(i.players for i in islands)

    # --- offre : tout le catalogue, y compris les îles mortes ---
    tag_supply: dict[str, int] = defaultdict(int)
    tag_recent: dict[str, int] = defaultdict(int)
    pair_supply: dict[str, int] = defaultdict(int)
    pair_recent: dict[str, int] = defaultdict(int)
    term_supply: dict[str, int] = defaultdict(int)
    term_recent: dict[str, int] = defaultdict(int)
    n_recent_seen = 0
    genre_recent: dict[str, int] = defaultdict(int)
    cohort_rows: list[tuple[list[str], float, str, str]] = []  # (tags, meilleur jour en joueurs, créateur, genre) des publications récentes
    portfolio: dict[str, int] = defaultdict(int)  # créateur -> nombre d'îles au catalogue
    for r in db.execute("SELECT code, title, tags, catalog_pos, creator, last_scanned, genre FROM islands"):
        if r["creator"] == "epic" or not CODE_RE.match(r["code"]):
            continue
        portfolio[r["creator"]] += 1
        recent = r["catalog_pos"] is not None and r["catalog_pos"] < recent_n
        n_recent_seen += recent
        if recent and r["genre"]:
            genre_recent[r["genre"]] += 1
        island_tags = json.loads(r["tags"] or "[]")
        if recent and r["last_scanned"]:
            isl = loaded.get(r["code"])
            best = max((row.get("unique_players") or 0 for row in isl.series.values()), default=0) if isl else 0
            cohort_rows.append((island_tags, best, r["creator"], r["genre"] or ""))
        for tag in island_tags:
            tag_supply[tag] += 1
            tag_recent[tag] += recent
        for pair in tag_pairs_of(island_tags):
            pair_supply[pair] += 1
            pair_recent[pair] += recent
        for term in terms_of(r["title"] or ""):
            term_supply[term] += 1
            term_recent[term] += recent

    def lift(recent_count: int, supply: int) -> float:
        if not supply or not n_recent_seen:
            return 0.0
        return (recent_count / n_recent_seen) / (supply / catalog_size)

    # --- genres officiels (les 13 classements d'Epic) ---
    genre_names: dict[str, str] = {}
    genre_totals: dict[str, int] = {}
    for r in db.execute("SELECT slug, name, total FROM genres"):
        genre_names[r["slug"]] = r["name"] or r["slug"]
        genre_totals[r["slug"]] = r["total"] or 0
    by_genre: dict[str, list[Island]] = defaultdict(list)
    for isl in islands:
        if isl.genre:
            by_genre[isl.genre].append(isl)
    genres = []
    for slug, members in by_genre.items():
        g = _group_stats(genre_names.get(slug, slug), members, total_minutes, window, market_minutes)
        g.kind, g.key = "genre", slug
        g.supply, g.recent_supply = genre_totals.get(slug, len(members)), genre_recent[slug]
        g.pub_lift = lift(g.recent_supply, g.supply)
        genres.append(g)
    _score_groups(genres)
    genres.sort(key=lambda g: -g.score)

    # --- tags choisis par les créateurs ---
    by_tag: dict[str, list[Island]] = defaultdict(list)
    for isl in islands:
        for tag in isl.tags:
            by_tag[tag].append(isl)
    tags = []
    for tag, members in by_tag.items():
        if len(members) < MIN_GROUP:
            continue
        g = _group_stats(tag, members, total_minutes, window, market_minutes)
        g.supply, g.recent_supply = tag_supply[tag], tag_recent[tag]
        g.pub_lift = lift(g.recent_supply, g.supply)
        tags.append(g)
    _score_groups(tags)
    tags.sort(key=lambda g: -g.score)

    # --- combinaisons de deux tags : des genres plus précis qu'un tag seul ---
    by_pair: dict[str, list[Island]] = defaultdict(list)
    for isl in islands:
        for pair in tag_pairs_of(isl.tags):
            by_pair[pair].append(isl)
    tag_pairs = []
    for pair, members in by_pair.items():
        if len(members) < MIN_GROUP:
            continue
        g = _group_stats(pair, members, total_minutes, window, market_minutes)
        g.kind = "pair"
        g.supply, g.recent_supply = pair_supply[pair], pair_recent[pair]
        g.pub_lift = lift(g.recent_supply, g.supply)
        tag_pairs.append(g)
    _score_groups(tag_pairs)
    tag_pairs.sort(key=lambda g: -g.score)

    # --- mots-clés de titres (mécaniques, thèmes, modes) ---
    by_term: dict[str, list[Island]] = defaultdict(list)
    for isl in islands:
        for term in terms_of(isl.title):
            by_term[term].append(isl)
    keywords = []
    for term, members in by_term.items():
        if len(members) < 4:
            continue
        g = _group_stats(term, members, total_minutes, window, market_minutes)
        g.kind = "mot"
        g.supply, g.recent_supply = term_supply[term], term_recent[term]
        g.pub_lift = lift(g.recent_supply, g.supply)
        keywords.append(g)
    keywords = _dedupe_terms(keywords)
    _score_groups(keywords)
    keywords.sort(key=lambda g: -g.minutes)

    top = islands[:100]
    benchmarks = _benchmarks(islands)
    return Market(
        window=window,
        scanned=scanned,
        catalog_size=catalog_size,
        islands=islands,
        epic=epic,
        total_minutes=total_minutes,
        total_players=total_players,
        genres=genres,
        genre_names=genre_names,
        tags=tags,
        tag_pairs=tag_pairs,
        keywords=keywords,
        recent_n=recent_n,
        title_style=_title_style(top, islands[100:]),
        benchmarks=benchmarks,
        min_players=min_players,
        cohort=_cohort(cohort_rows, portfolio, genre_names),
        scan_note=_scan_note(db),
    )


COHORT_LEVELS = (100, 1000, 10000)  # joueurs uniques sur le meilleur jour


# Tranches d'expérience : nombre d'îles du créateur au catalogue (celle qu'il vient de publier comprise).
EXPERIENCE = (("1re île", 1, 1), ("2 à 4 îles", 2, 4), ("5 à 19 îles", 5, 19), ("20 îles et plus", 20, 10**9))


def _scan_note(db: sqlite3.Connection) -> str:
    """Signale un relevé du jour interrompu avant la fin."""
    state = (db.execute("SELECT value FROM meta WHERE key='scan_state'").fetchone() or [""])[0]
    parts = state.split("|")
    if len(parts) == 3 and parts[2].isdigit() and int(parts[2]) > 0:
        return f"Relevé du {parts[0]} incomplet : {parts[2]} îles restaient à relever (relancez `python -m fnbot scan`)."
    return ""


def _cohort(rows: list[tuple[list[str], float, str, str]], portfolio: dict[str, int], genre_names: dict[str, str]) -> dict:
    """Que deviennent les îles publiées pendant la fenêtre ? Taux de réussite global, par tag et selon l'expérience du créateur."""

    def summary(bests: list[float]) -> dict:
        n = len(bests)
        return {"publiees": n} | {f"atteint_{lvl}": round(sum(b >= lvl for b in bests) / n, 4) if n else 0.0 for lvl in COHORT_LEVELS}

    by_tag: dict[str, list[float]] = defaultdict(list)
    by_genre: dict[str, list[float]] = defaultdict(list)
    for tags, best, _, genre in rows:
        for tag in tags:
            by_tag[tag].append(best)
        if genre:
            by_genre[genre].append(best)
    tags = [{"tag": tag} | summary(bests) for tag, bests in by_tag.items() if len(bests) >= 30]
    tags.sort(key=lambda t: (-t["atteint_1000"], -t["publiees"]))
    experience = [
        {"createur": label} | summary([best for _, best, creator, _ in rows if lo <= portfolio.get(creator, 1) <= hi])
        for label, lo, hi in EXPERIENCE
    ]
    genres = [{"genre": genre_names.get(slug, slug)} | summary(bests) for slug, bests in by_genre.items() if len(bests) >= 20]
    genres.sort(key=lambda t: (-t["atteint_1000"], -t["publiees"]))
    return {"global": summary([b for _, b, _, _ in rows]), "par_genre": genres, "par_tag": tags, "par_experience": experience}


def estimate_recent_n(db: sqlite3.Connection, window: list[str]) -> int:
    """Nombre d'îles publiées pendant la fenêtre, estimé d'après le catalogue.

    Le catalogue est trié de la plus récente à la plus ancienne. Les îles dont le
    tout premier jour de données est le dernier jour complet sont, pour celles en
    tête de catalogue, les publications de ce jour-là : leur rang médian donne le
    rythme de publication quotidien.
    """
    if not window:
        return 10000
    rows = db.execute(
        """
        SELECT i.catalog_pos FROM islands i
        JOIN (SELECT code, MIN(day) AS first FROM metrics_daily GROUP BY code) f USING(code)
        WHERE f.first = ? AND i.catalog_pos IS NOT NULL ORDER BY i.catalog_pos
        """,
        (window[-1],),
    ).fetchall()
    pos = [r[0] for r in rows]
    if len(pos) < 20:
        return 10000
    # On ne garde que le paquet dense en tête de catalogue (les vieilles îles qui
    # se réveillent sont éparpillées bien plus loin).
    dense = [p for p in pos if p <= 4 * statistics.median(pos[: max(20, len(pos) // 4)])]
    per_day = statistics.median(dense) if dense else 1500
    # Le paquet d'« hier » est centré à ~1,5 jour de publications du sommet.
    per_day = max(300.0, per_day / 1.5)
    return int(per_day * (len(window) + 1))


def _dedupe_terms(groups: list[GroupStat]) -> list[GroupStat]:
    """Retire un mot seul quand une expression qui le contient couvre presque les mêmes îles."""
    by_name = {g.name: g for g in groups}
    drop = set()
    for g in groups:
        if " " not in g.name:
            continue
        for word in g.name.split():
            single = by_name.get(word)
            if single and g.n_active >= 0.8 * single.n_active:
                drop.add(word)
    kept = [g for g in groups if g.name not in drop]
    # Deux expressions jumelles (mêmes îles) : on garde la plus longue.
    seen: dict[tuple, GroupStat] = {}
    for g in sorted(kept, key=lambda g: -len(g.name)):
        key = (g.n_active, round(g.minutes))
        if key not in seen:
            seen[key] = g
    return list(seen.values())


def _benchmarks(islands: list[Island]) -> dict:
    """Seuils à atteindre et niveaux de rétention observés par tranche de classement."""

    def tier(group: list[Island]) -> dict:
        if not group:
            return {}
        med = lambda vals: statistics.median(v for v in vals if v is not None) if any(v is not None for v in vals) else None
        return {
            "n": len(group),
            "seuil_minutes_jour": round(group[-1].minutes),
            "seuil_joueurs_jour": round(min(i.players for i in group)),
            "mediane_joueurs_jour": round(med([i.players for i in group])),
            "mediane_pic_ccu": round(med([i.peak_ccu for i in group])),
            "mediane_minutes_par_joueur": round(med([i.avg_minutes for i in group]), 1),
            "mediane_j1": _round(med([i.d1 for i in group])),
            "mediane_j7": _round(med([i.d7 for i in group])),
            "mediane_favoris_pour_1000": round(med([i.fav_rate for i in group]), 1),
        }

    total = sum(i.minutes for i in islands) or 1
    return {
        "top10": tier(islands[:10]),
        "top100": tier(islands[:100]),
        "top1000": tier(islands[:1000]),
        "toutes_actives": tier(islands),
        "part_top10": sum(i.minutes for i in islands[:10]) / total,
        "part_top100": sum(i.minutes for i in islands[:100]) / total,
        "part_top1000": sum(i.minutes for i in islands[:1000]) / total,
    }


def describe_island(db: sqlite3.Connection, code: str) -> str:
    row = db.execute("SELECT * FROM islands WHERE code=?", (code,)).fetchone()
    if not row:
        return f"Île {code} inconnue (pas dans le catalogue synchronisé)."
    lines = [
        f"{row['title']}  [{row['code']}]",
        f"créateur : {row['creator']} · tags : {', '.join(json.loads(row['tags'] or '[]'))} · rang catalogue : {row['catalog_pos']}",
        "",
        f"{'jour':<12}{'joueurs':>10}{'minutes':>12}{'min/joueur':>11}{'pic CCU':>9}{'favoris':>9}{'J1':>6}{'J7':>6}",
    ]
    for m in db.execute("SELECT * FROM metrics_daily WHERE code=? ORDER BY day", (code,)):
        fmt = lambda v, f="{:.0f}": "-" if v is None else f.format(v)
        lines.append(
            f"{m['day']:<12}{fmt(m['unique_players']):>10}{fmt(m['minutes_played']):>12}"
            f"{fmt(m['avg_minutes'], '{:.1f}'):>11}{fmt(m['peak_ccu']):>9}{fmt(m['favorites']):>9}"
            f"{fmt(m['d1'], '{:.2f}'):>6}{fmt(m['d7'], '{:.2f}'):>6}"
        )
    return "\n".join(lines)


def check_ideas(db: sqlite3.Connection, words: list[str], min_players: int = 200, recent_n: int | None = None) -> str:
    """Pour chaque mot : combien d'îles l'utilisent déjà, combien viennent d'être publiées, et qui en vit.

    Sert à tester une idée de thème ou de titre avant de construire : un mot absent
    du catalogue est un terrain vierge (ou sans demande) ; un mot très publié
    récemment avec un leader écrasant est une ruée déjà jouée.
    """
    window = _complete_days(db, 7)
    recent_n = recent_n or estimate_recent_n(db, window)
    wanted = [" ".join(tokenize(w)) for w in words]
    wanted = [w for w in wanted if w]
    supply = dict.fromkeys(wanted, 0)
    recent = dict.fromkeys(wanted, 0)
    holders: dict[str, list[tuple[str, str]]] = {w: [] for w in wanted}
    catalog = n_recent = 0
    for r in db.execute("SELECT code, title, catalog_pos FROM islands"):
        catalog += 1
        is_recent = r["catalog_pos"] is not None and r["catalog_pos"] < recent_n
        n_recent += is_recent
        toks = tokenize(r["title"] or "")
        padded = f" {' '.join(toks)} "
        for w in wanted:
            if f" {w} " in padded:
                supply[w] += 1
                recent[w] += is_recent
                holders[w].append((r["code"], r["title"]))
    stats: dict[str, tuple[float, float]] = {}
    if window:
        for r in db.execute(
            """
            SELECT m.code, AVG(m.unique_players) p, AVG(m.minutes_played) mn FROM metrics_daily m JOIN islands i USING(code)
            WHERE m.day BETWEEN ? AND ? AND m.day < i.last_scanned GROUP BY m.code
            """,
            (window[0], window[-1]),
        ):
            stats[r["code"]] = (r["p"] or 0, r["mn"] or 0)
    lines = [
        f"Catalogue : {catalog} îles · « récent » = les {recent_n} dernières publications · actif = ≥ {min_players} joueurs/jour",
        "",
        f"{'mot':<18}{'offre':>7}{'récent':>8}{'ruée':>7}{'actives':>9}{'minutes/j':>11}   leaders (joueurs/jour)",
    ]
    for w in wanted:
        active = sorted(((stats[c][0], stats[c][1], t) for c, t in holders[w] if stats.get(c, (0, 0))[0] >= min_players), reverse=True)
        rush = (recent[w] / n_recent) / (supply[w] / catalog) if supply[w] and n_recent else 0.0
        leaders = " | ".join(f"{p / 1000:.1f}k {t[:28]}" for p, _, t in active[:3]) or "—"
        lines.append(
            f"{w:<18}{supply[w]:>7}{recent[w]:>8}{'×' + format(rush, '.1f'):>7}{len(active):>9}{sum(m for _, m, _ in active):>11.0f}   {leaders}"
        )
    return "\n".join(lines)
