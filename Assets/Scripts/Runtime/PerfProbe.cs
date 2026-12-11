using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Frame-time evidence for the desktop build. Exists because the perf budget document
    /// could only cite triangle and draw-call counts; those are a proxy, never a frame rate.
    ///
    /// Runs only when the player is launched with <c>-perf &lt;seconds&gt;</c>, so a normal
    /// demo session is untouched. The number it prints is DX11 on a desktop GPU and says
    /// nothing about a phone — the log line labels it that way on purpose.
    /// </summary>
    public sealed class PerfProbe : MonoBehaviour
    {
        const float WarmupSeconds = 2f;

        static bool _bootstrapped;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Bootstrap()
        {
            if (_bootstrapped) return;
            var seconds = WindowSeconds();
            if (seconds <= 0f) return;
            _bootstrapped = true;
            var host = new GameObject("PerfProbe");
            host.AddComponent<PerfProbe>()._window = seconds;
        }

        static float WindowSeconds()
        {
            var args = Environment.GetCommandLineArgs();
            for (var i = 0; i < args.Length - 1; i++)
            {
                if (!string.Equals(args[i], "-perf", StringComparison.OrdinalIgnoreCase)) continue;
                float seconds;
                if (float.TryParse(args[i + 1], NumberStyles.Float, CultureInfo.InvariantCulture, out seconds))
                    return Mathf.Clamp(seconds, 1f, 120f);
            }
            return 0f;
        }

        const float HitchMilliseconds = 250f;

        float _window;
        float _elapsed;
        int _hitches;
        readonly List<float> _samples = new List<float>(2048);
        bool _done;

        void Update()
        {
            if (_done) return;

            _elapsed += Time.unscaledDeltaTime;
            if (_elapsed < WarmupSeconds) return;

            // A single 2.6 s stall on the first frames after warmup drags the mean and tells
            // the reader nothing about the running cost, so it is counted, not averaged in.
            var ms = Time.unscaledDeltaTime * 1000f;
            if (ms > HitchMilliseconds) _hitches++;
            else _samples.Add(ms);
            if (_elapsed < WarmupSeconds + _window) return;

            _done = true;
            Report();

            // A perf run exists to produce this one line; leaving the player open would hang
            // whatever launched it.
            Application.Quit();
        }

        void Report()
        {
            if (_samples.Count == 0)
            {
                Debug.LogWarning("[Perf] no frames sampled");
                return;
            }

            var sorted = _samples.ToArray();
            Array.Sort(sorted);

            var sum = 0f;
            for (var i = 0; i < sorted.Length; i++) sum += sorted[i];

            var mean = sum / sorted.Length;
            var p50 = sorted[Mathf.Clamp(Mathf.RoundToInt(sorted.Length * 0.50f) - 1, 0, sorted.Length - 1)];
            var p95 = sorted[Mathf.Clamp(Mathf.RoundToInt(sorted.Length * 0.95f) - 1, 0, sorted.Length - 1)];
            var p99 = sorted[Mathf.Clamp(Mathf.RoundToInt(sorted.Length * 0.99f) - 1, 0, sorted.Length - 1)];

            Debug.Log(string.Format(CultureInfo.InvariantCulture,
                "[Perf] scope=desktop-dx11 frames={0} hitches={1} mean={2:F2}ms p50={3:F2}ms p95={4:F2}ms p99={5:F2}ms best={6:F2}ms worst={7:F2}ms fps_mean={8:F1} fps_p50={9:F1}",
                sorted.Length, _hitches, mean, p50, p95, p99, sorted[0], sorted[sorted.Length - 1],
                1000f / Mathf.Max(mean, 0.0001f), 1000f / Mathf.Max(p50, 0.0001f)));
        }
    }
}
