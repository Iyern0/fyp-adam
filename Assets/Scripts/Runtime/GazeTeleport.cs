using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>Marks a collider (the ground) as a legal teleport destination.</summary>
    public class TeleportTarget : MonoBehaviour { }

    /// <summary>
    /// Dwell-to-teleport. A gaze held on a <see cref="TeleportTarget"/> for
    /// <see cref="dwellSeconds"/> moves the rig there; letting go resets the dwell.
    /// Deliberately 3-DoF friendly: no controllers, no sticks, works with Cardboard.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class GazeTeleport : MonoBehaviour
    {
        public float dwellSeconds = 1.1f;
        public float maxDistance = 40f;
        public float reticleSize = 0.11f;
        public Transform rigRoot;

        Camera _camera;
        Transform _reticle;
        float _dwell;
        Vector3 _target;
        bool _locked;

        void Awake()
        {
            _camera = GetComponent<Camera>();
            if (rigRoot == null) rigRoot = transform.root;
            _reticle = CreateReticle();
        }

        Transform CreateReticle()
        {
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "GazeReticle";
            Destroy(quad.GetComponent<Collider>());

            var shader = Shader.Find("Unlit/Color");
            if (shader != null)
            {
                var mat = new Material(shader) { color = new Color(0.95f, 0.95f, 0.85f, 0.75f) };
                quad.GetComponent<MeshRenderer>().sharedMaterial = mat;
            }

            quad.transform.localScale = Vector3.one * reticleSize;
            quad.SetActive(false);
            return quad.transform;
        }

        void Update()
        {
            _locked = false;
            _reticle.gameObject.SetActive(false);

            var ray = new Ray(_camera.transform.position, _camera.transform.forward);
            if (Physics.Raycast(ray, out var hit, maxDistance))
            {
                var target = hit.collider.GetComponent<TeleportTarget>();
                if (target != null)
                {
                    _locked = true;
                    _target = hit.point;
                    _reticle.position = hit.point + Vector3.up * 0.01f;
                    _reticle.rotation = Quaternion.Euler(90f, 0f, 0f);
                    _reticle.gameObject.SetActive(true);

                    var t = Mathf.Clamp01(_dwell / dwellSeconds);
                    _reticle.localScale = Vector3.one * Mathf.Lerp(reticleSize * 0.35f, reticleSize, t);

                    _dwell += Time.deltaTime;
                    if (_dwell >= dwellSeconds)
                    {
                        TeleportTo(_target);
                        _dwell = 0f;
                    }
                }
            }

            if (!_locked) _dwell = 0f;
        }

        public void TeleportTo(Vector3 point)
        {
            if (rigRoot == null) return;
            var position = rigRoot.position;
            rigRoot.position = new Vector3(point.x, point.y, point.z);
            Debug.Log($"[Garden] teleported {Vector3.Distance(position, rigRoot.position):F1} m");
        }
    }
}
