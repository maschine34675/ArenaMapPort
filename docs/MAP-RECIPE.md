# Map recipe — bringing a built map to Equator's level

The nine maps that ship (Equator, Bay5, AirPit, Bowl, Iceberg, Chop Shop, Block, Fort and Skybridge) are built and staged (`docs/progress/remaining-maps.md` covers the earlier ones). What Equator has on top
is authored per-map data plus a host raid per step. The client repairs (AI holders, voxel grid, patrol ways,
brain tables, APBS/SAIN shims, spawn placement, booth doors, ballistic twins) are map-agnostic and need no
code change; they read the descriptor and the sidecars below.

## 0. Prerequisites

- The map is in `ArenaMapRegistry` (Shared) and has `tools/maps/<stem>.json`; its bundles are in
  `work/build/<stem>/` (Equator: `work/build/full/`) and staged in `dist/`.
- A first plain raid on the host has been done (visual/collision baseline; watch for the solid-white-block
  collision class from `docs/progress/fix-enabled-state.md`). Terrain maps (Custom, Shoreline, Woods) still
  owe this first raid.

## 1. Spawn markers — `tools/maps/<stem>.bots.json`

Read by `tools/server/make_base_json.py` (`apply_bots`, `apply_boss_waves`) into the map's `base.json`
(`SpawnPointParams`, `waves`, `BossLocationSpawn`, `BotMax`, `OpenZones`). Positions are world coordinates
from the scene dump (`work/extract/<stem>/scenes/*.json`; compute world positions through the parent
chain, see `AGENTS.md` Layout) or from `uibridge_player` while standing there.

```json
{
  "_comment": "why these points; date; host test that confirmed them",
  "zone": "BotZone_Main",
  "max_bots": 8,
  "player_spawns": [
    { "id": "arena_<stem>-player-all", "name": "SpawnPoint_Player_All", "sides": ["All"],
      "position": [-4.5, 0.1, 38.5], "rotation": 180.0, "radius": 5 }
  ],
  "bot_spawns": [
    { "id": "arena_<stem>-bot-atrium", "position": [0.0, 0.2, 2.0], "radius": 30, "categories": ["Bot", "BotPmc"] }
  ],
  "waves": [ { "time_min": 10, "time_max": 30, "slots_min": 2, "slots_max": 3 } ],
  "boss_waves": [
    { "boss_name": "pmcUSEC", "escort_type": "pmcUSEC", "boss_zone": "BotZone_Main", "boss_chance": 50,
      "escort_amount": "0,0,0,0,2,2,2,1,1,1,1,1,0,2,3" }
  ]
}
```

- `player_spawns`: one per side you want (`All`, `Usec`, `Bear`); the client stamps the map's
  `InfiltrationName` onto Player-category points (`SpawnInfiltrationRepairs`). Keep every Player row at least
  2.5 m from the edge of an exit box (since 2026-11-12; before, 10 m from any exit box: the exits now stand in the team
  pockets, so a plain-raid spawn is a few metres from an 8 s exit by design, rule R3/R4 in section 2) and out of
  enclosed props — `SpawnPlacementRepairs` moves a boxed-in point but cannot judge a narrow niche; walk it.
