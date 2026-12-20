# fnbot — radar de tendances des îles Fortnite + générateur de concepts de maps

Un bot en trois étages :

1. **Collecte** — lit chaque jour le catalogue complet (≈ 286 000 îles), les classements officiels des 13 genres d'Epic, puis relève les statistiques des îles qui comptent : joueurs, minutes jouées, pic de joueurs simultanés, favoris, rétention J1 et J7.
2. **Analyse** — classe les îles, repère les lancements qui décollent et les montées au classement, les genres ouverts aux nouveaux entrants, les mécaniques qui captent le temps de jeu et les ruées de clones déjà saturées. Elle mesure aussi le taux de réussite réel des îles publiées dans la semaine.
3. **Conception** — transforme une opportunité chiffrée en dossier de map **originale** : boucle de jeu, progression, plan de construction UEFN, code Verse, titres, tags, brief de miniature, plan de lancement.

Source des données : l'[API publique Fortnite Ecosystem d'Epic Games](https://api.fortnite.com/ecosystem/v1/docs/) ([spécification](https://api.fortnite.com/ecosystem/v1/docs/openapi.yaml)). Gratuite, sans clé, sans scraping.

## Installation

Python 3.10 ou plus récent. La collecte et l'analyse n'ont **aucune dépendance**.

```bash
cd fortnite-map-bot
```

Seul le générateur de dossiers a besoin du SDK Claude :

```bash
pip install anthropic
```

## Utilisation

La routine quotidienne fait tout : catalogue, classements, relevé ciblé, rapport, sauvegarde de l'historique. Comptez 30 à 45 minutes (reprise automatique si on l'interrompt).

```bash
python -m fnbot run
```

Le relevé ciblé (`--mode top`, par défaut) couvre le haut de chaque classement officiel, les îles passées dans le top 300 de leur genre pendant la semaine, les 8 000 dernières publications et les îles déjà connues comme vivantes. Vérifié sur 22 000 îles relevées intégralement : il retrouve 99 % du temps de jeu et 96 % des îles à plus de 200 joueurs par jour.

Pour relever absolument tout le catalogue (≈ 4 heures, rarement utile) :

```bash
python -m fnbot scan --mode full
```

Régénérer le rapport seul :

```bash
python -m fnbot report --top 100
```

Fiche d'une île :

```bash
python -m fnbot island 3225-0366-8885
```

Tester une idée de thème ou de titre (combien d'îles l'utilisent déjà, ruée en cours, qui en vit) :

```bash
python -m fnbot idea meteor "steal a" tycoon "red vs blue"
```

Générer des dossiers de maps à partir des meilleures opportunités du moment :

```bash
python -m fnbot brief --count 3
```

Forcer un genre officiel, un tag, une combinaison de tags ou un mot-clé :

```bash
python -m fnbot brief --genre simulation-tycoon
```

Sans clé API : écrire seulement le prompt complet (données incluses) pour le coller dans Claude :

```bash
python -m fnbot brief --count 3 --prompt-only
```

Les rapports vont dans `reports/` (`latest.md`, `latest.json`, un fichier daté), les dossiers dans `briefs/`, la base dans `data/fnbot.sqlite` (non versionnée).

### Garder l'historique d'une machine à l'autre

La base n'est pas versionnée et l'API ne garde que 7 jours. `run` écrit donc à chaque passage une sauvegarde compacte dans `history/` (par jour : un petit CSV compressé des métriques des îles ≥ 20 joueurs, et un autre du haut des classements) : **versionnez ce dossier**. Sur une machine neuve (session cloud, autre PC), `run` détecte la base vide et repart de `history/` au lieu de refaire le scan complet.

À la main :

```bash
python -m fnbot export
```

```bash
python -m fnbot restore
```

### Connexion à l'API Claude (pour `brief`)

Le plus simple, sur votre machine : la connexion par navigateur (compte Claude Console, distinct de claude.ai).

