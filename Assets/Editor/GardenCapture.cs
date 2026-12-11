using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Renders a still from the visitor camera so the garden can be reviewed without
    /// launching a player. Writes a PNG and prints its path.
    /// </summary>
    public static class GardenCapture
    {
        const string ScenePath = "Assets/Scenes/Garden.unity";

        [MenuItem("Garden/Capture View")]
        public static void CaptureFromMenu() => Capture("C:/tmp/garden-view.png");

        /// <summary>Unity -batchmode -executeMethod MalaysianGarden.EditorTools.GardenCapture.CaptureBatch</summary>
        public static void CaptureBatch()
        {
            Capture("C:/tmp/garden-view.png", new Vector3(0f, 0f, -12f), 3f);
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }

        /// <summary>Closer still, for checking one bed: Unity -batchmode -executeMethod …CaptureCloseBatch</summary>
        public static void CaptureCloseBatch()
        {
            Capture("C:/tmp/garden-close.png", new Vector3(9.5f, 0f, 6f), -8f, 165f);
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }

        /// <summary>Reticle legibility: same reticle against sky, path and foliage.</summary>
        public static void CaptureReticleBatch()
        {
            Capture("C:/tmp/reticle-sky.png", new Vector3(0f, 0f, -6f), -22f, 0f);
            Capture("C:/tmp/reticle-path.png", new Vector3(0f, 0f, -6f), 18f, 0f);
            Capture("C:/tmp/reticle-foliage.png", new Vector3(0f, 0f, -4.2f), 6f, 0f);
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }

        /// <summary>A still with the plant card open, so the card can be reviewed without a headset.</summary>
        public static void CaptureCardBatch()
        {
            var layoutFile = "Assets/Garden/layout.json";
            var layout = JsonUtility.FromJson<GardenLayout>(File.ReadAllText(layoutFile));
            var bed = layout.beds[0];
            Capture("C:/tmp/card-hibiscus.png", new Vector3(bed.stand[0], 0f, bed.stand[1]), 2f, 0f);
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }

        /// <summary>One 2 m still per bed, the distance the ticket asks the species to be told apart from.</summary>
        public static void CaptureBedsBatch()
        {
            var layoutFile = "Assets/Garden/layout.json";
            if (!File.Exists(layoutFile))
            {
                Debug.LogError($"[Capture] no layout at {layoutFile}");
                return;
            }
            var layout = JsonUtility.FromJson<GardenLayout>(File.ReadAllText(layoutFile));
            if (layout == null || layout.beds == null)
            {
                Debug.LogError("[Capture] no beds in the layout");
                return;
            }
            foreach (var bed in layout.beds)
            {
                var stand = new Vector3(bed.stand[0], 0f, bed.stand[1]);
                Capture($"C:/tmp/garden-{bed.id}.png", stand + new Vector3(0f, 0f, -2.6f), 4f, 0f);
            }
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }

        public static void Capture(string path) => Capture(path, new Vector3(0f, 0f, -8f), 4f);

        public static void Capture(string path, Vector3 rigPosition, float pitch, float yaw = 0f)
        {
            if (!File.Exists(ScenePath))
            {
                Debug.LogError($"[Capture] no scene at {ScenePath}");
                return;
            }

            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);

            // The scene ships empty of plants, so build them the way the player does.
            var spawner = Object.FindFirstObjectByType<GardenSpawner>();
            if (spawner == null)
            {
                Debug.LogError("[Capture] scene has no GardenSpawner");
                return;
            }
            var spawned = spawner.Spawn();
            if (spawned == 0)
            {
                Debug.LogError("[Capture] spawner produced no plants");
                return;
            }

            var camera = Object.FindFirstObjectByType<Camera>();
            if (camera == null)
            {
                Debug.LogError("[Capture] no camera in scene");
                return;
            }

            // Edit mode never runs Awake, so the reticle must be built on demand or it is absent.
            var reticle = Object.FindFirstObjectByType<Reticle>();
            if (reticle != null) reticle.BuildNow();

            // The evidence panels are normally created by a play-mode hook; build them here so a
            // still review sees the same signage the visitor does.
            var panels = Object.FindFirstObjectByType<EvidencePanels>();
            if (panels == null)
            {
                var host = new GameObject("EvidencePanels");
                panels = host.AddComponent<EvidencePanels>();
            }
            panels.Rebuild();

            // Stand where a visitor would start: on the path, looking across the beds.
            var rig = camera.transform.parent;
            if (rig != null) rig.position = rigPosition;
            camera.transform.localPosition = new Vector3(0f, 1.6f, 0f);
            camera.transform.rotation = Quaternion.Euler(pitch, yaw, 0f);
            camera.fieldOfView = 68f;

            var target = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32);
            var previous = camera.targetTexture;
            camera.targetTexture = target;
            camera.Render();

            var card = rig == null ? null : rig.GetComponentInChildren<PlantInfoCard>();
            if (card != null) card.BuildNow();
            var reticleHit = Physics.Raycast(camera.transform.position, camera.transform.forward,
                out var plantHit, 14f) && plantHit.collider.GetComponentInParent<PlantIdentity>() != null;
            if (card != null && reticleHit)
            {
                var identity = plantHit.collider.GetComponentInParent<PlantIdentity>();
                card.ShowAt(identity.species, identity.commonName, identity.stage, plantHit.point);
                camera.Render();
            }
            else if (card != null)
            {
                Debug.Log("[Capture] no plant under the reticle, card left closed");
            }

            RenderTexture.active = target;
            var texture = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            texture.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
            texture.Apply();

            camera.targetTexture = previous;
            RenderTexture.active = null;

            Directory.CreateDirectory(Path.GetDirectoryName(path) ?? "C:/tmp");
            File.WriteAllBytes(path, texture.EncodeToPNG());
            Object.DestroyImmediate(target);
            Object.DestroyImmediate(texture);

            // Undo the spawn: the scene on disk stays lean and the next capture starts clean.
            foreach (var identity in Object.FindObjectsByType<PlantIdentity>(
                         FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (identity != null) Object.DestroyImmediate(identity.gameObject);
            }

            Debug.Log($"[Capture] wrote {path}");
        }
    }
}