- `bot_spawns`: the Bot rows. ArenaMode picks a bot's spawn only among rows farther than 25 m (3D) from the
  player, so a map needs rows spread over the whole play space: aim for at least 5 rows farther than 25 m from
  every walkable cell outside the pockets (Tactical needs five distinct coordinates), 16 to 24 rows in all (the tool's defaults), and
  at least 6 usable positions for the pickups. `tools/validate/spawn_coverage.py` measures that on the built
  NavMesh and proposes rows (`--stem <stem> --package work/extract/<package>`); `--check` verifies the committed
  layout (`tools/tests/test_spawn_layout_rules.py` runs it for the nine maps (Yard, Prison and Railway Station are listed in `spawn_coverage.PENDING_DONOR_MAPS` until ArenaMode adopts a donor row); add the map to its `LAYOUTS` table).
  Take Arena's own markers first (LastHero markers, AI core and born points, CheckPoint stage markers), mesh fill
  points only where none passes. **Rows are appended, never changed:** an existing row keeps its id, position,
  radius and order, and ArenaMode pins one donor row per map by id and exact floats (AGENTS.md, Traps "Spawn rows
  and pocket exits"). New ids are `arena_<stem>-bot-<suffix>` (the tool names a native row after its source: `core-<id>`, `born-<n>`, `lasthero-<n>`, `stage-<side>-<n>`, fill rows `fill-01`..), categories exactly `["Bot", "BotPmc"]`
  (`BotPmc` for PMC squads), zone `BotZone_Main`, radius 25, never the prefix `arena-<map>-tdm-v1-`. Each row on
  the play component of the built NavMesh with the clearance the map's test demands (1.35 m on Iceberg and Chop
  Shop), outside both pocket footprints by 1.5 m and 2.5 m from every gate footprint; do not put points on
  decorative floors outside the NavMesh volume (Equator's upper rings). Patrol ways: a map with `patrol_ways` in
  its `<stem>.ai.json` keeps them whatever the row count; only a map without (today Iceberg) gets its ways built
  from the rows (`PatrolWayRepairs`, one way per NavMesh-connected component, up to 8 points per way), where six
  well-spread ground-floor points gave visible patrols on Equator and more points make a denser patrol graph.
- `waves`: scav waves (Savage/assault), `slots_*` bots per wave, `time_*` seconds after raid start.
- `boss_waves`: PMC squads are `BossLocationSpawn` entries with `BossName` pmcUSEC/pmcBEAR (Factory's
  shape, `Time -1`, `IgnoreMaxBots true` — they do not count against `max_bots`); `boss_zone` names the
  zone explicitly. Leave the list empty for scavs only.

## 2. Exits — `tools/maps/<stem>.exits.json`

Read by `make_base_json.py` (`apply_exits`) into `base.json` `exits`; the client authors the matching
`ExfiltrationPoint` objects at raid start (`ExfilRepairs`) and lights a smoke signal on each
(`ExfilSignals`). The descriptor's `Exits` array must mirror this file (test
`BaseJsonTests.Exits_DescriptorMirrorsSidecar` for Equator; add the same test for the new map).

```json
{ "exits": [
  { "name": "<Map> North Gate", "position": [2.0, 0.1, 46.0], "box_size": [4.0, 3.0, 4.0], "rotation": 0.0,
    "exfiltration_time": 8, "chance": 100, "type": "Individual" }
] }
```

Place the box on real floor (the client samples the NavMesh within 6 m and logs `NotPresent` if it fails).
**Where (rule R3, 2026-11-12, [spawn-rows-and-pocket-exits.md](progress/spawn-rows-and-pocket-exits.md)):** one exit per
team pocket, the box centre inside the pocket's initial spawn-bound footprint (`<stem>.modes.json`), every Player row at least 2.5 m
from the box edge, floor under the centre and no solid in the box between floor+0.3 and floor+2.5. The green flare then marks the
team's start area in a mode that disables extraction (ArenaMode). The two listed exceptions are Air Pit's South Gate (a pocket-mouth
exit, nearest box edge at most 1 m outside the footprint) and Equator's South Gate (touches the booth's elevator frames); any other
exception needs a reason in the sidecar comment and in `test_spawn_layout_rules.py`. Consequences (R4): in a plain raid a player
spawns a few metres from an 8 s exit, and an exit behind a held gate cannot be reached until the mode plugin releases the gates.
This replaces the earlier "on the far side of a spawn zone, 10 m from the nearest spawn". `name` doubles as the locale key
(`ApplyExitLocale`) and ArenaMode lists Equator's names, so a moved exit keeps its name. ArenaMode does not need exits; they are the way to
end a test raid on foot and, in a team mode, a marker for the spawn area.

