"""Area-light extractor (tools/extract/extract_arealights.py): synthetic decoder, validator, follow-rule and matching tests, static pins against the
tracked sidecars, and real-data checks of the seven exported files.

The fixtures are synthetic numbers: no Arena row, hash or text is in this module. The real-data classes read the ignored
work/extract/arealights/<map_key>/arealights.json (ARENAMAPPORT_WORK_DIR points at another checkout's work/) and skip without it; the
re-extraction test also needs the installed Arena (ARENAMAPPORT_ARENA_DATA) and the accepted packages.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
import extract_arealights as A  # noqa: E402

WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
ARENA_DATA = Path(os.environ.get("ARENAMAPPORT_ARENA_DATA") or A.SOURCE)
SEVEN = ("arena_equator", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_railwaystation")
ROWS = dict(arena_equator=2, arena_airpit=39, arena_bowl=30, arena_iceberg=11, arena_autoservice=29, arena_yard=15, arena_railwaystation=160)


def area_record(**c):
    """A synthetic 180-byte AreaLight payload with every decoded word set (the layout of the module docstring of the extractor)."""
    p = dict(enabled=1, intensity=2.0, size=0.5, length=8.0, depth=1.0, clip=(4.5, 0.75, 1.5), angle=100.0, hardness=0.0, specular=1.0,
             color=(1.0, 0.5, 0.25, 1.0), ambient=0, negative=0, spec=1, render_source=0, flag34=0, source_color=(1.0, 1.0, 1.0, 1.0))
    p.update(c)
    w = [0] * 45
    w[3] = p["enabled"]
    raw = bytearray(struct.pack("<45I", *w))
    struct.pack_into("<4f", raw, 8 * 4, p["intensity"], p["size"], p["length"], p["depth"])
    struct.pack_into("<3f", raw, 12 * 4, *p["clip"])
    struct.pack_into("<3f", raw, 15 * 4, p["angle"], p["hardness"], p["specular"])
    struct.pack_into("<4f", raw, 18 * 4, *p["color"])
    struct.pack_into("<4I", raw, 22 * 4, p["ambient"], p["negative"], p["spec"], p["render_source"])
    struct.pack_into("<I", raw, 34 * 4, p["flag34"])
    struct.pack_into("<4f", raw, 35 * 4, *p["source_color"])
    struct.pack_into("<I", raw, 39 * 4, 7)    # an undecoded pointer word: must not matter
    return bytes(raw)


def fade_record(**c):
    p = dict(enabled=1, cull=40.0, start=35.0, end=40.0, keys=2, key0=(0.0, 1.0, 0.0, 0.0), key1=(1.0, 0.0, 0.0, 0.0), maximum=3.8, lamp=0)
    p.update(c)
    w = [0] * 50
    w[3], w[30], w[49] = p["enabled"], p["keys"], p["lamp"]
    raw = bytearray(struct.pack("<50I", *w))
    struct.pack_into("<f", raw, 8 * 4, p["cull"])
    struct.pack_into("<2f", raw, 28 * 4, p["start"], p["end"])
    struct.pack_into("<4f", raw, 31 * 4, *p["key0"])
    struct.pack_into("<4f", raw, 38 * 4, *p["key1"])
    struct.pack_into("<f", raw, 48 * 4, p["maximum"])
    return bytes(raw)


def row(i=0, **c):
    r = {"id": f"S|P/Light|{i}", "scene": "S", "path": "P/Light", "position": [1.0, 2.0, 3.0], "rotation": [0.0, 0.0, 0.0, 1.0],
         "lossy_scale": [1.0, 1.0, 1.0], "active_in_hierarchy": True, "follow": False, "intensity": 3.8, "area_intensity": 2.0, "size": 0.5,
         "length": 8.0, "depth": 1.0, "clip": [4.5, 0.75, 1.5], "angle": 100.0, "hardness": 0.0, "specular_scale": 1.0,
         "color": [1.0, 0.5, 0.25, 1.0], "ambient": False, "negative": False, "specular": True, "render_source": False, "flag34": 0,
         "fade": {"start": 35.0, "end": 40.0, "cull": 40.0}, "group": "P"}
    r.update(c)
    return r


def graph(rows=None, map_key="arena_yard", **census):
    rows = [row(0)] if rows is None else rows
    cen = dict(source_area_lights=len(rows), source_active=len(rows), package_rows=len(rows), follow_rows=sum(1 for r in rows if r["follow"]),
               twins=0, missing_in_package=0,
               dead_fade_rows=sum(1 for r in rows if r["fade"] and r["fade"]["end"] <= r["fade"]["start"]),
               no_fade_rows=sum(1 for r in rows if r["fade"] is None), render_source_true=sum(1 for r in rows if r["render_source"]))
    cen.update(census)
    return {"schema_version": 1, "map_key": map_key, "generator": A.GENERATOR, "census": cen, "scenes": ["S"], "lights": rows}


def pobj(i, name, parent=None, pos=(0, 0, 0), active=True, comps=("MeshRenderer",)):
    return {"id": i, "name": name, "parent_id": parent, "active": active, "local_position": list(pos), "local_rotation": [0, 0, 0, 1],
            "local_scale": [1, 1, 1], "components": [{"type": c} for c in comps]}


def arow(scene, path, pos, **c):
    return dict(scene=scene, path=path, position=list(pos), area={"intensity": 1.0, "k": c.get("k", 0)}, fade=None)


class DecoderTests(unittest.TestCase):
    def test_every_decoded_word_is_read_from_its_place(self):
        self.assertEqual((len(area_record()), len(fade_record())), (180, 200))
        a = A.decode_area_light(area_record(ambient=1, negative=1, spec=0, render_source=1, flag34=1, enabled=0))
        self.assertEqual((a["intensity"], a["size"], a["length"], a["depth"]), (2.0, 0.5, 8.0, 1.0))
        self.assertEqual((a["clip"], a["angle"], a["hardness"], a["specular_scale"], a["color"]), ([4.5, 0.75, 1.5], 100.0, 0.0, 1.0, [1.0, 0.5, 0.25, 1.0]))
        self.assertEqual((a["ambient"], a["negative"], a["specular"], a["render_source"], a["flag34"], a["enabled"]), (True, True, False, True, 1, False))
        f = A.decode_fade(fade_record())
        self.assertEqual((f["cull"], f["start"], f["end"]), (40.0, 35.0, 40.0))
        self.assertAlmostEqual(f["max_intensity"], 3.8, places=6)

    def test_a_record_of_another_size_fails_closed(self):
        for n in (179, 181, 200):
            with self.assertRaises(ValueError):
                A.decode_area_light(area_record() + b"\0" * (n - 180) if n > 180 else area_record()[:n])
        for n in (199, 201):
            with self.assertRaises(ValueError):
                A.decode_fade(fade_record() + b"\0" if n > 200 else fade_record()[:n])

    def test_flags_and_fixed_words_must_hold_their_measured_values(self):
        for key in ("ambient", "negative", "spec", "render_source", "flag34", "enabled"):
            with self.assertRaises(ValueError, msg=key):
                A.decode_area_light(area_record(**{key: 2}))
        raw = bytearray(area_record())
        raw[26 * 4] = 1                                  # a word the data keeps at zero
        with self.assertRaises(ValueError):
            A.decode_area_light(bytes(raw))
        raw = bytearray(area_record())
        raw[7 * 4] = 3                                   # a carried name
        with self.assertRaises(ValueError):
            A.decode_area_light(bytes(raw))
        with self.assertRaises(ValueError):
            A.decode_area_light(area_record(intensity=float("nan")))

    def test_the_fade_curve_must_be_the_default_ease_in_out(self):
        for bad in (dict(keys=3), dict(key1=(1.0, 0.5, 0.0, 0.0)), dict(key0=(0.0, 1.0, 1.0, 0.0)), dict(key1=(2.0, 0.0, 0.0, 0.0)),
                    dict(lamp=1), dict(cull=39.0), dict(start=-1.0), dict(enabled=3)):
            with self.assertRaises(ValueError, msg=str(bad)):
                A.decode_fade(fade_record(**bad))

    def test_the_effective_intensity_follows_the_fade_component(self):
        area = A.decode_area_light(area_record(intensity=2.0))
        self.assertAlmostEqual(A.effective_intensity(area, A.decode_fade(fade_record(maximum=3.8))), 3.8, places=6)
        self.assertEqual(A.effective_intensity(area, A.decode_fade(fade_record(maximum=0.0))), 0.0)       # 0 is a value
        self.assertEqual(A.effective_intensity(area, A.decode_fade(fade_record(maximum=-10.0))), 2.0)     # unset: the editor value
        self.assertEqual(A.effective_intensity(area, None), 2.0)

    def test_the_clip_box_must_enclose_the_emitter(self):
        A.check_row_geometry(A.decode_area_light(area_record()))
        for bad in (dict(clip=(3.5, 0.75, 1.5)), dict(clip=(4.5, 0.4, 1.5)), dict(clip=(4.5, 0.75, 0.9)), dict(size=0.0), dict(angle=180.0),
                    dict(hardness=1.0), dict(specular=9.0), dict(color=(5.0, 0, 0, 1))):
            with self.assertRaises(ValueError, msg=str(bad)):
                A.check_row_geometry(A.decode_area_light(area_record(**bad)))

    def test_float32_values_print_as_their_short_decimal(self):
        self.assertEqual(A.f32(0.20000000298023224), 0.2)
        self.assertEqual(A.f32(2.718281828459045), 2.7182817)
        self.assertEqual(A.rnd(-1e-9, 4), 0.0)
        self.assertEqual(str(A.rnd(-1e-9, 4)), "0.0")


class ValidatorTests(unittest.TestCase):
    def bad(self, rows=None, mutate=None, key="arena_yard", **census):
        g = graph(rows, **census)
        if mutate:
            mutate(g)
        with self.assertRaises(ValueError):
            A.validate_arealights(g, key)

    def test_a_good_file_is_accepted_and_extra_fields_are_ignored(self):
        A.validate_arealights(graph(), "arena_yard")
        g = graph()
        g["future"] = 1
        g["lights"][0]["note"] = "x"
        A.validate_arealights(g, "arena_yard")

    def test_a_dead_fade_row_is_valid_in_the_file(self):
        r = row(0, fade={"start": 80.0, "end": 12.0, "cull": 12.0})
        A.validate_arealights(graph([r]), "arena_yard")
        self.assertEqual(graph([r])["census"]["dead_fade_rows"], 1)

    def test_a_row_without_a_fade_component_is_valid(self):
        A.validate_arealights(graph([row(0, fade=None)]), "arena_yard")

    def test_schema_and_identity(self):
        self.bad(mutate=lambda g: g.update(schema_version=2))
        self.bad(mutate=lambda g: g.pop("schema_version"))
        self.bad(key="arena_equator")                       # map key mismatch
        self.bad(mutate=lambda g: g.update(map_key="arena_bay5"), key="arena_bay5")   # a map without area lights
        self.bad(rows=[])
        self.bad(rows=[row(i, id=f"S|P|{i}") for i in range(A.MAX_ROWS + 1)])
        self.bad(rows=[row(0), row(0)])                     # duplicate ids

    def test_numbers_must_be_finite_and_in_range(self):
        self.bad(rows=[row(0, intensity=float("nan"))])
        self.bad(rows=[row(0, position=[float("inf"), 0, 0])])
        self.bad(rows=[row(0, intensity=-0.1)])
        self.bad(rows=[row(0, intensity=100.5)])
        self.bad(rows=[row(0, size=0.0)])
        self.bad(rows=[row(0, length=0.0)])
        self.bad(rows=[row(0, depth=-0.1)])
        self.bad(rows=[row(0, angle=180.0)])
        self.bad(rows=[row(0, hardness=1.0)])
        self.bad(rows=[row(0, specular_scale=8.5)])
        self.bad(rows=[row(0, color=[4.5, 0, 0, 1])])
        self.bad(rows=[row(0, color=[1, 1, 1])])
        self.bad(rows=[row(0, intensity="3.8")])

    def test_a_negative_row_is_refused(self):
        self.bad(rows=[row(0, negative=True)])

    def test_flags_rotation_and_fade(self):
        self.bad(rows=[row(0, flag34=2)])
        self.bad(rows=[row(0, flag34=True)])
        self.bad(rows=[row(0, ambient=1)])
        self.bad(rows=[row(0, rotation=[0, 0, 0, 2.0])])
        self.bad(rows=[row(0, fade={"start": 35.0, "end": 40.0, "cull": 45.0})])
        self.bad(rows=[row(0, fade={"start": -1.0, "end": 40.0, "cull": 40.0})])
        self.bad(rows=[row(0, fade={"start": 35.0, "end": 40.0})])

    def test_every_field_is_required(self):
        for key in A.ROW_FIELDS:
            g = graph()
            g["lights"][0].pop(key)
            with self.assertRaises(ValueError, msg=key):
                A.validate_arealights(g, "arena_yard")

    def test_the_census_must_describe_the_rows(self):
        self.bad(package_rows=2)
        self.bad(follow_rows=1)
        self.bad(dead_fade_rows=1)
        self.bad(no_fade_rows=1)
        self.bad(render_source_true=1)
        self.bad(mutate=lambda g: g["census"].pop("twins"))


class RuleTests(unittest.TestCase):
    def rules(self):
        doors = {"poses": [
            {"barrier": "DOORS", "part": "LIGHT_1", "node": "GREEN", "switch": {"closed": False, "open": True}},
            {"barrier": "EXIT", "part": "lamp (1)", "node": "a/Point light", "switch": {"closed": False, "open": True}},
            {"barrier": "GATES", "part": "leaf", "node": "", "at": [1, 2, 3]}]}
        modes = {"capture_point": {"lights": [{"path": "CAPTURE_POINT/LIGHT "}]}, "spawn_bounds": [{"path": "SPAWNS/BOUND"}]}
        return A.Rules({"opened_barriers": ["GATES"], "start_gates": None, "held_gates": ["HELD/X"]}, doors, modes)

    def test_a_switch_row_node_and_a_mode_object_make_a_follow_row(self):
        r = self.rules()
        self.assertTrue(r.is_follow("DOORS/LIGHT_1/GREEN/AreaLight (2)"))
        self.assertTrue(r.is_follow("EXIT/lamp (1)/a/Point light/AreaLight"))
        self.assertTrue(r.is_follow("CAPTURE_POINT/LIGHT /LIGHT/AreaLight"))     # the trailing space of the authored name is part of the path

    def test_a_barrier_root_or_a_sibling_is_not_a_follow_row(self):
        r = self.rules()
        self.assertFalse(r.is_follow("EXIT/Exit1 (3)/AreaLight"))                # under the barrier root, not under a switch node
        self.assertFalse(r.is_follow("DOORS/LIGHT_2/GREEN/AreaLight"))
        self.assertFalse(r.is_follow("DOORS/LIGHT_1"))
        self.assertFalse(r.is_follow("DOORS/LIGHT_1/GREEN2/AreaLight"))          # a name that merely starts with the node's
        self.assertFalse(r.is_follow("CAPTURE_POINTS/LIGHT/AreaLight"))

    def test_a_light_under_a_moved_node_or_a_barrier_is_refused_for_non_follow_rows(self):
        r = self.rules()
        self.assertEqual(r.refused_place("GATES/leaf/AreaLight"), "GATES")
        self.assertEqual(r.refused_place("HELD/X/AreaLight"), "HELD/X")
        self.assertIsNone(r.refused_place("OTHER/AreaLight"))
        self.assertIsNone(r.refused_place("EXIT/Exit1/AreaLight"))              # a switch barrier root is not a moved place

    def test_group_names(self):
        self.assertEqual(A.group_of("SBG_Foo/OO/HALL/AREA/AreaLight (1)"), "HALL")
        self.assertEqual(A.group_of("SBG_Foo/Bar/AreaLight"), "Bar")
        self.assertEqual(A.group_of("STENCILS/AreaLight"), "STENCILS")

    def test_composed_transform_follows_unity_order(self):
        s = 2 ** -0.5
        chain = [dict(position=[10, 0, 0], rotation=[0, s, 0, s], scale=[1, 1, 1]), dict(position=[0, 0, 1], rotation=[0, 0, 0, 1], scale=[2, 2, 2])]
        m, q = A.compose(chain)
        self.assertAlmostEqual(float(m[0, 3]), 11.0)             # +z child of a parent turned 90 degrees about y lands on +x
        self.assertAlmostEqual(float(m[2, 3]), 0.0, places=6)
        self.assertAlmostEqual(abs(q[1]), s)
        self.assertAlmostEqual(float((m[:3, 0] ** 2).sum() ** .5), 2.0)


def synth(path, negative=False, follow=False, scene="S"):
    area = dict(negative=negative)
    return dict(scene=scene, path=path, follow=follow, active=True, area=area)


class NegativeNotBuiltTests(unittest.TestCase):
    """NEGATIVE_NOT_BUILT: negative lights are never built, the count is pinned per map (synthetic rows only)."""
    TABLE = {"m": 2}

    def test_every_active_negative_row_is_dropped_on_any_path_and_counted(self):
        rows = [synth("STENCILS/A", True), synth("OTHER/B"), synth("ANYWHERE/C", True), synth("OTHER/D")]
        kept, n = A.drop_negative_rows("m", rows, self.TABLE)
        self.assertEqual((n, [r["path"] for r in kept]), (2, ["OTHER/B", "OTHER/D"]))

    def test_a_negative_follow_row_fails(self):
        with self.assertRaisesRegex(ValueError, "follow row"):
            A.drop_negative_rows("m", [synth("A", True), synth("B", True, follow=True)], self.TABLE)

    def test_a_negative_follow_row_fails_even_when_it_is_inactive(self):
        r = synth("B", True, follow=True)
        r["active"] = False
        with self.assertRaisesRegex(ValueError, "follow row"):
            A.drop_negative_rows("m", [synth("A", True), r], self.TABLE)

    def test_a_wrong_count_fails(self):
        for rows in ([synth("A", True)], [synth("A", True)] * 3, []):
            with self.assertRaisesRegex(ValueError, "the pin says 2"):
                A.drop_negative_rows("m", rows, self.TABLE)

    def test_a_map_with_pin_zero_fails_on_a_negative_row(self):
        with self.assertRaisesRegex(ValueError, "the pin says 0"):
            A.drop_negative_rows("other", [synth("A", True), synth("B")], self.TABLE)
        rows = [synth("A"), synth("B")]
        self.assertEqual(A.drop_negative_rows("other", rows, self.TABLE), (rows, 0))

    def test_the_table_and_the_census(self):
        self.assertEqual(A.NEGATIVE_NOT_BUILT, {"arena_equator": 3, "arena_bowl": 1, "arena_railwaystation": 2})
        for key, n in A.NEGATIVE_NOT_BUILT.items():
            self.assertIn(key, A.EXPECTED_CENSUS)
        eq = A.EXPECTED_CENSUS["arena_equator"]
        self.assertEqual((eq["source_area_lights"], eq["source_active"], eq["package_rows"], eq["follow_rows"], eq["no_fade_rows"]), (13, 5, 2, 2, 2))
        self.assertEqual(eq["source_active"] - eq["package_rows"], A.NEGATIVE_NOT_BUILT["arena_equator"])
        bowl = A.EXPECTED_CENSUS["arena_bowl"]
        self.assertEqual((bowl["source_active"], bowl["package_rows"]), (31, 30))
        rs = A.EXPECTED_CENSUS["arena_railwaystation"]
        self.assertEqual((rs["source_area_lights"], rs["source_active"], rs["package_rows"], rs["dead_fade_rows"], rs["no_fade_rows"]), (174, 162, 160, 1, 3))


class MatchTests(unittest.TestCase):
    def scenes(self):
        a = A.PackageScene("A", [pobj(1, "Root"), pobj(2, "L", 1, (1, 0, 0)), pobj(3, "L", 1, (5, 0, 0))])
        b = A.PackageScene("B", [pobj(1, "Root"), pobj(2, "L", 1, (1, 0, 0)), pobj(3, "Pair", 1, (9, 0, 0)), pobj(4, "Pair", 1, (9, 0, 0)), pobj(5, "Only", 1, (7, 0, 0))])
        return dict(A=a, B=b)

    def test_same_scene_is_preferred_and_position_tells_repeated_paths_apart(self):
        rows = [arow("A", "Root/L", (5, 0, 0)), arow("A", "Root/L", (1, 0, 0))]
        matched, twins, missing = A.match_rows(rows, ["A", "B"], self.scenes())
        self.assertEqual([(m[1], m[2]["id"]) for m in matched], [("A", 3), ("A", 2)])
        self.assertEqual((twins, missing), (0, []))

    def test_a_light_of_a_partial_scene_finds_its_owner_in_another_scene(self):
        matched, twins, missing = A.match_rows([arow("A", "Root/Only", (7, 0, 0))], ["A", "B"], self.scenes())
        self.assertEqual(missing, [])
        self.assertEqual(matched[0][1], "B")

    def test_the_same_light_seen_in_two_scenes_is_one_row(self):
        rows = [arow("B", "Root/L", (1, 0, 0)), arow("A", "Root/L", (1, 0, 0))]
        # the first row owns B's object; the second (scene A has its own object at that spot) matches A, so use a scene without one
        scenes = self.scenes()
        rows = [arow("B", "Root/Pair", (9, 0, 0)), arow("A", "Root/Pair", (9, 0, 0))]
        rows[0]["k"] = 1
        matched, twins, missing = A.match_rows(rows, ["A", "B"], scenes)      # two owners at one spot: a pair, both are kept
        self.assertEqual((len(matched), twins), (2, 0))
        single = A.PackageScene("B", [pobj(1, "Root"), pobj(2, "L", 1, (1, 0, 0))])
        rows = [arow("B", "Root/L", (1, 0, 0)), arow("C", "Root/L", (1, 0, 0))]
        matched, twins, missing = A.match_rows(rows, ["B", "C"], dict(B=single))
        self.assertEqual((len(matched), twins), (1, 1))

    def test_a_different_light_on_a_taken_owner_is_refused(self):
        single = A.PackageScene("B", [pobj(1, "Root"), pobj(2, "L", 1, (1, 0, 0))])
        rows = [arow("B", "Root/L", (1, 0, 0)), arow("C", "Root/L", (1, 0, 0))]
        rows[1]["area"] = {"intensity": 2.0}
        with self.assertRaises(ValueError):
            A.match_rows(rows, ["B", "C"], dict(B=single))
        rows = [arow("B", "Root/L", (1, 0, 0)), arow("B", "Root/L", (1, 0, 0))]       # the same scene twice: never a twin
        with self.assertRaises(ValueError):
            A.match_rows(rows, ["B"], dict(B=single))

    def test_two_owners_at_one_position_need_two_rows(self):
        with self.assertRaises(ValueError):
            A.match_rows([arow("B", "Root/Pair", (9, 0, 0))], ["A", "B"], self.scenes())

    def test_a_light_without_an_owner_is_missing(self):
        matched, twins, missing = A.match_rows([arow("A", "Root/L", (50, 0, 0)), arow("A", "Nope", (1, 0, 0))], ["A", "B"], self.scenes())
        self.assertEqual((matched, twins, len(missing)), ([], 0, 2))

    def test_package_scene_paths_activity_and_components(self):
        s = A.PackageScene("A", [pobj(1, "Root", active=False), pobj(2, "L", 1, comps=("MeshRenderer", "Light")), pobj(3, "X", None)])
        o = s.by_id[2]
        self.assertEqual(s.path(o), "Root/L")
        self.assertFalse(s.active(o))
        self.assertTrue(s.active(s.by_id[3]))
        self.assertTrue(s.has_component(o, "Light"))
        self.assertFalse(s.has_component(s.by_id[1], "Light"))


class FileTests(unittest.TestCase):
    def test_the_text_is_deterministic_and_reads_back(self):
        g = graph([row(0), row(1, id="S|P/Light|1", position=[-0.0, 1.5, 2.25])])
        text = A.render(g)
        self.assertEqual(text, A.render(deepcopy(g)))
        self.assertEqual(json.loads(text), g)
        self.assertTrue(text.endswith("}\n") and text.count("\n") == 11)
        self.assertEqual(list(json.loads(text)), ["schema_version", "map_key", "generator", "census", "scenes", "lights"])
        self.assertNotIn("NaN", text)

    def test_writing_is_atomic_and_size_limited(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "x"
            n = A.write_file(graph(), out)
            self.assertEqual((out / "arealights.json").stat().st_size, n)
            self.assertFalse((out / "arealights.json.tmp").exists())
            self.assertEqual(A.write_file(graph(), out), n)
            big = graph([row(i, id=f"S|{'p' * 300}|{i}", path="p" * 300) for i in range(256)])
            self.assertGreater(len(A.render(big).encode()), 0)
            if len(A.render(big).encode()) > A.MAX_FILE_BYTES:
                with self.assertRaises(ValueError):
                    A.write_file(big, out)

    def test_no_key_names_a_hash_or_game_text(self):
        keys = set(A.ROW_FIELDS) | set(A.CENSUS_KEYS) | {"schema_version", "map_key", "generator", "census", "scenes", "lights"}
        for k in keys:
            self.assertFalse(any(w in k.lower() for w in ("sha", "hash", "text", "locale", "name")), k)


class StaticPinTests(unittest.TestCase):
    def test_the_map_tables_agree(self):
        self.assertEqual(tuple(A.SCENES), SEVEN)
        for table in (A.PACKAGES, A.EXPECTED_CENSUS, A.SCRIPTS_SCENES):
            self.assertEqual(tuple(table), SEVEN)
        for key, census in A.EXPECTED_CENSUS.items():
            self.assertEqual(tuple(census), A.CENSUS_KEYS)
            self.assertEqual(census["package_rows"], ROWS[key])
        self.assertEqual({k: v["follow_rows"] for k, v in A.EXPECTED_CENSUS.items() if v["follow_rows"]}, dict(arena_equator=2, arena_autoservice=12))
        self.assertEqual({k: v["dead_fade_rows"] for k, v in A.EXPECTED_CENSUS.items() if v["dead_fade_rows"]}, dict(arena_railwaystation=1))
        self.assertEqual({k: v["twins"] for k, v in A.EXPECTED_CENSUS.items() if v["twins"]}, dict(arena_airpit=20))
        self.assertEqual({k: v["missing_in_package"] for k, v in A.EXPECTED_CENSUS.items() if v["missing_in_package"]}, dict(arena_airpit=6))
        self.assertEqual(set(A.MISSING_IN_PACKAGE_PREFIX), {"arena_airpit"})

    def test_the_scene_sets_equal_the_tracked_sidecars(self):
        for key, scenes in A.SCENES.items():
            sidecar = json.loads((REPO / "tools" / "maps" / (key.removeprefix("arena_") + ".json")).read_text(encoding="utf-8"))
            self.assertEqual({n for n in sidecar["all_scene_names"] if not n.endswith("_Scripts")}, set(scenes.values()), key)
            self.assertEqual(len(set(scenes)), len(scenes))
            self.assertNotIn(A.SCRIPTS_SCENES[key], scenes)

    def test_bay5_and_prison_are_refused_with_a_message(self):
        for key in A.NO_AREA_LIGHTS:
            self.assertNotIn(key, A.SCENES)
            with tempfile.TemporaryDirectory() as t:
                self.assertEqual(A.main(["--map", key, "--output", str(Path(t) / "o"), "--source", t]), 1)
                self.assertFalse((Path(t) / "o").exists())
            with self.assertRaises(ValueError) as caught:
                A.export_map(REPO, key)
            self.assertIn("no area lights", str(caught.exception))

    def test_the_output_may_not_lie_inside_the_source(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(A.main(["--map", "arena_yard", "--output", str(Path(t) / "inside"), "--source", t]), 1)

    def test_the_maps_with_area_lights_are_the_validators_list(self):
        try:
            from validate_map_descriptors import AREALIGHT_MAP_KEYS
        except ImportError:
            self.skipTest("AREALIGHT_MAP_KEYS does not exist yet (package C)")
        self.assertEqual(tuple(AREALIGHT_MAP_KEYS), SEVEN)

    def test_the_sidecar_rules_give_the_expected_follow_places(self):
        eq, _ = A.load_rules("arena_equator")
        self.assertTrue(eq.is_follow("CAPTURE_POINT/EQUATOR_CAPTURE_POINT_LIGHT /LIGHT/AreaLight"))
        self.assertFalse(eq.is_follow("EXIT_LIGHT_EMISSIVE/Exit1 (1)/AreaLight"))          # the eight inactive exit lights are not follow rows
        au, _ = A.load_rules("arena_autoservice")
        self.assertTrue(au.is_follow("DOORS/LIGHT_2/RED/AreaLight"))
        self.assertTrue(au.is_follow("DOORS/LIGHT_3/GREEN/AreaLight (7)"))
        self.assertFalse(au.is_follow("DOORS/big_gate_metal/AreaLight"))
        for key in SEVEN:
            rules, _ = A.load_rules(key)
            self.assertFalse(rules.is_follow("NOWHERE/AreaLight"), key)


def exported(key):
    path = WORK / "extract" / "arealights" / key / "arealights.json"
    if not path.is_file():
        raise unittest.SkipTest(f"{path} is not available (python tools/extract/extract_arealights.py --map all --output work/extract/arealights; "
                                "ARENAMAPPORT_WORK_DIR points at another checkout's work/)")
    return json.loads(path.read_text(encoding="utf-8")), path


class RealFileTests(unittest.TestCase):
    """The seven exported files (ignored work/extract/arealights)."""

    def test_row_counts_follow_rows_and_the_census(self):
        for key in SEVEN:
            d, path = exported(key)
            A.validate_arealights(d, key)
            self.assertEqual(len(d["lights"]), ROWS[key], key)
            self.assertEqual(d["census"], A.EXPECTED_CENSUS[key], key)
            self.assertEqual(d["scenes"], list(A.SCENES[key].values()), key)
            self.assertLessEqual(path.stat().st_size, A.MAX_FILE_BYTES)
            self.assertEqual(sum(1 for x in d["lights"] if x["follow"]), A.EXPECTED_CENSUS[key]["follow_rows"], key)

    def test_ids_are_unique_and_rows_are_in_scene_path_position_order(self):
        for key in SEVEN:
            d, _ = exported(key)
            ids = [x["id"] for x in d["lights"]]
            self.assertEqual(len(set(ids)), len(ids))
            order = {n: i for i, n in enumerate(d["scenes"])}
            keys = [(order[x["scene"]], x["path"], tuple(x["position"])) for x in d["lights"]]
            self.assertEqual(keys, sorted(keys), key)
            for x in d["lights"]:
                self.assertTrue(x["id"].startswith(x["scene"] + "|" + x["path"] + "|"))

    def test_follow_rows_sit_under_a_switch_node_or_a_mode_object_and_equator_has_none_under_the_exit_lights(self):
        for key in SEVEN:
            d, _ = exported(key)
            rules, _ = A.load_rules(key)
            for x in d["lights"]:
                self.assertEqual(x["follow"], rules.is_follow(x["path"]), x["id"])
                if not x["follow"]:
                    self.assertTrue(x["active_in_hierarchy"], x["id"])
                    self.assertIsNone(rules.refused_place(x["path"]), x["id"])
        eq, _ = exported("arena_equator")
        self.assertEqual(sum(1 for x in eq["lights"] if x["path"].startswith("EXIT_LIGHT_EMISSIVE/")), 0)
        au, _ = exported("arena_autoservice")
        follow = [x for x in au["lights"] if x["follow"]]
        self.assertEqual((len(follow), sum(1 for x in follow if x["active_in_hierarchy"])), (12, 6))   # six RED lit in Arena, six GREEN dark in Arena

    def test_air_pit_keeps_one_row_per_package_owner(self):
        d, _ = exported("arena_airpit")
        c = d["census"]
        self.assertEqual((c["source_active"], c["twins"], c["missing_in_package"], c["package_rows"]), (65, 20, 6, 39))
        self.assertEqual(c["source_active"] - c["twins"] - c["missing_in_package"], c["package_rows"])
        keys = {(x["scene"], x["path"], tuple(x["position"])) for x in d["lights"]}
        self.assertEqual(len(keys), 39)

    def test_railway_station_keeps_its_one_dead_row_and_the_same_position_pair(self):
        d, _ = exported("arena_railwaystation")
        dead = [x for x in d["lights"] if x["fade"] and x["fade"]["end"] <= x["fade"]["start"]]
        self.assertEqual(len(dead), 1)
        self.assertEqual((dead[0]["fade"]["start"], dead[0]["fade"]["end"]), (80.0, 12.0))
        spots = {}
        for x in d["lights"]:
            spots.setdefault(tuple(round(v, 2) for v in x["position"]), []).append(x["id"])
        self.assertEqual(sorted(len(v) for v in spots.values() if len(v) > 1), [2])
        self.assertEqual(len(spots) + 1, 160)

    def test_the_railway_control_statistics(self):
        d, _ = exported("arena_railwaystation")
        L = d["lights"]
        self.assertEqual(len(L), 160)
        self.assertAlmostEqual(sum(x["area_intensity"] for x in L), 140.27, places=1)     # the AreaLight values as authored
        self.assertAlmostEqual(sum(x["intensity"] for x in L), 138.11, places=1)          # the fade component's maximum where it differs (one light, 2.76 -> 0.6)
        self.assertEqual([x["id"] for x in L if abs(x["intensity"] - x["area_intensity"]) > 1e-6].__len__(), 1)
        self.assertEqual((sum(x["ambient"] for x in L), sum(x["negative"] for x in L), sum(x["specular"] for x in L)), (66, 0, 115))
        self.assertEqual(sum(x["render_source"] for x in L), 0)
        self.assertEqual(sum(1 for x in L if x["fade"] is None), 3)

    def test_equator_has_its_two_follow_rows_and_no_negative_row(self):
        eq, _ = exported("arena_equator")
        self.assertEqual((len(eq["lights"]), sum(x["follow"] for x in eq["lights"]), sum(x["negative"] for x in eq["lights"])), (2, 2, 0))
        self.assertFalse(any(x["path"].startswith("STENCILS/") for x in eq["lights"]))

    def test_no_real_file_carries_a_negative_row(self):
        for key in SEVEN:
            d, _ = exported(key)
            self.assertFalse(any(x["negative"] for x in d["lights"]), key)

    def test_the_dropped_rows_of_bowl_and_railway_station_are_gone_and_the_dead_row_stays(self):
        bowl, _ = exported("arena_bowl")
        self.assertFalse(any("FANZONE_LIGHT/AreaLight Group/AreaLight|" in x["id"] for x in bowl["lights"]))
        rs, _ = exported("arena_railwaystation")
        self.assertFalse(any(x["path"].endswith(("WAITING_HALL/AREA_LIGHT/AreaLight (107)", "WAITING_HALL/AREA_LIGHT/AreaLight (111)")) for x in rs["lights"]))
        self.assertTrue(any(x["path"].endswith("WAITING_HALL/AREA_LIGHT/AreaLight (116)") and x["fade"]["end"] <= x["fade"]["start"] for x in rs["lights"]))

    def test_what_the_other_maps_pin(self):
        eq, _ = exported("arena_equator")
        self.assertEqual((sum(x["negative"] for x in eq["lights"]), sum(x["ambient"] for x in eq["lights"]), sum(1 for x in eq["lights"] if x["fade"])), (0, 2, 0))
        au, _ = exported("arena_autoservice")
        self.assertEqual(sum(1 for x in au["lights"] if x["fade"] is None), 12)
        self.assertEqual(sum(x["flag34"] for x in exported("arena_iceberg")[0]["lights"]), 2)
        self.assertEqual(sum(x["flag34"] for x in exported("arena_airpit")[0]["lights"]), 20)

    def test_a_row_carries_no_hash_and_no_extra_key(self):
        for key in SEVEN:
            d, _ = exported(key)
            self.assertEqual(set(d), {"schema_version", "map_key", "generator", "census", "scenes", "lights"})
            for x in d["lights"]:
                self.assertEqual(set(x), set(A.ROW_FIELDS))


class ReextractionTests(unittest.TestCase):
    """Needs the installed Arena and the accepted packages: the same input gives the same bytes, and the file on disk is what the tool writes."""

    def setUp(self):
        if not (ARENA_DATA / "globalgamemanagers.assets").is_file() or not (WORK / "extract" / A.PACKAGES["arena_equator"]).is_dir():
            self.skipTest("needs the installed Arena (ARENAMAPPORT_ARENA_DATA) and work/extract/equator-native-v5")

    def test_equator_is_rebuilt_byte_for_byte(self):
        # Equator's package is the older (0.5.4) extraction: this export also proves its owners still match Arena's 0.6.2 files within a centimetre
        one = A.render(A.export_map(ARENA_DATA, "arena_equator", WORK / "extract"))
        two = A.render(A.export_map(ARENA_DATA, "arena_equator", WORK / "extract"))
        self.assertEqual(one, two)
        d, path = exported("arena_equator")
        self.assertEqual(path.read_text(encoding="utf-8").replace("\r\n", "\n"), one)

    def test_a_drifted_census_is_refused(self):
        saved = deepcopy(A.EXPECTED_CENSUS["arena_equator"])
        try:
            A.EXPECTED_CENSUS["arena_equator"]["package_rows"] += 1
            with self.assertRaises(ValueError):
                A.export_map(ARENA_DATA, "arena_equator", WORK / "extract")
        finally:
            A.EXPECTED_CENSUS["arena_equator"] = saved


if __name__ == "__main__":
    unittest.main()
