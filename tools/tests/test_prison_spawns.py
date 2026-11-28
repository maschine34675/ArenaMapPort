"""Prison data contract (docs/PLAN-PRISON.md item 8, 2026-11-28): tools/maps/prison.bots.json, prison.exits.json, prison.modes.json and prison.ai.json
against each other, against Arena's own NavMesh and against the port's colliders. Prison was promoted with release 1.0.0 (umbrella S3): nothing here reads the
descriptor mirror, the registry or a built bundle (no Prison NavMesh is built yet; spawn_coverage.py on the built bundle and test_spawn_layout_rules for
Prison come after the first Unity build). The pattern is test_yard_spawns.py.

Three layers:

1. Data only (the repository): the sidecars have the shape the released maps' have and the generator turns them into the base.json fields; the player
   rows are four of the 20 pocket markers of prison.modes.json, the bot rows are Arena's AI core points and born points under a stated rule plus two fill
   rows (checked both ways); each pocket holds one exit (rule R3) that keeps 2.5 m to every row; the pocket split passes at the pinned ratio (3.8) and the
   capture point is the light centroid, shipped as extracted (it lies inside a building, decisions.md item 12 of the 1.0.0 plan).
2. Arena's NavMesh (the installed Arena 0.6.2, level99's NavMeshData = ``sharedassets99.assets`` path 2, identity placement, 81 tiles, 1,943 polygons,
   22 components): 15 of the 20 markers, all 10 core points, all 31 born points and 88 of the 90 patrol points lie on the 4,082.8 m2 main component, the
   other five markers and the capture point do not (Arena's volume ends at z 3.2 in the north and the sealed south room is cut short); every row and exit
   stands on it with the documented clearance.
3. The port's colliders (the ignored package work/extract/prison-native-v2 through tools/validate/spawn_placement_probe.py, the offline stand-in for
   SpawnPlacementRepairs.IsValid): every marker, row, core point and born point stands on a floor and passes, the exit boxes hold no solid above the
   floor, nothing solid stands in the standing column above a row, and the gates' footprints are the ones the rules use.

Rules (the numbers are what the committed layout measures, with a small margin):

* R1: ids are unique, no id starts with arena_prison-tdm-v1- (ArenaMode's own prefix), every Bot row is in BotZone_Main with radius 25 and the categories Bot
  and BotPmc. Prison has no ArenaMode donor row. The layout is the first one: later changes are appended-only (spawn-rows-and-pocket-exits.md), the literal
  pin of the first rows is ``FIRST_ROWS`` below.
* The 18 rows from Arena's AI points keep: 8 m to a gate's footprint, 10 m to every pocket marker, 5 m outside both spawn bounds, 5 m to every Player row,
  1.35 m of border clearance in Arena's mesh; the two fill rows keep: 10 m to a gate, 7 m to a pocket marker, 1.5 m outside both bounds, 5 m to every Player
  row, 4 m to every other row, and 3 m to every AI point of Arena's.
* R3: every pocket holds exactly one exit whose centre lies inside the pocket's initial spawn bound (horizontally, the whole 4 x 4 m box inside as well),
  every Player and Bot row keeps 2.5 m to the box EDGE, there is floor under the centre and no solid stands in the box between floor + 0.3 and floor + 2.5 m.
* R6: no literal exit coordinates except the two pinned in ``EXIT_POSITIONS`` (a host nudge then changes them here, in the sidecar and in the descriptor
  together); the C# tests pin descriptor == sidecar == base.json at the promotion.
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
PACKAGE = WORK / "extract" / "prison-native-v2"

spec = importlib.util.spec_from_file_location("make_base_json", REPO / "tools/server/make_base_json.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

import extract_mode_objects as M  # noqa: E402

NAVMESH = ("sharedassets99.assets", 2)
# Player row id suffix -> (sides, name, pocket marker). In this scene the NORTH pocket holds the 'Usec house' markers and the SOUTH pocket the 'Bear house'
# markers (Yard has it the other way round): all + usec start north, bear + south-all start south (the Equator and Air Pit id pattern).
PLAYER_MARKERS = {
    "all": (["All"], "SpawnPoint_Player_All", "Usec house (5)"),
    "usec": (["Usec"], "SpawnPoint_Player_Usec", "Usec house (9)"),
    "bear": (["Bear"], "SpawnPoint_Player_Bear", "Bear house (6)"),
    "south-all": (["All"], "SpawnPoint_Player_South_All", "Bear house (9)"),
}
BOT_CORE_POINTS = {f"core-{n:02d}": n for n in (1, 2, 3, 5, 6, 7, 8, 10)}
BOT_BORN_POINTS = {f"born-{n:02d}": n for n in (2, 6, 9, 11, 12, 14, 16, 19, 21, 26)}
NATIVE_SUFFIXES = list(BOT_CORE_POINTS) + list(BOT_BORN_POINTS)
FILL_SUFFIXES = ["fill-01", "fill-02"]
# Native points the rules drop: core 4 (2.7 m from the south gate, inside the south bound) and core 9 (4.6 m from the north gate); born p1, (1), (3), (4) (the south
# room / yard in front of its gate: inside the bound and 0.9 to 1.7 m from a pocket marker) and (17), (18) (the north pocket's end: inside the north bound).
DROPPED_CORE_POINTS = (4, 9)
DROPPED_BORN_POINTS = (0, 1, 3, 4, 17, 18)
# Born points that reach 1.35 m of clearance in no spot within 2.0 m (22, 30) or only on a spot whose collider floor lies 0.3 m below the mesh (23, 24)
NO_CLEARANCE_BORN_POINTS = (22, 23, 24, 30)
# Every born row moved onto open floor (largest move allowed, m): the born points of Arena keep 0.47 to 1.21 m of clearance in its mesh
MOVED_FROM_POINT = {"born-02": 2.0, "born-06": 2.0, "born-09": 2.0, "born-11": 2.0, "born-12": 2.0, "born-14": 1.55, "born-16": 1.05,
                    "born-19": 2.0, "born-21": 2.0, "born-26": 1.05}
# R1: the first layout, in file order (id suffix, position). A frozen record: rows are appended-only from here (docs/progress/prison-release.md).
FIRST_ROWS = [("core-01", [5.45, 4.14, -45.82]), ("core-02", [0.62, 8.07, -52.6]), ("core-03", [-7.88, 4.14, -54.29]), ("core-05", [-36.04, 0.71, -71.09]),
              ("core-06", [-61.73, 1.92, -62.81]), ("core-07", [2.67, 4.14, -47.02]), ("core-08", [-45.68, 2.04, -42.96]), ("core-10", [-19.52, 2.18, -37.16]),
              ("born-02", [-3.79, -0.36, -81.58]), ("born-06", [-27.06, 0.79, -82.0]), ("born-09", [-23.21, 0.73, -66.57]), ("born-11", [-55.57, 2.07, -67.77]),
              ("born-12", [-62.8, 2.13, -46.37]), ("born-14", [-36.22, 2.47, -25.67]), ("born-16", [-14.89, 2.69, -10.81]), ("born-19", [21.31, 4.18, -23.92]),
              ("born-21", [38.68, 1.16, -33.17]), ("born-26", [-6.53, 8.15, -51.31]), ("fill-01", [29.5, 1.16, -58.5]), ("fill-02", [0.5, 4.14, -25.5])]
EXIT_POSITIONS = {"Fort North Gate": [1.45, 4.17, 1.15], "Fort South Gate": [-12.5, -0.42, -99.95]}
# The two gates (package DesignStuff DOORS/<path>): both rise straight up (doors sidecar: one translate row each, local y only, the euler angles equal), so the
# horizontal footprint the rules use is the closed colliders' (x0, x1, z0, z1), rounded outward by 0.01 m; the south gate is tilted 8.72 degrees about y, so its
# axis-aligned box over-covers. Not run in Unity: the clearance of the south gate's open pose (1.96 m) is a host check.
GATES = {
    "DOORS/SPAWN_GATE_DEF": (-1.01, 5.13, -7.03, -6.94),
    "DOORS/Tower_spawn_gate": (-8.92, -2.8, -95.54, -94.41),
}
NATIVE_GATE_MIN, NATIVE_MARKER_MIN, NATIVE_BOUND_MIN = 8.0, 10.0, 5.0
FILL_GATE_MIN, FILL_MARKER_MIN, FILL_BOUND_MIN, FILL_ROW_GAP, FILL_AI_GAP = 10.0, 7.0, 1.5, 4.0, 3.0
PLAYER_ROW_MIN = 5.0
MIN_PLAYER_CLEARANCE = 0.85        # Arena's own markers in the 7.1 m wide north corridor keep 0.88 m (Usec house (9)); the others 1.4 to 2.2 m
MIN_BOT_CLEARANCE = 1.35           # the Iceberg bar
MIN_EXIT_ROW_EDGE = 2.5            # R3: metres between an exit box edge and any Player or Bot row
EXIT_HALF_WIDTH = 2.0              # boxes are 4 x 3 x 4 m with rotation 0
MIN_EXIT_GATE_EDGE = 2.5           # the boxes stand 6.1 m (north) and 2.9 m (south) from the gate footprints
# Mine point that lies off Arena's mesh (1 of 77 within 1.5 m of a polygon) and the two patrol points that do (88 of 90 on the main component)
OFF_MESH_MINES = (("AMinePlace_264", (5.1711, 1.2514, -61.251)),)
OFF_MESH_PATROL_POINTS = 2
# The markers off Arena's mesh (its NavMeshSurface volume ends at z 3.2, the north pocket runs on to z 8.2; the sealed south room is cut short at x 3.3 / z -112.5)
OFF_MESH_MARKERS = ("Usec house (12)", "Usec house (13)", "Usec house (14)", "Bear house (10)", "Bear house (11)")


def load(name):
    return json.loads((MAPS_DIR / name).read_text(encoding="utf-8"))


def xz(point):
    return (point[0], point[2])


def rect_distance(point, rect):
    return math.hypot(max(rect[0] - point[0], 0.0, point[0] - rect[1]), max(rect[2] - point[2], 0.0, point[2] - rect[3]))


def nearest_gate(point):
    return min(rect_distance(point, rect) for rect in GATES.values())


def box_edge_distance(point, exit_point):
    """Horizontal distance from a point to the EDGE of an exit box (4 x 4 m footprint, rotation 0); 0 inside the footprint."""
    return math.hypot(max(abs(point[0] - exit_point["position"][0]) - EXIT_HALF_WIDTH, 0.0),
                      max(abs(point[2] - exit_point["position"][2]) - EXIT_HALF_WIDTH, 0.0))


def box_gate_distance(exit_point):
    """Distance from the exit box's footprint to the nearest gate footprint (two rectangles)."""
    x, z = exit_point["position"][0], exit_point["position"][2]
    out = []
    for rect in GATES.values():
        dx = max(rect[0] - (x + EXIT_HALF_WIDTH), (x - EXIT_HALF_WIDTH) - rect[1], 0.0)
        dz = max(rect[2] - (z + EXIT_HALF_WIDTH), (z - EXIT_HALF_WIDTH) - rect[3], 0.0)
        out.append(math.hypot(dx, dz))
    return min(out)


