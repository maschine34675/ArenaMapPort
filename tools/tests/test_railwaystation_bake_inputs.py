"""Railway Station NavMesh oracle row, bake inputs and bake-input audit (docs/PLAN-RAILWAYSTATION.md item 9, the sidecar half): opened_barriers,
start_gates, held_gates, navmesh_bake_layers, keep_level_borders, bake_bounds, navmesh_bake_exclusions, uses_server_time, the puddle material, the
shader and distant-shadow rows, and what the oracle says about the pockets, the four sliding gates, the layer-0 and out-of-mask solids, the
140 border cubes, the roof and platform bake sources beyond Arena's footprint and the y band.

Why: the Unity bake is a 15-minute batch run (PLAN-RAILWAYSTATION item 22), so everything checkable offline is pinned here, as
test_yard_bake_inputs.py did for Yard. The DECIDED_* constants are the values tools/maps/railwaystation.json carries since item 9; the Railway
Station descriptor row of ArenaMapPort.Shared/ArenaMapDescriptor.cs must mirror them number for number (the integrate step of part 2, which also
adds the C# mirror tests; until then validate_map_descriptors.py and the still-stub descriptor DISAGREE on purpose). The map was Catalog-only until
the lock-step promotion of Prison and Railway Station (release 1.0.0, umbrella S3, 2026-11-28), so the pins now describe a released map. Groups, each skipped when its input is absent:

  * constants and code pins (repository only): the validators accept the decided values, ARENA_SOURCES["railwaystation"] is the measured row;
  * the sidecar: tools/maps/railwaystation.json carries every decided key, equal to the constants, and none of the omitted ones;
  * the extracted package work/extract/railwaystation-native-v2 (override the work directory with ARENAMAPPORT_WORK_DIR when the tests run from a
    git worktree without work/): the border cubes, the gates and the 24 against 32 collider question, the layer census, the layer-0 audit, the
    modifiers, the anchors against the bounds, the puddle materials;
  * the installed Arena (0.6.2.0.48473, read-only, UnityPy): Arena's NavMeshData (identity placement, 950 polygons, 2 components), the anchors on
    it, and the oracle runs themselves (navmesh_diff.analyse with the decided configuration, about 30 s each) with Dijkstra routes on the modelled
    mesh and the lane through each gate;
  * the region model (RegionModel, about 55 s and 2 GB per model): the port bake over the whole decided box, which is where a bake source outside
    Arena's footprint (OO/Platform, BUILDING_Platform, OO/BACKGROUND, INDOOR_TRAINS_NEW, OUTDOOR_BACKGROUND) could connect to the play space past
    the cubes, and what the y ceiling does.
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
from unittest import mock

import numpy as np

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "tests"))
import extract_door_poses as door_poses  # noqa: E402
import navmesh_diff as nd  # noqa: E402
import port_colliders as pc  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

_CACHE: dict = {}
PACKAGE = WORK / "extract" / "railwaystation-native-v2"
MAIN_SCENE = "Arena_Train"
TEAMFIGHT = "Arena_Train_TeamFight"
TEAMFIGHT_DS = "Arena_Train_TeamFight_DesignStuff"                  # DOORS, SPAWNS, CAPTURE_POINT and the 140 border cubes
HAVE_PACKAGE = (PACKAGE / "scenes" / f"{TEAMFIGHT_DS}.json").is_file()
ARENA_DATA = Path(nd.DEFAULT_ARENA_DATA)
# The Arena-dependent pins were measured on 0.6.2.0.48473 (2026-11-28). A newer build may legitimately differ, so those tests skip with their
# reason instead of turning red until its build is checked and added here.
PINNED_ARENA_BUILD = ("0.6.2.",)
HAVE_ARENA = (ARENA_DATA / "sharedassets154.assets").is_file() and (ARENA_DATA / "level154").is_file() \
    and door_poses.arena_version(ARENA_DATA).startswith(PINNED_ARENA_BUILD)
RAILWAY = nd.ARENA_SOURCES["railwaystation"]
MAPS = REPO / "tools" / "maps"

# ---------------------------------------------------------------------------------------------------------------------
# The decided values (2026-11-28), sidecar spelling. The C# descriptor names are in the comments.
# ---------------------------------------------------------------------------------------------------------------------
# The four barriers of the TeamFight DesignStuff scene's DOORS, as unit paths: the strings the rows of railwaystation.doors.json carry (a row
# matches its barrier by the EXACT string, BakeNavMesh.ResolveOpenedBarriers), never the group `DOORS`. Descriptor: OpenedBarriers, StartGates.
# Arena baked its mesh with all four open (one component spans both pockets); nothing is held (HeldGates): Arena authors no gate that stays shut
# after the release, and a plain raid parks the posed parts open, so nobody is walled in.
OPENED_BARRIERS = [f"DOORS/Sliding_Doors ({n})" for n in (1, 2, 3, 4)]
START_GATES = list(OPENED_BARRIERS)
HELD_GATES: list = []
# Arena's NavMeshSurface mask 0x40042A00 (layers 9/11/13/18/30) plus 29: the 140 cubes under Arena_RailwayStation_TF_LEVELBORDERS stay active scene
# objects (KeepLevelBorders; they are named Cube, which MapBorderRepairs' LevelBorder* prefix never matches, and layer 29 is kept by the flag), so
# they are bake sources, exactly Bowl's, Iceberg's, Autoservice's and Yard's policy. NO layer 0 (unlike Yard): the package's only two layer-0
# colliders are the SPAWN_BOUND boxes, which the bake drops by name (OracleTests: adding layer 0 changes not one number).
ARENA_LAYERS = [9, 11, 13, 18, 30]
NAVMESH_BAKE_LAYERS = [9, 11, 13, 18, 29, 30]               # NavMeshBakeLayers
KEEP_LEVEL_BORDERS = True                                   # KeepLevelBorders
# x -70..86, z -38..38: the start values of decisions.md item 11 (Arena's own NavMeshSurface volume is x -84.95..88.55, z -60.6..65.2: rounding
# that out would let the bake collect the background and the track bed). x covers the west wall at -67.7 and the cubes to 82.8, z the cubes
# -34.1..35.3. y -3..9: the floor is -0.65 (pockets 0.55 / -0.53, ground 1.43, upper 6.0, the tallest standing point of the port model 7.15); 9
# leaves 1.85 m over that 7.15 (the agent is 1.7 m). The region model decides the y band: the main component is the same 4,669 m2 at a ceiling of
# 8, 9, 10 and 14 (RegionModelTests), so 9 changes nothing for the walkable surface and is the smallest ceiling that never hides a low roof over a
# standing point (at 8 a ceiling at 8.5 over the 7.15 floor would be missed).
BAKE_BOUNDS = [-70, 86, -3, 9, -38, 38]                     # BakeBounds
NAVMESH_BAKE_EXCLUSIONS: list = []                          # NavMeshBakeExclusions: none (the bounds keep the background, the roofs and the track bed out)
USES_SERVER_TIME = True                                     # UsesServerTime (decisions.md: server time)
LOCALE_NAME = "Arena: Skybridge"                            # LocaleName (the lead's default, Arena's own name for the map; not the user's word)
# The indoor puddle: 8 active `puddle2_indoornoripple` quads (material 'puddle indoor static', shader Decal/Water Deferred Decal, no USERAIN). The
# second water-shader material of the package ('City_puddle_atlas_OUTDOOR', USERAIN, one inactive airport-runway decal far off the map) is left
# out, as test_puddle_water_census.py's AirPit row does for the same material.
PUDDLE_WATER_MATERIAL_NAMES = ["70f045bb011600e7"]          # PuddleWaterMaterialNames
OFF_MAP_WATER_MATERIAL = "823c859e2c5d11bc"
SHADER_FALLBACK_NAMES = ["Cloth/ClothShader", "Cloth/ClothShader_backface", "p0/Reflective/Bumped Specular SMap Baked"]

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
    "shader_fallback_names": SHADER_FALLBACK_NAMES,
    "has_native_grass": True,        # the promotion row (1.0.0, umbrella S3): validate_map_descriptors ties the flag to NATIVE_GRASS_MAP_KEYS
}
# Keys the sidecar must NOT carry, and why: no extra puddle surface, no authored_borders (the cubes are package objects), no emission cap (decided by
# the lighting writer, pinned in test_railwaystation_shaders_lighting.py), no native water (no WaterContainer, no Terrain; the sea of Prison is not
# this map's). has_native_grass is a decided key since the 1.0.0 promotion added Railway Station to NATIVE_GRASS_MAP_KEYS.
OMITTED_SIDECAR_KEYS = ("puddle_extra_surfaces", "authored_borders", "emission_cap", "emission_floor", "has_native_water")

MODES = json.loads((MAPS / "railwaystation.modes.json").read_text(encoding="utf-8"))
BOTS = json.loads((MAPS / "railwaystation.bots.json").read_text(encoding="utf-8"))
EXITS = json.loads((MAPS / "railwaystation.exits.json").read_text(encoding="utf-8"))["exits"]
AI = json.loads((MAPS / "railwaystation.ai.json").read_text(encoding="utf-8"))
CAPTURE_POINT = tuple(MODES["capture_point"]["position"])


def sidecar(name="railwaystation.json"):
    return json.loads((MAPS / name).read_text(encoding="utf-8"))


def door_rows():
    """The rows the bake reads (ArenaPaths.DoorRows) from tools/maps/railwaystation.doors.json: the sidecar next to the descriptor."""
    if "rows" not in _CACHE:
        _CACHE["rows"] = pc.load_door_rows(MAPS / "railwaystation.doors.json", "arena_railwaystation")
    return _CACHE["rows"]


def anchors():
    """name -> position of the 20 markers, the capture point, the 4 Player rows, the 18 Bot rows and the 2 exits (45 probes)."""
    out = {"capture": CAPTURE_POINT}
    for side in ("south", "north"):
        for m in MODES["spawn_markers"][side]:
            out[m["name"].replace(" ", "_")] = tuple(m["position"])
    for p in BOTS["player_spawns"]:
        out[p["name"]] = tuple(p["position"])
    for p in BOTS["bot_spawns"]:
        out[p["id"]] = tuple(p["position"])
    for e in EXITS:
        out[e["name"]] = tuple(e["position"])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# 1. constants and code pins
# ---------------------------------------------------------------------------------------------------------------------
class DecidedValuesTests(unittest.TestCase):
    def test_the_validators_accept_the_decided_values(self):
        self.assertEqual(VD.bake_input_errors(dict(DECIDED_SIDECAR_KEYS)), [])
        self.assertEqual(VD.puddle_errors({"puddle_water_material_names": PUDDLE_WATER_MATERIAL_NAMES}), [])

    def test_every_gate_is_a_start_gate_and_nothing_is_held(self):
        self.assertEqual(START_GATES, OPENED_BARRIERS)
        self.assertEqual(HELD_GATES, [])
        self.assertEqual(len(set(OPENED_BARRIERS)), 4)
        self.assertNotIn("DOORS", OPENED_BARRIERS)                              # the unit paths, never the group root

    def test_the_barriers_are_exactly_the_motion_barriers_of_the_doors_sidecar(self):
        rows = json.loads((MAPS / "railwaystation.doors.json").read_text(encoding="utf-8"))["poses"]
        self.assertEqual(len(rows), 8)                                          # a left and a right leaf per gate
        self.assertEqual(sorted({p["barrier"] for p in rows if "switch" not in p}), sorted(OPENED_BARRIERS))
        self.assertEqual([p for p in rows if "switch" in p], [])                # no lamp group
        self.assertEqual({p["part"] for p in rows}, {"Sliding_Door_05_Left", "Sliding_Door_05_Right"})

    def test_the_layer_list_is_arenas_surface_mask_plus_the_border_layer(self):
        self.assertEqual(sorted(ARENA_LAYERS + [29]), NAVMESH_BAKE_LAYERS)
        self.assertEqual(sum(1 << layer for layer in ARENA_LAYERS), RAILWAY.layer_mask)
        self.assertEqual(RAILWAY.layer_mask, 0x40042A00)
        self.assertEqual(RAILWAY.layer_mask, nd.AIRPIT_ARENA_LAYER_MASK)        # the AI scenes of AirPit, Iceberg, Autoservice, Yard and this one share it
        self.assertIn(29, NAVMESH_BAKE_LAYERS)                                  # keep_level_borders without 29 is rejected
        self.assertNotIn(0, NAVMESH_BAKE_LAYERS)                                # unlike Yard: no live layer-0 solid in the play space
        self.assertTrue(KEEP_LEVEL_BORDERS)

    def test_keep_level_borders_without_layer_29_is_rejected(self):
        bad = dict(DECIDED_SIDECAR_KEYS, navmesh_bake_layers=list(ARENA_LAYERS))
        self.assertTrue(any("layer 29" in e for e in VD.bake_input_errors(bad)))

    def test_the_bake_box_is_ordered_and_sits_inside_arenas_own_volume(self):
        x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
        self.assertTrue(x0 < x1 and y0 < y1 and z0 < z1)
        # Arena's NavMeshSurface volume: centre (1.8, 12.0, 2.3), size 173.5 x 74.7 x 125.8 -> x -84.95..88.55, z -60.6..65.2 (ArenaMeshTests)
        self.assertGreaterEqual(x0, 1.8 - 173.5 / 2)
        self.assertLessEqual(x1, 1.8 + 173.5 / 2)
        self.assertGreaterEqual(z0, 2.3 - 125.8 / 2)
        self.assertLessEqual(z1, 2.3 + 125.8 / 2)
        self.assertLessEqual(x0, -67.7 - 2.0)                  # the west pocket's back wall (the spawn bound reaches x -67.71) with a margin
        self.assertGreaterEqual(x1, 82.8 + 3.0)                # the cubes reach x 82.8; the east spawn bound x 83.04
        self.assertLessEqual(z0, -34.1 - 3.0)                  # the cubes: z -34.1..35.3
        self.assertGreaterEqual(z1, 35.3 + 2.0)
        self.assertLessEqual(y0, -0.65 - 2.0)                  # the lowest standing point of the port model, -0.65
        self.assertGreaterEqual(y1, 7.15 + 1.7)                # the highest standing point of the main component plus the agent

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
        self.assertEqual(data["key"], "arena_railwaystation")
        # the DISPLAYED marker (decisions.md L14, PLAN-RAILWAYSTATION section 0.1): the measured 867/401 covers the Chop Shop toggle once the map is
        # registered, so it is displayed at 867/300 through the `display` block of tools/maps/selection/markers.json (the identity writer's file)
        self.assertEqual((data["icon_x"], data["icon_y"]), (867, 300))
        self.assertNotIn("(spike)", data["locale_name"])
        self.assertNotIn("spike", data["locale_description"].lower())
        self.assertNotIn("Internal test build", data["locale_description"])
        self.assertTrue(data["locale_description"].startswith("Skybridge from EFT Arena"))
        self.assertGreater(len(data["locale_description"]), 120)

    def test_the_identity_fields_are_untouched(self):
        data = sidecar()
        self.assertEqual((data["id_field"], data["infiltration_name"], data["template_key"], data["db_base_json_path"]),
                         ("94a181a24efce46d1e7eb359", "ArenaRailwayStation", "factory4_day", "arena_railwaystation/base.json"))
        self.assertEqual(data["all_scene_names"], ["Arena_RailwayStation_Scripts", "Arena_Train", "Arena_Train_DesignStuff", "Arena_Train_Grass",
                                                   "Arena_Train_TeamFight", "Arena_Train_TeamFight_DesignStuff", "Arena_Train_Light_TeamFight"])
        self.assertEqual(data["fog_color"], [0.20999999344348907, 0.20343641936779022, 0.20075999200344086])

    def test_the_scripts_scene_is_the_port_authored_name_the_build_saves_it_under(self):
        # BuildBundles.ScriptsSceneTick saves the authored Scripts scene as <ScenesDir>/<scripts_scene_name>.unity (ArenaPaths.Map.scripts_scene_name is
        # the sidecar's value when -mapDescriptor is given); Arena's real scene is Arena_Train_Scripts (index 157), a plan role `scripts` that is excluded
        # from the package, so the name collides with no imported scene
        data = sidecar()
        self.assertEqual(data["scripts_scene_name"], "Arena_RailwayStation_Scripts")
        self.assertEqual(data["all_scene_names"][0], data["scripts_scene_name"])
        build = (REPO / "UnityProject/Assets/ArenaMapPort/Editor/BundleBuild/BuildBundles.cs").read_text(encoding="utf-8-sig")
        self.assertIn('ArenaPaths.ScenesDir + "/" + ArenaPaths.Map.scripts_scene_name + ".unity"', build)
        plan = json.loads((REPO / "tools" / "extract" / "plans" / "railwaystation.json").read_text(encoding="utf-8"))
        self.assertIn(("Arena_Train_Scripts", "scripts"), [(s["name"], s["role"]) for s in plan["excluded_scenes"]])
        self.assertNotIn(data["scripts_scene_name"], [s["name"] for s in plan["excluded_scenes"]])
        if HAVE_PACKAGE:
            self.assertNotIn(data["scripts_scene_name"], [p.stem for p in (PACKAGE / "scenes").glob("*.json")])

    def test_the_shader_and_distant_shadow_rows_equal_what_the_lighting_tests_decided(self):
        import test_railwaystation_shaders_lighting as lighting
        data = sidecar()
        self.assertEqual(data["shader_fallback_names"], [lighting.CLOTH, lighting.BACKFACE, lighting.BAKED])
        self.assertEqual(data["distant_shadow_caster_paths"], lighting.DISTANT_ROWS)
        self.assertEqual(len(data["distant_shadow_caster_paths"]), 10)
        self.assertNotIn("distant_shadow_two_sided", data)                      # one-sided, Arena's own material

    def test_the_other_sidecars_keep_their_bake_inputs(self):
        # a regression guard: this step touches no other map's inputs
        bowl, iceberg, auto, yard = sidecar("bowl.json"), sidecar("iceberg.json"), sidecar("autoservice.json"), sidecar("yard.json")
        self.assertIs(bowl["keep_level_borders"], True)
        self.assertEqual(bowl["navmesh_bake_layers"], [9, 11, 18, 29, 30])
        self.assertEqual(iceberg["bake_bounds"], [-62, 121, -3, 8, -131, -33])
        self.assertEqual(auto["bake_bounds"], [-415, -331, -5, 2, 464, 515])
        self.assertEqual(yard["bake_bounds"], [-67, 21, 4, 14, -1, 162])
        self.assertEqual(yard["navmesh_bake_layers"], [0, 9, 11, 13, 18, 29, 30])
        for stem in ("equator", "bay5", "airpit"):
            self.assertNotIn("keep_level_borders", sidecar(f"{stem}.json"), stem)


class ArenaSourceRowTests(unittest.TestCase):
    def test_the_row_is_the_measured_one(self):
        self.assertEqual((RAILWAY.key, RAILWAY.assets, RAILWAY.path_id), ("arena_railwaystation", "sharedassets154.assets", 2))
        self.assertEqual((RAILWAY.ai_scene_index, RAILWAY.ai_scene_name), (154, "Arena_Train_AI"))
        self.assertEqual(RAILWAY.layer_mask, 0x40042A00)
        self.assertEqual(RAILWAY.package, "work/extract/railwaystation-native-v2")

    def test_the_ai_scene_is_the_ai_role_of_the_source_plan(self):
        try:
            derived = nd.arena_source_from_plan(REPO / "tools" / "extract" / "plans" / "railwaystation.json", RAILWAY)
        except ImportError:
            self.skipTest("UnityPy is not installed")
        self.assertEqual(derived, RAILWAY)
        plan = json.loads((REPO / "tools" / "extract" / "plans" / "railwaystation.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["index"], s["name"]) for s in plan["navmesh_scenes"]], [(154, "Arena_Train_AI")])

    def run_main(self, *argv):
        seen = {}

        def analyse(package, cfg, barriers, points, arena_data, **kw):
            seen.update(package=package, cfg=cfg, barriers=list(barriers), points=points, **kw)
            return {}

        def live(arena_data, scene_index, scene_name, map_key):
            seen["live"] = (arena_data, scene_index, scene_name, map_key)
            return []

        with mock.patch.object(nd, "analyse", analyse), mock.patch.object(nd, "format_report", lambda report, top: ""), \
                mock.patch.object(nd, "live_ai_points", live):
            self.assertEqual(nd.main(list(argv)), 0)
        return seen

    def test_map_railwaystation_selects_the_navmesh_mask_ai_scene_and_package(self):
        seen = self.run_main("--map", "railwaystation", "--live-core-points")
        self.assertEqual(seen["package"], "work/extract/railwaystation-native-v2")
        self.assertEqual((seen["assets"], seen["path_id"]), ("sharedassets154.assets", 2))
        self.assertEqual(seen["cfg"].arena_layer_mask, 0x40042A00)
        self.assertEqual(seen["live"], (nd.DEFAULT_ARENA_DATA, 154, "Arena_Train_AI", "arena_railwaystation"))
        self.assertFalse(seen["keep_level_borders"])

    def test_the_sidecar_reaches_the_model_through_descriptor_and_doors(self):
        seen = self.run_main("--map", "railwaystation", "--descriptor", str(MAPS / "railwaystation.json"), "--doors")
        self.assertEqual(seen["barriers"], OPENED_BARRIERS)
        self.assertEqual(seen["port_layer_mask"], sum(1 << layer for layer in NAVMESH_BAKE_LAYERS))
        self.assertTrue(seen["keep_level_borders"])
        self.assertEqual(len(seen["door_rows"]), 8)           # a left and a right leaf per gate
        self.assertEqual(seen["cfg"].split_edge, 0.0)         # no sliver collider shows on this map: the default model is used (OracleTests)

    def test_the_plan_of_another_map_with_its_own_row_is_refused_for_railway_station(self):
        for map_key, plan in (("railwaystation", "yard"), ("yard", "railwaystation"), (None, "railwaystation")):
            argv = (["--map", map_key] if map_key else []) + ["--plan", str(REPO / "tools" / "extract" / "plans" / f"{plan}.json"),
                                                              "--live-core-points"]
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                try:
                    with self.assertRaises(SystemExit) as raised:
                        self.run_main(*argv)
                except ImportError:
                    self.skipTest("UnityPy is not installed")
            self.assertEqual(raised.exception.code, 2, argv)
            self.assertIn(f"use --map {plan}", err.getvalue())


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


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/railwaystation-native-v2 is not available")
class PackageBorderTests(unittest.TestCase):
    def test_one_hundred_forty_cubes_on_layer_29_all_in_the_design_scene(self):
        cset = colliders()
        cubes = [o for o in cset.owners if o.layer == 29]
        self.assertEqual(len(cubes), 140)
        self.assertEqual({o.scene for o in cubes}, {TEAMFIGHT_DS})
        self.assertEqual({o.path.rsplit("/", 1)[0] for o in cubes}, {"Arena_RailwayStation_TF_LEVELBORDERS"})
        self.assertTrue(all(o.path.rsplit("/", 1)[1].split(" (")[0] == "Cube" for o in cubes))
        # footprint x -49.2..82.8, z -34.1..35.3, y -1.2..15.3 (PLAN-RAILWAYSTATION 0.2)
        lo = np.min([owner_box(cset, o)[0] for o in cubes], axis=0)
        hi = np.max([owner_box(cset, o)[1] for o in cubes], axis=0)
        np.testing.assert_allclose(np.concatenate([lo, hi]), [-49.17, -1.18, -34.06, 82.82, 15.32, 35.25], atol=0.03)

    def test_the_name_prefix_rule_cannot_touch_the_cubes_so_they_stay_solid_in_the_raid(self):
        # MapBorderRepairs removes by layer 29 or by the name prefix LevelBorder: with KeepLevelBorders the layer rule is off, and the cubes are named
        # Cube, under a group called Arena_RailwayStation_TF_LEVELBORDERS, which is not a prefix match either (the walls are wanted)
        for o in colliders().owners:
            if o.layer == 29:
                self.assertFalse(any(n.startswith("LevelBorder") for n in o.names), o.path)

    def test_the_decided_bake_keeps_every_cube_and_the_gates_drop_none(self):
        cset = colliders()
        decided_marks(cset)
        cubes = [o for o in cset.owners if o.layer == 29]
        self.assertEqual({pc.bake_exclusion_reason(o, True) for o in cubes}, {None})
        self.assertFalse(any(o.barrier_blocked for o in cubes))
        # without the flag every one of the 140 is "LevelBorder layer 29"
        self.assertEqual({pc.bake_exclusion_reason(o, False) for o in cubes}, {"LevelBorder layer 29"})
        pc.mark_barriers(cset, [])

    def test_the_cubes_carry_no_ballistic_component_and_no_physics_material(self):
        scene = colliders().scenes[TEAMFIGHT_DS]
        n = 0
        for key, o in scene.objects.items():
            if o["layer"] == 29:
                n += 1
                self.assertEqual(sorted(c["type"] for c in o["components"]), ["BoxCollider", "MeshFilter", "MeshRenderer"], o["name"])
        self.assertEqual(n, 140)


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/railwaystation-native-v2 is not available")
class PackageGateTests(unittest.TestCase):
    @staticmethod
    def find(scene, path):
        parts = path.split("/")
        cur = [k for k in scene.roots() if scene.objects[k]["name"] == parts[0]]
        for p in parts[1:]:
            cur = [c for k in cur for c in scene.children.get(k, []) if scene.objects[c]["name"] == p]
        return cur

    def test_each_barrier_path_names_one_gate_and_every_row_finds_its_part(self):
        scene = colliders().scenes[TEAMFIGHT_DS]
        for path in OPENED_BARRIERS:
            self.assertEqual(len(self.find(scene, path)), 1, path)
        self.assertEqual(len(self.find(scene, "DOORS")), 1)
        rows = json.loads((MAPS / "railwaystation.doors.json").read_text(encoding="utf-8"))["poses"]
        self.assertEqual(sorted((r["barrier"], r["part"]) for r in rows),
                         sorted((b, leaf) for b in OPENED_BARRIERS for leaf in ("Sliding_Door_05_Left", "Sliding_Door_05_Right")))
        for row in rows:
            self.assertEqual(len(self.find(scene, f"{row['barrier']}/{row['part']}")), 1, row)

    def test_the_24_against_32_question_the_bake_drops_the_six_moved_colliders_of_each_gate(self):
        # 44 collider owners sit under the four gates (11 each). The doors sidecar moves only the two leaves, so the bake drops those: three owners per
        # leaf (the layer-18 COLLIDER and two layer-12 ballistic ones), 6 per gate, 24 in all = the oracle's `opened_barriers: 24`. What stays, 5 per
        # gate: the Base and Frame COLLIDERs (layer 18: the 8 bake sources that, with the 24, make the 32 of the plan's 4 x 8) and three layer-12
        # ballistic owners (never bake sources). The legacy drop-everything rule would also drop the four Base COLLIDERs, which changes no number of
        # the oracle (OracleTests: same 4,100.5 m2).
        cset = colliders()
        decided_marks(cset)
        under = [o for o in cset.owners if o.path.startswith("DOORS/")]
        self.assertEqual(len(under), 44)
        dropped = [o for o in under if o.barrier_blocked]
        self.assertEqual(len(dropped), 24)
        self.assertEqual({o.layer: sum(1 for x in dropped if x.layer == o.layer) for o in dropped}, {12: 16, 18: 8})
        self.assertEqual({o.path.split("/")[2] for o in dropped}, {"Sliding_Door_05_Left", "Sliding_Door_05_Right"})
        standing_sources = sorted(o.path for o in under if not o.barrier_blocked and pc.bake_exclusion_reason(o, True) is None
                                  and o.layer in NAVMESH_BAKE_LAYERS)
        self.assertEqual(standing_sources, sorted(f"{b}/Sliding_Door_05_{part}_COLLIDER" for b in OPENED_BARRIERS for part in ("Base", "Frame")))
        self.assertEqual(len(standing_sources) + len(dropped), 32)
        standing_ballistic = [o for o in under if not o.barrier_blocked and o.layer == 12]
        self.assertEqual(len(standing_ballistic), 12)
        pc.mark_barriers(cset, [])
        # the legacy rule (no door rows): the Base owners go as well, 12 more owners of which 4 are bake sources
        pc.mark_barriers(cset, OPENED_BARRIERS, None)
        legacy = [o for o in cset.owners if o.path.startswith("DOORS/") and o.barrier_blocked]
        self.assertEqual(len(legacy), 36)
        pc.mark_barriers(cset, [])

    def test_the_standing_piers_leave_a_lane_of_2_3_and_2_2_m_and_nothing_stands_in_it_but_a_floor_plate_and_a_lintel(self):
        # What stays of a gate when the leaves go (the Base COLLIDER, layer 18, the one a player collides with and the bake collects) is a floor plate
        # (0.01 m high), a pier on each side of the doorway (box faces 1.23 m apart, full height) and a lintel over it. The clear lane is the gap between
        # the two inner pier faces: 2.32 / 2.31 m at the west gates, 2.17 / 2.17 m at the east gates. (The plan's 2.10 / 1.90 and the data review's 2.12 /
        # 1.98 m are narrower; this measurement reads the layer-18 faces the bake and the player use. The difference is the open leaves:
        # a player at runtime collides with them, and they stop 0.09 to 0.10 m inside each pier face, so the lane a player has is 2.115 m at gates (1) and (2) and
        # 1.986 m at (3) and (4), which are the review's figures; the bake sees the pier faces because it drops the leaves.) Frame COLLIDER: no tall face beside the lane at all.
        cset = colliders()
        decided_marks(cset)
        gate = cset.scenes[TEAMFIGHT_DS]
        lanes = []
        for path in OPENED_BARRIERS:
            _gx, gy, gz = gate.world(self.find(gate, path)[0])[:3, 3]
            faces = {}
            for part in ("Base", "Frame"):
                o = next(x for x in cset.owners if x.path == f"{path}/Sliding_Door_05_{part}_COLLIDER")
                t = cset.tris[o.tri_start:o.tri_start + o.tri_count]
                faces[part] = sorted({round(float(tri[0, 2]), 2) for tri in t if np.ptp(tri[:, 2]) < 1e-3 and np.ptp(tri[:, 1]) >= 1.5})
                middle = t[np.all(np.abs(t[:, :, 2] - gz) <= 1.0, axis=1)]
                for tri in middle:                                                      # the plate (y <= floor + 0.1) or the lintel (2.2 m and more over the floor)
                    self.assertTrue(float(tri[:, 1].max()) <= gy + 0.1 or float(tri[:, 1].min()) >= gy + 2.2, (path, part, tri.round(2).tolist()))
            self.assertEqual(faces["Frame"], [], path)
            below = max(z for z in faces["Base"] if z < gz)
            above = min(z for z in faces["Base"] if z > gz)
            self.assertEqual(len(faces["Base"]), 4, path)
            self.assertAlmostEqual(gz - below, above - gz, delta=0.1)                   # the lane is centred on the gate
            lanes.append(round(above - below, 2))
        self.assertAlmostEqual(lanes[0], 2.32, delta=0.02)
        self.assertAlmostEqual(lanes[1], 2.31, delta=0.02)
        self.assertAlmostEqual(lanes[2], 2.17, delta=0.02)
        self.assertAlmostEqual(lanes[3], 2.17, delta=0.02)
        self.assertTrue(all(w >= 2.0 for w in lanes))                                   # more than three agent diameters (0.6 m)
        pc.mark_barriers(cset, [])

    def test_no_layer_zero_solid_lives_in_the_play_space(self):
        cset = colliders()
        decided_marks(cset)
        zero = [o for o in cset.owners if o.layer == 0]
        self.assertEqual(sorted(o.names[-1] for o in zero), ["SPAWN_BOUND_FIGHTER", "SPAWN_BOUND_FIGHTER (1)"])
        self.assertEqual({pc.bake_exclusion_reason(o, True) for o in zero}, {"SPAWN_BOUND*"})     # SpawnPlacementRepairs disables them at raid start
        boxes = [owner_box(cset, o) for o in zero]
        for side in ("south", "north"):
            for m in MODES["spawn_markers"][side]:
                x, _y, z = m["position"]
                self.assertTrue(any(lo[0] <= x <= hi[0] and lo[2] <= z <= hi[2] for lo, hi in boxes), m["name"])
        pc.mark_barriers(cset, [])


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/railwaystation-native-v2 is not available")
class PackageLayerAuditTests(unittest.TestCase):
    def test_layer_census_of_the_live_colliders(self):
        cset = colliders()
        decided_marks(cset)
        census = {}
        for o in cset.owners:
            census[o.layer] = census.get(o.layer, 0) + 1
        self.assertEqual(census, {0: 2, 9: 30, 12: 3089, 13: 20, 18: 2049, 29: 140, 30: 26})
        pc.mark_barriers(cset, [])

    def test_the_bake_source_table_of_the_decided_configuration(self):
        cset = colliders()
        mask = decided_marks(cset)
        self.assertEqual(int(mask.sum()), 2237)
        table = {}
        for o, ok in zip(cset.owners, mask):
            if ok:
                table[o.layer] = table.get(o.layer, 0) + 1
        self.assertEqual(table, {9: 30, 18: 2041, 29: 140, 30: 26})            # 12 (HighPoly), 13 (the 20 marker triggers) and 0 (the spawn bounds) are not sources
        # EFT's physics matrix (globalgamemanagers of EFT 0.16.9.5 and of Arena, identical; Yard's record): Player collides with 0, 9, 11, 18 and 29 and not
        # with 12 or 30; layer 29 collides with Player only. Every layer of the list is a wall for a player or a bot except 30 (Arena's own mask, kept: its 26
        # colliders are Arena's transparent walls and bake sources in Arena's own mesh).
        pc.mark_barriers(cset, [])

    def test_no_layer_twelve_or_thirteen_collider_is_a_bake_source(self):
        cset = colliders()
        mask = decided_marks(cset)
        for o, ok in zip(cset.owners, mask):
            if o.layer in (0, 12, 13):
                self.assertFalse(ok, o.path)
        pc.mark_barriers(cset, [])

    def test_the_navmesh_modifiers_are_bake_only_data_that_change_nothing_on_arenas_floor(self):
        # 73 NavMeshModifier: 53 on `Swamp_collider` plants and 20 on the spawn markers, every one ignore_from_build; they change no source because no bake-source collider lies under them
        # (BakeNavMesh applies no layer filter to markups and layer 13 IS in navmesh_bake_layers; only the 20 spawn-house boxes have a collider, already dropped as Triggers layer 13); 6 NavMeshModifierVolume (area 1 = not walkable, 1.60 x 1.07 x 2.43 m; their effect on the roof is not modelled and probably nil: the boxes span about y 4.5..6.0, above the roof surface at 3.95..4.35) on the
        # bruno_helix barbed wire of the TeamFight scene: their centres lie at y 5.0..5.4 on the roof of a parked train around (46, 26), where Arena's
        # own mesh has no surface (OracleTests.test_the_barbed_wire_volumes_hold_no_arena_floor).
        kinds = {}
        for f in sorted((PACKAGE / "scenes").glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            for o in data["objects"]:
                for c in o.get("components", []):
                    if c["type"] in ("NavMeshModifier", "NavMeshModifierVolume"):
                        kinds.setdefault(c["type"], []).append((o["layer"], c.get("ignore_from_build"), c.get("area"), o["name"].split(" (")[0]))
        self.assertEqual(len(kinds["NavMeshModifier"]), 73)
        self.assertEqual({(layer, ignore, area) for layer, ignore, area, _n in kinds["NavMeshModifier"]}, {(13, True, 0)})
        self.assertEqual(sorted({n for _l, _i, _a, n in kinds["NavMeshModifier"]}), ["Bear house", "Swamp_collider", "Usec house"])
        self.assertEqual(len(kinds["NavMeshModifierVolume"]), 6)
        self.assertEqual({(layer, area) for layer, _i, area, _n in kinds["NavMeshModifierVolume"]}, {(18, 1)})


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/railwaystation-native-v2 is not available")
class PackageAnchorTests(unittest.TestCase):
    def test_the_bake_box_holds_every_marker_row_exit_and_the_capture_point_with_room(self):
        x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
        points = anchors()
        self.assertEqual(len(points), 45)
        for name, (x, y, z) in points.items():
            self.assertTrue(x0 + 3.0 <= x <= x1 - 3.0, name)
            self.assertTrue(z0 + 3.0 <= z <= z1 - 3.0, name)
            self.assertTrue(y0 + 1.5 <= y and y + 1.7 + 0.3 <= y1, name)           # room under the floor, and the agent plus a margin under the ceiling

    def test_every_ai_point_lies_inside_the_box(self):
        x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
        pts = [p["position"] for key in ("core_points", "born_points", "mine_points") for p in AI[key]]
        for way in AI["patrol_ways"]:
            for hub in way["hubs"]:
                pts.append(hub["position"])
                pts.extend(hub["sub_points"])
        self.assertEqual(len(pts), 9 + 29 + 85 + 3 + 35)
        for p in pts:
            self.assertTrue(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and z0 <= p[2] <= z1, p)

    def test_the_four_gates_stand_inside_the_box(self):
        gate = colliders().scenes[TEAMFIGHT_DS]
        for path in OPENED_BARRIERS:
            key = PackageGateTests.find(gate, path)[0]
            x, y, z = gate.world(key)[:3, 3]
            self.assertTrue(BAKE_BOUNDS[0] + 15 <= x <= BAKE_BOUNDS[1] - 10 and BAKE_BOUNDS[4] + 15 <= z <= BAKE_BOUNDS[5] - 15, path)


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/railwaystation-native-v2 is not available")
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
                    mesh = next((x for x in o["components"] if x["type"] == "MeshFilter"), {}).get("mesh_id")
                    for mid in c.get("material_ids", []):
                        cls.users.setdefault(mid, []).append((data["scene_name"], o["name"], active(o) and c.get("enabled", True), mesh))

    def test_the_water_shader_materials_of_the_package_are_the_listed_one_and_the_off_map_atlas(self):
        water = {k for k, m in self.materials.items() if m.get("shader") == self.WATER_SHADER}
        self.assertEqual(water, set(PUDDLE_WATER_MATERIAL_NAMES) | {OFF_MAP_WATER_MATERIAL})

    def test_the_indoor_puddle_is_eight_active_quads_without_rain_keyword(self):
        material = self.materials["70f045bb011600e7"]
        self.assertEqual((material["source_name"], material["keywords"]), ("puddle indoor static", []))
        users = self.users["70f045bb011600e7"]
        self.assertEqual(len(users), 8)
        self.assertTrue(all(name.split(" (")[0] == "puddle2_indoornoripple" and live and mesh == "2e93310068beccf4" for _s, name, live, mesh in users))
        self.assertEqual({s for s, _n, _l, _m in users}, {MAIN_SCENE})

    def test_the_unlisted_atlas_is_one_inactive_runway_decal(self):
        material = self.materials[OFF_MAP_WATER_MATERIAL]
        self.assertEqual((material["source_name"], material["keywords"]), ("City_puddle_atlas_OUTDOOR", ["USERAIN"]))
        users = self.users[OFF_MAP_WATER_MATERIAL]
        self.assertEqual([(n.split(" (")[0], live) for _s, n, live, _m in users], [("Arena_Airport_Runway_Decals_LOD0", False)])


# ---------------------------------------------------------------------------------------------------------------------
# 3. the installed Arena
# ---------------------------------------------------------------------------------------------------------------------
def arena_mesh():
    if "mesh" not in _CACHE:
        _CACHE["mesh"], _CACHE["meta"] = nd.load_arena_mesh(nd.DEFAULT_ARENA_DATA, RAILWAY.assets, RAILWAY.path_id)
    return _CACHE["mesh"], _CACHE["meta"]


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
        self.assertEqual(self.mesh.poly_count, 950)
        self.assertEqual(int((self.mesh.poly_nverts - 2).sum()), 1638)
        self.assertEqual(len(self.mesh.verts), 1704)
        self.assertEqual((len(self.mesh.tiles), self.meta["tiles_total"]), (29, 80))

    def test_two_components_the_station_and_a_two_polygon_speck_and_no_roof_islands(self):
        import navmesh_oracle as no
        components = no.component_summary(self.mesh)
        self.assertEqual([c["polygons"] for c in components], [948, 2])
        main = components[0]
        self.assertAlmostEqual(main["area_xz"], 4143.75, delta=0.5)
        for got, want in zip(main["min"] + main["max"], [-66.57, -0.60, -35.49, 81.34, 6.71, 33.88]):
            self.assertAlmostEqual(got, want, delta=0.06)
        small = components[1]
        self.assertAlmostEqual(small["area_xz"], 0.08, delta=0.02)
        self.assertAlmostEqual(small["min"][1], 6.75, delta=0.02)               # 0.08 m2 at (55.1..55.9, 6.75, 53.6..53.8), far outside the box (z 38)
        self.assertGreater(small["min"][2], BAKE_BOUNDS[5])

    def test_the_surface_decoded_from_level154_is_the_table_row(self):
        import probe_mode_toggler as probe
        surfaces = probe.scene_census(nd.DEFAULT_ARENA_DATA, RAILWAY.ai_scene_index)["surfaces"]
        self.assertEqual(len(surfaces), 1)
        self.assertEqual(surfaces[0]["layer_mask"], RAILWAY.layer_mask)
        self.assertEqual(surfaces[0]["layer_mask_bits"], ARENA_LAYERS)
        self.assertEqual(surfaces[0]["navmesh_data"]["path_id"], RAILWAY.path_id)
        self.assertEqual(surfaces[0]["navmesh_data"]["file_id"], 4)          # externals of level154: file 4 = sharedassets154.assets
        self.assertEqual(surfaces[0]["use_geometry"], "PhysicsColliders")
        self.assertEqual(surfaces[0]["collect_objects"], "Volume")
        np.testing.assert_allclose(surfaces[0]["center"], [1.8, 12.0, 2.3], atol=1e-4)
        np.testing.assert_allclose(surfaces[0]["size"], [173.5, 74.7, 125.8], atol=1e-2)

    def test_the_ai_points_lie_on_the_main_component(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            points = nd.live_ai_points(nd.DEFAULT_ARENA_DATA, RAILWAY.ai_scene_index, RAILWAY.ai_scene_name, RAILWAY.key)
        kinds = {k: sum(1 for p in points if p["kind"] == k) for k in ("core_point", "patrol_hub", "patrol_point")}
        self.assertEqual(kinds, {"core_point": 9, "patrol_hub": 3, "patrol_point": 35})
        pos = np.array([p["position"] for p in points])
        poly, surf = self.mesh.locate(pos, max_dy=1.5)
        self.assertTrue((poly >= 0).all() and (self.mesh.labels[poly] == 0).all())
        self.assertLess(float(np.abs(surf - pos[:, 1]).max()), 0.2)

    def test_the_markers_rows_and_exits_stand_on_the_main_component_and_the_capture_point_does_not(self):
        points = anchors()
        capture = points.pop("capture")
        pos = np.array(list(points.values()))
        poly, surf = self.mesh.locate(pos, max_dy=1.5)
        self.assertTrue((poly >= 0).all() and (self.mesh.labels[poly] == 0).all())
        self.assertLess(float(np.abs(surf - pos[:, 1]).max()), 0.3)
        # the capture point is the centroid of two lights one floor apart (decisions.md 12, shipped as extracted): off Arena's mesh, 5.4 m from its nearest cell
        poly, _surf = self.mesh.locate(np.array([capture]), max_dy=1.5)
        self.assertTrue((poly < 0).all())

    def test_the_mesh_runs_through_all_four_gate_openings(self):
        # Arena baked with all four gates open: along each gate's line the mesh has floor over the doorway. West gates (x -49.2, floor 0.5): z -10.35 and
        # 1.95; east gates (x 69.5, floor -0.56): z -4.12 and -9.49. The lane has to be clear of the standing frame on the mesh side, so 3 points
        # of the gate's centre line (z +-0.5) lie on the main component.
        for x, y, z in ((-49.2, 0.55, -10.35), (-49.2, 0.55, 1.95), (69.5, -0.53, -4.12), (69.5, -0.53, -9.49)):
            probe = np.array([(x, y, z + dz) for dz in (-0.5, 0.0, 0.5)])
            poly, surf = self.mesh.locate(probe, max_dy=1.0)
            self.assertTrue((poly >= 0).all() and (self.mesh.labels[poly] == 0).all(), (x, z))


# ---------------------------------------------------------------------------------------------------------------------
# 4. the oracle runs (navmesh_diff.analyse with the decided configuration)
# ---------------------------------------------------------------------------------------------------------------------
def oracle_points():
    if "points" not in _CACHE:
        _CACHE["points"] = [{"name": n, "kind": "capture_point" if n == "capture" else "probe", "position": list(p)} for n, p in anchors().items()]
    return _CACHE["points"]


def oracle(variant):
    """One analyse() run, cached. 'decided' (the four gates with their rows, layers 9/11/13/18/29/30, kept cubes), 'split' (the same with split_edge 1.0),
    'arena_mask' (Arena's own mask 9/11/13/18/30, no cube: run D, which is identical to the mask alone), 'closed' (no opened barrier, the leaves stay),
    'legacy' (the four paths without door rows: the drop-everything rule), 'layer0' (the decided run with layer 0 added), 'every_layer_closed' (run A:
    closed, every layer)."""
    if variant not in _CACHE:
        mesh, _meta = arena_mesh()
        layers = {"decided": NAVMESH_BAKE_LAYERS, "split": NAVMESH_BAKE_LAYERS, "arena_mask": ARENA_LAYERS, "closed": NAVMESH_BAKE_LAYERS,
                  "legacy": NAVMESH_BAKE_LAYERS, "layer0": [0] + NAVMESH_BAKE_LAYERS, "every_layer_closed": None}[variant]
        barriers = [] if variant in ("closed", "every_layer_closed") else OPENED_BARRIERS
        rows = None if variant in ("closed", "every_layer_closed", "legacy") else door_rows()
        cfg = nd.Config(arena_layer_mask=RAILWAY.layer_mask, split_edge=1.0 if variant == "split" else 0.0)
        rep = nd.analyse(str(PACKAGE), cfg, barriers, oracle_points(), nd.DEFAULT_ARENA_DATA, mesh=mesh, cset=colliders(),
                         port_layer_mask=pc.layers_to_mask(layers) if layers is not None else None, keep_level_borders=variant != "arena_mask",
                         door_rows=rows, log=lambda *a: None, greedy_steps=4)
        _CACHE[variant] = rep
        pc.mark_barriers(colliders(), [])
    return _CACHE[variant]


def route_lengths(rep, pairs, passable_everywhere=False):
    """Dijkstra metres (4-neighbour lattice of 0.2 m: a Manhattan-like length, comparable between runs) on the model's passable samples."""
    graph, v = rep["_graph"], rep["_verdicts"]["port"]
    passable = np.ones(graph.n, dtype=bool) if passable_everywhere else ~v.blocked & ~v.unsupported
    sample = {p["name"]: p["sample"] for p in rep["probes"]}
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


EXIT_WEST, EXIT_EAST = EXITS[0]["name"], EXITS[1]["name"]
ROW = "arena_railwaystation-bot-"
# a marker of each pocket, the exits, and rows on the ground floor (core-03, core-05), the upper floor (core-08, born-10) and the hall's far ends
ROUTES = [("Usec_house_(8)", "Bear_house_(8)"), (EXIT_EAST, EXIT_WEST), ("Usec_house_(8)", ROW + "core-03"), ("Bear_house_(8)", ROW + "core-03"),
          ("Usec_house_(8)", ROW + "core-08"), ("Bear_house_(8)", ROW + "core-08"), (EXIT_WEST, ROW + "core-05"), (EXIT_EAST, ROW + "core-05"),
          ("Usec_house_(8)", ROW + "born-10"), ("Bear_house_(8)", ROW + "born-10")]
# the four gates: the lane a leaf-free doorway leaves, measured on the sample lattice along the gate line (x within 0.25 m of the gate)
GATE_LINES = {1: (-49.16, 0.50, -10.35), 2: (-49.16, 0.50, 1.95), 3: (69.49, -0.56, -4.12), 4: (69.49, -0.56, -9.49)}


def runs(zs):
    zs = np.sort(zs)
    out, start, prev = [], None, None
    for z in zs:
        if start is None:
            start = prev = z
        elif z - prev <= 0.21:
            prev = z
        else:
            out.append((float(start), float(prev)))
            start = prev = z
    if start is not None:
        out.append((float(start), float(prev)))
    return out


def lane_widths(rep):
    pts, v = rep["_pts"], rep["_verdicts"]["port"]
    ok = ~v.blocked & ~v.unsupported
    out = {}
    for gate, (gx, gy, gz) in GATE_LINES.items():
        sel = (np.abs(pts[:, 0] - gx) <= 0.25) & (np.abs(pts[:, 2] - gz) <= 4.5) & (pts[:, 1] < gy + 1.2) & (pts[:, 1] > gy - 1.2)
        arena = runs(pts[sel][:, 2])
        port = runs(pts[sel & ok][:, 2])
        out[gate] = ([round(b - a + 0.2, 2) for a, b in arena], [round(b - a + 0.2, 2) for a, b in port], int(sel.sum()), int((sel & ok).sum()))
    return out


@unittest.skipUnless(HAVE_ARENA and HAVE_PACKAGE, "the installed Arena 0.6.2 or the extracted package is not available")
class OracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")

    def test_run_b_the_decided_configuration_joins_both_pockets_to_the_hall(self):
        rep = oracle("decided")
        self.assertEqual(rep["port"]["sources"], 2237)
        self.assertEqual(rep["port"]["exclusion_reasons"], {"SPAWN_BOUND*": 2, "Triggers layer 13": 20, "not in navmesh_bake_layers": 3073,
                                                            "opened_barriers": 24, "source": 2237})
        s = rep["samples"]
        self.assertEqual((s["count"], s["passable_port"], s["unsupported"]), (103551, 102643, 478))
        # Arena's agent (0.28 / 1.6) meets 694 blocked samples (814 without the slack, 622 on Arena's own layers only): the solids Arena walks
        # through (below); the port agent 795. The port's main component is 4,100.5 m2 against Arena's 4,143.7 (-1.0 %).
        self.assertEqual((s["blocked_arena_agent"], s["blocked_arena_agent_no_slack"], s["blocked_arena_agent_arena_layers"]), (694, 814, 622))
        self.assertEqual(s["blocked_port_agent"], 795)
        self.assertEqual(rep["port_component_count"], 6)
        areas = [c["area_m2"] for c in rep["port_components"]]
        self.assertAlmostEqual(areas[0], 4100.5, delta=0.5)
        self.assertLessEqual(areas[1], 3.9)                                      # the five port-only components are at most 3.8 m2 (the info-desk nook)
        reach = rep["reachability"]
        self.assertEqual((reach["probes"], reach["located"], reach["in_anchor_component"]), (45, 44, 44))      # the capture point is off Arena's mesh
        self.assertEqual(reach["outside"], [])
        self.assertEqual(rep["config"]["door_rows"], 8)
        for probe in rep["probes"]:
            if probe["name"] != "capture":
                self.assertEqual((probe["model_component"], probe["arena_component"], probe["model_status"]), (0, 0, "passable"), probe["name"])

    def test_the_five_port_only_components_are_nooks_nobody_stands_in(self):
        rep = oracle("decided")
        comps = rep["port_components"]
        self.assertEqual([c["area_m2"] for c in comps[1:]], sorted((c["area_m2"] for c in comps[1:]), reverse=True))
        # the 3.8 m2 one: x -50.95..-50.15, y 0.55, z -6.15..-2.15 = the pocket floor behind the Modern_Info_Desk and a row of cabinets between the
        # two west gates, which Arena's agent walks through (the desk's collider is a layer-18 solid the port keeps)
        self.assertAlmostEqual(comps[1]["area_m2"], 3.8, delta=0.15)
        np.testing.assert_allclose(np.array(comps[1]["bbox"]).ravel(), [-50.95, 0.55, -6.15, -50.15, 0.55, -2.15], atol=0.11)
        for probe in rep["probes"]:
            self.assertEqual(probe["model_component"] in (0, None), True, probe["name"])

    def test_run_a_the_pockets_are_sealed_without_the_gate_rows_and_open_with_them(self):
        closed = oracle("closed")
        self.assertEqual(closed["port"]["sources"], 2245)                  # the eight layer-18 leaf colliders are bake sources again
        areas = [c["area_m2"] for c in closed["port_components"]]
        self.assertAlmostEqual(areas[0], 3743.1, delta=0.5)                # the hall; the west pocket 213.8 m2 and the east pocket 140.9 m2 are the next two
        self.assertAlmostEqual(areas[1], 213.8, delta=0.5)
        self.assertAlmostEqual(areas[2], 140.9, delta=0.5)
        self.assertAlmostEqual(areas[0] + areas[1] + areas[2], oracle("decided")["port_components"][0]["area_m2"], delta=5.0)
        # by probe: the east pocket (10 markers, 2 Player rows, the exit), the west pocket (10, 2, 1) and the hall (the 18 Bot rows, core-07 standing
        # outside the east gates on the hall side)
        per = {}
        for probe in closed["probes"]:
            if probe["name"] != "capture":
                per.setdefault(probe["model_component"], []).append(probe["name"])
        self.assertEqual({k: len(v) for k, v in per.items()}, {0: 18, 1: 13, 2: 13})
        self.assertTrue(all(n.startswith(ROW) for n in per[0]))
        self.assertEqual(sorted(per[1]), sorted([f"Bear_house_({i})" for i in range(5, 15)] + ["SpawnPoint_Player_Bear", "SpawnPoint_Player_North_All", EXIT_WEST]))
        self.assertEqual(sorted(per[2]), sorted([f"Usec_house_({i})" for i in range(5, 15)] + ["SpawnPoint_Player_Usec", "SpawnPoint_Player_All", EXIT_EAST]))
        self.assertEqual([g["path"] for g in closed["greedy"]["steps"]][:2], ["DOORS/Sliding_Doors (3)", "DOORS/Sliding_Doors (1)"])    # the first two joins
        # the same sealing by route: no route from a pocket marker to a hall row
        self.assertIsNone(route_lengths(closed, [("Usec_house_(8)", ROW + "core-03")])[f"Usec_house_(8)>{ROW}core-03"])
        self.assertIsNone(route_lengths(closed, [("Bear_house_(8)", ROW + "core-03")])[f"Bear_house_(8)>{ROW}core-03"])
        every = oracle("every_layer_closed")                                # run A: every layer, the leaves closed: the same three pieces
        self.assertEqual([round(c["area_m2"], 0) for c in every["port_components"][1:3]], [214.0, 141.0])

    def test_the_legacy_drop_everything_rule_gives_the_same_oracle_numbers(self):
        legacy, decided = oracle("legacy"), oracle("decided")
        self.assertEqual(legacy["port"]["sources"], 2233)                  # the four Base COLLIDERs are dropped as well
        self.assertEqual(legacy["port"]["exclusion_reasons"]["opened_barriers"], 36)
        for key in ("count", "passable_port", "unsupported", "blocked_arena_agent", "blocked_port_agent"):
            self.assertEqual(legacy["samples"][key], decided["samples"][key], key)
        self.assertEqual([c["area_m2"] for c in legacy["port_components"]], [c["area_m2"] for c in decided["port_components"]])

    def test_run_c_layer_zero_changes_nothing_and_run_d_the_cubes_cost_five_square_metres(self):
        decided, layer0, no_cubes = oracle("decided"), oracle("layer0"), oracle("arena_mask")
        self.assertEqual(layer0["port"]["sources"], decided["port"]["sources"])                          # no live layer-0 collider exists
        self.assertEqual(layer0["samples"], decided["samples"])
        self.assertEqual(no_cubes["port"]["sources"], 2097)                                              # the 140 cubes are the whole difference
        self.assertAlmostEqual(no_cubes["port_components"][0]["area_m2"], 4105.9, delta=0.5)
        self.assertEqual(no_cubes["samples"]["blocked_port_agent"], 683)
        self.assertEqual(decided["samples"]["blocked_port_agent"] - no_cubes["samples"]["blocked_port_agent"], 112)
        self.assertAlmostEqual(no_cubes["port_components"][0]["area_m2"] - decided["port_components"][0]["area_m2"], 5.4, delta=0.3)
        self.assertEqual(no_cubes["reachability"]["in_anchor_component"], decided["reachability"]["in_anchor_component"])

    def test_the_split_model_changes_nothing_that_matters_so_split_edge_stays_off(self):
        split, decided = oracle("split"), oracle("decided")
        self.assertAlmostEqual(split["port_components"][0]["area_m2"], 4105.3, delta=0.5)         # +0.1 %: no sliver closes a doorway here
        self.assertEqual(split["reachability"]["in_anchor_component"], 44)
        self.assertEqual(split["greedy"]["steps"], [])
        self.assertLess(split["samples"]["blocked_port_agent"], decided["samples"]["blocked_port_agent"])

    def test_the_greedy_list_is_empty_and_no_bake_exclusion_is_needed(self):
        rep = oracle("decided")
        self.assertEqual(rep["greedy"]["steps"], [])
        self.assertEqual(rep["greedy"]["probes_joined"], 44)

    def test_each_gate_has_a_lane_as_wide_as_arenas(self):
        # The lane the leaves leave is 2.32 / 2.17 m between the standing piers (PackageGateTests); Arena's mesh (eroded by the agent radius 0.3 on
        # each side) has 1.6 m / 1.4 m of sample lattice along each gate line, and the port's modelled bake has exactly the same samples: nothing of
        # the standing Base or Frame closes it, in the legacy rule as well. The real bake (agent radius 0.3, so a passage of at least 0.6 m plus the
        # voxel rounding) needs far less than the 2.17 m it has.
        for variant in ("decided", "legacy", "split"):
            widths = lane_widths(oracle(variant))
            for gate, (arena, port, n_arena, n_port) in widths.items():
                self.assertEqual((arena, n_arena), (port, n_port), (variant, gate))
                self.assertEqual(len(port), 1, (variant, gate))
                self.assertGreaterEqual(port[0], 1.4, (variant, gate))
        widths = lane_widths(oracle("decided"))
        self.assertEqual([widths[g][1][0] for g in (1, 2)], [1.6, 1.6])
        self.assertEqual([widths[g][1][0] for g in (3, 4)], [1.4, 1.4])

    def test_the_corridor_samples_between_the_standing_frames_are_all_passable(self):
        rep = oracle("decided")
        pts, v = rep["_pts"], rep["_verdicts"]["port"]
        ok = ~v.blocked & ~v.unsupported
        for name, (x0, x1, z0, z1, ymax) in {"west gates": (-49.6, -48.8, -13.5, 5.0, 3.0), "east gates": (69.1, 69.9, -13.0, -1.0, 2.0)}.items():
            sel = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 2] >= z0) & (pts[:, 2] <= z1) & (pts[:, 1] < ymax)
            self.assertEqual((int(sel.sum()), int(ok[sel].sum())), {"west gates": (62, 62), "east gates": (56, 56)}[name], name)

    def test_arena_walks_through_small_things_and_none_is_a_route(self):
        rep = oracle("decided")
        clusters = rep["clusters_arena_agent"]
        self.assertEqual(len(clusters), 20)
        self.assertAlmostEqual(sum(c["area_m2"] for c in clusters), 31.2, delta=0.3)
        by = {c["path"].rsplit("/", 1)[-1]: c for c in clusters}
        # the four named solids of the plan: two building hulls on the upper floor and in the east underground, the main-zone stairs, the scaffolding
        # traps (all layer 18, visible to Arena's own mask); the rest is nine of the cubes (layer 29) and tactile paving strips
        self.assertAlmostEqual(by["BUILDING_Hall"]["area_m2"], 9.76, delta=0.1)
        self.assertAlmostEqual(by["BUILDING_Underground"]["area_m2"], 7.44, delta=0.1)
        self.assertAlmostEqual(by["Train_mainzone_stairs"]["area_m2"], 5.16, delta=0.1)
        self.assertAlmostEqual(by["Scaffolding_Trap"]["area_m2"] + by["Scaffolding_Trap (1)"]["area_m2"], 3.2, delta=0.1)
        for name in ("BUILDING_Hall", "BUILDING_Underground", "Train_mainzone_stairs", "Scaffolding_Trap"):
            self.assertEqual(set(by[name]["layers"]), {18}, name)
        cubes = [c for c in clusters if c["layers"] == {29: 1}]
        self.assertEqual(len(cubes), 9)
        self.assertAlmostEqual(sum(c["area_m2"] for c in cubes), 3.08, delta=0.1)
        # Arena's own mask alone (no cube): 11 instances, 28.2 m2
        mask_only = oracle("arena_mask")["clusters_arena_agent"]
        self.assertEqual(len(mask_only), 11)
        self.assertAlmostEqual(sum(c["area_m2"] for c in mask_only), 28.16, delta=0.2)

    def test_the_routes_of_the_port_model_equal_those_on_arenas_own_mesh(self):
        rep = oracle("decided")
        port = route_lengths(rep, ROUTES)
        arena = route_lengths(rep, ROUTES, passable_everywhere=True)
        self.assertTrue(all(v is not None for v in port.values()), port)
        for key in port:
            self.assertLessEqual(port[key] - arena[key], 4.0, key)
            self.assertGreaterEqual(port[key], arena[key] - 0.01, key)
        # R6: no literal exit coordinate; the bar is 3.5 x the straight line + 10 m (the east pocket to the north ground floor goes around the hall:
        # 186.6 m on Arena's own mesh too, 63 m in a straight line)
        points = anchors()
        for key, length in port.items():
            a, b = key.split(">")
            straight = math.dist(points[a], points[b])
            self.assertLessEqual(length, 3.5 * straight + 10.0, f"{key}: {length} m for a straight line of {straight:.1f} m")
        self.assertEqual(port["Usec_house_(8)>Bear_house_(8)"], 172.4)
        self.assertEqual(arena["Usec_house_(8)>Bear_house_(8)"], 172.4)
        self.assertEqual(port[f"{EXIT_EAST}>{EXIT_WEST}"], 169.8)
        self.assertEqual(arena[f"{EXIT_EAST}>{EXIT_WEST}"], 169.4)
        self.assertEqual(port[f"{EXIT_EAST}>{ROW}core-05"], 186.6)

    def test_the_barbed_wire_volumes_hold_no_arena_floor(self):
        # the six NavMeshModifierVolumes (area 1, not walkable; PackageLayerAuditTests) sit at y 5.0..5.4 over a parked train's roof: not one sample of
        # Arena's mesh lies inside any of them, so the bake's carving changes nothing on the walkable surface the oracle compares
        rep = oracle("decided")
        pts = rep["_pts"]
        scene = colliders().scenes[TEAMFIGHT]
        n = 0
        for key, o in scene.objects.items():
            for c in o.get("components", []):
                if c["type"] != "NavMeshModifierVolume":
                    continue
                n += 1
                world = scene.world(key)
                centre = (world @ np.array([*c["center"], 1.0]))[:3]
                self.assertTrue(40.0 < centre[0] < 55.0 and 24.0 < centre[2] < 28.0 and 4.9 < centre[1] < 5.5, centre)
                local = (np.linalg.inv(world) @ np.c_[pts, np.ones(len(pts))].T).T[:, :3]
                self.assertEqual(int((np.abs(local - np.array(c["center"])) <= np.array(c["size"]) / 2).all(axis=1).sum()), 0)
        self.assertEqual(n, 6)


