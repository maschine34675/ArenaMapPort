# Changelog

All notable changes to ArenaMapPort, newest first. The file starts with 0.2.3. 0.1.0, 0.2.0, 0.2.1 and 0.2.2 were withdrawn, and 0.2.3 was deleted on 2026-11-07
(their releases, tags and download files are gone); their notes stay under [docs/releases/](docs/releases/) for the record. 0.3.0 is the
oldest version that is still downloadable.
Dates are ISO dates (the newest entry may read "unreleased" while a version is prepared). Each entry links its full release note (download links, checksums, install and upgrade steps),
and the settings text is in the [README](README.md).

## 1.0.1 - 2026-12-18

Full release note: [docs/releases/v1.0.1.md](docs/releases/v1.0.1.md).

1.0.1 is a small update to 1.0.0: two fixes, one precaution and key files for Arena 0.6.3.0.49246. The distribution has the same 486 files as 1.0.0; the two DLLs and four key
files differ (compared by SHA-256 with the published 1.0.0 ZIP: 480 files identical, 6 differ; measured once on the staged files of 17 December with the DLLs of the first prepared
build, repeated on the release build before the cut).

### Fixed

- **The pass behind the freeze a few seconds after a raid starts is much shorter on eight maps.** In 1.0.0 and every release before it, the picture froze once per raid, about 3 to 4
  seconds after the raid timer started, for one long frame. The pass that marks indoor floors (it halves the gloss of floors under a roof) read its depth samples one
  by one from the graphics card: 25 samples per floor, 12,575 reads on Fort. Now it reads the depth photo once and takes the samples from that copy. Measured on
  the test host (GPU-2, 12 December 2026, build `59da19a`, plain raids without bots, one process), the per-sample reads alone cost, per map: Equator 0.72 s, Fort 0.86 s,
  Chop Shop 1.08 s, Iceberg 1.48 s, Block 1.57 s, Air Pit 1.64 s, Skybridge 1.65 s, Bowl 3.19 s (older logs of the same maps: Fort 0.65 to 1.14 s, Air Pit 1.8 to 2.7 s,
  Bowl 2.9 to 3.1 s). With the fix the whole pass took 126 to 195 ms on those eight maps (the copy itself 30 to 47 ms). Bay5 never had the long freeze (it always read one copy)
  and is unchanged at 372 ms, so a hitch of about half a second remains there. **A short hitch remains**: the walk over the scene, the material clones and the re-render of the depth photo still run in that one frame, and
  the frame is the pass plus 52 to 126 ms of that re-render. The look is unchanged: an A/B build read 223,700 sample points both ways on the nine maps with 0
  mismatches, and the numbers of floors and indoor floors it classified were identical. It was found by a measurement in an ArenaMode Team Deathmatch on Fort (the longest
  frame of the team assembly in 28 of 28 matches, 4.3 to 5.3 s after the match started); ArenaMode's own re-measurement after the fix has not been done. For developers: the Debug line
  `[IndoorFloorSmoothness] map=<key> classified: ...` now ends with `cover=snapshot|texel snapshotMs=N`; the `[IndoorSurface] ... elapsedMs=N` line is unchanged; the
  per-sample read stays as the fallback when no snapshot can be taken (a size the code does not accept, or a failure, which logs one Warning); source pins
  `IndoorCoverSnapshotSourcePinTests`; no key and no default changed. Record: [docs/progress/indoor-cover-snapshot.md](docs/progress/indoor-cover-snapshot.md).
- **Frost and AI mods now treat rooms as indoors on Fort, Iceberg, Bowl, Block and Chop Shop.** The game marks buildings with indoor zones, and each zone carries a number that a player or bot standing in it gets (the
  game counts "inside" as a number above 0). Arena's own data numbers no zone on five of the nine maps: Fort (45 zones), Iceberg (23), Bowl (10), Block (9) and
  Chop Shop (1). There, every room counted as outdoors for everything that asks the number, although the sound of a room and the game's "under a roof" state
  were already right (they do not ask the number). Since 1.0.1 the client numbers the zones of such a map when the raid starts, one number per building (zones
  whose boxes are at most 2 m apart share a number, because the game writes the number only when a player goes from outdoors to indoors or back; separate
  buildings get separate numbers, because mods compare the numbers of a listener and a sound): Fort 3 buildings, Iceberg 2, Bowl 8, Block 9, Chop Shop 1. The four
  maps on which Arena numbers at least one zone are left exactly as authored (Equator, Skybridge, Air Pit, Bay5; the zones that carry 0 there stay 0, as in EFT's
  own Customs). What a player can notice: (a) while SPT's winter event is active (its Christmas event, 13 to 31 December by default; it switches on the game's
  frostbite effect, an icy frame that grows over the screen in snowfall while the player is outdoors) the frost now ends inside buildings on those five maps, as
  it does on EFT's own maps; before 1.0.1 it never ended indoors there. On Fort the frost was measured to end indoors with 1.0.1 and to stay indoors with 1.0.0 (Chop Shop was measured on 1.0.0 too); on Iceberg, Bowl and Block it follows from the zone numbers and the game's code and was not measured. (b) AI mods that read the number treat rooms on those maps as indoors now. SAIN 4.5.1 reads it
  (its flag `IsIndoors` is the number differing from 0); by reading its code, not measured in play, it changes its indoor search speed and pose, a
  freeze-and-listen decision, grenade throw angles, how well bots hear across buildings and whether they sprint to an extract. (c) The bots' sight does not change (by the game's code and the maps' settings, not measured):
  the game also asks "inside" for its rain and fog sight debuff, but the location settings of all nine maps set those four coefficients to 1 (as Factory does),
  which switches that debuff off outdoors as well. (d) Without the winter event and without such a mod a player notices nothing. Developer key
  `Map (<key>)/IndoorZoneIds` (default on, takes effect on the next raid, needs `General/DeveloperMode`), bound for all nine maps; it only acts where Arena numbers
  no zone. One Debug line per raid, for example `[IndoorZones] map=arena_prison zones=45: numbered 45 zone(s) in 3 group(s), ids 1..3 (Arena numbers none; merge gap 2 m)`.

### Changed

