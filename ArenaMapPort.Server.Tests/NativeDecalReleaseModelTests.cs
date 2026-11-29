#nullable disable
using System.Text.RegularExpressions;
using ArenaMapPort.Client;
using Xunit;

namespace ArenaMapPort.Server.Tests;

/// <summary>
/// NativeDecalRepairs' teardown (docs/progress/native-decals.md, 2026-11-29): every captured wrapper is released once, an
/// already released one is skipped and counted, nothing throws, one failure never skips the rest. The source pins keep the
/// bare dispose loop out of the repair.
/// </summary>
public sealed class NativeDecalReleaseModelTests
{
    sealed class Buf
    {
        public bool Released;
        public int Calls;
        public string Name;
    }

    static void Dispose(Buf b)
    {
        b.Calls++;
        if (b.Released) throw new ArgumentNullException("_unity_self");
        b.Released = true;
    }

    [Fact]
    public void EachBufferIsReleasedOnce()
    {
        var items = new[] { new Buf(), new Buf(), new Buf() };
        var r = NativeDecalRelease.ReleaseAll(items, b => b.Released, Dispose, ex => ex is ArgumentNullException);
        Assert.Equal(3, r.Released);
        Assert.Equal(0, r.AlreadyReleased);
        Assert.Equal(0, r.Failed);
        Assert.All(items, b => Assert.Equal(1, b.Calls));
    }

    [Fact]
    public void AnAlreadyReleasedBufferIsSkippedAndCountedAndTheRestStillRelease()
    {
        var stale = new Buf { Released = true };
        var items = new[] { new Buf(), stale, new Buf(), new Buf { Released = true }, new Buf() };
        var r = NativeDecalRelease.ReleaseAll(items, b => b.Released, Dispose, ex => ex is ArgumentNullException);
        Assert.Equal(3, r.Released);
        Assert.Equal(2, r.AlreadyReleased);
        Assert.Equal(0, r.Failed);
        Assert.Equal(0, stale.Calls);
        Assert.All(items, b => Assert.True(b.Released));
    }

    [Fact]
    public void TheCatchIsTheNetWhenThePreCheckCannotTell()
    {
        var items = new[] { new Buf { Released = true }, new Buf(), new Buf { Released = true }, new Buf() };
        var r = NativeDecalRelease.ReleaseAll(items, null, Dispose, ex => ex is ArgumentNullException);
        Assert.Equal(2, r.Released);
        Assert.Equal(2, r.AlreadyReleased);
        Assert.Equal(0, r.Failed);
        Assert.Equal(4, r.Total);
    }

    [Fact]
    public void AThrowingPreCheckIsTreatedAsUnknown()
    {
        var items = new[] { new Buf(), new Buf() };
        var r = NativeDecalRelease.ReleaseAll(items, b => throw new InvalidOperationException(), Dispose, null);
        Assert.Equal(2, r.Released);
    }

    [Fact]
    public void AnotherFailureIsCountedKeptAndNeverSkipsTheRest()
    {
        var items = new[] { new Buf(), new Buf { Name = "bad" }, new Buf() };
        var boom = new InvalidOperationException("boom");
        var r = NativeDecalRelease.ReleaseAll(items, null, b => { if (b.Name == "bad") throw boom; Dispose(b); }, ex => ex is ArgumentNullException);
        Assert.Equal(2, r.Released);
        Assert.Equal(1, r.Failed);
        Assert.Same(boom, r.FirstFailure);
        Assert.True(items[2].Released);
    }

    [Fact]
    public void AThrowingClassifierCountsAsAFailureNotAnEscape()
    {
        var items = new[] { new Buf { Released = true } };
        var r = NativeDecalRelease.ReleaseAll(items, null, Dispose, ex => throw new InvalidOperationException());
        Assert.Equal(1, r.Failed);
    }

    [Fact]
    public void ADuplicateReferenceIsReleasedOnlyOnce()
    {
        var b = new Buf();
        var r = NativeDecalRelease.ReleaseAll(new[] { b, b, b }, x => x.Released, Dispose, ex => ex is ArgumentNullException);
        Assert.Equal(1, r.Released);
        Assert.Equal(1, b.Calls);
    }

