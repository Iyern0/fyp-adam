using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// The one button a Cardboard viewer has: a screen tap. Tap confirms whatever the reticle
    /// is on (open the plant card, or land the teleport); holding it for three seconds recentres
    /// the visitor at the nearest bed's landing mark, facing that bed. The hold is the escape
    /// hatch — without it a visitor who teleports into an awkward spot has no way back out.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class ViewerButton : MonoBehaviour
    {
        public Transform rigRoot;
        public PlantInfoCard card;
        public GazeTeleport teleport;
        public float maxDistance = 14f;
        public float recenterHold = 3f;

        BedPlan[] _beds;
        float _held;
        bool _recentred;

        void Start()
        {
            XrDetection.Report();
            _beds = LoadBeds();
        }

        void Update()
        {
            var down = Input.GetMouseButton(0) || Input.GetKey(KeyCode.Space);

            if (down)
            {
                _held += Time.deltaTime;
                if (!_recentred && _held >= recenterHold)
                {
                    _recentred = true;
                    Recenter();
                }
                return;
            }

            if (_held > 0f && !_recentred) Confirm();
            _held = 0f;
            _recentred = false;
        }

        /// <summary>Tap: whichever target the reticle is on gets the action that fits it.</summary>
        public void Confirm()
        {
            if (!Physics.Raycast(transform.position, transform.forward, out var hit, maxDistance))
                return;

            var plant = hit.collider.GetComponentInParent<PlantIdentity>();
            if (plant != null)
            {
                if (card != null) card.ShowAt(plant.species, plant.commonName, plant.stage, hit.point);
                Debug.Log($"[Input] confirmed {plant.species}/{plant.stage}");
                return;
            }

            if (hit.collider.GetComponentInParent<TeleportTarget>() != null && teleport != null)
            {
                teleport.TeleportTo(hit.point);
                Debug.Log("[Input] confirmed teleport");
            }
        }

        /// <summary>Three second hold: back to the nearest landing mark, facing its bed.</summary>
        public void Recenter()
        {
            if (rigRoot == null)
            {
                Debug.LogWarning("[Input] recentre with no rig root");
                return;
            }

            BedPlan nearest = null;
            var best = float.MaxValue;
            var here = new Vector2(rigRoot.position.x, rigRoot.position.z);
            if (_beds != null)
            {
                foreach (var bed in _beds)
                {
                    var at = new Vector2(bed.stand[0], bed.stand[1]);
                    var distance = Vector2.Distance(here, at);
                    if (distance < best)
                    {
                        best = distance;
                        nearest = bed;
                    }
                }
            }

            if (nearest == null)
            {
                Debug.LogWarning("[Input] recentre found no bed, staying put");
                return;
            }

            rigRoot.position = new Vector3(nearest.stand[0], 0f, nearest.stand[1]);
            var look = new Vector3(nearest.center[0], 0f, nearest.center[1]) - rigRoot.position;
            if (look.sqrMagnitude > 0.001f) rigRoot.rotation = Quaternion.LookRotation(look, Vector3.up);

            transform.localRotation = Quaternion.identity;
            if (card != null) card.Hide();

            Debug.Log($"[Input] recentred at {nearest.id} ({best:F1} m away)");
        }

        static BedPlan[] LoadBeds()
        {
            var asset = Resources.Load<TextAsset>("Garden/layout");
            if (asset == null)
            {
                Debug.LogWarning("[Input] no layout in Resources, recentre unavailable");
                return null;
            }
            return JsonUtility.FromJson<GardenLayout>(asset.text)?.beds;
        }
    }
}
