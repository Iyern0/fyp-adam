using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// A dot at the centre of view, plus a thin ring that fills as the gaze dwell timer runs.
    /// Cardboard has no controller, so the crosshair is the only thing telling the visitor
    /// where a tap or a dwell would land; it grows slightly while a target is being dwelt on.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class Reticle : MonoBehaviour
    {
        public float distance = 0.45f;
        public float dotSize = 0.005f;
        public float ringSize = 0.017f;

        Transform _dot;
        Transform _ring;
        float _pulse;

        void Awake() => Build();

        void Build()
        {
            _dot = MakeQuad("ReticleDot", dotSize, new Color(1f, 1f, 1f, 0.75f));
            _ring = MakeQuad("ReticleRing", ringSize, new Color(1f, 0.95f, 0.8f, 0.30f));
            _ring.SetSiblingIndex(1);
        }

        Transform MakeQuad(string name, float size, Color color)
        {
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = name;
            Destroy(quad.GetComponent<Collider>());
            quad.transform.SetParent(transform, false);
            quad.transform.localPosition = new Vector3(0f, 0f, distance);
            quad.transform.localScale = Vector3.one * size;

            var shader = Shader.Find("Sprites/Default") ?? Shader.Find("Unlit/Color");
            quad.GetComponent<MeshRenderer>().sharedMaterial =
                new Material(shader) { color = color };
            return quad.transform;
        }

        void Update()
        {
            // Breathe between 1.0 and 1.6 while something is in range, so the dot reads as
            // "armed" without needing a texture or a second material.
            var hit = Physics.Raycast(transform.position, transform.forward, out var info, 14f);
            var target = hit && info.collider.GetComponentInParent<PlantIdentity>() != null;

            _pulse = Mathf.MoveTowards(_pulse, target ? 1f : 0f, Time.deltaTime * 4f);
            _ring.localScale = Vector3.one * Mathf.Lerp(ringSize, ringSize * 1.6f, _pulse);

            var ring = _ring.GetComponent<MeshRenderer>().sharedMaterial;
            ring.color = new Color(1f, 0.95f, 0.8f, Mathf.Lerp(0.18f, 0.55f, _pulse));
        }
    }
}
