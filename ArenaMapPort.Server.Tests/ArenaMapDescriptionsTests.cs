using System.Text.Json;
using ArenaMapPort.Server;
using ArenaMapPort.Shared;
using SPTarkov.Server.Core.Models.Spt.Tables;
using Xunit;

namespace ArenaMapPort.Server.Tests;

public sealed class ArenaMapDescriptionsTests : IDisposable
{
    private readonly string _folder = Path.Combine(Path.GetTempPath(), "ArenaMapDescriptions_" + Guid.NewGuid().ToString("N"));
    private string PackPath => Path.Combine(_folder, "map-descriptions.json");

    public ArenaMapDescriptionsTests() => Directory.CreateDirectory(_folder);
    public void Dispose() => Directory.Delete(_folder, true);

    private Dictionary<string, Dictionary<string, string>> Fixture() => new()
    {
        ["en"] = new() { ["arena_equator"] = "English mall fixture", ["arena_bay5"] = "English harbor fixture", ["arena_airpit"] = "English terminal fixture", ["arena_bowl"] = "English stadium fixture", ["arena_autoservice"] = "English workshop fixture", ["arena_yard"] = "English courtyard fixture", ["arena_prison"] = "English fortress fixture", ["arena_railwaystation"] = "English station fixture" },
        ["ge"] = new() { ["arena_equator"] = "German mall fixture", ["arena_bay5"] = "German harbor fixture", ["arena_airpit"] = "German terminal fixture", ["arena_bowl"] = "German stadium fixture", ["arena_autoservice"] = "German workshop fixture", ["arena_yard"] = "German courtyard fixture", ["arena_prison"] = "German fortress fixture", ["arena_railwaystation"] = "German station fixture" },
        ["ru"] = new() { ["arena_equator"] = "Russian mall fixture", ["arena_bay5"] = "Russian harbor fixture", ["arena_airpit"] = "Russian terminal fixture", ["arena_bowl"] = "Russian stadium fixture", ["arena_autoservice"] = "Russian workshop fixture", ["arena_yard"] = "Russian courtyard fixture", ["arena_prison"] = "Russian fortress fixture", ["arena_railwaystation"] = "Russian station fixture" },
    };

    private static string Kind(ArenaMapDescriptor map) => map.Key switch
    {
        "arena_equator" => " mall fixture",
        "arena_bay5" => " harbor fixture",
        "arena_airpit" => " terminal fixture",
        "arena_bowl" => " stadium fixture", // PLAN-BOWL item 8, 2026-10-18
        "arena_autoservice" => " workshop fixture", // PLAN-AUTOSERVICE item 9, 2026-11-11; released set since item 12
        "arena_prison" => " fortress fixture", // release 1.0.0, 2026-11-28; released set since the 1.0.0 promotion, 2026-11-28
        "arena_railwaystation" => " station fixture", // release 1.0.0, 2026-11-28; released set since the 1.0.0 promotion, 2026-11-28
        "arena_yard" => " courtyard fixture", // PLAN-YARD item 11, 2026-11-20; released set since item 15, 2026-11-21
        _ => throw new InvalidOperationException("no official text for " + map.Key),
    };

    /// <summary>The released maps that have an official text in Arena's locales (the pack must cover exactly these; against a smaller registry it may also carry the pending ones).</summary>
    private static IEnumerable<ArenaMapDescriptor> OfficialTextMaps => ArenaMapRegistry.All.Where(ArenaMapDescriptions.HasOfficialText);

    /// <summary>The released registry (Iceberg, which has no official text, PLAN-ICEBERG item 10, joined it with item 12). Kept as a named
    /// property so the Iceberg cases below read as what they test.</summary>
    private static IReadOnlyList<ArenaMapDescriptor> ReleasedWithIceberg => ArenaMapRegistry.All;

