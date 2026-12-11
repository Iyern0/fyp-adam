# Species authoring: module to Windows build

Audience: an agent or a person adding a fourth plant to the garden. The pipeline is
`tools/build_plant.py` (host CLI) -> `tools/blender/plant_build.py` (in-Blender driver)
-> `tools/species/<key>.json` (config). One species = one Python module + one JSON file.

Read this with `tools/validate_species.py` open: the validator encodes the same contract,
and step 2 is where it bites.

**Status of the claims here.** Everything marked *(code)* was read from this repo on
2026-12-11: `tools/build_plant.py`, `tools/blender/plant_build.py`, `tools/blender/plantlib.py`,
the three species modules/JSONs, `Assets/Editor/{GardenBuild,PlantPrefabs,BuildDesktop,GardenBudgetCheck}.cs`,
`Assets/Scripts/Runtime/{GardenSpawner,PlantLibrary}.cs`, `tools/garden_budget.py`,
`Assets/Garden/layout.json`, `WORKLOG.md`. Nothing marked *(assumed)* was executed by the
author of this page: no Blender and no Unity run happened while writing it.

---

## The contract at a glance

`plant_build.py` reads exactly these keys (line numbers are as of this commit):

| Key | Required | Read at | Shape |
| --- | --- | --- | --- |
| `module` | yes | `plant_build.py:383` | path to a `.py`, resolved **relative to the JSON file** |
| `entry` | yes | `plant_build.py:392` | attribute called with **no arguments** |
| `lod_tris` | yes | `plant_build.py:379` | `{"0": 15000, ...}`; a value `<= 2` becomes a billboard |
| `stages` | yes | `plant_build.py:399` | `{name: {"scale": number, "flowers": bool}}`, must include `flowering` |
| `lod_drop_m` | no | `plant_build.py:380` | `{"1": 0.04, ...}` per-LOD part-size floor in metres |
| `export_for_maya` | no | `plant_build.py:388` | bool, copied onto `module.EXPORT_FOR_MAYA` when that exists |
| `display`, `common`, `status` | no | `plant_build.py:420-422` | strings copied into the manifest; Unity reads them |
| `key` | no | nowhere | string; if present it must equal the filename |
| `notes` | no | nowhere | free text for humans |

The species id is the **filename** (`tools/species/telang.json` -> `telang`), not a key.
`build_plant.py:109` reads `cfg["lod_tris"]` and `plant_build.py` reads `module`/`entry`
with `[]`, so a missing one is a traceback, not a message - which is why the validator exists.

---

## 1. Write the generator module

Create `tools/blender/species/<key>.py` (hibiscus predates this layout and lives at the repo
root as `hibiscus_blender.py`; that works because its `module` path points there).

It must, at module level, define a zero-argument entry point and the collection the builder
should harvest:

```python
import os, sys
import bpy
from mathutils import Vector

_BLENDER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BLENDER_DIR not in sys.path:
    sys.path.insert(0, _BLENDER_DIR)
import plantlib as pl

ROOT_GROUP_NAME = "Telang_Plant_GRP"   # harvest only this collection
DEFAULT_EXPORT_DIR = None              # plant_build.py overwrites it with --out
EXPORT_FOR_MAYA = False

def build_plant():                     # json `entry` points here
    return build_telang()
```

Rules the builder actually relies on *(code)*:

- **One object per organ.** `plant_build.py` drops parts by name/size and removes flowers
  per object and per face; a module that joins everything into one mesh disables both.
- **The entry takes no arguments.** `getattr(mod, cfg["entry"])()`.
- **Use `ROOT_GROUP_NAME`.** Without it the driver exports *every* mesh in the scene
  (`plant_build.py:394-395`), including anything a previous step left behind.
- **Material names carry the flower vocabulary.** `FLOWER_HINTS` is
  `flower, bloom, petal, calyx, corolla, sepal, stamen, stigma, filament, anther, wing, keel, bud`
  (`plant_build.py:297-300`). A flower that matches none of those survives `"flowers": false`.
