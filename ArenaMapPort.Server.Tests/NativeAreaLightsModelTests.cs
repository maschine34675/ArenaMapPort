#nullable disable
using ArenaMapPort.Client;
using Newtonsoft.Json.Linq;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The Unity-free rules of NativeAreaLights (NativeAreaLightsModel.cs): the arealights.json validation (the same rules as tools/extract/extract_arealights.py validate_arealights, whose
/// tests use the same synthetic row: tools/tests/test_arealights_extraction.py row() and graph()), the build plan, Arena's distance fade, the hysteresis on the zero crossing, the readiness
/// state machine and the log texts. The fixtures are synthetic numbers; the real-data class reads the ignored work/extract/arealights files and skips without them.
/// </summary>
public sealed class NativeAreaLightsModelTests
{
    const string Key = "arena_yard";

    // ---- synthetic fixtures (the Python test's row() and graph(), number for number) ----

    static JObject Row(int i = 0, Action<JObject> mutate = null)
    {
        var row = JObject.Parse("""
            {"id": "S|P/Light|{I}", "scene": "S", "path": "P/Light", "position": [1.0, 2.0, 3.0], "rotation": [0.0, 0.0, 0.0, 1.0],
             "lossy_scale": [1.0, 1.0, 1.0], "active_in_hierarchy": true, "follow": false, "intensity": 3.8, "area_intensity": 2.0, "size": 0.5,
             "length": 8.0, "depth": 1.0, "clip": [4.5, 0.75, 1.5], "angle": 100.0, "hardness": 0.0, "specular_scale": 1.0,
             "color": [1.0, 0.5, 0.25, 1.0], "ambient": false, "negative": false, "specular": true, "render_source": false, "flag34": 0,
             "fade": {"start": 35.0, "end": 40.0, "cull": 40.0}, "group": "P"}
            """.Replace("{I}", i.ToString()));
        mutate?.Invoke(row);
        return row;
    }

    static JObject Graph(IEnumerable<JObject> rows = null, string mapKey = Key, Action<JObject> mutate = null)
    {
        var list = (rows ?? new[] { Row(0) }).ToList();
        int dead = list.Count(IsDead);
        var g = new JObject
        {
            ["schema_version"] = 1,
            ["map_key"] = mapKey,
            ["generator"] = "extract_arealights 1",
            ["census"] = new JObject
            {
                ["source_area_lights"] = list.Count, ["source_active"] = list.Count, ["package_rows"] = list.Count,
                ["follow_rows"] = list.Count(r => (bool)r["follow"]), ["twins"] = 0, ["missing_in_package"] = 0, ["dead_fade_rows"] = dead,
                ["no_fade_rows"] = list.Count(r => r["fade"] != null && r["fade"].Type == JTokenType.Null), ["render_source_true"] = list.Count(r => (bool)r["render_source"]),
            },
            ["scenes"] = new JArray("S"),
            ["lights"] = new JArray(list),
        };
        mutate?.Invoke(g);
        return g;
    }

    static bool IsDead(JObject r)
    {
        var f = r["fade"] as JObject;
        return f != null && f["end"] != null && f["start"] != null && (double)f["end"] <= (double)f["start"];
    }

    static string Refusal(JObject graph, string key = Key)
    {
        Assert.False(NativeAreaLightsModel.TryParse(graph.ToString(), key, out var file, out string refusal), "expected a refusal");
        Assert.Null(file);
        return refusal;
    }

    static AreaLightFile Good(JObject graph, string key = Key)
    {
        Assert.True(NativeAreaLightsModel.TryParse(graph.ToString(), key, out var file, out string refusal), refusal);
        Assert.Null(refusal);
        return file;
    }

    // ---- parsing ----

    [Fact]
    public void AGoodFileIsAcceptedAndEveryFieldIsRead()
    {
        var file = Good(Graph());
        Assert.Equal(Key, file.MapKey);
        var r = Assert.Single(file.Rows);
        Assert.Equal("S|P/Light|0", r.Id);
        Assert.Equal("S", r.Scene);
        Assert.Equal("P/Light", r.Path);
        Assert.Equal("P", r.Group);
        Assert.Equal((1f, 2f, 3f), (r.PositionX, r.PositionY, r.PositionZ));
        Assert.Equal((0f, 0f, 0f, 1f), (r.RotationX, r.RotationY, r.RotationZ, r.RotationW));
        Assert.True(r.ActiveInHierarchy);
        Assert.False(r.Follow);
        Assert.Equal(3.8f, r.Intensity);
        Assert.Equal(2f, r.AreaIntensity);
        Assert.Equal((0.5f, 8f, 1f), (r.Size, r.Length, r.Depth));
        Assert.Equal((4.5f, 0.75f, 1.5f), (r.ClipX, r.ClipY, r.ClipZ));
        Assert.Equal((100f, 0f, 1f), (r.Angle, r.Hardness, r.SpecularScale));
        Assert.Equal((1f, 0.5f, 0.25f, 1f), (r.ColorR, r.ColorG, r.ColorB, r.ColorA));
        Assert.False(r.Ambient);
        Assert.False(r.Negative);
        Assert.True(r.Specular);
        Assert.False(r.RenderSource);
        Assert.Equal(0, r.Flag34);
        Assert.True(r.HasFade);
        Assert.Equal((35f, 40f, 40f), (r.FadeStart, r.FadeEnd, r.FadeCull));
        Assert.Equal(1, file.Census.SourceAreaLights);
        Assert.Equal(1, file.Census.PackageRows);
    }

    [Fact]
    public void UnknownExtraFieldsAreIgnored()
    {
        var g = Graph(new[] { Row(0, r => r["note"] = "x") });
        g["future"] = 1;
        Good(g);
    }

    [Fact]
    public void ADeadFadeRowIsValidInTheFileAndARowWithoutAFadeToo()
    {
        var dead = Row(0, r => r["fade"] = JObject.Parse("""{"start": 80.0, "end": 12.0, "cull": 12.0}"""));
        var file = Good(Graph(new[] { dead }));
        Assert.True(file.Rows[0].IsDeadFade);
        Assert.Equal(1, file.Census.DeadFadeRows);
        var none = Row(0, r => r["fade"] = JValue.CreateNull());
        var noFade = Good(Graph(new[] { none }));
        Assert.False(noFade.Rows[0].HasFade);
        Assert.False(noFade.Rows[0].IsDeadFade);
    }

    [Fact]
    public void ANegativeRowIsRefusedWithItsRowNumberAndAFileWithoutOneParsesAsBefore()
    {
        var rows = new[] { Row(0), Row(1), Row(2, r => r["negative"] = true) };
        Assert.Equal("row:2:negative", Refusal(Graph(rows)));
        Assert.Equal("row:0:negative", Refusal(Graph(new[] { Row(0, r => r["negative"] = true) })));
        var file = Good(Graph(new[] { Row(0), Row(1) }));
        Assert.Equal(2, file.Rows.Count);
        Assert.DoesNotContain(file.Rows, r => r.Negative);
    }

    [Fact]
    public void SchemaAndIdentity()
    {
        Assert.Equal("schema", Refusal(Graph(mutate: g => g["schema_version"] = 2)));
        Assert.Equal("schema", Refusal(Graph(mutate: g => g.Remove("schema_version"))));
        Assert.Equal("schema", Refusal(Graph(mutate: g => g["schema_version"] = "1")));
        Assert.Equal("map-mismatch", Refusal(Graph(), "arena_equator"));
        Assert.Equal("map-mismatch", Refusal(Graph(mapKey: "arena_bay5"), "arena_yard"));
        Assert.Equal("empty", Refusal(Graph(new JObject[0])));
        Assert.Equal("too-many-rows", Refusal(Graph(Enumerable.Range(0, NativeAreaLightsModel.MaxRows + 1).Select(i => Row(i)))));
        Assert.Equal("duplicate-id", Refusal(Graph(new[] { Row(0), Row(0) })));
        Good(Graph(Enumerable.Range(0, NativeAreaLightsModel.MaxRows).Select(i => Row(i))));
    }

    [Fact]
    public void ATextThatIsNotTheDocumentIsUnreadable()
    {
        foreach (string text in new[] { "", "{", "[]", "null", "not json" })
        {
            Assert.False(NativeAreaLightsModel.TryParse(text, Key, out var file, out string refusal), text);
            Assert.Null(file);
            Assert.Equal("unreadable", refusal);
        }
        Assert.False(NativeAreaLightsModel.TryParse(null, Key, out _, out string none));
        Assert.Equal("unreadable", none);
    }

    [Theory]
    [InlineData("intensity", "NaN")]
    [InlineData("intensity", "-0.1")]
    [InlineData("intensity", "100.5")]
    [InlineData("area_intensity", "100.5")]
    [InlineData("size", "0.0")]
    [InlineData("length", "0.0")]
    [InlineData("depth", "-0.1")]
    [InlineData("angle", "180.0")]
    [InlineData("angle", "-1.0")]
    [InlineData("hardness", "1.0")]
    [InlineData("specular_scale", "8.5")]
    [InlineData("intensity", "\"3.8\"")]
    public void NumbersMustBeFiniteAndInRange(string field, string literal)
    {
        var g = Graph(new[] { Row(0, r => r[field] = JToken.Parse(literal)) });
        string text = g.ToString(); // Newtonsoft prints NaN as the bare token NaN, which its reader accepts
        Assert.False(NativeAreaLightsModel.TryParse(text, Key, out _, out string refusal));
        Assert.Equal("row:0:" + field, refusal);
    }

    [Fact]
    public void VectorsColoursFlagsRotationAndFade()
    {
        Assert.Equal("row:0:position", Refusal(Graph(new[] { Row(0, r => r["position"] = new JArray(double.PositiveInfinity, 0.0, 0.0)) })));
        Assert.Equal("row:0:color", Refusal(Graph(new[] { Row(0, r => r["color"] = JArray.Parse("[4.5, 0, 0, 1]")) })));
        Assert.Equal("row:0:color", Refusal(Graph(new[] { Row(0, r => r["color"] = JArray.Parse("[1, 1, 1]")) })));
        Assert.Equal("row:0:color", Refusal(Graph(new[] { Row(0, r => r["color"] = JArray.Parse("[1, 1, 1, -0.1]")) })));
        Assert.Equal("row:0:flag34", Refusal(Graph(new[] { Row(0, r => r["flag34"] = 2) })));
        Assert.Equal("row:0:flag34", Refusal(Graph(new[] { Row(0, r => r["flag34"] = true) })));
        Assert.Equal("row:0:ambient", Refusal(Graph(new[] { Row(0, r => r["ambient"] = 1) })));
        Assert.Equal("row:0:rotation", Refusal(Graph(new[] { Row(0, r => r["rotation"] = JArray.Parse("[0, 0, 0, 2.0]")) })));
        Assert.Equal("row:0:fade", Refusal(Graph(new[] { Row(0, r => r["fade"] = JObject.Parse("""{"start": 35.0, "end": 40.0, "cull": 45.0}""")) })));
        Assert.Equal("row:0:fade", Refusal(Graph(new[] { Row(0, r => r["fade"] = JObject.Parse("""{"start": -1.0, "end": 40.0, "cull": 40.0}""")) })));
        Assert.Equal("row:0:fade", Refusal(Graph(new[] { Row(0, r => r["fade"] = JObject.Parse("""{"start": 35.0, "end": 40.0}""")) })));
        Assert.Equal("row:0:fade", Refusal(Graph(new[] { Row(0, r => r["fade"] = "x") })));
    }

    [Fact]
    public void ATextFieldMustBeANonEmptyString()
    {
        Assert.Equal("row:0:scene", Refusal(Graph(new[] { Row(0, r => r["scene"] = "") })));
        Assert.Equal("row:0:path", Refusal(Graph(new[] { Row(0, r => r["path"] = 3) })));
        Assert.Equal("row:0:group", Refusal(Graph(new[] { Row(0, r => r["group"] = 3) })));
        Good(Graph(new[] { Row(0, r => r["group"] = "") })); // the group may be empty
    }

    [Fact]
    public void EveryFieldIsRequired()
    {
        foreach (string field in NativeAreaLightsModel.RowFields)
        {
            if (field == "id") continue; // a row without an id is a duplicate-id refusal, tested below
            var g = Graph();
            ((JObject)g["lights"][0]).Remove(field);
            Assert.Equal("row:0:" + field, Refusal(g));
        }
        var noId = Graph();
        ((JObject)noId["lights"][0]).Remove("id");
        Assert.Equal("duplicate-id", Refusal(noId));
    }

    [Fact]
    public void ARowIndexCountsFromZeroAndNamesTheFirstBadRow()
    {
        var rows = new[] { Row(0), Row(1), Row(2, r => r["size"] = 0.0) };
        Assert.Equal("row:2:size", Refusal(Graph(rows)));
    }

    [Fact]
    public void TheCensusMustDescribeTheRows()
    {
        Assert.Equal("census-mismatch", Refusal(Graph(mutate: g => g["census"]["package_rows"] = 2)));
        Assert.Equal("census-mismatch", Refusal(Graph(mutate: g => g["census"]["follow_rows"] = 1)));
        Assert.Equal("census-mismatch", Refusal(Graph(mutate: g => g["census"]["dead_fade_rows"] = 1)));
        Assert.Equal("census-mismatch", Refusal(Graph(mutate: g => g["census"]["no_fade_rows"] = 1)));
        Assert.Equal("census-mismatch", Refusal(Graph(mutate: g => g["census"]["render_source_true"] = 1)));
        Assert.Equal("census", Refusal(Graph(mutate: g => ((JObject)g["census"]).Remove("twins"))));
        Assert.Equal("census", Refusal(Graph(mutate: g => g["census"]["twins"] = "0")));
        Assert.Equal("census", Refusal(Graph(mutate: g => g.Remove("census"))));
        Assert.Equal("scenes", Refusal(Graph(mutate: g => g["scenes"] = new JArray(1))));
        Assert.Equal("scenes", Refusal(Graph(mutate: g => g.Remove("scenes"))));
    }

    // ---- plan ----

    [Fact]
    public void ThePlanExcludesDeadRowsDropsTheRenderSourceAndCountsWhatTheLineReports()
    {
        var rows = new[]
        {
            Row(0),
            Row(1, r => r["fade"] = JObject.Parse("""{"start": 80.0, "end": 12.0, "cull": 12.0}""")),
            Row(2, r => { r["render_source"] = true; r["follow"] = true; }),
            Row(3, r => r["fade"] = JValue.CreateNull()),
            Row(4, r => r["clip"] = JArray.Parse("[178.0, 1.0, 1.0]")),
            Row(5, r => r["fade"] = JObject.Parse("""{"start": 10.0, "end": 10.0, "cull": 10.0}""")),
        };
        var plan = NativeAreaLightsModel.MakePlan(Good(Graph(rows)));
        Assert.Equal(6, plan.Rows);
        Assert.Equal(2, plan.Dead);
        Assert.Equal(4, plan.Built.Count);
        Assert.DoesNotContain(plan.Built, r => r.Id.EndsWith("|1") || r.Id.EndsWith("|5"));
        Assert.Equal(1, plan.RenderSourceDropped);
        Assert.Equal(1, plan.Follow);
        Assert.Equal(1, plan.NoFade);
        Assert.Equal(1, plan.BigBoxes);
    }

    [Fact]
    public void ADeadRowThatIsAlsoFollowIsNotCountedAsBuiltFollow()
    {
        var dead = Row(0, r => { r["follow"] = true; r["fade"] = JObject.Parse("""{"start": 80.0, "end": 12.0, "cull": 12.0}"""); });
        var plan = NativeAreaLightsModel.MakePlan(Good(Graph(new[] { dead })));
        Assert.Empty(plan.Built);
        Assert.Equal(0, plan.Follow);
        Assert.Equal(1, plan.Dead);
    }

    // ---- fade ----

    static float Multiplier(float start, float end, float distance) =>
        NativeAreaLightsModel.FadeMultiplier(distance * distance, start * start, end * end, end * end);

    [Fact]
    public void TheFadeIsOneBeforeTheStartAndZeroAtTheEnd()
    {
        Assert.Equal(1f, Multiplier(35f, 40f, 0f));
        Assert.Equal(1f, Multiplier(35f, 40f, 35f));
        Assert.Equal(0f, Multiplier(35f, 40f, 40f));
        Assert.Equal(0f, Multiplier(35f, 40f, 40.001f));
        Assert.Equal(0f, Multiplier(35f, 40f, 400f));
    }

    [Fact]
    public void TheFadeIsEasedInOutInSquaredDistance()
    {
        // t is the position between the squared start and the squared end distance, not between the distances
        float start = 35f, end = 40f;
        float d = 37.5f;
        float t = (d * d - start * start) / (end * end - start * start);
        float expected = 1f - (3f * t * t - 2f * t * t * t);
        Assert.Equal(expected, Multiplier(start, end, d), 5);
        Assert.NotEqual(0.5f, Multiplier(start, end, d), 3); // the middle distance is not the middle of the curve
        // the middle of the squared range is exactly half
        float mid = (float)Math.Sqrt((start * start + end * end) / 2f);
        Assert.Equal(0.5f, Multiplier(start, end, mid), 4);
    }

    [Fact]
    public void TheFadeEqualsTheHermiteOfUnitysDefaultEaseInOutCurve()
    {
        // AnimationCurve.EaseInOut(0, 1, 1, 0): keys (0, 1) and (1, 0) with zero tangents; the cubic Hermite through them is 1 - (3t^2 - 2t^3)
        for (int i = 0; i <= 100; i++)
        {
            float t = i / 100f;
            float hermite = 1f * (2 * t * t * t - 3 * t * t + 1) + 0f * (-2 * t * t * t + 3 * t * t);
            float d2 = 100f + t * (400f - 100f);
            Assert.Equal(hermite, NativeAreaLightsModel.FadeMultiplier(d2, 100f, 400f, 400f), 5);
        }
    }

    [Fact]
    public void TheCullDistanceIsInclusiveAndAnUnusableFadeGivesZero()
    {
        Assert.Equal(0f, NativeAreaLightsModel.FadeMultiplier(1600f, 1225f, 1600f, 1600f));      // t = 1 at the cull edge
        Assert.Equal(0f, NativeAreaLightsModel.FadeMultiplier(float.NaN, 1225f, 1600f, 1600f));
        Assert.Equal(1f, NativeAreaLightsModel.FadeMultiplier(0f, 144f, 6400f, 6400f));            // visible and below its start: full
        Assert.Equal(0f, NativeAreaLightsModel.FadeMultiplier(100f, 6400f, 144f, 144f));            // a dead row: end before start
        Assert.Equal(0f, NativeAreaLightsModel.FadeMultiplier(100f, 400f, 400f, 400f));             // zero length
    }

    [Fact]
    public void TheIntensityIsTheRowValueTimesTheMultiplierTimesTheScale()
    {
        Assert.Equal(3.8f, NativeAreaLightsModel.Intensity(3.8f, 1f, 1f));
        Assert.Equal(1.9f, NativeAreaLightsModel.Intensity(3.8f, 1f, 0.5f));
        Assert.Equal(0f, NativeAreaLightsModel.Intensity(3.8f, 1f, 0f));
        Assert.Equal(0f, NativeAreaLightsModel.Intensity(3.8f, 0f, 2f));
        Assert.Equal(7.6f, NativeAreaLightsModel.Intensity(3.8f, 1f, 2f));
    }

    [Fact]
    public void TheScaleIsHeldToItsRange()
    {
        Assert.Equal(0f, NativeAreaLightsModel.ClampScale(-1f));
        Assert.Equal(4f, NativeAreaLightsModel.ClampScale(9f));
        Assert.Equal(1f, NativeAreaLightsModel.ClampScale(float.NaN));
        Assert.Equal(1f, NativeAreaLightsModel.ClampScale(1f));
        Assert.Equal(0.25f, NativeAreaLightsModel.ClampScale(0.25f));
    }

    // ---- hysteresis ----

    [Fact]
    public void TheZeroCrossingHasAHysteresis()
    {
        bool off = false;
        Assert.Equal(0.5f, NativeAreaLightsModel.Settle(0.5f, ref off));
        Assert.False(off);
        Assert.Equal(0.0015f, NativeAreaLightsModel.Settle(0.0015f, ref off));   // between the two thresholds and on: stays on
        Assert.False(off);
        Assert.Equal(0f, NativeAreaLightsModel.Settle(0.0009f, ref off));        // below 1e-3: off
        Assert.True(off);
        Assert.Equal(0f, NativeAreaLightsModel.Settle(0.0015f, ref off));        // between the thresholds and off: stays off
        Assert.True(off);
        Assert.Equal(0f, NativeAreaLightsModel.Settle(0.002f, ref off));         // exactly the re-arm value is not above it
        Assert.True(off);
        Assert.Equal(0.0021f, NativeAreaLightsModel.Settle(0.0021f, ref off));   // above 2e-3: on again
        Assert.False(off);
    }

    [Fact]
    public void AZeroValueAndANaNTurnTheLightOffAndAWalkAlongTheEdgeMakesFewTransitions()
    {
        bool off = false;
        Assert.Equal(0f, NativeAreaLightsModel.Settle(0f, ref off));
        Assert.True(off);
        off = false;
        Assert.Equal(0f, NativeAreaLightsModel.Settle(float.NaN, ref off));
        Assert.True(off);
        // a value that jitters between 0.0011 and 0.0019 never crosses: no transition at all
        off = false;
        int transitions = 0;
        for (int i = 0; i < 100; i++)
        {
            bool before = off;
            NativeAreaLightsModel.Settle(i % 2 == 0 ? 0.0011f : 0.0019f, ref off);
            if (before != off) transitions++;
        }
        Assert.Equal(0, transitions);
    }

    // ---- state machine ----

    static AreaLightsInputs Ready() => new AreaLightsInputs
    {
        InRaid = true, KeyOn = true, ScenesLoaded = true, CameraReady = true, ManagerReady = true, SystemReady = true, ShaderReady = true, GameStopping = false, Now = 100f,
    };

    [Fact]
    public void ABuildStartsOnceEverythingIsThere()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildSucceeded();
        Assert.True(state.IsBuilt);
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));
        Assert.False(state.NeedsDeepInputs);
    }

    [Fact]
    public void NothingIsWaitedForWithoutScenesOrACameraAndTheClockStartsOnlyWithBoth()
    {
        var state = new NativeAreaLightsModel.State();
        var i = Ready();
        i.ScenesLoaded = false;
        i.Now = 1f;
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        i.Now = 1000f; // a long scene load never times out
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        Assert.Equal(AreaLightsPhase.Idle, state.Phase);
        i = Ready();
        i.CameraReady = false;
        i.Now = 2000f;
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        Assert.Equal(AreaLightsPhase.Idle, state.Phase);
    }

    [Theory]
    [InlineData("manager")]
    [InlineData("system")]
    [InlineData("shader")]
    public void AMissingPrerequisiteIsWaitedForSixtySecondsThenGivenUpOnWithItsName(string missing)
    {
        var state = new NativeAreaLightsModel.State();
        var i = Ready();
        if (missing == "manager") i.ManagerReady = false;
        if (missing == "system") i.SystemReady = false;
        if (missing == "shader") i.ShaderReady = false;
        i.Now = 10f;
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        Assert.Equal(AreaLightsPhase.Waiting, state.Phase);
        i.Now = 69.9f;
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        i.Now = 70f;
        Assert.Equal(AreaLightsAction.GiveUp, state.Tick(i));
        Assert.Equal(missing, state.Missing);
        Assert.Equal(AreaLightsPhase.Failed, state.Phase);
        Assert.Equal("wait-timeout:" + missing, NativeAreaLightsModel.WaitTimeoutCode(state.Missing));
        Assert.Equal(AreaLightsAction.None, state.Tick(i)); // latched; Missing describes the last decision only
    }

    [Fact]
    public void ThePrerequisitesArrivingInTimeStartTheBuild()
    {
        var state = new NativeAreaLightsModel.State();
        var i = Ready();
        i.SystemReady = false;
        i.Now = 5f;
        Assert.Equal(AreaLightsAction.None, state.Tick(i));
        i.SystemReady = true;
        i.Now = 30f;
        Assert.Equal(AreaLightsAction.Build, state.Tick(i));
    }

    [Fact]
    public void TheKeyOffReleasesAndKeyOnBuildsAgain()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildSucceeded();
        var off = Ready();
        off.KeyOn = false;
        Assert.Equal(AreaLightsAction.Release, state.Tick(off));
        Assert.Equal(AreaLightsRelease.Key, state.ReleaseReason);
        Assert.False(state.IsBuilt);
        Assert.Equal(AreaLightsAction.None, state.Tick(off));
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
    }

    [Fact]
    public void AFailedBuildLatchesUntilTheKeyIsSwitchedOffAndOn()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildFailed();
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));
        var off = Ready();
        off.KeyOn = false;
        Assert.Equal(AreaLightsAction.None, state.Tick(off));
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.Fail();
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));
    }

    [Fact]
    public void TheGameStopReleasesOnceAndNothingIsBuiltAgainInThatRaid()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildSucceeded();
        var stop = Ready();
        stop.GameStopping = true;
        Assert.Equal(AreaLightsAction.Release, state.Tick(stop));
        Assert.Equal(AreaLightsRelease.GameStop, state.ReleaseReason);
        Assert.True(state.RaidOver);
        Assert.Equal(AreaLightsAction.None, state.Tick(stop));
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));  // the status flag gone, the latch stays
        var keyCycle = Ready();
        keyCycle.KeyOn = false;
        state.Tick(keyCycle);
        Assert.Equal(AreaLightsAction.None, state.Tick(Ready()));  // key off/on does not rebuild a finished raid
    }

    [Fact]
    public void AStaleStopFlagWhileTheNextRaidLoadsIsIgnoredUntilTheScenesAndTheCameraAreUp()
    {
        var state = new NativeAreaLightsModel.State();
        state.NewRaid();
        var loading = Ready();
        loading.GameStopping = true;
        loading.ScenesLoaded = false;
        Assert.Equal(AreaLightsAction.None, state.Tick(loading));
        Assert.False(state.RaidOver);
        loading.ScenesLoaded = true;
        loading.CameraReady = false;
        Assert.Equal(AreaLightsAction.None, state.Tick(loading));
        Assert.False(state.RaidOver);
        // the grass repair's rule: only with both up does the flag end the raid
        loading.CameraReady = true;
        Assert.Equal(AreaLightsAction.None, state.Tick(loading));
        Assert.True(state.RaidOver);
    }

    [Fact]
    public void ASecondRaidInTheSameProcessBuildsAgain()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildSucceeded();
        var stop = Ready();
        stop.GameStopping = true;
        Assert.Equal(AreaLightsAction.Release, state.Tick(stop));
        state.NewRaid();
        Assert.False(state.RaidOver);
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
    }

    [Fact]
    public void AnUnloadedSceneOrTheEndOfTheRaidReleasesWithItsReason()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.Equal(AreaLightsAction.Build, state.Tick(Ready()));
        state.BuildSucceeded();
        var unloaded = Ready();
        unloaded.ScenesLoaded = false;
        Assert.Equal(AreaLightsAction.Release, state.Tick(unloaded));
        Assert.Equal(AreaLightsRelease.Scene, state.ReleaseReason);

        state = new NativeAreaLightsModel.State();
        state.Tick(Ready());
        state.BuildSucceeded();
        var outside = Ready();
        outside.InRaid = false;
        Assert.Equal(AreaLightsAction.Release, state.Tick(outside));
        Assert.Equal(AreaLightsRelease.Scene, state.ReleaseReason);
    }

    [Fact]
    public void OutsideARaidNothingHappens()
    {
        var state = new NativeAreaLightsModel.State();
        var none = new AreaLightsInputs { InRaid = false };
        for (int n = 0; n < 5; n++) Assert.Equal(AreaLightsAction.None, state.Tick(none));
        Assert.Equal(AreaLightsPhase.Idle, state.Phase);
    }

    [Fact]
    public void TheDeepInputsAreNeededOnlyWhileNothingIsBuiltOrLatched()
    {
        var state = new NativeAreaLightsModel.State();
        Assert.True(state.NeedsDeepInputs);
        state.BuildSucceeded();
        Assert.False(state.NeedsDeepInputs);
        state.NewRaid();
        Assert.True(state.NeedsDeepInputs);
        state.BuildFailed();
        Assert.False(state.NeedsDeepInputs);
    }

    // ---- the scaled holder rule ----

    [Theory]
    [InlineData("[1.0, 1.0, 1.0]", false)]
    [InlineData("[1.0005, 0.9995, 1.0]", false)]
    [InlineData("[0.773, 0.773, 0.773]", true)]
    [InlineData("[1.4, 1.4, 1.4]", true)]
    [InlineData("[1.0, 1.0, 2.0]", true)]
    [InlineData("[1.0, 1.002, 1.0]", true)]
    [InlineData("[1.0, 0.997, 1.0]", true)]
    [InlineData("[-1.0, 1.0, 1.0]", true)]
    public void ARowNeedsAScaledHolderWhenAnyLossyScaleComponentDiffersFromOneByMoreThanAThousandth(string scale, bool needs)
    {
        var file = Good(Graph(new[] { Row(0, r => r["lossy_scale"] = JArray.Parse(scale)) }));
        Assert.Equal(needs, file.Rows[0].NeedsHolder);
        Assert.Equal(1e-3f, NativeAreaLightsModel.HolderScaleTolerance);
    }

    [Fact]
    public void TheRowKeepsItsThreeLossyScaleNumbersInXyzOrder()
    {
        var row = Good(Graph(new[] { Row(0, r => r["lossy_scale"] = JArray.Parse("[0.5, 1.25, 2.0]")) })).Rows[0];
        Assert.Equal(0.5f, row.ScaleX);
        Assert.Equal(1.25f, row.ScaleY);
        Assert.Equal(2.0f, row.ScaleZ);
        var plain = Good(Graph()).Rows[0];
        Assert.Equal((1f, 1f, 1f), (plain.ScaleX, plain.ScaleY, plain.ScaleZ));
        Assert.False(plain.NeedsHolder);
    }

    [Fact]
    public void ThePlanCountsTheBuiltRowsThatNeedAHolderAndTheLineReportsThem()
    {
        var rows = new[]
        {
            Row(0),
            Row(1, r => r["lossy_scale"] = JArray.Parse("[0.773, 0.773, 0.773]")),
            Row(2, r => r["lossy_scale"] = JArray.Parse("[1.4, 1.4, 1.4]")),
            Row(3, r => r["lossy_scale"] = JArray.Parse("[1.0, 2.0, 1.0]")),
            // a dead row is not built, so it is not counted
            Row(4, r => { r["lossy_scale"] = JArray.Parse("[3.0, 3.0, 3.0]"); r["fade"] = JObject.Parse("""{"start": 80.0, "end": 12.0, "cull": 12.0}"""); }),
        };
        var plan = NativeAreaLightsModel.MakePlan(Good(Graph(rows)));
        Assert.Equal(3, plan.Scaled);
        Assert.Equal(4, plan.Built.Count);
        Assert.Equal("[AreaLights] arena_yard built: rows=5 built=4 follow=0 dead=1 renderSourceDropped=0 bigBoxes=0 scaled=3 meshes=builtin fade=on scale=1 buildMs=5 shader=Find",
            NativeAreaLightsModel.BuiltLine(Key, plan, 4, false, true, 1f, 5, "Find"));
        Assert.Equal(0, NativeAreaLightsModel.MakePlan(Good(Graph())).Scaled);
    }

    // ---- texts ----

    [Fact]
    public void TheLogTextsAreStable()
    {
        var rows = new[] { Row(0), Row(1, r => r["fade"] = JObject.Parse("""{"start": 80.0, "end": 12.0, "cull": 12.0}""")), Row(2, r => r["follow"] = true) };
        var plan = NativeAreaLightsModel.MakePlan(Good(Graph(rows)));
        Assert.Equal("[AreaLights] arena_yard built: rows=3 built=2 follow=1 dead=1 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=42 shader=Find",
            NativeAreaLightsModel.BuiltLine(Key, plan, 2, false, true, 1f, 42, "Find"));
        Assert.Equal("[AreaLights] arena_yard built: rows=3 built=2 follow=1 dead=1 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=own fade=off scale=0.5 buildMs=7 shader=scan",
            NativeAreaLightsModel.BuiltLine(Key, plan, 2, true, false, 0.5f, 7, "scan"));
        Assert.Equal("[AreaLights] arena_yard released: reason=gameStop lights=39 buffers=40 leftovers=0 cleanupFailures=0 keywords=restored",
            NativeAreaLightsModel.ReleasedLine(Key, AreaLightsRelease.GameStop, 39, 40, 0, 0));
        Assert.Equal("gameStop", NativeAreaLightsModel.ReasonText(AreaLightsRelease.GameStop));
        Assert.Equal("scene", NativeAreaLightsModel.ReasonText(AreaLightsRelease.Scene));
        Assert.Equal("key", NativeAreaLightsModel.ReasonText(AreaLightsRelease.Key));
        Assert.Equal("failure", NativeAreaLightsModel.ReasonText(AreaLightsRelease.Failure));
        Assert.Equal("[AreaLights] arena_yard not built: file-missing; the map plays without area lights",
            NativeAreaLightsModel.NotBuiltWarning(Key, NativeAreaLightsModel.FileCode(null)));
        Assert.Equal("file-invalid:row:3:size", NativeAreaLightsModel.FileCode("row:3:size"));
        Assert.Equal("[AreaLights] arena_yard camera changed: manager=yes swept=2", NativeAreaLightsModel.CameraChangedLine(Key, true, 2));
        Assert.Equal("[AreaLights] arena_yard camera changed: manager=no swept=0", NativeAreaLightsModel.CameraChangedLine(Key, false, 0));
        Assert.Equal("[AreaLights] arena_yard intensity scale 1 -> 0.5", NativeAreaLightsModel.ScaleLine(Key, 1f, 0.5f));
        Assert.Equal("[AreaLights] arena_yard distance fade off", NativeAreaLightsModel.FadeLine(Key, false));
        Assert.Contains("2 of 12 lights that follow a switched lamp found no scene object", NativeAreaLightsModel.UnboundFollowWarning(Key, 2, 12));
        Assert.Contains("1 of 39 lights could not be built", NativeAreaLightsModel.RowFailuresWarning(Key, 1, 39, "InvalidOperationException: x"));
    }

    [Fact]
    public void TheTextsNameNoGameDataAndTheLogCultureIsInvariant()
    {
        var old = System.Globalization.CultureInfo.CurrentCulture;
        try
        {
            System.Globalization.CultureInfo.CurrentCulture = new System.Globalization.CultureInfo("de-DE");
            Assert.Contains("scale=0.5 ", NativeAreaLightsModel.BuiltLine(Key, NativeAreaLightsModel.MakePlan(Good(Graph())), 1, false, true, 0.5f, 3, "Find"));
            Assert.Equal("[AreaLights] arena_yard intensity scale 0.25 -> 2.5", NativeAreaLightsModel.ScaleLine(Key, 0.25f, 2.5f));
        }
        finally { System.Globalization.CultureInfo.CurrentCulture = old; }
    }
}