def horizontal_margin(bound, position):
    """How far a point lies inside a spawn bound's footprint (x / z only; the bounds are 8 to 11 m tall)."""
    return M.box_margin(bound, (position[0], bound["center"][1], position[2]))


def exit_pocket(exit_point, bounds):
    """The spawn bounds whose footprint holds the exit's centre (R3: exactly one per exit)."""
    return [name for name, bound in bounds.items() if horizontal_margin(bound, exit_point["position"]) >= 0.0]


def born_name(number):
    return "p1" if number == 0 else f"p1 ({number})"


class SidecarData:
    """The tracked Prison sidecars, loaded once per test class."""

    @classmethod
    def load_data(cls):
        cls.bots, cls.exits, cls.map = load("prison.bots.json"), load("prison.exits.json"), load("prison.json")
        cls.modes, cls.ai = load("prison.modes.json"), load("prison.ai.json")
        cls.players, cls.bot_points = cls.bots["player_spawns"], cls.bots["bot_spawns"]
        cls.markers = {m["name"]: m for side in cls.modes["spawn_markers"].values() for m in side}
        cls.bounds = {b["name"]: b for b in cls.modes["spawn_bounds"]}
        cls.native_rows, cls.fill_rows = cls.bot_points[:18], cls.bot_points[18:]
        cls.core = {c["id"]: c["position"] for c in cls.ai["core_points"]}
        cls.born = {b["name"]: b["position"] for b in cls.ai["born_points"]}


