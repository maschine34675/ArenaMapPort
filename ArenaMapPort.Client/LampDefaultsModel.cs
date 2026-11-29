#nullable disable
namespace ArenaMapPort.Client
{
    /// <summary>
    /// The Unity-free decision of the once-only lamp default migration (ArenaLightingRepairs, <c>LampDefaultsRevision</c> 1).
    ///
    /// <c>Lighting (&lt;key&gt;)/GlobalLightIntensityMultiplier</c> was bound with 0.5 for every map. On 2026-11-29 the lead raised Railway Station's default to 1.5 after a
    /// night look on GPU-2 (MapLightingDefaults.LampMultiplier). BepInEx saves every bound value, so a developer .cfg already holds 0.5 there: exactly a saved 0.5 at
    /// revision 0 moves to the new default once; any other value is one a developer chose and stays. A fresh configuration binds the new default directly (it is not 0.5)
    /// and is only stamped. The key and its revision exist only for maps that have a migration (<see cref="MapLightingDefaults.MigratesLampDefault"/>).
    /// </summary>
    internal static class LampDefaultsModel
    {
        /// <summary>The revision that moves a saved 0.5 to the map's new default.</summary>
        internal const int Revision = 1;

        /// <summary>The default every map shipped before the revision; the only saved value that moves.</summary>
        internal const float Revision0Multiplier = 0.5f;

        /// <summary>true when a configuration saved at <paramref name="savedRevision"/> holds exactly the old default and must move once.</summary>
        internal static bool ValueMoves(int savedRevision, float saved) =>
            savedRevision < Revision && saved == Revision0Multiplier;
    }
}
