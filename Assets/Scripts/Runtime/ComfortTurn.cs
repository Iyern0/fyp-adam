using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Snap turning in 30 degree steps. Cardboard has no stick, so the desktop harness gets the
    /// arrow keys and a headset would pass a stick flick into Turn(). Deliberately not smooth:
    /// continuous yaw is the fastest way to make a phone-based viewer feel wrong.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public class ComfortTurn : MonoBehaviour
    {
        public Transform rigRoot;
        public float stepDegrees = 30f;
        public float cooldown = 0.18f;

        float _next;

        void Update()
        {
            if (Time.time < _next) return;

            var direction = 0f;
            if (Input.GetKey(KeyCode.LeftArrow)) direction = -1f;
            else if (Input.GetKey(KeyCode.RightArrow)) direction = 1f;

            if (direction == 0f) return;

            _next = Time.time + cooldown;
            Turn(direction * stepDegrees);
        }

        /// <summary>Turn the visitor in place around the eye, not around the rig origin.</summary>
        public void Turn(float degrees)
        {
            if (rigRoot == null || Mathf.Approximately(degrees, 0f)) return;
            rigRoot.RotateAround(transform.position, Vector3.up, degrees);
        }
    }
}
