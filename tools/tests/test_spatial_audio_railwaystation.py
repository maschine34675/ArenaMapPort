"""Railway Station's native acoustics (PLAN-RAILWAYSTATION item 11, 2026-11-28): ``extract_spatial_audio.py --map arena_railwaystation`` reads the 0.6.2
Sound scene (level266, plan role ``sound``) with the strict checks of every map: no mirrored trigger volume, no reviewed bake repair, no table row.
Its 37 rooms are ALL indoor (no outdoor room; Equator's 23 are too), it has ONE room-tone clip, a bake of the Equator class (1,067,399 B, 601 room
pairs, 31,042 routes; Equator's released bake: 1,052,882 B, 210 pairs, 31,676 routes) and the first Metal-class rooms that are not vehicles: the four
81.5 m train sheds and the slabs under the trains. This module pins the export so that an Arena update or a change of the exporter turns it red.

The synthetic controls run everywhere; the package tests read the ignored export (ARENAMAPPORT_SPATIAL_AUDIO_DIR, else work/extract/spatial-audio of
this checkout) and skip without it; the live tests re-export from the installed Arena (ARENAMAPPORT_ARENA_DATA, else the default install) into a
temporary folder and skip without it. The map was promoted with release 1.0.0 (umbrella S3): nothing here reads dist/ or the client's release lists.
"""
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

KEY = 'arena_railwaystation'
ARENA_SOURCE = Path(os.environ.get('ARENAMAPPORT_ARENA_DATA') or str(S.ROOT))
ORIGINAL_BAKE = ARENA_SOURCE / 'StreamingAssets/AudioBakeData/arena_train_sound_new.audiobakedata'
TONE = ('amb_arena_train_indoor', 'sharedassets187.assets:4', 'sharedassets187.assets_4.wav')

