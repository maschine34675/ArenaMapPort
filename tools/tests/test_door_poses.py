"""Arena's gate animations as end poses (docs/progress/door-poses.md): tools/extract/extract_door_poses.py and its sidecar.

The decoder tests build synthetic Mecanim clips and synthetic DotAnimator objects in memory (no game data). The sidecar
tests read only the tracked tools/maps/{bowl,equator,bay5}.doors.json and the C# registry through
validate_map_descriptors.py. One real-data class re-extracts the sidecars from the installed Arena and skips without Arena
or UnityPy.
"""
import contextlib
import copy
import io
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
import extract_door_poses as E  # noqa: E402
import validate_map_descriptors as VD  # noqa: E402

SIDECAR = REPO / "tools" / "maps" / "bowl.doors.json"
BOWL = REPO / "tools" / "maps" / "bowl.json"
PACKAGE = REPO / "work" / "extract" / "bowl-native-v2"
ARENA_DATA = E.DEFAULT_DATA
HAVE_ARENA = (ARENA_DATA / "level48").is_file() and (ARENA_DATA / "sharedassets48.assets").is_file()
NEG_INF = -3.4028234663852886e+38   # the first "key" every streamed curve carries
E_KEYS = ("barrier", "part", "node", "clip", "source", "seconds", "ease", "curve", "at", "closed", "open")


def streamed_blob(frames):
    """Pack frames [(time, [(curve, a, b, c, d), ...]), ...] the way a StreamedClip stores them, plus the +inf end frame."""
    out = b""
    for time, keys in frames + [(math.inf, [])]:
        out += struct.pack("<fI", time, len(keys))
        for key in keys:
            out += struct.pack("<I4f", *key)
    return out


def clip_typetree(name, stop, bindings, streamed=(), n_streamed=0, dense=None, constants=()):
    """An AnimationClip typetree with the fields build_clip reads. bindings: [(path_hash, kind, type_id)]."""
    dense = dense or {"m_FrameCount": 0, "m_CurveCount": 0, "m_SampleRate": 60.0, "m_BeginTime": 0.0, "m_SampleArray": []}
    return {
        "m_Name": name,
        "m_MuscleClip": {
            "m_StopTime": stop,
            "m_Clip": {"data": {
                "m_StreamedClip": {"data": list(struct.unpack("<%dI" % (len(streamed_blob(list(streamed))) // 4),
                                                              streamed_blob(list(streamed)))), "curveCount": n_streamed},
                "m_DenseClip": dense,
                "m_ConstantClip": {"data": list(constants)},
            }},
        },
        "m_ClipBindingConstant": {"genericBindings": [
            {"path": h, "attribute": kind, "typeID": type_id, "customType": 0, "isPPtrCurve": False}
            for h, kind, type_id in bindings]},
    }


class PathHashTests(unittest.TestCase):
    def test_crc32_of_the_utf8_path_names_the_nodes_of_arenas_gates(self):
        # Hashes read from the clips of level48's sharedassets (numbers only), resolved to the node names beneath the Animator.
        for path, expected in (("Gates_Army_door_01", 1174491159), ("Gates_Army_door_02", 3741843885),
                               ("Bowl_Gates_Respawn_01_Gate", 4194129352), ("BTR_82_wheel_L_01", 171395748),
                               ("BTR_82_wheel_R_04", 3399196295),
                               ("Bowl_Respawn_Ambulance_Body/Bowl_Respawn_Ambulance_Body_Back_Door_R", 44582716)):
            with self.subTest(path=path):
                self.assertEqual(E.crc32_path(path), expected)

    def test_the_empty_path_is_the_animators_own_object(self):
        self.assertEqual(E.crc32_path(""), 0)

    def test_the_hash_is_case_and_separator_sensitive(self):
        self.assertNotEqual(E.crc32_path("gates_army_door_01"), E.crc32_path("Gates_Army_door_01"))
        self.assertNotEqual(E.crc32_path("A/B"), E.crc32_path("A\\B"))


class OpenClipRuleTests(unittest.TestCase):
    def test_the_open_clip_is_the_one_not_ending_in_closed(self):
        self.assertEqual(E.pick_open_clip(["BTR_82_Respawn_Animation", "BTR_82_Respawn_Animation_closed"]), "BTR_82_Respawn_Animation")
        self.assertEqual(E.pick_open_clip(["Closed", "Opened"]), "Opened")
        self.assertEqual(E.pick_open_clip(["Bowl_Gates_Respawn_01_Animation"]), "Bowl_Gates_Respawn_01_Animation")
        self.assertEqual(E.pick_open_clip(["Gates_Army_02_Animation_CLOSED", "Gates_Army_02_Animation"]), "Gates_Army_02_Animation")

    def test_zero_or_several_candidates_stop_the_tool(self):
        with self.assertRaises(E.DoorPoseError):
            E.pick_open_clip(["Door_closed", "Gate_Closed"])
        with self.assertRaises(E.DoorPoseError):
            E.pick_open_clip(["Open_A", "Open_B", "Rest_closed"])
        with self.assertRaises(E.DoorPoseError):
            E.pick_open_clip([])

    def test_a_gate_path_splits_at_the_longest_opened_barrier(self):
        barriers = ["DOORS_SPAWN_B", "WAREHOUSE_DOORS (1)/Gate (3)", "WAREHOUSE_DOORS (1)"]
        self.assertEqual(E.split_gate_path("DOORS_SPAWN_B/Gates_Army_01/Gates_Army", barriers),
                         ("DOORS_SPAWN_B", "Gates_Army_01", "Gates_Army"))
        self.assertEqual(E.split_gate_path("DOORS_SPAWN_B/Bowl_Respawn_Ambulance_Animated Group/Bowl_Respawn_Ambulance_Animated", barriers),
                         ("DOORS_SPAWN_B", "Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated"))
        self.assertEqual(E.split_gate_path("WAREHOUSE_DOORS (1)/Gate (3)/Leaf/Hinge", barriers),
                         ("WAREHOUSE_DOORS (1)/Gate (3)", "Leaf", "Hinge"))
        self.assertEqual(E.split_gate_path("DOORS_SPAWN_B/BTR", barriers), ("DOORS_SPAWN_B", "BTR", ""))
        self.assertIsNone(E.split_gate_path("DOORS_SPAWN_B", barriers))          # the barrier root itself
        self.assertIsNone(E.split_gate_path("DOORS_SPAWN_BX/Leaf", barriers))    # a prefix is not a barrier
        self.assertIsNone(E.split_gate_path("Elsewhere/Leaf", barriers))


class StreamedClipDecoderTests(unittest.TestCase):
    def test_frames_keep_their_keys_and_drop_the_terminating_infinity(self):
        blob = streamed_blob([(NEG_INF, [(0, 0.0, 0.0, 0.0, 5.0)]),
                              (0.0, [(0, 1.0, 2.0, 3.0, 5.0), (1, 0.0, 0.0, 0.0, -2.0)]),
                              (2.5, [(0, 0.0, 0.0, 0.0, 9.0)])])
        frames = E.decode_streamed(blob)
        self.assertEqual([round(t, 3) for t, _ in frames if t > -1e30], [0.0, 2.5])
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[1][1], [(0, 1.0, 2.0, 3.0, 5.0), (1, 0.0, 0.0, 0.0, -2.0)])

    def test_words_and_bytes_decode_alike(self):
        blob = streamed_blob([(0.0, [(2, 0.0, 0.0, 0.0, 1.5)])])
        words = list(struct.unpack("<%dI" % (len(blob) // 4), blob))
        self.assertEqual(E.decode_streamed(words), E.decode_streamed(blob))

    def test_a_truncated_blob_is_refused(self):
        blob = streamed_blob([(0.0, [(0, 0.0, 0.0, 0.0, 1.0)])])
        with self.assertRaises(E.DoorPoseError):
            E.decode_streamed(blob[:16])   # cut inside the first key

    def test_a_cubic_key_evaluates_after_its_time_and_the_last_key_holds(self):
        # v(dt) = a*dt^3 + b*dt^2 + c*dt + d after the key; the d of a key is the value AT the key.
        curve = E.Curve(keys=[(NEG_INF, 0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 2.0, 1.0), (2.0, 0.0, 0.0, 0.0, 5.0)])
        self.assertEqual(curve.start(), 1.0)
        self.assertEqual(curve.end(), 5.0)
        self.assertAlmostEqual(curve.at(1.0), 3.0)      # 1 + 2 * 1
        self.assertAlmostEqual(curve.at(2.0), 5.0)
        self.assertAlmostEqual(curve.at(99.0), 5.0)     # holds after the last key
        self.assertAlmostEqual(curve.at(-1.0), 1.0)     # before the first real key: the start value
        cubic = E.Curve(keys=[(0.0, 1.0, 1.0, 1.0, 1.0)])
        self.assertAlmostEqual(cubic.at(2.0), 8 + 4 + 2 + 1)

    def test_an_infinite_slope_key_is_a_step(self):
        step = E.Curve(keys=[(0.0, math.inf, math.inf, math.inf, 2.0), (1.0, 0.0, 0.0, 0.0, 7.0)])
        self.assertEqual(step.at(0.5), 2.0)
        self.assertEqual(step.at(1.0), 7.0)

    def test_a_dense_curve_interpolates_its_samples(self):
        dense = E.Curve(samples=[0.0, 10.0, 20.0], rate=2.0, begin=0.0)
        self.assertEqual(dense.start(), 0.0)
        self.assertEqual(dense.end(), 20.0)
        self.assertAlmostEqual(dense.at(0.25), 5.0)
        self.assertAlmostEqual(dense.at(5.0), 20.0)


class BuildClipTests(unittest.TestCase):
    def test_streamed_dense_and_constant_curves_follow_the_binding_order(self):
        # binding 0: position, 3 curves; binding 1: euler, 3 curves; binding 2: scale, 3 curves.
        frames = [(NEG_INF, [(0, 0, 0, 0, 1.0), (1, 0, 0, 0, 2.0), (2, 0, 0, 0, 3.0)]),
                  (0.0, [(0, 0, 0, 0, 1.0), (1, 0, 0, 0, 2.0), (2, 0, 0, 0, 3.0)]),
                  (4.0, [(0, 0, 0, 0, 11.0), (1, 0, 0, 0, 12.0), (2, 0, 0, 0, 13.0)])]
        dense = {"m_FrameCount": 3, "m_CurveCount": 3, "m_SampleRate": 1.0, "m_BeginTime": 0.0,
                 "m_SampleArray": [0, 0, 0, 5, 6, 7, 20, 30, 40]}
        tt = clip_typetree("Open", 4.0, [(0, E.BIND_POSITION, 4), (7, E.BIND_EULER, 4), (9, E.BIND_SCALE, 4)],
                           streamed=frames, n_streamed=3, dense=dense, constants=[1.0, 1.0, 1.0])
        # the three bindings span 9 curves but only 3 + 3 + 3 are stored: streamed 0-2, dense 3-5, constant 6-8
        clip = E.build_clip(tt)
        self.assertEqual(clip.name, "Open")
        self.assertEqual(clip.stop, 4.0)
        by_kind = {c.kind: c for c in clip.channels}
        self.assertEqual(by_kind[E.BIND_POSITION].values_end, [11.0, 12.0, 13.0])
        self.assertEqual(by_kind[E.BIND_POSITION].values_start, [1.0, 2.0, 3.0])
        self.assertEqual(by_kind[E.BIND_EULER].values_end, [20.0, 30.0, 40.0])
        self.assertEqual(by_kind[E.BIND_SCALE].values_end, [1.0, 1.0, 1.0])
        self.assertEqual(by_kind[E.BIND_EULER].path_hash, 7)

    def test_a_quaternion_binding_takes_four_curves(self):
        frames = [(0.0, [(i, 0, 0, 0, v) for i, v in enumerate((0.0, 0.0, 0.0, 1.0))])]
        clip = E.build_clip(clip_typetree("Rot", 1.0, [(1, E.BIND_ROTATION, 4)], streamed=frames, n_streamed=4))
        self.assertEqual(clip.channels[0].values_end, [0.0, 0.0, 0.0, 1.0])

    def test_bindings_that_do_not_cover_the_stored_curves_are_refused(self):
        frames = [(0.0, [(0, 0, 0, 0, 1.0), (1, 0, 0, 0, 1.0), (2, 0, 0, 0, 1.0)])]
        with self.assertRaises(E.DoorPoseError):
            E.build_clip(clip_typetree("Bad", 1.0, [(0, E.BIND_POSITION, 4)], streamed=frames, n_streamed=3, constants=[0.0]))

    def test_a_missing_curve_is_refused(self):
        with self.assertRaises(E.DoorPoseError):
            E.build_clip(clip_typetree("Bad", 1.0, [(0, E.BIND_POSITION, 4)], streamed=[], n_streamed=0))

    def test_non_transform_bindings_are_counted_not_decoded(self):
        frames = [(0.0, [(0, 0, 0, 0, 1.0)])]
        tt = clip_typetree("Float", 1.0, [(0, 123456, 114)], streamed=frames, n_streamed=1)
        clip = E.build_clip(tt)
        self.assertEqual(clip.channels, [])
        self.assertEqual(clip.unsupported, 1)

    def test_a_streamed_key_past_the_curve_count_is_refused(self):
        with self.assertRaises(E.DoorPoseError):
            E.build_clip(clip_typetree("Bad", 1.0, [(0, E.BIND_POSITION, 4)],
                                       streamed=[(0.0, [(5, 0, 0, 0, 1.0)])], n_streamed=3))


class CsharpLiteralTests(unittest.TestCase):
    POSE = {"barrier": "B", "part": "P", "node": "", "clip": "C", "seconds": 8.3,
            "closed": {"position": [0.0, -0.035, 51.182], "euler": [-90.0, 0.0, 83.511]},
            "open": {"position": [4.773, 0.0, 0.0], "euler": [-90.3, 266.474, -182.962]}}

    def test_one_pose_is_three_lines_of_float_literals(self):
        self.assertEqual(E.render_csharp([self.POSE], indent="  ").split("\n"), [
            '  new ArenaDoorPose("B", "P", "", "C", 8.3f,',
            '      new[] { 0.0f, -0.035f, 51.182f }, new[] { -90.0f, 0.0f, 83.511f },',
            '      new[] { 4.773f, 0.0f, 0.0f }, new[] { -90.3f, 266.474f, -182.962f }),'])

    def test_a_number_without_a_plain_spelling_is_refused(self):
        with self.assertRaises(E.DoorPoseError):
            E.csharp_float(1e-7)


class KeyResidualTests(unittest.TestCase):
    """key_residual: the decode self-check (each key's cubic must reach the next key's value)."""

    @staticmethod
    def clip(keys):
        return E.Clip("c", 2.0, [E.Channel(1, E.BIND_POSITION, [E.Curve(keys=keys), E.Curve(constant=0.0), E.Curve(samples=[0.0, 1.0], rate=1.0)])])

    def test_a_consistent_curve_passes(self):
        # span 1: v = 2 dt from 0 s to 1 s, which reaches 2.0; span 2: v = dt^3 - dt^2 + 2, which is 2.0 again at 2 s
        keys = [(NEG_INF, 0, 0, 0, 0.0), (0.0, 0.0, 0.0, 2.0, 0.0), (1.0, 1.0, -1.0, 0.0, 2.0), (2.0, 0.0, 0.0, 0.0, 2.0)]
        spans, worst, bad = E.key_residual(self.clip(keys))
        self.assertEqual((spans, bad), (2, 0))
        self.assertLess(worst, 1e-9)

    def test_a_wrong_value_or_coefficient_is_caught(self):
        keys = [(NEG_INF, 0, 0, 0, 0.0), (0.0, 0.0, 0.0, 2.0, 0.0), (1.0, 0.0, 0.0, 0.0, 5.0)]
        spans, worst, bad = E.key_residual(self.clip(keys))
        self.assertEqual((spans, bad), (1, 1))
        self.assertAlmostEqual(worst, 3.0)

    def test_stepped_keys_are_skipped(self):
        keys = [(0.0, math.inf, math.inf, math.inf, 1.0), (1.0, 0.0, 0.0, 0.0, 9.0)]
        self.assertEqual(E.key_residual(self.clip(keys)), (0, 0.0, 0))


class RotationHelperTests(unittest.TestCase):
    SCENE_BTR = (-0.5275, 0.4709, 0.4709, 0.5275)    # DOORS_SPAWN_A/BTR_82_closed, local rotation (xyzw), 4 decimals

    def test_unitys_euler_matches_the_btr_scene_rotation(self):
        # the clip's raw closed euler (-90, 0, 83.511) and the scene quaternion are the same rotation
        self.assertLess(E.quat_angle(E.euler_to_quat((-90.0, 0.0, 83.511)), self.SCENE_BTR), 0.05)
        # the same heading written (270, 83.5, 0), what the quaternion alone converts to at the gimbal lock
        self.assertLess(E.quat_angle(E.euler_to_quat((270.0, 83.511, 0.0)), self.SCENE_BTR), 0.05)
        euler = E.quat_to_euler(self.SCENE_BTR)
        self.assertAlmostEqual(euler[0], 270.0, delta=0.1)
        self.assertLess(E.quat_angle(E.euler_to_quat(euler), self.SCENE_BTR), 0.05)

    def test_euler_round_trip_away_from_the_gimbal_lock(self):
        for euler in ((10.0, 20.0, 30.0), (-45.0, 170.0, -100.0), (0.0, 3.0, 0.0), (80.0, 200.0, 5.0), (0.0, 0.0, 142.922)):
            with self.subTest(euler=euler):
                back = E.quat_to_euler(E.euler_to_quat(euler))
                self.assertLess(E.quat_angle(E.euler_to_quat(back), E.euler_to_quat(euler)), 1e-3)
                for a, b in zip(back, euler):
                    self.assertAlmostEqual((a - b + 180.0) % 360.0 - 180.0, 0.0, places=3)

    def test_the_angle_between_rotations_ignores_the_quaternion_sign(self):
        q = E.euler_to_quat((10.0, 20.0, 30.0))
        self.assertAlmostEqual(E.quat_angle(q, tuple(-v for v in q)), 0.0, places=3)
        self.assertAlmostEqual(E.quat_angle(E.euler_to_quat((0, 0, 0)), E.euler_to_quat((0, 90, 0))), 90.0, places=3)

    def test_branch_helpers(self):
        self.assertAlmostEqual(E.unwrap_near(350.0, 10.0), -10.0)
        self.assertAlmostEqual(E.unwrap_near(-170.0, 170.0), 190.0)
        self.assertAlmostEqual(E.centered(270.0), -90.0)
        self.assertAlmostEqual(E.centered(180.0), 180.0)
        self.assertEqual(E.tidy([-0.0001, 1.23456, 266.4744]), [0.0, 1.235, 266.474])
        self.assertFalse(math.copysign(1.0, E.tidy([-0.0001])[0]) < 0)    # no negative zero in the sidecar

    def test_a_quaternion_channel_that_spins_several_turns_keeps_its_turns(self):
        # a wheel turning 800 degrees about local y, sampled densely: the end euler is 800, not 800 mod 360
        samples = 81
        angles = [800.0 * i / (samples - 1) for i in range(samples)]
        quats = [E.euler_to_quat((0.0, a, 0.0)) for a in angles]
        curves = [E.Curve(samples=[q[axis] for q in quats], rate=float(samples - 1), begin=0.0) for axis in range(4)]
        channel = E.Channel(1, E.BIND_ROTATION, curves)
        end = E.continuous_euler(channel, 1.0, [0.0, 0.0, 0.0])
        self.assertAlmostEqual(end[1], 800.0, delta=1.0)
        self.assertAlmostEqual(end[0], 0.0, delta=0.5)
        self.assertAlmostEqual(end[2], 0.0, delta=0.5)


class SolveNodeTests(unittest.TestCase):
    def channels(self, kinds):
        out = {}
        for kind, (start, end) in kinds.items():
            keys = [[(NEG_INF, 0, 0, 0, s), (0.0, 0, 0, 0, s), (2.0, 0, 0, 0, e)] for s, e in zip(start, end)]
            out[kind] = E.Channel(1, kind, [E.Curve(keys=k) for k in keys])
        return out

    def test_a_moved_euler_node_keeps_the_raw_open_value_and_the_scene_closed_pose(self):
        scene_q = E.euler_to_quat((0.0, 0.0, 0.0))
        ch = self.channels({E.BIND_EULER: ((0.0, 0.0, 0.369), (0.0, 0.0, 142.922))})
        # kind keys are ints, build with positional dict
        solved, issues, scale_changed = E.solve_node((1.95, 0.0, 1.1), scene_q, (1, 1, 1), ch, {}, "door", 2.0)
        self.assertTrue(solved["moved"])
        self.assertEqual(tidy3(solved["open_euler"]), [0.0, 0.0, 142.922])
        # the scene says 0, the clip's first key 0.369 degrees: the closed pose is the scene's, a warning-free offset
        self.assertEqual(tidy3(solved["closed_euler"]), [0.0, 0.0, 0.0])
        self.assertEqual(issues, [])
        self.assertFalse(scale_changed)
        self.assertEqual(solved["closed_position"], [1.95, 0.0, 1.1])
        self.assertEqual(solved["open_position"], [1.95, 0.0, 1.1])

    def test_a_node_that_ends_where_it_started_is_not_a_move(self):
        ch = self.channels({E.BIND_POSITION: ((1.0, 2.0, 3.0), (1.004, 2.0, 3.0))})
        solved, _, _ = E.solve_node((1.0, 2.0, 3.0), (0, 0, 0, 1), (1, 1, 1), ch, {}, "n", 2.0)
        self.assertFalse(solved["moved"])
        ch = self.channels({E.BIND_POSITION: ((1.0, 2.0, 3.0), (1.02, 2.0, 3.0))})
        solved, _, _ = E.solve_node((1.0, 2.0, 3.0), (0, 0, 0, 1), (1, 1, 1), ch, {}, "n", 2.0)
        self.assertTrue(solved["moved"])

    def test_a_raw_spin_by_whole_turns_counts_as_a_move(self):
        ch = self.channels({E.BIND_EULER: ((0.0, 3.0, 0.0), (-720.0, 3.0, 0.0))})
        scene_q = E.euler_to_quat((0.0, 3.0, 0.0))
        solved, _, _ = E.solve_node((0, 0, 0), scene_q, (1, 1, 1), ch, {}, "wheel", 2.0)
        self.assertTrue(solved["moved"])
        self.assertEqual(tidy3(solved["open_euler"]), [-720.0, 3.0, 0.0])
        self.assertLess(solved["rot_delta"], 1e-3)

    def test_the_closed_clip_and_the_scene_are_cross_checked(self):
        ch = self.channels({E.BIND_POSITION: ((0.0, 0.0, 0.0), (5.0, 0.0, 0.0))})
        closed = self.channels({E.BIND_POSITION: ((0.03, 0.0, 0.0), (0.03, 0.0, 0.0))})
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), ch, closed, "wheel", 2.0)
        self.assertEqual([level for level, _ in issues], ["warn"])           # 3 cm: beyond 2 cm, inside the hard 10 cm
        closed = self.channels({E.BIND_POSITION: ((0.5, 0.0, 0.0), (0.5, 0.0, 0.0))})
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), ch, closed, "wheel", 2.0)
        self.assertEqual([level for level, _ in issues], ["error"])          # a wrong hash or frame convention

    def test_a_closed_rotation_that_disagrees_with_the_scene_is_an_error(self):
        ch = self.channels({E.BIND_EULER: ((0.0, 0.0, 30.0), (0.0, 0.0, 90.0))})
        _, issues, _ = E.solve_node((0, 0, 0), (0, 0, 0, 1), (1, 1, 1), ch, {}, "door", 2.0)
        self.assertEqual([level for level, _ in issues], ["error"])

    def test_a_scale_change_is_reported_not_carried(self):
        ch = self.channels({E.BIND_SCALE: ((1.0, 1.0, 1.0), (1.0, 1.0, 0.0))})
        _, _, scale_changed = E.solve_node((0, 0, 0), (0, 0, 0, 1), (1, 1, 1), ch, {}, "n", 2.0)
        self.assertTrue(scale_changed)

    def test_motion_window_brackets_the_movement(self):
        curve = E.Curve(keys=[(NEG_INF, 0, 0, 0, 0.0), (0.0, 0, 0, 0, 0.0), (1.0, 0, 0, 0, 0.0), (2.0, 0, 0, 0, 10.0), (4.0, 0, 0, 0, 10.0)])
        # key 1.0 -> 2.0: value stays 0 (zero slopes) until key 2 steps to 10 (the value AT a key holds after it)
        start, end = E.motion_window([E.Channel(1, E.BIND_POSITION, [curve, E.Curve(constant=0.0), E.Curve(constant=0.0)])], 4.0)
        self.assertLessEqual(start, end + 1e-6)
        self.assertGreaterEqual(start, 0.9)
        self.assertLessEqual(end, 2.1)


def tidy3(values):
    return [round(v, 3) + 0.0 for v in values]


class SidecarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(SIDECAR.read_text(encoding="utf-8"))
        cls.bowl = json.loads(BOWL.read_text(encoding="utf-8"))
        cls.poses = cls.doc["poses"]

    def pose(self, part, node=""):
        found = [p for p in self.poses if p["part"] == part and p["node"] == node]
        self.assertEqual(len(found), 1, (part, node))
        return found[0]

    def test_header(self):
        self.assertEqual(self.doc["schema_version"], 2)
        self.assertEqual(self.doc["key"], "arena_bowl")
        self.assertEqual(self.doc["source"]["scene"], "Arena_Bowl_TeamFight_DesignStuff")
        self.assertEqual(self.doc["source"]["level"], 48)
        self.assertEqual(self.doc["source"]["assets"], "sharedassets48.assets")
        self.assertIn(self.doc["source"]["scene"], self.bowl["all_scene_names"])
        self.assertTrue(self.doc["_comment"].startswith("Generated by tools/extract/extract_door_poses.py"))

    def test_every_pose_is_a_well_formed_move_below_an_opened_barrier(self):
        seen = set()
        for p in self.poses:
            with self.subTest(pose=p["part"] + "/" + p["node"]):
                self.assertEqual(set(p), set(E_KEYS))
                self.assertIn(p["barrier"], self.bowl["opened_barriers"])
                self.assertEqual((p["source"], p["ease"], p["curve"], p["at"]), ("clip", "smoothstep", None, None))
                self.assertNotIn("frame", p["part"].lower())     # a frame part is never switched off, never animated here
                self.assertGreater(p["seconds"], 0)
                for state in ("closed", "open"):
                    for field in ("position", "euler"):
                        self.assertEqual(len(p[state][field]), 3)
                        self.assertTrue(all(math.isfinite(v) for v in p[state][field]))
                ident = (p["barrier"], p["part"], p["node"])
                self.assertNotIn(ident, seen)
                seen.add(ident)
                moved = (math.dist(p["closed"]["position"], p["open"]["position"]) > 0.01
                         or max(abs(a - b) for a, b in zip(p["closed"]["euler"], p["open"]["euler"])) > 1.0)
                self.assertTrue(moved, "a pose in the sidecar must differ from its closed pose by 1 cm or 1 degree")

    def test_the_decoded_table(self):
        counts = {}
        for p in self.poses:
            counts[p["part"]] = counts.get(p["part"], 0) + 1
        self.assertEqual(counts, {"BTR_82_closed": 9, "Bowl_Gates_Respawn_01": 1,
                                  "Bowl_Respawn_Ambulance_Animated Group": 7, "Gates_Army_01": 2})
        btr = self.pose("BTR_82_closed")
        self.assertEqual((btr["barrier"], btr["clip"], btr["seconds"]), ("DOORS_SPAWN_A", "BTR_82_Respawn_Animation", 7.683))
        self.assertEqual(btr["closed"], {"position": [51.182, -0.035, -21.498], "euler": [-90.0, 0.0, 83.511]})
        self.assertEqual(btr["open"], {"position": [45.61, -0.04, -22.14], "euler": [-90.3, 266.474, -182.962]})
        gate = self.pose("Bowl_Gates_Respawn_01", "Bowl_Gates_Respawn_01_Gate")
        self.assertEqual(gate["seconds"], 13.5)
        self.assertEqual(gate["closed"]["position"][1], 1.99)
        self.assertEqual(gate["open"]["position"][1], -1.833)
        door1 = self.pose("Gates_Army_01", "Gates_Army/Gates_Army_door_01")
        door2 = self.pose("Gates_Army_01", "Gates_Army/Gates_Army_door_02")
        self.assertEqual((door1["open"]["euler"][2], door2["open"]["euler"][2]), (142.922, -161.335))
        self.assertEqual((door1["seconds"], door1["barrier"]), (10.0, "DOORS_SPAWN_B"))
        ambulance = self.pose("Bowl_Respawn_Ambulance_Animated Group", "Bowl_Respawn_Ambulance_Animated")
        self.assertEqual(ambulance["seconds"], 8.3)
        self.assertEqual(ambulance["open"]["position"], [4.773, 0.0, 0.0])
        self.assertEqual(ambulance["closed"]["position"], [0.0, 0.0, 0.0])

    def test_the_btr_body_keeps_its_heading(self):
        # the open euler is a different triple of the same heading: the BTR reverses 5.6 m, it does not turn
        btr = self.pose("BTR_82_closed")
        closed_q = E.euler_to_quat(btr["closed"]["euler"])
        open_q = E.euler_to_quat(btr["open"]["euler"])
        self.assertLess(E.quat_angle(closed_q, open_q), 1.0)
        self.assertAlmostEqual(math.dist(btr["closed"]["position"], btr["open"]["position"]), 5.61, delta=0.05)

    def test_the_sidecar_and_the_registry_agree(self):
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")
        entries = VD.registry_entries(text)
        self.assertEqual(VD.door_pose_errors(self.bowl, SIDECAR, entries["Bowl"].get("DoorPoses")), [])
        iceberg = json.loads((REPO / "tools" / "maps" / "iceberg.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.door_pose_errors(iceberg, REPO / "tools" / "maps" / "iceberg.doors.json", entries["Iceberg"].get("DoorPoses")), [])
        autoservice = json.loads((REPO / "tools" / "maps" / "autoservice.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.door_pose_errors(autoservice, REPO / "tools" / "maps" / "autoservice.doors.json", entries["AutoService"].get("DoorPoses")), [])
        yard = json.loads((REPO / "tools" / "maps" / "yard.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.door_pose_errors(yard, REPO / "tools" / "maps" / "yard.doors.json", entries["Yard"].get("DoorPoses")), [])   # Yard, since item 10 part 2 (registered since item 15)
        prison = json.loads((REPO / "tools" / "maps" / "prison.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.door_pose_errors(prison, REPO / "tools" / "maps" / "prison.doors.json", entries["Prison"].get("DoorPoses")), [])   # Prison, since PLAN-PRISON item 10 (promoted with release 1.0.0; Catalog only until the promotion)
        railway = json.loads((REPO / "tools" / "maps" / "railwaystation.json").read_text(encoding="utf-8"))
        self.assertEqual(VD.door_pose_errors(railway, REPO / "tools" / "maps" / "railwaystation.doors.json", entries["RailwayStation"].get("DoorPoses")), [])   # Railway Station, since PLAN-RAILWAYSTATION item 9 (promoted with release 1.0.0; Catalog only until the promotion)
        for name, entry in entries.items():
            if name not in ("Bowl", "Equator", "Bay5", "AirPit", "Iceberg", "AutoService", "Yard", "Prison", "RailwayStation"):     # the six released maps, Yard, Prison and Railway Station; the spike maps carry none
                self.assertIsNone(entry.get("DoorPoses"), name)

    def test_the_registry_carries_exactly_the_generated_csharp(self):
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")   # text mode: CRLF reads as LF
        self.assertIn(E.render_csharp(self.poses), text)

    def test_the_validator_run_passes(self):
        done = subprocess.run([sys.executable, str(REPO / "tools" / "validate" / "validate_map_descriptors.py")],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.startswith("OK"), done.stdout)


class MirrorValidatorTests(unittest.TestCase):
    """validate_map_descriptors.door_pose_errors catches every way the two copies can drift."""

    @classmethod
    def setUpClass(cls):
        cls.bowl = json.loads(BOWL.read_text(encoding="utf-8"))
        cls.doc = json.loads(SIDECAR.read_text(encoding="utf-8"))
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")
        cls.registry = VD.registry_entries(text)["Bowl"]["DoorPoses"]

    def errors(self, doc, registry=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bowl.doors.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            return VD.door_pose_errors(self.bowl, path, self.registry if registry is None else registry)

    def test_clean(self):
        self.assertEqual(self.errors(self.doc), [])

    def test_a_rowless_opened_barrier_may_not_contain_or_sit_inside_a_posed_barrier(self):
        """Second integration review of Iceberg: the bake drops only the moved parts of a barrier that has rows and everything below a rowless
        path, so Iceberg's first group-level form (DOORS/GATES_A) would have resealed nothing and dropped the unposed rails, and a path
        inside a posed unit is a second rule for part of it. The released maps list neither."""
        iceberg = json.loads((REPO / "tools" / "maps" / "iceberg.json").read_text(encoding="utf-8"))
        doors = REPO / "tools" / "maps" / "iceberg.doors.json"
        registry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["Iceberg"]["DoorPoses"]
        self.assertEqual(VD.door_pose_errors(iceberg, doors, registry), [])
        unit = "DOORS/GATES_A/sanatorium_resp_gate"
        grouped = dict(iceberg, opened_barriers=["DOORS/GATES_A"] + [b for b in iceberg["opened_barriers"] if b != unit])
        found = VD.door_pose_errors(grouped, doors, registry)
        self.assertTrue(any("'DOORS/GATES_A' has no rows but contains the posed barrier" in e and unit in e for e in found), found)
        inside = dict(iceberg, opened_barriers=iceberg["opened_barriers"] + [unit + "/sanatorium_resp_gate_A"])
        found = VD.door_pose_errors(inside, doors, registry)
        self.assertTrue(any("sits inside the posed barrier" in e and unit in e for e in found), found)

    def test_a_changed_number_is_reported_with_the_pose(self):
        doc = copy.deepcopy(self.doc)
        doc["poses"][0]["open"]["position"][0] += 0.001
        errors = self.errors(doc)
        self.assertEqual(len(errors), 1)
        self.assertIn("BTR_82_closed", errors[0])
        self.assertIn("open", errors[0])

    def test_a_changed_clip_name_seconds_or_node_is_reported(self):
        for field, value in (("clip", "Other"), ("seconds", 9.0), ("node", "BTR_82_wheel_L_09"), ("part", "Elsewhere")):
            with self.subTest(field=field):
                doc = copy.deepcopy(self.doc)
                doc["poses"][1][field] = value
                self.assertTrue(self.errors(doc), field)

    def test_a_missing_or_extra_or_reordered_pose_is_reported(self):
        doc = copy.deepcopy(self.doc)
        doc["poses"].pop()
        self.assertTrue(any("poses, the registry" in e for e in self.errors(doc)))
        doc = copy.deepcopy(self.doc)
        doc["poses"][0], doc["poses"][1] = doc["poses"][1], doc["poses"][0]
        self.assertTrue(self.errors(doc))
        self.assertTrue(any("poses, the registry" in e for e in self.errors(self.doc, registry=self.registry[:-1])))

    def test_schema_violations_are_reported(self):
        def mutated(change):
            doc = copy.deepcopy(self.doc)
            change(doc)
            return self.errors(doc)

        self.assertTrue(mutated(lambda d: d.update(schema_version=1)))      # schema 1 (Bowl until 2026-10-23) is gone
        self.assertTrue(mutated(lambda d: d.update(key="arena_other")))
        self.assertTrue(mutated(lambda d: d["source"].update(scene="Arena_Nowhere")))
        self.assertTrue(mutated(lambda d: d["poses"][0].update(barrier="NOT_A_BARRIER")))
        self.assertTrue(mutated(lambda d: d["poses"][0].update(seconds=0)))
        self.assertTrue(mutated(lambda d: d["poses"][0]["closed"].update(position=[1.0, 2.0])))
        self.assertTrue(mutated(lambda d: d["poses"][0]["open"].update(euler=[0.0, float("nan"), 0.0])))
        self.assertTrue(mutated(lambda d: d["poses"][0].update(extra=1)))
        self.assertTrue(mutated(lambda d: d["poses"].append(copy.deepcopy(d["poses"][0]))))
        self.assertTrue(mutated(lambda d: d.update(poses=[])))

    def test_a_registry_without_the_sidecar_and_the_reverse_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "bowl.doors.json"
            self.assertTrue(VD.door_pose_errors(self.bowl, missing, self.registry))
            self.assertEqual(VD.door_pose_errors(self.bowl, missing, []), [])
            self.assertEqual(VD.door_pose_errors(self.bowl, missing, None), [])
        self.assertTrue(self.errors(self.doc, registry=[]))

    def test_the_csharp_literal_parses_into_a_sidecar_pose(self):
        literal = ('new ArenaDoorPose("DOORS_SPAWN_A", "Part", "", "Clip", 7.683f, new[] { 1.0f, -2.5f, 3.0f }, '
                   'new[] { -90.0f, 0.0f, 83.511f }, new[] { 4.0f, 5.0f, 6.0f }, new[] { 0.0f, 1.0f, 2.0f })')
        self.assertEqual(VD.parse_door_pose_literal(literal), {
            "barrier": "DOORS_SPAWN_A", "part": "Part", "node": "", "clip": "Clip", "source": "clip", "seconds": 7.683,
            "ease": "smoothstep", "curve": None, "at": None,
            "closed": {"position": [1.0, -2.5, 3.0], "euler": [-90.0, 0.0, 83.511]},
            "open": {"position": [4.0, 5.0, 6.0], "euler": [0.0, 1.0, 2.0]}})
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            VD.parse_door_pose_literal('new ArenaDoorPose("A", "B", "", "C", 1.0f)')

    def test_the_thirteen_argument_literal_carries_source_ease_curve_and_at(self):
        literal = ('new ArenaDoorPose("G", "P", "N", "DotAnimator", 7.0f, new[] { 1.0f, 2.0f, 3.0f }, new[] { 0.0f, 0.0f, 3.8f }, '
                   'new[] { 1.0f, 2.0f, 3.0f }, new[] { 0.0f, 0.0f, 162.432f }, "dotanimator", "curve", '
                   'new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.8f, 0.9f, 0.9f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 50.5f, -3.9f, 7.5f })')
        parsed = VD.parse_door_pose_literal(literal)
        self.assertEqual((parsed["source"], parsed["ease"], parsed["at"]), ("dotanimator", "curve", [50.5, -3.9, 7.5]))
        self.assertEqual(parsed["curve"], [[0.0, 0.0, 2.0, 2.0], [0.4, 0.8, 0.9, 0.9], [1.0, 1.0, 0.0, 0.0]])
        none = VD.parse_door_pose_literal(literal.replace('"curve",', '"linear", null,').replace(
            'new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.8f, 0.9f, 0.9f, 1.0f, 1.0f, 0.0f, 0.0f }, new[] { 50.5f, -3.9f, 7.5f })',
            'null)'))
        self.assertEqual((none["ease"], none["curve"], none["at"]), ("linear", None, None))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            VD.parse_door_pose_literal(literal.replace("1.0f, 1.0f, 0.0f, 0.0f }", "1.0f, 1.0f, 0.0f }"))   # 11 curve numbers
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            VD.parse_door_pose_literal(literal.replace('"dotanimator", ', ''))                            # 12 arguments


# ---------------------------------------------------------------------------------------------------------------
# DotAnimator (Equator and Bay5, 2026-10-23): the decoder on synthetic bytes, the pose rules on a hand-made hierarchy
# ---------------------------------------------------------------------------------------------------------------

DEPOT_CURVE = [(0.0, 0.0, 2.0, 2.0), (0.4, 0.8, 0.886, 0.886), (1.0, 1.0, 0.0, 0.0)]


def dot_element(target, kind=1, seconds=5.0, ease=16, vector=(2.0, 0.0, 0.0), keys=(), unknown=0.0, wrap=(2, 2, 4), file_id=0, active=0):
    """`active` is payload word 8: the active state a kind-3 (switch) element sets (a move / rotate leaves it 0)."""
    return {"target": target, "kind": kind, "seconds": seconds, "ease": ease, "vector": vector, "keys": list(keys),
            "unknown": unknown, "wrap": wrap, "file_id": file_id, "active": active}


def dot_blob(elements, name="", game_object=100, script=(1, 4154), flag=0, header=(0, 1, 0)):
    """The raw data of a DotAnimator MonoBehaviour: the 32-byte head, the name, 5 header words, then per element 53 words plus
    7 per curve key (the layout of the module doc)."""
    encoded = name.encode("utf-8")
    out = struct.pack("<iqiiqi", 0, game_object, 1, script[0], script[1], len(encoded)) + encoded
    out += b"\0" * (-len(out) % 4)
    out += struct.pack("<5i", *header, flag, len(elements))
    for e in elements:
        out += struct.pack("<iq", e["file_id"], e["target"])
        out += struct.pack("<ff7i", e["unknown"], e["seconds"], e["kind"], 0, e["ease"], 0, 1, -1, len(e["keys"]))
        for t, v, slope_in, slope_out in e["keys"]:
            out += struct.pack("<ffffiff", t, v, slope_in, slope_out, 0, 0.0, 0.0)
        out += struct.pack("<3i", *e["wrap"])
        # the 38-word payload: word 0, the target vector (words 1-3), words 4-7, the switch state (word 8), words 9-37
        out += struct.pack("<i3f", 0, *e["vector"]) + b"\0" * (4 * 4) + struct.pack("<i", e["active"]) + b"\0" * (29 * 4)
    return out


class DotAnimatorDecoderTests(unittest.TestCase):
    def test_elements_with_and_without_curve_keys_decode_at_their_own_stride(self):
        blob = dot_blob([dot_element(11, 1, 5.0, 16, (2.0, 0.5, -1.0), unknown=-2.0),
                         dot_element(12, 2, 7.0, 37, (0.0, 0.0, -141.759), DEPOT_CURVE, unknown=-1.0),
                         dot_element(13, 3, 0.0, 17, (1.0, 0.0, 0.0))], name="", game_object=4242, script=(1, 4154), flag=1)
        animator = E.decode_dot_animator(blob)
        self.assertEqual((animator.game_object, animator.script, animator.header), (4242, (1, 4154), (0, 1, 0, 1)))
        self.assertEqual(len(animator.elements), 3)
        move, rotate, switch = animator.elements
        self.assertEqual((move.target_file, move.target_path, move.kind, move.ease, len(move.keys)), (0, 11, 1, 16, 0))
        self.assertEqual((move.seconds, move.unknown), (5.0, -2.0))
        self.assertEqual(tuple(round(v, 4) for v in move.target), (2.0, 0.5, -1.0))
        self.assertEqual((rotate.target_path, rotate.kind, rotate.ease, rotate.seconds), (12, 2, 37, 7.0))
        self.assertEqual([tuple(round(v, 3) for v in k[:4]) for k in rotate.keys], [tuple(k) for k in DEPOT_CURVE])
        self.assertTrue(all(k[4] == 0 for k in rotate.keys))                       # unweighted tangents
        self.assertAlmostEqual(rotate.target[2], -141.759, places=3)
        self.assertEqual((switch.kind, switch.ease), (3, 17))
        self.assertEqual(len(move.payload), 38)

    def test_an_empty_and_a_long_name_are_skipped_with_4_byte_alignment(self):
        for name in ("", "G", "Gate", "Gate_Door", "Gate_Door_01"):
            with self.subTest(name=name):
                animator = E.decode_dot_animator(dot_blob([dot_element(11)], name=name))
                self.assertEqual(animator.name, name)
                self.assertEqual(animator.elements[0].target_path, 11)

    def test_the_object_size_is_20_plus_212_per_element_plus_28_per_key(self):
        head = len(dot_blob([]))
        self.assertEqual(len(dot_blob([dot_element(1)])) - head, 212)
        self.assertEqual(len(dot_blob([dot_element(1, 2, 7.0, 37, (0, 0, 1.0), DEPOT_CURVE)])) - head, 212 + 3 * 28)
        self.assertEqual(len(dot_blob([dot_element(1)] * 2)) - head, 424)

    def test_a_decode_that_does_not_end_at_the_object_length_is_refused(self):
        blob = dot_blob([dot_element(11)])
        for bad in (blob + b"\0\0\0\0", blob[:-4], blob[:-8]):
            with self.assertRaises(E.DoorPoseError):
                E.decode_dot_animator(bad)
        with self.assertRaises(E.DoorPoseError):
            E.decode_dot_animator(blob + b"\0")                  # not a whole number of words

    def test_a_wrong_header_wrap_kind_or_number_is_refused(self):
        cases = {
            "header": dot_blob([dot_element(11)], header=(1, 1, 0)),
            "wrap": dot_blob([dot_element(11, wrap=(2, 2, 3))]),
            "kind": dot_blob([dot_element(11, kind=7)]),
            "nan": dot_blob([dot_element(11, vector=(float("nan"), 0.0, 0.0))]),
            "inf duration": dot_blob([dot_element(11, seconds=float("inf"))]),
            "zero duration": dot_blob([dot_element(11, seconds=0.0)]),
            "negative duration": dot_blob([dot_element(11, kind=2, seconds=-1.0)]),
        }
        for label, blob in cases.items():
            with self.subTest(label), self.assertRaises(E.DoorPoseError):
                E.decode_dot_animator(blob)

    def test_a_switch_element_may_have_no_duration(self):
        self.assertEqual(E.decode_dot_animator(dot_blob([dot_element(11, kind=3, seconds=0.0)])).elements[0].kind, 3)

    def test_a_switch_reads_the_state_it_sets_from_payload_word_8(self):
        animator = E.decode_dot_animator(dot_blob([dot_element(11, 3, 0.0, 17, (1.0, 1.0, 1.0), active=1),
                                                   dot_element(12, 3, 0.0, 17, (1.0, 1.0, 1.0), active=0),
                                                   dot_element(13, 1, 5.0, 16, (2.0, 0.0, 0.0), active=1)]))
        on, off, move = animator.elements
        self.assertEqual((on.active, off.active, move.active), (True, False, None))         # a move / rotate has no state
        self.assertEqual((on.payload[E.DOT_SWITCH_WORD], off.payload[E.DOT_SWITCH_WORD]), (1, 0))
        self.assertEqual(tuple(round(v, 4) for v in on.target), (1.0, 1.0, 1.0))             # words 1-3 stay the vector

    def test_a_switch_with_another_state_word_or_a_negative_duration_is_refused(self):
        for label, blob in (("state 2", dot_blob([dot_element(11, 3, 0.0, 17, active=2)])),
                            ("state -1", dot_blob([dot_element(11, 3, 0.0, 17, active=-1)])),
                            ("negative duration", dot_blob([dot_element(11, 3, -1.0, 17, active=1)]))):
            with self.subTest(label), self.assertRaises(E.DoorPoseError):
                E.decode_dot_animator(blob)
        E.decode_dot_animator(dot_blob([dot_element(11, 1, 5.0, 16, active=7)]))             # word 8 of a move is not read

    def test_an_absurd_count_or_a_cut_off_element_is_refused(self):
        good = dot_blob([dot_element(11)])
        head = len(dot_blob([]))
        with self.assertRaises(E.DoorPoseError):
            E.decode_dot_animator(good[:head - 4] + struct.pack("<i", 9999) + good[head:])      # count 9999
        with self.assertRaises(E.DoorPoseError):
            E.decode_dot_animator(good[:head - 20 + 4 * 8])                                      # inside the header
        with self.assertRaises(E.DoorPoseError):
            E.decode_dot_animator(good[:head + 40])                                              # inside the element
        with self.assertRaises(E.DoorPoseError):
            E.decode_dot_animator(b"\0" * 20)                                                    # shorter than a MonoBehaviour head

    def test_the_head_parser_reads_the_game_object_and_script_pointers(self):
        gf, gp, enabled, sf, sp, name, off = E.parse_mono_head(dot_blob([], name="Abc", game_object=77, script=(3, 99)))
        self.assertEqual((gf, gp, enabled, sf, sp, name, off), (0, 77, 1, 3, 99, "Abc", 36))
        with self.assertRaises(E.DoorPoseError):
            E.parse_mono_head(struct.pack("<iqiiqi", 0, 1, 1, 0, 2, 1000) + b"abc")           # the name runs past the object


class EaseMappingTests(unittest.TestCase):
    def test_dotween_ease_numbers_map_to_the_sidecar_names(self):
        self.assertEqual([E.dot_ease_name(n) for n in (1, 16, 27, 37)], ["linear", "inOutQuint", "outBack", "curve"])

    def test_every_other_ease_number_stops_the_tool(self):
        for number in (0, 2, 3, 17, 18, 26, 28, 36, 38, -1):
            with self.subTest(number=number), self.assertRaises(E.DoorPoseError):
                E.dot_ease_name(number)

    def test_every_ease_is_exact_at_the_ends_and_monotone(self):
        curve = E.curve_from_keys([(t, v, i, o, 0, 0.0, 0.0) for t, v, i, o in DEPOT_CURVE])
        for ease in E.EASES:
            with self.subTest(ease=ease):
                f = lambda k: E.ease_fraction(ease, curve, k)
                self.assertAlmostEqual(f(0.0), 0.0, places=9)
                self.assertAlmostEqual(f(1.0), 1.0, places=9)
                self.assertEqual((f(-3.0), f(7.0)), (0.0, 1.0))                      # clamped outside the duration
                values = [f(i / 200) for i in range(201)]
                if ease == E.EASE_OUT_BACK:                                          # overshoots on purpose: OutBackEaseTests judge its shape
                    self.assertGreater(max(values), 1.09)
                    continue
                self.assertTrue(all(b >= a - 1e-9 for a, b in zip(values, values[1:])), ease)

    def test_in_out_quint_is_dotweens_formula(self):
        f = lambda k: E.ease_fraction(E.EASE_IN_OUT_QUINT, None, k)
        self.assertAlmostEqual(f(0.5), 0.5)
        self.assertAlmostEqual(f(0.25), 0.5 * 0.5 ** 5)                                # 0.015625
        for k in (0.1, 0.3, 0.45):
            self.assertAlmostEqual(f(k) + f(1.0 - k), 1.0)                            # point symmetric about the middle
        self.assertLess(f(0.3), E.ease_fraction(E.EASE_LINEAR, None, 0.3))            # slow start
        self.assertEqual(E.ease_fraction(E.EASE_LINEAR, None, 0.3), 0.3)
        self.assertAlmostEqual(E.ease_fraction(E.EASE_SMOOTHSTEP, None, 0.5), 0.5)

    def test_the_depot_curve_does_80_percent_of_the_swing_in_the_first_40_percent(self):
        curve = E.curve_from_keys([(t, v, i, o, 0, 0.0, 0.0) for t, v, i, o in DEPOT_CURVE])
        self.assertAlmostEqual(E.hermite_value(curve, 0.4), 0.8, places=6)
        self.assertAlmostEqual(E.hermite_value(curve, 0.4 * 7.0 / 7.0) * 7.0, 5.6, places=5)
        slope = (E.hermite_value(curve, 1e-6) - E.hermite_value(curve, 0.0)) / 1e-6
        self.assertAlmostEqual(slope, 2.0, places=3)                                  # the first key's out slope
        self.assertAlmostEqual(E.hermite_value(curve, 0.9999999), 1.0, places=5)
        self.assertEqual(E.hermite_value(curve, 5.0), 1.0)                            # holds the last value

    def test_a_curve_without_keys_is_refused(self):
        with self.assertRaises(E.DoorPoseError):
            E.ease_fraction("curve", None, 0.5)
        with self.assertRaises(E.DoorPoseError):
            E.ease_fraction("bounce", None, 0.5)

    def test_curve_validation(self):
        key = lambda t, v, i=0.0, o=0.0, w=0: (t, v, i, o, w, 0.0, 0.0)
        good = E.curve_from_keys([key(0.0, 0.0, 2.0, 2.0), key(0.4, 0.8123456, 0.9, 0.9), key(1.0, 1.0)])
        self.assertEqual(good, [[0.0, 0.0, 2.0, 2.0], [0.4, 0.81235, 0.9, 0.9], [1.0, 1.0, 0.0, 0.0]])
        for label, keys in (("one key", [key(0.0, 0.0)]),
                            ("unsorted", [key(0.0, 0.0), key(0.6, 0.5), key(0.4, 0.8), key(1.0, 1.0)]),
                            ("not from 0", [key(0.1, 0.0), key(1.0, 1.0)]),
                            ("not to 1", [key(0.0, 0.0), key(0.9, 1.0)]),
                            ("value does not start at 0", [key(0.0, 0.3), key(1.0, 1.0)]),
                            ("value does not end at 1", [key(0.0, 0.0), key(1.0, 0.6)]),
                            ("weighted tangents", [key(0.0, 0.0), key(0.5, 0.5, w=1), key(1.0, 1.0)])):
            with self.subTest(label), self.assertRaises(E.DoorPoseError):
                E.curve_from_keys(keys)


class FakeObject:
    def __init__(self, raw, script):
        self._raw = raw
        self.script = script

    def get_raw_data(self):
        return self._raw


class FakeScene(E.ArenaScene):
    """ArenaScene over a hand-made hierarchy (no Arena file): the real path, descendant, world-position and activity rules,
    with DotAnimator blobs attached to nodes."""

    def __init__(self):
        self.go, self.tr, self.go2tr = {}, {}, {}
        self._paths, self._by_path, self._script_names = {}, None, {}
        self.level_name = "level0"
        self.blobs = {}
        self.clip_counts = {}          # transform id -> the clip counts of the Animators on it (absent = no Animator)
        self.parts = {}                # transform id -> the component labels of its GameObject (absent = a bare Transform)
        self._next = 1

    def add(self, name, parent=0, pos=(0.0, 0.0, 0.0), euler=(0.0, 0.0, 0.0), active=True):
        tp, go = self._next, self._next + 1000
        self._next += 1
        x, y, z, w = E.euler_to_quat(euler)
        self.tr[tp] = {"m_GameObject": {"m_PathID": go}, "m_Father": {"m_PathID": parent}, "m_Children": [],
                       "m_LocalPosition": {"x": pos[0], "y": pos[1], "z": pos[2]},
                       "m_LocalRotation": {"x": x, "y": y, "z": z, "w": w},
                       "m_LocalScale": {"x": 1.0, "y": 1.0, "z": 1.0}}
        self.go[go] = {"m_Name": name, "m_IsActive": active, "m_Component": []}
        self.go2tr[go] = tp
        if parent:
            self.tr[parent]["m_Children"].append({"m_PathID": tp})
        return tp

    def go_of(self, tp):
        return self.tr[tp]["m_GameObject"]["m_PathID"]

    def add_dot(self, tp, elements, script=E.DOT_SCRIPT, game_object=None):
        raw = dot_blob(elements, game_object=self.go_of(tp) if game_object is None else game_object)
        self.blobs.setdefault(tp, []).append(FakeObject(raw, script))

    def monobehaviours(self, tpid):
        return list(self.blobs.get(tpid, []))

    def animator_clip_counts(self, tpid):
        return list(self.clip_counts.get(tpid, []))

    def components(self, tpid):
        return list(self.parts.get(tpid, ["Transform"]))

    def mono_class(self, obj):
        return obj.script

    def export_package(self, directory, scene_name):
        """The scene as a package scenes/<name>.json (what check_package reads)."""
        objects = []
        for tp, t in self.tr.items():
            p, r = t["m_LocalPosition"], t["m_LocalRotation"]
            objects.append({"id": str(tp), "name": self.name(tp), "parent_id": str(t["m_Father"]["m_PathID"]) if t["m_Father"]["m_PathID"] else None,
                            "local_position": [p["x"], p["y"], p["z"]], "local_rotation": [r["x"], r["y"], r["z"], r["w"]],
                            "local_scale": [1.0, 1.0, 1.0], "active": self.go[t["m_GameObject"]["m_PathID"]]["m_IsActive"]})
        (Path(directory) / "scenes").mkdir(parents=True, exist_ok=True)
        (Path(directory) / "scenes" / f"{scene_name}.json").write_text(json.dumps({"objects": objects}), encoding="utf-8")


def booth_scene():
    """Two assemblies with the SAME name under one root (Equator's unnumbered Door_Sliding_Respawn), a leaf pair each."""
    sc = FakeScene()
    root = sc.add("SPAWN_DOORS")
    sc.gates = []
    for x, left_x, seconds_r in ((-4.328, 0.717, 5.0), (4.535, 0.709, 7.0)):
        gate = sc.add("Door", root, pos=(x, 0.048, 40.02), euler=(270.0, 0.0, 0.0))
        left = sc.add("Leaf_L", gate, pos=(left_x, 0.0, 0.0))
        right = sc.add("Leaf_R", gate, pos=(-0.722, 0.0, 0.0))
        sc.add_dot(left, [dot_element(sc.go_of(left), 1, 5.0, 16, (2.0, 0.0, 0.0))])
        sc.add_dot(right, [dot_element(sc.go_of(right), 1, seconds_r, 16, (-2.0, 0.0, 0.0))])
        sc.gates.append(gate)
    return sc


BOOTH_SCAN = {"root": "SPAWN_DOORS", "depth": 2, "at": True}


class ScanDotAnimatorTests(unittest.TestCase):
    def test_a_booth_leaf_moves_to_the_absolute_local_target_not_by_it(self):
        scan = E.scan_dot_animators(booth_scene(), "S", BOOTH_SCAN)
        self.assertEqual((scan.objects, scan.elements, len(scan.poses)), (4, 4, 4))
        left = [p for p in scan.poses if p.part == "Leaf_L" and p.closed_position[0] == 0.717][0]
        self.assertEqual(left.open_position, [2.0, 0.0, 0.0])                      # 2.0, not 0.717 + 2.0
        self.assertEqual(left.closed_position, [0.717, 0.0, 0.0])
        self.assertEqual(left.open_euler, left.closed_euler)
        right = [p for p in scan.poses if p.part == "Leaf_R" and p.seconds == 7.0][0]
        self.assertEqual(right.open_position, [-2.0, 0.0, 0.0])

    def test_barrier_part_node_follow_the_depth_and_the_barrier_root_position_is_recorded(self):
        scan = E.scan_dot_animators(booth_scene(), "S", BOOTH_SCAN)
        self.assertEqual({(p.barrier, p.part, p.node) for p in scan.poses},
                         {("SPAWN_DOORS/Door", "Leaf_L", ""), ("SPAWN_DOORS/Door", "Leaf_R", "")})
        self.assertEqual(sorted(tidy3(p.at) for p in scan.poses if p.part == "Leaf_L"), [[-4.328, 0.048, 40.02], [4.535, 0.048, 40.02]])
        self.assertTrue(all(p.source == "dotanimator" and p.ease == "inOutQuint" and p.curve is None and p.clip == "DotAnimator"
                            for p in scan.poses))
        self.assertEqual({p.scene for p in scan.poses}, {"S"})

    def test_two_instances_of_one_path_are_told_apart_by_at_and_refused_without_it(self):
        poses = E.scan_dot_animators(booth_scene(), "S", BOOTH_SCAN).poses
        E.check_identities(poses)
        no_at = E.scan_dot_animators(booth_scene(), "S", dict(BOOTH_SCAN, at=False)).poses
        self.assertTrue(all(p.at is None for p in no_at))
        with self.assertRaisesRegex(E.DoorPoseError, "lacks 'at'"):
            E.check_identities(no_at)
        twin = copy.deepcopy(poses[0])
        with self.assertRaisesRegex(E.DoorPoseError, "occurs twice at"):
            E.check_identities(poses + [twin])

    def test_the_world_position_composes_the_parents_rotation_and_scale(self):
        sc = FakeScene()
        root = sc.add("R", 0, pos=(10.0, 0.0, 0.0), euler=(0.0, 90.0, 0.0))
        gate = sc.add("G", root, pos=(0.0, 0.0, 3.0))                    # 3 m along the parent's local z = world +x after the turn
        leaf = sc.add("L", gate, pos=(1.0, 0.0, 0.0))
        sc.add_dot(leaf, [dot_element(sc.go_of(leaf))])
        pose = E.scan_dot_animators(sc, "S", {"root": "R", "depth": 2, "at": True}).poses[0]
        self.assertEqual(tidy3(pose.at), [13.0, 0.0, 0.0])

    def test_a_dotanimator_on_the_barrier_root_moves_the_whole_root_with_an_empty_part(self):
        sc = FakeScene()
        wh = sc.add("WAREHOUSE (1)")
        roller = sc.add("Roller (4)", wh, pos=(-6.2269, 0.124, -21.5612), euler=(270.0, 0.0, 0.0))
        sc.add_dot(roller, [dot_element(sc.go_of(roller), 1, 4.0, 1, (-6.2269, 3.213, -21.5612))])
        pose = E.scan_dot_animators(sc, "S", {"root": "WAREHOUSE (1)", "depth": 2, "at": False}).poses[0]
        self.assertEqual((pose.barrier, pose.part, pose.node, pose.at), ("WAREHOUSE (1)/Roller (4)", "", "", None))
        self.assertEqual((pose.ease, pose.seconds, pose.curve), ("linear", 4.0, None))
        self.assertEqual(tidy3(pose.closed_position), [-6.227, 0.124, -21.561])
        self.assertAlmostEqual(pose.open_position[1], 3.213, places=5)
        self.assertEqual(tidy3(pose.closed_euler), [-90.0, 0.0, 0.0])                # 270 as (-90, 0, 0)
        self.assertEqual(pose.open_euler, pose.closed_euler)                          # a move leaves the rotation alone

    def test_a_rotation_keeps_the_position_and_takes_the_target_euler_and_the_curve(self):
        sc = FakeScene()
        old = sc.add("OLD")
        frame = sc.add("Frame", old, pos=(50.574, -3.895, 7.525))
        door = sc.add("Door_R", frame)
        leaf = sc.add("Leaf", door, pos=(-2.432, -0.115, 0.282), euler=(0.0, 0.0, 357.958))
        sc.add_dot(leaf, [dot_element(sc.go_of(leaf), 2, 7.0, 37, (0.0, 0.0, -98.974), DEPOT_CURVE)])
        pose = E.scan_dot_animators(sc, "S", {"root": "OLD", "depth": 2, "at": True}).poses[0]
        self.assertEqual((pose.barrier, pose.part, pose.node), ("OLD/Frame", "Door_R", "Leaf"))
        self.assertEqual(tidy3(pose.closed_euler), [0.0, 0.0, -2.042])
        self.assertEqual(tidy3(pose.open_euler), [0.0, 0.0, -98.974])
        self.assertEqual(pose.open_position, pose.closed_position)
        self.assertEqual((pose.ease, pose.seconds), ("curve", 7.0))
        self.assertEqual(pose.curve, [[0.0, 0.0, 2.0, 2.0], [0.4, 0.8, 0.886, 0.886], [1.0, 1.0, 0.0, 0.0]])

    def test_a_gimbal_lock_scene_rotation_is_kept_as_the_same_rotation(self):
        sc = FakeScene()
        root = sc.add("W")
        roller = sc.add("Roller (2)", root, pos=(9.8217, 0.13, -27.7051), euler=(270.0, 270.0, 0.0))
        sc.add_dot(roller, [dot_element(sc.go_of(roller), 1, 4.0, 1, (9.8217, 3.222, -27.7051))])
        pose = E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False}).poses[0]
        quat = sc.local(roller)[1]
        self.assertLess(E.quat_angle(E.euler_to_quat(pose.closed_euler), quat), 0.05)

    def test_a_node_that_moves_and_rotates_gets_one_pose(self):
        sc = FakeScene()
        root = sc.add("W")
        node = sc.add("Gate", root, pos=(0.0, 0.0, 0.0))
        sc.add_dot(node, [dot_element(sc.go_of(node), 1, 3.0, 1, (0.0, 2.0, 0.0)), dot_element(sc.go_of(node), 2, 3.0, 1, (0.0, 90.0, 0.0))])
        pose = E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False}).poses[0]
        self.assertEqual((pose.open_position, pose.open_euler), ([0.0, 2.0, 0.0], [0.0, 90.0, 0.0]))
        sc2 = FakeScene()
        r2 = sc2.add("W")
        n2 = sc2.add("Gate", r2)
        sc2.add_dot(n2, [dot_element(sc2.go_of(n2), 1, 3.0, 1, (0.0, 2.0, 0.0)), dot_element(sc2.go_of(n2), 2, 4.0, 1, (0.0, 90.0, 0.0))])
        with self.assertRaisesRegex(E.DoorPoseError, "differ in duration"):
            E.scan_dot_animators(sc2, "S", {"root": "W", "depth": 2, "at": False})
        sc3 = FakeScene()
        r3 = sc3.add("W")
        n3 = sc3.add("Gate", r3)
        sc3.add_dot(n3, [dot_element(sc3.go_of(n3), 1, 3.0, 1, (0.0, 2.0, 0.0)), dot_element(sc3.go_of(n3), 1, 3.0, 1, (0.0, 3.0, 0.0))])
        with self.assertRaisesRegex(E.DoorPoseError, "same kind"):
            E.scan_dot_animators(sc3, "S", {"root": "W", "depth": 2, "at": False})

    def test_switch_elements_inactive_objects_and_no_ops_are_skipped_with_a_note(self):
        sc = FakeScene()
        root = sc.add("W")
        lamp = sc.add("Lamp", root)
        sc.add_dot(lamp, [dot_element(sc.go_of(lamp), 3, 0.0, 17, (1.0, 0.0, 0.0))])
        twin = sc.add("Twin", root, active=False)
        twin_leaf = sc.add("Leaf", twin)
        sc.add_dot(twin_leaf, [dot_element(sc.go_of(twin_leaf), 1, 7.0, 1, (5.0, 0.0, 0.0))])
        still = sc.add("Still", root, pos=(1.0, 2.0, 3.0))
        sc.add_dot(still, [dot_element(sc.go_of(still), 1, 2.0, 1, (1.0, 2.004, 3.0))])       # moves 4 mm: not a move
        scan = E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False})
        self.assertEqual((scan.objects, scan.elements, len(scan.poses)), (3, 3, 0))
        self.assertEqual((scan.skipped_switch, scan.skipped_inactive), (1, 1))
        self.assertTrue(any("no net change" in line for line in scan.lines))

    def test_the_decode_must_belong_to_the_game_object_it_sits_on(self):
        sc = FakeScene()
        root = sc.add("W")
        gate = sc.add("Gate", root)
        sc.add_dot(gate, [dot_element(sc.go_of(gate))], game_object=999)
        with self.assertRaisesRegex(E.DoorPoseError, "names GameObject 999"):
            E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False})

    def test_targets_outside_the_scan_root_and_unknown_things_stop_the_tool(self):
        sc = FakeScene()
        root = sc.add("W")
        other = sc.add("Elsewhere")
        gate = sc.add("Gate", root)
        sc.add_dot(gate, [dot_element(sc.go_of(other))])
        with self.assertRaisesRegex(E.DoorPoseError, "outside the scan root"):
            E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False})
        sc2 = FakeScene()
        r2 = sc2.add("W")
        g2 = sc2.add("Gate", r2)
        sc2.add_dot(g2, [dot_element(123456)])
        with self.assertRaisesRegex(E.DoorPoseError, "not in this scene"):
            E.scan_dot_animators(sc2, "S", {"root": "W", "depth": 2, "at": False})
        sc3 = FakeScene()
        r3 = sc3.add("W")
        g3 = sc3.add("Gate", r3)
        sc3.add_dot(g3, [dot_element(sc3.go_of(g3), file_id=1)])
        with self.assertRaisesRegex(E.DoorPoseError, "another file"):
            E.scan_dot_animators(sc3, "S", {"root": "W", "depth": 2, "at": False})
        sc4 = FakeScene()
        r4 = sc4.add("W")
        g4 = sc4.add("Gate", r4)
        sc4.add_dot(g4, [dot_element(sc4.go_of(g4), ease=17)])
        with self.assertRaisesRegex(E.DoorPoseError, "ease 17"):
            E.scan_dot_animators(sc4, "S", {"root": "W", "depth": 2, "at": False})
        with self.assertRaisesRegex(E.DoorPoseError, "not found"):
            E.scan_dot_animators(sc4, "S", {"root": "Nowhere", "depth": 2, "at": False})
        with self.assertRaisesRegex(E.DoorPoseError, "barrier depth"):
            E.scan_dot_animators(sc4, "S", {"root": "W", "depth": 5, "at": False})

    def test_other_scripts_are_not_dotanimators(self):
        sc = FakeScene()
        root = sc.add("W")
        gate = sc.add("Gate", root)
        sc.add_dot(gate, [dot_element(sc.go_of(gate))], script="CommonAssets.Scripts.Game.Modes.Data.GateEntity")
        self.assertEqual(E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False}).objects, 0)

    def test_a_curve_beside_a_non_curve_ease_is_ignored_with_a_warning(self):
        sc = FakeScene()
        root = sc.add("W")
        gate = sc.add("Gate", root)
        sc.add_dot(gate, [dot_element(sc.go_of(gate), 1, 2.0, 1, (0.0, 2.0, 0.0), DEPOT_CURVE)])
        scan = E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False})
        self.assertIsNone(scan.poses[0].curve)
        self.assertEqual(len(scan.warnings), 1)

    def test_a_target_that_moves_all_three_axes_is_flagged_for_a_look(self):
        sc = FakeScene()
        root = sc.add("W")
        gate = sc.add("Gate", root, pos=(1.0, 1.0, 1.0))
        sc.add_dot(gate, [dot_element(sc.go_of(gate), 1, 2.0, 1, (2.0, 2.0, 2.0))])
        self.assertEqual(len(E.scan_dot_animators(sc, "S", {"root": "W", "depth": 2, "at": False}).warnings), 1)


