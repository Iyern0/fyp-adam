using System.Collections.Generic;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Fills the garden at runtime from Resources: layout.json places the beds and each
    /// species manifest names the LOD prefabs. The scene file stays tiny on purpose — a
    /// scene with the plants serialised into it made the built player reject its own level
    /// data ("level0 is corrupted"), while the same content spawned at runtime is fine.
    /// </summary>
    public class GardenSpawner : MonoBehaviour
    {
        const string LayoutResource = "Garden/layout";
        // tan(fov/2) for a 60 degree vertical FOV, the visitor camera in the builder.
        const float CameraHalfFovTan = 0.5774f;

        public Transform gardenRoot;

        void Start()
        {
            if (Application.isPlaying) Spawn();
        }

        /// <summary>Also callable from the editor, which is how the capture stills are made.</summary>
        [ContextMenu("Spawn garden")]
        public int Spawn()
        {
            var layoutAsset = Resources.Load<TextAsset>(LayoutResource);
            if (layoutAsset == null)
            {
                Debug.LogError($"[Garden] missing Resources/{LayoutResource}.json");
                return 0;
            }

            var layout = JsonUtility.FromJson<GardenLayout>(layoutAsset.text);
            var root = gardenRoot != null ? gardenRoot : transform;
            var built = 0;

            foreach (var plan in layout.plants ?? System.Array.Empty<PlantPlanEntry>())
            {
                var manifest = LoadManifest(plan.species, plan.stage);
                if (manifest == null) continue;

                var heights = HeightsFor(manifest, layout);
                var columns = plan.columns > 0
                    ? plan.columns
                    : Mathf.Max(1, Mathf.CeilToInt(Mathf.Sqrt(plan.count)));

                for (var i = 0; i < plan.count; i++)
                {
                    var col = i % columns;
                    var row = i / columns;
                    var offset = new Vector3(
                        (col - (columns - 1) * 0.5f) * plan.spacing,
                        0f,
                        row * plan.spacing);
                    var birth = new Vector3(plan.origin[0], 0f, plan.origin[1]) + offset;

                    if (SpawnOne(manifest, heights, birth, plan.rotation, root)) built++;
                }
            }

            Debug.Log($"[Garden] spawned {built} plants");
            return built;
        }

        static PlantManifest LoadManifest(string species, string stage)
        {
            var asset = Resources.Load<TextAsset>($"Plants/{species}_{stage}_manifest");
            if (asset != null) return JsonUtility.FromJson<PlantManifest>(asset.text);

            Debug.LogError($"[Garden] missing Resources/Plants/{species}_{stage}_manifest.json");
            return null;
        }

        /// <summary>
        /// LODGroup heights are relative to screen height, so one fixed set makes a 0.9 m
        /// pandan billboard at 9 m while a 2.2 m hibiscus is still full detail. Derive each
        /// species' thresholds from its real height and the distances in layout.json.
        /// </summary>
        static float[] HeightsFor(PlantManifest manifest, GardenLayout layout)
        {
            var bounds = manifest.bounds_m;
            var height = bounds?.z != null && bounds.z.Length > 1
                ? Mathf.Max(0.3f, bounds.z[1] - bounds.z[0])
                : 1f;

            var distances = layout?.lod_distance_m ?? new LodDistances();
            return new[]
            {
                Fraction(height, distances.lod0),
                Fraction(height, distances.lod1),
                Fraction(height, distances.lod2),
                Fraction(height, distances.lod2 * 1.8f),
            };
        }

        static float Fraction(float height, float distance) =>
            Mathf.Clamp(height / (2f * Mathf.Max(0.5f, distance) * CameraHalfFovTan), 0.006f, 0.9f);

        static bool SpawnOne(PlantManifest manifest, float[] heights, Vector3 position, float yaw, Transform parent)
        {
            var root = new GameObject($"Plant_{manifest.species}");
            root.transform.SetParent(parent, false);
            root.transform.position = position;
            root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);

            var identity = root.AddComponent<PlantIdentity>();
            identity.species = manifest.species;
            identity.stage = manifest.stage;
            identity.commonName = manifest.common;

            var lods = new List<LOD>();
            var lod0Tris = 0;
            var lod0Draws = 0;

            foreach (var entry in manifest.lods_list)
            {
                var resource = entry.kind == "billboard"
                    ? $"Plants/{manifest.species}/{manifest.species}_{manifest.stage}_Billboard"
                    : $"Plants/{manifest.species}/{manifest.species}_{manifest.stage}_LOD{entry.lod}";

                var prefab = Resources.Load<GameObject>(resource);
                if (prefab == null)
                {
                    Debug.LogError($"[Garden] missing Resources/{resource}.prefab");
                    continue;
                }

                var instance = Instantiate(prefab, root.transform);
                instance.name = $"LOD{entry.lod}";
                instance.transform.localPosition = Vector3.zero;

                var renderers = instance.GetComponentsInChildren<MeshRenderer>();
                var height = heights[Mathf.Clamp(entry.lod, 0, heights.Length - 1)];
                lods.Add(new LOD(height, renderers));

                if (entry.lod == 0)
                {
                    lod0Tris = entry.tris;
                    lod0Draws = Mathf.Max(1, entry.materials);
                }
            }

            if (lods.Count == 0)
            {
                DestroyImmediate(root);
                return false;
            }

            var group = root.AddComponent<LODGroup>();
            group.SetLODs(lods.ToArray());
            group.RecalculateBounds();

            var stats = root.AddComponent<PlantStats>();
            stats.species = manifest.species;
            stats.lod0_tris = lod0Tris;
            stats.lod0_draws = lod0Draws;

            AddGazeCollider(root, manifest);
            return true;
        }

        /// <summary>One box per plant so the gaze ray has something to hit and to dwell on.</summary>
        static void AddGazeCollider(GameObject root, PlantManifest manifest)
        {
            var bounds = manifest.bounds_m;
            if (bounds?.x == null || bounds.x.Length < 2 || bounds.z == null || bounds.z.Length < 2) return;

            var size = new Vector3(
                Mathf.Max(0.1f, bounds.x[1] - bounds.x[0]),
                Mathf.Max(0.1f, bounds.z[1] - bounds.z[0]),
                Mathf.Max(0.1f, bounds.y?[1] - bounds.y?[0] ?? 0.4f));

            var collider = root.AddComponent<BoxCollider>();
            collider.size = size;
            collider.center = new Vector3(
                (bounds.x[0] + bounds.x[1]) * 0.5f,
                (bounds.z[0] + bounds.z[1]) * 0.5f,
                bounds.y != null && bounds.y.Length > 1 ? (bounds.y[0] + bounds.y[1]) * 0.5f : 0f);
        }
    }
}
