using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace MalaysianGarden.EditorTools
{
    /// <summary>Builds the Windows player so the garden can be walked before an APK exists.</summary>
    public static class BuildDesktop
    {
        const string ScenePath = "Assets/Scenes/Garden.unity";
        const string OutputPath = "C:/tmp/garden-player/Garden.exe";

        [MenuItem("Garden/Build Windows Player")]
        public static void FromMenu() => Build();

        /// <summary>Unity -batchmode -executeMethod MalaysianGarden.EditorTools.BuildDesktop.BuildBatch</summary>
        public static void BuildBatch()
        {
            var ok = Build();
            if (Application.isBatchMode) EditorApplication.Exit(ok ? 0 : 1);
        }

        public static bool Build()
        {
            if (!File.Exists(ScenePath))
            {
                Debug.LogError($"[Build] no scene at {ScenePath} - run Garden/Build Garden Scene");
                return false;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(OutputPath) ?? "Builds/Windows");

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = OutputPath,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.CleanBuildCache,
            };

            var report = BuildPipeline.BuildPlayer(options);
            var summary = report.summary;
            Debug.Log($"[Build] {summary.result} errors={summary.totalErrors} " +
                      $"size={summary.totalSize / (1024 * 1024)} MB time={summary.totalTime}");
            return summary.result == BuildResult.Succeeded;
        }
    }
}
