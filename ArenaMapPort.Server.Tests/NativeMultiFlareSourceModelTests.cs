#nullable disable
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The rule that binds a package flare light to its scene object (NativeMultiFlareSourceModel) and source pins of its use in
/// NativeMultiFlare.cs. Prison's light scene repeats sibling names; the host log of 2026-11-29 showed the first-child binding failing there.
/// </summary>
public sealed class NativeMultiFlareSourceModelTests
{
    static FlarePoint P(float x, float y = 0, float z = 0) => new FlarePoint(x, y, z);
    static FlarePoint[] Pts(params float[] xs) => xs.Select(x => P(x)).ToArray();

    [Fact]
    public void AUniquePathWithinTheToleranceIsBound()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(10f), P(10.01f), null);
        Assert.Equal(FlareSourceOutcome.Bound, c.Outcome);
        Assert.Equal(0, c.Index);
    }

    [Fact]
    public void AUniquePathOutsideTheToleranceIsAStrictMismatch()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(10f), P(10.5f), null);
        Assert.Equal(FlareSourceOutcome.StrictMismatch, c.Outcome);
        Assert.False(c.IsBound);
    }

    [Fact]
    public void ARepeatedPathPicksTheCandidateAtTheLightNotTheFirstChild()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(0f, 5f, 10f, 15f), P(10f), null);
        Assert.Equal(FlareSourceOutcome.Bound, c.Outcome);
        Assert.Equal(2, c.Index);
    }

    [Fact]
    public void ARepeatedPathWithNoCandidateInRangeIsSoftNotAnError()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(0f, 5f, 10f), P(7.5f), null);
        Assert.Equal(FlareSourceOutcome.RepeatedNoMatch, c.Outcome);
        Assert.Equal(-1, c.Index);
    }

    [Fact]
    public void TwoLightsNeverBindTheSameObject()
    {
        var candidates = Pts(0f, 0.005f); // two objects 5 mm apart, two lights on the same spot
        var taken = new HashSet<int>();
        var first = NativeMultiFlareSourceModel.Choose(candidates, P(0f), taken);
        Assert.Equal(0, first.Index);
        taken.Add(first.Index);
        var second = NativeMultiFlareSourceModel.Choose(candidates, P(0f), taken);
        Assert.Equal(FlareSourceOutcome.Bound, second.Outcome);
        Assert.Equal(1, second.Index);
        taken.Add(second.Index);
        var third = NativeMultiFlareSourceModel.Choose(candidates, P(0f), taken);
        Assert.Equal(FlareSourceOutcome.RepeatedNoMatch, third.Outcome);
    }

    [Fact]
    public void ASingleObjectThatAnotherLightTookIsSoftNotStrict()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(3f), P(3f), new HashSet<int> { 0 });
        Assert.Equal(FlareSourceOutcome.RepeatedNoMatch, c.Outcome);
    }

    [Fact]
    public void TheNearestFreeCandidateWinsInsideTheTolerance()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(0.015f, 0.004f, -0.019f), P(0f), null);
        Assert.Equal(1, c.Index);
    }

    [Fact]
    public void ACandidateExactlyAtTheToleranceIsRejectedLikeTheEarlierStrictLessThan()
    {
        var c = NativeMultiFlareSourceModel.Choose(Pts(0.02f), P(0f), null);
        Assert.Equal(FlareSourceOutcome.StrictMismatch, c.Outcome);
        var below = NativeMultiFlareSourceModel.Choose(Pts(0.0199f), P(0f), null);
        Assert.Equal(FlareSourceOutcome.Bound, below.Outcome);
        var repeated = NativeMultiFlareSourceModel.Choose(Pts(0.02f, 1f), P(0f), null);
        Assert.Equal(FlareSourceOutcome.RepeatedNoMatch, repeated.Outcome);
    }

    [Fact]
    public void NanAndInfinityNeverBind()
    {
        Assert.Equal(FlareSourceOutcome.InvalidExpected, NativeMultiFlareSourceModel.Choose(Pts(0f), P(float.NaN), null).Outcome);
        Assert.Equal(FlareSourceOutcome.InvalidExpected, NativeMultiFlareSourceModel.Choose(Pts(0f), P(0f, float.PositiveInfinity), null).Outcome);
        Assert.Equal(FlareSourceOutcome.StrictMismatch, NativeMultiFlareSourceModel.Choose(new[] { P(float.NaN) }, P(0f), null).Outcome);
        var mixed = NativeMultiFlareSourceModel.Choose(new[] { P(float.NaN), P(0f), P(float.NegativeInfinity) }, P(0f), null);
        Assert.Equal(1, mixed.Index);
    }

    [Fact]
    public void NoCandidateIsTheLegalUnboundState()
    {
        Assert.Equal(FlareSourceOutcome.NoCandidate, NativeMultiFlareSourceModel.Choose(Array.Empty<FlarePoint>(), P(0f), null).Outcome);
        Assert.Equal(FlareSourceOutcome.NoCandidate, NativeMultiFlareSourceModel.Choose(null, P(0f), null).Outcome);
    }

    [Fact]
    public void ThreeDimensionalDistanceIsUsed()
    {
        var c = NativeMultiFlareSourceModel.Choose(new[] { P(0f, 0.015f, 0.015f) }, P(0f), null); // 0.0212 m
        Assert.Equal(FlareSourceOutcome.StrictMismatch, c.Outcome);
    }

    [Fact]
    public void TheWarningNamesTheMapAndTheCountsOnce()
    {
        string text = NativeMultiFlareSourceModel.UnboundWarning("arena_prison", 3, 47);
        Assert.Contains("arena_prison", text);
        Assert.Contains("3 of 47", text);
        Assert.DoesNotContain("\n", text);
    }

    // ---- source pins of NativeMultiFlare.cs ----

    static string ClientSource()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "ArenaMapPort.Client", "NativeMultiFlare.cs");
            if (File.Exists(path)) return File.ReadAllText(path).Replace("\r\n", "\n");
        }
        throw new FileNotFoundException("NativeMultiFlare.cs");
    }

    [Fact]
    public void TheRunnerBindsThroughTheModelAndNoLongerThroughTransformFind()
    {
        string s = ClientSource();
        Assert.Contains("NativeMultiFlareSourceModel.Choose(", s);
        Assert.DoesNotContain(".Find(parts[", s);
        Assert.DoesNotContain("static Transform Resolve(", s);
        Assert.Contains("repeatedPath=", s);
        Assert.Contains("LogWarning(NativeMultiFlareSourceModel.UnboundWarning", s);
    }

    [Fact]
    public void TheEnumerationRunsOnlyInsideStartFlaresAndSearchesNoScene()
    {
        string s = ClientSource();
        // Candidates() is called from Bind() only, Bind() from StartFlares() only; neither the Update loop nor LateUpdate reach them.
        Assert.Single(Regex.Matches(s, @"\bCandidates\(scene, path\)"));
        Assert.Single(Regex.Matches(s, @"\bBind\(scene, path,"));
        Assert.DoesNotContain("FindObjectsOfType", s);
        Assert.DoesNotContain("GetComponentsInChildren", s);
        int update = s.IndexOf("void Update()", StringComparison.Ordinal);
        int lateUpdate = s.IndexOf("void LateUpdate()", StringComparison.Ordinal);
        string updateBody = s.Substring(update, lateUpdate - update);
        Assert.DoesNotContain("Candidates(", updateBody);
        Assert.DoesNotContain("Bind(", updateBody);
    }

    [Fact]
    public void AMismatchOnAUniquePathStillStopsTheMapsFlares()
    {
        string s = ClientSource();
        Assert.Contains("\"source position mismatch: \"", s);
        Assert.Contains("Require(false,", s);
    }
}