# ---------------------------------------------------------------------------------------------------------------------
# 5. the region model: the port bake over the whole decided box
# ---------------------------------------------------------------------------------------------------------------------
# What the leak question needs is not "is Arena's footprint passable" (OracleTests) but "where could the port's agent stand in the whole bake box, which
# of it is connected, and what lies beyond Arena's footprint": a standing point is the top of every upward floor run of walk_model's column grid
# (cell 0.1 m, y step 0.1 m, triangles bisected to 1 m), blocked when its body (r 0.2 after the 0.1 m slack, from +0.53 to +1.7) meets a solid,
# connected to a 4-neighbour at |dy| <= 0.45. An approximation of Recast (no region merging, no simplification; the NavMeshModifierVolumes are not
# modelled, which makes it the more pessimistic model on the train roof); calibrated against the real bakes in docs/progress/airpit-release.md.
# About 55 s and 2 GB per model.
AGENT_RADIUS, AGENT_SLACK, AGENT_HEIGHT, FLOOR_MARGIN, SPLIT = 0.30, 0.10, 1.70, 0.15, 1.0


def _components(n, u, v):
    """Union-find by min-label propagation with pointer jumping (no scipy): the component index of every node."""
    label = np.arange(n, dtype=np.int64)
    for _ in range(20000):                 # runs to convergence (314 passes on this model; a cap of 300 left one connected piece split in two)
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


