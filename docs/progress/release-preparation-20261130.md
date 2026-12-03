# Release 1.0.0 preparation - 2026-11-30

The first release with Fort (`arena_prison`) and Skybridge (`arena_railwaystation`), maps eight and nine: the nine maps that ship. This record holds what the
preparation of 2026-11-30 did after the final audit ([final-audit-20261130.md](final-audit-20261130.md)): the version and the texts, three builds with their
gates and host runs, the cut, and what is still open. **Nothing is published:** no VirusTotal scan, no upload, no tag, no merge, no push, no GitHub call;
0.7.0 stays the published release. Publication waits for the user's explicit word. (State of 30 November. 1.0.0 was published on 2026-12-03: see the
sections of that date at the end, "A fourth build", "Published" and "After the publication commit".)

**Whose word this step rests on.** User, 2026-11-30 (the last sentence of the message quoted in the audit record): "ansonsten würde ich sagen ist das ganze
release bereit". The LEAD takes it as the word to PREPARE 1.0.0 (umbrella S10, S11, S12 and the cut of S13); it is not the publication word, and nothing here
treats it as one. The number 1.0.0 is the user's (2026-11-28). The release form is that of 0.7.0: one whole ZIP on Pixeldrain with its `.sha256`, a GitHub
release with the note as its body and the checksum file as its only asset, tag `v1.0.0` on the publication commit.

## State in one table

**Superseded on 2026-12-03:** the build commit, the DLLs, the host run and the cut of this table were replaced by the build `481c018` (the BEAQO time-of-day fix, a host run in the default mode, a new cut); the state is the table of the last section, "2026-12-03 - A fourth build". The sections 1 to 9 stay as the record of 30 November.

| what | state |
|---|---|
| Build commit | `b0a7c8a` (`b0a7c8af1c6be871b1956b8dfc581c22094a5d66`), branch `feature/v1.0.0`: 17 commits after the tag `v0.7.0`, 16 ahead of `main` and none behind; `main` = `origin/main` = `3fc4202`, nothing pushed. Worktrees: this checkout and the other session's `D:/ArenaMapPort-HiredOpsBay5` (not touched) |
| DLLs | both `1.0.0+b0a7c8af1c6be871b1956b8dfc581c22094a5d66`; client 1,587,712 B, SHA-256 `669b4b4e4b9aac2e046a1e378c58fdeeb6651c2e2bef644e582daf88e9dbdba3`; server 197,632 B, SHA-256 `b4abce348e43a55c8f8dd6dc554bfeccc0a5f2f8e6cfd6dfa70e7682674758c9` |
| Staged dist | 486 files; 27 map bundles, 5 grass bundles and 9 key files, all 41 byte-identical across the three builds of the day; the 31 of the seven older maps byte-identical to the published 0.7.0 ZIP |
| Gates on the build commit | client Release build without DllOnly and server build clean; .NET 4,247 of 4,247; `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`; `PORT_VALIDATED` for both new maps; `VERIFY_KEYS 27 of 27` (three Arena builds); the DynamicMaps contract, mutant and deploy checks; the full Python suite: `Ran 4327 tests in 3696.899s`, `OK (skipped=92)` |
| Host run of the build commit | GPU-2, 15:51 to 16:10, developer mode on: nine plain raids, Fort and Skybridge with bots, the hideout, the developer test hold and score demo; 0 Warning and 0 Error lines of the mod |
| Cut | `work/releases/1.0.0/pixeldrain-b0a7c8a/maschine-ArenaMapPort-1.0.0.zip` (9,804,422,650 B, 9.13 GiB, 486 files and 4 generated entries), SHA-256 `1234dcf3e9229d38fbd5fc30c7538b4583cddca331b4ba7b8d78773c8cc19e4d`; extract-check and verify-only passed |
| Not done | VirusTotal scan, Pixeldrain upload, the links and dates of the release note, the publication commit, the merge into `main`, the tag, the push, the GitHub release: all on the user's explicit word |
| Not verified | any raid with developer mode off on a 1.0.0 build; see "What is not verified" |

## 1. Version and texts (commit `b30baec`, 13:58)

Version 1.0.0 in both csproj files, `Plugin.PluginVersion`, `ModMetadata` and the stale-control literal of `tools/tests/test_dll_versions.py`; `CHANGELOG.md`
("1.0.0 - unreleased"); the new `docs/releases/v1.0.0.md` with placeholders and a checklist comment at its top; `README.md`, `FORGE.md`,
`docs/dist-manifest.md` ("Release 1.0.0 contract"), `docs/MAP-RECIPE.md`; the package README.txt and `ENCRYPTION_TEXT` prose of
`tools/release/make_release_zips.py` with their pins (`tools/tests/test_release_zips.py`, `test_crowdless_maps.py`). The texts were written from the lead's
facts sheet (ignored `work/tmp/v1-release/facts.md`: the feature matrix of the nine maps, what changes on the seven released maps, the author's statements
with their scope, the wording rules) by a workflow of five writers, an integrator, a repair pass and a final check (reports under ignored
`work/tmp/v1-release/result/`). Wording rules kept: "the nine maps that ship"; no "copy protection"; no developer key and no commit hash in README, FORGE or
the package README.txt; "the author found ... fine" only for the quoted sentences of 2026-11-29 and 2026-11-30.

Packer plan on the staged dist (486 files; core 242, equator 25, bay5 30, airpit 23, bowl 28, iceberg 29, autoservice 28, yard 25, prison 31,
railwaystation 25): raw 9,848,371,454 B, estimated single ZIP 9,804,398,558 B (9.13 GiB) on the build commit; 0.7.0 was 424 files and
7,833,813,005 B.

## 2. First release build (`1.0.0+b30baec`) and what its host run found

- **Build and files (VM, 13:59 to 14:05).** Client Release build WITHOUT DllOnly: nine `OK stage arena_<map>: N bundles encrypted (0 written)` lines, key
  files unchanged; the SHA-256 list of the 41 staged bundle and key files is identical before and after the build. Comparison with the published 0.7.0 ZIP
  (`work/releases/0.7.0/pixeldrain-faf639d/maschine-ArenaMapPort-0.7.0.zip`, 428 entries): `compared bundles and key files of the seven older maps:
  identical 31, different 0, missing 0` (21 map bundles, 3 grass bundles, 7 key files). `verify-keys` for the nine staged key files on Arena 0.6.2.0.48473
  (this VM), 0.6.1.0.48206 (GPU-2's share) and 0.6.2.0.48767 (MASCHINE11): `VERIFY_KEYS 27 of 27` (nine key files on three builds).
- **Host run (GPU-2, 14:10 to 14:33, developer mode on, DynamicMaps 1.3.0).** Server: `14:09:39.583 [ArenaMapPort] 9 maps are available in location
  selection: ...`. Nine plain PMC raids without bots in one process (Block, Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop, Fort, Skybridge), each with the
  inventory's MAP tab opened once; Fort with bots with `Spawns/SpawnGateHold` and `Monitors/Demo = Cycle` set for the process only (`persist=false`, set back
  afterwards): `[Monitors] claimed by 'developer-demo' (handle 1, developer demo)` at 14:25:01 and `[SpawnGates] released (developer test hold, 30.1 s after
  the raid timer started)` at 14:25:57; Skybridge with bots; the hideout. Mod lines: 2 Info, 3,595 Debug, 0 Warning, 0 Error.
