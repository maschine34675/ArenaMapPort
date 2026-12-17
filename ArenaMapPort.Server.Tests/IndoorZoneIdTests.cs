#nullable disable
using System.Globalization;
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using Newtonsoft.Json.Linq;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>The rules of IndoorZoneIdRepairs (release 1.0.1): which zones share a number. Host test pending.</summary>
public sealed class IndoorZoneIdModelTests
{
    static IndoorZoneBox B(float x0, float x1, float z0 = 0, float z1 = 1, float y0 = 0, float y1 = 1) =>
        new IndoorZoneBox(x0, y0, z0, x1, y1, z1);

    static IndoorZonePlan Plan(params IndoorZoneBox[] boxes) => IndoorZoneIdModel.Plan(boxes, new int[boxes.Length]);

    [Fact]
    public void NoZonesIsNoZones()
    {
        var plan = Plan();
        Assert.Equal(IndoorZoneOutcome.NoZones, plan.Outcome);
        Assert.Empty(plan.Ids);
        Assert.Equal(0, plan.GroupCount);
    }

    [Fact]
    public void OneZoneGetsTheFirstId()
    {
        var plan = Plan(B(0, 1));
        Assert.Equal(IndoorZoneOutcome.Assigned, plan.Outcome);
        Assert.Equal(new[] { 1 }, plan.Ids);
        Assert.Equal(1, plan.GroupCount);
    }

    [Fact]
    public void TouchingAndOverlappingBoxesShareANumber()
    {
        Assert.Equal(new[] { 1, 1 }, Plan(B(0, 1), B(1, 2)).Ids);
        Assert.Equal(new[] { 1, 1 }, Plan(B(0, 3), B(1, 2)).Ids);
    }

    [Fact]
    public void AGapOfOnePointNineMergesAndTwoPointOneDoesNot()
    {
        Assert.Equal(new[] { 1, 1 }, Plan(B(0, 1), B(2.9f, 4)).Ids);
        Assert.Equal(new[] { 1, 2 }, Plan(B(0, 1), B(3.1f, 4)).Ids);
        Assert.Equal(new[] { 1, 1 }, Plan(B(0, 1), B(3.0f, 4)).Ids); // exactly the merge gap
    }

    [Fact]
    public void FarApartOnOneAxisOnlyIsTwoGroups()
    {
        // overlap in x and z, 10 m apart in y
        var plan = Plan(B(0, 1, 0, 1, 0, 1), B(0, 1, 0, 1, 11, 12));
        Assert.Equal(new[] { 1, 2 }, plan.Ids);
        Assert.Equal(2, plan.GroupCount);
    }

    [Fact]
    public void AChainMergesTransitively()
    {
        var plan = Plan(B(0, 1), B(2, 3), B(4, 5)); // A and C are 3 m apart (merge gap 2), B bridges them
        Assert.Equal(new[] { 1, 1, 1 }, plan.Ids);
        var far = Plan(B(0, 1), B(100, 101), B(1.5f, 2.5f), B(3.5f, 4.5f)); // A-C-D chain, B alone
        Assert.Equal(new[] { 1, 2, 1, 1 }, far.Ids);
        Assert.Equal(2, far.GroupCount);
    }

    [Fact]
    public void GroupsAreNumberedByTheirLowestZoneIndex()
    {
        var plan = Plan(B(0, 1), B(50, 51), B(100, 101), B(51.5f, 52), B(0.5f, 2));
        Assert.Equal(new[] { 1, 2, 3, 2, 1 }, plan.Ids);
        Assert.Equal(3, plan.GroupCount);
    }

    [Theory]
    [InlineData(10)]
    [InlineData(-3)]
    public void AnyNonZeroNumberLeavesTheMapAsAuthored(int id)
    {
        var boxes = new[] { B(0, 1), B(50, 51), B(100, 101) };
        var ids = new[] { 0, id, 0 };
        var plan = IndoorZoneIdModel.Plan(boxes, ids);
        Assert.Equal(IndoorZoneOutcome.ArenaNumbered, plan.Outcome);
        Assert.Equal(ids, plan.Ids);
        Assert.Equal(1, plan.ArenaNumberedCount);
        Assert.NotSame(ids, plan.Ids);
    }

    [Fact]
    public void PlanningAgainOverAnAssignedResultLeavesItAlone()
    {
        var boxes = new[] { B(0, 1), B(50, 51), B(0.5f, 2) };
        var first = IndoorZoneIdModel.Plan(boxes, new int[3]);
        var second = IndoorZoneIdModel.Plan(boxes, first.Ids);
        Assert.Equal(IndoorZoneOutcome.ArenaNumbered, second.Outcome);
        Assert.Equal(first.Ids, second.Ids);
    }

