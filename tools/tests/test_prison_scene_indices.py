"""Prison's BuildSettings scene indices and plan facts (release 1.0.0, Phase A, 2026-11-28).

Prison ("Fort" to players, key arena_prison) is the eighth released map (promoted with release 1.0.0, umbrella S3, 2026-11-28; Catalog-only before). Every later step of the port (the plan's
`index` fields, the key-source row, the extraction packages, the Unity importer's identity patch) addresses a scene by its BuildSettings index. Unlike
Yard, no Prison scene moved between the Arena 0.5.4 spike and 0.6.2. This module pins the indices that matter, by asset path, against

  * always: the tracked plan tools/extract/plans/prison.json, the key-source row of tools/bundle/key-sources.json and the sidecar
    tools/maps/prison.json agree with the pinned table (no Arena needed);
  * the installed Arena's own BuildSettings (the reader of the extractor, source_plan.read_build_scenes) when its build is 0.6.2.x, the build the
    table was measured on (0.6.2.0.48473, 2026-11-28). A newer build may legitimately move a scene, so these tests skip with their reason until the
    build is checked and added to PINNED_ARENA_BUILD; they skip as well without an Arena installation.

The summer fog colour: the plan's `fog_color` is the RenderSettings fog of `Arena_Prison_Scripts` (BuildSettings 97, the summer Scripts scene and the
plan's `scripts` role), NOT of `Arena_Prison_Scripts_Winter` (234); the September spike plan carried the winter value by mistake (decision of
2026-11-28). The authored Scripts scene takes the value from the plan (ArenaPaths.Map.FogColorOrDefault, AuthorScriptsScene).

Nothing here hashes or copies Arena content: paths, indices, file existence and one fog colour only.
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
# The pins were measured on 0.6.2.0.48473 (2026-11-28). 0.6.2.0.48598 and 0.6.2.0.48767 (other hosts) share the resource streams; their
# BuildSettings were not read, so a different 0.6.2 build is accepted here only because a moved scene would fail loudly, not silently.
PINNED_ARENA_BUILD = ("0.6.2.",)
FOLDER = "Assets/Content/Locations/Arena_Prison/"

# index -> scene name, the whole Prison set the port touches. Roles as in tools/extract/plans/prison.json.
SCENES = {
    97: "Arena_Prison_Scripts",              # role scripts (excluded, replaced by the authored Scripts scene), the SUMMER scene
    98: "Arena_Prison",
    99: "Arena_Prison_Ai",                   # role ai, the NavMesh reference scene
    100: "Arena_Prison_DesignStuff",
    101: "Arena_Prison_Light",
    102: "Arena_Prison_TeamFight",
    103: "Arena_Prison_TeamFight_DesignStuff",
    205: "Arena_Prison_Sound",               # role sound
    226: "Arena_Prison_Grass",
    234: "Arena_Prison_Scripts_Winter",      # not exported, no role (like Yard's and Autoservice's Scripts_Winter)
    239: "Arena_Prison_TeamFight_Culling",   # role culling
}
# the six scenes of the key-source row and of the plan's content set
KEY_ROW = (98, 100, 101, 102, 103, 226)
ROLES = {"scripts": 97, "sound": 205, "culling": 239, "ai": 99}
# the plan's fog colour: RenderSettings.m_FogColor of level97 (summer), as float32 widened to double (read 2026-11-28 on 0.6.2.0.48473)
SUMMER_FOG = [0.11436131596565247, 0.10316292196512222, 0.07920660823583603]
WINTER_FOG = [0.5254902243614197, 0.4117647111415863, 0.32156863808631897]    # level234, the value of the spike plan: never again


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
        plan = json.loads((REPO / "tools/extract/plans/prison.json").read_text(encoding="utf-8"))
        records = plan["scenes"] + plan["anchor_scenes"] + plan["navmesh_scenes"] + plan["excluded_scenes"]
        seen = {}
        for r in records:
            self.assertEqual(r["asset_path"], f"{FOLDER}{r['name']}.unity")
            self.assertEqual(seen.setdefault(r["index"], r["name"]), r["name"], "one name per index")
        self.assertEqual(seen, SCENES)
        self.assertEqual(sorted(r["index"] for r in plan["scenes"]), sorted(KEY_ROW))
        roles = {r["role"]: r["index"] for r in plan["excluded_scenes"] if "role" in r}
        self.assertEqual(roles, ROLES)
        self.assertEqual(plan["source_mode"], "TeamFight")
        self.assertEqual([r["index"] for r in plan["anchor_scenes"]], [103])
        self.assertEqual([r["index"] for r in plan["navmesh_scenes"]], [99])

    def test_the_plan_loader_accepts_the_roles(self):
        import source_plan
        plan = source_plan.load_plan(REPO / "tools/extract/plans/prison.json")
        found = {r["role"]: r["index"] for r in plan["excluded_scenes"] if r.get("role")}
        self.assertEqual(found, ROLES)
        # the winter Scripts scene has no role: it is excluded without being read
        winter = next(r for r in plan["excluded_scenes"] if r["index"] == 234)
        self.assertNotIn("role", winter)

    def test_the_fog_colour_is_the_summer_scripts_scenes_not_the_winter_ones(self):
        plan = json.loads((REPO / "tools/extract/plans/prison.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["fog_color"], SUMMER_FOG)
        self.assertNotEqual(plan["fog_color"], WINTER_FOG)
        # the descriptor sidecar mirrors the plan's value (the Unity importer reads it through ArenaPaths.Map.fog_color)
        side = json.loads((REPO / "tools/maps/prison.json").read_text(encoding="utf-8"))
        self.assertEqual(side["fog_color"], plan["fog_color"])

    def test_the_key_source_row_names_exactly_the_content_scenes(self):
        table = json.loads((REPO / "tools/bundle/key-sources.json").read_text(encoding="utf-8"))
        row = table["maps"]["arena_prison"]
        self.assertEqual([e["index"] for e in row], list(KEY_ROW))
        self.assertEqual({e["index"]: e["scene"] for e in row}, {i: SCENES[i] for i in KEY_ROW})
        # the four raw resource streams of the row, sizes are pinned in KeySourcesTests.LISTED (4 files, 682,664,032 B, no .resource file)
        self.assertEqual([f for e in row for f in e["files"]],
                         ["sharedassets98.assets.resS", "sharedassets100.assets.resS", "sharedassets102.assets.resS", "sharedassets103.assets.resS"])


@unittest.skipUnless(HAVE_ARENA, "the installed Arena is not 0.6.2.x (or not installed): the Prison indices were measured on 0.6.2.0.48473")
class InstalledArenaIndexTests(unittest.TestCase):
    def test_every_pinned_index_holds_its_prison_scene(self):
        scenes = build_scenes()
        for index, name in SCENES.items():
            with self.subTest(index=index, scene=name):
                self.assertLess(index, len(scenes))
                self.assertEqual(scenes[index], f"{FOLDER}{name}.unity")

    # BuildSettings lists only one of the plan's Prison scenes twice: Arena_Prison_Light at 101 (the real one) and 263 (a stripped copy), measured
    # 2026-11-28 on 0.6.2.0.48473. The plan's index is the entry with the LARGEST sharedassets<N>.assets (source_plan.verify_scene_mapping). The
    # other copies of the family (TDM, TDM_DesignStuff, TDM_Light, Winter, Light_Winter, TDM_Culling_Winter) belong to modes the port does not
    # import and are listed only so that a new copy of a plan scene shows up here. Unlike Yard, the culling scene is listed once (239), so no tie.
    DUPLICATES = {"Arena_Prison_Light": [101, 263]}
    OTHER_COPIES = {"Arena_Prison_TDM": [233, 274], "Arena_Prison_TDM_DesignStuff": [227, 276], "Arena_Prison_TDM_Light": [238, 262, 277],
                    "Arena_Prison_Winter": [240, 275], "Arena_Prison_Light_Winter": [235, 278], "Arena_Prison_TDM_Culling_Winter": [242, 279]}

    def test_the_duplicate_entries_are_exactly_the_known_ones(self):
        scenes = build_scenes()
        for index, name in SCENES.items():
            with self.subTest(scene=name):
                self.assertEqual([i for i, s in enumerate(scenes) if s == f"{FOLDER}{name}.unity"], self.DUPLICATES.get(name, [index]))
        for name, copies in self.OTHER_COPIES.items():
            with self.subTest(other=name):
                self.assertEqual([i for i, s in enumerate(scenes) if s == f"{FOLDER}{name}.unity"], copies)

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

    def test_the_level_files_of_the_content_scenes_exist(self):
        for index in list(KEY_ROW) + [99, 97, 205, 239]:
            with self.subTest(index=index):
                self.assertTrue((ARENA_DATA / f"level{index}").is_file())
        for index in KEY_ROW + (99,):
            if index == 226:
                continue
            with self.subTest(sharedassets=index):
                self.assertTrue((ARENA_DATA / f"sharedassets{index}.assets").is_file())

    def test_the_source_plan_verifies_against_the_installed_arena(self):
        # the extractor's own scene mapping check (index, path and the largest-sharedassets rule), the one that fails if a scene moved
        import source_plan
        plan = source_plan.load_plan(REPO / "tools/extract/plans/prison.json")
        source_plan.verify_scene_mapping(plan, build_scenes(), ARENA_DATA)

    def test_the_plans_fog_colour_is_the_summer_scripts_scenes_render_settings(self):
        try:
            import UnityPy
        except ImportError:                                  # pragma: no cover
            self.skipTest("UnityPy is not installed")
        paths = [str(ARENA_DATA / "level97")]
        if (ARENA_DATA / "sharedassets97.assets").is_file():
            paths.append(str(ARENA_DATA / "sharedassets97.assets"))
        paths += [str(ARENA_DATA / "globalgamemanagers.assets"), str(ARENA_DATA / "resources.assets")]
        env = UnityPy.load(*paths)
        fogs = []
        for fname, f in env.files.items():
            if os.path.basename(fname) != "level97":
                continue
            for o in f.objects.values():
                if o.type.name == "RenderSettings":
                    t = o.read_typetree()
                    fogs.append([t["m_FogColor"][k] for k in "rgb"])
        self.assertEqual(len(fogs), 1)
        plan = json.loads((REPO / "tools/extract/plans/prison.json").read_text(encoding="utf-8"))
        for got, want in zip(fogs[0], plan["fog_color"]):
            self.assertAlmostEqual(got, want, places=7)


if __name__ == "__main__":
    unittest.main()
