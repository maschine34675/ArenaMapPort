# Plan: Release 1.0.0 - Prison (Fort) and Railway Station (Skybridge), together

Umbrella plan of the 1.0.0 work package. The per-map plans are [PLAN-PRISON.md](PLAN-PRISON.md) and [PLAN-RAILWAYSTATION.md](PLAN-RAILWAYSTATION.md), their dated records
[progress/prison-release.md](progress/prison-release.md) and [progress/railwaystation-release.md](progress/railwaystation-release.md); this file holds what both maps share (decisions, the one
lock-step promotion, the builds and the two-pass first staging, the release itself) and refers to the per-map items by number ("P7" = PLAN-PRISON item 7, "R7" = PLAN-RAILWAYSTATION item 7).
The precedent is [PLAN-YARD.md](PLAN-YARD.md) and [progress/yard-release.md](progress/yard-release.md); the recipe of the last two releases is
[progress/release-preparation-20261121.md](progress/release-preparation-20261121.md) (0.7.0) and [progress/release-preparation-20261113.md](progress/release-preparation-20261113.md) (0.6.0).

Branch: `feature/v1.0.0`, created 2026-11-28 from `main` 3fc4202 (the 0.7.0 publication, seven maps, dist 424 files). 0.7.0 stays the published release until 1.0.0 is published.
Another session's worktree `D:\ArenaMapPort-HiredOpsBay5` (branch `feature/hiredops-bay5-prototype`) is not part of this work and is never touched.

**The request** (user, 2026-11-28, German, quoted exactly): "ist veröffentlicht. dann würde ich die letzten beiden maps Prison und Railwaystation in einem Rutsch als vollständige v1.0.0
veröffentlichen wollen. die drei übrigen (Custom, Shoreline, Woods) würde ich weglassen, sind eh nur recycelte vanilla-maps".

**What it settles (user):** `arena_prison` and `arena_railwaystation` become the eighth and ninth released maps; they ship together; the release is numbered 1.0.0; Custom, Shoreline and
Woods are not ported. ("ist veröffentlicht" answers the 0.7.0 report; the lead reads it as: the user's own publication step, the Forge entry, is done; nothing more is claimed.)
**What it does not settle:** the player-facing names; anything about look or sound; Factory and AirPit2 (not named); Arena's maps outside the Catalog (Sawmill, Labs Replica, Draft: not
named); the moment of publication. Publication (upload, tag, push of `main`, GitHub release) happens only on the user's explicit word after the author has seen the two maps, as with every
release before.

