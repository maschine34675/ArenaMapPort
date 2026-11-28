#nullable disable
using System.Text.Json;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Prison's native acoustic graph as the client sees it (PLAN-PRISON item 12, docs/progress/prison-release.md; staged with the 1.0.0 promotion): 41 active
/// rooms from Arena's Sound scene (level205), six outdoor (EAudioRoomTypeMask 1 for five of them and 64 for Outdoor_main) and 35 indoor with the detailed
/// type bits 2048 (IndoorBrick, 34 rooms) and 4096 (IndoorConcrete, one), none of them metal and none a hall (the largest floor edge is 27.5 m). The table
/// is the full AABB size of each room in metres (twice the bounds extents), computed offline from the exported graph. RoomShotAcousticsModel and
/// RoomReverb are generic by type and size, so the map needs no row there; these tests pin what they make of the 41 rooms, so an Arena update that changes
/// a type or a size is seen, that the exported graph is one the client's own reading can take (two mirrored volumes and no null portal pointer anywhere),
/// and that the staged package, once it exists, is the one that was exported. No file digest of Arena content is kept here.
/// </summary>
public sealed class PrisonAcousticsTests
{
    const int OutdoorGeneric = 0x1, OutdoorCommon = 0x40;

    // (room_id, path below SpatialAudioSystem/, type, outdoor flag, W, H, D, class)
    static readonly (int RoomId, string Path, int Type, bool Outdoor, float W, float H, float D, RoomShotClass Class)[] Rooms =
    {
        (1, "To_Middle_Room_1 (4)", 2048, false, 10.492f, 4.085f, 11.21f, RoomShotClass.Shop),
        (2, "Outdoor/Outdoor_up_left", OutdoorGeneric, true, 27.676f, 14.978f, 22.125f, RoomShotClass.Outdoor),
        (3, "Pet_skelet", 2048, false, 5.136f, 3.267f, 9.373f, RoomShotClass.Shop),
        (4, "To_Middle_Room_1", 2048, false, 7.169f, 3.991f, 7.062f, RoomShotClass.Shop),
        (5, "Pet_generator", 2048, false, 9.534f, 3.16f, 11.388f, RoomShotClass.Shop),
        (6, "Respawn_2_To_Right_Side_1 (1)", 2048, false, 3.621f, 2.605f, 3.615f, RoomShotClass.Shop),
        (7, "Respawn_1/Respawn_1_main_room", 2048, false, 23.455f, 6.096f, 18.105f, RoomShotClass.Shop),
        (8, "Respawn_1/Respawn_1_L_shape", 2048, false, 8.755f, 2.911f, 20.519f, RoomShotClass.Shop),
        (9, "To_Middle_Room_up_stair", 2048, false, 5.082f, 3.8f, 5.948f, RoomShotClass.Shop),
        (10, "Outdoor/Outdoor_low_left", OutdoorGeneric, true, 28.416f, 15.718f, 16.877f, RoomShotClass.Outdoor),
        (11, "Outdoor/Outdoor_gates", OutdoorGeneric, true, 34.088f, 14.978f, 21.896f, RoomShotClass.Outdoor),
        (12, "Respawn_2_To_Right_Side_2", 2048, false, 3.012f, 3.096f, 2.79f, RoomShotClass.Shop),
        (13, "Respawn_1/Respawn_1_tonnel", 2048, false, 7.355f, 3.057f, 3.586f, RoomShotClass.Shop),
        (14, "To_Middle_Room_1 (1)", 2048, false, 14.842f, 4.498f, 10.982f, RoomShotClass.Shop),
        (15, "Respawn_1_Tower_2", 4096, false, 17.389f, 8.273f, 16.846f, RoomShotClass.Shop),
        (16, "To_Middle_Room_low", 2048, false, 13.543f, 3.494f, 15.809f, RoomShotClass.Shop),
        (17, "To_Middle_Room_2", 2048, false, 6.769f, 3.991f, 6.832f, RoomShotClass.Shop),
        (18, "To_Middle_Room_1 (3)", 2048, false, 7.84f, 3.334f, 7.111f, RoomShotClass.Shop),
        (19, "To_Middle_Room_6", 2048, false, 13.011f, 8.374f, 10.32f, RoomShotClass.Shop),
        (20, "Middle_Room_Main", 2048, false, 27.472f, 9.733f, 16.404f, RoomShotClass.Shop),
        (21, "To_Middle_Room_Main_2", 2048, false, 15.982f, 6.838f, 12.661f, RoomShotClass.Shop),
        (22, "Tower_3", 2048, false, 5.612f, 8.854f, 5.777f, RoomShotClass.Shop),
        (23, "Respawn_2_To_Left_Side_2", 2048, false, 7.462f, 3.407f, 5.865f, RoomShotClass.Shop),
        (24, "Respawn_2_To_Right_Side_1", 2048, false, 3.012f, 3.407f, 3.291f, RoomShotClass.Shop),
        (25, "Middle_Room_2", 2048, false, 15.401f, 9.733f, 17.99f, RoomShotClass.Shop),
        (26, "To_Middle_Room_Main_1", 2048, false, 10.933f, 3.883f, 12.26f, RoomShotClass.Shop),
        (27, "Outdoor/Outdoor_main", OutdoorCommon, true, 226.593f, 42.439f, 309.748f, RoomShotClass.Outdoor),
        (28, "Pet_room", 2048, false, 4.83f, 5.561f, 6.171f, RoomShotClass.Shop),
        (29, "Outdoor/Outdoor_back", OutdoorGeneric, true, 27.978f, 22.825f, 73.154f, RoomShotClass.Outdoor),
        (30, "To_Middle_Room_1 (2)", 2048, false, 11.529f, 4.114f, 14.155f, RoomShotClass.Shop),
        (31, "Pet_kitchen", 2048, false, 8.993f, 3.267f, 6.922f, RoomShotClass.Shop),
        (32, "Respawn_2", 2048, false, 5.775f, 5.561f, 6.68f, RoomShotClass.Shop),
        (33, "Middle_Room", 2048, false, 20.455f, 11.698f, 26.557f, RoomShotClass.Shop),
        (34, "To_Tower_3", 2048, false, 5.2f, 3.09f, 6.845f, RoomShotClass.Shop),
        (35, "Respawn_2_To_Left_Side_1", 2048, false, 3.725f, 3.407f, 3.826f, RoomShotClass.Shop),
        (36, "Outdoor/Outdoor_small", OutdoorGeneric, true, 16.104f, 14.978f, 27.157f, RoomShotClass.Outdoor),
        (37, "Respawn_1/Respawn_1_Tower_1", 2048, false, 13.817f, 9.31f, 13.821f, RoomShotClass.Shop),
        (38, "To_Middle_Room_4", 2048, false, 9.104f, 5.859f, 9.273f, RoomShotClass.Shop),
        (39, "To_Middle_Room_up", 2048, false, 10.327f, 4.054f, 10.567f, RoomShotClass.Shop),
        (40, "Respawn_1/Respawn_1_map_room", 2048, false, 18.717f, 5.066f, 13.772f, RoomShotClass.Shop),
        (41, "To_Middle_Room_3", 2048, false, 7.846f, 3.955f, 7.577f, RoomShotClass.Shop),
    };

