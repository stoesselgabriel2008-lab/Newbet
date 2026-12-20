# MINE A METEOR — dossier de conception

_Première map conçue à partir du rapport de tendances du 11 au 17 décembre 2026 (`reports/latest.md`). Tous les chiffres viennent de l'API publique d'Epic. Les titres d'îles cités servent de preuves d'audience : rien n'en est repris._

## En une minute

- **Le jeu** : des météorites s'écrasent dans un cratère. On court les miner à la pioche, on rapporte le minerai à sa base, on améliore son équipement, et chaque météorite brisée livre un cœur à collectionner qui rapporte ensuite des pièces tout seul.
- **Pourquoi ce genre** : Simulation & Tycoon pèse 22 % du temps de jeu de tout Fortnite créatif avec seulement 8 656 îles au catalogue (le genre Shooter en a 132 829 pour 34 %). C'est le genre où les joueurs restent le plus longtemps : 77 minutes par joueur, 33 % de rétention à 7 jours.
- **Pourquoi ce thème** : 576 îles du genre ont été publiées cette semaine, surtout sur les mêmes thèmes (œufs, animaux, « steal »). Le thème météorite compte 46 îles en tout au catalogue, aucune active, aucune publiée cette semaine. « Mine a Meteor » n'existe pas.
- **Ce qui est livré** : ce dossier, et le code Verse des systèmes de jeu (`verse/`, 690 lignes). La map elle-même reste à construire dans UEFN ; une bonne partie peut être confiée à Claude dans l'éditeur (voir `CONSTRUIRE-AVEC-CLAUDE.md`).
- **Les chances, sans fard** : 1,9 % des premières îles d'un créateur dépassent 1 000 joueurs sur leur meilleur jour, 0,3 % dépassent 10 000. Ce dossier vise à mettre toutes les chances du bon côté, pas à promettre un top 10.

## 1. Pitch

**Titre de travail : MINE A METEOR.** « Le ciel tombe. Mine-le avant les autres. »

Pour les joueurs de simulateurs et de tycoons : sessions longues, progression visible, collection. Le titre dit quoi faire, la première météorite tombe devant le joueur dans les dix secondes, et il sait jouer sans lire une ligne.

Pourquoi maintenant : les verbes « taper pour récolter » montent dans les publications récentes (« chop » ×14,6, « dig » ×7,8, « drill » ×6,0 par rapport au catalogue) alors que le thème spatial n'est exploité que par des îles « throw into space ». Le terrain est libre, mais il ne le restera pas.

## 2. Ce que disent les données

### Le genre le plus rentable par joueur

| Genre officiel | Part du temps de jeu | Îles au catalogue | Minutes par joueur | Rétention J1 | Rétention J7 |
|---|---|---|---|---|---|
| Shooter | 34 % | 132 829 | 27 | 30 % | 17 % |
| **Simulation & Tycoon** | **22 %** | **8 656** | **77** | **41 %** | **33 %** |
| Battle Royale | 15 % | 31 320 | 26 | 27 % | 15 % |
| Party & Mini Games | 11 % | 21 173 | 32 | 26 % | 14 % |

Les paiements d'engagement d'Epic rémunèrent d'abord le temps de jeu actif. Un joueur de tycoon « vaut » donc près de trois joueurs de shooter.

### Deux régimes dans le même genre

C'est l'enseignement principal. Les îles du genre se séparent en deux familles aux destins opposés.

| | Îles « flash » | Îles qui durent |
|---|---|---|
| Exemples relevés | Steal a PC, Steal a Dumpling, +1 Heat a Knife, CLEAN THE OCEAN! | STEAL THE BRAINROT, GROW THE BRAINROT, SOUL LINK, MONSTER COLLECTION, Miner Tycoon 2 |
| Minutes par joueur | 15 à 40 | 100 à 230 |
| Rétention J1 | 4 à 21 % | 50 à 69 % |
| Rétention J7 | 0 à 2 % | 39 à 67 % |
| Trajectoire | pic en 48 h, puis chute (Steal a Dumpling : 140 000 joueurs le 13/12, 8 000 le 17/12) | audience stable sur des semaines |
| Qui les publie | des studios qui sortent une île tous les quelques jours | des îles installées depuis des mois |

