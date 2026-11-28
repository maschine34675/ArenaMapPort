"""Gate and door sounds (docs/progress/gate-sounds.md): tools/extract/extract_gate_sounds.py, its tracked inputs
(tools/maps/<stem>.gatesounds.json, tools/extract/gate_sound_fit.json) and the package it stages.

The first classes read only tracked files and synthetic signals (no game data): the row sidecars against the doors sidecars, the
matching rule, the player decoder, the join, the pitch bake, the fitter and the manifest writer. The real-data classes need the
installed Arena (they regenerate the rows, decode the clips and search the key-source files) or the ignored package under
work/extract/gate-sounds, and skip without them.
"""
import contextlib
import copy
import hashlib
import io
import json
import math
import mmap
import os
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
import extract_gate_sounds as G  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

MAPS = ("arena_equator", "arena_bay5", "arena_airpit", "arena_bowl")
ICEBERG = "arena_iceberg"     # joined the released set on 2026-10-30 (PLAN-ICEBERG item 12): its rows, clips and fits are per map, so it has its own classes below and the four-map loops stay as they are
AUTOSERVICE = "arena_autoservice"     # joined the released set on 2026-11-11 (PLAN-AUTOSERVICE item 12): its rows, clips and fits are per map, so it has its own classes at the end of this file
STEM = {key: key.removeprefix("arena_") for key in MAPS + (ICEBERG, AUTOSERVICE)}
# ARENAMAPPORT_GATE_SOUNDS_DIR points the package tests at another work/extract/gate-sounds (a worktree has no ignored work/ folder)
PACKAGE = Path(os.environ.get("ARENAMAPPORT_GATE_SOUNDS_DIR", REPO / "work" / "extract" / "gate-sounds"))
ARENA = G.doors.DEFAULT_DATA
HAVE_ARENA = (ARENA / "level56").is_file() and (ARENA / "resources.assets").is_file()
HAVE_PACKAGE = all((PACKAGE / key / G.MANIFEST_NAME).is_file() for key in MAPS)
HAVE_ICEBERG_PACKAGE = (PACKAGE / ICEBERG / G.MANIFEST_NAME).is_file()


