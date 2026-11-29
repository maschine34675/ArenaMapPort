"""Prison's shader, lighting-default and light decisions (release 1.0.0 Phase B, PLAN-PRISON item 13, 2026-11-28; record docs/progress/prison-release.md).

Prison (Arena's Arena_Prison, key arena_prison, player-facing "Fort") was Catalog-only until the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28). This file pins what item 13 decided offline,
in four groups, each skipped when its input is absent (override the work folder with ARENAMAPPORT_WORK_DIR, the EFT data with ARENAMAPPORT_EFT_DATA, the Arena data
with ARENAMAPPORT_ARENA_DATA):

  * source pins (repository only): Prison's rows of MapLightingDefaults and BloomTuning, that ShaderStandinPolicy has NO Prison case, that the sidecar carries
    no emission cap, floor or fallback list, and that ArenaSpectators has the crowdless null case for it (added with the promotion);
  * the package census (work/extract/prison-native-v2): the 27 shader names, the three names new to the accepted packages and where their renderers stand, the
    four names EFT's shader bundle lacks, the light census, the emissive census next to the released maps' maxima;
  * EFT's own data (read-only): the three new Hidden/ names are in EFT's global game manager assets AND its global shader bundle, the four others only in scene
    shared assets;
  * Arena's source (read-only): the light classes no exporter carries, counted in Arena's own level files (the AreaLight family is absent from Prison).

What this cannot show (inferred, host work): whether EFT's compiled Hidden/ terrain-LOD and tree-billboard shaders draw correctly without EFT's own terrain
system, whether the four in-process names resolve, the ZeroLevel, the night look with 611 small lamps and no fill lights, the bloom.
"""
import glob
import importlib.util
import json
import os
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
EFT_DATA = Path(os.environ.get("ARENAMAPPORT_EFT_DATA", "D:/SPT41/EscapeFromTarkov_Data"))
ARENA_DATA = Path(os.environ.get("ARENAMAPPORT_ARENA_DATA", "D:/Battlestate Games/Escape from Tarkov Arena/EscapeFromTarkovArena_Data"))
PACKAGE = WORK / "extract" / "prison-native-v2"
HAVE_PACKAGE = (PACKAGE / "scenes" / "Arena_Prison.json").is_file()
CLIENT = REPO / "ArenaMapPort.Client"
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "analysis" / "scripts"))

PLAY_BOX = (-75.0, 45.0, -113.0, 10.0)        # x0, x1, z0, z1: the plan's start bake bounds (plan item 10, decision 11)
NEW_NAMES = {"Hidden/Tree Billboard LOD", "Hidden/Terrain/TerrainLodBasePass", "Hidden/Terrain/TerrainLodAddPass"}
NOT_IN_EFT_BUNDLE = {"ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)", "Cloth/ClothShader", "Cloth/ClothShader_backface", "Custom/Billboard_FogSheet_Simple"}
ROCK = "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def method_body(text: str, header: str) -> str:
    m = re.search(header, text)
    assert m, header
    end = text.find("\n        }", m.end())
    nxt = text.find(";\n", m.end())
    return text[m.start(): (nxt if nxt != -1 and (end == -1 or nxt < end) else end)]


def sidecar() -> dict:
    return json.loads((REPO / "tools" / "maps" / "prison.json").read_text(encoding="utf-8"))


