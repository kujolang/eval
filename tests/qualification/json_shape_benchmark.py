#!/usr/bin/env python3
"""Compare JSON shape checks in disposable workspaces with an independent oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile
from time import perf_counter

PROBE = """from src.checks import check_json_matches_shape
required := parse_json(read_file("keys.json"))
print(to_json(check_json_matches_shape({"path":"data.json","required_keys":required})))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", required=True)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runtime = shutil.which(args.kujo)
    if runtime is None:
        parser.error("Kujo runtime is unavailable")

    arms = {"baseline": args.baseline_root, "candidate": args.candidate_root}
    required = [f"required_{i:04d}" for i in range(1200)]
    extra = [f"extra_{i:04d}" for i in range(200)]
    values = {name: index for index, name in enumerate(required + extra)}
    samples = {name: [] for name in arms}
    observations = {}
    with tempfile.TemporaryDirectory(prefix="eval-shape-scale-") as directory:
        workspace = Path(directory)
        for name, source in arms.items():
            work = workspace / name
            shutil.copytree(source / "src", work / "src")
            (work / "data.json").write_text(json.dumps(values))
            (work / "keys.json").write_text(json.dumps(required))
            (work / "probe.kujo").write_text(PROBE)
        for index in range(4):
            order = list(arms) if index % 2 == 0 else reversed(arms)
            for name in order:
                started = perf_counter()
                process = subprocess.run([runtime, "run", "probe.kujo"], cwd=workspace / name,
                                         capture_output=True, timeout=60, check=True)
                elapsed = round((perf_counter() - started) * 1000, 1)
                result = json.loads(process.stdout)
                assert result["ok"]
                details = result["data"]["details"]
                assert details["required_keys"] == required
                assert details["extra_keys"] == extra and details["matched"]
                observations[name] = hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()
                if index > 0:
                    samples[name].append(elapsed)
            assert observations["baseline"] == observations["candidate"]
    receipt = {"runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
               "revisions": {name: subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
                             for name, root in arms.items()},
               "workload": {"required_keys": len(required), "additional_keys": len(extra)},
               "method": "Direct check with full diagnostics. Warm-up pair and three timed pairs with alternating order.",
               "observations_sha256": observations["baseline"],
               "samples_ms": samples,
               "median_ms": {name: median(values) for name, values in samples.items()}}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
