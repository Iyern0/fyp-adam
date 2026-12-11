using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// A dot at the centre of view, on a dark halo, inside a thin ring that grows while a target
    /// is being dwelt on. Cardboard has no controller, so the crosshair is the only thing telling
    /// the visitor where a tap or a dwell would land. Circles, not quads: a square crosshair is the
    /// one shape that reads as a bug rather than as a reticle.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class Reticle : MonoBehaviour
    {
        public float distance = 0.45f;
        public float dotDiameter = 0.006f;
        public float ringDiameter = 0.024f;

        Transform _dot;
        Transform _ring;
        float _pulse;

        static Mesh _disc;
        static Mesh _annulus;

        void Awake() => Build();

        /// <summary>
        /// Editor captures open the scene without entering play mode, so Awake never runs and the
        /// reticle would be missing from every still. This lets the capture tool build it on demand.
        /// </summary>
        public void BuildNow()
        {
            if (_dot == null) Build();
        }

        void Build()
        {
            // Dark halo first: a light dot alone vanishes against a bright sky, a dark ring alone
            // vanishes against foliage, so the dot sits on a shadow that works against both.
            Add("ReticleHalo", ringDiameter * 1.2f, Disc(), new Color(0f, 0f, 0f, 0.55f), 0.0008f);
            // A pale ring alone disappears on pale ground and on bright leaves, so put a dark
            // band just outside it: the pair stays visible whatever is behind.
            Add("ReticleRingEdge", ringDiameter * 1.16f, Annulus(), new Color(0f, 0f, 0f, 0.55f), 0.0002f);
            _ring = Add("ReticleRing", ringDiameter, Annulus(), new Color(1f, 0.97f, 0.86f, 0.45f), 0f);
            _dot = Add("ReticleDot", dotDiameter, Disc(), new Color(1f, 1f, 1f, 0.85f), 0f);
        }

        Transform Add(string name, float diameter, Mesh mesh, Color color, float zOffset)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, 0f, distance + zOffset);
            go.transform.localScale = Vector3.one * (diameter * 0.5f);   // meshes are unit radius

            go.AddComponent<MeshFilter>().sharedMesh = mesh;

            var shader = Shader.Find("Sprites/Default") ?? Shader.Find("Unlit/Color");
            var material = new Material(shader) { color = color };
            go.AddComponent<MeshRenderer>().sharedMaterial = material;
            return go.transform;
        }

        /// <summary>Filled unit circle in the XY plane; scale sets the diameter.</summary>
        static Mesh Disc()
        {
            if (_disc != null) return _disc;
            _disc = Radius(new float[] { 0f }, 1f, 32, "reticle_disc");
            return _disc;
        }

        /// <summary>Unit annulus, 14% of the radius thick.</summary>
        static Mesh Annulus()
        {
            if (_annulus != null) return _annulus;
            _annulus = Radius(new float[] { 0.86f }, 1f, 32, "reticle_ring");
            return _annulus;
        }

        /// <summary>Ring geometry between each inner radius and the outer radius given.</summary>
        static Mesh Radius(float[] inners, float outer, int segments, string name)
        {
            var inner = inners[0];
            var vertices = new Vector3[segments * 2];
            var triangles = new int[segments * 6];

            for (var i = 0; i < segments; i++)
            {
                var angle = i * Mathf.PI * 2f / segments;
                var direction = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                vertices[i * 2] = new Vector3(direction.x * inner, direction.y * inner, 0f);
                vertices[i * 2 + 1] = new Vector3(direction.x * outer, direction.y * outer, 0f);

                var next = (i + 1) % segments;
                triangles[i * 6 + 0] = i * 2;
                triangles[i * 6 + 1] = next * 2 + 1;
                triangles[i * 6 + 2] = i * 2 + 1;
                triangles[i * 6 + 3] = i * 2;
                triangles[i * 6 + 4] = next * 2;
                triangles[i * 6 + 5] = next * 2 + 1;
            }

            var mesh = new Mesh { name = name };
            mesh.vertices = vertices;
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        void Update()
        {
            var hit = Physics.Raycast(transform.position, transform.forward, out var info, 14f);
            var target = hit && info.collider.GetComponentInParent<PlantIdentity>() != null;

            _pulse = Mathf.MoveTowards(_pulse, target ? 1f : 0f, Time.deltaTime * 4f);
            if (_ring != null)
            {
                var size = Mathf.Lerp(ringDiameter, ringDiameter * 1.3f, _pulse) * 0.5f;
                _ring.localScale = new Vector3(size, size, 1f);
            }

            if (_ring != null)
            {
                var ring = _ring.GetComponent<MeshRenderer>().sharedMaterial;
                ring.color = new Color(1f, 0.97f, 0.86f, Mathf.Lerp(0.40f, 0.80f, _pulse));
            }
        }
    }
}
