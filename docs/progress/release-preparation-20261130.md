# Release 1.0.0 preparation - 2026-11-30

The first release with Fort (`arena_prison`) and Skybridge (`arena_railwaystation`), maps eight and nine: the nine maps that ship. This record holds what the
preparation of 2026-11-30 did after the final audit ([final-audit-20261130.md](final-audit-20261130.md)): the version and the texts, three builds with their
gates and host runs, the cut, and what is still open. **Nothing is published:** no VirusTotal scan, no upload, no tag, no merge, no push, no GitHub call;
0.7.0 stays the published release. Publication waits for the user's explicit word.

**Whose word this step rests on.** User, 2026-11-30 (the last sentence of the message quoted in the audit record): "ansonsten würde ich sagen ist das ganze
release bereit". The LEAD takes it as the word to PREPARE 1.0.0 (umbrella S10, S11, S12 and the cut of S13); it is not the publication word, and nothing here
treats it as one. The number 1.0.0 is the user's (2026-11-28). The release form is that of 0.7.0: one whole ZIP on Pixeldrain with its `.sha256`, a GitHub
release with the note as its body and the checksum file as its only asset, tag `v1.0.0` on the publication commit.

## State in one table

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