- **Part names carry the underground vocabulary.** `UNDERGROUND_HINTS = ("soil", "root")`
  (`plant_build.py:40`). Those objects are cut from the billboard render; a leaf called
  `rootward_leaf` would silently vanish from the sprite.
- **No camera, no lights** in the module. `reset_scene()` empties the file and the billboard
  pass builds its own camera, two suns and a grey world.
- **Real scale, metres, +Z up while building** (`plantlib` docstring). The FBX exporter converts
  to Y-up with `apply_unit_scale=True`, `FBX_SCALE_UNITS`.

**Command - parse without importing (the module needs `bpy`, the host does not have it):**

```bash
python -c "import ast;ast.parse(open('tools/blender/species/<key>.py',encoding='utf-8').read())"
```

**Inspect:** no output, exit 0. Then confirm the entry exists by name:

```bash
grep -n "^def build_plant\|^ROOT_GROUP_NAME" tools/blender/species/<key>.py
```

---

## 2. Write the config and validate it

Create `tools/species/<key>.json`:

```json
{
  "key": "<key>",
  "display": "Clitoria ternatea",
  "common": "Bunga Telang",
  "status": "HERO_B",
  "module": "../blender/species/<key>.py",
  "entry": "build_plant",
  "export_for_maya": false,
  "lod_tris": { "0": 15000, "1": 4000, "2": 2200, "3": 2 },
  "lod_drop_m": { "1": 0.03, "2": 0.08 },
  "notes": "Measured numbers and what the floors drop.",
  "stages": {
    "seedling": { "scale": 0.4, "flowers": false },
    "mature":   { "scale": 0.75, "flowers": true },
    "flowering":{ "scale": 1.0, "flowers": true }
  }
}
```

Why these shapes *(code)*: `module` is joined onto the JSON's own directory, so the path is
written from `tools/species/`, not from the repo root. `lod_tris` keys are JSON strings and
are `int()`-ed. A budget of `2` or less means "billboard", not "tiny mesh". `stages` must
contain `flowering`: it is `build_plant.py`'s default `--stage` and the only stage whose
manifest is mirrored as `<key>_manifest.json`.

**Command:**

```bash
python tools/validate_species.py --species <key>
```

**Inspect:** `tools/species/<key>.json  OK   LODs 0,1,2,3 (billboard 3); 3 stages: ...` and
exit 0. A missing `entry`, a bad floor key or a `stages` typo prints the exact key and exits 1.
Warnings do not fail the run; they flag silent defaults (missing `scale`, unknown keys,
no billboard LOD, no LOD0/1/2).

Do not leave scratch JSON in `tools/species/`: `build_plant.py:35-38` lists every `*.json`
there as a known species. Validate fixtures with `--dir`.

---

## 3. Build the four LODs

**Command (this is the real CLI; there is no `--species`, `--rebuild`, `--glb-only` or
`--export-dir` flag):**

```bash
python tools/build_plant.py <key>                     # all LODs from lod_tris, stage flowering
python tools/build_plant.py <key> --stage seedling
python tools/build_plant.py <key> --stage mature
python tools/build_plant.py <key> --lods 0,1          # subset, for a fast iteration
python tools/build_plant.py <key> --out "C:/tmp/plants"   # scratch output instead of Assets/Plants
```

`--blender` overrides the default `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`
(that file exists on this machine *(verified on disk)* but this page did not run it).

The driver prints `[plant_build] ...` lines from Blender and then a table. **Inspect:** the last
line `budget check: PASS`, and per LOD the measured triangle count against the requested budget.
The gate allows a mesh LOD to exceed its budget by 25% (`TOLERANCE` in `build_plant.py:29`) before
it fails, so PASS is not the same as "on target" - read the numbers.

Build `flowering` at least once for every species: only that run writes the stable
`<key>_manifest.json` aliases that Unity and the budget gate read.

---

## 4. Check what landed

