#nullable disable
using System;
using System.Collections.Generic;
using System.Linq;

namespace ArenaMapPort.Client
{
    /// <summary>The two native ambient parent buses of the master mixer (<c>AmbientOutVolume</c> and
    /// <c>AmbientInVolume</c>). EFT's LocalGame resets both to -80 dB; the imported ambience opens the ones its
    /// groups feed (see <see cref="AmbientBusLease"/>).</summary>
    internal enum AmbientBus
    {
        /// <summary>Exterior ambience: <c>AmbientOut/CommonAmbOutEffects</c> and the <c>CommonAmbOutBypass</c> group.</summary>
        Out = 0,
        /// <summary>Interior ambience: <c>AmbientIn/CommonAmbInEffects</c>.</summary>
        In = 1,
    }

    /// <summary>Where one imported <c>AmbientSoundPlayerGroup</c> sends its players, found by the name of the
    /// GameObject that carries the group component.</summary>
    internal sealed class AmbientGroupRoute
    {
        internal string GroupName { get; }
        /// <summary><c>AudioMixer.FindMatchingGroups</c> path of the native mixer group.</summary>
        internal string MixerPath { get; }
        /// <summary>Exact name the single match must have.</summary>
        internal string MixerName { get; }
        /// <summary>The parent bus this group's sound travels through (the bypass group is an AmbientOut family bus).</summary>
        internal AmbientBus Bus { get; }
        /// <summary>How many players the source scene lists in this group (the contract's <c>states.groups.&lt;name&gt;.players</c>).</summary>
        internal int Members { get; }
        /// <summary>The one group the diagnostic MapAmbience pulse and the reverb reroute address.</summary>
        internal bool Effects { get; }
        /// <summary>EFT permanently mutes the original Returns/Reverb group behind this mixer, so the group is moved to the
        /// compatible ambient effects bus while the native room controller is active (docs/progress/room-reverb.md).</summary>
        internal bool ReverbReroute { get; }

        internal AmbientGroupRoute(string groupName, string mixerPath, string mixerName, AmbientBus bus, int members,
            bool effects = false, bool reverbReroute = false)
        {
            if (string.IsNullOrEmpty(groupName) || string.IsNullOrEmpty(mixerPath) || string.IsNullOrEmpty(mixerName) ||
                !mixerPath.EndsWith(mixerName, StringComparison.Ordinal) || members <= 0)
                throw new ArgumentException("Ambient group route needs a group name, a mixer path ending in the mixer name and members");
            if (reverbReroute && !effects) throw new ArgumentException("Only the effects group can be rerouted to the reverb bus");
            GroupName = groupName; MixerPath = mixerPath; MixerName = mixerName; Bus = bus; Members = members;
            Effects = effects; ReverbReroute = reverbReroute;
        }
    }

