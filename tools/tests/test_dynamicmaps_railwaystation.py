"""Skybridge (Railway Station): one NavMesh component whose tiles meet through portal links, and a raised platform.

The synthetic tests carry no game data. The real-data tests read ignored inputs under work/ (override the
folder with ARENAMAPPORT_WORK_DIR) and skip without them; they pin counts, bounds and names, never geometry.
"""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

from test_dynamicmaps_export import exporter, owner, np
from test_dynamicmaps_iceberg import quad

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
PACKAGE = WORK / "extract/railwaystation-native-v2"
NAVMESH = WORK / "dynamicmaps/railwaystation/navmesh.json"
HAVE_REAL_DATA = (PACKAGE / "scenes").is_dir() and NAVMESH.is_file()


def write_nav(path, triangles):
    path.write_text(json.dumps({"vertices": [dict(zip(("x", "y", "z"), map(float, v))) for v in np.array(triangles).reshape(-1, 3)],
                                "indices": list(range(np.array(triangles).size // 3))}))


@unittest.skipIf(exporter is None, "optional cartography dependencies unavailable")
class SkybridgeProfileTests(unittest.TestCase):
    def test_profile_follows_the_bake_the_ai_cores_and_the_player_facing_name(self):
        profile = exporter.MAP_PROFILES["arena_railwaystation"]
        descriptor = json.loads((REPO / "tools/maps/railwaystation.json").read_text())
        bake = descriptor["bake_bounds"]
        # Every traversable point of the main component lies inside the bake with 2.4 m or more to spare,
        # so the drawing is exactly the bake box (x -70..86, z -38..38, 156 x 76 m).
        self.assertEqual(profile["bounds"], [bake[i] for i in (0, 4, 1, 5)])
        self.assertEqual(profile["name"], descriptor["locale_name"].removeprefix("Arena: "))
        self.assertEqual(profile["name"], "Skybridge")
        self.assertEqual(profile["folder"], "ArenaMapPort_RailwayStation")
        self.assertEqual(profile["title"], "SKYBRIDGE")
        self.assertTrue(profile["relative"])
        anchors = profile["connected_anchor"]
        self.assertEqual(profile["anchor"], (anchors[0][0], anchors[0][2]))
        ai = json.loads((REPO / "tools/maps/railwaystation.ai.json").read_text())
        cores = {p["id"]: p["position"] for p in ai["core_points"]}
        np.testing.assert_allclose(anchors[0], cores[1], atol=.001)      # core 1, the west pocket
        np.testing.assert_allclose(anchors[1], cores[3], atol=.001)      # core 3, the hall
        exits = json.loads((REPO / "tools/maps/railwaystation.exits.json").read_text())["exits"]
        np.testing.assert_allclose(anchors[2], next(e["position"] for e in exits if e["name"] == "Skybridge East Gate"), atol=.001)
        self.assertEqual(len(anchors), 4)
        # The band keeps the main component (y -0.58..6.72) and drops the decks above it.
        self.assertLessEqual(profile["heights"][0], -.58)
        self.assertGreaterEqual(profile["heights"][1], 6.72)
        self.assertLess(profile["heights"][1], 7.3)
        self.assertEqual(profile["obstacle_reach"], 3)
        self.assertEqual(profile["obstacle_tolerance"], .20)
        self.assertEqual(profile["seam_grid"], .01)

    def test_the_four_gate_rows_and_both_exits_exist(self):
        doors = json.loads((REPO / "tools/maps/railwaystation.doors.json").read_text())
        self.assertEqual(len(doors["poses"]), 8)
        exits = json.loads((REPO / "tools/maps/railwaystation.exits.json").read_text())["exits"]
        self.assertEqual([e["name"] for e in exits], ["Skybridge West Gate", "Skybridge East Gate"])


@unittest.skipIf(exporter is None, "optional cartography dependencies unavailable")
class MultiAnchorSelectionTests(unittest.TestCase):
    def pieces(self):
        # A hall, a pocket that meets its edge only through a T-junction (no shared edge, as a Detour
        # portal link does), a bridge tip that meets only at a corner, and a detached roof above the hall.
        hall = quad(0, 10, 0, 10, 1)
        pocket = quad(10, 15, 3, 6, 1)
        tip = quad(15, 18, 6, 9, 1)
        roof = quad(0, 10, 0, 10, 5)
        return np.array([*hall, *pocket, *tip, *roof])

    def test_one_anchor_sees_one_welded_piece_and_a_list_names_the_whole_component(self):
        triangles = self.pieces()
        self.assertEqual(len(exporter.connected_triangles(triangles, [2, 1, 2])), 2)
        selected = exporter.connected_triangles(triangles, [[2, 1, 2], [12, 1, 4], [16, 1, 7]])
        self.assertEqual(len(selected), 6)
        self.assertEqual(selected[:, :, 1].max(), 1)               # the roof stays out
        self.assertAlmostEqual(sum(exporter.Polygon(t[:, (0, 2)]).area for t in selected), 100 + 15 + 9, places=3)

    def test_each_anchor_must_name_exactly_one_piece(self):
        triangles = np.array([*self.pieces(), *quad(12, 14, 4, 5, 1.2)])
        with self.assertRaisesRegex(ValueError, "one native 3D component"):
            exporter.connected_triangles(triangles, [[2, 1, 2], [12.5, 1.1, 4.5]])
        with self.assertRaisesRegex(ValueError, "one native 3D component"):
            exporter.connected_triangles(triangles, [[2, 1, 2], [40, 1, 40]])

    def test_obstacle_reach_drops_overlays_far_from_the_selected_route(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "source"
            (package / "scenes").mkdir(parents=True)
            floor = {"type": "BoxCollider", "center": [5, 1, 5], "size": [10, .3, 10]}
            near = {"type": "BoxCollider", "center": [11.5, 1.6, 5], "size": [1, 1, 1]}     # 1.5 m off the route
            far = {"type": "BoxCollider", "center": [30, 1.6, 5], "size": [4, 1, 4]}    # a raised platform 20 m away
            (package / "scenes/Test.json").write_text(json.dumps({"objects": [
                owner("floor", "floor", components=[floor]), owner("near", "near", components=[near]),
                owner("far", "far", components=[far])]}))
            descriptor = root / "railwaystation.json"
            descriptor.write_text(json.dumps({"key": "arena_railwaystation", "all_scene_names": ["Test"], "opened_barriers": []}))
            descriptor.with_suffix(".exits.json").write_text(json.dumps({"exits": [{"name": "West", "position": [1, 1, 1]}]}))
            nav = root / "navmesh.json"
            write_nav(nav, [*quad(0, 10, 0, 10, 1)])
            saved = dict(exporter.MAP_PROFILES["arena_railwaystation"])
            try:
                exporter.MAP_PROFILES["arena_railwaystation"].update(
                    heights=(0.5, 1.5), anchor=(2, 2), connected_anchor=((2, 1, 2),), bounds=[-5, -5, 40, 15])
                low = {}
                for reach in (None, 3):
                    exporter.MAP_PROFILES["arena_railwaystation"].pop("obstacle_reach", None)
                    if reach:
                        exporter.MAP_PROFILES["arena_railwaystation"]["obstacle_reach"] = reach
                    output = root / f"out{reach}"
                    with redirect_stdout(io.StringIO()):
                        exporter.generate(package, descriptor, output, nav)
                    low[reach] = json.loads((output / "receipt.json").read_text())["areas_m2"]
            finally:
                exporter.MAP_PROFILES["arena_railwaystation"].clear()
                exporter.MAP_PROFILES["arena_railwaystation"].update(saved)
            total = low[None]["low"] + low[None]["high"]
            kept = low[3]["low"] + low[3]["high"]
            self.assertGreater(total - kept, 14)                 # the 4 x 4 m slab on the far platform is gone with the key
            self.assertGreater(kept, .5)                         # the box beside the route stays
            self.assertLess(kept, 4)


@unittest.skipIf(exporter is None or not HAVE_REAL_DATA, "needs work/extract/railwaystation-native-v2 and the decoded NavMesh")
class SkybridgeRealDataTests(unittest.TestCase):
    profile = exporter.MAP_PROFILES["arena_railwaystation"] if exporter else None

    def test_decoded_navmesh_has_the_builds_triangle_count_and_one_component_of_4294_m2(self):
        data = json.loads(NAVMESH.read_text(encoding="utf-8-sig"))
        self.assertEqual(len(data["indices"]) // 3, 3689)
        self.assertEqual(len(data["areas"]), 3689)
        selected = exporter.native_triangles(NAVMESH, self.profile["heights"], self.profile["connected_anchor"])
        area = sum(exporter.Polygon(t[:, (0, 2)]).area for t in selected)
        # The decoder's own label 0 (portal-connected component) has 4,294.4 m2; the four anchors reach all of it,
        # the single core-1 anchor reaches only 3,731 m2 and would drop the hall, the east pocket and the bridge tip.
        self.assertAlmostEqual(area, 4294.4, delta=.1)
        alone = exporter.native_triangles(NAVMESH, self.profile["heights"], self.profile["connected_anchor"][0])
        self.assertLess(sum(exporter.Polygon(t[:, (0, 2)]).area for t in alone), 3800)
        self.assertGreaterEqual(selected[:, :, 1].min(), -.6)
        self.assertLessEqual(selected[:, :, 1].max(), 6.73)

    def test_every_row_pocket_marker_exit_and_core_lies_on_the_selected_route_inside_the_bounds(self):
        selected = exporter.native_triangles(NAVMESH, self.profile["heights"], self.profile["connected_anchor"])
        shapes = [exporter.Polygon(t[:, (0, 2)]) for t in selected]
        rows = json.loads((REPO / "tools/maps/railwaystation.bots.json").read_text())
        modes = json.loads((REPO / "tools/maps/railwaystation.modes.json").read_text())
        exits = json.loads((REPO / "tools/maps/railwaystation.exits.json").read_text())["exits"]
        ai = json.loads((REPO / "tools/maps/railwaystation.ai.json").read_text())
        points = [p["position"] for p in rows["player_spawns"]] + [p["position"] for p in rows["bot_spawns"]]
        points += [m["position"] for side in modes["spawn_markers"].values() for m in side]
        points += [e["position"] for e in exits] + [c["position"] for c in ai["core_points"]]
        self.assertEqual(len(points), 4 + 18 + 20 + 2 + 9)
        xmin, zmin, xmax, zmax = self.profile["bounds"]
        for x, y, z in points:
            with self.subTest(point=(x, y, z)):
                self.assertTrue(xmin + 5 <= x <= xmax - 5 and zmin + 5 <= z <= zmax - 5)
                heights = []
                for shape, tri in zip(shapes, selected):
                    if shape.area > 1e-7 and shape.buffer(.02).covers(exporter.Point(x, z)):
                        normal = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                        heights.append(tri[0, 1] - (normal[0] * (x - tri[0, 0]) + normal[2] * (z - tri[0, 2])) / normal[1])
                self.assertTrue(heights and min(abs(h - y) for h in heights) < .6)

    def test_generated_pack_matches_the_profile_exits_bounds_and_vertex_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "out"
            descriptor = REPO / "tools/maps/railwaystation.json"
            with redirect_stdout(io.StringIO()):
                exporter.generate(PACKAGE, descriptor, output, NAVMESH)
            definition = json.loads((output / "pack/ArenaMapPort_RailwayStation.jsonc").read_text(encoding="utf-8"))
            receipt = json.loads((output / "receipt.json").read_text())
            self.assertEqual(definition["MapInternalNames"], ["arena_railwaystation"])
            self.assertEqual(definition["DisplayName"], "Arena: Skybridge — ground plan")
            self.assertEqual(definition["CoordinateRotation"], 0)
            self.assertEqual(list(definition["Layers"]), ["Ground Floor"])
            layer = definition["Layers"]["Ground Floor"]
            self.assertEqual(layer["ImagePath"], "Maps/ArenaMapPort_RailwayStation/Layers/Ground.svg")
            self.assertEqual(layer["ImageBounds"], definition["Bounds"])
            self.assertEqual(definition["Bounds"], {"Min": {"x": -70, "y": -38}, "Max": {"x": 86, "y": 38}})
            self.assertEqual(definition["Labels"][0]["Text"], "SKYBRIDGE / GROUND")
            exits = json.loads((REPO / "tools/maps/railwaystation.exits.json").read_text())["exits"]
            self.assertEqual([(m["Text"], m["Position"]) for m in definition["StaticMarkers"]],
                             [(e["name"], {"x": e["position"][0], "y": e["position"][2], "z": e["position"][1]}) for e in exits])
            self.assertEqual(receipt["bounds_xz"], [-70, -38, 86, 38])
            self.assertEqual(receipt["door_poses"]["rows"], 8)
            self.assertEqual(receipt["door_poses"]["matched_rows"], 8)
            # One connected polygon: nothing of the route is drawn in the muted "other ground" colour.
            self.assertEqual([p["points"] for p in receipt["layer_points"] if p["fill"] == "#66747d"], [0])
            self.assertAlmostEqual(receipt["native_walkable_area_m2"], 4255.46, delta=1)
            # DynamicMaps refuses more than 65,500 vertices per mesh; Block's 10,183 path points became 26,771 in game.
            self.assertLess(receipt["svg_points"], 16000)
            self.assertLess(receipt["svg_points"] * 2.7, 65500)
            svg = (output / "pack/Layers/Ground.svg").read_text()
            self.assertIn('viewBox="0 0 156 76"', svg)
            self.assertIn('id="arena-north-marker"', svg)


if __name__ == "__main__":
    unittest.main()
