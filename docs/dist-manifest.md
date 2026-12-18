# Current distribution contract: the nine maps that ship, Equator, Bay5, AirPit, Bowl, Iceberg, Chop Shop, Block, Fort and Skybridge (1.0.0, prepared 2026-11-30 and again 2026-12-03, published 2026-12-03; encrypted bundles; the 0.7.0 seven-map, 0.6.0 six-map, 0.5.0 five-map and 0.4.0 four-map contracts are kept as history; the 1.0.0 contract is the section "Release 1.0.0 contract"; the 1.0.1 contract, prepared 2026-12-17 and published 2026-12-18, is the very last section: the same 486 files; the two DLLs and four key files differ)

2026-11-28 (Prison and Railway Station joined the release lists, PENDING: NOT staged as bundles, NOT keyed, NOT released; umbrella S3 of [PLAN-1.0.0.md](PLAN-1.0.0.md), records
[progress/prison-release.md](progress/prison-release.md) and [progress/railwaystation-release.md](progress/railwaystation-release.md)): `ArenaMapRegistry.All`, `RELEASE_MAP_KEYS`, the csproj rows and the packer now expect an
**eighth and a ninth** map, `arena_prison` (Arena's `Arena_Prison`, the port's name "Arena: Fort", the packer's prose name "Fort") and `arena_railwaystation` (Arena's `Arena_Train` family, "Arena: Skybridge", prose name "Skybridge").
The published 0.7.0 contract below stays the published one; the release texts of 1.0.0 were written by the release preparation (umbrella S10, 2026-11-30) and the contract of that release is the last section of this file, "Release 1.0.0 contract" (since 2026-12-17 the 1.0.1 contract, which changes the two DLLs and four key files, follows it as the very last section). Both maps are **crowdless** (`CROWDLESS_MAP_KEYS` now lists Iceberg,
Prison and Railway Station: no `spectators/<key>/` package, no crowd, the shared texture set stays at 135) and had **no DynamicMaps overview** on 2026-11-28 (superseded on 2026-11-29: see "Prison and Railway Station overviews" below; the file lists of this paragraph do not count them). Both have a flare package and Arena grass (`NATIVE_GRASS_MAP_KEYS` = Bowl, Iceberg, Yard, Prison, Railway Station; placement counts Prison 27,081 clumps =
1,841,508 B, Railway Station 2,365 = 160,820 B, pinned in `validate_distribution.GRASS_PLACEMENT_RECORDS` and checked with `extract_grass.py verify --map all`: `GRASS_PACK_VERIFY_OK 5 maps`); Prison also has a native sea
(`NATIVE_WATER_MAP_KEYS` = Bay5, Iceberg, Prison). Once their bundles are staged with their content keys (the first staging, a two-pass: one map's key per build), the files of the two parts are:
- Prison (29 files): `bundles/arena_prison_{scenes,navmesh,preset,grass}.bundle` (4, AMPB), `keys/arena_prison.json` (1), `material-shaders.arena_prison.json` (1), `acoustics/arena_prison/` (4: `spatial-audio.json`,
  `source.audiobakedata` and TWO room-tone WAVs), `gate-sounds/arena_prison/` (3: the manifest and two WAVs), `flares/arena_prison/` (3: `flares.json` and two textures), `water/arena_prison/` (5: `water.json` and four mip
  chains), `ai/prison.ai.json` (1), `loadscreens/arena_prison_1..5.jpg` (5), `db/arena_prison/base.json` (1) and `banners/arena_prison.jpg` (1).
- Railway Station (22 files): the same without water, with ONE room tone and one gate-sound WAV: 4 bundles, key, shader sidecar, `acoustics/arena_railwaystation/` (3), `gate-sounds/arena_railwaystation/` (2), `flares/` (3),
  `ai/railwaystation.ai.json`, 5 loading screens, `db/` and the banner.
The core part does not change.

Prison and Railway Station overviews (2026-11-29, umbrella S7 of [PLAN-1.0.0.md](PLAN-1.0.0.md); generation record: `tools/dynamicmaps/README.md`, sections "Fort / Prison" and "Skybridge / Railway Station"): each map now has the two overview
files `dynamicmaps/ArenaMapPort_Prison/ArenaMapPort_Prison.jsonc` (1,686 B) and `Layers/Ground.svg` (195,123 B), and `dynamicmaps/ArenaMapPort_RailwayStation/ArenaMapPort_RailwayStation.jsonc` (1,714 B) and
`Layers/Ground.svg` (155,796 B), hash-identical to the accepted pairs under ignored `work/dynamicmaps/release/`. `DynamicMapAssets.Maps` lists nine names (Prison and RailwayStation after Yard), the client csproj has the two
overview rows, `validate_distribution.OVERVIEW_MAP_NAMES` is all nine maps and `deploy-to-spt.ps1 -DynamicMapsMap` accepts `Prison` and `RailwayStation`. The overview files of the nine maps are eighteen. The counts of the
two parts become **Prison 31 files** (29 + 2) and **Railway Station 24 files** (22 + 2); the other parts do not change; the dist reads **479 files** (475 + 4) and `make_release_zips.py --plan` prints `total: 479 dist files`
(parts: core 242, equator 24, bay5 30, airpit 22, bowl 27, iceberg 28, autoservice 27, yard 24, prison 31, railwaystation 24; the four files total 354,319 B). The packer's per-map
`dynamicmaps` rule is generic over `MapRelease.display`, so no rule changed.

Area-light data files (2026-11-29, [progress/native-arealights.md](progress/native-arealights.md)): seven maps carry one plain JSON file each, `arealights/<map_key>/arealights.json` under the client plugin folder (`arena_equator` 1,932 B, `arena_airpit`, `arena_bowl`, `arena_iceberg`, `arena_autoservice`, `arena_yard`, `arena_railwaystation`; schema 1, Arena's area-light rows as the port builds them; written by `tools/extract/extract_arealights.py` into ignored `work/extract/arealights/` and copied by every Release client build, DllOnly included). Bay5 and Prison have none. The files are plaintext like the flare data and are REQUIRED for these seven maps by `validate_distribution.py` (schema, pinned census, at most 512 KiB, byte equality with `work/extract/arealights`, no other file under `arealights/`) and by the packer (`required_files`; leaf rule `arealights/<key>/arealights.json` into the map's own part). The dist reads **486 files** (479 + 7) and `make_release_zips.py --plan` prints `total: 486 dist files` (parts: core 242, equator 25, bay5 30, airpit 23, bowl 28, iceberg 29, autoservice 28, yard 25, prison 31, railwaystation 25).

State on the day of the promotion (a DllOnly client build and a server build, `extract_banners.py` and `extract_loadscreens.py` with their default output, nothing staged by the BundleCrypt tool): dist holds **463 files** (424
of 0.7.0 plus 39): Prison 23 and Railway Station 16 of the files above, namely everything that needs no bundle, key or Unity output (Prison: acoustics 4, gate sounds 3, flares 3, water 5, ai 1, loading screens 5, db 1, banner 1;
Railway Station: acoustics 3, gate sounds 2, flares 3, ai 1, loading screens 5, db 1, banner 1). The 12 still missing (computed, not staged) are the eight bundles (four per map), the two key files and the two shader sidecars
(`material-shaders.<key>.json` is copied only by a client build without DllOnly); with them dist reads 475 files. `validate_distribution.py` passes every check of the staged files and then ends in
`DISTRIBUTION_FAILED: Bundle set mismatch: missing=[...]` (the eight bundles), and `make_release_zips.py --plan` stops with "incomplete dist: part 'prison' lacks" the six files of its part (four bundles, key, shader
sidecar). `tools/deploy-to-spt.ps1` refuses the whole-dist deploy while the server mod holds `db/arena_prison` and `db/arena_railwaystation` and the client plugin lacks the maps' bundles, grass bundles and key files (Iceberg rule 6);
nothing deploys before the first staging. The staged server mod's `locales/map-descriptions.json` holds eight entries per locale (the two new maps have an official text): pack and server DLL change together, an older
server DLL discards the whole pack.

First staging (the lead's, not run): `client` Release build WITHOUT DllOnly, twice: pass 1 with `-p:ArenaMapPortCreateReleaseKeys=true -p:ArenaMapPortCreateKeyMap=arena_prison` creates Prison's key and is expected to stop at Railway Station's
stage command ("there is no content key for 'arena_railwaystation'"); back `work/release-keys` up at once; pass 2 with `arena_railwaystation` creates the second key and completes. The plaintext bundles are read from
`work/build/prison`, `work/build/railwaystation`, `work/build/preset` and `work/build/grass`.

2026-11-21 (the grass bundle, user decision "das gras als zusaetzliches bundle ausliefern, standardmaessig an. auf alle maps anwenden"; state when this paragraph was written: no pack built, nothing staged, nothing released; SUPERSEDED the same day, the three packs are built and staged and dist holds 422 files, see "Release 0.7.0 contract" at the end; record
[progress/native-grass.md](progress/native-grass.md)): each map with Arena grass (`validate_map_descriptors.NATIVE_GRASS_MAP_KEYS` = `arena_bowl`, `arena_iceberg`, `arena_yard`, in registry order; the
sidecar flag `has_native_grass` and the C# `ArenaMapDescriptor.HasNativeGrass` are held equal to the list by `native_grass_errors`; Equator, Bay5, Air Pit and Chop Shop have no Arena grass)
ships ONE more bundle file, `bundles/<map_key>_grass.bundle`, beside its three others. It is an **AMPB container** (AES-256-CTR, 1 MiB chunks) encrypted with the map's OWN content key
by the same staging step (`ArenaMapPort.BundleCrypt stage` takes any number of `--bundle` arguments and accepts the name `<map_key>_grass.bundle`), so it needs no key file of its own and opens only
with the player's Arena files like the others. Its PLAINTEXT is **not a Unity AssetBundle**: it is the project's own grass pack (format AMGP version 1, `tools/extract/grass_pack.py`), built without Unity
from the installed Arena by `python tools/extract/extract_grass.py pack --map all` into the ignored `work/build/grass/<map_key>_grass.bundle`. The plaintext pack never ships: only its AMPB form goes into
`dist/`, and `validate_distribution.py` refuses a file that starts with `AMGP` anywhere below `dist/` (like a plaintext `UnityFS` file). Pack layout (little-endian; the contract between the writer and the
client's reader): `"AMGP"`, uint32 version 1, uint32 header size 272, uint32 entry count 4, the map key as 32 ASCII bytes zero-padded, then four 56-byte entries in the fixed order of kinds 1 placement records
(Arena's `.pcl` file byte for byte, record size 68), 2 albedo array (DXT5), 3 normal array (DXT1), 4 normal texture (DXT1), each with kind, format, width, height, slices, mips, filter, wrap, aniso, a reserved
zero word and its absolute offset and size; the payloads follow the header contiguously (a texture payload is slice-major with the whole mip chain per slice, mips below one 4 x 4 block padded to one block).
Each pack carries its map's placement and its own copy of the shared art (about 11.2 MB; the three maps use one prefab and one set of textures). Placement counts (size 68 x count): Bowl 113,643 clumps
(7,727,724 B), Iceberg 15,410 (1,047,880 B), Yard 10,132 (688,976 B), pinned as `validate_distribution.GRASS_PLACEMENT_RECORDS`.

Checks. `validate_distribution.py` requires `bundles/<map_key>_grass.bundle` for exactly the three maps (the bundle-set check reports a missing or an unexpected one), requires the AMPB magic (a plain pack
or a plaintext UnityFS bundle is refused by name), the authenticating header of the map's key and the right `map_key`, every chunk intact (`inspect --verify-chunks`), a plaintext whose first 272 bytes
(`read-range`) parse as the pack header (`parse_grass_pack_header`: magic, version, header size, entry count, the map key, kinds in order, formats 0/5/1/1, record size 68 and the pinned count, texture sizes
equal to the mip-chain arithmetic, slice counts consistent, payloads contiguous and ending exactly at the plaintext length) and the same art ranges in all three packs. A grass bundle gets NO UnityFS
prefix check, NO block-table check (`validate_block_tables` only visits `scenes|navmesh|preset`; `validate_bundle_blocks.py --bundles-dir` skips `*_grass.bundle`) and NO CAB-name read
(`validate_bundle_names.py` skips it); the map's three bundles keep all of those. The success line reads `DISTRIBUTION_OK 7 maps 21 bundles 3 grass bundles 7 sidecars encrypted` (the 21 are the map bundles,
the 3 the grass bundles; the bundle-set check counts 24 files). `validate_port.py --map <stem> --distribution` compares the staged grass bundle with `work/build/grass/<map_key>_grass.bundle` through the tool's
`verify` (ENC must be exactly the encryption of PLAIN) for a grass map and refuses a staged grass bundle of any other map. `tools/deploy-to-spt.ps1` also requires the grass bundle of a map whose sidecar says
`has_native_grass` before a whole-dist deploy (the half-staged-map guard); `-DllOnly` and the other modes are unchanged. The packer (`make_release_zips.py`) has the rule label "grass bundle" for the three maps
only (a grass bundle of any other map is an unclassified file), requires the file in the map's part, refuses a non-AMPB one and checks it in finished ZIPs (`check_partition`, `check_single`).

Counts once the packs are staged (computed then; SUPERSEDED, they were staged and `--plan` reads exactly these figures, see "Release 0.7.0 contract"): the Bowl part 26 -> **27**, the Iceberg part 27 -> **28**, the Yard part 21 -> **22**, every other part unchanged (core 242, Equator 24, Bay5 30, Air Pit 22,
Chop Shop 27), dist 419 -> **422** files. The Yard section below counted 21 files for its part before the grass bundle; the grass bundle is the 22nd. (Historical, before the staging build ran:) until the staging build runs after the pack tool,
`validate_distribution.py` fails with "Bundle set mismatch: missing=['arena_bowl_grass.bundle', ...]" and `make_release_zips.py --plan` stops with "incomplete dist: part 'bowl' lacks" the grass bundle.

2026-11-21 (Yard joined the release lists; state on the promotion day: NOT built, NOT staged as bundles, NOT keyed, NOT released; SUPERSEDED the same day, Yard is built, keyed and staged, see "Release 0.7.0 contract" at the end; PLAN-YARD item 15, record
[progress/yard-release.md](progress/yard-release.md)): `ArenaMapRegistry.All`, `RELEASE_MAP_KEYS`, the csproj rows and the packer now expect a **seventh** map,
`arena_yard` (Arena's `Arena_Yard`, called "Block" in Arena's locale and in the port's name "Arena: Block"; the packer's prose name is "Block"). The published
0.6.0 contract below stays the published one. Once its bundles exist (U1, item 16) and are staged with its content key (item 17), the files of the Yard part are:
`bundles/arena_yard_{scenes,navmesh,preset}.bundle` (3, AMPB, encrypted), `keys/arena_yard.json` (1; the first staging creates the content key with
`-p:ArenaMapPortCreateReleaseKeys=true -p:ArenaMapPortCreateKeyMap=arena_yard` and the key store is backed up off the VM at once), `acoustics/arena_yard/`
(`spatial-audio.json`, `source.audiobakedata` and **two** room-tone WAVs, `sharedassets111.assets_40.wav` for the 14 indoor rooms and `sharedassets163.assets_17.wav`
for the 5 outdoor ones: 4, one more than a one-tone map; the csproj and the packer glob `*.wav`, `validate_acoustics` follows the graph's clip list), `gate-sounds/arena_yard/`
(`gate-sounds.json` and two WAVs: 3), `spectators/arena_yard/spectator.json.gz` (1; 27 fans, the crowd maps are now six; the shared texture set stays at 135), `ai/yard.ai.json` (1),
`loadscreens/arena_yard_1..5.jpg` (5), `material-shaders.arena_yard.json` (1), `db/arena_yard/base.json` (1) and `banners/arena_yard.jpg` (1): 21 files. Yard has no flare
package (0 of 14 flare lights are active; it is not in `FLARE_MAP_KEYS`), no native water (`NATIVE_WATER_MAP_KEYS`), no DynamicMaps overview (`OVERVIEW_MAP_NAMES`) and no
crowdless entry (it has a crowd: `CROWDLESS_MAP_KEYS` stays Iceberg only). The core part does not change (the score-monitor sprites, the crowd audio and the shared textures are shared).
`validate_distribution.py` also checks the staged acoustics files against the stage-2 key-source files (the same byte-copy check as for the spectator audio; the first map with a
second room tone made the check worth adding; measured on 2026-11-20: no room-tone WAV of any map is a copy of one).

(Historical, superseded by the 422-file contract at the end.) State on the day of the promotion (a DllOnly client build and a server build from this tree, nothing built by Unity): dist holds **408 files**, the 10 Yard files that need no
bundle (`acoustics/arena_yard/` 4, `ai/yard.ai.json`, `gate-sounds/arena_yard/` 3, `spectators/arena_yard/spectator.json.gz`, `db/arena_yard/base.json`); the 11 missing ones are the
three bundles, the key file, the shader sidecar, the banner and the five loading screens (the last two come from `extract_banners.py` and `extract_loadscreens.py`, whose output for
Yard waits under `work/extract/yard-identity`, and from item 16/17). With them dist reads **419 files** (estimate: 408 plus 11, not run). `make_release_zips.py --plan` stops with "incomplete dist: part 'yard' lacks" the
seven named files (it requires the first loading screen only), and `validate_distribution.py` ends in `DISTRIBUTION_FAILED: Banner file set mismatch: missing=['arena_yard.jpg']` until the art
is in and then fails on the missing bundles until U1 and the first stage exist. `tools/deploy-to-spt.ps1` refuses the whole-dist deploy while the server mod holds `db/arena_yard` and
the client plugin lacks the map's bundles and key file (Iceberg rule 6); nothing deploys before item 17.

2026-11-13: the six-map 0.6.0 contract is the section "Release 0.6.0 contract" (the 0.7.0 seven-map contract at the very end supersedes it for the next release). The two paragraphs below (2026-11-11) describe the state of the promotion day, when Chop Shop was pending; that state is superseded (its bundles, key and shader sidecar exist and are staged, `--plan` reads 396 files).

2026-11-11 (Autoservice joined the release lists, PENDING: NOT built, NOT staged as bundles, NOT released; PLAN-AUTOSERVICE item 12, record
[progress/autoservice-release.md](progress/autoservice-release.md)): `ArenaMapRegistry.All`, `RELEASE_MAP_KEYS`, the csproj rows and the packer now expect a
**sixth** map, `arena_autoservice` (Arena's `Arena_AutoService`, "Chop Shop"). The published 0.5.0 contract (359 files) below stays the published one. Once its
bundles exist (U1, item 13) and are staged (item 14), dist holds **396 files** (359 plus 24 plus the crowd's 13, see the paragraph below) and the multi-part plan reads
core 242, equator 24, bay5 30, airpit 22, bowl 26, iceberg 27, **autoservice 25**: `bundles/arena_autoservice_{scenes,navmesh,preset}.bundle` (3, AMPB, encrypted), `keys/arena_autoservice.json` (1; the
first staging creates the content key with `-p:ArenaMapPortCreateReleaseKeys=true -p:ArenaMapPortCreateKeyMap=arena_autoservice`), `acoustics/arena_autoservice/`
(`spatial-audio.json`, `source.audiobakedata`, `sharedassets112.assets_29.wav`: 3), `gate-sounds/arena_autoservice/` (`gate-sounds.json` and four WAVs: 5),
`flares/arena_autoservice/` (`flares.json` and two raw textures: 3, eight active gas-lamp flares), `ai/autoservice.ai.json` (1), `loadscreens/arena_autoservice_1..5.jpg`
(5), `material-shaders.arena_autoservice.json` (1), `db/arena_autoservice/base.json` (1) and `banners/arena_autoservice.jpg` (1). It has no water and no DynamicMaps overview (Phase C "not yet" lists: it is in none of
`OVERVIEW_MAP_NAMES` and `WATER_MAP_KEYS`, and in `FLARE_MAP_KEYS`; the overview was added on 2026-11-14, see "Chop Shop overview addition" and "Release 0.7.0 contract": `OVERVIEW_MAP_NAMES` lists AutoService now). **Its crowd (phase C, 2026-11-11, commit of branch `phase-c/crowd`; the earlier "crowdless" reading of
this paragraph is superseded):** Autoservice is the fifth crowd map (`extract_spectator.MAP_SCENES`, its 30 fans from `Arena_AutoService_TeamFight_DesignStuff`), so its part gains
`spectators/arena_autoservice/spectator.json.gz` (24 plus 1 = 25 files) and the shared set grows from 123 to 135 PNGs (two cubemaps with ids of their own, 12 duplicate-content files, 249,714 B), which
moves 12 files into the core part (230 plus 12 = 242). `CROWDLESS_MAP_KEYS` is Iceberg only. The four older graphs keep their content: only their `texture_manifest_sha256`
changes, because `spectator-textures.json` lists 12 more files, so graphs and manifest ship together.

State on the day of the promotion (a DllOnly client build and a server build from this tree, nothing built by Unity): dist holds **378 files**, the 19 inputs of the
list above that need no bundle; the five missing ones are the three bundles, the key file and the shader sidecar, which only U1 and the first stage produce.
`make_release_zips.py --plan` therefore stops with "incomplete dist: part 'autoservice' lacks" those five, and `validate_distribution.py` ends in `DISTRIBUTION_OK 6
maps 18 bundles 6 sidecars encrypted` only after U1 and the first stage. `tools/deploy-to-spt.ps1` refuses the whole-dist deploy while the server mod holds
`db/arena_autoservice` and the client plugin lacks the map's bundles and key file (Iceberg rule 6); nothing deploys before item 14.

The published contract is the nine-map one of release 1.0.0 (published 2026-12-03, the last section until 2026-12-17, "Release 1.0.0 contract"; the 1.0.1 contract after it changes the two DLLs and four key files); the seven-map one of release 0.7.0 (published 2026-11-22, see "Release 0.7.0 contract"), the six-map one of release 0.6.0 (published 2026-11-14, see "Release 0.6.0 contract") and the five-map one of release 0.5.0 (2026-11-07, section "Release 0.5.0 contract") are history. Every table and count between here and that section describes an earlier stage; the 256-file layout of 0.4.0 (published 2026-10-30) is history.

2026-10-31 (Iceberg overview): the current unpublished five-map staging adds
`dynamicmaps/ArenaMapPort_Iceberg/ArenaMapPort_Iceberg.jsonc` and `Layers/Ground.svg`
inside the client plugin. The accepted source is `work/dynamicmaps/release/ArenaMapPort_Iceberg`;
Release and DLL-only builds stage both files, and distribution validation requires their exact bytes.
This adds two files to the previous water staging (283 total, Iceberg part 27).
The overview is loaded from ArenaMapPort's own folder; DynamicMaps' installation is untouched.
The older absence statements below describe the earlier preparation stages.


2026-10-30 (Iceberg joined the release lists, PENDING: NOT built, NOT staged, NOT released; PLAN-ICEBERG item 12, record
[progress/iceberg-release.md](progress/iceberg-release.md)): `ArenaMapRegistry.All`, `RELEASE_MAP_KEYS`, the csproj rows and the packer now expect a
fifth map. Once its bundles exist (the first Unity build, U1) and are staged, dist holds **281 files** (the 256 above plus 25; 276 with the 20 files below, the
five water files were added on 2026-10-31, see the next paragraph) and the multi-part plan
reads core 154, equator 24, bay5 30, airpit 22, bowl 26, **iceberg 25**: `bundles/arena_iceberg_{scenes,navmesh,preset}.bundle` (3, AMPB, encrypted),
`keys/arena_iceberg.json` (1, the first staging creates the content key with `-p:ArenaMapPortCreateReleaseKeys=true -p:ArenaMapPortCreateKeyMap=arena_iceberg`), `acoustics/arena_iceberg/`
(`spatial-audio.json`, `source.audiobakedata` with the 533-byte portal repair, `sharedassets259.assets_6.wav`: 3), `gate-sounds/arena_iceberg/`
(`gate-sounds.json` and three WAVs: 4), `ai/iceberg.ai.json` (1), `loadscreens/arena_iceberg_1..5.jpg` (5), `material-shaders.arena_iceberg.json` (1),
`db/arena_iceberg/base.json` (1) and `banners/arena_iceberg.jpg` (1). It has no spectator package (the first crowdless map:
`validate_map_descriptors.CROWDLESS_MAP_KEYS`, the packer and `validate_distribution.py` drop the requirement for it and refuse a stray one), no flares
and no DynamicMaps overview (Phase C). The core part does not change. `validate_distribution.py` therefore ends in `DISTRIBUTION_OK 5 maps 15
bundles 5 sidecars encrypted` only after U1; until then it fails at the first missing Iceberg input. The 256-file contract below stays the published one.

2026-10-31 (Iceberg's native sea water, PENDING with the rest of the map; docs/progress/iceberg-release.md "native sea water", mechanism in
[progress/bay5-water.md](progress/bay5-water.md)): the iceberg part gains `water/arena_iceberg/water.json` (5,661 B) and the four raw texture mip chains
`water/arena_iceberg/textures/{foam,normals,normalsDetails,rippleTexture}.bin` (174,776 + 349,552 + 349,552 + 1,398,100 = 2,271,980 B; the very textures and
settings of Bay5's harbor, Arena's shared sea prefab), 5 files and 2,277,641 B raw, so the plan reads **dist 281 files, core 154, equator 24, bay5 30, airpit 22,
bowl 26, iceberg 25**. The package comes from the ignored `work/extract/iceberg-water` (`python tools/extract/extract_water.py --map arena_iceberg`); the client
build stages it in Release and DllOnly builds and stops with `Missing native water input` when it is absent. `validate_distribution.WATER_MAP_KEYS` is now
`(arena_bay5, arena_iceberg)` (the one list `validate_map_descriptors.NATIVE_WATER_MAP_KEYS`, held equal to every sidecar's `has_native_water` and every
descriptor's `HasNativeWater`), and `validate_water` also demands that a package's `target` scene and path are the extractor's reviewed row of its own map. The
packer now REQUIRES the five water files of a map in that list (a map without a native sea has no water rule, so a stray water folder of Equator, AirPit or
Bowl is an unclassified file). Water is plaintext, like the other art: the three stream textures are fragments of `sharedassets51.assets.resS`, a key-source
file of Equator, but no sampled block touches them (the export checks this and refuses a texture that would).

2026-10-30 (release 0.4.0 PUBLISHED, user decision "sound habe ich mir ingame angehoert, passt perfekt, kann so veroeffentlicht werden" and one whole
ZIP on Pixeldrain): the single cut below went to Pixeldrain (https://pixeldrain.com/l/qaeLacq4; ZIP https://pixeldrain.com/u/52B6fo1G, checksum https://pixeldrain.com/u/ZLDtvkSE), both DLLs scanned on VirusTotal (0/75 and 0/75
malicious), tag `v0.4.0` on the publication commit and the GitHub release "ArenaMapPort 0.4.0" (https://github.com/maschine34675/ArenaMapPort/releases/tag/v0.4.0) with the `.sha256` asset. 0.3.0 and
0.2.3 stay downloadable until the user deletes them; the Forge entry (FORGE.md) is the user's.

2026-10-30 (the 0.4.0 single cut, `make_release_zips.py --single --extract-check`, commit `01924a1`): dist holds 256 files; the single ZIP
`maschine-ArenaMapPort-0.4.0.zip` is 3,836,857,033 B (3.57 GiB), SHA-256 `d40fb89a21124c773d6caa3d2cd8c7405c9c8595e3c0faa3d90224dedc9435e1`, extract-check OK against dist. Client DLL
sha256 `8fd3b19a60e29378013af31db25cb0b8c00bb22cd2be23b20a96a7e6f214bdec`, server DLL `acb62d70c4c9894e48ee051b5adc52b8441f4bcc5cc6e58590b9945eb3ea0144`
(built from `01924a1`), VirusTotal 2026-10-30: 0 malicious, 0 suspicious for both. The five-part cuts of 2026-10-29/30 are superseded (not the release form).

2026-10-24 (release 0.3.0 PUBLISHED, user decision "ja, gerne veröffentlichen. 0.2.3 wird später gelöscht"): the cut below went to Pixeldrain
(https://pixeldrain.com/l/UtjWQemL; ZIP https://pixeldrain.com/u/J1ajrRA8, checksum https://pixeldrain.com/u/RTaSMHNm), both DLLs had been scanned on VirusTotal (0 malicious of 70 and 71
verdicts, 75 engines listed), tag `v0.3.0` and the GitHub release "ArenaMapPort 0.3.0" with the `.sha256` asset were created. 0.2.3 stays downloadable until
the user deletes it; the Forge entry (FORGE.md) is the user's.

2026-10-24 (the 0.3.0 cut, `make_release_zips.py --single --force --extract-check`, commit `67b75b1`): dist holds 90 files,
3,661,721,167 B (3,492.1 MiB); the single ZIP `maschine-ArenaMapPort-0.3.0.zip` is 3,647,749,962 B (3.40 GiB), SHA-256
`9ed79ac488a9cd1659199fb87244e9df203ba3b6c284c87614a007012c9b559b`, 94 entries (the 90 dist files stored or deflated, plus README.txt, the two
THIRD-PARTY-NOTICES.txt copies (client and server folder) and the manifest `parts/full.json`; the `.sha256` file sits beside the ZIP); `extract-check OK: 90 files identical to dist`. Client DLL 1,083,904 B
sha256 `8434651566a968a0d41bbb3a6b6bd239fb03557cfacbc36ac164b1295cd943a3`, server DLL 146,432 B sha256 `f28b03ae39aac81910a1b5d25ba90a46c04283ad8d62b53325c05f54a0d415c5` (the build of the a673568 tree at 14:10, five minutes before that
commit, so the DLLs' informational version reads `0.3.0+e652fc9`; the done signal for mode plugins is in them, host-verified on GPU-2 the same
afternoon). The Equator, Bay5 and AirPit scenes and NavMesh bundles are the 2026-10-24
rebakes (door poses; Bay5 roller (3) shut again); Bowl's bundles are unchanged since 2026-10-20. The four DynamicMaps overviews are
the 2026-10-24 refresh (e652fc9). The twelve bundles verify against `work/build`; the four key files are unchanged since 2026-10-20
(Bowl's restored 2026-10-22). The 2026-10-18 candidate cut is deleted (superseded by this one).

2026-10-20 (key source v2, [PLAN-ENCRYPTION.md](PLAN-ENCRYPTION.md) section 6, record
[progress/bundle-encryption.md](progress/bundle-encryption.md) "Key source v2"): the four `keys/<key>.json` are schema 2 now (one wrap each,
`built_for` `0.6.1.0.48206`, `sample` `{block_size 65536, blocks 16}`, the paths and sizes of the map's `sharedassets<N>.assets.resS` /
`.resource` streams: 3, 8, 7 and 8 files; 719, 1,185, 1,094 and 1,182 B). The twelve bundles are byte-identical to the 2026-10-20 LZ4
staging (same content keys). `DISTRIBUTION_OK 4 maps 12 bundles 4 sidecars encrypted`; `check_key_file_schema` requires schema 2, the
`sample` object and the resource-stream names in ascending order. dist: 90 files.

2026-10-19 (stage 2 of the Arena gate, integration build on `cc3a5b0` plus the uncommitted stage 2 tree; design
[PLAN-ENCRYPTION.md](PLAN-ENCRYPTION.md), record [progress/bundle-encryption.md](progress/bundle-encryption.md), "Integration"):
every bundle in dist is now an `AMPB` container and every map carries a key file. Per map the plugin folder holds
`bundles/<key>_{scenes,navmesh,preset}.bundle` (AMPB: magic, version, map key, 96 B of header and MAC for these map keys plus 32 B per 1 MiB chunk, AES-256-CTR) and
`keys/<key>.json` (schema 1, `built_for` `0.6.1.0.48206`, the paths and sizes of the Arena level files the map is keyed from, a salt,
the wrapped content key and its check value; never a hash of an Arena file). dist holds **90 files, 3,256,734,280 B (3,105.9 MiB)**:
the 86 files of the plaintext dist (3,256,631,057 B) with the twelve bundles replaced (3,216,202,258 B plaintext, 3,216,301,874 B
encrypted, +99,616 B; Bowl's scenes bundle 1,006,073,696 B becomes 1,006,104,512 B in 960 chunks) and four new files, 3,607 B together.
The shipped file set per map is core 5, equator 21, bay5 26, airpit 18, bowl 20 (the key file is the new one in each map part). The
staging build writes them with the `BundleCrypt` tool (`ArenaMapPortStageWpOutputs`, one `stage` per map); the output is
deterministic: a second full build left all 16 bundle and key files byte-identical and untouched. `python
tools/validate/validate_distribution.py` ends with **`DISTRIBUTION_OK 4 maps 12 bundles 4 sidecars encrypted`**, which now also
means: every bundle starts with `AMPB`, its header MAC and every chunk hash verify (`inspect --verify-chunks`), the header names the
map of the file name, the decrypted prefix is `UnityFS`, `keys/` holds exactly one `<key>.json` per released map and each unlocks the
key store's content key against this machine's Arena (`verify-keys`), and no file anywhere under `dist/` starts with `UnityFS`. A
dist with a plaintext bundle or a missing key file is refused by the validator and by `make_release_zips.py` (which also names the Arena build of
the keys in the generated README). The estimated single ZIP is 3,242,902,036 B (3.02 GiB; the bundles are STORED, ciphertext does not
compress), 164.9 MB or 5.4 percent above the 2026-10-18 plaintext cut. A deploy dry run to `D:\SPT41` planned 90 files, 4 new (the key files),
14 to overwrite (the twelve bundles and both DLLs) and 72 identical. The 2026-10-18 cut below is superseded; no ZIP of this dist is
cut yet.

2026-10-18 (release 0.3.0 candidate cut, feature/bowl `26b9216`, NOT uploaded): `make_release_zips.py --single --extract-check`
wrote `work/releases/0.3.0/maschine-ArenaMapPort-0.3.0.zip`, 3,078,043,845 B (2.87 GiB), SHA-256
`8f9b65913501adda2206bbd60919e990e3ca312faa7db0f0a8d812a2edddeb8b`, plus its `.sha256`; extract-check: 86 files identical to
dist. Against the final 0.2.2 ZIP's manifest (`326d71b`) the dist differs in exactly three files: both DLLs (0.3.0) and
`locales/map-descriptions.json` (Bowl's text added); the other 64 files of Equator, Bay5 and Air Pit are byte-identical.
The DLLs in dist are the host-verified build of `185f8f8` (`ProductVersion 0.3.0+185f8f8...`); the two commits after it are
docs only. The paragraph below describes the same dist before the cut.

2026-10-18 (0.3.0 integration, feature/bowl, not released): dist holds **86 files, 3,256,514,833 B (3,105.7 MiB)** for the
four maps and `python tools/validate/validate_distribution.py` ends with `DISTRIBUTION_OK 4 maps 12 bundles 4 sidecars`.
This paragraph supersedes the "Pending" sentence and the "Bowl has no flares ... or DynamicMaps overview" sentence of the
paragraph below. Bowl's bundles are staged from the accepted U1 build (`arena_bowl_scenes.bundle` 1,006,073,696 B,
`arena_bowl_navmesh.bundle` 185,840 B, `arena_bowl_preset.bundle` 6,947 B, `material-shaders.arena_bowl.json` 62,154 B,
`ai/bowl.ai.json` 17,413 B). New in dist since that paragraph, five files and 1,676,831 B:

- `flares/arena_bowl/flares.json` 149,472 B (SHA-256 `6090e9e4...b3fc2a2`) and `flares/arena_bowl/textures/`
  `resources.assets_2969.bin` 262,144 B + `sharedassets4.assets_11.bin` 1,048,576 B (together 1,460,192 B). The package comes from
  `tools/extract/extract_multiflare.py --map arena_bowl` (28 source lights, 4 active, 130 elements, 20 active); the two textures
  are the same bytes as Equator's, the noise texture just has the Arena 0.6.0 id. Bowl will draw no flare with the current rule: the
  4 active lights are 771 to 869 m from the play space and the renderer culls beyond 500 m
  ([native-multiflare.md](progress/native-multiflare.md)). It is staged anyway because `NativeMultiFlare.Install` binds the Bowl
  key and `StartFlares` reads the file; without it every Bowl raid would log "disabled after error".
- `dynamicmaps/ArenaMapPort_Bowl/ArenaMapPort_Bowl.jsonc` 1,671 B and `Layers/Ground.svg` 214,968 B (216,639 B together,
  hash-identical to `work/dynamicmaps/release/ArenaMapPort_Bowl`; [bowl-dynamicmaps.md](progress/bowl-dynamicmaps.md)).
  `DynamicMapAssets.Maps` now lists Bowl, the client csproj has the two overview rows, `OVERVIEW_MAP_NAMES` is all four maps.
  Not yet opened in game.

The validator's optional-payload lists are now `FLARE_MAP_KEYS = (arena_equator, arena_bay5, arena_bowl)` and
`OVERVIEW_MAP_NAMES = (Equator, Bay5, AirPit, Bowl)`; AirPit still has no flare package and only Bay5 has a water package.
The shipped file set per map (`make_release_zips.py`, real-dist smoke test): core 5, equator 20, bay5 25, airpit 17, bowl 19 files;
`make_release_zips.py --plan` reads the `<Version>` of both csproj files, now 0.3.0. Both DLLs are 0.3.0: client 819,200 B (SHA-256
`8AFF8B2D...3855F3`), server 74,240 B (`7662D8BB...DAE473`). Size: the estimated single ZIP is 3,148,925,260 B (2.93 GiB), against
2.00 GiB for 0.2.2 (Bowl's scenes bundle alone is 1.0 GB); the multi-part layout would be five parts, the largest 964,531,607 B
(Bowl), all far below the 2 GiB cap. A dry-run deploy to `D:\SPT41` (no `-Confirm`) planned 86 files, 5 new (exactly the files
above), 2 to overwrite (the two DLLs) and 79 identical. The package is not cut: the first host raid of Bowl with these DLLs,
the MAP check in DynamicMaps and the release texts of README, FORGE and `docs/releases/v0.3.0.md` (they still say that Bowl has
no overview) come first.

2026-10-18 (feature/bowl, PLAN-BOWL item 8, not released): Bowl is the fourth map of `ArenaMapRegistry.All`, so every list that
names the release counts four maps: 12 bundles (three per map), 4 shader sidecars (`material-shaders.arena_<key>.json`), 4
server databases (`db/<key>/base.json`), 4 AI sidecars (`ai/<stem>.ai.json`), 4 acoustic packages, 4 banners and both DLLs,
i.e. `DISTRIBUTION_OK 4 maps 12 bundles 4 sidecars` once it can pass. Bowl's own files: `db/arena_bowl/base.json`,
`ai/bowl.ai.json`, `acoustics/arena_bowl/` (`spatial-audio.json` 156,032 B, `source.audiobakedata` 7,039 B and the one room-tone
WAV `sharedassets111.assets_40.wav` 2,800,324 B; 14 rooms, 25 portals, 24 areas, 55 room pairs, 196 routes), `banners/arena_bowl.jpg`
(`Matchmaker_Banner_TheBowl`, 769 x 460, 219,073 B), FOUR loading images `loadscreens/arena_bowl_1..4.jpg` (the
`Arena_MainMenu_Paralax_Bowl-1..4` backgrounds, 2048 x 1024; Arena ships no loading screen for Bowl, so there is no fifth
file and the count is table-driven by `extract_loadscreens.LOADSCREENS`) and its entry in `locales/map-descriptions.json`
(`62eba95b7ba21c1d534d305a Description`, en/ge/ru). Bowl has no flares, water package or DynamicMaps overview (PLAN-BOWL item 17,
polish). **Pending:** the three Bowl bundles (`arena_bowl_scenes.bundle`, `arena_bowl_navmesh.bundle`, `arena_bowl_preset.bundle`)
and `material-shaders.arena_bowl.json` come from the U1 Unity build (`work/build/bowl`), which was still running when this
promotion was made; until a non-DllOnly client build stages them, `validate_distribution.py` and the real-dist smoke test of
`test_release_zips.py` fail or skip on the missing Bowl files, and 0.2.2 stays the released three-map package. The park script no
longer archives Bowl's outputs and `tools/build_remaining.ps1` refuses the map (it would overwrite `work/build/bowl` with the
0.5.4 spike package).

2026-10-19 (release 0.2.3, branch `release/0.2.3`, not cut yet): the distribution is unchanged: 67 files, 2137.4 MB,
`DISTRIBUTION_OK 3 maps 9 bundles 3 sidecars`. A full Release client build restaged every bundle and sidecar byte-identical
(SHA-256 before and after); only the two DLLs differ from the dist as it stood before this build: client `cabc918b...8e055d`
(844,800 B) and server `b0e2831f...edf0e2` (101,376 B), both FileVersion 0.2.3.0. They carry the Arena
installation check ([arena-install-check.md](progress/arena-install-check.md)): no new file kind and no BSG-derived data in
the check; it reads the user's own Arena installation at runtime. The deploy dry run against `D:\SPT41` (0.3.0 four-map build)
planned 0 new, 3 overwrites (two DLLs and `locales/map-descriptions.json`, whose host copy also holds Bowl's descriptions)
and 64 identical files; Bowl's files on the host are not in this dist and stay untouched. `ProductVersion` still names
`a3188cd` (uncommitted tree); the release cut rebuilds from its commit.

2026-10-17 (release 0.2.2, final cut): `maschine-ArenaMapPort-0.2.2.zip` is cut again from this dist (AirPit's U8 bundles
with the crates, the redrawn AirPit DynamicMaps overview, the 0.2.2 DLLs): 2,149,195,967 B, SHA-256
`d4790b66...5e7944`, built from `326d71b`, 67 files identical to dist after extraction; uploaded to Pixeldrain
(https://pixeldrain.com/l/rKL2Pt2f), both DLLs 0/75 on VirusTotal, tag `v0.2.2` and GitHub release. The first
cut (`1f7ce05`, U7 bundles, SHA `734ce122...`) was replaced before any upload.

2026-10-17 (later): dist carries AirPit's U8 bundles (package v9, the three crates under the tarp; scenes 991,967,415 B,
navmesh 169,055 B) and the 0.2.2 DLLs; the first 0.2.2 cut (`1f7ce05`) still held the U7 bundles (replaced, see above).

2026-10-17 (release 0.2.2, first cut `1f7ce05`, replaced by the final cut above): three maps, nine bundles (AirPit's
scenes and NavMesh were the U7 rebake), three sidecars
(`material-shaders.arena_<key>.json` for every map) and both DLLs (client: SpawnGates with held gates, server: version
string and the Shared descriptor), packaged as `maschine-ArenaMapPort-0.2.2.zip` with its `.sha256` file.

2026-10-17: AirPit's scenes and NavMesh bundles are the U7 rebake (bake box z 83 again, the passport control out of
the bake as a held gate; scenes 991,961,232 B, navmesh 168,826 B); dist and both installs carry them, the published 0.2.1
package still has the U6 mesh (z 70). The next package carries U7 and the SpawnGates client.

2026-10-17: Equator's shader sidecar is staged as `material-shaders.arena_equator.json`, the same rule as every other
map (`ShaderRebind.SidecarFileName`, csproj `ArenaMapPortStageWpOutputs`, `make_release_zips.py`, `validate_distribution.py`).
The pre-generalization name `material-shaders.json` is retired before the first Forge upload; ordinary deployment never deletes,
so an install that still holds the old file is cleaned by the explicit `-RemoveLegacyShaderSidecar` deploy mode (backs the file
up under `work/deployment-backups`, removes it only after the renamed file and the client DLL match dist). The published 0.2.1
package (built from `d26b7fd`) still carries the old name; the next package carries the new one.

2026-10-16 (release 0.2.1): same three-map list and bundle set as 0.2.0; only the two DLLs are rebuilt (client:
`ScopeMaskRepairs`, the sharp sight picture inside optics; server: version string only), packaged as
`maschine-ArenaMapPort-0.2.1.zip` with its `.sha256` file.

2026-10-16 (release 0.2.0): the release list is three maps. `ArenaMapRegistry.All` is Equator, Bay5 and AirPit; the
distribution is nine bundles (three per map), three shader sidecars, three server databases (`db/<key>/base.json`) and both
DLLs (`DISTRIBUTION_OK 3 maps 9 bundles 3 sidecars`), in the single-ZIP form (`make_release_zips.py --single`,
`maschine-ArenaMapPort-0.2.0.zip` with its `.sha256` file). The earlier two-map baseline below describes release 0.1.0 (six
bundles, two sidecars, two databases) and is kept as history; its map list is no longer current. The 2026-10-11 follow-up
stays in force for 0.2.0 apart from its two-map wording: the optional `arena-audio` and `arena-ui` exports remain excluded
and every database is `db/<key>/base.json`.

2026-10-11 follow-up: optional `arena-audio` and `arena-ui` exports are excluded from
the release because neither current ArenaMapPort nor ArenaMode consumes them.
Builds archive previously staged copies under `work/release-parked`, preserving
extraction inputs. Both databases now use `db/<key>/base.json`, including Equator.
After a full deployment, the explicit `-RemoveLegacyEquatorDb` deployment mode
backs up and removes only the former loose database after validating its replacement.
See [release cleanup](progress/release-cleanup.md) for the revised test package.

## Earlier preparation baseline

2026-10-10: `ArenaMapRegistry.All` is the two-map runtime/release list; `Catalog`
retains all fourteen development descriptors. Normal Release builds stage exactly
six bundles, two shader sidecars, two server databases and both DLLs. Existing
parked outputs are reversibly archived under ignored `work/release-parked/`.
Unknown output files fail exact-set validation. Nothing is removed from live installs;
old files there are inert because the server and client no longer register their maps.

Equator stages from `work/build/full` and Bay5 from `work/build/bay5`, both with
presets from `work/build/preset`. Accepted v5 source packages remain unchanged.
Acoustics, room tones, original flares, water data, loading screens and banners are
included for these two maps. Optional ArenaMode audio/UI payloads remain included
when their extraction manifests exist. No development/debug plugin or user config
is packaged. `tools/maps/AdditionalMapBuilds.props` was removed on 2026-11-20 (nothing imported it any more). `build_remaining.ps1 -Stage` is refused;
its extraction/build workflow remains available without that switch.

Run `python tools/validate/validate_distribution.py` after both Release builds.
See [first-release preparation](progress/first-release-prep.md) for the current
artifact inventory, tests, native evidence and remaining publication work.

---

# Historical distribution contract: 14 Arena locations

Verified: 2026-09-15, 20:34 CEST. **All twelve additions have current schema-2 full-map receipts and passed staged validation.** Client/server Release outputs are staged, and the exact 14-map distribution and both DLL hash pairs passed verification. The server Release run passed all 228 tests; the client completed with zero warnings/errors. The deployment dry run passed without copying files into SPT. The per-map results and scope are maintained in [remaining-maps.md](progress/remaining-maps.md).

The earlier Equator-only distribution log remains unchanged at [progress/dist-manifest.md](progress/dist-manifest.md); Bay5's result remains at [progress/bay5-port.md](progress/bay5-port.md). Their older artifact totals are historical.

## Verified distribution layout

```text
dist/
  BepInEx/plugins/maschine-ArenaMapPort/
    maschine-ArenaMapPort.Client.dll
    material-shaders.arena_<stem>.json           # one per map (Equator's compatibility name retired 2026-10-17)
    bundles/
      arena_<stem>_preset.bundle
      arena_<stem>_scenes.bundle
      arena_<stem>_navmesh.bundle
  SPT_Runtime/user/mods/ArenaMapPort/
    maschine-ArenaMapPort.Server.dll
    db/
      arena_<stem>/base.json                     # one per map (Equator's loose base.json retired 2026-10-11)
```

The 14 stems are `equator`, `bay5`, `airpit`, `airpit2`, `autoservice`, `bowl`, `prison`, `railwaystation`, `yard`, `iceberg`, `factory`, `custom`, `shoreline`, `woods` (state of 2026-09-15; since release 1.0.0 the maps that ship are nine of them, `equator`, `bay5`, `airpit`, `bowl`, `iceberg`, `autoservice`, `yard`, `prison`, `railwaystation`; the other five stems stay in the Catalog as development inputs and are neither staged nor released, and no text says more about them than that). The verified set is **42 bundles, 14 shader sidecars, the two Release DLLs and 14 map base JSON files**: **72 files, 11,054,200,717 bytes** (about 11.05 GB). Saw, the Bay5 tournament variant, Draft and the generic test preset add no separate output set.

## Sources used for staging

| Map group | Scenes/NavMesh/sidecar source | Preset source | Sidecar destination |
|---|---|---|---|
| Equator | `work/build/full/` | `work/build/preset/arena_equator_preset.bundle` | `material-shaders.arena_equator.json` |
| Bay5 | `work/build/bay5/` | `work/build/preset/arena_bay5_preset.bundle` | `material-shaders.arena_bay5.json` |
| Each additional map | `work/build/<stem>/` | `work/build/preset/arena_<stem>_preset.bundle` | `material-shaders.arena_<stem>.json` |

The client project's existing explicit Equator/Bay5 item lists remain authoritative. The additional maps are no longer listed in a props file (`tools/maps/AdditionalMapBuilds.props` was removed on 2026-11-20); Release staging calls `tools/validate/validate_port.py --map <stem>` before accepting their outputs. A recursive search across `work/build/` is not a valid substitute: diagnostic/S1 bundles can share filenames with the full map.

Server Release build staging copies the server DLL and its `db/` files into the repository's `dist/` tree. Server tests must also use `-c Release`, because their referenced server project stages its own build output.

## Validation contract and recorded evidence

For each additional map, `work/build/<stem>/full-map-validation.json` must have schema 2 and come from a successful `tools/build_all.ps1 -FullMap` run. It records hashes for the source plan, descriptor, extraction manifest, scene and NavMesh bundles, preset bundle, shader sidecar, editor verification, server base JSON, `unity-run.json`, the actual Unity log and `validation-inputs.json`. Generic map receipts also include `target-physics.json` (read-only SPT collision-matrix snapshot) and `spawn-placement.json`. `validate_port.py` rechecks recorded files, exact scene membership/order contracts, source plan identity, nonempty NavMesh tiles/bounds and server preset references.

`validation-inputs.json` binds acceptance to every package file and the complete consumed Arena/SPT source files, relevant code, settings and toolchain inputs. `port_inputs.py` captures them before mandatory validation, rehashes them after all checks and rehashes them again during receipt verification. Changed bytes or relevant file-set membership invalidate acceptance. Old schema-1 receipts are rejected and require the complete current validation sequence; a hash-only upgrade is not supported. The [schema-2 workflow](progress/remaining-maps.md#schema-2-input-binding-and-revalidation) describes these input groups and complete revalidation of suitable existing Unity output.

Full-map orchestration protects reference synchronization and the editor run with a named Unity mutex. It regenerates current server-base and preset outputs before validation even with `-SkipUnityBuild`. Every explicit full-map attempt archives previous receipt/snapshot files first; superseded files cannot authorize resume or staging after a failed attempt.

The full-map gates include actual built mesh-channel/index comparisons, source-empty mesh preservation and source/package/bundle checks for mixed material slots and emitted null colliders. Terrain bundles additionally require executable D3D11 vertex and pixel programs for the preserved custom shader. Final reconciliation must use the current validators and current package/bundle contents. An old receipt or successful log line does not remain valid after a package refresh.

After Release staging, run `python tools/validate/validate_port.py --map <stem> --distribution` for all 12 additions. This independently compares staged bundles, sidecars and server base JSON with their validated source artifacts. Its `PORT_VALIDATED` output is the final per-map staging evidence; a receipt alone does not prove that the staged copy matches.

Then run the complete distribution check:

```powershell
python tools/validate/validate_distribution.py
if ($LASTEXITCODE -ne 0) { throw 'Distribution file set or Release DLL hash check failed' }
```

This validator requires the exact registered bundle, sidecar and database sets, checks staged database content against the source JSON, and verifies SHA256 equality for both client/server DLLs against their actual Release build outputs. It asks MSBuild for each effective `TargetPath`, accounting for the client's different output-directory convention. A missing or stale DLL fails validation. `./tools/build_remaining.ps1 -Stage` invokes this check after all twelve per-map staged checks and before its success marker. The final check passed with `DISTRIBUTION_OK 14 maps 42 bundles 14 sidecars`, recorded by G9 in `work/logs/remaining-maps/final-gates.log`.

Equator/Bay5 use their preexisting output directories and evidence. The final baseline check passed: eight original artifacts retain their exact hashes, and six descriptor/base/extractor inputs retain their pre-expansion content. The shared DLLs include the registry expansion. The complete 42-bundle/14-sidecar set passed the check for missing and unexpected map outputs.

Final reconciliation:

| Check | Status |
|---|---|
|12 complete source extraction packages | Present; AirPit2.0 and Customs material slots refreshed |
|12 Unity builds | Complete |
|12 current schema-2 full-map receipts | Passed |
|12 `validate_port.py --distribution` passes | Passed |
|Exact 42 bundles /14 shader sidecars /14 base JSON files | Passed |
|Both built/staged Release DLL SHA256 pairs | Passed |
|Server Release and server tests | Passed: 228/228 tests, zero failures/skips |
|Client Release staging | Passed; all twelve receipts checked before copying, zero warnings/errors |
|Equator/Bay5 baseline artifact equality | Passed: eight artifacts and six descriptor/base/extractor inputs |
|Deployment dry run | Passed: 72 new files, zero overwrites, no copies performed |
|Live deployment | Not performed by this build pass |
|New-map GPU raid checks | Not performed |

The actual final Release pass used direct server `dotnet test -c Release` followed by direct client `dotnet build -c Release`, then the per-map staged checks and distribution gates. Evidence is in `work/logs/remaining-maps/final-server-release-tests.log`, `final-client-release.log` and `final-gates.log`. The local summary files `.unlazy/remaining-maps/reports/final-map-validation.json` and `final-dist-size.json` record the twelve map receipts/metrics and total staged size. The Python suite passed 86 tests; final gates additionally confirmed eight PowerShell log tests and reran the relevant BC6H/input-snapshot checks. `build_remaining.ps1 -Stage` remains the documented equivalent runner entrypoint; this pass used the direct commands.

## Deployment boundary

Builds stage only into `D:/ArenaMapPort/dist/`. The completed `pwsh tools/deploy-to-spt.ps1 -SptRoot D:/SPT41` dry run planned 72 new files, zero overwrites and zero already-identical files, and copied nothing (`work/logs/remaining-maps/final-deployment-dry-run.log`). Actual promotion remains a separate reviewed operation using the script's explicit `-Confirm` switch. A successful dry run proves the planned file mapping, not an installed mod or a playable raid.

Procedural GPUInstancer grass and the other [spike limitations](progress/remaining-maps.md#supported-scope-and-fidelity) remain excluded even when distribution validation passes. File-integrity checks do not establish full Arena visual/gameplay parity.

## Acoustic package addition — 2026-09-28

The current Equator/Bay5 native acoustic port adds six source-derived files,
bringing this workspace's staged/deployed file set from 91 to 97. Each directory
`BepInEx/plugins/maschine-ArenaMapPort/acoustics/arena_{equator,bay5}/` contains
`spatial-audio.json`, `source.audiobakedata` and one original room-tone WAV.
These files are regenerated by `tools/extract/extract_spatial_audio.py`; Release
builds stage them even with `ArenaMapPortDllOnly=true`. Existing v5 bundles,
server data and original ambient-player clips are retained. All source-derived
audio and graph files remain outside git. Final build, host and installation
evidence is in [spatial-audio.md](progress/spatial-audio.md).

## Room-dependent ambient reverb — 2026-09-28

The 97-file layout is unchanged. Both existing spatial-audio JSON files now also
contain the original 26 mixer parameters and provenance; `room_reverb.py` is part
of their existing extraction entrypoint. Scene bundles and server files are unchanged.
Final client SHA256 `963EFD5A0060DFFB77673B9C8F661F61C38620787107189C24394638F0D972D0`.
All 97 installed files independently hash-match dist in both installations after
the approved deployment. Build, actual map-bus DSP tests and scoped Equator mixer
compatibility are recorded in [room-reverb.md](progress/room-reverb.md).

2026-10-19 (release 0.2.3 candidate cut, `release/0.2.3` at `c6536e5`, NOT uploaded): `maschine-ArenaMapPort-0.2.3.zip`,
2,149,219,632 B (2.00 GiB), SHA-256 `f96ccc756cc7c56ff105861f0efcabf676edd0f09adf186fdcb8f4ddbb378090`, plus its `.sha256`;
extract-check 67 files identical to dist. Same file set as 0.2.2 with the two 0.2.3 DLLs (the Arena installation check);
everything else byte-identical to the final 0.2.2 ZIP.

2026-10-19 (release 0.2.3 PUBLISHED): the candidate ZIP above went to Pixeldrain (https://pixeldrain.com/l/9jZS5CnU), both DLLs were
scanned on VirusTotal (0/75 and 0/75 malicious), tag `v0.2.3` and the GitHub release were created,
and 0.2.2 was withdrawn (release, tag and Pixeldrain files deleted; nobody had downloaded it).

2026-10-19 (earlier releases withdrawn): after 0.2.3 went live the user had every earlier package removed: the GitHub
releases 0.2.2, 0.2.1 (with its DLL-only ZIP) and 0.1.0 (with its 1.23 GB full ZIP) including their tags, and on Pixeldrain
the 0.2.2 and 0.2.1 lists and files plus a 2026-10-15 upload-test file. The account holds only the 0.2.3 ZIP, its checksum and
the 0.2.3 list; the only GitHub release and tag is v0.2.3. The `docs/releases/*.md` records carry withdrawn banners.

## Gate and door sounds addition — 2026-10-25

New folder `BepInEx/plugins/maschine-ArenaMapPort/gate-sounds/<arena_equator|arena_bay5|arena_airpit|arena_bowl>/`: one `gate-sounds.json`
(schema 1: the rows of `tools/maps/<stem>.gatesounds.json`, the mixer, and per clip the recorded size, SHA-256, the source names without any
hash of an Arena file and the seam table of the fitter) and one PCM16 WAV per clip, plaintext like the room tones. 13 files, 9,433,137 B
(9,380,584 B of WAV in nine clips: Equator 1, Bay5 2, AirPit 2, Bowl 4; 52,553 B of manifests), so dist grows from 90 to 103 files. The
extractor is `tools/extract/extract_gate_sounds.py clips` (output under the ignored `work/extract/gate-sounds`, staged by the client csproj
target `ArenaMapPortStageGateSounds` in Release and DllOnly builds); AirPit's two clips are resampled by their authored pitch (1.25 and 1.2) at
extraction because the passport clip is `sharedassets28.resource`, a stage-2 key-source file of `arena_airpit` (the shipped bytes are
no copy; `validate_distribution.py` and `test_gate_sounds.py` guard it). Per released map part this adds `gate-sounds.json` (required) and the
WAVs (rule `gate sounds` of `make_release_zips.py`): `make_release_zips.py --plan` reads core 5, equator 23, bay5 29, airpit 21, bowl 25
files (103 in all, raw 3,671,190,143 B; each part's count was 21, 26, 18, 20 before, the key files included). Bundles, key files,
server data and `key-sources.json` are unchanged. Design, numbers and host checks: [gate-sounds.md](progress/gate-sounds.md).

## Score monitor artwork addition — 2026-10-25

New folder `BepInEx/plugins/maschine-ArenaMapPort/monitors/`: `monitors.json` (schema 1: per sprite the file, size, pivot, pixels per unit, border, the SHA-256 of
the decoded RGBA pixels, the PNG's length and SHA-256, the faces that draw it and its source ids) and nine PNG sprites of Arena's timer, score and alive faces
(Background, Timer_Glow_White, Vignette, Icon_Glow, Icon_Background, Score_Icon_Scull, Status_Icon_Scull, Status_Toggle_On, Status_Toggle_Off), plaintext like the
selection artwork. 10 files, 2,651,235 B (2,646,533 B of PNG, 4,702 B of manifest), so dist grows from 103 to 113 files. The extractor is
`tools/extract/extract_monitor_templates.py` (output under the ignored `work/extract/monitors`, staged by the client csproj target `ArenaMapPortStageMonitors` in
Release and DllOnly builds, which stops with an Error naming the extractor when the package is missing); the three noise sprites and the interference texture of
Arena's templates are not exported. The sprites come from `sharedassets1.assets`, which is no stage-2 key source (the extractor, `validate_distribution.py` and a
test each refuse a sprite whose asset or `.resS` stream is one); the pins are hashes of decoded pixels only. The folder is the same for every map, so it travels in
the core part (rule `score monitors` of `make_release_zips.py`, `monitors.json` required): `make_release_zips.py --plan` reads core 15 (was 5), equator 23, bay5 29,
airpit 21, bowl 25 files (113 in all, raw 3,673,865,954 B, the rebuilt client DLL included). Bundles, key files, server data and `key-sources.json` are unchanged.
The per-map placement sidecars `tools/maps/<stem>.monitors.json` are tracked sources that compile into the client through the registry; they are not staged.
Design and numbers: [score-monitors.md](progress/score-monitors.md).

## Score monitors client addition — 2026-10-25

No new file: the client DLL (`maschine-ArenaMapPort.Client.dll`) now reads the `monitors/` folder of the section above. `ScoreMonitorView` loads the sprites its faces need (by the
names of `ScoreMonitorLayout`, one PNG per frame, at the first claim of a raid) and nothing at startup, so a missing or damaged file costs one Warning and plain colour blocks, not the
raid. The file set of the folder is unchanged and still checked by `validate_distribution.py`; bundles, key files, server data and `key-sources.json` are unchanged. Only the DLL grows
(26,112 B): `make_release_zips.py --plan` reads 113 files, raw 3,673,892,066 B, parts core 15, equator 23, bay5 29, airpit 21, bowl 25 as before. The developer keys
`Monitors/Enabled`, `Monitors/ScreenLift` and `Monitors/Demo` are not public (no player text changes). Design, contract and host checks:
[score-monitors.md](progress/score-monitors.md).

## Spectator visuals and shared calls — 2026-10-28 (unreleased)

The current staged distribution contains 623 files. Each of the four map parts adds
`spectators/<map_key>/spectator.json.gz` and 123 PNG textures (496 files across the four maps).
The common core adds `spectator-audio/spectator-audio.json` and 13 PCM WAVs (14 files, 2,815,818
bytes of WAV audio). All nine external Scav references remain omitted. The current runtime permits
at most three simultaneous voices; the audio package itself is unchanged by that adjustment.

The visuals come from `extract_spectator.py extract --map all`, the calls from
`extract_spectator_audio.py extract`. Both are mandatory Release/DllOnly inputs under ignored
`work/extract/`; source assets never enter Git. The release classifier assigns visuals to their own
map part and the calls to core. The existing twelve map bundles, keys and navigation data need no
rebuild for this addition. Validation and native-test limits are in
[spectator-audio.md](progress/spectator-audio.md) and [spectators-allmaps.md](progress/spectators-allmaps.md).

This is a staging-contract update, not a new published ZIP. Before publication, update the four
version declarations, promote all `Unreleased` changes into a new versioned note, build the final
client/server candidate, validate it, then make a ZIP with the extract comparison and test that
candidate. The existing single-ZIP plan is approximately 3.98 GiB. A later shared-texture layout
could remove 440,067,072 bytes of identical per-map copies; that optimization is not a release
requirement and has not been implemented.

## Shared spectator textures — 2026-10-28 (0.4.0 local candidate)

This supersedes the preceding development layout. The four map parts now each carry only
`spectators/<map_key>/spectator.json.gz` (schema 4). Core owns `spectators/shared/` with 123
PNG files and `spectator-textures.json`; each graph pins that exact manifest and each manifest
row pins the image bytes. Old per-map PNGs are rejected by release classification/validation.
The audio package is unchanged (13 original Participating clips, three simultaneous speakers).

Candidate `2f8cff0`: 255 distribution files, 3,851,842,535 raw bytes. The full ZIP adds four
generated release files and is 3,834,882,881 bytes (3.57 GiB), SHA-256
`f8fcfb7294c6eef8467a3ef6953d02e6091d12f1f7115e0956153813b532926f`.
The 440,067,072-byte reduction counts duplicate PNGs only; new integrity metadata is included
in the final package size. Source exports remain untouched. Full distribution and extract
comparison passed, followed by a matching GPU-2 deployment and safe legacy-PNG migration.
The final in-game test is pending because the separate ArenaMode recovery blocks host startup;
see [spectator-shared-textures.md](progress/spectator-shared-textures.md). No publishing occurred.

## GitHub five-part cut preparation — 2026-10-29

This supersedes the October 28 candidate's release status and audio cap, while preserving its
historical measurements above. Current runtime permits two spectator voices and gates output
readback behind DeveloperMode. The late owned-scene collision guard is included in the final client.
The native sweep passed its bounded checks; intermittent noise and missing Books impacts remain open (2026-10-30: the noise has a found and fixed cause, see
[equator-noise-bundle-block.md](progress/equator-noise-bundle-block.md); the Books impacts remain open).

The existing multipart packer partitions the current 255 distribution files as core 153, Equator 24,
Bay5 30, Air Pit 22 and Bowl 26. Core holds the 123 shared PNGs and their manifest plus 13 original
Participating WAVs and their manifest; per-map schema-4 graphs remain with their maps. Each map part
also carries its three encrypted AMPB bundles, schema-2 wrapped-key JSON and server database entry.
The generated README/notices/part manifests add eight entries across five normal ZIPs. The checksum
file lists all five assets. All parts are required and extract into the same SPT root in any order.

Use a fresh output directory for the GitHub set. The obsolete 3,834,882,881-byte single ZIP stays local;
it exceeds GitHub's per-file limit and contains the prior client. Rebuild from the final clean commit,
authenticate the encrypted distribution and installed-Arena key derivation, then require each finished
ZIP below 2 GiB and compare its extracted union byte-for-byte with dist. Verify both DLL ProductVersions
and every manifest against the final commit. See [the preparation record](progress/release-preparation-20261029.md).
No final package sizes, hashes or publication are asserted by this preparation entry.

## Package texts after the release audit — 2026-10-29 (0.4.0 candidate)

The audit of the five-part cut corrected the texts around it; the partition does not change (255 distribution files:
core 153, Equator 24, Bay5 30, Air Pit 22, Bowl 26) and no hash or size is asserted by this entry. The generated
`README.txt` of the core part changed in four places: the target line reads "SPT 4.1.5 or later 4.1.x (the server declares
~4.1.5; tested with 4.1.6)", prose names the map "Air Pit" (`make_release_zips.PROSE_NAMES`; the display name stays
"AirPit" because DynamicMaps' folder is `ArenaMapPort_AirPit`), the multi-part text tells a player upgrading from 0.3.0 to
delete `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json` (the manifest of the former single ZIP, which the five parts
do not replace; the single-ZIP layout ships that file and says nothing of the kind), and the known audio limits name both
prop types without an impact bank in EFT's own sound bundle (Books and CardBoard, 39 Equator props) and, since 2026-10-30, the
Equator static (a cause found and fixed, measured, not yet listened to) instead of the context of the noise report. Any core ZIP built before this change carries the old README.txt and has to be rebuilt, with its hash. The
release note `docs/releases/v0.4.0.md` keeps placeholders (build commit, VirusTotal block, crowd loading time) that the cut
fills in. See [release-preparation-20261029.md](progress/release-preparation-20261029.md).

## Crowd murmur bed - 2026-10-30 (0.4.0 candidate, after the `833275d` cut)

The common core gains one file, the crowd murmur bed `spectator-audio/arena_fans_ambient_postmatch.wav` (mono, 16-bit PCM, 44.1 kHz, about 29.8 s, roughly 2.6 MB), written by the
same `extract_spectator_audio.py extract` run as the 13 calls and described by a `bed` object in `spectator-audio.json` (hash, size, statistics; the manifest stays schema 1 and a
manifest without `bed` is still valid). The distribution grows from 255 to **256 files**; `make_release_zips.py --plan` reads core 154 (was 153), Equator 24, Bay5 30, Air Pit 22
and Bowl 26 as before. The packer's `spectator audio` rule admits the new file name, and `validate_distribution.py` checks the staged bed against `work/extract/spectator-audio`
like the calls. Like the calls the file is plaintext, and it is not one of the stage-2 key-source files.

The `833275d` cut (255 files, core 153) is superseded: a new five-part cut is needed, and because every part manifest pins the build commit all five parts are rebuilt even though
only the core part's payload changes. No size or hash of a final package is asserted here; the bed's exact byte count and SHA-256 are in the manifest. Design, measurements and the
host checklist: [spectator-audio.md](progress/spectator-audio.md), "Crowd murmur bed and longer call pauses".

## Release form: one whole ZIP - 2026-10-30 (user decision)

The user decided that 0.4.0 is uploaded as one whole ZIP to Pixeldrain, like 0.3.0, with no five-part split. The "GitHub five-part cut preparation" above (core 153,
Equator 24, Bay5 30, Air Pit 22 and Bowl 26 files in five ZIPs, as GitHub assets) is dropped, and so are the cuts `github-8941caa`, `github-a4aa0af`, `github-833275d` and
`github-8a28c1d`. The release is cut with `make_release_zips.py --single`: one ZIP that holds every distribution file (256 at the time of this note), the generated
`README.txt` and the two `THIRD-PARTY-NOTICES.txt` copies and, as its last entry, the manifest `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json`; one checksum
line in `maschine-ArenaMapPort-0.4.0.sha256`; no partition and no per-ZIP size gate (the `2**31` gate exists for GitHub's per-asset limit, and the single layout is not a
GitHub asset). The partition tables of the earlier sections stay as history and are still what the packer's default (multi-part) mode prints. The GitHub release carries the
notes with the Pixeldrain links and the checksum file only. No size or hash of the single ZIP is asserted here; both come from the cut.

## Crowd murmur bed replaced - 2026-11-02 (after 0.4.0)

The bed file is now `spectator-audio/arena_fans_ambient_neutral.wav` (Arena's neutral in-match bed, mono 16-bit PCM 44.1 kHz, 79.5 s, 7,011,944 bytes);
`arena_fans_ambient_postmatch.wav` of 0.4.0 is retired. The file count is unchanged (283 with Iceberg's part, core 154); the core part grows by about
4.4 MB. The packer rule and `SPECTATOR_BED_NAME` admit only the new name, a stale postmatch WAV in `dist/` is a classification error, and the client
build deletes it from `dist/` after staging. A player who extracts the next release over 0.4.0 keeps the old WAV beside the new one; the client
reads only the file the manifest names. Record: [spectator-audio.md](progress/spectator-audio.md), "Neutral bed".

## Crowd reaction clips - 2026-11-02 (phase A, unreleased)

`spectator-audio/` gains the 70 reaction WAVs of the spectator crowd's action-bound reactions (phase A of [PLAN-CROWD-REACTIONS.md](PLAN-CROWD-REACTIONS.md); record: [spectator-audio.md](progress/spectator-audio.md),
"Action-bound reactions, phase A (offline)"). Nothing else in the layout changes and nothing is encrypted: they are plaintext like the calls and the bed, written by the same
`extract_spectator_audio.py extract` run into ignored `work/extract/spectator-audio` and staged beside the plugin by every Release client build, `DllOnly` included.

- **Files.** `arena_fan<N>_<category>_<NN>.wav`, flat in `spectator-audio/`, mono 16-bit PCM 44.1 kHz, 0.70 to 6.71 s, 174.98 s and 15,436,496 bytes in all. By category: `kill_cheer` 12,
  `kill_angry` 14, `match_start` 6, `match_end` 9, `aim_hide` 8, `shoot_hide` 21. They are the keep clips of Arena's fan banks Cheer, Owned, Angry, ChangedRound, EndRound and Hide (the 19
  `listen` clips and 2 SLUR clips are left out; Lull and PurifiedTeam are not exported). The folder holds **85 files**: 13 calls, 70 reactions, the murmur bed
  `arena_fans_ambient_neutral.wav` and `spectator-audio.json` (about 25.3 MB).
- **Manifest.** `spectator-audio.json` (schema 1, every earlier key unchanged) gains the optional `reactions` object: per bank the trigger, the counts and the exported and left-out names, and
  one deduplicated clip table with file, format, frames, bytes, SHA-256, `pool` and `group` per clip. The client reads exactly the files the manifest names and verifies each file's length and
  SHA-256 and its decoded WAV format against the table; a manifest without `reactions` is valid and gives a crowd without reactions.
- **Counts.** The distribution grows from 283 to **353 files** (the 0.4.0 layout without Iceberg would be 326). `make_release_zips.py --plan` reads core **224** (was 154), equator 24, bay5 30,
  airpit 22, bowl 26, iceberg 27, raw 5,393,118,548 B in total. The 0.4.0 that was released (256 files) has none of this.
- **Packer.** The spectator-audio classification admits the six categories with the calls' two-digit suffix and still refuses an unknown category; the names are not in `required_files`
  because the manifest names them. They belong to the core part.
- **Validation.** `validate_distribution.py` requires the reactions (`require_reactions`), the exact file set, format, levels and hashes, byte equality with `work/extract/spectator-audio`, and
  refuses a staged spectator WAV that is a copy of a stage-2 key-source file (it needs the installed Arena's data folder). Result of 2026-11-02: `DISTRIBUTION_OK 5 maps 15 bundles 5
  sidecars encrypted`.
- **Stale files.** The staging copy never deletes. The csproj prunes staged WAVs that the source folder no longer has (a clip demoted in `tools/extract/reaction_pools.json`), the extractor
  removes unlisted reaction-named files from its output, and the 0.4.0 bed `arena_fans_ambient_postmatch.wav` is still deleted. A player who extracts a later release over an older install keeps
  stale WAVs; the client reads only the files the manifest names.
- **Release.** Not part of any release yet: the number, form and wording are the user's decision, and the client DLL changed (a re-cut and a VirusTotal scan follow). The host has none of it
  until a full deploy through `tools/deploy-to-spt.ps1`.


## Reaction roar beds - 2026-11-07 (phase A2, unreleased)

`spectator-audio/` gains six WAVs, Arena's in-match crowd beds that a reaction plays from the stands instead of lifting the murmur (record: [spectator-audio.md](progress/spectator-audio.md), "2026-11-07 -
Reaction roar layer"; user decision of that day). Plaintext like the calls, the murmur and the reactions; written by the same `extract_spectator_audio.py extract` run into ignored
`work/extract/spectator-audio` and staged beside the plugin by every Release client build, `DllOnly` included (the flat `*.wav` copy takes them: no csproj change).

- **Files.** `arena_fans_ambient_cheer.wav`, `_cheer2`, `_cheer3` (Cheer bank, trigger 1119, 6.5 s after the loop seam) and `arena_fans_ambient_angry.wav`, `_angry2`, `_angry3` (Angry bank, trigger 1121,
  7.5 s), mono 16-bit PCM 44.1 kHz, a 500 ms crossfade of the head into the tail so each loops without a step, 3,704,664 bytes in all. Every bed is brought to a common -26 dBFS RMS (since 2026-11-07 evening, 6 dB above the -32 of 0.5.0; gains -3.07 to
  +4.16 dB, recorded in the manifest; peak after the gain at most -10.5 dBFS; not yet listened to). The folder holds **91 files**: 13 calls, the murmur, 70 reactions, 6 roar beds and `spectator-audio.json`.
- **Manifest.** `spectator-audio.json` (schema 1, every earlier key unchanged) gains the optional `reaction_beds` object (banks Cheer and Angry with trigger, kind and three clip records each; hash, size,
  frames, levels, provenance and `processing.gain_db` per clip). The client verifies each file's length and SHA-256 and its decoded format against it; a manifest without `reaction_beds` is valid and
  gives a crowd without a roar layer.
- **Counts.** The distribution grows from 353 to **359 files**. `make_release_zips.py --plan` reads core **230** (was 224), equator 24, bay5 30, airpit 22, bowl 26, iceberg 27, raw 5,396,842,180 B, estimated
  zip 5,121.8 MiB, 0 unclassified. The released 0.4.0 (256 files) has none of this.
- **Packer.** The spectator-audio rule accepts `arena_fans_ambient_(?:cheer|angry)[23]?.wav` in the core part; the names are not in `required_files` because the manifest names them.
- **Validation.** `validate_distribution.py` requires the roar beds (`require_reaction_beds`), the exact file set, format, levels and hashes, byte equality with `work/extract/spectator-audio`, and refuses a
  staged spectator WAV that is a copy of a stage-2 key-source file (no roar bed streams from one). Result of 2026-11-07: `DISTRIBUTION_OK 5 maps 15 bundles 5 sidecars encrypted`.
- **Stale files.** The extractor removes stale roar WAVs of an earlier export by the exact name pattern only; a player who extracts a later release over an older install keeps stale WAVs, and the
  client reads only the files the manifest names.
- **Release.** Not part of any release: the number, form and wording are the user's decision, the client DLL changed (a re-cut and a scan follow), and the host has none of it until a full deploy.


## Release 0.5.0 contract - 2026-11-07 (five maps, one whole ZIP)

The user decided on 2026-11-07: the next release is 0.5.0, Iceberg is in, the content keys are backed up. This section is the current contract; the sections above stay as the record of how it was reached.
The form is that of 0.4.0: ONE whole ZIP on Pixeldrain plus its one-line `.sha256`, a GitHub release with the notes and the checksum file as its only asset, tag `v0.5.0` on the publication commit. The cut is
`python tools/release/make_release_zips.py --single --out work/releases/0.5.0/pixeldrain-<commit> --extract-check <empty scratch dir>` from a clean tree; the version comes from the two csproj files.
The ZIP size, its SHA-256, the build commit, the download links and the VirusTotal lines are not known here; they come from the cut and are entered in the release notes then.

- **Files.** `make_release_zips.py --plan` on the staged dist of 2026-11-07: **359 files, 0 unclassified**, raw 5,396,842,180 B (5,146.8 MiB), estimated ZIP 5,370,634,758 B (5,121.8 MiB, about 5.0 GiB; 0.4.0 was
  about 3.6 GiB with 256 files). The multi-part plan (the packer's default mode, not the release form) reads core 230, equator 24, bay5 30, airpit 22, bowl 26, iceberg 27; the single ZIP has no parts and
  records everything in `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json` (index 1 of 1, id `full`).
- **Maps.** Five: Equator, Bay5, Air Pit, Bowl and Iceberg (`ArenaMapRegistry.All`). Iceberg's 27 files: three AMPB bundles and `keys/arena_iceberg.json`, acoustics (3), gate sounds (4), AI sidecar, five loading
  screens, shader sidecar, `db/arena_iceberg/base.json`, banner, native sea water (5) and the DynamicMaps overview (2). It has no spectator package (`CROWDLESS_MAP_KEYS`) and no flare package.
- **Spectator audio.** `spectator-audio/` holds **91 files** (core part): 13 calls, the murmur `arena_fans_ambient_neutral.wav`, 70 reaction clips, 6 roar beds and `spectator-audio.json`. The 0.4.0 bed
  `arena_fans_ambient_postmatch.wav` is retired; a player who extracts this release over 0.4.0 keeps it beside the new files, and the client reads only the files the manifest names.
- **Keys.** Five key files, `keys/<map_key>.json`, built for Arena 0.6.1.0.48206 (`KEYS_BUILT_FOR`). `verify-keys` against Arena 0.6.2.0.48473 passes for all five maps (2026-11-07); the 0.6.0.0.47752 check
  exists for the four maps of 0.4.0 only, none for Iceberg. The content keys themselves never leave `work/release-keys`.
- **Generated README.txt.** Single-ZIP wording; the shared-files list names the reaction clips and roar beds; the audio-limits paragraph no longer calls the Equator static fix or the murmur new (both shipped in
  0.4.0) and says that reactions and the roar layer sound only when a mode plugin asks (ArenaMode 0.4.0 and later uses the contract and drives them from its match events); the encryption paragraph states the 0.6.2 and 0.6.0 checks as above.
- **Not part of this contract.** No new public F12 setting (the reaction and roar keys are developer-only); SPT 4.1.6 / EFT 0.16.9.5 unchanged; the Arena installation check and the map notices unchanged.

**Published 2026-11-07 as 0.5.0** (`maschine-ArenaMapPort-0.5.0.zip`, 5,370,649,086 B, SHA-256 `70d0777ec60d8b248d75a62511715851ff1c363b29b5a60e1b8f2957363b3f05`,
build commit `a18ecd7`, Pixeldrain https://pixeldrain.com/l/VHbxKwMB): the 359-file five-map contract above is the released one.


## Release 0.6.0 contract - 2026-11-13 (six maps, one whole ZIP; published 2026-11-14)

Version 0.6.0 is the lead's choice by the project's pattern (a new map is a minor version, as 0.3.0 Bowl and 0.5.0 Iceberg); the user named no number and can still change it. The form is that of 0.4.0 and 0.5.0 unless the user says otherwise:
ONE whole ZIP on Pixeldrain plus its one-line `.sha256`, a GitHub release with the notes and the checksum file as its only asset, tag `v0.6.0` on the publication commit. The cut is
`python tools/release/make_release_zips.py --single --out work/releases/0.6.0/pixeldrain-<commit> --extract-check <empty scratch dir>` from a clean tree; the version comes from the two csproj files.
Nothing is cut, scanned, uploaded, tagged or pushed. The ZIP size, its SHA-256, the build commit, the download links and the VirusTotal lines are not known here; they come from the cut and are entered in
[releases/v0.6.0.md](releases/v0.6.0.md) then. The release record is [progress/release-preparation-20261113.md](progress/release-preparation-20261113.md).

- **Files.** `make_release_zips.py --single --plan` on the staged dist of 2026-11-13 (HEAD `86d8b71`; its two DLLs still carry 0.5.0 until the client and server are rebuilt at 0.6.0): **396 files** (+4 generated), raw
  6,378,924,543 B (6,083.4 MiB), estimated ZIP 6,348,651,635 B (6,054.5 MiB, about 5.9 GiB; 0.5.0 was about 5.0 GiB with 359 files). The multi-part plan (the packer's default mode, not the release form) reads
  core 242, equator 24, bay5 30, airpit 22, bowl 26, iceberg 27, autoservice 25 (396); the single ZIP has no parts and records everything in `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json`.
- **Maps.** Six: Equator, Bay5, Air Pit, Bowl, Iceberg and Chop Shop (`arena_autoservice`, display name "AutoService" in the registry, "Chop Shop" in every player text and in the generated README.txt through `PROSE_NAMES`). 18 bundles, 6 key files, 6 shader sidecars.
  Chop Shop's 25 files are listed in the 2026-11-11 paragraph at the top (bundles 3, key, acoustics 3, gate sounds 5, flares 3, AI sidecar, loading screens 5, shader sidecar, `db/arena_autoservice/base.json`, banner, and its crowd graph
  `spectators/arena_autoservice/spectator.json.gz`). It has a flare package and a crowd, and no water and, in the 0.6.0 ZIP, no DynamicMaps overview (0.6.0 history: `OVERVIEW_MAP_NAMES` did not list it then; since 2026-11-14 it does, see "Chop Shop overview addition"; `NATIVE_WATER_MAP_KEYS` does not list it). Per map: crowd on five (`CROWDLESS_MAP_KEYS` is Iceberg only),
  flares on Equator, Bay5, Bowl and Chop Shop, overview on five (not Chop Shop), native water on Bay5 and Iceberg.
- **Spectators.** 135 shared PNGs (123 in 0.5.0; 12 new files, 249,714 B) and five crowd graphs; the four older graphs differ from their 0.5.0 bytes only in `texture_manifest_sha256`, so the graphs and the shared manifest ship together (a part of them
  extracted over 0.5.0 would be refused by the runtime hash check). `spectator-audio/` still holds 91 files; the six roar beds were re-exported 6 dB louder (-26 dBFS RMS) on 2026-11-07 after the 0.5.0 cut and are new bytes.
- **Keys.** Six key files, `keys/<map_key>.json`, schema 2: the five older ones carry wraps for 0.6.1.0.48206 and 0.6.2.0.48473, Chop Shop's carries one wrap, for 0.6.2.0.48473. `KEYS_BUILT_FOR` (pinned equal to `tools/bundle/key-sources.json`) stays 0.6.1.0.48206.
  `verify-keys` is recorded OK for Chop Shop on 0.6.1.0.48206 (test host), 0.6.2.0.48473 (build machine) and 0.6.2.0.48598 (a second PC; the five older key files unlock there too). The 0.6.0.0.47752 check exists for the four maps of 0.4.0 only, none for Iceberg or Chop Shop.
  The lead re-runs the key checks on the publication build. The content keys never leave `work/release-keys`; Chop Shop's was created on 2026-11-11 and its off-VM backup is the user's.
- **Server and client data that changed since 0.5.0.** `db/<key>/base.json` of all six maps (appended Bot rows, exits in the team pockets), Air Pit's package v10 (two bundles), the DynamicMaps files of Bay5, Air Pit, Bowl and Iceberg (exit markers), both DLLs. The server DLL carries the Chop Shop
  registration and a loader rule for the five-entry official-text pack, so the 0.5.0 server cannot be mixed with this ZIP.
- **Generated README.txt.** Single-ZIP wording; `Included locations` names Chop Shop; the crowd sentence lists five maps; the audio paragraph says that the roar level and Chop Shop's mix, crowd and gate sounds are not listened to; the encryption paragraph states six maps on 0.6.2 and the four-map 0.6.0 check.
- **Not part of this contract.** No new public F12 setting; the developer keys `Lighting (arena_autoservice)/RoofDistantShadows` and `Lighting (arena_iceberg)/RoofDistantShadows` are new and developer-only; SPT 4.1.6 / EFT 0.16.9.5 unchanged; the Arena installation check, the map notices and the mode-plugin contracts unchanged.

**Published 2026-11-14 as 0.6.0** (`maschine-ArenaMapPort-0.6.0.zip`, 6,348,672,857 B, SHA-256 `059ff5644843c226873d5b5c7db67bcfb005b071129c92c09a24e53c527e39e5`,
build commit `b06f8dc`, Pixeldrain https://pixeldrain.com/l/QDbri7yE): the 396-file six-map contract above is the released one. Against the paragraphs of
2026-11-13 above: the number 0.6.0 stood; the cut, the scans and the links are in [releases/v0.6.0.md](releases/v0.6.0.md); both DLLs are
the release build (version 0.6.0); the key files of all six maps were checked again on the publication day on Arena 0.6.1.0.48206,
0.6.2.0.48473 and 0.6.2.0.48767; the client DLL also carries the reworked big-hall gunshot reverb table (`RoomShotAcoustics`: walls
ConcreteBlock, ceiling AcousticTile, floor CeramicTile, clutter 0.2, eight Hall rooms, a once-only re-seed), and the generated
README.txt says that the author listened to Chop Shop as a whole and approved that table on 2026-11-14, that the roar level has not been
listened to, and names the four checked Arena builds.

## Chop Shop overview addition — 2026-11-14 (after published 0.6.0)

The next development distribution adds exactly two files under
`BepInEx/plugins/maschine-ArenaMapPort/dynamicmaps/ArenaMapPort_AutoService/`:
`ArenaMapPort_AutoService.jsonc` and `Layers/Ground.svg`. All six maps now have an
overview; native water remains Bay5/Iceberg only. The runtime allowlist, client
staging and distribution validator require these files. The release packer's
existing AutoService path rule assigns them to Chop Shop. Generated previews and
receipts remain local. The published 396-file 0.6.0 ZIP is unchanged.

## Release 0.7.0 contract - 2026-11-21 (seven maps, one whole ZIP; prepared 2026-11-21, published 2026-11-22)

Version 0.7.0 follows the project's pattern (a new map is a minor version, as 0.3.0 Bowl, 0.5.0 Iceberg and 0.6.0 Chop Shop) and was confirmed by the user on 2026-11-22 ("release als 0.7.0 auf github erstellen").
The form is that of 0.6.0: ONE whole ZIP on Pixeldrain plus its one-line `.sha256`, a GitHub release with the notes and the checksum file as its only asset, tag `v0.7.0` on the publication commit. The cut is
`python tools/release/make_release_zips.py --single --out work/releases/0.7.0/pixeldrain-<commit> --extract-check <empty scratch dir>` from a clean tree; the version comes from the two csproj files.
The measured figures of the cut (ZIP size, SHA-256, build commit, links, VirusTotal lines) are in [releases/v0.7.0.md](releases/v0.7.0.md); the byte sizes below are the plan's estimates, not the cut's.
**Published 2026-11-22 (build commit `faf639d`).** The cut `work/releases/0.7.0/pixeldrain-faf639d/maschine-ArenaMapPort-0.7.0.zip`: 424 files (+4 generated entries), raw 7,867,328,290 B, ZIP **7,833,813,005 B** (7.30 GiB), SHA-256 `9b0febf66e14c8b0ad8d7804e89694392fefe1f9d5ac02b419f1c9abe0906021`; `extract-check OK: 424 files identical to dist, 4 generated entries ignored`, `RELEASE_ZIPS_VERIFIED 0.7.0 (single ZIP)`. The plan of the release build, `--single --plan`, estimated 7,833,791,681 B (21,324 B below the real ZIP; 0.6.0 was 396 files and 6,348,672,857 B). Pixeldrain list https://pixeldrain.com/l/do52Ds8k, ZIP https://pixeldrain.com/u/9LNzBTSu (direct https://pixeldrain.com/api/file/9LNzBTSu?download), checksum https://pixeldrain.com/u/RwRbnjYp; GitHub release "ArenaMapPort 0.7.0" (tag `v0.7.0`, only asset the `.sha256`). Both DLLs `0.7.0+faf639dc21f58c5f1fedb756d2fafe3ed47d77c1`, VirusTotal 0 of 74 for each. The estimates and file counts in the bullets below are those of the plan stages (422 then 424 files); the cut is the figure above.

- **Files.** `make_release_zips.py --plan` and `--single --plan` on the staged dist of 2026-11-21 (HEAD `1ad18c3`; the plan then still labelled the files 0.6.0 and both staged DLLs carry 0.6.0 until the client and server are rebuilt at 0.7.0):
  **422 files in that initial plan** (+4 generated entries in the single ZIP), raw 7,867,157,355 B (7,502.7 MiB), estimated single ZIP **7,833,724,745 B** (7,470.8 MiB, about 7.3 GiB; 0.6.0 was 396 files and 6,348,672,857 B, 5.91 GiB; the estimate of
  0.6.0 undershot its real ZIP by 21,222 B, so the final figure comes at the cut). The multi-part plan (the packer's default mode, not the release form) reads core 242, equator 24, bay5 30, airpit 22, bowl 27, iceberg 28, autoservice 27, yard 22 (= 422;
  its per-part estimates sum to 7,833,732,488 B). The later Block overview adds two files: expected total **424**, Yard part **24**; final combined-build byte sizes and ZIP estimates must be regenerated. The single ZIP has no parts and records everything in `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json`.
- **Against 0.6.0 (+28 files after Block's overview).** Bowl +1 and Iceberg +1 (their grass bundles), Chop Shop +2 (the overview files `dynamicmaps/ArenaMapPort_AutoService/ArenaMapPort_AutoService.jsonc` and `Layers/Ground.svg`), Block +24 (a new part, its grass bundle and two overview files included);
  core 242, Equator 24, Bay5 30 and Air Pit 22 are unchanged in count.
- **Maps.** Seven: Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop and Block (`arena_yard`, display name "Yard" in the registry, "Block" in every player text and in the generated README.txt through `PROSE_NAMES`; player name "Arena: Block").
  24 bundle files in `bundles/`: 21 map bundles (scenes, NavMesh, preset for seven maps) and 3 grass bundles (`validate_distribution.py`: `DISTRIBUTION_OK 7 maps 21 bundles 3 grass bundles 7 sidecars encrypted`), 7 key files, 7 shader sidecars, 7 DynamicMaps overview packs.
  Per map: crowd on six (`CROWDLESS_MAP_KEYS` is Iceberg only), flares on Equator, Bay5, Bowl and Chop Shop (`FLARE_MAP_KEYS`; Air Pit, Iceberg and Block have none), overview on all seven, native water on Bay5 and Iceberg (`NATIVE_WATER_MAP_KEYS`), native grass on Bowl, Iceberg and Block
  (`NATIVE_GRASS_MAP_KEYS`).
- **Block's 24 files.** `bundles/arena_yard_{scenes,navmesh,preset,grass}.bundle` (4; scenes 1,428,190,220 B, NavMesh 130,752 B, preset 7,003 B, grass 11,874,752 B, all encrypted), `keys/arena_yard.json` (1), `acoustics/arena_yard/` (4: graph, bake and two room-tone WAVs), `gate-sounds/arena_yard/` (3),
  `spectators/arena_yard/spectator.json.gz` (1), `ai/yard.ai.json` (1), `loadscreens/arena_yard_1..5.jpg` (5), `material-shaders.arena_yard.json` (1), `db/arena_yard/base.json` (1), `banners/arena_yard.jpg` (1), and `dynamicmaps/ArenaMapPort_Yard/{ArenaMapPort_Yard.jsonc,Layers/Ground.svg}` (2). The initial plan without the overview was raw 1,456,865,763 B, estimated 1,453,841,977 B; the accepted overview adds 160,183 raw bytes, with compression to be recalculated at the cut.
  The two paragraphs of the same day above that call Yard pending (408 and 419 files, "21 files") are the state of the promotion day and are superseded by this list.
- **Grass bundles.** Bowl 18,913,724 B, Iceberg 12,233,656 B, Block 11,874,752 B (encrypted; the plain packs, 18,913,020 / 12,233,176 / 11,874,272 B, exist only under `work/build/grass/`). AMPB containers encrypted with each map's OWN content key: no new wrap, the three key files
  are not changed by them. The format and checks are described in the first paragraph at the top; the packer's rule label "grass bundle" exists for these three maps only. Developer keys of the grass (five per grass map: Grass, GrassDrawing, GrassArt, GrassUpload and, since 2026-11-22, GrassWind): README, FORGE and the package README.txt name none; the CHANGELOG and the release note name the grass-wind key, as older entries name developer keys.
- **Spectators.** The shared set stays at 135 PNGs and `spectator-audio/` at 91 files: Block adds one crowd graph (27 fans) and no texture, and the six older graphs keep their 0.6.0 content (measured by scratch staging; not compared byte for byte with the published ZIP). Six crowd graphs in all.
- **Keys.** Seven key files, `keys/<map_key>.json`, schema 2: the five older maps carry wraps for 0.6.1.0.48206 and 0.6.2.0.48473, Chop Shop and Block one wrap each, for 0.6.2.0.48473. `KEYS_BUILT_FOR` (pinned equal to `tools/bundle/key-sources.json`) stays 0.6.1.0.48206.
  `verify-keys` is recorded OK for Block on 0.6.1.0.48206 (test host), 0.6.2.0.48473 (build machine) and 0.6.2.0.48767 (a third machine; 21 of 21 key-file checks on 2026-11-22); NOT checked for Block on 0.6.2.0.48598 or 0.6.0.0.47752; the six older maps were checked for 0.6.0 on 0.6.1.0.48206, 0.6.2.0.48473,
  0.6.2.0.48598 and 0.6.2.0.48767, and the four maps of 0.4.0 on 0.6.0.0.47752. The generated README.txt states exactly these checks; a later check changes the sentence (`ENCRYPTION_TEXT`), README, FORGE, the release note and CHANGELOG together, with the pins.
  Block's content key was created on 2026-11-21 at its first stage; the off-VM backup of `work/release-keys` is confirmed by the user the same day. A key never leaves that folder.
- **Server and client data that changed since 0.6.0.** `db/arena_yard/base.json` and the server's six-entry official-text pack (the 0.6.0 server cannot be mixed with this ZIP), both DLLs (Block's registration; the rain repair; the grass renderer, its AMPB reader and its wind phase; the ambience-default revision 4; the DynamicMaps dual adapter), the overview files for Chop Shop and Block.
- **Generated README.txt.** Single-ZIP wording; `Included locations` names Block (through `PROSE_NAMES`); the crowd sentence lists six maps; the audio paragraph says that Block was looked at and listened to by the author as a whole on 2026-11-21 (the quoted sentence names no single item) and that its mix is the author's by ear;
  new paragraphs on the grass (a fourth encrypted file, on by default, measured cost about 0.13 to 0.27 ms per frame, the sway added at the author's request, the author's sentence "ja das Gras passt jetzt", extract the whole ZIP) and on the rain on the screen (host-run on Block and Equator only; the author's "Block passt, Regentropfen auch"); the gate paragraph adds Block's two gates; DynamicMaps includes all seven overviews in the mod's own folder,
  with native 1.3.0 coverage on the Block candidate and offline coverage of the retained 1.2.1 adapter for this update; the encryption paragraph states seven maps, the fourth grass bundle and the checks above. It names no developer key and no setting for grass or rain (README and FORGE name none either). The generated text says nothing about ArenaMode's support of Block beyond "up to ArenaMode, no match run from this project".
- **Not part of this contract.** No new public F12 setting (`CompactConfiguration.IsPublic` and `MapConfigVisibility.IsPlayerOption` unchanged: four public keys); the developer keys `Map (arena_yard)/LevelBorderWalls`, `Lighting (arena_yard)/RoofDistantShadows`, `MaterialFixes/YardShaderStandins`, the grass keys and
  `Lighting (<key>)/RainUnderRoofCheck` are developer-only; SPT 4.1.6 / EFT 0.16.9.5 unchanged; the Arena installation check, the map notices and the mode-plugin contracts (`ScoreMonitors`, `SpectatorCrowd`, `SpawnGates.GatesOpen`) unchanged. Not checked by the packer or here: the sizes of the final cut,
  the full Python suite on the exact tree, the DLL versions (`DLL_VERSIONS_OK` stays red until the client and server are rebuilt at 0.7.0), the host run of all seven maps (all done for the release build of 2026-11-22: see "Published 2026-11-22" above).

### Block overview and DynamicMaps 1.3 integration — 2026-11-21, later

The user's requested Block overview supersedes the earlier absence statements for Yard above.
Its location identity remains `arena_yard`, owned directory `ArenaMapPort_Yard`, player name Block.
Exactly its JSONC and Ground.svg join the existing twelve overview files. Full and DLL-only
staging, the strict distribution validator and scoped deploy selector include the pair; no file
is added to DynamicMaps' own directory. Source/artifact details: [yard-dynamicmaps.md](progress/yard-dynamicmaps.md).

Native acceptance on GPU-2 used candidate `8a1ec4e` with DynamicMaps 1.3.0: all seven owned
maps present, five Block player positions/headings matched, one combined overview, no MapPort
or DynamicMaps warning. The retained 1.2.1 path has offline coverage for the update, not a fresh
native 1.2.1 raid. A separate session later installed the parallel `0.7.0+1ad18c3` DLL; that
replacement is not the tested candidate. The combined 0.7.0 source merged the release texts and
version with this integration; its final build, plan and gates are recorded in
[releases/v0.7.0.md](releases/v0.7.0.md).

Addendum, 2026-11-22: the sentences above that say the staged DLLs are 0.6.0 or that `DLL_VERSIONS_OK` stays red describe the state before the version bump (`ca26292`); the staged DLLs are 0.7.0 builds and `DLL_VERSIONS_OK 0.7.0` passes. Measured on the merged tree of 22 November (before the release build): 424 distribution files, raw 7,867,323,170 B, estimated single ZIP 7,833,789,314 B (7.30 GiB; the cut of the release build is in the paragraph "Published 2026-11-22" above); the multi-part plan reads core 242, Equator 24, Bay5 30, Air Pit 22, Bowl 27, Iceberg 28, Chop Shop 27 and Yard 24 files (Yard part raw 1,457,025,946 B); `DISTRIBUTION_OK 7 maps 21 bundles 3 grass bundles 7 sidecars encrypted`.

## Release 1.0.0 contract - 2026-11-30 (nine maps, one whole ZIP; prepared 2026-11-30 and again 2026-12-03, published 2026-12-03)

Version 1.0.0 is the user's request of 2026-11-28 (Prison and Railway Station together as the complete 1.0.0; Custom, Shoreline and Woods left out); the texts say "the nine maps that ship" and never "every Arena map". The release is cut (2026-12-03 from build commit `481c018`, see "Files" below; a first cut of 2026-11-30 from `b0a7c8a` is superseded by the BEAQO time-of-day fix). **Published 2026-12-03 on the user's word ("go, veröffentlichen"):** Pixeldrain list https://pixeldrain.com/l/qZkNzwUj, ZIP https://pixeldrain.com/u/KJEH6YHv (direct https://pixeldrain.com/api/file/KJEH6YHv?download), checksum https://pixeldrain.com/u/5zCRBnwG; VirusTotal 0 malicious and 0 suspicious of 73 engines for both DLLs; tag `v1.0.0` on the publication commit; GitHub release https://github.com/maschine34675/ArenaMapPort/releases/tag/v1.0.0 with the note as its body and the `.sha256` as its only asset. The form is that of 0.7.0:
ONE whole ZIP on Pixeldrain plus its one-line `.sha256`, a GitHub release with the notes and the checksum file as its only asset, tag `v1.0.0` on the publication commit. The cut is
`python tools/release/make_release_zips.py --single --out work/releases/1.0.0/pixeldrain-<commit> --extract-check <empty scratch dir>` from a clean tree; the version comes from the two csproj files. The figures of the cut (ZIP size, SHA-256, build commit, file count) are in [releases/v1.0.0.md](releases/v1.0.0.md) and in the "Files" bullet below; the download links, the date and the VirusTotal lines are there as well since the publication. The byte sizes below other than the cut's own figures are the plan's estimates.

- **Files (measured, `make_release_zips.py --single --plan` and `--plan` on the staged dist of 2026-11-30, HEAD `a06769d` plus the uncommitted texts of the preparation).** **486 files** (+4 generated entries in the single ZIP: `README.txt`, the two `THIRD-PARTY-NOTICES.txt` and the manifest `parts/full.json`), raw 9,848,372,478 B (9,392.1 MiB), estimated single ZIP **9,804,398,763 B** (9,350.2 MiB, about **9.13 GiB**; 0.7.0 was 424 files and 7,833,813,005 B, 0.6.0 396 files and 6,348,672,857 B). The estimate moves with the generated README.txt (its text is part of the plan): `--single --plan` printed 9,804,396,364 B before the packer prose was edited for 1.0.0. The estimates of 0.6.0 and 0.7.0 undershot their real ZIPs by 21,222 B and 21,324 B. **The cut of 2026-11-30** (`work/releases/1.0.0/pixeldrain-b0a7c8a/maschine-ArenaMapPort-1.0.0.zip`, build commit `b0a7c8a`, staged dist raw 9,848,371,454 B after the last DLL rebuild, the plan's estimate 9,804,398,558 B): **9,804,422,650 B** (9.13 GiB), 486 files and 4 generated entries, SHA-256 `1234dcf3e9229d38fbd5fc30c7538b4583cddca331b4ba7b8d78773c8cc19e4d`; the estimate was 24,092 B low. **That cut is superseded. The cut of 2026-12-03** (`work/releases/1.0.0/pixeldrain-481c018/maschine-ArenaMapPort-1.0.0.zip`, build commit `481c018`; only the two DLLs and the generated README text differ, staged dist raw 9,848,371,966 B, the plan's estimate 9,804,398,918 B): **9,804,422,999 B** (9.13 GiB), 486 files and 4 generated entries, SHA-256 `8f38f429e1ad6526d1e54d09a899b755d4f52737ae051db3ae1c2674259ae36b`; the estimate was 24,081 B low. The multi-part plan (the packer's default mode, not the release form) reads core 242, equator 25, bay5 30, airpit 23, bowl 28, iceberg 29, autoservice 28, yard 25, prison 31, railwaystation 25 (= 486; its per-part estimates sum to 9,804,409,421 B). The single ZIP has no parts and records everything in `BepInEx/plugins/maschine-ArenaMapPort/parts/full.json`.
- **Against 0.7.0 (+62 files).** Prison 31 and Railway Station 25 are two new parts (56 files, Skybridge's area-light file among them); the six older maps that have area lights gain one file each (`arealights/<key>/arealights.json`: equator 24 -> 25, airpit 22 -> 23, bowl 27 -> 28, iceberg 28 -> 29, autoservice 27 -> 28, yard 24 -> 25: +6); core 242 and Bay5 30 are unchanged in count. Measured by comparing the CRC-32 of every file of the published 0.7.0 ZIP (`work/releases/0.7.0/pixeldrain-faf639d`) with `dist/`: **no file of 0.7.0 is missing from the dist** (nothing has to be deleted by hand when upgrading from 0.7.0), 62 are new, and exactly four files that exist in both differ: the two DLLs, `ai/yard.ai.json` and the server's `locales/map-descriptions.json` (nine entries now). **The 21 bundles of the seven older maps (scenes, NavMesh, preset), their three grass bundles, their seven key files and their seven `db/<key>/base.json` files are byte-identical to 0.7.0's by that CRC-32 comparison** (CRC-32 only, not SHA-256). Repeated on the release build's dist on 2026-11-30 with SHA-256 for the 21 map bundles, 3 grass bundles and 7 key files: 31 of 31 identical to the published 0.7.0 ZIP.
- **Maps.** Nine, in `ArenaMapRegistry.All` order: Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop, Block, Fort (`arena_prison`, display name "Prison" in the registry, "Fort" in every player text and in the generated README.txt through `PROSE_NAMES`; player name "Arena: Fort") and Skybridge (`arena_railwaystation`, display "RailwayStation", prose "Skybridge", player name "Arena: Skybridge"). Both names are confirmed by the author ("Namen passen", 2026-11-29).
  32 bundle files in `bundles/`: 27 map bundles (scenes, NavMesh, preset for nine maps) and 5 grass bundles (`validate_distribution.py` prints `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`; on the dist of 2026-11-30 and again on the release build's dist on 2026-12-03), 9 key files, 9 shader sidecars, 9 DynamicMaps overview packs (18 files).
  Per map: spectator crowd on six (`CROWDLESS_MAP_KEYS` = Iceberg, Prison, Railway Station), per-light flares on Equator, Bay5, Bowl, Chop Shop, Fort and Skybridge (`FLARE_MAP_KEYS`; Air Pit, Iceberg and Block have none), overview on all nine, native water on Bay5, Iceberg and Fort (`NATIVE_WATER_MAP_KEYS`), native grass on Bowl, Iceberg, Block, Fort and Skybridge (`NATIVE_GRASS_MAP_KEYS`), Arena area lights on seven (`AREALIGHT_MAP_KEYS`: all but Bay5 and Fort).
- **Fort's 31 files.** `bundles/arena_prison_{scenes,navmesh,preset,grass}.bundle` (4; scenes 1,098,438,710 B, NavMesh 304,335 B, preset 7,051 B, grass 13,027,316 B, all encrypted), `keys/arena_prison.json` (1), `material-shaders.arena_prison.json` (1), `acoustics/arena_prison/` (4: graph, bake and two room-tone WAVs), `gate-sounds/arena_prison/` (3: the manifest and two WAVs), `flares/arena_prison/` (3: `flares.json` and two textures), `water/arena_prison/` (5: `water.json` and four mip chains), `ai/prison.ai.json` (1), `loadscreens/arena_prison_1..5.jpg` (5), `db/arena_prison/base.json` (1), `banners/arena_prison.jpg` (1) and `dynamicmaps/ArenaMapPort_Prison/{ArenaMapPort_Prison.jsonc,Layers/Ground.svg}` (2); no spectator package.
- **Skybridge's 25 files.** `bundles/arena_railwaystation_{scenes,navmesh,preset,grass}.bundle` (4; scenes 832,662,502 B, NavMesh 117,192 B, preset 7,227 B, grass 11,346,564 B, all encrypted), `keys/arena_railwaystation.json` (1), `material-shaders.arena_railwaystation.json` (1), `acoustics/arena_railwaystation/` (3: graph, bake and one room-tone WAV), `gate-sounds/arena_railwaystation/` (2), `flares/arena_railwaystation/` (3), `arealights/arena_railwaystation/arealights.json` (1, 127,662 B), `ai/railwaystation.ai.json` (1), `loadscreens/arena_railwaystation_1..5.jpg` (5), `db/arena_railwaystation/base.json` (1), `banners/arena_railwaystation.jpg` (1) and `dynamicmaps/ArenaMapPort_RailwayStation/{ArenaMapPort_RailwayStation.jsonc,Layers/Ground.svg}` (2); no spectator package and no water.
- **Area-light data.** Seven plain JSON files, one per map, `arealights/<map_key>/arealights.json` under the client plugin folder: equator 1,932 B, airpit 31,772 B, bowl 22,923 B, iceberg 9,722 B, autoservice 22,254 B, yard 12,875 B, railwaystation 127,662 B (schema 1, Arena's area-light rows as the port builds them; plaintext like the flare data, not encrypted and not part of any key). Every Release client build, DllOnly included, stages them from ignored `work/extract/arealights/`; the packer requires them for the seven maps of `AREALIGHT_MAP_KEYS` (own part, rule `arealights/<key>/arealights.json`) and treats a file of any other map as unclassified. The flag `has_area_lights` of six released maps' sidecars changed; no bundle and no key file changed.
- **Grass bundles.** Five (Bowl 18,913,724 B, Iceberg 12,233,656 B, Block 11,874,752 B as in 0.7.0; Fort 13,027,316 B, Skybridge 11,346,564 B), AMPB containers encrypted with each map's OWN content key (no new wrap for the older three); the plain packs exist only under `work/build/grass/`. Developer keys of the grass: README, FORGE and the package README.txt name none.
- **Spectators.** The shared set stays at 135 PNGs and `spectator-audio/` at 91 files; Fort and Skybridge add no crowd. Six crowd graphs in all (the six older crowd maps' graphs are unchanged from 0.7.0 by the CRC-32 comparison above).
- **Keys.** Nine key files, `keys/<map_key>.json`, schema 2 (read from the staged files, 2026-11-30): Equator, Bay5, Air Pit, Bowl and Iceberg carry wraps for 0.6.1.0.48206 and 0.6.2.0.48473; Chop Shop, Block, Fort and Skybridge one wrap each, for 0.6.2.0.48473. `KEYS_BUILT_FOR` (pinned equal to `tools/bundle/key-sources.json`) stays 0.6.1.0.48206.
  `verify-keys` on record (progress records of 2026-11-29, read-only): the nine staged key files, 27 of 27, on Arena 0.6.2.0.48473 (the build VM), 0.6.1.0.48206 (the test host's share) and 0.6.2.0.48767 (a third machine); the generated README.txt states exactly these checks, the six maps of 0.6.0 also on 0.6.2.0.48598 (2026-11-13, not for Block, Fort and Skybridge), the four maps of 0.4.0 also on 0.6.0.0.47752 (not for Iceberg, Chop Shop, Block, Fort and Skybridge). **To be repeated on the release tree before the cut**; a different result changes `ENCRYPTION_TEXT`, README, FORGE, the release note and CHANGELOG together, with the pins.
  The two new content keys were created at the first staging (2026-11-28, night); the off-VM backup of `work/release-keys` is confirmed by the user ("Schlüssel sind gesichert", 2026-11-29). A key never leaves that folder.
- **Server and client data that changed since 0.7.0.** `db/arena_prison/base.json` and `db/arena_railwaystation/base.json`, the server's official-text pack (nine entries; the 0.7.0 server cannot be mixed with this ZIP), `ai/yard.ai.json`, both DLLs (the two registrations, the area lights, the emission ceilings, the final-audit fixes, the flare binding by position, the decal-teardown and mirrored-acoustic-volume fixes), the overview files for Fort and Skybridge, and the arealights files.
- **Generated README.txt.** Single-ZIP wording; `Included locations` names Fort and Skybridge (through `PROSE_NAMES`); the crowd sentence lists six maps and names Iceberg, Fort and Skybridge as crowdless; the audio paragraph carries the author's sentences of 2026-11-29 and 2026-11-30 for exactly what they name (ambient sounds, Fort's look by day and at night, Skybridge's lamp value 1.0, the names, the gate sounds' volume); new paragraphs on Fort and Skybridge (what is checked on the test host and what is not), on the area lights (per-map changes, the two deviations, the author's "ja ich denke die lichter passen alle", what was not checked), on the lamp brightness of Air Pit and Iceberg's two chandeliers, and on the log (false-alarm Warnings gone, one server line, developer switches ignored outside developer mode, the harmless `errors.log` lines of the game); the grass paragraph covers five maps and says where its cost was measured; the rain paragraph adds Fort; DynamicMaps names all nine overviews; an upgrade sentence for 0.7.0 (nothing to delete by hand, from the comparison above); the encryption paragraph states nine maps, the fifth-map grass bundle list and the checks above. It names no developer key, no setting for grass, rain or lights and no commit hash (pinned in `test_release_zips.py`), and says nothing about ArenaMode beyond "up to ArenaMode, no match run from this project" for Chop Shop, Block, Fort and Skybridge.
- **Not part of this contract.** No new public F12 setting (`CompactConfiguration.IsPublic` and `MapConfigVisibility.IsPlayerOption` unchanged: four public keys); SPT 4.1.6 / EFT 0.16.9.5 and the server's `~4.1.5` declaration unchanged; the Arena installation check, the map notices and the mode-plugin contracts (`ScoreMonitors`, `SpectatorCrowd`, `SpawnGates.GatesOpen`) unchanged. Not checked by the packer or here, and open until the cut: the sizes of the final cut, the full Python and .NET suites on the exact tree, the SHA-256 identity of the older maps' bundles and key files (CRC-32 only above), `DLL_VERSIONS_OK 1.0.0`, `verify-keys` on the release tree, the host run of all nine maps and the hideout on the release build, VirusTotal for both DLLs.

## Release 1.0.1 contract - 2026-12-17 (nine maps, one whole ZIP and a small update ZIP; prepared 2026-12-17, published 2026-12-18)

Version 1.0.1 is the user's request of 2026-12-17 ("ja, bau den fix als 1.0.1"): the indoor zone numbers of Fort, Iceberg, Bowl, Block and Chop Shop and the guard for the three building brain layers, plus the freeze fix of 12 December 2026 (commit `59da19a`: the indoor floor classification reads one depth snapshot instead of one GPU readback per sample; the first texts of 94c06c5 left it out and were corrected on 2026-12-17 afternoon) (records: [progress/indoor-cover-snapshot.md](progress/indoor-cover-snapshot.md), [progress/indoor-zone-ids.md](progress/indoor-zone-ids.md); note: [releases/v1.0.1.md](releases/v1.0.1.md)). The sentence is the word to build it, not a publication word. Later the same day the release checks found that four key files do not unlock on Arena 0.6.3.0.49246 and the lead added one wrap to each (the lead's decision, not a request of the user or the author; record [progress/arena-update-20261217.md](progress/arena-update-20261217.md)). The client DLL carries `IndoorFloorSmoothnessRepairs.cs` (the fix of 12 December), `IndoorZoneIdRepairs.cs`, `IndoorZoneIdModel.cs`, `BuildingLayerGuard.cs`, the install lines in `HarmonyPatches.cs` and `EnvironmentRepairs.cs`, and a comment-only change in `RainCoverRepairs.cs`; the server DLL changed only in its version number; nothing changed in Shared, Crypto, the extractors or the Unity project. The distribution is **the same 486 files as 1.0.0** (the "Release 1.0.0 contract" above: the same nine maps, 27 map bundles and 5 grass bundles, nine key files, 18 overview files, seven area-light files, `spectator-audio/` 91 files); **the two DLLs and four key files differ** (SHA-256 of all 486 staged files against the manifest of the published 1.0.0 ZIP, measured once on 2026-12-17 on the staged files with the DLLs of the first prepared build 8913dad: 480 identical, 6 differ, the client DLL, the server DLL and the key files of Air Pit, Iceberg, Block and Skybridge, none missing, none extra; the 27 map bundles, the 5 grass bundles and the key files of Equator, Bay5, Bowl, Chop Shop and Fort are byte-identical to 1.0.0's; to be REPEATED on the build commit before the cut, where the two DLLs change again; if any other file differs, every text that says so changes with it) (`maschine-ArenaMapPort.Client.dll` and `maschine-ArenaMapPort.Server.dll`, both `1.0.1+<build commit>`; the server DLL changed only in its version number). Nothing is added, removed or renamed: no new staged input, no new extractor run, no new build prerequisite, no change of `make_release_zips.py`'s file classification, the estimated single ZIP is that of 1.0.0 within the few bytes of the changed generated README.txt and the four larger key files (about 9.13 GiB), and the generated entries are the same four (`README.txt`, the two `THIRD-PARTY-NOTICES.txt`, `parts/full.json`; the manifest names the new build commit and the new DLL hashes). To be confirmed at the gates on the release tree (the byte comparison repeated on the build commit; the rest not done here): `validate_distribution.py` prints `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted` and every dist file other than the two DLLs is byte-identical to the 1.0.0 ZIP (SHA-256, not CRC-32). Keys: `keys/arena_airpit.json` 2,124 to 3,154 bytes, `arena_iceberg.json` 1,567 to 2,318, `arena_yard.json` (Block) 717 to 1,372 and `arena_railwaystation.json` (Skybridge) 825 to 1,578 carry one more wrap, for Arena 0.6.3.0.49246 (appended last; in all four files the 1.0.0 `wraps` list is an unchanged prefix of the new one and no other field differs); the wraps (`built_for`, in file order) are now Equator, Bay5 and Bowl 0.6.1.0.48206 and 0.6.2.0.48473, Air Pit and Iceberg 0.6.1.0.48206, 0.6.2.0.48473 and 0.6.3.0.49246, Chop Shop and Fort 0.6.2.0.48473, Block and Skybridge 0.6.2.0.48473 and 0.6.3.0.49246; the key files of Equator, Bay5, Bowl, Chop Shop and Fort are unchanged. No content key was created, rotated or changed and no bundle was re-encrypted. The wraps were made from the second key-source table `tools/bundle/key-sources.0.6.3.json` (tracked, not staged; `tools/bundle/key-sources.json` and `KEYS_BUILT_FOR` 0.6.1.0.48206 are unchanged). Checks of 2026-12-17, on the staged files before the release build and repeated on the build commit: `verify-keys` of the nine key files `VERIFY_KEYS 27 of 27` on Arena 0.6.1.0.48206, 0.6.2.0.48473 and one installation of 0.6.3.0.49246 (23 of 27 before the wraps, 5 of 9 on 0.6.3), `validate_distribution.py` `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`, and all 15 bundle files of the four maps opened through the shipped key files with that installation as the only key source. No game start or raid on 0.6.3. Upgrade from 1.0.0: extract the whole ZIP over the installation, nothing to delete; it replaces the two DLLs, the four key files and the manifest. No new public F12 setting (`CompactConfiguration.IsPublic` and `MapConfigVisibility.IsPlayerOption` unchanged: four public keys; the developer key `Map (<key>)/IndoorZoneIds` is not public and is named in no README, FORGE or package text); SPT 4.1.6 / EFT 0.16.9.5, the server's `~4.1.5` declaration, the Arena installation check, the map notices and the mode-plugin contracts unchanged. Generated README.txt: an upgrade line from 1.0.0, three paragraphs, "Shorter freeze after raid start (new in 1.0.1)", "Indoor zone numbers (new in 1.0.1)" and "Key files for Arena 0.6.3 (new in 1.0.1)", and the encrypted-bundles paragraph naming the builds the key files carry entries for and were checked on; no developer key and no commit hash.

**Release form (2026-12-18).** The user gave the publication word and chose the form (user, 2026-12-18, "dann bitte veröffentlichen. geht das dll-only oder sind auch die bundles neu gebaut?"; offered three forms, the user chose "Voll-ZIP + Update-ZIP (Recommended)"): the full ZIP above is unchanged (`maschine-ArenaMapPort-1.0.1.zip`, 9,804,427,406 bytes, SHA-256 `8d77a075e6192e620bdd8bfeea997f83d4db2a6d963884d8d5b3d39fec1be5ee`, 486 files and 4 generated entries, build commit `4a43e68`; the contract above holds; its "to be repeated" and "to be confirmed" items were done on the build commit on 2026-12-17 (see the record); it is on Pixeldrain), and beside it a small update ZIP, `maschine-ArenaMapPort-1.0.1-update-from-1.0.0.zip` (702,119 bytes, SHA-256 `6e8bc068b6c79b2767d840183a5cbd3ddbbd12a4e267512f5c664ea120dcafa8`, with a one-line `.sha256`), made by `tools/release/make_update_zip.py` (stdlib only, tests in `tools/tests/test_update_zip.py`; it imports the packer and changes nothing in it). It holds the 8 entries of the 1.0.1 ZIP that differ from the published 1.0.0 ZIP (paths as in the full ZIP): the key files of Air Pit, Iceberg, Block and Skybridge, the client DLL, the server DLL, and the generated `README.txt` and `parts/full.json`; the other 482 of the 490 entries are unchanged from 1.0.0 (the notices file is identical in both). It is only for a complete 1.0.0 installation (extracted over it, it gives byte for byte what the full ZIP extracts to; over anything else it gives a mixed or incomplete installation). Checked on the build machine: `UPDATE_ZIP_VERIFIED 1.0.1 from 1.0.0: 8 entries in the update, 482 entries unchanged from 1.0.0, 490 entries in 1.0.1`, the extraction check (the 1.0.0 ZIP, then the update over it, 490 files identical to the 1.0.1 ZIP), three byte-identical builds, PowerShell's `Expand-Archive -Force` and Windows' `tar.exe -xf` each giving eight identical files; not checked: an installation on a real SPT installation and a game start, other extractors. The update ZIP and its `.sha256` are assets of the GitHub release (not on Pixeldrain); the release has three assets: `maschine-ArenaMapPort-1.0.1.sha256` (the full ZIP's checksum file), the update ZIP and its `.sha256`. The package `README.txt` inside both ZIPs is the frozen text of the 1.0.1 build and does not mention the update ZIP (the full ZIP works for everybody). This is the first release since 0.2.1, which had a DLL-only ZIP, with a small package; here it is an update ZIP beside the full ZIP, because no bundle, data file or art file changed.