L'île typique du genre à plus de 1 000 joueurs par jour est du type flash : 34 minutes par joueur, 16 % de J1, 3 % de J7. Les très bons chiffres du genre viennent d'une poignée d'îles qui durent.

**Constats** (mesurés) :

1. Les îles qui durent gardent leurs joueurs 3 à 6 fois plus longtemps que les îles flash, et leur taux de favoris est souvent bas (5 à 17 pour 1 000 joueurs chez quatre des cinq îles citées) : on y revient par habitude, pas par marque-page.
2. Les îles flash ont un titre « verbe + objet » immédiatement compréhensible et un fort trafic de lancement, mais rien qui fasse revenir.
3. Un tycoon de minage existe et retient très bien : Miner Tycoon 2 garde ses joueurs 231 minutes avec 39 % de J7, mais n'attire que 2 000 joueurs par jour. La mécanique tient, l'accroche manque.
4. Les nouvelles îles du genre captent 2 % de son temps de jeu : le genre est dominé par les installés (le n°1 pèse 32 % à lui seul).

**Hypothèses** (je n'ai pas joué à ces îles, je n'en connais que le titre, les tags et les chiffres) :

- Ce qui retient : une collection d'objets rares et une progression longue (leurs titres parlent de collection, de croissance, de tycoon), exposées dans une base personnelle, avec un revenu passif à venir encaisser, des paliers de renaissance et la présence des autres joueurs.
- Ce qui attire : une promesse lisible en trois secondes dans le titre et la miniature.

**La thèse de cette map** : prendre l'accroche des îles flash (titre verbe + objet, spectacle immédiat) et la greffer sur le squelette des îles qui durent (collection, revenu de base, renaissance). Un débutant ne peut pas gagner la course au trafic de lancement contre des studios ; il peut en revanche garder les joueurs qu'il obtient.

## 3. Concept et différenciation

Un cratère au centre, douze bases de mineurs sur le pourtour. Toutes les cinq secondes, une boule de feu tombe du ciel et laisse une météorite. Chaque coup de pioche arrache du minerai ; le dernier coup libère un **cœur**, pièce de collection. Le minerai se vend à la raffinerie de sa base. Les cœurs s'accumulent dans la collection et font tourner un revenu passif, à venir encaisser à la base.

Toutes les quatre minutes, la sirène retentit : **pluie de météores** pendant 40 secondes, avec une météorite rare garantie. Tout le serveur converge au même endroit. C'est le moment fort, celui qu'on attend et qu'on raconte.

Reconnaissable en trois secondes : une boule de feu qui tombe, un joueur qui tape dessus, des chiffres qui montent.

**En quoi ce n'est la copie d'aucune île listée** :

- Aucune île active n'exploite le thème (46 îles « meteor » au catalogue, zéro au-dessus de 200 joueurs par jour).
- La ressource est **partagée et éphémère** : les météorites tombent pour tout le monde et on se les dispute. Les leaders du genre reposent sur l'achat d'objets, pas sur une course à une ressource commune.
- L'événement de serveur cadencé (la pluie) n'apparaît dans aucun titre du rapport.
- Titre, noms des cœurs, agencement et textes sont originaux. Vérifié dans le catalogue complet : « mine a meteor », « meteor miners », « meteor shower » et « falling star » ne correspondent à aucun titre existant.

## 4. Boucle de jeu

**Les 30 premières secondes.** Le joueur arrive dans sa base, face au cratère. Quatre secondes plus tard, une petite météorite s'écrase tout près : c'est codé (`WelcomeMeteor`). Il tape, les chiffres montent, la météorite éclate, un cœur apparaît dans sa collection. Il a compris.

**La boucle d'une minute.** Repérer une chute → courir → miner → sac plein → rentrer à la base → vendre → acheter une amélioration → repartir. Le sac est volontairement petit au début : il impose l'aller-retour, donc le passage devant les boutons d'amélioration.

**La boucle de session (20 à 60 minutes).** Monter la pioche pour s'attaquer aux paliers supérieurs, attendre la prochaine pluie (le compte à rebours est toujours à l'écran), compléter la collection, vider le coffre de la base quand il est plein (30 minutes de revenus au maximum), atteindre la première renaissance.

**La boucle sur plusieurs jours.**

