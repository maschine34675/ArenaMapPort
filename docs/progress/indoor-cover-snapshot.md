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
