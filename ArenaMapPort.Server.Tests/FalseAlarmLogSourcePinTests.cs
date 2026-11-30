using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins for the 1.0.0 log tidy: lines for a known, documented gap (Books and CardBoard have no impact SoundBank; a LightingLab scan can match nothing) are
/// Debug, a real fault stays a Warning. The four EffectsControllerRepairs lines are NOT such a gap and stay Warnings: the ported maps' camera is the donor
/// camera, which carries FastBlur, BloodOnScreen, GrenadeFlashScreenEffect and EyeBurn (host log of 2026-11-30, the camera's component list), so those guards
/// fire only when that camera is missing, which is a degraded state. The audit of 2026-11-30 had read them as false alarms from the file's older comments;
/// the first host run with a hit showed no such line, and the change was taken back before the release.
/// </summary>
public sealed class FalseAlarmLogSourcePinTests
{
    private const string Effects = "ArenaMapPort.Client/EffectsControllerRepairs.cs";
    private const string Physics = "ArenaMapPort.Client/PhysicsPropSoundRepairs.cs";
    private const string Lab = "ArenaMapPort.Client/LightingLab.cs";

    private static string Text(string relative)
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var path = Path.Combine(dir.FullName, relative);
            if (File.Exists(path)) return File.ReadAllText(path);
        }
        throw new FileNotFoundException(relative);
    }

    private static string Code(string relative) => Regex.Replace(Text(relative), @"//[^\r\n]*|/\*.*?\*/", "", RegexOptions.Singleline);

    private static string Between(string text, string start, string end)
    {
        int a = text.IndexOf(start, StringComparison.Ordinal);
        Assert.True(a >= 0, "missing: " + start);
        int b = text.IndexOf(end, a + start.Length, StringComparison.Ordinal);
        Assert.True(b > a, "missing end marker: " + end);
        return text.Substring(a, b - a);
    }

    [Theory]
    [InlineData("Flashbang eye-burn overlay is unavailable")]
    [InlineData("Stun-grenade screen flash is unavailable")]
    [InlineData("Bleeding screen overlay is unavailable")]
    public void TheMissingOverlayLinesStayWarnings(string text)
    {
        // The donor camera carries these overlays; a camera without them is a degraded state and keeps its once-per-process Warning.
        var code = Code(Effects);
        Assert.Contains("Plugin.Log.LogWarning(\"" + text, code);
        Assert.DoesNotContain("LogDebug(\"[RaidFix] " + char.ToLowerInvariant(text[0]) + text.Substring(1), code);
    }

    [Fact]
    public void ThePlayerDamagedFinalizerWarnsOnceAndSwallows()
    {
        var code = Code(Effects);
        var fin = Between(code, "internal static Exception Finalizer(Exception __exception)", "internal static class DeathScreenEffectsGuard");
        Assert.Contains("LogWarning(", fin);
        Assert.DoesNotContain("LogDebug(", fin);
        Assert.Contains("_playerDamagedLogged = true;", fin);
        Assert.Contains("return null; // swallow", Text(Effects));
    }

    [Fact]
    public void ThePhysicsPropWarningStaysOnlyForTheSetupFailure()
    {
        var code = Code(Physics);
        Assert.Matches(@"ReportOnce\(__instance, ""SetupSoundBank threw ""[^;]*, true\);", code);
        Assert.Matches(@"ReportOnce\(__instance, ""WeaponSounds has no impact SoundBank.*, false\);", code);
        Assert.Single(Regex.Matches(code, "LogWarning"));
        Assert.Contains("if (warn) Plugin.Log.LogWarning(line);", code);
        Assert.Contains("else Plugin.Log.LogDebug(line);", code);
    }

    [Fact]
    public void TheLightingLabEmptyScanLineIsDebug()
    {
        var code = Code(Lab);
        Assert.Contains("Plugin.Log.LogDebug(\"[LightingLab] E: 0 material(s) matched", code);
        Assert.DoesNotContain("LogWarning(\"[LightingLab] E: 0 material", code);
    }
}
