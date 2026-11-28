"""Prison NavMesh oracle row, bake inputs and border audit (docs/PLAN-PRISON.md item 10, sidecar half): opened_barriers, start_gates, held_gates,
navmesh_bake_layers, keep_level_borders, bake_bounds, navmesh_bake_exclusions, uses_server_time and the puddle settings, and what the oracle says
about the pockets, the two portcullis gates, the layer-0 solids, the north pocket beyond Arena's mesh, the east balcony stair, the sea and Arena's nine
Scripts-scene border cubes.

Why: the Unity bake is a 15-minute batch run, so everything checkable offline is pinned here, as test_yard_bake_inputs.py did for Yard. The DECIDED_*
constants are the values tools/maps/prison.json carries since item 10; the Prison descriptor row of ArenaMapPort.Shared/ArenaMapDescriptor.cs mirrors them
number for number (the descriptor row and its mirror tests exist since 2026-11-28; Prison left
PENDING_MIRROR_KEYS). Prison was Catalog-only until the promotion commit of release 1.0.0 (umbrella S3, 2026-11-28), so the pins
now describe a released map. Groups, each skipped when its input is absent:

  * constants and code pins (repository only): the validators accept the decided values, ARENA_SOURCES["prison"] is the measured row;
  * the sidecar: tools/maps/prison.json carries every decided key, equal to the constants, and none of the omitted ones;
  * the extracted package work/extract/prison-native-v2 (override the work directory with ARENAMAPPORT_WORK_DIR when the tests run from a git worktree
    without work/): the 176 border cubes, the gates and the static look-alike, the layer census, the layer-0 audit, the anchors against the bounds, the
    water materials;
  * the installed Arena (0.6.2.0.48473, read-only, UnityPy): Arena's NavMeshData (identity placement, 1,943 polygons, 22 components), the surface decoded
    from level99, the anchors on it, the three oracle runs (decided, no gate rows, Arena's own mask; about 50 s each) with Dijkstra routes on the modelled
    mesh, the east balcony stair and the nine border rows on Arena's mesh;
  * the region model (RegionModel, the port bake over the whole bake box; about 25 s per model and a few seconds per component pass): the box decision, the
    north pocket beyond z 3.2, the 176 cubes and the nine rows as solids.

What is NOT here: any Unity bake, any built NavMesh, any host run (item 22 and the first host walk check those).
"""
import contextlib
import heapq
import io
import json
import math
import os
import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "extract"))
import extract_door_poses as door_poses  # noqa: E402
import navmesh_diff as nd  # noqa: E402
import port_colliders as pc  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

_CACHE: dict = {}
PACKAGE = WORK / "extract" / "prison-native-v2"
MAIN_SCENE = "Arena_Prison"
TEAMFIGHT_DS = "Arena_Prison_TeamFight_DesignStuff"                 # DOORS, SPAWNS, CAPTURE_POINT and the 176 border cubes
HAVE_PACKAGE = (PACKAGE / "scenes" / f"{TEAMFIGHT_DS}.json").is_file()
ARENA_DATA = Path(nd.DEFAULT_ARENA_DATA)
# The Arena-dependent pins were measured on 0.6.2.0.48473 (2026-11-28). A newer build may legitimately differ, so those tests skip with their reason
# instead of turning red until its build is checked and added here.
PINNED_ARENA_BUILD = ("0.6.2.",)
HAVE_ARENA = (ARENA_DATA / "sharedassets99.assets").is_file() and (ARENA_DATA / "level99").is_file() \
    and door_poses.arena_version(ARENA_DATA).startswith(PINNED_ARENA_BUILD)
PRISON = nd.ARENA_SOURCES["prison"]
BORDERS = REPO / "tools" / "maps" / "prison.borders.json"

# ---------------------------------------------------------------------------------------------------------------------
# The decided values (2026-11-28), sidecar spelling. The C# descriptor names are in the comments.
# ---------------------------------------------------------------------------------------------------------------------
# The two portcullis gates of the TeamFight DesignStuff scene's DOORS, as unit paths: the strings the rows of prison.doors.json carry (a row matches its
# barrier by the EXACT string, BakeNavMesh.ResolveOpenedBarriers). Descriptor: OpenedBarriers, StartGates. Arena baked its mesh with both open. Nothing is
# held (HeldGates): Arena authors no gate that stays shut after the release.
OPENED_BARRIERS = ["DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate"]
START_GATES = list(OPENED_BARRIERS)
HELD_GATES: list = []
# Arena's NavMeshSurface mask 0x40042A00 (layers 9/11/13/18/30) plus 29: the 176 TeamFight border cubes stay active scene objects (KeepLevelBorders, the
# only bound of the map: they close the north pier and the sea side), so they are bake sources like Bowl's, Iceberg's, Autoservice's and Yard's. No layer 0:
# the only live layer-0 solids in the play space are the two SPAWN_BOUND boxes (dropped by name), see PackageLayerAuditTests.
ARENA_LAYERS = [9, 11, 13, 18, 30]
NAVMESH_BAKE_LAYERS = [9, 11, 13, 18, 29, 30]               # NavMeshBakeLayers
KEEP_LEVEL_BORDERS = True                                   # KeepLevelBorders
# x -75..45 and z -113..10: the 176 cubes' union (x -74.1..44.2, z -111.2..8.7) rounded outward; z max 10 where Arena's mesh stops at 3.2 (its volume edge):
# the north pocket's markers stand up to z 5.5 and its cap wall at z 8.2. y -3..12: the lowest main floor is -1.85, the highest 8.45 (+ 1.7 agent = 10.15);
# y -4..16 (the survey's start values) and 36 give the SAME main component and the same anchors, they only add roof islands (y 9.95..14.15, 962 m2 at
# 16) and sea-bed slopes that nobody can reach (RegionModelTests, the oracle decides: lower box top and bottom, nothing connected is lost).
BAKE_BOUNDS = [-75, 45, -3, 12, -113, 10]                   # BakeBounds [min_x, max_x, min_y, max_y, min_z, max_z]
NAVMESH_BAKE_EXCLUSIONS: list = []                          # NavMeshBakeExclusions: none (the three hulls Arena walks through are no routes)
USES_SERVER_TIME = True                                     # UsesServerTime (decision D2: server time)
LOCALE_NAME = "Arena: Fort"                                 # LocaleName (the lead's default, Arena's own name for the place)
# Water decals: the rain-driven 'puddle' (the material id of Equator, Air Pit, Bowl, Iceberg, Autoservice and Yard). Soil carries the majority of the
# floors under the 32 puddle renderers (Bowl's precedent, lights hand-off 6.1).
PUDDLE_WATER_MATERIAL_NAMES = ["0877f2335044042e"]          # PuddleWaterMaterialNames
PUDDLE_EXTRA_SURFACES = ["Soil"]                            # PuddleExtraSurfaces

DECIDED_SIDECAR_KEYS = {
    "locale_name": LOCALE_NAME,
    "opened_barriers": OPENED_BARRIERS,
    "start_gates": START_GATES,
    "held_gates": HELD_GATES,
    "navmesh_bake_layers": NAVMESH_BAKE_LAYERS,
    "keep_level_borders": KEEP_LEVEL_BORDERS,
    "bake_bounds": BAKE_BOUNDS,
    "navmesh_bake_exclusions": NAVMESH_BAKE_EXCLUSIONS,
    "uses_server_time": USES_SERVER_TIME,
    "puddle_water_material_names": PUDDLE_WATER_MATERIAL_NAMES,
    "puddle_extra_surfaces": PUDDLE_EXTRA_SURFACES,
    "has_native_water": True,        # the promotion rows (1.0.0, umbrella S3): validate_map_descriptors ties the flags to NATIVE_WATER_MAP_KEYS / NATIVE_GRASS_MAP_KEYS
    "has_native_grass": True,
}
# Keys the sidecar must NOT carry, and why: no authored_borders (the AirPit shape), no emission cap or floor (the strongest emissive material is 1.43), no shader
# fallback names and no distant shadow rows (lights hand-off 6.1: no rows needed). has_native_water and has_native_grass moved to DECIDED_SIDECAR_KEYS with the
# 1.0.0 promotion, which added Prison to NATIVE_WATER_MAP_KEYS and NATIVE_GRASS_MAP_KEYS.
OMITTED_SIDECAR_KEYS = ("authored_borders", "emission_cap", "emission_floor", "shader_fallback_names",
                        "distant_shadow_caster_paths")

# Anchors: every position is read from the tracked sidecars (no literal copy of a position).
MODES = json.loads((REPO / "tools" / "maps" / "prison.modes.json").read_text(encoding="utf-8"))
BOTS = json.loads((REPO / "tools" / "maps" / "prison.bots.json").read_text(encoding="utf-8"))
EXITS = json.loads((REPO / "tools" / "maps" / "prison.exits.json").read_text(encoding="utf-8"))["exits"]
CAPTURE_POINT = tuple(MODES["capture_point"]["position"])
EXIT_NORTH, EXIT_SOUTH = EXITS[0]["name"], EXITS[1]["name"]


def sidecar(name="prison.json"):
    return json.loads((REPO / "tools" / "maps" / name).read_text(encoding="utf-8"))


def door_rows():
    """The rows the bake reads (ArenaPaths.DoorRows) from tools/maps/prison.doors.json: the sidecar next to the descriptor."""
    if "rows" not in _CACHE:
        _CACHE["rows"] = pc.load_door_rows(REPO / "tools" / "maps" / "prison.doors.json", "arena_prison")
    return _CACHE["rows"]


def anchors():
    """name -> position of the capture point, the 20 markers, the 4 Player rows, the 20 Bot rows and the 2 exits (47 probes)."""
    out = {"capture": CAPTURE_POINT}
    for side in ("south", "north"):
        for m in MODES["spawn_markers"][side]:
            out[m["name"].replace(" ", "_")] = tuple(m["position"])
    for p in BOTS["player_spawns"]:
        out[p["id"]] = tuple(p["position"])
    for p in BOTS["bot_spawns"]:
        out[p["id"]] = tuple(p["position"])
    for e in EXITS:
        out[e["name"]] = tuple(e["position"])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# 1. constants and code pins
