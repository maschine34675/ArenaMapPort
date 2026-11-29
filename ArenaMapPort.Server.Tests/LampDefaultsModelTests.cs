#nullable disable
using System.IO;
using System.Linq;
using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The lamp multiplier default (MapLightingDefaults.LampMultiplier) and its once-only re-seed (LampDefaultsModel, ArenaLightingRepairs.MigrateLampDefault).
/// Railway Station 1.5 is the lead's start value of 2026-11-29 (GPU-2 night look); the other eight maps keep 0.5.
/// </summary>
[Collection("MapPort client lifecycle")]
public sealed class LampDefaultsModelTests
{
    [Fact]
    public void TheNineReleasedMapsPinTheirLampDefault()
    {
        Assert.Equal(9, ArenaMapRegistry.All.Count());
        foreach (var map in ArenaMapRegistry.All)
        {
            float expected = map.Key == ArenaMapRegistry.RailwayStation.Key ? 1.5f : 0.5f;
            Assert.Equal(expected, MapLightingDefaults.LampMultiplier(map.Key));
            Assert.Equal(map.Key == ArenaMapRegistry.RailwayStation.Key, MapLightingDefaults.MigratesLampDefault(map.Key));
        }
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier(ArenaMapRegistry.Equator.Key));
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier(ArenaMapRegistry.Prison.Key));
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier("unknown"));
        Assert.False(MapLightingDefaults.MigratesLampDefault("unknown"));
    }

    [Fact]
    public void ExactlyASavedHalfAtRevisionZeroMoves()
    {
        Assert.Equal(1, LampDefaultsModel.Revision);
        Assert.True(LampDefaultsModel.ValueMoves(0, 0.5f));
    }

    [Theory]
    [InlineData(0, 1.5f)]    // fresh configuration: bound at the new default, only stamped
    [InlineData(0, 1.0f)]    // a developer's own value
    [InlineData(0, 0.51f)]
    [InlineData(0, 0.2f)]
    [InlineData(0, 2.0f)]
    [InlineData(1, 0.5f)]    // already migrated: a later 0.5 is the developer's choice
    [InlineData(2, 0.5f)]
    public void EveryOtherStateStays(int revision, float saved)
    {
        Assert.False(LampDefaultsModel.ValueMoves(revision, saved));
    }

    [Fact]
    public void TheNewDefaultIsNotTheOldOne()
    {
        // otherwise a fresh configuration would count as a saved old value
        Assert.NotEqual(LampDefaultsModel.Revision0Multiplier, MapLightingDefaults.LampMultiplier(ArenaMapRegistry.RailwayStation.Key));
    }

    static string ClientFile(string name)
    {
        var dir = new DirectoryInfo(System.AppContext.BaseDirectory);
        while (dir != null && !File.Exists(Path.Combine(dir.FullName, "ArenaMapPort.Client", name)))
        {
            dir = dir.Parent;
        }
        Assert.NotNull(dir);
        return File.ReadAllText(Path.Combine(dir.FullName, "ArenaMapPort.Client", name));
    }

    [Fact]
    public void TheMigrationRunsRightAfterTheBindAndBeforeTheChangeHandlers()
    {
        string src = ClientFile("ArenaLightingRepairs.cs");
        int bind = src.IndexOf("cfg.GlobalLightIntensityMultiplier = Plugin.Instance.Settings.Bind(", System.StringComparison.Ordinal);
        int migrate = src.IndexOf("MigrateLampDefault(map, section, cfg.GlobalLightIntensityMultiplier);", System.StringComparison.Ordinal);
        int subscribe = src.IndexOf("EquatorProfiles.Subscribe(cfg.GlobalLightIntensityMultiplier", System.StringComparison.Ordinal);
        Assert.True(bind > 0 && migrate > bind && subscribe > migrate);
        int firstHandler = src.IndexOf(".SettingChanged +=", bind, System.StringComparison.Ordinal);
        Assert.True(firstHandler < 0 || migrate < firstHandler);
        Assert.Contains("MapLightingDefaults.LampMultiplier(map.Key)", src);
        Assert.Contains("\"LampDefaultsRevision\"", src);
        Assert.Contains("BrowsableAttribute.No", src.Substring(src.IndexOf("static void MigrateLampDefault", System.StringComparison.Ordinal)));
        // read through Settings, never an explicit save
        Assert.DoesNotContain("Config.Save", src);
    }
}