- Le coffre se remplit pendant l'absence (25 % du revenu, 4 heures au plus) : message d'accueil « ta collection a rapporté X ».
- Récompense quotidienne croissante sur 7 jours.
- 24 cœurs à trouver, dont 8 prismatiques très rares.
- Renaissances successives : +50 % de gains à chaque fois, base qui s'agrandit à vue d'œil.

## 5. Progression et économie

Une seule monnaie, les **pièces**. Deux sources : le minerai vendu, le revenu de la collection. Tout est sauvegardé (pièces, niveaux, collection, renaissances, série quotidienne).

### Les 10 premiers niveaux

| Niveau | Pioche : minerai par coup | Coût | Sac : capacité | Coût | Raffinerie : prix de vente | Coût | Chance : cœur radiant | Coût |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 15 | 20 | 12 | ×1,00 | 60 | 3,0 % | 150 |
| 1 | 2 | 24 | 40 | 19 | ×1,15 | 102 | 4,5 % | 285 |
| 2 | 4 | 38 | 70 | 32 | ×1,30 | 173 | 6,0 % | 541 |
| 3 | 7 | 61 | 110 | 53 | ×1,45 | 294 | 7,5 % | 1,0 k |
| 4 | 10 | 98 | 160 | 88 | ×1,60 | 501 | 9,0 % | 2,0 k |
| 5 | 14 | 157 | 220 | 146 | ×1,75 | 851 | 10,5 % | 3,7 k |
| 6 | 19 | 251 | 290 | 242 | ×1,90 | 1,4 k | 12,0 % | 7,1 k |
| 7 | 25 | 402 | 370 | 399 | ×2,05 | 2,5 k | 13,5 % | 13,4 k |
| 8 | 31 | 644 | 460 | 659 | ×2,20 | 4,2 k | 15,0 % | 25,5 k |
| 9 | 38 | 1,0 k | 560 | 1,1 k | ×2,35 | 7,1 k | 16,5 % | 48,4 k |
| 10 | 46 | 1,6 k | 670 | 1,8 k | ×2,50 | 12,1 k | 18,0 % | 92,0 k |

Les niveaux n'ont pas de plafond : les coûts croissent plus vite que les gains, c'est ce qui rend la renaissance désirable.

### Les météorites et leurs cœurs

| Palier | Cœur | Fréquence | Points de vie | Valeur du minerai | Vente d'une météorite entière | Prime du coup final | Revenu passif par minute (normal / radiant / prismatique) |
|---|---|---|---|---|---|---|---|
| 0 | Fer stellaire | 45 % | 30 | 1 | 30 | 10 | 2 / 6 / 20 |
| 1 | Cuivre céleste | 25 % | 120 | 2 | 240 | 60 | 8 / 24 / 80 |
| 2 | Quartz lunaire | 14 % | 500 | 4 | 2,0 k | 400 | 30 / 90 / 300 |
| 3 | Opale de comète | 8 % | 2,0 k | 8 | 16 k | 2,5 k | 120 / 360 / 1,2 k |
| 4 | Obsidienne solaire | 4,5 % | 9,0 k | 16 | 144 k | 15 k | 500 / 1,5 k / 5,0 k |
| 5 | Cœur de nova | 2,3 % | 40 k | 34 | 1,4 M | 100 k | 2,0 k / 6,0 k / 20 k |
| 6 | Éclat de pulsar | 0,9 % | 180 k | 70 | 12,6 M | 600 k | 8,0 k / 24 k / 80 k |
| 7 | Fragment cosmique | 0,3 % | 800 k | 150 | 120 M | 4,0 M | 30 k / 90 k / 300 k |

Un cœur radiant vaut 5 fois la prime, un prismatique 25 fois ; le prismatique est dix fois plus rare que le radiant. Chaque doublon ajoute 10 % au revenu de son type, jusqu'à +100 %. Les gros paliers ont trop de points de vie pour un joueur seul en début de partie : plusieurs mineurs s'y mettent, chacun garde ce qu'il arrache, le coup final décide du cœur. C'est la tension du jeu.

**Renaissance** : 50 k, puis 200 k, 800 k, 3,2 M, 12,8 M pièces. Pièces et niveaux repartent de zéro, la collection reste, tous les gains sont multipliés par 1,5 puis 2, 2,5…

