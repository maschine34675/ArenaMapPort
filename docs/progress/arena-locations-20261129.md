# Arena's locations in the installed build, and Sawmill (2026-11-29)

Read-only census (workflow `v1-arena-map-census-sawmill`: five scouts, three skeptics who re-measured the load-bearing facts, one synthesis; scratch under ignored `work/tmp/v1-author/`). Source: the installed Arena 0.6.2.0.48473 on the VM, all 36 preset bundles under `StreamingAssets/Windows/maps` resolved against the 388 BuildSettings scenes. Asked by the user on 2026-11-29: "Was hat es außerdem mit Sawmill auf sich, ist das eine fertige, spielbare map?" It also closes the open point of decision 22 in [PLAN-1.0.0.md](../PLAN-1.0.0.md) (what Factory, AirPit2 and Sawmill are is reported to the user first).

## Sawmill

- **Measured.** `arena_saw_preset.bundle` (ServerName `Arena_saw`; modes TeamFight, Coop and LastHero) names 13 scene entries, 12 unique paths, all under `Assets/Content/Locations/Arena_Woods/` (seven base scenes, a TeamFight set and a LastHero set; the list is in [remaining-maps.md](remaining-maps.md), "Saw: exact unavailable source"). **None of the 12 is in the build:** no BuildSettings entry, no level file, no scene bundle. Every other Arena preset resolves completely, except Draft, which misses one sound scene. The only `Arena_Woods/` scene in the build is index 151, `Arena_Woods_LastHero_Culling` (6,436 B, a stub that no Sawmill preset references).
- **What the install does hold for it:** a location name row and a description row in en, ge and ru, the UI key `Arena_saw`, a banner, a loading screen, four menu backgrounds, an own icon set in the map art table (the identity scout's measurement of `resources.assets`), and `AudioBakeData/arena_woods_sound.audiobakedata` (4,872,584 B, not decoded). Draft has no name row, no description row and no art of its own by the same measurement.
- **So in this install Sawmill is a registered location without level data.** It cannot be loaded, examined or ported. Whether it is an original layout or re-used Woods content, how large it is and whether it has a terrain cannot be established: there is no scene to read.
- **Public sources** (secondary; read on 2026-11-29; not part of the measured facts): the official Arena news post "Balancing changes to Escape from Tarkov: Arena" of 22 December 2023 lists Sawmill among the locations whose TeamFight capture time changed, so the map was live in Arena then; a fan wiki (last modified 2026-10-01) marks it as currently removed. Both pages were fetched again by the lead the same day. Not re-read (the identity scout's search summaries only): other fan sources that say it was taken out of the selection for rework, with two different dates (December 2024, April 2025). The identity scout also read the user's five region-map screenshots of 2026-10-13 (client 0.6.0) and found no Sawmill pin on any of them.
- **Consequence.** Not a candidate for 1.0.0 or for any release from this install. If a later Arena build ships the scenes again, it starts like any new map, with a survey; the pipeline has a terrain converter that built the September Woods proxy and never ran on a host, so an outdoor terrain map needs a spike before any estimate.
- **Trap kept:** the Catalog's parked `Woods` row names `Arena_Woods_Scripts` as its Scripts scene, which is a Sawmill path that is not in the build (the New-Year Woods scripts scene is `Arena_Woods_LH_Scripts`). The row is a parked spike identity and was not changed.

## The other locations

| Location (ServerName) | What the data shows | Modes in the preset | Port |
|---|---|---|---|
| Equator, Bay5, AirPit, Bowl, Iceberg, AutoService, Yard, Prison, RailwayStation | complete scene sets with light, sound and AI scenes | TeamFight on eight of them; Iceberg has BlastGang, CheckPoint and OverRun only | the nine maps that ship |
| Custom (`Arena_Custom`, folder `Arena_NY_Custom_LH`) | New-Year LastHero variant; main scene 90.4 MB | LastHero, OverRun | Catalog, left out by the user |
| Shoreline (`Arena_Shoreline`, folder `Arena_NY_Shoreline_LH`) | New-Year LastHero variant; main scene 145.5 MB | LastHero, OverRun | Catalog, left out by the user |
| Woods (`Arena_Woods`, folder `Arena_NY_Woods_LH`) | New-Year LastHero variant; main scene 94.2 MB; NOT Sawmill | LastHero, OverRun | Catalog, left out by the user |
| Factory (`Arena_Factory`) | a small map: main scene 3.0 MB, base DesignStuff scene 1.9 KB, AI 1.0 MB, one ShootOut mode scene of 0.2 MB | ShootOutDuo only | Catalog, never built for release |
| AirPit2 (`Arena_AirPit2`) | a variant: main scene 2.6 MB, Scripts 31 MB, CheckPoint scene 2.3 MB; no TeamFight | CheckPoint, OverRun | Catalog, never built for release |
| Sawmill (`Arena_saw`) | preset, texts, art and a sound bake; NO scenes | TeamFight, Coop, LastHero (preset only) | not in the Catalog; cannot be ported from this install |
| Labs Replica (`Arena_LabsReplica`) | scenes present (main 7.6 MB, light 2.9 MB, AI 1.2 MB); sound bake of 107 B (empty); not assessed further | LastHero only | not in the Catalog |
| Draft (`Arena_Draft`) | no map of its own: Labs Replica's scenes plus mode scenes of Iceberg and Factory, one sound scene missing, no texts or art of its own | several, through other maps' scenes | not in the Catalog (development leftover, inferred from the composition) |
| `Arena_Bay5_Dev`, the Bay5 tournament preset, `arena_preset` | a development variant and a layout variant of Bay5; three stub scenes of 796 B | CheckPoint, OverRun (the Dev variant) | not in the Catalog |

- Build scenes that no preset lists (what they are is not established): `Arena_TEMP`, a shooting range and a tutorial, `Arena_Airpit_new` (main scene 55 MB), three tactical-map scenes, temporary and loot scenes of AutoService and Train, `Arena_Yard_LastHero`.
- The method behind "New-Year LastHero variant of a vanilla map" for Woods and Custom is a name comparison of the scene objects with EFT's maps (Woods 96.0 percent, Custom 86.9 percent shared GameObject names; the origin scout's figures, not re-measured by a skeptic), not a geometry comparison; Shoreline was not compared that way.

## Not established

Why Sawmill's scenes are absent (cut, held back or stripped); whether Arena's backend offers Sawmill today; what the 4.87 MB sound bake and the suffixless `ArenaGrassPrefabs.pcl` (12,839,352 B by a skeptic's directory listing) belong to; Labs Replica's quality (its 107 B sound bake is the census scout's file size) and whether it, Draft or Factory can be reached in the live client; the fan sources' dates.
