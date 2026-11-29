using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// Unity-free core of NativeDecalRepairs' teardown (docs/progress/native-decals.md, 2026-11-29).
    /// Releases a set of captured native wrappers (CommandBuffers) one by one, each exactly once: a
    /// wrapper that is already released (EFT's StaticDeferredDecalDrawInstance.UpdateBuffers disposes
    /// and replaces its draw CommandBuffer on every EFT UpdateInstancesBuffers call) is skipped and
    /// counted, one failing item never skips the rest, and nothing is thrown. The caller supplies the
    /// two Unity-side decisions: whether a wrapper is already released, and which failure from the
    /// release call means "already released" (Unity's ArgumentNullException for _unity_self).
    /// </summary>
    internal static class NativeDecalRelease
    {
        internal readonly struct Result
        {
            internal Result(int released, int alreadyReleased, int failed, Exception firstFailure)
            {
                Released = released;
                AlreadyReleased = alreadyReleased;
                Failed = failed;
                FirstFailure = firstFailure;
            }

            internal int Released { get; }
            /// <summary>Skipped by the pre-check or answered with the "already released" failure.</summary>
            internal int AlreadyReleased { get; }
            /// <summary>Any other failure; each of these is a real defect and is reported.</summary>
            internal int Failed { get; }
            internal Exception FirstFailure { get; }
            internal int Total => Released + AlreadyReleased + Failed;
        }

        sealed class ReferenceComparer<T> : IEqualityComparer<T> where T : class
        {
            public bool Equals(T x, T y) => ReferenceEquals(x, y);
            public int GetHashCode(T obj) => RuntimeHelpers.GetHashCode(obj);
        }

        /// <summary>Releases every distinct (by reference) non-null item once. Never throws.</summary>
        /// <param name="isAlreadyReleased">Pre-check; may be null; an exception from it counts as "unknown".</param>
        /// <param name="release">The release call.</param>
        /// <param name="isAlreadyReleasedFailure">Classifies a failure of <paramref name="release"/>; may be null.</param>
        internal static Result ReleaseAll<T>(IEnumerable<T> items, Func<T, bool> isAlreadyReleased,
            Action<T> release, Func<Exception, bool> isAlreadyReleasedFailure) where T : class
        {
            int released = 0, already = 0, failed = 0;
            Exception first = null;
            if (items == null || release == null) return new Result(0, 0, 0, null);
            T[] snapshot;
            try { snapshot = new List<T>(items).ToArray(); }
            catch (Exception ex) { return new Result(0, 0, 1, ex); }
            var seen = new HashSet<T>(new ReferenceComparer<T>());
            foreach (var item in snapshot)
            {
                if (item == null || !seen.Add(item)) continue;
                bool known = false;
                if (isAlreadyReleased != null)
                {
                    try { known = isAlreadyReleased(item); }
                    catch { known = false; }
                }
                if (known) { already++; continue; }
                try
                {
                    release(item);
                    released++;
                }
                catch (Exception ex)
                {
                    bool benign = false;
                    if (isAlreadyReleasedFailure != null)
                    {
                        try { benign = isAlreadyReleasedFailure(ex); }
                        catch { benign = false; }
                    }
                    if (benign) already++;
                    else
                    {
                        failed++;
                        if (first == null) first = ex;
                    }
                }
            }
            return new Result(released, already, failed, first);
        }

        /// <summary>The closing Debug line of a teardown, kept in one place so the tests pin it.</summary>
        internal static string ClosingLine(string mapKey, int materials, Result buffers)
        {
            return "[NativeDecals] map=" + mapKey + " renderer removed; released " + materials +
                " material(s), " + buffers.Released + " command buffer(s) and native callbacks" +
                " (" + buffers.AlreadyReleased + " command buffer(s) already released by EFT, " +
                buffers.Failed + " failed)";
        }
    }
}
