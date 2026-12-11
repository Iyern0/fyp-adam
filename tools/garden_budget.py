"""
Pre-flight scene budget check.

The Unity editor gate (Assets/Editor/GardenBudget.cs) can only tell you the
numbers after a scene exists. This runs on the host, against the manifests the
plant pipeline just wrote, so a bad planting plan fails before anyone opens the
editor.

    python tools/garden_budget.py
    python tools/garden_budget.py --layout Assets/Garden/layout.json --json

Exit code 1 when a hard limit is exceeded, so CI and the agent loop can gate on it.
"""

import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_LAYOUT = os.path.join(ROOT, "Assets", "Garden", "layout.json")


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_manifests(plants_dir):
    manifests = {}
    for name in sorted(os.listdir(plants_dir)):
        mpath = os.path.join(plants_dir, name, name + "_manifest.json")
        if not os.path.isfile(mpath):
            continue
        m = load_json(mpath)
        manifests[m["species"]] = m
    return manifests


def evaluate(layout, manifests):
    limits = layout.get("budget", {})
    max_tris = int(limits.get("max_tris", 1_500_000))
    max_draw_calls = int(limits.get("max_draw_calls", 500))

    rows = []
    worst_tris = 0
    worst_draws = 0
    mixed_tris = 0
    mixed_draws = 0

    for entry in layout.get("plants", []):
        key = entry["species"]
        count = int(entry.get("count", 1))
        manifest = manifests.get(key)
        if manifest is None:
            raise SystemExit(f"no manifest for species '{key}' - build it first")
        lods = manifest["lods"]

        def draws_for(lod_key):
            # one joined mesh per LOD: a draw call per distinct material (a card is one)
            if lod_key == "3" or lods[lod_key].get("kind") == "billboard":
                return 1
            return max(1, int(lods[lod_key].get("materials", 1)))

        # worst case: every instance at full detail
        w_tris = int(lods["0"]["tris"]) * count
        w_draws = draws_for("0") * count

        # realistic mix: whatever the LOD distances leave on screen
        mix = entry.get("lod_mix", {"0": 0.35, "1": 0.3, "2": 0.25, "3": 0.1})
        m_tris = 0
        m_draws = 0
        for lod_key, share in mix.items():
            if lod_key not in lods or share <= 0:
                continue
            n = count * float(share)
            m_tris += int(lods[lod_key]["tris"]) * n
            m_draws += draws_for(lod_key) * n

        worst_tris += w_tris
        worst_draws += w_draws
        mixed_tris += m_tris
        mixed_draws += m_draws
        rows.append({
            "species": key,
            "common": manifest.get("common"),
            "count": count,
            "lod0_tris": int(lods["0"]["tris"]),
            "worst_tris": w_tris,
            "worst_draw_calls": w_draws,
            "mixed_tris": round(m_tris),
            "mixed_draw_calls": round(m_draws),
        })

    return {
        "limits": {"max_tris": max_tris, "max_draw_calls": max_draw_calls},
        "rows": rows,
        "worst": {"tris": worst_tris, "draw_calls": worst_draws},
        "mixed": {"tris": round(mixed_tris), "draw_calls": round(mixed_draws)},
        "pass": worst_tris <= max_tris and worst_draws <= max_draw_calls,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", default=DEFAULT_LAYOUT)
    ap.add_argument("--plants", default=os.path.join(ROOT, "Assets", "Plants"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.layout):
        raise SystemExit(f"layout not found: {args.layout}")

    layout = load_json(args.layout)
    manifests = load_manifests(args.plants)
    result = evaluate(layout, manifests)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{'species':10s} {'count':>5s} {'LOD0 tris':>10s} {'worst tris':>11s} "
              f"{'worst draws':>12s} {'mixed tris':>11s} {'mixed draws':>12s}")
        for r in result["rows"]:
            print(f"{r['species']:10s} {r['count']:5d} {r['lod0_tris']:10,d} {r['worst_tris']:11,d} "
                  f"{r['worst_draw_calls']:12,d} {r['mixed_tris']:11,d} {r['mixed_draw_calls']:12,d}")
        lim = result["limits"]
        print()
        print(f"worst case : {result['worst']['tris']:,d} tris / {result['worst']['draw_calls']:,d} draw calls "
              f"(limits {lim['max_tris']:,d} / {lim['max_draw_calls']:,d})")
        print(f"typical mix: {result['mixed']['tris']:,d} tris / {result['mixed']['draw_calls']:,d} draw calls")
        print(f"budget check: {'PASS' if result['pass'] else 'FAIL'}")

    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
