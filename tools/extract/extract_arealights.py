"""Recover Arena's AreaLight rows (the area-light path of the ported maps) from the user's own Arena installation.

Arena lights its interiors with EFT's own `AreaLight` component (a flat emitter with a clip box, drawn by EFT's `AreaLightManager`) and a
`CullingAdvancedLightObject` beside it (distance fade). The importer carries neither, so a ported scene had none of them until the client
repair `NativeAreaLights` (docs/progress/native-arealights.md) rebuilt them from the rows this tool writes:
`<output>/arealights.json` (one map) or `<output>/<map_key>/arealights.json` (`--map all`), schema 1, validated by `validate_arealights`.
The rows are Arena's data: they live only under ignored `work/extract/arealights` and the staged `dist/`, never in a tracked file.
This tool reads ONLY the installed Arena and the accepted packages under `work/extract`, and writes ONLY to `--output`.

Seven maps carry area lights (`SCENES`); Bay5 and Prison have none in any imported scene and are refused with a message.

How a row is made
-----------------
1. Every scene the map imports (`SCENES`, the index of Arena's `level<N>` file) is scanned for MonoBehaviours whose script class is
   `AreaLight` or `CullingAdvancedLightObject`. The map's Scripts scene must hold none of the family (a light there would be a mode object).
2. The owner's world transform is composed from the GameObject chain (local position, rotation, scale from the root down, as Unity does);
   the owner is "active" when every GameObject up the chain is active (m_IsActive of each).
3. The owner is matched to the accepted package's object (`work/extract/<package>/scenes/<scene>.json`): same-named scene first, then any
   other scene, by hierarchy path AND world position within 1 cm, one-to-one. The package owner must exist, carry a MeshRenderer (EFT's
   `AreaLight.InitDirect` needs one on the same object) and, for a light that is active in Arena, be active. Two Arena rows that resolve to
   the same package owner with identical decoded data are one light seen in two scenes (Air Pit's ShootOut_Light and Light scenes): the
   second is a "twin" and is dropped. Arena rows with no package owner are allowed only where `MISSING_IN_PACKAGE` pins them
   (Air Pit: six lights of a group its partial scene does not select).
4. Which rows are exported: lights active in Arena (and in the package), plus "follow" rows. A follow row is a light whose owner or an
   ancestor IS a switch-row NODE of `tools/maps/<stem>.doors.json` (barrier/part/node of a row that has a `switch` block; never the barrier
   root) or lies under a mode-object path of `tools/maps/<stem>.modes.json`. The port switches those objects at run time (Chop Shop's RED and
   GREEN door lamps, Equator's capture-point light), so the client lets the light follow its owner's activity; a follow row is exported
   whether or not Arena has it active. Any other light under an `opened_barriers` / `start_gates` / `held_gates` root or under a moved
   pose node fails the export (the census found none).
5. The effective intensity is the fade component's `_maxLightIntensity` when the component exists and it is >= 0 (EFT's
   `CullingAdvancedLightObject` writes `m_Intensity = max x fade multiplier`, so the AreaLight's own value is only the editor value),
   else the AreaLight's own intensity. Both numbers are kept (`intensity`, `area_intensity`).

Record layouts (little-endian 4-byte words; every bool in its own word)
------------------------------------------------------------------------
`AreaLight` MonoBehaviour, exactly 180 bytes = 45 words. How this was established: words 0 to 7 are the MonoBehaviour header (GameObject PPtr
as file id + 8-byte path id = words 0 to 2, m_Enabled byte + padding = word 3, m_Script PPtr = words 4 to 6, empty m_Name = length word 7);
words 8 to 25 follow the serialized field order of EFT's own `BaseLight` / `AreaLight` classes (decompile AreaLight.cs, BaseLight.cs): 8 m_Intensity,
9 size, 10 length, 11 depth, 12 to 14 m_ClipBoxSize, 15 m_Angle, 16 m_Hardness, 17 m_SpecularScale, 18 to 21 m_Color (RGBA), 22 m_Ambient,
23 m_Negative, 24 m_Specular, 25 m_RenderSource. That reading is confirmed by constraints that hold on every one of the 292 decoded active rows of the
seven maps with area lights (286 are exported, the 6 negative ones are left out) and that a wrong offset would break: every float is finite, size / length / depth positive, the clip box is never smaller than
the emitter (clip x >= length x size, clip y >= size, clip z >= depth), the angle is in 0..179, hardness below 1, every flag word is 0 or 1,
and the real Railway Station lamps (a 177 m train-hall strip, 0.27 m wide) have a clip box that wraps exactly that strip.
Words 26 to 44 do NOT follow EFT's order (EFT would put m_SourceColor at 26 to 29; Arena's data is zero there). What the data shows: 26 to 33 are
zero on every light, word 34 is 0 or 1 (kept as `flag34` for audit and ignored by the client; it is 1 on Air Pit's 20 plane-highlight lights, Chop
Shop's 10 lamps and two Iceberg lights: a spot or shadow switch is possible, nothing proves it), 35 to 38 read as an RGBA colour (white on most
lights; unused because every m_RenderSource is 0) and 39 to 44 are two object pointers that are not decoded.
`CullingAdvancedLightObject`, exactly 200 bytes = 50 words: header words 0 to 7, word 8 the cull distance (CullingObject's), words 9 to 27 base
fields not decoded, 28 _fadeStartDistance, 29 _fadeEndDistance, 30 the key count of _fadeCurve (an AnimationCurve: 7 words per key = time, value,
inSlope, outSlope, weightedMode, inWeight, outWeight, then pre-infinity, post-infinity and rotation order words), so with two keys the keys sit
at words 31 to 44, the three curve words at 45 to 47, 48 _maxLightIntensity and 49 _isControlledByLampController. The curve must be exactly EFT's
default `AnimationCurve.EaseInOut(0, 1, 1, 0)` (key 0 = time 0, value 1, key 1 = time 1, value 0, all slopes 0): the client computes the fade
as 1 - smoothstep and that is only the same curve for those keys. The cull distance must equal the fade end on every row.
A row whose fade end is not above its start (Railway Station's one dead row) is kept in the file with its numbers and is dead: the client
excludes it.
6. Negative lights are never built (`NEGATIVE_NOT_BUILT`, host rounds 1 and 2, GPU-2, 2026-11-29): on the host they made walkable places flat black by day and at
   night, the first-person weapon included: Equator's two WC rooms and respawn box (three lights under `STENCILS/`) and Railway Station's waiting-hall
   strip (two lights under `WAITING_HALL/AREA_LIGHT`). The rule is one rule on every map: every ACTIVE, NEGATIVE, non-follow row is dropped; the exact
   count is pinned per map (Equator 3, Bowl 1, Railway Station 2, every other map 0); a negative FOLLOW row (active or not) fails the export, and so does
   a count that differs from the pin. Dropped rows stay in `source_area_lights` / `source_active`, so source_active minus package_rows is the dropped
   count plus the active rows that have no package owner or are twins (see EXPECTED_CENSUS); the file carries no negative row, `negative` stays in
   schema 1 and is always false, and `validate_arealights` refuses a file with a row that says true. Bowl's one negative light (fan zone, no walkable
   floor near it) goes by the rule without having been looked at. The tool's summary line prints how many rows were left out (`notBuilt=N`).

Generated data is proprietary source content: output belongs in ignored work/.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
from pathlib import Path

import numpy as np
import UnityPy

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:  # standalone-importable regardless of caller sys.path setup
    sys.path.insert(0, _HERE)

from extract_bay5_audio import hierarchy  # noqa: E402
from extract_multiflare import SOURCE  # noqa: E402

SCHEMA_VERSION = 1
GENERATOR = "extract_arealights 1"
REPO = Path(__file__).resolve().parents[2]
MAPS_DIR = REPO / "tools" / "maps"
DEFAULT_PACKAGE_ROOT = REPO / "work" / "extract"
AL_BYTES, CAL_BYTES = 180, 200
MAX_ROWS = 256
MAX_FILE_BYTES = 512 * 1024
MATCH_TOLERANCE = 0.01  # metres, package owner against Arena owner
ROTATION_DOT_MIN = 1 - 1e-4

# The seven maps with area lights, in registry order. {Arena level index: scene name}; the scene names are the accepted package's
# names (Equator and Bay5 packages have no scene_registry: their indices are Arena's BuildSettings entries of those names, each unique).
SCENES = {
    "arena_equator": {51: "Arena_Equator", 53: "Arena_Equator_DesignStuff", 55: "Arena_Equator_Lighting",
                      57: "Arena_Equator_TeamFight_DesignStuff", 58: "Arena_Equator_TeamFight"},
    "arena_airpit": {324: "Arena_AirPit_ShootOut", 325: "Arena_AirPit_ShootOut_Light", 40: "Arena_Airpit_DesignStuff",
                     29: "Arena_Airpit_TeamFight", 28: "Arena_Airpit_TeamFight_DesignStuff", 38: "Arena_Airpit_Main_hall",
                     37: "Arena_Airpit_Light"},
    "arena_bowl": {41: "Arena_Bowl", 46: "Arena_Bowl_Building", 95: "Arena_Bowl_Grass", 45: "Arena_Bowl_Light",
                   43: "Arena_Bowl_DesignStuff", 47: "Arena_Bowl_TeamFight", 48: "Arena_Bowl_TeamFight_DesignStuff"},
    "arena_iceberg": {256: "Arena_Sanatorium", 260: "Arena_Sanatorium_Grass", 258: "Arena_Sanatorium_Light",
                      257: "Arena_Sanatorium_DesignStuff", 375: "Arena_Sanatorium_CheckPoint",
                      376: "Arena_Sanatorium_CheckPoint_DesignStuff"},
    "arena_autoservice": {62: "Arena_AutoService", 65: "Arena_AutoService_DesignStuff",
                          136: "Arena_AutoService_TeamFight_DesignStuff", 66: "Arena_AutoService_Light"},
    "arena_yard": {72: "Arena_Yard", 162: "Arena_Yard_Grass", 73: "Arena_Yard_DesignStuff", 310: "Arena_Yard_TeamFight",
                   317: "Arena_Yard_TeamFight_DesignStuff", 74: "Arena_Yard_Light"},
    "arena_railwaystation": {161: "Arena_Train", 155: "Arena_Train_DesignStuff", 192: "Arena_Train_Grass", 158: "Arena_Train_TeamFight",
                             159: "Arena_Train_TeamFight_DesignStuff", 156: "Arena_Train_Light_TeamFight"},
}
# The Scripts scene (summer) of each map: it must hold no member of the family.
SCRIPTS_SCENES = {"arena_equator": 54, "arena_airpit": 36, "arena_bowl": 44, "arena_iceberg": 255, "arena_autoservice": 69,
                  "arena_yard": 75, "arena_railwaystation": 157}
PACKAGES = {"arena_equator": "equator-native-v5", "arena_airpit": "airpit-native-v10", "arena_bowl": "bowl-native-v2",
            "arena_iceberg": "iceberg-native-v2", "arena_autoservice": "autoservice-native-v2", "arena_yard": "yard-native-v2",
            "arena_railwaystation": "railwaystation-native-v2"}
NO_AREA_LIGHTS = ("arena_bay5", "arena_prison")
# Counters of the source, pinned: a drifting Arena source or package fails the export. source_area_lights / source_active = AreaLight components
# in the imported scenes (active = every GameObject up the chain active); twins = Arena rows that are the same light as an earlier row of another
# scene; missing_in_package = active Arena lights without a package owner; the last four count the exported rows.
CENSUS_KEYS = ("source_area_lights", "source_active", "package_rows", "follow_rows", "twins", "missing_in_package", "dead_fade_rows",
               "no_fade_rows", "render_source_true")
EXPECTED_CENSUS = {
    # package_rows is not source_active: it is source_active minus the negative rows of NEGATIVE_NOT_BUILT (Equator 5 - 3 = 2, Bowl 31 - 1 = 30,
    # Railway Station 162 - 2 = 160), minus twins and active rows without a package owner (Air Pit 65 - 20 - 6 = 39), plus the follow rows that are
    # inactive in Arena (Chop Shop 23 + 6 = 29). The source counters never change with the rule.
    "arena_equator": dict(source_area_lights=13, source_active=5, package_rows=2, follow_rows=2, twins=0, missing_in_package=0,
                          dead_fade_rows=0, no_fade_rows=2, render_source_true=0),
    "arena_airpit": dict(source_area_lights=78, source_active=65, package_rows=39, follow_rows=0, twins=20, missing_in_package=6,
                         dead_fade_rows=0, no_fade_rows=0, render_source_true=0),
    "arena_bowl": dict(source_area_lights=31, source_active=31, package_rows=30, follow_rows=0, twins=0, missing_in_package=0,
                       dead_fade_rows=0, no_fade_rows=0, render_source_true=0),
    "arena_iceberg": dict(source_area_lights=28, source_active=11, package_rows=11, follow_rows=0, twins=0, missing_in_package=0,
                          dead_fade_rows=0, no_fade_rows=0, render_source_true=0),
    "arena_autoservice": dict(source_area_lights=29, source_active=23, package_rows=29, follow_rows=12, twins=0, missing_in_package=0,
                              dead_fade_rows=0, no_fade_rows=12, render_source_true=0),
    "arena_yard": dict(source_area_lights=15, source_active=15, package_rows=15, follow_rows=0, twins=0, missing_in_package=0,
                       dead_fade_rows=0, no_fade_rows=0, render_source_true=0),
    "arena_railwaystation": dict(source_area_lights=174, source_active=162, package_rows=160, follow_rows=0, twins=0,
                                 missing_in_package=0, dead_fade_rows=1, no_fade_rows=3, render_source_true=0),
}
# Negative lights are never built (host rounds 1 and 2 of the area lights, GPU-2, 2026-11-29): every ACTIVE, NEGATIVE, non-follow row of a map is dropped,
# and the exact number is pinned per map (a map not listed has 0). A negative FOLLOW row fails the export, so does a count that differs from the pin.
# Reason (the cause is inferred, nobody ran Arena): a negative light subtracts a contribution that the port's lighting does not have; on the host it made walkable
# places flat black, by day and at night, the first-person weapon included (Equator: STENCILS/Respawn2_NegativeAreaLight (5), WC_NegativeAreaLight (3)
# and (4); Railway Station: WAITING_HALL/AREA_LIGHT/AreaLight (107) and (111)). Bowl's one goes by the rule and was not looked at.
NEGATIVE_NOT_BUILT = {"arena_equator": 3, "arena_bowl": 1, "arena_railwaystation": 2}

# Active Arena lights a package may lack, per map: only a light whose hierarchy path starts with the prefix (Air Pit's partial Light scene does not
# select the PLANE_AREA_HIGHLIGHTS siblings 5 and 17 to 21).
MISSING_IN_PACKAGE_PREFIX = {"arena_airpit": "SBG_Airpit_Light/OO/PLANE_AREA_HIGHLIGHTS/"}


def require(value, message):
    if not value:
        raise ValueError("AreaLights: " + message)


def finite(values):
    if isinstance(values, dict):
        return all(finite(x) for x in values.values())
    if isinstance(values, (list, tuple)):
        return all(finite(x) for x in values)
    return not isinstance(values, float) or math.isfinite(values)


def f32(value):
    """A float32 as the shortest decimal that reads back as the same float32 (0.2, not 0.20000000298023224): stable and compact in the file."""
    return float(np.format_float_positional(np.float32(value), unique=True, trim="-"))


# --- record decoders -----------------------------------------------------------------------------------------------------------------------

def rnd(value, digits):
    """Round half-even and fold -0.0 into 0.0 (a stable file)."""
    return round(value, digits) + 0.0


def decode_area_light(raw):
    """Decode one 180-byte AreaLight MonoBehaviour payload (layout in the module docstring); anything else fails closed."""
    require(len(raw) == AL_BYTES, f"AreaLight record is {len(raw)} bytes, expected {AL_BYTES}")
    w = struct.unpack("<45I", raw)
    f = struct.unpack("<45f", raw)
    require(w[3] in (0, 1), "AreaLight enabled word is not 0/1")
    require(w[7] == 0, "AreaLight carries a name")
    for i in (22, 23, 24, 25, 34):
        require(w[i] in (0, 1), f"AreaLight flag word {i} is not 0/1")
    require(not any(w[26:34]), "AreaLight words 26-33 are not zero")
    require(all(math.isfinite(x) for x in f[8:22]) and all(math.isfinite(x) for x in f[35:39]), "AreaLight non-finite value")
    return dict(enabled=bool(w[3]), intensity=f[8], size=f[9], length=f[10], depth=f[11], clip=[f[12], f[13], f[14]], angle=f[15],
                hardness=f[16], specular_scale=f[17], color=[f[18], f[19], f[20], f[21]], ambient=bool(w[22]), negative=bool(w[23]),
                specular=bool(w[24]), render_source=bool(w[25]), flag34=int(w[34]), source_color=[f[35], f[36], f[37], f[38]])


def decode_fade(raw):
    """Decode one 200-byte CullingAdvancedLightObject payload. Only EFT's default two-key ease-in-out curve is accepted."""
    require(len(raw) == CAL_BYTES, f"CullingAdvancedLightObject record is {len(raw)} bytes, expected {CAL_BYTES}")
    w = struct.unpack("<50I", raw)
    f = struct.unpack("<50f", raw)
    require(w[3] in (0, 1), "fade enabled word is not 0/1")
    require(w[7] == 0, "fade component carries a name")
    require(w[30] == 2, "fade curve is not a two-key curve")
    key0, key1 = f[31:35], f[38:42]
    require(tuple(key0) == (0.0, 1.0, 0.0, 0.0) and tuple(key1) == (1.0, 0.0, 0.0, 0.0) and w[35] == 0 and w[42] == 0,
            "fade curve is not AnimationCurve.EaseInOut(0, 1, 1, 0)")
    require(w[49] == 0, "fade is controlled by a lamp controller")
    require(all(math.isfinite(x) for x in (f[8], f[28], f[29], f[48])), "fade non-finite value")
    require(f[28] >= 0 and f[29] >= 0, "negative fade distance")
    require(abs(f[8] - f[29]) <= 1e-6, "cull distance differs from the fade end")
    return dict(enabled=bool(w[3]), start=f[28], end=f[29], cull=f[8], max_intensity=f[48])


