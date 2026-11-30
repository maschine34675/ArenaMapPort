using ArenaMapPort.Client;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>The per-map history table of the emission default migration (revision 2, 2026-11-30: Air Pit 2.6 joins Iceberg's 4.8/1.9 -> 4.6/1.8).</summary>
public class EmissionDefaultsModelTests
{
    private const string Iceberg = "arena_iceberg";
    private const string AirPit = "arena_airpit";

    private static bool Moves(string map, int revision, float cap, float floor, out float newCap, out float newFloor) =>
        EmissionDefaultsModel.Moves(map, revision, cap, floor, out newCap, out newFloor);

    [Fact]
    public void TheRevisionIsTheHighestRevisionOfAnyRow() =>
        Assert.Equal(EmissionDefaultsModel.Revision, EmissionDefaultsModel.HighestRowRevision());

    [Fact]
    public void TheRevisionIsTwo() => Assert.Equal(2, EmissionDefaultsModel.Revision);

    [Fact]
    public void IcebergsOldPairMovesOnceFromRevisionZero()
    {
        Assert.True(Moves(Iceberg, 0, 4.8f, 1.9f, out var cap, out var floor));
        Assert.Equal(4.6f, cap);
        Assert.Equal(1.8f, floor);
    }

    [Theory]
    [InlineData(1, 4.6f, 1.8f)]    // already the current pair
    [InlineData(1, 4.8f, 1.9f)]    // at revision 1 the old pair is a chosen one
    [InlineData(2, 4.8f, 1.9f)]
    [InlineData(0, 4.6f, 1.8f)]
    [InlineData(0, 4.8f, 3.0f)]
    [InlineData(0, 4.0f, 1.9f)]
    [InlineData(0, 0f, 0f)]
    public void IcebergKeepsEveryOtherState(int revision, float cap, float floor)
    {
        Assert.False(Moves(Iceberg, revision, cap, floor, out var newCap, out var newFloor));
        Assert.Equal(cap, newCap);
        Assert.Equal(floor, newFloor);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]   // the revision key never existed for Air Pit before; the table is complete anyway
    public void AirPitsOldOffMovesToTwoPointSix(int revision)
    {
        Assert.True(Moves(AirPit, revision, 0f, 0f, out var cap, out var floor));
        Assert.Equal(2.6f, cap);
        Assert.Equal(0f, floor);
    }

    [Theory]
    [InlineData(0, 2.6f, 0f)]    // hand-set to the new default
    [InlineData(0, 3.0f, 0f)]    // tuned
    [InlineData(0, 0f, 1.0f)]    // a floor somebody chose
    [InlineData(1, 2.6f, 0f)]
    [InlineData(2, 0f, 0f)]      // at the current revision a 0 is a chosen "off"
    [InlineData(2, 2.6f, 0f)]
    [InlineData(3, 0f, 0f)]      // a future revision
    [InlineData(-1, 0f, 0f)]
    public void AirPitKeepsEveryOtherState(int revision, float cap, float floor)
    {
        Assert.False(Moves(AirPit, revision, cap, floor, out var newCap, out var newFloor));
        Assert.Equal(cap, newCap);
        Assert.Equal(floor, newFloor);
    }

    [Theory]
    [InlineData("arena_equator")]
    [InlineData("arena_bay5")]
    [InlineData("arena_bowl")]
    [InlineData("arena_yard")]
    [InlineData("arena_unknown")]
    [InlineData("")]
    public void AMapWithoutARowNeverMovesAndHasNoRevisionKey(string map)
    {
        Assert.False(EmissionDefaultsModel.HasHistory(map));
        Assert.False(Moves(map, 0, 0f, 0f, out _, out _));
        Assert.False(Moves(map, 0, 4.8f, 1.9f, out _, out _));
        Assert.False(EmissionDefaultsModel.TryCurrentDefault(map, out _, out _));
    }

    [Fact]
    public void OnlyIcebergAndAirPitHaveAHistoryAmongTheRegisteredMaps()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
            Assert.Equal(map.Key == Iceberg || map.Key == AirPit, EmissionDefaultsModel.HasHistory(map.Key));
    }

    [Fact]
    public void TheCurrentRowOfEveryMapWithAHistoryEqualsTheDescriptor()
    {
        foreach (var map in ArenaMapRegistry.Catalog)
        {
            if (!EmissionDefaultsModel.HasHistory(map.Key)) continue;
            Assert.True(EmissionDefaultsModel.TryCurrentDefault(map.Key, out var cap, out var floor), map.Key);
            Assert.True(cap == map.EmissionCap, $"{map.Key}: table cap {cap} vs descriptor {map.EmissionCap}");
            Assert.True(floor == map.EmissionFloor, $"{map.Key}: table floor {floor} vs descriptor {map.EmissionFloor}");
        }
    }

    [Fact]
    public void EveryRevisionIsListedForEveryMapWithAHistory()
    {
        foreach (var map in new[] { Iceberg, AirPit })
            for (int revision = 0; revision <= EmissionDefaultsModel.Revision; revision++)
                Assert.True(EmissionDefaultsModel.TryDefaultAt(map, revision, out _, out _), $"{map} revision {revision}");
    }

    [Fact]
    public void EveryEarlierDefaultDiffersFromTheDescriptorOrIsTheSameValue()
    {
        // the two maps' first defaults are the values that must still move
        Assert.NotEqual(4.8f, ArenaMapRegistry.Iceberg.EmissionCap);
        Assert.NotEqual(0f, ArenaMapRegistry.AirPit.EmissionCap);
    }
}
