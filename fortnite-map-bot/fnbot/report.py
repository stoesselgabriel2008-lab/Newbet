"""Rapport de tendances en Markdown (+ JSON pour le générateur de concepts)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .analyze import GENERIC_TAGS, GroupStat, Island, Market


def num(v: float | None) -> str:
    if v is None:
        return "–"
    v = float(v)
    if abs(v) >= 1e9:
        return f"{v / 1e9:.1f} Md".replace(".", ",")
    if abs(v) >= 1e6:
        return f"{v / 1e6:.1f} M".replace(".", ",")
    if abs(v) >= 1e4:
        return f"{v / 1e3:.0f} k"
    if abs(v) >= 1e3:
        return f"{v / 1e3:.1f} k".replace(".", ",")
    return f"{v:.0f}"


def big(n: int) -> str:
    """Entier avec séparateur de milliers à la française."""
    return f"{n:,}".replace(",", "\u202f")


def pct(v: float | None, digits: int = 0) -> str:
    return "–" if v is None else f"{100 * v:.{digits}f} %".replace(".", ",")


def growth(v: float | None) -> str:
    if v is None:
        return "–"
    return f"{'+' if v >= 1 else ''}{100 * (v - 1):.0f} %"


def cell(text: str, limit: int = 46) -> str:
    text = (text or "").replace("|", "/").replace("\n", " ").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


ISLAND_HEADERS = ["#", "Île", "Code", "Genre", "Tags", "Joueurs/j", "Minutes/j", "Min/joueur", "Pic CCU", "J1", "J7", "Part de marché"]


def island_rows(market: Market, islands: list[Island]) -> list[list[str]]:
    return [
        [
            str(i.rank),
            cell(i.title, 40),
            f"`{i.code}`",
            cell(market.genre_names.get(i.genre, "–"), 22),
            cell(", ".join(i.tags), 36),
            num(i.players),
            num(i.minutes),
            f"{i.avg_minutes:.0f}",
            num(i.peak_ccu),
            pct(i.d1),
            pct(i.d7),
            growth(i.growth),
        ]
        for i in islands
    ]


def group_rows(groups: list[GroupStat], label: str, deep: bool = False) -> tuple[list[str], list[list[str]]]:
    headers = [label, "Score", "Îles actives", "Offre totale", "Minutes/j", "Part", "N°1 pèse", "10e île (min/j)"]
    if deep:
        headers.append("100e île (min/j)")
    headers += ["Min/joueur", "J1", "J7", "Tendance", "Nouvelles (part)", "Leader"]
    rows = []
    for g in groups:
        row = [f"**{cell(g.name, 30)}**", f"{g.score:.0f}", str(g.n_active), num(g.supply), num(g.minutes), pct(g.share, 1), pct(g.top1_share),
               num(g.depth10) if g.depth10 else "–"]
        if deep:
            row.append(num(g.depth100) if g.depth100 else "–")
        row += [f"{g.avg_minutes:.0f}", pct(g.d1), pct(g.d7), growth(g.growth), f"{g.n_new} ({pct(g.new_share)})", cell(g.top[0].title, 28) if g.top else ""]
        rows.append(row)
    return headers, rows


def cohort_table(label: str, key: str, rows: list[dict]) -> str:
    return table(
        [label, "Publiées", "≥ 100 joueurs", "≥ 1 000 joueurs", "≥ 10 000 joueurs"],
        [[f"**{r[key]}**", str(r["publiees"]), pct(r["atteint_100"]), pct(r["atteint_1000"], 1), pct(r["atteint_10000"], 1)] for r in rows],
    )


def render(market: Market, top: int = 100) -> str:
    b = market.benchmarks
    w = market.window
    out: list[str] = []
    add = out.append

    add(f"# Tendances des îles Fortnite — {w[0]} → {w[-1]}")
    add("")
    add(
        f"_Généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Source : API publique Fortnite Ecosystem d'Epic Games. "
        f"Fenêtre : {len(w)} jours complets. Relevé : {big(market.scanned)} îles sur {big(market.catalog_size)} au catalogue "
        "(le haut de chaque classement officiel, les montées de la semaine et les dernières publications : "
        "l'essentiel du temps de jeu ; les îles à très faible audience ne sont pas relevées)._"
    )
    if market.scan_note:
        add("")
        add(f"> ⚠️ **{market.scan_note}** Les classements ci-dessous peuvent être incomplets.")
    add("")
    add("Toutes les valeurs sont des moyennes quotidiennes. « Part de marché » = évolution de la part du temps de jeu "
        "entre le début et la fin de la fenêtre (corrige l'effet week-end). Seules les îles de créateurs sont classées : les modes d'Epic (Battle Royale, LEGO…) ne sont pas relevés.")
    add("")

    # ---------------------------------------------------------------- résumé
    add("## 1. Le marché en bref")
    add("")
    add(f"- **{big(len(market.islands))} îles actives** (au moins {market.min_players} joueurs par jour) sur {big(market.catalog_size)} au catalogue.")
    add(f"- **{num(market.total_minutes)} minutes jouées par jour** sur les îles de créateurs, par **{num(market.total_players)} joueurs-île/jour**.")
    add(
        f"- Concentration : le top 10 capte **{pct(b['part_top10'])}** du temps de jeu, "
        f"le top 100 **{pct(b['part_top100'])}**, le top 1000 **{pct(b['part_top1000'])}**."
    )
    add("")
    rows = []
    for key, label in (("top10", "Top 10"), ("top100", "Top 100"), ("top1000", "Top 1000"), ("toutes_actives", "Toutes les actives")):
        t = b.get(key) or {}
        if not t:
            continue
        rows.append([
            f"**{label}**", num(t["seuil_minutes_jour"]), num(t["seuil_joueurs_jour"]), num(t["mediane_joueurs_jour"]),
            num(t["mediane_pic_ccu"]), str(t["mediane_minutes_par_joueur"]).replace(".", ","),
            pct(t["mediane_j1"]), pct(t["mediane_j7"]), str(t["mediane_favoris_pour_1000"]).replace(".", ","),
        ])
    add("**Ce qu'il faut atteindre** (seuil = la dernière île de la tranche, médiane = l'île typique de la tranche) :")
    add("")
    add(table(
        ["Tranche", "Seuil minutes/j", "Seuil joueurs/j", "Joueurs/j médian", "Pic CCU médian", "Min/joueur médian",
         "J1 médian", "J7 médian", "Favoris / 1000 joueurs"], rows))
    add("")

    # ---------------------------------------------------------------- top
    add(f"## 2. Top {min(top, len(market.islands))} des îles (par temps de jeu)")
    add("")
    add(table(ISLAND_HEADERS, island_rows(market, market.islands[:top])))
    add("")

    # ---------------------------------------------------------------- nouveaux
    new = market.newcomers[:40]
    add("## 3. Lancements réussis de la semaine")
    add("")
    add(f"Îles **lancées pendant la fenêtre** (≈ les {big(market.recent_n)} dernières publications), triées par temps de jeu du dernier jour. "
        "C'est le signal le plus utile : ce qui marche pour une île neuve, sans audience installée.")
    add("")
    if new:
        add(table(
            ["Rang global", "Île", "Code", "Genre", "Tags", "1er jour", "Joueurs (dernier j)", "Minutes (dernier j)", "Min/joueur", "Pic CCU", "J1"],
            [[str(i.rank), cell(i.title, 40), f"`{i.code}`", cell(market.genre_names.get(i.genre, "–"), 22), cell(", ".join(i.tags), 36),
              i.first_day or "", num(i.last_players), num(i.last_minutes), f"{i.avg_minutes:.0f}", num(i.peak_ccu), pct(i.d1)] for i in new]))
    else:
        add("_Aucune pour l'instant (il faut au moins 3 jours de fenêtre)._")
    add("")

    co = market.cohort
    if co.get("global", {}).get("publiees"):
        g = co["global"]
        add("### Taux de réussite réel d'une île neuve")
        add("")
        add(f"Sur les **{big(g['publiees'])} îles publiées pendant la fenêtre** : {pct(g['atteint_100'])} ont dépassé 100 joueurs sur leur "
            f"meilleur jour, **{pct(g['atteint_1000'], 1)} ont dépassé 1 000** et **{pct(g['atteint_10000'], 1)} ont dépassé 10 000**. "
            "Selon l'expérience du créateur (nombre d'îles qu'il a au catalogue) :")
        add("")
        add(cohort_table("Créateur", "createur", [e for e in co.get("par_experience", []) if e["publiees"]]))
        add("")
        if co.get("par_genre"):
            add("Par genre officiel :")
            add("")
            add(cohort_table("Genre", "genre", co["par_genre"]))
            add("")
        add("Par tag (30 publications minimum) :")
        add("")
        add(cohort_table("Tag", "tag", co["par_tag"][:25]))
        add("")

    # ---------------------------------------------------------------- hausses
    risers = [i for i in market.risers if i.players >= 1000][:30]
    add("## 4. En forte hausse")
    add("")
    add("### 4.1 Part de marché")
    add("")
    add("Îles déjà installées (≥ 1 000 joueurs/jour, ≥ 5 jours de données) dont la part de marché grimpe le plus.")
    add("")
    add(table(ISLAND_HEADERS, island_rows(market, risers)) if risers else "_Pas assez d'historique._")
    add("")
    climbers = market.climbers[:30]
    add("### 4.2 Montées au classement officiel de leur genre")
    add("")
    add("Îles d'au moins 1 000 joueurs/jour entrées dans le top 150 de leur genre en partant de beaucoup plus bas "
        "(« > 1000 » = hors du top 1000 il y a une semaine). Le rang est celui de l'instantané horaire d'Epic : il bouge vite.")
    add("")
    if climbers:
        add(table(
            ["Genre", "Île", "Code", "Rang il y a 7 j", "Rang actuel", "Joueurs/j", "Minutes/j", "Min/joueur", "J1"],
            [[cell(market.genre_names.get(i.genre, i.genre), 22), cell(i.title, 40), f"`{i.code}`",
              str(i.rank_then) if i.rank_then else "> 1000", str(i.genre_rank), num(i.players), num(i.minutes), f"{i.avg_minutes:.0f}", pct(i.d1)]
             for i in climbers]))
    else:
        add("_Pas assez d'historique de classement._")
    add("")

    # ---------------------------------------------------------------- genres
    add("## 5. Genres : où une nouvelle île a le plus de chances")
    add("")
    add("Score d'opportunité (0-100) pour un **nouvel entrant** : profondeur 30 % (ce que gagne la 10e île du genre), "
        "ouverture 20 % (le n°1 n'écrase pas tout), nouveaux 20 % (les îles de la semaine captent du temps de jeu), "
        "croissance 15 %, rétention 15 %. « Offre totale » = toutes les îles du catalogue dans le genre, mortes comprises.")
    add("")
    if market.genres:
        add("### 5.1 Les genres officiels d'Epic")
        add("")
        headers, rows = group_rows(market.genres, "Genre", deep=True)
        add(table(headers, rows))
        add("")
    add("### 5.2 Tags choisis par les créateurs")
    add("")
    headers, rows = group_rows(market.tags[:40], "Tag")
    add(table(headers, rows))
    add("")
    pairs = [g for g in market.tag_pairs if not set(g.name.split(" + ")) & GENERIC_TAGS][:30]
    if pairs:
        add("### 5.3 Combinaisons de tags les plus prometteuses")
        add("")
        add("Un tag seul est vague ; deux tags ensemble décrivent un vrai sous-genre.")
        add("")
        headers, rows = group_rows(pairs, "Combinaison")
        add(table(headers, rows))
        add("")

    # ---------------------------------------------------------------- mots-clés
    kws = [g for g in market.keywords if g.n_active >= 5]
    add("## 6. Mécaniques et thèmes (mots des titres)")
    add("")
    add("### 6.1 Ce qui capte le plus de temps de jeu")
    add("")
    headers, rows = group_rows(kws[:60], "Mot-clé")
    add(table(headers, rows))
    add("")

    open_kws = sorted(
        (g for g in kws if g.n_active >= 8 and g.depth10 > 0 and g.top1_share < 0.5),
        key=lambda g: -g.score,
    )[:30]
    add("### 6.2 Les plus ouverts aux nouveaux entrants")
    add("")
    add("Mots-clés avec au moins 8 îles actives, où le n°1 pèse moins de la moitié et où la 10e île vit encore.")
    add("")
    if open_kws:
        headers, rows = group_rows(open_kws, "Mot-clé")
        add(table(headers, rows))
    else:
        add("_Rien ne passe le filtre pour l'instant._")
    add("")

    rush = sorted((g for g in market.keywords if g.recent_supply >= 12), key=lambda g: -g.pub_lift)[:30]
    add("### 6.3 La ruée : ce que les créateurs publient en masse en ce moment")
    add("")
    add(f"Sur-représentation dans les {big(market.recent_n)} dernières publications par rapport au catalogue entier. "
        "Un mot très « rué » avec un n°1 qui prend tout = marché de clones saturé ; "
        "rué **et** ouvert = tendance encore jouable.")
    add("")
    if rush:
        add(table(
            ["Mot-clé", "× vs catalogue", "Publications récentes", "Offre totale", "Îles actives", "Minutes/j", "N°1 pèse", "Nouvelles (part)", "Leader"],
            [[f"**{cell(g.name, 28)}**", f"×{g.pub_lift:.1f}".replace(".", ","), str(g.recent_supply), num(g.supply), str(g.n_active),
              num(g.minutes), pct(g.top1_share), f"{g.n_new} ({pct(g.new_share)})", cell(g.top[0].title, 30) if g.top else ""] for g in rush]))
    add("")

    # ---------------------------------------------------------------- titres
    st = market.title_style
    if st.get("top") and st.get("reste"):
        add("## 7. Style des titres : top 100 vs le reste")
        add("")
        add(table(
            ["", "Longueur médiane", "Mots (médiane)", "Avec emoji", "TOUT EN MAJUSCULES", "Avec chiffre"],
            [[f"**{label}**", f"{s['longueur_mediane']:.0f} car.", f"{s['mots_medians']:.0f}", pct(s["avec_emoji"]),
              pct(s["tout_en_majuscules"]), pct(s["avec_chiffre"])] for label, s in (("Top 100", st["top"]), ("Reste des actives", st["reste"]))]))
        add("")

    return "\n".join(out)


ISLAND_HEADERS = ["#", "Île", "Code", "Genre", "Tags", "Joueurs/j", "Minutes/j", "Min/joueur", "Pic CCU", "J1", "J7", "Part de marché"]


def island_rows(market: Market, islands: list[Island]) -> list[list[str]]:
    return [
        [
            str(i.rank),
            cell(i.title, 40),
            f"`{i.code}`",
            cell(market.genre_names.get(i.genre, "–"), 22),
            cell(", ".join(i.tags), 36),
            num(i.players),
            num(i.minutes),
            f"{i.avg_minutes:.0f}",
            num(i.peak_ccu),
            pct(i.d1),
            pct(i.d7),
            growth(i.growth),
        ]
        for i in islands
    ]


def group_rows(groups: list[GroupStat], label: str, deep: bool = False) -> tuple[list[str], list[list[str]]]:
    headers = [label, "Score", "Îles actives", "Offre totale", "Minutes/j", "Part", "N°1 pèse", "10e île (min/j)"]
    if deep:
        headers.append("100e île (min/j)")
    headers += ["Min/joueur", "J1", "J7", "Tendance", "Nouvelles (part)", "Leader"]
    rows = []
    for g in groups:
        row = [f"**{cell(g.name, 30)}**", f"{g.score:.0f}", str(g.n_active), num(g.supply), num(g.minutes), pct(g.share, 1), pct(g.top1_share),
               num(g.depth10) if g.depth10 else "–"]
        if deep:
            row.append(num(g.depth100) if g.depth100 else "–")
        row += [f"{g.avg_minutes:.0f}", pct(g.d1), pct(g.d7), growth(g.growth), f"{g.n_new} ({pct(g.new_share)})", cell(g.top[0].title, 28) if g.top else ""]
        rows.append(row)
    return headers, rows


def cohort_table(label: str, key: str, rows: list[dict]) -> str:
    return table(
        [label, "Publiées", "≥ 100 joueurs", "≥ 1 000 joueurs", "≥ 10 000 joueurs"],
        [[f"**{r[key]}**", str(r["publiees"]), pct(r["atteint_100"]), pct(r["atteint_1000"], 1), pct(r["atteint_10000"], 1)] for r in rows],
    )


def render(market: Market, top: int = 100) -> str:
    b = market.benchmarks
    w = market.window
    out: list[str] = []
    add = out.append

    add(f"# Tendances des îles Fortnite — {w[0]} → {w[-1]}")
    add("")
    add(
        f"_Généré le {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Source : API publique Fortnite Ecosystem d'Epic Games. "
        f"Fenêtre : {len(w)} jours complets. Relevé : {big(market.scanned)} îles sur {big(market.catalog_size)} au catalogue "
        "(le haut de chaque classement officiel, les montées de la semaine et les dernières publications : "
        "l'essentiel du temps de jeu ; les îles à très faible audience ne sont pas relevées)._"
    )
    if market.scan_note:
        add("")
        add(f"> ⚠️ **{market.scan_note}** Les classements ci-dessous peuvent être incomplets.")
    add("")
    add("Toutes les valeurs sont des moyennes quotidiennes. « Part de marché » = évolution de la part du temps de jeu "
        "entre le début et la fin de la fenêtre (corrige l'effet week-end). Seules les îles de créateurs sont classées : les modes d'Epic (Battle Royale, LEGO…) ne sont pas relevés.")
    add("")

    # ---------------------------------------------------------------- résumé
    add("## 1. Le marché en bref")
    add("")
    add(f"- **{big(len(market.islands))} îles actives** (au moins {market.min_players} joueurs par jour) sur {big(market.catalog_size)} au catalogue.")
    add(f"- **{num(market.total_minutes)} minutes jouées par jour** sur les îles de créateurs, par **{num(market.total_players)} joueurs-île/jour**.")
    add(
        f"- Concentration : le top 10 capte **{pct(b['part_top10'])}** du temps de jeu, "
        f"le top 100 **{pct(b['part_top100'])}**, le top 1000 **{pct(b['part_top1000'])}**."
    )
    add("")
    rows = []
    for key, label in (("top10", "Top 10"), ("top100", "Top 100"), ("top1000", "Top 1000"), ("toutes_actives", "Toutes les actives")):
        t = b.get(key) or {}
        if not t:
            continue
        rows.append([
            f"**{label}**", num(t["seuil_minutes_jour"]), num(t["seuil_joueurs_jour"]), num(t["mediane_joueurs_jour"]),
            num(t["mediane_pic_ccu"]), str(t["mediane_minutes_par_joueur"]).replace(".", ","),
            pct(t["mediane_j1"]), pct(t["mediane_j7"]), str(t["mediane_favoris_pour_1000"]).replace(".", ","),
        ])
    add("**Ce qu'il faut atteindre** (seuil = la dernière île de la tranche, médiane = l'île typique de la tranche) :")
    add("")
    add(table(
        ["Tranche", "Seuil minutes/j", "Seuil joueurs/j", "Joueurs/j médian", "Pic CCU médian", "Min/joueur médian",
         "J1 médian", "J7 médian", "Favoris / 1000 joueurs"], rows))
    add("")

    # ---------------------------------------------------------------- top
    add(f"## 2. Top {min(top, len(market.islands))} des îles (par temps de jeu)")
    add("")
    add(table(ISLAND_HEADERS, island_rows(market, market.islands[:top])))
    add("")

    # ---------------------------------------------------------------- nouveaux
    new = market.newcomers[:40]
    add("## 3. Lancements réussis de la semaine")
    add("")
    add(f"Îles **lancées pendant la fenêtre** (≈ les {big(market.recent_n)} dernières publications), triées par temps de jeu du dernier jour. "
        "C'est le signal le plus utile : ce qui marche pour une île neuve, sans audience installée.")
    add("")
    if new:
        add(table(
            ["Rang global", "Île", "Code", "Genre", "Tags", "1er jour", "Joueurs (dernier j)", "Minutes (dernier j)", "Min/joueur", "Pic CCU", "J1"],
            [[str(i.rank), cell(i.title, 40), f"`{i.code}`", cell(market.genre_names.get(i.genre, "–"), 22), cell(", ".join(i.tags), 36),
              i.first_day or "", num(i.last_players), num(i.last_minutes), f"{i.avg_minutes:.0f}", num(i.peak_ccu), pct(i.d1)] for i in new]))
    else:
        add("_Aucune pour l'instant (il faut au moins 3 jours de fenêtre)._")
    add("")

    co = market.cohort
    if co.get("global", {}).get("publiees"):
        g = co["global"]
        add("### Taux de réussite réel d'une île neuve")
        add("")
        add(f"Sur les **{big(g['publiees'])} îles publiées pendant la fenêtre** : {pct(g['atteint_100'])} ont dépassé 100 joueurs sur leur "
            f"meilleur jour, **{pct(g['atteint_1000'], 1)} ont dépassé 1 000** et **{pct(g['atteint_10000'], 1)} ont dépassé 10 000**. "
            "Selon l'expérience du créateur (nombre d'îles qu'il a au catalogue) :")
        add("")
        add(cohort_table("Créateur", "createur", [e for e in co.get("par_experience", []) if e["publiees"]]))
        add("")
        if co.get("par_genre"):
            add("Par genre officiel :")
            add("")
            add(cohort_table("Genre", "genre", co["par_genre"]))
            add("")
        add("Par tag (30 publications minimum) :")
        add("")
        add(cohort_table("Tag", "tag", co["par_tag"][:25]))
        add("")

    # ---------------------------------------------------------------- hausses
    risers = [i for i in market.risers if i.players >= 1000][:30]
    add("## 4. En forte hausse")
    add("")
    add("### 4.1 Part de marché")
    add("")
    add("Îles déjà installées (≥ 1 000 joueurs/jour, ≥ 5 jours de données) dont la part de marché grimpe le plus.")
    add("")
    add(table(ISLAND_HEADERS, island_rows(market, risers)) if risers else "_Pas assez d'historique._")
    add("")
    climbers = market.climbers[:30]
    add("### 4.2 Montées au classement officiel de leur genre")
    add("")
    add("Îles d'au moins 1 000 joueurs/jour entrées dans le top 150 de leur genre en partant de beaucoup plus bas "
        "(« > 1000 » = hors du top 1000 il y a une semaine). Le rang est celui de l'instantané horaire d'Epic : il bouge vite.")
    add("")
    if climbers:
        add(table(
            ["Genre", "Île", "Code", "Rang il y a 7 j", "Rang actuel", "Joueurs/j", "Minutes/j", "Min/joueur", "J1"],
            [[cell(market.genre_names.get(i.genre, i.genre), 22), cell(i.title, 40), f"`{i.code}`",
              str(i.rank_then) if i.rank_then else "> 1000", str(i.genre_rank), num(i.players), num(i.minutes), f"{i.avg_minutes:.0f}", pct(i.d1)]
             for i in climbers]))
    else:
        add("_Pas assez d'historique de classement._")
    add("")

    # ---------------------------------------------------------------- genres
    add("## 5. Genres : où une nouvelle île a le plus de chances")
    add("")
    add("Score d'opportunité (0-100) pour un **nouvel entrant** : profondeur 30 % (ce que gagne la 10e île du genre), "
        "ouverture 20 % (le n°1 n'écrase pas tout), nouveaux 20 % (les îles de la semaine captent du temps de jeu), "
        "croissance 15 %, rétention 15 %. « Offre totale » = toutes les îles du catalogue dans le genre, mortes comprises.")
    add("")
    if market.genres:
        add("### 5.1 Les genres officiels d'Epic")
        add("")
        headers, rows = group_rows(market.genres, "Genre", deep=True)
        add(table(headers, rows))
        add("")
    add("### 5.2 Tags choisis par les créateurs")
    add("")
    headers, rows = group_rows(market.tags[:40], "Tag")
    add(table(headers, rows))
    add("")
    pairs = [g for g in market.tag_pairs if not set(g.name.split(" + ")) & GENERIC_TAGS][:30]
    if pairs:
        add("### 5.3 Combinaisons de tags les plus prometteuses")
        add("")
        add("Un tag seul est vague ; deux tags ensemble décrivent un vrai sous-genre.")
        add("")
        headers, rows = group_rows(pairs, "Combinaison")
        add(table(headers, rows))
        add("")

    # ---------------------------------------------------------------- mots-clés
    kws = [g for g in market.keywords if g.n_active >= 5]
    add("## 6. Mécaniques et thèmes (mots des titres)")
    add("")
    add("### 6.1 Ce qui capte le plus de temps de jeu")
    add("")
    headers, rows = group_rows(kws[:60], "Mot-clé")
    add(table(headers, rows))
    add("")

    open_kws = sorted(
        (g for g in kws if g.n_active >= 8 and g.depth10 > 0 and g.top1_share < 0.5),
        key=lambda g: -g.score,
    )[:30]
    add("### 6.2 Les plus ouverts aux nouveaux entrants")
    add("")
    add("Mots-clés avec au moins 8 îles actives, où le n°1 pèse moins de la moitié et où la 10e île vit encore.")
    add("")
    if open_kws:
        headers, rows = group_rows(open_kws, "Mot-clé")
        add(table(headers, rows))
    else:
        add("_Rien ne passe le filtre pour l'instant._")
    add("")

    rush = sorted((g for g in market.keywords if g.recent_supply >= 12), key=lambda g: -g.pub_lift)[:30]
    add("### 6.3 La ruée : ce que les créateurs publient en masse en ce moment")
    add("")
    add(f"Sur-représentation dans les {big(market.recent_n)} dernières publications par rapport au catalogue entier. "
        "Un mot très « rué » avec un n°1 qui prend tout = marché de clones saturé ; "
        "rué **et** ouvert = tendance encore jouable.")
    add("")
    if rush:
        add(table(
            ["Mot-clé", "× vs catalogue", "Publications récentes", "Offre totale", "Îles actives", "Minutes/j", "N°1 pèse", "Nouvelles (part)", "Leader"],
            [[f"**{cell(g.name, 28)}**", f"×{g.pub_lift:.1f}".replace(".", ","), str(g.recent_supply), num(g.supply), str(g.n_active),
              num(g.minutes), pct(g.top1_share), f"{g.n_new} ({pct(g.new_share)})", cell(g.top[0].title, 30) if g.top else ""] for g in rush]))
    add("")

    # ---------------------------------------------------------------- titres
    st = market.title_style
    if st.get("top") and st.get("reste"):
        add("## 7. Style des titres : top 100 vs le reste")
        add("")
        add(table(
            ["", "Longueur médiane", "Mots (médiane)", "Avec emoji", "TOUT EN MAJUSCULES", "Avec chiffre"],
            [[f"**{label}**", f"{s['longueur_mediane']:.0f} car.", f"{s['mots_medians']:.0f}", pct(s["avec_emoji"]),
              pct(s["tout_en_majuscules"]), pct(s["avec_chiffre"])] for label, s in (("Top 100", st["top"]), ("Reste des actives", st["reste"]))]))
        add("")

    if market.epic:
        add("## 8. Pour mémoire : les modes d'Epic (hors classement)")
        add("")
        add(table(["Mode", "Code", "Joueurs/j", "Minutes/j", "Pic CCU"],
                  [[cell(i.title or i.code), f"`{cell(i.code, 40)}`", num(i.players), num(i.minutes), num(i.peak_ccu)] for i in market.epic[:12]]))
        add("")
    return "\n".join(out)


def group_json(g: GroupStat) -> dict:
    return {
        "nom": g.name,
        "type": g.kind,
        "score_opportunite": round(g.score, 1),
        "composantes": {k: round(v, 2) for k, v in g.parts.items()},
        "iles_actives": g.n_active,
        "offre_totale_catalogue": g.supply,
        "publications_recentes": g.recent_supply,
        "ruee_x": round(g.pub_lift, 2),
        "minutes_jour": round(g.minutes),
        "part_marche": round(g.share, 4),
        "part_du_numero1": round(g.top1_share, 3),
        "minutes_jour_10e_ile": round(g.depth10),
        "minutes_jour_100e_ile": round(g.depth100),
        "retention_j1": None if g.d1 is None else round(g.d1, 3),
        "retention_j7": None if g.d7 is None else round(g.d7, 3),
        "minutes_par_joueur": round(g.avg_minutes, 1),
        "croissance": None if g.growth is None else round(g.growth, 2),
        "nouvelles_iles": g.n_new,
        "part_des_nouvelles": round(g.new_share, 3),
        "leaders": [{"code": i.code, "titre": i.title, "joueurs_jour": round(i.players), "minutes_jour": round(i.minutes)} for i in g.top[:3]],
    }


def to_json(market: Market, top: int = 100) -> dict:
    return {
        "fenetre": market.window,
        "couverture": {"relevees": market.scanned, "catalogue": market.catalog_size, "avertissement": market.scan_note},
        "iles_actives": len(market.islands),
        "minutes_jour_total": round(market.total_minutes),
        "reperes": market.benchmarks,
        "top": [i.brief() for i in market.islands[:top]],
        "lancements_reussis": [i.brief() | {"premier_jour": i.first_day, "joueurs_dernier_jour": round(i.last_players)} for i in market.newcomers[:40]],
        "en_hausse": [i.brief() for i in market.risers if i.players >= 1000][:30],
        "montees_au_classement": [i.brief() | {"rang_il_y_a_7_jours": i.rank_then} for i in market.climbers[:30]],
        "genres_officiels": [group_json(g) for g in market.genres],
        "tags": [group_json(g) for g in market.tags[:50]],
        "combinaisons_de_tags": [group_json(g) for g in market.tag_pairs[:40]],
        "mots_cles": [group_json(g) for g in market.keywords[:100]],
        "taux_de_reussite_des_publications_recentes": market.cohort,
        "style_titres": market.title_style,
    }


def write_report(market: Market, out_dir: Path, top: int = 100) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = market.window[-1]
    md = render(market, top=top)
    data = json.dumps(to_json(market, top=top), ensure_ascii=False)
    paths = []
    for name, content in ((f"{stamp}.md", md), ("latest.md", md), ("latest.json", data)):
        path = out_dir / name
        path.write_text(content + "\n", encoding="utf-8")
        paths.append(path)
    return paths
