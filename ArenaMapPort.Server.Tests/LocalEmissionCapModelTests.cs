using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>The Unity-free core of the local emission caps: node pick, slot decision (the chandelier's numbers), key names, log texts.</summary>
public class LocalEmissionCapModelTests
{
    private static readonly float[] RowA = { 84.68f, 7.52f, -93.70f };
    private static readonly float[] RowB = { 84.68f, 7.50f, -86.03f };
    // the package's world positions of the two chandeliers (the descriptor rows are these rounded to 0.01)
    private static readonly float[] NodeA = { 84.678f, 7.519f, -93.699f };
    private static readonly float[] NodeB = { 84.678f, 7.504f, -86.03f };

    private static EmissionValues Power(float power) => new EmissionValues(0f, 0f, 0f, 0f, power);

    // ---- node pick ----

    [Fact]
    public void ThePickTakesTheNearOneOfTwoNodesSevenPointSixSevenMetresApart()
    {
        var candidates = new List<float[]> { NodeB, NodeA };
        Assert.Equal(LocalNodePick.Found, LocalEmissionCapModel.PickNode(candidates, RowA, out int a));
        Assert.Equal(1, a);
        Assert.Equal(LocalNodePick.Found, LocalEmissionCapModel.PickNode(candidates, RowB, out int b));
        Assert.Equal(0, b);
    }

    [Fact]
    public void TheRealRowsOfIcebergPickDifferentNodes()
    {
        var rows = ArenaMapRegistry.Iceberg.LocalEmissionCaps.Single().Objects;
        var candidates = new List<float[]> { NodeA, NodeB };
        LocalEmissionCapModel.PickNode(candidates, rows[0].At, out int first);
        LocalEmissionCapModel.PickNode(candidates, rows[1].At, out int second);
        Assert.NotEqual(first, second);
        Assert.True(rows[0].AppliesTo(NodeA[0], NodeA[1], NodeA[2]));
        Assert.True(rows[1].AppliesTo(NodeB[0], NodeB[1], NodeB[2]));
        Assert.False(rows[0].AppliesTo(NodeB[0], NodeB[1], NodeB[2]));
    }

    [Fact]
    public void NoCandidateWithinTheToleranceIsNone()
    {
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(new List<float[]> { new[] { 84.68f, 7.60f, -93.70f } }, RowA, out int index));
        Assert.Equal(-1, index);
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(new List<float[]>(), RowA, out _));
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(null, RowA, out _));
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(new List<float[]> { NodeA }, null, out _));
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(new List<float[]> { NodeA }, new[] { 1f, 2f }, out _));
    }

    [Fact]
    public void TwoCandidatesWithinTheToleranceAreAmbiguous()
    {
        var twins = new List<float[]> { new[] { 84.68f, 7.52f, -93.70f }, new[] { 84.70f, 7.52f, -93.70f } };
        Assert.Equal(LocalNodePick.Ambiguous, LocalEmissionCapModel.PickNode(twins, RowA, out int index));
        Assert.Equal(-1, index);
    }

    [Fact]
    public void TheToleranceIsFiveCentimetres()
    {
        Assert.Equal(0.05f, ArenaLocalEmissionObject.AtTolerance);
        Assert.Equal(LocalNodePick.Found, LocalEmissionCapModel.PickNode(new List<float[]> { new[] { 84.68f, 7.52f, -93.74f } }, RowA, out _));
        Assert.Equal(LocalNodePick.None, LocalEmissionCapModel.PickNode(new List<float[]> { new[] { 84.68f, 7.52f, -93.76f } }, RowA, out _));
    }

    // ---- slot decisions ----

    [Fact]
    public void TheChandelierNumbersPowerTenCappedByTheMapToLevelFourPointSixThenTwoPointSix()
    {
        // Sanatorium_Emissive_Orange: power 10 x visibility 1 x colour peak 0.679 = level 6.79
        float peak = 0.679f;
        Assert.Equal(6.79f, EmissionCapModel.PowerLevel(10f, 1f, peak), 3);
        // the map's cap 4.6 writes power 10 x 4.6 / 6.79 = 6.77 into the shared material
        float mapScale = EmissionCapModel.DesiredScale(EmissionCapModel.PowerLevel(10f, 1f, peak), 4.6f);
        float mapPower = 10f * mapScale;
        Assert.Equal(6.77f, mapPower, 2);
        // the group cap 2.6 reads that value and writes _EmissionPower 3.83
        var decision = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Emissive Specular SMap", EmissionFamily.Power, Power(mapPower), 1f, peak, 2.6f);
        Assert.True(decision.Lowered);
        Assert.Equal(EmissionFamily.Power, decision.Family);
        Assert.Equal(4.6f, decision.Level, 2);
        Assert.Equal(3.83f, decision.Values.Power, 2);
        Assert.InRange(Math.Abs(decision.Values.Power - 3.83f), 0f, 0.01f);
        // the level after the block is exactly the cap
        Assert.Equal(2.6f, EmissionCapModel.PowerLevel(decision.Values.Power, 1f, peak), 3);
    }

    [Fact]
    public void TheMapsLevelIsTheStartingPointNotTheOriginal()
    {
        // map cap off: the original 6.79 is the level; the block carries 10 x 2.6 / 6.79
        var decision = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Emissive Specular SMap", EmissionFamily.Power, Power(10f), 1f, 0.679f, 2.6f);
        Assert.True(decision.Lowered);
        Assert.Equal(10f * 2.6f / 6.79f, decision.Values.Power, 3);
    }

    [Fact]
    public void ColorFamilyScalesRgbAndKeepsAlpha()
    {
        var current = new EmissionValues(4f, 2f, 1f, 0.5f, 0f);
        var decision = LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, current, 1f, 1f, 2f);
        Assert.True(decision.Lowered);
        Assert.Equal(4f, decision.Level);
        Assert.Equal(0.5f, decision.Scale);
        Assert.Equal(2f, decision.Values.R);
        Assert.Equal(1f, decision.Values.G);
        Assert.Equal(0.5f, decision.Values.B);
        Assert.Equal(0.5f, decision.Values.A);
    }

    [Fact]
    public void ALevelAtOrBelowTheCapGetsNoOverride()
    {
        var below = LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(2f, 1f, 1f, 1f, 0f), 1f, 1f, 2.6f);
        Assert.Equal(LocalSlotOutcome.AtOrBelowCap, below.Outcome);
        var equal = LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(2.6f, 1f, 1f, 1f, 0f), 1f, 1f, 2.6f);
        Assert.Equal(LocalSlotOutcome.AtOrBelowCap, equal.Outcome);
        // a value the cap itself wrote and float noise read back is on the cap
        var noise = LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(2.6f * (1f + 5e-6f), 0f, 0f, 1f, 0f), 1f, 1f, 2.6f);
        Assert.Equal(LocalSlotOutcome.AtOrBelowCap, noise.Outcome);
        var above = LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(2.6f * 1.001f, 0f, 0f, 1f, 0f), 1f, 1f, 2.6f);
        Assert.True(above.Lowered);
    }

    [Theory]
    [InlineData(0f)]
    [InlineData(-1f)]
    [InlineData(float.NaN)]
    [InlineData(float.PositiveInfinity)]
    [InlineData(101f)]
    public void AnUnusableGroupCapMeansTheObjectsFollowTheMap(float cap)
    {
        var decision = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Emissive Specular SMap", EmissionFamily.Power, Power(10f), 1f, 0.679f, cap);
        Assert.Equal(LocalSlotOutcome.Off, decision.Outcome);
        Assert.False(decision.Lowered);
    }

    [Fact]
    public void AnimatedAndNonEmissiveSlotsAreNeverTouched()
    {
        var animated = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Animated Emissive Specular SMap", EmissionFamily.Power, Power(10f), 1f, 1f, 2.6f);
        Assert.Equal(LocalSlotOutcome.Animated, animated.Outcome);
        var none = LocalEmissionCapModel.Decide("Standard", EmissionFamily.None, Power(10f), 1f, 1f, 2.6f);
        Assert.Equal(LocalSlotOutcome.NotEmissive, none.Outcome);
    }

    [Fact]
    public void ADarkOrBrokenSlotHasNoLevel()
    {
        Assert.Equal(LocalSlotOutcome.NoLevel, LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(0f, 0f, 0f, 1f, 0f), 1f, 1f, 2.6f).Outcome);
        Assert.Equal(LocalSlotOutcome.NoLevel, LocalEmissionCapModel.Decide("Standard", EmissionFamily.Color, new EmissionValues(float.NaN, 0f, 0f, 1f, 0f), 1f, 1f, 2.6f).Outcome);
        Assert.Equal(LocalSlotOutcome.NoLevel, LocalEmissionCapModel.Decide("p0/Emissive", EmissionFamily.Power, Power(0f), 1f, 1f, 2.6f).Outcome);
        Assert.Equal(LocalSlotOutcome.NoLevel, LocalEmissionCapModel.Decide("p0/Emissive", EmissionFamily.Power, Power(5f), 0f, 1f, 2.6f).Outcome);
    }

    [Fact]
    public void RepeatingTheDecisionOnTheLoweredLevelChangesNothing()
    {
        var first = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Emissive Specular SMap", EmissionFamily.Power, Power(6.77f), 1f, 0.679f, 2.6f);
        // the block is not read back by the decision (it reads the material), so the same input gives the same output: idempotent by construction
        var second = LocalEmissionCapModel.Decide("p0/Reflective/Bumped Emissive Specular SMap", EmissionFamily.Power, Power(6.77f), 1f, 0.679f, 2.6f);
        Assert.Equal(first.Values.Power, second.Values.Power);
    }

    // ---- names, keys, texts ----

    [Theory]
    [InlineData("SpawnChandeliers", true)]
    [InlineData("A", true)]
    [InlineData("Group2", true)]
    [InlineData("", false)]
    [InlineData("2Group", false)]
    [InlineData("Spawn Chandeliers", false)]
    [InlineData("Spawn-Chandeliers", false)]
    [InlineData("Spawn_Chandeliers", false)]
    [InlineData("Lüster", false)]
    public void NamesAreLettersAndDigitsStartingWithALetter(string name, bool valid)
    {
        Assert.Equal(valid, LocalEmissionCapModel.IsValidName(name));
        Assert.False(LocalEmissionCapModel.IsValidName(null));
    }

    [Fact]
    public void TheKeyIsEmissionCapPlusTheName()
    {
        Assert.Equal("EmissionCapSpawnChandeliers", LocalEmissionCapModel.KeyName("SpawnChandeliers"));
        Assert.Equal(string.Empty, LocalEmissionCapModel.KeyName("bad name"));
        Assert.NotEqual("EmissionCap", LocalEmissionCapModel.KeyName("SpawnChandeliers"));
        foreach (var map in ArenaMapRegistry.Catalog)
            foreach (var group in map.LocalEmissionCaps)
                Assert.NotEqual(string.Empty, LocalEmissionCapModel.KeyName(group.Name));
    }

    [Fact]
    public void TheRegisteredGroupsHaveUsableCaps()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
            foreach (var group in map.LocalEmissionCaps)
                Assert.True(LocalEmissionCapModel.IsValidCap(group.Cap), map.Key + "/" + group.Name);
    }

    [Fact]
    public void TheLogLinesHaveTheDocumentedForm()
    {
        Assert.Equal(
            "[EmissionCap] map=arena_iceberg local cap 'SpawnChandeliers' 2.60: objects=2/2 renderers=8 slots=8 lowered=8 (level 4.60 -> 2.60) foreign=0 (owned scenes loaded)",
            LocalEmissionCapModel.AppliedLine("arena_iceberg", "SpawnChandeliers", 2.6f, 2, 2, 8, 8, 8, 4.6f, 0, "owned scenes loaded"));
        Assert.Equal(
            "[EmissionCap] map=arena_iceberg local cap 'SpawnChandeliers' 0.00: objects=2/2 renderers=8 slots=8 lowered=0 foreign=0 (setting changed)",
            LocalEmissionCapModel.AppliedLine("arena_iceberg", "SpawnChandeliers", 0f, 2, 2, 8, 8, 0, 0f, 0, "setting changed"));
        Assert.Equal("[EmissionCap] map=arena_iceberg local caps released: cleared 8 block(s), 0 renderer(s) already gone, 0 failed",
            LocalEmissionCapModel.ReleasedLine("arena_iceberg", 8, 0, 0));
        Assert.Contains("renderer(s) already carry a property block", LocalEmissionCapModel.ForeignWarning("arena_iceberg", "SpawnChandeliers", 2));
        var row = LocalEmissionCapModel.RowText(1, "Arena_Sanatorium", "A/B", RowB, LocalEmissionCapModel.Cause(LocalNodePick.None, 0));
        Assert.Equal("row 1 'Arena_Sanatorium:A/B' at (84.68, 7.50, -86.03) found no object at the path", row);
        Assert.Contains("ambiguous", LocalEmissionCapModel.Cause(LocalNodePick.Ambiguous, 2));
        Assert.Contains("(2 at the path)", LocalEmissionCapModel.Cause(LocalNodePick.None, 2));
        Assert.StartsWith("[EmissionCap] map=arena_iceberg local cap 'SpawnChandeliers': row 1", LocalEmissionCapModel.UnresolvedWarning("arena_iceberg", "SpawnChandeliers", row));
    }
}
