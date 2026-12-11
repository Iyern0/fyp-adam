using UnityEngine;
using UnityEngine.XR;

namespace MalaysianGarden
{
    /// <summary>
    /// Stand-in for a Cardboard head on a desktop build: mouse look + WASD.
    /// The gaze and teleport code paths stay exactly the ones the phone build uses,
    /// so the interaction is testable on Windows before an APK exists.
    /// Disables itself the moment a real XR device is active.
    /// </summary>
    public class DesktopRigSimulator : MonoBehaviour
    {
        public Camera view;
        public float lookSensitivity = 2.4f;
        public float walkSpeed = 1.9f;
        public float runSpeed = 3.6f;

        float _yaw;
        float _pitch;

        void Awake()
        {
            // A headset pose drives the camera; moving it from here as well would fight it.
            if (XrDetection.HeadsetActive)
            {
                Debug.Log("[Input] desktop simulator disabled, headset is active");
                enabled = false;
                return;
            }

            if (view == null) view = GetComponentInChildren<Camera>();
            _yaw = transform.eulerAngles.y;
            if (view != null) _pitch = Mathf.DeltaAngle(0f, view.transform.localEulerAngles.x);
        }

        void Update()
        {
            if (XRSettings.isDeviceActive) return;

            // Follow the rig's current facing instead of owning it, otherwise this line would
            // silently undo a snap turn (or a recentre) on the next frame.
            _yaw = transform.eulerAngles.y + Input.GetAxis("Mouse X") * lookSensitivity;
            _pitch = Mathf.Clamp(_pitch - Input.GetAxis("Mouse Y") * lookSensitivity, -80f, 80f);
            transform.rotation = Quaternion.Euler(0f, _yaw, 0f);
            if (view != null) view.transform.localRotation = Quaternion.Euler(_pitch, 0f, 0f);

            var speed = Input.GetKey(KeyCode.LeftShift) ? runSpeed : walkSpeed;
            var move = new Vector3(Input.GetAxisRaw("Horizontal"), 0f, Input.GetAxisRaw("Vertical"));
            if (move.sqrMagnitude > 0.001f)
                transform.position += transform.TransformDirection(move.normalized) * (speed * Time.deltaTime);

            if (Input.GetKeyDown(KeyCode.Escape)) Application.Quit();
        }
    }
}