class PrisonSidecarTests(SidecarData, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.load_data()

    # ------------------------------------------------------------------ modes: the pocket split and the capture point
    def test_the_pocket_rule_passes_at_ratio_3_8_and_there_are_twenty_markers(self):
        data = self.modes
        self.assertEqual(data["map_key"], "arena_prison")
        self.assertEqual(data["counts"], {"capture_zones": 0, "spawn_bounds": 2, "spawn_markers_north": 10, "spawn_markers_south": 10})
        self.assertEqual(data["side_rule"]["method"], "pocket_split")          # the default rule: no SideBoundRule, no TeamBoundRule
        self.assertNotIn("arena_prison", M.SIDE_BOUND_RULES)
        self.assertNotIn("arena_prison", M.TEAM_BOUND_RULES)
        points = [(m["position"][0], m["position"][2]) for side in data["spawn_markers"].values() for m in side]
        self.assertEqual(len(points), 20)
        pockets = M.split_pockets(points)
        self.assertIsNotNone(pockets)
        _a, _b, cut, spread = pockets
        ratio = cut / spread
        self.assertAlmostEqual(cut, 92.6774, places=3)
        self.assertAlmostEqual(spread, 24.2749, places=3)
        self.assertAlmostEqual(ratio, 3.8, delta=0.02)
        self.assertGreater(ratio, M.POCKET_SEPARATION)             # over the limit of 2 (Chop Shop passed at 2.12 and needed a rule), not by Yard's margin
        record = data["side_rule"]
        self.assertEqual((record["cut_distance"], record["pocket_spread"]), (round(cut, 4), round(spread, 4)))
        self.assertEqual({k: v["markers"] for k, v in record["pockets"].items()}, {"north": 10, "south": 10})

    def test_the_pockets_are_the_defence_and_the_fighter_bound_ten_markers_each_all_inside(self):
        bounds = {b["side"]: b for b in self.modes["spawn_bounds"]}
        self.assertEqual({k: b["name"] for k, b in bounds.items()}, {"north": "SPAWN_BOUND_DEFENCE", "south": "SPAWN_BOUND_FIGHTER"})
        self.assertEqual(bounds["north"]["center"], [1.9509, 6.2753, 0.6548])
        self.assertEqual(bounds["south"]["center"], [-9.0134, 0.6316, -103.4461])
        for side, stem in (("north", "Usec house"), ("south", "Bear house")):
            own, other = bounds[side], bounds["north" if side == "south" else "south"]
            self.assertEqual({m["stem"] for m in self.modes["spawn_markers"][side]}, {stem})
            for marker in self.modes["spawn_markers"][side]:
                with self.subTest(marker=marker["name"]):
                    self.assertGreaterEqual(M.box_margin(own, marker["position"]), 0.0)
                    self.assertLess(M.box_margin(other, marker["position"]), -50.0)
        self.assertEqual(sorted(m["index"] for s in self.modes["spawn_markers"].values() for m in s), sorted([5, 6, 7, 8, 9, 10, 11, 12, 13, 14] * 2))

    def test_the_capture_point_is_the_light_centroid_and_is_shipped_as_extracted(self):
        capture = self.modes["capture_point"]
        self.assertEqual(capture["method"], "capture_point_light_centroid")
        self.assertEqual(capture["position"], [-17.5405, 2.8112, -54.1598])
        self.assertEqual(len(capture["lights"]), 2)
        lights = [light["position"] for light in capture["lights"]]
        for axis in range(3):
            self.assertAlmostEqual(sum(light[axis] for light in lights) / 2.0, capture["position"][axis], places=3)
        self.assertEqual(self.modes["capture_zones"], [])           # no Capture_Zone object exists in the loaded scenes

    # ------------------------------------------------------------------ shape
    def test_counts_and_ids(self):
        self.assertEqual((len(self.players), len(self.bot_points)), (4, 20))
        self.assertEqual((len(self.bots["waves"]), len(self.bots["boss_waves"]), len(self.exits["exits"])), (5, 4, 2))
        self.assertEqual((self.bots["zone"], self.bots["max_bots"]), ("BotZone_Main", 8))
        ids = [p["id"] for p in self.players + self.bot_points]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([p["id"] for p in self.players], [f"arena_prison-player-{s}" for s in PLAYER_MARKERS])
        self.assertEqual([p["id"] for p in self.native_rows], [f"arena_prison-bot-{s}" for s in NATIVE_SUFFIXES])
        self.assertEqual([p["id"] for p in self.fill_rows], [f"arena_prison-bot-{s}" for s in FILL_SUFFIXES])
        self.assertFalse([i for i in ids if "tdm-v1" in i])          # ArenaMode's own ids are never reused
        self.assertFalse([i for i in ids if i.startswith("arena_prison-tdm-v1-") or i.startswith("arena-prison-tdm-v1-")])
        self.assertEqual(self.map["infiltration_name"], "ArenaPrison")

    def test_the_first_layout_is_the_committed_one(self):
        """R1, the literal point of this pin: the 20 Bot rows as decided on 2026-11-28 (appended-only from here)."""
        self.assertEqual(self.bot_points,
                         [{"id": f"arena_prison-bot-{s}", "position": pos, "radius": 25, "categories": ["Bot", "BotPmc"]} for s, pos in FIRST_ROWS])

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
                         (24, 5, 4, 2))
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
        self.assertEqual([e["name"] for e in self.exits["exits"]], ["Fort North Gate", "Fort South Gate"])

    # ------------------------------------------------------------------ player rows
    def test_player_rows_are_the_world_positions_of_four_pocket_markers(self):
        by_id = {p["id"]: p for p in self.players}
        for suffix, (sides, name, marker_name) in PLAYER_MARKERS.items():
            row, marker = by_id[f"arena_prison-player-{suffix}"], self.markers[marker_name]
            with self.subTest(row=suffix):
                self.assertEqual((row["sides"], row["name"]), (sides, name))
                self.assertEqual(row["position"], [round(v, 2) for v in marker["position"]])
                self.assertEqual(row["rotation"], round(marker["yaw"], 1))

    def test_usec_and_all_start_in_the_north_pocket_bear_and_all_in_the_south_one(self):
        for row in self.players:
            north = row["position"][2] > -50.0
            bound = self.bounds["SPAWN_BOUND_DEFENCE" if north else "SPAWN_BOUND_FIGHTER"]
            self.assertGreaterEqual(horizontal_margin(bound, row["position"]), 1.5, row["id"])
            if row["sides"] == ["Usec"]:
                self.assertTrue(north, row["id"])
            if row["sides"] == ["Bear"]:
                self.assertFalse(north, row["id"])
        self.assertEqual({tuple(p["sides"]) for p in self.players}, {("All",), ("Usec",), ("Bear",)})
        north = {m["name"] for m in self.modes["spawn_markers"]["north"]}
        self.assertEqual({PLAYER_MARKERS[s][2] in north for s in ("all", "usec")}, {True})
        self.assertEqual({PLAYER_MARKERS[s][2] in north for s in ("bear", "south-all")}, {False})
        self.assertEqual(sum(1 for p in self.players if p["position"][2] > -50.0), 2)

    # ------------------------------------------------------------------ bot rows
    def test_native_rows_sit_on_their_point_except_the_documented_moves(self):
        by_id = {p["id"].split("bot-")[1]: p for p in self.native_rows}
        sources = {**{k: self.core[n] for k, n in BOT_CORE_POINTS.items()}, **{k: self.born[born_name(n)] for k, n in BOT_BORN_POINTS.items()}}
        self.assertEqual(len(sources), 18)
        for suffix, source in sources.items():
            row = by_id[suffix]["position"]
            moved = math.dist(xz(row), xz(source))
            with self.subTest(row=suffix):
                if suffix in MOVED_FROM_POINT:
                    self.assertGreater(moved, 0.9)
                    self.assertLessEqual(moved, MOVED_FROM_POINT[suffix] + 0.01)       # 0.01 m: the rows are rounded to 2 decimals
                else:
                    self.assertAlmostEqual(moved, 0.0, delta=0.02)
                    self.assertAlmostEqual(row[1], source[1], delta=0.1)       # the row's y is Arena's mesh surface (up to 0.07 m from the authored point)

    def test_the_skip_rule_the_dropped_points_are_the_ones_near_a_gate_or_a_pocket_and_the_kept_ones_are_not(self):
        pocket = [m["position"] for m in self.markers.values()]

        def dropped(position):
            return (nearest_gate(position) < NATIVE_GATE_MIN or min(math.dist(xz(position), xz(m)) for m in pocket) < NATIVE_MARKER_MIN
                    or max(horizontal_margin(b, position) for b in self.bounds.values()) > -NATIVE_BOUND_MIN)

        self.assertEqual({n for n, p in self.core.items() if dropped(p)}, set(DROPPED_CORE_POINTS))
        self.assertEqual({int(name.split("(")[1].rstrip(")")) if "(" in name else 0 for name, p in self.born.items() if dropped(p)}, set(DROPPED_BORN_POINTS))
        self.assertEqual(len(self.core) + len(self.born) - len(DROPPED_CORE_POINTS) - len(DROPPED_BORN_POINTS), 33)
        # the rows come from the points that stay, and every row's source is among them
        kept_core = set(self.core) - set(DROPPED_CORE_POINTS)
        kept_born = set(range(31)) - set(DROPPED_BORN_POINTS)
        self.assertEqual(kept_core, set(BOT_CORE_POINTS.values()))      # all eight kept core points are rows
        self.assertLessEqual(set(BOT_BORN_POINTS.values()), kept_born)
        self.assertTrue(set(NO_CLEARANCE_BORN_POINTS) <= kept_born)
        self.assertTrue(set(NO_CLEARANCE_BORN_POINTS).isdisjoint(BOT_BORN_POINTS.values()))
        # the dropped core points are the two within reach of a gate (2.7 and 4.6 m), the others are farther than 35 m from both
        self.assertAlmostEqual(nearest_gate(self.core[4]), 2.7, delta=0.1)
        self.assertAlmostEqual(nearest_gate(self.core[9]), 4.6, delta=0.1)
        self.assertGreater(min(nearest_gate(self.core[n]) for n in kept_core), 35.0)

    def test_native_rows_obey_the_original_rules(self):
        pocket = [m["position"] for m in self.markers.values()]
        for row in self.native_rows:
            position = row["position"]
            with self.subTest(row=row["id"]):
                self.assertGreaterEqual(nearest_gate(position), NATIVE_GATE_MIN)
                self.assertGreaterEqual(min(math.dist(xz(position), xz(m)) for m in pocket), NATIVE_MARKER_MIN)
                for bound in self.bounds.values():
                    self.assertLess(horizontal_margin(bound, position), -NATIVE_BOUND_MIN)
                for player in self.players:
                    self.assertGreaterEqual(math.dist(position, player["position"]), PLAYER_ROW_MIN, player["id"])

    def test_fill_rows_have_no_arena_source_and_obey_the_weaker_rules(self):
        pocket = [m["position"] for m in self.markers.values()]
        sources = list(self.core.values()) + list(self.born.values())
        for row in self.fill_rows:
            position = row["position"]
            with self.subTest(row=row["id"]):
                self.assertGreaterEqual(nearest_gate(position), FILL_GATE_MIN)
                self.assertGreaterEqual(min(math.dist(xz(position), xz(m)) for m in pocket), FILL_MARKER_MIN)
                for bound in self.bounds.values():
                    self.assertLess(horizontal_margin(bound, position), -FILL_BOUND_MIN)
                for player in self.players:
                    self.assertGreaterEqual(math.dist(position, player["position"]), PLAYER_ROW_MIN, player["id"])
                # a fill row is not an AI point of Arena's in disguise
                self.assertGreater(min(math.dist(xz(position), xz(s)) for s in sources), FILL_AI_GAP)

    def test_spacing_between_rows(self):
        for fill in self.fill_rows:
            for other in self.bot_points:
                if other is not fill:
                    self.assertGreaterEqual(math.dist(xz(fill["position"]), xz(other["position"])), FILL_ROW_GAP, f"{fill['id']} / {other['id']}")
        for a in self.bot_points:
            for b in self.bot_points:
                if a is not b:
                    self.assertGreaterEqual(math.dist(xz(a["position"]), xz(b["position"])), 3.0, f"{a['id']} / {b['id']}")       # core 1 and 7 stand 3.0 m apart
        for a in self.players:
            for b in self.players:
                if a is not b:
                    self.assertGreaterEqual(math.dist(a["position"], b["position"]), 2.4, f"{a['id']} / {b['id']}")             # Usec house (5) and (9): 2.44 m

    def test_no_row_or_ai_point_that_is_a_row_lies_inside_a_team_box_and_every_row_is_in_the_play_area(self):
        for row in self.bot_points:
            for bound in self.bounds.values():
                self.assertLess(horizontal_margin(bound, row["position"]), -FILL_BOUND_MIN, row["id"])
        # Arena's NavMeshSurface volume (x -80.3..63.7, z -126.7..3.2) and the start bake volume of the 1.0.0 plan (decision 11: x -75..45, y -4..16, z -113..10)
        for row in self.players + self.bot_points:
            x, y, z = row["position"]
            self.assertTrue(-75.0 <= x <= 45.0 and -4.0 <= y <= 16.0 and -113.0 <= z <= 3.2, row["id"])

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
                    self.assertGreaterEqual(horizontal_margin(self.bounds[holders[0]], corner), 3.9, exit_point["name"])
        self.assertEqual(set(by_name.values()), set(self.bounds))
        self.assertEqual(by_name, {"Fort North Gate": "SPAWN_BOUND_DEFENCE", "Fort South Gate": "SPAWN_BOUND_FIGHTER"})

    def test_no_row_starts_inside_an_exit_box_and_the_box_keeps_clear_of_the_gates(self):
        """R3: every Player and Bot row keeps 2.5 m to the box EDGE (a plain-raid spawn must not start inside a trigger; the Equator booth precedent)."""
        for exit_point in self.exits["exits"]:
            for row in self.players + self.bot_points:
                self.assertGreaterEqual(box_edge_distance(row["position"], exit_point), MIN_EXIT_ROW_EDGE,
                                        f"{row['id']} too close to {exit_point['name']}")
            self.assertGreaterEqual(box_gate_distance(exit_point), MIN_EXIT_GATE_EDGE, f"{exit_point['name']}: the box is too close to a gate")
        # the nearest Player row to each box is what the sidecar comment says (2.82 m and 6.32 m), the nearest Bot row is far away
        nearest = {e["name"]: min(box_edge_distance(p["position"], e) for p in self.players) for e in self.exits["exits"]}
        self.assertAlmostEqual(nearest["Fort North Gate"], 2.82, delta=0.02)
        self.assertAlmostEqual(nearest["Fort South Gate"], 6.32, delta=0.02)
        self.assertGreater(min(box_edge_distance(r["position"], e) for r in self.bot_points for e in self.exits["exits"]), 15.0)
        gates = {e["name"]: box_gate_distance(e) for e in self.exits["exits"]}
        self.assertAlmostEqual(gates["Fort North Gate"], 6.1, delta=0.05)
        self.assertAlmostEqual(gates["Fort South Gate"], 2.9, delta=0.05)


