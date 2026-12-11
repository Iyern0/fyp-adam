"""
Small procedural mesh helpers shared by the plant species generators.

Everything here builds plain vertex/face/UV lists that are handed to
`from_pydata`, which keeps the generators free of bmesh context juggling and
usable from `blender --background`.

Conventions: +Z is up while building, metres, one UV layer named "map1"
(the name Maya and Unity both round-trip).
"""

import math

import bpy
from mathutils import Vector


# ------------------------------------------------------------------ materials
def make_material(name, color, roughness=0.55, metallic=0.0, emission_strength=0.0):
    """Flat PBR material. Colour is linear RGB 0-1."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (color[0], color[1], color[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


# --------------------------------------------------------------------- meshes
class Part:
    """Accumulates quads/tris with per-loop UVs and per-face material slots."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.uvs = []
        self.mat_index = []

    # -- primitives ---------------------------------------------------------
    def _vert(self, co):
        self.verts.append((co[0], co[1], co[2]))
        return len(self.verts) - 1

    def add_quad(self, a, b, c, d, uv=None, mat=0):
        """Quad from 4 world positions; uv = 4 (u, v) pairs."""
        ia = self._vert(a)
        ib = self._vert(b)
        ic = self._vert(c)
        id_ = self._vert(d)
        self.faces.append((ia, ib, ic, id_))
        self.uvs.append(uv or ((0, 0), (0, 1), (1, 1), (1, 0)))
        self.mat_index.append(mat)

    def add_tri(self, a, b, c, uv=None, mat=0):
        ia = self._vert(a)
        ib = self._vert(b)
        ic = self._vert(c)
        self.faces.append((ia, ib, ic))
        self.uvs.append(uv or ((0, 0), (0, 1), (1, 1)))
        self.mat_index.append(mat)

    def add_strip(self, left_a, right_a, left_b, right_b, uv_a, uv_b, mat=0):
        """Quad between two cross-sections (left/right pairs of positions)."""
        self.add_quad(left_a, right_a, right_b, left_b, (uv_a[0], uv_a[1], uv_b[1], uv_b[0]), mat)

    # -- output -------------------------------------------------------------
    def to_object(self, collection, materials, smooth=True):
        mesh = bpy.data.meshes.new(self.name + "_mesh")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()

        uv_layer = mesh.uv_layers.new(name="map1")
        for poly_index, poly in enumerate(mesh.polygons):
            poly.material_index = self.mat_index[poly_index]
            poly.use_smooth = smooth
            loop_uvs = self.uvs[poly_index]
            for k, loop_index in enumerate(poly.loop_indices):
                uv_layer.data[loop_index].uv = loop_uvs[k]

        obj = bpy.data.objects.new(self.name, mesh)
        for mat in materials:
            mesh.materials.append(mat)
        collection.objects.link(obj)
        return obj


def new_collection(name):
    col = bpy.data.collections.get(name)
    if col:
        return col
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


# --------------------------------------------------------------------- shapes
def _ortho(axis):
    axis = axis.normalized()
    helper = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(helper).normalized()
    v = axis.cross(u).normalized()
    return u, v


def tube(part, path, radii, sides=6, mat=0, cap_start=True, cap_end=True, uv_scale=1.0):
    """Sweep a circular cross-section along a polyline."""
    if len(path) < 2:
        return
    rings = []
    for i, p in enumerate(path):
        if i == 0:
            direction = path[1] - path[0]
        elif i == len(path) - 1:
            direction = path[-1] - path[-2]
        else:
            direction = path[i + 1] - path[i - 1]
        if direction.length < 1e-9:
            direction = Vector((0, 0, 1))
        u, v = _ortho(direction)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            ring.append(p + u * (math.cos(ang) * r) + v * (math.sin(ang) * r))
        rings.append(ring)

    total = len(rings) - 1
    for i in range(total):
        v0 = i / max(1, total) * uv_scale
        v1 = (i + 1) / max(1, total) * uv_scale
        for s in range(sides):
            n = (s + 1) % sides
            part.add_quad(
                rings[i][s], rings[i][n], rings[i + 1][n], rings[i + 1][s],
                ((s / sides, v0), ((s + 1) / sides, v0), ((s + 1) / sides, v1), (s / sides, v1)),
                mat,
            )
    if cap_start:
        _cap(part, rings[0], mat, flip=True)
    if cap_end:
        _cap(part, rings[-1], mat, flip=False)