Everything below is written by `python tools/build_plant.py` itself *(code)*:

| Artifact | Path |
| --- | --- |
| Meshes | `Assets/Plants/<key>/<key>_LOD0.fbx`, `_LOD1`, `_LOD2` |
| Billboard | `Assets/Plants/<key>/<key>_Billboard.fbx` + `<key>_Billboard.png` |
| Textures | `Assets/Plants/<key>/textures/*.png` - only if the module bakes them (hibiscus does, telang/pandan use flat colours) |
| Manifest | `Assets/Plants/<key>/<key>_flowering_manifest.json`, plus `_mature_` and `_seedling_` variants |
| Alias | `Assets/Plants/<key>/<key>_manifest.json` - flowering only, for loaders written before stages existed |
| Resources mirror | `Assets/Resources/Plants/<key>_<stage>_manifest.json` (and `<key>_manifest.json` for flowering) |

Non-flowering builds are prefixed with the stage: `seedling_<key>_LOD0.fbx`,
`mature_<key>_LOD0.fbx`. The manifest records the real filename in `lods_list[].file`, so
downstream code must use that, not a hand-built name.

Unity's half of the output is produced later by `GardenBuild.Build()` *(code)*:
`Assets/Generated/<key>_<stage>/*.asset` (mesh copies) and
`Assets/Resources/Plants/<key>/<key>_<stage>_LOD<n>.prefab` / `_Billboard.prefab`.
`Assets/Generated/<key>/` without a stage does not exist.

**Inspect:** the manifest, not the FBX:

```bash
python -c "import json;m=json.load(open('Assets/Plants/<key>/<key>_flowering_manifest.json'));print(m['source_parts'],m['source_tris'],m['bounds_m']);[print(l) for l in m['lods_list']]"
```

Check `kind`, `tris`, `parts`, `materials`, `dropped_below_m` per LOD. `materials` is the draw-call
count after joining - one submesh per distinct material a face actually uses
(`used_material_names`, `plant_build.py:135-147`), not the slot count.

---

## 5. Understand how the three stages reuse one mesh set

`apply_stage()` (`plant_build.py:330-364`) turns the single mature mesh set into every stage:

1. **Scale is baked into vertex data.** It copies `matrix_world`, clears the parent, transforms
   the mesh by `factor @ world`, and sets the object matrix to identity. So the stage scale does
   not depend on the object or parent transform surviving the export.
2. **Flowers are removed twice over.** Objects whose name matches `FLOWER_HINTS` are skipped
   entirely; for the rest, faces whose material name matches are deleted
   (`drop_flower_faces`). Parts that end up with zero polygons are dropped.
3. **Nothing else changes.** A seedling is a scaled-down adult with the flowers cut: correct
   silhouette, not literally juvenile branching (`apply_stage` docstring says so).

The manifest records `stage_scale` and `stage_flowers`; Unity reads both
(`Assets/Scripts/Data/PlantManifest.cs`).

**Command - rebuild only the stages and check their bounds:**

```bash
python tools/build_plant.py <key> --stage seedling --lods 0,1,2,3
python -c "import glob,json;[print(p, json.load(open(p))['bounds_m']['z']) for p in sorted(glob.glob('Assets/Plants/<key>/<key>_*_manifest.json'))]"
```

**Inspect:** the top of `bounds_m.z` tracks the configured scale (hibiscus after the fix:
2.165 / 1.544 / 0.815 m for flowering / mature / seedling; telang 2.08 / 1.56 / 0.832;
pandan 0.851 / 0.664 / 0.383 - `WORKLOG.md`, 2026-12-11 17:53). If seedling and mature share a
height, the scale did not survive - see the parent-transform trap below.

---

## 6. Tune the LOD part floors