    static RoomShotClass Resolve(int type, bool outdoor, float w, float h, float d, out RoomShotPreset preset)
        => RoomShotAcousticsModel.Resolve(type, outdoor, false, w, h, d, null, out preset);

    [Fact]
    public void PrisonRoomsClassifyAsDocumented()
    {
        Assert.Equal(Enumerable.Range(1, 41), Rooms.Select(r => r.RoomId).Order());
        var defaults = RoomShotTuning.Default;
        foreach (var r in Rooms)
        {
            var cls = Resolve(r.Type, r.Outdoor, r.W, r.H, r.D, out var preset);
            Assert.True(r.Class == cls, $"room {r.RoomId} {r.Path}: expected {r.Class}, got {cls}");
            if (r.Class == RoomShotClass.Outdoor) { Assert.Null(preset); continue; }
            var t = defaults.For(cls);
            Assert.Equal(new[] { t.Walls, t.Walls, t.Ceiling, t.Floor, t.Walls, t.Walls }, preset.Materials);
            // Every indoor room is far below the 50 m cap: the shoebox is the real AABB.
            Assert.Equal(r.W, preset.Width, 3);
            Assert.Equal(r.H, preset.Height, 3);
            Assert.Equal(r.D, preset.Depth, 3);
        }
        Assert.Equal(35, Rooms.Count(r => r.Class == RoomShotClass.Shop));
        Assert.Equal(6, Rooms.Count(r => r.Class == RoomShotClass.Outdoor));
        Assert.Equal(0, Rooms.Count(r => r.Class == RoomShotClass.Hall));
        Assert.Equal(0, Rooms.Count(r => r.Class == RoomShotClass.Metal));
    }

