#nullable disable
using System;
using System.IO;
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// The pure rules behind SpawnGates (SpawnGateModel): slide direction per Equator leaf, the carver box from a part's
/// world bounds, the timed release, the thin axis a probe crosses and the probe verdict. The slide distance and margins
/// are design data (docs/progress/spawn-gates.md); these tests pin them so a later change is deliberate.
/// </summary>
public sealed class SpawnGateModelTests
{
    [Theory]
    [InlineData("Door_Sliding_Respawn_L", 1)]
    [InlineData("Door_Sliding_Respawn_R", -1)]
    [InlineData("Door_Sliding_Respawn", 0)]
    [InlineData("Door_Sliding_Respawn (3)", 0)]
    [InlineData("Apron_bus_MAZ_doors (2)", 0)]
    [InlineData("Gates_Depot_Door_L", 0)]
    [InlineData("", 0)]
    public void OnlyEquatorsTwoLeavesSlideAndInOppositeDirections(string name, int expected)
    {
        Assert.Equal(expected, SpawnGateModel.SlideDirection(name));
    }

    [Fact]
    public void SlideDistanceIsTheLeafWidth()
    {
        Assert.Equal(1.38f, SpawnGateModel.SlideDistance, 3);
    }

    [Theory]
    [InlineData(true, true, false, true)]
    [InlineData(true, false, true, true)]
    [InlineData(true, false, false, false)]
    [InlineData(false, true, true, false)]
    public void GatesAreHeldOnlyWhenEnabledAndAsked(bool enabled, bool requested, bool testHold, bool expected)
    {
        Assert.Equal(expected, SpawnGateModel.ShouldHold(enabled, requested, testHold));
    }

    [Theory]
    [InlineData(0f, 30f, false)]
    [InlineData(29.9f, 30f, false)]
    [InlineData(30f, 30f, true)]
    [InlineData(500f, 0f, false)]
    [InlineData(500f, -1f, false)]
    public void TimedReleaseFiresAtTheHoldLengthAndNeverForZero(float elapsed, float hold, bool expected)
    {
        Assert.Equal(expected, SpawnGateModel.AutoReleaseDue(elapsed, hold));
    }

    [Theory]
    [InlineData(true, true, false, true)]
    [InlineData(true, false, false, false)]  // carving off: an uncarved closed leaf on a meshed lane would trap bots
    [InlineData(false, true, false, false)]
    [InlineData(true, true, true, false)]    // released this raid
    public void HeldGatesStayClosedOnlyWithCarvingAndUntilAReleaseThisRaid(bool enabled, bool carve, bool opened, bool expected)
    {
        Assert.Equal(expected, SpawnGateModel.HeldGateStaysClosed(enabled, carve, opened));
    }

    [Fact]
    public void CarverBoxGrowsSidewaysAndUpButKeepsTheFloorLine()
    {
        // An Equator leaf: 1.38 m wide (x), 2.05 m high, 0.03 m thick (z), floor at y 0.05.
        SpawnGateModel.CarverBox(-4.33f, 0.05f, 39.985f, -2.95f, 2.10f, 40.015f,
            out float cx, out float cy, out float cz, out float sx, out float sy, out float sz);
        Assert.Equal(1.38f + 0.4f, sx, 3);
        Assert.Equal(0.03f + 0.4f, sz, 3);
        Assert.Equal(2.05f + 0.5f, sy, 3);
        Assert.Equal(-3.64f, cx, 3);
        Assert.Equal(40.0f, cz, 3);
        Assert.Equal(0.05f + (2.05f + 0.5f) * 0.5f, cy, 3); // bottom stays at the part's floor line
    }

    [Fact]
    public void CarverBoxRejectsInvertedBounds()
    {
        Assert.Throws<ArgumentException>(() => SpawnGateModel.CarverBox(1f, 0f, 0f, 0f, 1f, 1f,
            out _, out _, out _, out _, out _, out _));
    }

    [Theory]
    [InlineData(0.03f, 1.38f, 0)]  // a leaf thin in x: the probe crosses along x
    [InlineData(1.38f, 0.03f, 2)]  // a leaf thin in z: the probe crosses along z
    [InlineData(1f, 1f, 0)]
    public void ProbeCrossesTheThinAxis(float sizeX, float sizeZ, int axis)
    {
        Assert.Equal(axis, SpawnGateModel.ThinAxis(sizeX, sizeZ));
    }

