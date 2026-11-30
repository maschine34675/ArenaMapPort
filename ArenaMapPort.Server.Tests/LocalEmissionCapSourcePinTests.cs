using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins for the local emission caps (LocalEmissionCapRepairs.cs is Unity glue: scene walk, renderers, property blocks): no scene search outside the one resolution,
/// no per-frame code, one Bind through Settings and not public, release clears with SetPropertyBlock(null, ...), the install order, and the hooks in EmissionCapRepairs.
/// </summary>
public sealed class LocalEmissionCapSourcePinTests
{
    private const string Glue = "ArenaMapPort.Client/LocalEmissionCapRepairs.cs";
    private const string Model = "ArenaMapPort.Client/LocalEmissionCapModel.cs";
    private const string Host = "ArenaMapPort.Client/EmissionCapRepairs.cs";

    private static string Text(string relative)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, relative);
            if (File.Exists(path)) return File.ReadAllText(path);
        }
        throw new FileNotFoundException(relative);
    }

    private static string Code(string relative) => Regex.Replace(Text(relative), @"//[^\n]*|/\*.*?\*/", "", RegexOptions.Singleline);

    private static string Between(string text, string start, string end)
    {
        int a = text.IndexOf(start, StringComparison.Ordinal);
        Assert.True(a >= 0, "missing: " + start);
        int b = text.IndexOf(end, a + start.Length, StringComparison.Ordinal);
        Assert.True(b > a, "missing end marker: " + end);
        return text.Substring(a, b - a);
    }

    [Fact]
    public void TheModelIsFreeOfUnityAndBepInEx() =>
        Assert.DoesNotMatch(@"\bUnityEngine\b|\bBepInEx\b|Plugin\.Log|DeveloperOptions", Code(Model));

    [Fact]
    public void NoSceneSearchAnywhereAndTheRendererWalkOnlyInTheResolution()
    {
        var code = Code(Glue);
        Assert.DoesNotMatch(@"FindObjectsOfType|FindObjectOfType|FindObjectsByType|Resources\.FindObjects|GameObject\.Find|FindWithTag|\.Find\(", code);
        Assert.Single(Regex.Matches(code, @"GetComponentsInChildren<"));
        Assert.Contains("GetComponentsInChildren<Renderer>(true)", Between(code, "internal static bool Resolve(", "static List<Transform> FindAtPath("));
        // every child of a name at every level, not the first
        Assert.Contains("foreach (Transform child in parent)", Between(code, "static List<Transform> FindAtPath(", "internal static void Apply("));
        Assert.DoesNotMatch(@"\.sharedMaterials\b|\.materials\b|\.material\b|new Material\(", code);
    }

    [Fact]
    public void NothingRunsPerFrame()
    {
        var code = Code(Glue);
        Assert.DoesNotMatch(@"\bvoid\s+(Update|LateUpdate|FixedUpdate|OnGUI)\s*\(", code);
        Assert.DoesNotMatch(@"StartCoroutine|IEnumerator|WaitForSeconds|onPreCull|MonoBehaviour|Camera\.", code);
    }

    [Fact]
    public void TheKeyIsBoundOnceThroughSettingsAndIsNotPublic()
    {
        var code = Code(Glue);
        Assert.Single(Regex.Matches(code, @"\.Bind\("));
        Assert.Contains("Plugin.Instance.Settings.Bind($\"Lighting ({map.Key})\", LocalEmissionCapModel.KeyName(group.Name), group.Cap,", code);
        Assert.Contains("new AcceptableValueRange<float>(0f, LocalEmissionCapModel.MaxCap)", code);
        Assert.DoesNotContain("Plugin.Instance.Config", code);
        Assert.Contains("entry.SettingChanged += (_, __) => OnGroupChanged(captured);", code);
        Assert.Contains("Reacts at once", Text(Glue));
        foreach (var file in new[] { "ArenaMapPort.Client/MapConfigVisibility.cs", "ArenaMapPort.Client/CompactConfiguration.cs" })
        {
            Assert.DoesNotContain("EmissionCap", Code(file));
            Assert.DoesNotContain("LocalEmissionCap", Code(file));
        }
    }

    [Fact]
    public void BlocksAreWrittenPerSlotAndClearedWithNullOnReleaseAndWhenLifted()
    {
        var code = Code(Glue);
        Assert.Contains("target.Renderer.SetPropertyBlock(Block, target.Slot);", code);
        Assert.DoesNotMatch(@"SetPropertyBlock\(Block\)", code);                       // never the whole-renderer form
        Assert.Equal(2, Regex.Matches(code, @"SetPropertyBlock\(null, target\.Slot\)").Count);   // lifted slot and ClearBlocksCounted
        var release = code.Substring(code.IndexOf("internal static void Release(", StringComparison.Ordinal));   // the last method of the file
        Assert.Contains("ClearBlocksCounted(", release);
        Assert.Contains("Targets.Clear();", release);
        Assert.Contains("_map = null;", release);
        // a foreign block is detected BEFORE the first write
        var resolve = Between(code, "internal static bool Resolve(", "static List<Transform> FindAtPath(");
        Assert.Contains("!ours.Contains(id) && renderer.HasPropertyBlock()", resolve);   // our own earlier renderers are not foreign on a retry
        Assert.Contains("return complete;", resolve);
        Assert.DoesNotContain("SetPropertyBlock", resolve);
    }

    [Fact]
    public void NothingThrowsOutOfAUnityCallbackAndOneTargetNeverSkipsTheOthers()
    {
        var code = Code(Glue);
        // Resolve, Apply, OnGroupChanged and Release each end in one catch (Exception e); the per-target try/catch of Apply and ClearBlocksCounted
        Assert.Equal(4, Regex.Matches(code, @"catch \(Exception e\)").Count);
        Assert.Equal(2, Regex.Matches(code, @"catch \(Exception\)").Count);
        Assert.DoesNotMatch(@"\bthrow\b", code);
        Assert.DoesNotContain("Plugin.Log.LogInfo", code);
    }

    [Fact]
    public void ThePluginInstallsTheLocalCapsDirectlyAfterTheEmissionCap()
    {
        var plugin = Text("ArenaMapPort.Client/Plugin.cs");
        int emission = plugin.IndexOf("EmissionCapRepairs.Install();", StringComparison.Ordinal);
        int local = plugin.IndexOf("LocalEmissionCapRepairs.Install();", StringComparison.Ordinal);
        Assert.True(emission > 0 && local > emission, "LocalEmissionCapRepairs.Install() follows EmissionCapRepairs.Install()");
        Assert.Single(Regex.Matches(plugin, @"LocalEmissionCapRepairs\.Install\(\)"));
        var between = plugin.Substring(emission, local - emission);
        Assert.DoesNotMatch(@"\.Install\(", between.Replace("EmissionCapRepairs.Install();", ""));   // nothing between the two calls
    }

    [Fact]
    public void TheEmissionPassHostsResolveApplyAndRelease()
    {
        var code = Code(Host);
        var pass = Between(code, "static void Pass(", "static int Scan(");
        // resolve inside the specular scope, once per raid, after the ledger applied
        var scope = Between(pass, "using (ReflectiveSpecularRepairs.Suspend(state.Map))", "catch (Exception e)");
        Assert.Contains("if (local && !state.LocalResolved)", scope);
        Assert.Contains("state.LocalResolved = LocalEmissionCapRepairs.Resolve(state.Map);", scope);   // latched only on a complete resolution, never before it ran
        Assert.DoesNotMatch(@"LocalResolved = true", scope);
        Assert.True(scope.IndexOf("state.Ledger.Apply(Surface, floor, cap)", StringComparison.Ordinal) < scope.IndexOf("LocalEmissionCapRepairs.Resolve", StringComparison.Ordinal));
        // a failed pass clears the blocks
        Assert.Contains("LocalEmissionCapRepairs.ClearBlocks(\"pass failed\");", pass);
        // apply after the scope, after every pass
        Assert.Contains("LocalEmissionCapRepairs.Apply(state.Map, reason);", pass);
        Assert.True(pass.IndexOf("LocalEmissionCapRepairs.Apply(", StringComparison.Ordinal) > pass.IndexOf("watch.Stop();", StringComparison.Ordinal));
        // the early return keeps a map with groups
        Assert.Contains("if (!on && state.Ledger.Count == 0 && !local)", pass);
        // release first
        var release = Between(code, "static void Release(string reason)", "static string F(");
        Assert.True(release.IndexOf("LocalEmissionCapRepairs.Release(reason);", StringComparison.Ordinal) >= 0
            && release.IndexOf("LocalEmissionCapRepairs.Release(reason);", StringComparison.Ordinal) < release.IndexOf("state.Ledger.Restore(Surface)", StringComparison.Ordinal));
    }
}
