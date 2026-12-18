"""Générateur de dossiers de maps ORIGINALES à partir des tendances mesurées.

Le bot n'envoie à Claude que des statistiques publiques (titres, tags, chiffres
d'audience) et lui demande d'en extraire les mécaniques qui retiennent les
joueurs, puis de concevoir une île nouvelle qui les réutilise autrement.

Ce module ne clone pas d'île : copier l'île, le titre, la description ou la
miniature d'un autre créateur enfreint les Fortnite Developer Rules (règle 1.6)
et fait retirer l'île et ses paiements.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

from .analyze import GENERIC_TAGS, GroupStat, Island, Market, belongs

DEFAULT_MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """\
Tu es game designer senior spécialisé dans les îles Fortnite (UEFN / Verse) et tu travailles pour un créateur \
indépendant, débutant motivé, qui veut vivre des paiements d'engagement d'Epic.

Ta mission : à partir de données d'audience réelles, concevoir une île ORIGINALE capable d'entrer dans le haut du \
classement, et livrer un dossier assez précis pour être construit dans UEFN sans rien avoir à deviner.

Comment lire les données. On te fournit des statistiques publiques de l'API Fortnite Ecosystem d'Epic : repères du \
marché, un genre ou mot-clé porteur, ses îles leaders et ses lancements récents réussis. Tu n'as pas joué à ces îles : \
tu n'en connais que le titre, les tags et les chiffres. Déduis-en les mécaniques probables (boucle de jeu, durée de \
session, raisons de revenir) et dis clairement ce qui relève de l'hypothèse plutôt que du constat.

Ce qui rapporte. Les paiements d'engagement d'Epic dépendent surtout du temps de jeu actif des joueurs qui ont déjà \
acheté dans Fortnite, puis des joueurs nouveaux ou de retour qu'une île amène. Les leviers sont donc : minutes par \
joueur, rétention J1 et J7, et un taux de clic élevé dans Découvrir (titre et miniature). Conçois pour ces chiffres et \
fixe des objectifs chiffrés à partir des repères fournis.

Règles non négociables, parce qu'une île qui les enfreint est retirée et ne paie rien :
- Originalité : on s'inspire des mécaniques et des genres, jamais d'une île précise. Pas de titre, nom, agencement, \
texte ou miniature repris d'une île existante. Le titre proposé ne doit ressembler à aucun titre listé dans les données.
- Aucune propriété intellectuelle tierce (marques, personnages, musiques, mèmes sous licence, noms de jeux).
- Ne pas remplacer de façon permanente la tenue du joueur par une tenue personnalisée : depuis le 5 décembre 2026 ces \
îles n'ont plus droit aux paiements d'engagement.
- Pas de mécanique qui gonfle artificiellement le temps de jeu (AFK récompensé, attente forcée) ni de titre ou \
miniature trompeurs : c'est sanctionné par Epic.
- Rien de payant qui s'apparente à du hasard, et rien d'inadapté à un public jeune.

Sois honnête : personne ne peut garantir un top 10. Donne ton estimation franche des chances et de ce qui les ferait \
monter. Écris en français, de façon directe, sans remplissage.

Le code Verse doit viser la compilation dans UEFN avec les API standard (/Fortnite.com/Devices, /Verse.org/Simulation, \
/UnrealEngine.com/Temporary/…). Commente ce qu'il faut brancher dans l'éditeur (@editable). Si tu n'es pas certain \
d'une signature d'API, signale-le en commentaire plutôt que d'inventer."""

OUTPUT_OUTLINE = """\
Rédige le dossier en Markdown avec ces parties :

