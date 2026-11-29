"""Synthetic MultiFlare serialization checks; no proprietary source fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extract"))
import extract_multiflare as M


def string(value):
    raw = value.encode()
    return struct.pack("<i", len(raw)) + raw + b"\0" * (-len(raw) % 4)


def header(enabled=1, name=""):
    return struct.pack("<iqB3xiq", 0, 50, enabled, 1, 60) + string(name)


def light(**changes):
    p = dict(enabled=1, total_scale=.5, total_alpha=.75, cull_distance=500,
             scale=(2, 1), alpha=.8, color=(1, .5, .1, 1), flare_type=2,
             min_dist=.1, max_dist=40, min_scale=2.5, max_scale=1,
             min_alpha=3, max_alpha=.3, tex_id=0)
    p.update(changes)
    return (header(p["enabled"]) + struct.pack("<3fi", p["total_scale"], p["total_alpha"], p["cull_distance"], 1)
            + struct.pack("<2ff4fi6fi", *p["scale"], p["alpha"], *p["color"], p["flare_type"],
                          p["min_dist"], p["max_dist"], p["min_scale"], p["max_scale"],
                          p["min_alpha"], p["max_alpha"], p["tex_id"]))


def settings(extra=1, material_id=44, capacity=2048, blind=1, atlas_id=21):
    raw = header() + struct.pack("<iq", 4, atlas_id)
    for c in (capacity, 512, 256):
        raw += struct.pack("<iiqff", c, 4, material_id, blind, 1)
    return raw + struct.pack("<ifff", 5, .5, .25, extra)


def atlas(rect=(.5, .25, .25, .25)):
    return header(name="Test Atlas") + struct.pack("<i", 1) + string("Test Element") + struct.pack("<4f", *rect)


def graph():
    s = M.decode_settings(settings())
    s.pop("atlas_pointer")
    s["active_in_hierarchy"] = True
    for k in ("normal_batch", "noise_batch", "overlap_batch"):
        s[k].pop("material_pointer")
        s[k]["material_id"] = "m"
    l = M.decode_light(light())
    l.update(id="l", scene="Arena_Equator_Lighting", active_in_hierarchy=True,
             transform_chain=[dict(position=[1, 2, 3], rotation=[0, 0, 0, 1], scale=[1, 1, 1], active_self=True, layer=0)])
    return dict(schema_version=1, map_key="arena_equator", settings=s, atlas=M.decode_atlas(atlas()),
                materials=[dict(id="m", shader="Custom/multiFlare", textures=[dict(texture_id="t")])],
                textures=[dict(id="t", file="textures/test.bin", width=8, height=8, mip_count=4, format=25, byte_count=112)],
                lights=[l])


class MultiFlareExtractionTests(unittest.TestCase):
    def test_light_preserves_all_fields_including_new_source_cull_distance(self):
        d = M.decode_light(light())
        self.assertEqual(len(light()), 108)
        self.assertEqual((d["total_scale"], d["total_alpha"], d["cull_distance"]), (.5, .75, 500))
        f = d["flares"][0]
        self.assertEqual(f["scale"], [2, 1])
        self.assertEqual(f["flare_type"], 2)
        self.assertAlmostEqual(f["color"][2], .1)
        self.assertEqual((f["min_scale"], f["max_scale"], f["min_alpha"]), (2.5, 1, 3))
        self.assertAlmostEqual(f["max_alpha"], .3)
        self.assertEqual(f["tex_id"], 0)

    def test_disabled_light_is_preserved(self):
        self.assertFalse(M.decode_light(light(enabled=0))["enabled"])

    def test_source_settings_preserve_all_three_batches_and_extension(self):
        d = M.decode_settings(settings())
        self.assertEqual(len(settings()), 132)
        self.assertEqual(d["atlas_pointer"], dict(fileId=4, pathId=21))
        self.assertEqual(d["normal_batch"]["capacity"], 2048)
        self.assertEqual(d["noise_batch"]["capacity"], 512)
        self.assertEqual(d["overlap_batch"]["search_range"], .5)
        self.assertEqual(d["overlap_batch"]["max_scale_multiplier"], .25)
        self.assertEqual(d["source_extra_scalar"], 1)

    def test_exact_consumption_rejects_missing_or_unknown_bytes(self):
        for decoder, raw in ((M.decode_light, light()), (M.decode_settings, settings()), (M.decode_atlas, atlas())):
            for altered in (raw[:15], raw[:-1], raw+b"\0\0\0\0"):
                with self.subTest(decoder=decoder.__name__, length=len(altered)), self.assertRaises(ValueError):
                    decoder(altered)

    def test_old_target_layout_cannot_be_mistaken_for_source_layout(self):
        raw = light()
        with self.assertRaises(ValueError):
            M.decode_light(raw[:40]+raw[44:])

    def test_invalid_light_values_fail_closed(self):
        for change in (dict(total_scale=-1), dict(total_alpha=2), dict(cull_distance=0), dict(alpha=float("nan")),
                       dict(max_dist=.05), dict(min_scale=-1), dict(min_scale=0), dict(min_alpha=0), dict(flare_type=1), dict(tex_id=-1),
                       dict(enabled=2), dict(color=(1, 1, 1, float("inf")))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                M.decode_light(light(**change))

    def test_unconfirmed_settings_extensions_and_dangling_refs_rejected(self):
        for change in (dict(extra=.5), dict(extra=float("nan")), dict(material_id=0),
                       dict(atlas_id=0), dict(capacity=0), dict(blind=2)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                M.decode_settings(settings(**change))

    def test_atlas_rect_and_names_preserved(self):
        d = M.decode_atlas(atlas())
        self.assertEqual(d["name"], "Test Atlas")
        self.assertEqual(d["containers"], [dict(name="Test Element", rect=[.5, .25, .25, .25])])

    def test_invalid_atlas_rectangles_rejected(self):
        for rect in ((0, 0, 0, 1), (-.1, 0, 1, 1), (.9, 0, .2, 1), (0, 0, 1, float("nan"))):
            with self.subTest(rect=rect), self.assertRaises(ValueError):
                M.decode_atlas(atlas(rect))

    def test_bc7_chain_keeps_small_mips_as_whole_blocks(self):
        self.assertEqual(M.texture_byte_count(8, 8, 4, 25), 64+16+16+16)
        self.assertEqual(M.texture_byte_count(1024, 1024, 1, 25), 1048576)
        self.assertEqual(M.texture_byte_count(1024, 1024, 11, 25), 1398128)

    def test_unknown_texture_formats_and_invalid_mip_counts_rejected(self):
        for args in ((8, 8, 4, 12), (0, 8, 1, 25), (8, 8, 5, 25), (8, 8, 0, 25)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                M.texture_byte_count(*args)

    def test_valid_graph_and_inactive_ancestors(self):
        d = graph()
        M.validate_graph(d)
        d["lights"][0]["active_in_hierarchy"] = False
        d["lights"][0]["transform_chain"][0]["active_self"] = False
        M.validate_graph(d)

    def test_graph_rejects_duplicate_identity_and_dangling_edges(self):
        for action in (lambda d: d["lights"].append(deepcopy(d["lights"][0])),
                       lambda d: d["settings"]["noise_batch"].update(material_id="missing"),
                       lambda d: d["materials"][0]["textures"][0].update(texture_id="missing"),
                       lambda d: d["lights"][0]["flares"][0].update(tex_id=1)):
            d = graph()
            action(d)
            with self.assertRaises(ValueError):
                M.validate_graph(d)

    def test_graph_rejects_bad_transforms_activity_and_shader(self):
        for action in (lambda d: d["lights"][0].update(active_in_hierarchy=False),
                       lambda d: d["lights"][0]["transform_chain"][0].update(rotation=[0, 0, 0, 0]),
                       lambda d: d["lights"][0]["transform_chain"][0].update(scale=[1, 0, 1]),
                       lambda d: d["lights"][0].update(scene="unowned"),
                       lambda d: d["materials"][0].update(shader="unknown")):
            d = graph()
            action(d)
            with self.assertRaises(ValueError):
                M.validate_graph(d)

    def test_graph_rejects_corrupt_texture_shape_and_output_path(self):
        for changes in (dict(byte_count=64), dict(file="../test.bin"), dict(file="textures/../../test.bin")):
            d = graph()
            d["textures"][0].update(changes)
            with self.assertRaises(ValueError):
                M.validate_graph(d)


class InactiveLightRuleAndBowlPinTests(unittest.TestCase):
    """2026-10-18: Bowl joins; its six StreetLampFlareDistant lights are inactive and carry min 50 > max 15."""

    @staticmethod
    def bowl_graph(inactive_inverted=6, active=4):
        d = graph()
        d["map_key"] = "arena_bowl"
        template = d["lights"][0]
        lights = []
        for i in range(active):
            l = deepcopy(template)
            l.update(id=f"active{i}", scene="Arena_Bowl_Light")
            lights.append(l)
        for i in range(inactive_inverted):
            l = deepcopy(template)
            l.update(id=f"inactive{i}", scene="Arena_Bowl_Light", active_in_hierarchy=False)
            l["transform_chain"][0]["active_self"] = False
            l["flares"][0].update(min_dist=50.0, max_dist=15.0)
            lights.append(l)
        d["lights"] = lights
        return d

    def test_light_is_active_needs_enabled_component_and_active_chain(self):
        for enabled, in_hierarchy, expected in ((True, True, True), (True, False, False),
                                                (False, True, False), (False, False, False)):
            with self.subTest(enabled=enabled, in_hierarchy=in_hierarchy):
                self.assertIs(M.light_is_active(dict(enabled=enabled, active_in_hierarchy=in_hierarchy)), expected)

    def test_inverted_range_is_accepted_only_on_inactive_lights(self):
        inverted = dict(min_dist=50.0, max_dist=15.0)
        self.assertEqual(M.decode_light(light(enabled=0, **inverted))["flares"][0]["min_dist"], 50.0)
        self.assertEqual(M.decode_light(light(**inverted), in_hierarchy=False)["flares"][0]["max_dist"], 15.0)
        self.assertEqual(M.decode_light(light(enabled=0, **inverted), in_hierarchy=False)["enabled"], False)
        for kwargs in ({}, dict(in_hierarchy=True)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                M.decode_light(light(**inverted), **kwargs)
        for equal in (dict(min_dist=15.0, max_dist=15.0), dict(min_dist=0.0, max_dist=0.0)):
            with self.subTest(equal=equal), self.assertRaises(ValueError):
                M.decode_light(light(**equal))

    def test_inactive_lights_keep_every_other_requirement(self):
        for change in (dict(total_scale=-1), dict(total_alpha=2), dict(cull_distance=0), dict(alpha=float("nan")),
                       dict(min_dist=-1), dict(max_dist=-1), dict(min_scale=-1), dict(min_scale=0), dict(min_alpha=0),
                       dict(flare_type=1), dict(tex_id=-1), dict(color=(1, 1, 1, float("inf")))):
            with self.subTest(change=change, case="disabled component"), self.assertRaises(ValueError):
                M.decode_light(light(enabled=0, **change))
            with self.subTest(change=change, case="inactive chain"), self.assertRaises(ValueError):
                M.decode_light(light(**change), in_hierarchy=False)

    def test_graph_accepts_bowl_shaped_inactive_inversions_and_activity_follows_the_chain(self):
        d = self.bowl_graph()
        M.validate_graph(d)
        self.assertEqual(sum(M.light_is_active(l) for l in d["lights"]), 4)
        disabled = self.bowl_graph(inactive_inverted=0)
        disabled["lights"][0]["enabled"] = False  # component off, chain active: still inactive
        disabled["lights"][0]["flares"][0].update(min_dist=50.0, max_dist=15.0)
        M.validate_graph(disabled)

    def test_graph_rejects_inverted_range_on_a_light_the_runtime_would_consume(self):
        d = self.bowl_graph(inactive_inverted=0)
        d["lights"][0]["flares"][0].update(min_dist=50.0, max_dist=15.0)
        with self.assertRaises(ValueError):
            M.validate_graph(d)
        # An inverted range does not excuse a hierarchy flag that contradicts the transform chain.
        d = self.bowl_graph()
        d["lights"][-1]["active_in_hierarchy"] = True
        with self.assertRaises(ValueError):
            M.validate_graph(d)

    def test_graph_still_checks_the_rest_of_an_inactive_light(self):
        for change in (lambda f: f.update(min_scale=0), lambda f: f.update(tex_id=5), lambda f: f.update(max_dist=-2.0)):
            d = self.bowl_graph()
            change(d["lights"][-1]["flares"][0])
            with self.assertRaises(ValueError):
                M.validate_graph(d)

    def test_every_supported_map_has_scenes_matching_its_sidecar_and_a_census_pin(self):
        maps = Path(__file__).resolve().parents[1] / "maps"
        self.assertEqual(set(M.SCENES), set(M.EXPECTED_CENSUS))
        for key, scenes in M.SCENES.items():
            sidecar = json.loads((maps / (key.removeprefix("arena_") + ".json")).read_text(encoding="utf-8"))
            with self.subTest(map=key):
                self.assertEqual(set(sidecar["all_scene_names"]), set(scenes.values()))
                self.assertEqual(len(set(scenes)), len(scenes))
                lights, active, flares, active_flares = M.EXPECTED_CENSUS[key]
                self.assertTrue(0 < active <= lights and 0 < active_flares <= flares)

    def test_bowl_pins_scene_table_and_census(self):
        self.assertEqual(M.SCENES["arena_bowl"], {
            41: "Arena_Bowl", 43: "Arena_Bowl_DesignStuff", 44: "Arena_Bowl_Scripts", 45: "Arena_Bowl_Light",
            46: "Arena_Bowl_Building", 47: "Arena_Bowl_TeamFight", 48: "Arena_Bowl_TeamFight_DesignStuff",
            95: "Arena_Bowl_Grass"})
        self.assertEqual(M.EXPECTED_CENSUS["arena_bowl"], (28, 4, 130, 20))
        # The two accepted maps keep their original pins.
        self.assertEqual(M.EXPECTED_CENSUS["arena_equator"], (28, 25, 48, 33))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bay5"], (25, 24, 116, 111))
        self.assertEqual(set(M.SCENES["arena_equator"]), {51, 53, 54, 55, 57, 58})
        self.assertEqual(set(M.SCENES["arena_bay5"]), {79, 80, 81, 82, 83, 84, 85, 86, 88, 89})

    def test_graph_scene_ownership_is_per_map(self):
        d = self.bowl_graph()
        d["lights"][0]["scene"] = "Arena_Equator_Lighting"
        with self.assertRaises(ValueError):
            M.validate_graph(d)


class AutoservicePinTests(unittest.TestCase):
    """2026-11-11: Autoservice joins the exporter tables (plan item 11); the package is not staged yet (item 12)."""

    def test_autoservice_pins_scene_table_and_census(self):
        self.assertEqual(M.SCENES["arena_autoservice"], {
            62: "Arena_AutoService", 65: "Arena_AutoService_DesignStuff", 66: "Arena_AutoService_Light",
            69: "Arena_AutoService_Scripts", 136: "Arena_AutoService_TeamFight_DesignStuff"})
        # 21 FlareLight in level66, 8 of them active (the gas-lamp set), 77 elements, 32 of them active.
        self.assertEqual(M.EXPECTED_CENSUS["arena_autoservice"], (21, 8, 77, 32))

    def test_winter_scenes_and_scenes_without_flare_components_are_not_owned(self):
        # 243 (Scripts_Winter) has its own FlareSceneSettings, 244 35 FlareLights: both would break the one-settings rule.
        owned = set(M.SCENES["arena_autoservice"])
        self.assertFalse(owned & {243, 244, 245, 246})
        self.assertFalse(owned & {63, 112, 135})

    def test_graph_scene_ownership_covers_the_light_scene_only_for_autoservice(self):
        d = InactiveLightRuleAndBowlPinTests.bowl_graph()
        d["map_key"] = "arena_autoservice"
        for l in d["lights"]:
            l["scene"] = "Arena_AutoService_Light"
        M.validate_graph(d)
        d["lights"][0]["scene"] = "Arena_Bowl_Light"
        with self.assertRaises(ValueError):
            M.validate_graph(d)

    def test_released_maps_keep_their_pins(self):
        self.assertEqual(M.EXPECTED_CENSUS["arena_equator"], (28, 25, 48, 33))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bay5"], (25, 24, 116, 111))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bowl"], (28, 4, 130, 20))

    def test_exported_package_matches_the_pins_when_the_work_folder_is_available(self):
        import os
        root = os.environ.get("ARENAMAPPORT_WORK_DIR")
        path = Path(root) / "extract" / "multiflare" / "arena_autoservice" / "flares.json" if root else None
        if path is None or not path.is_file():
            self.skipTest("ARENAMAPPORT_WORK_DIR with the exported Autoservice flare package not set")
        d = json.loads(path.read_text(encoding="utf-8"))
        M.validate_graph(d)
        active = [l for l in d["lights"] if M.light_is_active(l)]
        self.assertEqual((len(d["lights"]), len(active), sum(len(l["flares"]) for l in d["lights"]),
                          sum(len(l["flares"]) for l in active)), M.EXPECTED_CENSUS["arena_autoservice"])
        self.assertEqual({l["scene"] for l in d["lights"]}, {"Arena_AutoService_Light"})
        self.assertEqual(d["settings"]["scene"], "Arena_AutoService_Scripts")
        self.assertEqual(len(d["textures"]), 2)


class PrisonPinTests(unittest.TestCase):
    """2026-11-28: Prison joins the exporter tables (PLAN-PRISON item 14); the package is staged since the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28)."""

    def test_prison_is_in_the_flare_list_and_the_client_array(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validate"))
        import validate_distribution as VDIST
        self.assertIn("arena_prison", VDIST.FLARE_MAP_KEYS)
        source = (Path(__file__).resolve().parents[2] / "ArenaMapPort.Client" / "NativeMultiFlare.cs").read_text(encoding="utf-8")
        self.assertIn("ArenaMapRegistry.Prison", source)

    def test_prison_pins_scene_table_and_census(self):
        self.assertEqual(M.SCENES["arena_prison"], {
            97: "Arena_Prison_Scripts", 98: "Arena_Prison", 226: "Arena_Prison_Grass", 100: "Arena_Prison_DesignStuff",
            102: "Arena_Prison_TeamFight", 101: "Arena_Prison_Light", 103: "Arena_Prison_TeamFight_DesignStuff"})
        # 128 FlareLight in level101 and 6 in level98: 134 lights, 94 active, 309 flare elements, 213 of them active.
        self.assertEqual(M.EXPECTED_CENSUS["arena_prison"], (134, 94, 309, 213))

    def test_prison_scene_names_are_the_sidecars_all_scene_names(self):
        # The exporter refuses a map whose sidecar's all_scene_names differs from the table row (extract_multiflare.export).
        sidecar = json.loads((Path(__file__).resolve().parents[1] / "maps" / "prison.json").read_text(encoding="utf-8"))
        self.assertEqual(set(sidecar["all_scene_names"]), set(M.SCENES["arena_prison"].values()))

    def test_winter_scenes_and_scenes_without_flare_components_are_not_owned(self):
        # 234 (Scripts_Winter) has its own FlareSceneSettings and 235 (Light_Winter) 133 FlareLights: either would break the one-settings rule or the census.
        # 263 is a stripped copy of the Light scene (128 lights), 99, 205, 239 and 240 hold none.
        owned = set(M.SCENES["arena_prison"])
        self.assertFalse(owned & {234, 235, 240, 263})
        self.assertFalse(owned & {99, 205, 239})

    def test_graph_scene_ownership_covers_the_light_and_main_scenes_only_for_prison(self):
        d = InactiveLightRuleAndBowlPinTests.bowl_graph()
        d["map_key"] = "arena_prison"
        for i, l in enumerate(d["lights"]):
            l["scene"] = "Arena_Prison_Light" if i % 2 else "Arena_Prison"
        M.validate_graph(d)
        d["lights"][0]["scene"] = "Arena_Bowl_Light"
        with self.assertRaises(ValueError):
            M.validate_graph(d)

    def test_released_maps_keep_their_pins(self):
        self.assertEqual(M.EXPECTED_CENSUS["arena_equator"], (28, 25, 48, 33))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bay5"], (25, 24, 116, 111))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bowl"], (28, 4, 130, 20))
        self.assertEqual(M.EXPECTED_CENSUS["arena_autoservice"], (21, 8, 77, 32))

    def test_exported_package_matches_the_pins_when_the_work_folder_is_available(self):
        import os
        root = os.environ.get("ARENAMAPPORT_WORK_DIR")
        path = Path(root) / "extract" / "multiflare" / "arena_prison" / "flares.json" if root else None
        if path is None or not path.is_file():
            self.skipTest("ARENAMAPPORT_WORK_DIR with the exported Prison flare package not set")
        d = json.loads(path.read_text(encoding="utf-8"))
        M.validate_graph(d)
        active = [l for l in d["lights"] if M.light_is_active(l)]
        self.assertEqual((len(d["lights"]), len(active), sum(len(l["flares"]) for l in d["lights"]),
                          sum(len(l["flares"]) for l in active)), M.EXPECTED_CENSUS["arena_prison"])
        self.assertEqual({l["scene"] for l in d["lights"]}, {"Arena_Prison", "Arena_Prison_Light"})
        self.assertEqual(sum(1 for l in d["lights"] if l["scene"] == "Arena_Prison_Light"), 128)
        self.assertEqual(d["settings"]["scene"], "Arena_Prison_Scripts")
        self.assertEqual(len(d["textures"]), 2)


class RailwayStationPinTests(unittest.TestCase):
    """2026-11-28: Railway Station joins the exporter tables (PLAN-RAILWAYSTATION item 13); the package is staged since the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28)."""

    def test_railwaystation_is_in_the_flare_list_and_the_client_array(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validate"))
        import validate_distribution as VDIST
        self.assertIn("arena_railwaystation", VDIST.FLARE_MAP_KEYS)
        source = (Path(__file__).resolve().parents[2] / "ArenaMapPort.Client" / "NativeMultiFlare.cs").read_text(encoding="utf-8")
        self.assertIn("ArenaMapRegistry.RailwayStation", source)

    def test_railwaystation_pins_scene_table_and_census(self):
        self.assertEqual(M.SCENES["arena_railwaystation"], {
            155: "Arena_Train_DesignStuff", 156: "Arena_Train_Light_TeamFight", 157: "Arena_RailwayStation_Scripts",
            158: "Arena_Train_TeamFight", 159: "Arena_Train_TeamFight_DesignStuff", 161: "Arena_Train", 192: "Arena_Train_Grass"})
        # 50 FlareLight in level156 (the TeamFight Light scene), 21 of them active (all under SBG_Arena_Train_Light/OO/FLARES), 199 elements, 84 of them active
        self.assertEqual(M.EXPECTED_CENSUS["arena_railwaystation"], (50, 21, 199, 84))

    def test_railwaystation_scene_names_are_the_sidecars_all_scene_names(self):
        sidecar = json.loads((Path(__file__).resolve().parents[1] / "maps" / "railwaystation.json").read_text(encoding="utf-8"))
        self.assertEqual(set(sidecar["all_scene_names"]), set(M.SCENES["arena_railwaystation"].values()))

    def test_other_modes_and_scenes_without_flare_components_are_not_owned(self):
        # 198 (Light_BlastGang) holds 45 FlareLights of another mode (21 of them active, 174 elements); the AI, culling and sound scenes (154, 202, 266, 187) hold none
        owned = set(M.SCENES["arena_railwaystation"])
        self.assertFalse(owned & {154, 198, 202, 266, 187})

    def test_graph_scene_ownership_covers_the_light_scene_only_for_railwaystation(self):
        d = InactiveLightRuleAndBowlPinTests.bowl_graph()
        d["map_key"] = "arena_railwaystation"
        for l in d["lights"]:
            l["scene"] = "Arena_Train_Light_TeamFight"
        M.validate_graph(d)
        d["lights"][0]["scene"] = "Arena_Bowl_Light"
        with self.assertRaises(ValueError):
            M.validate_graph(d)

    def test_the_other_maps_keep_their_pins(self):
        self.assertEqual(M.EXPECTED_CENSUS["arena_equator"], (28, 25, 48, 33))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bay5"], (25, 24, 116, 111))
        self.assertEqual(M.EXPECTED_CENSUS["arena_bowl"], (28, 4, 130, 20))
        self.assertEqual(M.EXPECTED_CENSUS["arena_autoservice"], (21, 8, 77, 32))

    def test_exported_package_matches_the_pins_when_the_work_folder_is_available(self):
        import os
        root = os.environ.get("ARENAMAPPORT_WORK_DIR")
        path = Path(root) / "extract" / "multiflare" / "arena_railwaystation" / "flares.json" if root else None
        if path is None or not path.is_file():
            self.skipTest("ARENAMAPPORT_WORK_DIR with the exported Railway Station flare package not set")
        d = json.loads(path.read_text(encoding="utf-8"))
        M.validate_graph(d)
        active = [l for l in d["lights"] if M.light_is_active(l)]
        self.assertEqual((len(d["lights"]), len(active), sum(len(l["flares"]) for l in d["lights"]),
                          sum(len(l["flares"]) for l in active)), M.EXPECTED_CENSUS["arena_railwaystation"])
        self.assertEqual({l["scene"] for l in d["lights"]}, {"Arena_Train_Light_TeamFight"})
        self.assertEqual({l["hierarchy_path"].split("/")[0:3][-1] for l in active}, {"FLARES"})
        self.assertEqual(d["settings"]["scene"], "Arena_RailwayStation_Scripts")
        self.assertEqual(len(d["textures"]), 2)




def _compose_chain(chain):
    """World position of a transform chain (root first): position, rotation and scale composed like Unity's."""
    def rot(q, v):
        x, y, z, w = q
        cx, cy, cz = y * v[2] - z * v[1], z * v[0] - x * v[2], x * v[1] - y * v[0]
        dx, dy, dz = y * cz - z * cy, z * cx - x * cz, x * cy - y * cx
        return (v[0] + 2 * (w * cx + dx), v[1] + 2 * (w * cy + dy), v[2] + 2 * (w * cz + dz))
    pos, q, sc = None, None, None
    for n in chain:
        p, r, s = n["position"], n["rotation"], n["scale"]
        if pos is None:
            pos, q, sc = tuple(p), tuple(r), tuple(s)
            continue
        off = rot(q, (p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]))
        pos = (pos[0] + off[0], pos[1] + off[1], pos[2] + off[2])
        x1, y1, z1, w1 = q
        x2, y2, z2, w2 = r
        q = (w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
             w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2)
        sc = (sc[0] * s[0], sc[1] * s[1], sc[2] * s[2])
    return pos


