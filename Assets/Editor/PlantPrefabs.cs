using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Turns each exported LOD into a prefab under Assets/Resources so the player can build
    /// the garden at runtime. Meshes are copied into real mesh assets first: a prefab that
    /// points at an FBX sub-asset packs its data but renders nothing in a built player.
    /// </summary>
    public static class PlantPrefabs
    {
        public const string ResourcesRoot = "Assets/Resources/Plants";
        const string GeneratedRoot = "Assets/Generated";

        [MenuItem("Garden/Rebuild Plant Prefabs")]
        public static void RebuildFromMenu() => RebuildAll();

        /// <summary>Unity -batchmode -executeMethod MalaysianGarden.EditorTools.PlantPrefabs.RebuildAll</summary>
        public static void RebuildAll()
        {
            var made = 0;
            foreach (var species in new[] { "hibiscus", "telang", "pandan" })
                made += RebuildSpecies(species);

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[Prefabs] wrote {made} plant prefabs");
        }

        static int RebuildSpecies(string species)
        {
            var manifestPath = $"Assets/Plants/{species}/{species}_manifest.json";
            if (!File.Exists(manifestPath))
            {
                Debug.LogWarning($"[Prefabs] no manifest at {manifestPath}");
                return 0;
            }

            var manifest = JsonUtility.FromJson<PlantManifest>(File.ReadAllText(manifestPath));
            if (manifest?.lods_list == null) return 0;

            var written = 0;
            foreach (var entry in manifest.lods_list)
            {
                var source = entry.kind == "billboard"
                    ? $"Assets/Plants/{species}/{species}_Billboard.fbx"
                    : $"Assets/Plants/{species}/{entry.file}";

                var model = AssetDatabase.LoadAssetAtPath<GameObject>(source);
                if (model == null)
                {
                    Debug.LogError($"[Prefabs] missing model {source}");
                    continue;
                }

                var suffix = entry.kind == "billboard" ? "Billboard" : $"LOD{entry.lod}";
                var tree = GardenBuild.RebuildFromModel(model, null, $"Plant_{species}_{suffix}");
                if (tree == null) continue;

                BakeMeshes(tree, species, suffix);

                if (entry.kind == "billboard")
                {
                    var renderers = tree.GetComponentsInChildren<MeshRenderer>();
                    GardenBuild.ApplyBillboardMaterial(renderers, species);
                    tree.AddComponent<BillboardFaceCamera>();
                }

                var prefabPath = $"{ResourcesRoot}/{species}/{species}_{suffix}.prefab";
                Directory.CreateDirectory(Path.GetDirectoryName(prefabPath) ?? ResourcesRoot);
                PrefabUtility.SaveAsPrefabAsset(tree, prefabPath);
                Object.DestroyImmediate(tree);
                written++;
            }

            return written;
        }

        /// <summary>
        /// Copy every mesh the tree uses into Assets/Generated so the prefab depends on an
        /// ordinary mesh asset instead of an importer sub-asset.
        /// </summary>
        static void BakeMeshes(GameObject tree, string species, string suffix)
        {
            var folder = $"{GeneratedRoot}/{species}";
            Directory.CreateDirectory(folder);

            var done = new Dictionary<Mesh, Mesh>();
            foreach (var filter in tree.GetComponentsInChildren<MeshFilter>(true))
            {
                var source = filter.sharedMesh;
                if (source == null) continue;

                if (!done.TryGetValue(source, out var baked))
                {
                    baked = Object.Instantiate(source);
                    baked.name = $"{species}_{suffix}_{done.Count}";
                    AssetDatabase.CreateAsset(baked, $"{folder}/{baked.name}.asset");
                    done[source] = baked;
                }

                filter.sharedMesh = baked;
            }
        }
    }
}
