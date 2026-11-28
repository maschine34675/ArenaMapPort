"""Source-backed ballistic material components for explicitly opted-in maps.

Original preset names establish material identity; source enum integers and preset
indices are never treated as target IDs. No source values or assets are embedded.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import math
from pathlib import Path
import re
import struct

from common_ids import HardExtractError

SCRIPT_NAME = "EFT.Ballistics.BallisticCollider"
VALUE_FIELDS = ("penetration_level", "penetration_chance", "ricochet_chance",
                "fragmentation_chance", "trajectory_deviation_chance", "trajectory_deviation")
PHYSICS_TYPES = frozenset(("MeshCollider", "BoxCollider", "SphereCollider", "CapsuleCollider"))
# Public target API symbols, deliberately without numeric enum values. Unity
# additionally verifies each resolved name/value against its actual game assembly.
MATERIAL_NAMES = frozenset("None Asphalt Body Cardboard Chainfence Concrete Fabric GarbageMetal "
                          "GarbagePaper GenericSoft Glass GlassShattered Grate GrassHigh GrassLow "
                          "Gravel MetalThin MetalThick Mud Pebbles Plastic Stone Soil SoilForest "
                          "Tile Water WaterPuddle WoodThin WoodThick Tyre Rubber GenericHard "
                          "BodyArmor Swamp Helmet GlassVisor HelmetRicochet MetalNoDecal Snow".split())


# Arena components whose named preset and surface material disagree, reviewed one pair at a time: the component
# is imported exactly as authored (EFT keeps TypeOfMaterial and Preset as two fields, so Arena itself ran it that
# way, and the validator's independent decoding expects the same two values). Bowl, 2026-10-18: the two
# 'Guardian_Tower_Fance_BALLISTIC_MetalThin' colliders of Arena_Bowl (level41) carry the preset Chainfence over the
# material MetalThin. Iceberg, 2026-10-30: the eight 'concrete' children of the cement bags
# (SBG_Arena_Sanatorium_Main/OO/OUTDOOR/bag_cement_block .. (7)/concrete, level256) carry the preset Gravel over the
# material Concrete. Autoservice, 2026-11-08: the six 'rabble' children of the 'balistic_col' of the 'logan_wheel' props
# (SBG_Arena_AutoService/OO/Props/.../logan_wheel (N)/balistic_col/rabble, level62, layer 12, one shared mesh) carry the preset
# Pebbles over the material Rubber. Any other pair still fails the extraction closed ("preset/material disagreement").
REVIEWED_PRESET_MATERIAL_PAIRS = frozenset({("Chainfence", "MetalThin"), ("Gravel", "Concrete"), ("Pebbles", "Rubber")})

# Yard, 2026-11-20 (Arena 0.6.2.0.48473), two reviewed rules that are pinned by SCENE NAME and HIERARCHY PATH of the owner,
# never by an id (object ids rehash per Arena build) and never globally: no other owner of any map is affected.
#
# (1) Four colliders carry the preset Glass over the material MetalThin: the 'Decor_metal_02_A_BALLISTIC_metalthin'
# MeshColliders (layer 30, enabled, not triggers, hit role 0/0, surface sound 0) of the four 'Decor_metal_02_A' parts of the
# gondola 'DOORS/Construction_Cradle_02/Construction_Cradle_02_A' in Arena_Yard_TeamFight_DesignStuff (level317). Their names say
# metal and the payload material is MetalThin; the preset is a slip of Arena's authors. They import as authored (EFT keeps
# TypeOfMaterial and Preset as two fields), like Bowl's Chainfence/MetalThin pair, but only on these four owners: the pair is
# deliberately NOT in REVIEWED_PRESET_MATERIAL_PAIRS, so a released map still refuses Glass over MetalThin.
_CRADLE = "DOORS/Construction_Cradle_02/Construction_Cradle_02_A/Construction_Cradle_02 Group/"
REVIEWED_OWNER_PAIRS = {
    ("Arena_Yard_TeamFight_DesignStuff",
     _CRADLE + name + "/Decor_metal_02_A_BALLISTIC_metalthin"): frozenset({("Glass", "MetalThin")})
    for name in ("Decor_metal_02_A", "Decor_metal_02_A (1)", "Decor_metal_02_A (2)", "Decor_metal_02_A (3)")}

# (2) Three BallisticCollider owners have no physical collider at all: they are the render-only LOD0 child meshes
# (MeshFilter + MeshRenderer, layer 12) 'Pipe_broken_LOD0' (Arena_Yard, level72) and the two 'video_player_LOD0' of the
# 'Home_theater (2)' / 'Home_theater (3)' props (Arena_Yard_TeamFight, level310). A BallisticCollider only labels the hits of
# a collider on its own object, so without one it does nothing; the plain augmenter refuses it ("owner physics or state
# differ") and the package validator requires an imported collider under every component. These three are left out of the
# package on purpose (the same decision as Air Pit's four video_player_LOD0 in level38, which scene_select.ScopedFile records as
# 'ballistic orphans'), and the validator pins the same three paths. Any other physics-less owner still fails closed.
REVIEWED_PHYSICS_LESS_OWNERS = frozenset({
    ("Arena_Yard", "SBG_Arena_Yard/OO/FRONT/Pipe_broken/Pipe_broken_LOD0"),
    ("Arena_Yard_TeamFight", "SBG_Arena_Yard_TeamFight/OO/Props_Flat/Home_theater (2)/Video_player/video_player_LOD0"),
    ("Arena_Yard_TeamFight", "SBG_Arena_Yard_TeamFight/OO/Props_Flat/Home_theater (3)/Video_player/video_player_LOD0")})

# Railway Station (Arena_Train family), 2026-11-28 (Arena 0.6.2.0.48473), two reviewed rules, again pinned by SCENE NAME and HIERARCHY PATH of the
# owner and never globally (the reviewed 18 + 8 rows of docs/progress/railwaystation-release.md, Phase A item 3).
#
# (1) Eighteen BallisticCollider owners carry a preset that disagrees with the payload material (every one: layer 12, enabled MeshCollider,
# hit role 0/0, surface sound 0). In each case the owner NAME carries the Arena naming convention '<prop>_BALLISTIC_<material>' and agrees with
# the PAYLOAD material, not with the preset: the convention's suffix equals the payload material for 2,637 of the 2,676 suffixed components of
# the six scenes (the 39 others are misspellings and synonyms such as 'carboard', 'wood', 'wood_thin' and a few real name/material mismatches whose preset equals the material, so they never fail; none of them is one of these 18), so the
# preset is the odd field (inferred: an authors' slip like Yard's cradle panels, Bowl's fence and Autoservice's wheels; no source says why). Every
# instance of each prop carries the same pair (the slip sits in the prefab), so there is no healthy sibling to compare with. They import as authored
# (EFT keeps TypeOfMaterial and Preset as two fields); the four pairs are deliberately NOT in REVIEWED_PRESET_MATERIAL_PAIRS:
#   MetalThin over Glass  x10  Train_ceiling_light_01_BALLISTIC_glass, four under SOO/Enterance (no suffix, (1), (2), (3)) and six under OO/Enterance ((7)..(12))
#   WoodThin over Concrete x5  Train_cabinet_BALLISTIC_concrete under SOO/Enterance (no suffix, (1)..(4))
#   WoodThick over Plastic x2  wine_store_table_01_BALLISTIC_plastic and wine_store_table_02_BALLISTIC_plastic (Arena_Train_TeamFight)
#   MetalThick over WoodThick x1  Stand_Table_Modern_01_BALLISTIC_woodthick (Arena_Train_TeamFight)
_TRAIN_MAIN = "SBG_Arena_Train_Main/"
_TRAIN_FIGHT = "SBG_Arena_Train_TeamFight/"
REVIEWED_OWNER_PAIRS.update({
    ("Arena_Train", _TRAIN_MAIN + folder + "/Enterance/Train_ceiling_light_01" + number + "/Train_ceiling_light_01_BALLISTIC_glass"):
        frozenset({("MetalThin", "Glass")})
    for folder, numbers in (("SOO", ("", " (1)", " (2)", " (3)")), ("OO", tuple(f" ({n})" for n in range(7, 13))))
    for number in numbers})
REVIEWED_OWNER_PAIRS.update({
    ("Arena_Train", _TRAIN_MAIN + "SOO/Enterance/Train_cabinet" + number + "/Train_cabinet_BALLISTIC_concrete"):
        frozenset({("WoodThin", "Concrete")})
    for number in ("", " (1)", " (2)", " (3)", " (4)")})
REVIEWED_OWNER_PAIRS.update({
    ("Arena_Train_TeamFight", _TRAIN_FIGHT + "OO/WAITING_LOUNGE_OO/wine_store_table_01/wine_store_table_01_BALLISTIC_plastic"):
        frozenset({("WoodThick", "Plastic")}),
    ("Arena_Train_TeamFight", _TRAIN_FIGHT + "SOO/wine_store_table_02 Group/wine_store_table_02/wine_store_table_02_BALLISTIC_plastic"):
        frozenset({("WoodThick", "Plastic")}),
    ("Arena_Train_TeamFight", _TRAIN_FIGHT + "SOO/mall_StorageCamera_2 (2) Group/Stand_Table_Modern_01/Stand_Table_Modern_01_BALLISTIC_woodthick"):
        frozenset({("MetalThick", "WoodThick")})})

# (2) Eight BallisticCollider owners have no physical collider at all: the render-only LOD0 child meshes 'Pipe_fixed_LOD0' (MeshFilter +
# MeshRenderer, layer 12, active; preset and material both MetalThin) of the eight 'Pipe_fixed' props ('Pipe_fixed', (1) to (4), (6) to (8); there
# is no (5)) under SBG_Arena_Train_Main/OO/UNDERGROUND_CROSSING_OO/PROPS/SET_DRESS in Arena_Train (level161). The same reasoning as Yard's
# Pipe_broken_LOD0: the component only labels the hits of a collider on its own object, so it does nothing there; the owners are left out of the
# package on purpose and tools/validate/validate_native_features.py pins the same eight paths independently. Any other physics-less owner fails closed.
REVIEWED_PHYSICS_LESS_OWNERS = REVIEWED_PHYSICS_LESS_OWNERS | frozenset(
    ("Arena_Train", _TRAIN_MAIN + "OO/UNDERGROUND_CROSSING_OO/PROPS/SET_DRESS/Pipe_fixed" + number + "/Pipe_fixed_LOD0")
    for number in ("", " (1)", " (2)", " (3)", " (4)", " (6)", " (7)", " (8)"))


def owner_path(by_id, owner_id):
    """Slash-joined hierarchy path of a scene-JSON object (names from the root down), or None when it is unknown."""
    names, seen, current = [], set(), by_id.get(owner_id)
    while current is not None and current["id"] not in seen:
        seen.add(current["id"])
        names.append(current["name"])
        current = by_id.get(current.get("parent_id"))
    return "/".join(reversed(names)) if names else None


def reviewed_hit_role(hit, net, material):
    """The original hit role / network id pairs that import as a plain material component.

    0/0 is an ordinary collider. 2 (EHitType.Window) with a stale network id on Glass is window glass, whose
    breaker is not imported. 1 (EHitType.Lamp) with network id 0 on Glass is lamp glass (Iceberg, 2026-10-30: the
    eight head/tail light colliders of Ford_Focus_closed_off and Kamaz_4310_police_off (3) in level256 and the three
    Lamp_Industrial_01_BALLISTIC_glass in level258); EFT sets that role at runtime only when a LampController
    registers the collider (Turnable.RegisterForNetwork), and the role only labels the network shot packet, so the
    import writes Default/0 for every case. Anything else fails closed.
    """
    return ((hit == 0 and net == 0) or (hit == 2 and material == "Glass" and net > 0) or
            (hit == 1 and material == "Glass" and net == 0))


def _require(condition, message):
    if not condition:
        raise HardExtractError("Ballistics: " + message)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _values_valid(values):
    _require(len(values) == 6 and all(type(v) in (int, float) and math.isfinite(v) for v in values),
             "invalid six-value payload")
    _require(0 <= values[0] <= 3.4028234663852886e38 and all(0 <= v <= 1 for v in values[1:]),
             "ballistic value outside domain")


def script_name(reader):
    """Read only Unity's stable MonoBehaviour header; reject broken non-null references."""
    try:
        script = reader.parse_monobehaviour_head().m_Script
        if script is None or script.path_id == 0:
            return None
        tree = script.read_typetree()
        name, namespace = tree["m_ClassName"], tree.get("m_Namespace", "")
        _require(isinstance(name, str) and isinstance(namespace, str), "invalid MonoScript class/namespace")
        # Unity resources contain stripped, unrelated MonoScripts with empty
        # class names. They cannot identify a ballistic component or settings.
        if not name:
            return None
        return namespace + "." + name if namespace else name
    except HardExtractError:
        raise
    except Exception as error:
        raise HardExtractError(f"Ballistics: cannot resolve MonoScript for {reader.path_id}: {error}") from error


