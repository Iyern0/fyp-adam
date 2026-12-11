using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Worst-case measurement: each planned plant contributes the LOD0 cost its manifest
    /// declares (what the phone draws when the visitor stands next to it), plus whatever the
    /// scene itself renders. Printed in the same shape as tools/garden_budget.py so the two
    /// can be compared line by line.
    /// </summary>
    public static class GardenBudgetCheck
    {
        const string LayoutPath = "Assets/Garden/layout.json";
        const string ScenePath = "Assets/Scenes/Garden.unity";

        [MenuItem("Garden/Check Budget %#b")]
        public static void CheckFromMenu() => Check(false);

        /// <summary>Unity -batchmode -executeMethod MalaysianGarden.EditorTools.GardenBudgetCheck.CheckBatch</summary>
        public static void CheckBatch()
        {
            var ok = Check(true);
            if (Application.isBatchMode) EditorApplication.Exit(ok ? 0 : 1);
        }

        public static bool Check(bool exitInBatch)
        {
            var scene = SceneManager.GetActiveScene();
            if (scene.path != ScenePath)
            {
                if (!File.Exists(ScenePath))
                {
                    Debug.LogError($"[Budget] no scene at {ScenePath} - run Garden/Build Garden Scene");
                    return false;
                }
                EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            }

            var limit = ReadLimits();
            var bySpecies = new Dictionary<string, (int tris, int draws, int count)>();

            // The scene carries no plants, so read the worst case from the same data the
            // spawner uses: every instance standing at LOD0 is what a visitor next to it sees.
            var layout = File.Exists(LayoutPath)
                ? JsonUtility.FromJson<GardenLayout>(File.ReadAllText(LayoutPath))
                : null;

            var cached = new Dictionary<string, LodEntry>();
            foreach (var plan in layout?.plants ?? new PlantPlanEntry[0])
            {
                var key = $"{plan.species}/{plan.stage}";
                if (!cached.TryGetValue(key, out var lod0))
                {
                    var manifestPath = $"Assets/Plants/{plan.species}/{plan.species}_{plan.stage}_manifest.json";
                    if (!File.Exists(manifestPath))
                    {
                        Debug.LogWarning($"[Budget] no manifest for {key}");
                        continue;
                    }

                    var manifest = JsonUtility.FromJson<PlantManifest>(File.ReadAllText(manifestPath));
                    lod0 = manifest?.lods_list?.FirstOrDefault(l => l.lod == 0);
                    if (lod0 == null) continue;
                    cached[key] = lod0;
                }

                bySpecies.TryGetValue(key, out var row);
                bySpecies[key] = (
                    row.tris + lod0.tris * plan.count,
                    row.draws + Mathf.Max(1, lod0.materials) * plan.count,
                    row.count + plan.count);
            }

            var propsTris = 0;
            var propsDraws = 0;
            var propsCount = 0;
            foreach (var renderer in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
            {
                if (!renderer.enabled) continue;
                // TextMesh renderers have no MeshFilter; Unity's fake null defeats ?. here.
                var filter = renderer.GetComponent<MeshFilter>();
                if (filter == null) continue;
                var mesh = filter.sharedMesh;
                if (mesh == null) continue;
                propsTris += mesh.triangles.Length / 3;
                propsDraws += Mathf.Max(1, mesh.subMeshCount);
                propsCount++;
            }
            bySpecies["ground/props"] = (propsTris, propsDraws, propsCount);

            Debug.Log("[Budget] species            tris     draws  instances");
            foreach (var pair in bySpecies.OrderByDescending(p => p.Value.tris))
                Debug.Log($"[Budget] {pair.Key,-18} {pair.Value.tris,9:N0} {pair.Value.draws,7} {pair.Value.count,6}");

            var totalTris = bySpecies.Values.Sum(v => v.tris);
            var totalDraws = bySpecies.Values.Sum(v => v.draws);
            var ok = totalTris <= limit.max_tris && totalDraws <= limit.max_draw_calls;
            Debug.Log($"[Budget] worst case: {totalTris:N0} tris / {totalDraws} draws " +
                      $"(limits {limit.max_tris:N0} / {limit.max_draw_calls}) -> {(ok ? "PASS" : "FAIL")}");
            return ok;
        }

        static BudgetLimits ReadLimits()
        {
            var fallback = new BudgetLimits { max_tris = 1500000, max_draw_calls = 500 };
            if (!File.Exists(LayoutPath)) return fallback;
            var layout = JsonUtility.FromJson<GardenLayout>(File.ReadAllText(LayoutPath));
            return layout?.budget ?? fallback;
        }
    }
}
