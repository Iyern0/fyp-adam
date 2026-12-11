using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>One species row in <c>Resources/Garden/evidence.json</c>.</summary>
    [Serializable]
    public class EvidenceSpecies
    {
        public string id;
        public string malay;
        public string scientific;
        public string common;
        public string use;
        public string fact;
    }

    /// <summary>The text the evidence panels show. Loaded from Resources so no copy is hard-coded.</summary>
    [Serializable]
    public class EvidenceDocument
    {
        public string project_title;
        public string subtitle;
        public string method_heading;
        public string method_paragraph;
        public string budget_line;
        public EvidenceSpecies[] species = Array.Empty<EvidenceSpecies>();
    }

    /// <summary>
    /// Builds the in-world FYP evidence panels without any scene wiring: a title board at the
    /// entrance, one measured cost panel beside each bed's label post, and a method panel.
    /// The scene is rebuilt by the garden builder, so this object creates itself after the
    /// scene loads and reads everything else from Resources.
    /// </summary>
    [DefaultExecutionOrder(10000)]   // after GardenSpawner.Start, which fills the beds
    public class EvidencePanels : MonoBehaviour
    {
        const string EvidenceResource = "Garden/evidence";
        const string LayoutResource = "Garden/layout";

        const float MaxPanelWidth = 1.15f;   // hard cap: under 1.2 m
        const float EntranceHeight = 1.5f;   // eye height, metres
        const float BedPanelHeight = 1.45f;
        const float LabelBoardWidth = 1.10f; // GardenBuild.CreateLabelPost quad width
        const float BoardGap = 0.12f;

        static readonly string[] GrowthStages = { "seedling", "mature", "flowering" };

        readonly List<Panel> _panels = new List<Panel>();
        readonly List<Panel> _bedPanels = new List<Panel>();
        EvidenceDocument _document;
        bool _retriedBeds;

        /// <summary>
        /// Runs after the scene has loaded (before the first Start phase). The component's
        /// Start then runs after every default-order Start because of the execution order
        /// above, so GardenSpawner has already created the plants when costs are measured.
        /// </summary>
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BuildAfterSceneLoad()
        {
            if (UnityEngine.Object.FindFirstObjectByType<EvidencePanels>() != null) return;
            var host = new GameObject("EvidencePanels");
            host.AddComponent<EvidencePanels>();
        }

        void Start()
        {
            _document = LoadEvidence();
            if (_document == null)
            {
                BuildMissingDataPanel();
                return;
            }

            BuildTitlePanel();
            BuildMethodPanel();
            BuildBedPanels();

            // A defensive second pass: if the scene ever spawns its garden later than this
            // Start, the first pass has no plants and would report zero costs.
            if (!_retriedBeds && CountPlants() == 0)
            {
                _retriedBeds = true;
                StartCoroutine(RebuildBedsNextFrame());
            }
        }

        IEnumerator RebuildBedsNextFrame()
        {
            yield return null;
            ClearBedPanels();
            BuildBedPanels();
        }

        // ---------------------------------------------------------------- entrance panels

        void BuildTitlePanel()
        {
            // Above the walkway, 2.8 m ahead of the spawn: read on the first look without
            // blocking any bed behind it.
            // Hangs just inside the entrance and above the bed row, so it is the first thing read and
            // stops occluding the plants; sizes are world metres, not font points.
            var panel = CreatePanel("EvidenceTitle", new Vector3(0f, 2.05f, -4.9f), 0.090f, 0.055f);

            var body = new StringBuilder();
            if (!string.IsNullOrEmpty(_document.subtitle)) body.Append(_document.subtitle).Append("\n\n");

            var species = _document.species ?? Array.Empty<EvidenceSpecies>();
            for (var i = 0; i < species.Length; i++)
            {
                if (species[i] == null) continue;
                if (i > 0) body.Append('\n');
                body.Append("<b>").Append(species[i].malay).Append("</b>");
                if (!string.IsNullOrEmpty(species[i].common))
                    body.Append(" (").Append(species[i].common).Append(')');
                body.Append("  ·  <i>").Append(species[i].scientific).Append("</i>");
            }

            Show(panel, _document.project_title, body.ToString());
        }

        void BuildMethodPanel()
        {
            // Off the walkway on the left, deeper in, so it does not compete with the title.
            var panel = CreatePanel("EvidenceMethod", new Vector3(-2.55f, 1.62f, -4.05f), 0.070f, 0.042f);

            var body = new StringBuilder();
            body.Append(Wrap(_document.method_paragraph, 38));
            body.Append("\n\n<b>Budget gate</b>\n");
            body.Append(Wrap(_document.budget_line, 38));

            var heading = string.IsNullOrEmpty(_document.method_heading)
                ? "How the plants were built"
                : _document.method_heading;
            Show(panel, heading, body.ToString());
        }

        void BuildMissingDataPanel()
        {
            var panel = CreatePanel("EvidenceMissing", new Vector3(0f, EntranceHeight, -6f), 0.034f, 0.024f);
            Show(panel, "Evidence data missing",
                "Expected <b>Assets/Resources/Garden/evidence.json</b>.\n" +
                "The panels read their text from that file, not from this script.");
        }

        // ---------------------------------------------------------------- per-bed panels

        void BuildBedPanels()
        {
            var layout = LoadLayout();
            if (layout?.beds == null || layout.beds.Length == 0)
            {
                Debug.LogWarning($"[Evidence] no beds in Resources/{LayoutResource}.json");
                return;
            }

            var plants = UnityEngine.Object.FindObjectsByType<PlantIdentity>(FindObjectsSortMode.None);

            foreach (var bed in layout.beds)
            {
                if (bed == null) continue;

                var stats = MeasureBed(bed, layout, plants);
                if (stats.triangles == 0)
                    Debug.LogWarning($"[Evidence] no LOD0 geometry found for bed '{bed.id}'; showing planned plant counts only");
                var note = SpeciesFor(bed, layout);

                var heading = $"<b>{bed.label_my}</b>  ·  <i>{bed.label_en}</i>";
                var body = new StringBuilder();
                body.Append("LOD0: ").Append(stats.triangles.ToString("N0", CultureInfo.InvariantCulture))
                    .Append(" triangles  ·  ").Append(stats.drawCalls).Append(" draw calls\n");
                body.Append(stats.plants).Append(" plants\n");
                body.Append(stats.stages);

                if (note != null)
                {
                    body.Append("\n\n<i>Use</i>  ").Append(Wrap(note.use, 44));
                    body.Append("\n<i>Fact</i>  ").Append(Wrap(note.fact, 44));
                }

                var post = PostPosition(bed);
                var panel = CreatePanel($"EvidenceBed_{bed.id}",
                    new Vector3(post.x, BedPanelHeight, post.z), 0.070f, 0.042f);
                Show(panel, heading, body.ToString());
                _bedPanels.Add(panel);

                // Stand beside the 1.5 m name board, clear of it: half the board + half this
                // panel + a breathing gap, all measured, never guessed.
                var centreX = post.x + LabelBoardWidth * 0.5f + panel.width * 0.5f + BoardGap;
                panel.root.transform.position = new Vector3(centreX, BedPanelHeight, post.z);
            }
        }

        BedStats MeasureBed(BedPlan bed, GardenLayout layout, PlantIdentity[] plants)
        {
            var stats = new BedStats();
            var perStage = new Dictionary<string, int>();
            var planned = 0;

            foreach (var plan in layout.plants ?? Array.Empty<PlantPlanEntry>())
            {
                if (plan == null || plan.bed != bed.id) continue;
                planned += plan.count;
                if (string.IsNullOrEmpty(plan.stage)) continue;
                perStage.TryGetValue(plan.stage, out var count);
                perStage[plan.stage] = count + plan.count;
            }

            var halfX = SafeSize(bed.size, 0) * 0.5f + 0.5f;
            var halfZ = SafeSize(bed.size, 1) * 0.5f + 0.5f;
            var runtimePlants = 0;

            if (plants != null)
            {
                foreach (var plant in plants)
                {
                    if (plant == null) continue;
                    var position = plant.transform.position;
                    if (Mathf.Abs(position.x - SafeCenter(bed.center, 0)) > halfX) continue;
                    if (Mathf.Abs(position.z - SafeCenter(bed.center, 1)) > halfZ) continue;

                    runtimePlants++;
                    CountPlant(plant.transform, ref stats);
                }
            }

            stats.plants = runtimePlants > 0 ? runtimePlants : planned;
            stats.stages = StageLine(perStage);
            return stats;
        }

        /// <summary>
        /// Counts the LOD0 subtree only. LOD1/2/billboard sit in the same plant root but are
        /// not what the bed costs while the visitor stands beside it.
        /// </summary>
        static void CountPlant(Transform root, ref BedStats stats)
        {
            var lod0 = FindLod0(root);
            var filters = lod0 != null
                ? lod0.GetComponentsInChildren<MeshFilter>(true)
                : root.GetComponentsInChildren<MeshFilter>(true);

            foreach (var filter in filters)
            {
                if (filter == null) continue;
                var renderer = filter.GetComponent<MeshRenderer>();
                if (renderer == null) continue;
                if (lod0 == null && !renderer.enabled) continue;

                var mesh = filter.sharedMesh;
                if (mesh == null) continue;

                stats.renderers++;
                stats.triangles += TriangleCount(mesh);
                stats.drawCalls += Mathf.Max(1, mesh.subMeshCount);
            }
        }

        static Transform FindLod0(Transform root)
        {
            for (var i = 0; i < root.childCount; i++)
            {
                var child = root.GetChild(i);
                if (child.name == "LOD0") return child;
            }

            foreach (var child in root.GetComponentsInChildren<Transform>(true))
                if (child != root && child.name.StartsWith("LOD0", StringComparison.Ordinal))
                    return child;

            return null;
        }

        static int TriangleCount(Mesh mesh)
        {
            long indices = 0;
            for (var i = 0; i < mesh.subMeshCount; i++) indices += mesh.GetIndexCount(i);
            return (int)(indices / 3L);
        }

        EvidenceSpecies SpeciesFor(BedPlan bed, GardenLayout layout)
        {
            if (_document?.species == null) return null;

            string speciesId = null;
            foreach (var plan in layout.plants ?? Array.Empty<PlantPlanEntry>())
                if (plan != null && plan.bed == bed.id)
                {
                    speciesId = plan.species;
                    break;
                }

            if (string.IsNullOrEmpty(speciesId))
                speciesId = bed.id.EndsWith("-bed", StringComparison.Ordinal)
                    ? bed.id.Substring(0, bed.id.Length - 4)
                    : bed.id;

            foreach (var note in _document.species)
                if (note != null && note.id == speciesId) return note;

            return null;
        }

        static string StageLine(Dictionary<string, int> counts)
        {
            var text = new StringBuilder();
            foreach (var stage in GrowthStages)
            {
                if (!counts.TryGetValue(stage, out var count) || count <= 0) continue;
                if (text.Length > 0) text.Append("  ·  ");
                text.Append(stage).Append(' ').Append(count);
            }
            return text.Length > 0 ? text.ToString() : "3 growth stages";
        }

        /// <summary>
        /// The label post is a scene object, so use it when the scene has one; the formula is
        /// GardenBuild.CreateLabelPost's own placement (left-front corner of the bed) and is
        /// only a fallback for a scene built without posts.
        /// </summary>
        static Vector3 PostPosition(BedPlan bed)
        {
            var named = GameObject.Find($"LabelPost_{bed.id}");
            if (named != null)
            {
                var position = named.transform.position;
                return new Vector3(position.x, 0f, position.z);
            }

            return new Vector3(
                SafeCenter(bed.center, 0) - SafeSize(bed.size, 0) * 0.5f + 0.45f,
                0f,
                SafeCenter(bed.center, 1) - SafeSize(bed.size, 1) * 0.5f - 0.35f);
        }

        static float SafeCenter(float[] center, int index) =>
            center != null && center.Length > index ? center[index] : 0f;

        static float SafeSize(float[] size, int index) =>
            size != null && size.Length > index ? size[index] : 6f;

        // ---------------------------------------------------------------- panel construction

        Panel CreatePanel(string name, Vector3 position, float headingSize, float bodySize)
        {
            var root = new GameObject(name);
            root.transform.SetParent(transform, false);
            root.transform.position = position;
            root.transform.rotation = Quaternion.identity;

            var background = GameObject.CreatePrimitive(PrimitiveType.Quad);
            background.name = name + " Background";
            background.transform.SetParent(root.transform, false);
            background.transform.localPosition = Vector3.zero;
            background.transform.localRotation = Quaternion.identity;

            var collider = background.GetComponent<Collider>();
            if (collider != null) Destroy(collider);

            // Opaque pale board with dark glyphs: no transparency sorting to fight, and it reads at
            // 3 m in a headset the way a printed exhibition label does.
            var shader = Shader.Find("Sprites/Default") ?? Shader.Find("Unlit/Color");
            var material = new Material(shader) { color = new Color(0.95f, 0.94f, 0.90f, 1f) };
            background.GetComponent<MeshRenderer>().sharedMaterial = material;

            var panel = new Panel
            {
                root = root,
                background = background.transform,
                heading = MakeText(root.transform, "Heading", headingSize, new Color(0.10f, 0.11f, 0.08f)),
                body = MakeText(root.transform, "Body", bodySize, new Color(0.16f, 0.17f, 0.13f)),
            };

            _panels.Add(panel);
            return panel;
        }

        static TextMesh MakeText(Transform parent, string name, float characterSize, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);

            var mesh = go.AddComponent<TextMesh>();
            mesh.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            mesh.fontSize = 0;                 // font's own default size; world size comes from characterSize
            mesh.characterSize = characterSize;
            mesh.anchor = TextAnchor.UpperCenter;
            mesh.alignment = TextAlignment.Center;
            mesh.color = color;
            mesh.richText = true;
            go.GetComponent<MeshRenderer>().sharedMaterial = mesh.font.material;
            return mesh;
        }

        void Show(Panel panel, string heading, string body)
        {
            panel.heading.text = heading;
            panel.body.text = body;
            // Measure while the panel is active: bounds of an inactive object are zero, which
            // is how a panel ends up far too small for its own text.
            panel.root.SetActive(true);
            panel.Layout(MaxPanelWidth);
            var hb = panel.heading.GetComponent<Renderer>().bounds;
            Debug.Log($"[Panel] {panel.root.name} headLen={heading?.Length ?? -1} headBounds={hb.size} panel={panel.width:F2}x{panel.height:F2}");
        }

        static string Wrap(string text, int columns)
        {
            if (string.IsNullOrWhiteSpace(text)) return string.Empty;

            var lines = new List<string>();
            var line = new StringBuilder();
            foreach (var word in text.Split(' '))
            {
                if (word.Length == 0) continue;
                if (line.Length > 0 && line.Length + 1 + word.Length > columns)
                {
                    lines.Add(line.ToString());
                    line.Clear();
                }
                if (line.Length > 0) line.Append(' ');
                line.Append(word);
            }
            if (line.Length > 0) lines.Add(line.ToString());
            return string.Join("\n", lines);
        }

        void ClearBedPanels()
        {
            foreach (var panel in _bedPanels)
            {
                if (panel?.root == null) continue;
                panel.root.SetActive(false);
                Destroy(panel.root);
                _panels.Remove(panel);
            }
            _bedPanels.Clear();
        }

        static int CountPlants() =>
            UnityEngine.Object.FindObjectsByType<PlantIdentity>(FindObjectsSortMode.None).Length;

        static EvidenceDocument LoadEvidence()
        {
            var asset = Resources.Load<TextAsset>(EvidenceResource);
            if (asset == null)
            {
                Debug.LogError($"[Evidence] missing Resources/{EvidenceResource}.json");
                return null;
            }

            var document = JsonUtility.FromJson<EvidenceDocument>(asset.text);
            if (document == null) Debug.LogError($"[Evidence] could not parse Resources/{EvidenceResource}.json");
            return document;
        }

        static GardenLayout LoadLayout()
        {
            var asset = Resources.Load<TextAsset>(LayoutResource);
            if (asset == null)
            {
                Debug.LogError($"[Evidence] missing Resources/{LayoutResource}.json");
                return null;
            }
            return JsonUtility.FromJson<GardenLayout>(asset.text);
        }

        /// <summary>Runtime hook for debugging in the editor; also rebuilds the entrance panels.</summary>
        [ContextMenu("Rebuild evidence panels")]
        public void Rebuild()
        {
            foreach (var panel in _panels)
            {
                if (panel?.root == null) continue;
                panel.root.SetActive(false);
                Destroy(panel.root);
            }
            _panels.Clear();
            _bedPanels.Clear();

            _document = LoadEvidence();
            if (_document == null)
            {
                BuildMissingDataPanel();
                return;
            }

            BuildTitlePanel();
            BuildMethodPanel();
            BuildBedPanels();
        }

        struct BedStats
        {
            public int plants;
            public int triangles;
            public int drawCalls;
            public int renderers;
            public string stages;
        }

        sealed class Panel
        {
            public GameObject root;
            public Transform background;
            public TextMesh heading;
            public TextMesh body;
            public float width;
            public float height;

            /// <summary>
            /// Fit the quad to the measured TextMeshes rather than guessing a size, and scale the
            /// text down if the measured line is wider than the panel cap.
            /// </summary>
            public void Layout(float maxWidth)
            {
                const float padX = 0.05f;
                const float padY = 0.035f;
                const float gap = 0.025f;

                var headingRenderer = heading.GetComponent<Renderer>();
                var bodyRenderer = body.GetComponent<Renderer>();
                var headingSize = headingRenderer.bounds.size;
                var bodySize = bodyRenderer.bounds.size;

                if (headingSize.sqrMagnitude < 1e-8f || bodySize.sqrMagnitude < 1e-8f)
                {
                    width = Mathf.Min(maxWidth, 1.0f);
                    height = 0.5f;
                    background.localScale = new Vector3(width, height, 1f);
                    background.localPosition = Vector3.zero;
                    heading.transform.localPosition = new Vector3(0f, height * 0.5f - padY, -0.03f);
                    body.transform.localPosition = new Vector3(0f, 0.02f, -0.02f);
                    return;
                }

                var availableWidth = maxWidth - padX * 2f;
                var contentWidth = Mathf.Max(headingSize.x, bodySize.x);
                var scale = contentWidth > availableWidth ? availableWidth / contentWidth : 1f;

                heading.transform.localScale = Vector3.one * scale;
                body.transform.localScale = Vector3.one * scale;

                // Re-read bounds after scaling so the quad matches the text it now holds.
                headingSize = headingRenderer.bounds.size;
                bodySize = bodyRenderer.bounds.size;

                width = Mathf.Min(maxWidth, Mathf.Max(headingSize.x, bodySize.x) + padX * 2f);
                height = headingSize.y + gap + bodySize.y + padY * 2f;

                background.localScale = new Vector3(width, height, 1f);
                background.localPosition = Vector3.zero;

                var top = height * 0.5f - padY;
                heading.transform.localPosition = new Vector3(0f, top - 0.01f, -0.03f);
                body.transform.localPosition = new Vector3(0f, top - headingSize.y - gap, -0.02f);
            }
        }
    }
}
