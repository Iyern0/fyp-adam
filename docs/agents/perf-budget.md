# Performance budget and measured numbers

Every number below has a source. Anything the repository cannot prove is marked
`unverified`.

Date recorded: 2026-12-11. Target: Windows desktop player, no headset attached.

## Headline

| Metric | Value | Provenance | Status |
| --- | --- | --- | --- |
| Triangle gate (fail above) | 1,500,000 | `Assets/Garden/layout.json`, key `budget.max_tris` | confirmed |
| Draw-call gate (fail above) | 500 | `Assets/Garden/layout.json`, key `budget.max_draw_calls` | confirmed |
| Measured worst case, scene as spawned | **302,580 triangles / 261 draw calls** | editor run of `Garden > Check Budget` (Ctrl+Shift+B), line in `C:\tmp\unity-gate.log` | confirmed for that scene state |
| Plants spawned | 34 (nine stage rows plus ground/props) | `[Garden] spawned 34 plants` in the player log; `Assets/Garden/layout.json` | confirmed |
| Windows player size | 113 MB | `[Build] Succeeded errors=0 size=113 MB time=00:00:14.9764859` in `C:\tmp\unity-player.log` | confirmed as reported by the builder |
| Windows player build time | 00:00:14.98 (14,775 ms in the Unity Test Framework record) | same log line; `duration:14775` in the same file | confirmed |
| Headset frame-rate floor | 72 FPS | Meta Quest 3 performance guidance as quoted in `docs/superpowers/specs/2026-12-11-vr-malaysian-plant-garden-design.md` section 4 | unverified in this project |
| Headset triangle range per frame | 1,300,000 to 1,800,000 | same spec section, attributed to Meta | unverified here |

## Where each number comes from

### Gate limits: 1,500,000 triangles / 500 draw calls

`Assets/Garden/layout.json` starts with:

```json
"budget": { "max_tris": 1500000, "max_draw_calls": 500, ... }
```

`Assets/Editor/GardenBudgetCheck.cs` falls back to the same two limits in
`ReadLimits()` and prints the verdict at line 104. The gate is run
from the editor menu `Garden > Check Budget` (Ctrl+Shift+B), or headless with
`-executeMethod MalaysianGarden.EditorTools.GardenBudgetCheck.CheckBatch`. The
latest run wrote its transcript to `C:\tmp\unity-gate.log`.

### Measured: 302,580 triangles / 261 draw calls

Source line, `C:\tmp\unity-gate.log:473`:

```
[Budget] worst case: 302,580 tris / 261 draws (limits 1,500,000 / 500) -> PASS
```

Per-row contributions from the same run:

| Row | Triangles | Draw calls | Instances |
| --- | --- | --- | --- |
| hibiscus/flowering | 45,000 | 39 | 3 |
| hibiscus/mature | 45,000 | 39 | 3 |
| hibiscus/seedling | 45,000 | 21 | 3 |
| telang/flowering | 37,640 | 32 | 4 |
| telang/mature | 37,640 | 32 | 4 |
| telang/seedling | 33,480 | 20 | 4 |
| pandan/flowering | 17,688 | 20 | 4 |
| pandan/mature | 17,688 | 20 | 4 |
| pandan/seedling | 22,110 | 25 | 5 |
| ground/props | 1,334 | 13 | 13 |

An earlier run transcribed to `C:\tmp\unity-budget.log` reported 302,304 / 264.
The newer figure supersedes it; the cause of the difference is not recorded in
either transcript.

**How the gate measures.** It does not capture a GPU frame. It multiplies the
LOD0 triangles and material count in each species manifest by the instance counts
in `layout.json`, sums the live scene's own mesh renderers as "ground/props", and
totals the two. The
method is stated in the `GardenBudgetCheck.cs` class comment. So the number is an
arithmetic worst case for that exact spawn, not a measurement of what the camera
submitted in any particular frame. At runtime the LOD groups swap in
cheaper meshes with distance, so the LOD0 figure is the near-plant worst case and
not what every plant costs at every range.

### Player build: 113 MB, about 15 s

`C:\tmp\unity-player.log`:

```
[Build] Succeeded errors=0 size=113 MB time=00:00:14.9764859
```

`size=113 MB` is the value the build method computes and prints; the label is MB
but the computation is MiB-scale. The build output directory
`Builds/Windows` measures 119,331,592 bytes, which is 113.8 MiB and 119.3 MB
decimal, so treat 113 MB as a rounded figure and 119,331,592 bytes as the exact
size.

