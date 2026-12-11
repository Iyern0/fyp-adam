using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Builds the garden scene from Assets/Garden/layout.json plus the species
    /// manifests. Nothing here is hand-placed in the editor: rerun the menu item
    /// and the scene is regenerated from data, so a re-exported plant flows through.
    /// </summary>
    public static class GardenBuild
    {
        const string LayoutPath = "Assets/Garden/layout.json";
        const string ScenePath = "Assets/Scenes/Garden.unity";
        // Vertical FOV of the visitor camera; used to turn "switch at N metres" into the
        // screen-height fraction a LODGroup actually understands.
        const float CameraHalfFovTan = 0.5774f;   // tan(60 / 2)

        /// <summary>
        /// LOD thresholds are relative to screen height, so the same numbers make a tall
        /// hibiscus and a short pandan switch at wildly different distances. Derive them
        /// from each species' real height and the distances in layout.json instead.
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

        [MenuItem("Garden/Build Garden Scene")]
        public static void BuildFromMenu() => Build();

        /// <summary>Batch entry point: Unity -batchmode -executeMethod MalaysianGarden.EditorTools.GardenBuild.BuildBatch</summary>
        public static void BuildBatch()
        {
            var plantCount = Build();
            Debug.Log($"[Garden] batch build complete: {plantCount} plants");
            if (Application.isBatchMode) EditorApplication.Exit(plantCount > 0 ? 0 : 1);
        }

        public static int Build()
        {
            if (!File.Exists(LayoutPath))
            {
                Debug.LogError($"[Garden] missing {LayoutPath}");
                return 0;
            }

            var layout = JsonUtility.FromJson<GardenLayout>(File.ReadAllText(LayoutPath));
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            CreateGround();
            CreateSun();
            CreateRig();

            var gardenRoot = new GameObject("Garden").transform;
            var built = 0;

            foreach (var entry in layout.plants)
            {
                var manifest = LoadManifest(entry.species);
                if (manifest == null) continue;

                var columns = Mathf.CeilToInt(Mathf.Sqrt(entry.count));
                for (var i = 0; i < entry.count; i++)
                {
                    var col = i % columns;
                    var row = i / columns;
                    var offset = new Vector3(
                        (col - (columns - 1) * 0.5f) * entry.spacing,
                        0f,
                        row * entry.spacing);
                    var position = new Vector3(entry.origin[0], 0f, entry.origin[1]) + offset;

                    if (BuildPlant(manifest, position, entry.rotation, gardenRoot, layout)) built++;
                }
            }

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath) ?? "Assets/Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();
            Debug.Log($"[Garden] built {built} plants -> {ScenePath}");
            return built;
        }

        static PlantManifest LoadManifest(string species)
        {
            var source = $"Assets/Plants/{species}/{species}_manifest.json";
            var mirror = $"Assets/Resources/Plants/{species}_manifest.json";

            if (!File.Exists(source))
            {
                Debug.LogError($"[Garden] no manifest at {source} - run tools/build_plant.py {species} first");
                return null;
            }

            // Resources/ is what the built player loads at runtime; keep it in sync here.
            Directory.CreateDirectory(Path.GetDirectoryName(mirror) ?? "Assets/Resources/Plants");
            File.Copy(source, mirror, true);

            return JsonUtility.FromJson<PlantManifest>(File.ReadAllText(source));
        }

        static bool BuildPlant(PlantManifest manifest, Vector3 position, float yaw, Transform parent, GardenLayout layout)
        {
            var heights = HeightsFor(manifest, layout);
            var root = new GameObject($"Plant_{manifest.species}");
            root.transform.SetParent(parent, false);
            root.transform.position = position;
            root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);

            var identity = root.AddComponent<PlantIdentity>();
            identity.species = manifest.species;
            identity.commonName = manifest.common;

            var lods = new List<LOD>();
            var lod0Tris = 0;
            var lod0Draws = 0;
            foreach (var entry in manifest.lods_list)
            {
                var path = entry.kind == "billboard"
                    ? $"Assets/Plants/{manifest.species}/{manifest.species}_Billboard.fbx"
                    : $"Assets/Plants/{manifest.species}/{entry.file}";

                var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (asset == null)
                {
                    Debug.LogError($"[Garden] missing model {path}");
                    continue;
                }

                var instance = RebuildFromModel(asset, root.transform, $"LOD{entry.lod}");
                if (instance == null) continue;

                var renderers = instance.GetComponentsInChildren<MeshRenderer>();
                if (entry.kind == "billboard")
                {
                    ApplyBillboardMaterial(renderers, manifest.species);
                    instance.AddComponent<BillboardFaceCamera>();
                }

                var height = heights[Mathf.Clamp(entry.lod, 0, heights.Length - 1)];
                lods.Add(new LOD(height, renderers));

                if (entry.lod == 0)
                {
                    lod0Tris = entry.tris;
                    lod0Draws = Mathf.Max(1, entry.materials);
                }
            }

            if (lods.Count == 0) return false;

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

        /// <summary>
        /// Re-creates an imported model as plain GameObjects instead of instancing the model
        /// asset. Instancing an FBX asset writes prefab-instance references that the built
        /// player cannot resolve: the player then reports the scene file as corrupted and
        /// nothing renders. Copying mesh and material references keeps the scene buildable.
        /// </summary>
        static GameObject RebuildFromModel(GameObject model, Transform parent, string name)
        {
            var filters = model.GetComponentsInChildren<MeshFilter>(true);
            if (filters.Length == 0)
            {
                Debug.LogError($"[Garden] model {model.name} has no MeshFilter");
                return null;
            }

            var root = new GameObject(name);
            root.transform.SetParent(parent, false);

            foreach (var source in filters)
            {
                if (source.sharedMesh == null) continue;

                var part = new GameObject(source.name);
                part.transform.SetParent(root.transform, false);
                part.transform.localPosition = source.transform.localPosition;
                part.transform.localRotation = source.transform.localRotation;
                part.transform.localScale = source.transform.localScale;

                part.AddComponent<MeshFilter>().sharedMesh = source.sharedMesh;

                var sourceRenderer = source.GetComponent<MeshRenderer>();
                var renderer = part.AddComponent<MeshRenderer>();
                if (sourceRenderer != null)
                {
                    renderer.sharedMaterials = sourceRenderer.sharedMaterials;
                    renderer.shadowCastingMode = sourceRenderer.shadowCastingMode;
                    renderer.receiveShadows = sourceRenderer.receiveShadows;
                }
            }

            return root;
        }

        /// <summary>
        /// Materials created with `new Material()` inside an editor script are not assets;
        /// leaving them embedded in the scene corrupted the built player. Every material
        /// this builder uses therefore exists as a real .mat asset under Assets/Materials.
        /// </summary>
        static Material MaterialAsset(string name, string shaderName, Color color,
            Texture2D texture = null, float cutoff = 0f)
        {
            var path = $"Assets/Materials/{name}.mat";
            var existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing != null)
            {
                if (texture != null) existing.mainTexture = texture;
                return existing;
            }

            Directory.CreateDirectory("Assets/Materials");
            var shader = Shader.Find(shaderName) ?? Shader.Find("Standard");
            var material = new Material(shader) { name = name };
            if (material.HasProperty("_Color")) material.color = color;
            if (texture != null) material.mainTexture = texture;
            if (cutoff > 0f && material.HasProperty("_Cutoff")) material.SetFloat("_Cutoff", cutoff);

            AssetDatabase.CreateAsset(material, path);
            return material;
        }

        /// <summary>
        /// The exported billboard PNG carries alpha; without a cutout material the quad
        /// renders as a black rectangle. Uses Unlit so it never picks up scene lighting.
        /// </summary>
        static void ApplyBillboardMaterial(MeshRenderer[] renderers, string species)
        {
            var path = $"Assets/Plants/{species}/{species}_Billboard.png";
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (texture == null) Debug.LogError($"[Garden] no billboard texture at {path}");

            var material = MaterialAsset($"billboard_{species}", "Unlit/Transparent Cutout",
                Color.white, texture, 0.35f);

            foreach (var renderer in renderers)
            {
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                renderer.receiveShadows = false;
                renderer.sharedMaterial = material;
            }
        }

        /// <summary>A box collider is enough for gaze raycasts and costs nothing.</summary>
        static void AddGazeCollider(GameObject root, PlantManifest manifest)
        {
            var bounds = manifest.bounds_m;
            if (bounds?.x == null || bounds.x.Length < 2) return;

            var size = new Vector3(
                bounds.x[1] - bounds.x[0],
                Mathf.Max(0.4f, bounds.z[1] - bounds.z[0]),
                bounds.y[1] - bounds.y[0]);

            var collider = root.AddComponent<BoxCollider>();
            collider.size = size;
            collider.center = new Vector3(
                (bounds.x[0] + bounds.x[1]) * 0.5f,
                Mathf.Max(0.2f, (bounds.z[0] + bounds.z[1]) * 0.5f),
                (bounds.y[0] + bounds.y[1]) * 0.5f);
        }

        static void CreateGround()
        {
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            ground.transform.localScale = new Vector3(6f, 1f, 6f);   // 60 x 60 m
            ground.AddComponent<TeleportTarget>();

            var material = MaterialAsset("ground", "Standard", new Color(0.22f, 0.26f, 0.18f));
            ground.GetComponent<MeshRenderer>().sharedMaterial = material;
        }

        static void CreateSun()
        {
            var sun = new GameObject("Sun");
            var light = sun.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.15f;
            light.color = new Color(1f, 0.96f, 0.88f);
            sun.transform.rotation = Quaternion.Euler(48f, 35f, 0f);
        }

        /// <summary>Visitor rig: 1.6 m eye height, gaze teleport, info cards, desktop stand-in.</summary>
        static void CreateRig()
        {
            var rig = new GameObject("VisitorRig");
            rig.transform.position = new Vector3(0f, 0f, -4f);

            var eye = new GameObject("Main Camera");
            eye.tag = "MainCamera";
            eye.transform.SetParent(rig.transform, false);
            eye.transform.localPosition = new Vector3(0f, 1.6f, 0f);

            var camera = eye.AddComponent<Camera>();
            camera.nearClipPlane = 0.05f;
            camera.farClipPlane = 120f;
            eye.AddComponent<AudioListener>();

            var teleport = eye.AddComponent<GazeTeleport>();
            teleport.rigRoot = rig.transform;

            eye.AddComponent<PlantInfoCard>();

            var simulator = rig.AddComponent<DesktopRigSimulator>();
            simulator.view = camera;

            rig.AddComponent<StartupScreenshot>();
        }
    }
}