class RepeatedLightPathTests(unittest.TestCase):
    """2026-11-29: Prison's light scene repeats sibling names, so the client binds a light to the scene object at its position
    (NativeMultiFlareSourceModel), not to the first child of each name. Real-data pins; skipped without the ignored packages."""

    @staticmethod
    def _work():
        import os
        root = os.environ.get("ARENAMAPPORT_WORK_DIR") or str(Path(__file__).resolve().parents[2] / "work")
        return Path(root)

    def _active(self, key):
        path = self._work() / "extract" / "multiflare" / key / "flares.json"
        if not path.is_file():
            self.skipTest("the exported " + key + " flare package is not available")
        d = json.loads(path.read_text(encoding="utf-8"))
        return [l for l in d["lights"] if M.light_is_active(l)]

    def test_only_prison_repeats_a_light_path_and_it_repeats_three(self):
        import collections
        found = {}
        for key in ("arena_equator", "arena_bay5", "arena_bowl", "arena_autoservice", "arena_prison", "arena_railwaystation"):
            path = self._work() / "extract" / "multiflare" / key / "flares.json"
            if not path.is_file():
                self.skipTest("the exported " + key + " flare package is not available")
            c = collections.Counter((l["scene"], l["hierarchy_path"]) for l in self._active(key))
            found[key] = (len(c), sum(1 for v in c.values() if v > 1), sum(v for v in c.values() if v > 1))
        self.assertEqual(found["arena_prison"], (50, 3, 47))
        for key in found:
            if key != "arena_prison":
                self.assertEqual(found[key][1:], (0, 0), key)

    def test_prison_every_light_of_a_repeated_path_has_exactly_one_candidate_in_range(self):
        import collections, math
        work = self._work() / "extract" / "prison-native-v2" / "scenes"
        if not work.is_dir():
            self.skipTest("the accepted Prison package is not available")
        scenes = {}
        for name in {l["scene"] for l in self._active("arena_prison")}:
            d = json.loads((work / (name + ".json")).read_text(encoding="utf-8"))
            objs = {o["id"]: o for o in d["objects"]}
            kids, roots = collections.defaultdict(list), []
            for o in d["objects"]:
                (kids[o["parent_id"]] if o.get("parent_id") in objs else roots).append(o)
            scenes[name] = (objs, kids, roots, {})

        def world(scene, o):
            objs, _, _, cache = scenes[scene]
            if o["id"] not in cache:
                chain, c = [], o
                while c is not None:
                    chain.append(dict(position=c["local_position"], rotation=c["local_rotation"], scale=c["local_scale"]))
                    c = objs.get(c.get("parent_id"))
                cache[o["id"]] = _compose_chain(chain[::-1])
            return cache[o["id"]]

        def candidates(scene, path):
            _, kids, roots, _ = scenes[scene]
            parts = path.split("/")
            cur = [o for o in roots if o["name"] == parts[0]]
            for p in parts[1:]:
                cur = [k for o in cur for k in kids[o["id"]] if k["name"] == p]
            return cur

        active = self._active("arena_prison")
        counts = collections.Counter((l["scene"], l["hierarchy_path"]) for l in active)
        by_path = collections.defaultdict(list)
        bound_ids = set()
        stats = collections.Counter()
        for l in active:
            here = _compose_chain(l["transform_chain"])
            cands = candidates(l["scene"], l["hierarchy_path"])
            within = [o for o in cands if math.dist(here, world(l["scene"], o)) < .02]
            self.assertEqual(len(within), 1, l["hierarchy_path"])  # one object per light, repeated path or not
            self.assertNotIn((l["scene"], within[0]["id"]), bound_ids)  # and no object serves two lights
            bound_ids.add((l["scene"], within[0]["id"]))
            repeated = counts[(l["scene"], l["hierarchy_path"])] > 1
            stats[(repeated, len(cands) > 1)] += 1
            if repeated:
                by_path[(l["scene"], l["hierarchy_path"])].append(here)
        # 47 lights of the three repeated paths (the first child would have been wrong for all but at most one per path), 47 unique-path lights
        self.assertEqual(stats[(True, True)], 47)
        self.assertEqual(stats[(False, False)], 47)
        self.assertEqual(sorted(len(v) for v in by_path.values()), [4, 16, 27])
        # the lights of one path are far apart compared with the 0.02 m tolerance: the smallest distance is 2.3 m
        closest = min(math.dist(a, b) for v in by_path.values() for i, a in enumerate(v) for b in v[i + 1:])
        self.assertGreater(closest, 2.3)
        self.assertLess(closest, 2.4)


if __name__ == "__main__":
    unittest.main()