def effective_intensity(area, fade):
    """The fade component's maximum when it exists and is >= 0, else the AreaLight's own intensity."""
    if fade is not None and fade["max_intensity"] >= 0:
        return fade["max_intensity"]
    return area["intensity"]


def check_row_geometry(area):
    require(area["size"] > 0 and area["length"] > 0 and area["depth"] >= 0, "emitter size/length/depth out of range")
    c, tol = area["clip"], 1e-3
    require(c[0] >= area["length"] * area["size"] - tol and c[1] >= area["size"] - tol and c[2] >= area["depth"] - tol,
            "clip box smaller than the emitter")
    require(0 <= area["angle"] <= 179 and 0 <= area["hardness"] < 1 and 0 <= area["specular_scale"] <= 8, "angle/hardness/specular out of range")
    require(all(0 <= x <= 4 for x in area["color"]), "colour out of range")


# --- hierarchy, transforms and the rules of the sidecars ------------------------------------------------------------------------------------

def qmul(a, b):
    x1, y1, z1, w1 = a
    x2, y2, z2, w2 = b
    return (w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2)


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def compose(chain):
    """chain: root-to-leaf nodes with position/rotation/scale (dicts or sequences). Returns (4x4 world matrix, world rotation quaternion)."""
    def vec(v, keys):
        return [v[k] for k in keys] if isinstance(v, dict) else list(v)
    matrix, rotation = np.eye(4), (0.0, 0.0, 0.0, 1.0)
    for node in chain:
        p, s, q = vec(node["position"], "xyz"), vec(node["scale"], "xyz"), tuple(vec(node["rotation"], "xyzw"))
        t = np.eye(4)
        t[:3, :3] = qmat(q) @ np.diag(s)
        t[:3, 3] = p
        matrix = matrix @ t
        rotation = qmul(rotation, q)
    return matrix, rotation


