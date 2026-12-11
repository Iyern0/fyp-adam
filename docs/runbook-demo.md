# Demo runbook: 10 minutes, one marker

Audience: one marker, one laptop or desktop screen. Everything below is what
this build actually does; section 3 is read from the scripts, not from memory.

## 1. Before the demo (do this 5 minutes early, not in the 10)

1. Confirm the player exists: `Builds\Windows\Garden.exe`, about 113 MB with its
   `Garden_Data` folder. Nothing else is needed; there is no installer.
2. Double-click it once empty-handed to check it reaches the garden. The window
   opens fullscreen at 1920x1080 (the project's default resolution; the build is
   not resizable and has no resolution menu). If the demo display cannot show
   1920x1080, find that out now, not at minute 0.
3. Press Esc to quit that check. Esc is the only in-app quit; there is no menu.
4. Run the automated check once: `Builds\Windows\Garden.exe -selftest`. It runs
   nine checks, prints each result, then closes the window by itself. The last
   line you want is `[SelfTest] result PASS 9 passed, 0 failed`.
5. Close every other copy of the player and do not start a second Unity editor.
   Two players fight over the same `Player.log` and the soak tooling reads it.
6. Decide where the stills are: `C:\tmp` (fallback material, section 5).

Player log, if you need to read one:

```
C:\Users\kiifu\AppData\LocalLow\DefaultCompany\fyp adam\Player.log
```

That is where the 18:02 build writes. The project's company/product are now
`Iyern0` / `Malaysian Plant Garden`, so the next rebuild will write to
`...\LocalLow\Iyern0\Malaysian Plant Garden\Player.log` instead. Check both.

## 2. Starting the app

| What | Command |
| --- | --- |
| Normal demo | `Builds\Windows\Garden.exe` |
| Automated check, 9 assertions, exits nonzero on failure | `Builds\Windows\Garden.exe -selftest` |
| One screenshot then quit | `Builds\Windows\Garden.exe -shot "%USERPROFILE%\Desktop\garden-shot.png" -shot-delay 2 -quit-after 3` |
| Soak the check N times (the lead runs this, not the demo) | `python tools\soak.py --runs 3` |

Quit the player with Esc. There is no pause, no menu, no settings screen.

## 3. Controls the build actually implements

Read from `DesktopRigSimulator.cs`, `GazeTeleport.cs`, `ComfortTurn.cs`,
`ViewerButton.cs`, `PlantInfoCard.cs` in `Assets/Scripts/Runtime/`.

| Action | Input | What actually happens |
| --- | --- | --- |
| Look around | move the mouse | Head yaw and pitch at 2.4x the mouse axis. The Input Manager's Mouse X/Y axis sensitivity is 0.1, so about 0.24 degrees per pixel of movement. Pitch is clamped to plus or minus 80 degrees. There is no sensitivity slider. |
| Walk | W A S D | 1.9 m per second, relative to where you look. |
| Run | hold Left Shift while walking | 3.6 m per second. |
| Snap turn | Left or Right arrow key | 30 degrees per press, 0.18 s cooldown between presses. The turn pivots around your own head, not the rig origin, so your viewpoint does not slide. |
| Confirm what you look at | Space or left mouse, press and release in under 3 s | If a plant is under the reticle, its info card opens. If a landing ring or the ground is under it, you teleport there instantly. |
| Recentre | hold Space or left mouse for 3 s | Move to the nearest bed's stand point, face that bed, level the view. The card closes. |
| Gaze teleport | look at a white landing ring for 1.1 s | Teleports to that ring with no button. The whole 60x60 m ground plane and each bed's soil are also teleport targets, so a long look at bare ground or dirt moves you there. |
| Info card, automatic | look at a plant for 0.9 s, within 14 m | Card opens at 1.45 m height, facing you. It closes if you look away (dot product under 0.25) or if the card is more than 7 m away. |
| Quit | Esc | Application quits immediately. |

Notes that matter for the demo:

- There is no collision. You can walk through plants and beds.
- Because the ground is a teleport target, do not park the reticle on the dirt while
  you talk; 1.1 s later you will be standing somewhere else.
- Teleport keeps your current yaw and eye height; it does not reset the view.
- The reticle is a dot plus a ring. The ring pulses only when a plant is under it,
  so "the ring is pulsing" means "this is a plant, not scenery".

## 4. The 6-step script

Total 10:00. Steps 2 to 5 are the content; step 6 is the close. You start at the
spawn point at (0, -4) facing the three beds: hibiscus left, telang centre,
pandan right. Each bed has three rows, and the row nearest you is the youngest.

