# meteor_save.verse — progression sauvegardée et formules d'équilibrage.
#
# ⚠️ Écrit sans compilateur : attendez-vous à corriger quelques erreurs dans UEFN
# (Verse > Build Verse Code). Les signatures marquées « À VÉRIFIER » sont celles
# dont je suis le moins sûr.

using { /Fortnite.com/Devices }
using { /Verse.org/Simulation }
using { /Verse.org/Random }

# Données persistantes d'un joueur.
# Règles Verse : classe <final><persistable>, aucun champ `var`, et tout champ
# ajouté après publication doit avoir une valeur par défaut (sinon les sauvegardes cassent).
meteor_save<public> := class<final><persistable>:
    Version<public>:int = 1
    Coins<public>:int = 0
    TotalEarned<public>:int = 0
    PickLevel<public>:int = 0
    BagLevel<public>:int = 0
    LuckLevel<public>:int = 0
    RefineryLevel<public>:int = 0
    Rebirths<public>:int = 0
    # CoreCounts[i] = nombre de cœurs du type i déjà extraits : c'est la collection (le codex).
    CoreCounts<public>:[]int = array{}
    # Récompense quotidienne : numéro du dernier jour réclamé et série en cours.
    LastRewardDay<public>:int = 0
    Streak<public>:int = 0
    # Dernière présence (secondes depuis 1970), pour les gains hors ligne.
    LastSeen<public>:int = 0

# Une sauvegarde ne se modifie pas : on en fabrique une copie, en surchargeant les champs qui changent.
MakeMeteorSave<constructor>(Src:meteor_save)<transacts> := meteor_save:
    Version := Src.Version
    Coins := Src.Coins
    TotalEarned := Src.TotalEarned
    PickLevel := Src.PickLevel
    BagLevel := Src.BagLevel
    LuckLevel := Src.LuckLevel
    RefineryLevel := Src.RefineryLevel
    Rebirths := Src.Rebirths
    CoreCounts := Src.CoreCounts
    LastRewardDay := Src.LastRewardDay
    Streak := Src.Streak
    LastSeen := Src.LastSeen

# La table persistante (une entrée par joueur, conservée entre les sessions).
var MeteorSaves<public>:weak_map(player, meteor_save) = map{}

# Sauvegarde du joueur, créée au premier passage.
GetSave<public>(Player:player)<transacts>:meteor_save =
    if (Existing := MeteorSaves[Player]):
        Existing
    else:
        Fresh := meteor_save{}
        if (set MeteorSaves[Player] = Fresh) {}
        Fresh

PutSave<public>(Player:player, Save:meteor_save)<transacts>:void =
    if (set MeteorSaves[Player] = Save) {}

# ---------------------------------------------------------------------------
# Équilibrage. Tout est ici pour pouvoir régler le jeu sans toucher à la logique.
# Cibles : 1re amélioration en moins de 45 s, 1re renaissance vers 25-35 min,
# collection complète en plusieurs semaines.
# ---------------------------------------------------------------------------

ToInt<public>(X:float):int =
    if (R := Floor[X]) then R else 0

# Coût d'un niveau : Base x Croissance^Niveau.
LevelCost<public>(Base:float, Growth:float, Level:int):int =
    ToInt(Base * Pow(Growth, Level * 1.0))

# Minerai arraché par coup de pioche : 1, 2, 4, 7, 10, 14, 19, 25, 31, 38, 46…
PickPower<public>(Level:int):int =
    ToInt(1.0 + Level * 1.0 + 0.35 * Level * Level)

PickCost<public>(Level:int):int = LevelCost(15.0, 1.6, Level)

# Capacité du sac : 20, 40, 70, 110, 160, 220…
BagCapacity<public>(Level:int):int =
    20 + 15 * Level + 5 * Level * Level

BagCost<public>(Level:int):int = LevelCost(12.0, 1.65, Level)

# Chance (en %) qu'un cœur soit « radiant » : 3 % + 1,5 % par niveau, plafonnée à 35 %.
# Un cœur « prismatique » est dix fois plus rare qu'un radiant.
RadiantChance<public>(Level:int):float =
    Min(35.0, 3.0 + 1.5 * Level)

LuckCost<public>(Level:int):int = LevelCost(150.0, 1.9, Level)

# Multiplicateur de vente de la raffinerie : +15 % par niveau.
RefineryMultiplier<public>(Level:int):float =
    1.0 + 0.15 * Level

RefineryCost<public>(Level:int):int = LevelCost(60.0, 1.7, Level)

# Renaissance : remet pièces et niveaux à zéro contre +50 % de gains permanents. La collection est conservée.
RebirthMultiplier<public>(Rebirths:int):float =
    1.0 + 0.5 * Rebirths