**Cibles de rythme** : première amélioration en moins de 45 secondes, première renaissance entre 25 et 35 minutes. Ces valeurs sont un point de départ calculé, pas un équilibrage validé : elles se règlent en jouant, dans `verse/meteor_save.verse`, sans toucher à la logique.

## 6. Rétention

| Indicateur | Île flash du genre | Médiane du top 1000 | Médiane du top 100 | **Objectif V1** | Îles qui durent |
|---|---|---|---|---|---|
| Minutes par joueur | 15 à 40 | 28,5 | 30,6 | **≥ 40** | 100 à 230 |
| Rétention J1 | 4 à 21 % | 23 % | 31 % | **≥ 25 %** | 50 à 69 % |
| Rétention J7 | 0 à 2 % | 9 % | 17 % | **≥ 10 %** | 39 à 67 % |

Ce qui fait revenir à J1 : le coffre rempli pendant l'absence, la récompense quotidienne, une collection commencée (« 5/24 »). À J7 : la série de 7 jours, les cœurs prismatiques, la prochaine renaissance, la base qui grandit.

Ce qui retient dans la session : le compte à rebours de la pluie toujours visible, les annonces de trouvailles rares à tout le serveur, le prix de la prochaine amélioration affiché sur chaque bouton.

Rien de tout cela ne récompense l'inactivité : le coffre se remplit mais il faut se déplacer pour l'encaisser, il est plafonné, et l'essentiel des gains vient du minage. Une île qui paie les joueurs à ne rien faire s'expose aux sanctions d'Epic et ne génère de toute façon pas de temps de jeu **actif**.

## 7. Plan de construction UEFN

### Agencement

```
                    B1    B2    B3
                B12                 B4
                    . - ~ ~ ~ - .
             B11  /   o   o   o   \   B5        B = base de joueur (12)
                 |  o   o  O  o  o |            o = site d'impact (18)
             B10  \   o   o   o   /   B6        O = centre du cratère
                    ' - ~ ~ ~ - '
                 B9                 B7
                    B8
```

- Cratère : cuvette d'environ 90 m de diamètre, sculptée dans le terrain, sol sombre, quelques braises. 18 sites d'impact répartis sur trois couronnes.
- Bases : 12 plateformes à environ 60 m du centre, tournées vers le cratère. Chacune contient le point d'arrivée, la raffinerie (zone au sol bien visible), un mur de 4 boutons d'amélioration, le bouton de renaissance, le panneau du propriétaire, et le décor des trois paliers de base.
- Ciel nocturne étoilé : les boules de feu se voient de partout.
- 12 joueurs par serveur au maximum (autant que de bases).

### Devices

| Device | Nombre | Réglages clés |
|---|---|---|
| `meteor_game` (Verse) | 1 | Remplir `Sites` (18 entrées) et `Plots` (12 entrées), brancher `Toast` et `ShowerSiren` |
| Prop Manipulator | 18 | Zone couvrant uniquement le rocher du site ; rocher récoltable ; santé maximale ; caché au départ |
| Rocher (prop de galerie donnant de la pierre) | 18 | Un par site, à l'intérieur de la zone du Prop Manipulator |
| Prop « boule de feu » | 18 | Sphère rocheuse avec effet de feu attaché ; cachée au départ |
| VFX Spawner | 18 | Effet d'explosion ponctuel (« burst »), désactivé au départ |
| Audio Player | 19 | 18 sons d'impact spatialisés + 1 sirène audible par tous |
| Teleporter | 12 | Un par base, sans destination, visible : sert de point d'arrivée |
| Mutator Zone | 12 | Zone de la raffinerie, environ 3 × 3 m, sans effet sur le joueur |
| Billboard | 12 | Panneau de la base |
| Button | 60 | 4 améliorations + 1 renaissance par base ; temps d'interaction 0,3 s |
| HUD Message | 1 | Destinataire : joueur déclencheur ; police lisible |
| Player Spawn Pad | 12 | N'importe où : le code téléporte chaque joueur dans sa base |

Réglages de l'île : pioche seule (aucune arme), dégâts de chute désactivés, construction désactivée, réapparition immédiate, 12 joueurs, partie sans fin de manche.

### Ordre de construction