# EAudioRoomTypeMask (EFT 0.16.9.5): IndoorMetalThin 0x200, IndoorWoodThick 0x400, IndoorConcrete 0x1000, 0x2000 and 0x8000 are two more indoor types.
# (native room_id, path below SpatialAudioSystem/, type mask, outdoor flag, W, H, D, trigger areas): the full AABB size in metres.
ROOMS = (
    (1, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/TICKET_HALL_STAIR_2_AUDIO_ROOM', 4096, False, 29.417, 13.805, 23.643, 2),
    (2, 'UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_ZONE_CORRIDOR_AUDIO_ROOM (1)', 4096, False, 13.476, 6.351, 4.478, 1),
    (3, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/LOUNGE_MAIN_HALL_STAIR_2_AUDIO_ROOM', 4096, False, 44.894, 11.474, 29.676, 1),
    (4, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/Stairs_TO_1st_FLOOR_STAIR_2_AUDIO_ROOM (1)', 4096, False, 4.17, 9.636, 10.408, 1),
    (5, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/LOUNGE_SOUVENIRS_STAIR_2_AUDIO_ROOM', 8192, False, 22.474, 2.953, 10.225, 3),
    (6, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (3)', 512, False, 2.451, 2.406, 3.32, 1),
    (7, 'TRAIN_STATION_AUDIO_ROOMS/UNDER_TRAIN_1_AUDIO_ROOM', 512, False, 61.939, 0.781, 3.348, 1),
    (8, 'TRAIN_STATION_AUDIO_ROOMS/STAIRS_TO_TRAIN_STATION_STAIR_2_R_WING_AUDIO_ROOM', 4096, False, 2.804, 3.777, 6.506, 1),
    (9, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_1/TRAIN_1_AUDIO_ROOM (5)', 512, False, 2.808, 2.19, 3.401, 1),
    (10, 'UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_ZONE_AUDIO_ROOM (1)', 4096, False, 29.884, 7.493, 30.242, 1),
    (11, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_4_AUDIO_ROOM', 512, False, 81.539, 13.978, 23.017, 1),
    (12, 'MAIN_ENTRY_ZONE/MAIN_HALL_AUDIO_ROOM', 4096, False, 27.401, 12.365, 20.997, 1),
    (13, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/EXIT_TO_TRAINS_STAIR_2_AUDIO_ROOM', 4096, False, 8.989, 8.936, 21.817, 2),
    (14, 'MAIN_ENTRY_ZONE/MAIN_ENTRY_ZONE_AUDIO_ROOM', 4096, False, 19.962, 12.383, 20.917, 1),
    (15, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_FROM_MAIN_HALL_TO_LOUNGE_STAIR_2_P1_AUDIO_ROOM', 4096, False, 6.676, 8.56, 13.39, 2),
    (16, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/VIP_LOUNGE_STAIR_2_AUDIO_ROOM', 4096, False, 46.324, 9.443, 13.747, 1),
    (17, 'TRAIN_STATION_AUDIO_ROOMS/ENTERING_FROM_TRAIN_STATION_TO_STAIR_2_R_WING_AUDIO_ROOM', 4096, False, 9.593, 4.209, 3.187, 1),
    (18, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_1/TRAIN_1_AUDIO_ROOM (3)', 512, False, 8.45, 2.19, 3.401, 1),
    (19, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_1st_FLOOR_STAIR_2_AUDIO_ROOM', 4096, False, 13.051, 5.239, 6.105, 1),
    (20, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_FROM_MAIN_HALL_TO_LOUNGE_STAIR_2_P2_AUDIO_ROOM', 4096, False, 11.794, 6.711, 7.756, 4),
    (21, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (4)', 512, False, 2.451, 2.406, 3.32, 1),
    (22, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_2_AUDIO_ROOM_BETWEEN_LINE_3', 512, False, 11.91, 13.978, 3.143, 1),
    (23, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM (1)', 512, False, 2.451, 2.406, 3.32, 1),
    (24, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_AUDIO_ROOM', 512, False, 81.539, 13.574, 6.453, 1),
    (25, 'MAIN_ENTRY_ZONE/MAIN_HALL_BETWEEN_LOUNGE_STAIR_2_AUDIO_ROOM', 32768, False, 1.876, 6.711, 12.585, 1),
    (26, 'TRAIN_STATION_AUDIO_ROOMS/STAIRS_TO_TRAIN_STATION_STAIR_2_L_WING_AUDIO_ROOM', 4096, False, 2.804, 3.777, 6.506, 1),
    (27, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_3_AUDIO_ROOM', 512, False, 81.539, 13.978, 7.609, 1),
    (28, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_BETWEEN_LINE_2', 512, False, 16.662, 13.574, 3.355, 1),
    (29, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_2/TRAIN_2_AUDIO_ROOM', 512, False, 2.451, 2.406, 3.32, 1),
    (30, 'TRAIN_STATION_AUDIO_ROOMS/UNDER_TRAIN_2_AUDIO_ROOM', 512, False, 69.677, 9.675, 3.165, 1),
    (31, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_LOUNGE_STAIR_2_AUDIO_ROOM', 4096, False, 6.203, 6.711, 21.752, 1),
    (32, 'TRAIN_STATION_AUDIO_ROOMS/ENTERING_FROM_TRAIN_STATION_TO_STAIR_2_L_WING_AUDIO_ROOM', 4096, False, 9.593, 4.209, 3.187, 1),
    (33, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_1_BETWEEN_LINE_2_SMALL', 512, False, 2.871, 13.574, 3.32, 1),
    (34, 'MAIN_ENTRY_ZONE/HALL_TO_TRAIN_STATION_AUDIO_ROOM', 4096, False, 23.632, 5.651, 20.51, 1),
    (35, 'TRAIN_STATION_AUDIO_ROOMS/TRAIN_STATION_LINE_2_AUDIO_ROOM', 512, False, 81.539, 13.978, 7.719, 1),
    (36, 'WAITING_LOUNGE_HALL_STAIR_02_AUDIO_ROOMS/CORRIDOR_TO_TRAINS_STAIR_2_AUDIO_ROOM', 1024, False, 4.898, 5.845, 33.091, 1),
    (37, 'UNDERGROUND_CROSSING_AUDIO_ROOMS/UNDER_CROSSING_ENTRY_HALL_AUDIO_ROOM', 4096, False, 38.987, 8.428, 14.997, 1),
)

# portal id -> the two native room ids it joins (sorted). All 70 are active; 59 are portal_type 1, eleven are portal_type 0; every state is 0.
PORTALS = {
    1: (27, 36), 2: (3, 13), 3: (23, 35), 4: (12, 15), 5: (7, 24),
    6: (6, 35), 7: (2, 10), 8: (7, 33), 9: (18, 35), 10: (17, 24),
    11: (4, 19), 12: (29, 35), 13: (30, 35), 14: (12, 14), 15: (6, 27),
    16: (24, 32), 17: (3, 16), 18: (12, 34), 19: (3, 19), 20: (12, 25),
    21: (11, 27), 22: (1, 24), 23: (1, 13), 24: (3, 20), 25: (8, 17),
    26: (12, 14), 27: (30, 36), 28: (1, 36), 29: (7, 35), 30: (1, 37),
    31: (21, 27), 32: (24, 33), 33: (25, 31), 34: (7, 28), 35: (24, 28),
    36: (3, 5), 37: (18, 24), 38: (9, 24), 39: (33, 35), 40: (27, 30),
    41: (2, 37), 42: (15, 20), 43: (28, 35), 44: (21, 35), 45: (18, 35),
    46: (13, 26), 47: (8, 31), 48: (12, 34), 49: (18, 24), 50: (24, 34),
    51: (23, 27), 52: (3, 31), 53: (11, 36), 54: (3, 5), 55: (1, 37),
    56: (26, 32), 57: (1, 4), 58: (27, 36), 59: (24, 28), 60: (27, 36),
    61: (2, 10), 62: (28, 35), 63: (12, 34), 64: (9, 35), 65: (22, 30),
    66: (13, 16), 67: (27, 29), 68: (22, 35), 69: (33, 34), 70: (22, 27),
}

# the rooms the gunshot reverb treats as Metal (type 0x200), all of them of this one type
METAL_ROOMS = (6, 7, 9, 11, 18, 21, 22, 23, 24, 27, 28, 29, 30, 33, 35)
HALL_ROOMS = (3, 16)
# rooms whose real edge the shoebox clamps (edge above the 50 m cap or below the 2 m minimum), with the edge indices (0 W, 1 H, 2 D)
CLAMPED = {7: (0, 1), 11: (0,), 24: (0,), 25: (0,), 27: (0,), 30: (0,), 35: (0,)}

MIXER_LAYOUT = {'reverb': ('ReverbMixerDataSO', 13), 'delay': ('DelayMixerDataSO', 5),
                'effects_sends': ('GenericVolumeParamsMixerDataSO', 8), 'effects_volumes': ('GenericVolumeParamsMixerDataSO', 0)}

# The gunshot reverb's class rule (RoomShotAcousticsModel.Classify), mirrored here and pinned against the C# constants below.
HALL_MIN_FLOOR_EDGE = 40.0
METAL_THICK_MIN_FLOOR_EDGE = 15.0
SHOT_MAX_DIMENSION = 50.0
SHOT_MIN_DIMENSION = 2.0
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


class ExporterRowsTests(unittest.TestCase):
    """No per-map row is needed: the tables that hold the reviewed exceptions of other maps stay without this map."""

    def test_the_map_reads_its_sound_scene_from_the_plan_role(self):
        self.assertNotIn(KEY, S.LEGACY_SOUND_SCENES)
        self.assertEqual(S.scene_for_map(KEY), 'level266')
        self.assertEqual(S.plan_path(KEY).name, 'railwaystation.json')

    def test_no_reviewed_repair_and_no_mirrored_volume_row(self):
        self.assertNotIn(KEY, S.REVIEWED_BAKE_REPAIRS)
        self.assertNotIn(KEY, S.REVIEWED_MIRRORED_VOLUMES)
        self.assertEqual(S.REVIEWED_MIRRORED_VOLUMES.get(KEY, 0), 0)
        self.assertEqual(S.DEFAULT_MAPS, ('arena_equator', 'arena_bay5'))  # a bare run still exports only the two accepted maps

    def test_a_failing_route_check_is_not_repaired_for_this_map(self):
        # parse_or_repair_bake re-raises RouteGraphError for a map without a rule: hand it a graph whose portal does not touch the route.
        from test_spatial_audio import bake, graph  # noqa: E402
        d = graph()
        d['map_key'] = KEY
        self.assertEqual(S.parse_or_repair_bake(KEY, bake(), d)[2], None)
        d['portals'][0]['connected_room_ids'] = [101, 101]
        with self.assertRaises(ValueError):
            S.parse_or_repair_bake(KEY, bake(), d)

    def test_the_shot_class_mirror_matches_the_client_constants(self):
        source = (ROOT / 'ArenaMapPort.Client/RoomShotAcousticsModel.cs').read_text(encoding='utf-8')
        self.assertIn('internal const float HallMinFloorEdge = 40f;', source)
        self.assertIn('internal const float MetalThickBodyMinFloorEdge = 15f;', source)
        self.assertIn('internal const float MinDimension = 2f;', source)
        self.assertIn('internal const float DefaultMaxDimension = 50f;', source)
        self.assertIn('OutdoorBits = OutdoorGeneric | OutdoorVehicle | OutdoorCommon; // EAudioRoomTypeMask.Outdoor = 0x43', source)
        self.assertIn('internal const int IndoorMetalThin = 0x200;', source)
        self.assertIn('internal const int IndoorMetalThick = 0x10000;', source)
        self.assertRegex(source, re.escape('internal const int OutdoorGeneric = 0x1, OutdoorVehicle = 0x2, OutdoorCommon = 0x40;'))


class ShotClassTests(unittest.TestCase):
    """Item 11, question 6: every detailed type this map uses has a class; the table needs no new row."""

    def classes(self):
        return {room_id: shot_class(kind, outdoor, False, w, d) for room_id, _, kind, outdoor, w, _, d, _ in ROOMS}

    def test_the_rooms_classify_fifteen_metal_two_hall_twenty_shop_and_no_outdoor(self):
        classes = self.classes()
        self.assertEqual(len(classes), 37)
        counts = {c: sum(1 for v in classes.values() if v == c) for c in ('Outdoor', 'Metal', 'Hall', 'Shop')}
        self.assertEqual(counts, {'Outdoor': 0, 'Metal': 15, 'Hall': 2, 'Shop': 20})
        self.assertEqual(tuple(sorted(i for i, c in classes.items() if c == 'Metal')), METAL_ROOMS)
        self.assertEqual(tuple(sorted(i for i, c in classes.items() if c == 'Hall')), HALL_ROOMS)

    def test_the_type_to_class_table(self):
        by_type = {}
        for _, _, kind, outdoor, w, _, d, _ in ROOMS:
            by_type.setdefault(kind, []).append(shot_class(kind, outdoor, False, w, d))
        # 0x200 IndoorMetalThin (15 rooms): Metal at any size. 0x1000 IndoorConcrete (19 rooms): Hall for the two rooms with a floor edge of 40 m or
        # more (44.9 and 46.3 m), Shop for the other 17. 0x2000 (1), 0x8000 IndoorFabric (1) and 0x400 IndoorWoodThick (1): Shop.
        self.assertEqual({k: (len(v), sorted(set(v))) for k, v in by_type.items()},
                         {512: (15, ['Metal']), 4096: (19, ['Hall', 'Shop']), 8192: (1, ['Shop']), 32768: (1, ['Shop']), 1024: (1, ['Shop'])})
        self.assertEqual(sorted(by_type[4096]).count('Hall'), 2)
        self.assertFalse([r for r in ROOMS if r[2] & (OUTDOOR_BITS | METAL_THICK)])  # no outdoor bit and no IndoorMetalThick room

    def test_the_metal_rooms_are_the_trains_the_sheds_and_the_slabs_under_the_trains(self):
        paths = {r[0]: r[1] for r in ROOMS}
        sheds = [i for i in METAL_ROOMS if 'TRAIN_STATION_LINE_' in paths[i] and 'BETWEEN' not in paths[i]]
        self.assertEqual(sorted(sheds), [11, 24, 27, 35])  # the four train sheds, 81.539 m long
        self.assertEqual({round(r[4], 3) for r in ROOMS if r[0] in sheds}, {81.539})
        self.assertEqual(sorted(i for i in METAL_ROOMS if 'UNDER_TRAIN' in paths[i]), [7, 30])
        self.assertEqual(sorted(i for i in METAL_ROOMS if '/TRAIN_1/' in paths[i] or '/TRAIN_2/' in paths[i]), [6, 9, 18, 21, 23, 29])
        self.assertEqual(sorted(i for i in METAL_ROOMS if 'BETWEEN' in paths[i]), [22, 28, 33])

    def test_the_shoebox_clamp_touches_seven_rooms(self):
        edges = {}
        for room_id, _, _, _, w, h, d, _ in ROOMS:
            bad = tuple(i for i, v in enumerate((w, h, d)) if v > SHOT_MAX_DIMENSION or v < SHOT_MIN_DIMENSION)
            if bad:
                edges[room_id] = bad
        self.assertEqual(edges, CLAMPED)
        # the largest edge a Shop reaches is room 37's 38.987 m (the underground crossing hall), 1.0 m below the Hall edge: a 4 % larger room would be a Hall
        shop_edge = max(max(w, d) for _, _, kind, outdoor, w, _, d, _ in ROOMS if shot_class(kind, outdoor, False, w, d) == 'Shop')
        self.assertAlmostEqual(shop_edge, 38.987, places=3)
        self.assertLess(shop_edge, HALL_MIN_FLOOR_EDGE)


@unittest.skipUnless(spatial_base() is not None, 'source-derived packages are local only')
class RailwayStationPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = spatial_base() / KEY
        cls.data = json.loads((cls.dir / 'spatial-audio.json').read_text(encoding='utf-8'))
        cls.bake = (cls.dir / 'source.audiobakedata').read_bytes()

    def test_the_package_has_the_documented_shape(self):
        d = self.data
        self.assertEqual((d['map_key'], d['schema_version'], d['source_scene']), (KEY, 1, 'level266'))
        self.assertEqual((len(d['rooms']), len(d['portals']), len(d['areas']), len(d['colliders']), len(d['nodes'])), (37, 70, 45, 115, 163))
        self.assertEqual((len(d['groups']), len(d['systems']), len(d['clips'])), (1, 1, 1))
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [TONE[2], 'source.audiobakedata', 'spatial-audio.json'])
        self.assertNotIn('bake_repair', d)

    def test_the_graph_passes_the_strict_validator_without_a_mirrored_volume(self):
        S.validate_graph(self.data)
        S.check_reviewed_mirrored_volumes(self.data)  # the default of the map: none accepted, none found
        self.assertFalse([n for n in self.data['nodes'] if any(v < 0 for v in n['scale'].values())])

    def test_the_room_table(self):
        rooms = {r['room_id']: r for r in self.data['rooms']}
        self.assertEqual(sorted(rooms), list(range(1, 38)))
        for room_id, path, kind, outdoor, w, h, d, areas in ROOMS:
            with self.subTest(room=room_id):
                r = rooms[room_id]
                self.assertEqual(r['path'], 'SpatialAudioSystem/' + path)
                self.assertEqual((r['type'], r['outdoor'], r['isolated']), (kind, outdoor, False))
                self.assertTrue(r['enabled'] and r['active_in_hierarchy'])
                self.assertEqual(len(r['area_ids']), areas)
                for got, want in zip((e * 2 for e in r['bounds']['extents']), (w, h, d)):
                    self.assertAlmostEqual(got, want, places=3)
                self.assertIsNone(r['ambient_data']['season_sound_preset'])  # no season set: one tone all year
        self.assertEqual(sum(1 for r in rooms.values() if r['outdoor']), 0)  # every room is indoor: the open-air parts have no room of their own
        self.assertEqual(sum(a for *_, a in ROOMS), len(self.data['areas']))

    def test_seventy_active_doorways_join_the_rooms_and_no_portal_id_repeats(self):
        by_native = {r['room_id']: r for r in self.data['rooms']}
        links = B.portal_room_links(self.data)
        self.assertEqual(sorted(links), list(range(1, 71)))
        self.assertEqual({pid: tuple(sorted(v)) for pid, v in links.items()}, PORTALS)
        self.assertTrue(all(len(set(v)) == 2 for v in links.values()))
        self.assertEqual(len({p['portal_id'] for p in self.data['portals']}), 70)  # no duplicated ID, active or not: nothing for a repair rule to do
        self.assertTrue(all(p['enabled'] and p['active_in_hierarchy'] for p in self.data['portals']))
        self.assertEqual({(p['portal_type'], p['state']) for p in self.data['portals']}, {(0, 0), (1, 0)})
        self.assertEqual(sum(1 for p in self.data['portals'] if p['portal_type'] == 0), 11)
        for pid, (a, b) in links.items():
            for here in (a, b):
                listed = [pid2 for c in by_native[here]['connections'] for pid2 in c['portal_ids']]
                self.assertEqual(sum(1 for p in self.data['portals'] if p['portal_id'] == pid and p['id'] in listed), 1, (pid, here))
        # parallel doorways: pairs of rooms that more than one portal joins
        pairs = {}
        for pid, v in PORTALS.items():
            pairs.setdefault(v, []).append(pid)
        self.assertEqual(sum(1 for v in pairs.values() if len(v) > 1), 10)
        self.assertEqual(max(len(v) for v in pairs.values()), 3)

    def test_the_bake_is_arenas_own_file_and_passes_the_strict_check(self):
        stats = B.parse_bake(self.bake, self.data)
        self.assertEqual({k: v for k, v in self.data['bake'].items() if k != 'file'}, stats)
        self.assertEqual((stats['bytes'], stats['room_pairs_count'], stats['routes_count'], stats['routes_aware_rooms_count']), (1067399, 601, 31042, 36))
        self.assertEqual((stats['max_routes_count'], stats['max_route_portals_count']), (687, 4401))
        self.assertEqual(stats['room_ids'], list(range(1, 38)))
        self.assertEqual(stats['portal_ids'], list(range(1, 71)))
        self.assertEqual(stats['bake_settings'], {'max_depth_indoor_to_indoor': 7, 'max_depth_indoor_to_outdoor': 3,
                                                  'max_depth_outdoor_to_outdoor': 3, 'max_distance_outdoor_to_outdoor': 500,
                                                  'max_distance_indoor_to_outdoor': 300, 'max_distance_indoor_to_indoor': 500})
        self.assertEqual(len(stats['sha256']), 64)  # no digest of an Arena file in a tracked test (AGENTS.md); the counts above pin the bake
        self.assertEqual(self.data['bake']['file'], 'source.audiobakedata')

    def test_every_route_walks_the_graph_and_no_route_is_listed_twice(self):
        links = B.portal_room_links(self.data)
        routes = B.scan_routes(self.bake)
        self.assertEqual(len(routes), 31042)
        self.assertTrue(all(B.route_follows_graph(links, a, b, ids) for _, a, b, _, _, ids in routes))
        pairs = {}
        for key, a, b, _, _, ids in routes:
            self.assertLess(a, b)
            pairs.setdefault(key, []).append(tuple(ids))
        self.assertEqual(len(pairs), 601)
        self.assertEqual(len({(a, b) for _, a, b, _, _, _ in routes}), 601)  # one entry per baked pair of rooms (601 of the 666 possible)
        self.assertTrue(all(len(set(v)) == len(v) for v in pairs.values()))  # the invariant SPT-SEB's checker adds (it flags Iceberg's repair)
        self.assertEqual(max(len(v) for v in pairs.values()), 687)
        self.assertEqual(max(sum(len(r) for r in v) for v in pairs.values()), 4401)

    def test_the_location_info_of_the_scene_agrees_with_the_bake(self):
        info = self.data['systems'][0]['location_info']
        self.assertEqual((info['rooms_count'], info['portals_count'], info['room_pairs_count'], info['routes_count']), (37, 70, 601, 31042))
        self.assertEqual((info['max_routes_count'], info['max_route_portals_count']), (687, 4401))
        self.assertEqual(info['name'], 'arena_train_sound_info')
        # the scene names the "_new" bake; Arena's folder also holds arena_train_sound.audiobakedata (the older Train file, not this map's)
        self.assertEqual(info['relative_bake_data_path'].replace('\\', '/'), 'AudioBakeData/arena_train_sound_new.audiobakedata')

    def test_one_room_tone_every_room_plays_it_and_none_has_an_outdoor_ambient(self):
        self.assertEqual([c['name'] for c in self.data['clips']], [TONE[0]])
        clip = self.data['clips'][0]
        decoded = clip['decoded']
        self.assertEqual((clip['id'], decoded['file']), (TONE[1], TONE[2]))
        self.assertEqual((decoded['channels'], decoded['sampleRate'], decoded['sampleWidth'], decoded['frames'], decoded['bytes']), (2, 44100, 2, 504559, 2018280))
        with wave.open(str(self.dir / TONE[2])) as w:
            self.assertEqual((w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()), (2, 44100, 2, 504559))
        self.assertEqual((self.dir / TONE[2]).stat().st_size, 2018280)
        self.assertEqual(clip['source_metadata']['m_Resource']['m_Source'], 'sharedassets187.resource')
        self.assertEqual({r['ambient_data']['room_tone'] for r in self.data['rooms']}, {TONE[1]})
        self.assertEqual({r['ambient_data']['room_tone_volume'] for r in self.data['rooms']}, {1.0})
        self.assertEqual({r['ambient_data']['outdoor_ambient_volume'] for r in self.data['rooms']}, {0.0})

    def test_mixer_effects_have_the_26_parameter_layout_and_the_category_map(self):
        me = self.data['mixer_effects']
        room_reverb.validate(me, self.data)
        self.assertEqual({k: (v['class'], len(v['parameters'])) for k, v in me['handlers'].items()}, MIXER_LAYOUT)
        self.assertEqual(sum(len(v['parameters']) for v in me['handlers'].values()), 26)
        self.assertEqual((me['map_key'], me['source_scene'], me['effects_name']), (KEY, 'level266', 'CommonMixerParamsData'))
        for handler in me['handlers'].values():
            for p in handler['parameters']:
                self.assertEqual(len(p['values']), 3)
        # Detailed types fold into the mixer categories by the isolated and outdoor FLAGS: all six indoor types -> 4, and there is no outdoor (67) room.
        self.assertEqual(room_reverb.room_categories(self.data), {512: 4, 1024: 4, 4096: 4, 8192: 4, 32768: 4, 67: 67})

    def test_shot_classes_of_the_package_rooms_match_the_table(self):
        classes = [shot_class(r['type'], r['outdoor'], r['isolated'], *(lambda e: (e[0] * 2, e[2] * 2))(r['bounds']['extents'])) for r in self.data['rooms']]
        self.assertEqual((classes.count('Outdoor'), classes.count('Metal'), classes.count('Hall'), classes.count('Shop')), (0, 15, 2, 20))


@unittest.skipUnless(spatial_base() is not None and ARENA_SOURCE.is_dir(), 'package or Arena source not reachable from this machine')
class RoomToneKeySourceTests(unittest.TestCase):
    """Item 11, question 3: no shipped room-tone WAV of ANY map is a copy of a stage-2 key-source file (tools/bundle/key-sources.json), and no clip
    is read from one. The gate-sound exporter refuses a clip that streams from such a file unless its pitch is baked, and validate_distribution
    checks the staged acoustics bytes (validate_spectator_audio_not_key_sources); the same rule is enforced here on the export."""

    @classmethod
    def setUpClass(cls):
        table = json.loads((ROOT / 'tools/bundle/key-sources.json').read_text(encoding='utf-8'))['maps']
        cls.names = sorted({Path(n).name for entries in table.values() for e in entries for n in e['files']})
        cls.sources = [ARENA_SOURCE / n for n in cls.names if (ARENA_SOURCE / n).is_file()]
        base = spatial_base()
        cls.packages = {p.name: json.loads((p / 'spatial-audio.json').read_text(encoding='utf-8')) for p in sorted(base.iterdir())
                        if (p / 'spatial-audio.json').is_file()}

    def test_the_key_source_files_are_present_and_the_map_is_listed(self):
        self.assertTrue(self.sources, 'no key-source file in the Arena folder')
        table = json.loads((ROOT / 'tools/bundle/key-sources.json').read_text(encoding='utf-8'))['maps']
        self.assertIn(KEY, table)

    def test_the_room_tone_streams_from_a_stream_that_is_not_a_key_source(self):
        self.assertIn(KEY, self.packages)
        self.assertEqual(Path(self.packages[KEY]['clips'][0]['source_metadata']['m_Resource']['m_Source']).name, 'sharedassets187.resource')
        self.assertNotIn('sharedassets187.resource', self.names)
        self.assertFalse([n for n in self.names if n.startswith('sharedassets187')])

    def test_no_room_tone_streams_from_a_key_source_file(self):
        for key, package in self.packages.items():
            for clip in package['clips']:
                source = Path(clip['source_metadata']['m_Resource']['m_Source']).name
                with self.subTest(map=key, clip=clip['name']):
                    self.assertNotIn(source, self.names)

    def test_no_room_tone_wav_equals_a_key_source_file(self):
        base = spatial_base()
        by_size = {}
        for source in self.sources:
            by_size.setdefault(source.stat().st_size, []).append(source)
        for key, package in self.packages.items():
            for clip in package['clips']:
                wav = base / key / clip['decoded']['file']
                with self.subTest(map=key, clip=clip['name']):
                    self.assertEqual(by_size.get(wav.stat().st_size, []), [])


@unittest.skipUnless(ORIGINAL_BAKE.is_file() and (ARENA_SOURCE / 'level266').is_file(), 'Arena source not reachable from this machine')
class RailwayStationLiveTests(unittest.TestCase):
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
        self.assertEqual((stats['bytes'], stats['room_pairs_count'], stats['routes_count']), (1067399, 601, 31042))

    def test_the_export_writes_the_one_room_tone(self):
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), [TONE[2], 'source.audiobakedata', 'spatial-audio.json'])

    def test_the_export_equals_the_package_when_it_is_present(self):
        base = spatial_base()
        if base is None:
            self.skipTest('no package')
        for name in ('source.audiobakedata', TONE[2]):
            self.assertEqual((self.out / name).read_bytes(), (base / KEY / name).read_bytes(), name)
        self.assertEqual(json.loads((self.out / 'spatial-audio.json').read_text(encoding='utf-8')),
                         json.loads((base / KEY / 'spatial-audio.json').read_text(encoding='utf-8')))

    def test_the_export_is_deterministic(self):
        with tempfile.TemporaryDirectory() as second:
            S.export(str(ARENA_SOURCE), second, KEY)
            for name in ('spatial-audio.json', 'source.audiobakedata', TONE[2]):
                self.assertEqual((Path(second) / name).read_bytes(), (self.out / name).read_bytes(), name)

    def test_the_plan_mapping_still_matches_the_installed_build(self):
        from source_plan import load_plan, read_build_scenes, verify_scene_mapping
        verify_scene_mapping(load_plan(S.plan_path(KEY)), read_build_scenes(ARENA_SOURCE), ARENA_SOURCE)


if __name__ == '__main__':
    unittest.main()