- **The finding.** In the Fort raid with bots the player was shot dead and the log holds no line of `EffectsControllerRepairs`; the camera dump lists
  FastBlur, BloodOnScreen, GrenadeFlashScreenEffect and EyeBurn on the game camera. The audit's demotion of four hit-overlay Warnings as "false alarms" was
  therefore wrong: the correction section of [final-audit-20261130.md](final-audit-20261130.md) has the evidence and the rule that follows from it. The
  full Python run that had been started on `b30baec` was stopped when the tree changed (no result).

## 3. Second build (`1.0.0+a6b93fe`, commit of 14:39): the hit-overlay Warnings restored

`EffectsControllerRepairs.cs` is again the file 0.7.0 shipped; `FalseAlarmLogSourcePinTests` pins that the four lines stay Warnings; README, FORGE, the
CHANGELOG, the release note and the package README text lost the sentence about a "false-alarm Warning at the first hit". Release build without DllOnly at
14:40 (nine stages, 0 written, the 41 hashes unchanged), .NET `Bestanden! Fehler: 0, erfolgreich: 4247`, `DLL_VERSIONS_OK 1.0.0`,
`DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`, `validate_bundle_names` OK for 27 bundles, `PORT_VALIDATED` for `arena_prison`
and `arena_railwaystation`, `UNITY_LOG_TESTS_OK 8 cases`, `DYNAMICMAPS_REAL_CONTRACTS_PASSED` (1.2.1 and 1.3.0 DLLs), `DYNAMICMAPS_SOURCE_MUTANTS_REJECTED`
(twelve), `DYNAMICMAPS_MAPPORT_VERIFIED`, `DYNAMICMAPS_DEPLOY_TESTS_PASSED 194 cases`.

Host run on GPU-2, 14:45 to 15:05 (EFT instance `6d29c5cc`, developer mode on): server `14:45:13.998 [ArenaMapPort] 9 maps are available in location
selection: ...`; the nine plain raids with the MAP tab opened once each (`MapSelectDropdown._mapDefs.Count` 20), Fort with bots (the player was shot dead:
no `EffectsControllerRepairs` line, as expected with the overlays present), Skybridge with bots (two requested pmcBEAR active and moving), the hideout.
Mod lines 2 Info, 3,585 Debug, 0 Warning, 0 Error; 0 DynamicMaps warnings; Unity Log 9 known lines, none naming the mod (4 LODGroup lines of Equator's
`refrigerator_drink`, 4 of the hideout's `light_CellPlafonds_holder`, 1 `Can not play a disabled audio source`). The developer test hold and the score
demo were NOT repeated on this build.

## 4. The player texts filled and reviewed; why there is a third build (commit `b0a7c8a`, 15:29)

README and FORGE still carried nine placeholders for the key check, the comparison with 0.7.0, the release build's host run and the default mode, and the
package README.txt said the audit's fixes "were not run on the test host at their commit". They were filled from sections 2 and 3, reviewed by three
read-only reviewers (facts against the evidence files, wording rules and consistency across the five texts, leftovers and pins) and corrected before the
commit:

- The package README attributed "the developer switches are ignored outside developer mode" to a host run with developer mode ON, which cannot show it. The
  texts now say that this rests on code review and unit tests and that no raid in the default mode was run with this release.
- "27 of 27" read as 27 per build; it is nine key files on each of three builds.
- FORGE's host-run sentence names the hideout as README's does and says "Fort's and Skybridge's look" instead of "Their look".
- The CHANGELOG's limitation ("not host-run at their commit") and three sentences of the release note say the same as README and FORGE.

The packer records `git rev-parse HEAD` as `source_commit` in the ZIP's manifest and requires a clean tree, and the package README.txt is generated from the
packer's own text. A cut from this commit with the DLLs of `a6b93fe` would have named two commits. So both DLLs were rebuilt from `b0a7c8a` (it differs from
`a6b93fe` in texts only: README, FORGE, CHANGELOG, the release note and one sentence of the packer prose; no file that is compiled into a DLL) and the gates
and the host run were repeated on that build, with the developer test hold and the score demo included, so that every clause of the committed sentences is
true of the build that ships.

## 5. The release build `1.0.0+b0a7c8a`: gates (VM, 15:29 to 15:47)

