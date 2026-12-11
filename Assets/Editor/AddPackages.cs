using System.IO;
using UnityEditor;
using UnityEngine;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Package installs live in their own file with no XR namespaces: the XR management and
    /// Cardboard assemblies do not exist until these packages resolve, so a single script
    /// cannot both install them and reference them and still compile.
    /// </summary>
    public static class AddPackages
    {
        static readonly string[] Packages =
        {
            "com.unity.inputsystem",
            "com.unity.xr.management",
            "https://github.com/googlevr/cardboard-xr-plugin.git",
        };

        [MenuItem("Garden/Add XR Packages")]
        public static void Run()
        {
            var manifest = File.ReadAllText("Packages/manifest.json");
            foreach (var package in Packages)
            {
                var key = package.EndsWith(".git") ? "cardboard-xr-plugin" : package;
                if (manifest.Contains(key)) continue;

                var request = UnityEditor.PackageManager.Client.Add(package);
                while (!request.IsCompleted) System.Threading.Thread.Sleep(250);

                if (request.Status == UnityEditor.PackageManager.StatusCode.Success)
                    Debug.Log($"[Packages] added {request.Result.displayName} {request.Result.version}");
                else
                    Debug.LogError($"[Packages] {package} failed: {request.Error?.message}");
            }
        }
    }
}
