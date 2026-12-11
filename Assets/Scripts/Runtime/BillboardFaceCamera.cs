using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Turns the billboard LOD toward the visitor every frame. Cheap enough for a few
    /// dozen quads and it removes the "flat card seen edge-on" problem.
    /// </summary>
    public class BillboardFaceCamera : MonoBehaviour
    {
        public bool flip;

        void LateUpdate()
        {
            var camera = Camera.main;
            if (camera == null) return;

            var forward = camera.transform.rotation * (flip ? Vector3.back : Vector3.forward);
            var up = camera.transform.rotation * Vector3.up;
            transform.LookAt(transform.position + forward, up);
        }
    }
}
