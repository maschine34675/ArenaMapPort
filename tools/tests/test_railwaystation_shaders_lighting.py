"""Railway Station's shader, lighting-default and light decisions (release 1.0.0 Phase B, PLAN-RAILWAYSTATION item 12, 2026-11-28; record
docs/progress/railwaystation-release.md).

Railway Station (Arena's Arena_Train family, key arena_railwaystation, player-facing "Skybridge") was Catalog-only until the lock-step promotion of release 1.0.0 (umbrella S3, 2026-11-28). This file pins what
item 12 decided offline, in four groups, each skipped when its input is absent (override the work folder with ARENAMAPPORT_WORK_DIR, the Arena data with
ARENAMAPPORT_ARENA_DATA):

  * source pins (repository only): the Railway Station rows of ShaderStandinPolicy (three names, one switch, the seventh FallbacksActive parameter), the unbound
    switch property of ShaderStandins, MapLightingDefaults and BloomTuning; that no emission cap, native water or AreaLight path exists;
  * the package census (work/extract/railwaystation-native-v2): the 29 shader names (none new), who uses the three stand-in names and where they stand, the glass
    renderers with source render queue -1, the light census, the emissive census, the puddle materials, the distant-shadow rows;
  * Arena's source (read-only): the AreaLight family decoded from Arena's own level files (174 AreaLight, 171 CullingAdvancedLightObject, the fields that carry
    shape, colour and intensity), next to Yard's 15 and Chop Shop's 29.

What this cannot show (inferred, host work): whether the three substitutes look right, the ZeroLevel, the night look, whether the halls are dark without the
AreaLight wash (decision 16 of the lead: parity first, the host look decides), whether the glass renders black (decision 17), the bloom.
"""
import glob
import importlib.util
import json
import os
import re
import struct
import sys
import unittest
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("ARENAMAPPORT_WORK_DIR", REPO / "work"))
ARENA_DATA = Path(os.environ.get("ARENAMAPPORT_ARENA_DATA", "D:/Battlestate Games/Escape from Tarkov Arena/EscapeFromTarkovArena_Data"))
PACKAGE = WORK / "extract" / "railwaystation-native-v2"
HAVE_PACKAGE = (PACKAGE / "scenes" / "Arena_Train.json").is_file()
CLIENT = REPO / "ArenaMapPort.Client"
sys.path.insert(0, str(REPO / "tools" / "validate"))
sys.path.insert(0, str(REPO / "tools" / "extract"))
sys.path.insert(0, str(REPO / "analysis" / "scripts"))

PLAY_BOX = (-70.0, 86.0, -38.0, 38.0)          # x0, x1, z0, z1: the plan's start bake bounds (decision 11)
GLASS = "Global Fog/Transparent Reflective Specular"
CLOTH, BACKFACE, BAKED = "Cloth/ClothShader", "Cloth/ClothShader_backface", "p0/Reflective/Bumped Specular SMap Baked"
ROCK = "ANGRYMESH/PBR Rocks/PBR BlendTopDetail (Legacy)"
# The ten distant-shadow rows proposed for the descriptor (hand-off; PLAN-RAILWAYSTATION item 12 wanted 8 to 12): every one-sided candidate that is the FIRST blocker of at
# least 100 m2 of sun at one of the eleven tested hours, with no LODGroup ancestor and a path that resolves to that very object in exactly one owned scene.
DISTANT_ROWS = [
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof/Passenger_Platform_Roof_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Background/Railway_building_background/Railway_building_background_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Train_walls_background/Train_walls_background_SHADOW_LOD0",
    "STENCILS/Ticket_Hall_Stencil",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Train_second_floor_background_left/Train_second_floor_background_left_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Underground/Railway_Station_Waiting_Louge_Coridor_02/Railway_Station_Waiting_Louge_Coridor_02_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Enterance/Train_mainzone_right_background/SkyBridge_Office_Right_Background_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (3)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (1)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0",
    "SBG_Arena_Train_Main/SOO_LOD0/BUILDING_Platform/Passenger_Platform_Roof_Big_Window_01 (2)/Passenger_Platform_Roof_Big_Window_01_SHADOW_LOD0",
]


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
    return json.loads((REPO / "tools" / "maps" / "railwaystation.json").read_text(encoding="utf-8"))


