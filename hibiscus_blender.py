"""
Hibiscus rosa-sinensis (Bunga Raya) — Photorealistic & Maya-Ready 3D Generator
=============================================================================
Builds an extra-large, mature flowering classic red Malaysian Bunga Raya bush
(~2.1 m tall, ~1.7 m wide, ~8 cm thick gnarled woody trunk) with:
  - Soil_Mound_GRP    : Organic clumpy loam mound, 90 clods/pebbles, fallen dry
                        leaves, twigs, and fallen petals (hide to inspect roots!)
  - Roots_GRP         : 8 thick surface-flared buttress roots gripping the soil
                        + deep gnarled taproot & 70+ branching feeder rootlets
  - Stem_Branches_GRP : Fluted ~8 cm woody trunk splitting into 7 primary limbs,
                        18 secondary branches, and 24 fresh-green shoots
  - Leaves_GRP        : ~190 closed-solid serrated leaves with raised underside
                        midribs, quilted veins, and baked 1024x1024 PBR maps
  - Flowers_GRP       : 11 hero Bunga Raya blooms (~16-18 cm wide): solid ruffled
                        petals, dark velvet maroon throat, 10-ribbed curved stamen
                        column, 90 filaments + bilobed golden anthers, 5 ruby stigmas
  - Buds_GRP          : 8 developing conical buds at varied unfurling stages

Zero-loss Blender -> Maya design:
  - Generates 1024x1024 PNG PBR textures (Albedo, Normal, Roughness, Subsurface)
    using Blender's built-in numpy — zero un-exportable procedural nodes.
  - Zero N-gons (strictly quads & triangles), solid manifold petals/leaves, UV
    set named "map1", Maya-safe group/mesh/material names, no unapplied modifiers.
  - Automatically exports FBX + USD + textures + hibiscus_materials.json to
    EXPORT_DIR when run in Blender, ready for hibiscus_maya_import.py.

Model only — no cameras or lights are created or modified.
Compatible with Blender 4.2 - 4.5+ LTS (with Blender 3.6 LTS fallbacks).

HOW TO USE:
  1. In Blender -> Scripting tab -> "+ New" -> Paste this script -> Alt+P.
  2. In Maya    -> Script Editor (Python) -> run hibiscus_maya_import.py.
"""

import json
import math
import os
import random
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Quaternion, Euler

# ==============================================================================
# USER CONFIGURATION KNOBS
# ==============================================================================
SEED = 42
REMOVE_DEFAULT_CUBE = True
PLANT_SCALE = 1.0
TEX_SIZE = 1024
EXPORT_FOR_MAYA = True
DEFAULT_EXPORT_DIR = r"c:\Users\kiifu\Desktop\fyp adam\maya_export"

ROOT_GROUP_NAME = "Hibiscus_Plant_GRP"
MAT_PREFIX = "M_Hibiscus_"
TEX_PREFIX = "Hibiscus_Tex_"
UV_NAME = "map1"

# ==============================================================================
# BLENDER 3.6 - 4.5+ COMPATIBILITY & CLEANUP HELPERS
# ==============================================================================

def resolve_export_dir():
    """Return a valid writable export directory."""
    parent = os.path.dirname(DEFAULT_EXPORT_DIR)
    if os.path.isdir(parent):
        return DEFAULT_EXPORT_DIR
    return os.path.join(os.path.expanduser("~"), "Desktop", "hibiscus_maya_export")


def set_bsdf(bsdf, names, value):
    """Set the first matching Principled BSDF input across Blender 3.6 - 4.5+."""
    for name in names:
        sock = bsdf.inputs.get(name)
        if sock is not None:
            sock.default_value = value
            return sock
    return None


def apply_smooth_shading(mesh):
    """Apply smooth shading without deprecated Blender 3.x auto_smooth calls."""
    for poly in mesh.polygons:
        poly.use_smooth = True


def ensure_uv_layer(bm, name=UV_NAME):
    """Return an existing or newly created UV layer named 'map1'."""
    layer = bm.loops.layers.uv.get(name)
    if layer is None:
        layer = bm.loops.layers.uv.new(name)
    return layer


def _remove_collection_recursive(col):
    """Recursively unlink and remove all objects and sub-collections inside col."""
    for child in list(col.children):
        _remove_collection_recursive(child)
    for obj in list(col.objects):
        mesh_data = obj.data if obj.type == "MESH" else None
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh_data is not None and mesh_data.users == 0:
            bpy.data.meshes.remove(mesh_data)
    bpy.data.collections.remove(col)


def cleanup_previous():
    """Idempotently clean up a previous Hibiscus_Plant_GRP build and optional Cube."""
    existing = bpy.data.collections.get(ROOT_GROUP_NAME)
    if existing is not None:
        _remove_collection_recursive(existing)

    # Catch any orphaned Empty hierarchy named Hibiscus_Plant_GRP if unlinked
    old_rig = bpy.data.objects.get(ROOT_GROUP_NAME)
    if old_rig is not None:
        bpy.data.objects.remove(old_rig, do_unlink=True)

    for mat in list(bpy.data.materials):
        if mat.name.startswith(MAT_PREFIX) and mat.users == 0:
            bpy.data.materials.remove(mat)

    for img in list(bpy.data.images):
        if img.name.startswith(TEX_PREFIX) and img.users == 0:
            bpy.data.images.remove(img)

    if REMOVE_DEFAULT_CUBE:
        cube = bpy.data.objects.get("Cube")
        if cube is not None and cube.type == "MESH":
            cube_mesh = cube.data
            bpy.data.objects.remove(cube, do_unlink=True)
            if cube_mesh is not None and cube_mesh.users == 0:
                bpy.data.meshes.remove(cube_mesh)


def build_hierarchy():
    """Create Maya-safe Collections and matching Empty group hierarchy."""
    scene_col = bpy.context.scene.collection
    root_col = bpy.data.collections.new(ROOT_GROUP_NAME)
    scene_col.children.link(root_col)

    group_names = [
        "Soil_Mound_GRP",
        "Roots_GRP",
        "Stem_Branches_GRP",
        "Leaves_GRP",
        "Flowers_GRP",
        "Buds_GRP",
    ]

    rig = bpy.data.objects.new(ROOT_GROUP_NAME, None)
    rig.empty_display_type = "PLAIN_AXES"
    rig.empty_display_size = 0.14
    rig.location = Vector((0.0, 0.0, 0.0))
    rig.scale = Vector((PLANT_SCALE, PLANT_SCALE, PLANT_SCALE))
    root_col.objects.link(rig)

    subs = {}
    grp_empties = {}
    for gname in group_names:
        sub_col = bpy.data.collections.new(gname)
        root_col.children.link(sub_col)
        subs[gname] = sub_col

        grp = bpy.data.objects.new(gname, None)
        grp.empty_display_type = "PLAIN_AXES"
        grp.empty_display_size = 0.06
        grp.location = Vector((0.0, 0.0, 0.0))
        grp.parent = rig
        sub_col.objects.link(grp)
        grp_empties[gname] = grp

    return root_col, subs, rig, grp_empties


def create_mesh_object(name, bm, collection, materials, parent=None):
    """Finalize a zero-N-gon BMesh into a smooth-shaded mesh object."""
    mesh = bpy.data.meshes.new(name + "_Shape")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    apply_smooth_shading(mesh)
    for mat in materials:
        mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


# ==============================================================================
# BUILT-IN NUMPY PBR TEXTURE GENERATOR (100% PORTABLE TO MAYA)
# ==============================================================================

