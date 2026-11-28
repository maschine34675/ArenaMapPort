#nullable disable
using System.ComponentModel;
using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using BepInEx.Configuration;
using Xunit;

namespace ArenaMapPort.Server.Tests;

// PLAN-AIRPIT item 10. WeatherRig.BindConfig and ArenaLightingRepairs.BindConfig cannot be compiled into this
// project (they sit on EFT and Unity types), so every map-dependent first-run default lives in the pure table
// MapLightingDefaults and is pinned here. BepInEx persists whatever a bound key defaults to, so the Equator and
// Bay5 rows below are the values their released builds shipped; AirPit is a new section with no saved keys on
// either test install (read-only grep 2026-10-12), so its rows are free to be chosen but are now pinned too. Bowl
// (PLAN-BOWL item 9, 2026-10-18) is the same kind of new section.
[Collection("MapPort client lifecycle")]
public sealed class WeatherRigDefaultsTests
{
    sealed record Row(string Donor, float ZeroLevel, float HeightFalloff, bool ReserveTextureBudget,
        bool UseDonorCameraPrefab, float ReflectionIntensity, float AmbientIntensity, float IndoorFloorSmoothness,
        int IndoorCoverPercent, float IndoorReflectionStrength, bool IndoorSurfaceRepair, float ReflectiveSpecularCap)
    {
        internal static Row Of(string key)
        {
            var v = MapLightingDefaults.Rig(key);
            return new Row(v.Donor, v.ZeroLevel, v.HeightFalloff, v.ReserveTextureBudget, v.UseDonorCameraPrefab,
                v.ReflectionIntensity, v.AmbientIntensity, v.IndoorFloorSmoothness, v.IndoorCoverPercent,
                v.IndoorReflectionStrength, v.IndoorSurfaceRepair, v.ReflectiveSpecularCap);
        }
    }

    // The values the pre-item-10 WeatherRig.BindConfig expressions produced for these keys.
    static readonly Row Equator = new("Reserve_Base_Scripts", -4.4f, 0.025f, true, true, 0.85f, 0.5f, 0.5f, 30, 0.95f, false, 0.3f);
    static readonly Row Bay5 = new("Reserve_Base_Scripts", -8.2f, 0.025f, true, true, 1f, 1f, 0.5f, 50, 1f, true, 1f);
    static readonly Row Neutral = new("Off", 0f, 0.029f, false, false, 1f, 1f, 1f, 50, 1f, false, 1f);

    [Fact]
    public void EquatorAndBay5DefaultsAreTheReleasedOnes()
    {
        Assert.Equal(Equator, Row.Of(ArenaMapRegistry.Equator.Key));
        Assert.Equal(Bay5, Row.Of(ArenaMapRegistry.Bay5.Key));
    }

    [Fact]
    public void AirPitJoinsTheReserveRigWithBay5sNeutralTuningAndEquatorsZeroLevel()
    {
        var airPit = Row.Of(ArenaMapRegistry.AirPit.Key);
        // User decision 2026-10-11: donor rig Reserve_Base_Scripts (Full); the camera prefab comes from the same donor.
        Assert.Equal("Reserve_Base_Scripts", airPit.Donor);
        Assert.True(airPit.UseDonorCameraPrefab);
        Assert.True(airPit.ReserveTextureBudget);
        Assert.Equal(0.025f, airPit.HeightFalloff);
        // 4.4 m below the walkable ground; its 20 original spawn markers sit at y 0.08..0.14 (Equator 0.03..0.12).
        Assert.Equal(-4.4f, airPit.ZeroLevel);
        Assert.Equal(0.5f, airPit.IndoorFloorSmoothness); // every rig-active map shares the indoor floor baseline
        // Everything Equator tuned on the host, and Bay5's mixed-mesh repair, stay map-specific.
        Assert.Equal(1f, airPit.ReflectionIntensity);
        Assert.Equal(1f, airPit.AmbientIntensity);
        Assert.Equal(50, airPit.IndoorCoverPercent);
        Assert.Equal(1f, airPit.IndoorReflectionStrength);
        Assert.Equal(1f, airPit.ReflectiveSpecularCap);
        Assert.False(airPit.IndoorSurfaceRepair);
        Assert.Equal(airPit, Bay5 with { ZeroLevel = -4.4f, IndoorSurfaceRepair = false });
    }