    [Fact]
    public void ABrokenBoxIsItsOwnGroupAndStillGetsANumber()
    {
        float nan = float.NaN;
        var plan = Plan(B(0, 1), new IndoorZoneBox(nan, 0, 0, 1, 1, 1), B(0.5f, 2), B(5, 4), new IndoorZoneBox(0, 0, 0, float.PositiveInfinity, 1, 1));
        Assert.Equal(new[] { 1, 2, 1, 3, 4 }, plan.Ids);
        Assert.Equal(4, plan.GroupCount);
        // an inverted box that would merge with its neighbour if taken at face value (gap 0.5 m) is still its own group
        Assert.Equal(new[] { 1, 2 }, Plan(B(0, 1), new IndoorZoneBox(1.5f, 0, 0, 0.5f, 1, 1)).Ids);
    }

    [Fact]
    public void TheLogLinesAreExact()
    {
        var boxes = new[] { B(0, 1), B(50, 51), B(100, 101) };
        Assert.Equal("[IndoorZones] map=arena_prison zones=3: numbered 3 zone(s) in 3 group(s), ids 1..3 (Arena numbers none; merge gap 2 m)",
            IndoorZoneIdModel.DescribeLine("arena_prison", IndoorZoneIdModel.Plan(boxes, new int[3])));
        var ids = new int[30]; for (int i = 0; i < 13; i++) ids[i] = 116;
        var many = new IndoorZoneBox[30]; for (int i = 0; i < 30; i++) many[i] = B(i * 10, i * 10 + 1);
        Assert.Equal("[IndoorZones] map=arena_bay5 zones=30: left as authored (Arena numbers 13 of 30 zone(s))",
            IndoorZoneIdModel.DescribeLine("arena_bay5", IndoorZoneIdModel.Plan(many, ids)));
        Assert.Equal("[IndoorZones] map=arena_x zones=0: no indoor zone",
            IndoorZoneIdModel.DescribeLine("arena_x", Plan()));
        Assert.Equal("[IndoorZones] map=arena_x zones=4: switched off, zones left as authored", IndoorZoneIdModel.OffLine("arena_x", 4));
    }
}

