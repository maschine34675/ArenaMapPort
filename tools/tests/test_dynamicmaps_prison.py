"""Fort (Prison): one multi-level 3D NavMesh component, selected at an Arena AI core before projection.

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
PACKAGE = WORK / "extract/prison-native-v2"
NAVMESH = WORK / "dynamicmaps/prison/navmesh.json"
ACCEPTED = WORK / "dynamicmaps/release/ArenaMapPort_Prison"
HAVE_REAL_DATA = (PACKAGE / "scenes").is_dir() and NAVMESH.is_file()


def write_nav(path, triangles):
    flat = np.array(triangles).reshape(-1, 3)
    path.write_text(json.dumps({"vertices": [dict(zip(("x", "y", "z"), v)) for v in flat],
                                "indices": list(range(len(flat)))}))


@unittest.skipIf(exporter is None, "optional cartography dependencies unavailable")
class FortProfileTests(unittest.TestCase):
    def test_profile_names_and_anchor_follow_the_descriptor_and_an_arena_core(self):
        profile = exporter.MAP_PROFILES["arena_prison"]
        descriptor = json.loads((REPO / "tools/maps/prison.json").read_text())
        self.assertEqual(profile["folder"], "ArenaMapPort_Prison")
        self.assertEqual(profile["name"], descriptor["locale_name"].removeprefix("Arena: "))
        self.assertEqual(profile["title"], "FORT")
        self.assertTrue(profile["relative"])
        ai = json.loads((REPO / "tools/maps/prison.ai.json").read_text())
        core = next(p for p in ai["core_points"] if p["id"] == 3)
        np.testing.assert_allclose(profile["connected_anchor"], core["position"], atol=.01)
        np.testing.assert_allclose(profile["anchor"], [core["position"][0], core["position"][2]], atol=.01)

    def test_drawing_bounds_contain_the_bake_box_and_a_margin_on_every_side(self):
        profile = exporter.MAP_PROFILES["arena_prison"]
        bake = json.loads((REPO / "tools/maps/prison.json").read_text())["bake_bounds"]
        x0, z0, x1, z1 = profile["bounds"]
        self.assertEqual([x0, x1, z0, z1], [-86, 48, -116, 12])
        # bake_bounds is [xmin, xmax, ymin, ymax, zmin, zmax]
        self.assertLess(x0, bake[0])
        self.assertGreater(x1, bake[1])
        self.assertLess(z0, bake[4])
        self.assertGreater(z1, bake[5])
        self.assertLessEqual(max(x1 - x0, z1 - z0), 180)

    def test_height_band_covers_the_reviewed_component_and_stops_below_the_roofs(self):
        low, high = exporter.MAP_PROFILES["arena_prison"]["heights"]
        # reviewed main component: y -1.70..8.35; detached roofs of the full mesh reach 13.8
        self.assertLess(low, -1.70)
        self.assertGreater(high, 8.35)
        self.assertLess(high, 9)


@unittest.skipIf(exporter is None, "optional cartography dependencies unavailable")
class FortSyntheticTests(unittest.TestCase):
    def test_stairs_and_balcony_survive_but_the_detached_roof_does_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "source"
            (package / "scenes").mkdir(parents=True)
            collider = {"type": "BoxCollider", "center": [-15, 4.0, -50], "size": [30, .3, 100]}
            (package / "scenes/Test.json").write_text(json.dumps({"objects": [
                owner("floor", "floor", components=[collider])]}))
            descriptor = root / "prison.json"
            descriptor.write_text(json.dumps({"key": "arena_prison", "all_scene_names": ["Test"], "opened_barriers": []}))
            descriptor.with_suffix(".exits.json").write_text(json.dumps({"exits": [
                {"name": "North", "position": [1.45, 4.17, 1.15]}, {"name": "South", "position": [-12.5, -.42, -99.95]}]}))
            # The courtyard is cut where the stairs meet it, so triangle edges are shared like on a NavMesh.
            yard = [*quad(-30, 0, -100, -50, 4.15), *quad(-30, 0, -50, -40, 4.15), *quad(-30, 0, -40, 0, 4.15)]
            stairs = quad(0, 6, -50, -40, 4.15, 8)
            balcony = quad(6, 20, -50, -40, 8)
            roof = quad(-30, 0, -100, 0, 8.4)   # inside the band, over the courtyard, detached in 3D
            nav = root / "navmesh.json"
            write_nav(nav, [*yard, *stairs, *balcony, *roof])
            output = root / "output"
            with redirect_stdout(io.StringIO()):
                exporter.generate(package, descriptor, output, nav)
            definition = json.loads((output / "pack/ArenaMapPort_Prison.jsonc").read_text(encoding="utf-8"))
            receipt = json.loads((output / "receipt.json").read_text())
            self.assertEqual(definition["MapInternalNames"], ["arena_prison"])
            self.assertEqual(definition["DisplayName"], "Arena: Fort — ground plan")
            self.assertEqual(definition["CoordinateRotation"], 0)
            self.assertEqual(list(definition["Layers"]), ["Ground Floor"])
            layer = definition["Layers"]["Ground Floor"]
            self.assertEqual(layer["ImageBounds"], definition["Bounds"])
            self.assertEqual(layer["ImagePath"], "Maps/ArenaMapPort_Prison/Layers/Ground.svg")
            self.assertEqual([p["Position"] for p in definition["StaticMarkers"]],
                             [{"x": 1.45, "y": 1.15, "z": 4.17}, {"x": -12.5, "y": -99.95, "z": -.42}])
            self.assertEqual(receipt["bounds_xz"], [-86, -116, 48, 12])
            # courtyard 30 x 100 + stairs 6 x 10 + balcony 14 x 10; the detached roof adds nothing
            self.assertAlmostEqual(receipt["native_walkable_area_m2"], 3200, delta=5)
            svg = (output / "pack/Layers/Ground.svg").read_text()
            self.assertIn('viewBox="0 0 134 128"', svg)
            self.assertIn('id="arena-north-marker"', svg)

    def test_the_3d_selection_keeps_the_stairs_and_drops_the_roof(self):
        yard = [*quad(-30, 0, -100, -50, -.4), *quad(-30, 0, -50, -40, -.4), *quad(-30, 0, -40, 0, -.4)]
        stairs = quad(0, 6, -50, -40, -.4, 4.15)
        roof = quad(-30, 0, -100, 0, 7.5)
        with tempfile.TemporaryDirectory() as temporary:
            nav = Path(temporary) / "navmesh.json"
            write_nav(nav, [*yard, *stairs, *roof])
            selected = exporter.native_triangles(nav, (-1.8, 8.5), (-7.88, -.4, -54.29))
        self.assertEqual(len(selected), 8)
        self.assertAlmostEqual(selected[:, :, 1].max(), 4.15)


@unittest.skipIf(exporter is None or not HAVE_REAL_DATA, "needs the optional cartography dependencies and the ignored Prison package and NavMesh export")
class FortRealDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = exporter.MAP_PROFILES["arena_prison"]
        cls.ai = json.loads((REPO / "tools/maps/prison.ai.json").read_text())
        cls.exits = json.loads((REPO / "tools/maps/prison.exits.json").read_text())["exits"]
        cls.bots = json.loads((REPO / "tools/maps/prison.bots.json").read_text())
        cls.modes = json.loads((REPO / "tools/maps/prison.modes.json").read_text())

    def test_native_export_has_the_built_triangle_count(self):
        data = json.loads(NAVMESH.read_text(encoding="utf-8"))
        self.assertEqual(len(data["indices"]) // 3, 8031)

    def test_every_arena_core_selects_the_same_3d_component(self):
        selections = []
        for core in self.ai["core_points"]:
            chosen = exporter.native_triangles(NAVMESH, (-1e9, 1e9), core["position"])
            selections.append((len(chosen), round(sum(exporter.Polygon(t[:, (0, 2)]).area for t in chosen), 1)))
            self.assertEqual(len(chosen), 2284)
        self.assertEqual(len(self.ai["core_points"]), 10)
        self.assertEqual(set(selections), {(2284, 4162.1)})

    def test_height_band_keeps_the_whole_component(self):
        full = exporter.native_triangles(NAVMESH, (-1e9, 1e9), self.profile["connected_anchor"])
        banded = exporter.native_triangles(NAVMESH, self.profile["heights"], self.profile["connected_anchor"])
        self.assertEqual(len(banded), len(full))
        self.assertAlmostEqual(float(full[:, :, 1].min()), -1.70, places=2)
        self.assertAlmostEqual(float(full[:, :, 1].max()), 8.35, places=2)

    def test_every_row_and_exit_lies_on_the_component_and_inside_the_drawing(self):
        from shapely.geometry import Point
        from shapely.ops import unary_union
        chosen = exporter.native_triangles(NAVMESH, self.profile["heights"], self.profile["connected_anchor"])
        shape = unary_union([exporter.Polygon(t[:, (0, 2)]) for t in chosen])
        points = [r["position"] for r in self.bots["player_spawns"]] + [r["position"] for r in self.bots["bot_spawns"]]
        points += [m["position"] for side in self.modes["spawn_markers"].values() for m in side]
        points += [e["position"] for e in self.exits]
        self.assertEqual(len(points), 46)
        x0, z0, x1, z1 = self.profile["bounds"]
        for x, y, z in points:
            self.assertTrue(x0 + 3 <= x <= x1 - 3 and z0 + 3 <= z <= z1 - 3, (x, z))
            self.assertLess(shape.distance(Point(x, z)), .5, (x, z))
        bx0, bz0, bx1, bz1 = shape.bounds
        self.assertGreaterEqual(bz0 - z0, 3)
        self.assertGreaterEqual(bx0 - x0, 3)
        self.assertGreaterEqual(x1 - bx1, 3)
        self.assertGreaterEqual(z1 - bz1, 3)

    def test_generation_matches_sidecars_and_stays_far_below_the_vertex_guard(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "output"
            with redirect_stdout(io.StringIO()):
                exporter.generate(PACKAGE, REPO / "tools/maps/prison.json", output, NAVMESH)
            definition = json.loads((output / "pack/ArenaMapPort_Prison.jsonc").read_text(encoding="utf-8"))
            receipt = json.loads((output / "receipt.json").read_text())
            self.assertEqual([m["Text"] for m in definition["StaticMarkers"]], [e["name"] for e in self.exits])
            for marker, source in zip(definition["StaticMarkers"], self.exits):
                x, y, z = source["position"]
                self.assertEqual(marker["Position"], {"x": x, "y": z, "z": y})
            self.assertEqual(definition["Bounds"], {"Min": {"x": -86, "y": -116}, "Max": {"x": 48, "y": 12}})
            self.assertEqual(receipt["bounds_xz"], [-86, -116, 48, 12])
            self.assertEqual(receipt["door_poses"]["rows"], 2)
            self.assertEqual(receipt["door_poses"]["matched_rows"], 2)
            # Block measured 2.63 Unity vertices per path point (26,771 for 10,175); the guard is 65,500.
            self.assertLess(receipt["svg_points"], 16000)
            self.assertLess(receipt["svg_points"] * 3, 65500)
            self.assertIn('viewBox="0 0 134 128"', (output / "pack/Layers/Ground.svg").read_text())
            if ACCEPTED.is_dir():
                self.assertEqual((output / "pack/ArenaMapPort_Prison.jsonc").read_bytes(),
                                 (ACCEPTED / "ArenaMapPort_Prison.jsonc").read_bytes())
                self.assertEqual((output / "pack/Layers/Ground.svg").read_bytes(),
                                 (ACCEPTED / "Layers/Ground.svg").read_bytes())


if __name__ == "__main__":
    unittest.main()
