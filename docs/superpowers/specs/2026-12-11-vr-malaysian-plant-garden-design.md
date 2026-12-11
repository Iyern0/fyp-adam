# VR Malaysian Plant Garden — Design Spec

- **Date:** 2026-12-11
- **Status:** Approved design, ready for planning
- **Author:** Adam (FYP), with agent assistance
- **Target:** Android phone inside a Cardboard-style viewer (3DoF, viewer button only)

## 1. Problem

Malaysian garden plants are hard to show at scale in a classroom: a herbarium sheet shows one flattened leaf, a video shows one camera path, and a real garden needs a field trip. The FYP asks whether a small, hand-built VR garden — modelled from real botanical structure, not bought as generic foliage — can teach plant recognition better than those alternatives, while staying inside the performance budget of an ordinary Android phone.

## 2. Goals

1. A visitor teleports around a 30×30 m walled Malaysian garden at 60 FPS on a mid-range Android phone.
2. Three plants are **built from botanical structure** in Maya — not kitbashed — each with a documented LOD chain.
3. Looking at a plant for 1.2 s brings up its Malay name, English name, family, one use and one fact.
4. The build is **provably** inside budget: a gate script prints PASS/FAIL for triangles, draw calls and frame time.
5. The pipeline is reusable: adding a fourth species is one config file plus a run of `build_plant.py`.

## 3. Non-goals

- No hand tracking, no 6DoF, no controllers. The target hardware has none.
- No multiplayer, no accounts, no network at runtime. The APK runs offline.
- No Quest/PC-VR build in this scope. The pipeline is kept engine-portable, the build is not.
- No procedurally generated *world* — the garden is authored by hand.
- No Malay voice narration in core scope (stretch only).

## 4. Constraints (verified, not assumed)

| Constraint | Value | Source |
| --- | --- | --- |
| Engine | Unity **6000.0.58f2+** (quickstart floor 6000.0.23f1) | Cardboard XR plugin README + Google quickstart |
| Package | `https://github.com/googlevr/cardboard-xr-plugin.git` via Package Manager → Add package from Git URL | quickstart |
| Min / target API | 26 (Android 8.0) / 35+ | quickstart |
| Scripting | IL2CPP, ARM64 (+ARMv7 optional) | quickstart |
| Input | Active Input Handling = **Input System (New)** | quickstart |
| Orientation | Landscape Left (or Right); Optimised Frame Pacing **off** | quickstart |
| Graphics API | OpenGLES3 or Vulkan (ES2 dropped from Unity 2023.1) | quickstart |
| Gradle | custom `mainTemplate.gradle` + `gradleTemplate.properties` with `androidx.appcompat:1.6.1`, `play-services-vision:20.1.3`, `material:1.12.0`, `protobuf-javalite:3.19.4`, `android.enableJetifier=true`, `android.useAndroidX=true` | quickstart |
| XR loader | XR Plug-in Management → **Cardboard XR Plugin** | quickstart |
| Interaction primitives | motion tracking, stereoscopic rendering, viewer button; `CardboardReticlePointer` with interaction layer mask ships in the sample | plugin README + quickstart |
| Recenter | hold viewer trigger ≥3 s → `Recenter()` | quickstart |
| Reference budget (Quest 3, for scale) | 72 FPS min, 1.3–1.8 M tris/frame, 200–1000 draw calls, forward only — no Nanite, no Lumen | Meta Quest performance docs |

The phone is well below a Quest 3, so this project sets **its own, lower** budget (Section 5.7) instead of borrowing those numbers.

**Vegetation evidence.** The 2025 peer-reviewed comparison of vegetation rendering on Quest 2/3 (Unreal 5.3, SpeedTree, HISM) found high-poly vegetation unusable, LOD restoration of 72 FPS only beyond 10–40 m, and billboards best but immersion-breaking at close range; the authors recommend a **hybrid: full mesh near, LOD/billboard far**. That hybrid is the whole of Section 5.4.

## 5. Design

### 5.1 World

- 30×30 m walled garden: laterite path cross, three hero beds at three corners, a small pond at the fourth.
- Palm/banana and shrub mass closes the horizon; distance fog hides the wall so the space reads as open.
- 1 unit = 1 m, eye height 1.6 m, spawn at the path junction facing the hibiscus bed.
- Free teleport: no corridor, no invisible rails. Beds are landmarks.

### 5.2 Cast — three hero species

