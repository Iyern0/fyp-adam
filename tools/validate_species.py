#!/usr/bin/env python
"""
Validate tools/species/*.json against the contract the plant builder enforces.

The checks below are the keys tools/build_plant.py and tools/blender/plant_build.py
actually read, and the shape they read them as. Nothing here is decorative:
a missing required key becomes a KeyError traceback inside Blender, which is
exactly what issue #4's "clear message, not a traceback" criterion asks for.

    python tools/validate_species.py
    python tools/validate_species.py --species telang
    python tools/validate_species.py --dir path/to/species   # CI fixture

Exit code 0 when every file passes, 1 when any file fails. Warnings do not fail
the run - they flag values the builder silently defaults or ignores.

What the builder reads (and therefore what this script requires):

    module          plant_build.py:383  path, relative to the JSON file, to the Python module
    entry           plant_build.py:392  attribute called with no arguments
    lod_tris        plant_build.py:379  {"0": 15000, ...}; a value <= 2 becomes a billboard
    stages          plant_build.py:399  non-empty dict of {name: {scale, flowers}}

Optional keys it also reads:

    lod_drop_m      plant_build.py:380  {"1": 0.04, ...} part-size floor per LOD, metres
    export_for_maya plant_build.py:388  applied to module.EXPORT_FOR_MAYA when that exists
    display/common/status               copied into the manifest, Unity reads them
    key             NOT read by any code; if present it must match the filename
    notes           NOT read by any code; for humans
"""

import argparse
import ast
import json
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(REPO_ROOT, "tools", "species")

REQUIRED = ("module", "entry", "lod_tris", "stages")
OPTIONAL = ("key", "display", "common", "status", "notes", "export_for_maya", "lod_drop_m")
KNOWN = set(REQUIRED) | set(OPTIONAL)

STAGE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def as_int_key(key):
    """LOD numbers are JSON object keys, so they arrive as strings."""
    try:
        return int(key)
    except (TypeError, ValueError):
        return None


def required_positional_args(fn):
    """Names of parameters the caller must supply (defaults excluded)."""
    args = list(fn.args.posonlyargs) + list(fn.args.args)
    required = args[: len(args) - len(fn.args.defaults)]
    required += [a.arg for a, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults) if default is None]
    return [a.arg for a in required]


def module_facts(path, entry):
    """Parse the species module without importing it (it needs bpy).

    Returns (errors, warnings, defines_root_group).
    """
    errors, warnings = [], []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
    except OSError as exc:
        return [f"cannot read module '{path}': {exc}"], warnings, False
    except SyntaxError as exc:
        return [f"module '{path}' does not parse: line {exc.lineno}: {exc.msg}"], warnings, False

    functions, names = {}, set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions[node.name] = node
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)

    if entry not in names:
        errors.append(
            f"entry '{entry}' is not defined at module level in {os.path.basename(path)} "
            f"(plant_build.py does getattr(module, entry)())"
        )
    elif entry in functions:
        missing = required_positional_args(functions[entry])
        if missing:
            errors.append(
                f"entry '{entry}' takes required argument(s) {missing}; "
                f"the builder calls it with no arguments"
            )
    else:
        warnings.append(f"entry '{entry}' is assigned, not a def - argument count not checkable")

    if "ROOT_GROUP_NAME" not in names:
        warnings.append(
            "no ROOT_GROUP_NAME: plant_build.py falls back to every MESH object left in the "
            "scene, so stray parts from another step would be exported"
        )
    return errors, warnings