Sources (ignored, on this VM): `work/tmp/v1-plan/decisions.md` (the lead's decisions; it is the single source and wins over every report), the surveys of 2026-11-28
`work/tmp/prison-survey/S0-reference.md`, `S2-gameplay.md`, `S3-environment.md`, `S5-audio-crowd-grass.md`, the same four under `work/tmp/railwaystation-survey/`, and
`work/tmp/v1-survey/S1-identity.md`, `S4a-pipeline.md` (S4a), `S4b-release.md` (S4b); the digest `work/tmp/v1-survey/lead/summary-full.txt`. Evidence below is quoted as counts and file
names; "(inferred)" marks an inference. Nothing is built, deployed, committed by agents or pushed at the time of writing.

## 0. Scope and decisions

The decisions are the lead's defaults unless marked **(user)**; every default is reported to the user and can be changed. Numbers follow decisions.md.

1. **Version and form: 1.0.0 (user).** One ZIP on Pixeldrain plus a GitHub release whose only asset is the checksum, as 0.3.0 to 0.7.0; estimate about 9.0 GiB and about 472 files (S4b: spike
   builds times Block's growth ratio 1.274, ZIP 9.00 to 9.04 GiB, dist raw 9.04 to 9.07 GiB; the 0.7.0 estimate was 21,324 B low once the dist was final). The `upload_pixeldrain.py` dry run is offline ("no network, no writes" in its docstring) and does not read the account's
   limit; a real run asks `GET /api/user` before its first PUT and only warns. The account's per-file limit was read on 2026-11-28 by the lead with one `GET /api/user` through the tool's own `Api` class (the key resolved by the tool, never printed): the reported limit is more than ten times the estimate, so the one-ZIP form holds. The packer's
   multi-part layout stays the fallback for a channel with a smaller cap.
2. **Player-facing names: Arena's own, the Block and Chop Shop precedent.** `arena_prison` is "Arena: Fort", `arena_railwaystation` is "Arena: Skybridge"; prose names "Fort" and "Skybridge".
   Keys, stems, descriptor names (`Prison`, `RailwayStation`), scene names and DynamicMaps pack names stay. One place per surface (descriptor `LocaleName`, `PROSE_NAMES`), so a rename is one commit.
   Evidence: `tools/maps/selection/markers.json:38-48, 213-224` (Arena's region pins say Fort and Skybridge); Arena's location Name row says "Fort" and "SkyBridge"; Prison's UI key row says "Prison";
   Railway Station has no UI key and its Russian row means railway station (S1). Flagged to the user as a default; alternative "Arena: Prison" / "Arena: Railway Station".
3. **TeamFight only, summer look only.** Prison's Winter scenes belong to other presets and the preset has no `TeamFight_winter`; Railway Station has no season variant. Prison's `fog_color` is
   corrected to the summer Scripts scene (level 97; the spike value is the winter scene's); the mirror tests name the scene.
4. **`UsesServerTime` on both**, like the seven released maps (Arena locks Prison's TeamFight clock at 16:30; Railway Station's Scripts scene saves a sky time of 14.98 h; the port keeps neither).
   The night look is judged on the host and by the author; nothing is added before that.
5. **Crowdless, both.** No `ArenaFanEntity` in any scene of either family (S5, both maps): `CROWDLESS_MAP_KEYS` gains both; the texts use Iceberg's wording.
6. **Grass on by default, both** (the user's standing word of 2026-11-21, "auf alle maps anwenden"): Prison 27,081 clumps (`ArenaGrassPrefabs_Prison.pcl`, 1,841,508 B), Railway Station 2,365 clumps
   (`ArenaGrassPrefabs_Train.pcl`, 160,820 B), each a fourth encrypted bundle. Railway Station's 622 upper-level clumps (y 6.0 to 6.5) get a floating-clump check on the real package (R14).
7. **Flares, both**, Arena's per-light package (Prison 134 lights / 309 flares, 94 / 213 active; Railway Station 50 / 199, 21 / 84 active), the Chop Shop precedent.
8. **Water:** Prison's sea (`Sea/Plane`, y -3.5 (Phase B, 2026-11-28: the survey said -4)) uses the native path of Bay5 and Iceberg (`HasNativeWater`, one `extract_water.py` row). Railway Station has none.
9. **Borders.** Prison: `keep_level_borders` true (176 layer-29 cubes in the content scene) plus the nine Scripts-scene cubes through the Yard mechanism (`tools/maps/prison.borders.json`,
   descriptor literal `LevelBorderBoxes`). Railway Station: `keep_level_borders` true (140 cubes named `Cube`), no `LevelBorderBoxes`.
10. **Gates.** Prison: `opened_barriers` = `start_gates` = `DOORS/SPAWN_GATE_DEF`, `DOORS/Tower_spawn_gate`; no held gate; Arena's open pose unchanged (south gate clearance 1.90 to 1.93 m over Arena's walkable surface (Phase B, 2026-11-28: was 1.96 m, which took the marker floor), walked on the host).
    Railway Station: `opened_barriers` = `start_gates` = the four `DOORS/Sliding_Doors (1..4)` unit paths; no held gate.
11. **Bake inputs (start values, checked on the real bake).** Prison `bake_bounds` x -75..45, y -4..16 (Phase B part 2, 2026-11-28: decided y -3..12, see the Prison record), z -113..10 (the main scene reaches x -2614..606, z -770..2453, so bounds are mandatory);
    Railway Station x -70..86, y -3..9, z -38..38; layers 9/11/13/18/29/30; no `navmesh_bake_exclusions` at the start.
12. **Capture points** are shipped as the tool extracts them (Prison's centroid lies inside a building, Railway Station's hangs between floors: leftover data), recorded for ArenaMode, never fixed by hand.
13. **Ambient start mixes (computed, not heard):** Prison 3 dB / offset 0.1 / range 2; Railway Station 3 dB / offset 0.2 / range 2.5. The author's ear decides later, as on Block.
14. **Selection markers.** Prison at 234/731; Railway Station displayed at 867/300 through a `display` block (867/401 collides with Chop Shop's pin). Both host-checked later; the user can move them.
15. **DynamicMaps overviews for both before 1.0.0** (nine in all), generated after the first builds from the accepted package and the built NavMesh.
16. **Railway Station's hall lights:** 174 `AreaLight` / 171 `CullingAdvancedLightObject` are a class the port does not carry (Chop Shop and Block ship theirs unported too). Parity first; an AreaLight path
    is a work item only on a clear dark-hall finding (R23).
17. **Railway Station's glass:** 321 of 463 glass renderers have source queue -1 (the Air Pit pattern; the fix is Air Pit only): decided from the first host look; black or opaque means the
    render-queue rule is extended with a unit test.
18. **Reviewed exceptions, all owner-scoped and recorded.** Railway Station: 18 ballistic owner-pair rows and 8 physics-less owners (scoped by scene and hierarchy path like Yard's). Prison: one
    normal-texture policy row for `Cobblestone_corner_N` (measurement in the comment, never a fallback) and two spatial-acoustics tolerances (mirrored room bounds 0.0228 m with
    `REVIEWED_MIRRORED_VOLUMES` prison 2; the `Tower_3` OBB sliver 0.149 m), each scoped to this map and pinned.
19. **Key-source rows:** all existing streams of the selected scenes. Prison 4 files (sharedassets 98, 100, 102, 103 `.resS`, 682,664,032 B), Railway Station 4 files (156, 158, 159, 161 `.resS`,
    345,816,576 B). Sizes only in tracked files.
20. **Content keys** are created at each map's FIRST staging, one map per build, the safety rule unchanged: a documented TWO-PASS (pass 1 `-p:ArenaMapPortCreateKeyMap=arena_prison` creates Prison's key
    and then stops at Railway Station's stage by design; pass 2 `=arena_railwaystation` completes). No csproj change that would turn the missing-key refusal into a skip. The user backs
    `work/release-keys` up off the VM after the second pass; the lead reports it at once.
21. **ONE lock-step commit** promotes both maps into `ArenaMapRegistry.All` and every release list, by the lead, after both maps' Phase B. Unity builds one after the other (Prison first).
22. **The maps that stay out:** Custom, Shoreline, Woods **(user)**; by the lead's default Factory and AirPit2: not ported, not planned; their Catalog identities, sidecars, plans and tooling stay in
    the tree for 1.0.0. Arena also holds Sawmill, Labs Replica and Draft (never in the Catalog): out as well. Texts say "the nine maps that ship" / "the maps the port covers", NEVER "every Arena map",
    and name the maps that stay out only as far as the user's sentence covers ("maps that reuse EFT locations"); what Factory, AirPit2 and Sawmill are is reported to the user first.
23. **What "complete" closes (the 1.0.0 gate):** a bot raid on the release build on every map; `verify-keys` for nine maps on the three Arena builds at hand; one in-game check of DynamicMaps 1.2.1 if a
    1.2.1 install can be arranged on the host without editing third-party configs (otherwise a documented limitation); an audit of every author statement in the texts; the "not checked" lists per
    map stay honest. ArenaMode matches stay the user's (documented limitation).
24. **ArenaMode:** both stems go into `spawn_coverage.PENDING_DONOR_MAPS`; ArenaMode's entries and its version pin are the user's.

## Needs the user

One list for both maps and the release. Defaults are the lead's, none blocks Phases A and B, each is reported at the first report and can be changed.

1. **Player-facing names (decision 2).** Recommendation and default: "Arena: Fort" and "Arena: Skybridge" (Arena's own words, as Block and Chop Shop). Alternative "Arena: Prison" / "Arena: Railway
   Station" (the repository's and the user's own words). One commit either way, before the first build that stages the art.
2. **Factory and AirPit2 (decision 22).** Not named in the request. Default: out, not planned, no sentence about them in the texts until the user says what they are. Also Sawmill, Labs Replica, Draft
   (outside the Catalog). Whether the parked Catalog maps and their scripts are removed after 1.0.0 (S4a G9, S4b option b) is the user's; default leave.
3. **Key backup (decision 20).** After the second staging pass the user copies `work/release-keys` off the VM (two NEW content keys; losing one means no key update for that map's released bundles).
   The lead reports the moment; Prison's key exists from pass 1 on (S4a asks for a backup after each pass; the default asks once, after pass 2: the user may prefer both).
4. **The author's pass on both maps** (P28, R28): look (both night looks, Prison's sea and Cobblestone trim, Railway Station's hall lighting and glass) and sound (the two start mixes, gate sounds,
   Prison's `cultists` bank, Railway Station's Metal-room reverb). Texts say "approved by the author" only for the user's own quoted sentences; nothing else counts as approved.
5. **The publication word.** The number is settled; upload, tag, push of `main`, GitHub release and the clean-up of branches and worktrees (including whether "alle Branches mergen" reaches the other
   session's `feature/hiredops-bay5-prototype`) wait for the user's explicit word after the author has seen both maps.
6. **ArenaMode (the user's repository, never edited from here):** the two map entries, the donor rows, team formation from the two spawn bounds of each map, the capture points (off the mesh), the gates
   through `SpawnGates.GatesOpened`, the monitor faces (Prison 12, Railway Station 15) and the whitelist pin (its test pins client/server "0.7.0": 1.0.0 needs the user's edit; advisory only). No ArenaMode
   match has been run from this project on Chop Shop, Block, Prison or Railway Station: whether "complete" waits for one is the user's call (default: documented limitation).
7. **Forge entry** (the text exists in FORGE.md; the entry is the user's) and the stale body of the v0.5.0 GitHub release (not touched).
8. **Unity Hub sign-in** if the Unity work passes the entitlement date (`UpdateDate` 2026-12-21 in `%LOCALAPPDATA%\Unity\licenses\UnityEntitlementLicense.xml`; 23 days of margin on 2026-11-28; a build
   stops within seconds with `No valid Unity Editor license found`). The lead re-reads the date before every Unity build.
9. **Release form (decision 1).** Default one ZIP of about 9 GiB (24 percent above the 0.7.0 file). The account's reported per-file limit (read 2026-11-28, decision 1) is more than ten times the estimate, so nothing forces a split. Only the user's wish
   to split changes the form (the packer's multi-part layout, core plus nine map parts).
10. **First-staging mechanics (decision 20).** Default the documented two-pass. S4a recommended the csproj fix (condition each stage Exec on the key existing or being created, under an hour plus a
    fake-key test); the lead decided against it to keep the encryption staging path untouched. The user may ask for it.
11. **Prison's defaults** (PLAN-PRISON "Needs the user" 1 to 13): name (1); time of day, default server time, alternative Arena's fixed 16:30 (2); night look judged on the host, no fill lights added (3); marker
    234/731 (4); capture point as extracted (5); the nine Scripts-scene border cubes carried (6); ambient 3 / 0.1 / 2 (7); crowdless (8); grass and flares on (9); summer only (10); south gate in Arena's open
    pose, 1.96 m (11); `cultists` bank and the English German description as Arena has them (12); TeamFight only (13).
12. **Railway Station's defaults** (PLAN-RAILWAYSTATION "Needs the user" 1 to 13): name (1); server time (2); no AreaLight wash before the host finding (3, the one default that can change the schedule by
    a work package); marker 867/300 (4); ambient 3 / 0.2 / 2.5 (5); Metal-room reverb measured on the host first (6); flares on (7); grass on (8); crowdless, Iceberg's wording (9); four start gates, none
    held (10); the German description equals the English one, nothing said (11); ArenaMode rows the user's (12); overview before 1.0.0 (13).
13. **DynamicMaps 1.2.1** (decision 23): an install on GPU-2 beside 1.3.0 is the user's host and third-party configs; default a documented limitation. Optional: the author adds screenshots of the two maps
    (`assets/Screenshot-*.png`, as the author did for Block; no build or test needs them).
14. **Wording of completeness.** The texts say "the nine maps that ship"; the user's own word "vollständig" is the request, the texts do not claim every Arena map (decision 22).
15. **Other defaults of the lead that are in no per-map list** (reported, changeable): Prison's native sea (decision 8, by Bay5's and Iceberg's precedent); Railway Station's glass rule decided from the first
    host look (decision 17); the key-source rows with all four existing streams of each map (decision 19; S0 offered "only the big stream" for Prison); Prison's fog colour taken from the summer scene
    (decision 3); the one-commit promotion (decision 21); the reviewed ballistic, normal-texture and acoustics exceptions (decision 18).

*Status 2026-11-29 (the author's pass; quote and scope in [prison-release.md](progress/prison-release.md), section "The author's pass on both maps"):* settled by the user: the names "Arena: Fort" and "Arena: Skybridge" (items 1 of both per-map lists), the off-VM backup of the two new keys, Fort's look by day and at night, Skybridge's lamp default 1.0 (the author's value; revision 2 of its re-seed), the ambient sounds. Decision 22's open point is closed: what Sawmill, Factory, AirPit2, Labs Replica and Draft are was reported ([arena-locations-20261129.md](progress/arena-locations-20261129.md); Sawmill's scenes are not in the installed build). Still open: the gate sounds by ear; the user's decision on Arena's area lights for Skybridge (a developer probe showed them on GPU-2: [railwaystation-release.md](progress/railwaystation-release.md), section of that date); the word for S10 and S11; the publication word.

## 1. Shared work items

S-items are the umbrella's; each names the per-map items it depends on. Nothing deploys between S3 (registered, unstaged) and S5 (staged): the deploy script refuses a whole-dist deploy of a map whose
server folder exists and whose client files do not.

**S1. Housekeeping, guards and re-reads (first, before any Unity run).** Depends on: P1, R1.
- Re-read the installed Arena build (`ConsistencyInfo`, 0.6.2.0.48473) and the Unity `UpdateDate`.
- Archive `work/extract/prison`, `work/extract/railwaystation` (and the `prison-failed-...` folder) as `*-spike-20260915`, and `work/build/prison|railwaystation` likewise (Yard's precedent; nothing deleted).
- `tools/build_remaining.ps1`: remove both stems from the default `$Maps` (`:33`) and `$allMaps` (`:41`), two refusals in the style of the Yard line (`:47`) naming the native package and the
  `-FullMap` command, fix the header (`:2-26`, "nine parked layouts") and the `-Stage` message (`:39`) (line numbers of HEAD 3fc4202; the working tree may already carry the change). The runner then still builds `airpit2`, `factory`, `custom`, `shoreline`, `woods` (S16).
- Generalisation debt (S4a section 5, G1 to G10): the lead took the two-pass instead of G1; nothing else is required. G10 (spike hygiene) is the archive above. G2 (extend
  `test_new_map_checklist.py` to the tables it does not see: grass rows, `PENDING_DONOR_MAPS`, `markers.json` `source_key`, shader-fallback stems, AI `PLAY_AREA`; half a day, test only, very low risk) is the one
  item that would de-risk two grass maps at once: not in this plan, the lead's call (section 4).

**S2. Shared-file protocol during Phases A and B.** Depends on: P1 to P17, R1 to R15.
- One branch, two writers: each owns its per-map files (plans, contracts, `tools/maps/<stem>*.json`, `db/arena_<stem>/base.json`, `work/extract/<stem>-native-v*`, per-map tests, `docs/progress/<stem>-release.md`).
  A file both maps touch gets ADDITIVE rows only, each writer its own row directly after the Yard row, re-read right before the edit (S4a 2.1 lists them: the one-row tables such as `key-sources.json`,
  `extract_door_poses.py`, `extract_banners.py`, `navmesh_diff.py`, `extract_grass.py`, `markers.json`, `AmbientAudioProfiles`, and the descriptor's two adjacent Catalog rows).
- `MapLightingDefaults.cs` (`rig`, `ZeroLevel`), `BloomTuning` and `ShaderStandinPolicy` get their Prison and Railway Station rows in Phase B (P13, R12; Yard's item 13 did the same: `Rig(mapKey)` reads the key, not the
  registration), written by ONE writer for both maps so that the shared lines are edited once (lead, 2026-11-28); S3 only checks them.
- The single-line lists are the LEAD's and change only in S3: the four client `foreach` arrays, `validate_map_descriptors.py` lists, `make_release_zips.py`
  `PROSE_NAMES`, `DynamicMapAssets.cs`, the `deploy-to-spt.ps1` `ValidateSet`/`switch`, `validate_distribution.py` lists, the checklist's NO_ lists, `park-unreleased-dist.ps1`, the create-key condition and
  the missing-bundle Error of the client csproj, the test arrays of S4a 1.13 and the prose strings.
- Catalog-only seams (`PENDING_*`, `AmbientAudioProfiles.Staged`, `PENDING_ART_KEYS`) hold what a registered map would need until S3 empties them; every seam a map adds is listed in its record (Phase B, 2026-11-28: Phase B part 1 added `extract_water.PENDING_MAP_KEYS` (Prison's water row), the `RailwayStationStandinsDefault` property without a `Bind` and a seventh `FallbacksActive` parameter that defaults to off, the exporter rows `REVIEWED_MIRRORED_VOLUMES['arena_prison']`, `REVIEWED_ROOM_BOUNDS_TOLERANCES`, `REVIEWED_OBB_EXCEPTIONS` and `REVIEWED_NULL_PORTAL_REFS`, and `PENDING_DONOR_MAPS` rows for both stems; the lists are in the Phase B sections of both records).
- Per-map tests go into per-map files (`tools/tests/test_prison_*.py`, `test_railwaystation_*.py`, `ArenaMapPort.Server.Tests/Prison*Tests.cs`, `RailwayStation*Tests.cs`). Agents run only the Python tests
  of the files they touch; the lead runs dotnet and the full suites.
- Sidecar and descriptor change in ONE commit (the bake reads the sidecar, the client the descriptor): P10 and R9.

**S3. The lock-step promotion of both maps in ONE commit (the lead; decision 21).** Depends on: P1 to P17 and R1 to R15 (every pending seam empty for both maps). (promotion, 2026-11-28: edited and gated in the working tree, not yet committed; the sections "The lock-step promotion into ArenaMapRegistry.All (umbrella S3)" of both progress records list what changed; both maps are registered without bundles and without keys, dist holds 463 files and reads 475 after the first staging.)
Registry order `All = ..., Yard, Prison, RailwayStation` equal to `RELEASE_MAP_KEYS` and the literal arrays of the tests (`released_specs()` derives key and stem from the property name: `RailwayStation` ->
`arena_railwaystation`, `railwaystation`). The Yard promotion changed 95 files (62 tests); two maps are about the same list twice. The guide is `tools/tests/test_new_map_checklist.py`: run in memory against both
maps as if registered it reports **54 missing rows per map** (S4a section 0); it does not see the tables of S4a 1.14, so the list below is the real one. Rows by group (details in S4a section 1):
- *Descriptors and registry:* `ArenaMapDescriptor.cs` (full rows replacing the Catalog-only 17 and 15 lines; `All` and the registry order), `LocaleName` per decision 2, `HasNativeGrass`, Prison's `HasNativeWater`,
  `DoorPoses` literal (`--csharp`), Prison's `LevelBorderBoxes` literal, `PuddleWaterMaterialNames` / `PuddleExtraSurfaces`; both sidecars `tools/maps/<stem>.json` and `<stem>.{modes,bots,exits,ai,doors,gatesounds,monitors}.json`;
  `db/arena_<stem>/base.json` by `make_base_json.py` (never by hand).
- *Client arrays and per-map files:* the four `foreach` arrays (`NativeDecalRepairs.cs:34`, `NativeSpatialAudio.cs:70`, `PrecipitationAudio.cs:42`, `RoomReverb.cs:45`), `NativeMultiFlare.cs:39`,
  `MapLightingDefaults`, `BloomTuning`, `ShaderStandinPolicy` (`IsRailwayStation` if R23 asks), `MaterialFixes/<Map>ShaderStandins`, `AmbientAudioProfiles.Table` (moved out of `Staged`), `AmbientAudioDefaults`,
  `ArenaMapBanners`, `ArenaMapDescriptions`, `Bay5AudioImporter`, `ArenaSpectators.DesignScene` (`case "arena_prison"` / `"arena_railwaystation"`: `return null`), the 25 config-description strings of S4a 1.15 (Phase B, 2026-11-28: plus `NativeWaterModel.Switches` (Prison), the `ShaderStandins.cs` `Bind` and the `ShaderRebind.cs` seventh argument for Railway Station, `extract_water.PENDING_MAP_KEYS` emptied, and the `navmesh_diff.ARENA_SOURCES` rows of both maps if part 2 has not added them).
- *Validators and extractors:* `validate_map_descriptors.py` (`RELEASE_MAP_NAMES/KEYS`, `CROWDLESS_MAP_KEYS`, `NATIVE_WATER_MAP_KEYS` (Prison), `NATIVE_GRASS_MAP_KEYS`), `validate_distribution.py` (`FLARE_MAP_KEYS`,
  grass lists and `GRASS_PLACEMENT_RECORDS`, `PENDING_ART_KEYS` emptied), `extract_spectator.MAP_SCENES` (no row: crowdless), `test_normal_texture_preflight.py` `PACKAGES` (two rows),
  `spawn_coverage.PENDING_DONOR_MAPS` (both stems, decision 24), `markers.json` rows, `gate_sound_fit.json`. The overview is NOT part of S3 (Yard's precedent: promoted without it): `OVERVIEW_MAP_NAMES`,
  `DynamicMapAssets.Maps` and the overview csproj item stay as they are until S7, and the checklist test's `NO_OVERVIEW` gains both stems (otherwise `validate_distribution.py` would demand overview files at S6).
- *Staging and tools:* both csproj files (about 14 blocks each: crowd comment, acoustics and gate-sounds Error and item, build dir property, the three bundle rows, shader sidecar rows, the grass bundle
  row, the missing-bundle Error (`:492`), the create-key allow-list Error (`:517`) and `ArenaMapPortCreateKey_<key>` property (`:522-528`), the stage Exec (Prison's Exec MUST stand before Railway Station's, after Yard's: the two-pass of S5 depends on that order), the AI sidecar row, MultiFlare and water blocks for the HAS maps),
  Server csproj (Description, `Content Include`, `ArenaMapPortDbFiles`), `park-unreleased-dist.ps1` (`$parked` loses both), `make_release_zips.py` (`PROSE_NAMES` "Prison" -> "Fort", "RailwayStation" ->
  "Skybridge"; prose).
- *Pins that spell seven (all in the same commit, S4a 1.13 and S4b 2.3):* about 25 C# test files (`ReleaseConfigurationTests`, `WeatherRigDefaultsTests`, `YardMapTests` `All.Count`/`All[^1]`, `MapDescriptorConsistencyTests`,
  `ShaderStandinPolicyTests`, `ServerStatusParserTests`, the MapNotice and GateSound tests, `DynamicMapAssetsTests`, `BundleCryptoTests`, ...) and about 20 Python/PowerShell files (`test_validate_distribution.py` `:228`
  and the `DISTRIBUTION_OK` line, `test_park_unreleased_dist.py`, `test_release_zips.py`, `test_bundle_crypt_tool.py`, `test_dynamicmaps_deploy.ps1`, `test_gate_sounds.py`, `test_spawn_layout_rules.py`, ...). Where the
  test is about structure a registry count may replace the literal (S4a G8), but keep one literal in the checklist test.
- Gate: `test_new_map_checklist.py` green for both maps, the full .NET suite and the full Python suite, each on the committed tree. The tree is then registered but unstaged (`validate_distribution.py` and
  `make_release_zips.py --plan` fail on the missing files by design); no deploy until S5.

**S4. Build order and pre-flights.** Depends on: S3, P3, P5, P6, P16, R5, R14. (Done on 2026-11-28 before S3, see "Serial by rule" below; records "Item 22".)
1. Re-read the Unity `UpdateDate`; `python tools/validate/normal_texture_preflight.py work/extract/<package>` for BOTH packages first (`NORMAL_TEXTURE_PREFLIGHT_OK <n> textures`; Prison needs P3's reviewed row first,
   or the first attempt fails minutes in); the grass packs (`extract_grass.py pack --map prison|railwaystation`, then `verify`; no Unity); art, spectator-free and gate-sound extractors run one map after the other
   (shared outputs).
2. **U1 Prison** (PowerShell, absolute `-MapDescriptor`; `[bool]` parameters do not parse from bash `-File`): `pwsh -Command "& 'tools/build_all.ps1' -MapKey arena_prison -MapDescriptor D:/ArenaMapPort/tools/maps/prison.json
   -PackageDir D:/ArenaMapPort/work/extract/prison-native-v2 -FullMap -OutputDir D:/ArenaMapPort/work/build/prison -BakeNavMesh \$true -Verify \$true -SkipGameRefsSync"` (P19).
3. **U1 Railway Station**, only after the first has finished (the Unity lease and the one shared `ArenaImport` store; mesh ids collide across packages and `MeshImporter` rebuilds per package), the same command
   with `railwaystation` (R17).
4. By hand any step-4 validator the script did not reach (`validate_bundle_blocks.py`, `validate_bundle_roundtrip.py`, `validate_preset.py`, `validate_map_descriptors.py`); no bundle ships without
   `validate_bundle_blocks.py`. Review and commit the regenerated stand-in stubs. Expect several attempts per map (Yard needed three); predicted scenes bundles about 1.0 GB and 0.8 GB (inferred).
5. Both Unity builds must be finished before the first staging: the missing-bundle Error at the client csproj `:492` fails for ANY missing row (S4a 3.4).

**S5. Two-pass first staging, key creation and the user's backup.** Depends on: S4, P19, R17 (P20, R18).
- Pass 1: `dotnet build ArenaMapPort.Client/ArenaMapPort.Client.csproj -c Release -p:ArenaMapPortCreateReleaseKeys=true -p:ArenaMapPortCreateKeyMap=arena_prison`. It creates and stages Prison (the tool prints
  `CREATED ... BACK UP`) and is expected to FAIL at Railway Station's stage Exec with `FAIL there is no content key for 'arena_railwaystation'` (inferred from the csproj structure, S4a 3.4; not executed). The
  shader-sidecar copies and the DynamicMaps staging after the Execs do not run.
- Pass 2: the same with `...=arena_railwaystation`; it must pass, and `keys/arena_prison.json` and Prison's bundles must be byte-identical before and after (hash them; staging is deterministic).
- Then the lead reports at once: copy `work/release-keys` off the VM (decision 20; Needs the user 3). Never read, print, log or commit a key; the new key files carry ONE wrap each (the VM's 0.6.2.0.48473).
- Record the failing pass 1 as expected in both records; do not "fix" it in the build.

**S6. Validate, deploy and the first raids.** Depends on: S5, P21, R19.
`validate_distribution.py` (`DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`, inferred: nine maps x three bundles plus five grass bundles; the real line is the gate), `validate_bundle_names.py`,
`validate_port.py --map prison|railwaystation --distribution --package work/extract/<stem>-native-v2`, `verify-keys` read-only on every Arena build at hand (0.6.2.0.48473 here, 0.6.1.0.48206 on GPU-2,
0.6.2.0.48767 on MASCHINE11 through PowerShell UNC paths; the new key files must open on all three, 27 of 27 with the seven old ones); `uibridge_status` first (the other session used GPU-2 before), dry run, the
deploy only through `tools/deploy-to-spt.ps1` (close EFT while the bundles sync; the first deploy of two maps moves about 1.9 GB); a plain raid without bots per map and the hideout once (the shader, spawn,
NavMesh lines and 0 warnings), then a raid with bots. Host rounds then go one map at a time (P22 to P27, R20 to R27).

**S7. DynamicMaps overviews for both maps.** Depends on: S4 (the built NavMesh), P27, R27.
One commit with all rows (MAP-RECIPE "DynamicMaps overview", S4a section 4): `MAP_PROFILES` rows in `tools/dynamicmaps/export_equator.py`, `DynamicMapAssets.Maps` (`"Prison"`, `"RailwayStation"`), the explicit file
pair in the client csproj `ArenaMapPortStageDynamicMaps`, the `deploy-to-spt.ps1` `ValidateSet` and `switch`, `test_dynamicmaps_deploy.ps1` hand lists, `validate_distribution.OVERVIEW_MAP_NAMES`, per-map
`tools/tests/test_dynamicmaps_<stem>.py`, the C# test hand lists, the sentence "fourteen explicit files (seven packs ...)" of `tools/dynamicmaps/README.md:209`, `test_new_map_checklist.py` `NO_OVERVIEW` (gains both stems at S3, loses them here). Inputs: the accepted package, the descriptor and a `navmesh.json` from the exact
plaintext NavMesh bundle (the read-only decoder after a control, as Chop Shop and Block; a Unity probe is Unity again and serial with the builds). Plan about a day per map (inferred); a human review of the preview
(Block's first preview cropped its west alley). After any adapter change `tools/verify-dynamicmaps.ps1` with both DLLs; the retained data goes under ignored `work/dynamicmaps/release/ArenaMapPort_<Name>`.
*Status 2026-11-29:* done offline in one uncommitted change (nine owned packs, both map records [prison-release.md](progress/prison-release.md) and [railwaystation-release.md](progress/railwaystation-release.md), section "DynamicMaps overview (umbrella S7)"). Both overviews were then opened in the game on DynamicMaps 1.3.0 by the lead (GPU-2, 2026-11-29, nine positions in all, catalogue 20 definitions; the following record sections).

**S8. Selection markers.** Depends on: S6, P27, R27.
Toggle rectangles measured on GPU-2 from `uibridge_snapshot` (Prison "ARENA: FORT" about 233 px wide at about [447, 200]; Railway Station "ARENA: SKYBRIDGE" against INTERCHANGE, CHOP SHOP, EQUATOR and AIR PIT);
adjust the `display` blocks of `markers.json`; the label length depends on the final `LocaleName` (decision 2), so the markers wait for the name.

**S9. What "complete" closes (decision 23; carry-over ranked M must / S should / R documented, S4b section 5).** Depends on: S6 to S8, P22 to P28, R20 to R28.
- **Must:** (1) a bot raid on the release build on all nine maps (0.7.0 had none on the release build); (2) `verify-keys` on every Arena build at hand before any text says "all nine"; (3) one raid per map in ONE
  EFT process plus the hideout, 0 ArenaMapPort and 0 DynamicMaps warnings; (4) the audit of every sentence about the author against the quoted words (0.7.0's audit found six stale statements); it needs the texts, so it runs on S10's drafts and again on the publication tree (S12), not before; (5) ArenaMode's entries,
  pin and the Forge entry (the user's, Needs the user 6 and 7); all of 5.1 of S4b (the two maps' own plan work).
- **Should:** rain drops by map in rain (host-run on Block and Equator only), grass (scope, respawn, shadows, cost with the limiter lifted, Low texture quality), a deliberately missing grass bundle through the
  deploy script, the DynamicMaps CODE-1 path provoked on 1.3.0, DynamicMaps minimap and peek views and a rescan, the in-game notices V4, V6, V7, V8 (now nine maps), the not-listened items (roar beds, Iceberg
  ambience, lamp loops, gate sounds on every map, Block's single sounds), provisional ambient values, Block's not-checked list, Equator puddle footsteps, the README "Known limitations" growing to nine maps
  (long lists move into the note), the stale v0.5.0 body.
- **Documented, not closed:** Fika; ArenaMode matches and the new rows in Domination, Deathmatch, Zombies, Tactical; DynamicMaps 1.2.1 in game unless arranged; Air Pit North Gate in a plain raid; missing Books and
  CardBoard impact sounds; the server not checking keys; the reserved crowd kinds; the user's open Player-row and Equator South Gate options.
- Both maps' own "not checked" lists stay in the note as they stand (P section 2, R section 2, the open lists of the records): "complete" is a claim about scope, not about verification.

**S10. Release texts for nine maps (the lead; after the author's pass, on the user's word to prepare).** Depends on: S9, P28, R28, R29.
*Status 2026-11-29:* two fixes of that night touch RELEASED maps and belong into the changelog and the note: the teardown Error at the end of some Block raids (0.7.0; [native-decals.md](progress/native-decals.md)) and the Unity warning of Iceberg's ten mirrored acoustic trigger volumes (since 0.5.0; [spatial-audio.md](progress/spatial-audio.md)). Wording: what a player could see was a log line; no effect on picture or sound is known.

*Status 2026-11-29 (area lights; user: "ja das sieht auf jeden Fall besser aus, sollten wir für alle Karten übernehmen, auch die veröffentlichten. AreaLightProbe auf 1,0 passt, Lampenwert 1,0 auf Skybridge kann bleiben. Labs Replica sieht interessant aus, heben wir uns für später auf."):* Arena's area lights are built on the seven maps that have some, six of them RELEASED, on by default ([native-arealights.md](progress/native-arealights.md)). For S10: one changelog and note item with the per-map list of that record ("What changes for a player, per map"), the sentence that the author asked for them after the Skybridge pictures, and no claim that the author has seen any other map with them until the user says so (narrowed on 2026-11-30: see the status below); no key is public, so README, FORGE and the package texts name none. The dist is 486 files (the counts of S3 and S12 move: equator 25, airpit 23, bowl 28, iceberg 29, autoservice 28, yard 25, railwaystation 25). Labs Replica is a candidate for a later release (user), not part of 1.0.0. This note supersedes the earlier statements of this plan that the AreaLight family stays unported (the remark that Chop Shop and Block ship theirs unported, the open AreaLight gap of the look items, and "an AreaLight path" in the out-of-scope list) and narrows "no change to a released map's bundles, key files or sidecars": the sidecars of six released maps gained the flag `has_area_lights`; no bundle and no key file changed. Negative lights are never built and the scope rule of EFT's fade is not modelled: both are the lead's decisions on host evidence, reported to the user.

*Status 2026-11-30 (emission follow-up; quote in [airpit-release.md](progress/airpit-release.md), section of that date):* the author's sentence on the area lights is "ja ich denke die lichter passen alle" (the lights as a whole; no map, no single light, nothing about the scope rule or the negative lights), so S10 may use the author's own words (the author thinks the lights all fit; that "die lichter" means the area lights is the lead's reading of an answer to the question of 2026-11-29, and whether a text says so at all is the user's call). Two more changelog and note items for S10, both on RELEASED maps: Air Pit's emission cap 2.6 (the author's value by eye; four over-bright lamp materials, the Chinese lamps of the Asian shop among them, are lowered; every other Air Pit lamp unchanged) and the local emission cap of Iceberg's two chandeliers at the east spawn (2.6, the lead's start value from pictures; "approved by the author" only if the user says so after a look). No key is public; no bundle, key file or staged data file changed (the sidecars `airpit.json` and `iceberg.json` gained `emission_cap` and `local_emission_caps`); the dist stays at 486 files.

*Status 2026-11-30 (later; the author's answers and the final audit, [final-audit-20261130.md](progress/final-audit-20261130.md)):* the lead takes the user's sentence "ansonsten würde ich sagen ist das ganze release bereit" (said after asking for the audit) as the word to prepare; the publication word is not given. For S10: Iceberg's two chandeliers at 2.6 were seen by the author ("passt so"); the gates' volume was heard by the author ("tor-lautstärke passt": the texts may say that the author listened to the gate sounds and found their volume fine, nothing about single sounds); EFT's scope rule of the area-light fade is a known deviation (the lead's decision); one changelog item for the audit (the known-gap Warning for missing impact sounds gone from a player's log, developer switches ignored outside developer mode, one server line instead of nine; the hit-overlay Warnings stay as they were: the correction section of the audit record) and one known-limitation sentence about the harmless lines in EFT's own `errors.log` on the ported maps. Player-mode raids on a host date from 2026-10-10 and the newest player-mode log is a startup of the user's vanilla install of 2026-10-21 (client 0.3.0), until the user's raid on the vanilla install: the note says what was checked in which mode.
Every site (S4b section 2), edited together with its pins: README.md (title line, map table with two new rows, "All seven maps", "is new in 0.7.0" rewritten as "since 0.7.0", the crowd sentence, Compatibility,
upgrade paths, the example notice code, overview sentence, Scope, the per-map Known limitations), FORGE.md (list, per-map paragraphs, "All seven maps include bot navigation", "overview maps for all seven maps"),
CHANGELOG `## 1.0.0 - unreleased`, `docs/releases/v1.0.0.md` (template v0.7.0.md, with "Upgrading from 0.7.0" and the chain; placeholders greppable as `<[a-z-]+>` and `TBD-AT-PUBLICATION`; crowd and crowdless
lists; the verification and not-checked list), the generated `README.txt` and `ENCRYPTION_TEXT` of `make_release_zips.py` (`:686-709` per-map wrap lists, "for all nine maps on ..." only after S6's `verify-keys`;
`:788-840`; `PROSE_NAMES`), `docs/dist-manifest.md` ("Release 1.0.0 contract", counts, "The 14 stems are ..."), `docs/MAP-RECIPE.md` (lines 3 and 53), csproj Descriptions, the config descriptions of S3, AGENTS.md, HANDOFF.md,
INDEX. Wording rules: "Fort" and "Skybridge"; no "copy protection"; no public setting named; "approved by the author" only for quoted sentences; ArenaMode only in the neutral sentence ("whether and when ArenaMode
offers a map is its decision; no ArenaMode match was run from this project on Chop Shop, Block, Prison or Railway Station" while that holds); the completeness wording of decision 22.

*Status 2026-11-30 (evening; superseded by the status of 2026-12-03 below; S10, S11, S12 and the cut of S13 are done; record [release-preparation-20261130.md](progress/release-preparation-20261130.md)):* the texts and the version are committed (`b30baec`, corrected by `a6b93fe`, the player texts filled in `b0a7c8a`), the release build is `1.0.0+b0a7c8a` with every gate and a host run on it (developer mode on), and the ZIP is cut (`work/releases/1.0.0/pixeldrain-b0a7c8a/maschine-ArenaMapPort-1.0.0.zip`, 9,804,422,650 B). Of S13 the scan and the upload are NOT done, and S14 (publication) has not started: both wait for the user's explicit word. No raid with developer mode off was run on a 1.0.0 build.

*Status 2026-12-03 (the user's word of that day: the default-mode test and the merge of `fix/beaqo-time-guard` into 1.0.0):* the fix is merged, the build commit is `481c018`, S12 was repeated on it with the host run in the default mode, and the cut of S13 was made again (`work/releases/1.0.0/pixeldrain-481c018/maschine-ArenaMapPort-1.0.0.zip`, 9,804,422,999 B); the cut of `b0a7c8a` is superseded. The scan, the upload and S14 still wait for the user's explicit publication word.

*Status 2026-12-03 (evening; the user's word: "go, veröffentlichen. branch und worktree können gelöscht werden"):* S13 (scan, upload) and S14 (the publication commit, the fast-forward of `main`, tag `v1.0.0`, the push, the GitHub release) are done; 1.0.0 is PUBLISHED. Of S15 the merged branch `fix/beaqo-time-guard` and its worktree are removed; `feature/v1.0.0` stays until the user says otherwise. Open user items: HANDOFF.md, top block.

**S11. Version 1.0.0 sites.** Depends on: S10.
`ArenaMapPort.Client.csproj:23`, `ArenaMapPort.Server.csproj:35`, `Plugin.cs:30` (`PluginVersion`), `ModMetadata.cs:15`, and the stale-control literal `tools/tests/test_dll_versions.py:32`; then
`validate_dll_versions.ps1` -> `DLL_VERSIONS_OK 1.0.0`. The packer reads the version from the agreeing csproj values. No code compares the plugin version, the status contract stays schema 1, SPT `~4.1.5`
stays (S4b section 1). `KEYS_BUILT_FOR` (`make_release_zips.py:682`) stays pinned to `key-sources.json`.

**S12. Plan, release build and gates on the publication tree.** Depends on: S10, S11.
`make_release_zips.py --single --plan` (count, raw size, estimated ZIP); client Release build WITHOUT DllOnly (the seven old key files and bundles byte-identical, `OK stage ... (0 written)`) and server build;
.NET suite; full Python suite on a FROZEN committed tree (record HEAD at start and end); the PowerShell checks (`test_unity_log_scan.ps1`, the DynamicMaps contract, mutant and deploy scripts with both
DLLs, never beside another dotnet run); `validate_dll_versions.ps1`, `validate_map_descriptors.py`, `validate_distribution.py`, `validate_bundle_names.py`, `validate_port.py` for both new maps, `git diff --check`.
Then `verify-keys` again, the full host run (nine raids in one EFT process, the hideout, a bot raid per new map; S9 must) on the DLLs built from the commit that is cut. Details: section 5.

**S13. Cut, scan, upload.** Depends on: S12, the user's word to prepare for publication.
*State 2026-11-30:* the cut is done on the word to prepare; the scan and the upload wait for the user's explicit PUBLICATION word.
`make_release_zips.py --single --out work/releases/1.0.0/pixeldrain-<commit> --extract-check <empty scratch>` (about 3 minutes; the scratch needs about 9.7 GB), `--verify-only` WITHOUT `--single`,
`scan_virustotal.py --version 1.0.0` for the two DLLs only, `upload_pixeldrain.py` (dry run first: it checks the local files and the key lookup only, no network; about 26 minutes for about 9 GiB, keep `pixeldrain.json`; the real run's key check prints a warning if the file exceeds the account's reported limit).

**S14. Publication (only on the user's explicit word).** Depends on: S13, Needs the user 5.
Fill the placeholders by script and grep for leftovers, the publication commit (author `maschine34675`, the co-author trailer), report the commits ahead of `origin/main`, `git merge --ff-only` into `main`,
annotated tag `v1.0.0`, push `main` and the tag, GitHub release "ArenaMapPort 1.0.0" (note as body, only asset the `.sha256`, Latest, not a draft), check Pixeldrain's file info against the checksum.

**S15. Clean-up and records.** Depends on: S14.
Only on the user's word: merged branches and worktrees (each clean, `git worktree remove` without `--force`, then `prune`; the other session's worktree only if the user names it), the extract-check scratch, the
"Published" and "After the publication commit" sections of the records, AGENTS.md first paragraph, HANDOFF.md, the memory pointer; the user items (Forge, ArenaMode ids and pin, v0.5.0 body).

**S16. The maps that stay out (decision 22).** Depends on: S1, S10.
Option (a) of S4b is the default: keep the Catalog identities and tooling, change only texts ("the nine maps that ship"; AGENTS.md "Fourteen maps retain ..." gains the nine/five split; MAP-RECIPE line 3;
dist-manifest line 324). After S1 `build_remaining.ps1` still builds `airpit2`, `factory`, `custom`, `shoreline`, `woods`; deleting it, `park-unreleased-dist.ps1`'s `$parked` and the five Catalog rows is the
user's housekeeping after the release (option b: about 12 test files, the Catalog count pins, irreversible "permanent identity" rows). Wording rule: no sentence says what Factory, AirPit2 or Sawmill
are, and none says "every Arena map" or "the complete game": only the user's own sentence ("recycelte vanilla-maps", for Custom, Shoreline and Woods) is quoted, and the texts say "maps that reuse EFT
locations" at most. (S4b's suggested "1.0.0 is the complete set" is not used: decision 22 wins.)

**S17. ArenaMode hand-off.** Depends on: S14 (P29, R31).
Report only: the two ids, the donor rows (then `DONOR_ROWS` replaces `PENDING_DONOR_MAPS`), spawn-bound and gate facts, the capture-point notes, the monitor faces, the whitelist pin. ArenaMode is never edited from here.

## 2. Order across the two maps

- **Serial first:** S1 (re-reads, archives, the `build_remaining.ps1` guard) before any extraction or Unity run.
- **Parallel (two writers, one branch, additive rows):** Phase A (P1 to P7, R1 to R6) and Phase B part 1 (P8 to P17, R7 to R15). CPU and about 2 GB RAM per oracle run; extraction about 6 to 10 minutes per
  package; neither writer runs dotnet, Unity, a staging build or the deploy. Shared outputs (`work/extract/spectator-*` manifests, gate-sound clips, art) run one map after the other.
- **Lead only, single-threaded:** S3 (one commit), every dotnet build or test, the full Python suite, every Unity build, every client Release build, `dist/`, the deploy and GPU-2 (check `uibridge_status` for
  the other session first). One gate run at a time (`dist/`, `obj/`, the 40-minute Python suite).
- **Serial by rule:** S3 -> S4 (Prison U1, then Railway Station U1) -> S5 (pass 1, pass 2, backup) -> S6 -> host rounds one map at a time. (Lead, 2026-11-28: S4 ran BEFORE S3. The Unity build reads the package, `tools/maps/<stem>.json` and the door sidecar, no native flag and no release list, and `-FullMap` regenerates `base.json`; both builds were accepted the same evening, so the promotion starts from built meshes. The rest of the order stands.)
- **Parallel again after S6:** per-map host analysis offline (spawn rows on the built mesh P24/R22, distant-shadow census P25/R24, overview generation S7) can run beside each other; only the host sessions
  and the Unity probe (if used) serialise.
- **Last:** the author's pass (P28, R28), then S10 to S14 in order.
- File owners: per-map files, their writers; shared single-line lists, the lead; HANDOFF.md, AGENTS.md, INDEX, this plan, the lead after the writers' record sections (`work/tmp/<stem>-phase-<x>/record-section.md`).

## 3. Risks of doing two maps at once and of the release

1. **The first-staging trap.** With both maps registered, pass 1 creates Prison's key and fails at Railway Station's Exec; the missing-bundle Error stops both passes until every bundle row exists (S4a 3.4,
   csproj structure, not executed). Mitigation: both U1 builds finish first; the expected failure is written into the records; the second pass is checked for byte-identical Prison output.
2. **Two new content keys at once.** A lost key means every released bundle of that map stops opening on rotation (AGENTS.md "Never commit, ship ..."); the backup is the user's and was an open item after the
   0.5.0 and 0.6.0 key creations (S4b 5.1). Mitigation: report at the moment, ask for the confirmation sentence, never read the key files.
3. **A registered but unstaged tree** (S3 to S5): `validate_distribution.py`, `make_release_zips.py --plan` and the deploy script refuse by design; a `-DllOnly` deploy of such a build would log
   `Required map file is missing` warnings on the host. Mitigation: no deploy between S3 and S5.
4. **The pins.** About 45 files spell seven; the Yard promotion's first .NET run had 90 failures, all pins, and a missed pin fails late in a 40-minute Python run (S4a 7). Mitigation: one commit, the checklist
   test and a grep for "seven" before the gates.
5. **Shared Unity store.** One `ArenaImport` store and one project lease: two builds at once corrupt each other; mesh ids repeat across packages (Bay5 and Bowl shared 798) and Prison and Railway Station share
   ids too (R risk 14: `Prison_Concrete_Trims`, `Bowl_entrance gate`, `park02`). Mitigation: serial builds, `MeshImporter` per package, `validate_bundle_roundtrip.py` stays in every build.
6. **Unity entitlement.** `UpdateDate` 2026-12-21; the first attempt of a map stops after about 4 minutes on an unknown normal texture (Yard), Prison's `Cobblestone_corner_N` is known and P3 exists for it. If the
   work passes the date the Hub sign-in is the user's (Needs the user 8).
7. **Size.** About 9.0 GiB and 472 files is 24 percent above the file that worked on Pixeldrain; the account's reported per-file limit was read on 2026-11-28 and is more than ten times the estimate (decision 1), so the size is no form risk; the multi-part layout stays available; a failed upload costs a full second upload (about 26 minutes). Disk: 220 GB free on D:, the cut needs about 19 GB plus the bundles.
8. **Railway Station's unknowns that can reorder the schedule:** the AreaLight gap (174 + 171 components, the one finding that can add a work package, R23), the glass queue (321 of 463, R23), no occlusion culling
   at 5.01 M LOD0 triangles in one 130 x 72 m box (R risk 3: measure before judging), roof and track-bed surfaces off Arena's mesh (R risk 4), Metal-class rooms at 50 m shoebox size (R26).
9. **Prison's unknowns:** the north pocket versus Arena's volume (the mesh ends at z 3.22, three markers and the pocket's far end are off it, P risk 1), the 1.90 to 1.93 m south gate clearance (Phase B, 2026-11-28: was 1.96 m), 10 of 33 born points clearing
   1.35 m, night darkness (611 small lamps, no fill lights), the heaviest lit map so far (611 lights, about 29 with realtime shadows, 134 / 94 / 309 / 213 flares) measured first with the limiter lifted, the
   saturating `far_fight` ambient players (P risks 1, 3, 7, 11, 13, 15).
10. **Unreviewed scratch numbers.** Both surveys' native packages are UNREVIEWED scratch; Railway Station's 18 + 8 reviewed rows rest on a circular scratch contract (R risk 7) and Prison's counts are not host
    numbers. Nothing in a plan is "verified" until the package, the build or a raid says so.
11. **"Complete" and "1.0.0" invite a stable reading.** Mitigation: the note keeps the per-map "not checked" lists, says the bundles need the player's own Arena build, and states what the nine maps are without
    claiming every Arena map (decision 22); "approved by the author" stays limited to quoted sentences.
12. **Shared-file collisions between two writers** (S4a 2.1): same-line lists, the dict tails of one-row tables, the adjacent descriptor Catalog rows. Mitigation: S2's protocol; the lead merges and owns the lists.
13. **The other session** shares `tools/tests/test_normal_texture_import.ps1` and `tools/validate/validate_bundle_roundtrip.py` (its worktree edits both, 37 files against main): a merge conflict is possible when
    it lands, and GPU-2 may be in use by it. Mitigation: never touch the worktree, read `uibridge_status` before every host action.
14. **Arena can change underneath.** A hotfix that rewrites a sampled stream needs a new wrap (Prison's 681 MB stream gives only 1 MiB of the 2.6 MB sample; its three small streams, read whole, are the likelier to change, S0); for Railway Station which of the 2 or 3 BuildSettings copies of each Train scene the preset loads at runtime is unresolved (S4a blockers; the plan takes the largest copy that carries the streams, as Yard did), and it decides the key-source row; a newer build than 0.6.2.0.48767 may exist (not checked). Re-read the
    build and re-run the scene-index pins before the first Unity build and before the cut.
15. **A load-dependent test.** `CryptoThroughputTests` runs alone since `27651f1`; rerun it on a quiet machine before reading a failure as a defect (AGENTS.md).

## 4. Deliberately not in this plan

Custom, Shoreline, Woods (user), Factory, AirPit2, Sawmill, Labs Replica and Draft; the removal of the parked Catalog identities, sidecars, plans, `build_remaining.ps1` beyond the two refusals,
`park-unreleased-dist.ps1`'s parked list (S4a G9, S4b option b: after the release, the user's call); the generalisation refactors of S4a section 5 (G1 the csproj first-stage fix, G2 the checklist test extension,
G3 the `foreach` arrays from the registry, G4 a table for `MapLightingDefaults` and `ShaderStandinPolicy`, G5 descriptor flags for the HAS-lists, G6 a generated `ValidateSet`, G7 the 25 prose strings as one phrase,
G8 registry counts instead of literals); of these G2 is cheap, test-only and de-risking and is left to the lead's decision, the others are not wanted before the release; BlastGang, CheckPoint, OverRun, LastHero and
every `_winter` preset, ShootOut; any crowd for either map; an AreaLight path, occlusion culling, reflection probes, interactive doors and breakable windows before a host finding; a fixed clock; any change to a
released map's bundles, key files or sidecars (the seven key files stay byte-identical); a 1.2.1 install on the host unless the user arranges it; every ArenaMode change (the user's repository); anything
deployed to `D:\SPT41vanilla`; the other session's worktree.

## 5. Release recipe for 1.0.0

Built from the 0.6.0 and 0.7.0 records and S4b section 6. Lessons in brackets. Nothing in it runs before S9's must items and the user's word to prepare; steps 9 to 14 (scan, upload, placeholders, merge, tag and push, GitHub release, clean-up) wait for the user's explicit publication word (corrected 2026-11-30: the sentence named steps "14 to 16" of an earlier numbering).

1. **Before anything:** `git status` clean, `git worktree list`, `git rev-list --left-right --count origin/main...main`; the Unity `UpdateDate` and `uibridge_status` before any host action [0.7.0: a deploy meeting
   another session's host run cost time]; never write into `D:\SPT41` by hand.
2. **Texts stage** (S10, S11): version, CHANGELOG, `docs/releases/v1.0.0.md` with placeholders, README, FORGE, dist-manifest, packer prose and pins, MAP-RECIPE, AGENTS.md, HANDOFF.md, INDEX, the record
   `docs/progress/release-preparation-<date>.md` [0.7.0: six stale "the author has not seen" statements survived until the audit; audit every sentence about the author against the quoted words].
3. **Plan:** `make_release_zips.py --single --plan` [the 0.7.0 estimate was 21,324 B low].
4. **Release build on the publication tree:** client Release build WITHOUT `-p:ArenaMapPortDllOnly=true` and server Release build; the seven old key files byte-identical; hash the staged DLLs and compare them
   again at the cut [the commit suffix changes with every rebuild: the DLLs must be built from the commit that is cut].
5. **Gates:** .NET (`CryptoThroughputTests` load-dependent), the full Python suite on a frozen committed tree [0.7.0: the checkout moved under a run; doc edits during a run are harmless only if no test
   reads them], the PowerShell checks, `DLL_VERSIONS_OK 1.0.0`, `validate_map_descriptors.py`, `validate_distribution.py`, `validate_bundle_names.py`, `validate_port.py` for both new maps, `git diff --check`.
6. **`verify-keys`** read-only on every Arena build at hand, per map the wrap list for the note.
7. **Host run on GPU-2:** `uibridge_status`, dry run then `-Confirm`, wait for Syncthing, restart the server and compare its DLL hash, nine plain PMC raids in ONE EFT process each with the map screen opened
   once, the hideout, a bot raid per map, 0 ArenaMapPort and 0 DynamicMaps warnings, grass lines; end state main menu, no lease, hooks off.
8. **Cut:** `make_release_zips.py --single --out work/releases/1.0.0/pixeldrain-<commit> --extract-check <EMPTY scratch>`, then `--verify-only` without `--single` [passing `--single` was a trap];
   `RELEASE_ZIPS_BUILT`, `RELEASE_ZIPS_VERIFIED 1.0.0 (single ZIP)`.
9. **Scan:** `scan_virustotal.py --version 1.0.0`, the two DLLs only; record hashes and engine counts.
10. **Upload:** `upload_pixeldrain.py --version 1.0.0 --release-dir work/releases/1.0.0/pixeldrain-<commit> --timeout 300`, `--dry-run` first (offline: local checks only; the account's limit was read on 2026-11-28, decision 1); keep `pixeldrain.json`.
11. **Placeholders** by script (0.7.0: 53 tokens), none left (`grep`), pin tests of the final texts (`test_release_zips.py`, `test_changelog.py`, `test_crowdless_maps.py`, `test_new_map_checklist.py`,
    `test_dll_versions.py`), the publication commit.
12. **Merge and push (the user's explicit word):** report the commits ahead, `git checkout main`, `git merge --ff-only feature/v1.0.0`, annotated tag `v1.0.0`, `git push origin main`, `git push origin v1.0.0`
    [the user's word for 0.7.0 covered number, clean-up and publication together; get the same for 1.0.0].
13. **GitHub release** "ArenaMapPort 1.0.0": the note without its title line as body, only asset `maschine-ArenaMapPort-1.0.0.sha256`, Latest, not a draft; check Pixeldrain's file info (name, size, SHA-256).
14. **Clean-up** (on the user's word): merged branches and worktrees, scratch; **records** ("Published", "After the publication commit"), HANDOFF.md, AGENTS.md first paragraph, memory pointer; the user items
    (Forge entry, ArenaMode ids and pin, v0.5.0 body).
