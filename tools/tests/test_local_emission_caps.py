"""Local emission caps (2026-11-30; ArenaMapPort.Shared/ArenaMapDescriptor.cs LocalEmissionCaps, tools/maps/<stem>.json local_emission_caps, the validator
function validate_map_descriptors.local_emission_cap_errors; the client repair follows in LocalEmissionCapRepairs): Iceberg's two Chalet_chandelier_01
objects at the east spawn are capped at their own emission level 2.6, per renderer slot, because their material (Sanatorium_Emissive_Orange) is shared
with 157 floor spot lamps. Three groups:

  * the validator on synthetic sidecars (repository only): shape rules and the row-by-row mirror with the registry, in both directions, through the
    real parser of the real ArenaMapDescriptor.cs;
  * the census of every map sidecar: only Iceberg has a group;
  * the extracted package (skipped without work/extract/iceberg-native-v2; ARENAMAPPORT_WORK_DIR overrides the work directory): each row names exactly
    one node of its scene at its position, the two nodes differ, and below them lie exactly eight emissive renderer slots of the one shared material.
"""
import copy
import glob
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_map_descriptors as VD  # noqa: E402
from test_iceberg_emission_cap import level  # noqa: E402

MAPS = REPO / "tools" / "maps"
PACKAGE = WORK / "extract" / "iceberg-native-v2"
HAVE_PACKAGE = (PACKAGE / "scenes" / "Arena_Sanatorium.json").is_file() and (PACKAGE / "materials").is_dir()
CHANDELIER = "SBG_Arena_Sanatorium_Main/OO/RESPAWN_OUTDOOR/Chalet_chandelier_01"
MAP_CAP = 4.6          # Iceberg's emission_cap
GROUP_CAP = 2.6        # the lead's start value from host pictures, 2026-11-30


def iceberg() -> dict:
    return json.loads((MAPS / "iceberg.json").read_text(encoding="utf-8"))


def registry_rows(map_json: dict) -> list:
    """The registry's side the way the validator's parser spells it: the sidecar's own groups (a deep copy)."""
    return copy.deepcopy(map_json.get("local_emission_caps", []))


def run_validator(read_map) -> tuple:
    output = StringIO()
    with patch.object(sys, "argv", ["validate_map_descriptors.py"]), patch.object(VD, "load_map", side_effect=read_map), \
            redirect_stdout(output), redirect_stderr(output):
        code = VD.main()
    return code, output.getvalue()


class SidecarTests(unittest.TestCase):
    def test_iceberg_has_the_one_group_and_no_other_map_has_any(self):
        groups = {}
        for path in sorted(glob.glob(str(MAPS / "*.json"))):
            if len(Path(path).name.split(".")) != 2:
                continue                                                                      # <stem>.doors.json and the other sidecars of a stem
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if "key" in data:
                groups[Path(path).stem] = data.get("local_emission_caps", [])
        self.assertGreaterEqual(len(groups), 9)
        self.assertEqual({stem for stem, rows in groups.items() if rows}, {"iceberg"})
        [group] = groups["iceberg"]
        self.assertEqual(group["name"], "SpawnChandeliers")
        self.assertEqual(group["cap"], GROUP_CAP)
        self.assertLess(group["cap"], MAP_CAP)
        self.assertEqual([row["at"] for row in group["objects"]], [[84.68, 7.52, -93.7], [84.68, 7.5, -86.03]])
        for row in group["objects"]:
            self.assertEqual((row["scene"], row["path"]), ("Arena_Sanatorium", CHANDELIER))

    def test_the_validator_accepts_the_repository(self):
        code, text = run_validator(VD.load_map)
        self.assertEqual(code, 0, text)

    def test_the_real_registry_parses_and_equals_the_sidecar(self):
        data = iceberg()
        self.assertEqual(VD.local_emission_cap_errors(data, registry_rows(data)), [])


