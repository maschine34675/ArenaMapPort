using System.Text.Json;
using ArenaMapPort.Shared;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Release 1.0.0 identity rows (PLAN-RAILWAYSTATION item 10, 2026-11-28): the region-map marker of Railway Station and Prison. Railway Station's
/// measured 867/401 collides with the released Chop Shop pin, so <c>tools/maps/selection/markers.json</c> carries a display block (867/300);
/// Prison's measured 234/731 is clear and has none. Everything here is the fitted model of <see cref="SelectionMapPositionTests"/> (a dot moves
/// 0.79 px per IconX unit and 0.796 px per IconY unit, the toggle ink has padding left 5, right 28, top 8, bottom 7), NOT a host measurement:
/// the real toggle rectangles come from a uibridge_snapshot of EFT's location screen once the map is registered.
/// The geometry tests read markers.json only, so they hold before the descriptor and the sidecar carry the displayed row; the one test that
/// compares the displayed row with the descriptor and the sidecar is green since the integrate agent set both (descriptor IconY and sidecar icon_y 300).
/// </summary>
public sealed class RailwayStationMarkerTests
{
    private static string RepoFile(params string[] parts)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(new[] { dir.FullName }.Concat(parts).ToArray());
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException(string.Join('/', parts));
    }

    private static JsonElement Marker(JsonDocument document, string catalogKey) =>
        document.RootElement.GetProperty("markers").EnumerateArray()
            .Single(m => m.GetProperty("catalog_key").ValueKind == JsonValueKind.String && m.GetProperty("catalog_key").GetString() == catalogKey);

    /// <summary>The ink of a toggle: its dot sits 10 px right of the left edge and 17 px below the top (the Chop Shop convention); the dot of the
    /// anchor (407, 471) is at (594, 424) on GPU-2 at 1920x1080.</summary>
    private static (double left, double top, double right, double bottom) InkOf(int iconX, int iconY, double toggleWidth)
    {
        double dotX = 594 + (iconX - 407) * .790;
        double dotY = 424 - (iconY - 471) * .796;
        return (dotX - 10 + 5, dotY - 17 + 8, dotX - 10 + toggleWidth - 28, dotY + 15 - 7);
    }

    private static double Gap((double left, double top, double right, double bottom) a, (double left, double top, double right, double bottom) b) =>
        Math.Max(Math.Max(b.left - a.right, a.left - b.right), Math.Max(b.top - a.bottom, a.top - b.bottom));

    /// <summary>The ink of the toggles around Railway Station's place: INTERCHANGE and ARENA: EQUATOR from the GPU-2 snapshot rectangles (the numbers of
    /// the Chop Shop test), ARENA: CHOP SHOP and ARENA: AIR PIT from the model (Chop Shop's toggle is 275 px wide as measured, Air Pit's about 247 by the
    /// width fit 55 + 13.7 px per character, about 12 px uncertain).</summary>
    private static (string name, (double left, double top, double right, double bottom) ink)[] Neighbours() => new[]
    {
        ("INTERCHANGE", (left: 788.0, top: 502.0, right: 969.0, bottom: 519.0)),
        ("ARENA: EQUATOR", (left: 890.0, top: 375.0, right: 1102.0, bottom: 396.0)),
        ("ARENA: CHOP SHOP", InkOf(ArenaMapRegistry.AutoService.IconX, ArenaMapRegistry.AutoService.IconY, 275)),
        ("ARENA: AIR PIT", InkOf(ArenaMapRegistry.AirPit.IconX, ArenaMapRegistry.AirPit.IconY, 247)),
    };

    [Fact]
    public void RailwayStationIsDisplayedAwayFromItsMeasurementWithAReasonAndADecision()
    {
        using var document = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "selection", "markers.json")));
        var marker = Marker(document, "arena_railwaystation");
        // The measured record is untouched.
        Assert.Equal((867, 401), (marker.GetProperty("icon_x").GetInt32(), marker.GetProperty("icon_y").GetInt32()));
        var display = marker.GetProperty("display");
        Assert.Equal((867, 300), (display.GetProperty("icon_x").GetInt32(), display.GetProperty("icon_y").GetInt32()));
        Assert.False(string.IsNullOrWhiteSpace(display.GetProperty("reason").GetString()));
        Assert.False(string.IsNullOrWhiteSpace(display.GetProperty("decision").GetString()));
    }

    [Fact]
    public void RailwayStationIsDisplayedClearOfInterchangeChopShopEquatorAndAirPit()
    {
        using var document = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "selection", "markers.json")));
        var display = Marker(document, "arena_railwaystation").GetProperty("display");
        int iconX = display.GetProperty("icon_x").GetInt32(), iconY = display.GetProperty("icon_y").GetInt32();

        // Both candidate names: 'ARENA: SKYBRIDGE' (about 274 px) and 'ARENA: RAILWAY STATION' (about 356 px, the widest label so far).
        foreach (double width in new[] { 274.0, 356.0 })
        {
            var box = InkOf(iconX, iconY, width);
            foreach (var (name, ink) in Neighbours())
                Assert.True(Gap(box, ink) >= 12, $"{name} at toggle width {width}: gap {Gap(box, ink):F1} px");
            // The title and its 'PVE ZONE' subtitle end at about y 84, far above the toggle.
            Assert.True(box.top - 84 >= 12, $"subtitle gap {box.top - 84:F0} px");
        }

        // The model of the displayed place: dot about (957, 560), toggle about [947,543] (to be measured on the host).
        Assert.InRange(594 + (iconX - 407) * .790, 956.0, 958.0);
        Assert.InRange(424 - (iconY - 471) * .796, 559.0, 561.0);
    }

    [Fact]
    public void TheMeasuredAnchorWouldCollideWithChopShopWhichIsWhyItIsDisplayedElsewhere()
    {
        // The defect the display block removes (model): at 867/401 the ink is under the 12 px ink rule against Chop Shop and the pin rule of
        // AirPitMapTests (rows at least 55 units apart or dots at least 360 units apart) fails against it once the map is registered.
        using var document = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "selection", "markers.json")));
        var marker = Marker(document, "arena_railwaystation");
        int measuredX = marker.GetProperty("icon_x").GetInt32(), measuredY = marker.GetProperty("icon_y").GetInt32();
        var chopShopInk = InkOf(ArenaMapRegistry.AutoService.IconX, ArenaMapRegistry.AutoService.IconY, 275);
        foreach (double width in new[] { 274.0, 356.0 })
        {
            double gap = Gap(InkOf(measuredX, measuredY, width), chopShopInk);
            Assert.True(gap < 12, $"the measured anchor would clear Chop Shop's ink by {gap:F1} px");
        }
        Assert.False(Math.Abs(measuredY - ArenaMapRegistry.AutoService.IconY) >= 55 || Math.Abs(measuredX - ArenaMapRegistry.AutoService.IconX) >= 360);

        // The displayed anchor passes the pin rule against every released Arena pin, Chop Shop included.
        var display = marker.GetProperty("display");
        int x = display.GetProperty("icon_x").GetInt32(), y = display.GetProperty("icon_y").GetInt32();
        foreach (var released in ArenaMapRegistry.All.Where(m => m.Key != "arena_railwaystation"))     // Railway Station is in the released set itself since the promotion
            Assert.True(Math.Abs(y - released.IconY) >= 55 || Math.Abs(x - released.IconX) >= 360,
                $"{released.Key}: rows {Math.Abs(y - released.IconY)}, dots {Math.Abs(x - released.IconX)} units apart");
    }

    [Fact]
    public void PrisonKeepsItsMeasuredAnchorAndIsClearOfWoodsIcebergAndStreets()
    {
        // Prison (Arena's pin "Fort") stays at the measured 234/731 with no display block (survey S1 of release 1.0.0): the dot is at about (457, 217)
        // and the toggle is about 233 px wide for 'ARENA: PRISON' and 205 for 'ARENA: FORT' (width fit, about 12 px uncertain).
        using var document = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "selection", "markers.json")));
        var marker = Marker(document, "arena_prison");
        Assert.False(marker.TryGetProperty("display", out _));
        Assert.Equal((234, 731), (marker.GetProperty("icon_x").GetInt32(), marker.GetProperty("icon_y").GetInt32()));

        // WOODS [625,257 139x33], STREETS OF TARKOV [791,289 286x32] and ARENA: ICEBERG [431,298 242x33] from the snapshot of 2026-11-21 (the numbers of
        // Block's reason text), less the padding.
        var labels = new[]
        {
            ("WOODS", (left: 630.0, top: 265.0, right: 736.0, bottom: 283.0)),
            ("STREETS OF TARKOV", (left: 796.0, top: 297.0, right: 1049.0, bottom: 314.0)),
            ("ARENA: ICEBERG", (left: 436.0, top: 306.0, right: 645.0, bottom: 324.0)),
        };
        foreach (double width in new[] { 205.0, 233.0 })
        {
            var box = InkOf(234, 731, width);
            Assert.InRange(box.left - 5, 446.0, 448.0);   // toggle left edge near x 447
            foreach (var (name, ink) in labels)
                Assert.True(Gap(box, ink) >= 12, $"{name} at toggle width {width}: gap {Gap(box, ink):F1} px");
            // ArenaMode's mode panel ends at x 416 (Iceberg's rule asks 12 px of clearance from the toggle's left edge).
            Assert.True(box.left - 5 >= 416 + 12, $"left edge {box.left - 5:F0} px");
            Assert.True(box.top - 84 >= 12, $"subtitle gap {box.top - 84:F0} px");
        }

        // The pin rule against every released Arena pin (Bowl is 52 rows away but 685 units east).
        foreach (var released in ArenaMapRegistry.All.Where(m => m.Key != "arena_prison"))     // Prison is in the released set itself since the promotion
            Assert.True(Math.Abs(731 - released.IconY) >= 55 || Math.Abs(234 - released.IconX) >= 360,
                $"{released.Key}: rows {Math.Abs(731 - released.IconY)}, dots {Math.Abs(234 - released.IconX)} units apart");
    }

    [Fact]
    public void the_descriptor_and_the_sidecar_carry_the_displayed_anchor()
    {
        // The descriptor row has IconY 300 and tools/maps/railwaystation.json has icon_y 300; the db/<key>/base.json check is SelectionMapPositionTests.ScreenshotPositionsMatchCatalogSidecarsAndDatabase.
        using var document = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "selection", "markers.json")));
        var display = Marker(document, "arena_railwaystation").GetProperty("display");
        int x = display.GetProperty("icon_x").GetInt32(), y = display.GetProperty("icon_y").GetInt32();
        Assert.Equal((x, y), (ArenaMapRegistry.RailwayStation.IconX, ArenaMapRegistry.RailwayStation.IconY));
        using var sidecar = JsonDocument.Parse(File.ReadAllText(RepoFile("tools", "maps", "railwaystation.json")));
        Assert.Equal((x, y), (sidecar.RootElement.GetProperty("icon_x").GetInt32(), sidecar.RootElement.GetProperty("icon_y").GetInt32()));
        // Prison keeps the measured row in both.
        Assert.Equal((234, 731), (ArenaMapRegistry.Prison.IconX, ArenaMapRegistry.Prison.IconY));
    }
}