class SourcePinTests(unittest.TestCase):
    def setUp(self):
        self.policy = strip_comments(read(CLIENT / "ShaderStandinPolicy.cs"))
        self.lighting = strip_comments(read(CLIENT / "MapLightingDefaults.cs"))
        self.bloom = strip_comments(read(CLIENT / "BloomTuning.cs"))
        self.standins = strip_comments(read(CLIENT / "ShaderStandins.cs"))
        self.spectators = strip_comments(read(CLIENT / "ArenaSpectators.cs"))

    def test_the_policy_has_no_prison_case_and_the_decision_is_in_the_sidecar(self):
        # Prison needs no shader row: its three Hidden/ names are in EFT's own data and its four other names are the set Iceberg resolves in process with no row
        for needle in ("Prison", "IsPrison"):
            self.assertNotIn(needle, self.standins)
        # since the first host look of 2026-11-29 the policy knows Prison for ONE thing: the glass/foliage render-queue rule (ShaderStandinPolicy.RestoresShaderDefaultQueue,
        # Air Pit, Railway Station and Prison); no shader row, no allow-list, no fix, no extended stand-in case
        self.assertEqual(len(re.findall(r"IsPrison\(", self.policy)), 2)   # the definition and the one use
        predicate = re.search(r"internal static bool RestoresShaderDefaultQueue\(string mapKey\) =>\s*(.*?);", self.policy, re.S).group(1)
        self.assertIn("IsPrison(mapKey)", predicate)
        uses = re.search(r"internal static bool UsesExtendedStandins\(string mapKey\) =>(.*?);", self.policy, re.S).group(1)
        self.assertNotIn("Prison", uses)
        self.assertIn("if (!RestoresShaderDefaultQueue(mapKey)) return recordedQueue", self.policy)
        self.assertFalse(sidecar().get("shader_fallback_names"))

    def test_prisons_lighting_row_is_a_reserve_rig_with_the_derived_zero_level(self):
        rig = self.lighting[self.lighting.index("internal static RigValues Rig(string mapKey)"):self.lighting.index("internal static bool BindsAuthoredSunKeys")]
        self.assertIn("bool prison = mapKey == ArenaMapRegistry.Prison.Key;", rig)
        self.assertRegex(re.search(r"bool rig = ([^;]*);", rig).group(1), r"\bprison\b")
        zero = re.search(r"ZeroLevel = ([^;]*);", rig).group(1)
        self.assertIn("prison ? -4.9f", zero)
        # the seven released values did not move (WeatherRigDefaultsTests pins the results; this pins the shape of the expression)
        self.assertIn("yard ? 1.7f", zero)
        self.assertIn("bay5 || autoService ? -8.2f : iceberg ? -3.7f : (equator || airPit || bowl) ? -4.4f : 0f", zero)

    def test_prisons_zero_level_follows_the_spawn_floor_rule(self):
        # PLAN-PRISON item 13: the lowest spawn-marker floor minus 4.4 m, rounded to 0.1; the markers are the modes sidecar's (Phase B item 8)
        path = REPO / "tools" / "maps" / "prison.modes.json"
        if not path.is_file():
            self.skipTest("tools/maps/prison.modes.json is not written yet")
        markers = json.loads(path.read_text(encoding="utf-8"))["spawn_markers"]
        ys = []
        for rows in markers.values():
            for row in rows:
                position = row.get("position") or row.get("world_position")
                ys.append(position[1])
        self.assertEqual(len(ys), 20)
        self.assertAlmostEqual(min(ys), -0.46, places=2)
        self.assertAlmostEqual(round(min(ys) - 4.4, 1), -4.9, places=6)

    def test_prisons_bloom_pair_is_the_donor_pair_without_a_migration(self):
        self.assertIn("bool prison = map.Key == ArenaMapRegistry.Prison.Key;", self.bloom)
        self.assertIn("if (prison || railwayStation) { defaultThreshold = DefaultThreshold; defaultIntensity = DefaultIntensity; }", self.bloom)
        self.assertIn("const float DefaultThreshold = 2.1f;", self.bloom)
        self.assertIn("const float DefaultIntensity = 0.35f;", self.bloom)
        self.assertNotIn("Migrate", self.bloom.split("if (prison || railwayStation)")[1].split("\n")[0])
        # the released lines stay byte-identical (EmissionCapSourcePinTests pins them too)
        self.assertIn("float defaultThreshold = donorDefaults || iceberg ? DefaultThreshold : airPit ? AirPitThreshold : -1f;", self.bloom)

    def test_prison_has_no_emission_cap_floor_or_fallback_list(self):
        data = sidecar()
        self.assertIn(data.get("emission_cap", 0), (0, 0.0))
        self.assertNotIn("emission_floor", data)
        self.assertFalse(data.get("shader_fallback_names"))

    def test_the_crowdless_case_is_an_explicit_null_since_the_promotion(self):
        body = re.search(r"static string DesignScene\(string key\)\s*\{(?P<body>.*?)\n        \}\n", self.spectators, re.S).group("body")
        case = re.search(r'case "arena_prison":\s*return (null|"[A-Za-z_0-9]+");', body)
        self.assertIsNotNone(case)
        self.assertEqual(case.group(1), "null")      # test_crowdless_maps pins the partition: the case came with CROWDLESS_MAP_KEYS at the promotion