    /// <summary>What the client expects of one map's imported ambient graph and where it sends the sound.</summary>
    internal sealed class AmbientAudioProfile
    {
        internal string MapKey { get; }
        /// <summary>Name used in logs and config descriptions.</summary>
        internal string DisplayName { get; }
        /// <summary>The inactive root the importer authors in the Scripts scene (contract <c>audio.root</c>).</summary>
        internal string RootName { get; }
        /// <summary>Every <c>BaseAmbientSoundPlayer</c> under the root, with its <c>AudioSource</c>.</summary>
        internal int Players { get; }
        /// <summary>Players the driver starts (enabled and active under the root). Equals <see cref="Players"/> minus
        /// <see cref="InactivePlayers"/>.</summary>
        internal int ActivePlayers { get; }
        /// <summary>The groups' member lists also hold the players that stay inactive under an inactive ancestor (the
        /// contract's <c>group_coverage</c> "all_players" together with a non-empty <c>inactive_players</c>; Bowl, 2026-10-18).
        /// The driver starts only the active members. false = the lists hold exactly the active players (Equator).</summary>
        internal bool GroupsListInactivePlayers { get; }
        /// <summary>Total of the groups' member lists (the contract's <c>states.grouped_players</c>).</summary>
        internal int GroupedPlayers => GroupsListInactivePlayers ? Players : ActivePlayers;
        internal int Groups { get; }
        /// <summary><c>AmbientSplineEmitterController</c> components (Bay5's shoreline).</summary>
        internal int Controllers { get; }
        /// <summary>One <c>AmbientPlayerSplineMappedEmitter</c> and a stock <c>SoundAmbientZoneCalculator</c> (Bay5 harbor).</summary>
        internal bool HasShoreline { get; }
        /// <summary>The graph holds <c>SeasonAmbientSoundPlayer</c>s: wait for the season controller and follow its status.</summary>
        internal bool UsesSeasons { get; }
        /// <summary>The bundle keeps the source scene's activation states (importer schema 2): the groups define which players
        /// start, in group order, and the inactive and looping players are pinned exactly. Bay5 (schema 1) starts every
        /// player in hierarchy order.</summary>
        internal bool OriginalActivation { get; }
        /// <summary>Players that exist in the graph but stay inactive under an inactive ancestor, as in the source scene.</summary>
        internal IReadOnlyList<string> InactivePlayers { get; }
        /// <summary>The only players whose <c>AudioSource.loop</c> is set (strict activation contract only).</summary>
        internal IReadOnlyList<string> LoopPlayers { get; }
        /// <summary>One per <c>AmbientSoundPlayerGroup</c>, in source order (the contract's <c>group_mixers</c>).</summary>
        internal IReadOnlyList<AmbientGroupRoute> Routes { get; }
        /// <summary>Players of the <c>SeasonAmbientSoundPlayer</c> kind (the contract's <c>players.SeasonAmbientSoundPlayer</c>). The strict
        /// original-activation check of the driver demands exactly this many and no other season or loop-kind player: Equator, AirPit and
        /// Bowl author plain random players only (0), Iceberg 22. Bay5's graph does not use the strict check and keeps 0 here.</summary>
        internal int SeasonKindPlayers { get; }
        /// <summary>Players of the <c>LoopAmbientSoundPlayer</c> kind (the contract's <c>players.LoopAmbientSoundPlayer</c>, 30 on Iceberg: 20 neon
        /// lamps, six more interior loops including the projector, three exterior loops and the water emitter's). Not the same as <see cref="LoopPlayers"/>, the players
        /// whose <c>AudioSource.loop</c> the source scene sets (Equator's electricity hum).</summary>
        internal int LoopKindPlayers { get; }

        /// <summary>The parent buses the driver must hold neutral while the graph lives, in first-use order.</summary>
        internal IReadOnlyList<AmbientBus> Buses => Routes.Select(r => r.Bus).Distinct().ToArray();
        internal AmbientGroupRoute EffectsRoute => Routes.Single(r => r.Effects);

        internal AmbientAudioProfile(string mapKey, string displayName, string rootName, int players, int activePlayers,
            int controllers, bool hasShoreline, bool usesSeasons, bool originalActivation,
            string[] inactivePlayers, string[] loopPlayers, AmbientGroupRoute[] routes, bool groupsListInactivePlayers = false,
            int seasonKindPlayers = 0, int loopKindPlayers = 0)
        {
            if (routes == null || routes.Length == 0 || routes.Count(r => r.Effects) != 1 ||
                routes.Select(r => r.GroupName).Distinct().Count() != routes.Length)
                throw new ArgumentException("A profile needs uniquely named routes and exactly one effects route");
            inactivePlayers = inactivePlayers ?? Array.Empty<string>();
            loopPlayers = loopPlayers ?? Array.Empty<string>();
            if (players <= 0 || activePlayers <= 0 || players - activePlayers != inactivePlayers.Length ||
                routes.Sum(r => r.Members) != (groupsListInactivePlayers ? players : activePlayers) ||
                (groupsListInactivePlayers && (!originalActivation || inactivePlayers.Length == 0)) ||
                controllers < 0 || (!originalActivation && (inactivePlayers.Length != 0 || loopPlayers.Length != 0)) ||
                seasonKindPlayers < 0 || loopKindPlayers < 0 || seasonKindPlayers + loopKindPlayers > players ||
                (seasonKindPlayers > 0 && !usesSeasons) || (!originalActivation && (seasonKindPlayers != 0 || loopKindPlayers != 0)))
                throw new ArgumentException("Inconsistent ambient player census for " + mapKey);
            MapKey = mapKey; DisplayName = displayName; RootName = rootName;
            Players = players; ActivePlayers = activePlayers; GroupsListInactivePlayers = groupsListInactivePlayers;
            Groups = routes.Length; Controllers = controllers;
            HasShoreline = hasShoreline; UsesSeasons = usesSeasons; OriginalActivation = originalActivation;
            InactivePlayers = inactivePlayers; LoopPlayers = loopPlayers; Routes = routes;
            SeasonKindPlayers = seasonKindPlayers; LoopKindPlayers = loopKindPlayers;
        }