class BorrowedGateTests(unittest.TestCase):
    @staticmethod
    def lender(ease="linear", curve=None, at=None):
        return E.NodePose("W/Lender", "", "", "DotAnimator", 4.0, [-6.2269, 0.124, -21.5615], [-90.0, 0.0, 0.0],
                          [-6.2269, 3.213, -21.5615], [-90.0, 0.0, 0.0], True, E.SOURCE_DOT, ease, curve, at, "S")

    @staticmethod
    def borrower_scene(own_dot=False):
        sc = FakeScene()
        w = sc.add("W")
        gate = sc.add("Borrower", w, pos=(-6.2269, 0.0918, -26.5106), euler=(270.0, 0.0, 0.0))
        if own_dot:
            sc.add_dot(gate, [dot_element(sc.go_of(gate))])
        return sc

    SPEC = {"barrier": "W/Borrower", "parts": [""], "lender": {"barrier": "W/Lender"}, "mode": "offset", "at": False}

    def test_offset_mode_adds_the_lenders_travel_to_the_borrowers_own_closed_pose(self):
        borrowed = E.build_borrowed(self.borrower_scene(), "S", self.SPEC, [self.lender()])
        pose = borrowed.poses[0]
        self.assertEqual((pose.source, pose.barrier, pose.part, pose.node), ("borrowed", "W/Borrower", "", ""))
        self.assertEqual((pose.seconds, pose.ease, pose.curve, pose.at), (4.0, "linear", None, None))
        self.assertEqual(tidy3(pose.closed_position), [-6.227, 0.092, -26.511])
        self.assertAlmostEqual(pose.open_position[1], 0.0918 + 3.089, places=5)
        self.assertEqual(pose.open_position[0], pose.closed_position[0])           # the lender moved only y
        self.assertEqual(pose.clip, "borrowed from W/Lender")

    def test_absolute_mode_takes_the_lenders_end_value_on_the_axes_it_moves(self):
        lender = E.NodePose("W/Lender", "Leaf", "", "DotAnimator", 5.0, [0.711, 0.0, 0.0], [0.0, 0.0, 0.0], [2.0, 0.0, 0.0],
                            [0.0, 0.0, 0.0], True, E.SOURCE_DOT, "inOutQuint", None, [1.0, 2.0, 3.0], "S")
        sc = FakeScene()
        w = sc.add("W")
        gate = sc.add("Borrower", w, pos=(10.0, 0.0, 0.0))
        sc.add("Leaf", gate, pos=(0.683, 0.5, 0.25))
        spec = {"barrier": "W/Borrower", "parts": ["Leaf"], "lender": {"barrier": "W/Lender"}, "mode": "absolute", "at": True}
        pose = E.build_borrowed(sc, "S", spec, [lender]).poses[0]
        self.assertEqual(pose.open_position, [2.0, 0.5, 0.25])                       # x = the lender's 2.0, y and z stay
        self.assertEqual((pose.ease, pose.seconds, pose.part), ("inOutQuint", 5.0, "Leaf"))
        self.assertEqual(tidy3(pose.at), [10.0, 0.0, 0.0])                           # the borrower's own root position

    def test_the_lenders_rotation_is_borrowed_too(self):
        lender = E.NodePose("W/Lender", "", "", "DotAnimator", 2.0, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0],
                            [0.0, 0.0, 90.0], True, E.SOURCE_DOT, "linear", None, None, "S")
        sc = FakeScene()
        w = sc.add("W")
        sc.add("Borrower", w, euler=(0.0, 0.0, 10.0))
        offset = E.build_borrowed(sc, "S", dict(self.SPEC), [lender]).poses[0]
        self.assertEqual(tidy3(offset.open_euler), [0.0, 0.0, 100.0])
        absolute = E.build_borrowed(sc, "S", dict(self.SPEC, mode="absolute"), [lender]).poses[0]
        self.assertEqual(tidy3(absolute.open_euler), [0.0, 0.0, 90.0])

    def test_a_gate_with_a_dotanimator_of_its_own_is_not_borrowed(self):
        with self.assertRaisesRegex(E.DoorPoseError, "own"):
            E.build_borrowed(self.borrower_scene(own_dot=True), "S", self.SPEC, [self.lender()])

    def test_missing_ambiguous_or_motionless_lenders_stop_the_tool(self):
        sc = self.borrower_scene()
        with self.assertRaisesRegex(E.DoorPoseError, "found 0 time"):
            E.build_borrowed(sc, "S", self.SPEC, [])
        with self.assertRaisesRegex(E.DoorPoseError, "found 2 time"):
            E.build_borrowed(sc, "S", self.SPEC, [self.lender(), self.lender()])
        still = self.lender()
        still.open_position = list(still.closed_position)
        with self.assertRaisesRegex(E.DoorPoseError, "moves nothing"):
            E.build_borrowed(sc, "S", self.SPEC, [still])
        with self.assertRaisesRegex(E.DoorPoseError, "found 0 time"):
            E.build_borrowed(sc, "S", dict(self.SPEC, barrier="W/Nobody"), [self.lender()])
        with self.assertRaisesRegex(E.DoorPoseError, "part 'Leaf'"):
            E.build_borrowed(sc, "S", dict(self.SPEC, parts=["Leaf"]), [self.lender()])

    def test_two_lenders_of_a_repeated_path_are_chosen_by_at(self):
        a, b = self.lender(at=[1.0, 0.0, 0.0]), self.lender(at=[9.0, 0.0, 0.0])
        b.seconds = 7.0
        spec = dict(self.SPEC, lender={"barrier": "W/Lender", "at": [9.0, 0.0, 0.0]})
        self.assertEqual(E.build_borrowed(self.borrower_scene(), "S", spec, [a, b]).poses[0].seconds, 7.0)


class PackageCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.scene = booth_scene()
        self.scene.export_package(self.tmp.name, "S")
        self.poses = E.scan_dot_animators(self.scene, "S", BOOTH_SCAN).poses

    def test_the_poses_of_a_matching_package_pass_and_repeated_paths_are_told_apart_by_at(self):
        self.assertEqual(E.check_package(Path(self.tmp.name), "S", self.poses), [])

    def test_a_pose_without_at_on_a_repeated_path_finds_two_roots(self):
        pose = copy.deepcopy(self.poses[0])
        pose.at = None
        problems = E.check_package(Path(self.tmp.name), "S", [pose])
        self.assertEqual(len(problems), 1)
        self.assertIn("found 2 time", problems[0])

    def test_a_pose_at_the_wrong_place_or_with_a_changed_closed_pose_is_reported(self):
        elsewhere = copy.deepcopy(self.poses[0])
        elsewhere.at = [50.0, 0.0, 0.0]
        self.assertIn("found 0 time", E.check_package(Path(self.tmp.name), "S", [elsewhere])[0])
        moved = copy.deepcopy(self.poses[0])
        moved.closed_position = [moved.closed_position[0] + 0.01, 0.0, 0.0]
        self.assertTrue(any("local position" in p for p in E.check_package(Path(self.tmp.name), "S", [moved])))
        turned = copy.deepcopy(self.poses[0])
        turned.closed_euler = [0.0, 0.0, 5.0]
        self.assertTrue(any("local rotation" in p for p in E.check_package(Path(self.tmp.name), "S", [turned])))

    def test_a_missing_part_or_scene_is_reported(self):
        ghost = copy.deepcopy(self.poses[0])
        ghost.part = "Leaf_X"
        self.assertTrue(any("Leaf_X" in p for p in E.check_package(Path(self.tmp.name), "S", [ghost])))
        unscened = copy.deepcopy(self.poses)
        for p in unscened:
            p.scene = ""                                                      # no scene of its own: the caller's scene name is used
        with self.assertRaises(E.DoorPoseError):
            E.check_package(Path(self.tmp.name), "Missing", unscened)

    def test_a_pose_of_another_scene_is_looked_up_in_that_scene(self):
        other = FakeScene()
        r = other.add("Respawn_2")
        other.add("Door", r, pos=(-3.753, 0.048, -45.87))
        other.export_package(self.tmp.name, "Other")
        pose = E.NodePose("Respawn_2/Door", "", "", "borrowed from X", 5.0, [-3.753, 0.048, -45.87], [0.0, 0.0, 0.0],
                          [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], True, E.SOURCE_BORROWED, "linear", None, [-3.753, 0.048, -45.87], "Other")
        self.assertEqual(E.check_package(Path(self.tmp.name), "S", [pose]), [])


class SchemaTwoRenderTests(unittest.TestCase):
    DOT = {"barrier": "G", "part": "P", "node": "N", "clip": "DotAnimator", "source": "dotanimator", "seconds": 7.0,
           "ease": "curve", "curve": [[0.0, 0.0, 2.0, 2.0], [0.4, 0.8, 0.886, 0.886], [1.0, 1.0, 0.0, 0.0]], "at": [50.574, -3.895, 7.525],
           "closed": {"position": [2.377, -0.112, 0.282], "euler": [0.0, 0.0, 3.8]},
           "open": {"position": [2.377, -0.112, 0.282], "euler": [0.0, 0.0, 162.432]}}

    def test_a_pose_with_extras_is_four_lines_with_source_ease_curve_and_at(self):
        self.assertEqual(E.render_csharp([self.DOT], indent="  ").split("\n"), [
            '  new ArenaDoorPose("G", "P", "N", "DotAnimator", 7.0f,',
            '      new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 3.8f },',
            '      new[] { 2.377f, -0.112f, 0.282f }, new[] { 0.0f, 0.0f, 162.432f },',
            '      "dotanimator", "curve", new[] { 0.0f, 0.0f, 2.0f, 2.0f, 0.4f, 0.8f, 0.886f, 0.886f, 1.0f, 1.0f, 0.0f, 0.0f }, '
            'new[] { 50.574f, -3.895f, 7.525f }),'])

    def test_null_curve_and_at_are_spelled_null_and_a_default_pose_stays_three_lines(self):
        linear = dict(self.DOT, ease="linear", curve=None, at=None)
        self.assertTrue(E.render_csharp([linear], indent="").endswith('"dotanimator", "linear", null, null),'))
        clip = dict(self.DOT, source="clip", ease="smoothstep", curve=None, at=None)
        self.assertTrue(E.has_default_extras(clip))
        self.assertFalse(E.has_default_extras(self.DOT))
        self.assertFalse(E.has_default_extras(dict(clip, at=[0.0, 0.0, 0.0])))
        self.assertEqual(len(E.render_csharp([clip]).split("\n")), 3)

    def test_the_rendered_literal_parses_back_to_the_sidecar_pose(self):
        for pose in (self.DOT, dict(self.DOT, ease="linear", curve=None, at=None), dict(self.DOT, source="clip", ease="smoothstep", curve=None, at=None)):
            text = E.render_csharp([pose], indent="").replace("\n", " ")
            self.assertEqual(VD.parse_door_pose_literal(text.rstrip(",")), pose)

    def test_sidecar_pose_orders_the_keys_and_rounds(self):
        node = E.NodePose("B", "P", "", "DotAnimator", 5.0, [0.71149, 0.0, -0.0], [0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 0.0, 0.0],
                          True, E.SOURCE_DOT, "inOutQuint", None, [-4.3281, 0.0481, 40.0199])
        row = E.sidecar_pose(node)
        self.assertEqual(tuple(row), E_KEYS)
        self.assertEqual((row["at"], row["closed"]["position"], row["curve"]), ([-4.328, 0.048, 40.02], [0.711, 0.0, 0.0], None))
        self.assertFalse(math.copysign(1.0, row["closed"]["position"][2]) < 0)


# ---------------------------------------------------------------------------------------------------------------
# AirPit (2026-10-24): switch rows (the passport lamps), repeated part names (the passport leaves), the static-pose borrow
# (the bus doors). Synthetic hierarchies; the real data is in AirPitSidecarTests and RealArenaDotAnimatorTests.
# ---------------------------------------------------------------------------------------------------------------

PASSPORT_SCAN = {"root": "PASSPORT", "depth": 1, "at": False, "switches": True}


def passport_scene(gap=0.0):
    """A barrier that IS the scan root (depth 1): three leaves, two of them named alike at different closed positions, and
    the lamp parts RED (RedFog starts active, switches off) and GREEN (GreenFog starts inactive, switches on). `gap` moves
    the second 'Door (1)' that far from the first along x (default: 4.964 m)."""
    sc = FakeScene()
    root = sc.add("PASSPORT", pos=(-16.1, 3.9, 63.2))
    x_second = -0.481 + gap if gap else 4.483
    for name, x, z, target in (("Door (1)", -0.481, 3.099, 90.0), ("Door (1)", x_second, 3.099, 90.0), ("Door (2)", 9.446, 5.938, -90.0)):
        leaf = sc.add(name, root, pos=(x, -3.23, z), euler=(270.0, 0.0, 0.0))
        sc.add_dot(leaf, [dot_element(sc.go_of(leaf), 2, 1.7, 16, (-90.0, target, 0.0))])
    red = sc.add("RED", root)
    red_fog = sc.add("RedFog", red)
    green = sc.add("GREEN", root)
    green_fog = sc.add("GreenFog", green, active=False)
    sc.add_dot(red, [dot_element(sc.go_of(red_fog), 3, 0.0, 17, (1.0, 1.0, 1.0), active=0)])
    sc.add_dot(green, [dot_element(sc.go_of(green_fog), 3, 0.0, 17, (1.0, 1.0, 1.0), active=1)])
    return sc


class PassportScanTests(unittest.TestCase):
    def test_leaves_that_share_a_name_get_one_row_each_told_apart_by_the_closed_position(self):
        scan = E.scan_dot_animators(passport_scene(), "S", PASSPORT_SCAN)
        self.assertEqual((scan.objects, scan.elements, len(scan.poses), scan.switches), (5, 5, 5, 2))
        leaves = [p for p in scan.poses if p.switch is None]
        self.assertEqual(sorted((p.part, tuple(tidy3(p.closed_position))) for p in leaves),
                         [("Door (1)", (-0.481, -3.23, 3.099)), ("Door (1)", (4.483, -3.23, 3.099)), ("Door (2)", (9.446, -3.23, 5.938))])
        self.assertTrue(all((p.barrier, p.node, p.at, round(p.seconds, 3), p.ease, p.source) == ("PASSPORT", "", None, 1.7, "inOutQuint", "dotanimator")
                            for p in leaves))              # the duration word is a float32: 1.7000000476837158, rounded in the sidecar
        by_x = {round(p.closed_position[0], 3): p for p in leaves}
        self.assertEqual(by_x[-0.481].open_euler, [-90.0, 90.0, 0.0])
        self.assertEqual(by_x[9.446].open_euler, [-90.0, -90.0, 0.0])
        self.assertEqual(by_x[-0.481].open_position, by_x[-0.481].closed_position)       # a turn, not a slide
        E.check_identities(scan.poses)                                                    # the closed positions tell the rows apart

    def test_two_rows_of_one_name_closer_than_five_centimetres_cannot_be_told_apart(self):
        near = E.scan_dot_animators(passport_scene(gap=0.03), "S", PASSPORT_SCAN).poses
        with self.assertRaisesRegex(E.DoorPoseError, "lacks 'at'"):
            E.check_identities(near)
        far = E.scan_dot_animators(passport_scene(gap=0.06), "S", PASSPORT_SCAN).poses
        E.check_identities(far)

    def test_a_repeated_name_still_needs_at_when_only_one_row_has_it(self):
        poses = E.scan_dot_animators(passport_scene(), "S", PASSPORT_SCAN).poses
        leaves = [p for p in poses if p.switch is None and p.part == "Door (1)"]
        leaves[0].at = [1.0, 2.0, 3.0]
        with self.assertRaisesRegex(E.DoorPoseError, "lacks 'at'"):
            E.check_identities(poses)

    def test_lamp_switches_become_rows_with_the_scene_state_as_closed_and_the_payload_bool_as_open(self):
        scan = E.scan_dot_animators(passport_scene(), "S", PASSPORT_SCAN)
        switches = {(p.part, p.node): p for p in scan.poses if p.switch is not None}
        self.assertEqual(sorted(switches), [("GREEN", "GreenFog"), ("RED", "RedFog")])
        red, green = switches[("RED", "RedFog")], switches[("GREEN", "GreenFog")]
        self.assertEqual((red.switch, green.switch), ((True, False), (False, True)))
        for p in (red, green):
            self.assertEqual((p.barrier, p.source, p.clip, p.ease, p.curve, p.at, p.seconds), ("PASSPORT", "dotanimator", "DotAnimator", "linear", None, None, 0.0))
            self.assertEqual((p.open_position, p.open_euler), (p.closed_position, p.closed_euler))     # nothing moves
        row = E.sidecar_pose(red)
        self.assertEqual(row["switch"], {"closed": True, "open": False})
        self.assertEqual(list(row)[-1], "switch")
        self.assertEqual(row["seconds"], 0.0)
        for p in scan.poses:                                                               # a transform row never carries the key
            self.assertEqual("switch" in E.sidecar_pose(p), p.switch is not None)
        self.assertEqual(tuple(E.sidecar_pose(next(p for p in scan.poses if p.switch is None))), E_KEYS)

    def test_a_switch_that_does_not_flip_its_node_is_dropped_with_a_note(self):
        sc = passport_scene()
        fog = [tp for tp in sc.tr if sc.name(tp) == "RedFog"][0]
        red = [tp for tp in sc.tr if sc.name(tp) == "RED"][0]
        sc.blobs[red] = []
        sc.add_dot(red, [dot_element(sc.go_of(fog), 3, 0.0, 17, (1.0, 1.0, 1.0), active=1)])      # RedFog starts active and "switches on"
        scan = E.scan_dot_animators(sc, "S", PASSPORT_SCAN)
        self.assertEqual(scan.switches, 1)                                                  # only GREEN's flip remains
        self.assertTrue(any("no net change, stays active" in line and "RedFog" in line for line in scan.lines))

    def test_without_the_switches_option_the_kind_3_elements_stay_skipped(self):
        scan = E.scan_dot_animators(passport_scene(), "S", dict(PASSPORT_SCAN, switches=False))
        self.assertEqual((scan.switches, scan.skipped_switch, len(scan.poses)), (0, 2, 3))
        self.assertEqual(E.scan_dot_animators(passport_scene(), "S", {"root": "PASSPORT", "depth": 1, "at": False}).skipped_switch, 2)

    def test_a_switch_on_an_inactive_object_moves_nothing_and_is_skipped(self):
        sc = FakeScene()
        root = sc.add("P")
        lamp = sc.add("RED", root, active=False)
        fog = sc.add("RedFog", lamp)
        sc.add_dot(lamp, [dot_element(sc.go_of(fog), 3, 0.0, 17, active=0)])
        scan = E.scan_dot_animators(sc, "S", {"root": "P", "depth": 1, "at": False, "switches": True})
        self.assertEqual((len(scan.poses), scan.skipped_inactive), (0, 1))

    def test_misused_switches_stop_the_tool(self):
        sc = FakeScene()
        root = sc.add("P")
        lamp = sc.add("RED", root)
        sc.add_dot(lamp, [dot_element(sc.go_of(root), 3, 0.0, 17, active=0)])               # the barrier root itself
        with self.assertRaisesRegex(E.DoorPoseError, "root itself cannot be switched"):
            E.scan_dot_animators(sc, "S", {"root": "P", "depth": 1, "at": False, "switches": True})
        sc2 = FakeScene()
        r2 = sc2.add("P")
        l2 = sc2.add("RED", r2)
        f2 = sc2.add("RedFog", l2)
        sc2.add_dot(l2, [dot_element(sc2.go_of(f2), 3, 0.0, 17, active=0), dot_element(sc2.go_of(f2), 3, 0.0, 17, active=0)])
        with self.assertRaisesRegex(E.DoorPoseError, "several DotAnimator switch elements"):
            E.scan_dot_animators(sc2, "S", {"root": "P", "depth": 1, "at": False, "switches": True})
        sc3 = FakeScene()
        r3 = sc3.add("P")
        l3 = sc3.add("RED", r3)
        f3 = sc3.add("RedFog", l3)
        sc3.add_dot(l3, [dot_element(sc3.go_of(f3), 3, 0.0, 17, active=0), dot_element(sc3.go_of(f3), 1, 2.0, 1, (0.0, 3.0, 0.0))])
        with self.assertRaisesRegex(E.DoorPoseError, "both switched and moved"):
            E.scan_dot_animators(sc3, "S", {"root": "P", "depth": 1, "at": False, "switches": True})

    def test_a_switch_target_outside_the_scan_root_stops_the_tool(self):
        sc = FakeScene()
        root = sc.add("P")
        other = sc.add("Elsewhere")
        lamp = sc.add("RED", root)
        sc.add_dot(lamp, [dot_element(sc.go_of(other), 3, 0.0, 17, active=1)])
        with self.assertRaisesRegex(E.DoorPoseError, "outside the scan root"):
            E.scan_dot_animators(sc, "S", {"root": "P", "depth": 1, "at": False, "switches": True})

    def test_the_rows_of_a_matching_package_resolve_each_object_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            sc = passport_scene()
            sc.export_package(tmp, "S")
            poses = E.scan_dot_animators(sc, "S", PASSPORT_SCAN).poses
            self.assertEqual(E.check_package(Path(tmp), "S", poses, sc), [])

    def test_a_package_row_that_matches_no_leaf_or_the_same_leaf_twice_or_a_wrong_start_state_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            sc = passport_scene()
            sc.export_package(tmp, "S")
            poses = E.scan_dot_animators(sc, "S", PASSPORT_SCAN).poses
            leaves = [p for p in poses if p.switch is None and p.part == "Door (1)"]
            stray = copy.deepcopy(leaves[0])
            stray.closed_position = [stray.closed_position[0] + 0.5, stray.closed_position[1], stray.closed_position[2]]
            problems = E.check_package(Path(tmp), "S", [stray], sc)
            self.assertEqual(len(problems), 1)
            self.assertIn("found 0 child(ren) named 'Door (1)'", problems[0])
            twice = E.check_package(Path(tmp), "S", [leaves[0], copy.deepcopy(leaves[0])], sc)
            self.assertTrue(any("resolve to the same object" in p for p in twice), twice)
            red = next(p for p in poses if p.part == "RED")
            wrong = copy.deepcopy(red)
            wrong.switch = (False, True)
            self.assertTrue(any("starts inactive" in p for p in E.check_package(Path(tmp), "S", [wrong], sc)))


# ---------------------------------------------------------------------------------------------------------------
# Exit lamps (2026-10-25): Equator's EXIT_LIGHT_EMISSIVE and AirPit's BUS_LIGHT. A lamp group is a barrier of switch rows only; the
# trigger also switches a GLOW node beside every lamp (a direct child of the group root), which a scan with skip_part_switches
# leaves out after checking what hangs on and below it. Synthetic hierarchies; the real data is in RealAirPitTests and
# RealArenaDotAnimatorTests.
# ---------------------------------------------------------------------------------------------------------------

LAMP_SCAN = {"root": "LAMPS", "depth": 1, "at": False, "switches": True, "skip_part_switches": True}
GLOW_OK = ["Transform", "MonoBehaviour:AreaLight", "MeshFilter", "MeshRenderer(off)"]


