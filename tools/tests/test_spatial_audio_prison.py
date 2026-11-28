"""Prison's native acoustics (PLAN-PRISON item 12, 2026-11-28): ``extract_spatial_audio.py --map arena_prison`` reads the 0.6.2 Sound scene
(level205, plan role ``sound``) with the strict checks of every map PLUS three reviewed, map-scoped rules that no other map uses:

1. ``REVIEWED_MIRRORED_VOLUMES['arena_prison'] = 2`` and ``REVIEWED_ROOM_BOUNDS_TOLERANCES``: two AudioTriggerArea nodes of room 11 Outdoor_gates
   are mirrored in X, and that room's cached bounds differ from its colliders by 0.0228 m (limit 0.005).
2. ``REVIEWED_OBB_EXCEPTIONS``: one area of room 22 Tower_3 (area id 1952) whose hierarchy box differs from Arena's cached OBB by 0.1493 m, an area
   that does not decide the room's bounds.
3. ``REVIEWED_NULL_PORTAL_REFS``: the inactive duplicate of room ID 5 holds two null portal pointers that the client cannot read; the export drops them.

Prison needs no bake repair (the strict route check passes), has two room-tone clips (Air Pit's outdoor tone is the second, as Bowl's is Yard's) and
the gunshot reverb classes 6 Outdoor, 35 Shop, 0 Hall, 0 Metal. This module pins all of it, and pins that every OTHER map is judged exactly as before.

The synthetic controls run everywhere; the package tests read the ignored export (ARENAMAPPORT_SPATIAL_AUDIO_DIR, else work/extract/spatial-audio of
this checkout) and skip without it; the live tests re-export from the installed Arena (ARENAMAPPORT_ARENA_DATA, else the default install) into a
temporary folder and skip without it. Prison was promoted with release 1.0.0 (umbrella S3): nothing here reads dist/ or the client's release lists.
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/extract'))
sys.path.insert(0, str(ROOT / 'tools/tests'))
import extract_spatial_audio as S  # noqa: E402
import room_reverb  # noqa: E402
import spatial_audio_bake as B  # noqa: E402
from test_spatial_audio import graph as synthetic_graph  # noqa: E402
from test_spatial_audio_iceberg import mirrored_graph  # noqa: E402

KEY = 'arena_prison'
ARENA_SOURCE = Path(os.environ.get('ARENAMAPPORT_ARENA_DATA') or str(S.ROOT))
ORIGINAL_BAKE = ARENA_SOURCE / 'StreamingAssets/AudioBakeData/arena_prison_sound.audiobakedata'
INDOOR_TONE = ('amb_arena_prison_indoor', 'sharedassets205.assets:21', 'sharedassets205.assets_21.wav')
OUTDOOR_TONE = ('airpit_amb_indoor_tone_', 'sharedassets39.assets:9', 'sharedassets39.assets_9.wav')
BOUNDS_ROW = (KEY, 11, 'SpatialAudioSystem/Outdoor/Outdoor_gates')
OBB_ROW = (KEY, 22, 1952)
NULL_ROW = (KEY, 5, 'SpatialAudioSystem/Respawn_1/Respawn_1_to_circle')

# EAudioRoomTypeMask (EFT 0.16.9.5): OutdoorGeneric 0x1, OutdoorCommon 0x40, IndoorBrick 0x800, IndoorConcrete 0x1000.
# (native room_id, path below SpatialAudioSystem/, type mask, outdoor flag, W, H, D, trigger areas): the full AABB size in metres. The 41 ACTIVE rooms;
# the 42nd object is the inactive duplicate of ID 5 (Respawn_1/Respawn_1_to_circle, type 0x4, 0.388 x 0.213 x 1 m, two areas, in no group).
ROOMS = (
    (1, 'To_Middle_Room_1 (4)', 2048, False, 10.492, 4.085, 11.21, 1),
    (2, 'Outdoor/Outdoor_up_left', 1, True, 27.676, 14.978, 22.125, 3),
    (3, 'Pet_skelet', 2048, False, 5.136, 3.267, 9.373, 5),
    (4, 'To_Middle_Room_1', 2048, False, 7.169, 3.991, 7.062, 1),
    (5, 'Pet_generator', 2048, False, 9.534, 3.16, 11.388, 5),
    (6, 'Respawn_2_To_Right_Side_1 (1)', 2048, False, 3.621, 2.605, 3.615, 1),
    (7, 'Respawn_1/Respawn_1_main_room', 2048, False, 23.455, 6.096, 18.105, 5),
    (8, 'Respawn_1/Respawn_1_L_shape', 2048, False, 8.755, 2.911, 20.519, 3),
    (9, 'To_Middle_Room_up_stair', 2048, False, 5.082, 3.8, 5.948, 1),
    (10, 'Outdoor/Outdoor_low_left', 1, True, 28.416, 15.718, 16.877, 5),
    (11, 'Outdoor/Outdoor_gates', 1, True, 34.088, 14.978, 21.896, 3),
    (12, 'Respawn_2_To_Right_Side_2', 2048, False, 3.012, 3.096, 2.79, 1),
    (13, 'Respawn_1/Respawn_1_tonnel', 2048, False, 7.355, 3.057, 3.586, 1),
    (14, 'To_Middle_Room_1 (1)', 2048, False, 14.842, 4.498, 10.982, 3),
    (15, 'Respawn_1_Tower_2', 4096, False, 17.389, 8.273, 16.846, 22),
    (16, 'To_Middle_Room_low', 2048, False, 13.543, 3.494, 15.809, 3),
    (17, 'To_Middle_Room_2', 2048, False, 6.769, 3.991, 6.832, 1),
    (18, 'To_Middle_Room_1 (3)', 2048, False, 7.84, 3.334, 7.111, 1),
    (19, 'To_Middle_Room_6', 2048, False, 13.011, 8.374, 10.32, 3),
    (20, 'Middle_Room_Main', 2048, False, 27.472, 9.733, 16.404, 2),
    (21, 'To_Middle_Room_Main_2', 2048, False, 15.982, 6.838, 12.661, 2),
    (22, 'Tower_3', 2048, False, 5.612, 8.854, 5.777, 19),
    (23, 'Respawn_2_To_Left_Side_2', 2048, False, 7.462, 3.407, 5.865, 2),
    (24, 'Respawn_2_To_Right_Side_1', 2048, False, 3.012, 3.407, 3.291, 1),
    (25, 'Middle_Room_2', 2048, False, 15.401, 9.733, 17.99, 2),
    (26, 'To_Middle_Room_Main_1', 2048, False, 10.933, 3.883, 12.26, 1),
    (27, 'Outdoor/Outdoor_main', 64, True, 226.593, 42.439, 309.748, 1),
    (28, 'Pet_room', 2048, False, 4.83, 5.561, 6.171, 1),
    (29, 'Outdoor/Outdoor_back', 1, True, 27.978, 22.825, 73.154, 3),
    (30, 'To_Middle_Room_1 (2)', 2048, False, 11.529, 4.114, 14.155, 1),
    (31, 'Pet_kitchen', 2048, False, 8.993, 3.267, 6.922, 5),
    (32, 'Respawn_2', 2048, False, 5.775, 5.561, 6.68, 1),
    (33, 'Middle_Room', 2048, False, 20.455, 11.698, 26.557, 1),
    (34, 'To_Tower_3', 2048, False, 5.2, 3.09, 6.845, 1),
    (35, 'Respawn_2_To_Left_Side_1', 2048, False, 3.725, 3.407, 3.826, 1),
    (36, 'Outdoor/Outdoor_small', 1, True, 16.104, 14.978, 27.157, 7),
    (37, 'Respawn_1/Respawn_1_Tower_1', 2048, False, 13.817, 9.31, 13.821, 19),
    (38, 'To_Middle_Room_4', 2048, False, 9.104, 5.859, 9.273, 2),
    (39, 'To_Middle_Room_up', 2048, False, 10.327, 4.054, 10.567, 1),
    (40, 'Respawn_1/Respawn_1_map_room', 2048, False, 18.717, 5.066, 13.772, 1),
    (41, 'To_Middle_Room_3', 2048, False, 7.846, 3.955, 7.577, 1),
)

# active portal id -> the two native room ids it joins (sorted; all Door-type portals, open at load); 67 distinct pairs, at most four doorways between two rooms
PORTALS = {
    1: (16, 19), 2: (8, 27), 3: (10, 29), 4: (23, 35), 5: (10, 20), 6: (24, 27), 7: (2, 27), 8: (10, 20), 9: (4, 36), 10: (11, 27), 11: (18, 30),
    12: (15, 27), 13: (11, 14), 14: (8, 27), 15: (10, 29), 16: (21, 26), 17: (27, 29), 18: (27, 40), 19: (19, 25), 20: (33, 39), 21: (10, 12),
    22: (11, 32), 23: (8, 37), 24: (2, 10), 25: (9, 16), 26: (26, 29), 27: (16, 33), 28: (15, 27), 29: (20, 25), 30: (3, 5), 31: (15, 27),
    32: (20, 25), 33: (10, 20), 34: (22, 23), 35: (7, 27), 36: (2, 6), 37: (5, 27), 38: (20, 29), 39: (10, 27), 40: (34, 36), 41: (18, 33),
    42: (13, 40), 43: (7, 37), 44: (8, 27), 45: (3, 11), 46: (10, 20), 47: (16, 27), 48: (9, 39), 49: (14, 30), 50: (28, 32), 51: (21, 27),
    52: (17, 36), 53: (4, 33), 54: (38, 41), 55: (1, 14), 56: (7, 13), 57: (19, 38), 58: (11, 24), 59: (27, 36), 60: (27, 34), 61: (5, 27),
    62: (15, 36), 63: (27, 32), 64: (5, 31), 65: (11, 27), 66: (28, 31), 67: (22, 36), 68: (12, 27), 69: (5, 11), 70: (1, 33), 71: (1, 36),
    72: (6, 27), 73: (20, 21), 74: (11, 35), 75: (35, 36), 76: (5, 11), 77: (2, 30), 78: (17, 33), 79: (33, 41),
}

MIXER_LAYOUT = {'reverb': ('ReverbMixerDataSO', 13), 'delay': ('DelayMixerDataSO', 5),
                'effects_sends': ('GenericVolumeParamsMixerDataSO', 8), 'effects_volumes': ('GenericVolumeParamsMixerDataSO', 0)}

# The gunshot reverb's class rule (RoomShotAcousticsModel.Classify), mirrored here and pinned against the C# constants below.
HALL_MIN_FLOOR_EDGE = 40.0
METAL_THICK_MIN_FLOOR_EDGE = 15.0
OUTDOOR_BITS, METAL_THIN, METAL_THICK = 0x43, 0x200, 0x10000


def shot_class(type_mask, outdoor, isolated, width, depth):
    if not isolated and (outdoor or type_mask & OUTDOOR_BITS):
        return 'Outdoor'
    if type_mask & METAL_THIN:
        return 'Metal'
    if type_mask & METAL_THICK and max(width, depth) >= METAL_THICK_MIN_FLOOR_EDGE:
        return 'Metal'
    if max(width, depth) >= HALL_MIN_FLOOR_EDGE:
        return 'Hall'
    return 'Shop'


def spatial_base():
    override = os.environ.get('ARENAMAPPORT_SPATIAL_AUDIO_DIR')
    base = Path(override) if override else ROOT / 'work/extract/spatial-audio'
    return base if (base / KEY / 'spatial-audio.json').is_file() else None


def active(item):
    return item['enabled'] and item['active_in_hierarchy']


# ---------------------------------------------------------------------------------------------------------------------
# 1. The exporter's tables and rules (synthetic controls, run everywhere)
# ---------------------------------------------------------------------------------------------------------------------

class ExporterRowsTests(unittest.TestCase):
    def test_the_map_reads_its_sound_scene_from_the_plan_role(self):
        self.assertNotIn(KEY, S.LEGACY_SOUND_SCENES)
        self.assertEqual(S.scene_for_map(KEY), 'level205')
        self.assertEqual(S.plan_path(KEY).name, 'prison.json')
        self.assertEqual(S.DEFAULT_MAPS, ('arena_equator', 'arena_bay5'))  # a bare run still exports only the two accepted maps

    def test_the_reviewed_tables_name_this_map_and_the_exact_room_or_area(self):
        self.assertNotIn(KEY, S.REVIEWED_BAKE_REPAIRS)  # the strict route check passes: no repair
        self.assertEqual(set(S.REVIEWED_BAKE_REPAIRS), {'arena_iceberg'})
        self.assertEqual(S.REVIEWED_MIRRORED_VOLUMES, {'arena_iceberg': 10, KEY: 2})
        self.assertEqual(S.REVIEWED_ROOM_BOUNDS_TOLERANCES, {BOUNDS_ROW: 0.023})
        self.assertEqual(S.REVIEWED_OBB_EXCEPTIONS, {OBB_ROW: 0.15})
        self.assertEqual(S.REVIEWED_NULL_PORTAL_REFS, {NULL_ROW: 2})
        # nothing wider than the strict limit of 0.005 m and the reviewed measurement (0.0228 m and 0.1493 m) with a small margin
        self.assertLess(S.REVIEWED_ROOM_BOUNDS_TOLERANCES[BOUNDS_ROW], 0.025)
        self.assertLess(S.REVIEWED_OBB_EXCEPTIONS[OBB_ROW], 0.16)

    def test_a_failing_route_check_is_not_repaired_for_this_map(self):
        from test_spatial_audio import bake  # noqa: E402
        d = synthetic_graph()
        d['map_key'] = KEY
        self.assertEqual(S.parse_or_repair_bake(KEY, bake(), d)[2], None)
        d['portals'][0]['connected_room_ids'] = [101, 101]
        with self.assertRaises(ValueError):
            S.parse_or_repair_bake(KEY, bake(), d)

    def test_the_shot_class_mirror_matches_the_client_constants(self):
        source = (ROOT / 'ArenaMapPort.Client/RoomShotAcousticsModel.cs').read_text(encoding='utf-8')
        self.assertIn('internal const float HallMinFloorEdge = 40f;', source)
        self.assertIn('internal const float MetalThickBodyMinFloorEdge = 15f;', source)
        self.assertIn('OutdoorBits = OutdoorGeneric | OutdoorVehicle | OutdoorCommon; // EAudioRoomTypeMask.Outdoor = 0x43', source)
        self.assertIn('internal const int IndoorMetalThin = 0x200;', source)
        self.assertIn('internal const int IndoorMetalThick = 0x10000;', source)
        self.assertRegex(source, re.escape('internal const int OutdoorGeneric = 0x1, OutdoorVehicle = 0x2, OutdoorCommon = 0x40;'))


def mirrored_with_bounds_error(delta, key=KEY):
    """The Iceberg control (a mirrored leaf area, Arena's signed OBB, the bounds Unity cached) with the cached room bounds moved by ``delta``."""
    d = mirrored_graph()
    d['map_key'] = key
    d['rooms'][0]['bounds']['extents'][2] += delta
    return d


class RoomBoundsToleranceTests(unittest.TestCase):
    def test_the_strict_limit_stands_without_a_row(self):
        S.validate_graph(mirrored_with_bounds_error(0.004))
        with self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
            S.validate_graph(mirrored_with_bounds_error(0.006))

    def test_a_row_lifts_the_limit_for_its_map_room_and_path_only(self):
        row = {(KEY, 1, None): 0.023}
        S.validate_graph(mirrored_with_bounds_error(0.0228), bounds_tolerances=row)
        with self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
            S.validate_graph(mirrored_with_bounds_error(0.0235), bounds_tolerances=row)  # above the reviewed number
        for other in ({('arena_yard', 1, None): 0.023}, {(KEY, 2, None): 0.023}, {(KEY, 1, 'SpatialAudioSystem/Other'): 0.023}):
            with self.subTest(row=list(other)[0]), self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
                S.validate_graph(mirrored_with_bounds_error(0.0228), bounds_tolerances=other)

    def test_the_default_table_never_helps_another_map_or_room(self):
        for key in ('arena_equator', 'arena_bay5', 'arena_airpit', 'arena_bowl', 'arena_iceberg', 'arena_autoservice', 'arena_yard', 'arena_railwaystation'):
            with self.subTest(map=key), self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
                S.validate_graph(mirrored_with_bounds_error(0.0228, key))
        # this map, a room that is not the reviewed one (the synthetic room has ID 1 and no path)
        with self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
            S.validate_graph(mirrored_with_bounds_error(0.0228, KEY))


def two_area_graph(offset_x=0.0, obb_extent_error=0.0, obb_centre_error=0.0, key=KEY, room_id=1):
    """Room 1 with the synthetic unit-box area 21 and a second, larger area (node 5, 4 m half extent, at ``offset_x``) whose box contains it when offset_x is 0."""
    d = synthetic_graph()
    d['map_key'] = key
    vec = lambda x, y, z: dict(x=x, y=y, z=z)
    d['nodes'].append(dict(id=5, parent_id=None, name='Big', active_self=True, layer=13, position=vec(offset_x, 0, 0),
                           rotation=dict(x=0, y=0, z=0, w=1), scale=vec(4, 4, 4)))
    d['colliders'].append(dict(id=15, node_id=5, enabled=True, is_trigger=True, center=vec(0, 0, 0), size=vec(2, 2, 2)))
    d['areas'].append(dict(id=25, node_id=5, enabled=True, active_in_hierarchy=True, collider_id=15))
    room = d['rooms'][0]
    room['room_id'] = room_id
    room['area_ids'] = [21, 25]
    room['source_area_obbs'] = [dict(center=[obb_centre_error, 0, 0], extents=[1 + obb_extent_error, 1, 1]),
                                dict(center=[offset_x, 0, 0], extents=[4, 4, 4])]
    d['groups'][0]['room_ids'] = [101, 102]
    return d


class ObbExceptionTests(unittest.TestCase):
    ROW = {(KEY, 1, 21): 0.15}

    def test_the_control_passes_and_a_deviation_is_refused_without_a_row(self):
        S.validate_graph(two_area_graph(), obb_exceptions={})
        S.validate_graph(two_area_graph(obb_extent_error=0.004), obb_exceptions={})
        with self.assertRaisesRegex(ValueError, 'source OBB differs'):
            S.validate_graph(two_area_graph(obb_extent_error=0.1493), obb_exceptions={})

    def test_the_row_accepts_the_reviewed_deviation_and_nothing_above_it(self):
        S.validate_graph(two_area_graph(obb_extent_error=0.1493), obb_exceptions=self.ROW)
        with self.assertRaisesRegex(ValueError, 'source OBB differs'):
            S.validate_graph(two_area_graph(obb_extent_error=0.16), obb_exceptions=self.ROW)

    def test_the_centre_keeps_the_strict_limit_even_for_the_excepted_area(self):
        with self.assertRaisesRegex(ValueError, 'source OBB differs'):
            S.validate_graph(two_area_graph(obb_extent_error=0.1, obb_centre_error=0.01), obb_exceptions=self.ROW)

    def test_the_row_is_scoped_to_map_room_and_area(self):
        for row in ({('arena_yard', 1, 21): 0.15}, {(KEY, 2, 21): 0.15}, {(KEY, 1, 22): 0.15}):
            with self.subTest(row=list(row)[0]), self.assertRaisesRegex(ValueError, 'source OBB differs'):
                S.validate_graph(two_area_graph(obb_extent_error=0.1493), obb_exceptions=row)

    def test_the_default_table_names_only_prisons_area(self):
        for key in ('arena_equator', 'arena_bay5', 'arena_airpit', 'arena_bowl', 'arena_iceberg', 'arena_autoservice', 'arena_yard', 'arena_railwaystation', KEY):
            with self.subTest(map=key), self.assertRaisesRegex(ValueError, 'source OBB differs'):
                S.validate_graph(two_area_graph(obb_extent_error=0.1493, key=key))  # synthetic room 1 / area 21 is not the reviewed one

    def test_an_excepted_area_must_not_decide_the_room_bounds(self):
        with self.assertRaisesRegex(ValueError, 'decides the room bounds'):
            S.validate_graph(two_area_graph(offset_x=5.0, obb_extent_error=0.1493), obb_exceptions=self.ROW)  # its box sticks out of the other area's
        S.validate_graph(two_area_graph(offset_x=0.0, obb_extent_error=0.1493), obb_exceptions=self.ROW)

    def test_an_exception_on_the_only_area_of_a_room_is_refused(self):
        d = synthetic_graph()
        d['map_key'] = KEY
        d['rooms'][0]['source_area_obbs'][0]['extents'] = [1.1, 1, 1]
        with self.assertRaisesRegex(ValueError, 'only area'):
            S.validate_graph(d, obb_exceptions={(KEY, 1, 21): 0.15})


def dead_room_graph(nulls=2, key=KEY, room_id=5, path='SpatialAudioSystem/Respawn_1/Respawn_1_to_circle', active_room=False):
    d = synthetic_graph()
    d['map_key'] = key
    room = copy.deepcopy(d['rooms'][0])
    room.update(id=900, room_id=room_id, path=path, enabled=active_room, active_in_hierarchy=active_room,
                connections=[dict(room_id=102, portal_ids=[None] * nulls + [30])])
    d['rooms'].append(room)
    return d


class NullPortalReferenceTests(unittest.TestCase):
    ROW = {NULL_ROW: 2}

    def test_the_reviewed_nulls_of_the_inactive_room_are_dropped_and_recorded(self):
        d = dead_room_graph()
        dropped = S.drop_null_portal_refs(d, self.ROW)
        self.assertEqual(dropped, [dict(room_id=5, path=NULL_ROW[2], count=2)])
        self.assertEqual(d['rooms'][-1]['connections'], [dict(room_id=102, portal_ids=[30])])  # the neighbour entry stays, the null pointers go

    def test_a_graph_without_a_null_pointer_is_untouched_and_gets_no_record(self):
        d = synthetic_graph()
        before = copy.deepcopy(d)
        self.assertEqual(S.drop_null_portal_refs(d, {}), [])
        self.assertEqual(d, before)

    def test_every_other_case_stops_the_export(self):
        with self.assertRaisesRegex(ValueError, 'review the new data'):
            S.drop_null_portal_refs(dead_room_graph(nulls=1), self.ROW)               # another number than the reviewed one
        with self.assertRaisesRegex(ValueError, 'review the new data'):
            S.drop_null_portal_refs(dead_room_graph(key='arena_yard'), self.ROW)       # another map
        with self.assertRaisesRegex(ValueError, 'review the new data'):
            S.drop_null_portal_refs(dead_room_graph(room_id=6), self.ROW)              # another room
        with self.assertRaisesRegex(ValueError, 'active room'):
            S.drop_null_portal_refs(dead_room_graph(active_room=True), self.ROW)       # never on an active room
        with self.assertRaisesRegex(ValueError, 'is gone'):
            S.drop_null_portal_refs(synthetic_graph() | {'map_key': KEY}, self.ROW)    # a reviewed row whose data vanished
        d = dead_room_graph()
        d['rooms'][-1]['connections'][0]['room_id'] = None
        with self.assertRaisesRegex(ValueError, 'null neighbour'):
            S.drop_null_portal_refs(d, self.ROW)

    def test_the_default_table_names_only_prisons_inactive_room(self):
        for key in ('arena_equator', 'arena_bay5', 'arena_airpit', 'arena_bowl', 'arena_iceberg', 'arena_autoservice', 'arena_yard', 'arena_railwaystation'):
            with self.subTest(map=key), self.assertRaisesRegex(ValueError, 'review the new data'):
                S.drop_null_portal_refs(dead_room_graph(key=key))


# ---------------------------------------------------------------------------------------------------------------------
# 2. The gunshot reverb classes of Prison's rooms
# ---------------------------------------------------------------------------------------------------------------------

class ShotClassTests(unittest.TestCase):
    """Item 12, question 6: every detailed type Prison uses has a class (the Shop table is the only indoor class; no new row)."""

    def test_prison_rooms_classify_six_outdoor_and_thirty_five_shop(self):
        classes = {room_id: shot_class(kind, outdoor, False, w, d) for room_id, _, kind, outdoor, w, _, d, _ in ROOMS}
        self.assertEqual(len(ROOMS), 41)
        self.assertEqual((sum(c == 'Outdoor' for c in classes.values()), sum(c == 'Shop' for c in classes.values())), (6, 35))
        self.assertEqual(set(classes.values()) - {'Outdoor', 'Shop'}, set())  # no Hall, no Metal
        self.assertEqual({k for k, c in classes.items() if c == 'Outdoor'}, {2, 10, 11, 27, 29, 36})

    def test_the_type_to_class_table(self):
        by_type = {}
        for _, _, kind, outdoor, w, _, d, _ in ROOMS:
            by_type.setdefault(kind, []).append(shot_class(kind, outdoor, False, w, d))
        # 0x1 OutdoorGeneric (5 rooms) and 0x40 OutdoorCommon (1, Outdoor_main): Outdoor; 0x800 IndoorBrick (34) and 0x1000 IndoorConcrete (1, Respawn_1_Tower_2): Shop.
        self.assertEqual({k: (set(v), len(v)) for k, v in by_type.items()},
                         {1: ({'Outdoor'}, 5), 64: ({'Outdoor'}, 1), 2048: ({'Shop'}, 34), 4096: ({'Shop'}, 1)})
        self.assertEqual(sum(1 for r in ROOMS if r[2] & (METAL_THIN | METAL_THICK)), 0)

    def test_the_largest_indoor_floor_edge_is_well_below_the_hall_threshold(self):
        edge = max(max(w, d) for _, _, kind, outdoor, w, _, d, _ in ROOMS if not outdoor)
        self.assertAlmostEqual(edge, 27.472, places=3)  # Middle_Room_Main
        self.assertLess(edge, HALL_MIN_FLOOR_EDGE)
        self.assertGreater(edge, METAL_THICK_MIN_FLOOR_EDGE)  # irrelevant here (no 0x10000 room), but it would count as a large metal room

    def test_the_mixer_category_of_every_type_is_unique(self):
        categories = {}
        for _, path, kind, outdoor, *_ in ROOMS:
            category = 67 if outdoor else 4
            self.assertEqual(categories.setdefault(kind, category), category, path)
        self.assertEqual(categories, {1: 67, 64: 67, 2048: 4, 4096: 4})


# ---------------------------------------------------------------------------------------------------------------------
# 3. The exported package
# ---------------------------------------------------------------------------------------------------------------------

def world_boxes(data):
    """(node matrices, {area id: (corner min, corner max)}, {area id: (centre, signed half extents)}) from the exported hierarchy, as validate_graph computes them."""
    import itertools
    import numpy as np
    from extract_raincover import _local_trs_matrix
    nodes = {n['id']: n for n in data['nodes']}
    cols = {c['id']: c for c in data['colliders']}
    mats = {}

    def world(nid):
        if nid not in mats:
            n = nodes[nid]
            m = _local_trs_matrix({'m_LocalPosition': n['position'], 'm_LocalRotation': n['rotation'], 'm_LocalScale': n['scale']})
            mats[nid] = world(n['parent_id']) @ m if n['parent_id'] is not None else m
        return mats[nid]

    vec = lambda b: np.array([b[a] for a in 'xyz'])
    corner_boxes, obb_boxes = {}, {}
    for a in data['areas']:
        c = cols[a['collider_id']]
        m = world(c['node_id'])
        half, mid = vec(c['size']) / 2, vec(c['center'])
        corners = np.array([(m @ np.array([*(mid + np.array(s) * half), 1]))[:3] for s in itertools.product((-1, 1), repeat=3)])
        corner_boxes[a['id']] = (corners.min(axis=0), corners.max(axis=0))
        sign = np.array([-1.0 if nodes[c['node_id']]['scale'][ax] < 0 else 1.0 for ax in 'xyz'])
        obb_boxes[a['id']] = ((m @ np.array([*mid, 1]))[:3], np.linalg.norm(m[:3, :3], axis=0) * vec(c['size']) / 2 * sign)
    return corner_boxes, obb_boxes


@unittest.skipUnless(spatial_base() is not None, 'source-derived packages are local only')
class PrisonPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = spatial_base() / KEY
        cls.data = json.loads((cls.dir / 'spatial-audio.json').read_text(encoding='utf-8'))
        cls.bake = (cls.dir / 'source.audiobakedata').read_bytes()

    def test_the_package_has_the_documented_shape(self):
        d = self.data
        self.assertEqual((d['map_key'], d['schema_version'], d['source_scene']), (KEY, 1, 'level205'))
        self.assertEqual((len(d['rooms']), len(d['portals']), len(d['areas']), len(d['colliders']), len(d['nodes'])), (42, 79, 145, 224, 270))
        self.assertEqual((len(d['groups']), len(d['systems']), len(d['clips'])), (1, 1, 2))
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [INDOOR_TONE[2], OUTDOOR_TONE[2], 'source.audiobakedata', 'spatial-audio.json'])
        self.assertNotIn('bake_repair', d)
        self.assertEqual(d['dropped_null_portal_refs'], [dict(room_id=5, path=NULL_ROW[2], count=2)])

    def test_the_graph_passes_the_checks_with_the_reviewed_rows_and_needs_each_of_them(self):
        S.validate_graph(self.data)
        S.check_reviewed_mirrored_volumes(self.data)
        with self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
            S.validate_graph(self.data, bounds_tolerances={})
        with self.assertRaisesRegex(ValueError, 'source OBB differs'):
            S.validate_graph(self.data, obb_exceptions={})
        with self.assertRaisesRegex(ValueError, 'mirrored room bounds differ'):
            S.validate_graph(self.data, bounds_tolerances={BOUNDS_ROW: 0.022})  # the measurement is 0.0228 m
        with self.assertRaisesRegex(ValueError, 'source OBB differs'):
            S.validate_graph(self.data, obb_exceptions={OBB_ROW: 0.14})  # the measurement is 0.1493 m
        with self.assertRaisesRegex(ValueError, 'has 2 mirrored volume.*accepted 0'):
            S.check_reviewed_mirrored_volumes(self.data, {})

    def test_exactly_two_nodes_are_mirrored_in_x_and_both_belong_to_outdoor_gates(self):
        negative = [n for n in self.data['nodes'] if any(v < 0 for v in n['scale'].values())]
        self.assertEqual(sorted(n['id'] for n in negative), [314, 322])
        for n in negative:
            self.assertEqual((n['name'], n['scale']['x'] < 0, n['scale']['y'] > 0, n['scale']['z'] > 0), ('AudioTriggerArea', True, True, True))
        self.assertEqual(S.mirrored_volume_nodes(self.data) & {314, 322}, {314, 322})
        areas = {a['node_id']: a for a in self.data['areas']}
        gates = [r for r in self.data['rooms'] if r['room_id'] == 11][0]
        self.assertEqual(gates['path'], BOUNDS_ROW[2])
        self.assertTrue({areas[314]['id'], areas[322]['id']} <= set(gates['area_ids']))
        self.assertEqual(len(gates['area_ids']), 3)

    def test_the_measured_deviations_the_reviewed_numbers_come_from(self):
        import numpy as np
        corner, obb = world_boxes(self.data)
        areas = {a['id']: a for a in self.data['areas']}
        obb_dev = {}
        for r in self.data['rooms']:
            if active(r):
                for aid, rec in zip(r['area_ids'], r['source_area_obbs']):
                    centre, ext = obb[aid]
                    obb_dev[(r['room_id'], aid)] = max(max(abs(centre - rec['center'])), max(abs(ext - rec['extents'])))
        ranked = sorted(obb_dev.items(), key=lambda kv: -kv[1])
        self.assertEqual(len(ranked), 143)
        self.assertEqual(ranked[0][0], (22, 1952))
        self.assertAlmostEqual(ranked[0][1], 0.1493, places=3)
        self.assertLess(ranked[1][1], 0.0011)  # every other area of the map is within a millimetre
        # room bounds: the union of each active room's collider corners against the bounds Arena cached
        bounds_dev = {}
        for r in self.data['rooms']:
            if active(r):
                lo = np.min([corner[a][0] for a in r['area_ids']], axis=0)
                hi = np.max([corner[a][1] for a in r['area_ids']], axis=0)
                bounds_dev[r['room_id']] = max(max(abs((lo + hi) / 2 - r['bounds']['center'])), max(abs((hi - lo) / 2 - r['bounds']['extents'])))
        over = {k: round(v, 4) for k, v in bounds_dev.items() if v > 0.005}
        # four rooms, all outdoor rooms; only Outdoor_gates (11) has mirrored volumes, so the stale cached bounds are not a mirroring effect
        self.assertEqual(over, {29: 0.0857, 11: 0.0228, 36: 0.0126, 2: 0.0094})
        self.assertLess(max(v for k, v in bounds_dev.items() if k not in over), 1e-4)
        # the excepted area contributes nothing to its room's bounds, and Arena's cached record of it is the sibling's
        tower = [r for r in self.data['rooms'] if r['room_id'] == 22][0]
        others = [a for a in tower['area_ids'] if a != 1952]
        self.assertEqual([n['name'] for n in self.data['nodes'] if n['id'] == areas[1952]['node_id']], ['AudioTriggerArea (1)'])
        lo_all = np.min([corner[a][0] for a in tower['area_ids']], axis=0)
        hi_all = np.max([corner[a][1] for a in tower['area_ids']], axis=0)
        lo_oth = np.min([corner[a][0] for a in others], axis=0)
        hi_oth = np.max([corner[a][1] for a in others], axis=0)
        self.assertLess(max(abs(lo_all - lo_oth)), 1e-6)
        self.assertLess(max(abs(hi_all - hi_oth)), 1e-6)
        recs = dict(zip(tower['area_ids'], tower['source_area_obbs']))
        self.assertLess(max(abs(np.array(recs[1952]['center']) - np.array(recs[1702]['center']))), 1e-4)

    def test_the_room_table(self):
        rooms = {r['room_id']: r for r in self.data['rooms'] if active(r)}
        self.assertEqual(sorted(rooms), list(range(1, 42)))
        for room_id, path, kind, outdoor, w, h, d, areas in ROOMS:
            with self.subTest(room=room_id):
                r = rooms[room_id]
                self.assertEqual(r['path'], 'SpatialAudioSystem/' + path)
                self.assertEqual((r['type'], r['outdoor'], r['isolated']), (kind, outdoor, False))
                self.assertEqual(len(r['area_ids']), areas)
                for got, want in zip((e * 2 for e in r['bounds']['extents']), (w, h, d)):
                    self.assertAlmostEqual(got, want, places=3)
                self.assertIsNone(r['ambient_data']['season_sound_preset'])  # one tone for every season of the summer set
        self.assertEqual(sum(len(r['area_ids']) for r in rooms.values()), 143)

    def test_the_inactive_duplicate_of_room_id_5_is_in_no_group_no_route_and_no_portal(self):
        dead = [r for r in self.data['rooms'] if not active(r)]
        self.assertEqual([(r['room_id'], r['path']) for r in dead], [(5, NULL_ROW[2])])
        r = dead[0]
        self.assertEqual((r['type'], r['outdoor'], len(r['area_ids']), r['ambient_data']['room_tone']), (4, False, 2, None))
        self.assertEqual([c['portal_ids'] for c in r['connections']], [[]])  # the null pointers are gone (the client reads every list with (long)id)
        self.assertNotIn(r['id'], self.data['groups'][0]['room_ids'])
        self.assertFalse([p for p in self.data['portals'] if r['id'] in p['connected_room_ids']])
        self.assertFalse([rm for rm in self.data['rooms'] for c in rm['connections'] for pid in c['portal_ids'] if pid is None])
        self.assertFalse([rm for rm in self.data['rooms'] for c in rm['connections'] if c['room_id'] is None])
        # the portals of native room 5 in the bake join the ACTIVE room (Pet_generator), never the inactive twin
        by_id = {rm['id']: rm for rm in self.data['rooms']}
        for p in self.data['portals']:
            for cid in p['connected_room_ids']:
                self.assertTrue(active(by_id[cid]))
        twin = [rm for rm in self.data['rooms'] if rm['room_id'] == 5 and active(rm)][0]
        self.assertEqual(twin['path'], 'SpatialAudioSystem/Pet_generator')
        self.assertEqual(sorted(pid for pid, v in B.portal_room_links(self.data).items() if 5 in v), [30, 37, 61, 64, 69, 76])

    def test_seventy_nine_active_doorways_join_the_rooms(self):
        by_native = {r['room_id']: r for r in self.data['rooms'] if active(r)}
        links = B.portal_room_links(self.data)
        self.assertEqual(sorted(links), list(range(1, 80)))
        self.assertEqual({pid: tuple(sorted(v)) for pid, v in links.items()}, {pid: tuple(sorted(v)) for pid, v in PORTALS.items()})
        self.assertTrue(all(len(set(v)) == 2 for v in links.values()))
        self.assertTrue(all(p['portal_type'] == 1 and p['state'] == 0 and active(p) for p in self.data['portals']))  # Door type, open at load, none inactive
        self.assertEqual(len({p['portal_id'] for p in self.data['portals']}), 79)
        for pid, (a, b) in links.items():
            for here in (a, b):
                listed = [pid2 for c in by_native[here]['connections'] for pid2 in c['portal_ids']]
                self.assertEqual(sum(1 for p in self.data['portals'] if p['portal_id'] == pid and p['id'] in listed), 1, (pid, here))

    def test_the_bake_is_arenas_own_file_and_passes_the_strict_check(self):
        stats = B.parse_bake(self.bake, self.data)
        self.assertEqual({k: v for k, v in self.data['bake'].items() if k != 'file'}, stats)
        self.assertEqual((stats['bytes'], stats['room_pairs_count'], stats['routes_count'], stats['routes_aware_rooms_count']), (416502, 786, 11977, 40))
        self.assertEqual((stats['max_routes_count'], stats['max_route_portals_count']), (125, 677))
        self.assertEqual(stats['room_ids'], list(range(1, 42)))
        self.assertEqual(stats['portal_ids'], list(range(1, 80)))
        self.assertEqual(stats['bake_settings'], {'max_depth_indoor_to_indoor': 8, 'max_depth_indoor_to_outdoor': 8,
                                                  'max_depth_outdoor_to_outdoor': 8, 'max_distance_outdoor_to_outdoor': 350,
                                                  'max_distance_indoor_to_outdoor': 300, 'max_distance_indoor_to_indoor': 200})
        self.assertEqual(len(stats['sha256']), 64)  # no digest of an Arena file in a tracked test (AGENTS.md); the counts above pin the bake
        self.assertEqual(self.data['bake']['file'], 'source.audiobakedata')

    def test_every_route_walks_the_graph_and_no_route_is_listed_twice(self):
        links = B.portal_room_links(self.data)
        routes = B.scan_routes(self.bake)
        self.assertEqual(len(routes), 11977)
        self.assertTrue(all(B.route_follows_graph(links, a, b, ids) for _, a, b, _, _, ids in routes))
        pairs = {}
        for key, a, b, _, _, ids in routes:
            self.assertLess(a, b)
            pairs.setdefault(key, []).append(tuple(ids))
        self.assertEqual(len(pairs), 786)
        self.assertEqual(len({(a, b) for _, a, b, _, _, _ in routes}), 786)  # one entry per pair of rooms (41 * 40 / 2 = 820, 34 pairs have no route)
        self.assertTrue(all(len(set(v)) == len(v) for v in pairs.values()))  # the invariant SPT-SEB's checker adds (it flags Iceberg's repair)
        self.assertEqual(max(len(v) for v in pairs.values()), 125)
        self.assertEqual(max(sum(len(r) for r in v) for v in pairs.values()), 677)

    def test_the_location_info_of_the_scene_agrees_with_the_bake(self):
        info = self.data['systems'][0]['location_info']
        self.assertEqual((info['rooms_count'], info['portals_count'], info['room_pairs_count'], info['routes_count']), (41, 79, 786, 11977))
        self.assertEqual((info['max_routes_count'], info['max_route_portals_count']), (125, 677))
        self.assertEqual(info['name'], 'arena_prison_sound_info')
        self.assertEqual(info['relative_bake_data_path'].replace('\\', '/'), 'AudioBakeData/arena_prison_sound.audiobakedata')

    def test_two_room_tones_the_prison_tone_for_37_rooms_and_air_pits_outdoor_tone_for_four(self):
        clips = {c['name']: c for c in self.data['clips']}
        self.assertEqual(sorted(clips), sorted([INDOOR_TONE[0], OUTDOOR_TONE[0]]))
        self.assertEqual([c['id'] for c in self.data['clips']], sorted([INDOOR_TONE[1], OUTDOOR_TONE[1]]))  # the exporter sorts the ids
        for name, cid, wav_name in (INDOOR_TONE, OUTDOOR_TONE):
            decoded = clips[name]['decoded']
            self.assertEqual((clips[name]['id'], decoded['file']), (cid, wav_name))
            self.assertEqual((decoded['channels'], decoded['sampleRate'], decoded['sampleWidth']), (2, 44100, 2))
            with wave.open(str(self.dir / wav_name)) as w:
                self.assertEqual((w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()), (2, 44100, 2, decoded['frames']))
            self.assertEqual((self.dir / wav_name).stat().st_size, decoded['bytes'])
        self.assertEqual((clips[INDOOR_TONE[0]]['decoded']['frames'], clips[OUTDOOR_TONE[0]]['decoded']['frames']), (693359, 705600))
        self.assertEqual(clips[INDOOR_TONE[0]]['source_metadata']['m_Resource']['m_Source'], 'sharedassets205.resource')
        self.assertEqual(clips[OUTDOOR_TONE[0]]['source_metadata']['m_Resource']['m_Source'], 'sharedassets39.resource')
        tone = {r['room_id']: r['ambient_data']['room_tone'] for r in self.data['rooms'] if active(r)}
        self.assertEqual({k for k, v in tone.items() if v == OUTDOOR_TONE[1]}, {2, 10, 11, 36})  # Outdoor_up_left, _low_left, _gates, _small
        self.assertEqual(sum(1 for v in tone.values() if v == INDOOR_TONE[1]), 37)  # Outdoor_main and Outdoor_back play the Prison tone too
        self.assertEqual(len(tone), 41)
        self.assertEqual({r['ambient_data']['room_tone_volume'] for r in self.data['rooms'] if active(r)}, {1.0})  # the inactive twin carries 0.8 and no tone

    def test_mixer_effects_have_the_26_parameter_layout_and_the_category_map(self):
        me = self.data['mixer_effects']
        room_reverb.validate(me, self.data)
        self.assertEqual({k: (v['class'], len(v['parameters'])) for k, v in me['handlers'].items()}, MIXER_LAYOUT)
        self.assertEqual(sum(len(v['parameters']) for v in me['handlers'].values()), 26)
        self.assertEqual((me['map_key'], me['source_scene'], me['effects_name']), (KEY, 'level205', 'CommonMixerParamsData'))
        for handler in me['handlers'].values():
            for p in handler['parameters']:
                self.assertEqual(len(p['values']), 3)
        # Detailed types fold into the mixer categories by the isolated and outdoor FLAGS: Brick and Concrete -> 4, both outdoor types -> 67. The inactive
        # room's type 0x4 is outside the group and never enters the map.
        self.assertEqual(room_reverb.room_categories(self.data), {67: 67, 64: 67, 1: 67, 2048: 4, 4096: 4})

    def test_shot_classes_of_the_package_rooms_match_the_table(self):
        classes = [shot_class(r['type'], r['outdoor'], r['isolated'], *(lambda e: (e[0] * 2, e[2] * 2))(r['bounds']['extents']))
                   for r in self.data['rooms'] if active(r)]
        self.assertEqual((classes.count('Outdoor'), classes.count('Shop'), classes.count('Hall'), classes.count('Metal')), (6, 35, 0, 0))

    def test_no_other_map_package_needs_any_of_the_new_rows(self):
        """Every other exported graph passes the checks with all three tables EMPTY and loses nothing to the null rule: the rows are Prison's alone."""
        checked = 0
        for path in sorted(spatial_base().iterdir()):
            other = path / 'spatial-audio.json'
            if path.name == KEY or not other.is_file():
                continue
            data = json.loads(other.read_text(encoding='utf-8'))
            with self.subTest(map=path.name):
                S.validate_graph(data, bounds_tolerances={}, obb_exceptions={})
                before = copy.deepcopy(data)
                self.assertEqual(S.drop_null_portal_refs(data, {}), [])
                self.assertEqual(data, before)
                self.assertNotIn('dropped_null_portal_refs', data)
                self.assertNotIn(data['map_key'], (k[0] for k in {**S.REVIEWED_ROOM_BOUNDS_TOLERANCES, **S.REVIEWED_OBB_EXCEPTIONS, **S.REVIEWED_NULL_PORTAL_REFS}))
            checked += 1
        self.assertGreaterEqual(checked, 1)