Changing an exit: the sidecar and the descriptor's `Exits` change in one commit, `base.json` is regenerated (`make_base_json.py`;
a server restart), the exit lines of the DynamicMaps pack (two `StaticMarkers` in
`ArenaMapPort_<Map>.jsonc`) must be moved and the pack redeployed (`-DynamicMapsPackage`), and the score-monitor rows
(`<stem>.monitors.json`) are checked against the new box (Equator's booth screens are read from inside an exit box). The mirror tests:
`BaseJsonTests.Exits_DescriptorMirrorsSidecar` for Equator; add the same for the new map (each map has a `<Map>MapTests`; Bowl's are
`ExitTransformsMatchTheSidecarAndServerEligibility` and `SpawnPointsWavesAndSquadsMatchTheBotsSidecar`, with `tools/tests/test_bowl_spawns.py`).

## 3. Barriers the client must open — `opened_barriers` in `tools/maps/<stem>.json`

Arena closes spawn areas per round with sliding booth doors (`Door_Sliding_Respawn*`, generic — opened on
every map by `BoothDoorRepairs`) — since 2026-10-17 every such part is registered with `SpawnGates`, so a mode plugin can hold the enclosures closed and release them later (docs/progress/spawn-gates.md), `SPAWN_BOUND*` boxes (generic — `SpawnPlacementRepairs`). Equator's FCK roller shutter
(`equator_roller_shutters_02 (9)`) was an `opened_barriers` entry until 2026-10-23 and is not any more: Arena never opens it (it walls
it off with `LevelBorder (83)`), the spawns stand on Arena's own markers behind the booth doors and the shutter is a baked wall
([equator-booth-spawns.md](progress/equator-booth-spawns.md)), so Equator's list is empty. Anything map-specific goes into
`opened_barriers` as a hierarchy path (object
names repeat), mirrored by `ArenaMapDescriptor.OpenedBarriers` (test `OpenedBarriers_DescriptorMirrorsSidecar`).
`BakeNavMesh` excludes the same objects from the NavMesh sources, so a new entry means a bundle rebuild.
Find candidates with the in-game F10 inspector (aim at the obstacle) and the scene dump. A path may be a single
segment: a bare name addresses the scene root object itself (AirPit: `BUS_DOORS`, `PASSPORT_CONTROL_DOORS`).

Two rules since 2026-10-23 (Bay5's gates, [equator-booth-spawns.md](progress/equator-booth-spawns.md)):

- A path that exists twice (two sibling objects of one name: Bay5's `OLD_WAREHOUSE_DOORS/Gates_Depot_Frame`, the gates at world
  (50.574, -3.895, 7.525) and (69.045, -3.883, -6.317)) is listed ONCE and means EVERY instance. The client opens every instance
  (`BoothDoorRepairs.FindAllByPath`; `FindByPath` still returns the first one, for `LampFillRepairs`' template lookup). The bake
  resolves every instance (`BakeNavMesh.FindAllInstances`) when the barrier's pose rows carry `at`, and the first one (`Transform.Find`)
  for a barrier without rows, as before. The descriptor stays free of duplicate strings (`Distinct` is tested) and a door pose tells
  the instances apart by its `at` (3a). No other opened barrier of Equator, Bay5, AirPit or Bowl has a repeated path (resolved offline
  on the four packages, 2026-10-23), so nothing else changes. The offline mirror `port_colliders.resolve_barriers` still takes the
  first instance.
- A barrier that has pose data (3a) keeps every part WITHOUT a pose standing as structure (Bay5's `Telfer_Help` posts next to the
  frames) and only the posed parts move; the bake drops only the posed parts' subtrees and bakes the rest as walls. A barrier without
  any pose keeps the old rule: every part whose name does not contain `frame` is switched off and left out of the bake.

Two optional spawn-gate keys (2026-10-17; mirrored by `ArenaMapDescriptor.StartGates` / `HeldGates`; a map that declares
`held_gates` must also declare `start_gates`) and three optional bake-only keys (PLAN-AIRPIT item 8; Equator and Bay5 carry
none of the five, so their bake is unchanged), mirrored by `ArenaMapDescriptor.NavMeshBakeExclusions` / `BakeBounds` /
`NavMeshBakeLayers` and checked by `validate_map_descriptors.py` (shape and drift) and `AirPitMapTests`:

- `start_gates`: the subset of `opened_barriers` a mode plugin may hold closed through `SpawnGates` (offered to it before
  the raid-start opening; AirPit: `BUS_DOORS` only). Empty or absent = every opened barrier is offered (Equator, Bay5).
- `held_gates`: the subset of `opened_barriers` that stays CLOSED at raid start in every mode, sealed for bots by
  `SpawnGates`' carvers from the NavMesh install on, and opened only by `SpawnGates.Release` (AirPit: the passport control
  `PASSPORT_CONTROL_DOORS` + `PASSPORT_CONTROL_EMISSIVE`, the gate of its original north team box). Disjoint from
  `start_gates`. The bake drops both kinds through `opened_barriers`; sidecar and C# descriptor change in one commit.
- `navmesh_bake_exclusions`: hierarchy paths (same syntax) whose whole subtree, the listed object included, is dropped from
  the NavMesh sources while staying active at runtime. For props that stay but that Arena's own NavMesh walks through and
  that cut a route (AirPit: two closed ramen shops, a roll-door, a fence panel). Anything the client DISABLES at runtime
  (at raid start, or on a mode plugin's release for a held gate) is not listed here: it belongs in `opened_barriers`. A
  path that matches nothing fails the build.
- `bake_bounds`: `[min_x, max_x, min_y, max_y, min_z, max_z]`, the bake volume instead of the renderer union (which spans
  kilometres when far scenery sits in the gameplay scene).
- `navmesh_bake_layers`: layer indices the bake may collect instead of "every layer but Water" (AirPit: Arena's own
  NavMeshSurface mask 9, 11, 13, 18, 30). Non-trigger boxes on the Triggers layer (13) and the LevelBorder layer (29) are
  still dropped.

Find the objects with `python tools/validate/navmesh_diff.py --package work/extract/<package> --descriptor tools/maps/<stem>.json
--points tools/maps/<stem>.bots.json --points tools/maps/<stem>.exits.json` (AirPit adds `--live-core-points`). The Arena
NavMesh source defaults to AirPit's; `--map bowl` selects another row of `ARENA_SOURCES` (NavMeshData, NavMeshSurface layer
mask, AI scene, default package), `--plan tools/extract/plans/<stem>.json` takes the AI scene from the plan's `ai` role (the plan of a map that has its own row
must go with that row's `--map`; the tool refuses the mix), and
`--assets`/`--path-id`/`--arena-layer-mask` override single values. The oracle reads the NavMeshData in WORLD coordinates
(its `m_Position`/`m_Rotation` are applied; Bowl's is a 90 degree yaw, AirPit's the identity), so a new map needs nothing
beyond its table row. Its greedy list names the smallest set of props whose
exclusion joins all probe points; `--descriptor` applies the barrier and exclusion lists above (held gates included;
`bake_bounds` is not modelled).

### 3a. Door poses — `tools/maps/<stem>.doors.json` (optional: Bowl, Equator, Bay5, AirPit)

Some barriers are not static in Arena: an `Animator` plays a Mecanim clip that moves the gate parts, or Arena's DOTween script
`DotAnimator` tweens them to an end value (Equator's booth doors, Bay5's rollers and depot gates, AirPit's passport leaves; schema 2,
2026-10-23: the decode, the `source`, `ease`, `curve` and `at` fields and the lookup API are in [door-poses.md](progress/door-poses.md);
the `switch` rows, repeated part names and the static-pose borrow of AirPit, 2026-10-24, are described below). Bowl is the clip case
(the BTR reverses out of
its slot, the ambulance drives out of its bay, the army gate's leaves swing open, the second gate's leaf slides 3.8 m sideways onto
its rail; it does NOT sink: the parent is rotated -90 degrees about x, so the clip's local y is a horizontal world direction and the
leaf keeps its world height). The raid-start opening
used to hide these parts; the sidecar carries the OPEN END pose of every node a clip moves, next to its closed pose, so the client
can park the part in its open position instead (user decision 2026-10-22). Read a pose in the frame of the node's parent, not as a
world direction: a "local y" number says nothing about up or down until the parent chain is known (compute the world pose through
the scene hierarchy before describing a motion in prose). Before adding a map, check whether it has any:
`tools/extract/extract_door_poses.py` lists the Animators and DotAnimators below the map's `opened_barriers` (AirPit's three bus-door
Animators use a controller with no clip, so the clip path reports them as ignored; their open pose is the static back row's, see
"Borrowed rows" below). Full method, table and limits: [docs/progress/door-poses.md](progress/door-poses.md).

```powershell
python tools/extract/extract_door_poses.py --map arena_bowl --arena auto --package work/extract/bowl-native-v2 --output tools/maps/bowl.doors.json --csharp
python tools/extract/extract_door_poses.py --map arena_airpit --package work/extract/airpit-native-v10 --output tools/maps/airpit.doors.json --csharp
python tools/validate/validate_map_descriptors.py       # must print OK
```

The sidecar is generated output: never edit it by hand. A new map needs a row in `MAP_SOURCES` (Mecanim clips) or `DOT_SOURCES`
(DotAnimator scans, borrowed gates; scene name, descriptor), the scene in `tools/bundle/key-sources.json` (that is where the level
index comes from) and a Windows install of Arena with UnityPy. Shape:

```json
{ "schema_version": 2, "key": "arena_bowl",
  "source": { "scene": "Arena_Bowl_TeamFight_DesignStuff", "level": 48, "assets": "sharedassets48.assets", "arena_version": "0.6.1.0.48206" },
  "poses": [ { "barrier": "DOORS_SPAWN_A", "part": "BTR_82_closed", "node": "", "clip": "BTR_82_Respawn_Animation", "source": "clip",
               "seconds": 7.683, "ease": "smoothstep", "curve": null, "at": null,
               "closed": { "position": [51.182, -0.035, -21.498], "euler": [-90.0, 0.0, 83.511] },
               "open":   { "position": [45.61, -0.04, -22.14],   "euler": [-90.3, 266.474, -182.962] } } ] }
```

- `barrier`: an `opened_barriers` path. `part`: the barrier root's direct child (the object `BoothDoorRepairs` deactivates; a part whose
  name contains "frame" is never hidden and never listed). `node`: the transform path below the part that the clip animates, `""` = the
  part itself. Positions and euler angles are LOCAL to the node's parent (`localPosition` / `localEulerAngles`); euler angles are the
  clip's own raw values (multi-turn spins survive), to be interpolated component-wise (a `dotanimator` or `borrowed` row is interpolated
  as a quaternion slerp between the two euler triples instead). `at` is null or the WORLD position of the barrier root instance: it tells
  repeated hierarchy paths apart (Bay5's two depot gates, Equator's booth assemblies).