def sidecar(key):
    return json.loads((REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_text(encoding="utf-8"))


def doors(key):
    return json.loads((REPO / "tools" / "maps" / f"{STEM[key]}.doors.json").read_text(encoding="utf-8"))


def as_read_from(rendered, version, tracked):
    """The rendered sidecar with the installed build's arena_version replaced by the one the tracked file records. The rows are the content the
    test holds equal; the version is the provenance of the tracked file (read on 0.6.1.0.48206; Arena 0.6.2.0.48473 of 2026-11-01 gives the same
    rows, docs/progress/arena-update-20261101.md), so an Arena update that leaves the rows alone does not fail the test."""
    recorded = json.loads(tracked)["source"]["arena_version"]
    return rendered.replace(json.dumps(version), json.dumps(recorded))


def gain_db(row):
    return 20 * math.log10(row["source_volume"] * row["player_volume"] * 10 ** (row["mixer_db"] / 20))


def part_units(key):
    """The (barrier, part, at, closed local position) of every gate part the client notes for a map, from the doors sidecar: a part's
    closed position is the one of its node "" row (the part itself), None when only nodes below the part move."""
    groups = {}
    for pose in doors(key)["poses"]:
        if "switch" in pose:
            continue
        at = tuple(pose["at"]) if pose["at"] is not None else None
        group = groups.setdefault((pose["barrier"], pose["part"], at), set())
        if pose["node"] == "":
            group.add(tuple(pose["closed"]["position"]))
    return [(barrier, part, at, closed) for (barrier, part, at), closes in sorted(groups.items(), key=str) for closed in (sorted(closes) or [None])]


class RowSidecarTests(unittest.TestCase):
    """The tracked row sidecars: what they say, and that the matching rule gives every gate part of the port at most one sound."""

    COUNTS = {"arena_equator": 5, "arena_bay5": 5, "arena_airpit": 11, "arena_bowl": 4}   # incl. Equator's one borrowed row
    CLIPS = {"arena_equator": {"arena_equator_old_slide_doors"},
             "arena_bay5": {"arena_bay5_roller_door_full", "arena_bay5_big_gates"},
             "arena_airpit": {"arena_airpit_metal_gates", "arena_airpit_bus_doors"},
             "arena_bowl": {"arena_bowl_btr_gates", "arena_bowl_emergency_car_gates_full", "arena_bowl_double_metal_gates", "arena_bowl_roller_gates"}}

    def test_every_released_map_has_its_rows_and_clips(self):
        for key in MAPS:
            with self.subTest(key=key):
                doc = sidecar(key)
                self.assertEqual((doc["schema_version"], doc["key"]), (1, key))
                self.assertEqual(len(doc["rows"]), self.COUNTS[key])
                self.assertEqual({c["id"] for c in doc["clips"]}, self.CLIPS[key])
                self.assertEqual({r["clip"] for r in doc["rows"]}, self.CLIPS[key])
                self.assertEqual(doc["mixer"]["name"], "ArenaGates")
                self.assertEqual(doc["mixer"]["db"], -15.0)
        self.assertEqual(sum(self.COUNTS.values()), 25)   # 24 players of Arena + the borrowed Equator door

    def test_the_gain_of_every_row_is_the_plan_table(self):
        expected = {"arena_equator_old_slide_doors": -15.0, "arena_bay5_roller_door_full": -15.9, "arena_bay5_big_gates": -17.5,
                    "arena_airpit_bus_doors": -19.2, "arena_bowl_btr_gates": -15.0, "arena_bowl_emergency_car_gates_full": -15.0,
                    "arena_bowl_double_metal_gates": -15.0, "arena_bowl_roller_gates": -15.0}
        for key in MAPS:
            for row in sidecar(key)["rows"]:
                with self.subTest(key=key, clip=row["clip"], part=row["part"]):
                    if row["clip"] == "arena_airpit_metal_gates":      # the leaf players name no mixer: 0.2 * 0.9 = -14.9 dB
                        self.assertIsNone(row["mixer"])
                        self.assertEqual(row["mixer_db"], 0.0)
                        self.assertAlmostEqual(gain_db(row), -14.9, places=1)
                    else:
                        self.assertEqual((row["mixer"], row["mixer_db"]), ("ArenaGates", -15.0))
                        self.assertAlmostEqual(gain_db(row), expected[row["clip"]], places=1)

    def test_the_client_plays_at_pitch_one_and_airpits_authored_pitch_is_baked(self):
        authored = {"arena_airpit_metal_gates": 1.25, "arena_airpit_bus_doors": 1.2}
        for key in MAPS:
            for row in sidecar(key)["rows"]:
                with self.subTest(key=key, clip=row["clip"]):
                    self.assertEqual(row["pitch"], 1.0)
                    self.assertEqual(row["authored_pitch"], authored.get(row["clip"], 1.0))
        fit = G.load_fit()["clips"]
        self.assertEqual({name: spec["bake_pitch"] for name, spec in fit.items() if "bake_pitch" in spec}, authored)

    def test_the_rows_validate_against_the_door_rows_and_the_descriptor(self):
        with patch.object(sys, "argv", ["validate_map_descriptors.py"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(VD.main(), 0)
        for key in MAPS:
            with self.subTest(key=key):
                descriptor = json.loads((REPO / "tools" / "maps" / f"{STEM[key]}.json").read_text(encoding="utf-8"))
                self.assertEqual(VD.gate_sound_errors(descriptor, REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json",
                                                      REPO / "tools" / "maps" / f"{STEM[key]}.doors.json"), [])
                for row in sidecar(key)["rows"]:
                    self.assertTrue(G.row_resolves(row, doors(key)["poses"]), row["origin"])

    def test_no_gate_part_has_two_sounds_and_the_sounding_parts_are_the_plan_set(self):
        sounding = {}
        for key in MAPS:
            rows = sidecar(key)["rows"]
            units = part_units(key)
            hits = {u: [r for r in rows if G.row_applies(r, u[0], u[1], u[2], u[3])] for u in units}
            for unit, found in hits.items():
                self.assertLessEqual(len(found), 1, f"{key}: {unit} has {len(found)} sounds")
            for row in rows:
                self.assertTrue(any(row in found for found in hits.values()), f"{key}: {row['origin']} belongs to no gate part")
            sounding[key] = sorted(u[1] for u, found in hits.items() if found)
        self.assertEqual(len(sounding["arena_equator"]), 10)     # both leaves of the five booth doors
        self.assertEqual(sounding["arena_bay5"], sorted(["", "", "", "Gates_Depot_Door_L", "Gates_Depot_Door_R", "Gates_Depot_Door_L", "Gates_Depot_Door_R"]))
        self.assertEqual(len(sounding["arena_airpit"]), 11)      # 8 passport leaves (the row with z 5.938) + the 3 front bus assemblies
        self.assertEqual(sounding["arena_bowl"], sorted(["BTR_82_closed", "Bowl_Gates_Respawn_01", "Bowl_Respawn_Ambulance_Animated Group", "Gates_Army_01"]))

    def test_airpits_repeated_leaf_names_are_told_apart_by_the_closed_position(self):
        rows = [r for r in sidecar("arena_airpit")["rows"] if r["barrier"] == "PASSPORT_CONTROL_DOORS"]
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["closed_position"] is not None and r["closed_position"][2] == 5.938 for r in rows))
        names = sorted(r["part"] for r in rows)
        self.assertEqual(names, sorted(["Passport_control_01_Door (2)"] * 3 + ["Passport_control_01_Door (4)"] * 4 + ["Passport_control_01_Door (6)"]))
        # the leaf (4) at x -5.089 is not the leaf (4) at x 9.802, and a leaf of the silent row (z 3.099) has no sound
        first = next(r for r in rows if r["closed_position"][0] == -5.089)
        self.assertTrue(G.row_applies(first, first["barrier"], "Passport_control_01_Door (4)", None, (-5.089, -3.23, 5.938)))
        self.assertFalse(G.row_applies(first, first["barrier"], "Passport_control_01_Door (4)", None, (9.802, -3.23, 5.938)))
        self.assertFalse(G.row_applies(first, first["barrier"], "Passport_control_01_Door (4)", None, (-5.089, -3.23, 3.099)))

    def test_equators_wildcard_rows_serve_both_leaves_and_the_fifth_door_is_borrowed(self):
        rows = sidecar("arena_equator")["rows"]
        self.assertEqual([r["origin"].startswith("borrowed from") for r in rows].count(True), 1)
        borrowed = next(r for r in rows if r["origin"].startswith("borrowed from"))
        self.assertEqual(borrowed["barrier"], "SBG_Arena_Equator/SOO/Respawn_2/Door_Sliding_Respawn (3)")
        self.assertEqual(borrowed["emitter"], [-3.753, 1.027, -45.865])   # the lender's offset of 0.979 m up and 0.005 m along z
        lender = next(r for r in rows if r["barrier"] == "SPAWN_DOORS/Door_Sliding_Respawn (1)")
        for field in ("clip", "source_volume", "player_volume", "min_distance", "max_distance", "mixer", "mixer_db"):
            self.assertEqual(borrowed[field], lender[field], field)
        door = lender["barrier"], lender["at"]
        for leaf in ("Door_Sliding_Respawn_L", "Door_Sliding_Respawn_R"):
            self.assertTrue(G.row_applies(lender, door[0], leaf, tuple(door[1]), None))
        self.assertFalse(G.row_applies(lender, door[0], "Door_Sliding_Respawn_L", (4.0, 0.048, 40.0), None))   # another assembly

    def test_the_fit_file_has_an_entry_for_every_clip_and_only_for_those(self):
        fit = G.load_fit()
        used = set().union(*self.CLIPS.values())
        self.assertEqual(set(fit["clips"]), used)
        for name, spec in fit["clips"].items():
            with self.subTest(clip=name):
                self.assertIn(spec["mode"], ("body_cut", "as_is"))
                if spec["mode"] == "body_cut":
                    lo, hi = spec["body"]
                    self.assertTrue(0 < lo < hi and spec["event_s"] > lo)
                else:
                    self.assertNotIn("event_s", spec)
        self.assertEqual(fit["xfade_s"], 0.06)

    def test_no_arena_file_content_or_hash_is_in_the_tracked_files(self):
        texts = [(REPO / "tools" / "extract" / "gate_sound_fit.json").read_text(encoding="utf-8")]
        texts += [(REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_text(encoding="utf-8") for key in MAPS]
        for text in texts:
            self.assertNotRegex(text, r"[0-9a-f]{40,}")      # no digest of any file


class MatchingRuleTests(unittest.TestCase):
    ROW = {"barrier": "B/Gate", "part": None, "at": [1.0, 0.0, 2.0], "closed_position": None}

    def test_null_means_every_and_a_value_must_match_within_five_centimetres(self):
        self.assertTrue(G.row_applies(self.ROW, "B/Gate", "L", (1.0, 0.0, 2.0), None))
        self.assertTrue(G.row_applies(self.ROW, "B/Gate", "R", (1.04, 0.0, 2.0), (9.0, 9.0, 9.0)))
        self.assertFalse(G.row_applies(self.ROW, "B/Gate", "L", (1.06, 0.0, 2.0), None))
        self.assertFalse(G.row_applies(self.ROW, "B/Gate", "L", None, None))
        self.assertFalse(G.row_applies(self.ROW, "B/Other", "L", (1.0, 0.0, 2.0), None))
        named = dict(self.ROW, part="L", at=None)
        self.assertTrue(G.row_applies(named, "B/Gate", "L", None, None))
        self.assertTrue(G.row_applies(named, "B/Gate", "L", (5.0, 5.0, 5.0), None))
        self.assertFalse(G.row_applies(named, "B/Gate", "R", None, None))
        root = dict(self.ROW, part="", at=None)
        self.assertTrue(G.row_applies(root, "B/Gate", "", None, None))
        self.assertFalse(G.row_applies(root, "B/Gate", "L", None, None))
        keyed = dict(self.ROW, part="D (4)", at=None, closed_position=[1.0, 2.0, 3.0])
        self.assertTrue(G.row_applies(keyed, "B/Gate", "D (4)", None, (1.0, 2.0, 3.04)))
        self.assertFalse(G.row_applies(keyed, "B/Gate", "D (4)", None, (1.0, 2.0, 3.06)))
        self.assertFalse(G.row_applies(keyed, "B/Gate", "D (4)", None, None))

    def test_the_validator_and_the_extractor_agree_on_which_door_rows_a_sound_row_resolves_to(self):
        poses = [{"barrier": "B/Gate", "part": "L", "node": "", "at": [1.0, 0.0, 2.0], "closed": {"position": [0.5, 0.0, 0.0]}},
                 {"barrier": "B/Gate", "part": "R", "node": "n", "at": [1.0, 0.0, 2.0], "closed": {"position": [-0.5, 0.0, 0.0]}},
                 {"barrier": "B/Lamp", "part": "L", "node": "", "at": None, "closed": {"position": [0, 0, 0]}, "switch": {"closed": False, "open": True}}]
        rows = [dict(self.ROW), dict(self.ROW, part="L"), dict(self.ROW, part="R"), dict(self.ROW, part="X"), dict(self.ROW, at=[9.0, 0.0, 2.0]),
                dict(self.ROW, part="L", closed_position=[0.5, 0.0, 0.03]), dict(self.ROW, part="L", closed_position=[0.5, 0.0, 0.2]),
                dict(self.ROW, part="R", closed_position=[-0.5, 0.0, 0.0]), dict(self.ROW, barrier="B/Lamp", part="L", at=None)]
        for row in rows:
            with self.subTest(part=row["part"], at=row["at"], closed=row["closed_position"], barrier=row["barrier"]):
                self.assertEqual(G.row_resolves(row, poses), VD.gate_row_resolves(row, poses))
        self.assertEqual([G.row_resolves(r, poses) for r in rows], [True, True, True, False, False, True, False, False, False])


class PlayerDecodeTests(unittest.TestCase):
    def tail(self, **over):
        values = dict(entity=-42, source=(0, 1056), clip=(4, 19), volume=0.9, pitch=1.25, w9=0.0, w10=0.1, minimum=0.75, maximum=30.0, w13=0.24, mixer=(2, 8907))
        values.update(over)
        return (struct.pack("<i", values["entity"]) + struct.pack("<iq", *values["source"]) + struct.pack("<iq", *values["clip"])
                + struct.pack("<7f", values["volume"], values["pitch"], values["w9"], values["w10"], values["minimum"], values["maximum"], values["w13"])
                + struct.pack("<iq", *values["mixer"]))

    def test_the_seventeen_words_are_read_in_place(self):
        data = self.tail()
        self.assertEqual(len(data), 68)
        player = G.decode_player(data)
        self.assertEqual((player["entity"], player["source"], player["clip"], player["mixer"]), (-42, (0, 1056), (4, 19), (2, 8907)))
        self.assertAlmostEqual(player["volume"], 0.9, places=6)
        self.assertAlmostEqual(player["pitch"], 1.25, places=6)
        self.assertEqual((player["min"], player["max"]), (0.75, 30.0))

    def test_a_player_of_another_size_stops_the_tool(self):
        for size in (0, 64, 72):
            with self.subTest(size=size), self.assertRaises(G.GateSoundError):
                G.decode_player(b"\0" * size)


class JoinTests(unittest.TestCase):
    @staticmethod
    def candidate(name, world, root=False, part="L", at=(0.0, 0.0, 0.0)):
        return {"group": (name, at), "part": None if root else part, "closed": None, "world": world, "root": root}

    def emitter(self, x, z):
        class E:
            label = "level1 test"
            world = (x, 1.0, z)
        return E()

    def test_the_nearest_place_of_the_nearest_assembly_wins_and_the_root_wins_a_tie(self):
        near = [self.candidate("A", (0, 0, 0), root=True), self.candidate("A", (0.7, 0, 0), part="L"), self.candidate("A", (-0.7, 0, 0), part="R")]
        far = [self.candidate("B", (20, 0, 0), root=True, at=(20.0, 0.0, 0.0))]
        joined = G.join_emitter(self.emitter(0.0, 0.005), near + far)
        self.assertTrue(joined["part"] is None and joined["group"][0] == "A")
        # both leaves at the root (Bay5's depot frame): one sound for the assembly
        stacked = [self.candidate("A", (0, 0, 0), root=True), self.candidate("A", (0, 0, 0), part="L"), self.candidate("A", (0, 0, 0), part="R")]
        self.assertIsNone(G.join_emitter(self.emitter(0.0, 0.0), stacked)["part"])
        # an emitter on a part, away from the root, belongs to the part
        spread = [self.candidate("A", (10, 0, 0), root=True), self.candidate("A", (0.03, 0, 0), part="L"), self.candidate("A", (-3.5, 0, 0), part="R")]
        self.assertEqual(G.join_emitter(self.emitter(0.0, 0.0), spread)["part"], "L")

    def test_an_emitter_with_no_gate_within_two_metres_is_skipped_and_an_unclear_one_stops_the_tool(self):
        places = [self.candidate("A", (0, 0, 0), root=True)]
        self.assertIsNone(G.join_emitter(self.emitter(2.5, 0.0), places))
        self.assertIsNotNone(G.join_emitter(self.emitter(1.9, 0.0), places))
        crowded = places + [self.candidate("B", (3.0, 0, 0), root=True, at=(3.0, 0.0, 0.0))]
        with self.assertRaises(G.GateSoundError):
            G.join_emitter(self.emitter(1.0, 0.0), crowded)


class PitchBakeTests(unittest.TestCase):
    def test_a_baked_sine_is_the_faster_sine_and_nothing_aliases(self):
        t = np.arange(44100) / 44100
        for factor in (1.25, 1.2):
            tone = np.sin(2 * np.pi * 1000 * t)[:, None]
            out = G.resample_speed(tone, factor)
            self.assertEqual(len(out), int(44100 / factor))
            spectrum = np.abs(np.fft.rfft(out[:, 0] * np.hanning(len(out))))
            self.assertAlmostEqual(np.argmax(spectrum) * 44100 / len(out), 1000 * factor, delta=2.0)
            self.assertAlmostEqual(float(np.sqrt((out[2000:-2000] ** 2).mean())), math.sqrt(0.5), delta=0.01)
        high = np.sin(2 * np.pi * 19000 * t)[:, None]          # 19 kHz sped up 1.25x would fold back: the anti-alias filter removes it
        self.assertLess(float(np.sqrt((G.resample_speed(high, 1.25)[2000:-2000] ** 2).mean())), 0.05)

    def test_stereo_channels_stay_apart_and_the_bake_is_deterministic(self):
        left = np.sin(2 * np.pi * 500 * np.arange(8000) / 44100)
        stereo = np.stack([left, np.zeros_like(left)], axis=1)
        a, b = G.resample_speed(stereo, 1.2), G.resample_speed(stereo, 1.2)
        self.assertTrue(np.array_equal(a, b))
        self.assertTrue(np.allclose(a[:, 1], 0.0))

    def test_a_baked_clip_is_no_copy_of_its_source_samples(self):
        rng = np.random.default_rng(7)
        noise = (rng.uniform(-0.5, 0.5, (30000, 2)) * 32767).round() / 32767
        source = G.write_wav(noise, 44100)
        baked = G.write_wav(G.resample_speed(noise, 1.25), 44100)
        source_pcm, baked_pcm = source[44:], baked[44:]
        for start in range(0, len(baked_pcm) - 64, 4096):
            self.assertNotIn(baked_pcm[start:start + 64], source_pcm)


class FitterTests(unittest.TestCase):
    RATE = 8000

    def clip(self):
        """3 s of stationary band noise whose level drifts slowly, with a click at 2.4 s that stands for the end event."""
        rng = np.random.default_rng(11)
        n = 3 * self.RATE
        x = rng.normal(0, 1, n)
        x = np.convolve(x, np.ones(6) / 6, mode="same") * (0.2 + 0.05 * np.sin(np.arange(n) / 3000))
        x[int(2.4 * self.RATE):int(2.4 * self.RATE) + 40] += 0.8
        return np.stack([x, 0.9 * x], axis=1)

    def test_apply_cut_removes_exactly_the_frames_and_keeps_head_and_tail(self):
        x = np.arange(1000, dtype=float)[:, None] * np.ones((1, 2))
        y = G.apply_cut(x, 400, 700, 50)
        self.assertEqual(len(y), 700)
        self.assertTrue(np.array_equal(y[:350], x[:350]))
        self.assertTrue(np.array_equal(y[400:], x[700:]))
        # equal power across the crossfade: cos^2 + sin^2 = 1 for uncorrelated material
        t = np.linspace(0, np.pi / 2, 50, endpoint=False)
        self.assertTrue(np.allclose(np.cos(t) ** 2 + np.sin(t) ** 2, 1.0))
        self.assertEqual(y[350, 0], x[350, 0] * 1.0 + x[650, 0] * 0.0)      # the fade starts on the old material

    def test_the_seam_table_is_consistent_and_deterministic(self):
        x = self.clip()
        anchor = {"event_s": 2.4, "body": [0.4, 2.2]}
        table = G.seam_table(x, self.RATE, anchor, 0.06)
        again = G.seam_table(x, self.RATE, anchor, 0.06)
        self.assertEqual(table, again)
        self.assertEqual((table["mode"], table["xfade_f"], table["body_f"]), ("body_cut", 480, [3200, 17600]))
        self.assertGreater(len(table["seams"]), 5)
        previous = 0.0
        for seam in table["seams"]:
            self.assertGreater(seam["remove_s"], previous - 0.2)           # ascending removals (the +-5 ms alignment may bend one by a few ms)
            previous = seam["remove_s"]
            self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / self.RATE, seam["remove_s"], delta=0.001)
            self.assertLess(table["body_f"][0], seam["c0f"] - table["xfade_f"] + 1)
            self.assertLessEqual(seam["c1f"], table["body_f"][1] + int(0.005 * self.RATE))
            self.assertIsInstance(seam["ok"], bool)
            self.assertAlmostEqual(seam["c0"], seam["c0f"] / self.RATE, delta=0.0001)
        self.assertTrue(any(seam["ok"] for seam in table["seams"]))

    def test_the_fitter_reproduces_its_own_table_entry(self):
        x = self.clip()
        y, info = G.fit_cut(x, self.RATE, 0.8, 0.4, 2.2, 0.06)
        self.assertEqual(len(y), len(x) - (info["c1"] - info["c0"]))
        self.assertAlmostEqual(info["removed"], 0.8, delta=0.02)
        # the head before the crossfade and the tail after the seam are untouched (the ramp only scales material after the body start)
        self.assertTrue(np.array_equal(y[:info["lo"]], x[:info["lo"]]))
        self.assertTrue(np.array_equal(y[info["c0"]:], x[info["c1"]:]))
        # the click at 2.4 s moved earlier by the removed stretch
        peak = info["c0"] + int(np.argmax(np.abs(y[info["c0"]:, 0])))
        self.assertAlmostEqual(peak, 2.4 * self.RATE - (info["c1"] - info["c0"]), delta=60)


class PackageWriterTests(unittest.TestCase):
    def synthetic_rows(self):
        return {"schema_version": 1, "key": "arena_equator", "mixer": {"name": "ArenaGates", "db": -15.0, "path": "x/ArenaGates"},
                "clips": [{"id": "clip_a", "asset": "sharedassets1.assets", "path_id": 1, "format": "PCM16", "channels": 2, "sample_rate": 8000,
                           "seconds": 3.0, "resource": {"file": "sharedassets1.resource", "offset": 0, "size": 96000}},
                          {"id": "clip_b", "asset": "sharedassets2.assets", "path_id": 2, "format": "PCM16", "channels": 2, "sample_rate": 8000,
                           "seconds": 3.0, "resource": {"file": "sharedassets28.resource", "offset": 0, "size": 96000}}],
                "rows": [{"barrier": "B", "part": None, "at": None, "closed_position": None, "clip": "clip_a"}]}

    def fit(self, bake_b=1.25):
        spec_b = {"mode": "as_is"}
        if bake_b:
            spec_b["bake_pitch"] = bake_b
        return {"xfade_s": 0.06, "clips": {"clip_a": {"mode": "body_cut", "event_s": 2.4, "body": [0.4, 2.2]}, "clip_b": spec_b}}

    def decode(self, entry):
        x = FitterTests().clip()
        return G.write_wav(x, 8000), None

    def test_a_key_source_clip_without_a_bake_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(G.GateSoundError, "key-source file"):
            G.build_package("arena_equator", self.synthetic_rows(), self.decode, Path(folder), self.fit(bake_b=None), "0.6.1.0.48206")

    def test_the_package_holds_the_wavs_and_a_manifest_that_lists_them_and_is_byte_stable(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "arena_equator"
            out.mkdir()
            (out / "stale.wav").write_bytes(b"old")
            manifest = G.build_package("arena_equator", self.synthetic_rows(), self.decode, out, self.fit(), "0.6.1.0.48206")
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["clip_a.wav", "clip_b.wav", "gate-sounds.json"])
            first = {p.name: p.read_bytes() for p in out.iterdir()}
            self.assertEqual(json.loads((out / "gate-sounds.json").read_text(encoding="utf-8")), manifest)
            a, b = manifest["clips"]
            self.assertEqual((a["pitch_baked"], a["baked_pitch"], b["pitch_baked"], b["baked_pitch"]), (False, 1.0, True, 1.25))
            self.assertEqual(b["frames"], int(24000 / 1.25))
            self.assertEqual(b["fit"], {"mode": "as_is"})
            for clip in manifest["clips"]:
                blob = first[clip["file"]]
                self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                with wave.open(io.BytesIO(blob)) as w:
                    self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (clip["channels"], clip["sampleRate"], clip["frames"]))
            G.build_package("arena_equator", self.synthetic_rows(), self.decode, out, self.fit(), "0.6.1.0.48206")
            self.assertEqual({p.name: p.read_bytes() for p in out.iterdir()}, first)

    def test_a_silent_or_drifting_clip_stops_the_tool(self):
        silent = lambda entry: (G.write_wav(np.zeros((8000, 2)), 8000), None)
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(G.GateSoundError, "silent"):
            G.build_package("arena_equator", self.synthetic_rows(), silent, Path(folder), self.fit(), "v")
        drift = lambda entry: (G.write_wav(FitterTests().clip(), 8000), {"m_Channels": 2, "m_Frequency": 8000, "m_Length": 9.0})
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(G.GateSoundError, "duration drift"):
            G.build_package("arena_equator", self.synthetic_rows(), drift, Path(folder), self.fit(), "v")

    def test_the_sidecar_text_is_valid_json_and_stable(self):
        for key in MAPS:
            doc = sidecar(key)
            text = G.render_rows_sidecar(doc)
            self.assertEqual(json.loads(text), doc)
            self.assertEqual(text, (REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n"))

    def test_the_validator_refuses_a_row_that_matches_no_door_and_a_client_pitch_other_than_one(self):
        key = "arena_bowl"
        descriptor = json.loads((REPO / "tools" / "maps" / "bowl.json").read_text(encoding="utf-8"))
        doc = sidecar(key)
        doors_path = REPO / "tools" / "maps" / "bowl.doors.json"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bowl.gatesounds.json"

            def errors(mutate):
                changed = copy.deepcopy(doc)
                mutate(changed)
                path.write_text(json.dumps(changed), encoding="utf-8")
                return VD.gate_sound_errors(descriptor, path, doors_path)

            self.assertEqual(errors(lambda d: None), [])
            self.assertTrue(any("matches no transform row" in e for e in errors(lambda d: d["rows"][0].update(part="Nope"))))
            self.assertTrue(any("pitch must be 1.0" in e for e in errors(lambda d: d["rows"][0].update(pitch=1.25))))
            self.assertTrue(any("mixer" in e for e in errors(lambda d: d["rows"][0].update(mixer_db=-3.0))))
            self.assertTrue(any("not in clips" in e for e in errors(lambda d: d["rows"][0].update(clip="nope"))))
            self.assertTrue(any("duplicate row" in e for e in errors(lambda d: d["rows"].append(copy.deepcopy(d["rows"][0])))))
            self.assertTrue(any("used by no row" in e for e in errors(lambda d: d["rows"].pop())))
            self.assertTrue(any("exactly the keys" in e for e in errors(lambda d: d["rows"][0].pop("origin"))))


def contains_pcm(path, pcm, windows=8, size=512):
    """Does any of `windows` slices of `pcm` occur in the file? (mmap search; the shipped bytes must not be a copy of an Arena file.)"""
    if not path.is_file():
        return False
    offsets = [int(len(pcm) * i / (windows + 1)) // 4 * 4 for i in range(1, windows + 1)]
    with path.open("rb") as stream:
        mapped = mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            return any(mapped.find(pcm[o:o + size]) >= 0 for o in offsets)
        finally:
            mapped.close()


def wav_pcm(path):
    with wave.open(str(path)) as w:
        return w.readframes(w.getnframes())


@unittest.skipUnless(HAVE_PACKAGE, "work/extract/gate-sounds is not extracted (tools/extract/extract_gate_sounds.py clips)")
class StagedPackageTests(unittest.TestCase):
    """The ignored package as the extractor left it: manifests, WAVs, seam tables and the key-source rule."""

    FRAMES = {"arena_equator_old_slide_doors": 157396, "arena_bay5_roller_door_full": 228445, "arena_bay5_big_gates": 269206,
              "arena_airpit_metal_gates": 141120, "arena_airpit_bus_doors": 93635, "arena_bowl_btr_gates": 529200,
              "arena_bowl_emergency_car_gates_full": 319094, "arena_bowl_double_metal_gates": 336262, "arena_bowl_roller_gates": 270689}
    # the seam the runtime picks at SpawnGateDriveScale 0.5: the largest ok removal not above (1 - 0.5) * event_s, and where the end event lands
    PICKS_AT_HALF = {"arena_equator_old_slide_doors": (1.303, 1.697), "arena_bay5_roller_door_full": (1.999, 2.021),
                     "arena_bay5_big_gates": (1.205, 1.345), "arena_bowl_btr_gates": (2.9, 3.05),
                     "arena_bowl_emergency_car_gates_full": (3.001, 3.159), "arena_bowl_double_metal_gates": (2.403, 2.477),
                     "arena_bowl_roller_gates": (2.301, 2.449)}

    def manifest(self, key):
        return json.loads((PACKAGE / key / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def clips(self):
        return {c["id"]: (key, c) for key in MAPS for c in self.manifest(key)["clips"]}

    def test_manifest_rows_are_the_tracked_sidecar_rows_and_every_wav_is_intact(self):
        for key in MAPS:
            with self.subTest(key=key):
                manifest = self.manifest(key)
                self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, key))
                self.assertEqual(manifest["rows"], sidecar(key)["rows"])
                self.assertEqual(manifest["mixer"], sidecar(key)["mixer"])
                self.assertEqual(sorted(p.name for p in (PACKAGE / key).iterdir()),
                                 sorted([G.MANIFEST_NAME] + [c["file"] for c in manifest["clips"]]))
                for clip in manifest["clips"]:
                    blob = (PACKAGE / key / clip["file"]).read_bytes()
                    self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                    self.assertEqual((clip["channels"], clip["sampleRate"]), (2, 44100))
                    self.assertEqual(clip["frames"], self.FRAMES[clip["id"]])
                    self.assertEqual(len(blob), 44 + 4 * clip["frames"])

    def test_only_airpits_two_clips_are_pitch_baked_and_their_source_is_named_without_a_hash(self):
        clips = self.clips()
        baked = {name: c["baked_pitch"] for name, (key, c) in clips.items() if c["pitch_baked"]}
        self.assertEqual(baked, {"arena_airpit_metal_gates": 1.25, "arena_airpit_bus_doors": 1.2})
        self.assertEqual(clips["arena_airpit_metal_gates"][1]["source"]["resource"]["file"], "sharedassets28.resource")
        for name, (key, c) in clips.items():
            self.assertEqual(set(c["source"]), {"asset", "path_id", "format", "resource"})
            self.assertEqual(set(c["source"]["resource"]), {"file", "offset", "size"})

    def test_seam_tables_are_consistent_and_the_runtime_picks_are_the_reviewed_ones(self):
        for name, (key, clip) in self.clips().items():
            fit = clip["fit"]
            with self.subTest(clip=name):
                self.assertEqual(fit["mode"], "as_is" if name in ("arena_airpit_metal_gates", "arena_airpit_bus_doors") else "body_cut")
                if fit["mode"] != "body_cut":
                    continue
                self.assertEqual((fit["xfade_s"], fit["xfade_f"]), (0.06, 2646))
                lo, hi = fit["body_f"]
                for seam in fit["seams"]:
                    self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)   # not a clean 0.1 s grid: 1 ms
                    self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
                    self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
                    self.assertAlmostEqual(seam["c0"], seam["c0f"] / 44100, delta=0.0001)
                half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
                pick = max(half, key=lambda s: s["remove_s"])
                removal, lands = self.PICKS_AT_HALF[name]
                self.assertEqual(pick["remove_s"], removal)
                self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], lands, places=3)
        # not within 0.01 s of the ideal for every clip: only the Bay5 roller is (the review of 2026-10-25)
        late = {name: round(self.PICKS_AT_HALF[name][1] - 0.5 * self.clips()[name][1]["fit"]["event_s"], 3) for name in self.PICKS_AT_HALF}
        self.assertEqual([n for n, v in late.items() if v <= 0.011], ["arena_bay5_roller_door_full"])
        self.assertEqual(late["arena_equator_old_slide_doors"], 0.197)

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_its_map(self):
        if not (ARENA / "level56").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"]
        for key in MAPS:
            files = sorted({ARENA / Path(f).name for entry in table[key] for f in entry["files"]})
            for clip in self.manifest(key)["clips"]:
                with self.subTest(map=key, clip=clip["id"]):
                    pcm = wav_pcm(PACKAGE / key / clip["file"])
                    for path in files:
                        self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    def test_the_overlap_detector_finds_the_copy_the_bake_prevents(self):
        resource = ARENA / "sharedassets28.resource"
        if not resource.is_file():
            self.skipTest("Arena is not installed")
        original = resource.read_bytes()[96:96 + 705600]            # the unbaked PCM payload of the passport clip, as the review found it
        self.assertTrue(contains_pcm(resource, original))
        baked = wav_pcm(PACKAGE / "arena_airpit" / "arena_airpit_metal_gates.wav")
        self.assertFalse(contains_pcm(resource, baked))


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealDataRowTests(unittest.TestCase):
    def test_the_tracked_sidecars_are_what_the_installed_arena_gives(self):
        version = G.doors.arena_version(ARENA)
        mixers = G.MixerBook(ARENA)
        for key in MAPS:
            with self.subTest(key=key):
                doc = G.extract_rows(key, ARENA, version, mixers)
                tracked = (REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
                self.assertEqual(as_read_from(G.render_rows_sidecar(doc), version, tracked), tracked)
                self.assertEqual(len(doc["rows"]), RowSidecarTests.COUNTS[key])

    @unittest.skipUnless(HAVE_PACKAGE, "work/extract/gate-sounds is not extracted (tools/extract/extract_gate_sounds.py clips)")
    def test_every_shipped_clip_is_the_decode_of_arenas_clip_or_its_pitch_bake(self):
        decode = G.arena_decoder(ARENA)
        fit = G.load_fit()["clips"]
        seen = 0
        for key in MAPS:
            for entry in sidecar(key)["clips"]:
                with self.subTest(clip=entry["id"]):
                    wav, metadata = decode(entry)
                    shipped = (PACKAGE / key / (entry["id"] + ".wav")).read_bytes()
                    self.assertEqual(metadata["m_Name"], entry["id"])
                    self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
                    bake = fit[entry["id"]].get("bake_pitch")
                    if bake is None:
                        self.assertEqual(wav, shipped)                       # an unbaked clip ships as the decoder wrote it
                    else:
                        samples, rate = G.read_wav(wav)
                        self.assertNotEqual(wav, shipped)
                        self.assertEqual(shipped, G.write_wav(G.resample_speed(samples, bake), rate))    # and the bake is reproducible
                        self.assertEqual(len(shipped), 44 + 4 * int(len(samples) / bake))
                    seen += 1
        self.assertEqual(seen, 9)

    def test_the_players_are_one_hundred_bytes_and_the_mixer_is_minus_fifteen_decibels(self):
        scene = G.doors.ArenaScene(ARENA, 56)
        emitters = G.read_emitters(scene, 56)
        self.assertEqual(len(emitters), 4)
        mixers = G.MixerBook(ARENA)
        group = mixers.group(emitters[0].player["mixer"][1])
        self.assertEqual((group["name"], group["db"]), ("ArenaGates", -15.0))
        self.assertEqual(group["path"], "Master/InGame/World/Main/Ambient/ArenaCommonAmb/ArenaGates")

# ---------------------------------------------------------------------------------------------------------------------------------
# Iceberg (2026-10-30, PLAN-ICEBERG item 8): six players, one per gate assembly, all at authored pitch 1.15, no mixer group
# ---------------------------------------------------------------------------------------------------------------------------------

ICEBERG_CLIPS = {"arena_san_gates_blue", "arena_san_gates_red", "arena_equator_old_slide_doors"}
ICEBERG_GATE_A = "DOORS/GATES_A/sanatorium_resp_gate"
ICEBERG_GATE_B = "DOORS/GATES_B/sanatorium_resp_gate"
ICEBERG_MOTOR = "DOORS/GATES_B/Sanatorium_CheckPoint_Gate"


class IcebergRowSidecarTests(unittest.TestCase):
    """tools/maps/iceberg.gatesounds.json (tracked): what it says, and that every gate part of the port has at most one sound."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar(ICEBERG)
        cls.rows = cls.doc["rows"]

    def test_six_rows_three_clips_and_the_mixer_block_of_the_other_maps(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (1, ICEBERG))
        self.assertEqual(len(self.rows), 6)
        self.assertEqual({c["id"] for c in self.doc["clips"]}, ICEBERG_CLIPS)
        self.assertEqual({r["clip"] for r in self.rows}, ICEBERG_CLIPS)
        self.assertEqual(self.doc["skipped"], [])                                      # every player of level259 is for a gate of the port
        self.assertEqual(self.doc["source"], {"arena_version": "0.6.1.0.48206", "gate_scene": {"scene": "Arena_Sanatorium_CheckPoint_DesignStuff", "level": 376},
                                              "sound_scene": {"level": 259}})
        for key in MAPS:                                                               # the block is read off the mixer, not off the rows
            self.assertEqual(self.doc["mixer"], sidecar(key)["mixer"], key)

    def test_one_row_per_gate_assembly_the_motor_gate_on_its_root(self):
        by_barrier = {}
        for row in self.rows:
            by_barrier.setdefault(row["barrier"], []).append(row)
        self.assertEqual({b: len(r) for b, r in by_barrier.items()}, {ICEBERG_GATE_A: 2, ICEBERG_GATE_B: 3, ICEBERG_MOTOR: 1})
        self.assertTrue(all(r["part"] is None and r["closed_position"] is None for b in (ICEBERG_GATE_A, ICEBERG_GATE_B) for r in by_barrier[b]))
        motor = by_barrier[ICEBERG_MOTOR][0]
        self.assertEqual((motor["part"], motor["clip"], motor["at"]), ("", "arena_equator_old_slide_doors", [-38.908, 6.439, -75.664]))
        self.assertEqual({r["clip"] for r in by_barrier[ICEBERG_GATE_A]}, {"arena_san_gates_red"})
        self.assertEqual({r["clip"] for r in by_barrier[ICEBERG_GATE_B]}, {"arena_san_gates_blue"})
        # each gate instance once, told apart by `at` (the same positions as the door rows)
        door_ats = {(p["barrier"], tuple(p["at"])) for p in doors(ICEBERG)["poses"]}
        self.assertEqual({(r["barrier"], tuple(r["at"])) for r in self.rows}, door_ats)
        self.assertEqual(len(door_ats), 6)

    def test_the_rows_name_no_mixer_so_the_baked_level_is_the_players_alone(self):
        for row in self.rows:
            with self.subTest(origin=row["origin"]):
                self.assertEqual((row["mixer"], row["mixer_db"], row["source_mixer"]), (None, 0.0, None))
                self.assertEqual((row["source_volume"], row["player_volume"]), (1.0, 0.9))
                self.assertAlmostEqual(gain_db(row), -0.9, places=1)                    # against -15 dB on the other maps: a listening question
                self.assertEqual((row["min_distance"], row["max_distance"]), (1.0, 30.0))
                self.assertEqual((row["authored_pitch"], row["pitch"]), (1.15, 1.0))

    def test_every_row_resolves_and_no_gate_part_has_two_sounds_and_every_moving_part_has_one(self):
        poses = doors(ICEBERG)["poses"]
        units = part_units(ICEBERG)
        self.assertEqual(len(units), 11)
        for row in self.rows:
            self.assertTrue(G.row_resolves(row, poses), row["origin"])
        for unit in units:
            found = [r for r in self.rows if G.row_applies(r, unit[0], unit[1], unit[2], unit[3])]
            self.assertEqual(len(found), 1, f"{unit} has {len(found)} sounds")

    def test_the_validator_accepts_the_sidecar_against_the_descriptor_and_the_door_rows(self):
        descriptor = json.loads((REPO / "tools" / "maps" / "iceberg.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.gate_sound_errors(descriptor, REPO / "tools" / "maps" / "iceberg.gatesounds.json",
                                              REPO / "tools" / "maps" / "iceberg.doors.json"), [])

    def test_the_text_is_what_the_cli_writes_and_holds_no_hash(self):
        text = (REPO / "tools" / "maps" / "iceberg.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(G.render_rows_sidecar(self.doc), text)
        self.assertNotRegex(text, r"[0-9a-f]{40,}")


class IcebergFitTests(unittest.TestCase):
    """gate_sound_fit.json: Iceberg's clips are fitted per map, the entries of the other four maps are untouched."""

    def test_all_three_clips_are_baked_at_the_authored_pitch_and_cut_in_one_stationary_body(self):
        fit = G.load_fit()
        entries = {name: G.clip_fit(fit, ICEBERG, name) for name in ICEBERG_CLIPS}
        for name, spec in entries.items():
            with self.subTest(clip=name):
                self.assertEqual((spec["mode"], spec["bake_pitch"]), ("body_cut", 1.15))
                lo, hi = spec["body"]
                self.assertTrue(0 < lo < hi < spec["event_s"])
        self.assertEqual({n: (s["event_s"], s["body"]) for n, s in entries.items()},
                         {"arena_san_gates_blue": (2.55, [1.0, 2.4]), "arena_san_gates_red": (5.15, [0.8, 5.0]),
                          "arena_equator_old_slide_doors": (2.61, [0.4, 2.45])})
        self.assertEqual(sorted(fit["map_clips"]), sorted([ICEBERG, AUTOSERVICE, "arena_yard", "arena_railwaystation", "arena_prison"]))   # Yard joined the table on 2026-11-20 (its own tests at the end of this file)    # Autoservice's four clips are its own (2026-11-11)

    def test_the_shared_clip_keeps_equators_entry_for_equator(self):
        fit = G.load_fit()
        name = "arena_equator_old_slide_doors"
        self.assertEqual(G.clip_fit(fit, "arena_equator", name), fit["clips"][name])
        self.assertNotIn("bake_pitch", G.clip_fit(fit, "arena_equator", name))
        self.assertEqual(fit["clips"][name], {"mode": "body_cut", "event_s": 3.0, "body": [0.45, 2.85]})
        self.assertNotEqual(G.clip_fit(fit, ICEBERG, name), fit["clips"][name])
        for clip in ("arena_san_gates_blue", "arena_san_gates_red"):
            self.assertNotIn(clip, fit["clips"])                                          # the other maps know nothing of them
            self.assertIsNone(G.clip_fit(fit, "arena_bowl", clip))
        self.assertEqual(G.clip_fit(fit, ICEBERG, "arena_bowl_btr_gates"), fit["clips"]["arena_bowl_btr_gates"])   # the shared table is the fallback

    def test_the_baked_event_is_the_authored_event_over_the_pitch_for_the_shared_clip(self):
        fit = G.load_fit()
        shared, own = fit["clips"]["arena_equator_old_slide_doors"], G.clip_fit(fit, ICEBERG, "arena_equator_old_slide_doors")
        self.assertAlmostEqual(own["event_s"], shared["event_s"] / 1.15, delta=0.005)     # 2.609 s: measured on the baked clip, 2.61
        self.assertAlmostEqual(own["body"][1], shared["body"][1] / 1.15, delta=0.04)      # the bang starts at 2.48 s baked, the body ends before it


class IcebergJoinTests(unittest.TestCase):
    """The per-map join margin and the root-only join (MAPS rows): they change Iceberg only."""

    @staticmethod
    def candidate(name, world, root=False, part="L", at=(0.0, 0.0, 0.0)):
        return JoinTests.candidate(name, world, root=root, part=part, at=at)

    def emitter(self, x, z):
        return JoinTests().emitter(x, z)

    def test_the_maps_table_gives_iceberg_its_two_options_and_no_other_map_any(self):
        self.assertEqual(G.MAPS[ICEBERG], {"stem": "iceberg", "scenes": ("sound",), "join_margin_m": 2.5, "join_root": True})
        for key in MAPS:
            self.assertFalse({"join_margin_m", "join_root"} & set(G.MAPS[key]), key)
        self.assertEqual(G.JOIN_MARGIN_M, 4.0)

    def test_a_neighbour_between_the_global_and_the_map_margin_is_refused_by_default_and_accepted_with_the_override(self):
        # Sliding_door_2: 0.33 m from its gate, 3.83 m from the next one (gates 4.16 m apart)
        places = [self.candidate("A", (0.0, 0, 0), root=True), self.candidate("B", (4.16, 0, 0), root=True, at=(4.16, 0.0, 0.0))]
        emitter = self.emitter(0.33, 0.0)
        with self.assertRaisesRegex(G.GateSoundError, "the join is not clear"):
            G.join_emitter(emitter, places)
        self.assertEqual(G.join_emitter(emitter, places, 3.0)["group"][0], "A")
        self.assertEqual(G.join_emitter(emitter, places, 2.5)["group"][0], "A")

    def test_the_override_still_refuses_a_competitor_inside_the_map_margin(self):
        places = [self.candidate("A", (0.0, 0, 0), root=True), self.candidate("B", (2.4, 0, 0), root=True, at=(2.4, 0.0, 0.0))]
        with self.assertRaisesRegex(G.GateSoundError, "the join is not clear"):
            G.join_emitter(self.emitter(0.0, 0.0), places, 2.5)
        # Motor_door: 0.57 m from its gate, 2.91 m from the third sliding gate: clear at 2.5 m, not at the global 4.0 m or at 3.0 m
        places = [self.candidate("M", (0.0, 0, 0), root=True), self.candidate("S", (2.91 + 0.57, 0, 0), root=True, at=(1.0, 0.0, 0.0))]
        for margin, clear in ((4.0, False), (3.0, False), (2.5, True)):
            with self.subTest(margin=margin):
                if clear:
                    self.assertEqual(G.join_emitter(self.emitter(0.57, 0.0), places, margin)["group"][0], "M")
                else:
                    with self.assertRaises(G.GateSoundError):
                        G.join_emitter(self.emitter(0.57, 0.0), places, margin)

    def test_root_only_gives_the_assembly_not_the_nearest_leaf(self):
        group = ("G", (0.0, 0.0, 0.0))
        places = [self.candidate("G", (0.0, 0, 0), root=True), self.candidate("G", (0.058, 0, 0), part="gate_A"),
                  self.candidate("G", (0.0, 0, 0.0), part="gate_B")]
        emitter = self.emitter(0.06, 0.0)                              # 0.002 m from leaf A, 0.06 m from the root: the leaf wins the plain rule
        self.assertEqual(G.join_emitter(emitter, places)["part"], "gate_A")
        joined = G.join_emitter(emitter, places, root_only=True)
        self.assertIsNone(joined["part"])                              # a gate assembly: every part of the instance
        self.assertEqual(joined["group"], group)
        self.assertAlmostEqual(joined["distance"], 0.06, places=6)     # the distance to the root it was joined to
        # the motor gate: the root candidate carries part "" (the barrier root itself moves) and stays so
        motor = [dict(self.candidate("M", (0.0, 0, 0), root=True), part="")]
        self.assertEqual(G.join_emitter(self.emitter(0.5, 0.0), motor, root_only=True)["part"], "")

    def test_root_only_does_not_move_the_max_distance_or_the_other_assembly_rule(self):
        places = [self.candidate("A", (0.0, 0, 0), root=True), self.candidate("A", (1.0, 0, 0), part="L")]
        self.assertIsNone(G.join_emitter(self.emitter(3.1, 0.0), places, root_only=True))     # 2.1 m from the nearest place: not a gate's emitter
        self.assertIsNotNone(G.join_emitter(self.emitter(2.9, 0.0), places, root_only=True))
        other = places + [self.candidate("B", (3.0, 0, 0), root=True, at=(3.0, 0.0, 0.0))]
        with self.assertRaises(G.GateSoundError):
            G.join_emitter(self.emitter(1.0, 0.0), other, 4.0, True)

    def test_the_mixer_block_is_read_by_name_and_a_missing_group_stops_the_tool(self):
        class Obj:
            def __init__(self, kind, name):
                self.type, self.name_ = type("T", (), {"name": kind}), name

            def read_typetree(self):
                return {"m_Name": self.name_}

        book = G.MixerBook.__new__(G.MixerBook)
        book.cache = {}
        book.by_id = {1: Obj("AudioMixerGroupController", "Other"), 2: Obj("GameObject", "ArenaGates")}
        with self.assertRaisesRegex(G.GateSoundError, "0 AudioMixerGroupControllers are called ArenaGates"):
            book.named_group("ArenaGates")
        book.by_id[3] = Obj("AudioMixerGroupController", "ArenaGates")
        book.by_id[4] = Obj("AudioMixerGroupController", "ArenaGates")
        with self.assertRaisesRegex(G.GateSoundError, "2 AudioMixerGroupControllers are called ArenaGates"):
            book.named_group("ArenaGates")


class IcebergBuildRowTests(unittest.TestCase):
    """build_row bakes the pitch the MAP's fit entry names: the shared Equator clip is 1.0 on Equator and 1.15 on Iceberg."""

    class Em:
        label = "level259 ARENA_SANATORIUM_GATES/Motor_door"
        world = (-38.36, 6.374, -75.818)
        obj = None

        def __init__(self, pitch):
            self.player = {"pitch": pitch, "volume": 0.9, "min": 1.0, "max": 30.0, "mixer": (0, 0)}

    CLIP = {"id": "arena_equator_old_slide_doors"}
    SOURCE = {"volume": 1.0, "mixer": None}
    CANDIDATE = {"group": ("DOORS/GATES_B/Sanatorium_CheckPoint_Gate", (-38.908, 6.439, -75.664)), "part": "", "closed": None, "distance": 0.569}

    def test_iceberg_plays_the_shared_clip_at_1_15_and_equator_at_1(self):
        fit = G.load_fit()
        row = G.build_row(self.Em(1.15), self.CANDIDATE, self.CLIP, self.SOURCE, fit, None, ICEBERG)
        self.assertEqual((row["authored_pitch"], row["pitch"], row["mixer"], row["mixer_db"]), (1.15, 1.0, None, 0.0))
        row = G.build_row(self.Em(1.0), self.CANDIDATE, self.CLIP, self.SOURCE, fit, None, "arena_equator")
        self.assertEqual((row["authored_pitch"], row["pitch"]), (1.0, 1.0))

    def test_an_authored_pitch_without_a_bake_in_the_maps_entry_stops_the_tool(self):
        fit = G.load_fit()
        with self.assertRaisesRegex(G.GateSoundError, "plays at pitch 1.15 and bake_pitch is 1.0"):
            G.build_row(self.Em(1.15), self.CANDIDATE, self.CLIP, self.SOURCE, fit, None, "arena_equator")
        with self.assertRaisesRegex(G.GateSoundError, "plays at pitch 1.0 and bake_pitch is 1.15"):
            G.build_row(self.Em(1.0), self.CANDIDATE, self.CLIP, self.SOURCE, fit, None, ICEBERG)

    def test_build_package_fits_a_clip_by_the_maps_entry(self):
        rows = {"schema_version": 1, "key": ICEBERG, "mixer": {"name": "ArenaGates", "db": -15.0, "path": "x"},
                "clips": [{"id": "clip_a", "asset": "sharedassets1.assets", "path_id": 1, "format": "PCM16", "channels": 2, "sample_rate": 8000,
                           "seconds": 3.0, "resource": {"file": "sharedassets1.resource", "offset": 0, "size": 96000}}],
                "rows": [{"barrier": "B", "part": None, "at": None, "closed_position": None, "clip": "clip_a"}]}
        fit = {"xfade_s": 0.06, "clips": {"clip_a": {"mode": "as_is"}},
               "map_clips": {ICEBERG: {"clip_a": {"mode": "as_is", "bake_pitch": 1.25}}}}
        decode = lambda entry: (G.write_wav(FitterTests().clip(), 8000), None)
        with tempfile.TemporaryDirectory() as folder:
            own = G.build_package(ICEBERG, rows, decode, Path(folder) / "i", fit, "v")["clips"][0]
            other = G.build_package("arena_bowl", dict(rows, key="arena_bowl"), decode, Path(folder) / "b", fit, "v")["clips"][0]
        self.assertEqual((own["pitch_baked"], own["baked_pitch"], own["frames"]), (True, 1.25, int(24000 / 1.25)))
        self.assertEqual((other["pitch_baked"], other["baked_pitch"], other["frames"]), (False, 1.0, 24000))


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealIcebergRowTests(unittest.TestCase):
    """The tracked rows against the installed Arena (skipped without it)."""

    @classmethod
    def setUpClass(cls):
        if not (ARENA / "level259").is_file() or not (ARENA / "level376").is_file():
            raise unittest.SkipTest("Arena has no Sanatorium levels")
        cls.version = G.doors.arena_version(ARENA)
        cls.mixers = G.MixerBook(ARENA)

    def test_the_tracked_sidecar_is_what_the_installed_arena_gives(self):
        doc = G.extract_rows(ICEBERG, ARENA, self.version, self.mixers)
        tracked = (REPO / "tools" / "maps" / "iceberg.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(as_read_from(G.render_rows_sidecar(doc), self.version, tracked), tracked)
        self.assertEqual((len(doc["rows"]), len(doc["clips"]), len(doc["skipped"])), (6, 3, 0))

    def test_the_six_players_all_play_at_pitch_1_15_with_no_group(self):
        scene = G.doors.ArenaScene(ARENA, 259)
        emitters = G.read_emitters(scene, 259)
        self.assertEqual(sorted(e.path.rsplit("/", 1)[1] for e in emitters),
                         ["Motor_door", "Sliding_door_1", "Sliding_door_2", "Sliding_door_3", "Sliding_door_4", "Sliding_door_5"])
        for e in emitters:
            self.assertAlmostEqual(e.player["pitch"], 1.15, places=5)
            self.assertEqual(e.player["mixer"], (0, 0))
            self.assertEqual((e.player["min"], e.player["max"]), (1.0, 30.0))

    def test_without_the_map_margin_the_extraction_stops_on_the_join(self):
        # the regression guard of the per-map override: the global 4.0 m refuses Sliding_door_2 (3.83 m to the next gate)
        row = {k: v for k, v in G.MAPS[ICEBERG].items() if k != "join_margin_m"}
        with patch.dict(G.MAPS, {ICEBERG: row}), self.assertRaisesRegex(G.GateSoundError, "the join is not clear"):
            G.extract_rows(ICEBERG, ARENA, self.version, self.mixers)

    def test_without_root_only_a_sliding_gate_would_get_one_leaf(self):
        row = {k: v for k, v in G.MAPS[ICEBERG].items() if k != "join_root"}
        with patch.dict(G.MAPS, {ICEBERG: row}):
            doc = G.extract_rows(ICEBERG, ARENA, self.version, self.mixers)
        leaf_rows = [r for r in doc["rows"] if r["barrier"] == ICEBERG_GATE_A and r["part"] is not None]
        self.assertTrue(leaf_rows, "Sliding_door_4 stands 0.007 m from a leaf: the nearest-place rule alone gives that leaf")


@unittest.skipUnless(HAVE_ICEBERG_PACKAGE, "work/extract/gate-sounds/arena_iceberg is not extracted (tools/extract/extract_gate_sounds.py clips --map arena_iceberg)")
class IcebergPackageTests(unittest.TestCase):
    """Iceberg's ignored package as the extractor left it: manifest, WAVs, seam tables, the key-source rule (skips without it)."""

    FRAMES = {"arena_san_gates_blue": 178504, "arena_san_gates_red": 282800, "arena_equator_old_slide_doors": 136866}
    # the seam the runtime picks at SpawnGateDriveScale 0.5: the largest ok removal not above (1 - 0.5) * event_s, and where the end event lands
    PICKS_AT_HALF = {"arena_san_gates_blue": (1.198, 1.352), "arena_san_gates_red": (2.499, 2.651), "arena_equator_old_slide_doors": (1.297, 1.313)}

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE / ICEBERG / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def test_manifest_rows_are_the_tracked_rows_and_every_wav_is_intact(self):
        manifest = self.manifest
        self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, ICEBERG))
        self.assertEqual(manifest["rows"], sidecar(ICEBERG)["rows"])
        self.assertEqual(manifest["mixer"], sidecar(ICEBERG)["mixer"])
        self.assertEqual(sorted(p.name for p in (PACKAGE / ICEBERG).iterdir()), sorted([G.MANIFEST_NAME] + [c["file"] for c in manifest["clips"]]))
        self.assertEqual({c["id"] for c in manifest["clips"]}, ICEBERG_CLIPS)
        for clip in manifest["clips"]:
            with self.subTest(clip=clip["id"]):
                blob = (PACKAGE / ICEBERG / clip["file"]).read_bytes()
                self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                self.assertEqual((clip["channels"], clip["sampleRate"], clip["frames"]), (2, 44100, self.FRAMES[clip["id"]]))
                self.assertEqual(len(blob), 44 + 4 * clip["frames"])
                self.assertEqual((clip["pitch_baked"], clip["baked_pitch"]), (True, 1.15))
                self.assertEqual(set(clip["source"]), {"asset", "path_id", "format", "resource"})

    def test_seam_tables_are_consistent_and_the_runtime_picks_are_the_reviewed_ones(self):
        for clip in self.manifest["clips"]:
            fit = clip["fit"]
            with self.subTest(clip=clip["id"]):
                self.assertEqual(fit["mode"], "body_cut")
                self.assertEqual((fit["xfade_s"], fit["xfade_f"]), (0.06, 2646))
                lo, hi = fit["body_f"]
                for seam in fit["seams"]:
                    self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)
                    self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
                    self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
                half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
                pick = max(half, key=lambda s: s["remove_s"])
                removal, lands = self.PICKS_AT_HALF[clip["id"]]
                self.assertEqual(pick["remove_s"], removal)
                self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], lands, places=3)
        late = {c["id"]: round(self.PICKS_AT_HALF[c["id"]][1] - 0.5 * c["fit"]["event_s"], 3) for c in self.manifest["clips"]}
        self.assertEqual(late, {"arena_san_gates_blue": 0.077, "arena_san_gates_red": 0.076, "arena_equator_old_slide_doors": 0.008})

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_iceberg(self):
        if not (ARENA / "level256").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][ICEBERG]
        files = sorted({ARENA / Path(f).name for entry in table for f in entry["files"]})
        self.assertEqual([f.name for f in files], ["sharedassets256.assets.resS", "sharedassets258.assets.resS", "sharedassets375.assets.resS",
                                                   "sharedassets376.assets.resS"])
        for clip in self.manifest["clips"]:
            self.assertNotIn(Path(clip["source"]["resource"]["file"]).name, {f.name for f in files})   # the clips live in 56 and 259: no key source
            pcm = wav_pcm(PACKAGE / ICEBERG / clip["file"])
            for path in files:
                with self.subTest(clip=clip["id"], file=path.name):
                    self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    @unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
    def test_every_shipped_clip_is_the_decode_of_arenas_clip_baked_at_1_15(self):
        decode = G.arena_decoder(ARENA)
        fit = G.load_fit()
        for entry in sidecar(ICEBERG)["clips"]:
            with self.subTest(clip=entry["id"]):
                wav, metadata = decode(entry)
                shipped = (PACKAGE / ICEBERG / (entry["id"] + ".wav")).read_bytes()
                self.assertEqual(metadata["m_Name"], entry["id"])
                self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
                samples, rate = G.read_wav(wav)
                self.assertNotEqual(wav, shipped)
                self.assertEqual(shipped, G.write_wav(G.resample_speed(samples, G.clip_fit(fit, ICEBERG, entry["id"])["bake_pitch"]), rate))
                self.assertEqual(len(shipped), 44 + 4 * int(len(samples) / 1.15))


