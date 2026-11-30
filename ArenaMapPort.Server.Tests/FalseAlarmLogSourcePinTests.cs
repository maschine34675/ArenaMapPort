using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins for the 1.0.0 false-alarm fixes: log lines that a clean install hit by design (the Cam2 fallback camera has no EyeBurn, GrenadeFlash, BloodOnScreen or FastBlur,
/// Books and CardBoard have no impact SoundBank, a LightingLab scan can match nothing) are Debug, a real fault stays a Warning.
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
    [InlineData("flashbang eye-burn overlay skipped")]
    [InlineData("stun-grenade screen flash skipped")]
    [InlineData("bleeding screen overlay skipped")]
    public void TheThreeSkipLinesAreTaggedDebug(string text)
    {
        var code = Code(Effects);
        Assert.Contains("Plugin.Log.LogDebug(\"[RaidFix] " + text, code);
        Assert.DoesNotMatch(@"LogWarning\(\s*""(Flashbang|Stun-grenade|Bleeding)", code);
    }

    [Fact]
    public void TheFinalizerKeepsBothBranchesAndDecidesOnTheDesignedState()
    {
        var code = Code(Effects);
        var fin = Between(code, "internal static Exception Finalizer(", "static bool CameraLacksHitEffects");
        Assert.Contains("Exception __exception, EffectsController __instance", fin);
        Assert.Contains("__exception is NullReferenceException && CameraLacksHitEffects(__instance)", fin);
        Assert.Contains("LogDebug(\"[RaidFix] EffectsController.OnPlayerDamaged", fin);
        Assert.Contains("LogWarning(\"[RaidFix] EffectsController.OnPlayerDamaged threw", fin);
        Assert.True(fin.IndexOf("LogDebug", StringComparison.Ordinal) < fin.IndexOf("LogWarning", StringComparison.Ordinal));
        Assert.Contains("return null; // swallow", Text(Effects));
        // a failing check keeps the Warning
        var check = Between(code, "static bool CameraLacksHitEffects", "internal static class DeathScreenEffectsGuard");
        Assert.Contains("catch", check);
        Assert.Contains("return false;", check);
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