    /// <summary>The registry as it was before Iceberg joined: the same pack must be valid for it too.</summary>
    private static IReadOnlyList<ArenaMapDescriptor> ReleasedWithoutIceberg =>
        ArenaMapRegistry.All.Where(map => map.Key != ArenaMapRegistry.Iceberg.Key).ToArray();

    /// <summary>The registry as it was before Autoservice joined (the four older maps and Iceberg): a pack that already carries Autoservice's entry
    /// is then a pack with an entry for a Catalog map that is not released yet.</summary>
    private static IReadOnlyList<ArenaMapDescriptor> ReleasedWithoutAutoService =>
        ArenaMapRegistry.All.Where(map => map.Key != ArenaMapRegistry.AutoService.Key).ToArray();

    private void WritePack(Dictionary<string, Dictionary<string, string>> descriptions, int version = 1) =>
        File.WriteAllText(PackPath, JsonSerializer.Serialize(new { schema_version = version, descriptions }));

    [Theory]
    [InlineData("en", "English")]
    [InlineData("ge", "German")]
    [InlineData("de", "German")]
    [InlineData("ru", "Russian")]
    [InlineData("fr", "English")]
    public void Localized_or_English_fallback_reaches_both_UI_keys(string language, string expected)
    {
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Empty(warnings);
        foreach (var map in OfficialTextMaps)
        {
            var description = pack.Resolve(language, map);
            Assert.Equal(expected + Kind(map), description);
            var locale = new GlobalLocaleDictionary();
            ArenaMapRegistration.ApplyLocale(locale, map, description);
            ArenaMapBanners.ApplyLocale(locale, map, description);
            Assert.Equal(description, locale[map.IdField + " Description"]);
            Assert.Equal(description, locale[ArenaMapBanners.For(map)!.Id + " Description"]);
        }
    }

    [Fact]
    public void Official_text_maps_are_released_maps_and_the_key_set_of_the_extractors_pack()
    {
        // Every map with an official text is a Catalog map (released; Autoservice was pending between item 9 and its promotion, item 12),
        // every released map's official text is listed, in the order of the pack generator's table, and the C# list is the
        // key set of extract_map_descriptions.DESCRIPTION_KEYS (they change together: a new Arena location id goes into the
        // Python table, the key into ArenaMapDescriptions.OfficialTextMapKeys).
        var catalog = ArenaMapRegistry.Catalog.Select(m => m.Key).ToHashSet();
        Assert.All(ArenaMapDescriptions.OfficialTextMapKeys, key => Assert.Contains(key, catalog));
        var source = File.ReadAllText(ExtractorPath());
        var table = source[source.IndexOf("DESCRIPTION_KEYS = {", StringComparison.Ordinal)..];
        table = table[..table.IndexOf('}')];
        var pythonKeys = System.Text.RegularExpressions.Regex
            .Matches(table, "\"(arena_[a-z0-9]+)\":\\s*\"[0-9a-f]{24} Description\"")
            .Select(match => match.Groups[1].Value).ToArray();
        Assert.Equal(pythonKeys, ArenaMapDescriptions.OfficialTextMapKeys.ToArray());
    }