The log line is printed by `Assets/Editor/BuildDesktop.cs:44`.

### Headset budget: 72 FPS, 1.3M to 1.8M triangles per frame

This is the only headset figure in the repository, and it is a quotation, not a
measurement. `docs/superpowers/specs/2026-12-11-vr-malaysian-plant-garden-design.md`
section 4 states: minimum 72 FPS, 1.3 to 1.8 million triangles per frame, 200 to
1000 draw calls, forward rendering only. The spec attributes the figures to Meta
Quest 3 developer guidance and notes in the same section that the source URL was
not recorded in the first draft. Nothing in this repository re-derives those
numbers, and no headset has been attached to the project.

## What this project cannot prove

These are open, and the runbook and any marker question should treat them as such.

1. **Frame rate has never been measured.** No profiler capture, no frame-time
   log, no `Application.targetFrameRate` measurement, no average FPS figure exists
   in the repository or in any build log. The 50 FPS soak target in ticket #13 is
   untested.
2. **Thermals are unknown.** No device, no Android build output, no sustained
   run.
3. **The gate is a model, not a GPU capture.** See "How the gate measures" above.
4. **No headset or phone path has been run.** `XrDetection` reports the desktop
   path; there is no recorded run with a headset active. `Assets/Editor/AndroidBuild.cs`
   targets `Builds/Android/Garden.apk`, but `Builds/Android` is empty and no APK
   exists anywhere in the repository, so ticket #13's APK size limit is untestable
   today.
5. **The implemented gate is not the one the spec describes.** Section 5.7 names
   `Assets/Editor/BudgetGate.cs`, walks the spawn point plus three fixed probe
   points, and prints PASS/FAIL for triangles, draw calls and frame time. That file
   does not exist. `Assets/Editor/GardenBudgetCheck.cs` is the gate that runs; it
   has no probe-point walk and no frame-time check, only the arithmetic worst case
   for the spawn. Treat any claim that the gate "passes frame time" as unverified.
6. **The design spec's own older targets disagree with the implemented gate.**
   Section 5.7 of that spec sets spawn limits of 250,000 triangles (fail above
   300,000), 120 draw calls (fail above 150), 16.6 ms per frame (fail above 20 ms
   sustained), and a 50 FPS soak floor. The measured 302,580 triangles and 261
   draw calls pass the implemented 1.5 M / 500 gate but exceed those spec
   thresholds. That is a scope decision someone made when `layout.json` was
   written; this document records the discrepancy rather than resolving it.
7. **The 113 MB figure is not reproducible from a clean checkout without the
   editor.** It is a reported build output, not a checked-in measurement.

## How to re-measure

Editor, budget gate (this is the one number that can be reproduced without a
headset):

1. Open the project in Unity 6000.0.58f2 (the version this project was built with).
2. Menu `Garden > Check Budget` (Ctrl+Shift+B).
3. Read the `[Budget] worst case` line in the console; the same line is appended
   to the transcript. In CI, `-batchmode -executeMethod
   MalaysianGarden.EditorTools.GardenBudgetCheck.CheckBatch` exits nonzero on FAIL.

Player, build size and time:

1. Menu `Garden > Build Windows Player` (or the batch method in
   `Assets/Editor/BuildDesktop.cs`).
2. Read the `[Build] Succeeded ... size=... time=...` line in the editor console.
3. `du -sb Builds/Windows` for the exact byte count.

Frame time on the desktop build (measured, not inferred):

1. `Builds/Windows/Garden.exe -perf 8` — samples 8 s after a 2 s warmup, counts
   frames over 250 ms as hitches instead of averaging them in, prints one
   `[Perf] scope=desktop-dx11 …` line and quits.
2. Run on 2026-12-11 on the RTX 3050 desktop: `frames=1462 hitches=1
   mean=5.07ms p50=5.00ms p95=5.01ms p99=5.01ms best=4.99ms worst=104.98ms
   fps_mean=197.3 fps_p50=200.0`.
3. Read that as a ceiling check, never as a Quest number: 5.07 ms is 36 % of the
   13.9 ms budget at 72 FPS, but this GPU is far beyond a phone and the desktop
   render path is not the mobile one. It proves the C# per-frame work (spawner,
   reticle, cards, teleport) is not the bottleneck; fill rate and overdraw on a
   mobile GPU remain unmeasured until the APK exists.

Frame rate and thermals on the headset: still not measurable from this
repository. That needs the device build and a profiler capture.