def under(path, prefix):
    return bool(prefix) and (path == prefix or path.startswith(prefix + "/"))


def group_of(path):
    """A coarse light group for audit: the folder after 'OO', else the first folder under an 'SBG_' root, else the root."""
    parts = path.split("/")
    if "OO" in parts and parts.index("OO") + 1 < len(parts):
        return parts[parts.index("OO") + 1]
    if parts[0].startswith("SBG_") and len(parts) > 1:
        return parts[1]
    return parts[0]


def _walk_paths(node, acc):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "path" and isinstance(value, str):
                acc.add(value)
            _walk_paths(value, acc)
    elif isinstance(node, list):
        for value in node:
            _walk_paths(value, acc)


def pose_node_path(pose):
    return "/".join(x for x in (pose.get("barrier"), pose.get("part"), pose.get("node")) if x)


class Rules:
    """The follow rule and the refused places, read from the tracked sidecars of one map (tools/maps/<stem>.*)."""

    def __init__(self, map_json, doors, modes):
        poses = (doors or {}).get("poses", [])
        self.switch_nodes = sorted({pose_node_path(p) for p in poses if p.get("switch")})
        self.moved_nodes = sorted({pose_node_path(p) for p in poses if not p.get("switch")})
        paths = set()
        _walk_paths(modes or {}, paths)
        self.mode_paths = sorted(p for p in paths if p.strip())
        self.barriers = sorted({b for key in ("opened_barriers", "start_gates", "held_gates") for b in (map_json.get(key) or [])})

    def is_follow(self, path):
        return any(under(path, n) for n in self.switch_nodes) or any(under(path, n) for n in self.mode_paths)

    def refused_place(self, path):
        """The barrier or moved pose node a NON-follow row sits under, or None."""
        for n in list(self.barriers) + list(self.moved_nodes):
            if under(path, n):
                return n
        return None


