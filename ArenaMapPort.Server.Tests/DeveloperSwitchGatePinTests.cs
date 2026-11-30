#nullable disable
using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins (final audit, 2026-11-30): developer A/B and experiment switches count only with DeveloperOptions.Enabled, so an archived key of a developer's
/// config never acts in a player's game. Decals/HideProjectorDecals (DecalRepairs) and the RainCoverLab keys DrawTransform and CoverAll (RainCoverRepairs, one helper each,
/// used at every read).
/// </summary>
public sealed class DeveloperSwitchGatePinTests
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

    [Fact]
    public void TheDecalSweepAndItsPropertyNeedDeveloperMode()
    {
        string src = Source("DecalRepairs.cs");
        Assert.Contains("internal static bool Enabled => DeveloperOptions.Enabled && _enabled != null && _enabled.Value;", src);
        int run = src.IndexOf("static void RunPass()", StringComparison.Ordinal);
        Assert.True(run >= 0);
        string early = src.Substring(run, Math.Min(300, src.Length - run));
        Assert.Contains("if (!DeveloperOptions.Enabled || _enabled == null || !_enabled.Value)", early);
        // no other read of the entry
        Assert.Equal(2, Regex.Matches(src, @"_enabled\.Value").Count);
    }

    [Fact]
    public void TheRainCoverLabKeysAreReadOnlyThroughTheTwoHelpers()
    {
        string src = Source("RainCoverRepairs.cs");
        string helpers = Regex.Match(src, @"static DrawTransformMode LabDrawTransform\(.*?static bool LabCoverAll\([^;]*;", RegexOptions.Singleline).Value;
        Assert.False(string.IsNullOrEmpty(helpers), "the two helpers must exist");
        Assert.Contains("DeveloperOptions.Enabled && _labConfigs.TryGetValue(mapKey, out var lab) ? lab.DrawTransform.Value : DrawTransformMode.None", helpers);
        Assert.Contains("DeveloperOptions.Enabled && _labConfigs.TryGetValue(mapKey, out var lab) && lab.CoverAll.Value", helpers);
        // outside the helpers nothing reads either entry's value
        string rest = src.Replace(helpers, string.Empty);
        Assert.DoesNotContain("DrawTransform.Value", rest);
        Assert.DoesNotContain("CoverAll.Value", rest);
        // the three former read sites use the helpers
        Assert.Equal(2, Regex.Matches(src, @"LabDrawTransform\(map\.Key\)").Count);
        Assert.Equal(3, Regex.Matches(src, @"LabCoverAll\(map\.Key\)").Count);
    }
}