def lamp_scene(glow_node=None, glow_child=None, lamps=2):
    """A lamp group: `lamps` lamp parts, each with two Point lights (inactive, the switched nodes) below 'Light 1', and one glow
    node per lamp beside it (inactive, a direct child of the root, with one AreaLight child) that the lamp's DotAnimator switches
    too. `glow_node` / `glow_child` replace the component labels of the glow node and of its child."""
    sc = FakeScene()
    root = sc.add("LAMPS")
    for i in range(lamps):
        lamp = sc.add(f"Lamp ({i})", root, pos=(float(i), 0.0, 0.0))
        holder = sc.add("Light 1", lamp)
        near = sc.add("Point light", holder, pos=(0.0, 0.0, 0.228), active=False)
        far = sc.add("Point light (1)", holder, pos=(0.0, -0.163, 1.307), active=False)
        glow = sc.add(f"Exit1 ({i})", root, active=False)
        child = sc.add("AreaLight", glow)
        sc.parts[glow] = list(glow_node or ["Transform"])
        sc.parts[child] = list(glow_child or GLOW_OK)
        sc.add_dot(lamp, [dot_element(sc.go_of(near), 3, 0.0, 17, active=1), dot_element(sc.go_of(far), 3, 0.0, 17, active=1),
                          dot_element(sc.go_of(glow), 3, 0.0, 17, active=1)])
    return sc


class FakeComponent:
    def __init__(self, kind, tree=None, script=""):
        self.type = types.SimpleNamespace(name=kind)
        self._tree, self.script = tree or {}, script

    def read_typetree(self):
        return self._tree

    def get_raw_data(self):
        return b""


class LampScanTests(unittest.TestCase):
    def test_each_lamp_gives_two_switch_rows_for_its_point_lights_and_the_glow_node_is_skipped_with_a_note(self):
        scan = E.scan_dot_animators(lamp_scene(), "S", LAMP_SCAN)
        self.assertEqual((scan.objects, scan.elements, len(scan.poses), scan.switches, scan.skipped_part_switch), (2, 6, 4, 4, 2))
        self.assertEqual(sorted((p.part, p.node) for p in scan.poses), [
            ("Lamp (0)", "Light 1/Point light"), ("Lamp (0)", "Light 1/Point light (1)"),
            ("Lamp (1)", "Light 1/Point light"), ("Lamp (1)", "Light 1/Point light (1)")])
        for p in scan.poses:
            self.assertEqual((p.barrier, p.switch, p.seconds, p.source, p.ease, p.at), ("LAMPS", (False, True), 0.0, "dotanimator", "linear", None))
            self.assertEqual((p.open_position, p.open_euler), (p.closed_position, p.closed_euler))     # nothing moves
        notes = [line for line in scan.lines if "skipped part-level switch" in line]
        self.assertEqual(len(notes), 2)                                                              # counted AND noted, never silent
        self.assertTrue(any(line.endswith("LAMPS/Exit1 (0)") for line in notes) and any(line.endswith("LAMPS/Exit1 (1)") for line in notes))
        self.assertEqual(scan.skipped_switch, 0)
        E.check_identities(scan.poses)                  # the two lights of a lamp have distinct node paths: no `at`, no position needed

    def test_a_deeper_switch_is_never_skipped_and_without_the_option_the_glow_switch_is_a_part_level_row(self):
        scan = E.scan_dot_animators(lamp_scene(), "S", dict(LAMP_SCAN, skip_part_switches=False))
        glow = [p for p in scan.poses if p.part.startswith("Exit1")]
        self.assertEqual((len(scan.poses), len(glow), scan.skipped_part_switch), (6, 2, 0))
        self.assertEqual({p.node for p in glow}, {""})                                               # the part itself would be switched
        self.assertFalse([line for line in scan.lines if "skipped part-level switch" in line])
        with_option = E.scan_dot_animators(lamp_scene(), "S", LAMP_SCAN)
        self.assertEqual(sum(1 for p in with_option.poses if p.node), 4)                             # the Point lights stay rows with the option on

    def test_a_glow_node_that_carries_more_than_the_area_light_stand_ins_stops_the_tool(self):
        for label, node, child in (("a Light below", None, GLOW_OK + ["Light"]),
                                   ("a visible renderer", None, ["Transform", "MeshFilter", "MeshRenderer(on)"]),
                                   ("another script", None, ["Transform", "MonoBehaviour:Other.Thing"]),
                                   ("a collider", None, GLOW_OK + ["BoxCollider"]),
                                   ("a Light on the node itself", ["Transform", "Light"], None),
                                   ("a component outside the level file", ["Transform", "external"], None),
                                   ("a component that cannot be found", ["Transform", "missing"], None)):
            with self.subTest(label), self.assertRaisesRegex(E.DoorPoseError, r"hangs below the node, and .* carries"):
                E.scan_dot_animators(lamp_scene(glow_node=node, glow_child=child), "S", LAMP_SCAN)

    def test_glow_node_problem_names_the_first_offender_and_walks_every_descendant(self):
        sc = lamp_scene()
        glow = next(tp for tp in sc.tr if sc.name(tp) == "Exit1 (0)")
        self.assertIsNone(E.glow_node_problem(sc, glow))
        child = sc.children(glow)[0]
        sc.parts[sc.add("Deep", child)] = ["Transform", "Rigidbody"]
        problem = E.glow_node_problem(sc, glow)
        self.assertIn("carries Rigidbody", problem)
        self.assertIn("Exit1 (0)/AreaLight/Deep", problem)

    def test_components_labels_a_renderer_by_its_state_and_a_script_by_its_class(self):
        sc = FakeScene()
        tp = sc.add("X")
        objects = {1: FakeComponent("Transform"), 2: FakeComponent("MeshFilter"),
                   3: FakeComponent("MeshRenderer", {"m_Enabled": 0, "m_Materials": []}),
                   4: FakeComponent("MeshRenderer", {"m_Enabled": 1, "m_Materials": []}),
                   5: FakeComponent("MeshRenderer", {"m_Enabled": 0, "m_Materials": [{"m_PathID": 77}]}),
                   6: FakeComponent("MonoBehaviour", script="AreaLight"), 7: FakeComponent("Light")}
        sc.files = {"level0": objects}
        sc.go[sc.go_of(tp)]["m_Component"] = ([{"component": {"m_FileID": 0, "m_PathID": pid}} for pid in objects]
                                              + [{"component": {"m_FileID": 1, "m_PathID": 9}}, {"component": {"m_FileID": 0, "m_PathID": 99}}])
        self.assertEqual(E.ArenaScene.components(sc, tp), ["Transform", "MeshFilter", "MeshRenderer(off)", "MeshRenderer(on)",
                                                           "MeshRenderer(on)", "MonoBehaviour:AreaLight", "Light", "external", "missing"])
        self.assertEqual(set(E.GLOW_NODE_COMPONENTS), {"Transform", "MeshFilter", "MeshRenderer(off)", "MonoBehaviour:AreaLight"})

    def test_the_summary_line_counts_the_skipped_part_switches_only_where_there_are_any(self):
        self.assertEqual(E.scan_dot_animators(passport_scene(), "S", PASSPORT_SCAN).skipped_part_switch, 0)
        self.assertEqual(E.DOT_SOURCES["arena_equator"]["scans"][1],
                         {"root": "EXIT_LIGHT_EMISSIVE", "depth": 1, "at": False, "switches": True, "skip_part_switches": True})
        self.assertEqual(E.DOT_SOURCES["arena_airpit"]["scans"][1],
                         {"root": "BUS_LIGHT", "depth": 1, "at": False, "switches": True, "skip_part_switches": True})
        for key in ("arena_bay5",):
            self.assertFalse([s for s in E.DOT_SOURCES[key]["scans"] if s.get("skip_part_switches")])


def bus_scene(twin_shift=0.0, extra_node=False, front_scale=1.0, front_open=False, duplicate_name=False):
    """Three front assemblies in the closed pose and three back ones in the open pose (the first back one is the lender, the
    other two its twins): per assembly two hinges, a leaf below each and a mesh below that, the way Arena's bus doors nest."""
    sc = FakeScene()
    root = sc.add("BUS")

    def assembly(name, z, is_open, shift=0.0):
        a = sc.add(name, root, pos=(0.0, 0.0, z), euler=(270.0, 180.0 if is_open else 0.0, 0.0))
        for hinge_name, leaf_name, y, turn in (("Hinge_1", "Leaf_1", 0.729, 127.0), ("Hinge_2", "Leaf_2", -0.728, -127.0)):
            h = sc.add(hinge_name, a, pos=(-0.129 + shift, y, 2.152), euler=(0.0, 0.0, turn if is_open else 0.0))
            leaf_pos = (0.076, -0.328 if turn > 0 else 0.328, -1.78) if is_open else (0.01, -0.404 if turn > 0 else 0.403, -1.78)
            leaf = sc.add(leaf_name, h, pos=leaf_pos, euler=(0.24 if turn > 0 else 0.0, -0.181 if turn > 0 else 0.0, -turn) if is_open else (0.0, 0.0, 0.0))
            sc.add("Mesh", leaf)
        if extra_node and not is_open:
            sc.add("Extra", a)
        if duplicate_name and is_open:
            sc.add("Hinge_1", a)
        return a

    front = [assembly(n, -65.0, front_open) for n in ("Front", "Front (1)", "Front (2)")]
    back = [assembly("Back", -68.16, True), assembly("Back (1)", -68.16, True, twin_shift), assembly("Back (2)", -68.16, True)]
    if front_scale != 1.0:
        sc.tr[front[0]]["m_LocalScale"]["x"] = front_scale
        for child in sc.children(front[0]):
            sc.tr[child]["m_LocalScale"]["x"] = front_scale
    return sc, front, back


BUS_SPEC = {"scene": "S", "barrier": "BUS", "parts": ["Front", "Front (1)", "Front (2)"],
            "lender": {"barrier": "BUS", "part": "Back", "twins": ["Back (1)", "Back (2)"]},
            "mode": "scene", "seconds": 3.0, "ease": "inOutQuint", "at": False}


class SceneBorrowTests(unittest.TestCase):
    def rows(self, **kwargs):
        sc, _, _ = bus_scene(**{k: v for k, v in kwargs.items() if k in ("twin_shift", "extra_node", "front_scale", "front_open", "duplicate_name")})
        return E.build_borrowed(sc, "S", dict(BUS_SPEC, **{k: v for k, v in kwargs.items() if k in ("parts", "lender", "seconds", "ease")}), []), sc

    def test_the_open_pose_is_the_lenders_current_local_transform_of_the_same_named_node(self):
        borrowed, _ = self.rows()
        self.assertEqual(len(borrowed.poses), 12)                                           # 3 assemblies x (2 hinges + 2 leaves); meshes do not move
        self.assertEqual({p.part for p in borrowed.poses}, {"Front", "Front (1)", "Front (2)"})        # the back row gets no row
        self.assertEqual(sorted({p.node for p in borrowed.poses}), ["Hinge_1", "Hinge_1/Leaf_1", "Hinge_2", "Hinge_2/Leaf_2"])
        for p in borrowed.poses:
            self.assertEqual((p.barrier, p.source, p.seconds, p.ease, p.curve, p.at, p.switch), ("BUS", "borrowed", 3.0, "inOutQuint", None, None, None))
            self.assertEqual(p.clip, "borrowed from the static open pose of BUS/Back; seconds are the port's")
        one = next(p for p in borrowed.poses if p.part == "Front" and p.node == "Hinge_1")
        self.assertEqual((tidy3(one.closed_position), tidy3(one.closed_euler)), ([-0.129, 0.729, 2.152], [0.0, 0.0, 0.0]))
        self.assertEqual((tidy3(one.open_position), tidy3(one.open_euler)), ([-0.129, 0.729, 2.152], [0.0, 0.0, 127.0]))
        leaf = next(p for p in borrowed.poses if p.part == "Front (2)" and p.node == "Hinge_1/Leaf_1")
        self.assertEqual((tidy3(leaf.closed_position), tidy3(leaf.open_position)), ([0.01, -0.404, -1.78], [0.076, -0.328, -1.78]))
        self.assertEqual(tidy3(leaf.open_euler), [0.24, -0.181, -127.0])
        other = next(p for p in borrowed.poses if p.part == "Front" and p.node == "Hinge_2")
        self.assertEqual(tidy3(other.open_euler), [0.0, 0.0, -127.0])       # centered: the lender's 233 is -127 in the sidecar

    def test_the_assembly_rotation_does_not_matter_only_the_local_transforms_do(self):
        # the lender assemblies are turned 180 degrees about y, the borrowers are not; the rows are local to each node's parent
        sc, front, back = bus_scene()
        self.assertNotEqual(sc.local(front[0])[1], sc.local(back[0])[1])
        borrowed = E.build_borrowed(sc, "S", BUS_SPEC, [])
        self.assertEqual(len(borrowed.poses), 12)

    def test_the_lender_twins_are_cross_checked_and_reported(self):
        borrowed, _ = self.rows()
        self.assertEqual(sum(1 for line in borrowed.lines if "lender twin" in line and "same poses" in line), 2)
        with self.assertRaisesRegex(E.DoorPoseError, "back row is not one pose"):
            self.rows(twin_shift=0.02)

    def test_the_rows_resolve_in_a_matching_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            borrowed, sc = self.rows()
            sc.export_package(tmp, "S")
            self.assertEqual(E.check_package(Path(tmp), "S", borrowed.poses, sc), [])

    def test_a_borrower_that_stands_open_already_has_nothing_to_borrow(self):
        with self.assertRaisesRegex(E.DoorPoseError, "nothing to borrow"):
            self.rows(front_open=True)

    def test_the_two_sides_must_have_the_same_nodes_and_scales(self):
        with self.assertRaisesRegex(E.DoorPoseError, "different node paths"):
            self.rows(extra_node=True)
        with self.assertRaisesRegex(E.DoorPoseError, "differ in scale"):
            self.rows(front_scale=2.0)
        with self.assertRaisesRegex(E.DoorPoseError, "occurs twice"):
            self.rows(duplicate_name=True)

    def test_a_dotanimator_or_a_driven_pose_on_either_side_stops_the_tool(self):
        sc, front, back = bus_scene()
        sc.add_dot(front[1], [dot_element(sc.go_of(front[1]))])
        with self.assertRaisesRegex(E.DoorPoseError, "DotAnimator of its own"):
            E.build_borrowed(sc, "S", BUS_SPEC, [])
        sc, front, back = bus_scene()
        sc.add_dot(back[0], [dot_element(sc.go_of(back[0]))])
        with self.assertRaisesRegex(E.DoorPoseError, "not the static one"):
            E.build_borrowed(sc, "S", BUS_SPEC, [])
        sc, front, back = bus_scene()
        sc.clip_counts[back[0]] = [0]
        with self.assertRaisesRegex(E.DoorPoseError, "carries an Animator"):
            E.build_borrowed(sc, "S", BUS_SPEC, [])
        sc, front, back = bus_scene()
        sc.clip_counts[front[0]] = [0]                       # AirPit: an Animator whose controller has no clip, nothing to port
        self.assertEqual(len(E.build_borrowed(sc, "S", BUS_SPEC, []).poses), 12)
        sc.clip_counts[front[0]] = [2]
        with self.assertRaisesRegex(E.DoorPoseError, "Arena animates it"):
            E.build_borrowed(sc, "S", BUS_SPEC, [])

    def test_missing_or_repeated_barriers_parts_and_lenders_stop_the_tool(self):
        sc, _, _ = bus_scene()
        for change, pattern in (({"barrier": "NOPE"}, "found 0 time"),
                                ({"parts": ["Missing"]}, "found 0 time"),
                                ({"lender": {"barrier": "NOPE", "part": "Back"}}, "found 0 time"),
                                ({"lender": {"barrier": "BUS", "part": "Missing"}}, "found 0 time"),
                                ({"lender": {"barrier": "BUS", "part": "Back", "twins": ["Missing"]}}, "found 0 time")):
            with self.subTest(change), self.assertRaisesRegex(E.DoorPoseError, pattern):
                E.build_borrowed(sc, "S", dict(BUS_SPEC, **change), [])

    def test_the_other_modes_are_unchanged_by_the_dispatch(self):
        # offset / absolute still need the decoded lender; mode "scene" never reads it
        self.assertEqual(len(E.build_borrowed(bus_scene()[0], "S", BUS_SPEC, [object()]).poses), 12)
        with self.assertRaisesRegex(E.DoorPoseError, "among the decoded poses"):
            E.build_borrowed(bus_scene()[0], "S", dict(BUS_SPEC, mode="offset"), [])


class SwitchRenderTests(unittest.TestCase):
    SWITCH = {"barrier": "G", "part": "RED", "node": "RedFog", "clip": "DotAnimator", "source": "dotanimator", "seconds": 0.0,
              "ease": "linear", "curve": None, "at": None,
              "closed": {"position": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]}, "open": {"position": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]},
              "switch": {"closed": True, "open": False}}

    def test_a_switch_row_appends_the_named_arguments_to_the_fourth_line(self):
        lines = E.render_csharp([self.SWITCH], indent="").split("\n")
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[3], '    "dotanimator", "linear", null, null, ClosedActive: true, OpenActive: false),')
        flipped = dict(self.SWITCH, switch={"closed": False, "open": True})
        self.assertTrue(E.render_csharp([flipped], indent="").endswith("ClosedActive: false, OpenActive: true),"))

    def test_a_transform_row_never_prints_the_switch_arguments(self):
        plain = {k: v for k, v in self.SWITCH.items() if k != "switch"}
        self.assertNotIn("Active", E.render_csharp([plain]))
        clip = dict(plain, source="clip", ease="smoothstep", clip="X")
        self.assertEqual(len(E.render_csharp([clip]).split("\n")), 3)
        self.assertFalse(E.has_default_extras(self.SWITCH))
        self.assertFalse(E.has_default_extras(dict(clip, switch={"closed": True, "open": False})))

    def test_the_rendered_switch_literal_parses_back_to_the_sidecar_row(self):
        for switch in ({"closed": True, "open": False}, {"closed": False, "open": True}):
            row = dict(self.SWITCH, switch=switch)
            text = E.render_csharp([row], indent="").replace("\n", " ")
            self.assertEqual(VD.parse_door_pose_literal(text.rstrip(",")), row)
        plain = {k: v for k, v in self.SWITCH.items() if k != "switch"}
        self.assertNotIn("switch", VD.parse_door_pose_literal(E.render_csharp([plain], indent="").replace("\n", " ").rstrip(",")))

    def test_a_malformed_switch_literal_is_refused(self):
        good = E.render_csharp([self.SWITCH], indent="").replace("\n", " ").rstrip(",")
        for label, bad in (("positional bools", good.replace("ClosedActive: true, OpenActive: false", "true, false")),
                           ("swapped names", good.replace("ClosedActive: true, OpenActive: false", "OpenActive: false, ClosedActive: true")),
                           ("not a bool", good.replace("OpenActive: false", "OpenActive: 0")),
                           ("one name only", good.replace(", OpenActive: false", ""))):
            with self.subTest(label), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                VD.parse_door_pose_literal(bad)

    def test_the_sidecar_comment_grows_only_for_the_airpit_features(self):
        transform = {k: v for k, v in self.SWITCH.items() if k != "switch"}
        plain = json.loads(E.render_sidecar("arena_x", {}, [transform]))["_comment"]
        with_switch = json.loads(E.render_sidecar("arena_x", {}, [self.SWITCH]))["_comment"]
        self.assertEqual(plain, E.SIDECAR_COMMENT)
        self.assertEqual(with_switch, E.SIDECAR_COMMENT + E.SIDECAR_COMMENT_SWITCHES)
        repeated = json.loads(E.render_sidecar("arena_x", {}, [transform, dict(transform, closed={"position": [9.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]})]))["_comment"]
        self.assertEqual(repeated, with_switch)                                             # a repeated name without `at` counts
        two_gates = json.loads(E.render_sidecar("arena_x", {}, [dict(transform, at=[1.0, 0.0, 0.0]), dict(transform, at=[2.0, 0.0, 0.0])]))["_comment"]
        self.assertEqual(two_gates, E.SIDECAR_COMMENT)                                      # told apart by `at`: Bay5's depot gates


def sidecar_doc(stem):
    return json.loads((REPO / "tools" / "maps" / f"{stem}.doors.json").read_text(encoding="utf-8"))


def final_state_map(stem):
    """The map descriptor as it ships. Every pose barrier of Bay5 and AirPit is an opened_barriers entry (Bay5's seven rows name
    exactly its opened barriers since Door_01 (3) went shut on 2026-10-24); Equator's booth roots are not barriers at all."""
    return json.loads((REPO / "tools" / "maps" / f"{stem}.json").read_text(encoding="utf-8"))


class DotSidecarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.equator = sidecar_doc("equator")
        cls.bay5 = sidecar_doc("bay5")
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")
        cls.cs_text = text
        cls.entries = VD.registry_entries(text)

    def test_headers(self):
        for doc, key, scene, level in ((self.equator, "arena_equator", "Arena_Equator_TeamFight_DesignStuff", 57),
                                       (self.bay5, "arena_bay5", "Arena_Bay5_TeamFight_DesignStuff", 88)):
            with self.subTest(key):
                self.assertEqual((doc["schema_version"], doc["key"]), (2, key))
                self.assertEqual((doc["source"]["scene"], doc["source"]["level"], doc["source"]["assets"]),
                                 (scene, level, f"sharedassets{level}.assets"))
                self.assertTrue(doc["_comment"].startswith("Generated by tools/extract/extract_door_poses.py"))
                for pose in doc["poses"]:
                    self.assertEqual(tuple(pose), E_KEYS + (("switch",) if "switch" in pose else ()))   # Equator's exit lamps are switch rows
        self.assertEqual(self.equator["source"]["extra_scenes"], [{"scene": "Arena_Equator", "level": 51, "assets": "sharedassets51.assets"}])
        self.assertNotIn("extra_scenes", self.bay5["source"])

    def test_equators_exit_lamps(self):
        lamps = [p for p in self.equator["poses"] if p["barrier"] == "EXIT_LIGHT_EMISSIVE"]
        self.assertEqual(len(lamps), 8)
        self.assertEqual(self.equator["poses"][:8], lamps)                                 # the group sorts ahead of SBG_... and SPAWN_DOORS
        self.assertEqual(sorted({p["part"] for p in lamps}), [f"emergency_exit_light_emissive ({n})" for n in (1, 2, 4, 5)])
        for part in {p["part"] for p in lamps}:
            own = [p for p in lamps if p["part"] == part]
            self.assertEqual([p["node"] for p in own], ["emergency_exit_light 1/Point light", "emergency_exit_light 1/Point light (1)"])
            self.assertEqual([p["closed"]["position"] for p in own], [[0.0, 0.0, 0.228], [0.0, -0.163, 1.307]])
        for p in lamps:
            self.assertEqual(tuple(p), E_KEYS + ("switch",))
            self.assertEqual((p["source"], p["clip"], p["ease"], p["curve"], p["at"], p["seconds"], p["switch"]),
                             ("dotanimator", "DotAnimator", "linear", None, None, 0.0, {"closed": False, "open": True}))
            self.assertEqual(p["open"], p["closed"])                                       # nothing moves
        self.assertFalse([p for p in self.equator["poses"] if "Exit1" in p["part"] or p["node"].startswith("Exit1")])   # the glow nodes are not carried
        self.assertEqual(self.equator["_comment"], E.SIDECAR_COMMENT + E.SIDECAR_COMMENT_SWITCHES)    # a switch row brings the switch paragraph
        self.assertIn("lamp group", self.equator["_comment"])
        self.assertEqual(self.bay5["_comment"], E.SIDECAR_COMMENT)

    def test_equators_booth_doors(self):
        poses = [p for p in self.equator["poses"] if "switch" not in p]
        self.assertEqual(len(poses), 10)
        self.assertEqual({p["source"] for p in poses}, {"dotanimator", "borrowed"})
        self.assertEqual(sum(1 for p in poses if p["source"] == "dotanimator"), 8)
        by_barrier = {}
        for p in poses:
            by_barrier.setdefault(p["barrier"], []).append(p)
        self.assertEqual({b: len(v) for b, v in by_barrier.items()}, {
            "SPAWN_DOORS/Door_Sliding_Respawn": 4, "SPAWN_DOORS/Door_Sliding_Respawn (1)": 2, "SPAWN_DOORS/Door_Sliding_Respawn (2)": 2,
            "SBG_Arena_Equator/SOO/Respawn_2/Door_Sliding_Respawn (3)": 2})
        for p in poses:
            with self.subTest(barrier=p["barrier"], part=p["part"], at=p["at"]):
                self.assertEqual((p["node"], p["ease"], p["curve"]), ("", "inOutQuint", None))
                sign = 1.0 if p["part"] == "Door_Sliding_Respawn_L" else -1.0
                self.assertEqual(p["open"]["position"], [sign * 2.0, 0.0, 0.0])      # the absolute local target of Arena's script
                self.assertEqual(p["closed"]["position"][1:], [0.0, 0.0])
                self.assertAlmostEqual(abs(p["closed"]["position"][0]), 0.7, delta=0.03)
                self.assertGreater(abs(p["open"]["position"][0] - p["closed"]["position"][0]), 1.27)    # travel 1.28 to 1.32 m
                self.assertLess(abs(p["open"]["position"][0] - p["closed"]["position"][0]), 1.33)
                self.assertEqual(p["open"]["euler"], p["closed"]["euler"])
                self.assertEqual(p["at"][1], 0.048)
        long_leaf = [q for q in poses if q["seconds"] == 7.0]
        self.assertEqual(len(long_leaf), 1)                                           # exactly one 7 s leaf: the R leaf of GateEntity 24002
        self.assertEqual((long_leaf[0]["part"], long_leaf[0]["at"]), ("Door_Sliding_Respawn_R", [4.535, 0.048, 40.02]))
        self.assertEqual({q["seconds"] for q in poses if q is not long_leaf[0]}, {5.0})
        north = sorted(tidy3(q["at"]) for q in by_barrier["SPAWN_DOORS/Door_Sliding_Respawn"])
        self.assertEqual(north, [[-4.328, 0.048, 40.02]] * 2 + [[4.535, 0.048, 40.02]] * 2)
        borrowed = by_barrier["SBG_Arena_Equator/SOO/Respawn_2/Door_Sliding_Respawn (3)"]
        self.assertEqual({q["source"] for q in borrowed}, {"borrowed"})
        self.assertEqual({q["clip"] for q in borrowed}, {"borrowed from SPAWN_DOORS/Door_Sliding_Respawn (1)"})
        self.assertEqual({tuple(q["at"]) for q in borrowed}, {(-3.753, 0.048, -45.87)})
        self.assertEqual([q["closed"]["position"][0] for q in borrowed], [0.683, -0.686])        # the door's own leaf pivots

    def test_bay5s_rollers_and_depot_gates(self):
        poses = self.bay5["poses"]
        self.assertEqual(len(poses), 7)                                               # Door_01 (3) has no row since 2026-10-24
        rollers = {p["barrier"].split("/")[-1]: p for p in poses if p["part"] == ""}
        self.assertEqual(sorted(rollers), ["Bay5_Warehouse_Gate_Door_01 (2)", "Bay5_Warehouse_Gate_Door_01 (4)", "One_man_Door"])
        self.assertFalse([p for p in poses if "Door_01 (3)" in p["barrier"]])
        self.assertEqual({p["source"] for p in poses}, {"dotanimator"})                # nothing is borrowed on Bay5 any more
        for name, (closed_y, open_y) in {"Bay5_Warehouse_Gate_Door_01 (2)": (0.13, 3.222), "Bay5_Warehouse_Gate_Door_01 (4)": (0.124, 3.213),
                                         "One_man_Door": (0.15, 3.323)}.items():
            with self.subTest(name):
                p = rollers[name]
                self.assertEqual((p["seconds"], p["ease"], p["curve"], p["at"], p["node"]), (4.0, "linear", None, None, ""))
                self.assertEqual((p["closed"]["position"][1], p["open"]["position"][1]), (closed_y, open_y))
                self.assertEqual(p["open"]["position"][0::2], p["closed"]["position"][0::2])         # only y changes
                self.assertEqual(p["open"]["euler"], p["closed"]["euler"])
        self.assertEqual({n: p["source"] for n, p in rollers.items()}, {
            "Bay5_Warehouse_Gate_Door_01 (2)": "dotanimator", "Bay5_Warehouse_Gate_Door_01 (4)": "dotanimator", "One_man_Door": "dotanimator"})
        depot = [p for p in poses if p["barrier"] == "OLD_WAREHOUSE_DOORS/Gates_Depot_Frame"]
        self.assertEqual(len(depot), 4)
        table = {(tuple(p["at"]), p["part"]): (p["closed"]["euler"][2], p["open"]["euler"][2]) for p in depot}
        self.assertEqual(table, {
            ((50.574, -3.895, 7.525), "Gates_Depot_Door_L"): (3.8, 162.432), ((50.574, -3.895, 7.525), "Gates_Depot_Door_R"): (0.0, -141.759),
            ((69.045, -3.883, -6.317), "Gates_Depot_Door_L"): (0.0, 138.837), ((69.045, -3.883, -6.317), "Gates_Depot_Door_R"): (-2.042, -98.974)})
        for p in depot:
            self.assertEqual((p["node"] == p["part"] + "_Leaf", p["seconds"], p["ease"], p["source"]), (True, 7.0, "curve", "dotanimator"))
            self.assertEqual(p["open"]["position"], p["closed"]["position"])
            self.assertEqual(p["open"]["euler"][:2], [0.0, 0.0])
            curve = p["curve"]
            self.assertEqual([k[0] for k in curve], [0.0, 0.4, 1.0])
            self.assertEqual((curve[0][1], curve[-1][1]), (0.0, 1.0))
            self.assertAlmostEqual(curve[1][1], 0.8, delta=0.004)
            values = [E.hermite_value(curve, i / 100) for i in range(101)]
            self.assertTrue(all(b >= a - 1e-9 for a, b in zip(values, values[1:])))

    def test_no_pose_names_a_frame_part_or_a_node_without_a_part(self):
        for doc in (self.equator, self.bay5):
            for p in doc["poses"]:
                self.assertNotIn("frame", p["part"].lower())
                self.assertFalse(p["node"] and not p["part"])

    def test_the_poses_are_sorted_by_barrier_then_position_then_part(self):
        for doc in (self.equator, self.bay5):
            keys = [(p["barrier"], tuple(p["at"]) if p["at"] else (), p["part"], p["node"]) for p in doc["poses"]]
            self.assertEqual(keys, sorted(keys))

    def test_the_registry_carries_exactly_the_generated_csharp(self):
        for doc in (self.equator, self.bay5):
            self.assertIn(E.render_csharp(doc["poses"]), self.cs_text)

    def test_the_registry_mirrors_the_sidecars_given_the_final_opened_barriers(self):
        for stem, name in (("equator", "Equator"), ("bay5", "Bay5")):
            with self.subTest(stem):
                errors = VD.door_pose_errors(final_state_map(stem), REPO / "tools" / "maps" / f"{stem}.doors.json",
                                             self.entries[name].get("DoorPoses"))
                self.assertEqual(errors, [])

    def test_the_sidecars_regenerate_byte_for_byte_from_their_rows(self):
        for doc in (self.equator, self.bay5):
            again = E.render_sidecar(doc["key"], doc["source"], doc["poses"])
            self.assertEqual(json.loads(again), doc)
            self.assertTrue(again.endswith("}\n"))
            self.assertNotIn("\r", again)


BOOTH0 = 8     # the first eight rows of Equator's sidecar are the exit lamps (2026-10-25): its booth rows start here


