"""Railway Station data contract (docs/PLAN-RAILWAYSTATION.md item 7, 2026-11-28): tools/maps/railwaystation.bots.json, .exits.json, .modes.json and .ai.json
against each other, against Arena's own NavMesh and against the port's colliders. Railway Station ("Skybridge") is promoted with release 1.0.0 (umbrella S3; built on 2026-11-28): nothing here reads the
descriptor mirror, the registry or a built bundle (spawn_coverage.py and test_spawn_layout_rules on the BUILT mesh are plan item 22).

Three layers, as in test_yard_spawns.py:

1. Data only (the repository): the sidecars have the shape the released maps' have and the generator turns them into the base.json fields; the four player rows
   are four of the 20 pocket markers of railwaystation.modes.json, the 18 bot rows are Arena's AI core points and born points (a stated rule, checked both ways);
   nothing stands inside a team box; each pocket holds one exit (rule R3) that keeps 2.5 m to every row; the pocket split passes at the pinned ratio (10.37, the
   default rule) and the capture point is the light centroid, shipped as extracted.
2. Arena's NavMesh (the installed Arena 0.6.2, level154's NavMeshData = ``sharedassets154.assets`` path 2, identity placement, 80 tiles, 950 polygons, 2 components):
   all 20 markers, all 9 core points, all 29 born points and all 38 patrol points lie on the 4,143.75 m2 main component; every row and exit stands on it with the
   documented clearance; the capture point does NOT (it hangs between the two floors: leftover data, decisions.md item 12).
3. The port's colliders (the ignored package work/extract/railwaystation-native-v2 through tools/validate/spawn_placement_probe.py, the offline stand-in for
   SpawnPlacementRepairs.IsValid) and, with the installed Arena, the production checker tools/validate/spawn_coverage.py --check on Arena's mesh: every marker, row,
   core point and born point stands on a floor and passes, nothing solid stands in a 0.6 m column above a row between floor + 0.3 and floor + 2.0, the exit boxes hold
   no solid, and the gate rule R5 holds.

Rules (the numbers are what the committed layout measures, with a small margin):

* R1: ids are unique, no id contains tdm-v1 (ArenaMode's own prefix), every Bot row is in BotZone_Main with radius 25 and the categories Bot and BotPmc. Railway
  Station has no ArenaMode donor row (it is in spawn_coverage.PENDING_DONOR_MAPS). The layout is the first one: later changes are appended-only, the literal pin of
  the first rows is ``FIRST_ROWS`` below.
* R5 (the appended-row rules of the released maps, the tool's defaults): a Bot row keeps 2.5 m to a gate's swept footprint, 1.5 m outside both spawn bounds, 5 m to every
  Player row, 7 m to every other Bot row and 1.35 m of border clearance in Arena's mesh (after a nudge of at most 2.0 m).
* R3: every pocket holds exactly one exit whose centre lies inside the pocket's initial spawn bound (the whole 4 x 4 m box inside as well), every Player and Bot row
  keeps 2.5 m to the box EDGE, there is floor under the centre and no solid stands in the box between floor + 0.3 and floor + 2.5 m.
* R6: no literal exit coordinates except the two pinned in ``EXIT_POSITIONS`` (a host nudge then changes them here, in the sidecar and in the descriptor together).
"""
import importlib.util
import json
import math
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "extract"))

WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR") or REPO / "work")
MAPS_DIR = Path(os.environ.get("ARENAMAPPORT_MAPS_DIR") or REPO / "tools" / "maps")
ARENA_DATA = Path(os.environ.get("ARENAMAPPORT_ARENA_DATA")
                  or "D:/Battlestate Games/Escape from Tarkov Arena/EscapeFromTarkovArena_Data")
PACKAGE = WORK / "extract" / "railwaystation-native-v2"