def parse_preset_table(raw):
    """Locate the unique named ColliderPresets table in EFTHardSettings bytes.

Only the proven empty scale-curve representation is supported. A future scale-
dependent preset aborts extraction instead of guessing a Keyframe layout.
"""
    candidates = []
    for match in re.finditer(re.escape(struct.pack("<i", 4) + b"None"), raw):
        start = match.start() - 4
        if start < 0 or start % 4:
            continue
        count = struct.unpack_from("<i", raw, start)[0]
        if not 1 <= count <= 256:
            continue
        pos, presets = start + 4, []
        try:
            for index in range(count):
                length = struct.unpack_from("<i", raw, pos)[0]
                pos += 4
                _require(1 <= length <= 100, "invalid preset name length")
                name = raw[pos:pos + length].decode("ascii")
                _require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name), "invalid preset name")
                pos = (pos + length + 3) & ~3
                material, value_count = struct.unpack_from("<ii", raw, pos)
                pos += 8
                _require(material >= 0 and value_count == 6, "invalid preset material/value count")
                values = struct.unpack_from("<6f", raw, pos)
                pos += 24
                _values_valid(values)
                depend_on_scale, key_count = struct.unpack_from("<ii", raw, pos)
                pos += 8
                _require(depend_on_scale == 0 and key_count == 0, "scale-aware presets require an adapter")
                curve_tail = struct.unpack_from("<iii", raw, pos)
                pos += 12
                _require(curve_tail == (2, 2, 4), "unknown empty scale curve")
                presets.append({"index": index, "name": name, "material_id": material,
                                "values": dict(zip(VALUE_FIELDS, values)), "depend_on_scale": False})
            names = {p["name"] for p in presets}
            _require(len(names) == count, "duplicate preset names")
            _require({"None", "MetalThin", "WoodThin", "Concrete", "Glass"} <= names,
                     "named ballistic anchor presets missing")
            candidates.append({"offset": start, "byte_length": pos - start,
                               "sha256": _sha(raw[start:pos]), "presets": presets})
        except (HardExtractError, UnicodeDecodeError, struct.error):
            continue
    _require(len(candidates) == 1, f"expected one supported preset table; found {len(candidates)}")
    return candidates[0]


