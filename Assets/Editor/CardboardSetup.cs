using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEngine;
using UnityEngine.XR.Management;

namespace MalaysianGarden.EditorTools
{
    /// <summary>
    /// Applies the Cardboard quickstart's Android settings to this project, so the values are
    /// recorded in code instead of living in a wizard's memory. Every setting here maps to a
    /// line in Google's quickstart; anything that needs a package is installed first.
    /// </summary>
    public static class CardboardSetup
    {
        const string CardboardPackage = "https://github.com/googlevr/cardboard-xr-plugin.git";
        const string InputSystemPackage = "com.unity.inputsystem";
        const string XrManagementPackage = "com.unity.xr.management";
        const string ApplicationId = "com.iyern0.malaysianplantgarden";
        const string InteractiveLayer = "Interactive";
        const int MinApi = 26;
        const int TargetApi = 35;

        [MenuItem("Garden/Configure Cardboard")]
        public static void Configure()
        {
            // The editor installs every module's files, yet without a licence the Android
            // entitlement is denied and IsBuildTargetSupported stays false, which only surfaces
            // later as "build target was unsupported". Say the real cause here instead.
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Android, BuildTarget.Android))
            {
                Debug.LogError(
                    "[Cardboard] Android is unavailable in this editor. If the Android module is " +
                    "installed, the editor has no licence: entitlement com.unity.editor.platforms.android " +
                    "is denied (see %LOCALAPPDATA%/Unity/Unity.Entitlements.Audit.log). Sign in via Unity Hub " +
                    "> Preferences > Licenses > Add > Get a free personal licence, then rerun this menu item.");
                return;
            }

            AddPackages();

            EditorUserBuildSettings.SwitchActiveBuildTarget(NamedBuildTarget.Android, BuildTarget.Android);

            ApplyPlayerSettings();
            ApplyInputHandler();
            EnsureInteractiveLayer();
            EnableCardboardLoader();
            ConfigureGradleTemplates();
            AddHelloCardboardScene();