# ---------------------------------------------------------------------------------------------------------------------
# 4. No room tone is a key-source file
# ---------------------------------------------------------------------------------------------------------------------

@unittest.skipUnless(spatial_base() is not None and ARENA_SOURCE.is_dir(), 'package or Arena source not reachable from this machine')
class RoomToneKeySourceTests(unittest.TestCase):
    """Item 12, question 3: no shipped room-tone WAV of ANY map is a copy of a stage-2 key-source file (tools/bundle/key-sources.json, the rows of every
    map), and no clip is read from one. The gate-sound exporter refuses a clip that streams from such a file unless its pitch is baked; the same rule is
    enforced here for the acoustics, which validate_distribution.validate_acoustics does not check by itself (validate_distribution's own
    validate_spectator_audio_not_key_sources does, on the staged folder)."""

    @classmethod
    def setUpClass(cls):
        table = json.loads((ROOT / 'tools/bundle/key-sources.json').read_text(encoding='utf-8'))['maps']
        cls.table = table
        cls.names = sorted({Path(n).name for entries in table.values() for e in entries for n in e['files']})
        cls.sources = [ARENA_SOURCE / n for n in cls.names if (ARENA_SOURCE / n).is_file()]
        base = spatial_base()
        cls.packages = {p.name: json.loads((p / 'spatial-audio.json').read_text(encoding='utf-8')) for p in sorted(base.iterdir())
                        if (p / 'spatial-audio.json').is_file()}

    def test_prison_has_its_four_key_source_streams_and_the_installed_arena_holds_every_listed_file(self):
        self.assertTrue(self.sources, 'no key-source file in the Arena folder')
        self.assertEqual(len(self.sources), len(self.names))
        self.assertEqual(sorted({Path(n).name for e in self.table[KEY] for n in e['files']}),
                         sorted('sharedassets%d.assets.resS' % i for i in (100, 102, 103, 98)))

    def test_no_room_tone_streams_from_a_key_source_file(self):
        self.assertIn(KEY, self.packages)
        for key, package in self.packages.items():
            for clip in package['clips']:
                source = Path(clip['source_metadata']['m_Resource']['m_Source']).name
                with self.subTest(map=key, clip=clip['name']):
                    self.assertNotIn(source, self.names)

    def test_no_exported_file_equals_a_key_source_file(self):
        base = spatial_base()
        by_size = {}
        for source in self.sources:
            by_size.setdefault(source.stat().st_size, []).append(source)
        for key, package in self.packages.items():
            for name in [clip['decoded']['file'] for clip in package['clips']] + ['source.audiobakedata', 'spatial-audio.json']:
                with self.subTest(map=key, file=name):
                    self.assertEqual(by_size.get((base / key / name).stat().st_size, []), [])

    def test_the_repositorys_own_staged_folder_check_passes_on_the_package(self):
        sys.path.insert(0, str(ROOT / 'tools/validate'))
        import validate_distribution as V
        V.validate_spectator_audio_not_key_sources(spatial_base() / KEY, label='Acoustics')