- **Key files for Arena 0.6.3.0.49246 (Air Pit, Iceberg, Block, Skybridge).** Arena's update 0.6.3.0.49246 added one scene to the game, which renumbered the resource files of every
  later scene, and changed the size of three of the files the keys are derived from. With the key files of 1.0.0 on that Arena build, Air Pit, Iceberg, Block and Skybridge do not
  load (the raid does not start and the map message asks for a newer release (for Skybridge it names an unreadable file instead, ref `KEY_UNREADABLE` against `KEY_UPDATED` for the other three); read from the code, not run, and from one real client log of 1.0.0 on that build that shows the
  installation check passing and all nine maps offered, no raid started); Equator, Bay5, Bowl, Chop Shop and Fort are not affected. The key files of those four maps now carry one
  more entry for Arena 0.6.3.0.49246 after their older entries; nothing changes on Arena 0.6.1 or 0.6.2. The release checks of 17 December found the problem and the key files were
  updated in the same preparation; they were not a request, and the author has not looked at them. Checked on 17 December 2026: `verify-keys` of the nine key files 27 of 27 on Arena
  0.6.1.0.48206, 0.6.2.0.48473 and one installation of 0.6.3.0.49246 (23 of 27 before the change, 5 of 9 on 0.6.3), and with that installation as the only key source all 15 bundle files
  of the four maps (Air Pit 3, Iceberg 4, Block 4, Skybridge 4) opened through the shipped key files. Made on the staged files before the release build; repeated on the release build.
  **Not checked:** a game start or a raid on Arena 0.6.3 (the test host runs 0.6.1.0.48206, the build machine 0.6.2.0.48473), any second installation or later 0.6.3 build (if a later
  Arena update moves the files again, the affected maps wait for an updated key file), and Arena 0.6.2.0.48767, which was not at hand again (1.0.0's files were checked on it; 1.0.1's keep every entry of
  1.0.0's). For developers: the insertion is one scene at BuildSettings index 135 (`Arena_Woods_TeamFight_DesignStuff`; 388 to 389 scenes, so the resource files of every scene from 135 on are numbered one higher), and
  three listed files changed size (`Arena_Yard` 635,475,616 to 576,712,224 bytes, `Arena_Yard_TeamFight` 1,321,888 to 4,244,512, `Arena_Sanatorium` 467,380,832 to 480,061,552). The wraps come from a second
  key-source table, `tools/bundle/key-sources.0.6.3.json` (`tools/bundle/key-sources.json` is unchanged), added with the tool's `keys` command; in all four files the 1.0.0 wraps are an unchanged prefix of the
  new list, no bundle was re-encrypted and no content key changed. Record: [docs/progress/arena-update-20261217.md](docs/progress/arena-update-20261217.md).
- **Three bot behaviours stay off on a ported map (a precaution).** Three vanilla brain layers (Enemy Building, Assault Building and the no-target variant of the
  first) belong only to the boss Knight and his two followers (Big Pipe, Birdeye). They switch on when the enemy stands in a numbered zone and then need
  building entrance data that no ported map has, so they would fail every tick. On a ported map they now stay off and those three bots use their other behaviour
  there; every other map is untouched. This was already possible on the four maps whose zones Arena numbers. Read from the decompiled game code and **not run in
  the game with one of those bots** (the test host cannot spawn one without editing its server configuration); no ported map spawns them by itself.

### Changed (internal)

- `IndoorFloorSmoothnessRepairs.cs` (`Classify` takes one depth snapshot on every map; 28 lines, committed on 12 December as `59da19a`); `RainCoverRepairs.cs` changed a comment only.
- New client files `IndoorZoneIdRepairs.cs` (the glue, called from the `Player.Init` prefix once per raid), `IndoorZoneIdModel.cs` (Unity-free rules, linked into the
  tests) and `BuildingLayerGuard.cs` (a Harmony prefix on the three layers' `ShallUseNow`), installed from `HarmonyPatches.cs` (three patches) and called from
  `EnvironmentRepairs.EnsureEnvironmentPrefix`; unit tests `IndoorZoneIdTests` (the model, real-data pins over the nine
  accepted packages, source pins).
- The version is 1.0.1 in both project files, `Plugin.PluginVersion` and `ModMetadata`. The server mod changed only in its version number.
- New tracked table `tools/bundle/key-sources.0.6.3.json` and its test `tools/tests/test_key_sources_arena_063.py`; no compiled file changed for the key files.

### Known limitations

- The release build's host run (GPU-2, default mode, developer mode off, SAIN 4.5.1 installed, the server in its winter season with the Christmas event) covered one
  raid on each of the nine maps (the zone line of each map and, on each of them, the indoor floor pass reading the depth photo once (`cover=snapshot`) and taking under half a second; on Fort, Iceberg, Bowl, Block and Chop Shop a position inside a building read a number above 0 and a
  position in the open read 0; on Bay5 and Air Pit Arena's own numbers inside and 0 outside; Equator and Skybridge Arena's 10), Fort with bots and snowfall (the
  frost came outdoors, ended indoors and stayed away; SAIN's indoor flag read true for a bot in a room and false for a bot in the open; the bots moved and fought), one
  raid on vanilla Factory and the hideout, with no Warning and no Error line of the mod and no line naming the mod in the Unity log. The test host's Arena is 0.6.1.0.48206.
- Not in that run: a game start or raid on Arena 0.6.3 (see the key-file item above: one installation, checked with the key tool only); the building-layer precaution with Knight or a follower; how SAIN's bots behave differently (read from its code) and any other AI mod; the
  DynamicMaps overviews and the developer-mode tools (unchanged since 1.0.0, not opened again); bots on the eight other maps with this build; an ArenaMode match
  (so ArenaMode's own re-measurement of its team assembly is open); an installation of either ZIP over a real 1.0.0 installation in the game (the update ZIP's files were compared with the full ZIP's by an extraction check, no game start followed); the developer key switched off on a host; Fika. The freeze fix was not compared with
  1.0.0 again on the release build (the before and after numbers above are those of 12 December on `59da19a`), and frame times were not measured on the release build, only the pass's own time from the log.
  The author asked for the two fixes (not for the key files) and has not looked at 1.0.1.
- Everything the 1.0.0 entry lists as not verified stays so, the BEAQO items among them.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`. Requirements, supported versions and the nine maps are as in 1.0.0; the key files are 1.0.0's except those of Air Pit, Iceberg, Block and Skybridge, which carry one more entry (above).
- The full ZIP on Pixeldrain as for 1.0.0 (the GitHub release carries the notes, the links, the checksum file and the update ZIP below). Also a small update ZIP,
  `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip` (about 0.7 MB, a file of the GitHub release with its own checksum file; it holds the two DLLs, the four key files and the package `README.txt` and `parts/full.json`), only for a complete 1.0.0 installation: extracted into the SPT folder over it with EFT and the SPT server closed, it gives the same files as the full ZIP (checked by an extraction check on the build machine, not by an installation on a real SPT installation); everybody else takes the full ZIP.
  Upgrade from 1.0.0 with the full ZIP: with EFT and the SPT server closed,
  extract the full ZIP over the installation (it replaces the client and the server DLL, the four key files and the `parts/full.json` manifest; bundles, data files and the other five key files are byte-identical
  to 1.0.0's); nothing has to be deleted, no setting changes, no new player settings. Client and server must be updated together.

## 1.0.0 - 2026-12-03

Full release note: [docs/releases/v1.0.0.md](docs/releases/v1.0.0.md).

### Added

- **Fort, the eighth map** (Arena's `Arena_Prison`, called Fort in Arena's own texts, "Arena: Fort"): a brick fortress by the sea, as the
  loading art shows it. Arena's TeamFight layout: a walled courtyard with casemates and vaulted passages between two team pockets, each behind a
  rising portcullis (both stand open in a plain raid, a mode plugin can hold and release them). Arena's own scenes, materials and colliders, a newly baked
  NavMesh for bots, Arena's room acoustics and ambient sounds, Arena's sea drawn with the game's own water, Arena's per-light flares (94 lamps), Arena's
  grass on by default (27,081 clumps), nine invisible border walls from Arena's own border cubes, two exits (one in each pocket), 4 Player rows and 20 Bot
  rows, Arena's gate and door sounds (released by a mode plugin), 12 score-monitor holders, five loading screens, a banner, an official description and a
  selection marker. Time of day and weather follow the server. **No spectator crowd, no area lights (none in Arena's scenes), no winter look, no loot, no
  scav raids and no ArenaMode entry from this project** (no ArenaMode match was run on it). The author looked at it on 29 November: "Fort bei Tag & Nacht
  passt, nachts etwas dunkel aber stimmig, ist nunmal spärlich beleuchtet" (Fort's look by day and at night as a whole; no single item).
  Separately the author said "Umgebungssounds passen" (the ambient sounds; no map named) and "Namen passen" (the names Arena: Fort and Arena: Skybridge).
- **Skybridge, the ninth map** (Arena's `Arena_Train` family, "SkyBridge" in Arena's own locale, "Arena: Skybridge"): a sunken railway station with a
  concourse, escalators, glass skylights and two platforms with parked trains. Arena's TeamFight layout: a team pocket behind a pair of sliding gates at
  each end (four gates, open in a plain raid). Arena's own scenes, a newly baked NavMesh, room acoustics (37 rooms) and ambient sounds, Arena's per-light
  flares, Arena's grass on by default (2,365 clumps), Arena's area lights (below), two exits, 4 Player rows and 18 Bot rows, Arena's gate sounds, 15
  score-monitor holders, five loading screens, a banner, an official description and a selection marker. The roof glass counts as rain cover and the
  station is roofed almost everywhere. **No spectator crowd, no native water, no loot, no scav raids, no ArenaMode entry from this project.** Its lamp
  level default is 1.0, the author's value ("Skybridge ist nachts etwas hell, habe den Wert auf 1,0 gesenkt und würde sagen der passt"; the sentence
  covers its night brightness at that value, not Skybridge by day). A saved lamp value of 0.5 (the older default) or 1.5 (a development start value) moves
  once to 1.0, any other saved value stays (hidden revision key `Lighting (arena_railwaystation)/LampDefaultsRevision`, now 2; the lamp key itself is
  `Lighting (arena_railwaystation)/GlobalLightIntensityMultiplier`).
- **Arena's own area lights on seven maps, on by default** (Equator 2 lights, Air Pit 39, Bowl 30, Iceberg 11, Chop Shop 29, Block 15, Skybridge 160 rows with
  159 built; Bay5 and Fort have none): built at raid time through the game's own area-light class from one small data file per map
  (`arealights/<map_key>/arealights.json`, seven files, plain). What changes on the six older maps, from the developer's look at a few poses: Equator a
  stronger green pool at the atrium's capture point; Air Pit a cool wash on the hall roof and the aircraft and the Chinese lantern lighting the gate under
  it (sixteen small lamp lights and two more lantern lights built, not looked at); Bowl by day slightly lighter shaded sides near its fills, at night next
  to nothing; Iceberg a faint cool wash in the pool hall (eight warm lamp lights at the west entrance and one atrium light built, not seen from a clean
  pose); Chop Shop pools of cool light at the lab lamps and gate signal lights that are red while the gates are held and green after the release; Block
  the chandelier rooms lit instead of black. Two deliberate differences from Arena: negative lights are never built (they turned walkable places flat black
  on the test host; Equator 3, Bowl 1, Skybridge 2 are left out), and the game's scope rule for the distance fade is not modelled (through a magnifying
  scope a light beyond its fade distance stays off). About 0.11 to 0.13 ms per frame on two maps. Developer keys `Lighting (<key>)/AreaLights` (live,
  default on), `AreaLightIntensity` (default 1.0) and `AreaLightFade` (default on), all needing `General/DeveloperMode` (Equator's sit in its Day and Night
  profile sections). The author decided on 29 November, after pictures of Skybridge at night, that they are built on every map that has some ("ja das sieht
  auf jeden Fall besser aus, sollten wir für alle Karten übernehmen, auch die veröffentlichten"), and on 30 November answered "ja ich denke die lichter
  passen alle" (the developer reads it as the lights as a whole; it names no map, light or rule). Nobody compared the result with Arena's own picture.
- **Fort and Skybridge have DynamicMaps overviews** (nine owned overviews in all; two files each under the plugin's own `dynamicmaps` folder). In game on
  DynamicMaps 1.3.0: Fort at five positions, Skybridge at four (29 November).
- Distribution: 27 map bundles and 5 grass bundles, all encrypted, nine key files; 486 files (0.7.0: 424).

### Changed

- **Air Pit's emission ceiling is 2.6 by default** (the author's value, by eye: "mit EmissionCap auf 2,6 sieht es gut aus"): four over-bright lamp materials
  (the three Chinese lamps of the Asian shop, which had blown out to white blobs since the map's first release, the shop's neon, two ceiling lamps and a
  burning barrel) are lowered; every other lamp is unchanged. Developer key `Lighting (arena_airpit)/EmissionCap`. A saved value of 0 (the earlier default)
  moves once to 2.6, any other saved value stays (hidden revision key `Lighting (arena_airpit)/EmissionDefaultsRevision`; unit-tested only).
- **Iceberg's two spawn chandeliers have their own emission ceiling, 2.6** (they glowed as blobs by day and at night; the 157 floor spot lamps that share
  their material are unchanged). Developer key `Lighting (arena_iceberg)/EmissionCapSpawnChandeliers` (0 = they follow the map's cap). The author looked at
  them at 2.6 ("passt so"; no time of day named) and at Iceberg's other lamps ("alle anderen passen").
- **Developer test and comparison switches are ignored outside developer mode** even when an old developer configuration has them on: the gate hold
  (`Spawns/SpawnGateHold`), the score-monitor demo (`Monitors/Demo`), the grass A/B keys (`GrassDrawing`, `GrassArt`, `GrassUpload`), the projector-decal
  switch, the rain-cover experiments (`RainCoverLab (<key>)/DrawTransform`, `CoverAll`) and the test weather mode (`Weather (test)/Weather`); a mode
  plugin's own gate hold is untouched. No public key, default or Bind changed; the four public settings are the same.
- **A quieter log:** a prop type without impact sounds (Books, CardBoard: the known gap stays) no longer logs a Warning; a developer-advice line of the Lighting Lab and the per-object list of the ballistic twin repair moved to Debug
  or developer mode; the server prints one line for the registered maps instead of one per map.
- README, FORGE page and the generated package README name nine maps and the key checks.
- The ZIP grows to about 9.1 GiB (486 distribution files; 0.7.0: about 7.3 GiB, 424 files).

### Fixed

- **Block:** the teardown of the projection decals no longer throws when EFT rebuilt its decal buffers after the port captured them (one Error line in the
  log at the end of some Block raids in 0.7.0; no effect on picture or sound is known). The race did not occur in the test runs of the fix, so the skip
  path is unit-tested only.
- **Iceberg:** ten mirrored acoustic trigger volumes are built without their negative scale (Unity logged a warning line per volume since 0.5.0 when a
  player or bot stood in one; the volumes' boxes were right all along, no effect on sound is known).
- **All flare maps:** per-light flares bind a lamp by position where a scene path repeats a name (Fort needed it: 44 of 94 lamps met the wrong object and the
  whole map had no flares); the other flare maps bind exactly as before.
- **Render order of glass and cutouts on Fort and Skybridge** (found on the first host round; Air Pit already had this rule, now extended to both): a
  transparent shader recorded at the opaque queue gets its shader default back, so Skybridge's roof panes are no longer drawn dark and opaque. The six older
  maps other than Air Pit keep their recorded queue.
- **The selected raid time next to BEAQO 1.1** (Sankese's map pack, `com.sankese.CWMapPort`): with both mods installed, the maps with server time started
  at noon whatever time was selected, and Equator could start at noon after a night selection. BEAQO carries a copy of this mod's `InitWeather` prefix that
  seeds a noon start time for every `arena_*` map. This mod's prefix now runs after that copy (and after any other copy at a normal priority) and, on a
  server-time map, drops the foreign start time (one Debug line, for example `[TimeOfDay] arena_bay5: dropped the start time ...`). Unit-tested (21 cases, six hand
  mutants); not run in the game with BEAQO installed.

### Changed (internal)

- New checks and tools: `tools/extract/extract_arealights.py` (every Release client build needs its output, DllOnly included; the path is staged by the
  csproj target `ArenaMapPortStageAreaLights` and `validate_distribution.py` compares it byte for byte), the descriptor flag `HasAreaLights` with its sidecar
  mirror, `NativeAreaLights` and its Unity-free `NativeAreaLightsModel`, `LocalEmissionCapRepairs` with `LocalEmissionCapModel` and the descriptor table
  `LocalEmissionCaps` (sidecar `local_emission_caps`), `EmissionDefaultsModel` as a per-map history table and `LampDefaultsModel` for Skybridge's lamp default,
  `NativeMultiFlareSourceModel`, `NativeDecalRelease`, `AcousticVolumeNormalisation`, the TWO-pass key creation of a first staging, and the source pins of the
  final audit (`FalseAlarmLogSourcePinTests`, `DeveloperSwitchGatePinTests`, `DebugTidySourcePinTests`).
- Fort and Skybridge entered the registry, every release list, the packer's prose names and the validators in one promotion; their NavMesh decoder for the
  DynamicMaps generator reads the built bundle without the Unity Editor (control on Iceberg: 8,599 of 8,599 triangles).
- The version is 1.0.0 in both project files, `Plugin.PluginVersion` and `ModMetadata`.

### Known limitations

- Fort and Skybridge: raids with and without bots, held gates, the hideout and all nine maps with bots in one process on the test host in development
  states (28 to 29 November), no warning from this mod; the host runs of this release up to 30 November 2026 ran with developer mode on, and the release
  build's own host run was made in the default mode (developer mode off). Not checked for Fort: single sounds by ear, rain, decals and ballistics by hit,
  the border walls by contact, `born-11` beside the terrace fence, the grass by eye in wind and under foot, the sea from other sides and at night, the
  frame cost with the limiter lifted, the flares by eye lamp by lamp and at night, rain under ivy, a missing grass bundle, ArenaMode. Not checked for
  Skybridge: single sounds by ear, Skybridge by day and at dusk, rain under the platform roof, the train roofs and the 95 to 97 grass clumps without support,
  the shader stand-ins one by one, door glass and shop fronts close up, every hall at night (three places seen), the lamp value against Arena's own look,
  the barbed wire by contact, bots at every row, ArenaMode.
- Area lights: Arena's own picture was never compared; a scope beyond the fade distance (known deviation); a shot destroyable lamp keeps its area light;
  the lights on the six older maps were looked at by the developer at a few poses only; not checked: bots, a fight, a respawn, rain and fog with the
  lights, the fallback paths on a host, their look in the default mode (there they were built and removed without a fault on the release build's host run,
  by the log), Fika.
- The final audit's fixes (quieter log, the developer-mode gates): the release build's host run was made in the default mode (developer mode off, a default
  configuration without developer settings: the server's one line, no warning or error in the mod's log, no log line from the four diagnostic hotkeys); the developer-mode tools (the test hold, the
  score-monitor demo) were run on an earlier build of this release with developer mode on; that a developer switch left on in an old developer configuration
  stays off in the default mode rests on code review and unit tests (the test host held no such old configuration). Air Pit's and Iceberg's ceilings were looked at from one
  camera pose each by the developer, and the re-seed of an old saved Air Pit value is unit-tested only.
- BEAQO 1.1 beside this mod: the time-of-day fix is unit-tested only (BEAQO was not installed on the test host). A second overlap is known from reading both
  sources and is unchanged: both mods patch the muzzle-flare mask of the bloom effect with the same code, and by that reading the copy that patches second finds
  nothing left to patch and would log one Warning (`[Flare] expected one native flare seed, found 0; muzzle exclusion disabled`; in this mod's log when BEAQO
  patched first). Not seen in a log, and the picture should not change (not run).
- DynamicMaps 1.3.0 in game: the loader on Iceberg and Factory, the seven older overviews once each (0.7.0) and Fort and Skybridge (29 November). No native
  raid on DynamicMaps 1.2.1 since the loader changed (offline contract check only). Not tested: choosing a pack by hand and its persistence, the minimap and
  peek views, ArenaMode and Domination, a forced load failure.
- EFT's own `errors.log` (the game's `Logs` folder, not the BepInEx log) gets about ten harmless lines per raid on a ported map (EFT's messages about a
  scene without its usual singletons, for example `WeatherObstacle.Instance is null`, `Invalid windSettings`); none reaches the mod's log.
- The key files of Fort and Skybridge have one wrap each (Arena 0.6.2.0.48473); all nine key files unlock on 0.6.1.0.48206, 0.6.2.0.48473 and
  0.6.2.0.48767 (checked on the development tree on 28 and 29 November 2026 and again on the release files on 30 November 2026).
- Still open from 0.7.0 and earlier: Block's single sounds, the grass sway at calm weather by eye and in a scope, a damaged grass bundle on a host, the
  rain drops on the screen on the maps other than Block, Equator and Fort, and the glasses, ripples and wet props in rain by eye on every map, the roar beds at their louder level, Iceberg's ambient sounds and lamp loops, Chop Shop's
  tribune decks and shutter collider, the unchecked spawn-row and exit items, Iceberg's sun shadows at Medium and High, Equator's puddle cache, the missing
  Books and CardBoard impact sounds and Fika compatibility.
- Spectator crowds exist on six of the nine maps (not Iceberg, Fort and Skybridge); lamp flares on Equator, Bay5, Bowl, Chop Shop, Fort and Skybridge;
  overviews on all nine; native grass on Bowl, Iceberg, Block, Fort and Skybridge; native sea on Bay5, Iceberg and Fort; area lights on seven maps. No loot
  and no scav raids.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`.
- One ZIP on Pixeldrain, as for 0.3.0 to 0.7.0 (too large for a GitHub release asset; the GitHub release carries the notes, the links and the
  checksum file). Close EFT and the SPT server and extract the whole ZIP over the installation; keep `BepInEx/config`. There is no DLL-only
  package. From 0.7.0 the ZIP replaces both DLLs, the official map text pack and Block's AI file and adds the files of Fort and Skybridge and the area-light data files of
  seven maps; nothing has to be deleted. No manual configuration changes and no new player settings.
- Requires an installed Escape from Tarkov: Arena (the check is a requirement, not copy protection). Both client and server must be
  updated together: the 0.7.0 server does not know Fort and Skybridge. The ArenaMode contracts (`SpectatorCrowd`, `ScoreMonitors`, the gate done signal) are
  unchanged.

## 0.7.0 - 2026-11-22

Full release note: [docs/releases/v0.7.0.md](docs/releases/v0.7.0.md).

### Added

- **Block, the seventh map** (Arena's `Arena_Yard`, called Block in Arena's own texts, "Arena: Block"): the courtyard of a residential city
  block with apartment houses, a fortified playground tower, parked vans and wrecked cars. Arena's TeamFight layout on about 87 x 174 m: two
  team pockets about 130 m apart, each sealed until its gate opens (a rising facade gondola at the south pocket, two swinging leaves at the north
  pocket; both stand open in a plain raid, a mode plugin can hold and release them), one capture point, Arena's own scenes, materials and
  colliders, a newly baked NavMesh for bots, Arena's room acoustics (19 rooms) and ambient sounds (50 players, 145 clips), 104 invisible border
  walls, two exits (one in each team pocket), 4 Player rows and 18 Bot rows, Arena's gate and door sounds (released by a mode plugin), the
  ScoreMonitors rows (8 of 8 TV holders with a face), Arena's own spectator crowd (27 fans with calls, murmur and reactions), five loading screens,
  a menu banner, an official description and a selection marker on the region map. Time of day and weather follow the server, as on Bay5. No loot
  and no scav raids. **Block has no per-light flares, no native water, no winter or snow look and no ArenaMode entry from
  this project** (whether and when ArenaMode offers it is ArenaMode's decision; no ArenaMode match was run on it). The author looked at and
  listened to the map on 21 November 2026 and approved it as a whole ("sieht gut aus, auch nachts, ist dann halt wie die anderen maps im außenbereich recht dunkel. hört sich gut an, ambient sounds können etwas lauter sein (gain auf 5, range auf 3)"; the statement names no
  single item), and chose its ambient mix by ear: 5 dB, offset 0.1, range 3. On 22 November the author looked at the game again: "Block passt, Regentropfen auch, mir fiel aber gerade auf dass das Gras sich nicht im Wind bewegt, bekommen wir das auch noch hin? beim drüberlaufen wird es zumindest platt gedrückt" (Block as a whole; no single item, not the marker or the overview).
- **Arena's own grass on Bowl, Iceberg and Block, on by default** (113,643, 15,410 and 10,132 clumps), from a fourth encrypted bundle per map
  (`arena_bowl_grass.bundle`, `arena_iceberg_grass.bundle`, `arena_yard_grass.bundle`) that opens with the map's own key. No collision and no footstep or bullet effect; EFT's own trampling presses it flat when walked over. **It sways
  in the wind** (22 November, after the author saw it standing still): EFT's grass shader has wind code but a ported map has no wind calculator to advance
  its phase, so the port advances it as EFT's `WindCalculator` would (strength and direction follow the weather's wind); developer key `Map (<key>)/GrassWind`
  (live, default on, needs `General/DeveloperMode`). Checked on the test host on Block, Bowl and Iceberg by a frame comparison at strong wind (on an earlier build than the release build). No player setting. About 0.13 to 0.27 ms per frame at 1080p with the frame limiter lifted (one sample per view, test host, measured before the sway). The texts that said no grass
  is ported on Bowl and Iceberg no longer hold. **The author saw the grass standing still and asked for the sway; after the sway was added the author wrote "ja das Gras passt jetzt"** (meaning 'yes, the grass is fine now', 22 November 2026; the sentence names no map, weather or view).
- **Rain drops on the screen on every map, on by default.** The game's "camera under rain" flag was false for ever on a ported map; the repair
  answers it from the rain-cover depth photo, so drops run down the screen in rain in the open and not under a roof. The same flag also drives
  the water on glasses, the ripples on wet ground and the rain on wet props (not looked at). Host-run on Block and Equator; it changes the six
  older maps in rain outdoors too. Developer key `Lighting (<key>)/RainUnderRoofCheck` (live, default on, needs `General/DeveloperMode`).
  **The author has seen the drops and found them fine** ("Block passt, Regentropfen auch", 22 November; the sentence names no map).
- **Chop Shop has a DynamicMaps overview** (one ground view with both exit markers; two files in the plugin's own `dynamicmaps` folder;
  tested in game on 14 November with DynamicMaps 1.2.1, before the 1.3.0 loader change).
- **Block has a DynamicMaps overview:** one north-up view of both team pockets and the connected raised routes, with both exit markers.
  Its two files stay in ArenaMapPort's own `dynamicmaps/ArenaMapPort_Yard` folder. Tested on the test host with DynamicMaps 1.3.0 using
  an earlier candidate: five marker positions and headings, including a raised route and the western edge; no MapPort or DynamicMaps warning.
  On 22 November a later build, still earlier than the release build, opened all seven overviews once each in a raid on the test host with
  DynamicMaps 1.3.0, Block at two positions, with no MapPort or DynamicMaps warning.
- **DynamicMaps 1.3.0 support:** the owned-map loader recognizes both 1.3.0 and 1.2.1 APIs, registers maps before preferences and retains
  unchanged map instances so scans preserve the current view. The 1.2.1 adapter has offline checks for this update, not a fresh native raid.

### Changed

- **Block's ambient mix default is 5 dB, offset 0.1, range 3** (the author's, by ear; the computed start value was 3 / 0.1 / 2). A saved
  untouched start mix moves once; any other saved mix stays (hidden revision key `Audio (arena_yard)/AmbientDefaultsRevision`, now at 4; every
  other map only advances its stamp). The move is covered by unit tests; its in-game check was waived.
- README, FORGE page and the generated package README name seven maps, grass, rain and the key checks.
- The ZIP grows to about 7.3 GiB (424 distribution files; 0.6.0: about 5.9 GiB, 396 files).

### Changed (internal)

- New checks and tools: `tools/tests/test_new_map_checklist.py` (lists every per-map table row a registered map lacks),
  `tools/validate/normal_texture_preflight.py` with three reviewed normal-texture rules, `tools/extract/extract_level_borders.py` with
  `LevelBorderBoxRepairs` and its Unity-free `LevelBorderBoxModel`, `tools/extract/extract_grass.py` and `grass_pack.py` (the project's grass pack
  format AMGP v1, read by three readers) with `BundleKeyResolver.TryPeekKey`, the `navmesh_diff.py --split-edge` option, a floor census in
  `extract_ai_anchors`, and the `silent_clips` state of the native contract (Arena's own silent clip, accepted only as pinned by id and name).
- The door ease `outBack` (DOTween ease 27, with its default overshoot) joined every ease surface of the door poses; only that ease interpolates
  unclamped.
- `validate_bundle_roundtrip.py` resolves a MonoScript through its file id (a path id repeats between shared-asset files), with a test;
  `validate_distribution.py` also checks that the staged acoustics files are no copy of a key-source file, and the half-staged-map guard of the
  deploy script also requires a grass bundle where the map has one; `tools/build_remaining.ps1` refuses `yard`; a `.gitattributes` rule covers
  `tools/maps/**/*.json`; the unused `tools/maps/AdditionalMapBuilds.props` is gone.
- The version is 0.7.0 in both project files, `Plugin.PluginVersion` and `ModMetadata`.

### Known limitations

- Block: raids with and without bots and the hideout on the test host, no ArenaMapPort warning; the author's statement covers the map as a
  whole and names no single item, so no sound of it (gate sounds, crowd, murmur, reactions, reverb) is recorded as heard on its own. Not
  checked: the north gate's leaves seen and heard from the north pocket, a long raid with every wave, a player touching a border wall and
  bullets against one, the band south of the play area, the banner, description and loading images on the test host, the 15 distant sun-shadow
  rows at shadow quality Low and at other hours, a respawn that lands on an in-box marker, any ArenaMode match and any Team Deathmatch,
  Domination, Deathmatch, Tactical or Zombies match with its rows. The selection marker is shown at a spot that does not cover another region's
  label (read back on the test host).
- Grass: run on the test host on the three maps by day; not checked: a really missing or damaged grass bundle (unit tests only), a scope view,
  grass shadows off, texture quality Low, TAA off or DLSS and FSR, a respawn in ArenaMode, Bowl and Iceberg at night and in rain, the graphics
  memory, the sway at calm weather by eye (measured only; the author's sentence names no weather), in a scope view (it runs faster there, as in EFT) and in the grass
  shadows, and a respawn or camera replacement (the sway phase restarts).
- Rain drops: host-run on Block and Equator only; not checked: the other five maps, light rain, glasses, ripples and wet props by eye, the
  outdoor season footstep layer outside the test host's season, a respawn in ArenaMode.
- DynamicMaps 1.3.0 in game: the loader on Iceberg and Factory (20 November), Block at five positions (21 November) and
  all seven overviews once each on a later build (22 November). No native raid was run on DynamicMaps 1.2.1
  since the loader changed (offline contract check against its DLL only). Not tested: the minimap and peek views, ArenaMode and Domination.
- Block's key file has one wrap (Arena 0.6.2.0.48473) and was checked on 0.6.1.0.48206, 0.6.2.0.48473 and 0.6.2.0.48767; the older maps' key files are
  unchanged by the staging and were checked for 0.6.0 on four Arena builds.
- Still open from 0.6.0: the roar beds at their louder level, Iceberg's ambient sounds, lamp loops and gate sounds and the gate and door sounds
  of every map were not listened to; Chop Shop's tribune decks, rain-depth readback and equator shutter collider, the unchecked spawn-row and exit
  items, Iceberg's sun shadows at Medium and High and in the evening, Equator's puddle cache, the missing Books and CardBoard impact sounds and
  Fika compatibility are unchanged.
- Spectator crowds exist on six of the seven maps (not Iceberg); lamp flares on Equator, Bay5, Bowl and Chop Shop; overviews on all seven;
  native grass on Bowl, Iceberg and Block. No loot and no scav raids.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`.
- One ZIP on Pixeldrain, as for 0.3.0 to 0.6.0 (too large for a GitHub release asset; the GitHub release carries the notes, the links and the
  checksum file). Close EFT and the SPT server and extract the whole ZIP over the installation; keep `BepInEx/config`. There is no DLL-only
  package. From 0.6.0 the ZIP replaces both DLLs and the official map text pack, and adds Block's files, the grass bundles of Bowl and Iceberg and
  the overview files for Chop Shop and Block; nothing has to be deleted. No manual configuration changes and no new player settings.
- Requires an installed Escape from Tarkov: Arena (the check is a requirement, not copy protection). Both client and server must be
  updated together: the 0.6.0 server does not know Block. The ArenaMode contracts (`SpectatorCrowd`, `ScoreMonitors`, the gate done signal) are
  unchanged.

## 0.6.0 - 2026-11-14

Full release note: [docs/releases/v0.6.0.md](docs/releases/v0.6.0.md).

### Added

- **Chop Shop, the sixth map** (Arena's `Arena_AutoService`, "Arena: Chop Shop"): a garage hall with a walled street yard, with Arena's
  TeamFight layout (a team pocket at each end, one capture point, four moving gates), Arena's own scenes, materials and colliders, a
  newly baked NavMesh for bots, Arena's room acoustics (7 rooms) and ambient sounds (the summer set; the winter-only loops are not
  ported), two exits, original per-light flares (8 gas lamps), Arena's gate and door sounds for its four gates (released by a mode
  plugin), the ScoreMonitors rows (4 of 4 TV holders with a face), Arena's own spectator crowd (30 fans with calls, murmur and reactions),
  loading screens, a menu banner, an official description and a selection marker on the region map. Time of day and weather follow the
  server, as on Bay5. No loot and no scav raids. **Chop Shop has no DynamicMaps overview, no native water and no winter or snow look.**
  The sound mix of its ambience is a computed start value; the author listened to the map on 14 November 2026 and asked for no change ("passt alles"; the
  statement covers the map as it was played and names no single item).
- **More Bot spawn rows on all six maps** (Chop Shop 16, Equator 16, Bay5 16, Iceberg 17, Air Pit 20, Bowl 21; 39 rows appended, the
  Player rows stay at 4 per map). Existing rows are byte for byte unchanged (ArenaMode compiles six of them in by id and coordinates). The
  rows widen the pool a mode plugin can place bots and pickups from; ArenaMode's Team Deathmatch and Domination use their own points.
  The developer tool `tools/validate/spawn_coverage.py` measures them.
- **Exits stand inside the team start areas, with their green flares** (every map; Equator's already did). A player in a plain raid now
  spawns a few metres from an 8-second exit; Air Pit's north gate cannot be reached in a plain raid until a mode plugin releases its
  passport gates. Bots never trigger exits; in the two ArenaMode Team Deathmatch runs on Bowl and Iceberg, ArenaMode hid the extraction and nobody
  extracted. Exit names are unchanged.

### Changed

- **The roar beds are exported 6 dB louder** (-26 dBFS RMS instead of -32) and the developer key `Spectators/ReactionBedVolume` is back at
  1.0. A saved 2.0 moves once to 1.0 (hidden revision key `Spectators/ReactionBedDefaultsRevision`); any other value stays. **This
  level has not been listened to.**
- **Iceberg's lamp limits are 4.6 (ceiling) and 1.8 (floor)** instead of 4.8 and 1.9 (the author's change of 7 November, by eye). A saved
  4.8 / 1.9 pair moves once; a tuned pair stays (hidden revision key `Lighting (arena_iceberg)/EmissionDefaultsRevision`). An Iceberg
  raid of the release build on the test host ran with 4.6 / 1.8 (5 materials capped, 15 lifted); the log line of the one-time move from
  4.8 / 1.9 was not captured.
- **Gunshot reverb in the big halls is weaker and much shorter.** The author found it "ein wenig too much" in the main halls of Equator
  and Air Pit under full-automatic fire and, after hearing a first, only quieter version, named the long ringing as the thing to rework.
  The hall class (eight rooms: Equator's atrium and its 40 m service corridor, Air Pit's main hall and passport hall, Bay5's SpawnBuilding1, Bowl's fan zone, Iceberg's cafe room and Chop Shop's main room) now has an
  invented room table with concrete-block walls instead of concrete, an acoustic-tile ceiling instead of concrete and less clutter (0.2
  instead of 0.4). Measured with the developer reverb pulse on the test host, 0.5.0's table against the new one in the same raid, in the
  main halls of Equator and Air Pit: in the first part of the tail (0.35 to 0.7 s) the level is 8 to 10 dB lower at 1500 Hz and 13 to 17 dB lower at 400 Hz; from
  1.5 s after the shot it is about 32 dB lower in Air Pit at 1500 Hz and elsewhere at or near the noise floor of the measurement (at least
  36 dB lower in Equator at 1500 Hz, at least 29 and 24 dB at 400 Hz). Read from those windows, the decay time falls from about 6.5 s to
  about 2.5 s at 1500 Hz and from 9 to 14 s to about 3 to 3.5 s at 400 Hz: the old table rang longest in the low end. Bay5's spawn
  building, the loudest of the three measured halls, starts about 20 dB (1500 Hz) and 25 dB (400 Hz) lower. Shops and steel bodies are unchanged; at 1500 Hz a big hall now decays about as fast as a shop and is quieter, in the low end
  it still rings longer. A developer configuration that still holds an untouched earlier hall table moves once to the new one (hidden
  revision key `ShotAcousticsLab/HallDefaultsRevision`); a tuned table stays. The author listened to this table on 14 November 2026 and approved it ("passt so").
- **Air Pit package v10:** a floating board above two crates is left out; the crates stay. Two of Air Pit's bundles differ from 0.5.0's,
  so the ZIP overwrites them.
- **Chop Shop's crowd textures join the shared set** (123 to 135 images, 12 new). The five crowd graphs and the shared texture manifest
  ship together; extract the whole ZIP, never a part of it.
- **DynamicMaps overviews:** the exit markers of Bay5, Air Pit, Bowl and Iceberg moved with the exits. Chop Shop has no overview.
- The ZIP grows to about 5.9 GiB (396 files; 0.5.0: about 5.0 GiB, 359 files).

### Fixed

- **Sunlight on far walls beyond the shadow distance.** Unity's sun shadows end at the shadow distance, and beyond it EFT keeps the
  sun out only with proxies that belong to a level-of-detail group. Chop Shop's hall (58 x 48 m) is wider than that distance and showed a
  sunlit patch with a curved edge on its far walls that followed the view; its two shadow hulls are now enrolled and the patch is gone
  (the author reported the patch; checked on the test host with a live on/off control). Iceberg's cafe
  had the same leak at shadow quality Low: low morning sun through the cafe's east glazing lit the lobby
  behind it, and 0.5.0 has that leak at Low (Ultra showed none); the cafe's three shells are now enrolled (checked on the test host at Low
  and at Ultra). Medium, High and evening hours were not checked. New developer keys `Lighting (arena_autoservice)/RoofDistantShadows`
  and `Lighting (arena_iceberg)/RoofDistantShadows` (default on; Equator's key is unchanged).

### Changed (internal)

- New developer tools `tools/validate/spawn_coverage.py` (spawn rows against ArenaMode's 25 m rule, exit placement rules R1 to R5) and
  `tools/validate/distant_shadow_census.py` (which shadow proxies are unreferenced by a level-of-detail group), with tests.
- The gate-doorway probe of `SpawnGates` measures 0.5 m above a gate's bottom and counts a missing NavMesh as inconclusive (Debug verdicts
  only; no gameplay change). Equator's roof-shadow repair became the descriptor-driven `RoofShadowRepairs`.
- The version is 0.6.0 in both project files, `Plugin.PluginVersion` and `ModMetadata`.

### Known limitations

- Chop Shop: raids on the test host with and without bots and the hideout afterwards, no ArenaMapPort warning; the author listened to
  the map on 14 November and said everything fits (the statement names no single item; the ambient mix stays a computed start value); not
  listened to: the louder roar beds; not checked: whether a player can climb the
  tribune decks above the hall, the rain-depth readback, the equator shutter's collider against its detail levels seen from the east
  shop, a raid with ArenaMode from this project, and which faction starts at which end (copied from Bowl). The selection marker was moved
  twice at the author's request and checked on the test host's selection screen. No winter set (the author's decision: summer is enough).
- The appended spawn rows and moved exits ran in plain raids on all six maps (no warning, every marker on the NavMesh) and in two ArenaMode
  Team Deathmatch runs (Bowl and Iceberg). **Not checked:** a respawn that lands on an in-box marker; Team Deathmatch on Chop Shop, Air Pit
  and Bay5 with the new exits; any Domination, Deathmatch, Zombies or Tactical match with the new rows; the flares from across a map, at
  night or in rain, and their sound; bots spawning at each of the 39 new rows; walking to Chop Shop's west exit (reached by teleport only).
  Iceberg's two exit boxes contain stage markers, so a first spawn can stand 1.6 m from the flare and be tinted green.
- Iceberg: the one-time re-seeds of the lamp limits and the roar-bed volume have unit tests; on the test host both revision keys read 1
  and the values 4.6 / 1.8 and 1.0, but the log lines of the moves were not captured.
  The 0.5.0 limits that remain: its ambient sounds, lamp loops and gate sounds were not listened to; no crowd and no per-light flares.
- Gate and door sounds were checked in the log only; no listening to them is recorded on any map (the author's statement about Chop
  Shop names no single item); the exit lamps were checked by reading their
  state; Equator's puddle cache and the rain-driven puddles are unchecked; EFT's sound bundle has no impact sounds for Books and CardBoard
  props; Fika compatibility has not been verified.
- Spectator crowds exist on five of the six maps (not Iceberg); lamp flares on Equator, Bay5, Bowl and Chop Shop; overviews for all but
  Chop Shop. No loot and no scav raids.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`.
- One ZIP on Pixeldrain, as for 0.3.0, 0.4.0 and 0.5.0 (too large for a GitHub release asset; the GitHub release carries the notes, the
  links and the checksum file). Close EFT and the SPT server and extract the whole ZIP over the installation; keep `BepInEx/config`. There
  is no DLL-only package. From 0.5.0 the ZIP replaces both DLLs, adds Chop Shop's files and replaces the crowd graphs and the shared
  texture manifest together. No configuration changes and no new player settings.
- Requires an installed Escape from Tarkov: Arena (the check is a requirement, not copy protection). Both client and server must be
  updated together: the 0.5.0 server cannot read the five-entry official map text pack. The ArenaMode contracts (`SpectatorCrowd`,
  `ScoreMonitors`, the gate done signal) are unchanged.

## 0.5.0 - 2026-11-07

Full release note: [docs/releases/v0.5.0.md](docs/releases/v0.5.0.md).

### Added

- **Iceberg, the fifth map** (Arena's `Arena_Sanatorium`, "Arena: Iceberg"): a multi-storey resort hotel with a rotunda on a rocky
  canyon, with Arena's CheckPoint layout (two team pockets behind sliding gates at the east and west ends, capture points A, B
  and C between them), Arena's own scenes and colliders, a newly baked NavMesh for bots, room acoustics and ambient sounds, two
  exits, native sea water as on Bay5, a DynamicMaps ground-level overview, Arena's gate and door sounds and the ScoreMonitors
  rows (4 of 6 holders with a face). Its very bright lamps are held to a ceiling of 4.8 and its dim ones lifted to a floor of
  1.9 once per raid (values chosen by the author by eye; originals restored at raid end) instead of lowering the bloom for
  the whole map. Iceberg has **no spectator crowd** (so no calls, murmur, roar layer or reactions) and **no per-light flares**;
  grass, tree wind and snow are not ported; no loot and no scav raids. Its ambient sound mix and gate-sound level are
  start values that nobody has listened to yet. Bundles are encrypted like the others (keys built for Arena 0.6.1.0.48206,
  verified on 0.6.2.0.48473; the 0.6.0 check exists only for the four older maps).
- **Crowd reactions for mode plugins.** The public class `ArenaMapPort.Client.SpectatorCrowd` has eight members now
  (`ContractVersion` still 1, the four older members unchanged): a plugin can claim the reactions and ask the spectators to
  answer Approve, Disapprove, TakeCover, Start or Finish with a strength, using 70 of Arena's own fan reaction clips (one to
  three voices, spatial, the random calls pause for a moment). ArenaMode 0.4.0 and later uses the contract and drives the reactions from its match events; nothing reacts in a plain raid without a mode; the developer setting `Spectators/ReactionDemo` (needs `General/DeveloperMode`) runs a test cycle. No player setting.
- **Roar layer.** A reaction also plays one of Arena's three Cheer crowd beds (Approve, Start, Finish) or three Angry beds
  (Disapprove) from the stands, with a 0.3-second attack, a 1.5-to-5-second hold and a 2-second release. Four maps (those with a
  crowd), only when a reaction is asked for.

### Changed

- **The crowd murmur is Arena's neutral in-match bed** (79.5 seconds, mono, smoothed loop seam, at the level of the 0.4.0 murmur)
  instead of the post-match recording; the author chose it after listening to both. A reaction does not lift it (the
  roar layer plays Arena's Cheer and Angry beds instead; the lift of an earlier unreleased build was removed). Playing it from the stands is the port's choice: Arena carries it on emitters that are inactive in
  the imported scenes. The old `arena_fans_ambient_postmatch.wav` is ignored if it is still in the folder after an update and may be deleted.
- The ZIP grows to about 5.0 GiB (359 files; 0.4.0: about 3.6 GiB, 256 files).

### Fixed

- The Arena installation check tolerates a missing launcher uninstall stub (`Uninstall.exe` at the root of the Arena
  folder; also any size when it is present). A player's antivirus had quarantined it after every reinstall, and the check
  refused the whole installation with `ARENA_INCOMPLETE` (`1 of 15,351 files ... Uninstall.exe: missing`) although the
  maps never read that file. Every other listed file is still required with its listed size; a tolerated absence is named
  in the `[Arena]` log line (`..., Uninstall.exe missing (tolerated)`). It is a fixed exception like the existing BattlEye
  and `Logging.config` size tolerances, not a setting.

### Known limitations

- Iceberg: no raid as a player from the west pocket, no bot raid beyond a few minutes, no extraction and no gate hold and release with moving
  doors have been run; its ambient sounds, lamp loops and gate sounds were not listened to; the look was judged by the author by eye only.
  The cafe olive tree and the canyon rocks were not looked at in game.
- The crowd reactions ran on the test host with the developer demo (2 November) and the author listened to the demo cycle with the roar layer on
  7 November ("sounds good"); that is not a review of each clip. The roar layer ran on Equator and Bowl only; the cut of one roar by the other
  kind and the retrigger are covered by unit tests only. ArenaMode 0.4.0 and later has adopted the contract.
- Gate and door sounds were checked in the log only on every map and have not been listened to. Bay5's gate sounds were never in
  range during a test; the exit lamps were checked by reading their state, not by eye.
- Equator's puddle cache and the rain-driven puddles have not been checked in game, and the splash sound has not been listened to
  on any map.
- EFT's own sound bundle has no impact sounds for the Books and CardBoard prop types (on Equator 39 props stay silent when they
  hit something).
- Spectator crowds exist on four maps (not Iceberg); lamp flares on Equator, Bay5 and Bowl. No loot and no scav raids. Fika
  compatibility has not been verified.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`.
- One ZIP on Pixeldrain, as for 0.3.0 and 0.4.0 (too large for a GitHub release asset; the GitHub release carries the notes, the
  links and the checksum file). Close EFT and the SPT server and extract the whole ZIP over the installation; keep
  `BepInEx/config`. There is no DLL-only package. From 0.4.0 the ZIP replaces both DLLs and adds Iceberg's files and the reaction,
  roar-bed and neutral-murmur audio. No configuration changes and no new player settings.
- Requires an installed Escape from Tarkov: Arena. Both client and server must be updated together.

## 0.4.0 - 2026-10-30

Full release note: [docs/releases/v0.4.0.md](docs/releases/v0.4.0.md).

### Added

- **Original animated spectators on all four maps**: Air Pit (99), Equator day/night (99), Bay5 (88) and Bowl (99), with 15
  appearances and original idle/cheering animations at staggered intervals. The missing legacy face cloth uses Arena's current
  half-mask. The crowd is decorative and does not react to match events yet. The 123 shared images decode into about 0.5 GB of
  video memory per raid on every map and building a crowd adds about two seconds to raid loading; a map's crowd
  can be skipped by deleting its `spectators` folder (see the release note).
- **Spectator calls.** Spectators call out using 13 original Arena voice clips, with spatial positioning and room obstruction.
  One call starts every 4 to 8 seconds (the first one 3 to 8 seconds after the raid starts), so calls no longer overlap; the
  limit of two voices at once stays as a guard. Active speakers and recorded voice families do not duplicate. No kill/round-win
  reactions yet.
- **Crowd murmur.** A quiet, continuous murmur of voices plays from every group of spectators on all four maps (two to six groups
  per map, found from where the spectators stand), each from its own spot and fading with distance. It is Arena's own
  crowd-ambience recording, the only one in its files; Arena names it as a post-match sound and its maps carry no crowd ambience,
  so the murmur is an addition of this port. It stays at one level and does not react to match events yet. Mod authors: the public
  class `ArenaMapPort.Client.SpectatorCrowd` (contract version 1: `SetExcitement`, `Excitement`, `IsAvailable`) lets a mode plugin
  raise it by up to 60 percent; ArenaMode does not use it yet (see `docs/progress/spectator-audio.md`). One new audio file of about
  2.6 MB ships in the ZIP. The developer settings `Spectators/CrowdBed`, `CrowdBedVolume` and `CrowdBedReach` need
  `General/DeveloperMode`; there is no player setting. The author listened to the murmur and the new call pauses in play on
  2026-10-30 and approved them.
- **Shared spectator textures.** The crowd textures are stored once for all four maps (about 147 MB on disk). Map and texture
  integrity checks detect mixed or damaged installations.
- **Exit signs light with the gates (Equator, Air Pit).** The exit signs above Equator's booth doors and above Air Pit's
  three front bus doors now cast their small green light while the gates stand open: dark while a mode plugin holds the
  gates closed, on in the first moment of the release, and lit from the start in an ordinary raid. The signs themselves
  were always visible; Arena's wider glow around them is not ported. Checked by reading the lamp state, not yet by eye.
- **Gate and door sounds.** When a mode plugin releases the held gates, Arena's own sounds start at them on all four maps
  (Equator's booth doors, Bay5's roller and depot gates, Air Pit's bus doors and passport lanes, Bowl's BTR, ambulance and
  gates), at Arena's level and out to 30 to 60 m depending on the gate. Most sounds are shortened to fit the faster motion
  of the gates (half of Arena's time by default). Nothing plays in an ordinary raid, where the gates already stand open.
  A new `gate-sounds` folder with the clips (plain audio files) ships beside the DLL; four developer settings under
  `Spawns/` tune the sound (they need `General/DeveloperMode`). Confirmed in the log on Equator, Air Pit and Bowl, not yet
  listened to (see Known limitations).
- **The TV screens can show a mode's timer, team score and alive counts** in Arena's look (its colours, trophy and skull
  icons and the Bender font): 9 screens on Equator, 8 on Bay5 and 6 each on Air Pit and Bowl; the other TVs stay dark.
  Nothing changes without a mode plugin that uses it. Mod authors: the public class
  `ArenaMapPort.Client.ScoreMonitors` (contract version 1) is described in `docs/progress/score-monitors.md`. A new
  `monitors` folder with nine images ships beside the DLL, and the developer setting `Monitors/Demo` shows a test
  cycle without a mode plugin.
- **Puddle footsteps on Equator, Air Pit and Bowl.** Steps on the water puddles use the splash footstep sound on these
  three maps, as they already did on Bay5. On Bowl the bare soil floor counts as ground for the puddles. The Air Pit and Bowl
  caches were checked in the log; Equator's cache and the rain-driven puddles have not yet been checked in game, and the
  splash was not listened to.
- **Four spawn points moved off the navigation edge.** Equator's two southern bot spawns and Bay5's north-west player
  spawn and east-lane bot spawn stood on the very edge of the navigation mesh, and the game pushed at least one of them
  1.5 m inboard at every raid start. They now start 1.3 to 1.5 m further in, where they ended up anyway.

### Fixed

- Avoid a second, misleading `NO_CAUSE` map-error dialog when EFT already reported
  the failure during that loading attempt. Recorded map-file and Arena-installation
  errors still show their specific explanation.
- Late collisions from remaining Arena props after map teardown no longer request the already unloaded
  native sound bundle.
- Equator: a cause of the intermittent short static was found and fixed. One block of the Equator scenes bundle was flagged as
  compressed although it was stored at full size, so the game played its bytes as about four seconds of static in the indoor
  wind clip. The bundle is repaired and every bundle is now checked for such blocks before it is staged. The Equator bundle of
  0.3.0 carries the defect.

### Changed (internal)

- Spectator audio output readback runs only with startup-enabled `General/DeveloperMode`, avoiding the
  diagnostic work in normal play. Scheduling and playback stay unchanged. The output peaks are a developer
  diagnostic: a zero peak with DeveloperMode off means the diagnostic did not run, not that playback was silent.
- The live developer-only `Audio diagnostics/SpectatorCalls` switch isolates crowd calls for hearing
  comparisons without disabling visual spectators or map ambience.
- The late-collision guard is limited to owned Arena scenes and preserves the collision timer; ordinary-map
  behavior and the warnings for missing sound banks during a live raid are unchanged.
- A developer-only noise probe, `Audio diagnostics/NoiseProbe` (`Off`, `Detect` or `Capture`; the key that marks "I just
  heard it" is `Audio diagnostics/NoiseProbeMarkKey`, default Pause), supports locating the intermittent Equator noise. It
  reads the output channels the audio driver delivers (two on a stereo driver under a 5.1 speaker mode) and says how many in
  its start line. It needs `General/DeveloperMode`, adds no public setting and has been run in test raids; its captures led to
  the Equator fix listed under Fixed.

### Known limitations

- Gate and door sounds were checked in the log only and have not been listened to. Bay5's gate sounds were never in
  range during a test; loudness, reach and the fit of the clips shortened to the faster gate motion are untuned.
  The exit lamps were checked by reading their state, not by eye.
- The crowd murmur and the 4-to-8-second pauses between spectator calls are new: they ran on the test host on all four maps
  without a warning and the author approved them by ear on 2026-10-30; their level and reach are a first choice, tunable
  with DeveloperMode.
- Equator's puddle cache and the rain-driven puddles have not been checked in game, and the splash sound has not been
  listened to on any map.
- The Equator static (see Fixed) no longer shows up in recordings made on the test host, and the author confirmed in play on
  2026-10-30 that it is gone. A faint steady hiss and short clicks seen in one recording are not explained by the fix.
- EFT's own sound bundle has no impact sounds for the Books and CardBoard prop types. On Equator 39 props (30 Books: shoes,
  books, blue cups and a road cone; 9 CardBoard: pizza boxes and office folders), and any props of those types on other
  maps, stay silent when they hit something.

### Compatibility

- SPT 4.1.6 / EFT 0.16.9.5-40743; server range remains `~4.1.5`.
- One ZIP on Pixeldrain, as for 0.3.0 (the ZIP is too large for a GitHub release asset; the GitHub release carries the notes, the
  links and the checksum file). Close EFT and the SPT server and extract the whole ZIP over the installation; keep
  `BepInEx/config`. There is no DLL-only package. From 0.3.0 the ZIP replaces both DLLs and the Equator scenes bundle (see
  Fixed) and adds the spectator, gate-sound and score-monitor files.
- Requires an installed Escape from Tarkov: Arena. Both client and server must be updated together.
- Fika compatibility has not been verified. No match-event crowd reactions are included.

## 0.3.0 - 2026-10-24

Full release note: [docs/releases/v0.3.0.md](docs/releases/v0.3.0.md).

### Added

- **New map: Bowl**, the open-air stadium arena from Arena. The sunken stadium field with a crashed Mi-26 in the
  middle, containers and guard towers, and a gated team pocket at the east and at the west end. Two normal
  server-time choices, a progressing day/night cycle, dynamic weather, bot spawns, waves and PMC squads, and two
  extractions (Bowl BTR Gate and Bowl Army Gate). It has its own DynamicMaps overview (ground floor), banner, four
  loading screens and map descriptions in English, German and Russian. The spectator stands are scenery. The
  package now carries four maps.
- **Gates, doors and vehicles stand in Arena's open poses and move with Arena's motion where it has any**, instead of
  being hidden (Equator's booth doors slid a distance worked out from the frame geometry). The open end poses are
  Arena's own, taken from its animation data; where Arena has motion data for a gate, its motion and timing are used
  too, and where it has none a neighbouring gate's numbers or our own stand in (named per map below). In an ordinary
  raid the parts stand in their open pose; a mode plugin such as ArenaMode can still hold them closed and release
  them, and a release plays the motion (a hold puts the parts back at once). Per map:
  - **Bowl:** the BTR, the ambulance and the gate leaves stand at Arena's open end pose, and on a release move there
    over the durations of Arena's animation clips with a smooth ease (Arena's exact curves are not reproduced). The
    parked BTR closes its slot like in Arena.
  - **Equator:** the booth door leaves sit open in their wall pockets and slide with the motion and timing of Arena's
    own door script on a release; the two leaves of the extra door at the far end of the south booth have no script
    of their own and use their neighbours' numbers. The FCK shop's roller shutter is shut again, as in Arena (the
    hall behind it is cut off).
  - **Bay5:** two of the warehouse's roller gates and the one-man door lift into the lintel, and both depot gates
    swing open to the walls (the second one stayed shut before), all on Arena's motion and timing. The two east-wall
    doors behind their barricades and the roller gate behind the tarp stay shut, because Arena moves none of them.
  - **Air Pit:** the three front bus doors open to the pose of the back row, and the back row stands open instead
    of being hidden. Arena has no animation data for the bus doors: the open pose is Arena's, the swing is ours. On
    a mode plugin's release the sixteen passport-control leaves turn open with Arena's own motion and the lamps flip
    from the red X to the green arrow on the booths' pocket side. In an ordinary raid the passport control stays
    shut, as before.
  - Every motion runs at half of its authored time (roughly one to seven seconds, depending on the gate; the bus
    doors' authored 3 s are ours). The developer setting `Spawns/SpawnGateDriveScale` changes that (default 0.5, range
    0.1 to 1.0); it needs `General/DeveloperMode`.
- **Messages that say why the Arena maps are missing.** When the maps are not available the game shows a message at
  the main menu with the reason and what to do (Arena not found or incomplete, an unusable `ArenaInstallPath`, a
  server that does not offer the maps, ArenaMapPort files missing). After a map failed to load it names the cause
  (an Arena build the keys do not match, a missing or damaged map file). Each message ends with a ref code such as
  `ref NO_ARENA`; the README's [If the maps do not show up](README.md#if-the-maps-do-not-show-up) lists every code
  with its fix. Texts in English or German, following the game's language. The new F12 setting
  `General/ShowMapNotices` (default on) hides only the main-menu message, the "still checking" notice and the
  reminder in the location selection; it never turns the Arena check off, and the answer to a failed raid start
  still appears. The server's exact reason comes from a new read-only route of the server mod
  (`/arenamapport/status`: codes only, no paths or file content).
- **Encrypted map bundles and a `keys` folder.** All twelve bundles (scenes, navigation and preset of the four maps)
  are encrypted, and a new `BepInEx/plugins/maschine-ArenaMapPort/keys` folder holds one small key file per map. A
  map's key is derived on your PC from a fixed sample (a few MB) of the Arena resource files that map is built from;
  the key files list those files by path and size and never contain a hash of them. The bundle is decrypted in
  memory while the map loads (no decrypted copy is written to disk). This is a requirement for your own Arena files,
  not copy protection: anyone who has Arena can derive the key or decrypt the bundles, and the art, audio and data
  files beside the bundles stay plain. The overhead is small: on the test PC key derivation takes tens of
  milliseconds per map and decryption adds up to about 0.9 s to a map load.
- **A done signal for mode plugins.** A mode plugin such as ArenaMode can ask when the gates are open instead of
  waiting a fixed time: `SpawnGates.GatesOpen`, `SpawnGates.IsOpening`, `SpawnGates.OpeningSecondsRemaining` and the
  event `SpawnGates.GatesOpened`. `GatesOpen` is true once no hold is outstanding, no opening is in progress and the
  map's navigation is installed; a map without gates never reports open.

### Changed

- **Equator and Bay5 load much faster.** Their scene bundles were stored in a single block that EFT had to unpack
  completely before the raid; they are now chunked like Air Pit's and Bowl's. On the test PC EFT's location load fell
  from about 19 s to about 5 s on Equator and from about 32 s to about 5 s on Bay5.
- **Navigation rebuilt to match the gates.** Equator, Bay5 and Air Pit have a new navigation mesh built around the new
  poses: the gates that stand open are open in it, and Equator's FCK shutter and the Bay5 roller gate behind the tarp
  are walls. Air Pit's south team box now leaves through the three front bus doorways. Checked on the test PC with
  path probes and walks through the opened gates.
- **Gunshot reverb in steel bodies.** A large thick-steel room, such as Bowl's crashed Mi-26, gets the metal room
  class instead of the plasterboard one. The rooms of the other maps keep their classes.
- **The Arena installation check covers Bowl too.** The check of 0.2.3 and its two override paths are unchanged.
- **Server console.** The server's "Arena not found" line is red, and the launcher advice no longer appears twice in
  the same line.
- **Bundle files differ from 0.2.3** for Equator, Bay5 and Air Pit (encrypted; Equator and Bay5 also chunked). The
  maps inside are the 0.2.3 maps plus the changes above.

### Fixed

- Equator's player spawns. The USEC spawn stood in the FCK shop and the other three on the aprons in front of the
  booth doors; all four now stand on Arena's own spawn markers inside the two booths.
- Bay5's second depot gate stayed shut because only the first instance of the gate was opened; both open now.

### Changed (internal)

- Bundle encryption: the `ArenaMapPort.Crypto` project (AES-CTR container, Windows CNG with a managed fallback), the
  `ArenaMapPort.BundleCrypt` staging tool, key files of schema 2 whose key source is a sample of the maps' resource
  streams (it survives the Arena 0.6.0 to 0.6.1 hotfix, which rewrote every level file), staging and validators.
- Every map's bundles are built with chunked compression. The Unity importer reconstructs each mesh from the package
  being built (mesh ids repeat across packages, which gave one development rebuild of Bay5 another map's geometry).
- Door poses: sidecars `tools/maps/<map>.doors.json` (schema 2, generated from Arena's data) mirrored by the map
  descriptors; the NavMesh bake drops only the parts that move; the spawn placement no longer pushes spawns out of
  Equator's booths. The server records the gate and registration outcomes for the status route.
- Client log lines no longer carry a doubled `[ArenaMapPort]` prefix. Importer fixes for Bowl (normal-map policy,
  backface cloth shader, audio groups) and the descriptor flag that keeps its border walls.

### Known limitations

- **Bowl:** no grass (Arena's grass is a GPU-instanced scene that is not ported); the trees have no wind animation,
  and EFT logs `Invalid windSettings` once while a ported map loads (harmless); no lamp flares (its only active flare
  lights belong to the distant city backdrop); the tunnel tarp shows its cloth texture on both sides without Arena's
  reflection; the capture point of Arena's mode lies under the Mi-26 where there is no walkable ground (where
  objectives go is up to the mode plugin).
- Gates, doors and vehicles move without Arena's gate sounds, which are not ported. Only the opening motion is played;
  a hold closes the parts again at once.
- **Arena builds.** The keys cover Arena 0.6.1.0.48206 and 0.6.0.0.47752. An Arena update that changes a map's
  resource files (re-imported textures or meshes, a Unity upgrade) locks that map until an ArenaMapPort package
  carries the key for the new build; the other maps keep working.
- Without the Windows crypto API (Wine, Proton, very old Windows) the client falls back to slower managed decryption,
  logs a warning, and map loading takes noticeably longer (not measured).

### Compatibility

- Tested with SPT 4.1.6 / EFT 0.16.9.5-40743; the server declares `~4.1.5`. Install both the client and the server
  component.
- Needs an installed Escape from Tarkov: Arena, checked as in 0.2.3. Keys: Arena 0.6.1.0.48206 and 0.6.0.0.47752.
- Optional: DynamicMaps (tested with 1.2.1), SAIN, ArenaMode. Fika compatibility has not been verified.
- **Upgrade from 0.2.3:** close EFT and the SPT server, extract the full ZIP over the installation and keep
  `BepInEx/config`. The ZIP replaces the client and the server DLL together, the bundles and the new `keys` folder;
  there is no DLL-only package (an older client cannot open the encrypted bundles, and this client needs the `keys`
  that belong to them). A server of an older version cannot give the reason for missing maps. The package grows from
  about 2.0 GiB to about 3.4 GiB (Bowl is new, and the chunked Equator and Bay5 bundles are larger).

## 0.2.3 - 2026-10-19

Full release note: [docs/releases/v0.2.3.md](docs/releases/v0.2.3.md). Deleted on 2026-11-07 (release, tag and downloads); as the oldest
version that was downloadable, 0.2.3 lists the whole package.

### Added

- **Air Pit**, **Equator** (Day and Night) and **Bay5** from Escape from Tarkov: Arena, with imported geometry,
  materials, lighting, audio, collision and navigation plus map-specific repairs. Bot spawns, waves and PMC squads;
  Air Pit has two gates as extractions. Equator Night has an optional natural appearance
  (`Appearance/NaturalEquatorNight` in F12).
- Optional DynamicMaps overview maps for all three maps, original map descriptions in English, German and Russian,
  and per-room gunshot reverb with invented room data (switchable per map with `General/DeveloperMode`).
- Spawn gates for mode plugins: a plugin such as ArenaMode can keep the team spawn enclosures closed until the fight
  starts.
- **Arena installation check.** The server registers the maps and the client loads their files only when an
  installed Arena is found and checked. It is found through the launcher's entry in the Windows registry and checked
  by names and sizes against the launcher's file list (no game data is read, nothing is sent anywhere). Both
  components log the result at Info. If Arena has no launcher entry, `General/ArenaInstallPath` (client) and
  `config/arena-install.json` (server) name its folder; an override is checked exactly like the automatic path, and
  nothing turns the check off.

### Changed

- The maps now require an installed Escape from Tarkov: Arena, which is sold separately from Escape from Tarkov. The
  check is a good-faith installation check at SPT's own level, not copy protection.

### Fixed

- Weather errors on Equator after raids on other maps in the same session (repeated weather, distant-shadow and
  ambient-highlight errors in the log): the ported map's cached sky is registered again with EFT's sky provider.

### Known limitations

- No loot and no scav raids; Arena's match rules and respawns come from ArenaMode, which is installed separately.
- The Arena check compares file names and sizes, not file contents.
- The per-room gunshot reverb uses invented room data.
- Air Pit's DynamicMaps overview shows the ground floor only.
- In an ordinary raid Air Pit's closed passport control stays the northern limit of the play area; a spawn-gate hold
  that nobody releases opens after five minutes with a warning.

### Compatibility

- Tested with SPT 4.1.6 / EFT 0.16.9.5-40743; the server declares `~4.1.5`. DynamicMaps integration tested with 1.2.1.
  Fika compatibility has not been verified.
- Needs an installed Escape from Tarkov: Arena (see Added).
- Install by extracting the full ZIP into the SPT installation, merging `BepInEx` and `SPT_Runtime`, with EFT and the
  SPT server closed; keep `BepInEx/config`. There is no DLL-only package. The client folder is
  `BepInEx/plugins/maschine-ArenaMapPort`, the server folder `SPT_Runtime/user/mods/ArenaMapPort`.