def drop_negative_rows(map_key, candidates, table=None):
    """Drop every active, negative, non-follow row from the candidates. Returns (kept, dropped count).

    A negative follow row (active or not) and a count different from the map's pin (NEGATIVE_NOT_BUILT, 0 when absent) fail closed.
    """
    expected = (NEGATIVE_NOT_BUILT if table is None else table).get(map_key, 0)
    kept, dropped = [], 0
    for r in candidates:
        if r["area"]["negative"]:
            require(not r["follow"], f"negative light {r['scene']}/{r['path']} is a follow row")
            dropped += 1
        else:
            kept.append(r)
    require(dropped == expected, f"{map_key}: {dropped} negative lights dropped, the pin says {expected}")
    return kept, dropped


def load_rules(map_key):
    stem = map_key.removeprefix("arena_")

    def load(name):
        p = MAPS_DIR / name
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    map_json = load(stem + ".json")
    require(map_json is not None, f"sidecar tools/maps/{stem}.json is missing")
    return Rules(map_json, load(stem + ".doors.json"), load(stem + ".modes.json")), map_json


# --- the accepted package ------------------------------------------------------------------------------------------------------------------

class PackageScene:
    """One scene of an accepted package (scenes/<name>.json): hierarchy path, world position and activity of every object."""

    def __init__(self, name, objects):
        self.name = name
        self.by_id = {o["id"]: o for o in objects}
        self._path, self._world = {}, {}
        self.by_path = {}
        for o in objects:
            self.by_path.setdefault(self.path(o), []).append(o)

    def parent(self, o):
        p = o.get("parent_id")
        return self.by_id.get(p) if p not in (None, "", "0", 0) else None

    def path(self, o):
        got = self._path.get(o["id"])
        if got is None:
            names, c = [], o
            while c is not None and len(names) < 200:
                names.append(c["name"])
                c = self.parent(c)
            got = self._path[o["id"]] = "/".join(reversed(names))
        return got

    def world(self, o):
        got = self._world.get(o["id"])
        if got is None:
            matrix, rotation = compose(self._chain(o))
            got = self._world[o["id"]] = (matrix, rotation)
        return got

    def _chain(self, o):
        chain, c = [], o
        while c is not None and len(chain) < 200:
            chain.append(dict(position=c["local_position"], rotation=c["local_rotation"], scale=c["local_scale"]))
            c = self.parent(c)
        return list(reversed(chain))

    def active(self, o):
        c = o
        for _ in range(200):
            if not c["active"]:
                return False
            c = self.parent(c)
            if c is None:
                return True
        return True

    def has_component(self, o, kind):
        return any(c.get("type") == kind for c in o.get("components", []))