    [Theory]
    [InlineData(0f, 4.7f, 0.5f)]      // Autoservice's big gate / techlight shutters: 0.5 m above the floor, not 2.35 m
    [InlineData(-3.9f, 0.5f, -3.4f)]  // a Bay5 depot gate standing below y 0
    [InlineData(0.05f, 2.10f, 0.55f)] // an Equator leaf
    [InlineData(0f, 0.6f, 0.3f)]      // lower than twice the lift: the middle
    [InlineData(1f, 1f, 1f)]          // flat bounds: the bottom itself
    public void TheProbeHeightIsTheLiftAboveTheBottomOrTheMiddleOfALowGate(float minY, float maxY, float expected)
    {
        Assert.Equal(expected, SpawnGateModel.ProbeHeight(minY, maxY), 3);
    }

    [Fact]
    public void TheProbeHeightRejectsInvertedBounds()
    {
        Assert.Throws<ArgumentException>(() => SpawnGateModel.ProbeHeight(1f, 0f));
        Assert.Throws<ArgumentException>(() => SpawnGateModel.ProbePoints(0f, 1f, 0f, 1f, 0f, 1f,
            out _, out _, out _, out _, out _, out _));
    }

    [Fact]
    public void ATallGateIsProbedWithinSampleReachOfItsFloor()
    {
        // The GPU-2 picture of 2026-11-11 (docs/progress/autoservice-release.md "Item 15, first host iteration"): a 4.7 m
        // roller shutter, 5 m wide in x and 0.2 m thick in z, floor at y -3.75. The old probe sat at the centre, 2.35 m above
        // the floor, beyond the 1.5 m sample radius: no navmesh, and the doorway counted as disconnected.
        float minY = -3.75f, maxY = 0.95f;
        float centreAboveFloor = (minY + maxY) * 0.5f - minY;
        Assert.True(centreAboveFloor > SpawnGateModel.ProbeSampleRadius, "the old centre probe could not reach the floor");
        SpawnGateModel.ProbePoints(-405.3f, minY, 499.4f, -400.3f, maxY, 499.6f,
            out float ax, out float ay, out float az, out float bx, out float by, out float bz);
        Assert.True(ay - minY <= SpawnGateModel.ProbeSampleRadius && by - minY <= SpawnGateModel.ProbeSampleRadius);
        Assert.Equal(minY + SpawnGateModel.ProbeLift, ay, 3);
        Assert.Equal(ay, by, 3);
        // thin in z: the points cross the doorway along z, 1.5 m either side of the centre, x at the centre
        Assert.Equal(-402.8f, ax, 3);
        Assert.Equal(-402.8f, bx, 3);
        Assert.Equal(499.5f - SpawnGateModel.ProbeReach, az, 3);
        Assert.Equal(499.5f + SpawnGateModel.ProbeReach, bz, 3);
    }

    [Fact]
    public void AGateThinInXIsCrossedAlongX()
    {
        // An Equator leaf turned 90 degrees: 0.03 m thick in x, 1.38 m wide in z, floor at y 0.05.
        SpawnGateModel.ProbePoints(4.52f, 0.05f, 40.0f, 4.55f, 2.10f, 41.38f,
            out float ax, out float ay, out float az, out float bx, out float by, out float bz);
        Assert.Equal(4.535f - SpawnGateModel.ProbeReach, ax, 3);
        Assert.Equal(4.535f + SpawnGateModel.ProbeReach, bx, 3);
        Assert.Equal(40.69f, az, 3);
        Assert.Equal(40.69f, bz, 3);
        Assert.Equal(0.55f, ay, 3);
        Assert.Equal(0.55f, by, 3);
    }

    // The baseline enum is internal; the theories carry its names (a public test method cannot take an internal type).
    [Theory]
    [InlineData(null, "Inconclusive")] // no navmesh near a probe point: unknown, never disconnected
    [InlineData(0, "Connected")]       // PathComplete
    [InlineData(1, "Disconnected")]    // PathPartial: Equator's door (3), fenced off on its own mesh
    [InlineData(2, "Disconnected")]    // PathInvalid
    public void ANullBaselineProbeIsInconclusiveNotDisconnected(int? status, string expected)
    {
        Assert.Equal(expected, SpawnGateModel.BaselineOf(status).ToString());
    }

    [Theory]
    [InlineData("Connected", true)]
    [InlineData("Disconnected", false)]
    [InlineData("Inconclusive", false)]
    public void OnlyADoorwayConnectedOnTheMapsOwnMeshIsJudged(string baseline, bool judged)
    {
        Assert.Equal(judged, SpawnGateModel.BaselineJudged(Enum.Parse<SpawnGateModel.ProbeBaseline>(baseline)));
    }