    [Fact]
    public void BowlJoinsTheReserveRigLikeAirPitWithItsOwnSpawnHeightZeroLevel()
    {
        var bowl = Row.Of(ArenaMapRegistry.Bowl.Key);
        // PLAN-BOWL item 9: donor rig Reserve_Base_Scripts and the same neutral tuning as AirPit; its 20 original spawn
        // markers sit at y 0.047 (the same rule as Equator/AirPit: 4.4 m below the walkable ground).
        Assert.Equal("Reserve_Base_Scripts", bowl.Donor);
        Assert.True(bowl.UseDonorCameraPrefab);
        Assert.True(bowl.ReserveTextureBudget);
        Assert.Equal(-4.4f, bowl.ZeroLevel);
        Assert.Equal(Row.Of(ArenaMapRegistry.AirPit.Key), bowl);
    }

    [Fact]
    public void IcebergJoinsTheReserveRigWithAZeroLevelDerivedFromItsSpawnFloors()
    {
        var iceberg = Row.Of(ArenaMapRegistry.Iceberg.Key);
        // PLAN-ICEBERG item 12 (2026-10-30): donor rig Reserve_Base_Scripts and the neutral tuning of AirPit and Bowl. Its 70 spawn markers stand at
        // y 0.73..4.99 (modal 3.2; Bear pocket 0.73..1.89, Usec pocket 3.25, Arena's walkable ground -1.8..6.15): the lowest marker floor minus
        // 4.4 m is -3.7, a START value to be tuned on the first host raid (ZeroLevelOverride); -6.2 (lowest ground) and -1.2 (modal floor) are the alternatives.
        Assert.Equal("Reserve_Base_Scripts", iceberg.Donor);
        Assert.True(iceberg.UseDonorCameraPrefab);
        Assert.True(iceberg.ReserveTextureBudget);
        Assert.Equal(-3.7f, iceberg.ZeroLevel);
        Assert.Equal(Row.Of(ArenaMapRegistry.Bowl.Key) with { ZeroLevel = -3.7f }, iceberg);
        Assert.True(iceberg.ZeroLevel < 0.73f - 4f);                     // the dome sits well below the lowest spawn floor
    }

