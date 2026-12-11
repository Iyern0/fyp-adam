#!/usr/bin/env python3
"""Soak driver for the built Windows player.

Launches ``Builds/Windows/Garden.exe -selftest`` a number of times, times each
run, parses the ``[SelfTest] result PASS|FAIL`` line from the Unity player log,
and prints the last 200 log lines for any run that did not pass.

Standard library only, no Unity, no network.

Usage:
    python tools/soak.py --runs 3
    python tools/soak.py --runs 3 --minutes 10
    python tools/soak.py --exe Builds/Windows/Garden.exe --log "C:/path/Player.log"

Exit codes:
    0  every run passed
    1  at least one run failed, timed out, or produced no result line
    2  the executable or the player log could not be found before start
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

RESULT_RE = re.compile(r"\[SelfTest\] result (PASS|FAIL) (\d+) passed, (\d+) failed")
MEMORY_PATTERNS = (
    re.compile(r"Memory consumption went from [\d.]+ MB to ([\d.]+) MB", re.IGNORECASE),
    re.compile(r"Peak(?:\s+memory)?[^0-9]*([\d.]+)\s*(MB|GB)", re.IGNORECASE),
    re.compile(r"\[Memory\]\s*peak[^0-9]*([\d.]+)\s*(MB|GB)", re.IGNORECASE),
    re.compile(r"Total allocated:\s*([\d.]+)\s*(MB|GB)", re.IGNORECASE),
)
TAIL_LINES = 200


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def project_names(root: Path) -> tuple[str, str]:
    """companyName / productName from ProjectSettings, with the old build defaults."""
    company, product = "DefaultCompany", "fyp adam"
    settings = root / "ProjectSettings" / "ProjectSettings.asset"
    try:
        text = settings.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return company, product
    c = re.search(r"^\s*companyName:\s*(.+?)\s*$", text, re.MULTILINE)
    p = re.search(r"^\s*productName:\s*(.+?)\s*$", text, re.MULTILINE)
    if c and c.group(1):
        company = c.group(1).strip().strip('"')
    if p and p.group(1):
        product = p.group(1).strip().strip('"')
    return company, product


def player_log_candidates(root: Path) -> list[Path]:
    """Likely Player.log paths, newest first.

    Unity writes to %USERPROFILE%\\AppData\\LocalLow\\<company>\\<product>\\Player.log.
    The 18:02 build was made before the company/product were renamed, so both the
    current names and the old DefaultCompany\\fyp adam path are tried.
    """
    local = os.environ.get("LOCALAPPDATA")
    if local:
        local_low = Path(local).parent / "LocalLow"
    else:
        local_low = Path.home() / "AppData" / "LocalLow"

    company, product = project_names(root)
    named = [
        local_low / company / product / "Player.log",
        local_low / "DefaultCompany" / "fyp adam" / "Player.log",
        local_low / "Iyern0" / "Malaysian Plant Garden" / "Player.log",
    ]
    found = [p for p in named if p.is_file()]

    # Fallback: any Unity app under LocalLow whose product name matches this project.
    wanted = {product.lower(), "fyp adam", "malaysian plant garden", "malaysian plant garden".lower()}
    try:
        for candidate in local_low.glob("*/*/Player.log"):
            if candidate.parent.name.lower() in wanted:
                found.append(candidate)
    except OSError:
        pass

    unique: list[Path] = []
    for path in found:
        if path not in unique:
            unique.append(path)
    unique.sort(key=lambda p: p.stat().st_mtime_ns, reverse=True)
    return unique


def read_text(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def memory_peak_mb(log_text: str) -> float | None:
    """Largest memory figure the player log happens to expose, if any."""
    best: float | None = None
    for pattern in MEMORY_PATTERNS:
        for match in pattern.finditer(log_text):
            value = float(match.group(1))
            unit = match.group(2) if match.lastindex and match.lastindex >= 2 else "MB"
            if unit and unit.upper() == "GB":
                value *= 1024.0
            if best is None or value > best:
                best = value
    return best


def wait_for_log_rewrite(path: Path | None, before_ns: int | None, timeout: float = 5.0) -> None:
    if path is None:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if path.is_file() and path.stat().st_mtime_ns != before_ns:
                return
        except OSError:
            pass
        time.sleep(0.1)


def run_once(exe: Path, index: int, timeout: float, log_path: Path | None) -> dict:
    before_ns = None
    if log_path is not None:
        try:
            before_ns = log_path.stat().st_mtime_ns
        except OSError:
            before_ns = None

    started = time.perf_counter()
    timed_out = False
    try:
        completed = subprocess.run(
            [str(exe), "-selftest"],
            cwd=str(exe.parent),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        exit_code = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""

    elapsed = time.perf_counter() - started
    wait_for_log_rewrite(log_path, before_ns)
    log_text = read_text(log_path)

    result = None
    match = None
    for match in RESULT_RE.finditer(log_text):
        result = match
    if result is not None:
        status = result.group(1)
        passed = int(result.group(2))
        failed = int(result.group(3))
    else:
        status, passed, failed = "NO-RESULT", 0, 0

    if status != "PASS":
        log_rewritten = True
        if log_path is not None and before_ns is not None:
            try:
                log_rewritten = log_path.stat().st_mtime_ns != before_ns
            except OSError:
                log_rewritten = False

        print(f"\n--- run {index}: {status} (exit={exit_code}, {elapsed:.2f}s) ---")
        if timed_out:
            print(f"  timed out after {timeout:.0f}s; the process was terminated")
        if not log_rewritten:
            print("  note: Player.log was not rewritten during this run; its contents may be stale")
        if stdout.strip():
            print("  stdout:", stdout.strip()[:1000])
        if stderr.strip():
            print("  stderr:", stderr.strip()[:1000])
        tail = log_text.splitlines()[-TAIL_LINES:]
        print(f"  last {len(tail)} lines of {log_path if log_path else 'Player.log'}:")
        for line in tail:
            print("  | " + line)
        print("--- end of log ---\n")

    return {
        "index": index,
        "status": status,
        "passed": passed,
        "failed": failed,
        "exit": exit_code,
        "elapsed": elapsed,
        "timed_out": timed_out,
        "peak_mb": memory_peak_mb(log_text),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Soak the built garden player with -selftest runs.")
    parser.add_argument("--runs", type=int, default=3, help="number of launches (default 3)")
    parser.add_argument(
        "--minutes",
        type=float,
        default=0.0,
        help="keep launching until this many wall-clock minutes have elapsed (at least --runs)",
    )
    parser.add_argument("--timeout", type=float, default=180.0, help="per-run timeout in seconds (default 180)")
    parser.add_argument("--exe", type=Path, default=None, help="player path (default Builds/Windows/Garden.exe)")
    parser.add_argument("--log", type=Path, default=None, help="Player.log path (default: auto-detect)")
    args = parser.parse_args()

    if args.runs < 1:
        parser.error("--runs must be at least 1")

    root = repo_root()
    exe = (args.exe if args.exe else root / "Builds" / "Windows" / "Garden.exe").resolve()
    if not exe.is_file():
        print(f"error: player not found at {exe}", file=sys.stderr)
        print("build it first: Garden > Build Windows Player (or the BuildBatch method)", file=sys.stderr)
        return 2

    if args.log is not None:
        log_path = args.log.resolve()
        if not log_path.is_file():
            print(f"error: no player log at {log_path}", file=sys.stderr)
            return 2
    else:
        candidates = player_log_candidates(root)
        log_path = candidates[0] if candidates else None
        if log_path is None:
            print("error: no Unity Player.log found under %LOCALAPPDATA%Low", file=sys.stderr)
            print("pass --log <path> after locating it", file=sys.stderr)
            return 2

    print(f"exe:  {exe}")
    print(f"log:  {log_path}")
    print(f"runs: {args.runs}" + (f" (until {args.minutes:g} min elapsed)" if args.minutes > 0 else ""))

    started = time.monotonic()
    deadline = started + args.minutes * 60.0 if args.minutes > 0 else None
    results: list[dict] = []
    index = 0
    try:
        while True:
            index += 1
            record = run_once(exe, index, args.timeout, log_path)
            results.append(record)
            peak = f"{record['peak_mb']:.0f} MB" if record["peak_mb"] is not None else "-"
            print(
                f"run {index:>2}  {record['status']:<9} {record['elapsed']:6.2f}s  "
                f"exit={str(record['exit']):<5} {record['passed']:>2} passed / {record['failed']} failed  peak={peak}"
            )
            if index < args.runs:
                continue
            if deadline is None or time.monotonic() >= deadline:
                break
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    times = [r["elapsed"] for r in results]
    peaks = [r["peak_mb"] for r in results if r["peak_mb"] is not None]

    print("\nsoak summary")
    print(f"  runs:        {len(results)} ({passed} PASS, {failed} FAIL)")
    print(f"  wall time:   {min(times):.2f}s min / {sum(times) / len(times):.2f}s mean / {max(times):.2f}s max")
    print(f"  total wall:  {sum(times):.2f}s")
    print(f"  memory peak: {max(peaks):.0f} MB" if peaks else "  memory peak: not reported by the player log")
    verdict = "PASS" if failed == 0 else "FAIL"
    print(f"  verdict:     {verdict}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
