# In-world FYP evidence panels

`Assets/Scripts/Runtime/EvidencePanels.cs` builds three kinds of in-world board at runtime, so
the scene needs no wiring and the garden builder can rebuild it freely. This doc records what it
places, what it measures, and what it deliberately does not do.

## How it starts

```csharp
[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
static void BuildAfterSceneLoad()
{
    if (FindFirstObjectByType<EvidencePanels>() != null) return;
    new GameObject("EvidencePanels").AddComponent<EvidencePanels>();
}
```

The component carries `[DefaultExecutionOrder(10000)]`, so its `Start` runs after
`GardenSpawner.Start` and the plants already exist when costs are measured. If the scene ever
spawns later, one coroutine retry rebuilds the bed panels on the next frame.

## What is placed

| Board | Where | Content |
| --- | --- | --- |
| Title | `(0, 1.5, -6)`, path side of the entrance | Project title, "FYP — Malaysian plant VR garden", the three species with Malay + scientific names |
| Per bed | Beside `LabelPost_<bed id>` | LOD0 triangles, draw calls, plant count, stage counts, species use and fact |
| Method | `(2.55, 1.5, -6)` | One paragraph on the Blender → Maya → FBX → Unity build, the budget gate line |

Placement is computed, never guessed:

- Bed panel `z` is the label post's `z`; `x` is
  `post.x + LabelBoardWidth/2 + panelWidth/2 + 0.12` (`LabelBoardWidth = 1.5`, the name board's
  quad width). The panel therefore sits immediately right of the board with a 12 cm gap and
  cannot overlap it.
- The post is found by name (`LabelPost_<id>`); when a scene has no post the fallback repeats
  `GardenBuild.CreateLabelPost`'s own formula (bed centre minus half the bed size, plus the same
  offsets).
- Boards are `Quaternion.identity`; the quad and `TextMesh` both read from the path side.
- Width is capped at `1.15 m`; `Panel.Layout` measures both `TextMesh` renderers while the panel
  is active, scales the text down if it exceeds the cap, then scales the background quad to the
  measured text. No panel exceeds 1.2 m.
- Glyph sizes follow `PlantInfoCard`'s angular size: its head-locked card is read at 1.10 m with
  0.024 / 0.017 m glyphs. These world boards are read at 1.5 m with 0.040 / 0.024 m (title and
  method) and 0.030 / 0.022 m (bed), so they are the same apparent size or slightly larger.

## What is measured (not hard-coded)

`MeasureBed` gathers runtime `PlantIdentity` transforms inside the bed rectangle (bed size / 2
plus 0.5 m slack) and counts the `LOD0` subtree only:

- triangles = `sum(mesh.GetIndexCount(subMesh)) / 3` over every `MeshFilter` with a
  `MeshRenderer`
- draw calls = `sum(max(1, mesh.subMeshCount))`, matching how `GardenBudgetCheck` counts
  `mesh.subMeshCount` per renderer (one renderer can cost several draws)
- plants = number of plant roots found, falling back to the layout's planned count
- stages = counts per `seedling` / `mature` / `flowering` from `Resources/Garden/layout.json`

`Mesh.GetIndexCount` does not need Read/Write enabled, so this works on imported meshes.
If no plant geometry is found the panel still shows planned counts and logs a warning; the numbers
are never invented.

## Content lives in data

`Assets/Resources/Garden/evidence.json` holds every string:

- `project_title`, `subtitle`, `method_heading`, `method_paragraph`, `budget_line`
- `species[]`: `id`, `malay`, `scientific`, `common`, `use`, `fact`

The panel text comes from `Resources.Load<TextAsset>("Garden/evidence")` via `JsonUtility`.
Edit the JSON to change wording; no code change is needed. Species facts are reused from the
existing manifests and `PlantLibrary`; no new botanical claims were added.

JSON keys read by the script (checked by grep): `project_title`, `subtitle`, `method_heading`,
`method_paragraph`, `budget_line`, `species`, and per species `id`, `malay`, `scientific`,
`common`, `use`, `fact`.

## Rebuilding

Use the component's context menu **Rebuild evidence panels** in the editor, or call `Rebuild()`.
Nothing else needs setting up.

## Not built

- A citation panel. The issue body asks for a resolvable reference, but
  `docs/superpowers/specs/2026-12-11-vr-malaysian-plant-garden-design.md:171-173` names
  Ozoliņa & Cīrulis (2025) while stating its URLs/DOI were never recorded. A board pointing at a
  reference nobody can resolve would fail the marker, so the method panel states the build method
  and budget instead.
- Gaze-dwell panel selection. `PlantInfoCard` owns the gaze raycast and is outside this change's
  file scope.

## Verified without Unity

- `python -c "import json;json.load(open(r'Assets/Resources/Garden/evidence.json'))"` parses.
- Every string key the script reads exists in the JSON: checked by regex over `_document.<key>`
  and `species[i].<key>` against the JSON keys, with no missing keys.
- Unity imported the asset (`evidence.json.meta` uses `TextScriptImporter`) and compiled the
  script into `Library/ScriptAssemblies/Assembly-CSharp.dll`; the assembly contains
  `EvidencePanels` and the final warning string `no LOD0 geometry found for bed`, so the last
  edit compiled cleanly.
- Not verified without a headset: exact on-device legibility, and whether a panel ever clips the
  label post (the placement math says 12 cm clearance, but only the scene shows it).

