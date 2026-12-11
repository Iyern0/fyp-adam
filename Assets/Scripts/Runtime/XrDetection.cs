using UnityEngine;
using UnityEngine.XR;

namespace MalaysianGarden
{
    /// <summary>
    /// Which input path is live. Cardboard in a viewer and the desktop simulator must never
    /// run at the same time: the simulator moves the camera directly, which would fight the
    /// headset pose, so the two paths are gated here and the choice is logged once.
    /// </summary>
    public static class XrDetection
    {
        public static bool HeadsetActive => XRSettings.isDeviceActive;

        public static string Path =>
            HeadsetActive ? $"vr:{XRSettings.loadedDeviceName}" : "desktop";

        public static void Report()
        {
            Debug.Log($"[Input] path={Path} shadowResolution={QualitySettings.shadowResolution}");
        }
    }
}