spec = importlib.util.spec_from_file_location("make_base_json", REPO / "tools/server/make_base_json.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

import extract_mode_objects as M  # noqa: E402

NAVMESH = ("sharedassets154.assets", 2)
KEY = "arena_railwaystation"
# Player row id suffix -> (sides, name, pocket marker). East pocket = the 'Usec house' markers ("south"), west pocket = the 'Bear house' markers ("north").
PLAYER_MARKERS = {
    "all": (["All"], "SpawnPoint_Player_All", "Usec house (10)"),
    "usec": (["Usec"], "SpawnPoint_Player_Usec", "Usec house (9)"),
    "bear": (["Bear"], "SpawnPoint_Player_Bear", "Bear house (7)"),
    "north-all": (["All"], "SpawnPoint_Player_North_All", "Bear house (9)"),
}
BOT_CORE_POINTS = {f"core-{n:02d}": n for n in range(1, 10)}
BOT_BORN_POINTS = {f"born-{n:02d}": n for n in (4, 7, 10, 16, 17, 19, 21, 22, 24)}
NATIVE_SUFFIXES = list(BOT_CORE_POINTS) + list(BOT_BORN_POINTS)
# Rows that kept less than 1.35 m of border clearance on their point moved onto open floor by the tool's largest allowed move (2.0 m); the others stand on their point.
MOVED_FROM_POINT = ("core-06", "born-04", "born-07", "born-10", "born-16", "born-17", "born-19", "born-21", "born-22", "born-24")
NUDGE_MAX = 2.0
# R1: the first layout, in file order (id suffix, position). A frozen record: rows are appended-only from here (docs/progress/railwaystation-release.md).
FIRST_ROWS = [("core-01", [-44.53, 0.55, 0.7]), ("core-02", [-42.04, 1.43, 12.9]), ("core-03", [-18.65, 1.47, 21.92]),
              ("core-04", [-0.9, 1.43, 30.44]), ("core-05", [30.53, 1.43, 30.46]), ("core-06", [45.58, 1.5, 13.15]),
              ("core-07", [63.23, -0.52, -5.73]), ("core-08", [13.57, 6.02, -25.72]), ("core-09", [-9.6, 6.01, -16.15]),
              ("born-04", [-36.79, 1.43, 18.65]), ("born-07", [-30.83, 1.43, 8.61]), ("born-10", [41.44, 6.01, -30.36]),
              ("born-16", [48.36, 1.43, 20.75]), ("born-17", [36.4, 1.43, 9.78]), ("born-19", [-7.38, 1.43, 9.76]),
              ("born-21", [-23.22, 1.43, 31.03]), ("born-22", [-14.96, 1.43, 31.43]), ("born-24", [18.19, 1.43, 31.08])]
EXIT_POSITIONS = {"Skybridge West Gate": [-57.0, 0.55, -2.5], "Skybridge East Gate": [78.5, -0.53, -10.5]}
EXIT_POCKETS = {"Skybridge West Gate": "SPAWN_BOUND_FIGHTER (1)", "Skybridge East Gate": "SPAWN_BOUND_FIGHTER"}
# The four sliding gates (package DesignStuff DOORS/<path>), west pocket (1) and (2), east pocket (3) and (4); Arena's mesh was baked with them open.
GATE_PATHS = [f"DOORS/Sliding_Doors ({n})" for n in (1, 2, 3, 4)]
GATE_MIN, BOUND_MIN, PLAYER_ROW_MIN, ROW_GAP_MIN = 2.5, 1.5, 5.0, 7.0
MIN_PLAYER_CLEARANCE = 2.5         # border clearance in Arena's mesh (measured: 2.64 m and more)
MIN_BOT_CLEARANCE = 1.35           # the Iceberg bar; the committed rows keep 2.05 m or more
MIN_EXIT_ROW_EDGE = 2.5            # R3: metres between an exit box edge and any Player or Bot row
EXIT_HALF_WIDTH = 2.0              # boxes are 4 x 3 x 4 m with rotation 0
MIN_EXIT_FLOOR_SHARE = 0.95        # share of a 0.5 m lattice under the box that has NavMesh (measured: 100 % under both)
# The bake bounds: read from the sidecar's `bake_bounds` (PLAN-RAILWAYSTATION item 9 wrote the decisions.md item 11 start values; test_railwaystation_bake_inputs.py
# pins the numbers and the oracle that kept them): the rows lie inside them
BAKE_BOUNDS = tuple(float(v) for v in json.loads((MAPS_DIR / "railwaystation.json").read_text(encoding="utf-8"))["bake_bounds"])
# Arena's NavMeshSurface volume (x -85.0..88.55, z -60.65..65.2): the AI points and rows lie inside it
PLAY_AREA = {"x": (-85.0, 88.6), "z": (-60.7, 65.2)}
# Mine points that lie off Arena's mesh (4 of 85 within 1.5 m of the surface; the survey counted 5 beyond 4 m, a different radius)
OFF_MESH_MINES = (("AMinePlace_106", (-6.8007, 6.0131, -32.69)), ("AMinePlace_172", (19.2228, 6.0131, -22.7694)),
                  ("AMinePlace_186", (11.8133, 1.4281, 29.4)), ("AMinePlace_40", (-20.0456, 1.4281, 12.11)))
# Born points that stand inside a pocket's spawn bound (8 of 29: no Bot row candidates)
POCKET_BORN_POINTS = ("p1", "p1 (1)", "p1 (2)", "p1 (12)", "p1 (13)", "p1 (14)", "p1 (15)", "p1 (27)")


def load(name):
    return json.loads((MAPS_DIR / name).read_text(encoding="utf-8"))


def xz(point):
    return (point[0], point[2])


def box_edge_distance(point, exit_point):
    """Horizontal distance from a point to the EDGE of an exit box (4 x 4 m footprint, rotation 0); 0 inside the footprint."""
    return math.hypot(max(abs(point[0] - exit_point["position"][0]) - EXIT_HALF_WIDTH, 0.0),
                      max(abs(point[2] - exit_point["position"][2]) - EXIT_HALF_WIDTH, 0.0))


def horizontal_margin(bound, position):
    """How far a point lies inside a spawn bound's footprint (x / z only; the bounds are 5.6 m tall)."""
    return M.box_margin(bound, (position[0], bound["center"][1], position[2]))


def exit_pocket(exit_point, bounds):
    """The spawn bounds whose footprint holds the exit's centre (R3: exactly one per exit)."""
    return [name for name, bound in bounds.items() if horizontal_margin(bound, exit_point["position"]) >= 0.0]


def born_name(number):
    return "p1" if number == 0 else f"p1 ({number})"


class SidecarData:
    """The tracked Railway Station sidecars, loaded once per test class."""

    @classmethod
    def load_data(cls):
        cls.bots, cls.exits, cls.map = load("railwaystation.bots.json"), load("railwaystation.exits.json"), load("railwaystation.json")
        cls.modes, cls.ai = load("railwaystation.modes.json"), load("railwaystation.ai.json")
        cls.players, cls.bot_points = cls.bots["player_spawns"], cls.bots["bot_spawns"]
        cls.markers = {m["name"]: m for side in cls.modes["spawn_markers"].values() for m in side}
        cls.bounds = {b["name"]: b for b in cls.modes["spawn_bounds"]}
        cls.core = {c["id"]: c["position"] for c in cls.ai["core_points"]}
        cls.born = {b["name"]: b["position"] for b in cls.ai["born_points"]}


class RailwayStationSidecarTests(SidecarData, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.load_data()

    # ------------------------------------------------------------------ modes: the pocket split and the capture point
    def test_the_pocket_rule_passes_at_ratio_10_37_and_there_are_twenty_markers(self):
        data = self.modes
        self.assertEqual(data["map_key"], KEY)
        self.assertEqual(data["counts"], {"capture_zones": 1, "spawn_bounds": 2, "spawn_markers_north": 10, "spawn_markers_south": 10})
        self.assertEqual(data["side_rule"]["method"], "pocket_split")          # the default rule: no SideBoundRule, no TeamBoundRule
        self.assertNotIn(KEY, M.SIDE_BOUND_RULES)
        self.assertNotIn(KEY, M.TEAM_BOUND_RULES)
        points = [(m["position"][0], m["position"][2]) for side in data["spawn_markers"].values() for m in side]
        self.assertEqual(len(points), 20)
        pockets = M.split_pockets(points)
        self.assertIsNotNone(pockets)
        _a, _b, cut, spread = pockets
        ratio = cut / spread
        self.assertAlmostEqual(cut, 128.2706, places=3)
        self.assertAlmostEqual(spread, 12.373, places=3)
        self.assertAlmostEqual(ratio, 10.37, delta=0.01)
        self.assertGreater(ratio, 3.0 * M.POCKET_SEPARATION)       # nowhere near the limit (Autoservice passed at 2.12 and needed a rule)
        record = data["side_rule"]
        self.assertEqual((record["cut_distance"], record["pocket_spread"]), (round(cut, 4), round(spread, 4)))
        self.assertEqual({k: v["markers"] for k, v in record["pockets"].items()}, {"north": 10, "south": 10})

    def test_the_pockets_are_the_two_fighter_bounds_ten_markers_each_all_inside(self):
        bounds = {b["side"]: b for b in self.modes["spawn_bounds"]}
        self.assertEqual({k: b["name"] for k, b in bounds.items()}, {"north": "SPAWN_BOUND_FIGHTER (1)", "south": "SPAWN_BOUND_FIGHTER"})
        self.assertEqual(bounds["north"]["center"], [-58.396, 2.4817, -3.9713])         # the WEST pocket ("north" = the larger mean z)
        self.assertEqual(bounds["south"]["center"], [76.0205, 0.8517, -7.3035])         # the EAST pocket, yaw 90
        for side, stem in (("south", "Usec house"), ("north", "Bear house")):
            own, other = bounds[side], bounds["north" if side == "south" else "south"]
            self.assertEqual({m["stem"] for m in self.modes["spawn_markers"][side]}, {stem})
            for marker in self.modes["spawn_markers"][side]:
                with self.subTest(marker=marker["name"]):
                    self.assertGreaterEqual(M.box_margin(own, marker["position"]), 0.0)
                    self.assertLess(M.box_margin(other, marker["position"]), -100.0)
        self.assertEqual(sorted(m["index"] for s in self.modes["spawn_markers"].values() for m in s), sorted([5, 6, 7, 8, 9, 10, 11, 12, 13, 14] * 2))

    def test_the_capture_point_is_the_light_centroid_shipped_as_extracted(self):
        capture = self.modes["capture_point"]
        self.assertEqual(capture["method"], "capture_point_light_centroid")
        self.assertEqual(capture["position"], [9.074, 3.6162, -1.7198])
        self.assertEqual(len(capture["lights"]), 2)
        lights = [light["position"] for light in capture["lights"]]
        for axis in range(3):
            self.assertAlmostEqual(sum(light[axis] for light in lights) / 2.0, capture["position"][axis], places=3)
        # one light per floor, 43.8 m apart: the centroid hangs between the floors (decisions.md item 12: leftover data, never fixed by hand)
        self.assertAlmostEqual(math.dist(lights[0], lights[1]), 43.76, delta=0.05)
        self.assertEqual([z["path"] for z in self.modes["capture_zones"]], ["Capture_Zone"])
        self.assertAlmostEqual(self.modes["capture_zones"][0]["distance_to_capture_point"], 22.76, delta=0.02)

    # ------------------------------------------------------------------ shape
    def test_counts_and_ids(self):
        self.assertEqual((len(self.players), len(self.bot_points)), (4, 18))
        self.assertEqual((len(self.bots["waves"]), len(self.bots["boss_waves"]), len(self.exits["exits"])), (5, 4, 2))
        self.assertEqual((self.bots["zone"], self.bots["max_bots"]), ("BotZone_Main", 8))
        ids = [p["id"] for p in self.players + self.bot_points]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([p["id"] for p in self.players], [f"{KEY}-player-{s}" for s in PLAYER_MARKERS])
        self.assertEqual([p["id"] for p in self.bot_points], [f"{KEY}-bot-{s}" for s in NATIVE_SUFFIXES])
        self.assertFalse([i for i in ids if "tdm-v1" in i])          # ArenaMode's own ids are never reused
        self.assertEqual(self.map["infiltration_name"], "ArenaRailwayStation")

    def test_the_first_layout_is_the_committed_one(self):
        """R1, the literal point of this pin: the 18 Bot rows as decided on 2026-11-28 (appended-only from here)."""
        self.assertEqual([s for s, _ in FIRST_ROWS], NATIVE_SUFFIXES)
        self.assertEqual(self.bot_points,
                         [{"id": f"{KEY}-bot-{s}", "position": pos, "radius": 25, "categories": ["Bot", "BotPmc"]} for s, pos in FIRST_ROWS])

    def test_schema_matches_the_released_maps(self):
        equator = load("equator.bots.json")
        bay5_exits = load("bay5.exits.json")
        self.assertEqual(set(self.bots), set(equator))
        self.assertEqual({k for p in self.players for k in p}, {k for p in equator["player_spawns"] for k in p})
        self.assertLessEqual({k for p in self.bot_points for k in p}, {k for p in equator["bot_spawns"] for k in p})
        self.assertEqual(set(self.bots["waves"][0]), set(equator["waves"][0]))
        self.assertEqual(set(self.bots["boss_waves"][0]), set(equator["boss_waves"][0]))
        self.assertEqual(set(self.exits), {"_comment", "exits"})
        self.assertEqual(set(self.exits["exits"][0]), set(bay5_exits["exits"][0]))
        self.assertIn("2026-11-28", self.bots["_comment"])
        self.assertIn("2026-11-28", self.exits["_comment"])

    def test_waves_and_pmc_squads_are_the_released_maps(self):
        for key in ("waves", "boss_waves"):
            for other in ("airpit", "bowl", "iceberg", "autoservice", "yard"):
                self.assertEqual(self.bots[key], load(f"{other}.bots.json")[key], other)
        self.assertEqual(sorted(w["boss_name"] for w in self.bots["boss_waves"]), ["pmcBEAR", "pmcBEAR", "pmcUSEC", "pmcUSEC"])
        for wave in self.bots["boss_waves"]:
            self.assertEqual((wave["boss_zone"], wave["escort_type"]), (self.bots["zone"], wave["boss_name"]))

    def test_the_generator_turns_the_sidecars_into_the_base_json_fields(self):
        base = {}
        generator.apply_bots(base, self.map, self.bots)
        generator.apply_boss_waves(base, self.bots)
        generator.apply_exits(base, self.map, self.exits)
        self.assertEqual(set(base), {"SpawnPointParams", "waves", "OpenZones", "BotMax", "OfflineOldSpawn", "OfflineNewSpawn",
                                     "BossLocationSpawn", "exits"})
        self.assertEqual((len(base["SpawnPointParams"]), len(base["waves"]), len(base["BossLocationSpawn"]), len(base["exits"])),
                         (22, 5, 4, 2))
        self.assertEqual((base["BotMax"], base["OpenZones"]), (8, "BotZone_Main"))
        for point in base["SpawnPointParams"]:
            if "Player" in point["Categories"]:
                self.assertEqual(point["Infiltration"], self.map["infiltration_name"])
                self.assertEqual(point["BotZoneName"], "")
            else:
                self.assertEqual((point["BotZoneName"], point["Infiltration"]), ("BotZone_Main", ""))
                self.assertIn("BotPmc", point["Categories"])
        for exit_point in base["exits"]:
            self.assertEqual(exit_point["EntryPoints"], self.map["infiltration_name"])

    def test_row_values_follow_the_released_conventions(self):
        for point in self.players + self.bot_points:
            self.assertTrue(all(math.isfinite(v) for v in point["position"]), point["id"])
        for point in self.bot_points:
            self.assertEqual((set(point["categories"]), point["radius"]), ({"Bot", "BotPmc"}, 25))
        for point in self.players:
            self.assertEqual(point["radius"], 5)
        for exit_point in self.exits["exits"]:
            self.assertEqual(exit_point["box_size"], [4.0, 3.0, 4.0])
            self.assertEqual((exit_point["type"], exit_point["chance"], exit_point["exfiltration_time"], exit_point["rotation"]),
                             ("Individual", 100, 8, 0.0))
        self.assertEqual({e["name"]: e["position"] for e in self.exits["exits"]}, EXIT_POSITIONS)
        self.assertEqual([e["name"] for e in self.exits["exits"]], ["Skybridge West Gate", "Skybridge East Gate"])

    # ------------------------------------------------------------------ player rows
    def test_player_rows_are_the_world_positions_of_four_pocket_markers(self):
        by_id = {p["id"]: p for p in self.players}
        for suffix, (sides, name, marker_name) in PLAYER_MARKERS.items():
            row, marker = by_id[f"{KEY}-player-{suffix}"], self.markers[marker_name]
            with self.subTest(row=suffix):
                self.assertEqual((row["sides"], row["name"]), (sides, name))
                self.assertEqual(row["position"], [round(v, 2) for v in marker["position"]])
                self.assertEqual(row["rotation"], round(marker["yaw"], 1))

    def test_usec_and_all_start_in_the_east_pocket_bear_and_all_in_the_west_one(self):
        for row in self.players:
            east = row["position"][0] > 0.0
            bound = self.bounds["SPAWN_BOUND_FIGHTER" if east else "SPAWN_BOUND_FIGHTER (1)"]
            self.assertGreaterEqual(horizontal_margin(bound, row["position"]), 1.5, row["id"])
            if row["sides"] == ["Usec"]:
                self.assertTrue(east, row["id"])
            if row["sides"] == ["Bear"]:
                self.assertFalse(east, row["id"])
        self.assertEqual({tuple(p["sides"]) for p in self.players}, {("All",), ("Usec",), ("Bear",)})
        east_markers = {m["name"] for m in self.modes["spawn_markers"]["south"]}
        self.assertEqual({PLAYER_MARKERS[s][2] in east_markers for s in ("all", "usec")}, {True})
        self.assertEqual({PLAYER_MARKERS[s][2] in east_markers for s in ("bear", "north-all")}, {False})
        self.assertEqual(sum(1 for p in self.players if p["position"][0] > 0.0), 2)

    # ------------------------------------------------------------------ bot rows
    def test_native_rows_sit_on_their_point_except_the_documented_moves(self):
        by_id = {p["id"].split("bot-")[1]: p for p in self.bot_points}
        sources = {**{k: self.core[n] for k, n in BOT_CORE_POINTS.items()}, **{k: self.born[born_name(n)] for k, n in BOT_BORN_POINTS.items()}}
        self.assertEqual(len(sources), 18)
        for suffix, source in sources.items():
            row = by_id[suffix]["position"]
            moved = math.dist(xz(row), xz(source))
            with self.subTest(row=suffix):
                if suffix in MOVED_FROM_POINT:
                    self.assertGreater(moved, 1.9)
                    self.assertLessEqual(moved, NUDGE_MAX + 0.01)
                else:
                    self.assertAlmostEqual(moved, 0.0, delta=0.006)
                    self.assertAlmostEqual(row[1], source[1], delta=0.025)

    def test_the_candidates_are_the_nine_core_points_and_the_born_points_outside_the_pockets(self):
        """Every core point and the 21 born points outside both bounds are candidates; the 8 born points inside a pocket are not (they are
        the markers' neighbours), and 9 of the 21 are rows: the rest was spaced out by the 7 m rule or the Player-row and gate margins."""
        self.assertEqual(len(self.core), 9)
        self.assertEqual(len(self.born), 29)
        inside = sorted(name for name, p in self.born.items()
                        if any(horizontal_margin(b, p) >= 0.0 for b in self.bounds.values()))
        self.assertEqual(sorted(POCKET_BORN_POINTS), inside)
        outside = {int(n.split("(")[1].rstrip(")")) if "(" in n else 0 for n in self.born}             - {int(n.split("(")[1].rstrip(")")) if "(" in n else 0 for n in POCKET_BORN_POINTS}
        self.assertEqual(len(outside), 21)
        self.assertLessEqual(set(BOT_BORN_POINTS.values()), outside)
        self.assertEqual(set(BOT_CORE_POINTS.values()), set(self.core))        # every core point is a row

    def test_bot_rows_obey_the_appended_row_rules_that_do_not_need_the_mesh(self):
        for row in self.bot_points:
            position = row["position"]
            with self.subTest(row=row["id"]):
                for bound in self.bounds.values():
                    self.assertLess(horizontal_margin(bound, position), -BOUND_MIN)
                for player in self.players:
                    self.assertGreaterEqual(math.dist(position, player["position"]), PLAYER_ROW_MIN, player["id"])
                x0, x1, y0, y1, z0, z1 = BAKE_BOUNDS
                self.assertTrue(x0 <= position[0] <= x1 and y0 <= position[1] <= y1 and z0 <= position[2] <= z1)
                self.assertTrue(PLAY_AREA["x"][0] <= position[0] <= PLAY_AREA["x"][1] and PLAY_AREA["z"][0] <= position[2] <= PLAY_AREA["z"][1])
        for a in self.bot_points:
            for b in self.bot_points:
                if a is not b:
                    self.assertGreaterEqual(math.dist(a["position"], b["position"]), ROW_GAP_MIN, f"{a['id']} / {b['id']}")
        for a in self.players:
            for b in self.players:
                if a is not b:
                    self.assertGreaterEqual(math.dist(a["position"], b["position"]), 3.0, f"{a['id']} / {b['id']}")

    def test_no_core_point_or_row_lies_inside_a_team_box(self):
        for number, position in self.core.items():
            for bound in self.bounds.values():
                self.assertLess(M.box_margin(bound, position), 0.0, f"core {number} inside {bound['name']}")

    # ------------------------------------------------------------------ the AI sidecar
    def test_the_ai_sidecar_is_arenas_data_and_nothing_was_dropped(self):
        data = self.ai
        self.assertEqual(data["map_key"], "railwaystation")
        self.assertEqual([c["id"] for c in data["core_points"]], list(range(1, 10)))
        hubs = data["patrol_ways"][0]["hubs"]
        self.assertEqual((len(data["patrol_ways"]), len(hubs), sum(len(h["sub_points"]) for h in hubs)), (1, 3, 35))     # 3 hubs + 35 = 38 PatrolPoints
        self.assertEqual((len(data["born_points"]), len(data["mine_points"])), (29, 85))
        self.assertEqual([b["name"] for b in data["born_points"]], [born_name(n) for n in range(29)])
        self.assertTrue(all(m["name"].startswith("AMinePlace_") for m in data["mine_points"]))
        self.assertNotIn("dropped", data)

    def test_every_anchor_lies_inside_the_play_area_and_the_far_field_radius(self):
        data = self.ai
        positions = [c["position"] for c in data["core_points"]] + [b["position"] for b in data["born_points"]] \
            + [m["position"] for m in data["mine_points"]]
        for h in data["patrol_ways"][0]["hubs"]:
            positions.append(h["position"])
            positions.extend(h["sub_points"])
        self.assertEqual(len(positions), 9 + 29 + 85 + 3 + 35)
        centre = ((PLAY_AREA["x"][0] + PLAY_AREA["x"][1]) / 2.0, (PLAY_AREA["z"][0] + PLAY_AREA["z"][1]) / 2.0)
        for p in positions:
            self.assertTrue(PLAY_AREA["x"][0] <= p[0] <= PLAY_AREA["x"][1] and PLAY_AREA["z"][0] <= p[2] <= PLAY_AREA["z"][1], p)
            self.assertLess(math.hypot(p[0] - centre[0], p[2] - centre[1]), 400.0, p)

    def test_the_census_records_two_far_field_transforms_and_exports_none_of_it(self):
        census = self.ai["scene_census"]
        self.assertEqual(census["far_field_radius"], 400.0)
        self.assertNotIn("floor_y", census)                     # three floors: no below-the-floor census (Yard's alone)
        groups = census["groups"]
        self.assertEqual((groups["BotCellController"]["beyond"], groups["BotCellController"]["transforms"]), (2, 2))
        self.assertEqual((groups["ParentOfBearingPoints"]["near"], groups["ParentOfBearingPoints"]["beyond"]), (2696, 0))     # no far field here
        for name in ("AICorePointHolder", "AIMinesPositionsHolder"):
            self.assertEqual(groups[name]["beyond"], 0, name)
        totals = census["totals"]
        self.assertEqual(totals["transforms"], 3165)
        self.assertEqual(totals["transforms"], totals["near"] + totals["beyond"] + totals["containers"])
        self.assertEqual((totals["beyond"], totals["containers"]), (2, 19))
        self.assertEqual(sum(g["transforms"] for g in groups.values()), 3165)

    # ------------------------------------------------------------------ exits
    def test_every_pocket_holds_one_exit_inside_its_footprint(self):
        """R3: one exit per team pocket, its centre inside the pocket's spawn-bound footprint, so that the signal flare marks the team's start."""
        self.assertEqual(len(self.exits["exits"]), len(self.bounds))
        by_name = {}
        for exit_point in self.exits["exits"]:
            holders = exit_pocket(exit_point, self.bounds)
            self.assertEqual(len(holders), 1, f"{exit_point['name']} is inside {holders}")
            by_name[exit_point["name"]] = holders[0]
            for dx in (-EXIT_HALF_WIDTH, EXIT_HALF_WIDTH):             # the whole 4 x 4 m footprint lies inside as well (measured, not demanded by R3)
                for dz in (-EXIT_HALF_WIDTH, EXIT_HALF_WIDTH):
                    corner = (exit_point["position"][0] + dx, exit_point["position"][1], exit_point["position"][2] + dz)
                    self.assertGreaterEqual(horizontal_margin(self.bounds[holders[0]], corner), 0.0, exit_point["name"])
        self.assertEqual(set(by_name.values()), set(self.bounds))
        self.assertEqual(by_name, EXIT_POCKETS)

    def test_no_row_starts_inside_an_exit_box(self):
        """R3: every Player and Bot row keeps 2.5 m to the box EDGE (a plain-raid spawn must not start inside a trigger; the Equator booth precedent)."""
        for exit_point in self.exits["exits"]:
            for row in self.players + self.bot_points:
                self.assertGreaterEqual(box_edge_distance(row["position"], exit_point), MIN_EXIT_ROW_EDGE,
                                        f"{row['id']} too close to {exit_point['name']}")
        # the nearest Player row to each box is what the sidecar comment says (2.78 m and 3.28 m)
        nearest = {e["name"]: min(box_edge_distance(p["position"], e) for p in self.players) for e in self.exits["exits"]}
        self.assertAlmostEqual(nearest["Skybridge West Gate"], 2.78, delta=0.02)
        self.assertAlmostEqual(nearest["Skybridge East Gate"], 3.28, delta=0.02)


def mesh_available():
    return (ARENA_DATA / NAVMESH[0]).is_file()


@unittest.skipUnless(mesh_available(), "Arena is not installed")
class RailwayStationArenaMeshTests(SidecarData, unittest.TestCase):
    """Arena's own NavMeshData of this map, the reference until the port's mesh is built (plan item 17)."""

    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np
            import navmesh_diff as nd
            import navmesh_oracle as no
        except ImportError:
            raise unittest.SkipTest("numpy or UnityPy is not installed")
        cls.np, cls.nd, cls.no = np, nd, no
        cls.mesh, cls.meta = nd.load_arena_mesh(str(ARENA_DATA), *NAVMESH)
        cls.load_data()

    def locate(self, positions, max_dy=1.5):
        np = self.np
        xyz = np.array(positions, dtype=float)
        poly, surf = self.mesh.locate(xyz, max_dy=max_dy)
        out = []
        for position, pid, sy in zip(xyz, poly, surf):
            if pid < 0:
                out.append((-1, None, None))
                continue
            clearance = float(self.mesh.clearance(np.array([[position[0], sy, position[2]]]), dy=1.2)[0])
            out.append((int(self.mesh.labels[pid]), float(sy), clearance))
        return out

    def test_the_navmesh_is_the_one_the_survey_measured(self):
        self.assertTrue(self.mesh.placement.is_identity)
        self.assertEqual((self.meta["tiles_total"], self.mesh.poly_count), (80, 950))
        components = self.no.component_summary(self.mesh)
        self.assertEqual(len(components), 2)
        main = components[0]
        self.assertEqual(main["polygons"], 948)
        self.assertAlmostEqual(main["area_xz"], 4143.75, delta=0.5)
        for got, want in zip(main["min"] + main["max"], [-66.57, -0.6, -35.49, 81.34, 6.71, 33.88]):
            self.assertAlmostEqual(got, want, delta=0.06)
        # the other component is two polygons (0.08 m2) high above the ground floor: none of our points lies on it
        self.assertEqual((components[1]["polygons"], round(components[1]["area_xz"], 2)), (2, 0.08))

    def test_all_twenty_markers_stand_on_the_main_component_within_0_3_m(self):
        names = sorted(self.markers)
        self.assertEqual(len(names), 20)
        results = dict(zip(names, self.locate([self.markers[n]["position"] for n in names])))
        for name, (label, sy, clearance) in results.items():
            with self.subTest(marker=name):
                self.assertEqual(label, 0)
                self.assertLess(abs(sy - self.markers[name]["position"][1]), 0.1)       # the furthest is 0.03 m
                self.assertGreaterEqual(clearance, 0.8)                                 # (6) keeps 0.83 m: Arena's own marker

    def test_the_capture_point_hangs_between_the_floors_and_is_not_on_the_mesh(self):
        """decisions.md item 12: shipped as extracted; the record says it is leftover data. No cell of the main component lies within 5 m of it."""
        capture = self.modes["capture_point"]["position"]
        self.assertEqual(self.locate([capture], max_dy=1.5)[0][0], -1)
        points, polys = self.no.sample_polygons(self.mesh, 1.0, origin=(0.5, 0.5))
        main = points[self.mesh.labels[polys] == 0]
        nearest = float(self.np.linalg.norm(main - self.np.array(capture), axis=1).min())
        self.assertGreater(nearest, 5.0)           # measured 5.94 m (5.43 m horizontally)

    def test_the_ai_points_are_on_the_main_component(self):
        core = self.core
        self.assertEqual(len(core), 9)
        for number, (label, sy, _c) in zip(core, self.locate([core[n] for n in core])):
            self.assertEqual(label, 0, f"core {number}")
            self.assertLess(abs(sy - core[number][1]), 0.02, f"core {number}")
        self.assertEqual(len(self.born), 29)
        for name, (label, sy, _c) in zip(self.born, self.locate(list(self.born.values()))):
            self.assertEqual(label, 0, name)
            self.assertLess(abs(sy - self.born[name][1]), 0.1, name)
        points = [h["position"] for h in self.ai["patrol_ways"][0]["hubs"]] \
            + [s for h in self.ai["patrol_ways"][0]["hubs"] for s in h["sub_points"]]
        self.assertEqual(len(points), 38)
        for position, (label, _sy, _c) in zip(points, self.locate(points)):
            self.assertEqual(label, 0, f"patrol point {position}")

    def test_eighty_one_of_the_eighty_five_mine_points_are_on_the_main_component(self):
        mines = self.ai["mine_points"]
        self.assertEqual(len(mines), 85)
        labels = [r[0] for r in self.locate([m["position"] for m in mines])]
        off = sorted((m["name"], tuple(m["position"])) for m, label in zip(mines, labels) if label != 0)
        self.assertEqual(off, sorted(OFF_MESH_MINES))

    def test_rows_and_exits_stand_on_the_main_component_with_room(self):
        rows = [(p["id"], p["position"], MIN_PLAYER_CLEARANCE, 0.1) for p in self.players]       # Arena's own markers: up to 0.04 m off the mesh
        rows += [(p["id"], p["position"], MIN_BOT_CLEARANCE, 0.03) for p in self.bot_points]
        rows += [(e["name"], e["position"], 2.0, 0.03) for e in self.exits["exits"]]             # 2.06 m at the east centre, 4.29 m at the west one
        for (name, position, need, dy), (label, sy, clearance) in zip(rows, self.locate([r[1] for r in rows])):
            self.assertEqual(label, 0, f"{name} is not on Arena's main component")
            self.assertLessEqual(abs(sy - position[1]), dy, f"{name} is {sy - position[1]:+.2f} m off Arena's surface")
            self.assertGreaterEqual(clearance, need, f"{name} is only {clearance:.2f} m from the NavMesh border")

    def test_every_exit_box_has_floor_under_it(self):
        np = self.np
        for exit_point in self.exits["exits"]:
            x, y, z = exit_point["position"]
            lattice = np.array([[x + dx, y, z + dz] for dx in np.arange(-2.0, 2.01, 0.5) for dz in np.arange(-2.0, 2.01, 0.5)], dtype=float)
            poly, _surf = self.mesh.locate(lattice, max_dy=1.5)
            share = float((poly >= 0).sum()) / len(lattice)
            self.assertGreaterEqual(share, MIN_EXIT_FLOOR_SHARE, f"{exit_point['name']}: floor under {share:.0%} of the box")

    def test_the_moves_were_needed_and_the_kept_points_have_room(self):
        # a row moves only when its point keeps less than 1.35 m of clearance; the points that stay keep more
        by_id = {p["id"].split("bot-")[1]: p for p in self.bot_points}
        for suffix in by_id:
            source = self.core[BOT_CORE_POINTS[suffix]] if suffix in BOT_CORE_POINTS else self.born[born_name(BOT_BORN_POINTS[suffix])]
            clearance = self.locate([source])[0][2]
            if suffix in MOVED_FROM_POINT:
                self.assertLess(clearance, 1.35, suffix)
                self.assertGreaterEqual(self.locate([by_id[suffix]["position"]])[0][2], 2.0, f"{suffix} did not gain room")
            else:
                self.assertGreaterEqual(clearance, 1.35, suffix)

    def test_the_rows_cover_the_25_m_rule_on_every_cell_outside_the_pockets(self):
        """ArenaMode places a bot only on a Bot row farther than 25 m (3D) from the player: every walkable cell outside the pocket footprints
        keeps at least 5 such rows (measured on 1 m cells: minimum 10, median 15 of 18)."""
        np = self.np
        points, polys = self.no.sample_polygons(self.mesh, 1.0, origin=(0.5, 0.5))
        main = points[self.mesh.labels[polys] == 0]
        self.assertEqual(len(main), 4162)
        footprints = list(self.bounds.values())

        def in_pocket(p):
            return any(abs(p[0] - b["center"][0]) <= b["size"][0] / 2 and abs(p[2] - b["center"][2]) <= b["size"][2] / 2
                       for b in footprints if b["yaw"] != 90.0) or any(
                abs(p[0] - b["center"][0]) <= b["size"][2] / 2 and abs(p[2] - b["center"][2]) <= b["size"][0] / 2
                for b in footprints if b["yaw"] == 90.0)

        cells = np.array([p for p in main if not in_pocket(p)])
        self.assertEqual(len(cells), 3803)
        counts = np.zeros(len(cells), int)
        for row in self.bot_points:
            counts += (np.linalg.norm(cells - np.array(row["position"]), axis=1) > 25.0)
        self.assertGreaterEqual(int(counts.min()), 10)
        self.assertGreaterEqual(int(np.median(counts)), 15)


@unittest.skipUnless((PACKAGE / "scenes").is_dir() and (PACKAGE / "meshes").is_dir(), "no railwaystation-native-v2 package")
class RailwayStationPlacementTests(SidecarData, unittest.TestCase):
    """The port's own colliders through the offline SpawnPlacementRepairs.IsValid (tools/validate/spawn_placement_probe.py)."""

    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np
            import port_colliders
            import spawn_placement_probe as probe
            import spawn_coverage as sc
        except ImportError:
            raise unittest.SkipTest("numpy is not installed")
        cls.np, cls.sc, cls.pcol, cls.spp = np, sc, port_colliders, probe
        cls.cset = port_colliders.load_package_colliders(PACKAGE)
        cls.doors_path = MAPS_DIR / "railwaystation.doors.json"
        cls.load_data()
        port_colliders.mark_barriers(cls.cset, list(GATE_PATHS), port_colliders.load_door_rows(cls.doors_path) if cls.doors_path.is_file() else None)
        cls.probe = probe.PlacementProbe.from_collider_set(cls.cset)
        keep = np.array([not (probe.runtime_nonsolid(o.names) or o.barrier_blocked) for o in cls.cset.owners], bool)
        mask = keep[cls.cset.tri_owner]
        cls.solids = sc.SolidIndex(cls.cset.tris[mask], cls.cset.tri_owner[mask], [o.path for o in cls.cset.owners])

    def test_all_twenty_markers_pass_and_stand_on_the_floor(self):
        self.assertEqual(len(self.markers), 20)
        for name, marker in sorted(self.markers.items()):
            verdict = self.probe.check(marker["position"])
            with self.subTest(marker=name):
                self.assertTrue(verdict.valid, f"ground {verdict.ground_ok}, ceiling {verdict.ceiling}, blocked {verdict.blocked[:2]}")
                self.assertLess(abs(verdict.floor_y - marker["position"][1]), 0.25)

    def test_every_row_and_ai_point_stands_on_a_floor_and_passes_the_placement_probe(self):
        rows = [(p["id"], p["position"]) for p in self.players + self.bot_points]
        rows += [(f"core {n}", p) for n, p in self.core.items()]
        rows += [(f"born {n}", p) for n, p in self.born.items() if n not in POCKET_BORN_POINTS]
        self.assertEqual(len(rows), 4 + 18 + 9 + 21)
        for name, position in rows:
            verdict = self.probe.check(position)
            with self.subTest(row=name):
                self.assertTrue(verdict.valid, f"{name}: ground {verdict.ground_ok}, ceiling {verdict.ceiling}, blocked {verdict.blocked[:2]}")
                self.assertLess(abs(verdict.floor_y - position[1]), 0.25)

    def test_no_collider_stands_in_a_column_above_a_row_between_0_3_and_2_0_m(self):
        """Standing room, the plain reading: a 0.6 m column from floor + 0.3 to floor + 2.0 above every Player and Bot row holds no solid of the package."""
        for row in self.players + self.bot_points:
            x, y, z = row["position"]
            floor = self.probe.check(row["position"]).floor_y
            self.assertIsNotNone(floor, row["id"])
            found = self.solids.solids_in_box([x, floor + 0.3 + 0.85, z], [0.6, 1.7, 0.6])
            self.assertEqual(found, [], f"{row['id']}: solids in the column: {found[:3]}")

    def test_the_exit_boxes_hold_no_solid_above_the_floor(self):
        np = self.np
        for exit_point in self.exits["exits"]:
            x, y, z = exit_point["position"]
            verdict = self.probe.check(exit_point["position"])
            self.assertIsNotNone(verdict.floor_y, exit_point["name"])
            self.assertLess(abs(verdict.floor_y - y), 0.25, exit_point["name"])
            # the box is centred 1.0 m above the position (ExfilRepairs): floor - 0.5 .. floor + 2.5; the floor slab itself is below +0.3
            lo = np.array([x - 2.0, verdict.floor_y + 0.3, z - 2.0])
            hi = np.array([x + 2.0, verdict.floor_y + 2.5, z + 2.0])
            inside = np.all((self.probe.mn <= hi) & (self.probe.mx >= lo), axis=1)
            names = sorted({self.probe.owner_paths[int(i)] for i in self.probe.tri_owner[inside]})
            self.assertEqual(names, [], f"{exit_point['name']}: solids inside the box: {names[:3]}")

    def test_the_gate_footprints_are_the_four_sliding_doors_and_the_rows_keep_their_distance(self):
        """R5: 2.5 m to a gate's swept footprint (the leaves in the open pose) for every Bot row; the exit boxes keep clear of the footprints as well."""
        np = self.np
        desc = dict(self.map, opened_barriers=list(GATE_PATHS), start_gates=list(GATE_PATHS), held_gates=[])
        doors = json.loads(self.doors_path.read_text(encoding="utf-8")) if self.doors_path.is_file() else None
        gates, notes = self.sc.build_gates(desc, doors, self.cset)
        self.assertEqual(notes, [])
        self.assertEqual(sorted(g.path for g in gates), GATE_PATHS)
        for gate in gates:
            self.assertGreater(len(gate.swept), len(gate.closed), gate.path)       # the open pose adds the translated hulls of the two leaves
        positions = np.array([[r["position"][0], r["position"][1], r["position"][2]] for r in self.bot_points])
        gd = self.sc.min_gate_distance(gates, positions)
        for row, dist in zip(self.bot_points, gd):
            self.assertGreaterEqual(float(dist), GATE_MIN, row["id"])
        self.assertLess(float(gd.min()), 5.0)       # core-01 stands 4.41 m from gate (2): the rule is the margin, not a wide berth
        for exit_point in self.exits["exits"]:
            x, y, z = exit_point["position"]
            edge = self.sc.min_gate_box_distance(gates, x, y, z, EXIT_HALF_WIDTH)
            self.assertGreaterEqual(edge, 5.0, exit_point["name"])          # measured 5.62 m (west) and 7.29 m (east) with the doors sidecar's rows


@unittest.skipUnless(mesh_available() and (PACKAGE / "scenes").is_dir(), "no installed Arena or no railwaystation-native-v2 package")
class RailwayStationLayoutCheckTests(SidecarData, unittest.TestCase):
    """The production checker (spawn_coverage --check: rules R1 and R3 and the coverage numbers) run on ARENA's mesh with the committed sidecars,
    until the port's NavMesh is built; test_spawn_layout_rules.py takes over on the built bundle (plan item 22)."""

    @classmethod
    def setUpClass(cls):
        try:
            import navmesh_diff as nd
            import port_colliders
            import spawn_coverage as sc
        except ImportError:
            raise unittest.SkipTest("numpy or UnityPy is not installed")
        cls.sc = sc
        cls.mesh, _meta = nd.load_arena_mesh(str(ARENA_DATA), *NAVMESH)
        cls.cset = port_colliders.load_package_colliders(PACKAGE)
        cls.inputs = sc.load_inputs("railwaystation", MAPS_DIR, None)
        # the descriptor of part 2 will carry the barriers; until it does the check gets them injected (the doors sidecar has the rows)
        cls.inputs["descriptor"] = dict(cls.inputs["descriptor"], opened_barriers=list(GATE_PATHS), start_gates=list(GATE_PATHS), held_gates=[])
        port_colliders.mark_barriers(cls.cset, list(GATE_PATHS), port_colliders.load_door_rows(MAPS_DIR / "railwaystation.doors.json"))
        cls.load_data()

    def test_rules_r1_and_r3_hold_on_arenas_mesh_with_every_bot_row_checked_for_clearance(self):
        rep = self.sc.check_layout(self.inputs, self.mesh, self.cset, {"probe": False}, stem="railwaystation",
                                   appended_since=f"{KEY}-bot-core-01")
        self.assertEqual(rep["violations"], [], "\n" + self.sc.format_check(rep))
        self.assertEqual(rep["rows_checked_for_clearance"], 18)
        self.assertEqual(len(rep["exits"]), 2)
        self.assertTrue(all(e["solid_free"] and e["centre_on_mesh"] and e["corners_on_mesh"] == 4 for e in rep["exits"]))
        self.assertTrue(all(e["plain_raid_reachable"] for e in rep["exits"]))
        cov = rep["coverage"]["3d"]["outside_pockets"]
        self.assertEqual(cov["cells"], 3828)
        self.assertGreaterEqual(cov["min"], 10)
        self.assertGreaterEqual(cov["median"], 15.0)
        self.assertEqual((cov["share_ge_need"], cov["share_zero"]), (1.0, 0.0))

    def test_the_stem_is_pending_its_donor_row(self):
        self.assertIn("railwaystation", self.sc.PENDING_DONOR_MAPS)
        self.assertNotIn("railwaystation", self.sc.DONOR_ROWS)

    def test_a_row_moved_off_the_mesh_would_fail_the_check(self):
        """The checker is not vacuous on this map: a Bot row 40 m outside the hall is a violation."""
        inputs = dict(self.inputs)
        bots = json.loads(json.dumps(self.bots))
        bots["bot_spawns"][0]["position"] = [-120.0, 0.55, 0.7]
        inputs["bots"] = bots
        rep = self.sc.check_layout(inputs, self.mesh, self.cset, {"probe": False}, stem="railwaystation", appended_since=f"{KEY}-bot-core-01")
        self.assertTrue(any("not on the play component" in v for v in rep["violations"]), rep["violations"])


if __name__ == "__main__":
    unittest.main()
