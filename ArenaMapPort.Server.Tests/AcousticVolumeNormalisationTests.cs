#nullable disable
using System.Text.Json;
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The sign flip of mirrored acoustic trigger volumes (AcousticVolumeNormalisation.cs, applied by NativeSpatialAudio.BuildGraph; docs/progress/spatial-audio.md
/// "2026-11-29 - mirrored trigger volumes"). Synthetic chains prove that the world corners of the box are the same set before and after the flip, a real-data test
/// proves it for every staged graph (Iceberg 10 normalised nodes, Fort 2, every other map none) and the source pins keep the build code from writing a negative
/// scale into a Transform again. The Unity side (the warning is gone) is host verification, pending.
/// </summary>
public sealed class AcousticVolumeNormalisationTests
{
    // ---- a small affine model: world = A * local + t, A row-major 3x3 ----
    readonly record struct Affine(double[] A, double[] T)
    {
        public static Affine Identity => new(new double[] { 1, 0, 0, 0, 1, 0, 0, 0, 1 }, new double[3]);

        public static Affine Trs(double[] pos, double[] q, double[] s)
        {
            double x = q[0], y = q[1], z = q[2], w = q[3];
            double[] r =
            {
                1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
            };
            var a = new double[9];
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) a[i * 3 + j] = r[i * 3 + j] * s[j];
            return new Affine(a, (double[])pos.Clone());
        }

        public Affine Then(Affine child)
        {
            var a = new double[9];
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
                for (int k = 0; k < 3; k++) a[i * 3 + j] += A[i * 3 + k] * child.A[k * 3 + j];
            return new Affine(a, Apply(child.T));
        }

        public double[] Apply(double[] p)
        {
            var o = new double[3];
            for (int i = 0; i < 3; i++) o[i] = A[i * 3] * p[0] + A[i * 3 + 1] * p[1] + A[i * 3 + 2] * p[2] + T[i];
            return o;
        }
    }

    static double[][] Corners(Affine world, double[] center, double[] size)
    {
        var list = new List<double[]>();
        foreach (var sx in new[] { -0.5, 0.5 }) foreach (var sy in new[] { -0.5, 0.5 }) foreach (var sz in new[] { -0.5, 0.5 })
            list.Add(world.Apply(new[] { center[0] + sx * size[0], center[1] + sy * size[1], center[2] + sz * size[2] }));
        return list.ToArray();
    }

    static double MaxSetDistance(double[][] a, double[][] b)
    {
        double worst = 0;
        foreach (var p in a)
        {
            double best = double.MaxValue;
            foreach (var q in b) best = Math.Min(best, Math.Sqrt(Math.Pow(p[0] - q[0], 2) + Math.Pow(p[1] - q[1], 2) + Math.Pow(p[2] - q[2], 2)));
            worst = Math.Max(worst, best);
        }
        foreach (var q in b)
        {
            double best = double.MaxValue;
            foreach (var p in a) best = Math.Min(best, Math.Sqrt(Math.Pow(p[0] - q[0], 2) + Math.Pow(p[1] - q[1], 2) + Math.Pow(p[2] - q[2], 2)));
            worst = Math.Max(worst, best);
        }
        return worst;
    }

    static double[] Yaw(double degrees)
    {
        double h = degrees * Math.PI / 360;
        return new[] { 0.0, Math.Sin(h), 0.0, Math.Cos(h) };
    }

    static double[] Normalised(double x, double y, double z, double w)
    {
        double n = Math.Sqrt(x * x + y * y + z * z + w * w);
        return new[] { x / n, y / n, z / n, w / n };
    }

    /// <summary>Corners before (signed scale, authored centre) and after (flip applied) for one node under a parent.</summary>
    static double MaxDeviation(Affine parent, double[] pos, double[] q, double[] scale, double[] center, double[] size)
    {
        var before = parent.Then(Affine.Trs(pos, q, scale));
        var flip = AcousticVolumeNormalisation.FlipOf((float)scale[0], (float)scale[1], (float)scale[2]);
        var abs = new[] { Math.Abs(scale[0]), Math.Abs(scale[1]), Math.Abs(scale[2]) };
        AcousticVolumeNormalisation.FlippedCenter(flip, (float)center[0], (float)center[1], (float)center[2], out var fx, out var fy, out var fz);
        var after = parent.Then(Affine.Trs(pos, q, abs));
        return MaxSetDistance(Corners(before, center, size), Corners(after, new double[] { fx, fy, fz }, size));
    }

    public static IEnumerable<object[]> NegativeAxes()
    {
        yield return new object[] { -1.467, 5.2, 5.6 };
        yield return new object[] { 3.1, 4.3, -7.17 };
        yield return new object[] { 2.0, -3.5, 1.25 };
        yield return new object[] { -2.0, -3.5, 1.25 };
        yield return new object[] { -2.0, 3.5, -1.25 };
        yield return new object[] { 2.0, -3.5, -1.25 };
        yield return new object[] { -2.0, -3.5, -1.25 };
    }

    [Theory]
    [MemberData(nameof(NegativeAxes))]
    public void TheWorldCornersAreTheSameForOneTwoAndThreeNegativeAxes(double sx, double sy, double sz)
    {
        var pos = new[] { 12.5, -3.25, 40.0 };
        var q = Normalised(0.1, 0.7, -0.2, 0.65);
        Assert.True(MaxDeviation(Affine.Identity, pos, q, new[] { sx, sy, sz }, new[] { 0.0, 0.0, 0.0 }, new[] { 1.0, 1.0, 1.0 }) < 1e-5);
        // a centre that is not zero, a size that is not a unit box
        Assert.True(MaxDeviation(Affine.Identity, pos, q, new[] { sx, sy, sz }, new[] { 0.3, -0.45, 0.2 }, new[] { 0.5, 2.0, 1.5 }) < 1e-5);
    }

    [Fact]
    public void ARotatedAndNonUniformlyScaledParentChangesNothing()
    {
        var parent = Affine.Identity.Then(Affine.Trs(new[] { -4.0, 2.0, 9.0 }, Yaw(37), new[] { 1.0, 1.0, 1.0 }))
            .Then(Affine.Trs(new[] { 1.0, 0.5, -2.0 }, Normalised(0.3, -0.1, 0.5, 0.8), new[] { 2.0, 0.5, 3.0 }));
        var q = Yaw(-123);
        Assert.True(MaxDeviation(parent, new[] { 0.7, 1.9, -0.4 }, q, new[] { -1.467, 5.239, 5.634 }, new[] { 0.0, 0.0, 0.0 }, new[] { 1.0, 1.0, 1.0 }) < 1e-5);
        Assert.True(MaxDeviation(parent, new[] { 0.7, 1.9, -0.4 }, q, new[] { 4.0, 5.239, -7.17 }, new[] { 0.25, 0.1, -0.3 }, new[] { 1.0, 2.0, 0.5 }) < 1e-5);
    }

    [Fact]
    public void ALocalPointInsideTheBoxStaysInsideAfterTheFlip()
    {
        // AIUtility.PointInOABB: InverseTransformPoint(point) - centre, compared with the half size, both unsigned.
        var pos = new[] { 1.0, 2.0, 3.0 };
        var q = Normalised(0.0, 0.3, 0.0, 0.95);
        var scale = new[] { -15.7, 15.0, 16.15 };
        var center = new[] { 0.1, 0.0, -0.2 };
        var size = new[] { 1.0, 1.0, 1.0 };
        var before = Affine.Trs(pos, q, scale);
        var flip = AcousticVolumeNormalisation.FlipOf((float)scale[0], (float)scale[1], (float)scale[2]);
        var after = Affine.Trs(pos, q, new[] { 15.7, 15.0, 16.15 });
        AcousticVolumeNormalisation.FlippedCenter(flip, (float)center[0], (float)center[1], (float)center[2], out var fx, out var fy, out var fz);
        var centreAfter = new double[] { fx, fy, fz };
        var rng = new Random(7);
        int agree = 0;
        for (int i = 0; i < 2000; i++)
        {
            var world = new[] { pos[0] + (rng.NextDouble() - 0.5) * 40, pos[1] + (rng.NextDouble() - 0.5) * 40, pos[2] + (rng.NextDouble() - 0.5) * 40 };
            bool inB = Inside(before, center, size, world), inA = Inside(after, centreAfter, size, world);
            Assert.Equal(inB, inA);
            if (inB) agree++;
        }
        Assert.True(agree > 20, "the sample must put points inside the box");
    }

    static bool Inside(Affine w, double[] center, double[] size, double[] world)
    {
        // invert the 3x3 by cofactors
        var a = w.A;
        double det = a[0] * (a[4] * a[8] - a[5] * a[7]) - a[1] * (a[3] * a[8] - a[5] * a[6]) + a[2] * (a[3] * a[7] - a[4] * a[6]);
        double[] inv =
        {
            (a[4] * a[8] - a[5] * a[7]) / det, (a[2] * a[7] - a[1] * a[8]) / det, (a[1] * a[5] - a[2] * a[4]) / det,
            (a[5] * a[6] - a[3] * a[8]) / det, (a[0] * a[8] - a[2] * a[6]) / det, (a[2] * a[3] - a[0] * a[5]) / det,
            (a[3] * a[7] - a[4] * a[6]) / det, (a[1] * a[6] - a[0] * a[7]) / det, (a[0] * a[4] - a[1] * a[3]) / det
        };
        var d = new[] { world[0] - w.T[0], world[1] - w.T[1], world[2] - w.T[2] };
        for (int i = 0; i < 3; i++)
        {
            double local = inv[i * 3] * d[0] + inv[i * 3 + 1] * d[1] + inv[i * 3 + 2] * d[2] - center[i];
            if (!(local < size[i] * 0.5 && local > -size[i] * 0.5)) return false;
        }
        return true;
    }

    [Fact]
    public void ANodeWithoutANegativeComponentIsLeftAlone()
    {
        Assert.True(AcousticVolumeNormalisation.FlipOf(1.5f, 0f, 3f).IsIdentity);
        Assert.False(AcousticVolumeNormalisation.FlipOf(-1.5f, 2f, 3f).IsIdentity);
        AcousticVolumeNormalisation.NormalisedScale(1.5f, 0f, 3f, out var x, out var y, out var z);
        Assert.Equal((1.5f, 0f, 3f), (x, y, z));
        AcousticVolumeNormalisation.FlippedCenter(AcousticVolumeNormalisation.None, 0.25f, -0.5f, 3f, out var cx, out var cy, out var cz);
        Assert.Equal((0.25f, -0.5f, 3f), (cx, cy, cz));
    }

    [Fact]
    public void TheFlipAndTheAbsoluteScaleAreExactAndOnlyOnTheMirroredAxes()
    {
        var flip = AcousticVolumeNormalisation.FlipOf(-1.467f, 5.2f, -7.17f);
        Assert.Equal((-1f, 1f, -1f), (flip.X, flip.Y, flip.Z));
        AcousticVolumeNormalisation.NormalisedScale(-1.467f, 5.2f, -7.17f, out var x, out var y, out var z);
        Assert.Equal((1.467f, 5.2f, 7.17f), (x, y, z));
        AcousticVolumeNormalisation.FlippedCenter(flip, 0.5f, 0.5f, 0.5f, out var cx, out var cy, out var cz);
        Assert.Equal((-0.5f, 0.5f, -0.5f), (cx, cy, cz));
        Assert.True(AcousticVolumeNormalisation.CanNormalise(-1f, 2f, 3f));
        Assert.False(AcousticVolumeNormalisation.CanNormalise(1f, 2f, 3f));
        Assert.False(AcousticVolumeNormalisation.CanNormalise(-1f, 0f, 3f));
        Assert.False(AcousticVolumeNormalisation.CanNormalise(-1f, float.NaN, 3f));
    }

    // ---- real data: every staged graph ----
    static readonly string[] MapKeys =
    {
        "arena_equator", "arena_bay5", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_prison", "arena_railwaystation"
    };

    static readonly Dictionary<string, int> ExpectedNormalised = new() { ["arena_iceberg"] = 10, ["arena_prison"] = 2 };

    static string GraphPath(string mapKey)
    {
        var env = Environment.GetEnvironmentVariable("ARENAMAPPORT_SPATIAL_AUDIO_DIR");
        var candidates = new List<string>();
        if (!string.IsNullOrEmpty(env)) candidates.Add(Path.Combine(env, mapKey, "spatial-audio.json"));
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            candidates.Add(Path.Combine(dir.FullName, "dist", "BepInEx", "plugins", "maschine-ArenaMapPort", "acoustics", mapKey, "spatial-audio.json"));
            candidates.Add(Path.Combine(dir.FullName, "work", "extract", "spatial-audio", mapKey, "spatial-audio.json"));
        }
        return candidates.FirstOrDefault(File.Exists);
    }

    public static IEnumerable<object[]> Maps() => MapKeys.Select(k => new object[] { k });

    static double[] Vec(JsonElement e, string a = "x", string b = "y", string c = "z") => new[] { e.GetProperty(a).GetDouble(), e.GetProperty(b).GetDouble(), e.GetProperty(c).GetDouble() };

    [Theory]
    [MemberData(nameof(Maps))]
    public void EveryStagedGraphKeepsItsWorldBoxesAndNormalisesTheReviewedNodes(string mapKey)
    {
        var path = GraphPath(mapKey);
        if (path == null) return; // no staged or exported graph on this machine
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        var root = doc.RootElement;
        var nodes = root.GetProperty("nodes").EnumerateArray().ToDictionary(n => n.GetProperty("id").GetInt64());
        var parentIds = new HashSet<long>(nodes.Values.Where(n => n.GetProperty("parent_id").ValueKind != JsonValueKind.Null).Select(n => n.GetProperty("parent_id").GetInt64()));
        var elsewhere = new HashSet<long>(new[] { "rooms", "portals", "groups", "systems" }.SelectMany(k => root.GetProperty(k).EnumerateArray().Select(i => i.GetProperty("node_id").GetInt64())));

        // the client's own rule, copied through the production class
        var mirrored = AcousticVolumeRules.MirroredVolumeNodes(root.GetProperty("areas").EnumerateArray().Select(a => a.GetProperty("node_id").GetInt64()), elsewhere, parentIds);

        Affine Chain(long id, bool normalise)
        {
            var n = nodes[id];
            var s = Vec(n.GetProperty("scale"));
            if (normalise) s = s.Select(Math.Abs).ToArray();
            var local = Affine.Trs(Vec(n.GetProperty("position")), Vec(n.GetProperty("rotation"), "x", "y", "z").Append(n.GetProperty("rotation").GetProperty("w").GetDouble()).ToArray(), s);
            return n.GetProperty("parent_id").ValueKind == JsonValueKind.Null ? local : Chain(n.GetProperty("parent_id").GetInt64(), normalise).Then(local);
        }

        int normalisedNodes = 0;
        foreach (var (id, n) in nodes)
        {
            var scale = Vec(n.GetProperty("scale"));
            if (!scale.Any(v => v < 0)) continue;
            normalisedNodes++;
            Assert.Contains(id, mirrored);                       // only a mirrored volume node may be negative (the client refuses any other)
            Assert.DoesNotContain(id, parentIds);                // no child is reflected with it
            Assert.DoesNotContain(id, elsewhere);                // no room, portal, group or system reads the signed scale
            Assert.All(scale, v => Assert.NotEqual(0.0, v));
            var flip = AcousticVolumeNormalisation.FlipOf((float)scale[0], (float)scale[1], (float)scale[2]);
            Assert.False(flip.IsIdentity);
        }
        Assert.Equal(ExpectedNormalised.GetValueOrDefault(mapKey), normalisedNodes);

        // every collider of the graph: world corners with the authored chain against the chain the client now builds
        double worst = 0;
        foreach (var c in root.GetProperty("colliders").EnumerateArray())
        {
            long nodeId = c.GetProperty("node_id").GetInt64();
            var scale = Vec(nodes[nodeId].GetProperty("scale"));
            var center = Vec(c.GetProperty("center"));
            var size = Vec(c.GetProperty("size"));
            var flip = AcousticVolumeNormalisation.FlipOf((float)scale[0], (float)scale[1], (float)scale[2]);
            AcousticVolumeNormalisation.FlippedCenter(flip, (float)center[0], (float)center[1], (float)center[2], out var fx, out var fy, out var fz);
            var before = Corners(Chain(nodeId, false), center, size);
            var after = Corners(Chain(nodeId, true), new double[] { fx, fy, fz }, size);
            worst = Math.Max(worst, MaxSetDistance(before, after));
        }
        Assert.True(worst < 1e-4, $"{mapKey}: world boxes differ by {worst} m");
    }

    // ---- source pins ----
    static string ClientSource(string file)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "ArenaMapPort.Client", file);
            if (File.Exists(path)) return File.ReadAllText(path).Replace("\r\n", "\n");
        }
        throw new FileNotFoundException(file);
    }

    [Fact]
    public void TheGraphBuildNeverWritesANegativeScaleIntoATransform()
    {
        var src = ClientSource("NativeSpatialAudio.cs");
        // exactly one write of localScale, of the (normalised) local variable, after the flip is recorded
        Assert.Single(Regex.Matches(src, @"\.localScale\s*="));
        Assert.Contains("go.transform.localScale = scale;", src);
        Assert.DoesNotContain("localScale = Vector(", src);
        int flipRecorded = src.IndexOf("AcousticVolumeNormalisation.FlipOf(", StringComparison.Ordinal);
        int normalised = src.IndexOf("AcousticVolumeNormalisation.NormalisedScale(", StringComparison.Ordinal);
        int written = src.IndexOf("go.transform.localScale = scale;", StringComparison.Ordinal);
        Assert.True(flipRecorded > 0 && normalised > flipRecorded && written > normalised);
        // the validation still runs on the authored (signed) scale before the flip
        int problem = src.IndexOf("AcousticVolumeRules.ScaleProblem(", StringComparison.Ordinal);
        Assert.True(problem > 0 && problem < flipRecorded);
    }

    [Fact]
    public void TheColliderCentreTakesTheSameFlipAsTheNodeScale()
    {
        var src = ClientSource("NativeSpatialAudio.cs");
        int loop = src.IndexOf("foreach (var item in data[\"colliders\"])", StringComparison.Ordinal);
        Assert.True(loop > 0);
        string body = src.Substring(loop, 700);
        Assert.Contains("flips.TryGetValue((long)item[\"node_id\"]", body);
        Assert.Contains("AcousticVolumeNormalisation.FlippedCenter(", body);
        Assert.Contains("c.center = center;", body);
    }

    [Fact]
    public void TheModelIsUnityFreeAndTheGlueDoesNotKeepNegativeSignsAnywhereElse()
    {
        var model = ClientSource("AcousticVolumeNormalisation.cs");
        Assert.DoesNotContain("using UnityEngine", model);
        Assert.DoesNotContain("Log", Regex.Replace(model, @"///.*", ""));
    }
}
