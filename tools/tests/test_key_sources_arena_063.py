"""The second key-source table, tools/bundle/key-sources.0.6.3.json (2026-12-17, docs/progress/arena-update-20261217.md).

Arena 0.6.3.0.49246 inserts one scene (Arena_Woods_TeamFight_DesignStuff) at BuildSettings index 135, so every scene from index 135 on has an index
one higher than in 0.6.2.0.48473 and the sharedassets<N> files moved with the scenes; three listed files also changed size. The four key files of
Air Pit, Iceberg, Yard and Railway Station therefore cannot unlock on 0.6.3 through the 0.6.2 table, and the new table describes that build for the
BundleCrypt tool's `keys` command. It is only ever used with an installation of ITS build (the tool checks that the listed files exist, not what they
hold). tools/bundle/key-sources.json stays the table of the build VM's Arena and of the extractors.

Nothing here needs BundleCrypt, a key store or dotnet. The real-data test reads names, sizes and the BuildSettings of one 0.6.3.0.49246
installation (ARENAMAPPORT_ARENA_063_DATA = its EscapeFromTarkovArena_Data folder) and skips otherwise. Names, indices and sizes only, never a hash.
"""
import json
import os
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))

TABLE_063 = Path(os.environ.get("ARENAMAPPORT_KEY_SOURCES_063", REPO / "tools" / "bundle" / "key-sources.0.6.3.json"))
TABLE_062 = REPO / "tools" / "bundle" / "key-sources.json"
BUILD_063 = "0.6.3.0.49246"
INSERTED_AT = 135  # BuildSettings index of the inserted scene Arena_Woods_TeamFight_DesignStuff
MAP_ORDER = ["arena_equator", "arena_bay5", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_prison",
             "arena_railwaystation"]
# the maps whose key files keep unlocking on 0.6.3 through their existing wraps (same file names, same sizes) and the four that do not;
# whether the five also get a wrap for the new version string is the lead's decision (built_for is part of a wrap's salt), not this test's
SAME_FILES = ("arena_equator", "arena_bay5", "arena_bowl", "arena_autoservice", "arena_prison")
CHANGED_FILES = ("arena_airpit", "arena_iceberg", "arena_yard", "arena_railwaystation")

# Sizes in bytes of the 0.6.3 key-source files of the four maps whose key files change. Measured on ONE installation of Arena 0.6.3.0.49246
# (the share \\MASCHINE11\Battlestate Games\Escape from Tarkov Arena, 2026-12-17) with os.stat; names and sizes are not secrets (the shipped key
# files carry them). The five SAME_FILES maps are pinned in SIZES_063_SAME (equal to the VM's 0.6.2 sizes, checked 2026-12-17).
SIZES_063 = {
    "arena_airpit": {"sharedassets28.assets.resS": 45_981_360, "sharedassets28.resource": 705_728, "sharedassets29.assets.resS": 73_401_936,
                     "sharedassets37.assets.resS": 13_256_528, "sharedassets38.assets.resS": 374_673_520,
                     "sharedassets40.assets.resS": 94_554_896, "sharedassets325.assets.resS": 958_304},
    "arena_iceberg": {"sharedassets257.assets.resS": 480_061_552, "sharedassets259.assets.resS": 91_702_864,
                      "sharedassets376.assets.resS": 79_072, "sharedassets377.assets.resS": 1_307_264},
    "arena_yard": {"sharedassets72.assets.resS": 576_712_224, "sharedassets74.assets.resS": 2_980_928, "sharedassets311.assets.resS": 4_244_512},
    "arena_railwaystation": {"sharedassets157.assets.resS": 16_300_496, "sharedassets159.assets.resS": 96_830_656,
                             "sharedassets160.assets.resS": 453_024, "sharedassets162.assets.resS": 232_232_400},
}
SIZES_063_SAME = {
    "arena_equator": {"sharedassets51.assets.resS": 207_867_856, "sharedassets55.assets.resS": 6_291_584, "sharedassets57.assets.resS": 3_848_544},
    "arena_bay5": {"sharedassets79.assets.resS": 171_775_504, "sharedassets80.assets.resS": 12_605_040, "sharedassets82.assets.resS": 47_834_640,
                   "sharedassets84.assets.resS": 91_675_280, "sharedassets84.resource": 63_072, "sharedassets86.assets.resS": 2_651_504,
                   "sharedassets88.assets.resS": 6_199_536, "sharedassets89.assets.resS": 25_400_272},
    "arena_bowl": {"sharedassets41.assets.resS": 578_163_152, "sharedassets41.resource": 5_433_376, "sharedassets45.assets.resS": 8_968_048,
                   "sharedassets46.assets.resS": 68_040_704, "sharedassets47.assets.resS": 56_761_008, "sharedassets48.assets.resS": 25_881_520,
                   "sharedassets48.resource": 31_488, "sharedassets95.assets.resS": 11_185_040},
    "arena_autoservice": {"sharedassets62.assets.resS": 458_749_216, "sharedassets62.resource": 2_036_672, "sharedassets66.assets.resS": 4_156_800},
    "arena_prison": {"sharedassets98.assets.resS": 681_099_024, "sharedassets100.assets.resS": 18_944, "sharedassets102.assets.resS": 855_744,
                     "sharedassets103.assets.resS": 690_320},
}
TOTALS_063 = {"arena_airpit": (7, 603_532_272), "arena_iceberg": (4, 573_150_752), "arena_yard": (3, 583_937_664),
              "arena_railwaystation": (4, 345_816_576)}

