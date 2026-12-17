# Arena 0.6.3.0.49246 (2026-12-17): four key files do not unlock, a second key-source table

Written 2026-12-17 on the branch `fix/arena-063-keys` (from `8913dad`). Everything about Arena below was read only: names, indices, sizes and dates,
the BuildSettings of `globalgamemanagers` and the `ConsistencyInfo` version. No hash, digest or byte of an Arena file is recorded here. The decisions
in the section "The lead's decisions" are the LEAD's; nothing says that the user or the author asked for, saw or approved them. Nobody ran a raid on
Arena 0.6.3 and the port was only checked against one installation of that build.

## How it was found

While the release gates of 1.0.1 ran on the build commit `8913dad` (2026-12-17, 15:46), `verify-keys` of the nine staged key files (byte-identical to
the published 1.0.0's) gave 23 of 27:

| Arena installation | Result |
|---|---|
| the build VM, Arena 0.6.2.0.48473 | 9 of 9 |
| GPU-2's share, Arena 0.6.1.0.48206 | 9 of 9 |
| `\\MASCHINE11\Battlestate Games\Escape from Tarkov Arena`, now Arena **0.6.3.0.49246** (on 2026-12-03 the same share held 0.6.2.0.48767 and all nine unlocked) | **5 of 9** |

On 0.6.3 the five that unlock are arena_equator, arena_bay5, arena_bowl, arena_autoservice and arena_prison. The four failures:

- arena_airpit: `SizeDiffers: 'EscapeFromTarkovArena_Data/sharedassets324.assets.resS' is 101924928 bytes, 958304 expected`
- arena_iceberg: `SizeDiffers: 'EscapeFromTarkovArena_Data/sharedassets256.assets.resS' is 9527296 bytes, 467380832 expected`
- arena_yard: `SizeDiffers: 'EscapeFromTarkovArena_Data/sharedassets72.assets.resS' is 576712224 bytes, 635475616 expected`
- arena_railwaystation: `ArenaFileUnreadable: the file does not exist`

The key files name raw resource streams by `sharedassets<N>` file number, and N is the scene's BuildSettings index; Arena 0.6.3 moved the indices.

## What changed in Arena 0.6.3 (survey of names, indices and sizes)

- BuildSettings holds 388 scenes in 0.6.2.0.48473 and 389 in 0.6.3.0.49246. ONE scene is inserted at index 135
  (`Arena_Woods_TeamFight_DesignStuff`); indices 0 to 134 are identical and every scene from 135 on is one higher. The `sharedassets<N>` files
  followed the scenes. Four further scenes after the insertion differ by name (index in 0.6.2, in 0.6.3 one higher): 179 `Arena_Yard_TDS` is
  `Arena_Yard_CheckPoint` (at 180), 180 and 181 likewise (`_DesignStuff`, `_Culling`, at 181 and 182), 228 `Arena_Yard_TDM_DesignStuff` is `EmptyScene` (at 229); none is a scene of a ported map.
- Three key-source files changed size (names and sizes only):

| Scene | 0.6.2 index | 0.6.2 size (B) | 0.6.3 index | 0.6.3 size (B) |
|---|---:|---:|---:|---:|
| `Arena_Yard` (`sharedassets72.assets.resS`) | 72 | 635,475,616 | 72 | 576,712,224 |
| `Arena_Yard_TeamFight` | 310 | 1,321,888 | 311 | 4,244,512 |
| `Arena_Sanatorium` | 256 | 467,380,832 | 257 | 480,061,552 |

Every other key-source file of the nine maps has the same size under its (possibly shifted) index. The sizes below are bytes of
`sharedassets<index>.assets.resS` (and `.resource` where named). Scenes without a raw stream are listed with an empty file list in the table and are
left out here unless they shifted (marked "no stream").

### Per map

| Map | Scene | 0.6.2 index | 0.6.2 size | 0.6.3 index | 0.6.3 size |
|---|---|---:|---:|---:|---:|
| arena_equator | Arena_Equator | 51 | 207,867,856 | 51 | 207,867,856 |
| | Arena_Equator_Lighting | 55 | 6,291,584 | 55 | 6,291,584 |
| | Arena_Equator_TeamFight_DesignStuff | 57 | 3,848,544 | 57 | 3,848,544 |
| arena_bay5 | Arena_Bay5_Background | 79 | 171,775,504 | 79 | 171,775,504 |
| | Arena_Bay5_DEPOT | 80 | 12,605,040 | 80 | 12,605,040 |
| | Arena_Bay5_HANGAR | 82 | 47,834,640 | 82 | 47,834,640 |
| | Arena_Bay5_Main (.resS, .resource) | 84 | 91,675,280 + 63,072 | 84 | 91,675,280 + 63,072 |
| | Arena_Bay5_WAREHOUSE | 86 | 2,651,504 | 86 | 2,651,504 |
| | Arena_Bay5_TeamFight_DesignStuff | 88 | 6,199,536 | 88 | 6,199,536 |
| | Arena_Bay5_TeamFight | 89 | 25,400,272 | 89 | 25,400,272 |
| arena_airpit | Arena_Airpit_TeamFight_DesignStuff (.resS, .resource) | 28 | 45,981,360 + 705,728 | 28 | 45,981,360 + 705,728 |
| | Arena_Airpit_TeamFight | 29 | 73,401,936 | 29 | 73,401,936 |
| | Arena_Airpit_Light | 37 | 13,256,528 | 37 | 13,256,528 |
| | Arena_Airpit_Main_hall | 38 | 374,673,520 | 38 | 374,673,520 |
| | Arena_Airpit_DesignStuff | 40 | 94,554,896 | 40 | 94,554,896 |
| | **Arena_AirPit_ShootOut** | **324** | 958,304 | **325** | 958,304 |
| | Arena_AirPit_ShootOut_Light (no stream) | 325 | | 326 | |
| arena_bowl | Arena_Bowl (.resS, .resource) | 41 | 578,163,152 + 5,433,376 | 41 | 578,163,152 + 5,433,376 |
| | Arena_Bowl_Light | 45 | 8,968,048 | 45 | 8,968,048 |
| | Arena_Bowl_Building | 46 | 68,040,704 | 46 | 68,040,704 |
| | Arena_Bowl_TeamFight | 47 | 56,761,008 | 47 | 56,761,008 |
| | Arena_Bowl_TeamFight_DesignStuff (.resS, .resource) | 48 | 25,881,520 + 31,488 | 48 | 25,881,520 + 31,488 |
| | Arena_Bowl_Grass | 95 | 11,185,040 | 95 | 11,185,040 |
| arena_iceberg | **Arena_Sanatorium** | **256** | 467,380,832 | **257** | **480,061,552** |
| | Arena_Sanatorium_DesignStuff (no stream) | 257 | | 258 | |
| | Arena_Sanatorium_Light | 258 | 91,702,864 | 259 | 91,702,864 |
| | Arena_Sanatorium_Grass (no stream) | 260 | | 261 | |
| | Arena_Sanatorium_CheckPoint | 375 | 79,072 | 376 | 79,072 |
| | Arena_Sanatorium_CheckPoint_DesignStuff | 376 | 1,307,264 | 377 | 1,307,264 |
| arena_autoservice | Arena_AutoService (.resS, .resource) | 62 | 458,749,216 + 2,036,672 | 62 | 458,749,216 + 2,036,672 |
| | Arena_AutoService_Light | 66 | 4,156,800 | 66 | 4,156,800 |
| | Arena_AutoService_TeamFight_DesignStuff (no stream) | 136 | | 137 | |
| arena_yard | **Arena_Yard** | 72 | 635,475,616 | 72 | **576,712,224** |
| | Arena_Yard_Light | 74 | 2,980,928 | 74 | 2,980,928 |
| | Arena_Yard_Grass (no stream) | 162 | | 163 | |
| | **Arena_Yard_TeamFight** | **310** | 1,321,888 | **311** | **4,244,512** |
| | Arena_Yard_TeamFight_DesignStuff (no stream) | 317 | | 318 | |
| arena_prison | Arena_Prison | 98 | 681,099,024 | 98 | 681,099,024 |
| | Arena_Prison_DesignStuff | 100 | 18,944 | 100 | 18,944 |
| | Arena_Prison_TeamFight | 102 | 855,744 | 102 | 855,744 |
| | Arena_Prison_TeamFight_DesignStuff | 103 | 690,320 | 103 | 690,320 |
| | Arena_Prison_Grass (no stream) | 226 | | 227 | |
| arena_railwaystation | Arena_Train_Light_TeamFight | 156 | 16,300,496 | 157 | 16,300,496 |
| | Arena_Train_TeamFight | 158 | 96,830,656 | 159 | 96,830,656 |
| | Arena_Train_TeamFight_DesignStuff | 159 | 453,024 | 160 | 453,024 |
| | Arena_Train | 161 | 232,232,400 | 162 | 232,232,400 |
| | Arena_Train_DesignStuff (no stream) / Arena_Train_Grass (no stream) | 155 / 192 | | 156 / 193 | |

Totals of the listed files per map on 0.6.3 (the cross-check of `tools/tests/test_key_sources_arena_063.py`): Air Pit 603,532,272 B in 7 files,
Iceberg 573,150,752 B in 4 (560,470,032 on 0.6.2), Yard 583,937,664 B in 3 (639,778,432 on 0.6.2), Railway Station 345,816,576 B in 4. The unchanged
maps list the same files and totals as before (Equator 3 files 218,007,984 B, Bay5 8 files 358,204,848, Bowl 8 files 754,464,336, Chop Shop 3 files
464,942,688, Fort 4 files 682,664,032).

### Why five key files still unlock and four do not

- Equator, Bay5, Bowl: nothing changed. Their scenes are all below index 135 with the same sizes.
- Chop Shop (arena_autoservice) and Fort (arena_prison): every sampled file is below index 135 with an equal size; only scenes WITHOUT a raw stream
  shifted. Their existing wraps list file names and sizes that still exist unchanged.
- Air Pit: index shift only (ShootOut 324 -> 325, same size), so the wrap's `sharedassets324.assets.resS` is another scene's file in 0.6.3.
- Railway Station: index shift only, all four files (156, 158, 159, 161 -> 157, 159, 160, 162, same sizes); the first listed file, `sharedassets156.assets.resS`,
  does not exist in 0.6.3 (the scene at 156 is now `Arena_Train_DesignStuff`, which has no stream), hence `ArenaFileUnreadable`.
- Iceberg: the shift plus the changed main file. Yard: changed main and TeamFight files plus the shift.

A wrap applies when every listed file exists with the listed size. The three Air Pit / Iceberg / Yard failures are `SizeDiffers` against whatever file
now sits under the old number (for Yard it is the same scene's main file, whose size changed), the Railway Station one is a missing file.

## The installation checked

MASCHINE11's Arena 0.6.3.0.49246 is complete by size against its own launcher manifest (15,366 entries, 0 missing, 0 size differences apart from the
manifest file itself, as on the VM). It is ONE installation; nothing is known about other 0.6.3 installations or later 0.6.3.x builds.

## What the real log of the author's PC says

A real client log on Arena 0.6.3 (the author's PC, release 1.0.0, 2026-12-17 10:32; `LogOutput-MASCHINE11-2026-12-17_10-32-06.log`, read on GPU-2's share):

- `[Arena] Escape from Tarkov: Arena 0.6.3.0.49246 at ... (registry; 15,365 files, 75.8 GB verified)`
- `Version 1.0.0 loaded. Maps: ... (all nine) ... Arena: found 0.6.3.0.49246.`
- `[Notice] availability: arena=verified, offered=9/9 [...], files=ok, server=not_needed`

No raid on a ported map was started in that session, so the log holds no `[BundleKeys]` line.

## What a player on 0.6.3 gets (READ FROM THE CODE, not run)

Only the three log lines above are from a real log. What follows is read from `ArenaMapPort.Crypto` (`KeyResolver`) and the client's notice code:

- The installation check passes and the menu offers all nine maps (as the real log shows).
- A raid on Air Pit, Iceberg, Block or Skybridge does not start; the log has one `[BundleKeys] key for '<map>' unavailable: ...` Error that names the Arena file.
- After the failed start the map notice is ref `KEY_UPDATED` for Air Pit, Iceberg and Block ("install the newest ArenaMapPort release": no release helps
  today) and ref `KEY_UNREADABLE` for Skybridge. The Skybridge ref is picked because its first listed file does not exist; that text speaks of a locked file
  or missing access, which is misleading advice there.
- The other five maps play as before.

## How the key machinery handles several Arena builds (read from the code)

- Every wrap of a key file carries its OWN file list (paths and sizes), sample parameters, `built_for`, salt, wrapped key and check value. One key file can
  hold wraps with different file lists. No format change and no client change is needed; a 1.0.0 client reads such a file too.
- The client (`KeyResolver.Resolve`) tries the wraps in file order. A wrap applies when every listed file exists with the listed size; the first applicable
  wrap whose check verifies wins. When some wrap applied but none verified the cause is `ContentDiffers`; otherwise the failure reported is the LAST wrap's.
  So the newest Arena build's wrap is appended last.
- `K_map` (the content key) never changes when a wrap is added, so no bundle changes: the encrypted bundles stay byte-identical, only `keys/<map_key>.json` changes.
- The tool's `keys` command (`keys --map-key K --key-store DIR --sources FILE --out KEYFILE --arena DIR|auto`) builds a wrap from the table's file list read
  from the given Arena installation (verified like a player's), appends it to the store entry's wrap list when it is new (`KeyStore.AddWrap`) and writes
  the key file from all current wraps of the store in insertion order (`KeyStore.ToKeyFile`). It never reads or writes a bundle.
- The wrap is a pure function of the map key, `K_map`, `built_for`, the sample parameters and the listed files with their digests (`KeyResolver.ComputeSalt`
  hashes the map key, `built_for`, block size, block count and every file path and size into the salt, and the wrap's key derives from the sampled bytes).
  `AddWrap` skips only a wrap whose salt, wrapped key and check equal an existing one. `built_for` is the Arena version string read from the installation's launcher manifest (`--built-for` exists only for the
  `--arena-unverified` test seam). So a new Arena VERSION STRING yields a new wrap even when the sampled bytes are the same, and a build whose version string and files the
  store already has a wrap for adds nothing.
- Evidence in the staged key files (names only): Equator, Bay5, Air Pit, Bowl and Iceberg carry two wraps (`built_for` 0.6.1.0.48206 and 0.6.2.0.48473)
  although those two builds' resource streams are the same; Chop Shop, Block, Fort and Skybridge, created on 0.6.2, carry one (0.6.2.0.48473). The earlier
  sentence in AGENTS.md ("a build with the same resource streams adds nothing") did not match that and is corrected in the same change.
- `tools/bundle/key-sources.json` has ONE index list per map (`arena_build` 0.6.1.0.48206; the indices are also those of the VM's 0.6.2.0.48473). It cannot
  describe 0.6.3 for four maps. Using it against a 0.6.3 installation, or a 0.6.3 table against a 0.6.2 installation, is wrong: the tool checks only that the
  listed files exist, so where they exist with other content it would build a wrap over another scene's files (it stops only where a file is missing, as for
  Railway Station).

## The lead's decisions (the LEAD's, not the user's)

1. A second, per-build table `tools/bundle/key-sources.0.6.3.json` (schema 2, the same `sample`, `arena_build` 0.6.3.0.49246). `tools/bundle/key-sources.json`
   is NOT edited: its pins, the extractors that read scene indices from it and the VM's staging all belong to the VM's Arena 0.6.2.
2. The new table lists ALL NINE maps (a complete description of that build), derived from the old table by scene NAME: the same scenes in the same
   order, each at its index in the 0.6.3 BuildSettings (the old index, or old index + 1 from 135 on), with the raw resource streams that exist there
   (`.assets.resS` before `.resource`).
3. New wraps only for the four maps whose key files fail on 0.6.3: arena_airpit, arena_iceberg, arena_yard, arena_railwaystation. The five other key
   files stay byte-identical to 1.0.0's (their existing wraps unlock on 0.6.3; a redundant wrap would only change five more files).
4. For Yard and Iceberg the wrap uses the map's FULL scene list on 0.6.3, the changed files included (the rule "the raw resource streams of the map's scenes").
5. The wraps are added with the tool's `keys` command against the 0.6.3 share, by the lead (it reads the key store). Never `stage`, never `--create-key`,
   never `rotate-key`.

## What this change adds (implementer, in the worktree)

- `tools/bundle/key-sources.0.6.3.json`: derived from `key-sources.json` by scene name and verified row by row against the 0.6.3 share. For every one of the
  56 rows (the nine maps' scenes) the scene name at the index was read with the project's own reader (`tools/extract/source_plan.read_build_scenes` on the
  share's `EscapeFromTarkovArena_Data`), the old index was checked against the VM's 0.6.2 BuildSettings, and the file list was taken from what exists
  there (`os.stat`, existence and size only). The result equals the lead's candidate except for the `note`. The generator and the mutation harness are
  scratch under the ignored `work/tmp/arena-063/impl/`.
- `tools/tests/test_key_sources_arena_063.py`: shape, the relation to the 0.6.2 table, the pinned sizes of the four maps, a guard that `key-sources.json`
  still says what it says, and a real-data test that needs `ARENAMAPPORT_ARENA_063_DATA` (the 0.6.3 installation's `EscapeFromTarkovArena_Data`).
- Nothing enumerates `tools/bundle/*.json`: every tool, extractor, validator, test and the client csproj (`ArenaMapPortKeySources`) names
  `key-sources.json` explicitly; the csproj property can be overridden with `-p:ArenaMapPortKeySources=<file>`.

## Procedure (the lead runs it; it needs the key store)

For K in arena_airpit, arena_iceberg, arena_yard, arena_railwaystation (PowerShell, UNC path):

```
tools\bundle\ArenaMapPort.BundleCrypt\bin\Release\net10.0\ArenaMapPort.BundleCrypt.exe keys --map-key K --key-store D:\ArenaMapPort\work\release-keys --sources D:\ArenaMapPort\tools\bundle\key-sources.0.6.3.json --out D:\ArenaMapPort\dist\BepInEx\plugins\maschine-ArenaMapPort\keys\K.json --arena "\\MASCHINE11\Battlestate Games\Escape from Tarkov Arena"
```

Then the same command a second time (expected: the wrap is present, nothing changes), then every dist file against the manifest of the published 1.0.0 ZIP
(expected: 480 identical, 6 differ = the two DLLs and the four key files), `verify-keys` of all nine key files on the three Arena builds (expected 27 of 27)
and `validate_distribution.py`.

## Results of the lead's steps

Run by the lead on 2026-12-17, 17:00 to 17:09, on the build VM; raw outputs under the ignored `work/tmp/arena-063/lead/` (`keys-run.txt`, `verify-keys-after.txt`,
`compare-after.txt`, `validate-distribution-after.txt`, `open-bundles-063.txt`). A safety copy of the key store (9 files) was made first. The tool's lines, quoted:

- `keys` of arena_airpit, pass 1 (17:00): `OK keys arena_airpit: new wrap for Arena 0.6.3.0.49246, 3 wrap(s) in the file (written) and 1 retired level-file wrap(s) kept in the store, 7 files, 6,906,912 of 603,532,272 B sampled, self-check unlocks with wrap 2, 161 ms, crypto: CNG`
- `keys` of arena_iceberg: `OK keys arena_iceberg: new wrap for Arena 0.6.3.0.49246, 3 wrap(s) in the file (written), 4 files, 3,224,800 of 573,150,752 B sampled, self-check unlocks with wrap 2, 96 ms, crypto: CNG`
- `keys` of arena_yard: `OK keys arena_yard: new wrap for Arena 0.6.3.0.49246, 2 wrap(s) in the file (written), 3 files, 3,145,728 of 583,937,664 B sampled, self-check unlocks with wrap 1, 98 ms, crypto: CNG`
- `keys` of arena_railwaystation: `OK keys arena_railwaystation: new wrap for Arena 0.6.3.0.49246, 2 wrap(s) in the file (written), 4 files, 3,598,752 of 345,816,576 B sampled, self-check unlocks with wrap 1, 112 ms, crypto: CNG`
- The repeat of the four commands (pass 2): four times `OK keys <map>: wrap present for Arena 0.6.3.0.49246, N wrap(s) in the file (unchanged)` (3, 3, 2, 2 wraps); every key file was byte-identical after pass 2 to after pass 1.
- Key file sizes before and after: arena_airpit.json 2,124 to 3,154 B, arena_iceberg.json 1,567 to 2,318, arena_yard.json 717 to 1,372, arena_railwaystation.json 825 to 1,578; the five others unchanged
  (arena_equator 1,373, arena_bay5 2,308, arena_bowl 2,302, arena_autoservice 720, arena_prison 811). The key store got four appended wraps; no content key was created, rotated or changed and no bundle was touched.
- Structure check against the key files inside the published 1.0.0 ZIP: in all nine files the old `wraps` list is an unchanged PREFIX of the new one and no other field differs. The wraps now (`built_for`, in file order): Equator, Bay5 and Bowl 0.6.1.0.48206, 0.6.2.0.48473;
  Air Pit and Iceberg 0.6.1.0.48206, 0.6.2.0.48473, 0.6.3.0.49246; Chop Shop and Fort 0.6.2.0.48473; Block and Skybridge 0.6.2.0.48473, 0.6.3.0.49246.
- Comparison of every dist file with the manifest of the published 1.0.0 ZIP (`compare-after.txt`, with the DLLs of the first prepared build `8913dad`): `identical 480 differ 6 only in 1.0.0 0 only in dist 0`, the six being the client DLL (1,588,224 to 1,593,856 B), the server DLL
  (197,632 B in both) and the four key files; `COMPARE_OK only the two DLLs and the four key files differ`. All 32 bundle files and the five other key files are identical. Repeated on the release build commit (the two DLLs change again).
- `verify-keys` of the nine key files (`verify-keys-after.txt`): `VERIFY_KEYS 27 of 27`: 9 of 9 on the build VM (Arena 0.6.2.0.48473), 9 of 9 on the test host's installation (0.6.1.0.48206), 9 of 9 on MASCHINE11's installation (0.6.3.0.49246). On 0.6.3 the four maps unlock with their new
  wrap (`arena_airpit: wrap 2 (built for 0.6.3.0.49246) unlocks the store's content key against Arena 0.6.3.0.49246`, arena_iceberg wrap 2, arena_yard wrap 1, arena_railwaystation wrap 1, counted from 0) and the five others with wrap 0, as before. Before the change the same run gave 23 of 27 (5 of 9 on 0.6.3).
- `validate_distribution.py` (17:05): exit 0, `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted` (also `DLL_VERSIONS_OK 1.0.1 ...`, `[validate_bundle_names] OK -- 27 bundle(s)`).
- The 15-bundle check (`open-bundles-063.txt`, 17:06 to 17:09): the player's path offline. With the key tool, the shipped key file and the Arena 0.6.3.0.49246 installation as the only key source (no key store), all 15 staged bundle files of the four maps
  (Air Pit 3, Iceberg 4, Block 4, Skybridge 4) authenticated their header, verified every chunk and decrypted to the expected format start (`UnityFS` for scenes, NavMesh and preset bundles, `AMGP` for the three grass bundles): `OPENED 15 of 15 bundles through the shipped key files on Arena 0.6.3.0.49246`.

## What is not verified

- No game start and no raid on Arena 0.6.3, and no raid of any ported map with the new key files on that build (every statement about what a player sees is read from the code; the key tool's check uses the same derivation code the client uses).
- Arena 0.6.2.0.48767 and 0.6.2.0.48598 are not at hand any more (the PC that held 0.6.2.0.48767 on 3 December now runs 0.6.3). 1.0.0's key files were checked on 0.6.2.0.48767 for 1.0.0; the new key files keep every 1.0.0 wrap unchanged as a prefix and were not run there again.
- Only ONE installation of Arena 0.6.3.0.49246 was checked. Whether later 0.6.3.x builds move the files again is unknown.
- The extractors and plans against 0.6.3. A survey of the tracked plans' records against the 0.6.3 BuildSettings found drift: airpit 2 of 13 records,
  autoservice 4 of 11, iceberg 12 of 12, prison 4 of 13, railwaystation 12 of 12, yard 9 of 13, bowl 0 of 13; several extractors also carry hard-coded
  `level<N>` literals. The build VM stays on Arena 0.6.2 and nothing is re-extracted from 0.6.3, so the accepted packages, the plans and
  `tools/bundle/key-sources.json` stay as they are.
- That a 1.0.0 client behaves as read from the code with a multi-build key file (the resolver is unit-tested; no host run).

## If the build VM's Arena is ever updated to 0.6.3

Pass `-p:ArenaMapPortKeySources=<repository>\tools\bundle\key-sources.0.6.3.json` to a client Release build WITHOUT DllOnly so the staging step uses that
table (and only then). Before that the installed-Arena tests (`tools/tests/test_*_scene_indices.py`, `KeySourcesTests`) and the extractors' scene indices
need their own update for the new build, because they pin 0.6.2's indices. A table is never used with another build's installation.

## Repeated on the release build `4a43e68`

The checks of the section "Results of the lead's steps" were repeated on the build commit of release 1.0.1, 2026-12-17, 17:38 to 17:54 (raw outputs under the ignored `work/tmp/release-101/b3/`; full record [release-preparation-20261217.md](release-preparation-20261217.md)):

- The staging step of the client Release build (which reads the key store) wrote the nine key files byte-identical to what the `keys` command had written at 17:00 (`KEY_FILES_UNCHANGED_BY_THE_BUILD (9 files)`); the wraps of the store come out in the same order.
- Every staged file against the manifest of the published 1.0.0 ZIP, now with the release build's DLLs: `identical 480 differ 6 only in 1.0.0 0 only in dist 0`, `COMPARE_OK only the two DLLs and the four key files differ`.
- `verify-keys`: `VERIFY_KEYS 27 of 27`, 9 of 9 each on Arena 0.6.2.0.48473 (the build VM), 0.6.1.0.48206 (the test host's installation) and 0.6.3.0.49246 (MASCHINE11's installation).
- `tools/tests/test_key_sources_arena_063.py` with `ARENAMAPPORT_ARENA_063_DATA` set to that installation: `Ran 15 tests in 1.437s`, `OK`.
- The client's own resolver: the xunit class `CryptoRealDataTests` with `ARENAMAPPORT_SECOND_ARENA` set to that installation (`KeyResolver.ResolveFile` over the staged key files): passed, `9 of 9 maps checked against 2 installation(s)`.
- The player's path through the tool: `OPENED 15 of 15 bundles through the shipped key files on Arena 0.6.3.0.49246`.
- `validate_distribution.py`: `DLL_VERSIONS_OK 1.0.1`, `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`.
- On the test host (Arena 0.6.1.0.48206) the nine maps loaded with these key files: Equator, Bay5, Air Pit, Bowl and Iceberg through their wraps built for 0.6.1.0.48206, Chop Shop, Block, Fort and Skybridge through their wraps built for 0.6.2.0.48473 (their sampled files are identical on 0.6.1). That run does not exercise the appended 0.6.3 wraps.

Still true: **no game start and no raid on Arena 0.6.3.0.49246** with these key files; the key tool and the client's resolver code ran against ONE installation. The user's off-VM backup of the key store predates the four appended wraps (the content keys are unchanged, so it still restores every key; the wraps can be re-made with the `keys` command); refreshing it is a user item.
