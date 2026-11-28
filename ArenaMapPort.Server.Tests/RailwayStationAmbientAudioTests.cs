#nullable disable
using System.Text.Json;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Release 1.0.0 Phase A (ambient audio, package v2). The Railway Station profile is staged in <c>AmbientAudioProfiles.Staged</c> until the lock-step promotion of
/// the two maps of 1.0.0 moves it into <see cref="AmbientAudioProfiles.All"/>; the generic table tests (<c>AmbientAudioProfilesTests</c>) cover it while it waits. What is specific to
/// Railway Station is pinned here against the contract the validators check on the package and the bundle
/// (<c>tools/extract/native_contracts/railwaystation.json</c>, key <c>audio</c>): 43 plain random players in one interior group, none inactive, none looping, none
/// with minDistance 0, no silent clip, nothing dropped or forced, and the start mix.
/// </summary>
public sealed class RailwayStationAmbientAudioTests
{
    const string Key = "arena_railwaystation";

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
        using var document = JsonDocument.Parse(Text("tools/extract/native_contracts/railwaystation.json"));
        var audio = document.RootElement.GetProperty("audio");
        Assert.True(audio.ValueKind == JsonValueKind.Object, "the railwaystation contract has no audio block");
        return audio.Clone();
    }

    // Staged until the promotion, released afterwards: the test must hold on both sides of it.
    static AmbientAudioProfile Profile() =>
        AmbientAudioProfiles.All.Concat(AmbientAudioProfiles.Staged).Single(p => p.MapKey == Key);

    [Fact]
    public void TheContractPinsTheSoundSceneOfRailwayStation()
    {
        var audio = ContractAudio();
        Assert.Equal("ambient_audio", audio.GetProperty("feature").GetString());
        Assert.Equal(2, audio.GetProperty("schema").GetInt32());
        Assert.Equal("level266", audio.GetProperty("scene").GetString());
        Assert.Equal("ArenaMapPort_RailwayStationNativeAudio", audio.GetProperty("root").GetString());
        // No player is inactive, so the group list holds every player and the two coverage rules coincide (Autoservice's choice).
        Assert.Equal("all_players", audio.GetProperty("group_coverage").GetString());
        Assert.Equal(new[] { ("AmbientSoundPlayer", 43) },
            audio.GetProperty("players").EnumerateObject().Select(p => (p.Name, p.Value.GetInt32())).ToArray());
        Assert.Equal(new[] { ("AmbientSoundPlayerGroup", 1) },
            audio.GetProperty("support").EnumerateObject().Select(p => (p.Name, p.Value.GetInt32())).ToArray());
        Assert.Equal((16, 87), (audio.GetProperty("banks").GetInt32(), audio.GetProperty("clips").GetInt32()));
        var states = audio.GetProperty("states");
        Assert.Equal(43, states.GetProperty("grouped_players").GetInt32());
        Assert.Equal(new[] { ("CommonAmbientInGroup", "CommonAmbInEffects", 43) },
            states.GetProperty("groups").EnumerateObject()
                .Select(g => (g.Name, g.Value.GetProperty("mixer").GetString(), g.Value.GetProperty("players").GetInt32())).ToArray());
        Assert.Equal(new[] { "CommonAmbInEffects" }, states.GetProperty("group_mixers").EnumerateArray().Select(e => e.GetString()).ToArray());
    }

    [Fact]
    public void TheMapNeedsNoneOfTheReviewedAudioStates()
    {
        // The first map with nothing reviewed: every optional pin is absent or empty.
        var states = ContractAudio().GetProperty("states");
        Assert.Equal(0, states.GetProperty("disabled_players").GetArrayLength());
        Assert.Empty(states.GetProperty("inactive_players").EnumerateObject());
        Assert.Empty(states.GetProperty("loops").EnumerateObject());
        Assert.Equal(0, states.GetProperty("loop_players").GetArrayLength());
        Assert.True(!states.TryGetProperty("zero_min_distance_players", out var zero) || !zero.EnumerateObject().Any());
        Assert.True(!states.TryGetProperty("silent_clips", out var silent) || !silent.EnumerateObject().Any());
        Assert.False(states.TryGetProperty("forced_mixer_players", out _));
        Assert.False(states.TryGetProperty("dropped_players", out _));
        Assert.False(states.TryGetProperty("dropped_support", out _));
        // Only the plain random player class exists in the Sound scene: no season class, no loop class, no season-loop class.
        var players = ContractAudio().GetProperty("players");
        Assert.False(players.TryGetProperty("SeasonAmbientSoundPlayer", out _));
        Assert.False(players.TryGetProperty("LoopAmbientSoundPlayer", out _));
    }

    [Fact]
    public void TheProfileMirrorsTheContract()
    {
        var audio = ContractAudio();
        var states = audio.GetProperty("states");
        var profile = Profile();
        Assert.Equal(audio.GetProperty("root").GetString(), profile.RootName);
        Assert.Equal(audio.GetProperty("players").EnumerateObject().Sum(p => p.Value.GetInt32()), profile.Players);
        Assert.Equal((43, 43, 1, 0), (profile.Players, profile.ActivePlayers, profile.Groups, profile.Controllers));
        Assert.Equal(states.GetProperty("grouped_players").GetInt32(), profile.GroupedPlayers);
        Assert.False(profile.GroupsListInactivePlayers);
        Assert.Empty(profile.InactivePlayers);
        Assert.Empty(profile.LoopPlayers);
        Assert.False(profile.UsesSeasons);
        Assert.True(profile.OriginalActivation);
        Assert.False(profile.HasShoreline);
        Assert.Equal((0, 0), (profile.SeasonKindPlayers, profile.LoopKindPlayers));
        var route = Assert.Single(profile.Routes);
        Assert.Equal(("CommonAmbientInGroup", "AmbientIn/CommonAmbInEffects", "CommonAmbInEffects", AmbientBus.In, 43, true, true),
            (route.GroupName, route.MixerPath, route.MixerName, route.Bus, route.Members, route.Effects, route.ReverbReroute));
        // One interior group and no exterior one: the AmbientOut bus is never leased by this graph.
        Assert.Equal(new[] { AmbientBus.In }, profile.Buses.ToArray());
        Assert.Same(route, profile.EffectsRoute);
        Assert.Equal("RailwayStation", profile.DisplayName);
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
        Assert.Contains("const string RailwayStationRootName = \"ArenaMapPort_RailwayStationNativeAudio\";", source);
        Assert.Contains("case \"arena_railwaystation\": return RailwayStationRootName;", source);
        Assert.Contains("case \"arena_railwaystation\": return \"RailwayStation\";", source);
        Assert.Equal("ArenaMapPort_RailwayStationNativeAudio", Profile().RootName);
    }

    [Fact]
    public void TheStartMixIsTheComputedOneAndNewKeysAreNeverMigrated()
    {
        // release 1.0.0 Phase A: gain 3 dB, offset 0.2, range 2.5, computed from the authored volumes and not heard.
        AmbientAudioDefaults.Values(Key, out float gainDb, out float offset, out float range);
        Assert.Equal((3f, .2f, 2.5f), (gainDb, offset, range));
        // no earlier default: a saved start mix "moves" to itself at revision 3 and no step touches the keys (Iceberg's rule)
        var (previous, previousOffset, previousRange) = Previous();
        Assert.Equal((gainDb, offset, range), (previous, previousOffset, previousRange));
        // volume * gain + offset (gain 3 dB = x1.413): the median 0.10 lands near 0.34, the 0.06 drops near 0.29 and the 0.28 wind loops near 0.60,
        // so the drops stay at 0.84 of the median (authored 0.60) where Equator's row (2 dB, 0.4) would put them at 0.90 and the median at 0.53.
        double gain = Math.Pow(10, gainDb / 20.0);
        Assert.InRange(.10 * gain + offset, .33, .35);
        Assert.InRange(.06 * gain + offset, .28, .30);
        Assert.InRange(.28 * gain + offset, .59, .61);
        Assert.InRange((.06 * gain + offset) / (.10 * gain + offset), .82, .86);
        double equatorGain = Math.Pow(10, 2.0 / 20.0);
        Assert.InRange((.06 * equatorGain + .4) / (.10 * equatorGain + .4), .89, .92);
        // train_far (volume 1.0, reach 100 m) is above Unity's limit of 1 at this row and at every other, as Air Pit's and Bowl's 1.0 players are; reach is range x maxDistance
        Assert.True(1.0 * gain + offset > 1.0);
        Assert.Equal((12.5, 25.0, 250.0), (5 * (double)range, 10 * (double)range, 100 * (double)range));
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