def check_file(path):
    """Return (errors, warnings, summary)."""
    errors, warnings = [], []
    name = os.path.basename(path)
    stem = name[:-5]

    try:
        with open(path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
    except OSError as exc:
        return [f"cannot read {name}: {exc}"], warnings, ""
    except json.JSONDecodeError as exc:
        return [f"{name} is not valid JSON: line {exc.lineno}: {exc.msg}"], warnings, ""

    if not isinstance(cfg, dict):
        return [f"{name} must hold a JSON object, got {type(cfg).__name__}"], warnings, ""

    for key in REQUIRED:
        if key not in cfg:
            errors.append(f"missing required key '{key}'")
    for key in cfg:
        if key not in KNOWN:
            warnings.append(f"unknown key '{key}' is never read (typo? ignored silently)")

    # ---- species id -------------------------------------------------------
    if "key" in cfg:
        if not isinstance(cfg["key"], str):
            errors.append("'key' must be a string")
        elif cfg["key"] != stem:
            errors.append(f"'key' is '{cfg['key']}' but the file is '{name}' (the filename is the species id)")

    for key in ("display", "common", "status", "notes"):
        if key in cfg and not isinstance(cfg[key], str):
            errors.append(f"'{key}' must be a string")

    if "export_for_maya" in cfg and not isinstance(cfg["export_for_maya"], bool):
        errors.append("'export_for_maya' must be true or false")

    # ---- LOD triangle targets --------------------------------------------
    lod_numbers = []
    budget_by_lod = {}
    if "lod_tris" in cfg:
        budgets = cfg["lod_tris"]
        if not isinstance(budgets, dict) or not budgets:
            errors.append("'lod_tris' must be a non-empty object like {\"0\": 15000, \"3\": 2}")
        else:
            for lod_key, target in budgets.items():
                lod = as_int_key(lod_key)
                if lod is None or lod < 0:
                    errors.append(f"'lod_tris' key '{lod_key}' is not a LOD number")
                    continue
                if lod in budget_by_lod:
                    errors.append(f"'lod_tris' has two keys for LOD{lod} (one of them '{lod_key}')")
                    continue
                if not is_int(target):
                    errors.append(f"'lod_tris[\"{lod_key}\"]' must be a whole number of triangles, got {target!r}")
                    budget_by_lod[lod] = None
                elif target < 0:
                    errors.append(f"'lod_tris[\"{lod_key}\"]' is negative ({target})")
                    budget_by_lod[lod] = None
                else:
                    if target == 0:
                        warnings.append(f"'lod_tris[\"{lod_key}\"]' is 0 - any budget <= 2 becomes a billboard, not a mesh")
                    budget_by_lod[lod] = target
            lod_numbers = sorted(budget_by_lod)

            billboards = [n for n in lod_numbers if budget_by_lod[n] is not None and budget_by_lod[n] <= 2]
            if lod_numbers and not billboards:
                warnings.append("no LOD has a budget <= 2, so nothing is exported as a billboard")

    if "lod_drop_m" in cfg and isinstance(cfg.get("lod_tris"), dict):
        floors = cfg["lod_drop_m"]
        if not isinstance(floors, dict):
            errors.append("'lod_drop_m' must be an object like {\"1\": 0.04, \"2\": 0.12}")
        else:
            for lod_key, floor in floors.items():
                lod = as_int_key(lod_key)
                if lod is None or lod < 0:
                    errors.append(f"'lod_drop_m' key '{lod_key}' is not a LOD number")
                    continue
                if lod not in lod_numbers:
                    warnings.append(f"'lod_drop_m[\"{lod_key}\"]' sets a floor for a LOD that 'lod_tris' does not declare")
                if not is_number(floor):
                    errors.append(f"'lod_drop_m[\"{lod_key}\"]' must be a number of metres, got {floor!r}")
                elif floor < 0:
                    errors.append(f"'lod_drop_m[\"{lod_key}\"]' is negative ({floor})")

    for lod, why in ((0, "garden_budget.py:66 reads lods[\"0\"] for every planted species"),
                     (1, "spec section 5.4 / 8.3 expects LOD0-2 plus a billboard"),
                     (2, "spec section 5.4 / 8.3 expects LOD0-2 plus a billboard")):
        if lod_numbers and lod not in lod_numbers:
            warnings.append(f"no LOD{lod}: {why}")

    # ---- growth stages ---------------------------------------------------
    stage_names = []
    if "stages" in cfg:
        stages = cfg["stages"]
        if not isinstance(stages, dict) or not stages:
            errors.append("'stages' must be a non-empty object of {name: {scale, flowers}}")
        else:
            stage_names = sorted(stages)
            for stage_name, stage in stages.items():
                label = f"stages['{stage_name}']"
                if not STAGE_NAME_RE.match(stage_name):
                    warnings.append(
                        f"stage name '{stage_name}' becomes a filename prefix - "
                        f"keep it to letters, digits, '-' and '_'"
                    )
                if not isinstance(stage, dict):
                    errors.append(f"{label} must be an object with 'scale' and 'flowers'")
                    continue
                if "scale" not in stage:
                    warnings.append(f"{label} has no 'scale'; the builder defaults it to 1.0")
                elif not is_number(stage["scale"]):
                    errors.append(f"{label}.scale must be a number, got {stage['scale']!r}")
                elif stage["scale"] <= 0:
                    errors.append(f"{label}.scale must be > 0 (0 collapses the mesh, < 0 mirrors it)")
                if "flowers" not in stage:
                    warnings.append(f"{label} has no 'flowers'; the builder defaults it to true")
                elif not isinstance(stage["flowers"], bool):
                    errors.append(f"{label}.flowers must be true or false")
            if "flowering" not in stages:
                errors.append(
                    "'stages' has no 'flowering' stage; it is build_plant.py's default --stage and "
                    "the only stage whose manifest is mirrored as <key>_manifest.json"
                )

    # ---- module and entry ------------------------------------------------
    module_ok = False
    if "module" in cfg:
        module = cfg["module"]
        if not isinstance(module, str) or not module:
            errors.append("'module' must be a non-empty string path")
        elif not module.endswith(".py"):
            errors.append(f"'module' must point at a .py file, got '{module}'")
        else:
            resolved = module if os.path.isabs(module) else os.path.join(os.path.dirname(path), module)
            resolved = os.path.normpath(resolved)
            if not os.path.isfile(resolved):
                errors.append(f"'module' does not resolve: {resolved} (path is relative to the JSON file)")
            else:
                module_ok = True
                if "entry" in cfg and isinstance(cfg["entry"], str) and cfg["entry"]:
                    mod_errors, mod_warnings = module_facts(resolved, cfg["entry"])
                    errors += mod_errors
                    warnings += mod_warnings
                elif "entry" in cfg:
                    errors.append("'entry' must be a non-empty string")

    summary_bits = []
    if lod_numbers:
        billboards = [n for n in lod_numbers if budget_by_lod[n] is not None and budget_by_lod[n] <= 2]
        summary_bits.append("LODs " + ",".join(str(n) for n in lod_numbers)
                            + (" (billboard %s)" % ",".join(str(n) for n in billboards) if billboards else ""))
    if stage_names:
        summary_bits.append(f"{len(stage_names)} stages: " + ", ".join(stage_names))
    if module_ok:
        summary_bits.append(f"module {cfg['module']} -> {cfg['entry']}()")

    return errors, warnings, "; ".join(summary_bits)


def display_path(path):
    """Short repo-relative path when inside the repo, absolute otherwise (fixtures)."""
    try:
        relative = os.path.relpath(path, REPO_ROOT)
    except ValueError:  # different drive on Windows
        return path.replace("\\", "/")
    if relative.startswith(".."):
        return path.replace("\\", "/")
    return relative.replace("\\", "/")


def discover(species_dir, only):
    if not os.path.isdir(species_dir):
        raise SystemExit(f"species directory not found: {species_dir}")
    files = sorted(f for f in os.listdir(species_dir) if f.endswith(".json"))
    if only:
        files = [f for f in files if f[:-5] == only]
        if not files:
            known = ", ".join(sorted(f[:-5] for f in os.listdir(species_dir) if f.endswith(".json")))
            raise SystemExit(f"no species '{only}' in {species_dir}. Known: {known}")
    return [os.path.join(species_dir, f) for f in files]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate species configs against the plant builder's contract.")
    ap.add_argument("--species", default=None, help="validate one species key, e.g. telang")
    ap.add_argument("--dir", default=DEFAULT_DIR, help="species config directory (default: tools/species)")
    ap.add_argument("--quiet", action="store_true", help="print failures and warnings only")
    args = ap.parse_args(argv)

    paths = discover(os.path.abspath(args.dir), args.species)
    if not paths:
        raise SystemExit(f"no species configs in {os.path.abspath(args.dir)}")

    failed = 0
    for path in paths:
        errors, warnings, summary = check_file(path)
        label = display_path(path)
        if errors:
            failed += 1
            print(f"{label}  FAIL")
            for message in errors:
                print(f"  error: {message}")
        elif not args.quiet:
            print(f"{label}  OK" + (f"   {summary}" if summary else ""))
        for message in warnings:
            print(f"  warning: {message}")

    total = len(paths)
    if failed:
        print(f"\n{failed} of {total} species config(s) FAILED")
        return 1
    print(f"\n{total} species config(s) OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