# ---------------------------------------------------------------------------------------------------------------------------------
# Autoservice (2026-11-11, PLAN-AUTOSERVICE item 7): four players under ARENA_GATES_SOUND (level 112), one per gate root, authored pitch 1.0,
# mixer ArenaGates. Catalog-only until item 12, so the four-map and Iceberg loops above stay as they are.
# ---------------------------------------------------------------------------------------------------------------------------------

AUTOSERVICE_BIG = "DOORS/big_gate_metal"
AUTOSERVICE_SHUTTER = "DOORS/equator_roller_shutters_01"
AUTOSERVICE_TECH = "DOORS/roller_shutters_techlight_01"
AUTOSERVICE_TECH1 = "DOORS/roller_shutters_techlight_01 (1)"
AUTOSERVICE_CLIPS = {AUTOSERVICE_BIG: "Arena_autoservice_gates_outdoor_left", AUTOSERVICE_SHUTTER: "Arena_autoservice_gates_outdoor_right",
                     AUTOSERVICE_TECH: "Arena_autoservice_gates_indoor_left", AUTOSERVICE_TECH1: "Arena_autoservice_gates_indoor_right"}
AUTOSERVICE_EMITTERS = {AUTOSERVICE_BIG: [-344.09, -3.74, 479.86], AUTOSERVICE_SHUTTER: [-344.604, -4.34, 506.833],
                        AUTOSERVICE_TECH: [-402.26, -3.78, 501.22], AUTOSERVICE_TECH1: [-402.26, -3.78, 477.51]}
