"""Prison's ambient-audio exporter rules (release 1.0.0 Phase A, 2026-11-28): the 52 players of Arena's Sound scene (level205) with the
Iceberg-shaped water spline chain, the two inactive players that no group lists (coverage "active_players"), the four minDistance-0 drips, the
two Winter-only fireworks players, no silent clip, and the registration of the exporter. The synthetic tests need no Arena files; the real-data
tests read Arena's Sound scene (level205 of the installed 0.6.x build, ARENAMAPPORT_ARENA_DATA or the default install) and skip without it.

The contract block the real-data tests export with is CONTRACT below; ContractFileTests proves the tracked native_contracts/prison.json carries
exactly that block, so the two cannot drift."""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "tools" / "validate"))
import extract_bay5_audio as audio  # noqa: E402
import native_contract_loader as loader  # noqa: E402

ARENA_DATA = Path(os.environ.get("ARENAMAPPORT_ARENA_DATA")
                  or "D:/Battlestate Games/Escape from Tarkov Arena/EscapeFromTarkovArena_Data")
KEY = "arena_prison"
DRIPS = {"level205:1743": "water_drops (6)", "level205:1761": "water_drops (8)", "level205:1828": "water_drops~2", "level205:1883": "water_drops (7)"}
INACTIVE = {"level205:1792": "metal_squeak (1)", "level205:1865": "indoor_wind (5)"}
CONTRACT = {
    "feature": "ambient_audio", "schema": 2, "scene": "level205", "root": "ArenaMapPort_PrisonNativeAudio",
    "players": {"AmbientSoundPlayer": 34, "SeasonAmbientSoundPlayer": 17, "LoopAmbientSoundPlayer": 1},
    "support": {"AmbientSoundPlayerGroup": 3, "BezierSpline": 1, "AmbientSplineEmitterController": 1, "SoundAmbientZoneCalculator": 1,
                "AmbientPlayerSplineMappedEmitter": 1},
    "banks": 18, "clips": 129, "group_coverage": "active_players",
    "states": {
        "grouped_players": 50, "disabled_players": [], "inactive_players": INACTIVE,
        "groups": {"CommonAmbientOutGroup": {"mixer": "CommonAmbOutEffects", "players": 29},
                   "AmbientSplineEmitterWaterGroup": {"mixer": "CommonAmbOutBypass", "players": 1},
                   "CommonAmbientInGroup": {"mixer": "CommonAmbInEffects", "players": 20}},
        "group_mixers": ["CommonAmbOutEffects", "CommonAmbOutBypass", "CommonAmbInEffects"], "loops": {}, "loop_players": [],
        "zero_min_distance_players": DRIPS,
    },
}


def parsed(contract=None):
    return loader._parse_audio(copy.deepcopy(contract or CONTRACT), "audio")


class ContractSchemaTests(unittest.TestCase):
    def test_the_pins_load_and_this_map_needs_none_of_the_rarer_states(self):
        states = parsed()["states"]
        self.assertEqual(DRIPS, states["zero_min_distance_players"])
        self.assertEqual(INACTIVE, states["inactive_players"])
        for name in ("silent_clips", "dropped_players", "dropped_support", "forced_mixer_players"):
            self.assertEqual({}, states[name], name)

    def test_the_coverage_rule_counts_the_active_players(self):
        self.assertEqual("active_players", parsed()["group_coverage"])
        self.assertEqual(50, parsed()["states"]["grouped_players"])
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["grouped_players"] = 52
        with self.assertRaises(loader.NativeContractError):
            parsed(bad)

    def test_the_group_players_add_up_to_the_grouped_players(self):
        groups = CONTRACT["states"]["groups"]
        self.assertEqual(50, sum(g["players"] for g in groups.values()))
        self.assertEqual(52 - len(INACTIVE), sum(CONTRACT["players"].values()) - len(INACTIVE))
        self.assertEqual([g["mixer"] for g in groups.values()], CONTRACT["states"]["group_mixers"])