class RegionModel:
    """The port bake's walkable standing points over the decided xz box up to `ytop`, with the decided bake sources (door rows, layers, kept cubes)."""

    def __init__(self, ytop, layers=None, keep=True):
        import walk_model as wm
        self.wm = wm
        self.agent = wm.AgentParams(AGENT_RADIUS, AGENT_HEIGHT, 0.38, 48.0)
        cset = colliders()
        mask = decided_marks(cset, layers=NAVMESH_BAKE_LAYERS if layers is None else layers, keep=keep)
        pc.mark_barriers(cset, [])
        x0, x1, y0, _y1, z0, z1 = BAKE_BOUNDS[0], BAKE_BOUNDS[1], BAKE_BOUNDS[2], BAKE_BOUNDS[3], BAKE_BOUNDS[4], BAKE_BOUNDS[5]
        self.ytop = ytop
        self.grid = g = wm.make_grid(x0 - 1.5, x1 + 1.5, z0 - 1.5, z1 + 1.5, y0, ytop + AGENT_HEIGHT, 0.1, 0.1)
        tris, owner = nd._sources(cset, mask, nd.Config(cell=0.1, split_edge=SPLIT), g)
        keep_t = (tris[:, :, 1].max(axis=1) >= y0 - 0.4) & (tris[:, :, 1].min(axis=1) <= ytop + AGENT_HEIGHT + 0.1)
        self.solid, self.floor, _n = wm.build_occupancy(tris[keep_t], owner[keep_t], g, self.agent)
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
        self.inbox = (self.x >= x0) & (self.x <= x1) & (self.z >= z0) & (self.z <= z1) & (self.y <= ytop) & (self.y >= y0)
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

    def components(self):
        u, v = self.edges
        keep = self.ok[u] & self.ok[v]
        lab = _components(len(self.y), u[keep], v[keep])
        comp = np.full(len(self.y), -1, dtype=np.int64)
        idx = np.nonzero(self.ok)[0]
        uniq, inv, counts = np.unique(lab[idx], return_inverse=True, return_counts=True)
        order = np.argsort(-counts, kind="stable")
        rank = np.empty(len(uniq), dtype=np.int64)
        rank[order] = np.arange(len(uniq))
        comp[idx] = rank[inv]
        return comp, counts[order]

    def node_near(self, x, y, z, rad=1.0, dy=1.5):
        sel = np.nonzero(self.inbox & (np.abs(self.x - x) <= rad) & (np.abs(self.z - z) <= rad) & (np.abs(self.y - y) <= dy))[0]
        if not len(sel):
            return -1
        d = np.hypot(self.x[sel] - x, self.z[sel] - z) + 0.2 * np.abs(self.y[sel] - y)
        return int(sel[np.argmin(d)])