| Time | Step | What you do | What it shows |
| --- | --- | --- | --- |
| 0:00-0:45 | 1. Orient | Stand still, sweep the mouse left to right across the three beds. Name them: Bunga Raya on the left, Bunga Telang in the middle, Pandan Wangi on the right, and note that each board also prints `3 stages: seedling / mature / flowering`. Pull back the view slightly so all three signboards are in frame. | The garden as a whole, three species in three beds, no hunting for content. |
| 0:45-2:15 | 2. Hibiscus | Press Left arrow twice to face the hibiscus, look down at the white landing ring in front of the bed, and hold your gaze for a second to teleport. Then walk forward slowly and look at the three rows in order: nearest seedling, middle mature, back row flowering. | All three growth stages of species one, in one continuous look. Say the heights: 0.82 m, 1.54 m, 2.17 m. |
| 2:15-3:15 | 3. The card | Look at a flowering hibiscus and hold still for one second. The card opens: Bunga Raya, Malay paragraph, English paragraph, `Hibiscus rosa-sinensis` in italics. Read the English line aloud. Look away until the card closes, then look back to reopen it. | The one information card. It proves text is legible at demo distance and that the card is anchored to the plant. |
| 3:15-4:45 | 4. Telang | Snap-turn right to the centre bed, teleport to its ring, repeat the three-row sweep. Point out the bamboo tripod and pot: this species is a climber, the others are shrubs. | Species two at all three stages, plus a visibly different growth habit. |
| 4:45-6:15 | 5. Pandan | Snap-turn right to the pandan bed, teleport, sweep the three rows. Because pandan is short, the stage difference is scale, not height: 0.38 m, 0.66 m, 0.85 m. Then turn around and look back at all three beds from the same spot. | Species three at all three stages, and the only wide shot that contains all nine rows at once. |
| 6:15-7:45 | 6. Numbers and check | Say the three budget sentences from section 6 while the garden is on screen, then run `Builds\Windows\Garden.exe -selftest` and point at `result PASS 9 passed, 0 failed` as it exits. | Measured budget against the gate, and a reproducible automated check, not a claim. |
| 7:45-10:00 | Buffer | Questions, or walk back through any bed. If asked about headset or phone, answer from section 5. | - |

If you are running late, cut step 1 to 20 seconds and never cut step 6; the
numbers are the part a marker cannot see by looking at the garden.

## 5. Fallback: no headset, no phone

There is no APK in this repository: `Builds/Android` is empty even though
`Assets/Editor/AndroidBuild.cs` is written to produce `Builds/Android/Garden.apk`,
and no run on a phone or headset is recorded. So this is not a case of switching
devices; the desktop demo is the thing you demo.

**If a headset is unavailable (it is):** demo the desktop simulator and say so
plainly. It runs the same scene, the same 34 plants from the same prefabs, and the
same interaction model with the mouse standing in for gaze: the reticle still
needs dwell to open a card or teleport, and snap turn is still 30 degrees per
press with a cooldown. What changes is only the input device. What you cannot
claim from it is frame rate, comfort, or how the card looks through lenses.

**If a phone is unavailable (it is):** same answer, and there is nothing to
install anyway. Do not promise a mobile build during the demo.

**The stills in `C:\tmp`.** They are 1600x900 captures from this project, made
with the editor capture path and, for the `player-*` files, by the built player's
`-shot` flag:

| File | What it shows | What it proves |
| --- | --- | --- |
| `garden-view.png` | All three beds from standing height, three rows each, signboards and landing rings | Composition: nine rows, three species, readable at a glance |
| `garden-hibiscus-bed.png`, `garden-telang-bed.png`, `garden-pandan-bed.png` | One bed each, all three rows | Stage differences per species |
| `garden-close.png` | A plant close up | Leaf and flower detail survived export |
| `card-hibiscus.png` | The info card open over the hibiscus bed: title, Malay body, English body, italic species | The card is legible and correctly anchored |
| `player-shot.png`, `player-card.png`, `player-reticle.png` | Captured by the built player, not the editor | The exe renders the same thing the editor does |
| `reticle-sky.png`, `reticle-path.png`, `reticle-foliage.png` | The reticle against three backgrounds | The reticle stays visible against bright and busy backgrounds |

What the stills prove: the scene renders, the plants exported, the card text is
legible, and the reticle is visible. What they do not prove: any frame rate, any
thermal behaviour, headset optics, or comfort. Say that sentence before showing
them, not after.

If the demo display cannot do 1920x1080 fullscreen, the build cannot be resized.
Fall back to the stills for the visual tour and keep the live `-selftest` run for
the automated claim.

## 6. The three things to say out loud

1. **"Every plant here is generated by a script, not modelled by hand."** One JSON
   file per species sets the stage heights, flower counts and colours; a Blender
   5.3.1 script builds the mesh from primitives (tubes for stems, blades for
   leaves, a helix for the pandan rosette); the result is exported to FBX and baked
   into Unity prefabs. Maya is not in the loop: `hibiscus_maya_import.py` is a
   manual polish step that has not been run. Say "Blender to Unity", not
   "Blender to Maya to Unity".
2. **"Three species, three growth stages each, nine rows, 34 plants."** The stages
   are seedling, mature and flowering. Seedlings have flowers removed and are
   scaled down (0.38 for hibiscus, 0.40 for telang, 0.45 for pandan); mature
   plants keep flowers at a smaller scale; only flowering is full size. Heights:
   hibiscus 0.82 / 1.54 / 2.17 m, telang 0.83 / 1.56 / 2.08 m, pandan 0.38 / 0.66
   / 0.85 m. Warning to yourself: the spec says "flowers removed for young
   stages", but only the seedling stage actually has flowers off. Mature has
   flowers with fewer petals and smaller scale, so do not say "the first two
   stages have no flowers".
