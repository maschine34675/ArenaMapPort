"""Railway Station's reviewed ballistic rules (release 1.0.0 Phase A item 3, 2026-11-28; the pattern of Yard's tests in test_ballistics.py).

Two rules, both scoped by SCENE NAME and HIERARCHY PATH of the owner and never by id or globally:

  * 18 owner pairs (preset over payload material) in extract_ballistics.REVIEWED_OWNER_PAIRS;
  * 8 physics-less owners (render-only 'Pipe_fixed_LOD0' meshes) in extract_ballistics.REVIEWED_PHYSICS_LESS_OWNERS, mirrored independently in
    tools/validate/validate_native_features.py.

Synthetic fixtures only (the helpers of test_ballistics.py); no Arena data is read.
"""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extract"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validate"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_ballistics as B
import validate_native_features as V
from common_ids import HardExtractError
import test_ballistics as TB

TRAIN = ("Arena_Train", "Arena_Train_TeamFight")
# preset name -> index in the synthetic source table; payload material ids follow the same names
NAMES = ["None", "MetalThin", "WoodThin", "Concrete", "Glass", "Plastic", "WoodThick", "MetalThick"]
IDS = {"None": 0, "MetalThin": 101, "WoodThin": 102, "Concrete": 103, "Glass": 104, "Plastic": 106, "WoodThick": 107, "MetalThick": 108}


def table(offset=0, order=None):
    names = order or NAMES
    rows = []
    for index, name in enumerate(names):
        values = [0., 0., 0., 0., 0., 0.] if name == "None" else [12., .25, .375, .5, .625, .75]
        rows.append({"index": index, "name": name, "material_id": IDS[name] + (offset if name != "None" else 0),
                     "values": dict(zip(B.VALUE_FIELDS, values)), "depend_on_scale": False})
    return rows


def contract():
    target_order = [NAMES[i] for i in (0, 4, 3, 2, 1, 5, 6, 7)]
    return {"schema_version": 1, "source_presets": B.parse_preset_table(TB.table_bytes(table())),
            "target_presets": B.parse_preset_table(TB.table_bytes(table(500, target_order)))}


def rows(scene_name):
    return sorted(k for k in B.REVIEWED_OWNER_PAIRS if k[0] == scene_name)


def run(scene_name, path, preset, material):
    file, scene, _, _, _ = TB.fixture()
    file.objects[20].get_raw_data = lambda: TB.raw(material=IDS[material], preset=NAMES.index(preset))
    TB.BallisticsTests.place(scene, scene_name, path)
    return file, scene


class ReviewedOwnerPairsTests(unittest.TestCase):
    PAIRS = {("MetalThin", "Glass"): 10, ("WoodThin", "Concrete"): 5, ("WoodThick", "Plastic"): 2, ("MetalThick", "WoodThick"): 1}

    def reviewed(self):
        return {k: v for k, v in B.REVIEWED_OWNER_PAIRS.items() if k[0] in TRAIN}

    def test_the_four_pairs_are_scoped_and_not_in_the_global_list(self):
        for pair in self.PAIRS:
            self.assertNotIn(pair, B.REVIEWED_PRESET_MATERIAL_PAIRS)
        reviewed = self.reviewed()
        self.assertEqual(len(reviewed), 18)
        counts = {}
        for pairs in reviewed.values():
            self.assertEqual(len(pairs), 1)
            (pair,) = pairs
            counts[pair] = counts.get(pair, 0) + 1
        self.assertEqual(counts, self.PAIRS)

    def test_scenes_and_leaf_names_agree_with_the_payload_material(self):
        # the owner name carries '<prop>_BALLISTIC_<material>' and the suffix is the PAYLOAD material (the preset is the odd field)
        reviewed = self.reviewed()
        self.assertEqual(sum(1 for k in reviewed if k[0] == "Arena_Train"), 15)
        self.assertEqual(sum(1 for k in reviewed if k[0] == "Arena_Train_TeamFight"), 3)
        for (scene, path), (pair,) in reviewed.items():
            prefix = "SBG_Arena_Train_Main/" if scene == "Arena_Train" else "SBG_Arena_Train_TeamFight/"
            self.assertTrue(path.startswith(prefix), path)
            self.assertEqual(path.rsplit("_BALLISTIC_", 1)[1].lower(), pair[1].lower(), path)
        names = {path.split("/")[-2] for (scene, path) in reviewed if scene == "Arena_Train"}
        self.assertEqual(names, {"Train_ceiling_light_01" + n for n in ("", " (1)", " (2)", " (3)", " (7)", " (8)", " (9)", " (10)", " (11)", " (12)")}
                         | {"Train_cabinet" + n for n in ("", " (1)", " (2)", " (3)", " (4)")})

    def test_every_listed_owner_imports_with_its_pair(self):
        for scene_name, path in self.reviewed():
            (preset, material), = B.REVIEWED_OWNER_PAIRS[(scene_name, path)]
            file, scene = run(scene_name, path, preset, material)
            with self.subTest(scene=scene_name, path=path):
                self.assertEqual(B.augment_scene(scene, file, contract()), 1)
                component = scene["objects"][0]["components"][-1]
                self.assertEqual((component["material"], component["preset_name"]), (material, preset))

    def test_the_same_payload_anywhere_else_still_fails(self):
        scene_name, path = rows("Arena_Train")[0]
        (preset, material), = B.REVIEWED_OWNER_PAIRS[(scene_name, path)]
        for other_scene, other_path in (
                ("Arena_Train_TeamFight", path),                                  # another scene, same path
                ("Arena_Yard", path),                                             # a scene of another map
                (scene_name, path.replace("Enterance/", "Entrance/")),            # another path
                (scene_name, path.replace("_BALLISTIC_", "_BALLISTIC2_")),        # another leaf
                (scene_name, "Other/leaf"),
                (scene_name, path.rsplit("/", 2)[-2] + "/" + path.rsplit("/", 1)[-1])):  # the same leaf pair without its ancestors
            file, scene = run(other_scene, other_path, preset, material)
            original = deepcopy(scene)
            with self.subTest(other=(other_scene, other_path)), self.assertRaisesRegex(HardExtractError, "preset/material disagreement"):
                B.augment_scene(scene, file, contract())
            self.assertEqual(scene, original)

    def test_a_listed_path_with_another_pair_still_fails(self):
        # the rule allows exactly the reviewed pair of the owner, not any disagreement
        scene_name, path = rows("Arena_Train")[0]
        for preset, material in (("WoodThin", "Glass"), ("Glass", "MetalThin"), ("MetalThin", "Concrete")):
            file, scene = run(scene_name, path, preset, material)
            with self.subTest(pair=(preset, material)), self.assertRaisesRegex(HardExtractError, "preset/material disagreement"):
                B.augment_scene(scene, file, contract())

    def test_a_listed_owner_that_agrees_needs_no_rule(self):
        scene_name, path = rows("Arena_Train")[0]
        file, scene = run(scene_name, path, "Glass", "Glass")
        self.assertEqual(B.augment_scene(scene, file, contract()), 1)