        /// <summary>Index into <see cref="Routes"/> of the group carried by a GameObject of this name, or -1.</summary>
        internal int IndexOfGroup(string groupName)
        {
            for (int i = 0; i < Routes.Count; i++)
                if (Routes[i].GroupName == groupName) return i;
            return -1;
        }
    }

    /// <summary>
    /// The per-map table of the imported-ambience driver (<see cref="Bay5AmbientAudio"/>): root name, graph census, which
    /// Bay5- or Equator-only steps apply, and the group name to mixer/bus routing. Pure data (no Unity, EFT or BepInEx
    /// types), so the xunit project links this file and pins it against the extraction contracts
    /// (<c>tools/extract/native_contracts/&lt;stem&gt;.json</c>, key <c>audio</c>); a map missing here simply has no
    /// imported ambience and the driver returns before it binds or starts anything. The same names appear in the Editor
    /// importer (<c>Bay5AudioImporter</c>), which cannot reference this assembly, and a test compares them.
    ///
    /// Equator: one interior group on AmbientIn, original activation (two inactive dogs, one looping electricity hum),
    /// reverb reroute. Bay5: harbor graph with seasonal players, a stock shoreline and a bypass water group on the
    /// AmbientOut family. AirPit (2026-10-12): 26 plain players in an exterior group (AmbientOut, 4 far sources) and an
    /// interior group (AmbientIn, 22 sources); both buses stay open all raid (no room crossfade yet), the interior group
    /// takes the same reverb reroute as Equator because EFT mutes the CommonAmbInEffects original return.
    /// Bowl (PLAN-BOWL item 9, 2026-10-18; contract native_contracts/bowl.json audio block): 33 players, four of them
    /// inactive under an inactive ancestor as in the source scene (29 start), an interior group (AmbientIn, 15 sources)
    /// listed first as the contract's group_mixers do, and an exterior group (AmbientOut, 18 sources); unlike Equator the
    /// source groups list ALL 33 players, the four inactive ones included (group_coverage "all_players",
    /// <see cref="AmbientAudioProfile.GroupsListInactivePlayers"/>), so the member counts add up to 33 and the driver
    /// starts the 29 active members only. The interior group takes the Equator/AirPit reverb reroute. The pinned forced-mixer player metal_rigging (level111:557) is routed like
    /// its group by the importer and needs no client row.
    /// Iceberg (PLAN-ICEBERG item 12, 2026-10-30; contract native_contracts/iceberg.json audio block): 104 players of all three exporter kinds
    /// (52 random, 22 season, 30 loop), three of them inactive (river, river (2), sparks (2)), four groups in source order: the interior
    /// CommonAmbientInGroup (AmbientIn, 46, effects and reverb reroute), LampsAmbientInGroup (AmbientIn, 20 neon-lamp loops on the same interior
    /// mixer, no reroute: the reroute is an effects-route property and the lamp hum stays dry), CommonAmbientOutGroup (AmbientOut, 37) and the
    /// shoreline-style AmbientSplineEmitterWaterGroup (the bypass bus, 1). Like Bowl the groups list all 104 players. The kind counts (22 season,
    /// 30 loop: 20 neon lamps, 6 interior loops including the projector, 3 exterior loops and the water emitter's) are what the strict
    /// original-activation check of the driver accepts; the released maps keep 0.
    /// Autoservice (PLAN-AUTOSERVICE item 4, 2026-11-08, in the table since item 12, 2026-11-11; contract native_contracts/autoservice.json audio block, level112):
    /// 38 exported players (22 random and 16 season; the nine water_drops are season players), none inactive, two groups in
    /// source order: CommonAmbientInGroup (AmbientIn, 18, effects and reverb reroute) and CommonAmbientOutGroup (AmbientOut, 20). The source Sound scene
    /// has 42 players; four never reach the graph (contract states.dropped_players): the three Winter-only SeasonLoopAmbientSoundPlayers
    /// (indoor_winds_winter) and the ungrouped inactive player of the spline chain. So the strict driver check keeps rejecting every season-loop
    /// player (it accepts the three exporter kinds only) and needs no count for the dropped class. The four far_fight players force Arena's
    /// CommonAmbOutBypass in the source and are routed like their group here (states.forced_mixer_players, importer marker mixerPolicy "group").
    /// Yard (PLAN-YARD item 6, 2026-11-20; contract native_contracts/yard.json audio block, level163): in the table since item 15, 2026-11-21. 50 exported players
    /// (26 random, 22 season with the keys Spring, SpringEarly, Summer, Autumn and AutumnLate and none for Winter, 2 loop: fridge and electricity, both minDistance 0), two
    /// groups in source order: CommonAmbientOutGroup (AmbientOut, 31) and CommonAmbientInGroup (AmbientIn, 5, effects and reverb reroute). Like Equator and
    /// unlike Bowl and Iceberg the groups list exactly the 36 active players (group_coverage "active_players"): 14 players sit under an inactive ancestor and are in no
    /// group (GroupsListInactivePlayers false). The kind counts (22 season, 2 loop) are what the strict original-activation check of the driver accepts; no
    /// source AudioSource has Loop set (the two loop-kind players set it in Awake), so LoopPlayers stays empty. Nothing is dropped, nothing forces a mixer.
    /// Prison (release 1.0.0 Phase A, 2026-11-28; contract native_contracts/prison.json audio block, level205): a STAGED profile, see <see cref="Staged"/>. 52 exported players
    /// (34 random, 17 season, 1 loop: the water loop of the spline chain), 50 of them active and 2 inactive (metal_squeak (1), indoor_wind (5)) and in no group (group_coverage
    /// "active_players", GroupsListInactivePlayers false, as Yard's and Equator's), in three groups in source order: CommonAmbientOutGroup (AmbientOut, 29),
    /// AmbientSplineEmitterWaterGroup (CommonAmbOutBypass, 1) and CommonAmbientInGroup (AmbientIn, 20, effects and reverb reroute). The spline chain is Iceberg's shape and ACTIVE (one
    /// AmbientSplineEmitterController, one AmbientPlayerSplineMappedEmitter, 79 control points), hence Controllers 1 and HasShoreline true. The four <c>water_drops</c> drips author
    /// minDistance 0 (random one-shot players, pinned in the contract). Two <c>far_fireworks</c> season players carry the Winter key only. No source AudioSource has Loop set
    /// (the loop-kind player sets it in Awake), nothing is dropped, nothing forces a mixer, no clip is silent.
    /// Railway Station (release 1.0.0 Phase A, 2026-11-28; contract native_contracts/railwaystation.json audio block, level266): a STAGED profile, see <see cref="Staged"/>. 43 exported
    /// players, all plain random players (no season, no loop kind), all active and enabled, in ONE group in source order: CommonAmbientInGroup (AmbientIn, 43, effects and reverb
    /// reroute). There is no exterior group, so the AmbientOut bus is never opened (the far sources far_dogs1, far_misc and train_far use the interior bus as Arena authors them).
    /// No source AudioSource has Loop set, no player authors minDistance 0, nothing is dropped, nothing forces a mixer, no clip is silent: the first map that needs none of the
    /// exporter's reviewed states.
    /// </summary>
    internal static class AmbientAudioProfiles
    {
        internal const string OutVolumeParameter = "AmbientOutVolume";
        internal const string InVolumeParameter = "AmbientInVolume";

