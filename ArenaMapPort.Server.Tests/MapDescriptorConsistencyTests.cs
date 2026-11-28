using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Multimap generalization (docs/progress/multimap-generalize.md), §1's own acceptance
/// criterion: <see cref="ArenaMapRegistry.Equator"/>'s fields are read directly off
/// <see cref="ArenaEquatorLocation"/>'s own consts/statics (not re-declared as independent
/// literals), so byte-for-byte drift between the two is structurally impossible — but this test
/// still exists as the project's own established cross-check pattern (the same "duplicated table,
/// diffed against the built artifact" idiom validate_bundle_roundtrip.py/validate_preset.py
/// already use on the Python side) and as a regression guard if a future edit ever changes
/// ArenaMapRegistry.Equator to a literal instead of a reference.
/// </summary>
public class MapDescriptorConsistencyTests
{
    [Fact]
    public void Equator_Descriptor_MatchesArenaEquatorLocationConsts()
    {
        var map = ArenaMapRegistry.Equator;

        Assert.Equal(ArenaEquatorLocation.Key, map.Key);
        Assert.Equal(ArenaEquatorLocation.IdField, map.IdField);
        Assert.Equal(ArenaEquatorLocation.PresetBundleKey, map.PresetBundleKey);
        Assert.Equal(ArenaEquatorLocation.PresetAssetName, map.PresetAssetName);
        Assert.Equal(ArenaEquatorLocation.ScenesBundleKey, map.ScenesBundleKey);
        Assert.Equal(ArenaEquatorLocation.NavMeshBundleKey, map.NavMeshBundleKey);
        Assert.Equal(ArenaEquatorLocation.ScriptsSceneName, map.ScriptsSceneName);
        Assert.Equal(ArenaEquatorLocation.AllSceneNames, map.AllSceneNames);
    }

    // The three bundle-filename helpers are what BundleHost.cs/NavMeshInstaller.cs/Plugin.cs/
    // BuildBundles.cs all key off — must resolve to exactly the pre-generalization literals
    // ("arena_equator_preset.bundle" etc.), not just "the served key's basename, whatever that
    // computes to".
    [Fact]
    public void Equator_BundleFileNames_MatchThePreGeneralizationLiterals()
    {
        var map = ArenaMapRegistry.Equator;

        Assert.Equal("arena_equator_preset.bundle", map.PresetBundleFileName);
        Assert.Equal("arena_equator_scenes.bundle", map.ScenesBundleFileName);
        Assert.Equal("arena_equator_navmesh.bundle", map.NavMeshBundleFileName);
    }

    [Fact]
    public void Equator_DbBaseJsonPath_IsMapScoped()
    {
        Assert.Equal("arena_equator/base.json", ArenaMapRegistry.Equator.DbBaseJsonPath);
    }

