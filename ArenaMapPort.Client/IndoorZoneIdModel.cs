using System;

namespace ArenaMapPort.Client
{
    /// <summary>One indoor zone's world box (min and max per axis). Unity-free copy of <c>IndoorTrigger.Bounds</c>.</summary>
    internal readonly struct IndoorZoneBox
    {
        internal readonly float MinX, MinY, MinZ, MaxX, MaxY, MaxZ;

        internal IndoorZoneBox(float minX, float minY, float minZ, float maxX, float maxY, float maxZ)
        {
            MinX = minX; MinY = minY; MinZ = minZ;
            MaxX = maxX; MaxY = maxY; MaxZ = maxZ;
        }

        /// <summary>False for a NaN or infinite coordinate or a min above its max: such a box is never merged.</summary>
        internal bool IsUsable =>
            IsFinite(MinX) && IsFinite(MinY) && IsFinite(MinZ) && IsFinite(MaxX) && IsFinite(MaxY) && IsFinite(MaxZ) &&
            MinX <= MaxX && MinY <= MaxY && MinZ <= MaxZ;

        static bool IsFinite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    internal enum IndoorZoneOutcome
    {
        /// <summary>The map has no indoor zone.</summary>
        NoZones,
        /// <summary>At least one zone carries a non-zero number: the map stays exactly as Arena authored it.</summary>
        ArenaNumbered,
        /// <summary>Arena numbers no zone: the plan gives each building group a number.</summary>
        Assigned,
    }

    /// <summary>The result of <see cref="IndoorZoneIdModel.Plan"/>: the new number of every zone in input order.</summary>
    internal sealed class IndoorZonePlan
    {
        internal IndoorZoneOutcome Outcome;
        /// <summary>One entry per input zone; the unchanged input numbers unless <see cref="Outcome"/> is Assigned.</summary>
        internal int[] Ids;
        internal int GroupCount;
        /// <summary>How many zones carry a non-zero number in Arena's data.</summary>
        internal int ArenaNumberedCount;
    }

    /// <summary>
    /// The rules behind <c>IndoorZoneIdRepairs</c> (release 1.0.1, "indoor zone numbers"). Unity-free, linked into the tests.
    ///
    /// Vanilla: EFT's <c>IndoorTrigger</c> carries an <c>AreaAutoId</c>, and <c>AIData.EnvironmentId</c> of every player and bot is set to
    /// the number of the trigger it stands in (0 outdoors); <c>AIData.IsInside</c> is "number above 0". The winter-event frostbite and AI mods
    /// read it that way. The ported scenes carry Arena's own numbers, and on five maps (Fort, Iceberg, Bowl, Block, Chop Shop) Arena
    /// numbers no zone, so every room reads as outdoors there.
    ///
    /// Rule: no zone, nothing to do; ANY zone with a non-zero number, the map stays as Arena authored it (Equator, Bay5, Air Pit,
    /// Skybridge); otherwise zones at most <see cref="MergeGap"/> metres apart on EVERY axis (touching or overlapping: gap 0), transitively,
    /// form one building group, groups are ordered by their lowest zone index and numbered <see cref="FirstId"/> upward.
    ///
    /// Why groups and not one number per zone: the game writes the number only on an outdoors/indoors change
    /// (<c>EnvironmentManager.SetTriggerForPlayer</c> returns early when the type did not change), so a direct move from one zone into its
    /// neighbour keeps the first number, and adjoining zones must therefore share one. Why not one number per map: mods compare the numbers of a
    /// listener and a sound (same number = same building), so separate buildings need separate numbers.
    /// </summary>
    internal static class IndoorZoneIdModel
    {
        internal const float MergeGap = 2.0f;
        internal const int FirstId = 1;
        internal const string Tag = "[IndoorZones]";

        /// <summary>Plans the numbers; <paramref name="boxes"/> and <paramref name="currentIds"/> have the same length.</summary>
        internal static IndoorZonePlan Plan(IndoorZoneBox[] boxes, int[] currentIds)
        {
            if (boxes == null) throw new ArgumentNullException(nameof(boxes));
            if (currentIds == null || currentIds.Length != boxes.Length)
                throw new ArgumentException("one current id per box is required", nameof(currentIds));

            int n = boxes.Length;
            var plan = new IndoorZonePlan { Ids = (int[])currentIds.Clone() };
            if (n == 0)
            {
                plan.Outcome = IndoorZoneOutcome.NoZones;
                return plan;
            }

            for (int i = 0; i < n; i++)
                if (currentIds[i] != 0) plan.ArenaNumberedCount++;
            if (plan.ArenaNumberedCount > 0)
            {
                plan.Outcome = IndoorZoneOutcome.ArenaNumbered;
                return plan;
            }

            var parent = new int[n];
            for (int i = 0; i < n; i++) parent[i] = i;
            for (int i = 0; i < n; i++)
            {
                if (!boxes[i].IsUsable) continue;
                for (int j = i + 1; j < n; j++)
                {
                    if (!boxes[j].IsUsable) continue;
                    if (MaxAxisGap(boxes[i], boxes[j]) <= MergeGap)
                        Union(parent, i, j);
                }
            }

            var idOfRoot = new int[n];
            int groups = 0;
            for (int i = 0; i < n; i++)
            {
                int root = Find(parent, i);
                if (idOfRoot[root] == 0) idOfRoot[root] = FirstId + groups++;
                plan.Ids[i] = idOfRoot[root];
            }
            plan.GroupCount = groups;
            plan.Outcome = IndoorZoneOutcome.Assigned;
            return plan;
        }

        /// <summary>The largest per-axis distance between two boxes (0 for touching or overlapping boxes); merged when at most <see cref="MergeGap"/>.</summary>
        internal static float MaxAxisGap(IndoorZoneBox a, IndoorZoneBox b)
        {
            float gx = AxisGap(a.MinX, a.MaxX, b.MinX, b.MaxX);
            float gy = AxisGap(a.MinY, a.MaxY, b.MinY, b.MaxY);
            float gz = AxisGap(a.MinZ, a.MaxZ, b.MinZ, b.MaxZ);
            return Math.Max(gx, Math.Max(gy, gz));
        }

        static float AxisGap(float minA, float maxA, float minB, float maxB) =>
            Math.Max(0f, Math.Max(minA, minB) - Math.Min(maxA, maxB));

        static int Find(int[] parent, int x)
        {
            while (parent[x] != x)
            {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        static void Union(int[] parent, int a, int b)
        {
            int ra = Find(parent, a), rb = Find(parent, b);
            if (ra == rb) return;
            if (ra < rb) parent[rb] = ra; else parent[ra] = rb;
        }

        /// <summary>The one Debug line of a pass for a map whose key is on.</summary>
        internal static string DescribeLine(string mapKey, IndoorZonePlan plan)
        {
            string head = $"{Tag} map={mapKey} zones={plan.Ids.Length}: ";
            switch (plan.Outcome)
            {
                case IndoorZoneOutcome.NoZones:
                    return head + "no indoor zone";
                case IndoorZoneOutcome.ArenaNumbered:
                    return head + $"left as authored (Arena numbers {plan.ArenaNumberedCount} of {plan.Ids.Length} zone(s))";
                default:
                    return head + $"numbered {plan.Ids.Length} zone(s) in {plan.GroupCount} group(s), ids {FirstId}..{FirstId + plan.GroupCount - 1} " +
                           $"(Arena numbers none; merge gap {MergeGap.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture)} m)";
            }
        }

        /// <summary>The Debug line when the map's key is off.</summary>
        internal static string OffLine(string mapKey, int zones) =>
            $"{Tag} map={mapKey} zones={zones}: switched off, zones left as authored";
    }
}