def _cap(part, ring, mat, flip):
    centre = sum(ring, Vector()) / len(ring)
    for s in range(len(ring)):
        n = (s + 1) % len(ring)
        if flip:
            part.add_tri(centre, ring[n], ring[s], ((0.5, 0.5), (0, 0), (1, 0)), mat)
        else:
            part.add_tri(centre, ring[s], ring[n], ((0.5, 0.5), (0, 0), (1, 0)), mat)


def blade(part, base, forward, side, length, half_width, segments=10, fold=0.22,
          droop=0.18, twist=0.0, mat=0, uv_scale=1.0, tip_sharp=0.75):
    """
    One leaf(l)et: a folded blade that arcing-droops along `forward`.

    half_width: callable(t) -> half width in metres, t in 0..1
    fold:       V-fold depth as a fraction of local half width (0 = flat)
    droop:      total sag in metres at the tip
    """
    forward = forward.normalized()
    side = (side - forward * side.dot(forward)).normalized()
    up = forward.cross(side).normalized()

    left = []
    right = []
    spine = []
    for i in range(segments + 1):
        t = i / segments
        w = max(1e-5, half_width(t))
        sag = -droop * (t ** 1.6)
        centre = base + forward * (length * t) + Vector((0, 0, sag))
        if twist:
            ang = twist * t
            s_dir = side * math.cos(ang) + up * math.sin(ang)
        else:
            s_dir = side
        # Sharpen the tip: last 25% pulls the edges together.
        tip_pull = 1.0 if t < tip_sharp else max(0.0, (1.0 - t) / max(1e-5, 1.0 - tip_sharp))
        w_eff = w * (tip_pull if t >= tip_sharp else 1.0)
        left.append(centre - s_dir * w_eff)
        right.append(centre + s_dir * w_eff)
        spine.append(centre + up * (fold * w_eff))

    for i in range(segments):
        v0 = i / segments * uv_scale
        v1 = (i + 1) / segments * uv_scale
        part.add_quad(left[i], left[i + 1], spine[i + 1], spine[i],
                      ((0.0, v0), (0.0, v1), (0.5, v1), (0.5, v0)), mat)
        part.add_quad(spine[i], spine[i + 1], right[i + 1], right[i],
                      ((0.5, v0), (0.5, v1), (1.0, v1), (1.0, v0)), mat)


def paddle(part, origin, forward, up, length, width, segments=6, cup=0.35, mat=0, uv_scale=1.0):
    """Rounded petal (used for the telang banner and wings)."""
    forward = forward.normalized()
    up = up.normalized()
    side = up.cross(forward).normalized()
    rows = []
    for i in range(segments + 1):
        t = i / segments
        # egg profile: narrow at the base, widest at 0.55, rounded tip
        w = width * math.sin(math.pi * min(1.0, t * 0.95)) ** 0.7
        centre = origin + forward * (length * t) + up * (cup * width * math.sin(math.pi * t) * 0.5)
        rows.append((centre - side * w, centre, centre + side * w))
    for i in range(segments):
        v0 = i / segments * uv_scale
        v1 = (i + 1) / segments * uv_scale
        part.add_quad(rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1],
                      ((0.0, v0), (0.0, v1), (0.5, v1), (0.5, v0)), mat)
        part.add_quad(rows[i][1], rows[i + 1][1], rows[i + 1][2], rows[i][2],
                      ((0.5, v0), (0.5, v1), (1.0, v1), (1.0, v0)), mat)


def helix(centre_axis_base, height, turns, radius_start, radius_end, steps, phase=0.0):
    """Points of a helix climbing +Z, used for vines."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        ang = phase + 2.0 * math.pi * turns * t
        r = radius_start + (radius_end - radius_start) * t
        pts.append(Vector((
            centre_axis_base.x + math.cos(ang) * r,
            centre_axis_base.y + math.sin(ang) * r,
            centre_axis_base.z + height * t,
        )))
    return pts