    // Spawn barriers are authored by hierarchy path only for the walked maps (Bay5, AirPit, Bowl; Equator's list is empty since 2026-10-23).
    // Every remaining map keeps the empty default until its own barriers have been checked.
    // A path is a root object name followed by optional "/"-separated children, so a single segment
    // (AirPit's BUS_DOORS and PASSPORT_CONTROL_DOORS gate groups) is a valid root path and AirPit's two
    // portal gates are ordinary nested paths; empty paths and empty segments ("a//b", leading or trailing
    // "/") are not.
    [Fact]
    public void OpenedBarriers_WalkedMapsNamePaths_OtherMapsNone()
    {
        // Equator (2026-10-23, docs/progress/equator-booth-spawns.md): no opened barriers. The FCK roller shutter stays a wall
        // as in Arena (LevelBorder (83) walls it off); the booth doors are opened by the names of their leaves, not as barriers.
        Assert.Empty(ArenaMapRegistry.Equator.OpenedBarriers);
        // Bay5 (2026-10-23): every gate Arena moves; the depot path is one entry for two sibling instances. Door_01 (3) is not one
        // (user decision 2026-10-24: Arena authors no motion and no sound for it, a tarp stands in its doorway; it stays shut).
        Assert.Equal(new[]
        {
            "WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (2)",
            "WAREHOUSE_DOORS (1)/Bay5_Warehouse_Gate_Door_01 (4)",
            "WAREHOUSE_DOORS (1)/One_man_Door",
            "OLD_WAREHOUSE_DOORS/Gates_Depot_Frame",
        }, ArenaMapRegistry.Bay5.OpenedBarriers);
        Assert.Equal(new[]
        {
            "BUS_DOORS",
            // the passport control (16 lane turnstiles + the red lane sheets) is the north team box's HELD gate since
            // 2026-10-17: closed at raid start in every mode, opened only by SpawnGates.Release (HeldGates below)
            "PASSPORT_CONTROL_DOORS",
            "PASSPORT_CONTROL_EMISSIVE",
            // the two portal gates of the z 50.5 facade (host raid 1, 2026-10-12): non-root paths into the main scene
            "SBG_Arena_AirPit_ShootOut/SOO/Prison_Metal_Fence_01 (2)",
            "SBG_Arena_AirPit_ShootOut/SOO/Prison_Metal_Fence_01 (3)",
            // the six closed shop shells of the ShootOut build (furnished shops imported from Arena_Airpit_Main_hall,
            // 2026-10-12 late): the first BUILDING sibling under SOO_LOD0, no frame-named parts
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/Airport_Shop_BS_closed_closed",
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/DonB_Ramen_closed",
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/DonB_Ramen_closed (1)",
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_01_closed",
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_02_closed",
            "SBG_Arena_AirPit_ShootOut/SOO_LOD0/BUILDING/TH_Roll_door_03_closed",
            // the three layer-0 blockout panels over the south-west shop's roll-door lines (host raid 2026-10-13)
            "SBG_Arena_AirPit_ShootOut/SOO/Cube (10) Group",
        }, ArenaMapRegistry.AirPit.OpenedBarriers);
        // Bowl (PLAN-BOWL item 7, 2026-10-18): the two GateEntity roots of Arena_Bowl_TeamFight_DesignStuff; each pocket
        // has two independent exits (gate + BTR east, gate + ambulance west), so every direct child opens at raid start.
        Assert.Equal(new[] { "DOORS_SPAWN_A", "DOORS_SPAWN_B" }, ArenaMapRegistry.Bowl.OpenedBarriers);
        // Iceberg (PLAN-ICEBERG item 9/12, 2026-10-30): one barrier per GATE of Arena_Sanatorium_CheckPoint_DesignStuff's DOORS (the rows of
        // tools/maps/iceberg.doors.json name the gates, and a row matches its barrier by the exact string): the Bear pocket's two sliding gates, the
        // Usec pocket's three, and the rotating gate. The sliding gates of a group share one name; the rows' `at` tells them apart.
        Assert.Equal(new[]
        {
            "DOORS/GATES_A/sanatorium_resp_gate",
            "DOORS/GATES_B/sanatorium_resp_gate",
            "DOORS/GATES_B/Sanatorium_CheckPoint_Gate",
        }, ArenaMapRegistry.Iceberg.OpenedBarriers);
        // Autoservice (PLAN-AUTOSERVICE item 8, 2026-11-11; Catalog only until item 12): the four gate units of its DOORS, the paths the rows of
        // tools/maps/autoservice.doors.json name.
        Assert.Equal(new[]
        {
            "DOORS/big_gate_metal",
            "DOORS/equator_roller_shutters_01",
            "DOORS/roller_shutters_techlight_01",
            "DOORS/roller_shutters_techlight_01 (1)",
        }, ArenaMapRegistry.AutoService.OpenedBarriers);
        // Yard (PLAN-YARD item 10, 2026-11-21; in the released set since item 15): the two gate units of its DOORS, the paths the rows of tools/maps/yard.doors.json name:
        // the north pocket's swing gate (two leaves) and the south pocket's rising gondola.
        Assert.Equal(new[] { "DOORS/Metal_gate_1", "DOORS/Construction_Cradle_02" }, ArenaMapRegistry.Yard.OpenedBarriers);
        // Prison (release 1.0.0, PLAN-PRISON item 10, 2026-11-28; in the released set since the 1.0.0 promotion): the two gate units of its DOORS, the paths the rows of tools/maps/prison.doors.json
        // name: the north pocket's portcullis and the south pocket's tower gate (PrisonMapTests pins the sidecar mirror).
        Assert.Equal(new[] { "DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate" }, ArenaMapRegistry.Prison.OpenedBarriers);
        // Railway Station (release 1.0.0, PLAN-RAILWAYSTATION item 9, 2026-11-28; in the released set since the 1.0.0 promotion): the four sliding gates of its DOORS, the unit paths the rows of
        // tools/maps/railwaystation.doors.json name (two leaves each; RailwayStationMapTests pins the sidecar mirror).
        Assert.Equal(new[] { "DOORS/Sliding_Doors (1)", "DOORS/Sliding_Doors (2)", "DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (4)" }, ArenaMapRegistry.RailwayStation.OpenedBarriers);
        var walked = new[] { ArenaMapRegistry.Equator, ArenaMapRegistry.Bay5, ArenaMapRegistry.AirPit, ArenaMapRegistry.Bowl, ArenaMapRegistry.Iceberg, ArenaMapRegistry.AutoService, ArenaMapRegistry.Yard, ArenaMapRegistry.Prison, ArenaMapRegistry.RailwayStation };
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            Assert.NotNull(map.OpenedBarriers);
            Assert.All(map.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), $"{map.Key}: malformed opened_barriers path '{path}'"));
            Assert.Equal(map.OpenedBarriers.Length, map.OpenedBarriers.Distinct().Count());
            if (!walked.Contains(map))
            {
                Assert.Empty(map.OpenedBarriers);
            }
        }
    }

    // A hierarchy path as BoothDoorRepairs.FindByPath and BakeNavMesh.ResolveHierarchyPaths read it.
    private static bool IsHierarchyPath(string? path) =>
        !string.IsNullOrWhiteSpace(path) && path.Split('/').All(segment => segment.Length > 0 && segment == segment.Trim());

    // 2026-10-12 (host raid 4): AirPit's invisible walls follow Arena's TeamFight outline, a closed ring of twelve
    // segments whose bounding box is the bake volume. AuthoredBorderRepairs raises one box per segment at raid start.
    [Fact]
    public void AuthoredBorders_FormAirPitsClosedOutline_OtherMapsNone()
    {
        var borders = ArenaMapRegistry.AirPit.AuthoredBorders;
        Assert.Equal(12, borders.Length);
        Assert.Equal(borders.Length, borders.Select(b => b.Name).Distinct().Count());
        float minX = float.MaxValue, maxX = float.MinValue, minZ = float.MaxValue, maxZ = float.MinValue;
        for (var i = 0; i < borders.Length; i++)
        {
            var b = borders[i];
            var next = borders[(i + 1) % borders.Length];
            Assert.True(b.Name.Length > 0 && b.Name.Trim() == b.Name, b.Name);
            Assert.All(new[] { b.X0, b.Z0, b.X1, b.Z1, b.MinY, b.MaxY }, v => Assert.True(float.IsFinite(v), b.Name));
            Assert.True(b.MinY < b.MaxY, b.Name);
            Assert.True(MathF.Sqrt((b.X1 - b.X0) * (b.X1 - b.X0) + (b.Z1 - b.Z0) * (b.Z1 - b.Z0)) >= 1f, $"{b.Name}: shorter than 1 m");
            Assert.True(b.X1 == next.X0 && b.Z1 == next.Z0, $"{b.Name} does not meet {next.Name}"); // closed ring
            minX = MathF.Min(minX, MathF.Min(b.X0, b.X1)); maxX = MathF.Max(maxX, MathF.Max(b.X0, b.X1));
            minZ = MathF.Min(minZ, MathF.Min(b.Z0, b.Z1)); maxZ = MathF.Max(maxZ, MathF.Max(b.Z0, b.Z1));
        }
        // Bots get no mesh beyond the walls: the bake volume hugs the outline's bounding box to within 1 m on every
        // edge (the north again since 2026-10-17: the original north team box lies behind the held passport gate).
        var bounds = ArenaMapRegistry.AirPit.BakeBounds;
        Assert.InRange(bounds[0], minX - 1f, minX + 1f); Assert.InRange(bounds[1], maxX - 1f, maxX + 1f);
        Assert.InRange(bounds[4], minZ - 1f, minZ + 1f); Assert.InRange(bounds[5], maxZ - 1f, maxZ + 1f);
        // Every spawn and exit of the map lies inside the outline's box (the walls must not shut a spawn out).
        foreach (var exit in ArenaMapRegistry.AirPit.Exits)
        {
            Assert.InRange(exit.X, minX, maxX); Assert.InRange(exit.Z, minZ, maxZ);
        }
        foreach (var map in ArenaMapRegistry.Catalog.Where(m => !ReferenceEquals(m, ArenaMapRegistry.AirPit)))
        {
            Assert.Empty(map.AuthoredBorders);
        }
    }

    // 2026-11-21 (PLAN-YARD item 10 part 2): the oriented border walls of LevelBorderBoxRepairs are Arena's Scripts-scene cubes, which no package
    // imports; every map without such rows keeps the default (none), so the repair never runs for the six maps released before Yard. YardMapTests pins Yard's rows against the sidecar.
    // 2026-11-28 (release 1.0.0 Phase A): Prison's nine Scripts-scene cubes are the second set (tools/maps/prison.borders.json, mirrored by validate_map_descriptors.py);
    // Prison joined the released set with the promotion of release 1.0.0 (2026-11-28), so the released set below names Yard and Prison.
    [Fact]
    public void LevelBorderBoxes_ExistForYardAndPrisonOnly()
    {
        Assert.Equal(104, ArenaMapRegistry.Yard.LevelBorderBoxes.Length);
        Assert.Equal(9, ArenaMapRegistry.Prison.LevelBorderBoxes.Length);
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            Assert.NotNull(map.LevelBorderBoxes);
            bool hasRows = ReferenceEquals(map, ArenaMapRegistry.Yard) || ReferenceEquals(map, ArenaMapRegistry.Prison);
            Assert.Equal(hasRows, map.LevelBorderBoxes.Length > 0);
        }
        // the released set (Yard joined it at item 15, Prison with the promotion of release 1.0.0; the repair still never runs for the six maps released before Yard, nor for Railway Station)
        Assert.Equal(new[] { "arena_yard", "arena_prison" }, ArenaMapRegistry.All.Where(m => m.LevelBorderBoxes.Length > 0).Select(m => m.Key).ToArray());
        Assert.Equal(ArenaMapRegistry.Yard, ArenaMapRegistry.All[^3]);
        Assert.Equal(ArenaMapRegistry.Prison, ArenaMapRegistry.All[^2]);
    }

    // 2026-10-13: the passport-hall lamp fill (LampFillRepairs) is AirPit's alone; every other map keeps the default (none),
    // so nothing is cloned on Equator, Bay5 or a parked map.
    [Fact]
    public void LampFill_ExistsForAirPitOnly()
    {
        Assert.NotNull(ArenaMapRegistry.AirPit.LampFill);
        foreach (var map in ArenaMapRegistry.Catalog.Where(m => !ReferenceEquals(m, ArenaMapRegistry.AirPit)))
        {
            Assert.Null(map.LampFill);
        }
    }

    // PLAN-AIRPIT item 8: the bake-only inputs exist for AirPit, Bowl and Iceberg (the last two joined later); Equator's and Bay5's NavMesh bake keeps its
    // renderer-union volume, its every-layer mask and no exclusion, which is what their shipped bundles were built with.
    [Fact]
    public void NavMeshBakeInputs_ExistForAirPitBowlAndIcebergOnly()
    {
        var airPit = ArenaMapRegistry.AirPit;
        var bowl = ArenaMapRegistry.Bowl;
        // 2026-10-12 host raid 1: the four bake-only exclusions (shop shutters, a fence) let the NavMesh run through
        // solids that stay in the scene; the walk test stopped at the DonB_Ramen shutter. AirPit now bakes every
        // solid and opens the two portal gates instead (OpenedBarriers), so the list is empty by design. The six
        // closed shop shells joined the list when the furnished shops came in from Arena_Airpit_Main_hall, and the
        // layer-0 blockout panels over the south-west roll doors after the first host raid on that build.
        Assert.Empty(airPit.NavMeshBakeExclusions);
        Assert.Equal(12, airPit.OpenedBarriers.Length);
        Assert.All(airPit.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        Assert.Equal(airPit.OpenedBarriers.Length, airPit.OpenedBarriers.Distinct().Count());
        Assert.Contains("PASSPORT_CONTROL_DOORS", airPit.OpenedBarriers); // the held north gate: out of the bake, closed at raid start
        // The AABB of the authored borders (Arena's TeamFight outline) rounded outwards (z 83 vs the outline's 83.6).
        Assert.Equal(new[] { -57.0f, 37.0f, -2.0f, 8.0f, -83.0f, 83.0f }, airPit.BakeBounds);
        // min < max per axis: [min_x, max_x, min_y, max_y, min_z, max_z]
        for (var axis = 0; axis < 3; axis++)
            Assert.True(airPit.BakeBounds[2 * axis] < airPit.BakeBounds[2 * axis + 1]);
        // A bake exclusion that is also a barrier would be dropped twice and say two different things about the runtime.
        Assert.DoesNotContain(airPit.NavMeshBakeExclusions, p => airPit.OpenedBarriers.Any(b => p == b || p.StartsWith(b + "/")));

        // Bowl (PLAN-BOWL item 7 analysis, 2026-10-18): Arena's mesh spans x -63.8..59.6, y 0.04..9.25, z -79.5..8.8,
        // the box adds about 2 m and keeps the guard-tower tops (y max 10); Arena's own mask 9/11/18/30 plus 29 because
        // the kept border cubes are baked as walls; the one exclusion is the 165 x 144 m under-floor slab.
        Assert.Equal(new[] { "Arena_Bowl_LevelBorders/Cube" }, bowl.NavMeshBakeExclusions);
        Assert.Equal(new[] { -66.0f, 62.0f, -2.0f, 10.0f, -82.0f, 11.0f }, bowl.BakeBounds);
        Assert.Equal(new[] { 9, 11, 18, 29, 30 }, bowl.NavMeshBakeLayers);
        Assert.True(bowl.KeepLevelBorders);
        for (var axis = 0; axis < 3; axis++)
            Assert.True(bowl.BakeBounds[2 * axis] < bowl.BakeBounds[2 * axis + 1]);
        Assert.DoesNotContain(bowl.NavMeshBakeExclusions, p => bowl.OpenedBarriers.Any(b => p == b || p.StartsWith(b + "/")));

        // Iceberg (PLAN-ICEBERG item 9/12, 2026-10-30): the 365 border cubes span x -60.11..119.53, z -128.87..-34.86 (the box adds 1.4 to 2.1 m);
        // y -3..8 keeps the solid KillTrigger (top y -6.14) out and cuts the cube-top islands; Arena's own mask 9/11/13/18/30 plus 29 for the kept cubes;
        // no exclusion, and the three gates are unit-level barriers (test_iceberg_bake_inputs pins the numbers and the geometry).
        var iceberg = ArenaMapRegistry.Iceberg;
        Assert.Empty(iceberg.NavMeshBakeExclusions);
        Assert.Equal(new[] { -62.0f, 121.0f, -3.0f, 8.0f, -131.0f, -33.0f }, iceberg.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, iceberg.NavMeshBakeLayers);
        Assert.True(iceberg.KeepLevelBorders);
        Assert.Equal(3, iceberg.OpenedBarriers.Length);
        Assert.All(iceberg.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        for (var axis = 0; axis < 3; axis++)
            Assert.True(iceberg.BakeBounds[2 * axis] < iceberg.BakeBounds[2 * axis + 1]);
        Assert.DoesNotContain(iceberg.NavMeshBakeExclusions, p => iceberg.OpenedBarriers.Any(b => p == b || p.StartsWith(b + "/")));

        // Autoservice (PLAN-AUTOSERVICE item 8, 2026-11-11): the 372 border cubes span x -413.15..-332.55, z 465.67..512.99 (the box adds 1.5 to 2.0 m);
        // y -5..2 is 1.2 m below Arena's lowest floor (-3.82) and above its highest (-0.43) plus the agent; Arena's own mask 9/11/13/18/30 plus 29; no
        // exclusion (test_autoservice_bake_inputs pins the numbers and the oracle runs behind them).
        var autoService = ArenaMapRegistry.AutoService;
        Assert.Empty(autoService.NavMeshBakeExclusions);
        Assert.Equal(new[] { -415.0f, -331.0f, -5.0f, 2.0f, 464.0f, 515.0f }, autoService.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, autoService.NavMeshBakeLayers);
        Assert.True(autoService.KeepLevelBorders);
        Assert.Equal(4, autoService.OpenedBarriers.Length);
        Assert.All(autoService.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        for (var axis = 0; axis < 3; axis++)
            Assert.True(autoService.BakeBounds[2 * axis] < autoService.BakeBounds[2 * axis + 1]);
        Assert.DoesNotContain(autoService.NavMeshBakeExclusions, p => autoService.OpenedBarriers.Any(b => p == b || p.StartsWith(b + "/")));

        // Yard (PLAN-YARD item 10 part 1, 2026-11-21): Arena's own surface volume rounded outward (x -67..21), z -1 (the south band behind the Respawn building's long wall is a
        // walled-off island) to 162, y 4..14 (the decks reach 10.65, nothing walkable above 14 joins the yard); Arena's mask 9/11/13/18/30 plus 29 for the 11 kept TeamFight cubes
        // plus 0 for the excavator; no exclusion (YardMapTests and test_yard_bake_inputs pin the numbers and the oracle runs behind them).
        var yard = ArenaMapRegistry.Yard;
        Assert.Empty(yard.NavMeshBakeExclusions);
        Assert.Equal(new[] { -67.0f, 21.0f, 4.0f, 14.0f, -1.0f, 162.0f }, yard.BakeBounds);
        Assert.Equal(new[] { 0, 9, 11, 13, 18, 29, 30 }, yard.NavMeshBakeLayers);
        Assert.True(yard.KeepLevelBorders);
        Assert.Equal(2, yard.OpenedBarriers.Length);
        Assert.All(yard.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        for (var axis = 0; axis < 3; axis++)
            Assert.True(yard.BakeBounds[2 * axis] < yard.BakeBounds[2 * axis + 1]);
        Assert.DoesNotContain(yard.NavMeshBakeExclusions, p => yard.OpenedBarriers.Any(b => p == b || p.StartsWith(b + "/")));

        // Prison (PLAN-PRISON item 10, 2026-11-28; in the released set since the 1.0.0 promotion): x and z are the plan's box, y -3..12 (the main floor spans -1.85..8.45, the sea plane lies at
        // -3.5); Arena's mask 9/11/13/18/30 plus 29 for the 176 kept TeamFight cubes, no layer 0, no exclusion (PrisonMapTests and test_prison_bake_inputs pin the numbers).
        var prison = ArenaMapRegistry.Prison;
        Assert.Empty(prison.NavMeshBakeExclusions);
        Assert.Equal(new[] { -75.0f, 45.0f, -3.0f, 12.0f, -113.0f, 10.0f }, prison.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, prison.NavMeshBakeLayers);
        Assert.True(prison.KeepLevelBorders);
        Assert.Equal(2, prison.OpenedBarriers.Length);
        Assert.All(prison.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        for (var axis = 0; axis < 3; axis++)
            Assert.True(prison.BakeBounds[2 * axis] < prison.BakeBounds[2 * axis + 1]);

        // Railway Station (PLAN-RAILWAYSTATION item 9, 2026-11-28; in the released set since the 1.0.0 promotion): x and z enclose Arena's surface volume, y -3..9 (the highest standing point is 7.15);
        // Arena's mask 9/11/13/18/30 plus 29 for the 140 kept TeamFight cubes, no layer 0, no exclusion (RailwayStationMapTests and test_railwaystation_bake_inputs pin the numbers).
        var railway = ArenaMapRegistry.RailwayStation;
        Assert.Empty(railway.NavMeshBakeExclusions);
        Assert.Equal(new[] { -70.0f, 86.0f, -3.0f, 9.0f, -38.0f, 38.0f }, railway.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, railway.NavMeshBakeLayers);
        Assert.True(railway.KeepLevelBorders);
        Assert.Equal(4, railway.OpenedBarriers.Length);
        Assert.All(railway.OpenedBarriers, path => Assert.True(IsHierarchyPath(path), path));
        for (var axis = 0; axis < 3; axis++)
            Assert.True(railway.BakeBounds[2 * axis] < railway.BakeBounds[2 * axis + 1]);

        foreach (var map in ArenaMapRegistry.Catalog.Where(m => !ReferenceEquals(m, airPit) && !ReferenceEquals(m, bowl) && !ReferenceEquals(m, iceberg) && !ReferenceEquals(m, autoService) && !ReferenceEquals(m, yard) && !ReferenceEquals(m, prison) && !ReferenceEquals(m, railway)))
        {
            Assert.Empty(map.NavMeshBakeExclusions);
            Assert.Empty(map.BakeBounds);
            Assert.Empty(map.NavMeshBakeLayers);
        }
        foreach (var map in new[] { airPit, bowl, iceberg, autoService, yard, prison, railway })
        {
            Assert.All(map.NavMeshBakeLayers, layer => Assert.InRange(layer, 0, 31));
            Assert.DoesNotContain(4, map.NavMeshBakeLayers); // Water is never collected
        }
    }

    [Fact]
    public void Registry_HasNoDuplicateKeysOrIdFields()
    {
        var keys = new HashSet<string>();
        var idFields = new HashSet<string>();
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            Assert.True(keys.Add(map.Key), $"duplicate map key: {map.Key}");
            Assert.True(idFields.Add(map.IdField), $"duplicate map IdField: {map.IdField}");
        }
    }

    [Theory]
    [MemberData(nameof(LocationRegistrationTests.AllMaps), MemberType = typeof(LocationRegistrationTests))]
    public void IdField_Is24LowercaseHexChars(ArenaMapDescriptor map)
    {
        Assert.Matches("^[0-9a-f]{24}$", map.IdField);
    }

    [Theory]
    [MemberData(nameof(LocationRegistrationTests.AllMaps), MemberType = typeof(LocationRegistrationTests))]
    public void EveryMap_ScriptsSceneIsFirstInAllSceneNames(ArenaMapDescriptor map)
    {
        Assert.NotEmpty(map.AllSceneNames);
        Assert.Equal(map.ScriptsSceneName, map.AllSceneNames[0]);
    }

    // 2026-10-18 (Bowl, docs/PLAN-BOWL.md): a map may keep Arena's layer-29 LevelBorder cubes as its play-area bound.
    // The flag mirrors the sidecar's keep_level_borders (JsonUtility default false), only Bowl and Iceberg set it, and such a map
    // must let the bake collect layer 29 (BakeNavMesh.NonPhysicalLayerReason then treats the cubes as walls).
    [Fact]
    public void KeepLevelBorders_MirrorsTheSidecar_AndBakesLayer29()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            var name = map.Key["arena_".Length..] + ".json";
            string? path = null;
            for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            {
                var candidate = Path.Combine(dir.FullName, "tools", "maps", name);
                if (!File.Exists(candidate)) continue;
                path = candidate;
                break;
            }
            Assert.NotNull(path);
            using var document = JsonDocument.Parse(File.ReadAllText(path!));
            bool sidecar = document.RootElement.TryGetProperty("keep_level_borders", out var keep) && keep.GetBoolean();
            Assert.Equal(sidecar, map.KeepLevelBorders);
            Assert.Equal(map == ArenaMapRegistry.Bowl || map == ArenaMapRegistry.Iceberg || map == ArenaMapRegistry.AutoService || map == ArenaMapRegistry.Yard || map == ArenaMapRegistry.Prison || map == ArenaMapRegistry.RailwayStation, map.KeepLevelBorders);
            if (map.KeepLevelBorders)
                Assert.True(map.NavMeshBakeLayers.Length == 0 || map.NavMeshBakeLayers.Contains(29));
        }
    }

    // 2026-10-17 (the original AirPit north team box): which opened barriers a mode plugin may hold (StartGates) and
    // which stay closed until SpawnGates.Release (HeldGates). Equator and Bay5 declare neither, so every barrier of
    // theirs is a start gate, exactly as before.
    [Fact]
    public void SpawnGateRoles_AirPitHoldsOnlyTheBusDoors_AndKeepsThePassportControlClosed()
    {
        var airPit = ArenaMapRegistry.AirPit;
        Assert.Equal(new[] { "BUS_DOORS" }, airPit.StartGates);
        Assert.Equal(new[] { "PASSPORT_CONTROL_DOORS", "PASSPORT_CONTROL_EMISSIVE" }, airPit.HeldGates);
        Assert.Equal(ArenaGateRole.Start, airPit.GateRoleOf("BUS_DOORS"));
        Assert.Equal(ArenaGateRole.Held, airPit.GateRoleOf("PASSPORT_CONTROL_DOORS"));
        Assert.Equal(ArenaGateRole.Held, airPit.GateRoleOf("PASSPORT_CONTROL_EMISSIVE"));
        Assert.Equal(9, airPit.OpenedBarriers.Count(p => airPit.GateRoleOf(p) == ArenaGateRole.Plain)); // fences, shells, panels
        Assert.Equal(ArenaGateRole.Plain, airPit.GateRoleOf("not a barrier at all"));
        // Bowl (PLAN-BOWL item 7): both gate roots are start gates (a mode plugin's hold keeps all four parts closed),
        // Arena keeps no Bowl box closed in TeamFight, so there are no held gates.
        var bowl = ArenaMapRegistry.Bowl;
        Assert.Equal(new[] { "DOORS_SPAWN_A", "DOORS_SPAWN_B" }, bowl.StartGates);
        Assert.Empty(bowl.HeldGates);
        Assert.All(bowl.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, bowl.GateRoleOf(p)));
        // Iceberg (PLAN-ICEBERG item 12): the three unit-level gate paths of its doors sidecar are all start gates; nothing stays closed after the release.
        var iceberg = ArenaMapRegistry.Iceberg;
        var icebergGates = new[] { "DOORS/GATES_A/sanatorium_resp_gate", "DOORS/GATES_B/sanatorium_resp_gate", "DOORS/GATES_B/Sanatorium_CheckPoint_Gate" };
        Assert.Equal(icebergGates, iceberg.OpenedBarriers);
        Assert.Equal(icebergGates, iceberg.StartGates);
        Assert.Empty(iceberg.HeldGates);
        Assert.All(iceberg.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, iceberg.GateRoleOf(p)));
        // Autoservice (PLAN-AUTOSERVICE item 8): the four gate units of its DOORS are all start gates; nothing stays closed after the release.
        var autoService = ArenaMapRegistry.AutoService;
        Assert.Equal(autoService.OpenedBarriers, autoService.StartGates);
        Assert.Empty(autoService.HeldGates);
        Assert.All(autoService.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, autoService.GateRoleOf(p)));
        // Yard (PLAN-YARD item 10): the two gate units are start gates; nothing stays closed after the release.
        var yard = ArenaMapRegistry.Yard;
        Assert.Equal(yard.OpenedBarriers, yard.StartGates);
        Assert.Empty(yard.HeldGates);
        Assert.All(yard.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, yard.GateRoleOf(p)));
        // Prison (PLAN-PRISON item 10): the two gate units are start gates; nothing stays closed after the release.
        var prison = ArenaMapRegistry.Prison;
        Assert.Equal(prison.OpenedBarriers, prison.StartGates);
        Assert.Empty(prison.HeldGates);
        Assert.All(prison.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, prison.GateRoleOf(p)));
        // Railway Station (PLAN-RAILWAYSTATION item 9): the four sliding gates are start gates; nothing stays closed after the release.
        var railway = ArenaMapRegistry.RailwayStation;
        Assert.Equal(railway.OpenedBarriers, railway.StartGates);
        Assert.Empty(railway.HeldGates);
        Assert.All(railway.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, railway.GateRoleOf(p)));
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            Assert.All(map.StartGates, p => Assert.Contains(p, map.OpenedBarriers));
            Assert.All(map.HeldGates, p => Assert.Contains(p, map.OpenedBarriers));
            Assert.Empty(map.StartGates.Intersect(map.HeldGates));
            if (ReferenceEquals(map, airPit) || ReferenceEquals(map, bowl) || ReferenceEquals(map, iceberg) || ReferenceEquals(map, autoService) || ReferenceEquals(map, yard) || ReferenceEquals(map, prison) || ReferenceEquals(map, railway)) continue;
            Assert.Empty(map.StartGates);
            Assert.Empty(map.HeldGates);
            Assert.All(map.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, map.GateRoleOf(p)));
        }
    }
}