class SourcePinTests(unittest.TestCase):
    def setUp(self):
        self.policy = strip_comments(read(CLIENT / "ShaderStandinPolicy.cs"))
        self.lighting = strip_comments(read(CLIENT / "MapLightingDefaults.cs"))
        self.bloom = strip_comments(read(CLIENT / "BloomTuning.cs"))
        self.standins = strip_comments(read(CLIENT / "ShaderStandins.cs"))
        self.spectators = strip_comments(read(CLIENT / "ArenaSpectators.cs"))

    def test_the_policy_rows_and_the_switch_parameter(self):
        targets = re.search(r"static readonly Dictionary<string, string> RailwayStationTargets = new Dictionary<string, string>\s*\{(.*?)\n        \};", self.policy, re.S).group(1)
        self.assertEqual(dict(re.findall(r"\[(\w+)\]\s*=\s*(\w+)", targets)), {"ClothBackfaceShader": "TwoSidedClothShader"})
        self.assertIn("static bool IsRailwayStation(string mapKey) => mapKey == ArenaMapRegistry.RailwayStation.Key;", self.policy)
        self.assertIn("IsRailwayStation(mapKey)", method_body(self.policy, r"internal static bool FallbacksActive\("))   # also what test_new_map_checklist.py reads
        self.assertIn("bool railwayStationSwitch = false", self.policy)
        self.assertIn("IsRailwayStation(mapKey) && RailwayStationTargets.TryGetValue", self.policy)
        self.assertIn("IsRailwayStation(mapKey)", method_body(self.policy, r"internal static bool UsesExtendedStandins\("))
        # FixFor is untouched: its switch names the cloth and rock names only (the allow-list keeps the rock name away from Railway Station)
        fix = method_body(self.policy, r"internal static StandinFix FixFor\(")
        self.assertNotIn("Railway", fix)
        # the shipped table is still the six Bay5 rows
        table = re.search(r"static readonly Dictionary<string, string> Table = new Dictionary<string, string>\s*\{(.*?)\n        \};", self.policy, re.S).group(1)
        self.assertEqual(len(re.findall(r'\]\s*=\s*"', table)), 6)
        # the glass queue rule covers Air Pit, Railway Station and Prison since the first host look of 2026-11-29 (decision 17: the skylights read black)
        self.assertIn("if (!RestoresShaderDefaultQueue(mapKey)) return recordedQueue", method_body(self.policy, r"internal static int EffectiveRenderQueue\("))
        predicate = re.search(r"internal static bool RestoresShaderDefaultQueue\(string mapKey\) =>\s*(.*?);", self.policy, re.S).group(1)
        self.assertEqual(sorted(re.findall(r"Is(\w+)\(mapKey\)", predicate)), ["AirPit", "Prison", "RailwayStation"])

    def test_the_switch_is_bound_with_its_default_and_passed_as_the_seventh_argument_since_the_promotion(self):
        # release 1.0.0 promotion (umbrella S3, 2026-11-28): the developer key MaterialFixes/RailwayStationShaderStandins is bound (not public) and ShaderRebind
        # hands the property to FallbacksActive as its seventh argument; before the promotion the property returned the default unbound
        self.assertIn("RailwayStationStandinsEnabled", self.standins)
        self.assertRegex(self.standins, r'settings\.Bind\(\s*"MaterialFixes",\s*"RailwayStationShaderStandins",\s*ShaderStandinPolicy\.RailwayStationStandinsDefault')
        self.assertIn("_railwayStationStandins != null ? _railwayStationStandins.Value : ShaderStandinPolicy.RailwayStationStandinsDefault", self.standins)
        self.assertNotIn("RailwayStationStandinsEnabled => ShaderStandinPolicy.RailwayStationStandinsDefault;", self.standins)
        rebind = strip_comments(read(CLIENT / "ShaderRebind.cs"))
        self.assertIn("ShaderStandins.YardStandinsEnabled, ShaderStandins.RailwayStationStandinsEnabled)", rebind)
        self.assertNotIn("RailwayStationShaderStandins", strip_comments(read(CLIENT / "CompactConfiguration.cs")))   # a developer key, never public


    def test_the_descriptor_list_is_exactly_the_decided_three(self):
        self.assertEqual(sidecar().get("shader_fallback_names"), [CLOTH, BACKFACE, BAKED])

    def test_railway_stations_lighting_row_is_a_reserve_rig_with_the_derived_zero_level(self):
        rig = self.lighting[self.lighting.index("internal static RigValues Rig(string mapKey)"):self.lighting.index("internal static bool BindsAuthoredSunKeys")]
        self.assertIn("bool railwayStation = mapKey == ArenaMapRegistry.RailwayStation.Key;", rig)
        self.assertRegex(re.search(r"bool rig = ([^;]*);", rig).group(1), r"\brailwayStation\b")
        zero = re.search(r"ZeroLevel = ([^;]*);", rig).group(1)
        self.assertIn("railwayStation ? -5.0f", zero)
        self.assertIn("yard ? 1.7f", zero)
        self.assertIn("bay5 || autoService ? -8.2f : iceberg ? -3.7f : (equator || airPit || bowl) ? -4.4f : 0f", zero)

    def test_railway_stations_zero_level_follows_the_spawn_floor_rule(self):
        path = REPO / "tools" / "maps" / "railwaystation.modes.json"
        if not path.is_file():
            self.skipTest("tools/maps/railwaystation.modes.json is not written yet")
        markers = json.loads(path.read_text(encoding="utf-8"))["spawn_markers"]
        ys = [row["position"][1] for rows in markers.values() for row in rows]
        self.assertEqual(len(ys), 20)
        self.assertAlmostEqual(min(ys), -0.56, places=2)
        self.assertAlmostEqual(round(min(ys) - 4.4, 1), -5.0, places=6)

    def test_the_bloom_pair_is_the_donor_pair_without_a_migration(self):
        self.assertIn("bool railwayStation = map.Key == ArenaMapRegistry.RailwayStation.Key;", self.bloom)
        self.assertIn("if (prison || railwayStation) { defaultThreshold = DefaultThreshold; defaultIntensity = DefaultIntensity; }", self.bloom)
        self.assertNotIn("Migrate", self.bloom.split("if (prison || railwayStation)")[1].split("\n")[0])

    def test_no_emission_cap_no_native_water_and_area_lights_only_through_the_one_path(self):
        data = sidecar()
        self.assertIn(data.get("emission_cap", 0), (0, 0.0))
        self.assertNotIn("emission_floor", data)
        self.assertFalse(data.get("has_native_water", False))
        import validate_map_descriptors as VMD
        self.assertNotIn("arena_railwaystation", VMD.NATIVE_WATER_MAP_KEYS)
        # Arena's area lights are built through EFT's AreaLight class by exactly one pair of files (release 1.0.0, user decision of 2026-11-29: every map that has some).
        # The class names AreaLight and AreaLightManager (and any other use of the word) may appear, after comment stripping, only in those two client files; the port's own
        # identifiers (the descriptor flag, the class names and the three developer keys) are allowed where they are needed; the shared descriptor may hold only the flag;
        # nothing under the Unity project's Editor folder names any of it; CullingAdvancedLightObject stays banned everywhere (the owned fade never adds it); and the
        # developer probe of 2026-11-29 must not exist anywhere.
        allowed_files = {"NativeAreaLights.cs", "NativeAreaLightsModel.cs"}
        port_identifiers = re.compile(r"\b(?:HasAreaLights|NativeAreaLights|AreaLights|AreaLightIntensity|AreaLightFade)\b")
        flag_only = re.compile(r"\bHasAreaLights\b")
        probe = "AreaLight" + "Probe"
        roots = {
            "client": CLIENT,
            "shared": REPO / "ArenaMapPort.Shared",
            "editor": REPO / "UnityProject" / "Assets" / "ArenaMapPort" / "Editor",
            "server": REPO / "ArenaMapPort.Server",
        }
        offenders = []
        for kind, root in roots.items():
            for path in root.rglob("*"):
                if any(part in ("bin", "obj") for part in path.parts) or not path.is_file():
                    continue
                if probe in path.name:
                    offenders.append("file " + str(path.relative_to(REPO)))
                if path.suffix != ".cs":
                    continue
                code = strip_comments(read(path))
                rel = str(path.relative_to(REPO))
                if "CullingAdvancedLightObject" in code:
                    offenders.append("CullingAdvancedLightObject in " + rel)
                if probe in code:
                    offenders.append(probe + " in " + rel)
                if kind == "client" and path.name in allowed_files:
                    continue
                remaining = flag_only.sub("", code) if kind == "shared" else port_identifiers.sub("", code) if kind == "client" else code
                if "AreaLight" in remaining:
                    offenders.append("AreaLight in " + rel)
        self.assertEqual(offenders, [])

    def test_the_two_area_light_files_exist_and_are_the_only_ones_that_name_the_class(self):
        for name in ("NativeAreaLights.cs", "NativeAreaLightsModel.cs"):
            self.assertTrue((CLIENT / name).is_file(), name)
        glue = strip_comments(read(CLIENT / "NativeAreaLights.cs"))
        self.assertRegex(glue, r"\bAreaLight\b")
        self.assertRegex(glue, r"\bAreaLightManager\b")
        self.assertNotRegex(strip_comments(read(CLIENT / "NativeAreaLightsModel.cs")), r"\bAreaLight(Manager)?\b")   # the model is Unity-free

    def test_the_crowdless_case_is_an_explicit_null_since_the_promotion(self):
        body = re.search(r"static string DesignScene\(string key\)\s*\{(?P<body>.*?)\n        \}\n", self.spectators, re.S).group("body")
        case = re.search(r'case "arena_railwaystation":\s*return (null|"[A-Za-z_0-9]+");', body)
        self.assertIsNotNone(case)
        self.assertEqual(case.group(1), "null")      # test_crowdless_maps pins the partition: the case came with CROWDLESS_MAP_KEYS at the promotion