class DoorValidatorRuleTests(unittest.TestCase):
    """validate_map_descriptors.door_pose_errors on the schema-2 rules, by mutating the Equator and Bay5 sidecars."""

    @classmethod
    def setUpClass(cls):
        cls.entries = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))

    def run_case(self, stem, change, registry=None):
        doc = sidecar_doc(stem)
        change(doc)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{stem}.doors.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            reg = self.entries[{"equator": "Equator", "bay5": "Bay5", "airpit": "AirPit"}[stem]].get("DoorPoses") if registry is None else registry
            return VD.door_pose_errors(final_state_map(stem), path, reg)

    def test_clean(self):
        self.assertEqual(self.run_case("equator", lambda d: None), [])
        self.assertEqual(self.run_case("bay5", lambda d: None), [])
        self.assertEqual(self.run_case("airpit", lambda d: None), [])

    def test_source_ease_and_curve_rules(self):
        def poses(doc, **kw):
            for p in doc["poses"]:
                p.update(kw)

        self.assertTrue(self.run_case("equator", lambda d: poses(d, source="magic")))
        self.assertTrue(self.run_case("equator", lambda d: poses(d, ease="bounce")))
        self.assertTrue(self.run_case("equator", lambda d: poses(d, ease="smoothstep")))       # smoothstep is for clips only
        self.assertTrue(self.run_case("equator", lambda d: poses(d, curve=[[0.0, 0.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0]])))   # curve without ease curve
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(curve=None)))     # ease curve without keys
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(curve=[[0.0, 0.0, 1.0, 1.0]])))
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(curve=[[0.0, 0.0, 1.0, 1.0], [0.5, 1.0, 1.0, 1.0]])))   # ends at t 0.5
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(curve=[[0.0, 0.0, 1.0, 1.0], [1.0, 0.5, 1.0, 1.0]])))   # ends at v 0.5
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(curve=[[0.0, 0.0, 1.0, 1.0], [0.0, 1.0, 1.0, 1.0]])))   # times do not increase
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][BOOTH0].update(clip="Something")))   # dotanimator / borrowed clip names
        self.assertTrue(self.run_case("equator", lambda d: [p.update(clip="mine") for p in d["poses"] if p["source"] == "borrowed"]))

    def test_at_rules(self):
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][BOOTH0].update(at=[1.0, 2.0])))
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][BOOTH0].update(at=None)))            # mixed at / no at under one barrier
        self.assertTrue(self.run_case("equator", lambda d: d["poses"].append(copy.deepcopy(d["poses"][BOOTH0 + 2]))))   # duplicate at the same place
        # a lamp row twice (same part and node, neither has an `at`, the same closed position) is one row twice
        self.assertTrue(any("lacks 'at'" in e for e in self.run_case("equator", lambda d: d["poses"].append(copy.deepcopy(d["poses"][0])))))
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][0].update(at=[1.0, 2.0, 3.0])))     # a lamp group has no `at` on some rows only
        # a repeated identity needs distinct `at`: two depot gates moved onto each other
        def merge_gates(doc):
            for p in doc["poses"]:
                if p["at"]:
                    p["at"] = [50.574, -3.895, 7.525]
        self.assertTrue(self.run_case("bay5", merge_gates))

        def drop_at(doc):
            for p in doc["poses"]:
                if p["barrier"].startswith("OLD_WAREHOUSE"):
                    p["at"] = None
        self.assertTrue(any("without 'at'" in e or "lacks 'at'" in e for e in self.run_case("bay5", drop_at)))

    def test_barriers_part_and_node_rules(self):
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][BOOTH0 + 1].update(barrier="SPAWN_DOORS/Other")))    # not a booth assembly root
        self.assertTrue(self.run_case("equator", lambda d: d["poses"][BOOTH0 + 1].update(barrier="SPAWN_DOORS/Door_Sliding_Respawn (1)/x")))
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(barrier="SPAWN_DOORS/Door_Sliding_Respawn")))   # the exception is Equator's
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][4].update(part="", node="Leaf")))          # a node needs a part
        self.assertTrue(self.run_case("bay5", lambda d: d["poses"][0].update(part="Gates_Depot_Frame_X")))      # a frame part
        self.assertEqual(self.run_case("bay5", lambda d: [p.update(node="") for p in d["poses"] if p["part"] == ""]), [])    # part "" is fine

    def test_a_lamp_group_is_an_all_switch_barrier_that_is_no_gate(self):
        # Equator's EXIT_LIGHT_EMISSIVE is no opened_barriers entry and the real sidecar is clean (test_clean); the rule is the lamp group's
        self.assertEqual(VD.door_lamp_groups(final_state_map("equator"), sidecar_doc("equator")["poses"]), {"EXIT_LIGHT_EMISSIVE"})
        self.assertEqual(VD.door_lamp_groups(final_state_map("airpit"), sidecar_doc("airpit")["poses"]), {"BUS_LIGHT"})
        self.assertEqual(VD.door_lamp_groups(final_state_map("bay5"), sidecar_doc("bay5")["poses"]), set())

        def mix(doc):                                           # a transform row inside the lamp group: no longer a lamp group
            doc["poses"][BOOTH0]["barrier"] = "EXIT_LIGHT_EMISSIVE"
        errors = self.run_case("equator", mix)
        self.assertTrue(any("is not an opened_barriers entry" in e and "lamp group" in e for e in errors), errors)

        def renamed(doc):                                       # an all-switch barrier under another name is a lamp group as well
            for p in doc["poses"]:
                if p["barrier"] == "EXIT_LIGHT_EMISSIVE":
                    p["barrier"] = "SOME_OTHER_LAMPS"
        self.assertFalse([e for e in self.run_case("equator", renamed) if "opened_barriers" in e])      # only the registry mismatch remains
        # a lamp group listed as a gate of any role is no lamp group: the gate lists are subsets of opened_barriers
        for role in ("held_gates", "start_gates"):
            with self.subTest(role):
                map_json = final_state_map("equator")
                map_json[role] = ["EXIT_LIGHT_EMISSIVE"]
                errors = VD.door_pose_errors(map_json, REPO / "tools" / "maps" / "equator.doors.json", self.entries["Equator"].get("DoorPoses"))
                self.assertTrue(any("is not an opened_barriers entry" in e for e in errors), errors)
        # a barrier that IS an opened_barriers entry is no lamp group (it has its own handling): the helper leaves it out
        listed = final_state_map("airpit")
        listed["opened_barriers"] = [*listed["opened_barriers"], "BUS_LIGHT"]
        self.assertEqual(VD.door_lamp_groups(listed, sidecar_doc("airpit")["poses"]), set())

    def test_extra_scenes_and_the_source_block(self):
        self.assertTrue(self.run_case("equator", lambda d: d["source"].update(extra_scenes=[{"scene": "Arena_Nowhere", "level": 1, "assets": "x"}])))
        self.assertTrue(self.run_case("equator", lambda d: d["source"].update(extra_scenes=[])))
        self.assertTrue(self.run_case("equator", lambda d: d["source"].update(extra_scenes=[{"scene": "Arena_Equator", "level": "51", "assets": "x"}])))

    def test_every_field_the_registry_mirrors_is_compared(self):
        for field, value in (("ease", "linear"), ("source", "borrowed"), ("at", [0.0, 0.0, 0.0]), ("seconds", 9.0), ("clip", "borrowed from X")):
            with self.subTest(field):
                errors = self.run_case("equator", lambda d, f=field, v=value: d["poses"][BOOTH0 + 3].update({f: v}))
                self.assertTrue(errors)
        errors = self.run_case("bay5", lambda d: d["poses"][0]["curve"][1].__setitem__(1, 0.7))
        self.assertTrue(any("curve" in e for e in errors), errors)
        errors = self.run_case("bay5", lambda d: d["poses"][0]["open"]["euler"].__setitem__(2, 1.0))
        self.assertTrue(any("open" in e for e in errors), errors)
        self.assertTrue(self.run_case("equator", lambda d: None, registry=self.entries["Equator"]["DoorPoses"][:-1]))