| Species | Malay name | Why it is in the set | Modelling notes |
| --- | --- | --- | --- |
| *Hibiscus rosa-sinensis* | Bunga Raya | National flower; model already built and exported | 5 petals, long staminal column, glossy serrated leaves. Existing MA/FBX/USDC is the baseline for the LOD chain |
| *Clitoria ternatea* | Bunga Telang | Deep blue, instantly recognisable, completely different silhouette (climber) | Twining vine on a trellis: stem spline + leaf pinnates + bilateral flowers with white/yellow throat. Needs alpha-clip leaves, no transparency sorting |
| *Pandanus amaryllifolius* | Pandan | Architectural spiky rosette; edible, culturally loaded | Sword leaves with spiny margins, spiral phyllotaxis, low branching. Cheapest of the three to model, strongest silhouette |

Each bed holds 3–5 specimens at different growth stages (seedling / mature / flowering) so the same mesh set reads as a population.

### 5.3 Filler

Instanced grass clumps, ferns (*Nephrolepis*), low ground cover, shrub masses, and the palm/banana backdrop — all from free CC0 packs, recoloured to the garden palette, each with 2 LODs. Filler is what makes free-roam affordable; it is never hand-modelled.

### 5.4 Pipeline (Maya → Unity)

```
species config (JSON)
   └─> tools/build_plant.py
         ├─ generate / import in Maya 2027 (mayapy)
         ├─ decimate to LOD1, LOD2; billboard card from LOD0 render
         ├─ UV + 1024 atlas (albedo + normal)
         └─> out/<species>/LOD0.fbx, LOD1.fbx, LOD2.fbx, billboard.fbx, manifest.json
```

