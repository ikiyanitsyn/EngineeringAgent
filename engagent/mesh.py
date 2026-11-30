"""Printed parts that start from a MESH instead of a parametric model: your own STL, a Thingiverse design, or a
concept shape from a text-to-3D generator (Meshy, or a local model).

Pipeline (each step reported, nothing silent):
1. import  - STL / OBJ / GLB / glTF / PLY / 3MF / OFF; scenes are merged; units assumed mm (or `--unit`)
2. repair  - merge vertices, drop degenerate faces, fix normals, fill holes; still not watertight -> rebuilt
             as a closed solid from a voxel model (fine pitch, reported)
3. place   - scale (to a size or by a factor), keep the drawn orientation (glTF Y-up -> Z-up; --rest lays it
             on its most stable face),
             centred on X/Y with the bottom at z = 0, optional flat base cut
4. features - build123d-style functional features by boolean: holes, pockets (e.g. a magnet), a base plate,
             another part added or cut
5. check   - the 3D-print check on the mesh (walls, overhangs, bed contact, fit), STL + 3MF, report

A mesh has no design intent and no exact dimensions: it is for printed, non-critical parts. Dimensioned or
load-bearing parts stay in build123d (`ea make` / `ea analyze`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

MESH_EXT = {".stl", ".obj", ".glb", ".gltf", ".ply", ".3mf", ".off"}
UNIT_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "inch": 25.4}


def is_mesh_path(p) -> bool:
    return Path(str(p)).suffix.lower() in MESH_EXT


# ---------------------------------------------------------------- import / repair
UP = {"z": np.eye(4), "y": np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float),
      "x": np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1]], dtype=float),
      "-z": np.diag([1.0, -1.0, -1.0, 1.0])}


def load(path, unit: str = "mm", up: str | None = None):
    import trimesh
    m = trimesh.load(str(path), force="mesh", process=True)
    if isinstance(m, trimesh.Scene):                       # older trimesh: force may still give a scene
        m = trimesh.util.concatenate([g for g in m.dump()])
    if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0:
        raise ValueError(f"{Path(path).name}: no triangles found")
    m.apply_scale(UNIT_MM.get(unit, 1.0))
    up = up or ("y" if Path(str(path)).suffix.lower() in (".glb", ".gltf") else "z")   # glTF is Y-up
    m.apply_transform(UP[up])                             # the file's up axis -> +Z (print direction)
    return m


def _to_manifold(m):
    import manifold3d as m3
    mesh = m3.Mesh(vert_properties=np.asarray(m.vertices, dtype=np.float32),
                   tri_verts=np.asarray(m.faces, dtype=np.uint32))
    return m3.Manifold(mesh)


def _from_manifold(man):
    import trimesh
    out = man.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(out.vert_properties)[:, :3], faces=np.asarray(out.tri_verts),
                           process=True)


def _voxel_rebuild(m, pitch: float):
    """A closed solid from any triangle soup: voxelise the surface, close small gaps, fill the inside, then a
    marching-cubes surface smoothed back towards the original shape."""
    import trimesh
    from scipy import ndimage
    from skimage import measure
    vg = m.voxelized(pitch)
    pad = 20
    shell = np.pad(vg.matrix.astype(bool), pad)
    ks, fills = (1, 2, 4, 8, 16), []
    for k in ks:                                          # bridge ever larger gaps ...
        grown = ndimage.binary_dilation(shell, iterations=k)
        fills.append(ndimage.binary_erosion(ndimage.binary_fill_holes(grown), iterations=k) | shell)
    vols = [int(f.sum()) for f in fills]
    # the bridge where the filled volume JUMPS is the one that seals the shell; wider bridges only fill
    # concave notches (e.g. between a figure's ears), so they are not used
    jumps = [vols[j] / max(vols[j - 1], 1) for j in range(1, len(ks))]
    i = 1 + int(np.argmax(jumps)) if max(jumps) > 1.3 else 0
    occ, closed_k = fills[i], ks[i]                       # ... until a wider bridge adds no more inside
    _voxel_rebuild.gap_closed = closed_k * pitch * 2      # reported: the widest gap bridged (mm)
    field = ndimage.gaussian_filter(occ.astype(float), 0.8)
    verts, faces, _, _ = measure.marching_cubes(field, 0.5)
    origin = np.asarray(vg.transform)[:3, 3] - pad * pitch
    out = trimesh.Trimesh(vertices=verts * pitch + origin, faces=faces, process=True)
    trimesh.smoothing.filter_taubin(out, iterations=10)
    trimesh.repair.fix_normals(out)
    return out


def _cap_holes(m):
    """Close open boundary loops with a fan of triangles from each loop's centre (scans, open bottoms).
    Faces on non-manifold edges (3+ triangles on one edge) are dropped first; loops that touch at a vertex
    are split into simple cycles."""
    import networkx as nx
    import trimesh
    m = m.copy()
    u, inv, c = np.unique(m.edges_sorted, axis=0, return_inverse=True, return_counts=True)
    bad = c[inv.ravel()] > 2
    dropped = 0
    if bad.any():
        bf = np.unique(m.edges_face[bad])
        m.update_faces(np.setdiff1d(np.arange(len(m.faces)), bf))
        m.remove_unreferenced_vertices()
        dropped = len(bf)
    u, c = np.unique(m.edges_sorted, axis=0, return_counts=True)
    boundary = u[c == 1]
    if not len(boundary):
        return m, 0, dropped
    g = nx.Graph()
    g.add_edges_from(boundary.tolist())
    verts, faces, n = list(np.asarray(m.vertices)), list(np.asarray(m.faces)), 0
    for cyc in nx.cycle_basis(g):
        if len(cyc) < 3:
            continue
        k = len(verts)
        verts.append(np.asarray(m.vertices)[cyc].mean(axis=0))
        faces += [[cyc[i], cyc[(i + 1) % len(cyc)], k] for i in range(len(cyc))]
        n += 1
    out = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
    trimesh.repair.fix_normals(out)
    return out, n, dropped


def repair(m, max_rebuild_cells: int = 160) -> tuple:
    """(mesh, notes).  Watertight result, or a clear note that it is not."""
    import trimesh
    notes = []
    n0 = len(m.faces)
    m.merge_vertices()
    m.update_faces(m.nondegenerate_faces())
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    if len(m.faces) < n0:
        notes.append(f"removed {n0 - len(m.faces)} degenerate / duplicate triangles")
    trimesh.repair.fix_normals(m)
    if not m.is_watertight:
        trimesh.repair.fill_holes(m)
        if m.is_watertight:
            notes.append("closed small holes in the surface")
    if not m.is_watertight:
        capped, n, dropped = _cap_holes(m)
        if n:                                             # closed, or at least far closer to closed
            m = capped
            notes.append(f"capped {n} open hole(s) in the surface (e.g. an open bottom of a scan)"
                         + (f"; dropped {dropped} triangles on edges shared by 3+ faces" if dropped else ""))
    if not m.is_watertight:
        try:                                              # manifold3d mends many near-closed meshes
            man = _to_manifold(m)
            if man.status().name == "NoError" and man.volume() > 0:
                m2 = _from_manifold(man)
                if m2.is_watertight:
                    m = m2
                    notes.append("mended into a closed solid")
        except Exception:
            pass
    if not m.is_watertight:
        pitch = float(max(m.extents)) / max_rebuild_cells
        m2 = _voxel_rebuild(m, pitch)
        if m2.is_watertight and m2.volume > 0:
            gap = getattr(_voxel_rebuild, "gap_closed", 0)
            notes.append(f"the surface was open or self-intersecting: rebuilt as a closed solid from a "
                         f"{pitch:.3g} mm voxel model (details finer than that are smoothed"
                         + (f"; gaps up to about {gap:.3g} mm were bridged" if gap else
                            "; no closed inside was found, so it is a thin shell - check it in the slicer") + ")")
            m = m2
        else:
            notes.append("could not make the surface watertight: the slicer may need to repair it")
    if m.is_watertight and m.volume < 0:
        m.invert()
    if m.is_watertight:
        bodies = m.split(only_watertight=True)
        if len(bodies) > 1:                               # overlapping bodies (a soup of parts): one solid
            try:
                import manifold3d as m3
                man = m3.Manifold.batch_boolean([_to_manifold(b) for b in bodies], m3.OpType.Add)
                u = _from_manifold(man)
                k = len(u.split(only_watertight=True))
                if u.is_watertight and k < len(bodies):
                    m = u
                    notes.append(f"merged {len(bodies)} overlapping bodies into {k}")
            except Exception:
                pass
    return m, notes


# ---------------------------------------------------------------- place
def place(m, size=None, scale: float | None = None, rest: bool = False,
          flat_base: float = 0.0) -> tuple:
    """Scale, (optionally) rest on the most stable face, centre on X/Y with the bottom on z = 0, flat-base cut.
    The file's own orientation is kept by default: Thingiverse files are oriented for printing by their
    authors, and a figurine should stand as drawn (found on the Stanford bunny: 'most stable' = on its side)."""
    notes = []
    if rest:
        try:
            import trimesh
            T, prob = trimesh.poses.compute_stable_poses(m, n_samples=1, threshold=0.0)
            if len(T) and float(np.max(prob)) > 0.05:
                m.apply_transform(T[int(np.argmax(prob))])
                notes.append(f"rested on its most stable face ({float(np.max(prob)) * 100:.0f} % of random drops "
                             "land that way)")
        except Exception:
            pass
    if scale:
        m.apply_scale(float(scale))
        notes.append(f"scaled by {float(scale):g}")
    if size is not None:
        ext = np.asarray(m.extents, dtype=float)
        if isinstance(size, (int, float)):
            k = float(size) / float(ext.max())
            notes.append(f"scaled by {k:.4g} so the largest dimension is {float(size):g} mm")
        else:                                             # (x, y, z) box: uniform scale to fit inside it
            want = np.array([float(s) if s else np.inf for s in size])
            k = float(np.min(want / ext))
            notes.append(f"scaled by {k:.4g} to fit {' x '.join(f'{s:g}' if s else 'any' for s in size)} mm")
        m.apply_scale(k)
    lo, hi = m.bounds
    m.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    if flat_base and flat_base > 0:
        man = _to_manifold(m).trim_by_plane([0.0, 0.0, 1.0], float(flat_base))
        m = _from_manifold(man)
        m.apply_translation([0, 0, -m.bounds[0][2]])
        notes.append(f"cut {flat_base:g} mm off the bottom for a flat base")
        if size is not None:                              # keep the size asked for after the cut
            ext = np.asarray(m.extents, dtype=float)
            k = (float(size) / float(ext.max()) if isinstance(size, (int, float)) else
                 float(np.min(np.array([float(x) if x else np.inf for x in size]) / ext)))
            if abs(k - 1) > 1e-6:
                m.apply_scale(k)
                lo, hi = m.bounds
                m.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return m, notes


# ---------------------------------------------------------------- features
_AXES = {"z": (0, 0, 1), "x": (1, 0, 0), "y": (0, 1, 0)}


def _cylinder(d: float, length: float, at, axis: str = "z", segments: int = 64):
    import manifold3d as m3
    c = m3.Manifold.cylinder(length, d / 2, d / 2, segments, True)          # centred, along Z
    if axis == "x":
        c = c.rotate([0.0, 90.0, 0.0])
    elif axis == "y":
        c = c.rotate([90.0, 0.0, 0.0])
    return c.translate([float(a) for a in at])


def parse_feature(kind: str, spec: str) -> dict:
    """'hole' 'D@x,y,z[:axis]' | 'pocket' 'D,depth@x,y' (from the bottom) | 'base' 'thickness[,margin]'."""
    n = r"(-?\d+(?:\.\d+)?)"
    if kind == "hole":
        m = re.fullmatch(n + r"@" + n + "," + n + "," + n + r"(?::([xyz]))?", spec.replace(" ", ""))
        if not m:
            raise ValueError(f"--hole {spec!r}: write D@x,y,z or D@x,y,z:axis (axis x, y or z; default z)")
        return {"kind": "hole", "d": float(m[1]), "at": (float(m[2]), float(m[3]), float(m[4])), "axis": m[5] or "z"}
    if kind == "pocket":
        m = re.fullmatch(n + "," + n + r"@" + n + "," + n + r"(?::(top|bottom))?", spec.replace(" ", ""))
        if not m:
            raise ValueError(f"--pocket {spec!r}: write D,depth@x,y (round pocket into the bottom, e.g. a magnet) "
                             "or D,depth@x,y:top")
        return {"kind": "pocket", "d": float(m[1]), "depth": float(m[2]), "at": (float(m[3]), float(m[4])),
                "side": m[5] or "bottom"}
    if kind == "base":
        m = re.fullmatch(n + r"(?:," + n + ")?", spec.replace(" ", ""))
        if not m:
            raise ValueError(f"--base {spec!r}: write thickness or thickness,margin (mm)")
        return {"kind": "base", "t": float(m[1]), "margin": float(m[2] or 2.0)}
    raise ValueError(kind)


def apply_features(m, features: list[dict], add=(), cut=()) -> tuple:
    notes = []
    man = _to_manifold(m)
    for f in features:
        bb = man.bounding_box()
        zmin, zmax = bb[2], bb[5]
        if f["kind"] == "hole":
            span = float(max(bb[3] - bb[0], bb[4] - bb[1], zmax - zmin)) * 3
            man = man - _cylinder(f["d"], span, f["at"], f["axis"])
            notes.append(f"through hole {f['d']:g} mm at {f['at']} along {f['axis']}")
        elif f["kind"] == "pocket":
            x, y = f["at"]
            z = zmin + f["depth"] / 2 - 0.01 if f["side"] == "bottom" else zmax - f["depth"] / 2 + 0.01
            man = man - _cylinder(f["d"], f["depth"] + 0.02, (x, y, z))
            notes.append(f"pocket {f['d']:g} mm wide, {f['depth']:g} mm deep in the {f['side']} at ({x:g}, {y:g})")
        elif f["kind"] == "base":
            import manifold3d as m3
            mg = f["margin"]
            plate = m3.Manifold.cube([bb[3] - bb[0] + 2 * mg, bb[4] - bb[1] + 2 * mg, f["t"]], False)
            plate = plate.translate([bb[0] - mg, bb[1] - mg, zmin - f["t"] + 0.01])
            man = man + plate
            notes.append(f"base plate {f['t']:g} mm thick, {mg:g} mm wider than the part all round")
    for p in add:
        man = man + _to_manifold(load(p))
        notes.append(f"added {Path(p).name}")
    for p in cut:
        man = man - _to_manifold(load(p))
        notes.append(f"cut away {Path(p).name}")
    out = _from_manifold(man)
    out.apply_translation([0, 0, -out.bounds[0][2]])
    return out, notes


# ---------------------------------------------------------------- facts / save
def facts(m) -> dict:
    bodies = m.split(only_watertight=False) if len(m.faces) < 400000 else [m]
    return {"valid": bool(m.is_watertight and m.is_winding_consistent and m.volume > 0),
            "solids": int(len(bodies)), "faces": int(len(m.faces)), "volume": float(abs(m.volume)),
            "area": float(m.area), "bbox_min": m.bounds[0].tolist(), "bbox_max": m.bounds[1].tolist(),
            "bbox_size": [float(x) for x in m.extents], "cylinder_diameters": [], "source": "mesh"}


def save(m, folder: Path, name: str = "part") -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    stl, tmf = folder / f"{name}.stl", folder / f"{name}.3mf"
    m.export(str(stl))
    try:
        m.export(str(tmf))
    except Exception:
        tmf = None
    info = facts(m)
    info["files"] = [str(stl)] + ([str(tmf)] if tmf else [])
    (folder / f"{name}.cad.json").write_text(json.dumps(info, indent=1))
    return info


def build(src, folder: Path, *, unit: str = "mm", up: str | None = None, size=None, scale=None, rest: bool = False,
          flat_base: float = 0.0, holes=(), pockets=(), base=None, add=(), cut=()) -> tuple[dict, list[str]]:
    """The whole pipeline: source mesh -> repaired, placed, featured part.stl / part.3mf in the folder."""
    import shutil
    src = Path(src)
    folder.mkdir(parents=True, exist_ok=True)
    kept = folder / ("source" + src.suffix.lower())
    if src.resolve() != kept.resolve():
        shutil.copy(src, kept)
    m = load(kept, unit, up)
    notes = ([f"turned so the file's {up} axis points up"] if up and up != "z" else []) + [f"imported {src.name}: {len(m.faces):,} triangles, {' x '.join(f'{x:.3g}' for x in m.extents)} {unit}"
             .replace(f" {unit}", " mm") if unit == "mm" else
             f"imported {src.name}: {len(m.faces):,} triangles, {' x '.join(f'{x:.3g}' for x in m.extents)} mm "
             f"(file read in {unit})"]
    big = float(max(m.extents))
    if size is None and scale is None and (big < 2 or big > 2000):
        notes.append(f"WARNING: {big:.3g} mm overall - the file is probably in "
                     f"{'metres or inches' if big < 2 else 'micrometres'}: use --unit, --scale or --size")
    m, n = repair(m)
    notes += n
    m, n = place(m, size=size, scale=scale, rest=rest, flat_base=flat_base)
    notes += n
    feats = [parse_feature("hole", h) for h in holes] + [parse_feature("pocket", p) for p in pockets] + \
        ([parse_feature("base", str(base))] if base else [])
    if feats or add or cut:
        m, n = apply_features(m, feats, add, cut)
        notes += n
    info = save(m, folder)
    info["steps"] = notes
    (folder / "part.cad.json").write_text(json.dumps(info, indent=1))
    return info, notes
