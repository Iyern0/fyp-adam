using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>Identifies a plant instance for the info card and the budget report.</summary>
    public class PlantIdentity : MonoBehaviour
    {
        public string species;
        public string commonName;
    }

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

        Camera _camera;
        GameObject _card;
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
            _card.transform.localPosition = new Vector3(0f, -0.30f, 1.10f);
            _card.transform.localRotation = Quaternion.identity;

            var background = GameObject.CreatePrimitive(PrimitiveType.Quad);
            background.name = "CardBackground";
            background.transform.SetParent(_card.transform, false);
            background.transform.localPosition = new Vector3(0f, 0f, 0.02f);
            background.transform.localScale = new Vector3(1.35f, 0.46f, 1f);
            Destroy(background.GetComponent<Collider>());

            var shader = Shader.Find("Sprites/Default") ?? Shader.Find("Unlit/Color");
            var material = new Material(shader) { color = new Color(0.03f, 0.06f, 0.04f, 0.85f) };
            background.GetComponent<MeshRenderer>().sharedMaterial = material;

            _title = MakeText("Title", new Vector3(0f, 0.120f, 0.01f), 0.021f);
            _body = MakeText("Body", new Vector3(0f, 0.010f, 0.01f), 0.016f);
        }

        TextMesh MakeText(string name, Vector3 position, float characterSize)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_card.transform, false);
            go.transform.localPosition = position;

            var mesh = go.AddComponent<TextMesh>();
            mesh.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            mesh.fontSize = 64;
            mesh.characterSize = characterSize;
            mesh.anchor = TextAnchor.UpperCenter;
            mesh.alignment = TextAlignment.Center;
            mesh.color = new Color(0.95f, 0.96f, 0.92f);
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
            _title.text = info == null
                ? commonName
                : $"{info.name_my}  -  {info.name_en}";
            var malay = info?.about_my ?? "";
            var english = info?.about_en ?? "";
            _body.text = $"{malay}\n{english}\n<i>{species}</i>";
            _card.SetActive(true);
        }

        /// <summary>Used by the editor capture tool to render the card for review.</summary>
        public void Preview(string species, string commonName) => Show(species, commonName);

        void Hide()
        {
            if (_card != null) _card.SetActive(false);
        }
    }
}
