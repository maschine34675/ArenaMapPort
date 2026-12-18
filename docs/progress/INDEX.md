# Progress log index

This folder is the project's append-only build/fix/validate history: one file per milestone, audit,
fix or validation round, each with host-test or command-output evidence. Files are **appended to, never
rewritten** — a later pass that changes something adds a new dated section or a new file rather than
editing an old conclusion out. [HANDOFF.md](../../HANDOFF.md) is the one place that holds the current
dated state in one screen; read it before this index if you only have a minute.

## Current — read these for the area you touch

- [indoor-zone-ids.md](indoor-zone-ids.md) — **2026-12-17**: release 1.0.1 (branch `fix/indoor-zone-ids`, code `817632d`): the indoor zones of Fort, Iceberg, Bowl, Block and Chop Shop (Arena numbers none there) get one number per building so that the winter event's frost ends indoors and AI mods that read the number see rooms as indoors; the three building brain layers of the boss Knight's group stay off on a ported map (decompile only); cause, rule, per-map numbers, Fort host evidence, what is not verified.
- [release-preparation-20261217.md](release-preparation-20261217.md) — **2026-12-17**, PUBLISHED on **2026-12-18**: release 1.0.1 (branch `fix/indoor-zone-ids`, build `4a43e68`, both DLLs `1.0.1+4a43e68`; the full ZIP on Pixeldrain and a small update ZIP for a complete 1.0.0 as a GitHub release asset, the user's choice of the form): two fixes (the indoor zone numbers and the freeze fix of 12 December), one precaution (the building brain layers) and four key files with one more wrap for Arena 0.6.3.0.49246; the three builds and why each replaced the one before, the gates (.NET 4,304, `VERIFY_KEYS 27 of 27`, `OPENED 15 of 15 bundles`), the deploy and the host run on GPU-2 in the default mode, the Error line of another mod explained from its code (with a correction of the first build's attribution), the cut, what is not verified (no raid on Arena 0.6.3), the lead's decisions and the open steps on the user's word (history), then the section "2026-12-18 - Published": the user's words, the steps with their tool lines, VirusTotal, the update ZIP with its eight entries, checks and limits, what is not verified, the user items and the rules added.
- [../PLAN-1.0.0.md](../PLAN-1.0.0.md) — **2026-11-28**: the umbrella plan of release 1.0.0 (Prison "Fort" and Railway Station "Skybridge", the eighth and ninth map, together; branch `feature/v1.0.0`): the user's request, the lead's 24 decisions, one consolidated "Needs the user" list, the shared items S1 to S17 (guards, the one lock-step promotion, builds, two-pass first staging, overviews, release texts, gates, cut, publication), order, risks and the release recipe.
- [../PLAN-PRISON.md](../PLAN-PRISON.md) — **2026-11-28**: Prison (`arena_prison`, "Fort") as the eighth map: survey digest, the lead's decisions as they apply, 29 ordered items in four phases (package, offline raid, host, the author), Prison-specific risks; the record is [prison-release.md](prison-release.md).
- [prison-release.md](prison-release.md) — **2026-11-28**: Prison's dated record (start: request, the surveys and what they found, the plan; Phase A; Phase B part 1; Phase B part 2 with the consolidated hand-off lists for the promotion; item 22, the first Unity build with the RGBA32 normal-texture fix and the lead's read of the built NavMesh; the lock-step promotion into `ArenaMapRegistry.All`; the first staging with the two-pass key creation, the first host raids on GPU-2 and the fixes of that round (2026-11-28/29); the DynamicMaps overview with the lead's gates and its check in the game (2026-11-29); host round 3 of 2026-11-29 (rain drops, all nine maps with bots in one process, the two defects the Unity log showed and their fixes)); appended, never rewritten.
- [../PLAN-RAILWAYSTATION.md](../PLAN-RAILWAYSTATION.md) — **2026-11-28**: Railway Station (`arena_railwaystation`, "Skybridge", Arena's `Arena_Train` family) as the ninth map: decisions, 31 ordered items (Phases A to D, seven of them umbrella or user items), risks (the AreaLight gap, the glass queue, density without occlusion culling); the record is [railwaystation-release.md](railwaystation-release.md).
- [railwaystation-release.md](railwaystation-release.md) — **2026-11-28**: Railway Station's dated record (start: request, surveys, plan; Phase A; Phase B part 1; Phase B part 2 with the consolidated hand-off lists for the promotion; item 22, the first Unity build and the lead's read of the built NavMesh; the lock-step promotion into `ArenaMapRegistry.All`; the first staging with the two-pass key creation, the first host raids on GPU-2 and the fixes of that round (2026-11-28/29); the DynamicMaps overview with the lead's gates and its check in the game (2026-11-29); host round 3 of 2026-11-29 (rain drops, all nine maps with bots in one process, the two defects the Unity log showed and their fixes)); appended, never rewritten.
- [native-arealights.md](native-arealights.md) — **2026-11-29**: Arena's own area lights on the seven maps that have some (Equator, Air Pit, Bowl, Iceberg, Chop Shop, Block, Railway Station; Bay5 and Fort have none), built at raid time through EFT's `AreaLight` class from one staged data file per map, ON by default, the six released maps among them (user decision of that day after the Skybridge probe pictures): census, extractor and its decision rules (effective intensity, follow rows, negative lights never built), staging and validators (dist 486 files), client, keys, three host rounds on GPU-2 with the findings F1, F2 and F4 (negative lights made walkable places black; a scaled parent; F3 was a text-only note and is not kept), a scope view, the cost, the per-map list of what changes for a player, "Not checked".
- [indoor-cover-snapshot.md](indoor-cover-snapshot.md) — **2026-12-12**: the one-frame indoor floor classification a few seconds into every raid (ArenaMode measured 0.6 to 1.3 s on Fort in 28 of 28 team assemblies): its cause (one GPU `ReadPixels` stall per cover sample on every map but Bay5, 25 per floor-like renderer), the per-map cost table from the host logs, the fix (one `CaptureDepthSnapshot` on every map, per-texel reads only as the fallback, `cover=` and `snapshotMs=` on the `classified:` line), why the classified set stays the same, the pins, and the host check of the same evening on GPU-2 (A/B of both reads: 0 mismatches in 223,700 points on the nine maps; the pass 126 to 195 ms where its per-texel reads alone took 0.7 to 3.2 s, Bay5 unchanged); ArenaMode's assembly not re-measured.
- [beaqo-time-guard.md](beaqo-time-guard.md) — **2026-12-03**: the time-of-day guard next to BEAQO 1.1 (BEAQO carries a copy of this mod's `InitWeather` prefix that made our maps start at noon; `TimeOfDayRepairs.PrefixPatch()` and `DropForeignStartTime`; unit-tested, not run in the game with BEAQO), merged into 1.0.0 the same day; the second overlap (the muzzle-flare mask) is described and unchanged.
- [release-preparation-20261130.md](release-preparation-20261130.md) — **2026-11-30, 2026-12-03**: release 1.0.0, prepared twice and PUBLISHED on 2026-12-03 (build `481c018` with the BEAQO fix, a host run in the default mode, the cut, the scan, the upload and the publication: the sections of 2026-12-03; the cut of `b0a7c8a` is superseded and was never uploaded). The version and the texts, three builds and why (the audit's wrong finding, the build-commit rule of the packer), the gates and the host run of the build commit `b0a7c8a`, the cut with its size and SHA-256, what was not verified on 30 November (no raid with developer mode off: settled on 3 December by a host run in the default mode), and the publication steps (done on 2026-12-03 on the user's word).
- [final-audit-20261130.md](final-audit-20261130.md) — **2026-11-30**: the last look before 1.0.0. The user's answers of that day with their scope (the chandeliers at 2.6, the gates' volume, the scope rule as the lead's decision, the word to prepare the release); the audit of developer tools outside developer mode and of the logging (what is clean, what was fixed: false-alarm Warnings, six archived developer switches, the server's nine lines), what was left and why, EFT's own errors.log lines, the state of player-mode evidence.
- [airpit-release.md](airpit-release.md) and [iceberg-release.md](iceberg-release.md), sections of **2026-11-30**: the emission follow-up after the author's look at the lights. Air Pit's `EmissionCap` default 2.6 (the author's value; four lamp materials lowered; `EmissionDefaultsModel` as a per-map history table at revision 2), the lead's look (one picture each, in-game night) at the strongest emissives of Chop Shop, Skybridge, Block, Equator and Bowl (no further outlier among what was seen; Bay5 and Fort not visited, four projector heads not judged), and the local emission cap for listed objects (`LocalEmissionCaps`, per-slot property blocks): Iceberg's two chandeliers at the east spawn at 2.6, the lead's start value, host-run on GPU-2; the author looked at them later that day: "passt so". The author's sentence on the area lights is in [native-arealights.md](native-arealights.md), section of the same date.
- [arena-locations-20261129.md](arena-locations-20261129.md) — **2026-11-29**: what every location of the installed Arena build is (read-only census of the 36 presets against the 388 build scenes): Sawmill has a preset, texts, art and a sound bake but NO scenes in the build, so it cannot be ported from this install; what Factory, AirPit2, Labs Replica and Draft are; the public sources on Sawmill. Current.

- [dynamicmaps-130.md](dynamicmaps-130.md) — **2026-11-20**: the DynamicMaps 1.3.0 owned-folder loader (`DynamicMapsOwnedCatalog`, scoped scan merge before preference registration, weak identity cache), the retained 1.2.1 path, contract checks against both release DLLs and twelve source mutants (four added on 2026-11-22 for CODE-1); native GPU-2 acceptance of the 1.3.0 loader on Iceberg and Factory (source `b7fb819`); 1.2.1 offline only since the loader changed; merged into `feature/yard` on 2026-11-22 (`4587e5b`), the merged build ran on GPU-2 the same day (seven overviews, release-preparation-20261121.md section "2026-11-22"); the lead's notes of that day are appended.
- [yard-dynamicmaps.md](yard-dynamicmaps.md) — Block/Yard overview from the accepted connected routes, both start pockets, raised paths and owned DynamicMaps package (2026-11-21): the seventh owned pack (two files), native GPU-2 raid on code `8a1ec4e` (a 0.6.0 build: 18 catalogue entries, five positions/headings) with DynamicMaps 1.3.0; merged 2026-11-22 (`4587e5b`) and opened on the merged build `0.7.0+3dcf98d` at two positions.

- [native-grass.md](native-grass.md) — **2026-11-22, wind**: the author saw the grass and asked for the sway (user: "Block passt, Regentropfen auch, mir fiel aber gerade auf dass das Gras sich nicht im Wind bewegt, bekommen wir das auch noch hin? beim drüberlaufen wird es zumindest platt gedrückt"); cause (a ported map has no EFT `WindCalculator`, so the global `_WindTimeScaledVector` of `Foliage_Simple` never advances; trampling is a separate mechanism that already works), the repair `NativeGrassWind` / `NativeGrassWindModel` (commit `0ee4442`, key `Map (<key>)/GrassWind`, default on), tests, review, gates, the GPU-2 run of 11:02 to 11:12 on Block, Bowl and Iceberg with the `[GrassWind]` lines and frame comparisons, and the list of what is not checked (the author says the grass fits, "ja das Gras passt jetzt", 2026-11-22).
- [native-grass.md](native-grass.md) — **2026-11-21, stage 2**: the grass ships by default (user: "regentropfen ausliefern, standardmäßig an. das gras als zusätzliches bundle ausliefern, standardmäßig an. auf alle maps anwenden") as an additional encrypted bundle `<map_key>_grass.bundle` on Bowl, Iceberg and Yard: the project's grass pack (format AMGP v1, built from Arena's files by `tools/extract/extract_grass.py`), the keys `Map (<key>)/Grass` (default on), `GrassDrawing`, `GrassArt`, `GrassUpload`, the descriptor flag `HasNativeGrass`, the failure policy and reason codes, every pipeline place, tests, review outcome; unit-tested; **staged, validated (`DISTRIBUTION_OK 7 maps 21 bundles 3 grass bundles`, 422 files) and host-run on GPU-2 the same evening**: Bowl (113,643 clumps), Iceberg and Yard draw from their bundles by default at about 0.16 to 0.27 ms per frame, Equator and the hideout stay clean; the author has seen it without wind motion (2026-11-22, see the wind entry above); release texts wait for the user's word; and see the stage-1 entry below.
- [native-grass.md](native-grass.md) — **2026-11-21**: Yard's native grass, stage 1 (PLAN-YARD items 22 and 23): a developer-gated probe (`Map (arena_yard)/NativeGrass`, default Off) that builds Arena's grass through EFT's own GPUInstancer runtime at raid start, the art read from the player's verified Arena files into memory only (shape E); build order, lifecycle contract, keys, log lines, review outcome, the limiter-bound baseline. Unit-tested; **host-run on GPU-2 the same day**: it draws with Arena's art, costs about 0.11 to 0.14 ms per frame at the densest view with the limiter lifted, and leaves the hideout, a second raid, another map and a vanilla Ground Zero raid clean; one raid-end rebuild corrected. The author saw it (still, without wind) on 2026-11-22 and asked for the sway, see the wind entry above; shipping is the user's decision.

- [autoservice-dynamicmaps.md](autoservice-dynamicmaps.md) — Chop Shop overview, source geometry and owned package integration (2026-11-14).

- [spawn-rows-and-pocket-exits.md](spawn-rows-and-pocket-exits.md) — **2026-11-12**: 39 appended Bot spawn rows on the six maps (Chop Shop 16, Equator 16,
  Bay5 16, Iceberg 17, Air Pit 20, Bowl 21) for ArenaMode's 25 m rule, the ten non-Equator exits moved into the team pockets so the green flares mark the
  start areas (rule R3, consequences R4, Chop Shop's appended rows R5), the offline tool `tools/validate/spawn_coverage.py` and its layout tests, Chop Shop's
  marker at 743/428; gates, deploy, GPU-2 raids on all six maps and two ArenaMode Team Deathmatch runs (Bowl, Iceberg), "Not checked", the hand-off list for
  the ArenaMode session. Supersedes the 10 m exit rule of [exfils-stage2.md](exfils-stage2.md) and the bot-row counts of the older records.

- [arena-update-20261101.md](arena-update-20261101.md) — Arena 0.6.2.0.48473 (2026-11-01): keys of 0.4.0 and Iceberg verified on the VM and
  MASCHINE11, file and object diff against 0.6.1 (renumbered shared-file pointers and two dust meshes only), test adjustments; no rebuild.

- [arena-update-20261217.md](arena-update-20261217.md) — Arena 0.6.3.0.49246 (2026-12-17): one scene inserted at BuildSettings index 135 moves the key-source
  files of Air Pit, Iceberg, Yard and Railway Station (three files also change size, in Iceberg and Block), so four of the nine key files do not unlock; second key-source table
  `tools/bundle/key-sources.0.6.3.json`, how wraps for several Arena builds work, what a player sees (read from the code), open results of the lead's steps.

- [iceberg-dynamicmaps.md](iceberg-dynamicmaps.md) — Iceberg overview from the connected native routes, owned package integration, scoped deployment and GPU-2 marker/heading acceptance on 2026-10-31.

- [release-preparation-20261029.md](release-preparation-20261029.md) — current 0.4.0 release notes,
- [release-preparation-20261121.md](release-preparation-20261121.md) - **0.7.0 preparation (2026-11-21) and publication (2026-11-22, section "After the publication commit")**: version bump to 0.7.0, the texts (CHANGELOG, release note with placeholders, README, FORGE, dist-manifest, packer prose), the seven-map feature matrix, readiness table, open verification items, decisions for the user (number, limits, ArenaMode, grass and rain wording) and the steps left until publication. A dated section "2026-11-22" is appended: the merge of the two DynamicMaps branches (`4587e5b`), the review, the gates and the GPU-2 run of the merged build `0.7.0+3dcf98d` (424 files; development state, not the publication build). A second dated section "2026-11-22 (2)" is appended: the author's statement (Block, the rain drops, the grass seen), the grass wind and its GPU-2 run (build `0.7.0+0ee4442`), the two commits of the other session (`1c5feef`, `27651f1`), the two Python runs and what is still open. A last section "After the publication commit" records the release build, the gates, the GPU-2 run, the cut, the scan, the upload, the merge, the cleanup and the GitHub release (0.7.0 is PUBLISHED, 2026-11-22).
- [release-preparation-20261113.md](release-preparation-20261113.md) - **0.6.0 preparation (2026-11-13) and publication (2026-11-14, section "Published")**: version bump to 0.6.0, the texts (CHANGELOG, release note with placeholders, README, FORGE, dist-manifest, packer texts), the readiness table (DONE / TO DO AT PUBLICATION / USER / RISK) and the open verification items; nothing cut, scanned, uploaded, tagged or pushed.
- [release-preparation-20261107.md](release-preparation-20261107.md) - **0.5.0 preparation (2026-11-07)**: the commits (`8a407cf`, `f6fb5cb`, the merge `a18ecd7` with the Uninstall.exe tolerance), the gates before and after the merge, the host run on GPU-2 (five maps, Iceberg with a 20 s gate hold, an extraction at the West Gate and a Medium-bots raid, the hideout, 0 warnings), the cut (`maschine-ArenaMapPort-0.5.0.zip`, 5,370,649,086 B, extract-check and verify-only OK) and the VirusTotal scan (0/75 both DLLs); publication pending the user's go.
  five-part GitHub package plan, final rebuild/authentication requirements and explicit audio limits.
  Superseded in part by the 2026-10-29 evening fixes (`8941caa`, `52c8a28`): the release audit (no blocker), the crowd worker,
  the five-part texts; the cut `github-8941caa` is itself superseded. `52c8a28` was host-run on GPU-2 (20:55-21:08: four plain
  PMC raids without bots, the hideout once, the crowd build 2.08-2.16 s on the main thread, 0 ArenaMapPort warnings; section
  "The 52c8a28 state"); the release DLLs are still to be rebuilt and publication stays postponed (the `fe45b84` package is
  the host-verified fallback). Late on 2026-10-29 the Equator noise got a cause (`equator-noise-bundle-block.md`): the Equator
  scenes bundle of every package so far carries one defective block, so the 0.4.0 package is to be re-cut after the repair. The repair was staged, deployed and host-verified by numbers on 2026-10-30; the `a4aa0af`
  DLLs, their VirusTotal scan and the `github-a4aa0af` cut are superseded (both DLLs are rebuilt and rescanned, and the five-part package is cut again
  from the commit that carries the 2026-10-30 texts). **The release form changed on 2026-10-30 (user decision): one whole ZIP on Pixeldrain like 0.3.0, no five-part
  split** (last section of the file; the five-part cuts are superseded and the player texts say "the release ZIP" again).

- [release-sweep-20261029.md](release-sweep-20261029.md) — mixed native checks on both hosts,
  spectator diagnostic gating, late physics sound callback fix and remaining audio limits. Its 2026-10-29 correction
  names both silent prop types (Books and CardBoard: 39 Equator props).

- [spectator-shared-textures.md](spectator-shared-textures.md) — 0.4.0: shared texture staging,
  graph/manifest/image integrity, safe development-package migration and release-candidate checks.

- [equator-noise-bundle-block.md](equator-noise-bundle-block.md) — the cause of the intermittent Equator noise (found offline late on
  2026-10-29 from the user's NoiseProbe captures; host-verified by numbers on GPU-2 on 2026-10-30, not listened to): block 6657 of `arena_equator_scenes.bundle` carries the LZ4HC
  flag with csize == usize, Unity plays it raw, and the compressed bytes come out of the ambient clip `moll_indoor_wind_04` as a 4.5 s burst of
  static every wind cycle; UnityPy's `chunk_based_compress` (`>` where `>=` is needed), written by the identity-patch step, is the origin. The
  repair step, the `validate_bundle_blocks.py` validator, the release consequence (the 0.3.0 and local 0.4.0 Equator bundles carry it, Bay5, Air Pit
  and Bowl do not), what stays open and the GPU-2 before/after recipe with its result (ON 1,581 ms before the repair, 0-73 ms after).
- [spectator-audio.md](spectator-audio.md) — overlapping original participating calls across all four
  crowds; shared audio, up to two independent spatial/room sources, 1.6-3.2 s cadence (4.0-8.0 s since 2026-10-30) and cleanup; since 2026-10-30 also the crowd murmur bed
  (Arena's crowd-ambience clip, mono with a crossfaded loop seam, one looping source per k-means stand of the spectator positions, the public `SpectatorCrowd` contract;
  host verification pending);
  intermittent-noise investigation: KeepReverb comparison negative, spectator-only comparison available; since
  2026-10-29 also the NoiseProbe developer diagnostic (burst detector, event ring, mark key, self-test, capture;
  unit-tested; run on GPU-2 on the evening of 2026-10-29, where it arms on a stereo driver under a 5.1 speaker mode since
  `52c8a28` and its self-test read 1 of 4 on a loud background, and by the user on MASCHINE11, whose four captures were analysed
  afterwards) and the ranked hypotheses of the lead's investigation (none above about 25 %, with the questions for the user;
  superseded the same night: the cause is the compressed bundle block of [equator-noise-bundle-block.md](equator-noise-bundle-block.md)).
  Appended 2026-11-02: the corrections from the crowd-reaction analysis (no `StartRound` bank, Arena's in-match crowd beds), the Neutral bed that replaced the
  postmatch bed, and **"Action-bound reactions, phase A (offline)"**: the 70 reaction clips of six fan banks (counts, pools, manifest `reactions` object), the eight-member
  `SpectatorCrowd` contract (`ReactionKinds`, `ClaimReactions`, `React`, `ReleaseReactions`; kinds 1 to 5 implemented, 6 and 7 reserved), the planner and glue (relaxation order,
  voices, cooldowns, swell, the drain before the living-player guard), developer keys and demo, NoiseProbe tokens, test totals, dist 353 files, and what is **not** done:
  no host run, nobody listened (host checklist at the end of the section). Design and decisions: [../PLAN-CROWD-REACTIONS.md](../PLAN-CROWD-REACTIONS.md).
  Appended 2026-11-07: **"Reaction roar layer: Arena's Cheer and Angry beds replace the murmur swell"** (user decision; the phase-A swell and its key `ReactionSwell` are removed; six beds exported at a common -32 dBFS RMS, manifest `reaction_beds`, model with kind table, envelope and volume law, glue with the murmur's stands, keys `ReactionBeds` and `ReactionBedVolume`, NoiseProbe `roar+`/`roar-`, review round, 3,184 .NET tests, dist 359 files, `spectator-audio/` 91 files; host-run on GPU-2 on 2026-11-07, the record at the end of the section; approved by the user's ear on 2026-11-07, "Listened" paragraph).
  Appended 2026-11-07 evening: roar beds exported at -26 dBFS RMS (-32 was the 0.5.0 export), key `ReactionBedVolume` default back at 1.0 (a saved 2.0 moves to 1.0 once); see spectator-audio.md "2026-11-07 evening - roar beds exported at -26 dBFS RMS, the key back at 1.0 (user)"; not yet listened to.
- [spectators-allmaps.md](spectators-allmaps.md) — original crowds on all four maps: Equator day/night,
  Bay5's translated group and inactive legacy colliders, Bowl and the accepted AirPit crowd; shared runtime,
  exact source/animation audits, staging and release packaging; since 2026-10-29 the crowd package is prepared on a
  worker thread with CNG hashing (host run of `52c8a28`: 2.08-2.16 s per raid remain on the main thread instead of
  about 4.7 s), with the correction of the wiring order and the host baseline of `fe45b84`.
- [airpit-spectator.md](airpit-spectator.md) — the initial AirPit gallery crowd: 99 original placements,
  15 appearances, shared skinned meshes and staggered original idle/cheer animations; source recovery,
  original Euler rotation order and map-scoped lifecycle.

- [score-monitors.md](score-monitors.md) — Arena's TV screens show a mode's timer, team score and alive counts (2026-10-25): the
  holder extractor and `tools/maps/<stem>.monitors.json`, the nine-sprite artwork package, the three faces, the public contract
  `ArenaMapPort.Client.ScoreMonitors` (append-only, bound by name from ArenaMode), the lift in front of the TV's opaque screen quad
  (`Monitors/ScreenLift`), the developer demo, the ArenaMode binder and Team Deathmatch mapping as code blocks. Host-verified on GPU-2
  the same day in the developer demo on all four maps (negative control included); ArenaMode 0.4.0 and later has adopted it (user, 2026-11-07) and shows timer and scores on the monitors; a plain raid without a mode still claims nothing.
- [gate-sounds.md](gate-sounds.md) — Arena's gate and door sounds (2026-10-25): the `EntitySoundPlayer` decode, 25 rows in
  `tools/maps/<stem>.gatesounds.json`, nine clips with a precomputed seam fit for the halved drive, Air Pit's two pitch-baked clips (no
  copy of a key-source file), `GateSounds` through `BetterAudio` at the ArenaGates level, silent in a plain raid. Logged on GPU-2 the same
  day on all four maps (rows, seams, playing counts); not yet listened to.
- [puddle-footsteps-all-maps.md](puddle-footsteps-all-maps.md) — Bay5's puddle footsteps extended to Equator, Air Pit and Bowl
  (2026-10-25): `PuddleWaterMaterialNames` and `PuddleExtraSurfaces` in the descriptor (Bowl's soil floor), the census, the bounded cache
  rebuild (`PuddleCacheGate`). Cache counts host-checked on Air Pit (40/2) and Bowl (13/1); Equator's cache, rain-driven puddles and the
  F10 probe still open.
- [dynamicmaps-gate-refresh-20261024.md](dynamicmaps-gate-refresh-20261024.md) — all four overviews regenerated from current
  triangulation and original open gate poses; preserved standing structure/parked obstacles, exact SVG/offline checks and
  scoped data-only deployment. Native EFT retest remains separate.
- [map-notices.md](map-notices.md) — the in-game message that says why the Arena maps are missing or failed to load (design record
  2026-10-22, `main`; host-verified on 2026-10-22: V1, V2, V3 as a server-side variant and V5 passed, V4, V6, V7 and V8 not run): failure states and ref codes, the modal and toast delivery with its menu clock and attempt
  latch, the server's read-only status route `/arenamapport/status` (codes only), the stage 2 failure records, the English and German
  texts as implemented, the public key `General/ShowMapNotices` (not a switch for the Arena check) and host steps V1 to V8.
- [../PLAN-ENCRYPTION.md](../PLAN-ENCRYPTION.md) — the ordered plan for stage 2 of the Arena gate (user decision 2026-10-19):
  every shipped map bundle encrypted (AMPB container, 1 MiB chunks, AES-256-CTR, per-chunk SHA-256, header HMAC), the content key
  wrapped with a key derived by HKDF from the map's own Arena files (since 2026-10-20, section 6: a fixed sample of the scenes'
  `sharedassets<N>.assets.resS` / `.resource` streams instead of the level files); key files `keys/<map>.json` list paths, sizes and the
  sample only; a .NET tool `BundleCrypt` stages and verifies, the client decrypts through Windows CNG with a managed fallback
  and `AssetBundle.LoadFromStream`; work items CORE/TOOL/CLIENT/DOCS, host plan for GPU-2 and GPU-1, risks, open decisions.
  A plan, not a record; not copy protection.
- [bundle-encryption.md](bundle-encryption.md) — the record of stage 2 of the Arena gate (2026-10-19): what is built and what is
  verified of the encrypted bundles (AMPB container, the per-map content key wrapped under a key derived from the map's own Arena
  files, `keys/<map>.json`; "Key source v2" of 2026-10-20 moves the keys from the level files to sampled resource streams, verified on
  Arena 0.6.1 and 0.6.0 and on GPU-2, the `BundleCrypt` tool, the client's decrypting stream), the wording rule (not copy protection;
  art and audio stay plaintext) and the evidence blocks: builds and tests, staging and determinism, the plaintext baseline, the
  GPU-2 run with its timing budget, the negative tests, GPU-1. Integrated and verified on the build VM on 2026-10-19 ("Integration"
  quotes the builds, tests, staging, validators, dry-run deploy and size figures) and host-verified on 2026-10-20 (E3 to E7: GPU-2 raids on
  all four maps through the encrypted bundles with the timing budget, the negative tests N1 to N3, GPU-1 without Arena; plus the finding that
  Equator and Bay5 were single-block LZMA bundles, slow to load independently of stage 2, and the "LZ4 rebuild" of 2026-10-20 that replaced
  them with chunked LZ4HC bundles and found the mesh id collision across packages, fixed in `MeshImporter.cs`).
- [bowl-release.md](bowl-release.md) — Bowl as the fourth released map (started on `feature/bowl`, merged into `main` 2026-10-18; started 2026-10-18): plan roles,
  the native extraction from Arena 0.6.0 (reviewed Chainfence/MetalThin ballistics pair), then package, sidecars, bake,
  host raids. Plan: [../PLAN-BOWL.md](../PLAN-BOWL.md).
- [bowl-dynamicmaps.md](bowl-dynamicmaps.md) — Bowl's ground-floor DynamicMaps overview pack (2026-10-18, PLAN-BOWL
  item 17): isolated Unity triangulation of the U1 NavMesh, the exporter profile (seam snapping, hidden stadium shell),
  receipt, deploy mode and the integration rows; the log states what is staged and what is host-tested.
- [bowl-source-060.md](bowl-source-060.md) — Bowl's Arena 0.5.4 spike package against the 0.6.0 native package that
  fed package v1 (2026-10-18).
- [iceberg-release.md](iceberg-release.md) — Iceberg as the fifth map (branch `feature/iceberg`, started 2026-10-30): the four
  surveys (CheckPoint mode, 70 staged spawn markers, three capture points, two gate groups, no crowd, no official description),
  plan roles, the native extraction from Arena 0.6.1 (reviewed Gravel/Concrete pair and lamp-glass hit role), package v1 and
  its contract; then the six merged workstreams (ambient audio and package v2, spatial acoustics, spawns/modes/AI/exits, door
  poses/gate sounds/score monitors, identity and description, bake inputs and the offline oracle), their reviews and the
  lock-step promotion into `ArenaMapRegistry.All` (2026-10-30, with the second pass: per-map create-key, deploy guard, test
  gaps); the "Pending U1" list holds what waits for the Unity build, the first stage and the host raids. Plan: [../PLAN-ICEBERG.md](../PLAN-ICEBERG.md).
- [iceberg-source-061.md](iceberg-source-061.md) — Iceberg's Arena 0.5.4 spike package against the 0.6.1 native package v1
  (2026-10-30): the reworked CheckPoint layout, the +9 index shift, spawn-marker churn.
- [yard-release.md](yard-release.md) — Yard as the seventh map (Arena's `Arena_Yard`, "Block" in Arena's locale; branch `feature/yard`, started
  2026-11-20, plan [docs/PLAN-YARD.md](../PLAN-YARD.md)): the six surveys of the start (reference extraction, source and identity, gameplay and
  navigation, environment and audio, pipeline gap, grass) and the dated work after them (Phase A of 2026-11-20: package `yard-native-v2`, contract,
  key-source row, the user's confirmed defaults), then Phase B, the promotion into the registry (item 15), the first Unity build, key and deploy (items 16 and 17), the host rounds (items 18 to 21, 24, 25), the grass, the rain drops and release 0.7.0.
- [yard-source-062.md](yard-source-062.md) — Yard's source note for Arena 0.6.2.0.48473 (2026-11-20): the 0.5.4 to 0.6.2 delta (index shifts,
  rehashed ids, 11 material swaps, the Rigidbody origin), the native census of package v1/v2, the two reviewed ballistic rules, the border-cube
  sidecar (104 cubes of the excluded Scripts scene), the shader census (30 names) and the Phase A review statements.
- [autoservice-release.md](autoservice-release.md) — Autoservice as the sixth map (branch `feature/autoservice`, started 2026-11-08):
  the four surveys on Arena 0.6.2 (TeamFight alone with 20 markers in two pockets, one capture point, four gates, 372 new border
  cubes, 30 body-rig fans so crowdless, new season-loop audio class, no emission cap, no water), the plan decisions and the open
  questions; Phase A done offline on 2026-11-08 (plan roles, packages v1 and v2 with the ambient-audio export, the native contract with its
  audio block, the staged client profile, the key-source rows; gates green, nothing built or deployed); Phase B items 6-11 done offline on
  2026-11-11 (mode, AI, bots and exits sidecars; 23 door rows, four gate sounds, four monitor faces; NavMesh oracle and bake inputs; banner,
  loading rotation, official description row, locale name 'Arena: Chop Shop'; spatial acoustics with the SPT-SEB check; MultiFlare, zero
  level, shader stand-in decision); items 12-14 on 2026-11-11: promotion into `ArenaMapRegistry.All` (unreleased then; released with 0.6.0), U1, first stage with
  its key (verified on Arena 0.6.1, 0.6.2.48473 and 0.6.2.48598), deploy and the first GPU-2 raids (0 warnings); late that night, after the user's
  feedback, Arena's own 30-fan crowd and the marker moved to 870/428 (743/428 since 2026-11-12), host-checked; 2026-11-12 the hall's sun patch (roof hulls enrolled in
  DistantShadow, record in lighting-followup.md) and the decision to leave Iceberg's route twins (spatial-audio.md). Plan: [../PLAN-AUTOSERVICE.md](../PLAN-AUTOSERVICE.md).
- [autoservice-source-062.md](autoservice-source-062.md) — Autoservice's Arena 0.5.4 spike package against the 0.6.2 native package v1
  (2026-11-08): no index shift, +387 objects (372 border cubes, two props), every id rehashed, the native blocks, the reviewed
  Pebbles/Rubber pair and the 28-shader census.
- [spt-seb-compatibility.md](spt-seb-compatibility.md) — SPT-SEB (Sound Engine Backport, MIT, v1.0.3) read offline on 2026-11-08: its
  `.audiobakedata` reader/checker as a second opinion for the Arena bakes, two audio details (resampler click, 10 Hz high-pass bursts), and the
  four friction points of running SEB beside the port (shot reverb, ambient sends, rain levels, pool-source curves) that only the user's listening
  test can settle; nothing installed or run.
- [arena-install-check.md](arena-install-check.md) — the Arena installation requirement of release 0.2.3
  (user decision 2026-10-19, branch `release/0.2.3`): the maps are registered and served only with a verified
  Escape from Tarkov: Arena installation (launcher registry entry, executable, `ConsistencyInfo` manifest,
  plausibility floors, every listed file present with its size; 0.46 s warm), two path overrides, no disable
  switch, a good-faith gate and not copy protection; host plan and the host evidence (GPU-1 without Arena, GPU-2 with Arena 0.6.1).
- [weather-provider-rebind.md](weather-provider-rebind.md) — restore the separate
  native sky-provider reference when a cached owned Full/Simple weather rig is
  reused after a vanilla raid (2026-10-17); production-method regression and
  pre-light exception chronology, followed by client-only deployment and GPU2
  Equator/Labyrinth/Equator, Customs and Hideout acceptance.

- [airpit-team-boxes.md](airpit-team-boxes.md) — what AirPit still lacks for ArenaMode's original team boxes (offline
  analysis 2026-10-17): south bus pocket data-ready, north box without NavMesh (bake z limit 70) and without a gate
  (passport doors not a barrier), map-wide hold re-closes 37 parts; formation numbers and the decisions to take.
  Follow-up 2026-10-17: the original north box implemented (bake z 83, passport control a held gate, start-gate subset).
