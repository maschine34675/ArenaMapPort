"""Generate local-only Arena DynamicMaps plans from extracted geometry.

No game data ships with this tool. Install requirements in a dedicated venv.
The drawing is a cartographic approximation, not a navigation or collision mesh.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np
from shapely import GeometryCollection, LineString, Point, Polygon, box, make_valid, set_precision
from shapely import STRtree, points, shortest_line, get_point, get_coordinates
from shapely.ops import unary_union


LEGACY_NORTH_ARROW = '<path fill="#d6b56d" d="M5,2 L3.8,5 L5,4.3 L6.2,5 Z"/>'
# Paths keep the N visible in Unity.VectorGraphics without font/text support.
# The gold half points to world +Z (SVG up); this is not the live player marker.
NORTH_MARKER_SVG = '''<g id="arena-north-marker">
<path fill="#151c24" d="M2,0.5 H8 V10 H2 Z"/>
<path fill="#f1eee5" d="M3.7,3.7 V1 H4.3 L5.7,2.8 V1 H6.3 V3.7 H5.7 L4.3,1.9 V3.7 Z"/>
<path fill="#d6b56d" d="M5,4.4 L3.5,7.2 H6.5 Z"/>
<path fill="#697783" d="M5,9.3 L3.5,7.2 H6.5 Z"/>
</g>'''


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_mesh(path):
    raw = Path(path).read_bytes()
    if len(raw) < 16:
        raise ValueError(f"Truncated mesh: {path}")
    magic, version, count, mask, index_format, sub_count = struct.unpack_from("<4sIIHBB", raw)
    if magic != b"AMPM" or version != 1 or index_format not in (0, 1) or not mask & 1 or mask >> 12:
        raise ValueError(f"Unsupported mesh: {path}")
    floats = 3 + (3 if mask & 2 else 0) + (4 if mask & 4 else 0) + (4 if mask & 8 else 0)
    floats += sum(2 for bit in range(4, 12) if mask & (1 << bit))
    offset = 16 + count * floats * 4
    end = offset + sub_count * 9
    stride = 2 if index_format == 0 else 4
    if end > len(raw) or (len(raw) - end) % stride:
        raise ValueError(f"Truncated mesh channels: {path}")
    vertices = np.frombuffer(raw, "<f4", count * 3, 16).reshape(-1, 3).astype(float)
    indices = np.frombuffer(raw, "<u2" if stride == 2 else "<u4", offset=end)
    if not np.isfinite(vertices).all():
        raise ValueError(f"Non-finite vertices: {path}")
    triangles = []
    for i in range(sub_count):
        start, length, topology = struct.unpack_from("<IIB", raw, offset + i * 9)
        if start + length > len(indices):
            raise ValueError(f"Truncated mesh indices: {path}")
        if topology != 0:
            raise ValueError(f"Non-triangle collider topology: {path}")
        if length % 3 or (length and indices[start:start + length].max() >= count):
            raise ValueError(f"Invalid mesh indices: {path}")
        triangles.append(indices[start:start + length].reshape(-1, 3))
    return vertices, np.concatenate(triangles) if triangles else np.empty((0, 3), dtype=int)


def local_matrix(owner):
    x, y, z, w = owner["local_rotation"]
    result = np.eye(4)
    result[:3, :3] = np.array([
        [1-2*y*y-2*z*z, 2*x*y-2*z*w, 2*x*z+2*y*w],
        [2*x*y+2*z*w, 1-2*x*x-2*z*z, 2*y*z-2*x*w],
        [2*x*z-2*y*w, 2*y*z+2*x*w, 1-2*x*x-2*y*y],
    ]) @ np.diag(owner["local_scale"])
    result[:3, 3] = owner["local_position"]
    if not np.isfinite(result).all():
        raise ValueError("Non-finite transform")
    return result


def unity_euler_quaternion(euler):
    """Unity Quaternion.Euler: apply Z, then X, then Y (qY * qX * qZ)."""
    angles = np.asarray(euler, dtype=float)
    if angles.shape != (3,) or not np.isfinite(angles).all():
        raise ValueError("Invalid door Euler triple")
    sx, sy, sz = np.sin(np.radians(angles) / 2)
    cx, cy, cz = np.cos(np.radians(angles) / 2)
    return np.array([cy*sx*cz + sy*cx*sz, sy*cx*cz - cy*sx*sz,
                     cy*cx*sz - sy*sx*cz, cy*cx*cz + sy*sx*sz])


def near_position(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != (3,) or b.shape != (3,) or not np.isfinite([a, b]).all():
        raise ValueError("Invalid door position triple")
    return np.linalg.norm(a-b) <= .05


class Scene:
    def __init__(self, data):
        self.objects = {o["id"]: o for o in data["objects"]}
        if len(self.objects) != len(data["objects"]):
            raise ValueError("Duplicate object ID")
        self.posed_nodes = set()
        self.posed_barriers = set()

    @lru_cache(maxsize=None)
    def lineage(self, key):
        result, seen = [], set()
        while key is not None:
            if key in seen:
                raise ValueError("Cyclic hierarchy")
            seen.add(key)
            obj = self.objects[key]
            result.append(obj)
            key = obj.get("parent_id")
        return tuple(reversed(result))

    @lru_cache(maxsize=None)
    def world(self, key):
        result = np.eye(4)
        for obj in self.lineage(key):
            result = result @ local_matrix(obj)
        return result

    def apply_open_poses(self, rows):
        """Resolve against CLOSED geometry first, then pose an independent scene copy.

        The overview depicts the released combat layout, not the live gate state.
        Missing rows across all selected scenes fail generation; ambiguous/stale
        rows fail here rather than falling back to invisible obstacles.
        """
        by_path = {}
        for key in self.objects:
            path = "/".join(o["name"] for o in self.lineage(key))
            by_path.setdefault(path, []).append(key)
        changes, matches, barriers = {}, Counter(), set()
        for index, row in enumerate(rows):
            path = "/".join(p for p in (row["barrier"], row["part"], row["node"]) if p)
            candidates = []
            for key in by_path.get(path, []):
                chain = self.lineage(key)
                barrier = chain[len(row["barrier"].split("/"))-1]
                if row.get("at") is not None and not near_position(self.world(barrier["id"])[:3, 3], row["at"]):
                    continue
                candidates.append((key, barrier["id"]))
            if not candidates:
                continue
            # AirPit's repeated sibling names are distinguished by their CLOSED local position.
            if len(candidates) > 1:
                candidates = [(key, barrier) for key, barrier in candidates
                              if near_position(self.objects[key]["local_position"], row["closed"]["position"])]
            if len(candidates) != 1:
                raise ValueError(f"Door pose {index} has missing/ambiguous target: {path}")
            key, barrier = candidates[0]
            owner = self.objects[key]
            if key in changes:
                raise ValueError(f"Multiple door poses target the same node: {path}")
            replacement = dict(owner)
            if "switch" in row:
                switch = row["switch"]
                if (not row["node"] or type(switch.get("open")) is not bool
                        or type(switch.get("closed")) is not bool
                        or owner.get("active", True) != switch["closed"]):
                    raise ValueError(f"Stale/invalid door switch: {path}")
                replacement["active"] = switch["open"]
            else:
                closed_rotation = unity_euler_quaternion(row["closed"]["euler"])
                actual_rotation = np.asarray(owner["local_rotation"], dtype=float)
                actual_rotation /= np.linalg.norm(actual_rotation)
                error = math.degrees(2 * math.acos(np.clip(abs(np.dot(actual_rotation, closed_rotation)), 0, 1)))
                if not near_position(owner["local_position"], row["closed"]["position"]) or not math.isfinite(error) or error > 2:
                    raise ValueError(f"Stale closed door pose: {path} (rotation error {error:.3f} degrees)")
                # Validate the end position as well, even when it is not used for matching.
                near_position(row["open"]["position"], row["open"]["position"])
                replacement["local_position"] = row["open"]["position"]
                rotation = unity_euler_quaternion(row["open"]["euler"])
                if (row.get("source", "clip") == "clip" or
                        np.any(np.abs(np.asarray(row["closed"]["euler"])-row["open"]["euler"]) > 1e-4)):
                    replacement["local_rotation"] = rotation.tolist()
            changes[key] = (replacement, "switch" not in row)
            barriers.add(barrier)
            matches[index] += 1
        # Parent world transforms and active states must not affect row matching order.
        for key, (replacement, moves) in changes.items():
            self.objects[key] = replacement
            if moves:
                self.posed_nodes.add(key)
        self.posed_barriers.update(barriers)
        self.world.cache_clear()
        self.lineage.cache_clear()
        return matches

    def moved(self, key):
        return any(o["id"] in self.posed_nodes for o in self.lineage(key))

    def included(self, key, opened, hidden=()):
        chain = self.lineage(key)
        if any(not o.get("active", True) for o in chain):
            return False
        if chain[-1]["layer"] in (4, 13, 29):
            return False
        names = [o["name"] for o in chain]
        if any(n.startswith(("SPAWN_BOUND", "LevelBorder")) for n in names):
            return False
        path = "/".join(names)
        if any(path == prefix or path.startswith(prefix + "/") for prefix in hidden):
            return False
        posed_barrier = any(o["id"] in self.posed_barriers for o in chain)
        if not posed_barrier and any(n in ("Door_Sliding_Respawn_L", "Door_Sliding_Respawn_R") for n in names):
            return False
        if posed_barrier:
            # Unanimated structure stays: depot posts, Bowl rails, AirPit back bus row.
            return True
        for barrier in opened:
            if path.startswith(barrier + "/") and "frame" not in path[len(barrier)+1:].lower():
                return False
        return True


BOX_TRIANGLES = np.array([
    [0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5],
    [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
    [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3],
])


def primitive(component):
    """Box exact; round colliders deliberately use a conservative bounding box."""
    kind = component["type"]
    if kind == "BoxCollider":
        size = np.array(component["size"], dtype=float)
    elif kind in ("SphereCollider", "CapsuleCollider"):
        size = np.full(3, 2 * component["radius"], dtype=float)
        if kind == "CapsuleCollider":
            axis = component.get("direction", 1)
            size[axis] = max(size[axis], component["height"])
    else:
        raise ValueError(kind)
    vertices = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
    return vertices * size + component.get("center", [0, 0, 0]), BOX_TRIANGLES


def clip_height(points, height, above):
    """Sutherland-Hodgman clipping in 3D against one horizontal plane."""
    result = []
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        a_in = a[1] >= height if above else a[1] <= height
        b_in = b[1] >= height if above else b[1] <= height
        if a_in:
            result.append(a)
        if a_in != b_in:
            result.append(a + (b-a) * ((height-a[1]) / (b[1]-a[1])))
    return np.array(result).reshape(-1, 3)


def project_slab(triangles, low, high):
    parts = []
    heights = triangles[:, :, 1]
    candidates = triangles[(heights.max(axis=1) >= low) & (heights.min(axis=1) <= high)]
    for triangle in candidates:
        points = clip_height(triangle, low, True)
        if len(points) < 2:
            continue
        points = clip_height(points, high, False)
        if len(points) < 2:
            continue
        xz = points[:, (0, 2)]
        poly = Polygon(xz) if len(xz) >= 3 else Polygon()
        if poly.area > 1e-7:
            parts.append(make_valid(poly))
        elif np.linalg.norm(xz.max(axis=0)-xz.min(axis=0)) > .03:
            parts.append(LineString(xz).buffer(.055, cap_style="flat", join_style="mitre"))
    return unary_union(parts) if parts else GeometryCollection()


def polygons(geom):
    if geom.is_empty:
        return
    if geom.geom_type == "Polygon":
        yield geom
    elif hasattr(geom, "geoms"):
        for child in geom.geoms:
            yield from polygons(child)


def clean(geom, min_area=.15, tolerance=.12, min_hole_area=.15):
    # Remove sub-footstep holes/noise; preserve larger gaps and courtyard holes.
    parts = []
    for p in polygons(make_valid(geom)):
        if p.area < min_area:
            continue
        p = Polygon(p.exterior, [ring for ring in p.interiors if Polygon(ring).area >= min_hole_area])
        parts.append(p.simplify(tolerance, preserve_topology=True))
    return unary_union(parts)


def svg_point(x, z, bounds):
    return x - bounds[0], bounds[3] - z


def svg_path(geom, bounds):
    paths, count = [], 0
    # Quantize topologically before formatting: independently rounding near-touching
    # vertices can otherwise introduce self-intersections in the native tessellator.
    geom = set_precision(make_valid(geom), .001, mode="valid_output")
    for p in sorted(polygons(geom), key=lambda p: (*p.bounds, p.area)):
        for ring in [p.exterior, *p.interiors]:
            pts = [svg_point(x, z, bounds) for x, z in list(ring.coords)[:-1]]
            count += len(pts)
            paths.append("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z")
    return " ".join(paths), count


def render_preview(path, layers, bounds):
    from PIL import Image, ImageDraw
    scale = 10
    width, height = bounds[2]-bounds[0], bounds[3]-bounds[1]
    image = Image.new("RGB", (math.ceil(width*scale), math.ceil(height*scale)), "#151c24")
    for geom, color in layers:
        mask = Image.new("L", image.size)
        draw = ImageDraw.Draw(mask)
        for p in polygons(geom):
            for idx, ring in enumerate([p.exterior, *p.interiors]):
                draw.polygon([(u*scale, v*scale) for u, v in (svg_point(x, z, bounds) for x, z in ring.coords)],
                             fill=255 if idx == 0 else 0)
        image.paste(color, mask=mask)
    image.save(path)


def native_triangles(path, height_range=(-.5, 1.2), connected_anchor=None):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    verts = np.array([[v[axis] for axis in ("x", "y", "z")] for v in data["vertices"]], dtype=float)
    indices = np.array(data["indices"])
    if (not len(verts) or not np.isfinite(verts).all() or indices.ndim != 1 or indices.size % 3
            or not np.issubdtype(indices.dtype, np.integer) or indices.min() < 0 or indices.max() >= len(verts)):
        raise ValueError("Invalid native triangulation")
    triangles = verts[indices.reshape(-1, 3)]
    ground = triangles[(triangles[:, :, 1].min(axis=1) >= height_range[0])
                       & (triangles[:, :, 1].max(axis=1) <= height_range[1])]
    if connected_anchor is not None:
        ground = connected_triangles(ground, connected_anchor)
    return ground


def connected_triangles(triangles, anchor):
    """Select a playable 3D edge-connected surface before projecting to XZ.

    Iceberg has disconnected roof cells above its routes. Projection first would
    merge those into the floor. Weld only centimetre-sized native tile seams;
    a shared corner alone cannot connect two regions.
    """
    if not len(triangles):
        raise ValueError("No triangles for the 3D ground anchor")
    _, vertices = np.unique(np.round(triangles.reshape(-1, 3) / .01).astype(np.int64), axis=0, return_inverse=True)
    vertices = vertices.reshape(-1, 3)
    parents = list(range(len(triangles)))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    edges = {}
    for index, triangle in enumerate(vertices):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edge = tuple(sorted((triangle[a], triangle[b])))
            if edge[0] == edge[1]:
                continue
            if edge in edges:
                parents[root(index)] = root(edges[edge])
            else:
                edges[edge] = index
    # One anchor (x, y, z), or a sequence of them: Detour joins tiles through portal links whose
    # edges need not share vertices (RailwayStation's hall, east pocket and bridge tip), so a
    # profile may name one anchor per welded piece of the SAME NavMesh component.
    anchors = [anchor] if np.ndim(anchor) == 1 else list(anchor)
    selected = set()
    for x, y, z in anchors:
        candidates = set()
        for index, triangle in enumerate(triangles):
            shape = Polygon(triangle[:, (0, 2)])
            if shape.area <= 1e-7 or not shape.covers(Point(x, z)):
                continue
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            height = triangle[0, 1] - (normal[0] * (x-triangle[0, 0]) + normal[2] * (z-triangle[0, 2])) / normal[1]
            if abs(height-y) <= .35:
                candidates.add(root(index))
        if len(candidates) != 1:
            raise ValueError("Expected one native 3D component at the reviewed ground anchor")
        selected |= candidates
    return triangles[[root(index) in selected for index in range(len(triangles))]]


def read_triangulation(path, height_range=(-.5, 1.2), connected_anchor=None):
    ground = native_triangles(path, height_range, connected_anchor)
    result = clean(unary_union([Polygon(t[:, (0, 2)]) for t in ground]), min_area=.25, tolerance=.045)
    if result.is_empty:
        raise ValueError("Native triangulation has no ground area")
    return result


class GroundSurface:
    """Sample the nearest native ground triangle in XZ, including its slope.

    Clamped closest points prevent extrapolating ramps far outside their triangles.
    This supplies cartographic reference heights, not runtime collision queries.
    """
    def __init__(self, triangles, region):
        kept, shapes = [], []
        for tri in triangles:
            shape = Polygon(tri[:, (0, 2)])
            if shape.area > 1e-7 and shape.intersects(region):
                kept.append(tri)
                shapes.append(shape)
        if not kept:
            raise ValueError("No native ground triangles in the drawing region")
        self.triangles = np.array(kept)
        self.shapes = np.array(shapes, dtype=object)
        self.tree = STRtree(self.shapes)

    def heights(self, xz):
        queries = points(np.asarray(xz))
        source, selected = self.tree.query_nearest(queries, all_matches=False)
        nearest = get_coordinates(get_point(shortest_line(queries[source], self.shapes[selected]), 1))
        tri = self.triangles[selected]
        a, b, c = tri[:, 0, :][:, (0, 2)], tri[:, 1, :][:, (0, 2)], tri[:, 2, :][:, (0, 2)]
        v0, v1, v2 = b-a, c-a, nearest-a
        cross = lambda u, v: u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
        denominator = cross(v0, v1)
        wb, wc = cross(v2, v1)/denominator, cross(v0, v2)/denominator
        result = np.empty(len(xz))
        result[source] = (1-wb-wc)*tri[:, 0, 1] + wb*tri[:, 1, 1] + wc*tri[:, 2, 1]
        if not np.isfinite(result).all():
            raise ValueError("Non-finite native ground sample")
        return result


MAP_PROFILES = {
    "arena_equator": {"name": "Equator", "folder": "ArenaMapPort_Equator", "title": "EQUATOR",
                       "heights": (-.5, 1.2), "anchor": (0, 0), "relative": False},
    "arena_bay5": {"name": "Bay 5", "folder": "ArenaMapPort_Bay5", "title": "BAY 5",
                    "heights": (-4.5, -2.5), "anchor": (90, 30), "relative": True},
    "arena_airpit": {"name": "Air Pit", "folder": "ArenaMapPort_AirPit", "title": "AIR PIT",
                     "heights": (-.5, 1.2), "anchor": (0, 0), "relative": True,
                     "seam_grid": .01, "bounds": [-60, -86, 40, 86],
                     "obstacle_tolerance": .20},
    # Bowl (PLAN-BOWL item 17): flat pitch at y 0.0-0.1 (spawn markers 0.1, floor cells 0.04); the Mi-26 roof cell
    # (y 1.6), guard-tower platforms and the stands (to y 11) lie above the band. The U1 NavMesh tiles meet at
    # z=-51.2 like AirPit's, so the seam grid is needed. Anchor = Arena's core point 2, shared with the east spawn.
    # Bounds = descriptor bake_bounds (x -66..62, z -82..11).
    "arena_bowl": {"name": "Bowl", "folder": "ArenaMapPort_Bowl", "title": "BOWL",
                   "heights": (-.5, 1.2), "anchor": (2.5, -21.1), "relative": True,
                   "seam_grid": .01, "bounds": [-66, -82, 62, 11], "obstacle_tolerance": .20,
                   "hidden_paths": ["SBG_Arena_Bowl_Building/SOO_LOD0/BUILDING/Stadium",
                                    "SBG_Arena_Bowl_Building/OO/Stadium_Chairs_F1"]},
    # The main traversable surface spans the sloping street, hotel and pool deck.
    # Select it in 3D at Arena AI core 3 before projection, excluding disconnected
    # upper floors and roofs that overlap the routes in XZ. Bounds follow the bake.
    "arena_iceberg": {"name": "Iceberg", "folder": "ArenaMapPort_Iceberg", "title": "ICEBERG",
                      "heights": (-3.1, 6.4), "anchor": (10.36, -77.21), "relative": True,
                      "connected_anchor": (10.36, 3.15, -77.21), "seam_grid": .01,
                      "bounds": [-62, -131, 121, -33], "max_extent": 190, "obstacle_tolerance": .30},
    # Chop Shop's connected yard/hall includes raised routes, but not the
    # disconnected roofs and ground islands. Anchor = original Arena AI core 3.
    "arena_autoservice": {"name": "Chop Shop", "folder": "ArenaMapPort_AutoService", "title": "CHOP SHOP",
                          "heights": (-4.1, -.1), "anchor": (-367.94, 492.36), "relative": True,
                          "connected_anchor": (-367.94, -3.79, 492.36), "seam_grid": .01,
                          "bounds": [-415, 464, -331, 515], "obstacle_tolerance": .20},
    # Block (Arena_Yard): both team pockets share core 3's component. Connected
    # ramps/platforms reach y 10.7; select in 3D before projecting the many roofs.
    # The west alley reaches x -76 outside the bot bake: retain its physical floor
    # as muted context with 1 m drawing margin. Other bounds follow the bake.
    "arena_yard": {"name": "Block", "folder": "ArenaMapPort_Yard", "title": "BLOCK",
                   "heights": (5.8, 11), "anchor": (-5.08, 57.92), "relative": True,
                   "connected_anchor": (-5.08, 6.15, 57.92), "seam_grid": .01,
                   "bounds": [-77, -1, 21, 162], "obstacle_tolerance": .25},
    # Fort (Arena_Prison): multi-level yard, balcony and stairs. All ten Arena AI cores lie on ONE
    # 3D edge-connected component (4,162 m2, y -1.70..8.35), selected at core 3 before projecting;
    # the band keeps all of it and drops the detached roofs above. Bounds = bake x -75..45, z -113..10
    # plus margin: the component touches the bake's south edge (z -113), the east tower rim ends at x 45
    # and a muted physical wall/floor strip west of the bake reaches x -83; it is drawn as context only.
    "arena_prison": {"name": "Fort", "folder": "ArenaMapPort_Prison", "title": "FORT",
                     "heights": (-1.8, 8.5), "anchor": (-7.88, -54.29), "relative": True,
                     "connected_anchor": (-7.88, 4.15, -54.29), "seam_grid": .01,
                     "bounds": [-86, -116, 48, 12], "obstacle_tolerance": .25},
    # Skybridge (Arena_Train): platforms, halls and a bridge level at y 6 over the lower floor. ONE NavMesh
    # component (4,294.4 m2, y -0.58..6.72) holds every Player row, Bot row, pocket marker and both exits, but
    # Detour joins four of its tiles by portal links without shared edges, so the 1 cm weld sees four pieces:
    # one anchor each (core 1 west pocket; core 3 hall; the East Gate box in the east pocket; a bridge-tip
    # triangle centre). The band drops the detached roofs and upper decks (y 6.4 to 10.8, y 7.3 and up).
    "arena_railwaystation": {"name": "Skybridge", "folder": "ArenaMapPort_RailwayStation", "title": "SKYBRIDGE",
                             "heights": (-.8, 6.8), "anchor": (-44.53, .7), "relative": True,
                             "connected_anchor": ((-44.53, .553, .7), (-18.649, 1.455, 21.924),
                                                  (78.5, -.53, -10.5), (-.0667, 6.024, -30.4333)),
                             "seam_grid": .01, "bounds": [-70, -38, 86, 38], "obstacle_tolerance": .20,
                             "obstacle_reach": 3},
}


def generate(package, descriptor, output, navmesh=None):
    package, descriptor, output = map(lambda p: Path(p).resolve(), (package, descriptor, output))
    if package == output or package in output.parents or output in package.parents:
        raise ValueError("Output must be separate from the source package")
    config = json.loads(descriptor.read_text(encoding="utf-8"))
    if config["key"] not in MAP_PROFILES:
        raise ValueError("Supported maps: " + ", ".join(MAP_PROFILES))
    profile = MAP_PROFILES[config["key"]]
    bounds_override = profile.get("bounds")
    if profile["relative"] and navmesh is None:
        raise ValueError(profile["folder"].removeprefix("ArenaMapPort_") + " requires native ground triangulation for height calibration")
    inputs = {str(descriptor): digest(descriptor)}
    doors_path = descriptor.with_suffix(".doors.json")
    door_rows = []
    if doors_path.exists():
        doors = json.loads(doors_path.read_text(encoding="utf-8"))
        if doors.get("key") != config["key"] or doors.get("schema_version") not in (1, 2):
            raise ValueError("Door sidecar map identity or schema mismatch")
        door_rows = doors["poses"]
        inputs[str(doors_path)] = digest(doors_path)
    opened = config.get("opened_barriers", [])
    floor_parts, low_parts, high_parts = [], [], []
    parked_low_parts, parked_high_parts = [], []
    door_matches = Counter()
    moved_colliders = 0
    stats, meshless = Counter(), 0
    walkable = read_triangulation(navmesh, profile["heights"], profile.get("connected_anchor")) if navmesh else None
    if walkable is not None and profile.get("seam_grid"):
        # Tile edges differ by a few float ULPs. Snap the opted-in profiles before
        # selecting the footprint, so native tile seams do not split a connected route.
        walkable = unary_union(set_precision(walkable, profile["seam_grid"]))
    connected, drawing_clip, surface = None, None, None
    if navmesh:
        inputs[str(Path(navmesh).resolve())] = digest(navmesh)
        components = [p for p in polygons(walkable) if p.covers(Point(*profile["anchor"]))]
        if len(components) != 1:
            raise ValueError("Expected one ground component at the map's reviewed anchor")
        connected = components[0]
        if profile["relative"]:
            xmin, zmin, xmax, zmax = connected.bounds
            drawing_clip = box(*(bounds_override or [math.floor(xmin)-3, math.floor(zmin)-3, math.ceil(xmax)+3, math.ceil(zmax)+3]))
            surface = GroundSurface(native_triangles(navmesh, profile["heights"], profile.get("connected_anchor")), drawing_clip)

    @lru_cache(maxsize=256)
    def mesh(mesh_id):
        if not mesh_id or any(c not in "0123456789abcdef" for c in mesh_id):
            raise ValueError("Invalid mesh ID")
        path = package / "meshes" / (mesh_id + ".mesh.bin")
        inputs[str(path)] = digest(path)
        return read_mesh(path)

    for scene_path in sorted((package / "scenes").glob("*.json")):
        if (scene_path.stem not in config["all_scene_names"]
                or scene_path.stem in config.get("background_scene_names", [])):
            continue
        inputs[str(scene_path)] = digest(scene_path)
        scene = Scene(json.loads(scene_path.read_text(encoding="utf-8")))
        door_matches.update(scene.apply_open_poses(door_rows))
        for key, owner in scene.objects.items():
            if not scene.included(key, opened, profile.get("hidden_paths", [])):
                continue
            for component in owner["components"]:
                kind = component["type"]
                if kind not in ("MeshCollider", "BoxCollider", "SphereCollider", "CapsuleCollider"):
                    continue
                if not component.get("enabled", True) or component.get("is_trigger", False):
                    continue
                if kind == "MeshCollider" and component.get("mesh_id", "") is None:
                    # No sharedMesh in the source means no collision geometry (Bowl's two Cabin_ladder
                    # colliders). A malformed non-null ID still raises in mesh().
                    meshless += 1
                    continue
                verts, indices = mesh(component["mesh_id"]) if kind == "MeshCollider" else primitive(component)
                world = scene.world(key)
                verts = verts @ world[:3, :3].T + world[:3, 3]
                if not len(verts):
                    continue
                if surface is not None:
                    if (verts[:, 1].min() > profile["heights"][1]+1.8
                            or verts[:, 1].max() < profile["heights"][0]-.45):
                        continue
                    vmin, vmax = verts.min(axis=0), verts.max(axis=0)
                    if not box(vmin[0], vmin[2], vmax[0], vmax[2]).intersects(drawing_clip):
                        continue
                    verts = verts.copy()
                    verts[:, 1] -= surface.heights(verts[:, (0, 2)])
                if verts[:, 1].min() > 1.8 or verts[:, 1].max() < -.45:
                    continue
                stats[kind] += 1
                moved = scene.moved(key)
                if moved:
                    moved_colliders += 1
                tris = verts[indices]
                # Near-horizontal ground faces only; walls cannot inflate the floor footprint.
                normal = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
                lengths = np.linalg.norm(normal, axis=1)
                ground = tris[(abs(normal[:, 1]) > lengths*.94) & (tris[:, :, 1].max(axis=1) <= .45)
                              & (tris[:, :, 1].min(axis=1) >= -.45)]
                if len(ground):
                    floor_parts.append(unary_union([Polygon(t[:, (0, 2)]) for t in ground]))
                low = project_slab(tris, .4, 1.05)
                high = project_slab(tris, 1.1, 1.8)
                if not low.is_empty:
                    (parked_low_parts if moved else low_parts).append(low)
                if not high.is_empty:
                    (parked_high_parts if moved else high_parts).append(high)
        print(f"Read {scene_path.name}: {sum(stats.values())} ground-height colliders", flush=True)
        scene.world.cache_clear()
        scene.lineage.cache_clear()

    if any(door_matches[index] != 1 for index in range(len(door_rows))):
        raise ValueError(f"Door rows must each resolve once across selected scenes: {dict(door_matches)} / {len(door_rows)}")
    floor = clean(unary_union(floor_parts), min_area=2)
    # Keep all substantial ground pieces, including spawn booths; remove tiny prop-top islands.
    if floor.is_empty:
        raise ValueError("No ground floor found")
    xmin, zmin, xmax, zmax = (connected if connected is not None else floor).bounds
    bounds = bounds_override or [math.floor(xmin)-3, math.floor(zmin)-3, math.ceil(xmax)+3, math.ceil(zmax)+3]
    if bounds[2]-bounds[0] > profile.get("max_extent", 180) or bounds[3]-bounds[1] > profile.get("max_extent", 180):
        raise ValueError(f"Unexpected {profile['name']} ground extent: {bounds}")
    drawing_clip = box(*bounds)
    detail_tolerance = profile.get("obstacle_tolerance", .18 if profile["relative"] else .12)
    low = unary_union(low_parts).intersection(drawing_clip).buffer(.07).buffer(-.07)
    high = unary_union(high_parts).intersection(drawing_clip).buffer(.07).buffer(-.07)
    if profile["relative"]:
        # A large flat face can span different nearest ground heights at its corners,
        # producing a false diagonal slab. This ground plan gives native floor area
        # priority over projected obstacles; genuine obstacle holes stay unfilled.
        # Overhangs above otherwise walkable ground are intentionally omitted.
        low, high = low.difference(walkable), high.difference(walkable)
        if profile.get("obstacle_reach"):
            # Optional: obstacle overlays only within this many metres of the selected route. Their
            # heights are relative to the nearest route triangle, which is meaningless for a raised
            # platform or background building far from it (Skybridge's disconnected east platform).
            reach = walkable.buffer(profile["obstacle_reach"])
            low, high = low.intersection(reach), high.intersection(reach)
    # The static bake removes moving subtrees. Runtime park carvers are added only
    # after opening, so their physical geometry must survive over the static floor.
    # Use actual moved collider projections, never the whole gate/frame bounds.
    parked_low = unary_union(parked_low_parts).intersection(drawing_clip)
    parked_high = unary_union(parked_high_parts).intersection(drawing_clip)
    low, high = low.union(parked_low), high.union(parked_high)
    low = clean(low, tolerance=detail_tolerance)
    high = clean(high, tolerance=detail_tolerance)
    layers = [(floor.intersection(drawing_clip), "#46545e" if walkable is not None else "#a8b1b5")]
    if walkable is not None:
        # Avoid drawing the main polygon twice on new maps. Keep Equator's accepted
        # serialization unchanged, including its original overdraw ordering.
        other_ground = walkable.difference(connected) if profile["relative"] else walkable
        layers.append((other_ground.intersection(drawing_clip), "#66747d"))
        layers.append((connected, "#b8c1c4"))
    layers.extend([(low, "#8d8167"), (high, "#293641")])
    width, height = bounds[2]-bounds[0], bounds[3]-bounds[1]
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           f'<rect x="0" y="0" width="{width}" height="{height}" fill="#151c24"/>']
    point_count = 0
    layer_points = []
    for geom, color in layers:
        path, count = svg_path(geom, bounds)
        point_count += count
        layer_points.append({"fill": color, "points": count})
        svg.append(f'<path fill="{color}" fill-rule="evenodd" d="{path}"/>')
    svg.append(NORTH_MARKER_SVG)
    svg.append("</svg>\n")
    if point_count > 16000:
        raise ValueError(f"Drawing too complex for the native tessellator: {point_count} points; {layer_points}")
    rect = {"Min": {"x": bounds[0], "y": bounds[1]}, "Max": {"x": bounds[2], "y": bounds[3]}}
    definition = {
        "DisplayName": f"Arena: {profile['name']} — ground plan", "Author": "ArenaMapPort",
        "MapInternalNames": [config["key"]], "CoordinateRotation": 0, "DefaultLevel": 0,
        "Bounds": rect,
        "Layers": {"Ground Floor": {"Level": 0, "ImagePath": f"Maps/{profile['folder']}/Layers/Ground.svg",
            "TesselationIndex": 1, "ImageBounds": rect,
            "GameBounds": [{"Min": {**rect["Min"], "z": -8}, "Max": {**rect["Max"], "z": 12}}]}},
        "Labels": [{"Text": f"{profile['title']} / GROUND", "Position": {"x": (bounds[0]+bounds[2])/2, "y": bounds[3]-2, "z": 0},
                    "FontSize": 16}], "StaticMarkers": [],
    }
    exits_path = descriptor.with_suffix(".exits.json")
    inputs[str(exits_path)] = digest(exits_path)
    for item in json.loads(exits_path.read_text(encoding="utf-8"))["exits"]:
        x, y, z = item["position"]
        definition["StaticMarkers"].append({"Text": item["name"], "ImagePath": "Markers/exit.png",
            "Position": {"x": x, "y": z, "z": y}, "Category": "Extract", "ShowInRaid": False,
            "Color": {"r": .3, "g": 1, "b": .5, "a": 1}})
    pack = output / "pack"
    (pack / "Layers").mkdir(parents=True, exist_ok=True)
    (pack / "Layers" / "Ground.svg").write_text("\n".join(svg), encoding="utf-8", newline="\n")
    (pack / (profile["folder"]+".jsonc")).write_text(json.dumps(definition, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    render_preview(output / "preview.png", layers, bounds)
    if any(digest(path) != expected for path, expected in inputs.items()):
        raise ValueError("An input changed during export")
    receipt = {"schema": 1, "map": config["key"], "bounds_xz": bounds, "svg_points": point_count,
        "colliders": dict(stats), "meshless_mesh_colliders_skipped": meshless, "areas_m2": {"floor": floor.area, "low": low.area, "high": high.area},
        "generator_sha256": digest(__file__), "inputs_sha256": dict(sorted(inputs.items())),
        "output_sha256": {p.relative_to(pack).as_posix(): digest(p) for p in sorted(pack.rglob("*")) if p.is_file()},
        "native_walkable_area_m2": walkable.area if walkable is not None else None,
        "atrium_component_area_m2": connected.area if connected is not None else None,
        "ground_profile": profile,
        "door_poses": {"state": "released_combat", "rows": len(door_rows),
                       "matched_rows": sum(door_matches.values()), "switch_rows": sum("switch" in r for r in door_rows),
                       "ground_height_moved_colliders": moved_colliders,
                       "parked_low_area_m2": parked_low.area, "parked_high_area_m2": parked_high.area},
        "layer_points": layer_points,
        "obstacle_tolerance_m": detail_tolerance,
        "limitations": ["Ground floor only; higher surfaces and container tops omitted",
                        "Approximate slab projection at 0.4–1.8 m above the reference ground",
                        "Bay5 obstacle overlays omit overhangs above projected native ground",
                        "Gate geometry depicts the released combat layout, not live gate state; AirPit passport gates stay closed without hold/release",
                        "Round primitive colliders use conservative boxes", "Not a walkability or line-of-sight guarantee"]}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("inputs_sha256",)}, indent=2))



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--descriptor", type=Path, default=Path(__file__).resolve().parents[1]/"maps/equator.json")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--navmesh", type=Path, help="Native triangulation exported from the installed matching NavMesh bundle")
    args = parser.parse_args()
    generate(args.package, args.descriptor, args.output, args.navmesh)