AUTOSERVICE_SECONDS = {"Arena_autoservice_gates_outdoor_left": 10.4254, "Arena_autoservice_gates_outdoor_right": 4.6785,
                       "Arena_autoservice_gates_indoor_left": 8.0096, "Arena_autoservice_gates_indoor_right": 7.897}
HAVE_AUTOSERVICE_PACKAGE = (PACKAGE / AUTOSERVICE / G.MANIFEST_NAME).is_file()


class AutoserviceRowSidecarTests(unittest.TestCase):
    """tools/maps/autoservice.gatesounds.json (tracked): what it says, and that every gate part of the port has exactly one sound."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar(AUTOSERVICE)
        cls.rows = cls.doc["rows"]

    def test_four_rows_four_clips_and_the_mixer_block_of_the_other_maps(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (1, AUTOSERVICE))
        self.assertEqual(len(self.rows), 4)
        self.assertEqual({c["id"] for c in self.doc["clips"]}, set(AUTOSERVICE_CLIPS.values()))
        self.assertEqual({r["barrier"]: r["clip"] for r in self.rows}, AUTOSERVICE_CLIPS)
        self.assertEqual(self.doc["mixer"], sidecar("arena_equator")["mixer"])                      # one mixer block on every map
        self.assertEqual(self.doc["skipped"], [])
        self.assertEqual(self.doc["source"]["gate_scene"], {"scene": "Arena_AutoService_TeamFight_DesignStuff", "level": 136})
        self.assertEqual(self.doc["source"]["sound_scene"], {"level": 112})
        for clip in self.doc["clips"]:
            self.assertEqual((clip["asset"], clip["resource"]["file"], clip["format"], clip["channels"], clip["sample_rate"]),
                             ("sharedassets112.assets", "sharedassets112.resource", "Vorbis", 2, 44100), clip["id"])
            self.assertEqual(clip["seconds"], AUTOSERVICE_SECONDS[clip["id"]])

    def test_every_player_sits_on_its_gate_root_and_belongs_to_the_whole_assembly(self):
        for row in self.rows:
            with self.subTest(barrier=row["barrier"]):
                self.assertEqual((row["part"], row["at"], row["closed_position"]), (None, None, None))       # every part of the barrier
                self.assertEqual(row["emitter"], AUTOSERVICE_EMITTERS[row["barrier"]])
                self.assertEqual(row["match_distance"], 0.0)
                self.assertEqual(row["origin"], "level112 ARENA_GATES_SOUND/" + row["barrier"].split("/", 1)[1])
        # the roots of the two techlight shutters and the two pocket gates are far apart (27 m or more), so the default join margin held
        roots = list(AUTOSERVICE_EMITTERS.values())
        self.assertGreater(min(math.dist(a, b) for i, a in enumerate(roots) for b in roots[i + 1:]), 20.0)

    def test_the_gain_the_distances_and_the_pitch_are_one_table(self):
        for row in self.rows:
            with self.subTest(barrier=row["barrier"]):
                self.assertEqual((row["mixer"], row["mixer_db"], row["source_mixer"]), ("ArenaGates", -15.0, None))
                self.assertEqual((row["source_volume"], row["player_volume"]), (1.0, 1.0))
                self.assertAlmostEqual(gain_db(row), -15.0, places=1)
                self.assertEqual((row["authored_pitch"], row["pitch"]), (1.0, 1.0))                          # no pitch bake on this map
                self.assertEqual(row["min_distance"], 0.45)
                self.assertEqual(row["max_distance"], 35.0 if row["barrier"] == AUTOSERVICE_BIG else 30.0)

    def test_every_row_resolves_and_no_gate_part_has_two_sounds_and_every_moving_part_has_one(self):
        poses = doors(AUTOSERVICE)["poses"]
        units = part_units(AUTOSERVICE)
        self.assertEqual(len(units), 19)                                   # 1 + 6 + 6 + 6 moving parts; the four lamps are switch rows
        hits = {u: [r for r in self.rows if G.row_applies(r, u[0], u[1], u[2], u[3])] for u in units}
        for unit, found in hits.items():
            self.assertEqual(len(found), 1, f"{unit} has {len(found)} sounds")
        for row in self.rows:
            self.assertTrue(G.row_resolves(row, poses), row["origin"])
            self.assertTrue(any(row in found for found in hits.values()))
        self.assertEqual({u[0] for u in units}, set(AUTOSERVICE_CLIPS))

    def test_the_validator_accepts_the_sidecar_against_the_descriptor_and_the_door_rows(self):
        descriptor = json.loads((REPO / "tools" / "maps" / "autoservice.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.gate_sound_errors(descriptor, REPO / "tools" / "maps" / "autoservice.gatesounds.json",
                                              REPO / "tools" / "maps" / "autoservice.doors.json"), [])
        with patch.object(sys, "argv", ["validate_map_descriptors.py"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(VD.main(), 0)

    def test_the_text_is_what_the_cli_writes_and_holds_no_hash(self):
        text = (REPO / "tools" / "maps" / "autoservice.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(text, G.render_rows_sidecar(self.doc))
        self.assertNotRegex(text, r"[0-9a-f]{40,}")

    def test_the_maps_row_needs_no_option_and_the_fit_entries_are_this_maps_own(self):
        self.assertEqual(G.MAPS[AUTOSERVICE], {"stem": "autoservice", "scenes": ("sound",)})            # the default margin and the nearest-place rule
        fit = G.load_fit()
        self.assertEqual(sorted(fit["map_clips"][AUTOSERVICE]), sorted(AUTOSERVICE_CLIPS.values()))
        self.assertFalse(set(AUTOSERVICE_CLIPS.values()) & set(fit["clips"]))                           # the shared table is the four released maps'
        expected = {"Arena_autoservice_gates_outdoor_left": (6.88, [0.9, 6.6]), "Arena_autoservice_gates_outdoor_right": (3.05, [0.9, 2.85]),
                    "Arena_autoservice_gates_indoor_left": (6.4, [0.9, 6.15]), "Arena_autoservice_gates_indoor_right": (6.28, [0.9, 6.0])}
        for name, (event, body) in expected.items():
            spec = G.clip_fit(fit, AUTOSERVICE, name)
            self.assertEqual((spec["mode"], spec["event_s"], spec["body"]), ("body_cut", event, body), name)
            self.assertNotIn("bake_pitch", spec)
            self.assertIsNone(G.clip_fit(fit, "arena_bowl", name))                                      # no other map sees them
        self.assertEqual(sorted(fit["map_clips"]), sorted([ICEBERG, AUTOSERVICE, "arena_yard", "arena_railwaystation", "arena_prison"]))   # Yard joined the table on 2026-11-20 (its own tests at the end of this file)

    def test_the_crowdless_map_with_no_pitch_bake_ships_the_clips_as_arena_decodes_them(self):
        # the bake exists to keep a key-source clip from shipping byte for byte; these clips live in sharedassets112, which is no key source
        files = G.key_source_files()
        self.assertFalse({"sharedassets112.resource", "sharedassets112.assets"} & files)
        for clip in self.doc["clips"]:
            self.assertNotIn(Path(clip["resource"]["file"]).name, files)
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][AUTOSERVICE]
        self.assertEqual(sorted({Path(f).name for entry in table for f in entry["files"]}),
                         ["sharedassets62.assets.resS", "sharedassets62.resource", "sharedassets66.assets.resS"])


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealAutoserviceRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ARENA / "level112").is_file() or not (ARENA / "level136").is_file():
            raise unittest.SkipTest("Arena is not installed")
        cls.version = G.doors.arena_version(ARENA)
        cls.mixers = G.MixerBook(ARENA)

    def test_the_tracked_sidecar_is_what_the_installed_arena_gives(self):
        doc = G.extract_rows(AUTOSERVICE, ARENA, self.version, self.mixers)
        tracked = (REPO / "tools" / "maps" / "autoservice.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(as_read_from(G.render_rows_sidecar(doc), self.version, tracked), tracked)

    def test_the_four_players_are_one_hundred_bytes_and_name_the_gates_group(self):
        scene = G.doors.ArenaScene(ARENA, 112)
        emitters = [e for e in G.read_emitters(scene, 112) if e.path.startswith("ARENA_GATES_SOUND/")]
        self.assertEqual(sorted(e.path for e in emitters), sorted("ARENA_GATES_SOUND/" + b.split("/", 1)[1] for b in AUTOSERVICE_CLIPS))
        for emitter in emitters:
            group = self.mixers.group(emitter.player["mixer"][1])
            self.assertEqual((group["name"], group["db"]), ("ArenaGates", -15.0))
            self.assertEqual((emitter.player["pitch"], emitter.player["volume"]), (1.0, 1.0))
            self.assertAlmostEqual(emitter.player["min"], 0.45, places=5)                                  # a float32 in the file
        # nothing else of the Sound scene is an EntitySoundPlayer: the four are the whole set
        self.assertEqual(len(G.read_emitters(scene, 112)), 4)

    def test_the_default_join_rules_are_enough(self):
        # no option is set; the nearest competitor of any emitter is the next gate root, 27 m or more away
        doc = G.extract_rows(AUTOSERVICE, ARENA, self.version, self.mixers)
        self.assertEqual([r["match_distance"] for r in doc["rows"]], [0.0] * 4)


@unittest.skipUnless(HAVE_AUTOSERVICE_PACKAGE, "work/extract/gate-sounds/arena_autoservice is not extracted (tools/extract/extract_gate_sounds.py clips --map arena_autoservice)")
class AutoservicePackageTests(unittest.TestCase):
    """Autoservice's ignored package as the extractor left it: manifest, WAVs, seam tables, the key-source rule (skips without it)."""

    FRAMES = {"Arena_autoservice_gates_outdoor_left": 459758, "Arena_autoservice_gates_outdoor_right": 206322,
              "Arena_autoservice_gates_indoor_left": 353222, "Arena_autoservice_gates_indoor_right": 348257}
    # the seam the runtime picks at SpawnGateDriveScale 0.5: the largest ok removal not above (1 - 0.5) * event_s, and where the end event lands
    PICKS_AT_HALF = {"Arena_autoservice_gates_outdoor_left": (3.395, 3.485), "Arena_autoservice_gates_outdoor_right": (1.503, 1.547),
                     "Arena_autoservice_gates_indoor_left": (3.104, 3.296), "Arena_autoservice_gates_indoor_right": (3.102, 3.178)}
    SEAMS_OK = {"Arena_autoservice_gates_outdoor_left": (54, 55), "Arena_autoservice_gates_outdoor_right": (16, 17),
                "Arena_autoservice_gates_indoor_left": (49, 50), "Arena_autoservice_gates_indoor_right": (49, 49)}

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE / AUTOSERVICE / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def test_manifest_rows_are_the_tracked_rows_and_every_wav_is_intact(self):
        manifest = self.manifest
        self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, AUTOSERVICE))
        self.assertEqual(manifest["rows"], sidecar(AUTOSERVICE)["rows"])
        self.assertEqual(manifest["mixer"], sidecar(AUTOSERVICE)["mixer"])
        self.assertEqual(sorted(p.name for p in (PACKAGE / AUTOSERVICE).iterdir()), sorted([G.MANIFEST_NAME] + [c["file"] for c in manifest["clips"]]))
        self.assertEqual({c["id"] for c in manifest["clips"]}, set(AUTOSERVICE_CLIPS.values()))
        for clip in manifest["clips"]:
            with self.subTest(clip=clip["id"]):
                blob = (PACKAGE / AUTOSERVICE / clip["file"]).read_bytes()
                self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                self.assertEqual((clip["channels"], clip["sampleRate"], clip["frames"]), (2, 44100, self.FRAMES[clip["id"]]))
                self.assertEqual(len(blob), 44 + 4 * clip["frames"])
                self.assertEqual((clip["pitch_baked"], clip["baked_pitch"]), (False, 1.0))
                self.assertEqual(set(clip["source"]), {"asset", "path_id", "format", "resource"})

    def test_seam_tables_are_consistent_and_the_runtime_picks_are_the_reviewed_ones(self):
        for clip in self.manifest["clips"]:
            fit = clip["fit"]
            with self.subTest(clip=clip["id"]):
                self.assertEqual(fit["mode"], "body_cut")
                self.assertEqual((fit["xfade_s"], fit["xfade_f"]), (0.06, 2646))
                self.assertEqual((sum(1 for s in fit["seams"] if s["ok"]), len(fit["seams"])), self.SEAMS_OK[clip["id"]])
                lo, hi = fit["body_f"]
                for seam in fit["seams"]:
                    self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)
                    self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
                    self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
                half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
                pick = max(half, key=lambda s: s["remove_s"])
                removal, lands = self.PICKS_AT_HALF[clip["id"]]
                self.assertEqual(pick["remove_s"], removal)
                self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], lands, places=3)
        # every end event lands within 0.1 s of the ideal 0.5 x event at the default drive scale (the other maps: 0.01 to 0.2 s late)
        late = {c["id"]: round(self.PICKS_AT_HALF[c["id"]][1] - 0.5 * c["fit"]["event_s"], 3) for c in self.manifest["clips"]}
        self.assertTrue(all(0.0 <= v < 0.1 for v in late.values()), late)

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_autoservice(self):
        if not (ARENA / "level136").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][AUTOSERVICE]
        files = sorted({ARENA / Path(f).name for entry in table for f in entry["files"]})
        self.assertEqual([f.name for f in files], ["sharedassets62.assets.resS", "sharedassets62.resource", "sharedassets66.assets.resS"])
        for clip in self.manifest["clips"]:
            self.assertNotIn(Path(clip["source"]["resource"]["file"]).name, {f.name for f in files})      # the clips live in 112: no key source
            pcm = wav_pcm(PACKAGE / AUTOSERVICE / clip["file"])
            for path in files:
                with self.subTest(clip=clip["id"], file=path.name):
                    self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    @unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
    def test_every_shipped_clip_is_the_decode_of_arenas_clip(self):
        decode = G.arena_decoder(ARENA)
        for entry in sidecar(AUTOSERVICE)["clips"]:
            with self.subTest(clip=entry["id"]):
                wav, metadata = decode(entry)
                self.assertEqual(metadata["m_Name"], entry["id"])
                self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
                self.assertEqual((PACKAGE / AUTOSERVICE / (entry["id"] + ".wav")).read_bytes(), wav)       # unbaked: as the decoder wrote it


