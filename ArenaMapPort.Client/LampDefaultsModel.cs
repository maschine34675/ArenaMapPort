#nullable disable
namespace ArenaMapPort.Client
{
    /// <summary>
    /// The Unity-free decision of the once-only lamp default migration (ArenaLightingRepairs, <c>LampDefaultsRevision</c>, now revision 2).
    ///
    /// <c>Lighting (&lt;key&gt;)/GlobalLightIntensityMultiplier</c> was bound with 0.5 for every map (revision 0). Railway Station's default then changed twice:
    /// revision 1 (2026-11-29, the lead's start value after a night look on GPU-2, never released) 1.5, and revision 2 (2026-11-29, the author's value after looking
    /// at the map at night) 1.0. BepInEx saves every bound value, so a developer .cfg already holds the default of whatever revision it was saved under.
    /// A value moves ONLY when it equals the default of the file's SAVED revision (<see cref="DefaultAtRevision"/>): saved revision 0 with 0.5, saved revision 1 with 1.5.
    /// Every other pair is a value somebody chose and stays (0.5 at revision 1 was chosen after the first move, 1.5 at revision 0 by hand, 1.0 anywhere is already
    /// the value). The revision is stamped in every case. A fresh configuration binds the current default directly and is only stamped.
    /// A third change of the default is one more row in <see cref="Defaults"/> and a new <see cref="Revision"/>.
    /// The key and its revision exist only for maps that have a migration (<see cref="MapLightingDefaults.MigratesLampDefault"/>).
    /// </summary>
    internal static class LampDefaultsModel
    {
        /// <summary>
        /// The default that each revision shipped (index = revision). Append-only: every earlier default stays listed.
        /// 0: 0.5 (every map before 2026-11-29); 1: 1.5 (lead's start value, never released); 2: 1.0 (the author's value).
        /// </summary>
        static readonly float[] Defaults = { 0.5f, 1.5f, 1.0f };

        /// <summary>The current revision: the last row of the table.</summary>
        internal static readonly int Revision = Defaults.Length - 1;

        /// <summary>The default every map shipped before the first revision.</summary>
        internal const float Revision0Multiplier = 0.5f;

        /// <summary>The default the file's saved revision shipped; NaN for a revision the table does not know (a future one).</summary>
        internal static float DefaultAtRevision(int revision) =>
            revision >= 0 && revision < Defaults.Length ? Defaults[revision] : float.NaN;

        /// <summary>true when a configuration saved at <paramref name="savedRevision"/> holds exactly the default of that revision and must move once to the current one.</summary>
        internal static bool ValueMoves(int savedRevision, float saved) =>
            savedRevision >= 0 && savedRevision < Revision
            && saved == Defaults[savedRevision]
            && saved != Defaults[Revision];
    }
}
