#!/usr/bin/env python3
"""ArenaMapPort AI anchors extractor -- PLAN-TWO-MAPS item 8 (docs/progress/two-maps-item-8-ai-anchors.md).

Why. `tools/server/make_base_json.py` gives every `SpawnPointParams.CorePointId` the value 0,
while Arena's own core-point ids start at 1 (see the census `AICorePointHolder` dump). The client's
existing fallback (`AICorePointFallback`/`PatrolWayFallback` in ArenaMapPort.Client) therefore
synthesizes a single id-0/group-0 core point and NavMesh-derived patrol ways from the Bot spawn
markers, which works but discards Arena's own authored `PatrolWay -> PatrolPoint` hub/subpoint
hierarchy and `AICorePointHolder -> AICorePoint` net -- both fully present in the excluded
`TeamFight_AI` scene (level52 Equator / level78 Bay5), which extract_equator.py/extract_bay5.py
never extract (fresh bot support is authored for SPT, not ported geometry). This tool reads THAT
scene, raw-decodes the handful of MonoBehaviour classes involved, and writes a small sidecar per
map (`tools/maps/<key>.ai.json`) the client loads at raid start to author the REAL topology instead
of synthesizing one -- see ArenaMapPort.Client/AiAnchors.cs, AICorePointRepairs.cs,
PatrolWayRepairs.cs. A map without a sidecar (the deferred maps) keeps today's synthesis unchanged.

Decoding technique. Player-built data carries no typetree for custom (non-built-in) script classes,
so every field below is read directly from `obj.get_raw_data()` -- the same technique
extract_physics_props.py's `decode_sound_type`/analysis/scripts/census.py's `resolve_script_name`
already establish: `parse_monobehaviour_head()` gives the generic MonoBehaviour header (m_GameObject
PPtr, m_Enabled + 3-byte align, m_Script PPtr, m_Name int32-length-prefixed + 4-aligned bytes), then
the class-specific tail is `struct.unpack_from` in C# declaration order (fields 4-byte aligned; bool
= 1 byte + 3 pad; PPtr = int32 fileID + int64 pathID, 12 bytes; List<T>/T[] = int32 count +
count*element). Field layouts are transcribed from the EFT 0.16.9.5 decompile
(D:/SPT41/Development/_decompiled/{AICorePoint,AICorePointHolder,PatrolWay,PatrolPoint}.cs), keeping
only fields Unity actually serializes (public fields and [SerializeField] private fields). Every
decode is self-validating: the offset after the last field parsed must equal `len(raw)` exactly (a
`HardExtractError` otherwise -- a wrong layout guess, not silently wrong data).

ConnectionsAtNet (AICorePoint's graph-edge fields, `_connectionsAtNetId`/`ConnectionsAtNet`) is
parsed (required to advance the byte offset correctly and keep the self-validation meaningful) but
deliberately NOT exported to the sidecar: its only populator at runtime is `AICorePoint.Restore(List
<AICorePoint>)`, called exclusively from `AICorePointHolder.DrawInner()`, itself only reachable from
`OnDrawGizmos`/`OnDrawGizmosSelected` -- Unity Editor Scene-view callbacks that never fire in a built
EFT client or a live raid (see the item-8 section of docs/PLAN-TWO-MAPS.md, corrected 2026-09-27:
the earlier "unrecoverable custom data" claim was wrong -- it decodes exactly like every other field
here; it stays unauthored because its own populator never runs outside the editor, not because the
bytes are unreadable). The client mirrors that by leaving every authored AICorePoint's connections
empty (`ClearConnections()`), same as today's single synthetic point.

Self-validation beyond the raw byte offsets: (a) `AICorePointHolder.CorePoints`' own PPtr list must
name exactly the set of path_ids the independent class-keyword scan found tagged "AICorePoint" (PPtr
vs class-census agreement); (b) each `PatrolPoint` a hub's `subPoints` PPtr list names must resolve
to an object whose OWN Transform's `m_Father` PPtr points back at the hub's Transform (PPtr vs
scene-hierarchy agreement) -- catches a mismatched/rebuilt hierarchy the flat PPtr graph alone would
miss; (c) exactly one `PatrolWay` component is expected per map (matches the census; a future
official Arena patch shipping more would fail loudly here rather than silently drop data).

World positions reuse analysis/scripts/census.py's own `world_transform_of_transform()` (walks
m_Father up to the scene root, composing local TRS) -- the same helper `spawn_zone_anchors()`
already uses for spawn/zone markers, not reimplemented here.

Bay5's AI scene duplicate BuildSettings index: same technique as extract_bay5.py's
`resolve_scene_indices()` module docstring ("Duplicate-BuildSettings-index resolver") -- Bay5's own
BuildSettings.scenes lists `Arena_Bay5_TeamFight_AI` at BOTH idx 78 (the full scene) and idx 222 (an
emptied duplicate, the same repeated-basename-different-full-path-list trap already documented
there for TeamFight_AI/Sound on the geometry scene set); resolved here by exact full asset path,
preferring whichever index's own `sharedassets<N>.assets` is the larger (non-stripped) file, with a
hard assertion against the pre-verified expected index (78) so a future Arena patch reordering
BuildSettings can't silently swap in the stripped copy. Equator's AI scene (idx 52) has no such
duplicate (verified directly; extract_equator.py's own SCENE_REGISTRY already established idx 52 ==
Arena_Equator_TeamFight_AI with no ambiguity).

`common.scene_files(scene_dict, base=...)` binds its default `base=` at import time (a module
constant pointing at a placeholder drive) -- always pass `base=` explicitly (docs/PLAN-TWO-MAPS.md
item 8's own "Verified facts" note), never rely on the default.

AirPit (PLAN-AIRPIT item 4). The MAPS table gains ``airpit`` = (33, "Arena_Airpit_TeamFight_AI");
index and name are the ``ai`` scene role of tools/extract/plans/airpit.json (a test keeps the two
in step, and ``--plan`` reads the role directly so a later map needs no table entry). The scene is
unambiguous in BuildSettings (one entry), and the decode self-validates without a change: 19 core
points, one PatrolWay with 3 hubs holding 12/12/11 = 35 sub points, 38 PatrolPoints all consumed
(Equator 14/2/21, Bay5 11/4/43).

Iceberg (PLAN-ICEBERG item 7, 2026-10-30). The `Arena_Sanatorium_CheckPoint_AI` scene (plan role `ai`, level377) holds 11
core points inside the play area and, besides them, a PatrolWay of 4 hubs / 40 sub points (x 69..104, y -3.9, z 5..24) and ten
Savage/Bot markers (x 55..130, y about -3, z -13..65): all of it beyond the play area's north edge (z -33: the patrol points 38 to 57 m, the markers 20 to 98 m) and off Arena's own NavMesh
(stale data of another mode, inferred). A hub at a core point of the other end of the map would send every patrolling bot
there, so `PLAY_AREA` drops hubs outside a per-map box: the hub's sub points go with it, a way without hubs is not written
(`patrol_ways` is `[]`; the client then builds NavMesh-derived ways from the Bot spawn markers, PatrolWayRepairs.cs, the way it does
for a map without a sidecar, but the 11 real core points are authored instead of the single synthesized core point), and the sidecar records what was dropped under `dropped`. A core point outside the box, or a sub point
outside the box of a kept hub, fails the run (nothing is dropped silently); a map without a `PLAY_AREA` row is untouched, so the
released sidecars are byte-identical.

Autoservice (PLAN-AUTOSERVICE item 6, 2026-11-11). The `Arena_AutoService_AI` scene (plan role `ai`, level63) is the opposite
case: the 7 core points, the 5-hub PatrolWay (5 hubs + 54 sub points = 59 PatrolPoints, all consumed) and everything else
Arena authored for bots lie on the map (core points x -387.4..-353.2, z 476.7..503.5), so `PLAY_AREA` holds the rule as a
fail-closed guard (Arena's NavMeshSurface volume, x -421.2..-319.4, z 446.0..527.65, rounded outward to 0.1 m: a core point
outside it, or a sub point outside a kept hub, fails the run) and drops nothing. What the scene carries besides is read by
`AI_SCENE_DATA`, a per-map table (the released sidecars have no row and stay byte-identical):

* `born_points` - the 16 `SpawnPointMarker`s of the AI scene (GameObjects `p1`, `p1 (1)` .. `p1 (16)`): the bot born points,
  5 in each pocket and 6 in the yard (name, world position); the bot rows of tools/maps/autoservice.bots.json start from them;
* `mine_points` - the 23 `AIMinePoint`s (`AMinePlace_N`): AI data, not minefields (nothing in ArenaMode or the port arms them);
  positions only, listed as Arena authors them: 21 of the 23 lie on Arena's main NavMesh component, `AMinePlace_15` and `AMinePlace_44` lie off it;
* `scene_census` - every Transform of the scene grouped by its root object, with the horizontal distance from the play-area
  centre: the groups that lie beyond `far_field_radius` (400 m) are stale far-field leftovers of other maps' bot data
  (`ParentOfBearingPoints` 2,696 `base_navmesh_point` objects with a null script, `AI_SUSP` 93 `ai_coverplace` objects, the
  `NavmeshObstacles` 40 inactive cubes (`AdditionalNavmeshBlock` has 44 objects in the scene), the `Shuttle1` prop, the root
  of `BotCellController` and 31 of the 107 transforms under `BotZone`); none of it is exported. The rule is the radius: the run fails when a born or mine point lies outside the play area,
  or when the counts differ from the pinned ones; the census itself only records (the tests pin which groups lie wholly beyond
  400 m: a group can be mixed, `BotCellController` has its root far away and one on-map `Cube` child).
  The containers (`AICorePointHolder`, `BotZone`, ...) sit at the world origin 612 m away and carry the children's world
  positions in their own transforms; a root exactly at the origin is a container and is left out of the distance statistics.

Yard (PLAN-YARD item 8, 2026-11-20). `Arena_Yard_AI` (plan role `ai`, level320, Arena 0.6.2) is the Autoservice case again: the 7 core
points (x -62.0..-5.1, z 24.0..116.9), the 4-hub PatrolWay (4 hubs + 48 sub points = 52 PatrolPoints, all consumed), the 11 bot born points
(`SpawnPointMarker`s `p1` .. `p1 (10)`, one BotZone) and the 43 `AIMinePoint`s all lie on the map, so `PLAY_AREA` is a fail-closed guard (Arena's
NavMeshSurface volume x -66.4..20.8, z -19.05..161.05 rounded outward to 0.1 m) and drops nothing. The scene's leftovers differ from Autoservice's:
the 2,696 `base_navmesh_point` objects (group `ParentOfBearingPoints`, 2,697 transforms with the parent) do NOT lie hundreds of metres away, they
lie near the world origin (x -48.7..50.6, z -51.5..48.9, 1,155 of them outside the play-area box) at y 0..2.8, 3.4 to 6.2 m BELOW the 6.15 floor, so the horizontal radius of
`AI_SCENE_DATA` cannot name them. The Yard row therefore adds `floor_y` (6.15) and `below_floor_margin` (2.0): the census then also counts, per group,
the transforms under `floor_y - margin` (`below_floor`) and those outside the play-area box (`outside_play_area`), containers left out as before.
Rows without `floor_y` produce the census they always did (the keys are absent and the released and Autoservice sidecars stay byte-identical).
Nothing counted is exported; the pins are 11 born points and 43 mine points.

Railway Station (PLAN-RAILWAYSTATION item 7, 2026-11-28). `Arena_Train_AI` (plan role `ai`, level154, Arena 0.6.2) is the Yard case without the
floor problem: the 9 core points, the 3-hub PatrolWay (3 hubs + 35 sub points = 38 PatrolPoints, all consumed), the 29 bot born points (`SpawnPointMarker`s
`p1` .. `p1 (28)`, 8 of them inside the two pockets) and the 85 `AIMinePoint`s all lie on the map, so `PLAY_AREA` is a fail-closed guard (Arena's
NavMeshSurface volume x -85.0..88.55, z -60.65..65.2 rounded outward to 0.1 m) and drops nothing. The 2,696 `base_navmesh_point` objects lie within 73 m of the
play-area centre (no far field) and the map has three floors, so the row has no `floor_y`; the only far-field transforms are the two `BotCellController` ones
431 to 619 m away. Nothing counted is exported; the pins are 29 born points and 85 mine points.

Prison (PLAN-PRISON item 8, 2026-11-28). `Arena_Prison_Ai` (plan role `ai`, level99, written `Ai`, Arena 0.6.2) is the Yard case without the
buried leftovers: the 10 core points, the 8-hub PatrolWay (8 hubs + 82 sub points = 90 PatrolPoints, all consumed), the 31 bot born points
(`SpawnPointMarker`s `p1` .. `p1 (30)`) and the 77 `AIMinePoint`s all lie inside Arena's NavMeshSurface volume (x -80.30..63.66, z -126.70..3.20, rounded
outward to 0.1 m in the `PLAY_AREA` row), so the row is a fail-closed guard and drops nothing. Unlike Yard's, the 2,696 `base_navmesh_point` objects of
`ParentOfBearingPoints` lie inside the radius (14 to 125 m from the box centre) and every census group is `near`: the radius names no leftover and the map
has four terrace levels (y -1..9), so the row has no `floor_y` and the census is the Autoservice kind. Nothing counted is exported; the pins are 31 born
points and 77 mine points (1 of the mine points lies off Arena's mesh, AMinePlace_264; 76 of 77 within 1.5 m, tools/tests/test_prison_spawns.py).

CLI:
    python extract_ai_anchors.py --map equator --output tools/maps/equator.ai.json
    python extract_ai_anchors.py --map bay5 --output tools/maps/bay5.ai.json
    python extract_ai_anchors.py --map equator --map bay5    (writes both maps' default paths)
    python extract_ai_anchors.py --map airpit                (writes tools/maps/airpit.ai.json)
    python extract_ai_anchors.py --plan tools/extract/plans/airpit.json
    python extract_ai_anchors.py --plan tools/extract/plans/iceberg.json     (writes tools/maps/iceberg.ai.json)
    python extract_ai_anchors.py --plan tools/extract/plans/autoservice.json (writes tools/maps/autoservice.ai.json)
    python extract_ai_anchors.py --plan tools/extract/plans/yard.json        (writes tools/maps/yard.ai.json)
    python extract_ai_anchors.py --plan tools/extract/plans/railwaystation.json (writes tools/maps/railwaystation.ai.json)
    python extract_ai_anchors.py --plan tools/extract/plans/prison.json      (writes tools/maps/prison.ai.json)
The default without --map stays equator + bay5 (their sidecars are shipped as released); name
every other map explicitly.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.normpath(os.path.join(_HERE, "..", "..", "analysis", "scripts")))

import UnityPy  # noqa: E402

import census as arena_census  # analysis/scripts/census.py -- resolve_script_name / world_transform_of_transform  # noqa: E402
from common import scene_files  # noqa: E402
from common_ids import HardExtractError  # noqa: E402
from source_plan import PlanError, load_plan, read_build_scenes, scene_for_role, verify_scene_mapping  # noqa: E402

SCHEMA_VERSION = 1
DEFAULT_SOURCE = "D:/Battlestate Games/Escape from Tarkov Arena/EscapeFromTarkovArena_Data"
DEFAULT_MAPS_DIR = os.path.normpath(os.path.join(_HERE, "..", "maps"))

# The shipped Equator and Bay5 sidecars were written when twelve maps were deferred, and their
# `_comment` says so. They are tracked release data, so that wording is kept byte-for-byte; every
# later map (AirPit) gets wording that names no count, which cannot go stale as maps are released.
LEGACY_COMMENT_MAP_KEYS = frozenset({"equator", "bay5"})


def missing_file_note(map_key: str) -> str:
    """Parenthetical of the sidecar `_comment` that says which maps lack a sidecar."""
    if map_key in LEGACY_COMMENT_MAP_KEYS:
        return "the twelve deferred maps"
    return "any map without a sidecar"


# Maps whose AI scene carries patrol data far outside the play area (module docstring, "Iceberg"). Keyed like the
# sidecar stem; x / z are world metres. Iceberg: the layer-29 LevelBorder cubes span x -60.1..119.5, z -128.9..-34.9
# (PLAN-ICEBERG section 0); the box is that AABB widened by about 1 m, the bake box of PLAN-ICEBERG item 9 in x and z.
PLAY_AREA = {
    "iceberg": {"x": (-61.0, 121.0), "z": (-130.0, -33.0)},
    # Autoservice: Arena's own NavMeshSurface volume of level62/63 (centre (-370.3, 486.8), size 101.8 x 81.7) rounded outward to
    # 0.1 m. Nothing is dropped there (module docstring, "Autoservice"); the row makes a stray point fail the run.
    "autoservice": {"x": (-421.2, -319.4), "z": (445.9, 527.7)},
    # Yard: Arena's own NavMeshSurface volume of level281/314/320 (centre (-22.8, 71.0), size 87.2 x 180.1, identity placement) rounded outward to
    # 0.1 m. Nothing is dropped there (module docstring, "Yard"); the row makes a stray point fail the run.
    "yard": {"x": (-66.4, 20.8), "z": (-19.1, 161.1)},
    # Railway Station: Arena's own NavMeshSurface volume of level154 (centre (1.8, 2.3), size 173.5 x 125.8, identity placement, x -85.0..88.55,
    # z -60.65..65.2) rounded outward to 0.1 m. Nothing is dropped there (module docstring, "Railway Station"); the row makes a stray point fail the run.
    "railwaystation": {"x": (-85.0, 88.6), "z": (-60.7, 65.2)},
    # Prison: Arena's own NavMeshSurface volume of level99 (centre (-8.32, -61.75), size 143.96 x 129.90, identity placement, x -80.30..63.66,
    # z -126.70..3.20) rounded outward to 0.1 m. Nothing is dropped there (module docstring, "Prison"); the row makes a stray point fail the run.
    "prison": {"x": (-80.3, 63.7), "z": (-126.7, 3.2)},
}

# Maps whose sidecar also carries the AI scene's born points, mine points and a far-field census (module docstring,
# "Autoservice"). Counts are pins: a different count fails the run. `far_field_radius` is horizontal metres from the
# centre of the map's PLAY_AREA.
AI_SCENE_DATA = {
    "autoservice": {"born_class": "SpawnPointMarker", "born_count": 16,
                    "mine_class": "AIMinePoint", "mine_count": 23,
                    "far_field_radius": 400.0},
    # Yard: 11 born points, 43 mine points; `floor_y` / `below_floor_margin` add the below-the-floor census (module docstring, "Yard").
    "yard": {"born_class": "SpawnPointMarker", "born_count": 11,
             "mine_class": "AIMinePoint", "mine_count": 43,
             "far_field_radius": 400.0, "floor_y": 6.15, "below_floor_margin": 2.0},
    # Railway Station: 29 born points (`SpawnPointMarker`s under BotZone/BornPositions), 85 mine points; no floor census (three floors, module docstring).
    "railwaystation": {"born_class": "SpawnPointMarker", "born_count": 29,
                       "mine_class": "AIMinePoint", "mine_count": 85,
                       "far_field_radius": 400.0},
    # Prison: 31 born points (`SpawnPointMarker`s p1 .. p1 (30) under BotZone/BornPositions), 77 mine points; no floor census (four terrace levels, module docstring).
    "prison": {"born_class": "SpawnPointMarker", "born_count": 31,
               "mine_class": "AIMinePoint", "mine_count": 77,
               "far_field_radius": 400.0},
}


def inside_play_area(position, area: dict) -> bool:
    return area["x"][0] <= position[0] <= area["x"][1] and area["z"][0] <= position[2] <= area["z"][1]


def play_area_centre(area: dict) -> tuple:
    return ((area["x"][0] + area["x"][1]) / 2.0, (area["z"][0] + area["z"][1]) / 2.0)


def horizontal_distance(position, centre) -> float:
    return math.hypot(position[0] - centre[0], position[2] - centre[1])


def drop_off_map_hubs(core_points: list, hubs: list, area: dict):
    """(kept hubs, dropped hubs) for a play-area box. Fails closed on a core point outside the box and on a sub
    point outside the box of a hub that is kept: the rule removes whole hubs that lie outside, nothing else."""
    for cp in core_points:
        if not inside_play_area(cp["position"], area):
            raise HardExtractError(f"core point {cp['id']} at {cp['position']} lies outside the play area {area}; "
                                   "the off-map rule drops patrol hubs only")
    kept, dropped = [], []
    for hub in hubs:
        if not inside_play_area(hub["position"], area):
            dropped.append(hub)
            continue
        stray = [sp for sp in hub["sub_points"] if not inside_play_area(sp, area)]
        if stray:
            raise HardExtractError(f"hub (core point {hub['core_point_id']}) at {hub['position']} lies inside the play "
                                   f"area but {len(stray)} of its sub points do not")
        kept.append(hub)
    return kept, dropped


EQUATOR_AI_SCENE_IDX = 52
EQUATOR_AI_SCENE_NAME = "Arena_Equator_TeamFight_AI"
BAY5_AI_SCENE_NAME = "Arena_Bay5_TeamFight_AI"
BAY5_AI_SCENE_FULL_PATH = "Assets/Content/Locations/Arena_Bay5/Arena_Bay5_TeamFight_AI.unity"
BAY5_AI_SCENE_EXPECTED_IDX = 78  # scratchpad decode_ai.py / ai_decode_out.json, this pass

CORE_POINT_CLASS = "AICorePoint"
PATROL_POINT_CLASS = "PatrolPoint"
PATROL_WAY_CLASS = "PatrolWay"
HOLDER_CLASS = "AICorePointHolder"


# --------------------------------------------------------------------------
# Raw byte decoding (module docstring's "Decoding technique")
# --------------------------------------------------------------------------

def _read_i32(raw: bytes, off: int):
    return struct.unpack_from("<i", raw, off)[0], off + 4


def _read_f32(raw: bytes, off: int):
    return struct.unpack_from("<f", raw, off)[0], off + 4


def _read_bool(raw: bytes, off: int):
    v = struct.unpack_from("<B", raw, off)[0]
    off += 1
    return bool(v), (off + 3) & ~3


def _read_pptr(raw: bytes, off: int):
    file_id = struct.unpack_from("<i", raw, off)[0]
    path_id = struct.unpack_from("<q", raw, off + 4)[0]
    return (file_id, path_id), off + 12


def _read_string(raw: bytes, off: int):
    length, off = _read_i32(raw, off)
    s = bytes(raw[off:off + length])
    off += length
    off = (off + 3) & ~3
    return s.decode("utf-8", errors="replace"), off


def _read_list(raw: bytes, off: int, elem_reader):
    count, off = _read_i32(raw, off)
    items = []
    for _ in range(count):
        v, off = elem_reader(raw, off)
        items.append(v)
    return items, off


def _read_pptr_list(raw: bytes, off: int):
    return _read_list(raw, off, _read_pptr)


def _read_int_list(raw: bytes, off: int):
    return _read_list(raw, off, _read_i32)


def _read_header(raw: bytes):
    """m_GameObject PPtr, m_Enabled(+align), m_Script PPtr, m_Name -- every MonoBehaviour's
    generic prefix, identical across all four classes decoded here."""
    go, off = _read_pptr(raw, 0)
    _enabled, off = _read_bool(raw, off)
    _script, off = _read_pptr(raw, off)
    _name, off = _read_string(raw, off)
    return {"m_GameObject": go}, off


def _decode(name: str, raw: bytes, body):
    """Runs `body(raw) -> (out_dict, off)`, converting a too-short buffer's low-level
    struct/index error into a HardExtractError (a truncated/garbled instance is a hard extractor
    failure like any other here, not an uncaught crash) and enforcing the self-validation every
    decode_* function below relies on: the offset after the last field parsed must equal
    len(raw) exactly, or the layout guess (or the input) is wrong."""
    try:
        result, off = body(raw)
    except (struct.error, IndexError) as e:
        raise HardExtractError(f"{name} decode failed (buffer too short for this layout): {e}") from e
    if off != len(raw):
        raise HardExtractError(f"{name} decode length mismatch: end_off={off} raw_len={len(raw)}")
    return result


def decode_aicorepoint(raw: bytes) -> dict:
    """AICorePoint.cs:20-30 -- _id, _connectionGroupId, _connectionsAtNetId (List<int>),
    ConnectionsAtNet (List<PPtr<AICorePoint>>). The connection fields are parsed (required to reach
    the correct end offset) but not returned -- see module docstring."""
    def body(raw):
        head, off = _read_header(raw)
        id_, off = _read_i32(raw, off)
        cg_id, off = _read_i32(raw, off)
        _conn_ids, off = _read_int_list(raw, off)
        _conn_net, off = _read_pptr_list(raw, off)
        return {"m_GameObject": head["m_GameObject"], "id": id_, "connection_group_id": cg_id}, off
    return _decode("AICorePoint", raw, body)


def decode_patrolpoint(raw: bytes) -> dict:
    """PatrolPoint.cs:10-30 -- _corePointId, Id, CanUseByBoss, PatrolWay(PPtr), ShallSit,
    PatrolPointType(int enum), ActionData(PPtr), PointWithLookSides(PPtr), SubManual,
    subPoints (List<PPtr<PatrolPoint>>). Only _corePointId/Id/subPoints are exported; the rest is
    parsed solely to keep the byte offset (and therefore the self-validation) correct."""
    def body(raw):
        head, off = _read_header(raw)
        core_point_id, off = _read_i32(raw, off)
        id_, off = _read_i32(raw, off)
        _can_use_by_boss, off = _read_bool(raw, off)
        _patrol_way, off = _read_pptr(raw, off)
        _shall_sit, off = _read_bool(raw, off)
        _patrol_point_type, off = _read_i32(raw, off)
        _action_data, off = _read_pptr(raw, off)
        _point_with_look_sides, off = _read_pptr(raw, off)
        _sub_manual, off = _read_bool(raw, off)
        sub_points, off = _read_pptr_list(raw, off)
        out = {"m_GameObject": head["m_GameObject"], "core_point_id": core_point_id, "id": id_, "sub_points_pptr": sub_points}
        return out, off
    return _decode("PatrolPoint", raw, body)


def decode_patrolway(raw: bytes) -> dict:
    """PatrolWay.cs:10-19 -- PatrolType(int enum), Points (List<PPtr<PatrolPoint>>), _maxPersons,
    CoefSubPoints. Only Points (the hub order) is exported."""
    def body(raw):
        head, off = _read_header(raw)
        _patrol_type, off = _read_i32(raw, off)
        points, off = _read_pptr_list(raw, off)
        _max_persons, off = _read_i32(raw, off)
        _coef_sub_points, off = _read_f32(raw, off)
        return {"m_GameObject": head["m_GameObject"], "points_pptr": points}, off
    return _decode("PatrolWay", raw, body)


def decode_aicorepointholder(raw: bytes) -> dict:
    """AICorePointHolder.cs:57-63 -- DrawHeight, CorePoints (List<PPtr<AICorePoint>>), IsAlwaysDraw.
    Only CorePoints is used (cross-validation, see module docstring)."""
    def body(raw):
        head, off = _read_header(raw)
        _draw_height, off = _read_f32(raw, off)
        core_points, off = _read_pptr_list(raw, off)
        _is_always_draw, off = _read_bool(raw, off)
        return {"m_GameObject": head["m_GameObject"], "core_points_pptr": core_points}, off
    return _decode("AICorePointHolder", raw, body)


_DECODERS = {
    CORE_POINT_CLASS: decode_aicorepoint,
    PATROL_POINT_CLASS: decode_patrolpoint,
    PATROL_WAY_CLASS: decode_patrolway,
    HOLDER_CLASS: decode_aicorepointholder,
}


# --------------------------------------------------------------------------
# Bay5's duplicate-BuildSettings-index resolver (module docstring)
# --------------------------------------------------------------------------

def resolve_bay5_ai_scene_index(source: str) -> int:
    gm_path = f"{source}/globalgamemanagers"
    if not os.path.exists(gm_path):
        gm_path = f"{source}/globalgamemanagers.assets"
    env = UnityPy.load(gm_path)
    scenes: list[str] = []
    for obj in env.objects:
        if obj.type.name == "BuildSettings":
            scenes = obj.read_typetree().get("scenes") or []
            break
    if not scenes:
        raise HardExtractError(f"no BuildSettings.scenes found in {gm_path}")

    candidates = [i for i, s in enumerate(scenes) if s == BAY5_AI_SCENE_FULL_PATH]
    if not candidates:
        raise HardExtractError(f"scene {BAY5_AI_SCENE_FULL_PATH!r} not found anywhere in BuildSettings.scenes")
    if len(candidates) == 1:
        chosen = candidates[0]
    else:
        def sa_size(idx: int) -> int:
            p = f"{source}/sharedassets{idx}.assets"
            return os.path.getsize(p) if os.path.exists(p) else -1

        chosen = max(candidates, key=sa_size)
        print(f"[extract_ai_anchors] {BAY5_AI_SCENE_NAME}: {len(candidates)} BuildSettings entries {candidates} "
              f"(duplicate path, same as extract_bay5.py's TeamFight_AI/Sound pattern) -- chose idx {chosen} "
              f"(largest sharedassets<N>.assets: the full, non-stripped copy)", file=sys.stderr)
    if chosen != BAY5_AI_SCENE_EXPECTED_IDX:
        raise HardExtractError(
            f"resolver picked idx {chosen} for {BAY5_AI_SCENE_NAME!r}, but the pre-verified expected index is "
            f"{BAY5_AI_SCENE_EXPECTED_IDX} (scratchpad decode_ai.py/ai_decode_out.json) -- investigate before proceeding"
        )
    return chosen


# --------------------------------------------------------------------------
# Per-object world position / hierarchy (module docstring's "World positions" / self-validation)
# --------------------------------------------------------------------------

def _transform_of(obj, f):
    """The Transform component of a MonoBehaviour's own GameObject -- same resolution
    census.spawn_zone_anchors() already uses (m_Component[0] is always the Transform)."""
    mb_head = obj.parse_monobehaviour_head()
    go = f.objects[mb_head.m_GameObject.path_id].read_typetree()
    comps = go.get("m_Component") or go.get("m_Components")
    transform_ptr = comps[0]["component"]
    return f.objects[transform_ptr["m_PathID"]]


def _world_position(tobj) -> tuple[float, float, float]:
    pos, _rot = arena_census.world_transform_of_transform(tobj)
    return pos


def _parent_path_id(tobj) -> int:
    t = tobj.read_typetree()
    father = t.get("m_Father") or {}
    return father.get("m_PathID", 0)


def _gameobject_name(obj, f) -> str:
    mb_head = obj.parse_monobehaviour_head()
    go = f.objects[mb_head.m_GameObject.path_id].read_typetree()
    return go.get("m_Name", "")


# --------------------------------------------------------------------------
# Per-map extraction
# --------------------------------------------------------------------------

def _collect_ai_objects(f) -> dict:
    """One pass over every MonoBehaviour in the AI scene file, keyed by path_id, decoding the four
    classes this tool cares about and recording each one's world position / own+parent Transform
    path_id (for the hierarchy-agreement self-check)."""
    by_class: dict[str, dict[int, dict]] = {cls: {} for cls in _DECODERS}
    for obj in list(f.objects.values()):
        if obj.type.name != "MonoBehaviour":
            continue
        cls_name, status = arena_census.resolve_script_name(obj)
        if status != "ok" or not cls_name:
            continue
        short = cls_name.rsplit(".", 1)[-1]
        decoder = _DECODERS.get(short)
        if decoder is None:
            continue
        raw = obj.get_raw_data()
        record = decoder(raw)
        tobj = _transform_of(obj, f)
        record["path_id"] = obj.path_id
        record["transform_path_id"] = tobj.path_id
        record["parent_transform_path_id"] = _parent_path_id(tobj)
        record["world_pos"] = _world_position(tobj)
        record["name"] = _gameobject_name(obj, f)
        by_class[short][obj.path_id] = record
    return by_class


def _vec(pos) -> list:
    return [pos[0], pos[1], pos[2]]


def _round_vec(pos) -> list:
    return [round(float(v), 4) + 0.0 for v in pos]  # + 0.0 turns -0.0 into 0.0


def _name_sort_key(name: str) -> tuple:
    match = re.match(r"^(?P<stem>.*?)\s*\((?P<index>\d+)\)$", name)
    return (match.group("stem"), int(match.group("index"))) if match else (name, -1)


def scene_points(f, class_name: str) -> list:
    """Name and rounded world position of every MonoBehaviour of one class (born points, mine points)."""
    points = []
    for obj in list(f.objects.values()):
        if obj.type.name != "MonoBehaviour":
            continue
        cls_name, status = arena_census.resolve_script_name(obj)
        if status != "ok" or not cls_name or cls_name.rsplit(".", 1)[-1] != class_name:
            continue
        points.append({"name": _gameobject_name(obj, f),
                       "position": _round_vec(_world_position(_transform_of(obj, f)))})
    return sorted(points, key=lambda p: _name_sort_key(p["name"]))


def scene_census(f, centre, radius: float, area: dict | None = None, floor_y: float | None = None,
                 below_margin: float = 0.0) -> dict:
    """Every Transform of the AI scene grouped by the name of its root object: ``transforms`` (all), ``containers`` (roots exactly at
    the world origin: they carry the children's world positions), ``near`` / ``beyond`` (``radius`` metres horizontally from
    ``centre``, containers left out) and the min / max distance of the counted ones. A group may be mixed
    (``BotCellController``: its root lies at (-258, 0, -342), its one ``Cube`` child on the map); nothing is dropped by this
    function, it only records. With ``floor_y`` (and the play-area ``area`` box) every group also counts ``below_floor`` (world y under
    ``floor_y - below_margin``) and ``outside_play_area`` (x/z outside the box), containers left out (module docstring, "Yard")."""
    transforms = {o.path_id: o for o in f.objects.values() if o.type.name == "Transform"}
    names = {o.path_id: o.read_typetree().get("m_Name", "") for o in f.objects.values() if o.type.name == "GameObject"}
    father, owner = {}, {}
    for pid, tobj in transforms.items():
        tree = tobj.read_typetree()
        father[pid] = (tree.get("m_Father") or {}).get("m_PathID", 0)
        owner[pid] = tree["m_GameObject"]["m_PathID"]

    def root_of(pid):
        seen = set()
        while father[pid]:
            if pid in seen:
                raise HardExtractError("scene census: a parent cycle in the Transform hierarchy")
            seen.add(pid)
            pid = father[pid]
        return pid

    groups: dict = {}
    for pid, tobj in transforms.items():
        root = root_of(pid)
        group = groups.setdefault(names[owner[root]], {"transforms": 0, "containers": 0, "near": 0, "beyond": 0,
                                                       "distances": []})
        if floor_y is not None:
            group.setdefault("below_floor", 0)
            group.setdefault("outside_play_area", 0)
        group["transforms"] += 1
        position = _world_position(tobj)
        if pid == root and max(abs(v) for v in position) < 1e-3:
            group["containers"] += 1
            continue
        distance = horizontal_distance(position, centre)
        group["distances"].append(distance)
        group["near" if distance <= radius else "beyond"] += 1
        if floor_y is not None:
            group["below_floor"] += int(position[1] < floor_y - below_margin)
            group["outside_play_area"] += int(not inside_play_area(position, area))
    out = {}
    for name, group in sorted(groups.items()):
        distances = group.pop("distances")
        group["min_distance"] = round(min(distances), 1) if distances else None
        group["max_distance"] = round(max(distances), 1) if distances else None
        out[name] = group
    totals = {"transforms": sum(g["transforms"] for g in out.values()),
              "near": sum(g["near"] for g in out.values()),
              "beyond": sum(g["beyond"] for g in out.values()),
              "containers": sum(g["containers"] for g in out.values())}
    record = {"centre_xz": [round(centre[0], 2), round(centre[1], 2)], "far_field_radius": radius, "groups": out, "totals": totals}
    if floor_y is not None:
        record["floor_y"] = floor_y
        record["below_floor_margin"] = below_margin
        totals["below_floor"] = sum(g["below_floor"] for g in out.values())
        totals["outside_play_area"] = sum(g["outside_play_area"] for g in out.values())
    return record


def scene_extras(map_key: str, f, spec: dict, area: dict) -> dict:
    """born_points, mine_points and scene_census of a map with an AI_SCENE_DATA row (module docstring, "Autoservice")."""
    out = {}
    for key, class_key, count_key in (("born_points", "born_class", "born_count"), ("mine_points", "mine_class", "mine_count")):
        points = scene_points(f, spec[class_key])
        if len(points) != spec[count_key]:
            raise HardExtractError(f"{map_key}: {len(points)} {spec[class_key]} object(s) in the AI scene, the pinned count is "
                                   f"{spec[count_key]}")
        outside = [p["name"] for p in points if not inside_play_area(p["position"], area)]
        if outside:
            raise HardExtractError(f"{map_key}: {key} {outside} lie outside the play area {area}")
        out[key] = points
    out["scene_census"] = scene_census(f, play_area_centre(area), spec["far_field_radius"], area, spec.get("floor_y"),
                                       spec.get("below_floor_margin", 0.0))
    return out


def extract_map(map_key: str, ai_scene_idx: int, ai_scene_name: str, source: str) -> dict:
    print(f"[extract_ai_anchors] {map_key}: loading level{ai_scene_idx} ({ai_scene_name}) from {source}", file=sys.stderr)
    paths = scene_files({ai_scene_idx: ai_scene_name}, base=source)  # always pass base= explicitly (item 8 note)
    paths.append(f"{source}/globalgamemanagers.assets")
    env = UnityPy.load(*paths)
    level_path = f"{source}/level{ai_scene_idx}"
    f = env.files[level_path]

    by_class = _collect_ai_objects(f)
    core_points = by_class[CORE_POINT_CLASS]
    patrol_points = by_class[PATROL_POINT_CLASS]
    patrol_ways = by_class[PATROL_WAY_CLASS]
    holders = by_class[HOLDER_CLASS]

    if len(holders) != 1:
        raise HardExtractError(f"{map_key}: expected exactly one {HOLDER_CLASS}, found {len(holders)}")
    holder = next(iter(holders.values()))
    holder_ids = {pid for (_file_id, pid) in holder["core_points_pptr"]}
    scanned_ids = set(core_points.keys())
    if holder_ids != scanned_ids:
        raise HardExtractError(
            f"{map_key}: {HOLDER_CLASS}.CorePoints PPtr set {sorted(holder_ids)} does not match the "
            f"class-scan set {sorted(scanned_ids)} -- PPtr vs class-census disagreement"
        )

    if len(patrol_ways) != 1:
        raise HardExtractError(f"{map_key}: expected exactly one {PATROL_WAY_CLASS}, found {len(patrol_ways)}")
    way = next(iter(patrol_ways.values()))

    out_core_points = []
    for pid, cp in sorted(core_points.items(), key=lambda kv: kv[1]["id"]):
        out_core_points.append({
            "id": cp["id"],
            "connection_group_id": cp["connection_group_id"],
            "position": _vec(cp["world_pos"]),
            "name": cp["name"],
        })

    consumed_patrol_point_ids: set[int] = set()
    hubs_out = []
    for file_id, hub_pid in way["points_pptr"]:
        if file_id != 0:
            raise HardExtractError(f"{map_key}: PatrolWay.Points has a cross-file PPtr ({file_id}, {hub_pid}), not expected")
        hub = patrol_points.get(hub_pid)
        if hub is None:
            raise HardExtractError(f"{map_key}: PatrolWay.Points references path_id {hub_pid}, not a decoded PatrolPoint")
        consumed_patrol_point_ids.add(hub_pid)
        sub_points_out = []
        for sfile_id, sub_pid in hub["sub_points_pptr"]:
            if sfile_id != 0:
                raise HardExtractError(f"{map_key}: hub {hub_pid} subPoints has a cross-file PPtr ({sfile_id}, {sub_pid})")
            sub = patrol_points.get(sub_pid)
            if sub is None:
                raise HardExtractError(f"{map_key}: hub {hub_pid} subPoints references path_id {sub_pid}, not a decoded PatrolPoint")
            # PPtr vs scene-hierarchy agreement (module docstring point (b)): the subpoint's OWN
            # Transform.m_Father must literally be the hub's own Transform.
            if sub["parent_transform_path_id"] != hub["transform_path_id"]:
                raise HardExtractError(
                    f"{map_key}: hub {hub_pid} lists subPoint {sub_pid} by PPtr, but that object's Transform "
                    f"parent ({sub['parent_transform_path_id']}) is not the hub's own Transform "
                    f"({hub['transform_path_id']}) -- PPtr/hierarchy disagreement"
                )
            consumed_patrol_point_ids.add(sub_pid)
            sub_points_out.append(_vec(sub["world_pos"]))
        hubs_out.append({
            "core_point_id": hub["core_point_id"],
            "position": _vec(hub["world_pos"]),
            "sub_points": sub_points_out,
        })

    orphans = set(patrol_points.keys()) - consumed_patrol_point_ids
    if orphans:
        raise HardExtractError(
            f"{map_key}: {len(orphans)} PatrolPoint object(s) found by class scan but never reached via "
            f"PatrolWay.Points/hub.subPoints (path_ids {sorted(orphans)}) -- the flat hub/subpoint model "
            "assumed here does not cover this map's data"
        )

    for cp in out_core_points:
        for v in cp["position"]:
            if not math.isfinite(v):
                raise HardExtractError(f"{map_key}: core point {cp['id']} has a non-finite position {cp['position']}")
    for hub in hubs_out:
        for v in hub["position"]:
            if not math.isfinite(v):
                raise HardExtractError(f"{map_key}: hub (core point {hub['core_point_id']}) has a non-finite position")
        for sp in hub["sub_points"]:
            for v in sp:
                if not math.isfinite(v):
                    raise HardExtractError(f"{map_key}: a sub point of hub (core point {hub['core_point_id']}) has a non-finite position")

    sub_point_total = sum(len(h["sub_points"]) for h in hubs_out)
    print(f"[extract_ai_anchors] {map_key}: {len(out_core_points)} core point(s), {len(hubs_out)} hub(s), "
          f"{sub_point_total} sub point(s) -- {len(patrol_points)} PatrolPoint object(s) total, all consumed",
          file=sys.stderr)

    area = PLAY_AREA.get(map_key)
    dropped = None
    if area is not None:
        hubs_out, dropped_hubs = drop_off_map_hubs(out_core_points, hubs_out, area)
        if dropped_hubs:
            dropped = {
                "reason": ("hubs outside the play area (off Arena's own NavMesh); their sub points go with them. "
                           "patrol_ways is empty when no hub is left and the client then builds NavMesh-derived ways"),
                "play_area": {"x": list(area["x"]), "z": list(area["z"])},
                "hubs": len(dropped_hubs),
                "sub_points": sum(len(h["sub_points"]) for h in dropped_hubs),
                "ways_removed": 0 if hubs_out else 1,
            }
            print(f"[extract_ai_anchors] {map_key}: dropped {dropped['hubs']} hub(s) / {dropped['sub_points']} sub point(s) "
                  f"outside the play area {area}; {len(hubs_out)} hub(s) kept", file=sys.stderr)

    result = {
        "_comment": (
            f"PLAN-TWO-MAPS item 8 (docs/progress/two-maps-item-8-ai-anchors.md) -- Arena's own AI patrol "
            f"hub/core-point topology for {map_key}, raw-decoded from the excluded TeamFight_AI scene "
            f"(tools/extract/extract_ai_anchors.py). Loaded at raid start by ArenaMapPort.Client/AiAnchors.cs "
            "in place of AICorePointFallback/PatrolWayFallback's NavMesh-derived synthesis; a missing/invalid "
            f"file ({missing_file_note(map_key)}) keeps that synthesis unchanged. No connection/edge data: "
            "AICorePoint.ConnectionsAtNet is never populated outside the Unity Editor's own Gizmos callbacks "
            "(see extract_ai_anchors.py's module docstring), so every authored core point here has empty "
            "connections, same as today's single synthetic point."
        ),
        "schema_version": SCHEMA_VERSION,
        "map_key": map_key,
        "core_points": out_core_points,
        "patrol_ways": [{"hubs": hubs_out}] if hubs_out or dropped is None else [],
    }
    spec = AI_SCENE_DATA.get(map_key)
    if spec is not None:
        if area is None:
            raise HardExtractError(f"{map_key}: an AI_SCENE_DATA row needs a PLAY_AREA row")
        result.update(scene_extras(map_key, f, spec, area))
        result["_comment"] += (f" {len(result['born_points'])} bot born points, {len(result['mine_points'])} AIMinePoints (AI data, not "
                               "minefields) and a census of the scene's far-field leftovers (beyond "
                               f"{spec['far_field_radius']:g} m of the play area, never exported) are recorded beside them.")
        if "floor_y" in spec:
            result["_comment"] += (f" The census also counts the transforms more than {spec['below_floor_margin']:g} m under the floor "
                                   f"(y {spec['floor_y']:g}) and those outside the play area: Arena's {result['scene_census']['groups']['ParentOfBearingPoints']['below_floor']:,} "
                                   "bearing points lie 3 to 6 m beneath the floor (near the world origin, not hundreds of metres away) and are never exported (PLAN-YARD item 8).")
    if dropped is not None:  # only a map with a PLAY_AREA row that lost hubs; the released sidecars have no such key
        result["dropped"] = dropped
        result["_comment"] += (f" {dropped['hubs']} hub(s) with {dropped['sub_points']} sub point(s) of Arena's PatrolWay "
                               "lie outside the play area and are not shipped (see the extractor's docstring, "
                               "'Iceberg'); with no hub left patrol_ways is empty and PatrolWayFallback builds "
                               "NavMesh-derived ways from the Bot spawn markers.")
    return result


AIRPIT_AI_SCENE_IDX = 33
AIRPIT_AI_SCENE_NAME = "Arena_Airpit_TeamFight_AI"

MAPS = {
    "equator": (EQUATOR_AI_SCENE_IDX, EQUATOR_AI_SCENE_NAME),
    "bay5": (None, BAY5_AI_SCENE_NAME),  # idx resolved at run time (duplicate BuildSettings entry)
    "airpit": (AIRPIT_AI_SCENE_IDX, AIRPIT_AI_SCENE_NAME),  # the `ai` role of plans/airpit.json
}
# Maps written when --map is not given: the two released-before sidecars, unchanged.
DEFAULT_MAPS = ("equator", "bay5")


def map_key_for_plan(plan: dict) -> str:
    """Sidecar key of a plan-driven map: arena_<stem> -> <stem> (airpit -> airpit.ai.json)."""
    return plan["key"].removeprefix("arena_")


def ai_scene_for_plan(plan: dict) -> tuple[int, str]:
    """(BuildSettings index, scene name) of the plan's AI scene, from its ``ai`` scene role."""
    record = scene_for_role(plan, "ai")
    return record["index"], record["name"]