# ---------------------------------------------------------------------------------------------------------------------------------
# Yard (2026-11-20, PLAN-YARD item 9): three players of the Sound scene (level 163) serve the TeamFight gates: the two leaves of the north
# gate (the same clip, volumes 1.0 and 0.9) and the cradle (authored pitch 1.5: pitch-baked). Four more players serve ShootOut and are
# skipped. Catalog-only until item 15, so the released loops above stay as they are.
# ---------------------------------------------------------------------------------------------------------------------------------

YARD = "arena_yard"
YARD_GATE = "DOORS/Metal_gate_1"
YARD_CRADLE = "DOORS/Construction_Cradle_02"
YARD_METALL = "arena_yard_gates_metall"
YARD_FULL = "arena_yard_gates_full"
HAVE_YARD_PACKAGE = (PACKAGE / YARD / G.MANIFEST_NAME).is_file()


def sidecar_of(stem):
    return json.loads((REPO / "tools" / "maps" / f"{stem}.gatesounds.json").read_text(encoding="utf-8"))


def part_units_from(doors_doc):
    """part_units() for a doors document: a part that moves itself has its node-"" row's closed position as its key."""
    groups = {}
    for pose in doors_doc["poses"]:
        if "switch" in pose:
            continue
        at = tuple(pose["at"]) if pose["at"] is not None else None
        group = groups.setdefault((pose["barrier"], pose["part"], at), set())
        if pose["node"] == "":
            group.add(tuple(pose["closed"]["position"]))
    return [(barrier, part, at, closed) for (barrier, part, at), closes in sorted(groups.items(), key=str) for closed in (sorted(closes) or [None])]


