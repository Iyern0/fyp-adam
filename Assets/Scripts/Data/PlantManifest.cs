using System;

namespace MalaysianGarden
{
    /// <summary>One LOD step, mirroring a manifest entry written by the Blender pipeline.</summary>
    [Serializable]
    public class LodEntry
    {
        public int lod;
        public string kind;          // "mesh" or "billboard"
        public string file;
        public int tris;
        public int materials;
        public string texture;
        public int requested_tris;
        public int parts;
        public float dropped_below_m;
        public float width_m;
        public float height_m;
    }

    [Serializable]
    public class Bounds3
    {
        public float[] x;
        public float[] y;
        public float[] z;
    }

    /// <summary>A species manifest as emitted by tools/blender/plant_build.py.</summary>
    [Serializable]
    public class PlantManifest
    {
        public string species;
        public string stage;
        public float stage_scale;
        public bool stage_flowers;
        public string display;
        public string common;
        public string status;
        public string unit;
        public string up_axis;
        public int source_parts;
        public int source_tris;
        public bool textures_embedded;
        public Bounds3 bounds_m;
        public LodEntry[] lods_list;

        public LodEntry Lod(int level)
        {
            if (lods_list == null) return null;
            foreach (var entry in lods_list)
            {
                if (entry.lod == level) return entry;
            }
            return null;
        }
    }
}