ARENA_DATA_063 = os.environ.get("ARENAMAPPORT_ARENA_063_DATA", "")
ROW_KEYS = {"index", "scene", "files"}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def all_strings_and_keys(node, strings, keys):
    if isinstance(node, dict):
        for k, v in node.items():
            keys.append(k)
            all_strings_and_keys(v, strings, keys)
    elif isinstance(node, list):
        for v in node:
            all_strings_and_keys(v, strings, keys)
    elif isinstance(node, str):
        strings.append(node)


def old_to_new_index(old):
    return old if old < INSERTED_AT else old + 1


class ShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = load(TABLE_063)

    def test_header_and_sample(self):
        old = load(TABLE_062)
        self.assertEqual(self.table["schema"], 2)
        self.assertEqual(list(self.table), ["schema", "arena_build", "note", "sample", "maps"])
        self.assertEqual(self.table["arena_build"], BUILD_063)
        self.assertEqual(self.table["sample"], old["sample"])
        self.assertEqual(self.table["sample"], {"block_size": 65536, "blocks": 16})
        self.assertTrue(self.table["note"].strip(), "the note says which build, what moved and how to use the table")
        self.assertIn(BUILD_063, self.table["note"])

    def test_the_same_nine_maps_in_the_same_order_with_the_same_scenes(self):
        old = load(TABLE_062)
        self.assertEqual(list(self.table["maps"]), MAP_ORDER)
        self.assertEqual(list(self.table["maps"]), list(old["maps"]))
        for key in MAP_ORDER:
            with self.subTest(key=key):
                self.assertEqual([r["scene"] for r in self.table["maps"][key]], [r["scene"] for r in old["maps"][key]])

    def test_rows_are_well_formed(self):
        for key, rows in self.table["maps"].items():
            with self.subTest(key=key):
                indices = [r["index"] for r in rows]
                self.assertEqual(indices, sorted(set(indices)), "ascending and unique")
                for r in rows:
                    self.assertEqual(set(r), ROW_KEYS)
                    self.assertIsInstance(r["index"], int)
                    self.assertTrue(0 < r["index"] < 10_000)
                    own = [f"sharedassets{r['index']}.assets.resS", f"sharedassets{r['index']}.resource"]
                    # exactly these names, resS first, no duplicates, nothing else
                    self.assertEqual(r["files"], [n for n in own if n in r["files"]], f"scene {r['index']}: its own streams, .assets.resS first")

    def test_no_field_can_carry_a_hash(self):
        strings, keys = [], []
        all_strings_and_keys(self.table, strings, keys)
        for s in strings:
            self.assertIsNone(re.search(r"[0-9a-fA-F]{32,}", s), "no hash-like string")
        for k in keys:
            self.assertIsNone(re.search(r"hash|sha|digest|md5", k.lower()), f"key {k!r} looks like a digest field")
        self.assertNotRegex(TABLE_063.read_text(encoding="utf-8"), r"[0-9a-f]{40,}")


class RelationTo062Tests(unittest.TestCase):
    """The data of this build, pinned: the 0.6.3 indices are the 0.6.2 ones, moved by the one inserted scene."""

    @classmethod
    def setUpClass(cls):
        cls.new = load(TABLE_063)
        cls.old = load(TABLE_062)

    def test_every_index_is_the_old_one_or_the_old_one_plus_one_from_135_on(self):
        for key in MAP_ORDER:
            for o, n in zip(self.old["maps"][key], self.new["maps"][key]):
                with self.subTest(key=key, scene=o["scene"]):
                    self.assertEqual(n["index"], old_to_new_index(o["index"]))

    def test_five_maps_keep_their_file_names_so_their_wraps_keep_applying(self):
        for key in SAME_FILES:
            with self.subTest(key=key):
                self.assertEqual([r["files"] for r in self.new["maps"][key]], [r["files"] for r in self.old["maps"][key]])

    def test_four_maps_list_other_file_names(self):
        for key in CHANGED_FILES:
            with self.subTest(key=key):
                old_files = [f for r in self.old["maps"][key] for f in r["files"]]
                new_files = [f for r in self.new["maps"][key] for f in r["files"]]
                self.assertNotEqual(new_files, old_files)
                self.assertEqual(len(new_files), len(old_files), "same number of files, only the numbers moved")

    def test_the_moved_file_names_are_exactly_the_shifted_ones(self):
        # a file name follows its scene: the number in the name is the scene's index of that build
        for key in CHANGED_FILES:
            for o, n in zip(self.old["maps"][key], self.new["maps"][key]):
                with self.subTest(key=key, scene=o["scene"]):
                    self.assertEqual(n["files"], [f.replace(f"sharedassets{o['index']}.", f"sharedassets{n['index']}.", 1) for f in o["files"]])

    def test_sizes_of_the_five_unchanged_maps_are_pinned(self):
        for key in SAME_FILES:
            with self.subTest(key=key):
                listed = [f for r in self.new["maps"][key] for f in r["files"]]
                self.assertEqual(listed, list(SIZES_063_SAME[key]))

    def test_sizes_of_the_four_maps_are_pinned(self):
        for key in CHANGED_FILES:
            with self.subTest(key=key):
                listed = [f for r in self.new["maps"][key] for f in r["files"]]
                self.assertEqual(listed, list(SIZES_063[key]), "the pinned table names exactly the listed files, in order")
                self.assertEqual((len(listed), sum(SIZES_063[key].values())), TOTALS_063[key])


