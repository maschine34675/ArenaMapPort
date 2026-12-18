# Release 1.0.1 preparation - 2026-12-17

A small update to 1.0.0 (published 2026-12-03): two fixes (the indoor zone numbers and the freeze fix of 12 December), one precaution (the building brain layers) and
key files for Arena 0.6.3.0.49246. This record holds what the preparation of 2026-12-17 did: the three builds and why each replaced the one before, the Arena 0.6.3
finding, the gates of the release build, its deploy and host run, the Error line of another mod, the cut, what is not verified, the lead's decisions and the open steps.
**Nothing is published:** no VirusTotal scan, no upload, no tag, no merge into `main`, no push, no GitHub call. 1.0.0 stays the published release. Publication waits for
the user's explicit word. Branch `fix/indoor-zone-ids`; `main` = `origin/main` = `c12e3c4`; the branch is six commits ahead of `c12e3c4` with the commit that carries this
record, none behind.

**Whose word this step rests on.** User, 2026-12-17, after the lead's offer to build the indoor-zone fix as 1.0.1: "ja, bau den fix als 1.0.1". The LEAD reads it as the word to
PREPARE 1.0.0's successor (build, tests, version, texts, release build, gates, host run, cut). That reading is the lead's; the sentence is not the publication word and nothing here
treats it as one. Earlier the same day the user wrote about the player's report of 15 December: "da der nutzer sich nicht mehr gemeldet hat lag das problem vermutlich wo anders, aber
ziemlich sicher nicht beim winter effekt. inwiefern verhalten sich bots in innenräumen denn anders? würde es dann nicht eh sinn machen das zu fixen?" That sentence says the user's
view that the player's problem probably lay elsewhere, and asks a question; it is not a word about a release. Nothing else was said by the user about
1.0.1, and the author has not looked at anything of 1.0.1 (not the zone numbers, not the freeze fix, not the key files). The release form is that of 1.0.0: one whole ZIP on Pixeldrain
with its `.sha256`, a GitHub release with the note as its body and the checksum file as its only asset, tag `v1.0.1` on the publication commit.

## State in one table

| what | state |
|---|---|
| Build commit | `4a43e68` (`4a43e68a4fd521ee4493bd2e109e6bb793041bb2`), branch `fix/indoor-zone-ids`, five commits after `c12e3c4` (`817632d`, `94c06c5`, `8913dad`, `efe17cb`, `4a43e68`); the records commit comes after the cut. `main` = `origin/main` = `c12e3c4`, nothing pushed, no tag |
| DLLs | both `1.0.1+4a43e68a4fd521ee4493bd2e109e6bb793041bb2`; client 1,593,856 B, SHA-256 `27fa7ab5141b338bc104966ea4a319a3f15d0f9ba3c69223eefb4e12121e59eb`; server 197,632 B, SHA-256 `2837623509cbeb66db02e1bf950f2aaad3f929412fcf1f04536ee68df1f53fad` |
| Staged dist | 486 files, the same count as 1.0.0; against the manifest of the published 1.0.0 ZIP: 480 identical, 6 differ (the two DLLs and the key files of Air Pit, Iceberg, Skybridge and Block), none missing, none extra |
| Gates on the build commit | client Release build WITHOUT DllOnly and server build clean; .NET 4,304 of 4,304; `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`; `VERIFY_KEYS 27 of 27` (three Arena builds); `OPENED 15 of 15 bundles` on Arena 0.6.3.0.49246; the DynamicMaps checks; the full Python suite: `Ran 4342 tests in 3518.554s`, `OK (skipped=93)` (17:54:45 to 18:53:44, HEAD `4a43e68` and a clean tree at start and at end) |
| Host run of the build commit | GPU-2, 17:58 to 18:15, default mode, one EFT process: Fort with bots, the eight other maps and vanilla Factory in a scenario, the hideout; 2 Info, 2,179 Debug, 0 Warning and 0 Error lines of the mod |
| Cut | `work/releases/1.0.1/pixeldrain-4a43e68/maschine-ArenaMapPort-1.0.1.zip` (9,804,427,406 B, 9.13 GiB), SHA-256 `8d77a075e6192e620bdd8bfeea997f83d4db2a6d963884d8d5b3d39fec1be5ee`; cut at 18:53 to 18:56 on 2026-12-17; extract-check `486 files identical to dist, 4 generated entries ignored` and verify-only `RELEASE_ZIPS_VERIFIED 1.0.1 (single ZIP)` |
| GPU-2 and `dist/` | both carry the release build `4a43e68` (client, server, the four key files); developer mode off on GPU-2 |
| Not done | VirusTotal scan, Pixeldrain upload, the links and dates of the release note, the publication commit, the merge into `main`, the tag, the push, the GitHub release: all on the user's explicit word |
| Not verified | any game start or raid on Arena 0.6.3.0.49246; the building-layer precaution with Knight or a follower; see "What is not verified" |

## 1. What 1.0.1 contains

Read `git log v1.0.0..HEAD` before writing release texts: `main` carried a fix that was never released, and the first texts missed it (section 3).

- **Fix: indoor zone numbers** (code `817632d`, record [indoor-zone-ids.md](indoor-zone-ids.md)). On Fort, Iceberg, Bowl, Block and Chop Shop Arena's data gives the indoor zones no number,
  so for everything that asks the game "is this player inside?" every room counted as outdoors. The client numbers those zones once per raid, one number per building (Fort 3, Iceberg 2,
  Bowl 8, Block 9, Chop Shop 1). Equator, Skybridge, Air Pit and Bay5 keep Arena's numbers as authored. The player-visible case is the winter event's frost; AI mods that read the number are the other.
- **Fix: the freeze a few seconds into every raid** (`59da19a`, 2026-12-12, on `main` since then and never released; record [indoor-cover-snapshot.md](indoor-cover-snapshot.md)). The indoor floor
  classification reads the depth photo once instead of once per sample. The code is the 12 December build's and was not touched in this preparation.
- **Precaution: the building brain layers** (`BuildingLayerGuard`, in `817632d`): `ControlBuildingLayer`, `AssaultBuildingLayer` and `ControlBuildingNoTargetLayer` stay off on a ported map.
  Read from the decompile; never run with the boss Knight or a follower.
- **Key files for Arena 0.6.3.0.49246** (`efe17cb`, record [arena-update-20261217.md](arena-update-20261217.md)): the key files of Air Pit, Iceberg, Block and Skybridge carry one appended
  wrap for that Arena build. No bundle, data file or setting changes; no content key changed.
- Version 1.0.1 in both csproj files, `Plugin.PluginVersion` and `ModMetadata`; the server mod changed only in its version number.

## 2. Three builds, and why each replaced the one before

The packer records `git rev-parse HEAD` as `source_commit` in the ZIP's manifest, needs a clean tree and generates the package README.txt from its own text, so **the commit that
carries the final package README text IS the build commit**: a change of a compiled file or of that text means a new build commit, the gates, a host run and a new cut; a records-only or
release-note-only change does not.

