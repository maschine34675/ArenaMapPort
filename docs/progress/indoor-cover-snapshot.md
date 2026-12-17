# Indoor floor classification: one depth snapshot instead of a GPU stall per sample (2026-12-12)

Appended, never rewritten. Code: `ArenaMapPort.Client/IndoorFloorSmoothnessRepairs.cs` (`Classify`), `RainCoverRepairs.cs` (comment only);
pins: `ArenaMapPort.Server.Tests/IndoorCoverSnapshotSourcePinTests.cs`.

## 2026-12-12 - Finding, cause, fix (offline; NOT host-run)

**Finding (2026-12-11, measured from ArenaMode's side on SPT-GPU-2; Fort = `arena_prison`, Team Deathmatch 10v10):** in 28 of 28 matches the
longest frame of the team assembly was this mod's indoor surface pass, 4.3 to 5.3 s after ArenaMode's "Arena match started":

```
[RainCover] map=arena_prison re-rendered depth photo ... [automatic raid bootstrap]
[IndoorSurface] map=arena_prison enabled=False meshes=0 triangles=0 smoothness=0.50 reflection=0.20 elapsedMs=656
```

`elapsedMs` 627 to 1277 over the 28 matches (median 946); the frame lasted `elapsedMs` plus 52 to 105 ms (ArenaMode's assembly summary:
"max frame 711 ms" for 656, 957 for 905, 1235 for 1139). Evidence: `D:\SPT41\Development\ArenaMode\artifacts\assembly-burst-20261211\native\<row>\match-<n>\log-step-*.json`
(read only). The user's answer to the plan of the same session: "Yes, implement".

**What runs, and why in one frame.** `RaidCoverBootstrap.Run` starts at the Scripts-scene load, waits 5 s, polls once a second for
`GameStatus.Started` and a camera, waits 3 s more and then calls `IndoorFloorSmoothnessRepairs.InitializeForCurrentRaid` once, without a
yield: `RainCoverRepairs.RescanAndRerender("automatic raid bootstrap", ...)` (the photo re-render, the frame's extra 52 to 105 ms) and then
`Classify`, which walks every `MeshRenderer` of every gameplay scene, keeps the floor-like ones (shader family `p0/Reflective*` or
`Vert Paint`, at least 4 m wide, at most 12 m tall, no decal) and samples a 5 x 5 grid of the depth photo over each one's footprint.

**The pass is not a no-op on maps whose log says `enabled=False`.** That field is only the mixed-mesh surface repair, which Bay5 alone
uses (`MapLightingDefaults.Rig`: `IndoorSurfaceRepair = bay5`). The line after it, in every one of the 28 matches:
`[IndoorFloorSmoothness] map=arena_prison classified: floorLike=503 indoor=269 materialClones=506 multiplier=0.50 ...`: 269 renderers of
Fort have their gloss halved on cloned materials. Skipping the pass would change the look; it was never an option.

**Cause.** With the surface repair off, every sample went through `RainCoverRepairs.TrySampleDepthAtWorldPoint`, a 1x1 `ReadPixels`
of the 4096 x 4096 RFloat depth photo plus `Apply` and `GetPixel`: one GPU-to-CPU stall per sample, 25 per floor-like renderer,
503 x 25 = 12,575 on Fort. Bay5's surface repair already sampled ONE CPU copy (`CaptureDepthSnapshot`, written for it in September).
The mirrored host logs (`D:\SPT41\BepInEx\*.log` and `logs\*.log`, read only; several machines and dates) show the cost by map:

| Map | Sampling | floorLike | indoor | elapsedMs (median, range) | ms per floor-like renderer |
|---|---|---|---|---|---|
| Fort | per texel | 503 | 269 | 935 (653-1139, n=18) | 1.86 |
| Iceberg | per texel | 832 | 648 | 1351 | 1.62 |
| Block (Yard) | per texel | 909 | 389 | 1422 (1416-1539) | 1.56 |
| Skybridge | per texel | 1057 | 819 | 1820 (1504-2266) | 1.72 |
| Air Pit | per texel | 1446 | 1369 | 2699 | 1.87 |
| Equator (also its floor details) | per texel | 649 | 607 | 1315-1987 | 2.0-2.7 |
| **Bay5** | **one snapshot** | 1035 | 610 | 564-755 (2026-09-25) | **0.54-0.73** |

Bowl is recorded at 2,936 to 3,130 ms (spectators-allmaps.md, AGENTS.md Traps) without its floor-like count. Bay5 does MORE work per
renderer than any other map (its surface repair reads the vertices of its multi-material shells) and is still about three times cheaper
per floor-like renderer. Inferred from the table: about 60 to 75 us per texel read, 0.75 to 0.9 s of Fort's 0.94 s median.

**Fix.** `Classify` takes `CaptureDepthSnapshot(map)` on every map, before the scene walk, and `CountCoveredSamples` (unchanged) samples it.
- **Same result.** Both reads compute the texel with `WorldXZToTexel` from the same globals (`_MapStart`, `_MapScale`) and the photo's own
  dimension (the snapshot requires the render texture to be exactly `dim` x `dim` and reads it whole from (0, 0)), read the same float with
  `GetPixel`, and convert it with the same `IsNothingPhotographed` / `ReconstructHeightReversedAware` (`RainUnderRoofModel`) and the same
  cached camera top and far clip, against the same photo in the same frame (no render happens inside the pass). So every renderer's
  covered count, and with it the classified set, should be the same; the host check below confirms it by numbers.
- **Fallback.** When no snapshot can be taken (no cached camera data, a render texture of another size, a dimension above 8192) the
  whole-renderer path keeps the per-texel reads: slow, and the same outcome as before. A snapshot that THROWS on such a map logs one Warning
  (`[IndoorFloorSmoothness] map=<key> depth snapshot failed (...); sampling the photo texel by texel instead (one long frame).`) and falls back
  the same way. The surface repair (Bay5) keeps its old rule: no snapshot, return and let the bootstrap retry.
- **Cost of the fix.** One 64 MiB CPU copy (4096 x 4096 RFloat, the Reserve donor's `_depthTextureDimension`) per pass, destroyed at its end;
  Bay5 has paid this every raid since September, and Equator's rain audio (`PrecipitationCover`) pays it on every new photo.
- **Log.** The `[IndoorFloorSmoothness] ... classified:` line ends with `cover=snapshot|texel snapshotMs=N` (the time of the snapshot copy,
  -1 if the pass returned before it). The `[IndoorSurface] ... elapsedMs=` line is unchanged: ArenaMode's analysis parses it, and
  `elapsedMs` stays its last field (pinned).
- **Not changed:** the trigger and its timing, the photo re-render in the same frame (52 to 105 ms on Fort), the scene walk, the material
  cloning, Bay5's surface repair, Equator's floor-detail inheritance, every key and default.

**Tests.** `IndoorCoverSnapshotSourcePinTests` (5): `Classify` calls `CaptureDepthSnapshot(map)` in both branches, before
`GetRootGameObjects()`; the surface repair still returns on a missing snapshot, the whole-renderer path catches and falls back;
`Classify` samples only through `CountCoveredSamples(map, scratch, bounds, roof)`, which prefers `roof.TrySample` and reaches
`TrySampleDepthAtWorldPoint(` only as its other branch, the one caller in the client; both reads use the same three texel and height functions
and the snapshot reads the photo whole at its own dimension; the two log lines keep their shape. Mutation check: run against the old
`IndoorFloorSmoothnessRepairs.cs` (git `HEAD`), 2 of the 5 fail (the snapshot pin and the log pin), the other three hold on both trees
(they pin what the fix relies on). `ReadPixels` itself needs Unity, so the equality of the two reads is a host check.

**Gates (worktree `claude/youthful-haslett-52e03f`, offline):** the client Release build with `ArenaMapPortDllOnly=true` and
`tools/tests/DynamicMapsNoStage.targets` (no staging: the worktree has no `work/`), 0 warnings, 0 errors; the .NET suite with the same
targets file, `-c Release`: `Bestanden! Fehler: 0, erfolgreich: 4273` (4,268 of 1.0.0 plus the five pins; the real-data tests that need
`work/` or the installed Arena run against nothing in a worktree). The Python suite was not run (no Python file changed). Nothing was
staged into `dist/`, deployed or host-run.

**Estimate, not measured:** on Fort `elapsedMs` should fall to roughly 0.05 to 0.2 s plus `snapshotMs`; the remainder is the scene walk and
the 506 material clones, still in one frame, plus the unchanged photo re-render.

**Host check (open, only on the owner's word; GPU-2, `deploy-to-spt.ps1 -DllOnly` from the main checkout after a merge):**
1. One plain raid without bots per map (all nine; at least Fort, Air Pit, Equator and Bay5): the `classified:` integers must equal the
   table above (Fort `floorLike=503 indoor=269 materialClones=506`, Bay5 `floorLike=1035 indoor=610 materialClones=1008` with its
   `meshes=32 triangles=21032`), with `cover=snapshot`; `elapsedMs` and `snapshotMs` recorded; `gpu-run --perf` or `uibridge_status`
   max frame about 10 s into the raid.
2. Strict equality (recommended once): an uncommitted developer build that, in the same pass, also reads every sample per texel and logs
   `mismatches=0 of N` per map; then the committed build goes back on the host.
3. The owner's ArenaMode burst rows on Fort again (the assembly's "max frame").

**Correction to [yard-release.md](yard-release.md)** (its "Cost seen in the first raid of the day" bullet of 2026-11-21 says the pass had
"nothing to do there"): it does. The same logs read `[IndoorFloorSmoothness] map=arena_yard classified: floorLike=909 indoor=389
materialClones=745`; `enabled=False` is only the Bay5 surface repair.

## 2026-12-12 (evening) - Host check on GPU-2: same result on all nine maps, the pass 126 to 372 ms

Owner's word: "Yes, run host check". `main` (local, NOT pushed) was fast-forwarded to `59da19a`; a client Release build with
`ArenaMapPortDllOnly=true` in the main checkout (0 warnings, 0 errors; staged client DLL SHA-256 `09159003...62b8e1`) went to the host with
`deploy-to-spt.ps1 -SptRoot 'D:\SPT41' -DllOnly -DllTarget Client` (dry run first; the server DLL was not touched). Two rounds, each nine plain PMC
raids without bots in ONE EFT process (`gpu-run raid --mode pmc --map <map> --bots none --perf 12`, then `gpu-run leave`), in the order
Equator, Bay5, Air Pit, Bowl, Iceberg, Chop Shop, Block, Fort, Skybridge.

**Round 1, strict equality (17:52 to 18:04, EFT instance started 17:51):** an UNCOMMITTED A/B build of the worktree (built with the no-stage
targets, copied into `dist/` and deployed the same way; SHA-256 `d6b8c351...4c2ca2`): in `CountCoveredSamples`, whenever the snapshot was used,
the same point was ALSO read per texel with `TrySampleDepthAtWorldPoint`, and the classified line got
`ab: samples=N mismatches=M coveredDiffers=R texelMs=T` (a mismatch: a different `sampled` or `nothing` flag, or a height whose 32 bits differ;
`coveredDiffers`: renderers whose covered count differs; `texelMs`: the time of the per-texel reads alone). The A/B code was reverted with
`git checkout` right after the round and never committed.

**Round 2, the committed build (18:06 to 18:18, EFT restarted with `gpu-run deploy-wait --game`, `17/17 identical`):** `dist/` and the host
got the build of `59da19a` back (the saved copy, byte-identical, `09159003...`).

| Map | classified (both rounds, identical) | A/B samples | mismatches | coveredDiffers | per-texel reads (A/B `texelMs`) | `elapsedMs` now | `snapshotMs` now | perf window max now (A/B round) |
|---|---|---|---|---|---|---|---|---|
| Equator | floorLike=652 indoor=1122 materialClones=1618 | 16,300 | 0 | 0 | 722 | 163 | 30 | 447.3 ms* (960.4) |
| Bay5 | floorLike=1043 indoor=618 materialClones=1022, meshes=32 triangles=21046 | 26,075 | 0 | 0 | 1,185 (not paid before either) | 372 | 28 | 456.2 ms (1,674.0) |
| Air Pit | floorLike=1446 indoor=1369 materialClones=3020 | 36,150 | 0 | 0 | 1,644 | 180 | 41 | 23.5 ms** (1,966.7) |
| Bowl | floorLike=1776 indoor=1088 materialClones=2149 | 44,400 | 0 | 0 | 3,191 | 195 | 37 | 321.5 ms (3,572.2) |
| Iceberg | floorLike=832 indoor=648 materialClones=1161 | 20,800 | 0 | 0 | 1,482 | 161 | 43 | 246.9 ms (1,749.2) |
| Chop Shop | floorLike=730 indoor=658 materialClones=1359 | 18,250 | 0 | 0 | 1,084 | 139 | 38 | 201.6 ms (1,309.7) |
| Block | floorLike=909 indoor=389 materialClones=745 | 22,725 | 0 | 0 | 1,574 | 136 | 41 | 212.5 ms (1,809.1) |
| Fort | floorLike=503 indoor=269 materialClones=506 | 12,575 | 0 | 0 | 858 | 126 | 44 | 10.8 ms** (1,050.8) |
| Skybridge | floorLike=1057 indoor=819 materialClones=1704 | 26,425 | 0 | 0 | 1,652 | 153 | 47 | 209.0 ms (1,893.1) |

Every line of round 2 ends with `cover=snapshot`; no `snapshot failed` line in either round. The perf window is `gpu-run`'s frames from 3 to 15 s
after the raid timer started; the pass runs about 3 to 4 s after it, so the window holds it in most raids. Where it does, the window's maximum
is the pass plus 52 to 126 ms (the photo re-render and the rest of that frame), the same overhead in both rounds.
- `*` Equator: 447 ms is more than its pass (163 + about 60 ms): another frame in the same window, not identified (in round 1 it hid behind
  the 960 ms pass).
- `**` Air Pit and Fort: the window missed the pass in round 2 (it fell just before the window's start), so their frame lengths are not
  measured by `--perf`; `elapsedMs` is.

**What this shows.**
1. The snapshot read is bit-identical to the per-texel read at every sampled point of all nine maps (223,700 points). The classified
   integers are the same in both rounds and match the older host logs where those exist for the current packages (Fort, Iceberg, Block,
   Skybridge, Air Pit). Equator and Bay5 differ from their September lines (`649/607/1103`, `1035/610/1008`): those came from older
   packages and builds, and round 1 settles both maps here.
2. The pass is 126 to 195 ms on the seven maps whose cost was the per-texel read, against 858 to 3,191 ms of per-texel reads in the same
   pass (Fort 126 ms; its pre-fix median in the host logs was 935 ms, ArenaMode's 28 matches 627 to 1,277). The snapshot copy itself is
   28 to 47 ms. Bay5 did not change (it used the snapshot before; 372 ms now, 564 to 755 in September with an older package).
3. Clean: both processes show 0 Warning and 0 Error lines from the mod, and none from any source naming ArenaMapPort (`uibridge_log file=true
   level=warning contains=ArenaMapPort` for round 2, `gpu-run log --session previous` for round 1). Per raid, `gpu-run` reports
   `warnings 0; errors 0` (Equator: `warnings 0 from mods, 4 Unity Log`).

**Not checked:** ArenaMode's team assembly (the owner's Fort burst rows, item 3 of the recipe above); Air Pit's and Fort's frame length by
`--perf`; Equator's other 447 ms frame; developer mode (its extra reject and name lists were off); bots; Fika.

**State after the check:** GPU-2 (and the `D:\SPT41` mirror) runs the client build of `59da19a`, and `dist/` in the main checkout holds it:
it is no longer the released `1.0.0+481c018` client DLL. The server DLL is the released one. Nothing was pushed.

## 2026-12-17 (afternoon) - The fix ships with release 1.0.1 (prepared, not published)

The fix of 12 December (`59da19a`) is part of release 1.0.1, which is prepared and not published: CHANGELOG, `docs/releases/v1.0.1.md`, README, FORGE, the dist-manifest
contract and the packer's README.txt name it as the first of two fixes (the first texts of `94c06c5` had left it out, see [indoor-zone-ids.md](indoor-zone-ids.md),
section of the same date). The player texts use the numbers of this record (the per-sample reads 0.72 to 3.19 s, the pass 126 to 195 ms on eight maps and 372 ms on Bay5, 223,700
points with 0 mismatches) and say that a short hitch remains. ArenaMode's own re-measurement of its team assembly (item 3 of the host check above) is still open and no text claims it;
the release build's host run is to read `cover=snapshot` and the pass time from the log on each of the nine maps, which is not a frame-time measurement.
