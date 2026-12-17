# Indoor zone numbers and the building brain layers (release 1.0.1, 2026-12-17)

Appended, never rewritten. Code commit `817632d` on `fix/indoor-zone-ids`: `ArenaMapPort.Client/IndoorZoneIdRepairs.cs` (glue), `IndoorZoneIdModel.cs`
(Unity-free core, linked into the tests), `BuildingLayerGuard.cs`, three lines in `EnvironmentRepairs.cs` and `HarmonyPatches.cs`; tests
`ArenaMapPort.Server.Tests/IndoorZoneIdTests.cs`. Release texts: [../releases/v1.0.1.md](../releases/v1.0.1.md), [../../CHANGELOG.md](../../CHANGELOG.md).

## Why it came up (for the records; not for player texts)

A player reported that on Fort walls and obstacles stayed invisible until they came closer. The lead first suspected the winter event's frostbite effect
(SPT's Christmas event, 13 to 31 December by default, `LocalRunddansController`: in snowfall an icy frame grows over the screen while the player is outdoors).
The author said the report was "ziemlich sicher nicht" the winter effect, and the player never answered again: **the report is unexplained, and 1.0.1 does
not claim to fix it.** While looking into it the lead measured on the 1.0.0 build (GPU-2, 2026-12-15, client `59da19a`) that the frost never ended indoors
on Fort, and the author asked for the fix: "ja, bau den fix als 1.0.1" (2026-12-17). That sentence is the word to build it, not a publication word and not an
approval of anything seen.

## Cause

`EnvironmentManagerBase` polls every registered player (bots too), finds the `IndoorTrigger` at its position and, on an outdoors/indoors change,
`AIData.SetEnvironment` copies the trigger's `AreaAutoId` into `AIData.EnvironmentId` (0 outdoors). `AIData.IsInside` is "`EnvironmentId` above 0". The ported
scenes carry Arena's own numbers (they arrive unchanged through the rain-cover data, `RainCoverImporter`). Arena numbers **no zone** on five of the nine maps:
Fort 45 zones, Iceberg 23, Bowl 10, Block 9, Chop Shop 1. On the other four Arena numbers at least one: Equator 1 zone (number 10), Skybridge 1 (10), Air Pit
2 (one 10, one 0), Bay5 30 (13 with 116, 17 with 0). On the five maps every room therefore read as outdoors for everything that asks the number; sound and
the "under a roof" state were already right (they do not ask it).

## What reads the number (read from the decompile, EFT 0.16.9.5; SAIN 4.5.1 read from its code; nothing of this was measured in play except the frost)

- The winter event's frostbite effect (`LocalRunddansController`): outdoors in snowfall the frame grows icy; indoors it ends. With number 0 everywhere it never
  ended indoors on the five maps (Fort and Chop Shop measured 2026-12-15, Customs as the vanilla reference).
- SAIN 4.5.1: its flag `IsIndoors` is `EnvironmentId != 0`. By its code (not measured in play) it changes the indoor search speed and pose, a
  freeze-and-listen decision, grenade throw angles, how well bots hear across buildings and whether they sprint to an extract.
- The game's own rain and fog sight debuff for bots (`LookSensor`, `EnemyInfo.GetWeatherK`) also asks "inside", **without effect here**: every one of the nine
  maps' location settings sets the four weather visibility coefficients to 1 (as Factory does; `BotSettings.ApplyPresetLocation`), which makes that debuff 1
  outdoors as well. The bots' sight does not change.

## The rule

`IndoorZoneIdModel.Plan` (Unity-free): no zone, nothing to do; ANY zone with a non-zero number, the map stays exactly as Arena authored it (Equator, Bay5,
Air Pit, Skybridge: the zones with 0 there stay 0, the lead's decision, EFT's own Customs leaves containers and garages at 0 as well); otherwise zones whose
boxes are at most 2 m apart on EVERY axis (overlapping or touching: gap 0), transitively, form one building group; groups are ordered by their lowest zone
index and numbered from 1 upward. A box that is not finite or has a min above its max is never merged. Inactive triggers are not numbered (the game's
`TriggerGroup` does not poll them either).

**Why one number per building.** `EnvironmentManager.SetTriggerForPlayer` returns early when the type (outdoor/indoor) did not change, so a direct move
from one zone into its neighbour keeps the first number: adjoining zones must share one number. One number per map would be wrong the other way round: mods
compare the numbers of a listener and a sound (same number = same building), so separate buildings need separate numbers.

Per-map result (the real-data pins over the nine packages): Fort 45 zones in 3 groups, Iceberg 23 in 2, Bowl 10 in 8, Block 9 in 9, Chop Shop 1 in 1.

The pass runs from `IndoorZoneIdRepairs.Apply()`, called in `EnsureEnvironmentPrefix` (the `Player.Init` prefix, after the fallback `EnvironmentManager`
exists), once per raid (it latches on the `EnvironmentManagerBase` instance, a scene object that is new in every raid), before a player can be polled. It never
throws (one Warning per session on a failure; the zones then keep Arena's numbers). Nothing is restored at raid end: the triggers are objects of the map's
Scripts scene and unload with it. Developer key `Map (<key>)/IndoorZoneIds` (bool, default true, next raid, not public), bound for all nine maps; it only
acts where Arena numbers no zone. Debug line per raid:
`[IndoorZones] map=<key> zones=N: numbered N zone(s) in G group(s), ids 1..G (Arena numbers none; merge gap 2 m)` or `... left as authored (Arena numbers K of N zone(s))`
(key off: its own `off` line).

## The building brain layers (precaution)

`ControlBuildingLayer` ("Enemy Building"), `AssaultBuildingLayer` ("Assault Building") and `ControlBuildingNoTargetLayer` belong only to the boss Knight and
his two followers (Big Pipe, Birdeye). Their `ShallUseNow` turns true when the enemy stands in a zone with a number above 0, and they then walk to an entrance
and a cover point taken from `BotsController.CoversData.EntranceInfo`, which they dereference without a null check; no ported map ever gets entrance data and
the maps have no cover points, so the layers would fail every tick. Until 1.0.1 five maps numbered no zone, so they could not trigger there (and they could
already on the four maps with numbered zones). `BuildingLayerGuard.Prefix` (Harmony prefix on the three `ShallUseNow` overrides, installed in
`HarmonyPatches.InstallBuildingLayerGuard`) returns false on a ported map (`ArenaMapRaid.IsLoaded()`), so those bots use their other behaviour there; on every
other map vanilla runs. **Read from the decompile, NOT run in the game with one of those three bots** (the test host has no way to spawn one without editing its
server configuration; no ported map spawns them by itself).

## Tests

.NET 4,304 of 4,304 at the code commit (`IndoorZoneIdTests`: the model's rules and edge cases, real-data pins over the nine accepted packages for the zone and
group counts, source pins for the call order and the guard). `tools/tests/test_release_zips.py` has one added word in its list of developer keys that no
player text may name (`IndoorZoneIds`).

## Host evidence so far (development build `817632d`, GPU-2, 2026-12-17, SAIN 4.5.1 installed, the server in its winter season with the Christmas event)

- 11:07:34 three Debug lines `[Harmony] patched ControlBuildingLayer.ShallUseNow (release 1.0.1)`, `... AssaultBuildingLayer.ShallUseNow ...` and
  `... ControlBuildingNoTargetLayer.ShallUseNow ...`; UiBridge counted 71 patched methods of the client (68 before).
- Fort with bots (low), 11:08:41.921: `[IndoorZones] map=arena_prison zones=45: numbered 45 zone(s) in 3 group(s), ids 1..3 (Arena numbers none; merge gap 2 m)`.
- The player: at the south spawn (-0.9, -0.46, -107.86) number 2, inside, Environment Indoor; in the courtyard (-19.5, 2.1, -37.2) number 0, Outdoor (held for
  41 frames); in the middle building (5.4, 4.2, -45.8) number 1, Indoor.
- Bots: six bots read number 1 and Indoor at positions inside zone boxes of the big building; four SAIN bot components read `Memory.Location.IsIndoors` = true
  with number 1; a minute later one SAIN bot in the open at (-20.8, 2.5, -25.1) read number 0 and `IsIndoors` = false while three others read 1 and true.
- Frost: with snowfall set through the test weather (rain 0.8, winter), outdoors the frost effect's radius was 0.39 and falling (0.325 is the full frame, 1.0
  none) with number 0; after stepping into the middle building the radius was back at 1.0 after 9.4 s and stayed at 1.0 for a further 40 s of snowfall (370
  reads). Before the fix (measured 2026-12-15 on the 1.0.0 build) the frost stayed indoors on Fort.
- A 20 s observation: the bots moved and fought (layers SAIN Combat/Squad and AssaultHaveEnemy, one bot killed by another); 0 Warning lines of the mod and none in
  the "Unity Log" source naming ArenaMapPort.

Nine-map scenario over all nine maps and vanilla Factory on the same build (same EFT process, about 11:14 to 11:25, one plain PMC raid per map without
bots, driven unattended by a gpu-run scenario; 71 steps, 12 expectations, all met; the host was in the default mode: `General/DeveloperMode = false`, the
plugin's four public settings and nothing else). Per map the zone line, then the player teleported to a spawn row inside a zone box and to one at least 3 m
clear of every box; each state had to hold for 20 frames:

| Map | Zone line | Inside | Outside |
|---|---|---|---|
| Fort | `zones=45: numbered 45 zone(s) in 3 group(s), ids 1..3` | (5.45, 4.14, -45.82): number 2, inside, Indoor | (-45.68, 2.04, -42.96): 0, Outdoor |
| Iceberg | `zones=23: numbered 23 zone(s) in 2 group(s), ids 1..2` | (19.05, 4.98, -89.09): 1, Indoor | (95.29, 0.88, -89.56): 0, Outdoor |
| Bowl | `zones=10: numbered 10 zone(s) in 8 group(s), ids 1..8` | (-3.28, 1.81, -31.96): 5, Indoor | (50.16, 0.1, -3.25): 0, Outdoor |
| Block | `zones=9: numbered 9 zone(s) in 9 group(s), ids 1..9` | (6.73, 7.38, 71.56): 7, Indoor | (-61.97, 6.15, 54.27): 0, Outdoor |
| Chop Shop | `zones=1: numbered 1 zone(s) in 1 group(s), ids 1..1` | (-396.0, -3.7, 484.0): 1, Indoor | (-338.45, -3.8, 490.47): 0, Outdoor |
| Bay5 | `zones=30: left as authored (Arena numbers 13 of 30 zone(s))` | (129.96, -3.75, 3.73): 116, Indoor | (55.2, -3.86, 53.0): 0, Outdoor |
| Air Pit | `zones=2: left as authored (Arena numbers 1 of 2 zone(s))` | (-18.13, 0.1, -10.38): 10, Indoor | (-14.72, 0.1, -59.28): 0, Outdoor |
| Equator | `zones=1: left as authored (Arena numbers 1 of 1 zone(s))` | at the spawn: 10, Indoor | not read |
| Skybridge | `zones=1: left as authored (Arena numbers 1 of 1 zone(s))` | at the spawn: 10, Indoor | not read |

Fort's inside point read 2 in this raid and 1 in the raid before: the player came from the south spawn (number 2) and the teleport went from one building
straight into another without an outdoor poll in between, so the first number stayed, which is the game's early return described above and the reason for the
rule "one number per building". A walk between two buildings always crosses the open; a teleport does not. Vanilla Factory in the same process: no
`[IndoorZones]` line. Over the whole scenario: no Warning line of the mod and no line naming ArenaMapPort in the "Unity Log" source. Report under ignored
`work/tmp/env-id/host/run-dev/`.

## What the release build's host run covers (planned, written in the past tense in the player texts; the lead runs it on the build commit)

GPU-2, default mode (the four public settings, developer mode off), client and server 1.0.1, SAIN 4.5.1, the server in its winter season with the Christmas
event: one raid on each of the nine maps with the zone line of each map; on Fort, Iceberg, Bowl, Block and Chop Shop a position inside a building reads a
number above 0 and one in the open reads 0; on Bay5 and Air Pit Arena's own numbers (116 and 10) inside and 0 outside; Equator and Skybridge Arena's 10; Fort
with bots and snowfall (the frost comes outdoors, ends indoors and stays away; SAIN's indoor flag true for bots in rooms and false for a bot in the open; the
bots move and fight); one raid on vanilla Factory (no zone line, nothing changed) and the hideout opened once; 0 Warning and 0 Error lines of the mod and no line
naming the mod in the Unity log.

## What is not verified

- The building-layer precaution with Knight or a follower (decompile only).
- How SAIN's bots behave differently with the numbers (read from its code); any other AI mod.
- The DynamicMaps overviews and the developer-mode tools (unchanged since 1.0.0, not opened again); bots on the eight other maps with this build; an ArenaMode
  match; an installation from the ZIP over 1.0.0; the developer key switched off on a host; Fika.
- The player's report of invisible walls on Fort: unexplained, not claimed fixed, nothing in this work addresses it.
- Everything the 1.0.0 note lists as not verified stays so (the BEAQO items among them).
- The game's own `errors.log` was not compared before and after.

## 2026-12-17 (afternoon) - The first texts left out the freeze fix

The texts of commit `94c06c5` (CHANGELOG, `docs/releases/v1.0.1.md`, README, FORGE, `docs/dist-manifest.md`, the packer's README.txt prose with its pins,
AGENTS.md) said that 1.0.1 is "one fix and one precaution, nothing else". That was wrong. `git log v1.0.0..HEAD` also holds `59da19a` (2026-12-12, on `main`,
pushed, host-checked on GPU-2 the same evening): the indoor floor classification reads one depth snapshot instead of one GPU readback per sample, which shortens the
one-frame freeze a few seconds after a raid starts on eight maps (Bay5 never had it). Record: [indoor-cover-snapshot.md](indoor-cover-snapshot.md). The release is two
fixes and one precaution, and the texts now say so, with the before and after numbers of 12 December, that a short hitch remains, that the look is unchanged (223,700
points, 0 mismatches) and that ArenaMode's own re-measurement is open.

The build of `94c06c5`, its gates and its host run of 2026-12-17 are superseded for that reason: the texts changed, so the build commit changes (the packer records the
commit that carries the final package README text), and every gate and the host run are repeated on the new build commit, with the host run extended by the indoor
floor pass (`cover=snapshot`, under half a second on each of the nine maps). The code is unchanged by this correction (no .cs or .csproj file). Checked on the superseded
build and to be repeated: the SHA-256 comparison of the 486 staged files with the published 1.0.0 ZIP (484 identical, 2 differ: the two DLLs).
One more correction of the same round: on the superseded build only one bot carried a SAIN component, so the player texts say SAIN's flag read true for "a bot in a room"
(singular); the development build's four bots above are a different run.

2026-12-17 (evening) correction: the comparison above ("484 identical, 2 differ: the two DLLs") describes the superseded build 94c06c5 only. For the release the distribution differs from 1.0.0 in the two DLLs and four key files (Air Pit, Iceberg, Block, Skybridge: one more wrap for Arena 0.6.3.0.49246; 480 of 486 files identical), see [arena-update-20261217.md](arena-update-20261217.md); the zone code is unchanged by that.