- [spawn-gates.md](spawn-gates.md) — spawn enclosures held closed until a mode plugin releases them (`SpawnGates`
  API Hold/Release/IsHeld, NavMesh carvers over the closed parts, Equator's leaves slide open), what Arena had, what
  ArenaMode's Team DM needs, GPU-2 evidence that carving works on the ported NavMesh (2026-10-17). The done signal for mode plugins
  (`GatesOpen`, `GatesOpened`) is host-recorded on all four maps since 2026-10-25.
- [door-animations-survey.md](door-animations-survey.md) — research record (2026-10-23): how Arena moves the gates and roller
  shutters of Equator, Bay5 and AirPit (its `DotAnimator` tween script with end value, duration and ease, decoded per door; no
  clips; nothing in EFT to borrow), the per-door table of portable approaches, the shutter answer and the recommended order.
- [door-poses.md](door-poses.md) — Arena's animated gate parts park at their clip's end pose instead of being hidden
  (2026-10-22, Bowl's BTR, ambulance, army gate leaves and respawn gate): the Mecanim clip decoder and CRC32 path rule
  of `extract_door_poses.py`, the `<stem>.doors.json` sidecar mirrored by the descriptor's `DoorPoses`, the runtime
  (park at raid start, re-close on hold, drive on release over the clip's length, park carvers), host recipe. Since 2026-10-23
  also Arena's `DotAnimator` motions of Equator's booth doors and Bay5's rollers and depot gates (sidecar schema 2: source,
  ease, Hermite curve, `at` for repeated paths), the eases and slerp in the client, `Spawns/SpawnGateDriveScale` (default 0.5,
  every map), the per-part bake rule (`BakeNavMesh.ResolveOpenedBarriers`) and the 2026-10-24 rebakes of both maps. On
  2026-10-24 AirPit joins (sidecar rows with `switch` for the passport lamps, repeated part names told apart by the closed
  position, and the bus doors borrowed from the static back row; data section "AirPit: passport leaves, lamp switches, bus
  doors") and Bay5's `Door_01 (3)` goes shut again. On 2026-10-25 Equator's exit lamps and AirPit's `BUS_LIGHT` lamps switch with the
  gates (switch rows, `ArenaLightingRepairs.SyncSwitchedOn`) and Bay5's `player-north-west` and `bot-east-lane` spawns move inboard;
  host-verified on GPU-2 the same day (lamps dark during a hold, 8 switches at the release, `float_1` 0.875).
- [equator-booth-spawns.md](equator-booth-spawns.md) — Equator's player spawns on Arena's own booth markers, the FCK shutter
  closed again (Equator lists no opened barrier), Bay5 opens the five gates Arena moves (three rollers and both depot gates) with
  every instance of a repeated path (2026-10-23; rebaked, deployed and host-verified on GPU-2 on 2026-10-24, where the first raid
  found and removed the old booth-avoidance rule of `SpawnPlacementRepairs`). `Door_01 (3)`, which this record had opened as a
  borrowed sixth gate, goes shut again on 2026-10-24 (user decision, see door-poses.md; host-verified the same day together with
  AirPit's passport leaves, lamp switches and front bus doors, fa76bc0). On 2026-10-25 the two bot rows on the mesh edge move inboard
  (host-verified the same day: `all spawn points already free`).
- [scope-mask.md](scope-mask.md) — blurred image inside magnifying optics on every ported map: the vanilla Scripts
  scenes' `TechnicalManagers/ScopeMaskRenderer` is missing, so the aiming depth-of-field blurred the sight picture;
  `ScopeMaskRepairs` provides it (GPU-2 AirPit vs Factory stills, 2026-10-16).
- [shot-acoustics.md](shot-acoustics.md) — per-room gunshot reverb from INVENTED room data through the Meta XR
  Audio shoebox room (class Hall/Shop/Metal/Outdoor), live `ShotAcousticsLab` tuning keys, the Gunshots probe buses
  and three GPU-2 measurement rounds (2026-10-15/16); on by default since 2026-10-16 (user decision after
  listening on all three maps). Bowl room classes (2026-10-18, offline; the log says what a host raid still has to show).
  **2026-11-14:** the Hall table weakened after the user's "ein wenig too much" under full-auto fire (AcousticTile ceiling, clutter 0.6,
  re-seed `HallDefaultsRevision`), measured on GPU-2 before and after (the probe logs amplitudes; some pulses read 3 dB high); the user
  listened and named the long ringing. **2026-11-14 (2):** revision 2, ConcreteBlock walls and clutter 0.2: the ringing was a low-end problem
  (10 s at 400 Hz), now about 2.5 s at 1500 Hz and 3 to 4 s at 400 Hz; the probe got a 1.5-3.0 s window and a tone frequency key; measured, not
  listened to.
- [selection-map.md](selection-map.md) — original Arena region-selection artwork, native SPT alignment,
  screenshot-derived current/future map positions and GPU-1 menu validation (2026-10-13);
  Arena-only menu scope and PMC/Scav restoration (2026-10-15).
- [../PLAN-BOWL.md](../PLAN-BOWL.md) — the ordered plan for Bowl as the fourth released map (2026-10-18): decisions
  (0.6.0 re-extract, TeamFight, server time, no grass, keep the border cubes, four parallax images, 0.3.0) and items with
  their AirPit precedents.
- [../PLAN-AIRPIT.md](../PLAN-AIRPIT.md) — the ordered plan for AirPit as the third released map (2026-10-11):
  generic plan-driven native-feature pipeline first, then a playable raid, then the native features in the
  Equator/Bay5 order, then release; open decisions in its section 4.
- [airpit-source-alternatives.md](airpit-source-alternatives.md) — read-only audits of Air Pit 2.0 (pink =
  one triplanar blockout shader; unfinished CheckPoint/OverRun dev map on Bay5's AI), the unreferenced
  `Arena_Airpit_new` scenes 207–212 (abandoned 2024 BlastGang art pass, bound nowhere, not coherent) and
  Bowl's single pink material (`p0/Reflective/Bumped Specular_TwoSided` on `Tarp_Tunnel`). User decision:
  AirPit 1.0 stays the third map, the release may span several ZIP parts (2026-10-12).
- [muzzle-flare-exclusion.md](muzzle-flare-exclusion.md) — exclude native muzzle
  emission from Equator's restored streaks; refresh README and add FORGE (2026-10-11).

- [client-folder-release.md](client-folder-release.md) — prefixed client folder,
  content-preserving migration and first GitHub release packaging (2026-10-11).

- [publication-cleanup.md](publication-cleanup.md) — preserve local exports, remove raw
  analysis dumps/private paths from Git history, and verify source-driven metadata (2026-10-11).

- [release-finalize.md](release-finalize.md) — retire four debug shortcuts and
  consolidate, clean up and push all completed branches (2026-10-11).

- [official-map-descriptions.md](official-map-descriptions.md) — original Arena
  descriptions for both released maps, with native German/English/Russian text (2026-10-11).

- [release-cleanup.md](release-cleanup.md) — omit unused audio/UI exports, nest Equator DB,
  align native/ArenaMode map labels and rebuild the test package (2026-10-11).

- [hotkeys-and-metadata.md](hotkeys-and-metadata.md) — four diagnostic listeners already
  developer-only; compiled Company/version metadata and server GUID aligned (2026-10-11).

- [release-logging.md](release-logging.md) — player-relevant Info, Debug/developer diagnostics,
  native decal CPU-copy warning fix, and remaining warning ownership (2026-10-11).

- [airpit-dynamicmaps.md](airpit-dynamicmaps.md) — AirPit ground overview, owned-package integration and GPU-1 acceptance;
  refreshed from v9/U8 for both original team boxes, including native menu renderer validation (2026-10-17).
- [dynamicmaps-owned.md](dynamicmaps-owned.md) — optional integration loads Equator/Bay5
  overview maps from ArenaMapPort's own directory; narrow legacy-package migration.

- [compact-player-config.md](compact-player-config.md) — one player switch for natural Equator
  midnight, compact normal CFG and recoverable developer tuning (2026-10-10).

- [first-release-prep.md](first-release-prep.md) — two-map release scope, accepted ambient mix
  and ten player options with restart-latched developer controls (2026-10-10).

- [equator-rain-output.md](equator-rain-output.md) — fix the hidden indoor-rain
  mixer mute after the user's failed listening test; final-output A/B evidence (2026-10-09).

- [equator-rain-accents.md](equator-rain-accents.md) — restore missing native rain
  playback on Equator/Bay5 and move/brighten Equator's night chemlights (2026-10-09).

- [equator-profiles.md](equator-profiles.md) — independent Equator Day/Night
  appearance recipes behind the existing time selection, preserving current
  night tuning and mapping SAIN to Factory/FactoryNight (2026-10-07); its
  InitWeather prefix broke every hideout visit until the 2026-10-14 fix
  ("Regression: hideout loading" at the end).

- [map-weather-restoration.md](map-weather-restoration.md) — Equator Day fixed
  Clear, Bay5 native server-time choices and dynamic weather (2026-10-03).
  Supersedes the fixed Bay5 policy in the earlier map-time-weather report.
- [arena-update-20261003.md](arena-update-20261003.md) — Arena 0.6 / Unity 6
  export audit, repaired art identities and scene plans, complete isolated
  Equator/Bay5 extraction and auxiliary exporter checks; accepted assets retained.

- [map-time-weather.md](map-time-weather.md) — Bay5 native 12:00/00:00 choices
  through client raid time and server gear, plus Equator midnight rain preview
  with native icon restoration (2026-10-03). Deployed locally/GPU-2; native 1080p
  menu acceptance passed, including Next/Back and ordinary PMC restoration.
  No raid; Bay5 night lighting and bot gear are not natively certified here.

- [equator-night-accents-wet-floor.md](equator-night-accents-wet-floor.md) — nine
  multicolor native chemlights and a night-only floor gloss control; verified
  SMap shader field semantics, native comparisons and saved-setting preservation
  (2026-10-01). Same-day follow-up moves the six column-front accents into
  native-night shadow gaps; all six placements verified on GPU-2.

- [equator-night-haze-postfx.md](equator-night-haze-postfx.md) — subtle map-wide
  native distance haze and temporary balanced camera PostFX for Equator midnight,
  preserving saved settings and tested across night/off/menu/day (2026-10-01).

- [bay5-dynamicmaps.md](bay5-dynamicmaps.md) — Bay5 ground-plan generation and
  original native acceptance; source integration and preservation of the retired
  isolated checkout appended on 2026-10-01.

- [equator-night-flicker.md](equator-night-flicker.md) — occasional flicker on
  three midnight neon fixtures, synchronized strips/lights/haze and independent
  live strength/frequency controls (2026-09-30).

- [equator-night-atmosphere.md](equator-night-atmosphere.md) — local colored haze
  and shallow smoke for Equator's optional midnight neon installation, independent
  live controls and native lifecycle checks (2026-09-30).

- [equator-night-lights.md](equator-night-lights.md) — optional Equator 00:00
  cyan/magenta light installation, separate live controls and scoped night rain (2026-09-30).

- [equator-night-neon.md](equator-night-neon.md) — reversible Equator 00:00/Rain
  neon experiment, vivid/balanced recipes and native screenshots; original values restored (2026-09-30).

- [equator-defaults-bay5-lights.md](equator-defaults-bay5-lights.md) — accepted
  Equator image defaults and guarded migration; original Bay5 streetlamp source audit (2026-09-29).

- [equator-floor-gloss.md](equator-floor-gloss.md) — coherent gloss controls for small
  Equator tile pieces, unique ground baselines and user-refined reflection/flare tuning (2026-09-29).

- [hdr-sliders-tuning.md](hdr-sliders-tuning.md) — six native tonemap sliders per map,
  normal bloom defaults/migration and repeatable Equator Day/Clear screenshots (2026-09-29).

- [hdr-controls.md](hdr-controls.md) — live Equator/Bay5 exposure and native tonemapping,
  advanced curve vectors, Equator flare length/threshold/tint, neutral defaults,
  GPU-2 comparisons and saved-tuning preservation (2026-09-29).

- [arena-audio.md](arena-audio.md) — optional Arena audio for ArenaMode: the English commentator bank
  classified by BSG's own 30 event tags (54 of 69 categories kept, Blast Gang and PurifiedTeamAppearance out),
  EFT's dormant arena_start/win/lose stingers, crowd, camera glitch, capture, round signal, result music;
  OGG + manifest.json contract staged into the plugin folder, never git; suggested ArenaMode cue mapping.
  Group `other` (2026-09-29) adds the unassigned clips: the 15 excluded commentator categories and every
  Arena-only clip EFT lacks (751 clips, 93.7 MiB); the RU/Geneburn/Tagilla voice banks stay on request.
- [arena-ui.md](arena-ui.md) — Arena UI sprites for ArenaMode as PNG + manifest + contact-sheet previews:
  killfeed weapon/kill-method/death icons with labels, K/D/A glyphs, mode logos, kit-class medallions,
  capture markers/progress art, scoreboard backgrounds with the team palette, the 36-frame MVP medal.
- [../ARENA-CONTENT-FOR-ARENAMODE.md](../ARENA-CONTENT-FOR-ARENAMODE.md) — 2026-09-29 survey of everything
  in EFT Arena beyond the maps that ArenaMode could use: tiers, evidence, owners, rejected dead ends.
- [config-cleanup.md](config-cleanup.md) — complete configuration audit,
  46 ineffective entries retired, user values preserved and both maps smoke-tested (2026-09-28).

- [lighting-followup.md](lighting-followup.md) — live MultiFlare strength,
  verified exposure, Techlight ceiling and adjacent Bay5 barricade shadows,
  optional SmajlecLights exclusion and BrighterInteriors assessment (2026-09-28); 2026-11-12: Chop Shop's sun patch beyond the cascades
  (DistantShadow lists LODGroup renderers only; `RoofShadowRepairs`), what the cascade distance really is, and the Iceberg census with
  `tools/validate/distant_shadow_census.py` (nothing visible at Ultra; at shadow quality Low the morning sun reaches the lobby, three cafe
  rows enrolled and host-verified with the live key).

- [native-multiflare.md](native-multiflare.md) — original Equator/Bay5 lamp sprites,
  source atlas, isolated native rendering and visible/occluded off/on comparisons (2026-09-28). Bowl section
  (2026-10-18): census, the inactive-light rule, and why Bowl draws no flares.

- [room-reverb.md](room-reverb.md) — original room-dependent ambient mixer tables,
  detailed room-type compatibility, separate gameplay hall path and listener-output tests (2026-09-28).

- [spatial-audio.md](spatial-audio.md) — **2026-11-29:** mirrored trigger volumes (Iceberg 10, Fort 2) are built without the negative scale that made Unity log a BoxCollider warning; same world boxes, host-run. Earlier: original Equator/Bay5 acoustic rooms, portals and propagation
  bakes, native attenuation and room tones; reverb/blending boundary (2026-09-28).

- [bay5-water.md](bay5-water.md) — source harbor water textures/settings on the native deferred renderer,
  night/day comparison, shader-mask-based puddle footsteps and historical investigation (2026-09-28). The footsteps run on all four
  maps since 2026-10-25, see puddle-footsteps-all-maps.md.

- [native-decals.md](native-decals.md) — **2026-11-29:** teardown Error at the end of some Block raids (a race with EFT's decal buffer rebuild, in 0.7.0 too) fixed, `StopRenderer` never throws; host-run without the race occurring. Earlier: original projection decals on Equator and Bay5,
  source material recovery, native renderer lifecycle and atlas-coordinate validation (2026-09-27).

- [equator-day-night.md](equator-day-night.md) — Equator-only 12:00/00:00 selection,
  night artificial-sun dimming, bot night classification and Clear/Rain host comparisons (2026-09-27).

- [equator-anamorphic-hdr.md](equator-anamorphic-hdr.md) — horizontal flare versus broad bloom,
  HDR/tonemapping order, camera repairs across raids, and Equator ambient contrast (2026-09-27).

- [equator-dynamicmaps.md](equator-dynamicmaps.md#north-marker-clarification--2026-09-26) — explicit
  N and two-tone compass on both existing overview maps; offline visual/deploy checks (2026-09-26).

- [two-maps-items-1-3.md](two-maps-items-1-3.md) — ambient gain/offset keys, barbed wire on Bay5, release
  names; host evidence 2026-09-25.

- [two-maps-item-4-navmesh-modifiers.md](two-maps-item-4-navmesh-modifiers.md) — NavMeshModifier/Volume extracted,
  imported and honoured by the bake (Bay5: 113 not-walkable overrides + 134 volumes on the bruno_helix wire family;
  Equator: 31 ignore-from-build markers, no overrides); host-verified 2026-09-25 (bake-only components stripped before the bundle build).
- [two-maps-item-5-physics-props.md](two-maps-item-5-physics-props.md) — Rigidbody + native
  `SmallPhysicsObject` on Equator's 391 / Bay5's 18 movable props, on by default. Extractor/importer/client
  built and offline-verified (real extractor runs against live Arena source: exact 413/391 and 22/18 counts,
  full `validate_extract.py` pass on both maps); rebuilt and host-verified 2026-09-25 — Arena's per-prop
  SoundType is extracted since the first raid's null-bank exception (`PhysicsPropSoundRepairs` guards the rest).
- [two-maps-item-6-raincover.md](two-maps-item-6-raincover.md) — rain-cover geometry: Arena's own
  EnvironmentManager/TriggerGroup/IndoorTrigger extracted from each map's Scripts scene and authored; Bay5's
  DryPlanes turned out to be Lighthouse leftovers and are dropped, so the depth-photo heuristic stays armed on
  both maps. Verified 2026-09-26 on SPT-GPU-2 (F8 readbacks + rain screenshots); Equator's atrium rains by
  design (`FullyIndoorCover` default false), puddle ripples follow the global rain value.
- [two-maps-item-7-light-culling.md](two-maps-item-7-light-culling.md) — CullingLightObject / VolumetricLight /
  LightFlicker extracted from Arena's raw bytes and attached by the importer (packages `*-native-v4`), client
  fallbacks for CullingManager and VolumetricLightRenderer, brightness-uplift coordination; verified 2026-09-26 on
  SPT-GPU-2 (472/186 components live, 79/107 dark-saved lights lit); distance fade, volumetric glow and flicker
  measured 2026-09-27 with the F7 `LightCullingProbe` in bot-free raids.

- [two-maps-item-10-banners.md](two-maps-item-10-banners.md) — location-select banners from Arena's own
  Matchmaker_Banner art (extracted into dist/ only, served via ImageRouter, runtime Banners entry only when the file
  exists); verified 2026-09-27 on SPT-GPU-2.
- [two-maps-item-8-ai-anchors.md](two-maps-item-8-ai-anchors.md) — Arena's own real `PatrolWay`/
  `AICorePointHolder` topology extracted from the excluded TeamFight_AI scene (14/2+21 core points/hubs+subs
  on Equator, 11/4+43 on Bay5) and authored by the client in place of the NavMesh-derived/single-point
  synthesis; also corrects `PLAN-TWO-MAPS.md`'s own wrong "`ConnectionsAtNet` is unrecoverable" claim.
  Verified 2026-09-27 on SPT-GPU-2 (all anchors reachable except Equator's isolated core points 13/14; bots walk
  the real hubs, no ActiveFail).
- [two-maps-item-10b-loadscreens.md](two-maps-item-10b-loadscreens.md) — deploy-screen art from Arena's own loading
  screen and main-menu backgrounds (five per map, extracted into dist/ only), drawn as the first child of EFT's
  deploy screen and hidden on its OnClose; verified 2026-09-27 on SPT-GPU-2.

- [../PLAN-TWO-MAPS.md](../PLAN-TWO-MAPS.md) — the ordered, spike-verified plan for the two-map first
  release (Equator + Bay5): nine work items, release checklist, what is deliberately out (2026-09-25).

- [native-content-inventory.md](native-content-inventory.md) — census of every Arena script/engine class
  on Equator and Bay5 (imported and excluded scenes), what is ported, and the ranked list of what can still be
  ported for ArenaMode play (2026-09-24).

- [native-dust.md](native-dust.md) — original Equator/Bay5 Alpha8 volume import, native dust
  animation, transparent render queue and lifecycle verification (2026-09-23).

- [bay5-barrier-followup.md](bay5-barrier-followup.md) — targeted authored shadow-proxy restoration
  and live-material DistantShadow cache invalidation (2026-09-23).

- [bay5-shadows-menu.md](bay5-shadows-menu.md) — shadow/veil diagnosis, packed-normal import
  repair, hands highlight, focused F12 configuration and Bay5 quick start (2026-09-22).

- [bay5-concrete-lighting.md](bay5-concrete-lighting.md) — exterior diffuse control, native A/B,
  preserved reflection inputs, map-transition cleanup and quiet-audio follow-up (2026-09-22).

- [equator-dynamicmaps.md](equator-dynamicmaps.md) — optional local Equator ground-plan pack:
  reproducible geometry/NavMesh export, scoped data-only deployment, native position/direction/exit
  acceptance, normal profile return and prototype limitations (2026-09-22).

### Pipeline (extract → import → bundle → validate)

- [SOURCE-PATH.md](SOURCE-PATH.md) — records the read-only local Arena source path
  (`D:/Battlestate Games/Escape from Tarkov Arena`) the extractor's `DEFAULT_SOURCE` and both package
  manifests point at. No open item.
- [impl-texture-dimensions.md](impl-texture-dimensions.md) — fixes Cubemap/Texture3D texture import
  (18 Cubemaps + 1 Texture3D decoded as plain 2D, causing >150 `_Cube`/`_ParticleTex` dimension-mismatch
  errors) across the extractor, Unity importer and `validate_bundle_roundtrip.py`. No open item — "Full
  pipeline re-run ... green end to end."
- [fix-enabled-state.md](fix-enabled-state.md) — extractor and importer now round-trip a component's
  `m_Enabled`/`.enabled` flag, so anything Arena itself ships disabled (the "white untextured blocks
  blocking walkways" playtest finding) comes back disabled in the bundle. No open item — "**Result:
  done.**"
- [identity-fix.md](identity-fix.md) — `tools/bundle/patch_monoscript_identity.py`, the mandatory
  post-build step (wired into `tools/build_all.ps1`) that rewrites a built bundle's MonoScript
  `m_AssemblyName` back to `'Assembly-CSharp'` so a real EFT client resolves the 5 SS D script
  components instead of treating them as "missing script". Open item: *"S2 (full 6-scene build) is
  untouched by this pass and will need `tools/build_all.ps1` run for real"* — since done, by every full
  build from `s2-build.md` onward. Since 2026-10-29 its re-save uses a corrected chunk compressor and the step after it repairs
  compressed-flag blocks with csize == usize (see `equator-noise-bundle-block.md`).
- [fix-preset-cab-and-bundle-lifetime.md](fix-preset-cab-and-bundle-lifetime.md) — every preset bundle
  carried the *same* internal Unity directory-table name, so loading a second map's preset in one client
  session refused to load; fixed (name now derived per map key) and extended
  `validate_distribution.py` to catch a recurrence. Also fixes a second bug: `BundleHost`'s Harmony hook
  double-counted its own `AssetBundleReference` refcount on first load. Open item: *"§10 What the user
  must redeploy"* — the 12 additional maps' schema-2 receipts still needed a background refresh at the
  time this was written (superseded by [remaining-maps.md](remaining-maps.md)'s later staged build).

### Raid start & scene repairs

- [impl-raidstart-repairs.md](impl-raidstart-repairs.md) — implements the raid-start crash-chain fixes
  from the two audits below: `SpatialAudioSystem.Initialize` NRE (the observed, aborting crash),
  missing `EnvironmentManager`/`ObservedCullingManager`, `EffectsController`/`FrostbiteEffect` NRE, and
  two `BotsController.Init` null-data guards. Open item at the time: *"No in-game raid test was run this
  pass"* — stale; raid-start has since been host-tested repeatedly from `bots-stage1.md` onward.
- [fix-raidstart.md](fix-raidstart.md) — adds the guard for a second, sibling unguarded NRE entry point
  (`SpatialAudioSystem.ProcessInteractiveObjectOcclusion`, reachable once the pipeline authors doors/
  breakable glass) and fixes 4 truncated SHA-256 hashes in `impl-texture-dimensions.md`'s table. Open
  item: same "no in-game raid test" note as above, also now stale.
- [fix-gamestart.md](fix-gamestart.md) — fixes the raid-start hang: `AuthorScriptsScene.cs` authored
  every `SpawnPointMarker.Infiltration = null`, and with no `SpawnPointParams` shipped, nothing ever set
  it, so the entry-point NRE hung the countdown. Open item, quoted: *"`LocalGame.WeatherCurve` guard —
  deferred ... revisit when a milestone adds bots or an airdrop system to `db/base.json`"* — bots have
  since been added (`bots-stage1.md`/`bots-stage3.md`); this guard has not been revisited since.
- [fix-lighting-movement.md](fix-lighting-movement.md) — spawn colliders flipped to triggers
  (`SpawnColliderRepairs`, fixes stuck-at-spawn + grenade-dropped-at-feet) and a tunable ambient/light
  brightness multiplier (`ArenaLightingRepairs`) for maps that don't run the donor weather rig. Open
  items, quoted from *"Deferred to a future bundle rebuild"*: baking real `LevelSettings` ambient values
  instead of the flat placeholder, `ReflectionProbe` wiring for the 18 imported Cubemaps, a
  `Global Fog/Transparent Reflective Specular` shader remap for 16 glass/window materials.
- [fix-combat.md](fix-combat.md) — guards `EyeBurn`/`GrenadeFlashScreenEffect`/`BloodOnScreen`/
  `FastBlur` against Cam2 (the fallback camera) missing the screen-effect components
  `EffectsController.Init()` assumes exist. Open items, quoted from *"Deferred — not fixed"*:
  `OnHealthDied` "also dereferences `_blur` unguarded" (now built per HANDOFF's Stage 1 as
  `EffectsControllerRepairs.DeathScreenEffectsGuard`, host test pending) and `LowPolyCollider`-layer
  geometry "excluded from `BallisticsCalculatorConstants.HitMask`" (now built per HANDOFF's Stage 1 as
  `BallisticTwinRepairs.cs`, host test pending).

### Lighting/weather/visuals

- [weather-rig-stage0.md](weather-rig-stage0.md) — the donor Weather-rig mechanism itself
  (`WeatherRig.cs`): harvests a vanilla built-in `"<Donor>_Scripts"` scene's Weather/`Weather_Simple`
  rig onto a `DontDestroyOnLoad` host and toggles it active per raid, originally defaulted on for Bay5
  only (`Donor="Reserve_Base_Scripts"`), off (`"Off"`) everywhere else. Its own "Known risks" section is
  marked *"Superseded by §7 'Review fix-ups' below"*; its Bay5-only default was later extended to
  Equator too (`donor-settings-camera-weather.md` §20).
- [donor-settings-camera-weather.md](donor-settings-camera-weather.md) — the current, most detailed
  lighting/weather doc (20 dated sections through 2026-09-19): donor-consistent `LevelSettings`/camera
  takeover, the "Lighting Lab" live diagnostic A/B tool, the real ambient fix, the rain-cover
  depth-photo mechanism (`RainCoverRepairs`), and finally *"§20) Equator gets the rig"* — Equator now
  also defaults to `Donor="Reserve_Base_Scripts"`, with its own tuned `IndoorReflectionStrength=0.3`
  (Bay5 stays `1.0`). Open item, quoted (§20.3): *"Open until the next host raid: whether
  `_SpecColor × _Specularness` at, say, 0.3 actually tames the parquet ... and what Equator's default
  should be."*
- [daytime-and-visuals.md](daytime-and-visuals.md) — deterministic noon time-of-day
  (`TimeOfDayRepairs`), Cam2 auto-exposure + `TOD_Camera`/`TOD_Scattering` fixes, disabling unsupported
  deferred-decal renderers, an ambient double-write fix and a sea placeholder material. Open item,
  quoted: *"rain/DryPlane coverage, full water fidelity ... proper `StaticDeferredDecal` authoring,
  AM/PM menu toggle, reflection-probe repositioning, the full camera-prefab harvest"* deferred.
- [shader-compat-and-inspector.md](shader-compat-and-inspector.md) — Bay5 ground
  `_BlendStrength`/smoothness value correction, a missing-shader fallback table (off by default), the
  **F10 scene inspector** (`SceneInspector.cs`), and an exposure default change. Open item, quoted from
  its *"Deferred pipeline fixes"* table: per-map `HeightFalloff`/`ZeroLevel` authoring from real
  ground/sea Y (Bay5's horizon-band root cause), Bay5's ground mesh vertex-color density gap, and
  promoting the client-side shader-fallback table into the pipeline.

### Bots

- [bots-stage1.md](bots-stage1.md) — closes six silent gaps (APBS per-map lookup, SPT brain tables,
  null `AICorePointHolder`/`AIPlaceInfoHolder` lists, a 0×0×0 voxel grid, empty `BotZone.PatrolWays`) so
  scavs spawn, activate and patrol Equator's ground floor. Open item, quoted: *"Open for later stages:
  authored patrol routes (Arena's own AI data, upper floors, more than one zone), exfils / raid end, PMC
  bots, covers"* — exfils and PMC bots are done (`exfils-stage2.md`, `bots-stage3.md`); authored patrol
  routes and covers are still open.
- [bots-stage3.md](bots-stage3.md) — PMC squads via `BossLocationSpawn` (Factory-shaped waves,
  `ApplyPmcBrainTables`), no client-side change needed (the stage-1 repairs are role-agnostic). Open
  items, quoted: *"PMC squads ignore `BotMax`"* (a longer raid should show how crowded it gets) and
  "Hostility towards the player follows the inherited Factory `AdditionalHostilitySettings` ...
  untested in combat here."

### Exfils/spawns

- [exfils-stage2.md](exfils-stage2.md) — runtime-authored exfiltration points with green smoke signals
  (`ExfilSignals`), spawn-booth sliding doors opened at raid start (`BoothDoorRepairs`) and the FCK
  hall's roller shutter opened by hierarchy path (`ArenaMapDescriptor.OpenedBarriers`). Open item,
  quoted: *"the NavMesh was baked with the leaves in place, so the booth interiors stay islands for bots
  ... excluding `Door_Sliding_Respawn*` and `SPAWN_BOUND*` from the bake is a Unity rebuild (~19 min)
  for a later pass"* — this is HANDOFF's Stage 1 NavMesh bake-exclusion item.

### Multi-map & remaining maps

- [multimap-generalize.md](multimap-generalize.md) — refactors Equator's hardcoded client/server/
  tooling behind `ArenaMapDescriptor`/`ArenaMapRegistry` so a second map can register without touching
  Equator's shipped bundles. Open items, quoted: *"`extract_equator.py` generalization deferred"* and
  *"`tools/validate/validate_infiltration_name.py` ... not built this pass"* (both later done — see
  `remaining-maps.md`'s generic extractor and its own cross-assembly checks).
- [bay5-port.md](bay5-port.md) — ports Bay5 (TeamFight) through the generalized pipeline: extraction,
  Unity build with a fresh NavMesh bake, MonoScript identity + preset patch, server registration, dist
  staging. Open item, quoted: *"No in-game playtest. This pass is offline/automated"* — since partly
  closed (Bay5 was host-raided for visuals only, per HANDOFF; full gameplay walk-through still open).
- [remaining-maps.md](remaining-maps.md) — extracts, builds, validates and stages the other 12 maps
  (airpit, airpit2, autoservice, bowl, prison, railwaystation, yard, iceberg, factory, custom,
  shoreline, woods) into `dist/`, plus the generic extractor's format-compatibility adapters (BC6H,
  compressed meshes, terrain) and the explicitly out-of-scope items (vegetation/grass, Arena match
  rules, loot, bot spawn/cover systems). Carries its own update note: *"the schema-2 receipt layer ...
  has been removed; `validate_port.py` now checks build outputs directly."* Open item, quoted: *"Live
  deployment and GPU raid validation have not been performed"* / *"The 12 new-map raid checks have not
  been run"* — per HANDOFF, 9 of the 13 non-Equator maps were never loaded in a raid; terrain maps
  (Custom, Shoreline, Woods) still need their first runtime validation.

### Distribution

- [dist-manifest.md](dist-manifest.md) — assembles `dist/` from the full build, fixes a client csproj
  glob bug that could non-deterministically stage stale S1 bundles into a release build, and writes
  `tools/deploy-to-spt.ps1` (run dry-run only). Establishes the loading contract `BundleHost.cs`/
  `NavMeshInstaller.cs`/`ShaderRebind.cs` read `dist/` against. Open item: its own file count (7 files
  for Equator alone) is now stale — see `fix-preset-cab-and-bundle-lifetime.md` and
  `remaining-maps.md` for the current 14-map/42-bundle shape — but the mechanism and the deploy script
  it wrote are still what's in use.

## Historical — superseded iteration logs

These record a past round-trip in an iterative build/fix/validate cycle; read the doc named as
successor instead unless you're specifically investigating that cycle's history.

- [wp1.md](wp1.md) — original extractor (§B.WP1) log, S1 slice only; superseded by the generalized
  extractor documented in `impl-texture-dimensions.md`, `fix-enabled-state.md` and `remaining-maps.md`.
- [wp2.md](wp2.md) — original Unity importer/NavMesh/bundle-build log, blocked on a Unity Editor
  SIGSEGV; superseded by `s1-fix-r1.md` (root-caused and fixed the blocker) and every full pipeline run
  since.
- [wp3.md](wp3.md) — original preset-bundle patcher log; superseded by
  `fix-preset-cab-and-bundle-lifetime.md` (fixed an internal-name collision this version still had) and
  `remaining-maps.md`'s 14-preset build.
- [wp4.md](wp4.md) — original client plugin log, compiles but untested in-game; superseded by every
  later host-tested client pass starting with `impl-raidstart-repairs.md`.
- [wp5.md](wp5.md) — original server mod log; superseded by `multimap-generalize.md`'s map-parameterized
  server and every map's own registration since.
- [wp6-r1.md](wp6-r1.md) — original validator log, `validate_bundle_roundtrip.py` correctly failing
  because WP2 had produced nothing yet; superseded by `s1-validate-r1.md` through `s2-validate-r2.md`'s
  real runs.
- [fix-cs.md](fix-cs.md) — fixes a locale-key registration bug (wrong field, `Id` vs `_Id`) and a
  preset-patcher output-path drift found in review; both fixes are now baseline behavior, folded into
  every later pass.
- [s1-finish.md](s1-finish.md) — fixes the Cecil/SIGSEGV crash but hits a second, then-undiagnosed
  Unity Editor blocker; superseded by `s1-fix-r1.md`, which root-caused and fixed that second blocker.
- [s1-fix-r1.md](s1-fix-r1.md) — fixes the "second blocker" (an `AddComponent<LevelSettings>` Editor
  limitation), first clean end-to-end S1 run; superseded by `s1-fix-r2.md`, which found the NavMesh
  "sources=0" root cause this pass left open.
- [s1-fix-r2.md](s1-fix-r2.md) — fixes the NavMesh 0-sources bake root cause; superseded by
  `s2-build.md`'s full 6-scene build using the same fix.
- [s1-validate-r1.md](s1-validate-r1.md) — first S1 validator run; fixes 2 validator bugs, finds one
  genuine gap (Scripts-scene MonoBehaviour identity); superseded by `s1-validate-r2.md`/`r3.md` and,
  for the identity gap specifically, by `identity-fix.md`.
- [s1-validate-r2.md](s1-validate-r2.md) — re-run after `s1-fix-r1.md`, all three validators clean;
  superseded by `s1-validate-r3.md`'s fresh, from-scratch re-validation.
- [s1-validate-r3.md](s1-validate-r3.md) — fresh full re-validation of S1, confirms clean; superseded by
  `s2-build.md`'s move to the full 6-scene build.
- [s2-build.md](s2-build.md) — first full 6-scene (S2) build; 3 validator FAILs investigated but not yet
  fixed; superseded by `s2-fix-r1.md`.
- [s2-fix-r1.md](s2-fix-r1.md) — fixes the S2 FAILs (extractor spawn-anchor data loss, validator
  SkinnedMeshRenderer-blind counts); superseded by `s2-validate-r2.md`, which confirms the fixes hold.
- [s2-validate-r1.md](s2-validate-r1.md) — strict S2 validation, independently re-confirms and
  root-causes the same 3 FAILs `s2-build.md` found; superseded by `s2-validate-r2.md`.
- [s2-validate-r2.md](s2-validate-r2.md) — strict re-validation post `s2-fix-r1.md`, all checks pass;
  the last S2-specific validation doc, operationally superseded by `identity-fix.md` (adds the mandatory
  identity patch S2 didn't yet have) and every full-map build since (`bay5-port.md`,
  `remaining-maps.md`).
- [audit-load-chain.md](audit-load-chain.md) — decompile-traced raid-load NRE crash chain
  (`SpatialAudioSystem` → `EnvironmentManager` → `EffectsController`/`FrostbiteEffect`); superseded by
  `impl-raidstart-repairs.md`, which implements every fix this audit lists.
- [audit-reference-repairs.md](audit-reference-repairs.md) — maps which ManimalIcebreaker/
  InterchangeRework/Labs reference-mod repairs apply to this port; superseded by
  `impl-raidstart-repairs.md` (implements the applicable findings) and `fix-raidstart.md` (implements a
  further finding this audit flagged).

## Where is X documented?

| Question | Doc(s) |
|---|---|
| How do bots spawn (scavs and PMCs)? | `bots-stage1.md` (scavs); `bots-stage3.md` (PMC squads via `BossLocationSpawn`) |
| Why did bots not walk (stand frozen)? | `bots-stage1.md` — 0×0×0 voxel grid, empty `PatrolWays`, null `AICorePointHolder`/`AIPlaceInfoHolder` lists |
| How are exfils authored? | `exfils-stage2.md` — runtime `ExfiltrationPoint`/`ExitTriggerSettings` authoring + smoke signals |
| How is the NavMesh baked, and what are its known gaps? | `AGENTS.md` "Traps" (bake volume y −8..12); `s1-fix-r2.md` (0-sources bake root cause); `bay5-port.md` §10a (open-water walkable defect); `exfils-stage2.md` (booth doors/FCK shutter still baked-in islands, HANDOFF's Stage 1 bake-exclusion item) |
| How is a map's `base.json` generated? | `tools/server/make_base_json.py`, used from `bots-stage3.md` (`apply_boss_waves`), `remaining-maps.md` and `bay5-port.md`; `wp5.md` for the original server load side |
| How do I add a map? | `remaining-maps.md` "Reproduce an additional map" (steps 1–5), built on the abstraction in `multimap-generalize.md`; `bay5-port.md` is a worked example |
| What is "the identity patch"? | `identity-fix.md` — `tools/bundle/patch_monoscript_identity.py`, the mandatory MonoScript-assembly-name post-build step |
| How do the lighting/weather repairs work? | `donor-settings-camera-weather.md` (current, most detailed); `weather-rig-stage0.md` (base harvest/activation mechanism); `fix-lighting-movement.md` (non-rig fallback multiplier); `daytime-and-visuals.md` (time-of-day/camera/sea) |
| How do I host-test? | `AGENTS.md` "Host testing (GPU host, via MCP)"; worked examples in `bots-stage1.md`, `exfils-stage2.md`, `bots-stage3.md` |
| What is deferred in combat? | `fix-combat.md` "Deferred"; cross-check `HANDOFF.md`'s Stage 1 table — `BallisticTwinRepairs.cs` and `EffectsControllerRepairs.DeathScreenEffectsGuard` are now built, host test pending |
| What does the F10 inspector do? | `shader-compat-and-inspector.md` §4 "F10 scene inspector" (`SceneInspector.cs`) — dumps the object under the crosshair (hierarchy path, shader, material properties, mesh) to the log |
| How does Bay5 differ (from Equator)? | `bay5-port.md` (the port itself, TeamFight preset); `donor-settings-camera-weather.md` §12–§20 (Bay5 ran the donor rig by default before Equator did; its puddles are authored art, not rain-cover-driven; `IndoorReflectionStrength` defaults `1.0` vs Equator's `0.3`); `shader-compat-and-inspector.md` (Bay5-specific ground shader value fixes) |
| What is the shader sidecar? | `wp2.md` (origin: `StandinShaderGenerator` + `material-shaders.json`); `dist-manifest.md` (how it's staged into `dist/` and loaded) |
| How are bundles served to the client? | `dist-manifest.md` (`BundleHost.cs`'s expected paths); `fix-preset-cab-and-bundle-lifetime.md` (the refcount/internal-name fixes to that same class) |
| Which decisions are fixed (not up for debate)? | `AGENTS.md` "Decisions that shape every task"; `HANDOFF.md` "Decisions (user, 2026-09-20)"; both point to `docs/SPEC.md`'s "Decisions 2026-09-20" section as the source |
| Do the gates make sound? | `gate-sounds.md` (rows, clips, the seam fit, `GateSounds`, host checks; silent in a plain raid by design) |
| Does the crowd react to kills, deaths and round start or end, and how does a mode plugin or the developer demo trigger it? | `spectator-audio.md` "2026-11-02 - Action-bound reactions, phase A (offline)" (contract `SpectatorCrowd.ReactionKinds`/`ClaimReactions`/`React`/`ReleaseReactions`, clips, planner, keys, demo, host checklist; implemented offline, host-run on GPU-2 on 2026-11-02, heard by the user with the roar layer on 2026-11-07 ("klingt gut"); the roar layer that replaced the murmur swell is the section "2026-11-07 - Reaction roar layer", host-run on GPU-2 on 2026-11-07, approved by the user's ear on 2026-11-07); `../PLAN-CROWD-REACTIONS.md` (design, decisions D1-D14, the ArenaMode binder of section 6) |
| How do the TV screens show a mode's score, and how does ArenaMode drive them? | `score-monitors.md` (contract `ArenaMapPort.Client.ScoreMonitors`, the binder and Team Deathmatch mapping, host checks A and B) |
| Why do puddles splash on a map, and which materials count? | `puddle-footsteps-all-maps.md` (Equator, Air Pit, Bowl, Bay5); `bay5-water.md` (the original Bay5 mechanism) |
| Do the exit signs light, and when? | `door-poses.md` "2026-10-25 - Exit lamps" and its host verification of the same date |
| Why is there a short noise on Equator, and how is it recorded? | `equator-noise-bundle-block.md` (the cause: a compressed-flag UnityFS block played raw; the repair, the validator and the host recipe); `spectator-audio.md` ("NoiseProbe diagnostic (2026-10-29)" for the probe that recorded it, "Investigation 2026-10-29 (lead): ranked hypotheses" for the hypotheses it superseded) |
| How do I know a built bundle has no block that Unity plays raw? | `equator-noise-bundle-block.md` sections 3, 4 and 7: `tools/validate/validate_bundle_blocks.py` (also run by `validate_distribution.py`), the repair `tools/bundle/fix_stored_blocks.py`; never ship a bundle without the validator |
| Can 0.4.0 be published, and which package is host-verified? | `HANDOFF.md` (top two blocks); `release-preparation-20261029.md` ("Release audit, fixes and the corrected candidate" and "The 52c8a28 state: host run and the candidate"); `release-sweep-20261029.md` ("Correction after the release audit") |
| How was 1.0.0 (Fort, Skybridge, the area lights) prepared and published (2026-12-03), and what was not verified? | `release-preparation-20261130.md` (state table, the three builds, "What is not verified", "Open"); `HANDOFF.md` (top block); `AGENTS.md` "Release configuration" (first paragraph) |
| How was 0.7.0 (Block, native grass, rain drops) prepared and published (2026-11-22)? | `release-preparation-20261121.md` (readiness table, open items, section "After the publication commit"); `HANDOFF.md` (top block); `AGENTS.md` "Release configuration" (first paragraph) |
| How was 0.6.0 prepared and published (2026-11-14)? | `release-preparation-20261113.md` (readiness table, open items); `HANDOFF.md` (top block); `AGENTS.md` "Release configuration" (first paragraph) |

## Added 2026-09-20 — distribution repair and ArenaMode acceptance

- [distribution-sidecars.md](distribution-sidecars.md) — descriptor discovery accepts bot/exit
  sidecars without weakening malformed-descriptor or exact-distribution checks; six regressions.
- [equator-arenamode-integration.md](equator-arenamode-integration.md) — ten bot/four player markers (16 bot rows since
  2026-11-12, see [spawn-rows-and-pocket-exits.md](spawn-rows-and-pocket-exits.md)),
  distant spawn coverage, independent review, deployment identities, native Deathmatch/Gun Game
  admission, replenishment, combat respawns and persisted-profile return on the GPU host.

## Added 2026-09-21 — Bay5 gameplay and Equator specular cap

- [bay5-arenamode-integration.md](bay5-arenamode-integration.md) — four player and ten bot markers (16 bot rows and both exits
  moved into the team pockets on 2026-11-12, see [spawn-rows-and-pocket-exits.md](spawn-rows-and-pocket-exits.md)),
  distant coverage, native mode admission/respawns/profile protection, two ordinary exits, numeric
  collision-layer parity in the NavMesh bake, and the final build/deployment acceptance checkpoints.
- [equator-specular-cap.md](equator-specular-cap.md) — map-wide reversible `p0/Reflective` ceiling,
  same-view native comparisons, indoor composition, and repeat-raid donor camera/cover initialization.

## Added 2026-09-21 — Bay5 original harbor background

- [bay5-background.md](bay5-background.md) — original background extraction and native crane/container
  views, bounded weather/navigation scans, legacy full-map preset regeneration, one corrected bot
  marker, connected runtime patrol graph, both ordinary exits and final Deathmatch/profile acceptance.

## Added 2026-09-21 — Bay5 covered-floor material response

- [bay5-indoor-materials.md](bay5-indoor-materials.md) — mixed Hangar mesh diagnosis, covered-floor
  subdivision, independent reflection/smoothness controls, bounded client deployment, 348 tests,
  native interior/exterior comparisons, glass-cover rescans and Bay5–Equator–Bay5 cleanup acceptance.
  Authored puddles and approximate roof-edge transitions remain explicit visual limits.

## Added 2026-09-22 — Bay5 original material response and harbor ambience

- [bay5-native-features.md](bay5-native-features.md) — original ballistic material components,
  native harbor players and shoreline audio, source and bundle validation, cubemap color-space
  correction, and explicit deferral of the originally inactive breakable-glass objects.

## Added 2026-09-22 — Equator original material response and indoor ambience

- [equator-native-features.md](equator-native-features.md) — opt-in source material/audio port,
  original active/inactive source graph, native indoor route, source/package/bundle checks,
  legacy spawn-flow preservation and two cubemap sampling corrections. This is an offline
  checkpoint: deployment and native acceptance wait for the user's shared-host release.

## Added 2026-09-22 — Equator native acceptance after host release

- [equator-native-features.md](equator-native-features.md) — appended deployment and fresh-process
  proof, actual original material hits, Equator–Bay5–Equator audio playback and teardown,
  unchanged settings/navigation, matched atrium view and final 440/440 return. Technical
  playback passed; muted-host audible balance remains a user check. Supersedes the earlier hold.

## Added 2026-09-22 — Bay5 DynamicMaps preparation

- [bay5-dynamicmaps.md](bay5-dynamicmaps.md) — local ground plan with varying floor heights,
  native ground projection, independent geometry review, Equator byte-identity regression
  and exact two-file deployment support. Staged only; host deployment and native tests
  await explicit user release.

## Added 2026-09-22 — Bay5 DynamicMaps native acceptance

- [bay5-dynamicmaps.md](bay5-dynamicmaps.md) — appended two-file deployment, fresh-process
  rendering and coordinate checks, all cardinal directions, raised warehouse ground,
  both live exits and normal north extraction with 440/440 HP. Supersedes the staging hold.
