using System.Text.Json;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Release 1.0.0, PLAN-RAILWAYSTATION item 9 (docs/progress/railwaystation-release.md, 2026-11-28): tools/maps/railwaystation.json, railwaystation.exits.json,
/// railwaystation.doors.json and railwaystation.monitors.json are the single sources of Railway Station's identity, bake inputs, exits, gate poses and score monitors,
/// and the compiled descriptor (what the client reads) must say exactly what they say. Railway Station ("Arena: Skybridge", Arena's Arena_Train family) joined
/// <see cref="ArenaMapRegistry.All"/> with the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28, with Prison), last in the release order; db/arena_railwaystation/base.json
/// is what make_base_json.py generated from the same sidecars: the second half of this file checks it the way YardMapTests checks Yard's. Modelled on
/// YardMapTests and PrisonMapTests; the sidecar numbers themselves are pinned on the Python side (test_railwaystation_bake_inputs, test_railwaystation_spawns,
/// test_door_poses, test_score_monitors, test_gate_sounds). The door-pose and score-monitor rows are also covered by the Theories of DoorPoseSidecarTests and
/// ScoreMonitorSidecarTests (Railway Station is one of their maps). The map has no LevelBorderBoxes: its 140 border cubes are scene objects (keep_level_borders).
/// </summary>
public sealed class RailwayStationMapTests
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

    private static readonly ArenaMapDescriptor Railway = ArenaMapRegistry.RailwayStation;

    [Fact]
    public void IdentityIsTheDecidedOneNotTheSpike()
    {
        using var sidecar = Load("railwaystation.json");
        var root = sidecar.RootElement;
        Assert.Equal("Arena: Skybridge", Railway.LocaleName);                        // the lead's default (Arena's own name for the place), not the user's word; the key stays arena_railwaystation
        Assert.Equal(root.GetProperty("locale_name").GetString(), Railway.LocaleName);
        Assert.Equal(root.GetProperty("locale_description").GetString(), Railway.LocaleDescription);
        Assert.Equal(root.GetProperty("key").GetString(), Railway.Key);
        Assert.Equal(root.GetProperty("scripts_scene_name").GetString(), Railway.ScriptsSceneName);
        Assert.Equal(root.GetProperty("id_field").GetString(), Railway.IdField);
        Assert.Equal(root.GetProperty("infiltration_name").GetString(), Railway.InfiltrationName);
        Assert.Equal(root.GetProperty("icon_x").GetInt32(), Railway.IconX);
        Assert.Equal(root.GetProperty("icon_y").GetInt32(), Railway.IconY);
        Assert.Equal(root.GetProperty("db_base_json_path").GetString(), Railway.DbBaseJsonPath);
        Assert.Equal(Strings(root.GetProperty("all_scene_names")), Railway.AllSceneNames);
        Assert.Equal("arena_railwaystation", Railway.Key);
        Assert.Equal("94a181a24efce46d1e7eb359", Railway.IdField);
        Assert.Equal("ArenaRailwayStation", Railway.InfiltrationName);
        Assert.Equal("Arena_RailwayStation_Scripts", Railway.ScriptsSceneName);      // the port-authored name the build saves the Scripts scene under (Arena's own Arena_Train_Scripts is an excluded plan role)
        Assert.Equal((867, 300), (Railway.IconX, Railway.IconY));                    // the DISPLAYED position; the measured 867/401 stays in markers.json with its display block (RailwayStationMarkerTests)
        // The port's own fallback words (the official text is in the ignored pack and wins when it is there): factual, ASCII, no spike wording.
        Assert.DoesNotContain("spike", Railway.LocaleName, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("Internal test build", Railway.LocaleDescription, StringComparison.OrdinalIgnoreCase);
        Assert.All(Railway.LocaleDescription, c => Assert.InRange(c, ' ', '~'));
        Assert.Contains("EFT Arena", Railway.LocaleDescription);
        Assert.True(Railway.UsesServerTime);                                         // decision of release 1.0.0: server time
        Assert.Equal(root.GetProperty("uses_server_time").GetBoolean(), Railway.UsesServerTime);
        Assert.False(Railway.UsesFixedStartTimes);
    }

    private static string BaseJsonPath => Path.Combine(AppContext.BaseDirectory, "db", "arena_railwaystation", "base.json");

    private static float[] PositionOf(JsonElement spawnPoint)
    {
        var p = spawnPoint.GetProperty("Position");
        return new[] { p.GetProperty("x").GetSingle(), p.GetProperty("y").GetSingle(), p.GetProperty("z").GetSingle() };
    }

    [Fact]
    public void RailwayStationIsInTheReleasedSetLastAndItsBaseJsonSaysTheDescriptor()
    {
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        Assert.Contains(Railway, ArenaMapRegistry.All);
        Assert.Contains(Railway, ArenaMapRegistry.Catalog);
        Assert.Contains("arena_railwaystation", ArenaMapRegistry.All.Select(m => m.Key));
        Assert.Equal(Railway, ArenaMapRegistry.All[^1]);                             // joined last, after Prison (the lock-step promotion of release 1.0.0)
        Assert.Equal(ArenaMapRegistry.Prison, ArenaMapRegistry.All[^2]);
        // the regenerated base.json carries the descriptor's identity, not the spike's placeholder
        Assert.Equal(Railway.LocaleName, server.RootElement.GetProperty("Name").GetString());
        Assert.Equal(Railway.Key, server.RootElement.GetProperty("Id").GetString());
        Assert.Equal(Railway.IconX, server.RootElement.GetProperty("IconX").GetInt32());
        Assert.Equal(Railway.IconY, server.RootElement.GetProperty("IconY").GetInt32());
        Assert.DoesNotContain("spike", server.RootElement.GetProperty("Name").GetString()!, StringComparison.OrdinalIgnoreCase);
        // never loot, never scavs
        Assert.True(server.RootElement.GetProperty("DisabledForScav").GetBoolean());
        Assert.Empty(server.RootElement.GetProperty("Loot").EnumerateArray());
    }

    [Fact]
    public void ExitTransformsMatchTheSidecarAndServerEligibility()
    {
        using var sidecar = Load("railwaystation.exits.json");
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        var authored = sidecar.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        var shipped = server.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        Assert.Equal(Railway.Exits.Length, authored.Length);
        Assert.Equal(Railway.Exits.Length, shipped.Length);
        foreach (var expected in Railway.Exits)
        {
            var point = authored.Single(e => e.GetProperty("name").GetString() == expected.Name);
            var exit = shipped.Single(e => e.GetProperty("Name").GetString() == expected.Name);
            Assert.Equal(Railway.InfiltrationName, exit.GetProperty("EntryPoints").GetString());
            Assert.Equal("Individual", exit.GetProperty("ExfiltrationType").GetString());
            Assert.Equal("None", exit.GetProperty("PassageRequirement").GetString());
            Assert.Equal(100, exit.GetProperty("Chance").GetDouble());
            Assert.Equal(point.GetProperty("exfiltration_time").GetDouble(), exit.GetProperty("ExfiltrationTime").GetDouble());
            Assert.Equal(8.0, exit.GetProperty("ExfiltrationTime").GetDouble());
        }
        Assert.Empty(ArenaMapRegistration.ExitNameMismatches(shipped.Select(e => e.GetProperty("Name").GetString()), Railway));
    }


    [Fact]
    public void BakeInputsMirrorTheSidecar()
    {
        using var sidecar = Load("railwaystation.json");
        var root = sidecar.RootElement;
        Assert.Equal(Strings(root.GetProperty("opened_barriers")), Railway.OpenedBarriers);
        Assert.Equal(Strings(root.GetProperty("start_gates")), Railway.StartGates);
        Assert.Equal(Strings(root.GetProperty("held_gates")), Railway.HeldGates);
        Assert.Equal(Strings(root.GetProperty("navmesh_bake_exclusions")), Railway.NavMeshBakeExclusions);
        Assert.Equal(Floats(root.GetProperty("bake_bounds")), Railway.BakeBounds);
        Assert.Equal(root.GetProperty("navmesh_bake_layers").EnumerateArray().Select(v => v.GetInt32()).ToArray(), Railway.NavMeshBakeLayers);
        Assert.Equal(root.GetProperty("keep_level_borders").GetBoolean(), Railway.KeepLevelBorders);
        Assert.Equal(Strings(root.GetProperty("puddle_water_material_names")), Railway.PuddleWaterMaterialNames);
        Assert.Equal(Strings(root.GetProperty("shader_fallback_names")), Railway.ShaderFallbackNames);
        Assert.Equal(Strings(root.GetProperty("distant_shadow_caster_paths")), Railway.DistantShadowCasterPaths);
        // the decided numbers (test_railwaystation_bake_inputs pins what lies behind them)
        Assert.Equal(new[] { "DOORS/Sliding_Doors (1)", "DOORS/Sliding_Doors (2)", "DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (4)" }, Railway.OpenedBarriers);
        Assert.Equal(Railway.OpenedBarriers, Railway.StartGates);
        Assert.Empty(Railway.HeldGates);
        Assert.Empty(Railway.NavMeshBakeExclusions);
        Assert.Equal(new[] { -70.0f, 86.0f, -3.0f, 9.0f, -38.0f, 38.0f }, Railway.BakeBounds);
        Assert.Equal(new[] { 9, 11, 13, 18, 29, 30 }, Railway.NavMeshBakeLayers);
        Assert.DoesNotContain(0, Railway.NavMeshBakeLayers);                         // the only layer-0 colliders are the SPAWN_BOUND boxes, dropped by name
        Assert.True(Railway.KeepLevelBorders);
        Assert.Contains(29, Railway.NavMeshBakeLayers);                              // the 140 kept TeamFight cubes are bake sources
        Assert.Equal(new[] { "70f045bb011600e7" }, Railway.PuddleWaterMaterialNames);
        Assert.Equal(new[] { "Cloth/ClothShader", "Cloth/ClothShader_backface", "p0/Reflective/Bumped Specular SMap Baked" }, Railway.ShaderFallbackNames);
        Assert.Equal(10, Railway.DistantShadowCasterPaths.Length);
        Assert.Equal(10, Railway.DistantShadowCasterPaths.Distinct().Count());
        Assert.False(Railway.DistantShadowTwoSided);                                 // Arena's own one-sided material is enough
        Assert.All(Railway.OpenedBarriers, p => Assert.Equal(ArenaGateRole.Start, Railway.GateRoleOf(p)));
        // rows the decisions leave out: no emission cap, no authored borders and no level border boxes (the cubes are scene objects), no dust or lamp fill, no extra puddle surface
        Assert.Equal(0f, Railway.EmissionCap);
        Assert.Equal(0f, Railway.EmissionFloor);
        Assert.Empty(Railway.AuthoredBorders);
        Assert.Empty(Railway.LevelBorderBoxes);
        Assert.Empty(Railway.PuddleExtraSurfaces);
        Assert.Empty(Railway.RestoredShadowCasterRoots);
        Assert.Null(Railway.Dust);
        Assert.Null(Railway.LampFill);
        // the sidecar leaves out exactly the keys the descriptor keeps at its defaults (test_railwaystation_bake_inputs.OMITTED_SIDECAR_KEYS)
        Assert.False(root.TryGetProperty("emission_cap", out _));
        Assert.False(root.TryGetProperty("puddle_extra_surfaces", out _));
        // the promotion row: native grass (2,365 clumps; validate_map_descriptors ties the flag to NATIVE_GRASS_MAP_KEYS). The map has no native water and never gets the flag.
        Assert.False(Railway.HasNativeWater);
        Assert.True(Railway.HasNativeGrass);
        Assert.False(root.TryGetProperty("has_native_water", out _));
        Assert.True(root.GetProperty("has_native_grass").GetBoolean());
    }

    [Fact]
    public void ExitsMatchTheSidecarAndEachPocketHoldsOne()
    {
        using var sidecar = Load("railwaystation.exits.json");
        var authored = sidecar.RootElement.GetProperty("exits").EnumerateArray().ToArray();
        Assert.Equal(2, Railway.Exits.Length);
        Assert.Equal(new[] { "Skybridge West Gate", "Skybridge East Gate" }, Railway.Exits.Select(e => e.Name));
        Assert.Equal(authored.Length, Railway.Exits.Length);
        for (var i = 0; i < authored.Length; i++)
        {
            var e = Railway.Exits[i];
            Assert.Equal(authored[i].GetProperty("name").GetString(), e.Name);
            Assert.Equal(Floats(authored[i].GetProperty("position")), new[] { e.X, e.Y, e.Z });
            Assert.Equal(Floats(authored[i].GetProperty("box_size")), new[] { e.SizeX, e.SizeY, e.SizeZ });
            Assert.Equal(authored[i].GetProperty("rotation").GetSingle(), e.RotationY);
            Assert.Equal(new[] { 4.0f, 3.0f, 4.0f }, new[] { e.SizeX, e.SizeY, e.SizeZ });
            Assert.Equal(8.0, authored[i].GetProperty("exfiltration_time").GetDouble());
            Assert.Equal(100.0, authored[i].GetProperty("chance").GetDouble());
            Assert.Equal("Individual", authored[i].GetProperty("type").GetString());
        }
        Assert.Equal(new[] { -57.0f, 0.55f, -2.5f }, new[] { Railway.Exits[0].X, Railway.Exits[0].Y, Railway.Exits[0].Z });
        Assert.Equal(new[] { 78.5f, -0.53f, -10.5f }, new[] { Railway.Exits[1].X, Railway.Exits[1].Y, Railway.Exits[1].Z });
        // R3: one exit per team pocket, its centre inside the pocket's spawn-bound footprint of railwaystation.modes.json
        using var modes = Load("railwaystation.modes.json");
        var bounds = modes.RootElement.GetProperty("spawn_bounds").EnumerateArray().ToArray();
        Assert.Equal(2, bounds.Length);
        foreach (var exit in Railway.Exits)
        {
            var holders = bounds.Where(b => MarginInside(b, exit.X, exit.Y, exit.Z) >= 0.0).Select(b => b.GetProperty("name").GetString()).ToArray();
            Assert.True(holders.Length == 1, $"{exit.Name} lies inside {holders.Length} pockets");
        }
        Assert.Equal(bounds.Length, Railway.Exits.Select(e => bounds.Single(b => MarginInside(b, e.X, e.Y, e.Z) >= 0.0).GetProperty("name").GetString()).Distinct().Count());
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
        using var sidecar = Load("railwaystation.bots.json");
        using var server = JsonDocument.Parse(File.ReadAllText(BaseJsonPath));
        var bots = sidecar.RootElement;
        var zone = bots.GetProperty("zone").GetString();
        var shipped = server.RootElement.GetProperty("SpawnPointParams").EnumerateArray().ToArray();
        var players = bots.GetProperty("player_spawns").EnumerateArray().ToArray();
        var botSpawns = bots.GetProperty("bot_spawns").EnumerateArray().ToArray();

        // Four player rows and 18 bot rows; no ArenaMode donor row exists for Railway Station yet (spawn_coverage.PENDING_DONOR_MAPS), so no id is pinned by exact floats here (rule R6: the mirror below is the pin)
        Assert.Equal(4, players.Length);
        Assert.Equal(18, botSpawns.Length);
        Assert.Equal(22, shipped.Length);
        Assert.Equal(players.Length + botSpawns.Length, shipped.Length);
        Assert.Equal(shipped.Length, shipped.Select(p => p.GetProperty("Id").GetString()).Distinct().Count());
        Assert.DoesNotContain(botSpawns, b => b.GetProperty("id").GetString()!.Contains("tdm-v1"));
        Assert.All(botSpawns, b => Assert.StartsWith("arena_railwaystation-bot-", b.GetProperty("id").GetString()));
        Assert.All(botSpawns, b => Assert.Equal(25, b.GetProperty("radius").GetInt32()));

        foreach (var expected in players)
        {
            var point = shipped.Single(p => p.GetProperty("Id").GetString() == expected.GetProperty("id").GetString());
            Assert.Equal(Floats(expected.GetProperty("position")), PositionOf(point));
            Assert.Equal(expected.GetProperty("rotation").GetDouble(), point.GetProperty("Rotation").GetDouble());
            Assert.Equal(expected.GetProperty("sides").EnumerateArray().Select(s => s.GetString()),
                         point.GetProperty("Sides").EnumerateArray().Select(s => s.GetString()));
            Assert.Equal(new[] { "Player" }, point.GetProperty("Categories").EnumerateArray().Select(c => c.GetString()));
            Assert.Equal(Railway.InfiltrationName, point.GetProperty("Infiltration").GetString());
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
        // the number-for-number mirrors are DoorPoseSidecarTests and ScoreMonitorSidecarTests (Railway Station is one of their maps); here the shape the plan decided
        var gates = new[] { "DOORS/Sliding_Doors (1)", "DOORS/Sliding_Doors (2)", "DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (4)" };
        Assert.Equal(8, Railway.DoorPoses.Length);
        Assert.Equal(gates.SelectMany(g => new[] { g, g }), Railway.DoorPoses.Select(p => p.Barrier));
        Assert.Equal(gates.SelectMany(_ => new[] { "Sliding_Door_05_Left", "Sliding_Door_05_Right" }), Railway.DoorPoses.Select(p => p.Part));   // two leaves a gate, told apart by their part name
        Assert.All(Railway.DoorPoses, p => Assert.Equal(ArenaDoorPose.SourceDotAnimator, p.Source));
        Assert.All(Railway.DoorPoses, p => Assert.Equal(ArenaDoorPose.EaseLinear, p.Ease));
        Assert.All(Railway.DoorPoses, p => Assert.False(p.IsSwitch));
        Assert.All(Railway.DoorPoses, p => Assert.Equal(2.0f, p.Seconds));
        Assert.All(Railway.DoorPoses, p => Assert.Equal(new[] { 0.0f, 0.0f, 0.0f }, p.ClosedPosition));   // the leaf's own origin: the closed pose is the barrier root's
        Assert.All(Railway.DoorPoses, p => Assert.Equal(p.ClosedEuler, p.OpenEuler));                       // a pure local-y slide
        Assert.Equal(new[] { -0.993f, 0.993f, -0.993f, 0.993f, -0.993f, 0.993f, -0.993f, 0.993f }, Railway.DoorPoses.Select(p => p.OpenPosition[1]));
        Assert.All(Railway.DoorPoses, p => Assert.Contains(p.Barrier, Railway.OpenedBarriers));
        Assert.Equal(15, Railway.ScoreMonitors.Length);
        Assert.Equal(15, Railway.ScoreMonitors.Count(m => m.ActiveInScene));
        Assert.All(Railway.ScoreMonitors, m => Assert.Equal("Arena_Train_TeamFight_DesignStuff", m.Scene));
        Assert.Equal((7, 1, 7), (Railway.ScoreMonitors.Count(m => m.ArenaType == 0), Railway.ScoreMonitors.Count(m => m.ArenaType == 1), Railway.ScoreMonitors.Count(m => m.ArenaType == 2)));   // seven timers, one score board, seven alive boards
    }
}