class ShapeTests(unittest.TestCase):
    def errors(self, mutate, registry="same"):
        data = iceberg()
        rows = registry_rows(data)
        mutate(data)
        return VD.local_emission_cap_errors(data) if registry is None else VD.local_emission_cap_errors(data, rows if registry == "same" else registry)

    def test_the_real_sidecar_and_a_map_without_the_key_are_valid(self):
        self.assertEqual(VD.local_emission_cap_errors(iceberg()), [])
        self.assertEqual(VD.local_emission_cap_errors({"all_scene_names": ["A"]}), [])
        self.assertEqual(VD.local_emission_cap_errors({"all_scene_names": ["A"]}, None), [])
        self.assertEqual(VD.local_emission_cap_errors({"all_scene_names": ["A"]}, []), [])

    def test_a_bad_name_is_rejected(self):
        for bad in ("", "1Chandelier", "Spawn Chandeliers", "Spawn_Chandeliers", "Spawn-1", "Spawn\n", None, 7, "Ä"):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["name"] = bad
            with self.subTest(name=bad):
                self.assertTrue(any("name must be" in e for e in self.errors(mutate, None)), repr(bad))
        for good in ("A", "Spawn2", "x9"):
            def mutate(data, good=good):
                data["local_emission_caps"][0]["name"] = good
            with self.subTest(name=good):
                self.assertEqual(self.errors(mutate, None), [])

    def test_a_duplicate_name_is_rejected(self):
        def mutate(data):
            data["local_emission_caps"].append(copy.deepcopy(data["local_emission_caps"][0]))
            data["local_emission_caps"][1]["objects"][0]["at"] = [0.0, 0.0, 0.0]
            data["local_emission_caps"][1]["objects"][1]["at"] = [1.0, 0.0, 0.0]
        self.assertTrue(any("duplicate name" in e for e in self.errors(mutate, None)))

    def test_a_cap_that_is_not_a_finite_number_above_zero_is_rejected(self):
        for bad in (0, 0.0, -1, -0.5, float("nan"), float("inf"), 100.5, "2.6", None, True, [2.6]):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["cap"] = bad
            with self.subTest(cap=bad):
                self.assertTrue(any("cap must be" in e for e in self.errors(mutate, None)), repr(bad))
        for good in (0.01, 1, 2.6, 100):
            def mutate(data, good=good):
                data["local_emission_caps"][0]["cap"] = good
            with self.subTest(cap=good):
                self.assertEqual(self.errors(mutate, None), [])

    def test_empty_or_malformed_objects_are_rejected(self):
        for bad in ([], None, {}, "x"):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["objects"] = bad
            with self.subTest(objects=bad):
                self.assertTrue(any("objects must be a non-empty array" in e for e in self.errors(mutate, None)), repr(bad))

        def extra_key(data):
            data["local_emission_caps"][0]["objects"][0]["lod"] = 0
        self.assertTrue(any("exactly the keys scene, path, at" in e for e in self.errors(extra_key, None)))

        def extra_group_key(data):
            data["local_emission_caps"][0]["scale"] = 1
        self.assertTrue(any("exactly the keys name, cap, objects" in e for e in self.errors(extra_group_key, None)))

        def not_a_list(data):
            data["local_emission_caps"] = {"name": "x"}
        self.assertTrue(any("must be an array of groups" in e for e in self.errors(not_a_list, None)))

    def test_a_scene_the_map_does_not_import_is_rejected(self):
        for bad in ("Arena_Equator", "", None):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["objects"][0]["scene"] = bad
            with self.subTest(scene=bad):
                self.assertTrue(any("is not a scene of the map" in e for e in self.errors(mutate, None)), repr(bad))

    def test_a_bad_path_is_rejected(self):
        for bad in ("", "/A/B", "A/B/", "A//B", " A", "A/ B", None, 3):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["objects"][0]["path"] = bad
            with self.subTest(path=bad):
                self.assertTrue(any("path must be a hierarchy path" in e for e in self.errors(mutate, None)), repr(bad))

    def test_a_bad_position_is_rejected(self):
        for bad in ([1, 2], [1, 2, 3, 4], [1, 2, float("nan")], [1, 2, float("inf")], [1, "2", 3], [True, 2, 3], None, "x", 5):
            def mutate(data, bad=bad):
                data["local_emission_caps"][0]["objects"][0]["at"] = bad
            with self.subTest(at=bad):
                self.assertTrue(any("at must be three finite numbers" in e for e in self.errors(mutate, None)), repr(bad))

    def test_the_same_object_twice_is_rejected_and_two_objects_of_one_path_are_not(self):
        def same(data):
            objects = data["local_emission_caps"][0]["objects"]
            objects[1]["at"] = [objects[0]["at"][0] + 0.03, objects[0]["at"][1], objects[0]["at"][2]]
        self.assertTrue(any("the same object as" in e for e in self.errors(same, None)))

        def other_group(data):
            group = copy.deepcopy(data["local_emission_caps"][0])
            group["name"] = "Second"
            data["local_emission_caps"].append(group)
        self.assertTrue(any("the same object as" in e for e in self.errors(other_group, None)), "across groups too")

        def apart(data):
            objects = data["local_emission_caps"][0]["objects"]
            objects[1]["at"] = [objects[0]["at"][0] + 0.2, objects[0]["at"][1], objects[0]["at"][2]]
        self.assertEqual(self.errors(apart, None), [])
        self.assertEqual(self.errors(lambda data: None, None), [])                            # the real two rows, one path, 7.7 m apart

    def test_a_mismatch_with_the_registry_is_an_error_in_both_directions(self):
        data = iceberg()
        want = registry_rows(data)
        self.assertEqual(VD.local_emission_cap_errors(data, want), [])
        # the registry has no group, the sidecar has one
        self.assertTrue(any("mismatch" in e for e in VD.local_emission_cap_errors(data, None)))
        self.assertTrue(any("mismatch" in e for e in VD.local_emission_cap_errors(data, [])))
        # the registry has a group, the sidecar has none
        without = {key: value for key, value in data.items() if key != "local_emission_caps"}
        self.assertTrue(any("mismatch" in e for e in VD.local_emission_cap_errors(without, want)))
        # every field of the registry's group, one at a time
        for change in (lambda g: g.update(name="Other"), lambda g: g.update(cap=2.7),
                       lambda g: g["objects"][0].update(at=[84.68, 7.52, -93.71]), lambda g: g["objects"][1].update(path="A/B"),
                       lambda g: g["objects"][1].update(scene="Arena_Sanatorium_Light"), lambda g: g["objects"].reverse(),
                       lambda g: g["objects"].pop()):
            registry = registry_rows(data)
            change(registry[0])
            self.assertTrue(any("mismatch" in e for e in VD.local_emission_cap_errors(data, registry)), registry)
        # a registry entry that is not an ArenaLocalEmissionCap literal
        self.assertTrue(any("is not an ArenaLocalEmissionCap literal" in e for e in VD.local_emission_cap_errors(data, ["x"])))

    def test_main_rejects_a_drift_on_either_side_through_the_real_registry_parser(self):
        original = VD.load_map
        cases = (("iceberg.json", lambda d: d["local_emission_caps"][0].update(cap=3.0)),
                 ("iceberg.json", lambda d: d["local_emission_caps"][0]["objects"][0].update(at=[84.7, 7.52, -93.7])),
                 ("iceberg.json", lambda d: d.pop("local_emission_caps")),                    # the registry has a group the sidecar lost
                 ("airpit.json", lambda d: d.update(local_emission_caps=copy.deepcopy(iceberg()["local_emission_caps"]))))   # a sidecar group the registry lacks
        for file, change in cases:
            def read_map(path, file=file, change=change):
                data = original(path)
                if path.name == file:
                    change(data)
                return data

            with self.subTest(file=file):
                code, text = run_validator(read_map)
                self.assertEqual(code, 1, text)
                self.assertIn("local_emission_caps", text)


