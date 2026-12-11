using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Per-plant cost recorded at build time, so the budget check reads numbers that were
    /// measured from the actual LOD0 mesh instead of re-counting a live scene graph.
    /// </summary>
    public class PlantStats : MonoBehaviour
    {
        public string species;
        public int lod0_tris;
        public int lod0_draws;
    }
}