    [Fact]
    public void ReleasingMayChangeTheSourceCollection()
    {
        var set = new HashSet<Buf> { new Buf(), new Buf() };
        var r = NativeDecalRelease.ReleaseAll(set, null, b => { Dispose(b); set.Clear(); }, null);
        Assert.Equal(2, r.Released);
    }

    [Fact]
    public void NullInputsNeverThrow()
    {
        Assert.Equal(0, NativeDecalRelease.ReleaseAll<Buf>(null, null, Dispose, null).Total);
        Assert.Equal(0, NativeDecalRelease.ReleaseAll(new Buf[] { null }, null, Dispose, null).Total);
        Assert.Equal(0, NativeDecalRelease.ReleaseAll(new[] { new Buf() }, null, null, null).Total);
        var fault = NativeDecalRelease.ReleaseAll(Faulty(), null, Dispose, null);
        Assert.Equal(1, fault.Failed);
    }

    static IEnumerable<Buf> Faulty()
    {
        yield return new Buf();
        throw new InvalidOperationException("enumeration");
    }

    [Fact]
    public void TheClosingLineAlwaysCountsBothKinds()
    {
        var r = NativeDecalRelease.ReleaseAll(new[] { new Buf(), new Buf { Released = true } }, b => b.Released, Dispose, null);
        Assert.Equal("[NativeDecals] map=arena_yard renderer removed; released 35 material(s), 1 command buffer(s) and native callbacks" +
            " (1 command buffer(s) already released by EFT, 0 failed)", NativeDecalRelease.ClosingLine("arena_yard", 35, r));
    }

    // ---- source pins -------------------------------------------------------------------------------------------------

    static string Source()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            string path = Path.Combine(dir.FullName, "ArenaMapPort.Client", "NativeDecalRepairs.cs");
            if (File.Exists(path)) return File.ReadAllText(path).Replace("\r\n", "\n");
        }
        throw new FileNotFoundException("NativeDecalRepairs.cs");
    }

    static string Body(string source, string signature)
    {
        int start = source.IndexOf(signature, StringComparison.Ordinal);
        Assert.True(start >= 0, signature);
        int next = Regex.Match(source.Substring(start + signature.Length), @"\n            (static|void|internal|///)").Index;
        return source.Substring(start, next + signature.Length);
    }

    [Fact]
    public void StopRendererAndOnDestroyHaveTheFinallyAndNoBareDisposeLoop()
    {
        string src = Source();
        string stop = Body(src, "void StopRenderer()");
        Assert.Contains("finally", stop);
        Assert.Matches(@"finally\s*\{[^}]*_materials\.Clear\(\);[^}]*_buffers\.Clear\(\);", stop);
        Assert.DoesNotContain("foreach (var buffer in _buffers)", src);
        Assert.DoesNotContain("buffer.Dispose()", src);
        Assert.Matches(@"NativeDecalRelease\.ReleaseAll\(_buffers,\s*IsBufferReleased,\s*b => b\.Dispose\(\),\s*ex => ex is ArgumentNullException\)", stop);
        string probe = Body(src, "static bool IsBufferReleased(CommandBuffer buffer)");
        Assert.Contains("if (BufferPtrField == null) return false;", probe);
        Assert.Contains("BufferPtrField.GetValue(buffer)", probe);
        Assert.Contains("IntPtr.Zero", probe);
        string destroy = Body(src, "void OnDestroy()");
        Assert.Contains("finally", destroy);
        Assert.Matches(@"finally\s*\{\s*if \(_runner == this\) _runner = null;", destroy);
    }

    [Fact]
    public void TheBufferPointerIsBoundOnceAndTheRendererStaysUnique()
    {
        string src = Source();
        Assert.Single(Regex.Matches(src, @"static readonly FieldInfo BufferPtrField"));
        Assert.Contains("Another native decal renderer already exists", src);
        Assert.Contains("class BeforeUnload", src);
    }
}