def _value_noise_2d(u, v, res_u, res_v, seed):
    """Vectorized tileable smoothstep 2D value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((res_v, res_u), dtype=np.float32)

    fu = u * res_u
    fv = v * res_v
    iu0 = np.floor(fu).astype(np.int32) % res_u
    iv0 = np.floor(fv).astype(np.int32) % res_v
    iu1 = (iu0 + 1) % res_u
    iv1 = (iv0 + 1) % res_v

    du = fu - np.floor(fu)
    dv = fv - np.floor(fv)
    su = du * du * (3.0 - 2.0 * du)
    sv = dv * dv * (3.0 - 2.0 * dv)

    g00 = grid[iv0, iu0]
    g10 = grid[iv0, iu1]
    g01 = grid[iv1, iu0]
    g11 = grid[iv1, iu1]

    nx0 = g00 + su * (g10 - g00)
    nx1 = g01 + su * (g11 - g01)
    return nx0 + sv * (nx1 - nx0)


def _fbm_2d(u, v, octaves=4, base_res_u=8, base_res_v=8, seed=1):
    """Multi-octave fractional Brownian motion in [0, 1]."""
    total = np.zeros_like(u, dtype=np.float32)
    amp = 1.0
    norm = 0.0
    ru, rv = base_res_u, base_res_v
    for oct_i in range(octaves):
        total += amp * _value_noise_2d(u, v, ru, rv, seed + oct_i * 97)
        norm += amp
        amp *= 0.5
        ru *= 2
        rv *= 2
    return total / max(norm, 1e-6)


def _height_to_normal(height, strength=3.0):
    """Convert a 2D height field [0, 1] to OpenGL tangent-space RGBA normal map."""
    dh_dv, dh_du = np.gradient(height.astype(np.float32))
    h, w = height.shape
    scale_u = strength * (w / 512.0)
    scale_v = strength * (h / 512.0)
    nx = -dh_du * scale_u
    ny = -dh_dv * scale_v
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    out = np.empty((h, w, 4), dtype=np.float32)
    out[..., 0] = np.clip(0.5 + 0.5 * nx * inv_len, 0.0, 1.0)
    out[..., 1] = np.clip(0.5 + 0.5 * ny * inv_len, 0.0, 1.0)
    out[..., 2] = np.clip(0.5 + 0.5 * nz * inv_len, 0.0, 1.0)
    out[..., 3] = 1.0
    return out


def _gray_to_rgba(val):
    """Convert scalar 2D array in [0, 1] to RGBA float32."""
    h, w = val.shape
    out = np.empty((h, w, 4), dtype=np.float32)
    c = np.clip(val, 0.0, 1.0)
    out[..., 0] = c
    out[..., 1] = c
    out[..., 2] = c
    out[..., 3] = 1.0
    return out


def _rgb_to_rgba(r, g, b):
    """Pack three 2D float channels in [0, 1] to RGBA float32."""
    h, w = r.shape
    out = np.empty((h, w, 4), dtype=np.float32)
    out[..., 0] = np.clip(r, 0.0, 1.0)
    out[..., 1] = np.clip(g, 0.0, 1.0)
    out[..., 2] = np.clip(b, 0.0, 1.0)
    out[..., 3] = 1.0
    return out


def _smoothstep_np(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _save_image_png(tex_key, arr_rgba, tex_dir, filename, colorspace):
    """Create Blender image from float32 RGBA array, save PNG, and pack."""
    os.makedirs(tex_dir, exist_ok=True)
    filepath = os.path.join(tex_dir, filename)
    h, w, _ = arr_rgba.shape
    img_name = TEX_PREFIX + tex_key
    img = bpy.data.images.new(img_name, width=w, height=h, alpha=True)
    # CRITICAL: Set colorspace BEFORE writing pixels (changing it after frees buffers -> black!).
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    img.pixels.foreach_set(np.ascontiguousarray(arr_rgba, dtype=np.float32).ravel())
    if hasattr(img, "update"):
        img.update()
    img.filepath_raw = filepath
    img.file_format = "PNG"
    img.save()
    try:
        img.pack()
    except Exception:
        pass
    return img, filename


def generate_pbr_textures(tex_dir, tex_size=1024):
    """Generate 1024x1024 botanical PBR textures and return (images_dict, files_dict)."""
    lin = np.linspace(0.0, 1.0, tex_size, dtype=np.float32)
    v, u = np.meshgrid(lin, lin, indexing="ij") # v=row (0 bottom -> 1 top), u=col (0->1)
    imgs = {}
    files = {}

    def _reg(key, arr, fname, cs):
        img, rel = _save_image_png(key, arr, tex_dir, fname, cs)
        imgs[key] = img
        files[key] = rel

    # --- 1. PETAL (Classic Bunga Raya: deep velvet maroon throat -> vivid scarlet) ---
    n_petal = _fbm_2d(u, v, octaves=4, base_res_u=12, base_res_v=12, seed=101)
    n_fine = _fbm_2d(u, v, octaves=3, base_res_u=48, base_res_v=48, seed=102)
    u_cent = u - 0.5
    vein_wave = np.sin((u_cent * 42.0 + 0.55 * n_petal) * math.pi)
    vein_lines = np.power(np.clip(0.5 + 0.5 * vein_wave, 0.0, 1.0), 4.0) * _smoothstep_np(0.08, 0.45, v)
    starburst = v + 0.085 * (n_petal - 0.5) + 0.055 * np.sin(u_cent * 34.0) * (1.0 - 0.6 * v)

    t_throat = _smoothstep_np(0.11, 0.25, starburst)
    t_mid = _smoothstep_np(0.22, 0.48, starburst)
    t_edge = _smoothstep_np(0.58, 0.96, starburst)

    # Deep velvet maroon throat -> rich crimson -> luminous scarlet -> bright outer edge (sRGB)
    pr = 0.200 * (1.0 - t_throat) + 0.580 * t_throat * (1.0 - t_mid) + 0.890 * t_mid + 0.060 * t_edge
    pg = 0.015 * (1.0 - t_throat) + 0.040 * t_throat * (1.0 - t_mid) + 0.100 * t_mid + 0.050 * t_edge
    pb = 0.035 * (1.0 - t_throat) + 0.070 * t_throat * (1.0 - t_mid) + 0.130 * t_mid + 0.040 * t_edge

    # Subtle darker radiating veins + micro-velvet variation
    pr = pr * (1.0 - 0.26 * vein_lines) + 0.05 * (n_fine - 0.5)
    pg = pg * (1.0 - 0.32 * vein_lines)
    pb = pb * (1.0 - 0.20 * vein_lines)

    petal_h = 0.50 + 0.22 * vein_lines + 0.14 * n_petal + 0.08 * n_fine
    petal_rough = 0.72 * (1.0 - t_throat) + 0.42 * t_throat + 0.08 * (n_fine - 0.5)
    petal_sss = 0.08 + 0.36 * t_throat + 0.10 * t_edge

    _reg("petal_albedo", _rgb_to_rgba(pr, pg, pb), "petal_albedo.png", "sRGB")
    _reg("petal_normal", _height_to_normal(petal_h, 2.2), "petal_normal.png", "Non-Color")
    _reg("petal_roughness", _gray_to_rgba(petal_rough), "petal_roughness.png", "Non-Color")
    _reg("petal_sss", _gray_to_rgba(petal_sss), "petal_sss.png", "Non-Color")

    # --- 2. HIBISCUS LEAF VENATION (Shared Normal/Roughness/SSS + Mature & Young Albedo) ---
    n_leaf = _fbm_2d(u, v, octaves=4, base_res_u=10, base_res_v=10, seed=201)
    n_net = _fbm_2d(u, v, octaves=3, base_res_u=44, base_res_v=44, seed=202)
    abs_uc = np.abs(u - 0.5) * 2.0 # 0 at midrib -> 1 at leaf margin

    # Central tapering midrib
    midrib_w = 0.030 * (1.0 - 0.72 * v) + 0.004
    midrib = np.exp(-((abs_uc / midrib_w) ** 2)) * (1.0 - 0.3 * (v ** 3))

    # 7 pairs of arching pinnate lateral veins curving toward leaf tip
    v_warped = v - 0.34 * (abs_uc ** 1.18) + 0.018 * (n_leaf - 0.5)
    lat_phase = np.sin(v_warped * 15.0 * math.pi)
    lat_vein = np.exp(-(((1.0 - lat_phase) * 4.5) ** 2)) * _smoothstep_np(0.04, 0.18, v) * (1.0 - _smoothstep_np(0.76, 0.98, abs_uc))

    # Subtle reticulated veinlet net
    net_vein = np.power(np.clip(1.0 - np.abs(n_net - 0.5) * 5.0, 0.0, 1.0), 2.0) * 0.25
    vein_mask = np.clip(np.maximum(midrib, lat_vein * 0.80), 0.0, 1.0)

    # Embossed midrib + impressed pinnate channels + quilted leaf puffs
    leaf_h = 0.50 + 0.30 * midrib - 0.20 * lat_vein + 0.08 * (n_leaf - 0.5) - 0.05 * net_vein
    leaf_rough = 0.24 + 0.26 * vein_mask + 0.10 * n_net
    leaf_sss = 0.14 + 0.10 * (1.0 - vein_mask) + 0.06 * v

    # Mature deep emerald tropical green (sRGB)
    mr = 0.090 + 0.045 * n_leaf + 0.210 * vein_mask + 0.025 * net_vein
    mg = 0.280 + 0.085 * n_leaf + 0.240 * vein_mask + 0.040 * net_vein
    mb = 0.070 + 0.025 * n_leaf + 0.090 * vein_mask

    # Young fresh upper shoot green (sRGB)
    yr = 0.220 + 0.060 * n_leaf + 0.220 * vein_mask
    yg = 0.470 + 0.110 * n_leaf + 0.210 * vein_mask
    yb = 0.120 + 0.035 * n_leaf + 0.100 * vein_mask

    _reg("leaf_mature_albedo", _rgb_to_rgba(mr, mg, mb), "leaf_mature_albedo.png", "sRGB")
    _reg("leaf_young_albedo", _rgb_to_rgba(yr, yg, yb), "leaf_young_albedo.png", "sRGB")
    _reg("leaf_normal", _height_to_normal(leaf_h, 3.0), "leaf_normal.png", "Non-Color")
    _reg("leaf_roughness", _gray_to_rgba(leaf_rough), "leaf_roughness.png", "Non-Color")
    _reg("leaf_sss", _gray_to_rgba(leaf_sss), "leaf_sss.png", "Non-Color")

    # Dry fallen leaf (sRGB)
    dr = 0.42 + 0.16 * n_leaf - 0.07 * vein_mask
    dg = 0.27 + 0.11 * n_leaf - 0.05 * vein_mask
    db = 0.13 + 0.06 * n_leaf
    _reg("dry_leaf_albedo", _rgb_to_rgba(dr, dg, db), "dry_leaf_albedo.png", "sRGB")
    _reg("dry_leaf_normal", _height_to_normal(leaf_h, 3.8), "dry_leaf_normal.png", "Non-Color")

    # --- 3. STEM BARK -> GREEN SHOOT (UV V encodes woodiness: 0=bark, 1=green) ---
    n_bark_long = _fbm_2d(u, v * 0.25, octaves=5, base_res_u=24, base_res_v=6, seed=301)
    n_lenticel = _fbm_2d(u * 0.5, v * 2.5, octaves=2, base_res_u=16, base_res_v=48, seed=302)
    lenticel = _smoothstep_np(0.72, 0.86, n_lenticel) * (1.0 - _smoothstep_np(0.55, 0.78, v))

    wood_f = 1.0 - _smoothstep_np(0.52, 0.76, v + 0.08 * (n_bark_long - 0.5))

    # Fissured grey-brown hibiscus bark with pale lenticels (sRGB)
    br = 0.240 + 0.150 * n_bark_long + 0.18 * lenticel
    bg = 0.200 + 0.125 * n_bark_long + 0.15 * lenticel
    bb = 0.155 + 0.095 * n_bark_long + 0.11 * lenticel

    # Fresh green herbaceous shoot (sRGB)
    gr = 0.195 + 0.085 * n_bark_long
    gg = 0.410 + 0.135 * n_bark_long
    gb = 0.110 + 0.045 * n_bark_long

    sr = br * wood_f + gr * (1.0 - wood_f)
    sg = bg * wood_f + gg * (1.0 - wood_f)
    sb = bb * wood_f + gb * (1.0 - wood_f)

    stem_h = (0.50 + 0.42 * (n_bark_long - 0.5) + 0.18 * lenticel) * wood_f + (0.50 + 0.08 * (n_bark_long - 0.5)) * (1.0 - wood_f)
    stem_rough = 0.84 * wood_f + 0.46 * (1.0 - wood_f) + 0.06 * (n_bark_long - 0.5)

    _reg("stem_bark_albedo", _rgb_to_rgba(sr, sg, sb), "stem_bark_albedo.png", "sRGB")
    _reg("stem_bark_normal", _height_to_normal(stem_h, 4.2), "stem_bark_normal.png", "Non-Color")
    _reg("stem_bark_roughness", _gray_to_rgba(stem_rough), "stem_bark_roughness.png", "Non-Color")

    # --- 4. ROOTS (Fibrous earthy warm-brown root bark, sRGB) ---
    n_root = _fbm_2d(u, v * 0.30, octaves=5, base_res_u=22, base_res_v=6, seed=401)
    n_dirt = _fbm_2d(u, v, octaves=3, base_res_u=16, base_res_v=16, seed=402)
    rr = 0.300 + 0.195 * n_root - 0.065 * _smoothstep_np(0.55, 0.85, n_dirt)
    rg = 0.200 + 0.145 * n_root - 0.045 * _smoothstep_np(0.55, 0.85, n_dirt)
    rb = 0.120 + 0.095 * n_root
    _reg("root_albedo", _rgb_to_rgba(rr, rg, rb), "root_albedo.png", "sRGB")
    _reg("root_normal", _height_to_normal(n_root, 4.5), "root_normal.png", "Non-Color")
    _reg("root_roughness", _gray_to_rgba(0.76 + 0.16 * n_dirt), "root_roughness.png", "Non-Color")

    # --- 5. SOIL MOUND & PEBBLES (sRGB) ---
    n_soil_macro = _fbm_2d(u, v, octaves=5, base_res_u=12, base_res_v=12, seed=501)
    n_soil_grain = _fbm_2d(u, v, octaves=3, base_res_u=64, base_res_v=64, seed=502)
    peat = _smoothstep_np(0.76, 0.88, n_soil_grain)
    sl_r = 0.185 + 0.165 * n_soil_macro + 0.11 * peat
    sl_g = 0.125 + 0.115 * n_soil_macro + 0.08 * peat
    sl_b = 0.078 + 0.072 * n_soil_macro + 0.05 * peat
    _reg("soil_albedo", _rgb_to_rgba(sl_r, sl_g, sl_b), "soil_albedo.png", "sRGB")
    _reg("soil_normal", _height_to_normal(0.6 * n_soil_macro + 0.4 * n_soil_grain, 5.5), "soil_normal.png", "Non-Color")
    _reg("soil_roughness", _gray_to_rgba(0.84 + 0.12 * n_soil_grain), "soil_roughness.png", "Non-Color")

    n_peb = _fbm_2d(u, v, octaves=4, base_res_u=14, base_res_v=14, seed=503)
    _reg("pebble_albedo", _rgb_to_rgba(0.30 + 0.20 * n_peb, 0.25 + 0.18 * n_peb, 0.20 + 0.15 * n_peb), "pebble_albedo.png", "sRGB")
    _reg("pebble_normal", _height_to_normal(n_peb, 3.4), "pebble_normal.png", "Non-Color")

    # --- 6. CALYX, STAMEN COLUMN, FILAMENT, ANTHER, STIGMA (sRGB) ---
    n_cal = _fbm_2d(u, v, octaves=3, base_res_u=20, base_res_v=12, seed=601)
    rib_c = 0.5 + 0.5 * np.cos(u * 10.0 * math.pi)
    _reg("calyx_albedo", _rgb_to_rgba(0.195 + 0.125 * rib_c, 0.430 + 0.150 * rib_c, 0.115 + 0.065 * n_cal), "calyx_albedo.png", "sRGB")
    _reg("calyx_normal", _height_to_normal(0.65 * rib_c + 0.35 * n_cal, 2.8), "calyx_normal.png", "Non-Color")

    # Stamen column: deep crimson base (v=0) -> translucent rose-pink shaft (v=1)
    st_t = _smoothstep_np(0.05, 0.85, v)
    st_rib = 0.5 + 0.5 * np.cos(u * 20.0 * math.pi)
    _reg(
        "stamen_albedo",
        _rgb_to_rgba(
            0.46 + 0.42 * st_t + 0.05 * st_rib,
            0.04 + 0.29 * st_t,
            0.09 + 0.38 * st_t,
        ),
        "stamen_albedo.png",
        "sRGB",
    )

    n_fil = _fbm_2d(u, v, octaves=2, base_res_u=8, base_res_v=16, seed=701)
    _reg("filament_albedo", _rgb_to_rgba(0.86 + 0.07 * n_fil, 0.38 + 0.08 * n_fil, 0.52 + 0.08 * n_fil), "filament_albedo.png", "sRGB")

    n_ant = _fbm_2d(u, v, octaves=3, base_res_u=48, base_res_v=48, seed=801)
    _reg("anther_albedo", _rgb_to_rgba(0.92 + 0.07 * n_ant, 0.68 + 0.18 * n_ant, 0.08 + 0.12 * n_ant), "anther_albedo.png", "sRGB")
    _reg("anther_normal", _height_to_normal(n_ant, 4.2), "anther_normal.png", "Non-Color")

    n_stig = _fbm_2d(u, v, octaves=3, base_res_u=56, base_res_v=56, seed=901)
    _reg("stigma_albedo", _rgb_to_rgba(0.42 + 0.16 * n_stig, 0.03 + 0.04 * n_stig, 0.07 + 0.06 * n_stig), "stigma_albedo.png", "sRGB")
    _reg("stigma_normal", _height_to_normal(n_stig, 3.8), "stigma_normal.png", "Non-Color")

    return imgs, files


# ==============================================================================
# PORTABLE PBR MATERIAL BUILDER (IMAGE TEXTURES ONLY — ZERO PROCEDURAL NODES)
# ==============================================================================

def _build_image_material(
    short_name,
    imgs,
    files,
    albedo_key,
    normal_key=None,
    normal_strength=1.0,
    rough_key=None,
    rough_scalar=0.5,
    sss_key=None,
    sss_weight=0.0,
    sss_scale=0.005,
    coat_weight=0.0,
    coat_roughness=0.2,
    specular=0.35,
    viewport_rgba=(0.5, 0.5, 0.5, 1.0),
):
    """Build a Maya-portable Blender material using only Image Texture nodes."""
    mat = bpy.data.materials.new(name=MAT_PREFIX + short_name)
    if getattr(getattr(bpy, "app", None), "version", (4, 0, 0)) < (5, 0, 0):
        mat.use_nodes = True
    # Set solid-view display color & roughness so even Solid shading shows real colors
    mat.diffuse_color = viewport_rgba
    mat.roughness = rough_scalar

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (550, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo
    tex_col = nodes.new("ShaderNodeTexImage")
    tex_col.location = (-260, 260)
    tex_col.image = imgs[albedo_key]
    links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

    # Roughness
    if rough_key is not None:
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.location = (-260, 0)
        tex_r.image = imgs[rough_key]
        links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = rough_scalar

    # Normal Map
    if normal_key is not None:
        tex_n = nodes.new("ShaderNodeTexImage")
        tex_n.location = (-420, -260)
        tex_n.image = imgs[normal_key]
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.location = (-120, -260)
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Subsurface Scattering
    if sss_key is not None:
        tex_s = nodes.new("ShaderNodeTexImage")
        tex_s.location = (-260, -520)
        tex_s.image = imgs[sss_key]
        sss_sock = set_bsdf(bsdf, ("Subsurface Weight", "Subsurface"), sss_weight)
        if sss_sock is not None:
            links.new(tex_s.outputs["Color"], sss_sock)
        set_bsdf(bsdf, ("Subsurface Scale",), sss_scale)
    elif sss_weight > 0.0:
        set_bsdf(bsdf, ("Subsurface Weight", "Subsurface"), sss_weight)
        set_bsdf(bsdf, ("Subsurface Scale",), sss_scale)

    set_bsdf(bsdf, ("Specular IOR Level", "Specular"), specular)
    if coat_weight > 0.0:
        set_bsdf(bsdf, ("Coat Weight", "Clearcoat"), coat_weight)
        set_bsdf(bsdf, ("Coat Roughness", "Clearcoat Roughness"), coat_roughness)

    manifest_entry = {
        "albedo": files[albedo_key],
        "normal": files[normal_key] if normal_key else None,
        "normal_strength": normal_strength,
        "roughness": files[rough_key] if rough_key else None,
        "roughness_scalar": rough_scalar,
        "subsurface_map": files[sss_key] if sss_key else None,
        "subsurface_weight": sss_weight,
        "subsurface_scale": sss_scale,
        "coat_weight": coat_weight,
        "coat_roughness": coat_roughness,
        "specular": specular,
    }
    return mat, manifest_entry


def build_materials(export_dir):
    """Generate PBR PNG maps and build all 13 Maya-portable materials."""
    tex_dir = os.path.join(export_dir, "textures")
    imgs, files = generate_pbr_textures(tex_dir, tex_size=TEX_SIZE)

    specs = [
        ("Soil",        "soil_albedo",        "soil_normal",      1.15, "soil_roughness",      0.92, None,        0.0,  0.000, 0.0,  0.2, 0.22, (0.22, 0.14, 0.09, 1.0)),
        ("Pebble",      "pebble_albedo",      "pebble_normal",    0.90, None,                  0.89, None,        0.0,  0.000, 0.0,  0.2, 0.28, (0.36, 0.30, 0.25, 1.0)),
        ("Root",        "root_albedo",        "root_normal",      1.10, "root_roughness",      0.84, None,        0.0,  0.000, 0.0,  0.2, 0.28, (0.38, 0.25, 0.15, 1.0)),
        ("Stem_Bark",   "stem_bark_albedo",   "stem_bark_normal", 1.15, "stem_bark_roughness", 0.72, None,        0.04, 0.004, 0.0,  0.2, 0.34, (0.28, 0.32, 0.16, 1.0)),
        ("Leaf_Mature", "leaf_mature_albedo", "leaf_normal",      0.85, "leaf_roughness",      0.30, "leaf_sss",  0.18, 0.004, 0.38, 0.16, 0.45, (0.09, 0.29, 0.07, 1.0)),
        ("Leaf_Young",  "leaf_young_albedo",  "leaf_normal",      0.75, "leaf_roughness",      0.26, "leaf_sss",  0.24, 0.004, 0.42, 0.14, 0.48, (0.22, 0.48, 0.12, 1.0)),
        ("Dry_Leaf",    "dry_leaf_albedo",    "dry_leaf_normal",  1.00, None,                  0.78, None,        0.0,  0.000, 0.0,  0.2, 0.25, (0.44, 0.28, 0.14, 1.0)),
        ("Calyx",       "calyx_albedo",       "calyx_normal",     0.85, None,                  0.44, None,        0.16, 0.004, 0.10, 0.25, 0.40, (0.22, 0.46, 0.12, 1.0)),
        ("Petal",       "petal_albedo",       "petal_normal",     0.75, "petal_roughness",     0.44, "petal_sss", 0.32, 0.008, 0.0,  0.2, 0.38, (0.85, 0.08, 0.11, 1.0)),
        ("Stamen",      "stamen_albedo",      None,               0.0,  None,                  0.36, None,        0.24, 0.005, 0.0,  0.2, 0.42, (0.78, 0.20, 0.34, 1.0)),
        ("Filament",    "filament_albedo",    None,               0.0,  None,                  0.40, None,        0.20, 0.003, 0.0,  0.2, 0.40, (0.88, 0.40, 0.54, 1.0)),
        ("Anther",      "anther_albedo",      "anther_normal",    0.95, None,                  0.72, None,        0.0,  0.000, 0.0,  0.2, 0.30, (0.95, 0.74, 0.12, 1.0)),
        ("Stigma",      "stigma_albedo",      "stigma_normal",    1.00, None,                  0.86, None,        0.10, 0.002, 0.0,  0.2, 0.25, (0.45, 0.03, 0.08, 1.0)),
    ]

    mats = {}
    manifest = {}
    for s in specs:
        short_name = s[0]
        mat, entry = _build_image_material(
            short_name, imgs, files,
            albedo_key=s[1], normal_key=s[2], normal_strength=s[3],
            rough_key=s[4], rough_scalar=s[5], sss_key=s[6],
            sss_weight=s[7], sss_scale=s[8], coat_weight=s[9],
            coat_roughness=s[10], specular=s[11], viewport_rgba=s[12],
        )
        mats[short_name] = mat
        manifest[MAT_PREFIX + short_name] = entry
    return mats, manifest


# ==============================================================================
# SHARED MATH & ZERO-NGON GEOMETRY ENGINE
# ==============================================================================

SOIL_MOUND_RADIUS = 0.88

def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def soil_height(x, y):
    """Irregular clumpy garden loam mound centered at (0, 0), tapering to 0 at r=0.88 m."""
    r = math.hypot(x, y)
    if r >= SOIL_MOUND_RADIUS:
        return 0.0
    ang = math.atan2(y, x)
    asym = 1.0 + 0.14 * math.sin(2.0 * ang + 0.6) + 0.08 * math.cos(3.0 * ang - 1.1)
    core = 0.120 * math.exp(-((r / (0.46 * asym)) ** 2))
    rim_fade = 1.0 - _smoothstep(0.40, SOIL_MOUND_RADIUS, r)
    micro_fade = 1.0 - _smoothstep(0.54, SOIL_MOUND_RADIUS - 0.05, r)
    ripple = (
        0.020 * math.sin(6.8 * x + 4.5 * y)
        + 0.013 * math.cos(12.5 * x - 10.2 * y)
        + 0.008 * math.sin(23.0 * x + 18.0 * y)
    ) * micro_fade
    return max(0.0, (core + ripple) * rim_fade)


def catmull_rom_samples(pts, subdivisions_per_seg=4):
    """Evaluate a Catmull-Rom spline returning (points, tangents)."""
    n = len(pts)
    if n < 2:
        return list(pts), [Vector((0.0, 0.0, 1.0))] * len(pts)

    padded = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    out_pts = []
    out_tans = []
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        steps = subdivisions_per_seg if i < len(padded) - 3 else subdivisions_per_seg + 1
        for s in range(steps):
            t = s / float(subdivisions_per_seg)
            t2 = t * t
            t3 = t2 * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            vel = 0.5 * (
                (-p0 + p2)
                + 2.0 * (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t
                + 3.0 * (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t2
            )
            if vel.length < 1e-8:
                vel = p2 - p1
            if vel.length < 1e-8:
                vel = Vector((0.0, 0.0, 1.0))
            out_pts.append(pos)
            out_tans.append(vel.normalized())
    return out_pts, out_tans


def _interp_profile(vals, frac):
    if len(vals) == 1:
        return vals[0]
    scaled = max(0.0, min(1.0, frac)) * (len(vals) - 1)
    idx = min(len(vals) - 2, int(scaled))
    t = scaled - idx
    return vals[idx] * (1.0 - t) + vals[idx + 1] * t


def add_spline_tube(
    bm,
    pts,
    radii,
    sides=12,
    v_range=(0.0, 1.0),
    fluting_amp=0.0,
    fluting_freq=5,
    gnarl_amp=0.0,
    flare_start=1.0,
    subdiv=4,
    cap_start=False,
    cap_end=True,
    uv_layer=None,
    mat_index=0,
    seed_off=0.0,
):
    """Build a twist-free Bishop-frame tube with zero N-gons (center-fan caps)."""
    s_pts, s_tans = catmull_rom_samples(pts, subdivisions_per_seg=subdiv)
    n_rings = len(s_pts)
    if n_rings < 2:
        return

    t0 = s_tans[0]
    ref = Vector((1.0, 0.0, 0.0)) if abs(t0.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    n_vec = (ref - t0 * ref.dot(t0)).normalized()
    b_vec = t0.cross(n_vec).normalized()

    rings = []
    v_coords = []

    for i in range(n_rings):
        if i > 0:
            prev_t = s_tans[i - 1]
            curr_t = s_tans[i]
            dot_val = max(-1.0, min(1.0, prev_t.dot(curr_t)))
            if dot_val < 0.99999:
                axis = prev_t.cross(curr_t)
                if axis.length > 1e-8:
                    rot = Quaternion(axis.normalized(), math.acos(dot_val))
                    n_vec = (rot @ n_vec).normalized()
            n_vec = (n_vec - curr_t * n_vec.dot(curr_t)).normalized()
            b_vec = curr_t.cross(n_vec).normalized()

        frac = i / float(n_rings - 1)
        r_base = _interp_profile(radii, frac)
        if flare_start > 1.0 and frac < 0.14:
            r_base *= 1.0 + (flare_start - 1.0) * ((1.0 - frac / 0.14) ** 2)

        v_uv = v_range[0] + frac * (v_range[1] - v_range[0])
        v_coords.append(v_uv)

        ring_verts = []
        for k in range(sides):
            ang = 2.0 * math.pi * k / float(sides)
            flute = 1.0 + fluting_amp * math.cos(fluting_freq * ang + seed_off) * (1.0 - 0.35 * frac)
            gnarl = 1.0 + gnarl_amp * math.sin(3.0 * ang + frac * 14.0 + seed_off)
            rad = max(0.00035, r_base * flute * gnarl)
            offset = (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * rad
            ring_verts.append(bm.verts.new(s_pts[i] + offset))
        rings.append(ring_verts)

    for i in range(n_rings - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        v0 = v_coords[i]
        v1 = v_coords[i + 1]
        for k in range(sides):
            kn = (k + 1) % sides
            face = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            face.material_index = mat_index
            if uv_layer is not None:
                u0 = k / float(sides)
                u1 = (k + 1) / float(sides)
                for loop, uv in zip(face.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    loop[uv_layer].uv = uv

    # Center-vertex triangle fan caps -> ZERO N-gons!
    if cap_start:
        c0 = bm.verts.new(s_pts[0])
        first = rings[0]
        for k in range(sides):
            kn = (k + 1) % sides
            tri = bm.faces.new((first[kn], first[k], c0))
            tri.material_index = mat_index
            if uv_layer is not None:
                u0 = k / float(sides)
                u1 = (k + 1) / float(sides)
                for loop, uv in zip(tri.loops, [(u1, v_coords[0]), (u0, v_coords[0]), (0.5 * (u0 + u1), v_coords[0])]):
                    loop[uv_layer].uv = uv

    if cap_end:
        tip_ext = max(0.0005, _interp_profile(radii, 1.0) * 0.55)
        tip = bm.verts.new(s_pts[-1] + s_tans[-1] * tip_ext)
        last = rings[-1]
        for k in range(sides):
            kn = (k + 1) % sides
            tri = bm.faces.new((last[k], last[kn], tip))
            tri.material_index = mat_index
            if uv_layer is not None:
                u0 = k / float(sides)
                u1 = (k + 1) / float(sides)
                for loop, uv in zip(tri.loops, [(u0, v_coords[-1]), (u1, v_coords[-1]), (0.5 * (u0 + u1), v_coords[-1])]):
                    loop[uv_layer].uv = uv


def _ortho_basis(direction):
    t = direction.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = t.cross(ref).normalized()
    up = right.cross(t).normalized()
    return t, right, up


# ==============================================================================
# SOIL MOUND BUILDER (Soil_Mound_GRP)
# ==============================================================================

def build_soil_mound(col, mats, grp, rng):
    """Build large textured loam mound, 90 clods/pebbles, dry leaves, twigs, fallen petals."""
    # 1. Soil_Mound_Base_GEO (polar quad grid + triangle fans, zero N-gons)
    bm = bmesh.new()
    uv_layer = ensure_uv_layer(bm)
    n_rad = 56
    n_ang = 84
    z_bottom = -0.045

    top_center = bm.verts.new((0.0, 0.0, soil_height(0.0, 0.0)))
    bot_center = bm.verts.new((0.0, 0.0, z_bottom))

    top_rings = []
    for ir in range(1, n_rad + 1):
        r = SOIL_MOUND_RADIUS * (ir / float(n_rad))
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            ring.append(bm.verts.new((x, y, soil_height(x, y))))
        top_rings.append(ring)

    bot_ring = []
    for ia in range(n_ang):
        ang = 2.0 * math.pi * ia / float(n_ang)
        x = (SOIL_MOUND_RADIUS - 0.024) * math.cos(ang)
        y = (SOIL_MOUND_RADIUS - 0.024) * math.sin(ang)
        bot_ring.append(bm.verts.new((x, y, z_bottom)))

    def _set_uv(face):
        for loop in face.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (
                0.5 + co.x / (2.0 * SOIL_MOUND_RADIUS),
                0.5 + co.y / (2.0 * SOIL_MOUND_RADIUS),
            )

    first_ring = top_rings[0]
    for ia in range(n_ang):
        ian = (ia + 1) % n_ang
        f = bm.faces.new((top_center, first_ring[ia], first_ring[ian]))
        _set_uv(f)

    for ir in range(len(top_rings) - 1):
        r0, r1 = top_rings[ir], top_rings[ir + 1]
        for ia in range(n_ang):
            ian = (ia + 1) % n_ang
            f = bm.faces.new((r0[ia], r1[ia], r1[ian], r0[ian]))
            _set_uv(f)

    outer_top = top_rings[-1]
    for ia in range(n_ang):
        ian = (ia + 1) % n_ang
        _set_uv(bm.faces.new((outer_top[ia], bot_ring[ia], bot_ring[ian], outer_top[ian])))
        _set_uv(bm.faces.new((bot_center, bot_ring[ian], bot_ring[ia])))

    create_mesh_object("Soil_Mound_Base_GEO", bm, col, [mats["Soil"]], parent=grp)

    # 2. Soil_Clods_Pebbles_GEO (~90 lumpy organic soil clods & pebbles)
    bm_peb = bmesh.new()
    uv_peb = ensure_uv_layer(bm_peb)
    for _ in range(90):
        r = rng.uniform(0.08, 0.78)
        ang = rng.uniform(0.0, 2.0 * math.pi)
        cx, cy = r * math.cos(ang), r * math.sin(ang)
        cz = soil_height(cx, cy)
        rad = rng.uniform(0.008, 0.026)
        mat_idx = 0 if rng.random() < 0.68 else 1
        res = bmesh.ops.create_icosphere(bm_peb, subdivisions=2, radius=rad)
        rot_m = Euler((rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14))).to_matrix()
        sx, sy, sz = rng.uniform(0.8, 1.45), rng.uniform(0.75, 1.35), rng.uniform(0.42, 0.75)
        for v in res["verts"]:
            p = v.co.copy()
            p.x *= sx * rng.uniform(0.84, 1.16)
            p.y *= sy * rng.uniform(0.84, 1.16)
            p.z *= sz * rng.uniform(0.84, 1.16)
            v.co = (rot_m @ p) + Vector((cx, cy, cz + rad * 0.22))
            for f in v.link_faces:
                f.material_index = mat_idx
                for loop in f.loops:
                    loop[uv_peb].uv = (0.5 + p.x * 12.0, 0.5 + p.y * 12.0)

    create_mesh_object("Soil_Clods_Pebbles_GEO", bm_peb, col, [mats["Soil"], mats["Pebble"]], parent=grp)

    # 3. Fallen_Leaves_GEO (5 curled dry fallen hibiscus leaves on soil mound)
    bm_dry = bmesh.new()
    uv_dry = ensure_uv_layer(bm_dry)
    for i in range(5):
        r = rng.uniform(0.20, 0.58)
        az = rng.uniform(0.0, 2.0 * math.pi)
        lx, ly = r * math.cos(az), r * math.sin(az)
        lz = soil_height(lx, ly) + 0.005
        aim = Vector((math.cos(az + 0.8), math.sin(az + 0.8), 0.10)).normalized()
        _add_solid_hibiscus_leaf(
            bm_dry, uv_dry, Vector((lx, ly, lz)), Vector((0, 0, 1)), aim,
            leaf_len=rng.uniform(0.075, 0.105), rng=rng, skip_petiole=True,
        )
    create_mesh_object("Fallen_Leaves_GEO", bm_dry, col, [mats["Dry_Leaf"]], parent=grp)

    # 4. Fallen_Twigs_GEO (8 broken woody bits resting on soil mound)
    bm_tw = bmesh.new()
    uv_tw = ensure_uv_layer(bm_tw)
    for i in range(8):
        r = rng.uniform(0.18, 0.62)
        az = rng.uniform(0.0, 2.0 * math.pi)
        tx, ty = r * math.cos(az), r * math.sin(az)
        d_ang = rng.uniform(0.0, 2.0 * math.pi)
        t_dir = Vector((math.cos(d_ang), math.sin(d_ang), 0.0))
        t_len = rng.uniform(0.05, 0.11)
        p0 = Vector((tx, ty, soil_height(tx, ty) + 0.003))
        p1 = p0 + t_dir * (t_len * 0.5)
        p1.z = soil_height(p1.x, p1.y) + 0.005
        p2 = p0 + t_dir * t_len
        p2.z = soil_height(p2.x, p2.y) + 0.003
        add_spline_tube(bm_tw, [p0, p1, p2], [0.0032, 0.0028, 0.0022], sides=6, subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_tw)
    create_mesh_object("Fallen_Twigs_GEO", bm_tw, col, [mats["Root"]], parent=grp)

    # 5. Fallen_Petals_GEO (2 fallen red blooms/petals resting naturally on mound)
    bm_fall = bmesh.new()
    uv_fall = ensure_uv_layer(bm_fall)
    for fx, fy in ((0.27, -0.24), (-0.34, 0.19)):
        fz = soil_height(fx, fy) + 0.006
        fc = Vector((fx, fy, fz))
        for i in range(5):
            az = i * (2.0 * math.pi / 5.0) + rng.uniform(-0.2, 0.2)
            p_dir = Vector((math.cos(az), math.sin(az), 0.16)).normalized()
            _add_solid_petal(
                bm_fall, uv_fall, origin=fc, direction=p_dir, up_hint=Vector((0, 0, 1)),
                length=0.058, width=0.046, cup_angle=0.20, ruffle_amp=0.0045,
                twist=rng.uniform(-0.15, 0.15), seed_offset=i * 2.7 + fx,
            )
    create_mesh_object("Fallen_Petals_GEO", bm_fall, col, [mats["Petal"]], parent=grp)


# ==============================================================================
# ROOTS BUILDER (Roots_GRP)
# ==============================================================================

def build_roots(col, mats, grp, rng):
    """Build 7 asymmetric partially-buried gnarled buttress roots + deep root network."""
    collar_z = soil_height(0.0, 0.0) + 0.052

    # 1. Roots_Surface_Flare_GEO (half-submerged organic gnarled collar roots)
    bm_flare = bmesh.new()
    uv_flare = ensure_uv_layer(bm_flare)
    n_flare = 7
    for i in range(n_flare):
        az = (2.0 * math.pi * i / n_flare) + rng.uniform(-0.32, 0.32)
        r_dir = Vector((math.cos(az), math.sin(az), 0.0))
        p_dir = Vector((-r_dir.y, r_dir.x, 0.0))

        flare_len = rng.uniform(0.15, 0.31)
        dive_len = rng.uniform(0.22, 0.36)
        r_start = rng.uniform(0.0145, 0.0255)
        wiggle_freq = rng.uniform(1.4, 2.5)
        wiggle_amp = rng.uniform(0.022, 0.044) * (1.0 if i % 2 == 0 else -1.0)

        pts, radii = [], []
        for s in range(7):
            t = s / 6.0
            dist = 0.014 + t * flare_len
            wiggle = math.sin(t * math.pi * wiggle_freq + i * 1.3) * wiggle_amp
            xy = r_dir * dist + p_dir * wiggle
            sh = soil_height(xy.x, xy.y)
            local_r = r_start * (1.0 - 0.56 * (t ** 0.85))
            collar_lift = (collar_z - sh) * ((1.0 - t) ** 2.0)
            # Half-submerged into soil mound so roots visibly emerge from & sink into dirt
            submerge = local_r * (0.14 - 0.85 * (t ** 1.3))
            z = sh + submerge + collar_lift
            pts.append(Vector((xy.x, xy.y, z)))
            radii.append(local_r)

        last_xy = Vector((pts[-1].x, pts[-1].y, 0.0))
        dive_dir = (r_dir + p_dir * rng.uniform(-0.42, 0.42)).normalized()
        for s in range(1, 6):
            t = s / 5.0
            xy = last_xy + dive_dir * (dive_len * t)
            z = pts[-1].z - t * rng.uniform(0.24, 0.36) - 0.025 * (t * t)
            pts.append(Vector((xy.x, xy.y, z)))
            radii.append(max(0.0020, radii[-1] * 0.64))

        add_spline_tube(
            bm_flare, pts, radii, sides=10, fluting_amp=0.14, fluting_freq=4,
            gnarl_amp=0.10, subdiv=3, cap_start=True, cap_end=True, uv_layer=uv_flare, seed_off=i * 1.9,
        )

        # 3 buried secondary forks per flare root
        for fork_idx in (5, 7, 9):
            f_start = pts[fork_idx]
            side_sign = 1.0 if fork_idx % 2 == 1 else -1.0
            f_dir = (dive_dir + p_dir * (0.58 * side_sign)).normalized()
            f_pts = [
                f_start,
                f_start + f_dir * 0.07 + Vector((0, 0, -0.04)),
                f_start + f_dir * 0.15 + Vector((0, 0, -0.10)),
                f_start + f_dir * 0.23 + Vector((0, 0, -0.18)),
            ]
            f_r = radii[fork_idx]
            add_spline_tube(
                bm_flare, f_pts, [f_r * 0.65, f_r * 0.42, 0.0028, 0.0010],
                sides=7, gnarl_amp=0.07, subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_flare,
            )

    create_mesh_object("Roots_Surface_Flare_GEO", bm_flare, col, [mats["Root"]], parent=grp)

    # 2. Roots_Underground_Network_GEO (massive central taproot + 14 deep laterals + 56 feeder rootlets)
    bm_under = bmesh.new()
    uv_under = ensure_uv_layer(bm_under)
    tap_top = soil_height(0.0, 0.0) - 0.005
    tap_pts = [
        Vector((0.0, 0.0, tap_top + 0.035)),
        Vector((0.015, -0.012, tap_top - 0.085)),
        Vector((-0.020, 0.022, tap_top - 0.210)),
        Vector((0.014, 0.030, tap_top - 0.360)),
        Vector((0.028, 0.012, tap_top - 0.520)),
    ]
    tap_rad = [0.028, 0.022, 0.014, 0.007, 0.0022]
    add_spline_tube(
        bm_under, tap_pts, tap_rad, sides=12, fluting_amp=0.08, fluting_freq=5,
        gnarl_amp=0.07, subdiv=3, cap_start=True, cap_end=True, uv_layer=uv_under,
    )

    for i in range(14):
        frac = 0.12 + 0.78 * (i / 13.0)
        idx = min(len(tap_pts) - 2, int(frac * (len(tap_pts) - 1)))
        lt = frac * (len(tap_pts) - 1) - idx
        origin = tap_pts[idx].lerp(tap_pts[idx + 1], lt)
        base_r = tap_rad[idx] * (1.0 - lt) + tap_rad[idx + 1] * lt

        az = i * 2.39996 + rng.uniform(-0.2, 0.2)
        h_dir = Vector((math.cos(az), math.sin(az), 0.0))
        p_dir = Vector((-h_dir.y, h_dir.x, 0.0))
        lat_len = rng.uniform(0.28, 0.54)
        lat_pts = [
            origin,
            origin + h_dir * (lat_len * 0.30) + p_dir * rng.uniform(-0.04, 0.04) + Vector((0, 0, -0.04)),
            origin + h_dir * (lat_len * 0.65) + p_dir * rng.uniform(-0.06, 0.06) + Vector((0, 0, -0.10)),
            origin + h_dir * lat_len + p_dir * rng.uniform(-0.05, 0.05) + Vector((0, 0, -0.17)),
        ]
        lat_rad = [max(0.0045, base_r * 0.58), base_r * 0.38, 0.0032, 0.0012]
        add_spline_tube(
            bm_under, lat_pts, lat_rad, sides=8, gnarl_amp=0.06, subdiv=3,
            cap_start=True, cap_end=True, uv_layer=uv_under,
        )

        # 4 fibrous feeder rootlets per lateral -> 56 rootlets
        for f_i in range(4):
            fo = lat_pts[1].lerp(lat_pts[2], 0.15 + 0.26 * f_i)
            faz = az + (0.65 if f_i % 2 == 0 else -0.65) + rng.uniform(-0.25, 0.25)
            fdir = Vector((math.cos(faz), math.sin(faz), rng.uniform(-0.68, -0.22))).normalized()
            flen = rng.uniform(0.09, 0.18)
            fpts = [
                fo,
                fo + fdir * (flen * 0.5) + Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), -0.018)),
                fo + fdir * flen + Vector((0, 0, -0.035)),
            ]
            add_spline_tube(bm_under, fpts, [0.0035, 0.0020, 0.0008], sides=6, subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_under)

    create_mesh_object("Roots_Underground_Network_GEO", bm_under, col, [mats["Root"]], parent=grp)


# ==============================================================================
# TRUNK, BRANCHES & SHOOTS BUILDER (Stem_Branches_GRP)
# ==============================================================================

def _sample_polyline_point(pts, radii, frac):
    n = len(pts)
    scaled = max(0.0, min(1.0, frac)) * (n - 1)
    idx = min(n - 2, int(scaled))
    t = scaled - idx
    pos = pts[idx].lerp(pts[idx + 1], t)
    tan = (pts[idx + 1] - pts[idx]).normalized()
    rad = radii[idx] * (1.0 - t) + radii[idx + 1] * t
    return pos, tan, rad


def build_stem_and_branches(col, mats, grp, rng):
    """Build ~8.8 cm gnarled trunk, 9 curving primary limbs, 26 secondary, 38 shoots."""
    base_z = soil_height(0.0, 0.0) - 0.015

    # 1. Trunk_Primary_Limbs_GEO
    bm_main = bmesh.new()
    uv_main = ensure_uv_layer(bm_main)

    trunk_pts = [
        Vector((0.0, 0.0, base_z)),
        Vector((0.016, -0.012, base_z + 0.12)),
        Vector((-0.018, 0.014, base_z + 0.26)),
        Vector((0.008, 0.005, base_z + 0.41)),
    ]
    # Base radius 0.044 m = 8.8 cm diameter!
    trunk_rad = [0.044, 0.038, 0.033, 0.029]
    add_spline_tube(
        bm_main, trunk_pts, trunk_rad, sides=16, v_range=(0.0, 0.42),
        fluting_amp=0.11, fluting_freq=6, gnarl_amp=0.06, flare_start=1.20,
        subdiv=4, cap_start=True, cap_end=True, uv_layer=uv_main,
    )

    # 9 organic arching primary limbs including inner-crown leaders to fill center canopy
    limb_specs = [
        # (az_deg, attach_frac, reach_r, top_z, lift)
        (-95.0,  0.94, 0.46, 1.88, 0.26),  # Front-center-left tall hero limb
        (-52.0,  0.86, 0.66, 1.62, 0.20),  # Front-right spreading limb
        (-8.0,   0.88, 0.72, 1.48, 0.18),  # Right outer arching limb
        (38.0,   0.92, 0.62, 1.84, 0.24),  # Back-right tall limb
        (92.0,   0.98, 0.48, 2.06, 0.28),  # Tallest crown leader (~2.15 m with bloom!)
        (142.0,  0.84, 0.72, 1.54, 0.18),  # Back-left wide arching limb
        (-172.0, 0.88, 0.68, 1.72, 0.22),  # Left side limb
        (-130.0, 0.82, 0.58, 1.42, 0.17),  # Front-left lower-mid limb
        (-20.0,  0.96, 0.30, 1.92, 0.30),  # Inner-crown central-front leader (fills center!)
    ]

    primary_branches = []
    for idx, (az_deg, att_f, reach_r, top_z, lift) in enumerate(limb_specs):
        origin, _, parent_r = _sample_polyline_point(trunk_pts, trunk_rad, att_f)
        az = math.radians(az_deg + rng.uniform(-6.0, 6.0))
        h_dir = Vector((math.cos(az), math.sin(az), 0.0))
        p_dir = Vector((-h_dir.y, h_dir.x, 0.0))

        start_pt = origin - h_dir * 0.010 + Vector((0, 0, -0.008))
        sway1 = rng.uniform(-0.07, 0.07)
        sway2 = -sway1 * 0.6 + rng.uniform(-0.05, 0.05)
        p1 = origin + h_dir * (reach_r * 0.26) + p_dir * sway1 + Vector((0, 0, 0.32 + lift * 0.35))
        p2 = origin + h_dir * (reach_r * 0.64) + p_dir * sway2 + Vector((0, 0, (top_z - origin.z) * 0.72 + lift * 0.30))
        p3 = Vector((origin.x + h_dir.x * reach_r, origin.y + h_dir.y * reach_r, top_z))

        b_pts = [start_pt, p1, p2, p3]
        b_rad = [min(parent_r * 0.64, 0.0195), 0.0138, 0.0082, 0.0042]
        add_spline_tube(
            bm_main, b_pts, b_rad, sides=12, v_range=(0.14, 0.88),
            fluting_amp=0.05, fluting_freq=5, gnarl_amp=0.045, flare_start=1.22,
            subdiv=4, cap_start=True, cap_end=True, uv_layer=uv_main, seed_off=idx * 2.1,
        )
        s_pts, s_tans = catmull_rom_samples(b_pts, subdivisions_per_seg=4)
        primary_branches.append({"pts": s_pts, "tans": s_tans, "rad": b_rad, "az": az})

    create_mesh_object("Trunk_Primary_Limbs_GEO", bm_main, col, [mats["Stem_Bark"]], parent=grp)

    # 2. Secondary_Branches_GEO (26 sturdy organic secondary branches across all 9 limbs)
    bm_sec = bmesh.new()
    uv_sec = ensure_uv_layer(bm_sec)

    sec_specs = [
        # (limb_idx, att_f, yaw_deg, length, up_bias, role)
        (0, 0.34, -52.0, 0.42, 0.45, "flower"),
        (0, 0.56,  54.0, 0.38, 0.52, "shoot"),
        (0, 0.76, -42.0, 0.28, 0.58, "bud"),
        (1, 0.32,  48.0, 0.44, 0.42, "shoot"),
        (1, 0.58, -46.0, 0.36, 0.50, "flower"),
        (1, 0.78,  42.0, 0.26, 0.58, "bud"),
        (2, 0.36, -54.0, 0.42, 0.44, "shoot"),
        (2, 0.64,  45.0, 0.34, 0.52, "bud"),
        (3, 0.34, -52.0, 0.44, 0.48, "flower"),
        (3, 0.60,  50.0, 0.36, 0.55, "shoot"),
        (3, 0.78, -44.0, 0.28, 0.60, "bud"),
        (4, 0.36, -50.0, 0.42, 0.52, "shoot"),
        (4, 0.62,  48.0, 0.36, 0.58, "bud"),
        (4, 0.80, -40.0, 0.26, 0.62, "shoot"),
        (5, 0.32,  52.0, 0.46, 0.42, "shoot"),
        (5, 0.58, -48.0, 0.38, 0.48, "bud"),
        (5, 0.76,  42.0, 0.30, 0.54, "shoot"),
        (6, 0.36, -48.0, 0.42, 0.46, "flower"),
        (6, 0.66,  50.0, 0.34, 0.54, "shoot"),
        (7, 0.34,  46.0, 0.40, 0.42, "bud"),
        (7, 0.62, -50.0, 0.34, 0.50, "shoot"),
        (8, 0.32, -62.0, 0.34, 0.45, "flower"),
        (8, 0.52,  58.0, 0.32, 0.50, "shoot"),
        (8, 0.72, -45.0, 0.25, 0.58, "bud"),
        (2, 0.82, -38.0, 0.24, 0.56, "shoot"),
        (6, 0.80, -42.0, 0.25, 0.56, "bud"),
    ]

    secondary_branches = []
    for idx, (b_idx, att_f, yaw_deg, b_len, up_bias, role) in enumerate(sec_specs):
        br = primary_branches[b_idx]
        s_idx = min(len(br["pts"]) - 2, max(1, int(att_f * (len(br["pts"]) - 1))))
        origin = br["pts"][s_idx]
        b_tan = br["tans"][s_idx]
        b_rad = _interp_profile(br["rad"], att_f)

        out_az = math.atan2(b_tan.y, b_tan.x) + math.radians(yaw_deg)
        dir_xy = Vector((math.cos(out_az), math.sin(out_az), 0.0))
        t_dir = (dir_xy * (1.0 - 0.35 * up_bias) + Vector((0, 0, up_bias))).normalized()
        side_v = Vector((-dir_xy.y, dir_xy.x, 0.0))

        s_pts_in = [
            origin - t_dir * 0.005,
            origin + t_dir * (b_len * 0.35) + side_v * rng.uniform(-0.03, 0.03) + Vector((0, 0, 0.025)),
            origin + t_dir * (b_len * 0.72) + side_v * rng.uniform(-0.03, 0.03) + Vector((0, 0, 0.035)),
            origin + t_dir * b_len + Vector((0, 0, 0.025)),
        ]
        s_rad = [min(b_rad * 0.78, 0.0095), 0.0068, 0.0046, 0.0030]
        v0 = 0.32 + 0.36 * att_f
        add_spline_tube(
            bm_sec, s_pts_in, s_rad, sides=10, v_range=(v0, min(0.95, v0 + 0.34)),
            gnarl_amp=0.035, flare_start=1.18, subdiv=3, cap_start=True, cap_end=True, uv_layer=uv_sec, seed_off=idx * 1.3,
        )
        ss_pts, ss_tans = catmull_rom_samples(s_pts_in, subdivisions_per_seg=3)
        secondary_branches.append({"pts": ss_pts, "tans": ss_tans, "rad": s_rad, "role": role})

    create_mesh_object("Secondary_Branches_GEO", bm_sec, col, [mats["Stem_Bark"]], parent=grp)

    # 3. Green_Shoots_GEO (38 fresh green herbaceous shoots filling the canopy)
    bm_sh = bmesh.new()
    uv_sh = ensure_uv_layer(bm_sh)
    shoots = []

    shoot_sources = []
    for s_idx, sec in enumerate(secondary_branches):
        shoot_sources.append((sec, 0.42, 46.0 if s_idx % 2 == 0 else -46.0, rng.uniform(0.18, 0.27), "leaf"))
        if s_idx < 12:
            shoot_sources.append((sec, 0.68, -44.0 if s_idx % 2 == 0 else 44.0, rng.uniform(0.15, 0.22), "bud" if s_idx < 2 else "leaf"))

    for i, (parent_br, att_f, yaw_deg, sh_len, role) in enumerate(shoot_sources[:38]):
        p_pts = parent_br["pts"]
        idx = min(len(p_pts) - 2, max(1, int(att_f * (len(p_pts) - 1))))
        origin = p_pts[idx]
        p_tan = parent_br["tans"][idx]
        p_rad = _interp_profile(parent_br["rad"], att_f)

        out_az = math.atan2(p_tan.y, p_tan.x) + math.radians(yaw_deg)
        dir_xy = Vector((math.cos(out_az), math.sin(out_az), 0.0))
        sh_dir = (dir_xy * 0.78 + Vector((0, 0, 0.56))).normalized()

        sh_pts_in = [
            origin - sh_dir * 0.003,
            origin + sh_dir * (sh_len * 0.42),
            origin + sh_dir * (sh_len * 0.78) + Vector((0, 0, 0.012)),
            origin + sh_dir * sh_len + Vector((0, 0, 0.016)),
        ]
        sh_rad = [min(p_rad * 0.72, 0.0042), 0.0032, 0.0024, 0.0017]
        add_spline_tube(
            bm_sh, sh_pts_in, sh_rad, sides=8, v_range=(0.74, 1.0),
            flare_start=1.15, subdiv=3, cap_start=True, cap_end=True, uv_layer=uv_sh,
        )
        ss_pts, ss_tans = catmull_rom_samples(sh_pts_in, subdivisions_per_seg=3)
        shoots.append({"pts": ss_pts, "tans": ss_tans, "rad": sh_rad, "role": role})

    create_mesh_object("Green_Shoots_GEO", bm_sh, col, [mats["Stem_Bark"]], parent=grp)
    return primary_branches, secondary_branches, shoots


# ==============================================================================
# CLOSED SOLID-THICKNESS SERRATED LEAF BUILDER (Leaves_GRP)
# ==============================================================================

def _add_solid_hibiscus_leaf(
    bm,
    uv_layer,
    attach_pos,
    stem_tan,
    out_dir,
    leaf_len,
    rng,
    skip_petiole=False,
):
    """Build a closed manifold 3D hibiscus leaf (top + bottom + rim + embedded petiole)."""
    p_dir = (out_dir * 0.84 + stem_tan * 0.24 + Vector((0, 0, 0.16))).normalized()
    if skip_petiole:
        pet_end = attach_pos
    else:
        pet_len = leaf_len * 0.25
        pet_start = attach_pos - p_dir * 0.003
        pet_mid = attach_pos + p_dir * (pet_len * 0.55) + Vector((0, 0, 0.005))
        pet_end = attach_pos + p_dir * pet_len
        add_spline_tube(
            bm, [pet_start, pet_mid, pet_end], [0.0018, 0.0015, 0.0012],
            sides=6, v_range=(0.82, 0.96), subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_layer,
        )

    b_tan = (p_dir * 0.90 + Vector((0, 0, -0.22))).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    right = b_tan.cross(world_up)
    if right.length < 1e-5:
        right = Vector((1.0, 0.0, 0.0))
    else:
        right.normalize()
    up = right.cross(b_tan).normalized()

    roll = rng.uniform(-0.24, 0.24)
    rot_roll = Quaternion(b_tan, roll)
    right = (rot_roll @ right).normalized()
    up = (rot_roll @ up).normalized()

    n_u = 12
    n_w = 3 # 6 quads across width (keeps ~360 solid leaves smooth & VR-fast)
    blade_w = leaf_len * rng.uniform(0.64, 0.74)

    top_grid = []
    bot_grid = []
    uv_grid = []

    for iu in range(n_u + 1):
        v = iu / float(n_u)
        if v < 0.05:
            base_w = 0.20 * (v / 0.05) + 0.06
        else:
            base_w = math.sin(math.pi * (v ** 0.72)) ** 0.84

        tooth = 0.0
        if 0.18 < v < 0.92:
            tooth_phase = ((v - 0.18) / 0.74) * 9.0
            frac_t = tooth_phase - math.floor(tooth_phase)
            tooth = 0.12 * (frac_t ** 0.68) * math.sin(math.pi * ((v - 0.18) / 0.74))

        half_w = blade_w * 0.5 * max(0.02, base_w * (1.0 + tooth))
        if iu == n_u:
            half_w = 0.0006

        arch_z = -leaf_len * 0.16 * (v ** 1.85) + leaf_len * 0.04 * math.sin(math.pi * v)
        t_row, b_row, uv_row = [], [], []

        for iw in range(-n_w, n_w + 1):
            u_norm = iw / float(n_w)
            abs_u = abs(u_norm)

            v_fold = leaf_len * 0.065 * (abs_u ** 1.15) - leaf_len * 0.025 * (abs_u ** 2.6)
            vein_phase = math.sin((v - 0.22 * abs_u) * 26.0)
            vein_groove = -0.0012 * max(0.0, vein_phase) * (1.0 - abs_u * 0.55) * math.sin(math.pi * v)

            # Solid thickness (~0.8 mm center + raised underside midrib, tapering at margin)
            midrib_bump = 0.0011 * math.exp(-((abs_u / 0.12) ** 2)) * (1.0 - 0.65 * v)
            thick = (0.0007 + 0.0004 * (1.0 - abs_u)) * math.sin(math.pi * max(0.04, min(0.96, v)))

            center_pos = (
                pet_end
                + b_tan * (v * leaf_len)
                + right * (u_norm * half_w)
                + up * (arch_z + v_fold + vein_groove)
            )
            t_row.append(bm.verts.new(center_pos + up * (0.5 * thick)))
            b_row.append(bm.verts.new(center_pos - up * (0.5 * thick + midrib_bump)))
            uv_row.append((0.5 + 0.5 * u_norm, v))

        top_grid.append(t_row)
        bot_grid.append(b_row)
        uv_grid.append(uv_row)

    n_cols = 2 * n_w
    # Top faces (normal +up) & bottom faces (reversed winding, normal -up)
    for iu in range(n_u):
        for iw in range(n_cols):
            f_top = bm.faces.new((top_grid[iu][iw], top_grid[iu][iw + 1], top_grid[iu + 1][iw + 1], top_grid[iu + 1][iw]))
            f_bot = bm.faces.new((bot_grid[iu][iw], bot_grid[iu + 1][iw], bot_grid[iu + 1][iw + 1], bot_grid[iu][iw + 1]))
            uvs_t = [uv_grid[iu][iw], uv_grid[iu][iw + 1], uv_grid[iu + 1][iw + 1], uv_grid[iu + 1][iw]]
            uvs_b = [uv_grid[iu][iw], uv_grid[iu + 1][iw], uv_grid[iu + 1][iw + 1], uv_grid[iu][iw + 1]]
            for loop, uv in zip(f_top.loops, uvs_t):
                loop[uv_layer].uv = uv
            for loop, uv in zip(f_bot.loops, uvs_b):
                loop[uv_layer].uv = uv

    # Close perimeter rim cleanly with quads (watertight solid leaf!)
    def _stitch_rim(t_edge, b_edge, uv_edge):
        for k in range(len(t_edge) - 1):
            f = bm.faces.new((t_edge[k], b_edge[k], b_edge[k + 1], t_edge[k + 1]))
            for loop, uv in zip(f.loops, [uv_edge[k], uv_edge[k], uv_edge[k + 1], uv_edge[k + 1]]):
                loop[uv_layer].uv = uv

    # Left margin (iw = 0, iu 0->n_u), tip (iu = n_u, iw 0->n_cols), right margin (iw = n_cols, iu n_u->0), base (iu = 0, iw n_cols->0)
    _stitch_rim([top_grid[iu][0] for iu in range(n_u + 1)], [bot_grid[iu][0] for iu in range(n_u + 1)], [uv_grid[iu][0] for iu in range(n_u + 1)])
    _stitch_rim([top_grid[n_u][iw] for iw in range(n_cols + 1)], [bot_grid[n_u][iw] for iw in range(n_cols + 1)], [uv_grid[n_u][iw] for iw in range(n_cols + 1)])
    _stitch_rim([top_grid[iu][n_cols] for iu in range(n_u, -1, -1)], [bot_grid[iu][n_cols] for iu in range(n_u, -1, -1)], [uv_grid[iu][n_cols] for iu in range(n_u, -1, -1)])
    _stitch_rim([top_grid[0][iw] for iw in range(n_cols, -1, -1)], [bot_grid[0][iw] for iw in range(n_cols, -1, -1)], [uv_grid[0][iw] for iw in range(n_cols, -1, -1)])


def build_leaves(col, mats, grp, primary_branches, secondary_branches, shoots, flower_centers, rng):
    """Place ~360 lush solid serrated hibiscus leaves via golden-angle phyllotaxis."""
    bm_mature = bmesh.new()
    uv_m = ensure_uv_layer(bm_mature)
    bm_young = bmesh.new()
    uv_y = ensure_uv_layer(bm_young)

    golden = math.radians(137.508)
    count = 0

    def _near_flower(pos):
        for fc in flower_centers:
            if (pos - fc).length < 0.078:
                return True
        return False

    def _place_on_branch(br, fracs, is_young_bias, len_range):
        nonlocal count
        n_pts = len(br["pts"])
        for f in fracs:
            idx = min(n_pts - 2, max(1, int(f * (n_pts - 1))))
            pos = br["pts"][idx]
            if _near_flower(pos):
                continue
            tan = br["tans"][idx]
            az = count * golden + rng.uniform(-0.22, 0.22)
            out_dir = Vector((math.cos(az), math.sin(az), rng.uniform(0.10, 0.34))).normalized()
            outward = Vector((pos.x, pos.y, 0.0))
            if outward.length > 0.02:
                out_dir = (out_dir * 0.62 + outward.normalized() * 0.38 + Vector((0, 0, 0.14))).normalized()

            leaf_len = rng.uniform(*len_range)
            young = (f > 0.72) or is_young_bias
            bm_target, uv_target = (bm_young, uv_y) if young else (bm_mature, uv_m)
            _add_solid_hibiscus_leaf(bm_target, uv_target, pos, tan, out_dir, leaf_len, rng)
            count += 1

    # Primary limbs: 11 leaves each (~99) clothing mid-to-upper woody limbs
    for br in primary_branches:
        _place_on_branch(
            br, (0.18, 0.26, 0.34, 0.42, 0.50, 0.58, 0.66, 0.74, 0.81, 0.88, 0.94),
            False, (0.115, 0.155),
        )

    # Secondary branches: 6 leaves each (~156)
    for sec in secondary_branches:
        _place_on_branch(sec, (0.18, 0.32, 0.46, 0.60, 0.74, 0.88), False, (0.098, 0.136))

    # Tertiary green shoots: 4 leaves each (~152)
    for sh in shoots:
        _place_on_branch(sh, (0.18, 0.40, 0.64, 0.86), True, (0.075, 0.108))

    create_mesh_object("Leaves_Mature_GEO", bm_mature, col, [mats["Leaf_Mature"]], parent=grp)
    create_mesh_object("Leaves_Young_GEO", bm_young, col, [mats["Leaf_Young"]], parent=grp)


# ==============================================================================
# SOLID HERO BUNGA RAYA FLOWERS & BUDS (Flowers_GRP, Buds_GRP)
# ==============================================================================

def _add_solid_petal(
    bm,
    uv_layer,
    origin,
    direction,
    up_hint,
    length=0.086,
    width=0.076,
    cup_angle=0.50,
    ruffle_amp=0.0062,
    twist=0.0,
    seed_offset=0.0,
    mat_index=0,
):
    """Build a closed-shell solid manifold Bunga Raya petal (zero N-gons)."""
    t_dir = direction.normalized()
    right = t_dir.cross(up_hint)
    if right.length < 1e-5:
        right = t_dir.cross(Vector((1.0, 0.0, 0.0)))
    right.normalize()
    up = right.cross(t_dir).normalized()

    if abs(twist) > 1e-5:
        q_tw = Quaternion(t_dir, twist)
        right = (q_tw @ right).normalized()
        up = (q_tw @ up).normalized()

    n_v = 20
    n_u = 20
    top_grid, bot_grid, uv_grid = [], [], []

    for iv in range(n_v + 1):
        v = iv / float(n_v)
        if v < 0.18:
            w_profile = 0.09 + 0.30 * ((v / 0.18) ** 1.25)
        else:
            vn = (v - 0.18) / 0.82
            w_profile = 0.39 + 0.61 * math.sin(math.pi * (vn ** 0.72) * 0.88)

        outer_notch = 1.0 - 0.055 * (v ** 3) * (0.5 + 0.5 * math.sin(10.0 + seed_offset))
        half_w = 0.5 * width * w_profile
        bend = cup_angle * (1.0 - (v ** 0.85)) - 0.24 * (max(0.0, v - 0.72) / 0.28) ** 2

        # Taper thickness: fleshy 1.1 mm throat claw -> delicate 0.36 mm ruffled margin
        base_thick = 0.0011 * (1.0 - 0.68 * (v ** 0.75))

        t_row, b_row, uv_row = [], [], []
        for iu in range(n_u + 1):
            u = (iu / float(n_u)) * 2.0 - 1.0
            abs_u = abs(u)
            edge_lobe = 1.0 - 0.16 * (u * u) + 0.036 * (v ** 2) * math.sin(u * 7.5 + seed_offset)
            r_dist = v * length * edge_lobe * outer_notch

            pleat = 0.0019 * math.sin(u * 15.0 + seed_offset * 0.3) * (1.0 - abs_u * 0.35) * math.sin(math.pi * v)
            ruffle = ruffle_amp * (v ** 2.0) * (
                math.sin(u * 9.5 + seed_offset) * 0.62
                + math.cos(u * 16.0 - seed_offset * 1.4) * 0.38
            )
            cup_sides = 0.0055 * (u * u) * (1.0 - 0.55 * v)
            z_local = r_dist * math.tan(bend) * 0.65 + cup_sides + pleat + ruffle

            thick = base_thick * (1.0 - 0.35 * (abs_u ** 1.5))
            c_pos = origin + t_dir * r_dist + right * (u * half_w) + up * z_local
            t_row.append(bm.verts.new(c_pos + up * (0.5 * thick)))
            b_row.append(bm.verts.new(c_pos - up * (0.5 * thick)))
            uv_row.append((0.5 + 0.5 * u, v))

        top_grid.append(t_row)
        bot_grid.append(b_row)
        uv_grid.append(uv_row)

    for iv in range(n_v):
        for iu in range(n_u):
            ft = bm.faces.new((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu]))
            fb = bm.faces.new((bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1], bot_grid[iv][iu + 1]))
            ft.material_index = mat_index
            fb.material_index = mat_index
            for loop, uv in zip(ft.loops, [uv_grid[iv][iu], uv_grid[iv][iu + 1], uv_grid[iv + 1][iu + 1], uv_grid[iv + 1][iu]]):
                loop[uv_layer].uv = uv
            for loop, uv in zip(fb.loops, [uv_grid[iv][iu], uv_grid[iv + 1][iu], uv_grid[iv + 1][iu + 1], uv_grid[iv][iu + 1]]):
                loop[uv_layer].uv = uv

    def _stitch(te, be, uve):
        for k in range(len(te) - 1):
            f = bm.faces.new((te[k], be[k], be[k + 1], te[k + 1]))
            f.material_index = mat_index
            for loop, uv in zip(f.loops, [uve[k], uve[k], uve[k + 1], uve[k + 1]]):
                loop[uv_layer].uv = uv

    _stitch([top_grid[iv][0] for iv in range(n_v + 1)], [bot_grid[iv][0] for iv in range(n_v + 1)], [uv_grid[iv][0] for iv in range(n_v + 1)])
    _stitch([top_grid[n_v][iu] for iu in range(n_u + 1)], [bot_grid[n_v][iu] for iu in range(n_u + 1)], [uv_grid[n_v][iu] for iu in range(n_u + 1)])
    _stitch([top_grid[iv][n_u] for iv in range(n_v, -1, -1)], [bot_grid[iv][n_u] for iv in range(n_v, -1, -1)], [uv_grid[iv][n_u] for iv in range(n_v, -1, -1)])
    _stitch([top_grid[0][iu] for iu in range(n_u, -1, -1)], [bot_grid[0][iu] for iu in range(n_u, -1, -1)], [uv_grid[0][iu] for iu in range(n_u, -1, -1)])


def _add_sculpted_calyx_and_epicalyx(bm, uv_layer, stem_tip, bloom_axis, ped_len, mat_index=0, open_factor=1.0):
    """Build curved pedicel, 5-lobed ribbed bell calyx, and 8 linear leafy epicalyx bracts."""
    ax, right, up = _ortho_basis(bloom_axis)
    ped_pts = [
        stem_tip - ax * 0.004,
        stem_tip + ax * (ped_len * 0.45) + up * 0.005,
        stem_tip + ax * (ped_len * 0.90) + up * 0.002,
        stem_tip + ax * ped_len,
    ]
    add_spline_tube(bm, ped_pts, [0.0028, 0.0024, 0.0028, 0.0048], sides=10, subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_layer, mat_index=mat_index)

    rec = ped_pts[-1]
    # 5 sculpted leafy triangular calyx lobes fused into ribbed bell cup
    for i in range(5):
        ang = 2.0 * math.pi * i / 5.0
        rad_d = right * math.cos(ang) + up * math.sin(ang)
        tan_d = -right * math.sin(ang) + up * math.cos(ang)
        flare = 0.24 + 0.42 * open_factor

        n_l, n_w = 6, 4
        grid = []
        for il in range(n_l + 1):
            v = il / float(n_l)
            l_dist = v * 0.028
            r_out = 0.0042 + 0.0052 * math.sin(v * math.pi * 0.65) + flare * 0.011 * (v ** 1.4)
            w_lobe = 0.0068 * (1.0 - (v ** 1.45)) * (1.0 + 0.25 * math.sin(math.pi * v))
            row = []
            for iw in range(n_w + 1):
                u = (iw / float(n_w)) * 2.0 - 1.0
                pos = rec + ax * l_dist + rad_d * (r_out - 0.0012 * (u * u)) + tan_d * (u * w_lobe)
                row.append(bm.verts.new(pos))
            grid.append(row)
        for il in range(n_l):
            for iw in range(n_w):
                f = bm.faces.new((grid[il][iw], grid[il][iw + 1], grid[il + 1][iw + 1], grid[il + 1][iw]))
                f.material_index = mat_index
                for loop, uv in zip(f.loops, [(iw / n_w, il / n_l), ((iw + 1) / n_w, il / n_l), ((iw + 1) / n_w, (il + 1) / n_l), (iw / n_w, (il + 1) / n_l)]):
                    loop[uv_layer].uv = uv

    # 8 slender linear leafy epicalyx bracts
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0 + 0.20
        rad_d = right * math.cos(ang) + up * math.sin(ang)
        b_pts = [
            rec - ax * 0.002 + rad_d * 0.0040,
            rec + ax * 0.006 + rad_d * (0.0095 + 0.0032 * open_factor),
            rec + ax * 0.014 + rad_d * (0.0125 + 0.0058 * open_factor),
        ]
        add_spline_tube(bm, b_pts, [0.0014, 0.0011, 0.0004], sides=6, subdiv=2, cap_start=True, cap_end=True, uv_layer=uv_layer, mat_index=mat_index)

    return rec + ax * 0.007


def _build_single_flower(col, mats, grp, name, attach_pos, aim_dir, petal_len, col_len, rng):
    """Build 5 clean zero-N-gon anatomical flower meshes under a named Empty."""
    flower_empty = bpy.data.objects.new(name, None)
    flower_empty.empty_display_type = "PLAIN_AXES"
    flower_empty.empty_display_size = 0.04
    flower_empty.location = attach_pos
    flower_empty.parent = grp
    col.objects.link(flower_empty)

    ax, right, up = _ortho_basis(aim_dir)
    base_name = name.replace("_GRP", "")

    # 1. Pedicel & Calyx
    bm_cal = bmesh.new()
    uv_cal = ensure_uv_layer(bm_cal)
    throat_center = _add_sculpted_calyx_and_epicalyx(
        bm_cal, uv_cal, Vector((0, 0, 0)), ax, ped_len=0.042, mat_index=0, open_factor=1.0
    )
    create_mesh_object(base_name + "_Pedicel_Calyx_GEO", bm_cal, col, [mats["Calyx"]], parent=flower_empty)

    # 2. 5 Solid Manifold Petals with spiral imbricate overlap
    bm_pet = bmesh.new()
    uv_pet = ensure_uv_layer(bm_pet)
    base_rot = rng.uniform(0.0, 2.0 * math.pi)
    for i in range(5):
        ang = base_rot + i * (2.0 * math.pi / 5.0) + rng.uniform(-0.04, 0.04)
        rad_dir = right * math.cos(ang) + up * math.sin(ang)
        p_dir = (rad_dir * 0.93 + ax * 0.36).normalized()
        _add_solid_petal(
            bm_pet, uv_pet,
            origin=throat_center - ax * 0.002 + rad_dir * 0.002,
            direction=p_dir, up_hint=ax,
            length=petal_len * rng.uniform(0.96, 1.04),
            width=petal_len * rng.uniform(0.86, 0.94),
            cup_angle=rng.uniform(0.46, 0.56),
            ruffle_amp=0.0064,
            twist=0.14 + rng.uniform(-0.06, 0.06), # Spiral imbricate overlap
            seed_offset=i * 4.7 + rng.uniform(0.0, 1.5),
            mat_index=0,
        )
    create_mesh_object(base_name + "_Petals_GEO", bm_pet, col, [mats["Petal"]], parent=flower_empty)

    # 3. 10-Ribbed Fluted Staminal Column
    bm_col = bmesh.new()
    uv_col = ensure_uv_layer(bm_col)
    col_curve = [
        throat_center - ax * 0.003,
        throat_center + ax * (col_len * 0.34) + up * 0.005,
        throat_center + ax * (col_len * 0.72) + up * 0.016,
        throat_center + ax * col_len + up * 0.032,
    ]
    col_radii = [0.0034, 0.0028, 0.0023, 0.0018]
    add_spline_tube(
        bm_col, col_curve, col_radii, sides=20, fluting_amp=0.07, fluting_freq=10,
        subdiv=5, cap_start=True, cap_end=True, uv_layer=uv_col, mat_index=0,
    )
    col_pts, col_tans = catmull_rom_samples(col_curve, subdivisions_per_seg=5)
    create_mesh_object(base_name + "_Stamen_Column_GEO", bm_col, col, [mats["Stamen"]], parent=flower_empty)

    # 4. 90 Arching Rose-Pink Filaments + Bilobed Golden Anthers
    bm_ant = bmesh.new()
    uv_ant = ensure_uv_layer(bm_ant)
    n_filaments = 90
    golden = 2.39996323
    for i in range(n_filaments):
        frac = 0.50 + 0.43 * (i / float(n_filaments - 1))
        idx = min(len(col_pts) - 2, int(frac * (len(col_pts) - 1)))
        f_origin = col_pts[idx]
        f_tan = col_tans[idx]
        _, f_r, f_u = _ortho_basis(f_tan)

        ang = i * golden + rng.uniform(-0.15, 0.15)
        rad = f_r * math.cos(ang) + f_u * math.sin(ang)
        fil_len = rng.uniform(0.0075, 0.0115) * (1.06 - 0.26 * ((frac - 0.50) / 0.43))
        fil_dir = (rad * 0.85 + f_tan * 0.45).normalized()

        f_pts = [
            f_origin,
            f_origin + fil_dir * (fil_len * 0.55) + f_tan * 0.0015,
            f_origin + fil_dir * fil_len + f_tan * 0.0025,
        ]
        add_spline_tube(bm_ant, f_pts, [0.00042, 0.00032, 0.00024], sides=6, subdiv=1, cap_start=True, cap_end=True, uv_layer=uv_ant, mat_index=0)

        a_center = f_pts[-1]
        a_rad = rng.uniform(0.00095, 0.00135)
        rot_a = Quaternion(f_tan, ang)
        for lobe_off in (-0.00045, 0.00045):
            res = bmesh.ops.create_icosphere(bm_ant, subdivisions=1, radius=a_rad)
            for v in res["verts"]:
                p = v.co.copy()
                p.x *= 1.38
                p.y *= 0.88
                p.z *= 0.78
                v.co = a_center + (rot_a @ p) + rad * lobe_off
                for f in v.link_faces:
                    f.material_index = 1
                    for loop in f.loops:
                        loop[uv_ant].uv = (0.5 + p.x * 200.0, 0.5 + p.y * 200.0)

    create_mesh_object(base_name + "_Anthers_GEO", bm_ant, col, [mats["Filament"], mats["Anther"]], parent=flower_empty)

    # 5. 5 Spreading Style Branches + Plush Velvety Ruby-Crimson Stigma Pads
    bm_stig = bmesh.new()
    uv_stig = ensure_uv_layer(bm_stig)
    tip_pos = col_pts[-1]
    tip_tan = col_tans[-1]
    _, t_r, t_u = _ortho_basis(tip_tan)
    for i in range(5):
        ang = i * (2.0 * math.pi / 5.0) + 0.3
        rad = t_r * math.cos(ang) + t_u * math.sin(ang)
        s_dir = (tip_tan * 0.70 + rad * 0.71).normalized()
        s_pts = [
            tip_pos - tip_tan * 0.002,
            tip_pos + s_dir * 0.006,
            tip_pos + s_dir * 0.0115,
        ]
        add_spline_tube(bm_stig, s_pts, [0.00072, 0.00058, 0.00050], sides=6, subdiv=1, cap_start=True, cap_end=True, uv_layer=uv_stig, mat_index=0)

        pad_pos = s_pts[-1]
        pad_rot = s_dir.to_track_quat("Z", "Y").to_matrix()
        res = bmesh.ops.create_icosphere(bm_stig, subdivisions=2, radius=0.0028)
        for v in res["verts"]:
            p = v.co.copy()
            p.z *= 0.58
            v.co = pad_pos + (pad_rot @ p)
            for f in v.link_faces:
                f.material_index = 0
                for loop in f.loops:
                    loop[uv_stig].uv = (0.5 + p.x * 180.0, 0.5 + p.y * 180.0)

    create_mesh_object(base_name + "_Stigma_Pads_GEO", bm_stig, col, [mats["Stigma"]], parent=flower_empty)


def build_flowers(col, mats, grp, primary_branches, secondary_branches, rng):
    """Place 14 hero classic red Bunga Raya blooms across the 2.1 m bush."""
    targets = []
    # All 9 primary limb tips get lush hero blooms
    for i, br in enumerate(primary_branches):
        tip = br["pts"][-1]
        h_out = Vector((tip.x, tip.y, 0.0))
        h_out = h_out.normalized() if h_out.length > 0.05 else Vector((0, -1, 0))
        if i in (0, 8):
            aim = Vector((0.08 if i == 0 else -0.14, -0.92, 0.34)).normalized()
            name = "Flower_01_Hero_GRP" if i == 0 else f"Flower_{i + 1:02d}_GRP"
        else:
            aim = (h_out * 0.82 + Vector((0, 0, rng.uniform(0.32, 0.54)))).normalized()
            name = f"Flower_{i + 1:02d}_GRP"
        targets.append((name, br, aim, rng.uniform(0.084, 0.092), rng.uniform(0.108, 0.118)))

    # Plus 5 secondary branch flower tips -> 14 total blooms
    sec_flower_brs = [sec for sec in secondary_branches if sec["role"] == "flower"][:5]
    for j, sec in enumerate(sec_flower_brs):
        tip = sec["pts"][-1]
        h_out = Vector((tip.x, tip.y, 0.0)).normalized()
        aim = (h_out * 0.84 + Vector((0, 0, rng.uniform(0.30, 0.50)))).normalized()
        targets.append((f"Flower_{10 + j:02d}_GRP", sec, aim, rng.uniform(0.080, 0.088), rng.uniform(0.102, 0.112)))

    flower_centers = []
    for name, host, aim_dir, p_len, c_len in targets:
        attach_pos = host["pts"][-1]
        _build_single_flower(col, mats, grp, name, attach_pos, aim_dir, p_len, c_len, rng)
        flower_centers.append(attach_pos + aim_dir.normalized() * 0.042)

    return flower_centers


def build_buds(col, mats, grp, secondary_branches, shoots, rng):
    """Build 10 developing conical flower buds at varied unfurling stages."""
    bud_hosts = [s for s in secondary_branches if s["role"] == "bud"] + [sh for sh in shoots if sh["role"] == "bud"]
    for i, host in enumerate(bud_hosts[:10]):
        name = f"Bud_{i + 1:02d}_GEO"
        attach_pos = host["pts"][-1]
        aim = (host["tans"][-1] * 0.55 + Vector((0, 0, 0.84))).normalized()
        open_stage = 0.10 + 0.58 * (i / 9.0)

        bm = bmesh.new()
        uv_layer = ensure_uv_layer(bm)
        ax, right, up = _ortho_basis(aim)
        throat = _add_sculpted_calyx_and_epicalyx(bm, uv_layer, attach_pos, ax, ped_len=0.030, mat_index=0, open_factor=open_stage)

        cone_len = 0.034 + 0.022 * open_stage
        n_rings = 11
        sides = 15
        rings = []
        for ir in range(n_rings):
            v = ir / float(n_rings - 1)
            r = (0.0058 + 0.0046 * open_stage) * math.sin(math.pi * (0.10 + 0.90 * v)) * (1.0 - 0.52 * (v ** 2.2))
            if ir == n_rings - 1:
                r = 0.0005
            twist = v * 1.15
            ring = []
            for k in range(sides):
                ang = 2.0 * math.pi * k / float(sides) + twist
                flute = 1.0 + 0.16 * math.cos(5.0 * ang)
                rad_v = (right * math.cos(ang) + up * math.sin(ang)) * (r * flute)
                ring.append(bm.verts.new(throat + ax * (v * cone_len) + rad_v))
            rings.append(ring)

        for ir in range(n_rings - 1):
            v0, v1 = ir / float(n_rings - 1), (ir + 1) / float(n_rings - 1)
            for k in range(sides):
                kn = (k + 1) % sides
                f = bm.faces.new((rings[ir][k], rings[ir][kn], rings[ir + 1][kn], rings[ir + 1][k]))
                f.material_index = 1
                u0, u1 = k / float(sides), (k + 1) / float(sides)
                for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    loop[uv_layer].uv = uv

        # Cap tip with triangle fan -> zero N-gons!
        tip = bm.verts.new(throat + ax * (cone_len + 0.0015))
        last = rings[-1]
        for k in range(sides):
            kn = (k + 1) % sides
            tri = bm.faces.new((last[k], last[kn], tip))
            tri.material_index = 1
            for loop in tri.loops:
                loop[uv_layer].uv = (0.5, 1.0)

        create_mesh_object(name, bm, col, [mats["Calyx"], mats["Petal"]], parent=grp)


# ==============================================================================
# MAYA EXPORT (FBX + USD + JSON MATERIAL MANIFEST)
# ==============================================================================

def _select_collection_recursive(col):
    for obj in col.objects:
        obj.select_set(True)
    for child in col.children:
        _select_collection_recursive(child)


def export_for_maya(export_dir, material_manifest):
    """Export Maya-ready FBX, USD, and hibiscus_materials.json."""
    os.makedirs(export_dir, exist_ok=True)
    manifest_path = os.path.join(export_dir, "hibiscus_materials.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({"textures_dir": "textures", "materials": material_manifest}, f, indent=2)

    root_col = bpy.data.collections.get(ROOT_GROUP_NAME)
    if root_col is None:
        return

    # Select only Hibiscus_Plant_GRP objects
    for obj in bpy.data.objects:
        obj.select_set(False)
    _select_collection_recursive(root_col)

    fbx_path = os.path.join(export_dir, "hibiscus_bunga_raya.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"EMPTY", "MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
    )

    usd_path = os.path.join(export_dir, "hibiscus_bunga_raya.usdc")
    if hasattr(bpy.ops.wm, "usd_export"):
        try:
            usd_props = set(bpy.ops.wm.usd_export.get_rna_type().properties.keys())
            usd_kwargs = {
                "filepath": usd_path,
                "selected_objects_only": True,
                "export_materials": True,
                "generate_preview_surface": True,
                "relative_paths": True,
                "export_cameras": False,
                "export_lights": False,
            }
            if "export_textures_mode" in usd_props:
                usd_kwargs["export_textures_mode"] = "NEW"
            elif "export_textures" in usd_props:
                usd_kwargs["export_textures"] = True
            if "generate_materialx_network" in usd_props:
                usd_kwargs["generate_materialx_network"] = True
            if "convert_orientation" in usd_props:
                usd_kwargs["convert_orientation"] = True
                usd_kwargs["export_global_forward_selection"] = "NEGATIVE_Z"
                usd_kwargs["export_global_up_selection"] = "Y"
            bpy.ops.wm.usd_export(**usd_kwargs)
        except Exception as exc:
            print(f"[INFO] USD export skipped ({exc}); FBX + textures + JSON exported cleanly.")


def _enable_material_viewport():
    """Switch any Solid 3D Viewport to Material Preview so PBR colors appear immediately."""
    try:
        wm = getattr(bpy.context, "window_manager", None)
        if wm is None:
            return
        for win in wm.windows:
            scr = getattr(win, "screen", None)
            if scr is None:
                continue
            for area in scr.areas:
                if area.type == "VIEW_3D":
                    for space in area.spaces:
                        if space.type == "VIEW_3D" and space.shading.type == "SOLID":
                            space.shading.type = "MATERIAL"
    except Exception:
        pass


# ==============================================================================
# MASTER ENTRY POINT
# ==============================================================================

def build_hibiscus():
    """Rebuild the extra-large photorealistic Maya-ready Hibiscus bush."""
    rng = random.Random(SEED)
    export_dir = resolve_export_dir()

    cleanup_previous()
    _, subs, rig, grp_empties = build_hierarchy()
    mats, manifest = build_materials(export_dir)

    build_soil_mound(subs["Soil_Mound_GRP"], mats, grp_empties["Soil_Mound_GRP"], rng)
    build_roots(subs["Roots_GRP"], mats, grp_empties["Roots_GRP"], rng)
    primary_branches, secondary_branches, shoots = build_stem_and_branches(
        subs["Stem_Branches_GRP"], mats, grp_empties["Stem_Branches_GRP"], rng
    )
    flower_centers = build_flowers(
        subs["Flowers_GRP"], mats, grp_empties["Flowers_GRP"], primary_branches, secondary_branches, rng
    )
    build_leaves(
        subs["Leaves_GRP"], mats, grp_empties["Leaves_GRP"],
        primary_branches, secondary_branches, shoots, flower_centers, rng,
    )
    build_buds(
        subs["Buds_GRP"], mats, grp_empties["Buds_GRP"],
        secondary_branches, shoots, rng,
    )

    if EXPORT_FOR_MAYA:
        export_for_maya(export_dir, manifest)

    _enable_material_viewport()
    return rig, export_dir


if __name__ == "__main__":
    _, out_dir = build_hibiscus()
    print(f"Hibiscus rosa-sinensis built and exported for Maya at: {out_dir}")
