# Native area lights — 2026-11-29

Arena's own area lights on every map that ships and has some: Equator, Air Pit, Bowl, Iceberg, Chop Shop, Block and Railway Station (Skybridge). Bay5 and Prison (Fort) have none in their imported scenes. The lights are built at raid time through EFT's own `AreaLight` class from one small data file per map; they are ON by default, on the six released maps among them too. Development state on `feature/v1.0.0`; nothing is published.

## The decision

The author asked on 2026-11-29 what the missing area lights would add on Skybridge; a developer probe (not committed, [railwaystation-release.md](railwaystation-release.md), section of that date) drew Skybridge's 162 lights on GPU-2 and four before/after pictures went to the user. The answer (user, 2026-11-29):

> "ja das sieht auf jeden Fall besser aus, sollten wir für alle Karten übernehmen, auch die veröffentlichten. AreaLightProbe auf 1,0 passt, Lampenwert 1,0 auf Skybridge kann bleiben. Labs Replica sieht interessant aus, heben wir uns für später auf."

What the sentence covers: a shipped area-light path for all maps, the released ones included; the intensity scale 1.0 (the sentence names the probe's key; that the shipped key `AreaLightIntensity` takes the same default is the lead's reading); Skybridge's lamp default stays 1.0. It was said after pictures of Skybridge at night with the probe (every light at full intensity, no distance fade, the two negative lights included). It is not a statement about the look of any other map with the lights, about the shipped path as it differs from the probe, or about the day look: the author has not seen those. Six before/after pictures of this round went to the user with the report on 2026-11-29 (Block, Air Pit twice, Bowl, Equator, Skybridge through a scope); there is no answer to them yet. Three decisions below are the LEAD's, taken on host evidence and reported to the user, not the user's: negative lights are never built (two of them were in the probe the author saw), a light under a scaled parent is scaled, and EFT's scope rule of the fade is not modelled. Labs Replica is a candidate for later, not part of 1.0.0.

## What Arena has and what the port lacked