`lod_drop_m[n]` is a minimum part size in metres for LOD `n`: before joining, parts whose
world-space AABB diagonal is smaller than the floor are dropped
(`plant_build.py:456-458`, `sizes[ob.name] >= keep_below`). The floor is what makes a far LOD
reachable: collapse decimation alone stalls on a many-shell asset - on the 92-part hibiscus it
floors at ~10.6k triangles, so LOD2 at 2.5k is only possible after dropping the sub-12 cm parts
(stigmas, anthers, filaments). That measurement is in `WORKLOG.md` (2026-12-11 16:54) and in
`tools/species/hibiscus.json`'s `notes`.

Consequences *(code)*:

- The floor is per **part**, not per triangle. If the module joins everything itself, nothing
  can be dropped and the budget will fail.
- The floor also drops pot/soil if they are small; there is no "keep the pot" exception.
- The default floor is `0.0` - a LOD with no `lod_drop_m` entry keeps every part and relies on
  decimation alone.

**Command - measure, then set:**

```bash
python tools/build_plant.py <key> --lods 0,1,2
python -c "import json;m=json.load(open('Assets/Plants/<key>/<key>_flowering_manifest.json'));[print(l['lod'],l['tris'],l['requested_tris'],l['parts'],l['dropped_below_m']) for l in m['lods_list'] if l['kind']=='mesh']"
```

**Inspect:** `parts` must fall between LOD0 and LOD2, and `tris` must be close to
`requested_tris`. If `parts` is flat, the floor is below the smallest part or the module joined
the plant into one object.

---

## 7. Run the budget gate

Two gates, different inputs *(code)*:

```bash
python tools/garden_budget.py            # host pre-flight, exit 1 on FAIL
python tools/garden_budget.py --json     # same numbers, machine-shaped
```

**Inspect:** the table and `budget check: PASS`. It reads `Assets/Plants/<key>/<key>_manifest.json`
- the flowering alias only - and requires `lods["0"]` for every species in `Assets/Garden/layout.json`.
Limits come from `layout.json`: currently 1,500,000 tris and 500 draw calls worst case
(`garden_budget.py:42-43`). Read the numbers off the run - do not copy them from a doc, because
`layout.json` changes; `docs/agents/perf-budget.md` records the measured value and its provenance.

Then the Unity-side gate, which also counts the scene:

```bash
"<Unity.exe>" -batchmode -quit -projectPath "C:\Users\kiifu\Desktop\fyp adam" \
  -executeMethod MalaysianGarden.EditorTools.GardenBudgetCheck.CheckBatch \
  -logFile "C:\tmp\budget.log"
```

**Inspect:** `C:\tmp\budget.log` for the row table and exit 0. The C# entry point is verified
(`Assets/Editor/GardenBudgetCheck.cs`); the Unity executable path is *(assumed)* - this page did
not run Unity. Note the two different budgets in play: `layout.json` gates at 1.5M/500; the
design spec's spawn target is 250k tris / 120 draws. Passing the gate does not mean meeting the
spec target.

---

## 8. Build the Windows player

`Assets/Editor/BuildDesktop.cs` builds `Builds/Windows/Garden.exe`, target
`StandaloneWindows64`, `BuildOptions.CleanBuildCache`. It refuses if
`Assets/Scenes/Garden.unity` is missing.

**Command *(assumed executable path, verified method name)*:**

```bash
"<Unity.exe>" -batchmode -quit -projectPath "C:\Users\kiifu\Desktop\fyp adam" \
  -executeMethod MalaysianGarden.EditorTools.BuildDesktop.BuildBatch \
  -logFile "C:\tmp\build-win.log"
```

**Inspect:** `Builds/Windows/Garden.exe` plus `Builds/Windows/Garden_Data/`, and in the log
`[Build] Succeeded errors=0 size=... MB`. A build that logs `Succeeded` but shows empty beds is a
prefab problem, not a build problem - check that
`Assets/Resources/Plants/<key>/<key>_flowering_LOD0.prefab` exists.