    [Theory]
    [InlineData(true, 6, 3, false)]   // AirPit's bus pocket: outer row sealed, inner row authored open
    [InlineData(true, 6, 6, false)]
    [InlineData(true, 6, 0, true)]    // the carve took nowhere
    [InlineData(true, 0, 0, false)]   // nothing probed
    [InlineData(false, 22, 0, false)]
    [InlineData(false, 22, 1, true)]  // a doorway still closed after the release
    public void AnEnclosureContradictsAHoldOnlyWhenNoDoorwaySealedAndAReleaseWhenAnyStaysClosed(bool expectSealed, int probed, int sealedDoorways, bool expected)
    {
        Assert.Equal(expected, SpawnGateModel.EnclosureContradicts(expectSealed, probed, sealedDoorways));
    }

    [Theory]
    [InlineData(0, false)] // PathComplete
    [InlineData(1, true)]  // PathPartial
    [InlineData(2, true)]  // PathInvalid
    public void OnlyACompletePathMeansTheGateIsOpenForBots(int status, bool sealedExpected)
    {
        Assert.Equal(sealedExpected, SpawnGateModel.Sealed(status));
    }

    /// <summary>The done signal for mode plugins (2026-10-24): open means installed, NavMesh installed, parts registered,
    /// no hold and no opening in progress; a map without gates never reports open.</summary>
    [Theory]
    [InlineData(true, true, 4, false, false, true)]   // an ordinary raid after the navmesh install, or a finished release
    [InlineData(true, true, 4, true, false, false)]   // held
    [InlineData(true, true, 4, false, true, false)]   // a release still driving
    [InlineData(true, false, 4, false, false, false)] // navmesh not installed yet: hold carvers may still come
    [InlineData(true, true, 0, false, false, false)]  // nothing registered: a map without gates, or before the opening ran
    [InlineData(false, true, 4, false, false, false)] // feature not installed
    public void GatesAreOpenOnlyWithPartsRegisteredNoHoldNoOpeningAndTheNavMeshInstalled(
        bool installed, bool navMeshReady, int parts, bool held, bool opening, bool expected)
    {
        Assert.Equal(expected, SpawnGateModel.GatesOpen(installed, navMeshReady, parts, held, opening));
    }

    [Theory]
    [InlineData(3.5f, 1.0f, 2.5f)]
    [InlineData(3.5f, 3.5f, 0f)]
    [InlineData(3.5f, 9f, 0f)]
    [InlineData(0f, 0f, 0f)]
    public void TheRemainingOpeningTimeCountsDownToZeroAndNeverBelow(float longest, float elapsed, float expected)
    {
        Assert.Equal(expected, SpawnGateModel.OpeningSecondsRemaining(longest, elapsed), 3);
    }
}