def load_package(package_dir, names):
    scenes = {}
    for name in names:
        path = Path(package_dir) / "scenes" / (name + ".json")
        require(path.is_file(), f"package scene {path} is missing")
        scenes[name] = PackageScene(name, json.loads(path.read_text(encoding="utf-8"))["objects"])
    return scenes


# --- matching ------------------------------------------------------------------------------------------------------------------------------

def signature(row):
    """What makes two Arena rows the same light: the decoded record (no pointers) and the world position."""
    return (tuple(round(v, 3) for v in row["position"]), json.dumps(row["area"], sort_keys=True), json.dumps(row["fade"], sort_keys=True))


def match_rows(rows, scene_order, packages, tolerance=MATCH_TOLERANCE):
    """Match Arena lights to package owners: one-to-one, same-named scene first, then any other scene, by path and world position.

    rows: dicts with scene, path, position, area, fade, in registry order. Returns (matched, twins, missing) where matched is a list of
    (row, package scene name, package object); a row whose only candidates are owned by an earlier identical row of ANOTHER scene is a twin
    (dropped); a row without a candidate is missing. Raises when the data is ambiguous: a candidate set of several objects that is not exactly
    claimed by as many rows, or candidates that are all taken by a different light.
    """
    def candidates(row):
        pos = np.array(row["position"])

        def within(scene_name):
            sc = packages[scene_name]
            out = []
            for o in sc.by_path.get(row["path"], []):
                d = float(np.linalg.norm(sc.world(o)[0][:3, 3] - pos))
                if d <= tolerance:
                    out.append((d, scene_name, o["id"]))
            return out
        own = within(row["scene"]) if row["scene"] in packages else []
        if own:
            return own
        found = []
        for name in scene_order:
            if name != row["scene"] and name in packages:
                found += within(name)
        return found

    cands = [sorted(candidates(r), key=lambda c: (c[0], scene_order.index(c[1]), str(c[2]))) for r in rows]
    sets = [frozenset((c[1], c[2]) for c in cs) for cs in cands]
    contest = {}
    for s in sets:
        if len(s) > 1:
            contest[s] = contest.get(s, 0) + 1
    for s, n in contest.items():
        require(n == len(s), f"ambiguous package match: {len(s)} owners at one position claimed by {n} rows")
    taken, matched, twins, missing = {}, [], 0, []
    for row, cs in zip(rows, cands):
        if not cs:
            missing.append(row)
            continue
        free = [c for c in cs if (c[1], c[2]) not in taken]
        if free:
            _, scene_name, oid = free[0]
            taken[(scene_name, oid)] = row
            matched.append((row, scene_name, packages[scene_name].by_id[oid]))
            continue
        owner = taken[(cs[0][1], cs[0][2])]
        require(owner["scene"] != row["scene"] and signature(owner) == signature(row),
                f"package owner of {row['scene']}/{row['path']} is already taken by a different light")
        twins += 1
    return matched, twins, missing


