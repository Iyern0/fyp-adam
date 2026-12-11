using System.Collections.Generic;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Reads the species manifests the Blender pipeline mirrors into Resources.
    /// Manifests are the single source of truth for triangle counts and LOD files.
    /// </summary>
    public static class PlantLibrary
    {
        static readonly Dictionary<string, PlantManifest> Cache = new Dictionary<string, PlantManifest>();
        static Dictionary<string, PlantInfo> _info;

        public static PlantManifest Manifest(string species)
        {
            if (string.IsNullOrEmpty(species)) return null;
            if (Cache.TryGetValue(species, out var cached)) return cached;

            var asset = Resources.Load<TextAsset>("Plants/" + species + "_manifest");
            if (asset == null)
            {
                Debug.LogWarning($"[Garden] no manifest for '{species}' at Resources/Plants/{species}_manifest");
                return null;
            }

            var manifest = JsonUtility.FromJson<PlantManifest>(asset.text);
            Cache[species] = manifest;
            return manifest;
        }

        public static PlantInfo Info(string species)
        {
            if (_info == null)
            {
                _info = new Dictionary<string, PlantInfo>();
                var asset = Resources.Load<TextAsset>("plant_info");
                if (asset != null)
                {
                    var list = JsonUtility.FromJson<PlantInfoList>(asset.text);
                    if (list?.plants != null)
                    {
                        foreach (var item in list.plants) _info[item.species] = item;
                    }
                }
            }
            return _info.TryGetValue(species, out var info) ? info : null;
        }

        public static IEnumerable<string> Species()
        {
            var assets = Resources.LoadAll<TextAsset>("Plants");
            foreach (var asset in assets)
            {
                if (asset.name.EndsWith("_manifest"))
                    yield return asset.name.Substring(0, asset.name.Length - "_manifest".Length);
            }
        }
    }
}
