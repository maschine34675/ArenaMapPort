#nullable disable
using System.Text.Json;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Railway Station's native acoustic graph as the client sees it (PLAN-RAILWAYSTATION item 11, docs/progress/railwaystation-release.md; staged with the 1.0.0
/// promotion): 37 rooms from Arena's Sound scene (level266), ALL indoor (no outdoor room; Equator's 23 rooms have none either),
/// of six detailed types: 512 IndoorMetalThin (15 rooms: the four 81.5 m train sheds, the slabs under the trains, the train cars and the gaps between the lines),
/// 4096 IndoorConcrete (19), 1024 IndoorWoodThick, 8192 and 32768 IndoorFabric (one each). The table is the full AABB size of each room in metres (twice the
/// bounds extents), computed offline from the exported graph. RoomShotAcousticsModel and RoomReverb are generic by type and size, so the map needs no row there;
/// these tests pin what they make of the 37 rooms (15 Metal, 2 Hall, 20 Shop) and above all what the 50 m shoebox cap does to the sheds, so an Arena update that
/// changes a type or a size is seen, and that the staged package (graph, original bake, the one room tone) is the one that was exported once it exists. How the
/// Metal table SOUNDS in these rooms is a host measurement (Audio diagnostics/ReverbPulse at 1500 and 400 Hz), not decided here. No file digest of Arena content
/// is kept here.
/// </summary>
public sealed class RailwayStationAcousticsTests
{
    const int MetalThin = 512, WoodThick = 1024, Concrete = 4096, Type8192 = 8192, Fabric = 32768;

