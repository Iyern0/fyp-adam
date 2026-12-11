"""
Pandan (Pandanus amaryllifolius) - the fragrant screwpine.

HERO_C. One clump of three rosettes: long strap leaves that spiral around the
stem on a 137.5 degree phyllotaxis, arching over and drooping at the tips. The
leaf bases are pale, which is the other thing that makes the species readable
in a headset - a dark-green fan alone reads as "generic grass".

Real scale: clump ~1.1 m across, leaves 0.45-0.85 m.

Entry point for the pipeline: `build_pandan` (see tools/species/pandan.json).
"""

import math
import os
import random
import sys

import bpy
from mathutils import Vector

# plantlib lives one level up from the species folder
_BLENDER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BLENDER_DIR not in sys.path:
    sys.path.insert(0, _BLENDER_DIR)

import plantlib as pl  # noqa: E402

ROOT_GROUP_NAME = "Pandan_Plant_GRP"
DEFAULT_EXPORT_DIR = None
EXPORT_FOR_MAYA = False

SEED = 42

POT, SOIL, STEM, LEAF, LEAF_BASE = range(5)


def _materials():
    return [
        pl.make_material("M_Pandan_Pot", (0.40, 0.22, 0.13), roughness=0.85),
        pl.make_material("M_Pandan_Soil", (0.09, 0.06, 0.04), roughness=0.95),
        pl.make_material("M_Pandan_Stem", (0.45, 0.48, 0.28), roughness=0.7),
        pl.make_material("M_Pandan_Leaf", (0.13, 0.31, 0.11), roughness=0.5),
        pl.make_material("M_Pandan_LeafBase", (0.68, 0.71, 0.55), roughness=0.6),
    ]


def _pot(part, top_r=0.26, depth=0.34):
    sides, z0 = 18, 0.0
    z1 = z0 + depth
    r_bottom, rim = top_r * 0.66, 0.016
    ring0 = [Vector((math.cos(2 * math.pi * i / sides) * r_bottom,
                     math.sin(2 * math.pi * i / sides) * r_bottom, z0)) for i in range(sides)]
    ring1 = [Vector((math.cos(2 * math.pi * i / sides) * top_r,
                     math.sin(2 * math.pi * i / sides) * top_r, z1)) for i in range(sides)]
    ring2 = [Vector((math.cos(2 * math.pi * i / sides) * (top_r + rim),
                     math.sin(2 * math.pi * i / sides) * (top_r + rim), z1 + rim * 0.6))
             for i in range(sides)]
    ring3 = [Vector((math.cos(2 * math.pi * i / sides) * (top_r - 0.014),
                     math.sin(2 * math.pi * i / sides) * (top_r - 0.014), z1 + rim * 0.6))
             for i in range(sides)]
    for i in range(sides):
        n = (i + 1) % sides
        part.add_quad(ring0[i], ring0[n], ring1[n], ring1[i],
                      ((i / sides, 0), ((i + 1) / sides, 0), ((i + 1) / sides, 0.7), (i / sides, 0.7)), POT)
        part.add_quad(ring1[i], ring1[n], ring2[n], ring2[i],
                      ((i / sides, 0.7), ((i + 1) / sides, 0.7), ((i + 1) / sides, 0.8), (i / sides, 0.8)), POT)
        part.add_quad(ring2[i], ring2[n], ring3[n], ring3[i],
                      ((i / sides, 0.8), ((i + 1) / sides, 0.8), ((i + 1) / sides, 0.9), (i / sides, 0.9)), POT)
    centre = Vector((0, 0, z1 - 0.014))
    for i in range(sides):
        n = (i + 1) % sides
        a = ring3[i].copy()
        b = ring3[n].copy()
        a.z = z1 - 0.002
        b.z = z1 - 0.002
        part.add_tri(centre, a, b, ((0.5, 0.5), (0, 0), (1, 0)), SOIL)
    return z1