Arena's level files carry `AreaLight` components (EFT's own class: a soft box light, drawn per camera from a command buffer at `AfterImageEffectsOpaque` by the shader `Hidden/AreaLight`) and, on most of them, a `CullingAdvancedLightObject` that fades the light with the distance to the game camera. The importer carries Unity lights and flares, not this family, so a ported map had none of Arena's soft fill, wash and accent light: rooms with a glowing ceiling lamp stayed black (Block's chandelier rooms), a lit lantern lit nothing (Air Pit's Chinese lamps), Skybridge's halls had only their cool lamp strips.

Census of the imported scenes (read-only decode of the level files; IL2CPP without type trees, the 180-byte `AreaLight` and 200-byte `CullingAdvancedLightObject` records are documented word by word in the extractor's docstring):

| Map | AreaLight components | active | rows in the file | follow rows | notes |
|---|---:|---:|---:|---:|---|
| Equator | 13 | 5 | 2 | 2 | 3 active negative lights not exported; 8 inactive under the exit lamps |
| Air Pit | 78 | 65 | 39 | 0 | 20 twins of the same light in the second Light scene, 6 without a package owner (intensity 0); 3 rows under a scaled parent |
| Bowl | 31 | 31 | 30 | 0 | 22 soft fills, 8 stand lights; 1 negative light not exported |
| Iceberg | 28 | 11 | 11 | 0 | |
| Chop Shop | 29 | 23 | 29 | 12 | 6 red and 6 green gate signal lights (the green ones inactive in Arena's resting state) |
| Block | 15 | 15 | 15 | 0 | 13 chandelier lights |
| Railway Station | 174 | 162 | 160 | 0 | 159 built: one row's fade is dead in Arena (start 80 m, end 12 m); 2 negative lights not exported |
| Bay5, Prison | 0 | 0 | none | | no file, no flag, no keys |

286 rows in all, 285 lights built.

## How it is built

**Extractor** (`tools/extract/extract_arealights.py`, tests `tools/tests/test_arealights_extraction.py`): reads the installed Arena and the accepted packages under `work/extract`, matches every active Arena light to its package owner object (position within 1 cm; measured 0 m on all seven maps, Equator's 0.5.4 package against the 0.6.2 install included), and writes `work/extract/arealights/<map_key>/arealights.json` (ignored; schema 1; one row per light with world pose, lossy scale, every field of the light, the fade distances and a pinned census; 1.9 to 125 KB). The output is deterministic (two runs are byte-identical). Pinned per map: scene indices, package names and the census (`EXPECTED_CENSUS`), so a drifting Arena source or package fails the export. `--map all --output work/extract/arealights` takes about a minute; `--map arena_bay5` and `arena_prison` are refused with "has no area lights". Rules that are decisions of the lead (2026-11-29):

- *Effective intensity.* A light with a fade component takes that component's maximum, not the `AreaLight`'s own serialized value. This is EFT's own run-time behaviour, read in the decompile (`CullingAdvancedLightObject`: `_maxIntensityFinal = _maxLightIntensity`, and every update writes `m_Intensity = _maxIntensityFinal * multiplier`). It changed 44 active lights of the first export (Air Pit 30, Chop Shop 8, Bowl 3, Iceberg 2, Railway Station 1); the serialized values there are mostly snapshots of a faded state (0.0, 0.07, 0.19) and in a few cases larger than the maximum (Chop Shop 24.42 against 8.0).
- *Follow rows.* A light is a follow row only when its owner or an ancestor is a switch-row NODE of `tools/maps/<stem>.doors.json` or lies under a mode-object path of `tools/maps/<stem>.modes.json`: Chop Shop's twelve gate signal lights and Equator's two capture-point lights. Follow rows are exported whatever their resting activity; any other light under a barrier the port moves fails the export.
- *Negative lights are never built* (the lead's decision on host evidence, finding F4 below): every active negative row is dropped, with the count pinned per map (`NEGATIVE_NOT_BUILT`: Equator 3, Bowl 1, Railway Station 2, every other map 0); a negative follow row or a count that differs fails the export. The file's validator and the client's parser refuse a row with `negative: true` (the field stays in schema 1 and is always false).
- No light row, no hash and no game text is in a tracked file; tests use synthetic rows and the real-data tests read ignored `work/` and skip without it.

**Staging and validation.** Every Release client build, `-p:ArenaMapPortDllOnly=true` included, copies the seven files to `dist/BepInEx/plugins/maschine-ArenaMapPort/arealights/<map_key>/arealights.json` (csproj target `ArenaMapPortStageAreaLights`; a missing input stops the build with an Error that names the extractor command; a stray file under `arealights/` is removed). Plain files, like the flare data. `validate_distribution.py` requires the seven files, the schema, the pinned census, the client's 512 KiB limit and byte equality with `work/extract/arealights` (after a re-extraction, restage with a client build before running the validator); `make_release_zips.py` puts each file into its map's part and REQUIRES it for the seven maps (a release never ships without it). At run time a missing or invalid file is one Warning and the map plays without area lights. The dist reads 486 files (479 + 7): core 242, equator 25, bay5 30, airpit 23, bowl 28, iceberg 29, autoservice 28, yard 25, prison 31, railwaystation 25.

**Which maps.** One flag in three places, mirrored like the water flag: `HasAreaLights` (C# descriptor), `has_area_lights` (sidecar), `AREALIGHT_MAP_KEYS` (`validate_map_descriptors.py`, with the mirror check `arealight_errors`); the new-map checklist test knows `NO_AREALIGHTS` (Bay5, Prison).

**Client** (`NativeAreaLights.cs`, the glue; `NativeAreaLightsModel.cs`, Unity-free and linked into the tests). Once the map's scenes are loaded and the game camera with its `AreaLightManager`, EFT's light system and the shader exist, it builds one object per row under one root in the map's Scripts scene by the probe's recipe (inactive object, MeshFilter, MeshRenderer, `AreaLight`, every field, activation, `Init()` check; builtin cube and quad meshes; render-source quad, spot and shadows off). A row under a scaled parent in Arena is built under an owned holder object that carries the row's lossy scale (finding F2). Per frame an owned loop fades each light's intensity with the distance to the game camera by EFT's formula (squared distances, `1 - (3t² - 2t³)`, zero beyond the end distance, a small hysteresis around zero) and sets the follow rows to their original's `activeInHierarchy`; the loop has no allocation, search or log. `CullingAdvancedLightObject` and `CullingManager` are never added or touched. Teardown at the game-stopping latch, key off, scene unload or failure: snapshot every light's private per-camera command buffers, disable the lights, release the buffers, destroy the objects, restore the five global shader keywords, sweep the cameras for leftovers. Nothing runs on a map without the flag, on vanilla maps or in the hideout.

**Keys** (developer keys, none public), section `Lighting (<key>)` for each of the seven maps: `AreaLights` (bool, default true, live: off removes the lights, on builds them again), `AreaLightIntensity` (float, default 1.0, range 0 to 4, live), `AreaLightFade` (bool, default true, live; off = every light at full intensity at any distance, the state of the probe the author looked at). Equator's three keys are profile-managed like its flare keys: the live entries are `Lighting (arena_equator Day)` and `Lighting (arena_equator Night)` (rows `true` / `1` / `true`), the plain section's entries are hidden. No existing key changed its default or meaning; no lamp default changed (Skybridge's lamp default stays 1.0).

**Log** (tag `[AreaLights]`, Debug; a Warning only for a real failure): `<key> built: rows=N built=N follow=N dead=N renderSourceDropped=N bigBoxes=N scaled=N meshes=builtin|own fade=on|off scale=S buildMs=X shader=Find|scan`, `<key> released: reason=gameStop|scene|key|failure lights=N buffers=M leftovers=K cleanupFailures=N keywords=restored`, `<key> not built: <code>; the map plays without area lights` (Warning).

**The pin that forbade this path** (`test_no_emission_cap_no_native_water_and_no_arealight_path`) is now an allowlist (`test_no_emission_cap_no_native_water_and_area_lights_only_through_the_one_path`): the class names `AreaLight` and `AreaLightManager` may appear only in the two client files above; `CullingAdvancedLightObject` stays banned everywhere; the probe's identifiers must not exist.

**Known difference to EFT, not modelled:** EFT's fade component turns a multiplier of 0 into 1 while an optic is enabled, so through a scope EFT shows lights beyond their fade distance at full intensity (and Railway Station's dead-fade row only then). The port keeps them off there, as before the feature. Whether that rule is wanted is the user's decision.

## Tests and gates (offline)

Three workflows, each with adversarial review: `v1-arealights-implement` (three packages with disjoint files, three reviewers, three fixers: no must-fix in code, the should-fixes applied), `v1-arealights-hostfix1` (findings F1 and F2 after the first host round) and `v1-arealights-hostfix2` (finding F4 after the second).

On the final tree, the lead's runs before the commit: client Release build with `-p:ArenaMapPortDllOnly=true` and server build with 0 warnings and 0 errors; `.NET` `Bestanden! Fehler: 0, erfolgreich: 4162` (4,070 before the feature); `validate_map_descriptors.py` `OK — 14 tools/maps descriptors, all 14 catalog registry entries, release All membership ...`; `validate_distribution.py` `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`; `make_release_zips.py --plan` `total: 486 dist files`; the agents' Python runs on that tree: `test_arealights_extraction`, `test_arealights_flag` and `test_railwaystation_shaders_lighting` `Ran 88 tests`, `OK` (the reviewer); `test_validate_distribution`, `test_release_zips`, `test_new_map_checklist` and `test_crowdless_maps` `Ran 309 tests in 524.432s`, `OK` (the data agent). A full Python run on this tree had NOT been done when this was written; the run on the commit tree is recorded in the section that follows the commit. (The full Python run on the previous commit `8b6b6ff`, which its record did not have yet: `Ran 4231 tests in 3400.217s`, `OK (skipped=92)`, the checkout unchanged from start to end.)

## Host rounds, GPU-2, 2026-11-29

Every raid: PMC, no bots, the clock set and stopped by the test hook. Stills (1920x1080, with and without the lights at the same pose, toggled by the live key) under ignored `analysis/screenshots/v1-arealights-ship/`; the percentages below are the change of the mean picture luminance against the picture without the lights.

### Round 1, the implementation as reviewed (12:56 to 13:27 the seven maps; Bay5, Fort, Ground Zero and the hideout until about 13:55)

Deploy: dry run `plan: 486 file(s), 9392.1 MB total -- 7 new, 2 to overwrite, 477 already identical`, then `OK -- 486 file(s) copied`; `gpu-run deploy-wait --server`: `9 file(s) identical on the host after 2.1 s ... server started`; `gpu-run start`: `17/17 identical`; EFT instance `4c83659e`, started 12:56:54. Eleven raids and the hideout in one process.

| Map | built line | what the pictures show |
|---|---|---|
| Railway Station | `rows=162 built=161 follow=0 dead=1 renderSourceDropped=0 bigBoxes=6 meshes=builtin fade=on scale=1 buildMs=17 shader=Find` | at 23:30 the same picture as the probe the author looked at, at six of the probe's seven poses (the lead's comparison list has six pairs: five of them 1.5 to 3.9 percent darker, the bridge equal; the probe drew the dead-fade row at full intensity, the shipped path does not build it; the seventh pose, taken in an exit flare's haze, was not repeated); at 12:00 plus 8 and 13 percent in the halls and plus 39 percent on the bridge, nothing blown out |
| Chop Shop | `rows=29 built=29 follow=12 ... buildMs=3` | small pools of cool light on the floor at the standing lab lamps, the gate signals glow in their colour; plus 2 to 6 percent at the hall poses |
| Bowl | `rows=31 built=31 ... buildMs=1` | at 23:30 next to nothing (0 to 2.5 percent); at 12:00 the shaded sides of a vehicle and a tarp near the fills are lifted (plus 4 percent at one pose); the stand lights are not visible from the pitch |
| Air Pit | `rows=39 built=39 ... bigBoxes=6 ... buildMs=24` | a cool wash on the hall roof and the aircraft (plus 26 and 27 percent by day at two hall poses, plus 10 percent inside the aircraft at night); the Chinese lamp lights the wooden gate under it |
| Iceberg | `rows=11 built=11 ... buildMs=1` | a faint cool wash in the pool hall (plus 7 percent); little at the west entrance (that pose stood in an exit flare's smoke) |
| Block | `rows=15 built=15 ... buildMs=1` | the chandelier rooms become readable (wallpaper, doors, furniture; plus 69 and plus 25 percent at two room poses) |
| Equator | `rows=5 built=5 follow=2 ... buildMs=0` | the capture point's green pool is stronger on the planters and the floor (plus 61 percent at that pose at night); the WC rooms: finding F1 |
| Bay5, Fort | no `[AreaLights]` line | no flag |

- **Teardown.** Every release line, by key and at the raid end, reads `leftovers=0 cleanupFailures=0 keywords=restored` (e.g. `arena_railwaystation released: reason=gameStop lights=161 buffers=104 ...`; with the fade on, a light at zero has no buffer, so the buffer count follows the camera position: 54 to 171 on Railway Station).
- **Live keys** (Railway Station): off then on rebuilds (`buildMs=9`); scale 0 gives the off picture; scale 2 plus 21.5 percent at one pose; fade off against on 0.3 to 0.5 percent at two poses.
- **Follow rows** (Chop Shop, read through the object inspector: `enabled` of the twelve owned lights): in a plain raid, where the gates are parked open, the six green lights are on and the six red ones off; with `Spawns/SpawnGateHold` (90 s) red on and green off during the hold and reversed right after the release (`[SpawnGates] parked 'LIGHT_4': 1 switch(es) in the open state ... (released)`). The second Chop Shop raid in the process built again. Equator's two capture-point lights are enabled in a plain raid (their mode object is active).
- **Cost**, measured on this first build only (161 lights on Railway Station) and on two maps, the game's frame limiter lifted for the series and put back afterwards (five samples of 300 frames, medians): Railway Station main hall 4.34 ms with the lights and 4.21 ms without (0.13 ms); Air Pit hall 5.15 and 5.04 ms (0.11 ms).
- **Other maps in the same process:** Bay5 and Fort without a line; vanilla Ground Zero after the ported raids: no line, no owned object, its own area lights draw as usual; the hideout opened in 9 s. 0 Warning or Error lines of the mod and 0 Unity Log entries that name the mod in the whole process.

**F1, Equator's negative lights.** `STENCILS/Respawn2_NegativeAreaLight (5)`, `STENCILS/WC_NegativeAreaLight (3)` and `(4)` (negative, white, intensity 0.2, no fade). With them the picture inside their boxes was flat black by day and at night, the first-person weapon included, with a hard edge and a colour cast at the box border. First fix: these three rows are not exported.

**F2, a scaled parent.** EFT draws a light's clip box and frustum with the transform's full matrix (`AreaLight.cs`, the draw matrix and the culling planes) and `Init()` resets only the light's own local scale, so a light under a scaled parent is scaled as a whole in Arena. Three Air Pit rows have such a parent (the Chinese lamps: 0.773, 1.4, 1.4); under the port's unscaled root they were the wrong size. Fix: such a row is built under an owned holder object that carries the row's scale; every other row is built as before.

### Round 2, with F1 and F2 (14:04 to 14:13)

Deploy: dry run `0 new, 2 to overwrite, 484 already identical` (the client DLL and Equator's data file); `gpu-run deploy-wait --game`: `8 file(s) identical on the host after 66.5 s · game restarted · build 17/17 identical`; EFT instance `7e861d29`.

- **Equator:** `arena_equator built: rows=2 built=2 follow=2 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=6 shader=Find`; the two WC poses at 12:00 show the rooms as they are without area lights (a direct pair with and without differs only where the rifle sways); the capture point plus 19 percent by day.
- **Air Pit:** `arena_airpit built: rows=39 built=39 ... bigBoxes=6 scaled=3 ... buildMs=2`; the object inspector shows three holder objects under the root, e.g. `.../Chinese_Lamp_1 (6)/AreaLight (4)|0` at (-43.762, 5.542, 40.864) with scale (0.773, 0.773, 0.773) and the light as its one child, and a `Chinese_Lamp_2` holder with (1.4, 1.4, 1.4). At the Chinese-lamp pose the lit region is tighter than in round 1 (plus 53 percent, the unscaled build plus 135 percent): the light falls on the upper frame of the wooden gate and fades downward instead of covering the whole back wall. The two `Chinese_Lamp_2` lights were not looked at by eye.
- **A scope** (Railway Station main hall, 23:30, an M700 with a 3-24x scope, aimed): the optic camera `BaseOpticCamera(Clone)` is enabled (field of view 8.33) and carries its own command buffers for the lights: 109 with the lights on, 27 with them off, 188 with the fade off (161 more than off). In the stills the lit tree trunk inside the scope has the same warm light as around the scope: no doubled or missing light, no artefact. Releasing by key removed every owned buffer from the optic camera too.

**F4, negative lights on Railway Station.** `WAITING_HALL/AREA_LIGHT/AreaLight (107)` (negative, intensity 0.37, a box of 14.6 x 4.4 x 3.8 m) and `(111)` (0.08). Standing in the walkable strip inside the first box at (-8.0, 6.0, -35.3): with the area lights on, the shelves and the wall inside the box were nearly black with a hard edge at the box border, the first-person weapon included, at 23:30 (minus 38 percent) and at 12:00 (minus 43 percent). The same picture as Equator's WC rooms, on a second map and in a room with a lit lamp. What was measured is the black box; the probable cause, inferred and not checked against Arena (nobody ran it): Arena's negative lights subtract a light contribution that the port's lighting does not have. **Negative lights are therefore never built** (the rule in "How it is built"; it replaces the per-map rule of F1). Bowl's one negative light (in the fan zone, no walkable floor near it) goes by the same rule; it was not looked at. The two Railway Station lights were part of the probe the author looked at; nobody had stood in that strip.

### Round 3, the final build (14:46 to 14:57)

Deploy: dry run `0 new, 3 to overwrite, 483 already identical` (the client DLL and the data files of Bowl and Railway Station); `gpu-run deploy-wait --game`: `8 file(s) identical on the host after 106.8 s · game restarted · build 17/17 identical`; the log of that process starts 14:46:22.

```
14:47:15.228 [AreaLights] arena_railwaystation built: rows=160 built=159 follow=0 dead=1 renderSourceDropped=0 bigBoxes=6 scaled=0 meshes=builtin fade=on scale=1 buildMs=17 shader=Find
14:49:09.168 [AreaLights] arena_railwaystation released: reason=gameStop lights=159 buffers=74 leftovers=0 cleanupFailures=0 keywords=restored
14:49:49.969 [AreaLights] arena_bowl built: rows=30 built=30 follow=0 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=3 shader=Find
14:50:31.674 [AreaLights] arena_bowl released: reason=gameStop lights=30 buffers=8 leftovers=0 cleanupFailures=0 keywords=restored
14:51:19.192 [AreaLights] arena_autoservice built: rows=29 built=29 follow=12 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=2 shader=Find
14:51:45.269 [AreaLights] arena_autoservice released: reason=gameStop lights=29 buffers=24 leftovers=0 cleanupFailures=0 keywords=restored
14:52:30.764 [AreaLights] arena_iceberg built: rows=11 built=11 follow=0 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=0 shader=Find
14:52:57.405 [AreaLights] arena_iceberg released: reason=gameStop lights=11 buffers=16 leftovers=0 cleanupFailures=0 keywords=restored
14:53:43.764 [AreaLights] arena_yard built: rows=15 built=15 follow=0 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=1 shader=Find
14:54:10.231 [AreaLights] arena_yard released: reason=gameStop lights=15 buffers=14 leftovers=0 cleanupFailures=0 keywords=restored
```

- **Railway Station:** the waiting-hall strip of F4 is evenly lit at 23:30 (plus 70 percent against the picture without the lights) and at 12:00 (the picture without the lights within 3.5 percent); the main hall and waiting hall poses of round 1 are unchanged (0.1 percent).
- **Bowl:** 30 lights; the day pose of round 1 as before.
- **Chop Shop, Iceberg, Block:** one raid each, lines as above (their data did not change after round 1). **The final build did not run on Equator, Air Pit, Bay5 or Fort:** Equator and Air Pit ran on the build of round 2 (the final build differs from it in the parser's refusal of a negative row and in the data files of Bowl and Railway Station), Bay5 and Fort on the build of round 1.
- **Vanilla Ground Zero and the hideout** after the five ported raids of that process: no `[AreaLights]` line and no owned object; the hideout opened in 8 s.
- 0 Warning or Error lines of the mod and no Unity Log entry that names the mod in the process. (The same two scans were made for the process of round 1; for the short process of round 2 only the mod's own lines were read, none at Warning level.)

## What changes for a player, per map

This changes the picture of six RELEASED maps and belongs into the 1.0.0 changelog and note (umbrella S10):

- **Equator:** the capture point in the atrium has a stronger green pool on the planters and the floor. Nothing else.
- **Air Pit:** a cool wash on the hall roof and the aircraft (seen); the Chinese lantern lights the wooden gate under it (seen at one of the three lanterns); sixteen small warm lights at lamps and two more lantern lights (built, not looked at).
- **Bowl:** by day the shaded sides of objects near the 22 fills are a little lighter (seen at one pose); at night next to nothing at three poses; eight lights high in the stand (built, not visible from the pitch).
- **Iceberg:** a faint cool wash in the pool hall (seen); eight warm lamp lights at the west entrance and one atrium light (built, not seen from a clean pose).
- **Chop Shop:** small pools of cool light on the floor at the standing lab lamps (seen); the gate signal lights are red while the gates are held and green after the release (read from the lights' enabled state; the green glow was seen once, in the released state); seven garage lights (built, not looked at).
- **Block:** the rooms with chandeliers are lit instead of black (seen in two rooms).
- **Railway Station (new in 1.0.0):** warm accents on the halls' walls, planters and shop fronts; the bridge is brighter by day (plus 39 percent at one pose) and at night as in the probe.
- **Bay5 (released) and Fort (new in 1.0.0):** no area lights, so nothing changes.

## Not checked

- The author has seen only Skybridge at night with the probe. No other map and no day picture has been seen by the author; "approved" may be written for nothing here.
- Arena's own picture: nobody ran Arena. This is Arena's data through EFT's renderer, not a proven copy of Arena's look; at the port's lamp multiplier of 0.5 on six maps the area lights are relatively stronger against the lamps than at 1.0 (inferred; Arena's balance is unknown).
- By eye: Bowl's stand lights from the stands and its removed negative light's place; Air Pit's sixteen lamp lights and the two `Chinese_Lamp_2` lights; Iceberg's west entrance from a clean pose; Chop Shop's gate signals during a hold (read through the inspector, one still in the released state); Equator's capture point in a mode that changes the object.
- A scope beyond a light's fade distance (the optic rule is not modelled); only one scope view was taken.
- Bots, a fight, an ArenaMode match, a respawn or a replaced game camera (the `camera changed` line was not provoked), rain and fog with the lights, a shot destroyable lamp (its area light stays lit: Chop Shop's lab lamps, Block's chandeliers).
- The fallback paths on a host: own meshes, the shader scan, a missing or invalid data file (one Warning, the map plays without the lights), the 60 s wait timeout.
- Player mode (DeveloperMode off): the keys take their defaults there; the host runs a developer configuration.
- Cost on five of the seven maps, at other graphics settings and on other machines; Fika.
- The flag `flag34` of the Arena record (1 on 32 rows) is undecoded and ignored.
- Coverage of the builds: the cost comes from the first build and two maps; the final build ran on five maps (Railway Station, Bowl, Chop Shop, Iceberg, Block), not on Equator, Air Pit, Bay5 or Fort.
- What was read and not seen: the follow rows (Chop Shop, Equator's capture point) and Air Pit's holders were read through the object inspector; each kind of light was looked at in one or two places only.
- The stills were looked at by the lead; of the shipped path the user has the six pictures sent with the report and nothing else.

## Host notes

- The test profile on GPU-2 carries an M700 with a 3-24x scope (equipped from its stash for the scope check) and has about 4,800 roubles: `gpu-run leave` stops at the treatment screen (`APPLY is disabled`) after a disconnect. Either click NEXT there, or leave a raid through an exit with full health (`uibridge_hook health part=all value=100`, then `uibridge_teleport place=exfil:pmc:<name>`), which needs no treatment.
- The frame limiter of the game was lifted for the cost series through EFT's graphics settings and put back (`Application.targetFrameRate` 120 in a raid).

## 2026-11-29 - After the commit: the records review, the committed build on the host, the full Python run

The work above is commit `872db46`.

- **Records review before the commit** (workflow `v1-arealights-records-review`, two read-only reviewers: facts against the evidence, wording and project rules): 22 findings (several of them the same from both), applied before the commit except one remark about the numbering inside the extractor's docstring. The main ones: the probe pictures were called "approved" (the user's sentence says they look better, nothing about single poses); the lead's decisions (negative lights, the scaled parent, the scope rule) stood beside the user's quote without being named as the lead's; the per-map list for a player said more than the host had shown; which map ran on which build was not stated; the cause given for the negative lights is an inference.
- **The committed build on the host.** Client and server DLLs rebuilt from `872db46` (`test_dll_versions` OK, `DISTRIBUTION_OK 9 maps 27 bundles 5 grass bundles 9 sidecars encrypted`); deploy: dry run `0 new, 2 to overwrite, 484 already identical` (both DLLs), `OK -- 486 file(s) copied`; `gpu-run deploy-wait --server --game`: `2 file(s) identical on the host after 72.2 s · server stopped · game restarted · build 17/17 identical`; EFT instance `ac52d13b`, started 15:22:29, `Plugins (maschine-*): 17 — 17 identical (VM build = host disk = loaded)`. The two maps the final build of round 3 had not run, PMC without bots:

```
15:23:39.989 [AreaLights] arena_equator built: rows=2 built=2 follow=2 dead=0 renderSourceDropped=0 bigBoxes=0 scaled=0 meshes=builtin fade=on scale=1 buildMs=7 shader=Find
15:24:12.089 [AreaLights] arena_equator released: reason=gameStop lights=2 buffers=4 leftovers=0 cleanupFailures=0 keywords=restored
15:24:56.444 [AreaLights] arena_airpit built: rows=39 built=39 follow=0 dead=0 renderSourceDropped=0 bigBoxes=6 scaled=3 meshes=builtin fade=on scale=1 buildMs=12 shader=Find
15:25:31.202 [AreaLights] arena_airpit released: reason=gameStop lights=39 buffers=63 leftovers=0 cleanupFailures=0 keywords=restored
```

  0 Warning or Error lines of the mod and no Unity Log entry that names it in that process. So every one of the seven maps has run on the final code (five on the build of round 3, Equator and Air Pit on the commit build, which differs from it in comments only); Bay5 and Fort (no lights) ran on the build of round 1 only. No picture was taken on the commit build.
- **Full Python suite on `872db46`** (started 15:19:57, ended 16:18:21, the checkout at that commit and clean at both ends): `Ran 4307 tests in 3481.725s`, `OK (skipped=92)` (4,231 on `8b6b6ff`).
- Nothing is pushed; `main` and `origin/main` are `3fc4202`.

## 2026-11-30 - The author's sentence on the lights

User, 2026-11-30, the first sentence of the message quoted in [airpit-release.md](airpit-release.md) (section of that date): "ja ich denke die lichter passen
alle." The report of 2026-11-29 had asked the author to look at the released maps with the area lights. The sentence says "die lichter" and does not use
the word area lights: taking it as the answer to that question is the lead's reading (the report and the question exist only in the lead's session).

- Read that way it covers the area lights as a whole, in the author's own hedged words ("ich denke"). It names no map, no single light and no time of day; the
  rest of the message mentions Air Pit and Iceberg for other lamps, and where the author looked at the area lights is not stated.
- It does not speak about the two decisions of the lead that were reported with the question (negative lights are never built; EFT's scope rule of the fade
  is not modelled). The offer to build the scope rule is still unanswered.
- For texts: use the author's own words (the author thinks the lights all fit); nothing about single maps, single lights, the scope view or cost. Whether a
  release text says so at all is the user's call.

The same message led to two emission changes that are NOT area lights: Air Pit's emission cap default 2.6 ([airpit-release.md](airpit-release.md)) and the
local emission cap of Iceberg's two spawn chandeliers ([iceberg-release.md](iceberg-release.md)). Neither changes an area-light row, key or file; the
chandeliers lie in no area-light box.

## 2026-11-30 (later) - The scope rule stays unmodelled

To the lead's question whether EFT's scope rule of the fade should be built (with an optic enabled, a fade multiplier of 0 becomes 1) the user answered
(2026-11-30): "lohnt sich das? war mir zumindest bisher nie aufgefallen". A question back, not a decision; the author has not noticed the difference. The
lead decided that it stays unmodelled in 1.0.0 (it matters only when a magnifying optic looks at an area light beyond its fade distance) and reported that;
the release texts name it as a known deviation. Record of the message: [final-audit-20261130.md](final-audit-20261130.md).
