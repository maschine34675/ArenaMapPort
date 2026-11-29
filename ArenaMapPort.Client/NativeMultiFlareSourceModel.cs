using System;
using System.Collections.Generic;

namespace ArenaMapPort.Client
{
    /// <summary>A world position without a Unity reference, so the binding rule can be unit-tested.</summary>
    internal readonly struct FlarePoint
    {
        internal readonly float X, Y, Z;
        internal FlarePoint(float x, float y, float z) { X = x; Y = y; Z = z; }

        internal bool IsFinite => !(float.IsNaN(X) || float.IsInfinity(X) || float.IsNaN(Y) || float.IsInfinity(Y) || float.IsNaN(Z) || float.IsInfinity(Z));

        internal float DistanceTo(FlarePoint o)
        {
            float dx = X - o.X, dy = Y - o.Y, dz = Z - o.Z;
            return (float)Math.Sqrt(dx * dx + dy * dy + dz * dz);
        }
    }

    internal enum FlareSourceOutcome
    {
        /// <summary>One candidate within the tolerance was chosen (<see cref="FlareSourceChoice.Index"/>).</summary>
        Bound,
        /// <summary>The path names no scene object. Legal: the lamp then follows nothing (as before this model).</summary>
        NoCandidate,
        /// <summary>The path names exactly one object and it is not where the package says: the package and the scene disagree. The caller stops the map's flares.</summary>
        StrictMismatch,
        /// <summary>The path is repeated and no free candidate lies within the tolerance. The caller leaves the lamp unbound and counts it.</summary>
        RepeatedNoMatch,
        /// <summary>The expected position is not finite: the package is corrupt. The caller stops the map's flares.</summary>
        InvalidExpected,
    }

    internal readonly struct FlareSourceChoice
    {
        internal readonly FlareSourceOutcome Outcome;
        internal readonly int Index;
        internal FlareSourceChoice(FlareSourceOutcome outcome, int index) { Outcome = outcome; Index = index; }
        internal bool IsBound => Outcome == FlareSourceOutcome.Bound;
    }

    /// <summary>
    /// The Unity-free rule that binds one package light to the scene object it was exported from
    /// (<see cref="NativeMultiFlare"/>). The package gives a hierarchy path and the light's world position; Arena's
    /// Prison light scene repeats sibling names (94 active lights, 50 distinct paths, three of them repeated by 47
    /// lights), so the first child of each name is not necessarily the right object. The caller collects every object
    /// the path can name (at each level every child of that name); this rule picks the one that lies within
    /// <see cref="Tolerance"/> of the package position and has not been taken by another light.
    /// A path with exactly one candidate keeps the strict rule of the earlier code (a mismatch is an error); a repeated
    /// path with no free candidate in range is a soft result, because a flare without a bound source is a legal state
    /// (it follows no activeInHierarchy and stays lit). Host-run pending.
    /// </summary>
    internal static class NativeMultiFlareSourceModel
    {
        /// <summary>Metres; the earlier code's `Vector3.Distance(...) &lt; .02f`, strictly less.</summary>
        internal const float Tolerance = .02f;

        /// <param name="candidates">World positions of every object the path can name, in a stable order.</param>
        /// <param name="expected">The package light's world position (the proxy chain's end).</param>
        /// <param name="taken">Indices of candidates that another light already bound; null for none.</param>
        internal static FlareSourceChoice Choose(IReadOnlyList<FlarePoint> candidates, FlarePoint expected, ICollection<int> taken, float tolerance = Tolerance)
        {
            if (candidates == null || candidates.Count == 0) return new FlareSourceChoice(FlareSourceOutcome.NoCandidate, -1);
            if (!expected.IsFinite) return new FlareSourceChoice(FlareSourceOutcome.InvalidExpected, -1);
            int best = -1;
            float bestDistance = float.MaxValue;
            for (int i = 0; i < candidates.Count; i++)
            {
                if (taken != null && taken.Contains(i)) continue;
                float d = candidates[i].DistanceTo(expected);
                if (!(d < tolerance)) continue; // false for NaN and for exactly the tolerance
                if (d < bestDistance) { best = i; bestDistance = d; }
            }
            if (best >= 0) return new FlareSourceChoice(FlareSourceOutcome.Bound, best);
            return new FlareSourceChoice(candidates.Count == 1 && (taken == null || !taken.Contains(0))
                ? FlareSourceOutcome.StrictMismatch : FlareSourceOutcome.RepeatedNoMatch, -1);
        }

        /// <summary>The Warning for the lamps that stayed unbound; one per map, never one per light.</summary>
        internal static string UnboundWarning(string mapKey, int unbound, int repeatedPathLights)
        {
            return "[MultiFlare] " + mapKey + ": " + unbound + " of " + repeatedPathLights + " lamps with a repeated scene path found no scene object at their position; " +
                "their flares stay lit and do not follow the lamp being switched off";
        }
    }
}