# ---------------------------------------------------------------------------------------------------------------------
class DecidedValuesTests(unittest.TestCase):
    def decided(self):
        return {k: v for k, v in DECIDED_SIDECAR_KEYS.items()}

    def test_the_validators_accept_the_decided_values(self):
        self.assertEqual(VD.bake_input_errors(self.decided()), [])
        self.assertEqual(VD.puddle_errors({"puddle_water_material_names": PUDDLE_WATER_MATERIAL_NAMES}), [])

    def test_every_gate_is_a_start_gate_and_nothing_is_held(self):
        self.assertEqual(START_GATES, OPENED_BARRIERS)
        self.assertEqual(HELD_GATES, [])
        self.assertEqual(len(set(OPENED_BARRIERS)), 2)

    def test_the_barriers_are_exactly_the_motion_barriers_of_the_doors_sidecar(self):
        rows = json.loads((REPO / "tools" / "maps" / "prison.doors.json").read_text(encoding="utf-8"))["poses"]
        self.assertEqual(len(rows), 2)                                          # one translate row per gate, no switch row, no lamp group
        self.assertEqual(sorted({p["barrier"] for p in rows if "switch" not in p}), sorted(OPENED_BARRIERS))
        self.assertEqual([p for p in rows if "switch" in p], [])
        for p in rows:                                                          # both only rise: the footprint of a closed gate is its open footprint
            self.assertEqual(p["closed"]["euler"], p["open"]["euler"])
            self.assertEqual(p["closed"]["position"][::2], p["open"]["position"][::2])
            self.assertEqual(p["ease"], "linear")

    def test_the_layer_list_is_arenas_surface_mask_plus_the_border_layer(self):
        self.assertEqual(sorted(ARENA_LAYERS + [29]), NAVMESH_BAKE_LAYERS)
        self.assertEqual(sum(1 << layer for layer in ARENA_LAYERS), PRISON.layer_mask)
        self.assertEqual(PRISON.layer_mask, 0x40042A00)
        self.assertEqual(PRISON.layer_mask, nd.AIRPIT_ARENA_LAYER_MASK)         # the AI scenes of AirPit, Iceberg, Autoservice, Yard and Prison share it
        self.assertIn(29, NAVMESH_BAKE_LAYERS)                                  # keep_level_borders without 29 is rejected
        self.assertNotIn(4, NAVMESH_BAKE_LAYERS)                                # the sea plane
        self.assertNotIn(0, NAVMESH_BAKE_LAYERS)                                # no layer-0 solid stands in the play space (PackageLayerAuditTests)
        self.assertTrue(KEEP_LEVEL_BORDERS)

    def test_keep_level_borders_without_layer_29_is_rejected(self):
        bad = dict(self.decided(), navmesh_bake_layers=list(ARENA_LAYERS))
        self.assertTrue(any("layer 29" in e for e in VD.bake_input_errors(bad)))

    def test_the_bake_box_is_ordered_and_sits_inside_arenas_own_volume_except_the_north_edge(self):
        x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
        self.assertTrue(x0 < x1 and y0 < y1 and z0 < z1)
        # Arena's NavMeshSurface volume: centre (-8.32, 2.0, -61.75), size 143.96 x 121.99 x 129.90 -> x -80.30..63.66, z -126.70..3.20 (ArenaMeshTests)
        self.assertGreaterEqual(x0, -80.3)
        self.assertLessEqual(x1, 63.66)
        self.assertGreaterEqual(z0, -126.7)
        # the 176 cubes' union rounded outward (PackageBorderTests): x -74.1..44.2, z -111.2..8.7
        self.assertLessEqual(x0, -74.1)
        self.assertGreaterEqual(x1, 44.2)
        self.assertLessEqual(z0, -111.2)
        self.assertGreaterEqual(z1, 8.7)
        # the north edge: Arena's mesh stops at its volume edge z 3.2, the north pocket (markers to z 5.5, cap wall z 8.2) lies beyond it
        self.assertGreater(z1, 3.2 + 4.0)
        self.assertLessEqual(y0, -1.85 - 1.0)                 # the lowest main floor of the port model (Arena's -1.71) plus a margin; the sea plane is -3.5
        self.assertGreaterEqual(y1, 8.45 + 1.7)               # the highest main floor (the catwalk) plus the agent

    def test_no_bake_exclusion_is_needed_and_none_overlaps_a_barrier(self):
        self.assertEqual(NAVMESH_BAKE_EXCLUSIONS, [])
        for path in NAVMESH_BAKE_EXCLUSIONS:
            self.assertFalse(any(path == b or path.startswith(b + "/") for b in OPENED_BARRIERS), path)

    def test_the_water_material_is_unique(self):
        self.assertEqual(len(set(PUDDLE_WATER_MATERIAL_NAMES)), len(PUDDLE_WATER_MATERIAL_NAMES))


class SidecarTests(unittest.TestCase):
    def test_the_sidecar_carries_every_decided_value_and_they_are_equal(self):
        data = sidecar()
        self.assertEqual([k for k in DECIDED_SIDECAR_KEYS if k not in data], [])
        for key, expected in DECIDED_SIDECAR_KEYS.items():
            self.assertEqual(data[key], expected, key)
        for key in OMITTED_SIDECAR_KEYS:
            self.assertNotIn(key, data, key)
        self.assertEqual(VD.bake_input_errors(data), [])
        self.assertEqual(data["key"], "arena_prison")
        self.assertEqual((data["icon_x"], data["icon_y"]), (234, 731))                  # unchanged (the pin and ink rules pass, markers.json has no display block)
        self.assertEqual(data["infiltration_name"], "ArenaPrison")
        self.assertEqual(data["db_base_json_path"], "arena_prison/base.json")
        self.assertEqual(data["template_key"], "factory4_day")
        self.assertEqual(data["fog_color"], [0.11436131596565247, 0.10316292196512222, 0.07920660823583603])    # the SUMMER Scripts scene's (scene 97)

    def test_the_texts_are_port_authored_and_carry_no_test_build_wording(self):
        data = sidecar()
        for text in (data["locale_name"], data["locale_description"]):
            self.assertNotIn("spike", text.lower())
            self.assertNotIn("Internal test build", text)
        self.assertNotIn("(spike)", data["locale_name"])
        self.assertGreater(len(data["locale_description"]), 120)

    def test_the_other_sidecars_keep_their_bake_inputs(self):
        # a regression guard: item 10 touches no other map's inputs
        bowl, iceberg, auto, yard = sidecar("bowl.json"), sidecar("iceberg.json"), sidecar("autoservice.json"), sidecar("yard.json")
        self.assertIs(bowl["keep_level_borders"], True)
        self.assertEqual(bowl["navmesh_bake_layers"], [9, 11, 18, 29, 30])
        self.assertEqual(iceberg["bake_bounds"], [-62, 121, -3, 8, -131, -33])
        self.assertEqual(iceberg["navmesh_bake_layers"], [9, 11, 13, 18, 29, 30])
        self.assertEqual(auto["bake_bounds"], [-415, -331, -5, 2, 464, 515])
        self.assertEqual(yard["bake_bounds"], [-67, 21, 4, 14, -1, 162])
        self.assertEqual(yard["navmesh_bake_layers"], [0, 9, 11, 13, 18, 29, 30])
        for stem in ("equator", "bay5", "airpit"):
            self.assertNotIn("keep_level_borders", sidecar(f"{stem}.json"), stem)