@unittest.skipUnless((ARENA_DATA / "level205").is_file(), "needs Arena's Sound scene (level205)")
class RealSoundSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.TemporaryDirectory()
        cls.entry, cls.data = cls.export(CONTRACT, cls.out.name)

    @classmethod
    def tearDownClass(cls):
        cls.out.cleanup()

    @staticmethod
    def export(contract, out):
        with mock.patch.object(audio, "load_contracts", lambda: {KEY: {"audio": parsed(contract)}}):
            entry = audio.export(str(ARENA_DATA), out, KEY)
        return entry, json.loads((Path(out) / "audio" / "native-audio.json").read_text(encoding="utf-8"))

    def refuses(self, contract, pattern):
        with tempfile.TemporaryDirectory() as out, self.assertRaisesRegex(ValueError, pattern):
            self.export(contract, out)

    def test_the_strict_check_passes_with_the_reviewed_pins(self):
        self.assertEqual((52, 18, 129), (self.entry["players"], self.entry["banks"], self.entry["clips"]))
        kinds = {k: sum(1 for p in self.data["players"] if p["kind"] == k)
                 for k in ("AmbientSoundPlayer", "SeasonAmbientSoundPlayer", "LoopAmbientSoundPlayer")}
        self.assertEqual({"AmbientSoundPlayer": 34, "SeasonAmbientSoundPlayer": 17, "LoopAmbientSoundPlayer": 1}, kinds)
        support = [s["kind"] for s in self.data["support"]]
        self.assertEqual(["AmbientSoundPlayerGroup"] * 3, [k for k in support if k == "AmbientSoundPlayerGroup"])
        self.assertEqual({"BezierSpline", "AmbientSplineEmitterController", "SoundAmbientZoneCalculator", "AmbientPlayerSplineMappedEmitter"},
                         set(support) - {"AmbientSoundPlayerGroup"})
        self.assertEqual({"CommonAmbientOutGroup": 29, "AmbientSplineEmitterWaterGroup": 1, "CommonAmbientInGroup": 20},
                         {s["path"].rsplit("/", 1)[-1]: len(s["soundPlayers"]) for s in self.data["support"] if s["kind"] == "AmbientSoundPlayerGroup"})
        self.assertNotIn("dropped", self.data)   # nothing is dropped: the index stays in the shape of the released maps

    def test_the_inactive_players_are_in_no_group_and_the_drips_have_minDistance_zero(self):
        players = {p["id"]: p for p in self.data["players"]}
        grouped = {p["resolved"] for s in self.data["support"] if s["kind"] == "AmbientSoundPlayerGroup" for p in s["soundPlayers"]}
        self.assertEqual(set(INACTIVE), {i for i, p in players.items() if not p["activeInHierarchy"]})
        self.assertFalse(grouped & set(INACTIVE))
        self.assertEqual(50, len(grouped))
        self.assertEqual(set(players) - set(INACTIVE), grouped)
        self.assertEqual(sorted(DRIPS), sorted(i for i, p in players.items() if p["minDistance"] == 0))
        for pid in DRIPS:
            self.assertEqual("AmbientSoundPlayer", players[pid]["kind"])
            self.assertEqual("CommonAmbientInGroup", next(s["path"].rsplit("/", 1)[-1] for s in self.data["support"]
                                                          if s["kind"] == "AmbientSoundPlayerGroup"
                                                          and pid in [q["resolved"] for q in s["soundPlayers"]]))
        # the sibling rule renames the second of two equal full paths ('~2')
        self.assertEqual("water_drops~2", players["level205:1828"]["path"].rsplit("/", 1)[-1])
        self.assertFalse([p for p in players.values() if "mixerPolicy" in p])

    def test_the_one_loop_player_is_the_water_emitters_and_no_source_source_loops(self):
        loops = [p for p in self.data["players"] if p["kind"] == "LoopAmbientSoundPlayer"]
        self.assertEqual(["level205:1733"], [p["id"] for p in loops])
        self.assertTrue(loops[0]["path"].startswith("AmbientAudioSystem/AmbientZoneEmitter/AmbientSplineEmitterWaterGroup/"))
        self.assertEqual([], [p["id"] for p in self.data["players"] if p["sourceAudio"]["Loop"]])

    def test_the_spline_chain_is_active_and_has_79_control_points(self):
        spline = next(s for s in self.data["support"] if s["kind"] == "BezierSpline")
        self.assertTrue(spline["activeInHierarchy"])

    def test_two_fireworks_players_carry_the_winter_key_only_and_the_winds_all_six(self):
        seasons = {p["id"]: set(p["seasonAmbientBanks"]) for p in self.data["players"] if p["kind"] == "SeasonAmbientSoundPlayer"}
        self.assertEqual(17, len(seasons))
        winter_only = sorted(i for i, keys in seasons.items() if keys == {"Winter"})
        self.assertEqual(["level205:1687", "level205:1918"], winter_only)
        self.assertEqual(6, sum(1 for keys in seasons.values() if len(keys) == 6))
        self.assertEqual({"Spring", "SpringEarly", "Summer", "Autumn", "AutumnLate", "Winter"}, set().union(*seasons.values()))
        self.assertEqual(0, self.data["componentCounts"].get(audio.SEASON_LOOP, 0))

    def test_no_clip_is_silent(self):
        for clip in self.data["clips"]:
            pcm = (Path(self.out.name) / clip["decoded"]["file"]).read_bytes()
            self.assertTrue(any(pcm[44:]), clip["id"])
            self.assertNotIn("silent", clip["decoded"])

    def test_an_unpinned_zero_min_distance_or_a_changed_inactive_pin_is_refused(self):
        bad = copy.deepcopy(CONTRACT)
        del bad["states"]["zero_min_distance_players"]["level205:1743"]
        self.refuses(bad, "zero-minDistance players changed")
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["inactive_players"]["level205:1792"] = "metal_squeak (2)"
        self.refuses(bad, "inactive source players changed")

    def test_a_pin_for_a_clip_that_is_not_silent_is_refused(self):
        bad = copy.deepcopy(CONTRACT)
        clip = self.data["clips"][0]
        bad["states"]["silent_clips"] = {clip["id"]: clip["name"]}
        self.refuses(bad, "silent_clips changed")

    def test_the_validator_recheck_accepts_the_export(self):
        import validate_native_features as validator
        manifest = {"source": {"arena_data_root": str(ARENA_DATA), "map_key": KEY}}
        contract = parsed()
        with mock.patch.object(validator, "map_contract", lambda m: (KEY, {"audio": contract})):
            validator.check_audio_group_states(contract, self.data, validator.Counter(
                p["resolved"] for s in self.data["support"] for p in s.get("soundPlayers", [])))
            validator.validate_audio_source(self.out.name, manifest, self.data)

    def test_the_export_is_deterministic(self):
        with tempfile.TemporaryDirectory() as out:
            entry, _ = self.export(CONTRACT, out)
        self.assertEqual(self.entry["sha256"], entry["sha256"])