| gate | result |
|---|---|
| Client Release build without DllOnly (15:29) | 0 warnings, 0 errors; nine `OK stage ... (0 written)`, every key file `(unchanged)` |
| Server Release build | 0 warnings, 0 errors |
| DLL identity | both DLLs carry `1.0.0+b0a7c8af1c6be871b1956b8dfc581c22094a5d66`; sizes and hashes in the table above; the hashes on GPU-2's disk are the same |
| Staged bundles and keys | SHA-256 list of the 41 files identical to the lists of the two earlier builds of the day |
| .NET | `Bestanden! Fehler: 0, erfolgreich: 4247, übersprungen: 0, gesamt: 4247` (24 s) |
| Text pins (before the commit, read live, not saved) | `tools.tests.test_release_zips`, `test_changelog`, `test_crowdless_maps`, `test_dll_versions`, `test_new_map_checklist`: `Ran 248 tests`, `OK` |
| `validate_distribution.py` (about 15:33, read live; run again at 17:53 on the same dist with the output saved) | `DLL_VERSIONS_OK 1.0.0 client/server source, project and staged binaries`; the descriptor check (14 descriptors); `validate_bundle_names` OK for 27 bundles; six `SPECTATOR_PACKAGE_OK`; `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted` |
| `git diff --check` | clean on the build commit's tree and on the records diff |
| `validate_port.py --distribution` | `PORT_VALIDATED` for `arena_prison` (NavMesh 8,031 triangles, scenes bundle 1,098,405,078 B) and `arena_railwaystation` (3,689; 832,636,966 B) |
| `test_unity_log_scan.ps1` | `UNITY_LOG_TESTS_OK 8 cases` |
| Comparison with the 0.7.0 ZIP | `identical 31, different 0, missing 0` |
| `verify-keys` (15:37) | `VERIFY_KEYS 27 of 27`: nine key files on Arena 0.6.2.0.48473, 0.6.1.0.48206 and 0.6.2.0.48767 |
| `tools/verify-dynamicmaps.ps1` | 34 of 34 xunit cases, `DYNAMICMAPS_REAL_CONTRACTS_PASSED` (the DynamicMaps 1.2.1 DLL, SHA-256 `C41507EB1EDB6D6C8101314FEDF9EB52C874C980E757CBC8348F084D2231B1B8`, and the 1.3.0 DLL, `87878B34A7BB4D50DCF05DAA6CD9A93A27543B0C26AA38FA213C40053A6DB19B`), `DYNAMICMAPS_SOURCE_MUTANTS_REJECTED` (twelve), `DYNAMICMAPS_MAPPORT_VERIFIED` |
| `test_dynamicmaps_deploy.ps1` | `DYNAMICMAPS_DEPLOY_TESTS_PASSED 194 cases` |
| Full Python suite | `Ran 4327 tests in 3696.899s`, `OK (skipped=92)`, unittest exit 0, on the frozen commit: HEAD `b0a7c8a` at the start (16:43:06) and at the end (17:45:09), tree clean; the cut ran beside its first three minutes. A first run (15:44:46 to 16:42:38, HEAD `b0a7c8a`, beside the host run) has no result: the lead's capture kept only the last 40 lines of the combined output, and the summary line is not among them (subprocess output is flushed after it) |

## 6. The release build on the test host (GPU-2, 15:51 to 16:10)

Deploy: dry run `486 file(s) ... 0 new, 2 to overwrite, 484 already identical`, deploy with `-Confirm` at 15:47; `gpu-run deploy-wait --server --game`:
`2 file(s) identical on the host after 150.6 s · server stopped · game restarted · build 17/17 identical`. EFT instance `5bbab187` (started 15:51:09),
`VM build = host disk = loaded` for all 17 `maschine-*` plugins; no other session on the host. Developer mode on (the host's configuration folder is shared
with the author's PC; the lead does not switch it). DynamicMaps 1.3.0.

- **Start.** Server: `15:50:46.698 [ArenaMapPort] 9 maps are available in location selection: Arena: Equator, Arena: Bay 5, Arena: Air Pit, Arena: Bowl,
  Arena: Iceberg, Arena: Chop Shop, Arena: Block, Arena: Fort, Arena: Skybridge` (the one line; no warning line of the server names the mod). Client:
  `15:51:06.834 [Arena] Escape from Tarkov: Arena 0.6.1.0.48206 ... (registry; 15,351 files, 76.1 GB verified)` and `15:51:08.193 Version 1.0.0 loaded. Maps:
  ... Developer mode enabled; diagnostics use Debug logging.`
- **Nine plain PMC raids without bots in one process**, each loaded through the normal selection flow, the inventory's MAP tab opened once, left through an
  exit: `[NavMesh] added navmesh` for Block 15:52:20, Equator 15:54:03, Bay5 15:55:30, Air Pit 15:56:55, Bowl 15:58:20, Iceberg 15:59:46, Chop Shop
  16:01:14, Fort 16:02:40, Skybridge 16:04:09 (vertex and triangle counts as built). All nine overviews drew with the player arrow, eight with an exit
  marker in view (stills `y-map-*` and `contact-sheet-b0a7c8a.jpg` under ignored `analysis/screenshots/release-100-20261130/`);
  `MapSelectDropdown._mapDefs.Count` 20; `[DynamicMaps] Optional owned map loader installed (1.3 catalogue)`.
- **Fort with bots, the developer tools in developer mode** (`Spawns/SpawnGateHold = true`, `Monitors/Demo = Cycle`, both `persist=false` and set back
  after the raid): `16:05:44.516 [Monitors] claimed by 'developer-demo' (handle 1, developer demo)`; `16:05:55.091 [SpawnGates] navmesh probe: every probed
  gate sealed (2 probed)`; `16:06:38.400 [GateSounds] released 2 part(s): 2 sound row(s), 1 playing, 1 out of reach or without a free source, 0 failed`;
  `16:06:39.441 [SpawnGates] released (developer test hold, 30.1 s after the raid timer started): ... 2 carver(s) removed, drove 2 part(s) to the open pose
  in 1.1 s (scale 0.50)`; `16:06:39.942 ... every probed gate open (2 probed)`. One scav was alive and walked at least 28.4 m in a 12 s observation; two
  requested pmcBEAR did not appear within about 40 s (not diagnosed; the spawn hook is best effort, and on the 14:45 run the player was shot dead on this
  map).
- **Skybridge with bots:** four PMCs followed for 12 s walked at least 25.7 to 46.2 m each (two pmcBEAR, two pmcUSEC; layers PatrolAssault, PatrolFollower
  and for two of them SAIN's combat layer), a fifth bot joined during the window.
- **The hideout:** its screen was reached 8.6 s after the click and left again.
- **End state:** EFT at the main menu, the lead's control lease released, no other session on the host; the two test values had been set for the process
  only and were set back (the configuration file never held them).
- **Log of the whole process.** Mod lines: 2 Info (the two above), 3,512 Debug, 0 Warning, 0 Error. No Warning or Error line of any source names
  ArenaMapPort; 0 DynamicMaps warning lines. Unity Log: 21 Warning lines: the 4 LODGroup lines of Equator's `refrigerator_drink`, the 4 of the hideout's
  `light_CellPlafonds_holder`, 1 `Can not play a disabled audio source`, and 12 lines of the known "referenced script on this Behaviour (Game Object
  'extractor_smoke' / '<null>') is missing" family at 16:08:40 in the Skybridge raid with bots, beside the creation of a bot (recorded before in
  railwaystation-release.md and spawn-rows-and-pocket-exits.md: not the mod's objects, origin not established; the two earlier runs of the day did not
  show it). Other sources at Warning: 3 FixPluginTypesSerialization and 4 HarmonyX lines about other mods' patches.