class PhysicsLessOwnersTests(unittest.TestCase):
    BASE = "SBG_Arena_Train_Main/OO/UNDERGROUND_CROSSING_OO/PROPS/SET_DRESS/"

    def reviewed(self):
        return sorted(k for k in B.REVIEWED_PHYSICS_LESS_OWNERS if k[0].startswith("Arena_Train"))

    def test_eight_pipe_fixed_owners_without_a_fifth(self):
        reviewed = self.reviewed()
        self.assertEqual(len(reviewed), 8)
        self.assertEqual({k[0] for k in reviewed}, {"Arena_Train"})
        self.assertEqual({k[1].split("/")[-2] for k in reviewed},
                         {"Pipe_fixed" + n for n in ("", " (1)", " (2)", " (3)", " (4)", " (6)", " (7)", " (8)")})
        self.assertTrue(all(k[1].startswith(self.BASE) and k[1].endswith("/Pipe_fixed_LOD0") for k in reviewed))

    def test_the_extractor_skips_them_and_nothing_else(self):
        for scene_name, path in self.reviewed():
            file, scene, _, tree, _ = TB.fixture()
            tree["m_Component"] = [{"component": {"m_PathID": 20}}]
            scene["objects"][0]["components"] = []
            TB.BallisticsTests.place(scene, scene_name, path)
            with self.subTest(path=path):
                self.assertEqual(B.augment_scene(scene, file, TB.contract()), 0)
                self.assertEqual(scene["objects"][0]["components"], [])
        scene_name, path = self.reviewed()[0]
        for other_scene, other_path in (("Arena_Train_TeamFight", path), ("Arena_Yard", path), (scene_name, path.replace("Pipe_fixed (1)", "Pipe_fixed (5)")),
                                        (scene_name, path.replace("SET_DRESS/", "SET_DRESS2/")), (scene_name, "x/Pipe_fixed_LOD0")):
            file, scene, _, tree, _ = TB.fixture()
            tree["m_Component"] = [{"component": {"m_PathID": 20}}]
            scene["objects"][0]["components"] = []
            TB.BallisticsTests.place(scene, other_scene, other_path)
            with self.subTest(other=(other_scene, other_path)), self.assertRaisesRegex(HardExtractError, "owner physics or state differ"):
                B.augment_scene(scene, file, TB.contract())
        # a listed path that does carry a collider is imported normally: the rule never hides a real collider
        file, scene, _, _, _ = TB.fixture()
        TB.BallisticsTests.place(scene, *self.reviewed()[0])
        self.assertEqual(B.augment_scene(scene, file, TB.contract()), 1)

    def test_the_validator_keeps_the_same_eight_independently(self):
        mine = {row for row in V.REVIEWED_PHYSICS_LESS_OWNERS if row[0].startswith("Arena_Train")}
        self.assertEqual(mine, set(self.reviewed()))
        self.assertIsNot(V.REVIEWED_PHYSICS_LESS_OWNERS, B.REVIEWED_PHYSICS_LESS_OWNERS)
        # the validator literal is typed out, not computed from the extractor's: a typo on either side fails the equality above

    def test_the_validator_rule_is_scoped_to_scene_path_and_a_missing_collider(self):
        scene, path = self.reviewed()[0]
        self.assertTrue(V.is_reviewed_physics_less_owner(scene, path, False))
        self.assertFalse(V.is_reviewed_physics_less_owner(scene, path, True))
        self.assertFalse(V.is_reviewed_physics_less_owner("Arena_Train_TeamFight", path, False))
        self.assertFalse(V.is_reviewed_physics_less_owner(scene, path.replace("Pipe_fixed (1)", "Pipe_fixed (5)"), False))
        self.assertFalse(V.is_reviewed_physics_less_owner(scene, "Pipe_fixed_LOD0", False))
        self.assertFalse(V.is_reviewed_physics_less_owner("Arena_Yard", path, False))

    def test_the_yard_rows_are_untouched(self):
        self.assertEqual(len([k for k in V.REVIEWED_PHYSICS_LESS_OWNERS if k[0].startswith("Arena_Yard")]), 3)
        self.assertEqual(len([k for k in B.REVIEWED_PHYSICS_LESS_OWNERS if k[0].startswith("Arena_Yard")]), 3)
        self.assertEqual(len([k for k in B.REVIEWED_OWNER_PAIRS if k[0].startswith("Arena_Yard")]), 4)


if __name__ == "__main__":
    unittest.main()