class OldTableGuardTests(unittest.TestCase):
    """key-sources.json is the table of the VM's Arena 0.6.2 and of the extractors; it must not be 'fixed' for 0.6.3."""

    def test_key_sources_json_still_describes_the_vm_build(self):
        old = load(TABLE_062)
        self.assertEqual(old["arena_build"], "0.6.1.0.48206")
        pins = {"arena_airpit": ("Arena_AirPit_ShootOut", 324), "arena_iceberg": ("Arena_Sanatorium", 256),
                "arena_yard": ("Arena_Yard_TeamFight", 310), "arena_railwaystation": ("Arena_Train", 161)}
        for key, (scene, index) in pins.items():
            with self.subTest(key=key):
                rows = {r["scene"]: r["index"] for r in old["maps"][key]}
                self.assertEqual(rows[scene], index)


def installed_version(data: Path) -> str:
    try:
        return str(json.loads((data.parent / "ConsistencyInfo").read_bytes().decode("utf-8-sig")).get("Version", ""))
    except (OSError, ValueError):
        return ""


def real_data_skip_reason() -> str:
    if not ARENA_DATA_063:
        return "ARENAMAPPORT_ARENA_063_DATA is not set (the EscapeFromTarkovArena_Data folder of an Arena 0.6.3.0.49246 installation)"
    data = Path(ARENA_DATA_063)
    if not (data / "globalgamemanagers").is_file():
        return f"{data} has no globalgamemanagers"
    version = installed_version(data)
    if version != BUILD_063:
        return f"the installation at {data} is Arena {version or 'of unknown version'}, not {BUILD_063}"
    try:
        import UnityPy  # noqa: F401
    except ImportError:
        return "UnityPy is not installed"
    return ""


class InstalledArena063Tests(unittest.TestCase):
    """Names, sizes and BuildSettings of one Arena 0.6.3.0.49246 installation against the table. Nothing is hashed or read."""

    @classmethod
    def setUpClass(cls):
        reason = real_data_skip_reason()
        if reason:
            if ARENA_DATA_063 and "not " + BUILD_063 not in reason:
                # the variable was set on purpose: a typo, an unreadable ConsistencyInfo or a missing UnityPy is a failure, not a pass
                raise AssertionError("ARENAMAPPORT_ARENA_063_DATA is set but unusable: " + reason)
            raise unittest.SkipTest(reason)
        import source_plan
        cls.data = Path(ARENA_DATA_063)
        cls.scenes = [os.path.basename(str(s)).removesuffix(".unity") for s in source_plan.read_build_scenes(cls.data)]
        cls.table = load(TABLE_063)

    def test_every_row_is_the_buildsettings_scene_at_its_index(self):
        self.assertEqual(self.scenes[INSERTED_AT], "Arena_Woods_TeamFight_DesignStuff")
        for key, rows in self.table["maps"].items():
            for r in rows:
                with self.subTest(key=key, index=r["index"]):
                    self.assertEqual(self.scenes[r["index"]], r["scene"])

    def test_every_listed_file_exists_and_a_scene_without_files_has_neither(self):
        for key, rows in self.table["maps"].items():
            for r in rows:
                with self.subTest(key=key, index=r["index"]):
                    for name in r["files"]:
                        self.assertTrue((self.data / name).is_file(), f"{name} is missing")
                    if not r["files"]:
                        for suffix in ("assets.resS", "resource"):
                            self.assertFalse((self.data / f"sharedassets{r['index']}.{suffix}").exists())
                    else:
                        for suffix in ("assets.resS", "resource"):
                            name = f"sharedassets{r['index']}.{suffix}"
                            self.assertEqual((self.data / name).exists(), name in r["files"], "all of the scene's streams are listed")

    def test_the_sizes_of_the_five_unchanged_maps_equal_the_pins(self):
        for key in SAME_FILES:
            with self.subTest(key=key):
                listed = [f for r in self.table["maps"][key] for f in r["files"]]
                self.assertEqual({f: (self.data / f).stat().st_size for f in listed}, SIZES_063_SAME[key])

    def test_the_sizes_of_the_four_maps_equal_the_pins(self):
        for key in CHANGED_FILES:
            with self.subTest(key=key):
                listed = [f for r in self.table["maps"][key] for f in r["files"]]
                self.assertEqual({f: (self.data / f).stat().st_size for f in listed}, SIZES_063[key])


if __name__ == "__main__":
    unittest.main()