- **LODs:** LOD0 ~15k tris (arm's length), LOD1 ~5k (2–6 m), LOD2 ~1.5k (6–15 m), billboard 15 m+.
- **Export rules:** 1 unit = 1 m, Y-up, no animation, no scale applied twice, pivot at soil level.
- **Shading:** URP Lit for hero, custom two-sided alpha-clip foliage shader for leaves; no translucency, no SSS, no clear-coat anywhere.
- **Textures:** one 1024 atlas per plant, alpha clip; mipmaps on, streaming off (small enough).
- **Unity side:** URP forward; baked lightmaps plus one realtime directional for hero shadows; distance fog; GPU instancing on filler; static batching on walls and path.
- **Manifest** carries `tris[0..2]`, atlas paths, anchor height, and the botanical metadata the info card needs — so content and code never drift.
- **Nothing shipped from `maya_export/`.** The 143 MB of `.ma`/`.fbx`/`.usdc` in this repo is source material; the APK carries only the exported LOD FBX and 1024 atlases, with ETC2/ASTC compression. That is why the APK budget is 150 MB while the source tree is larger.

### 5.5 Unity project setup (exact, from the quickstart)

1. New 3D project, Unity 6000.0.58f2+.
2. Package Manager → + → Add package from git URL → `https://github.com/googlevr/cardboard-xr-plugin.git`.
3. Import the **Hello Cardboard** sample; copy its player rig (`Player > Camera > CardboardReticlePointer`) rather than building a rig from scratch.
4. Player settings: Landscape Left, Optimised Frame Pacing off, IL2CPP, ARM64, min API 26, target API 35, Input System (New), OpenGLES3.
5. Publishing settings: custom Gradle templates with the four dependencies and the two `androidx` properties.
6. XR Plug-in Management → Cardboard XR Plugin, both for the Android tab.
7. Scan the viewer's QR code once at first run so lens distortion matches the physical viewer.

### 5.6 Interaction

- **Reticle:** small dot always visible; grows and shows a ring when over an interactable.
- **Dwell:** 1.2 s on target selects. Viewer button also confirms.
- **Recenter:** 3 s hold on the viewer button.
- **Teleport:** look down to reveal ground markers; dwell 1.2 s → 0.15 s fade → reappear at the marker. 3–4 m steps.
- **Comfort:** no smooth locomotion, no head bob, no acceleration anywhere. Snap teleport only — this is the main nausea defence at 3DoF.
- **Info card:** world-anchored panel per plant — Malay name, English name, family, one use, one fact. Dismiss by looking away and back, or button.
- **FYP evidence in world:** a plaque citing the vegetation-rendering study, and a "how it was built" panel showing the pipeline diagram. This is what turns a pretty scene into a markable project.

### 5.7 Budget and build gate

| Metric | Target | Fails if |
| --- | --- | --- |
| Triangles on screen at spawn | ≤ 250k | > 300k |
| Draw calls at spawn | ≤ 120 | > 150 |
| Frame time on target phone | ≤ 16.6 ms | > 20 ms sustained |
| APK size | ≤ 150 MB | > 200 MB |
| Thermal: 10-minute soak | no throttle below 50 FPS | drops below 40 FPS |

`Assets/Editor/BudgetGate.cs` walks the spawn point plus three fixed probe points, counts renderers, and prints `PASS`/`FAIL` per row. A number, not a feeling.

## 6. Risks

| Risk | Mitigation |
| --- | --- |
| No viewer owned yet | Build and test the APK now; run it on the phone held in hand (mono view still proves rendering, input and performance). Buy the viewer only before the demo |
| Cheap viewer lens mismatch / IPD | Use the SDK's QR-code scan; keep the reticle size and text scale generous so misalignment does not hide targets |
| Phone thermal throttling in a 10-minute demo | 10-minute soak test is an acceptance criterion, not an afterthought; low-poly filler and baked lighting are the headroom |
| Android toolchain friction on Windows (JDK/NDK/SDK, Gradle templates) | M0 is a "Hello Cardboard on device" milestone — nothing else starts until that APK runs |
| Maya FBX axis/scale drift into Unity | Export rules are fixed in Section 5.4 and asserted in the manifest; the gate checks bounding-box height against expected plant height |
| Scope creep back toward free-roam jungle | Filler budget and the three-species cap are in this spec; a fourth plant needs a spec change |

## 7. Milestones

| # | Milestone | Done when | Est. |
| --- | --- | --- | --- |
| M0 | Toolchain alive | Hello Cardboard APK installs and runs on the phone | 2–3 days |
| M1 | Pipeline proven on hibiscus | `build_plant.py` emits 4 LODs + manifest; hibiscus loads in Unity at correct scale | 1 week |
| M2 | World blockout | 30×30 garden, teleport, filler instanced, gate prints PASS | 1 week |
| M3 | Bunga Telang + Pandan | Both through the same 4-LOD pipeline, in their beds | 2–3 weeks |
| M4 | Interaction layer | Reticle, dwell, info cards, recenter, teleport polish | 1 week |
| M5 | Hardening + demo | Soak test, gate PASS on device, demo script, report figures | 1 week |

Total: **6–8 weeks** at a steady pace, which is the "as fast as we can" plan with a real buffer.

## 8. Acceptance criteria

1. APK installs and launches on the target Android phone without a PC.
2. At all four probe points the gate prints `PASS` on triangles, draw calls and frame time.
3. All three species have LOD0/1/2 + billboard, and the manifest matches the FBX tri counts.
4. Gaze-dwell selects a plant and shows the correct card in under 1.5 s.
5. Teleport moves the player without any smooth motion.
6. 3 s hold recentres the view to forward.
7. 10-minute soak stays above 50 FPS.
8. The report can cite the gate output and the pipeline diagram as evidence.

## 9. Open questions

1. ~~Which Android phone?~~ **Answered 2026-12-11:** a mid-range phone from the last two years. The Section 5.7 budget stands as written — reopen it only if the actual model turns out weaker than a Snapdragon 7-series class GPU.
2. **Which viewer?** Some cheap viewers have fixed IPD and no button; the QR scan covers optics, not a missing button — the fallback is dwell-only.
3. **Hard deadline?** The plan assumes 6–8 weeks; if it is shorter, M3 drops to two species.
4. **Malay audio narration** — wanted or not? Currently stretch.
5. **Does the FYP need a laptop/desktop fallback build** for examiners who will not wear a viewer?

## 10. References

- Google Cardboard XR Plugin for Unity — https://github.com/googlevr/cardboard-xr-plugin (README: Unity 6000.0.58f2+)
- Google Cardboard Unity quickstart — https://developers.google.com/cardboard/develop/unity/quickstart (build settings, Gradle, XR loader)
- Meta Quest performance guidance (72 FPS floor, triangle and draw-call budgets, forward-only shading)
- Ozoliņa & Cīrulis (2025), vegetation rendering comparison on Quest 2/3 in Unreal 5.3 — LOD/billboard hybrid recommendation

> ⚠️ The Meta performance page and the 2025 vegetation study were read during design research but their exact URLs were not recorded. **Capture both in the literature review with DOI/URL before they appear in the report** — do not cite them from this spec alone.