/// <summary>The seven staged files of the build machine (work/extract/arealights/&lt;key&gt;/arealights.json, ignored): they parse through the client rules and have the counts the extractor pins. Skips without them.</summary>
public sealed class NativeAreaLightsRealDataTests
{
    static readonly (string Key, int Rows, int Follow, int Dead)[] Expected =
    {
        ("arena_equator", 2, 2, 0), ("arena_airpit", 39, 0, 0), ("arena_bowl", 30, 0, 0), ("arena_iceberg", 11, 0, 0),
        ("arena_autoservice", 29, 12, 0), ("arena_yard", 15, 0, 0), ("arena_railwaystation", 160, 0, 1),
    };

    sealed class RealFactAttribute : FactAttribute
    {
        public RealFactAttribute()
        {
            if (Expected.Any(e => PathOf(e.Key) == null)) Skip = "work/extract/arealights does not hold the seven files (run python tools/extract/extract_arealights.py --map all --output work/extract/arealights)";
        }
    }

    static string PathOf(string mapKey)
    {
        string work = Environment.GetEnvironmentVariable("ARENAMAPPORT_WORK_DIR");
        if (!string.IsNullOrEmpty(work))
        {
            string given = System.IO.Path.Combine(work, "extract", "arealights", mapKey, "arealights.json");
            return File.Exists(given) ? given : null;
        }
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string candidate = System.IO.Path.Combine(dir.FullName, "work", "extract", "arealights", mapKey, "arealights.json");
            if (File.Exists(candidate)) return candidate;
        }
        return null;
    }

    [RealFact]
    public void EveryExportedFileParsesAndHasTheExpectedCounts()
    {
        foreach (var e in Expected)
        {
            string path = PathOf(e.Key);
            Assert.True(new FileInfo(path).Length <= NativeAreaLightsModel.MaxFileBytes, e.Key);
            Assert.True(NativeAreaLightsModel.TryParse(File.ReadAllText(path), e.Key, out var file, out string refusal), e.Key + ": " + refusal);
            Assert.Equal(e.Rows, file.Rows.Count);
            Assert.Equal(e.Follow, file.Rows.Count(r => r.Follow));
            var plan = NativeAreaLightsModel.MakePlan(file);
            Assert.Equal(e.Dead, plan.Dead);
            Assert.Equal(e.Rows - e.Dead, plan.Built.Count);
            Assert.Equal(0, plan.RenderSourceDropped);
        }
    }

    static AreaLightFile Load(string mapKey)
    {
        Assert.True(NativeAreaLightsModel.TryParse(File.ReadAllText(PathOf(mapKey)), mapKey, out var file, out string refusal), mapKey + ": " + refusal);
        return file;
    }

    [RealFact]
    public void NoFileCarriesANegativeLight_TheExtractorDropsThemAndTheParserRefusesThem()
    {
        foreach (var e in Expected)
        {
            var rows = Load(e.Key).Rows;
            Assert.Equal(0, rows.Count(r => r.Negative));
            if (e.Key == "arena_equator") Assert.DoesNotContain(rows, r => r.Path.StartsWith("STENCILS/", StringComparison.Ordinal));
        }
    }

    [RealFact]
    public void ExactlyAirPitsThreeRowsNeedAScaledHolder()
    {
        foreach (var e in Expected)
        {
            var plan = NativeAreaLightsModel.MakePlan(Load(e.Key));
            Assert.Equal(e.Key == "arena_airpit" ? 3 : 0, plan.Scaled);
            Assert.Equal(plan.Scaled, plan.Built.Count(r => r.NeedsHolder));
        }
    }

    [RealFact]
    public void AFileDoesNotParseForAnotherMap()
    {
        string text = File.ReadAllText(PathOf("arena_yard"));
        Assert.False(NativeAreaLightsModel.TryParse(text, "arena_bowl", out _, out string refusal));
        Assert.Equal("map-mismatch", refusal);
    }

    [RealFact]
    public void EveryBuiltRowHasAUsableFadeOrNone()
    {
        foreach (var e in Expected)
        {
            NativeAreaLightsModel.TryParse(File.ReadAllText(PathOf(e.Key)), e.Key, out var file, out _);
            foreach (var row in NativeAreaLightsModel.MakePlan(file).Built)
            {
                Assert.True(row.Intensity >= 0f);
                if (!row.HasFade) continue;
                Assert.True(row.FadeEnd > row.FadeStart, e.Key + " " + row.Id);
                Assert.Equal(row.FadeEnd, row.FadeCull, 3);
                Assert.Equal(1f, NativeAreaLightsModel.FadeMultiplier(0f, row.FadeStart * row.FadeStart, row.FadeEnd * row.FadeEnd, row.FadeCull * row.FadeCull));
            }
        }
    }
}