@unittest.skipUnless(HAVE_PACKAGE, "needs work/extract/railwaystation-native-v2")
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
                    cls.scene_lights[scene.name] += 1
                    cls.lights.append((scene.name, scene.active(oid) and light.get("enabled", True), light, comps.get("CullingLightObject")))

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

    def test_29_shader_names_over_417_materials_and_none_is_new_to_the_accepted_packages(self):
        counts = self.names()
        self.assertEqual((len(self.materials), len(counts)), (417, 29))
        released = set()
        for path in glob.glob(str(REPO / "dist" / "BepInEx" / "plugins" / "maschine-ArenaMapPort" / "material-shaders.*.json")):
            if Path(path).name in ("material-shaders.arena_prison.json", "material-shaders.arena_railwaystation.json"):
                continue
            released |= {v["shader"] for v in json.loads(Path(path).read_text(encoding="utf-8")).values()}
        if released:                                      # a checkout without the staged dist has no sidecars to compare with
            self.assertEqual(set(counts) - released, set())
        # the three names that need a row and the two that deliberately get none
        for name in (CLOTH, BACKFACE, BAKED, ROCK, "Nature/SpeedTree8"):
            self.assertIn(name, counts)
        for name in ("Custom/Billboard_FogSheet_Simple", "Hidden/Tree Billboard LOD", "Nature/SpeedTree", "Impostors/Examples/StandardCrossfade",
                     "Hidden/Amplify Impostors/Octahedron Impostor", "Custom/WireNetting"):
            self.assertNotIn(name, counts, name)                          # no fog sheet: AutoService's list minus it is Railway Station's list

    def test_who_uses_the_three_stand_in_names_and_where(self):
        users = self.by_shader()
        cloth = users[CLOTH]
        self.assertEqual((len(cloth), sum(r[2] for r in cloth), sum(self.inside(r) for r in cloth)), (156, 156, 150))
        backface = users[BACKFACE]
        self.assertEqual((len(backface), sum(r[2] for r in backface), sum(self.inside(r) for r in backface)), (25, 25, 25))
        baked = users[BAKED]
        # SMap Baked: two background-building materials, all three renderers outside the play box (the Cardinal_Building_03 wall hulls at z about -140, one BAKELOD piece)
        self.assertEqual((len(baked), sum(r[2] for r in baked), sum(self.inside(r) for r in baked)), (3, 3, 0))
        self.assertEqual(sum(1 for r in baked if r[1].startswith("NO_CULLING/Cardinal_Building_03")), 2)

    def test_the_two_names_without_a_row_resolve_in_process_on_iceberg_and_stand_in_the_play_space_here(self):
        users = self.by_shader()
        rocks = users[ROCK]
        self.assertEqual((len(rocks), sum(r[2] for r in rocks), sum(self.inside(r) for r in rocks)), (260, 260, 260))      # the entrance rocks: the biggest exposure if it does not resolve
        trees = users["Nature/SpeedTree8"]
        self.assertEqual((len(trees), sum(r[2] for r in trees), sum(self.inside(r) for r in trees if r[2])), (32, 24, 24))   # three olive trees, LOD3 billboards inactive
        self.assertTrue(all("VIP_LOUNGE_OO" in r[1] or "/Platform" in r[1] for r in trees))

    def test_the_glass_renderers_with_source_render_queue_minus_one(self):
        # decision 17 (the Air Pit near-black-glass pattern): 321 of 463 glass renderers on the transparent shader record render queue -1, 125 of them active; the rule
        # that restores the shader default covers Air Pit, Railway Station and Prison since the host look of 2026-11-29 (ShaderStandinPolicy.RestoresShaderDefaultQueue)
        glass = {k: m for k, m in self.materials.items() if m["shader"] == GLASS}
        self.assertEqual(len(glass), 15)
        slots = Counter()
        active = Counter()
        for mid, m in glass.items():
            for u in self.users.get(mid, []):
                slots[m["render_queue"]] += 1
                active[m["render_queue"]] += bool(u[2])
        self.assertEqual(dict(slots), {-1: 321, 3000: 142})
        self.assertEqual(dict(active), {-1: 125, 3000: 84})
        by_name = Counter()
        for mid, m in glass.items():
            if m["render_queue"] == -1:
                by_name[m.get("source_name")] += sum(bool(u[2]) for u in self.users.get(mid, []))
        self.assertEqual((by_name["Train_Glass_scratched_black"], by_name["Train_glass_dirty"]), (115, 10))
        # Air Pit's package, which the rule was written for: 99 slots at -1, 23 of them active (the hall glass that rendered near-black)
        airpit = WORK / "extract" / "airpit-native-v10"
        if (airpit / "materials").is_dir():
            ids = {Path(p).stem for p in glob.glob(str(airpit / "materials" / "*.json"))
                   if json.loads(Path(p).read_text(encoding="utf-8"))["shader"] == GLASS and json.loads(Path(p).read_text(encoding="utf-8"))["render_queue"] == -1}
            self.assertGreaterEqual(len(ids), 1)

    def test_the_emissive_census_has_no_cap_and_stays_below_icebergs(self):
        spec = importlib.util.spec_from_file_location("ice_cap_census", REPO / "tools" / "tests" / "test_iceberg_emission_cap.py")
        ice = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ice)
        rows = ice.census(PACKAGE)
        self.assertEqual(len(rows), 25)
        self.assertEqual([(round(r[0], 2), r[2]) for r in rows[:4]],
                         [(4.0, "Train_emissive_02"), (3.93, "Projector_portable_Albedo_emissive"), (2.7, "mall_TrackLight_emissive"), (2.59, "shopping_mall_lamp_lum_ceiling_emissive")])
        self.assertEqual(sum(1 for r in rows if r[0] > 4.6), 0)         # Iceberg's cap would take nothing down
        self.assertEqual(sum(1 for r in rows if r[0] > 3.0), 2)
        for stem, package in {"equator": "equator-native-v5", "bay5": "bay5-native-v5", "airpit": "airpit-native-v10", "bowl": "bowl-native-v2",
                              "autoservice": "autoservice-native-v2", "yard": "yard-native-v2"}.items():
            if not (WORK / "extract" / package / "scenes").is_dir():
                continue
            self.assertLess(ice.census(WORK / "extract" / package)[0][0], 4.2, stem)    # the released maps without a cap peak at 3.6 to 4.1 as well
        self.assertLess(rows[0][0], 4.2)

    def test_the_light_census(self):
        lights = self.lights
        self.assertEqual(len(lights), 256)
        self.assertEqual(dict(self.scene_lights), {"Arena_Train_Light_TeamFight": 251, "Arena_Train_TeamFight": 1, "Arena_Train_TeamFight_DesignStuff": 4})
        self.assertEqual(Counter(l["light_type"] for _, _, l, _ in lights), {"Spot": 154, "Point": 102})          # no Directional light: no authored sun
        self.assertEqual((self.types["CullingLightObject"], self.types["VolumetricLight"], self.types["LightFlicker"]), (245, 2, 0))
        self.assertEqual(sum(1 for _, a, _, _ in lights if a), 201)        # 197 in the Light scene + the capture-point spots
        self.assertEqual(self.lod_groups, 3214)
        ranges = sorted(l["range"] for _, _, l, _ in lights)
        self.assertEqual((round(ranges[len(ranges) // 2], 2), round(ranges[-1], 2), sum(r > 10 for r in ranges)), (7.48, 36.34, 74))
        effective = [c["max_light_intensity"] if c["use_light_intensity_from_editor"] else l["intensity"] for _, _, l, c in lights if c]
        self.assertEqual((max(effective), sum(e > 3 for e in effective)), (8.0, 40))
        # the three high warm fills outside the south edge (NO_CULL/Point Light, range 36 m, fade end 140 m): the only sky-fill-like lamps, on at every hour
        fills = [(l, c) for s, a, l, c in lights if c and l["range"] > 36 and l["light_type"] == "Point" and a]
        self.assertEqual(len(fills), 3)
        self.assertTrue(all(c["fade_end_distance"] == 140.0 for _, c in fills))
        # realtime shadows: 13 culling lights start with shadows mode 2 (3 of them active), twelve lights carry a Soft shadow flag
        self.assertEqual(sum(1 for _, _, _, c in lights if c and c["initial_shadows_mode"] == 2), 13)
        self.assertEqual(sum(1 for _, _, l, _ in lights if l["shadow_type"] != "None"), 12)

    def test_every_light_class_the_importer_does_not_port_is_absent_from_the_package(self):
        for name in ("AreaLight", "CullingAdvancedLightObject", "HotObject", "AnalyticSource", "StencilShadow", "FlareLight", "MultiFlare"):
            self.assertEqual(self.types[name], 0, name)
        # the 13 per-room reflection probes ARE in the package and the importer drops them (SceneAssembler: out of scope, decision 8): no local reflections
        self.assertEqual(self.types["ReflectionProbe"], 13)
        importer = read(REPO / "UnityProject" / "Assets" / "ArenaMapPort" / "Editor" / "Import" / "SceneAssembler.cs")
        self.assertRegex(importer, r'case "ReflectionProbe":\s*break;')
        self.assertEqual((self.types["Rigidbody"], self.types["SmallPhysicsObject"]), (0, 0))       # no physics props at all
        self.assertEqual(self.types["StaticDeferredDecal"], 342)

    def test_the_puddle_and_water_materials(self):
        # the water decal shader: 'puddle indoor static' (8 renderers, all active, no rain keyword) and one inactive runway decal (the same name and id Air Pit excludes)
        water = {k: m for k, m in self.materials.items() if m["shader"] == "Decal/Water Deferred Decal"}
        self.assertEqual(sorted(water), ["70f045bb011600e7", "823c859e2c5d11bc"])
        self.assertEqual([(len(self.users[k]), sum(u[2] for u in self.users[k])) for k in sorted(water)], [(8, 8), (1, 0)])
        self.assertEqual(water["70f045bb011600e7"]["keywords"], [])
        self.assertIn("USERAIN", water["823c859e2c5d11bc"]["keywords"])
        self.assertNotIn("0877f2335044042e", self.materials)         # the rain-driven 'puddle' of the seven released maps is not here
        # no water of any other kind: no sea, no WaterContainer; the one FX/SimpleWater4 renderer is the bench fountain
        self.assertEqual(len(self.users[next(k for k, m in self.materials.items() if m["shader"] == "FX/SimpleWater4")]), 1)
        self.assertEqual(self.types["EFT.Water.WaterContainer"], 0)

    def test_the_distant_shadow_model_and_the_ten_proposed_rows(self):
        import distant_shadow_census as C
        base = C.census(PACKAGE, [], False)
        self.assertEqual((base.lod_groups, len(base.native), base.draw_records), (3214, 1348, 1423))     # the host's _renderList.Count should read 1,423 if the model holds
        self.assertEqual((len(base.other_lod), len(base.unreferenced)), (1145, 466))
        result = C.census(PACKAGE, DISTANT_ROWS, False)
        self.assertEqual(result.skipped_paths, [])                       # every row would be enrolled by the client
        self.assertEqual(result.draw_records, 1433)
        self.assertEqual(sum(1 for r in result.native if r.get("enrolled")), 10)
        # each path resolves to the proposed object in exactly ONE owned scene (first root, first child of a name per level), none sits under a LODGroup, all are one-sided
        scenes = {}
        for path in sorted(glob.glob(str(PACKAGE / "scenes" / "*.json"))):
            scene = C.Scene(Path(path))
            scenes[scene.name] = scene
        unreferenced = {(r["scene"], r["path"]): r for r in base.unreferenced}
        for row in DISTANT_ROWS:
            where = [n for n, s in scenes.items() if s.find(row) is not None]
            self.assertEqual(len(where), 1, row)
            scene = scenes[where[0]]
            record = unreferenced[(where[0], row)]
            self.assertEqual(scene.find(row), record["id"], row)
            self.assertFalse(scene.has_lod_ancestor(record["id"]), row)
            self.assertEqual(record["cast"], "ShadowsOnly", row)
        self.assertEqual(len(set(DISTANT_ROWS)), 10)
        # not listed on purpose: the 398 m platform floor proxy (coplanar with the visual floor, the Yard courtyard rule) and the two Cardinal_Building_03 hulls (LODGroup ancestor)
        for r in base.unreferenced:
            if r["name"] in ("Passenger_platform_SHADOW_LOD0", "Cardinal_Building_03_Wall_SHADOW_LOD0"):
                self.assertNotIn(r["path"], DISTANT_ROWS)
        # nothing SpawnGates moves: the four sliding doors of the TeamFight design scene
        self.assertTrue(all("Sliding_Doors" not in r for r in DISTANT_ROWS))
        self.assertEqual(sidecar().get("distant_shadow_caster_paths", []) in ([], DISTANT_ROWS), True)


@unittest.skipUnless((ARENA_DATA / "level156").is_file(), "needs the installed Arena")
class AreaLightCensusTests(unittest.TestCase):
    """The AreaLight family no exporter carries, read from Arena's own level files (measured 2026-11-28 on Arena 0.6.2). Layout of an AreaLight MonoBehaviour (EFT
    decompile AreaLight.cs / BaseLight.cs; every bool in its own 4-byte unit; checked against the 174 real instances: all 180 bytes): a 32-byte header, then 4-byte words
    8 m_Intensity, 9 size, 10 length, 11 depth, 12-14 m_ClipBoxSize, 15 m_Angle, 16 m_Hardness, 17 m_SpecularScale, 18-21 m_Color, 22 m_Ambient, 23 m_Negative, 24 m_Specular,
    25 m_RenderSource. CullingAdvancedLightObject (200 bytes): _fadeStartDistance at word 28, _fadeEndDistance 29, an AnimationCurve (count at 30, 7 words per key, 3 ints),
    then _maxLightIntensity, which sets the AreaLight's m_Intensity at runtime (UpdateIntensity: m_Intensity = max x fade multiplier)."""

    @classmethod
    def setUpClass(cls):
        import UnityPy
        from extract_bay5_audio import script
        cls.area, cls.cal, cls.counts = [], [], {}
        for index in (156, 158, 159):
            env = UnityPy.load(str(ARENA_DATA / f"level{index}"), str(ARENA_DATA / "globalgamemanagers.assets"))
            level = env.files[str(ARENA_DATA / f"level{index}")]
            c = Counter()
            for obj in level.objects.values():
                if obj.type.name != "MonoBehaviour":
                    continue
                try:
                    name = script(obj)
                except Exception:
                    continue
                c[name] += 1
                if name == "AreaLight":
                    raw = obj.get_raw_data()
                    w = lambda i, raw=raw: struct.unpack_from("<f", raw, i * 4)[0]
                    wi = lambda i, raw=raw: struct.unpack_from("<i", raw, i * 4)[0]
                    cls.area.append(dict(len=len(raw), intensity=w(8), size=w(9), length=w(10), depth=w(11), clip=(w(12), w(13), w(14)), angle=w(15), hardness=w(16),
                                         color=(w(18), w(19), w(20), w(21)), ambient=wi(22), negative=wi(23), specular=wi(24), render_source=wi(25)))
                elif name == "CullingAdvancedLightObject":
                    raw = obj.get_raw_data()
                    n = struct.unpack_from("<i", raw, 30 * 4)[0]
                    k = 31 + 7 * n + 3
                    cls.cal.append(dict(len=len(raw), keys=n, fade_start=struct.unpack_from("<f", raw, 28 * 4)[0], fade_end=struct.unpack_from("<f", raw, 29 * 4)[0],
                                        max_intensity=struct.unpack_from("<f", raw, k * 4)[0], lamp=struct.unpack_from("<i", raw, (k + 1) * 4)[0]))
            cls.counts[index] = c

    def total(self, name):
        return sum(c[name] for c in self.counts.values())

    def test_the_counts_and_the_other_unported_classes(self):
        self.assertEqual((self.total("AreaLight"), self.total("CullingAdvancedLightObject")), (174, 171))
        self.assertEqual((self.counts[156]["AreaLight"], self.counts[158]["AreaLight"]), (173, 1))
        self.assertEqual((self.total("AnalyticSource"), self.total("StencilShadow"), self.total("HotObject")), (8, 4, 3))
        self.assertEqual((self.total("CullingLightObject"), self.total("VolumetricLight"), self.total("FlareLight")), (245, 2, 50))

    def test_what_an_area_light_carries(self):
        a, c = self.area, self.cal
        self.assertEqual((len(a), len(c)), (174, 171))
        self.assertEqual({x["len"] for x in a}, {180})
        self.assertEqual({x["len"] for x in c}, {200})
        self.assertEqual({x["keys"] for x in c}, {2})                         # the default ease-in-out fade curve, 2 keys
        self.assertEqual({x["lamp"] for x in c}, {0})                         # none is controlled by a lamp controller
        # a flat emitter: no rendered source, hardness 0, one cone angle, a 2 m (or 1 m) depth, always the same box of influence per light
        self.assertEqual({round(x["angle"], 1) for x in a}, {100.0})
        self.assertEqual({x["hardness"] for x in a}, {0.0})
        self.assertEqual({round(x["depth"], 1) for x in a}, {1.0, 2.0})
        self.assertEqual({x["render_source"] for x in a}, {0})
        # the shape: 111 of the 162 active ones are tubes (length at least three times the width), the rest panels; the largest is a 0.5 x 177 m train-hall strip
        self.assertEqual(round(min(x["size"] for x in a), 3), 0.267)
        self.assertEqual(round(max(x["length"] for x in a)), 177)
        # the colour: warm white to orange and cool white to blue, both about equal in number; 67 are ambient fills, 2 negative lights (they darken), 118 add specular
        self.assertEqual((sum(x["ambient"] for x in a), sum(x["negative"] for x in a), sum(x["specular"] for x in a)), (67, 2, 118))
        warm = sum(1 for x in a if x["color"][0] > x["color"][2] + 0.15)
        cool = sum(1 for x in a if x["color"][2] > x["color"][0] + 0.15)
        self.assertEqual((warm, cool), (81, 75))
        # the intensity: 0.05 to 3.8 (median about 0.5); the culling object's maximum carries the same number
        self.assertEqual((round(min(x["intensity"] for x in a), 2), round(max(x["intensity"] for x in a), 1)), (0.05, 3.8))
        self.assertEqual((round(min(x["max_intensity"] for x in c), 2), round(max(x["max_intensity"] for x in c), 1)), (0.05, 3.8))
        self.assertEqual((min(x["fade_end"] for x in c), max(x["fade_end"] for x in c)), (12.0, 100.0))

    def test_the_comparison_with_the_other_maps_that_shipped_without_the_path(self):
        import UnityPy
        from extract_bay5_audio import script

        def count(indices):
            total = Counter()
            for index in indices:
                if not (ARENA_DATA / f"level{index}").is_file():
                    self.skipTest(f"level{index} is not present")
                env = UnityPy.load(str(ARENA_DATA / f"level{index}"), str(ARENA_DATA / "globalgamemanagers.assets"))
                for obj in env.files[str(ARENA_DATA / f"level{index}")].objects.values():
                    if obj.type.name == "MonoBehaviour":
                        try:
                            total[script(obj)] += 1
                        except Exception:
                            pass
            return total
        yard = count((72, 73, 74, 310, 317))
        chop = count((62, 65, 66, 136))
        self.assertEqual((yard["AreaLight"], yard["CullingAdvancedLightObject"]), (15, 15))
        self.assertEqual((chop["AreaLight"], chop["CullingAdvancedLightObject"]), (29, 17))
        self.assertGreater(self.total("AreaLight"), 5 * yard["AreaLight"])
        self.assertGreater(self.total("AreaLight"), 5 * chop["AreaLight"])


if __name__ == "__main__":
    unittest.main()