- **Per feature, from the same log:** area lights built and released on the seven maps (`rows/built` Equator 2/2 with follow 2, Air Pit 39/39, Bowl 30/30,
  Iceberg 11/11, Chop Shop 29/29 with follow 12, Block 15/15, Skybridge 160/159 with dead 1; eight builds, eight
  `leftovers=0 cleanupFailures=0 keywords=restored`); grass built seven times on the five grass maps with seven `[GrassWind]` arm and release pairs; flares
  on the six flare maps (Fort `boundOriginals=94 repeatedPath=47 unboundRepeated=0`, every other map `repeatedPath=0`); Air Pit
  `cap=2.60 ... 4 capped (largest original 3.62 ... -> 2.60)`; Iceberg `local cap 'SpawnChandeliers' 2.60: objects=2/2 renderers=8 slots=8 lowered=8`;
  mirrored acoustic volumes Iceberg 10, Fort 2; Block's 104 and Fort's 9 border walls; every decal teardown line with `0 command buffer(s) already released
  by EFT, 0 failed`; 22 `[Exfil] authored exit` lines.

The sentences of README, FORGE, the CHANGELOG and the package README about "the release build's host run" describe exactly this run.

## 7. The cut

`python tools/release/make_release_zips.py --single --out work/releases/1.0.0/pixeldrain-b0a7c8a --extract-check <empty scratch dir>` from the clean tree at
`b0a7c8a` (16:43:16 to 16:45:44; log `work/releases/1.0.0-make-b0a7c8a.log`, ignored):

- `writing single ZIP (full): 486 files, 9,848,371,454 raw bytes`
- `maschine-ArenaMapPort-1.0.0.zip  9,804,422,650 B  1234dcf3e9229d38fbd5fc30c7538b4583cddca331b4ba7b8d78773c8cc19e4d` (9.13 GiB; 0.7.0 was
  7,833,813,005 B and 424 files; the plan's estimate of 9,804,398,558 B was 24,092 B low, as those of 0.6.0 and 0.7.0 were by 21,222 B and 21,324 B)
- `wrote ...\maschine-ArenaMapPort-1.0.0.sha256` (one line: the hash and the file name)
- `verified single ZIP: maschine-ArenaMapPort-1.0.0.zip`, `extract-check OK: 486 files identical to dist, 4 generated entries ignored`, `RELEASE_ZIPS_BUILT`
- then `--verify-only work/releases/1.0.0/pixeldrain-b0a7c8a` (without `--single`): `RELEASE_ZIPS_VERIFIED 1.0.0 (single ZIP)` at 16:46:10.

The ZIP has 490 entries: the 486 dist files and the four generated ones (`README.txt`, two `THIRD-PARTY-NOTICES.txt`, the manifest `parts/full.json`). Its
manifest names `source_commit` `b0a7c8af1c6be871b1956b8dfc581c22094a5d66`, the commit both DLL versions name, and the generated README.txt carries the
reviewed sentence about the default mode. The extract check compares every dist file with its ZIP entry, the two DLLs among them, so the ZIP holds the
host-run DLLs. The extract-check scratch copy (9.2 GB) was removed afterwards. The cut ran during the first three minutes of
the second full Python run (it only reads `dist/`).

## 8. What is not verified

- **No raid with developer mode off on any 1.0.0 build.** The newest player-mode host evidence is from 2026-10-10 (raids) and 2026-10-21 (a startup log,
  client 0.3.0). That developer tools and comparison switches stay off outside developer mode, and that a clean start logs nothing at Warning, rests on the
  audit's code reading, truth tables and source pins. Offered to the user: the lead deploys the release build to `D:\SPT41vanilla` (own configuration,
  developer mode off) once the user agrees, the user plays one raid, the lead reads the log. No answer yet.
- **No bot raid on the seven older maps with the release build** (only Fort and Skybridge had bots; all nine maps ran with bots in one process on a
  development build on 2026-11-29). No fight, no night, no rain on the release build.
- No ArenaMode match from this project on Chop Shop, Block, Fort or Skybridge; Fika; DynamicMaps 1.2.1 in game since the loader changed; the minimap and
  peek views; a pack chosen by hand.
- The emission re-seed's move branch on a host; the area lights through a scope beyond the fade distance (a known deviation), Arena's own picture.
- Single sounds by ear on Fort and Skybridge; the gate sounds beyond the author's sentence about their volume.
- Everything the "Not checked" lists of [prison-release.md](prison-release.md), [railwaystation-release.md](railwaystation-release.md),
  [native-arealights.md](native-arealights.md) and the audit record name.
- EFT's own `errors.log` gets about ten harmless lines per raid on a ported map (the release note says so); it was read once on 2026-11-30 and not again for
  this build.
- The shared developer configuration on GPU-2 holds `Audio diagnostics/NoiseProbe = Capture` (a developer tool, honoured only in developer mode; reported to
  the user, not changed by the lead).

## 9. Open, in this order, only on the user's explicit word

