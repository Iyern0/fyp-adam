"""
Headless Blender driver for the plant LOD pipeline.

Run through tools/build_plant.py, never directly:

    blender --background --factory-startup --python tools/blender/plant_build.py \
            -- <species_key> <out_dir> <lod0,lod1,...>

Contract
--------
1. Load the species module named in tools/species/<key>.json and call its `entry`.
2. For every requested LOD, copy the source parts that survive that LOD's
   size filter, join them into one object, decimate to the triangle budget and
   export  <key>_LOD<n>.fbx  (textures copied beside it, not embedded).
3. A LOD with a budget of <= 2 triangles is exported as a camera-facing
   billboard card: <key>_Billboard.fbx + <key>_Billboard.png.
4. Write <key>_manifest.json with measured triangle counts so the Unity side
   never has to guess what it imported.

Why the size filter exists
--------------------------
Plain collapse decimation hits a floor on this kind of asset: the hibiscus is
~250 separate shells (leaves, petals, anthers, rootlets, soil clods) and
collapse refuses to degenerate small shells. Dropping parts below a species
configured size first lowers the floor far enough for a real far LOD.
"""

import bmesh
import importlib.util
import json
import math
import os
import shutil
import sys
import traceback

import bpy
from mathutils import Vector

UNDERGROUND_HINTS = ("soil", "root")


# --------------------------------------------------------------------------- io
def argv_after_ddash():
    argv = list(sys.argv)
    if "--" not in argv:
        raise SystemExit("expected: -- <species_key> <out_dir> <lods>")
    return argv[argv.index("--") + 1 :]


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load species module: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ scene math
def meshes_of(root_collection):
    return [ob for ob in root_collection.all_objects if ob.type == "MESH"]


def world_bounds(objs):
    """World-space AABB of one object or a list of objects."""
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    xs, ys, zs = [], [], []
    for ob in objs:
        mw = ob.matrix_world
        for corner in ob.bound_box:
            co = mw @ Vector(corner)
            xs.append(co.x)
            ys.append(co.y)
            zs.append(co.z)
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


def diagonal(ob):
    (x0, x1), (y0, y1), (z0, z1) = world_bounds(ob)
    return math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2)


def tri_count(objs):
    deps = bpy.context.evaluated_depsgraph_get()
    total = 0
    for ob in objs:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        total += len(me.loop_triangles)
        ev.to_mesh_clear()
    return total


def is_underground(ob):
    name = ob.name.lower()
    return any(h in name for h in UNDERGROUND_HINTS)


def copy_join(sources, name):
    """Copy the given objects into the scene root, join them, freeze transform."""
    for ob in bpy.data.objects:
        ob.select_set(False)
    copies = []
    for src in sources:
        cp = src.copy()
        cp.data = src.data.copy()
        cp.parent = None
        bpy.context.scene.collection.objects.link(cp)
        cp.matrix_world = src.matrix_world
        copies.append(cp)
    if not copies:
        raise SystemExit("no objects selected for " + name)
    for cp in copies:
        cp.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    joined.data.name = name + "_mesh"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return joined


def world_z(ob, which):
    zs = [(ob.matrix_world @ v.co).z for v in ob.data.vertices]
    return (min(zs) if which == 0 else max(zs)) if zs else 0.0


def used_material_names(ob):
    """Distinct material names an object actually paints with.

    This - not the part count - is what decides draw calls in Unity: the LOD is
    exported as one joined mesh, so each distinct material becomes one submesh.
    """
    names = set()
    slots = ob.data.materials
    for poly in ob.data.polygons:
        idx = poly.material_index
        if idx < len(slots) and slots[idx] is not None:
            names.add(slots[idx].name)
    return sorted(names)


def decimate_to(ob, target_tris):
    current = tri_count([ob])
    if current <= target_tris:
        return current
    mod = ob.modifiers.new("LOD_decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = max(0.0005, target_tris / float(current))
    mod.use_collapse_triangulate = True
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return tri_count([ob])


def export_fbx(ob, path):
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        path_mode="RELATIVE",
        embed_textures=False,
    )


# ------------------------------------------------------------------- billboard
def render_billboard(above_ground, png_path, size=512):
    """Orthographic side render with alpha; EEVEE when available, else Workbench."""
    (x0, x1), (y0, y1), (z0, z1) = world_bounds(above_ground)
    cx = (x0 + x1) / 2.0
    height = max(0.1, z1 - z0)
    width = max(0.1, y1 - y0)
    span = max(height, width) * 1.12

    cam_data = bpy.data.cameras.new("Billboard_cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = span
    cam = bpy.data.objects.new("Billboard_cam", cam_data)
    cam.location = (cx + 20.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0)
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(90.0))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    # reset_scene() removed the startup lamp, so light the sprite ourselves:
    # two suns crosslight the silhouette and a grey world fills the shadows.
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Billboard_world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.80, 0.84, 1.0)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    for name, energy, z_rot in (("Billboard_key", 4.0, 90.0), ("Billboard_fill", 1.8, -90.0)):
        lamp = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        lamp.data.energy = energy
        lamp.rotation_euler = (math.radians(65.0), 0.0, math.radians(z_rot))
        scene.collection.objects.link(lamp)
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = png_path

    engine = "BLENDER_EEVEE"
    try:
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 8
        bpy.ops.render.render(write_still=True)
    except Exception as exc:  # no GPU, or the engine id moved again
        print(f"[billboard] EEVEE failed ({exc}); falling back to Workbench")
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "TEXTURE"
        engine = "BLENDER_WORKBENCH"
        bpy.ops.render.render(write_still=True)
    return engine


