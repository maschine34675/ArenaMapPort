"""Railway Station's flare, water, grass and crowd decisions (PLAN-RAILWAYSTATION items 13, 14 and 15, 2026-11-28; record docs/progress/railwaystation-release.md).

Railway Station (Arena's Arena_Train family, key arena_railwaystation, "Skybridge") is promoted with release 1.0.0 (umbrella S3, 2026-11-28; it was Catalog-only before). This file pins what
the offline packs step decided, in four groups; the state tests follow the release lists, and PromotionTests pins that the map is promoted:

  * flares: the exporter rows (scene table, census 50 / 21 / 199 / 84), the staged package under work/extract/multiflare, and that the map is in the flare list
    exactly when it is promoted;
  * water: there is none (no WaterContainer in any level file of the family, no water component in the package, the sea list never holds the map); the one
    FX/SimpleWater4 material belongs to a bench fountain mesh, not to a sea surface;
  * grass: the extractor row, the pack under work/build/grass (2,365 clumps, 11,346,116 B) through the three readers (the pack tool, the distribution validator's
    header parser with the record pin applied, the byte ranges the C# reader checks), and that the record pin and the grass list follow the promotion together;
  * crowd: no spectator object in the package or in any level file of the family (a positive control: Yard's level317 holds 27), no crowd row in the spectator
    exporter, and the crowdless list agrees with the promotion state.

Real-data tests skip with their reason when the ignored work/ folder or the installed Arena is missing (ARENAMAPPORT_WORK_DIR, ARENAMAPPORT_ARENA_DATA).
"""
import json
import os
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for folder in ("validate", "extract"):
    sys.path.insert(0, str(REPO / "tools" / folder))

import extract_grass as eg  # noqa: E402
import extract_multiflare as MF  # noqa: E402
import extract_spectator  # noqa: E402
import extract_water as W  # noqa: E402
import grass_pack as gp  # noqa: E402
import validate_distribution as VDIST  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

KEY = "arena_railwaystation"
STEM = "railwaystation"
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR") or (REPO / "work"))
PACKAGE = WORK / "extract" / "railwaystation-native-v2"
FLARES = WORK / "extract" / "multiflare" / KEY / "flares.json"
PACK = WORK / "build" / "grass" / f"{KEY}_grass.bundle"
PROMOTED = KEY in VD.RELEASE_MAP_KEYS

RECORDS = 2365
PLACEMENT_BYTES = 160820            # 68 x 2365
ART_TOTAL = 6990640 + 3495320 + 699064
PACK_BYTES = 272 + PLACEMENT_BYTES + ART_TOTAL     # 11,346,116
FAMILY_LEVELS = (155, 156, 157, 158, 159, 161, 192, 154, 202, 266)    # every level file of the TeamFight family, the AI, culling and sound scenes included


def arena_data():
    data = eg.arena_data_dir()
    return data if (Path(data) / "level161").is_file() else None


class PromotionTests(unittest.TestCase):
    def test_the_map_is_promoted_with_release_1_0_0(self):
        self.assertTrue(PROMOTED)
        self.assertIn(KEY, VD.RELEASE_MAP_KEYS)


class FlareTests(unittest.TestCase):
    def test_the_exporter_rows(self):
        self.assertEqual(sorted(MF.SCENES[KEY]), [155, 156, 157, 158, 159, 161, 192])
        self.assertEqual(MF.EXPECTED_CENSUS[KEY], (50, 21, 199, 84))
        self.assertEqual(MF.SCENES[KEY][157], "Arena_RailwayStation_Scripts")     # the port's authored Scripts-scene name (the real scene is Arena_Train_Scripts)

    def test_the_flare_list_follows_the_promotion(self):
        self.assertEqual(KEY in VDIST.FLARE_MAP_KEYS, PROMOTED)

    @unittest.skipUnless(FLARES.is_file(), "work/extract/multiflare/arena_railwaystation is not exported (python tools/extract/extract_multiflare.py --map arena_railwaystation ...)")
    def test_the_exported_package(self):
        d = json.loads(FLARES.read_text(encoding="utf-8"))
        MF.validate_graph(d)
        self.assertEqual(len(d["lights"]), 50)
        self.assertEqual(sum(1 for l in d["lights"] if MF.light_is_active(l)), 21)
        self.assertEqual(sum(len(l["flares"]) for l in d["lights"]), 199)
        self.assertEqual(len(d["textures"]), 2)
        self.assertEqual({t["file"] for t in d["textures"]}, {"textures/resources.assets_2969.bin", "textures/sharedassets4.assets_11.bin"})
        self.assertEqual((FLARES.parent / "textures" / "resources.assets_2969.bin").stat().st_size, 262144)
        self.assertEqual((FLARES.parent / "textures" / "sharedassets4.assets_11.bin").stat().st_size, 1048576)


