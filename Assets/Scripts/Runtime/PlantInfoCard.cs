using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Gaze at a plant for <see cref="dwellSeconds"/> and a bilingual card appears just
    /// below the visitor's eyeline. Built from a quad plus TextMesh so the project needs
    /// no UI package, and it renders identically in a headset and in a desktop window.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class PlantInfoCard : MonoBehaviour
    {
        public float dwellSeconds = 0.9f;
        public float maxDistance = 14f;
        public int wrapColumns = 34;

        Camera _camera;
        BillboardFaceCamera _billboard;
        bool _worldAnchored;
        Vector3 _anchor;
        GameObject _card;
        Transform _background;
        TextMesh _title;
        TextMesh _body;
        float _dwell;
        string _current;

        void Awake()
        {
            _camera = GetComponent<Camera>();
            Build();
            Hide();
        }

        /// <summary>
        /// Editor captures open the scene without play mode, so Awake never runs and every
        /// reference here is null. The capture tool calls this before showing a card.
        /// </summary>
        public void BuildNow()
        {
            if (_card != null) return;
            if (_camera == null) _camera = GetComponent<Camera>();
            Build();
            Hide();
        }

        void Build()
        {
            _card = new GameObject("InfoCard");
            _card.transform.SetParent(transform, false);
            _card.transform.localPosition = new Vector3(0f, -0.26f, 1.10f);
            _card.transform.localRotation = Quaternion.identity;

            var background = GameObject.CreatePrimitive(PrimitiveType.Quad);
            background.name = "CardBackground";
            background.transform.SetParent(_card.transform, false);
            background.transform.localPosition = new Vector3(0f, 0f, 0.02f);
            Destroy(background.GetComponent<Collider>());

            var shader = Shader.Find("Sprites/Default") ?? Shader.Find("Unlit/Color");
            var material = new Material(shader) { color = new Color(0.03f, 0.06f, 0.04f, 0.88f) };
            background.GetComponent<MeshRenderer>().sharedMaterial = material;
            _background = background.transform;

            _title = MakeText("Title", 0.024f, new Color(1f, 0.97f, 0.88f));
            _body = MakeText("Body", 0.017f, new Color(0.93f, 0.95f, 0.90f));

            // A world-anchored card must turn to the visitor; a head-locked one is already square on.
            _billboard = _card.AddComponent<BillboardFaceCamera>();
            _billboard.enabled = false;
        }

        TextMesh MakeText(string name, float characterSize, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_card.transform, false);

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

        void Update()
        {
            var ray = new Ray(_camera.transform.position, _camera.transform.forward);
            PlantIdentity plant = null;
            if (Physics.Raycast(ray, out var hit, maxDistance))
                plant = hit.collider.GetComponentInParent<PlantIdentity>();
            else
                hit = default;

            if (plant == null)
            {
                _dwell = 0f;
                _current = null;
                Hide();
                return;
            }

            if (_current != plant.species)
            {
                _dwell = 0f;
                _current = plant.species;
            }

            _dwell += Time.deltaTime;
            if (_dwell >= dwellSeconds) ShowAt(plant.species, plant.commonName, plant.stage, hit.point);

            // A card left hanging behind the visitor, or one they walked away from, is noise.
            if (_worldAnchored && IsVisible)
            {
                var toCard = _card.transform.position - _camera.transform.position;
                var lookingAway = Vector3.Dot(_camera.transform.forward, toCard.normalized) < 0.25f;
                if (lookingAway || toCard.magnitude > maxDistance * 0.5f) Hide();
            }
        }

        /// <summary>
        /// Open the card in the world beside the plant the visitor looked at, not glued to their
        /// face: turn your head and it stays where the plant is, which is what makes it read as
        /// a label on that plant rather than as a HUD.
        /// </summary>
        public void ShowAt(string species, string commonName, string stage, Vector3 worldPoint)
        {
            _anchor = worldPoint;
            _worldAnchored = true;
            Show(species, commonName, stage);
            PlaceInWorld();
        }

        void PlaceInWorld()
        {
            if (!_worldAnchored || _card == null) return;

            _card.transform.SetParent(null, true);
            var toVisitor = _camera.transform.position - _anchor;
            toVisitor.y = 0f;
            if (toVisitor.sqrMagnitude < 0.01f) toVisitor = Vector3.back;
            var spot = _anchor + toVisitor.normalized * 0.45f;
            spot.y = 1.45f;                       // eye height, always, however tall the plant is
            _card.transform.position = spot;
            // Face away from the visitor so the card quad's front, and its text, faces them.
            _card.transform.rotation = Quaternion.LookRotation(spot - _camera.transform.position, Vector3.up);
            _billboard.enabled = true;
        }

        void Unanchor()
        {
            if (!_worldAnchored) return;
            _worldAnchored = false;
            if (_billboard != null) _billboard.enabled = false;
            if (_card != null)
            {
                _card.transform.SetParent(transform, false);
                _card.transform.localPosition = new Vector3(0f, -0.26f, 1.10f);
                _card.transform.localRotation = Quaternion.identity;
            }
        }

        public bool IsVisible => _card != null && _card.activeSelf;

        public string LastSpecies { get; private set; }
        public string LastStage { get; private set; }

        public void Show(string species, string commonName)
        {
            LastSpecies = species;
            var info = PlantLibrary.Info(species);
            _title.text = info == null ? commonName : $"{info.name_my}  -  {info.name_en}";
            _body.text = Wrap(info?.about_my ?? "", info?.about_en ?? "", species);

            // Measure while the card is visible: renderer bounds of an inactive object are zero,
            // which is exactly how a panel ends up far too small for its own text.
            _card.SetActive(true);
            Layout();
        }

        public void Show(string species, string commonName, string stage)
        {
            LastStage = stage;
            Show(species, commonName);
        }

        public void Hide()
        {
            if (_card != null) _card.SetActive(false);
            Unanchor();
        }

        /// <summary>Used by the editor capture tool to render the card for review.</summary>
        public void Preview(string species, string commonName) => Show(species, commonName);

        /// <summary>
        /// Fit the panel to the text instead of guessing: a fixed 1.35 x 0.46 m quad clipped
        /// both paragraphs on the first run, so measure the two TextMeshes and size around them.
        /// </summary>
        void Layout()
        {
            var titleBounds = _title.GetComponent<Renderer>().bounds.size;
            var bodyBounds = _body.GetComponent<Renderer>().bounds.size;
            if (titleBounds.sqrMagnitude < 1e-6f || bodyBounds.sqrMagnitude < 1e-6f)
            {
                // Nothing measured - fall back to a size that fits the worst paragraph rather
                // than to the minimum, so the fallback is readable instead of clipped.
                _background.localScale = new Vector3(1.10f, 0.62f, 1f);
                _title.transform.localPosition = new Vector3(0f, 0.24f, 0.01f);
                _body.transform.localPosition = new Vector3(0f, 0.13f, 0.01f);
                return;
            }

            const float padX = 0.06f;
            const float padY = 0.04f;
            var width = Mathf.Max(titleBounds.x, bodyBounds.x, 0.5f) + padX * 2f;
            var height = titleBounds.y + bodyBounds.y + padY * 3f;

            _background.localScale = new Vector3(width, height, 1f);

            var top = height * 0.5f - padY;
            _title.transform.localPosition = new Vector3(0f, top, 0.01f);
            _body.transform.localPosition = new Vector3(0f, top - titleBounds.y - padY * 0.5f, 0.01f);
        }

        string Wrap(string malay, string english, string species)
        {
            var text = new StringBuilder();
            text.Append(WrapParagraph(malay));
            text.Append('\n').Append(WrapParagraph(english));
            text.Append($"\n<i>{species}</i>");
            return text.ToString();
        }

        string WrapParagraph(string paragraph)
        {
            if (string.IsNullOrWhiteSpace(paragraph)) return "";

            var lines = new List<string>();
            var line = new StringBuilder();
            foreach (var word in paragraph.Split(' '))
            {
                if (line.Length > 0 && line.Length + 1 + word.Length > wrapColumns)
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

    }
}