def region_model(ytop, no_cubes=False):
    key = ("region", ytop, no_cubes)
    if key not in _CACHE:
        _CACHE[key] = RegionModel(ytop, layers=ARENA_LAYERS if no_cubes else None, keep=not no_cubes)
        _CACHE[("components",) + key[1:]] = _CACHE[key].components()
    return _CACHE[key], _CACHE[("components",) + key[1:]]


class Footprint:
    """Arena's walkable samples (0.2 m lattice) rasterised and grown by 1.4 m: what lies outside it is port-only standing room."""
    X0, Z0, STEP, NX, NZ, GROW = -90.0, -60.0, 0.2, 950, 650, 7

    def __init__(self):
        mesh, _meta = arena_mesh()
        pts, _polys, _labels = nd.arena_samples(mesh, nd.Config())
        grid = np.zeros((self.NZ, self.NX), dtype=bool)
        grid[((pts[:, 2] - self.Z0) / self.STEP).astype(int), ((pts[:, 0] - self.X0) / self.STEP).astype(int)] = True
        out = grid.copy()
        for dz in range(-self.GROW, self.GROW + 1):
            for dx in range(-self.GROW, self.GROW + 1):
                if dx * dx + dz * dz <= self.GROW * self.GROW:
                    out |= np.roll(np.roll(grid, dz, 0), dx, 1)
        self.grown = out

    def holds(self, x, z):
        return self.grown[((z - self.Z0) / self.STEP).astype(int), ((x - self.X0) / self.STEP).astype(int)]


