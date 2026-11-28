"""Portable synthetic source/target fixtures; no extracted game data in the tests."""
from copy import deepcopy
import hashlib
import math
from pathlib import Path
import struct
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extract"))
import extract_ballistics as B
from common_ids import HardExtractError


def f32(number):
    return struct.unpack("<f", struct.pack("<f", number))[0]


def presets(material_offset=0, target=False):
    names = ["None", "MetalThin", "WoodThin", "Concrete", "Glass", "Cardboard", "Cardboard_MedPen"]
    if target:
        names = [names[i] for i in (0, 4, 3, 2, 1, 5, 6)]
    source_ids = {"None": 0, "MetalThin": 101, "WoodThin": 102, "Concrete": 103, "Glass": 104, "Cardboard": 105}
    result = []
    for index, name in enumerate(names):
        canonical = name.split("_")[0]
        values = [0., 0., 0., 0., 0., 0.] if name == "None" else [12., .25, .375, .5, .625, .75]
        result.append({"index": index, "name": name, "material_id": source_ids[canonical] + material_offset,
                       "values": dict(zip(B.VALUE_FIELDS, values)), "depend_on_scale": False})
    return result


def table_bytes(rows, prefix=b"TEST" * 3):
    data = bytearray(prefix + struct.pack("<i", len(rows)))
    for row in rows:
        name = row["name"].encode("ascii")
        data += struct.pack("<i", len(name)) + name
        data += b"\0" * (-len(data) % 4)
        data += struct.pack("<ii6fiiiii", row["material_id"], 6,
                            *[row["values"][f] for f in B.VALUE_FIELDS], 0, 0, 2, 2, 4)
    return bytes(data)


def contract():
    return {"schema_version": 1, "source_presets": B.parse_preset_table(table_bytes(presets())),
            "target_presets": B.parse_preset_table(table_bytes(presets(500, target=True)))}


def raw(owner=10, enabled=True, material=102, preset=2, values=None, name=b"", hit=0, net=0, surface=0):
    if values is None:
        values = [2.5, .125, .25, .375, .5, .625]  # intentional per-object preset override
    result = bytearray(struct.pack("<iqB3xiqi", 0, owner, int(enabled), 1, 99, len(name)) + name)
    result += b"\0" * (-len(result) % 4)
    result += struct.pack("<5i6f", surface, preset, net, hit, material, *values)
    return bytes(result)


def fixture(active=False, enabled=True, collider_enabled=False, trigger=True, role=0):
    source_raw = raw(enabled=enabled, material=104 if role else 102, preset=4 if role else 2,
                     hit=role, net=77 if role else 0)
    script = NS(path_id=99, read_typetree=lambda: {"m_ClassName": "BallisticCollider", "m_Namespace": "EFT.Ballistics"})
    reader = NS(path_id=20, type=NS(name="MonoBehaviour"), get_raw_data=lambda: source_raw,
                parse_monobehaviour_head=lambda: NS(m_Script=script, m_GameObject=NS(path_id=10)))
    tree = {"m_IsActive": active, "m_Component": [{"component": {"m_PathID": p}} for p in (20, 30)]}
    owner = NS(path_id=10, type=NS(name="GameObject"), read_typetree=lambda: tree)
    physics_tree = {"m_Enabled": collider_enabled, "m_IsTrigger": trigger}
    collider = NS(path_id=30, type=NS(name="BoxCollider"), read_typetree=lambda: physics_tree)
    file = NS(name="level100", objects={10: owner, 20: reader, 30: collider})
    scene = {"scene_name": "Synthetic", "objects": [{"id": "10", "name": "same name",
              "active": active, "parent_id": None, "components": [
                  {"type": "BoxCollider", "enabled": collider_enabled, "is_trigger": trigger, "size": [1, 2, 3]}]}]}
    return file, scene, source_raw, tree, physics_tree