    [Fact]
    public void NoIndoorRoomIsAHallOrMetalAndTheLargestFloorEdgeIsWellBelowTheHallEdge()
    {
        foreach (var r in Rooms.Where(r => !r.Outdoor))
        {
            Assert.Equal(0, r.Type & (RoomShotAcousticsModel.IndoorMetalThin | RoomShotAcousticsModel.IndoorMetalThick));
            Assert.True(Math.Max(r.W, r.D) < RoomShotAcousticsModel.HallMinFloorEdge, $"room {r.RoomId}");
            Assert.True(Math.Min(r.W, Math.Min(r.H, r.D)) >= RoomShotAcousticsModel.MinDimension, $"room {r.RoomId}");
        }
        Assert.InRange(Rooms.Where(r => !r.Outdoor).Max(r => Math.Max(r.W, r.D)), 27f, 28f);   // Middle_Room_Main, 27.47 m
    }

    [Fact]
    public void TheSixOutdoorRoomsAreOutdoorByTheFlagAndByTheTypeBit()
    {
        var outdoor = Rooms.Where(r => r.Outdoor).ToArray();
        Assert.Equal(new[] { 2, 10, 11, 27, 29, 36 }, outdoor.Select(r => r.RoomId).Order());
        Assert.Equal(new[] { OutdoorGeneric, OutdoorGeneric, OutdoorGeneric, OutdoorGeneric, OutdoorGeneric, OutdoorCommon }, outdoor.Select(r => r.Type).Order());
        foreach (var r in outdoor)
        {
            Assert.NotEqual(0, r.Type & RoomShotAcousticsModel.OutdoorBits);
            foreach (var flag in new[] { true, false })
                Assert.Equal(RoomShotClass.Outdoor, Resolve(r.Type, flag, r.W, r.H, r.D, out _));
        }
        // an indoor type with the outdoor flag set is outdoor too
        Assert.Equal(RoomShotClass.Outdoor, Resolve(2048, true, 10f, 3f, 10f, out _));
        // Outdoor_main (226.6 x 309.7 m) is outdoor whatever its size: the Hall edge never applies to an outdoor room
        var main = outdoor.Single(r => r.RoomId == 27);
        Assert.True(Math.Max(main.W, main.D) > RoomShotAcousticsModel.HallMinFloorEdge);
        Assert.Equal(RoomShotClass.Outdoor, Resolve(main.Type, main.Outdoor, main.W, main.H, main.D, out _));
    }

    // RoomReverb's TableHandler gives every room a mixer category by the isolated and outdoor FLAGS only (isolated 8, outdoor 67, else 4) and
    // refuses the graph ("conflicting mixer room category") when one room type would get two.
    static int MixerCategory(bool outdoor, bool isolated) => isolated ? 8 : outdoor ? 67 : 4;

    [Fact]
    public void EveryRoomTypeMapsToOneMixerCategoryAndTheShotRuleAgreesWithIt()
    {
        var categories = new Dictionary<int, int>();
        foreach (var r in Rooms)
        {
            int category = MixerCategory(r.Outdoor, false);
            Assert.True(!categories.TryGetValue(r.Type, out int previous) || previous == category,
                $"room {r.RoomId} {r.Path}: type {r.Type} would get categories {previous} and {category}");
            categories[r.Type] = category;
            Assert.Equal(category == 67, RoomShotAcousticsModel.IsOutdoor(r.Type, r.Outdoor, false));
        }
        Assert.Equal(4, categories.Count);
        Assert.Equal(4, categories[2048]);
        Assert.Equal(4, categories[4096]);
        Assert.Equal(67, categories[OutdoorGeneric]);
        Assert.Equal(67, categories[OutdoorCommon]);
        Assert.DoesNotContain(0, categories.Keys); // RoomReverb refuses a type-0 room
    }

