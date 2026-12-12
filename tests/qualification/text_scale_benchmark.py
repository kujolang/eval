#!/usr/bin/env python3
"""Compare line counting and snapshot diff work on identical dense text."""
import argparse
import json
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter


PROBES = {
    "line_count": """from src.checks import check_file_line_count
started := time()
row := check_file_line_count({"path": "observed.txt", "expected": 1000002})
print(to_json({"elapsed_ms": time() - started, "result": row["data"]["details"]["line_count"]}))
""",
    "snapshot_diff": """from src.snapshot import compare_snapshot
observation := read_file("observed.txt")
started := time()
row := compare_snapshot("snapshots", "oracle", observation)
print(to_json({"elapsed_ms": time() - started, "result": row["data"]["diff"]}))
""",
}


def expected_diff():
    marker = "\n... snapshot diff truncated ...\n"
    diff = "--- expected\n+++ actual\n- before\n+ after\n" + "  é\n" * 30000
    return diff.encode()[:65536 - len(marker)].decode(errors="ignore") + marker


def sample(runtime, work, name, expected):
    command = [runtime, "run", f"{name}.kujo"]
    if sys.platform == "darwin":
        command = ["/usr/bin/time", "-l", *command]
    started = perf_counter()
    run = subprocess.run(command, cwd=work, text=True, capture_output=True, check=True, timeout=30)
    wall_ms = round((perf_counter() - started) * 1000, 2)
    data = json.loads(run.stdout)
    assert data["result"] == expected, name
    rss = re.search(r"(\d+)\s+maximum resident set size", run.stderr)
    return {"wall_ms": wall_ms, "check_ms": data["elapsed_ms"],
            "peak_rss_bytes": int(rss[1]) if rss else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", required=True)
    parser.add_argument("--baseline-root", required=True, type=Path)
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    runtime = shutil.which(args.kujo)
    if runtime is None:
        parser.error("Kujo runtime unavailable")
    roots = {"baseline": args.baseline_root, "candidate": args.candidate_root}
    expected = {"line_count": 1000002, "snapshot_diff": expected_diff()}
    results = {name: {version: [] for version in roots} for name in PROBES}
    with tempfile.TemporaryDirectory(prefix="eval-text-scale-") as directory:
        workdirs = {version: Path(directory) / version for version in roots}
        for version, work in workdirs.items():
            shutil.copytree(roots[version] / "src", work / "src")
            (work / "snapshots").mkdir()
            payload = "é\n".encode() * 1000000
            (work / "snapshots/oracle.snap").write_bytes(b"before\n" + payload)
            (work / "observed.txt").write_bytes(b"after\n" + payload)
            for name, source in PROBES.items():
                (work / f"{name}.kujo").write_text(source)
        for index in range(args.samples):
            for name in PROBES:
                order = list(workdirs) if index % 2 == 0 else list(reversed(workdirs))
                for version in order:
                    results[name][version].append(sample(runtime, workdirs[version], name, expected[name]))
    medians = {name: {version: {metric: median(row[metric] for row in rows) if rows[0][metric] is not None else None
                                for metric in rows[0]} for version, rows in versions.items()}
               for name, versions in results.items()}
    revisions = {version: subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
                 for version, root in roots.items()}
    report = {"runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
              "revisions": revisions, "samples": results, "medians": medians}
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