def footprint():
    if "footprint" not in _CACHE:
        _CACHE["footprint"] = Footprint()
    return _CACHE["footprint"]


def clusters(rm, sel):
    """Connected groups (0.5 m cells, 0.6 m levels, 26-neighbourhood) of the selected standing points: [(m2, (x0, x1, y0, y1, z0, z1))], largest first."""
    idx = np.nonzero(sel)[0]
    cells: dict = {}
    for n, key in enumerate(zip(np.floor(rm.x[idx] / 0.5).astype(int), np.floor(rm.z[idx] / 0.5).astype(int), np.floor(rm.y[idx] / 0.6).astype(int))):
        cells.setdefault(key, []).append(n)
    parent = {k: k for k in cells}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for (a, b, c) in list(cells):
        for da in (-1, 0, 1):
            for db in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if (a + da, b + db, c + dc) in cells:
                        parent[find((a + da, b + db, c + dc))] = find((a, b, c))
    groups: dict = {}
    for k, ns in cells.items():
        groups.setdefault(find(k), []).extend(ns)
    out = []
    for g in sorted(groups.values(), key=lambda g: -len(g)):
        ii = idx[g]
        out.append((len(g) * 0.01, (float(rm.x[ii].min()), float(rm.x[ii].max()), float(rm.y[ii].min()), float(rm.y[ii].max()),
                                    float(rm.z[ii].min()), float(rm.z[ii].max()))))
    return out


