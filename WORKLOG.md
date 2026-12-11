# WORKLOG — Hibiscus 3D Model (`fyp adam`)

## Plan
- Build a self-contained, paste-and-run Blender Python script (`hibiscus_blender.py`) for a young flowering classic red *Bunga Raya* (*Hibiscus rosa-sinensis*) shrub with:
  - Surface-flared roots gripping a textured dirt mound (`01_Soil_Mound` toggleable in Outliner) + full underground taproot & fibrous root network (`02_Roots`).
  - Woody-to-green branching stem and twigs (`03_Stem_Branches`), sculpted serrated leaves (`04_Leaves`), 5 detailed red blooms (`05_Flowers`), and 4 buds (`06_Buds`).
  - Semi-realistic procedural PBR shaders compatible with Blender 4.2–4.5+ LTS (and 3.6 LTS fallback), model only (no cameras or lights).
- Verify syntax + static API compatibility + end-to-end mock build (`verify_hibiscus.py`).
- Final visual confirmation inside user's Blender installation.

---

### 2026-12-11 00:34 — Built & locally verified `hibiscus_blender.py`
**What happened:** Locked all 7 design choices with the user (young flowering shrub matching `3DM14PM` + classic red *Bunga Raya* bloom matching `1381847234`, surface-flared roots on a dirt mound with full underground roots modeled underneath, semi-realistic procedural PBR, Blender 4.2–4.5+ & 3.6 fallback, model only with no camera or lights) and wrote `hibiscus_blender.py`.
**Found / changed:**
- Created `hibiscus_blender.py` with 6 organized sub-collections under `Hibiscus_Plant` and master Empty `Hibiscus_Master_Rig` (scale `1.0` ≈ `0.97 m` above ground, `-0.356 m` underground roots).
- Verified with `python -m py_compile "c:\Users\kiifu\Desktop\fyp adam\hibiscus_blender.py"` (exit 0) and mock harness `verify_hibiscus.py` (exit 0, `ALL CHECKS PASSED`, double-run idempotency verified):
  - `01_Soil_Mound`: 3 objs, 4,265 verts, 4,528 faces (`Z=[-0.024, +0.091]`, `1.04x1.04 m`)
  - `02_Roots`: 2 objs, 3,590 verts, 3,590 faces (`Z=[-0.356, +0.119]`, `0.65x0.61 m`)
  - `03_Stem_Branches`: 2 objs, 1,667 verts, 1,667 faces (`Z=[+0.056, +0.881]`)
  - `04_Leaves`: 2 objs, 13,454 verts, 11,470 faces (`Z=[+0.348, +0.839]`)
  - `05_Flowers`: 30 objs (5 blooms × 5 anatomical parts + 5 parent Empties), 23,775 verts, 27,900 faces (`Z=[+0.519, +0.971]`)
  - `06_Buds`: 4 objs, 2,248 verts, 2,200 faces (`Z=[+0.526, +0.878]`)
  - Total: **48,999 verts, 51,355 base faces, 11 PBR materials**, 0 cameras/lights created, 0 deprecated Blender 4.x APIs.
