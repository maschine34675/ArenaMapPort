"""Railway Station's BuildSettings scene indices (release 1.0.0 Phase A, 2026-11-28; the pattern of test_yard_scene_indices.py).

Railway Station is Arena's ``Arena_Train`` family. Every later step of the port (the plan's `index` fields, the key-source row, the extraction
packages, the Unity importer's identity patch) addresses a scene by its BuildSettings index. This module pins the ten indices that matter, by asset
path, against

  * always: the tracked plan tools/extract/plans/railwaystation.json and the key-source row of tools/bundle/key-sources.json agree with the pinned
    table (no Arena needed);
  * the installed Arena's own BuildSettings (the reader of the extractor, source_plan.read_build_scenes) when its build is 0.6.2.x, the build the
    table was measured on (0.6.2.0.48473, 2026-11-28). A newer build may legitimately move a scene, so these tests skip with their reason until
    the build is checked and added to PINNED_ARENA_BUILD; they skip as well without an Arena installation.

Nothing here hashes or copies Arena content: paths, indices and file existence only.
"""
import json
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))

ARENA_ROOT = Path(os.environ.get("ARENAMAPPORT_ARENA_DIR", r"D:\Battlestate Games\Escape from Tarkov Arena"))
ARENA_DATA = ARENA_ROOT / "EscapeFromTarkovArena_Data"
# The pins were measured on 0.6.2.0.48473 (2026-11-28). Other 0.6.2 builds share the resource streams; their BuildSettings were not read, so a
# different 0.6.2 build is accepted here only because a moved scene would fail loudly, not silently.
PINNED_ARENA_BUILD = ("0.6.2.",)
FOLDER = "Assets/Content/Locations/Arena_Train/"

# index -> scene name, the whole Railway Station set the port touches. Roles as in tools/extract/plans/railwaystation.json.
SCENES = {
    154: "Arena_Train_AI",                       # role ai, the NavMesh reference scene
    155: "Arena_Train_DesignStuff",
    156: "Arena_Train_Light_TeamFight",
    157: "Arena_Train_Scripts",                  # role scripts (excluded, replaced by the authored Scripts scene)
    158: "Arena_Train_TeamFight",
    159: "Arena_Train_TeamFight_DesignStuff",
    161: "Arena_Train",
    192: "Arena_Train_Grass",
    202: "Arena_Train_TeamFight_Culling",        # role culling
    266: "Arena_Train_Sound_new",                # role sound
}
# the six scenes of the key-source row and of the plan's content set
KEY_ROW = (155, 156, 158, 159, 161, 192)
ROLES = {"scripts": 157, "sound": 266, "culling": 202, "ai": 154}


def installed_version() -> str:
    try:
        return str(json.loads((ARENA_ROOT / "ConsistencyInfo").read_bytes().decode("utf-8-sig")).get("Version", ""))
    except (OSError, ValueError):
        return ""


HAVE_ARENA = (ARENA_DATA / "globalgamemanagers").is_file() and installed_version().startswith(PINNED_ARENA_BUILD)
_CACHE: dict = {}


def build_scenes() -> list:
    if "scenes" not in _CACHE:
        import source_plan
        _CACHE["scenes"] = source_plan.read_build_scenes(ARENA_DATA)
    return _CACHE["scenes"]


class PlanAndKeyRowAgreeTests(unittest.TestCase):
    """No Arena needed: the tracked files say what the table says."""

    def test_the_plan_lists_the_pinned_scenes_at_the_pinned_indices(self):
        plan = json.loads((REPO / "tools/extract/plans/railwaystation.json").read_text(encoding="utf-8"))
        records = plan["scenes"] + plan["anchor_scenes"] + plan["navmesh_scenes"] + plan["excluded_scenes"]
        seen = {}
        for r in records:
            self.assertEqual(r["asset_path"], f"{FOLDER}{r['name']}.unity")
            self.assertEqual(seen.setdefault(r["index"], r["name"]), r["name"], "one name per index")
        self.assertEqual(seen, SCENES)
        self.assertEqual(sorted(r["index"] for r in plan["scenes"]), sorted(KEY_ROW))
        roles = {r["role"]: r["index"] for r in plan["excluded_scenes"] if "role" in r}
        self.assertEqual(roles, ROLES)
        # the AI scene is both a NavMesh reference scene and a role scene (source_plan.scene_roles requires the pair)
        self.assertEqual([r["index"] for r in plan["navmesh_scenes"]], [ROLES["ai"]])

    def test_the_key_source_row_names_exactly_the_content_scenes(self):
        table = json.loads((REPO / "tools/bundle/key-sources.json").read_text(encoding="utf-8"))
        row = table["maps"]["arena_railwaystation"]
        self.assertEqual([e["index"] for e in row], list(KEY_ROW))
        self.assertEqual({e["index"]: e["scene"] for e in row}, {i: SCENES[i] for i in KEY_ROW})
        # the four raw resource streams of the row; sizes are pinned in KeySourcesTests.LISTED (4 files, 345,816,576 B, no .resource file)
        self.assertEqual([f for e in row for f in e["files"]],
                         ["sharedassets156.assets.resS", "sharedassets158.assets.resS", "sharedassets159.assets.resS", "sharedassets161.assets.resS"])

    def test_the_source_plan_loads_with_its_four_roles(self):
        import source_plan
        plan = source_plan.load_plan(REPO / "tools/extract/plans/railwaystation.json")
        roles = source_plan.scene_roles(plan)
        self.assertEqual({role: record["index"] for role, record in roles.items()}, ROLES)


