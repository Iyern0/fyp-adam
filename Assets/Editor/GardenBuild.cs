using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Builds the garden scene from Assets/Garden/layout.json plus the species manifests.
    /// Nothing here is hand-placed in the editor: rerun the menu item and the scene is
    /// regenerated from data, so a re-exported plant flows through.
    ///
    /// The scene deliberately holds no plants. It carries the ground, the sun, the visitor
    /// rig and a <see cref="GardenSpawner"/>; the plants are prefabs the player instantiates
    /// from Resources. A scene with the plants serialised into it grows past ~37 KB of level0
    /// and the built player then refuses to load its own level data.
    /// </summary>
    public static class GardenBuild
    {
        const string LayoutPath = "Assets/Garden/layout.json";
        const string ScenePath = "Assets/Scenes/Garden.unity";
        const string LayoutResourcePath = "Assets/Resources/Garden/layout.json";

        [MenuItem("Garden/Build Garden Scene")]
        public static void BuildFromMenu() => Build();

        /// <summary>Batch entry point: Unity -batchmode -executeMethod MalaysianGarden.EditorTools.GardenBuild.BuildBatch</summary>
        public static void BuildBatch()
        {
            var ok = Build();
            Debug.Log($"[Garden] batch build complete: ok={ok}");
            if (Application.isBatchMode) EditorApplication.Exit(ok ? 0 : 1);
        }

        public static bool Build()
        {
            if (!File.Exists(LayoutPath))
            {
                Debug.LogError($"[Garden] missing {LayoutPath}");
                return false;
            }

            PlantPrefabs.RebuildAll();
            MirrorToResources();

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            CreateGround();
            CreateSun();
            CreateRig();

            var spawner = new GameObject("GardenSpawner");
            spawner.AddComponent<GardenSpawner>();

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath) ?? "Assets/Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();
            Debug.Log($"[Garden] built scene -> {ScenePath}");
            return true;
        }

        /// <summary>The player reads layout and manifests through Resources.Load.</summary>
        static void MirrorToResources()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(LayoutResourcePath) ?? "Assets/Resources/Garden");
            File.Copy(LayoutPath, LayoutResourcePath, true);
        }

        internal static GameObject RebuildFromModel(GameObject model, Transform parent, string name)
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

        internal static Material MaterialAsset(string name, string shaderName, Color color,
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
        /// The exporter writes the billboard PNG beside the model; Standard's opaque pass
        /// would paint its white margin as a slab, so the quad needs the cutout shader.
        /// </summary>
        internal static void ApplyBillboardMaterial(MeshRenderer[] renderers, string species)
        {
            var path = $"Assets/Plants/{species}/{species}_Billboard.png";
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (texture == null)
            {
                Debug.LogWarning($"[Garden] no billboard texture at {path}");
                return;
            }

            var material = MaterialAsset(
                $"billboard_{species}", "Unlit/Transparent Cutout",
                Color.white, texture, cutoff: 0.5f);

            foreach (var renderer in renderers) renderer.sharedMaterial = material;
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
            eye.AddComponent<Reticle>();

            var simulator = rig.AddComponent<DesktopRigSimulator>();
            simulator.view = camera;

            rig.AddComponent<StartupScreenshot>();
        }
    }
}