def _leaf(part, rng, base, forward, length, width, mat=LEAF, base_mat=LEAF_BASE):
    """One strap leaf: pale sheathing base, then a long V-folded blade."""
    forward = forward.normalized()
    up = Vector((0, 0, 1))
    side = up.cross(forward)
    if side.length < 1e-5:
        side = Vector((1, 0, 0))
    side.normalize()

    # sheath: two short quads wrapping the stem at the base
    sheath_len = min(0.09, length * 0.18)
    sheath_w = width * 0.55
    pl.blade(
        part, base, forward, side, sheath_len,
        half_width=lambda t: sheath_w * (0.55 + 0.45 * t),
        segments=2, fold=0.10, droop=0.0, mat=base_mat, uv_scale=1.0, tip_sharp=1.0,
    )

    blade_base = base + forward * sheath_len * 0.85
    blade_len = length - sheath_len * 0.85

    def width_profile(t):
        # strap: widest at ~30 %, taper to a fine point
        if t < 0.3:
            k = 0.55 + 0.45 * (t / 0.3)
        else:
            k = (1.0 - (t - 0.3) / 0.7) ** 0.85
        return max(1e-4, width * 0.5 * k)

    pl.blade(
        part, blade_base, forward, side, blade_len,
        half_width=width_profile,
        segments=22, fold=0.34, droop=0.28 + rng.uniform(-0.05, 0.08),
        twist=rng.uniform(-0.55, 0.55), mat=mat, uv_scale=1.0, tip_sharp=0.82,
    )


def _rosette(part_leaves, part_stem, rng, origin, scale=1.0, leaves=16, tilt=0.0):
    stem_h = 0.10 * scale
    pl.tube(part_stem, [origin, origin + Vector((0, 0, stem_h))], 0.022 * scale, sides=6, mat=STEM)
    top = origin + Vector((0, 0, stem_h))

    golden = math.radians(137.5)
    for k in range(leaves):
        frac = k / max(1, leaves - 1)
        azim = golden * k + (tilt or 0.0)
        pitch = math.radians(78.0 - 58.0 * frac) + math.radians(rng.uniform(-4, 4))
        fwd = Vector((math.cos(azim) * math.cos(pitch),
                      math.sin(azim) * math.cos(pitch),
                      math.sin(pitch)))
        base = top + Vector((math.cos(azim), math.sin(azim), 0.0)) * (0.018 * scale)
        base.z += rng.uniform(0.0, 0.02)
        length = (0.46 + 0.38 * (1.0 - abs(frac - 0.45) * 1.4)) * scale * rng.uniform(0.92, 1.06)
        width = (0.052 + 0.016 * (1.0 - frac)) * scale * rng.uniform(0.9, 1.08)
        _leaf(part_leaves, rng, base, fwd, max(0.18, length), width)


def build_pandan():
    rng = random.Random(SEED)
    mats = _materials()
    col = pl.new_collection(ROOT_GROUP_NAME)

    pot = pl.Part("Pandan_Pot")
    pot_top = _pot(pot)
    pot.to_object(col, mats)

    stems = pl.Part("Pandan_Stems")
    leaves = pl.Part("Pandan_Leaves")

    # three offsets from the same pot: the species grows as a dense clump
    clumps = (
        (Vector((0.0, 0.0, pot_top)), 1.00, 17, 0.0),
        (Vector((0.085, 0.045, pot_top - 0.01)), 0.86, 14, 1.9),
        (Vector((-0.075, 0.060, pot_top - 0.01)), 0.80, 13, 3.4),
    )
    for origin, scale, count, tilt in clumps:
        _rosette(leaves, stems, rng, origin, scale=scale, leaves=count, tilt=tilt)

    stems.to_object(col, mats)
    leaves.to_object(col, mats)

    print(f"[pandan] built {len(col.all_objects)} parts")
    return col


# The pipeline calls `getattr(module, cfg["entry"])()`.
def build_plant():
    return build_pandan()


if __name__ == "__main__":
    build_pandan()