class YardRowSidecarTests(unittest.TestCase):
    """tools/maps/yard.gatesounds.json (tracked): what it says, and that every gate part of the port has exactly one sound."""

    @classmethod
    def setUpClass(cls):
        cls.path = REPO / "tools" / "maps" / "yard.gatesounds.json"
        cls.doc = json.loads(cls.path.read_text(encoding="utf-8"))
        cls.rows = cls.doc["rows"]
        cls.doors = json.loads((REPO / "tools" / "maps" / "yard.doors.json").read_text(encoding="utf-8"))

    def test_three_rows_two_clips_four_skipped_and_the_mixer_block_of_the_other_maps(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (1, YARD))
        self.assertEqual(len(self.rows), 3)
        self.assertEqual({c["id"] for c in self.doc["clips"]}, {YARD_METALL, YARD_FULL})
        self.assertEqual(self.doc["mixer"], sidecar("arena_equator")["mixer"])                      # one mixer block on every map
        self.assertEqual(self.doc["source"]["gate_scene"], {"scene": "Arena_Yard_TeamFight_DesignStuff", "level": 317})
        self.assertEqual(self.doc["source"]["sound_scene"], {"level": 163})
        # the four ShootOut players (two west pockets at x -51 to -55) have no gate of the port within 2 m
        self.assertEqual(len(self.doc["skipped"]), 4)
        for item in self.doc["skipped"]:
            self.assertIn("/Shootout/", item["origin"])
            self.assertIn("another mode", item["reason"])
        for clip in self.doc["clips"]:
            self.assertEqual((clip["asset"], clip["resource"]["file"], clip["format"], clip["channels"], clip["sample_rate"]),
                             ("sharedassets163.assets", "sharedassets163.resource", "Vorbis", 2, 44100), clip["id"])
        self.assertEqual({c["id"]: c["seconds"] for c in self.doc["clips"]}, {YARD_METALL: 3.7252, YARD_FULL: 10.0})

    def test_the_two_leaves_have_one_sound_each_and_the_cradle_one_on_its_root(self):
        by_part = {(r["barrier"], r["part"]): r for r in self.rows}
        self.assertEqual(sorted(by_part, key=str), [(YARD_CRADLE, None), (YARD_GATE, "gate_door_1"), (YARD_GATE, "gate_door_2")])
        one, two, cradle = by_part[(YARD_GATE, "gate_door_1")], by_part[(YARD_GATE, "gate_door_2")], by_part[(YARD_CRADLE, None)]
        self.assertEqual((one["clip"], two["clip"], cradle["clip"]), (YARD_METALL, YARD_METALL, YARD_FULL))
        self.assertEqual((one["emitter"], two["emitter"], cradle["emitter"]), ([-11.329, 7.203, 127.841], [-8.089, 7.203, 127.841], [-21.006, 9.09, 16.7]))
        self.assertEqual((one["player_volume"], two["player_volume"], cradle["player_volume"]), (1.0, 0.9, 1.0))
        self.assertEqual((one["max_distance"], two["max_distance"], cradle["max_distance"]), (20.0, 20.0, 30.0))
        self.assertEqual((one["min_distance"], two["min_distance"], cradle["min_distance"]), (0.4, 0.4, 0.5))
        for row in self.rows:
            self.assertEqual((row["mixer"], row["mixer_db"], row["source_mixer"], row["source_volume"], row["pitch"]), ("ArenaGates", -15.0, None, 1.0, 1.0))
            self.assertEqual((row["at"], row["closed_position"]), (None, None))
        # each leaf stands about 0.4 m from its emitter, the two leaves 3.2 m apart: the nearest-place rule gives each its own, no tie with the root
        self.assertEqual((one["match_distance"], two["match_distance"], cradle["match_distance"]), (0.43, 0.418, 0.0))
        self.assertAlmostEqual(gain_db(one), -15.0, places=1)
        self.assertAlmostEqual(gain_db(two), -15.0 + 20 * math.log10(0.9), places=1)

    def test_the_cradle_clip_is_played_at_1_5_and_baked_the_gate_clip_at_1(self):
        by_clip = {r["clip"]: r for r in self.rows}
        self.assertEqual((by_clip[YARD_FULL]["authored_pitch"], by_clip[YARD_FULL]["pitch"]), (1.5, 1.0))
        self.assertEqual((by_clip[YARD_METALL]["authored_pitch"], by_clip[YARD_METALL]["pitch"]), (1.0, 1.0))
        fit = G.load_fit()
        self.assertEqual(G.clip_fit(fit, YARD, YARD_FULL)["bake_pitch"], 1.5)
        self.assertNotIn("bake_pitch", G.clip_fit(fit, YARD, YARD_METALL))

    def test_every_row_resolves_and_every_moving_part_has_exactly_one_sound(self):
        units = part_units_from(self.doors)
        self.assertEqual(len(units), 3)
        self.assertEqual({(u[0], u[1]) for u in units}, {(YARD_CRADLE, "Construction_Cradle_02_A"), (YARD_GATE, "gate_door_1"), (YARD_GATE, "gate_door_2")})
        for unit in units:
            found = [r for r in self.rows if G.row_applies(r, unit[0], unit[1], unit[2], unit[3])]
            self.assertEqual(len(found), 1, f"{unit} has {len(found)} sounds")
        for row in self.rows:
            self.assertTrue(G.row_resolves(row, self.doors["poses"]), row["origin"])

    def test_the_validator_accepts_the_sidecar_against_the_descriptor_and_the_door_rows(self):
        descriptor = json.loads((REPO / "tools" / "maps" / "yard.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.gate_sound_errors(descriptor, self.path, REPO / "tools" / "maps" / "yard.doors.json"), [])
        with patch.object(sys, "argv", ["validate_map_descriptors.py"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(VD.main(), 0)

    def test_the_text_is_what_the_cli_writes_and_holds_no_hash(self):
        text = self.path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(text, G.render_rows_sidecar(self.doc))
        self.assertNotRegex(text, r"[0-9a-f]{40,}")

    def test_the_maps_row_needs_no_option_and_the_fit_entries_are_this_maps_own(self):
        self.assertEqual(G.MAPS[YARD], {"stem": "yard", "scenes": ("sound",)})                           # default margin and nearest-place rule
        fit = G.load_fit()
        self.assertEqual(sorted(fit["map_clips"][YARD]), sorted([YARD_METALL, YARD_FULL]))
        self.assertFalse({YARD_METALL, YARD_FULL} & set(fit["clips"]))                                   # the shared table is the four older maps'
        self.assertEqual(fit["map_clips"][YARD][YARD_METALL], {"mode": "body_cut", "event_s": 1.55, "body": [0.95, 1.4]})
        self.assertEqual(fit["map_clips"][YARD][YARD_FULL], {"mode": "body_cut", "bake_pitch": 1.5, "event_s": 5.07, "body": [0.5, 4.85]})
        for name in (YARD_METALL, YARD_FULL):
            self.assertIsNone(G.clip_fit(fit, "arena_bowl", name))                                       # no other map sees them
        self.assertEqual(sorted(fit["map_clips"]), sorted([ICEBERG, AUTOSERVICE, YARD, "arena_railwaystation", "arena_prison"]))

    def test_the_released_maps_sidecars_know_nothing_of_yard(self):
        for key in MAPS + (ICEBERG, AUTOSERVICE):
            text = (REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_text(encoding="utf-8")
            self.assertNotIn("arena_yard", text, key)
        self.assertEqual((len(sidecar(ICEBERG)["rows"]), len(sidecar(AUTOSERVICE)["rows"])), (6, 4))

    def test_the_clips_live_in_no_key_source_file_of_any_map(self):
        files = G.key_source_files()                                         # the base names of every map's sampled streams, Yard's own included
        self.assertNotIn("sharedassets163.resource", files)
        self.assertNotIn("sharedassets163.assets", files)
        for clip in self.doc["clips"]:
            self.assertNotIn(Path(clip["resource"]["file"]).name, files)
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][YARD]
        self.assertEqual(sorted({Path(f).name for entry in table for f in entry["files"]}),
                         ["sharedassets310.assets.resS", "sharedassets72.assets.resS", "sharedassets74.assets.resS"])


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealYardRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ARENA / "level163").is_file() or not (ARENA / "level317").is_file():
            raise unittest.SkipTest("Arena has no Yard levels")
        cls.version = G.doors.arena_version(ARENA)
        cls.mixers = G.MixerBook(ARENA)

    def test_the_tracked_sidecar_is_what_the_installed_arena_gives(self):
        doc = G.extract_rows(YARD, ARENA, self.version, self.mixers)
        tracked = (REPO / "tools" / "maps" / "yard.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(as_read_from(G.render_rows_sidecar(doc), self.version, tracked), tracked)

    def test_the_sound_scene_holds_seven_players_and_the_numbers_are_the_survey_ones(self):
        scene = G.doors.ArenaScene(ARENA, 163)
        emitters = G.read_emitters(scene, 163)
        self.assertEqual(len(emitters), 7)
        by_path = {e.path.removeprefix("ARENA_GATES_SOUND/"): e.player for e in emitters}
        self.assertEqual((by_path["gate_door_1"]["pitch"], by_path["gate_door_1"]["volume"]), (1.0, 1.0))
        self.assertAlmostEqual(by_path["gate_door_2"]["volume"], 0.9, places=5)
        self.assertEqual(by_path["Construction_Cradle_02_A"]["pitch"], 1.5)
        shootout = [p for p in by_path if p.startswith("Shootout/")]
        self.assertEqual(len(shootout), 4)
        for path in shootout:
            self.assertAlmostEqual(by_path[path]["pitch"], 1.2, places=5)
        for emitter in emitters:
            self.assertEqual(self.mixers.group(emitter.player["mixer"][1])["name"] if emitter.player["mixer"][1] else None, "ArenaGates")

    def test_the_default_join_rules_are_enough(self):
        doc = G.extract_rows(YARD, ARENA, self.version, self.mixers)
        self.assertEqual(sorted(r["match_distance"] for r in doc["rows"]), [0.0, 0.418, 0.43])


@unittest.skipUnless(HAVE_YARD_PACKAGE, "work/extract/gate-sounds/arena_yard is not extracted (tools/extract/extract_gate_sounds.py clips --map arena_yard)")
class YardPackageTests(unittest.TestCase):
    """Yard's ignored package as the extractor left it: manifest, WAVs, seam tables, the key-source rule over EVERY map (skips without it)."""

    FRAMES = {YARD_METALL: 164280, YARD_FULL: 294000}
    PICKS_AT_HALF = {YARD_METALL: (0.098, 1.452), YARD_FULL: (2.502, 2.568)}    # removal and where the end event lands at SpawnGateDriveScale 0.5
    SEAMS_OK = {YARD_METALL: (1, 2), YARD_FULL: (32, 41)}

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE / YARD / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def test_manifest_rows_are_the_tracked_rows_and_every_wav_is_intact(self):
        manifest = self.manifest
        self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, YARD))
        self.assertEqual(manifest["rows"], sidecar_of("yard")["rows"])
        self.assertEqual(manifest["mixer"], sidecar_of("yard")["mixer"])
        self.assertEqual(sorted(p.name for p in (PACKAGE / YARD).iterdir()), sorted([G.MANIFEST_NAME] + [c["file"] for c in manifest["clips"]]))
        self.assertEqual({c["id"] for c in manifest["clips"]}, {YARD_METALL, YARD_FULL})
        for clip in manifest["clips"]:
            with self.subTest(clip=clip["id"]):
                blob = (PACKAGE / YARD / clip["file"]).read_bytes()
                self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                self.assertEqual((clip["channels"], clip["sampleRate"], clip["frames"]), (2, 44100, self.FRAMES[clip["id"]]))
                self.assertEqual(len(blob), 44 + 4 * clip["frames"])
                baked = clip["id"] == YARD_FULL
                self.assertEqual((clip["pitch_baked"], clip["baked_pitch"]), (baked, 1.5 if baked else 1.0))
                self.assertEqual(set(clip["source"]), {"asset", "path_id", "format", "resource"})
        # the baked clip is the authored 10.0 s over the pitch: int(441000 / 1.5) frames
        self.assertEqual(self.FRAMES[YARD_FULL], int(441000 / 1.5))

    def test_seam_tables_are_consistent_and_the_runtime_picks_are_the_reviewed_ones(self):
        for clip in self.manifest["clips"]:
            fit = clip["fit"]
            with self.subTest(clip=clip["id"]):
                self.assertEqual(fit["mode"], "body_cut")
                self.assertEqual((fit["xfade_s"], fit["xfade_f"]), (0.06, 2646))
                self.assertEqual((sum(1 for s in fit["seams"] if s["ok"]), len(fit["seams"])), self.SEAMS_OK[clip["id"]])
                lo, hi = fit["body_f"]
                for seam in fit["seams"]:
                    self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)
                    self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
                    self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
                half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
                pick = max(half, key=lambda s: s["remove_s"])
                removal, lands = self.PICKS_AT_HALF[clip["id"]]
                self.assertEqual(pick["remove_s"], removal)
                self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], lands, places=3)
        # the cradle's end event lands 0.03 s after the ideal 0.5 x event; the gate clip's 0.68 s late (only one 0.1 s seam is ok between its two bumps)
        late = {c["id"]: round(self.PICKS_AT_HALF[c["id"]][1] - 0.5 * c["fit"]["event_s"], 3) for c in self.manifest["clips"]}
        self.assertEqual(late, {YARD_METALL: 0.677, YARD_FULL: 0.033})

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_any_map(self):
        if not (ARENA / "level163").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"]
        files = sorted({ARENA / Path(f).name for entries in table.values() for entry in entries for f in entry["files"]})
        present = [f for f in files if f.is_file()]
        self.assertEqual(len(present), len(files), [f.name for f in files if not f.is_file()])    # every sampled stream of the seven maps is there
        for clip in self.manifest["clips"]:
            self.assertNotIn(Path(clip["source"]["resource"]["file"]).name, {f.name for f in files})
            pcm = wav_pcm(PACKAGE / YARD / clip["file"])
            for path in present:
                with self.subTest(clip=clip["id"], file=path.name):
                    self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    @unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
    def test_every_shipped_clip_is_the_decode_of_arenas_clip_or_its_pitch_bake(self):
        decode = G.arena_decoder(ARENA)
        fit = G.load_fit()
        for entry in sidecar_of("yard")["clips"]:
            with self.subTest(clip=entry["id"]):
                wav, metadata = decode(entry)
                shipped = (PACKAGE / YARD / (entry["id"] + ".wav")).read_bytes()
                self.assertEqual(metadata["m_Name"], entry["id"])
                self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
                bake = G.clip_fit(fit, YARD, entry["id"]).get("bake_pitch", 1.0)
                if bake == 1.0:
                    self.assertEqual(shipped, wav)
                else:
                    samples, rate = G.read_wav(wav)
                    self.assertNotEqual(shipped, wav)
                    self.assertEqual(shipped, G.write_wav(G.resample_speed(samples, bake), rate))