/// <summary>The nine accepted packages' indoor triggers through the planner. Skips (returns) when the ignored work folder is absent.</summary>
public sealed class IndoorZoneIdRealDataTests
{
    static string ExtractRoot()
    {
        string env = Environment.GetEnvironmentVariable("ARENAMAPPORT_EXTRACT_ROOT");
        if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(env)) return env;
        env = Environment.GetEnvironmentVariable("ARENAMAPPORT_WORK_DIR");
        if (!string.IsNullOrWhiteSpace(env) && Directory.Exists(Path.Combine(env, "extract"))) return Path.Combine(env, "extract");
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "work", "extract");
            if (Directory.Exists(path)) return path;
        }
        return null;
    }

    static (IndoorZoneBox[] boxes, int[] ids)? Load(string package)
    {
        string root = ExtractRoot();
        if (root == null) return null;
        string file = Path.Combine(root, package, "raincover", "raincover.json");
        Assert.True(File.Exists(file), "the work folder exists but the package is missing: " + file);
        var triggers = (JArray)JObject.Parse(File.ReadAllText(file))["indoor_triggers"];
        var boxes = new IndoorZoneBox[triggers.Count];
        var ids = new int[triggers.Count];
        for (int i = 0; i < triggers.Count; i++)
        {
            var t = triggers[i];
            var c = (JArray)t["bounds_center"];
            var s = (JArray)t["bounds_size"];
            float cx = (float)c[0], cy = (float)c[1], cz = (float)c[2];
            float hx = (float)s[0] / 2f, hy = (float)s[1] / 2f, hz = (float)s[2] / 2f;
            boxes[i] = new IndoorZoneBox(cx - hx, cy - hy, cz - hz, cx + hx, cy + hy, cz + hz);
            ids[i] = (int)t["area_auto_id"];
        }
        return (boxes, ids);
    }

    [Theory]
    [InlineData("equator-native-v5", 1, 1)]
    [InlineData("bay5-native-v5", 30, 13)]
    [InlineData("airpit-native-v10", 2, 1)]
    [InlineData("railwaystation-native-v2", 1, 1)]
    public void MapsWithNumberedZonesStayAsAuthored(string package, int zones, int numbered)
    {
        var data = Load(package);
        if (data == null) return;
        var plan = IndoorZoneIdModel.Plan(data.Value.boxes, data.Value.ids);
        Assert.Equal(IndoorZoneOutcome.ArenaNumbered, plan.Outcome);
        Assert.Equal(zones, plan.Ids.Length);
        Assert.Equal(numbered, plan.ArenaNumberedCount);
        Assert.Equal(data.Value.ids, plan.Ids);
    }

    [Theory]
    [InlineData("bowl-native-v2", 10, new[] { 3, 1, 1, 1, 1, 1, 1, 1 }, 8)]
    [InlineData("iceberg-native-v2", 23, new[] { 22, 1 }, 2)]
    [InlineData("autoservice-native-v2", 1, new[] { 1 }, 1)]
    [InlineData("yard-native-v2", 9, new[] { 1, 1, 1, 1, 1, 1, 1, 1, 1 }, 9)]
    [InlineData("prison-native-v2", 45, new[] { 38, 6, 1 }, 3)]
    public void MapsWithoutArenaNumbersGetBuildingGroups(string package, int zones, int[] sizesOrCount, int groups)
    {
        var data = Load(package);
        if (data == null) return;
        var plan = IndoorZoneIdModel.Plan(data.Value.boxes, data.Value.ids);
        Assert.Equal(IndoorZoneOutcome.Assigned, plan.Outcome);
        Assert.Equal(zones, plan.Ids.Length);
        Assert.Equal(groups, plan.GroupCount);
        Assert.All(plan.Ids, id => Assert.InRange(id, 1, groups));

        // group sizes (largest first), pinned where the lead's numbers name them
        var sizes = plan.Ids.GroupBy(i => i).Select(g => g.Count()).OrderByDescending(n => n).ToArray();
        if (package == "bowl-native-v2" || package == "iceberg-native-v2" || package == "prison-native-v2")
            Assert.Equal(sizesOrCount, sizes);
        if (package == "yard-native-v2")
            Assert.All(sizes, n => Assert.Equal(1, n));
    }

    [Theory]
    [InlineData("prison-native-v2", 3.0, 4.0)]
    [InlineData("bowl-native-v2", 3.5, 5.0)]
    [InlineData("yard-native-v2", 10.0, 15.0)]
    [InlineData("iceberg-native-v2", 20.0, 26.0)]
    public void TheSmallestGapBetweenTwoGroupsIsClearlyAboveTheMergeGap(string package, double atLeast, double atMost)
    {
        var data = Load(package);
        if (data == null) return;
        var boxes = data.Value.boxes;
        var plan = IndoorZoneIdModel.Plan(boxes, data.Value.ids);
        float smallest = float.MaxValue;
        for (int i = 0; i < boxes.Length; i++)
            for (int j = i + 1; j < boxes.Length; j++)
                if (plan.Ids[i] != plan.Ids[j])
                    smallest = Math.Min(smallest, IndoorZoneIdModel.MaxAxisGap(boxes[i], boxes[j]));
        Assert.True(smallest > IndoorZoneIdModel.MergeGap * 1.5f, $"{package}: smallest gap {smallest.ToString(CultureInfo.InvariantCulture)} m");
        Assert.InRange((double)smallest, atLeast, atMost);
    }
}