1. `tools/release/scan_virustotal.py` for both DLLs (the hashes above), the result lines into the release note.
2. `tools/release/upload_pixeldrain.py` (dry run first), then the upload of the ZIP and its `.sha256`; the list, page, direct and checksum links.
3. The release note's remaining placeholders (grep `<[a-z-]+>`: `<release-date>`, the four Pixeldrain links, the five scan fields), its checklist comment
   removed; the CHANGELOG heading "1.0.0 - unreleased" gets its date; the contract paragraph of `docs/dist-manifest.md` (its "NOT scanned, uploaded, tagged
   or pushed" sentence and its `TBD-AT-PUBLICATION` mention) is rewritten; AGENTS.md, HANDOFF.md and this record ("After the publication commit").
4. The publication commit, the fast-forward of `main`, tag `v1.0.0` on the publication commit, the push, the GitHub release with the note as its body and
   the `.sha256` as its only asset.

The commands and their lessons are in [PLAN-1.0.0.md](../PLAN-1.0.0.md) section 5, items 9 to 14 (`scan_virustotal.py --version 1.0.0`;
`upload_pixeldrain.py` with its dry run first; the Git steps). Before the upload the packer's `--verify-only` is run once more on the cut folder. The tag goes
on the PUBLICATION commit, while the ZIP's manifest and both DLLs name the build commit `b0a7c8a` and the note says "Built from commit `b0a7c8a`": that is
the form of 0.7.0 (build `faf639d`, tag on the publication commit) and is not a mismatch to repair. After the cut no commit may change a compiled file or
the packer's text without a new build. Clean-up of branches is a separate question to the user.

User items after that: the Forge entry, ArenaMode's entries for Fort and Skybridge and its whitelist pin, the stale body of the v0.5.0 GitHub release.

**If the author plays a default-mode raid before publication,** five texts change together: README, FORGE, the CHANGELOG's limitation, the release note's
mode bullet and the package README sentence ("no raid in the default mode was run with this release"). The last one is the packer's text and is inside the
ZIP, so it means a new build commit, the gates, a host run and a new cut (section 4). A Warning or Error found in that raid is a code change with the
same consequence. Restarting the server of `D:\SPT41vanilla` is the user's job.

## 2026-12-03 - A fourth build: the BEAQO time-of-day fix and a host run in the default mode

**The cut of `b0a7c8a` described above is superseded.** User, 2026-12-03: "ich habe jetzt mal die konfigurationsdateien von ArenaMapPort gelöscht, führe gerne
einen tests ohne entwicklermodus durch. außerdem müsste der branch noch für 1.0.0 gemerged werden: fix/beaqo-time-guard". The lead reads the message as the answer to the offer
of a raid without developer mode (the host's `BepInEx/config` held no `com.maschine.ArenaMapPort*.cfg` when the lead looked; where the author deleted the
files is not stated, and the folder is shared with the author's PC as recorded on 30 November) and as the release placement of the other session's fix.
It is not the publication word. **Nothing is published:** no scan, no upload, no tag, no merge into `main`, no push.

### State in one table

| what | state |
|---|---|
| Build commit | `481c018` (`481c0187ce4661ee1d4e83b4f6306e8f6c89cbc1`), branch `feature/v1.0.0`: `f240c5f` (the records above), `7b1f36f` (the fix, fast-forwarded from `fix/beaqo-time-guard`), `481c018` (the texts); 20 commits after the tag `v0.7.0`, 19 ahead of `main` (`3fc4202` = `origin/main`), none behind. Worktrees of other sessions, not touched: `D:/ArenaMapPort-BeaqoTimeGuard`, `D:/ArenaMapPort-HiredOpsBay5` |
| DLLs | both `1.0.0+481c0187ce4661ee1d4e83b4f6306e8f6c89cbc1`; client 1,588,224 B, SHA-256 `ae47b709e3ed2e53058741166e7c072e9e48eedf1c6863aedf977215e9697e93`; server 197,632 B, SHA-256 `3c559f62322de33dfd946d453a12031f3f09de4c94d4168bf8996576dde704f7` |
| Staged dist | 486 files; the 41 bundle and key files byte-identical to the staging of `b0a7c8a`, the 31 of the seven older maps byte-identical to the published 0.7.0 ZIP |
| Gates on the build commit | client Release build without DllOnly and server build clean; .NET 4,268 of 4,268; `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`; `PORT_VALIDATED` for both new maps; `VERIFY_KEYS 27 of 27`; the DynamicMaps contract, mutant and deploy checks; `git diff --check` clean; the full Python suite: `Ran 4327 tests in 3743.107s`, `OK (skipped=92)` |
| Host run of the build commit | GPU-2, 16:06 to 16:33, **default mode** (developer mode off): nine plain raids, Fort once and Skybridge twice with bots, the hideout; 2 Info, 2,822 Debug, 0 Warning and 0 Error lines of the mod |
| Cut | `work/releases/1.0.0/pixeldrain-481c018/maschine-ArenaMapPort-1.0.0.zip` (9,804,422,999 B, 9.13 GiB, 486 files and 4 generated entries), SHA-256 `8f38f429e1ad6526d1e54d09a899b755d4f52737ae051db3ae1c2674259ae36b`; extract-check and verify-only passed. The cut of `b0a7c8a` (`work/releases/1.0.0/pixeldrain-b0a7c8a`) stays on disk and is NOT the release |
| Not done | VirusTotal scan, Pixeldrain upload, the links and dates of the release note, the publication commit, the merge into `main`, the tag, the push, the GitHub release: all on the user's explicit word |

### The first look at the default mode (the old build `1.0.0+b0a7c8a`, 15:35 to 15:38)

Before anything was changed, the game was started on GPU-2 as the author had left it: no `com.maschine.ArenaMapPort*.cfg` in the host's `BepInEx/config`.
`uibridge_config` listed four settings (`Appearance/NaturalEquatorNight = false`, `General/ArenaInstallPath` empty, `General/DeveloperMode = false`,
`General/ShowMapNotices = true`); the plugin wrote a new `com.maschine.ArenaMapPort.cfg` (1,560 B) and no developer archive. Startup: `15:35:41.450 [Arena]
Escape from Tarkov: Arena 0.6.1.0.48206 ... verified)` and `15:35:42.764 Version 1.0.0 loaded. Maps: ... Arena: found 0.6.1.0.48206.` (no "Developer mode
enabled" clause). One plain Block raid: 2 Info and 354 Debug lines of the mod, no Warning, no Unity Log warning, no developer camera dump (11 in the
developer-mode run of 30 November), no `[NoiseProbe]` line, the overview drawn, and no log line after F7, F8 and F10 were pressed. Log copy
`work/tmp/v1-release2/host/pm-smoke-b0a7c8a.log` (ignored).

### The fix and the texts

- `fix/beaqo-time-guard` (`7b1f36f`, written in another session; record [beaqo-time-guard.md](beaqo-time-guard.md)) was one commit on top of `f240c5f` and
  was fast-forwarded: `TimeOfDayRepairs.PrefixPatch()` orders this mod's `InitWeather` prefix after BEAQO's copy of it (`after`, `Priority.Last`), and the
  server-time branch drops a foreign start time. Unit-tested (21 new cases, six hand mutants); **not run in the game with BEAQO installed** (BEAQO is not on
  GPU-2). .NET on the merged tree in the main checkout: 4,268 of 4,268, none skipped.
- The texts of the build commit `481c018`: the fix in the CHANGELOG ("Fixed"), the release note, README, FORGE and the package README text; the sentences
  about the release build's host run rewritten for a run in the default mode; the second overlap with BEAQO (both mods transpile the muzzle-flare mask; by
  reading the sources the copy that patches second would log one Warning; not seen in a log) as a known limitation in the CHANGELOG and the release note,
  unchanged in code (the rule of 30 November: a claim about what a player's log contains is checked against a real log before it becomes a change).
- Reviewed before the commit by four read-only reviewers (the fix's code against the EFT decompile and the real host logs, its tests, text facts,
  consistency). No code defect: `InitWeather` has this mod's prefix as its only patch on the test host, so running last changes nothing there, and without
  BEAQO the drop finds nothing. Corrected in the texts: the mod has FOUR diagnostic hotkeys (F7 to F10; the smoke had pressed three), "every host run from
  10 October" was false (the raids of 10 October were player-mode raids), "a fresh configuration" (the smoke run had already recreated the file with
  defaults), the unhedged Warning sentence, and README's "drops its noon entry" (Equator overwrites instead).

### Gates on `481c018` (VM, 15:49 to 16:03; the Python suite 16:03 to 17:06)

| gate | result |
|---|---|
| Client Release build without DllOnly | 0 warnings, 0 errors; nine `OK stage ... (0 written)` |
| Server Release build | 0 warnings, 0 errors |
| DLL identity | both DLLs carry `1.0.0+481c0187ce4661ee1d4e83b4f6306e8f6c89cbc1`; the hashes on GPU-2's disk are the ones in the table |
| Staged bundles and keys | the SHA-256 list of the 41 files is identical to the list of the `b0a7c8a` staging |
| .NET | `Bestanden! Fehler: 0, erfolgreich: 4268, übersprungen: 0, gesamt: 4268` |
| Text pins (before the commit) | the five modules of section 5 above: `Ran 248 tests`, `OK` |
| `validate_distribution.py` | `DLL_VERSIONS_OK 1.0.0 client/server source, project and staged binaries`; the descriptor check; `validate_bundle_names` OK for 27 bundles; `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted` |
| `validate_port.py --distribution` | `PORT_VALIDATED` for `arena_prison` and `arena_railwaystation` |
| `test_unity_log_scan.ps1`, `git diff --check` | `UNITY_LOG_TESTS_OK 8 cases`; clean |
| Comparison with the 0.7.0 ZIP | `identical 31, different 0, missing 0` |
| `verify-keys` | `VERIFY_KEYS 27 of 27`: nine key files on Arena 0.6.2.0.48473, 0.6.1.0.48206 and 0.6.2.0.48767 |
| `tools/verify-dynamicmaps.ps1`, `test_dynamicmaps_deploy.ps1` | 34 of 34, `DYNAMICMAPS_REAL_CONTRACTS_PASSED`, `DYNAMICMAPS_SOURCE_MUTANTS_REJECTED`, `DYNAMICMAPS_MAPPORT_VERIFIED`; `DYNAMICMAPS_DEPLOY_TESTS_PASSED 194 cases` |
| Full Python suite | `Ran 4327 tests in 3743.107s`, `OK (skipped=92)`, unittest exit 0, with the whole output kept; on the frozen commit: HEAD `481c018` at the start (16:03:13) and at the end (17:06:00), tree clean. The host run and the cut ran beside it (the cut only reads `dist/`) |

The saved outputs are under ignored `work/tmp/v1-release2/gates/`.

### The release build on the test host in the default mode (GPU-2, 16:06 to 16:33)

Deploy: dry run `0 new, 2 to overwrite, 484 already identical`, deploy with `-Confirm`, `gpu-run deploy-wait --server --game`: `2 file(s) identical on the
host after 2 s · server stopped · game restarted · build 17/17 identical`. EFT instance `947ff9e2` (16:06:32 by UiBridge's status; the BepInEx log session begins at 16:06:22), no other session. The configuration
was the file the plugin had written at 15:35 with its defaults: four public settings, `DeveloperMode = false`; after the run the host's config folder still
held `com.maschine.ArenaMapPort.cfg` only (no developer archive). DynamicMaps 1.3.0.

- **Start.** Server: `16:06:10.017 [ArenaMapPort] 9 maps are available in location selection: Arena: Equator, Arena: Bay 5, Arena: Air Pit, Arena: Bowl,
  Arena: Iceberg, Arena: Chop Shop, Arena: Block, Arena: Fort, Arena: Skybridge`; no warning line of the server names the mod. Client: `16:06:30.305 [Arena]
  Escape from Tarkov: Arena 0.6.1.0.48206 ... (registry; 15,351 files, 76.1 GB verified)` and `16:06:31.588 Version 1.0.0 loaded. Maps: ... Arena: found
  0.6.1.0.48206.` HarmonyX patched `InitWeather` "with 1 prefixes", this mod's, through the new definition.
- **Nine plain PMC raids without bots in one process**, each through the normal selection flow, the inventory's MAP tab opened once, left through an exit:
  Block, Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop, Fort, Skybridge (twelve `[NavMesh] added navmesh` lines with the three bot raids). All nine
  overviews drew with the player arrow (stills `z-map-*` and `contact-sheet-481c018.jpg` under ignored `analysis/screenshots/release-100-20261203/`);
  `MapSelectDropdown._mapDefs.Count` 20.
- **The four diagnostic hotkeys.** In the Block raid F7, F8, F9 and F10 were pressed 25 s after the start; the mod's newest log line before and four seconds
  after is the same one (`16:08:01.892 [SpecularCap] ...`): no probe, readback or dump line.
- **Fort with bots** (16:21): one scav, followed for 15 s, walked at least 38.6 m and up to the upper level; two pmcBEAR requested through the test hook did
  not appear in the 50 s the raid still ran (as on 30 November; not diagnosed, the hook is best effort).
- **Skybridge with bots, first raid** (16:23): a scav was registered 27 s after the NavMesh line, stood for 15 s and then walked at least 21.7 m in 20 s; a
  second scav joined; the two requested pmcBEAR did not appear in 100 s, and no PMC squad of the map came either.
- **Skybridge with bots, second raid** (16:29 to 16:32, without the `spawnBot` hook; the clock hook and godmode were set as in the other raids), made
  because four PMCs had been there after 30 s on 30 November: a pmcUSEC pair was on the map when the lead first looked, about a minute after the raid's
  start; it did not move for about 37 s and then walked at least 27.1 m and 5.8 m, both with SAIN's combat layer for a third of the window. The map's `base.json` gives each of its four PMC squads a 50 percent chance per raid, so a raid without one is expected about one time in
  sixteen; the first raid's absence is read as that chance, not as an effect of the mode. What the default mode leaves out for bots is the developer-only
  `BotSpawnProbe`: 38 `[Harmony] patched` lines against 44 in the developer-mode run (36 and 42 distinct targets), the six missing ones its logging prefix
  and postfixes (`BotOwner.Create`, `BotSpawner.ActivateBotCallback`, `BotSpawner.TryToSpawnInZoneInner`, `BotZone.Init`,
  `BotsController.ActivateBotsByWave`, `SpawnSystem.SelectAISpawnPoints`), which only log; the patrol-way and core-point repair lines appear once per raid
  in both runs.
- **The hideout** (16:26, before the second Skybridge bot raid): its screen was reached 9.2 s after the click and left again.
- **Log of the whole process.** Mod lines: 2 Info, 2,822 Debug, 0 Warning, 0 Error. No Warning or Error line of any source names ArenaMapPort; 0
  DynamicMaps warning lines. Unity Log: 21 Warning lines: the 4 LODGroup lines of Equator's `refrigerator_drink`, the 4 of the hideout's
  `light_CellPlafonds_holder`, 1 `Can not play a disabled audio source`, and 12 lines of the missing-script family (four name an object
  `extractor_smoke`, eight name none) at 16:29:48, while the second Skybridge bot raid loaded. The family appeared in both raids of the two days in which a
  PMC squad was present and in none of the raids with scavs only: a coincidence with PMC bots, cause not established; not the mod's objects. ArenaMode,
  installed on the host, printed its advisory line `Arena whitelist: maschine-ArenaMapPort: version 1.0.0 differs from reviewed 0.7.0` (its whitelist pin is
  a user item); no ArenaMode match was run. Other sources at
  Warning: 3 FixPluginTypesSerialization and 4 HarmonyX lines about other mods' patches. Developer output absent: 0 camera dumps, 0 `[NoiseProbe]` lines,
  0 `[BotSpawn]` lines.
- **Per feature, from the same log (the test host's BepInEx log keeps Debug):** area lights built and released on the seven maps (nine builds, nine
  `leftovers=0 cleanupFailures=0 keywords=restored`; rows/built Equator 2/2, Air Pit 39/39, Bowl 30/30, Iceberg 11/11, Chop Shop 29/29, Block 15/15,
  Skybridge 160/159); grass built eight times on the five grass maps with eight `[GrassWind]` pairs; flares on the six flare maps (Fort
  `boundOriginals=94 repeatedPath=47 unboundRepeated=0`); Air Pit `cap=2.60 ... 4 capped`; Iceberg `local cap 'SpawnChandeliers' 2.60: objects=2/2
  renderers=8 slots=8 lowered=8`; mirrored acoustic volumes Iceberg 10, Fort 2; twelve decal teardown lines with `0 command buffer(s) already released by
  EFT, 0 failed`; 24 `[Exfil] authored exit` lines; one `[TimeOfDay]` line per raid (Equator `selected=CURR start=12:00`, the eight server-time maps `native
  server time and weather`) and no `dropped the start time` line (no BEAQO).
- **End state:** EFT at the main menu, the lead's control lease released, the test hook's godmode ended with each bot raid, no configuration value set by
  the lead; the host's config folder holds `com.maschine.ArenaMapPort.cfg` only.

The sentences of README, FORGE, the CHANGELOG and the package README about "the release build's host run" describe this run.

### The cut

`python tools/release/make_release_zips.py --single --out work/releases/1.0.0/pixeldrain-481c018 --extract-check <empty scratch dir>` from the clean tree at
`481c018` (16:33:17 to 16:35:42; log `work/releases/1.0.0-make-481c018.log`, ignored):

- `writing single ZIP (full): 486 files, 9,848,371,966 raw bytes`
- `maschine-ArenaMapPort-1.0.0.zip  9,804,422,999 B  8f38f429e1ad6526d1e54d09a899b755d4f52737ae051db3ae1c2674259ae36b` (9.13 GiB; 349 B more than the
  superseded cut; the plan's estimate of 9,804,398,918 B was 24,081 B low)
- `verified single ZIP: maschine-ArenaMapPort-1.0.0.zip`, `extract-check OK: 486 files identical to dist, 4 generated entries ignored`, `RELEASE_ZIPS_BUILT`
- then `--verify-only work/releases/1.0.0/pixeldrain-481c018` (without `--single`): `RELEASE_ZIPS_VERIFIED 1.0.0 (single ZIP)` at 16:36:06.

The ZIP has 490 entries. Its manifest names `source_commit` `481c0187ce4661ee1d4e83b4f6306e8f6c89cbc1`, the commit both DLL versions name; the two DLL
entries have the SHA-256 values of the table (read from the ZIP), and the generated README.txt carries the reviewed sentences about the default mode
and about BEAQO. The extract-check scratch copy was removed afterwards. Both cut folders exist under `work/releases/1.0.0/`: `pixeldrain-481c018` is the
release candidate, `pixeldrain-b0a7c8a` is superseded and is never uploaded.

### What is not verified (changes against section 8)

- **Settled:** a run with developer mode off on the release build (this section).
- **Still open:** that a developer switch left on in an OLD developer configuration stays off in the default mode: code review, truth tables and source pins
  only, because the test host held no developer archive (and the lead does not create one).
- **Not covered by a run on a default configuration:** an upgrade over an existing 0.7.0 configuration file or over an existing developer archive (the
  compaction and archive step of the first default-mode start), and the MOVE branch of the one-time default migrations (the emission, ambient, bloom,
  reaction-bed and hall revisions): the host held no saved values, so these stay with their unit tests, and their behaviour on the non-saving archive is
  code reading (AGENTS.md, "Emission cap": an archived Air Pit cap of 0 would become 2.6 at every start there).
- **Not covered:** an installation from the ZIP itself over a 0.7.0 install (the host received `dist/` through the deploy script, two changed files; the
  ZIP was extract-checked against `dist/`); a clean player machine (the host loads 43 plugins, ArenaMode, SAIN and the other session's prototype
  `maschine-HiredOpsMapPort` among them); a raid on an Arena build other than 0.6.1.0.48206 (the two 0.6.2 builds have the key check only).
- **New and open:** the BEAQO fix in the game (BEAQO 1.1 installed beside this mod: a Bay5 raid at a selected time starts at that time and logs the Debug
  line once), the ordering of the two prefixes by the game's HarmonyX 2.9.0 (the tests run 2.16.1), and the second overlap (the muzzle-flare mask Warning).
- The developer-mode tools (test hold, score demo) were run on `1.0.0+b0a7c8a`, not on `481c018`; the two builds differ in `TimeOfDayRepairs.cs`, four
  lines of `HarmonyPatches.cs` and texts.
- No bot raid on the seven older maps with either release build; no fight, night or rain on them; the other items of section 8.

### Open, only on the user's explicit word

The steps of section 9; read every `b0a7c8a`, "the hashes above" and the cut folder there as the build `481c018`, the DLL hashes of this section's table
and `work/releases/1.0.0/pixeldrain-481c018`. In order, each only on the publication word:

1. Compare the SHA-256 of the two staged DLLs with the table (run NO client or server build before the upload, DllOnly included: it would overwrite the
   staged DLLs and their commit suffix), then `python tools/release/scan_virustotal.py --version 1.0.0`.
2. `python tools/release/make_release_zips.py --verify-only work/releases/1.0.0/pixeldrain-481c018` (without `--single`; expect `RELEASE_ZIPS_VERIFIED
   1.0.0 (single ZIP)`), then `python tools/release/upload_pixeldrain.py --version 1.0.0 --release-dir work/releases/1.0.0/pixeldrain-481c018 --timeout 300`,
   with its dry run first. Never the folder `pixeldrain-b0a7c8a`; removing that superseded folder is the user's word.
3. The release note: `grep -nE '<[a-z-]+>|TBD-AT-PUBLICATION' docs/releases/v1.0.0.md` (ten placeholders: the date, four links, the scan date and four
   VirusTotal fields; the checklist comment goes), the CHANGELOG heading's date, the contract paragraph of `docs/dist-manifest.md`; then the text pin
   tests. The publication commit touches texts and records only.
4. Fast-forward `main` (no `v1.0.0` tag exists locally or on the remote as of 2026-12-03), tag `v1.0.0` on the publication commit, push `main` and the
   tag, the GitHub release with the note as its body and the `.sha256` as its only asset; then the records ("After the publication commit").

The release note's placeholders for the cut and the runs are filled in the records commit that carries this section. User items: the publication word; the Forge
entry; ArenaMode's entries for Fort and Skybridge and its whitelist pin; the stale body of the v0.5.0 GitHub release; an in-game check next to BEAQO 1.1 when
it is installed; whether to tell BEAQO's author about the copied prefix (the fix's record, "For Sankese"); the other session's branch `fix/beaqo-time-guard`
and its worktree `D:\ArenaMapPort-BeaqoTimeGuard` (merged, not removed by this session); developer mode, which is off on GPU-2 since the configuration files are
gone (and wherever else they were removed) until it is switched on again.

## 2026-12-03 - Published

User, 2026-12-03 (evening), in answer to the report of the renewed preparation: "go, veröffentlichen. branch und worktree können gelöscht werden". This is the publication word for 1.0.0 and the word to delete the merged branch `fix/beaqo-time-guard` with its worktree.

- **Before anything:** tree clean at `7d45f52`; the two staged DLLs have the SHA-256 values of the table above; no build was run after the cut.
- **Scan** (`python tools/release/scan_virustotal.py --version 1.0.0`, 17:38 to 17:44; record `work/releases/1.0.0/virustotal.json`, ignored): both DLLs
  were unknown to VirusTotal and were uploaded by the tool; client 0 malicious, 0 suspicious of 73 engines (2026-12-03T16:38:06Z), server 0 malicious, 0 suspicious of 73 engines (2026-12-03T16:43:32Z); `VIRUSTOTAL_SCAN_CLEAN 1.0.0`.
- **Verify and upload:** `make_release_zips.py --verify-only work/releases/1.0.0/pixeldrain-481c018`: `RELEASE_ZIPS_VERIFIED 1.0.0 (single ZIP)`; the
  upload tool's dry run, then `upload_pixeldrain.py --version 1.0.0 --release-dir work/releases/1.0.0/pixeldrain-481c018 --timeout 300` (log
  `work/releases/1.0.0-upload-481c018.log`, record `pixeldrain.json` in the cut folder, uploaded 2026-12-03T17:12:20Z): list https://pixeldrain.com/l/qZkNzwUj, ZIP https://pixeldrain.com/u/KJEH6YHv (direct
  https://pixeldrain.com/api/file/KJEH6YHv?download), checksum file https://pixeldrain.com/u/5zCRBnwG. The superseded folder `pixeldrain-b0a7c8a` was not uploaded and is still on disk.
- **Clean-up on the user's word:** the worktree `D:\ArenaMapPort-BeaqoTimeGuard` was clean, its branch an ancestor of `feature/v1.0.0`, and no process ran
  from it; `git worktree remove`, then `git branch -d fix/beaqo-time-guard` (was `7b1f36f`). The other session's worktree `D:\ArenaMapPort-HiredOpsBay5` is
  untouched.
- **The publication commit** (texts and records only): the release note without its checklist comment and with its ten placeholders filled (date, four
  links, the scan date and the four VirusTotal fields), the CHANGELOG heading `1.0.0 - 2026-12-03`, the manifest's contract (published), AGENTS.md,
  HANDOFF.md, the index, the plan and the map records. The merge into `main`, the tag `v1.0.0` on this commit, the push and the GitHub release follow it;
  what they produced is in the next section.

## 2026-12-03 - After the publication commit

- **The last check before the commit:** three read-only reviewers read the publication texts (the note's links, hashes, sizes and dates against the upload
  and scan records; the whole note as a player would read it; the records). No blocker and no wrong value; four labelling gaps in the records were closed.
  Text pin tests on the publication tree: `Ran 248 tests`, `OK`. Pixeldrain's own file info was read back before the commit: name
  `maschine-ArenaMapPort-1.0.0.zip`, size 9,804,422,999, SHA-256 `8f38f429e1ad6526d1e54d09a899b755d4f52737ae051db3ae1c2674259ae36b`; the uploaded checksum file
  holds that hash and name; the list holds both files.
- **The publication commit** is `30ceede` ("Release 1.0.0: Fort and Skybridge, Arena's area lights, the nine maps that ship"), 21 commits ahead of
  `origin/main` `3fc4202` and none behind.
- **Merge:** `git fetch . feature/v1.0.0:main` (a fast-forward, `3fc4202..30ceede`), then `git checkout main`. **Tag:** annotated `v1.0.0` on `30ceede`
  (tagger maschine34675, message "ArenaMapPort 1.0.0: Fort and Skybridge, Arena's area lights, the nine maps that ship"). **Push:** `git push origin main`
  (`3fc4202..30ceede  main -> main`) and `git push origin v1.0.0` (`[new tag]`); `origin/main` = `30ceede` afterwards.
- **GitHub release:** `gh release create v1.0.0 --verify-tag --title "ArenaMapPort 1.0.0" --notes-file <the note without its title line> --latest
  <the .sha256>`: https://github.com/maschine34675/ArenaMapPort/releases/tag/v1.0.0, published 2026-12-03T17:19:48Z, Latest, not a draft, not a
  prerelease; its only asset is `maschine-ArenaMapPort-1.0.0.sha256` (98 B); the body read back begins with "3 December 2026. Fort and Skybridge".
- **State afterwards:** work continues on `main`; this section is the commit after the tag. The local branch `feature/v1.0.0` still points at `30ceede`
  (merged; no word to delete it). `work/releases/1.0.0/` holds the published cut `pixeldrain-481c018` with its upload record and the superseded folder
  `pixeldrain-b0a7c8a` (never uploaded). GPU-2 carries the published DLLs since the deploy of the preparation; nothing was deployed to `D:\SPT41vanilla`.
  0.3.0 to 0.7.0 stay online.
- **Left to the user:** the Forge entry; ArenaMode's entries for Fort and Skybridge and its whitelist pin; the stale body of the v0.5.0 GitHub release; an
  in-game check next to BEAQO 1.1; `feature/v1.0.0` and the superseded cut folder; developer mode on GPU-2.