class WaterTests(unittest.TestCase):
    def test_the_water_rows_and_lists_never_name_the_map(self):
        self.assertNotIn(KEY, W.MAPS)
        self.assertNotIn(KEY, VD.NATIVE_WATER_MAP_KEYS)
        self.assertNotIn(KEY, VDIST.WATER_MAP_KEYS)

    def test_the_sidecar_has_no_native_water_flag(self):
        sidecar = json.loads((REPO / "tools" / "maps" / f"{STEM}.json").read_text(encoding="utf-8"))
        self.assertFalse(sidecar.get("has_native_water", False))

    @unittest.skipUnless((PACKAGE / "scenes" / "Arena_Train.json").is_file(), "work/extract/railwaystation-native-v2 is not present")
    def test_the_package_has_no_water_component_and_one_fountain_material(self):
        water_components, fountain = set(), []
        for f in sorted((PACKAGE / "scenes").glob("*.json")):
            for o in json.loads(f.read_text(encoding="utf-8"))["objects"]:
                for c in o["components"]:
                    if "water" in c["type"].lower():
                        water_components.add(c["type"])
        self.assertEqual(water_components, set())
        simple = [p for p in (PACKAGE / "materials").glob("*.json") if json.loads(p.read_text(encoding="utf-8")).get("shader") == "FX/SimpleWater4"]
        self.assertEqual(len(simple), 1)
        material_id = simple[0].stem
        for f in sorted((PACKAGE / "scenes").glob("*.json")):
            for o in json.loads(f.read_text(encoding="utf-8"))["objects"]:
                for c in o["components"]:
                    if material_id in c.get("material_ids", []):
                        fountain.append((f.stem, o["name"]))
        self.assertEqual(fountain, [("Arena_Train", "Train_bench_fountain_water_LOD0")])      # a decorative fountain mesh, not a sea

    @unittest.skipUnless(arena_data(), "no installed Arena")
    def test_no_level_file_of_the_family_holds_a_water_container(self):
        import UnityPy
        data = Path(arena_data())
        for index in FAMILY_LEVELS:
            env = UnityPy.load(str(data / f"level{index}"), str(data / "globalgamemanagers.assets"))
            level = env.files[str(data / f"level{index}")]
            with self.subTest(level=index):
                self.assertEqual(W.find_containers(level), [])