# ---------------------------------------------------------------------------------------------------------------------
# 5. Re-export from the installed Arena
# ---------------------------------------------------------------------------------------------------------------------

@unittest.skipUnless(ORIGINAL_BAKE.is_file() and (ARENA_SOURCE / 'level205').is_file(), 'Arena source not reachable from this machine')
class PrisonLiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = S.export(str(ARENA_SOURCE), cls.tmp.name, KEY)
        cls.out = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_export_ships_arenas_bake_unchanged(self):
        self.assertEqual((self.out / 'source.audiobakedata').read_bytes(), ORIGINAL_BAKE.read_bytes())
        self.assertNotIn('bake_repair', self.data)
        stats = B.parse_bake(ORIGINAL_BAKE.read_bytes(), self.data)  # the strict check accepts Arena's file as it is
        self.assertEqual((stats['bytes'], stats['room_pairs_count'], stats['routes_count']), (416502, 786, 11977))

    def test_the_export_writes_both_room_tones(self):
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), [INDOOR_TONE[2], OUTDOOR_TONE[2], 'source.audiobakedata', 'spatial-audio.json'])

    def test_the_export_equals_the_package_when_it_is_present(self):
        base = spatial_base()
        if base is None:
            self.skipTest('no package')
        for name in ('source.audiobakedata', INDOOR_TONE[2], OUTDOOR_TONE[2]):
            self.assertEqual((self.out / name).read_bytes(), (base / KEY / name).read_bytes(), name)
        self.assertEqual(json.loads((self.out / 'spatial-audio.json').read_text(encoding='utf-8')),
                         json.loads((base / KEY / 'spatial-audio.json').read_text(encoding='utf-8')))

    def test_the_export_is_deterministic(self):
        with tempfile.TemporaryDirectory() as second:
            S.export(str(ARENA_SOURCE), second, KEY)
            for name in ('spatial-audio.json', 'source.audiobakedata', INDOOR_TONE[2], OUTDOOR_TONE[2]):
                self.assertEqual((Path(second) / name).read_bytes(), (self.out / name).read_bytes(), name)

    def test_the_plan_mapping_still_matches_the_installed_build(self):
        from source_plan import load_plan, read_build_scenes, verify_scene_mapping
        verify_scene_mapping(load_plan(S.plan_path(KEY)), read_build_scenes(ARENA_SOURCE), ARENA_SOURCE)


if __name__ == '__main__':
    unittest.main()