3. **"The measured worst case is 302,580 triangles and 261 draw calls for those
   34 plants, against a gate of 1,500,000 triangles and 500 draw calls."** The
   gate is in `Assets/Garden/layout.json`; the number is from the editor's
   `Garden > Check Budget` run on this exact spawn. The Windows player is 113 MB
   and builds in about 15 seconds. Then the honest half: "the headset budget I am
   designing against is 72 FPS at 1.3 to 1.8 million triangles per frame, from
   Meta's Quest guidance; I have not measured frame rate on a device yet, so that
   part is a budget, not a result."

## 7. Known limitations, stated plainly

Say these before a marker finds them.

1. **No frame rate has been measured.** Not on desktop, not on a headset. The
   10-minute soak in ticket #13 has not been run; ticket #13's 50 FPS target is
   untested.
2. **No headset and no phone run.** No APK exists. `XrDetection` will report
   `[Input] path=vr:<device>` if a headset is active, but that path has never been
   exercised.
3. **The budget gate is arithmetic, not a GPU capture.** It multiplies manifest
   LOD0 counts by planned instance counts. It is a worst-case model for the spawn,
   which is why the same number appears every run.
4. **The measured figure exceeds the older design target.** The design spec's
   section 5.7 asks for 250,000 triangles at spawn; the scene is at 302,580. It
   passes the gate that is implemented (1.5 M) and fails the target that was
   written earlier. Both are in the repository; `docs/agents/perf-budget.md`
   records the discrepancy.
5. **The environment is bare.** Flat ground plane, three soil beds, signboards,
   landing rings, sky. No path, no pond, no wall, no background foliage, no fog.
6. **Signboards have one printed face, aimed at the approach path.** The back is
   a blank board on purpose, because a TextMesh read from behind would be mirrored.
   Do not walk around the back of a sign and expect to read it.
7. **No audio.** The project contains no audio source or clip; the demo is
   narrated or silent.
8. **Plants are static.** No wind, no sway, no growth animation. The stages are
   three separate prefab variants, not one plant that grows.
9. **Maya is not part of the pipeline.** One 48 MB `.ma` and an FBX exist under
   `maya_export/`, produced by a manual import script; nothing downstream uses
   them.
10. **No collision.** You can walk through beds and plants.
11. **One card design.** Title, Malay paragraph, English paragraph, italic species
    name. No family, use, or fact fields, so no second layer of information to
    show.
12. **The card can overlap the plant it describes** at close range, and it hides
    itself beyond 7 m, so "walk backwards to see the whole bed" also closes the
    card.
13. **`-selftest` checks logic, not rendering.** Nine assertions over spawn
    counts, layout, camera and input wiring. A PASS does not mean it looks right
    or runs fast.
14. **The player log path changes after the next rebuild** (company/product were
    renamed). If a log-based check seems to show stale results, look in both
    folders listed in section 1.

## 8. If something goes wrong

| Symptom | Cause | Fix |
| --- | --- | --- |
| Double-click does nothing | It is already running, or the exe is still blocked from a copy | Check Task Manager for `Garden.exe`, end it, try again |
| Black screen for more than 5 s | Display cannot switch to 1920x1080 fullscreen | Esc, reconnect the display, relaunch; use stills if it persists |
| Card does not open | Plant is farther than 14 m, or the gaze was shorter than 0.9 s | Walk closer, keep the ring pulsing, hold still one full second |
| Nothing teleports | Ring gaze under 1.1 s, or you are looking at a plant | Look at the white ring on the ground and hold |
| The view jumps when you turn | You are pressing arrows faster than the 0.18 s cooldown | One press, then a short pause |
| `-selftest` exits nonzero | One of the nine checks failed; the console names it | Read the `[SelfTest] FAIL` line; do not demo the automated claim until it passes |

## One-time: activate a Unity licence (otherwise Android cannot build)

The editor ships the Android module's files whether or not it is licensed. Without a licence the
entitlement `com.unity.editor.platforms.android` is denied (`%LOCALAPPDATA%/Unity/Unity.Entitlements.Audit.log`
shows `granted: False`), `BuildPipeline.IsBuildTargetSupported(Android)` stays `false`, and a build
fails with the unhelpful `Error building player because build target was unsupported`.

Preferred: open Unity Hub → Preferences → Licenses → **Add → Get a free personal licence**, sign in,
then rerun `Garden ▸ Configure Cardboard`. One licence covers every editor version on the machine.

If the machine must not sign in, use the manual activation file:

```bash
Unity.exe -batchmode -createManualActivationFile -logFile -     # writes Unity_v6000.0.58f2.alf
# upload the .alf at license.unity3d.com, download the .ulf, then
Unity.exe -batchmode -manualLicenseFile <file>.ulf -quit
```

Verify before building: the Configure menu item now stops with an explicit licence message instead of
letting the build fail later.
