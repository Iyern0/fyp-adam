using System;
using System.IO;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Batch-friendly proof that the built player actually renders: waits a couple of
    /// seconds, writes a PNG, then quits if asked. Driven by command-line flags so the
    /// normal launch stays untouched.
    ///
    ///   Garden.exe -shot C:/tmp/shot.png -shot-delay 2.5 -quit-after 4
    /// </summary>
    public class StartupScreenshot : MonoBehaviour
    {
        string _path;
        float _delay;
        float _quitAfter;
        bool _taken;

        void Start()
        {
            var args = Environment.GetCommandLineArgs();
            _path = Arg(args, "-shot");
            if (string.IsNullOrEmpty(_path))
            {
                enabled = false;
                return;
            }

            _delay = Parse(Arg(args, "-shot-delay"), 2.5f);
            _quitAfter = Parse(Arg(args, "-quit-after"), 0f);
            Debug.Log($"[Shot] armed path={_path} delay={_delay}s quit={_quitAfter}s");
        }

        void Update()
        {
            if (!_taken && Time.timeSinceLevelLoad >= _delay)
            {
                _taken = true;
                Directory.CreateDirectory(Path.GetDirectoryName(_path) ?? ".");
                ScreenCapture.CaptureScreenshot(_path);
                Debug.Log($"[Shot] wrote {_path}");
            }

            if (_quitAfter > 0f && Time.timeSinceLevelLoad >= _quitAfter)
            {
                Debug.Log("[Shot] quitting");
                Application.Quit();
            }
        }

        static string Arg(string[] args, string flag)
        {
            for (var i = 0; i < args.Length - 1; i++)
                if (args[i] == flag) return args[i + 1];
            return null;
        }

        static float Parse(string value, float fallback) =>
            float.TryParse(value, System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out var parsed) ? parsed : fallback;
    }
}
