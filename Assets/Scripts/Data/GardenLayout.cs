using System;

namespace MalaysianGarden
{
    [Serializable]
    public class BudgetLimits
    {
        public int max_tris = 1500000;
        public int max_draw_calls = 500;
    }

    [Serializable]
    public class PlantPlanEntry
    {
        public string species;
        public string stage = "flowering";
        public int count = 1;
        public string bed;
        public float[] origin = { 0f, 0f };
        public float spacing = 2f;
        public int columns;
        public float rotation;
    }

    [Serializable]
    public class BedPlan
    {
        public string id;
        public string label_my;
        public string label_en;
        public float[] center = { 0f, 0f };
        public float[] size = { 6f, 3f };
        public float[] stand = { 0f, 0f };
    }

    [Serializable]
    public class LodDistances
    {
        public float lod0 = 8f;
        public float lod1 = 20f;
        public float lod2 = 35f;
    }

    [Serializable]
    public class GardenLayout
    {
        public int version = 1;
        public BudgetLimits budget = new BudgetLimits();
        public LodDistances lod_distance_m = new LodDistances();
        public BedPlan[] beds = Array.Empty<BedPlan>();
        public PlantPlanEntry[] plants = Array.Empty<PlantPlanEntry>();
    }

    [Serializable]
    public class PlantInfo
    {
        public string species;
        public string name_my;
        public string name_en;
        public string about_my;
        public string about_en;
    }

    [Serializable]
    public class PlantInfoList
    {
        public PlantInfo[] plants = Array.Empty<PlantInfo>();
    }
}
