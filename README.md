# Malaysian Plant Garden — VR exhibition

A walk-through VR exhibition of three Malaysian plants — **Bunga Raya** (*Hibiscus rosa-sinensis*),
**Bunga Telang** (*Clitoria ternatea*) and **Pandan** (*Pandanus amaryllifolius*) — modelled
procedurally, built in Unity, and demoed on a Cardboard phone viewer.

Status: **both builds exist — the Windows desktop build is verified, and `Builds/Android/Garden.apk`
builds cleanly.** What is still unverified is the APK *running on a phone in the viewer*; see
[Build the APK](#build-the-apk).

## Run the demo

```
Builds\Windows\Garden.exe
```

Moves with WASD, looks with the mouse, **Esc** quits, and the nine-check self test is
`Builds\Windows\Garden.exe -selftest` (prints `[SelfTest] result PASS 9 passed, 0 failed`).
The 10-minute demo script — what to say, what to press, what a marker will ask — is
[`docs/runbook-demo.md`](docs/runbook-demo.md).

## How it is put together

| Layer | Where | What it does |
|---|---|---|
| Plant pipeline | `tools/build_plant.py`, `tools/blender/plant_build.py` | Builds a species in Blender headless: four LODs, a ground-plan billboard, a manifest |
| Species | `tools/species/{hibiscus,telang,pandan}.json` | Reception colour, leaf and flower geometry, three life stages |
| Contract check | `tools/check_plant.py` | Fails a build that breaks the manifest, LOD ordering or PBR rules |
| Unity import | `Assets/Editor/GardenBuild.cs` | Regenerates the garden scene from `Assets/Garden/layout.json` |
| Runtime | `Assets/Scripts/Runtime/` | Spawns plants from prefabs, gaze-dwell teleport, info cards, evidence panels |
| Budget gate | `tools/check_garden_budget.py` | Sums the visible set: **302,304 triangles, 264 draw calls** on desktop |

The garden is deliberately data-driven: adding a fourth plant is one species JSON plus one
`build_plant.py --species` run — see [`docs/agents/species-authoring.md`](docs/agents/species-authoring.md).

## Rebuild

```
python tools/build_plant.py --species hibiscus --stage flowering
Unity.exe -batchmode -quit -projectPath . -executeMethod MalaysianGarden.EditorTools.GardenBuild.BuildBatch
Unity.exe -batchmode -quit -projectPath . -executeMethod MalaysianGarden.EditorTools.BuildDesktop.BuildBatch
python tools/soak.py --runs 5 --minutes 0.3
```

Scene edits only reach the player if `GardenBuild.BuildBatch` runs **before**
`BuildDesktop.BuildBatch` — the player build does not regenerate the scene.

![The garden entrance: title board, method board, three beds with name boards and cost cards](docs/images/garden-entrance.png)

## Build the APK

One prerequisite cannot be automated: **the editor needs a licence.**

1. Unity Hub → **Preferences → Licenses → Add → Get a free personal licence** → sign in.
2. Then in the editor: **Garden ▸ Build Android APK** → `Builds/Android/garden.apk`.
3. `adb install -r Builds/Android/garden.apk`, drop the phone in the Cardboard viewer.

Without the licence the build stops in 0.3 s with
`entitlement com.unity.editor.platforms.android is denied`; the evidence is
`%LOCALAPPDATA%\Unity\Unity.Entitlements.Audit.log`. Unity 6 no longer writes a `.alf` activation
file in batch mode, so the Hub sign-in is the route.

## Evidence and logs

- `WORKLOG.md` — every run, with its numbers (append-only).
- [`docs/perf-budget.md`](docs/perf-budget.md) — measured frame times and the 72 fps budget.
- `docs/agents/evidence-panels.md` — what the in-world panels claim and where each number comes from.
- Issues live in GitHub (`gh issue list`), one per ticket of work.