def _read_presets(data_root):
    import UnityPy
    root = Path(data_root)
    path = root / "resources.assets"
    env = UnityPy.load(str(path), str(root / "globalgamemanagers.assets"))
    source_file = env.files.get(str(path))
    _require(source_file is not None, f"resources.assets unavailable: {root}")
    matches = [reader for reader in source_file.objects.values()
               if reader.type.name == "MonoBehaviour" and script_name(reader) == "EFTHardSettings"]
    _require(len(matches) == 1, "expected exactly one EFTHardSettings resource")
    reader = matches[0]
    raw = reader.get_raw_data()
    result = parse_preset_table(raw)
    result.update({"file": "resources.assets", "component_id": str(reader.path_id),
                   "object_sha256": _sha(raw)})
    return result


def _bindings(contract):
    _require(isinstance(contract, dict) and type(contract.get("schema_version")) is int and
             contract["schema_version"] == 1, "unsupported contract")
    maps = []
    for key in ("source_presets", "target_presets"):
        table = contract.get(key)
        _require(isinstance(table, dict), "missing source/target preset table")
        rows = table.get("presets")
        _require(isinstance(rows, list) and 1 <= len(rows) <= 256, "invalid preset rows")
        names, materials = {}, {}
        for index, row in enumerate(rows):
            _require(isinstance(row, dict), "invalid preset row")
            _require(type(row.get("index")) is int and row["index"] == index and
                     isinstance(row.get("name"), str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", row["name"]) and
                     row["name"] not in names, "invalid/duplicate preset index or name")
            _require(type(row.get("material_id")) is int and 0 <= row["material_id"] <= 2147483647,
                     "invalid preset material ID")
            _require(isinstance(row.get("values"), dict) and set(row["values"]) == set(VALUE_FIELDS),
                     "unexpected preset value fields")
            _values_valid([row["values"][f] for f in VALUE_FIELDS])
            _require(row.get("depend_on_scale") is False, "scale-aware contract is unsupported")
            names[row["name"]] = row
            if row["name"] in MATERIAL_NAMES:
                _require(row["material_id"] not in materials, "ambiguous canonical material identity")
                materials[row["material_id"]] = row["name"]
        _require(all(row["material_id"] in materials for row in rows), "unknown source/target material symbol")
        maps.append((names, materials))
    source, target = maps
    _require(set(source[0]) <= set(target[0]), "target is missing a named source preset")
    for name, row in source[0].items():
        _require(source[1][row["material_id"]] == target[1][target[0][name]["material_id"]],
                 f"named preset changed material identity: {name}")
    return source, target


def load_contract(source_root, target_root):
    """Read original/installed preset tables once. Result is JSON-serializable provenance."""
    result = {"schema_version": 1, "source_presets": _read_presets(source_root),
              "target_presets": _read_presets(target_root)}
    _bindings(result)
    return result


def decode_payload(raw):
    """Decode the validated Arena v1 body; never silently tolerate trailing bytes."""
    _require(len(raw) >= 32, "truncated MonoBehaviour header")
    owner_file, owner_id = struct.unpack_from("<iq", raw, 0)
    _require(owner_file == 0 and owner_id > 0, "owner must be a scene-local GameObject")
    enabled = raw[12]
    _require(enabled in (0, 1) and raw[13:16] == b"\0\0\0", "invalid enabled field/padding")
    _, script_id = struct.unpack_from("<iq", raw, 16)
    _require(script_id != 0, "null ballistic script")
    name_length = struct.unpack_from("<i", raw, 28)[0]
    _require(0 <= name_length <= len(raw) - 32, "invalid MonoBehaviour name length")
    body = (32 + name_length + 3) & ~3
    _require(len(raw) - body == 44, "unknown BallisticCollider payload layout")
    surface, preset, net, hit, material = struct.unpack_from("<5i", raw, body)
    values = struct.unpack_from("<6f", raw, body + 20)
    _values_valid(values)
    return {"owner_id": owner_id, "enabled": bool(enabled), "surface": surface,
            "preset": preset, "net": net, "hit": hit, "material": material,
            "values": dict(zip(VALUE_FIELDS, values))}


def _component(reader, source_file_name, contract, bindings, owner_pairs=None):
    raw = reader.get_raw_data()
    decoded = decode_payload(raw)
    source, target = bindings
    _require(decoded["material"] in source[1], "unmapped source material")
    material = source[1][decoded["material"]]
    _require(material in target[0], "missing canonical target material")
    index = decoded["preset"]
    rows = contract["source_presets"]["presets"]
    _require(index == -900 or 0 <= index < len(rows), "unmapped source preset index")
    preset = rows[index] if index != -900 else None
    allowed = REVIEWED_PRESET_MATERIAL_PAIRS | (owner_pairs(str(decoded["owner_id"])) if owner_pairs else frozenset())
    _require(preset is None or preset["material_id"] == decoded["material"] or
             (preset["name"], material) in allowed, "preset/material disagreement")
    _require(reviewed_hit_role(decoded["hit"], decoded["net"], material), "unreviewed hit role/network identity")
    _require(decoded["surface"] == 0 or (decoded["surface"] == 12 and material == "WoodThick"),
             "unreviewed surface sound encoding")
    return {"type": "BallisticCollider", "schema_version": 1, "enabled": decoded["enabled"],
            "material": material, "target_material_id": target[0][material]["material_id"],
            "preset_name": preset["name"] if preset else None,
            "target_preset_id": target[0][preset["name"]]["index"] if preset else -900,
            "values": decoded["values"],
            "source": {"file": source_file_name, "component_id": str(reader.path_id),
                       "object_id": str(decoded["owner_id"]), "raw_sha256": _sha(raw),
                       "preset_id": index, "material_id": decoded["material"],
                       "surface_sound_id": decoded["surface"], "hit_type_id": decoded["hit"],
                       "net_id": decoded["net"]}}


def augment_scene(scene_json, source_file, contract):
    """Append exact native material components atomically; identical reruns add zero.

Caller explicitly opts a scene into this feature after the normal extractor has
created its hierarchy/physics. Unrelated objects and their original state are untouched.
"""
    bindings = _bindings(contract)
    objects = scene_json["objects"]
    by_id = {o["id"]: o for o in objects}
    _require(len(by_id) == len(objects), "duplicate scene object IDs")
    pending, source_owners = [], set()
    scene_name = scene_json.get("scene_name")
    basename = Path(source_file.name).name

    def owner_pairs(owner_id):
        return REVIEWED_OWNER_PAIRS.get((scene_name, owner_path(by_id, owner_id)), frozenset())

    for reader in source_file.objects.values():
        if reader.type.name != "MonoBehaviour" or script_name(reader) != SCRIPT_NAME:
            continue
        component = _component(reader, basename, contract, bindings, owner_pairs)
        owner_id = component["source"]["object_id"]
        _require(owner_id in by_id and owner_id not in source_owners, "missing or duplicate ballistic owner")
        source_owners.add(owner_id)
        owner = by_id[owner_id]
        original = source_file.objects[int(owner_id)].read_typetree()
        _require(type(owner.get("active")) is bool and owner["active"] == bool(original["m_IsActive"]),
                 "source owner activation changed")
        linked = [p["component"]["m_PathID"] for p in original["m_Component"]]
        _require(reader.path_id in linked, "ballistic component is not linked by its owner")
        physics = []
        for component_id in linked:
            source_component = source_file.objects[component_id]
            if source_component.type.name in PHYSICS_TYPES:
                tree = source_component.read_typetree()
                physics.append((source_component.type.name, bool(tree.get("m_Enabled", 1)), bool(tree.get("m_IsTrigger", 0))))
        imported = [(c["type"], c.get("enabled", True), c.get("is_trigger", False))
                    for c in owner["components"] if c["type"] in PHYSICS_TYPES]
        if not physics and not imported and (scene_name, owner_path(by_id, owner_id)) in REVIEWED_PHYSICS_LESS_OWNERS:
            continue  # reviewed rule (2): an inert component on a render-only mesh is not imported
        _require(all(type(enabled) is bool and type(trigger) is bool for _, enabled, trigger in imported) and
                 physics and Counter(physics) == Counter(imported), "source/imported owner physics or state differ")
        existing = [c for c in owner["components"] if c["type"] == "BallisticCollider"]
        _require(not existing or existing == [component], "conflicting existing ballistic component")
        if not existing:
            pending.append((owner, component))
    for owner in objects:
        _require(owner["id"] in source_owners or not any(c["type"] == "BallisticCollider" for c in owner["components"]),
                 "ballistic component has no source counterpart")
    for owner, component in pending:
        owner["components"].append(component)
    return len(pending)