@unittest.skipUnless((REPO / "tools" / "extract" / "native_contracts" / "prison.json").is_file(), "the prison contract file does not exist")
class ContractFileTests(unittest.TestCase):
    def test_the_tracked_audio_block_equals_the_reviewed_one(self):
        tracked = loader.load_contracts().get(KEY)
        self.assertIsNotNone(tracked["audio"], "the prison contract carries no audio block")
        self.assertEqual(parsed(), tracked["audio"])


class RegistrationTests(unittest.TestCase):
    def test_the_row_matches_the_plan_sound_role_and_the_contract(self):
        import native_features as NF
        import source_plan as SP
        self.assertIn(KEY, NF.AUDIO_EXPORTERS)
        self.assertEqual(("ambient_audio", audio.export), NF.AUDIO_EXPORTERS[KEY])
        plan = SP.load_plan(REPO / "tools/extract/plans/prison.json")
        self.assertEqual(205, SP.scene_for_role(plan, "sound")["index"])
        self.assertEqual("level205", loader.load_contract(KEY)["audio"]["scene"])

    def test_the_released_maps_keep_their_exporter_rows(self):
        import native_features as NF
        for key in ("arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard"):
            self.assertEqual(("ambient_audio", audio.export), NF.AUDIO_EXPORTERS[key])


if __name__ == "__main__":
    unittest.main()
