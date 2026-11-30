#nullable disable
using System;
using System.Collections.Generic;
using System.Globalization;
using ArenaMapPort.Shared;

namespace ArenaMapPort.Client
{
    /// <summary>Why a slot got no override (or that it got one).</summary>
    internal enum LocalSlotOutcome
    {
        /// <summary>The slot is lowered: the block carries <see cref="LocalSlotDecision.Values"/>.</summary>
        Lowered = 0,
        /// <summary>The group's cap is 0 (off) or not usable: the objects follow the map's cap.</summary>
        Off = 1,
        /// <summary>Not an emissive material of a family the cap knows.</summary>
        NotEmissive = 2,
        /// <summary>An animated emissive shader (a picture, not a lamp): never touched.</summary>
        Animated = 3,
        /// <summary>The level is not positive or not finite: nothing to scale.</summary>
        NoLevel = 4,
        /// <summary>The level is at or below the group's cap (within <see cref="EmissionCapModel.CapTolerance"/>): the objects keep the map's value.</summary>
        AtOrBelowCap = 5,
    }

    /// <summary>The answer for one material slot: <see cref="Outcome"/> Lowered carries the family, the scale and the values the block must set.</summary>
    internal readonly struct LocalSlotDecision
    {
        internal readonly LocalSlotOutcome Outcome;
        internal readonly EmissionFamily Family;
        /// <summary>The slot's level now (max RGB for Color; power x visibility x colour peak for Power); 0 when unreadable.</summary>
        internal readonly float Level;
        /// <summary>The scale cap / level (1 unless Lowered).</summary>
        internal readonly float Scale;
        /// <summary>What the block carries (Lowered only): R, G, B, A for Color (alpha kept), Power for Power.</summary>
        internal readonly EmissionValues Values;

        internal LocalSlotDecision(LocalSlotOutcome outcome, EmissionFamily family, float level, float scale, EmissionValues values)
        {
            Outcome = outcome; Family = family; Level = level; Scale = scale; Values = values;
        }

        internal bool Lowered => Outcome == LocalSlotOutcome.Lowered;
    }

    /// <summary>Why a row picked no node.</summary>
    internal enum LocalNodePick
    {
        /// <summary>Exactly one candidate lies within the tolerance of the row's position.</summary>
        Found = 0,
        /// <summary>No object at the path, or none within the tolerance.</summary>
        None = 1,
        /// <summary>More than one candidate lies within the tolerance.</summary>
        Ambiguous = 2,
    }

    /// <summary>
    /// The Unity-free core of <c>LocalEmissionCapRepairs</c> (the glue): which node a descriptor row means among the objects that share its path, what a material
    /// slot's emission is capped to, the developer key's name and the log texts.
    ///
    /// The cap is a ceiling on the LEVEL of the slot as it stands (the units of <see cref="ArenaMapDescriptor.EmissionCap"/>, the functions of
    /// <see cref="EmissionCapModel"/>): a level at or below the group's cap is not touched, a higher one is scaled by cap / level, hue kept (Power family:
    /// <c>_EmissionPower</c> x scale; Color family: <c>_EmissionColor</c> RGB x scale, alpha kept). Because the slot's CURRENT values are read after the map's own cap and
    /// floor pass, the effective level is min(group cap, the map's level): the local cap only lowers.
    /// </summary>
    internal static class LocalEmissionCapModel
    {
        /// <summary>The largest cap the key accepts (the map-wide key's range).</summary>
        internal const float MaxCap = EmissionCapModel.MaxCap;

        /// <summary>The prefix of the developer key: <c>EmissionCap</c> + the group's name.</summary>
        internal const string KeyPrefix = "EmissionCap";

        /// <summary>The key the group's cap is bound under (section <c>Lighting (&lt;map key&gt;)</c>); empty for an invalid name.</summary>
        internal static string KeyName(string groupName) => IsValidName(groupName) ? KeyPrefix + groupName : string.Empty;

        /// <summary>Letters and digits only (ASCII), starts with a letter: the name is part of a config key.</summary>
        internal static bool IsValidName(string name)
        {
            if (string.IsNullOrEmpty(name) || !IsAsciiLetter(name[0])) return false;
            for (int i = 1; i < name.Length; i++)
            {
                if (!IsAsciiLetter(name[i]) && !(name[i] >= '0' && name[i] <= '9')) return false;
            }
            return true;
        }

        /// <summary>true for a usable group cap (finite, above 0, within the key's range).</summary>
        internal static bool IsValidCap(float cap) => !float.IsNaN(cap) && !float.IsInfinity(cap) && cap > 0f && cap <= MaxCap;