@unittest.skipUnless(HAVE_ARENA and HAVE_PACKAGE, "the installed Arena 0.6.2 or the extracted package is not available")
class RegionModelTests(unittest.TestCase):
    """The port bake over the whole decided box (about 55 s and 2 GB for each model, cached for the tests of this class)."""

    @classmethod
    def setUpClass(cls):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")

    def anchor_components(self, rm, comp):
        return {name: int(comp[rm.node_near(*p)]) for name, p in anchors().items()}

    def test_the_station_is_one_component_and_every_anchor_is_in_it(self):
        rm, (comp, counts) = region_model(BAKE_BOUNDS[3])
        # the standing points of every level (tables, train tops and stair treads count: Arena's 4,143.7 m2 are xz area of one surface): 4,669 m2
        self.assertAlmostEqual(counts[0] * 0.01, 4669.4, delta=1.0)
        main = comp == 0
        self.assertAlmostEqual(float(rm.y[main].min()), -0.65, delta=0.06)
        self.assertAlmostEqual(float(rm.y[main].max()), 7.15, delta=0.06)
        # the extent is Arena's own plus 0.2 to 1.1 m (the west pocket's back wall at x -67.7 against Arena's -66.6)
        self.assertGreaterEqual(float(rm.x[main].min()), -67.8)
        self.assertLessEqual(float(rm.x[main].max()), 81.6)
        self.assertGreaterEqual(float(rm.z[main].min()), -35.6)
        self.assertLessEqual(float(rm.z[main].max()), 34.3)
        # every marker, row, exit and the capture point's nearest floor lie in the main component (the capture point stands 5.4 m off the floor: the
        # node search takes the nearest standing point within 1 m, which exists for the other 44 only)
        points = anchors()
        points.pop("capture")
        got = {name: int(comp[rm.node_near(*p)]) for name, p in points.items()}
        self.assertEqual({n: c for n, c in got.items() if c != 0}, {})

    def test_the_main_component_has_only_a_little_standing_room_beyond_arenas_footprint(self):
        rm, (comp, _counts) = region_model(BAKE_BOUNDS[3])
        out = (comp == 0) & ~footprint().holds(rm.x, rm.z)
        found = clusters(rm, out)
        self.assertAlmostEqual(float(out.sum()) * 0.01, 24.2, delta=1.5)
        # (a) 15.2 m2 at y 1.35 on the platform floor beside a parked train, x 3.8..11.5, z 13.7..15.6; (b) 8.7 m2 along the west pocket's back wall,
        # x -67.7..-66.7, z -11.2..2.9 (Arena's mesh stops 1.1 m short of the wall); the two other pieces are 0.2 and 0.1 m2
        self.assertEqual(len(found), 4)
        self.assertAlmostEqual(found[0][0], 15.2, delta=1.0)
        self.assertTrue(3.5 <= found[0][1][0] and found[0][1][1] <= 11.7 and 13.5 <= found[0][1][4] and found[0][1][5] <= 15.8, found[0])
        self.assertAlmostEqual(found[1][0], 8.7, delta=0.6)
        self.assertTrue(found[1][1][1] <= -66.5 and -11.5 <= found[1][1][4] and found[1][1][5] <= 3.2, found[1])
        for area, _box in found[2:]:
            self.assertLess(area, 0.5)

    def test_the_bake_sources_beyond_the_footprint_stay_islands_the_cubes_and_the_walls_cut_them_off(self):
        # OO/Platform (x -27..57, z 12..38), BUILDING_Platform, OO/BACKGROUND, INDOOR_TRAINS_NEW and OUTDOOR_BACKGROUND stand inside the box; none of
        # their standing room connects to the play space: the components next to the main one are roofs, train tops and the track bed, 727, 514, 432,
        # 385, 368 and 308 m2, and no anchor is in any of them. The largest piece wholly beyond the footprint is 432 m2 at x 52.2..86, y 1.35..3.55,
        # z 7.2..29.4 (the track bed and the platform's east end).
        rm, (comp, counts) = region_model(BAKE_BOUNDS[3])
        self.assertEqual([round(counts[k] * 0.01, 0) for k in range(1, 7)], [727.0, 514.0, 432.0, 385.0, 368.0, 308.0])
        self.assertGreater(len(counts), 800)                                       # many small islands: tables, train tops, scaffolding
        beyond = [k for k in range(1, 12) if float(footprint().holds(rm.x[comp == k], rm.z[comp == k]).mean()) < 0.05]
        self.assertEqual(beyond[0], 3)
        self.assertEqual(max(beyond, key=lambda k: counts[k]), 3)                  # the other pieces wholly beyond the footprint (8th and 10th in size) are smaller
        sel = comp == 3
        self.assertAlmostEqual(float(rm.x[sel].min()), 52.2, delta=0.2)
        self.assertAlmostEqual(float(rm.x[sel].max()), 86.0, delta=0.2)
        self.assertGreaterEqual(float(rm.z[sel].min()), 7.0)
        points = anchors()
        points.pop("capture")
        self.assertEqual([n for n, p in points.items() if comp[rm.node_near(*p)] != 0], [])

    def test_without_the_cubes_a_train_roof_joins_the_station_and_the_cubes_cut_it_off(self):
        # Run D's region version: the 140 cubes are what stops a climb onto the roof of the parked train at x 32..59, z 24..27: without them 13.7 m2
        # at y 3.95..4.35, x 45.9..51.6, z 24.1..27.0 belong to the main component (reached over two low barricades, y 4.1 and 4.2); with them it is
        # an island. The six barbed-wire NavMeshModifierVolumes of the real bake (not in this model) stand on exactly that roof as well.
        with_cubes, (comp_with, _c1) = region_model(BAKE_BOUNDS[3])
        without, (comp_without, counts_without) = region_model(BAKE_BOUNDS[3], no_cubes=True)
        self.assertAlmostEqual(counts_without[0] * 0.01, 4684.9, delta=1.0)
        leak = (comp_without == 0) & ~footprint().holds(without.x, without.z)
        found = clusters(without, leak)
        roof = [f for f in found if f[1][0] > 45.0 and f[1][4] > 24.0]
        self.assertEqual(len(roof), 1)
        self.assertAlmostEqual(roof[0][0], 13.7, delta=1.0)
        self.assertAlmostEqual(roof[0][1][2], 3.95, delta=0.1)
        self.assertAlmostEqual(roof[0][1][3], 4.35, delta=0.1)
        out_with = (comp_with == 0) & ~footprint().holds(with_cubes.x, with_cubes.z)
        self.assertEqual([f for f in clusters(with_cubes, out_with) if f[1][0] > 45.0 and f[1][4] > 24.0], [])
        self.assertAlmostEqual(float(leak.sum()) * 0.01, 22.7, delta=1.5)

    def test_the_y_ceiling_does_not_change_the_walkable_surface(self):
        # the open question of the plan: ymax 9 or 8. The main component is the same 4,669.4 m2 at a ceiling of 8, 9 and 14 (and 10: 4,669.4 in the
        # exploration), the anchors are in it each time; a lower ceiling only drops small islands (870 against about 932 against 1,020 components; the exact counts are re-read after the labelling fix) and
        # would hide a ceiling at 8.5 over the 7.15 floor, so 9 stays.
        counts_by = {}
        for ytop in (8.0, float(BAKE_BOUNDS[3]), 14.0):
            rm, (comp, counts) = region_model(ytop)
            self.assertAlmostEqual(counts[0] * 0.01, 4669.4, delta=1.0, msg=str(ytop))
            points = anchors()
            points.pop("capture")
            self.assertEqual([n for n, p in points.items() if comp[rm.node_near(*p)] != 0], [], str(ytop))
            counts_by[ytop] = len(counts)
        self.assertLess(counts_by[8.0], counts_by[float(BAKE_BOUNDS[3])])
        self.assertLess(counts_by[float(BAKE_BOUNDS[3])], counts_by[14.0])


if __name__ == "__main__":
    unittest.main()
