namespace ArenaMapPort.Client
{
    /// <summary>
    /// Keeps three bot brain layers off on a ported map (release 1.0.1). Vanilla: <c>ControlBuildingLayer</c> ("Enemy Building"),
    /// <c>AssaultBuildingLayer</c> ("Assault Building") and the subclass <c>ControlBuildingNoTargetLayer</c> belong to the boss Knight
    /// and the big-pipe and bird-eye followers only; their <c>ShallUseNow</c> turns true when the enemy stands in a zone with a number above 0
    /// (<c>AIData.EnvironmentId</c>), and they then walk to a building entrance and cover point taken from <c>BotsController.CoversData.EntranceInfo</c>,
    /// which they dereference without a null check. What a ported map lacks: no entrance info is ever assigned there and the maps have no cover points.
    /// Until release 1.0.1 five maps numbered no indoor zone (see <see cref="IndoorZoneIdRepairs"/>), so the layers could not trigger there; with
    /// numbered zones they could, on those five maps and already on the four that Arena numbers. What the guard does: on a ported map
    /// (<see cref="ArenaMapRaid.IsLoaded()"/>) the three <c>ShallUseNow</c> overrides return false and skip the original, so those bots use their
    /// other layers, as they do today where the zones carry 0; on every other map the prefixes change nothing.
    ///
    /// Status: read from the decompile (EFT 0.16.9.5), NOT run in the game with one of those three bots. Host test pending.
    /// </summary>
    internal static class BuildingLayerGuard
    {
        /// <summary>Harmony prefix: false skips the original, <c>__result</c> is then false ("do not use this layer").</summary>
        internal static bool Prefix(ref bool __result)
        {
            if (!ArenaMapRaid.IsLoaded())
            {
                return true; // every other map: vanilla runs
            }

            __result = false;
            return false;
        }
    }
}