# --- scanning Arena ------------------------------------------------------------------------------------------------------------------------

def _class_name(pointer):
    try:
        t = pointer.read_typetree()
    except Exception:
        return None
    if not t or t.get("m_Namespace"):
        return None
    return t.get("m_ClassName")


def load_level(source, index):
    source = Path(source)
    level_path = str(source / f"level{index}")
    require(Path(level_path).is_file(), f"Arena level file {level_path} is missing")
    paths = [level_path]
    shared = source / f"sharedassets{index}.assets"
    if shared.is_file():
        paths.append(str(shared))
    paths += [str(source / "globalgamemanagers.assets"), str(source / "resources.assets")]
    env = UnityPy.load(*paths)
    level = env.files.get(level_path)
    if level is None:
        level = next(f for n, f in env.files.items() if os.path.basename(n) == f"level{index}")
    return level


def scan_scene(source, index):
    """{GameObject path id: {'AreaLight': [MonoBehaviour], 'CullingAdvancedLightObject': [MonoBehaviour]}} of one level file."""
    level = load_level(source, index)
    names, found = {}, {}
    for obj in list(level.objects.values()):
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            head = obj.parse_monobehaviour_head()
        except Exception:
            continue
        pointer = head.m_Script
        key = (getattr(pointer, "file_id", 0), getattr(pointer, "path_id", 0))
        if key not in names:
            names[key] = _class_name(pointer) if key[1] else None
        if names[key] in ("AreaLight", "CullingAdvancedLightObject"):
            found.setdefault(head.m_GameObject.path_id, {}).setdefault(names[key], []).append(obj)
    return found


def read_scene_rows(source, scene_name, index):
    """Every GameObject of the scene that carries an AreaLight, decoded; refuses the layouts the design excludes."""
    rows = []
    for go, comps in scan_scene(source, index).items():
        al, cal = comps.get("AreaLight", []), comps.get("CullingAdvancedLightObject", [])
        require(len(al) == 1 and len(cal) <= 1, f"{scene_name}: an object carries {len(al)} AreaLight and {len(cal)} fade components")
        h = hierarchy(al[0], True)
        matrix, rotation = compose(h["transformChain"])
        area = decode_area_light(al[0].get_raw_data())
        fade = decode_fade(cal[0].get_raw_data()) if cal else None
        rows.append(dict(scene=scene_name, index=index, path=h["path"], active=bool(h["activeInHierarchy"]),
                         position=[float(v) for v in matrix[:3, 3]], rotation=[float(v) for v in rotation],
                         lossy_scale=[float(np.linalg.norm(matrix[:3, i])) for i in range(3)], area=area, fade=fade))
    return rows


def check_scene_sets(map_key, package_dir, map_json):
    names = list(SCENES[map_key].values())
    manifest = json.loads((Path(package_dir) / "manifest.json").read_text(encoding="utf-8"))
    require(set(manifest["scenes"]) == set(names), "package scene set differs from SCENES")
    registry = manifest.get("source", {}).get("scene_registry")
    if registry:
        require({r["index"]: r["name"] for r in registry} == SCENES[map_key], "package scene registry differs from SCENES")
    sidecar_names = {n for n in map_json["all_scene_names"] if not n.endswith("_Scripts")}
    require(sidecar_names == set(names), "sidecar all_scene_names differ from SCENES")
    return names


