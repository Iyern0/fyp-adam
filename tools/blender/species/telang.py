"""
Bunga Telang (Clitoria ternatea) - the blue pea vine, on a bamboo tripod.

HERO_B. The point of this asset is the two things the species is famous for in
a Malaysian garden: a scrambling vine that has to be given something to climb,
and the unmistakable blue-and-white pea flower.

Built at real scale: a 2 m tripod in a 40 cm pot, flowers ~4.5 cm across.

Entry point for the pipeline: `build_telang` (see tools/species/telang.json).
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

ROOT_GROUP_NAME = "Telang_Plant_GRP"
DEFAULT_EXPORT_DIR = None
EXPORT_FOR_MAYA = False

SEED = 42

# material slot order, referenced by index below
POT, SOIL, BAMBOO, STEM, LEAF, FLOWER, WING, KEEL = range(8)


def _materials():
    return [
        pl.make_material("M_Telang_Pot", (0.41, 0.19, 0.11), roughness=0.85),
        pl.make_material("M_Telang_Soil", (0.09, 0.06, 0.04), roughness=0.95),
        pl.make_material("M_Telang_Bamboo", (0.46, 0.35, 0.16), roughness=0.7),
        pl.make_material("M_Telang_Stem", (0.20, 0.33, 0.14), roughness=0.65),
        pl.make_material("M_Telang_Leaf", (0.10, 0.28, 0.10), roughness=0.55),
        pl.make_material("M_Telang_Flower", (0.09, 0.11, 0.55), roughness=0.45),
        pl.make_material("M_Telang_Wing", (0.17, 0.22, 0.66), roughness=0.45),
        pl.make_material("M_Telang_Keel", (0.93, 0.91, 0.82), roughness=0.5),
    ]


# --------------------------------------------------------------------- pot
def _pot(part):
    sides, z0, z1 = 16, 0.0, 0.26
    r_bottom, r_top, rim = 0.13, 0.195, 0.014
    ring0 = [Vector((math.cos(2 * math.pi * i / sides) * r_bottom,
                     math.sin(2 * math.pi * i / sides) * r_bottom, z0)) for i in range(sides)]
    ring1 = [Vector((math.cos(2 * math.pi * i / sides) * r_top,
                     math.sin(2 * math.pi * i / sides) * r_top, z1)) for i in range(sides)]
    ring2 = [Vector((math.cos(2 * math.pi * i / sides) * (r_top + rim),
                     math.sin(2 * math.pi * i / sides) * (r_top + rim), z1 + rim * 0.7))
             for i in range(sides)]
    ring3 = [Vector((math.cos(2 * math.pi * i / sides) * (r_top - 0.012),
                     math.sin(2 * math.pi * i / sides) * (r_top - 0.012), z1 + rim * 0.7))
             for i in range(sides)]
    for i in range(sides):
        n = (i + 1) % sides
        part.add_quad(ring0[i], ring0[n], ring1[n], ring1[i],
                      ((i / sides, 0), ((i + 1) / sides, 0), ((i + 1) / sides, 0.7), (i / sides, 0.7)), POT)
        part.add_quad(ring1[i], ring1[n], ring2[n], ring2[i],
                      ((i / sides, 0.7), ((i + 1) / sides, 0.7), ((i + 1) / sides, 0.8), (i / sides, 0.8)), POT)
        part.add_quad(ring2[i], ring2[n], ring3[n], ring3[i],
                      ((i / sides, 0.8), ((i + 1) / sides, 0.8), ((i + 1) / sides, 0.9), (i / sides, 0.9)), POT)
    # soil surface just below the rim
    soil_z = z1 - 0.01
    centre = Vector((0, 0, soil_z - 0.012))
    for i in range(sides):
        n = (i + 1) % sides
        a = Vector((math.cos(2 * math.pi * i / sides) * (r_top - 0.012),
                    math.sin(2 * math.pi * i / sides) * (r_top - 0.012), soil_z))
        b = Vector((math.cos(2 * math.pi * n / sides) * (r_top - 0.012),
                    math.sin(2 * math.pi * n / sides) * (r_top - 0.012), soil_z))
        part.add_tri(centre, a, b, ((0.5, 0.5), (0, 0), (1, 0)), SOIL)


# ----------------------------------------------------------------- trellis
def _trellis(part):
    apex = Vector((0.0, 0.0, 1.98))
    for k in range(3):
        ang = math.radians(90 + 120 * k)
        base = Vector((math.cos(ang) * 0.125, math.sin(ang) * 0.125, 0.24))
        path = [base, base.lerp(apex, 0.45) + Vector((0, 0, 0.02)), base.lerp(apex, 0.8), apex]
        pl.tube(part, path, 0.014, sides=6, mat=BAMBOO, cap_end=(k == 0), cap_start=False)
    # a light cross-tie so the tripod reads as built, not floating
    tie_z = 1.15
    for k in range(3):
        a0 = math.radians(90 + 120 * k)
        a1 = math.radians(90 + 120 * (k + 1))
        p0 = Vector((math.cos(a0) * 0.10, math.sin(a0) * 0.10, tie_z))
        p1 = Vector((math.cos(a1) * 0.10, math.sin(a1) * 0.10, tie_z))
        pl.tube(part, [p0, p0.lerp(p1, 0.5), p1], 0.007, sides=4, mat=BAMBOO)


# ------------------------------------------------------------------- vines
def _vine(part, rng, phase, turns, r0, r1, top, steps=64):
    path = pl.helix(Vector((0, 0, 0.24)), top, turns, r0, r1, steps, phase=phase)
    radii = [0.0085 - 0.0045 * (i / steps) for i in range(steps + 1)]
    pl.tube(part, path, radii, sides=5, mat=STEM, cap_end=False, cap_start=False)
    return path


def _leaflet(part, base, outward, up, length, width, rng, mat=LEAF):
    side = up.cross(outward).normalized()
    pl.blade(
        part, base, outward, side, length,
        half_width=lambda t: width * math.sin(math.pi * min(1.0, 0.15 + t * 0.85)) ** 0.8,
        segments=8, fold=0.18, droop=0.012, twist=rng.uniform(-0.25, 0.25),
        mat=mat, uv_scale=1.0,
    )


def _flower(part, origin, outward, up, rng):
    """Pea flower: upright banner, two wings, keel tucked below."""
    side = up.cross(outward).normalized()
    forward = (outward * 0.55 + up * 0.85).normalized()
    pl.paddle(part, origin, forward, up, 0.046, 0.030, segments=6, cup=0.42, mat=FLOWER)
    for sign in (-1.0, 1.0):
        wing_dir = (forward * 0.35 + side * (sign * 0.75) + up * 0.25).normalized()
        pl.paddle(part, origin + side * (sign * 0.008), wing_dir, up, 0.030, 0.020,
                  segments=5, cup=0.30, mat=WING)
    keel_dir = (forward * 0.30 - up * 0.55 + side * 0.1).normalized()
    pl.paddle(part, origin - up * 0.006, keel_dir, up, 0.021, 0.013, segments=4, cup=0.25, mat=KEEL)


# ------------------------------------------------------------------- build
def build_telang():
    rng = random.Random(SEED)
    mats = _materials()
    col = pl.new_collection(ROOT_GROUP_NAME)

    pot = pl.Part("Telang_Pot")
    _pot(pot)
    pot.to_object(col, mats)

    trellis = pl.Part("Telang_Trellis")
    _trellis(trellis)
    trellis.to_object(col, mats)

    vines = pl.Part("Telang_Vines")
    leaves = pl.Part("Telang_Leaves")
    flowers = pl.Part("Telang_Flowers")

    main = _vine(vines, rng, phase=0.0, turns=3.4, r0=0.165, r1=0.05, top=1.62, steps=64)
    _vine(vines, rng, phase=2.1, turns=2.6, r0=0.105, r1=0.035, top=1.45, steps=52)
    _vine(vines, rng, phase=4.3, turns=2.2, r0=0.085, r1=0.03, top=1.25, steps=44)

    # lateral shoots along the main vine, each with a pinnate leaf
    ctrl = Vector((0, 0, 0.24))
    shoots = 34
    for s in range(shoots):
        t = 0.05 + 0.93 * (s / (shoots - 1))
        idx = min(len(main) - 1, int(t * (len(main) - 1)))
        p = main[idx]
        outward = Vector((p.x - ctrl.x, p.y - ctrl.y, 0.0))
        if outward.length < 1e-6:
            outward = Vector((1, 0, 0))
        outward.normalize()
        outward = (outward + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0.0))).normalized()
        up = Vector((0, 0, 1))
        shot_len = rng.uniform(0.06, 0.13)
        tip = p + outward * shot_len + up * rng.uniform(0.01, 0.05)
        pl.tube(vines, [p, p.lerp(tip, 0.6), tip], 0.0035, sides=4, mat=STEM)

        for spread in (-0.95, -0.48, 0.0, 0.48, 0.95):
            ang = spread + rng.uniform(-0.06, 0.06)
            dir_out = (outward * math.cos(ang) + up.cross(outward) * math.sin(ang)).normalized()
            base = tip + dir_out * 0.004
            _leaflet(leaves, base, dir_out, up, rng.uniform(0.050, 0.072),
                     rng.uniform(0.021, 0.029), rng)

        if t > 0.42 and s % 2 == 0:
            for f in range(rng.choice((1, 1, 2))):
                fo = tip + outward * rng.uniform(0.004, 0.014) + up * rng.uniform(0.0, 0.025)
                _flower(flowers, fo, outward, up, rng)

    # a couple of young tendrils curling off the top
    for k in range(3):
        base = Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 1.72 + 0.04 * k))
        pts = [base]
        for i in range(8):
            ang = i * 0.9
            r = 0.02 * (1.0 - i / 9.0)
            pts.append(base + Vector((math.cos(ang) * r, math.sin(ang) * r, 0.035 * (i + 1))))
        pl.tube(vines, pts, [0.0022 - 0.0015 * (i / 8) for i in range(9)], sides=4, mat=STEM)

    for part in (vines, leaves, flowers):
        part.to_object(col, mats)

    print(f"[telang] built {len(col.all_objects)} parts")
    return col


# The pipeline calls `getattr(module, cfg["entry"])()`.
def build_plant():
    return build_telang()


if __name__ == "__main__":
    build_telang()