    private static string ExtractorPath()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, "tools", "extract", "extract_map_descriptions.py");
            if (File.Exists(path)) return path;
        }
        throw new FileNotFoundException("tools/extract/extract_map_descriptions.py");
    }

    [Theory]
    [InlineData("en")]
    [InlineData("ge")]
    [InlineData("de")]
    [InlineData("ru")]
    [InlineData("fr")]
    public void A_released_map_without_an_official_text_answers_with_its_own_description_and_costs_the_others_nothing(string language)
    {
        // PLAN-ICEBERG item 10: Arena's locales have no Iceberg row, so the pack covers the official maps only (five since Autoservice). With
        // Iceberg released the pack still loads (no warning) and the official maps keep their texts; Iceberg answers with
        // the descriptor's own text, one string for every language.
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, ReleasedWithIceberg);
        Assert.Empty(warnings);
        var iceberg = ArenaMapRegistry.Iceberg;
        Assert.False(ArenaMapDescriptions.HasOfficialText(iceberg));
        Assert.Equal(iceberg.LocaleDescription, pack.Resolve(language, iceberg));
        foreach (var map in OfficialTextMaps)
        {
            Assert.EndsWith(Kind(map), pack.Resolve(language, map));
            Assert.NotEqual(map.LocaleDescription, pack.Resolve(language, map));
        }
        var locale = new GlobalLocaleDictionary();
        ArenaMapRegistration.ApplyLocale(locale, iceberg, pack.Resolve(language, iceberg));
        ArenaMapBanners.ApplyLocale(locale, iceberg, pack.Resolve(language, iceberg));
        Assert.Equal(iceberg.LocaleDescription, locale[iceberg.IdField + " Description"]);
        Assert.Equal(iceberg.LocaleDescription, locale[ArenaMapBanners.For(iceberg)!.Id + " Description"]);
    }

    [Theory]
    [InlineData("iceberg-entry")]
    [InlineData("missing-bowl")]
    [InlineData("missing-en")]
    [InlineData("empty-text")]
    public void With_a_map_that_has_no_official_text_released_a_damaged_pack_is_still_discarded_whole(string fault)
    {
        var data = Fixture();
        // A pack must never carry a text for a map that has none, and must never lose one of the four official maps.
        if (fault == "iceberg-entry") data["en"]["arena_iceberg"] = "Not an official text";
        if (fault == "missing-bowl") data["ru"].Remove("arena_bowl");
        if (fault == "missing-en") data.Remove("en");
        if (fault == "empty-text") data["ge"]["arena_equator"] = " ";
        WritePack(data);
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, ReleasedWithIceberg);
        Assert.Single(warnings);
        Assert.Contains("locales/map-descriptions.json", warnings[0]);
        foreach (var map in ReleasedWithIceberg)
            Assert.Equal(map.LocaleDescription, pack.Resolve("ge", map));
    }

    [Fact]
    public void The_released_maps_without_an_official_text_are_exactly_iceberg()
    {
        // The pack rule is "the released maps that HAVE an official text" (ArenaMapDescriptions.OfficialTextMapKeys, a hand-kept list that mirrors the
        // extractor's DESCRIPTION_KEYS): a newly released map that does have an official text in Arena's locales but is not added to the list would
        // silently fall back to its own LocaleDescription instead of being discarded as a stale pack. This pins the complement, so a promotion has to
        // edit it on purpose (review of 2026-10-30): Iceberg is the one released map Arena's locales have no Name or Description row for.
        var without = ArenaMapRegistry.All.Where(map => !ArenaMapDescriptions.HasOfficialText(map)).Select(map => map.Key).ToArray();
        Assert.Equal(new[] { "arena_iceberg" }, without);
        // OfficialTextMapKeys lists the five maps with an official text (Autoservice since item 9, released with item 12): the released maps with a text are All minus Iceberg.
        var releasedKeys = ArenaMapRegistry.All.Select(m => m.Key).ToHashSet();
        var releasedOfficial = ArenaMapDescriptions.OfficialTextMapKeys.Where(releasedKeys.Contains).ToArray();
        Assert.Equal(ArenaMapRegistry.All.Count - 1, releasedOfficial.Length);
        Assert.Equal(ArenaMapRegistry.All.Select(m => m.Key).Order().ToArray(),
            releasedOfficial.Concat(without).Order().ToArray());
    }

    [Fact]
    public void The_pack_the_registry_loads_is_valid_for_the_registry_with_and_without_iceberg()
    {
        WritePack(Fixture());
        Assert.Contains(ArenaMapRegistry.Iceberg, ReleasedWithIceberg);
        Assert.DoesNotContain(ArenaMapRegistry.Iceberg, ReleasedWithoutIceberg);
        foreach (var released in new[] { ReleasedWithoutIceberg, ReleasedWithIceberg })
        {
            var warnings = new List<string>();
            ArenaMapDescriptions.Load(PackPath, warnings.Add, released);
            Assert.Empty(warnings);
        }
    }

    [Fact]
    public void Autoservice_is_an_official_text_map_of_the_released_set()
    {
        // PLAN-AUTOSERVICE item 9: Arena's location id 6441004f... has Name and Description rows, so the map is in OfficialTextMapKeys; it joined
        // ArenaMapRegistry.All with item 12 (2026-11-11), which makes its pack entry mandatory by itself (the loader did not change).
        Assert.True(ArenaMapDescriptions.HasOfficialText(ArenaMapRegistry.AutoService));
        Assert.Contains(ArenaMapRegistry.AutoService, ArenaMapRegistry.All);
        Assert.Contains(ArenaMapRegistry.AutoService, OfficialTextMaps);
    }

    [Theory]
    [InlineData("en")]
    [InlineData("ge")]
    [InlineData("ru")]
    public void The_five_entry_pack_gives_autoservice_its_official_text_and_costs_the_others_nothing(string language)
    {
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Empty(warnings);
        foreach (var map in OfficialTextMaps)
            Assert.EndsWith(Kind(map), pack.Resolve(language, map));
        Assert.EndsWith(" workshop fixture", pack.Resolve(language, ArenaMapRegistry.AutoService));
    }

    [Fact]
    public void A_pack_from_before_the_autoservice_promotion_is_discarded_whole()
    {
        // The promotion (item 12) made the Autoservice entry mandatory: a four-entry pack (the pack the extractor wrote before item 9) is discarded
        // whole, as for every released map, and every map answers with its own description. The extractor's pack already carries the entry.
        var data = Fixture();
        foreach (var language in data.Values) language.Remove("arena_autoservice");
        WritePack(data);
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Single(warnings);
        Assert.Contains("locales/map-descriptions.json", warnings[0]);
        foreach (var map in ArenaMapRegistry.All)
            Assert.Equal(map.LocaleDescription, pack.Resolve("ge", map));
    }

    [Fact]
    public void The_generic_pending_rule_stays_an_entry_for_a_catalog_map_that_is_not_released_is_accepted()
    {
        // The loader's rule is map-agnostic: against a registry that does not release Autoservice (the registry of 0.5.0 plus Iceberg), the five-entry
        // pack loads without a warning and the entry costs the released maps nothing.
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, ReleasedWithoutAutoService);
        Assert.Empty(warnings);
        foreach (var map in ReleasedWithoutAutoService.Where(ArenaMapDescriptions.HasOfficialText))
            Assert.EndsWith(Kind(map), pack.Resolve("en", map));
        Assert.EndsWith(" workshop fixture", pack.Resolve("en", ArenaMapRegistry.AutoService));
    }

    [Fact]
    public void Yard_is_a_released_official_text_map_and_its_entry_is_required()
    {
        // PLAN-YARD item 11: Arena's location id 64b7d7f2... has Name and Description rows, so the map is in OfficialTextMapKeys; item 15 (2026-11-21) put it
        // into the released set, so the pack must cover it like the other official-text maps (a pack without its entry is discarded whole).
        Assert.True(ArenaMapDescriptions.HasOfficialText(ArenaMapRegistry.Yard));
        Assert.Contains(ArenaMapRegistry.Yard, ArenaMapRegistry.Catalog);
        Assert.Contains(ArenaMapRegistry.Yard, ArenaMapRegistry.All);
        Assert.Contains(ArenaMapRegistry.Yard, OfficialTextMaps);

        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Empty(warnings);
        foreach (var map in OfficialTextMaps)
            Assert.EndsWith(Kind(map), pack.Resolve("en", map));
        Assert.EndsWith(" courtyard fixture", pack.Resolve("ge", ArenaMapRegistry.Yard));

        var data = Fixture();
        foreach (var language in data.Values) language.Remove("arena_yard");
        WritePack(data);
        warnings.Clear();
        var without = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Single(warnings);
        Assert.Contains("Description map set differs from the released maps", warnings[0]);
        foreach (var map in ArenaMapRegistry.All)
            Assert.Equal(map.LocaleDescription, without.Resolve("ge", map));
    }

    [Fact]
    public void The_generic_pending_rule_also_holds_for_a_registry_without_Yard()
    {
        // The loader's rule is map-agnostic: against the registry as it was before Yard joined, the six-entry pack loads without a warning and the
        // Yard entry costs the other maps nothing (the seam of the next map).
        WritePack(Fixture());
        var warnings = new List<string>();
        var withoutYard = ArenaMapRegistry.All.Where(map => map.Key != ArenaMapRegistry.Yard.Key).ToArray();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, withoutYard);
        Assert.Empty(warnings);
        foreach (var map in withoutYard.Where(ArenaMapDescriptions.HasOfficialText))
            Assert.EndsWith(Kind(map), pack.Resolve("en", map));
        Assert.EndsWith(" courtyard fixture", pack.Resolve("en", ArenaMapRegistry.Yard));
    }

    [Fact]
    public void Prison_and_RailwayStation_are_released_official_text_maps_and_their_entries_are_required()
    {
        // Release 1.0.0: Arena's location ids 6690e7e7... and 662b728d... have Name and Description rows, so both maps are in OfficialTextMapKeys; the lock-step
        // promotion (umbrella S3, 2026-11-28) put them into the released set, so the eight-entry pack must cover them like the other official-text maps.
        foreach (var map in new[] { ArenaMapRegistry.Prison, ArenaMapRegistry.RailwayStation })
        {
            Assert.True(ArenaMapDescriptions.HasOfficialText(map));
            Assert.Contains(map, ArenaMapRegistry.Catalog);
            Assert.Contains(map, ArenaMapRegistry.All);
            Assert.Contains(map, OfficialTextMaps);
        }
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Empty(warnings);
        foreach (var map in OfficialTextMaps)
            Assert.EndsWith(Kind(map), pack.Resolve("en", map));
        Assert.EndsWith(" fortress fixture", pack.Resolve("ge", ArenaMapRegistry.Prison));
        Assert.EndsWith(" station fixture", pack.Resolve("ge", ArenaMapRegistry.RailwayStation));
    }

    [Fact]
    public void The_generic_pending_rule_also_holds_for_a_registry_without_the_two_maps_of_1_0_0()
    {
        // The loader's rule is map-agnostic: against the registry of 0.7.0 (before Prison and Railway Station joined), the eight-entry pack loads without a warning
        // and the two entries cost the other maps nothing (the seam of the next map).
        WritePack(Fixture());
        var warnings = new List<string>();
        var before = ArenaMapRegistry.All.Where(map => map.Key != ArenaMapRegistry.Prison.Key && map.Key != ArenaMapRegistry.RailwayStation.Key).ToArray();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, before);
        Assert.Empty(warnings);
        foreach (var map in before.Where(ArenaMapDescriptions.HasOfficialText))
            Assert.EndsWith(Kind(map), pack.Resolve("en", map));
        Assert.EndsWith(" fortress fixture", pack.Resolve("en", ArenaMapRegistry.Prison));
    }

    [Fact]
    public void Once_the_two_maps_are_registered_their_entries_are_required()
    {
        // The registry of the promotion (All, with the two maps), through the registry parameter of Load: a pack without either entry is
        // discarded whole, a pack with both loads without a warning.
        WritePack(Fixture());
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add, ArenaMapRegistry.All);
        Assert.Empty(warnings);
        Assert.EndsWith(" fortress fixture", pack.Resolve("en", ArenaMapRegistry.Prison));
        Assert.EndsWith(" station fixture", pack.Resolve("en", ArenaMapRegistry.RailwayStation));

        foreach (var missing in new[] { "arena_prison", "arena_railwaystation" })
        {
            var data = Fixture();
            foreach (var language in data.Values) language.Remove(missing);
            WritePack(data);
            warnings.Clear();
            var without = ArenaMapDescriptions.Load(PackPath, warnings.Add, ArenaMapRegistry.All);
            Assert.Single(warnings);
            Assert.Contains("Description map set differs from the released maps", warnings[0]);
            foreach (var map in ArenaMapRegistry.All)
                Assert.Equal(map.LocaleDescription, without.Resolve("ge", map));
        }
    }

    [Fact]
    public void A_fault_in_a_new_maps_entry_discards_the_eight_entry_pack_whole()
    {
        // The entries of the two maps of 1.0.0 are validated like the others: an empty text discards the pack, so the official texts are never half-applied.
        foreach (var key in new[] { "arena_prison", "arena_railwaystation" })
        {
            var data = Fixture();
            data["ru"][key] = " ";
            WritePack(data);
            var warnings = new List<string>();
            var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
            Assert.Single(warnings);
            foreach (var map in ArenaMapRegistry.All)
                Assert.Equal(map.LocaleDescription, pack.Resolve("ge", map));
        }
    }

    [Fact]
    public void A_yard_only_fault_in_a_six_entry_pack_is_still_discarded_whole()
    {
        // The Yard entry is validated like the others: an empty Yard text discards the pack, so the official texts are never half-applied.
        var data = Fixture();
        data["ru"]["arena_yard"] = " ";
        WritePack(data);
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Single(warnings);
        foreach (var map in ArenaMapRegistry.All)
            Assert.Equal(map.LocaleDescription, pack.Resolve("ge", map));
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("invalid-json")]
    [InlineData("version")]
    [InlineData("missing-en")]
    [InlineData("missing-map")]
    [InlineData("empty-text")]
    [InlineData("unexpected-map")]
    [InlineData("missing-airpit")]
    [InlineData("two-map-pack")]
    [InlineData("three-map-pack")]
    public void Broken_pack_warns_once_and_preserves_location_registration(string fault)
    {
        var data = Fixture();
        if (fault == "missing-en") data.Remove("en");
        if (fault == "missing-map") data["en"].Remove("arena_bay5");
        // A pack from before AirPit joined ArenaMapRegistry.All: the whole pack is discarded (every map falls
        // back to its built-in description), never half-applied. tools/extract/extract_map_descriptions.py
        // must be re-run in the same change that promotes a map.
        if (fault == "missing-airpit") data["ru"].Remove("arena_airpit");
        if (fault == "two-map-pack") foreach (var language in data.Values) language.Remove("arena_airpit");
        // The same for a pack from before Bowl joined (PLAN-BOWL item 8): the whole pack is discarded.
        if (fault == "three-map-pack") foreach (var language in data.Values) language.Remove("arena_bowl");
        if (fault == "empty-text") data["ge"]["arena_equator"] = " ";
        // Factory is a parked map with no official text (Bowl was this fixture until PLAN-BOWL item 8 released it, Prison and Railway Station until the release 1.0.0
        // identity rows and the promotion made them official-text maps).
        if (fault == "unexpected-map") data["en"]["arena_factory"] = "Unreleased fixture";
        if (fault != "missing") WritePack(data, fault == "version" ? 2 : 1);
        if (fault == "invalid-json") File.WriteAllText(PackPath, "{");
        var warnings = new List<string>();
        var pack = ArenaMapDescriptions.Load(PackPath, warnings.Add);
        Assert.Single(warnings);
        Assert.Contains("locales/map-descriptions.json", warnings[0]);
        foreach (var map in ArenaMapRegistry.All)
            Assert.Equal(map.LocaleDescription, pack.Resolve("ge", map));
    }
}
