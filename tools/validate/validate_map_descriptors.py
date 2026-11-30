#!/usr/bin/env python3
"""Cross-checks the three hand-maintained copies of each map's identity/display fields against
each other, so a future edit to only one of them is caught instead of silently drifting:

  1. tools/maps/<key>.json                                        (Python/Editor-shared source)
  2. ArenaMapPort.Shared/ArenaMapDescriptor.cs's ArenaMapRegistry.<Name>  (C# runtime descriptor)
  3. UnityProject/Assets/ArenaMapPort/Editor/Common/ArenaPaths.cs's EquatorDefault()  (C# Editor
     fallback used when -mapDescriptor is omitted -- Equator only, there is no Bay5 equivalent by
     design: an un-parameterized Editor invocation must always mean Equator)

Equator's own ArenaMapRegistry.Equator entry sources most fields directly off
ArenaEquatorLocation.cs's consts (see that class's own doc comment) rather than repeating them as
literals, so byte-for-byte drift on THOSE fields is already structurally impossible and is instead
covered by ArenaMapPort.Server.Tests/MapDescriptorConsistencyTests.cs. This script's job is the
fields nothing else cross-checks: the ones ArenaMapRegistry.cs writes as its own literals
(InfiltrationName/LocaleName/LocaleDescription/IconX/IconY/DbBaseJsonPath for both maps, plus every
field of Bay5's entry, which has no ArenaEquatorLocation.cs-style C# source of truth to delegate
to), and tools/maps/*.json / ArenaPaths.cs's EquatorDefault() against all of it.

This is a regex-based extractor, not a real C# parser -- it understands exactly the named-argument
`new ArenaMapDescriptor(Field: value, ...)` call-site shape both registry entries use today. If a
future edit reformats that call site into something this script's split_top_level_args() can't
parse, IT WILL SAY SO (a parse failure is a hard error here, never a silent skip) rather than
report a false pass.

Exit code 0 + "OK" summary on success. Exit code 1 with a specific, actionable per-field message on
any mismatch or parse failure, per SPEC.md SS B.WP6's acceptance criterion for validators.

Usage:
    python tools/validate/validate_map_descriptors.py
    python tools/validate/validate_map_descriptors.py --maps-dir tools/maps
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import NoReturn

REPO = Path(__file__).resolve().parents[2]
DESCRIPTOR_CS = REPO / "ArenaMapPort.Shared" / "ArenaMapDescriptor.cs"
EQUATOR_LOCATION_CS = REPO / "ArenaMapPort.Shared" / "ArenaEquatorLocation.cs"
ARENA_PATHS_CS = REPO / "UnityProject" / "Assets" / "ArenaMapPort" / "Editor" / "Common" / "ArenaPaths.cs"

# JSON field name -> ArenaMapDescriptor.cs named-argument name. IdField/Key etc. line up 1:1;
# a couple of names differ slightly between the snake_case JSON and the PascalCase C# side.
JSON_TO_CS_FIELD = {
    "key": "Key",
    "id_field": "IdField",
    "scripts_scene_name": "ScriptsSceneName",
    "all_scene_names": "AllSceneNames",
    "infiltration_name": "InfiltrationName",
    "locale_name": "LocaleName",
    "locale_description": "LocaleDescription",
    "icon_x": "IconX",
    "icon_y": "IconY",
    "db_base_json_path": "DbBaseJsonPath",
}

def fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def load_map(map_path: Path) -> dict:
    return json.loads(map_path.read_text(encoding="utf-8"))


def map_descriptor_paths(maps_dir: Path) -> list[Path]:
    """Select map files by name, leaving malformed descriptors visible to validation.

    Dotted stems (<stem>.bots.json, .exits.json, .doors.json, .opened.json, .gatesounds.json, .monitors.json) are map sidecars.
    Both registry and distribution validation must use the same descriptor set.
    """
    return sorted(p for p in maps_dir.glob("*.json") if "." not in p.stem)


def strip_line_comments(s: str) -> str:
    """Removes `// ...` through end-of-line, string-literal-aware, so a trailing comment on the
    same line as a `Field: "value",` argument never gets glued onto the next argument fragment."""
    out, in_str, i = [], False, 0
    while i < len(s):
        c = s[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < len(s):
                i += 1
                out.append(s[i])
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif c == "/" and i + 1 < len(s) and s[i + 1] == "/":
            while i < len(s) and s[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def split_top_level_args(s: str) -> list[str]:
    """Splits a C# argument-list body on top-level commas (depth 0), respecting string literals
    and (),[],{} nesting so a comma inside `new[] { "a", "b" }` or a quoted string never splits."""
    parts, cur, depth, in_str = [], "", 0, False
    i = 0
    while i < len(s):
        c = s[i]
        if in_str:
            cur += c
            if c == "\\" and i + 1 < len(s):
                i += 1
                cur += s[i]
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            cur += c
        elif c in "([{":
            depth += 1
            cur += c
        elif c in ")]}":
            depth -= 1
            cur += c
        elif c == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    if cur.strip():
        parts.append(cur)
    return parts


def parse_lamp_fill_literal(v: str) -> dict:
    """LampFillRepairs: `new ArenaLampFillDescriptor("template path", y, new[] { x0, z0, x1, z1, ... })`. The flat cell
    array is paired up as the sidecar's "lamp_fill" object spells it: {template, y, cells [[x, z], ...]}. An odd
    number of values is a hard error (a cell without a z)."""
    inner = v[len("new ArenaLampFillDescriptor("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse lamp fill literal: {v[:80]!r}")
    values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
    if len(values) != 3 or not isinstance(values[0], str) or not isinstance(values[2], list):
        fail("lamp fill literal requires (template path string, y, new[] { x0, z0, ... })")
    flat = values[2]
    if len(flat) % 2:
        fail(f"lamp fill literal has an odd number of cell values ({len(flat)}): every cell needs an x and a z")
    return {"template": values[0], "y": values[1], "cells": [list(flat[i:i + 2]) for i in range(0, len(flat), 2)]}


def parse_door_pose_literal(v: str) -> dict:
    """Door poses: `new ArenaDoorPose(barrier, part, node, clip, seconds, closedPosition, closedEuler, openPosition,
    openEuler[, source, ease, curve, at[, ClosedActive: bool, OpenActive: bool]])` with four `new[] { x, y, z }` vectors; spelled
    as one entry of the sidecar's "poses" array. The last four arguments default to ("clip", "smoothstep", null, null) when
    omitted (Bowl's rows). `curve` is null or a flat `new[] { time, value, inSlope, outSlope, ... }` that is grouped by four
    here; `at` is null or a vector. A switch row (AirPit's passport lamps) appends the NAMED arguments ClosedActive and
    OpenActive, in that order; the parsed pose then carries the sidecar's `"switch": {"closed", "open"}` (a transform row has
    no `switch` key at all)."""
    inner = v[len("new ArenaDoorPose("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse door pose literal: {v[:80]!r}")
    raw_args = split_top_level_args(inner[:-1])
    switch = None
    if len(raw_args) == 15:
        flags = []
        for raw, name in zip(raw_args[13:], ("ClosedActive", "OpenActive")):
            m = re.fullmatch(rf"\s*{name}\s*:\s*(true|false)\s*", raw)
            if not m:
                fail(f"door pose literal: the 14th and 15th arguments must be `ClosedActive: true|false, OpenActive: true|false`: {v[:80]!r}")
            flags.append(m.group(1) == "true")
        switch = {"closed": flags[0], "open": flags[1]}
        raw_args = raw_args[:13]
    values = [parse_cs_value(x) for x in raw_args]
    if len(values) not in (9, 13) or any(not isinstance(x, str) for x in values[:4]) or any(not isinstance(x, list) for x in values[5:9]):
        fail("door pose literal requires (barrier, part, node, clip, seconds, new[] closedPosition, new[] closedEuler, "
             f"new[] openPosition, new[] openEuler[, source, ease, curve, at[, ClosedActive: bool, OpenActive: bool]]): {v[:80]!r}")
    if switch is not None and len(values) != 13:
        fail(f"door pose literal: a switch row needs the full thirteen leading arguments: {v[:80]!r}")
    source, ease, curve, at = values[9:] if len(values) == 13 else ("clip", "smoothstep", None, None)
    if not isinstance(source, str) or not isinstance(ease, str) or (curve is not None and not isinstance(curve, list)) \
            or (at is not None and not isinstance(at, list)):
        fail(f"door pose literal: source and ease are strings, curve and at are null or arrays: {v[:80]!r}")
    if curve is not None:
        if len(curve) % 4:
            fail(f"door pose literal: curve has {len(curve)} numbers, not a multiple of 4: {v[:80]!r}")
        curve = [list(curve[i:i + 4]) for i in range(0, len(curve), 4)]
    pose = {"barrier": values[0], "part": values[1], "node": values[2], "clip": values[3], "source": source, "seconds": values[4],
            "ease": ease, "curve": curve, "at": at,
            "closed": {"position": values[5], "euler": values[6]}, "open": {"position": values[7], "euler": values[8]}}
    if switch is not None:
        pose["switch"] = switch
    return pose


def parse_score_monitor_literal(v: str) -> dict:
    """Score monitors: `new ArenaScoreMonitor(scene, path, new[] { x, y, z }, arenaType, activeInScene)`; spelled as the five fields of the
    sidecar's "monitors" rows that the registry mirrors (scene, path, at, arena_type, active_in_scene). The last argument is a literal
    `true` / `false` (parse_cs_value reads a bare word as a reference, so it is matched here)."""
    inner = v[len("new ArenaScoreMonitor("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse score monitor literal: {v[:80]!r}")
    raw_args = split_top_level_args(inner[:-1])
    flag = re.fullmatch(r"\s*(true|false)\s*", raw_args[-1]) if raw_args else None
    if len(raw_args) != 5 or flag is None:
        fail("score monitor literal requires (scene, path, new[] { x, y, z }, arenaType, true|false): " + repr(v[:80]))
    values = [parse_cs_value(x) for x in raw_args[:4]]
    if not isinstance(values[0], str) or not isinstance(values[1], str) or not isinstance(values[2], list) or type(values[3]) is not int:
        fail("score monitor literal requires (string scene, string path, new[] { x, y, z }, int arenaType, bool activeInScene): " + repr(v[:80]))
    return {"scene": values[0], "path": values[1], "at": values[2], "arena_type": values[3], "active_in_scene": flag.group(1) == "true"}


def parse_border_box_literal(v: str) -> dict:
    """Level border boxes: `new ArenaBorderBox(cx, cy, cz, sx, sy, sz, qx, qy, qz, qw)`; spelled as the three vectors of the border sidecar's
    "rows" (center, size, rotation) that the registry mirrors."""
    inner = v[len("new ArenaBorderBox("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse border box literal: {v[:80]!r}")
    values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
    if len(values) != 10 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in values):
        fail("border box literal requires exactly ten numbers (centre, size, rotation x y z w): " + repr(v[:80]))
    values = [float(x) for x in values]
    return {"center": values[0:3], "size": values[3:6], "rotation": values[6:10]}


def parse_local_emission_object_literal(v: str) -> dict:
    """Local emission cap rows: `new ArenaLocalEmissionObject(scene, path, new[] { x, y, z })`; spelled as one entry of the sidecar's
    local_emission_caps[].objects (scene, path, at)."""
    inner = v[len("new ArenaLocalEmissionObject("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse local emission object literal: {v[:80]!r}")
    values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
    if len(values) != 3 or not isinstance(values[0], str) or not isinstance(values[1], str) or not isinstance(values[2], list):
        fail("local emission object literal requires (string scene, string path, new[] { x, y, z }): " + repr(v[:80]))
    return {"scene": values[0], "path": values[1], "at": values[2]}


def parse_local_emission_cap_literal(v: str) -> dict:
    """Local emission caps: `new ArenaLocalEmissionCap(name, cap, new[] { new ArenaLocalEmissionObject(...), ... })`; spelled as one entry of the
    sidecar's local_emission_caps (name, cap, objects)."""
    inner = v[len("new ArenaLocalEmissionCap("):].rstrip()
    if not inner.endswith(")"):
        fail(f"could not parse local emission cap literal: {v[:80]!r}")
    values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
    if len(values) != 3 or not isinstance(values[0], str) or isinstance(values[1], bool) or not isinstance(values[1], (int, float)) \
            or not isinstance(values[2], list):
        fail("local emission cap literal requires (string name, number cap, new[] { objects }): " + repr(v[:80]))
    return {"name": values[0], "cap": values[1], "objects": values[2]}


def parse_cs_value(raw: str):
    """Parses one named-argument value into a Python str / int / list[str] / ("ref", "A.B")."""
    v = raw.strip()
    if v == "null":
        return None
    if v.startswith('"') and v.endswith('"'):
        return v[1:-1]
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+f?", v):
        return float(v.rstrip("f"))
    if v.startswith("new[]"):
        body_m = re.search(r"\{(.*)\}", v, re.S)
        if not body_m:
            fail(f"could not parse array literal: {v!r}")
        items = [parse_cs_value(x) for x in split_top_level_args(body_m.group(1))]
        return items
    if v.startswith("new ArenaExitDescriptor("):
        # exfils-stage2: Exits are `new ArenaExitDescriptor("Name", x, y, z[, sizes, rotation])` literals;
        # the sidecar twin is tools/maps/<key>.exits.json (checked by BaseJsonTests, not here).
        inner = v[len("new ArenaExitDescriptor("):].rstrip()
        if not inner.endswith(")"):
            fail(f"could not parse exit literal: {v!r}")
        return ("exit", [parse_cs_value(x) for x in split_top_level_args(inner[:-1])])
    if v.startswith("new ArenaBorderDescriptor("):
        # AuthoredBorderRepairs: `new ArenaBorderDescriptor("name", x0, z0, x1, z1, minY, maxY)`; the sidecar twin
        # is the map's "authored_borders" array (compared in check_map_against_registry_entry).
        inner = v[len("new ArenaBorderDescriptor("):].rstrip()
        if not inner.endswith(")"):
            fail(f"could not parse border literal: {v!r}")
        values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
        if len(values) != 7:
            fail(f"border literal requires exactly 7 parameters: {v!r}")
        return {"name": values[0], "from": values[1:3], "to": values[3:5], "y": values[5:7]}
    if v.startswith("new ArenaDustDescriptor("):
        inner = v[len("new ArenaDustDescriptor("):].rstrip()
        if not inner.endswith(")"):
            fail(f"could not parse dust literal: {v!r}")
        values = [parse_cs_value(x) for x in split_top_level_args(inner[:-1])]
        if len(values) != 12:
            fail(f"dust literal requires exactly 12 source parameters: {v!r}")
        return dict(zip(("scene", "path", "time_speed", "size", "quad_tile_set_side", "uv_tile_padding"), values[:6]),
                    bounds_center=values[6:9], bounds_extents=values[9:12])
    if v.startswith("new ArenaLampFillDescriptor("):
        return parse_lamp_fill_literal(v)
    if v.startswith("new ArenaDoorPose("):
        return parse_door_pose_literal(v)
    if v.startswith("new ArenaScoreMonitor("):
        return parse_score_monitor_literal(v)
    if v.startswith("new ArenaBorderBox("):
        return parse_border_box_literal(v)
    if v.startswith("new ArenaLocalEmissionObject("):
        return parse_local_emission_object_literal(v)
    if v.startswith("new ArenaLocalEmissionCap("):
        return parse_local_emission_cap_literal(v)
    if re.fullmatch(r"[A-Za-z_]\w*\.[A-Za-z_]\w*", v):
        return ("ref", v)
    if re.fullmatch(r"[A-Za-z_]\w*", v):
        # A bare identifier with no ClassName. prefix — only ever seen inside
        # ArenaEquatorLocation.AllSceneNames, which references its OWN sibling consts
        # unqualified (e.g. `ScriptsSceneName,` not `ArenaEquatorLocation.ScriptsSceneName,`).
        return ("localref", v)
    fail(f"don't know how to parse C# value: {v!r}")


def extract_named_args(text: str, call_prefix_regex: str) -> dict:
    """Finds `<call_prefix_regex>(...)` and returns {ArgName: parsed_value} for every top-level
    `ArgName: value` in the parenthesized body. Balances parens itself (regex alone can't) so a
    nested `new[] { ... }` doesn't terminate the match early."""
    m = re.search(call_prefix_regex + r"\(", text)
    if not m:
        fail(f"pattern {call_prefix_regex!r} not found in source")
    start = m.end()
    depth = 1
    i = start
    while i < len(text) and depth > 0:
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
        i += 1
    if depth != 0:
        fail(f"unbalanced parens scanning {call_prefix_regex!r}'s argument list")
    body = strip_line_comments(text[start : i - 1])

    args = {}
    for part in split_top_level_args(body):
        part = part.strip()
        if not part:
            continue
        km = re.match(r"^([A-Za-z_]\w*)\s*:\s*(.*)$", part, re.S)
        if not km:
            fail(f"argument fragment doesn't match 'Name: value' shape: {part!r}")
        name, value_raw = km.group(1), km.group(2)
        args[name] = parse_cs_value(value_raw)
    return args


def extract_string_consts(text: str) -> dict:
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r'public const string (\w+)\s*=\s*"((?:[^"\\]|\\.)*)"\s*;', text)
    }