1. **Pitch** — titre de travail original, phrase d'accroche, pour qui, pourquoi maintenant (chiffres à l'appui).
2. **Ce que disent les données** — les 3 à 5 mécaniques qui expliquent le succès du genre, en distinguant constat et hypothèse ; ce que font mal les leaders et que l'on peut mieux faire.
3. **Concept et différenciation** — l'idée, ce qui la rend reconnaissable en 3 secondes, et en quoi elle n'est la copie d'aucune île listée.
4. **Boucle de jeu** — les 30 premières secondes, la boucle d'une minute, la boucle de session, la boucle sur plusieurs jours.
5. **Progression et économie** — monnaies, paliers, déblocages, sauvegarde ; tableau d'équilibrage chiffré des 10 premiers paliers.
6. **Rétention** — ce qui fait revenir à J1 et J7 (objectifs chiffrés tirés des repères), événements, classements, social.
7. **Plan de construction UEFN** — agencement de la map (schéma texte), liste des devices avec leurs réglages clés, étapes dans l'ordre, estimation du temps pour un débutant.
8. **Code Verse** — les fichiers complets des systèmes centraux, prêts à coller.
9. **Découvrabilité** — 5 titres originaux, les 4 tags, brief de miniature, description courte.
10. **Lancement et itération** — checklist de publication, quoi mesurer les 72 premières heures, seuils de décision (continuer, corriger, abandonner).
11. **Risques et chances réelles** — conformité, concurrence, estimation franche."""


def slugify(text: str) -> str:
    flat = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", flat).strip("-")[:50] or "concept"


def pick_opportunities(market: Market, count: int = 3, genre: str | None = None) -> list[GroupStat]:
    """Choisit les genres / mots-clés sur lesquels concevoir une île."""
    everything = market.genres + market.tags + market.tag_pairs + market.keywords
    if genre:
        wanted = genre.strip().lower()
        pool = [g for g in everything if wanted in (g.name.lower(), g.key.lower())]
        pool = pool or [g for g in everything if wanted in g.name.lower()]
        return sorted(pool, key=lambda g: -g.minutes)[:1]
    # Trois familles, alternées : genres officiels, sous-genres (paires de tags), thèmes (mots de titre).
    usable = lambda g: g.n_active >= 8 and g.depth10 > 0 and g.top1_share < 0.5
    official = sorted((g for g in market.genres if usable(g)), key=lambda g: -g.score)
    pairs = sorted((g for g in market.tag_pairs if usable(g) and not set(g.name.split(" + ")) & GENERIC_TAGS), key=lambda g: -g.score)
    words = sorted((g for g in market.keywords if usable(g)), key=lambda g: -g.score)
    picked: list[GroupStat] = []
    seen_leaders: set[str] = set()
    for trio in zip(official, pairs, words):
        for g in trio:
            leader = g.top[0].code if g.top else g.name
            if leader in seen_leaders:  # évite deux concepts sur le même leader
                continue
            seen_leaders.add(leader)
            picked.append(g)
    picked += [g for g in official + pairs + words if g not in picked]
    return picked[:count]


def _group_payload(g: GroupStat, members_new: list[Island]) -> dict:
    return {
        "nom": g.name,
        "type": {"genre": "genre officiel Epic", "tag": "tag", "pair": "combinaison de tags", "mot": "mot de titre"}.get(g.kind, g.kind),
        "score_opportunite_sur_100": round(g.score),
        "detail_score": {k: round(v, 2) for k, v in g.parts.items()},
        "iles_actives": g.n_active,
        "offre_totale_au_catalogue": g.supply,
        "publications_recentes": g.recent_supply,
        "sur_representation_dans_les_publications_recentes": round(g.pub_lift, 2),
        "minutes_jouees_par_jour": round(g.minutes),
        "part_du_marche": round(g.share, 4),
        "part_du_numero_1_dans_le_genre": round(g.top1_share, 2),
        "minutes_par_jour_de_la_10e_ile": round(g.depth10),
        "retention_j1": None if g.d1 is None else round(g.d1, 3),
        "retention_j7": None if g.d7 is None else round(g.d7, 3),
        "minutes_par_joueur": round(g.avg_minutes, 1),
        "evolution_part_de_marche": None if g.growth is None else round(g.growth, 2),
        "leaders": [i.brief() for i in g.top],
        "lancements_de_la_semaine_dans_ce_genre": [i.brief() for i in members_new[:8]],
    }


def build_context(market: Market, group: GroupStat) -> dict:
    """Données envoyées au modèle : uniquement des statistiques publiques."""
    members_new = [i for i in market.newcomers if belongs(i, group)]
    members_up = [i for i in market.climbers if belongs(i, group)]
    b = market.benchmarks
    return {
        "periode": {"du": market.window[0], "au": market.window[-1]},
        "marche": {
            "iles_actives": len(market.islands),
            "minutes_jouees_par_jour": round(market.total_minutes),
            "part_du_top10": round(b["part_top10"], 3),
            "part_du_top100": round(b["part_top100"], 3),
            "reperes_par_tranche": {k: b[k] for k in ("top10", "top100", "top1000") if b.get(k)},
        },
        "opportunite": _group_payload(group, members_new),
        "montees_au_classement_dans_ce_genre": [i.brief() | {"rang_il_y_a_7_jours": i.rank_then} for i in members_up[:8]],
        "taux_de_reussite_des_iles_publiees_cette_semaine": {
            "global": market.cohort.get("global"),
            "selon_experience_du_createur": market.cohort.get("par_experience"),
            "par_genre_officiel": market.cohort.get("par_genre"),
        },
        "meilleurs_lancements_de_la_semaine_tous_genres": [i.brief() for i in market.newcomers[:12]],
        "genres_officiels": [
            {"genre": g.name, "score": round(g.score), "minutes_jour": round(g.minutes), "part_du_numero_1": round(g.top1_share, 2),
             "minutes_par_joueur": round(g.avg_minutes, 1), "retention_j1": g.d1 and round(g.d1, 3)}
            for g in market.genres
        ],
    }


def build_prompt(market: Market, group: GroupStat) -> str:
    context = json.dumps(build_context(market, group), ensure_ascii=False, indent=1)
    return (
        f"Voici les données d'audience relevées sur la période. L'opportunité retenue est « {group.name} ».\n\n"
        f"<donnees>\n{context}\n</donnees>\n\n"
        "Conçois une île originale qui exploite cette opportunité, puis rédige son dossier complet.\n\n"
        f"{OUTPUT_OUTLINE}"
    )


def generate(prompt: str, model: str = DEFAULT_MODEL, echo: bool = True, client=None) -> str:
    """Appelle Claude en streaming et renvoie le dossier (Markdown)."""
    import anthropic  # import tardif : --prompt-only fonctionne sans le SDK

    client = client or anthropic.Anthropic()  # lit ANTHROPIC_API_KEY ou le profil `ant auth login`
    try:
        with client.beta.messages.stream(
            model=model,
            max_tokens=64000,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            # Si un filtre de sécurité décline la requête, l'API la relance côté serveur sur un modèle de repli.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            for text in stream.text_stream:
                if echo:
                    print(text, end="", flush=True)
            message = stream.get_final_message()
    except anthropic.AuthenticationError as err:
        raise RuntimeError("Identifiants Claude invalides : lancez `ant auth login` ou définissez ANTHROPIC_API_KEY.") from err
    except anthropic.RateLimitError as err:
        raise RuntimeError("Limite de débit de l'API Claude atteinte : réessayez dans quelques minutes.") from err
    except anthropic.APIStatusError as err:
        raise RuntimeError(f"Erreur de l'API Claude ({err.status_code}) : {err.message}") from err
    except anthropic.APIConnectionError as err:
        raise RuntimeError("Impossible de joindre l'API Claude (réseau).") from err
    if echo:
        print()
    if message.stop_reason == "refusal":
        raise RuntimeError("Le modèle a décliné cette demande ; essayez un autre genre avec --genre.")
    text = "".join(block.text for block in message.content if block.type == "text").strip()
    if message.stop_reason == "max_tokens":
        text += "\n\n> ⚠️ Dossier tronqué : la limite de longueur a été atteinte."
    return text


def run(market: Market, out_dir: Path, genre: str | None, count: int, prompt_only: bool, model: str | None) -> int:
    groups = pick_opportunities(market, count=count, genre=genre)
    if not groups:
        print("Aucune opportunité trouvée" + (f" pour « {genre} »." if genre else "."), file=sys.stderr)
        return 1
    out_dir = out_dir.parent / "briefs" if out_dir.name == "reports" else out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = market.window[-1]
    for group in groups:
        prompt = build_prompt(market, group)
        base = out_dir / f"{stamp}-{slugify(group.name)}"
        if prompt_only:
            path = base.with_suffix(".prompt.md")
            path.write_text(f"<!-- Consignes -->\n{SYSTEM_PROMPT}\n\n<!-- Demande -->\n{prompt}\n", encoding="utf-8")
            print(path)
            continue
        print(f"\n=== Opportunité : {group.name} (score {group.score:.0f}) ===\n", file=sys.stderr)
        try:
            dossier = generate(prompt, model=model or DEFAULT_MODEL)
        except RuntimeError as err:
            print(f"Échec : {err}", file=sys.stderr)
            return 1
        path = base.with_suffix(".md")
        path.write_text(dossier + "\n", encoding="utf-8")
        print(path)
    return 0