- One entry per animated node whose open pose differs from its closed pose by more than 1 cm or 1 degree. The closed pose is the
  scene's own local transform (cross-checked against the clip: 2 cm / 1 degree warning, 10 cm / 5 degrees stop); the open pose is the
  clip's value at its stop time. The open clip of a controller is the one whose name does not end in "closed".
- Mirrored by `ArenaMapDescriptor.DoorPoses` (`ArenaDoorPose[]`, empty on a map without poses; `DoorPosesOf(barrier, part)` returns one part's
  poses, the part itself first; the position-aware overloads `DoorPosesOf(barrier, part, x, y, z)` and `DoorPosesOfBarrier(...)` are in door-poses.md). `validate_map_descriptors.py` checks the sidecar's schema, that every barrier is an `opened_barriers`
  entry, a booth assembly root (Equator) or a lamp group (every row a switch row, no gate of any role, see below), and that sidecar and
  registry carry the same poses in the same order with the same numbers; `BowlMapTests` does the same in C#
  and `test_door_poses.py` pins that the registry holds exactly the text `--csharp` prints. A map with poses must keep the sidecar and
  the C# literals in one commit. Re-run the tool after an Arena update (the real-data test fails if the installed clips changed).
- **Switch rows** (AirPit's passport lamps, 2026-10-24). A DotAnimator element of kind 3 is a SetActive: the sidecar row carries the
  optional key `"switch": {"closed": <bool>, "open": <bool>}` and nothing else changes shape. `closed` is the target node's own active
  state in the scene, `open` is the state Arena sets (payload word 8 of the element: 23 of 23 switches of Equator's and AirPit's gate
  levels set the opposite of the scene state), `part` is the lamp group (`RED`, `GREEN`), `node` the node switched (`RedFog`: on,
  then off; `GreenFog`: off, then on), the closed and open transforms are the node's scene transform on both sides, `seconds` is the
  element's duration word (0), `ease` `linear` and unused. The C# literal appends the named arguments `ClosedActive: true,
  OpenActive: false` (the constructor's last two optional parameters, `IsSwitch` is `ClosedActive.HasValue`); a transform row never
  prints them. A scan reads kind-3 elements as switches only with `"switches": true` in `DOT_SOURCES`. A switch row removes nothing from the
  bake (no collider) and the validators require that it flips the node.
- **Lamp groups** (2026-10-25: Equator's `EXIT_LIGHT_EMISSIVE`, AirPit's `BUS_LIGHT`; door-poses.md "Exit lamps"). Arena lights its green
  emergency-exit lamps with the same kind-3 elements, so a barrier whose rows are ALL switch rows is a LAMP GROUP: it is no `opened_barriers`
  entry (the bake never sees it; the validators accept it because every row is a switch and it is no start or held gate), `part` is a lamp
  (a direct child of the group root), the `node` of each row is one of its two Point lights, `closed` false, `open` true, `seconds` 0. The
  client registers the lamp parts with `SpawnGates` like gate parts (`DoorPoseModel.LampBarriers`, `BoothDoorRepairs.OpenLamps`; they follow
  `Spawns/OpenRespawnDoors || Spawns/OpenSpawnBarriers`): lit at raid start without a hold, dark during a hold and lit in the first frame
  of the release; a lamp light's culling component re-caches its authored intensity on the first activation, so the lighting repair re-syncs
  it (`ArenaLightingRepairs.SyncSwitchedOn`). Arena's trigger also switches a glow node beside every lamp (`Exit1 (N)`, a direct child of the
  group root with only AreaLight stand-ins below it): the scan option `"skip_part_switches": true` leaves such a part-level switch out with
  a note, after checking its components (anything but a Transform, a MeshFilter, a disabled material-less MeshRenderer and the AreaLight
  script stops the tool).
- **Repeated part names** (AirPit's `PASSPORT_CONTROL_DOORS`: sixteen leaves, six names). A part name may repeat among a barrier's
  direct children; `part` keeps the name and `node` is `""`. Rows of one name are told apart by `closed.position` (the node's local
  position in the scene): the client keeps the rows of a node whose local position lies within 0.05 m of the row's closed position
  (`ArenaDoorPose.ClosedPositionTolerance`), the bake drops every same-named child that matches a row. The tool and the validators
  refuse two rows of one name without `at` whose closed positions are within 0.05 m of each other, and `check_package` needs every
  row to resolve to a different object of the package.
- **Borrowed rows** (Arena authors no motion for a gate). Mode `offset` / `absolute` give the neighbour's decoded motion to the gate
  (Equator's `Door_Sliding_Respawn (3)`; Bay5's `Door_01 (3)` used it until 2026-10-24 and is shut again). Mode `scene` (AirPit's front
  bus doors, whose Animator has no clip) takes no motion at all: the open pose of every node below the borrower part is the CURRENT
  local transform of the same-named node below a lender part that stands open in the scene (the back row `Apron_bus_MAZ_doors (3)`,
  cross-checked against its twins `(4)` and `(5)`), the closed pose is the borrower's own, one row per node that differs by more than
  1 cm or 1 degree, `seconds` and `ease` are the port's (3.0 s, `inOutQuint`), `clip` says `borrowed from the static open pose of
  <lender>; seconds are the port's`. The tool stops unless both sides have the same node paths and scales and nothing could drive the
  pose (no DotAnimator on either side, no Animator on the lender, only clip-less controllers on the borrowers). The lender parts get
  no rows of their own and keep standing (the keep-structure rule: a barrier with rows leaves every part without a row alone).

## 4. Generate, test, deploy

```powershell
python tools/server/make_base_json.py --map tools/maps/<stem>.json          # writes ArenaMapPort.Server/db/arena_<stem>/base.json
dotnet test ArenaMapPort.Server.Tests/ArenaMapPort.Server.Tests.csproj -c Release
dotnet build ArenaMapPort.Server/ArenaMapPort.Server.csproj -c Release
pwsh -NoProfile -File tools/deploy-to-spt.ps1 -SptRoot 'D:\SPT41' -Confirm  # then restart the host server
```

`make_base_json.py` discovers the `.bots.json`/`.exits.json` siblings of the map file; without them it emits
`BotMax 0`, no waves, no exits (the "geometry only" state of the other 13 maps). The server mod applies the
brain-table stand-in row (`ApplyBrainTable`/`ApplyPmcBrainTables`, Equator → `interchange`, others →
`factory4_day`) and the bot cap (`ApplyBotCap`) for every registered map on load.

## 5. Host raid checklist (log evidence into `docs/progress/<stem>-bots.md`)

1. `[BotSpawn] wave fired` and `ActivateBotCallback` lines; `uibridge_bots` shows brain layers
   (`PatrolAssault`/`Utility peace` = patrolling; a null layer after 30 s = activation failed, turn on
   `[Bots] ActivationDiagnostics` and read the finalizer lines).
2. Patrol-way line: `zone '...' had no patrol ways — built N way(s) ... in C NavMesh-connected component(s)` —
   more than one component means the spawn points sit on NavMesh islands; move them or fix the bake.
3. `spawn openings:` block — every player spawn's rays `clear` or hitting a known prop.
4. Extract through each gate once (`outcome: RUNNER` in the server console).
   `[Exfil] authored exit '<name>': ... (NavMesh-sampled within 1 m, N m from authored)` for each exit: the offset says how far the
   sampled floor is from the sidecar position; `smoke signal lit at '<name>'` names the flare.
   `[RaidFix] spawn placement: ... all spawn points already free` (no row moved) and `[BotSpawn] BotZone.Init 'BotZone_Main':
   markers=N onNavMesh=N` with N equal to the number of Bot rows. Before the raid, `uibridge_teleport dryRun=true` from a Player row to every
   new row and exit (`accepted`, `path complete`; an exit behind a held gate is `path_partial` by design).
5. Note anything the map needs that Equator did not — that is the next repair.

## Native grass (only for a map whose Arena level has a Grass scene)

Bowl, Iceberg and Yard ship Arena's grass as an additional encrypted bundle (docs/progress/native-grass.md "Stage 2"). A new map with Arena grass needs, in one commit: the descriptor flag `HasNativeGrass` (`ArenaMapPort.Shared/ArenaMapDescriptor.cs`; its `_Grass` scene must be in `AllSceneNames`), `has_native_grass: true` in `tools/maps/<stem>.json`, the key in `validate_map_descriptors.NATIVE_GRASS_MAP_KEYS` (`validate_distribution.GRASS_MAP_KEYS`, the packer and `validate_port` share it), a row in `tools/extract/extract_grass.py` (level file of the Grass scene, scene name) and its pinned counts (`validate_distribution.GRASS_PLACEMENT_RECORDS`, `NativeGrassPackRealDataTests`, `test_grass_pack.py`), the grass bundle in the client csproj item list `ArenaMapPortGrassBundles` and in that map's stage command, and the removal of the map from `NO_GRASS` in `tools/tests/test_new_map_checklist.py`. Then `python tools/extract/extract_grass.py pack --map <stem>` and `verify`, a Release client build without DllOnly, `validate_distribution.py` (expects `bundles/<key>_grass.bundle` as an AMPB container whose plaintext starts with `AMGP`). The plaintext pack holds bytes of a key-source file: it never reaches `dist/` plain.

## Native area lights (only for a map whose Arena scenes carry AreaLight components)

Seven maps ship Arena's area lights as one plain data file each (docs/progress/native-arealights.md). First find out whether a new map has any: add its scene indices to a scratch copy of the tables and run the extractor, or scan the level files for the `AreaLight` script (Bay5 and Prison have none and are listed in `NO_AREA_LIGHTS` / `NO_AREALIGHTS`). A map WITH area lights needs, in one commit: the descriptor flag `HasAreaLights` (`ArenaMapPort.Shared/ArenaMapDescriptor.cs`), `has_area_lights: true` in `tools/maps/<stem>.json`, the key in `validate_map_descriptors.AREALIGHT_MAP_KEYS`, a row in each table of `tools/extract/extract_arealights.py` (`SCENES` with the imported scenes' build indices, `SCRIPTS_SCENES`, `PACKAGES`, the pinned `EXPECTED_CENSUS`, and `NEGATIVE_NOT_BUILT` when the map has negative lights), the staging row in the client csproj target `ArenaMapPortStageAreaLights`, and the pins the checklist test names (`tools/tests/test_new_map_checklist.py`, `test_arealights_flag.py`, `test_crowdless_maps.py`, the real-data pins of `NativeAreaLightsModelTests.cs`). A map WITHOUT them goes into `NO_AREALIGHTS` of the checklist test and `NO_AREA_LIGHTS` of the extractor. Then `python tools/extract/extract_arealights.py --map <key> --output work/extract/arealights/<key>`, a client Release build (it stages the file), `validate_distribution.py`. Host: the built line (`[AreaLights] <key> built: rows=N built=N ...`), a pair of pictures with and without `Lighting (<key>)/AreaLights` at each cluster, standing INSIDE the lights' boxes, by day and at night, and the closing line with `leftovers=0`. Negative lights are never built; a light under a barrier the port moves must be a follow row or the export fails (AGENTS.md, Traps "Native area lights").

