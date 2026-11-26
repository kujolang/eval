#!/usr/bin/env python3
"""Matched offline timings for pinned baseline and candidate, no historical commands."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import statistics
import subprocess
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = "c1b263a10702c2fa8ab61ed507029a6bfec2e03d"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", default="kujo")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", type=int, default=300)
    args = parser.parse_args()
    if not 1 <= args.cases <= 1000:
        parser.error("--cases must be 1 to 1000")
    observations = []
    with tempfile.TemporaryDirectory(prefix="eval-performance-") as folder:
        cwd = Path(folder)
        source = cwd / "baseline"
        source.mkdir()
        with tarfile.open(fileobj=BytesIO(subprocess.check_output(
                ["git", "-C", ROOT, "archive", BASE, "main.kujo", "src"]))) as archive:
            for entry in archive:
                if entry.isfile():
                    path = source / entry.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.extractfile(entry).read())
        (cwd / "fixture").write_bytes(b"contract\n")
        for count, workers in ((args.cases, 1), (args.cases, 4)):
            suite = {"name": "performance fixture", "tests": [
                {"name": f"case {index}", "check": "file_exists", "params": {"path": "fixture"}}
                for index in range(count)]}
            (cwd / "eval.json").write_text(json.dumps(suite))
            times = {}
            for repetition in range(3):
                for label, engine in [("baseline", source), ("candidate", ROOT)]:
                    destination = f"{label}-{workers}-{repetition}"
                    begin = time.monotonic()
                    run = subprocess.run([args.kujo, "run", str(engine / "main.kujo"), "run", "eval.json",
                                          "--parallel-workers", str(workers), "--output-dir", destination, "--json"],
                                         cwd=cwd, capture_output=True, text=True, timeout=60, check=True)
                    elapsed = round((time.monotonic() - begin) * 1000, 1)
                    outcome = json.loads(run.stdout)["data"]
                    assert outcome["passed"] == count
                    times.setdefault(label, []).append(elapsed)
            observations.append({"checks": count, "workers": workers, "wall_ms": times,
                                 "median_ms": {label: statistics.median(sample) for label, sample in times.items()}})
    report = {"runtime": subprocess.check_output([args.kujo, "--version"], text=True).strip(),
              "baseline_revision": BASE,
              "candidate_revision": subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
              "observations": observations, "scope": "warm local filesystem; three interleaved timed runs per arm; wall includes process and publication"}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
if __name__ == "__main__":
    main()
