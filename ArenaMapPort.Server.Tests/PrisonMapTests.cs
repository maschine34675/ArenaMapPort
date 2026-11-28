using System.Text.Json;
using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Release 1.0.0, PLAN-PRISON item 10 (docs/progress/prison-release.md, 2026-11-28): tools/maps/prison.json, prison.exits.json, prison.doors.json, prison.monitors.json
/// and prison.borders.json are the single sources of Prison's identity, bake inputs, exits, gate poses, score monitors and level-border walls, and the compiled
/// descriptor (what the client reads) must say exactly what they say. Prison ("Arena: Fort", Arena's Arena_Prison family) joined <see cref="ArenaMapRegistry.All"/> with the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28, with Railway Station), after Yard; db/arena_prison/base.json is what
/// make_base_json.py generated from the same sidecars: the second half of this file checks it the way YardMapTests checks Yard's. Modelled on YardMapTests; the sidecar numbers
/// themselves are pinned on the Python side (test_prison_bake_inputs, test_prison_spawns, test_door_poses, test_score_monitors, test_gate_sounds, test_level_borders).
/// The door-pose and score-monitor rows are also covered by the Theories of DoorPoseSidecarTests and ScoreMonitorSidecarTests (Prison is one of their maps).
/// </summary>
public sealed class PrisonMapTests
{
    private static string Sidecar(string name)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "tools", "maps", name);
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException(name);
    }

    private static JsonDocument Load(string name) => JsonDocument.Parse(File.ReadAllText(Sidecar(name)));

    private static float[] Floats(JsonElement array) => array.EnumerateArray().Select(v => v.GetSingle()).ToArray();

    private static string[] Strings(JsonElement array) => array.EnumerateArray().Select(v => v.GetString()!).ToArray();

    private static readonly ArenaMapDescriptor Prison = ArenaMapRegistry.Prison;

    [Fact]
    public void IdentityIsTheDecidedOneNotTheSpike()
    {
        using var sidecar = Load("prison.json");
        var root = sidecar.RootElement;
        Assert.Equal("Arena: Fort", Prison.LocaleName);                              // the lead's default (Arena's own name for the place), not the user's word; the key stays arena_prison
        Assert.Equal(root.GetProperty("locale_name").GetString(), Prison.LocaleName);
        Assert.Equal(root.GetProperty("locale_description").GetString(), Prison.LocaleDescription);
        Assert.Equal(root.GetProperty("key").GetString(), Prison.Key);
        Assert.Equal(root.GetProperty("scripts_scene_name").GetString(), Prison.ScriptsSceneName);
        Assert.Equal(root.GetProperty("id_field").GetString(), Prison.IdField);
        Assert.Equal(root.GetProperty("infiltration_name").GetString(), Prison.InfiltrationName);
        Assert.Equal(root.GetProperty("icon_x").GetInt32(), Prison.IconX);
        Assert.Equal(root.GetProperty("icon_y").GetInt32(), Prison.IconY);
        Assert.Equal(root.GetProperty("db_base_json_path").GetString(), Prison.DbBaseJsonPath);
        Assert.Equal(Strings(root.GetProperty("all_scene_names")), Prison.AllSceneNames);
        Assert.Equal("arena_prison", Prison.Key);
        Assert.Equal("1da5bcb15506b795f1e8bd82", Prison.IdField);
        Assert.Equal("ArenaPrison", Prison.InfiltrationName);
        Assert.Equal((234, 731), (Prison.IconX, Prison.IconY));                      // Arena's measured position (markers.json); no display shift
        // The port's own fallback words (the official text is in the ignored pack and wins when it is there): factual, ASCII, no spike wording.
        Assert.DoesNotContain("spike", Prison.LocaleName, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("Internal test build", Prison.LocaleDescription, StringComparison.OrdinalIgnoreCase);
        Assert.All(Prison.LocaleDescription, c => Assert.InRange(c, ' ', '~'));
        Assert.Contains("EFT Arena", Prison.LocaleDescription);
        Assert.True(Prison.UsesServerTime);                                          // decision of release 1.0.0: server time
        Assert.Equal(root.GetProperty("uses_server_time").GetBoolean(), Prison.UsesServerTime);
        Assert.False(Prison.UsesFixedStartTimes);
    }

    private static string BaseJsonPath => Path.Combine(AppContext.BaseDirectory, "db", "arena_prison", "base.json");

    private static float[] PositionOf(JsonElement spawnPoint)
    {
        var p = spawnPoint.GetProperty("Position");
        return new[] { p.GetProperty("x").GetSingle(), p.GetProperty("y").GetSingle(), p.GetProperty("z").GetSingle() };
    }

    [Fact]
    public void PrisonIsInTheReleasedSetAndItsBaseJsonSaysTheDescriptor()
    {
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        Assert.Contains(Prison, ArenaMapRegistry.All);
        Assert.Contains(Prison, ArenaMapRegistry.Catalog);
        Assert.Contains("arena_prison", ArenaMapRegistry.All.Select(m => m.Key));
        Assert.Equal(Prison, ArenaMapRegistry.All[^2]);                              // joined after Yard, before Railway Station (the lock-step promotion of release 1.0.0)
        Assert.Equal(ArenaMapRegistry.Yard, ArenaMapRegistry.All[^3]);
        Assert.Equal(ArenaMapRegistry.RailwayStation, ArenaMapRegistry.All[^1]);
        // the regenerated base.json carries the descriptor's identity, not the spike's placeholder
        Assert.Equal(Prison.LocaleName, server.RootElement.GetProperty("Name").GetString());
        Assert.Equal(Prison.Key, server.RootElement.GetProperty("Id").GetString());
        Assert.Equal(Prison.IconX, server.RootElement.GetProperty("IconX").GetInt32());
        Assert.Equal(Prison.IconY, server.RootElement.GetProperty("IconY").GetInt32());
        Assert.DoesNotContain("spike", server.RootElement.GetProperty("Name").GetString()!, StringComparison.OrdinalIgnoreCase);
        // never loot, never scavs
        Assert.True(server.RootElement.GetProperty("DisabledForScav").GetBoolean());
        Assert.Empty(server.RootElement.GetProperty("Loot").EnumerateArray());
    }

    [Fact]
    public void ExitTransformsMatchTheSidecarAndServerEligibility()
    {
        using var sidecar = Load("prison.exits.json");
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        var authored = sidecar.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        var shipped = server.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        Assert.Equal(Prison.Exits.Length, authored.Length);
        Assert.Equal(Prison.Exits.Length, shipped.Length);
        foreach (var expected in Prison.Exits)
        {
            var point = authored.Single(e => e.GetProperty("name").GetString() == expected.Name);
            var exit = shipped.Single(e => e.GetProperty("Name").GetString() == expected.Name);
            Assert.Equal(Prison.InfiltrationName, exit.GetProperty("EntryPoints").GetString());
            Assert.Equal("Individual", exit.GetProperty("ExfiltrationType").GetString());
            Assert.Equal("None", exit.GetProperty("PassageRequirement").GetString());
            Assert.Equal(100, exit.GetProperty("Chance").GetDouble());
            Assert.Equal(point.GetProperty("exfiltration_time").GetDouble(), exit.GetProperty("ExfiltrationTime").GetDouble());
            Assert.Equal(8.0, exit.GetProperty("ExfiltrationTime").GetDouble());
        }
        Assert.Empty(ArenaMapRegistration.ExitNameMismatches(shipped.Select(e => e.GetProperty("Name").GetString()), Prison));
    }


    [Fact]
    public void BakeInputsMirrorTheSidecar()
    {
        using var sidecar = Load("prison.json");
        var root = sidecar.RootElement;
        Assert.Equal(Strings(root.GetProperty("opened_barriers")), Prison.OpenedBarriers);
        Assert.Equal(Strings(root.GetProperty("start_gates")), Prison.StartGates);
        Assert.Equal(Strings(root.GetProperty("held_gates")), Prison.HeldGates);
        Assert.Equal(Strings(root.GetProperty("navmesh_bake_exclusions")), Prison.NavMeshBakeExclusions);
        Assert.Equal(Floats(root.GetProperty("bake_bounds")), Prison.BakeBounds);
        Assert.Equal(root.GetProperty("navmesh_bake_layers").EnumerateArray().Select(v => v.GetInt32()).ToArray(), Prison.NavMeshBakeLayers);
        Assert.Equal(root.GetProperty("keep_level_borders").GetBoolean(), Prison.KeepLevelBorders);
        Assert.Equal(Strings(root.GetProperty("puddle_water_material_names")), Prison.PuddleWaterMaterialNames);
        Assert.Equal(Strings(root.GetProperty("puddle_extra_surfaces")), Prison.PuddleExtraSurfaces);
        // the decided numbers (test_prison_bake_inputs pins what lies behind them)
        Assert.Equal(new[] { "DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate" }, Prison.OpenedBarriers);
        Assert.Equal(Prison.OpenedBarriers, Prison.StartGates);
        Assert.Empty(Prison.HeldGates);
        Assert.Empty(Prison.NavMeshBakeExclusions);
        Assert.Equal(new[] { -75.0f, 45.0f, -3.0f, 12.0f, -113.0f, 10.0f }, Prison.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, Prison.NavMeshBakeLayers);
        Assert.DoesNotContain(0, Prison.NavMeshBakeLayers);                          // no live layer-0 solid stands in the play space
        Assert.True(Prison.KeepLevelBorders);
        Assert.Contains(29, Prison.NavMeshBakeLayers);                               // the 176 kept TeamFight cubes are bake sources
        Assert.Equal(new[] { "0877f2335044042e" }, Prison.PuddleWaterMaterialNames);
        Assert.Equal(new[] { "Soil" }, Prison.PuddleExtraSurfaces);                  // as Bowl spells it
        // rows the decisions leave out: no shader stand-ins (the lights hand-off), no distant-shadow rows, no emission cap, no authored borders, no dust or lamp fill
        Assert.Empty(Prison.ShaderFallbackNames);
        Assert.Empty(Prison.DistantShadowCasterPaths);
        Assert.Equal(0f, Prison.EmissionCap);
        Assert.Equal(0f, Prison.EmissionFloor);
        Assert.Empty(Prison.AuthoredBorders);
        Assert.Empty(Prison.RestoredShadowCasterRoots);
        Assert.Null(Prison.Dust);
        Assert.Null(Prison.LampFill);
        Assert.All(Prison.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, Prison.GateRoleOf(p)));
        // the sidecar leaves out exactly the keys the descriptor keeps at its defaults (test_prison_bake_inputs.OMITTED_SIDECAR_KEYS)
        Assert.False(root.TryGetProperty("shader_fallback_names", out _));
        Assert.False(root.TryGetProperty("distant_shadow_caster_paths", out _));
        Assert.False(root.TryGetProperty("emission_cap", out _));
        // the promotion rows: native sea water (the sea plane of the Prison island, extract_water.py) and native grass (27,081 clumps); validate_map_descriptors ties each flag to its release list
        Assert.True(Prison.HasNativeWater);
        Assert.True(Prison.HasNativeGrass);
        Assert.True(root.GetProperty("has_native_water").GetBoolean());
        Assert.True(root.GetProperty("has_native_grass").GetBoolean());
    }

    [Fact]
    public void ExitsMatchTheSidecarAndEachPocketHoldsOne()
    {
        using var sidecar = Load("prison.exits.json");
        var authored = sidecar.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        Assert.Equal(2, Prison.Exits.Length);
        Assert.Equal(new[] { "Fort North Gate", "Fort South Gate" }, Prison.Exits.Select(e => e.Name));
        Assert.Equal(authored.Length, Prison.Exits.Length);
        for (var i = 0; i < authored.Length; i++)
        {
            var e = Prison.Exits[i];
            Assert.Equal(authored[i].GetProperty("name").GetString(), e.Name);
            Assert.Equal(Floats(authored[i].GetProperty("position")), new[] { e.X, e.Y, e.Z });
            Assert.Equal(Floats(authored[i].GetProperty("box_size")), new[] { e.SizeX, e.SizeY, e.SizeZ });
            Assert.Equal(authored[i].GetProperty("rotation").GetSingle(), e.RotationY);
            Assert.Equal(new[] { 4.0f, 3.0f, 4.0f }, new[] { e.SizeX, e.SizeY, e.SizeZ });
            Assert.Equal(8.0, authored[i].GetProperty("exfiltration_time").GetDouble());
            Assert.Equal(100.0, authored[i].GetProperty("chance").GetDouble());
            Assert.Equal("Individual", authored[i].GetProperty("type").GetString());
        }
        Assert.Equal(new[] { 1.45f, 4.17f, 1.15f }, new[] { Prison.Exits[0].X, Prison.Exits[0].Y, Prison.Exits[0].Z });
        Assert.Equal(new[] { -12.5f, -0.42f, -99.95f }, new[] { Prison.Exits[1].X, Prison.Exits[1].Y, Prison.Exits[1].Z });
        // R3: one exit per team pocket, its centre inside the pocket's spawn-bound footprint of prison.modes.json
        using var modes = Load("prison.modes.json");
        var bounds = modes.RootElement.GetProperty("spawn_bounds").EnumerateArray().ToArray();
        Assert.Equal(2, bounds.Length);
        foreach (var exit in Prison.Exits)
        {
            var holders = bounds.Where(b => MarginInside(b, exit.X, exit.Y, exit.Z) >= 0.0).Select(b => b.GetProperty("name").GetString()).ToArray();
            Assert.True(holders.Length == 1, $"{exit.Name} lies inside {holders.Length} pockets");
        }
        Assert.Equal(bounds.Length, Prison.Exits.Select(e => bounds.Single(b => MarginInside(b, e.X, e.Y, e.Z) >= 0.0).GetProperty("name").GetString()).Distinct().Count());
    }

    /// <summary>Smallest distance from a point to a face of a spawn-bound box, along the box axes (negative = outside); the Python twin is extract_mode_objects.box_margin.</summary>
    private static double MarginInside(JsonElement bound, float x, float y, float z)
    {
        var q = bound.GetProperty("rotation").EnumerateArray().Select(v => v.GetDouble()).ToArray();
        var c = bound.GetProperty("center").EnumerateArray().Select(v => v.GetDouble()).ToArray();
        var size = bound.GetProperty("size").EnumerateArray().Select(v => v.GetDouble()).ToArray();
        double qx = -q[0], qy = -q[1], qz = -q[2], w = q[3];           // conjugate: world -> box frame
        double dx = x - c[0], dy = y - c[1], dz = z - c[2];
        double tx = 2.0 * (qy * dz - qz * dy), ty = 2.0 * (qz * dx - qx * dz), tz = 2.0 * (qx * dy - qy * dx);
        var local = new[] { dx + w * tx + (qy * tz - qz * ty), dy + w * ty + (qz * tx - qx * tz), dz + w * tz + (qx * ty - qy * tx) };
        return Enumerable.Range(0, 3).Min(i => size[i] / 2.0 - Math.Abs(local[i]));
    }

    [Fact]
    public void SpawnPointsWavesAndSquadsMatchTheBotsSidecar()
    {
        using var sidecar = Load("prison.bots.json");
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        var bots = sidecar.RootElement;
        var zone = bots.GetProperty("zone").GetString();
        var shipped = server.RootElement.GetProperty("SpawnPointParams").EnumerateArray().ToArray();
        var players = bots.GetProperty("player_spawns").EnumerateArray().ToArray();
        var botSpawns = bots.GetProperty("bot_spawns").EnumerateArray().ToArray();

        // Four player rows and 20 bot rows; no ArenaMode donor row exists for Prison yet (spawn_coverage.PENDING_DONOR_MAPS), so no id is pinned by exact floats here (rule R6: the mirror below is the pin)
        Assert.Equal(4, players.Length);
        Assert.Equal(20, botSpawns.Length);
        Assert.Equal(24, shipped.Length);
        Assert.Equal(players.Length + botSpawns.Length, shipped.Length);
        Assert.Equal(shipped.Length, shipped.Select(p => p.GetProperty("Id").GetString()).Distinct().Count());
        Assert.DoesNotContain(botSpawns, b => b.GetProperty("id").GetString()!.Contains("tdm-v1"));
        Assert.All(botSpawns, b => Assert.StartsWith("arena_prison-bot-", b.GetProperty("id").GetString()));
        Assert.All(botSpawns, b => Assert.Equal(25, b.GetProperty("radius").GetInt32()));

        foreach (var expected in players)
        {
            var point = shipped.Single(p => p.GetProperty("Id").GetString() == expected.GetProperty("id").GetString());
            Assert.Equal(Floats(expected.GetProperty("position")), PositionOf(point));
            Assert.Equal(expected.GetProperty("rotation").GetDouble(), point.GetProperty("Rotation").GetDouble());
            Assert.Equal(expected.GetProperty("sides").EnumerateArray().Select(s => s.GetString()),
                         point.GetProperty("Sides").EnumerateArray().Select(s => s.GetString()));
            Assert.Equal(new[] { "Player" }, point.GetProperty("Categories").EnumerateArray().Select(c => c.GetString()));
            Assert.Equal(Prison.InfiltrationName, point.GetProperty("Infiltration").GetString());
        }
        foreach (var expected in botSpawns)
        {
            var point = shipped.Single(p => p.GetProperty("Id").GetString() == expected.GetProperty("id").GetString());
            Assert.Equal(Floats(expected.GetProperty("position")), PositionOf(point));
            Assert.Equal(zone, point.GetProperty("BotZoneName").GetString());
            Assert.Equal(expected.GetProperty("categories").EnumerateArray().Select(c => c.GetString()),
                         point.GetProperty("Categories").EnumerateArray().Select(c => c.GetString()));
            Assert.Contains("BotPmc", point.GetProperty("Categories").EnumerateArray().Select(c => c.GetString()));
            Assert.Equal("", point.GetProperty("Infiltration").GetString());
        }

        var root = server.RootElement;
        Assert.Equal(bots.GetProperty("max_bots").GetInt32(), root.GetProperty("BotMax").GetInt32());
        Assert.Equal(8, root.GetProperty("BotMax").GetInt32());
        Assert.Equal("BotZone_Main", zone);
        Assert.Equal(zone, root.GetProperty("OpenZones").GetString());
        Assert.Equal(5, bots.GetProperty("waves").GetArrayLength());
        Assert.Equal(bots.GetProperty("waves").GetArrayLength(), root.GetProperty("waves").GetArrayLength());
        Assert.All(root.GetProperty("waves").EnumerateArray(), w => Assert.Equal(zone, w.GetProperty("SpawnPoints").GetString()));

        var squads = root.GetProperty("BossLocationSpawn").EnumerateArray().ToArray();
        Assert.Equal(bots.GetProperty("boss_waves").GetArrayLength(), squads.Length);
        Assert.Equal(4, squads.Length);
        Assert.All(squads, b => Assert.Contains(b.GetProperty("BossName").GetString(), new[] { "pmcUSEC", "pmcBEAR" }));
        Assert.All(squads, b => Assert.Equal(zone, b.GetProperty("BossZone").GetString()));
        Assert.Equal(2, squads.Count(b => b.GetProperty("BossName").GetString() == "pmcUSEC"));
        Assert.Equal(2, squads.Count(b => b.GetProperty("BossName").GetString() == "pmcBEAR"));
    }

    [Fact]
    public void DoorPosesAndScoreMonitorsAreInTheDescriptor()
    {
        // the number-for-number mirrors are DoorPoseSidecarTests and ScoreMonitorSidecarTests (Prison is one of their maps); here the shape the plan decided
        Assert.Equal(2, Prison.DoorPoses.Length);
        Assert.Equal(new[] { "DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate" }, Prison.DoorPoses.Select(p => p.Barrier));
        Assert.All(Prison.DoorPoses, p => Assert.Equal(ArenaDoorPose.SourceDotAnimator, p.Source));
        Assert.All(Prison.DoorPoses, p => Assert.Equal(ArenaDoorPose.EaseLinear, p.Ease));
        Assert.All(Prison.DoorPoses, p => Assert.Equal("", p.Part));                 // the unit root itself moves (the Iceberg pattern)
        Assert.All(Prison.DoorPoses, p => Assert.False(p.IsSwitch));
        Assert.Equal(new[] { 2.1f, 2.0f }, Prison.DoorPoses.Select(p => p.Seconds));
        Assert.Equal(2.402f, Prison.DoorPoses[0].OpenPosition[1] - Prison.DoorPoses[0].ClosedPosition[1], 3);   // the north portcullis rises 2.402 m
        Assert.Equal(1.9f, Prison.DoorPoses[1].OpenPosition[1] - Prison.DoorPoses[1].ClosedPosition[1], 3);     // the south tower gate rises 1.900 m
        Assert.All(Prison.DoorPoses, p => Assert.Equal(p.ClosedEuler, p.OpenEuler));                              // a pure local-y slide
        Assert.All(Prison.DoorPoses, p => Assert.Contains(p.Barrier, Prison.OpenedBarriers));
        Assert.Equal(12, Prison.ScoreMonitors.Length);
        Assert.Equal(12, Prison.ScoreMonitors.Count(m => m.ActiveInScene));
        Assert.All(Prison.ScoreMonitors, m => Assert.Equal("Arena_Prison_TeamFight_DesignStuff", m.Scene));
        Assert.Equal((6, 6), (Prison.ScoreMonitors.Count(m => m.ArenaType == 0), Prison.ScoreMonitors.Count(m => m.ArenaType == 2)));   // six timers, six alive boards, no score board
    }

    [Fact]
    public void LevelBorderBoxesMatchTheBordersSidecarNumberForNumber()
    {
        using var sidecar = Load("prison.borders.json");
        var root = sidecar.RootElement;
        Assert.Equal(1, root.GetProperty("schema").GetInt32());
        Assert.Equal(Prison.Key, root.GetProperty("key").GetString());
        Assert.Contains(root.GetProperty("source_scene").GetString(), Prison.AllSceneNames);
        var rows = root.GetProperty("rows").EnumerateArray().ToArray();
        Assert.Equal(9, rows.Length);
        Assert.Equal(root.GetProperty("count").GetInt32(), rows.Length);
        Assert.Equal(rows.Length, Prison.LevelBorderBoxes.Length);
        Assert.Equal(new[] { 29 }, root.GetProperty("layers").EnumerateArray().Select(v => v.GetInt32()).ToArray());
        var min = new[] { float.MaxValue, float.MaxValue, float.MaxValue };
        var max = new[] { float.MinValue, float.MinValue, float.MinValue };
        var bounds = new float[3];
        var upper = new float[3];
        double worst = 0;
        for (var i = 0; i < rows.Length; i++)
        {
            var row = rows[i];
            var b = Prison.LevelBorderBoxes[i];
            var label = $"row {i} ({row.GetProperty("path").GetString()})";
            Assert.True(row.GetProperty("active").GetBoolean() && row.GetProperty("enabled").GetBoolean() && !row.GetProperty("is_trigger").GetBoolean(), label);
            Assert.Equal(29, row.GetProperty("layer").GetInt32());
            Assert.True(Floats(row.GetProperty("center")).SequenceEqual(new[] { b.CenterX, b.CenterY, b.CenterZ }), label + " centre");
            Assert.True(Floats(row.GetProperty("size")).SequenceEqual(new[] { b.SizeX, b.SizeY, b.SizeZ }), label + " size");
            Assert.True(Floats(row.GetProperty("rotation")).SequenceEqual(new[] { b.RotationX, b.RotationY, b.RotationZ, b.RotationW }), label + " rotation");
            Assert.True(LevelBorderBoxModel.IsUsable(b), label);
            // the AABB the extractor wrote from the cube's world matrix follows from the box the client raises
            var aabb = row.GetProperty("aabb").EnumerateArray().Select(Floats).ToArray();
            LevelBorderBoxModel.WorldBounds(b, bounds, upper);
            for (var k = 0; k < 3; k++)
            {
                worst = Math.Max(worst, Math.Max(Math.Abs(bounds[k] - aabb[0][k]), Math.Abs(upper[k] - aabb[1][k])));
                min[k] = Math.Min(min[k], aabb[0][k]);
                max[k] = Math.Max(max[k], aabb[1][k]);
            }
        }
        Assert.True(worst < 0.002, $"largest AABB difference {worst} m");
        var declared = root.GetProperty("bounds").EnumerateArray().Select(Floats).ToArray();
        Assert.Equal(declared[0], min);
        Assert.Equal(declared[1], max);
        Assert.Equal(new[] { -66.2475f, -4.73f, -76.7583f }, declared[0]);
        Assert.Equal(new[] { 204.8796f, 11.2742f, 70.7798f }, declared[1]);
        Assert.Equal(9, LevelBorderBoxModel.CountUsable(Prison.LevelBorderBoxes));
        // row 0 is the 147.9 x 1.0 x 130.2 m slab east of the island (top at y -3.73); the other eight are wall pieces at the roof edges and terrace fences
        Assert.Equal(new[] { 147.8992f, 1.0f, 130.1796f }, new[] { Prison.LevelBorderBoxes[0].SizeX, Prison.LevelBorderBoxes[0].SizeY, Prison.LevelBorderBoxes[0].SizeZ });
    }

    // The walls must not shut a spawn out: no Player or Bot row stands within 1.5 m of a wall (the nearest is born-11, 1.70 m from the terrace-edge fence at x -52, z -65);
    // no exit box centre within 2.5 m. Distances are from the point to the oriented box.
    [Fact]
    public void NoSpawnRowAndNoExitCentreStandsNearAWall()
    {
        using var bots = Load("prison.bots.json");
        using var exits = Load("prison.exits.json");
        var points = new List<(string Name, float[] Position, double Clearance)>();
        foreach (var key in new[] { "player_spawns", "bot_spawns" })
            foreach (var row in bots.RootElement.GetProperty(key).EnumerateArray())
                points.Add((row.GetProperty("id").GetString()!, Floats(row.GetProperty("position")), 1.5));
        foreach (var exit in exits.RootElement.GetProperty("exits").EnumerateArray())
            points.Add((exit.GetProperty("name").GetString()! + " centre", Floats(exit.GetProperty("position")), 2.5));
        Assert.Equal(4 + 20 + 2, points.Count);
        foreach (var (name, position, clearance) in points)
        {
            var nearest = Prison.LevelBorderBoxes.Select((b, i) => (Index: i, Distance: DistanceToBox(b, position))).MinBy(t => t.Distance);
            Assert.True(nearest.Distance >= clearance, $"{name} is {nearest.Distance:F2} m from wall {nearest.Index} (needs {clearance} m)");
        }
    }

    private static double DistanceToBox(ArenaBorderBox box, float[] point)
    {
        // R^T (p - c) with R from the unit quaternion; the outside distance along each box axis
        double x = box.RotationX, y = box.RotationY, z = box.RotationZ, w = box.RotationW;
        double[,] r =
        {
            { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w) },
            { 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w) },
            { 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y) },
        };
        double[] d = { point[0] - box.CenterX, point[1] - box.CenterY, point[2] - box.CenterZ };
        double[] half = { box.SizeX / 2.0, box.SizeY / 2.0, box.SizeZ / 2.0 };
        double sum = 0;
        for (var j = 0; j < 3; j++)
        {
            var local = r[0, j] * d[0] + r[1, j] * d[1] + r[2, j] * d[2];
            var outside = Math.Max(Math.Abs(local) - half[j], 0.0);
            sum += outside * outside;
        }
        return Math.Sqrt(sum);
    }
}