def mesh_available():
    return (ARENA_DATA / NAVMESH[0]).is_file()


@unittest.skipUnless(mesh_available(), "Arena is not installed")
class PrisonArenaMeshTests(SidecarData, unittest.TestCase):
    """Arena's own NavMeshData of this map, the reference until the port's mesh is built."""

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
        self.assertEqual((self.meta["tiles_total"], self.mesh.poly_count), (81, 1943))
        components = self.no.component_summary(self.mesh)
        self.assertEqual(len(components), 22)
        main = components[0]
        self.assertEqual(main["polygons"], 1717)
        self.assertAlmostEqual(main["area_xz"], 4082.85, delta=0.5)
        for got, want in zip(main["min"] + main["max"], [-67.55, -1.71, -110.32, 43.61, 8.41, 3.22]):
            self.assertAlmostEqual(got, want, delta=0.06)
        # the other components are roofs (y 11 to 14) and scattered rock ledges: none of our rows lies on them (checked below through the label 0)
        self.assertTrue(all(c["area_xz"] < 80.0 for c in components[1:]))

    def test_fifteen_of_the_twenty_markers_stand_on_the_main_component_within_0_3_m_and_five_are_off_the_mesh(self):
        names = sorted(self.markers)
        self.assertEqual(len(names), 20)
        results = dict(zip(names, self.locate([self.markers[n]["position"] for n in names])))
        off = sorted(n for n, (label, _sy, _c) in results.items() if label != 0)
        self.assertEqual(off, sorted(OFF_MESH_MARKERS))
        for name, (label, sy, clearance) in results.items():
            if name in OFF_MESH_MARKERS:
                self.assertEqual(label, -1, name)         # not even on another component within 1.5 m
                continue
            with self.subTest(marker=name):
                self.assertEqual(label, 0)
                self.assertLess(abs(sy - self.markers[name]["position"][1]), 0.3)       # Bear house (6) is the furthest, 0.15 m
                self.assertGreaterEqual(clearance, 0.3)                                 # Usec house (10) keeps 0.40 m, (6) 0.41 m: Arena's own markers

    def test_the_capture_point_lies_off_the_mesh_inside_a_building(self):
        # the light centroid is 1.84 m from Arena's walkable mesh (decisions.md item 12: shipped as extracted, never "fixed" by hand)
        capture = self.modes["capture_point"]["position"]
        self.assertEqual(self.locate([capture])[0][0], -1)
        self.assertEqual(self.locate([capture], max_dy=4.0)[0][0], -1)

    def test_the_core_born_and_patrol_points_are_on_the_main_component(self):
        core = self.core
        self.assertEqual(len(core), 10)
        for number, (label, sy, _c) in zip(core, self.locate([core[n] for n in core])):
            self.assertEqual(label, 0, f"core {number}")
            self.assertLess(abs(sy - core[number][1]), 0.1, f"core {number}")
        self.assertEqual(len(self.born), 31)
        for name, (label, sy, _c) in zip(self.born, self.locate(list(self.born.values()))):
            self.assertEqual(label, 0, name)
            self.assertLess(abs(sy - self.born[name][1]), 0.35, name)
        points = [h["position"] for h in self.ai["patrol_ways"][0]["hubs"]] \
            + [s for h in self.ai["patrol_ways"][0]["hubs"] for s in h["sub_points"]]
        self.assertEqual(len(points), 90)
        off = [position for position, (label, _sy, _c) in zip(points, self.locate(points)) if label != 0]
        self.assertEqual(len(off), OFF_MESH_PATROL_POINTS)

    def test_seventy_six_of_the_seventy_seven_mine_points_are_on_the_main_component(self):
        mines = self.ai["mine_points"]
        self.assertEqual(len(mines), 77)
        labels = [r[0] for r in self.locate([m["position"] for m in mines])]
        off = sorted((m["name"], tuple(m["position"])) for m, label in zip(mines, labels) if label != 0)
        self.assertEqual(off, sorted(OFF_MESH_MINES))

    def test_rows_and_exits_stand_on_the_main_component_with_room(self):
        rows = [(p["id"], p["position"], MIN_PLAYER_CLEARANCE, 0.16) for p in self.players]       # Arena's own markers: up to 0.16 m off the mesh
        rows += [(p["id"], p["position"], MIN_BOT_CLEARANCE - 0.02, 0.03) for p in self.bot_points]
        # R3: the exit y is Arena's surface at the centre; the floor under the whole box is checked below (lattice share)
        rows += [(e["name"], e["position"], 1.5 if "North" in e["name"] else 2.5, 0.03) for e in self.exits["exits"]]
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
            self.assertGreaterEqual(share, 0.95, f"{exit_point['name']}: floor under {share:.0%} of the box")

    def test_the_born_moves_were_needed_and_the_kept_points_have_room(self):
        # a row moves only when its point keeps less than 1.35 m of clearance; the core points that stay keep more, and the moved rows gained room
        by_id = {p["id"].split("bot-")[1]: p for p in self.native_rows}
        for suffix in by_id:
            source = self.core[BOT_CORE_POINTS[suffix]] if suffix in BOT_CORE_POINTS else self.born[born_name(BOT_BORN_POINTS[suffix])]
            clearance = self.locate([source])[0][2]
            if suffix in MOVED_FROM_POINT:
                self.assertLess(clearance, 1.35, suffix)
                self.assertGreaterEqual(self.locate([by_id[suffix]["position"]])[0][2], 1.33, f"{suffix} did not gain room")
            else:
                self.assertGreaterEqual(clearance, 1.35, suffix)
        # the four born points no 2.0 m move helps keep less than 1.35 m
        for number in NO_CLEARANCE_BORN_POINTS:
            self.assertLess(self.locate([self.born[born_name(number)]])[0][2], 1.35, number)

    def test_the_rows_cover_the_25_m_rule_on_every_cell_outside_the_pockets(self):
        """ArenaMode places a bot only on a Bot row farther than 25 m (3D) from the player: every walkable cell outside the pocket footprints
        keeps at least 5 such rows (measured: minimum 11, median 16 of 20; the 18 native rows alone give 9 and 14)."""
        np = self.np
        points, polys = self.no.sample_polygons(self.mesh, 1.0, origin=(0.5, 0.5))
        main = points[self.mesh.labels[polys] == 0]
        self.assertEqual(len(main), 4096)
        footprints = list(self.bounds.values())
        cells = np.array([p for p in main if not any(M.box_margin(b, (p[0], b["center"][1], p[2])) >= 0.0 for b in footprints)])
        self.assertEqual(len(cells), 3824)
        counts = np.zeros(len(cells), int)
        for row in self.bot_points:
            counts += (np.linalg.norm(cells - np.array(row["position"]), axis=1) > 25.0)
        self.assertGreaterEqual(int(counts.min()), 10)
        self.assertGreaterEqual(int(np.median(counts)), 15)
        native_only = np.zeros(len(cells), int)
        for row in self.native_rows:
            native_only += (np.linalg.norm(cells - np.array(row["position"]), axis=1) > 25.0)
        self.assertGreaterEqual(int(native_only.min()), 9)
        # the fill rows lie where the native rows leave the largest gaps: the farthest cell from any row gets nearer
        nearest_all = np.linalg.norm(cells[:, None, :] - np.array([r["position"] for r in self.bot_points])[None], axis=2).min(axis=1)
        nearest_native = np.linalg.norm(cells[:, None, :] - np.array([r["position"] for r in self.native_rows])[None], axis=2).min(axis=1)
        self.assertLess(float(nearest_all.max()), 21.0)
        self.assertGreater(float(nearest_native.max()), 28.0)