class BallisticsTests(unittest.TestCase):
    def test_preset_parser_extracts_bounded_named_table(self):
        result = B.parse_preset_table(table_bytes(presets()))
        self.assertEqual(result["offset"], 12)
        self.assertEqual(result["presets"], presets())
        self.assertEqual(result["byte_length"], len(table_bytes(presets())) - 12)

    def test_unknown_scale_curve_and_ambiguous_tables_fail_closed(self):
        encoded = table_bytes(presets(), b"")
        mutated = bytearray(encoded)
        # None has a four-byte name: dependOnScale is at offset 44 from first row.
        struct.pack_into("<i", mutated, 44, 1)
        for payload in (bytes(mutated), encoded + encoded, encoded[:-1], b"random data"):
            with self.subTest(length=len(payload)), self.assertRaises(HardExtractError):
                B.parse_preset_table(payload)

    def test_canonical_names_map_different_numeric_ids_and_reordered_presets(self):
        file, scene, source_raw, _, _ = fixture()
        self.assertEqual(B.augment_scene(scene, file, contract()), 1)
        component = scene["objects"][0]["components"][-1]
        self.assertEqual((component["material"], component["target_material_id"], component["target_preset_id"]),
                         ("WoodThin", 602, 3))
        self.assertEqual(component["source"]["material_id"], 102)
        self.assertEqual(component["source"]["preset_id"], 2)
        self.assertEqual(component["source"]["raw_sha256"], hashlib.sha256(source_raw).hexdigest())

    def test_per_collider_override_survives_and_states_remain_unchanged(self):
        file, scene, _, _, _ = fixture(enabled=False)
        original = deepcopy(scene)
        B.augment_scene(scene, file, contract())
        owner = scene["objects"][0]
        result = owner["components"].pop()
        self.assertEqual(scene, original)
        self.assertFalse(result["enabled"])
        self.assertEqual(result["values"], dict(zip(B.VALUE_FIELDS, [2.5, .125, .25, .375, .5, .625])))
        self.assertNotEqual(result["values"], contract()["source_presets"]["presets"][2]["values"])

    def test_variant_preset_is_not_a_material_enum(self):
        file, scene, _, _, _ = fixture()
        file.objects[20].get_raw_data = lambda: raw(material=105, preset=6)
        B.augment_scene(scene, file, contract())
        c = scene["objects"][0]["components"][-1]
        self.assertEqual((c["preset_name"], c["material"], c["target_material_id"]),
                         ("Cardboard_MedPen", "Cardboard", 605))

    def test_legacy_preset_and_window_provenance_are_preserved(self):
        file, scene, _, _, _ = fixture(role=2)
        file.objects[20].get_raw_data = lambda: raw(material=104, preset=-900, hit=2, net=77)
        B.augment_scene(scene, file, contract())
        c = scene["objects"][0]["components"][-1]
        self.assertIsNone(c["preset_name"])
        self.assertEqual(c["target_preset_id"], -900)
        self.assertEqual((c["source"]["hit_type_id"], c["source"]["net_id"]), (2, 77))
        self.assertNotIn("WindowBreaker", str(c))

    def test_idempotent_matching_second_pass_and_conflicting_duplicate(self):
        file, scene, _, _, _ = fixture()
        B.augment_scene(scene, file, contract())
        original = deepcopy(scene)
        self.assertEqual(B.augment_scene(scene, file, contract()), 0)
        self.assertEqual(scene, original)
        scene["objects"][0]["components"][-1]["values"]["penetration_level"] = 999
        with self.assertRaisesRegex(HardExtractError, "conflicting existing"):
            B.augment_scene(scene, file, contract())

    def test_nonempty_mono_name_alignment(self):
        decoded = B.decode_payload(raw(name=b"abcde"))
        self.assertEqual(decoded["owner_id"], 10)
        self.assertEqual(decoded["values"]["penetration_level"], 2.5)

    def test_unknown_or_truncated_layout_rejected(self):
        for payload in (b"", raw()[:-4], raw() + b"\0\0\0\0"):
            with self.assertRaises(HardExtractError):
                B.decode_payload(payload)

    def test_nonfinite_or_invalid_probabilities_rejected(self):
        for value in (math.nan, math.inf, -0.125, 1.125):
            with self.subTest(value=value), self.assertRaises(HardExtractError):
                B.decode_payload(raw(values=[5, value, .25, .25, .25, .25]))

    def test_unrecognized_material_preset_role_and_stale_sound_are_rejected(self):
        cases = ({"material": 999}, {"preset": 999}, {"preset": 1}, {"hit": 5},
                 {"net": 5}, {"surface": 99})
        for kwargs in cases:
            file, scene, _, _, _ = fixture()
            file.objects[20].get_raw_data = lambda k=kwargs: raw(**k)
            with self.subTest(kwargs=kwargs), self.assertRaises(HardExtractError):
                B.augment_scene(scene, file, contract())
            self.assertEqual(len(scene["objects"][0]["components"]), 1)

    def test_reviewed_preset_material_pair_imports_as_authored_and_others_still_fail(self):
        # Bowl 2026-10-18: two Guardian_Tower fence colliders carry the preset Chainfence over the material MetalThin.
        # Only the reviewed pair passes, imported exactly as authored (material from the payload, preset by name).
        # Iceberg 2026-10-30: the eight cement-bag 'concrete' colliders carry the preset Gravel over the material Concrete.
        # Autoservice 2026-11-08: the six 'rabble' colliders of the logan_wheel props (level62) carry the preset Pebbles over the material Rubber.
        self.assertEqual(B.REVIEWED_PRESET_MATERIAL_PAIRS,
                         frozenset({("Chainfence", "MetalThin"), ("Gravel", "Concrete"), ("Pebbles", "Rubber")}))
        file, scene, _, _, _ = fixture()
        file.objects[20].get_raw_data = lambda: raw(preset=1)  # preset MetalThin (id 101) over material WoodThin (102)
        with self.assertRaises(HardExtractError):
            B.augment_scene(scene, file, contract())
        original = B.REVIEWED_PRESET_MATERIAL_PAIRS
        B.REVIEWED_PRESET_MATERIAL_PAIRS = frozenset({("MetalThin", "WoodThin")})
        try:
            self.assertEqual(B.augment_scene(scene, file, contract()), 1)
        finally:
            B.REVIEWED_PRESET_MATERIAL_PAIRS = original
        component = scene["objects"][0]["components"][-1]
        self.assertEqual((component["material"], component["preset_name"]), ("WoodThin", "MetalThin"))
        self.assertEqual(component["target_preset_id"], 4)  # the target table lists MetalThin at index 4

    @staticmethod
    def place(scene, scene_name, path):
        """Rename the fixture's owner (id 10) into the hierarchy ``path`` of ``scene_name`` (ancestors get ids 11, 12, ...)."""
        names = path.split("/")
        scene["scene_name"] = scene_name
        owner = scene["objects"][0]
        owner["name"] = names[-1]
        parent = None
        for number, name in enumerate(reversed(names[:-1])):
            ancestor = {"id": str(11 + number), "name": name, "active": owner["active"], "parent_id": None, "components": []}
            scene["objects"].append(ancestor)
            (owner if parent is None else parent)["parent_id"] = ancestor["id"]
            parent = ancestor
        return scene

    def test_glass_over_metalthin_is_reviewed_for_the_four_cradle_colliders_only(self):
        # Yard 2026-11-20: the four 'Decor_metal_02_A_BALLISTIC_metalthin' colliders under DOORS/Construction_Cradle_02 carry the preset
        # Glass over the material MetalThin. The pair is scoped to those four owners (scene name + hierarchy path), never global.
        self.assertNotIn(("Glass", "MetalThin"), B.REVIEWED_PRESET_MATERIAL_PAIRS)
        scene_name = "Arena_Yard_TeamFight_DesignStuff"
        keys = sorted(k for k in B.REVIEWED_OWNER_PAIRS if k[0].startswith("Arena_Yard"))  # Yard's rows only; the other maps' rows have their own tests
        self.assertEqual(len(keys), 4)
        self.assertTrue(all(k[0] == scene_name and k[1].startswith(
            "DOORS/Construction_Cradle_02/Construction_Cradle_02_A/Construction_Cradle_02 Group/Decor_metal_02_A")
            and k[1].endswith("/Decor_metal_02_A_BALLISTIC_metalthin") for k in keys))
        self.assertEqual({k[1].split("/")[-2] for k in keys},
                         {"Decor_metal_02_A", "Decor_metal_02_A (1)", "Decor_metal_02_A (2)", "Decor_metal_02_A (3)"})
        self.assertTrue(all(B.REVIEWED_OWNER_PAIRS[k] == frozenset({("Glass", "MetalThin")}) for k in keys))
        for scene_key, path in keys:
            file, scene, _, _, _ = fixture()
            file.objects[20].get_raw_data = lambda: raw(material=101, preset=4)  # Glass preset (104) over MetalThin (101)
            self.place(scene, scene_key, path)
            with self.subTest(path=path):
                self.assertEqual(B.augment_scene(scene, file, contract()), 1)
                component = scene["objects"][0]["components"][-1]
                self.assertEqual((component["material"], component["preset_name"]), ("MetalThin", "Glass"))
        # The same payload anywhere else still fails: another scene, another path, a sibling name outside the four.
        scene_key, path = keys[0]
        for other_scene, other_path in ((("Arena_Yard", path)), (scene_name, path.replace("A (1)/", "A (9)/")),
                                        (scene_name, path.replace("Cradle_02_A/", "Cradle_02_B/")), (scene_name, "Other/leaf")):
            file, scene, _, _, _ = fixture()
            file.objects[20].get_raw_data = lambda: raw(material=101, preset=4)
            self.place(scene, other_scene, other_path)
            original = deepcopy(scene)
            with self.subTest(other=(other_scene, other_path)), self.assertRaisesRegex(HardExtractError, "preset/material disagreement"):
                B.augment_scene(scene, file, contract())
            self.assertEqual(scene, original)

    def test_three_reviewed_physics_less_owners_are_left_out_and_every_other_one_still_fails(self):
        # Yard 2026-11-20: Pipe_broken_LOD0 (level72) and the two video_player_LOD0 (level310) are render-only meshes with an inert
        # BallisticCollider. They are left out of the package; the pin is scene name + hierarchy path, and a physics-less owner
        # anywhere else (or with another name) fails closed as before.
        reviewed = sorted(k for k in B.REVIEWED_PHYSICS_LESS_OWNERS if k[0].startswith("Arena_Yard"))  # Yard's rows only
        self.assertEqual([k[0] for k in reviewed], ["Arena_Yard", "Arena_Yard_TeamFight", "Arena_Yard_TeamFight"])
        self.assertEqual([k[1].split("/")[-1] for k in reviewed], ["Pipe_broken_LOD0", "video_player_LOD0", "video_player_LOD0"])
        for scene_key, path in reviewed:
            file, scene, _, tree, _ = fixture()
            tree["m_Component"] = [{"component": {"m_PathID": 20}}]
            scene["objects"][0]["components"] = []
            self.place(scene, scene_key, path)
            with self.subTest(path=path):
                self.assertEqual(B.augment_scene(scene, file, contract()), 0)
                self.assertEqual(scene["objects"][0]["components"], [])
        for scene_key, path in (("Arena_Yard", reviewed[1][1]), ("Arena_Yard_TeamFight", reviewed[0][1]),
                                ("Arena_Yard", reviewed[0][1] + " (1)"), ("Arena_Yard", "x/video_player_LOD0")):
            file, scene, _, tree, _ = fixture()
            tree["m_Component"] = [{"component": {"m_PathID": 20}}]
            scene["objects"][0]["components"] = []
            self.place(scene, scene_key, path)
            with self.subTest(other=(scene_key, path)), self.assertRaisesRegex(HardExtractError, "owner physics or state differ"):
                B.augment_scene(scene, file, contract())
        # An owner on a reviewed path that does carry a collider is imported normally (the rule never hides a real collider).
        file, scene, _, _, _ = fixture()
        self.place(scene, *reviewed[0])
        self.assertEqual(B.augment_scene(scene, file, contract()), 1)

    def test_lamp_glass_role_imports_as_plain_glass_and_other_lamp_roles_fail(self):
        # Iceberg 2026-10-30: car lights and industrial lamps carry EHitType.Lamp (1) with network id 0 on Glass.
        self.assertTrue(B.reviewed_hit_role(1, 0, "Glass"))
        self.assertTrue(B.reviewed_hit_role(2, 77, "Glass"))
        self.assertTrue(B.reviewed_hit_role(0, 0, "WoodThin"))
        for hit, net, material in ((1, 5, "Glass"), (1, 0, "MetalThin"), (2, 0, "Glass"), (3, 0, "Glass"),
                                   (4, 0, "Glass"), (5, 0, "Glass"), (0, 7, "Glass")):
            with self.subTest(hit=hit, net=net, material=material):
                self.assertFalse(B.reviewed_hit_role(hit, net, material))
        file, scene, _, _, _ = fixture(role=2)
        file.objects[20].get_raw_data = lambda: raw(material=104, preset=-900, hit=1, net=0)
        self.assertEqual(B.augment_scene(scene, file, contract()), 1)
        c = scene["objects"][0]["components"][-1]
        self.assertEqual(c["material"], "Glass")
        self.assertEqual((c["source"]["hit_type_id"], c["source"]["net_id"]), (1, 0))
        file, scene, _, _, _ = fixture(role=2)
        file.objects[20].get_raw_data = lambda: raw(material=104, preset=-900, hit=1, net=9)
        with self.assertRaises(HardExtractError):
            B.augment_scene(scene, file, contract())

    def test_changed_active_or_physics_state_fails_before_mutation(self):
        for change in ("active", "collider_enabled", "trigger", "missing_physics"):
            file, scene, _, _, _ = fixture()
            if change == "active":
                scene["objects"][0]["active"] = True
            elif change == "missing_physics":
                scene["objects"][0]["components"] = []
            else:
                key = "enabled" if change == "collider_enabled" else "is_trigger"
                scene["objects"][0]["components"][0][key] = not scene["objects"][0]["components"][0][key]
            original = deepcopy(scene)
            with self.subTest(change=change), self.assertRaises(HardExtractError):
                B.augment_scene(scene, file, contract())
            self.assertEqual(scene, original)

    def test_a_ballistic_component_on_an_owner_without_a_physical_collider_fails_closed(self):
        # AirPit's level38 has four of these (video_player_LOD0). The plain augmenter must keep refusing
        # them; scene_select.ScopedFile hides and records them for partial scenes (test_scene_select).
        file, scene, _, tree, _ = fixture()
        tree["m_Component"] = [{"component": {"m_PathID": 20}}]
        scene["objects"][0]["components"] = []
        with self.assertRaisesRegex(HardExtractError, "owner physics or state differ"):
            B.augment_scene(scene, file, contract())
        self.assertEqual(scene["objects"][0]["components"], [])

    def test_owner_missing_or_unlinked_component_fails(self):
        file, scene, _, tree, _ = fixture()
        tree["m_Component"] = [{"component": {"m_PathID": 30}}]
        with self.assertRaisesRegex(HardExtractError, "not linked"):
            B.augment_scene(scene, file, contract())
        scene["objects"] = []
        with self.assertRaisesRegex(HardExtractError, "missing or duplicate"):
            B.augment_scene(scene, file, contract())

    def test_second_invalid_component_does_not_partially_append_first(self):
        file, scene, _, _, _ = fixture()
        second = deepcopy(file.objects[20])
        second.path_id = 21
        second.get_raw_data = lambda: raw(owner=999)
        file.objects[21] = second
        original = deepcopy(scene)
        with self.assertRaises(HardExtractError):
            B.augment_scene(scene, file, contract())
        self.assertEqual(scene, original)

    def test_unknown_or_inconsistent_named_preset_mapping_rejected(self):
        for mutation in ("missing", "different_material", "ambiguous_canonical"):
            c = contract()
            if mutation == "missing":
                c["target_presets"]["presets"].pop()
            elif mutation == "different_material":
                c["target_presets"]["presets"][-1]["material_id"] = 602
            else:
                c["source_presets"]["presets"][2]["material_id"] = 101
            with self.subTest(mutation=mutation), self.assertRaises(HardExtractError):
                B._bindings(c)

    def test_malformed_contract_types_fail_closed(self):
        for field, value in (("index", True), ("name", None), ("material_id", True),
                             ("material_id", -1), ("values", []), ("depend_on_scale", 0)):
            c = contract()
            c["source_presets"]["presets"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(HardExtractError):
                B._bindings(c)
        for value in (True, "0", None, 1e300):
            c = contract()
            c["target_presets"]["presets"][0]["values"]["penetration_level"] = value
            with self.subTest(value=value), self.assertRaises(HardExtractError):
                B._bindings(c)
        for c in ({"schema_version": True}, {"schema_version": 1},
                  {"schema_version": 1, "source_presets": {"presets": []}}):
            with self.subTest(contract=c), self.assertRaises(HardExtractError):
                B._bindings(c)

    def test_numeric_activation_and_physics_flags_are_not_booleans(self):
        for key in ("active", "enabled", "is_trigger"):
            file, scene, _, _, _ = fixture()
            target = scene["objects"][0] if key == "active" else scene["objects"][0]["components"][0]
            target[key] = int(target[key])
            original = deepcopy(scene)
            with self.subTest(key=key), self.assertRaises(HardExtractError):
                B.augment_scene(scene, file, contract())
            self.assertEqual(scene, original)

    def test_unrelated_or_null_script_is_ignored_and_broken_reference_fails(self):
        file, scene, _, _, _ = fixture()
        file.objects[20].parse_monobehaviour_head = lambda: NS(m_Script=NS(path_id=0))
        self.assertEqual(B.augment_scene(scene, file, contract()), 0)
        file.objects[20].parse_monobehaviour_head = lambda: NS(m_Script=NS(path_id=1,
            read_typetree=lambda: {"m_ClassName": "", "m_Namespace": ""}))
        self.assertEqual(B.augment_scene(scene, file, contract()), 0)
        file.objects[20].parse_monobehaviour_head = lambda: NS(m_Script=NS(path_id=1, read_typetree=lambda: {}))
        with self.assertRaisesRegex(HardExtractError, "cannot resolve MonoScript"):
            B.augment_scene(scene, file, contract())

    def test_load_contract_uses_only_explicit_source_and_target_paths(self):
        tables = [contract()["source_presets"], contract()["target_presets"]]
        with patch.object(B, "_read_presets", side_effect=tables) as read:
            result = B.load_contract("source-root", "target-root")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual([c.args for c in read.call_args_list], [("source-root",), ("target-root",)])


if __name__ == "__main__":
    unittest.main()