## Over-bright lamps: the emission cap, the floor and a local cap

A lamp that blows out to a blob is an emissive MATERIAL far above the camera's bloom threshold (default 2.10, 1.2 on Air Pit; `BloomTuning`), not a light. Three levers, in this order (AGENTS.md, Traps "Emission cap"): (1) the map's `EmissionCap` (descriptor and `emission_cap` in `tools/maps/<stem>.json`, one commit; developer key `Lighting (<key>)/EmissionCap`, live) when the over-bright materials can all come down together: move the key in a raid, photograph, then set the default. A map that ALREADY shipped with another default needs a row in `EmissionDefaultsModel` for every map with a history and a new revision (the test that compares the table's current row with the descriptor fails first and says so); the migration also runs in player mode at every start (read from the code), so no text promises that a saved 0 stays off, and its MOVE branch can be seen on a host only with a config that still holds the old default at the old revision. (2) `EmissionFloor` when dim lamps should rise into the same band (Iceberg only so far). (3) A local cap when the over-bright objects share their material with lamps that must stay: a group in the descriptor's `LocalEmissionCaps` and the sidecar's `local_emission_caps` (name, cap, objects with scene, hierarchy path and world position; the position decides when a path repeats), which gives the developer key `Lighting (<key>)/EmissionCap<Name>` (a new group touches the descriptor row, the sidecar, the pin of `LocalEmissionCapDescriptorTests` that names the maps with groups, and the real-data class of `tools/tests/test_local_emission_caps.py`). Find the objects and their material offline in the package (`tools/tests/test_local_emission_caps.py` shows the checks: each row resolves to exactly one node, the slots below it are emissive, the level after the map's cap is above the group's cap). Verify on the host with the line `local cap '<Name>' ...: objects=n/n ... lowered=N ... foreign=0` and a picture pair with the group key at its value and at 0; a second lamp of the shared material must not change. Iceberg's two spawn chandeliers are the example (docs/progress/iceberg-release.md, section of 2026-11-30).

## Before the first Unity build

Run the normal-texture pre-flight on the package: `python tools/validate/normal_texture_preflight.py work/extract/<package> [--json rows.json]`.
Unity's texture import stops at the first normal-flagged texture that `NormalTextureImportPolicy` does not know, after minutes of import; the
pre-flight applies the same PNG checks, pixel statistics and usage list to every such texture and classifies them with the production C# policy
(compiled by `pwsh`, no Python copy), printing each rejected texture with its slots. Exit 0 and `NORMAL_TEXTURE_PREFLIGHT_OK <n> textures` mean
the import will not stop there. It needs `pwsh` and fails loudly without it. A rejected texture needs a reviewed policy row (and a pin in
`tools/tests/test_normal_texture_import.ps1` and `tools/tests/test_normal_texture_preflight.py`), never a fallback.

## DynamicMaps overview (optional, the user's call)

A map may ship one north-up DynamicMaps overview: two files, `ArenaMapPort_<Name>.jsonc` and `Layers/Ground.svg`, under the plugin's own `dynamicmaps/ArenaMapPort_<Name>/` (`<Name>` is the canonical package name, `Yard` for Block, `AutoService` for Chop Shop). Generation, the Unity NavMesh export it needs and the per-map notes are in `tools/dynamicmaps/README.md`; the generic command is `python tools/dynamicmaps/export_equator.py --package <accepted package> --descriptor tools/maps/<stem>.json --navmesh <navmesh.json> --output work/dynamicmaps/<stem>`, run with `work/dynamicmaps/venv`. The accepted pair is kept under ignored `work/dynamicmaps/release/ArenaMapPort_<Name>`; nothing game-derived goes into Git. Rows that change in ONE commit (the map's overview is not complete until each exists):

