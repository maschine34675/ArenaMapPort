"""The one list of maps with Arena area lights (release 1.0.0, user decision 2026-11-29) and every place that must agree with it.

validate_map_descriptors.AREALIGHT_MAP_KEYS is the list; the sidecars' has_area_lights and the C# descriptor's HasAreaLights (both held equal to it by
arealight_errors), the distribution validator's required file set, the packer's rules and required files, the extractor's table (extract_arealights.SCENES)
and the client build's staging target are each pinned to it here, so adding a map to one of them without the others fails a test instead of a raid.
The C# side (the descriptor-set test, the model, the source pins) is owned by ArenaMapPort.Server.Tests."""
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for folder in ("validate", "release", "extract"):
    sys.path.insert(0, str(REPO / "tools" / folder))

import extract_arealights as A  # noqa: E402
import make_release_zips as release  # noqa: E402
import validate_distribution as VDIST  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

KEYS = ("arena_equator", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_railwaystation")
NONE = ("arena_bay5", "arena_prison")
REGISTRY = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")
CSPROJ = (REPO / "ArenaMapPort.Client" / "ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
NOSTAGE = (REPO / "tools" / "tests" / "DynamicMapsNoStage.targets").read_text(encoding="utf-8")


def sidecars():
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in VD.map_descriptor_paths(REPO / "tools" / "maps")}


class ListAgreementTests(unittest.TestCase):
    def test_the_list_is_the_seven_maps_in_registry_order(self):
        self.assertEqual(VD.AREALIGHT_MAP_KEYS, KEYS)
        self.assertEqual([k for k in VD.RELEASE_MAP_KEYS if k in VD.AREALIGHT_MAP_KEYS], list(KEYS))
        self.assertEqual([k for k in VD.RELEASE_MAP_KEYS if k not in VD.AREALIGHT_MAP_KEYS], list(NONE))

    def test_every_reader_of_the_list_agrees(self):
        self.assertIs(VDIST.AREALIGHT_MAP_KEYS, VD.AREALIGHT_MAP_KEYS)
        self.assertIs(release.AREALIGHT_MAP_KEYS, VD.AREALIGHT_MAP_KEYS)
        self.assertEqual(sorted(A.SCENES), sorted(VD.AREALIGHT_MAP_KEYS))
        self.assertEqual(sorted(A.EXPECTED_CENSUS), sorted(VD.AREALIGHT_MAP_KEYS))
        self.assertEqual(sorted(A.NO_AREA_LIGHTS), sorted(NONE))

    def test_the_sidecar_flag_is_true_for_exactly_the_listed_maps(self):
        documents = sidecars()
        self.assertEqual(len(documents), 14)
        for stem, document in documents.items():
            with self.subTest(sidecar=stem):
                self.assertEqual(document.get("has_area_lights", False), document["key"] in VD.AREALIGHT_MAP_KEYS)
                if "has_area_lights" in document:
                    self.assertIs(type(document["has_area_lights"]), bool)

    def test_the_extractor_scenes_are_scenes_of_the_sidecar(self):
        documents = {d["key"]: d for d in sidecars().values()}
        for key, scenes in A.SCENES.items():
            names = set(documents[key]["all_scene_names"])
            for scene in scenes.values():
                self.assertIn(scene, names, f"{key}: {scene}")


class StagingTargetTests(unittest.TestCase):
    def target(self):
        start = CSPROJ.index('<Target Name="ArenaMapPortStageAreaLights"')
        return CSPROJ[start:CSPROJ.index("</Target>", start)]

    def test_the_client_csproj_stages_exactly_the_seven_files(self):
        body = self.target()
        self.assertEqual(body.count("<ArenaMapPortAreaLightFile Include="), 7)
        for key in KEYS:
            self.assertIn(key + "\\arealights.json\"><MapKey>" + key + "</MapKey>", body)
        for key in NONE:
            self.assertNotIn(key, body)

    def test_it_runs_after_the_dist_copy_in_release_and_dllonly_builds_alike(self):
        body = self.target()
        self.assertIn('AfterTargets="ArenaMapPortDistCopy"', body)
        self.assertIn("Condition=\"'$(Configuration)'=='Release'\"", body)
        self.assertNotIn("ArenaMapPortDllOnly", body)

    def test_a_missing_input_is_an_error_naming_the_extractor_and_stale_files_are_pruned(self):
        body = self.target()
        self.assertIn("<Error Condition=\"!Exists('%(ArenaMapPortAreaLightFile.Identity)')\"", body)
        self.assertIn("python tools/extract/extract_arealights.py --map %(ArenaMapPortAreaLightFile.MapKey) --output work/extract/arealights/%(ArenaMapPortAreaLightFile.MapKey)", body)
        self.assertIn("<Delete Files=\"@(ArenaMapPortAreaLightStale)\"", body)

    def test_the_offline_adapter_build_has_the_empty_twin(self):
        self.assertIn('<Target Name="ArenaMapPortStageAreaLights" />', NOSTAGE)


class MirrorCheckTests(unittest.TestCase):
    """arealight_errors: the sidecar flag, the descriptor's HasAreaLights and AREALIGHT_MAP_KEYS must say the same."""

    def entries(self, text=REGISTRY):
        return VD.registry_entries(text)

    def test_the_real_sidecars_and_descriptors_agree(self):
        entries = self.entries()
        documents = sidecars()
        for stem, name in (("equator", "Equator"), ("airpit", "AirPit"), ("bowl", "Bowl"), ("iceberg", "Iceberg"), ("autoservice", "AutoService"),
                           ("yard", "Yard"), ("railwaystation", "RailwayStation"), ("bay5", "Bay5"), ("prison", "Prison")):
            with self.subTest(map=name):
                self.assertEqual(VD.arealight_errors(documents[stem], entries[name]), [])
                self.assertEqual(bool(VD.cs_bool(entries[name], "HasAreaLights")), documents[stem]["key"] in KEYS)

    def test_a_descriptor_without_the_flag_for_a_listed_map_is_a_mismatch(self):
        entries = self.entries()
        documents = sidecars()
        errors = VD.arealight_errors(documents["bowl"], {k: v for k, v in entries["Bowl"].items() if k != "HasAreaLights"})
        self.assertTrue(any("HasAreaLights False" in e for e in errors), errors)

    def test_the_four_error_shapes_on_synthetic_inputs(self):
        yes, no = {"HasAreaLights": ("localref", "true")}, {"HasAreaLights": ("localref", "false")}
        listed, unlisted = {"key": "arena_yard"}, {"key": "arena_bay5"}
        self.assertEqual(VD.arealight_errors({**listed, "has_area_lights": True}, yes), [])
        self.assertEqual(VD.arealight_errors(unlisted, {}), [])
        self.assertEqual(VD.arealight_errors({**unlisted, "has_area_lights": False}, no), [])
        self.assertTrue(any("sidecar False" in e for e in VD.arealight_errors({**listed, "has_area_lights": False}, yes)))
        self.assertTrue(any("sidecar True" in e and "HasAreaLights False" in e for e in VD.arealight_errors({**listed, "has_area_lights": True}, no)))
        self.assertTrue(any("does not list" in e for e in VD.arealight_errors({**unlisted, "has_area_lights": True}, yes)))
        self.assertTrue(any("lists" in e for e in VD.arealight_errors(listed, {})))
        self.assertEqual(VD.arealight_errors({**listed, "has_area_lights": 1}, yes), ["has_area_lights must be a boolean (omit it for the default false)"])


if __name__ == "__main__":
    unittest.main()
