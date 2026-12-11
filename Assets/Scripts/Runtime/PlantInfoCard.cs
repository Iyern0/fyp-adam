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
        public int wrapColumns = 46;

        Camera _camera;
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

            _title = MakeText("Title", 0.030f, new Color(1f, 0.97f, 0.88f));
            _body = MakeText("Body", 0.022f, new Color(0.93f, 0.95f, 0.90f));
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
            if (_dwell >= dwellSeconds) Show(plant.species, plant.commonName);
        }

        public void Show(string species, string commonName)
        {
            var info = PlantLibrary.Info(species);
            _title.text = info == null ? commonName : $"{info.name_my}  -  {info.name_en}";
            _body.text = Wrap(info?.about_my ?? "", info?.about_en ?? "", species);
            Layout();
            _card.SetActive(true);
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

        void Hide()
        {
            if (_card != null) _card.SetActive(false);
        }
    }
}