@unittest.skipUnless(HAVE_PACKAGE, "needs work/extract/prison-native-v2")
class PackageCensusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import distant_shadow_census as C
        cls.materials = {}
        for path in glob.glob(str(PACKAGE / "materials" / "*.json")):
            cls.materials[Path(path).stem] = json.loads(Path(path).read_text(encoding="utf-8"))
        cls.users = {}                     # material id -> [(scene, path, active, x, z)]
        cls.lights = []
        cls.types = Counter()
        cls.scene_lights = Counter()
        cls.lod_groups = 0
        for path in sorted(glob.glob(str(PACKAGE / "scenes" / "*.json"))):
            scene = C.Scene(Path(path))
            for oid, o in scene.objects.items():
                comps = {}
                for c in o["components"]:
                    cls.types[c["type"]] += 1
                    comps.setdefault(c["type"], c)
                    for mid in c.get("material_ids") or []:
                        if mid:
                            world = scene.world(oid)
                            cls.users.setdefault(mid, []).append((scene.name, scene.path(oid), scene.active(oid) and c.get("enabled", True),
                                                                  float(world[0, 3]), float(world[2, 3])))
                if "LODGroup" in comps:
                    cls.lod_groups += 1
                if "Light" in comps:
                    light = comps["Light"]
                    clo = comps.get("CullingLightObject")
                    cls.scene_lights[scene.name] += 1
                    cls.lights.append((scene.name, scene.active(oid) and light.get("enabled", True), light, clo))

    def names(self):
        return Counter(m["shader"] for m in self.materials.values())

    def by_shader(self):
        out = {}
        for mid, m in self.materials.items():
            out.setdefault(m["shader"], []).extend(self.users.get(mid, []))
        return out

    @staticmethod
    def inside(user):
        return PLAY_BOX[0] <= user[3] <= PLAY_BOX[1] and PLAY_BOX[2] <= user[4] <= PLAY_BOX[3]

    def test_27_shader_names_over_368_materials_and_three_are_new_to_the_accepted_packages(self):
        counts = self.names()
        self.assertEqual((len(self.materials), len(counts)), (368, 27))
        released = set()
        for path in glob.glob(str(REPO / "dist" / "BepInEx" / "plugins" / "maschine-ArenaMapPort" / "material-shaders.*.json")):
            if Path(path).name in ("material-shaders.arena_prison.json", "material-shaders.arena_railwaystation.json"):
                continue                                  # the two 1.0.0 maps' own sidecars, once staged, are not what they are compared with
            released |= {v["shader"] for v in json.loads(Path(path).read_text(encoding="utf-8")).values()}
        if released:                                      # a checkout without the staged dist has no sidecars to compare with
            self.assertEqual(set(counts) - released, NEW_NAMES)
        self.assertEqual((counts["Hidden/Tree Billboard LOD"], counts["Hidden/Terrain/TerrainLodBasePass"], counts["Hidden/Terrain/TerrainLodAddPass"]), (10, 3, 1))

    def test_the_new_names_are_far_background_only(self):
        # 44 renderers of the NO_CULLING terrain slices and their tree billboards (the survey's bounds: x -1,047..1,012, z -1,263..955): a flaw would be a far-background look, not a magenta play space
        users = self.by_shader()
        for name, slots in (("Hidden/Tree Billboard LOD", 35), ("Hidden/Terrain/TerrainLodBasePass", 5), ("Hidden/Terrain/TerrainLodAddPass", 4)):
            rows = users[name]
            self.assertEqual((len(rows), sum(r[2] for r in rows)), (slots, slots), name)
            self.assertTrue(all(r[1].startswith("NO_CULLING/Slice_") for r in rows), name)
            self.assertEqual(sum(self.inside(r) for r in rows), 0, name)

    def test_the_four_names_eft_lacks_in_its_bundle_and_who_uses_them(self):
        counts = self.names()
        self.assertTrue(NOT_IN_EFT_BUNDLE <= set(counts))
        users = self.by_shader()
        rocks = users[ROCK]
        self.assertEqual((len(rocks), sum(r[2] for r in rocks), sum(self.inside(r) for r in rocks if r[2])), (430, 428, 303))
        fog = users["Custom/Billboard_FogSheet_Simple"]
        self.assertEqual((len(fog), sum(r[2] for r in fog), sum(self.inside(r) for r in fog)), (33, 33, 33))
        cloth = users["Cloth/ClothShader"]
        self.assertEqual((len(cloth), sum(r[2] for r in cloth)), (3, 0))          # TeamFight barricade_002, inactive
        backface = users["Cloth/ClothShader_backface"]
        self.assertEqual((len(backface), sum(r[2] for r in backface), sum(self.inside(r) for r in backface)), (1, 1, 1))
        self.assertTrue(backface[0][1].startswith("NO_CULLING/barricade_004/"))

    def test_none_of_yards_or_chop_shops_special_names_is_here(self):
        counts = self.names()
        for name in ("p0/Reflective/Bumped Specular SMap Baked", "Nature/SpeedTree", "Nature/SpeedTree8", "Impostors/Examples/StandardCrossfade",
                     "Hidden/Amplify Impostors/Octahedron Impostor", "Custom/WireNetting", "p0/Reflective/Bumped Specular_TwoSided"):
            self.assertNotIn(name, counts, name)
        # the 57 AmplifyImpostor objects carry no exported component and no material: trees show no distance impostors (EFT's ImpostorsRenderer is absent on a ported scene)
        self.assertEqual(self.types["AmplifyImpostors.AmplifyImpostor"], 0)

    def test_the_emissive_census_has_no_cap_and_is_the_weakest_of_the_nine_packages(self):
        spec = importlib.util.spec_from_file_location("ice_cap_census", REPO / "tools" / "tests" / "test_iceberg_emission_cap.py")
        ice = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ice)
        rows = ice.census(PACKAGE)
        self.assertEqual(len(rows), 6)
        self.assertEqual([round(r[0], 2) for r in rows[:5]], [1.43, 1.32, 1.12, 1.0, 0.72])
        self.assertEqual(rows[0][2], "chemlight_d")
        self.assertLess(rows[0][0], 1.5)
        # nothing between the floor machinery's bands needs a cap: Iceberg's cap is 4.6, and the released maps without one peak at 3.6 to 4.1
        self.assertEqual(sum(1 for r in rows if r[0] > 4.6), 0)
        for stem, package in {"equator": "equator-native-v5", "bay5": "bay5-native-v5", "airpit": "airpit-native-v10", "bowl": "bowl-native-v2",
                              "autoservice": "autoservice-native-v2", "yard": "yard-native-v2"}.items():
            if not (WORK / "extract" / package / "scenes").is_dir():
                continue
            self.assertGreater(ice.census(WORK / "extract" / package)[0][0], rows[0][0], stem)

    def test_the_light_census(self):
        lights = self.lights
        self.assertEqual(len(lights), 620)
        self.assertEqual(dict(self.scene_lights), {"Arena_Prison": 5, "Arena_Prison_Light": 611, "Arena_Prison_TeamFight_DesignStuff": 4})
        self.assertEqual(Counter(l["light_type"] for _, _, l, _ in lights), {"Point": 572, "Spot": 48})          # no Directional light: no authored sun
        self.assertEqual(sum(1 for _, _, _, c in lights if c), 606)        # 14 lights carry no CullingLightObject
        self.assertEqual((self.types["CullingLightObject"], self.types["VolumetricLight"], self.types["LightFlicker"]), (606, 4, 39))
        self.assertEqual(sum(1 for _, a, _, _ in lights if a), 557)        # active in the hierarchy (the others sit under inactive objects)
        self.assertEqual(self.lod_groups, 4835)
        ranges = sorted(l["range"] for _, _, l, _ in lights)
        self.assertEqual((round(ranges[len(ranges) // 2], 2), round(ranges[-1], 2), sum(r > 10 for r in ranges)), (3.68, 26.62, 10))    # small lamps: median 3.7 m
        effective = [c["max_light_intensity"] if c["use_light_intensity_from_editor"] else l["intensity"] for _, _, l, c in lights if c]
        self.assertEqual((max(effective), sum(e > 3 for e in effective)), (8.0, 155))
        # realtime shadows: 28 culling lights start with shadows mode 2 (the 26 spot lamps, the capture-point pair's neighbours); three lights carry a Soft shadow flag
        self.assertEqual(sum(1 for _, _, _, c in lights if c and c["initial_shadows_mode"] == 2), 28)
        self.assertEqual(sum(1 for _, _, l, _ in lights if l["shadow_type"] != "None"), 3)

    def test_every_light_class_the_importer_does_not_port_is_absent_from_the_package(self):
        for name in ("AreaLight", "CullingAdvancedLightObject", "HotObject", "AnalyticSource", "StencilShadow", "FlareLight", "MultiFlare", "ReflectionProbe"):
            self.assertEqual(self.types[name], 0, name)
        self.assertEqual((self.types["Rigidbody"], self.types["SmallPhysicsObject"]), (0, 0))       # no physics props at all
        self.assertEqual(self.types["StaticDeferredDecal"], 213)

    def test_distant_shadow_model_needs_no_rows(self):
        import distant_shadow_census as C
        result = C.census(PACKAGE, [], False)
        self.assertEqual((result.lod_groups, len(result.native), result.draw_records), (4835, 1080, 1120))      # the host's _renderList.Count should read about 1,120
        self.assertEqual((len(result.other_lod), len(result.unreferenced)), (460, 55))
        big = sorted(r["name"] for r in result.unreferenced if float(r["size"].max()) >= 20.0)
        self.assertEqual(big, ["Lighthouse_Mountain_02_SHADOW_LOD2", "Tree_tree03", "Tree_tree03", "Tree_tree03", "Tree_tree03"])
        # no building hull, no floor proxy, no impostor hull is missing from the list: the one large first blocker is the 465 m mountain hull 500 m west
        mountain = next(r for r in result.unreferenced if r["name"].startswith("Lighthouse_Mountain_02"))
        self.assertEqual(round(float(mountain["size"].max())), 465)
        self.assertTrue(float(mountain["hi"][0]) < -250.0)
        self.assertEqual(sidecar().get("distant_shadow_caster_paths", []), [])

    def test_the_puddle_water_materials(self):
        # three water-shader materials: the rain-driven puddle (32 renderers, all active), a yellow oil/fuel atlas (1) and the wet mold decal atlas (26, 24 active)
        water = {k: m for k, m in self.materials.items() if m["shader"] == "Decal/Water Deferred Decal"}
        self.assertEqual(sorted(water), ["0877f2335044042e", "1177a5dacb375a20", "aa54d9752ed43430"])
        self.assertEqual([len(self.users[k]) for k in sorted(water)], [32, 1, 26])
        self.assertEqual([sum(u[2] for u in self.users[k]) for k in sorted(water)], [32, 1, 24])
        self.assertIn("USERAIN", water["0877f2335044042e"]["keywords"])
        self.assertEqual(water["1177a5dacb375a20"]["keywords"], [])
        self.assertEqual(sidecar().get("puddle_water_material_names", ["0877f2335044042e"]), ["0877f2335044042e"])


class EftShaderCarriageTests(unittest.TestCase):
    """Byte searches (inferred: a name can also sit in a registry table, so these pin one presence or one absence, never a loaded shader). A UnityPy scan of all 1,120
    EFT data files and the global shader bundle on 2026-11-28 read every Shader's parsed name: the three Hidden/ names sit in globalgamemanagers.assets (always loaded)
    and in the global shader bundle; ANGRYMESH in sharedassets15, the fog sheet in sharedassets13, both cloth shaders in sharedassets5, none of them in the bundle."""

    @staticmethod
    def count(relative: str, needle: bytes) -> int:
        import mmap
        path = EFT_DATA / relative
        if not path.is_file():
            raise unittest.SkipTest(relative)
        with open(path, "rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as view:
            total, at = 0, view.find(needle)
            while at != -1:
                total += 1
                at = view.find(needle, at + 1)
            return total

    def test_the_three_hidden_names_are_in_efts_game_manager_assets_and_its_shader_bundle(self):
        for name in NEW_NAMES:
            needle = name.encode()
            self.assertGreaterEqual(self.count("globalgamemanagers.assets", needle), 1, name)
            self.assertGreaterEqual(self.count("StreamingAssets/Windows/shaders", needle), 1, name)

    def test_the_four_other_names_are_in_scene_shared_assets_only(self):
        for name, file in {ROCK: "sharedassets15.assets", "Cloth/ClothShader": "sharedassets5.assets", "Cloth/ClothShader_backface": "sharedassets5.assets",
                           "Custom/Billboard_FogSheet_Simple": "sharedassets13.assets"}.items():
            self.assertGreaterEqual(self.count(file, name.encode()), 1, name)
            self.assertEqual(self.count("StreamingAssets/Windows/shaders", name.encode()), 0, name)


@unittest.skipUnless((ARENA_DATA / "level101").is_file(), "needs the installed Arena")
class LightComponentCensusTests(unittest.TestCase):
    """Component classes no exporter covers, counted in Arena's own level files (Phase B item 13, measured 2026-11-28 on Arena 0.6.2): Prison has NONE of the
    AreaLight family, so no sign or hall is dark for that reason (AreaLight / CullingAdvancedLightObject: Yard 15 / 15, Chop Shop 29 / 17, Railway Station 174 / 171)."""

    @classmethod
    def setUpClass(cls):
        import UnityPy
        from extract_bay5_audio import script
        cls.counts = {}
        for index in (98, 100, 101, 102, 103):
            env = UnityPy.load(str(ARENA_DATA / f"level{index}"), str(ARENA_DATA / "globalgamemanagers.assets"))
            level = env.files[str(ARENA_DATA / f"level{index}")]
            c = Counter()
            for obj in level.objects.values():
                if obj.type.name == "MonoBehaviour":
                    try:
                        c[script(obj)] += 1
                    except Exception:
                        pass
            cls.counts[index] = c

    def total(self, name):
        return sum(c[name] for c in self.counts.values())

    def test_the_area_light_family_is_absent(self):
        self.assertEqual((self.total("AreaLight"), self.total("CullingAdvancedLightObject"), self.total("HotObject")), (0, 0, 0))

    def test_the_other_unported_classes_match_the_survey(self):
        self.assertEqual((self.total("AnalyticSource"), self.total("StencilShadow")), (59, 19))
        self.assertEqual(self.counts[101]["CullingLightObject"], 598)
        self.assertEqual(self.total("CullingLightObject"), 606)
        self.assertEqual(self.total("FlareLight"), 134)


if __name__ == "__main__":
    unittest.main()