            AssetDatabase.SaveAssets();
            Debug.Log($"[Cardboard] configured target={EditorUserBuildSettings.activeBuildTarget} " +
                      $"id={PlayerSettings.GetApplicationIdentifier(NamedBuildTarget.Android)} " +
                      $"min={PlayerSettings.Android.minSdkVersion} target={PlayerSettings.Android.targetSdkVersion}");
        }

        static void AddPackages()
        {
            var manifest = File.ReadAllText("Packages/manifest.json");
            AddIfMissing(InputSystemPackage, manifest, "com.unity.inputsystem");
            AddIfMissing(XrManagementPackage, manifest, "com.unity.xr.management");
            AddIfMissing(CardboardPackage, manifest, "com.google.xr.cardboard");
        }

        static void AddIfMissing(string package, string manifest, string key)
        {
            if (manifest.Contains(key)) return;
            var request = UnityEditor.PackageManager.Client.Add(package);
            while (!request.IsCompleted) System.Threading.Thread.Sleep(200);
            if (request.Status != UnityEditor.PackageManager.StatusCode.Success)
                Debug.LogError($"[Cardboard] package {package} failed: {request.Error?.message}");
            else
                Debug.Log($"[Cardboard] package added: {request.Result.displayName} {request.Result.version}");
        }

        static void ApplyPlayerSettings()
        {
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, ApplicationId);
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = (AndroidSdkVersions)MinApi;
            PlayerSettings.Android.targetSdkVersion = (AndroidSdkVersions)TargetApi;
            PlayerSettings.Android.optimizedFramePacing = false;
            PlayerSettings.Android.forceInternetPermission = true;
            PlayerSettings.Android.applicationEntry = AndroidApplicationEntry.Activity;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { UnityEngine.Rendering.GraphicsDeviceType.OpenGLES3 });
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.companyName = "Iyern0";
            PlayerSettings.productName = "Malaysian Plant Garden";
            PlayerSettings.bundleVersion = "0.1.0";
        }

        static void ApplyInputHandler()
        {
            var assets = AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset");
            if (assets == null || assets.Length == 0)
            {
                Debug.LogWarning("[Cardboard] ProjectSettings.asset not found; set Active Input Handling to Input System manually");
                return;
            }

            var settings = new SerializedObject(assets[0]);
            var handler = settings.FindProperty("activeInputHandler");
            if (handler == null)
            {
                Debug.LogWarning("[Cardboard] activeInputHandler property not found");
                return;
            }

            // 0 = old input manager, 1 = new Input System, 2 = both. Google's quickstart says
            // "new only", but the garden's own scripts read UnityEngine.Input (gaze fallback,
            // keyboard, -shot parsing) and throw under "new only"; "both" keeps Cardboard's XR
            // input working and leaves those calls valid.
            handler.intValue = 2;
            settings.ApplyModifiedProperties();
            Debug.Log("[Cardboard] Active Input Handling = Both (Cardboard needs the new system, the garden uses legacy Input)");
        }

        static void EnsureInteractiveLayer()
        {
            var tagManager = new SerializedObject(
                AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = tagManager.FindProperty("layers");

            for (var i = 0; i < layers.arraySize; i++)
            {
                var layer = layers.GetArrayElementAtIndex(i);
                if (layer.stringValue == InteractiveLayer) return;
            }

            for (var i = 8; i < layers.arraySize; i++)
            {
                var layer = layers.GetArrayElementAtIndex(i);
                if (!string.IsNullOrEmpty(layer.stringValue)) continue;
                layer.stringValue = InteractiveLayer;
                tagManager.ApplyModifiedProperties();
                Debug.Log($"[Cardboard] layer '{InteractiveLayer}' created at index {i}");
                return;
            }

            Debug.LogWarning($"[Cardboard] no free layer for '{InteractiveLayer}'");
        }

        static void EnableCardboardLoader()
        {
            if (!EditorBuildSettings.TryGetConfigObject(XRGeneralSettings.k_SettingsKey, out XRGeneralSettingsPerBuildTarget perTarget))
            {
                var asset = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
                Directory.CreateDirectory("Assets/XR");
                AssetDatabase.CreateAsset(asset, "Assets/XR/XRGeneralSettingsPerBuildTarget.asset");
                EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, asset, true);
                perTarget = asset;
            }

            var settings = perTarget.SettingsForBuildTarget(BuildTargetGroup.Android);
            if (settings == null)
            {
                settings = ScriptableObject.CreateInstance<XRGeneralSettings>();
                perTarget.SetSettingsForBuildTarget(BuildTargetGroup.Android, settings);
                AssetDatabase.AddObjectToAsset(settings, perTarget);
            }

            if (settings.Manager == null)
            {
                var manager = ScriptableObject.CreateInstance<XRManagerSettings>();
                manager.name = "Android XR Manager";
                settings.Manager = manager;
                AssetDatabase.AddObjectToAsset(manager, perTarget);
            }

            // The loader's type name is the package's business, not ours: discover the one
            // concrete XRLoaderHelper the Cardboard package ships instead of hard-coding a string
            // that a plugin update can rename.
            var loaderType = System.AppDomain.CurrentDomain.GetAssemblies()
                .SelectMany(a =>
                {
                    try { return a.GetTypes(); }
                    catch (System.Reflection.ReflectionTypeLoadException e) { return e.Types.Where(t => t != null); }
                })
                .FirstOrDefault(t => !t.IsAbstract && typeof(XRLoaderHelper).IsAssignableFrom(t));

            if (loaderType == null)
            {
                Debug.LogError("[Cardboard] no XRLoaderHelper found; is the Cardboard package installed?");
                return;
            }

            var ok = XRPackageMetadataStore.AssignLoader(settings.Manager, loaderType.FullName, BuildTargetGroup.Android);
            EditorUtility.SetDirty(perTarget);
            AssetDatabase.SaveAssets();

            if (ok) Debug.Log($"[Cardboard] XR loader enabled for Android: {loaderType.FullName}");
            else Debug.LogError("[Cardboard] could not enable the Cardboard XR loader");
        }

        static void ConfigureGradleTemplates()
        {
            // Unity 6 removed the PlayerSettings.Android toggles; the flags still live in
            // ProjectSettings.asset, so they are set where the editor stores them.
            SetProjectFlag("useCustomMainGradleTemplate", 1);
            SetProjectFlag("useCustomGradlePropertiesTemplate", 1);
        }

        static void SetProjectFlag(string property, int value)
        {
            var assets = AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset");
            if (assets == null || assets.Length == 0) return;

            var settings = new SerializedObject(assets[0]);
            var found = settings.FindProperty(property);
            if (found == null)
            {
                Debug.LogWarning($"[Cardboard] ProjectSettings has no property '{property}'");
                return;
            }

            found.intValue = value;
            settings.ApplyModifiedProperties();
        }

        static void AddHelloCardboardScene()
        {
            var scene = Directory.Exists("Assets/Samples")
                ? Directory.GetFiles("Assets/Samples", "HelloCardboard.unity", SearchOption.AllDirectories).FirstOrDefault()
                : null;

            if (scene == null)
            {
                Debug.LogWarning("[Cardboard] HelloCardboard scene not imported yet; run Import Hello Cardboard sample first");
                return;
            }

            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(scene, true) };
            Debug.Log($"[Cardboard] build scene: {scene}");
        }

        [MenuItem("Garden/Import Hello Cardboard Sample")]
        public static void ImportSample()
        {
            var cache = Directory.GetDirectories("Library/PackageCache", "com.google.xr.cardboard*").FirstOrDefault();
            if (cache == null)
            {
                Debug.LogError("[Cardboard] package cache not found; add the Cardboard package first");
                return;
            }

            var source = Directory.GetDirectories(cache, "Samples~", SearchOption.TopDirectoryOnly).FirstOrDefault();
            if (source == null || !Directory.Exists(Path.Combine(source, "hellocardboard-unity")))
            {
                Debug.LogError($"[Cardboard] sample folder missing under {cache}");
                return;
            }

            var version = Path.GetFileName(cache).Split('@').Last();
            var destination = $"Assets/Samples/Google Cardboard/{version}";
            Directory.CreateDirectory(destination);

            foreach (var dir in Directory.GetDirectories(source))
            {
                var name = Path.GetFileName(dir);
                CopyDirectory(dir, Path.Combine(destination, name));
            }

            AssetDatabase.Refresh();
            Debug.Log($"[Cardboard] sample imported to {destination}");
        }

        static void CopyDirectory(string from, string to)
        {
            Directory.CreateDirectory(to);
            foreach (var file in Directory.GetFiles(from)) File.Copy(file, Path.Combine(to, Path.GetFileName(file)), true);
            foreach (var dir in Directory.GetDirectories(from)) CopyDirectory(dir, Path.Combine(to, Path.GetFileName(dir)));
        }

        [MenuItem("Garden/Build Android APK")]
        public static void BuildApk()
        {
            Configure();
            BuildTo("Builds/Android/garden.apk");
        }

        /// <summary>Grades the garden scene itself — the sample scene is only a toolchain probe.</summary>
        [MenuItem("Garden/Build Android APK (garden scene)")]
        public static void BuildApkGarden()
        {
            Configure();

            const string scenePath = "Assets/Scenes/Garden.unity";
            if (!File.Exists(scenePath))
            {
                Debug.LogError($"[Apk] no scene at {scenePath} - run Garden/Build Garden Scene first");
                EditorApplication.Exit(1);
                return;
            }

            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(scenePath, true) };
            Debug.Log($"[Apk] garden scene: {scenePath}");
            BuildTo("Builds/Android/garden.apk");
        }

        static void BuildTo(string output)
        {
            Directory.CreateDirectory("Builds/Android");

            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray(),
                locationPathName = output,
                target = BuildTarget.Android,
                options = BuildOptions.None,
            });

            var summary = report.summary;
            Debug.Log($"[Apk] result={summary.result} errors={summary.totalErrors} " +
                      $"size={summary.totalSize} time={summary.totalTime} path={output}");

            if (summary.result != BuildResult.Succeeded) EditorApplication.Exit(1);
        }
    }
}