1. **`94c06c5`** (version and first texts). Its texts said that 1.0.1 is "one fix and one precaution, nothing else", which was wrong: `59da19a` was on `main` and unreleased. Superseded by `8913dad`
   before any cut. What it showed on its way: 484 of 486 staged files identical to 1.0.0's, only the two DLLs differing (true only for that build); on its host run only one bot carried a SAIN component.
2. **`8913dad`** (texts corrected: two fixes, one precaution). Gates, a host run on GPU-2 and a cut were made on it (client SHA-256 `1e9087d74c42a60437a12425bcfac8b96044d036a586fd948b7f0f683ff2bf97`,
   server `fbf73799d597829a09797dc3d4290303cbc533239bbaa0613c1371df0fd564dd`). The release gate `verify-keys` on every Arena build at hand then gave **23 of 27**: five of nine on the one installation of
   Arena 0.6.3.0.49246 (section 4). Its key files are 1.0.0's, so four maps do not open on Arena 0.6.3.0.49246 with that ZIP. Superseded by `4a43e68`; its cut is kept as a fallback (section 8).
3. **`4a43e68`** (texts for the four updated key files; the second key-source table and its record `efe17cb` come just before it). No compiled file differs from `8913dad`: `git diff 8913dad 4a43e68 --stat`
   names only texts, the key-source table, the packer prose and tests. Both DLLs were rebuilt from it for the new version suffix. This is the BUILD COMMIT of 1.0.1.

## 3. The finding that changed the build: the texts left out a fix

(2026-12-17, afternoon; also in [indoor-zone-ids.md](indoor-zone-ids.md).) The texts of `94c06c5` said "one fix and one precaution". `git log v1.0.0..HEAD` also holds `59da19a`. The texts now say two
fixes and one precaution, with the before and after numbers of 12 December, that a short hitch remains, that the look is unchanged (223,700 points, 0 mismatches) and that ArenaMode's own
re-measurement is open. The code was not changed by this correction.

## 4. The Arena 0.6.3 finding in short

