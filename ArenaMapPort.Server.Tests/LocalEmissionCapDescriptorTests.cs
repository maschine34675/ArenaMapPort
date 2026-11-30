using System.Text.Json;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The local emission caps (2026-11-30, Iceberg's two spawn chandeliers) exist twice, in tools/maps/&lt;stem&gt;.json (local_emission_caps, absent =
/// none) and in the descriptor (LocalEmissionCaps, never null); validate_map_descriptors.py and these tests hold them equal. Only Iceberg has a group.
/// </summary>
public sealed class LocalEmissionCapDescriptorTests
{
    private const string ChandelierPath = "SBG_Arena_Sanatorium_Main/OO/RESPAWN_OUTDOOR/Chalet_chandelier_01";

    private static JsonDocument Sidecar(ArenaMapDescriptor map)
    {
        var name = map.Key["arena_".Length..] + ".json";
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "tools", "maps", name);
            if (File.Exists(candidate)) return JsonDocument.Parse(File.ReadAllText(candidate));
        }
        throw new FileNotFoundException(name);
    }

    [Fact]
    public void NoMapHasANullTableAndOnlyIcebergHasGroups()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            Assert.NotNull(map.LocalEmissionCaps);
            Assert.Equal(map == ArenaMapRegistry.Iceberg ? 1 : 0, map.LocalEmissionCaps.Count);
        }
    }

    [Fact]
    public void IcebergsGroupIsTheTwoSpawnChandeliersAtTwoPointSix()
    {
        var group = Assert.Single(ArenaMapRegistry.Iceberg.LocalEmissionCaps);
        Assert.Equal("SpawnChandeliers", group.Name);
        Assert.Equal(2.6f, group.Cap);
        Assert.True(group.Cap < ArenaMapRegistry.Iceberg.EmissionCap, "a local cap only lowers: it sits under the map's cap");
        Assert.Equal(2, group.Objects.Count);
        foreach (var row in group.Objects)
        {
            Assert.Equal("Arena_Sanatorium", row.Scene);
            Assert.Contains(row.Scene, ArenaMapRegistry.Iceberg.AllSceneNames);
            Assert.Equal(ChandelierPath, row.Path);
            Assert.Equal(3, row.At.Length);
        }
        Assert.Equal(new[] { 84.68f, 7.52f, -93.70f }, group.Objects[0].At);
        Assert.Equal(new[] { 84.68f, 7.50f, -86.03f }, group.Objects[1].At);
        Assert.False(group.Objects[0].AppliesTo(group.Objects[1].At[0], group.Objects[1].At[1], group.Objects[1].At[2]), "the two rows tell two objects of one path apart");
    }

    [Fact]
    public void EveryDescriptorMirrorsItsSidecarsGroupsRowByRow()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            using var document = Sidecar(map);
            var groups = document.RootElement.TryGetProperty("local_emission_caps", out var element) ? element.EnumerateArray().ToArray() : Array.Empty<JsonElement>();
            Assert.True(groups.Length == map.LocalEmissionCaps.Count, $"{map.Key}: sidecar {groups.Length} group(s) vs descriptor {map.LocalEmissionCaps.Count}");
            for (var g = 0; g < groups.Length; g++)
            {
                var side = groups[g];
                var registry = map.LocalEmissionCaps[g];
                Assert.Equal(registry.Name, side.GetProperty("name").GetString());
                Assert.Equal(registry.Cap, (float)side.GetProperty("cap").GetDouble());
                var objects = side.GetProperty("objects").EnumerateArray().ToArray();
                Assert.Equal(registry.Objects.Count, objects.Length);
                for (var o = 0; o < objects.Length; o++)
                {
                    Assert.Equal(registry.Objects[o].Scene, objects[o].GetProperty("scene").GetString());
                    Assert.Equal(registry.Objects[o].Path, objects[o].GetProperty("path").GetString());
                    var at = objects[o].GetProperty("at").EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();
                    Assert.Equal(registry.Objects[o].At, at);
                }
            }
        }
    }

    [Fact]
    public void AppliesToAcceptsAPositionWithinFiveCentimetresAndNothingFarther()
    {
        var row = ArenaMapRegistry.Iceberg.LocalEmissionCaps[0].Objects[0];
        Assert.Equal(0.05f, ArenaLocalEmissionObject.AtTolerance);
        Assert.True(row.AppliesTo(84.68f, 7.52f, -93.70f));
        Assert.True(row.AppliesTo(84.68f + 0.04f, 7.52f, -93.70f));                    // the package's own position is 84.678, 7.519, -93.699
        Assert.True(row.AppliesTo(84.678f, 7.519f, -93.699f));
        Assert.False(row.AppliesTo(84.68f + 0.06f, 7.52f, -93.70f));
        Assert.False(row.AppliesTo(84.68f, 7.52f + 0.06f, -93.70f));
        Assert.False(row.AppliesTo(84.68f, 7.52f, -93.70f + 0.06f));
        Assert.False(row.AppliesTo(84.68f, 7.50f, -86.03f));                            // the other chandelier
    }

    [Fact]
    public void ARowWithNoObjectsOrANullListStaysUsableAndTheTableDefaultsToEmpty()
    {
        Assert.Empty(new ArenaLocalEmissionCap("Empty", 1f, null!).Objects);
        Assert.Empty(ArenaMapRegistry.Equator.LocalEmissionCaps);
    }
}