class AirPitSidecarTests(unittest.TestCase):
    """tools/maps/airpit.doors.json (36 rows: 12 bus-door, 6 bus-lamp switch, 16 passport-leaf, 2 passport-lamp switch) and the registry's copy."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("airpit")
        cls.poses = cls.doc["poses"]
        cls.map = json.loads((REPO / "tools" / "maps" / "airpit.json").read_text(encoding="utf-8"))
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")
        cls.cs_text = text
        cls.entry = VD.registry_entries(text)["AirPit"]
        cls.bus = [p for p in cls.poses if p["barrier"] == "BUS_DOORS"]
        cls.leaves = [p for p in cls.poses if p["barrier"] == "PASSPORT_CONTROL_DOORS" and "switch" not in p]
        cls.lamps = [p for p in cls.poses if p["barrier"] == "PASSPORT_CONTROL_DOORS" and "switch" in p]
        cls.bus_lamps = [p for p in cls.poses if p["barrier"] == "BUS_LIGHT"]

    def test_header(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (2, "arena_airpit"))
        self.assertEqual((self.doc["source"]["scene"], self.doc["source"]["level"], self.doc["source"]["assets"]),
                         ("Arena_Airpit_TeamFight_DesignStuff", 28, "sharedassets28.assets"))
        self.assertNotIn("extra_scenes", self.doc["source"])
        self.assertIn(self.doc["source"]["scene"], self.map["all_scene_names"])
        self.assertTrue(self.doc["_comment"].startswith("Generated by tools/extract/extract_door_poses.py"))
        self.assertTrue(self.doc["_comment"].endswith(E.SIDECAR_COMMENT_SWITCHES))
        self.assertEqual(len(self.poses), 36)
        self.assertEqual((len(self.bus), len(self.bus_lamps), len(self.leaves), len(self.lamps)), (12, 6, 16, 2))

    def test_row_keys_switch_only_on_the_lamps(self):
        for p in self.poses:
            self.assertEqual(tuple(p), E_KEYS + (("switch",) if "switch" in p else ()))
        self.assertEqual(sorted((p["part"], p["node"]) for p in self.lamps), [("GREEN", "GreenFog"), ("RED", "RedFog")])
        self.assertEqual({p["barrier"] for p in self.poses if "switch" in p}, {"PASSPORT_CONTROL_DOORS", "BUS_LIGHT"})
        self.assertTrue(all("switch" in p for p in self.bus_lamps))

    def test_the_barriers_are_the_released_gate_groups_plus_the_bus_lamp_group_and_the_roles_stay(self):
        self.assertEqual({p["barrier"] for p in self.poses}, {"BUS_DOORS", "BUS_LIGHT", "PASSPORT_CONTROL_DOORS"})
        for barrier in ("BUS_DOORS", "PASSPORT_CONTROL_DOORS"):
            self.assertIn(barrier, self.map["opened_barriers"])
        for role in ("opened_barriers", "start_gates", "held_gates"):
            self.assertNotIn("BUS_LIGHT", self.map[role])                                      # a lamp group is no gate: all its rows are switches
        self.assertEqual(self.map["start_gates"], ["BUS_DOORS"])                             # the roles are not changed by the rows
        self.assertEqual(self.map["held_gates"], ["PASSPORT_CONTROL_DOORS", "PASSPORT_CONTROL_EMISSIVE"])
        self.assertNotIn("PASSPORT_CONTROL_EMISSIVE", {p["barrier"] for p in self.poses})     # the 18 red sheets keep the legacy rule

    def test_the_sixteen_passport_leaves_turn_about_ninety_degrees_about_the_vertical_axis(self):
        for p in self.leaves:
            with self.subTest(part=p["part"], x=p["closed"]["position"][0]):
                self.assertEqual((p["node"], p["source"], p["clip"], p["seconds"], p["ease"], p["curve"], p["at"]),
                                 ("", "dotanimator", "DotAnimator", 1.7, "inOutQuint", None, None))
                self.assertRegex(p["part"], r"^Passport_control_01_Door \(\d\)$")
                self.assertEqual(p["open"]["position"], p["closed"]["position"])               # a turn in place
                self.assertEqual(p["closed"]["euler"][0], -90.0)
                self.assertEqual(p["open"]["euler"][0::2], [-90.0, 0.0])
                turn = E.quat_angle(E.euler_to_quat(p["closed"]["euler"]), E.euler_to_quat(p["open"]["euler"]))
                self.assertAlmostEqual(turn, 90.0, delta=1.5)                                  # 89 to 91 degrees (the scene's own heading)
                # the turn is about the parent's vertical axis: the rotation open * closed^-1 has no x or z component
                cx, cy, cz, cw = E.euler_to_quat(p["closed"]["euler"])
                turn_q = E.quat_mul(E.euler_to_quat(p["open"]["euler"]), (-cx, -cy, -cz, cw))
                self.assertLess(max(abs(turn_q[0]), abs(turn_q[2])), 1e-3)
                self.assertGreater(abs(turn_q[1]), 0.65)                                         # sin(45 degrees) = 0.707

    def test_the_two_lanes_open_toward_each_other(self):
        # local z 3.099 (world z 66.284) opens to +90 degrees, local z 5.938 (world z 69.123) to -90: the leaves lie along z
        # between the two rows (survey F5: row 1 z 66.34..67.43, row 2 z 67.98..69.07), tips 0.55 m apart
        near = [p for p in self.leaves if abs(p["closed"]["position"][2] - 3.099) < 0.01]
        far = [p for p in self.leaves if abs(p["closed"]["position"][2] - 5.938) < 0.01]
        self.assertEqual((len(near), len(far)), (8, 8))
        self.assertTrue(all(p["open"]["euler"][1] == 90.0 for p in near))
        self.assertTrue(all(p["open"]["euler"][1] == -90.0 for p in far))
        self.assertEqual(sorted(round(p["closed"]["position"][0], 3) for p in near), sorted(round(p["closed"]["position"][0], 3) for p in far))

    def test_six_names_cover_sixteen_leaves_and_the_closed_position_tells_them_apart(self):
        names = {}
        for p in self.leaves:
            names.setdefault(p["part"], []).append(p["closed"]["position"])
        self.assertEqual(sorted((n, len(v)) for n, v in names.items()), [(f"Passport_control_01_Door ({i})", c) for i, c in ((1, 3), (2, 3), (3, 4), (4, 4), (5, 1), (6, 1))])
        positions = [p["closed"]["position"] for p in self.leaves]
        distances = [math.dist(a, b) for i, a in enumerate(positions) for b in positions[i + 1:]]
        self.assertGreater(min(distances), 0.3)                                                # far above the client's 0.05 m match
        for rows in names.values():
            self.assertGreater(min((math.dist(a, b) for i, a in enumerate(rows) for b in rows[i + 1:]), default=1.0), 0.3)
        self.assertEqual(sorted({round(v[0], 3) for v in positions}),
                         [-5.089, -0.481, -0.125, 4.483, 4.838, 9.446, 9.802, 19.37])        # eight x origins, both lanes

    def test_the_lamp_switches_flip_red_off_and_green_on(self):
        red = next(p for p in self.lamps if p["part"] == "RED")
        green = next(p for p in self.lamps if p["part"] == "GREEN")
        self.assertEqual((red["node"], red["switch"]), ("RedFog", {"closed": True, "open": False}))
        self.assertEqual((green["node"], green["switch"]), ("GreenFog", {"closed": False, "open": True}))
        for p in self.lamps:
            self.assertEqual((p["barrier"], p["source"], p["clip"], p["ease"], p["curve"], p["at"], p["seconds"]),
                             ("PASSPORT_CONTROL_DOORS", "dotanimator", "DotAnimator", "linear", None, None, 0.0))
            self.assertEqual(p["open"], p["closed"])
            self.assertEqual(p["closed"], {"position": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]})

    def test_the_bus_lamps_are_three_lamps_with_two_point_lights_each_off_in_the_scene_and_on_when_the_gates_open(self):
        self.assertEqual(sorted({p["part"] for p in self.bus_lamps}),
                         ["emergency_exit_light_emissive", "emergency_exit_light_emissive (1)", "emergency_exit_light_emissive (2)"])
        for part in {p["part"] for p in self.bus_lamps}:
            own = [p for p in self.bus_lamps if p["part"] == part]
            self.assertEqual([p["node"] for p in own], ["emergency_exit_light 1/Point light", "emergency_exit_light 1/Point light (1)"])
            self.assertEqual([p["closed"]["position"] for p in own], [[0.0, 0.0, 0.228], [0.0, -0.163, 1.307]])
        for p in self.bus_lamps:
            self.assertEqual((p["source"], p["clip"], p["ease"], p["curve"], p["at"], p["seconds"], p["switch"]),
                             ("dotanimator", "DotAnimator", "linear", None, None, 0.0, {"closed": False, "open": True}))
            self.assertEqual(p["open"], p["closed"])
        self.assertFalse([p for p in self.poses if p["part"].startswith("Exit") or p["node"].startswith("Exit")])   # the glow nodes are not carried
        keys = [(p["barrier"], p["part"], p["node"]) for p in self.poses]
        self.assertLess(max(i for i, k in enumerate(keys) if k[0] == "BUS_DOORS"), min(i for i, k in enumerate(keys) if k[0] == "BUS_LIGHT"))
        self.assertLess(max(i for i, k in enumerate(keys) if k[0] == "BUS_LIGHT"), min(i for i, k in enumerate(keys) if k[0] == "PASSPORT_CONTROL_DOORS"))

    def test_twelve_bus_door_rows_open_the_front_row_to_the_back_rows_pose(self):
        self.assertEqual({p["part"] for p in self.bus}, {"Apron_bus_MAZ_doors", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_doors (2)"})
        self.assertEqual(sorted({p["node"] for p in self.bus}), [
            "Apron_bus_MAZ_door_L_01_part_01", "Apron_bus_MAZ_door_L_01_part_01/Apron_bus_MAZ_door_L_01",
            "Apron_bus_MAZ_door_L_02_part_01", "Apron_bus_MAZ_door_L_02_part_01/Apron_bus_MAZ_door_L_02"])
        for p in self.bus:
            self.assertEqual((p["source"], p["seconds"], p["ease"], p["curve"], p["at"], p["clip"]), (
                "borrowed", 3.0, "inOutQuint", None, None,
                "borrowed from the static open pose of BUS_DOORS/Apron_bus_MAZ_doors (3); seconds are the port's"))
        for part in ("Apron_bus_MAZ_doors", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_doors (2)"):
            rows = {p["node"].rsplit("/", 1)[-1]: p for p in self.bus if p["part"] == part}
            self.assertEqual(len(rows), 4, part)
            hinge1, hinge2 = rows["Apron_bus_MAZ_door_L_01_part_01"], rows["Apron_bus_MAZ_door_L_02_part_01"]
            leaf1, leaf2 = rows["Apron_bus_MAZ_door_L_01"], rows["Apron_bus_MAZ_door_L_02"]
            self.assertEqual((hinge1["closed"]["euler"], hinge1["open"]["euler"]), ([0.0, 0.0, 0.0], [0.0, 0.0, 127.0]))
            self.assertEqual((hinge2["closed"]["euler"], hinge2["open"]["euler"]), ([0.0, 0.0, 0.0], [0.0, 0.0, -127.0]))
            self.assertEqual(hinge1["open"]["position"], hinge1["closed"]["position"])          # the hinges turn in place
            self.assertEqual(hinge2["open"]["position"], hinge2["closed"]["position"])
            self.assertEqual((leaf1["closed"]["position"], leaf1["open"]["position"]), ([0.01, -0.404, -1.78], [0.076, -0.328, -1.78]))
            self.assertEqual((leaf2["closed"]["position"], leaf2["open"]["position"]), ([0.01, 0.403, -1.78], [0.076, 0.328, -1.78]))
            self.assertEqual(leaf1["open"]["euler"], [0.24, -0.181, -127.0])
            self.assertEqual(leaf2["open"]["euler"], [0.0, 0.0, 127.0])
            self.assertEqual((leaf1["closed"]["euler"], leaf2["closed"]["euler"]), ([0.0, 0.0, 0.0], [0.0, 0.0, 0.0]))

    def test_the_door_swing_moves_each_leaf_065_m_apart_and_02_m_toward_the_field(self):
        # survey F5: "each leaf moves 0.65 to 0.66 m apart and 0.2 m toward the field": the leaf's position in the assembly frame
        # is the hinge position plus the leaf's local position turned by the hinge's z rotation
        def leaf_in_assembly(hinge, leaf, state):
            angle = math.radians(hinge[state]["euler"][2])
            x, y, _ = leaf[state]["position"]
            return (hinge[state]["position"][0] + x * math.cos(angle) - y * math.sin(angle),
                    hinge[state]["position"][1] + x * math.sin(angle) + y * math.cos(angle))

        rows = {p["node"].rsplit("/", 1)[-1]: p for p in self.bus if p["part"] == "Apron_bus_MAZ_doors"}
        for hinge_name, leaf_name, sign in (("Apron_bus_MAZ_door_L_01_part_01", "Apron_bus_MAZ_door_L_01", 1.0),
                                            ("Apron_bus_MAZ_door_L_02_part_01", "Apron_bus_MAZ_door_L_02", -1.0)):
            closed = leaf_in_assembly(rows[hinge_name], rows[leaf_name], "closed")
            opened = leaf_in_assembly(rows[hinge_name], rows[leaf_name], "open")
            self.assertAlmostEqual(sign * (opened[1] - closed[1]), 0.66, delta=0.02)                # apart, along the door line
            self.assertAlmostEqual(abs(opened[0] - closed[0]), 0.2, delta=0.02)                    # toward the field

    def test_the_back_row_gets_no_row(self):
        names = {p["part"] for p in self.poses}
        for number in (3, 4, 5):
            self.assertNotIn(f"Apron_bus_MAZ_doors ({number})", names)

    def test_the_rows_are_sorted_by_barrier_part_node_and_closed_position(self):
        keys = [(p["barrier"], p["part"], p["node"], tuple(p["closed"]["position"])) for p in self.poses]
        self.assertEqual(keys, sorted(keys))
        self.assertTrue(all(p["at"] is None for p in self.poses))                                # no repeated hierarchy path on AirPit

    def test_no_row_names_a_frame_part_or_a_node_without_a_part(self):
        for p in self.poses:
            self.assertNotIn("frame", p["part"].lower())
            self.assertTrue(p["part"])

    def test_the_registry_carries_exactly_the_generated_csharp_and_mirrors_the_sidecar(self):
        self.assertIn(E.render_csharp(self.poses), self.cs_text)
        self.assertEqual(VD.door_pose_errors(self.map, REPO / "tools" / "maps" / "airpit.doors.json", self.entry.get("DoorPoses")), [])
        self.assertEqual(sum(1 for r in self.entry["DoorPoses"] if "switch" in r), 8)
        self.assertEqual(sum(1 for r in self.entry["DoorPoses"] if "switch" not in r), 28)

    def test_the_sidecar_regenerates_byte_for_byte_from_its_rows(self):
        again = E.render_sidecar(self.doc["key"], self.doc["source"], self.doc["poses"])
        self.assertEqual(json.loads(again), self.doc)
        self.assertTrue(again.endswith("}\n"))
        self.assertNotIn("\r", again)
        raw = (REPO / "tools" / "maps" / "airpit.doors.json").read_bytes().decode("utf-8")
        self.assertEqual(raw.replace("\r\n", "\n"), again)

    def test_bay5_and_bowl_have_no_switch_row_and_keep_their_comment(self):
        for stem in ("bay5", "bowl"):
            doc = sidecar_doc(stem)
            self.assertTrue(all("switch" not in p for p in doc["poses"]), stem)
            self.assertEqual(doc["_comment"], E.SIDECAR_COMMENT, stem)                         # their text is byte for byte the old one

    def test_equators_switch_rows_are_its_exit_lamps_and_its_comment_carries_the_switch_paragraph(self):
        doc = sidecar_doc("equator")
        self.assertEqual({p["barrier"] for p in doc["poses"] if "switch" in p}, {"EXIT_LIGHT_EMISSIVE"})
        self.assertEqual(sum(1 for p in doc["poses"] if "switch" in p), 8)
        self.assertEqual(doc["_comment"], E.SIDECAR_COMMENT + E.SIDECAR_COMMENT_SWITCHES)
        self.assertEqual(self.doc["_comment"], E.SIDECAR_COMMENT + E.SIDECAR_COMMENT_SWITCHES)


class AirPitValidatorRuleTests(unittest.TestCase):
    """validate_map_descriptors.door_pose_errors on switch rows and repeated part names, by mutating the AirPit sidecar."""

    @classmethod
    def setUpClass(cls):
        cls.entry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["AirPit"]
        cls.map = json.loads((REPO / "tools" / "maps" / "airpit.json").read_text(encoding="utf-8"))

    def run_case(self, change, registry=None):
        doc = sidecar_doc("airpit")
        change(doc)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "airpit.doors.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            return VD.door_pose_errors(self.map, path, self.entry["DoorPoses"] if registry is None else registry)

    @staticmethod
    def lamp(doc, part="RED"):
        return next(p for p in doc["poses"] if p.get("part") == part and "switch" in p)

    @staticmethod
    def leaf(doc, index=0):
        return [p for p in doc["poses"] if p["part"].startswith("Passport_control_01_Door")][index]

    def test_clean(self):
        self.assertEqual(self.run_case(lambda d: None), [])

    def test_the_switch_key_belongs_to_switch_rows_with_two_booleans_that_differ(self):
        self.assertTrue(self.run_case(lambda d: self.leaf(d).update(switch={"closed": True, "open": False})))     # a leaf is no lamp
        for bad in ({"closed": True, "open": True}, {"closed": True}, {"closed": 1, "open": 0}, {"closed": True, "open": False, "x": 1},
                    "off", None):
            with self.subTest(bad=bad):
                self.assertTrue(self.run_case(lambda d, b=bad: self.lamp(d).update(switch=b)))

    def test_a_switch_row_is_dotanimator_linear_without_a_curve_and_moves_nothing(self):
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(ease="inOutQuint")))
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(source="borrowed", clip="borrowed from X")))
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(ease="curve", curve=[[0.0, 0.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0]])))
        self.assertTrue(self.run_case(lambda d: self.lamp(d)["open"].update(position=[0.0, 1.0, 0.0])))
        self.assertTrue(self.run_case(lambda d: self.lamp(d)["open"].update(euler=[0.0, 0.0, 5.0])))
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(node="")))

    def test_seconds_may_be_zero_only_on_a_switch_row(self):
        self.assertEqual(self.run_case(lambda d: self.lamp(d).update(seconds=0.0)), [])
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(seconds=-0.5)))
        self.assertTrue(self.run_case(lambda d: self.leaf(d).update(seconds=0.0)))
        self.assertTrue(self.run_case(lambda d: self.lamp(d).update(seconds=float("nan"))))

    def test_a_switch_must_be_mirrored_by_the_registry(self):
        def flipped(doc):
            self.lamp(doc)["switch"] = {"closed": False, "open": True}

        errors = self.run_case(flipped)
        self.assertTrue(any("switch" in e for e in errors), errors)
        stripped = [{k: v for k, v in r.items() if k != "switch"} for r in self.entry["DoorPoses"]]
        self.assertTrue(any("switch" in e for e in self.run_case(lambda d: None, registry=stripped)))

    def test_leaves_with_one_name_need_closed_positions_more_than_five_centimetres_apart(self):
        def collide(doc):
            same = [p for p in doc["poses"] if p["part"] == "Passport_control_01_Door (1)"]
            same[1]["closed"]["position"] = [v + (0.03 if i == 0 else 0.0) for i, v in enumerate(same[0]["closed"]["position"])]

        errors = self.run_case(collide)
        self.assertTrue(any("lacks 'at'" in e for e in errors), errors)

        def spread(doc):
            same = [p for p in doc["poses"] if p["part"] == "Passport_control_01_Door (1)"]
            same[1]["closed"]["position"] = [v + (0.06 if i == 0 else 0.0) for i, v in enumerate(same[0]["closed"]["position"])]

        self.assertEqual([e for e in self.run_case(spread) if "lacks 'at'" in e], [])         # told apart; the registry mismatch is the only error
        exact = self.run_case(lambda d: d["poses"].append(copy.deepcopy(self.leaf(d))))
        self.assertTrue(any("lacks 'at'" in e for e in exact), exact)

    def test_one_barrier_still_has_at_on_all_rows_or_none(self):
        self.assertTrue(any("with and without 'at'" in e for e in self.run_case(lambda d: self.leaf(d).update(at=[1.0, 2.0, 3.0]))))

    def test_the_bus_rows_follow_the_borrowed_clip_wording(self):
        bus = lambda d: [p for p in d["poses"] if p["barrier"] == "BUS_DOORS"][0]
        self.assertTrue(self.run_case(lambda d: bus(d).update(clip="mine")))
        self.assertTrue(self.run_case(lambda d: bus(d).update(source="clip", ease="smoothstep")))

    def test_every_pose_barrier_must_be_an_opened_barrier_or_a_lamp_group(self):
        self.assertTrue(any("not an opened_barriers entry" in e
                            for e in self.run_case(lambda d: self.leaf(d).update(barrier="PASSPORT_CONTROL_EMISSIVE_X"))))
        # BUS_LIGHT is a lamp group (every row a switch, no gate of any role): clean; one transform row in it, or a gate role, ends that
        self.assertEqual(self.run_case(lambda d: None), [])
        bus_door = lambda d: next(p for p in d["poses"] if p["barrier"] == "BUS_DOORS")
        errors = self.run_case(lambda d: bus_door(d).update(barrier="BUS_LIGHT"))
        self.assertTrue(any("lamp group" in e for e in errors), errors)
        held = dict(self.map, held_gates=[*self.map["held_gates"], "BUS_LIGHT"])
        self.assertTrue(any("is not an opened_barriers entry" in e for e in
                            VD.door_pose_errors(held, REPO / "tools" / "maps" / "airpit.doors.json", self.entry["DoorPoses"])))


class RealAirPitTests(unittest.TestCase):
    """AirPit's sidecar against the installed Arena and the accepted package (skipped without them)."""

    @classmethod
    def setUpClass(cls):
        if not (ARENA_DATA / "level28").is_file():
            raise unittest.SkipTest("Arena is not installed")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = REPO / "work" / "extract" / "airpit-native-v10"
        cls.package = package if (package / "scenes" / "Arena_Airpit_TeamFight_DesignStuff.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_airpit", "auto", cls.package)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("airpit")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_airpit", "auto", None)[0])               # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_scan_reads_the_passport_root_and_the_three_bus_lamps_and_skips_the_glow_nodes(self):
        check = [line for line in self.summary if line.startswith("decode self-check:")][0]
        self.assertIn("21 DotAnimator object(s), 27 element(s)", check)                      # 16 leaves + RED + GREEN (18 / 18) + the 3 bus lamps (3 / 9)
        scan = [line for line in self.summary if line.startswith("scan PASSPORT_CONTROL_DOORS")][0]
        self.assertIn("18 pose(s) (2 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertNotIn("part-level", scan)                                                 # the passport scan has no glow node
        lamps = [line for line in self.summary if line.startswith("scan BUS_LIGHT")][0]
        self.assertIn("3 DotAnimator(s), 9 element(s), 6 pose(s) (6 switch row(s)), 0 inactive, 0 switch element(s) skipped, "
                      "3 part-level switch(es) skipped", lamps)
        glow = [line for line in self.summary if "skipped part-level switch" in line]
        self.assertEqual(sorted(line.rsplit(": ", 1)[1] for line in glow), ["BUS_LIGHT/Exit1", "BUS_LIGHT/Exit2", "BUS_LIGHT/Exit3"])
        self.assertEqual(self.summary[-1], "poses 36: 24 dotanimator, 12 borrowed")
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 36 pose(s) exist in airpit-native-v10") for line in self.summary))
        self.assertEqual(sum(1 for line in self.summary if "lender twin" in line), 2)

    def test_every_switch_of_the_surveyed_levels_flips_the_state_of_its_node(self):
        # the evidence behind payload word 8 (2026-10-24): 23 of 23 kind-3 elements set the OPPOSITE of their target's scene state
        seen = 0
        for level in (57, 28):
            scene = E.ArenaScene(ARENA_DATA, level)
            for tp in scene.tr:
                for obj in scene.monobehaviours(tp):
                    if scene.mono_class(obj) != E.DOT_SCRIPT:
                        continue
                    for element in E.decode_dot_animator(obj.get_raw_data()).elements:
                        if element.kind != E.DOT_KIND_SWITCH:
                            continue
                        target = scene.go2tr[element.target_path]
                        scene_state = scene.go[scene.tr[target]["m_GameObject"]["m_PathID"]]["m_IsActive"]
                        self.assertNotEqual(element.active, scene_state, scene.path(target))
                        seen += 1
        self.assertEqual(seen, 23)

    def test_the_lenders_and_borrowers_of_the_bus_doors_are_what_the_notes_say(self):
        scene = E.ArenaScene(ARENA_DATA, 28)
        root = scene.find_path("BUS_DOORS")[0]
        by_name = {scene.name(c): c for c in scene.children(root)}
        for name in ("Apron_bus_MAZ_doors", "Apron_bus_MAZ_doors (1)", "Apron_bus_MAZ_doors (2)"):
            self.assertEqual(scene.animator_clip_counts(by_name[name]), [0], name)           # an Animator whose controller has no clip
        for name in ("Apron_bus_MAZ_doors (3)", "Apron_bus_MAZ_doors (4)", "Apron_bus_MAZ_doors (5)"):
            self.assertEqual(scene.animator_clip_counts(by_name[name]), [], name)            # nothing drives the back row


class RealArenaDotAnimatorTests(unittest.TestCase):
    """The DotAnimator decode on the installed Arena (skipped without it): the layout holds on every DotAnimator of the five
    surveyed levels, and the tracked sidecars are what the installed Arena yields."""

    @classmethod
    def setUpClass(cls):
        if not (ARENA_DATA / "level57").is_file() or not (ARENA_DATA / "level88").is_file():
            raise unittest.SkipTest("Arena is not installed")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")

    def test_the_layout_holds_on_every_dotanimator_of_the_surveyed_levels(self):
        expected = {57: (12, 20), 61: (12, 20), 88: (11, 11), 28: (21, 27), 70: (4, 4)}
        total = 0
        for level, (objects, elements) in expected.items():
            with self.subTest(level=level):
                scene = E.ArenaScene(ARENA_DATA, level)
                animators = [E.decode_dot_animator(obj.get_raw_data())                              # raises unless offset == length
                             for tp in scene.tr for obj in scene.monobehaviours(tp) if scene.mono_class(obj) == E.DOT_SCRIPT]
                self.assertEqual((len(animators), sum(len(a.elements) for a in animators)), (objects, elements))
                total += elements
                self.assertTrue(all(e.kind in (1, 2, 3) for a in animators for e in a.elements))
        self.assertEqual(total, 82)

    def test_equators_and_bay5s_sidecars_are_what_the_installed_arena_yields(self):
        for map_key, stem, package in (("arena_equator", "equator", "equator-native-v5"), ("arena_bay5", "bay5", "bay5-native-v5")):
            with self.subTest(map_key):
                pkg = REPO / "work" / "extract" / package
                text, source, summary = E.extract(map_key, "auto", pkg if (pkg / "scenes").is_dir() else None)
                tracked = sidecar_doc(stem)
                fresh = json.loads(text)
                self.assertEqual(fresh["poses"], tracked["poses"])
                strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
                self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
                self.assertEqual(text, E.extract(map_key, "auto", None)[0])                          # byte-stable, with or without the package
                self.assertTrue(any(line.startswith("decode self-check:") for line in summary))
                self.assertNotIn("\r", text)

    def test_every_dotanimator_of_level_88_is_under_a_scan_root(self):
        text, _, summary = E.extract("arena_bay5", "auto", None)
        check = [line for line in summary if line.startswith("decode self-check:")][0]
        self.assertIn("11 DotAnimator object(s), 11 element(s)", check)

    def test_equators_scans_find_the_eight_leaf_animators_and_the_four_exit_lamps_and_skip_the_glow_nodes(self):
        _, _, summary = E.extract("arena_equator", "auto", None)
        self.assertIn("12 DotAnimator object(s), 20 element(s)", [line for line in summary if line.startswith("decode self-check:")][0])   # 8 + 4 lamps (12 elements)
        booth = [line for line in summary if line.startswith("scan SPAWN_DOORS")][0]
        self.assertIn("8 DotAnimator(s), 8 element(s), 8 pose(s) (0 switch row(s)), 0 inactive, 0 switch element(s) skipped", booth)
        self.assertNotIn("part-level", booth)
        lamps = [line for line in summary if line.startswith("scan EXIT_LIGHT_EMISSIVE")][0]
        self.assertIn("4 DotAnimator(s), 12 element(s), 8 pose(s) (8 switch row(s)), 0 inactive, 0 switch element(s) skipped, "
                      "4 part-level switch(es) skipped", lamps)
        glow = [line for line in summary if "skipped part-level switch" in line]
        self.assertEqual(len(glow), 4)
        self.assertTrue(all("EXIT_LIGHT_EMISSIVE/Exit1 (" in line for line in glow))
        self.assertIn("poses 18: 16 dotanimator, 2 borrowed", summary[-1])

    def test_a_borrowed_gate_with_its_own_script_would_be_refused(self):
        scene = E.ArenaScene(ARENA_DATA, 57)               # level 57 holds the booth leaves WITH a DotAnimator
        spec = {"barrier": "SPAWN_DOORS/Door_Sliding_Respawn (1)", "parts": ["Door_Sliding_Respawn_L"],
                "lender": {"barrier": "x"}, "mode": "absolute", "at": False}
        with self.assertRaisesRegex(E.DoorPoseError, "DotAnimator of its own"):
            E.build_borrowed(scene, "Arena_Equator_TeamFight_DesignStuff", spec, [])


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealArenaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = PACKAGE if (PACKAGE / "scenes" / "Arena_Bowl_TeamFight_DesignStuff.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_bowl", "auto", package)
        cls.fresh = json.loads(cls.text)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = json.loads(SIDECAR.read_text(encoding="utf-8"))
        # the Arena build is recorded, not compared: a hotfix that leaves the clips alone must not fail this test
        self.assertEqual(self.fresh["poses"], tracked["poses"])
        self.assertEqual({k: v for k, v in self.fresh["source"].items() if k != "arena_version"},
                         {k: v for k, v in tracked["source"].items() if k != "arena_version"})

    def test_all_four_animators_are_gates_and_every_hash_resolved(self):
        self.assertTrue(self.summary[0].endswith("4 animators (4 below opened barriers)"), self.summary[0])
        self.assertEqual(sum(1 for line in self.summary if line.startswith("gate ")), 4)
        self.assertTrue(all("transition into open clip yes" in line for line in self.summary if "transition into open clip" in line))

    def test_the_sidecar_text_is_what_the_cli_writes(self):
        self.assertTrue(self.text.endswith("}\n"))
        self.assertNotIn("\r", self.text)

    def test_airpits_bus_doors_carry_an_empty_controller_and_are_ignored(self):
        airpit = json.loads((REPO / "tools" / "maps" / "airpit.json").read_text(encoding="utf-8"))
        scene = E.ArenaScene(ARENA_DATA, E.scene_level_index("arena_airpit", "Arena_Airpit_TeamFight_DesignStuff"))
        gates, ignored = E.read_gates(scene, airpit["opened_barriers"])
        self.assertEqual(gates, [])
        self.assertEqual(len(ignored), 3)
        self.assertTrue(all(path.startswith("BUS_DOORS/Apron_bus_MAZ_doors") and "has no clips" in path for path in ignored), ignored)

    def test_the_decode_self_check_runs_on_every_gate(self):
        checks = [line for line in self.summary if "decode self-check:" in line]
        self.assertEqual(len(checks), 4)

    def test_the_extractor_refuses_an_unknown_map(self):
        with self.assertRaises(E.DoorPoseError):
            E.extract("arena_unknown", "auto", None)

# ---------------------------------------------------------------------------------------------------------------
# Iceberg (2026-10-30, PLAN-ICEBERG item 8): five sliding gates in two groups and one rotating gate, eleven DotAnimators on level 376
# ---------------------------------------------------------------------------------------------------------------

ICEBERG_SLIDING_A = "DOORS/GATES_A/sanatorium_resp_gate"
ICEBERG_SLIDING_B = "DOORS/GATES_B/sanatorium_resp_gate"
ICEBERG_MOTOR = "DOORS/GATES_B/Sanatorium_CheckPoint_Gate"
ICEBERG_BARRIERS = (ICEBERG_SLIDING_A, ICEBERG_SLIDING_B, ICEBERG_MOTOR)
ICEBERG_SCAN = {"root": "DOORS", "depth": 3, "at": True}


def iceberg_scene():
    """Arena's DOORS group in miniature: two sliding gates under GATES_A, three under GATES_B (every gate has the same name as its
    neighbours and two telescoping leaves, so the path DOORS/GATES_A/sanatorium_resp_gate occurs twice) and the motor gate, whose own
    object turns about x. The numbers are the real ones (docs/progress/iceberg-release.md)."""
    sc = FakeScene()
    doors = sc.add("DOORS")
    groups = {"GATES_A": (sc.add("GATES_A", doors, pos=(82.0, 2.0, -90.0)), ((0.382, 0.176, -3.689), (0.382, 0.176, 3.875)), (4.0, 5.0)),
              "GATES_B": (sc.add("GATES_B", doors, pos=(-36.0, 3.0, -81.0)), ((-0.042, 0.091, -4.925), (-0.042, 0.091, -0.778),
                                                                              (-0.042, 0.091, 3.343)), (2.0, 2.5))}
    for _, (group, spots, (seconds_a, seconds_b)) in groups.items():
        for spot in spots:
            gate = sc.add("sanatorium_resp_gate", group, pos=spot)
            leaf_a = sc.add("sanatorium_resp_gate_A", gate, pos=(0.0, 0.063, 0.82))
            leaf_b = sc.add("sanatorium_resp_gate_B", gate, pos=(0.0, 0.001, 2.192))
            sc.add_dot(leaf_a, [dot_element(sc.go_of(leaf_a), 1, seconds_a, 1, (0.0, 0.063, 3.568))])
            sc.add_dot(leaf_b, [dot_element(sc.go_of(leaf_b), 1, seconds_b, 1, (0.0, 0.001, 3.568))])
    motor = sc.add("Sanatorium_CheckPoint_Gate", groups["GATES_B"][0], pos=(-50.237, 3.713, 9.371), euler=(-90.0, 0.0, 0.0))
    sc.add_dot(motor, [dot_element(sc.go_of(motor), 2, 3.0, 1, (-214.082, 0.0, 0.0))])
    return sc


class IcebergSyntheticTests(unittest.TestCase):
    """The scan row of Iceberg on a hand-made DOORS group: no Arena file."""

    def poses(self, scan=ICEBERG_SCAN):
        return E.scan_dot_animators(iceberg_scene(), "S", scan).poses

    def test_the_row_scans_doors_at_depth_three_and_tells_the_instances_apart_by_at(self):
        row = E.DOT_SOURCES["arena_iceberg"]
        self.assertEqual(row["scene"], "Arena_Sanatorium_CheckPoint_DesignStuff")
        self.assertEqual(row["scans"], [ICEBERG_SCAN])
        self.assertEqual(row["descriptor"], REPO / "tools" / "maps" / "iceberg.json")
        self.assertNotIn("borrowed", row)                                            # every gate has a DotAnimator of its own
        self.assertEqual(E.scene_level_index("arena_iceberg", row["scene"]), 376)    # the key-sources row stage 2 uses
        poses = self.poses()
        E.check_identities(poses)
        self.assertEqual(len(poses), 11)
        counts = {}
        for p in poses:
            counts[p.barrier] = counts.get(p.barrier, 0) + 1
        self.assertEqual(counts, {ICEBERG_SLIDING_A: 4, ICEBERG_SLIDING_B: 6, ICEBERG_MOTOR: 1})
        self.assertTrue(all(p.at is not None for p in poses))
        self.assertEqual(sorted({tuple(tidy3(p.at)) for p in poses if p.barrier == ICEBERG_SLIDING_A}),
                         [(82.382, 2.176, -93.689), (82.382, 2.176, -86.125)])

    def test_a_depth_two_scan_cannot_tell_the_gates_of_one_group_apart(self):
        # the barrier would be DOORS/GATES_A and every gate a part of the same name; their leaves repeat (part, node, at)
        poses = self.poses(dict(ICEBERG_SCAN, depth=2))
        with self.assertRaisesRegex(E.DoorPoseError, "occurs twice at"):
            E.check_identities(poses)

    def test_without_at_the_repeated_gate_paths_are_refused(self):
        with self.assertRaisesRegex(E.DoorPoseError, "lacks 'at'"):
            E.check_identities(self.poses(dict(ICEBERG_SCAN, at=False)))

    def test_the_sliding_leaves_telescope_to_one_stop_and_every_drive_is_linear(self):
        poses = [p for p in self.poses() if p.barrier != ICEBERG_MOTOR]
        self.assertEqual({p.part for p in poses}, {"sanatorium_resp_gate_A", "sanatorium_resp_gate_B"})
        for p in poses:
            self.assertEqual((p.node, p.ease, p.curve, p.source, p.clip), ("", "linear", None, "dotanimator", "DotAnimator"))
            self.assertAlmostEqual(math.dist(p.closed_position[:2], p.open_position[:2]), 0.0, places=5)   # the leaf slides along z only
            self.assertAlmostEqual(p.open_position[2], 3.568, places=5)               # both leaves of a gate end on the same stop
        by_part = {(p.barrier, p.part): p.seconds for p in poses}
        self.assertEqual(by_part, {(ICEBERG_SLIDING_A, "sanatorium_resp_gate_A"): 4.0, (ICEBERG_SLIDING_A, "sanatorium_resp_gate_B"): 5.0,
                                   (ICEBERG_SLIDING_B, "sanatorium_resp_gate_A"): 2.0, (ICEBERG_SLIDING_B, "sanatorium_resp_gate_B"): 2.5})

    def test_the_motor_gate_turns_124_degrees_about_x_and_keeps_its_position(self):
        motor = [p for p in self.poses() if p.barrier == ICEBERG_MOTOR]
        self.assertEqual(len(motor), 1)
        p = motor[0]
        self.assertEqual((p.part, p.node, p.seconds, p.ease), ("", "", 3.0, "linear"))   # the barrier root itself moves
        self.assertEqual(tidy3(p.closed_position), tidy3(p.open_position))
        self.assertEqual(tidy3(p.closed_euler), [-90.0, 0.0, 0.0])
        self.assertEqual(tidy3(p.open_euler), [-214.082, 0.0, 0.0])
        # the client slerps between Quaternion.Euler of the two triples: the short way round is the 124 degrees Arena's tween turns
        turn = E.quat_angle(E.euler_to_quat(p.closed_euler), E.euler_to_quat(p.open_euler))
        self.assertAlmostEqual(turn, 124.082, delta=0.01)


class IcebergSidecarTests(unittest.TestCase):
    """The tracked tools/maps/iceberg.doors.json (no Arena, no package)."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("iceberg")
        cls.poses = cls.doc["poses"]

    def test_header(self):
        self.assertEqual(self.doc["schema_version"], 2)
        self.assertEqual(self.doc["key"], "arena_iceberg")
        self.assertEqual(self.doc["source"]["scene"], "Arena_Sanatorium_CheckPoint_DesignStuff")
        self.assertEqual((self.doc["source"]["level"], self.doc["source"]["assets"]), (376, "sharedassets376.assets"))
        self.assertNotIn("extra_scenes", self.doc["source"])
        self.assertTrue(self.doc["_comment"].startswith("Generated by tools/extract/extract_door_poses.py"))
        descriptor = json.loads((REPO / "tools" / "maps" / "iceberg.json").read_text(encoding="utf-8"))
        self.assertIn(self.doc["source"]["scene"], descriptor["all_scene_names"])

    def test_eleven_dotanimator_rows_on_three_barrier_paths(self):
        self.assertEqual(len(self.poses), 11)
        counts = {}
        for p in self.poses:
            self.assertEqual(set(p), set(E_KEYS))
            self.assertEqual((p["source"], p["ease"], p["curve"], p["clip"]), ("dotanimator", "linear", None, "DotAnimator"))
            counts[p["barrier"]] = counts.get(p["barrier"], 0) + 1
        self.assertEqual(counts, {ICEBERG_SLIDING_A: 4, ICEBERG_SLIDING_B: 6, ICEBERG_MOTOR: 1})
        self.assertEqual({p["seconds"] for p in self.poses}, {2.0, 2.5, 3.0, 4.0, 5.0})           # Arena's own, unscaled: 2.0 to 5.0 s

    def test_every_row_is_a_real_move_with_a_unique_identity_and_the_barrier_instance_it_belongs_to(self):
        seen = set()
        for p in self.poses:
            with self.subTest(pose=p["barrier"] + "|" + p["part"] + "|" + str(p["at"])):
                self.assertEqual(len(p["at"]), 3)                                  # all three paths repeat or sit beside a repeat: all carry `at`
                ident = (p["barrier"], p["part"], p["node"], tuple(p["at"]))
                self.assertNotIn(ident, seen)
                seen.add(ident)
                self.assertNotIn("frame", p["part"].lower())
                moved = (math.dist(p["closed"]["position"], p["open"]["position"]) > 0.01
                         or max(abs(a - b) for a, b in zip(p["closed"]["euler"], p["open"]["euler"])) > 1.0)
                self.assertTrue(moved)

    def test_the_decoded_gates(self):
        gates = {}
        for p in self.poses:
            if p["barrier"] != ICEBERG_MOTOR:
                gates.setdefault((p["barrier"], tuple(p["at"])), []).append(p)
        self.assertEqual(sorted(at for _, at in gates), sorted([(82.382, 2.176, -93.689), (82.382, 2.176, -86.125),
                                                                  (-36.042, 3.091, -85.925), (-36.042, 3.091, -81.778),
                                                                  (-36.042, 3.091, -77.657)]))
        for (barrier, at), rows in gates.items():
            with self.subTest(barrier=barrier, at=at):
                by_part = {r["part"]: r for r in rows}
                self.assertEqual(sorted(by_part), ["sanatorium_resp_gate_A", "sanatorium_resp_gate_B"])
                a, b = by_part["sanatorium_resp_gate_A"], by_part["sanatorium_resp_gate_B"]
                self.assertEqual((a["closed"]["position"], a["open"]["position"]), ([0.0, 0.063, 0.82], [0.0, 0.063, 3.568]))
                self.assertEqual((b["closed"]["position"], b["open"]["position"]), ([0.0, 0.001, 2.192], [0.0, 0.001, 3.568]))
                self.assertEqual((a["seconds"], b["seconds"]), (4.0, 5.0) if barrier == ICEBERG_SLIDING_A else (2.0, 2.5))
        motor = [p for p in self.poses if p["barrier"] == ICEBERG_MOTOR][0]
        self.assertEqual((motor["part"], motor["node"], motor["seconds"], motor["at"]), ("", "", 3.0, [-38.908, 6.439, -75.664]))
        self.assertEqual(motor["closed"], {"position": [-50.237, 3.713, 9.371], "euler": [-90.0, 0.0, 0.0]})
        self.assertEqual(motor["open"], {"position": [-50.237, 3.713, 9.371], "euler": [-214.082, 0.0, 0.0]})

    def test_the_text_is_what_the_cli_writes(self):
        text = (REPO / "tools" / "maps" / "iceberg.doors.json").read_text(encoding="utf-8")        # text mode: CRLF reads as LF
        self.assertEqual(text, json.dumps(self.doc, indent=2, ensure_ascii=False) + "\n")

    def test_the_csharp_the_registry_must_carry_renders_and_parses_back_to_the_sidecar(self):
        self.assertEqual(E.render_csharp(self.poses).count("new ArenaDoorPose("), 11)
        for pose in self.poses:
            text = E.render_csharp([pose], indent="").replace("\n", " ")
            self.assertEqual(VD.parse_door_pose_literal(text.rstrip(",")), pose)

    def test_the_descriptor_lists_exactly_these_barriers_and_all_of_them_are_start_gates(self):
        # validate_map_descriptors accepts a pose barrier only as an opened_barriers entry (or a lamp group): the barrier is the gate
        # itself, not DOORS/GATES_A (PLAN-ICEBERG's first draft), because the gates of a group share a name and the rows name the gates.
        descriptor = json.loads((REPO / "tools" / "maps" / "iceberg.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(descriptor["opened_barriers"]), sorted(ICEBERG_BARRIERS))
        self.assertEqual(sorted(descriptor["start_gates"]), sorted(ICEBERG_BARRIERS))
        self.assertEqual(descriptor["held_gates"], [])


class RealIcebergTests(unittest.TestCase):
    """Iceberg's sidecar against the installed Arena (skipped without it): the tracked file is what the extractor yields, and the scan
    covers every DotAnimator of level 376."""

    @classmethod
    def setUpClass(cls):
        if not (ARENA_DATA / "level376").is_file() or not (ARENA_DATA / "sharedassets376.assets").is_file():
            raise unittest.SkipTest("Arena is not installed")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = Path(os.environ.get("ARENAMAPPORT_EXTRACT_ROOT", REPO / "work" / "extract")) / "iceberg-native-v2"
        cls.package = package if (package / "scenes" / "Arena_Sanatorium_CheckPoint_DesignStuff.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_iceberg", "auto", cls.package)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("iceberg")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_iceberg", "auto", None)[0])           # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_scan_reads_every_dotanimator_of_level_376_and_decodes_them_exactly(self):
        scene = E.ArenaScene(ARENA_DATA, 376)
        animators = [E.decode_dot_animator(obj.get_raw_data())                              # raises unless offset == length
                     for tp in scene.tr for obj in scene.monobehaviours(tp) if scene.mono_class(obj) == E.DOT_SCRIPT]
        self.assertEqual((len(animators), sum(len(a.elements) for a in animators)), (11, 11))
        self.assertTrue(all(e.kind == E.DOT_KIND_MOVE or e.kind == E.DOT_KIND_ROTATE for a in animators for e in a.elements))
        self.assertTrue(all(E.dot_ease_name(e.ease) == "linear" for a in animators for e in a.elements))
        check = [line for line in self.summary if line.startswith("decode self-check:")][0]
        self.assertIn("11 DotAnimator object(s), 11 element(s)", check)
        scan = [line for line in self.summary if line.startswith("scan DOORS")][0]
        self.assertIn("11 DotAnimator(s), 11 element(s), 11 pose(s) (0 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertEqual(self.summary[-1], "poses 11: 11 dotanimator")
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 11 pose(s) exist in iceberg-native-v2") for line in self.summary))


# ---------------------------------------------------------------------------------------------------------------
# Autoservice (2026-11-11, PLAN-AUTOSERVICE item 7): four Mecanim gates whose Animators sit on the barrier roots and whose controllers
# live in sharedassets70.assets, an equator shutter whose scene colliders disagree with the clip, and four DotAnimator lamps. One sidecar,
# two extraction paths (extract_combined).
# ---------------------------------------------------------------------------------------------------------------

AUTOSERVICE_SCENE = "Arena_AutoService_TeamFight_DesignStuff"
AUTOSERVICE_GATES = ("DOORS/big_gate_metal", "DOORS/equator_roller_shutters_01",
                     "DOORS/roller_shutters_techlight_01", "DOORS/roller_shutters_techlight_01 (1)")
AUTOSERVICE_SHUTTER = "DOORS/equator_roller_shutters_01"
AUTOSERVICE_OVERRIDE_NODES = ("roller_shutters_01_BALLISTIC_metalthin", "roller_shutters_01_COLLIDER", "roller_shutters_01_SHADOW_LOD0")


class FakeShared:
    """A stand-in for a UnityPy object: a type name and a typetree."""

    def __init__(self, kind, typetree):
        self.type = types.SimpleNamespace(name=kind)
        self._typetree = typetree

    def read_typetree(self):
        return self._typetree


class AutoserviceSyntheticTests(unittest.TestCase):
    def test_arenas_spelling_clossed_is_a_closed_clip_name(self):
        self.assertTrue(E.is_closed_clip_name("1_big_gate_metal_animation_clossed"))
        self.assertTrue(E.is_closed_clip_name("Gate_CLOSSED"))
        self.assertTrue(E.is_closed_clip_name("Gate_closed"))
        self.assertFalse(E.is_closed_clip_name("1_big_gate_metal_animation"))
        self.assertEqual(E.pick_open_clip(["2_roller_shutters_techlight_01_animation_clossed", "2_roller_shutters_techlight_01_animation"]),
                         "2_roller_shutters_techlight_01_animation")
        with self.assertRaises(E.DoorPoseError):                       # both clips closed: still no open clip
            E.pick_open_clip(["a_clossed", "b_closed"])

    def test_an_animator_on_the_barrier_root_is_a_gate_only_when_the_row_says_so(self):
        barriers = list(AUTOSERVICE_GATES)
        self.assertIsNone(E.split_gate_path("DOORS/big_gate_metal", barriers))                          # the default: the root itself is no gate
        self.assertEqual(E.split_gate_path("DOORS/big_gate_metal", barriers, True), ("DOORS/big_gate_metal", "", ""))
        self.assertEqual(E.split_gate_path("DOORS/roller_shutters_techlight_01 (1)", barriers, True),
                         ("DOORS/roller_shutters_techlight_01 (1)", "", ""))
        # the numbered twin is its own barrier: "roller_shutters_techlight_01" is not a prefix of "... (1)" at a path boundary
        self.assertEqual(E.split_gate_path("DOORS/roller_shutters_techlight_01/Leaf", barriers, True),
                         ("DOORS/roller_shutters_techlight_01", "Leaf", ""))
        self.assertIsNone(E.split_gate_path("DOORS/LIGHT_1", barriers, True))                           # a lamp, not a gate
        self.assertIsNone(E.split_gate_path("SCAV_SPECTATORS/Arena_NewFans_01", barriers, True))

    def test_the_other_maps_keep_the_old_rule_for_a_root_animator(self):
        for key, row in E.MAP_SOURCES.items():
            if key != "arena_autoservice":
                self.assertFalse(row.get("root_animators"), key)
                self.assertFalse(row.get("clip_levels"), key)
                self.assertFalse(row.get("accepted_closed_offsets"), key)

    def test_find_clip_looks_in_the_scenes_own_shared_file_first_and_then_in_the_extra_ones(self):
        own_clip = FakeShared("AnimationClip", {"m_Name": "Own_open"})
        far_clip = FakeShared("AnimationClip", {"m_Name": "Far_open"})
        own = FakeShared("AnimatorController", {"m_Name": "ctl", "m_AnimationClips": [own_clip]})
        far = FakeShared("AnimatorController", {"m_Name": "far_ctl", "m_AnimationClips": [far_clip]})
        scene = types.SimpleNamespace(
            shared_name="sharedassets136.assets", extra_shared_names=["sharedassets70.assets"],
            files={"sharedassets136.assets": {1: own}, "sharedassets70.assets": {1: far, 2: FakeShared("AnimationClip", {})}},
            deref=lambda obj, pptr: pptr)
        self.assertEqual(E.find_clip(scene, "ctl", "Own_open"), {"m_Name": "Own_open"})
        self.assertEqual(E.find_clip(scene, "far_ctl", "Far_open"), {"m_Name": "Far_open"})
        with self.assertRaises(E.DoorPoseError):
            E.find_clip(scene, "far_ctl", "Own_open")
        scene.extra_shared_names = []                                  # without the extra file the controller is not found
        with self.assertRaises(E.DoorPoseError):
            E.find_clip(scene, "far_ctl", "Far_open")
        self.assertEqual(E.ArenaScene.extra_shared_names, ())          # the class default every other scene keeps

    def channels(self, start, end):
        keys = [[(NEG_INF, 0, 0, 0, s), (0.0, 0, 0, 0, s), (2.0, 0, 0, 0, e)] for s, e in zip(start, end)]
        return {E.BIND_POSITION: E.Channel(1, E.BIND_POSITION, [E.Curve(keys=k) for k in keys])}

    def test_a_reviewed_closed_offset_is_a_warning_and_the_scene_pose_is_written(self):
        open_ch = self.channels((0.0, 0.0, 0.978), (0.0, 0.0, 3.008))
        closed = self.channels((0.0, 0.0, 0.978), (0.0, 0.0, 0.978))
        solved, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), open_ch, closed, "n", 2.0, accepted_offset=0.978)
        self.assertEqual([level for level, _ in issues], ["warn"])
        self.assertIn("accepted by the reviewed override", issues[0][1])
        self.assertEqual(solved["closed_position"], [0.0, 0.0, 0.0])           # the SCENE's pose, never the clip's
        self.assertEqual(solved["open_position"], [0.0, 0.0, 3.008])
        # without the override the same data stops the tool, and a different offset is no match for the pinned one
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), open_ch, closed, "n", 2.0)
        self.assertEqual([level for level, _ in issues], ["error"])
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), open_ch, closed, "n", 2.0, accepted_offset=0.5)
        self.assertEqual([level for level, _ in issues], ["error"])
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), open_ch, closed, "n", 2.0, accepted_offset=0.978 + 0.02)
        self.assertEqual([level for level, _ in issues], ["error"])             # 2 cm beyond the pinned value: outside ACCEPTED_OFFSET_TOL
        # a node that agrees with its clip needs no override and stays silent
        agree = self.channels((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        _, issues, _ = E.solve_node((0.0, 0.0, 0.0), (0, 0, 0, 1), (1, 1, 1), agree, agree, "n", 2.0, accepted_offset=0.978)
        self.assertEqual(issues, [])

    def test_the_override_row_is_pinned_to_three_named_nodes_of_the_equator_shutter(self):
        row = E.MAP_SOURCES["arena_autoservice"]
        self.assertEqual(row["accepted_closed_offsets"], {AUTOSERVICE_SHUTTER: {name: 0.978 for name in AUTOSERVICE_OVERRIDE_NODES}})
        self.assertEqual(row["barriers"], list(AUTOSERVICE_GATES))
        self.assertEqual((row["clip_levels"], row["root_animators"], row["scene"]), ([70], True, AUTOSERVICE_SCENE))
        self.assertLess(E.ACCEPTED_OFFSET_TOL, 0.01)

    def fake_text(self, key, rows, source=None):
        return E.render_sidecar(key, source or {"scene": "S", "level": 1, "assets": "sharedassets1.assets", "arena_version": "x"}, rows)

    def row(self, barrier, part, node="", switch=None):
        pose = E.NodePose(barrier, part, node, "DotAnimator" if switch else "clip_x", 1.0, [0, 0, 0], [0, 0, 0],
                          [0, 0, 1], [0, 0, 0], True, E.SOURCE_DOT if switch else E.SOURCE_CLIP,
                          E.EASE_LINEAR if switch else E.EASE_SMOOTHSTEP, None, None, "S", switch)
        return E.sidecar_pose(pose)

    def test_extract_runs_both_paths_for_exactly_the_maps_that_are_in_both_tables(self):
        from unittest import mock
        self.assertEqual(set(E.MAP_SOURCES) & set(E.DOT_SOURCES), {"arena_autoservice"})
        clip = self.row("DOORS/g", "leaf")
        lamp = self.row("DOORS", "LIGHT_1", "GREEN", (False, True))
        with mock.patch.object(E, "extract_clips", return_value=(self.fake_text("k", [clip]), {"scene": "S", "level": 1, "assets": "sharedassets1.assets",
                                                                                                 "arena_version": "x", "extra_assets": ["sharedassets9.assets"]}, ["clips"])) as c, \
                mock.patch.object(E, "extract_dot", return_value=(self.fake_text("k", [lamp]), {"scene": "S", "level": 1, "assets": "sharedassets1.assets",
                                                                                                 "arena_version": "x"}, ["dots"])) as d:
            text, source, summary = E.extract("arena_autoservice", "auto", None)
            self.assertEqual((c.call_count, d.call_count), (1, 1))
        doc = json.loads(text)
        self.assertEqual([p["part"] for p in doc["poses"]], ["leaf", "LIGHT_1"])                    # the clip rows first, then the lamps
        self.assertEqual(doc["source"]["extra_assets"], ["sharedassets9.assets"])
        self.assertEqual(doc["key"], "arena_autoservice")                                          # the merged sidecar carries the map's key
        self.assertIn("== clip path (1 rows)", summary)
        self.assertIn("== DotAnimator path (1 rows)", summary)
        self.assertIn("switch", doc["poses"][1])
        self.assertIn("switch rows", doc["_comment"])                                              # the comment grows with the switch rows
        # a map in one table only still runs one path
        for key, expect in (("arena_bowl", "extract_clips"), ("arena_equator", "extract_dot")):
            with mock.patch.object(E, "extract_clips", return_value=("c", {}, [])) as c, mock.patch.object(E, "extract_dot", return_value=("d", {}, [])) as d, \
                    mock.patch.object(E, "extract_combined") as both:
                E.extract(key, "auto", None)
                self.assertEqual((c.call_count, d.call_count, both.call_count), (1, 0, 0) if expect == "extract_clips" else (0, 1, 0), key)

    def test_the_two_paths_must_agree_on_the_scene_and_never_claim_a_node_twice(self):
        from unittest import mock
        source = {"scene": "S", "level": 1, "assets": "sharedassets1.assets", "arena_version": "x"}
        clip = self.row("DOORS/g", "leaf")
        for other_source, rows, why in (({**source, "level": 2}, [self.row("DOORS", "LIGHT_1", "GREEN", (False, True))], "level"),
                                        ({**source, "arena_version": "y"}, [self.row("DOORS", "LIGHT_1", "GREEN", (False, True))], "arena_version"),
                                        ({**source, "extra_scenes": [{"scene": "T", "level": 3, "assets": "sharedassets3.assets"}]},
                                         [self.row("DOORS", "LIGHT_1", "GREEN", (False, True))], "extra_scenes"),
                                        (source, [self.row("DOORS/g", "leaf")], "same node")):
            with self.subTest(why), mock.patch.object(E, "extract_clips", return_value=(self.fake_text("k", [clip]), source, [])), \
                    mock.patch.object(E, "extract_dot", return_value=(self.fake_text("k", rows), other_source, [])):
                with self.assertRaises(E.DoorPoseError):
                    E.extract("arena_autoservice", "auto", None)


def autoservice_descriptor():
    return json.loads((REPO / "tools" / "maps" / "autoservice.json").read_text(encoding="utf-8"))


class AutoserviceSidecarTests(unittest.TestCase):
    """The tracked tools/maps/autoservice.doors.json (no Arena, no package)."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("autoservice")
        cls.poses = cls.doc["poses"]
        cls.motion = [p for p in cls.poses if "switch" not in p]
        cls.lamps = [p for p in cls.poses if "switch" in p]

    def rows_of(self, barrier):
        return [p for p in self.motion if p["barrier"] == barrier]

    def test_header(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (2, "arena_autoservice"))
        source = self.doc["source"]
        self.assertEqual((source["scene"], source["level"], source["assets"]), (AUTOSERVICE_SCENE, 136, "sharedassets136.assets"))
        self.assertEqual(source["extra_assets"], ["sharedassets70.assets"])             # the controllers' file, the ShootOut scene's
        self.assertTrue(source["arena_version"].startswith("0.6."))
        self.assertNotIn("extra_scenes", source)
        self.assertTrue(self.doc["_comment"].startswith("Generated by tools/extract/extract_door_poses.py"))
        self.assertIn(source["scene"], autoservice_descriptor()["all_scene_names"])

    def test_nineteen_clip_rows_then_four_lamp_switches(self):
        self.assertEqual((len(self.poses), len(self.motion), len(self.lamps)), (23, 19, 4))
        self.assertEqual(self.poses[:19], self.motion)                                  # the clip path's rows come first
        for p in self.poses:
            self.assertEqual(tuple(p), E_KEYS + (("switch",) if "switch" in p else ()))
        self.assertEqual({p["source"] for p in self.motion}, {"clip"})
        self.assertEqual({(p["ease"], p["curve"], p["at"]) for p in self.motion}, {("smoothstep", None, None)})
        self.assertEqual([b for b in dict.fromkeys(p["barrier"] for p in self.motion)], list(AUTOSERVICE_GATES))

    def test_the_gate_drives_are_arenas_own_durations_and_part_nodes(self):
        big = self.rows_of(AUTOSERVICE_GATES[0])
        self.assertEqual([(p["part"], p["node"], p["clip"], p["seconds"]) for p in big], [("gate", "", "1_big_gate_metal_animation", 8.0)])
        self.assertEqual((big[0]["closed"], big[0]["open"]), ({"position": [0.0, 3.08, 2.96], "euler": [0.0, 0.0, 0.0]},
                                                             {"position": [0.0, -2.7, 2.96], "euler": [0.0, 0.0, 0.0]}))
        shutter = self.rows_of(AUTOSERVICE_SHUTTER)
        self.assertEqual(sorted(p["part"] for p in shutter), sorted(["roller_shutters_01_BALLISTIC_metalthin", "roller_shutters_01_COLLIDER",
                                                                      "roller_shutters_01_LOD0", "roller_shutters_01_LOD1", "roller_shutters_01_LOD2",
                                                                      "roller_shutters_01_SHADOW_LOD0"]))
        self.assertEqual({(p["node"], p["seconds"], p["clip"]) for p in shutter}, {("", 4.5, "1_equator_roller_shutters_01_animation")})
        self.assertEqual({tuple(p["open"]["position"]) for p in shutter}, {(0.0, 0.0, 3.008)})            # all six end at one open pose
        for barrier in AUTOSERVICE_GATES[2:]:
            rows = self.rows_of(barrier)
            self.assertEqual(len(rows), 6)
            self.assertEqual({(p["node"], p["seconds"], p["clip"]) for p in rows}, {("", 6.733, "2_roller_shutters_techlight_01_animation")})
            self.assertEqual({(tuple(p["closed"]["position"]), tuple(p["open"]["position"])) for p in rows}, {((0.0, 0.0, 0.0), (0.0, 0.0, 2.713))})
        self.assertEqual(self.rows_of(AUTOSERVICE_GATES[2]), [dict(p, barrier=AUTOSERVICE_GATES[2]) for p in self.rows_of(AUTOSERVICE_GATES[3])])

    def test_the_equator_shutters_closed_pose_is_the_scenes_not_the_clips(self):
        # the reviewed override: collider, ballistic collider and shadow stay at the scene's local z 0 (the clip's closed pose is 0.978);
        # the three visual LODs stand at 0.981 in the scene and in the clip. The client compares every node with the row's closed pose
        # (DoorPoseModel.PoseMatchPosition 5 cm), so a clip-closed row would drop these parts to the switch-off.
        closed_z = {p["part"]: p["closed"]["position"][2] for p in self.rows_of(AUTOSERVICE_SHUTTER)}
        for name in AUTOSERVICE_OVERRIDE_NODES:
            self.assertEqual(closed_z[name], 0.0, name)
        for name in ("roller_shutters_01_LOD0", "roller_shutters_01_LOD1", "roller_shutters_01_LOD2"):
            self.assertEqual(closed_z[name], 0.981, name)

    def test_the_four_lamps_flip_green_on_and_red_off_under_one_lamp_group_barrier(self):
        self.assertEqual([(p["barrier"], p["part"], p["node"], p["switch"]["closed"], p["switch"]["open"]) for p in self.lamps],
                         [("DOORS", "LIGHT_1", "GREEN", False, True), ("DOORS", "LIGHT_2", "RED", True, False),
                          ("DOORS", "LIGHT_3", "GREEN", False, True), ("DOORS", "LIGHT_4", "RED", True, False)])
        for p in self.lamps:
            self.assertEqual((p["source"], p["ease"], p["clip"], p["seconds"], p["at"], p["curve"]), ("dotanimator", "linear", "DotAnimator", 0.0, None, None))
            self.assertEqual(p["closed"], p["open"])                                  # a switch moves nothing
        # DOORS is a lamp group: every row a switch row, and no opened_barriers entry (the gates below it are separate barriers)
        self.assertEqual(VD.door_lamp_groups({"opened_barriers": list(AUTOSERVICE_GATES)}, self.poses), {"DOORS"})

    def test_no_row_names_a_frame_part_and_every_motion_part_is_unique_within_its_gate(self):
        for p in self.poses:
            self.assertNotIn("frame", p["part"].lower())
            self.assertTrue(p["part"])
        identities = [(p["barrier"], p["part"], p["node"]) for p in self.poses]
        self.assertEqual(len(identities), len(set(identities)))

    def test_the_text_is_what_the_cli_writes(self):
        text = (REPO / "tools" / "maps" / "autoservice.doors.json").read_text(encoding="utf-8")        # text mode: CRLF reads as LF
        self.assertEqual(text, json.dumps(self.doc, indent=2, ensure_ascii=False) + "\n")
        self.assertEqual(text, E.render_sidecar(self.doc["key"], self.doc["source"], self.poses))
        self.assertIn("switch", self.doc["_comment"])

    def test_the_csharp_the_registry_must_carry_renders_and_parses_back_to_the_sidecar(self):
        self.assertEqual(E.render_csharp(self.poses).count("new ArenaDoorPose("), 23)
        for pose in self.poses:
            text = E.render_csharp([pose], indent="").replace("\n", " ")
            self.assertEqual(VD.parse_door_pose_literal(text.rstrip(",")), pose)

    def test_the_extractor_row_and_the_sidecar_name_the_same_four_gates(self):
        self.assertEqual(list(dict.fromkeys(p["barrier"] for p in self.motion)), E.MAP_SOURCES["arena_autoservice"]["barriers"])
        descriptor = autoservice_descriptor()
        # item 8 puts the four unit paths into the descriptor sidecar (opened_barriers = start_gates, held_gates none); once it has,
        # the extractor row must agree with it (extract_clips refuses a difference) - until then the key is simply absent
        if "opened_barriers" in descriptor:
            self.assertEqual(descriptor["opened_barriers"], list(AUTOSERVICE_GATES))
            self.assertEqual(descriptor.get("start_gates"), list(AUTOSERVICE_GATES))
            self.assertEqual(descriptor.get("held_gates", []), [])

    def test_the_validator_mirrors_the_registry_and_judges_the_barriers_since_the_promotion(self):
        # PLAN-AUTOSERVICE item 12 (2026-11-11): the map left VD.PENDING_MIRROR_KEYS, the registry carries the 23 rows and the descriptor the four gates
        descriptor = autoservice_descriptor()
        path = REPO / "tools" / "maps" / "autoservice.doors.json"
        self.assertNotIn("arena_autoservice", VD.PENDING_MIRROR_KEYS)
        registry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["AutoService"]["DoorPoses"]
        self.assertEqual(len(registry), 23)
        self.assertEqual(VD.door_pose_errors(descriptor, path, registry), [])
        missing = dict(descriptor, opened_barriers=list(AUTOSERVICE_GATES[:2]))
        errors = VD.door_pose_errors(missing, path, registry)
        self.assertEqual(len(errors), 12)                                                    # the twelve techlight rows lose their barrier
        self.assertTrue(all("is not an opened_barriers entry" in e and "techlight" in e for e in errors), errors)
        # the mirror is compared like any other map's: a wrong count, and rows missing altogether, are reported
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, [dict(registry[0])])))
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, None)))
        # the waivers still exist for a pending key (the next map's sidecar may land ahead of its promotion), and only for it
        from unittest.mock import patch
        with patch.object(VD, "PENDING_MIRROR_KEYS", ("arena_autoservice",)):
            self.assertEqual(VD.door_pose_errors(descriptor, path, None), [])
            self.assertTrue(VD.door_pose_errors(dict(descriptor, key="arena_equator"), path, None))

    def test_the_pending_list_holds_only_maps_that_are_not_released(self):
        self.assertFalse(set(VD.PENDING_MIRROR_KEYS) & set(VD.RELEASE_MAP_KEYS))
        # PLAN-YARD item 9 (2026-11-20) staged Yard's door and monitor sidecars ahead of the promotion; item 10 part 2 (2026-11-21) wrote the DoorPoses and
        # ScoreMonitors literals into the descriptor row in the same commit as the bake inputs, so the tuple is empty again (the seam stays for the next map)
        self.assertEqual(list(VD.PENDING_MIRROR_KEYS), [])      # Prison (PLAN-PRISON item 10) and Railway Station (PLAN-RAILWAYSTATION item 9) left it with their descriptor rows, 2026-11-28