```bash
ant auth login
```

Ou une clé API dans la variable d'environnement `ANTHROPIC_API_KEY`.

Attention : si Claude Code vous prévient que sa propre session `/login` expire ou a pris fin, relancez `/login` avant de continuer. Sinon Claude Code peut basculer sans prévenir sur cette connexion Console, ce qui envoie la conversation en cours à l'organisation Console et la lui facture.

Le générateur utilise `claude-opus-5-5` avec réflexion adaptative, en streaming. Le repli côté serveur est activé (`fallbacks="default"`) : si un filtre de sécurité décline une requête, l'API la relance sur un modèle de repli. Chaque dossier consomme des tokens payants, de l'ordre d'un dollar (estimation, selon la longueur). `--model` permet de changer de modèle.

## Première map conçue avec le bot

[`maps/mine-a-meteor/`](maps/mine-a-meteor/DOSSIER.md) : un simulateur de minage de météorites, choisi d'après le rapport du 11 au 17 décembre 2026. Le dossier explique le choix chiffres à l'appui, détaille la boucle de jeu, l'économie, le plan de construction UEFN et le lancement ; le dossier `verse/` contient le code des systèmes de jeu (non compilé, à valider dans UEFN), et `CONSTRUIRE-AVEC-CLAUDE.md` explique comment faire compiler ce code et placer les devices par Claude, directement dans l'éditeur.

## Lire le rapport

| Section | Ce qu'elle dit | Comment s'en servir |
|---|---|---|
| 1. Le marché en bref | Seuils pour entrer dans le top 10 / 100 / 1000, rétention et durée de session typiques par tranche | Fixer des objectifs chiffrés réalistes |
| 2. Top des îles | Classement par temps de jeu (le meilleur proxy public du revenu) | Voir qui gagne et avec quels chiffres |
| 3. Lancements réussis | Îles publiées cette semaine qui ont déjà de l'audience | **Le signal le plus utile** : ce qui marche pour une île neuve |
| 3 bis. Taux de réussite | Part des îles publiées cette semaine qui dépassent 100, 1 000, 10 000 joueurs — par genre, par tag, selon l'expérience du créateur | Connaître ses vraies chances avant de commencer |
| 4. En forte hausse | Îles installées dont la part de marché ou le rang officiel grimpe | Repérer une tendance avant qu'elle soit saturée |
| 5. Genres | Score d'opportunité par genre officiel, par tag et par combinaison de tags | Choisir où se battre |
| 6. Mécaniques et thèmes | Mots des titres : demande, ouverture, ruée des créateurs | Distinguer tendance jouable et marché de clones |
| 7. Style des titres | Longueur, emoji, majuscules du top 100 vs le reste | Rédiger un titre dans les codes du haut du classement |

**Score d'opportunité (0-100)**, pensé pour quelqu'un qui lance une île neuve :

- profondeur 30 % — ce que gagne la 10e île du genre (on peut vivre sans être n°1) ;
- ouverture 20 % — le n°1 n'écrase pas tout ;
- nouveaux 20 % — les îles de la semaine captent déjà du temps de jeu ;
- croissance 15 % — le genre gagne des parts de marché ;
- rétention 15 % — les joueurs reviennent.

**« Part de marché »** (colonnes de tendance) = part du temps de jeu en fin de fenêtre divisée par la part en début de fenêtre. Raisonner en part plutôt qu'en valeur absolue gomme l'effet week-end, commun à toutes les îles.

## Ce que le bot ne fait pas, et pourquoi

