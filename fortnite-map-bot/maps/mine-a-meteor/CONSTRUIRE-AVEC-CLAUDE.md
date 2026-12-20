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

Avant cette étape, enregistrez le projet (**Fichier > Tout enregistrer**) : c'est la première fois que Claude modifie le niveau.

```
Prépare un prototype pour tester le jeu avec un seul site d'impact et une seule base, regroupés près du point d'apparition des joueurs.
- Site d'impact : un rocher de la galerie qui donne de la pierre quand on le frappe à la pioche ; un Prop Manipulator dont la zone ne couvre que ce rocher (rocher récoltable, santé maximale) ; une petite sphère qui servira de boule de feu ; un VFX Spawner réglé sur un effet ponctuel ; un Audio Player.
- Base, à une vingtaine de mètres du rocher : un Teleporter (point d'arrivée) ; une Mutator Zone d'environ 3 × 3 m au sol (la raffinerie) ; un Billboard ; quatre Buttons alignés pour les améliorations et un cinquième pour la renaissance.
- Un HUD Message device, et un Player Spawn Pad s'il n'y en a pas.
- Un device meteor_game : remplis Sites[0] et Plots[0] avec ces éléments, Toast avec le HUD Message device. Les tableaux Tier1Props, Tier2Props et Tier3Props peuvent rester vides.
Montre-moi le plan avant d'agir, puis vérifie qu'aucun champ de meteor_game n'est resté vide et que le Verse compile toujours.
```

Lancez ensuite la session (vous pouvez le demander à Claude) et jouez :

1. Une météorite doit tomber près de vous dans les secondes qui suivent l'arrivée.
2. Frappez-la à la pioche : la ligne « Sac » en haut à gauche doit augmenter à chaque coup.
3. Entrez dans la zone de la raffinerie : la ligne « Pièces » doit augmenter, et le sac revenir à 0.
4. Achetez une amélioration avec un des boutons : son prix doit changer.

Si l'étape 2 échoue, le coup de pioche n'est pas détecté :

```
Le compteur « Sac » ne bouge pas quand je frappe la météorite. Vérifie les réglages du Prop Manipulator et de l'île qui empêchent HarvestingEvent de se déclencher. Si rien ne marche, branche aussi DamagedEvent sur la même fonction HitMeteor et recompile.
```

Si l'étape 3 échoue (sac vidé mais pièces inchangées), les sauvegardes ne prennent pas en compte les modifications :

```
Quand je vends, le sac se vide mais les pièces ne montent pas. Vérifie si, dans les blocs meteor_save: de meteor_game.verse, l'appel MakeMeteorSave<constructor>(Save) écrase les champs donnés avant lui. Si c'est le cas, remplace ce constructeur par une fonction qui copie la sauvegarde champ par champ avec les nouvelles valeurs, puis recompile.
```

**3. Une base complète**

> Aménage la base n° 1 d'après la partie 7 de DOSSIER.md : point d'arrivée, raffinerie bien visible au sol, mur de quatre boutons d'amélioration, bouton de renaissance, panneau. Ne touche pas au terrain.

**4. Passer à l'échelle** (une fois le cratère sculpté à la main)

> Voici les positions des 12 bases et des 18 sites d'impact : [liste]. Duplique la base n° 1 et le site n° 1 à ces positions, puis remplis les tableaux `Sites` et `Plots` de `meteor_game` dans le même ordre. Vérifie ensuite qu'aucune entrée n'est vide.

**5. Vérifier**

> Lance une session et contrôle dans le journal : chute des météorites toutes les 5 secondes, vente à la raffinerie, achat d'une amélioration, pluie de météores au bout de 4 minutes, sauvegarde rechargée après redémarrage de la session. Liste ce qui ne marche pas.

**6. Tout le reste, en une seule fois**

Une fois la map construite, cette demande laisse Claude ajouter seul toutes les fonctionnalités et la finition, sans s'arrêter pour demander. Gardez le mode **Auto** (pas « Bypass permissions »). Comptez plusieurs heures et une bonne part de votre quota Claude.

