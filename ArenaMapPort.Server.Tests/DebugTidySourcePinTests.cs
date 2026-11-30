using System.Text.RegularExpressions;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// Source pins for the debug tidy of the final audit (2026-11-30): the per-object list of BallisticTwinRepairs is a developer
/// diagnostic, SainLocationShim warns once about a throwing setter, the Equator neon runner builds its "inactive" state string
/// only when its inputs changed, and the saved test weather counts only in developer mode.
/// </summary>
public sealed class DebugTidySourcePinTests
{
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
    public void TheBallisticTwinPathListIsADeveloperDiagnosticAndTheCountsLineStays()
    {
        var code = Code("ArenaMapPort.Client/BallisticTwinRepairs.cs");
        Assert.Contains("if (added <= 40 && DeveloperOptions.Enabled)", code);
        Assert.Single(Regex.Matches(code, @"names\.Append\("));
        Assert.Contains("ballistic twins: added {added} HighPolyCollider twin(s)", code);
    }

    [Fact]
    public void TheSainSetterFailureWarnsOnceAndStillLetsSainRunItsOwnLookup()
    {
        var code = Code("ArenaMapPort.Client/SainLocationShim.cs");
        var catchBlock = Between(code, "catch (Exception e)", "if (_loggedForMap != map.Key)");
        Assert.Contains("if (!_setterFailureLogged)", catchBlock);
        Assert.True(catchBlock.IndexOf("_setterFailureLogged = true;", StringComparison.Ordinal)
            < catchBlock.IndexOf("LogWarning(", StringComparison.Ordinal), "latch before the Warning");
        Assert.Contains("return true;", catchBlock);
        Assert.Single(Regex.Matches(code, @"LogWarning\(\$""\[SAIN\] could not set SAIN's location"));
    }

    [Fact]
    public void TheNeonRunnerBuildsItsInactiveStateOnlyWhenTheInputsChanged()
    {
        var code = Code("ArenaMapPort.Client/EquatorNightNeon.cs");
        var inactive = Between(code, "if (!IsActive)", "if (_failed)");
        Assert.Contains("if (!_inactiveKeyValid || inactiveEnabled != _inactiveEnabled || inactiveHour != _inactiveHour)", inactive);
        Assert.Contains("LogState($\"inactive enabled={inactiveEnabled} hour={inactiveHour?.ToString() ?? \"unknown\"}\")", inactive);
        // the string is only built inside the guard
        Assert.True(inactive.IndexOf("if (!_inactiveKeyValid", StringComparison.Ordinal)
            < inactive.IndexOf("LogState($\"inactive", StringComparison.Ordinal));
        // any other logged state makes the next inactive line due again
        Assert.Contains("_inactiveKeyValid = false;", Between(code, "void LogState(string state)", "internal void Stop("));
    }

    [Fact]
    public void TheSavedTestWeatherCountsOnlyInDeveloperModeAtTheUseSite()
    {
        var code = Code("ArenaMapPort.Client/WeatherTestOverride.cs");
        Assert.Contains("internal static TestWeather Mode => _mode != null ? _mode.Value : TestWeather.Server;", code);
        var use = Between(code, "internal static TestWeather ModeForSelection(", "internal static void Install()");
        Assert.Contains("? TestWeather.Rain : DeveloperOptions.Enabled ? Mode : TestWeather.Server;", use);
        Assert.DoesNotMatch(@": Mode;", use);
    }
}
