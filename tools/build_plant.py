#!/usr/bin/env python
"""
Build one plant species into Unity-ready LOD assets.

    python tools/build_plant.py hibiscus
    python tools/build_plant.py hibiscus --lods 0,1,2
    python tools/build_plant.py hibiscus --out Assets/Plants/hibiscus

What it does
------------
1. Reads tools/species/<key>.json for the generator module and triangle budgets.
2. Runs Blender headless (tools/blender/plant_build.py) to build the plant,
   decimate it into LODs and export one FBX per LOD.
3. Checks the manifest the Blender side wrote and prints the measured triangle
   counts. A LOD that missed its budget by more than the tolerance fails the run.

Deliberately no Maya step yet: Unity imports the FBX directly. The Maya material
pass stays a manual polish step (hibiscus_maya_import.py).
"""

import argparse
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
TOLERANCE = 0.25  # a LOD may exceed its budget by at most 25%


def load_species(key):
    path = os.path.join(REPO_ROOT, "tools", "species", key + ".json")
    if not os.path.isfile(path):
        available = sorted(
            f[:-5] for f in os.listdir(os.path.join(REPO_ROOT, "tools", "species")) if f.endswith(".json")
        )
        raise SystemExit(f"unknown species '{key}'. Known: {', '.join(available)}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def run_blender(blender, key, out_dir, lods, stage):
    driver = os.path.join(REPO_ROOT, "tools", "blender", "plant_build.py")
    cmd = [
        blender,
        "--background",
        "--factory-startup",
        "--python",
        driver,
        "--python-exit-code",
        "1",
        "--",
        key,
        out_dir,
        ",".join(str(n) for n in lods),
        stage,
    ]
    print(f"[build_plant] {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, errors="replace")
    tail = [ln for ln in (proc.stdout or "").splitlines() if "[plant_build]" in ln or "Error" in ln or "Traceback" in ln]
    for line in tail:
        print("  " + line)
    if proc.returncode != 0:
        print(proc.stdout[-4000:] if proc.stdout else "")
        print(proc.stderr[-4000:] if proc.stderr else "", file=sys.stderr)
        raise SystemExit(f"blender exited {proc.returncode}")


def report(out_dir, key, lods, budgets, stage):
    manifest_path = os.path.join(out_dir, f"{key}_{stage}_manifest.json")
    if not os.path.isfile(manifest_path):
        raise SystemExit(f"missing manifest: {manifest_path}")
    with open(manifest_path, "r", encoding="utf-8") as fh:
        man = json.load(fh)

    print(f"\n{man.get('display') or key}  ({man.get('common') or ''})")
    print(f"  source: {man['source_tris']:,} tris   bounds: {man.get('bounds_m', 'n/a')}")
    print(f"  {'LOD':<5} {'kind':<10} {'tris':>8}  {'budget':>8}  file")
    failed = []
    for lod in lods:
        entry = man["lods"].get(str(lod))
        if not entry:
            failed.append(f"LOD{lod} missing")
            continue
        budget = budgets.get(str(lod), 0)
        tris = entry["tris"]
        mark = ""
        if entry["kind"] == "mesh" and budget > 2 and tris > budget * (1 + TOLERANCE):
            mark = "  <-- OVER BUDGET"
            failed.append(f"LOD{lod} {tris} > {budget}")
        print(f"  LOD{lod:<2} {entry['kind']:<10} {tris:>8,}  {budget:>8,}  {entry['file']}{mark}")
    if failed:
        raise SystemExit("budget check failed: " + "; ".join(failed))
    print("  budget check: PASS")


def main():
    ap = argparse.ArgumentParser(description="Build plant LOD assets for Unity.")
    ap.add_argument("species")
    ap.add_argument("--lods", default=None, help="comma separated LOD numbers (default: all in the species config)")
    ap.add_argument("--out", default=None, help="output directory (default: Assets/Plants/<species>)")
    ap.add_argument("--stage", default="flowering",
                    help="growth stage from the species config: flowering (default), mature, seedling")
    ap.add_argument("--blender", default=DEFAULT_BLENDER)
    args = ap.parse_args()

    # Validate the config before reading it, so a missing key names itself here instead of
    # surfacing as a traceback inside the Blender module.
    import validate_species
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "species", f"{args.species}.json")
    if os.path.isfile(config_path):
        errors, warnings, _ = validate_species.check_file(config_path)
        for warning in warnings:
            print(f"warning: {warning}")
        if errors:
            raise SystemExit(f"{args.species}.json is not valid:\n  " + "\n  ".join(errors))

    cfg = load_species(args.species)
    budgets = cfg["lod_tris"]
    lods = [int(v) for v in args.lods.split(",")] if args.lods else sorted(int(k) for k in budgets)
    out_dir = os.path.abspath(args.out or os.path.join(REPO_ROOT, "Assets", "Plants", args.species))

    if not os.path.isfile(args.blender):
        raise SystemExit(f"Blender not found: {args.blender} (override with --blender)")

    stages = cfg.get("stages", {})
    if args.stage not in stages:
        raise SystemExit(
            f"unknown stage '{args.stage}' for {args.species}. "
            f"Known: {', '.join(sorted(stages)) or '(none - add a stages block to tools/species/%s.json)' % args.species}")

    os.makedirs(out_dir, exist_ok=True)
    run_blender(args.blender, args.species, out_dir, lods, args.stage)
    report(out_dir, args.species, lods, budgets, args.stage)


if __name__ == "__main__":
    main()