RebirthCost<public>(Rebirths:int):int = LevelCost(50000.0, 4.0, Rebirths)

# Météorites : 8 paliers (0 = commune … 7 = cosmique), 3 variantes de cœur par palier
# (normal, radiant, prismatique) : 24 cœurs à collectionner.
MeteorTiers<public>:int = 8
CoreVariants<public>:int = 3

# Points de vie d'une météorite par palier.
MeteorHP<public>(Tier:int):int =
    Table:[]int = array{30, 120, 500, 2000, 9000, 40000, 180000, 800000}
    if (HP := Table[Tier]) then HP else 800000

# Valeur d'un point de minerai par palier.
OreValue<public>(Tier:int):int =
    Table:[]int = array{1, 2, 4, 8, 16, 34, 70, 150}
    if (V := Table[Tier]) then V else 150

# Prime versée à celui qui porte le coup final.
CoreBonus<public>(Tier:int):int =
    Table:[]int = array{10, 60, 400, 2500, 15000, 100000, 600000, 4000000}
    if (V := Table[Tier]) then V else 4000000

# Tirage du palier (pour mille) : 45 % / 25 % / 14 % / 8 % / 4,5 % / 2,3 % / 0,9 % / 0,3 %.
RollTier<public>():int =
    Roll := GetRandomInt(1, 1000)
    if (Roll <= 450) then 0
    else if (Roll <= 700) then 1
    else if (Roll <= 840) then 2
    else if (Roll <= 920) then 3
    else if (Roll <= 965) then 4
    else if (Roll <= 988) then 5
    else if (Roll <= 997) then 6
    else 7

# Un cœur est identifié par CoreId = Palier + MeteorTiers x Variante.
CoreIdOf<public>(Tier:int, Variant:int):int =
    Tier + MeteorTiers * Variant

CoreName<public>(CoreId:int):string =
    Names:[]string = array{"Fer stellaire", "Cuivre céleste", "Quartz lunaire", "Opale de comète", "Obsidienne solaire", "Cœur de nova", "Éclat de pulsar", "Fragment cosmique"}
    Suffixes:[]string = array{"", " radiant", " prismatique"}
    if (Tier := Mod[CoreId, MeteorTiers], Variant := Quotient[CoreId, MeteorTiers], Name := Names[Tier], Suffix := Suffixes[Variant]):
        "{Name}{Suffix}"
    else:
        "Cœur inconnu"

# Revenu passif (pièces par minute) d'un type de cœur possédé : la collection travaille pour le joueur.
CoreIncome<public>(CoreId:int):int =
    ByTier:[]int = array{2, 8, 30, 120, 500, 2000, 8000, 30000}
    ByVariant:[]int = array{1, 3, 10}
    if (Tier := Mod[CoreId, MeteorTiers], Variant := Quotient[CoreId, MeteorTiers], Base := ByTier[Tier], Mult := ByVariant[Variant]):
        Base * Mult
    else:
        0

# Revenu passif total : chaque type possédé rapporte, et les doublons ajoutent 10 % chacun (jusqu'à +100 %).
IncomePerMinute<public>(Counts:[]int):int =
    var Total:float = 0.0
    for (CoreId -> Count : Counts, Count > 0):
        Extra := Min(Count - 1, 10)
        set Total += CoreIncome(CoreId) * (1.0 + 0.1 * Extra)
    ToInt(Total)

# Nouveau tableau de collection avec un cœur de plus pour CoreId.
WithCore<public>(Counts:[]int, CoreId:int):[]int =
    Size := Max(Counts.Length, CoreId + 1)
    for (I := 0..Size - 1):
        Old := if (C := Counts[I]) then C else 0
        if (I = CoreId) then Old + 1 else Old

# Nombre de types de cœurs différents déjà trouvés.
CodexFound<public>(Counts:[]int):int =
    var Found:int = 0
    for (C : Counts, C > 0):
        set Found += 1
    Found

# 1234 -> « 1.2K », 3400000 -> « 3.4M ».
Short<public>(N:int):string =
    if (N >= 1000000, W := Quotient[N, 1000000], R := Mod[N, 1000000], F := Quotient[R, 100000]):
        "{W}.{F}M"
    else if (N >= 1000, W := Quotient[N, 1000], R := Mod[N, 1000], F := Quotient[R, 100]):
        "{W}.{F}K"
    else:
        "{N}"

# Heure réelle (UTC). GetSecondsSinceEpoch() vient du module /Verse.org/Verse, importé par défaut.
NowSeconds<public>():int =
    ToInt(GetSecondsSinceEpoch())

# Numéro du jour réel, pour la récompense quotidienne.
DayNumber<public>():int =
    ToInt(GetSecondsSinceEpoch() / 86400.0)
