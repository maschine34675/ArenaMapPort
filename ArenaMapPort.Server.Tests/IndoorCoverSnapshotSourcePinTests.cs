#nullable disable
using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins of the indoor-floor cover sampling (IndoorFloorSmoothnessRepairs.Classify, docs/progress/indoor-cover-snapshot.md, 2026-12-12).
/// Until then only Bay5 (IndoorSurfaceRepair) sampled one CPU copy of the depth photo; every other map read each of its 25 samples per floor-like
/// renderer with its own 1x1 ReadPixels, one GPU stall each (0.6 to 1.3 s in one frame on Fort, 2.7 s on Air Pit). The pins keep the snapshot on
/// every map, keep the per-texel read as the fallback only, and keep both reads on the same texel and height functions, so the covered counts
/// cannot drift apart. ReadPixels itself needs Unity: the equality of the two reads is host-checked (the record).
/// </summary>
public sealed class IndoorCoverSnapshotSourcePinTests
{
    static string ClientDir()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "ArenaMapPort.Client");
            if (File.Exists(Path.Combine(path, "Plugin.cs"))) return path;
        }
        throw new DirectoryNotFoundException("ArenaMapPort.Client");
    }

    static string Source(string file) => File.ReadAllText(Path.Combine(ClientDir(), file)).Replace("\r\n", "\n");

    /// <summary>The text of one member: from its signature to the next member at the given indent.</summary>
    static string Member(string source, string signature, int indent = 8)
    {
        int start = source.IndexOf(signature, StringComparison.Ordinal);
        Assert.True(start >= 0, signature);
        string rest = source.Substring(start + signature.Length);
        var next = Regex.Match(rest, @"\n" + new string(' ', indent) + @"(static|internal|sealed|const|public|///|//)");
        Assert.True(next.Success, signature);
        return source.Substring(start, signature.Length + next.Index);
    }

    static string Classify() => Member(Source("IndoorFloorSmoothnessRepairs.cs"), "static void Classify(ArenaMapDescriptor map)");

    static int Count(string text, string part) => Regex.Matches(text, Regex.Escape(part)).Count;

    [Fact]
    public void ClassifyTakesTheSnapshotOnEveryMapBeforeTheSceneWalk()
    {
        string body = Classify();
        // Once for the surface repair (Bay5), once for every other map: never only inside `if (surfaceRepair)`.
        Assert.Equal(2, Count(body, "RainCoverRepairs.CaptureDepthSnapshot(map)"));
        int walk = body.IndexOf("GetRootGameObjects()", StringComparison.Ordinal);
        Assert.True(walk > 0, "scene walk");
        Assert.True(body.LastIndexOf("RainCoverRepairs.CaptureDepthSnapshot(map)", StringComparison.Ordinal) < walk);
        // The surface repair still waits for a photo (retry), the whole-renderer path falls back instead of returning.
        Assert.Matches(@"if \(surfaceRepair\)\s*\{\s*roof = RainCoverRepairs\.CaptureDepthSnapshot\(map\);\s*if \(roof == null\) return;", body);
        Assert.Matches(@"else\s*\{\s*try \{ roof = RainCoverRepairs\.CaptureDepthSnapshot\(map\); \}\s*catch \(Exception e\)\s*\{\s*roof = null;", body);
    }

    [Fact]
    public void TheWholeRendererPathSamplesThroughTheSnapshot()
    {
        string body = Classify();
        Assert.Contains("CountCoveredSamples(map, scratch, bounds, roof)", body);
        Assert.DoesNotContain("TrySampleDepthAtWorldPoint(", body);

        string count = Member(Source("IndoorFloorSmoothnessRepairs.cs"), "static int CountCoveredSamples(");
        Assert.Matches(@"roof != null \? roof\.TrySample\(wx, wz, out nothing, out height\)\s*: RainCoverRepairs\.TrySampleDepthAtWorldPoint\(", count);
    }

    [Fact]
    public void ThePerTexelReadIsReachedOnlyThroughTheFallback()
    {
        int calls = 0;
        foreach (string file in Directory.GetFiles(ClientDir(), "*.cs"))
        {
            string text = File.ReadAllText(file);
            int here = Count(text, "TrySampleDepthAtWorldPoint(");
            if (Path.GetFileName(file) == "RainCoverRepairs.cs") here -= 1; // its definition
            if (here > 0) Assert.Equal("IndoorFloorSmoothnessRepairs.cs", Path.GetFileName(file));
            calls += here;
        }
        Assert.Equal(1, calls);
    }

    [Fact]
    public void BothReadsUseTheSameTexelAndHeightFunctions()
    {
        string rain = Source("RainCoverRepairs.cs");
        string snapshot = Member(rain, "internal bool TrySample(float x, float z, out bool nothing, out float height)", indent: 12);
        string texel = Member(rain, "internal static bool TrySampleDepthAtWorldPoint(");
        foreach (string body in new[] { snapshot, texel })
        {
            Assert.Contains("WorldXZToTexel(", body);
            Assert.Contains("IsNothingPhotographed(raw, ", body);
            Assert.Contains("ReconstructHeightReversedAware(raw, ", body);
        }
        // The snapshot's texel grid is the photo's own: same dimension, read whole from (0, 0).
        string capture = Member(rain, "internal static DepthSnapshot CaptureDepthSnapshot(");
        Assert.Contains("photo._depthRT.width != dim || photo._depthRT.height != dim", capture);
        Assert.Contains("pixels.ReadPixels(new Rect(0, 0, dim, dim), 0, 0, false)", capture);
    }

    [Fact]
    public void TheLogLinesKeepTheirShape()
    {
        string body = Classify();
        // ArenaMode's assembly analysis parses this line by its elapsedMs field: it stays the last one.
        Assert.Contains("elapsedMs={elapsed.ElapsedMilliseconds}\");", body);
        Assert.Contains("cover={(roof != null ? \"snapshot\" : \"texel\")} snapshotMs={snapshotMs}", body);
    }
}
