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
    /// Worst-case measurement of the built scene: each plant contributes its LOD0 cost
    /// (what the phone draws when the visitor stands next to it), recorded by
    /// <see cref="PlantStats"/> at build time. Printed in the same shape as
    /// tools/garden_budget.py so the two can be compared line by line.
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

            foreach (var stats in Object.FindObjectsByType<PlantStats>(FindObjectsSortMode.None))
            {
                bySpecies.TryGetValue(stats.species, out var row);
                bySpecies[stats.species] = (
                    row.tris + stats.lod0_tris,
                    row.draws + stats.lod0_draws,
                    row.count + 1);
            }

            var propsTris = 0;
            var propsDraws = 0;
            var propsCount = 0;
            foreach (var renderer in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
            {
                if (!renderer.enabled) continue;
                if (renderer.GetComponentInParent<PlantStats>() != null) continue;
                var mesh = renderer.GetComponent<MeshFilter>()?.sharedMesh;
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