# ---------------------------------------------------------------------------------------------------------------------------------
# Railway Station (2026-11-28, PLAN-RAILWAYSTATION item 8): the Sound scene (level 266) holds eight EntitySoundPlayers, four of them serve the
# TeamFight sliding gates (the other four are BlastGang's and are skipped); all play one clip at authored pitch 1.15 and name no mixer group.
# Promoted with release 1.0.0 (umbrella S3); the released loops above are the older maps' and stay as they are.
# ---------------------------------------------------------------------------------------------------------------------------------

RAILWAY = "arena_railwaystation"
RAILWAY_CLIP = "arena_train_old_slide_doors"
RAILWAY_GATES = tuple(f"DOORS/Sliding_Doors ({n})" for n in (1, 2, 3, 4))
HAVE_RAILWAY_PACKAGE = (PACKAGE / RAILWAY / G.MANIFEST_NAME).is_file()


class RailwayStationRowSidecarTests(unittest.TestCase):
    """tools/maps/railwaystation.gatesounds.json (tracked): what it says, and that every gate part of the port has exactly one sound."""

    @classmethod
    def setUpClass(cls):
        cls.path = REPO / "tools" / "maps" / "railwaystation.gatesounds.json"
        cls.doc = json.loads(cls.path.read_text(encoding="utf-8"))
        cls.rows = cls.doc["rows"]
        cls.doors = json.loads((REPO / "tools" / "maps" / "railwaystation.doors.json").read_text(encoding="utf-8"))

    def test_four_rows_one_clip_four_skipped_and_the_mixer_block_of_the_other_maps(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (1, RAILWAY))
        self.assertEqual(len(self.rows), 4)
        self.assertEqual([c["id"] for c in self.doc["clips"]], [RAILWAY_CLIP])
        self.assertEqual(self.doc["mixer"], sidecar("arena_equator")["mixer"])                       # one mixer block on every map
        self.assertEqual(self.doc["source"]["gate_scene"], {"scene": "Arena_Train_TeamFight_DesignStuff", "level": 159})
        self.assertEqual(self.doc["source"]["sound_scene"], {"level": 266})
        clip = self.doc["clips"][0]
        self.assertEqual((clip["asset"], clip["path_id"], clip["format"], clip["channels"], clip["sample_rate"], clip["seconds"]),
                         ("sharedassets187.assets", 2, "PCM16", 2, 44100, 2.4228))
        self.assertEqual(clip["resource"], {"file": "sharedassets187.resource", "offset": 0, "size": 427520})
        # four BlastGang players: two stand on a gate's xz one metre higher than the TeamFight player (duplicates), two have no gate near
        self.assertEqual(len(self.doc["skipped"]), 4)
        for item in self.doc["skipped"]:
            self.assertIn("/Blast_gang/", item["origin"])
        self.assertEqual(sorted(("duplicate" if "duplicate of" in i["reason"] else "another mode") for i in self.doc["skipped"]),
                         ["another mode", "another mode", "duplicate", "duplicate"])

    def test_every_gate_unit_has_one_sound_on_its_root_with_the_source_numbers(self):
        by_barrier = {r["barrier"]: r for r in self.rows}
        self.assertEqual(sorted(by_barrier), list(RAILWAY_GATES))
        self.assertEqual({b: r["emitter"] for b, r in by_barrier.items()},
                         {RAILWAY_GATES[0]: [-49.215, 0.502, -10.359], RAILWAY_GATES[1]: [-49.219, 0.496, 1.96],
                          RAILWAY_GATES[2]: [69.49, -0.557, -4.104], RAILWAY_GATES[3]: [69.49, -0.56, -9.485]})
        for row in self.rows:
            self.assertEqual((row["part"], row["at"], row["closed_position"], row["clip"]), (None, None, None, RAILWAY_CLIP))
            self.assertEqual((row["source_volume"], row["player_volume"], row["authored_pitch"], row["pitch"]), (1.0, 0.95, 1.15, 1.0))
            self.assertEqual((row["min_distance"], row["max_distance"]), (0.2, 30.0))
            self.assertEqual((row["mixer"], row["mixer_db"], row["source_mixer"]), (None, 0.0, None))       # no mixer group: 0 dB, like Iceberg's
            self.assertLessEqual(row["match_distance"], 0.06)
            self.assertAlmostEqual(gain_db(row), 20 * math.log10(0.95), places=3)

    def test_every_moving_part_has_exactly_one_sound_and_every_row_resolves(self):
        units = part_units_from(self.doors)
        self.assertEqual(len(units), 8)                                                       # four gates, two leaves each
        for unit in units:
            found = [r for r in self.rows if G.row_applies(r, unit[0], unit[1], unit[2], unit[3])]
            self.assertEqual(len(found), 1, f"{unit} has {len(found)} sounds")
        for row in self.rows:
            self.assertTrue(G.row_resolves(row, self.doors["poses"]), row["origin"])

    def test_the_validator_accepts_the_sidecar_against_the_door_rows(self):
        # the descriptor row does not exist yet: the validator reads the sidecar of the same stem next to the doors sidecar
        stub = {"key": RAILWAY, "opened_barriers": list(RAILWAY_GATES), "all_scene_names": ["Arena_Train_TeamFight_DesignStuff"]}
        self.assertEqual(VD.gate_sound_errors(stub, self.path, REPO / "tools" / "maps" / "railwaystation.doors.json"), [])

    def test_the_text_is_what_the_cli_writes_and_holds_no_hash(self):
        text = self.path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(text, G.render_rows_sidecar(self.doc))
        self.assertNotRegex(text, r"[0-9a-f]{40,}")

    def test_the_maps_row_needs_no_option_and_the_fit_entry_is_this_maps_own(self):
        self.assertEqual(G.MAPS[RAILWAY], {"stem": "railwaystation", "scenes": ("sound",)})        # default margin and nearest-place rule
        fit = G.load_fit()
        self.assertEqual(sorted(fit["map_clips"][RAILWAY]), [RAILWAY_CLIP])
        self.assertNotIn(RAILWAY_CLIP, fit["clips"])                                                # the shared table is the four older maps'
        self.assertEqual(fit["map_clips"][RAILWAY][RAILWAY_CLIP], {"mode": "body_cut", "bake_pitch": 1.15, "event_s": 1.70, "body": [0.3, 1.55]})
        for key in MAPS + (ICEBERG, AUTOSERVICE, "arena_yard"):
            self.assertIsNone(G.clip_fit(fit, key, RAILWAY_CLIP), key)                              # no other map sees it
        spec = G.clip_fit(fit, RAILWAY, RAILWAY_CLIP)
        self.assertTrue(0 < spec["body"][0] < spec["body"][1] < spec["event_s"])
        # the authored pitch of the rows is the bake: the extractor refuses a clip whose bake differs from the authored pitch
        self.assertEqual({r["authored_pitch"] for r in self.rows}, {spec["bake_pitch"]})

    def test_the_released_maps_sidecars_know_nothing_of_railway_station(self):
        for key in MAPS + (ICEBERG, AUTOSERVICE, "arena_yard"):
            text = (REPO / "tools" / "maps" / f"{key.removeprefix('arena_')}.gatesounds.json").read_text(encoding="utf-8")
            self.assertNotIn("railwaystation", text, key)
            self.assertNotIn("arena_train", text, key)

    def test_the_clip_lives_in_no_key_source_file_of_any_map(self):
        files = G.key_source_files()                                         # the base names of every map's sampled streams
        self.assertNotIn("sharedassets187.resource", files)
        self.assertNotIn("sharedassets187.assets", files)
        self.assertNotIn("sharedassets266.assets", files)
        for clip in self.doc["clips"]:
            self.assertNotIn(Path(clip["resource"]["file"]).name, files)
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][RAILWAY]
        self.assertEqual(sorted({Path(f).name for entry in table for f in entry["files"]}),
                         ["sharedassets156.assets.resS", "sharedassets158.assets.resS", "sharedassets159.assets.resS", "sharedassets161.assets.resS"])

    def test_the_client_build_stages_this_map_since_the_promotion(self):
        # the csproj names the maps it stages one by one (ArenaMapPortStageGateSounds); the 1.0.0 promotion (umbrella S3, 2026-11-28) added this map's rows
        text = (REPO / "ArenaMapPort.Client" / "ArenaMapPort.Client.csproj").read_text(encoding="utf-8")
        start = text.index('<Target Name="ArenaMapPortStageGateSounds"')
        body = text[start:text.index("</Target>", start)]
        sep = chr(92)
        self.assertIn(f"$(ArenaMapPortGateSoundsDir){sep}arena_railwaystation{sep}gate-sounds.json", body)
        self.assertIn(f"$(ArenaMapPortGateSoundsDir){sep}arena_railwaystation{sep}*.wav", body)


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealRailwayStationRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ARENA / "level266").is_file() or not (ARENA / "level159").is_file():
            raise unittest.SkipTest("Arena has no Railway Station levels")
        cls.version = G.doors.arena_version(ARENA)
        cls.mixers = G.MixerBook(ARENA)

    def test_the_tracked_sidecar_is_what_the_installed_arena_gives(self):
        doc = G.extract_rows(RAILWAY, ARENA, self.version, self.mixers)
        tracked = (REPO / "tools" / "maps" / "railwaystation.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(as_read_from(G.render_rows_sidecar(doc), self.version, tracked), tracked)

    def test_the_sound_scene_holds_eight_players_and_the_numbers_are_the_source_ones(self):
        scene = G.doors.ArenaScene(ARENA, 266)
        emitters = G.read_emitters(scene, 266)
        self.assertEqual(len(emitters), 8)
        by_path = {e.path.removeprefix("ARENA_TRAIN_GATES/"): e.player for e in emitters}
        self.assertEqual(sorted(by_path), ["Blast_gang/Sliding_door_1", "Blast_gang/Sliding_door_2", "Blast_gang/Sliding_door_3",
                                           "Blast_gang/Sliding_door_4", "Sliding_door_1", "Sliding_door_2", "Sliding_door_3", "Sliding_door_4"])
        for path, player in by_path.items():
            with self.subTest(player=path):
                self.assertAlmostEqual(player["pitch"], 1.15, places=5)
                self.assertAlmostEqual(player["volume"], 0.95, places=5)
                self.assertFalse(player["mixer"][1])                                # no mixer group on any of the eight

    def test_the_default_join_rules_are_enough(self):
        doc = G.extract_rows(RAILWAY, ARENA, self.version, self.mixers)
        self.assertEqual(sorted(r["match_distance"] for r in doc["rows"]), [0.002, 0.013, 0.056, 0.059])


@unittest.skipUnless(HAVE_RAILWAY_PACKAGE, "work/extract/gate-sounds/arena_railwaystation is not extracted (tools/extract/extract_gate_sounds.py clips --map arena_railwaystation)")
class RailwayStationPackageTests(unittest.TestCase):
    """Railway Station's ignored package as the extractor left it: manifest, WAV, seam table, the key-source rule over EVERY map (skips without it)."""

    FRAMES = 92907                                    # int(106844 / 1.15)
    SEAMS_OK = (8, 10)
    PICK_AT_HALF = (0.797, 0.903)                      # removal and where the end event lands at SpawnGateDriveScale 0.5

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE / RAILWAY / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def test_manifest_rows_are_the_tracked_rows_and_the_wav_is_intact(self):
        manifest = self.manifest
        self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, RAILWAY))
        self.assertEqual(manifest["rows"], sidecar_of("railwaystation")["rows"])
        self.assertEqual(manifest["mixer"], sidecar_of("railwaystation")["mixer"])
        self.assertEqual(sorted(p.name for p in (PACKAGE / RAILWAY).iterdir()), sorted([G.MANIFEST_NAME, RAILWAY_CLIP + ".wav"]))
        (clip,) = manifest["clips"]
        blob = (PACKAGE / RAILWAY / clip["file"]).read_bytes()
        self.assertEqual((clip["id"], clip["bytes"], clip["sha256"]), (RAILWAY_CLIP, len(blob), hashlib.sha256(blob).hexdigest()))
        self.assertEqual((clip["channels"], clip["sampleRate"], clip["frames"]), (2, 44100, self.FRAMES))
        self.assertEqual(len(blob), 44 + 4 * clip["frames"])
        self.assertEqual((clip["pitch_baked"], clip["baked_pitch"]), (True, 1.15))
        self.assertEqual(set(clip["source"]), {"asset", "path_id", "format", "resource"})
        self.assertEqual(self.FRAMES, int(106844 / 1.15))                      # the authored 2.4228 s over the pitch

    def test_the_seam_table_is_consistent_and_the_runtime_pick_is_the_reviewed_one(self):
        fit = self.manifest["clips"][0]["fit"]
        self.assertEqual(fit["mode"], "body_cut")
        self.assertEqual((fit["xfade_s"], fit["xfade_f"]), (0.06, 2646))
        self.assertEqual((sum(1 for s in fit["seams"] if s["ok"]), len(fit["seams"])), self.SEAMS_OK)
        lo, hi = fit["body_f"]
        for seam in fit["seams"]:
            self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)
            self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
            self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
        half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
        pick = max(half, key=lambda s: s["remove_s"])
        self.assertEqual(pick["remove_s"], self.PICK_AT_HALF[0])
        self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], self.PICK_AT_HALF[1], places=3)

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_any_map(self):
        if not (ARENA / "level266").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"]
        files = sorted({ARENA / Path(f).name for entries in table.values() for entry in entries for f in entry["files"]})
        present = [f for f in files if f.is_file()]
        self.assertEqual(len(present), len(files), [f.name for f in files if not f.is_file()])    # every sampled stream of every map is there
        clip = self.manifest["clips"][0]
        self.assertNotIn(Path(clip["source"]["resource"]["file"]).name, {f.name for f in files})
        pcm = wav_pcm(PACKAGE / RAILWAY / clip["file"])
        for path in present:
            with self.subTest(file=path.name):
                self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    @unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
    def test_the_shipped_clip_is_the_pitch_bake_of_arenas_clip_and_no_copy(self):
        decode = G.arena_decoder(ARENA)
        (entry,) = sidecar_of("railwaystation")["clips"]
        wav, metadata = decode(entry)
        shipped = (PACKAGE / RAILWAY / (entry["id"] + ".wav")).read_bytes()
        self.assertEqual(metadata["m_Name"], entry["id"])
        self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
        samples, rate = G.read_wav(wav)
        self.assertNotEqual(shipped, wav)
        self.assertEqual(shipped, G.write_wav(G.resample_speed(samples, 1.15), rate))
        # and not even the unbaked decode occurs in the resource file Arena keeps it in: the bake is what the key-source rule asks for elsewhere
        self.assertFalse(contains_pcm(ARENA / entry["resource"]["file"], wav_pcm(PACKAGE / RAILWAY / (entry["id"] + ".wav"))))