/// <summary>The glue of release 1.0.1 pinned as text: the Unity files are not linked into the tests.</summary>
public sealed class IndoorZoneIdSourcePinTests
{
    static string ClientDirectory()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "ArenaMapPort.Client");
            if (File.Exists(Path.Combine(path, "Plugin.cs"))) return path;
        }
        throw new DirectoryNotFoundException("ArenaMapPort.Client");
    }

    static string Source(string file) => File.ReadAllText(Path.Combine(ClientDirectory(), file)).Replace("\r\n", "\n");

    static string Code(string file) => Regex.Replace(Regex.Replace(Source(file), @"/\*.*?\*/", "", RegexOptions.Singleline), @"//[^\n]*", "");

    [Fact]
    public void ThePlayerInitPrefixAppliesTheZonesAfterTheGateAndTheManagerFallback()
    {
        string code = Code("EnvironmentRepairs.cs");
        int gate = code.IndexOf("if (!ArenaMapRaid.IsLoaded())", StringComparison.Ordinal);
        int fallback = code.IndexOf("new GameObject(\"EnvironmentManager(ArenaFallback)\")", StringComparison.Ordinal);
        int apply = code.IndexOf("IndoorZoneIdRepairs.Apply()", StringComparison.Ordinal);
        Assert.True(gate >= 0 && fallback > gate && apply > fallback, "Apply must follow the gate and the fallback");
        Assert.Equal(1, Regex.Matches(code, @"IndoorZoneIdRepairs\.Apply\(\)").Count);
    }

    [Fact]
    public void TheRepairLatchesOnTheManagerInstanceAndNeverSearchesTheScene()
    {
        string code = Code("IndoorZoneIdRepairs.cs");
        Assert.Contains("ReferenceEquals(manager, _doneFor)", code);
        Assert.DoesNotContain("FindObjectsOfType", code);
        Assert.DoesNotContain("FindObjectsOfTypeAll", code);
        Assert.Contains("manager.GetComponentsInChildren<IndoorTrigger>()", code);
        Assert.Contains("Plugin.Instance.Settings.Bind", code);
        Assert.DoesNotContain("Plugin.Instance.Config.Bind", code);
        Assert.Contains("\"IndoorZoneIds\"", code);
        int latch = code.IndexOf("_doneFor = manager", StringComparison.Ordinal);
        int tryAt = Regex.Match(code.Substring(latch), @"\btry\s*\{").Index + latch;
        int search = code.IndexOf("GetComponentsInChildren", StringComparison.Ordinal);
        Assert.True(latch > 0 && tryAt > latch && search > tryAt, "latch first, then the pass inside try");
        Assert.Contains("catch (Exception", code);
        Assert.Equal(1, Regex.Matches(code, "LogWarning").Count);
    }

    [Fact]
    public void TheOffSwitchIsReadBeforeAnythingIsWritten()
    {
        string code = Code("IndoorZoneIdRepairs.cs");
        int read = code.IndexOf("_enabled.TryGetValue(map.Key, out var entry)", StringComparison.Ordinal);
        int off = code.IndexOf("IndoorZoneIdModel.OffLine(", StringComparison.Ordinal);
        int ret = code.IndexOf("return;", off, StringComparison.Ordinal);
        int assigned = code.IndexOf("plan.Outcome == IndoorZoneOutcome.Assigned", StringComparison.Ordinal);
        int write = code.IndexOf("triggers[i].AreaAutoId = plan.Ids[i]", StringComparison.Ordinal);
        Assert.Contains("!entry.Value", code);
        Assert.True(read > 0 && off > read && ret > off && assigned > ret && write > assigned, "key read, off line and return, then the guarded write");
        Assert.Equal(1, Regex.Matches(code, @"AreaAutoId = ").Count);
    }

    [Fact]
    public void TheKeyIsADeveloperKey()
    {
        Assert.DoesNotContain("IndoorZoneIds", Source("CompactConfiguration.cs"));
        Assert.DoesNotContain("IndoorZoneIds", Source("MapConfigVisibility.cs"));
    }

    [Fact]
    public void HarmonyPatchesBindsTheKeyAndInstallsTheGuardThroughVerify()
    {
        string code = Code("HarmonyPatches.cs");
        Assert.Contains("IndoorZoneIdRepairs.BindConfig();", code);
        Assert.Contains("InstallBuildingLayerGuard(harmony);", code);
        Assert.Matches(@"typeof\(ControlBuildingLayer\), typeof\(AssaultBuildingLayer\), typeof\(ControlBuildingNoTargetLayer\)", code);
        int install = code.IndexOf("static void InstallBuildingLayerGuard", StringComparison.Ordinal);
        int verify = code.IndexOf("Verify(target, type, \"ShallUseNow\")", install, StringComparison.Ordinal);
        int patch = code.IndexOf("harmony.Patch(target, prefix: new HarmonyMethod(prefix))", install, StringComparison.Ordinal);
        Assert.True(install > 0 && verify > install && patch > verify);
    }

    [Fact]
    public void TheGuardPrefixTestsTheMapBeforeItTouchesTheResult()
    {
        string code = Code("BuildingLayerGuard.cs");
        int gate = code.IndexOf("ArenaMapRaid.IsLoaded()", StringComparison.Ordinal);
        int result = code.IndexOf("__result = false", StringComparison.Ordinal);
        Assert.True(gate > 0 && result > gate);
        Assert.Contains("if (!ArenaMapRaid.IsLoaded())", code);
        Assert.Matches(@"__result = false;\s*return false;", code);
        Assert.Contains("return true;", code.Substring(gate, result - gate));
        Assert.Equal(1, Regex.Matches(code, "__result =").Count);
        Assert.Contains("ref bool __result", code);
    }
}