def world_nodes(scene: dict) -> dict:
    """{id: (object, world position)} of a package scene, through the parent chain (local rotation and scale applied)."""
    objects = {o["id"]: o for o in scene["objects"]}
    cache: dict = {}

    def qmul(a, b):
        x1, y1, z1, w1 = a
        x2, y2, z2, w2 = b
        return (w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2)

    def rotate(q, v):
        x, y, z, w = q
        return qmul(qmul(q, (v[0], v[1], v[2], 0.0)), (-x, -y, -z, w))[:3]

    def world(o):
        i = o["id"]
        if i in cache:
            return cache[i]
        local = o.get("local_position", [0, 0, 0])
        rotation = tuple(o.get("local_rotation", [0, 0, 0, 1]))
        scale = o.get("local_scale", [1, 1, 1])
        parent = objects.get(o.get("parent_id"))
        if parent is None:
            cache[i] = (tuple(local), rotation, tuple(scale))
        else:
            parent_position, parent_rotation, parent_scale = world(parent)
            offset = rotate(parent_rotation, [local[k] * parent_scale[k] for k in range(3)])
            cache[i] = (tuple(offset[k] + parent_position[k] for k in range(3)), qmul(parent_rotation, rotation),
                        tuple(parent_scale[k] * scale[k] for k in range(3)))
        return cache[i]

    return {i: (o, world(o)[0]) for i, o in objects.items()}


