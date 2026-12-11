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

            var layout = JsonUtility.FromJson<GardenLayout>(File.ReadAllText(LayoutPath));
            CreateGround();
            CreateBeds(layout);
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
                if (existing.HasProperty("_Color")) existing.color = color;
                if (existing.HasProperty("_Glossiness")) existing.SetFloat("_Glossiness", 0.05f);
                if (texture != null) existing.mainTexture = texture;
                EditorUtility.SetDirty(existing);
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


        /// <summary>
        /// One raised soil strip, a name board and a landing ring per bed, all placed from
        /// layout.json so the planting plan and the things a visitor walks up to agree.
        /// </summary>
        static void CreateBeds(GardenLayout layout)
        {
            if (layout?.beds == null) return;

            foreach (var bed in layout.beds)
            {
                var center = new Vector3(bed.center[0], 0.02f, bed.center[1]);

                var soil = GameObject.CreatePrimitive(PrimitiveType.Plane);
                soil.name = $"Bed_{bed.id}";
                soil.transform.position = center;
                soil.transform.localScale = new Vector3(bed.size[0] * 0.1f, 1f, bed.size[1] * 0.1f);
                soil.GetComponent<MeshRenderer>().sharedMaterial =
                    MaterialAsset($"bed_{bed.id}", "Standard", new Color(0.16f, 0.12f, 0.08f));
                soil.AddComponent<TeleportTarget>();

                CreateLabelPost(bed);
                CreateRing(bed, new Color(0.92f, 0.86f, 0.55f));
            }
        }

        /// <summary>Board at eye height in front of the bed, readable from any side.</summary>
        static void CreateLabelPost(BedPlan bed)
        {
            // Stand the sign beside the bed on its outer side, facing the walkway. Putting it on the
            // entrance edge put a 1.5 m board exactly where the visitor spawns, so the bed's own
            // label filled the opening view instead of the plants.
            var side = bed.center[0] < 0f ? -1f : 1f;
            // Stand it at the bed's entrance corner, not its centre: a sign at the centre of a
            // 3.6 m deep bed is 8 m from the visitor and its small print is unreadable.
            var postAt = new Vector3(
                bed.center[0] + side * (bed.size[0] * 0.5f + 0.25f),
                0f,
                bed.center[1] - bed.size[1] * 0.5f - 0.30f);

            var post = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            post.name = $"LabelPost_{bed.id}";
            post.transform.position = postAt + new Vector3(0f, 0.47f, 0f);
            post.transform.localScale = new Vector3(0.05f, 0.47f, 0.05f);
            post.GetComponent<MeshRenderer>().sharedMaterial =
                MaterialAsset("post_wood", "Standard", new Color(0.24f, 0.17f, 0.11f));

            var paper = MaterialAsset("board_paper", "Standard", new Color(0.95f, 0.93f, 0.86f));

            // One face, aimed at the visitor walking in from -Z. A text mesh seen from behind would
            // read mirrored, so the board and its glyphs both keep Unity's default -Z facing.
            var board = GameObject.CreatePrimitive(PrimitiveType.Quad);
            board.name = $"LabelBoard_{bed.id}";
            board.transform.position = postAt + new Vector3(0f, 1.00f, 0f);
            board.transform.rotation = Quaternion.identity;                     // face the walkway
            board.transform.localScale = new Vector3(1.10f, 0.34f, 1f);
            board.GetComponent<MeshRenderer>().sharedMaterial = paper;

            var text = new GameObject($"LabelText_{bed.id}");
            text.transform.position = board.transform.position + new Vector3(0f, 0f, -0.012f);
            text.transform.rotation = Quaternion.identity;                       // glyphs face -Z
            var mesh = text.AddComponent<TextMesh>();
            mesh.text = $"<b>{bed.label_my}</b>\n<size=30><i>{bed.label_en}</i></size>\n" +
                        "<size=22>3 stages: seedling / mature / flowering</size>";
            mesh.anchor = TextAnchor.MiddleCenter;
            mesh.alignment = TextAlignment.Center;
            mesh.characterSize = 0.017f;
            mesh.fontSize = 72;
            mesh.richText = true;
            mesh.color = new Color(0.10f, 0.08f, 0.05f);
        }

        /// <summary>A flat annulus marked as a landing spot: 64 triangles, no transparency.</summary>
        static void CreateRing(BedPlan bed, Color colour)
        {
            var ring = new GameObject($"Ring_{bed.id}");
            ring.transform.position = new Vector3(bed.stand[0], 0.012f, bed.stand[1]);
            ring.AddComponent<MeshFilter>().sharedMesh = AnnulusMesh(0.52f, 0.68f, 48);
            ring.AddComponent<MeshRenderer>().sharedMaterial =
                MaterialAsset("ring_paint", "Standard", colour);
            ring.AddComponent<TeleportTarget>();
        }

        static Mesh AnnulusMesh(float inner, float outer, int segments)
        {
            var vertices = new Vector3[segments * 2];
            var triangles = new int[segments * 6];
            for (var i = 0; i < segments; i++)
            {
                var angle = i * Mathf.PI * 2f / segments;
                var dir = new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle));
                vertices[i * 2] = dir * inner;
                vertices[i * 2 + 1] = dir * outer;

                var next = (i + 1) % segments;
                triangles[i * 6 + 0] = i * 2;
                triangles[i * 6 + 1] = next * 2;
                triangles[i * 6 + 2] = i * 2 + 1;
                triangles[i * 6 + 3] = i * 2 + 1;
                triangles[i * 6 + 4] = next * 2;
                triangles[i * 6 + 5] = next * 2 + 1;
            }

            var mesh = new Mesh { name = $"annulus_{inner:0.00}_{outer:0.00}" };
            mesh.vertices = vertices;
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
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
            // Stand the visitor well back from the bed row: the telang bed's front row is 2 m tall
            // and at 3 m it filled the whole opening view.
            rig.transform.position = new Vector3(0f, 0f, -7.5f);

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

            var card = eye.AddComponent<PlantInfoCard>();
            eye.AddComponent<Reticle>();

            var turn = eye.AddComponent<ComfortTurn>();
            turn.rigRoot = rig.transform;

            var button = eye.AddComponent<ViewerButton>();
            button.rigRoot = rig.transform;
            button.card = card;
            button.teleport = teleport;

            var simulator = rig.AddComponent<DesktopRigSimulator>();
            simulator.view = camera;

            rig.AddComponent<StartupScreenshot>();
            rig.AddComponent<ComfortSelfTest>();
            // The FYP evidence panels (title, method, per-bed totals) build themselves at startup
            // from Resources/Garden/evidence.json, so the rig only has to carry the component.
            rig.AddComponent<EvidencePanels>();
        }
    }
}