class ArenaSourceRowTests(unittest.TestCase):
    def test_the_row_is_the_measured_one(self):
        self.assertEqual((PRISON.key, PRISON.assets, PRISON.path_id), ("arena_prison", "sharedassets99.assets", 2))
        self.assertEqual((PRISON.ai_scene_index, PRISON.ai_scene_name), (99, "Arena_Prison_Ai"))
        self.assertEqual(PRISON.layer_mask, 0x40042A00)
        self.assertEqual(PRISON.package, "work/extract/prison-native-v2")

    def test_the_ai_scene_is_the_ai_role_of_the_source_plan(self):
        try:
            derived = nd.arena_source_from_plan(REPO / "tools" / "extract" / "plans" / "prison.json", PRISON)
        except ImportError:
            self.skipTest("UnityPy is not installed")
        self.assertEqual(derived, PRISON)
        plan = json.loads((REPO / "tools" / "extract" / "plans" / "prison.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["index"], s["name"]) for s in plan["navmesh_scenes"]], [(99, "Arena_Prison_Ai")])

    def test_map_prison_selects_the_navmesh_mask_ai_scene_and_package(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            parser_error = None
            try:
                nd.main(["--map", "prison", "--help"])
            except SystemExit as exc:
                parser_error = exc.code
        self.assertEqual(parser_error, 0)                                      # argparse accepted the choice and printed the help


# ---------------------------------------------------------------------------------------------------------------------
# 2. the extracted package
# ---------------------------------------------------------------------------------------------------------------------
def colliders():
    if "cset" not in _CACHE:
        _CACHE["cset"] = pc.load_package_colliders(PACKAGE)
    return _CACHE["cset"]


def owner_box(cset, o):
    t = cset.tris[o.tri_start:o.tri_start + o.tri_count].reshape(-1, 3)
    return t.min(axis=0), t.max(axis=0)


def decided_marks(cset, layers=None, keep=True):
    """Mark the colliders as the decided bake would (barriers with the door rows); returns the source mask for `layers`."""
    pc.mark_barriers(cset, OPENED_BARRIERS, door_rows())
    pc.mark_bake_exclusions(cset, NAVMESH_BAKE_EXCLUSIONS)
    return pc.source_owner_mask(cset, layer_mask=pc.layers_to_mask(NAVMESH_BAKE_LAYERS if layers is None else layers), keep_borders=keep)


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class PackageBorderTests(unittest.TestCase):
    def test_176_cubes_on_layer_29_all_in_the_teamfight_design_scene(self):
        cset = colliders()
        cubes = [o for o in cset.owners if o.layer == 29]
        self.assertEqual(len(cubes), 176)
        self.assertEqual({o.scene for o in cubes}, {TEAMFIGHT_DS})
        self.assertTrue(all(o.path.startswith("Arena_Prison_TeamFight_LevelBorders/Cube_LevelBorder") for o in cubes))
        self.assertTrue(all(o.active and o.enabled and not o.trigger for o in cubes))

    def test_the_name_prefix_rule_cannot_touch_the_cubes(self):
        # BakeNavMesh's LevelBorder* name prefix: no segment of the 176 paths starts with it ('Arena_Prison_TeamFight_LevelBorders' and 'Cube_LevelBorder (N)'
        # do not); with keep_level_borders the rule is exempt anyway, the layer rule is what matters
        for o in colliders().owners:
            if o.layer == 29:
                self.assertFalse(any(seg.startswith("LevelBorder") for seg in o.path.split("/")), o.path)

    def test_the_union_of_the_cubes_is_the_bake_box_before_rounding(self):
        cset = colliders()
        boxes = [owner_box(cset, o) for o in cset.owners if o.layer == 29]
        lo = np.min([b[0] for b in boxes], axis=0)
        hi = np.max([b[1] for b in boxes], axis=0)
        np.testing.assert_allclose(np.r_[lo, hi], [-74.1, -0.5, -111.2, 44.2, 13.2, 8.7], atol=0.1)
        x0, x1, _y0, _y1, z0, z1 = BAKE_BOUNDS
        self.assertTrue(x0 <= lo[0] and hi[0] <= x1 and z0 <= lo[2] and hi[2] <= z1)

    def test_the_decided_bake_keeps_all_176_as_sources(self):
        cset = colliders()
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        self.assertEqual(sum(1 for o, s in zip(cset.owners, mask) if o.layer == 29 and s), 176)
        mask_no = decided_marks(cset, layers=ARENA_LAYERS, keep=False)
        pc.mark_barriers(cset, [])
        self.assertEqual(sum(1 for o, s in zip(cset.owners, mask_no) if o.layer == 29 and s), 0)

    def test_the_cubes_carry_no_ballistic_component_and_no_physics_material(self):
        scene = json.loads((PACKAGE / "scenes" / f"{TEAMFIGHT_DS}.json").read_text(encoding="utf-8"))
        cubes = [o for o in scene["objects"] if o["name"].startswith("Cube_LevelBorder")]
        self.assertEqual(len(cubes), 176)
        for o in cubes:
            kinds = {c["type"] for c in o["components"]}
            self.assertEqual(kinds, {"MeshFilter", "MeshRenderer", "BoxCollider"}, o["name"])


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class PackageGateTests(unittest.TestCase):
    def test_each_barrier_path_names_one_gate_and_every_row_finds_its_part(self):
        cset = colliders()
        pc.mark_barriers(cset, OPENED_BARRIERS, door_rows())
        try:
            self.assertEqual(sorted(cset.unresolved_barriers) if hasattr(cset, "unresolved_barriers") else [], [])
            blocked = sorted(o.path for o in cset.owners if o.barrier_blocked)
        finally:
            pc.mark_barriers(cset, [])
        # the root of each gate unit moves (part ""), so all of its colliders go: a layer-18 box and a layer-12 ballistic one per gate
        self.assertEqual(blocked, ["DOORS/SPAWN_GATE_DEF/SPAWN_GATE_DEF_BALLISTIC_metalthin", "DOORS/SPAWN_GATE_DEF/SPAWN_GATE_DEF_COLLIDER",
                                   "DOORS/Tower_spawn_gate/Tower_spawn_gate_BALLISTIC_metalthick", "DOORS/Tower_spawn_gate/Tower_spawn_gate_COLLIDER"])

    def test_the_bake_drops_both_gates_and_keeps_the_static_look_alike_high_above_the_pocket_floor(self):
        cset = colliders()
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        by = {o.path: bool(s) for o, s in zip(cset.owners, mask)}
        self.assertFalse(by["DOORS/SPAWN_GATE_DEF/SPAWN_GATE_DEF_COLLIDER"])
        self.assertFalse(by["DOORS/Tower_spawn_gate/Tower_spawn_gate_COLLIDER"])
        # 'Tower_spawn_gate (1)' is a third unit with no animator, no row and no barrier entry: its layer-18 collider stays a source ...
        self.assertTrue(by["DOORS/Tower_spawn_gate (1)/Tower_spawn_gate_COLLIDER"])
        owner = next(o for o in cset.owners if o.path == "DOORS/Tower_spawn_gate (1)/Tower_spawn_gate_COLLIDER")
        lo, hi = owner_box(cset, owner)
        # ... as a lintel over the north pocket (x -1.26..4.88, z -0.66..-0.47), its underside 3.2 m above the pocket floor (4.14..4.19): no lane is narrowed
        self.assertAlmostEqual(float(lo[1]), 7.44, delta=0.02)
        self.assertGreater(float(lo[1]) - 4.21, 1.7 + 1.0)
        self.assertTrue(-1.3 <= lo[0] and hi[0] <= 4.9 and -0.7 <= lo[2] and hi[2] <= -0.4)

    def test_the_open_gates_clear_the_player_and_the_south_one_is_tight(self):
        cset = colliders()
        rows = {p["barrier"]: p for p in json.loads((REPO / "tools" / "maps" / "prison.doors.json").read_text(encoding="utf-8"))["poses"]}
        rise = {b: rows[b]["open"]["position"][1] - rows[b]["closed"]["position"][1] for b in OPENED_BARRIERS}
        self.assertAlmostEqual(rise["DOORS/SPAWN_GATE_DEF"], 2.402, places=3)
        self.assertAlmostEqual(rise["DOORS/Tower_spawn_gate"], 1.900, places=3)
        south = next(o for o in cset.owners if o.path == "DOORS/Tower_spawn_gate/Tower_spawn_gate_COLLIDER")
        north = next(o for o in cset.owners if o.path == "DOORS/SPAWN_GATE_DEF/SPAWN_GATE_DEF_COLLIDER")
        s_bottom = float(owner_box(cset, south)[0][1]) + rise["DOORS/Tower_spawn_gate"]
        n_bottom = float(owner_box(cset, north)[0][1]) + rise["DOORS/SPAWN_GATE_DEF"]
        # the floor under the south lane is -0.45..-0.39 on Arena's mesh (OracleTests), under the north lane 4.19..4.21: clear heights of the open gates
        self.assertAlmostEqual(s_bottom, 1.49, delta=0.02)
        self.assertAlmostEqual(n_bottom, 6.59, delta=0.02)
        self.assertGreater(s_bottom - (-0.39), 1.7 + 0.15)                 # 1.88 m at the highest floor sample against the 1.7 m agent: a margin of 0.18 m
        self.assertLess(s_bottom - (-0.39), 2.0)                           # tight: the first host walk through the south gate is the check
        self.assertGreater(n_bottom - 4.21, 2.3)

    def test_the_two_spawn_bounds_are_dropped_by_name_and_cover_both_pockets(self):
        cset = colliders()
        bounds = [o for o in cset.owners if o.path.startswith("SPAWNS/SPAWN_BOUND")]
        self.assertEqual(sorted(o.path for o in bounds), ["SPAWNS/SPAWN_BOUND_DEFENCE", "SPAWNS/SPAWN_BOUND_FIGHTER"])
        self.assertTrue(all(o.layer == 0 and not o.trigger for o in bounds))
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        self.assertFalse(any(m for o, m in zip(cset.owners, mask) if o.path.startswith("SPAWNS/")))
        for o in bounds:
            lo, hi = owner_box(cset, o)
            if o.path.endswith("FIGHTER"):
                # x -28.1..10.1, z -118.0..-88.9: about 700 m2, MUCH larger than the sealed room (gate at z -95): 6 m of open yard in front of the gate
                np.testing.assert_allclose([lo[0], hi[0], lo[2], hi[2]], [-28.1, 10.1, -118.0, -88.9], atol=0.1)
            else:
                np.testing.assert_allclose([lo[0], hi[0], lo[2], hi[2]], [-4.6, 8.5, -7.7, 9.0], atol=0.1)


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class PackageLayerAuditTests(unittest.TestCase):
    def test_layer_census_of_the_live_colliders(self):
        from collections import Counter
        cset = colliders()
        self.assertEqual(len(cset.owners), 6807)
        self.assertEqual(sorted(Counter(o.layer for o in cset.owners).items()),
                         [(0, 36), (4, 1), (9, 14), (12, 3707), (13, 20), (18, 2836), (29, 176), (30, 17)])

    def test_the_bake_source_table_of_the_decided_configuration(self):
        from collections import Counter
        cset = colliders()
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        by_layer = Counter(o.layer for o, s in zip(cset.owners, mask) if s)
        self.assertEqual(sorted(by_layer.items()), [(9, 14), (18, 2834), (29, 176), (30, 17)])
        self.assertEqual(int(mask.sum()), 3041)

    def test_layer_zero_holds_no_solid_the_mesh_would_run_through(self):
        # EFT's physics matrix (read from globalgamemanagers for Yard, identical in Arena's file): Player (8) collides with 0, 3, 6, 7, 8, 9, 11, 18, 29.
        # The 36 live layer-0 colliders: the two SPAWN_BOUND boxes (dropped by name and disabled at raid start), two NO_CULLING boxes 12 to 15 m above
        # the central yard (y 11.6..17.7: over the roofs), and 32 'Rock_group_11(Clone)' background rocks, of which four stand in the bake box: their tops
        # (-1.9 to -4.5) lie 2.7 to 6 m below Arena's walkable floor over the same x/z (ArenaMeshTests), they are sea rocks under the ground.
        cset = colliders()
        zero = [o for o in cset.owners if o.layer == 0]
        self.assertEqual(len(zero), 36)
        rocks = [o for o in zero if "Rock_group_11(Clone)" in o.path]
        culling = [o for o in zero if o.path.startswith("NO_CULLING/")]
        bounds = [o for o in zero if o.path.startswith("SPAWNS/SPAWN_BOUND")]
        self.assertEqual((len(rocks), len(culling), len(bounds)), (32, 2, 2))
        for o in culling:
            self.assertGreaterEqual(float(owner_box(cset, o)[0][1]), 11.5)
        x0, x1, _y0, _y1, z0, z1 = BAKE_BOUNDS
        inside = [o for o in rocks if owner_box(cset, o)[1][0] >= x0 and owner_box(cset, o)[0][0] <= x1
                  and owner_box(cset, o)[1][2] >= z0 and owner_box(cset, o)[0][2] <= z1]
        self.assertEqual(len(inside), 4)
        self.assertLess(max(float(owner_box(cset, o)[1][1]) for o in inside), -1.8)

    def test_sea_bed_rocks_lie_wholly_below_the_box_and_thirty_sources_wholly_above_the_survey_box(self):
        # sources whose AABB lies wholly under the box bottom: 16 at -3 (the sea-bed rocks and one collider), 2 under the survey's -4 ('Granite_Rock' and
        # 'AM_Rock_01'): they cannot carry floor the main component uses (its lowest point is -1.85); 30 sources lie wholly above the survey's top of 16
        cset = colliders()
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        src = [(o, owner_box(cset, o)) for o, s in zip(cset.owners, mask) if s]
        self.assertEqual(sum(1 for _o, (_lo, hi) in src if hi[1] < BAKE_BOUNDS[2]), 16)
        below_4 = [o.path.rsplit("/", 1)[-1] for o, (_lo, hi) in src if hi[1] < -4.0]
        self.assertEqual(sorted(below_4), ["AM_Rock_01_COLLIDER", "Granite_Rock_COLLIDER"])
        self.assertEqual(sum(1 for _o, (lo, _hi) in src if lo[1] > 16.0), 30)
        self.assertEqual(sum(1 for _o, (lo, _hi) in src if lo[1] > BAKE_BOUNDS[3]), 126)

    def test_the_sea_plane_is_layer_4_at_minus_3_5_and_no_source(self):
        cset = colliders()
        sea = [o for o in cset.owners if o.layer == 4]
        self.assertEqual([o.path for o in sea], ["Sea/Plane"])
        lo, hi = owner_box(cset, sea[0])
        self.assertAlmostEqual(float(lo[1]), -3.5, places=3)
        self.assertAlmostEqual(float(hi[1]), -3.5, places=3)
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        self.assertFalse(mask[cset.owners.index(sea[0])])
        self.assertGreater(-3.5 - BAKE_BOUNDS[2], -1.0)                    # the box bottom lies 0.5 m above the sea plane, 1.15 m under the lowest main floor

    def test_no_layer_twelve_or_twentytwo_collider_is_a_bake_source(self):
        cset = colliders()
        mask = decided_marks(cset)
        pc.mark_barriers(cset, [])
        self.assertFalse(any(s for o, s in zip(cset.owners, mask) if o.layer in (12, 22, 26, 13, 4, 0)))


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class PackageAnchorTests(unittest.TestCase):
    def test_the_bake_box_holds_every_marker_row_exit_and_the_capture_point_with_room(self):
        x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
        for name, (x, y, z) in anchors().items():
            self.assertTrue(x0 + 0.4 <= x <= x1 - 0.4 and z0 + 0.4 <= z <= z1 - 0.4, name)
            self.assertTrue(y0 + 1.0 <= y <= y1 - 1.7, name)

    def test_the_rows_are_the_decided_layout(self):
        self.assertEqual((len(BOTS["player_spawns"]), len(BOTS["bot_spawns"]), len(EXITS)), (4, 20, 2))
        self.assertEqual(len(anchors()), 47)


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class PackagePuddleTests(unittest.TestCase):
    WATER_SHADER = "Decal/Water Deferred Decal"

    @classmethod
    def setUpClass(cls):
        cls.materials = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in (PACKAGE / "materials").glob("*.json")}
        cls.users: dict = {}
        for f in sorted((PACKAGE / "scenes").glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            objs = {o["id"]: o for o in data["objects"]}

            def active(o):
                while o is not None:
                    if not o.get("active", True):
                        return False
                    o = objs.get(o.get("parent_id"))
                return True

            for o in data["objects"]:
                for c in o.get("components", []):
                    if c["type"] != "MeshRenderer":
                        continue
                    for mid in c.get("material_ids", []):
                        cls.users.setdefault(mid, []).append((data["scene_name"], o["name"], active(o) and c.get("enabled", True)))

    def test_three_materials_use_the_water_decal_shader_and_only_the_rain_puddle_is_listed(self):
        water = {k for k, m in self.materials.items() if m.get("shader") == self.WATER_SHADER}
        # 0877... 'puddle' (USERAIN), 1177... 'City_puddle_atlas_Yellow' (one renderer, yellow: oil or fuel by name and colour, inferred) and aa54...
        # a wet mold decal atlas (walls and floors, not a puddle by name): the lights hand-off decided to list the first only
        self.assertEqual(water, {"0877f2335044042e", "1177a5dacb375a20", "aa54d9752ed43430"})
        self.assertEqual(set(PUDDLE_WATER_MATERIAL_NAMES), {"0877f2335044042e"})
        material = self.materials["0877f2335044042e"]
        self.assertEqual((material["source_name"], material["keywords"]), ("puddle", ["USERAIN"]))
        users = self.users["0877f2335044042e"]
        self.assertEqual(len(users), 32)
        self.assertTrue(all(live for _s, _n, live in users))

    def test_soil_carries_the_majority_of_the_floors_so_it_is_an_extra_surface(self):
        # the lights hand-off's census (crude AABB, not a raycast): Soil 18, Concrete 7, MetalThin 4, Stone 1, Plastic 1, WoodThick 1 under the 32
        # renderers; Concrete and Asphalt count anyway, Bowl's precedent adds Soil
        self.assertEqual(PUDDLE_EXTRA_SURFACES, ["Soil"])


# ---------------------------------------------------------------------------------------------------------------------
# 3. the installed Arena
# ---------------------------------------------------------------------------------------------------------------------
def arena_mesh():
    if "mesh" not in _CACHE:
        _CACHE["mesh"], _CACHE["meta"] = nd.load_arena_mesh(nd.DEFAULT_ARENA_DATA, PRISON.assets, PRISON.path_id)
    return _CACHE["mesh"], _CACHE["meta"]


def arena_samples():
    if "samples" not in _CACHE:
        import navmesh_oracle as no
        mesh, _meta = arena_mesh()
        pts, polys = no.sample_polygons(mesh, 0.2, origin=(0.05, 0.05))
        _CACHE["samples"] = (pts, mesh.labels[polys])
    return _CACHE["samples"]


@unittest.skipUnless(HAVE_ARENA, "no checked Arena build is installed (the installed build must start with one of " + ", ".join(PINNED_ARENA_BUILD) + ")")
class ArenaMeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        cls.mesh, cls.meta = arena_mesh()

    def test_the_placement_is_the_identity_so_the_oracle_needs_no_yaw(self):
        self.assertEqual((self.meta["position"], self.meta["rotation"]), ([0.0, 0.0, 0.0], [-0.0, -0.0, -0.0, 1.0]))
        self.assertTrue(self.mesh.placement.is_identity)
        settings = self.meta["settings"]
        self.assertAlmostEqual(settings["agentRadius"], 0.3, places=6)
        self.assertAlmostEqual(settings["agentHeight"], 1.7, places=6)
        self.assertAlmostEqual(settings["agentSlope"], 48.0, places=3)
        self.assertAlmostEqual(settings["agentClimb"], 0.38, places=6)
        self.assertAlmostEqual(settings["cellSize"], 0.07, places=6)

    def test_polygons_triangles_vertices_and_tiles(self):
        self.assertEqual(self.mesh.poly_count, 1943)
        self.assertEqual(int((self.mesh.poly_nverts - 2).sum()), 3251)
        self.assertEqual(len(self.mesh.verts), 3415)
        self.assertEqual((len(self.mesh.tiles), self.meta["tiles_total"]), (46, 81))

    def test_twenty_two_components_the_island_and_21_ledges_roofs_and_sea_bed_pieces(self):
        import navmesh_oracle as no
        components = no.component_summary(self.mesh)
        self.assertEqual(len(components), 22)
        self.assertEqual(components[0]["polygons"], 1717)
        main = components[0]
        self.assertAlmostEqual(main["area_xz"], 4082.8, delta=0.5)
        for got, want in zip(main["min"] + main["max"], [-67.55, -1.71, -110.32, 43.61, 8.41, 3.22]):
            self.assertAlmostEqual(got, want, delta=0.06)
        # the three roof islands (y 11.2..14.1: 75.8, 50.1 and 43.1 m2) and the rest: ledges, rocks and the sea bed (y -8 to -2.9)
        roofs = [c for c in components[1:] if c["min"][1] > 10.0]
        self.assertEqual(len(roofs), 6)
        self.assertAlmostEqual(max(c["area_xz"] for c in roofs), 75.8, delta=0.3)
        self.assertAlmostEqual(max(c["max"][1] for c in components[1:]), 14.08, delta=0.05)
        self.assertEqual(sum(1 for c in components[1:] if c["max"][1] < -2.0), 13)        # sea-bed and shore pieces (y -10.7 to -2.1), none above -2.0

    def test_the_main_component_ends_at_z_3_22_which_is_arenas_volume_edge(self):
        # the polygons' own maximum is 3.22 (test above); the 0.2 m lattice of samples reaches 3.05
        self.assertAlmostEqual(float(arena_samples()[0][arena_samples()[1] == 0][:, 2].max()), 3.05, delta=0.1)

    def test_the_surface_decoded_from_level99_is_the_table_row(self):
        import probe_mode_toggler as probe
        surfaces = probe.scene_census(nd.DEFAULT_ARENA_DATA, PRISON.ai_scene_index)["surfaces"]
        self.assertEqual(len(surfaces), 1)
        self.assertEqual(surfaces[0]["layer_mask"], PRISON.layer_mask)
        self.assertEqual(surfaces[0]["layer_mask_bits"], ARENA_LAYERS)
        self.assertEqual(surfaces[0]["navmesh_data"]["path_id"], PRISON.path_id)
        self.assertEqual(surfaces[0]["navmesh_data"]["file_id"], 5)          # externals of level99: file 5 = sharedassets99.assets
        self.assertEqual(surfaces[0]["use_geometry"], "PhysicsColliders")
        self.assertEqual(surfaces[0]["collect_objects"], "Volume")
        np.testing.assert_allclose(surfaces[0]["center"], [-8.32, 2.0, -61.75], atol=1e-4)
        np.testing.assert_allclose(surfaces[0]["size"], [143.96, 121.99, 129.9], atol=1e-2)

    def test_the_ai_points_lie_on_the_main_component(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            points = nd.live_ai_points(nd.DEFAULT_ARENA_DATA, PRISON.ai_scene_index, PRISON.ai_scene_name, PRISON.key)
        kinds = {k: sum(1 for p in points if p["kind"] == k) for k in ("core_point", "patrol_hub", "patrol_point")}
        self.assertEqual(kinds, {"core_point": 10, "patrol_hub": 8, "patrol_point": 82})
        pos = np.array([p["position"] for p in points])
        poly, _surf = self.mesh.locate(pos, max_dy=1.5)
        on_main = (poly >= 0) & (self.mesh.labels[np.maximum(poly, 0)] == 0)
        self.assertEqual(int(on_main.sum()), 98)                             # two patrol points stand off the mesh (the survey's 88 of 90)

    def test_markers_rows_and_exits_stand_on_the_main_component_except_the_five_beyond_the_volume(self):
        names = list(anchors())
        pos = np.array(list(anchors().values()))
        poly, surf = self.mesh.locate(pos, max_dy=1.5)
        off = sorted(n for n, p in zip(names, poly) if p < 0)
        # the capture point (1.84 m from the mesh, inside the prison building), Usec house (12) and (14) (z 3.9 and 5.5, beyond the volume edge z 3.2) and
        # Bear house (10), (11) (2.9 and 2.4 m from the mesh); Usec house (13) is located by the oracle's own snap (0.28 m)
        self.assertEqual(off, ["Bear_house_(10)", "Bear_house_(11)", "Usec_house_(12)", "Usec_house_(13)", "Usec_house_(14)", "capture"])
        self.assertTrue((self.mesh.labels[poly[poly >= 0]] == 0).all())
        self.assertLess(float(np.abs(surf[poly >= 0] - pos[poly >= 0, 1]).max()), 0.3)

    def test_the_nine_border_rows_stand_over_none_of_arenas_walkable_floor(self):
        pts, labels = arena_samples()
        rows = json.loads(BORDERS.read_text(encoding="utf-8"))["rows"]
        self.assertEqual(len(rows), 9)
        for i, row in enumerate(rows):
            qx, qy, qz, qw = row["rotation"]
            rot = np.array([[1 - 2 * qy * qy - 2 * qz * qz, 2 * qx * qy - 2 * qz * qw, 2 * qx * qz + 2 * qy * qw],
                            [2 * qx * qy + 2 * qz * qw, 1 - 2 * qx * qx - 2 * qz * qz, 2 * qy * qz - 2 * qx * qw],
                            [2 * qx * qz - 2 * qy * qw, 2 * qy * qz + 2 * qx * qw, 1 - 2 * qx * qx - 2 * qy * qy]])
            half = np.array(row["size"]) / 2 + 0.2
            hit = np.zeros(len(pts), dtype=bool)
            for h in (0.53, 0.9, 1.3, 1.7):                                  # the port agent's body slab over each sample, row widened by the agent radius
                local = (pts + np.array([0.0, h, 0.0]) - np.array(row["center"])) @ rot
                hit |= (np.abs(local) <= half).all(axis=1)
            self.assertEqual(int(hit.sum()), 0, f"row {i} {row['path']} touches Arena's mesh (any component)")

    def test_the_stair_has_a_floor_on_arenas_mesh(self):
        pts, labels = arena_samples()
        sel = (labels == 0) & (pts[:, 0] >= 25.0) & (pts[:, 0] <= 32.3) & (pts[:, 2] >= -32.3) & (pts[:, 2] <= -27.7) & (pts[:, 1] >= 1.4) & (pts[:, 1] <= 3.6)
        self.assertGreater(float(sel.sum()) * 0.04, 15.0)


# ---------------------------------------------------------------------------------------------------------------------
# 4. the oracle runs (navmesh_diff.analyse with the decided configuration)
# ---------------------------------------------------------------------------------------------------------------------
def oracle_points():
    if "points" not in _CACHE:
        _CACHE["points"] = [{"name": n, "kind": "capture_point" if n == "capture" else "probe", "position": list(p)} for n, p in anchors().items()]
    return _CACHE["points"]


def oracle(variant):
    """One analyse() run, cached. 'decided' (both gates with their rows, layers 9/11/13/18/29/30, kept cubes), 'arena_mask' (the same without layer 29:
    Arena's own mask), 'closed' (no opened barrier, the leaves stay)."""
    if variant not in _CACHE:
        mesh, _meta = arena_mesh()
        layers = {"decided": NAVMESH_BAKE_LAYERS, "arena_mask": ARENA_LAYERS, "closed": NAVMESH_BAKE_LAYERS}[variant]
        barriers = [] if variant == "closed" else OPENED_BARRIERS
        cfg = nd.Config(arena_layer_mask=PRISON.layer_mask)
        rep = nd.analyse(str(PACKAGE), cfg, barriers, oracle_points(), nd.DEFAULT_ARENA_DATA, mesh=mesh, cset=colliders(),
                         port_layer_mask=pc.layers_to_mask(layers), keep_level_borders=variant != "arena_mask",
                         door_rows=None if variant == "closed" else door_rows(), log=lambda *a: None, greedy_steps=4)
        _CACHE[variant] = rep
        pc.mark_barriers(colliders(), [])
    return _CACHE[variant]


def snapped_capture(rep, passable_everywhere):
    """The capture point stands inside a building (1.84 m from Arena's mesh, no sample): the nearest passable sample (xz distance plus a height term)."""
    pts, v = rep["_pts"], rep["_verdicts"]["port"]
    ok = np.ones(len(pts), dtype=bool) if passable_everywhere else ~v.blocked & ~v.unsupported
    cap = np.array(CAPTURE_POINT)
    d = np.hypot(pts[:, 0] - cap[0], pts[:, 2] - cap[2]) + 0.3 * np.abs(pts[:, 1] - cap[1])
    cand = np.nonzero(ok)[0]
    return int(cand[np.argmin(d[cand])])


def route_lengths(rep, pairs, passable_everywhere=False):
    """Dijkstra metres (4-neighbour lattice of 0.2 m: a Manhattan-like length, comparable between runs) on the model's passable samples."""
    graph, v = rep["_graph"], rep["_verdicts"]["port"]
    passable = np.ones(graph.n, dtype=bool) if passable_everywhere else ~v.blocked & ~v.unsupported
    sample = {p["name"]: p["sample"] for p in rep["probes"]}
    sample["capture"] = snapped_capture(rep, passable_everywhere)
    out = {}
    for a, b in pairs:
        dist = np.full(graph.n, np.inf)
        dist[sample[a]] = 0.0
        heap = [(0.0, sample[a])]
        while heap:
            d, i = heapq.heappop(heap)
            if d > dist[i]:
                continue
            for j in graph.neighbors[i]:
                if passable[j] and d + 0.2 < dist[j]:
                    dist[j] = d + 0.2
                    heapq.heappush(heap, (d + 0.2, j))
        out[f"{a}>{b}"] = round(float(dist[sample[b]]), 1) if np.isfinite(dist[sample[b]]) else None
    return out


def corridor(rep, x0, x1, z0, z1, ymax=8.0):
    pts, v = rep["_pts"], rep["_verdicts"]["port"]
    ok = ~v.blocked & ~v.unsupported
    sel = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 2] >= z0) & (pts[:, 2] <= z1) & (pts[:, 1] < ymax)
    return int(sel.sum()), int(ok[sel].sum())


USEC, BEAR = "Usec_house_(8)", "Bear_house_(8)"
ROUTES = [(USEC, "capture"), (BEAR, "capture"), (USEC, BEAR), (EXIT_NORTH, EXIT_SOUTH), (EXIT_SOUTH, "capture"), (EXIT_NORTH, "capture")]
SOUTH_GATE_LANE = (-8.9, -2.8, -95.6, -94.3)               # the footprint of Tower_spawn_gate (x -8.91..-2.81, z -95.53..-94.42) with a margin
NORTH_GATE_LANE = (-1.0, 5.1, -7.1, -6.9)                  # SPAWN_GATE_DEF (x -1.0..5.12, z -7.02..-6.95)


@unittest.skipUnless(HAVE_ARENA and HAVE_PACKAGE, "the installed Arena 0.6.2 or the extracted package is not available")
class OracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")

    def test_the_decided_configuration_joins_both_pockets_to_the_courtyard(self):
        rep = oracle("decided")
        self.assertEqual(rep["port"]["sources"], 3041)
        self.assertEqual(rep["port"]["exclusion_reasons"], {"SPAWN_BOUND*": 2, "Triggers layer 13": 20, "Water layer": 1, "not in navmesh_bake_layers": 3739,
                                                            "opened_barriers": 4, "source": 3041})
        s = rep["samples"]
        self.assertEqual((s["count"], s["passable_port"], s["unsupported"]), (102082, 100842, 397))
        # Arena's agent (0.28 / 1.6) meets 1,057 blocked samples (1,372 without the slack, 881 on Arena's own layers only): the props Arena walks through
        # (OracleTests below) and, with layer 29, the cubes; the port agent 1,240. The main component is 4,022.0 m2 (4,039.4 without the 176 cubes: they
        # cut one 7.2 m2 ledge at x -36.1..-33.0, y 2.9..3.5, z -18.8..-13.8 off), 99 % of Arena's 4,082.8.
        self.assertEqual((s["blocked_arena_agent"], s["blocked_arena_agent_no_slack"], s["blocked_arena_agent_arena_layers"]), (1057, 1372, 881))
        self.assertEqual(s["blocked_port_agent"], 1240)
        self.assertEqual(rep["port_component_count"], 31)
        areas = [c["area_m2"] for c in rep["port_components"]]
        self.assertAlmostEqual(areas[0], 4022.0, delta=0.5)
        self.assertAlmostEqual(areas[1], 7.2, delta=0.3)
        reach = rep["reachability"]
        # 47 probes: 42 are located on Arena's mesh (the capture point, Usec house (12) and (14) and Bear house (10) and (11) are not: see ArenaMeshTests)
        self.assertEqual((reach["probes"], reach["located"], reach["in_anchor_component"]), (47, 42, 42))
        self.assertEqual(reach["outside"], [])
        self.assertEqual(rep["config"]["door_rows"], 2)
        self.assertEqual(rep["greedy"]["steps"], [])

    def test_both_pockets_are_sealed_without_the_gate_rows_and_open_with_them(self):
        closed = oracle("closed")
        self.assertEqual(closed["port"]["sources"], 3043)                  # the two layer-18 gate colliders are bake sources again
        areas = [c["area_m2"] for c in closed["port_components"]]
        self.assertAlmostEqual(areas[0], 3797.7, delta=0.5)
        self.assertAlmostEqual(areas[1], 174.1, delta=0.5)                 # the south pocket: the sealed room behind the portcullis
        self.assertAlmostEqual(areas[2], 45.6, delta=0.5)                  # the north pocket on the pier
        reach = closed["reachability"]
        self.assertEqual(reach["in_anchor_component"], 11)
        self.assertEqual(sorted(reach["per_component"].items()), [("0", 20), ("1", 11), ("2", 11)])
        # the greedy list names exactly the two gate parts
        self.assertEqual(sorted(g["path"] for g in closed["greedy"]["steps"]), ["DOORS/SPAWN_GATE_DEF", "DOORS/Tower_spawn_gate"])
        self.assertEqual(corridor(closed, *SOUTH_GATE_LANE), (158, 86))    # the closed leaf's underside (-0.41) is 0.0 to 0.06 m over the floor: the model
        self.assertEqual(corridor(closed, *NORTH_GATE_LANE), (21, 0))      # leaves part of the lane passable and the components still split
        self.assertIsNone(route_lengths(closed, [(USEC, BEAR)])[f"{USEC}>{BEAR}"])

    def test_the_door_rows_leave_both_gate_lanes_open_and_four_metres_wide(self):
        rep = oracle("decided")
        # every Arena sample of both lanes is passable for the port agent: 158 samples at the south gate (floor -0.45..-0.39), 21 at the north gate
        # (floor 4.19..4.21); the lane is 4.0 m wide on Arena's mesh (x -7.95..-3.95 and -0.35..3.65 at the gate lines, the mesh is eroded by the radius)
        self.assertEqual(corridor(rep, *SOUTH_GATE_LANE), (158, 158))
        self.assertEqual(corridor(rep, *NORTH_GATE_LANE), (21, 21))
        pts, v = rep["_pts"], rep["_verdicts"]["port"]
        ok = ~v.blocked & ~v.unsupported
        for z0, lo, hi in ((-95.0, -12.0, 2.0), (-7.0, -4.0, 8.0)):
            sel = (np.abs(pts[:, 2] - z0) <= 0.15) & (pts[:, 0] >= lo) & (pts[:, 0] <= hi) & (pts[:, 1] < 8.0) & ok
            self.assertAlmostEqual(float(pts[sel][:, 0].max() - pts[sel][:, 0].min()), 4.0, delta=0.05)

    def test_all_probes_are_on_arenas_main_component_and_in_the_ports_main_component(self):
        rep = oracle("decided")
        for probe in rep["probes"]:
            if probe["arena_component"] is not None:
                self.assertEqual(probe["arena_component"], 0, probe["name"])
                self.assertEqual(probe["model_component"], 0, probe["name"])
                self.assertEqual(probe["model_status"], "passable", probe["name"])
        off_mesh = {p["name"] for p in rep["probes"] if p["arena_component"] is None}
        # Usec house (13) is off Arena's polygons too (0.28 m) but gets a lattice sample, so it is passable and in the component as well
        self.assertEqual(off_mesh, {"capture", "Bear_house_(10)", "Bear_house_(11)", "Usec_house_(12)", "Usec_house_(13)", "Usec_house_(14)"})

    def test_the_routes_between_the_pockets_equal_those_on_arenas_own_mesh_within_four_metres(self):
        rep = oracle("decided")
        port = route_lengths(rep, ROUTES)
        arena = route_lengths(rep, ROUTES, passable_everywhere=True)
        self.assertTrue(all(v is not None for v in port.values()), port)
        for key in port:
            self.assertLessEqual(port[key] - arena[key], 4.0, key)
            self.assertGreaterEqual(port[key], arena[key] - 0.01, key)
        # R6: no literal exit coordinate; the bar is 1.5 x the straight line + 10 m for the pocket routes (the capture point is snapped to the nearest
        # sample, 2 m from its centroid inside the building, so its routes are compared with Arena's only)
        points = anchors()
        for key, length in port.items():
            a, b = key.split(">")
            if "capture" in (a, b):
                continue
            self.assertLessEqual(length, 1.5 * math.dist(points[a], points[b]) + 10.0, f"{key}: {length} m")
        self.assertEqual(port[f"{USEC}>{BEAR}"], 145.6)
        self.assertEqual(arena[f"{USEC}>{BEAR}"], 142.8)
        self.assertEqual(port[f"{EXIT_NORTH}>{EXIT_SOUTH}"], 147.0)
        self.assertEqual(port[f"{USEC}>capture"], 101.6)
        self.assertEqual(port[f"{BEAR}>capture"], 101.6)

    def test_the_east_balcony_stair_has_no_port_floor_and_the_balcony_is_reached_the_long_way(self):
        # Fort_Wall_Balcony/Fort_Balcony_Stair (a layer-18 collider with two ramps of 26 and 33 degrees, x 27..35, y 1.1..6.0, z -34.3..-25.4): the walk
        # model finds NO floor for 15.7 m2 of Arena's mesh at x 25.1..32.2, y 1.5..3.5, z -32.2..-27.8 (the only unsupported cluster larger than 0.2 m2;
        # 397 samples in all). The east terrace (born rows 19, 20, 21) stays connected through the south ramp at z -51: 112.6 m from born 21 to the north
        # gate against 71.4 m on Arena's mesh. UNRESOLVED, not an accepted model limit: a ray test (review, 2026-11-28) puts the port's stair collider about 0.84 m ABOVE Arena's mesh at the same x/z (median), so the collider and the surface Arena baked differ; read the built mesh at x 25..35, z -34..-25, y 1..6 and walk it on the host.
        rep = oracle("decided")
        pts, v = rep["_pts"], rep["_verdicts"]["port"]
        stair = v.unsupported & (pts[:, 0] >= 25.0) & (pts[:, 0] <= 32.3) & (pts[:, 2] >= -32.3) & (pts[:, 2] <= -27.7)
        self.assertAlmostEqual(float(stair.sum()) * 0.04, 15.7, delta=0.1)
        self.assertEqual(int(v.unsupported.sum()) - int(stair.sum()), 4)
        pair = [("arena_prison-bot-born-21", EXIT_NORTH)]
        port = route_lengths(rep, pair)
        arena = route_lengths(rep, pair, passable_everywhere=True)
        key = f"arena_prison-bot-born-21>{EXIT_NORTH}"
        self.assertEqual((port[key], arena[key]), (112.6, 71.4))
        self.assertGreater(port[key] - arena[key], 30.0)

    def test_the_greedy_list_is_empty_and_no_bake_exclusion_is_needed(self):
        # every located probe is in the main component, so the greedy search has nothing to join and proposes no exclusion
        self.assertEqual(oracle("decided")["greedy"]["steps"], [])
        self.assertEqual(oracle("arena_mask")["greedy"]["steps"], [])

    def test_arena_walks_through_three_big_hulls_and_none_is_a_route(self):
        rep = oracle("arena_mask")
        s = rep["samples"]
        self.assertEqual((s["passable_port"], s["blocked_arena_agent_arena_layers"], s["blocked_port_agent"]), (101069, 881, 1013))
        clusters = rep["clusters_arena_agent"]
        top = [(c["path"].rsplit("/", 1)[-1], c["sample_count"]) for c in clusters[:3]]
        # Arena's agent (0.28 / 1.6) is blocked by the hull of the balcony wall group (which contains the stair collider itself), the yard terrain hull and
        # the castle porch: 14.9, 10.4 and 6.0 m2; every probe is in the main component with all three solid, so none is a route
        self.assertEqual(top, [("Fort_Wall_Balcony", 372), ("Terrain_yard", 259), ("Castle_Porch", 150)])
        self.assertEqual(len(clusters), 22)                                  # 22 prop instances, 38.2 m2 together
        self.assertAlmostEqual(sum(c["area_m2"] for c in clusters), 38.2, delta=0.2)
        self.assertEqual(len(oracle("decided")["clusters_arena_agent"]), 42)  # with the cubes: 20 more, 46.4 m2
        self.assertAlmostEqual(rep["port_components"][0]["area_m2"], 4039.4, delta=0.5)
        self.assertEqual(rep["reachability"]["in_anchor_component"], 42)

    def test_the_176_cubes_cost_227_samples_and_cut_one_ledge_off(self):
        kept, mask_only = oracle("decided"), oracle("arena_mask")
        self.assertEqual(kept["port"]["sources"] - mask_only["port"]["sources"], 176)
        self.assertEqual(mask_only["samples"]["passable_port"] - kept["samples"]["passable_port"], 227)       # 9.1 m2
        self.assertAlmostEqual(mask_only["port_components"][0]["area_m2"] - kept["port_components"][0]["area_m2"], 17.4, delta=0.5)
        self.assertEqual(mask_only["reachability"]["in_anchor_component"], kept["reachability"]["in_anchor_component"])
        self.assertAlmostEqual(kept["port_components"][1]["area_m2"], 7.2, delta=0.3)

    def test_the_door_rows_make_the_legacy_drop_all_rule_agree_here(self):
        # both gates are barrier ROOTS that move (part ""), so the rows and the legacy rule drop the same four colliders: no static gate part stays a source
        self.assertEqual(oracle("decided")["port"]["exclusion_reasons"]["opened_barriers"], 4)
        self.assertEqual(oracle("closed")["port"]["exclusion_reasons"].get("opened_barriers", 0), 0)


# ---------------------------------------------------------------------------------------------------------------------
# 5. the region model: the port bake over the whole box, the 176 cubes and Arena's nine Scripts-scene cubes
# ---------------------------------------------------------------------------------------------------------------------
# What the box and border questions need is not "is Arena's footprint passable" (OracleTests) but "where could the port's agent stand in the whole bake
# box, which of it is connected, and what do the cubes take away": a standing point is the top of every upward floor run of walk_model's column grid
# (cell 0.1 m, y step 0.1 m, triangles bisected to 1 m), blocked when its body (r 0.2 after the 0.1 m slack, from +0.53 to +1.7) meets a solid, connected to
# a 4-neighbour at |dy| <= 0.45. It is an approximation of Recast (no region merging, no simplification) and the cubes enter as solids only; the
# component labelling runs to convergence (the Yard copy stopped after 300 passes, which splits a map this convoluted along a diagonal of flat floor).
AGENT_RADIUS, AGENT_SLACK, AGENT_HEIGHT, FLOOR_MARGIN, SPLIT = 0.30, 0.10, 1.70, 0.15, 1.0


def _components(n, u, v):
    """Union-find by min-label propagation with pointer jumping (no scipy): the component index of every node, run until nothing changes."""
    label = np.arange(n, dtype=np.int64)
    for _ in range(20000):
        m = np.minimum(label[u], label[v])
        new = label.copy()
        np.minimum.at(new, u, m)
        np.minimum.at(new, v, m)
        for _j in range(6):
            new = new[new]
        if np.array_equal(new, label):
            break
        label = new
    return np.unique(label, return_inverse=True)[1]


def _box_triangles(center, size, rot):
    qx, qy, qz, qw = rot
    u = np.array([qx, qy, qz])
    corners = []
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                c = np.array([x, y, z], dtype=float) * 0.5 * np.array(size)
                t = 2 * np.cross(u, c)
                corners.append(np.array(center) + c + qw * t + np.cross(u, t))
    idx = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return np.array([[corners[a], corners[b], corners[c]] for a, b, c in idx])


class RegionModel:
    """The port bake's walkable standing points over an xz box between `ymin` and `ytop`, with the decided bake sources (door rows, layers)."""

    def __init__(self, box, ytop, kept_cubes=True, ymin=-3.0):
        import walk_model as wm
        self.wm = wm
        self.agent = wm.AgentParams(AGENT_RADIUS, AGENT_HEIGHT, 0.38, 48.0)
        cset = colliders()
        # kept_cubes False: the decided bake without layer 29: Arena's own surface with none of the cubes (what the cubes take, and what lies beyond them)
        mask = decided_marks(cset, layers=NAVMESH_BAKE_LAYERS if kept_cubes else [lay for lay in NAVMESH_BAKE_LAYERS if lay != 29], keep=kept_cubes)
        pc.mark_barriers(cset, [])
        x0, x1, z0, z1 = box
        self.box, self.ytop = box, ytop
        self.grid = g = wm.make_grid(x0 - 1.5, x1 + 1.5, z0 - 1.5, z1 + 1.5, ymin, ytop + AGENT_HEIGHT, 0.1, 0.1)
        tris, owner = nd._sources(cset, mask, nd.Config(cell=0.1, split_edge=SPLIT), g)
        keep = (tris[:, :, 1].max(axis=1) >= ymin - 0.4) & (tris[:, :, 1].min(axis=1) <= ytop + AGENT_HEIGHT + 0.1)
        self.solid, self.floor, _n = wm.build_occupancy(tris[keep], owner[keep], g, self.agent)
        self.dil = wm.dilate_disc(self.solid, g, AGENT_RADIUS - AGENT_SLACK)
        nxt = self.floor >> np.uint64(1)
        nxt[:, :-1] |= (self.floor[:, 1:] & np.uint64(1)) << np.uint64(63)
        tops = self.floor & ~nxt
        cells, ys = [], []
        for w in range(g.words):
            idx = np.nonzero(tops[:, w])[0]
            if not len(idx):
                continue
            bits = np.unpackbits(tops[idx, w].view(np.uint8).reshape(-1, 8), axis=1, bitorder="little")
            r, b = np.nonzero(bits)
            cells.append(idx[r])
            ys.append(g.y0 + (64 * w + b) * g.dy + 0.5 * g.dy)
        cell, y = np.concatenate(cells), np.concatenate(ys)
        order = np.argsort(cell, kind="stable")
        self.cell, self.y = cell[order], y[order]
        self.ix, self.iz = self.cell % g.nx, self.cell // g.nx
        self.x = g.x0 + (self.ix + 0.5) * g.cs
        self.z = g.z0 + (self.iz + 0.5) * g.cs
        self.inbox = (self.x >= x0) & (self.x <= x1) & (self.z >= z0) & (self.z <= z1) & (self.y <= ytop)
        count = np.bincount(self.cell, minlength=g.cells)
        self.start, self.count = np.concatenate([[0], np.cumsum(count)[:-1]]), count
        body = wm.column_masks(self.y, g, self.agent, FLOOR_MARGIN)
        self.blocked = ((self.dil[self.cell] & body) != 0).any(axis=1)
        self.ok = self.inbox & ~self.blocked
        self.edges = self._edges(self.ok)

    def _edges(self, ok):
        g = self.grid
        us, vs = [], []
        for dcell, valid in ((1, self.ix + 1 < g.nx), (g.nx, self.iz + 1 < g.nz)):
            nb = np.where(valid, self.cell + dcell, 0)
            for t in range(int(self.count.max())):
                has = valid & (self.count[nb] > t)
                j = np.where(has, self.start[nb] + t, 0)
                good = has & ok & ok[j] & (np.abs(self.y - self.y[j]) <= 0.45)
                us.append(np.nonzero(good)[0])
                vs.append(j[good])
        return np.concatenate(us), np.concatenate(vs)

    def components(self, ok):
        u, v = self.edges
        keep = ok[u] & ok[v]
        lab = _components(len(self.y), u[keep], v[keep])
        comp = np.full(len(self.y), -1, dtype=np.int64)
        idx = np.nonzero(ok)[0]
        uniq, inv, counts = np.unique(lab[idx], return_inverse=True, return_counts=True)
        order = np.argsort(-counts, kind="stable")
        rank = np.empty(len(uniq), dtype=np.int64)
        rank[order] = np.arange(len(uniq))
        comp[idx] = rank[inv]
        return comp, counts[order]

    def node_near(self, x, y, z, rad=1.5, dy=2.0):
        sel = np.nonzero(self.inbox & (np.abs(self.x - x) <= rad) & (np.abs(self.z - z) <= rad) & (np.abs(self.y - y) <= dy))[0]
        d = np.hypot(self.x[sel] - x, self.z[sel] - z) + 0.2 * np.abs(self.y[sel] - y)
        return int(sel[np.argmin(d)])

    def blocked_by(self, triangles):
        """Indices of the in-box standing points whose body meets a solid made of `triangles` (rasterised in a window around them)."""
        wm, g = self.wm, self.grid
        triangles = nd.split_long_triangles(triangles, np.zeros(len(triangles), dtype=np.int32), SPLIT)[0]
        lo, hi = triangles.reshape(-1, 3).min(axis=0), triangles.reshape(-1, 3).max(axis=0)
        ix0 = max(0, int(np.floor((lo[0] - 1.0 - g.x0) / g.cs)))
        ix1 = min(g.nx, int(np.ceil((hi[0] + 1.0 - g.x0) / g.cs)))
        iz0 = max(0, int(np.floor((lo[2] - 1.0 - g.z0) / g.cs)))
        iz1 = min(g.nz, int(np.ceil((hi[2] + 1.0 - g.z0) / g.cs)))
        if ix1 <= ix0 or iz1 <= iz0:
            return np.zeros(0, dtype=np.int64)
        wg = wm.Grid(g.x0 + ix0 * g.cs, g.z0 + iz0 * g.cs, g.cs, ix1 - ix0, iz1 - iz0, g.y0, g.dy, g.nbits)
        solid, _f, _n = wm.build_occupancy(triangles, np.zeros(len(triangles), dtype=np.int32), wg, self.agent, None, np.zeros(len(triangles), dtype=bool))
        dil = wm.dilate_disc(solid, wg, AGENT_RADIUS - AGENT_SLACK)
        sel = np.nonzero(self.inbox & (self.ix >= ix0) & (self.ix < ix1) & (self.iz >= iz0) & (self.iz < iz1))[0]
        cell = (self.iz[sel] - iz0) * wg.nx + (self.ix[sel] - ix0)
        body = wm.column_masks(self.y[sel], wg, self.agent, FLOOR_MARGIN)
        return sel[((dil[cell] & body) != 0).any(axis=1)]


def region_model(ytop=None, kept_cubes=True, ymin=None):
    ytop = BAKE_BOUNDS[3] if ytop is None else ytop
    ymin = BAKE_BOUNDS[2] if ymin is None else ymin
    key = ("region", ytop, kept_cubes, ymin)
    if key not in _CACHE:
        _CACHE[key] = RegionModel((BAKE_BOUNDS[0], BAKE_BOUNDS[1], BAKE_BOUNDS[4], BAKE_BOUNDS[5]), ytop, kept_cubes, ymin)
    return _CACHE[key]


def border_rows():
    return json.loads(BORDERS.read_text(encoding="utf-8"))["rows"]


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/prison-native-v2 is not available")
class BorderSidecarTests(unittest.TestCase):
    """tools/maps/prison.borders.json (written by extract_level_borders.py): the nine cubes of Arena's Scripts scene, tracked data only. The nine rows
    themselves are pinned by test_prison_borders.py; these tests pin what the bake audit says about them."""

    def test_nine_rows_all_live_solid_boxes_on_layer_29(self):
        data = json.loads(BORDERS.read_text(encoding="utf-8"))
        self.assertEqual((data["key"], data["root"], data["count"], len(data["rows"])), ("arena_prison", "Arena_Prison_LevelBorders", 9, 9))
        for r in data["rows"]:
            self.assertEqual((r["layer"], r["active"], r["enabled"], r["is_trigger"]), (29, True, True, False), r["path"])

    def test_they_do_not_duplicate_a_package_cube_and_row_0_is_the_slab_east_of_the_island(self):
        cset = colliders()
        boxes = [owner_box(cset, o) for o in cset.owners if o.layer == 29]
        for r in border_rows():
            lo, hi = np.array(r["aabb"][0]), np.array(r["aabb"][1])
            for blo, bhi in boxes:
                self.assertFalse(np.allclose(lo, blo, atol=0.05) and np.allclose(hi, bhi, atol=0.05), r["path"])
        slab = border_rows()[0]
        # a 147.9 x 1.0 x 130.2 m box, top at y -3.73: 0.23 m below the sea plane (y -3.5), x 57..205 (beyond the bake box and the 176 cubes: x max 44.2,
        # the coast colliders end at x 65.9), z -59.4..70.8. What it is for is NOT stated by Arena's data; measured: it lies over the huge sea-bed terrain
        # collider (Prison_terrain_coast_03, y -20.5..-0.2) and collides with the player layer only (layer 29: matrix row [3, 6, 7, 8]), so it is a floor
        # for a player who wades or falls into the east sea at a depth of 0.23 m (inferred), not a wall.
        self.assertEqual(slab["path"], "Arena_Prison_LevelBorders/Cube")
        np.testing.assert_allclose(slab["aabb"], [[57.0, -4.7, -59.4], [204.9, -3.7, 70.8]], atol=0.1)
        self.assertAlmostEqual(slab["aabb"][1][1], -3.73, delta=0.02)
        self.assertGreater(slab["aabb"][0][0], BAKE_BOUNDS[1])
        sea = next(o for o in cset.owners if o.layer == 4)
        self.assertAlmostEqual(float(owner_box(cset, sea)[0][1]) - slab["aabb"][1][1], 0.23, delta=0.03)

    def test_eight_rows_stand_over_the_island_at_head_height_or_above(self):
        rows = border_rows()
        for i in range(1, 9):
            self.assertGreaterEqual(rows[i]["aabb"][0][0], -66.3)
            self.assertLessEqual(rows[i]["aabb"][1][0], 11.0)
        self.assertEqual(sorted(i for i, r in enumerate(rows) if r["aabb"][0][1] >= 7.5), [1, 2, 6, 7, 8])       # roof-edge and ledge wall pieces (y 7.8 to 11.3)
        self.assertEqual([i for i, r in enumerate(rows) if r["aabb"][1][1] <= 5.4 and i], [3, 4, 5])             # terrace-edge fences (y 1.5 to 5.3)


@unittest.skipUnless(HAVE_PACKAGE and HAVE_ARENA, "the installed Arena 0.6.2 or the extracted package is not available")
class RegionModelTests(unittest.TestCase):
    """The port bake over the whole decided box (about 25 s per model and a few seconds per component pass, cached for the tests of this class)."""

    def test_the_main_component_is_4686_m2_and_every_anchor_but_the_capture_point_is_in_it(self):
        rm = region_model()
        comp, counts = rm.components(rm.ok)
        self.assertAlmostEqual(counts[0] * 0.01, 4685.6, delta=1.0)
        main = comp == 0
        self.assertAlmostEqual(float(rm.y[main].min()), -1.85, delta=0.06)
        self.assertAlmostEqual(float(rm.y[main].max()), 8.45, delta=0.06)              # the catwalk; nothing walkable above, up to the box top
        self.assertAlmostEqual(float(rm.z[main].min()), -112.95, delta=0.1)           # the sealed room's south end reaches the box edge
        outside = []
        for name, (x, y, z) in anchors().items():
            near = np.nonzero(rm.inbox & (np.abs(rm.x - x) <= 1.5) & (np.abs(rm.z - z) <= 1.5) & (np.abs(rm.y - y) <= 2.0))[0]
            k = rm.node_near(x, y, z)
            if comp[k] != 0:
                outside.append(name)
            if name != "capture":
                self.assertLess(math.hypot(rm.x[k] - x, rm.z[k] - z), 0.1, name)
            del near
        # the capture point: inside the prison building, no ok standing point within 1.5 m (the nearest one is blocked by the building's colliders)
        self.assertEqual(outside, ["capture"])

    def test_the_box_top_and_bottom_do_not_matter_for_the_main_component(self):
        # 11 m and 36 m, -3 m and -4 m: the same main component and the same anchors; the survey's start box (-4..16) only adds a 962 m2 roof island
        # (y 9.95..14.15, x -60..-2.5, z -69.6..-37.3) and sea-bed slopes that nobody can reach
        base = region_model()
        _c, n_base = base.components(base.ok)
        for ytop, ymin in ((11.0, -3.0), (16.0, -4.0)):
            other = region_model(ytop, ymin=ymin)
            comp, counts = other.components(other.ok)
            self.assertAlmostEqual(counts[0] * 0.01, n_base[0] * 0.01, delta=0.5, msg=(ytop, ymin))
            self.assertLess(float(other.y[comp == 0].max()), 8.5)
        high = region_model(16.0, ymin=-4.0)
        _c, n_high = high.components(high.ok)
        self.assertAlmostEqual(n_high[1] * 0.01, 961.9, delta=1.5)                  # the roof island at y 9.95..14.15
        self.assertLess(n_base[1] * 0.01, 700.0)

    def test_the_north_pocket_beyond_arenas_volume_edge_is_floor_and_connected(self):
        rm = region_model()
        comp, _counts = rm.components(rm.ok)
        north = (comp == 0) & (rm.z > 3.2)
        # Arena's mesh stops at z 3.22 (the volume edge); the pier carries floor to z 7.45 (the cap wall stands at z 8.2): 24 m2 beyond the edge
        self.assertAlmostEqual(float(north.sum()) * 0.01, 24.0, delta=1.5)
        self.assertAlmostEqual(float(rm.z[north].max()), 7.45, delta=0.1)
        for name in ("Usec_house_(12)", "Usec_house_(13)", "Usec_house_(14)"):
            x, y, z = anchors()[name]
            k = rm.node_near(x, y, z)
            self.assertEqual(comp[k], 0, name)
        # the north exit box (4 x 4 m at z 1.15, rows 0.5 m apart incl. the corners): every lattice point has a standing point of the main component
        for name in (EXIT_NORTH, EXIT_SOUTH):
            cx, cy, cz = anchors()[name]
            for dx in np.arange(-2, 2.01, 0.5):
                for dz in np.arange(-2, 2.01, 0.5):
                    sel = (comp == 0) & (np.abs(rm.x - (cx + dx)) <= 0.3) & (np.abs(rm.z - (cz + dz)) <= 0.3) & (np.abs(rm.y - cy) <= 0.6)
                    self.assertTrue(sel.any(), (name, dx, dz))

    def test_the_nine_scripts_scene_rows_take_a_third_of_a_square_metre_and_cut_nothing_off(self):
        rm = region_model()
        comp0, _counts0 = rm.components(rm.ok)
        main0 = comp0 == 0
        ref = rm.node_near(*anchors()[USEC])
        self.assertEqual(comp0[ref], 0)
        n_block = np.zeros(len(rm.y), dtype=np.int16)
        per_row = []
        for r in border_rows():
            idx = rm.blocked_by(_box_triangles(r["center"], r["size"], r["rotation"]))
            n_block[idx] += 1
            per_row.append(idx)
        comp, _counts = rm.components(rm.ok & (n_block == 0))
        kept = comp == comp[ref]
        blocked = float((main0 & (n_block > 0)).sum()) * 0.01
        cut_off = float((main0 & ~kept & (n_block == 0)).sum()) * 0.01
        # (a) all nine as solids: 0.27 m2 of standing room go (rows 3 and 4, the terrace-edge fences: 0.19 and 0.08 m2), nothing is cut off,
        # so no bot can path to a place behind a wall the player cannot pass and no carving obstacle is needed
        self.assertAlmostEqual(blocked, 0.27, delta=0.05)
        self.assertEqual(cut_off, 0.0)
        areas = [float(main0[idx].sum()) * 0.01 for idx in per_row]
        self.assertEqual([i for i, a in enumerate(areas) if a > 0], [3, 4])
        self.assertAlmostEqual(areas[3], 0.19, delta=0.03)
        self.assertAlmostEqual(areas[4], 0.08, delta=0.03)
        # (b) per row cut-off: none (each row alone)
        for i, idx in enumerate(per_row):
            if not len(idx):
                continue
            n = np.zeros(len(rm.y), dtype=np.int16)
            n[idx] = 1
            c, _ = rm.components(rm.ok & (n == 0))
            self.assertEqual(float((main0 & (c != c[ref]) & (n == 0)).sum()) * 0.01, 0.0, i)

    def test_row_eight_floats_over_six_square_metres_of_walkable_floor_at_head_height_or_more(self):
        # plan-view overlap of the nine rows with the main component at ANY height: row 8 (the 21.5 x 3.4 x 0.6 m piece at x -27.8..-8.3, y 7.8..11.3,
        # z -33.8..-23.9) is modelled at 2.4 m or more above a floor 6.3 m2 of which lie under it; rows 1, 2, 6, 7 at 2.5 to 3.9 m over 0.6 to 0.9 m2 each (region-model figures; a later ray check found up-facing source surfaces inside those boxes' vertical range, so read them as modelled, not re-derived; on Arena's own mesh all nine rows have 0 walkable samples).
        # They bound what a player can climb or vault on to the roof edges; the ground under them is open.
        rm = region_model()
        comp, _c = rm.components(rm.ok)
        main = comp == 0
        pos = np.c_[rm.x, rm.y, rm.z]
        res = {}
        for i, r in enumerate(border_rows()):
            qx, qy, qz, qw = r["rotation"]
            rot = np.array([[1 - 2 * qy * qy - 2 * qz * qz, 2 * qx * qy - 2 * qz * qw, 2 * qx * qz + 2 * qy * qw],
                            [2 * qx * qy + 2 * qz * qw, 1 - 2 * qx * qx - 2 * qz * qz, 2 * qy * qz - 2 * qx * qw],
                            [2 * qx * qz - 2 * qy * qw, 2 * qy * qz + 2 * qx * qw, 1 - 2 * qx * qx - 2 * qy * qy]])
            loc = (pos - np.array(r["center"])) @ rot
            half = np.array(r["size"]) / 2
            plan = (np.abs(loc[:, 0]) <= half[0] + 0.2) & (np.abs(loc[:, 2]) <= half[2] + 0.2) & main
            gap = np.where(plan, np.minimum(np.abs(loc[:, 1] - half[1]), np.abs(loc[:, 1] + half[1])), 9.0)
            res[i] = (float(plan.sum()) * 0.01, float(gap[plan].min()) if plan.any() else None)
        self.assertAlmostEqual(res[8][0], 6.31, delta=0.3)
        self.assertGreaterEqual(res[8][1], 2.3)
        self.assertEqual(res[0], (0.0, None))                                            # the slab lies outside the bake box
        for i in (1, 2, 6, 7):
            self.assertGreaterEqual(res[i][1], 2.4)
            self.assertLess(res[i][0], 1.0)

    def test_the_176_cubes_bound_the_play_area_and_take_77_square_metres_of_standing_room(self):
        # the no-cube baseline (the decided bake without layer 29): 5,089 m2 of main component; the 176 cubes as solids take 77.2 m2 of it and cut 326.8 m2
        # off (the shore, the beach and the wall tops beyond the cube line that the main component would reach without them): 98 of the 176 cubes
        # touch standing room, the largest (62) 6.2 m2. This is why keep_level_borders is required: without the cubes the map is open to the sea side.
        rm = region_model(kept_cubes=False)
        comp0, counts0 = rm.components(rm.ok)
        main0 = comp0 == 0
        self.assertAlmostEqual(counts0[0] * 0.01, 5089.3, delta=1.5)
        ref = rm.node_near(*anchors()[USEC])
        cset = colliders()
        n = np.zeros(len(rm.y), dtype=np.int16)
        touching = 0
        for o in cset.owners:
            if o.layer == 29:
                idx = rm.blocked_by(cset.tris[o.tri_start:o.tri_start + o.tri_count])
                n[idx] += 1
                touching += int(main0[idx].sum() > 0)
        comp, _counts = rm.components(rm.ok & (n == 0))
        kept = comp == comp[ref]
        self.assertAlmostEqual(float((main0 & (n > 0)).sum()) * 0.01, 77.24, delta=1.0)
        self.assertAlmostEqual(float((main0 & ~kept & (n == 0)).sum()) * 0.01, 326.76, delta=2.0)
        self.assertEqual(touching, 98)
        with_cubes = region_model()
        self.assertAlmostEqual(with_cubes.components(with_cubes.ok)[1][0] * 0.01, counts0[0] * 0.01 - 77.24 - 326.76, delta=3.0)


if __name__ == "__main__":
    unittest.main()