Run the Unity steps in this order *(code)*: `GardenBuild.BuildBatch` imports the new FBX, calls
`PlantPrefabs.RebuildAll()`, prunes stale prefabs and rewrites the scene; then
`GardenBudgetCheck.CheckBatch`; then `BuildDesktop.BuildBatch`. The Android path is a separate
editor script, `Assets/Editor/AndroidBuild.cs` -> `Builds/Android/Garden.apk` (uncommitted when
this page was written); it is not exercised or verified here.

---

## Traps proven in this repo

| Trap | Evidence | Guard |
| --- | --- | --- |
| Stage scaling lost through parent transforms | 70 of 92 hibiscus parts are parented to `Flower_*_GRP` empties; `copy_join()` re-applied the parent matrix, so the seedling stayed 2.135 m. Fixed by baking `factor @ world` into the mesh and unparenting (`plant_build.py:340-348`, `WORKLOG.md` 17:53) | Never scale by setting `object.scale` on a parented part; check `bounds_m.z` per stage |
| Billboard includes roots | The sprite showed the root ball hanging under the plant; `above_ground` now filters `soil`/`root` names (`plant_build.py:411`) | Name underground parts with `soil`/`root`; never use those words for above-ground organs |
| Startup cube in the billboard | Blender's default cube rendered as a 2 m grey slab; `reset_scene()` removes it (`plant_build.py:283-292`, `WORKLOG.md` 17:22) | Do not add cameras/lights/meshes outside `ROOT_GROUP_NAME` |
| Texture duplication | `path_mode="COPY"` wrote a `.fbm` copy of all 30 textures per LOD (63 MB/species); `RELATIVE` writes the path and no copy (20 MB) (`export_fbx`, `WORKLOG.md` 16:54) | Keep textures beside the FBX under `textures/`; export stays relative |
| Collapse decimation floor | The 92-part hibiscus floors at ~10.6k tris, so LOD2 needs part drops, not a lower ratio (`hibiscus.json` notes, `WORKLOG.md` 16:54) | Set `lod_drop_m` from measured part sizes |
| FBX sub-asset prefab renders nothing | A prefab pointing at an FBX sub-asset packs the mesh but draws nothing in a built player; `PlantPrefabs.BakeMeshes` copies meshes into `Assets/Generated` (`PlantPrefabs.cs` docstring, `WORKLOG.md` 17:36) | Let `GardenBuild` rebuild prefabs; never hand-wire the FBX |
| Plants serialised into the scene corrupt the build | level0 grows past ~37 KB and the player refuses to load it (`GardenBuild.cs` docstring) | Plants stay prefabs spawned at runtime |
| Billboard black / wrong size | A billboard needs a real Unlit/Transparent Cutout material asset (`_Cutoff 0.35`), and LODGroup heights are screen-relative, so derive them from `bounds_m` (`WORKLOG.md` 17:36) | Reuse `Assets/Materials/billboard_*.mat`; derive heights |
| Silent config typos | `stage` instead of `stages` is ignored by the builder; `notes` and `key` are read by nobody | `python tools/validate_species.py` warns on unknown keys |
| Stale flowering alias | Only a `flowering` build refreshes `<key>_manifest.json`; `garden_budget.py` and `PlantLibrary` read that alias | Always rebuild `flowering`, not just `seedling` |

## What is verified vs assumed

- **Verified by code reading and by files on disk:** every path and filename above; the CLI
  flags; the manifest schema; stage scale/flower logic; LOD floor semantics; the Unity editor
  entry points; the budget limits and today's gate output; that the three species, their
  modules, 36 prefabs and `Assets/Generated/<key>_<stage>/` exist.
- **Assumed, not executed here:** the Unity executable path for batch mode; that a fresh build
  reproduces the current FBX numbers exactly; Android/APK behaviour; phone frame times. The
  pipeline's own numbers were measured by earlier runs recorded in `WORKLOG.md`, not re-measured
  while writing this page (Blender and Unity are single-owner in this repo).
- **Out of scope:** the Maya material pass (`hibiscus_maya_import.py`) is still a manual step;
  nothing in `build_plant.py` reproduces MA/USDC output.