        static readonly AmbientAudioProfile[] Table =
        {
            new AmbientAudioProfile("arena_equator", "Equator", "ArenaMapPort_EquatorNativeAudio",
                players: 25, activePlayers: 23, controllers: 0, hasShoreline: false, usesSeasons: false, originalActivation: true,
                inactivePlayers: new[] { "far_dogs1", "far_dogs2" }, loopPlayers: new[] { "electricity" },
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 23, effects: true, reverbReroute: true),
                }),
            new AmbientAudioProfile("arena_bay5", "Bay5", "ArenaMapPort_Bay5NativeAudio",
                players: 24, activePlayers: 24, controllers: 1, hasShoreline: true, usesSeasons: true, originalActivation: false,
                inactivePlayers: null, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("AmbientPlayersGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 23, effects: true),
                    new AmbientGroupRoute("AmbientSplineEmitterWaterGroup", "CommonAmbOutBypass", "CommonAmbOutBypass",
                        AmbientBus.Out, members: 1),
                }),
            new AmbientAudioProfile("arena_airpit", "AirPit", "ArenaMapPort_AirPitNativeAudio",
                players: 26, activePlayers: 26, controllers: 0, hasShoreline: false, usesSeasons: false, originalActivation: true,
                inactivePlayers: null, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 4),
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 22, effects: true, reverbReroute: true),
                }),
            // Bowl: PLAN-BOWL item 9, mirrors tools/extract/native_contracts/bowl.json "audio" (schema 2, level111): group
            // members 15 + 18 = grouped_players 33 = all players (coverage "all_players"), 29 of them active.
            new AmbientAudioProfile("arena_bowl", "Bowl", "ArenaMapPort_BowlNativeAudio",
                players: 33, activePlayers: 29, controllers: 0, hasShoreline: false, usesSeasons: false, originalActivation: true,
                inactivePlayers: new[] { "cracles (2)", "water_drops (4)", "water_drops (1)", "water_drops" }, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 15, effects: true, reverbReroute: true),
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 18),
                },
                groupsListInactivePlayers: true),
            // Iceberg: PLAN-ICEBERG item 12, mirrors tools/extract/native_contracts/iceberg.json "audio" (schema 2, level259): group members
            // 46 + 20 + 37 + 1 = grouped_players 104 = all players (coverage "all_players"), 101 of them active (river, river (2) and sparks (2)
            // sit under an inactive ancestor). No AudioSource of the source has Loop set (the 30 loop-kind players switch it on in Awake), so
            // loopPlayers is empty. The two interior groups share CommonAmbInEffects and one AmbientIn lease.
            new AmbientAudioProfile("arena_iceberg", "Iceberg", "ArenaMapPort_IcebergNativeAudio",
                players: 104, activePlayers: 101, controllers: 1, hasShoreline: true, usesSeasons: true, originalActivation: true,
                inactivePlayers: new[] { "river (2)", "river", "sparks (2)" }, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 46, effects: true, reverbReroute: true),
                    new AmbientGroupRoute("LampsAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 20),
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 37),
                    new AmbientGroupRoute("AmbientSplineEmitterWaterGroup", "CommonAmbOutBypass", "CommonAmbOutBypass",
                        AmbientBus.Out, members: 1),
                },
                groupsListInactivePlayers: true, seasonKindPlayers: 22, loopKindPlayers: 30),
            // Autoservice: PLAN-AUTOSERVICE item 4 (staged), moved into the table by the lock-step promotion (item 12, 2026-11-11). Mirrors
            // tools/extract/native_contracts/autoservice.json "audio" (schema 2, level112): 22 random + 16 season players = 38 = group members
            // 18 + 20 (coverage "all_players"; no player is inactive, so no member list holds inactive players), no source AudioSource has Loop
            // set, no controllers, no shoreline (the spline chain is dropped).
            new AmbientAudioProfile("arena_autoservice", "AutoService", "ArenaMapPort_AutoServiceNativeAudio",
                players: 38, activePlayers: 38, controllers: 0, hasShoreline: false, usesSeasons: true, originalActivation: true,
                inactivePlayers: null, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 18, effects: true, reverbReroute: true),
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 20),
                },
                seasonKindPlayers: 16, loopKindPlayers: 0),
            // Yard: PLAN-YARD item 6 (staged), moved into the table by the lock-step promotion (item 15, 2026-11-21). Mirrors
            // tools/extract/native_contracts/yard.json "audio" (schema 2, level163): 26 random + 22 season + 2 loop players = 50, 36 of them active =
            // group members 31 + 5, the 14 inactive ones in no group.
            new AmbientAudioProfile("arena_yard", "Yard", "ArenaMapPort_YardNativeAudio",
                players: 50, activePlayers: 36, controllers: 0, hasShoreline: false, usesSeasons: true, originalActivation: true,
                inactivePlayers: new[]
                {
                    "crow (2)", "water_drops (3)", "water_drops (1)", "sparrow (2)", "water_drops (3)", "indoor_wind (2)", "sparrow_in_garbage (2)",
                    "water_drops (5)", "sparrow (4)", "water_drops (5)", "pigeon_flying~2", "indoor_wind (4)", "sparrow_in_garbage (4)", "sparrow (6)",
                },
                loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 31),
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 5, effects: true, reverbReroute: true),
                },
                seasonKindPlayers: 22, loopKindPlayers: 2),
        };

        /// <summary>Every map with an imported ambient graph, in config binding order.</summary>
        internal static IReadOnlyList<AmbientAudioProfile> All => Table;

        /// <summary>Profiles of maps that are written but not yet in the table: empty after the Autoservice promotion (PLAN-AUTOSERVICE item 12,
        /// 2026-11-11) and after the Yard promotion (PLAN-YARD item 15, 2026-11-21); a future map's profile waits here, never consulted by the driver.</summary>
        internal static IReadOnlyList<AmbientAudioProfile> Staged => StagedTable;

        // STAGED, not released (release 1.0.0 Phase A): the Railway Station row is written with its exporter and contract pins, but the map is not in ArenaMapRegistry.All, so it
        // stays out of Table and therefore out of All, TryGet and Get (the driver binds no config keys for it and the released-set tests keep their meaning). The promotion
        // moves the row into Table. Mirrors tools/extract/native_contracts/railwaystation.json "audio" (schema 2, level266): 43 random players, all active = the one group's members.
        static readonly AmbientAudioProfile[] StagedTable =
        {
            // Prison: release 1.0.0 Phase A (staged). Mirrors tools/extract/native_contracts/prison.json "audio" (schema 2, level205): 34 random + 17 season + 1 loop
            // players = 52, 50 of them active = group members 29 + 1 + 20, the two inactive ones in no group, one spline chain (controller + shoreline).
            new AmbientAudioProfile("arena_prison", "Prison", "ArenaMapPort_PrisonNativeAudio",
                players: 52, activePlayers: 50, controllers: 1, hasShoreline: true, usesSeasons: true, originalActivation: true,
                inactivePlayers: new[] { "metal_squeak (1)", "indoor_wind (5)" }, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientOutGroup", "AmbientOut/CommonAmbOutEffects", "CommonAmbOutEffects",
                        AmbientBus.Out, members: 29),
                    new AmbientGroupRoute("AmbientSplineEmitterWaterGroup", "CommonAmbOutBypass", "CommonAmbOutBypass",
                        AmbientBus.Out, members: 1),
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 20, effects: true, reverbReroute: true),
                },
                seasonKindPlayers: 17, loopKindPlayers: 1),
            new AmbientAudioProfile("arena_railwaystation", "RailwayStation", "ArenaMapPort_RailwayStationNativeAudio",
                players: 43, activePlayers: 43, controllers: 0, hasShoreline: false, usesSeasons: false, originalActivation: true,
                inactivePlayers: null, loopPlayers: null,
                routes: new[]
                {
                    new AmbientGroupRoute("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects",
                        AmbientBus.In, members: 43, effects: true, reverbReroute: true),
                },
                seasonKindPlayers: 0, loopKindPlayers: 0),
        };

        internal static bool TryGet(string mapKey, out AmbientAudioProfile profile)
        {
            profile = null;
            if (string.IsNullOrEmpty(mapKey)) return false;
            foreach (var candidate in Table)
                if (candidate.MapKey == mapKey) { profile = candidate; return true; }
            return false;
        }

        internal static AmbientAudioProfile Get(string mapKey) =>
            TryGet(mapKey, out var profile) ? profile : throw new ArgumentException("No ambient audio profile for " + mapKey, nameof(mapKey));

        /// <summary>The native mixer parameter <see cref="AmbientBusLease"/> accepts for a bus.</summary>
        internal static string Parameter(AmbientBus bus) => bus == AmbientBus.In ? InVolumeParameter : OutVolumeParameter;

        /// <summary>True when the map's ambient driver holds the bus neutral while its graph lives.</summary>
        internal static bool LeasesBus(string mapKey, AmbientBus bus) =>
            TryGet(mapKey, out var profile) && profile.Buses.Contains(bus);
    }
}