    // (room_id, path below SpatialAudioSystem/, type, outdoor flag, W, H, D, class)
    static readonly (int RoomId, string Path, int Type, bool Outdoor, float W, float H, float D, RoomShotClass Class)[] Rooms =
    {
        (1, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/TICKET_HALL_STAIR_2_AUDIO_ROOM", 4096, false, 29.417f, 13.805f, 23.643f, RoomShotClass.Shop),
        (2, "UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_ZONE_CORRIDOR_AUDIO_ROOM (1)", 4096, false, 13.476f, 6.351f, 4.478f, RoomShotClass.Shop),
        (3, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/LOUNGE_MAIN_HALL_STAIR_2_AUDIO_ROOM", 4096, false, 44.894f, 11.474f, 29.676f, RoomShotClass.Hall),
        (4, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/Stairs_TO_1st_FLOOR_STAIR_2_AUDIO_ROOM (1)", 4096, false, 4.17f, 9.636f, 10.408f, RoomShotClass.Shop),
        (5, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/LOUNGE_SOUVENIRS_STAIR_2_AUDIO_ROOM", 8192, false, 22.474f, 2.953f, 10.225f, RoomShotClass.Shop),
        (6, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (3)", 512, false, 2.451f, 2.406f, 3.32f, RoomShotClass.Metal),
        (7, "TRAIN_STATION_AUDIO_ROOMS/UNDER_TRAIN_1_AUDIO_ROOM", 512, false, 61.939f, 0.781f, 3.348f, RoomShotClass.Metal),
        (8, "TRAIN_STATION_AUDIO_ROOMS/STAIRS_TO_TRAIN_STATION_STAIR_2_R_WING_AUDIO_ROOM", 4096, false, 2.804f, 3.777f, 6.506f, RoomShotClass.Shop),
        (9, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_1/TRAIN_1_AUDIO_ROOM (5)", 512, false, 2.808f, 2.19f, 3.401f, RoomShotClass.Metal),
        (10, "UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_ZONE_AUDIO_ROOM (1)", 4096, false, 29.884f, 7.493f, 30.242f, RoomShotClass.Shop),
        (11, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_4_AUDIO_ROOM", 512, false, 81.539f, 13.978f, 23.017f, RoomShotClass.Metal),
        (12, "MAIN_ENTRY_ZONE/MAIN_HALL_AUDIO_ROOM", 4096, false, 27.401f, 12.365f, 20.997f, RoomShotClass.Shop),
        (13, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/EXIT_TO_TRAINS_STAIR_2_AUDIO_ROOM", 4096, false, 8.989f, 8.936f, 21.817f, RoomShotClass.Shop),
        (14, "MAIN_ENTRY_ZONE/MAIN_ENTRY_ZONE_AUDIO_ROOM", 4096, false, 19.962f, 12.383f, 20.917f, RoomShotClass.Shop),
        (15, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_FROM_MAIN_HALL_TO_LOUNGE_STAIR_2_P1_AUDIO_ROOM", 4096, false, 6.676f, 8.56f, 13.39f, RoomShotClass.Shop),
        (16, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/VIP_LOUNGE_STAIR_2_AUDIO_ROOM", 4096, false, 46.324f, 9.443f, 13.747f, RoomShotClass.Hall),
        (17, "TRAIN_STATION_AUDIO_ROOMS/ENTERING_FROM_TRAIN_STATION_TO_STAIR_2_R_WING_AUDIO_ROOM", 4096, false, 9.593f, 4.209f, 3.187f, RoomShotClass.Shop),
        (18, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_1/TRAIN_1_AUDIO_ROOM (3)", 512, false, 8.45f, 2.19f, 3.401f, RoomShotClass.Metal),
        (19, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_1st_FLOOR_STAIR_2_AUDIO_ROOM", 4096, false, 13.051f, 5.239f, 6.105f, RoomShotClass.Shop),
        (20, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_FROM_MAIN_HALL_TO_LOUNGE_STAIR_2_P2_AUDIO_ROOM", 4096, false, 11.794f, 6.711f, 7.756f, RoomShotClass.Shop),
        (21, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (4)", 512, false, 2.451f, 2.406f, 3.32f, RoomShotClass.Metal),
        (22, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_2_AUDIO_ROOM_BETWEEN_LINE_3", 512, false, 11.91f, 13.978f, 3.143f, RoomShotClass.Metal),
        (23, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (1)", 512, false, 2.451f, 2.406f, 3.32f, RoomShotClass.Metal),
        (24, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_AUDIO_ROOM", 512, false, 81.539f, 13.574f, 6.453f, RoomShotClass.Metal),
        (25, "MAIN_ENTRY_ZONE/MAIN_HALL_BETWEEN_LOUNGE_STAIR_2_AUDIO_ROOM", 32768, false, 1.876f, 6.711f, 12.585f, RoomShotClass.Shop),
        (26, "TRAIN_STATION_AUDIO_ROOMS/STAIRS_TO_TRAIN_STATION_STAIR_2_L_WING_AUDIO_ROOM", 4096, false, 2.804f, 3.777f, 6.506f, RoomShotClass.Shop),
        (27, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_3_AUDIO_ROOM", 512, false, 81.539f, 13.978f, 7.609f, RoomShotClass.Metal),
        (28, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_BETWEEN_LINE_2", 512, false, 16.662f, 13.574f, 3.355f, RoomShotClass.Metal),
        (29, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM", 512, false, 2.451f, 2.406f, 3.32f, RoomShotClass.Metal),
        (30, "TRAIN_STATION_AUDIO_ROOMS/UNDER_TRAIN_2_AUDIO_ROOM", 512, false, 69.677f, 9.675f, 3.165f, RoomShotClass.Metal),
        (31, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_LOUNGE_STAIR_2_AUDIO_ROOM", 4096, false, 6.203f, 6.711f, 21.752f, RoomShotClass.Shop),
        (32, "TRAIN_STATION_AUDIO_ROOMS/ENTERING_FROM_TRAIN_STATION_TO_STAIR_2_L_WING_AUDIO_ROOM", 4096, false, 9.593f, 4.209f, 3.187f, RoomShotClass.Shop),
        (33, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_BETWEEN_LINE_2_SMALL", 512, false, 2.871f, 13.574f, 3.32f, RoomShotClass.Metal),
        (34, "MAIN_ENTRY_ZONE/HALL_TO_TRAIN_STATION_AUDIO_ROOM", 4096, false, 23.632f, 5.651f, 20.51f, RoomShotClass.Shop),
        (35, "TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_2_AUDIO_ROOM", 512, false, 81.539f, 13.978f, 7.719f, RoomShotClass.Metal),
        (36, "WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_TRAINS_STAIR_2_AUDIO_ROOM", 1024, false, 4.898f, 5.845f, 33.091f, RoomShotClass.Shop),
        (37, "UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_HALL_AUDIO_ROOM", 4096, false, 38.987f, 8.428f, 14.997f, RoomShotClass.Shop),
    };

    static RoomShotClass Resolve(int type, bool outdoor, float w, float h, float d, out RoomShotPreset preset)
        => RoomShotAcousticsModel.Resolve(type, outdoor, false, w, h, d, null, out preset);

    [Fact]
    public void TheRoomsClassifyAsDocumentedAndTheShoeboxIsTheRealSizeWhereItIsInsideTheClamp()
    {
        Assert.Equal(Enumerable.Range(1, 37), Rooms.Select(r => r.RoomId).Order());
        var defaults = RoomShotTuning.Default;
        foreach (var r in Rooms)
        {
            var cls = Resolve(r.Type, r.Outdoor, r.W, r.H, r.D, out var preset);
            Assert.True(r.Class == cls, $"room {r.RoomId} {r.Path}: expected {r.Class}, got {cls}");
            Assert.NotNull(preset);   // no outdoor room: every room gets a shoebox
            var t = defaults.For(cls);
            Assert.Equal(new[] { t.Walls, t.Walls, t.Ceiling, t.Floor, t.Walls, t.Walls }, preset.Materials);
            Assert.Equal(Math.Min(Math.Max(r.W, RoomShotAcousticsModel.MinDimension), RoomShotAcousticsModel.DefaultMaxDimension), preset.Width, 3);
            Assert.Equal(Math.Min(Math.Max(r.H, RoomShotAcousticsModel.MinDimension), RoomShotAcousticsModel.DefaultMaxDimension), preset.Height, 3);
            Assert.Equal(Math.Min(Math.Max(r.D, RoomShotAcousticsModel.MinDimension), RoomShotAcousticsModel.DefaultMaxDimension), preset.Depth, 3);
        }
        Assert.Equal(20, Rooms.Count(r => r.Class == RoomShotClass.Shop));
        Assert.Equal(15, Rooms.Count(r => r.Class == RoomShotClass.Metal));
        Assert.Equal(2, Rooms.Count(r => r.Class == RoomShotClass.Hall));
        Assert.Equal(0, Rooms.Count(r => r.Class == RoomShotClass.Outdoor));
    }

    [Fact]
    public void TheMetalClassIsTheOnlyOneThatTheDetailedTypeDecidesAndItIsEveryIndoorMetalThinRoom()
    {
        foreach (var r in Rooms)
        {
            bool thin = (r.Type & RoomShotAcousticsModel.IndoorMetalThin) != 0;
            Assert.Equal(thin, r.Class == RoomShotClass.Metal);
            Assert.Equal(0, r.Type & RoomShotAcousticsModel.IndoorMetalThick);   // no IndoorMetalThick room here
        }
        Assert.Equal(new[] { 6, 7, 9, 11, 18, 21, 22, 23, 24, 27, 28, 29, 30, 33, 35 }, Rooms.Where(r => r.Class == RoomShotClass.Metal).Select(r => r.RoomId).Order());
        Assert.Equal(new[] { 3, 16 }, Rooms.Where(r => r.Class == RoomShotClass.Hall).Select(r => r.RoomId).Order());
        // a Metal room stays Metal at any size (the type bit decides, not the edge): the four sheds at 81.5 m and a 2.5 m train car alike
        Assert.Equal(RoomShotClass.Metal, Resolve(MetalThin, false, 81.539f, 13.978f, 23.017f, out _));
        Assert.Equal(RoomShotClass.Metal, Resolve(MetalThin, false, 2.451f, 2.406f, 3.32f, out _));
    }

    [Fact]
    public void TheSteelSettingsReachTheFifteenMetalRoomsAndTheFiftyMetreCapSquaresTheFourSheds()
    {
        var steel = RoomShotTuning.Default.Metal;
        Assert.Equal((RoomShotAcousticsModel.Steel, RoomShotAcousticsModel.Steel, RoomShotAcousticsModel.Carpet), (steel.Walls, steel.Ceiling, steel.Floor));
        Assert.Equal(RoomShotAcousticsModel.MetalClutter, steel.Clutter);
        // The four train sheds (rooms 11, 24, 27, 35): 81.539 m along X become 50 m, the other edges stay (13.6 to 14.0 high, 6.5 to 23.0 deep).
        foreach (int id in new[] { 11, 24, 27, 35 })
        {
            var r = Rooms.Single(x => x.RoomId == id);
            Resolve(r.Type, r.Outdoor, r.W, r.H, r.D, out var preset);
            Assert.Equal(50f, preset.Width, 3);
            Assert.Equal(r.H, preset.Height, 3);
            Assert.Equal(r.D, preset.Depth, 3);
            Assert.Equal(steel.Clutter, preset.ClutterFactor, 3);
        }
        // The slabs under the trains: UNDER_TRAIN_1 (61.9 x 0.78 x 3.3 m) becomes 50 x 2 x 3.3 (height raised to the minimum), UNDER_TRAIN_2 (69.7 x 9.7 x 3.2) becomes 50 x 9.7 x 3.2.
        Resolve(Rooms.Single(x => x.RoomId == 7).Type, false, 61.939f, 0.781f, 3.348f, out var under1);
        Assert.Equal((50f, 2f, 3.348f), (under1.Width, under1.Height, under1.Depth));
        Resolve(Rooms.Single(x => x.RoomId == 30).Type, false, 69.677f, 9.675f, 3.165f, out var under2);
        Assert.Equal((50f, 9.675f, 3.165f), (under2.Width, under2.Height, under2.Depth));
        // Room 25 (1.876 m wide, IndoorFabric, a Shop) is raised to 2 m.
        Resolve(Fabric, false, 1.876f, 6.711f, 12.585f, out var narrow);
        Assert.Equal(2f, narrow.Width, 3);
        // exactly these seven rooms leave the clamp range
        var clamped = Rooms.Where(r => new[] { r.W, r.H, r.D }.Any(v => v > RoomShotAcousticsModel.DefaultMaxDimension || v < RoomShotAcousticsModel.MinDimension)).Select(r => r.RoomId).Order();
        Assert.Equal(new[] { 7, 11, 24, 25, 27, 30, 35 }, clamped);
    }

    [Fact]
    public void TheLargestShopIsOneMetreBelowTheHallEdgeAndTheHallsAreTheMainHallAndTheVipLounge()
    {
        var shopEdge = Rooms.Where(r => r.Class == RoomShotClass.Shop).Max(r => Math.Max(r.W, r.D));
        Assert.InRange(shopEdge, 38.9f, 39.1f);   // room 37, the underground crossing hall: 38.987 m
        Assert.True(shopEdge < RoomShotAcousticsModel.HallMinFloorEdge);
        foreach (var r in Rooms.Where(r => r.Class == RoomShotClass.Hall))
            Assert.True(Math.Max(r.W, r.D) >= RoomShotAcousticsModel.HallMinFloorEdge, $"room {r.RoomId}");   // 44.9 m and 46.3 m
        Assert.Equal(Rooms.Length, Rooms.Select(r => r.RoomId).Distinct().Count());
        Assert.All(Rooms, r => Assert.True(Math.Min(r.W, Math.Min(r.H, r.D)) > 0f));
    }

    // RoomReverb's TableHandler gives every room a mixer category by the isolated and outdoor FLAGS only (isolated 8, outdoor 67, else 4) and
    // refuses the graph ("conflicting mixer room category") when one room type would get two.
    static int MixerCategory(bool outdoor, bool isolated) => isolated ? 8 : outdoor ? 67 : 4;

    [Fact]
    public void EveryRoomTypeMapsToOneMixerCategoryAndNoRoomIsOutdoor()
    {
        var categories = new Dictionary<int, int>();
        foreach (var r in Rooms)
        {
            int category = MixerCategory(r.Outdoor, false);
            Assert.True(!categories.TryGetValue(r.Type, out int previous) || previous == category,
                $"room {r.RoomId} {r.Path}: type {r.Type} would get categories {previous} and {category}");
            categories[r.Type] = category;
            Assert.False(RoomShotAcousticsModel.IsOutdoor(r.Type, r.Outdoor, false));
        }
        Assert.Equal(new[] { WoodThick, MetalThin, Concrete, Type8192, Fabric }.Order(), categories.Keys.Order());
        Assert.All(categories.Values, c => Assert.Equal(4, c));
        Assert.DoesNotContain(0, categories.Keys); // RoomReverb refuses a type-0 room
        Assert.Equal(new[] { 1, 15, 19, 1, 1 }.Order(), new[] { WoodThick, MetalThin, Concrete, Type8192, Fabric }.Select(t => Rooms.Count(r => r.Type == t)).Order());
    }

    // ---- the exported graph itself (ignored work/extract/spatial-audio; no-op where the package is not reachable) -------------------------------

    static string PackageFolder()
    {
        var env = Environment.GetEnvironmentVariable("ARENAMAPPORT_SPATIAL_AUDIO_DIR");
        var candidates = new List<string>();
        if (!string.IsNullOrEmpty(env)) candidates.Add(Path.Combine(env, "arena_railwaystation"));
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            candidates.Add(Path.Combine(dir.FullName, "work", "extract", "spatial-audio", "arena_railwaystation"));
        return candidates.FirstOrDefault(c => File.Exists(Path.Combine(c, "spatial-audio.json")));
    }

    static JsonDocument ExportedGraph()
    {
        var folder = PackageFolder();
        return folder == null ? null : JsonDocument.Parse(File.ReadAllText(Path.Combine(folder, "spatial-audio.json")));
    }

    [Fact]
    public void TheRoomTableIsTheExportedGraphWhenThePackageIsPresent()
    {
        using var graph = ExportedGraph();
        if (graph == null) return;   // package not reachable from this checkout: the offline check of 2026-11-28 stands
        Assert.Equal("arena_railwaystation", graph.RootElement.GetProperty("map_key").GetString());
        Assert.Equal("level266", graph.RootElement.GetProperty("source_scene").GetString());
        var rooms = graph.RootElement.GetProperty("rooms").EnumerateArray().Where(r => r.GetProperty("active_in_hierarchy").GetBoolean()).ToArray();
        Assert.Equal(Rooms.Length, rooms.Length);
        foreach (var row in Rooms)
        {
            var room = rooms.Single(r => r.GetProperty("room_id").GetInt32() == row.RoomId);
            Assert.Equal(row.Path, room.GetProperty("path").GetString().Replace("SpatialAudioSystem/", ""));
            Assert.Equal(row.Type, room.GetProperty("type").GetInt32());
            Assert.Equal(row.Outdoor, room.GetProperty("outdoor").GetBoolean());
            Assert.False(room.GetProperty("isolated").GetBoolean());
            var extents = room.GetProperty("bounds").GetProperty("extents").EnumerateArray().Select(e => e.GetSingle() * 2f).ToArray();
            Assert.Equal(row.W, extents[0], 3);
            Assert.Equal(row.H, extents[1], 3);
            Assert.Equal(row.D, extents[2], 3);
        }
        Assert.Equal(70, graph.RootElement.GetProperty("portals").GetArrayLength());
        Assert.Equal(70, graph.RootElement.GetProperty("portals").EnumerateArray().Count(p => p.GetProperty("active_in_hierarchy").GetBoolean() && p.GetProperty("enabled").GetBoolean()));
    }

    [Fact]
    public void NoNodeOfTheExportedGraphIsMirroredAndTheClientRuleAcceptsEveryScale()
    {
        using var graph = ExportedGraph();
        if (graph == null) return;
        var root = graph.RootElement;
        IEnumerable<long> Nodes(string key) => root.GetProperty(key).EnumerateArray().Select(i => i.GetProperty("node_id").GetInt64());
        var parents = root.GetProperty("nodes").EnumerateArray().Where(n => n.GetProperty("parent_id").ValueKind == JsonValueKind.Number)
            .Select(n => n.GetProperty("parent_id").GetInt64());
        var mirrored = AcousticVolumeRules.MirroredVolumeNodes(Nodes("areas"), Nodes("rooms").Concat(Nodes("portals")).Concat(Nodes("groups")).Concat(Nodes("systems")), parents);
        foreach (var node in root.GetProperty("nodes").EnumerateArray())
        {
            var s = node.GetProperty("scale");
            float x = s.GetProperty("x").GetSingle(), y = s.GetProperty("y").GetSingle(), z = s.GetProperty("z").GetSingle();
            // no node is mirrored (extract_spatial_audio.REVIEWED_MIRRORED_VOLUMES lists none for this map): a negative scale would need a reviewed rule for it
            Assert.True(x >= 0 && y >= 0 && z >= 0, "a negative scale needs a reviewed rule for this map");
            Assert.Null(AcousticVolumeRules.ScaleProblem(x, y, z, mirrored.Contains(node.GetProperty("id").GetInt64())));
        }
        Assert.Equal(163, root.GetProperty("nodes").GetArrayLength());
    }

    [Fact]
    public void TheGraphHasOneRoomToneThatEveryRoomPlaysAndTheBakeCountsAgreeWithTheSceneInfo()
    {
        using var graph = ExportedGraph();
        if (graph == null) return;
        var root = graph.RootElement;
        var clips = root.GetProperty("clips").EnumerateArray().ToArray();
        Assert.Single(clips);
        Assert.Equal("amb_arena_train_indoor", clips[0].GetProperty("name").GetString());
        Assert.Equal("sharedassets187.assets_4.wav", clips[0].GetProperty("decoded").GetProperty("file").GetString());
        Assert.Equal("sharedassets187.resource", clips[0].GetProperty("source_metadata").GetProperty("m_Resource").GetProperty("m_Source").GetString());
        Assert.All(root.GetProperty("rooms").EnumerateArray(), r => Assert.Equal("sharedassets187.assets:4", r.GetProperty("ambient_data").GetProperty("room_tone").GetString()));
        var bake = root.GetProperty("bake");
        Assert.Equal((1067399L, 601, 31042), (bake.GetProperty("bytes").GetInt64(), bake.GetProperty("room_pairs_count").GetInt32(), bake.GetProperty("routes_count").GetInt32()));
        var info = root.GetProperty("systems")[0].GetProperty("location_info");
        Assert.Equal((37, 70, 601, 31042), (info.GetProperty("rooms_count").GetInt32(), info.GetProperty("portals_count").GetInt32(), info.GetProperty("room_pairs_count").GetInt32(), info.GetProperty("routes_count").GetInt32()));
        Assert.Equal((687, 4401), (info.GetProperty("max_routes_count").GetInt32(), info.GetProperty("max_route_portals_count").GetInt32()));
        Assert.Equal("AudioBakeData/arena_train_sound_new.audiobakedata", info.GetProperty("relative_bake_data_path").GetString().Replace('\\', '/'));
    }

    // ---- the staged package (dist/BepInEx/plugins/maschine-ArenaMapPort/acoustics/arena_railwaystation, written by every Release client build AFTER the promotion) ----

    static string StagedFolder()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "dist", "BepInEx", "plugins", "maschine-ArenaMapPort", "acoustics", "arena_railwaystation");
            if (Directory.Exists(path)) return path;
        }
        return null;
    }

    [Fact]
    public void TheStagedPackageHoldsTheGraphTheOriginalBakeAndTheRoomToneIdenticalToTheExport()
    {
        var staged = StagedFolder();
        var export = PackageFolder();
        if (staged == null || export == null) return;   // not staged until the 1.0.0 promotion, or no extracted package on this machine
        var names = Directory.GetFiles(staged).Select(Path.GetFileName).Order().ToArray();
        Assert.Equal(new[] { "sharedassets187.assets_4.wav", "source.audiobakedata", "spatial-audio.json" }, names);
        foreach (var name in names)
            Assert.True(File.ReadAllBytes(Path.Combine(export, name)).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(staged, name))), name);
        using var graph = JsonDocument.Parse(File.ReadAllText(Path.Combine(staged, "spatial-audio.json")));
        var tones = graph.RootElement.GetProperty("clips").EnumerateArray().Select(c => c.GetProperty("decoded").GetProperty("file").GetString()).ToArray();
        Assert.Equal(new[] { "sharedassets187.assets_4.wav" }, tones);
        Assert.Equal("source.audiobakedata", graph.RootElement.GetProperty("bake").GetProperty("file").GetString());
        Assert.Equal(new FileInfo(Path.Combine(staged, "source.audiobakedata")).Length, graph.RootElement.GetProperty("bake").GetProperty("bytes").GetInt64());
        foreach (var tone in graph.RootElement.GetProperty("clips").EnumerateArray())
            Assert.Equal(new FileInfo(Path.Combine(staged, tone.GetProperty("decoded").GetProperty("file").GetString())).Length, tone.GetProperty("decoded").GetProperty("bytes").GetInt64());
    }

    [Fact]
    public void TheClientCsprojStagesTheAcousticsLikeTheOtherMapsOnceThePromotionAddedTheRow()
    {
        string csproj = null;
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null && csproj == null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "ArenaMapPort.Client", "ArenaMapPort.Client.csproj");
            if (File.Exists(path)) csproj = File.ReadAllText(path);
        }
        Assert.NotNull(csproj);
        // Catalog-only until the promotion: no row yet, and then the row must have exactly the shape of the other maps (and the Error guard must name the graph).
        if (!csproj.Contains("arena_railwaystation\\**\\spatial-audio.json")) return;
        Assert.Contains("$(ArenaMapPortAcousticsDir)\\arena_railwaystation\\**\\spatial-audio.json;$(ArenaMapPortAcousticsDir)\\arena_railwaystation\\**\\source.audiobakedata;$(ArenaMapPortAcousticsDir)\\arena_railwaystation\\**\\*.wav\"><MapKey>arena_railwaystation</MapKey>", csproj);
        Assert.Contains("$(ArenaMapPortAcousticsDir)\\arena_railwaystation\\spatial-audio.json", csproj);
    }
}
