#nullable disable
using System.IO;
using System.Linq;
using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The lamp multiplier default (MapLightingDefaults.LampMultiplier) and its once-only re-seed (LampDefaultsModel, ArenaLightingRepairs.MigrateLampDefault).
/// Railway Station 1.0 is the author's value of 2026-11-29 (1.5 was the lead's start value, never released); the other eight maps keep 0.5.
/// Revision 2 moves a saved value only when it equals the default of the file's saved revision (0.5 at 0, 1.5 at 1).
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
            float expected = map.Key == ArenaMapRegistry.RailwayStation.Key ? 1.0f : 0.5f;
            Assert.Equal(expected, MapLightingDefaults.LampMultiplier(map.Key));
            Assert.Equal(map.Key == ArenaMapRegistry.RailwayStation.Key, MapLightingDefaults.MigratesLampDefault(map.Key));
        }
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier(ArenaMapRegistry.Equator.Key));
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier(ArenaMapRegistry.Prison.Key));
        Assert.Equal(0.5f, MapLightingDefaults.LampMultiplier("unknown"));
        Assert.False(MapLightingDefaults.MigratesLampDefault("unknown"));
    }

    [Fact]
    public void TheTableListsEveryEarlierDefault()
    {
        Assert.Equal(2, LampDefaultsModel.Revision);
        Assert.Equal(0.5f, LampDefaultsModel.DefaultAtRevision(0));
        Assert.Equal(1.5f, LampDefaultsModel.DefaultAtRevision(1));
        Assert.Equal(1.0f, LampDefaultsModel.DefaultAtRevision(2));
        Assert.Equal(LampDefaultsModel.Revision0Multiplier, LampDefaultsModel.DefaultAtRevision(0));
        Assert.True(float.IsNaN(LampDefaultsModel.DefaultAtRevision(3)));
        Assert.True(float.IsNaN(LampDefaultsModel.DefaultAtRevision(-1)));
        // the current row is the map's default
        Assert.Equal(MapLightingDefaults.LampMultiplier(ArenaMapRegistry.RailwayStation.Key), LampDefaultsModel.DefaultAtRevision(LampDefaultsModel.Revision));
    }

    // saved revision x saved value -> moves? (revisions 0, 1, 2 and above; values 0.5, 1.0, 1.5, 0.75, 2.0)
    [Theory]
    [InlineData(0, 0.5f, true)]     // the old default of revision 0
    [InlineData(0, 1.0f, false)]    // already the value
    [InlineData(0, 1.5f, false)]    // chosen by hand at revision 0
    [InlineData(0, 0.75f, false)]
    [InlineData(0, 2.0f, false)]
    [InlineData(1, 0.5f, false)]    // chosen by a developer after the first move
    [InlineData(1, 1.0f, false)]    // the author's file: stays
    [InlineData(1, 1.5f, true)]     // the lead's start value of revision 1
    [InlineData(1, 0.75f, false)]
    [InlineData(1, 2.0f, false)]
    [InlineData(2, 0.5f, false)]
    [InlineData(2, 1.0f, false)]
    [InlineData(2, 1.5f, false)]
    [InlineData(2, 0.75f, false)]
    [InlineData(2, 2.0f, false)]
    [InlineData(-1, 0.5f, false)]   // a damaged revision never moves a value (and never indexes the table)
    [InlineData(-1, 1.5f, false)]
    [InlineData(3, 0.5f, false)]
    [InlineData(3, 1.0f, false)]
    [InlineData(3, 1.5f, false)]
    [InlineData(3, 0.75f, false)]
    [InlineData(3, 2.0f, false)]
    public void TheMoveMatrix(int revision, float saved, bool moves)
    {
        Assert.Equal(moves, LampDefaultsModel.ValueMoves(revision, saved));
    }

    [Fact]
    public void AFreshConfigurationIsOnlyStamped()
    {
        // a fresh file binds the current default at saved revision 0: it is not 0.5, so it does not count as a saved old value
        float fresh = MapLightingDefaults.LampMultiplier(ArenaMapRegistry.RailwayStation.Key);
        Assert.False(LampDefaultsModel.ValueMoves(0, fresh));
        Assert.NotEqual(LampDefaultsModel.Revision0Multiplier, fresh);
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