/// <summary>
/// SpawnGates itself sits on Unity and BepInEx types; its wiring is read as text like the other runtime files.
/// </summary>
public sealed class SpawnGatesWiringTests
{
    static string Text(string relative)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, relative);
            if (File.Exists(path)) return File.ReadAllText(path);
        }
        throw new FileNotFoundException(relative);
    }

    [Fact]
    public void InstalledRightAfterTheBoothDoorConfig()
    {
        Assert.Matches(@"BoothDoorRepairs\.BindConfig\(\);[^\n]*\n\s*SpawnGates\.Install\(\);", Text("ArenaMapPort.Client/HarmonyPatches.cs"));
    }

    [Fact]
    public void EveryGatePartIsOfferedBeforeItIsSwitchedOff()
    {
        var code = Text("ArenaMapPort.Client/BoothDoorRepairs.cs");
        Assert.Equal(4, Regex.Matches(code, @"SpawnGates\.Offer\(").Count); // door leaves, descriptor barrier parts, barrier roots (Bay5's rollers) and the exit lamps (2026-10-25)
        // In both loops the part is offered first and only switched off when the offer says "not held".
        foreach (var variable in new[] { "t", "part" })
        {
            int offer = code.IndexOf($"SpawnGates.Offer({variable})", StringComparison.Ordinal);
            int off = code.IndexOf($"{variable}.gameObject.SetActive(false);", offer, StringComparison.Ordinal);
            Assert.True(offer > 0 && off > offer && off - offer < 400, $"offer before switch-off for '{variable}'");
        }
        Assert.Contains("const string DoorPrefix = SpawnGateModel.DoorPrefix;", code);
        // the fourth offer belongs to OpenLamps, behind the other three: a lamp is offered and parked, never switched off (no SetActive(false) follows it)
        int lamps = code.IndexOf("static void OpenLamps(", StringComparison.Ordinal);
        int lastBefore = code.LastIndexOf("SpawnGates.Offer(", lamps, StringComparison.Ordinal);
        Assert.True(lamps > 0 && lastBefore > 0 && lastBefore < lamps, "the three offers of the gate steps precede OpenLamps");
        Assert.Single(Regex.Matches(code.Substring(lamps), @"SpawnGates\.Offer\("));
        Assert.DoesNotContain("SetActive(false)", code.Substring(lamps, code.IndexOf("static IEnumerable<GameObject> OwnedSceneRoots()", lamps, StringComparison.Ordinal) - lamps));
    }

    [Fact]
    public void TheDoorwayProbeSamplesNearTheFloorAndANullBaselineIsInconclusive()
    {
        // 2026-11-11: the probe points come from SpawnGateModel.ProbePoints (near the bottom of the closed bounds), and a
        // baseline probe that found no navmesh is Inconclusive (counted and reported apart), not "disconnected".
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        int segmentAt = gates.IndexOf("static void ProbeSegment(Bounds bounds, out Vector3 a, out Vector3 b)", StringComparison.Ordinal);
        int pathAt = gates.IndexOf("static NavMeshPathStatus? ProbePath(Bounds bounds, out string detail)", StringComparison.Ordinal);
        Assert.True(segmentAt > 0 && pathAt > segmentAt);
        var segment = gates.Substring(segmentAt, pathAt - segmentAt);
        Assert.Contains("SpawnGateModel.ProbePoints(min.x, min.y, min.z, max.x, max.y, max.z,", segment);
        Assert.DoesNotContain("bounds.center", segment);
        int baselineAt = gates.IndexOf("static void EnsureBaseline()", StringComparison.Ordinal);
        var baseline = gates.Substring(baselineAt, gates.IndexOf("static bool ParkedBodyOnProbe(Bounds bounds)", baselineAt, StringComparison.Ordinal) - baselineAt);
        Assert.Contains("SpawnGateModel.BaselineOf(status.HasValue ? (int?)(int)status.Value : null)", baseline);
        Assert.DoesNotContain("== NavMeshPathStatus.PathComplete", baseline);
        Assert.Contains("Dictionary<Transform, SpawnGateModel.ProbeBaseline> _baseline", gates);
        // ProbeOnce: a Disconnected baseline counts as disconnected, an Inconclusive one as inconclusive, both are not judged
        int onceAt = gates.IndexOf("static string ProbeOnce(bool expectSealed", StringComparison.Ordinal);
        var once = gates.Substring(onceAt, segmentAt - onceAt);
        Assert.Contains("_baseline.TryGetValue(part, out var baseline) && !SpawnGateModel.BaselineJudged(baseline)", once);
        Assert.Contains("if (baseline == SpawnGateModel.ProbeBaseline.Disconnected) { disconnected++; continue; }", once);
        Assert.Contains("inconclusive++;", once);
        // the carve line reports the two apart
        Assert.Contains("doorway(s) already disconnected on the map's own navmesh (not judged)", gates);
        Assert.Contains("doorway(s) without navmesh near a probe point on the map's own navmesh (inconclusive, not judged)", gates);
        // the verdict lines keep their levels: a contradiction is a Warning, everything else Debug
        Assert.Contains("Plugin.Log.LogWarning($\"{Tag} navmesh probe: a gate is NOT {state} \" +", gates);
        Assert.Contains("Plugin.Log.LogDebug($\"{Tag} navmesh probe: no gate could be probed", gates);
        Assert.Contains("Plugin.Log.LogDebug($\"{Tag} navmesh probe: every probed gate {state}", gates);
    }

    [Fact]
    public void CarversWaitForThePortedNavMesh()
    {
        Assert.Contains("Installed?.Invoke()", Text("ArenaMapPort.Client/NavMeshInstaller.cs"));
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("NavMeshInstaller.Installed += OnNavMeshInstalled", gates);
        Assert.Contains("carveOnlyStationary = true", gates);
        Assert.Contains("obstacle.carving = true", gates);
    }

    [Fact]
    public void PublicContractForAModePlugin()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("public static class SpawnGates", gates);
        Assert.Contains("public static bool Hold(string reason)", gates);
        Assert.Contains("public static void Release(string reason)", gates);
        Assert.Contains("public static bool IsHeld", gates);
    }

    [Fact]
    public void TheDeveloperTestHoldCountsOnlyInDeveloperMode()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("SpawnGateModel.ShouldHold(_enabled.Value, _requested, DeveloperOptions.Enabled && _testHold.Value)", gates);
        Assert.DoesNotContain("_requested, _testHold.Value)", gates);
        Assert.Contains("!_requested && DeveloperOptions.Enabled && _testHold.Value && SpawnGateModel.AutoReleaseDue", gates);
        // every read of the key value (the Bind lines assign it, they do not read .Value) sits behind the developer-mode check
        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(gates, @"_testHold\.Value"))
            Assert.Equal("DeveloperOptions.Enabled && ", gates.Substring(m.Index - 28, 28));
    }

    [Fact]
    public void ConfigKeysAreBoundOnSettingsWithDefaults()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("Plugin.Instance.Settings", gates);
        Assert.DoesNotContain("Plugin.Instance.Config", gates);
        foreach (var key in new[] { "\"SpawnGates\", true", "\"SpawnGateCarve\", true", "\"SpawnGateHold\", false",
                                    "\"SpawnGateSlideSeconds\", 1.0f", "\"SpawnGateMaxHoldSeconds\", 300f", "\"SpawnGateHoldSeconds\", 30f" })
        {
            Assert.Contains(key, gates);
        }
    }

    [Fact]
    public void EveryRaidStateResetsOnTheScriptsSceneUnload()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        int start = gates.IndexOf("static void OnSceneUnloaded(Scene scene)", StringComparison.Ordinal);
        Assert.True(start > 0);
        int end = gates.IndexOf("\n        }", start, StringComparison.Ordinal);
        var body = gates.Substring(start, end - start);
        Assert.Contains("ArenaMapRaid.MapForScriptsScene(scene.name) == null) return;", body);
        foreach (var reset in new[] { "DestroyCarvers();", "UnityEngine.Object.Destroy(_host);", "_host = null;", "_runner = null;",
                                      "_openCoroutine = null;", "_parts.Clear();", "_closedPose.Clear();", "_bounds.Clear();", "_baseline.Clear();",
                                      "_requested = false;", "_released = false;", "_navMeshReady = false;", "_opening = false;",
                                      "_startedAt = -1f;", "_heldSince = -1f;",
                                      "_heldGateParts.Clear();", "_carved.Clear();", "_heldGatesOpened = false;" })
        {
            Assert.Contains(reset, body);
        }
    }

    [Fact]
    public void HoldRestoresTheClosedPoseAndCancelsAnOpeningInProgress()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        // The class doc quotes both signatures inside <c>...</c>; the method bodies follow a signature at a line end.
        int start = Regex.Match(gates, @"public static bool Hold\(string reason\)\s*\r?\n").Index;
        int end = Regex.Match(gates, @"public static void Release\(string reason\)\s*\r?\n").Index;
        Assert.True(start > 0 && end > start);
        var body = gates.Substring(start, end - start);
        Assert.Contains("_runner.StopCoroutine(_openCoroutine);", body);
        Assert.Contains("part.localPosition = pose.LocalPosition;", body);
        Assert.Contains("part.gameObject.SetActive(true);", body);
        Assert.Contains("_heldSince = Time.time;", body);
        Assert.Contains("_heldGatesOpened = false;", body); // a second round re-closes the held gate too
        // The safety limit counts from the hold when that came after the raid timer started.
        Assert.Contains("Mathf.Max(_startedAt, _heldSince)", gates);
    }

    [Fact]
    public void HeldGatesAreRegisteredByBoothDoorRepairsAndCarvedWithoutAHold()
    {
        // 2026-10-17: a descriptor's HeldGates (AirPit's passport control) stay closed at raid start in every mode and
        // get their carvers with the NavMesh install; only a Release that follows a hold opens them.
        var doors = Text("ArenaMapPort.Client/BoothDoorRepairs.cs");
        Assert.Contains("map.GateRoleOf(path)", doors);
        Assert.Contains("role == ArenaGateRole.Held && SpawnGates.OfferHeld(part)", doors);
        Assert.Contains("role == ArenaGateRole.Start && SpawnGates.Offer(part)", doors);
        Assert.Contains("if (!doors && !barriers && !heldGates)", doors); // registered even with OpenSpawnBarriers off
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("internal static bool OfferHeld(Transform part)", gates);
        Assert.DoesNotContain("public static bool OfferHeld", gates);
        Assert.Contains("if ((IsHeld || HeldGatesClosed) && _parts.Count > 0) CreateCarvers(\"navmesh installed\");", gates);
        Assert.DoesNotContain("if (_carvers.Count > 0 || !_carve.Value) return;", gates); // carvers are incremental now
        Assert.Contains("if (part == null || _carved.Contains(part)) continue;", gates);
        Assert.Contains("SpawnGateModel.HeldGateStaysClosed(_enabled.Value, _carve.Value, _heldGatesOpened)", gates);
        Assert.Contains("SpawnGates.SealHeldGates(", doors); // one carve call per opening pass, not one per part
        Assert.Contains("SpawnGateModel.EnclosureContradicts(expectSealed, pair.Value.probed, pair.Value.sealedDoorways)", gates);
        int release = Regex.Match(gates, @"public static void Release\(string reason\)\s*\r?\n").Index;
        int install = gates.IndexOf("internal static void Install()", StringComparison.Ordinal);
        Assert.True(release > 0 && install > release);
        Assert.Contains("_heldGatesOpened = true;", gates.Substring(release, install - release));
        // The mode-plugin contract is unchanged: one public Hold, one public Release, no public held-gate member.
        // (the class doc quotes both signatures inside <c>...</c>; a declaration ends its line)
        Assert.Single(Regex.Matches(gates, @"public static bool Hold\(string reason\)\s*\r?\n"));
        Assert.Single(Regex.Matches(gates, @"public static void Release\(string reason\)\s*\r?\n"));
        Assert.DoesNotContain("public static bool HeldGatesClosed", gates);
    }

    /// <summary>The done signal (2026-10-24): three public members and one public event, raised at the two transitions to
    /// open (the navmesh install of an ordinary raid, the end of a release after the park carvers), handlers isolated by a
    /// try/catch, the subscribers kept across raids.</summary>
    [Fact]
    public void TheDoneSignalIsPublicAndRaisedAtBothTransitionsToOpen()
    {
        var gates = Text("ArenaMapPort.Client/SpawnGates.cs");
        Assert.Contains("public static bool IsOpening => _opening;", gates);
        Assert.Contains("public static bool GatesOpen => SpawnGateModel.GatesOpen(_installed, _navMeshReady, _parts.Count, IsHeld, _opening);", gates);
        Assert.Contains("public static float OpeningSecondsRemaining =>", gates);
        Assert.Contains("public static event Action GatesOpened;", gates);
        // an ordinary raid: raised at the navmesh install, after the parked parts got their carvers
        int seal = gates.IndexOf("SealParked(\"navmesh installed\");", StringComparison.Ordinal);
        int raiseInstall = gates.IndexOf("if (GatesOpen) RaiseGatesOpened(\"navmesh installed\");", StringComparison.Ordinal);
        Assert.True(seal > 0 && raiseInstall > seal, "raised after SealParked at the navmesh install");
        // a release: raised after the released log line and before the post-release probe starts
        int releasedLine = gates.IndexOf("released ({reason}):", StringComparison.Ordinal);
        int raiseRelease = gates.IndexOf("RaiseGatesOpened(\"released\");", StringComparison.Ordinal);
        int probe = gates.IndexOf("_runner.StartCoroutine(Probe(expectSealed: false));", StringComparison.Ordinal);
        Assert.True(releasedLine > 0 && raiseRelease > releasedLine && probe > raiseRelease, "raised between the released line and the probe");
        Assert.Equal(2, gates.Split(new[] { "RaiseGatesOpened(\"" }, StringSplitOptions.None).Length - 1); // the two call sites
        // handlers run isolated; the event survives the scene unload
        var raise = gates.Substring(gates.IndexOf("static void RaiseGatesOpened(string why)", StringComparison.Ordinal));
        raise = raise.Substring(0, raise.IndexOf("gates open ({why})", StringComparison.Ordinal));
        Assert.Contains("foreach (Delegate handler in handlers.GetInvocationList())", raise);
        Assert.Contains("catch (Exception e)", raise);
        Assert.DoesNotContain("GatesOpened = null", gates);
        // the remaining time counts from the longest drive of the release, the slide included
        Assert.Contains("if (drive) foreach (var d in drivers) longest = Mathf.Max(longest, d.DriveSeconds);", gates);
        Assert.Contains("_openLongestSeconds = longest;", gates);
    }
}
