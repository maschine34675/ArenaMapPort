#nullable disable
using System.Text.Json;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Release 1.0.0 Phase A (ambient audio, package v2). The Prison profile is staged in <c>AmbientAudioProfiles.Staged</c> until the lock-step promotion of
/// the two maps of 1.0.0 moves it into <see cref="AmbientAudioProfiles.All"/>; the generic table tests (<c>AmbientAudioProfilesTests</c>) cover it while it waits. What is specific to
/// Prison is pinned here against the contract the validators check on the package and the bundle
/// (<c>tools/extract/native_contracts/prison.json</c>, key <c>audio</c>): 52 exported players of three kinds, the water spline chain of Iceberg's shape, the two players under an
/// inactive ancestor that no group lists, the four minDistance-0 drips, no silent clip, nothing dropped or forced, and the start mix.
/// </summary>
public sealed class PrisonAmbientAudioTests
{
    const string Key = "arena_prison";

    static string RepoFile(string relative)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, relative);
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException(relative);
    }

    static string Text(string relative) => File.ReadAllText(RepoFile(relative));

    static JsonElement ContractAudio()
    {
        using var document = JsonDocument.Parse(Text("tools/extract/native_contracts/prison.json"));
        var audio = document.RootElement.GetProperty("audio");
        Assert.True(audio.ValueKind == JsonValueKind.Object, "the prison contract has no audio block");
        return audio.Clone();
    }

    // Staged until the promotion, released afterwards: the test must hold on both sides of it.
    static AmbientAudioProfile Profile() =>
        AmbientAudioProfiles.All.Concat(AmbientAudioProfiles.Staged).Single(p => p.MapKey == Key);

    static (string Name, string Value)[] Pins(JsonElement states, string name) =>
        states.GetProperty(name).EnumerateObject().Select(p => (p.Name, p.Value.GetString())).Order().ToArray();

    [Fact]
    public void TheContractPinsTheSoundSceneOfPrison()
    {
        var audio = ContractAudio();
        Assert.Equal("ambient_audio", audio.GetProperty("feature").GetString());
        Assert.Equal(2, audio.GetProperty("schema").GetInt32());
        Assert.Equal("level205", audio.GetProperty("scene").GetString());
        Assert.Equal("ArenaMapPort_PrisonNativeAudio", audio.GetProperty("root").GetString());
        // Like Yard's and Equator's, the source groups list only the active players: the two inactive ones are in no group.
        Assert.Equal("active_players", audio.GetProperty("group_coverage").GetString());
        Assert.Equal(new[] { ("AmbientSoundPlayer", 34), ("LoopAmbientSoundPlayer", 1), ("SeasonAmbientSoundPlayer", 17) },
            audio.GetProperty("players").EnumerateObject().Select(p => (p.Name, p.Value.GetInt32())).Order().ToArray());
        // Iceberg's water spline chain, active: three groups plus the spline records.
        Assert.Equal(new[] { ("AmbientPlayerSplineMappedEmitter", 1), ("AmbientSoundPlayerGroup", 3), ("AmbientSplineEmitterController", 1),
                             ("BezierSpline", 1), ("SoundAmbientZoneCalculator", 1) },
            audio.GetProperty("support").EnumerateObject().Select(p => (p.Name, p.Value.GetInt32())).Order().ToArray());
        Assert.Equal((18, 129), (audio.GetProperty("banks").GetInt32(), audio.GetProperty("clips").GetInt32()));
        var states = audio.GetProperty("states");
        Assert.Equal(50, states.GetProperty("grouped_players").GetInt32());
        Assert.Equal(new[] { ("CommonAmbientOutGroup", "CommonAmbOutEffects", 29), ("AmbientSplineEmitterWaterGroup", "CommonAmbOutBypass", 1),
                             ("CommonAmbientInGroup", "CommonAmbInEffects", 20) },
            states.GetProperty("groups").EnumerateObject()
                .Select(g => (g.Name, g.Value.GetProperty("mixer").GetString(), g.Value.GetProperty("players").GetInt32())).ToArray());
        Assert.Equal(0, states.GetProperty("disabled_players").GetArrayLength());
        Assert.Empty(states.GetProperty("loops").EnumerateObject());
        // Nothing forces a mixer, nothing is dropped, no clip is silent: Prison needs none of the rarer reviewed states.
        Assert.False(states.TryGetProperty("forced_mixer_players", out _));
        Assert.False(states.TryGetProperty("dropped_players", out _));
        Assert.False(states.TryGetProperty("dropped_support", out _));
        Assert.False(states.TryGetProperty("silent_clips", out _));
    }

    [Fact]
    public void TheTwoInactivePlayersAreTheOnesNoGroupLists()
    {
        var states = ContractAudio().GetProperty("states");
        var inactive = Pins(states, "inactive_players");
        Assert.Equal(new[] { ("level205:1792", "metal_squeak (1)"), ("level205:1865", "indoor_wind (5)") }, inactive);
        Assert.Equal(52, ContractAudio().GetProperty("players").EnumerateObject().Sum(p => p.Value.GetInt32()));
        // 52 players - 2 inactive = the 50 group members (29 + 1 + 20): the member lists hold exactly the active players.
        Assert.Equal(50, 52 - inactive.Length);
        Assert.Equal(50, states.GetProperty("groups").EnumerateObject().Sum(g => g.Value.GetProperty("players").GetInt32()));
        Assert.Equal(inactive.Select(p => p.Value).Order().ToArray(), Profile().InactivePlayers.Order().ToArray());
    }

    [Fact]
    public void TheFourDripsAreTheOnlyPlayersWithMinDistanceZero()
    {
        // The exporter's reviewed rule (parse_player) is global, its use is pinned per contract (validate_graph): Iceberg 21, Autoservice 9, Yard 2, Prison 4, the others none.
        var states = ContractAudio().GetProperty("states");
        var zero = Pins(states, "zero_min_distance_players");
        Assert.Equal(new[] { ("level205:1743", "water_drops (6)"), ("level205:1761", "water_drops (8)"), ("level205:1828", "water_drops~2"),
                             ("level205:1883", "water_drops (7)") }, zero);
        // They are random one-shot players of CommonAmbientInGroup (the one loop-kind player is the water emitter's, whose Loop the driver sets in Awake): loops stays empty.
        Assert.Equal(1, ContractAudio().GetProperty("players").GetProperty("LoopAmbientSoundPlayer").GetInt32());
        Assert.Empty(states.GetProperty("loops").EnumerateObject());
    }

    [Fact]
    public void TheProfileMirrorsTheContract()
    {
        var audio = ContractAudio();
        var states = audio.GetProperty("states");
        var profile = Profile();
        Assert.Equal(audio.GetProperty("root").GetString(), profile.RootName);
        Assert.Equal(audio.GetProperty("players").EnumerateObject().Sum(p => p.Value.GetInt32()), profile.Players);
        Assert.Equal((52, 50, 3, 1), (profile.Players, profile.ActivePlayers, profile.Groups, profile.Controllers));
        Assert.Equal(audio.GetProperty("support").GetProperty("AmbientSplineEmitterController").GetInt32(), profile.Controllers);
        Assert.Equal(states.GetProperty("grouped_players").GetInt32(), profile.GroupedPlayers);
        Assert.False(profile.GroupsListInactivePlayers);
        Assert.Equal(new[] { ("CommonAmbientOutGroup", "CommonAmbOutEffects", 29), ("AmbientSplineEmitterWaterGroup", "CommonAmbOutBypass", 1),
                             ("CommonAmbientInGroup", "CommonAmbInEffects", 20) },
            profile.Routes.Select(r => (r.GroupName, r.MixerName, r.Members)).ToArray());
        Assert.Equal(states.GetProperty("group_mixers").EnumerateArray().Select(e => e.GetString()).ToArray(),
            profile.Routes.Select(r => r.MixerName).ToArray());
        Assert.Empty(profile.LoopPlayers);
        Assert.True(profile.UsesSeasons);
        Assert.True(profile.OriginalActivation);
        Assert.True(profile.HasShoreline);
        // The strict driver check demands the exporter-kind counts of the contract.
        Assert.Equal((17, 1), (profile.SeasonKindPlayers, profile.LoopKindPlayers));
        Assert.Equal(audio.GetProperty("players").GetProperty("SeasonAmbientSoundPlayer").GetInt32(), profile.SeasonKindPlayers);
        Assert.Equal(audio.GetProperty("players").GetProperty("LoopAmbientSoundPlayer").GetInt32(), profile.LoopKindPlayers);
        Assert.Equal(new[] { false, false, true }, profile.Routes.Select(r => r.ReverbReroute).ToArray());
        Assert.Equal(new[] { AmbientBus.Out, AmbientBus.In }, profile.Buses.ToArray());
        Assert.Equal("CommonAmbientInGroup", profile.EffectsRoute.GroupName);
        Assert.Equal("Prison", profile.DisplayName);
    }

    [Fact]
    public void TheProfileIsStagedAndOutsideTheReleasedTableUntilThePromotion()
    {
        // Catalog-only: the row waits in Staged, so the driver binds no config key for the map and the released-set tests keep their meaning.
        // The promotion moves it into All; this test then says so and is rewritten with that commit, like Yard's.
        Assert.Contains(ArenaMapPort.Shared.ArenaMapRegistry.Catalog, m => m.Key == Key);
        bool released = ArenaMapPort.Shared.ArenaMapRegistry.All.Any(m => m.Key == Key);
        Assert.Equal(released, AmbientAudioProfiles.All.Any(p => p.MapKey == Key));
        Assert.Equal(!released, AmbientAudioProfiles.Staged.Any(p => p.MapKey == Key));
        Assert.Equal(released, AmbientAudioProfiles.TryGet(Key, out _));
    }

    [Fact]
    public void TheImporterKnowsTheRootAndTheAssetFolder()
    {
        var source = Text("UnityProject/Assets/ArenaMapPort/Editor/Import/Bay5AudioImporter.cs");
        Assert.Contains("const string PrisonRootName = \"ArenaMapPort_PrisonNativeAudio\";", source);
        Assert.Contains("case \"arena_prison\": return PrisonRootName;", source);
        Assert.Contains("case \"arena_prison\": return \"Prison\";", source);
        Assert.Equal("ArenaMapPort_PrisonNativeAudio", Profile().RootName);
    }

    [Fact]
    public void TheStartMixIsTheComputedOneAndNewKeysAreNeverMigrated()
    {
        // release 1.0.0 Phase A: gain 3 dB, offset 0.1, range 2, computed from the authored volumes and not heard (Yard's start mix).
        AmbientAudioDefaults.Values(Key, out float gainDb, out float offset, out float range);
        Assert.Equal((3f, .1f, 2f), (gainDb, offset, range));
        // no earlier default: a saved start mix "moves" to itself at revision 3 and no step touches the keys (Iceberg's rule)
        var (previous, previousOffset, previousRange) = Previous();
        Assert.Equal((gainDb, offset, range), (previous, previousOffset, previousRange));
        // volume * gain + offset (gain 3 dB = x1.413): the exterior median 0.30 lands near 0.52, the interior median and the drips (0.10) near 0.24, the crackles (0.075)
        // near 0.21 and the water loop (0.08) near 0.21, so the interior stays at 0.46 of the exterior median (authored 0.33); Bowl's offset 0.4 would put the
        // drips at 0.54 and the crackles at 0.51 (five to seven times their authored level).
        double gain = Math.Pow(10, gainDb / 20.0);
        Assert.InRange(.30 * gain + offset, .51, .53);
        Assert.InRange(.10 * gain + offset, .23, .25);
        Assert.InRange(.075 * gain + offset, .20, .22);
        Assert.InRange(.08 * gain + offset, .20, .22);
        Assert.InRange((.10 * gain + offset) / (.30 * gain + offset), .44, .48);
        Assert.InRange(.10 * gain + .4, .53, .55);
        Assert.InRange(.075 * gain + .4, .50, .52);
        // the two far_fight players (0.84 and 1.0, reach 150 m) are above Unity's limit of 1 at this row and at every positive gain; reach is range x maxDistance
        Assert.True(.84 * gain + offset > 1.0);
        Assert.Equal((10d, 30d, 40d, 60d), (5 * (double)range, 15 * (double)range, 20 * (double)range, 30 * (double)range));
    }

    static (float Gain, float Offset, float Range) Previous()
    {
        // PreviousValues is private (revision 3's "mix the user never touched" table): read it through reflection, with the out parameters in the argument array.
        var method = typeof(AmbientAudioDefaults).GetMethod("PreviousValues", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
        Assert.NotNull(method);
        var args = new object[] { Key, 0f, 0f, 0f };
        method.Invoke(null, args);
        // HasLegacyMix is false for this map: the revision-1 and revision-2 steps (the Equator and Bay5 legacy offsets) never touch its keys.
        var legacy = typeof(AmbientAudioDefaults).GetMethod("HasLegacyMix", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
        Assert.NotNull(legacy);
        Assert.False((bool)legacy.Invoke(null, new object[] { Key }));
        return ((float)args[1], (float)args[2], (float)args[3]);
    }
}