@unittest.skipUnless((PACKAGE / "scenes").is_dir() and (PACKAGE / "meshes").is_dir(), "no prison-native-v2 package")
class PrisonPlacementTests(SidecarData, unittest.TestCase):
    """The port's own colliders through the offline SpawnPlacementRepairs.IsValid (tools/validate/spawn_placement_probe.py)."""

    @classmethod
    def setUpClass(cls):
        try:
            import numpy as np
            import port_colliders
            import spawn_placement_probe as probe
        except ImportError:
            raise unittest.SkipTest("numpy is not installed")
        cls.np = np
        cls.cset = port_colliders.load_package_colliders(PACKAGE)
        cls.probe = probe.PlacementProbe.from_collider_set(cls.cset)
        cls.load_data()

    def test_all_twenty_markers_pass_and_stand_on_the_floor(self):
        self.assertEqual(len(self.markers), 20)
        for name, marker in sorted(self.markers.items()):
            verdict = self.probe.check(marker["position"])
            with self.subTest(marker=name):
                self.assertTrue(verdict.valid, f"ground {verdict.ground_ok}, ceiling {verdict.ceiling}, blocked {verdict.blocked[:2]}")
                self.assertLess(abs(verdict.floor_y - marker["position"][1]), 0.25)

    def test_every_row_and_ai_point_stands_on_a_floor_and_passes_the_placement_probe(self):
        rows = [(p["id"], p["position"]) for p in self.players + self.bot_points]
        rows += [(f"core {n}", p) for n, p in self.core.items()] + [(f"born {n}", p) for n, p in self.born.items()]
        self.assertEqual(len(rows), 4 + 20 + 10 + 31)
        for name, position in rows:
            verdict = self.probe.check(position)
            with self.subTest(row=name):
                self.assertTrue(verdict.valid, f"{name}: ground {verdict.ground_ok}, ceiling {verdict.ceiling}, blocked {verdict.blocked[:2]}")
                # the rows were chosen within 0.12 m of the collider floor; Arena's own points (core, born) keep the 0.25 m of the markers
                limit = 0.15 if name.startswith("arena_prison") else 0.25
                self.assertLess(abs(verdict.floor_y - position[1]), limit)

    def test_nothing_solid_stands_in_the_standing_column_above_a_row(self):
        """The plan's standing-room rule: no package collider between floor + 0.3 and floor + 2.0 in a 0.6 m wide column above a Player or Bot row
        (the probe above is the ray model of the client; this is the box model, stricter on thin props)."""
        import spawn_coverage as sc
        import spawn_placement_probe as spp
        np = self.np
        keep = np.array([not (spp.runtime_nonsolid(o.names) or o.barrier_blocked) for o in self.cset.owners], bool)
        mask = keep[self.cset.tri_owner]
        solids = sc.SolidIndex(self.cset.tris[mask], self.cset.tri_owner[mask], [o.path for o in self.cset.owners])
        for row in self.players + self.bot_points:
            x, y, z = row["position"]
            floor = self.probe.check((x, y, z)).floor_y
            found = solids.solids_in_box([x, floor + 1.15, z], [0.6, 1.7, 0.6])
            self.assertEqual(found, [], f"{row['id']}: solids in the standing column: {found[:3]}")

    def test_the_exit_boxes_hold_no_solid_above_the_floor(self):
        """The exact triangle / box test of spawn_coverage.SolidIndex (the AABB-only test of the Yard file reports the 60 m long Respawn_wall_outdoor_02 collider here,
        whose bounding box covers the south box and whose triangles do not touch it)."""
        import spawn_coverage as sc
        import spawn_placement_probe as spp
        np = self.np
        keep = np.array([not (spp.runtime_nonsolid(o.names) or o.barrier_blocked) for o in self.cset.owners], bool)
        mask = keep[self.cset.tri_owner]
        solids = sc.SolidIndex(self.cset.tris[mask], self.cset.tri_owner[mask], [o.path for o in self.cset.owners])
        for exit_point in self.exits["exits"]:
            x, y, z = exit_point["position"]
            verdict = self.probe.check(exit_point["position"])
            self.assertIsNotNone(verdict.floor_y, exit_point["name"])
            self.assertLess(abs(verdict.floor_y - y), 0.25, exit_point["name"])
            # the box is centred 1.0 m above the position (ExfilRepairs): floor - 0.5 .. floor + 2.5; the floor slab itself is below +0.3
            found = solids.solids_in_box([x, verdict.floor_y + 1.4, z], [4.0, 2.2, 4.0])
            self.assertEqual(found, [], f"{exit_point['name']}: solids inside the box: {found[:3]}")

    def test_the_gate_table_is_the_footprint_of_the_closed_gate_colliders_and_the_gates_only_rise(self):
        np = self.np
        rows = {r["barrier"]: r for r in load("prison.doors.json")["poses"]}
        self.assertEqual(sorted(rows), sorted(GATES))
        for barrier, rect in GATES.items():
            row = rows[barrier]
            closed, opened = row["closed"], row["open"]
            # the gate rises along the local y of its parent (DOORS, identity rotation): x, z and the euler angles do not change, so the footprint is the closed one
            self.assertEqual((closed["position"][0], closed["position"][2]), (opened["position"][0], opened["position"][2]), barrier)
            self.assertEqual(closed["euler"], opened["euler"], barrier)
            self.assertGreater(opened["position"][1] - closed["position"][1], 1.8, barrier)
            owners = [i for i, o in enumerate(self.cset.owners)
                      if o.scene == "Arena_Prison_TeamFight_DesignStuff" and o.active and not o.trigger and o.path.startswith(barrier + "/")]
            self.assertGreaterEqual(len(owners), 2, barrier)         # the L18 collider and the L12 ballistic
            tris = self.cset.tris[np.isin(self.cset.tri_owner, owners)].reshape(-1, 3)
            lo, hi = tris.min(axis=0), tris.max(axis=0)
            got = (float(lo[0]), float(hi[0]), float(lo[2]), float(hi[2]))
            self.assertLessEqual(rect[0], got[0] + 1e-6, barrier)
            self.assertGreaterEqual(rect[1], got[1] - 1e-6, barrier)
            self.assertLessEqual(rect[2], got[2] + 1e-6, barrier)
            self.assertGreaterEqual(rect[3], got[3] - 1e-6, barrier)
            for a, b in zip(rect, got):
                self.assertAlmostEqual(a, b, delta=0.03, msg=barrier)


if __name__ == "__main__":
    unittest.main()