**Artefacts:** `hibiscus_blender.py`, `WORKLOG.md`, scratch verification harness `verify_hibiscus.py`.
**Status:** ⚠️ provisional (Blender is not installed on this PC; visual mesh & shader check pending first paste-and-run in user's Blender)

---

### 2026-12-11 00:55 — Upgraded to photorealistic 2.15 m Maya-ready Hibiscus + 1-click Maya importer
**What happened:** Rebuilt `hibiscus_blender.py` to an extra-large mature *Hibiscus rosa-sinensis* (*Bunga Raya*) bush (~2.15 m tall, ~1.53 m canopy span, ~8.4 cm thick fluted woody trunk) with closed-solid botanical thickness on all leaves/petals, baked 1024x1024 `numpy` PBR PNG texture maps (zero un-exportable Blender procedural nodes), Maya-safe naming/UVs (`map1`), auto-export (`FBX`, `USDC`, `hibiscus_materials.json`, `textures/*.png`), and created companion `hibiscus_maya_import.py`.
**Found / changed:**
- Rebuilt `hibiscus_blender.py` and created `hibiscus_maya_import.py` (supports Arnold `aiStandardSurface` + `aiNormalMap` + `randomwalk` SSS and native Maya `standardSurface` + tangent-space `bump2d`).
- Verified with `python -m py_compile` on both scripts (exit 0) and `verify_hibiscus.py` (exit 0, `ALL CHECKS PASSED`, double-run idempotency):
  - `Soil_Mound_GRP`: 6 objs, 16,296 verts, 17,100 faces (`1.76x1.76 m`, includes 90 clods/pebbles, 5 dry leaves, 8 fallen twigs, 2 fallen petal clusters)
  - `Roots_GRP`: 3 objs, 7,058 verts, 7,560 faces (`Z=[-0.890, +0.236]`, 8 surface-flared buttress roots + taproot + 14 laterals + 56 rootlets)
  - `Stem_Branches_GRP`: 4 objs, 5,120 verts, 5,492 faces (`Z=[+0.114, +2.054]`, ~8.4 cm woody trunk, 7 primary limbs, 18 secondary branches, 24 green shoots)
  - `Leaves_GRP`: 3 objs, 65,534 verts, 65,968 faces (~190 closed-solid serrated leaves with raised underside midribs)
  - `Flowers_GRP`: 67 objs (11 blooms x 5 manifold parts + Empties), 102,905 verts, 123,288 faces (`Z=[+1.092, +2.152]`, 90 filaments/anthers + 5 ruby stigmas each)
  - `Buds_GRP`: 9 objs (8 buds + Empty), 5,352 verts, 5,224 faces
  - Total: **202,265 verts, 224,632 quads/tris (0 N-gons)**, **30 PNG textures (`1024x1024`)**, **13/13 PBR materials** rebuilt cleanly in both Arnold and `standardSurface` Maya mocks.
**Artefacts:** `hibiscus_blender.py`, `hibiscus_maya_import.py`, `WORKLOG.md`, updated `verify_hibiscus.py`.
**Status:** ⚠️ provisional (Blender & Maya are not installed on this PC; awaiting live run in Blender and import into Maya)

---

### 2026-12-11 01:16 — Fixed black-texture / shiny-silver bug + verified real Blender 5.3.1 render & Maya exports
**What happened:** Diagnosed why the user saw all-shiny-silver materials in Blender (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`). Changing `img.colorspace_settings.name` *after* `img.pixels.foreach_set(...)` wiped every generated `bpy.data.images` buffer to `(0, 0, 0, 1)`, turning every albedo map black and every roughness map `0.0` (mirror).
**Found / changed:**
- Fixed `_save_image_png()` in `hibiscus_blender.py` to set `colorspace_settings.name` **before** `pixels.foreach_set(...)` and call `img.update()` before `img.save()`.
- Calibrated all 13 `sRGB` albedo maps to true sRGB `[0..1]` values, added `mat.diffuse_color` + `mat.roughness` Solid-mode fallbacks + `Metallic = 0.0`, added `_enable_material_viewport()`, and updated `export_for_maya()` USD flags for Blender 5.3 (`export_textures_mode="NEW"`, `generate_materialx_network=True`).
- Ran real Blender 5.3.1 headless (`--background --python hibiscus_blender.py`, exit 0 in 20s): generated **30 valid `1024×1024` PNGs** (`petal_albedo.png` mean `[173.9, 20.2, 27.2]`, `leaf_mature_albedo.png` mean `[36.6, 91.6, 24.2]`, `soil_albedo.png` mean `[69.1, 47.2, 29.5]`, `anther_albedo.png` mean `[243.5, 196.3, 35.6]`), `hibiscus_bunga_raya.fbx` (**27,228,220 B**), `hibiscus_bunga_raya.usdc` (**6,828,595 B**), and `hibiscus_materials.json` (**5,131 B**).
- Rendered real EEVEE verification image (`verify_render.png`, 39s, exit 0) and inspected it: vivid scarlet flowers with dark maroon throats & golden anthers, deep emerald + young green veined leaves, woody bark-to-green stems, earthy brown roots gripping dark brown loam soil, zero shiny silver.
- Verified `hibiscus_maya_import.py` against the real `maya_export/` files in both Arnold `aiStandardSurface` and `standardSurface` mocks (`13/13` shaders wired).
**Artefacts:** `hibiscus_blender.py`, `maya_export/*`, `WORKLOG.md`, `C:\Users\kiifu\.dsh\LESSONS.md`, scratch `render_verify.py` & `verify_render.png`.
**Status:** ✅ confirmed in real Blender 5.3.1 (live Maya 2027 import awaits user run once Maya installer finishes)

---

### 2026-12-11 03:33 — Upgraded botanical realism + verified real Maya 2027 scene (`hibiscus_bunga_raya.ma`)
**What happened:** Upgraded `hibiscus_blender.py` to fix sparse branching, thin foliage, uniform surface roots, and empty center canopy, and upgraded `hibiscus_maya_import.py` for Maya 2027 Viewport 2.0 + Arnold + VR compatibility. Verified both in real **Blender 5.3.1** and real **Maya 2027 (`mayapy.exe`)**.
**Found / changed:**
- `hibiscus_blender.py`: 9 organic primary limbs (including central inner-crown leader), 26 secondary branches, 38 green shoots, ~360 closed-solid serrated leaves, 14 hero scarlet blooms, 10 developing buds, 7 asymmetric half-submerged gnarled collar roots gripping an irregular clumpy loam mound + deep underground taproot/rootlet network. Silenced `Material.use_nodes` Blender 5.3 warning.
- `hibiscus_maya_import.py`: switched to native `standardSurface` + tangent-space `bump2d` (Viewport 2.0 + Arnold + VR compatible), multiplied `subsurfaceScale` by `100.0` (m -> cm), smoothed normals (`polySoftEdge angle=180`), added `Preview_Lighting_GRP` (3 daylight directional lights, deletable for VR export), enabled Viewport 2.0 SSAO + 8x MSAA + textures/lights, added `save_scene_path`.
- Real Blender 5.3.1 export (exit 0, 25s, 0 warnings) + EEVEE render (`verify_render.png`, 23s, exit 0) visually confirmed lush overlapping foliage, filled center canopy, partially buried gnarled roots, and 14 scarlet blooms.
- Real Maya 2027 (`mayapy.exe`, exit 0, 26s): imported FBX, smoothed **92 meshes**, wired **13/13 `standardSurface` PBR shaders**, created **3 lights** in `Preview_Lighting_GRP`, and saved `maya_export/hibiscus_bunga_raya.ma` (**48,091,129 B**).
**Artefacts:** `hibiscus_blender.py`, `hibiscus_maya_import.py`, `maya_export/hibiscus_bunga_raya.ma`, `maya_export/hibiscus_bunga_raya.fbx`, `maya_export/hibiscus_bunga_raya.usdc`, `WORKLOG.md`.
**Status:** ✅ confirmed in both real Blender 5.3.1 and real Maya 2027