- **Il ne clone pas d'île.** Copier l'île, le titre, la description ou la miniature d'un autre créateur enfreint les [Fortnite Developer Rules](https://legal.epicgames.com/fortnite/developer-rules) (règle 1.6) : l'île est retirée et ne paie rien. Les mécaniques et les genres, eux, ne sont à personne : le bot identifie ce qui retient les joueurs et fait concevoir une île nouvelle qui s'en sert autrement.
- **Il ne construit pas la map lui-même.** Le bot livre le plan, les réglages et le code Verse (celui de la première map compile, mais n'a pas encore été testé en jeu). La construction se fait dans UEFN, mais plus forcément à la main : depuis la version 44.00, Claude Code peut tourner dans l'éditeur, y compiler le Verse, placer les devices et lancer des sessions de test. La marche à suivre est dans [`maps/mine-a-meteor/CONSTRUIRE-AVEC-CLAUDE.md`](maps/mine-a-meteor/CONSTRUIRE-AVEC-CLAUDE.md). Le terrain, les visuels, la publication et le jugement sur le plaisir de jeu restent à votre charge.
- **Il ne garantit aucun classement.** Le top 10 capte l'essentiel du temps de jeu et la miniature, la qualité d'exécution et le hasard de Découvrir comptent autant que le concept.

## Règles d'Epic à connaître

- **Paiements d'engagement** : 40 % des revenus nets éligibles de Fortnite sont répartis entre les îles, surtout selon le temps de jeu actif des joueurs ayant déjà acheté dans Fortnite, plus les joueurs nouveaux ou de retour qu'une île amène. Le temps de jeu des non-payeurs ne compte pas. [Détails](https://dev.epicgames.com/documentation/en-us/fortnite/engagement-payout-in-fortnite-creative).
- **Conditions** : avoir 18 ans (ou un représentant majeur), avoir dépensé au moins 20 $ dans Fortnite sur les 365 derniers jours, atteindre 100 $ pour être payé.
- **Tenue du joueur** : une île publiée depuis le 5 décembre 2026 qui remplace de façon permanente la tenue du joueur par une tenue personnalisée n'a plus droit aux paiements d'engagement.
- Vérifiez toujours la version en vigueur des règles avant de publier : elles changent souvent.

## Limites techniques

- L'API ne donne que **7 jours d'historique** : c'est la base locale qui construit l'historique long, à condition de lancer la routine au moins une fois par semaine.
- Epic ne publie pas de chiffres pour les îles à moins de 5 joueurs (valeurs vides) ni de date de création. Le catalogue est trié de la sortie la plus récente à la plus ancienne : le bot en déduit les lancements, avec le premier jour où une île a des données.
- Le rang officiel d'un genre est un instantané horaire : il bouge vite, et Epic ne dit pas sur quel critère exact il repose. Le bot s'en sert pour savoir quelles îles relever et pour repérer les montées, pas comme mesure d'audience.
- Le relevé ciblé ignore les îles à très faible audience : les compteurs « îles actives » des tout petits genres peuvent être légèrement sous-estimés.
- Le débit est volontairement bridé (20 requêtes/s par défaut, ralentissement automatique sur erreur 429) pour ne pas abuser d'une API gratuite. Au-delà d'environ 25 requêtes/s, l'API refuse.
- Le « temps de jeu » est un proxy du revenu, pas le revenu : la formule exacte d'Epic et la part de joueurs payeurs par île ne sont pas publiques.

## Tests

Hors ligne, sans clé ni réseau :

```bash
python -m unittest discover -s tests -v
```

## Organisation du code

| Fichier | Rôle |
|---|---|
| `fnbot/api.py` | Client de l'API Epic, limitation de débit adaptative, reprises |
| `fnbot/store.py` | Base SQLite : catalogue + métriques quotidiennes |
| `fnbot/collect.py` | Synchro du catalogue et des classements officiels, sélection des îles à relever, relevé parallèle |
| `fnbot/analyze.py` | Classements, lancements, taux de réussite, croissance, genres, mots-clés, repères |
| `fnbot/report.py` | Rapport Markdown + export JSON |
| `fnbot/history.py` | Sauvegarde / restauration de l'historique (versionnable) |
| `fnbot/design.py` | Choix des opportunités, prompt, appel à Claude |
| `fnbot/cli.py` | Commandes |
