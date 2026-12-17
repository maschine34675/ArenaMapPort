using System;
using System.Collections.Generic;
using ArenaMapPort.Shared;
using BepInEx.Configuration;
using EFT.EnvironmentEffect;

namespace ArenaMapPort.Client
{
    /// <summary>
    /// Zone numbers of the indoor triggers (release 1.0.1). Vanilla: <c>EnvironmentManagerBase</c> polls every registered player (bots
    /// too), finds the <c>IndoorTrigger</c> at its position and, on an outdoors/indoors change, <c>AIData.SetEnvironment</c> copies the
    /// trigger's <c>AreaAutoId</c> into <c>AIData.EnvironmentId</c> (0 outdoors); <c>AIData.IsInside</c> is "EnvironmentId above 0", and the
    /// winter-event frostbite (<c>LocalRunddansController</c>) and AI mods such as SAIN ask the number. What the ported scene lacks: a ported
    /// map carries Arena's own trigger numbers, and on Fort, Iceberg, Bowl, Block and Chop Shop Arena numbers no zone (all 0), so every
    /// room reads as outdoors there. What the repair does: on a map where NO zone carries a number, it numbers the zones by building group
    /// (<see cref="IndoorZoneIdModel"/>: boxes at most 2 m apart on every axis share a number, otherwise the numbers differ); a map on
    /// which Arena numbers at least one zone is left exactly as authored. The pass runs from <see cref="EnsureEnvironmentPrefix"/> (the
    /// <c>Player.Init</c> prefix, before any player can be polled), once per raid: it latches on the <c>EnvironmentManagerBase</c> instance
    /// it ran for, a scene object that is a new instance in every raid. Nothing is restored at raid end: the triggers are objects of the map's
    /// Scripts scene and unload with it. Key <c>Map (&lt;key&gt;)/IndoorZoneIds</c> (bool, default true, developer, next raid).
    ///
    /// Another reader, without effect here: the game also asks <c>AIData.IsInside</c> for the rain and fog debuff of the bots' sight
    /// (<c>LookSensor</c>, <c>EnemyInfo.GetWeatherK</c>), but every ported map's location settings set the four weather visibility coefficients
    /// to 1 (db/&lt;key&gt;/base.json, as Factory does), which makes that debuff 1 outdoors as well (<c>BotSettings.ApplyPresetLocation</c>), so
    /// the bots' sight does not change with the numbers. Inactive triggers are not numbered (the game's <c>TriggerGroup</c> does not poll them
    /// either).
    ///
    /// Host test pending (the in-game check of <c>EnvironmentId</c> on a bot and the player inside and outside a zone, and the line below).
    /// Debug line: <c>[IndoorZones] map=... zones=N: ...</c>. A failing pass logs one Warning per session and the zones keep Arena's numbers.
    /// </summary>
    internal static class IndoorZoneIdRepairs
    {
        static readonly Dictionary<string, ConfigEntry<bool>> _enabled = new Dictionary<string, ConfigEntry<bool>>();
        static object _doneFor;
        static bool _warned;

        internal static void BindConfig()
        {
            foreach (var map in ArenaMapRegistry.All)
            {
                _enabled[map.Key] = Plugin.Instance.Settings.Bind($"Map ({map.Key})", "IndoorZoneIds", true,
                    "Give the indoor zones of this map building numbers (one number per group of adjoining zones) so that a player or bot " +
                    "inside a room counts as inside for the game and for AI mods. Only acts on a map on which Arena numbers no zone; " +
                    "a map whose zones Arena numbers is never changed. Off = every zone keeps Arena's number. " +
                    "Takes effect on the next raid.");
            }
        }

        /// <summary>Called from the Player.Init prefix after the fallback EnvironmentManager exists. Nearly free after the first call of a raid; never throws.</summary>
        internal static void Apply()
        {
            var manager = EnvironmentManagerBase.Instance;
            if (ReferenceEquals(manager, _doneFor))
            {
                return;
            }
            if (manager == null)
            {
                return;
            }

            _doneFor = manager; // before the work: a failing pass is not repeated for every bot

            try
            {
                var map = ArenaMapRaid.CurrentMap;
                if (map == null)
                {
                    return;
                }

                var triggers = manager.GetComponentsInChildren<IndoorTrigger>();
                var boxes = new IndoorZoneBox[triggers.Length];
                var ids = new int[triggers.Length];
                for (int i = 0; i < triggers.Length; i++)
                {
                    var b = triggers[i].Bounds;
                    var min = b.min;
                    var max = b.max;
                    boxes[i] = new IndoorZoneBox(min.x, min.y, min.z, max.x, max.y, max.z);
                    ids[i] = triggers[i].AreaAutoId;
                }

                var plan = IndoorZoneIdModel.Plan(boxes, ids);

                if (_enabled.TryGetValue(map.Key, out var entry) && !entry.Value)
                {
                    Plugin.Log.LogDebug(IndoorZoneIdModel.OffLine(map.Key, triggers.Length));
                    return;
                }

                if (plan.Outcome == IndoorZoneOutcome.Assigned)
                {
                    for (int i = 0; i < triggers.Length; i++)
                    {
                        triggers[i].AreaAutoId = plan.Ids[i];
                    }
                }

                Plugin.Log.LogDebug(IndoorZoneIdModel.DescribeLine(map.Key, plan));
            }
            catch (Exception e)
            {
                if (!_warned)
                {
                    _warned = true;
                    Plugin.Log.LogWarning($"[IndoorZones] could not number the indoor zones ({e.GetType().Name}: {e.Message}); the zones keep Arena's numbers");
                }
            }
        }
    }
}
