# meteor_game.verse — boucle de jeu : météorites, minage, vente, collection et revenus,
# améliorations, renaissance, pluies de météores, bases des joueurs.
#
# ⚠️ Écrit sans compilateur : attendez-vous à corriger quelques erreurs dans UEFN.
# Les noms d'événements et de fonctions des devices ont été vérifiés dans la référence
# Verse d'Epic (décembre 2026), mais pas leurs paramètres exacts : les lignes marquées
# « À VÉRIFIER » sont celles dont je suis le moins sûr. En cas d'erreur, ouvrez
# Fortnite.digest.verse (Verse Explorer) et cherchez le nom du device.
#
# Mise en place : placez UN device « meteor_game » sur l'île, puis remplissez ses
# champs dans le panneau Détails (voir DOSSIER.md, partie 7).

using { /Fortnite.com/Devices }
using { /Fortnite.com/Playspaces }
using { /Fortnite.com/UI }
using { /Verse.org/Simulation }
using { /Verse.org/Random }
using { /Verse.org/Colors }
using { /UnrealEngine.com/Temporary/SpatialMath }
using { /UnrealEngine.com/Temporary/UI }

# Texte -> message affichable.
Msg<localizes>(Text:string):message = "{Text}"

# ---------------------------------------------------------------------------
# Éléments réglés dans l'éditeur
# ---------------------------------------------------------------------------

# Un point d'impact dans le cratère.
meteor_site<public> := class<concrete>:
    # Prop Manipulator dont la zone couvre le rocher « météorite » de ce site.
    # Réglages : rocher récoltable (donne des ressources), santé élevée, caché au départ.
    @editable Rock<public>:prop_manipulator_device = prop_manipulator_device{}
    # Prop « boule de feu » qui tombe du ciel (cachée au départ).
    @editable Fireball<public>:creative_prop = creative_prop{}
    # Explosion à l'impact et quand la météorite se brise.
    @editable ImpactVfx<public>:vfx_spawner_device = vfx_spawner_device{}
    @editable ImpactSound<public>:audio_player_device = audio_player_device{}

# La base d'un joueur, sur le bord du cratère.
player_plot<public> := class<concrete>:
    # Téléporteur d'arrivée dans la base.
    @editable Arrival<public>:teleporter_device = teleporter_device{}
    # Zone de la raffinerie : y entrer vend le contenu du sac.
    @editable SellZone<public>:mutator_zone_device = mutator_zone_device{}
    # Panneau au nom du propriétaire.
    @editable Sign<public>:billboard_device = billboard_device{}
    # Boutons d'amélioration, dans cet ordre : pioche, sac, chance, raffinerie.
    @editable UpgradeButtons<public>:[]button_device = array{}
    # Bouton de renaissance.
    @editable RebirthButton<public>:button_device = button_device{}
    # Décor qui apparaît quand la base grandit (palier 1, 2, 3).
    @editable Tier1Props<public>:[]creative_prop = array{}
    @editable Tier2Props<public>:[]creative_prop = array{}
    @editable Tier3Props<public>:[]creative_prop = array{}

# ---------------------------------------------------------------------------
# État en cours de partie (non sauvegardé)
# ---------------------------------------------------------------------------

site_state := class:
    var Active:logic = false
    var Tier:int = 0
    var HP:int = 0

plot_state := class:
    var MaybeOwner:?player = false

player_session := class:
    var Bag:int = 0          # minerai transporté
    var BagValue:int = 0     # valeur de ce minerai avant multiplicateurs
    var Vault:float = 0.0    # revenus de la collection en attente dans le coffre de la base
    var PlotIndex:int = -1
    CoinsText:text_block = text_block{DefaultTextColor := NamedColors.White}
    BagText:text_block = text_block{DefaultTextColor := NamedColors.White}
    VaultText:text_block = text_block{DefaultTextColor := NamedColors.White}
    EventText:text_block = text_block{DefaultTextColor := NamedColors.Yellow}

upgrade_kind := enum{Pick, Bag, Luck, Refinery}

# Relais d'événements : mémorisent l'indice du site, de la parcelle ou du bouton concerné.
site_listener := class:
    Game:meteor_game
    Index:int
    OnHarvest(Agent:agent):void = Game.HitMeteor(Agent, Index)