- `MAP_PROFILES` in `tools/dynamicmaps/export_equator.py`;
- `DynamicMapAssets.Maps` in `ArenaMapPort.Client/DynamicMapAssets.cs` (the exact-path allowlist) and the explicit files of the staging target `ArenaMapPortStageDynamicMaps` in `ArenaMapPort.Client/ArenaMapPort.Client.csproj` (a Release client build, DllOnly included, requires and stages them);
- the `-DynamicMapsMap` `ValidateSet` of `tools/deploy-to-spt.ps1`;
- `OVERVIEW_MAP_NAMES` in `tools/validate/validate_distribution.py` (by registry name) with `NO_OVERVIEW` in `tools/tests/test_new_map_checklist.py`, the packer's rules and the pins of `test_crowdless_maps.py` and `test_release_zips.py`;
- a per-map test in the style of `tools/tests/test_dynamicmaps_yard.py` and, after any DynamicMaps update or adapter change, `tools/verify-dynamicmaps.ps1` with both release DLLs (AGENTS.md, Traps "DynamicMaps adapter").

Block's overview was checked in a native raid on the real DynamicMaps at five positions and headings (record: `docs/progress/yard-dynamicmaps.md`); the project sets no fixed count. The two exit markers in the pack are moved with the exits (see "Changing an exit" above). Deploy of a pack uses the scoped `-DynamicMapsPackage <pack-folder> -DynamicMapsMap <Name>` mode of the deploy script, dry run first.