    // ---- the exported graph itself (ignored work/extract/spatial-audio; no-op where the package is not reachable) -------------------------------

    static string PackageFolder()
    {
        var env = Environment.GetEnvironmentVariable("ARENAMAPPORT_SPATIAL_AUDIO_DIR");
        var candidates = new List<string>();
        if (!string.IsNullOrEmpty(env)) candidates.Add(Path.Combine(env, "arena_prison"));
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
            candidates.Add(Path.Combine(dir.FullName, "work", "extract", "spatial-audio", "arena_prison"));
        return candidates.FirstOrDefault(c => File.Exists(Path.Combine(c, "spatial-audio.json")));
    }

    static JsonDocument ExportedGraph()
    {
        var folder = PackageFolder();
        return folder == null ? null : JsonDocument.Parse(File.ReadAllText(Path.Combine(folder, "spatial-audio.json")));
    }

    static bool Active(JsonElement item) => item.GetProperty("enabled").GetBoolean() && item.GetProperty("active_in_hierarchy").GetBoolean();

    [Fact]
    public void TheRoomTableIsTheExportedGraphWhenThePackageIsPresent()
    {
        using var graph = ExportedGraph();
        if (graph == null) return;   // package not reachable from this checkout: the offline check of 2026-11-28 stands
        Assert.Equal("arena_prison", graph.RootElement.GetProperty("map_key").GetString());
        Assert.Equal("level205", graph.RootElement.GetProperty("source_scene").GetString());
        var all = graph.RootElement.GetProperty("rooms").EnumerateArray().ToArray();
        Assert.Equal(42, all.Length);
        var rooms = all.Where(Active).ToArray();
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
        Assert.Equal(79, graph.RootElement.GetProperty("portals").GetArrayLength());
        Assert.Equal(145, graph.RootElement.GetProperty("areas").GetArrayLength());
        // the one inactive object is the duplicate of native ID 5; it is in no group and carries no tone
        var dead = all.Single(r => !Active(r));
        Assert.Equal(5, dead.GetProperty("room_id").GetInt32());
        Assert.Equal(JsonValueKind.Null, dead.GetProperty("ambient_data").GetProperty("room_tone").ValueKind);
        var grouped = graph.RootElement.GetProperty("groups")[0].GetProperty("room_ids").EnumerateArray().Select(i => i.GetInt64()).ToHashSet();
        Assert.DoesNotContain(dead.GetProperty("id").GetInt64(), grouped);
        Assert.Equal(41, grouped.Count);
    }

    [Fact]
    public void EveryPortalAndNeighbourPointerOfEveryRoomIsANumberSoTheClientsLongCastCannotThrow()
    {
        // NativeSpatialAudio builds RoomConnection.connectingPortals with portals[(long)id] over item["connections"][i]["portal_ids"] for EVERY room, the
        // inactive duplicate of ID 5 included; Newtonsoft's cast of a null token throws. Arena's graph has two null portal pointers on that room's connection
        // to Outdoor_main, which the exporter drops (extract_spatial_audio.REVIEWED_NULL_PORTAL_REFS) and records under dropped_null_portal_refs.
        using var graph = ExportedGraph();
        if (graph == null) return;
        var root = graph.RootElement;
        foreach (var room in root.GetProperty("rooms").EnumerateArray())
            foreach (var connection in room.GetProperty("connections").EnumerateArray())
            {
                Assert.Equal(JsonValueKind.Number, connection.GetProperty("room_id").ValueKind);
                foreach (var id in connection.GetProperty("portal_ids").EnumerateArray())
                    Assert.Equal(JsonValueKind.Number, id.ValueKind);
            }
        foreach (var area in root.GetProperty("rooms").EnumerateArray().SelectMany(r => r.GetProperty("area_ids").EnumerateArray()))
            Assert.Equal(JsonValueKind.Number, area.ValueKind);
        foreach (var portal in root.GetProperty("portals").EnumerateArray())
            foreach (var id in portal.GetProperty("connected_room_ids").EnumerateArray())
                Assert.Equal(JsonValueKind.Number, id.ValueKind);
        var dropped = root.GetProperty("dropped_null_portal_refs").EnumerateArray().Single();
        Assert.Equal(5, dropped.GetProperty("room_id").GetInt32());
        Assert.Equal(2, dropped.GetProperty("count").GetInt32());
    }