def default_output_path(map_key: str) -> str:
    return os.path.join(DEFAULT_MAPS_DIR, f"{map_key}.ai.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ArenaMapPort AI anchors extractor (PLAN-TWO-MAPS item 8)")
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="Arena EscapeFromTarkovArena_Data dir (read-only)")
    parser.add_argument("--map", action="append", dest="maps", choices=sorted(MAPS), default=None,
                         help="map key to extract; repeatable. Default: equator and bay5.")
    parser.add_argument("--plan", default=None,
                         help="source plan JSON of a plan-driven map; the AI scene is its `ai` role "
                              "(alternative to --map for a map without a MAPS entry)")
    parser.add_argument("--output", default=None,
                         help="output path (only valid with exactly one map); default tools/maps/<key>.ai.json")
    args = parser.parse_args(argv)

    if args.plan and args.maps:
        parser.error("--plan and --map are alternatives")
    jobs = []  # (map key, scene idx or None, scene name)
    if args.plan:
        try:
            plan = load_plan(Path(args.plan))
            # Fail closed if an Arena update moved a scene the plan names (the ai role included).
            verify_scene_mapping(plan, read_build_scenes(Path(args.source)), Path(args.source))
            idx, scene_name = ai_scene_for_plan(plan)
        except (PlanError, OSError) as exc:
            print(f"[extract_ai_anchors] FAILED: {exc}", file=sys.stderr)
            return 2
        jobs.append((map_key_for_plan(plan), idx, scene_name))
    else:
        for map_key in args.maps or DEFAULT_MAPS:
            jobs.append((map_key, *MAPS[map_key]))
    if args.output and len(jobs) != 1:
        parser.error("--output requires exactly one map")

    for map_key, idx, scene_name in jobs:
        if idx is None:
            idx = resolve_bay5_ai_scene_index(args.source)
        data = extract_map(map_key, idx, scene_name, args.source)
        out_path = args.output or default_output_path(map_key)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
        print(f"[extract_ai_anchors] {map_key}: wrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
