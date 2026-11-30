#nullable disable
using System;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// The Unity-free decision of the once-only emission default migration (EmissionCapRepairs, <c>EmissionDefaultsRevision</c>, now revision 2).
    ///
    /// The two keys <c>Lighting (&lt;key&gt;)/EmissionCap</c> and <c>EmissionFloor</c> were bound for every map with the descriptor's value, and BepInEx saves every bound value,
    /// so a developer .cfg already holds the default of whatever revision it was saved under. This is a per-map history table that knows EVERY earlier default
    /// (the <see cref="LampDefaultsModel"/> precedent): a saved pair moves to the map's current default pair only when the file's SAVED revision is below
    /// <see cref="Revision"/>, the pair equals the map's default pair of that SAVED revision, and that pair differs from the current default pair. Every other pair is a
    /// value somebody chose and stays (a hand-set Air Pit 2.6, a tuned Iceberg pair, Iceberg's 4.8 / 1.9 at revision 1). A map without a row never moves and has no revision key.
    ///
    /// Iceberg: revision 0 = 4.8 / 1.9 (0.5.0), revision 1 = 4.6 / 1.8 (user, 2026-11-07), revision 2 = 4.6 / 1.8 (unchanged; the stamp only).
    /// Air Pit: revisions 0 and 1 = 0 / 0 (off), revision 2 = 2.6 / 0 (user, 2026-11-30, the umlaut written out: "mit EmissionCap auf 2,6 sieht es gut aus, bitte als standard uebernehmen").
    /// Known limit (as for LampDefaultsModel): a deliberate 0 saved at revision 0 cannot be told apart from the old default and moves once.
    /// A further change of any default is one more row and a new <see cref="Revision"/>; every earlier row stays.
    /// </summary>
    internal static class EmissionDefaultsModel
    {
        /// <summary>The current revision: the highest revision of any row (a test pins that).</summary>
        internal const int Revision = 2;

        sealed class Row
        {
            internal readonly string MapKey; internal readonly int Revision; internal readonly float Cap; internal readonly float Floor;
            internal Row(string mapKey, int revision, float cap, float floor) { MapKey = mapKey; Revision = revision; Cap = cap; Floor = floor; }
        }

        // Append-only: every default that ever shipped (or was seeded into a .cfg) stays listed.
        static readonly Row[] Rows =
        {
            new Row("arena_iceberg", 0, 4.8f, 1.9f),
            new Row("arena_iceberg", 1, 4.6f, 1.8f),
            new Row("arena_iceberg", 2, 4.6f, 1.8f),
            new Row("arena_airpit", 0, 0f, 0f),
            new Row("arena_airpit", 1, 0f, 0f),
            new Row("arena_airpit", 2, 2.6f, 0f),
        };

        /// <summary>The highest revision of any row (equals <see cref="Revision"/>).</summary>
        internal static int HighestRowRevision()
        {
            int highest = 0;
            foreach (var row in Rows) if (row.Revision > highest) highest = row.Revision;
            return highest;
        }

        /// <summary>true when the map has a history table (and so binds the revision key).</summary>
        internal static bool HasHistory(string mapKey)
        {
            foreach (var row in Rows) if (row.MapKey == mapKey) return true;
            return false;
        }

        /// <summary>The pair the map's table lists for <paramref name="revision"/>; false for a map or revision without a row.</summary>
        internal static bool TryDefaultAt(string mapKey, int revision, out float cap, out float floor)
        {
            foreach (var row in Rows)
            {
                if (row.MapKey == mapKey && row.Revision == revision) { cap = row.Cap; floor = row.Floor; return true; }
            }
            cap = 0f; floor = 0f;
            return false;
        }

        /// <summary>The map's pair at <see cref="Revision"/> (what the descriptor must hold).</summary>
        internal static bool TryCurrentDefault(string mapKey, out float cap, out float floor) => TryDefaultAt(mapKey, Revision, out cap, out floor);

        /// <summary>
        /// true when a configuration saved at <paramref name="savedRevision"/> with <paramref name="cap"/> / <paramref name="floor"/> holds exactly the map's default of that
        /// revision and must move once to <paramref name="newCap"/> / <paramref name="newFloor"/>, the map's current pair. false (and the inputs back) otherwise.
        /// </summary>
        internal static bool Moves(string mapKey, int savedRevision, float cap, float floor, out float newCap, out float newFloor)
        {
            newCap = cap; newFloor = floor;
            if (savedRevision < 0 || savedRevision >= Revision) return false;
            if (!TryDefaultAt(mapKey, savedRevision, out var oldCap, out var oldFloor)) return false;
            if (!TryCurrentDefault(mapKey, out var currentCap, out var currentFloor)) return false;
            if (cap != oldCap || floor != oldFloor) return false;
            if (oldCap == currentCap && oldFloor == currentFloor) return false;
            newCap = currentCap; newFloor = currentFloor;
            return true;
        }
    }
}