    [Fact]
    public void AutoServiceJoinsTheReserveRigWithAZeroLevelDerivedFromItsSpawnFloors()
    {
        var autoService = Row.Of(ArenaMapRegistry.AutoService.Key);
        // PLAN-AUTOSERVICE item 11/12 (2026-11-11): donor rig Reserve_Base_Scripts and the neutral tuning of AirPit, Bowl and Iceberg. Its 20 spawn
        // markers (package v2, both pockets) stand at y -3.84..-3.72 (modal floor -3.80): the lowest marker floor minus 4.4 m is -8.24, rounded
        // -8.2, the same floor and value as Bay5's, a START value to be tuned on the first host raid (ZeroLevelOverride).
        Assert.Equal("Reserve_Base_Scripts", autoService.Donor);
        Assert.True(autoService.UseDonorCameraPrefab);
        Assert.True(autoService.ReserveTextureBudget);
        Assert.Equal(-8.2f, autoService.ZeroLevel);
        Assert.Equal(Row.Of(ArenaMapRegistry.Bowl.Key) with { ZeroLevel = -8.2f }, autoService);
        Assert.True(autoService.ZeroLevel < -3.84f - 4f);                // the dome sits well below the lowest spawn floor
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.AutoService));
    }

    [Fact]
    public void YardHasARigRowWithAHighZeroLevelDerivedFromItsFloorsAndIsReachedSinceItsPromotion()
    {
        var yard = Row.Of(ArenaMapRegistry.Yard.Key);
        // PLAN-YARD item 13 (2026-11-20): the Reserve donor rig and the neutral tuning of AirPit and Bowl, like every released map. Arena's TeamFight mesh
        // floor is y 6.15 and the 20 spawn markers stand at y 6.18..7.50; the lowest floor 6.15 minus the 4.4 m rule is 1.75, started at 1.7. INFERRED by that
        // rule, not measured: the first host raid compares ZeroLevelOverride values. Without this row the unlisted map would silently get Donor Off and 0.
        Assert.Equal("Reserve_Base_Scripts", yard.Donor);
        Assert.True(yard.UseDonorCameraPrefab);
        Assert.True(yard.ReserveTextureBudget);
        Assert.Equal(1.7f, yard.ZeroLevel);
        Assert.Equal(Row.Of(ArenaMapRegistry.Bowl.Key) with { ZeroLevel = 1.7f }, yard);
        Assert.True(yard.ZeroLevel < 6.15f - 4f);                        // the dome sits well below the lowest floor
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Yard));   // no Directional light in its imported scenes
    }

    [Fact]
    public void YardsRowChangesNoReleasedMapsRow()
    {
        // The six released rows, spelled out (values pinned by the tests above and by their released builds): none of them moved with Yard's row.
        Assert.Equal((-4.4f, 0.5f), (Row.Of(ArenaMapRegistry.Equator.Key).ZeroLevel, Row.Of(ArenaMapRegistry.Equator.Key).AmbientIntensity));
        Assert.Equal(-8.2f, Row.Of(ArenaMapRegistry.Bay5.Key).ZeroLevel);
        Assert.Equal(-4.4f, Row.Of(ArenaMapRegistry.AirPit.Key).ZeroLevel);
        Assert.Equal(-4.4f, Row.Of(ArenaMapRegistry.Bowl.Key).ZeroLevel);
        Assert.Equal(-3.7f, Row.Of(ArenaMapRegistry.Iceberg.Key).ZeroLevel);
        Assert.Equal(-8.2f, Row.Of(ArenaMapRegistry.AutoService.Key).ZeroLevel);
        foreach (var map in ArenaMapRegistry.All)
            if (map != ArenaMapRegistry.Yard) Assert.NotEqual(1.7f, Row.Of(map.Key).ZeroLevel);
    }

    [Fact]
    public void PrisonAndRailwayStationHaveReserveRigRowsWithZeroLevelsDerivedFromTheirSpawnFloors()
    {
        // Release 1.0.0 Phase B (2026-11-28), PLAN-PRISON item 13 and PLAN-RAILWAYSTATION item 12; INFERRED by the 4.4 m rule, not measured (the first host raid compares
        // ZeroLevelOverride values). Prison's 20 spawn markers stand at y -0.46 (south pocket) and 4.11..4.18 (north pocket): -0.46 - 4.4 = -4.86, started at -4.9. Railway
        // Station's stand at y -0.56 and 0.53..0.54: -0.56 - 4.4 = -4.96, started at -5.0. Without these rows an unlisted map silently gets Donor Off and ZeroLevel 0.
        var bowl = Row.Of(ArenaMapRegistry.Bowl.Key);
        var prison = Row.Of(ArenaMapRegistry.Prison.Key);
        Assert.Equal("Reserve_Base_Scripts", prison.Donor);
        Assert.True(prison.UseDonorCameraPrefab);
        Assert.True(prison.ReserveTextureBudget);
        Assert.Equal(-4.9f, prison.ZeroLevel);
        Assert.Equal(bowl with { ZeroLevel = -4.9f }, prison);
        Assert.True(prison.ZeroLevel < -0.46f - 4f);                       // the dome sits well below the lowest spawn floor
        var railway = Row.Of(ArenaMapRegistry.RailwayStation.Key);
        Assert.Equal("Reserve_Base_Scripts", railway.Donor);
        Assert.True(railway.UseDonorCameraPrefab);
        Assert.True(railway.ReserveTextureBudget);
        Assert.Equal(-5.0f, railway.ZeroLevel);
        Assert.Equal(bowl with { ZeroLevel = -5.0f }, railway);
        Assert.True(railway.ZeroLevel < -0.56f - 4f);
        // no Directional light in either map's imported scenes: nothing for the authored-sun keys to scale
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Prison));
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.RailwayStation));
    }

    [Fact]
    public void TheSevenReleasedMapsKeepEveryValueOfTheirRigRowWithTheTwoNewRowsInPlace()
    {
        // The whole row of each released map, spelled out here (values pinned by the tests above and by their released builds) and compared with the table: a Prison or
        // Railway Station condition that leaks into the shared expressions (`bool rig`, the ZeroLevel ternary) moves one of these.
        static Row Reserve(float zero) => new("Reserve_Base_Scripts", zero, 0.025f, true, true, 1f, 1f, 0.5f, 50, 1f, false, 1f);
        Assert.Equal(Equator, Row.Of(ArenaMapRegistry.Equator.Key));
        Assert.Equal(Bay5, Row.Of(ArenaMapRegistry.Bay5.Key));
        Assert.Equal(Reserve(-4.4f), Row.Of(ArenaMapRegistry.AirPit.Key));
        Assert.Equal(Reserve(-4.4f), Row.Of(ArenaMapRegistry.Bowl.Key));
        Assert.Equal(Reserve(-3.7f), Row.Of(ArenaMapRegistry.Iceberg.Key));
        Assert.Equal(Reserve(-8.2f), Row.Of(ArenaMapRegistry.AutoService.Key));
        Assert.Equal(Reserve(1.7f), Row.Of(ArenaMapRegistry.Yard.Key));
        // and the keys the table was never given stay neutral
        Assert.Equal(Neutral, Row.Of("arena_prison_spike"));
        Assert.Equal(Neutral, Row.Of(""));
    }

    [Fact]
    public void EveryOtherCatalogMapKeepsDonorOffAndNeutralValues()
    {
        // Yard (PLAN-YARD item 13) has its own rig row; since its promotion (item 15) it is in All and drops out of the Except.
        // Prison and Railway Station (release 1.0.0 Phase B) have rig rows of their own too and are excluded by key, so the count is the same before and after their promotion.
        var pendingNewMaps = new[] { ArenaMapRegistry.Prison.Key, ArenaMapRegistry.RailwayStation.Key };
        var parked = ArenaMapRegistry.Catalog.Except(ArenaMapRegistry.All).Where(m => !pendingNewMaps.Contains(m.Key)).ToArray();
        Assert.Equal(5, parked.Length);
        foreach (var map in parked) Assert.Equal(Neutral, Row.Of(map.Key));
        Assert.Equal(Neutral, Row.Of("bigmap"));
        Assert.Equal(Neutral, Row.Of(null));
    }

    [Fact]
    public void OnlyTheReleasedMapsAreRigActive()
    {
        var active = ArenaMapRegistry.Catalog.Where(m => MapLightingDefaults.Rig(m.Key).Donor != MapLightingDefaults.OffDonor)
            .Select(m => m.Key);
        // Yard's row exists from PLAN-YARD item 13 on and it joined ArenaMapRegistry.All with item 15: the active rigs are exactly the released set.
        // Prison and Railway Station (release 1.0.0 Phase B) have their rows before their promotion: the union is the released set both before and after it.
        var pendingNewMaps = new[] { ArenaMapRegistry.Prison.Key, ArenaMapRegistry.RailwayStation.Key };
        Assert.Equal(ArenaMapRegistry.All.Select(m => m.Key).Union(pendingNewMaps).Order(), active.Order());
    }

    [Fact]
    public void SunKeysAreBoundOnlyForAMapWithAnAuthoredSun()
    {
        Assert.True(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Equator));
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Bay5));
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.AirPit));
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Bowl)); // no Directional light in its imported scenes
        Assert.False(MapLightingDefaults.BindsAuthoredSunKeys(ArenaMapRegistry.Iceberg)); // likewise: Arena's dusk sun is in the excluded Scripts scene
        // The condition is the descriptor's data, not a map list: Equator is the only map with SunPaths.
        foreach (var map in ArenaMapRegistry.Catalog)
            Assert.Equal(map.SunPaths.Length > 0, MapLightingDefaults.BindsAuthoredSunKeys(map));
        Assert.Equal(new[] { ArenaMapRegistry.Equator.Key },
            ArenaMapRegistry.Catalog.Where(MapLightingDefaults.BindsAuthoredSunKeys).Select(m => m.Key));
        // AirPit really has nothing to scale: no sun scene or path in descriptor, none to mirror in the sidecar.
        Assert.Empty(ArenaMapRegistry.AirPit.SunPaths);
        Assert.Equal(string.Empty, ArenaMapRegistry.AirPit.SunScene);
    }

    static bool Visible(ConfigEntryBase entry) => entry.Description.Tags.OfType<BrowsableAttribute>().Last().Browsable;

    [Fact]
    public void AirPitLightingSectionsAreHiddenForPlayersAndVisibleInDeveloperMode()
    {
        // The real key names the released AirPit binds (WeatherRig, ArenaLightingRepairs, HdrImageTuning, BloomTuning,
        // LightingLab, RainCoverRepairs): one entry per owner section is enough, the rule is by section suffix.
        var cfg = new ConfigFile();
        var entries = new ConfigEntryBase[]
        {
            cfg.Bind("Lighting (arena_airpit)", "Donor", "Reserve_Base_Scripts", "Rig donor"),
            cfg.Bind("Lighting (arena_airpit)", "ZeroLevelOverride", -4.4f, "Rig ZeroLevel"),
            cfg.Bind("Lighting (arena_airpit)", "ExposureCompensationEV", 0f, "HDR"),
            cfg.Bind("Lighting (arena_airpit)", "BloomThreshold", 1.2f, "Bloom"),
            cfg.Bind("LightingLab (arena_airpit)", "ReflectionStrength", 1f, "Lab"),
            cfg.Bind("RainCoverLab (arena_airpit)", "CoverAll", false, "Rain lab"),
        };
        var parked = cfg.Bind("Lighting (arena_airpit2)", "Donor", "Off", "Air Pit 2.0 stays parked");
        MapConfigVisibility.Apply(cfg, false);
        foreach (var entry in entries) Assert.False(Visible(entry), entry.Definition.Section + "/" + entry.Definition.Key);
        MapConfigVisibility.Apply(cfg, true);
        foreach (var entry in entries) Assert.True(Visible(entry), entry.Definition.Section + "/" + entry.Definition.Key);
        Assert.False(Visible(parked));
    }
}
