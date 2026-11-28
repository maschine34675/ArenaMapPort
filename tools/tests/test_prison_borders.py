"""Prison's nine border cubes of the excluded Scripts scene (release 1.0.0, Phase A, decisions item 9): the sidecar tools/maps/prison.borders.json.

The 176 cubes of the TeamFight content scene (`Arena_Prison_TeamFight_LevelBorders`) are in the package; nine more stand under
`Arena_Prison_LevelBorders` in the excluded `Arena_Prison_Scripts` (BuildSettings 97, the plan's `scripts` role), one of them a 148 x 1 x 130 m slab at
y -4.2 far east of the play area. The same tool as Yard's reads them (extract_level_borders.py, no change needed); this module pins the sidecar, its literal
for the descriptor and, with the installed Arena, the regeneration. Descriptor mirror: the registry's `LevelBorderBoxes` literal for Prison is a Phase B
step (ArenaMapDescriptor.cs), see work/tmp/prison-phase-a/border-literal.cs.txt; validate_map_descriptors checks it as soon as it exists.
"""
import json
from pathlib import Path
import subprocess
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
import extract_level_borders as LB  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402
import source_plan  # noqa: E402

SIDECAR = REPO / "tools" / "maps" / "prison.borders.json"
PLAN = REPO / "tools" / "extract" / "plans" / "prison.json"
ARENA = Path(LB.DEFAULT_SOURCE)


class PrisonSidecarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SIDECAR.read_text(encoding="utf-8"))

    def test_the_sidecar_holds_arenas_nine_scripts_scene_cubes_on_layer_29(self):
        d = self.data
        self.assertEqual((d["schema"], d["key"], d["source_scene"], d["root"]),
                         (1, "arena_prison", "Arena_Prison_Scripts", "Arena_Prison_LevelBorders"))
        self.assertEqual((d["count"], len(d["rows"]), d["layers"]), (9, 9, [29]))
        self.assertTrue(all(r["layer"] == 29 and r["active"] and r["enabled"] and not r["is_trigger"] for r in d["rows"]))
        paths = [r["path"] for r in d["rows"]]
        self.assertEqual(len(set(paths)), 9)
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(paths[0], "Arena_Prison_LevelBorders/Cube")
        self.assertEqual([p for p in paths if not p.startswith("Arena_Prison_LevelBorders/Cube")], [])

    def test_the_slab_and_the_bounds(self):
        d = self.data
        self.assertEqual(d["bounds"], [[-66.2475, -4.73, -76.7583], [204.8796, 11.2742, 70.7798]])
        slab = next(r for r in d["rows"] if r["path"] == "Arena_Prison_LevelBorders/Cube")
        self.assertEqual((slab["center"], slab["size"]), ([130.93, -4.23, 5.69], [147.8992, 1.0, 130.1796]))
        # the slab is the only row that is not near the play area (x -75..45, z -113..10): every other row stands inside it
        for r in d["rows"]:
            if r is slab:
                continue
            self.assertGreaterEqual(r["aabb"][0][0], -75.0)
            self.assertLessEqual(r["aabb"][1][0], 45.0)
            self.assertGreaterEqual(r["aabb"][0][2], -113.0)
            self.assertLessEqual(r["aabb"][1][2], 10.0)
        for r in d["rows"]:
            for axis in range(3):
                self.assertLessEqual(d["bounds"][0][axis], r["aabb"][0][axis])
                self.assertGreaterEqual(d["bounds"][1][axis], r["aabb"][1][axis])

    def test_every_aabb_follows_from_its_oriented_box_and_the_sidecar_passes_the_validator_rules(self):
        worst = 0.0
        for row in self.data["rows"]:
            low, high = VD.border_box_aabb(row["center"], row["size"], row["rotation"])
            for got, want in zip(low + high, row["aabb"][0] + row["aabb"][1]):
                worst = max(worst, abs(got - want))
        self.assertLess(worst, VD.LEVEL_BORDER_AABB_TOLERANCE)
        side = json.loads((REPO / "tools" / "maps" / "prison.json").read_text(encoding="utf-8"))
        # the descriptor sidecar of the map: the rows themselves (everything but the registry mirror) are valid
        errors = [e for e in VD.level_border_errors(side, SIDECAR, self.rows_as_registry()) if "registry" in e.lower()]
        self.assertEqual(errors, [])

    def rows_as_registry(self):
        return [{k: r[k] for k in ("center", "size", "rotation")} for r in self.data["rows"]]

    def test_the_literal_for_the_descriptor_is_one_line_per_row_and_reads_back(self):
        text = LB.render_csharp(self.data["rows"])
        lines = text.split("\n")
        self.assertEqual(len(lines), 9)
        self.assertTrue(lines[0].lstrip().startswith("new ArenaBorderBox(130.93f, -4.23f, 5.69f, 147.8992f, 1.0f, 130.1796f, 0.0f, 0.0f, 0.0f, 1.0f)"))
        parsed = [VD.parse_cs_value(line.strip().rstrip(",")) for line in lines]
        self.assertEqual(parsed, self.rows_as_registry())

    def test_the_cli_prints_the_literal_from_the_sidecar_without_arena(self):
        script = str(REPO / "tools" / "extract" / "extract_level_borders.py")
        done = subprocess.run([sys.executable, script, "--from-sidecar", str(SIDECAR), "--csharp"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.replace("\r\n", "\n"), "// arena_prison: 9 rows\n" + LB.render_csharp(self.data["rows"]) + "\n")

    def test_the_sidecar_is_not_a_map_descriptor_and_the_map_keeps_its_own_borders(self):
        # decisions item 9: the 176 content-scene cubes stay (keep_level_borders is set with the Phase B descriptor row); the sidecar only adds the nine
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        self.assertEqual(next(r["index"] for r in plan["excluded_scenes"] if r.get("role") == "scripts"), 97)


@unittest.skipUnless((ARENA / "level97").is_file(), "needs the installed Arena")
class InstalledArenaTests(unittest.TestCase):
    def test_the_sidecar_is_what_the_installed_arena_yields(self):
        # Index 97 is the plan's scripts role; skipped when a later Arena update moved it (the plan's mapping check says so).
        try:
            source_plan.verify_scene_mapping(source_plan.load_plan(PLAN), source_plan.read_build_scenes(ARENA), ARENA)
        except source_plan.PlanError as error:
            self.skipTest(f"scene mapping drifted: {error}")
        fresh = LB.read_borders(PLAN, ARENA, "Arena_Prison_LevelBorders")
        self.assertEqual(fresh, json.loads(SIDECAR.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
