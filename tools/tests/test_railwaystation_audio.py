"""Railway Station's ambient-audio export (release 1.0.0 Phase A, 2026-11-28; the pattern of test_yard_audio.py): the contract block, the registration of
the exporter and the live export of Arena's Sound scene (level266 of the installed 0.6.x build; Arena_Train_Sound_new, plan role 'sound').

Railway Station is the first map that needs none of the exporter's reviewed states: 43 plain random players in ONE interior group, all active and enabled, no
season, loop or season-loop class, no minDistance 0, no inactive player, no forced mixer, no dropped component and no silent clip. The tests prove that "nothing"
is what the data says (a pin that is added by mistake, or an Arena update that introduces one of those cases, fails), and that no exported clip is a copy of a
stage-2 key-source file. The synthetic tests need no Arena files; the real-data tests read the installed Arena (ARENAMAPPORT_ARENA_DATA or the default install) and
skip without it.

The contract block the real-data tests export with is CONTRACT below; ContractFileTests proves the tracked native_contracts/railwaystation.json carries exactly that
block, so the two cannot drift."""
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
KEY = "arena_railwaystation"
CONTRACT = {
    "feature": "ambient_audio", "schema": 2, "scene": "level266", "root": "ArenaMapPort_RailwayStationNativeAudio",
    "players": {"AmbientSoundPlayer": 43},
    "support": {"AmbientSoundPlayerGroup": 1},
    "banks": 16, "clips": 87, "group_coverage": "all_players",
    "states": {
        "grouped_players": 43, "disabled_players": [], "inactive_players": {},
        "groups": {"CommonAmbientInGroup": {"mixer": "CommonAmbInEffects", "players": 43}},
        "group_mixers": ["CommonAmbInEffects"], "loops": {}, "loop_players": [],
        "zero_min_distance_players": {},
        "silent_clips": {},
    },
}


def parsed(contract=None):
    return loader._parse_audio(copy.deepcopy(contract or CONTRACT), "audio")


class ContractSchemaTests(unittest.TestCase):
    def test_nothing_reviewed_is_pinned(self):
        states = parsed()["states"]
        for name in ("silent_clips", "zero_min_distance_players", "inactive_players", "dropped_players", "dropped_support", "forced_mixer_players", "loops"):
            self.assertEqual({}, states[name], name)
        self.assertEqual([], states["disabled_players"])
        self.assertEqual([], states["loop_players"])

    def test_the_coverage_rule_counts_every_player(self):
        self.assertEqual("all_players", parsed()["group_coverage"])
        self.assertEqual(43, parsed()["states"]["grouped_players"])
        # with no inactive player the two coverage rules coincide, so both load; a wrong member count does not
        other = copy.deepcopy(CONTRACT)
        other["group_coverage"] = "active_players"
        self.assertEqual(43, parsed(other)["states"]["grouped_players"])
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["grouped_players"] = 42
        with self.assertRaises(loader.NativeContractError):
            parsed(bad)

    def test_a_group_that_lists_the_wrong_number_of_players_is_refused(self):
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["groups"]["CommonAmbientInGroup"]["players"] = 42
        with self.assertRaises(loader.NativeContractError):
            parsed(bad)