sell_listener := class:
    Game:meteor_game
    PlotIndex:int
    OnEnter(Agent:agent):void = Game.SellBag(Agent, PlotIndex)

upgrade_listener := class:
    Game:meteor_game
    PlotIndex:int
    Kind:upgrade_kind
    OnPress(Agent:agent):void = Game.BuyUpgrade(Agent, PlotIndex, Kind)

rebirth_listener := class:
    Game:meteor_game
    PlotIndex:int
    OnPress(Agent:agent):void = Game.Rebirth(Agent, PlotIndex)

# ---------------------------------------------------------------------------
# Le device principal
# ---------------------------------------------------------------------------

meteor_game<public> := class(creative_device):

    @editable Sites:[]meteor_site = array{}
    @editable Plots:[]player_plot = array{}
    # HUD Message device servant aux annonces (durée réglée par le code).
    @editable Toast:hud_message_device = hud_message_device{}
    @editable ShowerSiren:audio_player_device = audio_player_device{}

    # Rythme du jeu.
    @editable SecondsBetweenMeteors:float = 5.0
    @editable SecondsBetweenShowers:int = 240
    @editable ShowerDuration:int = 40
    @editable FallHeight:float = 6000.0   # en cm
    @editable FallSeconds:float = 2.0
    # Récompense quotidienne de base (multipliée par la série, jusqu'à x7).
    @editable DailyBaseReward:int = 250
    # Le coffre de la base se remplit tant qu'on joue, jusqu'à ce nombre de minutes de revenus :
    # il faut repasser à sa base pour le vider (c'est voulu : ça rythme la session).
    @editable VaultMinutes:float = 30.0
    # Gains hors ligne : part du revenu normal, et durée maximale prise en compte (en heures).
    @editable OfflineRate:float = 0.25
    @editable OfflineMaxHours:float = 4.0

    var States:[]site_state = array{}
    var PlotStates:[]plot_state = array{}
    var Sessions:[player]player_session = map{}
    var NextShowerIn:int = 0
    var ShowerActive:logic = false

    OnBegin<override>()<suspends>:void =
        set States = for (Site : Sites) { site_state{} }
        set PlotStates = for (Plot : Plots) { plot_state{} }
        for (I -> Site : Sites):
            Site.Rock.HideProps()
            Site.Fireball.Hide()
            Site.Rock.HarvestingEvent.Subscribe(site_listener{Game := Self, Index := I}.OnHarvest)
        for (I -> Plot : Plots):
            Plot.SellZone.AgentEntersEvent.Subscribe(sell_listener{Game := Self, PlotIndex := I}.OnEnter)
            Plot.RebirthButton.InteractedWithEvent.Subscribe(rebirth_listener{Game := Self, PlotIndex := I}.OnPress)
            Kinds:[]upgrade_kind = array{upgrade_kind.Pick, upgrade_kind.Bag, upgrade_kind.Luck, upgrade_kind.Refinery}
            for (K -> Button : Plot.UpgradeButtons, Kind := Kinds[K]):
                Button.InteractedWithEvent.Subscribe(upgrade_listener{Game := Self, PlotIndex := I, Kind := Kind}.OnPress)
            HideAll(Plot.Tier1Props)
            HideAll(Plot.Tier2Props)
            HideAll(Plot.Tier3Props)
        Playspace := GetPlayspace()
        for (Player : Playspace.GetPlayers()):
            OnPlayerAdded(Player)
        Playspace.PlayerAddedEvent().Subscribe(OnPlayerAdded)
        Playspace.PlayerRemovedEvent().Subscribe(OnPlayerRemoved)
        spawn{MeteorLoop()}
        spawn{ShowerLoop()}
        spawn{IncomeLoop()}

    # ------------------------------------------------------------ joueurs

    OnPlayerAdded(Player:player):void =
        Session := player_session{}
        if (set Sessions[Player] = Session) {}
        # première parcelle libre
        for (I -> PlotState : PlotStates, Session.PlotIndex < 0, not PlotState.MaybeOwner?):
            set PlotState.MaybeOwner = option{Player}
            set Session.PlotIndex = I
        if (Plot := Plots[Session.PlotIndex]):
            Plot.Arrival.Teleport(Player)
            Plot.Sign.SetText(Msg("Base de mineur n° {Session.PlotIndex + 1}"))
        AddHud(Player, Session)
        GiveOfflineIncome(Player, Session)
        GiveDailyReward(Player)
        Refresh(Player)
        # La toute première météorite tombe vite : le joueur doit comprendre le jeu en 30 secondes.
        spawn{WelcomeMeteor()}

    OnPlayerRemoved(Player:player):void =
        if (Session := Sessions[Player]):
            if (PlotState := PlotStates[Session.PlotIndex], Plot := Plots[Session.PlotIndex]):
                set PlotState.MaybeOwner = false
                HideAll(Plot.Tier1Props)
                HideAll(Plot.Tier2Props)
                HideAll(Plot.Tier3Props)
        # Retire le joueur de la table des sessions.
        var Kept:[player]player_session = map{}
        for (Other -> OtherSession : Sessions, Other <> Player):
            if (set Kept[Other] = OtherSession) {}
        set Sessions = Kept

    WelcomeMeteor()<suspends>:void =
        Sleep(4.0)
        SpawnRandomMeteor(0, 0)

    # « Ton coffre s'est rempli pendant ton absence » : la première raison de revenir le lendemain.
    GiveOfflineIncome(Player:player, Session:player_session):void =
        Save := GetSave(Player)
        Now := NowSeconds()
        Rate := IncomePerMinute(Save.CoreCounts) * RebirthMultiplier(Save.Rebirths)
        if (Save.LastSeen > 0, Rate > 0.0):
            # « x 1.0 » convertit l'entier en nombre à virgule avant la division.
            AwayMinutes := Min((Now - Save.LastSeen) * 1.0 / 60.0, OfflineMaxHours * 60.0)
            Earned := AwayMinutes * Rate * OfflineRate
            if (Earned >= 1.0):
                set Session.Vault += Earned
                Notify(Player, "Pendant ton absence, ta collection a rapporté {Short(ToCoins(Earned))} pièces. Passe à ta base !")
        Stamped := meteor_save:
            LastSeen := Now
            MakeMeteorSave<constructor>(Save)
        PutSave(Player, Stamped)

    # Toutes les 10 secondes, la collection de chaque joueur présent remplit son coffre.
    IncomeLoop()<suspends>:void =
        var Tick:int = 0
        loop:
            Sleep(10.0)
            set Tick += 1
            for (Player -> Session : Sessions):
                Save := GetSave(Player)
                Rate := IncomePerMinute(Save.CoreCounts) * RebirthMultiplier(Save.Rebirths)
                # Plafonné à VaultMinutes de revenus, sans jamais rogner ce qui y est déjà (gains hors ligne).
                set Session.Vault = Max(Session.Vault, Min(Session.Vault + Rate / 6.0, Rate * VaultMinutes))
                Session.VaultText.SetText(Msg("Coffre : {Short(ToCoins(Session.Vault))}   (+{Short(ToCoins(Rate))}/min)"))
                # Une fois par minute, on note l'heure : c'est la base du calcul des gains hors ligne.
                if (Mod[Tick, 6] = 0):
                    Stamped := meteor_save:
                        LastSeen := NowSeconds()
                        MakeMeteorSave<constructor>(Save)
                    PutSave(Player, Stamped)

    GiveDailyReward(Player:player):void =
        Save := GetSave(Player)
        Today := DayNumber()
        if (Today > Save.LastRewardDay):
            NewStreak := if (Today = Save.LastRewardDay + 1) then Min(Save.Streak + 1, 7) else 1
            Reward := ToCoins(DailyBaseReward * NewStreak * RebirthMultiplier(Save.Rebirths))
            NewSave := meteor_save:
                Coins := Save.Coins + Reward
                LastRewardDay := Today
                Streak := NewStreak
                MakeMeteorSave<constructor>(Save)
            PutSave(Player, NewSave)
            Notify(Player, "Jour {NewStreak}/7 : +{Short(Reward)} pièces. Reviens demain pour plus !")

    # ------------------------------------------------------------ météorites

    MeteorLoop()<suspends>:void =
        loop:
            Sleep(SecondsBetweenMeteors)
            if (not ShowerActive?):
                SpawnRandomMeteor(-1, 0)

    # ForcedTier < 0 : palier tiré au sort. Bonus : paliers ajoutés (pluies).
    SpawnRandomMeteor(ForcedTier:int, Bonus:int):void =
        Free := for (I -> State : States, not State.Active?) { I }
        if (Free.Length > 0, Index := Free[GetRandomInt(0, Free.Length - 1)]):
            Rolled := if (ForcedTier >= 0) then ForcedTier else RollTier()
            spawn{DropMeteor(Index, Min(Rolled + Bonus, MeteorTiers - 1))}

    DropMeteor(Index:int, Tier:int)<suspends>:void =
        if (Site := Sites[Index], State := States[Index]):
            set State.Active = true
            set State.Tier = Tier
            set State.HP = MeteorHP(Tier)
            Target := Site.Rock.GetTransform().Translation
            Sky := Target + vector3{X := 0.0, Y := 0.0, Z := FallHeight}
            if (Site.Fireball.TeleportTo[Sky, IdentityRotation()]) {}
            Site.Fireball.Show()
            Site.Fireball.MoveTo(Target, IdentityRotation(), FallSeconds)
            Site.Fireball.Hide()
            Site.ImpactVfx.Restart()      # relance l'effet (réglez le VFX Spawner sur un effet « burst »)
            Site.ImpactSound.Play()
            Site.Rock.RestoreHealth()
            Site.Rock.RestockResources()
            Site.Rock.ShowProps()

    # Un coup de pioche sur la météorite d'un site.
    HitMeteor(Agent:agent, Index:int):void =
        if (Player := player[Agent], Site := Sites[Index], State := States[Index], State.Active?, Session := Sessions[Player]):
            Save := GetSave(Player)
            Room := BagCapacity(Save.BagLevel) - Session.Bag
            if (Room <= 0):
                Notify(Player, "Sac plein ! Retourne à ta raffinerie pour vendre.")
            else:
                Damage := Min(PickPower(Save.PickLevel), State.HP)
                Gained := Min(Damage, Room)
                set Session.Bag += Gained
                set Session.BagValue += Gained * OreValue(State.Tier)
                set State.HP -= Damage
                if (State.HP <= 0):
                    BreakMeteor(Player, Index)
                else:
                    # Le rocher ne doit pas se casser tout seul : c'est le code qui décide.
                    Site.Rock.RestoreHealth()
                    Site.Rock.RestockResources()
                Refresh(Player)

    # Le coup final : la météorite disparaît, le joueur gagne un cœur pour son codex.
    BreakMeteor(Player:player, Index:int):void =
        if (Site := Sites[Index], State := States[Index]):
            set State.Active = false
            Site.Rock.HideProps()
            Site.ImpactVfx.Restart()
            Save := GetSave(Player)
            # Variante du cœur : 0 normal, 1 radiant, 2 prismatique (dix fois plus rare que radiant).
            Roll := GetRandomFloat(0.0, 100.0)
            Chance := RadiantChance(Save.LuckLevel)
            Variant:int = if (Roll < Chance / 10.0) then 2 else if (Roll < Chance) then 1 else 0
            CoreId := CoreIdOf(State.Tier, Variant)
            # En Verse une comparaison réussit ou échoue : on la convertit en logic avec if/then/else.
            IsNew:logic = if (Count := Save.CoreCounts[CoreId], Count > 0) then false else true
            VariantBonus:float = if (Variant = 2) then 25.0 else if (Variant = 1) then 5.0 else 1.0
            Bonus := ToCoins(CoreBonus(State.Tier) * RebirthMultiplier(Save.Rebirths) * VariantBonus)
            NewSave := meteor_save:
                Coins := Save.Coins + Bonus
                TotalEarned := Save.TotalEarned + Bonus
                CoreCounts := WithCore(Save.CoreCounts, CoreId)
                MakeMeteorSave<constructor>(Save)
            PutSave(Player, NewSave)
            if (IsNew?):
                Notify(Player, "NOUVEAU au codex : {CoreName(CoreId)} ! +{Short(Bonus)}")
            else:
                Notify(Player, "{CoreName(CoreId)} +{Short(Bonus)}")
            # Les trouvailles rares sont annoncées à tout le serveur : ça donne envie aux autres.
            if (State.Tier >= 5 or Variant = 2):
                Toast.Show(Msg("Un joueur vient de briser une météorite rarissime !"), ?DisplayTime := 4.0)  # À VÉRIFIER : surcharge « tous les joueurs »

    # ------------------------------------------------------------ pluie de météores

    ShowerLoop()<suspends>:void =
        loop:
            set NextShowerIn = SecondsBetweenShowers
            loop:
                if (NextShowerIn <= 0):
                    break
                RefreshEventText("Pluie de météores dans {NextShowerIn} s")
                Sleep(1.0)
                set NextShowerIn -= 1
            set ShowerActive = true
            ShowerSiren.Play()
            Toast.Show(Msg("PLUIE DE MÉTÉORES ! Tous au cratère !"), ?DisplayTime := 5.0)
            var Left:int = ShowerDuration
            # Une météorite garantie de haut palier ouvre la pluie : tout le monde converge.
            SpawnRandomMeteor(5, 0)
            loop:
                if (Left <= 0):
                    break
                RefreshEventText("PLUIE EN COURS : {Left} s")
                SpawnRandomMeteor(-1, 1)
                Sleep(2.0)
                set Left -= 2
            set ShowerActive = false

    # ------------------------------------------------------------ vente, améliorations, renaissance

    # Entrer dans sa raffinerie vend le sac et vide le coffre. Seul le propriétaire y a droit.
    SellBag(Agent:agent, PlotIndex:int):void =
        if (Player := player[Agent], Session := Sessions[Player]):
            if (Session.PlotIndex <> PlotIndex):
                Notify(Player, "Ce n'est pas ta base : ta raffinerie est la n° {Session.PlotIndex + 1}.")
            else if (Session.Bag > 0 or Session.Vault >= 1.0):
                Save := GetSave(Player)
                Sold := ToCoins(Session.BagValue * RefineryMultiplier(Save.RefineryLevel) * RebirthMultiplier(Save.Rebirths))
                Collected := ToCoins(Session.Vault)
                set Session.Bag = 0
                set Session.BagValue = 0
                set Session.Vault = 0.0
                NewSave := meteor_save:
                    Coins := Save.Coins + Sold + Collected
                    TotalEarned := Save.TotalEarned + Sold + Collected
                    MakeMeteorSave<constructor>(Save)
                PutSave(Player, NewSave)
                Notify(Player, "Minerai : +{Short(Sold)}   Coffre : +{Short(Collected)}")
                Refresh(Player)

    BuyUpgrade(Agent:agent, PlotIndex:int, Kind:upgrade_kind):void =
        if (Player := player[Agent], Session := Sessions[Player], Session.PlotIndex = PlotIndex):
            Save := GetSave(Player)
            Cost := case (Kind):
                upgrade_kind.Pick => PickCost(Save.PickLevel)
                upgrade_kind.Bag => BagCost(Save.BagLevel)
                upgrade_kind.Luck => LuckCost(Save.LuckLevel)
                upgrade_kind.Refinery => RefineryCost(Save.RefineryLevel)
            if (Save.Coins < Cost):
                Notify(Player, "Il te manque {Short(Cost - Save.Coins)} pièces.")
            else:
                NewSave := case (Kind):
                    upgrade_kind.Pick => meteor_save:
                        Coins := Save.Coins - Cost
                        PickLevel := Save.PickLevel + 1
                        MakeMeteorSave<constructor>(Save)
                    upgrade_kind.Bag => meteor_save:
                        Coins := Save.Coins - Cost
                        BagLevel := Save.BagLevel + 1
                        MakeMeteorSave<constructor>(Save)
                    upgrade_kind.Luck => meteor_save:
                        Coins := Save.Coins - Cost
                        LuckLevel := Save.LuckLevel + 1
                        MakeMeteorSave<constructor>(Save)
                    upgrade_kind.Refinery => meteor_save:
                        Coins := Save.Coins - Cost
                        RefineryLevel := Save.RefineryLevel + 1
                        MakeMeteorSave<constructor>(Save)
                PutSave(Player, NewSave)
                Refresh(Player)

    Rebirth(Agent:agent, PlotIndex:int):void =
        if (Player := player[Agent], Session := Sessions[Player], Session.PlotIndex = PlotIndex):
            Save := GetSave(Player)
            Cost := RebirthCost(Save.Rebirths)
            if (Save.Coins < Cost):
                Notify(Player, "Renaissance : il te faut {Short(Cost)} pièces.")
            else:
                # On garde le codex, la série quotidienne et le total gagné ; le reste repart de zéro.
                NewSave := meteor_save:
                    Coins := 0
                    PickLevel := 0
                    BagLevel := 0
                    LuckLevel := 0
                    RefineryLevel := 0
                    Rebirths := Save.Rebirths + 1
                    MakeMeteorSave<constructor>(Save)
                PutSave(Player, NewSave)
                set Session.Bag = 0
                set Session.BagValue = 0
                Notify(Player, "RENAISSANCE {Save.Rebirths + 1} ! Tous tes gains sont multipliés.")
                Refresh(Player)

    # ------------------------------------------------------------ affichage

    # Quatre lignes de texte en haut à gauche de l'écran.
    AddHud(Player:player, Session:player_session):void =
        if (PlayerUI := GetPlayerUI[Player]):
            Hud := canvas:
                Slots := array:
                    HudLine(0, Session.CoinsText)
                    HudLine(1, Session.BagText)
                    HudLine(2, Session.VaultText)
                    HudLine(3, Session.EventText)
            PlayerUI.AddWidget(Hud)

    HudLine(Row:int, Content:widget):canvas_slot =
        canvas_slot:
            Anchors := anchors{Minimum := vector2{X := 0.0, Y := 0.0}, Maximum := vector2{X := 0.0, Y := 0.0}}
            Offsets := margin{Left := 40.0, Top := 220.0 + 44.0 * Row, Right := 0.0, Bottom := 0.0}
            Alignment := vector2{X := 0.0, Y := 0.0}
            SizeToContent := true
            Widget := Content

    # Met à jour le HUD, les prix sur les boutons et le décor de la base du joueur.
    Refresh(Player:player):void =
        if (Session := Sessions[Player]):
            Save := GetSave(Player)
            Session.CoinsText.SetText(Msg("Pièces : {Short(Save.Coins)}   Renaissances : {Save.Rebirths}"))
            Session.BagText.SetText(Msg("Sac : {Session.Bag}/{BagCapacity(Save.BagLevel)}   Collection : {CodexFound(Save.CoreCounts)}/{MeteorTiers * CoreVariants}"))
            Rate := IncomePerMinute(Save.CoreCounts) * RebirthMultiplier(Save.Rebirths)
            Session.VaultText.SetText(Msg("Coffre : {Short(ToCoins(Session.Vault))}   (+{Short(ToCoins(Rate))}/min)"))
            if (Plot := Plots[Session.PlotIndex]):
                Labels:[]string = array{
                    "Pioche niv. {Save.PickLevel + 1} — {Short(PickCost(Save.PickLevel))}",
                    "Sac niv. {Save.BagLevel + 1} — {Short(BagCost(Save.BagLevel))}",
                    "Chance niv. {Save.LuckLevel + 1} — {Short(LuckCost(Save.LuckLevel))}",
                    "Raffinerie niv. {Save.RefineryLevel + 1} — {Short(RefineryCost(Save.RefineryLevel))}"}
                for (K -> Button : Plot.UpgradeButtons, Label := Labels[K]):
                    Button.SetInteractionText(Msg(Label))
                Plot.RebirthButton.SetInteractionText(Msg("Renaissance — {Short(RebirthCost(Save.Rebirths))}"))
                # La base grandit à vue d'œil : c'est ce que le joueur montre aux autres.
                Levels := Save.PickLevel + Save.BagLevel + Save.LuckLevel + Save.RefineryLevel
                Found := CodexFound(Save.CoreCounts)
                if (Levels >= 6 or Found >= 4):
                    ShowAll(Plot.Tier1Props)
                if (Levels >= 18 or Found >= 10):
                    ShowAll(Plot.Tier2Props)
                if (Save.Rebirths >= 1 or Found >= 16):
                    ShowAll(Plot.Tier3Props)

    RefreshEventText(Text:string):void =
        for (Player -> Session : Sessions):
            Session.EventText.SetText(Msg(Text))

    Notify(Player:player, Text:string):void =
        Toast.Show(Player, Msg(Text), ?DisplayTime := 2.5)   # À VÉRIFIER : surcharge (Agent, Message, ?DisplayTime)

    ToCoins(X:float):int =
        if (R := Floor[X]) then R else 0

    ShowAll(Props:[]creative_prop):void =
        for (Prop : Props):
            Prop.Show()

    HideAll(Props:[]creative_prop):void =
        for (Prop : Props):
            Prop.Hide()
