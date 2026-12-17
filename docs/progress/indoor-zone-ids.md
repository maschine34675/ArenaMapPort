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

## 2026-12-17 (evening) - The release build `4a43e68` on the host

The release build of 1.0.1 (both DLLs `1.0.1+4a43e68`, the code of this record unchanged since `817632d` and of the freeze fix since `59da19a`) ran on GPU-2 in the default mode (the plugin's four public settings, developer mode off), SAIN 4.5.1, the
server in its winter season with the Christmas event, the host's Arena 0.6.1.0.48206, 17:58 to 18:15, ONE EFT process. The full run, the gates and the cut are in [release-preparation-20261217.md](release-preparation-20261217.md); this section holds the readings that belong to the zone numbers.
The author has looked at none of it.

**Fort with bots, one raid, AI amount High (started about 17:59:10, left 18:01:52; no hand-triggered spawn).**

- 17:59:03.702 `[IndoorZones] map=arena_prison zones=45: numbered 45 zone(s) in 3 group(s), ids 1..3 (Arena numbers none; merge gap 2 m)`.
- 17:59:31.534 `[IndoorSurface] map=arena_prison ... elapsedMs=113` and `[IndoorFloorSmoothness] ... classified: floorLike=503 indoor=269 materialClones=506 ... cover=snapshot snapshotMs=27`.
- Test weather rain 0.8, clouds 1 (winter: snowfall); the player on godmode. The player at the south spawn (-0.9, -0.46, -107.86): number 2, IsInside true, Environment Indoor, frost radius 1.0 (none) at 18:00:07.8.
- SAIN's flag (`SAIN.Components.BotComponent` -> `Memory.Location.IsIndoors`) next to the game's number and Environment, four SAIN bots (the PMC squad), all read in one frame each time. Three readings:
  - 17:59:46.4, 14.9 s after the floor pass: all four in the open, false / number 0 / Outdoor, at (-14.40, -0.42, -84.35), (-20.69, 1.44, -80.76), (-15.20, -0.41, -85.92) and (-10.67, -0.42, -89.00); one of them ("J0nathan550") had read true / 1 / Indoor 11.7 s earlier at (-34.20, 0.75, -70.55).
  - 18:00:00.9: "blkdnm" true / 1 / Indoor at (-39.87, 1.09, -69.64); "stella" false / 0 / Outdoor at (-16.29, -0.40, -85.11); "J0nathan550" true / 1 / Indoor at (-35.27, 0.77, -69.84); "IdiotTurtle" true / **2** / Indoor at (-10.48, -0.41, -101.20), the south building: two buildings, two numbers, in the same frame.
  - 18:01:44.6: "blkdnm" false / 0 / Outdoor at (-36.73, 2.01, -36.97); the other three true / 1 / Indoor, "IdiotTurtle" now in the middle building at (-3.96, 4.31, -53.04) with number 1: a bot that walked from one building through the open into another carries the new building's number.
- Frost: teleport to the courtyard (-19.5, 2.1, -37.2): number 0, Outdoor; frost radius 0.676 after 16.0 s and 0.325 (the full frame) about 21 s after the teleport (18:00:30.6); still `fort-101c-outdoors-snow-frost` (the icy frame over the picture). Teleport into the middle building (5.4, 4.2, -45.8): number 1 and radius 1.0 (no frost) 10.0 s after the wait began; it stayed 1.0 with number 1 for 40.1 s of snowfall (4,507 frames, 354 reads; 18:00:48 to 18:01:28).
- Bots, 20 s observation (ended 18:01:11.8): ten bots alive; five moved (a scav 30 m with `SAIN : Combat Layer` 100 percent, the four PMCs 17.4 to 48.5 m of path, SAIN Combat and Squad layers), five scavs stood and turned in the game's `AssaultHaveEnemy` / `AssaultEnemyFar` layers. Two bot deaths by 18:01:30 (`last death: Игорь Консольщик by IdiotTurtle (MP-133, LeftLeg, 18.4 m), 1 earlier`). 108.1 fps with ten bots, longest frame 109.8 ms in the last 10 s (limiter on).

**The other eight maps and vanilla Factory** (scenario `indoor-zones-release2.json`, 18:02:18 to 18:12:30, one plain raid without bots each, `ok 71 steps, 19 expectations`; the host in the default mode). Per map the zone line, the floor pass, then the player teleported to a spawn row inside a zone box and to one clear of every box; each state held for 20 frames:

| Map | Zone line (time) | Floor pass `elapsedMs` / `snapshotMs` | Inside | Outside |
|---|---|---|---|---|
| Fort | 17:59:03.702 `numbered 45 zone(s) in 3 group(s), ids 1..3` | 113 / 27 | see above | see above |
| Iceberg | 18:02:39.963 `numbered 23 zone(s) in 2 group(s), ids 1..2` | 157 / 41 | (19.0, 5.0, -89.1): 1, Indoor | (95.3, 0.8, -89.6): 0, Outdoor |
| Bowl | 18:03:45.828 `numbered 10 zone(s) in 8 group(s), ids 1..8` | 202 / 45 | (-3.3, 1.8, -32.0): 5, Indoor | (50.2, 0.1, -3.2): 0, Outdoor |
| Block | 18:04:52.776 `numbered 9 zone(s) in 9 group(s), ids 1..9` | 138 / 41 | (6.7, 7.5, 71.6): 7, Indoor | (-62.0, 6.2, 54.3): 0, Outdoor |
| Chop Shop | 18:05:58.958 `numbered 1 zone(s) in 1 group(s), ids 1..1` | 147 / 45 | (-396.0, -3.7, 484.0): 1, Indoor | (-338.5, -3.7, 490.5): 0, Outdoor |
| Bay5 | 18:07:06.888 `left as authored (Arena numbers 13 of 30 zone(s))` | 397 / 29 | (130.0, -3.8, 3.7): 116, Indoor | (55.2, -3.9, 53.0): 0, Outdoor |
| Air Pit | 18:08:13.724 `left as authored (Arena numbers 1 of 2 zone(s))` | 173 / 30 | (-18.1, 0.0, -10.4): 10, Indoor | (-14.7, 0.1, -59.3): 0, Outdoor |
| Equator | 18:09:21.458 `left as authored (Arena numbers 1 of 1 zone(s))` | 179 / 31 | at the spawn: 10, Indoor | not read |
| Skybridge | 18:10:27.229 `left as authored (Arena numbers 1 of 1 zone(s))` | 150 / 45 | at the spawn: 10, Indoor | not read |

All nine floor passes under 500 ms (113 to 202 ms on eight maps, 397 on Bay5, which always read one copy). Factory logged no `[IndoorZones]` line. Over the whole process: the mod 2 Info, 2,179 Debug, 0 Warning and 0 Error lines; no line naming the mod in the "Unity Log" source.

**One Error line of another mod, and a correction.** At 18:01:03.642, in the Fort raid above and at one of the raid's own scav waves, `acidphantasm-botplacementsystem` logged `TryToSpawnInZonePatch EXCEPTION: ArgumentOutOfRangeException` in its `GetNewValidBotZone`.
Read from that mod's code: it caps the scavs per bot zone and takes another zone from a list that only its patch of the game's non-wave spawn system fills; the ported maps use the wave system with one zone, so the list is empty, the lookup throws, the mod logs it and the game's own spawn goes on. It is not this mod's code, not a change of 1.0.1 and
by that reading independent of the zone numbers (no run without them) and it happens with 1.0.0 too (not run there). **Correction:** the record of the first prepared build `8913dad` (the facts of that run and the release note's "Earlier" bullet) said that five such lines at 16:09 and 16:12 came at the two hand-triggered test spawns and called the hook the cause. The five lines did
coincide with those two spawns, but the release build's raid used no hand-triggered spawn and still logged one, so the hook is not needed to produce such a line. Details and counts (11:07 session 1, 16:03 session 5, 17:57 session 1): [release-preparation-20261217.md](release-preparation-20261217.md), section 8.

Not checked in this run: the building-layer guard with Knight or a follower; SAIN's behaviour beyond the flag and the number; bots on the eight other maps; the developer key switched off on a host.