@unittest.skipUnless((ARENA_DATA / "level266").is_file(), "needs Arena's Sound scene (level266)")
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

    def test_the_strict_check_passes_with_no_reviewed_pin(self):
        self.assertEqual((43, 16, 87), (self.entry["players"], self.entry["banks"], self.entry["clips"]))
        self.assertEqual({"AmbientSoundPlayer"}, {p["kind"] for p in self.data["players"]})
        self.assertEqual(["AmbientSoundPlayerGroup"], [s["kind"] for s in self.data["support"]])
        self.assertEqual({"CommonAmbientInGroup": 43}, {s["path"].rsplit("/", 1)[-1]: len(s["soundPlayers"]) for s in self.data["support"]})
        self.assertNotIn("dropped", self.data)   # nothing is dropped: the index stays in the shape of the released maps

    def test_every_player_is_active_grouped_and_audible(self):
        players = {p["id"]: p for p in self.data["players"]}
        grouped = {p["resolved"] for s in self.data["support"] for p in s["soundPlayers"]}
        self.assertEqual(set(players), grouped)
        self.assertTrue(all(p["activeInHierarchy"] for p in players.values()))
        self.assertTrue(all(p["minDistance"] > 0 for p in players.values()))     # no zero-minDistance player (Iceberg and Autoservice and Yard have them)
        self.assertTrue(all(p["sourceAudio"]["Loop"] == 0 for p in players.values()))
        self.assertFalse([p for p in players.values() if "mixerPolicy" in p])    # nothing forces a mixer
        self.assertEqual(43, sum(1 for p in players.values() if p["maxDistance"] > 0))
        self.assertEqual(100.0, max(p["maxDistance"] for p in players.values()))  # train_far, the one 100 m player
        self.assertEqual(1.0, max(p["volume"] for p in players.values()))

    def test_no_clip_is_silent(self):
        for clip in self.data["clips"]:
            pcm = (Path(self.out.name) / clip["decoded"]["file"]).read_bytes()
            with self.subTest(clip=clip["id"]):
                self.assertTrue(any(pcm[44:]))
                self.assertNotIn("silent", clip["decoded"])

    def test_an_added_pin_is_refused_because_nothing_is_silent_or_zero(self):
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["silent_clips"] = {self.data["clips"][0]["id"]: self.data["clips"][0]["name"]}
        self.refuses(bad, "silent_clips changed")
        bad = copy.deepcopy(CONTRACT)
        first = self.data["players"][0]
        bad["states"]["zero_min_distance_players"] = {first["id"]: first["path"].rsplit("/", 1)[-1]}
        self.refuses(bad, "zero-minDistance players changed")
        bad = copy.deepcopy(CONTRACT)
        bad["states"]["inactive_players"] = {first["id"]: first["path"].rsplit("/", 1)[-1]}
        self.refuses(bad, "inactive source players changed")

    def test_no_exported_clip_is_a_key_source_file_or_streams_from_one(self):
        """The ambient clips are borrowed from the resource streams of other maps' Sound scenes (Equator, Air Pit, Chop Shop and the unused BlastGang Sound scene);
        none of those streams is a stage-2 key-source file of ANY map, and none of the WAVs equals one by size (tools/bundle/key-sources.json)."""
        table = json.loads((REPO / "tools/bundle/key-sources.json").read_text(encoding="utf-8"))["maps"]
        self.assertIn(KEY, table)
        names = sorted({Path(n).name for entries in table.values() for e in entries for n in e["files"]})
        sources = [ARENA_DATA / n for n in names if (ARENA_DATA / n).is_file()]
        self.assertTrue(sources, "no key-source file in the Arena folder")
        by_size = {}
        for source in sources:
            by_size.setdefault(source.stat().st_size, []).append(source.name)
        streams = set()
        for clip in self.data["clips"]:
            source = Path(clip["metadata"].get("m_Resource", {}).get("m_Source", "")).name
            with self.subTest(clip=clip["id"]):
                self.assertNotIn(source, names)
                self.assertEqual([], by_size.get(clip["decoded"]["bytes"], []))
            streams.add(source)
        self.assertTrue(streams and all(s.startswith("sharedassets") for s in streams), streams)
        # the four streams the clips are read from are the ones the survey found
        self.assertEqual({"sharedassets39.resource", "sharedassets56.resource", "sharedassets112.resource", "sharedassets187.resource"}, streams)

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


@unittest.skipUnless((REPO / "tools" / "extract" / "native_contracts" / "railwaystation.json").is_file(), "the railwaystation contract file does not exist")
class ContractFileTests(unittest.TestCase):
    def test_the_tracked_audio_block_equals_the_reviewed_one(self):
        tracked = loader.load_contracts().get(KEY)
        self.assertIsNotNone(tracked["audio"], "the railwaystation contract carries no audio block")
        self.assertEqual(parsed(), tracked["audio"])


class RegistrationTests(unittest.TestCase):
    def test_the_row_matches_the_plan_sound_role_and_the_contract(self):
        import native_features as NF
        import source_plan as SP
        self.assertIn(KEY, NF.AUDIO_EXPORTERS)
        self.assertEqual(("ambient_audio", audio.export), NF.AUDIO_EXPORTERS[KEY])
        plan = SP.load_plan(REPO / "tools/extract/plans/railwaystation.json")
        self.assertEqual(266, SP.scene_for_role(plan, "sound")["index"])
        self.assertEqual("level266", loader.load_contract(KEY)["audio"]["scene"])

    def test_the_other_maps_keep_their_exporter_rows(self):
        import native_features as NF
        for key in ("arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard"):
            self.assertEqual(("ambient_audio", audio.export), NF.AUDIO_EXPORTERS[key])


if __name__ == "__main__":
    unittest.main()