class GrassTests(unittest.TestCase):
    def test_the_extractor_row(self):
        self.assertEqual(eg.MAPS[STEM], dict(key=KEY, level="level192", pcl="ArenaGrassPrefabs_Train.pcl", scene="Arena_Train_Grass"))
        sidecar = json.loads((REPO / "tools" / "maps" / f"{STEM}.json").read_text(encoding="utf-8"))
        self.assertIn("Arena_Train_Grass", sidecar["all_scene_names"])

    def test_the_record_pin_the_grass_list_and_the_sidecar_flag_follow_the_promotion_together(self):
        sidecar = json.loads((REPO / "tools" / "maps" / f"{STEM}.json").read_text(encoding="utf-8"))
        self.assertEqual(KEY in VD.NATIVE_GRASS_MAP_KEYS, PROMOTED)
        self.assertEqual(KEY in VDIST.GRASS_PLACEMENT_RECORDS, PROMOTED)
        self.assertEqual(bool(sidecar.get("has_native_grass", False)), PROMOTED)
        if PROMOTED:
            self.assertEqual(VDIST.GRASS_PLACEMENT_RECORDS[KEY], RECORDS)

    @unittest.skipUnless(PACK.is_file(), "work/build/grass/arena_railwaystation_grass.bundle is not built (python tools/extract/extract_grass.py pack --map railwaystation)")
    def test_the_pack_through_the_pack_tool_and_the_distribution_validator(self):
        blob = PACK.read_bytes()
        self.assertEqual(len(blob), PACK_BYTES)
        pack = gp.parse(blob, expected_map_key=KEY)
        self.assertEqual(pack.record_count, RECORDS)
        self.assertEqual(pack.entry(gp.KIND_PLACEMENT).size, PLACEMENT_BYTES)
        self.assertEqual(pack.entry(gp.KIND_ALBEDO).slices, 5)
        # the validator's header reader with the record pin applied (the pin itself is the promotion's row)
        from unittest import mock
        with mock.patch.object(VDIST, "GRASS_PLACEMENT_RECORDS", {KEY: RECORDS}):
            entries = VDIST.parse_grass_pack_header(blob[:VDIST.GRASS_HEADER_SIZE], KEY, len(blob))
        self.assertEqual([(k, e["offset"], e["size"]) for k, e in sorted(entries.items())],
                         [(1, 272, 160820), (2, 161092, 6990640), (3, 7151732, 3495320), (4, 10647052, 699064)])
        # the placement the way the extractor measures it
        stats = eg.placement_stats(bytes(pack.payload(gp.KIND_PLACEMENT)), 5)
        self.assertEqual(stats["hist"], [66, 1205, 790, 304, 0])
        self.assertAlmostEqual(stats["lo"][1], 0.70, delta=0.01)
        self.assertAlmostEqual(stats["hi"][1], 6.53, delta=0.01)
        self.assertLess(stats["tilt_max"], 24.6)
        self.assertLess(stats["nonuniform_max"], 0.01)

    @unittest.skipUnless(PACK.is_file(), "the pack is not built")
    def test_the_pack_shares_the_art_bytes_of_the_other_grass_maps(self):
        mine = gp.parse(PACK.read_bytes())
        for other in ("arena_bowl", "arena_iceberg", "arena_yard", "arena_prison"):
            path = PACK.with_name(f"{other}_grass.bundle")
            if not path.is_file():
                continue
            pack = gp.parse(path.read_bytes())
            for kind in (gp.KIND_ALBEDO, gp.KIND_NORMAL_ARRAY, gp.KIND_NORMAL_TEXTURE):
                self.assertEqual(bytes(mine.payload(kind)), bytes(pack.payload(kind)), (other, kind))

    @unittest.skipUnless(PACK.is_file() and arena_data(), "no pack or no installed Arena")
    def test_the_pack_verifies_against_the_installation(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(eg.cmd_verify([STEM], PACK.parent), 0)


class CrowdlessTests(unittest.TestCase):
    def test_the_spectator_exporter_has_no_row(self):
        self.assertNotIn(KEY, extract_spectator.MAP_SCENES)
        self.assertNotIn(KEY, extract_spectator.PENDING_MAP_SCENES)

    def test_the_crowdless_list_follows_the_promotion(self):
        self.assertEqual(KEY in VD.CROWDLESS_MAP_KEYS, PROMOTED)

    @unittest.skipUnless((PACKAGE / "scenes" / "Arena_Train.json").is_file(), "work/extract/railwaystation-native-v2 is not present")
    def test_the_package_holds_no_spectator_object(self):
        pattern = re.compile(r"Fan[A-Z]|ArenaFan|Spectator|Crowd|Audience")      # the class names; plywood barricades are called Fanera
        found = []
        for f in sorted((PACKAGE / "scenes").glob("*.json")):
            for o in json.loads(f.read_text(encoding="utf-8"))["objects"]:
                found += [c["type"] for c in o["components"] if pattern.search(c["type"])]
                if re.search(r"SPECTATOR|Spectator|NewFans|Audience", o["name"]):
                    found.append(o["name"])
        self.assertEqual(found, [])

    @unittest.skipUnless(arena_data(), "no installed Arena")
    def test_no_level_file_of_the_family_holds_an_arena_fan_and_the_control_does(self):
        import UnityPy
        from extract_water import census
        data = Path(arena_data())

        def fans(index):
            env = UnityPy.load(str(data / f"level{index}"), str(data / "globalgamemanagers.assets"))
            level = env.files[str(data / f"level{index}")]
            names = {}
            for r in level.objects.values():
                if r.type.name != "MonoBehaviour":
                    continue
                name, status = census.resolve_script_name(r)
                if status == "ok" and re.search(r"ArenaFan|Spectator|Crowd", name):
                    names[name] = names.get(name, 0) + 1
            return names

        for index in (155, 156, 157, 158, 159, 161, 192, 202, 266):
            with self.subTest(level=index):
                self.assertEqual(fans(index), {})
        if (data / "level317").is_file():
            self.assertEqual(fans(317), {"Game.Modes.Data.ArenaFanEntity": 27})     # Yard's TeamFight_DesignStuff: the probe does see a crowd where one exists


if __name__ == "__main__":
    unittest.main()