        static bool IsAsciiLetter(char c) => (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');

        /// <summary>
        /// The node a row means among the objects that stand at its path: the single candidate whose world position lies within
        /// <see cref="ArenaLocalEmissionObject.AtTolerance"/> of <paramref name="at"/> (x, y, z). <paramref name="candidates"/> holds one {x, y, z} per object.
        /// </summary>
        internal static LocalNodePick PickNode(IReadOnlyList<float[]> candidates, float[] at, out int index)
        {
            index = -1;
            if (candidates == null || at == null || at.Length != 3) return LocalNodePick.None;
            int hits = 0;
            for (int i = 0; i < candidates.Count; i++)
            {
                var c = candidates[i];
                if (c == null || c.Length != 3) continue;
                float dx = at[0] - c[0], dy = at[1] - c[1], dz = at[2] - c[2];
                if (dx * dx + dy * dy + dz * dz <= ArenaLocalEmissionObject.AtTolerance * ArenaLocalEmissionObject.AtTolerance)
                {
                    if (hits++ == 0) index = i;
                }
            }
            if (hits == 1) return LocalNodePick.Found;
            index = -1;
            return hits == 0 ? LocalNodePick.None : LocalNodePick.Ambiguous;
        }

        /// <summary>
        /// The decision for one slot. <paramref name="family"/> is <see cref="EmissionCapModel.Classify"/>'s answer for the material's real shader;
        /// <paramref name="current"/> holds what the material holds NOW (after the map's cap and floor); <paramref name="visibility"/> and <paramref name="colorPeak"/> are the
        /// Power family's factors (1 when the shader has none; ignored for Color).
        /// </summary>
        internal static LocalSlotDecision Decide(string shaderName, EmissionFamily family, EmissionValues current, float visibility, float colorPeak, float groupCap)
        {
            if (family == EmissionFamily.None) return Refuse(LocalSlotOutcome.NotEmissive, family, 0f);
            if (!EmissionCapModel.Liftable(shaderName)) return Refuse(LocalSlotOutcome.Animated, family, 0f);
            float level = family == EmissionFamily.Color
                ? EmissionCapModel.ColorLevel(current.R, current.G, current.B)
                : EmissionCapModel.PowerLevel(current.Power, visibility, colorPeak);
            if (!IsValidCap(groupCap)) return Refuse(LocalSlotOutcome.Off, family, level);
            if (!(level > 0f)) return Refuse(LocalSlotOutcome.NoLevel, family, level);
            float scale = EmissionCapModel.DesiredScale(level, groupCap);
            if (scale >= 1f) return Refuse(LocalSlotOutcome.AtOrBelowCap, family, level);
            var values = family == EmissionFamily.Color
                ? new EmissionValues(current.R * scale, current.G * scale, current.B * scale, current.A, 0f)
                : new EmissionValues(0f, 0f, 0f, 0f, current.Power * scale);
            return new LocalSlotDecision(LocalSlotOutcome.Lowered, family, level, scale, values);
        }

        static LocalSlotDecision Refuse(LocalSlotOutcome outcome, EmissionFamily family, float level) =>
            new LocalSlotDecision(outcome, family, level, 1f, default(EmissionValues));

        // ---- log texts (Debug unless noted; tag [EmissionCap]) ----

        internal static string F(float value) => value.ToString("0.00", CultureInfo.InvariantCulture);

        /// <summary>The line of one group after a resolution or an apply.</summary>
        internal static string AppliedLine(string mapKey, string group, float cap, int objectsResolved, int objectsTotal, int renderers, int slots,
            int lowered, float largestLevel, int foreign, string reason) =>
            $"[EmissionCap] map={mapKey} local cap '{group}' {F(cap)}: objects={objectsResolved}/{objectsTotal} renderers={renderers} slots={slots} lowered={lowered}" +
            (lowered > 0 ? $" (level {F(largestLevel)} -> {F(cap)})" : "") + $" foreign={foreign} ({reason})";

        /// <summary>The Warning of one group's unresolved rows (one per group and raid).</summary>
        internal static string UnresolvedWarning(string mapKey, string group, string rows) =>
            $"[EmissionCap] map={mapKey} local cap '{group}': {rows}; those objects keep the map's emission";

        /// <summary>One row's refusal, for <see cref="UnresolvedWarning"/>.</summary>
        internal static string RowText(int row, string scene, string path, float[] at, string cause) =>
            $"row {row} '{scene}:{path}' at ({F(at[0])}, {F(at[1])}, {F(at[2])}) {cause}";

        /// <summary>The Warning for renderers that carry a property block of someone else (one per group and raid).</summary>
        internal static string ForeignWarning(string mapKey, string group, int renderers) =>
            $"[EmissionCap] map={mapKey} local cap '{group}': {renderers} renderer(s) already carry a property block and are left alone";

        internal static string ReleasedLine(string mapKey, int cleared, int gone, int failed) =>
            $"[EmissionCap] map={mapKey} local caps released: cleared {cleared} block(s), {gone} renderer(s) already gone, {failed} failed";

        /// <summary>The cause text of a refused row; <paramref name="atPath"/> is how many objects stand at the path.</summary>
        internal static string Cause(LocalNodePick pick, int atPath) =>
            pick == LocalNodePick.Ambiguous ? "is ambiguous (more than one object within the tolerance)"
            : atPath == 0 ? "found no object at the path"
            : "found no object within " + ArenaLocalEmissionObject.AtTolerance.ToString("0.00", CultureInfo.InvariantCulture) + " m (" + atPath + " at the path)";
    }
}
