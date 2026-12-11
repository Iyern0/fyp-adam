using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Android target for the standalone-headset path (#1). The editor on this machine has the
    /// Android build module but no bundled SDK/NDK/JDK, so point Unity at the Android Studio
    /// toolchain that is already installed and then build one ARM64 APK.
    ///
    /// The paths go through EditorPrefs (`AndroidSdkRoot` / `AndroidNdkRoot` / `JdkPath`) because
    /// `UnityEditor.Android.AndroidExternalToolsSettings` is not referenceable from an Editor
    /// script unless the Android extension assembly is loaded - referencing it failed to compile
    /// with CS0103 in batch mode.
    /// </summary>
    public static class AndroidBuild
    {
        const string PackageId = "io.github.iyern0.fypadam";
        const string ApkPath = "Builds/Android/Garden.apk";

        static string SdkRoot => Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Android", "Sdk");

        static string StudioJbr => @"C:\Program Files\Android\Android Studio\jbr";

        [MenuItem("Malaysian Garden/Android/Configure tools")]
        public static void ConfigureTools()
        {
            var sdk = SdkRoot;
            if (!Directory.Exists(sdk)) throw new BuildFailedException($"no Android SDK at {sdk}");
            EditorPrefs.SetString("AndroidSdkRoot", sdk);

            var ndkRoot = Path.Combine(sdk, "ndk");
            if (Directory.Exists(ndkRoot))
            {
                // Newest installed NDK: Unity 6 wants r27+, Android Studio ships r28.
                var version = Directory.GetDirectories(ndkRoot)
                    .Select(Path.GetFileName)
                    .OrderByDescending(v => v, StringComparer.OrdinalIgnoreCase)
                    .FirstOrDefault();
                if (version != null)
                {
                    EditorPrefs.SetString("AndroidNdkRoot", Path.Combine(ndkRoot, version));
                    Debug.Log($"[Android] ndk = {version}");
                }
            }

            // Unity 6 ships OpenJDK 17; without it use Android Studio's runtime and see whether
            // Gradle accepts it (it reports a clear version error if it does not).
            var jdk = Path.Combine(StudioJbr, "bin", "java.exe");
            if (File.Exists(jdk))
            {
                EditorPrefs.SetString("JdkPath", StudioJbr);
                Debug.Log($"[Android] jdk = {StudioJbr}");
            }

            Debug.Log($"[Android] sdk = {sdk}");
        }

        [MenuItem("Malaysian Garden/Android/Print state")]
        public static void State()
        {
            Debug.Log($"[AndroidState] active={EditorUserBuildSettings.activeBuildTarget} " +
                      $"supported={BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Android, BuildTarget.Android)}");
        }

        [MenuItem("Malaysian Garden/Android/Build APK")]
        public static void BuildApk()
        {
            ConfigureTools();

            var platforms = Directory.GetDirectories(Path.Combine(SdkRoot, "platforms"))
                .Select(Path.GetFileName)
                .Where(v => v != null && v.StartsWith("android-"))
                .Select(v => int.TryParse(v.Substring("android-".Length).Split('.')[0], out var api) ? api : 0)
                .Where(api => api > 0)
                .OrderBy(api => api)
                .ToList();
            var target = Math.Min(platforms.Count > 0 ? platforms[platforms.Count - 1] : 34, 35);
            Debug.Log($"[Android] target api = {target} (installed {string.Join(",", platforms)})");

            // Batch mode refuses platform switches ("Switching to AndroidPlayer is disabled"), so
            // this build is launched in interactive mode to let the switch happen, then quits.
            Debug.Log($"[Android] buildTargetSupported = {BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Android, BuildTarget.Android)} " +
                      $"activeTarget = {EditorUserBuildSettings.activeBuildTarget} batch={Application.isBatchMode}");

            if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.Android)
            {
                var switched = EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
                Debug.Log($"[Android] switched = {switched}, active now {EditorUserBuildSettings.activeBuildTarget}");
            }

            PlayerSettings.companyName = "Iyern0";
            PlayerSettings.productName = "Malaysian Plant Garden";
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, PackageId);
            PlayerSettings.bundleVersion = "0.1.0";
            PlayerSettings.Android.bundleVersionCode = 1;
            PlayerSettings.Android.minSdkVersion = (AndroidSdkVersions)Math.Max(32, 0);
            PlayerSettings.Android.targetSdkVersion = (AndroidSdkVersions)target;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.SetApiCompatibilityLevel(NamedBuildTarget.Android, ApiCompatibilityLevel.NET_Standard);
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.Android.androidTVCompatibility = false;
            PlayerSettings.Android.forceInternetPermission = false;
            PlayerSettings.MTRendering = true;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[]
            {
                UnityEngine.Rendering.GraphicsDeviceType.Vulkan,
                UnityEngine.Rendering.GraphicsDeviceType.OpenGLES3
            });

            Directory.CreateDirectory(Path.GetDirectoryName(ApkPath) ?? "Builds/Android");
            var options = new BuildPlayerOptions
            {
                scenes = new[] { "Assets/Scenes/Garden.unity" },
                locationPathName = ApkPath,
                target = BuildTarget.Android,
                options = BuildOptions.None
            };

            var report = BuildPipeline.BuildPlayer(options);
            var summary = report.summary;
            var failures = report.steps.SelectMany(s => s.messages)
                .Where(m => m.type == LogType.Error || m.type == LogType.Exception).ToList();
            foreach (var m in failures.Take(20)) Debug.LogError($"[Android] {m.content}");

            Debug.Log($"[AndroidBuild] {summary.result} errors={summary.totalErrors} size={summary.totalSize / (1024 * 1024)} MB time={summary.totalTime}");
            if (Application.isBatchMode)
                EditorApplication.Exit(summary.result == BuildResult.Succeeded ? 0 : 1);
        }
    }
}
