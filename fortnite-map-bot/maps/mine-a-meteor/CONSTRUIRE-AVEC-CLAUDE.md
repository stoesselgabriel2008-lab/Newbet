# Faire construire MINE A METEOR par Claude, dans UEFN

Depuis la version 44.00 d'UEFN (5 décembre 2026), l'éditeur embarque un serveur MCP et un panneau « Unreal Assistant » dans lequel on peut faire tourner Claude Code. Claude agit alors directement sur le projet ouvert.

_Rédigé d'après la documentation d'Epic lue le 18 décembre 2026 ([agents externes dans Unreal Assistant](https://dev.epicgames.com/documentation/fortnite/run-external-ai-agents-in-the-unreal-assistant-panel-in-fortnite), [UEFN MCP](https://dev.epicgames.com/documentation/fortnite/uefn-mcp)). Je n'ai pas pu l'essayer : cette procédure n'est pas testée._

## Ce que Claude peut faire dans l'éditeur

| D'après la documentation d'Epic | Pour cette map |
|---|---|
| Lire, modifier et **compiler** les fichiers Verse | Installer les deux fichiers de `verse/`, corriger les erreurs de compilation jusqu'à ce que ça passe |
| Placer des devices créatifs et régler leurs propriétés `@editable` | Poser les Prop Manipulators, boutons, zones, téléporteurs, puis remplir `Sites` et `Plots` du device `meteor_game` |
| Créer et modifier des entités Scene Graph | Décor simple |
| Lancer, arrêter et inspecter une session de jeu, lire le journal | Vérifier que le coup de pioche est détecté, que la vente et la sauvegarde fonctionnent |

## Ce qui reste à faire à la main

La documentation ne mentionne ni la sculpture du terrain, ni la publication. Restent donc pour vous : le cratère et l'ambiance (terrain, ciel, lumières), le choix des props, la miniature, le titre et la publication, et surtout **jouer** pour juger si c'est amusant et régler l'équilibrage.

## Ce qu'il faut

- Un PC avec UEFN 44.00 ou plus récent et le projet de l'île ouvert.
- [Node.js](https://nodejs.org) installé.
- Un compte Claude donnant accès à Claude Code : l'agent tourne avec votre compte, à vos frais.
- Le serveur MCP actif : **Edit > Editor Preferences > Agentic Workflows > Model Context Protocol**. Il démarre normalement avec l'éditeur. Si cette section n'apparaît pas, la fonction n'est pas disponible sur votre compte : des créateurs ont signalé un accès bêta restreint sur des versions antérieures.

## Installation

Dans un terminal normal (pas en administrateur), avec le compte Windows qui lance UEFN :

```bash
npm install -g @agentclientprotocol/claude-agent-acp
```

Puis se connecter une fois :

```bash
claude-agent-acp --cli auth login
```

Ensuite, dans UEFN :

1. Fermer et rouvrir l'éditeur.
2. **Edit > Editor Preferences > General > Unreal Assistant**, déplier **External Agent**.
3. Choisir **Claude Code** dans la liste, cocher **Use External Agent**, puis **Allow**.
4. Ouvrir le panneau : **Window > Unreal Assistant**.

## Je ne trouve pas les réglages

0. **Ouvrez d'abord un projet.** L'écran d'accueil d'UEFN (Nouveau projet, Mes projets, Actualités…) n'a pas de menu de préférences : les réglages n'apparaissent qu'une fois l'éditeur ouvert sur une île. En français, le menu s'appelle **Modifier > Préférences de l'éditeur**.
1. **Utilisez la recherche des préférences.** Dans **Edit > Editor Preferences**, la fenêtre a un champ de recherche en haut. Tapez `External Agent`, puis `Model Context Protocol`, puis `Unreal Assistant`. C'est plus fiable que de parcourir les catégories.
2. **Rien ne s'affiche ?** UEFN n'est sans doute pas à jour : ces réglages n'existent que depuis la version 44.00 (5 décembre 2026). Fermez UEFN, laissez le lanceur Epic Games installer la mise à jour, rouvrez.
3. **Toujours rien après la mise à jour ?** La fonction n'est pas ouverte à votre compte. Le plan B reste valable : collez le code et les messages d'erreur dans Claude, qui les corrige, et placez les devices à la main en suivant la partie 7 de `DOSSIER.md`.
4. **Le réglage est là mais « Claude Code » est grisé** : l'adaptateur n'est pas trouvé. Refaites l'installation `npm` dans un terminal **non administrateur**, avec le compte Windows qui lance UEFN, puis redémarrez l'éditeur.

## Avant de le laisser agir

- Activez Unreal Revision Control et enregistrez un point de sauvegarde : c'est le seul moyen d'annuler proprement ce qu'un agent a fait.
- Commencez en mode **Plan** ou **Manual** (sélecteur de permissions du panneau) : Claude propose, vous validez. Passez à **Accept edits** quand vous avez vu qu'il fait ce qu'il faut.

## Les demandes, dans l'ordre

Passez le sélecteur de permissions du panneau de **Auto** à **Plan** pour la première demande : Claude présente ce qu'il va faire, vous validez. Dans le panneau, **Entrée** ajoute une ligne ; on envoie avec la flèche.

**1. Compiler le code**

Les deux fichiers sont téléchargeables directement depuis le dépôt public, Claude les récupère lui-même :

```
Télécharge ces deux fichiers Verse et ajoute-les au projet, dans son dossier Verse :
https://raw.githubusercontent.com/stoesselgabriel2008-lab/Newbet/claude/determined-newton-5lm69w/fortnite-map-bot/maps/mine-a-meteor/verse/meteor_save.verse
https://raw.githubusercontent.com/stoesselgabriel2008-lab/Newbet/claude/determined-newton-5lm69w/fortnite-map-bot/maps/mine-a-meteor/verse/meteor_game.verse

Ensuite compile le Verse du projet. Corrige les erreurs une par une jusqu'à ce que la compilation passe, sans changer la logique du jeu ni les valeurs d'équilibrage. Ne place encore aucun device dans le niveau. À la fin, liste chaque ligne que tu as modifiée et pourquoi.
```

**2. Le prototype (l'étape qui décide de tout)**

> Je veux vérifier qu'un coup de pioche sur un rocher déclenche `HarvestingEvent`. Place un rocher de galerie qui donne de la pierre, un Prop Manipulator dont la zone ne couvre que ce rocher, une prop sphère qui servira de boule de feu, un VFX Spawner et un Audio Player. Place aussi un Teleporter, une Mutator Zone, un Billboard et cinq Buttons pour une base. Place un device `meteor_game` et remplis `Sites[0]` et `Plots[0]` avec ces éléments, plus un HUD Message device pour `Toast`. Montre-moi le plan avant d'agir.

Lancez ensuite la session, tapez sur la météorite, puis :

> Lis le journal de la session. Le minerai est-il ajouté à chaque coup ? Si `HarvestingEvent` ne se déclenche pas, dis-moi quel réglage du Prop Manipulator ou de l'île l'empêche, puis essaie avec `DamagedEvent`.

**3. Une base complète**

> Aménage la base n° 1 d'après la partie 7 de DOSSIER.md : point d'arrivée, raffinerie bien visible au sol, mur de quatre boutons d'amélioration, bouton de renaissance, panneau. Ne touche pas au terrain.

**4. Passer à l'échelle** (une fois le cratère sculpté à la main)

> Voici les positions des 12 bases et des 18 sites d'impact : [liste]. Duplique la base n° 1 et le site n° 1 à ces positions, puis remplis les tableaux `Sites` et `Plots` de `meteor_game` dans le même ordre. Vérifie ensuite qu'aucune entrée n'est vide.

**5. Vérifier**

> Lance une session et contrôle dans le journal : chute des météorites toutes les 5 secondes, vente à la raffinerie, achat d'une amélioration, pluie de météores au bout de 4 minutes, sauvegarde rechargée après redémarrage de la session. Liste ce qui ne marche pas.

## Problèmes connus (signalés par Epic)

- **Coordonnées** : les outils Python comptent en XYZ, UEFN en « gauche, haut, avant ». Les positions données par l'agent peuvent être fausses : vérifiez à l'œil où il a posé les objets.
- Les appels d'outils peuvent figer l'éditeur quelques secondes.
- Le serveur MCP n'a pas d'authentification : tout programme local peut appeler les outils de l'éditeur. Ne laissez pas l'éditeur ouvert avec des logiciels dont vous n'êtes pas sûr.
- Pour démarrer ou arrêter le serveur, il faut fermer et rouvrir l'éditeur.