# ---------------------------------------------------------------------------------------------------------------------------------
# Prison (2026-11-28, PLAN-PRISON item 9): two players of the Sound scene (level 205, ARENA_SOUND_GATES) serve the two portcullis gates, both
# PCM16 clips of 3.348 s that the client fits to the halved drives; a third player (another mode's gate) is skipped. The player names no mixer
# group (null, 0 dB: the plan's "the tool bakes ArenaGates" was wrong, the source wins). Promoted with release 1.0.0 (umbrella S3, 2026-11-28).
# ---------------------------------------------------------------------------------------------------------------------------------

PRISON = "arena_prison"
PRISON_NORTH = "DOORS/SPAWN_GATE_DEF"
PRISON_SOUTH = "DOORS/Tower_spawn_gate"
PRISON_NORTH_CLIP = "arena_prison_metal_gates_02_full"
PRISON_SOUTH_CLIP = "arena_prison_metal_gates_01_full"
HAVE_PRISON_PACKAGE = (PACKAGE / PRISON / G.MANIFEST_NAME).is_file()


class PrisonRowSidecarTests(unittest.TestCase):
    """tools/maps/prison.gatesounds.json (tracked): what it says, and that both gates of the port have exactly one sound."""

    @classmethod
    def setUpClass(cls):
        cls.path = REPO / "tools" / "maps" / "prison.gatesounds.json"
        cls.doc = json.loads(cls.path.read_text(encoding="utf-8"))
        cls.rows = cls.doc["rows"]
        cls.doors = json.loads((REPO / "tools" / "maps" / "prison.doors.json").read_text(encoding="utf-8"))

    def test_two_rows_two_clips_one_skipped_and_the_mixer_block_of_the_other_maps(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (1, PRISON))
        self.assertEqual(len(self.rows), 2)
        self.assertEqual({c["id"] for c in self.doc["clips"]}, {PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP})
        self.assertEqual(self.doc["mixer"], sidecar("arena_equator")["mixer"])                      # one mixer block on every map
        self.assertEqual(self.doc["source"]["gate_scene"], {"scene": "Arena_Prison_TeamFight_DesignStuff", "level": 103})
        self.assertEqual(self.doc["source"]["sound_scene"], {"level": 205})
        self.assertEqual(len(self.doc["skipped"]), 1)                                               # GATE_TER (1): 28.3 m from the south gate
        self.assertEqual(self.doc["skipped"][0]["origin"], "level205 ARENA_SOUND_GATES/GATE_TER (1)")
        self.assertIn("another mode", self.doc["skipped"][0]["reason"])
        for clip in self.doc["clips"]:
            self.assertEqual((clip["asset"], clip["resource"]["file"], clip["format"], clip["channels"], clip["sample_rate"]),
                             ("sharedassets205.assets", "sharedassets205.resource", "PCM16", 2, 44100), clip["id"])
            self.assertEqual((clip["seconds"], clip["resource"]["size"]), (3.3483, 590784), clip["id"])
        self.assertEqual({c["id"]: c["path_id"] for c in self.doc["clips"]}, {PRISON_NORTH_CLIP: 6, PRISON_SOUTH_CLIP: 11})

    def test_each_gate_has_one_sound_on_its_root_and_the_player_names_no_mixer(self):
        by_barrier = {r["barrier"]: r for r in self.rows}
        self.assertEqual(sorted(by_barrier), [PRISON_NORTH, PRISON_SOUTH])
        north, south = by_barrier[PRISON_NORTH], by_barrier[PRISON_SOUTH]
        self.assertEqual((north["clip"], south["clip"]), (PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP))
        self.assertEqual((north["emitter"], south["emitter"]), ([1.834, 6.886, -6.997], [-6.552, 1.92, -95.117]))
        self.assertEqual((north["origin"], south["origin"]), ("level205 ARENA_SOUND_GATES/GATE_CS", "level205 ARENA_SOUND_GATES/GATE_TER"))
        self.assertEqual((north["match_distance"], south["match_distance"]), (0.058, 0.529))
        self.assertEqual((north["min_distance"], south["min_distance"], north["max_distance"], south["max_distance"]), (0.2, 0.15, 30.0, 30.0))
        for row in self.rows:
            self.assertEqual((row["part"], row["at"], row["closed_position"]), ("", None, None))   # the gate root itself moves
            self.assertEqual((row["mixer"], row["mixer_db"], row["source_mixer"]), (None, 0.0, None))
            self.assertEqual((row["source_volume"], row["player_volume"], row["authored_pitch"], row["pitch"]), (1.0, 0.9, 1.0, 1.0))
            self.assertAlmostEqual(gain_db(row), 20 * math.log10(0.9), places=6)                      # 0 dB mixer: 15 dB louder than Yard's rows

    def test_every_row_resolves_and_every_moving_part_has_exactly_one_sound(self):
        units = part_units_from(self.doors)
        self.assertEqual({(u[0], u[1]) for u in units}, {(PRISON_NORTH, ""), (PRISON_SOUTH, "")})
        for unit in units:
            found = [r for r in self.rows if G.row_applies(r, unit[0], unit[1], unit[2], unit[3])]
            self.assertEqual(len(found), 1, f"{unit} has {len(found)} sounds")
        for row in self.rows:
            self.assertTrue(G.row_resolves(row, self.doors["poses"]), row["origin"])

    def test_the_validator_accepts_the_sidecar_against_the_descriptor_and_the_door_rows(self):
        descriptor = json.loads((REPO / "tools" / "maps" / "prison.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.gate_sound_errors(descriptor, self.path, REPO / "tools" / "maps" / "prison.doors.json"), [])

    def test_the_text_is_what_the_cli_writes_and_holds_no_hash(self):
        text = self.path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(text, G.render_rows_sidecar(self.doc))
        self.assertNotRegex(text, r"[0-9a-f]{40,}")

    def test_the_maps_row_needs_no_option_and_the_fit_entries_are_this_maps_own(self):
        self.assertEqual(G.MAPS[PRISON], {"stem": "prison", "scenes": ("sound",)})                      # default margin and nearest-place rule
        fit = G.load_fit()
        self.assertEqual(sorted(fit["map_clips"][PRISON]), sorted([PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP]))
        self.assertFalse({PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP} & set(fit["clips"]))                    # the shared table is the four older maps'
        for name in (PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP):
            self.assertEqual(fit["map_clips"][PRISON][name], {"mode": "body_cut", "event_s": 2.0, "body": [0.5, 1.8]})
            self.assertNotIn("bake_pitch", fit["map_clips"][PRISON][name])                               # authored pitch 1.0: nothing to bake
            self.assertIsNone(G.clip_fit(fit, "arena_bowl", name))                                       # no other map sees them

    def test_the_released_maps_sidecars_know_nothing_of_prison(self):
        for key in MAPS + (ICEBERG, AUTOSERVICE):
            text = (REPO / "tools" / "maps" / f"{STEM[key]}.gatesounds.json").read_text(encoding="utf-8")
            self.assertNotIn("arena_prison", text, key)
        self.assertEqual((len(sidecar(ICEBERG)["rows"]), len(sidecar(AUTOSERVICE)["rows"])), (6, 4))
        self.assertEqual(len(sidecar_of("yard")["rows"]), 3)

    def test_the_clips_live_in_no_key_source_file_of_any_map(self):
        files = G.key_source_files()                                         # the base names of every map's sampled streams, Prison's own included
        self.assertNotIn("sharedassets205.resource", files)
        self.assertNotIn("sharedassets205.assets", files)
        for clip in self.doc["clips"]:
            self.assertNotIn(Path(clip["resource"]["file"]).name, files)
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"][PRISON]
        self.assertEqual(sorted({Path(f).name for entry in table for f in entry["files"]}),
                         ["sharedassets100.assets.resS", "sharedassets102.assets.resS", "sharedassets103.assets.resS", "sharedassets98.assets.resS"])
        self.assertNotIn(205, {entry["index"] for entry in table})                                       # the Sound scene is no key-source scene of Prison


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealPrisonRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ARENA / "level205").is_file() or not (ARENA / "level103").is_file():
            raise unittest.SkipTest("Arena has no Prison levels")
        cls.version = G.doors.arena_version(ARENA)
        cls.mixers = G.MixerBook(ARENA)

    def test_the_tracked_sidecar_is_what_the_installed_arena_gives(self):
        doc = G.extract_rows(PRISON, ARENA, self.version, self.mixers)
        tracked = (REPO / "tools" / "maps" / "prison.gatesounds.json").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(as_read_from(G.render_rows_sidecar(doc), self.version, tracked), tracked)

    def test_the_sound_scene_holds_three_players_and_the_numbers_are_the_survey_ones(self):
        scene = G.doors.ArenaScene(ARENA, 205)
        emitters = G.read_emitters(scene, 205)
        self.assertEqual(len(emitters), 3)
        by_path = {e.path.removeprefix("ARENA_SOUND_GATES/"): e.player for e in emitters}
        self.assertEqual(sorted(by_path), ["GATE_CS", "GATE_TER", "GATE_TER (1)"])
        for player in by_path.values():
            self.assertEqual(player["pitch"], 1.0)
            self.assertEqual(player["mixer"][1], 0)                                                       # no mixer group named
        self.assertAlmostEqual(by_path["GATE_CS"]["volume"], 0.9, places=5)
        self.assertAlmostEqual(by_path["GATE_TER (1)"]["volume"], 0.95, places=5)

    def test_the_default_join_rules_are_enough(self):
        doc = G.extract_rows(PRISON, ARENA, self.version, self.mixers)
        self.assertEqual(sorted(r["match_distance"] for r in doc["rows"]), [0.058, 0.529])


@unittest.skipUnless(HAVE_PRISON_PACKAGE, "work/extract/gate-sounds/arena_prison is not extracted (tools/extract/extract_gate_sounds.py clips --map arena_prison)")
class PrisonPackageTests(unittest.TestCase):
    """Prison's ignored package as the extractor left it: manifest, WAVs, seam tables, the key-source rule over EVERY map (skips without it)."""

    FRAMES = 147662                                                      # 3.3483 s at 44.1 kHz, as decoded (no pitch bake)
    PICKS_AT_HALF = {PRISON_NORTH_CLIP: (0.999, 1.001), PRISON_SOUTH_CLIP: (0.803, 1.197)}    # removal and where the end event lands at SpawnGateDriveScale 0.5
    SEAMS_OK = {PRISON_NORTH_CLIP: (10, 11), PRISON_SOUTH_CLIP: (9, 11)}

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE / PRISON / G.MANIFEST_NAME).read_text(encoding="utf-8"))

    def test_manifest_rows_are_the_tracked_rows_and_every_wav_is_intact(self):
        manifest = self.manifest
        self.assertEqual((manifest["schema_version"], manifest["map_key"]), (1, PRISON))
        self.assertEqual(manifest["rows"], sidecar_of("prison")["rows"])
        self.assertEqual(manifest["mixer"], sidecar_of("prison")["mixer"])
        self.assertEqual(sorted(p.name for p in (PACKAGE / PRISON).iterdir()), sorted([G.MANIFEST_NAME] + [c["file"] for c in manifest["clips"]]))
        self.assertEqual({c["id"] for c in manifest["clips"]}, {PRISON_NORTH_CLIP, PRISON_SOUTH_CLIP})
        for clip in manifest["clips"]:
            with self.subTest(clip=clip["id"]):
                blob = (PACKAGE / PRISON / clip["file"]).read_bytes()
                self.assertEqual((clip["bytes"], clip["sha256"]), (len(blob), hashlib.sha256(blob).hexdigest()))
                self.assertEqual((clip["channels"], clip["sampleRate"], clip["frames"]), (2, 44100, self.FRAMES))
                self.assertEqual(len(blob), 44 + 4 * clip["frames"])
                self.assertEqual((clip["pitch_baked"], clip["baked_pitch"]), (False, 1.0))
                self.assertEqual(set(clip["source"]), {"asset", "path_id", "format", "resource"})

    def test_seam_tables_are_consistent_and_the_runtime_picks_are_the_reviewed_ones(self):
        for clip in self.manifest["clips"]:
            fit = clip["fit"]
            with self.subTest(clip=clip["id"]):
                self.assertEqual(fit["mode"], "body_cut")
                self.assertEqual((fit["xfade_s"], fit["xfade_f"], fit["event_s"], fit["body_f"]), (0.06, 2646, 2.0, [22050, 79380]))
                self.assertEqual((sum(1 for s in fit["seams"] if s["ok"]), len(fit["seams"])), self.SEAMS_OK[clip["id"]])
                lo, hi = fit["body_f"]
                for seam in fit["seams"]:
                    self.assertAlmostEqual((seam["c1f"] - seam["c0f"]) / 44100, seam["remove_s"], delta=0.001)
                    self.assertGreaterEqual(seam["c0f"] - fit["xfade_f"], lo)
                    self.assertLessEqual(seam["c1f"], hi + int(0.005 * 44100))
                half = [s for s in fit["seams"] if s["ok"] and s["remove_s"] <= 0.5 * fit["event_s"] + 1e-9]
                pick = max(half, key=lambda s: s["remove_s"])
                removal, lands = self.PICKS_AT_HALF[clip["id"]]
                self.assertEqual(pick["remove_s"], removal)
                self.assertAlmostEqual(fit["event_s"] - pick["remove_s"], lands, places=3)
        # the end step lands 1.0 s after the north gate's halved drive (1.05 s) and 1.2 s after the south gate's (1.0 s): the south clip's 1.0 s seam is not ok
        # (its removal grid has ok seams at 0.803 and 1.004 only; 1.004 exceeds the 1.0 s the half scale allows)
        late = {c["id"]: round(self.PICKS_AT_HALF[c["id"]][1] - 0.5 * c["fit"]["event_s"], 3) for c in self.manifest["clips"]}
        self.assertEqual(late, {PRISON_NORTH_CLIP: 0.001, PRISON_SOUTH_CLIP: 0.197})

    def test_no_shipped_sample_run_occurs_in_a_key_source_file_of_any_map(self):
        if not (ARENA / "level205").is_file():
            self.skipTest("Arena is not installed")
        table = json.loads(G.KEY_SOURCES.read_text(encoding="utf-8"))["maps"]
        files = sorted({ARENA / Path(f).name for entries in table.values() for entry in entries for f in entry["files"]})
        present = [f for f in files if f.is_file()]
        self.assertEqual(len(present), len(files), [f.name for f in files if not f.is_file()])    # every sampled stream of the nine maps is there
        for clip in self.manifest["clips"]:
            self.assertNotIn(Path(clip["source"]["resource"]["file"]).name, {f.name for f in files})
            pcm = wav_pcm(PACKAGE / PRISON / clip["file"])
            for path in present:
                with self.subTest(clip=clip["id"], file=path.name):
                    self.assertFalse(contains_pcm(path, pcm), f"{clip['id']} occurs in {path.name}")

    @unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
    def test_every_shipped_clip_is_the_decode_of_arenas_clip(self):
        decode = G.arena_decoder(ARENA)
        for entry in sidecar_of("prison")["clips"]:
            with self.subTest(clip=entry["id"]):
                wav, metadata = decode(entry)
                shipped = (PACKAGE / PRISON / (entry["id"] + ".wav")).read_bytes()
                self.assertEqual(metadata["m_Name"], entry["id"])
                self.assertEqual(metadata["m_Resource"]["m_Source"], entry["resource"]["file"])
                self.assertEqual(shipped, wav)                                                            # authored pitch 1.0: shipped as decoded


if __name__ == "__main__":
    unittest.main()