```
Tu as carte blanche, et je ne veux pas que tu t'arrêtes pour me demander mon avis : décide toi-même et va jusqu'au bout. Objectif : faire de MINE A METEOR la meilleure île tycoon possible, au niveau de celles qui dominent le classement Fortnite. Belle, fluide, simple à comprendre en dix secondes, sans bug, et qu'on ait envie d'y revenir tous les jours.

Ce que disent les données sur les leaders du genre (STEAL THE BRAINROT, GROW THE BRAINROT, SOUL LINK, MONSTER COLLECTION) : les joueurs y restent 2 à 3 heures par jour et plus de la moitié reviennent une semaine après. Ils ont tous une collection, une progression longue et visible, et d'autres joueurs autour. Les îles qui retombent en deux jours ont une bonne idée mais rien qui fasse revenir. Le dossier de conception détaille tout ça :
https://raw.githubusercontent.com/stoesselgabriel2008-lab/Newbet/claude/determined-newton-5lm69w/fortnite-map-bot/maps/mine-a-meteor/DOSSIER.md

Méthode :
1. Commence par lancer une session et vérifier dans le journal que le jeu démarre sans erreur. Puis mets-toi à la place d'un joueur qui arrive pour la première fois : écris ses 10 premières minutes, sa première heure et son retour le lendemain, et note tout ce qui pourrait le perdre, l'ennuyer ou le frustrer.
2. Dresse ta liste de fonctionnalités, classée par impact sur le temps de jeu et le retour des joueurs, et réalise-la en entier, dans l'ordre. Tu peux ajouter tout ce qui rend le jeu meilleur : modes, événements, objectifs, améliorations, décors, effets. Une fonctionnalité qui ne marche pas parfaitement ne reste pas : mieux vaut moins de choses qui fonctionnent que beaucoup de choses fragiles.
3. Tiens un journal de travail dans un fichier JOURNAL.md à la racine du projet : ce qui est fait, ce qui reste, les décisions prises. Si tu es interrompu, reprends à partir de ce fichier.

À inclure au minimum, en plus de tes propres idées :
- Paramètres de l'île de la partie 7 du dossier : 12 joueurs, pioche seule, pas de construction, pas de dégâts de chute, réapparition immédiate, boutons à 0,3 s. Les fissures de lave ne doivent pas blesser.
- Premiers pas guidés à l'écran, puis plus rien qui gêne un joueur qui a compris.
- Retour sonore et visuel à chaque coup, vente, achat, renaissance ; message clair quand le sac est plein.
- Météorites visibles de loin, repère spécial pour les rares.
- Collection exposée dans chaque base (socles et panneau « Collection 7/24 »).
- Classement du serveur au centre, et défis du jour sauvegardés.
- Pluie de météores spectaculaire (ciel, musique, compte à rebours).
- Envisage le vol de cœurs décrit dans la partie 10 du dossier : le vol est la mécanique de l'île n°1 du genre.
- Robustesse : déconnexion et retour, 13e joueur, deux joueurs sur la même météorite, aucun accès aux boutons d'une autre base.

Règles qui ne se discutent pas :
- Après chaque fonctionnalité : compile, sauvegarde. Si tu n'arrives pas à faire compiler une fonctionnalité, retire-la plutôt que de laisser le projet cassé.
- Vérifie les noms et signatures des API dans Fortnite.digest.verse plutôt que de les deviner. Relis les positions de tout ce que tu places : rien d'enterré, rien qui flotte.
- Ajoute des messages Print dans le journal sur chaque événement clé, pour diagnostiquer quand je teste.
- Sauvegarde des joueurs compatible : n'ajoute que des champs avec une valeur par défaut. Tu peux rééquilibrer si c'est mieux pour le jeu, mais explique pourquoi dans JOURNAL.md.
- Rien de payant, aucun tirage au sort contre de l'argent réel, rien qui récompense un joueur inactif, aucune marque ni personnage sous licence, aucune tenue imposée au joueur.
- Fluide à 12 joueurs : surveille la mémoire et le nombre d'éléments.
- Ne publie rien et ne touche qu'à ce projet.

À la fin, et seulement à la fin : ce qui est fait, ce que tu as retiré et pourquoi, et la liste complète des tests à faire en jeu, dans l'ordre, chacun en deux minutes maximum.
```

## Problèmes connus (signalés par Epic)

- **Coordonnées** : les outils Python comptent en XYZ, UEFN en « gauche, haut, avant ». Les positions données par l'agent peuvent être fausses : vérifiez à l'œil où il a posé les objets.
- Les appels d'outils peuvent figer l'éditeur quelques secondes.
- Le serveur MCP n'a pas d'authentification : tout programme local peut appeler les outils de l'éditeur. Ne laissez pas l'éditeur ouvert avec des logiciels dont vous n'êtes pas sûr.
- Pour démarrer ou arrêter le serveur, il faut fermer et rouvrir l'éditeur.