def hierarchy_path(objects: dict, o: dict) -> str:
    names = [o["name"]]
    while o.get("parent_id") in objects:
        o = objects[o["parent_id"]]
        names.append(o["name"])
    return "/".join(reversed(names))


def slots(o: dict) -> list:
    """The non-empty material ids of the object's MeshRenderer components, one per renderer slot."""
    return [m for c in o.get("components", []) if c["type"] == "MeshRenderer" for m in (c.get("material_ids") or []) if m]


@unittest.skipUnless(HAVE_PACKAGE, "needs work/extract/iceberg-native-v2 (ARENAMAPPORT_WORK_DIR)")
class IcebergPackageTests(unittest.TestCase):
    _cache = None

    @classmethod
    def data(cls):
        if cls._cache is None:
            scenes = {}
            for path in glob.glob(str(PACKAGE / "scenes" / "*.json")):
                scene = json.loads(Path(path).read_text(encoding="utf-8"))
                scenes[Path(path).stem] = world_nodes(scene)
            materials = {}
            for path in glob.glob(str(PACKAGE / "materials" / "*.json")):
                materials[Path(path).stem] = json.loads(Path(path).read_text(encoding="utf-8"))
            cls._cache = (scenes, materials)
        return cls._cache

    def resolve(self):
        scenes, _ = self.data()
        [group] = iceberg()["local_emission_caps"]
        nodes = []
        for row in group["objects"]:
            nodes_of_scene = scenes[row["scene"]]
            objects = {i: o for i, (o, _) in nodes_of_scene.items()}
            candidates = [i for i, (o, position) in nodes_of_scene.items()
                          if o["name"] == row["path"].rsplit("/", 1)[-1] and hierarchy_path(objects, o) == row["path"]]
            near = [i for i in candidates
                    if sum((a - b) ** 2 for a, b in zip(nodes_of_scene[i][1], row["at"])) <= VD.LOCAL_EMISSION_AT_TOLERANCE ** 2]
            self.assertEqual(len(candidates), 2, f"the path repeats: {len(candidates)} candidates")
            self.assertEqual(len(near), 1, f"{row['at']}: {len(near)} node(s) within {VD.LOCAL_EMISSION_AT_TOLERANCE} m")
            nodes.append((row["scene"], near[0]))
        return nodes

    def subtree_slots(self, scene_name: str, root_id: str) -> list:
        scenes, _ = self.data()
        objects = {i: o for i, (o, _) in scenes[scene_name].items()}
        found = []
        for i, o in objects.items():
            node, ancestor = o, o
            while ancestor is not None:
                if ancestor["id"] == root_id:
                    found.extend(slots(node))
                    break
                ancestor = objects.get(ancestor.get("parent_id"))
        return found

    def test_each_row_names_exactly_one_node_and_the_two_nodes_differ(self):
        nodes = self.resolve()
        self.assertEqual(len(nodes), 2)
        self.assertNotEqual(nodes[0], nodes[1])

    def test_below_the_two_nodes_lie_eight_emissive_slots_of_the_one_shared_material(self):
        _, materials = self.data()
        emissive = []
        for scene_name, node_id in self.resolve():
            for material_id in self.subtree_slots(scene_name, node_id):
                found = level(materials[material_id])
                if found is not None:
                    emissive.append((material_id, found))
        self.assertEqual(len(emissive), 8, emissive)
        self.assertEqual({material_id for material_id, _ in emissive}, {"d52be16e9d5d8091"})
        material = materials["d52be16e9d5d8091"]
        self.assertEqual(material["source_name"], "Sanatorium_Emissive_Orange")
        family, value = emissive[0][1]
        self.assertEqual(family, "Power")
        self.assertAlmostEqual(value, 6.7925, delta=0.001)
        # after the map's cap the slot stands at min(level, 4.6): above the group's cap, so the local cap lowers it
        self.assertGreater(min(value, MAP_CAP), GROUP_CAP)

    def test_the_material_is_shared_with_157_other_slots_which_is_why_the_cap_is_per_object(self):
        scenes, _ = self.data()
        inside = {(scene_name, node_id) for scene_name, node_id in self.resolve()}
        total = sum(slots(o).count("d52be16e9d5d8091") for nodes in scenes.values() for o, _ in nodes.values())
        in_subtrees = sum(self.subtree_slots(scene_name, node_id).count("d52be16e9d5d8091") for scene_name, node_id in inside)
        self.assertEqual(in_subtrees, 8)
        self.assertEqual(total - in_subtrees, 157)


if __name__ == "__main__":
    unittest.main()