Detail: [arena-update-20261217.md](arena-update-20261217.md). While the gates ran on `8913dad` (15:46), `verify-keys` of the nine staged key files (byte-identical to 1.0.0's) gave 23 of 27: 9 of 9 on the
build VM (Arena 0.6.2.0.48473), 9 of 9 on the test host's installation (0.6.1.0.48206) and 5 of 9 on MASCHINE11's installation, which now holds **Arena 0.6.3.0.49246** (on 2026-12-03 the same share held
0.6.2.0.48767 and all nine unlocked). Failing: arena_airpit (SizeDiffers on `sharedassets324.assets.resS`), arena_iceberg (SizeDiffers on `sharedassets256.assets.resS`), arena_yard (SizeDiffers on
`sharedassets72.assets.resS`) and arena_railwaystation (ArenaFileUnreadable: the file does not exist). Cause, by a read-only survey of names, indices and sizes: Arena 0.6.3 inserts one scene at
BuildSettings index 135 (388 to 389 scenes), so every `sharedassets<N>` file from 135 on is numbered one higher, and three key-source files changed size (`Arena_Yard`, `Arena_Yard_TeamFight`,
`Arena_Sanatorium`). Equator, Bay5, Bowl, Chop Shop and Fort sample only files below index 135 with unchanged sizes. A real client log of 1.0.0 on that Arena build (`LogOutput-MASCHINE11-2026-12-17_10-32-06.log`, read on
GPU-2's share): the installation check passes, `Version 1.0.0 loaded. Maps: ... (nine) ... Arena: found 0.6.3.0.49246.`, `[Notice] availability: arena=verified, offered=9/9`; no raid on a ported map was started in
that session. What a player on 0.6.3 sees with 1.0.0 for the four maps (the raid does not start, one `[BundleKeys]` Error, the notice `KEY_UPDATED` or, for Skybridge, `KEY_UNREADABLE`) is read from the code, not run.

The fix (lead's decision 5, below): a second key-source table `tools/bundle/key-sources.0.6.3.json`, and one wrap appended to each of the four key files with the tool's `keys` command against that installation
(2026-12-17, 17:00 to 17:01; the checks on the staged files ran until 17:09). The five other key files stay byte-identical to 1.0.0's.

## 5. The release build `1.0.1+4a43e68`: gates (VM, 17:38:57 to 17:54:07)

Raw outputs under the ignored `work/tmp/release-101/b3/` (`summary.txt` and one file per gate). The tree was clean before and after (`status-lines=0`, HEAD `4a43e68a4fd521ee4493bd2e109e6bb793041bb2` at 17:38:57 and at 17:54:07).

- **Builds.** Client Release build WITHOUT `ArenaMapPortDllOnly`: exit 0, 0 warnings, 0 errors. Server Release build: exit 0, 0 warnings, 0 errors. Both DLLs `1.0.1+4a43e68a4fd521ee4493bd2e109e6bb793041bb2`; client
  1,593,856 B (1.0.0: 1,588,224 B) SHA-256 `27fa7ab5141b338bc104966ea4a319a3f15d0f9ba3c69223eefb4e12121e59eb`; server 197,632 B (same size as 1.0.0) SHA-256 `2837623509cbeb66db02e1bf950f2aaad3f929412fcf1f04536ee68df1f53fad`.
- **Key files unchanged by the build.** `KEY_FILES_UNCHANGED_BY_THE_BUILD (9 files)`: the staging step (which reads the key store) wrote the nine key files byte-identical to what the `keys` command had written at 17:00 (the store's wraps in the same order).
- **Against the published 1.0.0 ZIP.** Manifest of 1.0.0: version 1.0.0, commit `481c018`, 486 entries. `identical 480 differ 6 only in 1.0.0 0 only in dist 0`, `COMPARE_OK only the two DLLs and the four key files differ`. The six: client DLL 1,588,224 to
  1,593,856 B; server DLL 197,632 B in both; `arena_airpit.json` 2,124 to 3,154 B; `arena_iceberg.json` 1,567 to 2,318; `arena_railwaystation.json` 825 to 1,578; `arena_yard.json` 717 to 1,372. All 32 bundle files (27 map bundles, 5 grass bundles) and the five other key files are byte-identical to 1.0.0's.
- **.NET.** `dotnet test`: `Bestanden! Fehler: 0, erfolgreich: 4304, übersprungen: 0, gesamt: 4304, Dauer: 23 s`.
- **DynamicMaps.** `tools/verify-dynamicmaps.ps1` against the real 1.2.1 and 1.3.0 DLLs: `DYNAMICMAPS_REAL_CONTRACTS_PASSED`, `DYNAMICMAPS_SOURCE_MUTANTS_REJECTED` (12 mutants), `DYNAMICMAPS_MAPPORT_VERIFIED`. `test_dynamicmaps_deploy.ps1`: `DYNAMICMAPS_DEPLOY_TESTS_PASSED 194 cases`.
- **Validators.** `validate_map_descriptors.py` exit 0. `validate_distribution.py` exit 0: `DLL_VERSIONS_OK 1.0.1 client/server source, project and staged binaries`, `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`.
  `validate_bundle_names.py`: `OK -- 27 bundle(s), every internal directory name is unique`. `validate_port.py --distribution` `PORT_VALIDATED` for `arena_prison` and `arena_railwaystation`. `UNITY_LOG_TESTS_OK 8 cases`. `git diff --check` clean.
- **verify-keys.** `VERIFY_KEYS 27 of 27`: 9 of 9 each on Arena 0.6.2.0.48473 (the build VM), 0.6.1.0.48206 (GPU-2's installation) and 0.6.3.0.49246 (the one installation, MASCHINE11's). Arena 0.6.2.0.48767 was not at hand again.
- **The three checks against the Arena 0.6.3.0.49246 installation.** (a) `tools/tests/test_key_sources_arena_063.py` with `ARENAMAPPORT_ARENA_063_DATA` set: `Ran 15 tests in 1.437s`, `OK`. (b) The xunit class `CryptoRealDataTests` with `ARENAMAPPORT_SECOND_ARENA` set to that installation
  (the CLIENT's own `KeyResolver.ResolveFile` over the staged key files): passed, `9 of 9 maps checked against 2 installation(s)`. (c) The tool through the shipped key files only: `OPENED 15 of 15 bundles through the shipped key files on Arena 0.6.3.0.49246` (Air Pit 3, Iceberg 4, Block 4, Skybridge 4).
- `DLLS_UNCHANGED_BY_GATES`: the two DLL hashes read after the gates equal those after the build.
- **Text-pin modules** before the commit of the texts: `Ran 247 tests in 124.436s`, `OK (skipped=1)`.
- **Full Python suite** on the frozen tree `4a43e68` (HEAD and clean tree at start, 17:54:45): `Ran 4342 tests in 3518.554s`, `OK (skipped=93)` (17:54:45 to 18:53:44, HEAD `4a43e68` and a clean tree at start and at end). (For the superseded `8913dad`: `Ran 4329 tests in 3642.178s`, `OK (skipped=92)`, 15:47:59 to 16:49:02.)

## 6. Deploy and start

- Dry run 17:55: `[deploy-to-spt] plan: 486 file(s), 9392.1 MB total -- 0 new, 6 to overwrite, 480 already identical`. `-Confirm` at 17:56:46: `OK -- 486 file(s) copied into D:\SPT41.`
- **Before the game was started** the six changed files on the host were read over the host's share (hashes) and found byte-identical to the staged ones, 10 s after the copy. Why: on the first build a start came up before Syncthing had delivered
  (`disk 1.0.1+94c06c5, loaded 1.0.1+94c06c5`, a Fort raid started on it was left at once and is not part of any run), and `gpu-run deploy-wait` needs a running game, so with the game closed the hashes are the check.
- `gpu-run start --host host2`: ok after 80 s, `17/17 identical` (VM build = host disk = loaded). EFT instance `da7086c8`, started 17:58:04; log `LogOutput-SPT-GPU-2-2026-12-17_17-57-54.log`.
- Server 17:57:43.383: `[ArenaMapPort] 9 maps are available in location selection: Arena: Equator, ... Arena: Skybridge`. Client 17:58:02.012: `[Arena] Escape from Tarkov: Arena 0.6.1.0.48206 at C:\Battlestate Games\Escape from Tarkov Arena (registry; 15,351 files, 76.1 GB verified)`;
  17:58:03.320: `Version 1.0.1 loaded. Maps: ... (nine) ... Arena: found 0.6.1.0.48206.`; the three `[Harmony] patched ...ShallUseNow (release 1.0.1)` lines at 17:58:02.
- Default mode: the plugin's four public settings, `General/DeveloperMode = false`. SAIN 4.5.1 installed; the server in its winter season with the Christmas event.

## 7. The host run (GPU-2, ONE EFT process, 17:58 to 18:15)

### Fort with bots, ONE raid, AI amount High (started about 17:59:10, left 18:01:52; no hand-triggered spawn)

- 17:59:03.702 `[IndoorZones] map=arena_prison zones=45: numbered 45 zone(s) in 3 group(s), ids 1..3 (Arena numbers none; merge gap 2 m)`.
- 17:59:31.534 `[IndoorSurface] map=arena_prison ... elapsedMs=113`; `[IndoorFloorSmoothness] ... classified: floorLike=503 indoor=269 materialClones=506 ... cover=snapshot snapshotMs=27`.
- Test weather: rain 0.8, clouds 1 (winter: snowfall); godmode on for the test player.
- Player at the south spawn (-0.9, -0.46, -107.86): number 2, IsInside true, Environment Indoor, frost radius 1.0 (none) (18:00:07.8).
- **SAIN's flag** (`SAIN.Components.BotComponent` -> `Memory.Location.IsIndoors`) with the game's number and Environment, four SAIN bots (the PMC squad), each reading in one frame. Three dated readings:
  - 17:59:46.4 (14.9 s after the floor pass): all four in the open, false / number 0 / Outdoor, at (-14.40, -0.42, -84.35), (-20.69, 1.44, -80.76), (-15.20, -0.41, -85.92) and (-10.67, -0.42, -89.00). One of them ("J0nathan550") had read true / 1 / Indoor 11.7 s earlier at (-34.20, 0.75, -70.55).
  - 18:00:00.9: "blkdnm" true / 1 / Indoor at (-39.87, 1.09, -69.64); "stella" false / 0 / Outdoor at (-16.29, -0.40, -85.11); "J0nathan550" true / 1 / Indoor at (-35.27, 0.77, -69.84); "IdiotTurtle" true / **2** / Indoor at (-10.48, -0.41, -101.20), the south building: two buildings, two numbers, in the same frame.
  - 18:01:44.6: "blkdnm" false / 0 / Outdoor at (-36.73, 2.01, -36.97); the three others true / 1 / Indoor ("IdiotTurtle" now in the middle building at (-3.96, 4.31, -53.04), number 1: a bot that walked from one building through the open into another carries the new building's number).
- **Frost.** Teleport to the courtyard (-19.5, 2.1, -37.2): number 0, Outdoor; frost radius 0.676 after 16.0 s and 0.325 (the full frame) about 21 s after the teleport (18:00:30.6); still `fort-101c-outdoors-snow-frost`. Teleport into the middle building (5.4, 4.2, -45.8):
  number 1 and radius 1.0 (no frost) 10.0 s after the wait began; it then stayed 1.0 with number 1 for 40.1 s of snowfall (4,507 frames, 354 reads; 18:00:48 to 18:01:28).
- **Bots, 20 s observation** (ended 18:01:11.8): ten bots alive; five moved (a scav 30 m with `SAIN : Combat Layer` 100 percent, the four PMCs 17.4 to 48.5 m of path, SAIN Combat and Squad layers), five scavs stood and turned in the game's `AssaultHaveEnemy` / `AssaultEnemyFar` layers.
  **Two bot deaths** by 18:01:30 (`last death: Игорь Консольщик by IdiotTurtle (MP-133, LeftLeg, 18.4 m), 1 earlier`). The count is the test tool's status line; the earlier death was not read.
- 108.1 fps with ten bots, longest frame 109.8 ms in the last 10 s (limiter on).

### Scenario `indoor-zones-release2.json` (18:02:18 to 18:12:30): `ok 71 steps, 19 expectations`

One plain raid without bots on each of the eight other maps and one on vanilla Factory; every expectation met (the zone line; on Iceberg, Bowl, Block and Chop Shop a spawn row inside a zone box reads a number above 0 and a row clear of every box 0; Bay5 116 inside and 0 outside; Air Pit 10 inside and 0
outside; Equator and Skybridge 10; the floor pass with `cover=snapshot`; Factory no `[IndoorZones]` line; no Warning of the mod; no Unity-log line naming the mod). Report: ignored `work/tmp/env-id/host/run-release3/report.md`.

| map | zone line (time) | floor pass `elapsedMs` | `snapshotMs` | inside / outside, as read |
|---|---|---|---|---|
| Fort | 17:59:03.702 `numbered 45 zone(s) in 3 group(s), ids 1..3` | 113 | 27 | (Fort raid above) |
| Iceberg | 18:02:39.963 `numbered 23 zone(s) in 2 group(s), ids 1..2` | 157 | 41 | (19.0, 5.0, -89.1): 1 / (95.3, 0.8, -89.6): 0 |
| Bowl | 18:03:45.828 `numbered 10 zone(s) in 8 group(s), ids 1..8` | 202 | 45 | (-3.3, 1.8, -32.0): 5 / (50.2, 0.1, -3.2): 0 |
| Block | 18:04:52.776 `numbered 9 zone(s) in 9 group(s), ids 1..9` | 138 | 41 | (6.7, 7.5, 71.6): 7 / (-62.0, 6.2, 54.3): 0 |
| Chop Shop | 18:05:58.958 `numbered 1 zone(s) in 1 group(s), ids 1..1` | 147 | 45 | (-396.0, -3.7, 484.0): 1 / (-338.5, -3.7, 490.5): 0 |
| Bay5 | 18:07:06.888 `left as authored (Arena numbers 13 of 30 zone(s))` | 397 | 29 | (130.0, -3.8, 3.7): 116 / (55.2, -3.9, 53.0): 0 |
| Air Pit | 18:08:13.724 `left as authored (Arena numbers 1 of 2 zone(s))` | 173 | 30 | (-18.1, 0.0, -10.4): 10 / (-14.7, 0.1, -59.3): 0 |
| Equator | 18:09:21.458 `left as authored (Arena numbers 1 of 1 zone(s))` | 179 | 31 | at the spawn: 10 |
| Skybridge | 18:10:27.229 `left as authored (Arena numbers 1 of 1 zone(s))` | 150 | 45 | at the spawn: 10 |

All nine floor passes under 500 ms: 113 to 202 ms on eight maps, 397 on Bay5 (unchanged by the fix, which Bay5 always read as one copy).

### The key files on the host, the hideout, the logs

- The nine maps loaded with the release's key files on the test host's Arena 0.6.1.0.48206: Equator, Bay5, Air Pit, Bowl and Iceberg through their wraps built for 0.6.1.0.48206; Chop Shop, Block, Fort and Skybridge through their wraps built for 0.6.2.0.48473 (their sampled files are identical on 0.6.1).
  That is NOT Arena 0.6.3: the run says nothing about 0.6.3, and the appended wraps were not exercised by it.
- Hideout opened once about 18:14 (screen Hideout after 7.2 s), left with Escape.
- Whole process (`b3/host-log-scan.txt`): the mod **2 Info, 2,179 Debug, 0 Warning, 0 Error.** "Unity Log" at Warning or worse: 11 lines, none names ArenaMapPort: four `Renderer '...' is registered with more than one LODGroup` at Equator's load (`shadow` x2, `refrigerator_drink_door_shadow` x2: the four known lines),
  four `light_CellPlafonds_holder_LOD#` LODGroup lines and one `Can not play a disabled audio source` at the hideout, one `BoxCollider does not support negative scale or size` in Factory (EFT's own object), one Error `Coroutine couldn't be started because the the game object 'MenuScreen' is inactive!` at 18:01:57.757 on the return from the Fort raid (known from earlier records).
  No `extractor_smoke` line in this process. Other sources: HarmonyX 4 Warnings and FixPluginTypesSerialization 3 Warnings at startup (other mods), and one Error of another mod (next section).

## 8. The other mod's Error line (acidphantasm-botplacementsystem)

**What was logged.** `[Error  :acidphantasm-botplacementsystem] TryToSpawnInZonePatch EXCEPTION: ArgumentOutOfRangeException: Index was out of range. Must be non-negative and less than the size of the collection.` with the frame
`BotPlacementSystemClient.Utils.Utility.GetNewValidBotZone ()`, at 18:01:03.642, in the release build's Fort raid, at one of the raid's OWN scav waves (no hand-triggered spawn was used in that raid).

**Cause, READ FROM THAT MOD'S CODE** (its DLL decompiled on the VM, read-only; not run in a debugger). Bot Placement System caps the scavs per bot zone (its setting "Zone Cap", default 2). When a scav spawn goes to a zone that already holds that many scavs it asks for another zone from a list
(`Utility.CachedNonSnipeZones`) that only its patch of the game's NON-wave spawn system fills (`NonWavesSpawnScenario.Update`). The ported maps use the wave spawn system (`OldSpawn` true, `NewSpawn` false in every `base.json`) with all waves in the one zone `BotZone_Main`, so that list is empty there, the lookup
throws, the mod catches and logs the exception itself, and the game's own spawn goes on unchanged (ten to twelve bots spawned in those raids). It depends on how many scavs are alive in the one zone when a wave comes (AI amount High, or extra waves such as the test hook's) and not on the indoor numbers; no run without the zone numbers exists.
**It is not this mod's code and not a change of 1.0.1; nothing was changed for it.** By that reading it happens with 1.0.0 as well; it was NOT run on 1.0.0 (the test host's archived logs with that mod loaded begin on 12 December and hold no Arena raid with that many scavs before 17 December).

**Counts of that line in the host's logs:** 17 December, 11:07 session: 1; 16:03 session (the first prepared build `8913dad`): 5; 17:57 session (the release build): 1.

**Correction (2026-12-17, evening) of the first build's attribution.** The facts of the first prepared build, and the "Earlier" bullet of the release note written from them, said the five lines of the 16:03 session came "at exactly the two hand-triggered test spawns, none at the raids' own spawns" and called
them caused by the hand-triggered hook. That was incomplete: the five lines did coincide with the two hand-triggered spawns of that run (16:09:38 four scavs, 16:12:50 three PMCs requested; Fort raid 2 of that run spawned twelve bots without one), but the release build's Fort raid used no hand-triggered spawn and
still logged one such line at a wave of the raid itself. The test hook is therefore not needed to produce the line; by the reading of that mod's code (not run in a debugger) the trigger is a scav spawn into a zone that is at its cap, which a hand-triggered spawn can also cause. The earlier statement stays in the facts of that run as written; this paragraph is the correction, and the release note was changed to match.

## 9. The cut

From the clean tree at `4a43e68`, after the Python suite ended, into `work/releases/1.0.1/pixeldrain-4a43e68`: `maschine-ArenaMapPort-1.0.1.zip`, 9,804,427,406 B (9.13 GiB), 486 files and 4 generated entries (`writing single ZIP (full): 486 files, 9,848,380,787 raw bytes`), SHA-256 `8d77a075e6192e620bdd8bfeea997f83d4db2a6d963884d8d5b3d39fec1be5ee` (the `.sha256` file and a recomputation agree), cut 18:53:52 to 18:56:03 on 2026-12-17; extract-check `486 files identical to dist, 4 generated entries ignored`; verify-only at 18:56:26 `RELEASE_ZIPS_VERIFIED 1.0.1 (single ZIP)`. The ZIP's manifest `parts/full.json` names `source_commit` `4a43e68a4fd521ee4493bd2e109e6bb793041bb2` and both DLL hashes of section 5; HEAD `4a43e68` and a clean tree before and after the cut. Logs: ignored `work/releases/1.0.1-make-4a43e68.log` and `1.0.1-verify-4a43e68.log`.
1.0.0's ZIP was 9,804,422,999 B with 486 files.

**The first prepared build's cut, a superseded fallback.** `work/releases/1.0.1/pixeldrain-8913dad/maschine-ArenaMapPort-1.0.1.zip`, 9,804,426,255 B, SHA-256 `4326e76da347ff7e1ebb3776d7bc64fabfabdb8d13e6ce74101ab4ed351c8941`, 486 files and 4 generated entries, extract-check and verify-only OK, cut 16:51 to 16:59.
Only the two DLLs differ from 1.0.0 in it, and its key files are 1.0.0's, so Air Pit, Iceberg, Block and Skybridge do not open on Arena 0.6.3.0.49246 with it. It is NEVER uploaded unless the user decides so (the alternative the lead kept: ship it and name the limitation).

## 10. What is not verified

- Any game start or raid on Arena 0.6.3.0.49246: the key files were checked with the key tool and the client's own resolver code against ONE installation; a second 0.6.3 installation; later Arena builds (if an update moves the files again the affected maps wait for an updated key file); Arena 0.6.2.0.48767 again (not at hand).
- The building-layer precaution with Knight or a follower (decompile only; no ported map spawns them and the test host cannot without editing its server configuration).
- How SAIN's bots behave differently with the numbers (its code was read; only the flag and the number were measured); any other AI mod.
- The freeze fix compared with 1.0.0 on the release build (the numbers are those of 12 December on `59da19a`); frame times on the release build (only the pass's own time from the log); ArenaMode's re-measurement of its team assembly.
- Bots on the eight other maps with this build; an ArenaMode match; the DynamicMaps overviews and the developer-mode tools (unchanged since 1.0.0, not opened again); an installation from the ZIP over 1.0.0; the developer key `IndoorZoneIds` switched off on a host; Fika.
- Everything the 1.0.0 records list as not verified (the BEAQO items, an upgrade over an old configuration, ...).
- The player report of 15 December (walls and obstacles on Fort invisible until close) is UNEXPLAINED. 1.0.1 does not claim to fix it; the user wrote on 17 December that the problem probably lay elsewhere and, in the user's words, "ziemlich sicher nicht beim winter effekt" (fairly sure not the winter effect).

## 11. The lead's decisions in this preparation (the LEAD's, reported to the user; not the user's own)

1. Zone numbers per building (merge gap 2 m), only on maps where Arena numbers no zone; Bay5 and Air Pit left as authored.
2. The building-layer guard as a precaution, shipped without an in-game run with those bots.
3. Release form as 1.0.0: one whole ZIP on Pixeldrain, a GitHub release with the note and the checksum.
4. The texts of `94c06c5` omitted the freeze fix of 12 December: corrected, new build `8913dad`.
5. On the release gate's finding (`verify-keys` 23 of 27 on Arena 0.6.3.0.49246): a second key-source table and one appended wrap for each of the four affected key files, made with the tool's `keys` command against the one 0.6.3 installation; the five other key files untouched; `key-sources.json`
   untouched; new build `4a43e68`. Nobody asked for this; the alternative (ship `8913dad` and name the limitation) is kept as the fallback cut.
6. The published 1.0.0 has the same limitation on Arena 0.6.3 and is NOT touched (no keys-only package was made; that is the user's call).

## 12. State after this

GPU-2 and `dist/` carry the release build `4a43e68`; developer mode off. `work/release-keys` holds four appended wraps (17:00): the user's off-VM backup of the key store predates them (the content keys are unchanged, so the old backup still restores every key; the wraps can be re-made with the `keys` command).
Nothing is scanned, uploaded, tagged, merged into `main` or pushed.

## 13. Open, in this order, only on the user's explicit word

1. Compare the SHA-256 of the two staged DLLs with section 5 (`dist/BepInEx/plugins/maschine-ArenaMapPort/maschine-ArenaMapPort.Client.dll`, `dist/SPT_Runtime/user/mods/ArenaMapPort/maschine-ArenaMapPort.Server.dll`). Run **no client or server build before the upload, DllOnly included**, and no `dotnet test` in the main checkout either: it rebuilds the server DLL from a later commit and overwrites the staged one.
2. `python tools/release/scan_virustotal.py --version 1.0.1` (both DLLs).
3. `python tools/release/make_release_zips.py --verify-only work/releases/1.0.1/pixeldrain-4a43e68` (without `--single`; expect `RELEASE_ZIPS_VERIFIED 1.0.1 (single ZIP)`).
4. `python tools/release/upload_pixeldrain.py --version 1.0.1 --release-dir work/releases/1.0.1/pixeldrain-4a43e68 --timeout 300`, its dry run first.
5. `docs/releases/v1.0.1.md`: the placeholders (grep `<[a-z0-9-]+>` and `TBD-AT-PUBLICATION`; `<final-gates>` and `<final-raids>` are filled, the rest stays until here) and the checklist comment; the pin in `tools/tests/test_release_zips.py` (`test_the_texts_of_1_0_1_say_two_dlls_and_four_key_files_differ_and_claim_no_raid_on_arena_0_6_3`) changed with the records commit: it now requires that `<final-gates>` and `<final-raids>` are gone from the note's body and that `<build-commit>` and `<zip-sha256>` are still placeholders, so the publication commit changes those two assertions together with the placeholders (a test file is not in the ZIP and not compiled: no new build commit, as with the pin changes of the 1.0.0 publication commit); the CHANGELOG date ("1.0.1 - unreleased"); the `TBD-AT-PUBLICATION` line of `docs/dist-manifest.md`; the text pin tests (`tools/tests/test_release_zips.py`, `test_changelog.py`).
6. The publication commit (texts and records only; the ZIP and both DLLs name the build commit `4a43e68`, as 1.0.0's and 0.7.0's did: not a mismatch to repair).
7. Fast-forward `main` to it (the branch is six commits ahead of `c12e3c4` with the records commit, none behind).
8. Tag `v1.0.1` on the publication commit (none exists locally or on the remote), push, and the GitHub release "ArenaMapPort 1.0.1" with the note as its body and the `.sha256` as its only asset.
9. Then AGENTS.md, HANDOFF.md and this record get their "published" lines.

If anything in the tree changes before publication: a change of a compiled file or of the package README text means a new build commit, the gates, a host run and a new cut; a records-only or release-note-only change does not.

## 14. User items

The publication word; refreshing the off-VM backup of `work/release-keys` (four wrap lists grew; the content keys are unchanged); the Forge entry; ArenaMode's whitelist pin (it reviewed 1.0.0: its advisory line on the host at 17:58:49 read `Arena whitelist: maschine-ArenaMapPort: version 1.0.1 differs from reviewed 1.0.0`); the superseded cut folders `work/releases/1.0.1/pixeldrain-8913dad` and
`work/releases/1.0.0/pixeldrain-b0a7c8a` and the local branch `feature/v1.0.0` (none deleted without a word); whether anything is said to players of 1.0.0 on Arena 0.6.3 before 1.0.1 is out (four maps do not start for them, read from the code); the unexplained player report of 15 December.

## 15. What this round added to the rules

- Read `git log <last tag>..HEAD` before writing release texts: `main` carried an unreleased fix and the first texts missed it.
- A release gate runs `verify-keys` against EVERY Arena build at hand, and a new Arena build can move scene indices: the gate found the 0.6.3 problem only because an installation of that build existed.
- After a deploy with the game closed, compare the changed files' hashes on the host's share with the staged ones BEFORE starting the game; `gpu-run deploy-wait` needs a running game.
- An Error line of ANOTHER mod in a host log is explained from that mod's code before it is attributed to a test tool or to this mod; the first explanation here was a guess and was wrong in part.
- No `dotnet` run in the main checkout between the release build and the upload (a test run rebuilds the server DLL from the checked-out commit).

## 2026-12-18 - Published

Written in the publication step of 2026-12-18; times are UTC (local time is UTC+1). The sections above describe the preparation of 17 December and stay as history: their "not published", "nothing is scanned, uploaded, tagged, merged or pushed" and the open steps of section 13 are the state before this section. Nothing here was run on a host; every host statement of this release is in the sections above.

### 1. The user's words

- The publication word (2026-12-18): "dann bitte veröffentlichen. geht das dll-only oder sind auch die bundles neu gebaut?". It answers the lead's report of 17 December, which had listed the publication steps (VirusTotal scan, Pixeldrain upload, the release note's placeholders, merge into `main`, tag `v1.0.1`, push, GitHub release). It is the publication word and nothing more.
- The lead answered the question: no bundle was rebuilt, 480 of 486 files are byte-identical to 1.0.0, the two DLLs and the four key files differ (about 1.8 MB).
- The release form. The lead asked in a selection dialog in which form 1.0.1 should be published and offered three options, "Voll-ZIP + Update-ZIP (Recommended)", "Nur Voll-ZIP" and "Nur Update-ZIP"; the first was the lead's recommendation. The user chose **"Voll-ZIP + Update-ZIP (Recommended)"**: the prepared full ZIP (9.13 GiB) for new installations on Pixeldrain, plus a small update ZIP with the six changed files for everybody who already has 1.0.0, built and checked by the lead (extracted over an unpacked 1.0.0 it must give exactly the 1.0.1 file set) and attached to the GitHub release.
- Nothing else was said. The author has still looked at nothing of 1.0.1 (no map, no texts, no update ZIP). The player report of 15 December stays unexplained, and 1.0.1 is not presented as its fix.

### 2. The steps, in order

1. The two staged DLLs were compared with section 5: client `27fa7ab5141b338bc104966ea4a319a3f15d0f9ba3c69223eefb4e12121e59eb`, server `2837623509cbeb66db02e1bf950f2aaad3f929412fcf1f04536ee68df1f53fad`; both equal. No `dotnet` run happened in the main checkout between the release build and the upload.
2. `python tools/release/make_release_zips.py --verify-only work/releases/1.0.1/pixeldrain-4a43e68` (10:21): `verified single ZIP: maschine-ArenaMapPort-1.0.1.zip`, `RELEASE_ZIPS_VERIFIED 1.0.1 (single ZIP)`, exit 0.
3. VirusTotal, `python tools/release/scan_virustotal.py --version 1.0.1` (dry run first; both DLLs were unknown to VirusTotal and were uploaded; record `work/releases/1.0.1/virustotal.json`): `VIRUSTOTAL_SCAN_CLEAN 1.0.1`.
   - Client DLL, https://www.virustotal.com/gui/file/27fa7ab5141b338bc104966ea4a319a3f15d0f9ba3c69223eefb4e12121e59eb : 0 malicious, 0 suspicious of 73 engines (2026-12-18T10:25:50Z).
   - Server DLL, https://www.virustotal.com/gui/file/2837623509cbeb66db02e1bf950f2aaad3f929412fcf1f04536ee68df1f53fad : 0 malicious, 0 suspicious of 73 engines (2026-12-18T10:27:12Z).
4. Pixeldrain upload, `python tools/release/upload_pixeldrain.py --version 1.0.1 --release-dir work/releases/1.0.1/pixeldrain-4a43e68 --timeout 300` (dry run first; started 10:28, finished 11:00:29): `maschine-ArenaMapPort-1.0.1.zip: upload finished, 9,350.2 MiB in 1,901 s (4.9 MiB/s), id PNgr7ikJ`, `Pixeldrain's size and SHA-256 match the local file` for the ZIP and for the checksum file (id XnR2N8wQ), `created list MrQoiLEf`, `PIXELDRAIN_UPLOAD_OK 1.0.1`, exit 0; record `work/releases/1.0.1/pixeldrain-4a43e68/pixeldrain.json` (its `source_commit` is `4a43e68a4fd521ee4493bd2e109e6bb793041bb2`), log `work/releases/1.0.1-upload-4a43e68.log`. Links: list https://pixeldrain.com/l/MrQoiLEf, ZIP page https://pixeldrain.com/u/PNgr7ikJ, direct https://pixeldrain.com/api/file/PNgr7ikJ?download, checksum https://pixeldrain.com/u/XnR2N8wQ. Read back without a key afterwards: Pixeldrain's file info gives the ZIP's name, 9,804,427,406 bytes and the SHA-256 above, the list holds both files, and the checksum file downloads with its one line.
5. The update ZIP, built and checked (section 3), VirusTotal for the update ZIP itself (10:48).
6. The release note's placeholders filled (`docs/releases/v1.0.1.md`: date 18 December 2026, the four links, 9,804,427,406 B, 9.13 GiB, the SHA-256, build commit `4a43e68`, 486 files, the scan date and the two DLL scan lines), its checklist comment, the CHANGELOG heading `## 1.0.1 - 2026-12-18`, the `TBD-AT-PUBLICATION` line of `docs/dist-manifest.md`, the text pin tests, README and FORGE (the texts of the update ZIP), and these records.

### 3. The full ZIP and the update ZIP

The full ZIP is unchanged since the cut of 17 December: `maschine-ArenaMapPort-1.0.1.zip`, 9,804,427,406 B (9.13 GiB), SHA-256 `8d77a075e6192e620bdd8bfeea997f83d4db2a6d963884d8d5b3d39fec1be5ee`, 486 distribution files and 4 generated entries (490 entries), build commit `4a43e68`; its checksum file `maschine-ArenaMapPort-1.0.1.sha256` is 98 B. The cut of `8913dad` was not uploaded.

**The update ZIP.** Tool: `tools/release/make_update_zip.py` with `tools/tests/test_update_zip.py` (45 tests, `Ran 45 tests ... OK`; standard library only; it imports the packer and changes nothing in it; the packer's own tests after it: `Ran 217 tests ... OK (skipped=2)`). Written on 2026-12-18 by a workflow: one implementer, three reviewers (17 findings: 2 major, both about missing tests, and 15 minor), one fixer (16 fixed, 1 rejected: the package README.txt and the manifest travel in the update on purpose) and one read-only run on the real pair. What it does: it verifies both release directories with the packer's own `verify_set`, takes every entry of the NEW ZIP that is not byte-identical in the OLD ZIP (generated entries included), refuses a release that removes a file (an overlay cannot delete), a downgrade and an output inside a release directory, writes a deterministic ZIP and its `.sha256`, and proves that the update is exactly the difference. `--extract-check` extracts the OLD ZIP, then the update over it, and compares every file with the NEW ZIP.

The artifact lies in its own folder `work/releases/1.0.1/update-from-1.0.0/` (ignored, like every release folder; a folder of its own because the packer's and the upload tool's version pattern would read the update's name as a release):

- `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip`, 702,119 B (about 0.7 MB), SHA-256 `6e8bc068b6c79b2767d840183a5cbd3ddbbd12a4e267512f5c664ea120dcafa8`;
- `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.sha256`, 116 B, one line `<sha256>  <zip name>`.

Its eight entries, in this order (paths relative to the SPT folder, the same as in the full ZIP):

| entry | bytes |
|---|---|
| `BepInEx/plugins/maschine-ArenaMapPort/keys/arena_airpit.json` | 3,154 |
| `BepInEx/plugins/maschine-ArenaMapPort/keys/arena_iceberg.json` | 2,318 |
| `BepInEx/plugins/maschine-ArenaMapPort/keys/arena_railwaystation.json` | 1,578 |
| `BepInEx/plugins/maschine-ArenaMapPort/keys/arena_yard.json` | 1,372 |
| `BepInEx/plugins/maschine-ArenaMapPort/maschine-ArenaMapPort.Client.dll` | 1,593,856 |
| `SPT_Runtime/user/mods/ArenaMapPort/maschine-ArenaMapPort.Server.dll` | 197,632 |
| `BepInEx/plugins/maschine-ArenaMapPort/README.txt` (the generated package README of 1.0.1) | 23,396 |
| `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json` (the manifest of the 1.0.1 ZIP) | 116,875 |

That is the six distribution files that differ from 1.0.0 plus the two generated entries that differ; the notices file, the third kind of generated entry, is identical in both releases and is not in the update. 490 entries in the 1.0.1 ZIP, 482 of them unchanged from 1.0.0.

**For whom:** ONLY a complete 1.0.0 installation. Extracted into the SPT folder (the one that holds `BepInEx` and `SPT_Runtime`) over the installation, with EFT and the SPT server closed, it gives what the full 1.0.1 ZIP extracts to (checked by extracting the 1.0.0 ZIP and then the update over it, not on a real installation). Over anything else (0.7.0 or older, an incomplete 1.0.0, no installation) it gives a mixed or incomplete installation: those players take the full ZIP. The frozen package README.txt inside both ZIPs says for the upgrade from 1.0.0 "extract the whole ZIP over the old files"; that stays true, it cannot change without a new build, and it does not mention the update ZIP (no text says it does).

**Checks made on 2026-12-18** (logs under ignored `work/tmp/release-101/publish/`):

- Build with `--extract-check` (10:47): `UPDATE_ZIP_BUILT maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip 702119 bytes`, `UPDATE_ZIP_VERIFIED 1.0.1 from 1.0.0: 8 entries in the update, 482 entries unchanged from 1.0.0, 490 entries in 1.0.1`, `extract-check OK: 490 files identical to maschine-ArenaMapPort-1.0.1.zip after extracting maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip over maschine-ArenaMapPort-1.0.0.zip`, exit 0. The OLD ZIP is the published 1.0.0 cut `work/releases/1.0.0/pixeldrain-481c018` (verified against its `.sha256` by the tool).
- Determinism: three builds (two by the workflow's agent into scratch folders, one by the lead) gave the same ZIP and the same `.sha256` byte for byte.
- Two standard extractors on Windows: PowerShell's `Expand-Archive -Force` (into a folder that already held stale files at two of the eight paths: both were overwritten) and Windows' `tar.exe -xf`: 8 files each, each identical by SHA-256 to the file the full 1.0.1 ZIP extracts, and the six distribution files identical to the staged files (`dist/`) that the host run of 17 December used.
- No runtime reader of the two generated files: a search of the client, server and shared C# sources for `full.json`, `parts/` and `README.txt` found nothing.
- VirusTotal for the update ZIP itself (it is small enough, unlike the full ZIP; record `work/releases/1.0.1/virustotal-files.json`): https://www.virustotal.com/gui/file/6e8bc068b6c79b2767d840183a5cbd3ddbbd12a4e267512f5c664ea120dcafa8 : 0 malicious, 0 suspicious of 73 engines (2026-12-18T10:48:00Z).

**NOT checked for the update ZIP:** an installation on a real SPT installation and a game start after it (the claim rests on the files being byte-identical to the full ZIP's, which is what the extraction check proves, and the host run of 17 December used the same six distribution files); Windows Explorer's own "Extract all", 7-Zip, WinRAR or any extractor but the two named; what the game shows after the update is extracted over an incomplete 1.0.0 or an older release (by the code the client names missing map files at its start; not run).

**Hosting:** the update ZIP and its `.sha256` are assets of the GitHub release (they are small), not on Pixeldrain. The release "ArenaMapPort 1.0.1" has THREE assets: `maschine-ArenaMapPort-1.0.1.sha256` (the full ZIP's checksum file, as for every release), `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip` and `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.sha256`. Release page https://github.com/maschine34675/ArenaMapPort/releases/tag/v1.0.1; update ZIP https://github.com/maschine34675/ArenaMapPort/releases/download/v1.0.1/maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip; its checksum file https://github.com/maschine34675/ArenaMapPort/releases/download/v1.0.1/maschine-ArenaMapPort-1.0.1-update-from-1.0.0.sha256 (the links exist once the release is created, right after the publication commit).

Precedent: release 0.2.1 had a DLL-only ZIP (`docs/dist-manifest.md` names it); since 0.3.0 every release said "no DLL-only package". 1.0.1 is the first release since then with a small update package, because no bundle, data file or art file changed.

### 4. The publication commit and what follows

The publication commit holds texts and records only: the release note with its placeholders filled, the CHANGELOG date, README, FORGE, `docs/dist-manifest.md`, the pin tests, AGENTS.md, HANDOFF.md, this section and the INDEX row, plus the update-ZIP tool `tools/release/make_update_zip.py` and its tests `tools/tests/test_update_zip.py`. No compiled file and no package README text changed, so there is no new build commit: both DLLs and the ZIP name `4a43e68`, as 1.0.0's and 0.7.0's named their build commits (not a mismatch to repair). The hash of the publication commit is not written here: the tag `v1.0.1` sits on it.

Right after it the lead fast-forwards `main` to it, creates the tag `v1.0.1`, pushes, and creates the GitHub release "ArenaMapPort 1.0.1" with the note as its body and the three assets above. An "After the publication commit" section will state what was done and when; this section states no time after the commit.

### 5. What is not verified

Everything the sections above list for 1.0.1 (above all: any game start or raid on Arena 0.6.3.0.49246, the key files having been checked with the key tool and the client's own resolver code on one installation only; the building-layer precaution with Knight or a follower; the freeze fix against 1.0.0 on the release build; ArenaMode's re-measurement and a match; an installation from the full ZIP over 1.0.0; Fika; everything the 1.0.0 paragraphs list as not verified) and, for the update ZIP, the list in section 3. The update ZIP was never installed on a real SPT installation.

### 6. User items left

The publication word and the release form are given. Still open: refreshing the off-VM backup of `work/release-keys` (four wrap lists grew; the content keys are unchanged); the Forge entry; ArenaMode's whitelist pin (it reviewed 1.0.0; its advisory line reads `maschine-ArenaMapPort: version 1.0.1 differs from reviewed 1.0.0`); the superseded cut folders `work/releases/1.0.1/pixeldrain-8913dad` and `work/releases/1.0.0/pixeldrain-b0a7c8a`, and the local branches `feature/v1.0.0` and `fix/indoor-zone-ids` (merged; none deleted without a word); the unexplained player report of 15 December; and that players of 1.0.0 on Arena 0.6.3 now have 1.0.1 (four maps do not start there with 1.0.0, read from the code), which is what to tell them: the full ZIP, or the update ZIP if their 1.0.0 is complete. The scratch worktree `D:/ArenaMapPort/.claude/worktrees/release-101-publish` and its branch `publish/1.0.1` are removed by the lead after the merge. Nothing was deployed to `D:\SPT41vanilla`; GPU-2 and `dist/` still carry the release build `4a43e68`.

### 7. Rules this round added

- A release whose difference to the previous one is a handful of files (no bundle, data file or art file) can ship a small update ZIP beside the full ZIP: cut with `tools/release/make_update_zip.py` from the two release ZIPs and checked with `--extract-check`; it is for a complete previous installation only and every text that mentions it says so, with what was not checked for it.
- The update lives in its own folder (`work/releases/<version>/update-from-<old>/`), never in a release folder: the packer's and the upload tool's version pattern would read its name as a release.
- The release form is the user's decision, asked before the upload (the lead recommends, the user chooses); the full ZIP stays the one every text points new players to, and the frozen package README.txt, which does not mention the update, is never edited for it without a new build.

## 2026-12-18 - After the publication commit

Written by the lead after the steps of section 4 above were done; times are UTC. This section and two sentences each in AGENTS.md and HANDOFF.md (the hash of the publication commit, the time of the GitHub release, the removed worktree) are the records commit that follows the tag; nothing else changed.

1. **The publication commit is `0db27a0`** (2026-12-18T11:08:41Z; 12 files, 1,317 insertions and 63 deletions: the ten text and record files, the tool and its tests), made in the scratch worktree on the branch `publish/1.0.1`. Before it the four Pixeldrain links were filled by script from the upload record (16 places in four files: the release note, AGENTS.md, HANDOFF.md and this record), and the text pins ran in the worktree: `test_release_zips.py` `Ran 217 tests in 130.967s`, `OK (skipped=2)`; `test_changelog.py` `Ran 12 tests`, `OK`; `test_update_zip.py` `Ran 45 tests`, `OK`.
2. **Merged and checked in the main checkout:** `fix/indoor-zone-ids` fast-forwarded to `0db27a0`; there `test_release_zips.py` `Ran 217 tests in 120.689s`, `OK` (none skipped, the staged distribution is at hand), `test_changelog.py` `Ran 12 tests`, `OK`, `test_update_zip.py` `Ran 45 tests`, `OK`; the two staged DLLs still have the hashes of section 5; the tree was clean. No `dotnet` command ran on 18 December.
3. **`main`, tag, push:** `main` fast-forwarded from `c12e3c4` to `0db27a0` (seven commits); the annotated tag `v1.0.1` on `0db27a0`; `git push origin main` (`c12e3c4..0db27a0  main -> main`) and `git push origin v1.0.1` (`[new tag] v1.0.1 -> v1.0.1`); `origin/main` = `main` = `0db27a0` afterwards.
4. **The GitHub release** "ArenaMapPort 1.0.1", https://github.com/maschine34675/ArenaMapPort/releases/tag/v1.0.1 , created with `gh release create v1.0.1 --verify-tag --latest` from the note without its title line (as 1.0.0's body) and three assets: published at 2026-12-18T11:11:27Z, not a draft and not a pre-release, `releases/latest` answers `v1.0.1`; assets `maschine-ArenaMapPort-1.0.1.sha256` (98 B), `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip` (702,119 B) and `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.sha256` (116 B). Read back without a login: the three asset links download, the update ZIP's SHA-256 is `6e8bc068b6c79b2767d840183a5cbd3ddbbd12a4e267512f5c664ea120dcafa8` and both checksum files carry their one line.
5. **Tidied:** the scratch worktree `.claude/worktrees/release-101-publish` and its branch `publish/1.0.1` are removed (contained in `main`); the main checkout is on `main`; the 9.2 GB scratch folder of the extraction check is removed (its result line is in section 3 and in `work/tmp/release-101/publish/update-build.log`). Kept, as listed under the user items: the local branches `fix/indoor-zone-ids` (at `0db27a0`) and `feature/v1.0.0`, the superseded cut folders, the other sessions' worktrees (not touched).
6. **Not done, and not the lead's:** the Forge entry; any message to players; ArenaMode's whitelist pin. Nothing was deployed on 18 December: GPU-2 and `dist/` carry the release build `4a43e68` of 17 December, and `D:\SPT41vanilla` was not touched. The update ZIP was not installed anywhere.