def export_map(source, map_key, package_root=DEFAULT_PACKAGE_ROOT):
    source = Path(source)
    require(map_key in SCENES, f"{map_key} is not a map with area lights" if map_key not in NO_AREA_LIGHTS else
            f"{map_key} has no area lights (0 AreaLight in every imported scene): nothing to export")
    require((source / "globalgamemanagers.assets").is_file(), f"{source} is not an Arena data folder")
    package_dir = Path(package_root) / PACKAGES[map_key]
    require(package_dir.is_dir(), f"package {package_dir} is missing")
    rules, map_json = load_rules(map_key)
    names = check_scene_sets(map_key, package_dir, map_json)
    packages = load_package(package_dir, names)

    # 1. read every imported scene of Arena; the Scripts scene must hold no light
    scripts = scan_scene(source, SCRIPTS_SCENES[map_key])
    require(not scripts, "the Scripts scene carries area-light components")
    arena = []
    for index, name in SCENES[map_key].items():
        arena += read_scene_rows(source, name, index)
    census = dict(source_area_lights=len(arena), source_active=sum(1 for r in arena if r["active"]))

    # 2. which rows are candidates: active in Arena, or follow rows (any activity)
    for r in arena:
        r["follow"] = rules.is_follow(r["path"])
    candidates = [r for r in arena if r["active"] or r["follow"]]
    for r in candidates:
        if not r["follow"]:
            place = rules.refused_place(r["path"])
            require(place is None, f"light {r['scene']}/{r['path']} sits under {place}, which the port moves or opens")

    # 2b. negative lights are never built (NEGATIVE_NOT_BUILT)
    candidates, not_built = drop_negative_rows(map_key, candidates)

    # 3. match them to the package owners
    matched, twins, missing = match_rows(candidates, names, packages)
    allowed = MISSING_IN_PACKAGE_PREFIX.get(map_key)
    for r in missing:
        require(r["active"] and not r["follow"] and allowed and r["path"].startswith(allowed),
                f"no package owner for {r['scene']}/{r['path']}")
    census.update(twins=twins, missing_in_package=len(missing))

    # 4. build the rows
    rows = []
    for r, pkg_scene, owner in matched:
        sc = packages[pkg_scene]
        require(sc.has_component(owner, "MeshRenderer"), f"package owner {pkg_scene}/{sc.path(owner)} has no MeshRenderer")
        if r["active"]:
            require(sc.active(owner), f"light {pkg_scene}/{sc.path(owner)} is active in Arena but its package owner is not")
        if r["follow"]:
            require(sc.path(owner) == r["path"], f"follow row {r['path']} resolves to another package path")
        _, q = sc.world(owner)
        require(abs(sum(a * b for a, b in zip(q, r["rotation"]))) >= ROTATION_DOT_MIN, f"rotation of {r['path']} differs from the package")
        area, fade = r["area"], r["fade"]
        require(area["enabled"] and (fade is None or fade["enabled"]), f"light {r['path']} has a disabled component")
        check_row_geometry(area)
        eff = effective_intensity(area, fade)
        rows.append(dict(
            scene=pkg_scene, path=sc.path(owner), position=[rnd(v, 4) for v in r["position"]],
            rotation=[rnd(v, 6) for v in r["rotation"]], lossy_scale=[rnd(v, 4) for v in r["lossy_scale"]],
            active_in_hierarchy=bool(r["active"]), follow=bool(r["follow"]), intensity=f32(eff), area_intensity=f32(area["intensity"]),
            size=f32(area["size"]), length=f32(area["length"]), depth=f32(area["depth"]), clip=[f32(v) for v in area["clip"]],
            angle=f32(area["angle"]), hardness=f32(area["hardness"]), specular_scale=f32(area["specular_scale"]),
            color=[f32(v) for v in area["color"]], ambient=area["ambient"], negative=area["negative"], specular=area["specular"],
            render_source=area["render_source"], flag34=area["flag34"],
            fade=None if fade is None else dict(start=f32(fade["start"]), end=f32(fade["end"]), cull=f32(fade["cull"])),
            group=group_of(sc.path(owner))))
    order = {n: i for i, n in enumerate(names)}
    rows.sort(key=lambda x: (order[x["scene"]], x["path"], tuple(x["position"])))
    counter = {}
    ordered = []
    for x in rows:
        key = (x["scene"], x["path"])
        n = counter[key] = counter.get(key, -1) + 1
        ordered.append({"id": f"{x['scene']}|{x['path']}|{n}", **x})
    census.update(package_rows=len(ordered), follow_rows=sum(1 for x in ordered if x["follow"]),
                  dead_fade_rows=sum(1 for x in ordered if x["fade"] and x["fade"]["end"] <= x["fade"]["start"]),
                  no_fade_rows=sum(1 for x in ordered if x["fade"] is None),
                  render_source_true=sum(1 for x in ordered if x["render_source"]))
    census = {k: census[k] for k in CENSUS_KEYS}
    require(census == EXPECTED_CENSUS[map_key], f"source/package census drift: {census} != {EXPECTED_CENSUS[map_key]}")
    d = dict(schema_version=SCHEMA_VERSION, map_key=map_key, generator=GENERATOR, census=census, scenes=names, lights=ordered)
    validate_arealights(d, map_key)
    d = NotBuiltResult(d)
    d.not_built = not_built
    return d


class NotBuiltResult(dict):
    """The exported graph; `not_built` is the number of negative rows left out, for the summary line only (never part of the file)."""
    not_built = 0


# --- the file ------------------------------------------------------------------------------------------------------------------------------

def _compact(value):
    return json.dumps(value, separators=(", ", ": "), allow_nan=False)


def render(d):
    """The file text: fixed key order, one row per line, no timestamps; the same input always gives the same bytes."""
    head = [f' "schema_version": {d["schema_version"]}', f' "map_key": {_compact(d["map_key"])}', f' "generator": {_compact(d["generator"])}',
            f' "census": {_compact(d["census"])}', f' "scenes": {_compact(d["scenes"])}']
    lights = ",\n".join("  " + _compact(row) for row in d["lights"])
    return "{\n" + ",\n".join(head) + ',\n "lights": [\n' + lights + "\n ]\n}\n"


def write_file(d, output):
    payload = render(d).encode("utf-8")
    require(len(payload) <= MAX_FILE_BYTES, f"file is {len(payload)} bytes, the limit is {MAX_FILE_BYTES}")
    require(json.loads(payload.decode("utf-8")) == d, "rendered file does not read back")
    output.mkdir(parents=True, exist_ok=True)
    tmp = output / "arealights.json.tmp"
    tmp.write_bytes(payload)
    tmp.replace(output / "arealights.json")
    return len(payload)


# --- the schema ----------------------------------------------------------------------------------------------------------------------------