class RealAutoserviceTests(unittest.TestCase):
    """Autoservice's sidecar against the installed Arena (skipped without it): the tracked file is what the extractor yields, and the data
    facts the override and the plan's numbers rest on."""

    @classmethod
    def setUpClass(cls):
        for name in ("level136", "sharedassets136.assets", "level70", "sharedassets70.assets"):
            if not (ARENA_DATA / name).is_file():
                raise unittest.SkipTest("Arena is not installed")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = Path(os.environ.get("ARENAMAPPORT_EXTRACT_ROOT", REPO / "work" / "extract")) / "autoservice-native-v2"
        cls.package = package if (package / "scenes" / f"{AUTOSERVICE_SCENE}.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_autoservice", "auto", cls.package)
        cls.scene = E.ArenaScene(ARENA_DATA, 136, [70])
        cls.row = E.MAP_SOURCES["arena_autoservice"]

    def gate_result(self, barrier, accepted=None):
        gates, _ = E.read_gates(self.scene, self.row["barriers"], True)
        gate = [g for g in gates if g.barrier == barrier][0]
        return gate, E.solve_gate(self.scene, gate, accepted)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("autoservice")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_autoservice", "auto", None)[0])           # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_summary_counts_the_four_gates_the_lamps_and_the_accepted_offsets(self):
        self.assertTrue(any(line.endswith("34 animators (4 below opened barriers)") for line in self.summary), self.summary[:3])
        self.assertEqual(sum(1 for line in self.summary if line.startswith("gate ")), 4)
        self.assertEqual(sum(1 for line in self.summary if "transition into open clip yes" in line), 4)
        self.assertEqual(sum(1 for line in self.summary if "decode self-check:" in line and "key spans" in line), 4)
        self.assertEqual(sum(1 for line in self.summary if line.startswith("WARN ") and "accepted by the reviewed override" in line), 3)
        self.assertEqual(sum(1 for line in self.summary if line.startswith("WARN ")), 3)                  # nothing else is off
        scan = [line for line in self.summary if line.startswith("scan DOORS")][0]
        self.assertIn("4 DotAnimator(s), 4 element(s), 4 pose(s) (4 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertEqual(self.summary[-2:], ["poses 4: 4 dotanimator", "== merged sidecar: 23 rows"])
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 19 node(s) exist once in autoservice-native-v2") for line in self.summary))
            self.assertTrue(any(line.startswith("package check: 4 pose(s) exist in autoservice-native-v2") for line in self.summary))

    def test_the_world_drives_are_the_plans_numbers(self):
        # world displacement of the moved node between its closed and its open local pose, composed through the parent chain
        expected = {AUTOSERVICE_GATES[0]: ((0.0, 0.0, 4.403), 8.0), AUTOSERVICE_SHUTTER: ((0.0, 2.560, 0.0), 4.5),
                    AUTOSERVICE_GATES[2]: ((0.0, 4.109, 0.0), 6.733), AUTOSERVICE_GATES[3]: ((0.0, 4.109, 0.0), 6.733)}
        for barrier, (delta, seconds) in expected.items():
            with self.subTest(barrier):
                gate, result = self.gate_result(barrier, self.row.get("accepted_closed_offsets", {}).get(barrier))
                root = self.scene.find_path(barrier)
                self.assertEqual(len(root), 1)
                biggest = [0.0, 0.0, 0.0]
                for pose in result.kept:
                    node = [t for rel, t in self.scene.descendants(root[0]) if rel == "/".join(x for x in (pose.part, pose.node) if x)][0]
                    chain = []
                    t = node
                    while t:
                        chain.append(self.scene.local(t))
                        t = self.scene.tr[t]["m_Father"]["m_PathID"]
                    chain.reverse()
                    closed = list(chain); closed[-1] = (tuple(pose.closed_position), chain[-1][1], chain[-1][2])
                    opened = list(chain); opened[-1] = (tuple(pose.open_position), chain[-1][1], chain[-1][2])
                    drive = [b - a for a, b in zip(E.world_position_of(closed), E.world_position_of(opened))]
                    if math.dist(drive, (0, 0, 0)) > math.dist(biggest, (0, 0, 0)):
                        biggest = drive
                    self.assertAlmostEqual(drive[0], 0.0, delta=0.002)                                   # no sideways drift
                self.assertTrue(all(abs(a - b) < 0.002 for a, b in zip(biggest, delta)), (barrier, biggest, delta))
                self.assertAlmostEqual(result.clip.stop, seconds, delta=0.001)

    def test_without_the_override_exactly_the_three_scene_colliders_stop_the_tool(self):
        _, result = self.gate_result(AUTOSERVICE_SHUTTER)
        errors = [text for level, text in result.issues if level == "error"]
        self.assertEqual(len(errors), 3, errors)
        self.assertEqual(sorted(text.split(":")[0].split("/")[0] for text in errors), sorted(AUTOSERVICE_OVERRIDE_NODES))
        self.assertTrue(all("0.978 m" in text for text in errors), errors)
        _, accepted = self.gate_result(AUTOSERVICE_SHUTTER, self.row["accepted_closed_offsets"][AUTOSERVICE_SHUTTER])
        self.assertEqual([level for level, _ in accepted.issues], ["warn"] * 3)
        for barrier in (AUTOSERVICE_GATES[0], *AUTOSERVICE_GATES[2:]):
            self.assertEqual(self.gate_result(barrier)[1].issues, [], barrier)                          # the other gates agree with their clips
        with self.assertRaises(E.DoorPoseError):                                                       # a stale override entry is refused
            self.gate_result(AUTOSERVICE_GATES[0], {"gate": 0.978, "no_such_node": 0.5})

    def test_the_four_controllers_start_in_their_clossed_state_with_write_defaults(self):
        # the evidence for the override: Arena's Animators begin in the closed clip, so at runtime Arena would write the clip's closed pose
        import UnityPy
        env = UnityPy.load(str(ARENA_DATA / "sharedassets70.assets"))
        seen = []
        for obj in env.objects:
            if obj.type.name != "AnimatorController":
                continue
            tt = obj.read_typetree()
            tos = dict(tt["m_TOS"])
            machine = tt["m_Controller"]["m_StateMachineArray"][0]
            machine = machine["data"] if "data" in machine else machine
            states = [s["data"] if "data" in s else s for s in machine["m_StateConstantArray"]]
            default = states[machine["m_DefaultState"]]
            seen.append(tt["m_Name"])
            self.assertTrue(tos[default["m_NameID"]].endswith("_clossed"), (tt["m_Name"], tos[default["m_NameID"]]))
            self.assertTrue(all(s["m_WriteDefaultValues"] for s in states), tt["m_Name"])
        self.assertEqual(sorted(seen), ["big_gate_metal_controller", "equator_roller_shutters_01_controller", "roller_shutters_techlight_01_controller"])

    def test_the_shootout_scene_holds_the_identical_gates_and_the_same_controllers(self):
        shoot = E.ArenaScene(ARENA_DATA, 70)
        for barrier in AUTOSERVICE_GATES:
            with self.subTest(barrier):
                mine, theirs = self.scene.find_path(barrier), shoot.find_path(barrier)
                self.assertEqual((len(mine), len(theirs)), (1, 1))
                a = {rel: self.scene.local(t) for rel, t in [("", mine[0]), *self.scene.descendants(mine[0])]}
                b = {rel: shoot.local(t) for rel, t in [("", theirs[0]), *shoot.descendants(theirs[0])]}
                self.assertEqual(sorted(a), sorted(b))
                for rel in a:
                    if rel:                                                                            # the roots differ in the pocket frame they sit in
                        self.assertTrue(all(abs(x - y) < 1e-4 for u, v in zip(a[rel], b[rel]) for x, y in zip(u, v)), rel)
                ctl = [self.scene.deref(an, an.read_typetree()["m_Controller"]).path_id for an in self.scene.animators
                       if self.scene.path(self.scene.go2tr[an.read_typetree()["m_GameObject"]["m_PathID"]]) == barrier]
                ctl70 = [shoot.deref(an, an.read_typetree()["m_Controller"]).path_id for an in shoot.animators
                         if shoot.path(shoot.go2tr[an.read_typetree()["m_GameObject"]["m_PathID"]]) == barrier]
                self.assertEqual(ctl, ctl70)

    def test_level_136_alone_cannot_resolve_its_controllers(self):
        alone = E.ArenaScene(ARENA_DATA, 136)
        with self.assertRaises(E.DoorPoseError):
            E.read_gates(alone, self.row["barriers"], True)

    def test_the_gate_clips_are_not_a_key_source_file(self):
        # the stage-2 key table lists no file of level 136, 65 or the clip file; the sidecar copies none of them either
        table = json.loads(E.KEY_SOURCES.read_text(encoding="utf-8"))["maps"]["arena_autoservice"]
        files = {f for entry in table for f in entry["files"]}
        self.assertFalse({n for n in files if n.startswith(("sharedassets70", "sharedassets136"))}, files)


# ---------------------------------------------------------------------------------------------------------------------------------
# Yard (PLAN-YARD item 9, 2026-11-20): DOTween ease 27 = OutBack, the DotAnimator row of Arena_Yard_TeamFight_DesignStuff, the pending seam
# ---------------------------------------------------------------------------------------------------------------------------------

YARD_SCENE = "Arena_Yard_TeamFight_DesignStuff"
YARD_GATE = "DOORS/Metal_gate_1"
YARD_CRADLE = "DOORS/Construction_Cradle_02"


def yard_descriptor():
    return json.loads((REPO / "tools" / "maps" / "yard.json").read_text(encoding="utf-8"))


class OutBackEaseTests(unittest.TestCase):
    """DOTween's Ease.OutBack: the enum number 27 (EFT's DOTween.dll, read with ilspycmd on 2026-11-20: Unset 0, Linear 1, InSine 2 ... InOutQuint 16,
    ... InBack 26, OutBack 27, InOutBack 28, ..., INTERNAL_Zero 36, INTERNAL_Custom 37, which also confirms the two numbers the tool already used) and its
    formula (EaseManager.Evaluate: (t = k - 1) * t * ((s + 1) * t + s) + 1 with s = DOTween.defaultEaseOvershootOrAmplitude = 1.70158)."""

    S = 1.70158

    def f(self, k):
        return E.ease_fraction(E.EASE_OUT_BACK, None, k)

    def test_ease_27_is_out_back_and_the_three_known_numbers_did_not_move(self):
        self.assertEqual(E.DOTWEEN_EASE, {1: "linear", 16: "inOutQuint", 27: "outBack", 37: "curve"})
        self.assertEqual(E.dot_ease_name(27), "outBack")
        for number in (26, 28):                          # InBack and InOutBack stay refused: Arena's gates do not use them
            with self.subTest(number=number), self.assertRaises(E.DoorPoseError):
                E.dot_ease_name(number)
        self.assertEqual(E.OUT_BACK_OVERSHOOT, 1.70158)
        self.assertIn("outBack", E.EASES)
        self.assertIn("outBack", VD.DOOR_EASES)
        self.assertEqual(tuple(E.EASES), tuple(VD.DOOR_EASES))             # the tool and the validator agree on the vocabulary, in the same order

    def test_the_formula_is_dotweens_and_exact_at_the_ends(self):
        for k in (0.0, 0.1, 0.25, 0.37, 0.5, 0.58, 0.9, 0.999, 1.0):
            t = k - 1.0
            self.assertAlmostEqual(self.f(k), t * t * ((self.S + 1.0) * t + self.S) + 1.0, places=12)
        self.assertEqual((self.f(0.0), self.f(1.0)), (0.0, 1.0))
        self.assertEqual((self.f(-3.0), self.f(7.0)), (0.0, 1.0))

    def test_it_crosses_one_peaks_at_one_point_one_and_settles(self):
        cross = 1.0 / (self.S + 1.0)
        peak_at = 1.0 - 2.0 * self.S / (3.0 * (self.S + 1.0))
        self.assertAlmostEqual(cross, 0.37018, places=4)
        self.assertAlmostEqual(peak_at, 0.58012, places=4)
        self.assertAlmostEqual(self.f(cross), 1.0, places=9)
        self.assertAlmostEqual(self.f(peak_at), 1.1000, places=4)
        values = [self.f(i / 1000) for i in range(1001)]
        self.assertAlmostEqual(max(values), 1.1, places=3)
        top = values.index(max(values))
        self.assertTrue(all(b >= a - 1e-12 for a, b in zip(values[:top], values[1:top + 1])))        # monotone up to the peak
        self.assertTrue(all(b <= a + 1e-12 for a, b in zip(values[top:], values[top + 1:])))         # and monotone down to 1 after it
        self.assertEqual(values[-1], 1.0)
        self.assertTrue(all(v > 1.0 for v in values[371:1000]))

    def test_the_renderer_adds_the_out_back_sentence_only_to_a_sidecar_that_uses_it(self):
        def row(ease, part="P"):
            return {"barrier": "B", "part": part, "node": "", "clip": "DotAnimator", "source": "dotanimator", "seconds": 1.0, "ease": ease,
                    "curve": None, "at": None, "closed": {"position": [0, 0, 0], "euler": [0, 0, 0]},
                    "open": {"position": [0, 0, 1], "euler": [0, 0, 0]}}
        source = {"scene": "S", "level": 1, "assets": "sharedassets1.assets", "arena_version": "x"}
        plain = json.loads(E.render_sidecar("k", source, [row("linear")]))["_comment"]
        with_ease = json.loads(E.render_sidecar("k", source, [row("linear"), row("outBack", "Q")]))["_comment"]
        self.assertEqual(plain, E.SIDECAR_COMMENT)                           # the six released sidecars keep their text byte for byte
        self.assertEqual(with_ease, E.SIDECAR_COMMENT + E.SIDECAR_COMMENT_OUT_BACK)
        self.assertIn("1.70158", with_ease)


class YardDoorSidecarTests(unittest.TestCase):
    """The tracked tools/maps/yard.doors.json (no Arena): three DotAnimator rows, written by the extractor on 2026-11-20 from Arena 0.6.2.0.48473."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("yard")
        cls.rows = cls.doc["poses"]

    def test_the_header_and_the_source(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (2, "arena_yard"))
        self.assertEqual(self.doc["source"], {"scene": YARD_SCENE, "level": 317, "assets": "sharedassets317.assets", "arena_version": "0.6.2.0.48473"})
        self.assertEqual(E.scene_level_index("arena_yard", YARD_SCENE), 317)
        self.assertIn(YARD_SCENE, yard_descriptor()["all_scene_names"])
        self.assertTrue(self.doc["_comment"].startswith(E.SIDECAR_COMMENT))
        self.assertTrue(self.doc["_comment"].endswith(E.SIDECAR_COMMENT_OUT_BACK))
        self.assertNotIn(E.SIDECAR_COMMENT_SWITCHES, self.doc["_comment"])                 # no switch row, no repeated name

    def test_two_rotating_leaves_and_a_rising_gondola(self):
        by = {(p["barrier"], p["part"]): p for p in self.rows}
        self.assertEqual(sorted(by), [(YARD_CRADLE, "Construction_Cradle_02_A"), (YARD_GATE, "gate_door_1"), (YARD_GATE, "gate_door_2")])
        for part, angle, x in (("gate_door_1", 90.0, 1.89), ("gate_door_2", -90.0, -1.89)):
            p = by[(YARD_GATE, part)]
            self.assertEqual((p["node"], p["source"], p["ease"], p["seconds"], p["curve"], p["at"]), ("", "dotanimator", "linear", 1.7, None, None))
            self.assertEqual(p["closed"], {"position": [x, 0.0, 1.0], "euler": [0.0, 0.0, 0.0]})
            self.assertEqual(p["open"], {"position": [x, 0.0, 1.0], "euler": [0.0, 0.0, angle]})      # a pure turn about local z, no slide
        c = by[(YARD_CRADLE, "Construction_Cradle_02_A")]
        self.assertEqual((c["node"], c["source"], c["ease"], c["seconds"], c["curve"], c["at"]), ("", "dotanimator", "outBack", 8.0, None, None))
        self.assertEqual(c["closed"], {"position": [0.0, 0.0, 0.15], "euler": [0.0, 0.0, 0.0]})
        self.assertEqual(c["open"], {"position": [0.0, 0.0, 2.596], "euler": [0.0, 0.0, 0.0]})
        self.assertAlmostEqual(c["open"]["position"][2] - c["closed"]["position"][2], 2.446, places=6)

    def test_the_rows_validate_against_the_registry_now_that_yard_is_not_pending(self):
        self.assertNotIn("arena_yard", VD.PENDING_MIRROR_KEYS)
        descriptor = yard_descriptor()
        path = REPO / "tools" / "maps" / "yard.doors.json"
        registry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["Yard"]["DoorPoses"]
        self.assertEqual(len(registry), 3)
        self.assertEqual(VD.door_pose_errors(descriptor, path, registry), [])
        # the barrier rule is judged: the descriptor carries the two unit paths since item 10, and a row whose barrier is missing is one error
        self.assertEqual(descriptor["opened_barriers"], [YARD_GATE, YARD_CRADLE])
        errors = VD.door_pose_errors(dict(descriptor, opened_barriers=[YARD_GATE]), path, registry)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("is not an opened_barriers entry", errors[0])
        # the mirror is compared like any other map's: rows missing altogether, a wrong count and a changed number are reported
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, None)))
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, registry[:2])))
        changed = copy.deepcopy(registry)
        changed[0]["seconds"] = 7.0
        self.assertTrue(VD.door_pose_errors(descriptor, path, changed))
        # the waivers exist only for a pending key, and no key is pending now
        self.assertTrue(VD.door_pose_errors(dict(descriptor, key="arena_equator"), path, None))
        from unittest.mock import patch
        with patch.object(VD, "PENDING_MIRROR_KEYS", ("arena_yard",)):
            self.assertEqual(VD.door_pose_errors(descriptor, path, None), [])      # the scaffolding still works for the next map

    def test_the_registry_carries_exactly_the_generated_csharp(self):
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")   # text mode: CRLF reads as LF
        self.assertIn(E.render_csharp(self.rows), text)

    def test_the_validator_judges_the_ease_vocabulary(self):
        descriptor = yard_descriptor()

        def run(change):
            doc = copy.deepcopy(self.doc)
            change(doc)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "yard.doors.json"
                path.write_text(json.dumps(doc), encoding="utf-8")
                from unittest.mock import patch
                with patch.object(VD, "PENDING_MIRROR_KEYS", ("arena_yard",)):      # the vocabulary is judged in itself: the registry mirror is waived here
                    return VD.door_pose_errors(descriptor, path, None)

        self.assertEqual(run(lambda d: None), [])
        self.assertTrue(run(lambda d: d["poses"][0].update(ease="OutBack")))             # the name is case-exact
        self.assertTrue(run(lambda d: d["poses"][0].update(ease="inBack")))
        self.assertTrue(run(lambda d: d["poses"][0].update(ease="smoothstep")))          # smoothstep stays the stand-in for Mecanim clips only
        self.assertTrue(run(lambda d: d["poses"][0].update(ease="outBack", curve=[[0.0, 0.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0]])))   # a curve only with ease curve
        self.assertEqual(run(lambda d: d["poses"][1].update(ease="outBack")), [])        # outBack on any DotAnimator row is a legal row

    def test_the_scan_row_reads_the_barriers_one_level_below_doors(self):
        scans = E.DOT_SOURCES["arena_yard"]["scans"]
        self.assertEqual(scans, [{"root": "DOORS", "depth": 2, "at": False}])
        self.assertEqual(E.DOT_SOURCES["arena_yard"]["scene"], YARD_SCENE)
        self.assertNotIn("arena_yard", E.MAP_SOURCES)                                      # DotAnimators only: no Animator, no clip

    def test_the_released_maps_scan_rows_are_untouched(self):
        # PLAN-YARD item 9: the five DOT_SOURCES rows of the released maps keep their text, and the extractor's table gained exactly Yard's
        self.assertEqual(sorted(k for k in E.DOT_SOURCES if k not in ("arena_prison", "arena_railwaystation")), ["arena_airpit", "arena_autoservice", "arena_bay5", "arena_equator", "arena_iceberg", "arena_yard"])   # Prison's Catalog-only row has its own class below
        self.assertEqual(E.DOT_SOURCES["arena_iceberg"]["scans"], [{"root": "DOORS", "depth": 3, "at": True}])
        self.assertEqual(E.DOT_SOURCES["arena_bay5"]["scans"], [{"root": "WAREHOUSE_DOORS (1)", "depth": 2, "at": False},
                                                                  {"root": "OLD_WAREHOUSE_DOORS", "depth": 2, "at": True}])


class RealYardTests(unittest.TestCase):
    """Yard's sidecar against the installed Arena (skipped without it) and the world drives the plan quotes."""

    @classmethod
    def setUpClass(cls):
        for name in ("level317", "sharedassets317.assets"):
            if not (ARENA_DATA / name).is_file():
                raise unittest.SkipTest("Arena is not installed")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = Path(os.environ.get("ARENAMAPPORT_EXTRACT_ROOT", REPO / "work" / "extract")) / "yard-native-v2"
        cls.package = package if (package / "scenes" / f"{YARD_SCENE}.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_yard", "auto", cls.package)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("yard")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_yard", "auto", None)[0])                 # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_summary_counts_three_animators_and_nothing_else(self):
        scan = [line for line in self.summary if line.startswith("scan DOORS")][0]
        self.assertIn("3 DotAnimator(s), 3 element(s), 3 pose(s) (0 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertEqual(self.summary[-1], "poses 3: 3 dotanimator")
        self.assertFalse([line for line in self.summary if line.startswith("WARN ")])
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 3 pose(s) exist in yard-native-v2") for line in self.summary))

    def test_the_element_words_carry_the_ease_numbers_and_no_overshoot_value(self):
        # the DotAnimator element has no serialized overshoot: no word of the three elements is 1.70158 (0x3FD9C... as a float), so the default is the only candidate
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 317)
        seen = {}
        for root in scene.find_path("DOORS"):
            for _rel, tpid in [("", root), *scene.descendants(root)]:
                for obj in scene.monobehaviours(tpid):
                    if scene.mono_class(obj) != E.DOT_SCRIPT:
                        continue
                    raw = obj.get_raw_data()
                    *_head, off = E.parse_mono_head(raw)
                    words = struct.unpack("<%df" % ((len(raw) - off) // 4), raw[off:])
                    self.assertFalse([w for w in words if abs(w - 1.70158) < 1e-5], scene.path(tpid))
                    for element in E.decode_dot_animator(raw).elements:
                        seen[scene.path(tpid)] = (element.kind, element.ease, round(element.seconds, 3))
        self.assertEqual(seen, {f"{YARD_GATE}/gate_door_1": (E.DOT_KIND_ROTATE, 1, 1.7), f"{YARD_GATE}/gate_door_2": (E.DOT_KIND_ROTATE, 1, 1.7),
                                f"{YARD_CRADLE}/Construction_Cradle_02_A": (E.DOT_KIND_MOVE, 27, 8.0)})

    def test_the_cradle_rises_straight_up_in_the_world_and_the_leaves_turn_about_a_vertical_axis(self):
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 317)
        for barrier, part, rise in ((YARD_CRADLE, "Construction_Cradle_02_A", 2.446), (YARD_GATE, "gate_door_1", 0.0), (YARD_GATE, "gate_door_2", 0.0)):
            root = scene.find_path(barrier)
            self.assertEqual(len(root), 1)
            node = [t for rel, t in scene.descendants(root[0]) if rel == part][0]
            chain = []
            t = node
            while t:
                chain.append(scene.local(t))
                t = scene.tr[t]["m_Father"]["m_PathID"]
            chain.reverse()
            row = [p for p in sidecar_doc("yard")["poses"] if p["barrier"] == barrier and p["part"] == part][0]
            closed, opened = list(chain), list(chain)
            closed[-1] = (tuple(row["closed"]["position"]), chain[-1][1], chain[-1][2])
            opened[-1] = (tuple(row["open"]["position"]), chain[-1][1], chain[-1][2])
            drive = [b - a for a, b in zip(E.world_position_of(closed), E.world_position_of(opened))]
            self.assertAlmostEqual(drive[0], 0.0, delta=0.002)
            self.assertAlmostEqual(drive[2], 0.0, delta=0.002)
            self.assertAlmostEqual(drive[1], rise, delta=0.002, msg=(barrier, drive))             # world y: the gondola rises 2.446 m, a leaf stays where it is
            # the node's local z axis in the world (the rotation of a leaf, the travel of the gondola) is the vertical
            rot = (0.0, 0.0, 0.0, 1.0)
            for _lp, lr, _ls in chain:
                rot = E.quat_mul(rot, tuple(lr))
            axis = E.quat_rotate(rot, (0.0, 0.0, 1.0))
            self.assertAlmostEqual(abs(axis[1]), 1.0, delta=1e-3, msg=(barrier, axis))



# ---------------------------------------------------------------------------------------------------------------------------------
# Prison (PLAN-PRISON item 9, 2026-11-28): two DotAnimators below DOORS of Arena_Prison_TeamFight_DesignStuff (level 103), one kind-1 move element
# each, linear, no rotation, no switch, no lamp group, no new ease. Promoted with release 1.0.0 (umbrella S3, 2026-11-28); the registry mirrors the rows since 2026-11-28 (PENDING_MIRROR_KEYS is empty).
# ---------------------------------------------------------------------------------------------------------------------------------

PRISON_SCENE = "Arena_Prison_TeamFight_DesignStuff"
PRISON_NORTH = "DOORS/SPAWN_GATE_DEF"
PRISON_SOUTH = "DOORS/Tower_spawn_gate"


def prison_descriptor():
    return json.loads((REPO / "tools" / "maps" / "prison.json").read_text(encoding="utf-8"))


class PrisonDoorSidecarTests(unittest.TestCase):
    """The tracked tools/maps/prison.doors.json (no Arena): two DotAnimator rows, written by the extractor on 2026-11-28 from Arena 0.6.2.0.48473."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("prison")
        cls.rows = cls.doc["poses"]

    def test_the_header_and_the_source(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (2, "arena_prison"))
        self.assertEqual(self.doc["source"], {"scene": PRISON_SCENE, "level": 103, "assets": "sharedassets103.assets", "arena_version": "0.6.2.0.48473"})
        self.assertEqual(E.scene_level_index("arena_prison", PRISON_SCENE), 103)
        self.assertIn(PRISON_SCENE, prison_descriptor()["all_scene_names"])
        self.assertTrue(self.doc["_comment"].startswith(E.SIDECAR_COMMENT))
        self.assertNotIn(E.SIDECAR_COMMENT_SWITCHES, self.doc["_comment"])                 # no switch row, no repeated name
        self.assertNotIn(E.SIDECAR_COMMENT_OUT_BACK, self.doc["_comment"])                 # no outBack row: the comment says nothing of that ease

    def test_two_linear_portcullis_rows_that_rise_along_the_local_y_axis(self):
        by = {p["barrier"]: p for p in self.rows}
        self.assertEqual(sorted(by), [PRISON_NORTH, PRISON_SOUTH])
        self.assertEqual(len(self.rows), 2)
        for p in self.rows:
            self.assertEqual((p["part"], p["node"], p["clip"], p["source"], p["ease"], p["curve"], p["at"]), ("", "", "DotAnimator", "dotanimator", "linear", None, None))
            self.assertNotIn("switch", p)
        north, south = by[PRISON_NORTH], by[PRISON_SOUTH]
        self.assertEqual((north["seconds"], south["seconds"]), (2.1, 2.0))
        self.assertEqual(north["closed"], {"position": [-50.152, -3.692, -123.746], "euler": [-90.0, 0.0, 0.0]})
        self.assertEqual(north["open"], {"position": [-50.152, -1.29, -123.746], "euler": [-90.0, 0.0, 0.0]})
        self.assertEqual(south["closed"], {"position": [-58.074, -8.3, -211.782], "euler": [-90.0, -8.72, 0.0]})
        self.assertEqual(south["open"], {"position": [-58.074, -6.4, -211.782], "euler": [-90.0, -8.72, 0.0]})
        for p in (north, south):                                                           # a pure local-y slide: x, z and both rotations stay
            self.assertEqual(p["closed"]["euler"], p["open"]["euler"])
            self.assertEqual((p["closed"]["position"][0], p["closed"]["position"][2]), (p["open"]["position"][0], p["open"]["position"][2]))
        self.assertAlmostEqual(north["open"]["position"][1] - north["closed"]["position"][1], 2.402, places=6)
        self.assertAlmostEqual(south["open"]["position"][1] - south["closed"]["position"][1], 1.9, places=6)

    def test_the_static_lookalike_has_no_row(self):
        self.assertFalse([p for p in self.rows if "(1)" in p["barrier"]])                  # DOORS/Tower_spawn_gate (1) has no animator and stays where it is

    def test_the_rows_validate_against_the_registry_now_that_prison_is_not_pending(self):
        self.assertNotIn("arena_prison", VD.PENDING_MIRROR_KEYS)                           # PLAN-PRISON item 10: the descriptor row carries the rows
        self.assertIn("arena_prison", VD.RELEASE_MAP_KEYS)                                 # promoted with release 1.0.0 (umbrella S3)
        path = REPO / "tools" / "maps" / "prison.doors.json"
        descriptor = prison_descriptor()
        registry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["Prison"]["DoorPoses"]
        self.assertEqual(len(registry), 2)
        self.assertEqual(VD.door_pose_errors(descriptor, path, registry), [])
        # the barrier rule is judged: the descriptor carries the two unit paths, and a row whose barrier is missing is one error
        self.assertEqual(descriptor["opened_barriers"], [PRISON_NORTH, PRISON_SOUTH])
        self.assertEqual(descriptor["start_gates"], [PRISON_NORTH, PRISON_SOUTH])
        errors = VD.door_pose_errors(dict(descriptor, opened_barriers=[PRISON_NORTH]), path, registry)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("is not an opened_barriers entry", errors[0])
        # a group-level path would bypass the rows through the bake's legacy drop-all rule: refused
        self.assertTrue(VD.door_pose_errors(dict(descriptor, opened_barriers=["DOORS", PRISON_NORTH, PRISON_SOUTH]), path, registry))
        # the mirror is compared like any other map's: rows missing altogether, a wrong count and a changed number are reported
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, None)))
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, registry[:1])))
        changed = copy.deepcopy(registry)
        changed[0]["seconds"] = 7.0
        self.assertTrue(VD.door_pose_errors(descriptor, path, changed))
        # the waivers exist only for a pending key
        from unittest.mock import patch
        with patch.object(VD, "PENDING_MIRROR_KEYS", ("arena_prison",)):
            self.assertEqual(VD.door_pose_errors(descriptor, path, None), [])              # the scaffolding still works for the next map

    def test_the_scan_row_reads_the_barriers_one_level_below_doors(self):
        scans = E.DOT_SOURCES["arena_prison"]["scans"]
        self.assertEqual(scans, [{"root": "DOORS", "depth": 2, "at": False}])
        self.assertEqual(E.DOT_SOURCES["arena_prison"]["scene"], PRISON_SCENE)
        self.assertNotIn("arena_prison", E.MAP_SOURCES)                                    # DotAnimators only: no Animator, no clip

    def test_the_released_maps_scan_rows_are_untouched(self):
        self.assertEqual(E.DOT_SOURCES["arena_yard"]["scans"], [{"root": "DOORS", "depth": 2, "at": False}])
        self.assertEqual(E.DOT_SOURCES["arena_iceberg"]["scans"], [{"root": "DOORS", "depth": 3, "at": True}])
        self.assertEqual(E.DOT_SOURCES["arena_bay5"]["scans"], [{"root": "WAREHOUSE_DOORS (1)", "depth": 2, "at": False},
                                                                  {"root": "OLD_WAREHOUSE_DOORS", "depth": 2, "at": True}])

    def test_the_registry_carries_exactly_the_generated_csharp(self):
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")   # text mode: CRLF reads as LF
        self.assertIn(E.render_csharp(self.rows), text)


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealPrisonDoorTests(unittest.TestCase):
    """Prison's sidecar against the installed Arena (skipped without it) and the world drives the plan quotes."""

    @classmethod
    def setUpClass(cls):
        for name in ("level103", "sharedassets103.assets"):
            if not (ARENA_DATA / name).is_file():
                raise unittest.SkipTest("Arena has no Prison levels")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = Path(os.environ.get("ARENAMAPPORT_EXTRACT_ROOT", REPO / "work" / "extract")) / "prison-native-v2"
        cls.package = package if (package / "scenes" / f"{PRISON_SCENE}.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_prison", "auto", cls.package)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("prison")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_prison", "auto", None)[0])             # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_summary_counts_two_animators_and_nothing_else(self):
        scan = [line for line in self.summary if line.startswith("scan DOORS")][0]
        self.assertIn("2 DotAnimator(s), 2 element(s), 2 pose(s) (0 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertEqual(self.summary[-1], "poses 2: 2 dotanimator")
        self.assertFalse([line for line in self.summary if line.startswith("WARN ")])
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 2 pose(s) exist in prison-native-v2") for line in self.summary))

    def test_the_element_words_are_one_linear_move_each_and_doors_holds_three_units(self):
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 103)
        seen = {}
        for root in scene.find_path("DOORS"):
            for _rel, tpid in [("", root), *scene.descendants(root)]:
                for obj in scene.monobehaviours(tpid):
                    if scene.mono_class(obj) != E.DOT_SCRIPT:
                        continue
                    for element in E.decode_dot_animator(obj.get_raw_data()).elements:
                        seen[scene.path(tpid)] = (element.kind, element.ease, round(element.seconds, 3))
        self.assertEqual(seen, {PRISON_NORTH: (E.DOT_KIND_MOVE, 1, 2.1), PRISON_SOUTH: (E.DOT_KIND_MOVE, 1, 2.0)})
        units = sorted(path for path, _ in scene.descendants(scene.find_path("DOORS")[0]) if "/" not in path)
        self.assertEqual(units, ["SPAWN_GATE_DEF", "Tower_spawn_gate", "Tower_spawn_gate (1)"])

    def test_both_gates_rise_straight_up_in_the_world(self):
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 103)
        for barrier, rise in ((PRISON_NORTH, 2.402), (PRISON_SOUTH, 1.9)):
            root = scene.find_path(barrier)
            self.assertEqual(len(root), 1, barrier)                                         # a unique path: no `at` is needed
            chain = []
            t = root[0]
            while t:
                chain.append(scene.local(t))
                t = scene.tr[t]["m_Father"]["m_PathID"]
            chain.reverse()
            row = [p for p in sidecar_doc("prison")["poses"] if p["barrier"] == barrier][0]
            closed, opened = list(chain), list(chain)
            closed[-1] = (tuple(row["closed"]["position"]), chain[-1][1], chain[-1][2])
            opened[-1] = (tuple(row["open"]["position"]), chain[-1][1], chain[-1][2])
            drive = [b - a for a, b in zip(E.world_position_of(closed), E.world_position_of(opened))]
            self.assertAlmostEqual(drive[0], 0.0, delta=0.002, msg=(barrier, drive))
            self.assertAlmostEqual(drive[2], 0.0, delta=0.002, msg=(barrier, drive))
            self.assertAlmostEqual(drive[1], rise, delta=0.002, msg=(barrier, drive))      # world y: the portcullis rises 2.402 m / 1.9 m


# ---------------------------------------------------------------------------------------------------------------------------------
# Railway Station (PLAN-RAILWAYSTATION item 8, 2026-11-28): eight DotAnimators below DOORS of Arena_Train_TeamFight_DesignStuff (level 159), one kind-1 move
# element each, linear 2.0 s, no rotation, no switch, no lamp group, no new ease: the four sliding gates (a Left and a Right leaf each, barrier
# DOORS/Sliding_Doors (n), unique names so no `at`). Promoted with release 1.0.0 (umbrella S3, 2026-11-28); the registry mirrors the rows since 2026-11-28 (PENDING_MIRROR_KEYS is empty).
# ---------------------------------------------------------------------------------------------------------------------------------

RAILWAY_SCENE = "Arena_Train_TeamFight_DesignStuff"
RAILWAY_GATES = tuple(f"DOORS/Sliding_Doors ({n})" for n in (1, 2, 3, 4))
RAILWAY_LEAVES = ("Sliding_Door_05_Left", "Sliding_Door_05_Right")


def railway_descriptor():
    return json.loads((REPO / "tools" / "maps" / "railwaystation.json").read_text(encoding="utf-8"))


class RailwayStationDoorSidecarTests(unittest.TestCase):
    """The tracked tools/maps/railwaystation.doors.json (no Arena): eight DotAnimator rows, written by the extractor on 2026-11-28 from Arena 0.6.2.0.48473."""

    @classmethod
    def setUpClass(cls):
        cls.doc = sidecar_doc("railwaystation")
        cls.rows = cls.doc["poses"]

    def test_the_header_and_the_source(self):
        self.assertEqual((self.doc["schema_version"], self.doc["key"]), (2, "arena_railwaystation"))
        self.assertEqual(self.doc["source"], {"scene": RAILWAY_SCENE, "level": 159, "assets": "sharedassets159.assets", "arena_version": "0.6.2.0.48473"})
        self.assertEqual(E.scene_level_index("arena_railwaystation", RAILWAY_SCENE), 159)
        self.assertIn(RAILWAY_SCENE, railway_descriptor()["all_scene_names"])
        self.assertTrue(self.doc["_comment"].startswith(E.SIDECAR_COMMENT))
        self.assertNotIn(E.SIDECAR_COMMENT_SWITCHES, self.doc["_comment"])                 # no switch row, no repeated name
        self.assertNotIn(E.SIDECAR_COMMENT_OUT_BACK, self.doc["_comment"])                 # no outBack row

    def test_four_gates_two_linear_leaves_each_that_slide_along_the_local_y_axis(self):
        self.assertEqual(len(self.rows), 8)
        by = {(p["barrier"], p["part"]): p for p in self.rows}
        self.assertEqual(sorted(by), sorted((g, leaf) for g in RAILWAY_GATES for leaf in RAILWAY_LEAVES))
        for p in self.rows:
            self.assertEqual((p["node"], p["clip"], p["source"], p["seconds"], p["ease"], p["curve"], p["at"]),
                             ("", "DotAnimator", "dotanimator", 2.0, "linear", None, None))
            self.assertNotIn("switch", p)
            self.assertEqual(p["closed"], {"position": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]})   # the leaf's own origin: Arena authors the closed pose at the barrier root
            self.assertEqual(p["open"]["euler"], [0.0, 0.0, 0.0])                                    # no rotation
            want = -0.993 if p["part"].endswith("Left") else 0.993
            self.assertEqual(p["open"]["position"], [0.0, want, 0.0])                                # a pure local-y slide, the two leaves apart

    def test_the_rows_validate_against_the_registry_now_that_railway_station_is_not_pending(self):
        self.assertNotIn("arena_railwaystation", VD.PENDING_MIRROR_KEYS)                   # PLAN-RAILWAYSTATION item 9: the descriptor row carries the rows
        self.assertIn("arena_railwaystation", VD.RELEASE_MAP_KEYS)                         # promoted with release 1.0.0 (umbrella S3)
        path = REPO / "tools" / "maps" / "railwaystation.doors.json"
        descriptor = railway_descriptor()
        registry = VD.registry_entries((REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8"))["RailwayStation"]["DoorPoses"]
        self.assertEqual(len(registry), 8)
        self.assertEqual(VD.door_pose_errors(descriptor, path, registry), [])
        # the barrier rule is judged: the descriptor carries the four unit paths, and a gate whose barrier is missing costs its two leaves
        self.assertEqual(descriptor["opened_barriers"], list(RAILWAY_GATES))
        self.assertEqual(descriptor["start_gates"], list(RAILWAY_GATES))
        errors = VD.door_pose_errors(dict(descriptor, opened_barriers=list(RAILWAY_GATES[:3])), path, registry)
        self.assertEqual(len(errors), 2, errors)                                           # the fourth gate's two leaves
        self.assertTrue(all("is not an opened_barriers entry" in e for e in errors), errors)
        # a group-level path would bypass the rows through the bake's legacy drop-all rule: refused
        self.assertTrue(VD.door_pose_errors(dict(descriptor, opened_barriers=["DOORS", *RAILWAY_GATES]), path, registry))
        # the mirror is compared like any other map's: rows missing altogether, a wrong count and a changed number are reported
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, None)))
        self.assertTrue(any("registry's DoorPoses" in e for e in VD.door_pose_errors(descriptor, path, registry[:7])))
        changed = copy.deepcopy(registry)
        changed[0]["seconds"] = 7.0
        self.assertTrue(VD.door_pose_errors(descriptor, path, changed))
        # the waivers exist only for a pending key
        from unittest.mock import patch
        with patch.object(VD, "PENDING_MIRROR_KEYS", ("arena_railwaystation",)):
            self.assertEqual(VD.door_pose_errors(descriptor, path, None), [])              # the scaffolding still works for the next map

    def test_the_scan_row_reads_the_barriers_one_level_below_doors(self):
        scans = E.DOT_SOURCES["arena_railwaystation"]["scans"]
        self.assertEqual(scans, [{"root": "DOORS", "depth": 2, "at": False}])
        self.assertEqual(E.DOT_SOURCES["arena_railwaystation"]["scene"], RAILWAY_SCENE)
        self.assertNotIn("arena_railwaystation", E.MAP_SOURCES)                            # DotAnimators only: no Animator, no clip

    def test_the_released_maps_scan_rows_are_untouched(self):
        self.assertEqual(E.DOT_SOURCES["arena_yard"]["scans"], [{"root": "DOORS", "depth": 2, "at": False}])
        self.assertEqual(E.DOT_SOURCES["arena_iceberg"]["scans"], [{"root": "DOORS", "depth": 3, "at": True}])
        self.assertEqual(E.DOT_SOURCES["arena_bay5"]["scans"], [{"root": "WAREHOUSE_DOORS (1)", "depth": 2, "at": False},
                                                                  {"root": "OLD_WAREHOUSE_DOORS", "depth": 2, "at": True}])
        for stem in ("equator", "bay5", "airpit", "bowl", "iceberg", "autoservice", "yard"):
            text = (REPO / "tools" / "maps" / f"{stem}.doors.json").read_text(encoding="utf-8")
            self.assertNotIn("railwaystation", text, stem)
            self.assertNotIn("Sliding_Doors", text, stem)

    def test_the_registry_carries_exactly_the_generated_csharp(self):
        text = (REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs").read_text(encoding="utf-8")   # text mode: CRLF reads as LF
        self.assertIn(E.render_csharp(self.rows), text)

    def test_the_csharp_literal_has_eight_rows_with_the_sidecar_numbers(self):
        text = E.render_csharp(self.rows)
        self.assertEqual(text.count("new ArenaDoorPose("), 8)
        self.assertEqual(text.count('"dotanimator", "linear", null, null)'), 8)
        self.assertEqual(text.count("new[] { 0.0f, -0.993f, 0.0f }"), 4)
        self.assertEqual(text.count("new[] { 0.0f, 0.993f, 0.0f }"), 4)


@unittest.skipUnless(HAVE_ARENA, "Arena is not installed")
class RealRailwayStationDoorTests(unittest.TestCase):
    """Railway Station's sidecar against the installed Arena (skipped without it) and the world drives the plan quotes."""

    @classmethod
    def setUpClass(cls):
        for name in ("level159", "sharedassets159.assets"):
            if not (ARENA_DATA / name).is_file():
                raise unittest.SkipTest("Arena has no Railway Station levels")
        try:
            import UnityPy  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("UnityPy is not installed")
        package = Path(os.environ.get("ARENAMAPPORT_EXTRACT_ROOT", REPO / "work" / "extract")) / "railwaystation-native-v2"
        cls.package = package if (package / "scenes" / f"{RAILWAY_SCENE}.json").is_file() else None
        cls.text, cls.source, cls.summary = E.extract("arena_railwaystation", "auto", cls.package)

    def test_the_tracked_sidecar_is_what_the_installed_arena_yields(self):
        tracked = sidecar_doc("railwaystation")
        fresh = json.loads(self.text)
        self.assertEqual(fresh["poses"], tracked["poses"])
        strip = lambda s: {k: v for k, v in s.items() if k != "arena_version"}
        self.assertEqual(strip(fresh["source"]), strip(tracked["source"]))
        self.assertEqual(fresh["_comment"], tracked["_comment"])
        self.assertEqual(self.text, E.extract("arena_railwaystation", "auto", None)[0])    # byte-stable with or without the package
        self.assertNotIn("\r", self.text)

    def test_the_summary_counts_eight_animators_and_nothing_else(self):
        scan = [line for line in self.summary if line.startswith("scan DOORS")][0]
        self.assertIn("8 DotAnimator(s), 8 element(s), 8 pose(s) (0 switch row(s)), 0 inactive, 0 switch element(s) skipped", scan)
        self.assertEqual(self.summary[-1], "poses 8: 8 dotanimator")
        self.assertFalse([line for line in self.summary if line.startswith("WARN ")])
        if self.package is not None:
            self.assertTrue(any(line.startswith("package check: 8 pose(s) exist in railwaystation-native-v2") for line in self.summary))

    def test_the_element_words_are_one_linear_move_each_and_doors_holds_the_four_units(self):
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 159)
        seen = {}
        for root in scene.find_path("DOORS"):
            for _rel, tpid in [("", root), *scene.descendants(root)]:
                for obj in scene.monobehaviours(tpid):
                    if scene.mono_class(obj) != E.DOT_SCRIPT:
                        continue
                    animator = E.decode_dot_animator(obj.get_raw_data())
                    self.assertEqual(len(animator.elements), 1)
                    element = animator.elements[0]
                    seen[scene.path(tpid)] = (element.kind, element.ease, round(element.seconds, 3), len(element.keys),
                                              tuple(round(v, 3) for v in element.target))
        self.assertEqual(seen, {f"{g}/{leaf}": (E.DOT_KIND_MOVE, 1, 2.0, 0, (0.0, -0.993 if leaf.endswith("Left") else 0.993, 0.0))
                                for g in RAILWAY_GATES for leaf in RAILWAY_LEAVES})
        units = sorted(path for path, _ in scene.descendants(scene.find_path("DOORS")[0]) if "/" not in path)
        self.assertEqual(units, [g.removeprefix("DOORS/") for g in RAILWAY_GATES])        # DOORS holds exactly the four gates; every path is unique

    def test_the_leaves_slide_along_world_z_and_apart(self):
        data_dir, _ = E.find_arena("auto")
        scene = E.ArenaScene(data_dir, 159)
        drives = {}
        for row in sidecar_doc("railwaystation")["poses"]:
            roots = scene.find_path(row["barrier"] + "/" + row["part"])
            self.assertEqual(len(roots), 1, row["barrier"])                                 # a unique path: no `at` is needed
            chain, t = [], roots[0]
            while t:
                chain.append(scene.local(t))
                t = scene.tr[t]["m_Father"]["m_PathID"]
            chain.reverse()
            closed, opened = list(chain), list(chain)
            closed[-1] = (tuple(row["closed"]["position"]), chain[-1][1], chain[-1][2])
            opened[-1] = (tuple(row["open"]["position"]), chain[-1][1], chain[-1][2])
            drives[(row["barrier"], row["part"])] = [round(b - a, 3) for a, b in zip(E.world_position_of(closed), E.world_position_of(opened))]
        for (barrier, part), drive in drives.items():
            self.assertEqual((drive[0], drive[1]), (0.0, 0.0), (barrier, part))             # no x or y component: the leaves slide along world z
            west = barrier in RAILWAY_GATES[:2]
            self.assertAlmostEqual(abs(drive[2]), 1.058 if west else 0.993, delta=0.002, msg=(barrier, part, drive))
            self.assertEqual(drive[2] > 0, part.endswith("Left"), (barrier, part))          # the Left leaf moves to +z, the Right to -z
        # the two west gates stand at x -49.16 (z -10.35 and 1.95), the two east gates at x 69.49 (z -4.12 and -9.49)
        for barrier, (x, z) in zip(RAILWAY_GATES, ((-49.16, -10.35), (-49.16, 1.952), (69.49, -4.117), (69.49, -9.487))):
            world = scene.world_position(scene.find_path(barrier)[0])
            self.assertAlmostEqual(world[0], x, delta=0.01)
            self.assertAlmostEqual(world[2], z, delta=0.01)


if __name__ == "__main__":
    unittest.main()