1. **Prototype d'une heure avant tout le reste** : un rocher, un Prop Manipulator, le device Verse avec un seul site et une seule base. Question à trancher : le coup de pioche déclenche-t-il bien `HarvestingEvent` ? Tout le jeu repose là-dessus. Si l'événement ne se déclenche pas avec les réglages de dégâts de l'environnement choisis, essayez `DamagedEvent`, et en dernier recours un bouton d'interaction posé sur la météorite (moins plaisant, mais sûr).
2. Compiler les deux fichiers Verse et corriger les erreurs (voir partie 8).
3. Terrain : cratère, anneau des bases, ciel.
4. Une base complète, testée de bout en bout, puis dupliquée onze fois.
5. Les 18 sites d'impact.
6. Test à plusieurs (au moins 3 comptes) : dispute des météorites, pluie, vente, renaissance, déconnexion et retour le lendemain.
7. Équilibrage : chronométrer la première amélioration et la première renaissance.
8. Miniature, titre, description, puis publication.

**Temps pour un débutant** : 30 à 45 heures. Prise en main d'UEFN une dizaine d'heures, terrain et bases 8 à 10, branchement des devices 6, compilation et débogage du Verse 6 à 10, tests et équilibrage 4, visuels de publication 3.

## 8. Code Verse

Deux fichiers dans `verse/`, à déposer dans le dossier Verse du projet UEFN :

| Fichier | Contenu |
|---|---|
| `meteor_save.verse` | Sauvegarde persistante du joueur, toutes les formules et tables d'équilibrage, noms et revenus des cœurs, horloge réelle |
| `meteor_game.verse` | Le device : chute des météorites, minage, vente, coffre et gains hors ligne, améliorations, renaissance, pluies, attribution des bases, affichage |

**État du code, précisément** :

- **Il compile** (20 décembre 2026, UEFN 44.00, 0 erreur, 0 avertissement). Une seule correction a été nécessaire : dans un bloc `meteor_save:`, les champs modifiés doivent être écrits avant l'appel `MakeMeteorSave<constructor>(Save)` (erreur 3690). Les deux surcharges de `hud_message_device.Show` marquées « À VÉRIFIER » existent bien.
- **Il n'a pas encore tourné en jeu.** Le point à vérifier en premier : qu'un champ donné avant l'appel au constructeur n'est pas écrasé par la copie de la sauvegarde. Si c'était le cas, les pièces n'augmenteraient jamais. Le test est simple : vendre du minerai et regarder si le compteur de pièces monte.
- Vérifié dans la référence Verse d'Epic : l'existence de `HarvestingEvent`, `DamagedEvent`, `HideProps`, `ShowProps`, `RestoreHealth`, `RestockResources` (Prop Manipulator), `InteractedWithEvent` et `SetInteractionText` (Button), `AgentEntersEvent` (Mutator Zone), `Restart` (VFX Spawner), les champs de `canvas_slot`, les règles des classes persistantes, `GetSecondsSinceEpoch`.
- En cas d'erreur, le plus simple est de faire tourner Claude Code dans UEFN, qui compile et corrige lui-même (voir `CONSTRUIRE-AVEC-CLAUDE.md`).

**Limite à connaître** : une classe persistante ne se modifie plus librement après publication. On peut ajouter des champs avec valeur par défaut, jamais en retirer ni en changer le type, sous peine d'effacer les sauvegardes de tous les joueurs.

## 9. Découvrabilité

**Titres** (tous absents du catalogue au 18/12/2026) :

1. MINE A METEOR
2. METEOR MINERS
3. MINE THE METEOR SHOWER
4. METEOR RUSH TYCOON
5. CATCH A FALLING STAR

Le premier suit la forme « verbe + objet » des lancements à fort trafic. Les titres du top 100 font 21 caractères et 3 mots en médiane ; 55 % sont tout en majuscules.

**Tags** : `simulator`, `tycoon`, `collection`, `casual`. La combinaison `simulator + tycoon` est celle des leaders ; `collection` est un tag peu utilisé (1 946 îles au catalogue) dont la part de marché a gagné 10 % sur la semaine.