ROW_FIELDS = ("id", "scene", "path", "position", "rotation", "lossy_scale", "active_in_hierarchy", "follow", "intensity", "area_intensity",
              "size", "length", "depth", "clip", "angle", "hardness", "specular_scale", "color", "ambient", "negative", "specular",
              "render_source", "flag34", "fade", "group")


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _vector(x, n):
    return isinstance(x, list) and len(x) == n and all(_number(v) for v in x)


def validate_arealights(d, map_key):
    """The schema rules of the file (design section 1); the client model applies the same ones. Unknown extra fields are ignored."""
    require(isinstance(d, dict) and d.get("schema_version") == SCHEMA_VERSION, "unknown schema version")
    require(d.get("map_key") == map_key and map_key in SCENES, "map key mismatch")
    require(finite(d), "non-finite number")
    census = d.get("census")
    require(isinstance(census, dict) and all(isinstance(census.get(k), int) and not isinstance(census.get(k), bool) for k in CENSUS_KEYS),
            "census counters missing")
    require(isinstance(d.get("scenes"), list) and all(isinstance(s, str) for s in d["scenes"]), "scene list missing")
    lights = d.get("lights")
    require(isinstance(lights, list) and 0 < len(lights) <= MAX_ROWS, "empty or oversized light list")
    require(len({x.get("id") for x in lights if isinstance(x, dict)}) == len(lights), "duplicate row ids")
    for x in lights:
        require(isinstance(x, dict) and all(k in x for k in ROW_FIELDS), "row field missing")
        require(all(isinstance(x[k], str) and x[k] for k in ("id", "scene", "path")) and isinstance(x["group"], str), "row text field")
        require(_vector(x["position"], 3) and _vector(x["lossy_scale"], 3) and _vector(x["clip"], 3), "row vector")
        require(_vector(x["rotation"], 4) and abs(sum(v * v for v in x["rotation"]) - 1) < 1e-3, "row rotation is not a unit quaternion")
        for k in ("active_in_hierarchy", "follow", "ambient", "negative", "specular", "render_source"):
            require(isinstance(x[k], bool), f"row flag {k} is not a boolean")
        require(x["negative"] is False, f"row {x['id']} is a negative light, which the port never builds")
        for k in ("intensity", "area_intensity", "size", "length", "depth", "angle", "hardness", "specular_scale"):
            require(_number(x[k]), f"row number {k}")
        require(0 <= x["intensity"] <= 100 and 0 <= x["area_intensity"] <= 100, "intensity out of range")
        require(x["size"] > 0 and x["length"] > 0 and x["depth"] >= 0, "size/length/depth out of range")
        require(0 <= x["angle"] <= 179, "angle out of range")
        require(0 <= x["hardness"] < 1, "hardness out of range")
        require(0 <= x["specular_scale"] <= 8, "specular scale out of range")
        require(_vector(x["color"], 4) and all(0 <= v <= 4 for v in x["color"]), "colour out of range")
        require(x["flag34"] in (0, 1) and not isinstance(x["flag34"], bool), "flag34 is not 0/1")
        fade = x["fade"]
        if fade is not None:
            require(isinstance(fade, dict) and all(_number(fade.get(k)) and fade[k] >= 0 for k in ("start", "end", "cull")), "fade values")
            require(abs(fade["cull"] - fade["end"]) <= 1e-3, "fade cull distance differs from the end")
    require(census["package_rows"] == len(lights) and census["follow_rows"] == sum(1 for x in lights if x["follow"]), "census does not match the rows")
    require(census["dead_fade_rows"] == sum(1 for x in lights if x["fade"] and x["fade"]["end"] <= x["fade"]["start"]), "dead row count")
    require(census["no_fade_rows"] == sum(1 for x in lights if x["fade"] is None), "no-fade row count")
    require(census["render_source_true"] == sum(1 for x in lights if x["render_source"]), "render-source row count")


# --- command line --------------------------------------------------------------------------------------------------------------------------

def summary_line(d):
    c = d["census"]
    eff = sum(x["intensity"] for x in d["lights"])
    return (f"AREALIGHTS VERIFIED: {d['map_key']}: rows={c['package_rows']} follow={c['follow_rows']} twins={c['twins']} "
            f"missing={c['missing_in_package']} dead={c['dead_fade_rows']} nofade={c['no_fade_rows']} renderSource={c['render_source_true']} "
            f"source={c['source_active']}/{c['source_area_lights']} notBuilt={getattr(d, 'not_built', 0)} intensitySum={eff:.2f}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--source", type=Path, default=SOURCE, help="Arena's EscapeFromTarkovArena_Data folder")
    parser.add_argument("--package-root", type=Path, default=DEFAULT_PACKAGE_ROOT, help="folder holding the accepted packages (work/extract)")
    parser.add_argument("--map", dest="map_key", required=True, choices=["all", *SCENES, *NO_AREA_LIGHTS])
    parser.add_argument("--output", type=Path, required=True,
                        help="one map: the folder that receives arealights.json; --map all: the root, one <map_key> folder per map")
    args = parser.parse_args(argv)
    source, output = args.source.resolve(), args.output.resolve()
    try:
        require(source != output and source not in output.parents, "output must not be in the source installation")
        if args.map_key in NO_AREA_LIGHTS:
            raise ValueError(f"AreaLights: {args.map_key} has no area lights (0 AreaLight in every imported scene): nothing to export")
        keys = list(SCENES) if args.map_key == "all" else [args.map_key]
        for key in keys:
            d = export_map(source, key, args.package_root)
            size = write_file(d, output / key if args.map_key == "all" else output)
            print(summary_line(d) + f" bytes={size}")
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