def build_billboard_card(above_ground, png_path, name):
    (x0, x1), (y0, y1), (z0, z1) = world_bounds(above_ground)
    height = max(0.1, z1 - z0)
    width = max(y1 - y0, height * 0.5)
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0

    verts = [
        (cx, cy, z0),
        (cx, cy, z1),
        (cx + width * 0.5, cy, z1),
        (cx + width * 0.5, cy, z0),
    ]
    faces = [(0, 1, 2, 3)]
    uvs = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)]

    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    uv_layer = me.uv_layers.new(name="map1")
    for loop in me.loops:
        uv_layer.data[loop.index].uv = uvs[loop.vertex_index]

    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    mat = bpy.data.materials.new(name + "_mat")
    mat.use_nodes = True
    mat.blend_method = "CLIP"
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(png_path, check_existing=True)
    tex.extension = "CLIP"
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.node_tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.9
    me.materials.append(mat)
    return ob, {"width_m": round(width, 3), "height_m": round(height, 3)}


def reset_scene():
    """Empty the startup scene: its default Cube is 2 m wide at the origin and
    lands in front of the orthographic billboard camera as a grey slab."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)



# ----------------------------------------------------------------- growth stages
FLOWER_HINTS = (
    "flower", "bloom", "petal", "calyx", "corolla", "sepal",
    "stamen", "stigma", "filament", "anther", "wing", "keel", "bud",
)


def looks_like_flower(text):
    lowered = text.lower()
    return any(hint in lowered for hint in FLOWER_HINTS)


def drop_flower_faces(ob):
    """Delete the faces that carry a flower material, leaving stem, leaves and soil."""
    me = ob.data
    doomed_materials = {
        index for index, material in enumerate(me.materials)
        if material is not None and looks_like_flower(material.name)
    }
    if not doomed_materials:
        return 0

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    faces = [f for f in bm.faces if f.material_index in doomed_materials]
    if faces:
        bmesh.ops.delete(bm, geom=faces, context="FACES")
        bm.to_mesh(me)
        me.update()
    bm.free()
    return len(faces)


def apply_stage(sources, stage):
    """
    One species mesh set, resized for a growth stage: a scale factor, and optionally all
    flowers removed. Seedlings reuse the mature geometry rather than a second growth
    model, so the shape is right but the branching is not literally juvenile.
    """
    scale = float(stage.get("scale", 1.0))
    if scale != 1.0:
        from mathutils import Matrix
        factor = Matrix.Scale(scale, 4)
        for ob in sources:
            # Bake the world-space geometry into the mesh, then drop the parent chain and the
            # transform. copy_join() re-applies a parented object's inherited matrix, which put
            # the flower parts back at full size after this step.
            world = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = world
            ob.data.transform(factor @ world)
            ob.matrix_world = Matrix.Identity(4)
        print(f"[plant_build] stage scale {scale:g} baked into {len(sources)} meshes")

    if stage.get("flowers", True):
        return sources

    kept = []
    for ob in sources:
        if looks_like_flower(ob.name):
            continue
        drop_flower_faces(ob)
        if len(ob.data.polygons) == 0:
            continue
        kept.append(ob)

    print(f"[plant_build] stage removes flowers: {len(sources)} -> {len(kept)} parts")
    return kept


# ------------------------------------------------------------------------ main
def main():
    args = argv_after_ddash()
    species_key, out_dir, lod_spec = args[:3]
    stage_name = args[3] if len(args) > 3 else "flowering"
    reset_scene()
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    cfg_path = os.path.join(repo_root, "tools", "species", species_key + ".json")
    with open(cfg_path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    targets = [int(v) for v in lod_spec.split(",") if v != ""]
    budgets = {int(k): int(v) for k, v in cfg["lod_tris"].items()}
    drop_m = {int(k): float(v) for k, v in cfg.get("lod_drop_m", {}).items()}
    os.makedirs(out_dir, exist_ok=True)

    module_path = os.path.abspath(os.path.join(os.path.dirname(cfg_path), cfg["module"]))
    mod = load_module(module_path, "plant_species_" + species_key)

    if hasattr(mod, "DEFAULT_EXPORT_DIR"):
        mod.DEFAULT_EXPORT_DIR = out_dir
    if "export_for_maya" in cfg and hasattr(mod, "EXPORT_FOR_MAYA"):
        mod.EXPORT_FOR_MAYA = bool(cfg["export_for_maya"])

    root_name = getattr(mod, "ROOT_GROUP_NAME", None)
    getattr(mod, cfg["entry"])()

    root_col = bpy.data.collections.get(root_name) if root_name else None
    sources = meshes_of(root_col) if root_col else [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not sources:
        raise SystemExit("species build produced no meshes")

    stages = cfg.get("stages", {})
    stage = stages.get(stage_name)
    if stage is None:
        raise SystemExit(
            f"unknown stage '{stage_name}' for {species_key}. "
            f"Known: {', '.join(sorted(stages)) or '(none - add a stages block to the config)'}")
    sources = apply_stage(sources, stage)
    print(f"[plant_build] after stage: {len(sources)} parts, z {min(world_z(ob, 0) for ob in sources):+.3f}"
          f"..{max(world_z(ob, 1) for ob in sources):+.3f}")
    prefix = "" if stage_name == "flowering" else stage_name + "_"

    sizes = {ob.name: diagonal(ob) for ob in sources}
    above_ground = [ob for ob in sources if not is_underground(ob)]
    full_tris = tri_count(sources)
    print(f"[plant_build] {species_key}: {len(sources)} parts, {full_tris} tris source")

    manifest = {
        "species": species_key,
        "stage": stage_name,
        "stage_scale": float(stage.get("scale", 1.0)),
        "stage_flowers": bool(stage.get("flowers", True)),
        "display": cfg.get("display"),
        "common": cfg.get("common"),
        "status": cfg.get("status"),
        "unit": "metre",
        "up_axis": "Y",
        "source_parts": len(sources),
        "source_tris": full_tris,
        "textures_embedded": False,
        "lods": {},
    }
    bbox = world_bounds(sources)
    manifest["bounds_m"] = {
        "x": [round(bbox[0][0], 3), round(bbox[0][1], 3)],
        "y": [round(bbox[1][0], 3), round(bbox[1][1], 3)],
        "z": [round(bbox[2][0], 3), round(bbox[2][1], 3)],
    }

    for lod in targets:
        budget = budgets.get(lod, 0)
        if budget <= 2:
            png = os.path.join(out_dir, f"{prefix}{species_key}_Billboard.png")
            engine = render_billboard(above_ground, png, size=512)
            card, info = build_billboard_card(above_ground, png, f"{species_key}_{stage_name}_Billboard")
            fbx = os.path.join(out_dir, f"{prefix}{species_key}_Billboard.fbx")
            export_fbx(card, fbx)
            manifest["lods"][str(lod)] = {
                "kind": "billboard",
                "file": os.path.basename(fbx),
                "tris": tri_count([card]),
                "texture": os.path.basename(png),
                "render_engine": engine,
                **info,
            }
            print(f"[plant_build] LOD{lod} billboard -> {fbx} ({engine})")
            continue

        keep_below = drop_m.get(lod, 0.0)
        kept = [ob for ob in sources if sizes[ob.name] >= keep_below]
        lod_ob = copy_join(kept, f"{species_key}_{stage_name}_LOD{lod}")
        got = decimate_to(lod_ob, budget)
        fbx = os.path.join(out_dir, f"{prefix}{species_key}_LOD{lod}.fbx")
        export_fbx(lod_ob, fbx)
        manifest["lods"][str(lod)] = {
            "kind": "mesh",
            "file": os.path.basename(fbx),
            "tris": got,
            "requested_tris": budget,
            "parts": len(kept),
            "materials": len(used_material_names(lod_ob)),
            "material_names": used_material_names(lod_ob),
            "dropped_below_m": keep_below,
        }
        print(f"[plant_build] LOD{lod} {len(kept)} parts -> 1 mesh, {got} tris, "
              f"{len(used_material_names(lod_ob))} materials (asked {budget}) -> {fbx}")
        bpy.data.objects.remove(lod_ob, do_unlink=True)

    # Unity's JsonUtility cannot read the "0".."3" keys above, so also emit an array
    manifest["lods_list"] = [
        dict(lod=int(key), **manifest["lods"][key])
        for key in sorted(manifest["lods"], key=int)
    ]

    manifest_path = os.path.join(out_dir, f"{species_key}_{stage_name}_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"[plant_build] manifest -> {manifest_path}")

    # Unity reads manifests through Resources.Load at runtime, so mirror it there.
    res_dir = os.path.join(repo_root, "Assets", "Resources", "Plants")
    os.makedirs(res_dir, exist_ok=True)
    shutil.copyfile(manifest_path, os.path.join(res_dir, f"{species_key}_{stage_name}_manifest.json"))
    if stage_name == "flowering":
        # Every loader before stages existed asks for this name, so keep it.
        shutil.copyfile(manifest_path, os.path.join(out_dir, species_key + "_manifest.json"))
        shutil.copyfile(manifest_path, os.path.join(res_dir, species_key + "_manifest.json"))
    print(f"[plant_build] manifest mirrored -> {res_dir}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        sys.exit(1)