def extract_string_array_const(text: str, name: str) -> list[str] | None:
    m = re.search(r"public static readonly string\[\]\s*" + re.escape(name) + r"\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        return None
    return [parse_cs_value(x) for x in split_top_level_args(strip_line_comments(m.group(1)))]


def resolve(value, ref_scope: dict, local_consts: dict | None = None):
    """Resolves a ('ref', 'ArenaEquatorLocation.Foo') tuple against a {ClassName: {member: value}}
    scope, or a ('localref', 'Foo') tuple (a bare identifier referencing a sibling const in the
    SAME file, e.g. ArenaPaths.cs's EquatorDefault() writing `scripts_scene_name = ScriptsSceneName`)
    against `local_consts`. Leaves every other value (str/int/float/list) untouched; lists are
    resolved element-wise."""
    if isinstance(value, tuple) and value[0] == "ref":
        cls, member = value[1].split(".", 1)
        if cls not in ref_scope or member not in ref_scope[cls]:
            fail(f"unresolved C# reference {value[1]!r} (no known const/array with that name)")
        return ref_scope[cls][member]
    if isinstance(value, tuple) and value[0] == "localref":
        if local_consts is None or value[1] not in local_consts:
            fail(f"unresolved unqualified C# identifier {value[1]!r} (no local const with that name in scope)")
        return local_consts[value[1]]
    if isinstance(value, list):
        return [resolve(x, ref_scope, local_consts) for x in value]
    return value


def check_field(errors: list, where: str, field: str, expected, actual) -> None:
    if expected != actual:
        errors.append(f"{where}: {field} mismatch — expected {expected!r}, got {actual!r}")


def background_scene_errors(map_json: dict, registry_args: dict, ref_scope: dict) -> list[str]:
    """A backdrop must be loaded, unique and never replace the gameplay Scripts scene."""
    names = map_json.get("background_scene_names", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n for n in names):
        return ["background_scene_names must be an array of nonempty scene names"]
    errors = []
    if len(names) != len(set(names)):
        errors.append("background_scene_names contains duplicate scenes")
    for name in names:
        if name not in map_json.get("all_scene_names", []):
            errors.append(f"background_scene_names references an unloaded scene: {name}")
        if name == map_json.get("scripts_scene_name"):
            errors.append("background_scene_names must not include the Scripts scene")
    actual = resolve(registry_args.get("BackgroundSceneNames", []), ref_scope)
    if names != actual:
        errors.append(f"background_scene_names differs from runtime descriptor: {names!r} != {actual!r}")
    return errors


def is_hierarchy_path(path) -> bool:
    """A root object name plus optional `/`-separated children: no empty or padded segment."""
    return isinstance(path, str) and bool(path.strip()) and all(s and s == s.strip() for s in path.split("/"))


def bake_input_errors(map_json: dict) -> list[str]:
    """Shape of the optional NavMesh bake inputs (PLAN-AIRPIT item 8): opened_barriers and
    navmesh_bake_exclusions (hierarchy paths), bake_bounds ([min_x, max_x, min_y, max_y, min_z, max_z]) and
    navmesh_bake_layers (layer indices). BakeNavMesh.cs reads the same shapes and throws on a malformed box."""
    errors: list[str] = []
    for name in ("opened_barriers", "navmesh_bake_exclusions"):
        paths = map_json.get(name, [])
        if not isinstance(paths, list) or not all(is_hierarchy_path(p) for p in paths):
            errors.append(f"{name} must be an array of hierarchy paths (no empty segment)")
        elif len(paths) != len(set(paths)):
            errors.append(f"{name} contains duplicate paths")
    barriers = map_json.get("opened_barriers", [])
    # start_gates / held_gates (SpawnGates, 2026-10-17): which opened barriers a mode plugin may hold and which stay
    # closed until its Release. Both name opened barriers (the bake drops every gate through that list), never overlap.
    for name in ("start_gates", "held_gates"):
        gates = map_json.get(name, [])
        if not isinstance(gates, list) or not all(is_hierarchy_path(p) for p in gates):
            errors.append(f"{name} must be an array of hierarchy paths (no empty segment)")
        elif len(gates) != len(set(gates)):
            errors.append(f"{name} contains duplicate paths")
        elif isinstance(barriers, list) and any(p not in barriers for p in gates):
            errors.append(f"{name} must be a subset of opened_barriers (the bake leaves every gate out through that list)")
    starts, helds = map_json.get("start_gates", []), map_json.get("held_gates", [])
    if isinstance(starts, list) and isinstance(helds, list) and set(map(str, starts)) & set(map(str, helds)):
        errors.append("start_gates and held_gates overlap (a gate is either held by a mode plugin or closed until Release)")
    if isinstance(helds, list) and helds and not (isinstance(starts, list) and starts):
        errors.append("held_gates without start_gates: name the start gates explicitly (an empty start_gates offers every "
                      "opened barrier to a hold)")
    paths = map_json.get("navmesh_bake_exclusions", [])
    if isinstance(paths, list) and isinstance(barriers, list):
        for path in paths:
            if isinstance(path, str) and any(path == b or path.startswith(str(b) + "/") for b in barriers):
                errors.append(f"navmesh_bake_exclusions entry {path!r} lies inside an opened_barriers path "
                              "(the client deactivates it; a bake exclusion is for objects that stay active)")
    borders = map_json.get("authored_borders")
    if borders is not None:
        # AuthoredBorderRepairs: one invisible wall per entry {name, from [x, z], to [x, z], y [min, max]}.
        def pair(v):
            return isinstance(v, list) and len(v) == 2 and all(type(c) in (int, float) and math.isfinite(c) for c in v)
        ok = isinstance(borders, list) and all(
            isinstance(b, dict) and isinstance(b.get("name"), str) and b["name"].strip() == b["name"] and b["name"]
            and pair(b.get("from")) and pair(b.get("to")) and pair(b.get("y")) and b["y"][0] < b["y"][1]
            and math.hypot(b["to"][0] - b["from"][0], b["to"][1] - b["from"][1]) >= 0.5 for b in borders)
        if not ok:
            errors.append("authored_borders must be an array of {name, from [x, z], to [x, z], y [min < max]} "
                          "objects with finite numbers and segments of at least 0.5 m")
        elif len(borders) != len({b["name"] for b in borders}):
            errors.append("authored_borders contains duplicate names")
    bounds = map_json.get("bake_bounds")
    if bounds is not None:
        finite = isinstance(bounds, list) and len(bounds) == 6 and all(
            type(v) in (int, float) and math.isfinite(v) for v in bounds)
        if not finite or any(bounds[2 * axis] >= bounds[2 * axis + 1] for axis in range(3)):
            errors.append("bake_bounds must be six finite numbers [min_x, max_x, min_y, max_y, min_z, max_z] with min < max")
    layers = map_json.get("navmesh_bake_layers")
    if layers is not None:
        if not isinstance(layers, list) or not layers or any(type(v) is not int or not 0 <= v <= 31 for v in layers):
            errors.append("navmesh_bake_layers must be a nonempty array of layer indices 0..31 (omit it for every layer)")
        elif 4 in layers:
            errors.append("navmesh_bake_layers must not name layer 4 (Water is never collected)")
        elif len(layers) != len(set(layers)):
            errors.append("navmesh_bake_layers contains duplicate layers")
    keep = map_json.get("keep_level_borders")
    if keep is not None:
        # Bowl (docs/PLAN-BOWL.md): the layer-29 LevelBorder cubes stay active and are baked as walls, so the bake must
        # be allowed to collect layer 29 (an explicit layer list without it would silently drop the walls again).
        if type(keep) is not bool:
            errors.append("keep_level_borders must be a boolean (omit it for the default false)")
        elif keep and isinstance(layers, list) and layers and 29 not in layers:
            errors.append("keep_level_borders=true needs navmesh_bake_layers to include layer 29 (or no layer list)")
    return errors


LAMP_FILL_MIN_SPACING = 2.0   # metres; the lattice pitch is about 3.1-3.3 m, a closer pair would overlap its lamp discs


def is_finite_pair(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(type(c) in (int, float) and math.isfinite(c) for c in v)


def lamp_fill_errors(map_json: dict) -> list[str]:
    """Shape of the optional lamp_fill (LampFillRepairs): {template, y, cells [[x, z], ...]}. `template` is the hierarchy
    path of the authored lamp the copies are made from (scene root first, at least one child), `y` the world height of the
    copies and `cells` their world x/z positions: finite, no duplicate and no two closer than LAMP_FILL_MIN_SPACING."""
    fill = map_json.get("lamp_fill")
    if fill is None:
        return []
    if not isinstance(fill, dict) or set(fill) != {"template", "y", "cells"}:
        return ["lamp_fill must be an object with exactly template, y and cells"]
    errors: list[str] = []
    if not is_hierarchy_path(fill["template"]) or "/" not in fill["template"]:
        errors.append("lamp_fill template must be a hierarchy path below a scene root (Root/Child/... with no empty segment)")
    if type(fill["y"]) not in (int, float) or not math.isfinite(fill["y"]):
        errors.append("lamp_fill y must be a finite number")
    cells = fill["cells"]
    if not isinstance(cells, list) or not cells or not all(is_finite_pair(c) for c in cells):
        errors.append("lamp_fill cells must be a nonempty array of [x, z] pairs of finite numbers")
        return errors
    duplicates, close = [], []
    for i, a in enumerate(cells):
        for b in cells[i + 1:]:
            distance = math.hypot(a[0] - b[0], a[1] - b[1])
            if distance == 0:
                duplicates.append(a)
            elif distance < LAMP_FILL_MIN_SPACING:
                close.append((a, b))
    if duplicates:
        errors.append(f"lamp_fill cells contain duplicates, e.g. {duplicates[0]}")
    if close:
        errors.append(f"lamp_fill has {len(close)} cell pair(s) closer than {LAMP_FILL_MIN_SPACING} m, e.g. {close[0][0]} and {close[0][1]}")
    return errors


def shader_fallback_errors(map_json: dict) -> list[str]:
    """Shape of the optional shader_fallback_names (PLAN-AIRPIT item 11): the Arena shader names the client's
    ShaderStandinPolicy may rebind to an SPT substitute on this map. Only the C# runtime reads it."""
    names = map_json.get("shader_fallback_names", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n or n != n.strip() for n in names):
        return ["shader_fallback_names must be an array of nonempty, unpadded shader names"]
    if len(names) != len(set(names)):
        return ["shader_fallback_names contains duplicate names"]
    return []


EMISSION_CAP_MAX = 100.0   # EmissionCapModel.MaxCap: the largest value the developer key accepts


def emission_cap_errors(map_json: dict) -> list[str]:
    """Shape of the optional emission_cap (EmissionCapRepairs, docs/progress/iceberg-release.md "Per-map emission cap"): the ceiling on the
    effective emission level of the map's emissive materials. Absent or 0 = the repair is off for the map (the released maps before Iceberg);
    otherwise a finite number in (0, EMISSION_CAP_MAX]. Only the C# runtime reads it; the Editor ignores the key."""
    errors = []
    # emission_floor (2026-11-01, "Emission floor"): the lower bound of the same band, the same shape; a floor above the cap counts as the cap at run time.
    for key in ("emission_cap", "emission_floor"):
        if key not in map_json:
            continue
        value = map_json[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or value > EMISSION_CAP_MAX:
            errors.append(f"{key} must be a finite number between 0 (off) and {EMISSION_CAP_MAX:g}, got {value!r}")
    return errors


LOCAL_EMISSION_AT_TOLERANCE = 0.05   # m, ArenaLocalEmissionObject.AtTolerance: two rows of one scene and path closer than this are one row twice
LOCAL_EMISSION_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*")   # becomes part of the developer key `EmissionCap<Name>`
_NO_REGISTRY = object()


def local_emission_cap_errors(map_json: dict, registry_rows=_NO_REGISTRY) -> list[str]:
    """Shape of the optional local_emission_caps (LocalEmissionCapRepairs, docs/progress/iceberg-release.md "Local emission cap"): a list of groups
    {name, cap, objects}; name letters and digits starting with a letter and unique per map, cap a finite number in (0, EMISSION_CAP_MAX], objects a
    non-empty list of {scene, path, at} with a scene the map imports, a hierarchy path and a finite world position; no two rows of one scene and
    path within LOCAL_EMISSION_AT_TOLERANCE of each other. With `registry_rows` given (the registry's LocalEmissionCaps, None = none) the groups
    must also equal the registry's row by row, in order, in either direction. A map without the key has no groups."""
    errors: list[str] = []
    groups = map_json.get("local_emission_caps", [])
    sidecar_ok = True
    if "local_emission_caps" in map_json and not isinstance(groups, list):
        errors.append("local_emission_caps must be an array of groups")
        groups, sidecar_ok = [], False
    names: set = set()
    seen: list = []
    scenes = map_json.get("all_scene_names", [])
    for g, group in enumerate(groups):
        label = f"local_emission_caps[{g}]"
        if not isinstance(group, dict) or set(group) != {"name", "cap", "objects"}:
            errors.append(f"{label}: needs exactly the keys name, cap, objects")
            sidecar_ok = False
            continue
        name, cap, objects = group["name"], group["cap"], group["objects"]
        if not isinstance(name, str) or LOCAL_EMISSION_NAME.fullmatch(name) is None:
            errors.append(f"{label}: name must be letters and digits and start with a letter, got {name!r}")
        elif name in names:
            errors.append(f"{label}: duplicate name {name!r}")
        else:
            names.add(name)
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or not math.isfinite(cap) or cap <= 0 or cap > EMISSION_CAP_MAX:
            errors.append(f"{label}: cap must be a finite number above 0 and at most {EMISSION_CAP_MAX:g}, got {cap!r}")
        if not isinstance(objects, list) or not objects:
            errors.append(f"{label}: objects must be a non-empty array")
            continue
        for o, row in enumerate(objects):
            where = f"{label}.objects[{o}]"
            if not isinstance(row, dict) or set(row) != {"scene", "path", "at"}:
                errors.append(f"{where}: needs exactly the keys scene, path, at")
                continue
            if row["scene"] not in scenes:
                errors.append(f"{where}: scene {row['scene']!r} is not a scene of the map")
            if not is_hierarchy_path(row["path"]):
                errors.append(f"{where}: path must be a hierarchy path (no empty segment, no leading or trailing slash)")
            if not is_finite_vec3(row["at"]):
                errors.append(f"{where}: at must be three finite numbers")
                continue
            if is_hierarchy_path(row["path"]):
                for other_scene, other_path, other_at, other_where in seen:
                    if other_scene == row["scene"] and other_path == row["path"] \
                            and math.dist(other_at, row["at"]) <= LOCAL_EMISSION_AT_TOLERANCE:
                        errors.append(f"{where}: the same object as {other_where} (scene, path and position within {LOCAL_EMISSION_AT_TOLERANCE} m)")
                seen.append((row["scene"], row["path"], row["at"], where))
    if registry_rows is _NO_REGISTRY or errors or not sidecar_ok:
        return errors
    registry_rows = registry_rows or []
    if not isinstance(registry_rows, list):
        return errors + ["registry LocalEmissionCaps is not an array of ArenaLocalEmissionCap literals"]
    if len(groups) != len(registry_rows):
        errors.append(f"local_emission_caps mismatch: the sidecar has {len(groups)} group(s), the registry's LocalEmissionCaps {len(registry_rows)}")
    for i, (side, reg) in enumerate(zip(groups, registry_rows)):
        if not isinstance(reg, dict) or set(reg) != {"name", "cap", "objects"}:
            errors.append(f"registry LocalEmissionCaps[{i}] is not an ArenaLocalEmissionCap literal")
        elif side != reg:
            diff = [k for k in ("name", "cap", "objects") if side[k] != reg[k]]
            errors.append(f"local_emission_caps mismatch in group {i} ({side['name']}): {', '.join(diff)} differ, sidecar "
                          f"{ {k: side[k] for k in diff} }, registry { {k: reg[k] for k in diff} }")
    return errors


# BaseBallistic.ESurfaceSound of EFT 0.16.9.5 (D:/SPT41/Development/_decompiled/BaseBallistic.cs, in declaration order). The
# client parses puddle_extra_surfaces against this enum (PuddleFootstepRepairs); Concrete and Asphalt are always eligible
# there and Puddle is the result, so none of the three is a meaningful extra.
ESURFACE_SOUNDS = ("Concrete", "Metal", "Wood", "Soil", "Grass", "Asphalt", "Glass", "Gravel", "MetalThin", "Puddle", "Slate",
                   "Tile", "WoodThick", "Swamp", "Garbage", "GarbageMetal", "Plastic", "WholeGlass", "WoodThin", "Snow")
PUDDLE_BUILT_IN_SURFACES = ("Concrete", "Asphalt", "Puddle")


def puddle_errors(map_json: dict) -> list[str]:
    """Shape of the optional puddle fields (PuddleFootstepRepairs, docs/progress/puddle-footsteps-all-maps.md):
    puddle_water_material_names = the exact imported material names of the map's water decals (oil decals sharing the shader
    stay out), puddle_extra_surfaces = further BaseBallistic.ESurfaceSound names (besides Concrete/Asphalt) whose native
    footstep may turn into the Puddle set inside a decal's mask. Empty/absent = the map is left alone / exactly Concrete+Asphalt."""
    errors = []
    names = map_json.get("puddle_water_material_names", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n or n != n.strip() for n in names):
        errors.append("puddle_water_material_names must be an array of nonempty, unpadded material names")
        names = []
    elif len(names) != len(set(names)):
        errors.append("puddle_water_material_names contains duplicate names")
    extra = map_json.get("puddle_extra_surfaces", [])
    if not isinstance(extra, list) or any(not isinstance(n, str) for n in extra):
        errors.append("puddle_extra_surfaces must be an array of BaseBallistic.ESurfaceSound names")
        return errors
    if len(extra) != len(set(extra)):
        errors.append("puddle_extra_surfaces contains duplicate names")
    for surface in extra:
        if surface not in ESURFACE_SOUNDS:
            errors.append(f"puddle_extra_surfaces: {surface!r} is not a BaseBallistic.ESurfaceSound member (case-sensitive)")
        elif surface in PUDDLE_BUILT_IN_SURFACES:
            errors.append(f"puddle_extra_surfaces: {surface!r} is built in (Concrete and Asphalt are always eligible, Puddle is the result)")
    if extra and not names:
        errors.append("puddle_extra_surfaces without puddle_water_material_names has no effect: the map has no listed water decal")
    return errors


def cs_bool(registry_args: dict, name: str) -> bool | None:
    """A boolean named argument of a descriptor call (parse_cs_value reads `true` / `false` as bare identifiers): True / False, or None when the
    argument is absent (the constructor default false applies). Any other value is a parse failure."""
    if name not in registry_args:
        return None
    value = registry_args[name]
    if value in (("localref", "true"), ("localref", "false")):
        return value[1] == "true"
    fail(f"don't know how to read ArenaMapDescriptor argument {name} as a boolean: {value!r}")


def native_water_errors(map_json: dict, registry_args: dict) -> list[str]:
    """has_native_water (NativeWaterRepairs, docs/progress/iceberg-release.md "native sea water"): the map has a staged water/<key>/ package. The
    sidecar flag, the descriptor's HasNativeWater and NATIVE_WATER_MAP_KEYS (the list validate_distribution and the packer read) must agree."""
    errors = []
    flag = map_json.get("has_native_water")
    if flag is not None and type(flag) is not bool:
        errors.append("has_native_water must be a boolean (omit it for the default false)")
        return errors
    mirrored = cs_bool(registry_args, "HasNativeWater") or False
    listed = map_json.get("key") in NATIVE_WATER_MAP_KEYS
    if bool(flag) != mirrored:
        errors.append(f"has_native_water mismatch — sidecar {bool(flag)!r}, ArenaMapDescriptor HasNativeWater {mirrored!r}")
    if bool(flag) != listed:
        errors.append(f"has_native_water is {bool(flag)!r} but NATIVE_WATER_MAP_KEYS {'lists' if listed else 'does not list'} {map_json.get('key')!r}")
    return errors


def arealight_errors(map_json: dict, registry_args: dict) -> list[str]:
    """has_area_lights (NativeAreaLights, release 1.0.0): the map has Arena area lights in its imported scenes and a staged arealights/<key>/arealights.json.
    The sidecar flag, the descriptor's HasAreaLights and AREALIGHT_MAP_KEYS (the list validate_distribution and the packer read) must agree."""
    errors = []
    flag = map_json.get("has_area_lights")
    if flag is not None and type(flag) is not bool:
        errors.append("has_area_lights must be a boolean (omit it for the default false)")
        return errors
    mirrored = cs_bool(registry_args, "HasAreaLights") or False
    listed = map_json.get("key") in AREALIGHT_MAP_KEYS
    if bool(flag) != mirrored:
        errors.append(f"has_area_lights mismatch — sidecar {bool(flag)!r}, ArenaMapDescriptor HasAreaLights {mirrored!r}")
    if bool(flag) != listed:
        errors.append(f"has_area_lights is {bool(flag)!r} but AREALIGHT_MAP_KEYS {'lists' if listed else 'does not list'} {map_json.get('key')!r}")
    return errors


def native_grass_errors(map_json: dict, registry_args: dict) -> list[str]:
    """has_native_grass (NativeGrassRepairs, docs/progress/native-grass.md; shipped as the additional bundle bundles/<key>_grass.bundle since stage 2 of
    the grass work, 2026-11-21): the map has Arena grass and a staged grass bundle. The sidecar flag, the descriptor's HasNativeGrass and
    NATIVE_GRASS_MAP_KEYS (the list validate_distribution, validate_port and the packer read) must agree, and a grass map must list exactly one
    Grass scene (a name ending in _Grass) among its all_scene_names: that scene is where Arena's grass holder lives, the descriptor names it by listing it."""
    errors = []
    flag = map_json.get("has_native_grass")
    if flag is not None and type(flag) is not bool:
        errors.append("has_native_grass must be a boolean (omit it for the default false)")
        return errors
    mirrored = cs_bool(registry_args, "HasNativeGrass") or False
    listed = map_json.get("key") in NATIVE_GRASS_MAP_KEYS
    if bool(flag) != mirrored:
        errors.append(f"has_native_grass mismatch — sidecar {bool(flag)!r}, ArenaMapDescriptor HasNativeGrass {mirrored!r}")
    if bool(flag) != listed:
        errors.append(f"has_native_grass is {bool(flag)!r} but NATIVE_GRASS_MAP_KEYS {'lists' if listed else 'does not list'} {map_json.get('key')!r}")
    if flag:
        grass_scenes = [name for name in map_json.get("all_scene_names", []) if isinstance(name, str) and name.endswith("_Grass")]
        if len(grass_scenes) != 1:
            errors.append(f"has_native_grass needs exactly one scene named *_Grass in all_scene_names, found {grass_scenes!r}")
    return errors


DOOR_POSE_KEYS = ("barrier", "part", "node", "clip", "source", "seconds", "ease", "curve", "at", "closed", "open")
DOOR_SWITCH_KEY = "switch"   # optional (AirPit's passport lamps): {"closed": bool, "open": bool}, a SetActive row
DOOR_SIDECAR_SCHEMA = 2
DOOR_SOURCES = ("clip", "dotanimator", "borrowed")
DOOR_EASES = ("smoothstep", "linear", "inOutQuint", "curve", "outBack")   # outBack: DOTween OutBack, constant 1.70158 (Yard's cradle, 2026-11-20)
DOOR_AT_TOLERANCE = 0.05   # m: the client matches a barrier root instance to `at` within this (ArenaDoorPose.AtTolerance)
DOOR_CLOSED_TOLERANCE = 0.05   # m: rows that repeat a part name are told apart by the closed position within this
# Catalog-only maps whose door / monitor sidecars are staged AHEAD of the lock-step promotion (Autoservice, plan item 7 -> item 12; Yard, plan item 9 -> item 10 part 2).
# Such a sidecar is validated in itself (schema, rows, sources, the gate-sound join) but is not yet mirrored by the registry's DoorPoses /
# ScoreMonitors, and the door barrier rule waits for the descriptor's opened_barriers while it has none. Both waivers apply only while the registry list is
# EMPTY; main() refuses a map here that is already a released one. The tuple is empty again since 2026-11-21: PLAN-YARD item 10 puts the sidecars and the
# Yard descriptor row in ONE commit (the DoorPoses and ScoreMonitors literals are in the row), so every sidecar is mirrored and none is pending. The seam
# stays for the next map whose sidecars land ahead of its descriptor.
PENDING_MIRROR_KEYS: tuple[str, ...] = ()   # empty again since 2026-11-28: Prison (PLAN-PRISON item 10) and Railway Station (PLAN-RAILWAYSTATION item 9) each put their descriptor row with the DoorPoses and ScoreMonitors literals in the commit that follows their sidecars
                               # (ArenaDoorPose.ClosedPositionTolerance, DoorPoseModel.SelectRowsForNode)
# Pose barriers that are NOT opened_barriers entries. Equator's booth doors are opened by BoothDoorRepairs.OpenDoors by the NAME of
# their leaves, not as barriers; their poses name the assembly root (SPAWN_DOORS/Door_Sliding_Respawn[ (n)], and the fifth door
# under Respawn_2) with the root's world position in `at`, and the client matches a leaf to them by parent path + position.
DOOR_BARRIER_EXCEPTIONS = {
    "arena_equator": re.compile(r"(SPAWN_DOORS|SBG_Arena_Equator/SOO/Respawn_2)/Door_Sliding_Respawn( \(\d+\))?"),
}


def is_finite_vec3(value) -> bool:
    return isinstance(value, list) and len(value) == 3 and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in value)


def door_curve_errors(curve) -> list[str]:
    """A Hermite curve [[time, value, inSlope, outSlope], ...] on a 0..1 timeline from value 0 to value 1."""
    if not isinstance(curve, list) or len(curve) < 2 or not all(
            isinstance(k, list) and len(k) == 4 and all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in k) for k in curve):
        return ["curve must be a list of at least two [time, value, inSlope, outSlope] keys of finite numbers"]
    times = [k[0] for k in curve]
    errors = []
    if any(b <= a for a, b in zip(times, times[1:])):
        errors.append("curve times must increase")
    if abs(times[0]) > 1e-4 or abs(times[-1] - 1.0) > 1e-4:
        errors.append("curve must run from time 0 to time 1")
    if abs(curve[0][1]) > 1e-3 or abs(curve[-1][1] - 1.0) > 1e-3:
        errors.append("curve must run from value 0 to value 1")
    return errors


def door_switch_errors(pose: dict) -> list[str]:
    """The rules of a SWITCH row (a SetActive node: AirPit's RedFog / GreenFog): {"closed": bool, "open": bool} that really
    flips the node, source dotanimator with the linear ease and no curve (the ease number of a switch is not read), a node
    path, and the node's scene transform on both sides (nothing moves)."""
    errors = []
    switch = pose.get(DOOR_SWITCH_KEY)
    if not isinstance(switch, dict) or set(switch) != {"closed", "open"} or not all(type(v) is bool for v in switch.values()):
        return ['switch must be {"closed": bool, "open": bool}']
    if switch["closed"] == switch["open"]:
        errors.append("a switch must flip the node (the closed and the open active state differ)")
    if pose.get("source") != "dotanimator" or pose.get("ease") != "linear" or pose.get("curve") is not None:
        errors.append("a switch row is source 'dotanimator', ease 'linear', curve null")
    if not pose.get("node"):
        errors.append("a switch row names the node it switches (below its part)")
    if isinstance(pose.get("closed"), dict) and isinstance(pose.get("open"), dict) and pose["closed"] != pose["open"]:
        errors.append("a switch row moves nothing: its closed and open transforms are the node's scene transform")
    return errors


def door_lamp_groups(map_json: dict, poses) -> set[str]:
    """The barriers of a doors sidecar that are LAMP GROUPS (2026-10-25: Equator's EXIT_LIGHT_EMISSIVE, AirPit's BUS_LIGHT): every
    row of the barrier is a switch row, and it is no opened_barriers / start_gates / held_gates entry (a gate has transform rows or
    its own handling; a lamp group is only lit when the gates open, DoorPoseModel.LampBarriers is the client's twin of this rule)."""
    flags: dict[str, list[bool]] = {}
    for pose in poses if isinstance(poses, list) else []:
        if isinstance(pose, dict) and isinstance(pose.get("barrier"), str):
            flags.setdefault(pose["barrier"], []).append(DOOR_SWITCH_KEY in pose)
    gates = {*map_json.get("opened_barriers", []), *map_json.get("start_gates", []), *map_json.get("held_gates", [])}
    return {barrier for barrier, rows in flags.items() if all(rows) and barrier not in gates}


def door_pose_errors(map_json: dict, doors_path: Path, registry_poses) -> list[str]:
    """tools/maps/<stem>.doors.json (written by tools/extract/extract_door_poses.py) against the map descriptor and the
    registry's DoorPoses: schema 2, barriers that really are opened_barriers (or Equator's booth assembly roots, see
    DOOR_BARRIER_EXCEPTIONS, or a lamp group, see door_lamp_groups), the rules of source / ease / curve / at, and the same poses
    in the same order with the same numbers on both sides. A map without the sidecar must have no DoorPoses."""
    name = doors_path.name
    registry_poses = registry_poses or []
    if not doors_path.exists():
        return [f"registry DoorPoses has {len(registry_poses)} entr{'y' if len(registry_poses) == 1 else 'ies'} but {name} does not exist"] \
            if registry_poses else []
    try:
        doc = json.loads(doors_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{name} is not valid JSON: {exc}"]
    errors: list[str] = []
    if not isinstance(doc, dict):
        return [f"{name} must be an object"]
    if doc.get("schema_version") != DOOR_SIDECAR_SCHEMA:
        errors.append(f"{name}: schema_version must be {DOOR_SIDECAR_SCHEMA}")
    if doc.get("key") != map_json.get("key"):
        errors.append(f"{name}: key {doc.get('key')!r} is not the map's {map_json.get('key')!r}")
    scenes = map_json.get("all_scene_names", [])
    source = doc.get("source")
    if not isinstance(source, dict) or source.get("scene") not in scenes \
            or type(source.get("level")) is not int or not isinstance(source.get("assets"), str) \
            or not isinstance(source.get("arena_version"), str):
        errors.append(f"{name}: source needs scene (a scene of the map), level (int), assets and arena_version")
    elif "extra_scenes" in source:
        extra = source["extra_scenes"]
        if not isinstance(extra, list) or not extra or any(
                not isinstance(e, dict) or set(e) != {"scene", "level", "assets"} or e["scene"] not in scenes
                or type(e["level"]) is not int or not isinstance(e["assets"], str) for e in extra):
            errors.append(f"{name}: source.extra_scenes must list {{scene (a scene of the map), level (int), assets}} objects")
    poses = doc.get("poses")
    if not isinstance(poses, list) or not poses:
        return errors + [f"{name}: poses must be a non-empty array"]
    barriers = map_json.get("opened_barriers", [])
    pending = map_json.get("key") in PENDING_MIRROR_KEYS and not registry_poses
    lamp_groups = door_lamp_groups(map_json, poses)
    exception = DOOR_BARRIER_EXCEPTIONS.get(map_json.get("key"))
    # BakeNavMesh.ResolveOpenedBarriers: a path WITH rows drops only its moved parts, a path WITHOUT rows keeps the legacy rule (every
    # non-frame descendant goes). So a rowless path that contains a posed barrier would drop the whole posed unit, unposed parts included,
    # and bypass the rows (Iceberg's gates were first listed at group level, DOORS/GATES_A, for exactly that reason a unit-level path is
    # the form), and a path inside a posed barrier would drop a subtree on its own. No released map has either; the second integration
    # review of Iceberg (2026-10-30) asked for the check.
    row_barriers = {p["barrier"] for p in poses if isinstance(p, dict) and isinstance(p.get("barrier"), str) and p["barrier"]}
    for path in barriers:
        if not isinstance(path, str) or path in row_barriers:
            continue
        for inner in sorted(b for b in row_barriers if b.startswith(path + "/")):
            errors.append(f"{name}: opened_barriers path {path!r} has no rows but contains the posed barrier {inner!r}: the legacy "
                          f"drop-all rule would remove the whole unit (use the unit-level path the rows name)")
        for outer in sorted(b for b in row_barriers if path.startswith(b + "/")):
            errors.append(f"{name}: opened_barriers path {path!r} sits inside the posed barrier {outer!r}: list the barrier the rows name, "
                          f"not a part of it")
    seen: dict[tuple, list] = {}
    for i, pose in enumerate(poses):
        label = f"{name} poses[{i}]"
        if not isinstance(pose, dict) or set(pose) not in (set(DOOR_POSE_KEYS), set(DOOR_POSE_KEYS) | {DOOR_SWITCH_KEY}):
            errors.append(f"{label}: needs exactly the keys {', '.join(DOOR_POSE_KEYS)} (and, on a switch row only, {DOOR_SWITCH_KEY})")
            continue
        is_switch = DOOR_SWITCH_KEY in pose
        for field in ("barrier", "clip"):
            if not isinstance(pose[field], str) or not pose[field]:
                errors.append(f"{label}: {field} must be a non-empty string")
        if not isinstance(pose["part"], str) or not isinstance(pose["node"], str):
            errors.append(f"{label}: part and node must be strings (\"\" = the barrier root / the part itself)")
        elif not pose["part"] and pose["node"]:
            errors.append(f"{label}: a node needs a part (part \"\" means the barrier root itself moves)")
        if isinstance(pose["barrier"], str) and pose["barrier"] not in barriers and pose["barrier"] not in lamp_groups \
                and not (pending and not barriers) \
                and not (exception is not None and exception.fullmatch(pose["barrier"])):
            errors.append(f"{label}: barrier {pose['barrier']!r} is not an opened_barriers entry"
                          + (" or a booth assembly root" if exception is not None else "")
                          + " or a lamp group (every row of the barrier a switch row)")
        if isinstance(pose["part"], str) and "frame" in pose["part"].lower():
            errors.append(f"{label}: part {pose['part']!r} contains 'frame': BoothDoorRepairs never switches a frame part off")
        if isinstance(pose["seconds"], bool) or not isinstance(pose["seconds"], (int, float)) \
                or not math.isfinite(pose["seconds"]) or pose["seconds"] < (0 if is_switch else 1e-9):
            errors.append(f"{label}: seconds must be a positive finite number" + (" (a switch row: zero or more)" if is_switch else ""))
        if pose["source"] not in DOOR_SOURCES:
            errors.append(f"{label}: source must be one of {', '.join(DOOR_SOURCES)}")
        if pose["ease"] not in DOOR_EASES:
            errors.append(f"{label}: ease must be one of {', '.join(DOOR_EASES)}")
        elif (pose["source"] == "clip") != (pose["ease"] == "smoothstep"):
            errors.append(f"{label}: ease smoothstep is the stand-in for Mecanim clips and only for them "
                          f"(source {pose['source']!r}, ease {pose['ease']!r})")
        if pose["ease"] == "curve":
            errors.extend(f"{label}: {e}" for e in door_curve_errors(pose["curve"]))
        elif pose["curve"] is not None:
            errors.append(f"{label}: curve must be null unless ease is 'curve'")
        if pose["at"] is not None and not is_finite_vec3(pose["at"]):
            errors.append(f"{label}: at must be null or three finite numbers")
        if pose["source"] == "dotanimator" and pose["clip"] != "DotAnimator":
            errors.append(f"{label}: a dotanimator pose names the clip 'DotAnimator'")
        if pose["source"] == "borrowed" and not str(pose["clip"]).startswith("borrowed from "):
            errors.append(f"{label}: a borrowed pose names its lender: 'borrowed from <barrier>'")
        for state in ("closed", "open"):
            block = pose[state]
            if not isinstance(block, dict) or set(block) != {"position", "euler"} \
                    or not is_finite_vec3(block.get("position")) or not is_finite_vec3(block.get("euler")):
                errors.append(f"{label}: {state} needs position and euler, three finite numbers each")
        if is_switch:
            errors.extend(f"{label}: {e}" for e in door_switch_errors(pose))
        identity = (pose["barrier"], pose["part"], pose["node"])
        at = pose["at"] if is_finite_vec3(pose["at"]) else None
        closed = pose["closed"]["position"] if isinstance(pose["closed"], dict) and is_finite_vec3(pose["closed"].get("position")) else None
        for other_at, other_closed in seen.get(identity, []):
            name = "/".join(x for x in identity if x)
            if at is None and other_at is None:
                # one barrier, one name, no `at`: AirPit's passport leaves reuse names; the closed local position tells the
                # rows apart (the client matches within DOOR_CLOSED_TOLERANCE), so two rows closer than that are one row twice
                if closed is None or other_closed is None or math.dist(closed, other_closed) <= DOOR_CLOSED_TOLERANCE:
                    errors.append(f"{label}: {name} occurs twice and a pose lacks 'at' to tell the instances apart (the closed "
                                  f"positions are within {DOOR_CLOSED_TOLERANCE} m of each other, so they do not tell the rows apart either)")
            elif at is None or other_at is None:
                errors.append(f"{label}: {name} occurs twice and a pose lacks 'at' to tell the instances apart")
            elif math.dist(at, other_at) <= DOOR_AT_TOLERANCE:
                errors.append(f"{label}: duplicate pose for {name} at {at}")
        seen.setdefault(identity, []).append((at, closed))
    by_barrier: dict[str, set] = {}
    for pose in poses:
        if isinstance(pose, dict) and isinstance(pose.get("barrier"), str):
            by_barrier.setdefault(pose["barrier"], set()).add(pose.get("at") is None)
    for barrier, flags in by_barrier.items():
        if len(flags) > 1:
            errors.append(f"{name}: barrier {barrier!r} has poses with and without 'at'; use it on all of them or none")
    if errors or pending:
        return errors
    if len(poses) != len(registry_poses):
        errors.append(f"{name} has {len(poses)} poses, the registry's DoorPoses {len(registry_poses)}")
    for i, (side, reg) in enumerate(zip(poses, registry_poses)):
        if not isinstance(reg, dict):
            errors.append(f"registry DoorPoses[{i}] is not an ArenaDoorPose literal")
            continue
        if side != reg:
            diff = [k for k in (*DOOR_POSE_KEYS, DOOR_SWITCH_KEY) if side.get(k) != reg.get(k)]
            errors.append(f"{name} poses[{i}] ({side['barrier']}/{side['part']}/{side['node']}) differs from the registry in "
                          f"{', '.join(diff)}: sidecar { {k: side[k] for k in diff} }, registry { {k: reg.get(k) for k in diff} }")
    return errors


GATE_SOUND_SCHEMA = 1
GATE_SOUND_ROW_KEYS = ("barrier", "part", "at", "closed_position", "clip", "emitter", "source_volume", "player_volume", "authored_pitch", "pitch",
                       "min_distance", "max_distance", "mixer", "mixer_db", "source_mixer", "origin", "match_distance")
GATE_SOUND_CLIP_KEYS = ("id", "asset", "path_id", "format", "channels", "sample_rate", "seconds", "resource")
GATE_SOUND_MIXER = "ArenaGates"
GATE_SOUND_MIXER_DB = -15.0   # the ArenaGates fader (docs/progress/gate-sounds.md); a row that names no mixer plays at 0 dB


def gate_row_resolves(row: dict, poses: list) -> bool:
    """Does a transform row of the doors sidecar belong to a sound row? The client's rule (GateSoundModel.RowApplies, same as
    extract_gate_sounds.row_resolves): barrier equal, part null or equal, at null or within DOOR_AT_TOLERANCE, closed_position null or
    the closed local position of the part itself (node "") within DOOR_CLOSED_TOLERANCE."""
    for pose in poses:
        if DOOR_SWITCH_KEY in pose or pose["barrier"] != row["barrier"]:
            continue
        if row["part"] is not None and pose["part"] != row["part"]:
            continue
        if row["at"] is not None and not (pose["at"] is not None and math.dist(row["at"], pose["at"]) <= DOOR_AT_TOLERANCE):
            continue
        if row["closed_position"] is not None and not (pose["node"] == "" and math.dist(row["closed_position"], pose["closed"]["position"]) <= DOOR_CLOSED_TOLERANCE):
            continue
        return True
    return False


def gate_sound_errors(map_json: dict, sounds_path: Path, doors_path: Path) -> list[str]:
    """tools/maps/<stem>.gatesounds.json (written by tools/extract/extract_gate_sounds.py rows) against the map descriptor and its doors
    sidecar: schema, the exact key set of every row, finite numbers, the pitch the client applies (1: the pitch is baked into the clip),
    the mixer levels (ArenaGates -15 dB or none), clips that exist, rows that are unique and resolve to a transform row of the doors
    sidecar. A map without the sidecar has no gate sounds; a sidecar without a doors sidecar is an error."""
    name = sounds_path.name
    if not sounds_path.exists():
        return []
    try:
        doc = json.loads(sounds_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{name} is not valid JSON: {exc}"]
    if not isinstance(doc, dict):
        return [f"{name} must be an object"]
    errors: list[str] = []
    if doc.get("schema_version") != GATE_SOUND_SCHEMA:
        errors.append(f"{name}: schema_version must be {GATE_SOUND_SCHEMA}")
    if doc.get("key") != map_json.get("key"):
        errors.append(f"{name}: key {doc.get('key')!r} is not the map's {map_json.get('key')!r}")
    source = doc.get("source")
    scenes = map_json.get("all_scene_names", [])
    gate = source.get("gate_scene") if isinstance(source, dict) else None
    sound = source.get("sound_scene") if isinstance(source, dict) else None
    if not isinstance(gate, dict) or gate.get("scene") not in scenes or type(gate.get("level")) is not int \
            or not isinstance(sound, dict) or type(sound.get("level")) is not int or not isinstance(source.get("arena_version"), str):
        errors.append(f"{name}: source needs arena_version, gate_scene {{scene (a scene of the map), level}} and sound_scene {{level}}")
    mixer = doc.get("mixer")
    if not isinstance(mixer, dict) or mixer.get("name") != GATE_SOUND_MIXER or mixer.get("db") != GATE_SOUND_MIXER_DB:
        errors.append(f"{name}: mixer must be {GATE_SOUND_MIXER} at {GATE_SOUND_MIXER_DB} dB")
    clips = doc.get("clips")
    clip_ids: set[str] = set()
    if not isinstance(clips, list) or not clips:
        errors.append(f"{name}: clips must be a non-empty array")
        clips = []
    for i, clip in enumerate(clips):
        label = f"{name} clips[{i}]"
        if not isinstance(clip, dict) or set(clip) != set(GATE_SOUND_CLIP_KEYS):
            errors.append(f"{label}: needs exactly the keys {', '.join(GATE_SOUND_CLIP_KEYS)}")
            continue
        if not isinstance(clip["id"], str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", clip["id"]) or clip["id"] in clip_ids:
            errors.append(f"{label}: id must be a unique file-safe name")
        clip_ids.add(clip["id"])
        if clip["format"] not in ("PCM16", "Vorbis") or clip["channels"] not in (1, 2) or type(clip["sample_rate"]) is not int \
                or not isinstance(clip["resource"], dict) or set(clip["resource"]) != {"file", "offset", "size"}:
            errors.append(f"{label}: format PCM16 or Vorbis, 1 or 2 channels, an integer sample_rate and resource {{file, offset, size}}")
    rows = doc.get("rows")
    if not isinstance(rows, list) or not rows:
        return errors + [f"{name}: rows must be a non-empty array"]
    try:
        poses = json.loads(doors_path.read_text(encoding="utf-8"))["poses"]
    except (OSError, ValueError, KeyError):
        return errors + [f"{name}: there is no readable {doors_path.name} beside it (every sound row belongs to a door row)"]
    seen: set[tuple] = set()
    for i, row in enumerate(rows):
        label = f"{name} rows[{i}]"
        if not isinstance(row, dict) or set(row) != set(GATE_SOUND_ROW_KEYS):
            errors.append(f"{label}: needs exactly the keys {', '.join(GATE_SOUND_ROW_KEYS)}")
            continue
        problems = []
        if not isinstance(row["barrier"], str) or not row["barrier"]:
            problems.append("barrier must be a non-empty string")
        if row["part"] is not None and not isinstance(row["part"], str):
            problems.append("part must be null (every part), \"\" (the barrier root) or a name")
        for field in ("at", "closed_position"):
            if row[field] is not None and not is_finite_vec3(row[field]):
                problems.append(f"{field} must be null or three finite numbers")
        if not is_finite_vec3(row["emitter"]):
            problems.append("emitter must be three finite numbers")
        for field in ("source_volume", "player_volume"):
            if isinstance(row[field], bool) or not isinstance(row[field], (int, float)) or not math.isfinite(row[field]) or not 0 < row[field] <= 2:
                problems.append(f"{field} must be a number above 0 and at most 2")
        if row["pitch"] != 1.0:
            problems.append("pitch must be 1.0: the client plays every clip at pitch 1, a clip's authored pitch is baked into it (gate_sound_fit.json bake_pitch)")
        if isinstance(row["authored_pitch"], bool) or not isinstance(row["authored_pitch"], (int, float)) or not 0.5 <= row["authored_pitch"] <= 2:
            problems.append("authored_pitch must be a number from 0.5 to 2")
        distances = (row["min_distance"], row["max_distance"])
        if any(isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d) for d in distances) or not 0 < distances[0] < distances[1]:
            problems.append("min_distance and max_distance must be finite numbers with 0 < min < max")
        if row["mixer"] not in (None, GATE_SOUND_MIXER) or row["mixer_db"] != (GATE_SOUND_MIXER_DB if row["mixer"] else 0.0):
            problems.append(f"mixer is null (0 dB) or {GATE_SOUND_MIXER} ({GATE_SOUND_MIXER_DB} dB), and mixer_db says so")
        if row["clip"] not in clip_ids:
            problems.append(f"clip {row['clip']!r} is not in clips")
        if not isinstance(row["origin"], str) or not row["origin"]:
            problems.append("origin must be a non-empty string")
        errors.extend(f"{label}: {p}" for p in problems)
        if problems:
            continue
        identity = (row["barrier"], row["part"], tuple(row["at"]) if row["at"] else None,
                    tuple(row["closed_position"]) if row["closed_position"] else None)
        if identity in seen:
            errors.append(f"{label}: duplicate row for {row['barrier']}/{row['part']}")
        seen.add(identity)
        if not gate_row_resolves(row, poses):
            errors.append(f"{label}: {row['barrier']}/{row['part']} at {row['at']} closed {row['closed_position']} matches no transform row of {doors_path.name}")
    unused = clip_ids - {r.get("clip") for r in rows if isinstance(r, dict)}
    if unused:
        errors.append(f"{name}: clips {sorted(unused)} are used by no row")
    return errors


SCORE_MONITOR_SCHEMA = 1
SCORE_MONITOR_ROW_KEYS = ("scene", "path", "at", "arena_type", "template", "confirmed", "face", "active_in_scene", "prop_scale", "world_size_m",
                          "viewer_yaw")
SCORE_MONITOR_MIRRORED = ("scene", "path", "at", "arena_type", "active_in_scene")   # the five fields ArenaScoreMonitor carries
# type word -> (Arena template, confirmed, face): the table of tools/extract/extract_score_monitors.TYPE_WORDS and of the client's
# ScoreMonitorLayout.FaceOf (a test pins all three). 0, 1, 2 are confirmed by Bowl's TIMER / SCORE / ALIVE prop names; 6 and 7 are inferred from the
# template order; 10 names no template; 13 (Iceberg's two CheckPoint boards) is known but unconfirmed and dark (extract_score_monitors.TYPE_WORDS
# has the census). A word that is not here is refused: an Arena build that adds one needs a human decision.
SCORE_MONITOR_TYPE_WORDS = {
    0: ("MonitorTimer", True, "timer"),
    1: ("MonitorTeamsCommonRoundScore", True, "score"),
    2: ("MonitorAlivePlayers", True, "alive"),
    6: ("MonitorTeamsFinalRoundScore", False, "score"),
    7: ("MonitorPlayerboard", False, "none"),
    10: (None, False, "none"),
    13: (None, False, "none"),
}
# the pose of every ArenaMonitorHolder below its TV prop; ArenaScoreMonitorMount (Shared) mirrors it (ScoreMonitorSidecarTests)
SCORE_MONITOR_MOUNT = {"position": [0.0, 0.0, 0.369285], "rotation": [-0.5, 0.5, 0.5, -0.5], "scale": 0.00054, "size": [1930, 1163], "pivot": [0.5, 0.5]}
SCORE_MONITOR_AT_TOLERANCE = 0.05   # m, ArenaScoreMonitor.AtTolerance: two rows of one path closer than this are one row twice


def score_monitor_errors(map_json: dict, monitors_path: Path, registry_rows) -> list[str]:
    """tools/maps/<stem>.monitors.json (written by tools/extract/extract_score_monitors.py) against the map descriptor and the registry's
    ScoreMonitors: schema 1, the source block, the shared mount pose, the exact key set of every row, scenes the map imports, finite positions,
    a known type word with its template / confirmed / face, rows that are unique, a canvas size that fits prop_scale, and the same rows in the
    same order with the same scene, path, at, arena_type and active_in_scene on both sides. A map without the sidecar must have no ScoreMonitors."""
    name = monitors_path.name
    registry_rows = registry_rows or []
    if not monitors_path.exists():
        return [f"registry ScoreMonitors has {len(registry_rows)} entr{'y' if len(registry_rows) == 1 else 'ies'} but {name} does not exist"] \
            if registry_rows else []
    try:
        doc = json.loads(monitors_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{name} is not valid JSON: {exc}"]
    if not isinstance(doc, dict):
        return [f"{name} must be an object"]
    errors: list[str] = []
    if doc.get("schema_version") != SCORE_MONITOR_SCHEMA:
        errors.append(f"{name}: schema_version must be {SCORE_MONITOR_SCHEMA}")
    if doc.get("key") != map_json.get("key"):
        errors.append(f"{name}: key {doc.get('key')!r} is not the map's {map_json.get('key')!r}")
    scenes = map_json.get("all_scene_names", [])
    source = doc.get("source")
    read = source.get("scenes") if isinstance(source, dict) else None
    read_names = []
    if not isinstance(read, list) or not read or any(
            not isinstance(e, dict) or set(e) != {"scene", "level"} or e["scene"] not in scenes or type(e["level"]) is not int for e in read) \
            or not isinstance(source.get("arena_version"), str) or not isinstance(source.get("tool"), str):
        errors.append(f"{name}: source needs arena_version, tool and scenes [{{scene (a scene of the map), level (int)}}, ...]")
    else:
        read_names = [e["scene"] for e in read]
    if doc.get("mount") != SCORE_MONITOR_MOUNT:
        errors.append(f"{name}: mount must be the shared holder pose {SCORE_MONITOR_MOUNT}")
    rows = doc.get("monitors")
    if not isinstance(rows, list) or not rows:
        return errors + [f"{name}: monitors must be a non-empty array"]
    identities: list[tuple] = []
    for i, row in enumerate(rows):
        label = f"{name} monitors[{i}]"
        if not isinstance(row, dict) or set(row) != set(SCORE_MONITOR_ROW_KEYS):
            errors.append(f"{label}: needs exactly the keys {', '.join(SCORE_MONITOR_ROW_KEYS)}")
            continue
        problems = []
        if not isinstance(row["scene"], str) or row["scene"] not in scenes or (read_names and row["scene"] not in read_names):
            problems.append("scene must be a scene of the map that source.scenes lists")
        if not is_hierarchy_path(row["path"]):
            problems.append("path must be a hierarchy path (no empty segment)")
        if not is_finite_vec3(row["at"]):
            problems.append("at must be three finite numbers")
        word = row["arena_type"]
        if type(word) is not int or word not in SCORE_MONITOR_TYPE_WORDS:
            problems.append(f"arena_type must be one of {sorted(SCORE_MONITOR_TYPE_WORDS)}")
        elif (row["template"], row["confirmed"], row["face"]) != SCORE_MONITOR_TYPE_WORDS[word]:
            problems.append(f"template, confirmed and face of the type word {word} must be {SCORE_MONITOR_TYPE_WORDS[word]}")
        if type(row["active_in_scene"]) is not bool:
            problems.append("active_in_scene must be a boolean")
        scale = row["prop_scale"]
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(scale) or not 0 < scale <= 100:
            problems.append("prop_scale must be a number above 0 and at most 100")
        else:
            expected = [SCORE_MONITOR_MOUNT["size"][0] * SCORE_MONITOR_MOUNT["scale"] * scale, SCORE_MONITOR_MOUNT["size"][1] * SCORE_MONITOR_MOUNT["scale"] * scale]
            size = row["world_size_m"]
            if not isinstance(size, list) or len(size) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in size) \
                    or any(abs(a - b) > 0.002 for a, b in zip(size, expected)):
                problems.append(f"world_size_m must be the canvas size for prop_scale {scale}: about {[round(v, 3) for v in expected]}")
        yaw = row["viewer_yaw"]
        if isinstance(yaw, bool) or not isinstance(yaw, (int, float)) or not math.isfinite(yaw) or not 0 <= yaw < 360:
            problems.append("viewer_yaw must be a number from 0 up to (not including) 360")
        errors.extend(f"{label}: {p}" for p in problems)
        if problems:
            continue
        for scene_name, path, at in identities:
            if scene_name == row["scene"] and path == row["path"] and math.dist(at, row["at"]) <= SCORE_MONITOR_AT_TOLERANCE:
                errors.append(f"{label}: duplicate row for {row['scene']} {row['path']} at {row['at']}")
        identities.append((row["scene"], row["path"], row["at"]))
    if errors or (map_json.get("key") in PENDING_MIRROR_KEYS and not registry_rows):
        return errors
    if len(rows) != len(registry_rows):
        errors.append(f"{name} has {len(rows)} monitors, the registry's ScoreMonitors {len(registry_rows)}")
    for i, (side, reg) in enumerate(zip(rows, registry_rows)):
        if not isinstance(reg, dict):
            errors.append(f"registry ScoreMonitors[{i}] is not an ArenaScoreMonitor literal")
            continue
        mirrored = {k: side[k] for k in SCORE_MONITOR_MIRRORED}
        if mirrored != reg:
            diff = [k for k in SCORE_MONITOR_MIRRORED if mirrored[k] != reg.get(k)]
            errors.append(f"{name} monitors[{i}] ({side['scene']} {side['path']}) differs from the registry in {', '.join(diff)}: "
                          f"sidecar { {k: mirrored[k] for k in diff} }, registry { {k: reg.get(k) for k in diff} }")
    return errors


LEVEL_BORDER_SCHEMA = 1
LEVEL_BORDER_ROW_KEYS = ("path", "layer", "active", "enabled", "is_trigger", "center", "size", "rotation", "aabb")
LEVEL_BORDER_LAYER = 29          # EFT's LevelBorder layer: LevelBorderBoxRepairs raises the walls on it (always the number 29, the kept cubes' own layer)
LEVEL_BORDER_AABB_TOLERANCE = 0.002   # m: the sidecar rounds every number to 4 digits, the AABB is recomputed from the rounded box
LEVEL_BORDER_UNIT_TOLERANCE = 5e-5    # the rotation quaternion is rounded to 6 digits


def border_box_aabb(center: list, size: list, rotation: list) -> tuple[list, list]:
    """World AABB of an oriented box (centre, full size, unit quaternion x y z w): the half extent along axis i is sum_j |R[i][j]| * size[j] / 2.
    The same arithmetic as LevelBorderBoxModel.WorldBounds in the client."""
    x, y, z, w = rotation
    r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
         (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
         (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
    half = [sum(abs(r[i][j]) * size[j] for j in range(3)) / 2 for i in range(3)]
    return [center[i] - half[i] for i in range(3)], [center[i] + half[i] for i in range(3)]


def level_border_errors(map_json: dict, borders_path: Path, registry_rows) -> list[str]:
    """tools/maps/<stem>.borders.json (written by tools/extract/extract_level_borders.py) against the map descriptor and the registry's
    LevelBorderBoxes: schema 1, the key, a scene of the map as source, the exact key set of every row, unique hierarchy paths, rows the client can raise as
    solid layer-29 walls (active, enabled, no trigger), finite positive sizes, unit rotations, an AABB and bounds that follow from the box, and the same
    rows in the same order with the same centre, size and rotation on both sides. A map without the sidecar must have no LevelBorderBoxes."""
    name = borders_path.name
    registry_rows = registry_rows or []
    if not borders_path.exists():
        return [f"registry LevelBorderBoxes has {len(registry_rows)} entr{'y' if len(registry_rows) == 1 else 'ies'} but {name} does not exist"] \
            if registry_rows else []
    try:
        doc = json.loads(borders_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{name} is not valid JSON: {exc}"]
    if not isinstance(doc, dict):
        return [f"{name} must be an object"]
    errors: list[str] = []
    if doc.get("schema") != LEVEL_BORDER_SCHEMA:
        errors.append(f"{name}: schema must be {LEVEL_BORDER_SCHEMA}")
    if doc.get("key") != map_json.get("key"):
        errors.append(f"{name}: key {doc.get('key')!r} is not the map's {map_json.get('key')!r}")
    if doc.get("source_scene") not in map_json.get("all_scene_names", []):
        errors.append(f"{name}: source_scene {doc.get('source_scene')!r} is not a scene of the map")
    rows = doc.get("rows")
    if not isinstance(rows, list) or not rows:
        return errors + [f"{name}: rows must be a non-empty array"]
    if doc.get("count") != len(rows):
        errors.append(f"{name}: count {doc.get('count')!r} is not the number of rows {len(rows)}")
    paths: set = set()
    low, high = [math.inf] * 3, [-math.inf] * 3
    usable = True
    for i, row in enumerate(rows):
        label = f"{name} rows[{i}]"
        if not isinstance(row, dict) or set(row) != set(LEVEL_BORDER_ROW_KEYS):
            errors.append(f"{label}: needs exactly the keys {', '.join(LEVEL_BORDER_ROW_KEYS)}")
            usable = False
            continue
        problems = []
        if not is_hierarchy_path(row["path"]):
            problems.append("path must be a hierarchy path (no empty segment)")
        elif row["path"] in paths:
            problems.append(f"duplicate path {row['path']!r}")
        else:
            paths.add(row["path"])
        if row["layer"] != LEVEL_BORDER_LAYER or type(row["layer"]) is not int:
            problems.append(f"layer must be {LEVEL_BORDER_LAYER}")
        if row["active"] is not True or row["enabled"] is not True or row["is_trigger"] is not False:
            problems.append("a row the client raises must be active, enabled and not a trigger")
        center, size, rotation, aabb = row["center"], row["size"], row["rotation"], row["aabb"]
        if not is_finite_vec3(center):
            problems.append("center must be three finite numbers")
        if not is_finite_vec3(size) or min(size) <= 0:
            problems.append("size must be three finite positive numbers")
        if not isinstance(rotation, list) or len(rotation) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in rotation) \
                or abs(math.sqrt(sum(v * v for v in rotation)) - 1) > LEVEL_BORDER_UNIT_TOLERANCE:
            problems.append("rotation must be a unit quaternion x y z w")
        if not isinstance(aabb, list) or len(aabb) != 2 or not is_finite_vec3(aabb[0]) or not is_finite_vec3(aabb[1]) \
                or any(a > b for a, b in zip(aabb[0], aabb[1])):
            problems.append("aabb must be [min, max], two finite 3-vectors")
        errors.extend(f"{label}: {p}" for p in problems)
        if problems:
            usable = False
            continue
        want = border_box_aabb(center, size, rotation)
        if any(abs(a - b) > LEVEL_BORDER_AABB_TOLERANCE for a, b in zip(aabb[0] + aabb[1], want[0] + want[1])):
            errors.append(f"{label}: aabb {aabb} does not follow from the box (expected about {[[round(v, 4) for v in side] for side in want]})")
            usable = False
        for k in range(3):
            low[k], high[k] = min(low[k], aabb[0][k]), max(high[k], aabb[1][k])
    if usable and doc.get("bounds") != [low, high]:
        errors.append(f"{name}: bounds {doc.get('bounds')} are not the union of the row AABBs {[low, high]}")
    if errors:
        return errors
    if len(rows) != len(registry_rows):
        errors.append(f"{name} has {len(rows)} rows, the registry's LevelBorderBoxes {len(registry_rows)}")
    for i, (side, reg) in enumerate(zip(rows, registry_rows)):
        if not isinstance(reg, dict):
            errors.append(f"registry LevelBorderBoxes[{i}] is not an ArenaBorderBox literal")
            continue
        mirrored = {k: side[k] for k in ("center", "size", "rotation")}
        if mirrored != reg:
            diff = [k for k in mirrored if mirrored[k] != reg.get(k)]
            errors.append(f"{name} rows[{i}] ({side['path']}) differs from the registry in {', '.join(diff)}: "
                          f"sidecar { {k: mirrored[k] for k in diff} }, registry { {k: reg.get(k) for k in diff} }")
    return errors


def check_map_against_registry_entry(
    map_json: dict, registry_args: dict, ref_scope: dict, map_path: Path, cs_var_name: str, errors: list
) -> None:
    where = f"{map_path.name} vs ArenaMapRegistry.{cs_var_name}"
    errors.extend(f"{where}: {error}" for error in background_scene_errors(map_json, registry_args, ref_scope))
    errors.extend(f"{where}: {error}" for error in bake_input_errors(map_json))
    errors.extend(f"{where}: {error}" for error in shader_fallback_errors(map_json))
    errors.extend(f"{where}: {error}" for error in emission_cap_errors(map_json))
    check_field(errors, where, "emission_cap", map_json.get("emission_cap", 0), resolve(registry_args.get("EmissionCap", 0), ref_scope))
    check_field(errors, where, "emission_floor", map_json.get("emission_floor", 0), resolve(registry_args.get("EmissionFloor", 0), ref_scope))
    errors.extend(f"{where}: {error}" for error in local_emission_cap_errors(map_json, registry_args.get("LocalEmissionCaps")))
    errors.extend(f"{where}: {error}" for error in puddle_errors(map_json))
    errors.extend(f"{where}: {error}" for error in native_water_errors(map_json, registry_args))
    errors.extend(f"{where}: {error}" for error in arealight_errors(map_json, registry_args))
    errors.extend(f"{where}: {error}" for error in native_grass_errors(map_json, registry_args))
    check_field(errors, where, "puddle_water_material_names", map_json.get("puddle_water_material_names", []),
                resolve(registry_args.get("PuddleWaterMaterialNames", []), ref_scope))
    check_field(errors, where, "puddle_extra_surfaces", map_json.get("puddle_extra_surfaces", []),
                resolve(registry_args.get("PuddleExtraSurfaces", []), ref_scope))
    errors.extend(f"{where}: {error}" for error in lamp_fill_errors(map_json))
    check_field(errors, where, "lamp_fill", map_json.get("lamp_fill"), registry_args.get("LampFill"))
    errors.extend(f"{where}: {error}" for error in door_pose_errors(
        map_json, map_path.with_name(f"{map_path.stem}.doors.json"), registry_args.get("DoorPoses")))
    errors.extend(f"{where}: {error}" for error in gate_sound_errors(
        map_json, map_path.with_name(f"{map_path.stem}.gatesounds.json"), map_path.with_name(f"{map_path.stem}.doors.json")))
    errors.extend(f"{where}: {error}" for error in score_monitor_errors(
        map_json, map_path.with_name(f"{map_path.stem}.monitors.json"), registry_args.get("ScoreMonitors")))
    errors.extend(f"{where}: {error}" for error in level_border_errors(
        map_json, map_path.with_name(f"{map_path.stem}.borders.json"), registry_args.get("LevelBorderBoxes")))
    check_field(errors, where, "shader_fallback_names", map_json.get("shader_fallback_names", []),
                resolve(registry_args.get("ShaderFallbackNames", []), ref_scope))
    for json_field, cs_field in (("opened_barriers", "OpenedBarriers"), ("navmesh_bake_exclusions", "NavMeshBakeExclusions"),
                                 ("bake_bounds", "BakeBounds"), ("navmesh_bake_layers", "NavMeshBakeLayers"),
                                 ("authored_borders", "AuthoredBorders"), ("start_gates", "StartGates"),
                                 ("held_gates", "HeldGates")):
        check_field(errors, where, json_field, map_json.get(json_field, []), resolve(registry_args.get(cs_field, []), ref_scope))
    check_field(errors, where, "restored_shadow_caster_roots",
                map_json.get("restored_shadow_caster_roots", []),
                resolve(registry_args.get("RestoredShadowCasterRoots", []), ref_scope))
    check_field(errors, where, "distant_shadow_caster_paths",
                map_json.get("distant_shadow_caster_paths", []),
                resolve(registry_args.get("DistantShadowCasterPaths", []), ref_scope))
    dust = map_json.get("dust")
    check_field(errors, where, "dust", dust, registry_args.get("Dust"))
    if dust is not None:
        if not isinstance(dust, dict):
            errors.append(f"{where}: dust must be an object")
        else:
            if dust.get("scene") not in map_json.get("all_scene_names", []):
                errors.append(f"{where}: dust scene must belong to the map")
            if not isinstance(dust.get("path"), str) or not dust["path"]:
                errors.append(f"{where}: dust path must be nonempty")
            for name in ("time_speed", "size", "uv_tile_padding"):
                value = dust.get(name)
                if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    errors.append(f"{where}: dust {name} must be finite and nonnegative")
            if type(dust.get("quad_tile_set_side")) is not int or dust["quad_tile_set_side"] < 1:
                errors.append(f"{where}: dust quad_tile_set_side must be a positive integer")
            for name in ("bounds_center", "bounds_extents"):
                values = dust.get(name)
                if not isinstance(values, list) or len(values) != 3 or any(
                    not isinstance(value, (int, float)) or not math.isfinite(value)
                    or (name == "bounds_extents" and value <= 0) for value in values):
                    errors.append(f"{where}: dust {name} requires three finite values (positive extents)")
    for json_field, cs_field in JSON_TO_CS_FIELD.items():
        if json_field not in map_json:
            errors.append(f"{where}: {map_path.name} is missing field {json_field!r}")
            continue
        if cs_field not in registry_args:
            errors.append(f"{where}: ArenaMapDescriptor.cs's {cs_var_name} entry is missing argument {cs_field!r}")
            continue
        actual = resolve(registry_args[cs_field], ref_scope, local_consts=None)
        check_field(errors, where, json_field, map_json[json_field], actual)

    key = map_json.get("key", "")
    for field, expected in {
        "PresetBundleKey": f"maps/{key}_preset.bundle",
        "PresetAssetName": f"{key}.scenespreset.asset",
        "ScenesBundleKey": f"{key}/{key}_scenes.bundle",
        "NavMeshBundleKey": f"{key}/{key}_navmesh.bundle",
    }.items():
        actual = resolve(registry_args.get(field), ref_scope, local_consts=None)
        check_field(errors, where, field, expected, actual)


def registry_entries(text: str) -> dict[str, dict]:
    clean = strip_line_comments(text)
    names = re.findall(r"ArenaMapDescriptor\s+(\w+)\s*=\s*new\s*\(", clean)
    if not names or len(names) != len(set(names)):
        fail("registry descriptor declarations are absent or duplicated")
    return {name: extract_named_args(clean, rf"ArenaMapDescriptor\s+{re.escape(name)}\s*=\s*new\s*")
            for name in names}


# Bowl joined with PLAN-BOWL item 8 (2026-10-18) and shipped with 0.3.0; Iceberg joined with PLAN-ICEBERG item 12 (2026-10-30), registered and
# staged on feature/iceberg, not released yet (its bundles wait for the first Unity build).
# Autoservice joined with PLAN-AUTOSERVICE item 12 (2026-11-11) in the same state (its bundles wait for U1, item 13).
# Yard joined with PLAN-YARD item 15 (2026-11-21) in the same state (bundles at item 16, key at item 17).
# Prison and RailwayStation joined with umbrella S3 of PLAN-1.0.0 (2026-11-28), the lock-step promotion of release 1.0.0 (their bundles and keys come with the first staging).
RELEASE_MAP_NAMES = ("Equator", "Bay5", "AirPit", "Bowl", "Iceberg", "AutoService", "Yard", "Prison", "RailwayStation")
RELEASE_MAP_KEYS = ("arena_equator", "arena_bay5", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_prison", "arena_railwaystation")
# Released maps that have NO spectator crowd (Iceberg, and since the promotion of release 1.0.0, 2026-11-28, Prison and Railway Station: decided crowdless in PLAN-1.0.0; Iceberg alone since Autoservice's crowd, PLAN-AUTOSERVICE phase C, 2026-11-11; PLAN-ICEBERG "No spectator crowd and no murmur bed", 2026-10-30: Iceberg's scenes hold no crowd objects,
# only 12 FansAmbient sound entries). They get no spectators/<key>/ package and no crowd murmur: everything that would otherwise demand a crowd
# for every released map (the packer's rules and required files, the distribution validator) reads this one list; the crowd maps themselves are
# extract_spectator.MAP_SCENES, and tools/tests/test_crowdless_maps.py pins that both sets partition the release and that the client's
# ArenaSpectators.DesignScene returns null for exactly these keys. Adding a map here is a decision, never a way around a missing package.
CROWDLESS_MAP_KEYS = ("arena_iceberg", "arena_prison", "arena_railwaystation")
# Maps with a native sea-water package, the ONE list validate_distribution (WATER_MAP_KEYS: the exact file set under water/), the packer (the required
# files of the map's part) and the extractor's table (extract_water.MAPS, pinned by tools/tests/test_water_extraction.py) agree on. native_water_errors
# makes every sidecar's has_native_water and every descriptor's HasNativeWater equal to membership here. Bay5's harbor (2026-09-28) and Iceberg's sea
# (2026-10-31) and Prison's sea (2026-11-28); Equator, AirPit, Bowl and Railway Station have no sea mesh. Adding a map is a decision with an export (extract_water.py --map), a csproj row and a host look.
NATIVE_WATER_MAP_KEYS = ("arena_bay5", "arena_iceberg", "arena_prison")
# Maps with Arena grass that ships as the additional grass bundle bundles/<key>_grass.bundle (the project's grass pack, AMPB-encrypted with the map's
# own key; user decision 2026-11-21 "das gras als zusaetzliches bundle ausliefern, standardmaessig an. auf alle maps anwenden"). The ONE list
# validate_distribution (GRASS_MAP_KEYS: a grass bundle exists for exactly these maps), validate_port (the staged copy against work/build/grass),
# the packer (the file of the map's part) and the grass pack tool agree on; native_grass_errors makes every sidecar's has_native_grass and every
# descriptor's HasNativeGrass equal to membership here. Equator, Bay5, AirPit and Chop Shop have no Arena grass. Registry order (Prison and Railway Station joined with release 1.0.0).
NATIVE_GRASS_MAP_KEYS = ("arena_bowl", "arena_iceberg", "arena_yard", "arena_prison", "arena_railwaystation")
# Maps whose imported scenes hold Arena AreaLight components that ship as the area-light package arealights/<key>/arealights.json (extract_arealights.py;
# release 1.0.0, user decision 2026-11-29: every shipped map that has them, the released maps included, on by default). The ONE list validate_distribution
# (the exact file set under arealights/), the packer (the file of the map's part) and the extractor's table (extract_arealights.SCENES, pinned by
# tools/tests/test_arealights_flag.py) agree on; arealight_errors makes every sidecar's has_area_lights and every descriptor's HasAreaLights equal to
# membership here. Registry order. Bay5 and Prison have none (no file, no flag, no keys).
AREALIGHT_MAP_KEYS = ("arena_equator", "arena_airpit", "arena_bowl", "arena_iceberg", "arena_autoservice", "arena_yard", "arena_railwaystation")


def registry_membership_errors(text: str, entries: dict) -> list[str]:
    clean = strip_line_comments(text)
    errors = []
    for array, expected in (("Catalog", set(entries)), ("All", set(RELEASE_MAP_NAMES))):
        match = re.search(r"IReadOnlyList<ArenaMapDescriptor>\s+" + array + r"\s*=\s*new\[\]\s*\{([^}]+)\}", clean, re.S)
        if not match:
            errors.append(f"ArenaMapRegistry.{array} membership array could not be parsed")
            continue
        names = [part.strip() for part in match.group(1).split(",") if part.strip()]
        if len(names) != len(set(names)):
            errors.append(f"ArenaMapRegistry.{array} contains duplicate entries")
        if set(names) != expected:
            errors.append(f"ArenaMapRegistry.{array} membership differs: "
                          f"missing={sorted(expected - set(names))}, unknown={sorted(set(names) - expected)}")
        if not set(names) <= set(entries):
            errors.append(f"ArenaMapRegistry.{array} references undeclared maps")
    return errors


def registry_identity_errors(entries: dict, ref_scope: dict) -> list[str]:
    errors = []
    for field in ("Key", "IdField", "ScriptsSceneName", "InfiltrationName"):
        seen = {}
        for name, entry in entries.items():
            value = resolve(entry.get(field), ref_scope)
            if not isinstance(value, str) or not value:
                errors.append(f"{name}: {field} is missing or invalid")
                continue
            normalized = value.casefold()
            if normalized in seen:
                errors.append(f"duplicate registry {field}: {seen[normalized]} / {name}")
            seen[normalized] = name
            if field == "Key" and not re.fullmatch(r"arena_[a-z0-9_]+", value):
                errors.append(f"{name}: invalid map key {value!r}")
            if field == "IdField" and not re.fullmatch(r"[0-9a-f]{24}", value):
                errors.append(f"{name}: IdField must be 24 lowercase hexadecimal characters")
    for name, entry in entries.items():
        scenes = resolve(entry.get("AllSceneNames"), ref_scope)
        script = resolve(entry.get("ScriptsSceneName"), ref_scope)
        if not isinstance(scenes, list) or not scenes or scenes[0] != script:
            errors.append(f"{name}: Scripts scene must be first in AllSceneNames")
        elif len(scenes) != len(set(scenes)):
            errors.append(f"{name}: duplicate AllSceneNames")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps-dir", type=Path, default=REPO / "tools" / "maps")
    args = parser.parse_args()

    errors: list[str] = []

    if not DESCRIPTOR_CS.exists():
        fail(f"{DESCRIPTOR_CS} does not exist")
    if not EQUATOR_LOCATION_CS.exists():
        fail(f"{EQUATOR_LOCATION_CS} does not exist")
    if not ARENA_PATHS_CS.exists():
        fail(f"{ARENA_PATHS_CS} does not exist")

    descriptor_text = DESCRIPTOR_CS.read_text(encoding="utf-8")
    equator_location_text = EQUATOR_LOCATION_CS.read_text(encoding="utf-8")
    arena_paths_text = ARENA_PATHS_CS.read_text(encoding="utf-8")

    # Build the reference-resolution scope: ArenaEquatorLocation's consts + its AllSceneNames array
    # (whose own elements are bare identifiers referencing its OTHER consts -- resolved in two
    # passes since Python dict comprehension can't see later entries while building earlier ones).
    equator_consts = extract_string_consts(equator_location_text)
    all_scene_names_raw = extract_string_array_const(equator_location_text, "AllSceneNames")
    if all_scene_names_raw is None:
        fail(f"{EQUATOR_LOCATION_CS}: could not find 'public static readonly string[] AllSceneNames'")
    resolved_scene_names = []
    for x in all_scene_names_raw:
        if isinstance(x, tuple) and x[0] == "localref":
            if x[1] not in equator_consts:
                fail(f"{EQUATOR_LOCATION_CS}: AllSceneNames references unknown sibling const {x[1]!r}")
            resolved_scene_names.append(equator_consts[x[1]])
        elif isinstance(x, str):
            resolved_scene_names.append(x)
        else:
            fail(f"{EQUATOR_LOCATION_CS}: unexpected AllSceneNames element {x!r}")
    equator_consts["AllSceneNames"] = resolved_scene_names
    ref_scope = {"ArenaEquatorLocation": equator_consts}

    entries = registry_entries(descriptor_text)
    errors.extend(f"PENDING_MIRROR_KEYS lists {key}, which is a released map: its sidecars are mirrored by the registry now, remove it"
                  for key in PENDING_MIRROR_KEYS if key in RELEASE_MAP_KEYS)
    errors.extend(registry_membership_errors(descriptor_text, entries))
    errors.extend(registry_identity_errors(entries, ref_scope))
    registry_by_key = {resolve(entry.get("Key"), ref_scope): (name, entry) for name, entry in entries.items()}
    maps_dir: Path = args.maps_dir
    paths = map_descriptor_paths(maps_dir)
    if not paths:
        fail(f"no map descriptors found in {maps_dir}")
    map_keys = set()
    for path in paths:
        data = load_map(path)
        key = data.get("key")
        if not isinstance(key, str):
            errors.append(f"{path.name}: missing map key")
            continue
        if key in map_keys:
            errors.append(f"duplicate map descriptor key {key}")
        map_keys.add(key)
        if path.stem != key.removeprefix("arena_"):
            errors.append(f"{path.name}: descriptor filename does not match key {key}")
        if key not in registry_by_key:
            errors.append(f"{path.name}: map {key} has no runtime registry descriptor")
            continue
        name, entry = registry_by_key[key]
        check_map_against_registry_entry(data, entry, ref_scope, path, name, errors)
        fog = data.get("fog_color")
        if not isinstance(fog, list) or len(fog) != 3 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in fog
        ):
            errors.append(f"{path.name}: fog_color must contain three finite numbers")
    for missing in sorted(set(registry_by_key) - map_keys):
        errors.append(f"runtime registry map {missing} has no tools/maps JSON descriptor")
    for doors in sorted(maps_dir.glob("*.doors.json")):
        if not (maps_dir / f"{doors.name.removesuffix('.doors.json')}.json").exists():
            errors.append(f"{doors.name}: no tools/maps descriptor {doors.name.removesuffix('.doors.json')}.json beside it")

    for sounds in sorted(maps_dir.glob("*.gatesounds.json")):
        if not (maps_dir / f"{sounds.name.removesuffix('.gatesounds.json')}.json").exists():
            errors.append(f"{sounds.name}: no tools/maps descriptor {sounds.name.removesuffix('.gatesounds.json')}.json beside it")
    for key in RELEASE_MAP_KEYS:
        stem = key.removeprefix("arena_")
        if (maps_dir / f"{stem}.json").exists() and not (maps_dir / f"{stem}.gatesounds.json").exists():
            errors.append(f"{stem}.gatesounds.json is missing: every released map has gate sounds (tools/extract/extract_gate_sounds.py rows)")

    for monitors in sorted(maps_dir.glob("*.monitors.json")):
        if not (maps_dir / f"{monitors.name.removesuffix('.monitors.json')}.json").exists():
            errors.append(f"{monitors.name}: no tools/maps descriptor {monitors.name.removesuffix('.monitors.json')}.json beside it")
    for key in RELEASE_MAP_KEYS:
        stem = key.removeprefix("arena_")
        if (maps_dir / f"{stem}.json").exists() and not (maps_dir / f"{stem}.monitors.json").exists():
            errors.append(f"{stem}.monitors.json is missing: every released map has score monitors (tools/extract/extract_score_monitors.py)")

    for borders in sorted(maps_dir.glob("*.borders.json")):
        if not (maps_dir / f"{borders.name.removesuffix('.borders.json')}.json").exists():
            errors.append(f"{borders.name}: no tools/maps descriptor {borders.name.removesuffix('.borders.json')}.json beside it")

    equator_json_path = maps_dir / "equator.json"
    if not equator_json_path.exists():
        fail(f"{equator_json_path} does not exist")
    equator_map = load_map(equator_json_path)

    # 3) tools/maps/equator.json vs ArenaPaths.cs's EquatorDefault() (the Editor-assembly fallback
    #    used when -mapDescriptor is omitted — Bay5 has no equivalent by design, see module doc).
    # EquatorDefault() builds an ArenaMapDescriptorData object initializer (`field = value,`), not
    # a constructor call (`Field: value,`) — its own small parse, inline below rather than reusing
    # extract_named_args()/parse_cs_value()'s constructor-call assumptions.
    obj_m = re.search(r"static ArenaMapDescriptorData EquatorDefault\(\)\s*\{.*?return new ArenaMapDescriptorData\s*\{", arena_paths_text, re.S)
    if not obj_m:
        fail(f"{ARENA_PATHS_CS}: could not find 'return new ArenaMapDescriptorData {{' inside EquatorDefault()")
    start = obj_m.end()
    depth = 1
    i = start
    while i < len(arena_paths_text) and depth > 0:
        if arena_paths_text[i] == "{":
            depth += 1
        elif arena_paths_text[i] == "}":
            depth -= 1
        i += 1
    body = strip_line_comments(arena_paths_text[start : i - 1])

    equator_default = {}
    for part in split_top_level_args(body):
        part = part.strip()
        if not part:
            continue
        km = re.match(r"^(\w+)\s*=\s*(.*)$", part, re.S)
        if not km:
            fail(f"{ARENA_PATHS_CS}: EquatorDefault() field fragment doesn't match 'name = value': {part!r}")
        equator_default[km.group(1)] = parse_cs_value(km.group(2))

    equator_default_field_map = {
        "key": "key", "id_field": "id_field", "scripts_scene_name": "scripts_scene_name",
        "all_scene_names": "all_scene_names", "infiltration_name": "infiltration_name",
        "locale_name": "locale_name", "locale_description": "locale_description",
        "icon_x": "icon_x", "icon_y": "icon_y", "template_key": "template_key",
        "db_base_json_path": "db_base_json_path",
    }
    arena_paths_consts = extract_string_consts(arena_paths_text)

    where = f"{equator_json_path.name} vs ArenaPaths.cs's EquatorDefault()"
    for json_field, py_field in equator_default_field_map.items():
        if json_field not in equator_map:
            errors.append(f"{where}: {equator_json_path.name} is missing field {json_field!r}")
            continue
        if py_field not in equator_default:
            errors.append(f"{where}: EquatorDefault() is missing field {py_field!r}")
            continue
        actual = resolve(equator_default[py_field], ref_scope, local_consts=arena_paths_consts)
        check_field(errors, where, json_field, equator_map[json_field], actual)
    # fog_color: float[] — checked separately (approximate-equal, not exact) since JSON stores
    # more decimal places than the C# float literal source might round-trip identically.
    if "fog_color" in equator_map and "fog_color" in equator_default:
        expected = equator_map["fog_color"]
        actual = equator_default["fog_color"]
        if not (isinstance(actual, list) and len(actual) == 3 and all(
            abs(float(a) - float(e)) < 1e-4 for a, e in zip(actual, expected)
        )):
            errors.append(f"{where}: fog_color mismatch — expected {expected!r}, got {actual!r}")

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        print(f"\n{len(errors)} descriptor mismatch(es) found.", file=sys.stderr)
        return 1

    print(
        f"OK — {len(paths)} tools/maps descriptors, all {len(entries)} catalog registry entries, "
        "release All membership, and ArenaPaths.cs's EquatorDefault() all agree."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