    [Fact]
    public void ExactlyTwoNodesAreMirroredAndTheClientRuleAcceptsEveryScaleOfTheGraph()
    {
        using var graph = ExportedGraph();
        if (graph == null) return;
        var root = graph.RootElement;
        IEnumerable<long> Nodes(string key) => root.GetProperty(key).EnumerateArray().Select(i => i.GetProperty("node_id").GetInt64());
        var parents = root.GetProperty("nodes").EnumerateArray().Where(n => n.GetProperty("parent_id").ValueKind == JsonValueKind.Number)
            .Select(n => n.GetProperty("parent_id").GetInt64());
        var mirrored = AcousticVolumeRules.MirroredVolumeNodes(Nodes("areas"), Nodes("rooms").Concat(Nodes("portals")).Concat(Nodes("groups")).Concat(Nodes("systems")), parents);
        var negative = new HashSet<long>();
        foreach (var node in root.GetProperty("nodes").EnumerateArray())
        {
            var s = node.GetProperty("scale");
            float x = s.GetProperty("x").GetSingle(), y = s.GetProperty("y").GetSingle(), z = s.GetProperty("z").GetSingle();
            long id = node.GetProperty("id").GetInt64();
            Assert.Null(AcousticVolumeRules.ScaleProblem(x, y, z, mirrored.Contains(id)));
            if (x < 0 || y < 0 || z < 0) negative.Add(id);
            if (negative.Contains(id)) { Assert.True(x < 0 && y > 0 && z > 0, $"node {id}: mirrored in X only"); }
        }
        // extract_spatial_audio.REVIEWED_MIRRORED_VOLUMES lists two for Prison: the own nodes of two AudioTriggerAreas of Outdoor_gates
        Assert.Equal(new long[] { 314, 322 }, negative.Order());
        Assert.Subset(mirrored, negative);
        Assert.Equal(270, root.GetProperty("nodes").GetArrayLength());
    }

    // ---- the staged package (dist/BepInEx/plugins/maschine-ArenaMapPort/acoustics/arena_prison, written by a Release client build AFTER the promotion) ----

    static string StagedFolder()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "dist", "BepInEx", "plugins", "maschine-ArenaMapPort", "acoustics", "arena_prison");
            if (Directory.Exists(path)) return path;
        }
        return null;
    }

    [Fact]
    public void TheStagedPackageWhenItExistsHoldsTheGraphTheOriginalBakeAndBothRoomTonesIdenticalToTheExport()
    {
        var staged = StagedFolder();
        var export = PackageFolder();
        if (staged == null || export == null) return;   // Prison is not staged before the 1.0.0 promotion (dist keeps the seven maps' 424 files); validate_distribution.py checks the same later
        var names = Directory.GetFiles(staged).Select(Path.GetFileName).Order().ToArray();
        Assert.Equal(new[] { "sharedassets205.assets_21.wav", "sharedassets39.assets_9.wav", "source.audiobakedata", "spatial-audio.json" }, names);
        foreach (var name in names)
            Assert.True(File.ReadAllBytes(Path.Combine(export, name)).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(staged, name))), name);
        // the graph names exactly the two WAVs and the one bake file that sit beside it
        using var graph = JsonDocument.Parse(File.ReadAllText(Path.Combine(staged, "spatial-audio.json")));
        var tones = graph.RootElement.GetProperty("clips").EnumerateArray().Select(c => c.GetProperty("decoded").GetProperty("file").GetString()).Order().ToArray();
        Assert.Equal(new[] { "sharedassets205.assets_21.wav", "sharedassets39.assets_9.wav" }, tones);
        Assert.Equal("source.audiobakedata", graph.RootElement.GetProperty("bake").GetProperty("file").GetString());
        Assert.Equal(new FileInfo(Path.Combine(staged, "source.audiobakedata")).Length, graph.RootElement.GetProperty("bake").GetProperty("bytes").GetInt64());
        foreach (var tone in graph.RootElement.GetProperty("clips").EnumerateArray())
            Assert.Equal(new FileInfo(Path.Combine(staged, tone.GetProperty("decoded").GetProperty("file").GetString())).Length, tone.GetProperty("decoded").GetProperty("bytes").GetInt64());
    }
}