@unittest.skipUnless(HAVE_ARENA, "the installed Arena is not 0.6.2.x (or not installed): the Railway Station indices were measured on 0.6.2.0.48473")
class InstalledArenaIndexTests(unittest.TestCase):
    def test_every_pinned_index_holds_its_railway_station_scene(self):
        scenes = build_scenes()
        for index, name in SCENES.items():
            with self.subTest(index=index, scene=name):
                self.assertLess(index, len(scenes))
                self.assertEqual(scenes[index], f"{FOLDER}{name}.unity")

    # BuildSettings lists most scenes of the family more than once (stripped copies, measured 2026-11-28 on 0.6.2.0.48473): the copies have a
    # sharedassets<N>.assets of a few hundred bytes to a few KiB and no .resS. The plan's index is the entry with the LARGEST sharedassets<N>.assets
    # (source_plan.verify_scene_mapping). Two margins are thin (DesignStuff 968 against 909 B, Grass 1,604 against 1,553 B): unique maxima today,
    # and the plan check would fail loudly, not silently, if a hotfix tied them. The culling scene exists once, so no tie is possible.
    DUPLICATES = {"Arena_Train": [161, 190, 268], "Arena_Train_DesignStuff": [155, 195, 269], "Arena_Train_Grass": [192, 271],
                  "Arena_Train_TeamFight": [158, 199], "Arena_Train_TeamFight_DesignStuff": [159, 200],
                  "Arena_Train_Light_TeamFight": [156, 193, 201], "Arena_Train_Scripts": [157, 189, 270], "Arena_Train_AI": [154, 194, 267]}

    def test_the_duplicate_entries_are_exactly_the_known_ones(self):
        scenes = build_scenes()
        for index, name in SCENES.items():
            with self.subTest(scene=name):
                self.assertEqual([i for i, s in enumerate(scenes) if s == f"{FOLDER}{name}.unity"], self.DUPLICATES.get(name, [index]))

    def test_the_pinned_entry_is_the_largest_copy(self):
        scenes = build_scenes()

        def size(i):
            f = ARENA_DATA / f"sharedassets{i}.assets"
            return f.stat().st_size if f.is_file() else -1
        for name, copies in self.DUPLICATES.items():
            pinned = next(i for i, n in SCENES.items() if n == name)
            with self.subTest(scene=name):
                sizes = {i: size(i) for i in copies}
                self.assertEqual(scenes[pinned], f"{FOLDER}{name}.unity")
                self.assertEqual([i for i in copies if sizes[i] == max(sizes.values())], [pinned], sizes)

    def test_the_level_files_of_the_plan_scenes_exist(self):
        for index in SCENES:
            with self.subTest(index=index):
                self.assertTrue((ARENA_DATA / f"level{index}").is_file())
                self.assertTrue((ARENA_DATA / f"sharedassets{index}.assets").is_file())

    def test_the_source_plan_verifies_against_the_installed_arena(self):
        # the extractor's own scene mapping check (index, path and the largest-sharedassets rule), the one that fails if a scene moved
        import source_plan
        plan = source_plan.load_plan(REPO / "tools/extract/plans/railwaystation.json")
        source_plan.verify_scene_mapping(plan, build_scenes(), ARENA_DATA)


if __name__ == "__main__":
    unittest.main()