**Miniature** : une énorme météorite en feu, une seconde avant l'impact, au premier plan ; un personnage de dos ou de trois quarts, pioche levée ; un cœur cristallin lumineux qui dépasse de la roche ; ciel nocturne, couleurs saturées, orange contre bleu. Trois mots au plus. La miniature doit montrer ce qu'on fait vraiment dans le jeu : une image trompeuse est retirée par Epic.

**Description** : « Les météorites tombent. Mine-les avant les autres, vends ton minerai, améliore ta pioche et collectionne les 24 cœurs. Pluie de météores toutes les 4 minutes. Ta progression est sauvegardée. »

## 10. Lancement et itération

**Avant de publier** : progression sauvegardée et rechargée sur deux comptes ; aucun moyen de gagner sans jouer ; aucune tenue personnalisée imposée au joueur (exclu des paiements depuis le 5 décembre 2026) ; aucune marque, musique ou personnage tiers ; miniature et titre fidèles au jeu ; conditions du programme remplies (18 ans, 20 $ dépensés dans Fortnite sur 12 mois).

**À mesurer pendant 72 heures** (portail créateur d'Epic, puis `python -m fnbot island <code>`) :

| Indicateur | Bon signe | À corriger | Ce qu'on corrige |
|---|---|---|---|
| Joueurs par jour à J3 | ≥ 1 000 (atteint par 8 % des lancements du genre) | < 100 | Miniature et titre : c'est le taux de clic |
| Minutes par joueur | ≥ 40 | < 15 | Les 5 premières minutes : rythme des chutes, coût de la première amélioration |
| Rétention J1 | ≥ 25 % | < 10 % | Gains hors ligne, récompense quotidienne, message d'accueil |
| Favoris pour 1 000 joueurs | ≥ 35 (médiane des îles actives) | < 15 | Lisibilité de l'objectif à long terme |

**Décider à J7** :

- Minutes par joueur ≥ 40 et J1 ≥ 25 % : le jeu retient. Investir dans le trafic (nouvelle miniature, mise à jour hebdomadaire, événement) et lancer la V1.1.
- Bon trafic mais rétention faible : c'est une île flash. Approfondir la collection avant toute chose.
- Ni trafic ni rétention après deux miniatures et une mise à jour : garder le code, changer de thème. Les systèmes (sauvegarde, collection, revenu, renaissance) se réutilisent tels quels.

**V1.1, si la V1 retient** : le vol de cœurs. Les cœurs les plus rares sont exposés sur des socles dans la base ; un rival peut en emporter un quand le bouclier de la base est tombé (60 secondes de bouclier après chaque passage du propriétaire), et doit le ramener chez lui sans se faire éliminer à la pioche. Les données montrent que la pression des autres joueurs prolonge les sessions, mais aussi qu'elle ne suffit pas sans collection : d'où l'ordre.

## 11. Risques et chances réelles

**Les chances.** Sur les 4 520 îles publiées cette semaine, 4,1 % ont dépassé 1 000 joueurs sur leur meilleur jour et 0,5 % ont dépassé 10 000. Pour une première île : 1,9 % et 0,3 %. Dans le genre Simulation & Tycoon : 8,3 % et 0,5 %. Les créateurs qui ont déjà 5 à 19 îles réussissent trois fois plus souvent que les débutants : l'expérience compte, et la première île est d'abord un apprentissage.

**Le plafond.** Entrer dans le top 100 demande 1,16 million de minutes jouées par jour, soit environ 13 000 joueurs quotidiens au minimum. Le top 1000 commence à 60 000 minutes par jour : avec 40 minutes par joueur, cela fait 1 500 joueurs quotidiens. C'est l'objectif réaliste d'une première île réussie.

**Ce qui peut mal tourner** :

- Le coup de pioche ne déclenche pas l'événement attendu : d'où le prototype d'une heure en premier.
- Le thème n'attire pas. Zéro île active sur le thème, c'est un terrain libre ou un terrain sans demande : seule la mise en ligne le dira.
- Des studios reprennent l'idée en quelques jours si elle marche. La défense, c'est la profondeur de la collection et le rythme des mises à jour.
- Les règles d'Epic changent souvent : relire les [Fortnite Developer Rules](https://legal.epicgames.com/fortnite/developer-rules) et les [conditions des paiements d'engagement](https://dev.epicgames.com/documentation/en-us/fortnite/engagement-payout-in-fortnite-creative) avant de publier.
